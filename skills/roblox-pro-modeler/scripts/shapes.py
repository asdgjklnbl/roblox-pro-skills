"""Flat outlines (Shape) and solid bodies (Mesh). Units are studs, axes are Roblox's: +X right, +Y up, front = -Z.

Every call returns a new object, so calls chain:  box(2,1,1).turn(y=30).move(0,2,0) - cyl(.3, 2)
A Mesh carries two positions per corner: V, where it is, and R, where it was before bending. Paint follows R, so wood grain runs along a bent handle."""
import math
import numpy as np
import deps  # noqa: F401  (finds manifold3d)
import manifold3d as m3

TAU = 2 * math.pi
_a = lambda x: np.asarray(x, float)


# ---------------------------------------------------------------- numbers
def hash3(i, j, k, seed=0):
    h = (i * 374761393 + j * 668265263 + k * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 16777215.0


def _table(I, seeds, grow):
    """the random values of all grid points around the cells I, once. -> (tables, index of every cell, steps), or None when the grid would be too large"""
    lo = I.min(0) - grow; n = I.max(0) - lo + 2 + grow
    if n.prod() > max(400000, len(I)): return None
    a, b, c = np.meshgrid(*[np.arange(k) + o for k, o in zip(n, lo)], indexing="ij"); q = I - lo; return [hash3(a, b, c, s).ravel().astype(np.float32) for s in seeds], (q[:, 0] * n[1] + q[:, 1]) * n[2] + q[:, 2], (int(n[1] * n[2]), int(n[2]), 1)


def noise(P, size=1.0, seed=0, octaves=1, rough=.5):
    """soft random values, about -1..1, at the points P (n,3). size = how big one lump is, in studs"""
    P = _a(P) / size; out = np.zeros(len(P)); amp = 1.0; tot = 0.0
    if not len(P): return out
    for o in range(octaves):
        I = np.floor(P).astype(np.int64); f = (P - I).astype(np.float32); x, y, z = (f * f * f * (f * (f * 6 - 15) + 10)).T; t = _table(I, [seed + o * 17], 0)
        if t: (H,), k, (sx, sy, _) = t; g = lambda a, b: (lambda q: (lambda u: u + (H[q + 1] - u) * z)(H[q]))(k + a * sx + b * sy)
        else: g = lambda a, b: (lambda u: u + (hash3(I[:, 0] + a, I[:, 1] + b, I[:, 2] + 1, seed + o * 17) - u) * z)(hash3(I[:, 0] + a, I[:, 1] + b, I[:, 2], seed + o * 17))
        u, v = (g(0, 0), g(0, 1)), (g(1, 0), g(1, 1)); u, v = (q[0] + (q[1] - q[0]) * y for q in (u, v)); out += amp * ((u + (v - u) * x) * 2 - 1); tot += amp; amp *= rough; P = P * 2.03 + 11.7
    return out / tot * 1.6


def cells(P, size=1.0, seed=0, jitter=.9):
    """a pattern of cells (stones, scales, cracks): distance to the border (0 = on it), and a random 0..1 per cell"""
    P = _a(P) / size
    if not len(P): return np.zeros(0), np.zeros(0)
    I = np.floor(P).astype(np.int64); d1 = np.full(len(P), 9.0, np.float32); d2 = d1.copy(); who = np.zeros(len(P), np.float32); f = (P - I).astype(np.float32); t = _table(I, [seed + 1, seed + 2, seed + 3, seed + 9], 1)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                if t: k = t[1] + a * t[2][0] + b * t[2][1] + c; q = [t[0][s][k] for s in (0, 1, 2)]
                else: J = I + (a, b, c); q = [hash3(*J.T, seed + s) for s in (1, 2, 3)]
                d = np.sqrt(sum((o + .5 + (h - .5) * jitter - f[:, i]) ** 2 for i, (o, h) in enumerate(zip((a, b, c), q)))); near = d < d1
                d2 = np.where(near, d1, np.minimum(d2, d)); who = np.where(near, t[0][3][k] if t else hash3(*J.T, seed + 9), who); d1 = np.where(near, d, d1)
    return (d2 - d1).astype(float) * size * .5, who.astype(float)


def rot(x=0, y=0, z=0):
    """degrees; first z, then x, then y, like CFrame.fromOrientation"""
    x, y, z = np.radians([x, y, z]); c, s = np.cos, np.sin
    X = _a([[1, 0, 0], [0, c(x), -s(x)], [0, s(x), c(x)]]); Y = _a([[c(y), 0, s(y)], [0, 1, 0], [-s(y), 0, c(y)]]); Z = _a([[c(z), -s(z), 0], [s(z), c(z), 0], [0, 0, 1]])
    return Y @ X @ Z


def aim(d, up=(0, 1, 0)):
    """a turn whose +Y looks along d"""
    y = _a(d) / (np.linalg.norm(d) or 1); u = _a(up); u = u if abs(y @ u) < .98 else _a([0, 0, 1]); z = np.cross(np.cross(y, u), y); z /= np.linalg.norm(z)
    return np.stack([np.cross(y, z), y, z], 1)


def smooth_curve(P, n=8, closed=False):
    """a smooth line through the points (any dimension), n steps between two points"""
    P = _a(P); k = len(P)
    if k < 3 and not closed: t = np.linspace(0, 1, n + 1)[:, None]; return P[0] * (1 - t) + P[-1] * t
    Q = np.vstack([P[-1], P, P[0], P[1]]) if closed else np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); out = []
    for i in range(k if closed else k - 1):
        p0, p1, p2, p3 = Q[i:i + 4]; L = [max(np.linalg.norm(b - a), 1e-9) ** .5 for a, b in ((p0, p1), (p1, p2), (p2, p3))]
        m1 = (p2 - p1) + L[1] * ((p1 - p0) / L[0] - (p2 - p0) / (L[0] + L[1])); m2 = (p2 - p1) + L[1] * ((p3 - p2) / L[2] - (p3 - p1) / (L[1] + L[2]))
        t = np.arange(n)[:, None] / n; out.append((2 * t**3 - 3 * t**2 + 1) * p1 + (t**3 - 2 * t**2 + t) * m1 + (-2 * t**3 + 3 * t**2) * p2 + (t**3 - t**2) * m2)
    return np.vstack(out + ([] if closed else [P[-1:]]))


