"""Source motion (fitted skeleton) -> the user's R6 or R15 character: same angles, own proportions, feet that stay put, hands outside the body."""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import core
from fit import KI, SI, SEG, R15SEG, exp3, orth, angle, between, to_quat, from_quat, _log as core_log

FPS = core.FPS


def smooth1(x, sec, dt):
    """gaussian smoothing along time, edges held"""
    x = np.asarray(x, float)
    if sec <= dt*.3 or len(x) < 3: return x.copy()
    r = max(1, int(math.ceil(3*sec/dt))); k = np.exp(-.5*(np.arange(-r, r+1)*dt/sec)**2); k /= k.sum(); p = np.concatenate([np.repeat(x[:1], r, 0), x, np.repeat(x[-1:], r, 0)]); return np.stack([np.convolve(c, k, "valid") for c in p.reshape(len(p), -1).T], 1).reshape(x.shape)


def resample(t, R, root, extra, times):
    """hermite in time: keeps the acceleration of a hit instead of cutting the corner"""
    q = to_quat(R); T = len(t); j = np.clip(np.searchsorted(t, times, "right")-1, 0, T-2); h = t[j+1]-t[j]; u = np.clip((times-t[j])/h, 0, 1)
    def herm(Y):
        sh = (len(times),)+(1,)*(Y.ndim-1); m = np.zeros_like(Y); d = np.diff(Y, axis=0)/np.diff(t).reshape((-1,)+(1,)*(Y.ndim-1)); m[1:-1] = (d[1:]+d[:-1])/2; m[0], m[-1] = d[0], d[-1]; U, H = u.reshape(sh), h.reshape(sh)
        return (2*U**3-3*U**2+1)*Y[j]+(U**3-2*U**2+U)*H*m[j]+(-2*U**3+3*U**2)*Y[j+1]+(U**3-U**2)*H*m[j+1]
    lin = lambda Y: Y[j]+(Y[j+1]-Y[j])*u.reshape((-1,)+(1,)*(Y.ndim-1)); return from_quat(herm(q)), herm(root), [lin(np.asarray(e, float)) for e in extra]


def palms(R, t, hands):
    """the palm against its forearm, from readings that come and go: strays are thrown out, gaps are bridged, a hand that is never seen stays straight. (frames, R/L, 3, 3)"""
    H, w = np.asarray(hands[0], float), np.asarray(hands[1], float); T = len(t); out = np.tile(np.eye(3), (T, 2, 1, 1)); far = np.abs(t[:, None]-t[None])
    for i, s in enumerate("RL"):
        Q = to_quat((np.swapaxes(R[:, SI["lowerArm"+s]], 1, 2) @ H[:, i])[:, None])[:, 0]; c = np.where(w[:, i] > .15, w[:, i], 0)
        def limited(q):                                       # small angles stay, large ones run into a soft stop: the hand of a block body is a thin slab and looks snapped off beyond that
            q = q*(-1 if q[0] < 0 else 1); a = 2*math.acos(min(1, q[0])); lim = math.radians(45); m = lim*math.tanh(a/lim)/a if a > 1e-6 else 1; v = q[1:]/max(1e-9, math.sin(a/2)); return np.concatenate([[math.cos(a*m/2)], v*math.sin(a*m/2)])
        def mean(k):
            M = np.einsum("t,ti,tj->ij", k, Q, Q); return np.linalg.eigh(M)[1][:, -1]
        for _ in range(2):                                     # strays: readings that disagree with their own neighbourhood
            keep = c.copy()
            for j in np.nonzero(c)[0]:
                k = c*np.exp(-.5*(far[j]/.12)**2); k[j] = 0
                if k.sum() < .6 or 2*math.acos(min(1, abs(float(Q[j] @ mean(k))))) > math.radians(45): keep[j] = 0
            c = keep
        if c.sum() < 1: continue
        e = np.array([1., 0, 0, 0]); q = []
        for j in range(T):
            k = c*(np.exp(-.5*(far[j]/.045)**2)+.02*np.exp(-.5*(far[j]/.4)**2)); m = limited(mean(k)) if k.sum() > 1e-9 else e; g = k.sum()/(k.sum()+.02); m = m*g+e*(1-g); q.append(m/np.linalg.norm(m))
        out[:, i] = from_quat(np.array(q)[:, None])[:, 0]
    return out


SOLID = True
HINGE = .3                        # seconds: an elbow does not change the side it bends to within a frame or two


