"""Materials: how a surface looks. They are painted in 3D over the body, so patterns run on across every seam, edges get their wear and gaps their dirt by themselves.

steel()  gold()  wood()  leather() ... give ready ones. Change them:  steel("#8090a0", worn=.8)  or build your own:  Paint("#336699", rough=.4)
Every Paint is a list of layers; .add(layer) puts another one on top."""
import numpy as np
from shapes import noise, cells, _a


def rgb(c):
    if isinstance(c, str):
        c = c.lstrip("#"); c = "".join(x * 2 for x in c) if len(c) == 3 else c; return _a([int(c[i:i + 2], 16) for i in (0, 2, 4)]) / 255
    c = _a(c); return c / 255 if c.max() > 1.001 else c
def mix(a, b, t): t = np.clip(np.atleast_1d(t), 0, 1)[:, None]; return a * (1 - t) + b * t
def shift(c, light=0.0, warm=0.0, sat=1.0):
    """lighter/darker (-1..1) and warmer/cooler. Shadows look alive when they go cooler, lights when they go warmer"""
    c = rgb(c); g = c.mean(-1, keepdims=True); c = g + (c - g) * sat; c = c + (1 - c) * light if light > 0 else c * (1 + light); return np.clip(c * (1 + warm * _a([.35, .02, -.35])), 0, 1)
def step(x, a, b): t = np.clip((x - a) / (b - a + 1e-12), 0, 1); return t * t * (3 - 2 * t)


class Spot:
    """what a layer knows about each picture point: P place (after the pose), R place before bending, N direction it faces, ao openness 0..1, edge distance in studs to an outer edge,
    gap distance to an inner corner, px size of one picture point in studs (no line should be thinner than 2 px), h height 0..1 on the piece, size of the piece, seed. A layer changes: color (n,3), rough, metal, glow, bump (studs up or down)."""
    def __init__(s, P, R, N, ao, edge, gap, box, seed): s.P, s.R, s.N, s.ao, s.edge, s.gap, s.seed = P, R, N, ao, edge, gap, seed; s.lo, s.hi = box; s.size = s.hi - s.lo; s.h = (P[:, 1] - s.lo[1]) / max(s.size[1], 1e-6); s.n = len(P); s.unit = float(np.linalg.norm(s.size)) or 1; s.px = .004; s.color = np.zeros((s.n, 3)); s.rough, s.metal, s.glow, s.bump = (np.zeros(s.n) for _ in range(4))
    def noise(s, size, octaves=1, seed=0, stretch=(1, 1, 1)): return noise(s.R / _a(stretch), size, s.seed + seed, octaves)


class Paint:
    def __init__(s, color="#cccccc", rough=.6, metal=0.0, glow=0.0, clear=0.0, roblox="SmoothPlastic", layers=()): s.color, s.rough, s.metal, s.glow, s.clear, s.roblox, s.layers = rgb(color), rough, metal, glow, clear, roblox, list(layers)
    def add(s, *layers): return Paint(s.color, s.rough, s.metal, s.glow, s.clear, s.roblox, s.layers + list(layers))
    def tint(s, color, how=1.0): import copy; o = copy.copy(s); o.color = s.color * (1 - how) + rgb(color) * how; return o
    def apply(s, k):
        k.color[:] = s.color; k.rough[:] = s.rough; k.metal[:] = s.metal; k.glow[:] = s.glow
        for l in s.layers: l(k)
        k.color[:] = np.clip(k.color, 0, 1); k.rough[:] = np.clip(k.rough, .04, 1); k.metal[:] = np.clip(k.metal, 0, 1); k.glow[:] = np.clip(k.glow, 0, 1)


# ---------------------------------------------------------------- layers: each returns a function(spot)
def shade(dark=.35, light=.18, top=.10):
    """the painter's base: darker and cooler in gaps and below, lighter and warmer above. Makes a flat colour look finished"""
    def f(k): up = k.N[:, 1]; d = np.clip((1 - k.ao) * 1.5, 0, 1) * dark + np.clip(-up, 0, 1) * dark * .35 + (1 - k.h) * dark * .30; l = np.clip(up, 0, 1) * top + k.h * light * .6; k.color[:] = k.color * (1 - d)[:, None] * (1 + d[:, None] * _a([-.18, -.04, .22])) ; k.color[:] = k.color + (1 - k.color) * l[:, None] * _a([.95, .82, .62])
    return f