# ---------------------------------------------------------------- flat outlines
class Shape:
    """a flat outline (x right, y up), may have holes and several islands"""
    def __init__(s, cs): s.cs = cs
    @property
    def loops(s): return [_a(p) for p in s.cs.to_polygons()]
    def __add__(s, o): return Shape(s.cs + o.cs)
    def __sub__(s, o): return Shape(s.cs - o.cs)
    def __and__(s, o): return Shape(s.cs ^ o.cs)
    def move(s, x=0, y=0): return Shape(s.cs.translate((x, y)))
    def turn(s, deg): return Shape(s.cs.rotate(deg))
    def scale(s, x, y=None): return Shape(s.cs.scale((x, x if y is None else y)))
    def mirror(s, axis="x", keep=True):
        """the other half: 'x' mirrors left-right. keep=False gives only the mirrored one"""
        o = Shape(s.cs.mirror((1, 0) if axis == "x" else (0, 1))); return s + o if keep else o
    def grow(s, d, round=True): return Shape(s.cs.offset(d, m3.JoinType.Round if round else m3.JoinType.Miter, 2.0, 24 if round else 0).simplify(1e-4))
    def round(s, r): return s.grow(-r).grow(2 * r).grow(-r)
    def warp(s, fn): return Shape(s.cs.warp_batch(lambda P: _a(fn(_a(P)))))
    def dense(s, step):
        """more points on long edges, needed before warp or bend"""
        L = []
        for p in s.loops:
            q = np.roll(p, -1, 0); L.append(np.vstack([a + (b - a) * (np.arange(k) / k)[:, None] for a, b in zip(p, q) for k in [max(1, int(np.ceil(np.linalg.norm(b - a) / step)))]]))
        return Shape(m3.CrossSection.even_odd(L))
    @property
    def bounds(s): b = s.cs.bounds(); return _a(b[:2]), _a(b[2:])
    @property
    def area(s): return s.cs.area()


def poly(*pts):
    P = _a(pts[0] if len(pts) == 1 else pts)
    if ((P * np.roll(P[:, ::-1], -1, 0)) @ [1, -1]).sum() < 0: P = P[::-1]
    return Shape(m3.CrossSection.non_zero([P]))
def rect(w, h, r=0, n=5):
    if not r: return poly((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))
    a = np.concatenate([np.linspace(q, q + math.pi / 2, n) for q in np.arange(4) * math.pi / 2]); c = np.repeat(_a([(1, 1), (-1, 1), (-1, -1), (1, -1)]) * (w / 2 - r, h / 2 - r), n, 0)
    return poly(c + r * np.stack([np.cos(a), np.sin(a)], 1))
def disc(r, n=24, ry=None): a = np.arange(n) / n * TAU; return poly(np.stack([np.cos(a) * r, np.sin(a) * (ry or r)], 1))
def ngon(n, r, turn=90): a = np.arange(n) / n * TAU + math.radians(turn); return poly(np.stack([np.cos(a), np.sin(a)], 1) * r)
def star(n, r, inner=.5, turn=90): a = np.arange(2 * n) / (2 * n) * TAU + math.radians(turn); return poly(np.stack([np.cos(a), np.sin(a)], 1) * np.where(np.arange(2 * n) % 2, r * inner, r)[:, None])
def gear(n, r, tooth=.2, hole=0):
    a = np.arange(4 * n) / (4 * n) * TAU + np.tile([-.1, .1, -.1, .1], n) / n; g = poly(np.stack([np.cos(a), np.sin(a)], 1) * np.tile([r, r, r * (1 - tooth), r * (1 - tooth)], n)[:, None])
    return g - disc(hole) if hole else g
def curve(*pts, n=6): return poly(smooth_curve(pts[0] if len(pts) == 1 else pts, n, True))
def crescent(r, thick, open=.35): c = disc(r, 48); return c - disc(r * (1 - thick * .5), 48).move(r * open, 0)
def heart(s=1): t = np.linspace(0, TAU, 40, False); return poly(np.stack([16 * np.sin(t) ** 3, 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)], 1) * s / 32)
def path(d, n=8):
    """an outline in SVG path words: M L H V C Q S T Z (capital = absolute, small = relative). y points UP here"""
    import re
    tok = re.findall(r"[MLHVCQSTZmlhvcqstz]|-?\d*\.?\d+(?:e-?\d+)?", d); loops, cur, p, c, i, last, prev = [], [], _a([0, 0]), "", 0, None, ""
    def num(k):
        nonlocal i; v = _a([float(x) for x in tok[i:i + k]]); i += k; return v
    while i < len(tok):
        if tok[i].isalpha(): c = tok[i]; i += 1
        C = c.upper(); o = p if c.islower() else 0
        if C == "Z":
            if len(cur) > 2: loops.append(_a(cur))
            cur = []; continue
        if C == "M":
            if len(cur) > 2: loops.append(_a(cur))
            p = num(2) + o; cur = [p]; c = "l" if c == "m" else "L"
        elif C == "L": p = num(2) + o; cur.append(p)
        elif C == "H": p = _a([num(1)[0] + (p[0] if c == "h" else 0), p[1]]); cur.append(p)
        elif C == "V": p = _a([p[0], num(1)[0] + (p[1] if c == "v" else 0)]); cur.append(p)
        else:
            if C == "C": a, b, e = (num(6).reshape(3, 2) + o)
            elif C == "S": b, e = (num(4).reshape(2, 2) + o); a = 2 * p - last if prev in "CS" and last is not None else p
            else:
                if C == "Q": q, e = (num(4).reshape(2, 2) + o)
                else: e = num(2) + o; q = 2 * p - last if prev in "QT" and last is not None else p
                a, b, keep = p + (q - p) * 2 / 3, e + (q - e) * 2 / 3, q
            t = (np.arange(1, n + 1) / n)[:, None]; cur.extend((1 - t) ** 3 * p + 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t * t * b + t ** 3 * e); last = b if C in "CS" else keep; p = _a(e)
        prev = C
    if len(cur) > 2: loops.append(_a(cur))
    return Shape(m3.CrossSection.even_odd(loops))
