"""Spreads the skin of a body flat on a square picture (UV), by itself: faces that look the same way stay together, islands never overlap."""
import math
import numpy as np
from render import raster

_D = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)


def _pairs(F, V):
    k = np.unique(np.round(V, 5), axis=0, return_inverse=True)[1].ravel()[F]; E = np.sort(np.stack([k[:, [0, 1]], k[:, [1, 2]], k[:, [2, 0]]], 1).reshape(-1, 2), 1); f = np.repeat(np.arange(len(F)), 3); key = E[:, 0].astype(np.int64) * (k.max() + 1) + E[:, 1]; o = np.argsort(key, kind="stable"); key, f = key[o], f[o]; same = np.flatnonzero(key[1:] == key[:-1]); return f[same], f[same + 1]


def _components(n, a, b):
    lab = np.arange(n)
    while True:
        m = np.minimum(lab[a], lab[b]); new = lab.copy(); np.minimum.at(new, a, m); np.minimum.at(new, b, m); new = new[new]
        if (new == lab).all(): return np.unique(lab, return_inverse=True)[1].ravel()
        lab = new


def charts(V, F, group=None):
    """an island number for every face"""
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); area = np.linalg.norm(n, axis=1); n = n / area[:, None].clip(1e-15); a, b = _pairs(F, V)
    if group is not None: q = group[a] == group[b]; a, b = a[q], b[q]
    flat = (n[a] * n[b]).sum(1) > .985; fc = _components(len(F), a[flat], b[flat]); nf = np.stack([np.bincount(fc, n[:, i] * area) for i in range(3)], 1); nf /= np.linalg.norm(nf, axis=1, keepdims=True).clip(1e-15); big = np.bincount(fc, area); score = n @ _D.T; own = (nf @ _D.T)[fc]; even = np.ones(len(nf)); np.minimum.at(even, fc, (n * nf[fc]).sum(1)); score = np.where(((big[fc] > area * 3) & (even[fc] > .94))[:, None], own, score)         # only a truly flat patch votes as one; a round body is also "smooth" everywhere
    lab = score.argmax(1)
    for _ in range(3):                                                                # small stray faces follow their neighbours
        vote = score * area[:, None] * .6; np.add.at(vote, (a, lab[b]), area[b] * .5); np.add.at(vote, (b, lab[a]), area[a] * .5); vote[score < .35] = -1; lab = vote.argmax(1)
    q = lab[a] == lab[b]; return _components(len(F), a[q], b[q]), lab, n


def relax(P, T, times=140):
    """a flat view squeezes the faces that turn away; here they push each other apart until every edge has its true length again.
    P: (faces, 3, 2) flat, T: (faces, 3, 3) in space. Gives P back untouched when that would fold the skin over"""
    _, k = np.unique(np.round(T.reshape(-1, 3), 5), axis=0, return_inverse=True); k = k.ravel(); m = k.max() + 1; c = np.bincount(k, minlength=m); Q = np.stack([np.bincount(k, P.reshape(-1, 2)[:, i], m) / c for i in range(2)], 1); X = np.zeros((m, 3)); X[k] = T.reshape(-1, 3); K = k.reshape(-1, 3)
    E = np.unique(np.sort(np.concatenate([K[:, [0, 1]], K[:, [1, 2]], K[:, [2, 0]]]), 1), axis=0); E = E[E[:, 0] != E[:, 1]]; a, b = E.T; L = np.linalg.norm(X[a] - X[b], axis=1); deg = np.bincount(np.r_[a, b], minlength=m).clip(1); side = lambda Q: (lambda e, f: e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0])(Q[K[:, 1]] - Q[K[:, 0]], Q[K[:, 2]] - Q[K[:, 0]]); s0 = np.sign(side(Q).sum()); v = np.zeros_like(Q)
    for _ in range(times):                                                               # springs with a little swing, so that a wide skin settles soon
        d = Q[b] - Q[a]; l = np.linalg.norm(d, axis=1).clip(1e-9); g = d * ((l - L) / l * .5)[:, None]; mv = np.stack([np.bincount(a, g[:, i], m) - np.bincount(b, g[:, i], m) for i in range(2)], 1) / deg[:, None]; v = v * .82 + mv * 1.1; Q = Q + v
    area = side(Q) * s0; true = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); return Q[K] if area[area < 0].sum() > -.004 * true.sum() and np.isfinite(Q).all() else P


def stretch(V, F, uv):
    """how unevenly the picture lies on every face: 1 = even, 3 = smeared to three times its length"""
    T = V[F]; a = T[:, 1] - T[:, 0]; b = T[:, 2] - T[:, 0]; x = a / np.linalg.norm(a, axis=1, keepdims=True).clip(1e-12); n = np.cross(a, b); y = np.cross(n, x); y /= np.linalg.norm(y, axis=1, keepdims=True).clip(1e-12); M = np.stack([np.stack([(a * x).sum(1), (b * x).sum(1)], 1), np.stack([(a * y).sum(1), (b * y).sum(1)], 1)], 1); U = np.stack([uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]], 2); ok = np.abs(np.linalg.det(M)) > 1e-12; r = np.ones(len(F)); s = np.linalg.svd(U[ok] @ np.linalg.inv(M[ok]), compute_uv=False); r[ok] = s[:, 0] / s[:, 1].clip(1e-12); return r