def edges(color=None, width=.02, how=.55, broken=.5, rough=None, metal=None):
    """light along the outer edges, where hands and hits rub the surface"""
    def f(k):
        w0 = min(width, .11 * max(np.median(k.size), .02), .3 * max(k.size.min(), .02)); w = w0 * (1 + broken * k.noise(width * 9, 2, 5)); m = (1 - step(k.edge, w * .45, w)) * how * step(k.noise(width * 22, 2, 6), -1.5 + broken * .9, -.6 + broken * .9)
        k.color[:] = mix(k.color, np.broadcast_to(shift(k.color, .55, .1) if color is None else rgb(color), k.color.shape), m)
        if rough is not None: k.rough[:] = k.rough * (1 - m) + rough * m
        if metal is not None: k.metal[:] = k.metal * (1 - m) + metal * m
    return f
def polish(axis="y", side=-1, width=.2, color="#dfe4ea"):
    """bright ground steel along one end of the piece: the cutting edge of an axe, the point of a spear"""
    def f(k): i = "xyz".index(axis); e = (k.P[:, i] - k.lo[i]) if side < 0 else (k.hi[i] - k.P[:, i]); m = (1 - step(e + k.noise(width, 2, 71) * width * .08, width * .55, width)) * .9; k.color[:] = mix(k.color, rgb(color), m); k.rough[:] = k.rough * (1 - m) + .22 * m; k.bump[:] *= 1 - m
    return f
def dirt(color="#2a2119", how=.6, size=.5, rough=.95):
    """dust and grime in the gaps"""
    def f(k): m = np.clip((1 - k.ao) * 1.6 - .12 + k.noise(size, 3, 11) * .18, 0, 1) * how; k.color[:] = mix(k.color, rgb(color), m); k.rough[:] = k.rough * (1 - m) + rough * m; k.metal[:] *= 1 - m * .8
    return f
def spots(color, size=.3, how=.5, much=.3, seed=20, octaves=3, rough=None, metal=None, bump=0.0):
    """patches of another colour: rust, moss, stains. much = how much of the surface, 0..1"""
    def f(k):
        m = step(k.noise(size, octaves, seed), .55 - much * 1.3, .75 - much * 1.3) * how; k.color[:] = mix(k.color, rgb(color), m); k.bump[:] += m * bump
        if rough is not None: k.rough[:] = k.rough * (1 - m) + rough * m
        if metal is not None: k.metal[:] = k.metal * (1 - m) + metal * m
    return f
def vary(how=.08, size=.4, seed=30, octaves=3):
    """a colour is never the same everywhere"""
    def f(k): k.color[:] *= (1 + how * k.noise(size, octaves, seed))[:, None]; k.rough[:] += how * .8 * k.noise(size * .6, 2, seed + 3)
    return f
def fade(color, frm=0.0, to=1.0, axis="y", how=1.0):
    """a colour that grows along an axis of the piece, 0 = low end, 1 = high end"""
    def f(k): i = "xyz".index(axis); t = (k.P[:, i] - k.lo[i]) / max(k.size[i], 1e-6); k.color[:] = mix(k.color, rgb(color), step(t, frm, to) * how if to > frm else (1 - step(t, to, frm)) * how)
    return f
def scratches(how=.35, size=.35, seed=40, color=None, count=14):
    """straight thin marks of use, size = their length in studs"""
    def f(k):
        g = np.random.default_rng(k.seed * 131 + seed); m = np.zeros(k.n); L = min(size, .3 * max(k.size.max(), .05)); w = max(.004, min(.007, L * .03))
        for i in g.integers(0, k.n, count):
            c, n = k.P[i], k.N[i]; u = np.cross(n, g.normal(size=3)); u /= np.linalg.norm(u) + 1e-9; d = k.P - c; t = d @ u; l = L * g.uniform(.3, 1) / 2; q = np.linalg.norm(d - t[:, None] * u, axis=1); m = np.maximum(m, (1 - step(q, w * .5, w * 1.4)) * (1 - np.abs(t) / l).clip(0) ** .5 * (k.N @ n > .8) * g.uniform(.4, 1))
        k.color[:] = mix(k.color, shift(k.color, .5) if color is None else np.broadcast_to(rgb(color), k.color.shape), m * how); k.bump[:] -= m * .002; k.rough[:] += m * .12
    return f
