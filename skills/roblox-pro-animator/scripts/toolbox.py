#!/usr/bin/env python3
"""toolbox: works on animations that already exist (made by hand, by a plugin, recorded, or by another tool).

  python toolbox.py list  file.rbxmx                      which animations are in the file (.rbxmx .rbxlx, or .json from assets/ReadClip.luau)
  python toolbox.py read  file.rbxmx [--name Punch] [--kind m1] [-o out]
        reads it, checks it, draws it, and writes it for BOTH bodies: R6 -> R15 and R15 -> R6, plus an open spec to edit
  python toolbox.py clean file.rbxmx --amount 1.0         the same, with the shaking taken out first (hits keep their snap)
  python toolbox.py guide heavy                           what a move of this kind needs: timing, poses, nearest example, commands
"""
import argparse, json, math, os, re, sys, types
import xml.etree.ElementTree as ET
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "mocap")]
import numpy as np
import core, render, check as chk, export
FPS = core.FPS
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8", errors="replace")
CF = ("X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22")
PRIORITY = {0: "Idle", 1: "Movement", 2: "Action", 3: "Action2", 4: "Action3", 5: "Action4", 1000: "Core"}


# ---------------------------------------------------------------- reading
def load(path):
    """every animation in a file -> [dict(name, loop, priority, keys=[dict(t, marks, poses={part: (12 numbers, style, direction)})])]"""
    raw = open(path, "rb").read()
    if raw[:8] == b"<roblox!": raise core.SpecError("this is the binary .rbxm/.rbxl format. In Studio: right click the animation, Save to File, type .rbxmx. Or run assets/ReadClip.luau on it")
    if raw.lstrip()[:1] in (b"{", b"["): d = json.loads(raw.decode("utf-8")); return [_dumped(x) for x in (d if isinstance(d, list) else [d])]
    out = []; root = ET.fromstring(raw)
    get = lambda it, n: next((e for e in (it.find("Properties") if it.find("Properties") is not None else []) if e.get("name") == n), None)
    val = lambda it, n, d=None: d if get(it, n) is None or get(it, n).text is None else get(it, n).text
    def poses(it, into):
        for p in it.findall("Item"):
            if p.get("class") != "Pose": continue
            c = get(p, "CFrame")
            if c is not None and float(val(p, "Weight", 1)) > 0: into[val(p, "Name")] = ([float(c.find(k).text) for k in CF], int(val(p, "EasingStyle", 0)), int(val(p, "EasingDirection", 0)))
            poses(p, into)
        return into
    for ks in (i for i in root.iter("Item") if i.get("class") == "KeyframeSequence"):
        keys = []
        for k in ks.findall("Item"):
            if k.get("class") != "Keyframe": continue
            keys.append(dict(t=float(val(k, "Time", 0)), marks=[(val(m, "Name", ""), val(m, "Value", "") or "") for m in k.findall("Item") if m.get("class") == "KeyframeMarker"], poses=poses(k, {})))
        if keys: out.append(dict(name=val(ks, "Name", "Animation"), loop=val(ks, "Loop", "false") == "true", priority=PRIORITY.get(int(val(ks, "Priority", 2)), "Action"), keys=sorted(keys, key=lambda k: k["t"])))
    return out


def _dumped(d):
    return dict(name=d["name"], loop=bool(d.get("loop")), priority=d.get("priority", "Action"), keys=sorted((dict(t=float(k["t"]), marks=[tuple(m) for m in k.get("marks", [])], poses={p: (v[:12], int(v[12]) if len(v) > 12 else 0, int(v[13]) if len(v) > 13 else 0) for p, v in k["poses"].items()}) for k in d["keys"]), key=lambda k: k["t"]))


def body_of(a):
    names = {p for k in a["keys"] for p in k["poses"]}
    if names & {"UpperTorso", "LowerTorso", "RightUpperArm", "LeftUpperLeg", "RightLowerArm", "LeftHand"}: return "R15"
    if names & {"Torso", "Right Arm", "Left Arm", "Right Leg", "Left Leg"}: return "R6"
    raise core.SpecError(f"{a['name']}: not an R6 or R15 character animation (parts: {', '.join(sorted(names)[:8])})")


