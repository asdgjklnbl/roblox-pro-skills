"""The inspector: looks at a model like a strict art director and says what is wrong, where, and how to repair it. No Roblox needed.

report(model) -> Report with .score (0-100), .fails, .warns, .hints and .text().   worn_report(gear, rig, outfit) looks at clothes on the body.
fails = it will look broken or Roblox refuses it. warns = a careful eye sees it. hints = would make it nicer."""
import math
import numpy as np
from shapes import Mesh, join, _a
import render, body

SIZE = {  # studs (smallest, largest) of the longest side that looks right next to a 5-stud character
    "weapon": (1.0, 8.5), "prop": (.3, 14), "hat": (.8, 4), "hair": (.8, 5), "face": (.3, 3), "back": (.8, 10), "waist": (.5, 7), "shoulder": (.4, 7), "neck": (.4, 3), "front": (.4, 3), "armor": (.5, 9), "building": (8, 400), "scenery": (1, 120), "character": (2, 40)}
LIMIT = {"hat": (3, 4, 3), "hair": (3, 5, 3.5), "face": (3, 2, 2), "neck": (3, 3, 2), "shoulder": (7, 3, 3), "front": (3, 3, 3), "back": (10, 7, 4.5), "waist": (4, 3.5, 7)}


class Report:
    def __init__(s, name): s.name, s.fails, s.warns, s.hints, s.facts = name, [], [], [], {}
    def fail(s, m): s.fails.append(m)
    def warn(s, m): s.warns.append(m)
    def hint(s, m): s.hints.append(m)
    @property
    def score(s): return max(0, 100 - 18 * len(s.fails) - 6 * len(s.warns) - 2 * len(s.hints))
    def text(s):
        o = [f"{s.name}: {s.score}/100   " + "  ".join(f"{k}={v}" for k, v in s.facts.items())]
        for t, l in (("FAIL", s.fails), ("WARN", s.warns), ("hint", s.hints)): o += [f"  {t}  {m}" for m in l]
        return "\n".join(o if len(o) > 1 else o + ["  nothing wrong found"])


def where(p):
    """a place in words"""
    w = [("right" if p[0] > 0 else "left") if abs(p[0]) > .05 else "", ("top" if p[1] > 0 else "bottom") if abs(p[1]) > .05 else "", ("back" if p[2] > 0 else "front") if abs(p[2]) > .05 else ""]; return f"({p[0]:.2f}, {p[1]:.2f}, {p[2]:.2f})"


def ids(items, yaw, pitch, size=220):
    """which item is seen at each picture point (-1 = none), all items framed together. No perspective"""
    B = render.look(yaw, pitch); V = np.vstack([i.V for i in items]); c = (V.min(0) + V.max(0)) / 2; r = np.abs((V - c) @ B)[:, :2].max() * 1.03 or 1; zb, out = None, None
    for n, it in enumerate(items):
        q = (it.V - c) @ B; P = np.stack([(q[:, 0] / r + 1) * size / 2, (1 - q[:, 1] / r) * size / 2, -q[:, 2]], 1); T = P[it.F]; f = (T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 2, 0] - T[:, 0, 0]) * (T[:, 1, 1] - T[:, 0, 1]); i, z = render.raster(P, it.F[f < 0], size, size)
        if zb is None: zb, out = np.full(size * size, np.inf), np.full(size * size, -1)
        near = (i >= 0) & (z < zb); out[near] = n; zb = np.where(near, z, zb)
    return out.reshape(size, size), 2 * r / size


ROUND = [(y, p) for p in (-20, 25) for y in range(0, 360, 45)] + [(0, 89), (0, -89)]


