#!/usr/bin/env python3
"""mocap: a video clip -> the same animation on a Roblox R6 and R15 character.

  python mocap.py clip.mp4 --quality super|medium|weak [-o out] [--name Punch] [--rig R6 --rig R15 | --rig myrig.json]
  python mocap.py picture.png [-o out]                  one picture or drawing -> that pose as a key for a spec
  python mocap.py clip.mp4 --look                       which characters are in the clip (numbers for --who)

Works with real people, drawn characters and Roblox characters.  It fits a skeleton to every frame, checks it against the video again
from new crops, corrects it, and repeats until the difference stops shrinking.

  weak     every 2nd-3rd frame, one look per frame, no fingers      quick draft
  medium   every frame, three looks, hands, up to 3 correction rounds
  super    every frame, seven looks, hands and fingers, up to 8 correction rounds
"""
import argparse, json, math, os, sys, time
if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "LIGHT")) and __name__ == "__main__": sys.exit("This is the light version for weak computers: it has no video reading. Make the video into an animation on a strong computer, or describe the move in words and write it as a spec.")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "mocap")]
try:
    import numpy as np, cv2, onnxruntime
    from PIL import Image, ImageDraw
except ImportError as e:   # started with another Python: use the one setup_mocap.py made
    from setup_mocap import PY
    if os.path.isfile(PY) and os.path.normcase(PY) != os.path.normcase(sys.executable): import subprocess; sys.exit(subprocess.call([PY, "-X", "utf8", "-W", "ignore", os.path.abspath(__file__), *sys.argv[1:]]))
    sys.exit(f"missing {e.name}. Run once:  python {os.path.join(HERE, 'setup_mocap.py')}")
import core, render, export, tospec, check as chk
import fit as F, retarget as RT
from video import Video, PICTURE
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ASK = """QUALITY NOT CHOSEN. Ask the user which one they want, then run again with --quality:
  super   (فائق)   every frame, hands and fingers, keeps correcting until it cannot get closer; slowest
  medium  (متوسط)  every frame, hands, a few corrections; good for most moves
  weak    (ضعيف)   quick draft to see the idea"""
FLAT_LENS = 3.0        # drawings have hardly any perspective, like a photo taken from far away
ROUNDS = {"weak": 1, "medium": 3, "super": 8}; SIDE = {"weak": 960, "medium": 1280, "super": 1600}


class Log:
    def __init__(self): self.t = time.time()
    def __call__(self, *a): print(f"[{time.time()-self.t:5.1f}s]", *a, flush=True)


def subjects(vid, frames, want, say):
    """who is in the clip: looks at a few frames with both readers"""
    pick = frames[np.unique(np.linspace(0, len(frames)-1, min(5, len(frames))).astype(int))]; found = {}; nets = {}
    if want in ("auto", "roblox"):
        try:
            from blocks import Blocks
            nets["roblox"] = Blocks(); f = F.default_focal(vid.w, vid.h, True); found["roblox"] = [(i, nets["roblox"].find(vid[i], f)) for i in pick]
        except Exception as e:
            if want == "roblox": raise
            say("Roblox reader not available:", str(e)[:100])
    if want in ("auto", "person", "drawing"):
        from people import People
        nets["person"] = People(); found["person"] = [(i, nets["person"].find(vid[i])) for i in pick]
    score = {k: float(np.mean([max([q["score"] for q in c], default=0) for _, c in v])) for k, v in found.items()}; return nets, found, score


def choose(found, who, vid):
    """the frame to start from and the character's box there"""
    best = max(found, key=lambda x: (len(x[1]) > who, x[1][who]["score"]*x[1][who]["ext"]**.5 if len(x[1]) > who else 0))
    if len(best[1]) <= who: raise SystemExit(f"NOBODY FOUND (character number {who}). Try --look, another --start, or --subject roblox|person|drawing")
    return best[0], best[1][who]