def ease(x, style, way):
    """progress between two keys the way Roblox blends poses (measured in the engine; the old Cubic really has In and Out swapped)"""
    if style == 0 or x <= 0 or x >= 1: return x
    if style == 1: return 1.0 if way == 0 or way == 2 and x >= .5 else 0.0
    def elastic(u): return 1+2**(-10*u)*math.sin((u-.075)*2*math.pi/.3)
    def bounce(u):
        for a, b, c in ((1/2.75, 0, 0), (2/2.75, 1.5/2.75, .75), (2.5/2.75, 2.25/2.75, .9375), (9, 2.625/2.75, .984375)):
            if u < a: return 7.5625*(u-b)**2+c
    f = {2: elastic, 4: bounce}.get(style, lambda u: 1-(1-u)**3)            # f slows down towards the next key
    slow_in = way == (1 if style == 3 else 0)
    if way == 2 and style == 2: u = 2*x-1; w = .5*2**(-10*abs(u))*math.sin((abs(u)-.1125)*2*math.pi/.45); return 1+w if u >= 0 else -w
    if way == 2 and style == 4: return .5*(1-f(1-2*x)) if x < .5 else .5+.5*(1-f(2-2*x))
    if way == 2: return .5*(1-f(1-2*x)) if x < .5 else .5+.5*f(2*x-1)
    return 1-f(1-x) if slow_in else f(x)


def bake(a, rig):
    """-> times, frames (every part in the world) at 60 a second"""
    end = a["keys"][-1]["t"]; n = max(2, int(round(end*FPS)))+1; times = np.linspace(0, max(end, 1/FPS), n); tracks = {}
    for k in a["keys"]:
        for p, (v, st, wy) in k["poses"].items():
            if p in rig.joints: R = np.array(v[3:], float).reshape(3, 3); tracks.setdefault(p, []).append((k["t"], core.q_from_m(R), np.array(v[:3], float), st, wy))
    frames = []
    for t in times:
        T = {}
        for p, ks in tracks.items():
            i = max((j for j in range(len(ks)) if ks[j][0] <= t+1e-6), default=0); A = ks[i]
            if i == len(ks)-1 or t < A[0]: q, w = A[1], A[2]
            else: B = ks[i+1]; q, w = export._lerp(A[1:3], B[1:3], ease((t-A[0])/max(1e-6, B[0]-A[0]), A[3], A[4]))
            T[p] = core.tf(core.m_from_q(q), w)
        frames.append(rig.fk(T))
    return times, frames


# ---------------------------------------------------------------- cleaning
def clean(rig, times, frames, amount=1.0, loop=False):
    """takes the shaking out: every joint is smoothed along time, less where it moves fast, so that hits keep their snap"""
    import retarget as RT
    dt = times[1]-times[0]; T = [rig.transforms(f) for f in frames]; n = len(T); new = [dict(x) for x in T]
    for p in rig.order:
        q = np.array([core.q_from_m(t[p][:3, :3]) for t in T]); w = np.array([t[p][:3, 3] for t in T])
        for i in range(1, n):
            if q[i] @ q[i-1] < 0: q[i] = -q[i]
        pad = min(n-1, 12); wrap = (lambda x: np.concatenate([x[-pad-1:-1], x, x[1:pad+1]])) if loop else (lambda x: np.concatenate([x[:1]]*pad+[x]+[x[-1:]]*pad))
        soft = lambda x, s: RT.smooth1(wrap(x), s, dt)[pad:pad+n]
        slow = soft(q, .05*amount); mild = soft(q, .012*amount); v = np.linalg.norm(np.gradient(soft(q, .03), axis=0), axis=1)*2/dt      # rad/s
        k = np.clip(1-(v-2.5)/6, 0, 1)[:, None]; Q = slow*k+mild*(1-k); Q /= np.linalg.norm(Q, axis=1, keepdims=True); W = soft(w, .035*amount)
        if not loop:
            for e in (0, n-1): Q[e], W[e] = q[e], w[e]
        for i in range(n): new[i][p] = core.tf(core.m_from_q(Q[i]), W[i])
    return [rig.fk(t) for t in new]


def shake(rig, frames):
    """how much the joints tremble, in degrees: how far a joint usually is from the middle of the frames around it. Measured in the calm part of the clip, so that fast hits do not count"""
    T = [rig.transforms(f) for f in frames]
    if len(T) < 5: return 0.0
    e = [np.percentile([core.rot_angle(core.m_from_q(export._lerp((core.q_from_m(T[i-1][p][:3, :3]), np.zeros(3)), (core.q_from_m(T[i+1][p][:3, :3]), np.zeros(3)), .5)[0]), T[i][p][:3, :3]) for i in range(1, len(T)-1)], 30) for p in rig.order]
    return float(np.mean([x for x in e if x > 1e-3] or [0]))


