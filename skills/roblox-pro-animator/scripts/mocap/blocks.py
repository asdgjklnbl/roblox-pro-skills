"""Reads Roblox characters (R6, R15, any outfit) with the network trained for them in training/."""
import math
import numpy as np
import cv2
import core
from nets import session
from fit import KP, SEG, K, S, KI, SI, FLIP_KP, FLIP_SEG, Obs, orth, between, default_focal

M = np.diag([-1., 1, 1]); SIZE = 256; LO, HI = -.25, 1.25


def rz(a): c, s = np.cos(a), np.sin(a); o, z = np.ones_like(c), np.zeros_like(c); return np.stack([c, -s, z, s, c, z, z, z, o], -1).reshape(*np.shape(c), 3, 3)


class Blocks:
    def __init__(self, path="blocks.onnx", batch=16): self.s = session(path); self.inp = self.s.get_inputs()[0].name; self.batch = batch

    def raw(self, x):
        """x (N,3,256,256) 0..1 RGB"""
        out = [self.s.run(None, {self.inp: x[i:i+self.batch]}) for i in range(0, len(x), self.batch)]; return [np.concatenate(o) for o in zip(*out)]

    def crops(self, img, boxes, w, h, f):
        """boxes: (cx, cy, side, angle, flip) in pixels / radians. One image, or one per box"""
        X = np.empty((len(boxes), 3, SIZE, SIZE), np.float32)
        for i, (cx, cy, sd, a, fl) in enumerate(boxes):
            im = img[i] if isinstance(img, list) else img; ca, sa = math.cos(a), math.sin(a); s = sd/SIZE; m = -1 if fl else 1; A = np.array([[ca*s*m, -sa*s], [sa*s*m, ca*s]]); T = np.concatenate([A, (np.array([cx, cy])-A @ np.array([SIZE/2-.5, SIZE/2-.5]))[:, None]], 1)
            if s > 1.6: im = cv2.GaussianBlur(im, (0, 0), s*.38)
            X[i] = cv2.warpAffine(im, T, (SIZE, SIZE), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)[:, :, ::-1].transpose(2, 0, 1)/255.0
        lx, ly, z, r, g = self.raw(X); n = lx.shape[-1]; c = LO+(np.arange(n)+.5)/n*(HI-LO); b = np.array([[q[0], q[1], q[2], q[3], q[4]] for q in boxes], float)
        def soft(l): l = l.astype(np.float64); p = np.exp(l-l.max(-1, keepdims=True)); p /= p.sum(-1, keepdims=True); m = (p*c).sum(-1); return m, np.sqrt(np.maximum((p*(c-m[..., None])**2).sum(-1), 1e-7))
        x, sx = soft(lx); y, sy = soft(ly); fl = b[:, 4] > 0; R = r[..., :6].astype(np.float64); a1 = R[..., :3]/np.linalg.norm(R[..., :3], axis=-1, keepdims=True); b1 = R[..., 3:]; b1 = b1-(a1*b1).sum(-1, keepdims=True)*a1; b1 /= np.linalg.norm(b1, axis=-1, keepdims=True); R = np.stack([a1, b1, np.cross(a1, b1)], -1)
        up = g[:, 2:5].astype(np.float64); up /= np.linalg.norm(up, axis=1, keepdims=True); rs, zs = np.exp(np.clip(r[..., 6], -5, 3)), np.exp(np.clip(z[..., 1], -4, 3)); zz = z[..., 0].astype(np.float64)
        if fl.any(): x[fl] = 1-x[fl][:, FLIP_KP]; y[fl] = y[fl][:, FLIP_KP]; sx[fl] = sx[fl][:, FLIP_KP]; sy[fl] = sy[fl][:, FLIP_KP]; R[fl] = M @ R[fl][:, FLIP_SEG] @ M; up[fl] = up[fl]*[-1, 1, 1]; rs[fl] = rs[fl][:, FLIP_SEG]; zs[fl] = zs[fl][:, FLIP_KP]; zz[fl] = zz[fl][:, FLIP_KP]
        a = b[:, 3]; dx, dy = (x-.5)*b[:, 2:3], (y-.5)*b[:, 2:3]; px = b[:, :1]+dx*np.cos(a)[:, None]-dy*np.sin(a)[:, None]; py = b[:, 1:2]+dx*np.sin(a)[:, None]+dy*np.cos(a)[:, None]
        ray = np.stack([(b[:, 0]-w/2)/f, (h/2-b[:, 1])/f, -np.ones(len(b))], 1); V = rz(-a); vr = np.einsum("nji,nj->ni", V, ray); Q = V @ between(np.tile([0, 0, -1.], (len(b), 1)), vr); sig = np.hypot(sx, sy)*b[:, 2:3]
        return dict(kp=np.stack([px, py], -1), sig=np.maximum(sig, .004*b[:, 2:3]), z=zz, zs=zs, seg=Q[:, None] @ R, rs=rs, up=np.einsum("nij,nj->ni", Q, up), pres=1/(1+np.exp(-g[:, 1].astype(float))), six=g[:, 0].astype(float), draw=g[:, 5].astype(float) if g.shape[1] > 5 else np.zeros(len(g)), tight=np.median(np.hypot(sx, sy), 1))

    @staticmethod
    def frame_box(kp, w, h, grow=1.22, tall=False):
        a, b = kp.min(0), kp.max(0); c = (a+b)/2; return [c[0], c[1], max(8.0, (b-a).max()*grow), 0.0, 0]

    def find(self, img, f, most=6):
        """all characters in one picture, best first: crops of many sizes, each pulled towards what it sees"""
        h, w = img.shape[:2]; B = []
        for sd in (1.0, .7, .48, .32, .21):
            s = sd*max(min(h, w), max(h, w)*.6); nx, ny = max(1, int(math.ceil(w/s/.55-.8))), max(1, int(math.ceil(h/s/.55-.8)))
            if nx*ny > 90: continue
            for i in range(nx):
                for j in range(ny): B.append([w*(i+.5)/nx, h*(j+.5)/ny, s, 0, 0])
        o = None
        for it in range(3):
            o = self.crops(img, B, w, h, f); sc = o["pres"]*np.exp(-np.maximum(0, o["tight"]-.012)*22); k = np.argsort(-sc)[:(40, 24, 24)[it]]; k = k[sc[k] > (.12, .2, .3)[it]]
            if not len(k): return []
            if it < 2: B = [self.frame_box(o["kp"][i], w, h) for i in k]
        out = []
        for i in k:
            p = o["kp"][i]; ext = np.ptp(p, axis=0).max()
            if ext < 14 or any(np.linalg.norm(p-q["kp"], axis=1).mean() < .3*max(ext, q["ext"]) for q in out): continue
            out.append(dict(kp=p, ext=ext, score=float(sc[i]), six=float(o["six"][i]), draw=float(o["draw"][i]), box=self.frame_box(p, w, h)))
        out.sort(key=lambda q: -q["score"]*q["ext"]**.7); return out[:most]

    def drawn(self, looks, w, h, f):
        """is this a flat drawing? looks: (picture, box as x0 y0 x1 y1) of any character, also a person. -> above 0 = drawn"""
        B = [[(b[0]+b[2])/2, (b[1]+b[3])/2, max(b[2]-b[0], b[3]-b[1])*g, 0, 0] for _, b in looks for g in (1.1, 1.5)]; return float(self.crops([im for im, _ in looks for _ in "ab"], B, w, h, f)["draw"].mean())

    def merge(self, o, idx):
        """several looks at the same frame -> one, trusting the sharp ones, with their disagreement as uncertainty"""
        kp, sg = o["kp"][idx], o["sig"][idx]; med = np.median(kp, 0); w = 1/(sg**2+(np.linalg.norm(kp-med, axis=-1)*.7)**2); W = w.sum(0); m = (kp*w[..., None]).sum(0)/W[:, None]; spread = np.sqrt((w*((kp-m)**2).sum(-1)).sum(0)/W); r = {}
        r["kp"], r["sig"] = m, np.sqrt((w*sg).sum(0)**2/W**2*.7+spread**2); R, rs = o["seg"][idx], o["rs"][idx]; w = 1/rs**2; A = orth(np.einsum("ns,nsij->sij", w, R)+np.eye(3)*1e-9); d = np.sqrt(((R-A)**2).sum((-1, -2))); w = w/(1+(d/.5)**2); A = orth(np.einsum("ns,nsij->sij", w, R)+np.eye(3)*1e-9)
        r["seg"] = A; r["rs"] = np.sqrt((w*rs**2).sum(0)/w.sum(0)*.7+(w*((R-A)**2).sum((-1, -2))).sum(0)/w.sum(0)); w = 1/o["zs"][idx]**2; r["z"] = (w*o["z"][idx]).sum(0)/w.sum(0); r["zs"] = np.sqrt(1/w.mean(0)+(w*(o["z"][idx]-r["z"])**2).sum(0)/w.sum(0)); u = o["up"][idx].sum(0); r["up"] = u/np.linalg.norm(u); r["pres"] = o["pres"][idx].mean(); r["six"] = o["six"][idx].mean(); r["draw"] = o["draw"][idx].mean(); return r


