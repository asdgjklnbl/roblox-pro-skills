"""A whole way of moving for a character, not one clip: idle, idle_look, walk, run, sprint, crouch, jump, fall, land, climb, swim, swim_idle, dash, sit, sit_idle, drive, floor (sitting on the ground), hold (carrying a Tool). For R6 and R15, all in one style and joined to each other.

python scripts/pack.py board [-o styles.png]              every style, numbered, for the person to choose from
python scripts/pack.py ninja [-o out] [--only run,idle]    Pack_ninja.luau (for assets/Locomotion.luau, nothing to upload), pictures, a GIF, and a .rbxmx of every clip for those who do upload
python scripts/pack.py ninja --with "arm=1.4 lean=6"       your own change to a style (words below), written as Pack_ninja_own

STYLES is a table of words, so a new character is one line: how he stands (crouch, lean, width, toes, sway), how he steps (stride, lift, bob, turn, slow), what the arms do (arms, arm, raise, elbow), what the head does (head)."""
import base64, copy, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, export, render, learn
import check as chk
EX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples")
BASE = dict(crouch=0.0, lean=0.0, bob=1.0, turn=1.0, sway=1.0, shift=0.0, width=1.0, toes=0.0, stride=1.0, lift=1.0, slow=1.0, arms="swing", arm=1.0, raise_=0.0, elbow=0.0, head=0.0, breath=1.0, walk="walk", sneak="sneak", power=1.0, note="", ar="")
STYLES = dict(
    hero=dict(note="clean and strong, chest up: the default for any game", ar="\u0628\u0637\u0644", lean=0, arm=1.05),
    ninja=dict(note="low, fast, arms stream behind", ar="\u0646\u064a\u0646\u062c\u0627", crouch=-.22, lean=9, bob=.55, turn=.7, stride=1.12, lift=.9, slow=.90, arms="back", head=-6),
    heavy=dict(note="a giant: slow, wide, every step has weight", ar="\u062b\u0642\u064a\u0644 / \u0639\u0645\u0644\u0627\u0642", walk="macho", crouch=-.10, lean=5, bob=.9, turn=.8, sway=1.4, shift=.10, width=1.35, toes=8, stride=1.0, lift=.8, slow=1.42, arms="hang", arm=.9, raise_=14, elbow=0, breath=1.6),
    cute=dict(note="small quick steps, arms out like a toddler", ar="\u0643\u064a\u0648\u062a", walk="happy", crouch=-.02, lean=-9, bob=1.0, turn=.9, sway=1.7, width=.85, stride=.78, lift=1.0, slow=.78, arms="out", arm=.8, raise_=30, elbow=-34, head=4),
    zombie=dict(note="arms ahead, one leg drags, head hangs", ar="\u0632\u0648\u0645\u0628\u064a", walk="zombie", crouch=-.10, lean=13, bob=1.0, turn=.45, sway=1.6, shift=.08, width=1.05, stride=.85, lift=.6, slow=1.55, arms="front", head=16, breath=1.4),
    robot=dict(note="exact steps, elbows at a right angle, no sway", ar="\u0631\u0648\u0628\u0648\u062a", walk="march", lean=3, bob=.3, turn=.25, sway=0, stride=.95, lift=1.1, slow=1.05, arms="robot", breath=.0),
    royal=dict(note="slow, tall, one hand behind the back", ar="\u0645\u0644\u0643\u064a", walk="lavish", crouch=.03, lean=9, bob=.8, turn=.6, sway=.7, width=.75, toes=6, stride=.92, lift=.8, slow=1.16, arms="behind", arm=.6, elbow=8, head=-3),
    swag=dict(note="shoulders roll, a bounce in every step", ar="\u0648\u0627\u062b\u0642", walk="cool", crouch=-.06, lean=2, bob=1.6, turn=1.1, sway=1.8, shift=.12, width=1.12, toes=10, stride=1.05, lift=1.0, slow=1.18, arms="swing", arm=1.5, raise_=8, elbow=0, head=-2, breath=1.2),
    ghost=dict(note="does not touch the ground, legs trail", ar="\u0634\u0628\u062d", lean=12, bob=1.4, turn=.5, sway=1.0, slow=1.5, arms="float", breath=2.4),
    hurt=dict(note="holds his side, one leg is short", ar="\u0645\u0635\u0627\u0628", walk="hurt", crouch=-.16, lean=16, bob=1.2, turn=.8, sway=1.6, shift=.10, stride=.78, lift=.6, slow=1.30, arms="hurt", head=8, breath=2.0),
    sad=dict(note="head down, arms hang, hardly lifts his feet", ar="\u062d\u0632\u064a\u0646", walk="sad", crouch=-.05, lean=9, bob=.8, turn=.8, sway=1.2, stride=.85, lift=.6, slow=1.34, arm=.7, raise_=-3, elbow=-6, head=20, breath=.8),
    old=dict(note="bent back, short careful steps", ar="\u0639\u062c\u0648\u0632", walk="old", crouch=-.16, lean=14, bob=.8, turn=.8, sway=1.4, width=1.05, toes=6, stride=.80, lift=.7, slow=1.45, arm=.8, raise_=4, elbow=8, head=-4, breath=1.2),
    scared=dict(note="small steps, shoulders up, looks everywhere", ar="\u062e\u0627\u064a\u0641", walk="scared", crouch=-.14, lean=8, bob=.8, turn=.5, sway=1.0, stride=.80, lift=.9, slow=1.05, arms="scared", head=-4, breath=2.6),
    drunk=dict(note="weaves from side to side, arms loose", ar="\u062f\u0627\u064a\u062e", walk="drunk", crouch=-.06, lean=4, bob=1.4, turn=.7, sway=2.2, shift=.22, width=1.1, toes=8, stride=.95, lift=1.0, slow=1.45, arm=1.1, raise_=10, elbow=-6, head=4, breath=1.4))
