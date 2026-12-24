"""Animation engine: spec -> per-frame part CFrames for R6 and R15.

Space: character stands at the origin on the floor (y=0) and faces -Z, like Roblox.
Specs never use raw axes. They use body words, mirrored for left/right:
  positions  [right, up, fwd] in studs
  body/head  lean(+forward) turn(+to its left, right shoulder goes forward) tilt(+to its right)
  limbs      swing(+forward/up) raise(+outward) twist(+inward) elbow/knee(+bend)
"""
import json, math, os, copy
import numpy as np
def hands(n):
    """how many helper programs at once: not more than the computer has processors, two on a weak one (an empty file LIGHT in the skill's folder)"""
    weak = os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "LIGHT")); return max(1, min(n, 2 if weak else n, os.cpu_count() or 2))

HERE = os.path.dirname(os.path.abspath(__file__))
RIG_DIR = os.path.join(HERE, "..", "assets", "rigs")
POSE_FILE = os.path.join(HERE, "..", "assets", "poses.json")
FPS = 60
D = math.pi / 180


class SpecError(Exception):
    pass


# ---------------------------------------------------------------- math
def rx(d): c, s = math.cos(d*D), math.sin(d*D); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(d): c, s = math.cos(d*D), math.sin(d*D); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(d): c, s = math.cos(d*D), math.sin(d*D); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def tf(R=None, p=(0, 0, 0)):
    M = np.eye(4)
    if R is not None: M[:3, :3] = R
    M[:3, 3] = p
    return M


def inv(M):
    R = M[:3, :3].T
    return tf(R, -R @ M[:3, 3])


def q_from_m(R):
    t = R[0, 0] + R[1, 1] + R[2, 2]
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [s/4, (R[2, 1]-R[1, 2])/s, (R[0, 2]-R[2, 0])/s, (R[1, 0]-R[0, 1])/s]
    else:
        i = int(np.argmax([R[0, 0], R[1, 1], R[2, 2]])); j, k = (i+1) % 3, (i+2) % 3
        s = math.sqrt(max(1e-12, R[i, i]-R[j, j]-R[k, k]+1)) * 2
        q = [0]*4; q[0] = (R[k, j]-R[j, k])/s; q[1+i] = s/4
        q[1+j] = (R[j, i]+R[i, j])/s; q[1+k] = (R[k, i]+R[i, k])/s
    q = np.array(q); return q/np.linalg.norm(q)


def m_from_q(q):
    w, x, y, z = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


def q_mul(a, b):
    w, x, y, z = a; W, X, Y, Z = b
    return np.array([w*W-x*X-y*Y-z*Z, w*X+x*W+y*Z-z*Y, w*Y-x*Z+y*W+z*X, w*Z+x*Y-y*X+z*W])


def q_conj(q): return np.array([q[0], -q[1], -q[2], -q[3]])


def q_log(q):
    """rotation vector (radians), shortest way round"""
    if q[0] < 0: q = -q
    n = math.sqrt(q[1]**2+q[2]**2+q[3]**2)
    if n < 1e-9: return np.zeros(3)
    return q[1:] / n * 2 * math.atan2(n, q[0])


def q_exp(v):
    a = float(np.linalg.norm(v))
    if a < 1e-9: return np.array([1., 0, 0, 0])
    return np.concatenate([[math.cos(a/2)], v/a*math.sin(a/2)])


def rot_angle(A, B):
    """degrees between two rotation matrices"""
    c = (np.trace(A.T @ B)-1)/2
    return math.degrees(math.acos(max(-1, min(1, c))))


def vec(r, u, f):
    """[right, up, fwd] -> xyz (character faces -Z)"""
    return np.array([r, u, -f], float)


def body_rot(lean, turn, tilt):
    # turn first, then lean/tilt in the character's space: "lean 20" always means towards the target
    return rx(-lean) @ rz(-tilt) @ ry(turn)


def box_depth(RA, a, ha, RB, b, hb):
    """how deep two boxes sit in each other, for many frames at once (separating axes). rotations (T,3,3), centres (T,3), half sizes (3,)"""
    A, B = np.swapaxes(RA, 1, 2), np.swapaxes(RB, 1, 2); X = np.concatenate([A, B, np.cross(A[:, :, None], B[:, None]).reshape(len(A), 9, 3)], 1); L = np.linalg.norm(X, axis=2); X = X/L.clip(1e-6)[..., None]
    m = np.abs(np.einsum("tkj,tij->tki", X, A)) @ np.asarray(ha)+np.abs(np.einsum("tkj,tij->tki", X, B)) @ np.asarray(hb)-np.abs(np.einsum("tkj,tj->tk", X, b-a)); return np.maximum(0, np.where(L < 1e-3, 9, m).min(1))


def limb_rot(side, swing, raise_, twist):
    s = 1 if side == "R" else -1
    return rx(swing) @ rz(s*raise_) @ ry(s*twist)


def dir_to_swing_raise(side, d):
    d = d/np.linalg.norm(d); s = 1 if side == "R" else -1
    return math.degrees(math.atan2(-d[2], -d[1])), math.degrees(math.asin(max(-1, min(1, s*d[0]))))


# ---------------------------------------------------------------- easing (how the motion ARRIVES at a key)
def _settle(x, over=0.12, cycles=1.0):
    # quick arrival, small overshoot, dies out exactly at the key
    k = 5.0
    base = 1-math.exp(-k*x)*math.cos(2*math.pi*cycles*x)
    end = 1-math.exp(-k)*math.cos(2*math.pi*cycles)
    return base/end*(1.0) if over else base


EASES = {
    "linear": lambda x: x,
    "in": lambda x: x**2.2,                       # builds speed
    "snap": lambda x: x**2.1,                     # strike: hangs, then slams into the pose at full speed
    "out": lambda x: 1-(1-x)**2.2,                # leaves fast, brakes
    "whip": lambda x: 1-(1-x)**4,                 # nearly there in the first third, then creeps (moving hold)
    "inout": lambda x: x*x*(3-2*x),
    "settle": _settle,                            # overshoots a little and comes back
    "back": lambda x: 1+2.4*(x-1)**3+1.4*(x-1)**2,  # single overshoot
    "drift": lambda x: 0.55*x+0.45*(1-(1-x)**2),
    "hold": lambda x: 0.0 if x < 1 else 1.0,      # stay, then jump
}


# ---------------------------------------------------------------- rigs
class Rig:
    def __init__(self, data):
        self.kind = data["kind"]; self.parts = {k: np.array(v[:3], float) for k, v in data["parts"].items()}
        self.root = data.get("root", "HumanoidRootPart"); self.root_y = float(data["root_y"])
        js = {}
        for name, p0, p1, c0, c1 in data["joints"]:
            js[p1] = dict(name=name, parent=p0, part=p1, c0=self._cf(c0), c1=self._cf(c1))
        order, seen = [], {self.root}
        while len(order) < len(js):
            n = [p for p, j in js.items() if p not in seen and j["parent"] in seen]
            if not n: raise SpecError("rig: joints do not connect to " + self.root)
            for p in sorted(n): seen.add(p); order.append(p)
        self.order, self.joints = order, js
        self._measure()

    def _measure(self):
        """this character's limb lengths next to the standard one, so one spec fits tall, short, slim and wide avatars"""
        J = self.joints; self.kx = self.kl = self.ka = 1.0; self.hip = 0.5
        if self.kind == "R6": return
        need = [p for p in ("RightUpperArm", "RightLowerArm", "RightHand", "RightUpperLeg", "RightLowerLeg", "RightFoot", "UpperTorso", "Head") if p not in J]
        if need: raise SpecError(f"rig is missing joints for {', '.join(need)}")
        v = lambda p, c: J[p][c][:3, 3]
        up = v("RightLowerArm", "c0")-v("RightUpperArm", "c1"); low = v("RightHand", "c0")-v("RightLowerArm", "c1"); hand = -v("RightHand", "c1")
        self.arm_up = float(np.linalg.norm(up)); self.arm_low = float(np.linalg.norm(low+hand)); self.arm_full = float(np.linalg.norm(up+low+hand))
        leg = float(np.linalg.norm(v("RightLowerLeg", "c0")-v("RightUpperLeg", "c1"))+np.linalg.norm(v("RightFoot", "c0")-v("RightLowerLeg", "c1")))
        self.hip = float(abs(v("RightUpperLeg", "c0")[0])); self.ka = self.arm_full/1.7831; self.kl = leg/1.9304
        if abs(self.ka-1) < 0.01: self.ka = 1.0
        if abs(self.kl-1) < 0.01: self.kl = 1.0

    def foot_right(self, side, x):
        """stance width: keep the hip offset, stretch the rest with the legs"""
        if self.kind == "R6" or self.kl == 1.0 and abs(self.hip-0.49785) < 0.01: return x
        s = 1 if side == "R" else -1; return s*self.hip+(x-s*0.5)*self.kl

    @staticmethod
    def _cf(c):
        M = np.eye(4); M[:3, 3] = c[:3]; M[:3, :3] = np.array(c[3:]).reshape(3, 3)
        U, _, V = np.linalg.svd(M[:3, :3]); M[:3, :3] = U @ V
        return M

    @staticmethod
    def load(name):
        path = name if os.path.exists(name) else os.path.join(RIG_DIR, name.lower()+".json")
        with open(path, encoding="utf-8") as f: return Rig(json.load(f))

    def transforms(self, cf):
        """world CFrames -> joint Transform, i.e. what a Pose.CFrame holds"""
        return {p: inv(j["c0"]) @ inv(cf[j["parent"]]) @ cf[p] @ j["c1"] for p, j in self.joints.items() if p in cf}

    def fk(self, T):
        cf = {self.root: tf(None, (0, self.root_y, 0))}
        for p in self.order:
            j = self.joints[p]
            cf[p] = cf[j["parent"]] @ j["c0"] @ T.get(p, np.eye(4)) @ inv(j["c1"])
        return cf


