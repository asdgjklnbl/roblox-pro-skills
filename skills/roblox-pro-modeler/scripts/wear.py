"""Clothes. Outfit = classic shirt and trousers: the garment is painted on the body in 3D (so sleeves, sides and back fit together), then written into the 585x559 pictures Roblox uses.
Gear in gear.py = solid clothes: armour, hats, capes.

Body space of the painter (R6, studs): torso x -1..1, y -1..1; arms x 1..2 and -2..-1, y -1..1; legs y -3..-1. Front is -Z. +X is the character's RIGHT hand."""
import math
import numpy as np
from PIL import Image
from shapes import _a, noise, box
import paint as p
from paint import Spot, rgb, mix, step, shift
import body, render

W, H, PX = 585, 559, 64
_ARM = {"R": dict(F=(217, 355), R=(151, 355), B=(85, 355), L=(19, 355), U=(217, 289), D=(217, 485)), "L": dict(F=(308, 355), L=(374, 355), B=(440, 355), R=(506, 355), U=(308, 289), D=(308, 485))}
_TORSO = dict(F=(231, 74), R=(165, 74), L=(361, 74), B=(427, 74), U=(231, 8), D=(231, 204))
_AX = {"F": ((-1, 0, 0), (0, -1, 0), (0, 0, -1)), "B": ((1, 0, 0), (0, -1, 0), (0, 0, 1)), "R": ((0, 0, -1), (0, -1, 0), (1, 0, 0)), "L": ((0, 0, 1), (0, -1, 0), (-1, 0, 0)), "U": ((-1, 0, 0), (0, 0, -1), (0, 1, 0)), "D": ((-1, 0, 0), (0, 0, 1), (0, -1, 0))}      # picture right, picture down, outward
PLACES = {"torso": (_TORSO, (0, 0, 0), (2, 2, 1)), "armR": (_ARM["R"], (1.5, 0, 0), (1, 2, 1)), "armL": (_ARM["L"], (-1.5, 0, 0), (1, 2, 1)), "legR": (_ARM["R"], (.5, -2, 0), (1, 2, 1)), "legL": (_ARM["L"], (-.5, -2, 0), (1, 2, 1))}


def _in(k, part):
    """which points belong to a limb: arm = both arms, armR = one"""
    c = k.setdefault("in", {})
    if part not in c: c[part] = np.char.startswith(k["part"], part)
    return c[part]