load = lambda n: core.load_spec(os.path.join(EX, n + ".json"))
r3 = lambda v: round(float(v), 3)

def arms(S, ph, side, k=1.0, run=False):
    """one arm at a phase of the step. ph 0 = this foot is in front (the arm is behind), 1 = the arm is in front"""
    w = 2 * ph - 1; sg = 1 if side == "R" else -1; m = S["arms"]; a, ra, el = S["arm"], S["raise_"], S["elbow"]
    if m == "swing" or m == "hang" or m == "out": top = (64 if run else 30) * a; return dict(swing=r3(w * top + (4 if m != "hang" else 8)), raise_=r3((7 if m != "out" else 10) + ra * (1 if not run or m == "hang" else .7)), twist=0, elbow=r3(max(2, (74 if run else 13) * (.92 + .16 * ph) * (1 if m != "out" else .3) + el * (.5 if run else 1))))
    if m == "back": return dict(swing=r3(-58 + 5 * w) if run else r3(-14 + w * 14), raise_=r3(17 + 2 * w) if run else 12, twist=0, elbow=6 if run else 22)
    if m == "front": return dict(swing=r3((82 if side == "R" else 70) + 7 * w), raise_=r3(3 + 3 * ph), twist=0, elbow=r3(12 + 8 * ph))
    if m == "robot": return dict(swing=r3(w * (46 if run else 30)), raise_=5, twist=0, elbow=90)
    if m == "behind": return dict(hand=[.10, -.62, -.78], elbow_out=.6) if side == "L" and not run else dict(swing=r3(w * (56 if run else 18) + 3), raise_=8, twist=0, elbow=r3((64 if run else 14) + el))
    if m == "scared": return dict(hand=[r3(sg * (.34 + .03 * w)), r3(.16 + .03 * w), .74], elbow_out=.15)
    if m == "float": return dict(swing=r3(-24 + 9 * w), raise_=r3(26 + 5 * ph), twist=0, elbow=r3(26 + 8 * ph))
    if m == "hurt": return dict(hand=[-.28, -.52, .74], elbow_out=.25) if side == "R" else dict(swing=r3(w * (34 if run else 16) + 6), raise_=16, twist=0, elbow=r3(34 if run else 22))
    raise KeyError(m)
def fix(d): return {("raise" if k == "raise_" else k): v for k, v in d.items()}
def gait(S, kind):
    """walk, run, sprint or crouch: the steps of real people (assets/motion.json, see learn.py), played larger for a block body and bent into the style"""
    run = kind in ("run", "sprint"); n = 16; ph = np.arange(n) / n; base = learn.curve("walk", ph); src = S["walk"] or "walk"; q = learn.curve(S["sneak"] if kind == "crouch" else kind if run else src, ph); own = learn.curve(src, ph)
    if run and src != "walk":                                                        # how this character differs from an ordinary walker, added to an ordinary run
        for c in q:
            if c in ("lean", "nlean", "ntilt", "tilt", "Rraise", "Lraise") or c[1:] in ("elbow", "swing"): d = own[c] - base[c]; m = d.mean(); q[c] = q[c] + np.clip(m, -26, 26) * (.55 if c[1:] != "elbow" else .3) + (d - m) * .35
    if S["arms"] not in ("swing", "hang", "own") or kind == "crouch" and S["arms"] in ("swing", "hang"): pass
    limp = S["arms"] in ("hurt", "front") and src == "walk"; T = dict(walk=.98, run=.62, sprint=.52, crouch=1.05)[kind] * S["slow"]; pw = S["power"] * (1.0 if kind != "crouch" else .8)
    K = learn.keys(q, T, n, power=pw, bob=S["bob"], crouch=S["crouch"] * (.8 if run else 1) - (.34 if kind == "crouch" else 0), lean=S["lean"] * (1.1 if run else 1) + (0 if kind != "crouch" else -4), turn=S["turn"], sway=min(S["sway"], 2.2) * (1 if kind != "crouch" else .4), width=S["width"], toes=S["toes"], stride=S["stride"] * dict(walk=1.28, run=1.32, sprint=1.55, crouch=1.05)[kind], lift=S["lift"], arm=S["arm"], raise_=S["raise_"] * (.7 if run else 1), elbow=S["elbow"] * (.4 if run else 1), head=S["head"], run=run, linear=S["arms"] == "robot")
    for i, k in enumerate(K[:-1]):
        p = i / n; k["body"]["right"] = r3(k["body"]["right"] + S["shift"] * math.sin(2 * math.pi * (p - .02)))
        if S["arms"] not in ("swing", "hang", "own"):                               # arms that are not a walker's: behind the back, stretched ahead, held to a wound
            for s, f in (("R", (1 - math.cos(2 * math.pi * p)) / 2), ("L", (1 + math.cos(2 * math.pi * p)) / 2)): k["arm" + s] = fix(arms(S, f, s, run=run)); k["R6"].pop("arm" + s, None)
        if kind == "crouch": k["R6"]["body"] = {**k["body"], "up": r3(k["body"]["up"] * .5)}
        if limp and p < .5: k["body"]["up"] = r3(k["body"]["up"] - .10); k["body"]["tilt"] = r3(k["body"]["tilt"] + 3)
    o = dict(name=kind, kind="walk" if not run else "run", loop=True, priority="Movement", note=S["note"], lag={"head": 1, "armR": 1, "armL": 1} if S["arms"] != "robot" else {}, keys=K)
    if S["arms"] == "back": o["lag"] = {"head": 1, "armR": 3, "armL": 4}
    return o
