"""Nature with life in it: trees with real leaf heads, ragged pines, blossom, willow, dead trees, giant mushrooms, ferns, reeds, logs, cliffs, waterfalls, crystals.
Every function gives a Model that stands on y=0. Use several seeds: the same tree twice is seen at once. Names in READY (forge.py item oak, board oak:2 blossom willow …)."""
import math
import numpy as np
from shapes import *
from shapes import _a
from model import Model
from detail import *
from paint import cracks
import detail as D, paint as p, blob as B, props


def _limbs(g, base, top, r, n, reach, rise, frm=.55, k=8):
    """trunk plus n branches: returns (list of meshes, branch ends)"""
    base, top = _a(base), _a(top); L = np.linalg.norm(top - base); mid = [(base * (1 - t) + top * t) + _a([g.normal(), 0, g.normal()]) * L * .035 * (0 < t < 1) for t in (0, .3, .62, 1)]; out = [tube([mid[0] - [0, .4, 0]] + mid[1:], [r * 1.35, r * .92, r * .72, r * .42], k + 2, smooth=4)]; ends = [top]; a0 = g.uniform(0, TAU)
    for i in range(n): f = frm + (1 - frm) * (i + .3) / n; a = a0 + i * 2.4; q = base * (1 - f) + top * f; d = _a([math.cos(a), 0, math.sin(a)]); R = reach * g.uniform(.75, 1.1) * (1.15 - .45 * f); e = q + d * R + _a([0, rise * R * g.uniform(.7, 1.2), 0]); out.append(tube([q - d * r * .2, q + d * R * .45 + _a([0, rise * R * .22, 0]), e], [r * .50, r * .34, r * .14], k - 1, smooth=4)); ends.append(e)
    for i in range(6): a = a0 + i * TAU / 6 + g.uniform(-.25, .25); d = _a([math.cos(a), 0, math.sin(a)]); k2 = g.uniform(.8, 1.3); out.append(tube([base + d * r * .35 + _a([0, r * 1.9, 0]), base + d * r * 1.35 + _a([0, r * .45, 0]), base + d * r * 2.6 * k2 - _a([0, r * .35, 0])], [r * .55, r * .42, r * .10], 7, smooth=3))
    return out, ends
def oak(height=17, seed=1, leaf="#58a838", bark="#6b4c34", moss="#6f9a3c", wide=1.0, flowers=None, kind="oak", tris=5200):
    """a broad tree with a gnarled trunk; its leaf head is made of several clouds of single leaves"""
    g = np.random.default_rng(seed); m = Model(kind, "scenery", tris, texture=1024); h = height * .50; r = height * .050; lean = _a([g.normal() * .5, h, g.normal() * .5]); L, ends = _limbs(g, (0, 0, 0), lean, r, 5, height * .25 * wide, .55); m.add("trunk", join(*L).shade(70), D.bark(bark, moss=moss)); H = []; R0 = height * .165
    for i, e in enumerate(ends): R = R0 * (1.45 if i == 0 else g.uniform(.85, 1.15)); H.append(D.leafy(e + _a([0, R * .55, 0]), (R * 1.18 * wide, R * .84, R * 1.18 * wide), 120 if i == 0 else 78, height * .062, seed * 31 + i))
    m.add("leaves", join(*H), D.foliage(leaf, size=height * .05, flowers=flowers)); m.want.clear(); return m.stand(-.3)
def blossom(height=14, seed=2, leaf="#f58fbc"): return oak(height, seed, leaf, "#4d3833", None, 1.12, "#ffe3ef", "blossom")
def autumn(height=16, seed=3, leaf="#e0762a"): return oak(height, seed, leaf, "#5a4030", None, 1.0, "#ffd04a", "autumn")
def willow(height=16, seed=4, leaf="#8bbf4a"):
    """long hanging strands round a bent trunk"""
    g = np.random.default_rng(seed); m = Model("willow", "scenery", 6000, texture=1024); r = height * .052; L, ends = _limbs(g, (0, 0, 0), (height * .06, height * .60, 0), r, 5, height * .20, .75); m.add("trunk", join(*L).shade(70), D.bark("#6a553c", moss="#7da345")); H = [D.leafy((height * .06, height * .74, 0), (height * .33, height * .17, height * .33), 120, height * .06, seed)]; S = []
    for i in range(46): a = i * 2.399; f = .45 + .55 * math.sqrt((i + .5) / 46); q = _a([height * .06 + math.cos(a) * height * .33 * f, height * (.80 - .13 * f), math.sin(a) * height * .33 * f]); n = g.integers(5, 9); st = height * .062; d = _a([math.cos(a), 0, math.sin(a)]); S += [(q + d * .02 * j * st - _a([0, st * j, 0]) + g.normal(size=3) * .08, st * 1.7) for j in range(n)]
    V, F = [], []
    for i, (q, l) in enumerate(S): a = g.uniform(0, TAU); s = _a([math.cos(a), 0, math.sin(a)]) * l * .20; f = np.cross(s, [0, 1, 0]) * .5; V += [q, q + s - _a([0, l * .45, 0]) + f, q - _a([0, l, 0]), q - s - _a([0, l * .45, 0]) + f]; F += [np.array(t) + i * 4 for t in ([0, 1, 2], [0, 2, 3], [0, 3, 1], [1, 3, 2])]
    k = Mesh(_a(V), _a(F).astype(int)); k = k if k.volume > 0 else k.flip(); k.angle = 180; m.add("leaves", join(*H, k), D.foliage(leaf, size=height * .05)); return m.stand(-.3)
