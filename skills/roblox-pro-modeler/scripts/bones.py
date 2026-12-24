"""A skeleton inside a model, so that its skin bends and it can move: monsters, animals, people, a new body for the player.
A model without bones is a statue. Every creature and every person needs them; houses, weapons and rocks do not.

sk = m.bones("man")                                   # plan: man (stands on two legs like a person), beast (four legs, or two legs with tail or wings), bird (flies), pet (small, hops)
sk.bone("Hips", at, tip, None, r)                     # joint, far end, parent, how thick the body is round it. The whole tree, in the units of the drawing
sk.both("UpperArm", at, tip, "Chest", r)              # RightUpperArm (x > 0) and LeftUpperArm. parent "*UpperArm" = the one of the same side
sk.chain("Tail", points, "Hips", r)                   # Tail1 Tail2 …, also necks, tentacles, wings
sk.bind("Head", "head", "horn*")                      # pieces that must not bend. The rest finds its place alone: big skins bend, small things (teeth, fur, plates) stick to the skin below them
Names of a man: Hips Spine Chest Neck Head Jaw, both UpperArm LowerArm Hand Thumb1-2 Finger11-13 … Finger41-43, both UpperLeg LowerLeg Foot Toes.
Names of a beast: Hips Spine Chest Neck1.. Head Jaw Tail1.., both UpperLeg LowerLeg Foot, both UpperArm LowerArm Hand, both Wing1..3.
Then:  m.moves()  -> every clip of its plan.   bones.strip(m, "walk").save(...)  shows it.   bones.check(m) says what bends badly."""
import fnmatch, json, math, os, base64
import numpy as np
from shapes import _a
import render