def report(m, quick=False):
    """m: a Model (finished or not)"""
    R = Report(m.name); P = m.pieces; ms = getattr(m, "final", None) or [p["mesh"] for p in P]; names = [p["name"] for p in P]; units = [p["unit"] for p in P]; gear = hasattr(m, "rig"); rest = [_a(m.units[u].get("rest", (0, 0, 0))) for u in units]; W = [q.move(*r) for q, r in zip(ms, rest)]
    if not ms: R.fail("nothing in the model"); return R
    allV = np.vstack([q.V for q in W]); lo, hi = allV.min(0), allV.max(0); size = hi - lo; tris = sum(len(q.F) for q in ms); big = float(size.max()); R.facts.update(size="x".join(f"{a:.2f}" for a in size), tris=tris, pieces=len(P))
    # 1 every body closed, right side out, no needles
    sol = []
    for n, q in zip(names, W):
        e = np.sort(np.stack([q.F[:, [0, 1]], q.F[:, [1, 2]], q.F[:, [2, 0]]], 1).reshape(-1, 2), 1); _, c = np.unique(e, axis=0, return_counts=True); s = None
        try: s = q.solid()
        except ValueError: R.fail(f"'{n}' is not a closed body ({int((c == 1).sum())} open edges): holes show in the game. Repair: .weld(), or build it with rings()/plate()/lathe()")
        sol.append(s); T = q.V[q.F]
        if (np.cross(T[:, 0] - q.V.mean(0), T[:, 1] - q.V.mean(0)) * (T[:, 2] - q.V.mean(0))).sum() < 0: R.fail(f"'{n}' is inside out: use .flip()")
        L = np.stack([np.linalg.norm(T[:, i] - T[:, (i + 1) % 3], axis=1) for i in range(3)], 1); ar = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); thin = (ar / (L.max(1) ** 2).clip(1e-12) < .012) & (L.max(1) > big * .02)
        if thin.sum() > max(6, len(q.F) * .22): R.hint(f"'{n}': {int(thin.sum())} needle triangles, shading may flicker: .tidy() or .reduce() helps")
    # 2 floating pieces
    n = len(P); link = np.eye(n, dtype=bool); reach = max(.02, big * .004)
    for i in range(n):
        for j in range(i + 1, n):
            if units[i] != units[j] and gear: continue
            if (W[i].lo > W[j].hi + reach).any() or (W[j].lo > W[i].hi + reach).any() or sol[i] is None or sol[j] is None: continue
            link[i, j] = link[j, i] = sol[i].min_gap(sol[j], reach * 2) <= reach
    if not gear:
        if m.kind in ("prop", "building", "scenery"): low = [i for i in range(n) if W[i].lo[1] <= lo[1] + max(.06, big * .02)]; link[np.ix_(low, low)] = True         # they all stand on the ground
        g = link.copy()
        for _ in range(6): g = (g.astype(int) @ g.astype(int)) > 0
        main = max(range(n), key=lambda i: W[i].volume if hasattr(W[i], "volume") and not callable(W[i].volume) else np.prod(W[i].size)); free = tuple(getattr(m, "floats", ())); loose = [names[i] for i in range(n) if not g[main, i] and not (free and names[i].startswith(free))]        # m.floats = ("shard",): these hover on purpose
        if loose: R.fail(f"floating, touches nothing: {', '.join(loose[:6])}. Move it until it sinks {reach:.2f}+ studs into its neighbour")
    for nm, q, s in zip(names, W, sol):
        if s is not None and len(q.F) < 6000:
            k = s.decompose()
            if len(k) > 1:
                parts = sorted(k, key=lambda a: -abs(a.volume())); crumbs = [a for a in parts[1:] if abs(a.volume()) < 1e-3 * abs(parts[0].volume()) and np.ptp(_a(a.to_mesh().vert_properties)[:, :3], 0).max() < big * .03]
                if crumbs: R.warn(f"'{nm}' has {len(crumbs)} loose crumbs: keep the big part with .split()[0]")
    # 3 two faces in the same place flicker
    if not quick: _flicker(R, W, names, big, units if gear else None)
    # 4 what is never seen
    see = [i for i in range(n) if not P[i]["paint"].clear]; items = [render.Item(W[i].V, W[i].F, np.zeros((1, 3))) for i in see]; seen = np.zeros(n); 
    opened = [i.moved(*_open(m.units[units[k]])) for i, k in zip(items, see)] if any(u["hinge"] for u in m.units.values()) else None          # what lies in a chest is seen when it is open
    for y, p in ROUND[::2] if quick else ROUND:
        for I in (items, opened):
            if not I or m.kind == "building": continue
            a, px = ids(I, y, p, 200); q = np.zeros(n); q[see] = np.bincount(a[a >= 0], minlength=len(see)) * px * px; seen = np.maximum(seen, q)
    area = np.array([q.face_normals()[1].sum() for q in W]); full = lambda q: np.sort(q.size)[1:].prod()
    for i in range(n):
        if i in see and m.kind != "building" and seen[i] < full(W[i]) * .02: R.warn(f"'{names[i]}' is hidden inside other pieces ({len(ms[i].F)} triangles wasted): move it out or delete it")
    # 5 budget and Roblox limits
    if tris > m.tris * 1.08: R.warn(f"{tris} triangles, the plan was {m.tris}: finish() brings it down, or use fewer segments")
    per = {}
    for u, q in zip(units, ms): per[u] = per.get(u, 0) + len(q.F)
    if max(per.values()) > 20000: R.fail("one mesh may not have more than 20000 triangles: split it into units")
    if m.kind in LIMIT and tris > 4000 and not gear: R.fail(f"Roblox accessories may have 4000 triangles, this has {tris}")
    # 6 size, place, direction
    a, b = SIZE.get(m.kind, (.1, 999)); k = float(size.max())
    if not gear and not a <= k <= b: R.warn(f"longest side {k:.2f} studs; a {m.kind} next to a 5-stud character is normally {a}-{b}")
    if m.kind in LIMIT and (size > _a(LIMIT[m.kind]) + .01).any(): R.fail(f"{m.kind} {size.round(2)} is larger than Roblox allows {LIMIT[m.kind]}")
    for ax, v in m.want.items():
        i = "xyz".index(ax)
        if abs(size[i] - v) > .08 * v: R.warn(f"{ax} is {size[i]:.2f}, expected {v}")
    if m.kind == "character" and not getattr(m, "skeleton", None): R.warn("no skeleton: it is a statue and cannot walk, attack or be worn. Give it bones: forge.py api bones")
    if m.kind in ("prop", "building", "scenery", "character"):
        deep = big * .12 if m.kind == "scenery" else max(.03, big * .015)
        if not getattr(m, "hang", False) and not -deep <= lo[1] <= max(.03, big * .01): R.warn(f"it does not stand on the ground: lowest point y={lo[1]:.2f}. Use .stand()")
        c = (lo + hi) / 2
        if max(abs(c[0]), abs(c[2])) > big * (.12 if m.kind != "scenery" else .35) and not getattr(m, "hang", False): R.hint(f"its middle is off the origin by ({c[0]:.2f}, {c[2]:.2f}); turning and placing is easier when it is centred")
    if m.kind == "weapon": _weapon(R, m, W, names, lo, hi, size)
    # 7 shape: is it more than boxes?
    fn = np.vstack([q.face_normals()[0] for q in W]); fa = np.concatenate([q.face_normals()[1] for q in W]); flat = (np.abs(fn).max(1) > .9995) @ fa / fa.sum()
    if flat > .80 and m.kind not in ("building",): R.hint(f"{flat:.0%} of the surface is plain box sides: add bevels, taper, curves or cuts")
    vol = np.array([np.prod(np.maximum(q.size, .01)) ** (1 / 3) for q in W])
    if n >= 3 and vol.min() > vol.max() * .45: R.hint("all pieces are about the same size: good models mix big, middle and small shapes")
    if n < 3 and not gear and m.kind in ("weapon", "prop"): R.hint("only a few pieces: small details (rims, rivets, straps) make it believable")
    _symmetry(R, W, names, big)
    # 8 the picture on it
    if getattr(m, "parts", None): _skin(R, m)
    else: _colors(R, m, area)
    return R


