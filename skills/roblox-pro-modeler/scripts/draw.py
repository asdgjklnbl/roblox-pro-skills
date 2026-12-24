"""2D: particle pictures, flipbooks, decals, icons, emblems, posters. A Canvas is a float picture RGBA in studs-free units: x and y go from -1 to 1, y up.

c = Canvas(256); c.fill(shape, "#ff8800"); c.glow(shape, "#ffd080", .2); c.outline(shape, "#201018", .03); c.save("x.png")
Ready particle pictures: TEX["glow"]() ... see TEXTURES. Flipbooks are grids of frames, read left to right, top to bottom."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from shapes import _a, noise, cells, Shape, poly, star, ngon, disc, curve, heart
from paint import rgb, step


class Canvas:
    def __init__(s, size=256, bg=None):
        s.w, s.h = (size, size) if np.ndim(size) == 0 else size; s.A = np.zeros((s.h, s.w, 4)); k = 2 / min(s.w, s.h); s.k = k; x, y = (np.arange(s.w) + .5 - s.w / 2) * k, (s.h / 2 - np.arange(s.h) - .5) * k; s.X, s.Y = np.meshgrid(x, y)
        if bg is not None: s.A[..., :3] = rgb(bg); s.A[..., 3] = 1
    def mask(s, shape):
        """how much of each point the shape covers. shape: a Shape, a function(x, y) -> distance (+ inside), or an array"""
        if isinstance(shape, np.ndarray): return shape
        if callable(shape): return np.clip(shape(s.X, s.Y) / s.k + .5, 0, 1)
        n = 4; im = Image.new("L", (s.w * n, s.h * n)); d = ImageDraw.Draw(im); L = shape.loops
        for p in sorted(L, key=lambda p: -abs(_area(p))): d.polygon([((x / s.k + s.w / 2) * n, (s.h / 2 - y / s.k) * n) for x, y in p], fill=255 if _area(p) > 0 else 0)
        return np.asarray(im.resize((s.w, s.h), Image.BOX), float) / 255
    def over(s, color, m, add=False):
        c = np.broadcast_to(rgb(color) if not isinstance(color, np.ndarray) or color.ndim == 1 else color, (s.h, s.w, 3)); m = np.clip(m, 0, 1)[..., None]
        if add: s.A[..., :3] = np.clip(s.A[..., :3] + c * m, 0, 1); s.A[..., 3:] = np.maximum(s.A[..., 3:], m); return s
        a = m + s.A[..., 3:] * (1 - m); s.A[..., :3] = (c * m + s.A[..., :3] * s.A[..., 3:] * (1 - m)) / a.clip(1e-6); s.A[..., 3:] = a; return s
    def fill(s, shape, color, opacity=1.0): return s.over(color, s.mask(shape) * opacity)
    def gradient(s, shape, bottom, top, angle=90): m = s.mask(shape); a = math.radians(angle); t = s.X * math.cos(a) + s.Y * math.sin(a); q = m > .01; lo, hi = (t[q].min(), t[q].max()) if q.any() else (-1, 1); t = ((t - lo) / (hi - lo + 1e-9)).clip(0, 1)[..., None]; return s.over(rgb(bottom) * (1 - t) + rgb(top) * t, m)
    def blur(s, m, r): return np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r / s.k)), float) / 255
    def glow(s, shape, color, r=.15, power=1.4): m = s.blur(s.mask(shape), r); return s.over(color, np.clip(m * power, 0, 1), add=True)
    def shadow(s, shape, r=.08, at=(.04, -.05), how=.6): m = s.blur(s.mask(shape), r); m = np.roll(m, (int(-at[1] / s.k), int(at[0] / s.k)), (0, 1)); old = s.A.copy(); s.A[:] = 0; s.over("#000000", m * how); a = old[..., 3:]; s.A[..., :3] = old[..., :3] * a + s.A[..., :3] * (1 - a); s.A[..., 3:] = a + s.A[..., 3:] * (1 - a); return s
    def outline(s, shape, color, width=.04): return s.over(color, np.clip(s.mask(shape.grow(width / 2)) - s.mask(shape.grow(-width / 2)), 0, 1))
    def shine(s, shape, how=.45): m = s.mask(shape); t = np.clip((s.Y * .9 - s.X * .35 + .15) * 3, 0, 1) * np.clip((s.blur(m, .06) - .72) * 5, 0, 1); return s.over("#ffffff", m * t * how)
    def text(s, words, at=(0, 0), size=.4, color="#ffffff", edge=None):
        from render import font
        im = Image.new("L", (s.w * 2, s.h * 2)); d = ImageDraw.Draw(im); f = font(int(size / s.k * 2), True); p = ((at[0] / s.k + s.w / 2) * 2, (s.h / 2 - at[1] / s.k) * 2)
        if edge is not None: e = Image.new("L", im.size); ImageDraw.Draw(e).text(p, words, fill=255, font=f, anchor="mm", stroke_width=max(2, int(size / s.k * .12))); s.over(edge, np.asarray(e.resize((s.w, s.h), Image.BOX), float) / 255)
        d.text(p, words, fill=255, font=f, anchor="mm"); return s.over(color, np.asarray(im.resize((s.w, s.h), Image.BOX), float) / 255)
    def paste(s, im, at=(0, 0), size=1.0): im = im.convert("RGBA"); h = int(size / s.k); im = im.resize((max(1, int(h * im.width / im.height)), h), Image.LANCZOS); B = s.image; B.alpha_composite(im, (int(at[0] / s.k + s.w / 2 - im.width / 2), int(s.h / 2 - at[1] / s.k - h / 2))); s.A = _a(np.asarray(B)) / 255; return s
    @property
    def image(s): return Image.fromarray((s.A.clip(0, 1) * 255 + .5).astype(np.uint8), "RGBA")
    def save(s, path): s.image.save(path, optimize=True); return path


def _area(p): p = _a(p); q = np.roll(p, -1, 0); return (p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum() / 2


# ---------------------------------------------------------------- particle pictures: white on clear, so that the emitter gives the colour
def _grid(n): c = (np.arange(n) + .5) / n * 2 - 1; X, Y = np.meshgrid(c, -c); return X, Y, np.hypot(X, Y), np.arctan2(Y, X)
def _tex(a, light=None): L = np.ones_like(a) if light is None else np.broadcast_to(np.clip(light, 0, 1), a.shape); return np.dstack([L, L, L, np.clip(a, 0, 1)])
def _n(X, Y, z, size, seed=0, oct_=3): return noise(np.stack([X.ravel(), Y.ravel(), np.broadcast_to(z, X.shape).ravel()], 1), size, seed, oct_).reshape(X.shape)
def glow(n=128): X, Y, r, _ = _grid(n); return _tex(np.clip(1 - r, 0, 1) ** 2.2)
def core(n=128): X, Y, r, _ = _grid(n); return _tex(np.clip(np.exp(-(r / .28) ** 2) + np.clip(1 - r, 0, 1) ** 3 * .6, 0, 1))
def spark(n=128): X, Y, r, _ = _grid(n); return _tex(np.exp(-(X / (.13 * np.clip(1 - np.abs(Y), .001, 1))) ** 2) * np.clip(1 - np.abs(Y), 0, 1) ** .6)
def star4(n=128): X, Y, r, _ = _grid(n); return _tex(np.clip(.035 / (np.abs(X) * np.abs(Y) * 14 + .035) * np.clip(1 - r, 0, 1) ** 1.1 + np.exp(-(r / .14) ** 2), 0, 1))
def ring(n=256, w=.09): X, Y, r, _ = _grid(n); return _tex(np.exp(-((r - .82) / w) ** 2) + np.clip((r - .2) / .62, 0, 1) ** 3 * (r < .82) * .35)
def shock(n=256): X, Y, r, t = _grid(n); w = .80 + .05 * _n(np.cos(t), np.sin(t), 0, .35, 5); return _tex((np.exp(-((r - w) / .05) ** 2) + np.clip(1 - np.abs(r - w + .16) / .2, 0, 1) * .45 * (.5 + .5 * _n(np.cos(t) * 2, np.sin(t) * 2, r * 2, .3, 6))) * (r < .98))
def slash(n=256):
    """a crescent with two sharp points, bright on its outer edge"""
    X, Y, r, t = _grid(n); o = np.hypot(X, Y + .42); a = np.abs(np.arctan2(X, Y + .42)) / 1.42; e = np.clip(1 - a ** 2, 0, 1); R = 1.0 - .28 * a ** 2 * 0; w = .50 * e ** .8 + 1e-4; q = (R * .96 - o * 1.0 + .02) / w; m = np.clip((R * .98 - o) * n / 5, 0, 1) * np.clip(1 - q, 0, 1) ** 1.5 * (a < 1); s = .72 + .40 * _n(np.arctan2(X, Y + .42) * 1.1, o * 8, 0, .5, 3); return _tex(np.clip(m * s * 1.7, 0, 1) * np.clip(e * 4, 0, 1))
def shard(n=128): X, Y, r, _ = _grid(n); d = np.minimum.reduce([.9 - (Y + X * 2.6), .9 - (Y - X * 2.2), Y + .75 + X * .6, Y + .72 - X * .9]); return _tex(np.clip(d * n / 4, 0, 1), .62 + .38 * (X > .02) + .1 * Y)
def leaf(n=128): X, Y, r, _ = _grid(n); w = .42 * np.sin(np.clip((Y + .95) / 1.9, 0, 1) * math.pi) ** .8 * (1.1 - Y * .35); return _tex(np.clip((w - np.abs(X)) * n / 3, 0, 1), .72 + .28 * (X > 0) - .3 * (np.abs(X) < .03))
def flake(n=128): X, Y, r, t = _grid(n); q = np.abs((t + math.pi / 6) % (math.pi / 3) - math.pi / 6); a, b = r * np.cos(q), r * np.sin(q); m = np.maximum(.045 - b, np.maximum.reduce([.035 - np.abs(b - (a - k) * .9) - np.clip(b - .22, 0, 1) for k in (.35, .58)])); return _tex(np.clip(m * n / 3, 0, 1) * (r < .92))
def bubble(n=128): X, Y, r, _ = _grid(n); return _tex(np.clip(np.exp(-((r - .86) / .05) ** 2) + (r < .86) * r ** 4 * .35 + np.exp(-(((X + .35) / .16) ** 2 + ((Y - .42) / .10) ** 2)), 0, 1))
def heart_(n=128): X, Y, r, _ = _grid(n); c = Canvas(n); m = c.mask(heart(1.7)); return _tex(m, .8 + .25 * Y)
def rune(n=512, points=6, seed=0):
    """a magic circle"""
    c = Canvas(n); L = lambda a, b, w=.014: c.over("#ffffff", np.clip((w - np.abs(np.hypot(c.X - a, c.Y - a * 0) - b)) / c.k + .5, 0, 1)); [L(0, r, w) for r, w in ((.96, .016), (.86, .010), (.60, .012), (.22, .010))]; g = np.random.default_rng(seed)
    for k in (0, 1): s = ngon(points // 2 if points % 2 == 0 else points, .86, 90 + 180 * k * (points % 2 == 0)); c.outline(s, "#ffffff", .020)
    for i in range(points * 4): a = i / (points * 4) * 2 * math.pi; q = Shape(poly((-.022, -.03), (.022, -.03), (.022, .03), (-.022, .03)).cs) if i % 2 else star(3 + int(g.integers(4)), .038, .4); c.fill(q.turn(math.degrees(a)).move(math.cos(a) * .91, math.sin(a) * .91), "#ffffff")
    for i in range(points): a = i / points * 2 * math.pi + math.pi / 2; c.over("#ffffff", np.clip((.012 - np.abs(np.hypot(c.X - math.cos(a) * .60, c.Y - math.sin(a) * .60) - .10)) / c.k + .5, 0, 1))
    m = c.A[..., 3]; return _tex(np.clip(m + c.blur(m, .025) * .7, 0, 1))
def crack_decal(n=256, arms=9, seed=1):
    g = np.random.default_rng(seed); c = Canvas(n)
    for i in range(arms):
        a = i / arms * 2 * math.pi + g.normal() * .2; p = np.zeros(2); P = [p]
        for k in range(7): a += g.normal() * .38; p = p + _a([math.cos(a), math.sin(a)]) * g.uniform(.08, .17); P.append(p)
        P = _a(P); w = np.linspace(.055, .006, len(P)); n_ = np.gradient(P, axis=0); n_ = np.stack([-n_[:, 1], n_[:, 0]], 1) / np.linalg.norm(n_, axis=1)[:, None].clip(1e-6); c.fill(poly(np.vstack([P + n_ * w[:, None], (P - n_ * w[:, None])[::-1]])), "#ffffff")
    c.fill(disc(.10, 9), "#ffffff"); return c.A


def book(frame, side=4, n=128):
    """a flipbook: frame(t 0..1, X, Y, r, angle) -> (alpha, light) for side x side pictures"""
    X, Y, r, a = _grid(n); O = np.zeros((side * n, side * n, 4))
    for i in range(side * side): al, li = frame(i / (side * side - 1), X, Y, r, a); e = np.clip((1 - np.maximum(np.abs(X), np.abs(Y))) * 12, 0, 1); O[i // side * n:(i // side + 1) * n, i % side * n:(i % side + 1) * n] = _tex(al * e, li)
    return O
def smoke(side=4, n=128, seed=3):
    def f(t, X, Y, r, a): R = .42 + .42 * t ** .6; w = _n(X, Y - t * .6, t * .9, .55, seed, 4); d = R + w * .20 - r; al = np.clip(d * 3.2, 0, 1) * (1 - np.clip((t - .45) / .55 + w * .35 * t, 0, 1)); li = .62 + .30 * _n(X + .08, Y + .10 - t * .6, t * .9, .4, seed, 3) + .22 * Y; return al, li
    return book(f, side, n)
def flame(side=4, n=128, seed=5):
    def f(t, X, Y, r, a): y = Y + .72; w = .40 * np.clip(1 - y * .55, 0, 1) ** .7 * (1 - .75 * t ** 1.6); q = X + .22 * _n(X * .6, Y - t * 2.4, t, .6, seed, 2) * np.clip(y, 0, 1.4); d = w - np.abs(q) - np.clip(-y, 0, 1) * 1.5 - np.clip(y - 1.45 + .7 * t, 0, 2) * .5 + .12 * _n(X, Y - t * 3, t * 2, .3, seed + 1, 2); return np.clip(d * 5, 0, 1), .55 + .45 * np.clip(d * 3.2, 0, 1)
    return book(f, side, n)
def blast(side=4, n=128, seed=7):
    def f(t, X, Y, r, a): R = .15 + .72 * (1 - (1 - t) ** 3); w = _n(X, Y, t * .8, .42, seed, 4); al = np.clip((R + w * .26 - r) * 5, 0, 1) * (1 - np.clip((t * 1.35 - .35) + w * .8 * t - .15 * (1 - r), 0, 1) ** .8); return al, np.clip(1.15 - t * .9 + w * .35 - r * .25, .12, 1)
    return book(f, side, n)
def bolt(side=2, n=256, seed=9):
    """lightning, another shape in every frame"""
    O = np.zeros((side * n, side * n, 4)); g = np.random.default_rng(seed)
    for i in range(side * side):
        X, Y, r, _ = _grid(n); d = np.full(X.shape, 9.0)
        def line(p, q, w, dep):
            nonlocal d
            P = [p, q]
            for k in range(5): P = [z for a, b in zip(P[:-1], P[1:]) for z in (a, (a + b) / 2 + _a([-(b - a)[1], (b - a)[0]]) * g.normal() * .20)] + [P[-1]]
            for a, b in zip(P[:-1], P[1:]): u = b - a; t = np.clip(((X - a[0]) * u[0] + (Y - a[1]) * u[1]) / (u @ u + 1e-9), 0, 1); d = np.minimum(d, np.hypot(X - a[0] - t * u[0], Y - a[1] - t * u[1]) / w)
            if dep:
                for k in g.choice(len(P) - 6, 2) + 3: e = P[k] + (q - p) * g.uniform(.18, .32) + _a([g.normal() * .28, 0]); line(P[k], e, w * .5, dep - 1)
        line(_a([g.normal() * .1, .97]), _a([g.normal() * .15, -.97]), 1, 1); O[i // side * n:(i // side + 1) * n, i % side * n:(i % side + 1) * n] = _tex(np.exp(-(d / .016) ** 2) + np.exp(-d / .055) * .45)
    return O


TEXTURES = dict(glow=(glow, 1), core=(core, 1), spark=(spark, 1), star=(star4, 1), ring=(ring, 1), shock=(shock, 1), slash=(slash, 1), shard=(shard, 1), leaf=(leaf, 1), flake=(flake, 1), bubble=(bubble, 1), heart=(heart_, 1), rune=(rune, 1), crack=(crack_decal, 1), smoke=(smoke, 4), flame=(flame, 4), blast=(blast, 4), bolt=(bolt, 2))
_made = {}
def texture(name):
    """-> (float picture, frames per side)"""
    if name not in _made: f, k = TEXTURES[name]; _made[name] = (f(), k)
    return _made[name]


def icon(items, size=256, back=("#2b3a55", "#5b7bb0"), yaw=48, pitch=18, border="#f2d68a", round_=.18, turn=0):
    """an inventory icon of a model"""
    import render
    c = Canvas(size); s = Shape(__import__("shapes").rect(1.9, 1.9, round_).cs)
    if back: c.gradient(s, *back); c.over("#ffffff", np.clip(1 - np.hypot(c.X, c.Y - .1), 0, 1) ** 2 * .28 * c.mask(s))
    im, m = render.picture(items, yaw, pitch, (size, size), ground=False, returns=True, zoom=1.0); A = _a(np.asarray(im)) / 255; a = _a(np.asarray(m)) / 255
    if turn: A = _a(np.asarray(im.rotate(turn, Image.BICUBIC))) / 255; a = _a(np.asarray(m.rotate(turn, Image.BICUBIC))) / 255
    e = np.clip(c.blur(a, .018) * 5, 0, 1); c.over("#10131b", np.clip(np.roll(c.blur(a, .05), (int(size * .03), int(size * .02)), (0, 1)), 0, 1) * .55 * (c.mask(s) if back else 1)); c.over("#141722", e); c.over(A, a)
    if back and border: c.outline(s, border, .06)
    return c