def spruce(height=20, seed=1, leaf="#2f6b4a", bark="#5a4230", snow=False, layers=9):
    """a pine whose skirts are single drooping boughs with ragged ends"""
    g = np.random.default_rng(seed); m = Model("spruce", "scenery", 4600, texture=1024); r = height * .030; m.add("trunk", tube([(0, -.4, 0), (0, height * .5, 0), (0, height * .97, 0)], [r * 1.5, r, .05], 9), D.bark(bark)); V, F, c = [], [], 0
    for l in range(layers):
        f = l / (layers - 1); y = height * (.15 + .78 * (1 - (1 - f) ** 1.45)); R = height * .25 * (1 - f) ** .80 + height * .045; n = int(15 - 7 * f)
        for j in range(n):
            a = (j + .5 * (l % 2)) / n * TAU + g.uniform(-.08, .08); d = _a([math.cos(a), 0, math.sin(a)]); s = _a([-d[2], 0, d[0]]); L = R * g.uniform(.88, 1.14); w = L * .30 + .15; top = _a([0, y + height * .075, 0]) + d * .05; q = [top, top + d * L * .55 + s * w - _a([0, L * .34, 0]), top + d * L * .72 + s * w * .55 - _a([0, L * .40, 0]), top + d * L - _a([0, L * .62, 0]), top + d * L * .72 - s * w * .55 - _a([0, L * .40, 0]), top + d * L * .55 - s * w - _a([0, L * .34, 0]), top + d * L * .60 - _a([0, L * .20, 0]), top + d * L * .45 - _a([0, L * .52, 0])]
            V += q; F += [np.array(t) + c for t in ((0, 1, 6), (1, 2, 6), (2, 3, 6), (3, 4, 6), (4, 5, 6), (5, 0, 6), (1, 0, 7), (2, 1, 7), (3, 2, 7), (4, 3, 7), (5, 4, 7), (0, 5, 7))]; c += 8
    k = Mesh(_a(V), _a(F).astype(int)); k = k if k.volume > 0 else k.flip(); k = join(k, cone(height * .042, height * .13, 7).move(0, height * .965, 0)); k.angle = 60; light = "#f4f8ff" if snow else shift(leaf, .30, .3); P_ = Paint(leaf, .95, roblox="LeafyGrass", layers=[fade(shift(leaf, -.45, -.4), .5, 0, "y", .7), lambda k: k.color.__setitem__(slice(None), mix(k.color, rgb(light), (.95 if snow else .60) * step(k.N[:, 1] + k.noise(.5, 2, 7) * .22, .35 if snow else .45, .75 if snow else 1.0))), vary(.18, .35), times(lambda k: 1 - .20 * (k.noise(.12, 2, 9, (1, 2, 1)) > .1)), shade(.50, .08, .10)]); m.add("boughs", k, P_); m.want.clear(); return m.stand(-.3)
def dead(height=14, seed=5, bark="#4a4245"):
    """bare and crooked, for haunted places"""
    g = np.random.default_rng(seed); m = Model("dead_tree", "scenery", 3200); r = height * .050; L, ends = _limbs(g, (0, 0, 0), (height * .10, height * .62, height * .03), r, 6, height * .28, .50, .42)
    for e in ends:
        for _ in range(3): d = g.normal(size=3); d[1] = abs(d[1]) * .8 + .2; d /= np.linalg.norm(d); q = e - d * .1; k = height * g.uniform(.08, .17); L.append(tube([q, q + d * k * .5 + g.normal(size=3) * k * .15, q + d * k + g.normal(size=3) * k * .3], [r * .17, r * .10, .02], 5, smooth=3))
    m.add("trunk", join(*L).shade(60), D.bark(bark, "#1c1719")); q = [t for t in L[:1]][0]; ring = q.V[np.abs(q.V[:, 1] - height * .20) < height * .05]; c = ring.mean(0); m.add("hollow", ball(r * .42, 14, r * .75, r * .22).move(c[0], height * .20, ring[:, 2].min() + r * .10), p.Paint("#0d0a0c", .95)); m.add("hollow rim", torus(r * .46, r * .10, 18, 6, "z").scale(1, 1.65, 1).move(c[0], height * .20, ring[:, 2].min() + r * .06), D.bark(bark, "#1c1719")); return m.stand(-.3)
