"""Fits a moving 3D skeleton to what was seen in the video, over all frames together.

Every point of the body is  root + sum over body parts of (rotation of the part @ constant offset),
so the whole clip is one smooth problem with exact gradients and no heavy libraries.

Camera space: x right, y up, the camera looks along -z.  Pictures: pixels, y down."""
import math, os, sys, warnings
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import core

KP = ["head", "crown", "neck", "chest", "pelvis", "shoulderR", "shoulderL", "elbowR", "elbowL", "handR", "handL", "hipR", "hipL", "kneeR", "kneeL",
      "soleR", "soleL", "nose", "toeR", "toeL"]
SEG = ["head", "chest", "pelvis", "upperArmR", "upperArmL", "lowerArmR", "lowerArmL", "upperLegR", "upperLegL", "lowerLegR", "lowerLegL", "footR", "footL"]
KI, SI = {k: i for i, k in enumerate(KP)}, {s: i for i, s in enumerate(SEG)}
K, S = len(KP), len(SEG)
FLIP_KP = [0, 1, 2, 3, 4, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 17, 19, 18]
FLIP_SEG = [0, 1, 2, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11]
R15SEG = {"Head": "head", "UpperTorso": "chest", "LowerTorso": "pelvis", "RightUpperArm": "upperArmR", "LeftUpperArm": "upperArmL", "RightLowerArm": "lowerArmR", "LeftLowerArm": "lowerArmL",
          "RightHand": "lowerArmR", "LeftHand": "lowerArmL", "RightUpperLeg": "upperLegR", "LeftUpperLeg": "upperLegL", "RightLowerLeg": "lowerLegR", "LeftLowerLeg": "lowerLegL", "RightFoot": "footR", "LeftFoot": "footL"}
PARTS_OF = {"head": ["head", "crown", "neck", "nose"], "chest": ["chest", "shoulderR", "shoulderL"], "hips": ["pelvis", "hipR", "hipL"], "right hand": ["elbowR", "handR"], "left hand": ["elbowL", "handL"],
            "right leg": ["kneeR", "soleR", "toeR"], "left leg": ["kneeL", "soleL", "toeL"]}


# ---------------------------------------------------------------- small vectorised rotation kit
def exp3(w):
    a = np.linalg.norm(w, axis=-1)[..., None, None]; W = np.zeros(w.shape[:-1]+(3, 3)); W[..., 0, 1], W[..., 0, 2], W[..., 1, 2] = -w[..., 2], w[..., 1], -w[..., 0]; W = W-np.swapaxes(W, -1, -2)
    s = np.where(a < 1e-6, 1-a*a/6, np.sin(a)/np.maximum(a, 1e-12)); c = np.where(a < 1e-6, .5-a*a/24, (1-np.cos(a))/np.maximum(a, 1e-12)**2); return np.eye(3)+s*W+c*(W @ W)


def orth(M):
    """nearest rotation"""
    U, _, V = np.linalg.svd(M); d = np.sign(np.linalg.det(U @ V)); U = U.copy(); U[..., :, 2] *= d[..., None]; return U @ V


def angle(A, B): return np.degrees(np.arccos(np.clip((np.einsum("...ij,...ij->...", A, B)-1)/2, -1, 1)))


def between(a, b):
    """shortest rotation taking direction a to direction b"""
    a = a/np.linalg.norm(a, axis=-1, keepdims=True).clip(1e-9); b = b/np.linalg.norm(b, axis=-1, keepdims=True).clip(1e-9); v = np.cross(a, b); c = np.sum(a*b, -1); s = np.linalg.norm(v, axis=-1)
    ax = np.where(s[..., None] > 1e-7, v/np.maximum(s, 1e-7)[..., None], np.array([1., 0, 0])); return exp3(ax*np.arctan2(s, c)[..., None])


def to_quat(R):
    sh = R.shape[:-2]; q = np.array([core.q_from_m(m) for m in R.reshape(-1, 3, 3)]).reshape(*sh, 4); q = q.copy()
    for i in range(1, len(q)): f = np.sum(q[i]*q[i-1], -1, keepdims=True) < 0; q[i] = np.where(f, -q[i], q[i])
    return q


def from_quat(q):
    q = q/np.linalg.norm(q, axis=-1, keepdims=True); w, x, y, z = np.moveaxis(q, -1, 0)
    return np.stack([1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w), 2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w), 2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)], -1).reshape(*q.shape[:-1], 3, 3)