class Source:
    """the fitted motion in a level world: y up, floor at 0, facing -z at the start, 60 fps"""
    def __init__(self, fit, up=None, cam=None, start=None, end=None, hands=None, yaw=None):
        t = fit.o.t; R, root = fit.R, fit.root; self.person = "six" not in getattr(fit.o, "extra", {}) and hasattr(fit, "f"); self.D = getattr(fit, "D", None); hs = [] if hands is None else [palms(R, t, hands)]
        if cam is not None: R = np.swapaxes(cam, 1, 2)[:, None] @ R; root = np.einsum("tji,tj->ti", cam, root)      # undo the turning camera
        if up is None: up = np.array([0, 1., 0])
        U = between(np.asarray(up, float), np.array([0, 1., 0])); R = U @ R; root = root @ U.T; a, b = t[0] if start is None else start, t[-1] if end is None else end; n = max(2, int(round((b-a)*FPS))); self.times = a+np.arange(n+1)/FPS; self.times = np.clip(self.times, t[0], t[-1])
        m = len(t); R, both, hs = resample(t, R, root if self.D is None else np.concatenate([root, self.D.reshape(m, 6)], 1), hs, self.times); root = both[:, :3]; self.D = None if self.D is None else both[:, 3:].reshape(-1, 2, 3); self.hands = orth(hs[0]) if hs else None      # against the forearm
        f = self._facing(fit.sk.points(R, root, self.D), R); self.yaw = math.atan2(-f[0], -f[2]) if yaw is None else yaw; Y = core.ry(-math.degrees(self.yaw)); self.R, self.root = Y @ R, root @ Y.T
        self.sk = fit.sk; self.t = np.arange(n+1)/FPS; self.X = self.sk.points(self.R, self.root, self.D); O = self.sk.offsets(); ln = lambda a, b: float(np.linalg.norm((O[KI[a]]-O[KI[b]]).sum(0)))
        self.leg = ln("hipR", "kneeR")+ln("kneeR", "soleR"); self.reach = max(self.leg*.9, float(np.percentile(np.linalg.norm(self.X[:, [KI["soleR"], KI["soleL"]]]-self.X[:, [KI["hipR"], KI["hipL"]]], axis=-1), 99.5))); self.tall = self.leg+ln("hipR", "shoulderR")+ln("neck", "crown")*1.25; self.to_world = Y @ U; self._contacts()

    def _facing(self, X, R):
        """where the move is aimed: along the hardest strike if there is one, otherwise where the body looks at the start"""
        k = max(1, int(.12*FPS)); look = -(R[:k, SI["chest"], :, 2]+R[:k, SI["pelvis"], :, 2]+R[:k, SI["head"], :, 2]).mean(0); O = self_len(self.skel(X)); best = (0, None)
        for w in ("handR", "handL", "soleR", "soleL"):
            p = X[:, KI[w]]-X[:, KI["pelvis"]]; v = np.linalg.norm(np.diff(p, axis=0), axis=1)*FPS/O
            for i in range(3, len(v)-3):
                if v[i] > 14 and v[i] == v[max(0, i-6):i+7].max() and v[i+2:i+6].min() < .5*v[i]:
                    d = p[min(len(p)-1, i+2)]-p[max(0, i-4)]; h = math.hypot(d[0], d[2])
                    if h > .75*np.linalg.norm(d) and v[i] > best[0]: best = (v[i], d/h)
        if best[1] is None: return look
        d = best[1]*np.array([1, 0, 1]); g = -R[:, SI["head"], :, 2].mean(0); return d if d @ g > .3*np.linalg.norm(g) else look      # a swing that crosses the body does not decide

    def cut_loop(self, shortest=.35, longest=6.0):
        """finds one full cycle (a step pair, a breath, a dance bar), cuts it out and closes the seam. -> (start s, end s, how far the ends were apart in deg)"""
        n = len(self.t); w = np.array([2 if s in ("chest", "pelvis") else 1.5 if "upper" in s else 1 for s in SEG]); w = np.sqrt(w/w.sum()/8); P = (self.R*w[None, :, None, None]).reshape(n, -1); V = np.gradient(P, axis=0)*6; Q = np.concatenate([P, V], 1).astype(np.float32)
        G = (Q**2).sum(1); D = np.sqrt(np.maximum(0, G[:, None]+G[None]-2*Q @ Q.T)); lo, hi = max(8, int(shortest*FPS)), min(n-1, int(longest*FPS)); best = {}
        for L in range(lo, hi+1):
            d = np.diagonal(D, L); a = int(np.argmin(d)); swing = float(D[a, a:a+L+1].max())
            if swing > max(.05, 3*float(d[a])) or L == lo: best[L] = (float(d[a]), a, swing)
        good = min(v[0]/max(v[2], 1e-6) for v in best.values()); L = min(k for k, v in best.items() if v[0]/max(v[2], 1e-6) <= 1.3*good+.02); d, a, _ = best[L]; b = a+L; t0, t1 = self.times[a], self.times[b]; gap = float(angle(self.R[a], self.R[b]).mean())
        u = np.arange(L+1)/L; W = core_log(np.swapaxes(self.R[b], 1, 2) @ self.R[a]); R = self.R[a:b+1] @ exp3(W[None]*u[:, None, None]); root = self.root[a:b+1].copy(); root[:, 1] -= u*(root[-1, 1]-root[0, 1])
        self.R, self.root, self.t, self.times = R, root, np.arange(L+1)/FPS, self.times[a:b+1]; 
        if self.D is not None: D = self.D[a:b+1]; self.D = D+(D[:1]-D[-1:])*u[:, None, None]
        self.X = self.sk.points(R, root, self.D); self.hands = None if self.hands is None else self.hands[a:b+1] @ exp3(core_log(np.swapaxes(self.hands[b], 1, 2) @ self.hands[a])[None]*u[:, None, None]); self._contacts(); self.on[-1] = self.on[0]; return float(t0), float(t1), gap

    def stand(self):
        """the picture never showed the legs: stand on both feet instead of guessing knees. A body that travels keeps the guess. -> True when done"""
        if np.ptp(self.root[:, [0, 2]], axis=0).max() > .6*self.leg: return False
        f = self.R[:, SI["pelvis"], :, 2].mean(0); Y = core.ry(math.degrees(math.atan2(f[0], f[2]))); R = self.R.copy()
        for s, g in (("R", 1), ("L", -1)):
            for p, M in (("upperLeg", core.rz(5*g) @ core.rx(5)), ("lowerLeg", core.rz(5*g) @ core.rx(-5)), ("foot", core.ry(-10*g))): R[:, SI[p+s]] = Y @ M
        self.R = R; self.root = self.root.copy(); self.root[:, 1] = np.median(self.root[:, 1]); self.X = self.sk.points(R, self.root, self.D); self._contacts(); self.on[:] = True; self.air[:] = 0; return True

    @staticmethod
    def skel(X): return np.linalg.norm(X[:, KI["hipR"]]-X[:, KI["kneeR"]], axis=1)+np.linalg.norm(X[:, KI["kneeR"]]-X[:, KI["soleR"]], axis=1)

    def _contacts(self):
        dt, L = 1/FPS, self.leg; S_ = np.stack([self.X[:, KI["soleR"]], self.X[:, KI["soleL"]]], 1); toe = np.stack([self.X[:, KI["toeR"]], self.X[:, KI["toeL"]]], 1); low = np.minimum(S_[..., 1], toe[..., 1]); lo = low.min(1); n = len(lo)
        # the floor may tilt or drift a little when the camera is not quite level: follow the lowest support slowly
        w = max(3, int(.5/dt)); env = np.array([np.percentile(lo[max(0, i-w):i+w+1], 12) for i in range(n)]); base = np.percentile(lo, 12); jump = np.clip(env-base, -.12*L, .12*L); self.floor = base+smooth1(jump, .4, dt)
        h = low-self.floor[:, None]; self.air = np.maximum(0, h.min(1)-.07*L); v = np.linalg.norm(np.gradient(smooth1(S_, .03, dt), dt, axis=0)[..., [0, 2]], axis=-1); on = np.zeros((n, 2), bool)
        for f in (0, 1):
            s = False
            for i in range(n): s = (h[i, f] < (.17 if s else .11)*L) and (v[i, f] < (1.6 if s else .9)*L); on[i, f] = s
            on[:, f] = _runs(on[:, f], int(.05/dt), int(.07/dt))
        self.on = on; self.height = h


