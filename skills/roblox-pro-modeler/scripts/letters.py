"""Lettering: words as pictures, the way logos and game titles are drawn. English and Arabic.
word("BLADE RUSH", "fire", size=160)                 -> PIL picture.  STYLES lists what is ready (forge.py words "LEVEL UP" shows them all, numbered)
word("مغامرة", "gold", bend="arch")                  Arabic letters join as they must
word("STAR WARS", "candy", bend="arch", first=1.25, swap={"A": "star"}, under="swoosh", behind="splash")     bend: arch bowl wave rise bulge fan squeeze flag slant
title(["BLADE", "RUSH"], "comic")                    several lines, locked together like a logo
OWN STYLE: a list of layers from outside to inside:  STYLES["mine"] = Style("LuckiestGuy", [drop(), depth(.10, "#2a1440"), rim(.07, "#fff"), rim(.03, "#2a1440"), body(["#ffe14a", "#ff7a1f"]), bevel(.06), gloss()])
sheet("fire") -> a whole picture alphabet for the running game: UiKit.word(gui, "x128", font) writes ANY English word or number with it, letter by letter, moving
All sizes in a style are parts of the letter height. Rules: thick letters, at most three colours, one outline that parts the word from any background, light from above; read it at 200 pixels wide before you call it done."""
import functools, hashlib, inspect, math, os, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import deps, uipaint as U
from icons import blur
from paint import rgb, shift
from poster import Art, metal, puff
F = np.float32
st = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a + 1e-9), 0, 1))
lerp = lambda a, b, t: a * (1 - t) + b * t

def edt(M):
    """distance of every point to the nearest True, in pixels (jump flooding)"""
    h, w = M.shape; Y, X = np.mgrid[0:h, 0:w].astype(F); sx, sy = np.where(M, X, 1e6).astype(F), np.where(M, Y, 1e6).astype(F); D = np.hypot(sx - X, sy - Y); j = 1 << max(0, int(math.ceil(math.log2(max(w, h)))) - 2)
    while j >= 1:
        for dy in (-j, 0, j):
            for dx in (-j, 0, j):
                if dx or dy: a, b = np.roll(sx, (dy, dx), (0, 1)), np.roll(sy, (dy, dx), (0, 1)); d = np.hypot(a - X, b - Y); n = d < D; sx, sy, D = np.where(n, a, sx), np.where(n, b, sy), np.where(n, d, D)
        j //= 2
    return D
def field(m):
    """signed distance of a soft mask, + inside, computed at half size"""
    h, w = m.shape; s = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((w // 2, h // 2), Image.BOX), F) / 255; d = np.where(s > .5, edt(s <= .5) - .5, -(edt(s > .5) - .5)) * 2; d = np.asarray(Image.fromarray(d.astype(F)).resize((w, h), Image.BICUBIC), F); return np.where(np.abs(d) < 3, d * .4 + (m - .5) * 3 * .6 + d * 0, d)

class Word:
    """the canvas a style works on: d distance to the border (+ inside, in letter heights), v 0 at the top of the letters 1 at the foot, u along the word, i number of the letter, A the picture (poster.Art)"""
    def __init__(s, A, d, v, u, i, n, size, seed, ar=False): s.ar = ar; s.A, s.d, s.v, s.u, s.i, s.n, s.size, s.seed = A, d, v, u, i, n, size, seed; s.X, s.Y = A.X / size, A.Y / size; s.keep = {}
    def m(s, grow=0.0, soft=.6): return np.clip((s.d + grow) * s.size / soft + .5, 0, 1).astype(F)
    def nz(s, size, seed=0, stretch=(1, 1), octaves=3):
        """painterly noise about -1..1; size in letter heights"""
        from shapes import noise
        q = 1 if size * s.size < 26 else 3; x, y = s.X[::q, ::q] / stretch[0], s.Y[::q, ::q] / stretch[1]; a = np.clip(noise(np.stack([x.ravel(), y.ravel(), np.full(x.size, (seed + s.seed) * 7.31)], 1), size, seed + s.seed, octaves).reshape(x.shape) * 1.55, -1, 1).astype(F); return a if q == 1 else np.asarray(Image.fromarray(a).resize((s.X.shape[1], s.X.shape[0]), Image.BICUBIC), F)
    def slope(s, r):
        """direction the surface looks to, for a border rounded over r"""
        k = "slope%.3f" % r
        if k not in s.keep: q = s.size * r; m = s.m(); t = np.clip((blur(m, max(1.0, q * .55)) - .46) / .54, 0, 1) * m; h = np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1)); h = blur(h.astype(F), max(.8, q * .08)); gy, gx = np.gradient(h); q *= 1.15; n = np.stack([-gx * q, -gy * q, np.ones_like(h)], -1); s.keep[k] = n / np.linalg.norm(n, axis=-1, keepdims=True)
        return s.keep[k]

