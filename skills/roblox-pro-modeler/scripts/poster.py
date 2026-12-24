"""Big art for screens: painted backgrounds, logos, soap bubbles, jelly buttons, paper, gold. Everything is drawn here, nothing is downloaded.
A = Art(1280, 720)            a canvas in screen units (y goes down)
m = A.mask([(x, y), …])       where something is. Also a Shape, or a function(X, Y) -> 0..1
A.put(m, "#hex" | [top, …, bottom], a, ang)   paint   A.drop(m, dx, dy, blur, how) shadow   A.glow(m, colour, how) light   A.dark(m, how)   A.puff(m, …) rounded body   A.paste(picture, x, y, w)
logo("NAME", font, size, …)   a drawn title"""
import colorsys, math
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter
import uipaint as U
from icons import blur, _move, tint
from paint import rgb, shift
from shapes import smooth_curve, _a
F = np.float32
sm = lambda *p, n=10, closed=True: smooth_curve(_a(p[0] if len(p) == 1 else p), n, closed)
GOLD = ["#fff7cf", "#f7cf63", "#b9791c", "#ffe894", "#d99a2b", "#7d4a10"]

class Art:
    def __init__(s, w, h, k=1.25): s.w, s.h, s.k = w, h, k; s.W, s.H = round(w * k), round(h * k); s.A = np.zeros((s.H, s.W, 4), F); s.X, s.Y = np.meshgrid((np.arange(s.W, dtype=F) + .5) / k, (np.arange(s.H, dtype=F) + .5) / k); s.all = np.ones((s.H, s.W), F)
    def mask(s, q, soft=0, hole=None):
        if callable(q): m = np.clip(q(s.X, s.Y), 0, 1).astype(F)
        elif isinstance(q, np.ndarray) and q.shape == s.all.shape: m = q
        else:
            n = 2; im = Image.new("L", (s.W * n, s.H * n)); d = ImageDraw.Draw(im); L = q if isinstance(q, list) and np.ndim(q[0]) == 2 else [q]
            for p in L: d.polygon([(float(x) * s.k * n, float(y) * s.k * n) for x, y in p], fill=255)
            if hole is not None: d.polygon([(float(x) * s.k * n, float(y) * s.k * n) for x, y in hole], fill=0)
            m = np.asarray(im.resize((s.W, s.H), Image.BOX), F) / 255
        return blur(m, soft * s.k) if soft else m
    def disc(s, x, y, r, ry=None, soft=1.0): return np.clip((1 - np.hypot((s.X - x) / r, (s.Y - y) / (ry or r))) * min(r, ry or r) / max(soft, .4) + .5, 0, 1).astype(F)
    def light(s, x, y, r, ry=None, p=2.0): return np.clip(1 - np.hypot((s.X - x) / r, (s.Y - y) / (ry or r)), 0, 1).astype(F) ** p
    def line(s, pts, w, closed=False):
        n = 2; im = Image.new("L", (s.W * n, s.H * n)); L = [(float(x) * s.k * n, float(y) * s.k * n) for x, y in pts]; ImageDraw.Draw(im).line(L + L[:2] if closed else L, fill=255, width=max(1, round(w * s.k * n)), joint="curve"); return np.asarray(im.resize((s.W, s.H), Image.BOX), F) / 255
    def noise(s, size, seed=0, st=(1, 1)): return U._cloud(s.X, s.Y, size, seed, st)
    def colour(s, m, c, ang=90, at=None):
        at = at or (slice(0, s.H), slice(0, s.W))
        if isinstance(c, np.ndarray): return c.astype(F)[at] if c.ndim == 3 else np.broadcast_to(c.astype(F), (*m[at].shape, 3))
        if isinstance(c, str): return np.broadcast_to(rgb(c).astype(F), (*m[at].shape, 3))
        q = m > .02; y, x = np.where(q.any(1))[0], np.where(q.any(0))[0]
        if not len(y): return np.zeros((*m[at].shape, 3), F)
        a, b, w, h = x[0] / s.k, y[0] / s.k, (x[-1] - x[0] + 1) / s.k, (y[-1] - y[0] + 1) / s.k; return U.ramp(c, U._along(s.X[at] - a, s.Y[at] - b, w, h, ang))
    def put(s, m, c, a=1.0, ang=90):
        q = where(m)
        if q is None: return s
        g = m[q]; C = s.colour(m, c, ang, q); g = (g * a)[..., None]; B = s.A[q]; b = B[..., 3:]; t = g + b * (1 - g); B[..., :3] = np.where(t > 1e-5, (C * g + B[..., :3] * b * (1 - g)) / np.maximum(t, 1e-5), B[..., :3]); B[..., 3:] = t; return s
    def drop(s, m, dx=0, dy=6, b=8, how=.4, c="#000000"):
        q = where(m, int((abs(dx) + abs(dy) + b * 2.6) * s.k) + 4)
        if q is None: return s
        z = np.zeros_like(m); z[q] = blur(_move(m[q], dx * s.k, dy * s.k), max(b, .3) * s.k); return s.put(z, c, how)
    def glow(s, m, c="#ffffff", how=1.0):
        w = where(m)
        if w is None: return s
        q = (m[w] * how)[..., None]; B = s.A[w]; B[..., :3] = 1 - (1 - B[..., :3]) * (1 - q * rgb(c).astype(F)); return s
    def dark(s, m, how=.5, c="#000000"):
        w = where(m)
        if w is None: return s
        q = (m[w] * how)[..., None]; B = s.A[w]; B[..., :3] = B[..., :3] * (1 - q) + B[..., :3] * rgb(c).astype(F) * q; return s
    def puff(s, m, c, r=10, how=1.0, gloss=.6, ang=90):
        q = where(m, int(r * s.k * 5) + 4)
        if q is None: return s
        C = np.zeros((*m.shape, 3), F); C[q] = puff(m[q], s.colour(m, c, ang, q), r * s.k, how, gloss); return s.put(m, C)
    def paste(s, im, x, y, w, turn=0, a=1.0):
        im = im.resize((round(w * s.k), round(w * s.k * im.height / im.width)), Image.LANCZOS); im = im.rotate(turn, Image.BICUBIC, True) if turn else im; L = Image.new("RGBA", (s.W, s.H)); X, Y = round(x * s.k - im.width / 2), round(y * s.k - im.height / 2); q = im.crop((max(0, -X), max(0, -Y), im.width, im.height)); L.paste(q, (max(X, 0), max(Y, 0))); P = np.asarray(L, F) / 255; return s.put(P[..., 3], P[..., :3], a)
    def image(s): return Image.fromarray((np.clip(s.A, 0, 1) * 255 + .5).astype(np.uint8), "RGBA")

