"""2D points of a person or a drawing over time -> 3D body parts (training/train_lift.py)"""
import numpy as np
from nets import session
from fit import K, S, orth

N, P = 27, 23


class Lift:
    def __init__(self, path="lift.onnx"): self.s = session(path)

    def __call__(self, raw, size, w, h, A, f):
        """raw (T,133,>=3) picture points; A camera -> crop direction. Returns part rotations in camera axes, their uncertainty, depth and its uncertainty"""
        T = len(raw); seen = raw[:, :P, 2] > .22; q = np.stack([raw[:, :P, 0]-w/2, h/2-raw[:, :P, 1]], -1)/np.maximum(np.median(size), 1); at = sorted(set(list(range(0, max(1, T-N+1), 6))+[max(0, T-N)])); ix = np.stack([np.clip(np.arange(a, a+N), 0, T-1) for a in at]); x = []
        for i in ix:
            m = seen[i][..., None].astype(float); v = q[i]; c = (v*m).sum(1, keepdims=True)/np.maximum(m.sum(1, keepdims=True), 1); s = np.sqrt((((v-c)**2)*m).sum()/max(1, m.sum())); x.append(np.concatenate([(v-c)/max(s, 1e-6)*m, m], -1))
        R, z = self.s.run(None, {self.s.get_inputs()[0].name: np.array(x, np.float32)}); a, b = R[..., :3].astype(float), R[..., 3:6].astype(float); a /= np.linalg.norm(a, axis=-1, keepdims=True); b = b-(a*b).sum(-1, keepdims=True)*a; b /= np.linalg.norm(b, axis=-1, keepdims=True); M = np.stack([a, b, np.cross(a, b)], -1); rs = np.exp(np.clip(R[..., 6], -5, 3)); zs = np.exp(np.clip(z[..., 1], -4, 3))
        win = .1+np.sin(np.pi*(np.arange(N)+.5)/N); acc, wr, az, wz = np.zeros((T, S, 3, 3)), np.zeros((T, S)), np.zeros((T, K)), np.zeros((T, K))
        for j, i in enumerate(ix):
            for k, t in enumerate(i): g = win[k]/rs[j, k]**2; acc[t] += g[:, None, None]*M[j, k]; wr[t] += g; g = win[k]/zs[j, k]**2; az[t] += g*z[j, k, :, 0]; wz[t] += g
        cnt = np.zeros(T); np.add.at(cnt, ix.ravel(), np.tile(win, len(ix))); return A[:, None] @ orth(acc+1e-9*np.eye(3)), 1/np.sqrt(wr/cnt[:, None]), az/wz, 1/np.sqrt(wz/cnt[:, None])