class Outfit:
    """o = Outfit("ninja"); o.trousers(...); o.top(...); o.belt(...); o.save("out/ninja").  Later calls lie on top. Nothing painted = skin."""
    def __init__(s, name="outfit", fine=1, seed=1):
        s.name, s.fine, s.seed = name, fine, seed; s.sheets = {}
        for sheet, parts in (("shirt", ("torso", "armR", "armL")), ("pants", ("torso", "legR", "legL"))):
            P, N, part, at, u = [], [], [], [], []
            for n in parts:
                faces, c, size = PLACES[n]
                for f, (x0, y0) in faces.items():
                    r, dn, o = (_a(a) for a in _AX[f]); w, h = abs(r @ size), abs(dn @ size); nw, nh = int(w * PX * fine), int(h * PX * fine); a, b = (np.arange(nw) + .5) / nw - .5, (np.arange(nh) + .5) / nh - .5; A, B = np.meshgrid(a, b); A, B = A.ravel(), B.ravel(); P.append(_a(c) + o * abs(o @ size) / 2 + A[:, None] * w * r + B[:, None] * h * dn); N.append(np.repeat(o[None], len(A), 0)); part += [n] * len(A); at.append((y0 * fine + np.repeat(np.arange(nh), nw)) * W * fine + x0 * fine + np.tile(np.arange(nw), nh)); u.append(np.stack([A * 2, B * 2], 1))
            P, N, at, u = np.vstack(P), np.vstack(N), np.concatenate(at), np.vstack(u); s.sheets[sheet] = dict(P=P, N=N, part=np.array(part), at=at, u=u, rgb=np.zeros((len(P), 3)), a=np.zeros(len(P)), deep=np.zeros(len(P)))
        for n, k in s.sheets.items(): k["fold"] = s._folds(k); k["ao"] = s._ao(k)
    # ---------------------------------------------------------------- the light a painter would add
    def _ao(s, k):
        P, N, q = k["P"], k["N"], k["part"]; o = np.ones(len(P)); arm = (q == "armR") | (q == "armL"); leg = (q == "legR") | (q == "legL"); inner = arm & (N[:, 0] * np.sign(P[:, 0]) < -.5) | leg & (N[:, 0] * np.sign(P[:, 0]) < -.5); side = (q == "torso") & (np.abs(N[:, 0]) > .5)
        o -= .30 * inner + .26 * side * step(P[:, 1], -.9, .9) + .5 * (N[:, 1] < -.5); o -= .20 * (q == "torso") * step(np.abs(P[:, 0]), .72, 1.0) * (np.abs(N[:, 2]) > .5) * step(P[:, 1], -.6, .8); o -= .20 * leg * step(P[:, 1], -1.35, -1.0); vert = np.abs(N[:, 1]) < .5; o -= .16 * vert * np.clip(np.abs(k["u"][:, 0]) - .45, 0, 1) ** 1.4 / .43; return o.clip(.15, 1)
    def _folds(s, k):
        """where cloth bunches: armpits, elbows, waist, knees, ankles. + = ridge in the light, - = valley"""
        P, N, q = k["P"], k["N"], k["part"]; o = np.zeros(len(P)); g = np.random.default_rng(s.seed)
        def ridge(d, w): x = d / w; return np.exp(-x * x) - .85 * np.exp(-((x - 1.5) ** 2))
        for n in np.unique(q):
            m = q == n; c = _a(PLACES[n][1]); X = P[m] - c; th = np.arctan2(X[:, 2], X[:, 0] * (1 if c[0] >= 0 else -1)); y = X[:, 1]; h = np.zeros(m.sum())
            if n != "torso":
                spots = [(.55, .10, 4), (.02, .15, 6), (-.50, .11, 3)] if "arm" in n else [(.82, .10, 4), (-.02, .16, 6), (-.72, .10, 5)]
                for yc, sp, cnt in spots:
                    for i in range(cnt): a0, y0, sl, w = g.uniform(-3.1, 3.1), yc + g.normal() * sp, g.uniform(-.16, .16), g.uniform(.030, .060); da = (th - a0 + math.pi) % (2 * math.pi) - math.pi; h += ridge(y - y0 - sl * da - .05 * da * da, w) * np.exp(-(da / g.uniform(.5, 1.0)) ** 2) * g.uniform(.5, 1)
            else:
                sx = np.abs(X[:, 0]); face = np.abs(N[m][:, 2]) > .5; off = np.sign(X[:, 0]) * .05 + (N[m][:, 2] > 0) * .13
                for i in range(4): x0, y0, sl, w = .98 - .02 * i, .60 - .17 * i, g.uniform(.25, .8), g.uniform(.035, .06); t = x0 - sx; h += ridge(y - (y0 + off * .5) + sl * t - .25 * t * t, w) * np.exp(-(t / (.50 - .05 * i)) ** 2) * face * g.uniform(.5, .9)
                for i in range(5): x0, y0, sl, w = g.uniform(-.9, .9), g.uniform(-.88, -.45), g.uniform(-.25, .25), g.uniform(.035, .06); d = X[:, 0] - x0; h += ridge(y - y0 - sl * d, w) * np.exp(-(d / .38) ** 2) * face * g.uniform(.4, .8)
                h += ~face * ridge((y + .55 + .3 * X[:, 2]) , .06) * .6
            o[m] = h
        return o.clip(-1.3, 1.3)
    # ---------------------------------------------------------------- one layer
    def put(s, sheet, d, paint, folds=.5, lift=.03, hem=.0, hem_color=None, stitch=None, soft=1.0):
        """paints where d > 0. d(k) = distance in studs to the border of the garment (inside +), k has P, N, part, u.
        folds 0..1; lift = how thick the layer looks (its shadow on what lies below); hem = width of a sewn border; stitch = colour of a thread line"""
        k = s.sheets[sheet]; D = np.broadcast_to(_a(d(k) if callable(d) else d), len(k["P"])); a = np.clip(D * PX * 1.2 + .5, 0, 1)
        if lift: sh = np.exp(-np.clip(-D, 0, 9) / (lift * 1.6)) * (D <= 0) * .55 * (k["a"] > 0); k["rgb"] *= (1 - sh)[:, None]
        q = np.flatnonzero(a > 0)
        if not len(q): return s
        P, N = k["P"][q], k["N"][q]; f = k["fold"][q] * folds; e = np.where(D[q] < 5, D[q], 9); sp = Spot(P, P, N, np.clip(k["ao"][q] - np.clip(-f, 0, 1) * .22, 0, 1), e, np.full(len(q), 9.0), (_a([-2, -3, -.5]) if sheet == "pants" else _a([-2, -1, -.5]), _a([2, -1, .5]) if sheet == "pants" else _a([2, 1, .5])), s.seed); paint.apply(sp); c = sp.color * (1 + np.clip(-f, 0, 2) * -.34)[:, None]; c = c + (1 - c) * (np.clip(f, 0, 1.2) * .15)[:, None]
        if hem: m = (D[q] < hem).astype(float); line = np.exp(-((D[q] - hem) / .012) ** 2); c = mix(c, np.broadcast_to(rgb(hem_color), c.shape), m) if hem_color is not None else c * (1 + .05 * m)[:, None]; c = c * (1 - .35 * line)[:, None]
        if stitch is not None: t = (P @ _a([1, 1, 1]) / .055) % 1; m = (np.abs(D[q] - (hem or .05) * .62) < .008) & (t < .6); c[m] = rgb(stitch)
        c = c * (1 - .28 * np.exp(-(D[q] / .014) ** 2) * (lift > 0))[:, None]; A = a[q][:, None] * (1 - paint.clear); k["rgb"][q] = k["rgb"][q] * (1 - A) + c * A if True else c; k["rgb"][q] = np.where((k["a"][q] <= 0)[:, None], c, k["rgb"][q]); k["a"][q] = np.maximum(k["a"][q], a[q]); return s
    # ---------------------------------------------------------------- shapes on the body (distances)
    @staticmethod
    def neckline(k, kind="round", size=1.0):
        P, N = k["P"], k["N"]; x, y = np.abs(P[:, 0]), P[:, 1]; front = N[:, 2] < -.5; r = .34 * size
        if kind == "high": return np.full(len(P), 9.0)
        deep = {"round": .30, "v": .72, "boat": .16, "deep": 1.05}[kind] * size; wide = {"round": .36, "v": .34, "boat": .55, "deep": .40}[kind] * size
        f = ((y - 1) / deep + 1 - x / wide) if kind in ("v", "deep") else 1 - np.sqrt((x / wide) ** 2 + ((1 - y) / deep) ** 2); f = -f * min(deep, wide) * (.75 if kind in ("v", "deep") else 1); b = (np.sqrt((x / wide) ** 2 + ((1 - y) / .13) ** 2) - 1) * .13; up = np.hypot(P[:, 0], P[:, 2] * 1.3) - wide; return np.where(N[:, 1] > .5, up, np.where(front, f, np.where(N[:, 2] > .5, b, 9.0)))
    def _torso(s, k, neck, neck_size, bottom, sleeve):
        t = k["part"] == "torso"; y = k["P"][:, 1]; arm = ~t; c = 1 - 2 * sleeve; d = np.where(t, np.minimum(s.neckline(k, neck, neck_size), np.where(k["N"][:, 1] < -.5, 9 if bottom >= 1 else -1, y - (1 - 2 * bottom) if bottom < 1 else 9.0)), np.where(k["N"][:, 1] < -.5, 9.0 if sleeve >= 1 else -1.0, y - c if sleeve < 1 else 9.0) if sleeve > 0 else -1.0); return d
    # ---------------------------------------------------------------- garments
    def top(s, paint=None, sleeves=.35, neck="round", neck_size=1.0, length=1.0, folds=.55, hem=.07, trim=None, stitch=None, tuck=False):
        """T-shirt, jumper, tunic. sleeves 0..1 = how much of the arm; length .5 = a crop top; trim = colour of the borders"""
        pt = paint or p.cloth("#c9ccd2"); s.put("shirt", lambda k: s._torso(k, neck, neck_size, length, sleeves), pt, folds, .04, hem, trim, stitch); return s
    def jacket(s, paint=None, lining=None, open=.32, sleeves=.87, length=1.0, collar=None, folds=.6, cuff=.14, trim=None, stitch=None, zip=None, flare=.25):
        """an open or closed jacket. open = half width of the gap at the hem in studs (0 = closed), collar = paint of the collar"""
        pt = paint or p.leather("#3a2c26"); cx = lambda k: np.abs(k["P"][:, 0])
        def d(k): t = s._torso(k, "round", .9, length, sleeves); gap = open * (1 - flare * step(k["P"][:, 1], -1, 1)); f = (k["part"] == "torso") & (k["N"][:, 2] < -.5); return np.where(f, np.minimum(t, cx(k) - gap), np.where((k["part"] == "torso") & (k["N"][:, 1] > .5) & (k["P"][:, 2] < 0) & (open > 0), np.minimum(t, cx(k) - gap * .8), t))
        s.put("shirt", d, pt, folds, .06, .05, trim, stitch)
        if sleeves > .6 and cuff: s.put("shirt", lambda k: np.where((k["part"] != "torso") & (np.abs(k["N"][:, 1]) < .5), cuff / 2 - np.abs(k["P"][:, 1] - (1 - 2 * sleeves) - cuff / 2 - .02), -1), pt.tint(shift(pt.color, -.25)), 0, .02, 0, None, stitch)
        if collar is not None or open > 0:
            c = collar or pt.tint(shift(pt.color, .10)); s.put("shirt", lambda k: np.where((k["part"] == "torso") & (k["N"][:, 2] < -.5), np.minimum.reduce([cx(k) - (.10 + .22 * (1 - k["P"][:, 1])) * (1 if open else .5), .50 - .42 * (1 - k["P"][:, 1]) / 1.0 - cx(k) + .08, k["P"][:, 1] - .05]), np.where((k["part"] == "torso") & (k["N"][:, 2] > .5), np.minimum(k["P"][:, 1] - .82, .62 - cx(k)), -1)), c, .1, .05, 0, None, stitch)
        if zip is not None: s.put("shirt", lambda k: np.where((k["part"] == "torso") & (k["N"][:, 2] < -.5) & (k["P"][:, 1] < .7), .022 - np.abs(cx(k) - (open * (1 - flare * step(k["P"][:, 1], -1, 1)) + .01 if open else 0)), -1), p.steel(zip).add(p.bands("#30333a", .02, .02, "y")), 0, .015)
        return s
    def trousers(s, paint=None, length=1.0, folds=.6, waist=.16, hem=.06, stitch=None, seam=True, trim=None):
        """length 1 = to the ankle, .4 = shorts. waist = height of the waistband on the torso in studs"""
        pt = paint or p.denim(); s.put("pants", lambda k: np.where(k["part"] == "torso", np.where(k["N"][:, 1] < -.5, 9, np.where(k["N"][:, 1] > .5, -1, waist * 2 - 1 - k["P"][:, 1])), np.where(k["N"][:, 1] < -.5, 9.0 if length >= 1 else -1.0, 9.0 if length >= 1 else k["P"][:, 1] + 1 + 2 * length)), pt, folds, .04, hem if length < 1 else 0, trim, stitch)
        if seam: s.put("pants", lambda k: np.where((k["part"] != "torso") & (np.abs(k["N"][:, 0]) > .5) & (np.abs(k["N"][:, 1]) < .5) & (k["P"][:, 1] > -1 - 2 * length), .010 - np.abs(k["P"][:, 2]), -1), pt.tint(shift(pt.color, -.45)), 0, 0)
        return s
    def shoes(s, paint=None, height=.30, sole="#e9e6df", sole_height=.09, laces=None, toe=None):
        pt = paint or p.leather("#2b2522"); leg = lambda k: k["part"] != "torso"; s.put("pants", lambda k: np.where(leg(k), np.where(k["N"][:, 1] < -.5, 9, np.where(k["N"][:, 1] > .5, -1, height * 2 - 3 - k["P"][:, 1])), -1), pt, .25, .05, .05)
        if toe is not None: s.put("pants", lambda k: np.where(leg(k) & (k["N"][:, 2] < -.5), .30 - np.hypot(k["P"][:, 0] - np.sign(k["P"][:, 0]) * .5, (k["P"][:, 1] + 2.98) * 1.1), -1), toe, 0, .02)
        if laces is not None: s.put("pants", lambda k: np.where(leg(k) & (k["N"][:, 2] < -.5) & (k["P"][:, 1] > -2.70) & (k["P"][:, 1] < height * 2 - 3.05), np.minimum(.17 - np.abs(np.abs(k["P"][:, 0]) - .5), .016 - np.minimum(*[np.abs((k["P"][:, 1] + q * (np.abs(k["P"][:, 0]) - .5) * .5) % .11 - .055) for q in (1, -1)])), -1), p.plain(laces), 0, .02)
        if sole: s.put("pants", lambda k: np.where(leg(k), np.where(k["N"][:, 1] < -.5, 9, sole_height * 2 - 3 - k["P"][:, 1]), -1), p.plain(sole, .8), 0, .03)
        return s
    def gloves(s, paint=None, height=.22, fingers=True, cuff=None):
        pt = paint or p.leather("#2b2522"); arm = lambda k: k["part"] != "torso"; lo = -1 if fingers else -.82; s.put("shirt", lambda k: np.where(arm(k), np.where(k["N"][:, 1] < -.5, 9 if fingers else -1, np.where(k["N"][:, 1] > .5, -1, np.minimum(height * 2 - 1 - k["P"][:, 1], 9 if fingers else k["P"][:, 1] - lo))), -1), pt, .2, .05, .05)
        if cuff is not None: s.put("shirt", lambda k: np.where(arm(k) & (np.abs(k["N"][:, 1]) < .5), .055 - np.abs(k["P"][:, 1] - (height * 2 - 1.05)), -1), cuff, 0, .03)
        return s
    def belt(s, paint=None, y=-.80, height=.17, buckle=None, on="shirt"):
        pt = paint or p.leather("#4a2f1d"); s.put(on, lambda k: np.where((k["part"] == "torso") & (np.abs(k["N"][:, 1]) < .5), height / 2 - np.abs(k["P"][:, 1] - y), -1), pt, 0, .05, 0, None, shift(pt.color, .45))
        if buckle is not None: s.put(on, lambda k: np.where((k["part"] == "torso") & (k["N"][:, 2] < -.5), np.minimum(.15 - np.abs(k["P"][:, 0]), height * .72 - np.abs(k["P"][:, 1] - y)), -1), buckle, 0, .04); s.put(on, lambda k: np.where((k["part"] == "torso") & (k["N"][:, 2] < -.5), np.minimum(.085 - np.abs(k["P"][:, 0]), height * .40 - np.abs(k["P"][:, 1] - y)), -1), pt.tint(shift(pt.color, -.4)), 0, 0)
        return s
    def buttons(s, color="#e8d9b0", x=0.0, frm=.62, to=-.62, n=5, size=.045):
        ys = np.linspace(frm, to, n); s.put("shirt", lambda k: np.where((k["part"] == "torso") & (k["N"][:, 2] < -.5), size - np.hypot(k["P"][:, 0] - x, np.abs(k["P"][:, 1][:, None] - ys[None]).min(1)), -1), p.plain(color, .4), 0, .03); return s
    def pocket(s, paint, x=.5, y=-.45, w=.42, h=.34, flap=True, on="shirt", part="torso", side="front", stitch="#d8c9a0"):
        """x is the character's right. side: front, back, out (outer side of a limb: x is then along Z)"""
        nz = {"front": lambda k: k["N"][:, 2] < -.5, "back": lambda k: k["N"][:, 2] > .5, "out": lambda k: k["N"][:, 0] * np.sign(k["P"][:, 0]) > .5}[side]; ux = (lambda k: k["P"][:, 2]) if side == "out" else (lambda k: k["P"][:, 0]); inp = lambda k: _in(k, part)
        s.put(on, lambda k: np.where(inp(k) & nz(k), np.minimum(w / 2 - np.abs(ux(k) - x), h / 2 - np.abs(k["P"][:, 1] - y)), -1), paint, .1, .03, 0, None, stitch)
        if flap: s.put(on, lambda k: np.where(inp(k) & nz(k), np.minimum(w / 2 + .015 - np.abs(ux(k) - x), .06 - np.abs(k["P"][:, 1] - y - h / 2 + .04)), -1), paint.tint(shift(paint.color, .12)), 0, .035)
        return s
    def band(s, paint, part="arm", y=.3, height=.12, on=None, only=None):
        """a ring round the limbs or the torso. part: arm, armR, leg, legL, torso; y in body space"""
        on = on or ("pants" if part.startswith("leg") else "shirt"); s.put(on, lambda k: np.where(_in(k, part) & (np.abs(k["N"][:, 1]) < .5), height / 2 - np.abs(k["P"][:, 1] - y), -1), paint, 0, .03); return s
    def stripe(s, paint, part="arm", width=.12, frm=1.0, to=-1.0):
        """a stripe down the outer side of the limbs (sports clothes)"""
        s.put("pants" if part.startswith("leg") else "shirt", lambda k: np.where(_in(k, part) & (k["N"][:, 0] * np.sign(k["P"][:, 0]) > .5) & (k["P"][:, 1] < frm) & (k["P"][:, 1] > to), width / 2 - np.abs(k["P"][:, 2]), -1), paint, .3, 0); return s
    def sash(s, paint, width=.26, right=True):
        """a strap from one shoulder to the other hip, front and back"""
        q = 1 if right else -1; s.put("shirt", lambda k: np.where((k["part"] == "torso") & (np.abs(k["N"][:, 2]) > .5), width / 2 - np.abs(k["P"][:, 0] * q - k["P"][:, 1]) * .7071, np.where((k["part"] == "torso") & (np.abs(k["N"][:, 1]) > .5), width / 2 - np.abs(k["P"][:, 0] * q - np.sign(k["N"][:, 1])) * .8 - .02, -1)), paint, .2, .05, 0, None, shift(paint.color, .4)); return s
    def wrap(s, paint, edge=None):
        """a robe front (gi, kimono): the character's left side lies over the right"""
        s.put("shirt", lambda k: np.where((k["part"] == "torso") & (k["N"][:, 2] < -.5), np.minimum(.075 - np.abs((k["P"][:, 0] + .34 - (k["P"][:, 1] - .92) * -.62) * .85 - .05), .98 - k["P"][:, 1] + .02), -1) * 1.0, edge or paint.tint(shift(paint.color, -.55)), 0, .05); s.put("shirt", lambda k: np.where((k["part"] == "torso") & (k["N"][:, 2] < -.5) & (k["P"][:, 1] > .24), .075 - np.abs((k["P"][:, 0] - .34 + (k["P"][:, 1] - .92) * -.62) * .85 + .05), -1), edge or paint.tint(shift(paint.color, -.55)), 0, .05); return s
    def emblem(s, picture, x=0.0, y=.25, size=.8, side="front", on="shirt", part="torso", glow=0):
        """a picture (path, PIL image or a 2D Shape with colour) printed on the cloth; the folds and shadows stay visible"""
        im = picture if isinstance(picture, Image.Image) else Image.open(picture); A = _a(np.asarray(im.convert("RGBA"))) / 255; k = s.sheets[on]; sg = -1 if side == "front" else 1; q = _in(k, part) & (k["N"][:, 2] * sg > .5); w = size * A.shape[1] / A.shape[0]; u = (k["P"][:, 0] - x) * sg / w + .5; v = .5 + (k["P"][:, 1] - y) / size; q = np.flatnonzero(q & (u > 0) & (u < 1) & (v > 0) & (v < 1)); c = render.sample(A, np.stack([u[q], v[q]], 1)); a = c[:, 3:]; light = np.clip(1 + k["fold"][q] * .15 - (1 - k["ao"][q]) * .6, .4, 1.2)[:, None]; k["rgb"][q] = k["rgb"][q] * (1 - a) + (c[:, :3] * light).clip(0, 1) * a; k["a"][q] = np.maximum(k["a"][q], a[:, 0]); return s
    # ---------------------------------------------------------------- results
    def image(s, sheet="shirt"):
        k = s.sheets[sheet]; f = s.fine; A = np.zeros((H * f * W * f, 4)); A[k["at"], :3] = k["rgb"] * k["a"][:, None]; A[k["at"], 3] = k["a"]; A = A.reshape(H * f, W * f, 4).reshape(H, f, W, f, 4).mean((1, 3)); c = A[..., :3] / A[..., 3:].clip(1e-6); return Image.fromarray((np.dstack([c, A[..., 3]]).clip(0, 1) * 255 + .5).astype(np.uint8), "RGBA")
    def save(s, path):
        import os
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True); out = []
        for n, k in s.sheets.items():
            if k["a"].max() > 0: s.image(n).save(f"{path}_{n}.png", optimize=True); out.append(f"{path}_{n}.png"); I = s.image(n); import struct, export; open(f"{path}_{n}.rbxpic", "wb").write(export.squeeze(struct.pack("<2I", *I.size) + I.tobytes()))
        return out
    def items(s, kind="R6", pose="stand", skin=body.SKIN): return dressed(s.image("shirt"), s.image("pants"), kind, pose, skin)
    def show(s, path=None, skin=body.SKIN, extra=None, size=(330, 440)):
        """the outfit on both bodies, front, back and side"""
        ims = []
        for kind in ("R6", "R15"):
            for name, yaw, pose in (("front", 18, "apose"), ("side", 80, "stand"), ("back", 198, "apose"), ("walk", -35, "walk")): ims.append((kind, name, yaw, pose))
        from concurrent.futures import ThreadPoolExecutor
        shirt, pants = s.image("shirt"), s.image("pants")
        with ThreadPoolExecutor(__import__("deps").hands(4)) as ex: r = list(ex.map(lambda j: render.label(render.picture(dressed(shirt, pants, j[0], j[3], skin) + (extra(j[0], j[3]) if extra else []), j[2], 10, size), f"{j[0]} {j[1]}"), ims))
        t = render.tiles(r, 4)
        if path: t.save(path)
        return t


