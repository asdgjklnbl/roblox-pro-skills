"""A small picture maker: the eyes of the modeller. No graphics card needed. Pictures of a model take about a second.

An Item is a body with colours; camera() looks at it from any side; picture() gives an RGB image; sheet() puts views side by side."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapes import _a

SUN = _a([-.45, .75, -.55]) / np.linalg.norm([-.45, .75, -.55])


def raster(P, F, W, H, zbuf=None, ids=None, base=0):
    """which triangle covers which pixel. P: x, y in pixels, z = distance (small = near). Returns (ids, zbuf); -1 = nothing"""
    if zbuf is None: zbuf, ids = np.full(W * H, np.inf, np.float32), np.full(W * H, -1, np.int64)
    T = P[F].astype(np.float32); x, y = T[..., 0], T[..., 1]; x0 = np.ceil(x.min(1) - .5).clip(0, W).astype(int); x1 = np.floor(x.max(1) - .5).clip(-1, W - 1).astype(int); y0 = np.ceil(y.min(1) - .5).clip(0, H).astype(int); y1 = np.floor(y.max(1) - .5).clip(-1, H - 1).astype(int)
    area = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0]); ok = (x1 >= x0) & (y1 >= y0) & (np.abs(area) > 1e-9) & np.isfinite(T).all((1, 2)); t = np.flatnonzero(ok)
    if not len(t): return ids, zbuf
    lw = np.ceil(np.log2((x1 - x0 + 1)[t])).astype(int); lh = np.ceil(np.log2((y1 - y0 + 1)[t])).astype(int); key = lw * 32 + lh
    for k in np.unique(key):
        g = t[key == k]; kw, kh = min(1 << (k // 32), W), min(1 << (k % 32), H); step = max(1, 3000000 // (kw * kh))
        for i in range(0, len(g), step):
            q = g[i:i + step]; gx = x0[q][:, None, None] + np.arange(kw)[None, None]; gy = y0[q][:, None, None] + np.arange(kh)[None, :, None]; px, py = gx + np.float32(.5), gy + np.float32(.5); a = T[q][:, :, :, None, None]; ar = area[q][:, None, None]
            w0 = ((a[:, 1, 0] - px) * (a[:, 2, 1] - py) - (a[:, 2, 0] - px) * (a[:, 1, 1] - py)) / ar; w1 = ((a[:, 2, 0] - px) * (a[:, 0, 1] - py) - (a[:, 0, 0] - px) * (a[:, 2, 1] - py)) / ar; w2 = 1 - w0 - w1
            inside = (w0 >= -1e-5) & (w1 >= -1e-5) & (w2 >= -1e-5) & (gx < W) & (gy < H); n, r, c = np.nonzero(inside)
            if not len(n): continue
            z = (w0 * a[:, 0, 2] + w1 * a[:, 1, 2] + w2 * a[:, 2, 2])[n, r, c]; pix = (y0[q][n] + r) * W + x0[q][n] + c; near = z < zbuf[pix]; n, z, pix = n[near], z[near], pix[near]; o = np.argsort(-z, kind="stable"); zbuf[pix[o]] = z[o]; ids[pix[o]] = q[n[o]] + base
    return ids, zbuf


def bary(P, F, t, W):
    """weights of the three corners for pixels `pix` covered by triangles"""
    pix, tri = t; T = P[F[tri]]; px, py = pix % W + .5, pix // W + .5; a, b, c = T[:, 0], T[:, 1], T[:, 2]; ar = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]); ar = np.where(np.abs(ar) < 1e-12, 1e-12, ar)
    w0 = ((b[:, 0] - px) * (c[:, 1] - py) - (c[:, 0] - px) * (b[:, 1] - py)) / ar; w1 = ((c[:, 0] - px) * (a[:, 1] - py) - (a[:, 0] - px) * (c[:, 1] - py)) / ar; return np.stack([w0, w1, 1 - w0 - w1], 1)


class Sky:
    """looks at a scene from many sides once; see(P, N) then tells how much open sky each point has (0 = deep in a gap, 1 = free): the soft contact shadow painters call AO"""
    def __init__(s, V, F, rays=36, res=220, seed=1):
        s.c = (V.min(0) + V.max(0)) / 2; s.r = np.linalg.norm(V.max(0) - V.min(0)) / 2 or 1; s.res = res; i = np.arange(rays) + .5; ph = np.arccos(1 - 2 * i / rays); th = math.pi * (1 + 5 ** .5) * i + seed; s.k = res / (2 * s.r * 1.02)
        s.D = np.stack([np.cos(th) * np.sin(ph), np.cos(ph), np.sin(th) * np.sin(ph)], 1)
        def one(d):
            u = np.cross(d, [0, 1, 0] if abs(d[1]) < .9 else [1, 0, 0]); u /= np.linalg.norm(u); v = np.cross(d, u); B = np.stack([u, v, -d], 1); Q = (V - s.c) @ B; Q[:, :2] = Q[:, :2] * s.k + res / 2; return B, raster(Q, F, res, res)[1]
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(__import__("deps").hands(4)) as ex: s.maps = list(ex.map(one, s.D))
    def see(s, P, N, reach=None):
        e = s.r * .006; tot = np.zeros(len(P), np.float32); hit = np.zeros(len(P), np.float32); X = (P + N * e * 2 - s.c).astype(np.float32); N = N.astype(np.float32)
        for d, (B, z) in zip(s.D.astype(np.float32), s.maps):
            w = (N @ d).clip(0); q = X @ B.astype(np.float32); ix = np.clip((q[:, 0] * s.k + s.res / 2).astype(int), 0, s.res - 1); iy = np.clip((q[:, 1] * s.k + s.res / 2).astype(int), 0, s.res - 1); gap = q[:, 2] - z[iy * s.res + ix]; block = gap > e * 1.5
            if reach: block &= gap < reach
            tot += w; hit += w * ~block
        return hit / tot.clip(1e-6)


def openness(P, N, V, F, rays=40, res=200, reach=None): return Sky(V, F, rays, res).see(P, N, reach)


class Item:
    """V, F, corner normals N, corner uv (or None), maps: dict(color=, rough=, metal=, glow=, normal=) images as float arrays 0..1, or flat numbers"""
    def __init__(s, V, F, N=None, uv=None, maps=None, color=(.75, .75, .75), rough=.6, metal=0.0, glow=0.0, clear=0.0, face_color=None, ao=None):
        from shapes import Mesh
        s.V, s.F = _a(V), np.asarray(F, int); s.N = Mesh(V, F).corner_normals() if N is None else N; s.uv, s.maps = uv, maps or {}; s.color, s.rough, s.metal, s.glow, s.clear, s.face_color, s.ao = _a(color), rough, metal, glow, clear, face_color, ao
    def moved(s, M, at=(0, 0, 0)):
        import copy
        o = copy.copy(s); o.V = s.V @ _a(M).T + _a(at); o.N = s.N @ _a(M).T; return o


def look(yaw=30, pitch=20, roll=0):
    """camera turn: yaw 0 = straight at the front, 90 = at its right side (+X), 180 = the back"""
    y, p = math.radians(yaw), math.radians(pitch); back = _a([math.sin(y) * math.cos(p), math.sin(p), -math.cos(y) * math.cos(p)]); right = np.cross([0, 1, 0], back) if abs(back[1]) < .999 else _a([-math.cos(y), 0, -math.sin(y)]) * 1.0; right = right / np.linalg.norm(right); return np.stack([right, np.cross(back, right), back], 1)
SIDES = {"front": (0, 0), "right": (90, 0), "back": (180, 0), "left": (-90, 0), "top": (0, 89.99), "under": (0, -89.99), "hero": (32, 18), "hero2": (-38, 24), "low": (28, -14), "behind": (150, 20)}


def sample(img, uv):
    """picture colour at uv (0..1, v up), softly between pixels"""
    h, w = img.shape[:2]; x, y = (uv[:, 0] % 1.000001) * w - .5, (1 - uv[:, 1] % 1.000001) * h - .5; x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = x - x0, y - y0; I = img if img.ndim == 3 else img[..., None]; fx, fy = fx[:, None], fy[:, None]; g = lambda a, b: I[np.clip(b, 0, h - 1), np.clip(a, 0, w - 1)]
    r = (g(x0, y0) * (1 - fx) + g(x0 + 1, y0) * fx) * (1 - fy) + (g(x0, y0 + 1) * (1 - fx) + g(x0 + 1, y0 + 1) * fx) * fy; return r if img.ndim == 3 else r[:, 0]


LIGHTS = {  # sky, horizon, ground (light colours), sun colour, sun strength, background top and bottom
    "studio": ((.86, .92, 1.0), (.95, .95, .95), (.42, .40, .40), (1, .96, .9), 2.1, (.60, .64, .70), (.80, .81, .83)),
    "day": ((.55, .72, 1.0), (.85, .9, .95), (.38, .36, .32), (1, .95, .84), 2.6, (.45, .66, .92), (.80, .88, .95)),
    "sunset": ((.45, .42, .72), (1.0, .62, .40), (.28, .22, .24), (1, .62, .32), 2.6, (.36, .34, .60), (1.0, .62, .42)),
    "night": ((.10, .14, .30), (.14, .18, .32), (.05, .05, .09), (.55, .68, 1), .8, (.03, .04, .11), (.08, .11, .22)),
    "dark": ((.10, .10, .13), (.12, .12, .15), (.05, .05, .06), (.9, .92, 1), .45, (.02, .02, .03), (.06, .06, .08))}


def picture(items, yaw=30, pitch=20, size=(480, 480), zoom=1.0, center=None, span=None, light="studio", ground=True, fov=22, ss=2, clay=False, lamps=(), sun=None, bg=None, exposure=1.0, returns=False, raw_light=None, fog=None, soft=1.0, bounce=0.0, film=0.0, focus=None):
    """one picture. zoom > 1 comes closer; center/span fix the framing (studs). lamps: [(position, colour, strength, reach), ...]. soft: blur of the shadow border, bounce: light thrown back by the ground, film: 0..1 how much the picture answers like a real camera (soft whites, deep shadows). returns="depth" gives the distances too. focus: (centre, radius) of the part that gets sharp sun shadows, for large places"""
    W, H = size[0] * ss, size[1] * ss; L = raw_light or LIGHTS[light]; B = look(yaw, pitch); a_ = math.radians(yaw if light == 'studio' else 0); sun = _a([SUN[0] * math.cos(a_) - SUN[2] * math.sin(a_), SUN[1], SUN[0] * math.sin(a_) + SUN[2] * math.cos(a_)]) if sun is None else _a(sun) / np.linalg.norm(sun); allV = np.vstack([i.V for i in items]); lo, hi = allV.min(0), allV.max(0); c = (lo + hi) / 2 if center is None else _a(center)
    q = (allV - c) @ B; ext = max(np.abs(q[:, 0]).max() * H / W, np.abs(q[:, 1]).max()) if span is None else span / 2; ext = max(ext * 1.10 / zoom, 1e-3); dist = ext / math.tan(math.radians(fov / 2)) + (np.abs(q[:, 2]).max() if span is None else 0); f = H / 2 / math.tan(math.radians(fov / 2)); Rmax = np.linalg.norm(hi - lo) / 2 or 1
    zb, ids, P, off, see = None, None, [], [], []; n = 0
    items = sorted(items, key=lambda i: i.clear > 0)                                  # see-through things last
    for it in items:
        v = (it.V - c) @ B; z = np.maximum(dist - v[:, 2], 1e-3); p = np.stack([W / 2 + v[:, 0] / z * f, H / 2 - v[:, 1] / z * f, z], 1); P.append(p); off.append(n)
        Fr = it.F; t = p[Fr]; face = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 1] - t[:, 0, 1]); keep = (face < 0) & (t[..., 2].min(1) > .05); m = np.flatnonzero(keep)
        
        if it.clear > 0: q, z = _put(p, Fr, m, W, H, None, None, 0); q = np.flatnonzero((q >= 0) & (True if zb is None else z < zb)); see.append((q, _put(p, Fr, m, W, H, None, None, 0)[0][q])); continue
        ids, zb = _put(p, Fr, m, W, H, zb, ids, n); see.append(None); n += len(Fr)
    off.append(n); ids = np.full(W * H, -1) if ids is None else ids; y = (np.arange(H) + .5) / H; col = (_a(L[5])[None] * (1 - y[:, None]) + _a(L[6])[None] * y[:, None]) if bg is None else _a(bg) if np.ndim(bg) == 2 else np.repeat(_a(bg)[None], H, 0) if np.ndim(bg) == 1 else None; img = (np.repeat(col[:, None], W, 1) if col is not None else _a(bg)).reshape(-1, 3) ** 2.2
    # sun shadow map
    SB = np.stack([(u := np.cross(sun, [0, 1, 0] if abs(sun[1]) < .95 else [1, 0, 0]) / np.linalg.norm(np.cross(sun, [0, 1, 0] if abs(sun[1]) < .95 else [1, 0, 0]))), np.cross(sun, u), -sun], 1); sr = 700 if focus is None else 1500; cc, Rs = ((lo + hi) / 2, Rmax) if focus is None else (_a(focus[0]), min(float(focus[1]), Rmax)); k = sr / (2.05 * Rs); sz = None; si = None
    for it in items:
        if it.clear < .5 and not getattr(it, "far", False): Q = (it.V - cc) @ SB; Q[:, :2] = Q[:, :2] * k + sr / 2; si, sz = raster(Q, it.F, sr, sr, sz, si)
    def lit(X, N):
        if sz is None: return np.ones(len(X))
        q = (X + N * Rs * (.008 if focus is None else .004) - cc) @ SB; s = 0; b = Rs * (.012 if focus is None else .005)
        for dx, dy in ((x_ * soft, y_ * soft) for x_, y_ in ((-.8, -.6), (.6, -.8), (.8, .6), (-.6, .8), (0, 0), (1.7, .3), (-1.7, -.3), (.3, 1.7), (-.3, -1.7))):
            ix, iy = (q[:, 0] * k + sr / 2 + dx).astype(int), (q[:, 1] * k + sr / 2 + dy).astype(int); out = (ix < 0) | (iy < 0) | (ix >= sr) | (iy >= sr); s = s + (out | (q[:, 2] <= sz[np.clip(iy, 0, sr - 1) * sr + np.clip(ix, 0, sr - 1)] + b))
        return s / 9
    sky, hor, gnd = (_a(L[i]) for i in range(3)); scol = _a(L[3]) * L[4]
    def env(d, rough):
        h = d[:, 1:2]; t = np.clip(np.abs(h) / (.25 + rough[:, None]), 0, 1) ** .7; e = hor * (1 - t) + np.where(h > 0, sky, gnd) * t
        if light == "studio":                                                         # two soft boxes, so that metal has something to show
            for b, w, s in ((_a([-.55, .6, -.58]), .10, 1.15), (_a([.85, .25, -.45]), .06, .8)): b = b / np.linalg.norm(b); a = (d @ b).clip(-1, 1); e = e + (s * np.exp(-(1 - a) / (w + rough * rough * .8)) / (1 + rough * 6))[:, None]
        return e
    eye = c + B[:, 2] * dist; G = dict(base=np.zeros((W * H, 3), np.float32), N=np.zeros((W * H, 3), np.float32), light=np.zeros(W * H, np.float32), ao=np.ones(W * H, np.float32), glow=np.zeros(W * H, np.float32), metal=np.zeros(W * H, np.float32), item=np.full(W * H, -1)) if returns == "layers" else None
    if ground:                                                                        # a floor that only shows the shadow
        pix = np.flatnonzero(ids < 0); d = np.stack([(pix % W + .5 - W / 2) / f, -(pix // W + .5 - H / 2) / f, -np.ones(len(pix))], 1) @ B.T; gy = lo[1] if ground is True else ground; t = (gy - eye[1]) / np.where(np.abs(d[:, 1]) > 1e-6, d[:, 1], 1e-6); ok = (t > 0) & (d[:, 1] < -1e-3); pix, X = pix[ok], eye + d[ok] * t[ok][:, None]; r = np.linalg.norm((X - (lo + hi) / 2)[:, [0, 2]], axis=1) / Rmax; fade = np.exp(-(r / 1.9) ** 3)
        img[pix] *= (1 - (.42 * fade * (1 - lit(X, np.tile([0, 1.0, 0], (len(X), 1)))) + .10 * np.exp(-(r / 1.0) ** 2)))[:, None]
    cover = ids >= 0
    for a, it in enumerate(items):
        if see[a] is None: pix = np.flatnonzero((ids >= off[a]) & (ids < off[a + 1])); tri = ids[pix] - off[a]
        else: pix, tri = see[a]; cover[pix] = True
        if not len(pix): continue
        w = bary(P[a], it.F, (pix, tri), W); iz = 1 / P[a][it.F[tri], 2]; w = w * iz; w /= w.sum(1, keepdims=True); X = np.einsum("ij,ijk->ik", w, it.V[it.F[tri]]); N = np.einsum("ij,ijk->ik", w, it.N[tri]); N /= np.linalg.norm(N, axis=1, keepdims=True).clip(1e-9); E = eye - X; E /= np.linalg.norm(E, axis=1, keepdims=True)
        full = lambda v: np.full(len(pix), float(v)); base = it.face_color[tri] if it.face_color is not None else np.repeat(it.color[None], len(pix), 0); rough, metal, glow, ao = full(it.rough), full(it.metal), full(it.glow), full(1)
        if it.ao is not None: ao = np.einsum("ij,ij->i", w, it.ao[it.F[tri]])
        if it.uv is not None and it.maps:
            uv = np.einsum("ij,ijk->ik", w, it.uv[tri]); m = it.maps
            if "color" in m: base = sample(m["color"][..., :3], uv)
            if "rough" in m: rough = sample(m["rough"], uv)
            if "metal" in m: metal = sample(m["metal"], uv)
            if "glow" in m: glow = sample(m["glow"], uv) * m.get("glow_power", 1)
            if "normal" in m and not clay:
                t3 = sample(m["normal"], uv) * 2 - 1; q = it.V[it.F[tri]]; u = it.uv[tri]; e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; d1, d2 = u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]; T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det; T -= N * (T * N).sum(1, keepdims=True); T /= np.linalg.norm(T, axis=1, keepdims=True).clip(1e-9); Bt = np.cross(N, T) * np.where(((e2 * d1[:, :1] - e1 * d2[:, :1]) / det * np.cross(N, T)).sum(1, keepdims=True) < 0, -1, 1); N = T * t3[:, :1] + Bt * t3[:, 1:2] + N * t3[:, 2:]; N /= np.linalg.norm(N, axis=1, keepdims=True).clip(1e-9)
        if clay: base, rough, metal, glow = np.full((len(pix), 3), .72), full(.75), full(0), full(0)
        if G is not None and it.clear < .5: G["base"][pix], G["N"][pix], G["light"][pix], G["glow"][pix], G["metal"][pix], G["item"][pix] = base.clip(0, 1), N @ B, (N * sun).sum(1).clip(0) * lit(X, N), glow, metal, a; continue
        base = base.clip(0, 1) ** 2.2; rough = rough.clip(.06, 1); nv = (N * E).sum(1).clip(.02, 1); f0 = .04 * (1 - metal[:, None]) + base * metal[:, None]; diff = base * (1 - metal[:, None]); up = N[:, 1:2] * .5 + .5; amb = gnd * (1 - up) + sky * up; R = 2 * nv[:, None] * N - E
        out = diff * amb * .62 * ao[:, None] + env(R, rough) * (f0 + (np.maximum(1 - rough[:, None], f0) - f0) * ((1 - nv) ** 5)[:, None]) * (ao * (1 - .35 * rough))[:, None]
        def add(ld, lc, sh):
            nl = (N * ld).sum(1).clip(0); h = ld + E; h /= np.linalg.norm(h, axis=1, keepdims=True); nh = (N * h).sum(1).clip(0); a2 = rough ** 4; D = a2 / (math.pi * ((nh * nh) * (a2 - 1) + 1) ** 2); g = .5 / (nl * (nv * .9 + .1) + nv * (nl * .9 + .1) + 1e-4); F = f0 + (1 - f0) * ((1 - (h * E).sum(1).clip(0, 1)) ** 5)[:, None]; return (diff / math.pi * 1.6 + F * np.minimum(D * g, 12)[:, None]) * (nl * sh)[:, None] * lc
        out = out + add(np.repeat(sun[None], len(pix), 0), scol, lit(X, N))
        if bounce: out = out + diff * scol * gnd * (np.clip(.55 - N[:, 1] * .55, 0, 1) * bounce * ao * np.clip(sun[1] * 1.6, 0, 1))[:, None]
        for lp, lc, ls, lr in lamps: d = _a(lp) - X; r = np.linalg.norm(d, axis=1); out = out + add(d / r[:, None].clip(1e-3), _a(lc) * ls, (1 - (r / lr).clip(0, 1)) ** 2 * 1.6)
        out = out + base * (glow * 1.8)[:, None]
        if it.clear > 0: k2 = it.clear * (1 - (1 - nv) ** 3 * .7); out = out * (1 - k2)[:, None] + img[pix] * k2[:, None] * (.6 + .4 * base)
        if fog: far = 1 - np.exp(-(np.linalg.norm(eye - X, axis=1) / fog[1]) ** 1.6)[:, None]; out = out * (1 - far) + _a(fog[0]) * far
        img[pix] = out
    if G is not None: return {k: v.reshape(H, W, -1).squeeze() for k, v in G.items()} | dict(cover=cover.reshape(H, W), depth=np.where(cover, zb, np.inf).reshape(H, W) if zb is not None else np.full((H, W), np.inf))
    img = img * exposure; img = img * (1 - film) + film * np.clip((img * (2.51 * img + .03)) / (img * (2.43 * img + .59) + .14), 0, 1) ** 1.0 if film else img; img = np.where(img < .8, img, .8 + (1 - np.exp(-(img - .8) / .35)) * .2).clip(0, 1) ** (1 / 2.2); im = Image.fromarray((img.reshape(H, W, 3) * 255 + .5).astype(np.uint8))
    im = im.resize(size, Image.LANCZOS) if ss > 1 else im
    if returns == "depth": return im, (np.where(cover, zb, np.inf) if zb is not None else np.full(W * H, np.inf)).reshape(H, W)[::ss, ::ss]
    return (im, Image.fromarray((cover.reshape(H, W) * 255).astype(np.uint8)).resize(size, Image.BOX)) if returns else im


def _put(p, F, m, W, H, zb, ids, base):
    """raster of the faces m of F, numbered as in F"""
    i, z = raster(p, F[m], W, H, None, None); hit = i >= 0
    if zb is None: ids = np.full(W * H, -1); ids[hit] = m[i[hit]] + base; return ids, z
    near = hit & (z < zb); ids = ids.copy(); ids[near] = m[i[near]] + base; zb = np.where(near, z, zb); return ids, zb


def font(px, bold=False):
    for n in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
        try: return ImageFont.truetype(n, px)
        except OSError: pass
    return ImageFont.load_default(px)


def label(im, words, at=(8, 6), px=15, color=(255, 255, 255)):
    ImageDraw.Draw(im).text(at, words, fill=color, font=font(px, True), stroke_width=2, stroke_fill=(20, 22, 28)); return im


def tiles(ims, cols, gap=4, back=(28, 30, 36)):
    w, h = max(i.width for i in ims), max(i.height for i in ims); rows = -(-len(ims) // cols); o = Image.new("RGB", (cols * w + gap * (cols + 1), rows * h + gap * (rows + 1)), back)
    for k, i in enumerate(ims): o.paste(i, (gap + k % cols * (w + gap), gap + k // cols * (h + gap)))
    return o


def sheet(items, views=("hero", "front", "right", "back", "top", "low"), size=(420, 420), cols=3, title="", **kw):
    """several sides in one picture. A view is a name from SIDES, (yaw, pitch) or a dict of picture() words with a 'name'"""
    if __import__("deps").LIGHT: views, size, cols = views[:4], (min(size[0], 320), min(size[1], 320 * size[1] // size[0])), min(cols, 2)      # a weak computer: four sides, smaller
    jobs = []
    for v in views:
        o = dict(kw); name = v if isinstance(v, str) else ""
        if isinstance(v, dict): o.update(v); name = o.pop("name", ""); yp = o.pop("side", "hero"); yp = SIDES.get(yp, yp)
        else: yp = SIDES.get(v, v)
        jobs.append((yp, o, (title + "  " if title and not jobs else "") + name))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(__import__("deps").hands(4)) as ex: return tiles(list(ex.map(lambda j: label(picture(items, j[0][0], j[0][1], size, **j[1]), j[2]), jobs)), cols)
