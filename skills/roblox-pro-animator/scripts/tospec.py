"""A captured (baked) motion -> an open pose spec: few keys in body words, so that it can be exaggerated, cleaned and reused like a hand-made one."""
import json, math
import numpy as np
from core import FPS, SpecError, Clip, body_rot, inv, m_from_q, q_from_m, rot_angle, effector, vec, ry, rx

deg = lambda a: math.degrees(a)
r1 = lambda x: round(float(x), 1)+0.0
r2 = lambda x: round(float(x), 2)+0.0


def lean_turn_tilt(R):
    """R = rx(-lean) rz(-tilt) ry(turn)"""
    return dict(lean=r1(-deg(math.atan2(R[2, 1], R[1, 1]))), turn=r1(deg(math.atan2(R[0, 2], R[0, 0]))), tilt=r1(deg(math.asin(max(-1, min(1, R[0, 1]))))))


def limb(side, R):
    """R = rx(swing) rz(s*raise) ry(s*twist)"""
    s = 1 if side == "R" else -1; return dict(swing=r1(deg(math.atan2(R[2, 1], R[1, 1]))), **{"raise": r1(deg(math.asin(max(-1, min(1, -s*R[0, 1])))))}, twist=r1(deg(math.atan2(s*R[0, 2], R[0, 0]))))


def bend(A, B): L = A[:3, :3].T @ B[:3, :3]; return deg(math.atan2(L[2, 1], L[1, 1]))


def foot(rig, side, M):
    s = 1 if side == "R" else -1; R = M[:3, :3]; size = rig.parts["RightFoot"]; y = deg(math.atan2(R[0, 2], R[2, 2])); p = deg(math.asin(max(-1, min(1, R[1, 2]))))
    edge = np.array([0, -size[1]/2, -size[2]/2 if p > 0 else size[2]/2]); base = M[:3, 3]-ry(y) @ edge+(ry(y) @ rx(-p)) @ edge; return [base[0], base[1]-size[1]/2, -base[2]], -s*y, p


def pose(rig, cf, side_on, spots, slide):
    """one R15 frame in body words; side_on: is that foot standing"""
    LT, UT = cf["LowerTorso"], cf["UpperTorso"]; J = rig.joints; root = np.array([0, rig.root_y, 0])+J["LowerTorso"]["c0"][:3, 3]; off = LT[:3, 3]+LT[:3, :3] @ J["LowerTorso"]["c1"][:3, 3]-root
    k = dict(body=dict(right=r2(off[0]), up=r2(off[1]), fwd=r2(-off[2]), **lean_turn_tilt(UT[:3, :3])), hips=lean_turn_tilt(LT[:3, :3]), head=lean_turn_tilt(cf["Head"][:3, :3]))
    for s, n in (("R", "Right"), ("L", "Left")):
        a = limb(s, UT[:3, :3].T @ cf[n+"UpperArm"][:3, :3]); a["elbow"] = r1(max(0, bend(cf[n+"UpperArm"], cf[n+"LowerArm"]))); w = limb(s, cf[n+"LowerArm"][:3, :3].T @ cf[n+"Hand"][:3, :3])
        for x, y in (("wrist", "swing"), ("wrist_side", "raise"), ("wrist_twist", "twist")):
            if abs(w[y]) > 4: a[x] = w[y]
        k["arm"+s] = a; p, yaw, pitch = foot(rig, s, cf[n+"Foot"]); i = 0 if s == "R" else 1
        if side_on[i] and spots[i] is not None: k["leg"+s] = dict(foot=[r2(spots[i][0]), 0, r2(spots[i][1])], yaw=r1(yaw), **({"pitch": r1(pitch)} if abs(pitch) > 5 else {}))
        elif p[1] < .55: k["leg"+s] = dict(foot=[r2(p[0]), r2(max(0, p[1])), r2(p[2])], yaw=r1(yaw), pitch=r1(pitch), slide=True)
        else: l = limb(s, LT[:3, :3].T @ cf[n+"UpperLeg"][:3, :3]); l["knee"] = r1(max(0, -bend(cf[n+"UpperLeg"], cf[n+"LowerLeg"]))); l["ankle"] = r1(bend(cf[n+"LowerLeg"], cf[n+"Foot"])); k["leg"+s] = l
    return k