def self_len(v): return max(1e-6, float(np.median(v)))


def _runs(b, gap, short):
    """close tiny gaps, drop tiny contacts"""
    b = b.copy()
    for val, m in ((False, gap), (True, short)):
        i = 0
        while i < len(b):
            j = i
            while j < len(b) and b[j] == b[i]: j += 1
            if b[i] == val and j-i < m and (i > 0 or val) and (j < len(b) or val): b[i:j] = not val
            i = j
    return b


def segments(b):
    d = np.diff(np.concatenate([[0], b.astype(int), [0]])); return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def anchor(foot, on, dt, lam=60.0, mu=.02):
    """horizontal correction of the body so that every planted foot stays on its spot: a small smooth linear system"""
    n = len(foot); A = np.eye(n)*mu; D = np.zeros((n-2, n)); i = np.arange(n-2); D[i, i], D[i, i+1], D[i, i+2] = 1, -2, 1; A += lam*(D.T @ D); b = np.zeros((n, 2)); D1 = np.zeros((n-1, n)); i = np.arange(n-1); D1[i, i], D1[i, i+1] = -1, 1; A += .4*(D1.T @ D1)
    for f in (0, 1):
        for s, e in segments(on[:, f]):
            m = e-s
            if m < 2: continue
            P = np.eye(m)-1.0/m; A[s:e, s:e] += P; b[s:e] -= P @ foot[s:e, f]
    return np.linalg.solve(A, b)