def rest(S, side, k=0.0):
    """an arm at rest in this style. k: breath 0..1"""
    m = S["arms"]; br = k * S["breath"]; sg = 1 if side == "R" else -1
    return fix({"back": dict(swing=r3(6 + 3 * br), raise_=r3(13 + 3 * br), twist=0, elbow=r3(38 + 4 * br)), "front": dict(swing=r3((52 if side == "R" else 30) + 5 * br), raise_=5, twist=0, elbow=r3(34 - 6 * br)), "robot": dict(swing=0, raise_=6, twist=0, elbow=90), "behind": dict(hand=[.10, r3(-.62 + .02 * br), -.78], elbow_out=.6) if side == "L" else dict(swing=r3(3 + 2 * br), raise_=r3(9 + 2 * br), twist=0, elbow=r3(20 + 3 * br)), "float": dict(swing=r3(-8 + 6 * br), raise_=r3(26 + 7 * br), twist=0, elbow=r3(30 + 6 * br)), "scared": dict(hand=[sg * .34, r3(.14 + .015 * br), .74], elbow_out=.15), "hurt": dict(hand=[-.28, -.52, r3(.74 + .02 * br)], elbow_out=.25) if side == "R" else dict(swing=r3(8 + 3 * br), raise_=14, twist=0, elbow=24)}.get(m) or dict(swing=r3((4 if side == "R" else -3) + 2.4 * br), raise_=r3(7 + S["raise_"] * .8 + 3 * br), twist=0, elbow=r3(12 + S["elbow"] + 3 * br)))
def idle(S, looking=False):
    m_ = S["arms"]
    w = S["width"]; cr = S["crouch"]; ln = S["lean"] * .7; br = S["breath"]; T = S["slow"]; hv = .7 if S["arms"] == "back" else 1; nj = S["arms"] == "back"; legs = dict(legR=dict(foot=[r3(.52 * w if not nj else .62), 0, -.07 if not nj else -.42], yaw=12 + S["toes"]), legL=dict(foot=[r3(-.50 * w if not nj else -.58), 0, .09 if not nj else .40], yaw=7 + S["toes"])); hd = S["head"] - ln * .3
    if S["arms"] == "float": legs = dict(legR=dict(swing=-14, raise_=4, twist=0, knee=26), legL=dict(swing=-4, raise_=4, twist=0, knee=40)); legs = {k: fix(v) for k, v in legs.items()}
    up = .55 if S["arms"] == "float" else 0
    K = [dict(f=0, label="rest", pose="stand", body=dict(up=r3(cr - .05 + up), lean=r3(1 + ln), turn=-6 * hv - (14 if S["arms"] == "back" else 0)), head=dict(lean=r3(hd)), armR=rest(S, "R"), armL=rest(S, "L"), **legs), dict(f=int(48 * T), label="inhale", body=dict(up=r3(cr + up + .05 * max(br, 0) - .01), lean=r3(ln - 1.5 * br), turn=-4 * hv - (14 if S["arms"] == "back" else 0), tilt=r3(.8 * S["sway"])), head=dict(lean=r3(hd - 2 * br), turn=3), armR=rest(S, "R", 1), armL=rest(S, "L", 1))]
    if looking: K += [dict(f=int(70 * T), label="look R", body=dict(up=r3(cr + up - .03), lean=r3(ln), turn=-16), head=dict(lean=r3(hd - 2), turn=-34), ease="inout"), dict(f=int(112 * T), label="hold", head=dict(lean=r3(hd - 3), turn=-37), body=dict(up=r3(cr + up - .02), lean=r3(ln), turn=-17), ease="drift"), dict(f=int(142 * T), label="look L", body=dict(up=r3(cr + up - .05), lean=r3(ln + 1), turn=12), head=dict(lean=r3(hd), turn=36), ease="inout"), dict(f=int(178 * T), label="hold", head=dict(lean=r3(hd - 1), turn=38), body=dict(up=r3(cr + up - .04), lean=r3(ln + 1), turn=13), ease="drift"), dict(f=int(216 * T), label="seam")]
    else: K += [dict(f=int(92 * T), label="shift", body=dict(right=r3(.05 + S["shift"] * .5), up=r3(cr + up - .04), lean=r3(ln + .5), turn=-7 * hv - (14 if S["arms"] == "back" else 0), tilt=r3(-.8 * S["sway"])), head=dict(lean=r3(hd + 1), turn=-4)), dict(f=int(150 * T), label="seam")]
    [k.update(R6=dict(body={**k["body"], "up": r3(up + (k["body"].get("up", 0) - up) * .45)})) for k in K if "body" in k and m_ != "float"]      # no knees: a block body that sinks has to spread its legs, so it sinks less
    [k.setdefault("hips", dict(tilt=r3(-k["body"].get("tilt", 0) * .8), turn=r3(k["body"].get("turn", 0) * .5))) for k in K if "body" in k]
    return dict(name="idle_look" if looking else "idle", kind="idle", loop=True, priority="Idle", lag={"head": 5, "armR": 8, "armL": 11} if S["arms"] != "robot" else {}, keys=K, note=S["note"])
