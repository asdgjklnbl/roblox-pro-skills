"""Files for the game. A finished Model becomes
  name.glb        every 3D program, and Roblox Studio's own import (textures inside)
  name.rbxmesh    the packed form that assets/ModelKit.luau builds live in Studio or in a running game, nothing is uploaded
  name.obj        plain shape for anything else
  name.png        the picture sheet"""
import json, math, os, struct, io, base64
import numpy as np
from PIL import Image
from shapes import _a


def png(A, mode=None): b = io.BytesIO(); Image.fromarray((np.clip(A, 0, 1) * 255 + .5).astype(np.uint8), mode).save(b, "PNG", optimize=True); return b.getvalue()


def corners(p):
    """one entry per different corner: (position, normal, uv), triangles"""
    F = p["F"]; A = np.hstack([p["V"][F].reshape(-1, 3), p["N"].reshape(-1, 3), p["uv"].reshape(-1, 2)]); k, i = np.unique(np.round(A, 5), axis=0, return_inverse=True); return k[:, :3], k[:, 3:6], k[:, 6:8], i.ravel().reshape(-1, 3)


def glb(model, path):
    bin_, views, acc, mats, texs, ims, meshes, nodes, pics = bytearray(), [], [], [], [], [], [], [], {}
    def put(b, target=None):
        while len(bin_) % 4: bin_.append(0)
        views.append(dict(buffer=0, byteOffset=len(bin_), byteLength=len(b), **({"target": target} if target else {}))); bin_.extend(b); return len(views) - 1
    def access(A, kind, comp, target, **k): acc.append(dict(bufferView=put(A.tobytes(), target), componentType=comp, count=len(A) if kind != "SCALAR" else A.size, type=kind, **k)); return len(acc) - 1
    def tex(A): ims.append(dict(bufferView=put(png(A)), mimeType="image/png")); texs.append(dict(source=len(ims) - 1, sampler=0)); return dict(index=len(texs) - 1)
    for p in model.parts:
        P, N, uv, F = corners(p); m = p["maps"]; piv = _a(model.units[p["unit"]]["pivot"]); N = N / np.linalg.norm(N, axis=1, keepdims=True).clip(1e-9)
        if p.get("twin") in pics: mat = pics[p["twin"]]
        else:
            mr = np.dstack([np.zeros_like(m["rough"]), m["rough"], m["metal"]]); d = dict(name=p["name"], pbrMetallicRoughness=dict(baseColorTexture=tex(m["color"]), metallicRoughnessTexture=tex(mr), metallicFactor=1, roughnessFactor=1))
            if "normal" in m: d["normalTexture"] = tex(m["normal"])
            if "glow" in m: d["emissiveTexture"] = tex(m["color"] * np.asarray(m["glow"])[..., None]); d["emissiveFactor"] = [1, 1, 1]
            if p["clear"]: d["alphaMode"] = "BLEND"; d["pbrMetallicRoughness"]["baseColorFactor"] = [1, 1, 1, 1 - p["clear"]]
            mats.append(d); mat = pics[p["name"]] = len(mats) - 1
        Q = (P - piv).astype("<f4"); meshes.append(dict(name=p["name"], primitives=[dict(attributes=dict(POSITION=access(Q, "VEC3", 5126, 34962, min=Q.min(0).tolist(), max=Q.max(0).tolist()), NORMAL=access(N.astype("<f4"), "VEC3", 5126, 34962), TEXCOORD_0=access(np.c_[uv[:, 0], 1 - uv[:, 1]].astype("<f4"), "VEC2", 5126, 34962)), indices=access(F.astype("<u4").ravel(), "SCALAR", 5125, 34963), material=mat)])); nodes.append(dict(name=p["name"], mesh=len(meshes) - 1, translation=piv.tolist()))
    for n, (at, d) in model.sockets.items(): nodes.append(dict(name=n + "_Att", translation=_a(at).tolist()))
    root = dict(name=model.name, children=list(range(len(nodes)))); nodes.append(root); j = dict(asset=dict(version="2.0", generator="roblox-pro-modeler"), scene=0, scenes=[dict(nodes=[len(nodes) - 1])], nodes=nodes, meshes=meshes, materials=mats, textures=texs, images=ims, samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)], accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(bin_) + (-len(bin_)) % 4)])
    s = json.dumps(j, separators=(",", ":")).encode(); s += b" " * (-len(s) % 4); b = bytes(bin_) + b"\0" * (-len(bin_) % 4); open(path, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(s) + len(b)) + struct.pack("<I4s", len(s), b"JSON") + s + struct.pack("<I4s", len(b), b"BIN\0") + b); return path


