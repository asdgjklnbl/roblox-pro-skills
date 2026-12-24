#!/usr/bin/env python3
"""roanim: pose spec (JSON) -> checked, previewed Roblox animation for R6 and R15.

  python roanim.py make  spec.json [-o out] [--rig R6|R15|rig.json] [--fast]   everything: check, sheets, GIF, viewer, Luau, rbxmx
  python roanim.py check spec.json                                              numbers only (quickest loop)
  python roanim.py frame spec.json 12 [--view front]                            one big frame
  python roanim.py place a.json b.json [-o out]                                 one .rbxlx place that plays them all on R6 + R15 dummies
  python roanim.py judge spec.json                                              mark out of 100 for each body, and what costs points
  python roanim.py polish spec.json [--seconds 45] [-o out]                     tries small changes by itself, keeps what raises the mark
  python roanim.py remix spec.json [--mirror] [--power 1.2] [--speed 1.1]       a variation as a new spec
  python roanim.py remix a.json b.json c.json --name combo [--split]            several moves linked into one combo; --split: also one clip per hit
  python roanim.py open  spec.json                                              the same move with every key written out in full
  python roanim.py list                                                         example specs and poses
"""
import argparse, glob, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import numpy, PIL  # noqa: F401
except ImportError: sys.exit("needs numpy and Pillow:  python -m pip install numpy pillow")
import core, render, check as chk, export
EX = os.path.join(core.HERE, "..", "examples")
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def find(p):
    for c in (p, p+".json", os.path.join(EX, p), os.path.join(EX, p+".json")):
        if os.path.isfile(c): return c
    raise core.SpecError(f"no such spec: {p}")


def clips(spec, rigs):
    for r in rigs or spec.get("rigs", ["R6", "R15"]):
        clip = core.Clip(spec, core.Rig.load(r)); times, frames = clip.bake(); yield clip, times, frames


def report(clip, times, frames):
    res, st = chk.check(clip, times, frames); bad = sum(r[0] == "FAIL" for r in res); warn = sum(r[0] == "WARN" for r in res)
    print(f"\n== {clip.name} {clip.rig.kind}  {clip.length:.3f}s  {len(clip.keys)} keys  {'LOOP ' if clip.loop else ''}-> {bad} fail, {warn} warn")
    for r in res: print(f"  {r[0]}  {r[1]}: {r[2]}")
    print("  stats:", st); return bad, warn


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("cmd", choices=["make", "check", "frame", "place", "list", "judge", "polish", "remix", "open"])
    a.add_argument("spec", nargs="*"); a.add_argument("-o", "--out", default="anim_out"); a.add_argument("--rig", action="append")
    a.add_argument("--view", default="34"); a.add_argument("--fast", action="store_true", help="skip the GIF and arc sheet"); a.add_argument("--frames", type=int, default=12); a.add_argument("--tol", type=float, default=1.0)
    a.add_argument("--seconds", type=float, default=45); a.add_argument("--mirror", action="store_true"); a.add_argument("--power", type=float); a.add_argument("--speed", type=float); a.add_argument("--only", choices=["upper", "lower"], help="remix: keep only the arms, head and chest, or only the legs, so that it plays over a walk"); a.add_argument("--split", action="store_true", help="also write the combo as one clip per hit"); a.add_argument("--link", type=float, default=5, help="frames between two hits of a combo"); a.add_argument("--name"); a.add_argument("--seed", type=int, default=1); a.add_argument("--jobs", type=int, default=4)
    o = a.parse_args()
    if o.cmd == "list":
        for f in sorted(glob.glob(os.path.join(EX, "*.json"))):
            s = core.load_spec(f); print(f"{os.path.basename(f)[:-5]:24} {s.get('kind', ''):9} {s.get('note', '')}")
        print("poses:", ", ".join(core.load_poses())); return 0
    if not o.spec: a.error("give a spec file")
    if o.cmd != "check": os.makedirs(o.out, exist_ok=True)
    if o.cmd == "place":
        xml, ref, tru = [], [0], {}
        for s in o.spec:
            for clip, times, frames in clips(core.load_spec(find(s)), o.rig): xml.append(export.clip_xml(clip, fit(clip, times, frames, o.tol)[0], len(times)-1, ref)); tru[f"{clip.name}_{clip.rig.kind}"] = export.truth(clip, times, frames)
        with open(os.path.join(core.HERE, "..", "assets", "showcase.server.lua"), encoding="utf-8") as f: print(export.place(xml, os.path.join(o.out, "AnimationShowcase.rbxlx"), f.read(), tru))
        return 0
    if o.cmd in ("judge", "polish", "remix", "open"): return shape(o)
    if o.cmd == "frame": o.frame = int(o.spec.pop()) if o.spec[-1].isdigit() else 0
    return max(one(core.load_spec(find(s)), o) for s in o.spec)


