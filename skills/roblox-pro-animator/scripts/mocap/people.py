"""Reads real people and drawn characters: 133 points of body, feet and hands (RTMW), 3D from Google's pose model, palms and fingers from Google's hand model."""
import math, os, queue
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import cv2
from nets import Detector, Pose, MODELS, OWN
from fit import KP, SEG, K, S, KI, SI, Obs, orth, between, human_skeleton

UNIT = 3.0        # metres -> studs, a person becomes about as tall as a Roblox character
# COCO whole body: 0 nose 1-2 eyes 3-4 ears 5-10 shoulders elbows wrists 11-16 hips knees ankles (left first) 17-19 left toes, heel 20-22 right, 91-111 left hand, 112-132 right hand
C = dict(shoulder=(6, 5), elbow=(8, 7), wrist=(10, 9), hip=(12, 11), knee=(14, 13), ankle=(16, 15), toe1=(20, 17), toe2=(21, 18), heel=(22, 19), ear=(4, 3), eye=(2, 1))
G = dict(shoulder=(12, 11), elbow=(14, 13), wrist=(16, 15), hip=(24, 23), knee=(26, 25), ankle=(28, 27), heel=(30, 29), toe=(32, 31), ear=(8, 7), eye=(5, 2), index=(20, 19), pinky=(18, 17))
FLIP133 = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 20, 21, 22, 17, 18, 19]+[23+16-i for i in range(17)]+[40+9-i for i in range(10)]+list(range(50, 54))+[58, 57, 56, 55, 54]+[68, 67, 66, 65, 70, 69]+[62, 61, 60, 59, 64, 63]+[77, 76, 75, 74, 73, 72, 71]+[82, 81, 80, 79, 78]+[87, 86, 85, 84, 83]+[90, 89, 88]+list(range(112, 133))+list(range(91, 112))
FLIP33 = [0, 4, 5, 6, 1, 2, 3, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 18, 17, 20, 19, 22, 21, 24, 23, 26, 25, 28, 27, 30, 29, 32, 31]


def unit(v): return v/np.linalg.norm(v, axis=-1, keepdims=True).clip(1e-9)


def frame(y, x):
    """rotation whose y axis is y and whose x axis is as close to x as possible"""
    y = unit(y); z = unit(np.cross(x, y)); return np.stack([np.cross(y, z), y, z], -1)


