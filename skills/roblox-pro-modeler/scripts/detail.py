"""The finest layer: engraving, scrollwork, knots, panel lines, rivets, chips, chains, feathers, fur, folds, leaves. What makes people zoom in.

PATTERNS are flat Shapes:   scroll()  filigree(w, h)  braid(length)  meander(n)  flames(w, h)  circuit(w, h)  sunburst(n)  laurel()  dragon_eye() …  stroke(points, widths) draws your own line
On a surface they are paint layers:   gold().add(engrave(filigree(2, .6), "x"))          engrave cuts in, emboss raises, inlay fills with another material or light
                                      steel().add(panels(.8, accent="#e0503a"))           machine plates with gaps, bolts and vents
                                      damascus()  hamon(...)  enamel()  car_paint()  bark()  feathers()  brushed()  obsidian()  pearl()  velvet()  are whole materials
As bodies (Mesh):   rivets(points)  chain(a, b)  rope(points)  feather(L, w)  wing(...)  tufts(blob, …)  chips(mesh)  drape(...)  leafy(...)  buckle()  spikes_along(...)
Rule: detail sits in ONE third of a thing (guard, chest, face). The rest stays quiet, or nobody sees any of it."""
import functools, math
import numpy as np
from shapes import *
from shapes import _a, m3, hash3
from paint import Paint, rgb, mix, shift, step, vary, shade, edges, dirt, scratches, spots, where, noise, cells, fade
import paint as P

def times(fn):
    """a layer that makes the colour darker or lighter: times(lambda k: 1 - .4 * (k.noise(.2) > 0))"""
    def f(k): k.color[:] *= np.broadcast_to(fn(k), (k.n,))[:, None]
    return f
def toward(color, fn, glow=0.0):
    """a layer that mixes another colour in where fn(k) says (0..1)"""
    def f(k): t = np.broadcast_to(np.clip(fn(k), 0, 1), (k.n,)); k.color[:] = mix(k.color, rgb(color), t); k.glow[:] = np.maximum(k.glow, t * glow)
    return f

# ================================================================ drawing lines as Shapes
def stroke(points, width=.05, tip=.15, smooth=6, closed=False):
    """a line as a Shape. width: a number (thick in the middle, thin at both ends when tip < 1) or one number per point"""
    Q = _a(points); w = np.full(len(Q), width, float) if np.ndim(width) == 0 else _a(width); Q = np.c_[Q, w]; Q = smooth_curve(Q, smooth, closed) if smooth and len(Q) > 2 else Q; P2, w = Q[:, :2], Q[:, 2].clip(.0005); n = len(P2)
    if np.ndim(width) == 0 and tip < 1 and not closed: t = np.linspace(0, 1, n); w = w * (tip + (1 - tip) * np.sin(t * math.pi) ** .6)
    d = np.gradient(P2, axis=0) if not closed else np.roll(P2, -1, 0) - np.roll(P2, 1, 0); d /= np.linalg.norm(d, axis=1, keepdims=True).clip(1e-9); s = np.stack([-d[:, 1], d[:, 0]], 1) * w[:, None] / 2; L, R = P2 + s, P2 - s; S = []
    for i in range(n if closed else n - 1): j = (i + 1) % n; q = _a([R[i], R[j], L[j], L[i]]); S.append(q if ((q * np.roll(q[:, ::-1], -1, 0)) @ [1, -1]).sum() > 0 else q[::-1])
    a = np.arange(10) / 10 * TAU; k = range(0, n, 1); S += [P2[i] + np.stack([np.cos(a), np.sin(a)], 1) * w[i] / 2 for i in k]; return Shape(m3.CrossSection.non_zero(S))
def union(*S):
    """many Shapes as one (fast)"""
    L = [l for s in S for l in s.loops]; return Shape(m3.CrossSection.batch_boolean([s.cs for s in S], m3.OpType.Add)) if L else S[0]
def scroll(turns=1.6, r=.5, width=.09, hand=1, start=0.0):
    """a spiral that opens like a fern, its centre at (0, 0)"""
    t = np.linspace(.10, 1, int(22 * turns)); a = hand * t * turns * TAU + math.radians(start); q = np.stack([np.cos(a), np.sin(a)], 1) * (r * t ** 1.15)[:, None]; return union(stroke(q, width * (.45 + .75 * np.sin(t * math.pi * .9) ** .7), smooth=0), disc(width * .85, 12).move(*q[0]))
def petal(length=.4, width=.16, bend=.15): t = np.linspace(0, 1, 14); up = np.stack([t * length, bend * t ** 2 * length + np.sin(t * math.pi) ** .8 * width / 2], 1); dn = np.stack([t * length, bend * t ** 2 * length - np.sin(t * math.pi) ** .8 * width / 2], 1); return poly(np.vstack([up, dn[::-1][1:-1]]))
@functools.lru_cache(64)
def filigree(w=2.0, h=.6, seed=1, thick=.055, both=True):
    """a running vine: every wave of the stem holds a rolled fern with leaves. w long and h high, centred. both=True mirrors it to the middle like court armour"""
    L = w / 2 if both else w; n = max(1, round(L / (h * .80))); st = L / n; A = h * .37; t0 = thick * h / .6; x = np.linspace(0, L, n * 16 + 1); y = lambda q: -A * np.cos(q / st * math.pi); S = [stroke(np.stack([x, y(x)], 1), t0 * np.linspace(1.25, .7, len(x)), smooth=0)]
    for i in range(n + 1):
        sg = -1 if i % 2 == 0 else 1; c = _a([i * st, sg * A * .10]); R = _a([st * .46, h * .40]); t = np.linspace(0, 1, 34); a = -sg * t * 1.62 * TAU; r = (1 - t) ** .85 * .92 + .10; q = c + np.stack([np.cos(a), np.sin(a)], 1) * r[:, None] * R
        if i == n: continue
        S.append(stroke(q, t0 * (1.05 - .45 * t), smooth=0)); S.append(disc(t0 * 1.05, 14).move(*q[-1]))
        for j, (tt, ln) in enumerate(((.13, .30), (.22, .27), (.31, .22))): k = int(tt * 33); d = q[k + 1] - q[k]; ang = math.degrees(math.atan2(d[1], d[0])); S.append(petal(h * ln, h * .13, .5 * -sg).turn(ang + sg * 38).move(*q[k])) if abs(q[k][1]) < h * .40 else None
        for s2 in (-1, 1): S.append(petal(h * .24, h * .11, .4 * -sg * s2).turn((90 - 62 * s2) * sg).move(c[0] + st * .02 * s2, sg * A))
    S = union(*S) & rect(4 * w, h * 1.02); S = S & rect(L, 2 * h).move(L / 2, 0) if both else S & rect(L * 1.04, 2 * h).move(L / 2, 0); return union(S, S.mirror("x", False), ngon(4, h * .15).move(0, h * .06), petal(h * .42, h * .16, 0).turn(90).move(0, -h * .02), *[petal(h * .34, h * .13, .5 * s).turn(90 + 42 * s).move(0, -h * .02) for s in (-1, 1)]) if both else S.move(-w / 2, 0)