def air(S, n):
    """jump, fall and land. One knee drives up and the other arm with it, as in a real leap off one foot; falling, the air lifts the arms; landing, the knees and the back take it"""
    m = S["arms"]; w = S["width"]; q = S["slow"] ** .5; big = 1.15 if m == "hang" else 1; F = lambda f: int(round(f * q)); L = lambda s, k, r=5: G(s, r, k); six = lambda s, re, r=4: {"swing": s, "raise": r, "twist": 0, "knee": 0, "reach": re}
    if n == "jump":
        K = [dict(f=0, label="stand", pose="stand"), dict(f=F(5), label="crouch", ease="out", body=dict(up=-.58, fwd=-.12, lean=26), head=dict(lean=-8), armR=A(-52, 14, 16), armL=A(-46, 18, 18), R6=dict(body=dict(up=-.34, fwd=-.10, lean=26))),
             dict(f=F(10), label="takeoff", ease="snap", body=dict(up=.16, fwd=.10, lean=-7, turn=-8), head=dict(lean=-12), armR=A(92, 14, 22), armL=A(152, 14, 12), legR=L(34, 58), legL=L(-20, 8), R6=dict(legR=six(30, -.16), legL=six(-20, 0))),
             dict(f=F(17), label="tuck", ease="out", body=dict(up=.12, lean=9, turn=12, tilt=-3), head=dict(lean=-2, turn=-6), armR=A(-44, 24, 24), armL=A(118, 16, 34), legR=L(80, 98), legL=L(-24, 34), R6=dict(legR=six(62, -.34), legL=six(-34, -.10))),
             dict(f=F(31), label="hang", ease="drift", body=dict(up=.08, lean=6, turn=5), armR=A(20, 58, 22), armL=A(84, 44, 26), legR=L(52, 74), legL=L(-10, 46), R6=dict(legR=six(40, -.26), legL=six(-24, -.14)))]
    elif n == "fall":
        K = [dict(f=0, label="a", body=dict(up=.05, lean=9, turn=4), head=dict(lean=16), armR=A(134, 44, 18), armL=A(112, 58, 26), legR=L(40, 58, 7), legL=L(-14, 38, 7), R6=dict(legR=six(30, -.20, 6), legL=six(-26, -.10, 6))), dict(f=F(12), label="b", body=dict(up=.09, lean=12, tilt=3, turn=-4), armR=A(112, 60, 26), armL=A(136, 42, 16), legR=L(30, 48, 8), legL=L(-4, 48, 8), R6=dict(legR=six(22, -.14, 7), legL=six(-18, -.16, 7))), dict(f=F(24), label="seam")]
    else:
        feet = dict(legR=dict(foot=[r3(.66 * w), 0, -.16], yaw=16), legL=dict(foot=[r3(-.62 * w), 0, .24], yaw=8))
        K = [dict(f=0, label="touch", body=dict(up=-.12, lean=12), head=dict(lean=16), armR=A(84, 52, 18), armL=A(66, 60, 22), **feet), dict(f=F(5), label="absorb", ease="snap", body=dict(up=r3(-.94 * big), fwd=.05, lean=40, turn=-9), head=dict(lean=2), armR=A(-6, 40, 14), armL=A(44, 22, 30), R6=dict(body=dict(up=r3(-.60 * big), fwd=.02, lean=36, turn=-9))),
             dict(f=F(10), label="settle", ease="out", body=dict(up=r3(-1.0 * big), lean=43, turn=-9), R6=dict(body=dict(up=r3(-.64 * big), lean=39, turn=-9))), dict(f=F(20), label="rise", ease="inout", body=dict(up=-.30, lean=16, turn=-3), head=dict(lean=-4), armR=A(10, 18, 20), armL=A(16, 14, 22)), dict(f=F(31), label="stand", ease="inout", pose="stand", **feet)]
    for k in K:
        l = k.get("label"); up = l in ("tuck", "hang", "a", "b")
        if m == "back" and up: k["armR"], k["armL"] = (A(-46, 24, 8), A(-56, 18, 8)) if l != "b" else (A(-38, 32, 10), A(-48, 26, 10))
        elif m == "out" and up: k["armR"], k["armL"] = (A(60, 108, 6), A(60, 100, 6)) if l != "b" else (A(60, 96, 6), A(60, 112, 6))
        elif m == "robot" and "armR" in k and l != "crouch": k["armR"], k["armL"] = A(20, 14, 90), A(20, 14, 90)
        elif m == "front" and "armR" in k: k["armR"], k["armL"] = A(88, 6, 10), A(74, 6, 14)
        elif m == "scared" and up: k["armR"], k["armL"] = (A(150, 26, 50), A(138, 30, 54)) if l != "b" else (A(136, 34, 60), A(152, 26, 48))
    return dict(name=n, kind={"jump": "jump", "land": "land"}.get(n, "other"), loop=n == "fall", priority="Movement" if n == "fall" else "Action", note=S["note"], lag={"head": 1, "armL": 1} if m != "robot" else {}, keys=K)