# ---------------------------------------------------------------- the other body
def source(rig, times, frames):
    """a finished motion as the neutral skeleton that retarget.py puts on any body"""
    import fit as F, retarget as RT
    n = len(frames); R = np.zeros((n, F.S, 3, 3)); g = lambda p: np.stack([f[p][:3, :3] for f in frames]); at = lambda p: np.stack([f[p][:3, 3] for f in frames]); sk = F.Skeleton(rig.kind); D = None
    if rig.kind == "R6":
        for p, ss in F.R6SEG.items():
            for s in ss: R[:, F.SI[s]] = g(p)
        D = np.zeros((n, 2, 3)); T = g("Torso"); root = at("Torso")
        for i, (s, side) in enumerate(((1, "Right"), (-1, "Left"))): top = at(side+" Arm")+g(side+" Arm")[:, :, 1]*.5; D[:, i] = np.einsum("tji,tj->ti", T, top-root)-[s*1.5, .5, 0]
    else:
        for p, s in F.R15SEG.items():
            if "Hand" not in p: R[:, F.SI[s]] = g(p)
        root = at("LowerTorso")
    return RT.Source(types.SimpleNamespace(o=types.SimpleNamespace(t=np.asarray(times, float)), R=R, root=root, sk=sk, D=D), yaw=0)


def write(clip, base, tol=1.0):
    import roanim
    T, Fr = clip.times, clip.frames; data, (e, part, f) = roanim.fit(clip, T, Fr, tol); tag = f"{base}_{clip.rig.kind}"
    open(tag+".lua", "w", encoding="utf-8", newline="\n").write(export.luau(clip, data, len(T)-1)); export.rbxmx(clip, data, len(T)-1, tag+".rbxmx"); render.sheet(clip, T, Fr, tag+"_sheet.png", n=10)
    res, _ = chk.check(clip, T, Fr); print(f"\n== {clip.name} {clip.rig.kind}  {clip.length:.2f}s  {sum(map(len, data.values()))} poses, largest export error {e:.3f} studs")
    for r in res: print(f"  {r[0]}  {r[1]}: {r[2]}")


def convert(a, out, kind=None, amount=0.0, name=None, tol=5.0):
    """one animation -> checked, drawn and exported for R6 and R15, with an open spec"""
    import retarget as RT, tospec
    me = body_of(a); rig = core.Rig.load(me); times, frames = bake(a, rig); shaky = shake(rig, frames); name = name or re.sub(r"_R(6|15)$", "", "".join(c for c in a["name"] if c.isalnum() or c in "_-")) or "Clip"; kind = kind or ("other" if not a["loop"] else "idle")
    print(f"{a['name']}: {me}, {times[-1]:.2f}s, {len(a['keys'])} keyframes, {'loops, ' if a['loop'] else ''}{a['priority']}, trembles {shaky:.2f} deg"+("  (over 0.4: worth `clean`)" if shaky > .4 and not amount else ""))
    if amount: frames = clean(rig, times, frames, amount, a["loop"]); print(f"cleaned: trembles {shake(rig, frames):.2f} deg now")
    src = source(rig, times, frames); marks = [(k["t"], n, v) for k in a["keys"] for n, v in k["marks"]]; clips = []; base = os.path.join(out, name)
    for r in ("R6", "R15"):
        c = RT.apply(src, core.Rig.load(r), name, "keep", False, kind)
        if r == me and not amount: c.times, c.frames = times, frames; c.length = float(times[-1])       # its own body keeps the exact original motion
        elif r == me:                                        # cleaned: the feet are locked to the floor again, the upper body stays the cleaned one
            for i in range(min(len(frames), len(c.frames))): t, o = c.rig.transforms(c.frames[i]), rig.transforms(frames[i]); t.update({h: o[h] for h in o if not any(w in h for w in ("Leg", "Foot", "LowerTorso")) and h != "Torso"}); c.frames[i] = c.rig.fk(t)
        c.loop = a["loop"]; c.spec["priority"] = a["priority"]; c.events = [dict(t=min(t, c.length), name=n, value=v) for t, n, v in marks]
        hit = [t for t, n, _ in marks if n.lower() in ("hit", "impact", "contact", "damage")] or [h[0] for h in RT.find_hits(c)][:4] if kind in chk.ATTACK or kind == "other" else []
        for t in hit: c.keys.insert(-1, dict(t=t, label="hit", sync=True)); c.syncs.append(t)
        clips.append(c); write(c, base)
    render.viewer([(c, c.times, c.frames) for c in clips], base+".html")
    if len(times) < FPS*20:
        s, rep = tospec.make(clips, tol, kind, a["priority"]); s["loop"] = a["loop"]
        if marks: s["events"] = [dict(f=round(t*FPS), name=n, **({"value": v} if v else {})) for t, n, v in marks]
        open(base+".spec.json", "w", encoding="utf-8", newline="\n").write(tospec.dump(s)); print(f"\nopen spec: {len(s['keys'])} keys, differs from the original by "+", ".join(f"{k} {v['deg']} deg" for k, v in rep.items()))
    print("files:", ", ".join(sorted(f for f in os.listdir(out) if f.startswith(name)))); return clips