def braid(length=2.0, h=.3, strands=2, width=.07, gap=.022):
    """a knot band: strands that pass over and under each other"""
    n = max(2, round(length / h)); st = length / n; x = np.linspace(-length / 2, length / 2, n * 14 + 1); A = [np.stack([x, np.sin((x + length / 2) / st * math.pi + k * TAU / strands) * (h - width) / 2], 1) for k in range(strands)]; S = [stroke(q, width, 1, 0) for q in A]; out = S[0]
    for k in range(1, strands): out = out - S[k].grow(gap)
    for k in range(1, strands):                                                                      # every second crossing lies on top
        cut = None
        for i in range(n * 2):
            if i % 2: b = rect(st, h * 1.4).move(-length / 2 + (i + .5) * st, 0); cut = b if cut is None else cut + b
        top = S[k] & (cut if cut is not None else S[k]); low = S[k] - (cut if cut is not None else S[k]); out = (S[0] - (top.grow(gap))) + top + (low - S[0].grow(gap)) if strands == 2 else out + S[k]
    return out
def meander(n=6, size=.3, width=.05):
    """the Greek key"""
    s = size; u = s / 4; q = [(0, 0), (0, 4 * u), (4 * u, 4 * u), (4 * u, u), (2 * u, u), (2 * u, 2.6 * u)]; one = lambda x: union(*[rect(abs(b[0] - a[0]) + width, abs(b[1] - a[1]) + width).move((a[0] + b[0]) / 2 + x, (a[1] + b[1]) / 2) for a, b in zip(q + [(4 * u, 0)][:0], q[1:])], rect(s * 1.25 - s + width, width).move(x - s * .125, 0)); return union(*[one(i * s * 1.25) for i in range(n)]).move(-(n * 1.25 - .25) * s / 2, -s / 2)
def flames(w=2.0, h=.6, n=7, seed=2):
    """licking tongues of fire along the lower line"""
    g = np.random.default_rng(seed); S = [rect(w, h * .16).move(0, h * .08)]
    for i in range(n): x = -w / 2 + (i + .5) * w / n; k = g.uniform(.6, 1.0) * h; b = w / n * .75; d = g.uniform(-.3, .5) * b; S.append(curve((x - b, 0), (x - b * .55, k * .35), (x - b * .15 + d * .4, k * .62), (x + d, k), (x + b * .28 + d * .5, k * .55), (x + b * .7, k * .28), (x + b, 0)))
    return union(*S)
def circuit(w=2.0, h=.8, n=9, seed=3, width=.028):
    """machine lines with bends of 45 degrees and round ends"""
    g = np.random.default_rng(seed); S = []
    for i in range(n):
        y = -h / 2 + (i + .5) * h / n; x = -w / 2 if g.random() < .5 else w / 2; d = 1 if x < 0 else -1; q = [(x, y)]
        for _ in range(g.integers(2, 4)): L = g.uniform(.15, .4) * w; q.append((q[-1][0] + d * L, q[-1][1])); j = g.choice([-1, 1]) * h / n * g.integers(1, 3); q.append((q[-1][0] + d * abs(j), float(np.clip(q[-1][1] + j, -h / 2, h / 2))))
        S.append(stroke(q, width, 1, 0)); S.append(disc(width * 1.7, 10).move(*q[-1])); S.append(disc(width * .8, 8).move(*q[-1]))
    return union(*S) & rect(w, h)
