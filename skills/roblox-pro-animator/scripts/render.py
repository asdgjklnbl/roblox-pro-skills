"""Software renderer: contact sheets, spacing/arc sheets, GIF, and an interactive HTML viewer. Needs numpy + Pillow."""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from core import effector, FPS

RIGHT, LEFT, BODY_C, HEAD_C, PROP_C = (236, 140, 72), (84, 150, 230), (196, 200, 210), (240, 212, 160), (225, 230, 240)
BG = (32, 35, 42)


def font(sz):
    for f in ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"):
        try: return ImageFont.truetype(f, sz)
        except OSError: pass
    return ImageFont.load_default()


WOOD, GRIP, GOLD, STEEL = (140, 98, 62), (90, 70, 60), (200, 170, 80), (170, 176, 190)


def weapon(prop):
    """[(size, centre, colour)] in the grip's space, pointing along -Z. shape: sword (default), dagger, hammer, axe, spear, staff, gun"""
    L = float(prop.get("length", 3.5)); th = float(prop.get("thickness", 0.16)); h = float(prop.get("handle", 0.9)); k = prop.get("shape", "sword")
    if k == "hammer": return [((0.2, 0.2, L+.5), (0, 0, .5-(L+.5)/2), WOOD), ((0.95, 1.7, 0.95), (0, 0, -L+.45), STEEL)]
    if k == "axe": return [((0.18, 0.18, L+.5), (0, 0, .5-(L+.5)/2), WOOD), ((0.14, 1.25, 1.0), (0, -.5, -L+.5), PROP_C)]
    if k == "staff": return [((0.2, 0.2, L*1.8), (0, 0, -L*.1), WOOD)]
    if k == "spear": return [((0.17, 0.17, L*1.6), (0, 0, -L*.1), WOOD), ((0.1, 0.36, 0.9), (0, 0, -L+.35), PROP_C)]
    if k == "gun": return [((0.26, 0.36, L), (0, .28, -L/2+.3), GRIP), ((0.2, 0.6, 0.3), (0, 0, 0), WOOD)]
    return [((th, 0.34, L-h/2), (0, 0, -(h/2+(L-h/2)/2)), PROP_C), ((0.2, 0.2, h), (0, 0, 0), GRIP), ((0.2, 0.7, 0.12), (0, 0, -h/2), GOLD)]


def boxes(rig, cf, prop=None):
    """[(center CFrame, size, colour, is_head)]"""
    out = []
    for p, M in cf.items():
        if p.startswith("__") or p == rig.root: continue
        s = rig.parts[p]
        if p == "Head": out.append((M, np.array([1.2, 1.2, 1.2]), HEAD_C, True)); continue
        col = RIGHT if p.startswith("Right") else LEFT if p.startswith("Left") else BODY_C
        if p.endswith(("LowerArm", "LowerLeg")): col = tuple(int(c*0.88) for c in col)
        if p.endswith(("Hand", "Foot")): col = tuple(int(c*0.7) for c in col)
        out.append((M, s, col, False))
    if prop and "__prop" in cf:
        P = cf["__prop"]
        for size, at, c in weapon(prop):
            M = P.copy(); M[:3, 3] = P[:3, 3]+P[:3, :3] @ np.array(at, float); out.append((M, np.array(size, float), c, False))
    return out


FACES = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 1, 0), (0, 0, -1)), ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
         ((0, -1, 0), (0, 0, 1), (-1, 0, 0)), ((0, 0, 1), (0, 1, 0), (-1, 0, 0)), ((0, 0, -1), (0, 1, 0), (1, 0, 0))]
VIEWS = {"front": (180, 6), "34": (142, 14), "side": (90, 5), "back34": (40, 16), "left": (270, 5), "top": (90, 88), "34L": (215, 14)}


class Camera:
    def __init__(self, view, w, h, center=(0, 2.7, 0), span=7.6):
        yaw, pitch = VIEWS[view] if isinstance(view, str) else view
        y, p = math.radians(yaw), math.radians(pitch)
        back = np.array([math.sin(y)*math.cos(p), math.sin(p), math.cos(y)*math.cos(p)])
        self.dist = 26.0; self.c = np.array(center, float); self.eye = self.c+back*self.dist
        r = np.cross([0, 1, 0], back); r = r/np.linalg.norm(r); self.M = np.stack([r, np.cross(back, r), back])
        self.f = h/span*self.dist; self.w, self.h = w, h

    def project(self, P):
        q = (np.atleast_2d(P)-self.eye) @ self.M.T; z = -q[:, 2]
        return np.stack([self.w/2+q[:, 0]*self.f/z, self.h/2-q[:, 1]*self.f/z, z], 1)