class BakedClip(core.Clip):
    """a finished motion that the checker, the previews and the exporter treat like any other clip"""
    def __init__(self, name, rig, times, frames, on=None, loop=False, kind="other", hits=(), spec=None):
        self.name, self.rig, self.loop, self.length = name, rig, loop, float(times[-1]); self.times, self.frames, self.on = times, frames, on; self.spec = {"name": name, "kind": kind, **(spec or {})}; self.prop, self.events, self.speed = None, [], 1.0
        self.keys = [dict(t=0.0, label="start", sync=False)]+[dict(t=float(h), label="hit", sync=True) for h in hits]+[dict(t=self.length, label="end", sync=False)]; self.syncs = list(map(float, hits)); self.num = {"arm"+s: [(0, {"mode": "fk"})] for s in "RL"}; self._last = {}; self.clear_r = 9

    def bake(self): return self.times, self.frames

    def planted(self, side, t): return self.on is not None and bool(self.on[min(len(self.on)-1, int(round(t*FPS))), 0 if side == "R" else 1])


def limit(A, B, soft, hard):
    """turn A towards B so that the angle between them never passes `hard`, starting gently at `soft`"""
    a = angle(A, B); want = np.where(a > soft, soft+(hard-soft)*(1-np.exp(-(a-soft)/(hard-soft))), a); D = np.swapaxes(B, 1, 2) @ A; w = np.array([core.q_log(core.q_from_m(d)) for d in D]); return B @ exp3(w*(want/np.maximum(a, 1e-6))[:, None])


def _two_bone(a, b, H, A, pole, way=-1):
    """hip H, ankle A (T,3), local bones a (thigh) and b (shin): rotations of thigh and shin; pole = wanted hinge axis (T,3); way: a knee bends back (-1), an elbow forward (1)"""
    w = A-H; d = np.linalg.norm(w, axis=1); la, lb = math.hypot(a[1], a[2]), math.hypot(b[1], b[2]); x = a[0]+b[0]; mx = math.sqrt((la+lb*.9995)**2+x*x); dd = np.clip(d, .3, mx*.9993); c = np.clip((dd**2-x*x-la*la-lb*lb)/(2*la*lb), -1, 1); phi = math.atan2(b[2], -b[1])-math.atan2(a[2], -a[1]); bend = np.degrees(np.arccos(c))
    k = bend+math.degrees(phi) if True else bend; Rk = np.stack([core.rx(way*v) for v in k]); v = a+np.einsum("tij,j->ti", Rk, b)
    if np.abs(np.linalg.norm(v, axis=1)-dd).max() > 1e-3:                   # the other sign of the small built-in offset
        k = bend-math.degrees(phi); Rk = np.stack([core.rx(way*q) for q in k]); v = a+np.einsum("tij,j->ti", Rk, b)
    def frame(y, x_): y = y/np.linalg.norm(y, axis=1, keepdims=True); z = np.cross(x_, y); z /= np.linalg.norm(z, axis=1, keepdims=True).clip(1e-9); return np.stack([np.cross(y, z), y, z], -1)
    F1 = frame(v, np.tile([1., 0, 0], (len(v), 1))); F2 = frame(w, pole); R = F2 @ np.swapaxes(F1, 1, 2); return R, R @ Rk, d-mx