LOOKS = {"weak": [(1.0, 0, 0)], "medium": [(1.0, 0, 0), (1.0, 0, 1), (1.18, 0, 0)], "super": [(1.0, 0, 0), (1.0, 0, 1), (1.2, .14, 0), (1.2, -.14, 1), (.9, 0, 0), (1.1, .3, 1), (1.1, -.3, 0)]}


def look(net, vid, frames, boxes, f, level, say=None):
    """reads every frame through several crops -> Obs"""
    L = LOOKS[level]; res = []; n = len(frames); per = max(1, net.batch//len(L))
    for i in range(0, n, per):
        ims, B, own = [], [], []
        for j in range(i, min(n, i+per)):
            im = vid[frames[j]]
            for g, a, fl in L: b = boxes[j]; B.append([b[0], b[1], b[2]*g, b[3]+a, fl]); ims.append(im); own.append(j)
        o = net.crops(ims, B, vid.w, vid.h, f); own = np.array(own); res += [net.merge(o, np.where(own == j)[0]) for j in range(i, min(n, i+per))]
        if say: say(min(n, i+per)/n)
    g = lambda k: np.stack([r[k] for r in res]); return Obs(vid.t[frames]-vid.t[frames[0]], g("kp"), g("sig"), g("z"), g("zs"), g("seg"), g("rs"), vid.w, vid.h, g("up"), dict(pres=g("pres"), six=g("six"), draw=g("draw")))


def track(net, vid, frames, box, f, at=0):
    """follows one character from frame index `at` both ways"""
    n = len(frames); out = [None]*n; lost = np.zeros(n)
    for order in (range(at, n), range(at-1, -1, -1)):
        b = list(box) if order.step == 1 or out[at] is None else list(out[at]); v = np.zeros(2); size = b[2]
        for j in order:
            im = vid[frames[j]]; o = net.crops(im, [[b[0]+v[0], b[1]+v[1], b[2]*g, 0, 0] for g in (1.0, 1.35)], vid.w, vid.h, f); k = int(np.argmax(o["pres"]*np.exp(-o["tight"]*18))); ok = o["pres"][k] > .4 and o["tight"][k] < .09; q = net.frame_box(o["kp"][k], vid.w, vid.h)
            if ok and .45 < q[2]/size < 2.2 and np.hypot(q[0]-b[0]-v[0], q[1]-b[1]-v[1]) < .8*size: v = .6*(np.array(q[:2])-b[:2])+.2*v; size = .5*size+.5*q[2]; b = q; lost[j] = 0
            else: v *= .5; b = [b[0]+v[0], b[1]+v[1], b[2]*1.03, 0, 0]; lost[j] = 1
            out[j] = b
    return out, lost
