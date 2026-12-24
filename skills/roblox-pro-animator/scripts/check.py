"""Quality gate: measures what a trained eye looks for and says how to fix it."""
import math
import numpy as np
from core import rot_angle, effector, FPS
from render import speeds

# seconds: (total, windup before the hit, recovery after the hit). None = not checked. See references/timing.md
KINDS = {
    "m1": ((0.30, 0.80), (0.08, 0.32), (0.12, 0.50)), "heavy": ((0.65, 1.80), (0.25, 0.90), (0.25, 1.00)),
    "finisher": ((1.2, 8.0), None, None), "idle": ((1.4, 5.0), None, None), "walk": ((0.60, 1.25), None, None),
    "run": ((0.40, 0.80), None, None), "jump": ((0.2, 0.9), None, None), "land": ((0.2, 0.8), None, None),
    "dash": ((0.2, 0.8), None, None), "hit": ((0.2, 0.9), None, None), "block": (None, None, None), "emote": (None, None, None), "other": (None, None, None),
}
ATTACK = ("m1", "heavy", "finisher"); CYCLE = ("idle", "walk", "run")


def corners(M, s):
    return np.array([M[:3, 3]+M[:3, :3] @ (s*np.array([x, y, z])) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])


def depth_in(M, s, p):
    """how deep a point is inside a box, 0 when outside"""
    q = np.abs(M[:3, :3].T @ (p-M[:3, 3])); d = s/2-q
    return float(d.min()) if (d > 0).all() else 0.0


