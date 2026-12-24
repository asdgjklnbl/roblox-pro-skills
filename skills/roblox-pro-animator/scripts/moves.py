"""Moves for any other body: a monster, a golem, a soldier with real bones. Writes clips as pure turns of 15 body parts, without the size of the R15 body, so that
roblox-pro-modeler (bones.py) can lay them on every skeleton that stands on two legs.

python moves.py punch.json roar.json hero.pack.json -o my.moves.json     clips and whole packs (every clip of a pack is called <pack>/<clip>)
Then in the modeler:  m.moves("my.moves.json")"""
import base64, json, os, sys, zlib
import numpy as np
import core, pack

PARTS = "LowerTorso UpperTorso Head RightUpperArm RightLowerArm RightHand LeftUpperArm LeftLowerArm LeftHand RightUpperLeg RightLowerLeg RightFoot LeftUpperLeg LeftLowerLeg LeftFoot".split()
def one(spec, name=None, fps=20):
    rig = core.Rig.load("R15"); clip = core.Clip(spec, rig); times, frames = clip.bake(); n = max(2, int(round(clip.length * fps)) + 1); I = [int(round(i * (len(frames) - 1) / (n - 1))) for i in range(n)]; out = []; last = None
    foot = np.array([[x, y, z, 2] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) / 2; size = {p: np.r_[rig.parts[p], 1] for p in ("RightFoot", "LeftFoot")}
    for i in I:
        F = frames[i]; q = np.array([core.q_from_m(F[p][:3, :3]) for p in PARTS]); q = q if last is None else np.where((q * last).sum(1, keepdims=True) < 0, -q, q); last = q; h = F["LowerTorso"][:3, 3]; low = min((F[p] @ (foot * size[p]).T)[1].min() for p in size); out.append(np.r_[(q * 32767).ravel(), np.r_[h[0], h[1], h[2], low] * 4096])
    A = np.clip(np.round(out), -32767, 32767).astype("<i2"); hits = [round(e.get("f", 0) / 60 / float(spec.get("speed", 1) or 1), 3) for e in spec.get("events", [])]
    return dict(name=name or spec["name"], fps=(n - 1) / clip.length, n=n, loop=bool(clip.loop), speed=round(float(pack.natural(spec, clip)), 2) if spec["name"] in ("walk", "run", "sprint", "crouch") else 0, hits=hits, data=base64.b64encode(zlib.compress(A.tobytes(), 9)).decode())
def _job(a): return a[0], one(a[1], a[0])
def write(files, out, only=None):
    """files: paths, or (name, path). only: which clips of the packs"""
    J = []
    for f in files:
        name, f = f if isinstance(f, tuple) else (None, f); d = json.load(open(f, encoding="utf-8"))
        if "keys" in d: J.append((name or d["name"], d))
        else: s = os.path.basename(f).split(".")[0]; J += [(f"{s}/{k}", dict(v, name=k)) for k, v in d.items() if not only or k in only]
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(core.hands(6)) as ex: C = dict(ex.map(_job, J))
    json.dump(dict(parts=PARTS, clips=C), open(out, "w", encoding="utf-8"), separators=(",", ":")); return C
if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"): print(__doc__); sys.exit(0)
    out = a.pop(a.index("-o") + 1) if "-o" in a else "my.moves.json"; a = [x for x in a if x != "-o"]; C = write(a, out); print(f"{out}: " + ", ".join(f"{k} {(c['n'] - 1) / c['fps']:.1f}s" for k, c in C.items()))