def still_camera(vid, frames, boxes, f):
    """rotation of the camera at every frame relative to the first, from the background (None when it stands still).
    The same background points are followed for as long as they last, so that errors do not add up frame by frame"""
    n = len(frames); R = np.tile(np.eye(3), (n, 1, 1)); flip = np.diag([1., -1, -1]); ray = lambda p: (lambda v: v/np.linalg.norm(v, axis=1, keepdims=True))(np.column_stack([(p[:, 0]-vid.w/2)/f, (p[:, 1]-vid.h/2)/f, np.ones(len(p))])); lk = dict(winSize=(21, 21), maxLevel=3); prev = None; good = away = 0; key = 0; p0 = p1 = np.zeros((0, 2), np.float32)

    def fresh(g, b):
        m = np.full(g.shape, 255, np.uint8); c = b if len(b) == 4 else [b[0]-b[2]/2, b[1]-b[2]/2, b[0]+b[2]/2, b[1]+b[2]/2]; m[max(0, int(c[1])):max(0, int(c[3])), max(0, int(c[0])):max(0, int(c[2]))] = 0
        x = g.astype(np.float32); sd = np.sqrt(np.maximum(0, cv2.blur(x*x, (15, 15))-cv2.blur(x, (15, 15))**2)); m[sd < 5] = 0          # a plain wall or a green screen has only noise to follow
        p = cv2.goodFeaturesToTrack(g, 300, .01, 9, mask=m); return np.zeros((0, 2), np.float32) if p is None else p[:, 0]

    for j in range(n):
        g = cv2.cvtColor(vid[frames[j]], cv2.COLOR_BGR2GRAY)
        if prev is not None:
            R[j] = R[j-1]
            if len(p1) >= 12:
                q, s1, _ = cv2.calcOpticalFlowPyrLK(prev, g, p1[:, None], None, **lk); back, s2, _ = cv2.calcOpticalFlowPyrLK(g, prev, q, None, **lk); q = q[:, 0]; ok = (s1[:, 0] > 0) & (s2[:, 0] > 0) & (np.linalg.norm(back[:, 0]-p1, axis=1) < .7) & (q[:, 0] > 2) & (q[:, 1] > 2) & (q[:, 0] < vid.w-3) & (q[:, 1] < vid.h-3); p0, p1 = p0[ok], q[ok]
            if len(p1) >= 12 and np.ptp(p1[:, 0]) > .25*vid.w:
                a, b = ray(p0), ray(p1); d = np.linalg.norm(p1-p0, axis=1); A = np.eye(3); err = d; w = 1/(1+((p1-p0-np.median(p1-p0, 0))**2).sum(1)/9)
                if np.median(d) > .8:
                    for _ in range(12): A = F.orth(((b*w[:, None]).T @ a)[None])[0]; e = b-a @ A.T; err = f*np.linalg.norm(e, axis=1); w = 1/(1+(err/2)**2)
                if (err < 3).mean() > .5: R[j] = flip @ A @ flip @ R[key]; good += 1
                away += (err > 3).mean() > .3
                if (err < 3).mean() <= .5 and key < j-1: p1 = p1[:0]                    # these points no longer agree on one turn: start again from here
        if prev is None or len(p1) < max(12, .5*start): key, p0 = j, fresh(g, boxes[j]); p1 = p0; start = len(p0)
        prev = g
    turn = F.angle(R, np.eye(3)).max(); return (R if turn > .8 and good > .4*n else None), float(turn), away/max(1, n-1)


def crop_from_fit(ft, X=None, grow=1.24):
    """boxes that follow the fitted body and turn with it"""
    X = ft.points() if X is None else X; p = ft.project(X); out = []
    v = p[:, F.KI["neck"]]-p[:, F.KI["pelvis"]]; a = np.unwrap(np.arctan2(v[:, 0], -v[:, 1])); L = np.linalg.norm(v, axis=1); size = np.ptp(p, axis=1).max(1); a = np.where(L > .12*size, a, 0)*.7
    for j in range(len(p)): lo, hi = p[j].min(0), p[j].max(0); c = (lo+hi)/2; out.append([c[0], c[1], max(10.0, size[j]*grow), float(a[j]), 0])
    return out