ARM = None


def _arm():
    """the jointed arm hidden behind every R6 block: bones, and how far below the wrist the palm is"""
    global ARM
    if ARM is None: J = core.Rig.load("R15").joints; p = lambda n, c: J["Right"+n][c][:3, 3]; ARM = (p("LowerArm", "c0")-p("UpperArm", "c1"), p("Hand", "c0")-p("LowerArm", "c1"), .29)
    return ARM


def _ease(x): x = np.clip(x, 0, 1); return x*x*(3-2*x)


def lead_of(U, L, T):
    """how far the end of an R6 block goes past the fist it stands for: a bent arm sits on its forearm and a bit in front, an arm that hangs goes back to the shoulder, a straight one that reaches out shoots past the fist"""
    bend = np.degrees(np.arccos(np.clip((U[:, :, 1]*L[:, :, 1]).sum(-1), -1, 1))); down = (L[:, :, 1]*T[:, :, 1]).sum(-1); loose = -.26+.36*_ease((1-down)/.9); return loose+(.18-loose)*_ease(bend/45)


def block_on(U, L, T, sg):
    """R6: the block lies on the forearm of the hidden arm. -> its centre, seen from the torso centre"""
    a, b, palm = _arm(); a = a*[sg, 1, 1]; W = np.einsum("tij,j->ti", T, np.array([sg*1., .5, 0]))+np.einsum("tij,j->ti", U, a)+np.einsum("tij,j->ti", L, b); lead = smooth1(lead_of(U, L, T), .04, 1/FPS); return W+L[:, :, 1]*(1-palm-lead)[:, None]


def arm_behind(M, T, D, sg):
    """a block arm seen in a video -> the jointed arm it stands for: its forearm lies on the block, the elbow goes where that leaves it. M, T: block and torso, D: how far the block is off its shoulder"""
    a, b, palm = _arm(); a = a*[sg, 1, 1]; b2 = b-np.array([0, palm, 0]); y = M[:, :, 1]; end = np.einsum("tij,tj->ti", T, D+np.array([sg*.5, 0, 0]))-1.5*y; U = L = M; S0 = np.zeros_like(end)
    glued = np.exp(-(np.linalg.norm(D, axis=1)/.35)**2)                      # an arm that never leaves its shoulder is a straight arm
    for _ in range(3):
        fist = end+y*(lead_of(U, L, T) if U is not M else np.zeros(len(M)))[:, None]; d = np.linalg.norm(fist, axis=1).clip(1e-6); fist = fist*(np.maximum(d, 1.84*glued)/d)[:, None]; elbow = fist-y*b2[1]; hinge = M[:, :, 0]
        for _ in range(2): u = elbow-sg*abs(a[0])*hinge; u = u/np.linalg.norm(u, axis=1, keepdims=True).clip(1e-6); c = np.cross(u, -y); w = np.clip(.45-np.linalg.norm(c, axis=1), .02, 1)[:, None]*(1+3*glued[:, None]); hinge = smooth1(c+M[:, :, 0]*w, HINGE, 1/FPS) if len(M) > 4 and HINGE > 0 else c+M[:, :, 0]*w; hinge = hinge/np.linalg.norm(hinge, axis=1, keepdims=True).clip(1e-6)
        U, L, _ = _two_bone(a, b2, S0, fist, hinge, 1)
    return U, L


def _corner_low(R, size): return np.abs(R[..., 1, :]*np.asarray(size)/2).sum(-1)