def shape(o):
    """judge, polish, remix, open: everything that works on the spec itself"""
    import improve as I, tospec
    specs = [core.load_spec(find(s)) for s in o.spec]
    def tell(j):
        for r, x in j.items():
            print(f"{r:4} {x['score']:5.1f} / 100   "+"  ".join(f"{k} {v:.2f}" for k, v in x["marks"].items()))
            for w in x["words"]: print("       ", w)
    def write(s):
        p = os.path.join(o.out, s["name"]+".json"); open(p, "w", encoding="utf-8", newline="\n").write(tospec.dump(s)); print("written:", p); return p
    if o.cmd == "judge":
        for s in specs: print("==", s.get("name")); tell(I.judge(s, o.rig or ("R6", "R15")))
        return 0
    if o.cmd == "polish":
        for s in specs:
            before = I.judge(s); q, j, log = I.polish(s, o.seconds, seed=o.seed, jobs=o.jobs); print("\n".join("  "+x for x in log[-12:])); print("before:"); tell(before); print("after:"); tell(j); q["name"] = o.name or s.get("name", "move")+"_polished"; write(q)
        return 0
    if o.cmd == "open": write(I.expand(specs[0])); return 0
    s = I.chain(specs, o.link, o.name) if len(specs) > 1 else I.expand(specs[0])
    if o.mirror: s = I.mirror(s)
    if o.power: s = I.power(s, min(1.6, max(.4, o.power)))
    if o.speed: s = I.retime(s, o.speed)
    if o.only: L = ["Right Leg", "Left Leg", "Torso", "LowerTorso"]+[x+y for x in ("Right", "Left") for y in ("UpperLeg", "LowerLeg", "Foot")]; s["exclude"] = L if o.only == "upper" else ["Right Arm", "Left Arm", "Head", "UpperTorso"]+[x+y for x in ("Right", "Left") for y in ("UpperArm", "LowerArm", "Hand")]
    if o.name: s["name"] = o.name
    elif len(specs) == 1 and s["name"] == specs[0].get("name"): s["name"] += "_v2"
    write(s); tell(I.judge(s))
    if o.split and len(specs) > 1:
        print("one clip per click:")
        for q in I.pieces(s, specs): write(q); tell(I.judge(q))
    return 0


def fit(clip, times, frames, tol):
    """tighten until the exported keys reproduce the motion"""
    while True:
        data = export.compress(clip, times, frames, tol); e = export.fidelity(clip, frames, export.playback(clip, data, times))
        if e[0] < 0.045 or tol < 0.15: return data, e
        tol *= 0.6


def one(spec, o):
    allc, bad = [], 0
    for clip, times, frames in clips(spec, o.rig):
        tag = os.path.join(o.out, f"{clip.name}_{clip.rig.kind}")
        if o.cmd == "frame":
            i = min(len(frames)-1, round(o.frame/core.FPS/clip.length*(len(frames)-1))); c, sp = render.framing(clip.rig, frames, clip.prop)
            p = f"{tag}_f{o.frame}_{o.view}.png"; render.draw(render.Camera(o.view, 700, 700, c, sp), [(render.boxes(clip.rig, frames[i], clip.prop), 1)]).save(p); print(p); continue
        bad += report(clip, times, frames)[0]
        if o.cmd == "check": continue
        steps = len(times)-1; data, (e, part, fi) = fit(clip, times, frames, o.tol)
        lua = export.luau(clip, data, steps)
        with open(tag+".lua", "w", encoding="utf-8", newline="\n") as f: f.write(lua)
        export.rbxmx(clip, data, steps, tag+".rbxmx"); render.sheet(clip, times, frames, tag+"_sheet.png", n=o.frames)
        print(f"  export: {sum(map(len, data.values()))} poses, {len(lua)/1024:.1f} KB Luau, largest error {e:.3f} studs ({part}, f{fi})")
        if not o.fast:
            tips = ["handR", "handL", "footR", "footL"]+(["prop"] if clip.prop else []); who = spec.get("strike") or max(tips, key=lambda k: render.speeds(clip, times, frames, k)[1].max())
            render.arcs(clip, times, frames, tag+"_arc.png", who)
        allc.append((clip, times, frames))
    if o.cmd == "make":
        n = os.path.join(o.out, allc[0][0].name)
        if not o.fast: render.gif(allc, n+".gif")
        if spec.get("camera"): open(n+"_Camera.luau", "w", encoding="utf-8", newline="\n").write(export.camera(spec))
        render.viewer(allc, n+".html"); print("\nfiles in", o.out+":", ", ".join(sorted(os.path.basename(f) for f in glob.glob(n+"*"))))
    return 1 if bad else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except core.SpecError as e: sys.exit(f"SPEC ERROR: {e}")
