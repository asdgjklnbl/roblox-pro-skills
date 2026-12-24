"""What an animator does after the first version: judge it, push it, mirror it, link it into a combo, and polish it round after round."""
import copy, json, math, random, time
import numpy as np
import check as chk
from core import Clip, Rig, SpecError, FPS, TRACKS, EASES, mirror_pose, rot_angle, effector, load_poses

SWAP = {"armR": "armL", "armL": "armR", "legR": "legL", "legL": "legR"}


def expand(spec):
    """every key says everything about the tracks it touches: no 'pose' names, no hidden carry-over"""
    rigs = {r: Clip(copy.deepcopy(spec), Rig.load(r)) for r in ("R6", "R15")}; c = rigs["R15"]; s6 = rigs["R6"]; out = {k: v for k, v in spec.items() if k not in ("keys", "poses", "speed", "length")}; T = sorted({round(k["t"]*FPS*c.speed, 3) for k in c.keys}); keys = []
    for f in T:
        src = next(k for k in c.keys if abs(k["t"]*FPS*c.speed-f) < .01); k = dict(f=int(f) if abs(f-round(f)) < .01 else f)
        if src["label"]: k["label"] = src["label"]
        if src["sync"] and src["label"].lower() not in ("contact", "hit", "impact"): k["sync"] = True
        for tr in TRACKS:
            at = lambda clip: next(((v, e) for t, v, e in clip.tracks[tr] if abs(t*FPS*clip.speed-f) < .01), None); a, b = at(c), at(s6)
            if a is None: continue
            v = {x: y for x, y in a[0].items() if x != "ease"}; k[tr] = dict(v, **({"ease": a[1]} if a[1] != "auto" else {})); w = {x: y for x, y in b[0].items() if x != "ease"} if b else v
            if w != v:
                if all((m in v) == (m in w) for m in ("hand", "foot", "aim", "hold")): w = {**{x: .35 if x == "elbow_out" else 0 for x, y in v.items() if x not in w and isinstance(y, (int, float)) and not isinstance(y, bool)}, **w}
                k.setdefault("R6", {})[tr] = dict(w, **({"ease": b[1]} if b[1] != "auto" else {}))
        keys.append(k)
    out["keys"] = keys; out["speed"] = c.speed
    if spec.get("length"): out["length"] = spec["length"]
    return out


def mirror(spec):
    s = expand(spec); s["keys"] = [dict({x: k[x] for x in k if x not in TRACKS+("R6", "R15")}, **mirror_pose({x: k[x] for x in k if x in TRACKS+("R6", "R15")})) for k in s["keys"]]
    if "lag" in s: s["lag"] = {SWAP.get(k, k): v for k, v in s["lag"].items()}
    if s.get("strike"): s["strike"] = {"handR": "handL", "handL": "handR", "footR": "footL", "footL": "footR"}.get(s["strike"], s["strike"])
    if s.get("prop"):
        s["prop"] = dict(s["prop"], hand="L" if s["prop"].get("hand", "R") == "R" else "R")
        for k in s["keys"]:
            for x in ("yaw", "roll"):
                if x in k.get("prop", {}): k["prop"][x] = -k["prop"][x]
            if "aim" in k.get("prop", {}): k["prop"]["aim"] = [-k["prop"]["aim"][0], *k["prop"]["aim"][1:]]
    s["exclude"] = [p.replace("Right", "\0").replace("Left", "Right").replace("\0", "Left") for p in s.get("exclude", [])]
    if not s["exclude"]: s.pop("exclude")
    s["name"] = swap_name(s["name"]); return s


def swap_name(n):
    for a, b in (("right", "left"), ("Right", "Left"), ("_R", "_L")):
        if a in n: return n.replace(a, b)
        if b in n: return n.replace(b, a)
    return n+"_mirror"


