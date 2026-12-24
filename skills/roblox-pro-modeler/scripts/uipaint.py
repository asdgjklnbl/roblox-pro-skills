"""The painter behind ui.py: boxes of any outline with fills, borders, lips, glows, textures and ornaments, and text in the fonts Roblox has.
Sizes are design units (the design screen is 1280x720), y goes DOWN. Everything returns RGBA pictures; `pad` is the space around a box for glow and shadow."""
import glob, json, math, os, re, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from paint import rgb, shift

F = np.float32
# ---------------------------------------------------------------- outlines
def points(shape, w, h, r=12, seed=0):
    """corner points of an outline. round circle plain | cut (all corners) notch (two corners) slant (leaning) hex (pointed ends) arrow ribbon plaque (hollow corners) pixel (steps) brush (rough) tag diamond"""
    r = min(r, w / 2, h / 2)
    if shape == "cut": return [(r, 0), (w - r, 0), (w, r), (w, h - r), (w - r, h), (r, h), (0, h - r), (0, r)]
    if shape == "notch": return [(r, 0), (w, 0), (w, h - r), (w - r, h), (0, h), (0, r)]
    if shape == "slant": return [(r, 0), (w, 0), (w - r, h), (0, h)]
    if shape == "slant2": return [(0, 0), (w - r, 0), (w, h), (r, h)]
    if shape == "wedge": return [(0, 0), (w, 0), (w - r, h), (0, h)]
    if shape == "wedge2": return [(0, 0), (w, 0), (w, h), (r, h)]
    if shape == "hex": q = min(h / 2, r); return [(q, 0), (w - q, 0), (w, h / 2), (w - q, h), (q, h), (0, h / 2)]
    if shape == "arrow": return [(0, 0), (w - r, 0), (w, h / 2), (w - r, h), (0, h), (r, h / 2)]
    if shape == "ribbon": return [(0, 0), (w, 0), (w - r, h / 2), (w, h), (0, h), (r, h / 2)]
    if shape == "tag": return [(r, 0), (w, 0), (w, h), (r, h), (0, h / 2)]
    if shape == "diamond": return [(w / 2, 0), (w, h / 2), (w / 2, h), (0, h / 2)]
    if shape == "pixel":
        s = max(2, r / 3); c = [(0, 3 * s), (s, 3 * s), (s, 2 * s), (2 * s, 2 * s), (2 * s, s), (3 * s, s), (3 * s, 0)]
        return c + [(w - x, y) for x, y in c[::-1]] + [(w - x, h - y) for x, y in c] + [(x, h - y) for x, y in c[::-1]]
    if shape == "plaque":
        a = np.radians(np.linspace(90, 0, 7)); c = [(r * math.cos(q), r * math.sin(q)) for q in a]
        return c + [(w - x, y) for x, y in c[::-1]] + [(w - x, h - y) for x, y in c] + [(x, h - y) for x, y in c[::-1]]
    if shape == "brush":  # one stroke of a wide dry brush: calm long sides, streaky ends
        g = np.random.default_rng(seed + int(w * 7 + h)); n = max(5, int(w / 60)); m = max(4, int(h / 7)); j = min(h * .07, 6); e = min(w * .16, h * .9, 70)
        ends = lambda q: [(e * (.10 + .30 * (i % 2) + .60 * g.random() ** 2.5), h * (i + .5 * g.random()) / m) for i in range(1, m)]
        return [(e * .5 + (w - e) * i / n, j * g.random()) for i in range(n + 1)] + [(w - x, y) for x, y in ends(0)] + [(w - e * .5 - (w - e) * i / n, h - j * g.random()) for i in range(n + 1)] + [(x, y) for x, y in ends(1)[::-1]]
    if shape == "circle": return None
    return None


def _grid(w, h, k, pad): W, H = int(round((w + 2 * pad) * k)), int(round((h + 2 * pad) * k)); x = (np.arange(W, dtype=F) + .5) / k - pad; y = (np.arange(H, dtype=F) + .5) / k - pad; return np.meshgrid(x, y)
def distance(shape, w, h, r, k, pad, seed=0, corners=None):
    """signed distance to the outline in design units: below 0 inside"""
    X, Y = _grid(w, h, k, pad); P = points(shape, w, h, r, seed)
    if shape == "circle": q = np.sqrt(((X - w / 2) / (w / 2)) ** 2 + ((Y - h / 2) / (h / 2)) ** 2); return (q - 1) * min(w, h) / 2
    if P is None:
        r = 0 if shape == "plain" else min(r, w / 2, h / 2); R = r
        if corners: a, b, c, d = [min(q, w / 2, h / 2) for q in corners]; R = np.where(Y < h / 2, np.where(X < w / 2, a, b), np.where(X < w / 2, d, c))
        qx, qy = np.abs(X - w / 2) - w / 2 + R, np.abs(Y - h / 2) - h / 2 + R
        return np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - R
    P = np.array(P, F); D = np.full(X.shape, 1e9, F); inside = np.zeros(X.shape, bool)
    for (ax, ay), (bx, by) in zip(P, np.roll(P, -1, 0)):
        ex, ey = bx - ax, by - ay; L = ex * ex + ey * ey
        if L < 1e-9: continue
        t = np.clip(((X - ax) * ex + (Y - ay) * ey) / L, 0, 1); D = np.minimum(D, (X - ax - t * ex) ** 2 + (Y - ay - t * ey) ** 2)
        if abs(ey) > 1e-9: inside ^= ((ay > Y) != (by > Y)) & (X < ex * (Y - ay) / ey + ax)
    return np.where(inside, -1, 1) * np.sqrt(D)