def grain(dark, how=.7, size=.10, along="y", rings=True, seed=50):
    """wood fibres along an axis of the piece (before it was bent)"""
    def f(k):
        i = "xyz".index(along); st = np.ones(3); st[i] = 16; w = k.noise(size * 2.2, 2, seed, st); a = k.noise(size * .5, 2, seed + 1, st * 1.4); u, v = [j for j in range(3) if j != i]; r = np.hypot(k.R[:, u] + .37 * size, k.R[:, v] * 1.2) + w * size * .5; line = .5 + .5 * np.sin(r / size * 7) if rings else .5 + w * .5
        m = np.clip(line ** 2 * .55 + np.clip(a, 0, 1) * .65, 0, 1) * how; k.color[:] = mix(k.color, rgb(dark), m); k.bump[:] -= m * .006; k.rough[:] += m * .1
    return f
def planks(width=.5, length=3.0, gap=.02, along="x", across="y", seed=60):
    """boards with gaps, each a little different"""
    def f(k):
        a, c = "xyz".index(along), "xyz".index(across); row = np.floor(k.R[:, c] / width); q = k.R[:, a] / length + row * .37; col = np.floor(q); d = np.minimum(np.abs((k.R[:, c] / width) % 1 - .5) * -width + width / 2, (np.abs(q % 1 - .5) * -1 + .5) * length); from shapes import hash3
        r = hash3(row.astype(int), col.astype(int), np.zeros(k.n, int), seed); m = 1 - step(d, gap * .4, gap * 1.4); k.color[:] *= (.82 + .36 * r)[:, None]; k.color[:] = mix(k.color, k.color * .25, m); k.bump[:] -= m * gap * .8; k.edge[:] = np.minimum(k.edge, d)
    return f
def bricks(w=1.0, h=.4, gap=.05, mortar="#8d877c", seed=70, vary_=.35):
    def f(k):
        from shapes import hash3
        ax = np.abs(k.N).argmax(1); u = np.where(ax == 0, k.R[:, 2], k.R[:, 0]); v = np.where(ax == 1, k.R[:, 2], k.R[:, 1]); row = np.floor(v / h); q = u / w + (row % 2) * .5; col = np.floor(q); d = np.minimum((.5 - np.abs(q % 1 - .5)) * w, (.5 - np.abs(v / h % 1 - .5)) * h) + k.noise(gap * 4, 2, seed + 1) * gap * .3; r = hash3(row.astype(int), col.astype(int), ax, seed); m = 1 - step(d, gap * .35, gap * .8)
        k.color[:] *= (1 - vary_ / 2 + vary_ * r)[:, None]; k.color[:] = mix(k.color, rgb(mortar), m); k.bump[:] -= m * gap * .6; k.rough[:] += m * .1; k.edge[:] = np.where(m > .5, 9, np.minimum(k.edge, d - gap * .5))
    return f
def stones(size=.6, gap=.05, mortar="#3b3a3a", seed=80, vary_=.35, round=True):
    """a wall or skin of irregular cells: rock wall, scales, cobbles, cracked earth, tortoise shell"""
    def f(k): d, r = cells(k.R, size, k.seed + seed); m = 1 - step(d, gap * .4, gap); k.color[:] *= (1 - vary_ / 2 + vary_ * r)[:, None]; k.color[:] = mix(k.color, rgb(mortar), m); k.bump[:] += (np.minimum(d, size * .22) if round else 0) * .35 - m * gap * .3; k.edge[:] = np.where(m > .5, 9, np.minimum(k.edge, d - gap * .6))
    return f
def cracks(color="#1c1a19", size=.8, width=.012, how=.9, glow=0.0, seed=90, much=.6, stretch=(1, 1, 1)):
    """thin broken lines. glow > 0: light comes out of them (lava, magic)"""
    def f(k):
        Q = (k.R + np.stack([k.noise(size * .35, 2, seed + i) for i in range(3)], 1) * size * .16) / _a(stretch); d, _ = cells(Q, size, k.seed + seed, 1.0); on = step(k.noise(size * 1.6, 1, seed + 5), .35 - much, .55 - much); m = (1 - step(d, width * .4, width)) * on * how; k.color[:] = mix(k.color, rgb(color), m); k.bump[:] -= m * width * .8; k.glow[:] = np.maximum(k.glow, m * glow)
        if glow: h = np.exp(-d / (width * 5)) * on * how; k.color[:] = mix(k.color, rgb(color), h * .45); k.glow[:] = np.maximum(k.glow, h * glow * .35)
    return f