def sunburst(n=16, r=1.0, inner=.45, gap=.35): return union(*[poly((inner * r * math.cos(a - s), inner * r * math.sin(a - s)), (r * (1 if i % 2 else .78) * math.cos(a), r * (1 if i % 2 else .78) * math.sin(a)), (inner * r * math.cos(a + s), inner * r * math.sin(a + s))) for i in range(n) for a, s in [(i / n * TAU, math.pi / n * (1 - gap))]])
def laurel(r=1.0, n=9, open_=50): return union(*[petal(r * .34, r * .13, .3).turn(math.degrees(a) + 90 + s * 26).move(math.cos(a) * r, math.sin(a) * r) for s in (-1, 1) for a in np.radians(np.linspace(-90 + 8, 90 - open_, n))], stroke(np.stack([np.cos(q := np.radians(np.linspace(-90, 90 - open_, 30))), np.sin(q)], 1) * r, r * .035, 1, 0)).mirror("x")
def dragon(size=1.0):
    """a dragon's head from the side with horn, mane and fangs: a crest for shields, banners and blades. Looks to +x"""
    head = curve((.98, .02), (.94, .16), (.78, .20), (.62, .17), (.50, .26), (.34, .36), (.12, .40), (-.10, .34), (-.30, .16), (-.46, -.12), (-.62, -.46), (-.78, -.88), (-.30, -.98), (-.10, -.70), (.02, -.44), (.16, -.30), (.34, -.30), (.50, -.38), (.68, -.36), (.80, -.28), (.62, -.24), (.46, -.18), (.34, -.08), (.50, -.10), (.74, -.10), (.92, -.08), n=5)
    horns = union(curve((.10, .34), (-.10, .60), (-.40, .78), (-.86, .86), (-.52, .62), (-.30, .40), (-.16, .24), n=5), curve((-.14, .28), (-.42, .40), (-.80, .40), (-.50, .22), (-.28, .06), n=5)); mane = union(*[poly(a, _a(a) + _a(d), b) for a, d, b in (((-.34, .10), (-.52, .02), (-.44, -.10)), ((-.44, -.10), (-.50, -.10), (-.54, -.32)), ((-.54, -.32), (-.46, -.18), (-.64, -.56)), ((-.64, -.56), (-.36, -.24), (-.74, -.80)))])
    teeth = union(*[poly((x, -.08), (x + .07, -.08), (x + .035 - .02, -.08 - L)) for x, L in ((.80, .14), (.68, .08), (.56, .10))], *[poly((x, -.27), (x + .06, -.27), (x + .01, -.27 + L)) for x, L in ((.62, .09), (.50, .07))]); eye = poly((.30, .17), (.52, .12), (.40, .06), (.28, .08)); lines = union(stroke([(-.06, .10), (-.22, -.08), (-.34, -.34)], .035), stroke([(.10, .0), (-.04, -.18), (-.14, -.42)], .035), stroke([(.86, .10), (.80, .07), (.84, .04)], .03, 1), stroke([(.10, .22), (-.04, .20), (-.14, .12)], .03))
    return (union(head, horns, mane, teeth) - eye - lines).move(.0, .06).scale(size)
def cloud(w=1.0):
    """the curled cloud of East Asian ornament"""
    return union(scroll(1.4, .26, .075, 1, 200).move(-.18, 0), scroll(1.4, .20, .065, -1, -20).move(.24, -.04), stroke([(-.60, -.26), (-.2, -.27), (.25, -.25), (.62, -.24)], .07), stroke([(-.40, .10), (-.1, .31), (.18, .22)], .06)).scale(w)
def runes(n=6, length=2.0, size=.2, seed=1): import epic; S = epic.runes(n, length, -length / 2, 0, size, seed); return S
PATTERNS = dict(filigree=filigree, braid=braid, meander=meander, flames=flames, circuit=circuit, sunburst=sunburst, laurel=laurel, dragon=dragon, cloud=cloud, runes=runes, scroll=scroll)

# ================================================================ the distance to a drawing, for engraving with soft slopes
_DIST = {}
def distance(shape, res=640):
    """(field, lo, hi, step): signed distance in studs, + inside. Remembered for each Shape"""
    k = id(shape)
    if k in _DIST and _DIST[k][0] is shape: return _DIST[k][1]
    from PIL import Image, ImageDraw
    lo, hi = shape.bounds; pad = max(hi - lo) * .06 + 1e-3; lo, hi = lo - pad, hi + pad; st = max(hi - lo) / res; w, h = (np.ceil((hi - lo) / st)).astype(int) + 1; im = Image.new("1", (int(w), int(h))); A = np.zeros((h, w), bool)
    for l in shape.loops: im.paste(0, (0, 0, int(w), int(h))); ImageDraw.Draw(im).polygon([tuple(p) for p in ((l - lo) / st)], fill=1); A ^= np.asarray(im)
    def far(M):                                                                                      # jump flooding: how far to the nearest True
        Y, X = np.mgrid[0:h, 0:w].astype(np.float32); sx, sy = np.where(M, X, 1e6).astype(np.float32), np.where(M, Y, 1e6).astype(np.float32); D = np.hypot(sx - X, sy - Y); j = 1 << int(math.ceil(math.log2(max(w, h))) - 1)
        while j >= 1:
            for dy in (-j, 0, j):
                for dx in (-j, 0, j):
                    if dx or dy: a, b = np.roll(sx, (dy, dx), (0, 1)), np.roll(sy, (dy, dx), (0, 1)); d = np.hypot(a - X, b - Y); n = d < D; sx, sy, D = np.where(n, a, sx), np.where(n, b, sy), np.where(n, d, D)
            j //= 2
        return D
    f = (np.where(A, far(~A) - .5, -(far(A) - .5)) * st).astype(np.float32); r = (f, lo, hi, st); _DIST[k] = (shape, r); return r
def _on(k, side, at, turn, size, repeat=None, wrap=None, own=False):
    """the place of every point on the drawing plane, and which points look that way"""
    if own: return -k.R[:, 2] / size, k.R[:, 1] / size, np.abs(k.N[:, 0])
    ax, sg = side[-1], -1 if side.startswith("-") else 1; i = "xyz".index(ax); c = (k.lo + k.hi) / 2 if at is None or len(at) == 2 else 0; Q = (k.R if wrap else k.P) - (0 if wrap else c); o = (0, 0) if at is None else at
    if wrap: a = np.arctan2(Q[:, 0], -Q[:, 2]); u, v, see = a * wrap, Q[:, 1] - k.lo[1] * 0, np.ones(k.n)
    else: u, v = {0: (Q[:, 2], Q[:, 1]), 1: (Q[:, 0], Q[:, 2]), 2: (Q[:, 0], Q[:, 1])}[i]; both = side[0] not in "+-"; f = k.N[:, i] * (1 if both else sg); see = np.abs(f) if both else f
    u, v = u - o[0], v - o[1]
    if turn: a = math.radians(-turn); u, v = u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)
    if repeat: u = (u + repeat / 2) % repeat - repeat / 2
    return u / size, v / size, see
