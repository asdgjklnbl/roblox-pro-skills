"""Thin ONNX wrappers: person detector (people, drawings, game characters), 133-point whole body, 26-point body with feet, Google hands."""
import os
import numpy as np
import cv2
import onnxruntime as ort

MODELS = os.environ.get("PROANIM_MODELS") or os.path.join(os.environ.get("PROANIM_HOME") or os.path.join(os.path.expanduser("~"), "ProAnimator"), "models")   # ready-made readers, fetched by setup_mocap.py
OWN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "nets")   # the readers trained for this tool


def session(name):
    path = name if os.path.isabs(name) else next((p for p in (os.path.join(OWN, name), os.path.join(MODELS, name)) if os.path.isfile(p)), None)
    if path is None: raise FileNotFoundError(f"{name} is missing. Run setup_mocap.py once")
    o = ort.SessionOptions(); o.log_severity_level = 3
    want = [p for p in ("CUDAExecutionProvider", "DmlExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
    if "DmlExecutionProvider" in want: o.enable_mem_pattern = False; o.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    return ort.InferenceSession(path, o, providers=want)


class Detector:
    """YOLOX trained on Human-Art: finds real people, drawn and stylised characters"""
    def __init__(self, path="det.onnx", size=640):
        self.s = session(path); self.size = size; self.inp = self.s.get_inputs()[0].name

    def __call__(self, img, thr=0.3):
        n = self.size; r = min(n/img.shape[0], n/img.shape[1]); pad = np.full((n, n, 3), 114, np.uint8)
        im = cv2.resize(img, (int(img.shape[1]*r), int(img.shape[0]*r))); pad[:im.shape[0], :im.shape[1]] = im
        out = self.s.run(None, {self.inp: pad.transpose(2, 0, 1)[None].astype(np.float32)})
        if len(out) == 1 and out[0].shape[-1] == 5: b, sc = out[0][0, :, :4], out[0][0, :, 4]
        elif len(out) == 1 and out[0].ndim == 3 and out[0].shape[1] > 1000:          # raw grid
            o = out[0][0].copy(); g, st = [], []
            for s in (8, 16, 32):
                k = n//s; yv, xv = np.meshgrid(np.arange(k), np.arange(k), indexing="ij"); g.append(np.stack([xv, yv], 2).reshape(-1, 2)); st.append(np.full((k*k, 1), s))
            g, st = np.concatenate(g), np.concatenate(st); c = (o[:, :2]+g)*st; wh = np.exp(o[:, 2:4])*st; b = np.concatenate([c-wh/2, c+wh/2], 1); sc = o[:, 4]*o[:, 5:].max(1)
        else: b, sc = out[0].reshape(-1, 5)[:, :4], out[0].reshape(-1, 5)[:, 4]
        k = sc > thr; b, sc = b[k]/r, sc[k]
        if not len(b): return np.zeros((0, 5))
        keep = cv2.dnn.NMSBoxes([[float(x) for x in (*q[:2], *(q[2:]-q[:2]))] for q in b], sc.astype(float).tolist(), thr, 0.5)
        return np.concatenate([b, sc[:, None]], 1)[np.array(keep).reshape(-1)]


class Pose:
    """RTMPose/RTMW top-down: box -> keypoints (x, y, score) in image pixels"""
    def __init__(self, path, size=(288, 384)):
        self.s = session(path); self.w, self.h = size; self.inp = self.s.get_inputs()[0].name
        self.mean, self.std = np.array([123.675, 116.28, 103.53], np.float32), np.array([58.395, 57.12, 57.375], np.float32)

    def __call__(self, img, box, rot=0.0, flip=False, pad=1.25):
        x0, y0, x1, y1 = box[:4]; c = np.array([(x0+x1)/2, (y0+y1)/2]); w, h = (x1-x0)*pad, (y1-y0)*pad
        if w > h*self.w/self.h: h = w*self.h/self.w
        else: w = h*self.w/self.h
        a = np.radians(rot); ca, sa = np.cos(a), np.sin(a); s = w/self.w; f = -1 if flip else 1
        A = np.array([[ca*s*f, -sa*s], [sa*s*f, ca*s]]); M = np.concatenate([A, (c-A @ np.array([self.w/2, self.h/2]))[:, None]], 1)   # crop -> image
        crop = cv2.warpAffine(img, M, (self.w, self.h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=(114, 114, 114))
        x = ((crop[:, :, ::-1].astype(np.float32)-self.mean)/self.std).transpose(2, 0, 1)[None]
        sx, sy = self.s.run(None, {self.inp: x})[:2]; sx, sy = sx[0], sy[0]
        def soft(v):      # sub-pixel peak
            i = v.argmax(1); m = v.max(1); k = np.arange(len(v)); l, r = v[k, np.maximum(i-1, 0)], v[k, np.minimum(i+1, v.shape[1]-1)]; d = 0.5*(l-r)/np.minimum(l-2*m+r, -1e-6); return i+np.clip(d, -.5, .5), m
        px, mx = soft(sx); py, my = soft(sy); p = np.stack([px, py], 1)/2.0
        return np.concatenate([p @ A.T+M[:, 2], np.minimum(mx, my)[:, None]], 1)