def _open(u):
    if not u["hinge"]: return np.eye(3), np.zeros(3)
    a = math.radians((u.get("limits") or (0, 90))[1] * .8); x = _a(u["hinge"]) / np.linalg.norm(u["hinge"]); K = _a([[0, -x[2], x[1]], [x[2], 0, -x[0]], [-x[1], x[0], 0]]); M = np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K; return M, _a(u["pivot"]) - M @ _a(u["pivot"])


def _flicker(R, W, names, big, units):
    rng = np.random.default_rng(3); T = [q.V[q.F] for q in W]; N = [q.face_normals() for q in W]; bad = {}
    for i in range(len(W)):
        p = N[i][1]; tot = p.sum(); k = int(min(900, 150 + tot / (big * .03) ** 2)); f = rng.choice(len(p), k, p=p / tot); u = rng.random((k, 2)); u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u); X = T[i][f, 0] + (T[i][f, 1] - T[i][f, 0]) * u[:, :1] + (T[i][f, 2] - T[i][f, 0]) * u[:, 1:]; n = N[i][0][f]
        for j in range(len(W)):
            if j == i or (units and units[i] != units[j]) or (W[i].lo > W[j].hi + .002).any() or (W[j].lo > W[i].hi + .002).any(): continue
            q = np.flatnonzero((X > W[j].lo - .002).all(1) & (X < W[j].hi + .002).all(1))
            if not len(q): continue
            t = T[j]; m = N[j][0]; hit = 0
            for s in range(0, len(q), 200):
                g = q[s:s + 200]; same = (n[g] @ m.T) > .9995; d = np.abs((X[g] * n[g]).sum(1)[:, None] - np.einsum("ij,kj->ki", t[:, 0], n[g])); a, b = np.nonzero(same & (d < max(.0015, big * .0004)))
                if not len(a): continue
                x = X[g][a]; tr = t[b]; nn = m[b]; ok = np.ones(len(a), bool)
                for e in range(3): ok &= (np.cross(tr[:, (e + 1) % 3] - tr[:, e], x - tr[:, e]) * nn).sum(1) > 1e-9
                hit += len(np.unique(a[ok]))
            if hit > max(2, k * .004): bad[tuple(sorted((names[i], names[j])))] = max(bad.get(tuple(sorted((names[i], names[j]))), 0), hit / k * tot)
    for (a, b), v in sorted(bad.items(), key=lambda t: -t[1])[:5]:
        if v > (big * .02) ** 2: R.warn(f"'{a}' and '{b}' have faces in exactly the same place ({v:.2f} square studs): they will flicker. Move one by 0.01-0.02 or fuse them")