def carve(shape, side="x", at=None, turn=0, size=1.0, depth=.03, slope0=.025, color=None, dark=.55, light=.35, rough=None, metal=None, glow=0.0, repeat=None, wrap=None, face=.35, own=False):
    """the one behind engrave, emboss and inlay. side: 'x' both flat sides, '+x' or '-z' one of them, wrap=radius goes round a cylinder. at: centre on the plane, from the middle of the piece. repeat: again every so many studs. own=True: the drawing has the same coordinates as a weapon drawn with epic.cut"""
    def f(k):
        D, lo, hi, st = distance(shape); px = getattr(k, "px", .004); slope = max(slope0, 1.6 * px); u, v, see = _on(k, side, at, turn, size, repeat, wrap, own); x, y = (u - lo[0]) / st, (v - lo[1]) / st; ok = (x >= 0) & (y >= 0) & (x < D.shape[1] - 1.01) & (y < D.shape[0] - 1.01) & (see > face)
        if not ok.any(): return
        x, y = x[ok], y[ok]; x0, y0 = x.astype(int), y.astype(int); fx, fy = x - x0, y - y0; d = ((D[y0, x0] * (1 - fx) + D[y0, x0 + 1] * fx) * (1 - fy) + (D[y0 + 1, x0] * (1 - fx) + D[y0 + 1, x0 + 1] * fx) * fy) * size; m = np.zeros(k.n); m[ok] = step(d, -slope * .35, slope * .35); h = np.zeros(k.n); h[ok] = step(d, -slope * .2, slope); rim = np.zeros(k.n); rim[ok] = np.exp(-((d - (-slope * .7 if depth > 0 else slope * .35)) / (slope * .5)) ** 2)
        if color is not None: k.color[:] = mix(k.color, rgb(color), m)
        if depth > 0: k.color[:] *= (1 - dark * m * (1 if color is None else .25))[:, None]                                 # cut in: dark ground, a bright lip
        else: sh = np.zeros(k.n); sh[ok] = np.exp(-((d + slope * .8) / (slope * .9)) ** 2) * (d < slope * .3); k.color[:] *= (1 - dark * sh)[:, None]
        k.color[:] = mix(k.color, shift(k.color, .7, .1), rim * light); k.bump[:] -= h * depth
        if rough is not None: k.rough[:] = k.rough * (1 - m) + rough * m
        if metal is not None: k.metal[:] = k.metal * (1 - m) + metal * m
        if glow: k.glow[:] = np.maximum(k.glow, m * glow); near = np.zeros(k.n); near[ok] = np.exp(-np.clip(-d, 0, None) / (slope * 2.2)) * (1 - m[ok]); k.color[:] = mix(k.color, rgb(color or "#ffffff"), near * .5 * min(1, glow)); k.glow[:] = np.maximum(k.glow, near * glow * .35)
    return f
def engrave(shape, side="x", depth=.022, **k): return carve(shape, side, depth=abs(depth), **k)
def emboss(shape, side="x", depth=.028, color=None, **k): return carve(shape, side, depth=-abs(depth), color=color, **{"dark": .5, "light": .45, **k})
def inlay(shape, color="#e9b23c", side="x", glow=0.0, **k): return carve(shape, side, color=color, depth=.006, glow=glow, **{"rough": .2, "metal": 0 if glow else 1.0, "dark": .1, "light": .5, "slope0": .016, **k})
def border(at=.06, width=.022, color=None, depth=.014, metal=None, glow=0.0):
    """a line that follows the outer edges at some distance: the finest and cheapest sign of good work"""
    def f(k):
        w = max(width, 3.2 * getattr(k, "px", .004)); m = (1 - step(np.abs(k.edge - at), w * .30, w * .60)); k.color[:] = mix(k.color * (1 - .5 * m * (color is None))[:, None], rgb(color) if color else k.color, m if color else 0 * m); k.bump[:] -= m * depth; k.glow[:] = np.maximum(k.glow, m * glow)
        if metal is not None: k.metal[:] = k.metal * (1 - m) + metal * m
    return f

# ================================================================ machine plates
def panels(size=.8, gap=.018, accent=None, seed=7, bolts=True, vents=.18, tone=.16, depth=.014, much=.10):
    """a machine skin: plates of different size split by thin gaps, some with bolts, some with vents, a few in another colour (much = how many). Large plates look expensive, many tiny ones look like noise: size about half the thing"""
    def f(k):
        ax = np.abs(k.N).argmax(1); u = np.where(ax == 0, k.R[:, 2], k.R[:, 0]) / size; v = np.where(ax == 1, k.R[:, 2], k.R[:, 1]) / size; s0 = k.seed * 17 + seed; cu, cv = np.floor(u).astype(int), np.floor(v).astype(int); x, y = u - cu, v - cv; w, h = np.ones(k.n), np.ones(k.n); idn = np.zeros(k.n, int)
        for lv in range(3):                                                                          # each cell is split again at a random place
            r = hash3(cu * 7 + idn, cv * 5 + ax, np.full(k.n, lv), s0); cutx = r < .42; cuty = (r >= .42) & (r < .84); c = .32 + .36 * hash3(cu + idn * 3, cv, np.full(k.n, lv + 9), s0)
            a = cutx & (x / w > c); x = np.where(a, x - c * w, x); w = np.where(cutx, np.where(a, w * (1 - c), w * c), w); b = cuty & (y / h > c); y = np.where(b, y - c * h, y); h = np.where(cuty, np.where(b, h * (1 - c), h * c), h); idn = idn * 3 + a + 2 * b
        d = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)) * size; q = hash3(cu * 3 + idn, cv + ax * 11, idn, s0 + 5); line = 1 - step(d, gap * .4, gap); k.color[:] *= (1 - tone / 2 + tone * hash3(idn, cu, cv, s0 + 6))[:, None]
        if accent is not None: k.color[:] = mix(k.color, rgb(accent), (q > 1 - much).astype(float))
        k.color[:] = mix(k.color, k.color * .22, line); lip = np.exp(-((d - gap * 1.5) / (gap * .7)) ** 2); k.color[:] = mix(k.color, shift(k.color, .6), lip * .35); k.bump[:] -= line * depth
        small = np.minimum(w, h) * size
        if vents: on = (q < vents) & (small > size * .22); long = w > h; t = np.where(long, x / w, y / h); o = np.where(long, y, x) * size; e = np.minimum(t, 1 - t) > .16; m = on & e & (o > small * .2) & (o < small * .8) & ((o / (gap * 3.2)) % 1 < .5); k.color[m] *= .16; k.bump[m] -= depth
        if bolts:
            r_ = np.minimum(gap * 1.15, .03); off = gap * 3.2; on = (q > vents) & (small > off * 3.2); bx, by = np.minimum(x, w - x) * size - off, np.minimum(y, h - y) * size - off; e = np.hypot(bx, by); m = on * (1 - step(e, r_ * .8, r_)); k.color[:] = mix(k.color, shift(k.color, .35), m * .8); k.bump[:] += m * depth * .8; hole = on * (1 - step(e, r_ * .25, r_ * .5)); k.color[:] = mix(k.color, k.color * .25, hole); ring = on * np.exp(-((e - r_ * 1.25) / (r_ * .3)) ** 2); k.color[:] *= (1 - .5 * ring)[:, None]
        k.edge[:] = np.minimum(k.edge, d + gap)
    return f