# ---------------------------------------------------------------- colours, textures
def stops(c):
    """"#hex" | [c1, c2, …] | [(t, c), …] -> [(t, rgb)]"""
    if isinstance(c, str) or (len(c) == 3 and not isinstance(c[0], (str, tuple, list, np.ndarray))): return [(0, rgb(c)), (1, rgb(c))]
    if isinstance(c[0], (tuple, list)) and len(c[0]) == 2 and not isinstance(c[0][0], str): return [(float(t), rgb(q)) for t, q in c]
    return [(i / (len(c) - 1), rgb(q)) for i, q in enumerate(c)]
def ramp(c, t): S = stops(c); x = [s[0] for s in S]; return np.stack([np.interp(t, x, [s[1][i] for s in S]) for i in range(3)], -1).astype(F)
def _along(X, Y, w, h, ang): a = math.radians(ang); u, v = X / w - .5, Y / h - .5; return np.clip((u * math.cos(a) + v * math.sin(a)) / (abs(math.cos(a)) + abs(math.sin(a))) + .5, 0, 1)
def _cloud(X, Y, size, seed=0, stretch=(1, 1)):
    g = np.random.default_rng(seed).random((64, 64)).astype(F); u, v = X / size / stretch[0] + 31, Y / size / stretch[1] + 17; i, j = np.floor(u).astype(int), np.floor(v).astype(int); a, b = u - i, v - j; a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b); q = lambda x, y: g[y % 64, x % 64]
    return (q(i, j) * (1 - a) + q(i + 1, j) * a) * (1 - b) + (q(i, j + 1) * (1 - a) + q(i + 1, j + 1) * a) * b
