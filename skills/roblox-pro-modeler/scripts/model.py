"""A Model collects pieces (a body and its paint), then finish() makes one game-ready thing of them: triangle budget, skin map, painted pictures, contact shadows."""
import io, math, os, pickle, zlib
import numpy as np
from shapes import Mesh, _a, rot, aim
from paint import Paint, Spot, plain, rgb
import deps, render, unwrap

ALL = []                    # every Model a recipe makes


def _shut(m):
    """a body without a border: every edge has two faces"""
    V = np.unique(np.round(m.V, 4), axis=0, return_inverse=True)[1].reshape(-1); F = V[m.F]; E = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); E = E[E[:, 0] != E[:, 1]]; n = np.unique(E, axis=0, return_counts=True)[1]; return (n == 1).mean() < .02
class Model:
    """kind: weapon, prop, hat, hair, face, back, waist, shoulder, neck, front, armor, building, scenery, character. It sets the budget and what the checker looks for.
    Weapons: the grip at the origin, the working end towards -Z (so the animator skill can hold it)."""
    BUDGET = dict(weapon=4000, prop=3000, hat=4000, hair=4000, face=2500, back=4000, waist=3000, shoulder=3000, neck=2500, front=3000, armor=6000, building=16000, scenery=8000, character=9000)
    def __init__(s, name, kind="prop", tris=None, texture=None, about=""):
        s.name, s.kind, s.tris, s.texture, s.about = name, kind, tris or s.BUDGET.get(kind, 4000), texture, about; s.hang = False                 # hang: it is fixed to a wall or a ceiling, so it need not stand on the ground
        s.pieces, s.units, s.sockets, s.lamps, s.effects, s.hold, s.notes = [], {"Main": dict(pivot=_a([0, 0, 0]), parent=None, hinge=None)}, {}, [], [], None, []; s.want = {}; s.twins = {}; s.pages = 1; s.grown = 1.0; ALL.append(s)             # pages: 2 or 3 spreads the skin of a hero piece over that many pictures (sharper, more memory)
    def add(s, name, mesh, paint=None, unit="Main", sharp=1.0):
        """one piece. unit: pieces of another unit move on their own (a lid, a wheel). sharp: 2 = twice as fine a picture on this piece (a face, an emblem)"""
        if unit not in s.units: s.units[unit] = dict(pivot=_a([0, 0, 0]), parent="Main", hinge=None)
        mesh = mesh.mesh() if hasattr(mesh, "f") else mesh; T = mesh.V[mesh.F]
        if (np.cross(T[:, 0], T[:, 1]) * T[:, 2]).sum() < 0 and _shut(mesh): mesh = mesh.flip()       # it was inside out. An open sheet (land, cloth) has no inside: it stays as its maker made it
        s.pieces.append(dict(name=name, mesh=mesh, paint=paint or plain(), unit=unit, sharp=sharp)); return mesh
    def unit(s, name, pivot=(0, 0, 0), parent="Main", hinge=None, limits=None):
        """a part that moves by itself, turning round `pivot`. hinge = its axis, limits = (from, to) in degrees"""
        s.units[name] = dict(pivot=_a(pivot), parent=parent, hinge=hinge, limits=limits); return name
    def grip(s, at=(0, 0, 0), hand="R", second=None, turn=0):
        """where the palm holds it (the weapon points along -Z from there). second: where the other hand goes.
        turn: degrees the weapon tips in the hand. 0 = across the arm (swords), -90 = along the arm, so that it aims where the arm points (guns)"""
        s.hold = dict(at=_a(at), hand=hand, turn=turn); s.sockets["Grip"] = (_a(at), _a([0, 0, -1]))
        if second is not None: s.sockets["OffHand"] = (_a(second), _a([0, 0, -1]))
    def socket(s, name, at, direction=(0, 1, 0)): s.sockets[name] = (_a(at), _a(direction))         # an Attachment: Tip, Muzzle, TrailTop, TrailBottom, Flame ...
    def lamp(s, at, color="#ffd9a0", bright=1.0, reach=12, unit="Main"): s.lamps.append(dict(at=_a(at), color=rgb(color), bright=bright, reach=reach, unit=unit))
    def effect(s, socket, name): s.effects.append((socket, name))                                     # an effect recipe that plays at a socket
    skeleton = None
    def bones(s, plan="beast"):
        """a skeleton inside, so that the skin bends and it moves (bones.py): plan man, beast, bird or pet"""
        import bones; s.skeleton = bones.Skeleton(plan); return s.skeleton
    def moves(s, book=None):
        """the clips of its skeleton: {name: clip}. book: a file of moves written by roblox-pro-animator"""
        import bones; o = bones.moves(s); [o.update({k: bones.person(s.skeleton, c, k)}) for k, c in bones.book(book).items()] if book else None; return o
    def stand(s, y=0.0):
        """moves the whole model (pieces, sockets, lamps, hinges) so that its lowest point is at y"""
        d = _a([0, y - min(p["mesh"].lo[1] for p in s.pieces), 0])
        for p in s.pieces: p["mesh"] = p["mesh"].move(*d)
        if s.skeleton: s.skeleton.moved(d)
        s.sockets = {k: (a + d, b) for k, (a, b) in s.sockets.items()}; [l.update(at=l["at"] + d) for l in s.lamps]
        for u in s.units.values(): u["pivot"] = u["pivot"] + (d if u["hinge"] is not None else 0)
        return s
    def expect(s, **size): s.want.update(size)                                                        # expect(x=2, y=5): the checker compares
    def body(s, unit=None): from shapes import join; return join(*[p["mesh"] for p in s.pieces if unit in (None, p["unit"])])
    @property
    def size(s): return s.body().size

    # ---------------------------------------------------------------- draft: quick look without painted pictures
    def draft(s, ao=True):
        out = []; allm = s.body(); sky = render.Sky(allm.V, allm.F, 24, 120)
        for p in s.pieces:
            m, q = p["mesh"], p["paint"]; o = sky.see(m.V, m.point_normals()) if ao else None; out.append(render.Item(m.V, m.F, m.corner_normals(), color=q.color, rough=q.rough, metal=q.metal, glow=q.glow, clear=q.clear, ao=o))
        return out

    # ---------------------------------------------------------------- the real thing
    def finish(s, texture=None):
        """-> list of parts: dict(name, unit, V, F, N, uv, maps, pivot, clear, material, texel)"""
        kept = _kept(s, texture)
        if kept and kept.load(s): return s.parts
        light = deps.LIGHT; s.tris = min(s.tris, 7000) if light else s.tris; s.pages = 1 if light else s.pages; T = min(texture or s.texture or 1024, 512 if light else 4096); auto = not (texture or s.texture); ms = [p["mesh"].weld(1e-6) for p in s.pieces]; n = np.array([len(m.F) for m in ms])
        if n.sum() > s.tris:
            big = n > 160; room = s.tris * .985 - n[~big].sum()
            if big.any() and room > 100:
                ms = [m.reduce(max(120, int(len(m.F) * room / n[big].sum()))) if b else m for m, b in zip(ms, big)]; s.notes.append(f"{n.sum()} triangles were brought down to {sum(len(m.F) for m in ms)}")
        s.final = ms; rest = [_a(s.units[p["unit"]].get("rest", (0, 0, 0))) for p in s.pieces]; s.ao_turn = {k: _opened(u) for k, u in s.units.items()}; allV = np.vstack([m.V @ s.ao_turn[p["unit"]][0].T + s.ao_turn[p["unit"]][1] + r for m, r, p in zip(ms, rest, s.pieces)]); allF = np.vstack([m.F + k for m, k in zip(ms, np.cumsum([0] + [len(m.V) for m in ms]))]); jobs = {}; sky = None; A_ = [m.face_normals()[1].sum() for m in ms]; k0 = math.sqrt(T * T * .45 * s.pages / max(sum(a * p["sharp"] ** 2 for a, p in zip(A_, s.pieces)), 1e-9))
        fine = [p["sharp"] if p["sharp"] < 1.5 else float(np.clip(120 / (max(m.size) * k0), p["sharp"], 6)) for p, m in zip(s.pieces, ms)]                              # an eye or an emblem always gets about 120 picture points across
        for i, p in enumerate(s.pieces): jobs.setdefault((p["unit"], p["paint"].clear > 0 and round(p["paint"].clear, 2)), []).append(i)
        if s.pages > 1:                                                                # the largest unit is shared out over several pictures, fine pieces together
            big = max(jobs, key=lambda k: sum(A_[i] for i in jobs[k])); L = sorted(jobs.pop(big), key=lambda i: -fine[i] / max(A_[i], 1e-6) ** .3); tot = sum(A_[i] * fine[i] ** 2 for i in L); run = 0
            for i in L: jobs.setdefault((*big, min(s.pages - 1, int(run / tot * s.pages))), []).append(i); run += A_[i] * fine[i] ** 2
        sky = render.Sky(allV, allF); parts = []; area = {k: sum(A_[i] * fine[i] ** 2 for i in v) for k, v in jobs.items()}; s.fine = fine; top = max(area.values())
        done = {}
        for key, idx in jobs.items():
            tw = s.twins.get(key[0])
            if tw and (tw, key[1]) in done: parts.append(s._mirror(done[(tw, key[1])], key[0])); continue                 # the left arm is the right arm in a mirror: same picture
            t = T
            if auto:                                                                  # sharp enough for its kind, not more: big pictures cost memory
                want = dict(building=40, scenery=24, prop=60, character=90, armor=100).get(s.kind, 150) / s.grown ** .4
                while t > 128 and math.sqrt(t * t * .5 / area[key]) > want * 1.35: t //= 2
            while t > 128 and area[key] < top * (t / T) ** 2 * .4: t //= 2
            done[key] = s._bake(key, idx, ms, sky, t); parts.append(done[key])
        s.parts = parts
        if kept: kept.save(s)
        return parts
    @staticmethod
    def _mirror(q, unit): f = _a([-1, 1, 1]); r = [0, 2, 1]; return dict(q, name=unit + ("Glass" if q["clear"] else ""), unit=unit, V=q["V"] * f, F=q["F"][:, r], N=(q["N"] * f)[:, r], uv=q["uv"][:, r], twin=q["name"])
    def _bake(s, key, idx, ms, sky, T):
        off = np.cumsum([0] + [len(ms[i].V) for i in idx]); V = np.vstack([ms[i].V for i in idx]); R = np.vstack([ms[i].R for i in idx]); F = np.vstack([ms[i].F + o for i, o in zip(idx, off)]); N = np.vstack([ms[i].corner_normals() for i in idx]); G = np.concatenate([np.full(len(ms[i].F), j) for j, i in enumerate(idx)]); W = np.concatenate([np.full(len(ms[i].F), s.fine[i]) for i in idx])
        uv, k, islands, isle = unwrap.unwrap(V, F, T, G, pad=max(3, T // 256), weight=W); P2 = np.stack([uv[..., 0] * T, (1 - uv[..., 1]) * T, np.zeros(uv.shape[:2])], 2).reshape(-1, 3); F2 = np.arange(len(P2)).reshape(-1, 3); ids, _ = render.raster(P2, F2, T, T); pix = np.flatnonzero(ids >= 0); tri = ids[pix]; w = render.bary(P2, F2, (pix, tri), T).clip(0, 1); w /= w.sum(1, keepdims=True)
        dot = lambda A: np.einsum("ij,ijk->ik", w, A); P = dot(V[F[tri]]); Rp = dot(R[F[tri]]); Np = dot(N[tri]); Np /= np.linalg.norm(Np, axis=1, keepdims=True).clip(1e-9)
        # contact shadows on every second picture point
        sub = np.flatnonzero((pix % T % 2 == 0) & (pix // T % 2 == 0)); ao = np.full(T * T, np.nan, np.float32); fn, _ = Mesh(V, F).face_normals(); oM, ot = s.ao_turn[key[0]]; ao[pix[sub]] = sky.see(P[sub] @ oM.T + ot + _a(s.units[key[0]].get("rest", (0, 0, 0))), (fn[tri[sub]] * .5 + Np[sub] * .5) @ oM.T); ao = ao.reshape(T, T)[::2, ::2]
        lab = np.full(T * T, -1); lab[pix] = isle[tri]; lab = lab.reshape(T, T)[::2, ::2]
        for _ in range(4): ao = _blur(ao, lab)
        ao = _spread(np.repeat(np.repeat(ao, 2, 0), 2, 1), 3)[pix // T, pix % T]; ao = np.where(np.isnan(ao), 1, ao)
        edge, gap = s._edges(V, F, fn, tri, w, pix, T, k, np.concatenate([np.full(len(ms[i].F), ms[i].angle) for i in idx])); out = {n: np.zeros((T * T, 3) if n == "color" else T * T, np.float32) for n in ("color", "rough", "metal", "glow", "bump")}
        for j, i in enumerate(idx):
            q = np.flatnonzero(G[tri] == j)
            if not len(q): continue
            m = ms[i]; g = s.grown; sp = Spot(P[q] / g, Rp[q] / g, Np[q], ao[q], edge[q] / g, gap[q] / g, (m.lo / g, m.hi / g), i * 7 + 1); sp.px = 1 / (np.mean(k) * s.fine[i] * g); s.pieces[i]["paint"].apply(sp)
            for n in out: out[n][pix[q]] = getattr(sp, n)
        bump = np.full(T * T, np.nan, np.float32); bump[pix] = out["bump"][pix]; bump = bump.reshape(T, T); kg = k * s.grown; gx = (np.roll(bump, -1, 1) - np.roll(bump, 1, 1)) / 2 * kg; gy = (np.roll(bump, -1, 0) - np.roll(bump, 1, 0)) / 2 * kg; gx, gy = np.nan_to_num(gx).clip(-1.5, 1.5), np.nan_to_num(gy).clip(-1.5, 1.5); nm = np.stack([-gx, gy, np.ones_like(gx)], 2); nm /= np.linalg.norm(nm, axis=2, keepdims=True); maps = {}
        for n in ("color", "rough", "metal", "glow"):
            A = out[n].reshape((T, T, 3) if n == "color" else (T, T)); mask = (ids < 0).reshape(T, T); A = A.astype(np.float32).copy(); A[mask] = np.nan; A = _spread(A, 6 if T > 256 else 3); maps[n] = np.where(np.isnan(A), np.nanmean(A[~mask], 0) if n == "color" else .5 if n == "rough" else 0, A)
        maps["normal"] = nm * .5 + .5; paints = [s.pieces[i]["paint"] for i in idx]; flat = float(np.abs(nm[..., :2]).max()) < .02
        if flat: maps.pop("normal")
        if maps["glow"].max() < .01: maps.pop("glow")
        else: maps["glow_power"] = 1.4
        used = (pix.max() // T + 1) / T; crop = 4 if used < .245 else 2 if used < .495 else 1          # a half empty picture is cut in half
        if crop > 1: maps = {n: (A[:T // crop] if n != "glow_power" else A) for n, A in maps.items()}; uv = uv.copy(); uv[..., 1] = 1 - (1 - uv[..., 1]) * crop
        mat = max(set(p.roblox for p in paints), key=[p.roblox for p in paints].count); clear = key[1] or 0; page = key[2] if len(key) > 2 else 0
        return dict(name=(key[0] if not clear else key[0] + "Glass") + (f"Skin{page + 1}" if page else ""), unit=key[0], V=V, F=F, N=N, uv=uv, maps=maps, clear=clear, material=mat, texel=k, islands=islands, size=(T, T // crop), fill=len(pix) * crop / T / T, pieces=[s.pieces[i]["name"] for i in idx], group=G)
    @staticmethod
    def _edges(V, F, fn, tri, w, pix, T, k, soft):
        T3 = V[F]; L = np.stack([np.linalg.norm(T3[:, 2] - T3[:, 1], axis=1), np.linalg.norm(T3[:, 0] - T3[:, 2], axis=1), np.linalg.norm(T3[:, 1] - T3[:, 0], axis=1)], 1); H = np.linalg.norm(np.cross(T3[:, 1] - T3[:, 0], T3[:, 2] - T3[:, 0]), axis=1, keepdims=True) / L.clip(1e-9)
        key = np.unique(np.round(V, 5), axis=0, return_inverse=True)[1].ravel()[F]; E = np.sort(np.stack([key[:, [1, 2]], key[:, [2, 0]], key[:, [0, 1]]], 1).reshape(-1, 2), 1); c = E[:, 0].astype(np.int64) * (key.max() + 1) + E[:, 1]; o = np.argsort(c, kind="stable"); s_ = np.flatnonzero(c[o][1:] == c[o][:-1]); a, b = o[s_], o[s_ + 1]; fa, fb = a // 3, b // 3; ang = np.degrees(np.arccos((fn[fa] * fn[fb]).sum(1).clip(-1, 1))); ha, hb = H.ravel()[a], H.ravel()[b]; opp = V[F[fb, b % 3]] - V[F[fa, (a % 3 + 1) % 3]]; out = (opp * fn[fa]).sum(1) < 0
        kind = np.zeros(len(F) * 3, int); sharp = (ang > 24) & ((ang > soft[fa]) | (np.maximum(ha, hb) > 2.2 * np.minimum(ha, hb))); kind[a[sharp & out]] = kind[b[sharp & out]] = 1; kind[a[sharp & ~out]] = kind[b[sharp & ~out]] = 2; kind = kind.reshape(-1, 3); d = w * H[tri]; res = []
        for kd in (1, 2):
            v = np.where(kind[tri] == kd, d, 9).min(1).astype(np.float32); A = np.full(T * T, 9, np.float32); A[pix] = v; A = A.reshape(T, T); inside = np.zeros(T * T, bool); inside[pix] = True; inside = inside.reshape(T, T); st = 1 / k
            for _ in range(10):
                B = A
                for ax, r in ((0, 1), (0, -1), (1, 1), (1, -1)): B = np.minimum(B, np.roll(A, r, ax) + st)
                for r1 in (1, -1):
                    for r2 in (1, -1): B = np.minimum(B, np.roll(A, (r1, r2), (0, 1)) + st * 1.414)
                A = np.where(inside, B, 9)
            res.append(A.ravel()[pix].astype(float))
        return res
    def items(s, turn=None):
        """for the picture maker. turn: {unit: degrees} opens lids and turns wheels"""
        out = []
        for p in s.parts:
            it = render.Item(p["V"], p["F"], p["N"], p["uv"], p["maps"], clear=p["clear"], rough=.1 if p["clear"] else .5); u = s.units[p["unit"]]
            if turn and p["unit"] in turn and u["hinge"]:
                ax = _a(u["hinge"]) / np.linalg.norm(u["hinge"]); a = math.radians(turn[p["unit"]]); K = _a([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); M = np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K; it = it.moved(M, u["pivot"] - M @ u["pivot"])
            out.append(it)
        return sorted(out, key=lambda i: i.clear)
    def lights(s): return [(l["at"], l["color"], l["bright"], l["reach"]) for l in s.lamps]


def paint_all(models, workers=6):
    """finishes many models at once. Ready ones (from props, wild, town, beasts, relics) are painted by helper programs side by side and then read from disk"""
    import json, subprocess, sys
    from concurrent.futures import ThreadPoolExecutor
    L = [m for m in dict.fromkeys(models) if not hasattr(m, "parts")]; new = []
    for m in L:
        k = _kept(m, None)
        if k and k.load(m): continue
        new.append(m)
    def one(m):
        r = getattr(m, "recipe", None)
        if r and len(new) > 2 and _kept(m, None):
            try: subprocess.run([sys.executable, "-W", "ignore", os.path.abspath(__file__), json.dumps(r)], check=True, capture_output=True, timeout=600)
            except Exception: pass
        m.finish()
    if new: 
        with ThreadPoolExecutor(deps.hands(min(workers, max(1, (os.cpu_count() or 4) // 2)))) as ex: list(ex.map(one, sorted(new, key=lambda m: -m.tris)))
    return models


class _Safe(pickle.Unpickler):
    """opens the disk cache, but only plain data, numpy arrays and this skill's own mesh classes: a changed cache file cannot start a program"""
    def find_class(s, mod, name):
        if "." not in name:
            if mod.split(".")[0] == "numpy" and name in ("_reconstruct", "scalar", "ndarray", "dtype", "_frombuffer"): return super().find_class(mod, name)
            if mod in ("shapes", "paint", "detail"):
                o = super().find_class(mod, name)
                if isinstance(o, type) and o.__module__ == mod: return o
        raise pickle.UnpicklingError(f"not allowed in the cache: {mod}.{name}")


class _kept:
    """painted ready-made things are remembered on disk (made/ in the helper folder), so the second scene with the same house is there at once. Only for untouched models from props/arms recipes with a `key`"""
    def __new__(c, m, texture): return super().__new__(c) if getattr(m, "key", None) and m.key[1] == len(m.pieces) else None
    def __init__(s, m, texture): import hashlib, deps; s.dir = os.path.join(deps.HOME, "made"); s.path = os.path.join(s.dir, f"{m.name}-{hashlib.sha1(repr((m.key[0], texture, m.texture, m.tris) + (('light',) if deps.LIGHT else ())).encode()).hexdigest()[:16]}.bin")
    def load(s, m):
        try: d = _Safe(io.BytesIO(zlib.decompress(open(s.path, "rb").read()))).load(); os.utime(s.path)
        except Exception: return False
        for p in d["parts"]: p["maps"] = {n: A.astype(np.float32) / 255 if isinstance(A, np.ndarray) else A for n, A in p["maps"].items()}
        m.parts, m.final, m.notes = d["parts"], d["final"], d["notes"]; return True
    def save(s, m):
        try:
            os.makedirs(s.dir, exist_ok=True); small = [dict(p, maps={n: (A.clip(0, 1) * 255 + .5).astype(np.uint8) if isinstance(A, np.ndarray) else A for n, A in p["maps"].items()}) for p in m.parts]; tmp = f"{s.path}.{os.getpid()}"; open(tmp, "wb").write(zlib.compress(pickle.dumps(dict(parts=small, final=m.final, notes=m.notes)), 1)); os.replace(tmp, s.path)
            L = sorted((os.path.getmtime(f), os.path.getsize(f), f) for f in (os.path.join(s.dir, n) for n in os.listdir(s.dir) if n.endswith(".bin"))); big = sum(l[1] for l in L)
            while big > 5e8 and len(L) > 1: big -= L[0][1]; os.remove(L.pop(0)[2])                      # never more than 500 MB, the oldest go first
        except OSError: pass


def _opened(u):
    """a lid or a door (a hinge with limits) half open"""
    if not u.get("hinge") or not u.get("limits"): return np.eye(3), np.zeros(3)
    a = math.radians(u["limits"][1] * .8); x = _a(u["hinge"]) / np.linalg.norm(u["hinge"]); K = _a([[0, -x[2], x[1]], [x[2], 0, -x[0]], [-x[1], x[0], 0]]); M = np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K; return M, _a(u["pivot"]) - M @ _a(u["pivot"])


def _spread(A, times):
    """fills empty picture points (nan) from their neighbours, so that island borders never bleed"""
    A = A.copy()
    for _ in range(times):
        bad = np.isnan(A if A.ndim == 2 else A[..., 0])
        if not bad.any(): break
        tot = np.zeros_like(A); n = np.zeros(A.shape[:2], np.float32)
        for ax, r in ((0, 1), (0, -1), (1, 1), (1, -1)): B = np.roll(A, r, ax); ok = ~np.isnan(B if B.ndim == 2 else B[..., 0]); tot += np.where(ok if B.ndim == 2 else ok[..., None], B, 0); n += ok
        q = bad & (n > 0); A[q] = tot[q] / (n[q] if A.ndim == 2 else n[q][:, None])
    return A
def _blur(A, L):
    """softens inside each island only, so that one island never throws its shade on its neighbour in the picture"""
    tot = np.nan_to_num(A); n = (~np.isnan(A)).astype(np.float32)
    t0, n0 = tot, n
    for ax, r in ((0, 1), (0, -1), (1, 1), (1, -1)): same = np.roll(L, r, ax) == L; tot = tot + np.roll(t0, r, ax) * same; n = n + np.roll(n0, r, ax) * same
    return np.where(np.isnan(A), np.nan, tot / n.clip(1e-6))


if __name__ == "__main__":                                                            # a helper of paint_all: builds one ready thing and leaves it on disk
    import json, sys; mod, name, a, k = json.loads(sys.argv[1]); import importlib; tup = lambda v: tuple(map(tup, v)) if isinstance(v, list) else v; getattr(importlib.import_module(mod), name)(*map(tup, a), **{n: tup(v) for n, v in k.items()}).finish()