def shroom(height=9, seed=6, cap="#c23a4e", spots_="#fff1dc", glow=None):
    """a giant mushroom with gills, a skirt and small ones at its foot"""
    g = np.random.default_rng(seed); m = Model("giant_mushroom", "scenery", 4200); st = p.Paint("#f6e6c6", .8, layers=[vary(.06), times(lambda k: 1 - .07 * (np.sin(np.arctan2(k.R[:, 2], k.R[:, 0]) * 14) > .3)), shade(.42, .10), fade("#b89a78", .3, 0)])
    def one(x, z, h, t, i):
        r = h * .46; top = _a([x + t, h * .80, z]); m.add(f"stem{i}", tube([(x, -.2, z), (x + t * .15, h * .3, z), (x + t * .7, h * .62, z), top + _a([0, h * .02, 0])], [h * .14, h * .095, h * .085, h * .10], 14, smooth=4), st); q = lathe([(0, h * .27), (r * .30, h * .255), (r * .62, h * .19), (r * .88, h * .085), (r, -h * .02), (r * .965, -h * .06), (r * .86, -h * .045), (r * .5, h * .015), (0, h * .03)][::-1], 26).bumps(h * .012, h * .3, seed + i).turn(z=-t * 3).move(*top); C = p.Paint(cap, .38, layers=[fade(shift(cap, -.35), .45, 0, "y", .8), vary(.08), shade(.30, .20, .16)] + ([lambda k: k.glow.__iadd__(.0)] if not glow else []))
        m.add(f"cap{i}", q.shade(75), C.add(where(lambda k: k.N[:, 1] < -.25, p.Paint_layer("#f3dcc0", .9), times(lambda k: 1 - .38 * (np.sin(np.arctan2(k.P[:, 2] - top[2], k.P[:, 0] - top[0]) * 44) > 0)), *([lambda k: (k.color.__setitem__(slice(None), mix(k.color, rgb(glow), .6)), k.glow.__iadd__(.7))[0]] if glow else [])))); a, d = D.on_skin(q, int(13 if i == 0 else 7), seed + i, lambda c, n: n[:, 1] > .25); m.add(f"dots{i}", join(*[ball(1, 10, .42).point(e).scale(*(np.ones(3) * h * g.uniform(.030, .062))).move(*c) for c, e in zip(a, d)]).shade(80), p.Paint(spots_, .7, layers=[shade(.25, .1)])); m.add(f"skirt{i}", lathe([(h * .092, h * .60), (h * .16, h * .55), (h * .19, h * .50), (h * .175, h * .50), (h * .09, h * .56)][::-1], 18).move(x + t * .66, 0, z).shade(70), st)
    one(0, 0, height, height * .06, 0); one(height * .30, -height * .12, height * .42, height * .03, 1); one(-height * .24, -height * .20, height * .28, -height * .02, 2)
    if glow: m.lamp((0, height * .7, 0), glow, 1.4, height * 1.6)
    return m.stand(-.1)
def _blades(g, n, R, h, w, lean=.35, tip=0.0):
    """grass blades, 4 triangles each"""
    V, F = [], []
    for i in range(n): a = i * 2.399; r = R * math.sqrt((i + .5) / n); q = _a([math.cos(a) * r, 0, math.sin(a) * r]); b = g.uniform(0, TAU); s = _a([math.cos(b), 0, math.sin(b)]); d = q / (R + 1e-6) * lean + g.normal(size=3) * .16; d[1] = 1; H = h * g.uniform(.6, 1.15) * (1 - .35 * r / R); k = np.cross(s, [0, 1, 0]); V += [q - s * w / 2 - _a([0, .12, 0]), q + s * w / 2 - _a([0, .12, 0]), q + k * w * .45 - _a([0, .12, 0]), q + d * H]; F += [np.array(t) + i * 4 for t in ([0, 1, 3], [1, 2, 3], [2, 0, 3], [0, 2, 1])]
    m = Mesh(_a(V), _a(F).astype(int)); m = m if m.volume > 0 else m.flip(); m.angle = 180; return m