def apply(src, rig, name="Capture", travel="auto", loop=False, kind="other", lock_feet=True, clear=None):
    """-> BakedClip on this rig"""
    R = src.R; n = len(R); dt = 1/FPS; r6 = rig.kind == "R6"; J, Z = rig.joints, rig.parts; P = {}; I = np.tile(np.eye(3), (n, 1, 1)); seg = lambda s: R[:, SI[s]]
    if r6:
        P["Torso"] = orth(seg("chest")*.6+seg("pelvis")*.4); leg = 2.0
    else:
        for p, s in R15SEG.items(): P[p] = seg(s)
        P["LowerTorso"] = limit(P["LowerTorso"], P["UpperTorso"], 38, 55)            # blocky waists look broken far earlier than real ones
        v = lambda q, c: J[q][c][:3, 3]; leg = float(np.linalg.norm(v("RightLowerLeg", "c0")-v("RightUpperLeg", "c1"))+np.linalg.norm(v("RightFoot", "c0")-v("RightLowerLeg", "c1"))+v("RightFoot", "c1")[1]+Z["RightFoot"][1]/2)
    P["Head"] = limit(seg("head"), P["Torso" if r6 else "UpperTorso"], 30, 58) if src.person else seg("head"); scale = leg/src.leg; X = src.X; soft = src.sk.kind == "R6" and not r6
    # arms: R15 joint by joint. On R6 the one block goes where the forearm is
    hidden, place = {}, {}
    for s, nm in (("R", "Right"), ("L", "Left")):
        up, lo = seg("upperArm"+s), seg("lowerArm"+s)
        sg = 1 if s == "R" else -1; tr = P["Torso" if r6 else "UpperTorso"]
        if src.D is not None: D = src.D[:, 0 if s == "R" else 1]; M = lo; up, lo = arm_behind(M, tr, D, sg)
        if r6:
            hidden[s] = (up, lo); P[nm+" Arm"] = lo if src.D is None else M
            place[s] = block_on(up, lo, tr, sg) if src.D is None else np.einsum("tij,tj->ti", tr, D+np.array([sg*1.5, .5, 0]))-M[:, :, 1]*.5      # a block arm in the video keeps its own place
        else:
            if soft: P[nm+"UpperArm"] = up
            P[nm+"LowerArm"] = lo; h = lo.copy()
            if src.hands is not None:
                h = lo @ src.hands[:, 0 if s == "R" else 1]
            P[nm+"Hand"] = h
    # hips of the target relative to the root part, then feet: where the source has them, on the floor when it stands
    root_part = "Torso" if r6 else "LowerTorso"; B = P[root_part]; hip, sole_rel, ankle = {}, {}, {}
    for f, (s, nm) in enumerate((("R", "Right"), ("L", "Left"))):
        sg = 1 if s == "R" else -1; hip[s] = np.einsum("tij,j->ti", B, np.array([sg*.5, -1, 0]) if r6 else J[nm+"UpperLeg"]["c0"][:3, 3]); sole_rel[s] = hip[s]+(X[:, KI["sole"+s]]-X[:, KI["hip"+s]])*(leg*.998/src.reach)
    com = np.stack([sole_rel["R"], sole_rel["L"]], 1); toes = np.stack([(X[:, KI["toe"+s]]-X[:, KI["sole"+s]])*scale for s in "RL"], 1); src_h = src.height*scale
    base = (src.root-src.root[:1])*scale; base[:, 1] = 0; foot = com+base[:, None]; c = anchor(foot[..., [0, 2]], src.on, dt) if lock_feet and src.on.any() else np.zeros((n, 2)); base[:, [0, 2]] += c; base[:, [0, 2]] = smooth1(base[:, [0, 2]], .02, dt)
    d = np.linalg.norm(base[-1, [0, 2]]-base[0, [0, 2]]); trip = travel == "stay" or travel == "auto" and d > 2.5
    if loop: trip = True; tr = np.linspace(base[0, [0, 2]], base[-1, [0, 2]], n); base[:, [0, 2]] -= tr
    elif trip: tr = smooth1(base[:, [0, 2]], .35, dt); base[:, [0, 2]] -= tr                                    # the game moves the character; the clip stays in place
    base[:, [0, 2]] -= base[0, [0, 2]]*(0 if trip else 1); foot = com+base[:, None]
    low = np.minimum(foot[..., 1], foot[..., 1]+np.minimum(toes[..., 1], 0)); y = -low.min(1)+src.air*scale; y = smooth1(y, .012, dt); base[:, 1] = y; foot[..., 1] += y[:, None]
    goal = foot.copy(); lock = np.zeros((n, 2)); ease = max(1, int(.05/dt))
    for f in (0, 1):
        for a, b in segments(src.on[:, f]) if lock_feet else []:
            i = np.arange(n); w = np.clip(np.minimum((i-a)/ease+1, (b-1-i)/ease+1), 0, 1); w = w*w*(3-2*w); spot = np.median(foot[a:b, f][:, [0, 2]], 0)
            if not trip: goal[:, f, 0] += w*(spot[0]-foot[:, f, 0]); goal[:, f, 2] += w*(spot[1]-foot[:, f, 2])
            goal[:, f, 1] += w*(0-foot[:, f, 1]); lock[:, f] = np.maximum(lock[:, f], w)
    goal[..., 1] = np.maximum(goal[..., 1], 0)
    # legs that cannot reach pull the body down a little instead of floating
    def legs(base):
        out, miss = {}, np.zeros((n, 2))
        for f, (s, nm) in enumerate((("R", "Right"), ("L", "Left"))):
            H = hip[s]+base; G = goal[:, f]
            if r6:
                M = orth(seg("upperLeg"+s)*.5+seg("lowerLeg"+s)*.5); Q = between(-M[:, :, 1], G-H) @ M; centre = G+Q[:, :, 1]*1.0; under = _corner_low(Q, Z[nm+" Leg"])-centre[:, 1]; centre[:, 1] += np.maximum(0, under-.04); out[nm+" Leg"] = (Q, centre); miss[:, f] = np.linalg.norm(G-H, axis=1)-2.12
            else:
                F = seg("foot"+s); yaw = np.degrees(np.arctan2(F[:, 0, 2], F[:, 2, 2])); flat = np.stack([core.ry(v) for v in yaw]); w = lock[:, f][:, None, None]*np.clip(1.4-np.degrees(np.arccos(np.clip(F[:, 1, 1], -1, 1)))/28, 0, 1)[:, None, None]; F = orth(F*(1-w)+flat*w+1e-9*I); hz = Z[nm+"Foot"]; c1 = J[nm+"Foot"]["c1"][:3, 3]
                centre = G+np.einsum("tij,j->ti", F, np.array([0, hz[1]/2, 0])); centre[:, 1] += np.maximum(0, _corner_low(F, hz)-centre[:, 1]); A = centre+np.einsum("tij,j->ti", F, c1); a = J[nm+"LowerLeg"]["c0"][:3, 3]-J[nm+"UpperLeg"]["c1"][:3, 3]; b = J[nm+"Foot"]["c0"][:3, 3]-J[nm+"LowerLeg"]["c1"][:3, 3]
                U, L, over = _two_bone(a, b, H, A, seg("upperLeg"+s)[:, :, 0]); out[nm+"UpperLeg"], out[nm+"LowerLeg"], out[nm+"Foot"] = U, L, F; miss[:, f] = over
        return out, miss
    LG, miss = legs(base); need = np.maximum(0, (miss*np.maximum(lock, .25)).max(1))
    if need.max() > .02: base[:, 1] -= smooth1(np.minimum(need*1.25, .8), .035, dt); LG, _ = legs(base)
    frames = []
    for i in range(n):
        cf = {rig.root: core.tf(None, (0, rig.root_y, 0)), root_part: core.tf(B[i], base[i])}
        for p in rig.order:
            if p == root_part: continue
            if r6 and "Leg" in p: Q, ctr = LG[p]; cf[p] = core.tf(Q[i], ctr[i]); continue
            if r6 and "Arm" in p: cf[p] = core.tf(P[p][i], base[i]+place[p[0]][i]); continue
            j = J[p]; M = LG[p][i] if p in LG else P[p][i]; q = cf[j["parent"]]; pos = q[:3, 3]+q[:3, :3] @ j["c0"][:3, 3]-M @ (j["c1"][:3, 3] if not r6 else j["c1"][:3, 3]); cf[p] = core.tf(M, pos)
        frames.append(cf)
    clip = BakedClip(name, rig, src.t, frames, src.on, loop, kind); clip.scale = (rig.root_y+(2.1 if r6 else 1.95))/src.tall
    if clear or clear is None and src.sk.kind != rig.kind:      # same body as in the video: its own hand positions are right already
        clear_hands(clip, frames)
    if r6:                                                     # depth is the weak side of one camera: a block that ends up inside the body comes out, in an R6 video too
        if SOLID or src.D is None: clip._solid(frames)
        if src.D is None: clip._arms_up(frames)
    elif SOLID and src.sk.kind != "R15": clip._elbows(frames, 32, .3)      # an R15 chest is wider than a real one; a little only, the video comes first
    clip._floor(frames); clip.hidden = hidden
    if loop: _close(frames, rig)
    clip.hit_times = [] if loop else find_hits(clip); clip.travel = float(d) if trip else 0.0
    if trip: clip.on = None                     # the feet travel under a body that the game moves: sliding is not an error there
    return clip