def power(spec, p, only=None):
    """widens or calms every pose away from the first one. Feet that stand and points that are aimed at stay where they are"""
    s = expand(spec); K = s["keys"]; base = {}
    for blk in ("", "R6"):
        for i, k in enumerate(K):
            d = k if not blk else k.get("R6", {})
            for tr in list(d):
                if tr not in TRACKS or only and tr not in only: continue
                v = d[tr]; b = base.setdefault((blk, tr), v)
                if b is v: continue
                same = all((m in v) == (m in b) for m in ("hand", "foot", "aim", "hold"))
                for x in v:
                    if x in ("lean", "turn", "tilt", "swing", "raise") and same: g = p if x in ("lean", "turn", "tilt") else 1+(p-1)*.45; v[x] = round(b.get(x, 0)+(v[x]-b.get(x, 0))*g, 1)
                    elif x in ("right", "up", "fwd") and tr == "body": v[x] = round(b.get(x, 0)+(v[x]-b.get(x, 0))*(1+(p-1)*.7), 3)
                    elif x == "hand" and "hand" in b: v[x] = [round(q+(w-q)*(1+(p-1)*.45), 3) for q, w in zip(b[x], v[x])]
    for k in K:                                          # bodies have limits however strong the hit is
        for d in (k, k.get("R6", {})):
            if "body" in d: d["body"].update({x: max(-m, min(m, d["body"][x])) for x, m in (("lean", 75), ("tilt", 45), ("turn", 420)) if x in d["body"]})
    return s


def retime(spec, x): s = copy.deepcopy(spec); s["speed"] = round(float(s.get("speed", 1))*x, 4); return s


def chain(specs, link=5, name=None):
    """hits in a row: after each hit only the follow-through stays, then the next wind-up starts from there; the last one recovers fully"""
    out = None; at = 0.0; ev = []
    for n, sp in enumerate(specs):
        s = expand(sp); sc = 1/float(s.get("speed", 1)); K = s["keys"]; sync = [i for i, k in enumerate(K) if k.get("sync") or str(k.get("label", "")).lower() in ("contact", "hit", "impact")]
        if n < len(specs)-1:
            if not sync: raise SpecError(f"{s['name']}: no key labelled 'contact', so I cannot tell where the next move may start")
            K = K[:min(len(K)-1, sync[-1]+2)]           # hit and one follow-through key
        first = 0 if n == 0 else 1
        f0 = 0.0 if n == 0 else K[1]["f"]*sc if len(K) > 1 else 0
        for k in K[first:]:
            q = copy.deepcopy(k); q["f"] = round(at+(k["f"]*sc if n == 0 else link+k["f"]*sc-min(f0, link)), 2); (out["keys"] if out else []).append(q)
            if out is None: out = {x: y for x, y in s.items() if x not in ("keys", "speed", "length", "events", "loop")}; out["keys"] = [q]
        for e in s.get("events", []):
            t = (e["t"]*FPS if "t" in e else e["f"])*sc
            if t <= K[-1]["f"]*sc+.01: ev.append(dict({x: y for x, y in e.items() if x not in ("t", "f")}, f=round(at+(t if n == 0 else link+t-min(f0, link)), 2)))
        at = out["keys"][-1]["f"]
    if ev: out["events"] = ev
    if any(s.get("prop") for s in specs): out["prop"] = next(s["prop"] for s in specs if s.get("prop"))
    out["lag"] = {"head": 2}      # another arm hits each time, so no arm may come late
    out["name"] = name or "combo"; out["kind"] = "finisher" if len(specs) > 2 else "heavy"; out["note"] = " > ".join(s["name"] for s in specs); out.pop("strike", None); return out