def trace(picture, height=1.0, dark=None, detail=.004):
    """the outline of a picture (a logo, a drawing, a silhouette) as a Shape, centred, `height` studs tall. Uses the transparency, or dark against light"""
    from PIL import Image
    im = Image.open(picture).convert("RGBA"); im.thumbnail((400, 400)); A = np.asarray(im, float); al = A[..., 3]
    if al.min() < 128 and dark is None: M = al > 128
    else:
        g = A[..., :3].mean(2); edge = np.concatenate([g[0], g[-1], g[:, 0], g[:, -1]]).mean(); M = np.abs(g - edge) > 40 if dark is None else (g < 128) == dark
    M = np.pad(M, 1); H, W = M.shape; runs = []
    for y in range(H):
        d = np.flatnonzero(np.diff(M[y].astype(int)))
        runs += [_a([(a + 1, H - y - 1), (b + 1, H - y - 1), (b + 1, H - y), (a + 1, H - y)]) for a, b in zip(d[::2], d[1::2])]
    if not runs: raise ValueError("nothing stands out in " + str(picture))
    s = Shape(m3.CrossSection.non_zero(runs)).grow(.75).grow(-1.5).grow(.75); lo, hi = s.bounds; k = height / (hi[1] - lo[1])
    s = s.move(*(-(lo + hi) / 2)).scale(k); return Shape(s.cs.simplify(detail * height))