A = lambda s, r, e: {"swing": s, "raise": r, "twist": 0, "elbow": e}
G = lambda s, r, k: {"swing": s, "raise": r, "twist": 0, "knee": k}
def climb(S):
    return dict(name="climb", kind="other", loop=True, priority="Movement", travel=True, lag={"head": 2}, keys=[
        dict(f=0, label="R high", body=dict(up=.02, lean=8, turn=9, tilt=-5), head=dict(lean=-14), armR=A(158, 12, 14), armL=A(96, 14, 62), legR=G(30, 10, 38), legL=G(74, 14, 92)), dict(f=9, label="pull", body=dict(up=.14, lean=6, turn=0, tilt=0), armR=A(128, 13, 40), armL=A(132, 13, 46), legR=G(52, 12, 66), legL=G(48, 12, 60)),
        dict(f=18, label="L high", body=dict(up=.02, lean=8, turn=-9, tilt=5), head=dict(lean=-14), armL=A(158, 12, 14), armR=A(96, 14, 62), legL=G(30, 10, 38), legR=G(74, 14, 92)), dict(f=27, label="pull", body=dict(up=.14, lean=6, turn=0, tilt=0), armL=A(128, 13, 40), armR=A(132, 13, 46), legL=G(52, 12, 66), legR=G(48, 12, 60)), dict(f=36, label="seam")])
def swim(S, still=False):
    if still: return dict(name="swim_idle", kind="other", loop=True, priority="Movement", travel=True, lag={"head": 3, "armL": 2}, keys=[dict(f=0, label="open", body=dict(up=.1, lean=8, tilt=2), head=dict(lean=-6), armR=A(38, 62, 24), armL=A(38, 62, 24), legR=G(24, 8, 40), legL=G(-10, 8, 26)), dict(f=26, label="close", body=dict(up=.24, lean=5, tilt=-2), armR=A(56, 26, 40), armL=A(56, 26, 40), legR=G(-10, 8, 26), legL=G(24, 8, 40)), dict(f=52, label="seam")])
    return dict(name="swim", kind="other", loop=True, priority="Movement", travel=True, lag={"head": 1}, keys=[
        dict(f=0, label="R reach", body=dict(up=.1, lean=66, turn=18, tilt=0), head=dict(lean=-42), armR=A(172, 8, 6), armL=A(-28, 14, 12), legR=G(-46, 4, 8), legL=G(-74, 4, 20)), dict(f=7, label="catch", armR=A(118, 14, 34), armL=A(30, 58, 74), legR=G(-74, 4, 20), legL=G(-46, 4, 8)), dict(f=14, label="push", body=dict(up=.1, lean=66, turn=0), armR=A(48, 14, 30), armL=A(118, 44, 60), legR=G(-46, 4, 8), legL=G(-74, 4, 20)),
        dict(f=21, label="L reach", body=dict(up=.1, lean=66, turn=-18), armL=A(172, 8, 6), armR=A(-28, 14, 12), legR=G(-74, 4, 20), legL=G(-46, 4, 8)), dict(f=28, label="catch", armL=A(118, 14, 34), armR=A(30, 58, 74), legR=G(-46, 4, 8), legL=G(-74, 4, 20)), dict(f=35, label="push", body=dict(up=.1, lean=66, turn=0), armL=A(48, 14, 30), armR=A(118, 44, 60), legR=G(-74, 4, 20), legL=G(-46, 4, 8)), dict(f=42, label="seam")])
def ghost_gait(S, kind):
    k = dict(walk=14, run=30, sprint=42, crouch=8)[kind]; leg = lambda a, b: dict(legR=G(-a, 4, 24), legL=G(-b, 5, 38)); return dict(name=kind, kind="other", loop=True, priority="Movement", travel=True, lag={"head": 3, "armR": 5, "armL": 7}, keys=[dict(f=0, label="a", body=dict(up=.55, lean=k, tilt=2), head=dict(lean=-k * .4), armR=fix(arms(S, .2, "R")), armL=fix(arms(S, .7, "L")), **leg(k + 6, k - 4)), dict(f=26, label="b", body=dict(up=.75, lean=k + 3, tilt=-2), armR=fix(arms(S, .8, "R")), armL=fix(arms(S, .2, "L")), **leg(k - 2, k + 8)), dict(f=52, label="seam")])