def hazard(width=.12, a="#f4c21c", b="#1b1b1e", axis="y", frm=0.0, to=.2):
    """warning stripes over a part of the length"""
    def f(k): i = "xyz".index(axis); t = (k.P[:, i] - k.lo[i]) / max(k.size[i], 1e-6); on = (t >= frm) & (t <= to); s = (k.P.sum(1) / width) % 2 < 1; k.color[on & s] = rgb(a); k.color[on & ~s] = rgb(b); k.metal[on] = 0; k.rough[on] = .55
    return f
def lights(color="#39e6ff", width=.03, axis="y", every=.6, start=.2):
    """thin glowing seams across an axis"""
    def f(k): i = "xyz".index(axis); x = (k.R[:, i] - k.R[:, i].min() - start) % every; m = 1 - step(np.abs(x - width), width * .5, width * .8); k.color[:] = mix(k.color, rgb(color), m); k.glow[:] = np.maximum(k.glow, m)
    return f

# ================================================================ rich materials
def damascus(a="#aeb8c4", b="#5b6673", size=.12, seed=5):
    """folded steel: flowing bands"""
    def f(k): w = k.noise(size * 3.0, 3, seed) * 2.6 + k.noise(size * 9, 2, seed + 1) * 2.0; t = .5 + .5 * np.sin((w + (k.R @ _a([.2, 1.0, .35])) / size) * 3.1); t = step(t, .25, .75); k.color[:] = mix(np.broadcast_to(rgb(b), k.color.shape), rgb(a), t); k.rough[:] += (1 - t) * .16; k.bump[:] -= (1 - t) * .003
    return Paint(a, .26, 1.0, roblox="Metal", layers=[f, shade(.34, .12), edges("#ffffff", .016, .6, .1, .2, 1.0)])
def hamon(at=.30, wave=.10, length=.36, color="#f4f7fb", back="#7f8a98", axis="y", along="z"):
    """the milky wave line above the edge of a katana. at: height of the line on the blade, 0 = edge, 1 = back"""
    def f(k): i, j = "xyz".index(axis), "xyz".index(along); t = (k.R[:, i] - k.R[:, i].min()) / max(np.ptp(k.R[:, i]), 1e-6); s = k.R[:, j] / length; line = at + wave * (np.sin(s * TAU) * .6 + np.sin(s * TAU * 2.3 + 1) * .3) + k.noise(length * .3, 2, 41) * .02; m = 1 - step(t, line - .03, line + .05); k.color[:] = mix(np.broadcast_to(rgb(back), k.color.shape), rgb(color), m); k.rough[:] = .16 + .16 * m; g = np.exp(-((t - line) / .035) ** 2); k.color[:] = mix(k.color, rgb("#ffffff"), g * .7)
    return f
def brushed(color="#aab2bd", axis="y", rough=.34): return Paint(color, rough, 1.0, roblox="Metal", layers=[lambda k: (k.color.__imul__((1 + .10 * k.noise(.05, 2, 8, [(26 if a == axis else 1) for a in "xyz"]))[:, None]), None)[1], shade(.38, .12), edges("#f4f7fb", .018, .6, .15, .2, 1.0)])
def car_paint(color="#c8102e"):
    """deep lacquer with tiny flakes and a clear coat"""
    return Paint(color, .12, .25, layers=[lambda k: k.color.__setitem__(slice(None), np.clip(k.color * (1 + .22 * np.clip(k.noise(.02, 1, 9), 0, 1))[:, None], 0, 1)), fade(shift(color, -.35), .5, 0.0, "y", .5), shade(.28, .16, .12), edges(shift(color, .6), .014, .5, .1)])