# ---------------------------------------------------------------- solids
class Mesh:
    def __init__(s, V, F, R=None, angle=35):
        s.V = _a(V).reshape(-1, 3); s.F = np.asarray(F, np.int64).reshape(-1, 3); s.R = s.V.copy() if R is None else _a(R); s.angle = angle     # angle: edges sharper than this stay hard
    def _new(s, V=None, F=None, R=None): return Mesh(s.V if V is None else V, s.F if F is None else F, s.R if R is None else R, s.angle)

    # place
    def move(s, x=0, y=0, z=0): d = _a(x) if np.ndim(x) else _a([x, y, z]); return s._new(s.V + d)
    def turn(s, x=0, y=0, z=0, about=(0, 0, 0)): c = _a(about); return s._new((s.V - c) @ rot(x, y, z).T + c)
    def scale(s, x, y=None, z=None):
        k = _a([x, x, x] if y is None else [x, y, 1 if z is None else z]); return s._new(s.V * k, s.F if k.prod() > 0 else s.F[:, ::-1], s.R * np.abs(k))
    def point(s, d, up=(0, 1, 0)): return s._new(s.V @ aim(d, up).T)                                    # its +Y now looks along d
    def mirror(s, axis="x", keep=True):
        """both halves. keep=False gives only the mirrored one"""
        k = np.ones(3); k["xyz".index(axis)] = -1; o = s._new(s.V * k, s.F[:, ::-1], s.R * k); return s + o if keep else o
    def ring(s, n, axis="y", about=(0, 0, 0)): return join(*[s.turn(**{axis: 360 * i / n}, about=about) for i in range(n)])
    def row(s, n, step): return join(*[s.move(*(_a(step) * i)) for i in range(n)])
    def center(s, x=True, y=True, z=True): c = (s.lo + s.hi) / 2 * [x, y, z]; return s._new(s.V - c)
    def stand(s, y=0): return s.move(0, y - s.lo[1], 0)
    def fit(s, size, axis=1): return s.scale(size / (s.hi - s.lo)[axis])
    lo = property(lambda s: s.V.min(0)); hi = property(lambda s: s.V.max(0)); size = property(lambda s: s.hi - s.lo)

    # shape
    def warp(s, fn, step=None):
        """fn(points n x 3) -> new points. step: first cut long edges to this length, so that there is something to bend"""
        m = s.dense(step) if step else s; return m._new(_a(fn(m.V.copy())))
    def bend(s, deg, along="y", to="x", n=None):
        """bends the length `along` towards `to`, starting at 0"""
        a, b = "xyz".index(along), "xyz".index(to); L = np.abs(s.V[:, a]).max() or 1; k = math.radians(deg) / L
        if abs(k) < 1e-9: return s
        def fn(P): t = P[:, a] * k; r = 1 / k - P[:, b]; P[:, a], P[:, b] = np.sin(t) * r, 1 / k - np.cos(t) * r; return P
        return s.slices(along, n or max(3, int(abs(deg) / 9))).warp(fn).tidy(L * 4e-4)
    def twist(s, deg, axis="y", n=None):
        i = "xyz".index(axis); u, v = (i + 1) % 3, (i + 2) % 3; lo, L = s.lo[i], s.size[i] or 1
        def fn(P): t = np.radians(deg) * (P[:, i] - lo) / L; c, q = np.cos(t), np.sin(t); P[:, u], P[:, v] = P[:, u] * c - P[:, v] * q, P[:, u] * q + P[:, v] * c; return P
        return s.slices(axis, n or max(3, int(abs(deg) / 12))).warp(fn).tidy(L * 4e-4)
    def taper(s, end, axis="y", start=1.0, curve=1.0):
        """makes one end thinner: scale `start` at the low end, `end` at the high end (a number, or one per side axis)"""
        i = "xyz".index(axis); lo, L = s.lo[i], s.size[i] or 1; e = np.ones(3) * end; e[i] = 1
        def fn(P): t = np.clip((P[:, i:i + 1] - lo) / L, 0, 1) ** curve; k = start + (e - start) * t; k[:, i] = 1; return P * k
        return (s if curve == 1 else s.slices(axis, 8)).warp(fn)
    def bumps(s, amount, size=.5, seed=0, octaves=2, step=None):
        """uneven surface, like hewn stone or hammered metal"""
        m = s.dense(step) if step else s; return m._new(m.V + m.point_normals() * (noise(m.V, size, seed, octaves) * amount)[:, None])
    def facet(s, amount, seed=0, step=None):
        """low-poly look: corners pushed about at random, hard edges"""
        m = s.dense(step) if step else s; k = np.round(m.V, 4); r = np.stack([noise(k * 7.3 + 3.1, .37, seed + i) for i in range(3)], 1); o = m._new(m.V + r * amount); o.angle = 1; return o
    def smooth(s, times=4, keep=.0):
        """relaxes the surface without shrinking it"""
        m = s.weld(); E = np.vstack([m.F[:, [0, 1]], m.F[:, [1, 2]], m.F[:, [2, 0]]]); E = np.vstack([E, E[:, ::-1]]); V = m.V.copy(); n = np.bincount(E[:, 0], minlength=len(V)).clip(1)
        for i in range(times * 2):
            avg = np.stack([np.bincount(E[:, 0], V[E[:, 1], k], len(V)) for k in range(3)], 1) / n[:, None]; V = V + (avg - V) * ((.5 if i % 2 == 0 else -.52) * (1 - keep))
        return m._new(V)
    def round(s, times=1):
        """subdivides and rounds: a coarse cage becomes a smooth body (Loop)"""
        m = s.weld()
        for _ in range(times):
            F, V = m.F, m.V; E = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); U, inv = np.unique(E, axis=0, return_inverse=True); inv = inv.ravel(); n = len(V); opp = np.concatenate([F[:, 2], F[:, 0], F[:, 1]])
            cnt = np.bincount(inv, minlength=len(U)); so = np.stack([np.bincount(inv, V[opp, k], len(U)) for k in range(3)], 1); mid = V[U].mean(1); two = cnt == 2
            ev = np.where(two[:, None], .75 * mid + .125 * so, mid); er = m.R[U].mean(1)
            D = np.vstack([U, U[:, ::-1]]); deg = np.bincount(D[:, 0], minlength=n).clip(1); beta = np.where(deg == 3, 3 / 16, 3 / (8 * deg)); sm = np.stack([np.bincount(D[:, 0], V[D[:, 1], k], n) for k in range(3)], 1)
            nv = V * (1 - deg * beta)[:, None] + sm * beta[:, None]; a, b, c = (inv.reshape(3, -1) + n)
            m = Mesh(np.vstack([nv, ev]), np.vstack([np.stack([F[:, 0], a, c], 1), np.stack([F[:, 1], b, a], 1), np.stack([F[:, 2], c, b], 1), np.stack([a, b, c], 1)]), np.vstack([m.R, er]), max(m.angle, 60))
        return m
    def slices(s, axis, n):
        """n even cuts across an axis: just enough corners to bend, twist or curve the body, and no more"""
        a = "xyz".index(axis); m = s.weld(); V, F, R = m.V, m.F, m.R; lo, hi = m.lo[a], m.hi[a]
        for c in np.linspace(lo, hi, n + 1)[1:-1]:
            d = V[:, a] - c; d[np.abs(d) < 1e-6 * (hi - lo)] = 0; D = d[F]; X = D * np.roll(D, -1, 1) < 0; k = X.sum(1)
            if not k.any(): continue
            E = np.stack([F, np.roll(F, -1, 1)], 2); U, inv = np.unique(np.sort(E[X], 1), axis=0, return_inverse=True); t = (d[U[:, 0]] / (d[U[:, 0]] - d[U[:, 1]]))[:, None]; idx = np.full(X.shape, -1); idx[X] = inv.ravel() + len(V)
            V = np.vstack([V, V[U[:, 0]] * (1 - t) + V[U[:, 1]] * t]); R = np.vstack([R, R[U[:, 0]] * (1 - t) + R[U[:, 1]] * t]); out = [F[k == 0]]
            for i in range(3):
                G, M, Y = np.roll(F, -i, 1), np.roll(idx, -i, 1), np.roll(X, -i, 1)
                q = (k == 1) & Y[:, 0]; g, w = G[q], M[q]; out += [np.stack([g[:, 0], w[:, 0], g[:, 2]], 1), np.stack([w[:, 0], g[:, 1], g[:, 2]], 1)]
                q = (k == 2) & Y[:, 0] & Y[:, 1]; g, w = G[q], M[q]; out += [np.stack([w[:, 0], g[:, 1], w[:, 1]], 1), np.stack([g[:, 0], w[:, 0], w[:, 1]], 1), np.stack([g[:, 0], w[:, 1], g[:, 2]], 1)]
            F = np.vstack(out)
        return m._new(V, F, R)
    def dense(s, step):
        """splits edges longer than step"""
        V, F, R = s.V, s.F, s.R
        for _ in range(12):
            E = np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1); L = np.linalg.norm(V[E[..., 0]] - V[E[..., 1]], axis=2); far = L > step * 1.01
            if not far.any() or len(F) > 60000: break
            K = np.sort(E, 2).reshape(-1, 2); U, inv = np.unique(K[far.ravel()], axis=0, return_inverse=True); idx = np.full(far.size, -1); idx[far.ravel()] = inv.ravel() + len(V); idx = idx.reshape(-1, 3)
            V, R = np.vstack([V, V[U].mean(1)]), np.vstack([R, R[U].mean(1)]); out = [F[~far.any(1)]]; k = far.sum(1)
            for r in range(3):
                G = np.roll(F, -r, 1); M = np.roll(idx, -r, 1); X = np.roll(far, -r, 1)
                q = (k == 1) & X[:, 0]; g, m = G[q], M[q]; out += [np.stack([g[:, 0], m[:, 0], g[:, 2]], 1), np.stack([m[:, 0], g[:, 1], g[:, 2]], 1)]
                q = (k == 2) & ~X[:, 2]; g, m = G[q], M[q]; out += [np.stack([m[:, 0], g[:, 1], m[:, 1]], 1), np.stack([g[:, 0], m[:, 0], m[:, 1]], 1), np.stack([g[:, 0], m[:, 1], g[:, 2]], 1)]
            q = k == 3; g, m = F[q], idx[q]; out += [np.stack([g[:, 0], m[:, 0], m[:, 2]], 1), np.stack([g[:, 1], m[:, 1], m[:, 0]], 1), np.stack([g[:, 2], m[:, 2], m[:, 1]], 1), m]; F = np.vstack(out)
        return s._new(V, F, R)
    def weld(s, eps=1e-5):
        k = np.round(s.V / eps).astype(np.int64); _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); F = inv.ravel()[s.F]; ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0]); return s._new(s.V[first], F[ok], s.R[first])
    def reduce(s, tris):
        """the same form with about this many triangles"""
        import fast_simplification as fs
        m = s.weld()
        if len(m.F) <= tris: return m
        V, F = fs.simplify(m.V.astype(np.float32), m.F.astype(np.int32), target_count=int(tris), agg=4); o = Mesh(V, F, angle=s.angle)
        near = _nearest(o.V, m.V); o.R = m.R[near] + (o.V - m.V[near]); return o.weld()
    def tidy(s, tol=1e-3):
        """drops corners that change nothing (closer than tol to the surface without them)"""
        try: return s._from(s.solid().simplify(tol))
        except ValueError: return s
    def shade(s, angle): o = s._new(); o.angle = angle; return o                                       # 0 = every face flat, 180 = all soft
    def flip(s): return s._new(F=s.F[:, ::-1])

    # solid work
    def solid(s):
        m = s.weld(1e-6); M = m3.Manifold(m3.Mesh(np.hstack([m.V, m.R]).astype(np.float32), m.F.astype(np.uint32)))
        if M.status() != m3.Error.NoError: raise ValueError(f"this body is not closed ({M.status().name}); a cut needs a closed body without holes")
        return M
    def _from(s, M): g = M.to_mesh(); P = _a(g.vert_properties); o = Mesh(P[:, :3], _a(g.tri_verts).astype(int), P[:, 3:6] if P.shape[1] >= 6 else None, s.angle); return o.weld()
    def __sub__(s, o): return s._from(s.solid() - o.solid())
    def __and__(s, o): return s._from(s.solid() ^ o.solid())
    def __or__(s, o): return s._from(s.solid() + o.solid())                                            # one skin, inner walls gone
    def __add__(s, o): n = len(s.V); r = s._new(np.vstack([s.V, o.V]), np.vstack([s.F, o.F + n]), np.vstack([s.R, o.R])); r.angle = max(s.angle, o.angle); return r
    def cut(s, normal, at=0): n = _a(normal) / np.linalg.norm(normal); return s._from(s.solid().trim_by_plane(tuple(-n), -at))         # takes away what lies beyond `at` along normal
    def split(s): return [s._from(p) for p in s.solid().decompose()]
    def soften(s, r, n=2):
        """rounds every outer edge by r (closed bodies made of few faces: up to about 500 triangles)"""
        q = r * .98; k = m3.Manifold.sphere(q, 4 * n); a = s.weld(); inner = m3.Manifold(m3.Mesh(a.V.astype(np.float32), a.F.astype(np.uint32))).minkowski_difference(m3.Manifold.sphere(q, 8))
        o = Mesh.__new__(Mesh); g = (inner.minkowski_sum(k)).to_mesh(); return Mesh(_a(g.vert_properties)[:, :3], _a(g.tri_verts).astype(int), angle=s.angle).weld()
    volume = property(lambda s: float((np.cross(s.V[s.F[:, 0]], s.V[s.F[:, 1]]) * s.V[s.F[:, 2]]).sum() / 6))
    def face_normals(s): n = np.cross(s.V[s.F[:, 1]] - s.V[s.F[:, 0]], s.V[s.F[:, 2]] - s.V[s.F[:, 0]]); L = np.linalg.norm(n, axis=1, keepdims=True); return n / np.where(L > 1e-15, L, 1), L[:, 0] / 2
    def point_normals(s):
        n, a = s.face_normals(); w = n * a[:, None]; k = np.unique(np.round(s.V, 5), axis=0, return_inverse=True)[1].ravel(); N = np.zeros((k.max() + 1, 3))
        for i in range(3): np.add.at(N, k[s.F[:, i]], w)
        N = N[k]; return N / np.linalg.norm(N, axis=1, keepdims=True).clip(1e-12)
    def corner_normals(s):
        """(faces,3,3): soft where faces meet flatter than `angle`, hard elsewhere"""
        n, a = s.face_normals(); k = np.unique(np.round(s.V, 5), axis=0, return_inverse=True)[1].ravel()[s.F]; f = np.repeat(np.arange(len(s.F)), 3); v = k.ravel(); o = np.argsort(v, kind="stable"); v, f = v[o], f[o]
        start = np.flatnonzero(np.r_[True, v[1:] != v[:-1]]); cnt = np.diff(np.r_[start, len(v)]); c = math.cos(math.radians(s.angle)) - 1e-6; out = np.zeros((len(v), 3))
        for size in np.unique(cnt):
            g = start[cnt == size][:, None] + np.arange(size); N = n[f[g]]; W = N * a[f[g]][..., None]; same = np.einsum("gik,gjk->gij", N, N) > c; out[g] = np.einsum("gij,gjk->gik", same.astype(float), W)
        L = np.linalg.norm(out, axis=1, keepdims=True); out = np.where(L > 1e-15, out / np.where(L > 1e-15, L, 1), n[f]); r = np.empty_like(out); r[o] = out; return r.reshape(-1, 3, 3)