def meadow(size=4.0, seed=1, color="#6fb03c", flowers=("#ffd23f", "#ff7fa8", "#ffffff"), height=1.0):
    """a patch of grass with flowers: scatter many, turned differently"""
    g = np.random.default_rng(seed); m = Model("meadow", "scenery", 1500, texture=512); m.add("grass", _blades(g, 150, size / 2, height, .13), p.Paint(color, .95, roblox="Grass", layers=[fade(shift(color, -.55, -.3), .55, 0, "y", .95), fade(shift(color, .45, .4), .5, 1, "y", .9), vary(.14, .5)]))
    for j, c in enumerate(flowers or ()):
        St, H = [], []
        for i in range(4): a, r = g.uniform(0, TAU), size * .42 * math.sqrt(g.random()); q = _a([math.cos(a) * r, 0, math.sin(a) * r]); h = height * g.uniform(.9, 1.35); e = q + _a([g.normal() * .15, h, g.normal() * .15]); St.append(tube([q - _a([0, .1, 0]), (q + e) / 2 + .03, e], .022, 4)); f = join(*[ball(.085, 6, .035, .13).move(0, 0, .12).turn(x=-14, y=k * 72) for k in range(5)]).point(_a([g.normal() * .3, 1, g.normal() * .3 - .3])).move(*e); H.append((f, ball(.062, 6).move(*(e + _a([0, .03, 0])))))
        m.add(f"stems{j}", join(*St), p.Paint(shift(color, -.25), .9)); m.add(f"petals{j}", join(*[f for f, _ in H]).shade(80), p.Paint(c, .7, layers=[shade(.2, .2)])); m.add(f"eyes{j}", join(*[e for _, e in H]), p.Paint("#ffb01f" if c != "#ffd23f" else "#a8571c", .7))
    m.want.clear(); return m.stand(-.12)
def fern(size=2.6, seed=1, color="#4f9a3f", n=9):
    """arching fronds, each with its rows of small leaves"""
    g = np.random.default_rng(seed); V, F, S = [], [], []; c = 0; m = Model("fern", "scenery", 2200, texture=512)
    for i in range(n):
        a = i / n * TAU + g.uniform(-.2, .2); d = _a([math.cos(a), 0, math.sin(a)]); s = _a([-d[2], 0, d[0]]); L = size * g.uniform(.75, 1.1); H = size * g.uniform(.45, .65); t = np.linspace(0, 1, 11); q = d * (t[:, None] * L) + _a([0, 1, 0]) * (H * np.sin(t * math.pi * .78) * 1.05)[:, None]; S.append(tube(q[::2], [.05, .045, .04, .03, .02, .01], 4))
        for j in range(1, 11):
            for sg in (-1, 1): e = s * sg * .85 + (q[j] - q[j - 1]) / np.linalg.norm(q[j] - q[j - 1]) * .55 - _a([0, .25, 0]); l = size * .24 * math.sin(min(1, .25 + t[j] * .9) * math.pi) ** .8 + .06; w = (q[j] - q[j - 1]) * .42; b = q[j]; V += [b - w * .5, b + e * l * .5 + w * .5 + _a([0, .02, 0]), b + e * l, b + e * l * .5 - w * .5 - _a([0, .02, 0])]; F += [np.array(k) + c for k in ([0, 1, 2], [0, 2, 3], [0, 3, 1], [1, 3, 2])]; c += 4
    k = Mesh(_a(V), _a(F).astype(int)); k = k if k.volume > 0 else k.flip(); k.angle = 180; m.add("leaves", k, p.Paint(color, .9, roblox="LeafyGrass", layers=[fade(shift(color, -.5), .4, 0, "y", .8), fade(shift(color, .4, .3), .5, 1, "y", .8), vary(.12, .4)])); m.add("stalks", join(*S), p.Paint(shift(color, -.3), .9)); m.want.clear(); return m.stand(-.08)