def sit(S, n):
    """on a seat: sit (he drops onto it), sit_idle, drive (hands on a wheel); floor: on the ground, leaning back on one hand. Roblox holds the body, so the hips stay where they are: only pose, no foot targets"""
    m = S["arms"]; br = S["breath"]; w = S["width"]; ln = {"hang": 12, "front": 16, "hurt": 18, "robot": 0, "behind": -4, "back": 14, "out": -4, "scared": 12}.get(m, -7 if S["walk"] == "cool" else 15 if S["walk"] in ("sad", "old") else 2); out = {"hang": 17, "behind": 3, "back": 14, "out": 5, "scared": 2, "robot": 4}.get(m, 14 if S["walk"] == "cool" else 7); hd = S["head"] * .8 - ln * .4; q = S["slow"] ** .5
    kn = dict(R=84, L=92) if m != "robot" else dict(R=90, L=90); legs = lambda a=0, b=0, k=0: {"legR": dict(G(88 + k, out, kn["R"] + a), R6={}), "legL": dict(G(88 + k, out, kn["L"] + b), R6={})}
    def leg(a=0, b=0): return dict(legR=G(88, out, kn["R"] + a), legL=G(88, out, kn["L"] + b))
    six = dict(legR={"swing": 90, "raise": r3(out * .8), "twist": 0, "knee": 0, "reach": 0}, legL={"swing": 90, "raise": r3(out * .8), "twist": 0, "knee": 0, "reach": 0}); lap = lambda s, k=0: dict(hand=[r3((1 if s == "R" else -1) * (.80 + out * .008)), r3(-.62 + .02 * k * br - ln * .006), r3(1.02 - ln * .004)], elbow_out=.10); B = lambda up=0, lean=0, turn=0, tilt=0: dict(up=up, lean=r3(ln + lean), turn=turn, tilt=tilt)
    def hands(k=0):
        if m == "scared": return dict(armR=dict(hand=[.24, r3(-.20 + .01 * k), .84], elbow_out=.2), armL=dict(hand=[-.24, r3(-.20 + .01 * k), .84], elbow_out=.2))
        if m == "hurt": return dict(armR=dict(hand=[-.20, -.46, .74], elbow_out=.25), armL=lap("L", k))
        if m == "front": return dict(armR=A(38 + 3 * k, 5, 20), armL=A(24 + 3 * k, 5, 26))
        if m == "robot": return dict(armR=A(0, 6, 90), armL=A(0, 6, 90))
        if m == "out": return dict(armR=A(-8 + 2 * k, 26, 6), armL=A(-8 + 2 * k, 26, 6))
        if S["walk"] == "cool": return dict(armR=A(-26 + k, 40 + 2 * k, 22), armL=lap("L", k))
        return dict(armR=lap("R", k), armL=lap("L", k))
    if n == "sit":
        K = [dict(f=0, label="above", body=B(.30, 26 - ln), head=dict(lean=-10), armR=A(-30, 22, 20), armL=A(-22, 26, 24), legR=G(52, out, 62), legL=G(46, out, 70), R6={**{s: {"swing": v, "raise": 5, "twist": 0, "knee": 0, "reach": 0} for s, v in (("legR", 62), ("legL", 56))}}), dict(f=int(7 * q), label="seat", ease="in", body=B(-.03, 16), head=dict(lean=r3(hd + 8)), **leg(6, 8), R6=six, armR=A(20, 20, 40), armL=A(16, 24, 44)), dict(f=int(14 * q), label="back", ease="out", body=B(.02, -8), head=dict(lean=r3(hd - 6)), **leg(-8, -6), R6=six, **hands()), dict(f=int(26 * q), label="settle", ease="inout", body=B(), head=dict(lean=r3(hd)), **leg(), R6=six, **hands())]
        return dict(name=n, kind="other", priority="Action", travel=True, note=S["note"], lag={"head": 2, "armL": 1} if m != "robot" else {}, keys=K)
    if n == "drive":
        W = lambda s, k: dict(hand=[r3((1 if s == "R" else -1) * .56), r3(-.02 + .05 * k), 1.12], elbow_out=.10); K = [dict(f=0, label="a", body=B(0, -3 - ln * .5), head=dict(lean=r3(hd)), **leg(-22, -14), R6=six, armR=W("R", 1), armL=W("L", -1)), dict(f=40, label="b", body=B(.015, -4 - ln * .5, 0, 1), head=dict(lean=r3(hd - 1), turn=3), **leg(-28, -14), R6=six, armR=W("R", -1), armL=W("L", 1)), dict(f=80, label="seam")]
        return dict(name=n, kind="other", loop=True, priority="Movement", travel=True, note=S["note"], lag={"head": 3}, keys=K)
    if n == "floor":
        f6 = dict(legR={"swing": 86, "raise": 7, "twist": 0, "knee": 0, "reach": 0}, legL={"swing": 90, "raise": 10, "twist": 0, "knee": 0, "reach": 0}); arm = lambda k: dict(armR=A(-34 + k, 24, 6), armL=dict(hand=[-.42, r3(-.10 + .02 * k), 1.16], elbow_out=.5)); up = -1.5
        K = [dict(f=0, label="rest", body=dict(up=up, lean=-15, turn=-6), hips=dict(lean=-6), head=dict(lean=12), legR=G(91, 8, 5), legL=G(132, 9, 104), R6={**f6, "armL": A(46, 12, 30)}, **arm(0)), dict(f=int(56 * q), label="inhale", body=dict(up=up, lean=-17, turn=-4), hips=dict(lean=-6), head=dict(lean=10, turn=12), legR=G(91, 8, 5), legL=G(133, 9, 104), R6={**f6, "armL": A(48, 13, 28)}, **arm(1)), dict(f=int(120 * q), label="look", body=dict(up=up, lean=-14, turn=-8), hips=dict(lean=-6), head=dict(lean=12, turn=-14), legR=G(92, 8, 4), legL=G(131, 8, 104), R6={**f6, "armL": A(45, 12, 31)}, **arm(0)), dict(f=int(180 * q), label="seam")]
        return dict(name=n, kind="other", loop=True, priority="Movement", travel=True, note=S["note"], lag={"head": 4}, keys=K)
    kick = 26 if m == "out" else 0; T = lambda f: int(f * q); K = [dict(f=0, label="rest", body=B(), head=dict(lean=r3(hd), turn=0), **leg(kick, -kick), R6=six, **hands()), dict(f=T(50), label="inhale", body=B(.02, -1.5 * br, 2), head=dict(lean=r3(hd - 1.5 * br), turn=4), **leg(-kick, kick), R6=six, **hands(1)), dict(f=T(100), label="exhale", body=B(0, .6, 0), head=dict(lean=r3(hd + 1)), **leg(kick, -kick), R6=six, **hands()),
         dict(f=T(130), label="look R", ease="inout", body=B(.01, -1, -9), head=dict(lean=r3(hd - 2), turn=-30), **leg(-kick, kick), R6=six, **hands(1)), dict(f=T(180), label="hold", ease="drift", body=B(0, 0, -10), head=dict(lean=r3(hd - 3), turn=-33), **leg(kick, -kick), R6=six, **hands()), dict(f=T(214), label="look L", ease="inout", body=B(.02, -1, 7), head=dict(lean=r3(hd), turn=24), **leg(-kick, kick), R6=six, **hands(1)), dict(f=T(262), label="seam")]
    return dict(name=n, kind="idle", loop=True, priority="Idle", travel=True, note=S["note"], lag={"head": 5} if m != "robot" else {}, keys=K)
