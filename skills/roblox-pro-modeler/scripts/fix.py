"""Takes a model that already exists (.glb .gltf .obj, from anywhere) and puts it right: closes holes, turns faces outward, joins loose corners, brings the triangles down,
sets it on the ground, gives it the size it should have, new light and shade in its picture, and packs it for Roblox. The look (colours, picture) is kept.
    m, did = fix.mend("old.glb", tall=5)      -> Model, list of what was done.   Change it on: m.pieces[0]["paint"] = paint.gold() ; m.add(...)"""
import base64, io, json, os, struct
import numpy as np
from PIL import Image
import paint as p
from model import Model
from shapes import Mesh, _a, m3

_T = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}; _N = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)
def _glb(path):
    raw = open(path, "rb").read(); here = os.path.dirname(os.path.abspath(path)); blob = b""
    if raw[:4] == b"glTF":
        i = 12
        while i < len(raw):
            n, k = struct.unpack("<I4s", raw[i:i + 8]); d = raw[i + 8:i + 8 + n]; i += 8 + n
            if k == b"JSON": j = json.loads(d)
            elif k[:3] == b"BIN": blob = d
    else: j = json.loads(raw)
    if j.get("extensionsRequired"): raise ValueError("this file is packed with " + ", ".join(j["extensionsRequired"]) + ": save it again without compression")
    def uri(u): return base64.b64decode(u.split(",", 1)[1]) if u.startswith("data:") else open(os.path.join(here, os.path.basename(u)), "rb").read()          # only files that lie beside it
    bufs = [uri(b["uri"]) if "uri" in b else blob for b in j.get("buffers", [])]
    def view(i): v = j["bufferViews"][i]; o = v.get("byteOffset", 0); return bufs[v["buffer"]][o:o + v["byteLength"]], v.get("byteStride")
    def get(i):
        a = j["accessors"][i]; t = np.dtype(_T[a["componentType"]]); n = _N[a["type"]]; b, st = view(a["bufferView"]); o = a.get("byteOffset", 0); w = t.itemsize * n
        A = np.frombuffer(b, t, a["count"] * n, o).reshape(-1, n) if not st or st == w else np.frombuffer(b"".join(b[o + k * st:o + k * st + w] for k in range(a["count"])), t).reshape(-1, n)
        return A.astype(float) / np.iinfo(t).max if a.get("normalized") else A
    def image(t): im = j["images"][j["textures"][t["index"]].get("source", 0)]; return Image.open(io.BytesIO(view(im["bufferView"])[0] if "bufferView" in im else uri(im["uri"]))).convert("RGB")
    out = []
    def walk(i, M):
        n = j["nodes"][i]
        if "matrix" in n: L = _a(n["matrix"]).reshape(4, 4).T
        else:
            x, y, z, w = n.get("rotation", (0, 0, 0, 1)); R = _a([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]); L = np.eye(4); L[:3, :3] = R * _a(n.get("scale", (1, 1, 1))); L[:3, 3] = n.get("translation", (0, 0, 0))
        M = M @ L
        if "mesh" in n:
            me = j["meshes"][n["mesh"]]
            for k, q in enumerate(me["primitives"]):
                if q.get("mode", 4) != 4: continue
                V = get(q["attributes"]["POSITION"]) @ M[:3, :3].T + M[:3, 3]; F = get(q["indices"]).ravel().astype(int).reshape(-1, 3) if "indices" in q else np.arange(len(V)).reshape(-1, 3); F = F[:, ::-1] if np.linalg.det(M[:3, :3]) < 0 else F; uv = get(q["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in q["attributes"] else None
                mt = j["materials"][q["material"]] if "material" in q else {}; pb = mt.get("pbrMetallicRoughness", {}); c = pb.get("baseColorFactor", (1, 1, 1, 1)); out.append(dict(name=(n.get("name") or me.get("name") or "part") + (f" {k + 1}" if k else ""), V=V, F=F, uv=uv, color=np.clip(_a(c[:3]), 0, 1) ** (1 / 2.2), clear=1 - c[3] if mt.get("alphaMode") == "BLEND" else 0, pic=image(pb["baseColorTexture"]) if "baseColorTexture" in pb and uv is not None else None, rough=pb.get("roughnessFactor", 1) if "metallicRoughnessTexture" not in pb else .5, metal=pb.get("metallicFactor", 1) if "metallicRoughnessTexture" not in pb and "metallicFactor" in pb else 0, glow=float(max(mt.get("emissiveFactor", (0,)))) if "emissiveTexture" not in mt else 0))
        for c in n.get("children", []): walk(c, M)
    for r in j["scenes"][j.get("scene", 0)]["nodes"]: walk(r, np.eye(4))
    return out
def _obj(path):
    V, T, out, mats, cur = [], [], {}, {}, ("part", None); here = os.path.dirname(os.path.abspath(path))
    def lib(f):
        f = os.path.join(here, os.path.basename(f)); n = None
        for l in open(f, encoding="utf-8", errors="replace") if os.path.isfile(f) else ():
            w = l.split(None, 1)
            if len(w) < 2: continue
            if w[0] == "newmtl": n = mats.setdefault(w[1].strip(), {})
            elif n is not None and w[0] == "Kd": n["color"] = _a([float(x) for x in w[1].split()[:3]])
            elif n is not None and w[0] == "map_Kd": g = os.path.join(here, os.path.basename(w[1].strip().replace("\\", "/"))); n["pic"] = Image.open(g).convert("RGB") if os.path.isfile(g) else None
    for l in open(path, encoding="utf-8", errors="replace"):
        w = l.split()
        if not w: continue
        if w[0] == "v": V.append([float(x) for x in w[1:4]])
        elif w[0] == "vt": T.append([float(x) for x in w[1:3]])
        elif w[0] in "og" and len(w) > 1: cur = (" ".join(w[1:]), cur[1])
        elif w[0] == "usemtl": cur = (cur[0], " ".join(w[1:]))
        elif w[0] == "mtllib": lib(" ".join(w[1:]))
        elif w[0] == "f":
            c = [[int(x) if x else 0 for x in (q.split("/") + [""])[:2]] for q in w[1:]]; c = [(a - 1 if a > 0 else len(V) + a, b - 1 if b > 0 else len(T) + b if b else -1) for a, b in c]; out.setdefault(cur, []).extend([(c[0], c[i], c[i + 1]) for i in range(1, len(c) - 1)])
    V, T = _a(V), _a(T) if T else None; r = []
    for (n, mt), f in out.items():
        f = np.array(f); i, k = np.unique(f.reshape(-1, 2), axis=0, return_inverse=True); q = mats.get(mt, {}); uv = np.stack([T[i[:, 1], 0], 1 - T[i[:, 1], 1]], 1) if T is not None and (i[:, 1] >= 0).all() else None; r.append(dict(name=n, V=V[i[:, 0]], F=k.ravel().reshape(-1, 3), uv=uv, color=q.get("color", _a([.75, .75, .75])), clear=0, pic=q.get("pic") if uv is not None else None, rough=.6, metal=0, glow=0))
    return r
def load(path): return _obj(path) if path.lower().endswith(".obj") else _glb(path)


def close(V, F, near=1e-4):
    """-> Mesh, words about what was wrong. Same corners are joined, double faces dropped, faces of every body turned the same way out, holes covered"""
    did = []; big = float(np.ptp(V, 0).max()) or 1; _, i, k = np.unique(np.round(V / (big * near)).astype(np.int64), axis=0, return_index=True, return_inverse=True); V, F = V[i], k.ravel()[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]; n = len(F); _, u = np.unique(np.sort(F, 1), axis=0, return_index=True); F = F[np.sort(u)]
    if len(F) < n: did.append(f"{n - len(F)} double faces dropped")
    from collections import defaultdict, deque
    E = defaultdict(list)
    for f, t in enumerate(F.tolist()):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])): E[(a, b) if a < b else (b, a)].append((f, a < b))
    seen = np.zeros(len(F), bool); flip = np.zeros(len(F), bool); turned = 0
    for s in range(len(F)):
        if seen[s]: continue
        seen[s] = True; q = deque([s]); body = [s]
        while q:
            f = q.popleft(); t = F[f].tolist()
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                e = E[(a, b) if a < b else (b, a)]
                if len(e) != 2: continue
                (g, d), (h, w) = e; o, same = (h, d == w) if g == f else (g, d == w)
                if not seen[o]: seen[o] = True; flip[o] = flip[f] ^ same; q.append(o); body.append(o)
        body = np.array(body); T = V[np.where(flip[body][:, None], F[body][:, ::-1], F[body])]; c = T.mean((0, 1)); flip[body] ^= (np.cross(T[:, 0] - c, T[:, 1] - c) * (T[:, 2] - c)).sum() < 0; turned += int(flip[body].sum())
    F = np.where(flip[:, None], F[:, ::-1], F)
    if turned: did.append(f"{turned} faces that looked inward turned out")
    nxt = defaultdict(list); D = {(a, b) for t in F.tolist() for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))}
    for a, b in D:
        if (b, a) not in D: nxt[b].append(a)
    new, add, holes = [V], [], 0
    while nxt:
        s = next(iter(nxt)); L = [s]; c = s
        while nxt.get(c):
            d = nxt[c].pop()
            if not nxt[c]: del nxt[c]
            c = d
            if c == s: break
            L.append(c)
        else:
            if c in nxt: del nxt[c]
            continue
        if len(L) < 3: continue
        holes += 1
        if len(L) == 3: add.append([L[0], L[1], L[2]]); continue
        m = len(V) + len(new) - 1; new.append(V[L].mean(0)[None]); add += [[L[i], L[(i + 1) % len(L)], m] for i in range(len(L))]
    if holes: did.append(f"{holes} holes covered")
    V = np.vstack(new); F = np.vstack([F, np.array(add, int)]) if add else F; return Mesh(V, F, angle=40), did