# ---------------------------------------------------------------- what does this move need?
NEED = {
    "m1": ("m1_right m1_left hook_right uppercut_right slash_1 slash_2", "guard, load the opposite way, contact, follow through, back to guard", "0.08-0.32 s of wind-up, 3-7 frames from the far end to the hit"),
    "heavy": ("lunge_cross heavy_slam kick_round slash_heavy hammer_slam", "guard, big load, hang (still loading, slowly), contact, follow, held pose, recovery", "0.25-0.9 s of wind-up, the hang takes a third of it"),
    "finisher": ("finisher", "several hits that each start from the pose before, the last one with the longest hang", "1.2 s and more, every hit heavier than the one before"),
    "idle": ("idle idle_fight idle_sword", "two poses that breathe: chest first, then shoulders, then hands", "1.4-5 s, loop"),
    "walk": ("walk walk_proud", "contact, down, passing, up, then the same mirrored", "0.6-1.25 s, loop"),
    "run": ("run sprint_low", "contact, down, push off, both feet in the air, then mirrored", "0.4-0.8 s, loop"),
    "jump": ("jump fall", "crouch, stretch, tuck", "0.2-0.9 s"), "land": ("land", "touch with straight legs, sink, come up", "0.2-0.8 s"), "dash": ("dash", "lean first, then go, one long held shape", "0.2-0.8 s"),
    "hit": ("hit_light hit_heavy", "the part that was hit goes first, the rest is dragged along", "0.2-0.9 s, the first frame is already far away"), "block": ("block", "arms cover, knees sink, small push back on impact", "in within 0.1 s"),
    "emote": ("wave", "one clear idea, held long enough to be read", "free"), "other": ("m1_right idle", "tell it in two to four still pictures first", "free"),
}


def guide(kind):
    if kind not in NEED: raise core.SpecError(f"kinds: {', '.join(NEED)}")
    ex, poses, time = NEED[kind]; first = ex.split()[0]; L = chk.KINDS[kind]
    print(f"""{kind.upper()}
story poses   {poses}
timing        {time}{f"; whole move {L[0][0]:g}-{L[0][1]:g} s" if L[0] else ""}{f"; {L[2][0]:g}-{L[2][1]:g} s after the hit" if L[2] else ""}
start from    examples/{first}.json   (others: {', '.join(ex.split()[1:]) or 'none'})

1  copy examples/{first}.json to move.json; change name and the story poses; leave the timing for later
2  python scripts/roanim.py frame move.json 14 --view side      look at every story pose alone, from the side: one clear line?
3  python scripts/roanim.py check move.json                     0 fail
4  python scripts/roanim.py make move.json -o out               study both sheets, R6 and R15
5  python scripts/roanim.py judge move.json                     90 and more; then polish --seconds 30
6  put it in the game: references/studio.md{', with assets/Juice.luau for hit stop, shake and trail' if kind in ('m1', 'heavy', 'finisher') else ''}""")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("cmd", choices=["list", "read", "clean", "guide"]); a.add_argument("file"); a.add_argument("--name"); a.add_argument("--kind"); a.add_argument("--amount", type=float, default=1.0); a.add_argument("-o", "--out", default="anim_out"); o = a.parse_args()
    if o.cmd == "guide": guide(o.file); return 0
    L = load(o.file)
    if not L: raise core.SpecError("no KeyframeSequence in this file")
    if o.cmd == "list":
        for x in L: print(f"{x['name']:32} {body_of(x):4} {x['keys'][-1]['t']:.2f}s  {len(x['keys'])} keyframes{'  loop' if x['loop'] else ''}  {x['priority']}")
        return 0
    pick = [x for x in L if not o.name or x["name"].lower() == o.name.lower()]
    if not pick: raise core.SpecError(f"no animation called {o.name}. There are: {', '.join(x['name'] for x in L)}")
    os.makedirs(o.out, exist_ok=True)
    for x in pick[:12]: convert(x, o.out, o.kind, o.amount if o.cmd == "clean" else 0)
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except (core.SpecError, FileNotFoundError) as e: sys.exit(f"ERROR: {e}")