class People:
    def __init__(self, hands=True):
        self.det, self.w = Detector("det.onnx"), Pose("rtmw.onnx"); self.mp = self.hd = None
        try:
            import mediapipe as mp
            from mediapipe.tasks.python import vision, BaseOptions
            self.mpi = mp; buf = open(os.path.join(MODELS, "pose_heavy.task"), "rb").read(); self.lanes = max(1, min(6, (os.cpu_count() or 4)//2-1)); self.mp = queue.Queue()
            for _ in range(self.lanes): self.mp.put(vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=buf), min_pose_detection_confidence=.3, min_pose_presence_confidence=.3)))
            if hands: self.hd = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=open(os.path.join(MODELS, "hand.task"), "rb").read()), num_hands=1, min_hand_detection_confidence=.3, min_hand_presence_confidence=.3))
        except Exception as e: print("note: 3D and finger models are not available:", str(e)[:120])
        self.lift = None
        if any(os.path.isfile(os.path.join(d, "lift.onnx")) for d in (OWN, MODELS)):
            from lift import Lift
            self.lift = Lift()

    def find(self, img, f=None, most=6):
        b = self.det(img, .25); out = []
        for q in b: out.append(dict(box=list(q[:4]), score=float(q[4]), ext=float(max(q[2]-q[0], q[3]-q[1])), kp=np.array([[q[0], q[1]], [q[2], q[3]]])))
        out.sort(key=lambda q: -q["score"]*q["ext"]**.7); return out[:most]

    def body2d(self, img, box, level):
        ks = [self.w(img, box)]
        if level != "weak": k = self.w(img, box, flip=True)[FLIP133]; ks.append(k)
        if level == "super": ks += [self.w(img, box, rot=12), self.w(img, box, rot=-12, pad=1.4)]
        A = np.stack(ks); w = np.maximum(A[..., 2:], 1e-3)**2; m = (A[..., :2]*w).sum(0)/w.sum(0); d = np.sqrt((w[..., 0]*((A[..., :2]-m)**2).sum(-1)).sum(0)/w[..., 0].sum(0)); return np.concatenate([m, A[..., 2:].mean(0), d[:, None]], 1)

    def _crop(self, img, c, s, n):
        A = np.array([[s/n, 0, c[0]-s/2], [0, s/n, c[1]-s/2]]); return np.ascontiguousarray(cv2.warpAffine(img, A, (n, n), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=(0, 0, 0))[:, :, ::-1])

    def body3d(self, img, box, level):
        """33 points in studs around the hips, camera axes (x right, y up, z towards the camera); seen picture points for a sanity check"""
        if self.mp is None: return None
        c = np.array([(box[0]+box[2])/2, (box[1]+box[3])/2]); s = max(box[2]-box[0], box[3]-box[1]); out = []
        for g, fl in {"weak": [(1.25, 0)], "medium": [(1.25, 0), (1.25, 1)], "super": [(1.25, 0), (1.25, 1), (1.5, 0), (1.1, 1)]}[level]:
            im = self._crop(img, c, s*g, 384)
            if fl: im = np.ascontiguousarray(im[:, ::-1])
            lane = self.mp.get()                                  # several copies of the model work side by side
            try: r = lane.detect(self.mpi.Image(image_format=self.mpi.ImageFormat.SRGB, data=im))
            finally: self.mp.put(lane)
            if not r.pose_world_landmarks: continue
            W = np.array([[p.x, -p.y, -p.z, p.visibility] for p in r.pose_world_landmarks[0]]); P = np.array([[p.x, p.y] for p in r.pose_landmarks[0]])
            if fl: W = W[FLIP33]*[-1, 1, 1, 1]; P = P[FLIP33]*[-1, 1]+[1, 0]
            out.append(np.concatenate([W, c+(P-.5)*s*g], 1))
        if not out: return None
        A = np.stack(out); m = np.median(A, 0) if len(A) > 2 else A.mean(0); m[:, :3] *= UNIT; return np.concatenate([m, (np.linalg.norm(A[..., :3]-A[..., :3].mean(0), axis=-1).mean(0)*UNIT)[:, None]], 1)

    def hand3d(self, img, pts):
        """21 finger points (studs, camera axes) of the hand drawn by the 2D points, or None"""
        c = (pts.min(0)+pts.max(0))/2; s = max(np.ptp(pts, axis=0).max()*2.1, 24)
        if self.hd is None: return None
        r = self.hd.detect(self.mpi.Image(image_format=self.mpi.ImageFormat.SRGB, data=self._crop(img, c, s, 256)))
        if not r.hand_world_landmarks: return None
        P = np.array([[p.x, p.y] for p in r.hand_landmarks[0]]); P = c+(P-.5)*s
        if np.linalg.norm(P-pts, axis=1).mean() > .45*np.ptp(pts, axis=0).max()+4: return None                 # it found something else
        return np.array([[p.x, -p.y, -p.z] for p in r.hand_world_landmarks[0]])*UNIT, r.handedness[0][0].score


def curls(H):
    """0 straight .. 1 closed, for thumb, index, middle, ring, little"""
    out = []
    for a in (1, 5, 9, 13, 17):
        d = [unit(H[a+i+1]-H[a+i]) for i in range(3)]; bend = sum(math.acos(float(np.clip(d[i] @ d[i+1], -1, 1))) for i in range(2)); base = math.acos(float(np.clip(d[0] @ unit(H[a]-H[0]), -1, 1))); out.append(float(np.clip((bend+.7*base)/(3.6 if a > 1 else 1.7), 0, 1)))
    return out


def track(P, vid, frames, box, at=0):
    """follows one person: next box from the points just found, the detector only when lost"""
    n = len(frames); out = [None]*n; lost = np.zeros(n)
    for order in (range(at, n), range(at-1, -1, -1)):
        b = list(box) if order.step == 1 or out[at] is None else list(out[at]); v = np.zeros(4)
        for j in order:
            im = vid[frames[j]]; k = P.w(im, np.array(b)+v); g = k[:23]; ok = g[:, 2] > .35; big = max(b[2]-b[0], b[3]-b[1])
            q = [*g[ok, :2].min(0), *g[ok, :2].max(0)] if ok.sum() >= 6 else None
            if q is not None: m = .06*max(q[2]-q[0], q[3]-q[1]); q = [q[0]-m, q[1]-1.6*m, q[2]+m, q[3]+m]; q = q if .4 < max(q[2]-q[0], q[3]-q[1])/big < 2.4 else None
            if q is None:
                d = P.det(im, .25); lost[j] = 1; e = []
                if len(d): c = np.array([(b[0]+b[2])/2, (b[1]+b[3])/2]); e = [np.linalg.norm([(x[0]+x[2])/2-c[0], (x[1]+x[3])/2-c[1]])/big for x in d]
                if len(e) and min(e) < .7: q = list(d[int(np.argmin(e))][:4])
                else: q = b; lost[j] = 2                                   # nobody is there
            elif np.median(k[:17, 2]) < 1.0: lost[j] = 2
            v = .5*(np.array(q)-b); b = list(.25*np.array(b)+.75*np.array(q)); out[j] = list(q)
    return out, lost