def pieces(combo, specs, back=16):
    """the same combo as one clip per hit, for games where every click plays the next one: each starts in the pose the hit before ended in, and walks back to guard if no click follows"""
    c = Clip(copy.deepcopy(combo), Rig.load("R15")); memo = {}; c._last = {}
    for i in range(int(round(c.length*FPS))+1):              # which way the elbows point at every moment, so that a piece can go on from there
        c.sample(i/FPS); memo[i] = {("hold"+k[1] if isinstance(k, tuple) else k): [round(float(x), 2) for x in v] for k, v in c._last.items()}
    K = combo["keys"]; hits = [i for i, k in enumerate(K) if k.get("sync") or str(k.get("label", "")).lower() in ("contact", "hit", "impact")]; out = []; a = 0
    for n, h in enumerate(hits):
        last = n == len(hits)-1; b = len(K)-1 if last else min(h+1, len(K)-1); q = [copy.deepcopy(k) for k in K[a:b+1]]; f0 = q[0]["f"]
        for k in q: k["f"] = round(k["f"]-f0, 2)
        if n:                                            # the first key says everything, also what the combo had set earlier and left alone since
            q[0].pop("sync", None); q[0]["label"] = "from hit %d" % n; now, six = {}, {}
            for k in K[:a+1]:
                for tr in TRACKS:
                    if tr in k: now[tr] = k[tr]; six[tr] = k.get("R6", {}).get(tr, k[tr])
            q[0].update(copy.deepcopy(now)); diff = {tr: v for tr, v in six.items() if v != now[tr]}; q[0].pop("R6", None)
            if diff: q[0]["R6"] = copy.deepcopy(diff)
            begin = min(memo, key=lambda i: abs(i*float(combo.get("speed", 1))-f0))
        if not last: g = copy.deepcopy(K[-1]); g.update(f=q[-1]["f"]+back, label="guard", ease="inout"); q.append(g)
        s = {x: copy.deepcopy(y) for x, y in combo.items() if x not in ("keys", "events", "note")}; s.update(name=f"{combo['name']}_{n+1}", kind=specs[n].get("kind", "m1"), note=f"hit {n+1} of {len(hits)}", keys=q)
        if n: s["after"] = {"elbows": memo[begin]}
        ev = [dict(e, f=round(e["f"]-f0, 2)) for e in combo.get("events", []) if f0-.01 <= e["f"] <= f0+(K[b]["f"]-f0)+.01 and not (n and abs(e["f"]-f0) < .01)]
        if not last: ev.append({"f": round(K[b]["f"]-f0, 2), "name": "Next"})      # from here the next click may take over
        if ev: s["events"] = ev
        out.append(s); a = b
    return out