def _uv(P, face, f0, f1, places):
    """picture place of a point on a box part. P in -.5..+.5 of its box, f0..f1 = the slice of the limb this part covers (from the top)"""
    r, dn, _ = (_a(a) for a in _AX[face]); x0, y0 = places[face]; full = (2 if face in "FBUD" and places is _TORSO else 1), (1 if face in "UD" else 2); u = P @ r + .5; v = P @ dn + .5
    if face not in "UD": v = f0 + v * (f1 - f0)
    return np.stack([(x0 + (u * .992 + .004) * full[0] * PX) / W, 1 - (y0 + (v * .992 + .004) * full[1] * PX) / H], -1)


_SLICE = {"R6": {"Torso": ("torso", 0, 1), "Arm": ("arm", 0, 1), "Leg": ("leg", 0, 1)}, "R15": {"UpperTorso": ("torso", 0, .81), "LowerTorso": ("torso", .81, 1), "UpperArm": ("arm", 0, .47), "LowerArm": ("arm", .47, .87), "Hand": ("arm", .87, 1), "UpperLeg": ("leg", 0, .46), "LowerLeg": ("leg", .46, .89), "Foot": ("leg", .89, 1)}}


def dressed(shirt, pants, kind="R6", pose="stand", skin=body.SKIN, under=None):
    """a body that wears two template pictures (PIL RGBA)"""
    o = []; S, T = (_a(np.asarray(i.convert("RGBA"))) / 255 for i in (shirt, pants)); over = lambda c, A: c * (1 - A[..., 3:]) + A[..., :3] * A[..., 3:]; base = np.broadcast_to(_a(skin), (H, W, 3)); tor = np.broadcast_to(_a(under or skin), (H, W, 3)); maps = {"torso": over(over(tor, T), S), "arm": over(base, S), "leg": over(base, T)}
    for n, (R, c, size) in body.frames(kind, pose).items():
        if n == "Head": o += [i for i in _head(R, c, size, skin)]; continue
        key = n.replace("Right", "").replace("Left", "").strip(); what, f0, f1 = _SLICE[kind][key]; side = "R" if n.startswith("Right") else "L"; places = _TORSO if what == "torso" else _ARM[side]; m = body.mesh_of(n, size); fn, _ = m.face_normals(); a = np.abs(fn).argmax(1); sg = fn[np.arange(len(fn)), a] > 0; uv = np.zeros((len(m.F), 3, 2)); Q = m.V / _a(size)
        for f, (ax, pos) in dict(F=(2, False), B=(2, True), R=(0, True), L=(0, False), U=(1, True), D=(1, False)).items():
            q = np.flatnonzero((a == ax) & (sg == pos))
            if len(q): uv[q] = _uv(Q[m.F[q]], f, f0, f1, places)
        o.append(render.Item(m.V, m.F, m.corner_normals(), uv, dict(color=maps[what]), rough=.85).moved(R, c))
    return o


def _head(R, c, size, skin):
    from shapes import ball, join
    m = body.mesh_of("Head", size); e = join(*[ball(.075, 10, .13, .03).move(x, .06, -size[2] / 2 + .005) for x in (-.22, .22)], box(.34, .05, .03, .01).move(0, -.24, -size[2] / 2 + .005)); return [render.Item(m.V, m.F, m.corner_normals(), color=skin, rough=.75).moved(R, c), render.Item(e.V, e.F, e.corner_normals(), color=(.10, .10, .12), rough=.4).moved(R, c)]