# ---------------------------------------------------------------- skeletons
SOLES = [KI["soleR"], KI["soleL"]]
MASS = np.zeros(K)                                  # share of the body's weight that hangs on each key point
for _k, _w in dict(head=.08, chest=.24, pelvis=.26, elbowR=.03, elbowL=.03, handR=.02, handL=.02, hipR=.08, hipL=.08, kneeR=.06, kneeL=.06, soleR=.02, soleL=.02).items(): MASS[KI[_k]] = _w


def _points(kind, rig, P):
    """key points from part rotations P[part] (any 3x3 matrices, the map is linear); root part centre at the origin"""
    v = lambda *a: np.array(a, float)
    if kind == "R6":
        T, H, AR, AL, LR, LL = (P[n] for n in ("Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg")); h = T @ v(0, 1, 0)+H @ v(0, .52, 0); out = {}
        out.update(head=h, crown=h+H @ v(0, .6, 0), neck=h-H @ v(0, .6, 0), nose=h-H @ v(0, 0, .6), chest=T @ v(0, .3, 0), pelvis=T @ v(0, -1, 0))
        for s, A, L, n in ((1, AR, LR, "R"), (-1, AL, LL, "L")):
            a = T @ v(s*1.5, .5, 0)-A @ v(0, .5, 0); l = T @ v(s*.5, -1, 0)-L @ v(0, 1, 0)
            out.update({"shoulder"+n: a+A @ v(0, .5, 0), "elbow"+n: a, "hand"+n: a-A @ v(0, 1, 0), "hip"+n: l+L @ v(0, 1, 0), "knee"+n: l, "sole"+n: l-L @ v(0, 1, 0), "toe"+n: l-L @ v(0, 1, .5)})
        return out
    J, Z = rig.joints, rig.parts; pos = {"LowerTorso": np.zeros(3)}
    for p in rig.order:
        if p == "LowerTorso": continue
        j = J[p]; q = j["parent"]; pos[p] = pos[q]+P[q] @ j["c0"][:3, 3]-P[p] @ j["c1"][:3, 3]
    at = lambda p, x, y, z: pos[p]+P[p] @ (Z[p]*v(x, y, z)/2); jt = lambda p: pos[p]+P[p] @ J[p]["c1"][:3, 3]
    out = dict(head=pos["Head"], crown=at("Head", 0, 1, 0), neck=at("Head", 0, -1, 0), nose=at("Head", 0, 0, -1), chest=pos["UpperTorso"], pelvis=at("LowerTorso", 0, -1, 0))
    for n, w in (("R", "Right"), ("L", "Left")):
        c = J[w+"UpperArm"]["c1"][:3, 3]*v(0, 1, 1); out.update({"shoulder"+n: pos[w+"UpperArm"]+P[w+"UpperArm"] @ c, "elbow"+n: jt(w+"LowerArm"), "hand"+n: at(w+"Hand", 0, -1, 0), "hip"+n: jt(w+"UpperLeg"),
                                                           "knee"+n: jt(w+"LowerLeg"), "sole"+n: at(w+"Foot", 0, -1, 0), "toe"+n: at(w+"Foot", 0, -1, -1)})
    return out


# professionals lift the block arms of R6 off the shoulder and lay them where a forearm would be: D (T, right/left, 3) is how far, in studs, seen from the torso
ARM_KP = [[KI["shoulder"+s], KI["elbow"+s], KI["hand"+s]] for s in "RL"]
R6SEG = {"Torso": ("chest", "pelvis"), "Head": ("head",), "Right Arm": ("upperArmR", "lowerArmR"), "Left Arm": ("upperArmL", "lowerArmL"), "Right Leg": ("upperLegR", "lowerLegR", "footR"), "Left Leg": ("upperLegL", "lowerLegL", "footL")}


