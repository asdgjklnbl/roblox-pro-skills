"""Learns movement from recordings of real people (.bvh motion capture) and keeps it as small curves that pack.py and you can use.

python scripts/learn.py clip.bvh [more.bvh] [-o out]        measures each recording: gait or not, speed, step time, and how far every part moves, in the words of a spec
python scripts/learn.py clip.bvh --spec Name [--start 1.2 --end 3.4] [--power 1.2] [-o out]     the recording as an open spec (then roanim.py make / judge / polish)
python scripts/learn.py a.bvh b.bvh --teach mywalk [--as-is]  averages recordings of one way of walking or running into assets/motion.json; a pack style uses it with walk="mywalk". --as-is keeps a limp one-sided
python scripts/learn.py --table                              what the skill has learned: every gait in assets/motion.json next to each other

assets/motion.json: gaits (one step cycle, right foot lands at phase 0) of real people as Fourier series. curve(name, phase) gives them back.
Free recordings: the CMU motion capture database (mocap.cs.cmu.edu, free for any use, also in games you sell). BVH from Mixamo-like bodies, Rokoko, Blender and others works too, as long as joints have usual names."""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
FILE = os.path.join(HERE, "..", "assets", "motion.json")
LEG = 2.0; N = 32; H = 5                                   # hip height of the block body in studs, samples of a cycle, harmonics kept
CH = ["up", "right", "fwd", "lean", "turn", "tilt", "hlean", "hturn", "htilt", "nlean", "nturn", "ntilt"] + [s + c for s in "RL" for c in ("swing", "raise", "twist", "elbow", "fr", "fu", "ff", "fyaw", "fpitch", "thigh", "knee", "traise")]
NAMES = dict(hips=("hips", "pelvis", "root", "hip"), spine=("spine1", "spine2", "spine", "chest", "lowerback"), neck=("neck1", "neck"), head=("head",),
    arm=("arm", "upperarm", "shoulder", "uparm"), fore=("forearm", "lowerarm", "elbow", "lowarm"), hand=("hand", "wrist"), thigh=("upleg", "upperleg", "thigh", "hip"), shin=("leg", "lowerleg", "calf", "shin", "knee", "lowleg"), foot=("foot", "ankle"), toe=("toebase", "toe", "ball", "toes"))


