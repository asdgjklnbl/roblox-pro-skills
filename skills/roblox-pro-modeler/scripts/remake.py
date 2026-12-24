"""Takes a model from the user's own game and builds it again, better.   forge.py upgrade house.studio.json --level 2 -o out
read(path)            -> list of parts as written by assets/ReadModel.luau
judge(parts)          -> what is weak, in plain words, with numbers
model(parts, level)   -> a Model: level 1 = rounded edges, painted materials, contact shadows; 2 = and the detail each material deserves (boards, joints, plates); 3 = and small bodies (rivets, caps, chips, trim)
                         from level 2 on it knows what a part is (role): roofs get tiles and boards, walls plaster, plinth and beams, windows frames, doors boards and iron, trees leaves
The place, the size and the colours stay the user's. Say what you changed. For a real redesign, use the old model as the plan: same outline and size, new recipe."""
import json, math
import numpy as np
from shapes import *
from shapes import _a, m3
from model import Model
import detail as D, paint as p
from paint import rgb, shift

def read(path): d = json.load(open(path, encoding="utf-8")) if isinstance(path, str) else path; return d
def _hex(c): return "#" + c.lstrip("#")
WOOD, METAL, STONE = ("Wood", "WoodPlanks"), ("Metal", "DiamondPlate", "CorrodedMetal", "Foil"), ("Slate", "Concrete", "Granite", "Rock", "Basalt", "Limestone", "Sandstone", "Pavement", "Asphalt", "Marble", "Pebble", "Salt", "CeramicTiles")

def _shape(e, bevel):
    """a rounded body for one part, at its own origin"""
    s = _a(e["size"]).clip(.02); k = e["kind"]; b = min(bevel, s.min() * .24); n = 2 if s.max() > 1.2 else 1
    if "V" in e: m = Mesh(_a(e["V"]).reshape(-1, 3), np.asarray(e["F"], int).reshape(-1, 3)); return m if m.volume > 0 else m.flip()
    if k == "Ball": return ball(s.min() / 2, 28)
    if k == "Cylinder": return cyl(min(s[1], s[2]) / 2, s[0], bevel=b, n=int(np.clip(12 + s[1:].min() * 5, 14, 40)), axis="x")
    if k in ("Wedge", "CornerWedge"):
        c = [(-1, -1, -1), (1, -1, -1), (-1, -1, 1), (1, -1, 1), (-1, 1, 1), (1, 1, 1)] if k == "Wedge" else [(-1, -1, -1), (1, -1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, -1)]; w = wrap(_a(c) * s / 2)
        try: return w.soften(b, 1) if b > .015 else w
        except Exception: return w
    return box(*s, b, n) if b > .012 else box(*s)