class Skeleton:
    """offsets O[point, part, xyz]; tie: parts that move as one block (R6); L: log sizes per part and axis, same left and right"""
    def __init__(self, kind="R15", rig=None):
        self.kind = kind; rig = rig or core.Rig.load(kind); self.rig = rig; names = list(rig.parts); O = np.zeros((K, S, 3)); zero = {n: np.zeros((3, 3)) for n in names}
        for p in names:
            if p == rig.root: continue
            segs = [SI[x] for x in (R6SEG[p] if kind == "R6" else (R15SEG[p],))]
            for ax in range(3):
                Q = dict(zero); M = np.zeros((3, 3)); M[0, ax] = 1; Q[p] = M; pts = _points(kind, rig, Q)
                for k in KP: O[KI[k], segs[0], ax] += pts[k][0]
        self.O0 = O; self.tie = [[SI[x] for x in t] for t in R6SEG.values()] if kind == "R6" else []
        self.sym = [0, 1, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7]; self.L = np.zeros((8, 3))

    def offsets(self): return self.O0*np.exp(self.L[self.sym])[None]

    def points(self, R, root, D=None):
        X = root[:, None]+np.einsum("tsij,ksj->tki", R, self.offsets())
        if D is not None:
            for i, k in enumerate(ARM_KP): X[:, k] += np.einsum("tij,tj->ti", R[:, SI["chest"]], D[:, i])[:, None]
        return X

    def height(self): return 5.2


def human_skeleton(length):
    """a person: length = dict of measured bone lengths (any unit), drawn on the R15 joint layout"""
    sk = Skeleton("R15"); O = np.zeros((K, S, 3)); g = length; hw, sw = g["hips"]/2, g["shoulders"]/2; ch, pe, he = SI["chest"], SI["pelvis"], SI["head"]; low, up = g["spine"]*.42, g["spine"]*.58
    def put(k, *terms):
        for s, v in terms: O[KI[k], s] += np.array(v, float)
    body = ((pe, (0, low, 0)),); put("chest", *body, (ch, (0, up*.45, 0))); put("pelvis", (pe, (0, -.12*low, 0))); neck = body+((ch, (0, up+g["neck"]*.45, 0)),); put("neck", *neck); h = neck+((he, (0, g["neck"]*.55+g["head"]*.5, 0)),); put("head", *h); put("crown", *h, (he, (0, g["head"]*.62, 0))); put("nose", *h, (he, (0, -.05*g["head"], -g["head"]*.55)))
    for n, s in (("R", 1), ("L", -1)):
        a = body+((ch, (s*sw, up, 0)),); u, l, th, sh, f = (SI[x+n] for x in ("upperArm", "lowerArm", "upperLeg", "lowerLeg", "foot")); put("shoulder"+n, *a); e = a+((u, (0, -g["upperArm"], 0)),); put("elbow"+n, *e); put("hand"+n, *e, (l, (0, -g["lowerArm"], 0)))
        p = ((pe, (s*hw, 0, 0)),); put("hip"+n, *p); k = p+((th, (0, -g["thigh"], 0)),); put("knee"+n, *k); an = k+((sh, (0, -g["shin"], 0)),); put("sole"+n, *an, (f, (0, -g["ankle"], 0))); put("toe"+n, *an, (f, (0, -g["ankle"], -g["foot"])))
    sk.O0 = O; sk.kind = "human"; return sk


# ---------------------------------------------------------------- observations
class Obs:
    """what was seen: t seconds; kp pixels (T,K,2) with sig (pixels, inf = not seen); z depth to the root part in body units (towards the camera +) with zs;
    seg part rotations in camera space (T,S,3,3) with rs (radians, inf = unknown); up (T,3) direction of 'up' in camera space; w, h of the picture"""
    def __init__(self, t, kp, sig, z, zs, seg, rs, w, h, up=None, extra=None):
        self.t, self.kp, self.sig, self.z, self.zs, self.seg, self.rs, self.w, self.h, self.up, self.extra = np.asarray(t, float), kp, sig, z, zs, seg, rs, w, h, up, extra or {}


def default_focal(w, h, roblox): return max(h, w*9/16)/2/math.tan(math.radians(35)) if roblox else 1.15*max(w, h)


def solve_root(X, uv, f, w):
    """position of the body in front of the camera, frame by frame (weighted least squares). uv centred, y up"""
    T = len(X); A = np.zeros((T, 3, 3)); b = np.zeros((T, 3))
    for c in (0, 1):
        a = np.zeros(X.shape[:2]+(3,)); a[..., c] = f; a[..., 2] = uv[..., c]; r = -(f*X[..., c]+uv[..., c]*X[..., 2]); A += np.einsum("tk,tki,tkj->tij", w, a, a); b += np.einsum("tk,tki,tk->ti", w, a, r)
    return np.linalg.solve(A+np.eye(3)*1e-9*np.trace(A, axis1=1, axis2=2)[:, None, None], b[..., None])[..., 0]


def _rob(r2, d):
    """soft clipping of outliers: value and weight"""
    s = np.sqrt(1+r2/d**2); return d*d*(s-1), .5/s