def present(lost, at, gap=8):
    """the longest stretch around `at` in which the character can be seen; short gaps are bridged"""
    ok = lost < 2; a = b = at
    def reach(j, d):
        last = j
        while 0 <= j+d < len(ok) and abs(j+d-last) <= gap: j += d; last = j if ok[j] else last
        return last
    return reach(at, -1), reach(at, 1)+1


def clear(o, boxes):
    """the longest stretch that is one steady view of one character. A wild camera, a jump to somebody else or a scribble ends it"""
    raw = o.extra["raw"]; n = len(raw); s = np.median(raw[:, 5:17, 2], 1); s = np.array([np.median(s[max(0, i-3):i+4]) for i in range(n)]); b = np.asarray(boxes, float); c = (b[:, :2]+b[:, 2:])/2; h = np.maximum(1, (b[:, 2:]-b[:, :2]).max(1))
    x = raw[:, 5:17]; jump = np.concatenate([[0], np.median(np.linalg.norm(np.diff(x[..., :2], axis=0), axis=-1), 1)/np.minimum(h[1:], h[:-1])]); grow = np.concatenate([[1], np.maximum(h[1:]/h[:-1], h[:-1]/h[1:])])
    bad = s < max(1.0, .45*np.percentile(s, 80)); cut = (jump > .45) | (grow > 1.5); best, a = (0, 0), None
    for i in range(n+1):
        if i == n or bad[i] or cut[i]:
            if a is not None and i-a > best[1]-best[0]: best = (a, i)
            a = i if i < n and not bad[i] else None
        elif a is None: a = i
    return best


def unseen(o, w, h):
    """which limbs the picture never really shows, as words for the user"""
    raw = o.extra["raw"][:, :17]; out = (raw[..., 0] < 2) | (raw[..., 0] > w-3) | (raw[..., 1] < 2) | (raw[..., 1] > h-3) | (raw[..., 2] < 1.0); f = out.mean(0)
    return [n for n, k in (("legs", (13, 14, 15, 16)), ("right arm", (8, 10)), ("left arm", (7, 9)), ("head", (0, 1, 2))) if f[list(k)].mean() > .5]


