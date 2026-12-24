"""Sculpting: soft bodies that melt into each other (creatures, faces, muscles, cloth, rocks, slime, helmets).

b = ball_(1) .join(limb((0,0,0),(1,1,0),.4,.2), .3) .cut(ball_(.3).move(.6,.5,-.6), .05);   m = b.mesh(tris=1500)
A Blob is a distance: negative inside, positive outside. `soft` is how far two bodies melt into each other, in studs."""
import numpy as np
from shapes import Mesh, _a, noise, cells, rot, smooth_curve


def _smin(a, b, k):
    if k <= 0: return np.minimum(a, b)
    h = np.clip(k - np.abs(a - b), 0, None) / k; return np.minimum(a, b) - h * h * h * k / 6


class Blob:
    def __init__(s, f, lo, hi): s.f, s.lo, s.hi = f, _a(lo), _a(hi)
    def join(s, o, soft=.1): return Blob(lambda P: _smin(s.f(P), o.f(P), soft), np.minimum(s.lo, o.lo) - soft * .2, np.maximum(s.hi, o.hi) + soft * .2)
    def cut(s, o, soft=.02): return Blob(lambda P: -_smin(-s.f(P), o.f(P), soft), s.lo, s.hi)
    def keep(s, o, soft=.02): return Blob(lambda P: -_smin(-s.f(P), -o.f(P), soft), np.maximum(s.lo, o.lo - .01), np.minimum(s.hi, o.hi + .01))
    __add__ = lambda s, o: s.join(o, .0)
    __sub__ = lambda s, o: s.cut(o, .0)
    __and__ = lambda s, o: s.keep(o, .0)
    def move(s, x=0, y=0, z=0): d = _a(x) if np.ndim(x) else _a([x, y, z]); return Blob(lambda P: s.f(P - d), s.lo + d, s.hi + d)
    def turn(s, x=0, y=0, z=0, about=(0, 0, 0)):
        M, c = rot(x, y, z), _a(about); q = _a([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)]); q = (s.lo + (s.hi - s.lo) * q - c) @ M.T + c; return Blob(lambda P: s.f((P - c) @ M + c), q.min(0), q.max(0))
    def scale(s, x, y=None, z=None): k = _a([x, x, x] if y is None else [x, y, 1 if z is None else z]); return Blob(lambda P: s.f(P / k) * k.min(), s.lo * k, s.hi * k)
    def mirror(s, soft=.0, axis="x"):
        """both sides of a creature: model the +X half only"""
        i = "xyz".index(axis); hi, lo = s.hi.copy(), s.lo.copy(); r = max(abs(lo[i]), abs(hi[i])); lo[i], hi[i] = -r, r
        def f(P): Q = P.copy(); Q[:, i] *= -1; return _smin(s.f(P), s.f(Q), soft)
        return Blob(f, lo, hi)
    def grow(s, d): return Blob(lambda P: s.f(P) - d, s.lo - d, s.hi + d)
    def shell(s, thick): return Blob(lambda P: np.abs(s.f(P) + thick / 2) - thick / 2, s.lo, s.hi)                 # hollow, the wall goes inwards
    def over(s, gap, thick): return Blob(lambda P: np.abs(s.f(P) - gap - thick / 2) - thick / 2, s.lo - gap - thick, s.hi + gap + thick)      # a layer of clothing round the body
    def warp(s, fn, grow=.0): return Blob(lambda P: s.f(_a(fn(P.copy()))), s.lo - grow, s.hi + grow)               # fn: where in the old body does this point lie
    def bumps(s, amount, size=.3, seed=0, octaves=2): return Blob(lambda P: s.f(P) - noise(P, size, seed, octaves) * amount, s.lo - abs(amount), s.hi + abs(amount))
    def scales(s, amount, size=.2, seed=0): return Blob(lambda P: s.f(P) - np.minimum(cells(P, size, seed)[0], amount * 2) * .5, s.lo - amount, s.hi + amount)
    def add(s, fn, amount): return Blob(lambda P: s.f(P) - fn(P), s.lo - amount, s.hi + amount)                    # fn(points) -> how far the skin moves out
    def mesh(s, tris=1500, detail=48, angle=70):
        """the skin as a closed Mesh. detail: steps along the longest side (48 draft, 80-128 for small features)"""
        pad = (s.hi - s.lo).max() / detail; lo, hi = s.lo - pad * 1.5, s.hi + pad * 1.5; h = (hi - lo).max() / detail; n = np.ceil((hi - lo) / h).astype(int) + 1; ax = [lo[i] + np.arange(n[i]) * h for i in range(3)]
        G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3); S = np.concatenate([s.f(G[i:i + 200000]) for i in range(0, len(G), 200000)]).reshape(n); S[[0, -1]] = np.maximum(S[[0, -1]], 1e-3); S[:, [0, -1]] = np.maximum(S[:, [0, -1]], 1e-3); S[:, :, [0, -1]] = np.maximum(S[:, :, [0, -1]], 1e-3)
        I = S < 0; cs = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]; view = lambda A, c: A[c[0]:n[0] - 1 + c[0], c[1]:n[1] - 1 + c[1], c[2]:n[2] - 1 + c[2]]; cnt = sum(view(I, c).astype(int) for c in cs); act = np.argwhere((cnt > 0) & (cnt < 8))
        if not len(act): raise ValueError("this sculpture is empty or thinner than one step; raise detail")
        C = np.stack([S[act[:, 0] + c[0], act[:, 1] + c[1], act[:, 2] + c[2]] for c in cs], 1); acc = np.zeros((len(act), 3)); num = np.zeros(len(act))
        for i, a in enumerate(cs):
            for j, b in enumerate(cs):
                if j > i and sum(x != y for x, y in zip(a, b)) == 1:
                    x = (C[:, i] < 0) != (C[:, j] < 0); t = np.where(x, C[:, i] / np.where(x, C[:, i] - C[:, j], 1), 0)[:, None]; acc += x[:, None] * (_a(a) + (_a(b) - a) * t); num += x
        V = lo + (act + acc / num[:, None]) * h; idx = np.full(np.array(n) - 1, -1); idx[tuple(act.T)] = np.arange(len(act)); F = []
        for k in range(3):
            u, v = (k + 1) % 3, (k + 2) % 3; e = [slice(None)] * 3; e2 = list(e); e[k], e2[k] = slice(0, -1), slice(1, None); a, b = I[tuple(e)], I[tuple(e2)]; E = np.argwhere(a != b); E = E[(E[:, u] > 0) & (E[:, v] > 0) & (E[:, u] < n[u] - 1) & (E[:, v] < n[v] - 1)]; du, dv = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[v]
            q = np.stack([idx[tuple((E - d).T)] for d in (du + dv, dv, 0 * du, du)], 1); w = a[tuple(E.T)]; q = np.where(w[:, None], q, q[:, ::-1]); F += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
        F = np.vstack(F); F = F[(F >= 0).all(1)]
        for _ in range(2):                                                                # pull the corners onto the true skin
            d = s.f(V); e = h * .1; g = np.stack([s.f(V + e * np.eye(3)[i]) - s.f(V - e * np.eye(3)[i]) for i in range(3)], 1) / (2 * e); V = V - np.clip(d / (g * g).sum(1).clip(.2), -h * .5, h * .5)[:, None] * g
        m = Mesh(V, F, angle=angle); m = m if m.volume > 0 else m.flip(); return m.reduce(tris) if tris else m