# ---------------------------------------------------------------- spec -> tracks
BODY = ("right", "up", "fwd", "lean", "turn", "tilt")
ROT3 = ("lean", "turn", "tilt")
FOOT = ("right", "up", "fwd", "yaw", "pitch")
ARM_FK = ("swing", "raise", "twist", "elbow", "wrist", "wrist_side", "wrist_twist", "reach")
LEG_FK = ("swing", "raise", "twist", "knee", "ankle", "reach")
PROP = ("extend", "yaw", "roll")
TRACKS = ("body", "hips", "head", "armR", "armL", "legR", "legL", "prop")
META = {"ease"}
ALLOWED = {
    "body": set(BODY), "hips": set(ROT3), "head": set(ROT3) | {"follow"}, "prop": set(PROP) | {"aim"},
    "arm": set(ARM_FK) | {"aim", "hand", "space", "pin", "hold", "at", "elbow_out"},
    "leg": set(LEG_FK) | {"foot", "yaw", "pitch", "slide"},
}
KEY_FIELDS = {"t", "f", "label", "pose", "mirror", "ease", "sync", "R6", "R15", "note"} | set(TRACKS)
LEAN = {"m1": 1.5, "heavy": 1.35, "finisher": 1.2, "dash": 1.2}        # how much further R6 leans in the strong poses of an attack
SPEC_FIELDS = {"after", "name", "kind", "rigs", "keys", "loop", "priority", "length", "events", "lag", "speed", "prop", "auto_drop",
               "poses", "note", "strike", "travel", "exclude", "auto_clear", "r6_lean", "camera"}


def strip_comments(s):
    out, i, q = [], 0, False
    while i < len(s):
        c = s[i]
        if q:
            out.append(c)
            if c == "\\" and i+1 < len(s): out.append(s[i+1]); i += 1
            elif c == '"': q = False
        elif c == '"': q = True; out.append(c)
        elif s[i:i+2] == "//":
            while i < len(s) and s[i] != "\n": i += 1
            continue
        else: out.append(c)
        i += 1
    return "".join(out)


def load_spec(path):
    with open(path, encoding="utf-8") as f: raw = f.read()
    try: return json.loads(strip_comments(raw))
    except json.JSONDecodeError as e: raise SpecError(f"{path}: not valid JSON: {e}")


def load_poses():
    with open(POSE_FILE, encoding="utf-8") as f: return json.loads(strip_comments(f.read()))


def mirror_pose(p):
    p = copy.deepcopy(p); out = {}
    swap = {"armR": "armL", "armL": "armR", "legR": "legL", "legL": "legR"}
    for k, v in p.items():
        if k in ("R6", "R15"): out[k] = mirror_pose(v); continue
        v = dict(v) if isinstance(v, dict) else v
        if k in ("body", "hips", "head"):
            for c in ("right", "turn", "tilt"):
                if c in v: v[c] = -v[c]
        if isinstance(v, dict):
            for c in ("hand", "foot", "aim"):
                if c in v: v[c] = [-v[c][0]]+list(v[c][1:])
        out[swap.get(k, k)] = v
    return out


def _check(track, d, where):
    if not isinstance(d, dict): raise SpecError(f"{where}: '{track}' must be an object")
    kind = "arm" if track.startswith("arm") else "leg" if track.startswith("leg") else track
    bad = set(d)-ALLOWED[kind]-META
    if bad: raise SpecError(f"{where}: unknown field(s) {sorted(bad)} in '{track}'. Allowed: {sorted(ALLOWED[kind]|META)}")
    if "ease" in d and d["ease"] not in EASES and d["ease"] != "auto":
        raise SpecError(f"{where}: unknown ease '{d['ease']}'. Use auto, {', '.join(EASES)}")
    for c in ("hand", "foot", "aim"):
        if c in d and (not isinstance(d[c], list) or len(d[c]) != 3): raise SpecError(f"{where}: {track}.{c} must be [right, up, fwd]")


def merge(track, old, new):
    """a key only has to state what changes; switching between IK and FK starts clean"""
    if not old: return dict(new)
    ik = "hand" if track.startswith("arm") else "foot"
    if track.startswith(("arm", "leg")):
        was = "ik" if ik in old else "hold" if "hold" in old else "aim" if "aim" in old else "fk"
        fk_fields = set(ARM_FK if track.startswith("arm") else LEG_FK)-{"twist", "wrist", "wrist_side", "wrist_twist", "reach", "elbow", "knee"}
        now = "ik" if ik in new else "hold" if "hold" in new else "aim" if "aim" in new else "fk" if fk_fields & set(new) else was
        if was != now: return dict(new)
    out = dict(old); out.pop("ease", None)
    if track == "prop":                              # either angles or a point to aim at
        if "aim" in new: out = {k: v for k, v in out.items() if k == "roll"}
        elif "extend" in new or "yaw" in new: out.pop("aim", None)
    if "hand" in new:
        for k in ("space", "pin", "elbow_out"): out.pop(k, None)
    if "foot" in new:
        for k in ("pitch", "slide"): out.pop(k, None)
    out.update(new)
    return out


def wrist_of(v, side):
    """the palm against the forearm: plain degrees when it only bends, a rotation when it also tips sideways or turns over"""
    if "_w" in v: return v["_w"]
    b, sd, tw = (float(v.get(k, 0)) for k in ("wrist", "wrist_side", "wrist_twist")); return q_from_m(limb_rot(side, b, sd, tw)) if sd or tw else b


def wrist_m(w): return m_from_q(w) if isinstance(w, np.ndarray) else rx(w)