def look(P, vid, frames, boxes, f, level, say=None):
    """-> Obs with skeleton lengths in extra['bones'], palm rotations in extra['hands'], finger curls in extra['curl']"""
    n = len(frames); w, h = vid.w, vid.h; kp, sig = np.full((n, K, 2), np.nan), np.full((n, K), np.inf); W3 = np.full((n, 33, 3), np.nan); conf = np.zeros((n, 33)); A = np.tile(np.eye(3), (n, 1, 1)); H, hw, curl = np.tile(np.eye(3), (n, 2, 1, 1)), np.zeros((n, 2)), np.full((n, 2, 5), np.nan); raw = np.zeros((n, 133, 4)); size = np.zeros(n); fingers = [[None, None] for _ in range(n)]
    if P.mp is not None:
        with ThreadPoolExecutor(P.lanes) as ex: deep = list(ex.map(lambda j: P.body3d(vid[frames[j]], boxes[j], level), range(n)))
    else: deep = [None]*n
    for j in range(n):
        im = vid[frames[j]]; b = boxes[j]; g = raw[j] = P.body2d(im, b, level); size[j] = s = max(b[2]-b[0], b[3]-b[1]); c = np.array([(b[0]+b[2])/2, (b[1]+b[3])/2]); A[j] = between(np.array([0, 0, -1.]), np.array([(c[0]-w/2)/f, (h/2-c[1])/f, -1.]))
        def put(k, ids, spread=1.0):
            ids = list(ids); q = g[ids]; cf = q[:, 2].min()
            if cf < .18: return
            m_ = q[:, :2].mean(0); spread *= 5 if min(m_[0], w-m_[0], m_[1], h-m_[1]) < .02*max(w, h) else 1      # a joint found on the very edge usually lies outside the picture
            kp[j, KI[k]] = m_; sig[j, KI[k]] = s*(.006+.012*max(0, .75-cf)/.5)*spread+q[:, 3].mean()
        for i, sd in enumerate("RL"):
            put("shoulder"+sd, [C["shoulder"][i]]); put("elbow"+sd, [C["elbow"][i]]); put("hand"+sd, [C["wrist"][i]]); put("hip"+sd, [C["hip"][i]], 1.8); put("knee"+sd, [C["knee"][i]]); put("sole"+sd, [C["heel"][i]], 1.2); put("toe"+sd, [C["toe1"][i], C["toe2"][i]], 1.2)
        put("head", C["ear"], 1.6); put("nose", [0], 1.6)
        m = deep[j]
        if m is not None:
            ids = [11, 12, 23, 24, 25, 26]; to = [5, 6, 11, 12, 13, 14]; e = np.linalg.norm(m[ids, 4:6]-g[to, :2], axis=1); e2 = np.linalg.norm(m[ids, 4:6]-g[[6, 5, 12, 11, 14, 13], :2], axis=1); good = g[to, 2] > .3
            if good.any() and np.median(e[good]) < .13*s and np.median(e[good]) <= np.median(e2[good])+.01*s: W3[j] = m[:, :3] @ A[j].T; conf[j] = np.clip(m[:, 3], .05, 1)/(1+m[:, 6]/.35)
        if level != "weak":
            for i, o in enumerate((112, 91)):
                q = g[o:o+21]
                if np.median(q[:, 2]) < .25 or np.ptp(q[:, :2], axis=0).max() < 9: continue
                r = P.hand3d(im, q[:, :2])
                if r is None: continue
                X = r[0] @ A[j].T; y = X[0]-X[9]; z = X[17]-X[5]; x = np.cross(y, z); H[j, i] = frame(y, x); hw[j, i] = min(1, r[1])*min(1, float(np.median(q[:, 2]))/.6); curl[j, i] = curls(X); fingers[j][i] = X
        if say: say((j+1)/n)
    lifted = None
    if P.lift is not None: lifted = P.lift(raw, size, w, h, A, f)
    seg, rs, z, zs = segments(W3, conf); seen = np.isfinite(W3[:, 0, 0]).mean()
    if lifted is not None:
        L, lr, lz, lzs = lifted
        if seen < .5: seg, rs, z, zs = L, lr, lz, lzs
        else: a, b = 1/rs**2, .35/lr**2; mix = np.where(np.isfinite(rs), a, 0); seg = orth(np.where(np.isfinite(rs)[..., None, None], seg, 0)*mix[..., None, None]+L*b[..., None, None]); rs = 1/np.sqrt(mix+b); fill = ~np.isfinite(zs); z = np.where(fill, lz, z); zs = np.where(fill, lzs, zs)
    return Obs(vid.t[frames]-vid.t[frames[0]], kp, sig, z, zs, seg, rs, w, h, None, dict(bones=bones(W3, conf), hands=(H, hw), curl=curl, seen=float(seen), raw=raw, fingers=fingers))


def bones(W, conf):
    """this person's own proportions, left and right averaged"""
    std = dict(hips=.62, shoulders=1.05, spine=1.5, neck=.35, head=.62, upperArm=.86, lowerArm=.78, thigh=1.28, shin=1.26, ankle=.2, foot=.5); ok = np.isfinite(W[:, 0, 0])
    if ok.sum() < 3: return std
    X = W[ok]; d = lambda a, b: np.linalg.norm(X[:, a]-X[:, b], axis=1); m = lambda n, a, b: float(np.median(np.concatenate([d(G[a][0], G[b][0]), d(G[a][1], G[b][1])]))); mid = lambda a: (X[:, G[a][0]]+X[:, G[a][1]])/2; q = dict(std)
    q.update(hips=float(np.median(d(24, 23))), shoulders=float(np.median(d(12, 11))), spine=float(np.median(np.linalg.norm(mid("shoulder")-mid("hip"), axis=1))), upperArm=m("", "shoulder", "elbow"), lowerArm=m("", "elbow", "wrist"), thigh=m("", "hip", "knee"), shin=m("", "knee", "ankle")); nk = float(np.median(np.linalg.norm(mid("ear")-mid("shoulder"), axis=1))); q["neck"], q["head"] = nk*.62, max(.5, nk*.75); q["foot"] = float(np.clip(m("", "heel", "toe")*.8, .3, .8)); t = (std["thigh"]+std["shin"]+std["spine"])/(q["thigh"]+q["shin"]+q["spine"]); return {a: float(np.clip(v*t, std[a]*.6, std[a]*1.6)) for a, v in q.items()}