def _log(M):
    """rotation matrices -> rotation vectors"""
    c = np.clip((np.trace(M, axis1=-2, axis2=-1)-1)/2, -1, 1); a = np.arccos(c); v = np.stack([M[..., 2, 1]-M[..., 1, 2], M[..., 0, 2]-M[..., 2, 0], M[..., 1, 0]-M[..., 0, 1]], -1); return v*(a/np.maximum(2*np.sin(a), 1e-6))[..., None]


def doubt(o, longest=3, least=32.0):
    """3D readings that flip away and back within a few frames get little say; the picture points decide there. -> frames touched"""
    T, R = len(o.t), o.seg; rs = np.where(np.isfinite(o.rs), o.rs, np.inf); bad = np.zeros((T, S), bool)
    for k in range(1, longest+1):
        A, B = R[:T-k-1], R[k+1:]
        if not len(A): break
        gap = angle(A, B); w = _log(np.swapaxes(A, 2, 3) @ B); ok = np.isfinite(rs[:T-k-1]) & np.isfinite(rs[k+1:]) & (gap < 60)
        for i in range(k):
            u = ((o.t[1+i:T-k+i]-o.t[:T-k-1])/(o.t[k+1:]-o.t[:T-k-1]))[:, None, None]; bad[1+i:T-k+i] |= ok & (angle(R[1+i:T-k+i], A @ exp3(w*u)) > np.maximum(least, 1.8*gap))
    if not bad.any(): return 0
    o.rs = np.where(bad, rs*7, rs); many = bad[:, [SI["chest"], SI["pelvis"], SI["upperArmR"], SI["upperArmL"], SI["upperLegR"], SI["upperLegL"]]].sum(1) >= 2; o.zs = np.where(many[:, None], o.zs*6, o.zs); return int(bad.any(1).sum())