class Clip:
    """a spec resolved for one rig"""
    def __init__(self, spec, rig):
        self.spec, self.rig = spec, rig
        # R6 arms are one block. Professionals lay it where the forearm would be, so R6 is solved with a hidden jointed arm too
        self.r6 = rig.kind == "R6"; self.arm = Rig.load("R15") if self.r6 else rig; self.gh = "__" if self.r6 else ""
        bad = set(spec)-SPEC_FIELDS
        if bad: raise SpecError(f"unknown top-level field(s) {sorted(bad)}. Allowed: {sorted(SPEC_FIELDS)}")
        if not spec.get("keys"): raise SpecError("spec needs 'keys'")
        self.name = spec.get("name", "Animation"); self.loop = bool(spec.get("loop", False))
        self.speed = float(spec.get("speed", 1)); self.prop = spec.get("prop")
        self.auto_drop = spec.get("auto_drop", True); self._drop = None; self._wide = False
        lib = load_poses(); lib.update(spec.get("poses", {}))
        self.tracks = {t: [] for t in TRACKS}; self.keys = []; self.own_lean = set()
        state, prev = {}, -1.0
        keys = [dict(k) for k in spec["keys"]]
        for i, k in enumerate(keys):
            where = f"key {i}" + (f" ({k['label']})" if "label" in k else "")
            bad = set(k)-KEY_FIELDS
            if bad: raise SpecError(f"{where}: unknown field(s) {sorted(bad)}. Allowed: {sorted(KEY_FIELDS)}")
            if ("t" in k) == ("f" in k): raise SpecError(f"{where}: give the time once, as f (frames at 60 fps) or t (seconds)")
            t = (k["t"] if "t" in k else k["f"]/FPS)/self.speed
            if t <= prev: raise SpecError(f"{where}: keys must be in time order")
            prev = t
            if i == 0 and t != 0: raise SpecError("the first key must be at 0")
            pose, fresh = {}, set()
            if i == 0: self._overlay(pose, lib["stand"])
            if "pose" in k:
                if k["pose"] not in lib: raise SpecError(f"{where}: no pose '{k['pose']}'. Have: {', '.join(sorted(lib))}")
                p = lib[k["pose"]]; full = {}; self._overlay(full, mirror_pose(p) if k.get("mirror") else p)
                for tr, v in full.items(): pose[tr] = {**lib["stand"].get(tr, {}), **v} if tr in ("body", "head") else v
                fresh = set(full)
            self._overlay(pose, {x: k[x] for x in TRACKS+("R6", "R15") if x in k}, state)
            for tr, v in pose.items():
                _check(tr, v, where)
                state[tr] = merge(tr, None if tr in fresh else state.get(tr), v)
                self.tracks[tr].append([t, dict(state[tr]), v.get("ease", k.get("ease", "auto"))])
            if {"lean", "tilt"} & set(k.get("R6", {}).get("body", {})): self.own_lean.add(t)
            sync = k.get("sync", str(k.get("label", "")).lower() in ("contact", "hit", "impact"))
            self.keys.append(dict(t=t, label=k.get("label", ""), sync=sync))
        self.length = float(spec.get("length", prev*self.speed))/self.speed
        if self.loop:
            if self.length <= prev+1e-6 and len(keys) > 1:
                pass  # last key is the seam; it is forced equal to the first below
            for tr, ks in self.tracks.items():
                if not ks: continue
                if abs(ks[-1][0]-self.length) < 1e-6 and len(ks) > 1: ks[-1][1] = dict(ks[0][1])
                else: ks.append([self.length, dict(ks[0][1]), "auto"])
        if self.length <= 0: raise SpecError("animation has no length: add a second key or 'length'")
        self.events = [dict(name=e["name"], t=(e["t"] if "t" in e else e["f"]/FPS)/self.speed, value=str(e.get("value", "")))
                       for e in spec.get("events", [])]
        for e in self.events:
            if not 0 <= e["t"] <= self.length+1e-6: raise SpecError(f"event {e['name']} is outside the animation")
        lag = spec.get("lag", {})
        bad = set(lag)-set(TRACKS)
        if bad: raise SpecError(f"lag: unknown track(s) {sorted(bad)}")
        self.lag = {k: v/FPS for k, v in lag.items()}
        self.syncs = [k["t"] for k in self.keys if k["sync"]]
        self.striker = {"handR": "armR", "handL": "armL", "footR": "legR", "footL": "legL"}.get(spec.get("strike"))
        self._resolve()

    def _overlay(self, pose, add, state=None):
        rig = self.rig.kind
        for src in (add, add.get(rig, {})):
            for k, v in src.items():
                if k in ("R6", "R15"): continue
                if k not in TRACKS: raise SpecError(f"unknown track '{k}'")
                pose[k] = merge(k, pose.get(k), v) if k in pose else dict(v)
                if "ease" in v: pose[k]["ease"] = v["ease"]

    def _lean_more(self):
        """R6 has no elbows, knees and waist to show effort: professionals tell the hit with the torso. Strong poses of attacks lean further than on R15, a guard stays as it is"""
        kind = self.spec.get("kind", "other"); g = 1.0 if kind not in LEAN else LEAN[kind] if self.striker is None or self.striker[:3] == "arm" else 1.0      # a kick leans away: more of it only costs reach
        if self.prop: g = min(g, 1.2)                      # a long weapon already shows the effort, and a folded body slows its tip
        g = float(self.spec.get("r6_lean", g))
        if g == 1: return
        for tr in ("body", "hips"):
            for t, v, _ in self.tracks[tr]:
                if tr == "body" and t in self.own_lean: continue
                for n in ("lean", "tilt"):
                    a = abs(float(v.get(n, 0))); x = min(1, max(0, (a-10)/12)); v[n] = math.copysign(max(a, min(56, a*(1+(g-1)*x*x*(3-2*x)))), float(v.get(n, 0)))

    # ---- key values -> numeric channels
    def _resolve(self):
        self.num = {}
        if self.r6: self._lean_more()
        for tr, names in (("body", BODY), ("head", ROT3), ("prop", PROP)):
            size = np.array([self.rig.kl]*3+[1]*3) if tr == "body" else 1.0
            self.num[tr] = [(t, np.array([float(v.get(n, 0)) for n in names])*size, e) for t, v, e in self.tracks[tr]]
        # R15 splits the body turn between hips and waist, so the hips drive and the chest completes
        share = np.array([0.45, 0.5, 0.35]); hips = []
        for t, v, e in self.tracks["body"]:
            hips.append((t, np.array([float(v.get(n, 0)) for n in ROT3])*share, e))
        if self.tracks["hips"]:
            own = {round(t, 6): (v, e) for t, v, e in self.tracks["hips"]}
            hips = [h for h in hips if round(h[0], 6) not in own]
            hips += [(t, np.array([float(v.get(n, 0)) for n in ROT3]), e) for t, v, e in self.tracks["hips"]]
            hips.sort(key=lambda x: x[0])
        self.num["hips"] = hips
        self.follow = [(t, np.array([float(v.get("follow", 0))]), e) for t, v, e in self.tracks["head"]]
        for side in "RL":
            for limb in ("arm", "leg"):
                tr, seq = limb+side, []
                for t, v, e in self.tracks[limb+side]:
                    fr = self._frames(t)
                    if limb == "arm":
                        if "hold" in v: seq.append((t, dict(mode="hold", at=float(v.get("at", -0.5)), v=v), e)); continue
                        world = self._hand_world(side, v, fr) if "hand" in v else None
                        if "aim" in v: v = self._aim(side, v, fr)
                        seq.append((t, dict(mode="pin" if v.get("pin") else "fk", target=world, v=v, j=self._arm_joint(side, v, fr, world)), e))
                    elif "foot" in v:
                        f = np.array([self.rig.foot_right(side, v["foot"][0]), v["foot"][1]*self.rig.kl, v["foot"][2]*self.rig.kl, v.get("yaw", 8), v.get("pitch", 0)], float)
                        seq.append((t, dict(mode="foot", foot=f, slide=bool(v.get("slide"))), e))
                    else: seq.append((t, dict(mode="fk", v=v), e))
                self.num[tr] = seq
        self._path, self._last = {}, {}
        for side in "RL":
            ks = self.num["arm"+side]
            if any("hand" not in v and "aim" not in v or v.get("pin") for _, v, _ in self.tracks["arm"+side]): continue
            for t, d, e in ks:
                cf = {}; self._place_arm(cf, side, d["j"], np.eye(4)); d["palm"] = self._palm(cf, side)
            self._path[side] = len(ks) > 1
        for side in "RL":  # joint values at every leg key, for blends between a planted foot and a free leg
            for t, d, e in self.num["leg"+side]:
                fr = self._frames(t, drop=True)
                d["j"] = self._leg_ik(side, d["foot"], fr) if d["mode"] == "foot" else self._leg_fk(side, d["v"])
        side = (self.prop or {}).get("hand", "R")
        for i, (t, v, e) in enumerate(self.tracks["prop"] if self.prop else []):      # the weapon points at a place in the world: work out its angles from the hand that holds it
            if "aim" not in v: continue
            cf = {}; fr = self._frames(t, drop=True); self._place_arm(cf, side, self._arm_at(side, t, fr, False), fr["chest"]); H = self._grip(cf, side)
            d = H[:3, :3].T @ (vec(*v["aim"])*np.array([1, self.rig.kl, 1])-H[:3, 3]); d = d/max(1e-6, np.linalg.norm(d))
            ex = math.degrees(math.atan2(-d[1], -d[2])); last = self.num["prop"][i-1][1][0] if i else 30.0; ex += 360*round((last-ex)/360)      # the short way round from the last key
            self.num["prop"][i] = (t, np.array([ex, math.degrees(math.asin(max(-1, min(1, -d[0])))), float(v.get("roll", 0))]), e)
        for side in "RL":  # a hand that grips the prop needs the other arm first
            for t, d, e in self.num["arm"+side]:
                if d["mode"] == "hold":
                    d["j"] = self._hold_joint(side, d["at"], t)

    # ---- sampling
    def _warp(self, tr, t):
        """overlap: a lagging part follows late, but is home on the last pose"""
        L = self.lag.get(tr, 0)
        if not L: return t
        if self.loop: return (t-L) % self.length
        w = min(1, t/(3*abs(L)), (self.length-t)/(3*abs(L)))
        # only what does the hitting must be on time; the head and the free arm arrive a little later, which is what overlap is
        if tr in ("body", "hips", "prop") or tr == self.striker:
            for s in self.syncs: w = min(w, abs(t-s)/(3*abs(L)))
        w = max(0, w)
        return min(self.length, max(0, t-L*w*w*(3-2*w)))

    def _seg(self, ks, t):
        if t <= ks[0][0]: return 0, 0, 0.0
        for i in range(1, len(ks)):
            if t <= ks[i][0]+1e-9: return i-1, i, min(1.0, (t-ks[i-1][0])/(ks[i][0]-ks[i-1][0]))
        return len(ks)-1, len(ks)-1, 0.0

    def _slope(self, get, ks, i):
        """monotone (no surprise overshoot) tangent at key i, periodic for loops"""
        n = len(ks)
        if n < 2: return 0*get(ks[0], ks[0])
        def d(a, b, h): return get(a, b)/h
        if 0 < i < n-1: p, q = d(ks[i-1], ks[i], ks[i][0]-ks[i-1][0]), d(ks[i], ks[i+1], ks[i+1][0]-ks[i][0])
        elif self.loop and n > 2: p, q = d(ks[-2], ks[-1], ks[-1][0]-ks[-2][0]), d(ks[0], ks[1], ks[1][0]-ks[0][0])
        else: return 0*get(ks[0], ks[1])
        with np.errstate(divide="ignore", invalid="ignore"):
            h = np.where(p*q > 0, 2*p*q/(p+q), 0.0)
        return np.nan_to_num(h)

    def _vecs(self, ks, t):
        if not ks: return None
        a, b, x = self._seg(ks, t)
        if a == b: return ks[a][1]
        A, B, e = ks[a][1], ks[b][1], ks[b][2]
        if e != "auto": return A+(B-A)*EASES[e](x)
        h = ks[b][0]-ks[a][0]; g = lambda u, v: v[1]-u[1]
        m0, m1 = self._slope(g, ks, a)*h, self._slope(g, ks, b)*h
        x2, x3 = x*x, x*x*x
        return A*(2*x3-3*x2+1)+m0*(x3-2*x2+x)+B*(3*x2-2*x3)+m1*(x3-x2)

    def _quats(self, ks, t):
        a, b, x = self._seg(ks, t)
        if a == b: return ks[a][1]
        g = lambda u, v: q_log(q_mul(q_conj(u[1]), v[1])); phi = g(ks[a], ks[b]); e = ks[b][2]
        if e != "auto": return q_mul(ks[a][1], q_exp(phi*EASES[e](x)))
        h = ks[b][0]-ks[a][0]
        m0, m1 = self._slope(g, ks, a)*h, self._slope(g, ks, b)*h
        m1 = m1+0.5*np.cross(phi, m1)
        x2, x3 = x*x, x*x*x
        return q_mul(ks[a][1], q_exp(m0*(x3-2*x2+x)+phi*(3*x2-2*x3)+m1*(x3-x2)))

    # ---- body
    def _frames(self, t, drop=False, lag=False):
        w = (lambda tr: self._warp(tr, t)) if lag else (lambda tr: t)
        b = self._vecs(self.num["body"], w("body")); h = self._vecs(self.num["hips"], w("body") if "hips" not in self.lag else w("hips"))
        hd = self._vecs(self.num["head"], w("head")); fol = float(self._vecs(self.follow, w("head"))[0])
        B = body_rot(*b[3:]); H = body_rot(*h)
        out = dict(b=b, B=B)
        off = vec(b[0], b[1], b[2])
        if self.rig.kind == "R6":
            out["pelvis"] = np.array([0, 2.0, 0])+off
            out["chest"] = tf(B, out["pelvis"]+B @ np.array([0, 1., 0]))
            out["hip_cf"] = tf(H, out["pelvis"]+H @ np.array([0, 1., 0]))   # legs hang from hips that turn less than the shoulders
            neck, up = np.array([0, 1., 0]), 0.5
        else:
            J = self.rig.joints; c1 = J["LowerTorso"]["c1"][:3, 3]; root = J["LowerTorso"]["c0"][:3, 3]
            out["pelvis"] = np.array([0, self.rig.root_y, 0])+root+off
            lt = tf(H, out["pelvis"]-H @ c1); out["hip_cf"] = lt
            w0, w1 = J["UpperTorso"]["c0"][:3, 3], J["UpperTorso"]["c1"][:3, 3]
            out["chest"] = tf(B, lt[:3, :3] @ w0+lt[:3, 3]-B @ w1)
            neck, up = J["Head"]["c0"][:3, 3], -J["Head"]["c1"][:3, 3][1]
        Hd = body_rot(*hd)
        rel = q_from_m(B.T @ Hd); v = q_log(rel)*(1-fol); a = np.linalg.norm(v)
        lim = 82*D
        if a > lim: v = v/a*(lim+(a-lim)*0.15)     # a neck does not turn past the shoulder
        R = B @ m_from_q(q_exp(v)); p = out["chest"][:3, :3] @ neck+out["chest"][:3, 3]
        out["head"] = tf(R, p+R @ np.array([0, up, 0]))
        if drop and self.auto_drop:
            d = self._needed_drop(t, out)-(self._needed_lift(t, out) if self.r6 else 0) if self._drop is None else float(np.interp(t, *self._drop))
            if d:
                for k in ("chest", "hip_cf", "head"): out[k][1, 3] -= d
                out["pelvis"] = out["pelvis"]-np.array([0, d, 0]); out["drop"] = d
        return out

    def _hip_point(self, side, hip_cf):
        s = 1 if side == "R" else -1
        if self.rig.kind == "R6": l = np.array([s*0.5, -1., 0])
        else: l = self.rig.joints["RightUpperLeg" if side == "R" else "LeftUpperLeg"]["c0"][:3, 3]
        return hip_cf[:3, :3] @ l+hip_cf[:3, 3]

    def _leg_lengths(self):
        if self.rig.kind == "R6": return 2.0, 0.0, 0.0
        J = self.rig.joints
        a = abs(J["RightUpperLeg"]["c1"][1, 3])+abs(J["RightLowerLeg"]["c0"][1, 3])
        b = abs(J["RightLowerLeg"]["c1"][1, 3])+abs(J["RightFoot"]["c0"][1, 3])
        return a, b, self.rig.parts["RightFoot"][1]/2+J["RightFoot"]["c1"][1, 3]

    def _foot_at(self, side, t):
        """world foot target if the leg is in foot mode at t, else None"""
        ks = self.num["leg"+side]; t = self._warp("leg"+side, t); a, b, x = self._seg(ks, t)
        A, B = ks[a][1], ks[b][1]
        if A["mode"] != "foot" or B["mode"] != "foot": return None
        f = np.array(self._vecs([(k[0], k[1].get("foot", np.zeros(5)), k[2]) for k in ks], t)) if all(k[1]["mode"] == "foot" for k in ks) \
            else A["foot"]+(B["foot"]-A["foot"])*(EASES.get(ks[b][2], EASES["inout"])(x))
        if a != b:
            still = np.allclose(A["foot"][[0, 2]], B["foot"][[0, 2]], atol=1e-6)
            if still: f[0], f[2] = A["foot"][0], A["foot"][2]
            dist = math.hypot(*(B["foot"][[0, 2]]-A["foot"][[0, 2]]))
            if dist > 0.15 and not B["slide"] and max(A["foot"][1], B["foot"][1]) < 0.05:
                p = min(1, max(0, math.hypot(f[0]-A["foot"][0], f[2]-A["foot"][2])/dist))
                f[1] += min(0.6, max(0.12, 0.28*dist))*math.sin(math.pi*p)
        return f

    def _ankle(self, side, f):
        """R15 foot CFrame and ankle position; rolls over the toe or the heel, so the contact point stays put"""
        s = 1 if side == "R" else -1
        R = ry(-s*f[3]) @ rx(-f[4]); size = self.rig.parts["RightFoot"]
        edge = np.array([0, -size[1]/2, -size[2]/2 if f[4] > 0 else size[2]/2])
        base = vec(f[0], f[1], f[2])+np.array([0, size[1]/2, 0])
        c = base+ry(-s*f[3]) @ edge-R @ edge
        cf = tf(R, c); c1 = self.rig.joints["RightFoot"]["c1"][:3, 3]
        return cf, R @ np.array([0, c1[1], 0])+c

    def _stance(self):
        """R6 has no knees: when the body sinks, a block leg would be pushed up into the torso. Professionals open the stance instead.
        Every planted foot goes as far out as a straight leg needs at that height; a foot that stays, stays in one place"""
        if self._wide or self.spec.get("kind") in ("walk", "run"): return
        self._wide = True
        for side in "RL":
            ks = self.num["leg"+side]; i = 0; new = list(ks)
            while i < len(ks):
                if ks[i][1]["mode"] != "foot" or ks[i][1]["foot"][1] > 0.05: i += 1; continue
                j = i
                while j+1 < len(ks) and ks[j+1][1]["mode"] == "foot" and np.allclose(ks[j+1][1]["foot"][[0, 2]], ks[i][1]["foot"][[0, 2]], atol=1e-6) and ks[j+1][1]["foot"][1] <= 0.05: j += 1
                f = ks[i][1]["foot"]; out = []
                for k in range(i, j+1):
                    hip = self._hip_point(side, self._frames(min(ks[k][0], self.length))["hip_cf"]); d = np.array([f[0]-hip[0], f[2]+hip[2]]); h = np.linalg.norm(d); v = hip[1]-0.16*min(1.0, max(0.0, 2.0-hip[1])/0.25)      # a body that hardly sinks keeps the feet where they were asked for
                    want = math.sqrt(max(0.0, 1.97**2-v*v)) if v < 1.97 else 0.0; u = d+np.array([0.12 if side == "R" else -0.12, 0.25*np.sign(f[2] or 1)]); out.append(u/max(1e-6, np.linalg.norm(u))*min(0.9, max(0.0, want-h)))
                m = np.mean(out, 0)*0.5+max(out, key=np.linalg.norm)*0.5
                if np.linalg.norm(m) > 0.03:
                    for k in range(i, j+1): g = ks[k][1]["foot"].copy(); g[0] += m[0]; g[2] += m[1]; new[k] = (ks[k][0], {**ks[k][1], "foot": g}, *ks[k][2:])
                i = j+1
            self.num["leg"+side] = new

    def _needed_lift(self, t, fr):
        """R6: how far the body must come up so that no standing leg is pushed into the torso, without tearing the other one off"""
        up, room = 0.0, 9.0
        for side in "RL":
            f = self._foot_at(side, t)
            if f is None: continue
            hip = self._hip_point(side, fr["hip_cf"]); h = math.hypot(hip[0]-f[0], hip[2]+f[2]); w = 1-min(1, max(0, (f[1]-0.05)/0.3)); v = hip[1]-0.5*min(1, h/2)
            up = max(up, w*(math.sqrt(max(0.05, 1.92**2-h*h))-v)); room = min(room, math.sqrt(max(0.05, 2.35**2-h*h))-v if f[1] < 0.3 else 9)
        return min(max(0.0, up), max(0.0, room, 0.7*up), 0.8)*(0.35 if self.spec.get("kind") in ("walk", "run") else 1)      # a walk needs its bounce

    def _needed_drop(self, t, fr):
        need = 0.0
        for side in "RL":
            f = self._foot_at(side, t)
            if f is None or f[1] > 0.6: continue
            hip = self._hip_point(side, fr["hip_cf"]); a, b, ank = self._leg_lengths()
            if self.rig.kind == "R6": tgt, L = vec(*f[:3]), 2.12
            else: tgt, L = self._ankle(side, self._auto_heel(side, f, fr))[1], (a+b)*0.992
            w = 1-max(0, (f[1]-0.2)/0.4) if f[1] > 0.2 else 1
            h = math.hypot(hip[0]-tgt[0], hip[2]-tgt[2]); v = hip[1]-tgt[1]
            allow = math.sqrt(max(0.05, L*L-h*h))
            d = (v-allow)*w; soft = 0.03
            need = max(need, soft*math.log(1+math.exp(min(60, d/soft))))
        need = need if need > 0.004 else need*need/0.004
        cap = 0.55 if self.rig.kind == "R6" else 0.8
        return cap*math.tanh(need/cap)

    def _auto_heel(self, side, f, fr):
        """a trailing foot rolls onto its toes when the hip leaves it behind"""
        hip = self._hip_point(side, fr["hip_cf"]); a, b, _ = self._leg_lengths(); L = (a+b)*0.985; f = np.array(f, float)
        over = np.linalg.norm(hip-self._ankle(side, f)[1])-L
        if over <= 0 or f[1] > 0.3 or f[4] < 0: return f
        left = -hip[2]-f[2]; k = min(1.0, max(0.0, left/0.4)); lo, hi = f[4], 62.0*k*k*(3-2*k)      # only the foot that is left behind, blending in
        if hi <= lo: return f
        for _ in range(12):
            f[4] = (lo+hi)/2
            if np.linalg.norm(hip-self._ankle(side, f)[1]) > L: lo = f[4]
            else: hi = f[4]
        return f

    # ---- limbs. joint values: R15 (quat, bend, end)  R6 (quat, reach)
    def _hand_world(self, side, v, fr):
        h = vec(*v["hand"]); sp = v.get("space", "chest")
        if sp == "world": return h
        if sp == "chest" and self.rig.ka != 1.0:       # same arm shape on longer or shorter arms
            s = 1 if side == "R" else -1; h = self._shoulder(side)+(h-np.array([s*0.9716, 0.5975, 0]))*self.rig.ka
        if sp == "chest": return fr["chest"][:3, :3] @ h+fr["chest"][:3, 3]
        raise SpecError("arm 'space' is chest (from the torso centre, turns with it) or world (from the floor under the character)")

    def _aim(self, side, v, fr):
        """straighten the arm at a point in the world (from the floor under the character): strikes, pointing, pushing"""
        c = fr["chest"]; d = c[:3, :3].T @ (vec(*v["aim"])-c[:3, 3])-self._shoulder(side)
        d = d+np.array([0, -0.12, 0])
        sw, ra = dir_to_swing_raise(side, d)
        out = {k: x for k, x in v.items() if k != "aim"}; out.update(swing=sw, **{"raise": ra}); out.setdefault("elbow", 6)
        out["_aim"] = True; return out

    def _shoulder(self, side):
        s = 1 if side == "R" else -1
        if self.r6: return np.array([s*1.0, 0.5, 0])
        return self.rig.joints[("Right" if side == "R" else "Left")+"UpperArm"]["c0"][:3, 3]

    def _arm_points(self, side, R, elbow, wrist=0):
        """R15 elbow and palm in chest space"""
        n = "Right" if side == "R" else "Left"; J = self.arm.joints
        u1, e0 = J[n+"UpperArm"]["c1"][:3, 3], J[n+"LowerArm"]["c0"][:3, 3]
        e1, w0, w1 = J[n+"LowerArm"]["c1"][:3, 3], J[n+"Hand"]["c0"][:3, 3], J[n+"Hand"]["c1"][:3, 3]
        S = self._shoulder(side); E = S+R @ (e0-u1); L = R @ rx(elbow)
        W = E+L @ (w0-e1); return E, W+L @ wrist_m(wrist) @ (-w1)

    def _arm_joint(self, side, v, fr, world=None, warm=None, pole=None):
        g = lambda k: float(v.get(k, 0))
        if world is None: return q_from_m(limb_rot(side, g("swing"), g("raise"), g("twist"))), g("elbow"), wrist_of(v, side), self._lead(g("elbow"), v)
        tgt = fr["chest"][:3, :3].T @ (world-fr["chest"][:3, 3]); S = self._shoulder(side); s = 1 if side == "R" else -1
        out = float(v.get("elbow_out", 0.35)); wr = wrist_of(v, side)
        dist = np.linalg.norm(tgt-S); reach = self.arm.arm_full*1.008; near = pole is not None
        if dist > reach: tgt = S+(tgt-S)*reach/dist; dist = reach
        lo = abs(self.arm.arm_up-self.arm.arm_low*0.72)+0.28   # a folded arm cannot bring the fist into its own shoulder
        if dist < lo and not near: tgt = S+(tgt-S)/max(dist, 1e-3)*lo if dist > 0.05 else S+np.array([0, 0, -lo]); dist = lo
        # which way the elbow points, as a direction square to the arm: works for bent and straight arms alike
        u = (tgt-S)/max(1e-6, np.linalg.norm(tgt-S)); ed = pole-(S+tgt)/2 if near else np.array([s*out, -1+abs(out)*0.4, 0.25])
        if self.r6 and not near: ed = ed+np.array([0, 0, 1.5*max(0.0, -float(u[1]))])      # the lower the hand, the more the elbow points back
        ed = ed-u*(ed @ u); ln = np.linalg.norm(ed)
        if self.r6: return self._arm_exact(side, tgt-S, u, ed, ln, None if near else warm, wr, {"_aim": True, **v})
        ed = ed/ln if ln > 1e-4 else np.array([0, 0, 1.]); side_ = np.cross(u, ed)
        def res(p):
            R = limb_rot(side, *p[:3]); E, H = self._arm_points(side, R, p[3], wr); z = R[:, 2]
            return np.concatenate([(H-tgt)*10, [1.0*(z @ side_), 0.5*max(0, 0.25-z @ ed), 0.5*max(0, 2-p[3]), 0.5*max(0, p[3]-145),
                                    0.03*max(0, p[2]-110), 0.03*max(0, -100-p[2]), 0.03*max(0, -70-p[0]), 0.02*max(0, p[0]-190), 0.03*max(0, -48-p[1])]])
        sw, ra = dir_to_swing_raise(side, tgt-S); bend = 2*math.degrees(math.acos(min(1, max(0.05, dist/(self.arm.arm_up+self.arm.arm_low)))))
        starts = [warm] if warm is not None else [(sw-bend/2, ra, 0, bend), (sw-bend/2, ra+20, 40, bend), (sw-bend/2, ra-20, -40, bend)]
        best = None
        for p in starts:
            p = np.array(p, float); lam = 1.0; r = res(p); c = r @ r
            for _ in range(40):
                J = np.stack([(res(p+dv)-r)/0.05 for dv in np.eye(4)*0.05], 1)
                step = np.linalg.solve(J.T @ J+lam*1e-3*np.eye(4), -J.T @ r); step = np.clip(step, -20, 20); step[3] = min(max(p[3]+step[3], 0), 148)-p[3]
                r2 = res(p+step); c2 = r2 @ r2
                if c2 < c:
                    done = c-c2 < 1e-9; p, r, c, lam = p+step, r2, c2, lam*0.5
                    if done: break
                else:
                    lam *= 4
                    if lam > 1e8: break
            if best is None or c < best[0]: best = (c, p)
        p = best[1]; self._warm = p
        return q_from_m(limb_rot(side, *p[:3])), float(max(0, p[3])), wr, self._lead(max(0, p[3]), {"_aim": True, **v})

    def _arm_exact(self, side, d, u, ed, ln, last, wr, v):
        """R6: the hidden arm solved in one step. d: shoulder -> palm, ed: where the elbow points, last: where it pointed a frame ago. No search, so nothing can flip between two answers"""
        n = "Right" if side == "R" else "Left"; J = self.arm.joints; a = J[n+"LowerArm"]["c0"][:3, 3]-J[n+"UpperArm"]["c1"][:3, 3]; b = J[n+"Hand"]["c0"][:3, 3]-J[n+"LowerArm"]["c1"][:3, 3]-wrist_m(wr) @ J[n+"Hand"]["c1"][:3, 3]
        if last is not None and ln < 0.4: m = last-u*(last @ u); ed = ed+m*(0.4-ln); ln = np.linalg.norm(ed)      # the elbow direction is weak where the arm points along it: stay with the frame before
        ed = ed/ln if ln > 1e-4 else np.array([0, 0, 1.]); la, lb = math.hypot(a[1], a[2]), math.hypot(b[1], b[2]); x = a[0]+b[0]
        c = (float(d @ d)-x*x-la*la-lb*lb)/(2*la*lb); k = math.degrees(math.acos(max(-1, min(1, c)))-math.atan2(a[1]*b[2]-a[2]*b[1], a[1]*b[1]+a[2]*b[2])); k = min(148.0, max(0.0, k))
        w = a+rx(k) @ b; w = w/np.linalg.norm(w); ax = np.cross(w, u); sn = np.linalg.norm(ax); an = math.atan2(sn, float(w @ u)); ax = ax/sn if sn > 1e-6 else np.array([1., 0, 0]); R = m_from_q(q_exp(ax*an/1.0))
        z = R[:, 2]-u*(R[:, 2] @ u); R = m_from_q(q_exp(u*math.atan2(float(u @ np.cross(z, ed)), float(z @ ed)))) @ R; self._warm = ed; return q_from_m(R), k, wr, self._lead(k, v)

    def _lead(self, bend, v):
        """R6: how far the fist end of the block goes past the fist of the hidden arm. A bent arm sits on the forearm, a bit in front;
        a loose straight arm goes back to its shoulder; a strike shoots out of it"""
        if "_grip" in v: return -0.16
        x = min(1.0, max(0.0, bend/45)); x = x*x*(3-2*x); a = 0.1 if v.get("_aim") else -0.26; return a+(0.18-a)*x+float(v.get("reach", 0))

    def _leg_fk(self, side, v):
        g = lambda k: float(v.get(k, 0)); R = limb_rot(side, g("swing"), g("raise"), g("twist"))
        if self.rig.kind == "R15": return q_from_m(R), g("knee"), g("ankle")
        kn = g("knee")
        if not kn: return q_from_m(R), g("reach")
        d = R @ (np.array([0, -1., 0])+rx(-kn) @ np.array([0, -1., 0])); n = np.linalg.norm(d)
        sw, ra = dir_to_swing_raise(side, d)
        return q_from_m(limb_rot(side, sw, ra, g("twist"))), max(-0.2, (n-2)*0.3)+g("reach")

    def _leg_ik(self, side, f, fr):
        s = 1 if side == "R" else -1; hc = fr["hip_cf"]; hip = self._hip_point(side, hc); HR = hc[:3, :3]
        if self.rig.kind == "R6":
            u = f[1]; h = math.hypot(hip[0]-f[0], hip[2]+f[2])
            if u > 0: u = max(0.0, min(u, hip[1]-math.sqrt(max(0.05, 1.86**2-h*h))))      # no knee to lift it with: the foot stays lower instead
            tgt = vec(f[0], u, f[2]); d = hip-tgt; n = np.linalg.norm(d); y = d/n
            fwd = ry(-s*f[3]) @ np.array([0, 0, 1.]); x = np.cross(y, fwd); x /= np.linalg.norm(x); z = np.cross(x, y)
            R = np.stack([x, y, z], 1)
            low = 0.5*(abs(R[1, 0])+abs(R[1, 2]))            # a tilted block stands on its edge
            tgt = tgt+np.array([0, max(0, low-0.05), 0]); n = np.linalg.norm(hip-tgt)
            y = (hip-tgt)/n; x = np.cross(y, fwd); x /= np.linalg.norm(x); R = np.stack([x, y, np.cross(x, y)], 1)
            return q_from_m(HR.T @ R), n-2
        a, b, _ = self._leg_lengths(); foot, ank = self._ankle(side, self._auto_heel(side, f, fr))
        d = ank-hip; n = min(np.linalg.norm(d), (a+b)*0.9995); u = d/np.linalg.norm(d)
        toe = ry(-s*f[3]) @ np.array([0, 0, -1.]); front = HR @ np.array([0, 0, -1.])
        pole = toe*0.6+front*0.6+np.array([s*0.12, 0, 0])
        k = pole-u*(pole @ u); k /= max(1e-6, np.linalg.norm(k))
        ca = min(1, max(-1, (a*a+n*n-b*b)/(2*a*n))); knee = hip+u*(a*ca)+k*(a*math.sqrt(1-ca*ca)); ank2 = hip+u*n
        def frame(top, bot):
            y = (top-bot)/np.linalg.norm(top-bot); z = -(k-y*(k @ y)); z /= np.linalg.norm(z); return np.stack([np.cross(y, z), y, z], 1)
        U, L = frame(hip, knee), frame(knee, ank2)
        kb = math.degrees(math.atan2((U.T @ L)[1, 2], (U.T @ L)[1, 1]))
        ar = q_from_m(L.T @ foot[:3, :3])
        return q_from_m(HR.T @ U), kb, ar

    def _blend(self, ks, t, side, limb):
        """joint-space blend: natural arcs for free limbs"""
        if self.r6 and limb == "leg":
            q = self._quats([(k[0], k[1]["j"][0], k[2]) for k in ks], t)
            return q, float(self._vecs([(k[0], np.array([k[1]["j"][1]]), k[2]) for k in ks], t)[0])
        q = self._quats([(k[0], k[1]["j"][0], k[2]) for k in ks], t)
        b = float(self._vecs([(k[0], np.array([k[1]["j"][1]]), k[2]) for k in ks], t)[0]); ld = (float(self._vecs([(k[0], np.array([k[1]["j"][3]]), k[2]) for k in ks], t)[0]),) if limb == "arm" else ()
        if limb == "leg" or any(isinstance(k[1]["j"][2], np.ndarray) for k in ks):
            end = [k[1]["j"][2] if isinstance(k[1]["j"][2], np.ndarray) else q_from_m(rx(k[1]["j"][2])) for k in ks]
            return (q, b, self._quats([(k[0], e, k[2]) for k, e in zip(ks, end)], t))+ld
        return (q, b, float(self._vecs([(k[0], np.array([k[1]["j"][2]]), k[2]) for k in ks], t)[0]))+ld

    # ---- placing parts
    def _place_arm(self, cf, side, j, chest):
        n = "Right" if side == "R" else "Left"; R = chest[:3, :3] @ m_from_q(j[0])
        S = chest[:3, :3] @ self._shoulder(side)+chest[:3, 3]
        J = self.arm.joints; c = lambda p, w: J[n+p][w][:3, 3]; g = self.gh+n
        up = tf(R, S-R @ c("UpperArm", "c1")); cf[g+"UpperArm"] = up
        E = R @ c("LowerArm", "c0")+up[:3, 3]; L = R @ rx(j[1]); lo = tf(L, E-L @ c("LowerArm", "c1")); cf[g+"LowerArm"] = lo
        W = L @ c("Hand", "c0")+lo[:3, 3]; H = L @ wrist_m(j[2]); cf[g+"Hand"] = tf(H, W-H @ c("Hand", "c1"))
        if self.r6: cf[n+" Arm"] = tf(L, W+L @ np.array([0, 1-0.29-j[3], 0]))      # the block lies on the forearm, its end at the fist

    def _palm(self, cf, side):
        if not self.r6: return effector(self.rig, cf, "hand"+side)
        H = cf["__"+("Right" if side == "R" else "Left")+"Hand"]; return H[:3, 3]-H[:3, 1]*0.16

    def _grip(self, cf, side):
        """the frame a weapon sits in: the palm; on R6 the end of the block, turned like the hidden hand"""
        n = "Right" if side == "R" else "Left"
        if not self.r6: H = cf[n+"Hand"]; return tf(H[:3, :3], H[:3, 3]+H[:3, :3] @ np.array([0, -0.12, 0]))
        A = cf[n+" Arm"]; return tf(cf["__"+n+"Hand"][:3, :3], A[:3, 3]-A[:3, 1])

    def _place_leg(self, cf, side, j, hip_cf):
        n = "Right" if side == "R" else "Left"; R = hip_cf[:3, :3] @ m_from_q(j[0]); hip = self._hip_point(side, hip_cf)
        if self.rig.kind == "R6":
            cf[n+" Leg"] = tf(R, hip+R @ np.array([0, -1-j[1], 0])); return
        J = self.rig.joints; c = lambda p, w: J[n+p][w][:3, 3]
        up = tf(R, hip-R @ c("UpperLeg", "c1")); cf[n+"UpperLeg"] = up
        K = R @ c("LowerLeg", "c0")+up[:3, 3]; L = R @ rx(-j[1]); lo = tf(L, K-L @ c("LowerLeg", "c1")); cf[n+"LowerLeg"] = lo
        A = L @ c("Foot", "c0")+lo[:3, 3]; q = j[2] if isinstance(j[2], np.ndarray) else q_from_m(rx(j[2]))
        F = L @ m_from_q(q); cf[n+"Foot"] = tf(F, A-F @ c("Foot", "c1"))

    def _prop_cf(self, cf, t):
        side = (self.prop or {}).get("hand", "R"); n = "Right" if side == "R" else "Left"
        p = self._vecs(self.num["prop"], self._warp("prop", t)) if self.num["prop"] else np.zeros(3)
        R = rx(-p[0]) @ ry(p[1]) @ rz(p[2])     # at rest the blade points forward from a hanging hand, like a Roblox tool
        return self._grip(cf, side) @ tf(R)

    def _hold_joint(self, side, at, t, lag=False):
        other = "L" if side == "R" else "R"; fr = self._frames(t, drop=True, lag=lag); cf = {}
        self._place_arm(cf, other, self._arm_at(other, t, fr, lag), fr["chest"])
        P = self._prop_cf(cf, t); world = P[:3, :3] @ np.array([0, 0, -at])+P[:3, 3]
        if not lag: return self._arm_joint(side, {"elbow_out": 0.5, "_grip": 1}, fr, world)
        j = self._arm_joint(side, {"elbow_out": 0.5, "_grip": 1}, fr, world, self._last.get(("hold", side))); self._last[("hold", side)] = self._warm; return j      # from the last frame on, so the elbow never flips over

    def _arm_at(self, side, t, fr, lag=True):
        ks = self.num["arm"+side]; tt = self._warp("arm"+side, t) if lag else t; a, b, x = self._seg(ks, tt)
        A, B = ks[a][1], ks[b][1]
        if A["mode"] == "hold" and B["mode"] == "hold": return self._hold_joint(side, A["at"]+(B["at"]-A["at"])*x, t, lag)
        if A["mode"] == "pin" and B["mode"] == "pin":
            w = A["target"] if a == b else A["target"]+(B["target"]-A["target"])*EASES.get(ks[b][2], EASES["inout"])(x)
            return self._arm_joint(side, B["v"], fr, w)
        if self._path.get(side): return self._arm_path(side, ks, tt, fr)
        return self._blend(ks, tt, side, "arm")

    def _arm_path(self, side, ks, t, fr):
        """the fist travels along a smooth path seen from the shoulder and goes round the chest, the elbow follows"""
        S = self._shoulder(side); s = 1 if side == "R" else -1; hs = self.rig.parts["Torso" if self.r6 else "UpperTorso"]/2
        p = self._vecs([(k[0], k[1]["palm"], k[2]) for k in ks], t); out = float(self._vecs([(k[0], np.array([float(k[1]["v"].get("elbow_out", 0.35))]), k[2]) for k in ks], t)[0])
        ends = [wrist_of(k[1]["v"], side) for k in ks]
        wr = self._quats([(k[0], q_from_m(wrist_m(e)), k[2]) for k, e in zip(ks, ends)], t) if any(isinstance(e, np.ndarray) for e in ends) else float(self._vecs([(k[0], np.array([e]), k[2]) for k, e in zip(ks, ends)], t)[0])
        full = self.arm.arm_full; bend = lambda k: np.array([math.acos(min(1.0, np.linalg.norm(k[1]["palm"]-S)/full))])
        th = float(self._vecs([(k[0], bend(k), k[2]) for k in ks], t)[0]); d = p-S; n = np.linalg.norm(d)
        if n > 1e-3: p = S+d/n*full*math.cos(max(0.0, th))     # open the elbow evenly instead of letting it snap straight at the end
        q = p.copy(); half = hs+np.array([0.12, 0.05, 0.32])
        if abs(q[0]) < half[0] and abs(q[1]) < half[1]+0.2 and abs(q[2]) < half[2]:
            k = min(1.0, (half[0]-s*q[0])/0.5) if s*q[0] > 0 else 1.0; q[2] += (-half[2]-q[2])*k if q[2] < 0.25 else 0; p = q
        world = fr["chest"][:3, :3] @ p+fr["chest"][:3, 3]
        more = float(self._vecs([(k[0], np.array([float(k[1]["v"].get("reach", 0))]), k[2]) for k in ks], t)[0]); j = self._arm_joint(side, {"elbow_out": out, "_w": wr, "reach": more}, fr, world, self._last.get(side)); self._last[side] = self._warm; return j

    def sample(self, t):
        """world CFrame of every part at time t"""
        t = min(max(t, 0), self.length); fr = self._frames(t, drop=True, lag=True); cf = {self.rig.root: tf(None, (0, self.rig.root_y, 0))}
        if self.rig.kind == "R6": cf["Torso"] = fr["chest"]
        else: cf["LowerTorso"], cf["UpperTorso"] = fr["hip_cf"], fr["chest"]
        cf["Head"] = fr["head"]
        for side in "RL":
            self._place_arm(cf, side, self._arm_at(side, t, fr), fr["chest"])
            f = self._foot_at(side, t)
            j = self._leg_ik(side, f, fr) if f is not None else self._blend(self.num["leg"+side], self._warp("leg"+side, t), side, "leg")
            self._place_leg(cf, side, j, fr["hip_cf"])
        if self.prop: cf["__prop"] = self._prop_cf(cf, t)
        return cf

    def planted(self, side, t):
        ks = self.num["leg"+side]; a, b, _ = self._seg(ks, self._warp("leg"+side, t)); A, B = ks[a][1], ks[b][1]
        return A["mode"] == B["mode"] == "foot" and np.allclose(A["foot"][[0, 2]], B["foot"][[0, 2]], atol=1e-6) and max(A["foot"][1], B["foot"][1]) < 0.02

    def bake(self):
        n = max(1, int(round(self.length*FPS))); times = [self.length*i/n for i in range(n+1)]
        if self.r6: self._stance()
        self._even_drop(times)
        for side in "RL":      # the joints of a planted foot, now that the body's final height is known: a leg that lets go of the ground starts from where it stood
            for t, d, e in self.num["leg"+side]:
                if d["mode"] == "foot": d["j"] = self._leg_ik(side, d["foot"], self._frames(min(t, self.length), drop=True, lag=True))
        self._last = {("hold", k[4:]) if k.startswith("hold") else k: np.array(v, float) for k, v in (self.spec.get("after") or {}).get("elbows", {}).items()}; frames = [self.sample(t) for t in times]; self._last = {}
        clear = self.spec.get("auto_clear", True)
        if clear and not self.r6: self._clear(frames); self._elbows(frames)
        self._floor(frames)
        if self.r6:
            if clear: self._solid(frames)
            self._arms_up(frames)
        return times, frames

    def _even_drop(self, times):
        """the body sinks when a foot could not reach: as one soft dip over a few frames, never as a jerk in a single one"""
        self._drop = None
        if not self.auto_drop: return
        d = np.array([[self._frames(t, drop=True, lag=True).get("drop", 0.0)] for t in times])
        if np.abs(d).max() < 1e-3: return
        self._drop = (np.array(times), (np.maximum(self._smooth(np.maximum(d, 0), 4), 0)-np.maximum(self._smooth(np.maximum(-d, 0), 6), 0))[:, 0])

    # ---- clean-up on the baked frames, so any body shape works without retouching the spec
    def _smooth(self, x, r):
        """widen each push in time, then round it off: the correction eases in and out"""
        n = len(x); idx = np.arange(-r, r+1); w = np.exp(-(idx/(r/2))**2); w /= w.sum()
        at = (lambda i: i % (n-1)) if self.loop and n > 1 else (lambda i: min(n-1, max(0, i)))
        wide = np.stack([max((x[at(i+k)]*(1-abs(k)/(r+1)*0.5) for k in range(-r//2, r//2+1)), key=np.linalg.norm) for i in range(n)])
        return np.stack([sum(w[k+r]*wide[at(i+k)] for k in idx) for i in range(n)])

    def _push(self, frames, side):
        """how far the hand and forearm have to move to be outside the chest and the head, frame by frame (chest space)"""
        rig, r6 = self.rig, self.rig.kind == "R6"; chest = "Torso" if r6 else "UpperTorso"; n = "Right" if side == "R" else "Left"; s = 1 if side == "R" else -1
        both = np.zeros((2, len(frames), 3))             # two ways out: forwards or sideways
        for i, cf in enumerate(frames):
            C = cf[chest]; h = effector(rig, cf, "hand"+side); axis = cf[n+(" Arm" if r6 else "LowerArm")][:3, 1]
            for box, half in ((chest, rig.parts[chest]/2+np.array([0.05, 0.05, 0.10])), ("Head", np.array([0.62, 0.62, 0.62]))):
                M = cf[box]
                for a in (0.0, 0.45):
                    q = M[:3, :3].T @ (h+axis*a-M[:3, 3]); d = half-np.abs(q)
                    if (d <= 0).any(): continue
                    front = np.array([0, 0, -(d[2] if q[2] < 0 else half[2]+q[2])]); out = np.array([s*(half[0]-s*q[0]), 0, 0])
                    for way, v in ((0, front), (1, out)):
                        if np.linalg.norm(v) > np.linalg.norm(both[way, i]): both[way, i] = C[:3, :3].T @ (M[:3, :3] @ v)
        push = self._one_way(both)
        return push

    def _clear(self, frames):
        """hands and forearms are pushed out of the chest and the head"""
        rig, r6 = self.rig, self.rig.kind == "R6"; chest = "Torso" if r6 else "UpperTorso"; fr0 = None
        for side in "RL":
            if any(k[1]["mode"] in ("hold", "pin") for k in self.num["arm"+side]) or (self.prop and self.prop.get("hand", "R") == side): continue
            n = "Right" if side == "R" else "Left"; s = 1 if side == "R" else -1
            for _ in range(3):
                push = self._push(frames, side)
                if np.abs(push).max() < 0.02: break
                off = self._smooth(push, getattr(self, "clear_r", 4))
                for i, cf in enumerate(frames):
                    if np.linalg.norm(off[i]) < 1e-3: continue
                    C = cf[chest]; fr = dict(chest=C)
                    # the palm (what the solver aims) moves by the push; the wrist keeps its bend, and a push of zero changes nothing
                    g = self.gh+n; warm = self._arm_params(side, cf, C); wr = q_from_m(cf[g+"LowerArm"][:3, :3].T @ cf[g+"Hand"][:3, :3])
                    el, palm = self._arm_points(side, C[:3, :3].T @ cf[g+"UpperArm"][:3, :3], warm[3], wr)
                    j = self._arm_joint(side, {"_w": wr}, fr, C[:3, :3] @ (palm+off[i])+C[:3, 3], warm, el+off[i]*0.5)
                    if r6: L = cf[g+"LowerArm"]; J = self.arm.joints; W = L[:3, :3] @ J[n+"Hand"]["c0"][:3, 3]+L[:3, 3]; j = j[:3]+(0.71-float((cf[n+" Arm"][:3, 3]-W) @ L[:3, 1]),)
                    self._place_arm(cf, side, j, C)

    def _elbows(self, frames, most=80, ok=.14):
        """R15: a forearm that sits inside the chest or the head swings out around the line shoulder - wrist: the hand stays where the pose wants it, the elbow leaves the ribs"""
        n = len(frames); P, J = self.rig.parts, self.rig.joints; g = lambda p: (np.stack([f[p][:3, :3] for f in frames]), np.stack([f[p][:3, 3] for f in frames])); A = np.radians(np.arange(-most, most+1, 8.0)); m = len(A)
        body = [(q, *g(q), P[q]/2, ok) for q, ok in (("UpperTorso", ok), ("LowerTorso", ok), ("Head", ok-.1))]
        for side, w in (("R", "Right"), ("L", "Left")):
            U, u, L, l, H, h = *g(w+"UpperArm"), *g(w+"LowerArm"), *g(w+"Hand"); held = bool(self.prop) and (self.prop.get("hand", "R") == side or any(k[1]["mode"] == "hold" for k in self.num["arm"+side]))
            C, c = body[0][1:3]; S = c+C @ J[w+"UpperArm"]["c0"][:3, 3]; W = l+L @ J[w+"Hand"]["c0"][:3, 3]; ax = W-S; ax /= np.linalg.norm(ax, axis=1, keepdims=True).clip(1e-6)
            K = np.zeros((n, 3, 3)); K[:, 0, 1], K[:, 0, 2], K[:, 1, 0], K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -ax[:, 2], ax[:, 1], ax[:, 2], -ax[:, 0], -ax[:, 1], ax[:, 0]
            turn = lambda a: np.eye(3)+np.sin(a)[..., None, None]*K+(1-np.cos(a))[..., None, None]*(K @ K); cost = np.zeros((n, m))
            for j, a in enumerate(A):
                Q = turn(np.full(n, a)); L2, l2, U2, u2 = Q @ L, S+np.einsum("tij,tj->ti", Q, l-S), Q @ U, S+np.einsum("tij,tj->ti", Q, u-S)
                for q, R, x, hb, ok in body:
                    cost[:, j] += np.maximum(0, box_depth(L2, l2, P[w+"LowerArm"]/2, R, x, hb)-ok)
                    if not held: cost[:, j] += np.maximum(0, box_depth(Q @ H, S+np.einsum("tij,tj->ti", Q, h-S), P[w+"Hand"]/2, R, x, hb)-ok)
                    if q == "Head": cost[:, j] += np.maximum(0, box_depth(U2, u2, P[w+"UpperArm"]/2, R, x, hb)-.2)
            if cost[:, m//2].max() < .05: continue
            cost = 6*cost+.35*(A/1.4)**2; step = 1.2*((A[:, None]-A[None])/.14)**2*.3; T = np.arange(n) if not self.loop else np.arange(3*n-2) % (n-1); D = cost[T[0]]; back = []
            for t in T[1:]: q = D[None]+step; b = q.argmin(1); back.append(b); D = q[np.arange(m), b]+cost[t]
            j = int(D.argmin()); way = [j]
            for b in back[::-1]: j = int(b[j]); way.append(j)
            a = A[np.array(way[::-1])]; k = np.exp(-(np.arange(-6, 7)/3.2)**2); a = np.convolve(np.pad(a, 6, mode="edge"), k/k.sum(), "valid"); a = a[n-1:2*n-1] if self.loop else a
            Q = turn(a)
            for i, f in enumerate(frames):
                f[w+"UpperArm"] = tf(Q[i] @ U[i], S[i]+Q[i] @ (u[i]-S[i])); f[w+"LowerArm"] = tf(Q[i] @ L[i], S[i]+Q[i] @ (l[i]-S[i]))
                if not held: f[w+"Hand"] = tf(Q[i] @ H[i], S[i]+Q[i] @ (h[i]-S[i]))

    def _solid(self, frames):
        """R6: the whole block arm stays outside the head, the torso, the legs and the other arm. A free arm moves out; an arm that holds a weapon turns around its grip"""
        n = len(frames); P = self.rig.parts; g = lambda p: (np.stack([f[p][:3, :3] for f in frames]), np.stack([f[p][:3, 3] for f in frames])); s_ = np.linspace(-.5, .5, 9)
        C, c0 = g("Torso"); half = np.array([.5, 1., .5]); body = {"Head": (*g("Head"), np.maximum(P["Head"]/2-.5, 0), P["Head"]/2, .04), "Torso": (C, c0, np.maximum(P["Torso"]/2-.5, 0), P["Torso"]/2, .08)}
        for q in ("Right Leg", "Left Leg"): body[q] = (*g(q), np.array([0, .5, 0]), half, .2)
        arm = {}
        for side in "RL": R, x = g(("Right" if side == "R" else "Left")+" Arm"); held = bool(self.prop) and (self.prop.get("hand", "R") == side or any(k[1]["mode"] == "hold" for k in self.num["arm"+side])); arm[side] = [R.copy(), x.copy(), held]
        both = arm["R"][2] and arm["L"][2]
        def away(side, x, y, RA):
            sg = 1 if side == "R" else -1; tot = np.zeros((n, 3)); O = dict(body); o = "L" if side == "R" else "R"
            O["other"] = (arm[o][0], arm[o][1], np.array([0, .5, 0]), half, .35 if both else .12)
            for k, (R, c, e, hb, ok) in O.items():
                deep = np.maximum(0, box_depth(RA, x, half, R, c, hb)-ok)
                if deep.max() < .01: continue
                pts = x[:, None]+y[:, None]*s_[None, :, None]; q = np.einsum("tji,tkj->tki", R, pts-c[:, None]); d = q-np.clip(q, -e, e); L = np.linalg.norm(d, axis=2); pen = np.maximum(1e-3, 1.35-L); w = deep
                bias = np.einsum("tij,j->ti", C, np.array([sg*.45, 0, -.12])); v = np.einsum("tij,tkj->tki", R, d)+bias[:, None]*np.clip(1-L/.5, 0, 1)[..., None]; v /= np.linalg.norm(v, axis=2, keepdims=True).clip(1e-6)
                u = (v*pen[..., None]**4).sum(1); u /= np.linalg.norm(u, axis=1, keepdims=True).clip(1e-9)
                if both: u = .25*u+np.einsum("tij,j->ti", C, np.array([sg, -.3, -.4] if k == "Torso" else [sg*.4, .8, -.45])); u /= np.linalg.norm(u, axis=1, keepdims=True)      # two hands on one weapon: the elbows open to the sides, over the head
                tot += u*w[:, None]*(.5 if k == "other" else 1)
            low = np.maximum(0, np.abs(RA[:, 1, :]) @ half-x[:, 1]); tot[:, 1] += low*(1.4 if arm[side][2] else 0)      # and an armed hand stays above the ground
            return tot
        for turn in range(3):
            small = True
            for side in "RL":
                R, x, held = arm[side]; y = R[:, :, 1].copy(); z = x.copy(); Y = y.copy(); tip = x-y; RA = R.copy()
                def turned(Y):
                    Q = R.copy()
                    for i in range(n):
                        a = np.cross(y[i], Y[i]); l = np.linalg.norm(a)
                        if l > 1e-6: Q[i] = m_from_q(q_exp(a/l*math.atan2(l, y[i] @ Y[i]))) @ R[i]
                    return Q
                for _ in range(12):
                    v = away(side, z, Y, RA)
                    if np.abs(v).max() < .01: break
                    z = z+v*.7
                    if held: Y = z-tip; Y /= np.linalg.norm(Y, axis=1, keepdims=True); z = tip+Y; RA = turned(Y)
                off = np.einsum("tji,tj->ti", C, z-x)                         # in chest space, so that the correction travels with the body
                if np.abs(off).max() < .02: continue
                small = False; off = np.einsum("tij,tj->ti", C, self._smooth(off, 5)); cap = np.linalg.norm(off, axis=1, keepdims=True); off = off*np.minimum(1, (1.7 if held else 1.1)/cap.clip(1e-6))
                if held:
                    Y = x+off-tip; Y /= np.linalg.norm(Y, axis=1, keepdims=True); arm[side][0] = R = turned(Y); arm[side][1] = tip+R[:, :, 1]
                else: arm[side][1] = x+off
            if small: break
        for side, q in (("R", "Right Arm"), ("L", "Left Arm")):
            for i, f in enumerate(frames): f[q] = tf(arm[side][0][i], arm[side][1][i])

    def _one_way(self, both):
        """each touch leaves the body in one direction from start to end, the shorter one overall: no flicker"""
        size = np.linalg.norm(both, axis=2); hit = size.max(0) > 1e-6; push = np.zeros_like(both[0]); n = len(hit); i = 0
        while i < n:
            if not hit[i]: i += 1; continue
            j = i
            while j+1 < n and hit[j+1:j+9].any(): j += 1
            push[i:j+1] = both[int(size[1, i:j+1].sum() < size[0, i:j+1].sum()*0.8), i:j+1]; i = j+1
        return push

    def _arm_params(self, side, cf, C):
        n = "Right" if side == "R" else "Left"; s = 1 if side == "R" else -1; n = self.gh+n; R = C[:3, :3].T @ cf[n+"UpperArm"][:3, :3]
        # R = rx(swing) rz(s*raise) ry(s*twist)
        ra = math.degrees(math.asin(max(-1, min(1, s*-R[0, 1])))); sw = math.degrees(math.atan2(R[2, 1], R[1, 1])); tw = math.degrees(math.atan2(s*R[0, 2], R[0, 0]))
        L = cf[n+"UpperArm"][:3, :3].T @ cf[n+"LowerArm"][:3, :3]; return sw, ra, tw, math.degrees(math.atan2(L[2, 1], L[1, 1]))

    def _arms_up(self, frames):
        """R6: a block arm is longer than the forearm it stands for. Where it would go into the ground it slides back along itself"""
        for n in ("Right Arm", "Left Arm"):
            if self.prop and self.prop.get("hand", "R") == n[0]: continue
            h = self.rig.parts[n]/2; need = []
            for cf in frames:
                M = cf[n]; y = M[1, 3]-sum(abs(M[1, k])*h[k] for k in range(3)); need.append([min(0.7, max(0.0, -y)/max(0.35, M[1, 1])) if M[1, 1] > 0 else 0.0])
            need = np.array(need)
            if need.max() < 0.02: continue
            for cf, d in zip(frames, np.maximum(self._smooth(need, 3), need)): cf[n] = cf[n].copy(); cf[n][:3, 3] += cf[n][:3, 1]*d[0]

    def _floor(self, frames):
        """nothing of the legs goes under the ground: the whole body rides up by the missing bit"""
        rig = self.rig; legs = [p for p in rig.parts if ("Leg" in p or "Foot" in p)]; low = []
        for cf in frames:
            y = min(cf[p][1, 3]-sum(abs(cf[p][1, k])*rig.parts[p][k]/2 for k in range(3)) for p in legs); low.append([max(0.0, -y-0.03)])
        low = np.array(low)
        if low.max() < 1e-3: return
        lift = self._smooth(low, 3)
        for cf, l in zip(frames, lift):
            for p in cf:
                if p != rig.root: cf[p] = cf[p].copy(); cf[p][1, 3] += l[0]


def effector(rig, cf, which):
    """tip position used for arcs and speed: handR, handL, footR, footL, head, prop"""
    if which == "prop" and "__prop" in cf:
        L = cf.get("__len", 3.5); return cf["__prop"][:3, 3]+cf["__prop"][:3, :3] @ np.array([0, 0, -L])
    if which == "head": return cf["Head"][:3, 3]
    side = "Right" if which[-1] == "R" else "Left"
    if rig.kind == "R6": p = side+(" Arm" if which.startswith("hand") else " Leg"); off = -1.0
    else: p = side+("Hand" if which.startswith("hand") else "Foot"); off = -rig.parts[p][1]/2
    return cf[p][:3, 3]+cf[p][:3, :3] @ np.array([0, off, 0])