def hold(S):
    """only the arm that carries a Tool is used: the forearm level, as Roblox grips expect it"""
    K = [dict(f=0, label="a", pose="stand", armR=A(34, 6, 56), R6=dict(armR=A(34, 4, 56))), dict(f=50, label="b", armR=A(37, 7, 54), R6=dict(armR=A(37, 5, 54))), dict(f=100, label="seam")]; return dict(name="hold", kind="other", loop=True, priority="Idle", keys=K)
def specs(style, **own):
    S = {**BASE, **STYLES[style], **own}; g = ghost_gait if S["arms"] == "float" else gait; o = {n: g(S, n) for n in ("walk", "run", "sprint", "crouch")}; o.update(idle=idle(S), idle_look=idle(S, True), jump=air(S, "jump"), fall=air(S, "fall"), land=air(S, "land"), climb=climb(S), swim=swim(S), swim_idle=swim(S, True), dash=load("dash")); o["dash"]["name"] = "dash"; o.update({n: sit(S, n) for n in ("sit", "sit_idle", "drive", "floor")}, hold=hold(S)); return o
ORDER = ("idle", "idle_look", "walk", "run", "sprint", "crouch", "jump", "fall", "land", "climb", "swim", "swim_idle", "dash", "sit", "sit_idle", "drive", "floor", "hold")

def natural(spec, clip):
    """how fast this gait covers ground, studs a second: the planted foot goes back as fast as the ground does. 0 when it does not walk"""
    if not spec.get("loop") or spec["name"] not in ("walk", "run", "sprint", "crouch"): return 0
    v = []
    for s in "RL":
        P = [(k["f"], *k["leg" + s]["foot"]) for k in spec["keys"] if "foot" in k.get("leg" + s, {})]
        v += [(a[3] - b[3]) / (b[0] - a[0]) * 60 for a, b in zip(P, P[1:]) if max(a[2], b[2]) < .09 and b[0] > a[0] and a[3] > b[3]]
    return round(float(np.median(v)) * (1.0 if spec["name"] in ("walk", "crouch") else 1.45), 2) if v else 0
def packed(clip, times, frames, fps=20):
    """one clip as small numbers: joints, frames x (quaternion i16*4, position i16*3 where a joint slides)"""
    T = [clip.rig.transforms(cf) for cf in frames]; n = max(4, int(round(clip.length * fps))); at = np.linspace(0, len(frames) - 1, n + 1)[: n if clip.loop else n + 1]; J, P, body = [], [], bytearray()
    for p in clip.rig.order:
        M = [T[int(round(i))][p] for i in at]; pos = np.array([m[:3, 3] for m in M]); q = np.array([core.q_from_m(m[:3, :3]) for m in M])
        for i in range(1, len(q)): q[i] = -q[i] if q[i] @ q[i - 1] < 0 else q[i]
        slide = bool(np.abs(pos).max() > .004) and (clip.rig.kind == "R6" or p == "LowerTorso"); J.append(p); P.append(int(slide)); A_ = np.round(np.c_[q[:, [1, 2, 3, 0]] * 32000, pos * 2000] if slide else q[:, [1, 2, 3, 0]] * 32000).clip(-32767, 32767).astype("<i2"); body += A_.tobytes()
    return dict(n=len(at), len=round(clip.length, 4), loop=clip.loop, joints=J, pos=P, data=base64.b64encode(bytes(body)).decode())
def write(style, out, only=None, name=None, **own):
    S = specs(style, **own); name = name or style; os.makedirs(out, exist_ok=True); D = {"R6": {}, "R15": {}}; bad = 0; baked = {}; xml = {"R6": [], "R15": []}
    for n in ORDER:
        if only and n not in only: continue
        sp = S[n]; sp["name"] = n
        for kind in ("R6", "R15"):
            clip = core.Clip(sp, core.Rig.load(kind)); times, frames = clip.bake(); res, _ = chk.check(clip, times, frames); F = [r for r in res if r[0] == "FAIL"]; bad += len(F); [print(f"  FAIL {n} {kind}: {r[1]}: {r[2]}") for r in F]; q = packed(clip, times, frames); q["speed"] = natural(sp, clip); D[kind][n] = q; baked[(n, kind)] = (clip, times, frames); data = export.compress(clip, times, frames); xml[kind].append((clip, data, len(times) - 1))
    os.makedirs(os.path.join(out, f"{name}_clips"), exist_ok=True); [export.rbxmx(c, d, s, os.path.join(out, f"{name}_clips", f"{name}_{c.name}_{k}.rbxmx")) for k, L in xml.items() for c, d, s in L]; json.dump(S, open(os.path.join(out, f"{name}.pack.json"), "w"), indent=1)
    lua = lambda v: "{" + ", ".join(f"{k} = {lua(x)}" for k, x in v.items()) + "}" if isinstance(v, dict) else "{" + ", ".join(map(lua, v)) + "}" if isinstance(v, (list, tuple)) else ("true" if v else "false") if isinstance(v, bool) else json.dumps(v)
    p = os.path.join(out, f"Pack_{name}.luau"); open(p, "w", encoding="utf-8", newline="\n").write(f"-- how '{name}' moves, made by roblox-pro-animator (pack.py). Used by Locomotion.luau, nothing has to be uploaded\nreturn {{\n\tname = \"{name}\",\n" + "".join(f"\t{k} = {{\n" + "".join(f"\t\t{n} = {lua(q)},\n" for n, q in d.items()) + "\t},\n" for k, d in D.items()) + "}\n"); return p, baked, bad