# ================================================================ layers of a style: each returns a function(word)
def drop(how=.45, dy=.07, soft=.06, dx=.015, color="#000000", grow=.10): return lambda w: w.A.put(blur(np.roll(w.m(grow), (int(dy * w.size), int(dx * w.size)), (0, 1)), soft * w.size), color, how)
def aura(color, r=.22, how=.9, grow=.02): return lambda w: w.A.put(np.clip(np.exp(-np.clip(-w.d - grow, 0, None) / r * 2.2) * (w.d < .02), 0, 1), color, how)
def depth(h=.12, color="#1a0c2c", grow=.10, dx=0.0, light=.16):
    """the thickness of the word below it"""
    def f(w):
        m = w.m(grow); a = m.copy(); n = max(1, int(h * w.size))
        for j in range(1, n + 1, max(1, n // 24)): a = np.maximum(a, np.roll(m, (j, int(dx * j)), (0, 1)))
        a = np.maximum(a, np.roll(m, (n, int(dx * n)), (0, 1))); w.A.put(a, [shift(color, light), color, shift(color, -.35)]); w.keep["solid"] = np.maximum(w.keep.get("solid", 0), a)
    return f
def rim(g, color, ang=90, own=False):
    def f(w): m = w.m(g); w.keep["solid"] = np.maximum(w.keep.get("solid", 0), m); w.A.put(m, metal(m, w.size * .03) if color == "metal" else color, 1, ang)
    return f
def body(c, ang=None, per=None, mid=None):
    """the colour of the letters: one colour, or a list from top to foot. per: a list of such lists, one for each letter. mid: a hard line at this height (0..1)"""
    def f(w):
        m = w.m(); L = per or [c]
        for j, q in enumerate(L):
            q = [q] if isinstance(q, str) else list(q); t = np.clip(w.v if ang is None else w.u, 0, 1)
            if mid is not None: t = np.where(t < mid, t / mid * .5, .5 + .5 * (t - mid) / (1 - mid)); t = np.where(t > 1, 1, t)
            if per and w.ar:                                                                     # one joined Arabic word: the colours flow from letter to letter
                if j: break
                x = np.clip(w.u, 0, 1) * (len(L) - 1); a = np.clip(x.astype(int), 0, len(L) - 2); T_ = np.stack([U.ramp(z, t) for z in L]); k = st(x - a, .25, .75)[..., None]; w.A.put(m, (np.take_along_axis(T_, a[None, ..., None], 0)[0] * (1 - k) + np.take_along_axis(T_, a[None, ..., None] + 1, 0)[0] * k).astype(F)); break
            C = U.ramp(q, t) if len(q) > 1 else np.broadcast_to(rgb(q[0]).astype(F), (*m.shape, 3)); w.A.put(m * (w.i % len(L) == j) if per else m, C)
    return f
def bevel(r=.07, how=.75, light=(-.42, -.66), warm="#ffffff", cool="#1a0830", hard=False):
    """a rounded (or chiselled, hard=True) border: light from above left, shade below right"""
    def f(w):
        if hard: g = blur(np.clip(blur(w.d, max(1.0, w.size * .016)), 0, r).astype(F), .8); gy, gx = np.gradient(g); q = np.hypot(gx, gy) + 1e-6; l = -(gx * light[0] + gy * light[1]) / q * (w.d < r * .96)
        else: n = w.slope(r); l = n[..., 0] * light[0] + n[..., 1] * light[1]
        m = w.m(); w.A.put(m * np.clip(l * 1.5, 0, 1) * how, warm); w.A.put(m * np.clip(-l * 1.4, 0, 1) * how * .85, cool)
    return f
def gloss(top=.46, how=.55, inset=.035, wave=.03): return lambda w: w.A.put(np.clip(w.m(-inset, 1.4) * np.clip((top + wave * np.sin(w.X * 5) - w.v) * w.size * .5, 0, 1), 0, 1) * lerp(1.0, .35, np.clip(w.v / top, 0, 1)), "#ffffff", how)
def shine(how=.95, at=.050, width=.020, side=(-.6, -.8)):
    """the drawn highlight: a white line that follows the upper left border and breaks off"""
    def f(w): gy, gx = np.gradient(blur(w.d, w.size * .02)); q = np.hypot(gx, gy) + 1e-6; k = st((gx * -side[0] + gy * -side[1]) / q, .55, .8); w.A.put(np.clip(1 - np.abs(w.d - at) / width * 1.0, 0, 1) ** .6 * k * w.m(-.01), "#ffffff", how)
    return f
def inner(at=.05, width=.012, color="#ffffff", how=.9): return lambda w: w.A.put(np.clip((width - np.abs(w.d - at)) * w.size + .5, 0, 1), color, how)
def gild(stops, r=.09, base=.42):
    """a metal: colours follow the way the chiselled face looks"""
    def f(w): m = w.m(); g = blur(np.clip(blur(w.d, max(1.0, w.size * .016)), 0, r).astype(F), .7); gy, gx = np.gradient(g); q = np.hypot(gx, gy); flat = np.clip(q / (np.percentile(q[w.d > 0], 80) + 1e-6), 0, 1); l = (gx * .42 + gy * .72) / (q + 1e-6) * flat; t = np.clip(base - l * .46 + (w.v - .5) * .22, 0, 1); w.A.put(m, U.ramp(stops, t).astype(F))
    return f
def tint(fn, color, how=1.0): return lambda w: w.A.put(np.clip(fn(w), 0, 1).astype(F) * w.m(), color, how)
def stars(n=10, size=.10, color="#ffffff", spread=.10):
    def f(w):
        g = np.random.default_rng(w.seed + 5); ys, xs = np.nonzero(w.d > -spread)
        if not len(ys): return
        for j in g.integers(0, len(ys), n): q = size * g.uniform(.4, 1.1) * w.size; u, v = np.abs(w.A.X - xs[j]), np.abs(w.A.Y - ys[j]); w.A.glow(np.clip(1 - (np.sqrt(u / q) + np.sqrt(v / q)), 0, 1) * 2.4, color, 1)
    return f
def drips(color, n=1.6, length=.34, w_=.040, edge=None, light=.4):
    """thick drops that run down from the feet of the letters"""
    def f(w):
        g = np.random.default_rng(w.seed + 9); s = w.size; m = w.m(); L = []; cols = np.flatnonzero(m.max(0) > .5)
        if not len(cols): return
        for _ in range(int(n * len(cols) / s * 2.2)):
            x = int(g.choice(cols)); col = np.flatnonzero(m[:, x] > .5); y = col[-1] if g.random() < .75 else col[np.flatnonzero(np.diff(np.r_[col, 1e9]) > 1)[0]]; r = w_ * s * g.uniform(.6, 1.35); L.append((x, y - r * .5, r, length * s * g.uniform(.25, 1.0)))
        D = np.full(m.shape, -9.0, F)
        for x, y, r, l in L: t = np.clip((w.A.Y - y) / l, 0, 1); rr = r * (1.25 - .75 * np.sin(t * math.pi * .62)) + r * .45 * st(t, .72, 1); D = np.maximum(D, rr - np.hypot(w.A.X - x, np.where(w.A.Y > y + l, w.A.Y - y - l, np.where(w.A.Y < y, w.A.Y - y, 0))))
        if edge: w.A.put(np.clip(D + .035 * s + .5, 0, 1), edge)
        q = np.clip(D + .5, 0, 1); w.A.put(q, color); hx = blur(q, .02 * s); gy, gx = np.gradient(hx); w.A.put(np.clip(gx * s * .05, 0, 1) * q, "#ffffff", light); [w.A.put(w.A.disc(x - r * .35, y + l + r * .1, r * .26, r * .42), "#ffffff", .85) for x, y, r, l in L if l > .12 * s]
    return f
def flames(h=.62, colors=("#7a120a", "#e8380f", "#ff9a1f", "#ffe27a")):
    """fire that stands on the word"""
    def f(w):
        s = w.size; up = np.zeros_like(w.d); m = w.m(.02)
        for j in range(26): t = j / 25; sway = (np.sin(w.Y * 7 + w.X * 3.1 + w.seed) * .05 + w.nz(.35, 3, (1, 1.6)) * .10) * t; sh = np.asarray(Image.fromarray(m).transform((m.shape[1], m.shape[0]), Image.AFFINE, (1, 0, 0, 0, 1, t * h * s)), F); sh = _warpx(sh, sway * s); up = np.maximum(up, sh * (1 - t))
        tongue = w.nz(.16, 7, (.55, 1.9), 3) * .5 + .5; up = up * (.55 + .75 * st(w.nz(.42, 13, (1, 40)), -.5, .6)); q = up + (tongue - .62) * .85 * (up > .01)
        for k, c in zip((.16, .34, .54, .74), colors): w.A.put(st(q, k, k + .05) * (w.d < .02), c)
        w.A.put(np.exp(-np.clip(-w.d, 0, None) / .25) * (w.d < 0) * .35, colors[1])
    return f
def _warpx(a, dx): h, w = a.shape; X = np.clip(np.arange(w)[None] + dx, 0, w - 1.001); x0 = X.astype(int); f = X - x0; r = np.arange(h)[:, None]; return (a[r, x0] * (1 - f) + a[r, x0 + 1] * f).astype(F)
def icicles(color=("#ffffff", "#9fe0ff"), n=2.2, length=.30): return lambda w: _ice(w, color, n, length)
def _ice(w, color, n, length):
    g = np.random.default_rng(w.seed + 2); s = w.size; m = w.m(.045); cols = np.flatnonzero(m.max(0) > .5); L = []
    for _ in range(int(n * len(cols) / s * 2.4)): x = int(g.choice(cols)); col = np.flatnonzero(m[:, x] > .5); y = col[-1] + .06 * s; r = s * .040 * g.uniform(.6, 1.3); L.append([(x - r, y - r * 2), (x + r, y - r * 2), (x + r * .3, y + s * length * g.uniform(.25, .8)), (x, y + s * length * g.uniform(.4, 1))])
    q = w.A.mask(L) if len(L) > 1 else None
    if q is not None: w.A.put(q, list(color)); w.A.put(w.A.mask([[l[0], (l[0][0] + (l[1][0] - l[0][0]) * .4, l[1][1]), l[3]] for l in L]), "#ffffff", .7)
def snow(h=.075, color=("#ffffff", "#cfe8fb")):
    """a cap of snow on everything that looks up"""
    def f(w): m = w.m(.05); s = w.size; free = m - np.roll(m, int(.10 * s), 0); q = blur(np.clip(m * (1 - np.roll(m, int(h * s), 0)), 0, 1), .018 * s); q = np.clip((q - .30 + w.nz(.10, 4) * .10) * 9, 0, 1); q = np.maximum(q, np.roll(q, -int(.025 * s), 0)); w.A.put(np.roll(q, int(.02 * s), 0), "#5f9fd0", .55); w.A.put(q, list(color))
    return f
def halftone(color="#000000", how=.30, step_=.055, frm=.35):
    def f(w): k = step_; a, b = (w.X + w.Y) * .7071, (w.Y - w.X) * .7071; r = k * .62 * np.clip((w.v - frm) / (1 - frm), 0, 1); w.A.put(np.clip((r - np.hypot(a % k - k / 2, b % k - k / 2)) * w.size + .5, 0, 1) * w.m(), color, how)
    return f
def dry(how=1.0):
    """a half dry brush: the ink leaves thin streaks open, more of them towards the end of the word"""
    def f(w): q = w.nz(.030, 5, (16, 1), 3); a = 1 - st(q, .34 - .50 * w.u, .50 - .46 * w.u) * st(w.u + w.nz(.35, 6) * .35, .12, .5) * how; a = lerp(1.0, a, .45) if w.ar else a; w.A.A[..., 3] *= np.where(w.d > -.06, a, 1)
    return f
def splat(color, n=26, seed=3, size=.9, behind=True):
    def f(w):
        g = np.random.default_rng(seed + w.seed); s = w.size; q = np.clip((w.d + .16 + w.nz(.22, 11, (1, 1), 4) * .20) * s * .5, 0, 1)
        for _ in range(n): a = g.uniform(0, 6.28); cx, cy = w.A.w * g.uniform(.05, .95), w.A.h * g.uniform(.12, .9); r = abs(g.normal(0, .045)) * s * size + 2; q = np.maximum(q, w.A.disc(cx, cy, r, r * g.uniform(.7, 1.2)))
        w.A.put(q, color)
    return f

# ================================================================ the styles
class Style:
    """font: a name from uistyle/uipaint.FONTS or a path to a .ttf of your own; tight: letters closer (minus) or wider; fat: letters made thicker by this part of their height; lean: slant; wob, hop: letters turned and lifted by turns; ar: same for Arabic (its fat)"""
    def __init__(s, font, layers, tight=0.0, fat=0.0, lean=0.0, wob=0.0, hop=0.0, soft=0.0, ar=.045, say="", shape=None, pad=.55, arsay=""): s.font, s.layers, s.tight, s.fat, s.lean, s.wob, s.hop, s.soft, s.ar, s.say, s.shape, s.pad, s.arsay = font, layers, tight, fat, lean, wob, hop, soft, ar, say, shape, pad, arsay
GOLD = ["#fffbe0", "#ffe07a", "#e2a22c", "#8a4f10", "#ffd96a", "#fff2b8", "#b9741c", "#5a2f08"]
CHROME = ["#ffffff", "#dfeaf6", "#8fa6c0", "#2c3b52", "#e9f2fb", "#ffffff", "#6d83a0", "#1d2838"]
_p = lambda *q: list(q)
STYLES = dict(
    comic=Style("Bangers", [drop(.5, .16, .10, grow=.13), depth(.10, "#170a20", .155), rim(.155, "#170a20"), rim(.115, "#ffffff"), rim(.045, "#170a20"), body(["#fff3a8", "#ffc62e", "#ff6a1f"]), halftone("#d8300f", .55), bevel(.055, .5), shine()], tight=-.01, lean=.10, say="fights, anime, action", arsay="\u0643\u0648\u0645\u0643 / \u0642\u062a\u0627\u0644"),
    candy=Style("FredokaOne", [drop(.4, .14, .08, color="#101a50", grow=.12), depth(.085, "#1c2a78", .135), rim(.135, "#2a3ea0"), rim(.085, "#ffffff"), body(None, per=[["#ffe14a", "#ff9a1f"], ["#ff9ad8", "#ff3f9a"], ["#8af0ff", "#2aa8ff"], ["#b6ff7a", "#3cc92f"], ["#d8b0ff", "#8a4bff"]]), bevel(.10, .55), gloss(.44, .5), shine(1, .055, .022)], wob=5, hop=.030, fat=.012, say="pets, simulators, kids", arsay="\u062d\u0644\u0648\u0649"),
    gold=Style("Bodoni", [drop(.7, .10, .07, grow=.05), depth(.075, "#4a2606", .052), rim(.052, "#1c0d03"), rim(.032, ["#fff0b0", "#a8640f"]), rim(.006, "#3a1c05"), gild(GOLD), inner(.012, .005, "#fffbe0", .6), stars(5, .16)], fat=.030, tight=.04, ar=.05, say="luxury, RPG, VIP", arsay="\u0630\u0647\u0628 \u0641\u062e\u0645"),
    chrome=Style("Michroma", [drop(.6, .10, .06, grow=.05), depth(.07, "#101826", .060), rim(.060, "#0c1320"), rim(.034, "#c81e34"), rim(.008, "#0c1320"), body(["#f7fbff", "#a9c4e0", "#42608a", "#0e1c34", "#f2dcc0", "#ffffff", "#8a98b0"], mid=.52), bevel(.045, .75, hard=True), stars(4, .20)], fat=.040, tight=.03, ar=.05, lean=.16, say="cars, racing, sport", arsay="\u0643\u0631\u0648\u0645"),
    fire=Style("LuckiestGuy", [flames(), depth(.07, "#3a0a06", .075), rim(.075, "#2a0705"), rim(.030, "#ffb52e"), body(["#ffffff", "#fff2a0", "#ffb01f", "#f0400f", "#a8140c"]), tint(lambda w: st(w.nz(.20, 5, (1, 2)), .15, .35) * st(w.v, .3, .8), "#ffdf6a", .8), bevel(.05, .5, cool="#5a0a04"), shine(.8)], pad=.95, say="bosses, power, hot sale", arsay="\u0646\u0627\u0631"),
    ice=Style("LuckiestGuy", [drop(.45, .12, .08, color="#0a2a50"), depth(.07, "#1d5f98", .075), icicles(), rim(.075, "#0f3f72"), rim(.036, "#dff6ff"), body(["#ffffff", "#c8f0ff", "#5fc4f4", "#2a86d0", "#8fe0ff"]), tint(lambda w: 1 - st(np.abs(w.nz(.30, 6, octaves=2)), .010, .030), "#ffffff", .85), tint(lambda w: st(w.nz(.13, 9), .30, .42), "#ffffff", .35), bevel(.075, .7, cool="#0a3a78", hard=True), shine(1), snow()], pad=.7, say="winter, frost, snow maps", arsay="\u062b\u0644\u062c"),
    neon=Style("Nunito", [aura("#ff1f8a", .42, .55), aura("#ff4fa8", .16, .9), rim(.020, "#5a0830"), body("#ff3f9f"), tint(lambda w: np.clip(1 - np.abs(w.d - .036) / .034, 0, 1) ** .7, "#ffffff", 1), aura("#ff9ad0", .05, .8, -.0)], shape="tube", tight=.05, ar=.0, pad=.8, say="cyber, clubs, night city", arsay="\u0646\u064a\u0648\u0646"),
    stone=Style("LuckiestGuy", [drop(.6, .12, .07), depth(.11, "#2c2a2e", .055), rim(.055, "#1c1a1e"), body(["#c9c4bb", "#99938c", "#6a6560"]), tint(lambda w: st(w.nz(.10, 3), .05, .30), "#ded8cc", .45), tint(lambda w: 1 - st(np.abs(w.nz(.42, 6, octaves=3)), .008, .034), "#2a272a", .95), bevel(.06, .85, hard=True), tint(lambda w: st(w.nz(.16, 8) + (.10 - w.v) * 1.5, .10, .24), "#6f9a3c", 1), tint(lambda w: st(w.nz(.07, 12) + (.06 - w.v) * 1.5, .16, .30), "#a6cc5a", .9)], fat=.010, say="adventure, ruins, survival", arsay="\u0635\u062e\u0631"),
    wood=Style("LuckiestGuy", [drop(.5, .11, .06), depth(.10, "#3a200f", .060), rim(.060, "#2c170a"), rim(.026, "#7a4a22"), body(["#e0a562", "#b97a3c", "#8f5626"]), tint(lambda w: st(np.sin((w.Y * 26 + w.nz(.5, 4, (3, 1)) * 5)) * .5 + w.nz(.10, 5, (9, 1)) * .6, .25, .55), "#6b3c17", .60), tint(lambda w: 1 - st(np.abs((w.v * 3) % 1 - .02), .010, .030), "#3a1e0c", .85), bevel(.05, .8, cool="#2a1206"), shine(.55, .045, .014)], say="cozy, farm, tycoon", arsay="\u062e\u0634\u0628"),
    slime=Style("FredokaOne", [drop(.4, .20, .08, grow=.06), drips(["#a8ff3a", "#4fc91f"], 2.2, .42, .045, "#123a0c"), rim(.055, "#123a0c"), body(["#dcff6a", "#7be82a", "#35a81a"]), tint(lambda w: st(w.nz(.13, 6), .36, .44), "#e8ff9a", .55), bevel(.10, .75, cool="#0a4a10"), gloss(.40, .45), shine(1, .055, .024)], fat=.020, pad=.75, say="monsters, funny, potions", arsay="\u0633\u0644\u0627\u064a\u0645"),
    drip=Style("Creepster", [aura("#3a0008", .30, .8), drips(["#c0101c", "#6a040c"], 2.6, .50, .026, "#1a0206", .25), rim(.034, "#160205"), body(["#ff5a4a", "#c8121e", "#5a040a"]), tint(lambda w: st(w.nz(.09, 5, (1, 2)), .20, .45), "#2a0206", .55), bevel(.035, .55, cool="#1a0004"), shine(.7, .03, .012)], fat=.018, pad=.8, say="horror", arsay="\u0631\u0639\u0628"),
    magic=Style("Fondamento", [aura("#8a3cff", .40, .75), aura("#ff8af0", .10, .9), depth(.05, "#2a0c5a", .050), rim(.050, "#1c0840"), rim(.022, "#ffe08a"), body(["#ffffff", "#f0c8ff", "#a868ff", "#5a24c8"]), tint(lambda w: st(w.nz(.24, 6), .10, .5), "#ff8ad8", .55), bevel(.05, .6, cool="#240860"), stars(13, .13, "#ffffff", .20), shine(.8, .035, .012)], fat=.030, ar=.05, pad=.8, say="wizards, fantasy, dreams", arsay="\u0633\u062d\u0631"),
    pixel=Style("Arcade", [depth(.125, "#1a1433", .0), rim(.0, "#1a1433"), body(["#fff27a", "#ffb52e", "#f0602a"])], shape="pixel", tight=.0, ar=.03, say="retro, arcade", arsay="\u0628\u0643\u0633\u0644"),
    graffiti=Style("PermanentMarker", [splat("#ff2f8a", 34), depth(.09, "#120a20", .085, .6), rim(.085, "#120a20"), rim(.050, "#ffffff"), rim(.022, "#120a20"), body(["#7af0ff", "#2a7cff", "#7a2aff"]), tint(lambda w: st(w.nz(.30, 4, (1, .5)), .0, .06), "#c8ff3a", .9), halftone("#120a5a", .35), bevel(.05, .45), shine(1, .035, .016)], fat=.030, tight=-.03, wob=4, hop=.02, ar=.06, pad=.7, say="street, skate, music", arsay="\u062c\u0631\u0627\u0641\u064a\u062a\u064a"),
    brush=Style("PermanentMarker", [(lambda w: w.A.put(np.roll(w.m(.012), (int(.05 * w.size), int(.05 * w.size)), (0, 1)), "#d81f30")), body(["#fffaf0", "#f2e8d4"]), dry()], shape="dry", fat=.030, lean=.10, ar=.05, say="samurai, ink, serious", arsay="\u0641\u0631\u0634\u0627\u0629 \u062d\u0628\u0631"),
    sticker=Style("FredokaOne", [drop(.30, .06, .05, color="#5a2a6a", grow=.13), rim(.13, "#ffffff"), rim(.032, "#e0508f"), body(["#ffc6de", "#ff8ab8"]), tint(lambda w: np.clip(1 - np.hypot((w.X * 9 + np.floor(w.Y * 9) * .5) % 1 - .5, (w.Y * 9) % 1 - .5) * 6 + .6, 0, 1), "#ffffff", .5), bevel(.06, .35, cool="#c03a80"), shine(1, .045, .018)], fat=.020, hop=.015, wob=3, say="cute, dress up, roleplay", arsay="\u0643\u064a\u0648\u062a"),
    cyber=Style("Sarpanch", [aura("#12d8ff", .20, .55), rim(.034, "#04121c"), body(["#e8ffff", "#5af0ff", "#1290d8"]), tint(lambda w: (np.sin(w.Y * w.size * .9) > .2) * 1.0, "#032a40", .22), bevel(.03, .6, hard=True), inner(.022, .006, "#ffffff", .7)], shape="glitch", lean=.12, fat=.016, tight=.02, pad=.7, say="sci-fi, shooters", arsay="\u0633\u0627\u064a\u0628\u0631"),
    royal=Style("Antique", [drop(.6, .10, .07, grow=.07), depth(.06, "#4a2606", .072), rim(.072, "#1c0d03"), rim(.054, "metal"), rim(.018, "#10122c"), body(["#8ab4ff", "#2f5fe0", "#16246e"]), tint(lambda w: 1 - st(np.abs(((w.X + w.Y) * 7) % 1 - .5) + np.abs(((w.X - w.Y) * 7) % 1 - .5) - .72, .0, .08), "#9ac0ff", .35), bevel(.055, .8, cool="#080a2a", hard=True), inner(.012, .005, "#ffe9a8", .9)], fat=.034, tight=.05, ar=.055, say="knights, kingdoms", arsay="\u0645\u0644\u0643\u064a"),
    lava=Style("LuckiestGuy", [aura("#ff5a1f", .30, .65), depth(.09, "#1a0808", .055), rim(.055, "#120506"), body(["#4a2a28", "#2a1616", "#170b0c"]), tint(lambda w: 1 - st(np.abs(w.nz(.26, 6, octaves=3)), .03, .12), "#ff5a14", 1), tint(lambda w: 1 - st(np.abs(w.nz(.26, 6, octaves=3)), .008, .045), "#ffe98a", 1), bevel(.05, .6, warm="#ffb08a", cool="#000000", hard=True)], fat=.010, say="volcano, final boss", arsay="\u062d\u0645\u0645"),
    balloon=Style("FredokaOne", [drop(.35, .16, .10, color="#40104a", grow=.03), rim(.016, "#a01060"), body(["#ff9ad8", "#ff3f9f", "#d0187a"]), bevel(.17, 1.0, cool="#7a0850"), tint(lambda w: st(w.slope(.17)[..., 1] * -.7 + w.slope(.17)[..., 0] * -.5, .52, .62), "#ffffff", .95), tint(lambda w: st(w.slope(.17)[..., 1] * .8 + w.slope(.17)[..., 0] * .3, .62, .75), "#ffb8e8", .8)], fat=.045, tight=.01, hop=.02, wob=4, say="party, birthday, gifts", arsay="\u0628\u0627\u0644\u0648\u0646"),
    paper=Style("DenkOne", [*[(lambda k, c: (lambda w: (w.A.put(blur(np.roll(w.m(k), int(.030 * w.size), 0), .025 * w.size), "#2a1a10", .42), w.A.put(w.m(k), c)) and None))(k, c) for k, c in ((.155, "#2f7f8f"), (.115, "#f2b441"), (.075, "#e2583a"), (.036, "#fff6e2"))], (lambda w: w.A.put(blur(np.roll(w.m(), int(.02 * w.size), 0), .02 * w.size), "#2a1a10", .35)), body(["#3a4a6a", "#2c3a56"]), tint(lambda w: st(w.nz(.02, 4), .1, .6), "#ffffff", .08)], say="story, craft, cozy", arsay="\u0648\u0631\u0642"),
    rainbow=Style("LuckiestGuy", [drop(.4, .13, .08), depth(.08, "#2a1a5a", .110), rim(.110, "#3a2478"), rim(.066, "#ffffff"), (lambda w: w.A.put(w.m(), U.ramp(["#ff4d5e", "#ff9a2e", "#ffe23a", "#4fdc5a", "#2fb4ff", "#7a5cff", "#ff5ad0"], np.clip(w.u * .92 + w.v * .10, 0, 1)).astype(F))), bevel(.08, .5), gloss(.45, .45), shine()], fat=.010, say="obby, party, everything", arsay="\u0623\u0644\u0648\u0627\u0646"))

# ================================================================ forms a word can take
def _bend(kind, w, h, how):
    """-> function(u -1..1, v -1..1) that says where in the straight word a point of the bent one lies (v), and how tall it is there"""
    k = how; one = lambda u: np.ones_like(u)
    return {"arch": lambda u: (-k * .55 * (1 - u * u) + k * .28, one(u)), "bowl": lambda u: (k * .55 * (1 - u * u) - k * .28, one(u)), "wave": lambda u: (-k * .32 * np.sin(u * math.pi), one(u)), "rise": lambda u: (-k * .42 * u, one(u)), "bulge": lambda u: (0 * u, .72 + k * .50 * (1 - u * u)), "squeeze": lambda u: (0 * u, .82 + k * .48 * u * u), "fan": lambda u: (-k * .0 * u, .70 + k * .45 * (u + 1) / 2 * 1.2), "flag": lambda u: (-k * .20 * np.sin(u * 5.0 + .8), 1 + k * .10 * np.cos(u * 5.0 + .8)), "slant": lambda u: (0 * u, one(u))}[kind]
def _letters(words, S, size, first=1.0, swap=None, font=None):
    """white letters on black (each letter apart) -> list of (L image, x, y), width, height, top, foot"""
    ar = U.is_arabic(words); fn = font or S.font; T = U.arabic(words) if ar else words; f = ImageFont_(fn, size, ar); ref = f.getbbox("\u0627\u0644" if ar else "HE"); cap = ref[3] - ref[1]; k = size / max(cap, 1) * (.80 if ar else 1); f = ImageFont_(fn, size, ar, k); ref = f.getbbox("H" if not ar else T); top, foot = (f.getbbox("H")[1], f.getbbox("H")[3]) if not ar else (ref[1], ref[3]); out = []; x = 0
    if ar: b = f.getbbox(T); im = Image.new("L", (b[2] - b[0] + 8, b[3] - b[1] + 8)); ImageDraw.Draw(im).text((4 - b[0], 4 - b[1]), T, 255, f); n = max(1, len(words.split())); return [(im, 0, b[1] - 4, 0)], b[2] - b[0], top, foot
    for i, c in enumerate(T):
        if c == " ": x += size * .34; continue
        big = first if (i == 0 or i == len(T) - 1 and first > 1 and len(T) > 4) else 1.0; g = ImageFont_(fn, size, ar, k * big) if big != 1 else f; adv = g.getlength(c)
        if swap and c in swap:
            import icons, art; q = swap[c]; q = art.item(q, int(size * 1.25)) if q in art.ITEMS else icons.draw(q, int(size * 1.25), style="chunky"); out.append((q, x, top + (foot - top) / 2 - q.height / 2, i)); x += size * 1.02; continue
        b = g.getbbox(c); im = Image.new("L", (max(2, b[2] - b[0] + 8), max(2, b[3] - b[1] + 8))); ImageDraw.Draw(im).text((4 - b[0], 4 - b[1]), c, 255, g); y = b[1] - 4; y = y - (g.getbbox("H")[3] - foot) + (big - 1) * size * .14 if big != 1 else y; out.append((im, x + b[0] - 4, y, i)); x += adv + S.tight * size
    return out, x, top, foot
def ImageFont_(name, size, ar=False, k=1.0):
    from PIL import ImageFont
    if name and os.path.exists(str(name)): return ImageFont.truetype(name, max(6, int(size * k)))
    return U.face("arabic" if ar else name, size * k)
def word(words, style="comic", size=160, bend=None, how=.6, first=1.0, swap=None, under=None, behind=None, color=None, font=None, seed=1, lean=None, trim=True, box=None, plainly=False, nth=None):
    """one line as a picture (RGBA). size: letter height in pixels. color: recolours the style's letters. box: internal, see sheet()"""
    S = STYLES[style] if isinstance(style, str) else style; ar = U.is_arabic(words); words = words if ar or not isinstance(style, str) or style in ("magic", "gold", "sticker", "graffiti", "brush") or plainly else words.upper(); L, W, top, foot = _letters(words, S, size, first, swap, font); pad = int(size * (S.pad + (.55 * how if bend in ("arch", "bowl", "wave", "rise", "bulge", "fan") else 0) + .15)); w, h = int(W + 2 * pad), int(foot - top + 2 * pad); M = np.zeros((h, w), F); I = np.zeros((h, w), int); near = np.zeros((h, w), F); pics = []; n = len(L); own = []
    for q, (im, x, y, i) in enumerate(L):
        if im.mode != "L": pics.append((im, x + pad, y - top + pad)); continue
        t = (S.wob if q % 2 else -S.wob) if not ar and n > 1 else 0; im = im.rotate(t, Image.BICUBIC, True) if t else im; oy = (S.hop * size if q % 2 else -S.hop * size) if not ar and n > 1 else 0; X0, Y0 = int(x + pad), int(y - top + pad + oy); a = np.asarray(im, F) / 255; y0, x0 = max(0, Y0), max(0, X0); y1, x1 = min(h, Y0 + a.shape[0]), min(w, X0 + a.shape[1]); a = a[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]; I[:, int(x + pad):] = q; own.append((y0, y1, x0, x1, a, q)); M[y0:y1, x0:x1] = np.maximum(M[y0:y1, x0:x1], a)
    for y0, y1, x0, x1, a, q in own: I[y0:y1, x0:x1] = np.where(a > .25, q, I[y0:y1, x0:x1])                 # a turned letter keeps its colour where it reaches over its neighbour
    ln = S.lean if lean is None else lean; Yy, Xx = np.mgrid[0:h, 0:w].astype(F); cx, cy, hh = w / 2, h / 2, (foot - top); V = (Yy - pad) / hh; Uu = np.clip((Xx - pad) / max(W, 1), 0, 1)
    if bend or ln:
        u = (Xx - cx) / (W / 2 + 1); dy, sc = _bend(bend or "slant", w, h, how)(np.clip(u, -1.25, 1.25)); sy = cy + (Yy - cy - dy * hh) / sc; sx = Xx + (Yy - cy) * ln; M = _take(M, sx, sy); I = _take(I.astype(F), np.round(sx), np.round(sy), 0).round().astype(int); V = (sy - pad) / hh; Uu = np.clip((sx - pad) / max(W, 1), 0, 1)
    fat = S.ar if ar else S.fat; d = field(np.clip(M, 0, 1)) / size + fat
    if S.shape == "tube": k = field((d * size > 0).astype(F)) / size; d = .038 - np.abs(d - .030 if not ar else d - .012) if not ar else d + .012
    if S.shape == "pixel":                                                                           # squares that lie exactly on the font's own dots
        c = size / (7 if not ar else 20); gy, gx = np.floor((Yy - pad) / c), np.floor((Xx - pad) / c); d = np.where(_take(d, pad + (gx + .5) * c, pad + (gy + .5) * c) > 0, .5, -.5).astype(F); c = max(2, int(round(c)))
    A = Art(w, h, 1.0); I, Uu = (I, Uu) if nth is None else (I + nth, ((nth % 7) + Uu * .9) / 7); wd = Word(A, d.astype(F), V, Uu, I, n, size, seed, ar)
    if S.shape == "dry": wd.d = wd.d + wd.nz(.06, 3, (3, 1)) * .012 + wd.nz(.02, 4) * .006
    if behind: _behind(wd, behind, W, pad, hh)
    if S.shape == "pixel": _pixel(wd, S, color, c)
    else:
        for l in S.layers: l(wd)
    if color: C = A.A[..., :3]; m = wd.m()[..., None]; g = C.mean(2, keepdims=True); A.A[..., :3] = lerp(C, np.clip(np.where(g < .5, rgb(color) * g * 2, 1 - (1 - rgb(color)) * (1 - g) * 2), 0, 1), m * .92).astype(F)
    if S.shape == "glitch": _glitch(wd)
    im = A.image()
    for q, x, y in pics: im.alpha_composite(q.convert("RGBA"), (int(max(0, x)), int(max(0, y))))
    if under: im = _under(im, wd, under, W, pad, hh)
    if box: return im.crop(box) if not callable(box) else im, pad, top, foot, W
    b = im.getchannel("A").point(lambda v: 255 if v > 14 else 0).getbbox(); return im.crop(b) if trim and b else im
def _take(a, x, y, mode=1):
    h, w = a.shape; ok = (x >= 0) & (y >= 0) & (x < w - 1) & (y < h - 1); x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001); x0, y0 = x.astype(int), y.astype(int); fx, fy = x - x0, y - y0
    if not mode: return a[y0, x0]
    return ((a[y0, x0] * (1 - fx) + a[y0, x0 + 1] * fx) * (1 - fy) + (a[y0 + 1, x0] * (1 - fx) + a[y0 + 1, x0 + 1] * fx) * fy) * ok
def _pixel(w, S, color, c):
    m = w.d > 0; A = w.A; sh = lambda a, y, x: np.roll(a, (y * c, x * c), (0, 1)); o = m.copy()
    for y in (-1, 0, 1):
        for x in (-1, 0, 1): o |= sh(m, y, x)
    o2 = o | sh(o, 1, 0) | sh(o, 2, 0) if c > 5 else o | sh(o, 1, 0); A.put(o2.astype(F), "#120e26"); A.put(o.astype(F), "#2a2050"); v = np.clip(np.floor(w.v * 7) / 7, 0, 1); A.put(m.astype(F), U.ramp(["#fff8a8", "#ffd23a", "#ff9a2e", "#e8502a"], v).astype(F)); A.put((m & ~sh(m, 1, 0)).astype(F), "#ffffff", .85); A.put((m & ~sh(m, -1, 0)).astype(F), "#a82a1a", .8)
def _glitch(w):
    A = w.A; g = np.random.default_rng(w.seed); B = A.A.copy(); s = w.size; y = int(s * .5)
    while y < A.H - s * .4: hgt = int(s * g.uniform(.03, .16)); dx = int(s * g.normal(0, .05)) if g.random() < .5 else 0; B[y:y + hgt] = np.roll(A.A[y:y + hgt], dx, 1); y += hgt
    R = np.roll(B, int(s * .022), 1); L = np.roll(B, -int(s * .022), 1); a = np.maximum(np.maximum(B[..., 3], R[..., 3] * .75), L[..., 3] * .75); q = B[..., 3:]; C = B[..., :3] * q + (1 - q) * (np.stack([R[..., 3], 0 * a, R[..., 3] * .45], 2) + np.stack([0 * a, L[..., 3], L[..., 3]], 2)).clip(0, 1); A.A = np.dstack([C, a]).astype(F)
def _behind(w, kind, W, pad, hh):
    A, s = w.A, w.size; cx, cy = A.w / 2, A.h / 2; g = np.random.default_rng(w.seed)
    if kind == "splash": a = np.arctan2((A.Y - cy) * 2.2, A.X - cx); r = np.hypot((A.X - cx) / (W * .60 + s * .2), (A.Y - cy) / (hh * .95)); e = 1 + .12 * np.sin(a * 9 + 1) + .10 * np.sin(a * 17) + .06 * np.sin(a * 31); m = np.clip((e - r) * s * .4, 0, 1); A.put(np.roll(m, int(s * .06), 0), "#000000", .3); A.put(m, ["#ff5a7a", "#c81e4a"])
    elif kind == "rays": a = np.arctan2(A.Y - cy, A.X - cx); r = np.hypot((A.X - cx) / (A.w * .5), (A.Y - cy) / (A.h * .5)); A.put(np.clip(np.sin(a * 14) * 6, 0, 1) * np.clip(1 - r, 0, 1) ** .7, "#ffe27a", .75)
    elif kind == "plate": m = A.mask([(pad * .45, cy - hh * .80), (A.w - pad * .45, cy - hh * .80), (A.w - pad * .15, cy), (A.w - pad * .45, cy + hh * .80), (pad * .45, cy + hh * .80), (pad * .15, cy)]); A.put(np.roll(blur(m, s * .05), int(s * .06), 0), "#000000", .5); A.put(m, metal(m, s * .05)); i = np.clip(blur(m, s * .04) * 6 - 5, 0, 1); A.put(i, ["#2a3a7a", "#141c46"])
    elif kind == "ribbon": P = [(pad * .25, cy - hh * .42), (A.w - pad * .25, cy - hh * .42), (A.w - pad * .25, cy + hh * .58), (pad * .25, cy + hh * .58)]; T_ = [[(0, cy - hh * .20), (pad * .7, cy - hh * .20), (pad * .7, cy + hh * .80), (0, cy + hh * .80), (pad * .28, cy + hh * .30)], [(A.w, cy - hh * .20), (A.w - pad * .7, cy - hh * .20), (A.w - pad * .7, cy + hh * .80), (A.w, cy + hh * .80), (A.w - pad * .28, cy + hh * .30)]]; A.put(A.mask(T_), ["#a8142a", "#6a0a1c"]); m = A.mask(P); A.put(np.roll(blur(m, s * .04), int(s * .05), 0), "#000000", .4); A.put(m, ["#ff5a5f", "#d81e3a", "#a8142a"]); [A.put(A.line([(pad * .25, y), (A.w - pad * .25, y)], s * .018), "#ffd98a", .9) for y in (cy - hh * .35, cy + hh * .51)]
    elif kind == "glow": A.put(np.exp(-(((A.X - cx) / (W * .55)) ** 2 + ((A.Y - cy) / (hh * .9)) ** 2)), "#ffffff", .5)
def _under(im, w, kind, W, pad, hh):
    s = w.size; B = Art(im.width, im.height + int(s * .35), 1.0); y = im.height / 2 + hh * .72; x0, x1 = im.width / 2 - W * .52, im.width / 2 + W * .54; t = np.clip((B.X - x0) / (x1 - x0), 0, 1); mid = y + s * .10 * np.clip(np.sin(t * math.pi), 0, 1) * -1 + s * .05; sn = np.clip(np.sin(t * math.pi), 0, 1); th = s * .085 * sn ** .6 * (.35 + .65 * t); on = (B.X > x0) & (B.X < x1); sl = (B.Y - mid)
    if kind == "swoosh": B.put(np.clip(th + s * .035 - np.abs(sl), 0, 1) * on, "#170a20"); B.put(np.clip(th - np.abs(sl), 0, 1) * on, ["#ffffff", "#ffd23a", "#ff8a1f"])
    elif kind == "line": B.put(np.clip(s * .03 - np.abs(B.Y - y - s * .05), 0, 1) * on * sn ** .3, "#ffe08a"); B.put(B.mask([(im.width / 2 - s * .10, y + s * .05), (im.width / 2, y - s * .02), (im.width / 2 + s * .10, y + s * .05), (im.width / 2, y + s * .12)]), "#fff3c0")
    o = B.image(); q = Image.new("RGBA", o.size); q.alpha_composite(o); q.alpha_composite(im); return q
def title(lines, style="comic", size=170, bend=None, step_=None, **k):
    """several lines locked into one logo: the second line is set to the width of the first and moved into it"""
    L = [word(t, style if isinstance(style, (str, Style)) else style[j % len(style)], size, bend, **k) for j, t in enumerate(lines)]; w = max(i.width for i in L); L = [i.resize((round(i.width * q), round(i.height * q)), Image.LANCZOS) for i in L for q in [min(1.25, w * .96 / i.width) if i.width < w else 1]]; lap = .20 if step_ is None else step_; h = L[0].height + sum(round(i.height * (1 - lap)) for i in L[1:]); W = max(i.width for i in L) + int(size * .25); o = Image.new("RGBA", (W, h)); y = 0
    pos = []
    for j, i in enumerate(L): pos.append((i, (int((W - i.width) * (.0 if j % 2 == 0 and len(L) == 2 else 1.0 if len(L) == 2 else .5)), y))); y += round(i.height * (1 - lap))
    for i, at in pos: o.alpha_composite(i, at)
    return o.crop(o.getbbox())
def _kept(f):
    @functools.wraps(f)
    def g(*a, **k):
        d = os.path.dirname(os.path.abspath(__file__)); src = hashlib.sha1(b"".join(open(os.path.join(d, n), "rb").read() for n in ("letters.py", "poster.py"))).hexdigest(); p = os.path.join(deps.HOME, "made", f"word-" + hashlib.sha1(f"{f.__name__}{a!r}{sorted(k.items(), key=str)!r}{src}".encode()).hexdigest()[:16] + ".png")
        if not os.path.exists(p): os.makedirs(os.path.dirname(p), exist_ok=True); f(*a, **k).save(p + ".tmp", "PNG", compress_level=3); os.replace(p + ".tmp", p)
        return p
    return g
@_kept
def path(words, style="comic", size=160, **k): """the same as word(), kept on disk: gives the file's path, for ui.pic""" ; return word(words, style, size, **k)
@_kept
def title_path(lines, style="comic", size=170, **k): return title(lines, style, size, **k)
def board(words="LEVEL UP", names=None, width=460, cols=4, back=("#39465e", "#222a3a")):
    """every style with these words, numbered, for the person to choose from"""
    import render; from concurrent.futures import ThreadPoolExecutor
    def one(j):
        n = names[j] if names else list(STYLES)[j]; im = word(words, n, 130); W, H = width, int(width * .50); B = Art(W, H, 1.0); B.put(B.all, list(back)); B.glow(B.light(W / 2, H * .48, W * .6, H * .7), "#ffffff", .10); o = B.image(); k = min((W - 30) / im.width, (H - 46) / im.height); q = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS); o.alpha_composite(q, ((W - q.width) // 2, (H - q.height) // 2 - 8)); d = ImageDraw.Draw(o); d.rounded_rectangle((8, 8, 44, 38), 9, fill=(255, 205, 64)); d.text((26, 23), str(j + 1), font=U.face("BuilderSansBold", 26), fill=(20, 20, 26), anchor="mm"); d.text((54, 23), n.upper(), font=U.face("BuilderSansBold", 19), fill="white", anchor="lm"); f, s = U._pick(STYLES[n].arsay, "BuilderSansBold"); d.text((W - 12, 22), s, font=U.face(f, 23), fill=(255, 220, 130), anchor="rm"); return o.convert("RGB")
    with ThreadPoolExecutor(__import__("deps").hands(5)) as ex: return render.tiles(list(ex.map(one, range(len(names or STYLES)))), cols, 8, (18, 20, 27))

# ================================================================ a picture alphabet for the running game
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?.,:+-/%x$&'"
def sheet(style="comic", size=88, chars=CHARS, name=None):
    """every sign in this style on one picture, with its measures -> dict. save_sheet writes it as .rbxfont"""
    S = STYLES[style]; G = []
    for j, c in enumerate(chars):
        im, pad, top, foot, W = word(c, style, size, box=lambda q: q, seed=1 + j % 5, plainly=True, nth=j); b = im.getbbox() or (0, 0, 1, 1); G.append(dict(c=c, im=im.crop(b), x=b[0] - pad, y=b[1] - pad, adv=W))
    side = 512
    while True:                                                                                     # rows, tall ones first
        x = y = row = 0; P = []; ok = True
        for q in sorted(G, key=lambda q: -q["im"].height):
            w, h = q["im"].size
            if x + w + 2 > side: x, y, row = 0, y + row + 2, 0
            if y + h > side or w > side: ok = False; break
            P.append((q, x, y)); x += w + 2; row = max(row, h)
        if ok: break
        side *= 2
        if side > 1024: return sheet(style, int(size * .85), chars, name)
    A = Image.new("RGBA", (side, side)); [A.paste(q["im"], (x, y)) for q, x, y in P]; return dict(name=name or f"font_{style}", size=size, image=A, glyphs={q["c"]: [x, y, q["im"].width, q["im"].height, round(q["x"] / size, 4), round(q["y"] / size, 4), round(q["adv"] / size, 4)] for q, x, y in P}, space=.34)
def save_sheet(style, folder, **k):
    import export, json
    F_ = sheet(style, **k); os.makedirs(folder, exist_ok=True); A = np.asarray(F_["image"]); j = json.dumps(dict(name=F_["name"], size=F_["size"], w=A.shape[1], h=A.shape[0], glyphs=F_["glyphs"], space=F_["space"]), separators=(",", ":")).encode(); j += b" " * (-(len(j) + 4) % 4); p = os.path.join(folder, F_["name"]); open(p + ".rbxfont", "wb").write(export.squeeze(struct.pack("<I", len(j)) + j + A.tobytes())); F_["image"].save(p + ".png"); return p