def _quat(frames, names):
    Q = np.array([[q_from_m(cf[p][:3, :3]) for p in names] for cf in frames])
    for i in range(1, len(Q)): Q[i] *= np.where((Q[i]*Q[i-1]).sum(-1, keepdims=True) < 0, -1, 1)
    return Q


def pick(frames, names, must, tol, most):
    """key frames: starts from the ones that matter and adds the moment that straight blending misses most, until nothing is missed"""
    Q = _quat(frames, names); P = np.array([[cf[p][:3, 3] for p in names] for cf in frames]); n = len(Q); K = sorted(set(must) | {0, n-1})
    while len(K) < most:
        err = np.zeros(n)
        for a, b in zip(K, K[1:]):
            if b-a < 3: continue
            u = np.arange(a+1, b)-a; u = (u/(b-a))[:, None, None]; q = Q[a]*(1-u)+Q[b]*u; q /= np.linalg.norm(q, axis=-1, keepdims=True); e = np.degrees(2*np.arccos(np.clip(np.abs((q*Q[a+1:b]).sum(-1)), 0, 1))); d = np.linalg.norm(P[a]*(1-u)+P[b]*u-P[a+1:b], axis=-1)*25; err[a+1:b] = np.maximum(e.mean(1)+d.mean(1)*.5, .4*np.max(e, 1))
            err[[a+1, b-1]] *= .5                      # keys on neighbouring frames help nobody
        i = int(err.argmax())
        if err[i] < tol: break
        K = sorted(K+[i])
    return K


def fidelity(spec, clips):
    """opens the spec again on every body and measures it against the captured clips: degrees per part, studs at hands and feet"""
    out = {}
    for c in clips:
        s = Clip(json.loads(json.dumps(spec)), c.rig); _, F = s.bake(); n = min(len(F), len(c.frames)); ps = [p for p in F[0] if p != c.rig.root and not p.startswith("__")]
        solid = lambda p: c.rig.kind == "R6" and p not in ("Torso", "Head")      # a block limb looks the same when it spins about itself
        A = np.array([[deg(math.acos(max(-1, min(1, float(F[i][p][:3, 1] @ c.frames[i][p][:3, 1]))))) if solid(p) else deg(2*math.acos(min(1, abs(float(q_from_m(F[i][p][:3, :3]) @ q_from_m(c.frames[i][p][:3, :3])))))) for p in ps] for i in range(n)])
        D = np.array([[np.linalg.norm(effector(c.rig, F[i], w)-effector(c.rig, c.frames[i], w)) for w in ("handR", "handL", "footR", "footL")] for i in range(n)]); out[c.rig.kind] = dict(deg=round(float(A.mean()), 1), worst=round(float(np.percentile(A, 98)), 1), studs=round(float(D.mean()), 2), at=int(A.mean(1).argmax()), curve=A.mean(1)+D.mean(1)*12)
    return out