def _weapon(R, m, W, names, lo, hi, size):
    if not m.hold: R.fail("a weapon needs m.grip(): the place where the palm sits"); return
    g = m.hold["at"]
    shield = size.argmin() == 2
    if shield: pass
    elif size.argmax() != 2: R.warn("the long side of a weapon should lie along Z (it points to -Z in the hand)")
    elif -lo[2] - g[2] * -1 < (hi[2] - g[2]): R.warn("the longer end points backwards: turn it with .turn(y=180), the working end must look to -Z")
    near = [];
    for n, q in zip(names, W):
        if not q.lo[2] < g[2] < q.hi[2]: continue
        A = q.V[q.F].reshape(-1, 3); B = q.V[q.F[:, [1, 2, 0]]].reshape(-1, 3); s = (A[:, 2] - g[2]) * (B[:, 2] - g[2]) < 0; t = ((g[2] - A[s, 2]) / (B[s, 2] - A[s, 2]))[:, None]; X = (A[s] + (B[s] - A[s]) * t)[:, :2] - g[:2]                       # the cut through the piece at the palm
        if len(X) and np.abs(X.mean(0)).max() < .35: near.append((n, np.abs(X).max(0)))
    if not near: R.fail(f"nothing at the grip {where(g)}: the hand holds air")
    else:
        w = np.max([a for _, a in near], 0) * 2
        if min(w) > .55: R.warn(f"the grip is {min(w):.2f} studs thick: a Roblox hand (1 stud) holds .18-.40 well")
        if max(w) < .13: R.hint(f"the grip is only {max(w):.2f} studs thin")
    if "OffHand" in m.sockets and not .35 <= np.linalg.norm(m.sockets["OffHand"][0] - g) <= 2.6: R.warn("the second hand is out of reach: keep it .4-2 studs from the first")
    if not shield and "Tip" not in m.sockets and "Muzzle" not in m.sockets: R.hint("add m.socket('Tip', ...) so that trails and hits know where the end is")
    bl = [q for n, q in zip(names, W) if "blade" in n and "neck" not in n]; gd = [q for n, q in zip(names, W) if n.startswith("guard") or n == "tsuba"]
    if bl and gd:
        b, u = bl[0].size, gd[0].size
        if max(b[0], b[1]) > 1.4 * min(b[0], b[1]) and max(u[0], u[1]) > 1.3 * min(u[0], u[1]) and (b[0] > b[1]) != (u[0] > u[1]): R.fail("the guard lies across the flat side of the blade: turn it 90 degrees round Z, it must run in the plane of the edges")
        if b[0] > b[1]: R.warn("the blade lies flat in the hand: its edges should look down and up (Y), its flat side to X")