def enamel(color="#1f58c8", rim="#e8b53c", at=.05): return Paint(color, .14, .1, layers=[vary(.06, .3), fade(shift(color, .35), .3, 1, "y", .5), shade(.3, .2), lambda k: _rim(k, rgb(rim), at)])
def _rim(k, c, at): m = 1 - step(k.edge, at * .8, at); k.color[:] = mix(k.color, c, m); k.metal[:] = np.maximum(k.metal, m); k.rough[:] = k.rough * (1 - m) + .22 * m; k.bump[:] += m * .02
def obsidian(color="#17141f", glint="#7a5cff"): return Paint(color, .08, .1, layers=[lambda k: k.color.__setitem__(slice(None), np.clip(k.color * (.6 + 1.1 * P.hash_face(k))[:, None], 0, 1)), edges(glint, .016, .7, .15), P.where(lambda k: P.hash_face(k) > .8, fade(glint, 0, 1, "y", .25))])
def pearl(color="#f3e9ee"): return Paint(color, .16, .1, layers=[lambda k: k.color.__setitem__(slice(None), np.clip(k.color + .10 * np.sin(k.N @ _a([[3, 1, 5], [5, 3, 1], [1, 5, 3]]).T + k.noise(.6, 2, 3)[:, None]), 0, 1)), shade(.22, .16)])
def velvet(color="#7a1230"): return Paint(color, .98, roblox="Fabric", layers=[vary(.10, .4), lambda k: k.color.__setitem__(slice(None), mix(k.color, shift(k.color, .35, .05), .55 * step(k.noise(.7, 2, 12, (1, 3, 1)), -.2, .9))), shade(.5, .10), edges(None, .03, .3, .3)])
def silk(color="#c9a2e8"): return Paint(color, .38, .05, roblox="Fabric", layers=[lambda k: k.color.__setitem__(slice(None), mix(k.color, shift(k.color, .55), .5 * step(np.sin(k.R[:, 0] * 5 + k.noise(.8, 2, 13) * 3), .1, 1))), shade(.36, .18)])
def bark(color="#6b4c34", dark="#2c1d13", moss=None):
    """deep running grooves; moss on one side if you name its colour"""
    def f(k): w = k.noise(.20, 3, 14, (1, 5, 1)); a = np.arctan2(k.R[:, 2], k.R[:, 0]); t = np.abs(np.sin(a * 5 + w * 3.4 + k.noise(.9, 2, 15, (1, 3, 1)) * 2)); m = 1 - step(t, .05, .55); k.color[:] = mix(k.color, rgb(dark), m * .8); k.color[:] = mix(k.color, shift(k.color, .4, .1), step(t, .75, 1) * .4); k.bump[:] -= m * .05
    return Paint(color, .95, roblox="Wood", layers=[vary(.16, .5), f, shade(.42, .12), edges(shift(color, .35, .1), .05, .4, .5)] + ([where(lambda k: step(k.N[:, 2] * .6 + k.N[:, 1] * .7 + k.noise(.5, 3, 16) * .8, .35, .8), P.Paint_layer(moss, .98), vary(.3, .10, 17))] if moss else []))
def feathers(color="#d84a2a", tip=None, length=.34, width=.16, axis="y", rows_down=True):
    """rows of overlapping feathers (or shingles): every row covers the root of the next"""
    tip = shift(color, .4, .2) if tip is None else tip
    def f(k):
        i = "xyz".index(axis); a = np.abs(k.N).copy(); a[:, i] = 0; ax = a.argmax(1); u = np.where(ax == 0, k.R[:, 2 if i != 2 else 1], k.R[:, 0 if i != 0 else 2]) / width; v = k.R[:, i] / length * (1 if rows_down else -1); best = np.full(k.n, -1.0); D = np.zeros(k.n); T = np.zeros(k.n); I = np.zeros(k.n)
        for o in (1, 0):
            r = np.floor(v) + o; c = np.floor(u + .5 * (r % 2)); x = u + .5 * (r % 2) - c - .5; t = (r + .75 - v) / 1.75; w = .52 * np.sqrt(np.clip(1 - np.clip((t - .55) / .45, 0, 1) ** 2, 0, 1)); d = w - np.abs(x); on = (d > 0) & (t > 0) & (t < 1) & (best < o); best = np.where(on, o, best); D = np.where(on, d, D); T = np.where(on, t, T); I = np.where(on, hash3(r.astype(int), c.astype(int), ax, k.seed), I); X = np.where(on, x, 0) if o else np.where(on, x, X)
        k.color[:] = mix(k.color * (.8 + .35 * I)[:, None], rgb(tip), step(T, .55, 1.0) * .8); k.color[:] *= (1 - .55 * (1 - step(D, .0, .10)))[:, None]; q = 1 - step(np.abs(X), .02, .06); k.color[:] = mix(k.color, shift(k.color, .5), q * .5); k.bump[:] += T * .03 - (1 - step(D, 0, .1)) * .012; b = np.abs(np.sin((T * 9 + np.abs(X) * 7) * math.pi)); k.color[:] *= (1 - .10 * b)[:, None]
    return Paint(color, .85, layers=[f, shade(.42, .16)])

# ================================================================ small bodies
def rivets(points, r=.05, normal=(0, 1, 0), n=8):
    """round heads at each point, looking along normal (one for all, or one each)"""
    N = np.broadcast_to(_a(normal), (len(points), 3)); one = lathe([(0, r * .72), (r * .55, r * .62), (r * .92, r * .28), (r, 0), (r, -r * .5), (0, -r * .5)][::-1], n).shade(60); return join(*[one.point(d / np.linalg.norm(d)).move(*q) for q, d in zip(_a(points), N)])
def along(line, step_, closed=False):
    """points at even steps on a line, with their directions"""
    Q = _a(line); Q = np.vstack([Q, Q[:1]]) if closed else Q; L = np.linalg.norm(np.diff(Q, axis=0), axis=1); c = np.r_[0, np.cumsum(L)]; n = max(1, round(c[-1] / step_)); t = np.linspace(0, c[-1], n + 1)[: -1 if closed else None]; P3 = np.stack([np.interp(t, c, Q[:, i]) for i in range(Q.shape[1])], 1); d = np.stack([np.interp(t + 1e-3, c, Q[:, i]) - np.interp(t - 1e-3, c, Q[:, i]) for i in range(Q.shape[1])], 1); return P3, d / np.linalg.norm(d, axis=1, keepdims=True).clip(1e-9)