def where(m, more=0):
    """the slices of the picture that a mask touches"""
    y = np.flatnonzero(m.max(1) > .002); x = np.flatnonzero(m.max(0) > .002)
    return (slice(max(0, y[0] - more), y[-1] + 1 + more), slice(max(0, x[0] - more), x[-1] + 1 + more)) if len(y) else None
def puff(m, C, r, how=1.0, gloss=.6):
    """a flat shape gets a rounded, lit body. r = how wide the round border is, in pixels"""
    h = (blur(m, r * .35) * .35 + blur(m, r) * .4 + blur(m, r * 2) * .25) * m; gy, gx = np.gradient(h); k = r * 1.9 * how; n = np.stack([-gx * k, -gy * k, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); t = n @ np.array([-.42, -.64, .64], F) - .64
    a, b = np.clip(t / .42, 0, 1)[..., None], np.clip(-t / .8, 0, 1)[..., None]; C = C + (1 - C) * a * .62; C = C * (1 - b * np.array([.62, .66, .48], F)); q = n @ np.array([-.26, -.44, .86], F); C = C + (1 - C) * (np.clip((q - .955) / .035, 0, 1) * np.clip(np.hypot(gx, gy) * k * 4, 0, 1) * gloss)[..., None]
    back = np.clip(n @ np.array([.5, .74, .1], F) - .36, 0, 1) * .8; return np.clip(C + (1 - C) * back[..., None] * .5, 0, 1).astype(F)
def metal(m, r, stops_=GOLD, base=.42):
    """gold (or any metal): the colour follows the way the surface looks"""
    q = where(m, int(r * 5) + 4)
    if q is None: return np.zeros((*m.shape, 3), F)
    if m[q].size < m.size * .8: C = np.zeros((*m.shape, 3), F); C[q] = metal(m[q], r, stops_, base); return C
    h = (blur(m, r * .4) * .5 + blur(m, r) * .5) * m; gy, gx = np.gradient(h); k = r * 2.1; n = np.stack([-gx * k, -gy * k, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); H = np.linspace(0, 1, m.shape[0], dtype=F)[:, None]; t = np.clip(base - (n[..., 0] * -.42 + n[..., 1] * -.62) * .62 + (H - .5) * .15, 0, 1); return U.ramp(stops_, t)

def logo(words, font="FredokaOne", size=120, fill=("#ffffff", "#ffd34a"), rims=((6, "#ffffff"), (14, "#2a1440")), depth=(12, "#1a0c2c"), lean=0.0, turn=0.0, wob=0.0, hop=0.0, r=.05, gloss=.7, mode="puff", tight=0.0, k=2.0, fills=None, arc=0.0):
    """a title as a picture. rims: from the inside out (width, colour), depth: thickness below, wob/hop: letters turn/jump, fills: one colour pair per letter, mode puff | flat | metal"""
    f = U.face(font, size * k); pad = int((max([w for w, _ in rims] + [0]) + (depth[0] if depth else 0) + size * .25) * k); xs = []; x = 0
    for i, c in enumerate(words): xs.append(x); x += f.getlength(words[:i + 1]) - f.getlength(words[:i]) + tight * k
    W, H = int(x + 2 * pad), int(size * k + 2 * pad); out = Art(W, H, 1.0)
    def letters(st, only=None):
        L = Image.new("L", (W, H))
        for i, c in enumerate(words):
            if c == " " or only is not None and i != only: continue
            q = Image.new("L", (int(size * k * 1.5 + 2 * pad), H)); ox = pad + size * k * .15; ImageDraw.Draw(q).text((ox, pad), c, font=f, fill=255, stroke_width=round(st * k)); t = (wob if i % 2 else -wob) if wob else 0; u = (i - (len(words) - 1) / 2) / max(1, len(words) - 1) * 2; t -= arc * 14 * u; q = q.rotate(t, Image.BICUBIC, center=(ox + (xs[i + 1] - xs[i] if i + 1 < len(words) else x - xs[i]) / 2, H / 2)) if t else q; dy = int(((hop if i % 2 else -hop) + arc * size * .22 * u * u) * k); at = (int(xs[i] + pad - ox), dy); z = Image.new("L", (W, H)); z.paste(q, at); L = ImageChops.lighter(L, z)
        return np.asarray(L, F) / 255
    big = letters(max([w for w, _ in rims] + [0]))
    if depth:
        d = big.copy()
        for j in range(1, int(depth[0] * k) + 1, 2): d = np.maximum(d, _move(big, 0, j))
        out.drop(d, 0, size * k * .03, size * k * .04, .35); out.put(d, [shift(depth[1], .12), depth[1]] if False else depth[1])
    for w, c in sorted(rims, key=lambda q: -q[0]): out.put(letters(w), c)
    for i in (range(len(words)) if fills else [None]):
        m = letters(0, i)
        if words[i or 0] == " " and fills: continue
        col = list(fills[i % len(fills)]) if fills else list(fill) if not isinstance(fill, str) else fill
        ys, xq = np.where(m.any(1))[0], np.where(m.any(0))[0]; g = int(size * k * r * 3) + 4; b = (max(0, ys[0] - g), ys[-1] + g, max(0, xq[0] - g), xq[-1] + g); q = m[b[0]:b[1], b[2]:b[3]]; t = Art(q.shape[1], q.shape[0], 1.0); t.A = out.A[b[0]:b[1], b[2]:b[3]].copy()   # only the letters, not the whole picture
        if mode == "metal": t.put(q, metal(q, size * k * r, col if len(col) > 3 else GOLD))
        elif mode == "puff": t.puff(q, col, size * k * r, 1.0, gloss)
        else: t.put(q, col)
        out.A[b[0]:b[1], b[2]:b[3]] = t.A
    im = out.image()
    if lean: q = lean * im.height; im = im.transform((int(im.width + abs(q)), im.height), Image.AFFINE, (1, lean, -max(q, 0) if False else -abs(q) if lean > 0 else 0, 0, 1, 0), Image.BICUBIC)
    if turn: im = im.rotate(turn, Image.BICUBIC, True)
    b = im.getbbox(); return im.crop(b)

# ------------------------------------------------------------------------------------------------ single things
def shape_of(im, color, a=1.0): q = Image.new("RGBA", im.size, tuple(int(v * 255) for v in rgb(color)) + (0,)); q.putalpha(im.getchannel("A").point(lambda v: int(v * a))); return q
def sticker(im, w=10, color="#ffffff", shadow=.35):
    """a white cut border round a picture, as on a paper sticker. w in pixels"""
    p = int(w * 2.6); A = np.zeros((im.height + 2 * p, im.width + 2 * p, 4), F); A[p:-p, p:-p] = np.asarray(im.convert("RGBA"), F) / 255; m = A[..., 3]; e = np.clip(blur(m, w * .8) * 6.0 - .22, 0, 1); o = Art(A.shape[1], A.shape[0], 1.0); o.drop(e, w * .35, w * .7, w * .7, shadow); o.put(e, color); o.put(m, A[..., :3]); return o.image()
def bubble(n=512, tone="#bfefff", film=.55):
    """a soap bubble: clear in the middle, rainbow on the border, window lights"""
    A = Art(n, n, 1.0); c = n / 2; R = n * .47; x, y = (A.X - c) / R, (A.Y - c) / R; r = np.hypot(x, y); a = np.arctan2(y, x); m = np.clip((1 - r) * R + .5, 0, 1); ir = np.stack([.5 + .5 * np.cos(6.283 * (a / 6.283 * 2 + r * 1.3 + d)) for d in (0, .33, .67)], -1).astype(F); C = ir * .45 + rgb(tone).astype(F) * .75; edge = np.clip((r - .60) / .40, 0, 1) ** 2.4; A.put(m, C, 1); A.A[..., 3] = m * (.10 + film * edge + .28 * np.exp(-((r - .965) / .020) ** 2))
    A.put(np.exp(-((r - .955) / .016) ** 2) * np.clip(.35 - y * .8 - x * .3, .15, 1) * m, "#ffffff", .9); hi = A.mask(lambda X, Y: np.exp(-((r - .80) / .055) ** 2) * np.clip(1 - np.abs(((a + 2.35 + 3.1416) % 6.2832) - 3.1416) / .46, 0, 1) ** .55 * 1.3); A.put(hi * m, "#ffffff", .92); lo = np.exp(-((r - .84) / .035) ** 2) * np.clip(1 - np.abs(((a - .95 + 3.1416) % 6.2832) - 3.1416) / .34, 0, 1) ** .6; A.put(lo * m, "#ffffff", .6); A.put(A.disc(c - R * .30, c - R * .74, R * .055), "#ffffff", .9); return A.image()
def jelly(w, h, color="#4fdc3a", k=2.0, r=.5):
    """a wet jelly button (or any soft body): w, h in units"""
    p = 22; A = Art(w + 2 * p, h + 2 * p, k); R = h * r; q = lambda g: (lambda X, Y: .5 - k * (np.hypot(np.maximum(np.abs(X - p - w / 2) - w / 2 + R, 0), np.maximum(np.abs(Y - p - h / 2) - h / 2 + R, 0)) + np.minimum(np.maximum(np.abs(X - p - w / 2) - w / 2 + R, np.abs(Y - p - h / 2) - h / 2 + R), 0) - R - g)); m, o = A.mask(q(0)), A.mask(q(5)); c = rgb(color); A.drop(o, 0, 9, 9, .38, "#10204a"); A.put(o, [shift(color, -.35), shift(color, -.68)]); A.puff(m, [np.clip(c * 1.08 + .10, 0, 1), c, shift(color, -.20)], h * .11, 1.0, .5)
    g = A.mask(lambda X, Y: np.clip((h * .40 - (Y - p) - 5 * np.sin((X - p) / w * 3.14159)) * k * .5, 0, 1)) * blur(A.mask(q(-h * .085)), 1.5 * k); A.put(g, ["#ffffff", "#ffffff"], .42); A.glow(A.light(p + w / 2, p + h * 1.02, w * .46, h * .52, 1.4) * m, "#ffffff", .42); [A.put(A.disc(p + w * x, p + h * y, h * z) * m, "#ffffff", .5) for x, y, z in ((.86, .66, .05), (.89, .52, .03), (.12, .70, .045))]; return A.image()
def burst(n=300, color="#ffd21e", edge="#141214", spikes=13, seed=3): g = np.random.default_rng(seed); A = Art(n, n, 1.0); L = lambda s: [(n / 2 + math.cos(i * math.pi / spikes) * n * s * (.47 if i % 2 == 0 else .35) * (1 + v), n / 2 + math.sin(i * math.pi / spikes) * n * s * (.47 if i % 2 == 0 else .35) * (1 + v)) for i, v in enumerate(g0)]; g0 = g.uniform(-.06, .05, 2 * spikes); a, b = A.mask(L(1.0)), A.mask(L(.88)); A.drop(a, n * .02, n * .03, 1, .5); A.put(a, edge); A.put(b, [shift(color, .3), color]); return A.image()
def bookmark(w, h, color, k=2.0):
    """a cloth ribbon with a swallow tail on the right"""
    A = Art(w + 16, h + 16, k); P = [(0, 4), (w, 4), (w - h * .30, 4 + h / 2), (w, 4 + h), (0, 4 + h)]; m = A.mask(P); A.drop(m, 3, 5, 4, .45); A.put(m, [shift(color, .16), color, shift(color, -.22)]); A.dark(m * (A.noise(3, 4, (9, 1)) - .3), .22); e = m * (1 - blur(m, 2.2 * k)) * 2; A.glow(np.clip(e, 0, 1), "#ffffff", .35)
    for y in (4 + h * .13, 4 + h * .87): A.put(A.mask(lambda X, Y, y=y: np.clip(1.1 - np.abs(Y - y), 0, 1) * ((X % 11) < 6.5)) * m, "#fff2c8", .75)
    A.dark(m * np.clip(1 - A.X / 34, 0, 1), .55); return A.image()