def blend(olds, ft):
    """all looks so far -> one observation; looks far from the smooth motion count less"""
    o = olds[-1]; p = ft.project(); w = [1/(q.sig**2+(.6*np.linalg.norm(q.kp-p, axis=-1))**2+1e-9) for q in olds]; W = sum(w); kp = sum(a[..., None]*q.kp for a, q in zip(w, olds))/W[..., None]; sg = np.sqrt(sum(a*q.sig**2 for a, q in zip(w, olds))/W); sp = np.sqrt(sum(a*((q.kp-kp)**2).sum(-1) for a, q in zip(w, olds))/W)
    wr = [1/(q.rs**2+(.5*np.sqrt(((q.seg-ft.R)**2).sum((-1, -2))))**2) for q in olds]; Wr = sum(wr); seg = F.orth(sum(a[..., None, None]*q.seg for a, q in zip(wr, olds))+1e-9*np.eye(3)); rs = np.sqrt(sum(a*q.rs**2 for a, q in zip(wr, olds))/Wr); wz = [1/q.zs**2 for q in olds]; z = sum(a*q.z for a, q in zip(wz, olds))/sum(wz); zs = np.sqrt(len(olds)/sum(wz))
    return F.Obs(o.t, kp, np.sqrt(sg**2*.6+sp**2*.6), z, zs, seg, rs, o.w, o.h, o.up, o.extra)


def solve_roblox(net, vid, frames, box, at, level, say, body=None):
    import blocks as B
    f = F.default_focal(vid.w, vid.h, True); boxes, lost = B.track(net, vid, frames, box, f, at); say(f"followed the character through {len(frames)} frames ({int(lost.sum())} hard to see)")
    o = B.look(net, vid, frames, boxes, f, level); vote = float((o.extra["six"]*o.extra["pres"]).mean()); kind = body or ("R6" if vote > 0 else "R15"); say(f"the character in the video is {kind} (certainty {1/(1+math.exp(-abs(vote))):.0%})")
    flat = float((o.extra["draw"]*o.extra["pres"]).mean()) > 0; say("it is "+("drawn flat (2D): turned towards or away from the viewer is a guess in a drawing, check the side view" if flat else "a 3D picture"))
    sk = F.Skeleton(kind); W = dict(smooth=.02, dr=.012, dx=.05); ft = F.Fit(o, sk, focal=f*FLAT_LENS if flat else f); ft.run(220, W); hist = []; olds = [o]; best = None; say(f"round 1: {ft.error()[0]:.2f}% of the body height away from what was seen")
    for r in range(2, ROUNDS[level]+1):
        nb = crop_from_fit(ft, grow=(1.24, 1.12, 1.38, 1.2, 1.3, 1.16, 1.26)[r % 7]); o2 = B.look(net, vid, frames, nb, ft.f, level); chkf = F.Fit.__new__(F.Fit); chkf.__dict__ = dict(ft.__dict__); q = F.Fit(o2, sk, focal=ft.f); chkf.uv, chkf.wk, chkf.o = q.uv, q.wk, o2; e = chkf.error()[0]; olds.append(o2)          # e: against a look the fit has never used
        if best is None or e < best[0]: best = (e, ft)
        hist.append(e); mix = blend(olds, ft); n2 = F.Fit(mix, sk, focal=ft.f); n2.f0 = ft.f0; n2.R, n2.root, n2.D = ft.R.copy(), ft.root.copy(), ft.D; n2.run(200, W, lr=.012); say(f"round {r}: a fresh look differs by {e:.2f}%, corrected"); ft = n2
        if len(hist) > 2 and hist[-3]-min(hist[-2:]) < .015*hist[-3]: break
    q = sum(ft.calm(W) for _ in range(2))
    if q: say(f"{q} frames had a depth flicker: bridged")
    ups = o.up[(o.extra["pres"] > .5)] if (o.extra["pres"] > .5).any() else o.up; ft.held = hist; ft.flat = flat; return ft, ups, kind