def reeds(size=2.4, seed=1): g = np.random.default_rng(seed); m = Model("reeds", "scenery", 1200, texture=512); m.add("blades", _blades(g, 60, size / 2, 4.2, .16, .22), p.Paint("#7f9a48", .9, layers=[fade("#3f5a2e", .5, 0), fade("#c8c86a", .5, 1), vary(.12)])); [(m.add(f"stalk{i}", tube([q - _a([0, .1, 0]), q + _a([.05, h, 0])], .045, 5), p.Paint("#8a9a50", .9)), m.add(f"head{i}", capsule(.13, .85, 10).move(*(q + _a([.05, h, 0]))), p.Paint("#6b4226", .95, layers=[vary(.1, .1), shade()]))) for i, (q, h) in enumerate([(_a([g.uniform(-.8, .8), 0, g.uniform(-.8, .8)]), g.uniform(3.4, 4.8)) for _ in range(5)])]; m.want.clear(); return m.stand(-.1)
def log(length=7, r=.85, seed=1):
    """a fallen trunk, hollow, with moss, a broken branch and mushrooms"""
    g = np.random.default_rng(seed); m = Model("log", "scenery", 3000); q = (cyl(r, length, bevel=.05, n=18, axis="x").slices("x", 10).bumps(.10, .9, seed) - cyl(r * .66, .9, n=14, axis="x").move(length / 2, 0, 0) - cyl(r * .62, .9, n=14, axis="x").move(-length / 2, 0, 0)).move(0, r * .9, 0); b = D.bark("#6a4d36", moss=None); m.add("log", q, Paint("#6a4d36", .95, roblox="Wood", layers=[vary(.14), times(lambda k: 1 - .45 * (np.abs(np.sin(np.arctan2(k.R[:, 1], k.R[:, 2]) * 6 + k.noise(.3, 3, 4, (6, 1, 1)) * 3)) < .3)), where(lambda k: np.abs(k.N[:, 0]) > .7, p.Paint_layer("#c69a66"), times(lambda k: .72 + .28 * np.sin(np.hypot(k.R[:, 1], k.R[:, 2]) * 60))), where(lambda k: step(k.N[:, 1] + k.noise(.6, 3, 8) * .6, .55, .8), p.Paint_layer("#6f9a3c", .98), vary(.3, .1, 3)), shade(.42, .1)])); m.add("branch", tube([(length * .12, r * 1.5, 0), (length * .17, r * 2.1, -.3), (length * .19, r * 2.5, -.7)], [.24, .18, .13], 8, smooth=3), b)
    for i in range(5): x = -length * .28 + i * .42; m.add(f"shelf{i}", (ball(.36 * g.uniform(.7, 1.1), 14, .10, .30)).move(x, r * (1.05 + .28 * math.sin(i * 1.7)), -r * .98), p.Paint("#e39a4a", .7, layers=[fade("#fff0cf", .5, 0, "z", .8), shade()]))
    m.want.clear(); return m.stand(-.12)