# ---------------------------------------------------------------- judging
def judge(spec, rigs=("R6", "R15")):
    """0-100 for each body, the marks behind it, and the checker's words. Higher is closer to what the measured professional clips do"""
    out = {}
    for r in rigs:
        c = Clip(copy.deepcopy(spec), Rig.load(r)); T, F = c.bake(); res, st = chk.check(c, T, F); n = len(F); dt = T[1]-T[0]; r6 = r == "R6"; chest = "Torso" if r6 else "UpperTorso"; m = {}
        kind = spec.get("kind", "other"); bad = sum(x[0] == "FAIL" for x in res); warn = sum(x[0] == "WARN" for x in res); m["rules"] = max(0, 1-.35*bad-.09*warn)
        # smoothness: change of acceleration away from the hits, in units a viewer sees as shaking
        P = np.array([[effector(c.rig, cf, w) for w in ("handR", "handL", "head")]+[cf[chest][:3, 3]] for cf in F]); hot = np.zeros(n, bool)
        for t in c.syncs: i = int(round(t/dt)); hot[max(0, i-6):i+6] = True
        if n > 8:                                        # pushed one way and the other in neighbouring frames: that is what reads as shaking, however fast the move is
            a = np.diff(P, 2, axis=0); L = np.linalg.norm(a, axis=-1); flip = (a[1:]*a[:-1]).sum(-1) < 0; f = np.where(flip[1:] & flip[:-1], np.minimum(np.minimum(L[2:], L[1:-1]), L[:-2]), 0); f[hot[2:-2]] *= .4; worst = float(np.sort(f, axis=None)[-3:].mean()); m["smooth"] = float(np.clip(1.3-worst/.15, 0, 1)); st["shake"] = round(worst, 3)
            if worst > .10: i, w = np.unravel_index(int(f.argmax()), f.shape); res.append(("WARN", "shaking", f"the {('right hand', 'left hand', 'head', 'chest')[w]} goes back and forth around f{i+2}. Two keys fight there, or a lag or a foot target pulls against the pose"))
        # overlap: parts reach their fastest moment one after another
        parts = [chest]+(["Right Arm", "Left Arm"] if r6 else ["RightUpperArm", "LeftUpperArm"])+["Head"]; W = [np.array([rot_angle(F[i-1][p][:3, :3], F[i][p][:3, :3]) for i in range(1, n)]) for p in parts]; pk = [int(w.argmax()) for w in W if w.max() > 1]
        grip = any(v[1]["mode"] == "hold" for sd in "RL" for v in c.num["arm"+sd])      # two hands on one weapon move as one
        if len(pk) > 2 and kind != "block" and not grip: m["overlap"] = float(np.clip((max(pk)-min(pk))/3, 0, 1))
        if kind in chk.ATTACK and c.syncs:
            s = st.get("strike", {}); peak = s.get("peak", 0); top = 75*(float(spec["prop"].get("length", 3.5))) if s.get("who") == "prop" else 170; m["power"] = float(np.clip((peak-18)/32, 0, 1)*np.clip((top*1.3-peak)/(top*.3), 0, 1)); fr = s.get("frames", 5); m["torso"] = float(np.clip(st.get("torso_turn", 0)/70, 0, 1))
            out_ = []                                      # the limb that hits is stretched out when it lands, not a few frames later
            for t in c.syncs:
                i = int(round(t/dt)); a_ = max(0, i-round(.12/dt)); w = s.get("who") if len(c.syncs) == 1 else max(("handR", "handL", "footR", "footL"), key=lambda k: chk.speeds(c, T, F, k)[1][a_:i+1].max()); w = w if w in ("handR", "handL", "footR", "footL") else None
                if w is None: continue
                nm = ("Right" if w[-1] == "R" else "Left")+((" Arm" if r6 else "UpperArm") if w[0] == "h" else (" Leg" if r6 else "UpperLeg")); J = c.rig.joints[nm]; far_ = [np.linalg.norm(effector(c.rig, cf, w)-(cf[J["parent"]] @ J["c0"])[:3, 3]) for cf in F[max(0, i-4):min(n, i+round(.15/dt))]]; out_.append(far_[min(i, 4)]/max(far_))
            if out_: m["reach"] = float(np.clip((min(out_)-.86)/.10, 0, 1))
            ic = int(round(c.syncs[-1]/dt)); a = np.array([rot_angle(F[ic][chest][:3, :3], F[i][chest][:3, :3]) for i in range(ic, min(n, ic+int(.2/dt)))]); m["carry"] = float(np.clip(a.max()/9, 0, 1)) if len(a) else 0
            if kind != "finisher": m["snap"] = float(np.clip(1-max(0, fr-7)/6, 0, 1))
            m["contrast"] = float(np.clip(c.length/max(dt, c.syncs[0]) / 1.9, 0, 1))
        # silhouette: hands readable outside the body at the hit (or on average)
        look = [int(round(t/dt)) for t in c.syncs] or list(range(0, n, max(1, n//8))); d = [max(np.linalg.norm((effector(c.rig, F[i], w)-F[i][chest][:3, 3])[[0, 2]]) for w in ("handR", "handL", "footR", "footL")) for i in look]; m["silhouette"] = float(np.clip(np.mean(d)/1.6, 0, 1))
        wt = dict(rules=4, smooth=2, overlap=1, power=2, snap=1.5, torso=1.5, carry=1.5, contrast=1, silhouette=1, reach=3); score = 100*sum(m[k]*wt[k] for k in m)/sum(wt[k] for k in m); out[r] = dict(score=round(score, 1), marks={k: round(v, 2) for k, v in m.items()}, words=[f"{x[0]} {x[1]}: {x[2]}" for x in res], stats=st)
    return out


def total(j): v = [x["score"] for x in j.values()]; return .7*min(v)+.3*sum(v)/len(v)


def _move(s, rnd):
    """one small change an animator would try"""
    s = copy.deepcopy(s); K = s["keys"]; act = rnd.choice(["time", "time", "lag", "ease", "push", "push", "carry", "arm", "hold"]); hit = [i for i, k in enumerate(K) if k.get("sync") or str(k.get("label", "")).lower() in ("contact", "hit", "impact")]
    if act == "time" and len(K) > 2:                    # one key and everything after it moves by 1-2 frames
        i = rnd.randrange(1, len(K)); d = rnd.choice([-2, -1, 1, 2])
        if K[i]["f"]+d-K[i-1]["f"] < 2: return None
        old = K[i]["f"]
        for k in K[i:]: k["f"] = round(k["f"]+d, 2)
        for e in s.get("events", []):
            if "f" in e and e["f"] >= old-.01: e["f"] = round(e["f"]+d, 2)
        return s, f"{'later' if d > 0 else 'earlier'} by {abs(d)}f from '{K[i].get('label', i)}'"
    if act == "hold" and hit:                           # the hit is felt for 2 frames before the body moves on
        i = rnd.choice(hit)
        if i+1 >= len(K) or K[i+1]["f"]-K[i]["f"] < 5 or s.get("loop"): return None
        a, b = K[i], K[i+1]; q = {"f": round(a["f"]+2, 2), "label": "impact"}
        for tr in ("body", "head"):
            if tr in a and tr in b: q[tr] = {x: round(a[tr].get(x, 0)+(b[tr].get(x, 0)-a[tr].get(x, 0))*.3, 2) for x in a[tr] if isinstance(a[tr][x], (int, float))}; q[tr]["ease"] = "drift"
        for tr in ("armR", "armL"):
            if tr in a and tr in b and "hold" not in a[tr]: q[tr] = dict(copy.deepcopy(a[tr]), ease="drift")
        if a.get("R6"): q["R6"] = {tr: dict(copy.deepcopy(v), ease="drift") for tr, v in a["R6"].items() if tr in ("armR", "armL", "body", "head") and tr in q}
        K.insert(i+1, q); return s, f"two frames of impact after '{a.get('label', i)}'"
    if act == "lag":                                    # never the limb that hits, and never a hand that carries the weapon
        carry = {"arm"+(s["prop"].get("hand", "R") if isinstance(s.get("prop"), dict) else "R")}|{x for x in ("armR", "armL") if any("hold" in k.get(x, {}) for k in K)} if s.get("prop") else set()
        arms = ["armR", "armL"] if not s.get("loop") and not hit else [] if len(hit) > 1 else [x for x in ("armR", "armL") if s.get("strike") and x[-1] != s["strike"][-1] or str(s.get("strike", "")).startswith("foot")]
        t = rnd.choice(["head"]+[x for x in arms if x not in carry]); L = s.setdefault("lag", {}); v = max(0, min(4, L.get(t, 0)+rnd.choice([-1, 1])))
        if v == L.get(t, 0): return None
        L[t] = v; return s, f"lag {t} {v}"
    if act == "ease":
        i = rnd.randrange(1, len(K)); e = rnd.choice(["snap", "in"] if i in hit else ["out", "whip", "drift", "inout", "settle", "auto"])
        if s.get("loop"): return None
        for tr in TRACKS:
            if tr in K[i]: K[i][tr].pop("ease", None) if e == "auto" else K[i][tr].update(ease=e)
        return s, f"'{K[i].get('label', i)}' arrives {e}"
    i = rnd.randrange(1, len(K)-1) if len(K) > 2 else 0; k = K[i]
    if act == "carry" and hit and hit[-1]+1 < len(K): i = hit[-1]+1; k = K[i]
    if act in ("push", "carry") and "body" in k:
        x = rnd.choice(["lean", "turn", "tilt", "up"]); b = K[0].get("body", {}).get(x, 0); d = rnd.choice([-1, 1])*(rnd.uniform(.03, .1) if x == "up" else rnd.uniform(3, 9)); v = k["body"].get(x, 0)
        for blk in (k, k.get("R6", {})):
            if "body" in blk: blk["body"][x] = round(blk["body"].get(x, 0)+d, 2)
        return s, f"body {x} {v}->{k['body'][x]} at '{k.get('label', i)}'"
    if act == "arm":
        t = rnd.choice(["armR", "armL"]); a = k.get(t)
        if not a: return None
        x = rnd.choice(["swing", "raise", "elbow"]) if "swing" in a else "hand" if "hand" in a else None
        if x is None: return None
        if x == "hand": j = rnd.randrange(3); a["hand"] = list(a["hand"]); a["hand"][j] = round(a["hand"][j]+rnd.uniform(-.15, .15), 2)
        else: a[x] = round(max(0, a.get(x, 0)+rnd.uniform(-10, 10)) if x == "elbow" else a.get(x, 0)+rnd.uniform(-10, 10), 1)
        return s, f"{t} {x} at '{k.get('label', i)}'"
    return None


def far(a, b):
    """how much the polished version left the original idea, in degrees of body motion"""
    out = 0
    for r in ("R15",):
        A, B = Clip(copy.deepcopy(a), Rig.load(r)), Clip(copy.deepcopy(b), Rig.load(r)); _, F = A.bake(); _, G = B.bake(); u = np.linspace(0, 1, 12); out = np.mean([rot_angle(F[int(x*(len(F)-1))][p][:3, :3], G[int(x*(len(G)-1))][p][:3, :3]) for x in u for p in ("UpperTorso", "RightUpperArm", "LeftUpperArm", "Head")])
    return float(out)


def _try(job):
    """runs in a helper process"""
    s, spec, most = job
    try: q = judge(s)
    except (SpecError, ValueError, IndexError): return None
    return q, far(spec, s)


def polish(spec, seconds=45, most=14.0, seed=1, say=print, jobs=4):
    """tries small changes, keeps only those that raise the mark on both bodies, never drifts further than `most` degrees from the original"""
    from concurrent.futures import ProcessPoolExecutor
    rnd = random.Random(seed); s = expand(spec); j = judge(s); who = [(x["stats"].get("strike") or {}).get("who") for x in j.values()]
    if not s.get("strike") and who[0] and who[0] != "prop" and len(set(who)) == 1 and sum(bool(k.get("sync") or str(k.get("label", "")).lower() in ("contact", "hit", "impact")) for k in s["keys"]) == 1: s["strike"] = who[0]; j = judge(s)
    best = total(j); first = best; t0 = time.time(); log = []; dry = tried = 0; lo = {r: x["score"] for r, x in j.items()}
    with ProcessPoolExecutor(__import__("core").hands(jobs)) as pool:
        while time.time()-t0 < seconds and dry < 160 and best < 98.5:
            batch = []
            while len(batch) < jobs: m = _move(s, rnd); batch += [m] if m else []
            good = None
            for (c, what), res in zip(batch, pool.map(_try, [(c, spec, most) for c, _ in batch])):
                tried += 1; dry += 1
                if res is None: continue
                q, gone = res; v = total(q)
                if v < best+.15 or gone > most or any(q[r]["score"] < lo[r]-1.0 for r in q) or any(x.startswith("FAIL") for r in q.values() for x in r["words"]): continue
                if good is None or v > good[0]: good = (v, c, q, what)
            if good: best, s, j, what = good; dry = 0; lo = {r: max(lo[r], j[r]["score"]) for r in j}; log.append(f"{best:5.1f}  {what}")
    say(f"polish: {first:.1f} -> {best:.1f} after {tried} tries in {time.time()-t0:.0f}s, {far(spec, s):.1f} deg away from the original"); return s, j, log