def old_look(q, fine=230):
    """the colours the thing had, as a layer of paint: they are read off its old picture at every spot"""
    V, F = q["V"], q["F"]; lo = V.min(0); big = float(np.ptp(V, 0).max()) or 1; T = V[F]; ar = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); g = np.random.default_rng(1); n = 900000; f = g.choice(len(F), n, p=ar / ar.sum()); r = g.random((n, 2)); r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r); b = np.c_[1 - r.sum(1), r]
    P = (T[f] * b[..., None]).sum(1); uv = (q["uv"][F[f]] * b[..., None]).sum(1); A = np.asarray(q["pic"]); H, W = A.shape[:2]; C = A[(np.floor(uv[:, 1] % 1 * H)).astype(int) % H, (np.floor(uv[:, 0] % 1 * W)).astype(int) % W] / 255; tab = []
    for k in (fine, fine // 2, fine // 4, fine // 12, 4):
        key = np.floor((P - lo) / big * k).astype(np.int64) + 1; key = key[:, 0] * 4194304 + key[:, 1] * 2048 + key[:, 2]; u, i = np.unique(key, return_inverse=True); c = np.bincount(i); tab.append((k, u, np.stack([np.bincount(i, C[:, j]) / c for j in range(3)], 1)))
    mean = C.mean(0)
    def layer(s, at=lambda P: P):
        P = at(s.R); out = np.tile(mean, (len(P), 1)); todo = np.arange(len(P))
        for k, u, c in tab:
            key = np.floor((P[todo] - lo) / big * k).astype(np.int64) + 1; key = key[:, 0] * 4194304 + key[:, 1] * 2048 + key[:, 2]; i = np.searchsorted(u, key).clip(0, len(u) - 1); ok = u[i] == key; out[todo[ok]] = c[i[ok]]; todo = todo[~ok]
            if not len(todo): break
        s.color[:] = out
    return layer, mean


def mend(path, kind="prop", tall=None, turn=0, tris=None, name=None, light=True, stand=True):
    """tall: height in studs it should have. turn: degrees round Y (Roblox fronts look to -Z; files made for glTF look to +Z: turn=180). light: paints soft shade and worn edges over the old look"""
    did = []; m = Model(name or os.path.splitext(os.path.basename(path))[0].replace(" ", "_"), kind, tris); Q = load(path)
    if not Q: raise ValueError("no triangles in this file")
    for q in Q:
        if not len(q["F"]): continue
        b, d = close(q["V"], q["F"]); did += [f"{q['name']}: {w}" for w in d]
        try: b.solid()
        except ValueError: did.append(f"{q['name']}: STILL NOT CLOSED, faces meet three to an edge. Build this piece anew or take it apart")
        L = [p.shade(.22, .12, .08), p.edges(None, .02, .30, .2)] if light else []
        if q["pic"] is not None: layer, c = old_look(q); L = [layer] + L
        else: c = q["color"]
        m.add(q["name"], b, p.Paint(c, float(np.clip(q["rough"], .1, 1)), q["metal"], q["glow"], q["clear"], layers=L))
    if turn:
        for q in m.pieces: q["mesh"] = q["mesh"].turn(y=turn)
        did.append(f"turned by {turn} degrees")
    lo, hi = np.min([q["mesh"].lo for q in m.pieces], 0), np.max([q["mesh"].hi for q in m.pieces], 0); k = tall / (hi[1] - lo[1]) if tall else 1; c = (lo + hi) / 2
    if tall or stand:
        for q in m.pieces: x = q["mesh"]; q["mesh"] = x._new((x.V - [c[0], lo[1], c[2]]) * k)         # R stays as it was: the old look is read there
        if tall: did.append(f"{hi[1] - lo[1]:.2f} high, now {tall} studs")
    n = sum(len(q["mesh"].F) for q in m.pieces)
    if n > m.tris: did.append(f"{n} triangles: finish() brings them down to about {m.tris}")
    return m, did