def weave(size=.05, how=.25, seed=0):
    """cloth threads"""
    def f(k): ax = np.abs(k.N).argmax(1); u = np.where(ax == 0, k.R[:, 2], k.R[:, 0]); v = np.where(ax == 1, k.R[:, 2], k.R[:, 1]); a, b = np.sin(u / size * np.pi), np.sin(v / size * np.pi); m = np.where((np.floor(u / size) + np.floor(v / size)) % 2 == 0, np.abs(a), np.abs(b)); k.color[:] *= (1 - how + how * m)[:, None]; k.bump[:] += m * size * .05
    return f
def stitches(at=.04, length=.07, color="#e8d9b0", seed=0):
    """a seam that follows the outer edges"""
    def f(k): t = (k.R @ _a([.61, .55, .57])) / length; m = (np.abs(k.edge - at) < at * .16) & (t % 1 < .62); k.color[m] = rgb(color); k.bump[m] += .006
    return f
def bands(color, width=.1, gap=.4, axis="y", start=0.0, rough=None, metal=None, bump=0.0, count=None, glow=0.0):
    """stripes across an axis (studs, from the low end)"""
    def f(k):
        i = "xyz".index(axis); x = k.R[:, i] - k.R[:, i].min() - start; n = np.floor(x / (width + gap)); m = (x >= 0) & (x % (width + gap) < width) & ((n < count) if count else True); k.color[m] = rgb(color); k.bump[m] += bump; k.glow[m] = np.maximum(k.glow[m], glow)
        if rough is not None: k.rough[m] = rough
        if metal is not None: k.metal[m] = metal
    return f
def where(test, *layers):
    """layers only where test(spot) is true, e.g. where(lambda k: k.N[:,1] > .7, spots("#4a7a2a"))"""
    def f(k):
        m = _a(test(k)).astype(float); old = [a.copy() for a in (k.color, k.rough, k.metal, k.glow, k.bump)]
        for l in layers: l(k)
        for a, o in zip((k.color, k.rough, k.metal, k.glow, k.bump), old): w = m[:, None] if a.ndim == 2 else m; a[:] = o * (1 - w) + a * w
    return f
def picture_on(path, axis="z", side=-1, at=(0, 0), size=1.0, depth=.6, glow=0.0):
    """prints an image (with transparency) on one side of the piece: an emblem, a face, a sign. at: centre on the piece (studs from its middle)"""
    def f(k):
        from PIL import Image
        im = path if isinstance(path, Image.Image) else Image.open(path); A = np.asarray(im.convert("RGBA"), float) / 255; i = "xyz".index(axis); c = (k.lo + k.hi) / 2; q = k.P - c; u = (q[:, 0] * (1 if side > 0 else -1) if i != 0 else q[:, 2] * (-1 if side > 0 else 1)); v = q[:, 1] if i != 1 else q[:, 2] * -side; w = size * A.shape[1] / A.shape[0]; x, y = (u - at[0]) / w + .5, .5 - (v - at[1]) / size; ok = (x > 0) & (x < 1) & (y > 0) & (y < 1) & (k.N[:, i] * side > 1 - depth)
        from render import sample
        s = sample(A, np.stack([x[ok], 1 - y[ok]], 1)); a = s[:, 3:]; k.color[ok] = k.color[ok] * (1 - a) + s[:, :3] * a; k.glow[ok] = np.maximum(k.glow[ok], a[:, 0] * glow)
    return f