# ---------------------------------------------------------------- reading
class Bvh:
    def __init__(s, path):
        t = open(path, encoding="latin1").read(); head, tail = t.split("MOTION", 1); s.names, s.parent, s.off, s.chan = [], [], [], []; st = []; end = False
        for w in (l.split() for l in head.splitlines()):
            if not w: continue
            if w[0] in ("ROOT", "JOINT"): s.names.append(" ".join(w[1:])); s.parent.append(st[-1] if st else -1); s.off.append([0, 0, 0]); s.chan.append([]); cur = len(s.names) - 1; end = False
            elif w[0] == "End": s.names.append(s.names[st[-1]] + "_end"); s.parent.append(st[-1]); s.off.append([0, 0, 0]); s.chan.append([]); cur = len(s.names) - 1
            elif w[0] == "{": st.append(cur)
            elif w[0] == "}": st.pop()
            elif w[0] == "OFFSET": s.off[cur] = [float(v) for v in w[1:4]]
            elif w[0] == "CHANNELS": s.chan[cur] = w[2:]
        L = tail.strip().splitlines(); n = int(L[0].split(":")[1]); s.dt = float(L[1].split(":")[1]); D = np.array([l.split() for l in L[2:2 + n] if l.strip()], float); s.off = np.array(s.off)
        step = max(1, int(round(1 / 60 / s.dt))); D = D[::step]; s.dt *= step; n = len(D); s.R = np.zeros((n, len(s.names), 3, 3)); s.P = np.zeros((n, len(s.names), 3)); c = 0
        for j, ch in enumerate(s.chan):
            M = np.tile(np.eye(3), (n, 1, 1)); T = np.zeros((n, 3)); T[:] = s.off[j]
            for q in ch:
                v = D[:, c]; c += 1
                if q.endswith("position"): T[:, "XYZ".index(q[0])] = v + (s.off[j]["XYZ".index(q[0])] if j else 0); continue
                a = np.radians(v); C, S = np.cos(a), np.sin(a); r = np.tile(np.eye(3), (n, 1, 1)); i = "XYZ".index(q[0]); u, w = (i + 1) % 3, (i + 2) % 3; r[:, u, u] = C; r[:, w, w] = C; r[:, u, w] = -S; r[:, w, u] = S; M = M @ r
            p = s.parent[j]
            if p < 0: s.R[:, j], s.P[:, j] = M, T
            else: s.R[:, j] = s.R[:, p] @ M; s.P[:, j] = s.P[:, p] + np.einsum("nij,nj->ni", s.R[:, p], T)
        s.find()
    def find(s):
        low = [n.lower().split(":")[-1].replace("_", "").replace("mixamorig", "").replace(" ", "").replace(".", "") for n in s.names]; s.J = {}
        def pick(words, side=None):
            for w in words:
                for i, n in enumerate(low):
                    if n.endswith("end"): continue
                    if side is None:
                        if n == w: return i
                    elif n in (side + w, side[0] + w, w + side, w + side[0], side + w + "1"): return i
            return None
        for k in ("hips", "spine", "neck", "head"): s.J[k] = pick(NAMES[k])
        for k in ("arm", "fore", "hand", "thigh", "shin", "foot", "toe"):
            for q, side in (("R", "right"), ("L", "left")): s.J[k + q] = pick(NAMES[k], side)
        miss = [k for k, v in s.J.items() if v is None and k not in ("head", "neck", "toeR", "toeL", "spine")]
        if miss: raise SystemExit(f"these joints were not found by name: {', '.join(miss)}. The file has: {', '.join(n for n in s.names if not n.endswith('_end'))}")
        s.J["neck"] = s.J["neck"] if s.J["neck"] is not None else s.J["head"]
    def p(s, k): return s.P[:, s.J[k]]