def check(clip, times, frames):
    rig, kind = clip.rig, clip.spec.get("kind", "other"); out = []; r6 = rig.kind == "R6"
    if kind not in KINDS: return [("FAIL", "kind", f"unknown kind '{kind}'. Use {', '.join(KINDS)}")], {}
    add = lambda lv, n, m: out.append((lv, n, m)); F = lambda i: f"f{round(times[i]*FPS)}"; n = len(frames); dt = times[1]-times[0]; stats = {}
    chest = "Torso" if r6 else "UpperTorso"; T = [rig.transforms(cf) for cf in frames]

    # --- timing
    total, wind, rec = KINDS[kind]
    if total and not total[0]-1e-6 <= clip.length <= total[1]+1e-6:
        add("WARN", "length", f"{clip.length:.2f}s; {kind} usually runs {total[0]:.2f}-{total[1]:.2f}s. Set 'speed' to retime everything at once")
    sync = [k["t"] for k in clip.keys if k["sync"]]
    if kind in ATTACK and not sync: add("FAIL", "contact", "no key is labelled 'contact' (or sync:true), so nothing marks the hit")

    # --- feet
    worst = {"R": (0, 0), "L": (0, 0)}
    for side in "RL":
        anchor = None
        for i, t in enumerate(times):
            if not clip.planted(side, t): anchor = None; continue
            name = ("Right" if side == "R" else "Left")+(" Leg" if r6 else "Foot"); M = frames[i][name]
            # the sole centre for R6, the ball of the foot for R15 (it may pivot and roll)
            p = effector(rig, frames[i], "foot"+side) if r6 else M[:3, 3]
            if anchor is None: anchor = p; continue
            d = math.hypot(p[0]-anchor[0], p[2]-anchor[2])
            if d > worst[side][0]: worst[side] = (d, i)
        d, i = worst[side]; lim = 0.12 if r6 else 0.32      # heel/toe roll moves the R15 foot centre a little on purpose
        if d > lim: add("FAIL" if d > lim*2 else "WARN", "foot slide", f"planted {'right' if side == 'R' else 'left'} foot drifts {d:.2f} studs by {F(i)}")
    low = min((min(corners(M, rig.parts[p])[:, 1].min() for p, M in cf.items() if p in rig.parts and p != rig.root), i) for i, cf in enumerate(frames))
    if clip.prop:
        tip = min((float((cf["__prop"][:3, 3]-cf["__prop"][:3, 2]*float(clip.prop.get("length", 3.5)))[1])+(.6 if any(abs(times[i]-s) < .12 for s in clip.syncs) else 0), i) for i, cf in enumerate(frames))
        if tip[0] < -0.35: add("WARN", "weapon floor", f"the tip of the weapon is {-tip[0]:.2f} studs under the floor at {F(tip[1])}. Raise the arm, or less 'extend' on the prop")
    if low[0] < -0.12: add("FAIL" if low[0] < -0.5 else "WARN", "floor", f"a part is {-low[0]:.2f} studs under the floor at {F(low[1])}. Raise body.up, or the foot/hand target")

    # --- detached / clipping / limits
    if r6:
        for p, nm in (("Right Leg", "right leg"), ("Left Leg", "left leg"), ("Right Arm", "right arm"), ("Left Arm", "left arm")):
            leg = "Leg" in p; s = 1 if "Right" in p else -1; g = []
            for cf in frames:
                c = cf[chest]; joint = c[:3, 3]+c[:3, :3] @ (np.array([s*.5, -1, 0]) if leg else np.array([s*1.5, .5, 0]))
                top = cf[p][:3, 3]+cf[p][:3, :3] @ np.array([0, 1 if leg else .5, 0]); g.append((joint-top) @ cf[p][:3, 1])
            g = np.array(g); i = int(g.argmax())
            # an R6 arm lies on the forearm, so a gap to the shoulder is normal there
            if g[i] > ((0.48 if r6 else 0.34) if leg else 0.95 if r6 else 0.5): add("WARN", "detached", f"{nm} floats {g[i]:.2f} studs off the torso at {F(i)}. Lower body.up, narrow the stance, or bring the target closer")
    else:
        for p, lo, hi, nm in (("RightLowerArm", -5, 155, "right elbow"), ("LeftLowerArm", -5, 155, "left elbow"), ("RightLowerLeg", -160, 5, "right knee"), ("LeftLowerLeg", -160, 5, "left knee")):
            a = np.array([math.degrees(math.atan2(t[p][2, 1], t[p][1, 1])) for t in T])
            if a.min() < lo-2 or a.max() > hi+2: add("WARN", "joint limit", f"{nm} bends {a.min():.0f}..{a.max():.0f} deg (natural {lo}..{hi})")
        w = [rot_angle(np.eye(3), t["UpperTorso"][:3, :3]) for t in T]; i = int(np.argmax(w))
        if w[i] > 62: add("WARN", "waist", f"waist twists {w[i]:.0f} deg at {F(i)}. Give 'hips' more of the turn")
    clip_hits = {}
    for i, cf in enumerate(frames):
        for side in ("Right", "Left"):
            tip = effector(rig, cf, "hand"+side[0]); arm = cf[side+(" Arm" if r6 else "LowerArm")]
            pts = [tip, tip+arm[:3, 1]*0.5]
            for box, nm in ((chest, "torso"), ("Head", "head")):
                s = np.array([1.2, 1.2, 1.2]) if box == "Head" else rig.parts[box]
                d = max(depth_in(cf[box], s, p) for p in pts)
                if d > clip_hits.get((side, nm), (0.27, 0))[0]: clip_hits[(side, nm)] = (d, i)
        if clip.prop:
            L = float(clip.prop.get("length", 3.5)); P = cf["__prop"]
            for k in np.linspace(0.8, L, 8):
                p = P[:3, 3]-P[:3, 2]*k
                for box in cf:
                    if box.startswith("__") or box == rig.root or box.startswith("Right" if clip.prop.get("hand", "R") == "R" else "Left"): continue
                    d = depth_in(cf[box], rig.parts[box], p)
                    if d > clip_hits.get(("weapon", box), (0.12, 0))[0]: clip_hits[("weapon", box)] = (d, i)
    if r6:                                                  # whole blocks, not only the hand: this is what the eye sees on R6
        from core import box_depth
        g = lambda p: (np.stack([f[p][:3, :3] for f in frames]), np.stack([f[p][:3, 3] for f in frames]), rig.parts[p]/2)
        for a, b, ok in [(s+" Arm", q, .3) for s in ("Right", "Left") for q in ("Head", "Torso", "Right Leg", "Left Leg")]+[("Right Arm", "Left Arm", .4), ("Right Leg", "Torso", .95), ("Left Leg", "Torso", .95), ("Right Leg", "Left Leg", .6)]:
            d = box_depth(*g(a), *g(b)); i = int(d.argmax())
            if d[i] > ok: add("WARN", "blocks", f"{a.lower()} sits {d[i]:.2f} studs inside the {b.lower()} at {F(i)}. "+("Open the stance or raise body.up" if a.endswith("Leg") else "Move the hand out or forward in the R6 values of that key"))
    else:
        from core import box_depth
        g = lambda p: (np.stack([f[p][:3, :3] for f in frames]), np.stack([f[p][:3, 3] for f in frames]), rig.parts[p]/2)
        for s in ("Right", "Left"):
            for q, ok in (("UpperTorso", .7), ("Head", .45)):
                d = box_depth(*g(s+"LowerArm"), *g(q)); i = int(d.argmax())
                if d[i] > ok: add("WARN", "blocks", f"{s.lower()} forearm sits {d[i]:.2f} studs inside the {q.lower().replace('upper', 'upper ')} at {F(i)}. Move that hand forward or out")
    for (a, b), (d, i) in clip_hits.items(): add("WARN", "clipping", f"{a.lower()} {'hand ' if a != 'weapon' else ''}is {d:.2f} studs inside the {b.lower()} at {F(i)}. Move it out, add a breakdown key, or change 'raise'")

    # --- pops
    pop = max(((rot_angle(T[i-1][p][:3, :3], T[i][p][:3, :3])/(dt*FPS), i, p) for i in range(1, n) for p in T[i]), key=lambda x: x[0])
    if pop[0] > 58: add("WARN", "pop", f"{pop[2]} turns {pop[0]:.0f} deg in one frame at {F(pop[1])}. Give the move one more frame or a breakdown key")

    # --- shakes: the body jumps for a frame or two although no key asks for it
    hot = [k["t"] for k in clip.keys if k["sync"]]+[k[0] for tr in ("body", "head") for k in getattr(clip, "num", {}).get(tr, []) if k[2] in ("snap", "in", "hold", "back", "settle")]
    hot += [a[0]+dt for tr in ("body", "head") for a, b in zip(getattr(clip, "num", {}).get(tr, []), getattr(clip, "num", {}).get(tr, [])[1:]) if b[2] in ("out", "whip")]
    for q in (chest, "Head"):
        v = np.linalg.norm(np.diff([cf[q][:3, 3] for cf in frames], axis=0), axis=1)/dt; med = np.array([np.median(v[max(0, i-3):i+4]) for i in range(len(v))]); cand = [i for i in range(len(v)) if v[i]-med[i] > 9 and v[i] > 3*med[i] and not any(abs(times[i]+dt/2-t) < 2.6*dt for t in hot)]
        if cand: i = max(cand, key=lambda i: v[i]-med[i]); add("WARN", "shake", f"{q} jumps at {F(i)} ({v[i]:.0f} studs/s, {med[i]:.0f} around it). A foot target is probably just out of reach there: lower body.up or bring the foot closer"); break

    # --- speed profile of the strike
    whole = np.array([sum(np.linalg.norm(frames[i][p][:3, 3]-frames[i-1][p][:3, 3])+0.6*math.radians(rot_angle(frames[i-1][p][:3, :3], frames[i][p][:3, :3])) for p in T[i])/dt for i in range(1, n)])
    tips = ["handR", "handL", "footR", "footL"]+(["prop"] if clip.prop else []); S = {k: speeds(clip, times, frames, k) for k in tips}
    if kind in ATTACK and sync:
        for tc in sync:
            ic = min(range(n), key=lambda i: abs(times[i]-tc)); a = max(0, ic-round(0.12/dt))
            who = clip.spec.get("strike") or max(tips, key=lambda k: S[k][1][a:ic+1].max())
            P, sp = S[who]; pk = a+int(np.argmax(sp[a:min(n, ic+3)])); peak = sp[pk]; at = max(sp[max(0, ic-1):ic+1]); stats["strike"] = dict(who=who, peak=round(float(peak), 1))
            if peak < 22: add("WARN", "power", f"{who} peaks at only {peak:.0f} studs/s before {F(ic)} (a crisp hit is 30-90). Bring the contact key closer to the wind-up, or widen the wind-up pose")
            if at < 0.5*peak: add("WARN", "brakes early", f"{who} has slowed to {at/peak:.0%} of its peak when it lands at {F(ic)}. Use ease 'snap' or 'in' on the contact key")
            d = P[ic]-P[max(0, ic-3)]; d = d/max(1e-6, np.linalg.norm(d)); back = P[:ic+1] @ d; j = int(np.argmin(back)); amp = back[0]-back[j]
            if who.startswith("foot"):                      # a kick loads by folding the knee (chamber), not by pulling the foot away from the target
                lo = max(0, ic-round(0.25/dt)); w_ = sp[lo:max(lo+1, ic-1)]; j = lo+int(np.where(w_ <= w_.min()+0.05*peak)[0][-1]); hip = lambda i: frames[i]["Torso" if r6 else "LowerTorso"][:3, 3]; ln = [np.linalg.norm(P[i]-hip(i)) for i in range(ic+1)]; amp = 1.0 if r6 else ln[ic]-min(ln[:ic+1])
            if sync[0] == tc:
                if amp < 0.3 and not clip.spec.get("after"): add("WARN", "anticipation", f"{who} pulls back only {max(0, amp):.2f} studs before the hit. "+("Fold the knee more (chamber) first" if who.startswith("foot") else "Load the opposite way first (0.6 or more)"))
                if wind:
                    if not wind[0] <= tc <= wind[1]: add("WARN", "windup", f"the hit lands at {tc:.2f}s; {kind} usually {wind[0]:.2f}-{wind[1]:.2f}s")
                    r = clip.length-sync[-1]
                    if not rec[0] <= r <= rec[1]: add("WARN", "recovery", f"{r:.2f}s after the hit; {kind} usually {rec[0]:.2f}-{rec[1]:.2f}s")
            if clip.spec.get("after"):                      # the hit before was the wind-up; the strike starts at the last key before the contact
                before = [k["t"] for k in clip.keys if k["t"] < tc-1e-6]; j = max(j, int(round((before[-1] if before else 0)/dt)))
            strike_f = (times[ic]-times[j])*FPS; stats["strike"]["frames"] = round(strike_f)
            if strike_f > 9 and kind == "m1": add("WARN", "slow strike", f"{strike_f:.0f} frames from the far end of the wind-up to the hit (3-7 reads as fast)")
        turn = [math.degrees(math.atan2(cf[chest][0, 2], cf[chest][2, 2])) for cf in frames]; tr = np.unwrap(np.radians(turn)); rng = math.degrees(tr.max()-tr.min()); stats["torso_turn"] = round(rng)
        lean = [math.degrees(math.acos(max(-1, min(1, cf[chest][1, 1])))) for cf in frames]
        if rng+max(lean) < 55: add("WARN", "arms only", f"the torso turns {rng:.0f} deg and leans {max(lean):.0f}. Hits come from the hips: aim for 60-120 deg of turn between wind-up and contact")
        after = [i for i in range(n) if times[i] > sync[-1]+1e-6]
        if after:
            ic = after[0]-1; e = math.degrees(max(abs(tr[i]-tr[ic]) for i in after[:max(2, round(0.12/dt))]))+max(abs(lean[i]-lean[ic]) for i in after[:max(2, round(0.12/dt))])
            if e < 3: add("WARN", "follow-through", "the body stops dead on the hit. Add a key 3-6 frames later that carries the turn/lean a little further")

    # --- dead time and overlap
    if kind not in ("idle", "block") and n > 8:
        quiet, run_, at = whole < 0.35, 0, 0
        for i, q in enumerate(quiet):
            run_ = run_+1 if q else 0
            if run_ > at: at, end = run_, i+1
        if at*dt > 0.09: add("WARN", "frozen", f"nothing moves for {at*dt*FPS:.0f} frames up to {F(end)}. Keep a moving hold: let the pose drift 2-5 deg")
    if n > 8:
        def peak_t(p):
            w = np.array([rot_angle(T[i-1][p][:3, :3], T[i][p][:3, :3]) for i in range(1, n)]); return int(np.argmax(w)), w.max()
        ps = [chest, "Head"]+(["Right Arm", "Left Arm"] if r6 else ["RightUpperArm", "LeftUpperArm"]); pk = [peak_t(p) for p in ps]; act = [i for i, w in pk if w/(dt*FPS) > 0.4]
        if len(act) >= 3 and max(act)-min(act) < 1 and kind not in ("hit", "block") and not any(k[1]["mode"] == "hold" for sd in "RL" for k in clip.num["arm"+sd]): add("WARN", "no overlap", "torso, head and arms all peak on the same frame. Give 'lag' to the head and the free arm (1-3 frames)")

    # --- twins: both arms doing the same thing at the same time
    ar = ("Right Arm", "Left Arm") if r6 else ("RightUpperArm", "LeftUpperArm")
    def loc(cf, p, s): v = cf[chest][:3, :3].T @ -cf[p][:3, 1]; return v*np.array([s, 1, 1])
    tw = np.mean([np.linalg.norm(loc(cf, ar[0], 1)-loc(cf, ar[1], -1)) for cf in frames])
    if tw < 0.16 and kind not in ("land", "jump", "idle", "block"): add("WARN", "twinning", "both arms mirror each other the whole time. Offset one in angle or time")

    # --- balance and stance
    vol = {p: float(np.prod(s)) for p, s in rig.parts.items() if p != rig.root}; tot = sum(vol.values()); bad = (0, 0); wid = []
    for i, cf in enumerate(frames):
        if not (clip.planted("R", times[i]) and clip.planted("L", times[i])): continue
        com = sum(cf[p][:3, 3]*v for p, v in vol.items())/tot; a, b = effector(rig, cf, "footR")[[0, 2]], effector(rig, cf, "footL")[[0, 2]]; c = com[[0, 2]]
        ab = b-a; wid.append(np.linalg.norm(ab)); u = np.clip((c-a) @ ab/max(1e-6, ab @ ab), 0, 1); d = np.linalg.norm(c-a-ab*u)
        if d > bad[0]: bad = (d, i)
    if bad[0] > 1.15: add("WARN", "balance", f"centre of mass is {bad[0]:.2f} studs outside the feet at {F(bad[1])}. Widen the stance towards the lean, or move body.fwd/right back over the feet")
    if kind in ATTACK and wid and max(wid) < 1.25: add("WARN", "stance", f"feet are at most {max(wid):.1f} studs apart. Open the triangle: 1.5-2.4 for hits")

    # --- loops
    if clip.loop:
        p = max((np.linalg.norm(frames[0][k][:3, 3]-frames[-1][k][:3, 3]), k) for k in T[0])
        if p[0] > 0.02: add("FAIL", "loop seam", f"{p[1]} jumps {p[0]:.2f} studs from the last frame to the first")
        vmax = max(1e-6, whole.max()); jump = 0
        for k in T[0]: jump = max(jump, np.linalg.norm((frames[1][k][:3, 3]-frames[0][k][:3, 3])-(frames[-1][k][:3, 3]-frames[-2][k][:3, 3]))/dt)
        if jump > max(2.0, 0.5*vmax): add("WARN", "loop seam", f"speed changes by {jump:.1f} studs/s across the seam: it will hitch")
    elif kind in CYCLE: add("FAIL", "loop", f"a {kind} needs \"loop\": true")
    if kind in ("walk", "run"):
        reach = [effector(rig, cf, "footR")[2] for cf in frames]; stats["stride"] = round(float(max(reach)-min(reach)), 2)
        ph = lambda w: np.array([effector(rig, cf, w)[2] for cf in frames]); a, b = ph("handR"), ph("footR")
        if np.corrcoef(a, b)[0, 1] > 0.2: add("WARN", "same side", "the right arm swings with the right leg. Opposite arm and leg go together")
        hy = np.array([cf[chest][1, 3] for cf in frames]); stats["bounce"] = round(float(np.ptp(hy)), 2)
        if np.ptp(hy) < 0.08: add("WARN", "no bounce", "the body stays at one height. Drop it on the down pose, lift it on the up pose (0.15-0.4 studs)")
    if kind == "idle":
        amp = max(np.ptp([rot_angle(T[0][p][:3, :3], t[p][:3, :3]) for t in T]) for p in T[0])
        if amp < 1.5: add("WARN", "lifeless", f"the largest movement is {amp:.1f} deg. Breathe: body.up 0.04-0.1, arms 2-6 deg, one part lagging")
        if amp > 25: add("WARN", "busy idle", f"{amp:.0f} deg of movement distracts from play")
    stats["peak_speed"] = {k: round(float(v[1].max()), 1) for k, v in S.items()}
    return out, stats