def make(clips, tol=5.0, kind="other", priority=None, note=""):
    """clips: the same capture on R15 (needed) and R6 (optional). -> (spec, report)"""
    by = {c.rig.kind: c for c in clips}
    if "R15" not in by: raise SpecError("the open spec needs the R15 result")
    c = by["R15"]; rig, F = c.rig, c.frames; six = by.get("R6"); n = len(F); names = [p for p in rig.order]; hits = [min(n-1, int(round(h*FPS))) for h in c.syncs]; on = c.on if c.on is not None else np.zeros((n, 2), bool); trip = c.on is None
    spot = [[None, None] for _ in range(n)]
    for f, s in enumerate("RL"):
        i = 0
        while i < n:
            if not on[i, f]: i += 1; continue
            j = i
            while j < n and on[j, f]: j += 1
            m = np.median([foot(rig, s, F[q]["RightFoot" if s == "R" else "LeftFoot"])[0] for q in range(i, j)], 0)
            for q in range(i, j): spot[q][f] = (m[0], m[2])
            i = j
    # contacts begin and end on keys, otherwise a planted foot would slide in
    edge = [i for f in (0, 1) for i in range(1, n) if on[i, f] != on[i-1, f]] if not trip else []
    most = max(6, int(n/FPS*16)+4); K = pick(F, names, set(hits) | set(edge), tol, most)

    def build(K):
        keys = []
        for i in K:
            k = dict(f=i)
            if i in hits: k["label"] = "hit"
            k.update(pose(rig, F[i], on[i], spot[i], trip))
            if six is not None:
                T = six.frames[min(i, len(six.frames)-1)]["Torso"]; o = T[:3, 3]-T[:3, :3] @ np.array([0, 1., 0])-np.array([0, 2., 0]); k["R6"] = dict(body=dict(right=r2(o[0]), up=r2(o[1]), fwd=r2(-o[2]), **lean_turn_tilt(T[:3, :3])))
                for w, a in blocks[i].items(): k["R6"][w] = a
            keys.append(k)
        s = dict(name=c.name, kind=kind, **({"loop": True} if c.loop else {}), priority=priority or {"idle": "Idle", "walk": "Movement", "run": "Movement"}.get(kind, "Action"), note=note or "captured from a video, open for editing", keys=keys)
        return s
    # the block arms of R6 follow the bent R15 arm by themselves; where the capture says something else, R6 gets its own arm for the whole move
    blocks = [{} for _ in range(n)]
    if six is not None:
        probe = Clip(json.loads(json.dumps(build(K))), six.rig); _, G = probe.bake(); m = min(len(G), len(six.frames))
        for side, nm in (("R", "Right Arm"), ("L", "Left Arm")):
            off = [deg(math.acos(max(-1, min(1, float((G[i]["Torso"][:3, :3].T @ G[i][nm][:3, 1]) @ (six.frames[i]["Torso"][:3, :3].T @ six.frames[i][nm][:3, 1])))))) for i in K if i < m]
            far = [np.linalg.norm(G[i]["Torso"][:3, :3].T @ (G[i][nm][:3, 3]-G[i]["Torso"][:3, 3])-six.frames[i]["Torso"][:3, :3].T @ (six.frames[i][nm][:3, 3]-six.frames[i]["Torso"][:3, 3])) for i in K if i < m]
            if max(off) < 14 and max(far) < .3 or side not in getattr(six, "hidden", {}): continue
            sg = 1 if side == "R" else -1; U, L = six.hidden[side]; J = probe.arm.joints; q = nm.split()[0]; e = J[q+"LowerArm"]["c0"][:3, 3]-J[q+"UpperArm"]["c1"][:3, 3]; w = J[q+"Hand"]["c0"][:3, 3]-J[q+"LowerArm"]["c1"][:3, 3]
            for i in range(n):
                h = min(i, len(six.frames)-1); T, A = six.frames[h]["Torso"], six.frames[h][nm]; elbow = max(0, bend(U[h], L[h])); W = T[:3, 3]+T[:3, :3] @ np.array([sg*1., .5, 0])+U[h] @ e+L[h] @ w
                blocks[i]["arm"+side] = dict(**limb(side, T[:3, :3].T @ U[h]), elbow=r1(elbow), reach=r2(max(-.8, min(.8, .71-(A[:3, 3]-W) @ L[h][:, 1]-probe._lead(elbow, {})))))
    best = None
    for _ in range(5):                                # opens it, looks where it differs from the capture, adds a key there
        s = build(K); rep = fidelity(s, clips); score = max(v["deg"] for v in rep.values())
        if best is None or score < best[0]-.05: best = (score, s, rep, list(K))
        cur = rep["R15"]["curve"].copy()
        for i in K: cur[max(0, i-2):i+3] = 0
        add = []
        for _ in range(max(1, len(K)//6)):
            i = int(cur.argmax())
            if cur[i] < tol*1.6 or len(K)+len(add) >= most: break
            add.append(i); cur[max(0, i-4):i+5] = 0
        if not add: break
        K = sorted(set(K+add))
    score, s, rep, K = best
    for v in rep.values(): v.pop("curve")
    return s, rep


def dump(spec):
    """one key per line, readable"""
    head = {k: v for k, v in spec.items() if k != "keys"}; o = json.dumps(head, ensure_ascii=False, indent=2)[:-2]; return o+',\n  "keys": [\n    '+",\n    ".join(json.dumps(k, ensure_ascii=False) for k in spec["keys"])+"\n  ]\n}\n"