def solve_person(net, vid, frames, box, at, level, say, drawing=False):
    import people as P
    f = F.default_focal(vid.w, vid.h, False); boxes, lost = P.track(net, vid, frames, box, at); say(f"followed the person through {len(frames)} frames ({int(lost.sum())} hard to see)")
    a, b = P.present(lost, at)
    if b-a < 4: sys.exit("NOBODY TO FOLLOW: the character is visible in fewer than 4 frames of this shot. Choose another part with --start/--end")
    if b-a < len(frames): say(f"the character is only visible from {vid.t[frames[a]]:.2f}s to {vid.t[frames[b-1]]:.2f}s: the rest is left out"); frames, boxes, lost = frames[a:b], boxes[a:b], lost[a:b]
    o = P.look(net, vid, frames, boxes, f, level); say(f"3D body in {o.extra['seen']:.0%} of the frames, hands in {float((o.extra['hands'][1] > 0).mean()):.0%}"); a, b = P.clear(o, boxes)
    if b-a < .8*len(frames) and b-a >= max(8, .12*len(frames)):
        say(f"NOTE: the view jumps around or gets unreadable. Using the longest clear stretch, {vid.t[frames[a]]:.2f}s to {vid.t[frames[b-1]]:.2f}s; choose another with --start/--end"); frames, boxes, lost = frames[a:b], boxes[a:b], lost[a:b]; o = P.look(net, vid, frames, boxes, f, level)
    gone = P.unseen(o, vid.w, vid.h)
    if gone: say(f"NOTE: the picture does not show the {' and the '.join(gone)}: that part is a guess: tell the user, and correct it in the open spec")
    sure = float(np.median(o.extra["raw"][:, :17, 2])); sk = P.skeleton(o)
    if sure < 3.0: say(f"NOTE: the drawing is hard to read (certainty {sure/4:.0%}). Check the comparison picture before using the result")
    W = dict(smooth=.03, dr=.012, dx=.05, rot=.45, z=.3, size=1.5, stand=.12 if drawing else .3); ft = F.Fit(o, sk, focal=f); ft.run(260, W); hist = [ft.error()[0]]; say(f"round 1: {hist[0]:.2f}% of the body height away from what was seen"); olds = [o]
    for r in range(2, min(ROUNDS[level], 5)+1):
        p = ft.project(); g = (.10, .16, .06, .2)[r % 4]; nb = []
        for j in range(len(p)): lo, hi = p[j].min(0), p[j].max(0); m = g*(hi-lo).max(); nb.append([lo[0]-m, lo[1]-m, hi[0]+m, hi[1]+m])
        o2 = P.look(net, vid, frames, nb, ft.f, level if r > 2 else "medium"); fin = lambda q: F.Obs(q.t, np.nan_to_num(q.kp), np.where(np.isfinite(q.sig), q.sig, 1e4), q.z, np.where(np.isfinite(q.zs), q.zs, 1e3), q.seg, np.where(np.isfinite(q.rs), q.rs, 1e3), q.w, q.h, None, q.extra); chkf = F.Fit.__new__(F.Fit); chkf.__dict__ = dict(ft.__dict__); q = F.Fit(o2, sk, focal=ft.f); chkf.uv, chkf.wk, chkf.o = q.uv, q.wk, o2; e = chkf.error()[0]; hist.append(e)
        olds.append(o2); mix = blend([fin(q) for q in olds], ft); mix.sig[mix.sig > 1e3] = np.inf; mix.zs[mix.zs > 100] = np.inf; mix.rs[mix.rs > 100] = np.inf; n2 = F.Fit(mix, sk, focal=ft.f); n2.f0 = ft.f0; n2.R, n2.root, n2.D = ft.R.copy(), ft.root.copy(), ft.D; n2.run(200, W, lr=.012); n2.o.extra = o2.extra if o2.extra["seen"] >= o.extra["seen"] else o.extra; say(f"round {r}: a fresh look differs by {e:.2f}%, corrected"); ft = n2
        if len(hist) > 3 and hist[-3]-min(hist[-2:]) < .02*hist[-3]: break
    q = sum(ft.calm(W) for _ in range(2))
    if q: say(f"{q} frames had a depth flicker: bridged")
    up, pitch = P.level_up(ft); say(f"camera looks {'down' if pitch > 0 else 'up'} by about {abs(pitch):.0f} degrees"); ft.held = hist; ft.frames = frames; ft.sure = sure; ft.gone = gone; return ft, up, "person"