LIGHT = np.array([0.45, 0.8, -0.4]); LIGHT = LIGHT/np.linalg.norm(LIGHT)


def _quad(img, zb, cam, P, col, n, uv=None, alpha=1.0, edge=True, face=False):
    s = cam.project(P); H, W = zb.shape
    x0, x1 = max(0, int(s[:, 0].min())), min(W-1, int(s[:, 0].max())+1); y0, y1 = max(0, int(s[:, 1].min())), min(H-1, int(s[:, 1].max())+1)
    if x0 >= x1 or y0 >= y1: return
    # invert the plane homography: ray -> plane -> (u,v)
    o, e1, e2 = P[0], P[1]-P[0], P[3]-P[0]
    xs, ys = np.meshgrid(np.arange(x0, x1+1)+0.5, np.arange(y0, y1+1)+0.5)
    dirs = ((xs-cam.w/2)/cam.f)[..., None]*cam.M[0]+(-(ys-cam.h/2)/cam.f)[..., None]*cam.M[1]-cam.M[2]
    den = dirs @ n
    with np.errstate(divide="ignore", invalid="ignore"): t = ((o-cam.eye) @ n)/den
    hit = cam.eye+dirs*t[..., None]-o
    u, v = hit @ e1/(e1 @ e1), hit @ e2/(e2 @ e2)
    m = (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1) & (t > 0) & (t < zb[y0:y1+1, x0:x1+1])
    if not m.any(): return
    shade = 0.42+0.58*max(0, float(n @ LIGHT)); c = np.array(col, float)*shade
    px = np.broadcast_to(c, u.shape+(3,)).copy()
    if edge:
        lu, lv = np.linalg.norm(e1), np.linalg.norm(e2); d = np.minimum(np.minimum(u, 1-u)*lu, np.minimum(v, 1-v)*lv); px[d < 0.045] *= 0.5
    if face:  # eyes and mouth, so the facing direction is always readable
        px[(np.abs(np.abs(u-0.5)-0.17) < 0.055) & (np.abs(v-0.6) < 0.12)] = (25, 25, 30); px[(np.abs(u-0.5) < 0.2) & (np.abs(v-0.27) < 0.035)] = (25, 25, 30)
    sub = img[y0:y1+1, x0:x1+1]; sub[m] = sub[m]*(1-alpha)+px[m]*alpha
    if alpha >= 1: zb[y0:y1+1, x0:x1+1][m] = t[m]


def draw(cam, layers, ss=2, floor=True):
    """layers: [(boxes, alpha)] back to front"""
    big = Camera.__new__(Camera); big.__dict__ = dict(cam.__dict__); big.w, big.h, big.f = cam.w*ss, cam.h*ss, cam.f*ss
    img = np.empty((big.h, big.w, 3)); img[:] = BG; zb = np.full((big.h, big.w), np.inf)
    im = Image.fromarray(img.astype(np.uint8)); d = ImageDraw.Draw(im)
    if floor:
        cx, cz = round(cam.c[0]), round(cam.c[2])
        for i in range(-7, 8):
            for a, b in (((cx+i, 0, cz-7), (cx+i, 0, cz+7)), ((cx-7, 0, cz+i), (cx+7, 0, cz+i))):
                p = big.project([a, b]); d.line([tuple(p[0, :2]), tuple(p[1, :2])], fill=(78, 86, 100) if i == 0 else (50, 55, 65), width=ss)
    img = np.array(im, float)
    for bx, alpha in layers:
        z = zb if alpha >= 1 else np.full_like(zb, np.inf); target = img if alpha >= 1 else img.copy()
        for M, s, col, head in bx:
            for n, up, r in FACES:
                N = M[:3, :3] @ np.array(n, float); C = M[:3, 3]+N*(np.abs(n) @ s)/2
                if (big.eye-C) @ N <= 0: continue
                U = M[:3, :3] @ (np.array(up)*s)/2; R = M[:3, :3] @ (np.array(r)*s)/2
                _quad(target, z, big, np.array([C-R-U, C+R-U, C+R+U, C-R+U]), col, N, face=head and n == (0, 0, -1))
        if alpha < 1: img = img*(1-alpha)+target*alpha
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((cam.w, cam.h), Image.LANCZOS)