def _symmetry(R, W, names, big):
    from shapes import _nearest
    for n, q in zip(names, W):
        if len(q.V) > 2500: continue
        c = 0 if abs(q.lo[0] + q.hi[0]) < q.size[0] * .06 else None
        if c is None: continue
        d = _nearest(q.V * [-1, 1, 1], q.V); d = d[0] if isinstance(d, tuple) else d; far = float(np.max(d)) / big; many = float((d > big * .012).mean())
        if .004 < many < .10 and far < .06: R.hint(f"'{n}' is almost the same left and right, but not quite ({far * big:.2f} studs off): use .mirror('x') if it should be equal")


def _lum(c): return float(_a(c) ** 2.2 @ _a([.2126, .7152, .0722]))


def _colors(R, m, area):
    L = np.array([_lum(p["paint"].color) for p in m.pieces]) ** .45; w = area / area.sum()
    if len(L) > 2 and (L * w).sum() and np.sqrt(((L - (L * w).sum()) ** 2 * w).sum()) < .035 and len({tuple(np.round(p["paint"].color, 2)) for p in m.pieces}) > 1: R.hint("all colours are equally bright: make one part clearly lighter or darker so that the eye finds the important place")
    if (L * w).sum() < .16: R.warn("very dark all over: details disappear in the game")


def _skin(R, m):
    tex = []; mem = 0
    for q in m.parts:
        if "twin" in q: continue
        c = q["maps"]["color"]; a = q["uv"]; e1, e2 = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]; flip = (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]); tex.append(q["texel"]); mem += np.prod(q["size"])
        if (a < -1e-6).any() or (a > 1 + 1e-6).any(): R.fail(f"{q['name']}: picture coordinates leave the picture")
        if np.isnan(c).any(): R.fail(f"{q['name']}: broken colours")
        used = _a(render.sample(c, a.mean(1))); lum = used ** 2.2 @ _a([.2126, .7152, .0722]); T = q["V"][q["F"]]; ar = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); dark = float((lum < .012) @ ar / ar.sum())
        if dark > .6 and np.nanmean(q["maps"]["metal"]) > .3: R.warn(f"{q['name']}: {dark:.0%} of it is nearly black. Metal looks at its surroundings: use a lighter colour")
    low = min(tex); R.facts.update(sharp=f"{low:.0f}px/stud", picture="+".join(f"{q['size'][0]}x{q['size'][1]}" for q in m.parts if "twin" not in q)[:60]); want = dict(building=14, scenery=16, prop=34, character=40).get(m.kind, 55)
    if low < want: R.warn(f"the picture is coarse: {low:.0f} pixels per stud (good: {want}+). Use a larger texture=, or fewer studs")
    if mem > 4 * 1024 * 1024: R.warn("more than four 1024 pictures: heavy for phones")