# ---------------------------------------------------------------- ready materials
def plain(color="#cccccc", rough=.55, soft=True): return Paint(color, rough, layers=[vary(.03), shade(.32, .14), edges(None, .018, .35, .3)] if soft else [])
def toon(color="#e0503a"): return Paint(color, .8, layers=[shade(.45, .22, .14), edges(None, .03, .5, .15)])
def steel(color="#a3acb8", worn=.4, rough=.32): return Paint(color, rough, 1.0, roblox="Metal", layers=[vary(.07, .5), shade(.42, .10, .05), scratches(.3 + worn * .4), edges("#f1f4f8", .013 + .010 * worn, .45 + worn * .25, .12, .22, 1.0), dirt("#23211f", .35 + worn * .35)])
def iron(color="#5b5f66", worn=.6): return Paint(color, .55, 1.0, roblox="Metal", layers=[vary(.12, .3), hammered(.012), shade(.4, .04), edges("#d6dbe2", .030, .85, .25, .28, 1.0), scratches(.4, .3), spots("#6b3d22", .16, .45 * worn, .10 + .10 * worn, 21, 4, .95, .1), dirt("#1b1816", .6)])
def gold(color="#e2a93b", worn=.2): return Paint(color, .26, 1.0, roblox="Metal", layers=[vary(.05), shade(.42, .08, .05), edges("#fff0b8", .022, .75, .25, .16, 1.0), dirt("#4a2a10", .5 + worn * .3)])
def bronze(color="#a8703a", green=.25): return Paint(color, .4, 1.0, roblox="Metal", layers=[vary(.08), shade(.4, .06), spots("#4f8f7a", .3, .75, green * .7, 22, 4, .9, .1), edges("#ecc08a", .022, .7, .4, .25, 1.0), dirt("#24180f", .6)])
def hammered(depth=.012, size=.14): return lambda k: k.bump.__iadd__(k.noise(size, 2, 3) * depth * .35)
def rust(color="#7a4022"): return Paint(color, .95, .15, roblox="CorrodedMetal", layers=[spots("#4a2716", .2, .8, .5, 23, 4), spots("#b5642d", .12, .7, .28, 24, 4), spots("#75787c", .35, .7, .12, 25, 3, .5, .9), shade(.35, .06), edges("#c98a55", .02, .5, .6), dirt("#1d120c", .6)])
def wood(color="#9c6a3c", dark="#5a3619", along="y", worn=.4): return Paint(color, .78, roblox="Wood", layers=[grain(dark, .75, .09, along), vary(.10, .5), shade(.38, .10), edges(shift(color, .38, .12), .022, .45 + worn * .35, .5), dirt("#1f130b", .5)])
def old_wood(along="y"): return wood("#7d6a55", "#3d3026", along, .8).add(cracks("#1d1611", .16, .012, .7, much=.55, stretch=[(14 if a == along else 1) for a in "xyz"]))
def painted_wood(color="#3b7a8c", along="y", worn=.5): return Paint(color, .7, roblox="WoodPlanks", layers=[vary(.08, .4), shade(.35, .12), spots("#8a6238", .12, .95, .02 + worn * .09, 26, 4, .85, 0, -.006), edges("#a87a49", .035, .9, .6), dirt("#1f1a16", .5)])
def leather(color="#6b4226", worn=.5, seam=False): return Paint(color, .72, roblox="Leather", layers=[lambda k: k.bump.__iadd__(np.minimum(cells(k.R, .045, 5)[0], .01) * .6), vary(.12, .25), shade(.40, .10), edges(shift(color, .32, .15), .03, .4 + worn * .3, .5), dirt("#140c07", .55)] + ([stitches()] if seam else []))
def cloth(color="#8e2f33", threads=.04): return Paint(color, .95, roblox="Fabric", layers=[weave(threads, .09), vary(.07, .5), shade(.42, .16, .12), edges(None, .02, .25, .3), dirt(shift(color, -.75, -.3), .45)])
def denim(color="#34507c"): return Paint(color, .95, roblox="Fabric", layers=[weave(.03, .30), vary(.10, .9, 27, 2), lambda k: k.color.__setitem__(slice(None), mix(k.color, rgb("#93abd0"), .30 * step(k.noise(1.1, 2, 27), -.7, 1.2) * np.clip(np.abs(k.N[:, 2]), 0, 1))), shade(.4, .1), edges("#b9c9e2", .025, .6, .4)])
def fur(color="#7a5636", tip="#c79a68", length=.12): return Paint(color, .98, roblox="Fabric", layers=[lambda k: _fur(k, rgb(tip), length), shade(.5, .10), dirt(shift(color, -.7), .5)])
def _fur(k, tip, L): Q = k.R / _a([1, 4.5, 1]); m = np.clip(noise(Q, L * .33, k.seed, 2) * .5 + .5, 0, 1); k.color[:] = mix(k.color, tip, m ** 1.6 * .85); k.bump[:] += m * L * .10
def skin(color="#d9a066"): return Paint(color, .62, layers=[vary(.05, .4), spots(shift(color, -.05, .5), .7, .35, .35, 28, 2), shade(.34, .16), edges(None, .02, .2, .2)])
def scales(color="#3f7d4e", size=.16, rim="#1d3a2a"): return Paint(color, .45, layers=[vary(.10, .6), stones(size, .018, rim, 81, .4), shade(.4, .14), edges(shift(color, .5, .2), .016, .5, .2)])
def bone(color="#e2d6b8"): return Paint(color, .7, layers=[vary(.06, .3), spots("#a88d5e", .3, .5, .3, 29, 4), cracks("#5e4a30", .5, .007, .6, much=.3), shade(.42, .1), edges("#fffbe9", .02, .5, .3), dirt("#4b3620", .7)])
def rock(color="#7c7a78", moss=0.0): return Paint(color, .95, roblox="Slate", layers=[vary(.16, .5, 31, 5), lambda k: k.bump.__iadd__(k.noise(.18, 4, 3) * .02), cracks("#2f2d2d", .9, .012, .8, much=.45), shade(.42, .12), edges(shift(color, .42, .05), .035, .75, .7), dirt("#26221f", .6)] + ([where(lambda k: step(k.N[:, 1] + k.noise(.3, 3, 7) * .5, .75 - moss, 1.0 - moss * .7), Paint_layer("#5a7f34", .95), vary(.25, .1, 8))] if moss else []))
def Paint_layer(color, rough=None, metal=None):
    def f(k):
        k.color[:] = rgb(color)
        if rough is not None: k.rough[:] = rough
        if metal is not None: k.metal[:] = metal
    return f