def _paint(e, level):
    """the painted material that the part's own material and colour ask for"""
    c, mt, s = _hex(e["color"]), e["material"], _a(e["size"]); long = "xyz"[int(s.argmax())]; order = np.argsort(s); wide = "xyz"[int(order[1])]; flat = s[order[0]] < s[order[1]] * .45; lum = float(rgb(c).mean())
    if e.get("clear", 0) >= .95: return None
    if mt == "Neon": return p.neon(c)
    if mt in ("Glass", "ForceField") or e.get("clear", 0) > .15: return p.glass(c, max(.35, min(.85, e.get("clear", .5) or .5)))
    if mt in WOOD: q = p.wood(c, shift(c, -.45), long, .5); return q.add(p.planks(float(np.clip(s[order[1]] / (max(1, round(s[order[1]] / .9)) // 2 * 2 + 1), .25, 1.2)), 6, .03, long, wide)) if level > 1 and s[order[1]] > 1.3 else q
    if mt in METAL:
        q = p.rust(c) if mt == "CorrodedMetal" else p.steel(c, .5)
        return q.add(D.panels(float(np.clip(s.max() * .35, .8, 3)), .02, vents=.05, much=0)) if level > 1 and s[order[1]] > 2 and mt != "CorrodedMetal" else q
    if mt == "Brick": return p.Paint(c, .9, roblox="Brick", layers=[p.bricks(1.2, .5, .05), p.vary(.14, .2), p.shade(.35, .06), p.edges(shift(c, .3, .1), .03, .6, .5), p.dirt("#2a1f1a", .5)])
    if mt in ("Cobblestone",): return p.cobble(c)
    if mt in STONE: import town; return town.stonework(c, float(np.clip(s.max() * .12, .5, 1.4)), .15 if level > 2 else 0) if level > 1 and s[order[1]] > 2.5 and mt != "Marble" else p.marble(c) if mt == "Marble" else p.rock(c, 0)
    if mt in ("Grass", "LeafyGrass", "Ground", "Mud"): return D.foliage(c, size=.8) if mt == "LeafyGrass" else p.grass(c)
    if mt in ("Fabric", "Carpet", "Leather"): return p.leather(c) if mt == "Leather" else p.cloth(c)
    if mt in ("Ice", "Glacier", "Snow"): return p.ice(c) if mt != "Snow" else p.Paint(c, .95, layers=[p.vary(.05), p.shade(.3, .2)])
    if mt == "Plaster": import town; return town.plaster(c)
    if mt in ("RoofShingles", "ClayRoofTiles") and level > 1: import town; return p.Paint(c, .9, layers=[p.vary(.10, .5), p.bands(shift(c, -.5), .05, .55, "y" if s[1] > s[2] * .4 else "z", bump=-.03), p.shade(.4, .06), p.edges()])
    q = p.Paint(c, .5, layers=[p.vary(.035, .8), p.shade(.34, .16), p.edges(shift(c, .5, .1), .03, .55, .25)])
    if level > 1 and flat and s[order[1]] > 2: q = q.add(D.border(.14, .03, depth=.01))
    return q
# ------------------------------------------------------------------ what a part IS: a roof gets tiles, a wall plaster and beams, a window a frame, a door boards and iron
NAMES = dict(roof=("roof", "سقف", "سطح"), window=("window", "glass", "pane", "نافذ", "شباك", "دريش"), door=("door", "gate", "باب"), wall=("wall", "جدار", "حائط"), chimney=("chimney", "مدخن"), leaves=("leaves", "leaf", "bush", "foliage", "canopy", "شجر", "ورق"), trunk=("trunk", "stem", "جذع"))
PLAIN = ("Plastic", "SmoothPlastic", "Plaster", "Concrete", "Fabric")
def role(e):
    """roof, wall, window, door, chimney, leaves, trunk or None: first by its name, then by shape, colour and material"""
    n = e["name"].lower(); s = np.sort(_a(e["size"])); up = abs(_a(e["cf"][3:]).reshape(3, 3)[1]); thin = int(np.argmin(e["size"])); c = rgb(_hex(e["color"])); green = c[1] > c[0] * 1.12 and c[1] > c[2] * 1.12
    if "V" in e: return None
    for r, L in NAMES.items():
        if any(w in n for w in L) and not (r == "door" and any(w in n for w in ("frame", "knob", "handle"))): return r if r not in ("window", "door", "wall") or s[0] < s[1] * .5 else None
    if e["kind"] == "Ball" and green or e["material"] == "LeafyGrass" and s[0] > 1: return "leaves"
    if e["kind"] == "Wedge" and s[0] > 5: return "roof"
    if e["kind"] == "Block" and (e["material"] == "Glass" or e.get("clear", 0) > .15) and s[0] < .8 and 1.2 < s[1] and s[2] < 8 and up[thin] < .3: return "window"
    if e["kind"] == "Block" and e["material"] in PLAIN and s[0] <= 2 and s[1] >= 3 and s[2] >= 7 and up[thin] < .1: return "wall"
class House:
    """all parts together: where the middle is, how low the walls start, and which corners already have a post"""
    def __init__(s, P):
        s.P = P; s.roles = [role(e) for e in P]; W = [e for e, r in zip(P, s.roles) if r == "wall"]; s.mid = np.mean([e["cf"][:3] for e in (W or P)], axis=0); B = _a([_corners(e) for e in W]).reshape(-1, 3) if W else np.zeros((1, 3)); s.lo, s.hi = B.min(0), B.max(0); s.posts, s.ridges = [], []; s.walls = W; s.color = _hex(W[0]["color"]) if W else "#ead9b4"
    def out(s, e, i):
        """+1 or -1: which way along the part's own axis i leads out of the house"""
        d = (_a(e["cf"][:3]) - s.mid) @ _a(e["cf"][3:]).reshape(3, 3)[:, i]; return 1 if d >= 0 else -1
    def post(s, at):
        """the place of a corner post, or None when one stands there already"""
        q = _a(at).copy()
        for i in (0, 2):
            for v, inn in ((s.lo[i], .12), (s.hi[i], -.12)):
                if abs(q[i] - v) < 1.7: q[i] = v + inn
        if any(np.hypot(*(q - o)[[0, 2]]) < 1.4 for o in s.posts): return None
        s.posts.append(q); return q
def _corners(e): h = _a(e["size"]) / 2; return [_a([a, b, c]) * h @ _a(e["cf"][3:]).reshape(3, 3).T + _a(e["cf"][:3]) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
def _tiles(w, run, h, over=.9, thick=.36, kick=.10, nx=10, nz=8):
    """a tiled slope: the ridge at y=h, z=0, falling towards -z over `run`, with eaves that hang over and lift a little"""
    import epic; T, U = np.meshgrid(np.linspace(0, 1, nz), np.linspace(-.5, .5, nx), indexing="ij"); L = run + over; y = h - h / run * L * T + kick * h * (T ** 3 - T * .55) * .5; S = math.hypot(L, h * L / run); q = epic._sheet(np.stack([U * w, y, -L * T], 2), thick); q = q if q.volume > 0 else q.flip(); q.R = np.tile(np.stack([U * w, 0 * T, T * S], 2).reshape(-1, 3), (2, 1)); q.angle = 50; return q
def _front(e, i, side):
    """a frame for something that looks out of the wall (-Z) with its own X along the wall and Y up"""
    M = _a(e["cf"][3:]).reshape(3, 3); z = -M[:, i] * side; y = max((M[:, j] * np.sign(M[1, j] or 1) for j in range(3) if j != i), key=lambda v: v[1]); x = np.cross(y, z); o = [j for j in range(3) if j != i]; wide = max(o, key=lambda j: abs(M[:, j] @ x)); tall = [j for j in o if j != wide][0]; return np.stack([x, y, z], 1), float(e["size"][wide]), float(e["size"][tall])
def rebuild(e, r, H, level, seed=0):
    """[(name, mesh in the world, paint, moving part or None)] of a part whose role is known"""
    import town, props; M = _a(e["cf"][3:]).reshape(3, 3); at = _a(e["cf"][:3]); s = _a(e["size"]); c = _hex(e["color"]); L = []; put = lambda q, A=M, o=at: Mesh(q.V @ A.T + o, q.F, q.R, q.angle); wd = town._wood
    if r == "roof" and e["kind"] == "Wedge":
        w, h, d = s; over = float(np.clip(d * .10, .4, 1.2)); in_ = min(.9, w * .05); g = wrap(_a([(-1, -1, -1), (1, -1, -1), (-1, -1, 1), (1, -1, 1), (-1, 1, 1), (1, 1, 1)]) * _a([w - in_ * 2, h, d]) / 2); g = g.move(0, -.12, 0); L.append(("gable", put(g), town.plaster(H.color) if level > 1 else p.plain(H.color))); up = lambda q: put(q.move(0, -h / 2 + .10, d / 2)); L.append(("tiles", up(_tiles(w + .5, d, h, over)), town.shingles(c, moss=.12)))
        a = math.atan2(h, d); F = d + over; ln = math.hypot(F, F * h / d); L.append(("barge boards", up(join(*[box(.26, .62, ln, .05).turn(x=-math.degrees(a)).move(sx * (w / 2 + .30), h - F * h / d / 2 - .02, -F / 2) for sx in (-1, 1)])), wd()))
        if level > 2 and h > 5: L.append(("gable beams", up(join(*[q for sx in (-1, 1) for q in (box(.30, h * .74, .42, .04).move(sx * (w / 2 - in_ + .02), h * .37, -.02), box(.30, .42, d * .52, .04).move(sx * (w / 2 - in_ + .02), h * .42, -d * .26))])), wd()))
        R = put(Mesh(_a([[0, h / 2, d / 2]] * 3), [[0, 1, 2]])).V[0]
        if not any(np.linalg.norm(R - o) < 1 for o in H.ridges): H.ridges.append(R); n = max(3, int(w / 1.3)); st = (w + .9) / n; L.append(("ridge", put(join(*[cyl(.34, st * 1.10, .30, bevel=.05, n=10, axis="x").move(-w / 2 - .45 + st * (i + .5), h / 2 + .30, d / 2) for i in range(n)])), p.Paint(shift(c, -.10), .85, layers=[p.vary(.12, .5), p.shade(.35, .15), p.edges(shift(c, .4), .04, .5, .4)])))
        return L
    if r == "roof":                                                                                       # a slab: tiles down the slope, or a rim when it is flat
        t = int(np.argmin(s)); o = [j for j in range(3) if j != t]; down = max(o, key=lambda j: abs(M[1, j])); ac = [j for j in o if j != down][0]; q = box(*s, min(.08, s.min() * .2), 2)
        if abs(M[1, down]) > .12: q.R = np.stack([q.V[:, ac], 0 * q.V[:, 0], q.V[:, down] * -np.sign(M[1, down]) + s[down] / 2], 1); L.append(("tiles", put(q), town.shingles(c, moss=.12))); return L
        L.append(("roof", put(q), _paint(e, level))); a, b = s[ac], s[down]; V = lambda *z: _a([z[[ac, t, down].index(i)] for i in range(3)]); sg = np.sign(M[1, t]) or 1; k = .45; L.append(("rim", put(join(*[box(*V(a + .3, .9, k), .05).move(*V(0, sg * (s[t] / 2 + .30), z * (b / 2 - k / 2 + .12))) for z in (-1, 1)], *[box(*V(k, .84, b), .05).move(*V(x * (a / 2 - k / 2 + .10), sg * (s[t] / 2 + .28), 0)) for x in (-1, 1)])), p.Paint(shift(c, .12), .8, layers=[p.vary(.08), p.shade(.35, .15), p.edges()]))); return L
    if r == "window":
        i = int(np.argmin(s)); A, w, h = _front(e, i, H.out(e, i)); back = at - A[:, 2] * -.9; solid = any(np.all(np.abs((back - _a(q["cf"][:3])) @ _a(q["cf"][3:]).reshape(3, 3)) <= _a(q["size"]) / 2) for q in H.walls)
        for n, q, pt, *_ in town._window(w - .2, h - .2, False, shutters=shift_hex(c, -.35) if level > 2 and w < 4 else None, box_="#e8485a" if level > 2 else None, seed=seed):
            if n == "pane": pt = p.Paint(shift(c, -.42), .06, .1, layers=[p.fade(shift(c, .45), .30, 1, "y", .75)]) if solid else p.glass(c, max(.4, e.get("clear", .5)))
            L.append((n, put(q, A), pt))
        return L
    if r == "door":
        i = int(np.argmin(s)); A, w, h = _front(e, i, H.out(e, i)); t = max(.3, float(s[i])); hinge = A @ _a([-w / 2, 0, 0]) + at; D_ = ("Door", hinge); wood_ = p.wood(c, shift(c, -.5), "y", .6).add(p.planks(w / max(3, round(w / .75)), 99, .05, "y", "x")); L.append(("door", put(box(w - .12, h - .08, t, .05, 2), A), wood_, D_)); iron = p.iron("#3b3c42"); L.append(("door iron", put(join(*[box(w * .80, .24, t + .12, .03).move(-w * .06, y * h, 0) for y in (-.30, .30)]), A), iron, D_)); L.append(("knob", put(join(*[ball(.17, 12).move(w * .36, -.02 * h, z * (t / 2 + .18)) for z in (-1, 1)], cyl(.06, t + .4, n=8, axis="z").move(w * .36, -.02 * h, 0)), A), p.gold(), D_))
        if level > 2: L.append(("door nails", put(D.rivets([(x, y * h, z * (t / 2 + .06)) for z in (-1, 1) for y in (-.30, .30) for x in np.linspace(-w * .42, w * .30, 5)], .06, [(0, 0, z) for z in (-1, 1) for _ in range(10)]), A), p.steel("#9aa1ab"), D_))
        k = .46; L.append(("door frame", put(join(*[box(k, h + .1, t + .9, .05).move(x * (w / 2 + k / 2 - .04), .03, 0) for x in (-1, 1)], box(w + k * 2 + .5, k * 1.15, t + 1.05, .05).move(0, h / 2 + k * .52, 0)), A), wd())); return L
    if r == "wall":
        i = int(np.argmin(s)); sd = H.out(e, i); A, w, h = _front(e, i, sd); t = float(s[i]); foot = at[1] - h / 2 < H.lo[1] + 1.0; L.append(("wall", put(box(w, h, t, .03), A), town.plaster(c)))
        if foot: ph = min(1.5, h * .14); L.append(("plinth", put(box(w + .16 + (.0011 * seed) % .02, ph, t + .44, .08, 2).move(0, -h / 2 + ph / 2, 0), A), town.stonework("#a09789", 1.0, .1)))
        z = -(t / 2 + .02); ends = [q for x in (-1, 1) if (q := H.post(A @ _a([x * w / 2, 0, 0]) + at)) is not None and foot]; bx = [box(w + .1, .44, .40, .05).move(0, h / 2 - .20, z)] + ([] if foot else [box(w + .1, .44, .42, .05).move(0, -h / 2 + .20, z)])
        if level > 2 and foot and h > 7: bx.append(box(w - .1, .34, .34, .04).move(0, h * .02 - h / 2 + min(1.5, h * .14) + .1, z)); by = [props._beam((x * (w / 2 - .4), h / 2 - .4 - min(3.2, h * .3), z), (x * (w / 2 - .4 - min(2.4, w * .22)), h / 2 - .3, z), .28, .30) for x in (-1, 1)]; L.append(("braces", put(join(*by), A), wd()))
        L.append(("rails", put(join(*bx), A), wd(a="x")))
        for j, q in enumerate(ends): L.append((f"post{j}", put(box(.62, h - .04, .62, .06), A, _a([q[0], at[1], q[2]])), wd()))
        return L
    if r == "chimney": q = box(*s, .05, 2); top = max(range(3), key=lambda j: abs(M[1, j])); z = s.copy(); z[top] = .5; o = np.zeros(3); o[top] = (s[top] / 2) * np.sign(M[1, top]); z2 = z + .4; z2[top] = .4; return [("chimney", put(q), p.Paint(c if e["material"] == "Brick" else "#9a5a44", .9, roblox="Brick", layers=[p.bricks(.9, .38, .05), p.vary(.14, .2), p.shade(.35, .06), p.dirt("#2a1f1a", .5)])), ("chimney cap", put(box(*z2, .06, 2).move(*o)), p.rock("#a39a8c"))]
    if r == "leaves": return [("leaves", D.leafy(at, s / 2 * 1.02, int(np.clip(s.prod() ** (2 / 3) * 5, 60, 420)), float(np.clip(s.max() * .13, .4, 1.4)), seed), D.foliage(c, size=float(np.clip(s.max() * .12, .4, 1.2))))]
    if r == "trunk": return [("trunk", put(_shape(e, .1).refine(.8).bumps(.10, .7, seed) if hasattr(Mesh, "refine") and hasattr(Mesh, "bumps") else _shape(e, .1)), D.bark(c))]
def shift_hex(c, k): return "#%02x%02x%02x" % tuple(int(round(float(v) ** 1 * 255)) for v in np.clip(shift(c, k), 0, 1)) if not isinstance(shift(c, k), str) else shift(c, k)
def judge(d):
    """what the eye trips over in the old model"""
    P = d["parts"]; n = len(P); out = []; s = _a([e["size"] for e in P]); boxes = sum(e["kind"] == "Block" for e in P); mats = [e["material"] for e in P]; cols = {e["color"] for e in P}; thin = int((s.min(1) < .06).sum())
    if boxes / n > .7: out.append(f"{boxes} of {n} parts are sharp boxes: no edge catches light")
    if sum(m in ("Plastic", "SmoothPlastic") for m in mats) / n > .6: out.append("almost everything is plastic: nothing tells wood from metal from stone")
    if len(cols) > 9: out.append(f"{len(cols)} different colours: pick three families")
    if len(cols) <= 2 and n > 4: out.append("one or two colours only: nothing leads the eye")
    if thin: out.append(f"{thin} parts are thinner than .06 studs: they flicker from far away")
    if not any(m == "Neon" or e.get("light") for m, e in zip(mats, P)) and n > 12: out.append("no light of its own")
    C = [_a(e["cf"][:3]) for e in P]; same = sum(1 for i in range(min(n, 300)) for j in range(i + 1, min(n, 300)) if np.abs(C[i] - C[j]).max() < .001 and np.abs(s[i] - s[j]).max() < .001)
    if same: out.append(f"{same} parts lie exactly on each other: they flicker")
    if d.get("closed"): out.append(f"{len(d['closed'])} meshes or unions can only be seen as boxes from here: {', '.join(d['closed'][:6])}")
    return out
def model(d, level=2, name=None, kind=None):
    d = read(d); P = [e for e in d["parts"] if e.get("clear", 0) < .95]; s = _a([e["size"] for e in P]); far = max(np.ptp(_a([e["cf"][:3] for e in P]), axis=0).max() + s.max(), .1); kind = kind or ("building" if far > 14 else "prop"); m = Model(name or "".join(c if c.isalnum() else "_" for c in d["name"]), kind, 20000 if len(P) > 60 or level > 1 and sum(r is not None for r in map(role, P)) > 3 else 12000, texture=1024); m.pages = 1 if len(P) < 12 else 2 if far < 40 else 3; bevel = float(np.clip(far * .006, .03, .14)); g = {}
    H = House(P) if level > 1 else None; order = sorted(range(len(P)), key=lambda i: (H.roles[i] == "wall") * -max(P[i]["size"])) if H else range(len(P)); done = {}
    for i in order:
        e = P[i]; got = rebuild(e, H.roles[i], H, level, i) if H and H.roles[i] else None
        if got:
            done[H.roles[i]] = done.get(H.roles[i], 0) + 1
            for n, q, pt, *u in got:
                un = "Main"
                if u: un = f"Door{i}"; (un in m.units) or m.unit(un, u[0][1], hinge=(0, 1, 0), limits=(0, 95))
                m.add(f"{n} {i}", q, pt, un)
            continue
        M = _a(e["cf"][3:]).reshape(3, 3); at = _a(e["cf"][:3]); q = _shape(e, bevel); pt = _paint(e, level)
        if level > 2 and e["material"] in STONE + ("Brick", "Cobblestone") and "V" not in e and q.size.min() > .4: q = D.chips(q, 3 + int(q.size.max() > 6) * 3, float(np.clip(q.size.min() * .10, .05, .25)), i)
        put = lambda b: Mesh(b.V @ M.T + at, b.F, b.R, b.angle); m.add(f"{e['name']} {i}", put(q), pt)
        if level > 2 and e["material"] in METAL and "V" not in e:
            z = _a(e["size"]); o = np.argsort(z); a, b, c = int(o[0]), int(o[1]), int(o[2])
            if z[b] > .8 and z[a] < z[b] * .5: r = float(np.clip(z[b] * .035, .03, .12)); Q = []; [Q.append([0, 0, 0]) or Q[-1].__setitem__(a, sa * z[a] / 2) or Q[-1].__setitem__(b, sb * (z[b] / 2 - r * 3)) or Q[-1].__setitem__(c, sc * (z[c] / 2 - r * 3)) for sa in (-1, 1) for sb in (-1, 1) for sc in (-1, 1)]; N = np.zeros((8, 3)); N[:, a] = np.sign(_a(Q)[:, a]); m.add(f"rivets {i}", put(D.rivets(Q, r, N)), p.steel("#d5dbe4", .4))
        if e.get("light"): l = e["light"]; m.lamp(at, _hex(l["color"]), min(3, l["bright"]), min(40, l["reach"]))
    m.want.clear(); m.hang = True; m.changed = done; return m
def before(d):
    """the old look, for a picture beside the new one"""
    import render
    out = []
    for e in read(d)["parts"]:
        if e.get("clear", 0) >= .95: continue
        q = _shape(dict(e), 0.0); M = _a(e["cf"][3:]).reshape(3, 3); out.append(render.Item(q.V @ M.T + _a(e["cf"][:3]), q.F, color=rgb(_hex(e["color"])), rough=.6, glow=1.0 if e["material"] == "Neon" else 0, clear=e.get("clear", 0)))
    return out