def one_pose(s):
    """the spec of a picture: its pose, held still for a third of a second so that it can be drawn, checked and copied"""
    k = dict(s["keys"][0], f=0, label="pose"); k.pop("t", None); k.pop("ease", None); s = dict(s, keys=[k, {"f": 20, "label": "same"}]); s.pop("lag", None); return s


def compare(path, vid, frames, ft, src, clips, cam, most=220, bust=False):
    """original with the found skeleton | the Roblox character seen by the same camera"""
    H = 480; W = int(vid.w*H/vid.h)//2*2; n = len(src.t); p = ft.project(); XC = ft.points()[:, F.KI["neck"]] if bust else ft.root; LN = [("crown", "neck"), ("neck", "pelvis"), ("shoulderR", "shoulderL"), ("shoulderR", "elbowR"), ("elbowR", "handR"), ("shoulderL", "elbowL"), ("elbowL", "handL"), ("hipR", "hipL"), ("hipR", "kneeR"), ("kneeR", "soleR"), ("soleR", "toeR"), ("hipL", "kneeL"), ("kneeL", "soleL"), ("soleL", "toeL")]
    step = n if vid.still else max(1, int(math.ceil(n/most)), 2); wr = cv2.VideoWriter(path+".tmp.mp4", cv2.VideoWriter_fourcc(*"mp4v"), max(1, RT.FPS/step), (W*(1+len(clips)), H)); stills = []; keep = set(np.linspace(0, len(range(0, n, step))-1, 6).astype(int))
    for q, i in enumerate(range(0, n, step)):
        t = src.times[i]-ft.o.t[0]; j = int(np.argmin(np.abs(ft.o.t-t))); im = cv2.resize(vid[frames[j]], (W, H)); s = H/vid.h
        for a, b in LN: c = (80, 80, 255) if a[-1] == "R" else (255, 170, 60) if a[-1] == "L" else (240, 240, 240); cv2.line(im, tuple(int(v*s) for v in p[j, F.KI[a]]), tuple(int(v*s) for v in p[j, F.KI[b]]), c, 2, cv2.LINE_AA)
        row = [im]; C = src.to_world.T if cam is None else cam[j] @ src.to_world.T
        for clip in clips:
            cf = clip.frames[min(i, len(clip.frames)-1)]; rp = "Torso" if clip.rig.kind == "R6" else "LowerTorso"; k = clip.scale; c = render.Camera.__new__(render.Camera); piv = cf[rp][:3, 3] if not bust else (cf["Torso"] @ [0, 1, 0, 1])[:3] if clip.rig.kind == "R6" else (cf["UpperTorso"] @ [*clip.rig.joints["Head"]["c0"][:3, 3], 1])[:3]; c.M = C; c.eye = piv-C.T @ (XC[j]*k); c.f = ft.f*s*(.6 if bust else 1); c.w, c.h, c.c = W, H, piv; row.append(cv2.cvtColor(np.asarray(render.draw(c, [(render.boxes(clip.rig, cf), 1)], ss=1)), cv2.COLOR_RGB2BGR))
        out = np.concatenate(row, 1); wr.write(out)
        if q in keep: stills.append(out)
    wr.release()
    if vid.still: os.remove(path+".tmp.mp4"); cv2.imwrite(path+".jpg", stills[0]); return
    import shutil, subprocess; ff = shutil.which("ffmpeg"); ok = bool(ff) and subprocess.run([ff, "-v", "error", "-y", "-i", path+".tmp.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", path+".mp4"]).returncode == 0
    if ok: os.remove(path+".tmp.mp4")
    else: os.replace(path+".tmp.mp4", path+".mp4")
    k = 2; g = [cv2.resize(x, None, fx=.62, fy=.62, interpolation=cv2.INTER_AREA) for x in stills]; g += [np.zeros_like(g[0])]*(-len(g) % k); cv2.imwrite(path+".jpg", np.concatenate([np.concatenate(g[i:i+k], 1) for i in range(0, len(g), k)]), [cv2.IMWRITE_JPEG_QUALITY, 88])


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("clip"); a.add_argument("--quality", choices=["super", "medium", "weak"]); a.add_argument("-o", "--out", default="mocap_out"); a.add_argument("--name"); a.add_argument("--rig", action="append")
    a.add_argument("--subject", default="auto", choices=["auto", "person", "drawing", "roblox"]); a.add_argument("--body", choices=["R6", "R15"], help="body of the Roblox character in the video, if the guess is wrong"); a.add_argument("--who", type=int, default=0); a.add_argument("--start", type=float); a.add_argument("--end", type=float); a.add_argument("--look", action="store_true")
    a.add_argument("--kind", default="other"); a.add_argument("--loop", action="store_true"); a.add_argument("--travel", default="auto", choices=["auto", "stay", "keep"]); a.add_argument("--tol", type=float, default=1.0); a.add_argument("--no-compare", action="store_true"); o = a.parse_args()
    pic = o.clip.lower().endswith(PICTURE)
    if not o.quality and not o.look and not pic: print(ASK); return 3
    level = o.quality or ("super" if pic and not o.look else "weak"); say = Log(); os.makedirs(o.out, exist_ok=True); name = o.name or "".join(c for c in os.path.splitext(os.path.basename(o.clip))[0] if c.isalnum() or c in "_-")[:40] or "Capture"; base = os.path.join(o.out, name)
    vid = Video(o.clip, o.start, o.end, SIDE[level], 15 if level == "weak" else None); shots = vid.shots(); say(f"{len(vid)} frames, {vid.w}x{vid.h}, {vid.rate:.0f} fps, {len(shots)} shot(s)")
    if len(shots) > 1: print("  camera cuts at", ", ".join(f"{vid.t[a_]:.2f}s" for a_, _ in shots[1:]), "- one shot is used; choose another with --start/--end")
    order = sorted(shots, key=lambda s: s[0]-s[1]); nets = None
    for a_, b_ in order[:3]:
        if b_-a_ < 4: continue
        frames = vid.unique(a_, b_); nets, found, score = subjects(vid, frames, o.subject, say)
        if max(score.values()) > .2: break
    if nets is None: sys.exit("NO USABLE SHOT: every shot is shorter than 4 frames")
    kind = max(score, key=lambda k: score[k]*(1.15 if k == "roblox" else 1)); say("readers:", ", ".join(f"{k} {v:.2f}" for k, v in score.items()), "->", kind)
    flat = None
    if kind == "person" and "roblox" in nets:                      # the other reader also knows drawn from filmed
        q = [(vid[i], c[min(o.who, len(c)-1)]["box"]) for i, c in found[kind] if c]; flat = nets["roblox"].drawn(q, vid.w, vid.h, F.default_focal(vid.w, vid.h, True)) > 0; say("it looks "+("drawn (2D)" if flat else "filmed or 3D"))
    if o.look:
        i, c = max(found[kind], key=lambda x: len(x[1])); im = vid[i]
        for k, q in enumerate(c): lo, hi = q["kp"].min(0).astype(int), q["kp"].max(0).astype(int); cv2.rectangle(im, tuple(map(int, lo)), tuple(map(int, hi)), (60, 220, 255), 2); cv2.putText(im, str(k), (int(lo[0]), int(lo[1])-6), 0, 1.0, (60, 220, 255), 3)
        cv2.imwrite(base+"_who.jpg", im); print(f"{len(c)} character(s), numbered in {base}_who.jpg; choose with --who"); print("\n".join(f"  {k}: "+(("R6" if q["six"] > 0 else "R15")+(", drawn (2D)" if q["draw"] > 0 else ", 3D") if kind == "roblox" else "person or drawn figure") for k, q in enumerate(c))); return 0
    i0, who = choose(found[kind], o.who, vid); at = int(np.where(frames == i0)[0][0]); ft, up, seen = (solve_roblox(nets["roblox"], vid, frames, who["box"], at, level, say, o.body) if kind == "roblox" else solve_person(nets["person"], vid, frames, who["box"], at, level, say, o.subject == "drawing" or bool(flat) and o.subject == "auto"))
    frames = getattr(ft, "frames", frames)
    cam, turn, slides = still_camera(vid, frames, crop_from_fit(ft), ft.f) if level != "weak" and not pic else (None, 0, 0)
    if slides > .25: say("NOTE: the camera itself travels in this shot. The poses are fine, but the distance the character walks may be wrong: compare, or use --travel stay")
    if cam is not None: say(f"the camera turns by up to {turn:.0f} degrees: removed")
    if np.ndim(up) == 2: u = up if cam is None or len(up) != len(cam) else np.einsum("tji,tj->ti", cam, up); m = np.median(u, 0); up = m/np.linalg.norm(m)
    src = RT.Source(ft, up, cam, hands=ft.o.extra.get("hands")); bust = "legs" in getattr(ft, "gone", ())
    if bust and src.stand(): say("the legs stand still on both feet, because the picture does not show them")
    clips, rep = [], {}; total, parts, per = ft.error()
    if o.loop: lim = chk.KINDS.get(o.kind, (None,))[0] or (.35, 6.0); l0, l1, gap = src.cut_loop(lim[0]*.75, lim[1]*1.3); say(f"loop found: {l0-ft.o.t[0]:.2f}s to {l1-ft.o.t[0]:.2f}s of the shot, the ends were {gap:.0f} degrees apart")
    np.savez_compressed(base+"_motion.npz", t=src.t, R=src.R.astype(np.float32), root=src.root.astype(np.float32), on=src.on, offsets=src.sk.offsets().astype(np.float32), body=src.sk.kind, parts=F.SEG)
    for r in o.rig or ["R6", "R15"]:
        rig = core.Rig.load(r); c = RT.apply(src, rig, name, o.travel, o.loop, o.kind); clips.append(c); T, Fr = c.times, c.frames
        for t_, w_, v_ in c.hit_times: c.keys.insert(-1, dict(t=t_, label="hit", sync=True)); c.syncs.append(t_)
        tol = o.tol
        while True:
            data = export.compress(c, T, Fr, tol); e = export.fidelity(c, Fr, export.playback(c, data, T))
            if e[0] < .045 or tol < .15: break
            tol *= .6
        tag = f"{base}_{rig.kind}"; lua = export.luau(c, data, len(T)-1); open(tag+".lua", "w", encoding="utf-8", newline="\n").write(lua); export.rbxmx(c, data, len(T)-1, tag+".rbxmx"); render.sheet(c, T, Fr, tag+"_sheet.png", n=10); m = RT.match(c, src); res, st = chk.check(c, T, Fr); rep[rig.kind] = dict(travel_studs=round(c.travel, 1), match_deg={k: round(float(v.mean()), 1) for k, v in m.items()}, hits=[dict(frame=round(h[0]*60), part=h[1], speed=round(h[2])) for h in c.hit_times], notes=[f"{x[0]} {x[1]}: {x[2]}" for x in res if x[1] not in ("contact",)], files=[tag+".rbxmx", tag+".lua", tag+".anim.json"]); say(f"{rig.kind}: {c.length:.2f}s, {sum(map(len, data.values()))} poses, hits {[h['frame'] for h in rep[rig.kind]['hits']]}, limb directions within {np.mean([v.mean() for v in m.values()]):.1f} deg of the video skeleton")
    render.viewer([(c, c.times, c.frames) for c in clips], base+".html"); opened = None
    if any(c.rig.kind == "R15" for c in clips) and len(clips[0].frames) < 60*20:
        s_, opened = tospec.make(clips, dict(weak=8.0, medium=5.0, super=3.5)[level], o.kind); s_ = one_pose(s_) if pic else s_; open(base+".spec.json", "w", encoding="utf-8", newline="\n").write(tospec.dump(s_)); say(f"open spec for editing: {len(s_['keys'])} keys, differs from the capture by "+", ".join(f"{k} {v['deg']} deg" for k, v in opened.items()))
    if pic: print("\nTHE POSE, as a key for a spec (change \"f\" and add an \"ease\"):\n"+json.dumps(s_["keys"][0], ensure_ascii=False)+"\n")
    if not o.no_compare: compare(base+"_compare", vid, frames, ft, src, clips, cam, bust=bust); say("comparison picture written" if pic else "comparison video written")
    ex = ft.o.extra; info = dict(open_spec=opened, name=name, quality=level, subject=seen, picture="drawn, 2D" if getattr(ft, "flat", flat) else "3D", frames=len(frames), seconds=round(float(src.t[-1]), 3), focal=round(ft.f), certainty=round(min(1, getattr(ft, "sure", 4)/4), 2), not_visible=getattr(ft, "gone", []), used_seconds=[round(float(vid.t[frames[0]]), 2), round(float(vid.t[frames[-1]]), 2)], error_percent=round(total, 2), error_by_part={k: round(v, 2) for k, v in parts.items()}, worst_frames=[int(frames[i]) for i in np.argsort(-per)[:5]], rounds=[round(float(h), 3) for h in ft.held], rigs=rep)
    if "curl" in ex and np.isfinite(ex["curl"]).any(): info["fingers"] = dict(order=["thumb", "index", "middle", "ring", "little"], note="0 straight, 1 closed. R6 and standard R15 hands have no finger joints; use these for a rig that has them or for hand props", t=[round(float(x), 3) for x in ft.o.t], right=np.where(np.isfinite(ex["curl"][:, 0]), np.round(ex["curl"][:, 0], 2), -1).tolist(), left=np.where(np.isfinite(ex["curl"][:, 1]), np.round(ex["curl"][:, 1], 2), -1).tolist())
    json.dump(info, open(base+"_report.json", "w", encoding="utf-8"), indent=1); print(f"\nDIFFERENCE FROM THE VIDEO  {total:.2f}% of body height  |  "+"  ".join(f"{k} {v:.1f}%" for k, v in parts.items())); print("files:", ", ".join(sorted(x for x in os.listdir(o.out) if x.startswith(name)))); return 0


def hush():
    """the reading libraries print hundreds of lines straight to the console. They go to a file; Python's own errors stay visible"""
    import tempfile
    try:
        keep = os.dup(2); log = os.open(os.path.join(tempfile.gettempdir(), "proanim_mocap.log"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC); os.dup2(log, 2); os.close(log); sys.stderr = os.fdopen(keep, "w", encoding="utf-8", errors="replace", buffering=1)
    except OSError: pass


if __name__ == "__main__":
    hush()
    try: sys.exit(main())
    except (core.SpecError, FileNotFoundError, ValueError) as e: sys.exit(f"ERROR: {e}")