def _nearest(P, Q, cell=None):
    """index of the point of Q nearest to each P (small grids, no scipy)"""
    out = np.empty(len(P), int)
    for i in range(0, len(P), 512): out[i:i + 512] = ((P[i:i + 512, None] - Q[None]) ** 2).sum(2).argmin(1) if len(Q) < 60000 else 0
    return out


def join(*ms):
    ms = [m for m in ms if m is not None]; r = ms[0]
    if len(ms) == 1: return r
    n = np.cumsum([0] + [len(m.V) for m in ms]); return Mesh(np.vstack([m.V for m in ms]), np.vstack([m.F + k for m, k in zip(ms, n)]), np.vstack([m.R for m in ms]), max(m.angle for m in ms))
def fuse(*ms): return ms[0]._from(m3.Manifold.batch_boolean([m.solid() for m in ms], m3.OpType.Add)) if len(ms) > 1 else ms[0]
def wrap(*things):
    """the tightest closed skin round bodies or points (convex hull)"""
    P = np.vstack([t.V if isinstance(t, Mesh) else _a(t).reshape(-1, 3) for t in things]); g = m3.Manifold.hull_points(P).to_mesh(); return Mesh(_a(g.vert_properties)[:, :3], _a(g.tri_verts).astype(int))


def _grid(A, close_u=True, close_v=False):
    """faces of a grid of rings: A = (rings, points per ring)"""
    r, n = A; i = np.arange(r if close_v else r - 1)[:, None]; j = np.arange(n if close_u else n - 1)[None]; a = i * n + j; b = i * n + (j + 1) % n; c = (i + 1) % r * n + j; d = (i + 1) % r * n + (j + 1) % n
    return np.vstack([np.stack([x.ravel() for x in (a + 0 * i, c + 0 * j, b + 0 * i)], 1), np.stack([x.ravel() for x in (b + 0 * i, c + 0 * j, d + 0 * j)], 1)])