def unwrap(V, F, size=1024, group=None, pad=4, weight=None):
    """-> uv (faces,3,2), v up. weight: per face, 2 = twice as sharp a picture there. Returns also pixels per stud"""
    ch, lab, n = charts(V, F, group); isl = []; T = V[F]
    todo = [(np.flatnonzero(ch == c)) for c in range(ch.max() + 1)] if ch.max() < 400 else np.split(np.argsort(ch, kind="stable"), np.cumsum(np.bincount(ch))[:-1])
    while todo:
        f = todo.pop(); w = np.linalg.norm(np.cross(T[f, 1] - T[f, 0], T[f, 2] - T[f, 0]), axis=1); d = (n[f] * w[:, None]).sum(0); d = d / (np.linalg.norm(d) or 1); d = d if (n[f] @ d).min() > .15 else _D[lab[f[0]]]
        u = np.cross([0, 1, 0] if abs(d[1]) < .9 else [0, 0, 1], d); u /= np.linalg.norm(u); v = np.cross(d, u); P = np.stack([T[f] @ u, T[f] @ v], 2); Q = P.reshape(-1, 2)
        if len(f) > 6:                                                                # does it lie on itself? then take it apart by depth
            lo, hi = Q.min(0), Q.max(0); k = 96 / max((hi - lo).max(), 1e-9); X = np.c_[(Q - lo) * k, np.zeros(len(Q))]; ids, _ = raster(X, np.arange(len(Q)).reshape(-1, 3), 98, 98); a1, a2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; flat = np.abs(a1[:, 0] * a2[:, 1] - a1[:, 1] * a2[:, 0]).sum() / 2 * k * k
            if flat > (ids >= 0).sum() * 1.12 + 60: z = (T[f] @ d).mean(1); m = z > np.median(z); m = m if 0 < m.sum() < len(m) else np.arange(len(f)) % 2 == 0; todo += [f[m], f[~m]]; continue
            if (n[f] @ d).min() < .80:
                R = relax(P, T[f]); q2 = R.reshape(-1, 2); lo, hi = q2.min(0), q2.max(0); k = 96 / max((hi - lo).max(), 1e-9); ids, _ = raster(np.c_[(q2 - lo) * k, np.zeros(len(q2))], np.arange(len(q2)).reshape(-1, 3), 98, 98); a1, a2 = R[:, 1] - R[:, 0], R[:, 2] - R[:, 0]; flat = np.abs(a1[:, 0] * a2[:, 1] - a1[:, 1] * a2[:, 0]).sum() / 2 * k * k
                if flat <= (ids >= 0).sum() * 1.06 + 40: P, Q = R, q2
        best = None
        if len(Q) < 4000:                                                             # turn it so that its box is smallest
            for a in (0, 15, 30, 45, 60, 75):
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); q = Q @ [[c, s], [-s, c]]; e = np.ptp(q, 0); ar = e[0] * e[1] * (1 if a == 0 else 1.04)
                if best is None or ar < best[0]: best = (ar, q)
            Q = best[1]
        Q = Q - Q.min(0)
        if Q[:, 1].max() > Q[:, 0].max(): Q = np.stack([Q[:, 1], Q[:, 0].max() - Q[:, 0]], 1)
        s = 1 if weight is None else float(weight[f].max()); isl.append((f, Q.reshape(-1, 3, 2) * s, Q.max(0) * s))
    wh = np.array([i[2] for i in isl]); order = np.lexsort((-wh[:, 0], -wh[:, 1])); tot = (wh[:, 0] * wh[:, 1]).sum()
    def place(k):
        """shelves with a skyline; k = pixels per stud"""
        w = np.maximum(np.ceil(wh * k), 1).astype(int) + pad; pos = np.zeros((len(w), 2), int); sky = [(0, 0, size - pad)]                              # x, y, width
        for i in order:
            a, b = w[i]; best = None
            for flip in ((a, b), (b, a)) if False else ((a, b),):
                for j in range(len(sky)):
                    x = sky[j][0]; need, y, m = flip[0], 0, j
                    if x + need > size - pad: break
                    while need > 0: y = max(y, sky[m][1]); need -= sky[m][2]; m += 1
                    if y + flip[1] <= size - pad and (best is None or y + flip[1] < best[0]): best = (y + flip[1], x, y, flip)
            if best is None: return None
            _, x, y, (a, b) = best; pos[i] = (x, y); new = []
            for sx, sy, sw in sky:
                if sx + sw <= x or sx >= x + a: new.append((sx, sy, sw)); continue
                if sx < x: new.append((sx, sy, x - sx))
                if sx + sw > x + a: new.append((x + a, sy, sx + sw - x - a))
            new.append((x, y + b, a)); new.sort(); sky = new
        return pos
    hi = (size - 2 * pad) / math.sqrt(tot) if tot > 0 else 1; lo = hi * .12; got = None
    for _ in range(9):
        k = (lo + hi) / 2; p = place(k)
        if p is None: hi = k
        else: lo, got = k, (k, p)
    while got is None: lo *= .6; p = place(lo); got = (lo, p) if p is not None else None
    k, p = got; uv = np.zeros((len(F), 3, 2))
    for (f, Q, _), xy in zip(isl, p): uv[f] = (Q * k + xy + pad) / size
    uv[..., 1] = 1 - uv[..., 1]; which = np.zeros(len(F), int)
    for i, x in enumerate(isl): which[x[0]] = i
    return uv, k, len(isl), which