def texture(name, X, Y, w, h, d):
    """how much lighter (+) or darker (-) each point gets"""
    c = lambda s, n=0, st=(1, 1): _cloud(X, Y, s, n, st) - .5
    if name == "paper": return c(90) * .10 + c(7, 1) * .05 + c(2.2, 2) * .05 - np.clip(1 + d / 26, 0, 1) * .10
    if name == "stone": return c(60) * .16 + c(14, 1) * .16 + c(4, 2) * .12 - np.clip(1 + d / 30, 0, 1) * .14
    if name == "wood": return np.sin((Y + 9 * c(120, 3, (3, 1))) * .55) * .05 + c(5, 1, (16, 1)) * .22 - (np.abs((Y % 58) - 1) < 1.3) * .28
    if name == "carbon": a, b = (X // 5).astype(int), (Y // 5).astype(int); return np.where((a + b) % 2 == 0, (X % 5) / 5, (Y % 5) / 5) * .09 - .03
    if name == "dots": u, v = X % 26 - 13, Y % 26 - 13; o = (Y // 26).astype(int) % 2 * 13; u = (X + o) % 26 - 13; return np.clip(5.2 - np.hypot(u, v), 0, 1) * .07
    if name == "halftone": s = 11; u, v = (X + Y) * .7071, (X - Y) * .7071; R = np.hypot(u % s - s / 2, v % s - s / 2); return -np.clip((Y / h) * 1.3 * s * .52 - s * .16 - R, 0, 1) * .16
    if name == "stripes": return (np.floor((X + Y) / 22) % 2) * .06
    if name == "scan": return ((Y % 4) < 1.4) * -.10 + np.exp(-((Y / h - .22) / .06) ** 2) * .03
    if name == "scratch": q = _cloud(X + Y * .22, Y, 2.2, 5, (1, 40)); z = _cloud(X, Y, 46, 6); return (q > .90) * (z > .5) * -.35 + c(80) * .22 + c(9, 2) * .12 - np.clip(1 + d / 40, 0, 1) * .20
    if name == "stars":
        g = np.random.default_rng(9).random((64, 64, 3)).astype(F); i, j = (X // 34).astype(int) % 64, (Y // 34).astype(int) % 64; q = g[j, i]; r = np.hypot(X % 34 - 4 - 26 * q[..., 0], Y % 34 - 4 - 26 * q[..., 1]); z = q[..., 2]
        return np.clip(.4 + 1.5 * z ** 3 - r, 0, 1) * .9 + np.exp(-(r / 3.5) ** 2) * (z > .8) * .35 + np.clip(c(170, 3), 0, 1) * .35
    if name == "brushed": return c(3, 1, (30, 1)) * .16 + c(70, 2) * .06
    if name == "speed": q = _cloud(X + Y * .5, Y, 3.2, 4, (90, 1)); return np.clip((q - .72) * 3, 0, 1) * .14
    raise KeyError("unknown texture " + str(name))
TEXTURES = "paper stone wood carbon dots halftone stripes scan scratch stars brushed speed".split()


# ---------------------------------------------------------------- a box
def pad_of(s): sh = s.get("shadow") or (0, 0, 0); g = s.get("glow") or (0,); o = s.get("orn"); return math.ceil(max(abs(sh[0]) + sh[2], abs(sh[1]) + sh[2], g[0] * 1.6, 0) + (s.get("ow") or 0) + (s.get("lip") or 0) + (14 if o in ("filigree", "wings", "splat") else 3))
def box(s, k=1.0):
    """s: w h shape r corners | fill ang alpha fade | line lw | line2 lw2 gap | outer ow | lip lipc | gloss | top (light line) | glow (size, colour, how) | shadow (dx, dy, blur, colour, how) | inner (size, colour, how) | tex texhow | orn ornc | seed"""
    w, h, pad = s["w"], s["h"], pad_of(s); shape = s.get("shape", "round"); r = s.get("r", 0); X, Y = _grid(w, h, k, pad); lip = s.get("lip") or 0
    D = distance(shape, w, h, r, k, pad, s.get("seed", 0), s.get("corners")); A = np.zeros((*X.shape, 4), F); px = 1 / k
    cover = lambda d: np.clip(.5 - d * k, 0, 1)
    def move(d, dx, dy):
        i, j = int(round(dy * k)), int(round(dx * k)); o = np.full_like(d, 1e3); H, W = d.shape
        o[max(i, 0):H + min(i, 0), max(j, 0):W + min(j, 0)] = d[max(-i, 0):H + min(-i, 0), max(-j, 0):W + min(-j, 0)]; return o
    def over(c, m):
        if np.isscalar(m) and m == 0: return
        m = np.asarray(m, F)[..., None]; a = A[..., 3:]; c = np.asarray(c, F); q = m + a * (1 - m); A[..., :3] = np.where(q > 1e-6, (c * m + A[..., :3] * a * (1 - m)) / np.maximum(q, 1e-6), A[..., :3]); A[..., 3:] = q
    ow = s.get("ow") or 0; body = D if not lip else np.minimum.reduce([move(D, 0, q) for q in np.linspace(0, lip, max(2, int(lip * k / 2) + 1))])
    if s.get("shadow"): dx, dy, b, c, a = s["shadow"]; q = move(body, dx, dy) - ow; t = np.clip(.5 - q / max(b * 1.3, .5), 0, 1); over(rgb(c), t * t * (3 - 2 * t) * a)
    if s.get("glow"): g, c, a = s["glow"]; over(rgb(c), np.exp(-np.maximum(body - ow, 0) / g * 2.4) * np.clip(1.6 - np.maximum(body, 0) / g, 0, 1) * a)
    if ow: over(ramp(s["outer"], _along(X, Y, w, h, 90)), cover(body - ow))
    if lip: over(rgb(s.get("lipc", "#000000")), cover(body))
    alpha = s.get("alpha", 1.0)
    if s.get("fill") is not None:
        t = _along(X, Y, w, h, s.get("ang", 90)); C = ramp(s["fill"], t)
        if s.get("tex"): q = texture(s["tex"], X, Y, w, h, D)[..., None] * s.get("texhow", 1.0); C = np.clip(np.where(q > 0, C + (1 - C) * q, C * (1 + q)), 0, 1)
        if s.get("gloss"): q = np.clip(.5 - (Y - h * .46 + 3 * np.sin(X / w * math.pi)) * k, 0, 1) * np.clip((-D - 1.5) * k, 0, 1) * s["gloss"]; C = C + (1 - C) * (q * (1 - .45 * np.clip(Y / h / .46, 0, 1)))[..., None]
        if s.get("inner"): g, c, a = s["inner"]; q = (np.clip(1 + D / g, 0, 1) ** 1.8 * a)[..., None]; C = C * (1 - q) + rgb(c).astype(F) * q
        f = s.get("fade"); over(C, cover(D) * (alpha if not f else np.interp(_along(X, Y, w, h, f[0]), np.linspace(0, 1, len(f) - 1), f[1:]).astype(F) * alpha))
    lw = s.get("lw") or 0
    if s.get("top"): c, a = s["top"]; u = D + lw + 1.1; over(rgb(c), np.clip(cover(np.abs(u) - 1.1), 0, 1) * np.clip(1 - Y / (h * .5), 0, 1) * a)
    if lw: over(ramp(s["line"], _along(X, Y, w, h, s.get("lang", 62))), np.clip(cover(D) - cover(D + lw), 0, 1) * s.get("la", 1.0))
    if s.get("lw2"): u = D + lw + s.get("gap", 4); over(ramp(s.get("line2") or s["line"], _along(X, Y, w, h, 62)), np.clip(cover(u) - cover(u + s["lw2"]), 0, 1) * s.get("la2", .85))
    im = Image.fromarray((np.clip(A, 0, 1) * 255 + .5).astype(np.uint8), "RGBA")
    if s.get("orn"): im = ornament(im, s, k, pad)
    return im
def ornament(im, s, k, pad):
    """decoration on top of a box, drawn at 3x: filigree (gold corners) brackets rivets stitch gem ticks splat sparkles"""
    q = 3; w, h = s["w"], s["h"]; L = Image.new("RGBA", (im.width * q, im.height * q), (0, 0, 0, 0)); d = ImageDraw.Draw(L); m = k * q; at = lambda x, y: ((x + pad) * m, (y + pad) * m); C = stops(s.get("ornc") or s.get("line") or "#ffffff"); hx = lambda c, a=255: tuple(int(v * 255) for v in c) + (a,); c0, c1 = hx(C[0][1]), hx(C[-1][1]); mid = hx(C[len(C) // 2][1]); kind = s["orn"]
    four = [(0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)]; pen = lambda x: max(1, int(x * m))
    if kind == "filigree":
        e = min(w, h, 260) * .20
        for x, y, a, b in four:
            P = lambda u, v: at(x + a * u * e, y + b * v * e)
            def curl(p, col, width): d.line([P(*z) for z in p], fill=col, width=pen(width), joint="curve")
            for col, wd, off in ((hx(C[-1][1] * .45), 5.0, .02), (mid, 3.4, 0), (c0, 1.3, -.01)):
                t = np.linspace(0, 1, 26); curl([(-.10 + off + .02, 1.25 - 1.2 * z) if z < .8 else (-.08 + off + (z - .8) * .9, .29 - (z - .8) * 1.9) for z in t], col, wd); curl([(v, u) for u, v in [(-.10 + off + .02, 1.25 - 1.2 * z) if z < .8 else (-.08 + off + (z - .8) * .9, .29 - (z - .8) * 1.9) for z in t]], col, wd)
                for f in (0, 1):
                    sp = [(.30 + (.30 - .26 * z) * math.cos(3.4 + z * 6.6) + .22, .16 + off + (.20 - .17 * z) * math.sin(3.4 + z * 6.6) + .06) for z in t]; curl([(v, u) if f else (u, v) for u, v in sp], col, wd * .8)
            g = e * .17; c = (x + a * e * .02, y + b * e * .02); d.polygon([at(c[0], c[1] - g * 1.25), at(c[0] + g, c[1]), at(c[0], c[1] + g * 1.25), at(c[0] - g, c[1])], fill=mid, outline=hx(C[-1][1] * .4), width=pen(1.2)); z = g * .55; gem = s.get("gemc", "#c22a3c"); d.polygon([at(c[0], c[1] - z * 1.25), at(c[0] + z, c[1]), at(c[0], c[1] + z * 1.25), at(c[0] - z, c[1])], fill=hx(rgb(gem))); d.polygon([at(c[0], c[1] - z * 1.25), at(c[0] + z * .3, c[1] - z * .2), at(c[0] - z, c[1])], fill=hx(shift(gem, .45)))
    if kind == "brackets":
        e, o = min(w, h) * .16 if min(w, h) < 200 else 26, s.get("ornat", 0); wd = s.get("ornw", 3)
        for x, y, a, b in four: d.line([at(x + a * (o + e), y + b * o), at(x + a * o, y + b * o), at(x + a * o, y + b * (o + e))], fill=c0, width=pen(wd), joint="curve")
    if kind == "rivets":
        o, r = s.get("ornat", 14), s.get("ornw", 5); n = [(o, o), (w - o, o), (o, h - o), (w - o, h - o)] + ([(w / 2, o), (w / 2, h - o)] if w > 420 else [])
        for x, y in n: d.ellipse([*at(x - r - 1, y - r - .3), *at(x + r + 1, y + r + 2)], fill=(0, 0, 0, 150)); d.ellipse([*at(x - r, y - r), *at(x + r, y + r)], fill=hx(C[-1][1])); d.ellipse([*at(x - r * .8, y - r * .9), *at(x + r * .6, y + r * .5)], fill=c0)
    if kind == "stitch":
        o = s.get("ornat", 9); per = 15
        for a, b in (((o + 8, o), (w - o - 8, o)), ((o + 8, h - o), (w - o - 8, h - o)), ((o, o + 8), (o, h - o - 8)), ((w - o, o + 8), (w - o, h - o - 8))):
            n = max(1, int(math.dist(a, b) / per)); u = [((b[i] - a[i]) / n) for i in (0, 1)]
            for i in range(n): d.line([at(a[0] + u[0] * (i + .2), a[1] + u[1] * (i + .2)), at(a[0] + u[0] * (i + .8), a[1] + u[1] * (i + .8))], fill=c0, width=pen(2.2))
    if kind == "ticks":
        for i in range(1, int(w // 14)): z = 8 if i % 5 == 0 else 4; d.line([at(i * 14, h - 3), at(i * 14, h - 3 - z)], fill=c0[:3] + (120,), width=pen(1.2))
    if kind == "splat":
        g = np.random.default_rng(s.get("seed", 3)); R = min(w, h)
        for cx, cy, n in ((w * .985, h * .02, 26), (w * .02, h * .97, 18)):
            for _ in range(n): a = g.random() * 6.28; z = R * .20 * g.random() ** 2.2; r = R * .028 * (1 - g.random() ** .5) + 1; d.ellipse([*at(cx + math.cos(a) * z - r, cy + math.sin(a) * z - r), *at(cx + math.cos(a) * z + r, cy + math.sin(a) * z + r)], fill=c0)
    if kind == "sparkles":
        g = np.random.default_rng(5)
        for x, y, z in ((w * .02, h * .06, 13), (w * .975, h * .10, 9), (w * .985, h * .94, 14), (w * .03, h * .9, 8)): d.polygon([at(x + z * f * math.cos(a), y + z * f * math.sin(a)) for i, a in enumerate(np.linspace(0, 2 * math.pi, 9)[:-1]) for f in [(1 if i % 2 == 0 else .28)]], fill=c0)
    im.alpha_composite(L.resize(im.size, Image.LANCZOS)); return im
def rays(size, k, color, n=14, how=.55):
    """turning light behind a prize"""
    X, Y = _grid(size, size, k, 0); x, y = X / size * 2 - 1, Y / size * 2 - 1; r = np.hypot(x, y); a = np.arctan2(y, x) / (2 * math.pi) * n % 1; m = np.clip((.27 - np.abs(a - .5)) * r * size * k / n * 3, 0, 1); al = (m * np.clip(1 - r, 0, 1) ** .9 + np.exp(-(r / .33) ** 2) * .8) * how; C = np.broadcast_to(rgb(color).astype(F), (*r.shape, 3)); return Image.fromarray((np.dstack([C, np.clip(al, 0, 1)]) * 255).astype(np.uint8), "RGBA")
def sweep(im, part, pad, k, dark=("#05060a", .68)):
    """darkens the first `part` of a clockwise turn: the cooldown of a skill"""
    A = np.asarray(im).astype(F); h, w = A.shape[:2]; y, x = np.mgrid[:h, :w]; a = (np.arctan2(x - w / 2, h / 2 - y) / (2 * math.pi)) % 1; m = (a > 1 - part)[..., None] * dark[1]; A[..., :3] = A[..., :3] * (1 - m) + rgb(dark[0]) * 255 * m; return Image.fromarray(A.astype(np.uint8), "RGBA")


# ---------------------------------------------------------------- text
FONTS = {  # name in Enum.Font -> (family file of Roblox, weight, file, Google Fonts name for the web, fallback, wide: width of the text "HEALTH 12345Play now, gold" at size 100, used when the font file is not here)
    "FredokaOne": ("FredokaOne", "Regular", "FredokaOne-Regular.ttf", "Fredoka:wght@600", "system-ui", 1169), "LuckiestGuy": ("LuckiestGuy", "Regular", "LuckiestGuy-Regular.ttf", "Luckiest Guy", "Impact", 1339), "Bangers": ("Bangers", "Regular", "Bangers-Regular.ttf", "Bangers", "Impact", 949), "BuilderSans": ("BuilderSans", "Medium", "BuilderSans-Medium.otf", "Figtree:wght@500", "system-ui", 1040), "BuilderSansBold": ("BuilderSans", "Bold", "BuilderSans-Bold.otf", "Figtree:wght@700", "system-ui", 1089), "BuilderSansExtraBold": ("BuilderSans", "ExtraBold", "BuilderSans-ExtraBold.otf", "Figtree:wght@800", "system-ui", 1129),
    "Michroma": ("Michroma", "Regular", "Michroma-Regular.ttf", "Michroma", "Verdana", 1390), "Sarpanch": ("Sarpanch", "Bold", "Sarpanch-Bold.ttf", "Sarpanch:wght@700", "Verdana", 1060), "Jura": ("Jura", "Bold", "Jura-Regular.ttf", "Jura:wght@700", "Verdana", 1119), "Oswald": ("Oswald", "Bold", "Oswald-Bold.ttf", "Oswald:wght@700", "Impact", 760), "OswaldLight": ("Oswald", "Regular", "Oswald-Regular.ttf", "Oswald:wght@400", "Arial Narrow", 714), "GothamBlack": ("Montserrat", "Heavy", "Montserrat-Black.ttf", "Montserrat:wght@900", "Arial Black", 1289), "GothamBold": ("Montserrat", "Bold", "Montserrat-Bold.ttf", "Montserrat:wght@700", "Arial", 1243),
    "Merriweather": ("Merriweather", "Regular", "Merriweather-Regular.ttf", "Merriweather", "Georgia", 1173), "GrenzeGotisch": ("GrenzeGotisch", "Bold", "GrenzeGotisch-Bold.ttf", "Grenze Gotisch:wght@700", "Georgia", 760), "Garamond": ("Guru", "Regular", "Guru-Regular.otf", "EB Garamond:wght@600", "Georgia", 969), "Bodoni": ("AccanthisADFStd", "Regular", "AccanthisADFStd-Regular.otf", "Cormorant:wght@700", "Georgia", 1026), "Antique": ("RomanAntique", "Regular", "RomanAntique.otf", "Cinzel:wght@700", "Georgia", 817), "Fondamento": ("Fondamento", "Regular", "Fondamento-Regular.ttf", "Fondamento", "Georgia", 955), "Fantasy": ("Balthazar", "Regular", "Balthazar-Regular.ttf", "Balthazar", "Georgia", 1113),
    "SpecialElite": ("SpecialElite", "Regular", "SpecialElite-Regular.ttf", "Special Elite", "Courier New", 1432), "Creepster": ("Creepster", "Regular", "Creepster-Regular.ttf", "Creepster", "Impact", 885), "PatrickHand": ("PatrickHand", "Regular", "PatrickHand-Regular.ttf", "Patrick Hand", "Comic Sans MS", 750), "PermanentMarker": ("PermanentMarker", "Regular", "PermanentMarker-Regular.ttf", "Permanent Marker", "Comic Sans MS", 994), "Arcade": ("PressStart2P", "Regular", "PressStart2P-Regular.ttf", "Press Start 2P", "Courier New", 1432), "RobotoCondensed": ("RobotoCondensed", "Bold", "RobotoCondensed-Regular.ttf", "Roboto Condensed:wght@700", "Arial Narrow", 990), "Nunito": ("Nunito", "Bold", "Nunito-Regular.ttf", "Nunito:wght@800", "system-ui", 1009), "TitilliumWeb": ("TitilliumWeb", "Bold", "TitilliumWeb-Bold.ttf", "Titillium Web:wght@700", "system-ui", 850), "DenkOne": ("DenkOne", "Regular", "DenkOne-Regular.ttf", "Denk One", "system-ui", 976), "SciFi": ("Zekton", "Regular", "zekton_rg.ttf", "Oxanium:wght@600", "Verdana", 1106),
}
# where Roblox is not installed (Linux, a server): the same or the nearest open fonts, fetched once by `forge.py setup` from Google Fonts
OPEN = {"FredokaOne-Regular.ttf": "ofl/fredoka/Fredoka[wdth,wght].ttf", "LuckiestGuy-Regular.ttf": "apache/luckiestguy/LuckiestGuy-Regular.ttf", "Bangers-Regular.ttf": "ofl/bangers/Bangers-Regular.ttf", **dict.fromkeys(("BuilderSans-Medium.otf", "BuilderSans-Bold.otf", "BuilderSans-ExtraBold.otf"), "ofl/figtree/Figtree[wght].ttf"), "Michroma-Regular.ttf": "ofl/michroma/Michroma-Regular.ttf", "Sarpanch-Bold.ttf": "ofl/sarpanch/Sarpanch-Bold.ttf", "Jura-Regular.ttf": "ofl/jura/Jura[wght].ttf", **dict.fromkeys(("Oswald-Bold.ttf", "Oswald-Regular.ttf"), "ofl/oswald/Oswald[wght].ttf"), **dict.fromkeys(("Montserrat-Black.ttf", "Montserrat-Bold.ttf"), "ofl/montserrat/Montserrat[wght].ttf"),
    "Merriweather-Regular.ttf": "ofl/merriweather/Merriweather[opsz,wdth,wght].ttf", "GrenzeGotisch-Bold.ttf": "ofl/grenzegotisch/GrenzeGotisch[wght].ttf", "Guru-Regular.otf": "ofl/ebgaramond/EBGaramond[wght].ttf", "AccanthisADFStd-Regular.otf": "ofl/cormorant/Cormorant[wght].ttf", "RomanAntique.otf": "ofl/cinzel/Cinzel[wght].ttf", "Fondamento-Regular.ttf": "ofl/fondamento/Fondamento-Regular.ttf", "Balthazar-Regular.ttf": "ofl/balthazar/Balthazar-Regular.ttf", "SpecialElite-Regular.ttf": "apache/specialelite/SpecialElite-Regular.ttf", "Creepster-Regular.ttf": "ofl/creepster/Creepster-Regular.ttf", "PatrickHand-Regular.ttf": "ofl/patrickhand/PatrickHand-Regular.ttf", "PermanentMarker-Regular.ttf": "apache/permanentmarker/PermanentMarker-Regular.ttf",
    "PressStart2P-Regular.ttf": "ofl/pressstart2p/PressStart2P-Regular.ttf", "RobotoCondensed-Regular.ttf": "ofl/robotocondensed/RobotoCondensed[wght].ttf", "Nunito-Regular.ttf": "ofl/nunito/Nunito[wght].ttf", "TitilliumWeb-Bold.ttf": "ofl/titilliumweb/TitilliumWeb-Bold.ttf", "DenkOne-Regular.ttf": "ofl/denkone/DenkOne-Regular.ttf", "zekton_rg.ttf": "ofl/oxanium/Oxanium[wght].ttf", "NotoNaskhArabicUI-Regular.ttf": "ofl/notonaskharabicui/NotoNaskhArabicUI[wght].ttf"}
OWN = os.path.join(os.path.expanduser(os.environ.get("MODELER_HOME") or "~/.roblox-pro-modeler"), "fonts")
def _own(name): p = os.path.join(OWN, os.path.basename(OPEN.get(name, "?"))); return p if os.path.isfile(p) else None
def fetch_fonts(base=None):
    """only where Roblox's own fonts are missing: about 10 MB, open licences. -> how many are still missing"""
    import urllib.request, urllib.parse
    if _folders(): return 0
    os.makedirs(OWN, exist_ok=True); bad = 0; base = base or os.environ.get("MODELER_FONTS_URL") or "https://raw.githubusercontent.com/google/fonts/main/"
    for u in sorted(set(OPEN.values())):
        to = os.path.join(OWN, os.path.basename(u))
        if os.path.isfile(to): continue
        try:
            with urllib.request.urlopen(base + urllib.parse.quote(u), timeout=60) as r: b = r.read()
            if b[:4] not in (b"\0\1\0\0", b"OTTO", b"true"): raise ValueError("not a font")
            open(to + ".part", "wb").write(b); os.replace(to + ".part", to)
        except Exception as e: bad += 1; print(f"font not fetched: {os.path.basename(u)} ({e})")
    print(f"fonts: {len(set(OPEN.values())) - bad} ready in {OWN}"); return bad
def _folders():
    L = [os.environ.get("ROBLOX_FONTS", "")]; loc = os.environ.get("LOCALAPPDATA", "")
    L += sorted(glob.glob(os.path.join(loc, "Roblox", "Versions", "*", "content", "fonts")), reverse=True) + glob.glob("C:/Program Files (x86)/Roblox/Versions/*/content/fonts") + glob.glob("/Applications/RobloxStudio.app/Contents/Resources/content/fonts")
    return [q for q in L if q and os.path.isdir(q)]
_dirs, _made = None, {}
def _file(name):
    global _dirs
    if _dirs is None: _dirs = _folders()
    for q in _dirs:
        if os.path.exists(os.path.join(q, name)): return os.path.join(q, name)
def face(name, size):
    """font whose LINE HEIGHT is `size` px, as TextSize in Roblox"""
    key = (name, round(size * 4)); f = _made.get(key)
    if f: return f
    p = _file(FONTS[name][2]) if name in FONTS else _file("NotoNaskhArabicUI-Regular.ttf")
    if p is None:
        for q in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"):
            try: ImageFont.truetype(q, 20); p = q; break
            except OSError: pass
    own = _own(FONTS[name][2] if name in FONTS else "NotoNaskhArabicUI-Regular.ttf") if not (_file(FONTS[name][2]) if name in FONTS else p and "Naskh" in p) else None; heavy = int((FONTS[name][3].split("@") + ["400"])[1]) if name in FONTS else 400
    def make(s):
        if not own: return ImageFont.truetype(p, s) if p else ImageFont.load_default(s)
        q = ImageFont.truetype(own, s)
        try: q.set_variation_by_axes([heavy if (a["name"] in (b"Weight", "Weight")) else a["default"] for a in q.get_variation_axes()])      # one file holds all weights
        except (OSError, NotImplementedError): pass
        return q
    big = make(1000); a, b = big.getmetrics(); f = make(max(4, size * 1000 / (a + b))); f.em = 1000 / (a + b); f.real = bool(_file(FONTS[name][2])) if name in FONTS else True; f.squash = 1.0
    if not f.real: f.squash = FONTS[name][5] / 100 / (big.getlength("HEALTH 12345") + big.getlength("Play now, gold")) * (a + b) if name in FONTS else 1
    _made[key] = f; return f
def em(name): return face(name, 100).em
# Arabic for the picture only (Roblox and browsers join the letters themselves)
_AR = {"\u0621": "\ufe80", "\u0622": "\ufe81", "\u0623": "\ufe83", "\u0624": "\ufe85", "\u0625": "\ufe87", "\u0626": "\ufe89", "\u0627": "\ufe8d", "\u0628": "\ufe8f", "\u0629": "\ufe93", "\u062a": "\ufe95", "\u062b": "\ufe99", "\u062c": "\ufe9d", "\u062d": "\ufea1", "\u062e": "\ufea5", "\u062f": "\ufea9", "\u0630": "\ufeab", "\u0631": "\ufead", "\u0632": "\ufeaf", "\u0633": "\ufeb1", "\u0634": "\ufeb5", "\u0635": "\ufeb9", "\u0636": "\ufebd", "\u0637": "\ufec1", "\u0638": "\ufec5", "\u0639": "\ufec9", "\u063a": "\ufecd", "\u0641": "\ufed1", "\u0642": "\ufed5", "\u0643": "\ufed9", "\u0644": "\ufedd", "\u0645": "\ufee1", "\u0646": "\ufee5", "\u0647": "\ufee9", "\u0648": "\ufeed", "\u0649": "\ufeef", "\u064a": "\ufef1"}
_ALONE = set("\u0621"); _RIGHT = set("\u0622\u0623\u0624\u0625\u0627\u0629\u062f\u0630\u0631\u0632\u0648\u0649")
is_arabic = lambda s: any("\u0600" <= c <= "\u06ff" for c in s)
def arabic(s):
    s = re.sub("[\u064b-\u0652\u0640]", "", s); out = []; i = 0
    while i < len(s):
        c = s[i]
        if c not in _AR: out.append(c); i += 1; continue
        prev = i > 0 and s[i - 1] in _AR and s[i - 1] not in _RIGHT and s[i - 1] not in _ALONE
        if c == "\u0644" and i + 1 < len(s) and s[i + 1] in "\u0622\u0623\u0625\u0627": out.append(chr({"\u0622": 0xfef5, "\u0623": 0xfef7, "\u0625": 0xfef9, "\u0627": 0xfefb}[s[i + 1]] + prev)); i += 2; continue
        nxt = i + 1 < len(s) and s[i + 1] in _AR and s[i + 1] not in _ALONE and c not in _RIGHT and c not in _ALONE; b = ord(_AR[c]); out.append(chr(b if c in _ALONE else b + (1 if prev else 0) if c in _RIGHT else b + (3 if prev and nxt else 2 if nxt else 1 if prev else 0))); i += 1
    return "".join(q[::-1] if not re.match(r"[0-9A-Za-z.,:+%/x\-]+$", q) else q for q in re.split(r"([0-9A-Za-z][0-9A-Za-z.,:+%/\-]*)", "".join(out))[::-1])
def _pick(s, font): return ("arabic", arabic(s)) if is_arabic(s) else (font, s)
def width(s, font, size): f, s = _pick(s, font); q = face(f, max(size, 20)); return q.getlength(s) * q.squash * size / max(size, 20)
def wrap(s, font, size, w):
    out = []
    for line in s.split("\n"):
        cur = ""
        for word in line.split(" "):
            t = (cur + " " + word).strip()
            if cur and width(t, font, size) > w: out.append(cur); cur = word
            else: cur = t
        out.append(cur)
    return out
def fit(s, font, size, w, h, low=.6):
    """largest size (down to low*size) where the words fit into w x h"""
    q = size
    while q > size * low:
        L = wrap(s, font, q, w)
        if len(L) * q <= h * 1.04 and max(width(x, font, q) for x in L) <= w: break
        q -= max(.5, size * .03)
    return q
def words(s, k=1.0):
    """s: text font size w h color(or list: top to bottom) stroke sw al(l c r) va(t c b) drop(dx, dy, colour, how) wrap turn"""
    w, h, size, font = s["w"], s["h"], s["size"], s["font"]; pad = math.ceil(size * .35 + (s.get("sw") or 0) + 4); im = Image.new("RGBA", (max(1, int(round((w + 2 * pad) * k))), max(1, int(round((h + 2 * pad) * k)))), (0, 0, 0, 0)); L = wrap(s["text"], font, size, w) if s.get("wrap") else s["text"].split("\n"); H = len(L) * size; y = {"t": 0, "c": (h - H) / 2, "b": h - H}[s.get("va", "c")]
    fill = Image.new("L", im.size, 0); edge = Image.new("L", im.size, 0); df, de = ImageDraw.Draw(fill), ImageDraw.Draw(edge); sw = (s.get("sw") or 0) * k
    for line in L:
        f, t = _pick(line, font); q = face(f, size * k); W = q.getlength(t) * q.squash; al = s.get("al", "l"); x = pad * k + {"l": 0, "c": (w * k - W) / 2, "r": w * k - W}[al]; Y = (pad + y) * k
        if q.squash != 1: t2 = Image.new("L", (int(q.getlength(t)) + 8, int(size * k * 1.3) + 4)); ImageDraw.Draw(t2).text((2, 0), t, fill=255, font=q); t2 = t2.resize((max(1, int(t2.width * q.squash)), t2.height)); fill.paste(t2, (int(x), int(Y)), t2); edge.paste(t2, (int(x), int(Y)), t2)
        else:
            df.text((x, Y), t, fill=255, font=q)
            if sw: de.text((x, Y), t, fill=255, font=q, stroke_width=max(1, int(round(sw))))
        y += size
    def lay(mask, c, how=1.0, at=(0, 0)):
        if isinstance(c, (list, tuple)) and isinstance(c[0], (str, tuple, list)): t = np.clip((np.arange(im.height) / k - pad - (h - H) / 2) / max(H, 1), 0, 1); C = np.broadcast_to(ramp(c, t)[:, None], (im.height, im.width, 3))
        else: C = np.broadcast_to(rgb(c).astype(F), (im.height, im.width, 3))
        m = np.asarray(mask, F) / 255 * how; m = np.roll(m, (int(round(at[1] * k)), int(round(at[0] * k))), (0, 1)); im.alpha_composite(Image.fromarray((np.dstack([C, m]) * 255).astype(np.uint8), "RGBA"))
    if s.get("drop"): dx, dy, c, a = s["drop"][:4]; lay(edge if sw else fill, c, a, (dx, dy))
    if s.get("glow"): g, c, a = s["glow"]; lay(Image.fromarray(np.clip(np.asarray(fill.filter(ImageFilter.GaussianBlur(g * k)), F) * 1.7, 0, 255).astype(np.uint8)), c, a)
    if sw: lay(edge, s["stroke"])
    lay(fill, s["color"]); return im, pad