def framing(rig, frames, prop):
    """one camera box for the whole clip, so the size never jumps between cells"""
    if prop:                                       # a long weapon may leave the picture a little; the body must stay large enough to read
        c0, s0 = framing(rig, frames, None); c1, s1 = _frame(rig, frames, prop); s = min(s1, s0*1.4); w = (s-s0)/max(1e-6, s1-s0); return c0+(c1-c0)*w, s
    return _frame(rig, frames, None)


def _frame(rig, frames, prop):
    pts = []
    for cf in frames[::max(1, len(frames)//24)]+[frames[-1]]:
        for M, s, *_ in boxes(rig, cf, prop):
            for sx in (-.5, .5):
                for sy in (-.5, .5):
                    for sz in (-.5, .5): pts.append(M[:3, 3]+M[:3, :3] @ (s*np.array([sx, sy, sz])))
    pts = np.array(pts); lo, hi = pts.min(0), pts.max(0); lo[1] = min(lo[1], 0)
    return (lo+hi)/2, max(hi[1]-lo[1], hi[0]-lo[0], hi[2]-lo[2])*1.08+0.3


def pick(clip, times, n):
    """key frames first, then evenly spaced in-betweens"""
    want = {min(range(len(times)), key=lambda i: abs(times[i]-k["t"])): k["label"] for k in clip.keys}
    want.setdefault(0, ""); want.setdefault(len(times)-1, "end")
    while len(want) < min(n, len(times)):
        s = sorted(want); gaps = [(b-a, a) for a, b in zip(s, s[1:])]; g, a = max(gaps)
        if g < 2: break
        want[a+g//2] = ""
    s = sorted(want)
    return [(i, want[i]) for i in s]


def sheet(clip, times, frames, path, views=("34", "side"), n=10, cell=250):
    rig, pr = clip.rig, clip.prop; c, span = framing(rig, frames, pr); sel = pick(clip, times, n); m = len(sel); cols = m if m <= 7 else math.ceil(m/2) if m <= 16 else 8; cell = cell if cols > 6 else 300; rows = math.ceil(len(sel)/cols)
    lab = 22; W = cols*cell; H = rows*(len(views)*cell+lab)+150; im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im); f = font(13)
    for k, (i, label) in enumerate(sel):
        x, y = (k % cols)*cell, (k//cols)*(len(views)*cell+lab); bx = boxes(rig, frames[i], pr)
        for v, view in enumerate(views): im.paste(draw(Camera(view, cell, cell, c, span), [(bx, 1)]), (x, y+lab+v*cell))
        d.rectangle([x, y, x+cell-2, y+lab-2], fill=(150, 60, 50) if label.lower() in ("contact", "hit", "impact") else (62, 70, 86) if label else (42, 46, 56))
        d.text((x+6, y+3), f"f{round(times[i]*FPS)}  {label}", fill="white", font=f)
    _graph(d, clip, times, frames, 0, H-148, W, 146)
    im.save(path); return path


def speeds(clip, times, frames, which):
    if clip.prop:
        for cf in frames: cf["__len"] = float(clip.prop.get("length", 3.5))
    P = np.array([effector(clip.rig, cf, which) for cf in frames]); dt = np.diff(times)
    v = np.linalg.norm(np.diff(P, axis=0), axis=1)/dt; return P, np.concatenate([[v[-1] if clip.loop else v[0]], v])


def _graph(d, clip, times, frames, x, y, w, h):
    f = font(12); cols = {"handR": RIGHT, "handL": LEFT, "footR": (190, 95, 40), "footL": (50, 95, 170), "head": HEAD_C}
    if clip.prop: cols["prop"] = PROP_C
    S = {k: speeds(clip, times, frames, k)[1] for k in cols}; top = max(1, max(s.max() for s in S.values())); d.rectangle([x, y, x+w, y+h], fill=(24, 26, 32)); L = clip.length
    X = lambda t: x+50+(w-60)*t/L; Y = lambda s: y+h-18-(h-40)*s/top
    for k in clip.keys: d.line([X(k["t"]), y+16, X(k["t"]), y+h-18], fill=(170, 70, 60) if k["sync"] else (70, 76, 90)); d.text((X(k["t"])+2, y+h-16), str(round(k["t"]*FPS)), fill=(160, 165, 180), font=f)
    for n, s in S.items(): d.line([(X(t), Y(v)) for t, v in zip(times, s)], fill=cols[n], width=2)
    d.text((x+4, y+2), f"speed (studs/s), peak {top:.0f}    "+"   ".join(cols), fill=(200, 205, 215), font=f)


def arcs(clip, times, frames, path, which, view="side", cell=620):
    """onion skin + one dot per frame of the tip: close dots = slow, far dots = fast, the line = the arc"""
    rig, pr = clip.rig, clip.prop; c, span = framing(rig, frames, pr); P, sp = speeds(clip, times, frames, which); out = Image.new("RGB", (cell*2, cell), BG)
    keys = [min(range(len(times)), key=lambda i: abs(times[i]-k["t"])) for k in clip.keys]
    for j, vw in enumerate((view, "top" if view != "top" else "34")):
        cam = Camera(vw, cell, cell, c, span); layers = [(boxes(rig, frames[i], pr), 0.16) for i in keys]
        sync = [i for i, k in zip(keys, clip.keys) if k["sync"]] or [keys[len(keys)//2]]
        im = draw(cam, layers+[(boxes(rig, frames[sync[0]], pr), 0.55)]); d = ImageDraw.Draw(im); q = cam.project(P)[:, :2]
        d.line([tuple(a) for a in q], fill=(255, 235, 120), width=2); mx = max(1, sp.max())
        for i, (a, b) in enumerate(q): r = 4; h = sp[i]/mx; d.ellipse([a-r, b-r, a+r, b+r], fill=(255, int(230*(1-h)), 60))
        for i in keys: d.text((q[i][0]+6, q[i][1]-6), str(round(times[i]*FPS)), fill="white", font=font(14))
        d.text((8, 6), f"{clip.name} {rig.kind}  {which}  {vw}", fill="white", font=font(15)); out.paste(im, (j*cell, 0))
    out.save(path); return path


def gif(clips, path, view="34", cell=360, slow=1.0):
    """side by side GIF at 30 fps. clips: [(clip, times, frames)]"""
    seqs = []
    for clip, times, frames in clips:
        c, span = framing(clip.rig, frames, clip.prop); cam = Camera(view, cell, cell, c, span)
        seqs.append([draw(cam, [(boxes(clip.rig, frames[i], clip.prop), 1)], ss=1) for i in range(0, len(frames)-(1 if clip.loop else 0), 2)])
    n = max(map(len, seqs)); out = []
    for i in range(n):
        im = Image.new("RGB", (cell*len(seqs), cell), BG)
        for j, s in enumerate(seqs): im.paste(s[i % len(s)] if clips[j][0].loop else s[min(i, len(s)-1)], (j*cell, 0))
        out.append(im)
    d = [max(20, round(1000/30*slow/10)*10)]*n
    if not clips[0][0].loop: d[-1] = 500
    out[0].save(path, save_all=True, append_images=out[1:], duration=d, loop=0); return path


def viewer(clips, path):
    data = []
    for clip, times, frames in clips:
        parts = [b[1].tolist()+list(b[2])+[1 if b[3] else 0] for b in boxes(clip.rig, frames[0], clip.prop)]
        mats = [[round(float(x), 4) for b in boxes(clip.rig, cf, clip.prop) for x in (*b[0][:3, 0], *b[0][:3, 1], *b[0][:3, 2], *b[0][:3, 3])] for cf in frames]
        data.append(dict(name=f"{clip.name} {clip.rig.kind}", len=clip.length, loop=clip.loop, parts=parts, frames=mats,
                         keys=[dict(t=k["t"], label=k["label"], hit=k["sync"]) for k in clip.keys]))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "viewer.html"), encoding="utf-8") as f: h = f.read()
    with open(path, "w", encoding="utf-8") as f: f.write(h.replace("/*DATA*/[]", json.dumps(data, separators=(",", ":")).replace("</", "<\\/")))
    return path
