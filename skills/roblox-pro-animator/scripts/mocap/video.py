"""Reads a clip: true frame times, repeated frames (animation on twos), camera cuts. Frames are kept compressed, so long clips fit in memory."""
import os
import numpy as np
import cv2


PICTURE = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


class Video:
    def __init__(self, path, start=None, end=None, side=1280, fps=None):
        if not os.path.isfile(path): raise FileNotFoundError(f"no video at {path}")
        self.still = path.lower().endswith(PICTURE)
        if self.still: return self._picture(path, side)
        c = cv2.VideoCapture(path)
        if not c.isOpened(): raise ValueError(f"cannot open {path}")
        rate = c.get(cv2.CAP_PROP_FPS) or 30.0; self.rate = rate if 5 <= rate <= 240 else 30.0; self.t, self.data, small = [], [], []; i = 0; step = 1.0/fps if fps else 0; last = -9; self.total = 0; s0, e0 = start or 0, end or 1e9
        while True:
            if not c.grab(): break
            t = i/self.rate; i += 1
            if t < s0-1e-6: continue
            if t > e0+1e-6: break
            if step and t-last < step-.25/self.rate: continue
            ok, im = c.retrieve()
            if not ok: break
            if im.ndim == 2: im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
            r = side/max(im.shape[:2])
            if r < 1: im = cv2.resize(im, None, fx=r, fy=r, interpolation=cv2.INTER_AREA)
            last = t; self.t.append(t); small.append(cv2.resize(im, (64, 64), interpolation=cv2.INTER_AREA).astype(np.float32)); self.data.append(cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 96])[1]); self.h, self.w = im.shape[:2]
        c.release(); self.t = np.array(self.t)
        if len(self.t) < 3: raise ValueError("the clip (or the part you chose) has fewer than 3 frames")
        sm = np.stack(small); d = np.abs(np.diff(sm, axis=0)); self.diff = np.concatenate([[99], d.mean((1, 2, 3))]); self.peak = np.concatenate([[99], np.sort(d.max(3).reshape(len(d), -1), 1)[:, -12:].mean(1)]); self.cuts = self._cuts(sm)

    def _picture(self, path, side, n=5):
        """one picture = a short clip in which nothing moves"""
        im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
        if im is None: raise ValueError(f"cannot open {path}")
        if im.ndim == 2: im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
        if im.dtype != np.uint8: im = (im/257).astype(np.uint8)
        if im.shape[2] == 4: a = im[..., 3:]/255.0; im = (im[..., :3]*a+235*(1-a)).astype(np.uint8)      # cut-out characters stand on light grey
        r = side/max(im.shape[:2]); r = r if r < 1 else min(r, 2.0) if max(im.shape[:2]) < 500 else 1
        if r != 1: im = cv2.resize(im, None, fx=r, fy=r, interpolation=cv2.INTER_AREA if r < 1 else cv2.INTER_CUBIC)
        self.rate = 10.0; self.t = np.arange(n)/10; self.data = [cv2.imencode(".png", im)[1]]*n; self.h, self.w = im.shape[:2]; self.total = n; self.diff = self.peak = np.zeros(n); self.cuts = [0, n]

    def __len__(self): return len(self.t)

    def __getitem__(self, i): return cv2.imdecode(self.data[i], cv2.IMREAD_COLOR)

    def _cuts(self, sm):
        """a cut changes the whole picture at once and differs from both neighbours' motion"""
        d = self.diff; out = [0]
        hist = np.stack([np.concatenate([np.histogram(f[..., c], 24, (0, 256))[0] for c in range(3)]) for f in sm]).astype(float); hist /= hist.sum(1, keepdims=True); hd = np.concatenate([[0], np.abs(np.diff(hist, axis=0)).sum(1)])
        for i in range(1, len(d)):
            near = np.concatenate([d[max(1, i-6):i], d[i+1:i+7]]); m = np.median(near) if len(near) else 0
            if d[i] > 18 and d[i] > 3.2*m+4 and hd[i] > .35 and i-out[-1] > 2: out.append(i)
        return out+[len(d)]

    def shots(self): return list(zip(self.cuts[:-1], self.cuts[1:]))

    def unique(self, a, b):
        """frames that are not a repeat of the one before (screen recordings and drawn animation hold frames)"""
        k = [a]+[i for i in range(a+1, b) if self.peak[i] > 3.0]
        return np.array(k if len(k) >= max(4, (b-a)*.12) else range(a, b))