HERE = os.path.dirname(os.path.abspath(__file__)); FPS = 20
def rx(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return _a([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return _a([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return _a([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def e(x=0, y=0, z=0):
    """a turn in degrees. x: + swings a hanging limb forward and a body backward, y: + looks to its left, z: + leans to its left"""
    return ry(y) @ rx(x) @ rz(z)
def arc(a, b):
    """the shortest turn that brings direction a to direction b"""
    a, b = _a(a) / np.linalg.norm(a), _a(b) / np.linalg.norm(b); v = np.cross(a, b); c = a @ b
    if c < -.9999: return rx(180)
    K = _a([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / (1 + c)
def quat(M):
    """w x y z"""
    t = np.trace(M); q = _a([1 + t, 1 + 2 * M[0, 0] - t, 1 + 2 * M[1, 1] - t, 1 + 2 * M[2, 2] - t]); i = int(q.argmax()); r = math.sqrt(max(q[i], 1e-12)) / 2; k = .25 / r
    a, b, c = (M[2, 1] - M[1, 2]) * k, (M[0, 2] - M[2, 0]) * k, (M[1, 0] - M[0, 1]) * k; d, f, g = (M[0, 1] + M[1, 0]) * k, (M[0, 2] + M[2, 0]) * k, (M[1, 2] + M[2, 1]) * k
    return _a([[r, a, b, c], [a, r, d, f], [b, d, r, g], [c, f, g, r]][i])
def mat(q): w, x, y, z = _a(q) / np.linalg.norm(q); return _a([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
def mid(A, B, t): a, b = quat(A), quat(B); b = b if a @ b >= 0 else -b; return mat(a * (1 - t) + b * t)


class Skeleton:
    def __init__(s, plan): s.plan, s.b, s.bound, s.bends, s.opt = plan, {}, [], [], {}
    def bone(s, name, at, tip, parent=None, r=.3):
        if parent is not None and parent not in s.b: raise ValueError(f"bone '{name}' hangs on '{parent}', which is not there yet: parents first")
        s.b[name] = dict(at=_a(at), tip=_a(tip), parent=parent, r=float(r)); return name
    def both(s, name, at, tip, parent, r=.3, left=None):
        """the right one as given, the left one mirrored; left=(at, tip) when the pose is not the same on both sides"""
        f = _a([-1, 1, 1]); l = left or (_a(at) * f, _a(tip) * f)
        for side, (a, t) in (("Right", (at, tip)), ("Left", l)): s.bone(side + name, a, t, parent.replace("*", side) if parent else None, r)
    def chain(s, name, points, parent, r=.3):
        r = np.broadcast_to(_a(r), (len(points),)) if np.ndim(r) else [r] * len(points)
        for i in range(len(points) - 1): parent = s.bone(f"{name}{i + 1}", points[i], points[i + 1], parent, r[i])
        return parent
    def bind(s, bone, *pieces):
        assert bone in s.b, f"no bone '{bone}'"; [s.bound.append((q, bone)) for q in pieces]; return s
    def bend(s, *pieces): s.bends += pieces; return s                                                  # these pieces bend, although they are small (a cape, a rope, a mane in one piece)
    def moved(s, d): [q.update(at=q["at"] + d, tip=q["tip"] + d) for q in s.b.values()]
    def scaled(s, k): [q.update(at=q["at"] * k, tip=q["tip"] * k, r=q["r"] * k) for q in s.b.values()]
    names = property(lambda s: list(s.b))
    def len(s, n): return float(np.linalg.norm(s.b[n]["tip"] - s.b[n]["at"]))
    def has(s, *n): return all(q in s.b for q in n)

    # ---- which bone pulls which point
    def near(s, V):
        """n x bones: how much each bone pulls each point. Close bones win; only relatives may share a point, so that legs and fingers never stick together"""
        N = s.names; D = np.empty((len(V), len(N)))
        for j, n in enumerate(N): q = s.b[n]; d = q["tip"] - q["at"]; t = np.clip((V - q["at"]) @ d / max(d @ d, 1e-9), 0, 1); D[:, j] = np.linalg.norm(V - q["at"] - t[:, None] * d, axis=1) / q["r"]
        kin = np.eye(len(N), dtype=bool)
        for j, n in enumerate(N):
            if s.b[n]["parent"]: i = N.index(s.b[n]["parent"]); kin[i, j] = kin[j, i] = True
        own = [j for j, n in enumerate(N) if any(k in n for k in s.opt.get("own", ()))]; D[:, own] = 1e3    # these bones move only what was bound to them
        W = np.exp(-5.0 * (D - D.min(1, keepdims=True))) * kin[D.argmin(1)]; return W / W.sum(1, keepdims=True)

    # ---- posing
    def pose(s, R=None, move=(0, 0, 0)):
        """R: {bone: 3x3 turn against its parent}. -> {bone: (turn in the world, joint in the world)}"""
        R = R or {}; o = {}
        for n, q in s.b.items():
            if q["parent"] is None: G, P = np.eye(3), q["at"] + _a(move)
            else: G, P = o[q["parent"]][0], o[q["parent"]][1] + o[q["parent"]][0] @ (q["at"] - s.b[q["parent"]]["at"])
            o[n] = (G @ R[n] if n in R else G, P)
        return o


def _weld(V): return np.unique(np.round(V, 4), axis=0, return_inverse=True)[1].reshape(-1)
def _isles(F, n):
    """a number for every connected body"""
    g = np.arange(n)
    while True:
        m = g[F].min(1); h = g.copy()
        for k in range(3): np.minimum.at(h, F[:, k], m)
        h = h[h]
        if (h == g).all(): return g
        g = h
def weights(m):
    """for each part of a finished model: (bone numbers n x 4, their pull n x 4)"""
    if getattr(m, "_pull", None): return m._pull
    sk = m.skeleton; N = sk.names; big = float(max(m.size)); P = []; anchor_V, anchor_W = [], []
    for p in m.parts:
        V = p["V"]; g = np.zeros(len(V), int); g[p["F"].ravel()] = np.repeat(p["group"], 3); names = [p["pieces"][i] for i in range(len(p["pieces"]))]; w = _weld(V); U = np.zeros((w.max() + 1, 3)); U[w] = V; Fw = w[p["F"]]; W = sk.near(U); E = np.vstack([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]])
        for _ in range(5):                                                                            # neighbours agree: soft folds, no steps
            S = W.copy(); c = np.ones(len(U)); np.add.at(S, E[:, 0], W[E[:, 1]]); np.add.at(S, E[:, 1], W[E[:, 0]]); np.add.at(c, E[:, 0], 1); np.add.at(c, E[:, 1], 1); W = S / c[:, None]
        W = W[w]; isle = _isles(p["F"], len(V)) if False else _isles(Fw, len(U))[w]; todo = []; sure = np.zeros(len(V), bool)
        for i, n in enumerate(names):
            I = np.flatnonzero(g == i)
            if not len(I): continue
            b = next((b for q, b in sk.bound if fnmatch.fnmatch(n, q)), None)
            if b: W[I] = 0; W[I, N.index(b)] = 1; sure[I] = True; continue
            soft = any(fnmatch.fnmatch(n, q) for q in sk.bends)
            for k in np.unique(isle[I]):
                J = I[isle[I] == k]
                if soft or np.ptp(V[J], axis=0).max() > .30 * big: sure[J] = True
                else: todo.append(J)
        anchor_V.append(V[sure]); anchor_W.append(W[sure]); P.append([V, W, todo])
    A, B = np.vstack(anchor_V), np.vstack(anchor_W)
    for V, W, todo in P:                                                                               # small things ride on the nearest point of the skin
        for J in todo:
            if not len(A): break
            K = J[:: max(1, len(J) // 24)]; lo, hi = V[J].min(0), V[J].max(0); pad = .12 * big; c = np.flatnonzero(((A > lo - pad) & (A < hi + pad)).all(1)); c = c if len(c) else np.arange(len(A)); d = np.linalg.norm(V[K][:, None] - A[c][None], axis=2); i, j = np.unravel_index(d.argmin(), d.shape)
            W[J] = B[c[j]] if d[i, j] < .035 * big else sk.near(V[K][[i]])[0]                         # no skin near: the bone that passes there
    out = []
    for V, W, _ in P: i = np.argsort(-W, axis=1)[:, :4]; w = np.take_along_axis(W, i, 1); w[w < .02] = 0; out.append((i, w / w.sum(1, keepdims=True)))
    m._pull = out; return out
def skinned(m, clip=None, t=0.0, pose=None):
    """the model in a moment of a clip, as items for render.picture"""
    sk = m.skeleton; pose = pose or at(sk, clip, t); G = np.stack([pose[n][0] for n in sk.names]); T = np.stack([pose[n][1] - pose[n][0] @ sk.b[n]["at"] for n in sk.names]); out = []
    for p, (i, w) in zip(m.parts, weights(m)):
        M = np.einsum("nk,nkab->nab", w, G[i]); d = np.einsum("nk,nka->na", w, T[i]); V = np.einsum("nab,nb->na", M, p["V"]) + d; N = np.einsum("fcab,fcb->fca", M[p["F"]], p["N"]); N /= np.linalg.norm(N, axis=2, keepdims=True).clip(1e-9); out.append(render.Item(V, p["F"], N, p["uv"], p["maps"], clear=p["clear"], rough=.1 if p["clear"] else .5))
    return sorted(out, key=lambda q: q.clear)


# ==================================================================================== clips
def clip(name, frames, sk, loop=False, speed=0.0, hits=(), fps=FPS, sounds=()):
    """frames: [(turns {bone: 3x3}, move of the hips)], fps a second"""
    q = {n: np.stack([quat(R.get(n, np.eye(3))) for R, _ in frames]) for n in sk.names if any(n in R for R, _ in frames)}
    for n, a in q.items():
        for i in range(1, len(a)):
            if a[i] @ a[i - 1] < 0: a[i] *= -1
    q = {n: a for n, a in q.items() if np.abs(a - _a([1, 0, 0, 0])).max() > 1e-4}; return dict(name=name, fps=fps, n=len(frames), loop=loop, speed=float(speed), hits=[float(h) for h in hits], rot=q, move=np.stack([_a(mv) for _, mv in frames]))
def at(sk, c, t):
    """the pose of a clip at second t"""
    if c is None: return sk.pose()
    f = t * c["fps"]; n = c["n"]; f = f % (n - 1) if c["loop"] else min(max(f, 0), n - 1); i = min(int(f), n - 1); j = min(i + 1, n - 1); k = f - i; return sk.pose({b: mat(q[i] * (1 - k) + q[j] * k) for b, q in c["rot"].items()}, c["move"][i] * (1 - k) + c["move"][j] * k)
def length(c): return (c["n"] - 1) / c["fps"]
def _ease(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def track(t, *keys):
    """keys (second, value …) -> the value at t, soft at every key"""
    T = [k[0] for k in keys]; V = [_a(k[1]) if np.ndim(k[1]) else float(k[1]) for k in keys]
    if t <= T[0]: return V[0]
    for a, b, x, y in zip(T, T[1:], V, V[1:]):
        if t <= b: k = float(_ease((t - a) / (b - a))); return x * (1 - k) + y * k
    return V[-1]


# ---------------------------------------------------------------- man: learned from people, through roblox-pro-animator
PARTS = "LowerTorso UpperTorso Head RightUpperArm RightLowerArm RightHand LeftUpperArm LeftLowerArm LeftHand RightUpperLeg RightLowerLeg RightFoot LeftUpperLeg LeftLowerLeg LeftFoot".split()
_book = {}
def book(path=None):
    """the moves of people: assets/moves.json, or a file that the animator wrote (roanim.py moves clip.json -o my.moves.json)"""
    path = path or os.path.join(HERE, "..", "assets", "moves.json")
    if path not in _book:
        import zlib
        d = json.load(open(path, encoding="utf-8")); o = {}
        for k, c in d["clips"].items(): raw = np.frombuffer(zlib.decompress(base64.b64decode(c["data"])), "<i2").reshape(c["n"], -1).astype(float); o[k] = dict(c, q=raw[:, :60].reshape(-1, 15, 4) / 32767, p=raw[:, 60:63] / 4096, low=raw[:, 63] / 4096, name=k)
        _book[path] = o
    return _book[path]
def _soles(sk):
    """points under the feet, for standing on the ground"""
    o = {}
    for n in ("RightFoot", "LeftFoot"):
        if n in sk.b: q = sk.b[n]; z = q["tip"] - q["at"]; o[n] = _a([[q["at"][0], 0, q["at"][2] - .35 * z[2]], [q["tip"][0], 0, q["tip"][2] + .12 * z[2]]])
    return o
def person(sk, src, name=None, fingers=None):
    """one move of the book on this skeleton, whatever its limbs are like. sk.opt: arms_out (degrees away from the body), sink, hold=("Right",) hands that stay closed"""
    o = sk.opt; out_ = o.get("arms_out", 8); frames = []; C = {}
    for side, s in (("Right", 1), ("Left", -1)):
        for n in ("UpperArm", "LowerArm", "Hand"):
            if side + n in sk.b:
                q = sk.b[side + n]; k = {"UpperArm": 1, "LowerArm": .25, "Hand": .1}[n] * out_; C[side + n] = arc(q["tip"] - q["at"], [s * math.sin(math.radians(k)), -math.cos(math.radians(k)), 0])
        for n in ("UpperLeg", "LowerLeg"): q = sk.b[side + n]; d = q["tip"] - q["at"]; C[side + n] = rx(-math.degrees(math.atan2(-d[2], -d[1])))
    calm = o.get("calm", 1) if src["name"].split("/")[-1] in ("walk", "run") else 1; soles = _soles(sk); leg = abs(sk.b["RightUpperLeg"]["at"][1]) / 2.0; toe = {}
    for f in range(src["n"]):
        G = {p: mat(src["q"][f, i]) for i, p in enumerate(PARTS)}; W = {"Hips": G["LowerTorso"], "Spine": mid(G["LowerTorso"], G["UpperTorso"], .5), "Chest": G["UpperTorso"], "Neck": mid(G["UpperTorso"], G["Head"], .5), "Head": G["Head"]}
        if calm < 1: G.update({p: mid(np.eye(3), G[p], calm) for p in PARTS if "Leg" not in p and "Foot" not in p})                    # a wide body turns its chest less
        for side in ("Right", "Left"):
            for n in ("UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg"):
                if side + n in sk.b: W[side + n] = G[side + n] @ C.get(side + n, np.eye(3))
            W[side + "Foot"] = G[side + "Foot"]; tip = (G[side + "Foot"] @ _a([0, 0, -1]))[1]
            if side + "Toes" in sk.b: W[side + "Toes"] = G[side + "Foot"] @ rx(np.clip(math.degrees(math.asin(np.clip(-tip, -1, 1))), 0, 40))        # the toes stay flat when the heel comes up
        R = {n: (W[sk.b[n]["parent"]].T if sk.b[n]["parent"] else np.eye(3)) @ M for n, M in W.items() if n in sk.b}
        for side in ("Right", "Left"):
            shut = 1.0 if side in o.get("hold", ()) else (fingers(f / (src["n"] - 1), side) if fingers else .34); curl(sk, R, side, shut)
        P = sk.pose(R); low = min(((P[n][0] @ (S - sk.b[n]["at"]).T).T + P[n][1])[:, 1].min() for n, S in soles.items()); mv = _a([src["p"][f, 0], 0, src["p"][f, 2]]) * leg; mv[1] = src["low"][f] * leg - low - o.get("sink", 0); frames.append((R, mv))
    if src["loop"]: frames[-1] = frames[0]
    slow = float(np.clip(leg ** .36, .8, 1.6)); return clip(name or src["name"], frames, sk, src["loop"], src["speed"] * leg / slow, [h * slow for h in src["hits"]], src["fps"] / slow)    # what is large moves slower
def fit(sk):
    """what RigKit.wear needs to lay the moves of a live avatar on this body: straightening turns, feet, fingers"""
    C = {}
    for side, s in (("Right", 1), ("Left", -1)):
        for n, k in (("UpperArm", 1), ("LowerArm", .25), ("Hand", .1)):
            if side + n in sk.b: q = sk.b[side + n]; k *= sk.opt.get("arms_out", 8); C[side + n] = arc(q["tip"] - q["at"], [s * math.sin(math.radians(k)), -math.cos(math.radians(k)), 0])
        for n in ("UpperLeg", "LowerLeg"): d = sk.b[side + n]["tip"] - sk.b[side + n]["at"]; C[side + n] = rx(-math.degrees(math.atan2(-d[2], -d[1])))
    H = {}
    for n in sk.b:
        if "Finger" in n or "Thumb" in n: s = "Right" if n[0] == "R" else "Left"; H[n] = [[round(float(x), 4) for x in quat(curl(sk, {}, s, k).get(n, np.eye(3)))] for k in (.34, 1.0)]
    return dict(turn={n: [round(float(x), 4) for x in quat(M)] for n, M in C.items()}, soles={n: [[round(float(x), 3) for x in p - sk.b[n]["at"]] for p in P] for n, P in _soles(sk).items()}, hand=H)
def curl(sk, R, side, shut):
    """closes a hand: 0 flat, .3 at rest, 1 a fist. Fingers bend towards the palm, whichever way the hand was drawn"""
    h = side + "Hand"
    if h not in sk.b: return R
    H = sk.b[h]; along = H["tip"] - H["at"]; along = along / np.linalg.norm(along); s = 1 if side == "Right" else -1; palm = _a(sk.opt.get("palm", {}).get(side, [-s, 0, 0])); palm = palm - along * (palm @ along); palm /= max(np.linalg.norm(palm), 1e-9); ax = np.cross(along, palm)
    K = _a([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); T = lambda d: np.eye(3) + math.sin(math.radians(d)) * K + (1 - math.cos(math.radians(d))) * K @ K
    for n in sk.b:
        if n.startswith(side + "Finger"): j = int(n[-1]); R[n] = T(shut * (72, 88, 60)[min(j, 3) - 1])
        elif n.startswith(side + "Thumb"): d = sk.b[n]["tip"] - sk.b[n]["at"]; R[n] = mid(np.eye(3), arc(d, along * .55 + palm * .8), shut * .55)
    return R
def man(sk):
    B = book(); st = sk.opt.get("style", "hero"); hand = lambda *k: (lambda u, side: track(u, *k)); o = {}
    for n in ("idle", "walk", "run", "jump", "fall", "land", "sit_idle", "climb"):
        if f"{st}/{n}" in B: o[n] = person(sk, B[f"{st}/{n}"], n)
    G = {"claw": hand((0, .3), (.30, .05), (.42, .25), (.55, .5), (1, .3)), "roar": hand((0, .3), (.3, .10), (.75, .12), (1, .3)), "die": hand((0, .3), (.35, .9), (.8, .15), (1, .15))}
    for n in sk.opt.get("does", ("punch", "slam", "claw", "stomp", "kick", "roar", "hit", "stagger", "die")):
        if n in B: o[n] = person(sk, B[n], n, G.get(n) or (lambda u, side: 1.0) if n in ("claw", "roar", "die", "punch", "slam") else None)
    if "Jaw" in sk.b:
        for n, keys in dict(roar=((0, 0), (.22, 4), (.36, 34), (.70, 30), (.86, 2), (1, 0)), claw=((0, 0), (.25, 22), (.6, 14), (1, 0)), slam=((0, 0), (.3, 18), (.48, 30), (.8, 0), (1, 0)), hit=((0, 0), (.2, 20), (.7, 0), (1, 0)), die=((0, 0), (.2, 26), (.6, 12), (1, 14))).items():
            if n in o: c = o[n]; c["rot"]["Jaw"] = np.stack([quat(rx(-track(i / (c["n"] - 1), *keys))) for i in range(c["n"])])
    return o


# ---------------------------------------------------------------- beasts: worked out from the gaits of real animals, feet nailed to the ground
def _ik(u0, l0, D):
    """two bones in the side view: turns (degrees round x) of the upper and the lower one, so that the end lands on D (y, z from the upper joint). They bend the way they were drawn"""
    a, b = np.hypot(*u0[1:]), np.hypot(*l0[1:]); r = float(np.clip(np.hypot(*D), abs(a - b) * 1.02 + 1e-6, (a + b) * .999)); way = math.atan2(D[1], D[0]); s = np.sign(u0[1] * l0[2] - u0[2] * l0[1]) or 1; A = math.acos(np.clip((a * a + r * r - b * b) / (2 * a * r), -1, 1)); up = way - s * A; K = _a([math.cos(up) * a, math.sin(up) * a]); E = _a([math.cos(way) * r, math.sin(way) * r]) - K
    return math.degrees(up - math.atan2(u0[2], u0[1])), math.degrees(math.atan2(E[1], E[0]) - math.atan2(l0[2], l0[1]))
class _Beast:
    def __init__(s, sk):
        s.sk = sk; s.legs = [q for q in sk.opt.get("legs") or [(d + u, d + l, d + f) for u, l, f in (("UpperLeg", "LowerLeg", "Foot"), ("UpperArm", "LowerArm", "Hand")) for d in ("Left", "Right")] if sk.has(*q) and sk.b[q[2]]["tip"][1] < .28 * sk.b["Hips"]["at"][1] + .05]; s.h = float(sk.b["Hips"]["at"][1]); s.four = len(s.legs) > 2; s.neck = [n for n in sk.b if n.startswith("Neck")]; s.tail = [n for n in sk.b if n.startswith("Tail")]; s.arms = [d for d in ("Right", "Left") if sk.has(d + "UpperArm") and not any(q[0] == d + "UpperArm" for q in s.legs)]; s.wings = sk.has("RightWing1")
        s.home = {q: sk.b[q[2]]["tip"].copy() for q in s.legs}; pair = lambda q, k: sk.b[q[2].replace("Right", "#").replace("Left", "Right").replace("#", "Left")]["tip"][k]; [s.home[q].__setitem__(2, .5 * (s.home[q][2] + pair(q, 2)) + .12 * (s.home[q][2] - pair(q, 2))) for q in list(s.legs)]; s.heavy = float(np.clip((s.h / 4) ** .5, .6, 1.8)); W = [n for n in sk.b if n.startswith("RightWing")]; d = sk.b[W[-1]]["tip"] - sk.b[W[0]]["at"] if W else _a([1, 0, 0]); s.up = math.degrees(math.atan2(d[1], d[0])); s.reach = 1 + .3 * max(0, len(s.neck) - 1)                                   # big ones move slower, as in nature
    def frame(s, turns, move=(0, 0, 0), feet=None, free=()):
        """turns {bone: 3x3} for body, neck, tail, wings; feet {leg: (dx, dy, dz, pitch)} from where they stand; free: legs that hang loose"""
        sk = s.sk; R = dict(turns); P = sk.pose(R, move)
        for q in s.legs:
            if q in free: continue
            u, l, f = q; dx, dy, dz, pit = (feet or {}).get(q, (0, 0, 0, 0)); F = rx(-pit); ball = s.home[q] + _a([dx, dy, dz]); hock = ball - F @ (sk.b[f]["tip"] - sk.b[f]["at"]); D = hock - P[u][1]; a, b = _ik(sk.b[l]["at"] - sk.b[u]["at"], sk.b[f]["at"] - sk.b[l]["at"], D[1:]); side = (D[0] - (sk.b[f]["at"] - sk.b[u]["at"])[0]) / max(np.hypot(*D[1:]), 1e-6); Z = rz(np.clip(math.degrees(math.atan(side)), -25, 25)); Gp = P[sk.b[u]["parent"]][0]; Gu, Gl = Z @ rx(a), Z @ rx(b); R[u] = Gp.T @ Gu; R[l] = Gu.T @ Gl; R[f] = Gl.T @ F
        return R, _a(move)
    def body(s, t, breathe=1.0, nod=0, look=0, tail=0, wag=12, wave=1.0, lift=0, jaw=0, flap=None, fold=.0, neck_turn=0, roll=0):
        """the parts above the legs. t: 0..1 through a loop"""
        R = {}; w = 2 * math.pi * t
        if "Chest" in s.sk.b: R["Chest"] = e(math.sin(w) * 1.6 * breathe)
        for i, n in enumerate(s.neck): R[n] = e(nod / len(s.neck) + math.sin(w - .5 - .4 * i) * 1.8 * breathe, neck_turn / len(s.neck))
        if "Head" in s.sk.b: R["Head"] = e(-nod * .55 + math.sin(w - 1.4) * 2 * breathe + lift, look, roll)
        if "Jaw" in s.sk.b: R["Jaw"] = e(-jaw - (1 + math.sin(w)) * 1.5 * breathe)
        for i, n in enumerate(s.tail): R[n] = e(tail / len(s.tail) + math.sin(w * wave - .9 * i) * 2.5, math.sin(w * wave - .8 * i) * wag * (.55 + .3 * i))
        for n in s.sk.b:
            if n.endswith("Ear"): R[n] = e(-10 * max(0, math.sin(w * 3 + (2 if n[0] == "L" else 0)) - .85) * 6)
        for d, sd in (("Right", 1), ("Left", -1)):
            if s.wings: R.update(s.wing(d, sd, flap(t) if flap else (0, 0), fold, math.sin(w) * 3))
            if d in s.arms: R[d + "UpperArm"] = e(math.sin(w + (.4 if sd > 0 else 0)) * 4, 0, 0); R[d + "LowerArm"] = e(6 + math.sin(w - .6) * 6); R[d + "Hand"] = e(math.sin(w - 1.2) * 8); 
        return R
    def wing(s, d, sd, beat, fold, extra=0):
        """beat (shoulder, tip) degrees up; fold 0 spread .. 1 closed along the back"""
        k = s.sk.opt.get("fold", (62, -112, 74)); R = {d + "Wing1": ry(sd * -k[0] * fold) @ rz(sd * (beat[0] + extra))}
        if d + "Wing2" in s.sk.b: R[d + "Wing2"] = ry(sd * -k[1] * fold) @ rz(sd * beat[1])
        if d + "Wing3" in s.sk.b: R[d + "Wing3"] = ry(sd * -k[2] * fold) @ rz(sd * beat[1] * .8)
        return R
    def gait(s, name, T, duty, stride, lift, phase, bob=.03, sway=0, flex=0, nod=0, wag=10, tail=0, pitch=0, **k):
        """phase {leg number: 0..1}. stride: how far the ground runs under a foot while it stands"""
        n = max(9, int(round(T * FPS)) + 1); fr = []; S = stride * s.h
        for i in range(n):
            t = i / (n - 1); feet = {}; w = 2 * math.pi * t
            for j, q in enumerate(s.legs):
                p = (t + phase[j]) % 1
                if p < duty: u = p / duty; z, y, pit = S * (u - .5), 0, 22 * max(0, u - .72) / .28
                else: u = (p - duty) / (1 - duty); z = S * (.5 - _ease(u)); y = lift * s.h * math.sin(math.pi * min(1, u * 1.08)) ** 1.0; pit = 22 + 38 * math.sin(math.pi * min(u * 1.5, 1)) if u < .667 else 22 * (1 - (u - .667) / .333)
                feet[q] = (0, max(y, 0), z, pit)
            R = s.body(t, 1.0, nod + math.sin(2 * w if not flex else w) * (3 if not flex else 9), 0, tail, wag, 1.0, **k); f = math.sin(w + .6) * flex
            two = not s.four; roll = math.sin(w) * sway; R["Hips"] = e(pitch - f * .6, roll * (1.4 if two else .4), roll * .5); R["Spine"] = e(f * .9, -roll * .5 if two else 0) if "Spine" in s.sk.b else np.eye(3); R["Chest"] = R.get("Chest", np.eye(3)) @ e(f * .5 - (pitch if two else 0) * .4, -roll * (1.2 if two else .3), -roll * .3)
            fr.append(s.frame(R, (math.sin(w) * sway * .004 * s.h, (-.035 - bob * math.cos(2 * w + .5) if not flex else -.05 + bob * math.sin(w + 1.6)) * s.h, 0), feet))
        fr[-1] = fr[0]; return clip(name, fr, s.sk, True, S / (duty * T))
    def act(s, name, T, body, hits=(), feet=None, move=None, free=None):
        n = int(round(T * FPS)) + 1; fr = []
        for i in range(n): t = i / FPS; fr.append(s.frame(body(t), move(t) if move else (0, 0, 0), feet(t) if feet else None, free(t) if free else ()))
        return clip(name, fr, s.sk, False, 0, hits)
def beast(sk):
    s = _Beast(sk); h, k = s.h, s.heavy; o = {}; rest = .82 if s.wings else 0; two = not s.four; ph = [0, .5, .25, .75] if s.four else [0, .5]; free_all = tuple(s.legs); hop = [.0, .10, .48, .58] if s.four else [0, .5]
    n = int(3.2 * k * FPS) + 1; o["idle"] = clip("idle", [s.frame(s.body(i / (n - 1), 1.0, 0, 14 * math.sin(2 * math.pi * i / (n - 1)) ** 3, 0, 9, 1.0, fold=rest), (0, (-.02 + .012 * math.sin(2 * math.pi * i / (n - 1))) * h, 0)) for i in range(n)], sk, True)
    o["walk"] = s.gait("walk", (1.05 if s.four else 1.0) * k, .64, .62 if s.four else .55, .13, ph, .018, 4 if s.four else 5, wag=11, fold=rest); o["run"] = s.gait("run", .50 * k if s.four else .56 * k, .34 if s.four else .42, .85 if s.four else .72, .22, hop, .07, 0 if s.four else 5, 13 if s.four else 0, nod=-12, wag=6, tail=14, pitch=0 if s.four else -8, fold=rest)
    j = sk.has("Jaw"); H = .40 * k; T = 1.05 * k
    def bite(t): c = track(t, (0, 0), (.22 * k, 1), (H, 0), (T, 0)); g = track(t, (0, 0), (.24 * k, 0), (H - .05, 1), (H + .16, .9), (T, 0)); R = s.body(t / T, .3, (26 * c - 34 * g) * s.reach, 0, -20 * c + 18 * g, 5, 1, lift=(-8 * c + 14 * g) * (s.reach - 1), jaw=track(t, (0, 0), (.24 * k, 14), (H - .08, 44), (H, 2), (T, 0)) if j else 0, fold=rest); R["Hips"] = e(-7 * c + 5 * g); R["Spine"] = e(6 * c - 6 * g) if "Spine" in sk.b else np.eye(3); return R
    o["bite"] = s.act("bite", T, bite, (H,), move=lambda t: (0, track(t, (0, 0), (.22 * k, -.17), (H, -.05), (H + .15, -.08), (T, 0)) * h, track(t, (0, 0), (.22 * k, .20), (H, -.42), (H + .15, -.40), (T, 0)) * h))
    paw = next((q for q in s.legs if q[0] == "RightUpperArm"), None); Hc = .46 * k; Tc = 1.15 * k
    if paw or "Right" in s.arms:
        def swipe(t): c, g = track(t, (0, 0), (.28 * k, 1), (Hc, 0), (Tc, 0)), track(t, (0, 0), (.30 * k, 0), (Hc, 1), (Hc + .14, 1), (Tc, 0)); R = s.body(t / Tc, .3, 14 * c - 14 * g, 10 * c - 8 * g, 0, 6, 1, jaw=16 * max(c, g) if j else 0, fold=rest); R["Hips"] = e(8 * c - 4 * g, -8 * c + 12 * g, 4 * c - 5 * g); (R.update(Spine=e(10 * c - 6 * g, -10 * c + 14 * g)) if "Spine" in sk.b else None); (R.update(RightUpperArm=e(70 * c + 20 * g, 0, 40 * c - 30 * g), RightLowerArm=e(50 * c - 10 * g), RightHand=e(-30 * c + 20 * g)) if not paw else None); return R
        o["claw"] = s.act("claw", Tc, swipe, (Hc,), feet=(lambda t: {paw: (track(t, (0, 0), (.28 * k, .16), (Hc, -.10), (Hc + .16, -.16), (Tc, 0)) * h, track(t, (0, 0), (.28 * k, .62), (Hc, .20), (Hc + .16, .02), (Tc, 0)) * h, track(t, (0, 0), (.28 * k, -.35), (Hc, -.62), (Hc + .16, -.12), (Tc, 0)) * h, track(t, (0, 0), (.28 * k, 60), (Hc, -25), (Hc + .16, 0), (Tc, 0)))}) if paw else None, move=lambda t: (0, track(t, (0, 0), (.28 * k, -.05), (Hc, -.10), (Tc, 0)) * h, track(t, (0, 0), (.28 * k, .10), (Hc, -.16), (Tc, 0)) * h))
    Tr = 2.3 * k; roar = lambda t: (lambda c, g, sh: {**s.body(t / Tr, .4, -16 * c + 34 * g + sh, 0, 24 * g, 5, 2, lift=10 * g, jaw=(6 * c + 36 * g + sh) if j else 0, fold=rest * (1 - .85 * g)), "Hips": e(-3 * c + 7 * g), **({"Spine": e(5 * g)} if "Spine" in sk.b else {})})(track(t, (0, 0), (.4 * k, 1), (.75 * k, 0), (Tr, 0)), track(t, (0, 0), (.4 * k, 0), (.78 * k, 1), (1.7 * k, .92), (Tr, 0)), math.sin(t * 46) * 1.4 * track(t, (0, 0), (.7 * k, 0), (.9 * k, 1), (1.6 * k, 1), (1.9 * k, 0), (Tr, 0)))
    o["roar"] = s.act("roar", Tr, roar, (.8 * k,), move=lambda t: (0, track(t, (0, 0), (.4 * k, -.12), (.8 * k, .02), (1.7 * k, .01), (Tr, 0)) * h, track(t, (0, 0), (.4 * k, .06), (.8 * k, -.04), (Tr, 0)) * h))
    Th = .55 * k; o["hit"] = s.act("hit", Th, lambda t: (lambda c: {**s.body(t / Th, .2, 26 * c, 16 * c, -10 * c, 4, 1, jaw=18 * c if j else 0, roll=9 * c, fold=rest * (1 - .3 * c)), "Hips": e(6 * c, 5 * c, 5 * c)})(track(t, (0, 0), (.09, 1), (.2 * k, .7), (Th, 0))), move=lambda t: (0, track(t, (0, 0), (.09, -.07), (Th, 0)) * h, track(t, (0, 0), (.09, .16), (.2 * k, .14), (Th, 0)) * h))
    Td = 1.7 * k; thick = max(sk.b[n]["r"] for n in ("Hips", "Chest", "Spine") if n in sk.b)
    def dead(t):
        if s.wings: return flat(s, track(t, (0, 0), (.25 * k, 1), (.7 * k, .4), (Td, 0)), track(t, (0, 0), (.35 * k, 0), (.95 * k, 1.05), (1.1 * k, .96), (1.25 * k, 1), (Td, 1)), j)
        c, g = track(t, (0, 0), (.25 * k, 1), (.7 * k, .6), (Td, .4)), track(t, (0, 0), (.35 * k, 0), (.95 * k, 1.04), (1.1 * k, .97), (1.25 * k, 1), (Td, 1)); R = s.body(0, 0, 30 * c - 12 * g, 0, -14 * g, 0, 0, jaw=22 * c if j else 0, roll=8 * g, fold=rest * (1 - .5 * g)); R["Hips"] = e(4 * c, 0, 84 * g)
        for i, q in enumerate(s.legs): fr = 1 if "Arm" in q[0] else -1; R[q[0]] = e((16 + 9 * (i % 2)) * fr * g + 10 * c, 0, (8 if q[0][0] == "R" else -3) * g); R[q[1]] = e(-26 * g * fr - 14 * c * fr); R[q[2]] = e(-24 * g)
        return R
    o["die"] = s.act("die", Td, dead, move=lambda t: (track(t, (0, 0), (.35 * k, 0), (.95 * k, -.35), (Td, -.35)) * h, track(t, (0, 0), (.3 * k, -.14 * h), (.95 * k, thick * .92 - h), (1.1 * k, thick * 1.0 - h), (1.25 * k, thick * .92 - h), (Td, thick * .92 - h)), 0), free=lambda t: free_all if t > 0 else ())
    if s.wings: Tf = .95 * k; nf = int(Tf * FPS) + 1; o["fly"] = clip("fly", [fly(s, i / (nf - 1), .16 * h, 1) for i in range(nf - 1)] + [fly(s, 0, .16 * h, 1)], sk, True, 5.5 * h ** .5)
    return o
def flat(s, c, g, jaw=False):
    """down on the belly, the wings spread over the ground. c: struck, g: 0 stands .. 1 lies"""
    two = not s.four; up = {"pet": 54, "bird": 40}.get(s.sk.plan, 62 if two else 0); R = s.body(0, 0, 26 * c, 14 * g, 0, 0, 0, jaw=(20 * c + 8 * g) if jaw else 0, roll=10 * g, flap=lambda q: (24 * c * (1 - g) - (s.up + 9) * g, -9 * g), fold=.82 * (1 - g) * (s.sk.plan == "beast")); R["Hips"] = e(8 * c - (up or 6) * g, 0, 5 * g)
    for i, n in enumerate(s.neck): R[n] = e(26 * c / len(s.neck) + (up * .55 / len(s.neck) - (10 if not up else 0)) * g, 7 * g)
    if up: R["Head"] = e(8 * g, 14 * g, 10 * g)
    for i, n in enumerate(s.tail): R[n] = e(up * .9 / max(1, len(s.tail)) * g, 9 * g)
    for i, q in enumerate(s.legs): L = "Leg" in q[0]; sd = 1 if q[0][0] == "R" else -1; R[q[0]] = e((-18 if not two else 8) * (1 if L else -1) * g, 0, sd * (78 if not two else 16) * g); R[q[1]] = e((0 if not two else -20) * (1 if L else -1) * g, 0, sd * (14 if not two else 0) * g); R[q[2]] = e(-20 * g)
    return R
def fly(s, t, lift, lean, big=1.0):
    """one beat: down fast with the wing wide, up slower with the tips hanging behind"""
    w = 2 * math.pi * t; beat = lambda q: ((lambda a: math.cos(a) * 40 * big + 6 - s.up)(2 * math.pi * (q ** 1.18)), math.cos(2 * math.pi * (q ** 1.18) - 1.05) * 30 * big); R = s.body(t, .6, -6 * lean, 0, 8, 6, 1.0, flap=beat); R["Hips"] = e(-14 * lean + math.sin(w) * 3)
    for i, q in enumerate(s.legs): back = -1; R[q[0]] = e(-30 + math.sin(w + i) * 4 if "Leg" in q[0] else 24 + math.sin(w + i) * 4); R[q[1]] = e(-26 if "Leg" in q[0] else 30); R[q[2]] = e(-34 if "Leg" in q[0] else -30)
    P = s.sk.pose(R); return R, _a([0, lift - math.cos(w + .5) * .05 * s.h * big, 0])
def bird(sk):
    """lives in the air: hovers, flies, dives. Its feet are drawn up"""
    s = _Beast(sk); s.legs = [q for q in s.legs]; h = s.h; o = {}
    for name, T, lean, big, sp in (("idle", 1.05, .35, .9, 0), ("walk", .95, .9, 1.0, 9), ("run", .70, 1.5, 1.12, 20)): n = int(T * FPS) + 1; o[name] = clip(name, [fly(s, i / (n - 1), .95 * h, lean, big) for i in range(n - 1)] + [fly(s, 0, .95 * h, lean, big)], sk, True, sp)
    def mix(name, T, f, hits=()): n = int(T * FPS) + 1; o[name] = clip(name, [f(i / FPS, *fly(s, (i / FPS / 1.0) % 1, .95 * h, .35, .9)) for i in range(n)], sk, False, 0, hits)
    def add(R, **k): R = dict(R); [R.__setitem__(n, R.get(n, np.eye(3)) @ M) for n, M in k.items() if n in sk.b]; return R
    def dive(t, R, m): c, g = track(t, (0, 0), (.3, 1), (.55, 0), (1.2, 0)), track(t, (0, 0), (.32, 0), (.52, 1), (.7, 1), (1.2, 0)); R = add(R, Hips=e(22 * c - 38 * g), Head=e(-10 * c + 30 * g), RightUpperLeg=e(80 * g), LeftUpperLeg=e(80 * g), RightLowerLeg=e(20 * g), LeftLowerLeg=e(20 * g)); return R, m + _a([0, .35 * c - .45 * g, .3 * c - .9 * g]) * h
    mix("bite", 1.2, dive, (.52,)); mix("roar", 1.8, lambda t, R, m: (lambda c: (add(R, Hips=e(20 * c), Head=e(24 * c), Jaw=e(-26 * c)), m + _a([0, .2 * c, 0]) * h))(track(t, (0, 0), (.5, 1), (1.2, 1), (1.8, 0))), (.5,)); mix("hit", .5, lambda t, R, m: (lambda c: (add(R, Hips=e(18 * c, 12 * c, 10 * c), Head=e(20 * c)), m + _a([0, -.1 * c, .25 * c]) * h))(track(t, (0, 0), (.08, 1), (.5, 0))))
    def fall(t, R, m): g = track(t, (0, 0), (1.0, 1), (1.6, 1)); D = flat(s, 0, 1); R = {n: mid(R.get(n, np.eye(3)), D.get(n, np.eye(3)), g) for n in {*R, *D}}; r = sk.b["Hips"]["r"]; R["Hips"] = e(-46 * math.sin(math.pi * g) - 40 * g, 40 * g, 16 * math.sin(math.pi * g)); return R, m * (1 - g) + _a([0, r - h, 0]) * g * g
    mix("die", 1.6, fall); return o
def pet(sk):
    """small and round: breathes, hops, waddles, is happy"""
    s = _Beast(sk); s.legs = []; h = s.h; o = {}; two = sk.opt.get("waddle"); tl = s.tail
    def base(t, amp=1.0, **k): R = s.body(t, 1.6 * amp, 0, k.get("look", 0), 0, k.get("wag", 14), k.get("wave", 1), fold=0, roll=k.get("roll", 0), flap=k.get("flap")); return R
    n = int(2.4 * FPS) + 1; o["idle"] = clip("idle", [(base(i / (n - 1), look=16 * math.sin(2 * math.pi * i / (n - 1)) ** 3, roll=6 * math.sin(2 * math.pi * i / (n - 1) + 1), wave=2, flap=(lambda q: (6 * math.sin(4 * math.pi * q), 0))), (0, .012 * math.sin(4 * math.pi * i / (n - 1)), 0)) for i in range(n)], sk, True)
    def step(t, T, H, tilt):
        w = 2 * math.pi * t
        if two: R = base(t, wag=8, flap=lambda q: (14 + 10 * math.sin(4 * math.pi * q), 0)); a = math.sin(w); R["Hips"] = e(-4, a * 8, a * tilt); [R.__setitem__(d + "Foot", e(max(0, sg * a) * -28)) for d, sg in (("Right", 1), ("Left", -1)) if d + "Foot" in sk.b]; return R, _a([a * .06, abs(a) * H * .4, 0]) * h
        y = max(0, math.sin(w)) ** .8; sq = max(0, -math.sin(w)); R = base(t, wag=6, wave=1, flap=lambda q: (40 * math.sin(2 * math.pi * q + .6), 10)); R["Hips"] = e(math.cos(w) * 9 * (y > 0) - 2); R["Head"] = e(-math.cos(w) * 8 + sq * -8); [R.__setitem__(n, e(-(30 * y) + 14 * sq)) for n in ("RightEar", "LeftEar") if n in sk.b]; [R.__setitem__(n, e((-34 * y + 22 * sq) / max(len(tl), 1)) @ R[n]) for n in tl]; return R, _a([0, y * H - sq * .05, 0]) * h
    for name, T, H, sp in (("walk", .62, .34, 5), ("run", .44, .55, 11)): n = int(T * FPS) + 1; F = [step(i / (n - 1), T, H, 9) for i in range(n)]; F[-1] = F[0]; o[name] = clip(name, F, sk, True, sp * h ** .5)
    one = lambda name, T, f, hits=(): o.__setitem__(name, clip(name, [f(i / FPS) for i in range(int(T * FPS) + 1)], sk, False, 0, hits))
    def happy(t): y = track(t, (0, 0), (.12, -.05), (.35, .75), (.58, 0), (.66, -.06), (.80, .35), (.98, 0), (1.2, 0)); R = base(t, wag=26, wave=4, flap=lambda q: (40 * math.sin(26 * t), 0)); R["Hips"] = ry(track(t, (0, 0), (.14, 0), (.56, 360), (1.2, 360))); return R, _a([0, y, 0]) * h
    one("happy", 1.2, happy); one("bite", .7, lambda t: (lambda c, g: ({**base(0), "Hips": e(14 * c - 20 * g), "Head": e(8 * c - 6 * g), "Jaw": e(-24 * max(c, g))} if "Jaw" in sk.b else {**base(0), "Hips": e(14 * c - 20 * g), "Head": e(8 * c - 6 * g)}, _a([0, .18 * g, .22 * c - .55 * g]) * h))(track(t, (0, 0), (.18, 1), (.32, 0), (.7, 0)), track(t, (0, 0), (.18, 0), (.32, 1), (.7, 0))), (.32,)); one("hit", .45, lambda t: (lambda c: ({**base(0), "Hips": e(16 * c, 10 * c, 8 * c), "Head": e(14 * c)}, _a([0, 0, .2 * c]) * h))(track(t, (0, 0), (.08, 1), (.45, 0))))
    r = sk.b["Hips"]["r"]; one("die", 1.0, (lambda t: (lambda g: (flat(s, 0, g, "Jaw" in sk.b), _a([0, (r * .9 - sk.b["Hips"]["at"][1]) * g, 0])))(track(t, (0, 0), (.15, 0), (.5, 1.05), (.65, .97), (1.0, 1)))) if s.wings and s.tail else lambda t: (lambda g: ({**base(0), "Hips": e(0, 0, 88 * g)}, _a([-.3 * g * h, (r * .9 - sk.b["Hips"]["at"][1]) * g + .25 * h * math.sin(math.pi * min(1, t / .5)) * (t < .5), 0])))(track(t, (0, 0), (.15, 0), (.5, 1.05), (.65, .97), (1.0, 1)))); return o


def _ground(m, c, lie=False):
    """no part of the skin goes under the floor; what lies down lies on it"""
    sk = m.skeleton; W = weights(m); low = []; T = [(p["V"][::5], i[::5], w[::5]) for p, (i, w) in zip(m.parts, W)]
    if lie: wing = np.array([n[-5:-1] == "Wing" or n.startswith("Tail") for n in sk.names]); S_ = [(V[wing[i[:, 0]]], i[wing[i[:, 0]]], w[wing[i[:, 0]]]) for V, i, w in T]; S_ = [q for q in S_ if len(q[0])]; T = [(V[~wing[i[:, 0]]], i[~wing[i[:, 0]]], w[~wing[i[:, 0]]]) for V, i, w in T]; T = [q for q in T if len(q[0])]
    for f in range(c["n"]):
        ps = at(sk, dict(c, loop=False), f / c["fps"]); G = np.stack([ps[n][0] for n in sk.names]); D = np.stack([ps[n][1] - ps[n][0] @ sk.b[n]["at"] for n in sk.names]); Y = np.concatenate([np.einsum("nk,nkb,nb->n", w, G[i][:, :, 1], V) + np.einsum("nk,nk->n", w, D[i][:, :, 1]) for V, i, w in T]); low.append(min(np.percentile(Y, 5), Y.min() + .05 * max(m.size)) if lie and f > .55 * c["n"] else Y.min())
        if lie and S_: Y = np.concatenate([np.einsum("nk,nkb,nb->n", w, G[i][:, :, 1], V) + np.einsum("nk,nk->n", w, D[i][:, :, 1]) for V, i, w in S_]); low[-1] = min(low[-1], Y.min() + .08 * max(m.size))      # wings and tail may press into the ground, not vanish in it
    low = _a(low); up = np.maximum(0, -low); k = np.linspace(0, 1, c["n"]); up = np.where(k > .55, -low, up) if lie else up; up = np.convolve(np.r_[[up[0]] * 3, up, [up[-1]] * 3], np.ones(7) / 7, "valid") if lie else up; q = np.r_[up[0], up, up[-1]]; c["move"] = c["move"].copy(); c["move"][:, 1] += np.maximum(up, (q[:-2] + q[1:-1] * 2 + q[2:]) / 4) if not lie else up
def _drop(m, c):
    """who dies with a weapon in his hand: it falls flat beside him and does not stand up in the air"""
    sk = m.skeleton; W = weights(m); N = sk.names; ps = at(sk, dict(c, loop=False), length(c)); G = np.stack([ps[n][0] for n in N]); D = np.stack([ps[n][1] - ps[n][0] @ sk.b[n]["at"] for n in N])
    for d in sk.opt.get("hold", ()):
        h = d + "Hand"; j = N.index(h); own = [(i[:, 0] == j) & (w[:, 0] > .9) for i, w in W]; V = np.vstack([p["V"][o] for p, o in zip(m.parts, own)])
        if len(V) < 8 or np.ptp(V, axis=0).max() < sk.len(d + "LowerArm") * 1.2: continue
        floor = min((np.einsum("nk,nkb,nb->n", w[~o], G[i[~o]][:, :, 1], p["V"][~o]) + np.einsum("nk,nk->n", w[~o], D[i[~o]][:, :, 1])).min() for p, (i, w), o in zip(m.parts, W, own) if (~o).any()); q = V - sk.b[h]["at"]; best = None
        for x in range(-150, 181, 30):
            for z in range(-90, 91, 30):
                for y in (0, 90): T = e(x, y, z); H = (q @ (ps[h][0] @ T).T)[:, 1] + ps[h][1][1]; cost = H.max() - floor + 6 * max(0, floor - np.percentile(H, 10)) + .0015 * (abs(x) + abs(z) + y) * np.ptp(H) ** .5; best = min(best or (1e9,), (cost, (x, y, z)))
        T = e(*best[1]); n = c["n"]; old = c["rot"].get(h, np.tile(_a([1., 0, 0, 0]), (n, 1))); new = np.stack([quat(mat(old[f]) @ mid(np.eye(3), T, float(_ease((f / (n - 1) - .40) / .35)))) for f in range(n)])
        for f in range(1, n): new[f] = new[f] if new[f] @ new[f - 1] >= 0 else -new[f]
        c["rot"][h] = new
def s_wings(sk): return any("Wing" in n for n in sk.b)                                              # the others die on their side
def _limp(m, c):
    """who lies on his belly: legs and arms do not prop him up, each falls to the side until the body rests on the ground"""
    sk = m.skeleton; W = weights(m); N = sk.names; two = sk.plan == "man"; roots = [d + u for d in ("Left", "Right") for u in (("UpperLeg",) if two else ("UpperLeg", "UpperArm")) if d + u in sk.b]; kids = {r: [r] * (not two) + [r[:4 if r[0] == "L" else 5] + n for n in (("LowerLeg", "Foot", "Toes") if "Leg" in r else ("LowerArm", "Hand"))] for r in roots}
    ps = at(sk, dict(c, loop=False), length(c)); G = np.stack([ps[n][0] for n in N]); D = np.stack([ps[n][1] - ps[n][0] @ sk.b[n]["at"] for n in N]); core = [N.index(n) for n in N if n in ("Hips", "Spine", "Chest")]; low = []; own = {r: [] for r in roots}
    for p, (i, w) in zip(m.parts, W):
        Y = np.einsum("nk,nkab,nb->na", w, G[i], p["V"]) + np.einsum("nk,nka->na", w, D[i]); o = np.isin(i[:, 0], core) & (w[:, 0] > .6); low += [Y[o, 1].min()] if o.any() else []
        for r in roots: own[r].append(Y[np.isin(i[:, 0], [N.index(n) for n in kids[r] if n in sk.b]) & (w[:, 0] > .5)])
    if not low: return
    floor = min(low)
    for r in roots:
        V = np.vstack(own[r])
        if len(V) < 6 or (V[:, 1].min() < floor + .03 * m.size[1] if two else V[:, 1].min() > floor - .02 * m.size[1]): continue
        A, P = ps[r]; q = (V - P) @ A; best = None
        for x in range(-60, 61, 6) if two else range(-120, 121, 20):
            for z in (0,) if two else range(-100, 101, 20): T = e(x, 0, z); H = (q @ (A @ T).T)[:, 1] + P[1]; cost = 8 * max(0, floor - H.min()) + .5 * max(0, H.min() - floor) + .15 * np.ptp(H) + .003 * (abs(x) + abs(z)) * m.size[1] / 8; best = min(best or (1e9,), (cost, (x, z)))
        T = e(best[1][0], 0, best[1][1]); n = c["n"]; old = c["rot"].get(r, np.tile(_a([1., 0, 0, 0]), (n, 1))); new = np.stack([quat(mat(old[f_]) @ mid(np.eye(3), T, float(_ease((f_ / (n - 1) - .30) / .35)))) for f_ in range(n)])
        for f_ in range(1, n): new[f_] = new[f_] if new[f_] @ new[f_ - 1] >= 0 else -new[f_]
        c["rot"][r] = new
def _settle(m, c):
    """a dead body gives in to its weight: it tips until its middle lies as low as it can"""
    sk = m.skeleton; W = weights(m); N = sk.names; ps = at(sk, dict(c, loop=False), length(c)); G = np.stack([ps[n][0] for n in N]); D = np.stack([ps[n][1] - ps[n][0] @ sk.b[n]["at"] for n in N]); P = ps["Hips"][1]; soft = np.array(["Wing" in n or n.startswith("Tail") for n in N])
    V = np.vstack([np.einsum("nk,nkab,nb->na", w[::7], G[i[::7]], p["V"][::7]) + np.einsum("nk,nka->na", w[::7], D[i[::7]]) for p, (i, w) in zip(m.parts, W)]) - P; hard = ~np.concatenate([soft[i[::7][:, 0]] for i, w in W]); best = None
    for x in range(-32, 33, 4):
        for z in range(-24, 25, 4): Y = (V @ e(x, 0, z).T)[:, 1]; cost = Y[hard].mean() - Y[hard].min() + .0006 * (abs(x) + abs(z)) * m.size[1]; best = min(best or (1e9,), (cost, (x, z)))
    T = e(best[1][0], 0, best[1][1]); n = c["n"]; old = c["rot"].get("Hips", np.tile(_a([1., 0, 0, 0]), (n, 1))); new = np.stack([quat(mid(np.eye(3), T, float(_ease((q / (n - 1) - .42) / .33))) @ mat(old[q])) for q in range(n)])
    for q in range(1, n): new[q] = new[q] if new[q] @ new[q - 1] >= 0 else -new[q]
    c["rot"]["Hips"] = new
PLANS = dict(man=man, beast=beast, bird=bird, pet=pet)
def moves(m):
    """every clip of a model: {name: clip}. More for a man: m.moves(book="my.moves.json") adds what the animator wrote"""
    sk = m.skeleton
    if not getattr(m, "clips", None):
        m.clips = PLANS[sk.plan](sk); air = sk.plan == "bird"
        for n, c in m.clips.items():
            if air and n != "die": rest = c["move"].copy(); _ground(m, c); rest[:, 1] += (c["move"] - rest)[:, 1].max(); c["move"] = rest      # what flies stays high enough for its feathers
            elif n == "die":
                if sk.plan != "man" and (sk.plan != "beast" or s_wings(sk)): _limp(m, c)
                _settle(m, c) if sk.plan == "man" or sk.plan == "beast" and s_wings(sk) else None; (_limp(m, c), _drop(m, c)) if sk.plan == "man" else None; _ground(m, c, True)
            elif n not in ("fly", "fall", "jump", "climb", "sit_idle"): _ground(m, c)
    return m.clips

# ==================================================================================== looking
def strip(m, name, n=6, size=(300, 340), view=(38, 10), pose_only=False):
    """a clip as a row of pictures, all from the same place, with the ground"""
    c = moves(m)[name]; T = length(c); ims = []; b = m.body(); lo, hi = b.lo, b.hi; ce = (lo + hi) / 2; span = float(max((hi - lo)[1] * 1.25, np.hypot((hi - lo)[0], (hi - lo)[2]) * .9))
    for i in range(n): t = T * i / (n if c["loop"] else n - 1); ims.append(render.label(render.picture(skinned(m, c, t), view[0], view[1], size, center=ce, span=span, ground=True, light="studio"), f"{name} {t:.2f}s"))
    return render.tiles(ims, n)
def check(m):
    """what bends badly: feet that slide or sink, skin that tears. -> list of sentences"""
    sk = m.skeleton; bad = []; W = weights(m); C = moves(m); rest = [np.linalg.norm(np.diff(p["V"][p["F"][:, [0, 1, 2, 0]]], axis=1), axis=2) for p in m.parts]; big = max(m.size); used = set()
    for i, w in W: used |= {sk.names[k] for k in np.unique(i[w > .3])}
    lazy = [n for n in sk.names if n not in used and not any(sk.b[c]["parent"] == n for c in sk.names)]
    if lazy: bad.append(f"no skin follows {', '.join(lazy)}: the bone lies outside the body or its r is too small")
    for name, c in C.items():
        worst, deep = (0, 0), 0
        for t in np.linspace(0, length(c), 7):
            I = skinned(m, c, t) if False else None; pose = at(sk, c, t); G = np.stack([pose[n][0] for n in sk.names]); D = np.stack([pose[n][1] - pose[n][0] @ sk.b[n]["at"] for n in sk.names])
            for p, (i, w), L0 in zip(m.parts, W, rest):
                V = np.einsum("nk,nkab,nb->na", w, G[i], p["V"]) + np.einsum("nk,nka->na", w, D[i]); deep = min(deep, V[:, 1].min()); L = np.linalg.norm(np.diff(V[p["F"][:, [0, 1, 2, 0]]], axis=1), axis=2); q = (L - L0).max(); worst = max(worst, (float(q), float(t)))
        if worst[0] > .12 * big: bad.append(f"{name}: the skin is pulled {worst[0]:.2f} studs long at {worst[1]:.2f}s")
        if deep < -.05 * big and name != "die" or deep < -.10 * big: bad.append(f"{name}: goes {-deep:.2f} studs into the ground")
    return bad