def ball_(r, ry=None, rz=None):
    R = _a([r, ry or r, rz or r])
    def f(P): k0 = np.linalg.norm(P / R, axis=1); k1 = np.linalg.norm(P / (R * R), axis=1); return k0 * (k0 - 1) / k1.clip(1e-9) if np.ptp(R) else np.linalg.norm(P, axis=1) - r
    return Blob(f, -R, R)
def block(x, y, z, round=.05):
    h = _a([x, y, z]) / 2
    def f(P): q = np.abs(P) - h + round; return np.linalg.norm(q.clip(0), axis=1) + np.minimum(q.max(1), 0) - round
    return Blob(f, -h, h)
def limb(a, b, ra, rb=None):
    """a thick line from a to b that gets thinner: arms, legs, horns, fingers"""
    a, b = _a(a), _a(b); rb = ra if rb is None else rb; d = b - a; L = d @ d or 1e-9
    def f(P): t = np.clip((P - a) @ d / L, 0, 1); return np.linalg.norm(P - a - t[:, None] * d, axis=1) - (ra + (rb - ra) * t)
    r = max(ra, rb); return Blob(f, np.minimum(a, b) - r, np.maximum(a, b) + r)
def snake(points, radii, soft=None, smooth=6):
    """limbs in a row along a smooth curve: tails, tentacles, necks, hair strands, roots"""
    r = np.broadcast_to(_a(radii), (len(points),)); Q = smooth_curve(np.c_[_a(points), r], smooth); a, b = Q[:-1], Q[1:]; lo, hi = (Q[:, :3] - Q[:, 3:].max()).min(0), (Q[:, :3] + Q[:, 3:].max()).max(0)
    def f(P):
        out = None
        for p, q in zip(a, b): d = q[:3] - p[:3]; t = np.clip((P - p[:3]) @ d / (d @ d + 1e-12), 0, 1); v = np.linalg.norm(P - p[:3] - t[:, None] * d, axis=1) - (p[3] + (q[3] - p[3]) * t); out = v if out is None else np.minimum(out, v)
        return out
    return Blob(f, lo, hi)
def pipe(r, h, round=.03, axis="y", r2=None):
    """an upright cylinder or cone stump"""
    i = "xyz".index(axis); r2 = r if r2 is None else r2; R = np.full(3, max(r, r2)); R[i] = h / 2
    def f(P): d = np.sqrt((np.delete(P, i, 1) ** 2).sum(1)); t = np.clip(P[:, i] / h + .5, 0, 1); q = np.stack([d - (r + (r2 - r) * t) + round, np.abs(P[:, i]) - h / 2 + round], 1); return np.linalg.norm(q.clip(0), axis=1) + np.minimum(q.max(1), 0) - round
    return Blob(f, -R, R)
def ring_(r, thick, axis="y"):
    i = "xyz".index(axis); R = np.full(3, r + thick); R[i] = thick; return Blob(lambda P: np.hypot(np.sqrt((np.delete(P, i, 1) ** 2).sum(1)) - r, P[:, i]) - thick, -R, R)
def half(normal, at=0):
    """everything below a plane: b.keep(half((0,1,0), .5)) cuts the top off at height .5"""
    n = _a(normal) / np.linalg.norm(normal); return Blob(lambda P: P @ n - at, np.full(3, -1e3), np.full(3, 1e3))
def melt(soft, *blobs):
    r = blobs[0]
    for b in blobs[1:]: r = r.join(b, soft)
    return r