def chain(line, link=.22, thick=.04, sag=0.0):
    """links along a line of points; sag hangs a straight chain through"""
    Q = _a(line)
    if sag: t = np.linspace(0, 1, 14)[:, None]; Q = Q[0] * (1 - t) + Q[-1] * t - _a([0, 1, 0]) * sag * 4 * t * (1 - t)
    else: Q = smooth_curve(Q, 6) if len(Q) > 2 else Q
    c, d = along(Q, link * .66); a = np.linspace(0, TAU, 12, False); one = tube(np.stack([np.cos(a) * link * .30, np.sin(a) * link * .30 + np.sign(np.sin(a)) * link * .16, 0 * a], 1), thick, 5, closed=True); return join(*[one.turn(y=90 * (i % 2) + 12).point(e).move(*q) for i, (q, e) in enumerate(zip(c, d))]).shade(80)
def rope(points, r=.10, strands=3, turns=2.2, n=6):
    """a twisted cord. turns per stud"""
    Q = smooth_curve(_a(points), 10) if len(points) > 2 else _a(points); L = np.linalg.norm(np.diff(Q, axis=0), axis=1).sum(); c, d = along(Q, max(L / 90, r * .55)); up = _a([0, 1, 0]) if abs(d[:, 1]).mean() < .8 else _a([1, 0, 0]); u = np.cross(d, up); u /= np.linalg.norm(u, axis=1, keepdims=True).clip(1e-9); v = np.cross(d, u); s = np.linspace(0, L, len(c)); return join(*[tube(c + (u * np.cos(q := (s * turns * TAU + k * TAU / strands))[:, None] + v * np.sin(q)[:, None]) * r * .5, r * .56, n) for k in range(strands)]).shade(80)
def feather(L=1.0, w=.28, bend=.12, thick=.035, split=2, seed=0):
    """one quill feather lying in x (its length) and y, with notches"""
    g = np.random.default_rng(seed); t = np.linspace(0, 1, 12); e = np.sin(np.clip(t * 1.05, 0, 1) ** .62 * math.pi) ** .75 * w / 2 + .01; s = poly(np.vstack([np.stack([t * L, e * 1.15], 1), np.stack([t * L, -e * .85], 1)[::-1]]))
    for _ in range(split): x = g.uniform(.45, .85) * L; sg = g.choice([-1, 1]); s = s - poly((x, sg * w * .16), (x + L * .10, sg * w), (x + L * .02, sg * w))
    s = max((Shape(m3.CrossSection.non_zero([l])) for l in s.loops), key=lambda q: q.area); m = plate(s, thick, [(0, .45), (w * .16, 1.0)]); return m.warp(lambda V: np.stack([V[:, 0], V[:, 1] + bend * (V[:, 0] / L) ** 2 * L, V[:, 2] - .10 * L * (V[:, 0] / L) ** 2], 1))
def fan(n, L=(1.0, .5), spread=80, w=.28, root=.12, layers=1, seed=0, bend=.12):
    """feathers side by side like a hand of cards, opening towards +X; L: length of the first and the last one"""
    return join(*[feather(L[0] + (L[1] - L[0]) * i / max(n - 1, 1), w, bend, seed=seed + i).move(root).turn(z=-spread / 2 + spread * i / max(n - 1, 1)).move(0, 0, .02 * i + .06 * q) for q in range(layers) for i in range(n)])
def tufts(points, directions, length=.4, r=.12, curl=.25, seed=0, n=5):
    """spikes of fur or hair that grow out of a skin: mane, cheeks, tail tip"""
    g = np.random.default_rng(seed); out = []
    for q, d in zip(_a(points), _a(directions)): d = d / np.linalg.norm(d); k = g.uniform(.75, 1.2); L = length * k; e = _a([0, -1, 0]) * curl * L + g.normal(size=3) * .06 * L; out.append(tube([q - d * r, q + d * L * .45 + e * .3, q + d * L + e], [r * k, r * .72 * k, .012], n, smooth=3))
    return join(*out).shade(70)
def on_skin(mesh, n, seed=0, where_=None):
    """n points spread over a Mesh, with their outward directions. where_: test(points, normals) -> bool"""
    g = np.random.default_rng(seed); fn, a = mesh.face_normals(); c = mesh.V[mesh.F].mean(1); w = a * (1 if where_ is None else where_(c, fn)); k = g.choice(len(w), min(n * 14, (w > 0).sum() * 4), p=w / w.sum()); b = g.dirichlet([1, 1, 1], len(k)); Q = np.einsum("ij,ijk->ik", b, mesh.V[mesh.F[k]]); keep = [0]
    D = np.linalg.norm(Q - Q[0], axis=1)
    for _ in range(min(n, len(Q)) - 1): i = int(D.argmax()); keep.append(i); D = np.minimum(D, np.linalg.norm(Q - Q[i], axis=1))
    return Q[keep], fn[k[keep]]
def chips(mesh, n=5, size=.08, seed=3, keep=None):
    """bites out of the outer edges: an old blade, a stone step. The mesh must be closed. keep: test(points) -> True where nothing may break"""
    g = np.random.default_rng(seed); m = mesh.weld(); fn, _ = m.face_normals(); E = np.sort(np.vstack([m.F[:, [0, 1]], m.F[:, [1, 2]], m.F[:, [2, 0]]]), 1); f = np.tile(np.arange(len(m.F)), 3); o = np.lexsort(E.T); E, f = E[o], f[o]; s = np.flatnonzero((E[1:] == E[:-1]).all(1)); sharp = (fn[f[s]] * fn[f[s + 1]]).sum(1) < .75; e = E[s[sharp]]; L = np.linalg.norm(m.V[e[:, 0]] - m.V[e[:, 1]], axis=1)
    if not len(e): return mesh
    cuts = []
    for i in g.choice(len(e), n * 3, p=L / L.sum()):
        t = g.uniform(.1, .9); c = m.V[e[i, 0]] * (1 - t) + m.V[e[i, 1]] * t
        if keep is not None and keep(c[None])[0]: continue
        k = size * g.uniform(.5, 1.4); cuts.append(ball(k, 6).facet(k * .25, int(g.integers(1e6))).scale(1.0, g.uniform(.5, .9), g.uniform(.6, 1.2)).turn(*g.uniform(0, 360, 3)).move(*(c + g.normal(size=3) * k * .25)))
        if len(cuts) == n: break
    try: return m._from(m.solid() - m3.Manifold.batch_boolean([c.solid() for c in cuts], m3.OpType.Add)) if cuts else mesh
    except ValueError: return mesh