unit = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True).clip(1e-9)
def smooth(x, k):
    if k < 2: return x
    k = int(k) | 1; w = np.hanning(k + 2)[1:-1]; w /= w.sum(); X = np.pad(x, [(k // 2, k // 2)] + [(0, 0)] * (x.ndim - 1), "edge"); return np.apply_along_axis(lambda c: np.convolve(c, w, "valid"), 0, X)
def ltt(R): return np.degrees(np.stack([-np.arctan2(R[:, 2, 1], R[:, 1, 1]), np.arctan2(R[:, 0, 2], R[:, 0, 0]), np.arcsin(R[:, 0, 1].clip(-1, 1))], 1))
def limb(s, R): return np.degrees(np.stack([np.arctan2(R[:, 2, 1], R[:, 1, 1]), np.arcsin((-s * R[:, 0, 1]).clip(-1, 1)), np.arctan2(s * R[:, 0, 2], R[:, 0, 0])], 1))
def frame(x, y):
    """columns: right, up (kept exactly), back"""
    y = unit(y); x = unit(x - (x * y).sum(-1, keepdims=True) * y); return np.stack([x, y, np.cross(x, y)], -1)


def words(b, heading=None, soft=5):
    """a recording -> every frame in body words: dict(channel -> array), speed in studs a second, dt. heading: "travel" (gaits) or "body" (standing, sitting)"""
    n = len(b.P); dt = b.dt; hip = (b.p("thighR") + b.p("thighL")) / 2; Lr = np.median(np.linalg.norm(b.p("thighR") - b.p("shinR"), axis=1) + np.linalg.norm(b.p("shinR") - b.p("footR"), axis=1)); foot0 = min(np.percentile(b.p("footR")[:, 1], 4), np.percentile(b.p("footL")[:, 1], 4)); k = LEG / (Lr * 1.0 + (Lr * .11))                  # ankle to sole is about a tenth of a leg
    vel = np.gradient(smooth(hip, .5 / dt), dt, axis=0) * [1, 0, 1]; fast = np.linalg.norm(vel, axis=1) * k; side = b.p("thighR") - b.p("thighL"); face = np.cross([0, 1, 0], side); face = smooth(unit(face * [1, 0, 1]), 1.1 / dt); heading = heading or ("travel" if np.median(fast) > 2.2 else "body")
    h = unit(smooth(vel, 1.2 / dt)) if heading == "travel" else unit(face); up = np.tile([0., 1, 0], (n, 1)); r = np.cross(h, up); B = np.stack([r, up, -h], 1); to = lambda v: np.einsum("nij,nj->ni", B, v); W = {}
    line = smooth(hip, 1.3 / dt) if heading == "travel" else np.tile(hip.mean(0), (n, 1)); d = to(hip - line) * k; W["right"], W["fwd"] = d[:, 0], -d[:, 2]; W["up"] = (hip[:, 1] - foot0) * k - (LEG - .22 * LEG * .5) + 0
    sp = b.p("spine") if b.J["spine"] is not None else b.p("hips"); neck = b.p("neck"); base = b.P[:, b.J["hips"]]
    P = frame(to(side), to((sp if np.median(np.linalg.norm(sp - hip, axis=1)) > .15 * Lr else neck) - hip)); C = frame(to(b.p("armR") - b.p("armL")), to(neck - (base * .5 + hip * .5))); W["lean"], W["turn"], W["tilt"] = ltt(C).T; W["hlean"], W["hturn"], W["htilt"] = ltt(P).T
    rest = np.array([[-1., 0, 0], [0, 1, 0], [0, 0, -1]])                                          # the resting body of a recording looks to +Z, ours to -Z
    if b.J["head"] is not None: E = B @ b.R[:, b.J["head"]] @ rest; W["nlean"], W["nturn"], W["ntilt"] = ltt(E).T
    else: W["nlean"] = W["nturn"] = W["ntilt"] = np.zeros(n)
    for q, s in (("R", 1), ("L", -1)):
        a, e, w = (to(b.p(x + q)) for x in ("arm", "fore", "hand")); u, f = unit(e - a), unit(w - e); el = np.degrees(np.arccos((u * f).sum(1).clip(-1, 1))); y = -u; z = -(f - (f * u).sum(1, keepdims=True) * u); zz = np.cross(np.cross(y, -C[:, :, 2]), y) * -1; m = np.clip((el - 6) / 16, 0, 1)[:, None]; z = unit(unit(z) * m + unit(zz) * (1 - m)); R = np.stack([np.cross(y, z), y, z], -1); W[q + "swing"], W[q + "raise"], W[q + "twist"] = limb(s, np.einsum("nji,njk->nik", C, R)).T; W[q + "elbow"] = el
        t, kn, an = (to(b.p(x + q)) for x in ("thigh", "shin", "foot")); u, f = unit(kn - t), unit(an - kn); W[q + "thigh"] = np.degrees(np.arctan2(-u[:, 2], -u[:, 1])); W[q + "traise"] = np.degrees(np.arcsin((s * u[:, 0]).clip(-1, 1))); W[q + "knee"] = np.degrees(np.arccos((u * f).sum(1).clip(-1, 1)))
        c = (b.p("foot" + q) - line); c = to(c) * k; W[q + "fr"], W[q + "ff"] = c[:, 0], -c[:, 2]; W[q + "fu"] = (b.p("foot" + q)[:, 1] - foot0) * k
        j = b.J["toe" + q]; v = to(b.P[:, j] - b.p("foot" + q)) if j is not None else to(np.einsum("nij,j->ni", b.R[:, b.J["foot" + q]], np.array([0, 0, 1.0]))); W[q + "fyaw"] = s * np.degrees(np.arctan2(v[:, 0], -v[:, 2])); down = np.degrees(np.arctan2(-v[:, 1], np.hypot(v[:, 0], v[:, 2]))); W[q + "fpitch"] = down - np.percentile(down[W[q + "fu"] < .10] if (W[q + "fu"] < .10).sum() > 9 else down, 30)
        if j is not None:                                                                        # with the heel up the foot stands on its toes: the toes tell where it is
            T = b.P[:, j]; low = np.percentile(T[:, 1], 5); e = to(T - line) * k; flat = np.median(np.hypot(v[:, 0], v[:, 2])[W[q + "fu"] < .10]) * k if (W[q + "fu"] < .10).any() else .35; g = np.clip(W[q + "fpitch"] / 18, 0, 1); W[q + "fu"] = W[q + "fu"] * (1 - g) + (T[:, 1] - low) * k * g; W[q + "ff"] = W[q + "ff"] * (1 - g) + (-e[:, 2] - flat) * g
    for c in W: W[c] = smooth(np.unwrap(W[c], period=360) if c[-3:] not in ("up", "fr", "fu", "ff") and c not in ("right", "fwd", "up") else W[c], soft)
    return W, fast, dt


# ---------------------------------------------------------------- a gait: one average cycle
def cycles(W, fast, dt):
    """frames where the right foot lands"""
    x = smooth(W["Rff"] - W["Lff"], .12 / dt); hi = [i for i in range(3, len(x) - 3) if x[i] == x[max(0, i - int(.28 / dt)):i + int(.28 / dt) + 1].max() and x[i] > .35 * np.percentile(x, 95)]; v = np.gradient(x) ; return hi
def gait(b):
    """-> dict(speed studs/s, time, step length, C: 32 x channels) or None"""
    W, fast, dt = words(b, "travel"); hi = cycles(W, fast, dt); L = np.diff(hi)
    if not len(L): return None
    m = np.median(L); good = [(a, c) for a, c in zip(hi, hi[1:]) if abs(c - a - m) < .16 * m and fast[a:c].mean() > .75 * np.median(fast[fast > .3 * fast.max()])]; good = good[1:-1] if len(good) > 4 else good
    if not good: return None
    A = np.array([W[c] for c in CH]).T; out = []; ph = np.arange(N) / N
    for a, c in good: t = a + ph * (c - a); i = t.astype(int).clip(0, len(A) - 2); f = (t - i)[:, None]; q = A[i] * (1 - f) + A[i + 1] * f; end = A[min(c, len(A) - 1)] - A[a]; out.append(q - ph[:, None] * end)
    Q = np.median(np.array(out), 0)
    for i, c in enumerate(CH):
        if c in ("right", "fwd"): Q[:, i] -= Q[:, i].mean()
        elif c != "up" and c[1:] not in ("fr", "fu", "ff"): Q[:, i] -= 360 * np.round(Q[:, i].mean() / 360)
    return dict(speed=float(np.mean([fast[a:c].mean() for a, c in good])), time=float(np.mean([c - a for a, c in good]) * dt), cycles=len(good), C=Q)
FLIP = {"right", "turn", "tilt", "hturn", "htilt", "nturn", "ntilt"}
def other(C):
    """the same gait seen in a mirror, half a cycle later"""
    M = np.roll(C, N // 2, 0); o = np.zeros_like(C)
    for i, c in enumerate(CH):
        if c in FLIP: o[:, i] = -M[:, i]
        elif c[0] in "RL": o[:, i] = M[:, CH.index(("L" if c[0] == "R" else "R") + c[1:])] * (-1 if c[1:] == "fr" else 1)
        else: o[:, i] = M[:, i]
    return o
def even(C): return (C + other(C)) / 2
def pack(g): F = np.fft.rfft(g["C"], axis=0)[:H + 1] / N; return dict(speed=round(g["speed"], 2), time=round(g["time"], 3), F=[[round(float(v), 3) for v in np.r_[F[0].real[i], np.c_[F[1:, i].real, F[1:, i].imag].ravel()]] for i in range(len(CH))])
def unpack(d, phase):
    """a stored gait at these phases (0..1) -> dict(channel -> array)"""
    F = np.array(d["F"]); a = np.asarray(phase, float) * 2 * math.pi; o = F[:, :1] + sum(2 * (F[:, 1 + 2 * i:2 + 2 * i] * np.cos((i + 1) * a) - F[:, 2 + 2 * i:3 + 2 * i] * np.sin((i + 1) * a)) for i in range(H)); return {c: o[i] for i, c in enumerate(CH)}
_all = None
def known():
    global _all
    if _all is None: _all = json.load(open(FILE, encoding="utf-8"))
    return _all
def curve(name, phase): return unpack(known()["gaits"][name], phase)


# ---------------------------------------------------------------- a gait as keys of a spec
WALK_BIAS = 3.0                                                                                    # the line from hips to neck of a person who stands straight leans back a little
def keys(q, time, n=16, power=1.0, bob=1.0, crouch=0.0, lean=0.0, turn=1.0, sway=1.0, width=1.0, toes=0.0, stride=1.0, lift=1.0, arm=1.0, raise_=0.0, elbow=0.0, head=0.0, run=False, linear=False):
    """q: channels at n phases (curve(name, arange(n)/n)). A block body needs more than life: it has no face, no fingers and no cloth, so chest, arms and bounce are played larger (power).
    -> keys of a loop, right foot landing at 0. R6 gets its own legs (a knee it does not have is shown by the whole leg) and its own arms (nearly straight on the way back)"""
    r2 = lambda v: round(float(v), 2) + 0.0; r1 = lambda v: round(float(v), 1) + 0.0; dev = lambda c: q[c] - q[c].mean(); K = []; T = time * 60; up0 = q["up"].mean(); base = (-.06 if run else -.09) + crouch
    big = lambda c, k: q[c].mean() + dev(c) * k
    B = dict(up=base + dev("up") * 1.25 * bob * power, right=dev("right") * 1.1 * sway, fwd=dev("fwd") * .7, lean=big("lean", 1.2 * power) + WALK_BIAS + lean, turn=dev("turn") * (1.9 if not run else 1.35) * turn * power, tilt=dev("tilt") * 1.4 * sway * power)
    Hp = dict(lean=q["hlean"] * .5 + lean * .4 + (B["lean"] * .25), turn=dev("hturn") * 1.15 * turn, tilt=dev("htilt") * 1.3 * sway); Hd = dict(lean=dev("nlean") * .5 + head - lean * .3 + (4 if run else 0) + (q["nlean"].mean() - 4) * .45, turn=dev("nturn") * .5 + q["nturn"].mean() * .5, tilt=dev("ntilt") * .6 + q["ntilt"].mean() * .5)
    ks = [round(i / n * T) for i in range(n)]
    for i in range(n):
        k = dict(f=int(ks[i]), ease="linear" if linear else "auto", body={a: r2(v[i]) if a in ("up", "right", "fwd") else r1(v[i]) for a, v in B.items()}, hips={a: r1(v[i]) for a, v in Hp.items()}, head={a: r1(v[i]) for a, v in Hd.items()}); r6 = {}
        for s, sg in (("R", 1), ("L", -1)):
            sw = q[s + "swing"].mean() + dev(s + "swing")[i] * arm * power * (1.45 if not run else 1.35) + (6 if not run else 14); ra = q[s + "raise"][i] * .7 + 3 + raise_; el = max(2, q[s + "elbow"][i] * (.8 if not run else .82) + elbow); tw = np.clip(q[s + "twist"][i] * .5, -25, 25); k["arm" + s] = {"swing": r1(sw), "raise": r1(ra), "twist": r1(tw), "elbow": r1(el)}
            # a block arm that stays bent on the way back looks as if it stood still: it goes back almost straight, and folds up in front
            front = np.clip((dev(s + "swing")[i] / max(6, np.abs(dev(s + "swing")).max()) + 1) / 2, 0, 1); e6 = el * (.22 + .50 * front) if run else el * (.25 + .40 * front); r6["arm" + s] = {"swing": r1(sw * (1.12 if not run else 1.18) + (0 if not run else 10 * front - 4)), "raise": r1(min(ra, 16) if raise_ < 12 else ra), "twist": 0, "elbow": r1(e6)}
            u = max(0, q[s + "fu"][i] * lift * (1.1 if not run else 1.0) - .02); ff = q[s + "ff"][i] * stride; fr = sg * (.40 * width + np.clip(sg * dev(s + "fr")[i], -.12, .2) * .7); pi = q[s + "fpitch"][i]; pi = 0 if abs(pi) < 3 else pi * (.9 if pi > 0 else .7); k["leg" + s] = dict(foot=[r2(fr), r2(u), r2(ff)], yaw=r1(q[s + "fyaw"][i] * .6 + toes), pitch=r1(pi), slide=True)
            fly = np.clip((q[s + "fu"][i] - .07) / .22, 0, 1); knee = q[s + "knee"][i] - q[s + "knee"].min(); th = q[s + "thigh"][i] * (stride if not run else 1.0 + .35 * (stride - 1)); foot_ = math.degrees(math.atan2(ff - B["fwd"][i], 1.8)); ahead = np.clip((th + 8) / 40, 0, 1); hl = Hp["lean"][i]
            show = th - (.42 if not run else .50 - .40 * ahead) * knee if knee > 5 else foot_; a6 = foot_ * (1 - fly) + show * fly * (1.15 if run else 1.05) + ((9 + 9 * max(0, stride - 1.32) / .2) * ahead * fly if run else 0)            # one block shows thigh and shin at once: behind it is the shin that is seen, in front the thigh
            if fly > .02: r6["leg" + s] = {"swing": r1(a6 + hl), "raise": r1(2 + 3 * (width - 1)), "twist": 0, "knee": 0, "reach": r2(-min(.42, (.10 + knee * .0042) * fly * lift))}
            if run and fly > .6: k["leg" + s] = {"swing": r1((th * 1.12 + 4 * ahead) + hl), "raise": r1(2 + 3 * (width - 1)), "twist": 0, "knee": r1(max(4, q[s + "knee"][i] * (.92 + .1 * lift)))}
        k["R6"] = r6; K.append(k)
    K.append(dict(f=int(round(T)), label="seam", ease="linear" if linear else "auto")); K[0]["label"] = "contact"; K[n // 2]["label"] = "contact L"; return K


def spec(b, name, start=0.0, end=1e9, power=1.0, tol=5.0, most=26):
    """any recording (a jump, a sit, a throw) as an open spec: the frames where something turns round become keys, the rest is left to the curves"""
    W, fast, dt = words(b, "body"); i0 = max(0, int(start / dt)); i1 = min(len(b.P) - 1, int(end / dt)); n = i1 - i0; W = {c: v[i0:i1 + 1] for c, v in W.items()}; far = max(1.0, np.hypot(np.ptp(W["right"]), np.ptp(W["fwd"])))
    for c in ("right", "fwd"): W[c] = W[c] - W[c][0]
    M = np.array([W[c] * (22 if c in ("up", "right", "fwd") or c[1:] in ("fu", "ff", "fr") else (1.0 if c[1:] not in ("twist", "traise", "fyaw", "fpitch") else .35)) for c in CH]).T; K = [0, n]
    while len(K) < most:                                                                          # add the frame that straight lines between the keys miss most
        E = np.zeros(n + 1)
        for a, c in zip(K, K[1:]): x = np.arange(a, c + 1); t = (x - a) / max(1, c - a); t = t * t * (3 - 2 * t); E[a:c + 1] = np.abs(M[a:c + 1] - (M[a] * (1 - t)[:, None] + M[c] * t[:, None])).max(1)
        for k in K: E[max(0, k - 2):k + 3] = 0
        j = int(E.argmax())
        if E[j] < tol * 1.6: break
        K = sorted(K + [j])
    r2 = lambda v: round(float(v), 2) + 0.0; r1 = lambda v: round(float(v), 1) + 0.0; w = lambda c, i: float(W[c][i]); m = lambda c: float(np.median(W[c])); P = lambda c, i: m(c) + (w(c, i) - m(c)) * power; keys_ = []
    for i in K:
        k = dict(f=int(round(i * dt * 60)), body=dict(up=r2(w("up", i)), right=r2(w("right", i)), fwd=r2(w("fwd", i)), lean=r1(P("lean", i) + WALK_BIAS), turn=r1(P("turn", i)), tilt=r1(P("tilt", i))), hips=dict(lean=r1(w("hlean", i) * .6), turn=r1(w("hturn", i)), tilt=r1(w("htilt", i))), head=dict(lean=r1(w("nlean", i) - 4), turn=r1(w("nturn", i)), tilt=r1(w("ntilt", i))))
        for s in "RL":
            k["arm" + s] = {"swing": r1(P(s + "swing", i)), "raise": r1(w(s + "raise", i)), "twist": r1(np.clip(w(s + "twist", i), -100, 100)), "elbow": r1(max(2, w(s + "elbow", i)))}
            if w(s + "fu", i) < .14: k["leg" + s] = dict(foot=[r2(w(s + "fr", i)), 0, r2(w(s + "ff", i))], yaw=r1(w(s + "fyaw", i)), pitch=r1(max(0, w(s + "fpitch", i)) if abs(w(s + "fpitch", i)) > 6 else 0))
            else: k["leg" + s] = {"swing": r1(w(s + "thigh", i) + w("hlean", i) * .6), "raise": r1(np.clip(w(s + "traise", i), -5, 40)), "twist": 0, "knee": r1(max(0, w(s + "knee", i)))}
        keys_.append(k)
    return dict(name=name, kind="other", priority="Action", note="from a recording of a real person", travel=bool(far > 1.5), keys=keys_)


def teach(name, files, even_=True, also=None):
    """averages recordings of the same way of going into one curve and keeps it in assets/motion.json"""
    G = [g for g in (gait(Bvh(f)) for f in files) if g]
    if not G: raise SystemExit("no steps were found in these recordings")
    C = np.mean([even(g["C"]) if even_ else g["C"] for g in G], 0); d = pack(dict(speed=np.mean([g["speed"] for g in G]), time=np.mean([g["time"] for g in G]), C=C)); all_ = known() if os.path.isfile(FILE) else dict(gaits={}); all_["gaits"][name] = d; json.dump(all_, open(FILE, "w"), separators=(",", ":")); return tell(name, dict(speed=d["speed"], time=d["time"], C=C)) + f"  from {len(G)}"


def tell(name, g):
    q = {c: g["C"][:, i] for i, c in enumerate(CH)}; r = lambda c: q[c].max() - q[c].min()
    return (f"{name:16} {g['speed']:5.1f} studs/s  step cycle {g['time']:.2f}s  bob {r('up'):.2f}  sway {r('right'):.2f}  lean {q['lean'].mean():+5.1f}  chest turn {r('turn'):4.0f}  hips turn {r('hturn'):4.0f}  arm {q['Rswing'].min():+4.0f}..{q['Rswing'].max():+4.0f} / {q['Lswing'].min():+4.0f}..{q['Lswing'].max():+4.0f}  elbow {q['Relbow'].min():3.0f}..{q['Relbow'].max():3.0f}  knee {q['Rknee'].min():3.0f}..{q['Rknee'].max():3.0f}  stride {r('Rff'):.2f}  foot lift {r('Rfu'):.2f}")


def main(a):
    if not a or a[0] in ("-h", "--help"): print(__doc__); return 0
    if a[0] == "--table":
        for n, d in known()["gaits"].items(): print(tell(n, dict(speed=d["speed"], time=d["time"], C=np.array([unpack(d, np.arange(N) / N)[c] for c in CH]).T)))
        return 0
    opt = {a[i][2:]: a[i + 1] for i in range(len(a) - 1) if a[i].startswith("--")}; out = a[a.index("-o") + 1] if "-o" in a else "out"; files = [x for x in a if x.lower().endswith(".bvh")]
    if "teach" in opt: print(teach(opt["teach"], files, "--as-is" not in a)); return 0
    for f in files:
        b = Bvh(f); n = os.path.splitext(os.path.basename(f))[0]
        if "spec" in opt: sp = spec(b, opt["spec"], float(opt.get("start", 0)), float(opt.get("end", 1e9)), float(opt.get("power", 1))); os.makedirs(out, exist_ok=True); p = os.path.join(out, opt["spec"] + ".spec.json"); json.dump(sp, open(p, "w"), indent=1); print(p, len(sp["keys"]), "keys"); continue
        g = gait(b); print(tell(n, g) if g else f"{n:16} no steps in it; {len(b.P) * b.dt:.1f} s")
    return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