def _close(frames, rig):
    """last frame = first frame exactly; what is left of the gap is spread over the last quarter"""
    n = len(frames)-1; k = max(3, n//4)
    for p in frames[0]:
        A, B = frames[0][p], frames[-1][p]; w = core_log((B[:3, :3].T @ A[:3, :3])[None])[0]; dp = A[:3, 3]-B[:3, 3]
        for i in range(n-k, n+1): u = (i-(n-k))/k; u = u*u*(3-2*u); M = frames[i][p]; frames[i][p] = core.tf(M[:3, :3] @ exp3(w[None]*u)[0], M[:3, 3]+dp*u)


def clear_hands(clip, frames):
    """blocky chests are wider than real ones: a hand that would sink in swings out around the shoulder, the bend of the elbow stays as filmed"""
    rig = clip.rig; r6 = rig.kind == "R6"; chest = "Torso" if r6 else "UpperTorso"
    for side, nm in (("R", "Right"), ("L", "Left")):
        arm = [nm+" Arm"] if r6 else [nm+"UpperArm", nm+"LowerArm", nm+"Hand"]; piv = rig.joints[arm[0]]["c1"][:3, 3]
        for _ in range(4):
            push = clip._push(frames, side)
            if np.abs(push).max() < .03: break
            off = smooth1(np.stack([push[max(0, i-4):i+5][np.argmax(np.linalg.norm(push[max(0, i-4):i+5], axis=1))] for i in range(len(push))]), .05, 1/FPS)
            for i, cf in enumerate(frames):
                if np.linalg.norm(off[i]) < 1e-3: continue
                C = cf[chest]; U = cf[arm[0]]
                if r6: cf[arm[0]] = core.tf(U[:3, :3], U[:3, 3]+C[:3, :3] @ off[i]); continue      # a block arm floats anyway: it slides out
                S0 = U[:3, 3]+U[:3, :3] @ piv; h = core.effector(rig, cf, "hand"+side)-S0; Q = between(h[None], (h+C[:3, :3] @ off[i])[None])[0]
                for p in arm: M = cf[p]; cf[p] = core.tf(Q @ M[:3, :3], S0+Q @ (M[:3, 3]-S0))


def find_hits(clip, most=4):
    """frames where a hand or foot stops hard after its fastest stretch"""
    out = []
    for w in ("handR", "handL", "footR", "footL"):
        p = np.stack([core.effector(clip.rig, cf, w) for cf in clip.frames]); v = np.linalg.norm(np.diff(p, axis=0), axis=1)*FPS
        for i in range(3, len(v)-3):
            if v[i] > 38 and v[i] == v[max(0, i-6):i+7].max() and v[i+2:i+6].min() < .45*v[i]: j = i+1+int(np.argmax(v[i+1:i+7] < .6*v[i])); out.append((v[i], j/FPS, w))
    out.sort(reverse=True); keep = []
    for v, t, w in out:
        if all(abs(t-k[1]) > .12 for k in keep) and len(keep) < most: keep.append((v, t, w))
    return sorted((t, w, float(v)) for v, t, w in keep)


def match(clip, src):
    """how close the Roblox character is to the fitted source: degrees between limb directions, by body part"""
    r6 = clip.rig.kind == "R6"; out = {}; down = lambda M: -M[..., :, 1]; T = len(clip.frames); part = lambda p: np.stack([cf[p][:3, :3] for cf in clip.frames]); ang = lambda a, b: np.degrees(np.arccos(np.clip((a*b).sum(-1)/np.linalg.norm(a, axis=-1)/np.linalg.norm(b, axis=-1), -1, 1)))
    out["head"] = angle(part("Head"), src.R[:, SI["head"]]); out["chest"] = angle(part("Torso" if r6 else "UpperTorso"), src.R[:, SI["chest"]])
    for s, nm in (("R", "Right"), ("L", "Left")):
        X = src.X; l = X[:, KI["sole"+s]]-X[:, KI["hip"+s]]
        if r6: out["arm"+s] = ang(down(part(nm+" Arm")), down(src.R[:, SI["lowerArm"+s]])); out["leg"+s] = ang(down(part(nm+" Leg")), l)
        else:
            for k, p, sg in (("arm", "UpperArm", "upperArm"), ("forearm", "LowerArm", "lowerArm"), ("thigh", "UpperLeg", "upperLeg"), ("shin", "LowerLeg", "lowerLeg")):
                if k == "arm" and src.D is not None: continue                         # a block has no upper arm to compare with
                out[k+s] = ang(down(part(nm+p)), down(src.R[:, SI[sg+s]]))
    return out