def worn_report(g, rig="R6", items=None):
    """clothes on the body: does the body poke through, are the eyes free, does anything stand far off?"""
    m = g.models[rig]; R = report(m); f = body.frames(rig, "stand"); B = body.items(rig, "stand"); parts = items or g.items(rig, "stand"); n = len(B); eyes = next(i for i in range(n) if len(B[i].F) > 40 and B[i].color.max() < .2); names = {p["unit"] for p in m.parts}; head = [p["name"] for p in m.pieces if p["unit"] == "Head"]
    base, _ = ids(B, 0, 0, 260); now, _ = ids(B + parts, 0, 0, 260); e0, e1 = (base == eyes).sum(), (now == eyes).sum(); hi = np.vstack([i.V for i in B + parts]); hb = np.vstack([i.V for i in B]); e1 = e1 * (np.ptp(hi, 0).max() / np.ptp(hb, 0).max()) ** 2 if e0 else 0
    closed = any(k in " ".join(head) for k in ("helmet", "mask", "visor"))
    if e0 and e1 < e0 * (.12 if closed else .55): R.warn(f"the face is hidden: only {e1 / e0:.0%} of the eyes can be seen from the front ({', '.join(head)[:60]})")
    if head:                                                                          # skin that shows through the top or the back of a hat, helmet or hair
        for y, p, w in ((0, 80, "top"), (180, 45, "back, above"), (120, 40, "right side, above"), (-120, 40, "left side, above")):
            a, px = ids(B + parts, y, p, 260); hx = [i for i in range(n) if len(B[i].F) > 60][0]; hid = [i for i in range(n) if np.allclose(B[i].color, body.SKIN) and B[i].V[:, 1].min() > f["Head"][1][1] - .7]; S, G = np.isin(a, hid), a >= n; round_ = np.logical_and.reduce([np.maximum.accumulate(G, 0), np.maximum.accumulate(G[::-1], 0)[::-1], np.maximum.accumulate(G, 1), np.maximum.accumulate(G[:, ::-1], 1)[:, ::-1]]); s = (S & round_).sum() * px * px          # skin with the piece on all four sides of it
            if s > .05 and any(k in " ".join(head) for k in ("helmet", "hair", "hood", "cap", "hat")): R.warn(f"the head pokes through at the {w} ({s:.2f} square studs): make the piece {0.03:.2f} larger there")
    for p, it in zip(m.parts, parts):
        c, size = f[p["unit"]][1], _a(f[p["unit"]][2]); near = np.abs(it.V - c) - size / 2; gap = np.maximum(near, 0); d = np.linalg.norm(gap, axis=1).min()
        if d > .06: R.fail(f"{p['name']}: floats {d:.2f} studs away from the body")
        inside = (near < -.10).all(1).mean()
        if inside > .5: R.warn(f"{p['name']}: {inside:.0%} of its corners are inside the body and cannot be seen")
    return R


def compare(items, picture, yaw=0, pitch=0, size=360):
    """how well the outline fits a reference picture (transparent or plain background): (overlap 0..1, words, side-by-side image)"""
    from PIL import Image
    im = picture if isinstance(picture, Image.Image) else Image.open(picture); A = _a(np.asarray(im.convert("RGBA"))) / 255; bg = np.median(np.vstack([A[0, :, :3], A[-1, :, :3], A[:, 0, :3], A[:, -1, :3]]), 0); mask = A[..., 3] > .5 if (A[..., 3] < .5).mean() > .02 else np.abs(A[..., :3] - bg).max(2) > .10
    def frame(M):
        y, x = np.nonzero(M); M = M[y.min():y.max() + 1, x.min():x.max() + 1]; k = size / max(M.shape); o = np.asarray(Image.fromarray((M * 255).astype(np.uint8)).resize((max(1, int(M.shape[1] * k)), max(1, int(M.shape[0] * k))), Image.BOX)) > 127; O = np.zeros((size, size), bool); y0, x0 = (size - o.shape[0]) // 2, (size - o.shape[1]) // 2; O[y0:y0 + o.shape[0], x0:x0 + o.shape[1]] = o; return O, M.shape[1] / M.shape[0]
    a, _ = ids(items, yaw, pitch, 500); (X, rx), (Y, ry) = frame(a >= 0), frame(mask); iou = (X & Y).sum() / (X | Y).sum(); w = [f"the outline fits {iou:.0%}", f"width/height {rx:.2f}, the picture {ry:.2f}"]
    for i, n in enumerate(("top", "upper middle", "lower middle", "bottom")):
        s = slice(i * size // 4, (i + 1) * size // 4); d = (X[s].sum() - Y[s].sum()) / max(Y[s].sum(), 1)
        if abs(d) > .10: w.append(f"{n}: {abs(d):.0%} too {'wide' if d > 0 else 'narrow'}")
    O = np.zeros((size, size, 3)); O[X & Y] = (.75, .78, .8); O[X & ~Y] = (.95, .35, .25); O[~X & Y] = (.25, .55, .95); return iou, "; ".join(w) + "   (red = too much, blue = missing)", Image.fromarray((O * 255).astype(np.uint8))