def cliff(width=16, height=14, depth=9, seed=1, color="#8b8178", grass="#6fae3f", ledges=3):
    """a wall of split rock in steps, with grass on its top: the border of a map, or a seat for a castle"""
    g = np.random.default_rng(seed); m = Model("cliff", "scenery", 5200, texture=1024); R, G = [], []
    for l in range(ledges):
        y0, y1 = height * l / ledges, height * (l + 1) / ledges; n = max(2, int(width / 4.2) - l // 2); dp = depth * (1 - .24 * l); w_ = width * (1 - .13 * l)
        for i in range(n): w = w_ / n * g.uniform(1.02, 1.35); x = -w_ / 2 + (i + .5) * w_ / n; h = (y1 - y0) * g.uniform(.86, 1.16) + .8; d = dp * g.uniform(.82, 1.05); q = wrap(_a([[sx * w / 2 * g.uniform(.80, 1.0), sy, sz * d / 2 * g.uniform(.80, 1.0)] for sx in (-1, 1) for sz in (-1, 1) for sy in (0, h * .52, h)]) + np.tile([[0, 0, 0], [0, g.uniform(-.1, .1) * h, 0], [0, 0, 0]], (4, 1)) * 1.0).turn(y=g.uniform(-9, 9)).move(x, y0 - .4, depth * .5 - d / 2 + l * .2); R.append(q.dense(2.2).facet(.42, seed * 13 + l * 5 + i)); top = q.hi[1]; G.append((x, top, (q.lo[2] + q.hi[2]) / 2, w, d))
    rk = Paint(color, .95, roblox="Slate", layers=[vary(.14, 1.6, 31, 4), lambda k: k.color.__setitem__(slice(None), mix(k.color, shift(k.color, -.38, -.4), .55 * step(np.sin(k.P[:, 1] * 2.1 + k.noise(3, 2, 6) * 1.4), .35, .9) * (np.abs(k.N[:, 1]) < .6))), cracks("#3b3532", 2.4, .045, .7, much=.4), fade(shift(color, .32, .25), .3, 1, "y", .5), fade(shift(color, -.42, -.3), .45, 0, "y", .7), edges(shift(color, .5, .15), .10, .8, .5), where(lambda k: step(k.N[:, 1] + k.noise(.9, 3, 7) * .30, .72, .86), p.Paint_layer(grass, .98), vary(.22, .3, 8)), dirt("#2c2622", .5, 1.5)]); m.add("rock", join(*R), rk)
    H = [D.leafy((x + g.uniform(-.2, .2) * w, t - .25, z - d * .42), (w * .40, .55, .9), 34, .95, seed + i, core=True, droop=.1) for i, (x, t, z, w, d) in enumerate(G)]; m.add("turf", join(*H), D.foliage(grass, size=.8)); m.want.clear(); return m.stand(-.4)
def crystals(size=4.0, seed=1, color="#4fd2ff", n=9):
    """a druse: tall and small crystals out of a dark stone, light inside"""
    g = np.random.default_rng(seed); m = Model("crystals", "scenery", 2600); m.add("stone", ball(size * .42, 14, size * .16).facet(size * .06, seed), p.rock("#4d4a58", 0)); C = []
    for i in range(n): a = i * 2.4; f = i / n; h = size * (1.0 - .72 * f) * g.uniform(.85, 1.1); r = h * .13 + size * .02; d = _a([math.cos(a) * f * .85, 1, math.sin(a) * f * .85]); d /= np.linalg.norm(d); C.append(lathe([(0, 0), (r, .02), (r * 1.08, h * .70), (0, h)], 6).turn(y=g.uniform(0, 60)).point(d).move(math.cos(a) * f * size * .28, size * .03, math.sin(a) * f * size * .28))
    m.add("crystals", join(*C).shade(8), Paint(color, .06, 0, .35, roblox="Glass", layers=[lambda k: k.color.__setitem__(slice(None), np.clip(k.color * (.55 + .8 * p.hash_face(k))[:, None], 0, 1)), fade(shift(color, .75), .35, 1, "y", .75), fade(shift(color, -.55), .35, 0, "y", .8), edges("#ffffff", .03, .8, .1), cracks("#ffffff", .7, .008, .35, much=.3)])); m.lamp((0, size * .5, 0), color, 1.8, size * 4); return m.stand(-.05)
def waterfall(height=14, width=6, seed=1):
    """a sheet of falling water between rocks into a pool; add the effect 'mist' at the socket Foot"""
    g = np.random.default_rng(seed); m = Model("waterfall", "scenery", 6000, texture=1024); m.kind = "scenery"; n = 26; u = np.linspace(-.5, .5, n); v = np.linspace(0, 1, 14); U, Vv = np.meshgrid(u, v); z = -.2 - 2.6 * np.clip(Vv, 0, 1) ** .42 - .18 * np.sin(U * 31 + Vv * 4) * (.3 + Vv); y = height * (1 - Vv ** 1.6) + .25; import epic; q = epic._sheet(np.stack([U * width * (1 + .18 * Vv), y, z], 2), .18).shade(80); foam = lambda k: k.color.__setitem__(slice(None), mix(k.color, rgb("#ffffff"), np.clip(step(k.noise(.55, 3, 5, (1, 9, 1)), -.05, .45) * .8 + step(k.h, .16, 0) + step(k.h, .93, 1.0) * .6, 0, 1))); m.add("water", q, Paint("#58b9e8", .15, 0, .10, layers=[fade("#a8ecff", .5, 1), foam]))
    K = [(s, i, y_) for s in (-1, 1) for i, y_ in enumerate((0, .20, .42, .64, .84))]; m.add("rocks", join(*[wrap(g.normal(size=(16, 3)) * _a([1.5, 1.9, 1.6]) * (1.12 - .12 * i) * .85).dense(1.6).facet(.25, i * 7 + s).move(s * (width / 2 + 1.5 + g.uniform(-.2, .4)), height * y_ + .9, .2 - 1.5 * (1 - y_) * g.uniform(.6, 1)) for s, i, y_ in K]), p.rock("#7e7a78", .45))
    m.add("back", box(width + 3.5, height * 1.0, 2.2, .1).dense(2.5).facet(.5, 3).move(0, height / 2 - .3, 1.1), p.rock("#5c5956", .2)); m.add("pool", lathe([(0, .0), (width * .95, .0), (width * .95, .28), (0, .28)], 40).move(0, 0, -3.6), Paint("#3f9fd8", .08, 0, .05, layers=[lambda k: k.color.__setitem__(slice(None), mix(k.color, rgb("#ffffff"), .85 * np.exp(-((np.hypot(k.P[:, 0] / (width * .55), (k.P[:, 2] + 2.9) / 1.4)) ** 2)) + .35 * (np.abs(np.sin(np.hypot(k.P[:, 0], k.P[:, 2] + 2.9) * 2.6 + k.noise(1.2, 2, 3))) > .93)))])); [m.add(f"edge{i}", props._stone(g.uniform(1.1, 2.2), g, .6).move(math.cos(a) * width * .98, .15, -3.6 + math.sin(a) * width * .98), p.rock("#87827e", .5)) for i, a in enumerate(np.linspace(math.pi * .98, TAU * 1.01, 11))]; m.socket("Foot", (0, .6, -3.0)); m.want.clear(); return m.stand(0)
READY = dict(oak=oak, blossom=blossom, autumn=autumn, willow=willow, spruce=spruce, dead_tree=dead, giant_mushroom=shroom, meadow=meadow, fern=fern, reeds=reeds, log=log, cliff=cliff, crystals=crystals, waterfall=waterfall)


# ================================================================ what lies beyond the map
def horizon(size=(130, 130), kind="hills", height=46, seed=1, ground="#5e8f3e", reach=3.4):
    """a ring of land round a map, so that it never ends like a cut cake: hills (with a wood on them), mountains, forest, sea (with islands), city (lit windows), dunes. Not solid, one model.
    Scenes: s.far("hills")"""
    g = np.random.default_rng(seed); W, De = (size, size) if np.isscalar(size) else size; R = max(W, De) / 2; m = Model(f"horizon_{kind}", "scenery", 16000, texture=1024); m.hang = True; n = 120; rr = 18; th = np.arange(n) / n * TAU; c, s = np.cos(th), np.sin(th); k = 1 / np.maximum(np.abs(c) / (W / 2), np.abs(s) / (De / 2)); t = np.linspace(0, 1, rr) ** 1.35; rad = k[None] * (1 - t[:, None]) * .985 + (k[None] * .25 + R * reach) * t[:, None]; X, Z = rad * c, rad * s; P_ = np.stack([X.ravel(), 0 * X.ravel(), Z.ravel()], 1); q = lambda sz, o, sd: noise(P_, sz, sd, o).reshape(X.shape)
    rise = np.clip(t[:, None] / .32, 0, 1) ** 1.6; far = np.clip((t[:, None] - .34) / .30, 0, 1); ridge = (1 - np.abs(q(R * .55, 3, seed + 5))).clip(0) ** 2.2
    if kind == "sea": Y = 0 * X - 1.2 - rise * 2.0
    elif kind == "city": Y = 0 * X - .05
    elif kind == "dunes": Y = rise * height * .34 * (.4 + .9 * (1 - np.abs(np.sin(X / R * 3.1 + Z / R * 1.7 + q(R * .8, 2, seed)))).clip(0) ** 1.4)
    else: Y = rise * height * .30 * (.55 + .75 * q(R * .42, 3, seed)).clip(.08) + far * height * (.10 if kind == "forest" else .55 if kind == "hills" else 1.25) * ridge
    Y[0] = -.06; Y = Y - _a(t[:, None] < .001) * 0; V = np.stack([X, Y, Z], 2).reshape(-1, 3); i = (np.arange(rr - 1)[:, None] * n + np.arange(n)[None]).ravel(); j = (np.arange(rr - 1)[:, None] * n + (np.arange(n)[None] + 1) % n).ravel(); F = np.vstack([np.stack([i, j, i + n], 1), np.stack([j, j + n, i + n], 1)]); land = Mesh(V, F); fn, _ = land.face_normals(); land = land if fn[:, 1].mean() > 0 else land.flip(); land.angle = 24
    H = max(Y.max(), 1); cols = dict(hills=(ground, "#7f9a58", "#8d8f86", "#f4f7fb"), forest=(ground, "#3f6b3c", "#4f7a45", "#7f8f78"), mountains=(ground, "#76805f", "#7d7c80", "#fbfdff"), dunes=(ground, shift(ground, .15), shift(ground, .25), shift(ground, .35)), sea=("#3fa0cf", "#2b7fb5", "#2b7fb5", "#2b7fb5"), city=("#4a4b52",) * 4)[kind]
    def paint_(k_):
        y = k_.P[:, 1] / H + k_.noise(R * .10, 3, 9) * .07; k_.color[:] = rgb(cols[0]); k_.color[:] = mix(k_.color, rgb(cols[1]), step(y, .06, .26)); k_.color[:] = mix(k_.color, rgb(cols[2]), step(y + (1 - k_.N[:, 1]) * .9, .42, .62)); k_.color[:] = mix(k_.color, rgb(cols[3]), step(y - (1 - k_.N[:, 1]) * .35, .62, .70)) if kind in ("hills", "mountains") else k_.color; k_.color[:] *= (1 + .10 * k_.noise(R * .05, 2, 7))[:, None]
        if kind == "sea": w = np.abs(k_.noise(R * .06, 3, 4, (1, 1, 3))); k_.color[:] = mix(k_.color, rgb("#d8f4ff"), (1 - step(w, .02, .07)) * .5); k_.rough[:] = .12
    m.add("land", land, Paint(cols[0], .95, roblox="Grass" if kind not in ("sea", "dunes", "city") else "Sand" if kind == "dunes" else "SmoothPlastic", layers=[paint_, shade(.25, .10)]))
    at = lambda f, a: (lambda u, w_: (V.reshape(rr, n, 3)[u, w_] * 1.0))(int(np.clip(np.searchsorted(t, f), 1, rr - 2)), int(a / TAU * n) % n)
    if kind in ("hills", "forest", "mountains"):
        V2, F2, c0 = [], [], 0; N_ = 620 if kind == "forest" else 380
        for i in range(N_):
            f = .10 + .42 * g.random() ** (1.4 if kind == "forest" else .8); a = g.uniform(0, TAU); u = np.interp(f, t, np.arange(rr)); w_ = a / TAU * n; u0, w0 = int(u), int(w_); G = V.reshape(rr, n, 3); fu, fw = u - u0, w_ - w0; b = (G[u0, w0 % n] * (1 - fu) + G[u0 + 1, w0 % n] * fu) * (1 - fw) + (G[u0, (w0 + 1) % n] * (1 - fu) + G[u0 + 1, (w0 + 1) % n] * fu) * fw
            if noise(b[None], R * .30, seed + 3, 2)[0] < -.12 and kind != "forest": continue
            h = g.uniform(8, 15) * (1.15 if kind == "forest" else 1)
            for y0, r0, y1 in ((.02, .30, .62), (.34, .22, 1.0)): p0 = g.uniform(0, 2); ring = [b + _a([math.cos(p0 + q_ * TAU / 5) * r0 * h, y0 * h, math.sin(p0 + q_ * TAU / 5) * r0 * h]) for q_ in range(5)]; V2 += ring + [b + _a([0, y1 * h, 0])]; F2 += [[c0 + (q_ + 1) % 5, c0 + q_, c0 + 5] for q_ in range(5)]; c0 += 6
        wd = Mesh(_a(V2), np.array(F2)); wn, _ = wd.face_normals(); wd = wd if wn[:, 1].mean() > 0 else wd.flip(); wd.angle = 30; m.add("wood", wd, Paint("#3c6e45" if kind != "mountains" else "#3a5f4a", .95, roblox="LeafyGrass", layers=[vary(.30, R * .25), vary(.18, 5, 8), shade(.35, .18, .2)]))
    if kind == "sea": [m.add(f"island{i}", ball(1, 12).facet(.18, i).scale(g.uniform(12, 26), g.uniform(8, 20), g.uniform(12, 24)).move(math.cos(a) * R * g.uniform(1.7, 2.7), -2, math.sin(a) * R * g.uniform(1.7, 2.7)), p.rock("#8a8a80", .7)) for i, a in enumerate(np.arange(6) * TAU / 6 + g.uniform(-.3, .3, 6))]
    if kind == "city":
        B = []
        for i in range(170): a = g.uniform(0, TAU); f = 1.12 + 1.9 * g.random(); w_, h = g.uniform(9, 20), g.uniform(.35, 1.0) ** 1.6 * height * 2.4 * (.55 + .45 * f / 2); kk = 1 / max(abs(math.cos(a)) / (W / 2), abs(math.sin(a)) / (De / 2)); B.append(box(w_, h, g.uniform(9, 20)).turn(y=g.choice([0, 0, 15, -20])).move(math.cos(a) * (kk + 12 + (f - 1.12) * R * .8), h / 2 - .5, math.sin(a) * (kk + 12 + (f - 1.12) * R * .8)))
        win = lambda k_: (lambda u, v: (lambda on, tint: (k_.color.__setitem__(on, np.where(tint[on][:, None] < .55, rgb("#ffd98a")[None], np.where(tint[on][:, None] < .8, rgb("#8fe3ff")[None], rgb("#ff8ad0")[None]))), k_.glow.__setitem__(on, .9)))((u % 1 > .30) & (v % 1 > .42) & (np.abs(k_.N[:, 1]) < .4) & (hash3(np.floor(u).astype(int), np.floor(v).astype(int), np.abs(k_.N).argmax(1), 5) < .42), hash3(np.floor(u).astype(int), np.floor(v).astype(int), 0 * u.astype(int), 9)))(np.where(np.abs(k_.N[:, 0]) > .7, k_.P[:, 2], k_.P[:, 0]) / 2.6, k_.P[:, 1] / 3.2); m.add("towers", join(*B), Paint("#2b2f45", .6, layers=[vary(.25, 22), win]), sharp=1.4)
    m.want.clear(); return m
READY["horizon"] = horizon
for _n, _f in list(READY.items()): READY[_n] = globals()[_f.__name__] = props._keyed(_f)