def obj(model, path):
    o = [f"o {model.name}"]; n = 1
    for p in model.parts: P, N, uv, F = corners(p); o += [f"g {p['name']}"] + ["v %.5f %.5f %.5f" % tuple(v) for v in P] + ["vt %.5f %.5f" % tuple(v) for v in uv] + ["vn %.4f %.4f %.4f" % tuple(v) for v in N] + ["f " + " ".join(f"{a}/{a}/{a}" for a in f) for f in F + n]; n += len(P)
    open(path, "w", newline="\n").write("\n".join(o)); return path


def _corner_skin(p, w):
    """bones and pulls of every corner of corners(p): u8*4 numbers, u8*4 pulls (together 255), and which bones they are"""
    F = p["F"]; A = np.hstack([p["V"][F].reshape(-1, 3), p["N"].reshape(-1, 3), p["uv"].reshape(-1, 2)]); first = np.unique(np.round(A, 5), axis=0, return_index=True)[1]; v = F.ravel()[first]; i, k = w[0][v], w[1][v]; b = np.round(k * 255).astype(int); b[:, 0] += 255 - b.sum(1); used = np.unique(i[b > 0]); n = np.zeros(used.max() + 1, int); n[used] = np.arange(len(used)); return np.where(b > 0, n[np.minimum(i, used.max())], 0).astype("u1"), b.astype("u1"), used.tolist()