def segments(W, conf):
    """33 world points -> rotation of every body part, with how sure it is"""
    n = len(W); seg, rs = np.tile(np.eye(3), (n, S, 1, 1)), np.full((n, S), np.inf); z, zs = np.zeros((n, K)), np.full((n, K), np.inf); ok = np.isfinite(W[:, 0, 0]); X = np.nan_to_num(W); P = lambda a, i: X[:, G[a][i]]; Cn = lambda a, i: conf[:, G[a][i]]
    if not ok.any(): return seg, rs, z, zs
    mid = lambda a: (P(a, 0)+P(a, 1))/2; spine = mid("shoulder")-mid("hip"); spine[~ok] = [0, 1, 0]; body = np.minimum(np.minimum(Cn("shoulder", 0), Cn("shoulder", 1)), .99)
    def put(s, R, r): seg[ok, SI[s]] = R[ok]; rs[ok, SI[s]] = r[ok] if np.ndim(r) else r
    put("pelvis", frame(spine, P("hip", 0)-P("hip", 1)), .28/np.maximum(.3, body)); put("chest", frame(spine, P("shoulder", 0)-P("shoulder", 1)), .24/np.maximum(.3, body))
    ex = unit(P("ear", 0)-P("ear", 1)); fw = unit(X[:, 0]-mid("ear")); up = np.cross(-fw, ex); fw = unit(fw+up*.2)          # the nose sits lower than the ears
    put("head", frame(np.cross(-fw, ex), ex), .3/np.maximum(.3, np.minimum(Cn("ear", 0), Cn("ear", 1))+.2))
    for i, sd in enumerate("RL"):
        for a, b, c, up_, lo_, sg in (("shoulder", "elbow", "wrist", "upperArm", "lowerArm", 1), ("hip", "knee", "ankle", "upperLeg", "lowerLeg", -1)):
            d1, d2 = unit(P(b, i)-P(a, i)), unit(P(c, i)-P(b, i)); ax = np.cross(d1, d2)*sg; bend = np.linalg.norm(ax, axis=1); ref = seg[:, SI["chest" if sg > 0 else "pelvis"], :, 0]; k = np.clip((bend-.12)/.35, 0, 1)[:, None]
            if sg < 0: k = k*((ax*ref).sum(-1) > -.2*bend)[:, None]                                       # a knee never bends forwards
            x = ax/np.maximum(bend, 1e-6)[:, None]*k+ref*(1-k)*.8; cf = np.minimum(np.minimum(Cn(a, i), Cn(b, i)), Cn(c, i)); r = .26/np.maximum(.2, cf)*(1+.9*(1-k[:, 0])); put(up_+sd, frame(-d1, x), r); put(lo_+sd, frame(-d2, x), r)
        toe = P("toe", i)-P("heel", i); shin = seg[:, SI["lowerLeg"+sd]]; zf = -unit(toe); x = np.cross(shin[:, :, 1], zf); put("foot"+sd, np.stack([unit(x), unit(np.cross(zf, unit(x))), zf], -1), .4/np.maximum(.2, np.minimum(Cn("toe", i), Cn("heel", i))))
        for k, a in (("shoulder", "shoulder"), ("elbow", "elbow"), ("hand", "wrist"), ("hip", "hip"), ("knee", "knee"), ("sole", "heel"), ("toe", "toe")): z[ok, KI[k+sd]] = P(a, i)[ok, 2]; zs[ok, KI[k+sd]] = .22/np.maximum(.2, Cn(a, i)[ok])
    z[ok, KI["nose"]] = X[ok, 0, 2]; zs[ok, KI["nose"]] = .3; return seg, rs, z, zs


def level_up(fit):
    """which way is up when nothing says it. Most cameras are held nearly level, and a body that stands still balances over its feet: trust the body only as far as its own frames agree"""
    X = fit.points(); a, b = X[:, KI["soleR"]], X[:, KI["soleL"]]; foot = (a+b)/2; v = X[:, KI["neck"]]-foot; L = np.linalg.norm(v, axis=1); stand = (L > .92*np.percentile(L, 95)) & (np.abs(a[:, 1]-b[:, 1]) < .18*L)
    if stand.sum() < 4: return np.array([0, 1., 0]), 0.0
    q = np.degrees(np.arctan2(v[stand, 2], v[stand, 1])); p = float(np.median(q)); own = 9+1.5*float(np.median(np.abs(q-p)))+12*(1-min(1, stand.mean()/.5)); p = float(np.clip(p*64/(64+own**2), -20, 20)); r = math.radians(p); return np.array([0, math.cos(r), math.sin(r)]), p


def skeleton(obs): return human_skeleton(obs.extra["bones"])