def drape(w=2.0, h=3.0, folds=5, depth=.16, thick=.05, hem=None, flare=.15, seed=1, nx=34, ny=12, tatter=0.0):
    """hanging cloth: flat at the top, deeper folds below. Its top edge is at y=0 and x runs across. tatter: torn lower edge"""
    g = np.random.default_rng(seed); u = np.linspace(-.5, .5, nx); v = np.linspace(0, 1, ny); U, Vv = np.meshgrid(u, v); ph = g.uniform(0, 6, 3); f = np.sin(U * folds * TAU + ph[0]) + .45 * np.sin(U * folds * 1.7 * TAU + ph[1] + Vv * 1.2); low = np.zeros(nx) if not tatter else noise(np.stack([u * w, 0 * u, 0 * u], 1), w / 9, seed, 2) * tatter; z = f * depth * Vv ** .7 * .5 + Vv ** 2 * depth * .8; X = U * w * (1 + flare * Vv); Y = -Vv * (h + low[None] + (hem(u) if hem else 0)); import epic; return epic._sheet(np.stack([X, Y, z], 2), thick).shade(70)
def buckle(w=.4, h=.34, t=.06): return plate(rect(w, h, .06) - rect(w - .14, h - .14, .03), t, [(0, .6), (.03, 1.0)]) + box(w * .5, .045, t * 1.1, .01).move(w * .12, 0, -.01)
def spikes_along(line, size=.4, gap=.4, up=(0, 1, 0), lean=20, grow=True, n=4):
    """a crest of spikes over a line: backs, tails, helmets. grow: largest in the middle"""
    c, d = along(line, gap); out = []
    for i, (q, e) in enumerate(zip(c, d)): k = size * (.45 + .55 * math.sin((i + .7) / (len(c) + .4) * math.pi) if grow else 1); u = _a(up) - e * (_a(up) @ e); u /= np.linalg.norm(u); u = u * math.cos(math.radians(lean)) + e * math.sin(math.radians(lean)); out.append(cone(k * .34, k, n).scale(1, 1, 1).move(0, k * .42, 0).scale(.55, 1, 1.25).point(u, e).move(*q))
    return join(*out)
def leafy(center, size, n=90, leaf=.6, seed=0, core=True, droop=.35, wide=.62):
    """a head of leaves: a core with single leaves lying over it like shingles and standing out at the border. Every leaf has only 4 triangles. Give the Mesh the paint foliage(). size: radii; join several for a tree"""
    g = np.random.default_rng(seed); c, R = _a(center), np.broadcast_to(_a(size), (3,)); i = np.arange(n) + .5; ph = np.arccos(1 - 2 * i / n * .94); th = math.pi * (1 + 5 ** .5) * i + g.uniform(0, 6); D = np.stack([np.cos(th) * np.sin(ph), np.cos(ph), np.sin(th) * np.sin(ph)], 1); n_ = D / R; n_ /= np.linalg.norm(n_, axis=1, keepdims=True); fl = _a([0, -1, 0]) + np.stack([D[:, 0], 0 * D[:, 0], D[:, 2]], 1) * .9 + g.normal(size=(n, 3)) * .55; t = fl - n_ * (fl * n_).sum(1, keepdims=True) * (1 - droop); t += n_ * .22; t /= np.linalg.norm(t, axis=1, keepdims=True); s = np.cross(t, n_); s /= np.linalg.norm(s, axis=1, keepdims=True).clip(1e-6); up = np.cross(s, t); L = (leaf * g.uniform(.75, 1.25, n))[:, None]; at = c + D * R * g.uniform(.84, 1.0, (n, 1)) - t * L * .35
    V = np.stack([at, at + t * L * .42 + s * L * wide / 2, at + t * L, at + t * L * .42 - s * L * wide / 2], 1); V[:, [0, 2]] += (up * L * .10)[:, None]; b = np.arange(n)[:, None, None] * 4; F = (np.array([[0, 1, 2], [0, 2, 3], [0, 3, 1], [1, 3, 2]])[None] + b).reshape(-1, 3); m = Mesh(V.reshape(-1, 3), F); T = V[0][[0, 1, 2]]; m = m if (np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]) * up).sum() > 0 else m.flip()
    if core: m = ball(1, 10).bumps(.12, .8, seed).scale(*(R * .92)).move(*c) + m
    m.angle = 180; return m
def foliage(color="#5fae3a", light=None, dark=None, size=.6, flowers=None):
    """leaves in light from above: warm and pale on top, cool and dark below. flowers: colour of blossoms strewn over it"""
    light, dark = light or shift(color, .42, .35), dark or shift(color, -.50, -.5); return Paint(color, .92, roblox="LeafyGrass", layers=[fade(dark, .62, .0, "y", .9), fade(light, .40, 1.0, "y", .85), vary(.16, size * .8, 32, 2), P.where(lambda k: step(k.noise(size * .5, 2, 34), -.2, .3), lambda k: k.color.__setitem__(slice(None), mix(k.color, k.color * .72, .8))), lambda k: k.color.__setitem__(slice(None), mix(k.color, rgb(light), .45 * step(k.N[:, 1], .35, 1))), shade(.45, .10, .16)] + ([lambda k: k.color.__setitem__(slice(None), mix(k.color, rgb(flowers), .85 * step(k.noise(size * .20, 1, 35), .50, .60)))] if flowers else []))