def cell(b, at, size, view="34"): clip, times, frames = b; i = int(round(at * (len(frames) - 1))); return render.draw(render.Camera(view, size, size, (0, 2.6, 0), 7.4), [(render.boxes(clip.rig, frames[i], None), 1)])
SHOW = (("idle", .3, "34"), ("idle", .3, "back34"), ("walk", .02, "side"), ("walk", .27, "side"), ("run", .02, "side"), ("run", .40, "side"), ("sprint", .02, "side"), ("crouch", .1, "side"), ("jump", .33, "34"), ("fall", .1, "34"), ("land", .2, "side"), ("climb", .0, "back34"), ("swim", .05, "side"))
def picture(baked, path, size=170):
    from PIL import Image, ImageDraw
    S = [s for s in SHOW if (s[0], "R6") in baked]; o = Image.new("RGB", (len(S) * size, 2 * size + 20), render.BG); d = ImageDraw.Draw(o)
    for i, (n, t, v) in enumerate(S): [o.paste(cell(baked[(n, k)], t, size, v), (i * size, 20 + j * size)) for j, k in enumerate(("R15", "R6"))]; d.text((i * size + 6, 3), n, fill="white", font=render.font(13))
    o.save(path); return path
def board(path, size=150, kinds=("R15", "R6")):
    from PIL import Image, ImageDraw
    from concurrent.futures import ProcessPoolExecutor
    N = list(STYLES)
    with ProcessPoolExecutor(core.hands(5)) as ex: R_ = list(ex.map(_row, [(n, size, kinds) for n in N]))
    W = R_[0].width + 150; o = Image.new("RGB", (W, len(N) * (R_[0].height + 6)), (18, 20, 27)); d = ImageDraw.Draw(o)
    for i, (n, r) in enumerate(zip(N, R_)): y = i * (r.height + 6); o.paste(r, (150, y)); d.rounded_rectangle((12, y + 14, 50, y + 52), 9, fill=(255, 205, 64)); d.text((31, y + 33), str(i + 1), fill=(20, 20, 26), font=render.font(22), anchor="mm"); d.text((12, y + 62), n.upper(), fill="white", font=render.font(17)); [d.text((12, y + 86 + 15 * j), t, fill=(168, 176, 192), font=render.font(11)) for j, t in enumerate(_lines(STYLES[n]["note"], 22))]
    o.save(path); return path
def _lines(t, n):
    L = [""]
    for w in t.split(): L = L[:-1] + [(L[-1] + " " + w).strip()] if len(L[-1]) + len(w) < n else L + [w]
    return L[:5]
def _row(a):
    from PIL import Image
    n, size, kinds = a; S = specs(n); B = {}; V = [("idle", .3, "34"), ("walk", .02, "side"), ("walk", .27, "side"), ("run", .02, "side"), ("run", .40, "side"), ("jump", .5, "34")]
    for m in {v[0] for v in V}:
        for k in kinds: c = core.Clip(S[m], core.Rig.load(k)); t, f = c.bake(); B[(m, k)] = (c, t, f)
    o = Image.new("RGB", (len(V) * len(kinds) * size, size)); [o.paste(cell(B[(m, k)], t, size, v), ((j * len(V) + i) * size, 0)) for j, k in enumerate(kinds) for i, (m, t, v) in enumerate(V)]; return o
def main(a):
    if not a or a[0] in ("-h", "--help", "help"): print(__doc__); print("\nstyles: " + "\n        ".join(f"{k:8} {v['note']}" for k, v in STYLES.items())); return 0
    out = a[a.index("-o") + 1] if "-o" in a else None
    if a[0] == "board": print(board(out or "styles.png")); return 0
    own = {}; only = a[a.index("--only") + 1].split(",") if "--only" in a else None
    if "--with" in a:
        for q in a[a.index("--with") + 1].split(): k, v = q.split("="); k = "raise_" if k == "raise" else k; own[k] = v if k in ("arms",) else float(v)
    n = a[0]; nm = n + "_own" if own else n; out = out or "out"; p, B, bad = write(n, out, only, nm, **own); picture(B, os.path.join(out, nm + "_pack.png")); print(p, f"{os.path.getsize(p) / 1024:.0f} KB,", f"{bad} fails"); 
    if all((a, b) in B for a in ("walk", "run") for b in ("R15", "R6")): render.gif([B[("walk", "R15")], B[("run", "R15")], B[("walk", "R6")], B[("run", "R6")]], os.path.join(out, nm + "_run.gif"), "side", 260)
    print(os.path.join(out, nm + "_pack.png")); return 1 if bad else 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