def marble(color="#ece9e4", vein="#8d8f98"): return Paint(color, .22, roblox="Marble", layers=[lambda k: k.color.__setitem__(slice(None), mix(k.color, rgb(vein), (1 - np.abs(k.noise(.9, 5, 9))) ** 9 * .8)), shade(.25, .06), edges("#ffffff", .015, .4, .2)])
def brick(color="#9a4a35"): return Paint(color, .9, roblox="Brick", layers=[bricks(), vary(.14, .12), shade(.3, .06), edges(shift(color, .3, .1), .03, .6, .5), dirt("#2a1f1a", .5)])
def cobble(color="#8a8680"): return Paint(color, .9, roblox="Cobblestone", layers=[stones(.55, .06), vary(.12, .15), shade(.35, .08), edges(shift(color, .35), .04, .6, .4), dirt("#25211e", .5)])
def grass(color="#5f9a3a"): return Paint(color, .98, roblox="Grass", layers=[vary(.25, .08, 32, 2), spots("#87b84a", .5, .5, .4, 33, 3), shade(.4, .14), dirt("#2b3a17", .5)])
def gem(color="#38b6ff", glow=.25): return Paint(color, .08, .0, glow, roblox="Glass", layers=[lambda k: k.color.__setitem__(slice(None), np.clip(k.color * (.55 + .75 * hash_face(k))[:, None], 0, 1)), fade(shift(color, .55), .35, 1.0, "y", .30), edges(shift(color, .75), .007, .45, .1)])
def hash_face(k): from shapes import hash3; q = np.round(k.N * 6).astype(int); return hash3(q[:, 0], q[:, 1], q[:, 2], 4)
def glass(color="#bfe4f2", clear=.65): return Paint(color, .05, 0, 0, clear, "Glass")
def neon(color="#39e6ff"): return Paint(color, .5, 0, 1.0, roblox="Neon")
def lava(): return Paint("#2a1c18", .95, roblox="CrackedLava", layers=[vary(.2, .3), lambda k: k.bump.__iadd__(k.noise(.2, 4, 3) * .02), cracks("#ff7a18", .55, .04, 1.0, 1.0, much=.9), shade(.3, .04)])
def ice(color="#a8def5"): return Paint(color, .12, 0, .06, roblox="Ice", layers=[vary(.10, .4), cracks("#f4fdff", .5, .012, .8, much=.6), shade(.3, .25, .2), edges("#ffffff", .03, .8, .3)])
def slime(color="#58d64a"): return Paint(color, .10, 0, .10, .15, layers=[shade(.45, .3, .2), spots(shift(color, .5), .15, .6, .15, 34, 2)])
def carbon(color="#24272c"): return Paint(color, .35, .3, roblox="Metal", layers=[weave(.04, .45), shade(.3, .05), edges("#8d97a5", .015, .7, .2)])
def camo(a="#5d6b3c", b="#3c4a2b", c="#8b7d56", d="#23281d"): return Paint(a, .9, roblox="Fabric", layers=[spots(b, .5, 1, .42, 35, 2), spots(c, .45, 1, .28, 36, 2), spots(d, .35, 1, .2, 37, 2), weave(.04, .1), shade(.35, .1)])
def rainbow(): return Paint("#ffffff", .5, layers=[lambda k: k.color.__setitem__(slice(None), np.clip(np.abs((((k.h * .85)[:, None] + _a([0, 2 / 3, 1 / 3])) * 6) % 6 - 3) - 1, 0, 1)), shade(.25, .1)])