def packed(model, compress=True, shrink=1):
    """bytes for ModelKit: u32 length of the JSON head, the head, then the numbers; zstd over all of it.
    per part: positions i16*3 (over the box), normals i8*3, uv u16*2, triangles u16*3 or u32*3; pictures RGBA8, smaller maps where that is not seen"""
    body, head = bytearray(), dict(name=model.name, kind=model.kind, parts=[], sockets={k: [*map(lambda v: round(float(v), 4), (*a, *d))] for k, (a, d) in model.sockets.items()}, lamps=[dict(at=[round(float(x), 3) for x in l["at"]], color=[round(float(x), 3) for x in l["color"]], bright=l["bright"], reach=l["reach"], unit=l["unit"]) for l in model.lamps], effects=[list(e) for e in model.effects], hold=None if not model.hold else dict(at=[float(x) for x in model.hold["at"]], hand=model.hold["hand"], turn=model.hold.get("turn", 0)), rig=getattr(model, "rig", None), units={k: dict(pivot=[float(x) for x in u["pivot"]], parent=u.get("parent"), hinge=None if u.get("hinge") is None else [float(x) for x in u["hinge"]], limits=u.get("limits")) for k, u in model.units.items()})
    def put(A): o = len(body); body.extend(A.tobytes()); return o
    pics = {}; sk = model.skeleton; skins = {}
    if sk:                                                                                             # its bones and all its moves
        import bones
        for p, w in zip(model.parts, bones.weights(model)): skins[id(p)] = _corner_skin(p, w)
        r3 = lambda v: [round(float(x), 4) for x in v]; names = sk.names; C = model.moves(); head["rig"] = dict(plan=sk.plan, names=names, parent=[names.index(q["parent"]) + 1 if q["parent"] else 0 for q in sk.b.values()], at=[r3(q["at"]) for q in sk.b.values()], tip=[r3(q["tip"]) for q in sk.b.values()], fit=bones.fit(sk) if sk.plan == "man" else None, clips={k: dict(n=c["n"], fps=round(float(c["fps"]), 3), loop=c["loop"], speed=round(c["speed"], 2), hits=[round(h, 3) for h in c["hits"]], move=put(c["move"].astype("<f4")), rot={names.index(n) + 1: put(np.round(q[:, [1, 2, 3, 0]] * 32767).astype("<i2")) for n, q in c["rot"].items()}) for k, c in C.items()})
    for p in model.parts:
        P, N, uv, F = corners(p); piv = _a(model.units[p["unit"]]["pivot"]); lo, hi = P.min(0), P.max(0); c, h = (lo + hi) / 2, ((hi - lo) / 2).max(); N = N / np.linalg.norm(N, axis=1, keepdims=True).clip(1e-9); q = dict(name=p["name"], unit=p["unit"], center=[round(float(x), 5) for x in c], half=float(h), size=[round(float(x), 5) for x in hi - lo], n=len(P), t=len(F), material=p["material"], clear=round(float(p["clear"]), 3))
        q["pos"] = put(np.round((P - c) / h * 32767).astype("<i2")); q["nrm"] = put(np.round(N * 127).astype("i1")); q["uv"] = put(np.round(np.clip(uv, 0, 1) * 65535).astype("<u2")); q["wide"] = len(P) > 65535; q["tri"] = put(F.astype("<u4" if q["wide"] else "<u2"))
        if id(p) in skins: i, w, used = skins[id(p)]; q["skin"] = dict(ids=put(i), pull=put(w), bones=[u + 1 for u in used])
        if p.get("twin") in pics: q["twin"] = p["twin"]
        else:
            m = p["maps"]; T, Hh = p["size"]; img = {}
            def pic(name, A, cut=1):
                if A.ndim == 2: A = np.repeat(A[..., None], 3, 2)
                cut *= shrink if A.shape[0] > 256 else 1
                if cut > 1 and min(A.shape[:2]) // cut >= 64: A = np.asarray(Image.fromarray((np.clip(A, 0, 1) * 255 + .5).astype(np.uint8)).resize((A.shape[1] // cut, A.shape[0] // cut), Image.BOX), float) / 255
                B = np.dstack([(np.clip(A, 0, 1) * 255 + .5).astype(np.uint8), np.full(A.shape[:2], 255, np.uint8)]); img[name] = [B.shape[1], B.shape[0], put(B)]
            pic("color", m["color"])
            q["matte"] = bool(m["rough"].mean() > .55 and m["metal"].mean() < .25)
            if "normal" in m: pic("normal", m["normal"], 2 if model.kind in ("building", "scenery") else 1)
            if np.ptp(m["rough"]) > .03: pic("rough", m["rough"], 2)
            else: q["roughness"] = float(m["rough"].mean())
            if m["metal"].max() > .05: pic("metal", m["metal"], 2)
            if "glow" in m: pic("glow", m["glow"], 2); q["glow"] = float(m.get("glow_power", 1.4))
            q["maps"] = img; pics[p["name"]] = 1
        head["parts"].append(q)
    j = json.dumps(head, separators=(",", ":")).encode(); j += b" " * (-(len(j) + 4) % 4); raw = struct.pack("<I", len(j)) + j + bytes(body)
    if not compress: return raw
    return squeeze(raw)


def squeeze(raw):
    """zstd when this Python has it (3.14, or the zstandard package); the game reads both forms"""
    try: from compression import zstd; return zstd.compress(raw, 19 if len(raw) < 1500000 else 11)
    except ImportError:
        try: import zstandard; return zstandard.ZstdCompressor(level=19 if len(raw) < 1500000 else 11).compress(raw)
        except ImportError: return raw


def save(model, folder, sheet=None):
    os.makedirs(folder, exist_ok=True); base = os.path.join(folder, model.name); glb(model, base + ".glb"); obj(model, base + ".obj"); open(base + ".rbxmesh", "wb").write(packed(model))
    if sheet is not None: sheet.save(base + ".png")
    return base