def box(x, y=None, z=None, bevel=0.0, n=1):
    """x wide, y tall, z deep, centred. bevel: rounded edges (n=1 one flat strip, 2 or 3 rounder)"""
    y = x if y is None else y; z = x if z is None else z; h = _a([x, y, z]) / 2; b = min(bevel, h.min() * .999)
    if b <= 0:
        V = _a([(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]) * h; return Mesh(V, [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])
    t = np.tan(np.linspace(-math.pi / 4, 0, n + 1)); k = len(t); s = np.r_[np.full(k, -1), np.full(k, 1)]; d = np.r_[t, -t[::-1]]; V, F, m = [], [], 2 * k
    for ax in range(3):
        for sg in (-1, 1):
            u, v = (ax + 1) % 3, (ax + 2) % 3; P = np.zeros((m, m, 3)); C = np.zeros((m, m, 3)); C[..., ax] = sg * (h[ax] - b); C[..., u] = (s * (h[u] - b))[:, None]; C[..., v] = (s * (h[v] - b))[None]
            P[..., ax] = sg; P[..., u] = d[:, None]; P[..., v] = d[None]; P = C + P / np.linalg.norm(P, axis=2, keepdims=True) * b; f = _grid((m, m), False) + len(V) * m * m
            V.append(P.reshape(-1, 3)); F.append(f if sg > 0 else f[:, ::-1])
    return Mesh(np.vstack(V), np.vstack(F), angle=46 if n == 1 else 60).weld()
def lathe(profile, n=24, axis="y", sweep=360):
    """turns a side line [(radius, height), ...] from bottom to top around the axis. Ends with radius 0, or they get a flat lid"""
    P = _a(profile); P = np.vstack([[0, P[0, 1]], P]) if P[0, 0] > 1e-9 else P; P = np.vstack([P, [0, P[-1, 1]]]) if P[-1, 0] > 1e-9 else P
    if sweep < 360:
        g = m3.CrossSection.non_zero([P]).revolve(n, sweep).to_mesh(); m = Mesh(_a(g.vert_properties)[:, [0, 2, 1]] * [1, 1, -1], _a(g.tri_verts).astype(int))
    else:
        a = np.arange(n) / n * TAU; mid = P[1:-1]; V = np.stack([mid[:, :1] * np.cos(a), np.repeat(mid[:, 1:], n, 1), -mid[:, :1] * np.sin(a)], 2).reshape(-1, 3); k = len(mid); V = np.vstack([V, [0, P[0, 1], 0], [0, P[-1, 1], 0]]); j = np.arange(n); q = (j + 1) % n
        F = np.vstack([_grid((k, n))[:, ::-1], np.stack([np.full(n, k * n), q, j], 1), np.stack([np.full(n, k * n + 1), (k - 1) * n + j, (k - 1) * n + q], 1)]); m = Mesh(V, F).weld()
    return m if axis == "y" else m.point((1, 0, 0) if axis == "x" else (0, 0, 1))
def cyl(r, h, r2=None, bevel=0.0, n=24, axis="y"):
    """a cylinder, centred. r2 = radius at the top (0 = a cone)"""
    r2 = r if r2 is None else r2; b = bevel; P = ([(r - b, -h / 2), (r, -h / 2 + b)] if b else [(r, -h / 2)]) + ([] if r2 <= 0 else [(r2, h / 2 - b), (r2 - b, h / 2)] if b else [(r2, h / 2)]) + ([(0, h / 2)] if r2 <= 0 else []); return lathe(P, n, axis)
def cone(r, h, n=24, axis="y"): return cyl(r, h, 0, n=n, axis=axis)
def ball(r, n=16, ry=None, rz=None): a = np.linspace(-math.pi / 2, math.pi / 2, n // 2 + 1); P = np.stack([np.cos(a), np.sin(a)], 1) * r; P[[0, -1], 0] = 0; m = lathe(P, n); return (m if ry is None and rz is None else m.scale(1, (ry or r) / r, (rz or r) / r)).shade(60)
def capsule(r, h, n=16, axis="y"): a = np.linspace(-math.pi / 2, 0, n // 4 + 1); lo = np.stack([np.cos(a) * r, np.sin(a) * r - h / 2 + r], 1); lo[0, 0] = 0; return lathe(np.vstack([lo, lo[::-1] * [1, -1]]), n, axis).shade(60)
def torus(r, thick, n=32, k=12, axis="y"): a = np.arange(n) / n * TAU; return tube(np.stack([np.cos(a) * r, 0 * a, -np.sin(a) * r], 1), thick, k, closed=True).point({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis])


def frames(P, closed=False, up=(0, 1, 0)):
    """a turn at every point of a line that never spins: columns side, along, up"""
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    if not closed: T[0], T[-1] = P[1] - P[0], P[-1] - P[-2]
    T /= np.linalg.norm(T, axis=1, keepdims=True).clip(1e-12); B = [aim(T[0], up)]
    for a, b in zip(T[:-1], T[1:]):
        v = np.cross(a, b); c = a @ b; K = _a([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); B.append((np.eye(3) + K + K @ K / (1 + c) if c > -.999 else np.eye(3)) @ B[-1])
    B = _a(B)
    if closed:                                                                          # spread the leftover spin
        v = B[-1][:, 2]; e = B[0][:, 2]; ang = math.atan2(np.cross(v, e) @ T[0], v @ e)
        for i in range(len(B)): B[i] = B[i] @ rot(y=math.degrees(ang) * i / (len(B) - 1))
    return B
def tube(line, r, n=12, section=None, closed=False, twist=0, up=(0, 1, 0), smooth=0, caps="flat"):
    """a round bar along a line of points. r: one radius, one per point, or pairs (side, up) for a flat bar.
    section: a Shape instead of a circle. smooth: steps between the points for a smooth curve. caps: flat, round or point"""
    P = _a(line); r = _a(r)
    if r.ndim == 1 and len(r) not in (1, len(P)): P = smooth_curve(P, smooth or 1, closed) if smooth else P; smooth = 0; r = np.interp(np.linspace(0, 1, len(P)), np.linspace(0, 1, len(r)), r)     # a radius profile of any length
    r = np.broadcast_to(r[None] if r.ndim < 1 else r, (len(P),)) if r.ndim < 2 else r
    if smooth: r = smooth_curve(np.hstack([P, r.reshape(len(P), -1)]), smooth, closed); P, r = r[:, :3], r[:, 3:]; r[:] = np.maximum(r, 1e-4)
    r = np.repeat(r.reshape(len(P), -1), 2 // r.reshape(len(P), -1).shape[1], 1); a = np.arange(n) / n * TAU; S = np.stack([np.cos(a), np.sin(a)], 1) if section is None else section.loops[0][::1]; n = len(S); B = frames(P, closed, up)
    if caps in ("round", "point") and not closed:
        k = 3 if caps == "round" else 1; t = np.arange(1, k + 1) / k * math.pi / 2; e0, e1 = P[0] - P[1], P[-1] - P[-2]; e0 /= np.linalg.norm(e0); e1 /= np.linalg.norm(e1); h = 1 if caps == "round" else 2.2
        P = np.vstack([P[0] + e0 * (np.sin(t[::-1]) * r[0].mean() * h)[:, None], P, P[-1] + e1 * (np.sin(t) * r[-1].mean() * h)[:, None]]); c = np.maximum(np.cos(t), 1e-3)[:, None]; r = np.vstack([r[0] * c[::-1], r, r[-1] * c]); B = np.vstack([np.repeat(B[:1], k, 0), B, np.repeat(B[-1:], k, 0)])
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; k = len(P); q = np.radians(twist) * L / (L[-1] or 1); c, s = np.cos(q)[:, None], np.sin(q)[:, None]; X, Z = S[:, 0] * r[:, :1], S[:, 1] * r[:, 1:]; X, Z = X * c - Z * s, X * s + Z * c
    V = P[:, None] + X[..., None] * B[:, None, :, 0] + Z[..., None] * B[:, None, :, 2]; R = np.stack([X, np.repeat(L[:, None], n, 1), Z], 2); F = _grid((k, n), True, closed)
    V, R = V.reshape(-1, 3), R.reshape(-1, 3)
    if not closed: T = np.asarray(m3.triangulate([S]), int); F = np.vstack([F, T, T[:, ::-1] + (k - 1) * n])
    m = Mesh(V, F, R, 50 if section is None else 35); return m if m.volume > 0 else m.flip()
def loft(sections, closed=False):
    """a skin over cross sections [(Shape or points, (x,y,z)), ...], all lying flat (x, z), stacked along y. Every section must have the same number of points"""
    S = [(_a(s.loops[0]) if isinstance(s, Shape) else _a(s), _a(at)) for s, at in sections]; n = len(S[0][0]); V = np.vstack([np.stack([p[:, 0] + c[0], np.full(len(p), c[1]), p[:, 1] + c[2]], 1) for p, c in S]); T = np.asarray(m3.triangulate([S[0][0]]), int); T2 = np.asarray(m3.triangulate([S[-1][0]]), int)
    m = Mesh(V, np.vstack([_grid((len(S), n)), T, T2[:, ::-1] + (len(S) - 1) * n])); return m if m.volume > 0 else m.flip()
def rings(A):
    """a skin over rings of points (rings, points, 3): every ring has the same number of points; both ends get a lid. For blades, horns, bodies, hulls"""
    A = _a(A); r, k, _ = A.shape; i = np.arange(r - 1)[:, None] * k; j = np.arange(k)[None]; n = (j + 1) % k; a, b, c, e = (i + j).ravel(), (i + n).ravel(), (i + k + j).ravel(), (i + k + n).ravel(); F = [np.stack([a, b, e], 1), np.stack([a, e, c], 1)]
    for q, o in ((A[0], 0), (A[-1], (r - 1) * k)):
        c0 = q.mean(0); u, sv, vt = np.linalg.svd(q - c0); t = np.asarray(m3.triangulate([(q - c0) @ vt[:2].T]), int).reshape(-1, 3)
        if len(t): nm = np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]).sum(0); e1 = np.cross(q - c0, np.roll(q, -1, 0) - c0).sum(0); t = t if (nm @ e1 > 0) == (o > 0) else t[:, ::-1]; F.append(t + o)
    m = Mesh(A.reshape(-1, 3), np.vstack(F)); T = m.V[m.F]; m = m.flip() if (np.cross(T[:, 0] - A.mean((0, 1)), T[:, 1] - A.mean((0, 1))) * (T[:, 2] - A.mean((0, 1)))).sum() < 0 else m; return m.weld()


def plate(shape, thick, edge=None, back="same", axis="z"):
    """a flat body with this outline, `thick` studs, centred on z. edge: how the rim goes, [(inset, height), ...] from rim to middle, with height 0..1 of half the thickness
       [(0,1)] square rim   [(0,.6),(.06,1)] bevel   [(0,0),(.3,1)] a ground blade edge   [(0,0),(.1,.6),(.25,.9),(.4,1)] a cushion
    back: 'same' on both sides, 'flat' for a flat back"""
    edge = [(0, 1.0)] if edge is None else [(0, max(.05, 1 - 2 * edge / thick)), (edge, 1.0)] if np.ndim(edge) == 0 else sorted(edge); h = thick / 2; cur = Shape(shape.cs.simplify(1e-4)); V, F, n = [], [], 0; lv = []
    for i, (d, z) in enumerate(edge):
        s = cur if i == 0 else Shape(shape.cs.offset(-d, m3.JoinType.Miter, 2.0).simplify(1e-4)); L = [p for p in s.loops if len(p) > 2]; lv.append((L, n, z * h)); [V.append(np.c_[p, np.full(len(p), z * h)]) for p in L]; n += sum(map(len, L))
    for i, (L, k, z) in enumerate(lv):
        nxt = lv[i + 1] if i + 1 < len(lv) else ([], 0, 0); polys = L + [p[::-1] for p in nxt[0]]
        if not L: continue
        ids = np.concatenate([k + np.arange(sum(map(len, L)))] + ([np.concatenate([np.arange(len(p))[::-1] + o for p, o in zip(nxt[0], nxt[1] + np.cumsum([0] + [len(q) for q in nxt[0]][:-1]))])] if nxt[0] else [])); F.append(ids[np.asarray(m3.triangulate(polys), int)])
    V, top = np.vstack(V), np.vstack(F); rim = np.concatenate([np.stack([np.arange(len(p)), np.roll(np.arange(len(p)), -1)], 1) + o for p, o in zip(lv[0][0], np.cumsum([0] + [len(p) for p in lv[0][0]][:-1]))]); N = len(V)
    B = V * [1, 1, -1]
    if back == "flat": B[:, 2] = -h; V = V.copy(); V[:, 2] = -h + (V[:, 2]) * 2
    F = np.vstack([top, top[:, ::-1] + N, np.stack([rim[:, 0], rim[:, 0] + N, rim[:, 1] + N], 1), np.stack([rim[:, 0], rim[:, 1] + N, rim[:, 1]], 1)]); m = Mesh(np.vstack([V, B]), F, angle=18).weld()
    return m if axis == "z" else m.turn(x=-90) if axis == "y" else m.turn(y=90)
def _bold(px):
    from PIL import ImageFont
    for n in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"):
        try: return ImageFont.truetype(n, px)
        except OSError: pass
    import uipaint; return uipaint.face("GothamBold", px)
def text(words, height=1.0, thick=.2, font=None, bevel=.02):
    """solid letters, to be read from the front (-Z)"""
    from PIL import Image, ImageDraw, ImageFont
    import tempfile, os
    f = ImageFont.truetype(font, 200) if font else _bold(200); b = f.getbbox(words); im = Image.new("L", (b[2] - b[0] + 20, b[3] - b[1] + 20), 0); ImageDraw.Draw(im).text((10 - b[0], 10 - b[1]), words, 255, f); im = Image.merge("RGBA", [im.point(lambda v: 0)] * 3 + [im]); p = os.path.join(tempfile.gettempdir(), "modeler_text.png"); im.save(p); return plate(trace(p, height), thick, [(0, .7), (bevel, 1)] if bevel else None).turn(y=180)
def spin_blade(length, width, thick, tip=.25, curve=0.0, n=14):
    """a ready sword blade along -Z, back end at 0, with a ridge and ground edges. curve > 0 bends it up like a katana"""
    t = np.linspace(0, 1, n); w = width / 2 * np.where(t < 1 - tip, 1 - .12 * t, (1 - .12 * t) * np.sqrt(np.clip((1 - t) / tip, 0, 1)) ** 1.1); w[-1] = 0; s = poly(np.vstack([np.c_[t * length, w], np.c_[t[-2:0:-1] * length, -w[-2:0:-1]], [[0, -w[0]]]])); m = plate(s, thick, [(0, .12), (width * .16, .62), (width * .42, 1)]).turn(y=90)
    if curve: m = m.slices("z", 10).warp(lambda P: P + np.stack([0 * P[:, 2], (P[:, 2] / length) ** 2 * curve, 0 * P[:, 2]], 1))
    return m