class Fit:
    def __init__(self, obs, skel, focal=None, fixed_focal=False, smooth=1.0):
        self.doubted = doubt(obs)
        self.o, self.sk, self.smooth = obs, skel, smooth; o = obs; self.f = float(focal or default_focal(o.w, o.h, skel.kind != "human")); self.fixed = fixed_focal
        self.uv = np.stack([o.kp[..., 0]-o.w/2, o.h/2-o.kp[..., 1]], -1); self.wk = np.where(np.isfinite(o.sig), 1/np.maximum(o.sig, 1e-3), 0.0); self.wk[~np.isfinite(self.uv).all(-1)] = 0; self.uv = np.nan_to_num(self.uv)
        self.wr = np.where(np.isfinite(o.rs), 1/np.maximum(o.rs, 1e-3), 0.0); self.wz = np.where(np.isfinite(o.zs), 1/np.maximum(o.zs, 1e-3), 0.0); self.R = self._start(); self.dt = np.maximum(np.diff(o.t), 1e-4)
        self.unit = float(np.median(self.dt)); X = self.sk.points(self.R, np.zeros((len(o.t), 3))); w = self.wk**2+1e-12; self.D = None
        if skel.kind == "R6": w = w.copy(); w[:, sum(ARM_KP, [])] = 1e-12
        self.root = solve_root(X, self.uv, self.f, w); self._fix_depth()
        if skel.kind == "R6": self.D = self._slip()
        with np.errstate(all="ignore"), warnings.catch_warnings(): warnings.simplefilter("ignore"); self.carry()

    def carry(self):
        """from the picture alone: which feet carry the body, and how quietly it stands (1 = still, 0 = in full swing)"""
        t = self.o.t; T = len(t); q = np.where(self.wk[..., None] > 0, self.uv, np.nan); tall = np.nanpercentile(np.nanmax(q[..., 1], 1)-np.nanmin(q[..., 1], 1), 80); s = q[:, SOLES]; hips = np.nanmean(q[:, [KI["hipR"], KI["hipL"]]], 1); k = max(1, int(round(.08/self.unit)))
        def speed(x): y = np.full(x.shape[:-1], np.nan); y[k:-k] = np.linalg.norm(x[2*k:]-x[:-2*k], axis=-1)/(t[2*k:]-t[:-2*k]).reshape((-1,)+(1,)*(x.ndim-2))/tall; y[:k], y[-k:] = y[k], y[-k-1]; return y
        if T < 2*k+3 or not np.isfinite(tall): self.bear = None; return
        low = np.nanmin(s[..., 1], 1); on = (s[..., 1] < low[:, None]+.06*tall) & (speed(s) < .25); near = np.array([np.nanpercentile(low[max(0, i-3*k):i+3*k+1], 20) for i in range(T)]); on &= (s[..., 1] < near[:, None]+.08*tall)
        calm = np.nan_to_num(np.clip(1.6-speed(hips)/.35, 0, 1)); self.bear = (on, calm*on.any(1))

    def _start(self):
        """rotation guesses, with badly seen frames filled from their neighbours"""
        o = self.o; T = len(o.t); w = self.wr**2; R = np.zeros((T, S, 3, 3)); tt = o.t
        for s in range(S):
            for span in (.02, .08, .3, 2.0):
                k = np.exp(-np.abs(tt[:, None]-tt[None])/span)*w[None, :, s]; need = np.arange(T) if span == .02 else np.where(k.sum(1) >= 0)[0]
                M = np.einsum("tu,uij->tij", k, o.seg[:, s]); ok = np.linalg.svd(M, compute_uv=False)[:, 1] > 1e-9
                if span == .02: R[ok, s] = orth(M[ok]); miss = ~ok
                else: g = miss & ok; R[g, s] = orth(M[g]); miss &= ~ok
                if not miss.any(): break
            R[np.linalg.det(R[:, s]) < .5, s] = np.eye(3)
        return self._tie(R)

    def _slip(self):
        """first guess of where the block arms are, frame by frame, from their own points in the picture"""
        T = len(self.o.t); X = self.sk.points(self.R, self.root); C = self.R[:, SI["chest"]]; D = np.zeros((T, 2, 3)); f = self.f
        for i, k in enumerate(ARM_KP):
            P, uv, wk, wz = X[:, k], self.uv[:, k], self.wk[:, k], self.wz[:, k]; dep = np.maximum(-P[..., 2], .3); A = np.tile(np.eye(3)*.8, (T, 1, 1)); b = np.zeros((T, 3))
            for c in (0, 1):
                a = np.zeros(P.shape); a[..., c] = f; a[..., 2] = uv[..., c]; a = a*(wk/dep)[..., None]; q = -(f*P[..., c]+uv[..., c]*P[..., 2])*wk/dep; A += np.einsum("tki,tkj->tij", a, a); b += np.einsum("tki,tk->ti", a, q)
            A[:, 2, 2] += (wz**2).sum(1); b[:, 2] += (wz**2*(self.o.z[:, k]+self.root[:, None, 2]-P[..., 2])).sum(1); D[:, i] = np.einsum("tji,tj->ti", C, np.linalg.solve(A, b[..., None])[..., 0])
        if T > 4: q = np.concatenate([D[:1], D[:1], D, D[-1:], D[-1:]]); D = np.median(np.stack([q[j:T+j] for j in range(5)]), 0)
        return D*np.minimum(1, 1.8/np.maximum(np.linalg.norm(D, axis=-1, keepdims=True), 1e-9))

    def _tie(self, R):
        for t in self.sk.tie: M = orth((R[:, t]*(self.wr[:, t]**2+1e-6)[..., None, None]).sum(1)); R[:, t] = M[:, None]
        return R

    def _fix_depth(self):
        """positions of frames that saw too little, or that jump far away for a moment, come from their neighbours"""
        z = self.root[:, 2]; T = len(z); few = (self.wk > 0).sum(1) < 6; ok = (z < -.5) & ~few
        if not ok.any(): self.root[:] = [0, 0, -15]; return
        lz = np.log(np.maximum(-z, 1e-3)); med = np.array([np.median(lz[max(0, i-8):i+9][ok[max(0, i-8):i+9]]) if ok[max(0, i-8):i+9].any() else np.median(lz[ok]) for i in range(T)]); ok &= np.abs(lz-med) < .22
        if not ok.any(): ok = z < -.5
        t = self.o.t; self.root = np.stack([np.interp(t, t[ok], self.root[ok, i]) for i in range(3)], 1)

    def energy(self, R, root, f, L, W, away=None):
        o, sk = self.o, self.sk; T = len(o.t); O = sk.O0*np.exp(L[sk.sym])[None]; X = root[:, None]+np.einsum("tsij,ksj->tki", R, O); C = R[:, SI["chest"]]
        if away is not None:
            for i, k in enumerate(ARM_KP): X[:, k] += np.einsum("tij,tj->ti", C, away[:, i])[:, None]
        gX = np.zeros_like(X); GR = np.zeros_like(R); E = {}
        # pictures
        d = np.minimum(X[..., 2], -.3); p = f*X[..., :2]/-d[..., None]; r = (p-self.uv)*self.wk[..., None]; e, w = _rob((r**2).sum(-1), W.get("out", 3.0)); n = max(1, T*K); a = W["kp"]/n; E["kp"] = e.sum()*a; g = 2*a*w[..., None]*r*self.wk[..., None]
        gX[..., :2] += g*f/-d[..., None]; gX[..., 2] += (g*X[..., :2]).sum(-1)*f/d**2; gf = (g*X[..., :2]/-d[..., None]).sum()
        # depth inside the body
        dz = (X[..., 2]-root[:, None, 2]-o.z)*self.wz; e, w = _rob(dz**2, 1.0); a = W["z"]/n; E["z"] = e.sum()*a; g = 2*a*w*dz*self.wz; gX[..., 2] += g; groot = -np.stack([np.zeros(T), np.zeros(T), g.sum(1)], 1)
        # part directions
        D = (R-o.seg)*self.wr[..., None, None]; e, w = _rob((D**2).sum((-1, -2)), 1.5); a = W["rot"]/(T*S); E["rot"] = e.sum()*a; GR += 2*a*(w*self.wr)[..., None, None]*D
        # knees and elbows are hinges that bend one way
        a = W["hinge"]/T
        for up, lo, sg in ((3, 5, 1), (4, 6, 1), (7, 9, -1), (8, 10, -1)):
            h = R[:, lo, :, 0]-R[:, up, :, 0]; E["hinge"] = E.get("hinge", 0)+a*(h**2).sum(); GR[:, lo, :, 0] += 2*a*h; GR[:, up, :, 0] -= 2*a*h
            q = sg*(R[:, lo, :, 1]*R[:, up, :, 2]).sum(-1); v = np.minimum(q, 0); E["hinge"] += 4*a*(v**2).sum(); GR[:, lo, :, 1] += 8*a*sg*v[:, None]*R[:, up, :, 2]; GR[:, up, :, 2] += 8*a*sg*v[:, None]*R[:, lo, :, 1]
        # an ankle nods; it hardly rolls: heel and toe alone cannot tell which side of the foot is up
        a = W["hinge"]*.8/T
        for up, lo in ((9, 11), (10, 12)):
            h = R[:, lo, :, 0]-R[:, up, :, 0]; E["hinge"] += a*(h**2).sum(); GR[:, lo, :, 0] += 2*a*h; GR[:, up, :, 0] -= 2*a*h
        # one picture hides depth, gravity does not: a body that stands quietly has its weight above the feet that carry it
        if getattr(self, "bear", None) is not None and W.get("stand", 0) > 0:
            on, calm = self.bear; tall = self.body_size(); hot = on.any(1); zs = X[:, SOLES, 2]; lo = np.where(on, zs, np.inf).min(1); hi = np.where(on, zs, -np.inf).max(1); lo, hi = np.where(hot, lo, 0)-.05*tall, np.where(hot, hi, 0)+.05*tall
            c = X[..., 2] @ MASS; v = np.where(hot, c-np.clip(c, lo, hi), 0)/(.05*tall); e, w = _rob(v**2, 3.0); a = W["stand"]/T; E["stand"] = a*(e*calm).sum(); g = 2*a*w*calm*v/(.05*tall); gX[..., 2] += g[:, None]*MASS
            pick = np.where(on, zs, np.where(v > 0, -np.inf, np.inf)[:, None]); j = np.where(v > 0, pick.argmax(1), pick.argmin(1)); gX[np.arange(T), np.array(SOLES)[j], 2] -= g*hot
        # smooth, but free to jump at a hit: the penalty grows slowly for large changes
        if T > 2 and W["smooth"] > 0:
            h0, h1 = self.dt[:-1], self.dt[1:]; hh = (h0+h1)/2; sc = 1/60
            for Y, G, a, dl in ((R.reshape(T, -1), GR.reshape(T, -1), W["smooth"]*self.smooth/(T*S), W.get("dr", .02)), (X.reshape(T, -1), gX.reshape(T, -1), W["smooth"]*self.smooth*.6/(T*K), W.get("dx", .03))):
                A = ((Y[2:]-Y[1:-1])/h1[:, None]-(Y[1:-1]-Y[:-2])/h0[:, None])/hh[:, None]*sc**2; B = A.reshape(T-2, -1, 9 if G.shape[1] == S*9 else 3); r2 = (B**2).sum(-1); s = np.sqrt(1+r2/dl**2); E["smooth"] = E.get("smooth", 0)+a*(s-1).sum()*2; g = (a*2/(s*dl**2))[..., None]*B; g = g.reshape(T-2, -1)/hh[:, None]*sc**2
                G[2:] += g/h1[:, None]; G[1:-1] -= g*(1/h1+1/h0)[:, None]; G[:-2] += g/h0[:, None]
        GR += np.einsum("tki,ksj->tsij", gX, O); groot += gX.sum(1); gD = None
        if away is not None:
            a = W.get("slip", .012)/T; E["slip"] = a*(away**2).sum(); gD = 2*a*away
            for i, k in enumerate(ARM_KP): g = gX[:, k].sum(1); gD[:, i] += np.einsum("tji,tj->ti", C, g); GR[:, SI["chest"]] += g[:, :, None]*away[:, i, None, :]
        gL = np.zeros((8, 3)); np.add.at(gL, sk.sym, (np.einsum("tki,tsij->ksj", gX, R)*O).sum(0)); E["size"] = W["size"]*(L**2).sum(); gL += 2*W["size"]*L
        lf = math.log(f/self.f0); E["lens"] = W["lens"]*lf**2; return E, GR, groot, gf*f+2*W["lens"]*lf, gL, gD

    def run(self, steps=250, W=None, lr=.02, sizes=True):
        W = {**dict(kp=1.0, z=.25, rot=.6, hinge=.5, smooth=.15, size=.6, lens=.5), **(W or {})}; R, root, L = self.R.copy(), self.root.copy(), self.sk.L.copy(); f = self.f; self.f0 = getattr(self, "f0", f); tie = self.sk.tie; T = len(root); D = None if self.D is None else self.D.copy()
        P = [np.zeros((T, S, 3)), np.zeros((T, 3)), np.zeros(1), np.zeros((8, 3))]+([np.zeros_like(D)] if D is not None else []); m = [np.zeros_like(p) for p in P]; v = [np.zeros_like(p) for p in P]; best = None; dep = np.maximum(1.0, np.abs(root[:, 2:3])); hist = []
        for i in range(steps):
            E, GR, gr, gf, gL, gD = self.energy(R, root, f, L, W, D); e = sum(E.values()); hist.append(e)
            if best is None or e < best[0]: best = (e, R.copy(), root.copy(), f, L.copy(), None if D is None else D.copy(), E)
            N = np.einsum("tsji,tsjk->tsik", R, GR); gw = np.stack([N[..., 2, 1]-N[..., 1, 2], N[..., 0, 2]-N[..., 2, 0], N[..., 1, 0]-N[..., 0, 1]], -1)
            for t in tie: gw[:, t] = gw[:, t].sum(1, keepdims=True)
            a = lr*min(1, (i+1)/10)*(.5+.5*math.cos(math.pi*i/steps)); step = []
            for q, g in enumerate((gw, gr*np.array([1, 1, 1]), np.array([gf]), gL)+((gD,) if D is not None else ())):
                m[q] = .9*m[q]+.1*g; v[q] = .99*v[q]+.01*(g*g if q != 1 else (g*g)); step.append(-a*(m[q]/(1-.9**(i+1)))/(np.sqrt(v[q]/(1-.99**(i+1)))+1e-12))
            R = R @ exp3(step[0]); root = root+step[1]*np.concatenate([dep*.05, dep*.05, dep*.25], 1)
            if not self.fixed and i > steps*.2: f2 = f*math.exp(.3*float(step[2][0])); root[:, 2] *= f2/f; f = f2       # zoom and distance move together
            if sizes and i > steps*.2: L = L+step[3]*.5; L = np.clip(L, -.45, .45)
            if D is not None: D = D+step[4]*1.5; D = D*np.minimum(1, 1.8/np.maximum(np.linalg.norm(D, axis=-1, keepdims=True), 1e-9))
            root[:, 2] = np.minimum(root[:, 2], -.8)
            if i > 60 and i % 20 == 0 and hist[-40]-min(hist[-20:]) < 1e-5*abs(hist[-40]): break
        _, self.R, self.root, self.f, self.sk.L, self.D, self.E = best; self.R = orth(self.R); return self

    def calm(self, W=None, longest=3, least=14.0):
        """a part that turns away and is back within a few frames, while the picture hardly notices, was a wrong depth reading: bridge it, then settle again.
        A real punch does show in the picture, so it stays."""
        T = len(self.root); R = self.R; new = R.copy(); hit = np.zeros((T, S), bool); lim = np.full(S, least); lim[[SI["head"], SI["chest"], SI["pelvis"]]] = least*.4      # the trunk is heavy: it does not flick
        far = np.log(-self.root[:, 2]); nf = far.copy(); away = np.zeros(T, bool)                             # the same for the distance to the camera, which one frame alone hardly shows
        for k in range(1, longest+1):
            for j in range(1, T-k):
                if away[j:j+k].any(): continue
                u = (self.o.t[j:j+k]-self.o.t[j-1])/(self.o.t[j+k]-self.o.t[j-1]); m = far[j-1]*(1-u)+far[j+k]*u; dev = np.abs(far[j:j+k]-m).min()
                if dev > .006 and abs(far[j-1]-far[j+k]) < .5*dev: nf[j:j+k] = m; away[j:j+k] = True
        for k in range(1, longest+1):
            for j in range(1, T-k):
                A, B = R[j-1], R[j+k]; gap = angle(A, B); D = np.swapaxes(A, 1, 2) @ B; w = _log(D)
                for i in range(k):
                    u = (self.o.t[j+i]-self.o.t[j-1])/(self.o.t[j+k]-self.o.t[j-1]); M = A @ exp3(w*u); dev = angle(R[j+i], M); q = (dev > lim) & (gap < .5*dev) & ~hit[j+i]
                    if q.any(): new[j+i, q] = M[q]; hit[j+i] |= q
        if not hit.any() and not away.any(): return 0
        size = self.f*self.body_size()/-self.root[:, 2]; res = lambda R: (np.linalg.norm(self.project(self.sk.points(R, self.root, self.D))-self.o.kp, axis=-1)*np.where(self.wk > 0, 1, np.nan))/size[:, None]
        with np.errstate(all="ignore"): worse = np.nanmax(res(new)-res(R), axis=1)
        ok = np.nan_to_num(worse, nan=0.0) < .035; hit &= ok[:, None]; self.root = self.root*np.exp(nf-far)[:, None]      # along the line of sight: the picture stays the same
        if not hit.any() and not away.any(): return 0
        self.R = np.where(hit[..., None, None], new, R); self.R = self._tie(self.R); self.o.rs = np.where(hit, self.o.rs*6, self.o.rs); self.o.seg = np.where(hit[..., None, None], new, self.o.seg); self.wr = np.where(np.isfinite(self.o.rs), 1/np.maximum(self.o.rs, 1e-3), 0.0)
        for j in np.where(hit.any(1) | away)[0]: self.wz[j] *= .3
        trunk = [KI[k] for k in ("neck", "chest", "pelvis", "shoulderR", "shoulderL", "hipR", "hipL")]
        for j in np.where(hit[:, [SI["chest"], SI["pelvis"]]].any(1) | away)[0]: self.wk[j, trunk] *= .35      # its points were read wrongly too, or the body would not have jumped
        self.run(90, W, lr=.008); return int((hit.any(1) | away).sum())

    def project(self, X=None):
        X = self.points() if X is None else X; d = np.minimum(X[..., 2], -.3); p = self.f*X[..., :2]/-d[..., None]; return np.stack([p[..., 0]+self.o.w/2, self.o.h/2-p[..., 1]], -1)

    def points(self): return self.sk.points(self.R, self.root, self.D)

    def error(self):
        """distance between the fitted skeleton and the video, in percent of the body height; per body part and per frame"""
        p = self.project(); q = np.stack([self.uv[..., 0]+self.o.w/2, self.o.h/2-self.uv[..., 1]], -1); px = np.linalg.norm(p-q, axis=-1); X = self.points(); tall = np.linalg.norm(X[:, KI["crown"]]-X[:, KI["neck"]], axis=-1)*0+self.body_size(); size = self.f*tall/-self.root[:, 2]; e = 100*px/size[:, None]; w = self.wk > 0; w = w & (self.wk > .25*np.median(self.wk[self.wk > 0]) if w.any() else w)
        part = {n: float((e*w)[:, [KI[k] for k in ks]].sum()/max(1, w[:, [KI[k] for k in ks]].sum())) for n, ks in PARTS_OF.items()}; fr = (e*w).sum(1)/np.maximum(1, w.sum(1)); return float((e*w).sum()/max(1, w.sum())), part, fr

    def body_size(self):
        O = self.sk.offsets().sum(1); return float(np.ptp(O[:, 1]))
