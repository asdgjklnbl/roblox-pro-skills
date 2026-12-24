"""Solid clothes: armour, helmets, hats, hair, capes, wings, bags. One recipe fits both bodies: g = Gear("knight"); chest(g); helmet(g) ... g.models gives a Model for R6 and one for R15.

Every piece is built in the space of a slot: a box round one place of the body, centre at the origin. +X is the character's right, front is -Z."""
import math
import numpy as np
from shapes import *
from shapes import _a
import paint as p
import body
from model import Model, ALL
from blob import *

SLOTS = {"R6": dict(head=("Head", (0, 0, 0), (1.2, 1.2, 1.2)), torso=("Torso", (0, .12, 0), (2, 1.76, 1)), hips=("Torso", (0, -.84, 0), (2, .32, 1)), shoulder=("Right Arm", (0, .52, 0), (1, .96, 1)), forearm=("Right Arm", (0, -.32, 0), (1, .84, 1)), hand=("Right Arm", (0, -.87, 0), (1, .26, 1)), thigh=("Right Leg", (0, .55, 0), (1, .9, 1)), shin=("Right Leg", (0, -.30, 0), (1, .9, 1)), foot=("Right Leg", (0, -.86, 0), (1, .28, 1)))}
_r = body.R15
SLOTS["R15"] = dict(head=("Head", (0, 0, 0), _r["Head"]), torso=("UpperTorso", (0, 0, 0), _r["UpperTorso"]), hips=("LowerTorso", (0, 0, 0), _r["LowerTorso"]), shoulder=("RightUpperArm", (0, .12, 0), (1.0, .96, 1.0)), forearm=("RightLowerArm", (0, 0, 0), _r["LowerArm"]), hand=("RightHand", (0, 0, 0), _r["Hand"]), thigh=("RightUpperLeg", (0, .15, 0), (.993, .95, .973)), shin=("RightLowerLeg", (0, .05, 0), (.993, 1.05, .973)), foot=("RightFoot", (0, 0, 0), _r["Foot"]))


class Gear:
    def __init__(s, name, kind="armor", tris=6000, rigs=("R6", "R15")):
        s.name, s.models, s.hat = name, {r: Model(f"{name}_{r}", kind, tris) for r in rigs}, None
        for r, m in s.models.items(): m.rig = r; m.units = {}
        for r, m in s.models.items():
            for n, (_, c, _s) in body.frames(r).items(): m.units[n] = dict(pivot=_a([0, 0, 0]), parent=None, hinge=None, rest=c)
    def put(s, slot, make, paint, name, both=True, sharp=1.0):
        """make(size) -> body in slot space. Limb slots are built for the right side and mirrored to the left when both"""
        for rig, m in s.models.items():
            part, at, size = SLOTS[rig][slot]; q = make(_a(size)); q = q.mesh() if hasattr(q, "f") else q; q = q.move(*at)
            if "Right" in part: m.add(name + " R", q, paint, part, sharp)
            else: m.add(name, q, paint, part, sharp)
            if "Right" in part and both is False: m.lone = True
            if both and "Right" in part: m.twins[part.replace("Right", "Left")] = part; m.add(name + " L", q.mirror("x", False), paint, part.replace("Right", "Left"), sharp)
        return s
    def trim(s, y, names=("hair",), tilt=0):
        """a hat goes on: hair above the line y (on the head) is cut away, so that nothing pokes through"""
        s.hat = (y, tilt)
        for m in s.models.values():
            for q in m.pieces:
                if q["name"] in names: q["mesh"] = q["mesh"].cut((0, math.cos(math.radians(tilt)), math.sin(math.radians(tilt))), y)
    def finish(s):
        for m in s.models.values():
            m.units = {k: v for k, v in m.units.items() if any(q["unit"] == k for q in m.pieces)}
            if getattr(m, "lone", False): m.twins = {}
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(__import__("deps").hands(2)) as ex: return dict(zip(s.models, ex.map(lambda m: m.finish(), s.models.values())))
    def items(s, rig, pose="stand"): return worn(s.models[rig], rig, pose)


def worn(model, rig, pose="stand"):
    f = body.frames(rig, pose); o = []
    for part, it in zip(model.parts, model.items()): R, c, _ = f[part["unit"]]; o.append(it.moved(R, c))
    return o


def tubebox(size, h, grow=(.06, .06, .06), wall=.05, r=.16, n=3, at=0.0, open_=True):
    """a hollow band round a box part. h = height, grow = room at bottom, middle, top"""
    w, d = size[0], size[2]; out_ = []
    for i, g in enumerate(grow): s = rect(w + 2 * g, d + 2 * g, r, n).loops[0]; out_.append(np.c_[s[:, 0], np.full(len(s), -h / 2 + h * i / (len(grow) - 1) + at), -s[:, 1]])
    m = rings(out_)
    if open_: m = m - box(w + 2 * (min(grow) - wall), h * 3, d + 2 * (min(grow) - wall), r * .7, 2)
    m.angle = 40; return m


def hoop(size, y, grow=.07, thick=.045, r=.17, tall=1.0):
    """a trim that runs round a box part"""
    s = rect(size[0] + 2 * grow, size[2] + 2 * grow, r, 4).loops[0]; return tube(np.c_[s[:, 0], np.full(len(s), y), -s[:, 1]], thick, 6, closed=True).move(0, -y, 0).scale(1, tall, 1).move(0, y, 0)


# ---------------------------------------------------------------- armour
def chest(g, metal=None, trim=None, jewel=None, ridge=True, belly=True):
    metal, trim = metal or p.steel(), trim or p.gold()
    def plate_(s):
        w, h, d = s; q = [(-.50, .035, .06, .03), (-.22, .03, .07, .03), (.08, .035, .15, .06), (.30, .035, .17, .07), (.47, .035, .09, .05), (.52, .03, .05, .04)]; R = []
        for y, gx, front, back in q: e = rect(w + 2 * gx, d, .20, 4).loops[0]; z = -e[:, 1]; z = np.where(z < 0, z * (1 + 2 * front / d), z * (1 + 2 * back / d)); z = z - np.where(z < 0, 1, 0) * (.05 * np.clip(1 - np.abs(e[:, 0]) / .5, 0, 1) if ridge else 0) * (y > -.3); R.append(np.c_[e[:, 0], np.full(len(e), y * h), z])
        m = rings(R) - box(w - .02, h * 1.5, d + .03, .10, 1); neck = cyl(.46, .8, n=20).scale(1, 1, .92).move(0, h * .56, -.06); m = m - neck; m.angle = 32; return m
    g.put("torso", plate_, metal, "chest plate"); g.put("torso", lambda s: join(*[tube([(x * .10, -.13 * s[1], -s[2] / 2 - .15), (x * .50, -.10 * s[1], -s[2] / 2 - .145), (x * .82, .10 * s[1], -s[2] / 2 - .13)], .026, 6, smooth=5) for x in (1, -1)]), trim, "chest lines"); g.put("torso", lambda s: hoop(s, -s[1] * .47, .075, .045), trim, "chest hem"); g.put("torso", lambda s: tube([(math.sin(a) * .52, s[1] * .515 + .045 - .05 * math.cos(a), -math.cos(a) * .47 - .05) for a in np.linspace(0, 2 * math.pi, 25)[:-1]], .05, 6, closed=True), trim, "collar")
    if belly: g.put("torso", lambda s: join(*[tubebox(s, .20, (.078 + .012 * i, .094 + .012 * i, .074 + .012 * i), at=-s[1] * .36 + i * .165) for i in range(2)]), metal.tint(p.shift(metal.color, -.18)), "belly bands")
    if jewel is not None: g.put("torso", lambda s: lathe([(0, 0), (.16, 0), (.16, .03), (.10, .09), (0, .09)], 8).shade(5).point((0, 0, -1)).move(0, s[1] * .22, -s[2] / 2 - .20), jewel, "chest jewel", sharp=1.5); g.put("torso", lambda s: torus(.17, .035, 16, 6, "z").move(0, s[1] * .22, -s[2] / 2 - .205), trim, "jewel frame")
    return g


def shoulders(g, metal=None, trim=None, layers=2, spike=0, size=1.0):
    """round plates over the top of the arm; layers = how many bands"""
    metal, trim = metal or p.steel(), trim or p.gold(); q = _a([1.0, 0, 1.0])
    def cap_(s): w = 1.0 + .30 * size; m = box(w, .92 * size, w, .30 * size, 3).cut((0, -1, 0), 0) - box(1.02, 1.0, 1.02, .1, 1).move(0, -.19, 0); m = m.warp(lambda P: P * [1, 1, 1] + np.c_[.10 * np.clip(P[:, 1], 0, 1) + .03, 0 * P[:, 0], 0 * P[:, 0]]); m.angle = 50; return m.turn(z=-8).move(.03, s[1] * .5 - .30, 0)
    def band_(s, i): y = s[1] * .5 - .36 - .17 * i; return tubebox(_a([1.0, 0, 1.0]), .24, (.135 - .025 * i, .125 - .025 * i, .085 - .02 * i), r=.24, n=4).turn(z=-8 + 2 * i).move(.02, y, 0)
    g.put("shoulder", cap_, metal, "shoulder 1")
    for i in range(1, layers): g.put("shoulder", lambda s, i=i: band_(s, i), metal.tint(p.shift(metal.color, -.14)) if i % 2 else metal, f"shoulder {i + 1}")
    g.put("shoulder", lambda s: join(hoop(q, 0, .155 * size, .038, .26).turn(z=-8).move(.05, s[1] * .5 - .29, 0), *[hoop(q, -.12, .140 - .025 * i, .026, .24).turn(z=-8 + 2 * i).move(.02, s[1] * .5 - .36 - .17 * i, 0) for i in range(1, layers)]), trim, "shoulder rims")
    if spike: g.put("shoulder", lambda s: join(*[cone(.12, spike * (1 - .25 * i), 8).turn(z=-28 - 22 * i).move(.18 + .24 * i, s[1] * .5 + .26 * size - .12 * i + spike * .2, 0) for i in range(2)]), trim, "shoulder spikes")
    return g


def bracers(g, metal=None, trim=None):
    metal, trim = metal or p.steel(), trim or p.gold(); g.put("forearm", lambda s: tubebox(s, s[1] * .86, (.045, .075, .12), r=.20), metal, "bracer"); g.put("forearm", lambda s: join(hoop(s, -s[1] * .405, .064, .040), hoop(s, s[1] * .42, .132, .046)), trim, "bracer trim"); g.put("forearm", lambda s: plate(poly((0, .42), (.20, .22), (.15, -.34), (0, -.46), (-.15, -.34), (-.20, .22)).scale(s[1] * .82), .10, .035).turn(y=90).move(s[0] / 2 + .10, -.02, 0), metal.tint(p.shift(metal.color, .15)), "bracer shield"); return g


def greaves(g, metal=None, trim=None):
    metal, trim = metal or p.steel(), trim or p.gold(); g.put("shin", lambda s: tubebox(s, s[1] * .80, (.045, .060, .085), r=.20, at=-.03), metal, "greave"); g.put("shin", lambda s: join(hoop(s, -s[1] * .40, .055, .035), hoop(s, s[1] * .37, .095, .04)), trim, "greave trim"); g.put("shin", lambda s: ball(1, 12).scale(.34, .25, .16).move(0, s[1] * .42, -s[2] / 2 - .08), metal.tint(p.shift(metal.color, .12)), "knee cap")
    g.put("foot", lambda s: boot(s), metal.tint(p.shift(metal.color, -.12)), "boot"); return g


def boot(s, toe=.16):
    w, h, d = s; m = wrap(box(w + .10, .10, d + .12 + toe, .045).move(0, -h / 2 + .055, -toe / 2), box(w + .09, .08, d + .09, .035).move(0, h / 2 - .02, 0)); return (m - box(w - .03, h * 3, d - .03, .08).move(0, h * 1.5 - h / 2 + .012, 0)).shade(35)
def boots(g, paint=None, sole=None): paint = paint or p.leather("#3b2719"); g.put("foot", lambda s: boot(s, .11), paint, "boot"); g.put("shin", lambda s: tubebox(s, s[1] * .62, (.058, .062, .078), r=.19, at=-s[1] * .20), paint, "boot shaft"); g.put("shin", lambda s: tubebox(s, .13, (.085, .095, .085), r=.2, at=s[1] * .10), paint.tint(p.shift(paint.color, .18)), "boot cuff"); g.put("foot", lambda s: box(s[0] + .13, .07, s[2] + .26, .03).move(0, -s[1] / 2 + .036, -.055), sole or p.plain("#1d1a18", .9), "sole"); return g


def belt(g, strap=None, buckle=None, pouches=2, plates=0, metal=None):
    strap, buckle = strap or p.leather(), buckle or p.gold(); g.put("hips", lambda s: tubebox(s, .24, (.06, .065, .06), r=.17, at=.06), strap, "belt"); g.put("hips", lambda s: plate(rect(.40, .34, .07) - rect(.24, .18, .04), .08, .02).move(0, .06, -s[2] / 2 - .10), buckle, "buckle", sharp=1.4)
    if pouches: g.put("hips", lambda s: join(*[wrap(box(.30, .30, .16, .05).move(0, -.02, 0), box(.32, .10, .19, .04).move(0, .13, 0)).move(x, .02, -s[2] / 2 - .13) for x in ((-.62, .62) if pouches > 1 else (-.62,))]), strap.tint(p.shift(strap.color, .12)), "pouches")
    if plates: g.put("hips", lambda s: join(*[plate(poly((-.30, .30), (.30, .30), (.34, -.20), (0, -.42), (-.34, -.20)), .07, .025).turn(x=-9).move(x, -.24, -s[2] / 2 - .13) for x in (-.52, .52)]), metal or p.steel(), "hip plates")
    return g


# ---------------------------------------------------------------- heads
def dome(s, grow=.09, low=-.10, wall=.055, tall=1.0, n=3):
    """a cap that hugs the round-box head everywhere: from `low` upwards"""
    w, h, d = s; top = h / 2 + grow * tall; m = box(w + 2 * grow, 2 * top, d + 2 * grow, min(w, d) * .5 * .74, n).cut((0, -1, 0), -low); m = m - box(w + .012, h + .012, d + .012, .335, 2); m.angle = 55; return m


def helmet(g, kind="knight", metal=None, trim=None, plume=None):
    """knight (closed, with a visor), viking (horns, nose bar), samurai, open"""
    metal, trim = metal or p.steel(), trim or p.gold(); dark = metal.tint(p.shift(metal.color, -.22))
    if kind == "knight":
        def shell(s):
            w, h, d = s; m = dome(s, .11, -h * .50); m = m - box(.44, .11, 1).move(.29, .10, -d * .6) - box(.44, .11, 1).move(-.29, .10, -d * .6)
            for x in (-.24, -.12, 0, .12, .24): m = m - box(.045, .26, 1).move(x, -.30, -d * .6)
            return m
        g.put("head", shell, metal, "helmet"); g.put("head", lambda s: join(hoop(s, -s[1] * .46, .13, .045, .42), box(.09, .72, .07, .025).move(0, -.13, -s[2] / 2 - .112), hoop(s, .21, .118, .03, .42)), trim, "helmet trim")
        g.put("head", lambda s: (lambda L: tube(np.c_[L[:, 0] * 0, L[:, 1], L[:, 0]], (.045, .06), 6))((lambda L: L[L[:, 1] > .23][np.argsort(L[L[:, 1] > .23][:, 0] - 1e-3 * np.sign(L[L[:, 1] > .23][:, 0]) * L[L[:, 1] > .23][:, 1])])(rect(s[2] + .24, s[1] + .24, .46, 6).loops[0])), trim, "crest")
        if plume is not None:
            def feathers(s): t = np.linspace(0, 1, 12); mid = np.c_[t * 0, s[1] / 2 + .12 + .42 * np.sin(t * 2.2), .05 + .95 * t ** 1.3]; mid[:, 1] -= .55 * t ** 3; m = rings([[(c * .10 * w_ + a_[0], a_[1] + sn * .26 * w_, a_[2]) for c, sn in ((math.cos(q), math.sin(q)) for q in np.linspace(0, 2 * math.pi, 11)[:-1])] for a_, w_ in zip(mid, .35 + 1.0 * np.sin(np.clip(t * 1.15 + .08, 0, 1) * math.pi) ** .7)]); return m.bumps(.03, .16, 3)
            g.put("head", feathers, plume, "plume")
    else:
        low = -.02 if kind != "samurai" else .0; g.put("head", lambda s: dome(s, .09, low), metal, "helmet"); g.put("head", lambda s: hoop(s, low + .05, .10, .055, .42, 1.5), trim, "brow band")
        if kind == "viking": g.put("head", lambda s: join(*[tube([(x * .60, .16, 0), (x * .95, .20, -.02), (x * 1.13, .52, -.06), (x * 1.02, .98, -.12)], np.linspace(.17, .015, 16), 10, smooth=5) for x in (1, -1)]), p.bone(), "horns"); g.put("head", lambda s: box(.15, .50, .07, .025).move(0, -.18, -s[2] / 2 - .11), trim, "nose bar"); g.put("head", lambda s: join(*[torus(.18, .04, 14, 6, "x").move(x * .66, .165, 0) for x in (1, -1)]), trim, "horn rings"); g.put("head", lambda s: join(*[box(.09, .42, .07, .02).turn(x=a).move(*q) for a, q in ((0, (0, .33, -s[2] / 2 - .06)),)]), trim, "front strap")
        if kind == "samurai": g.put("head", lambda s: join(*[tubebox(s, .20, (.26 + .05 * i, .20 + .04 * i, .12 + .05 * i), r=.42, at=-.08 - .15 * i) - box(1.15, 2, 1).move(0, 0, -s[2] * .75) for i in range(3)]), dark, "neck guard"); g.put("head", lambda s: plate((crescent(.62, .55, .30).turn(90)), .06, .02).turn(x=-8).move(0, .82, -s[2] / 2 - .12), trim, "crest"); g.put("head", lambda s: wrap(box(1.25, .05, .10, .02).move(0, .04, -s[2] / 2 - .08), box(1.0, .05, .08, .02).move(0, -.02, -s[2] / 2 - .34)), dark, "peak")
    return g


def crown(g, metal=None, jewel=None, n=8, tall=.42):
    metal = metal or p.gold()
    def ring_(s): r = s[0] / 2 + .05; a = np.arange(n * 4) / (n * 4) * 2 * math.pi; up = np.where(np.arange(n * 4) % 4 == 0, tall, np.where(np.arange(n * 4) % 4 == 2, tall * .38, tall * .58)); lo = np.zeros(n * 4); o = lambda q, y: np.c_[np.sin(a) * q, y, -np.cos(a) * q]; return rings([o(r, lo), o(r * 1.02, up * .3), o(r * 1.10, up), o(r * 1.10 - .055, up), o(r * 1.02 - .055, up * .3), o(r - .055, lo), o(r, lo)][:6]).move(0, s[1] / 2 - .20, 0)
    def ring2(s): r = s[0] / 2 + .05; a = np.linspace(0, 2 * math.pi, 65)[:-1]; return tube(np.c_[np.sin(a) * r, 0 * a, -np.cos(a) * r], .05, 7, closed=True).move(0, s[1] / 2 - .17, 0)
    def body_(s): 
        r = s[0] / 2 + .05; k = n * 6; a = np.arange(k) / k * 2 * math.pi; w = np.abs(((np.arange(k) / 6 + .5) % 1) - .5) * 2; top = tall * (.38 + .62 * (1 - w) ** 1.5); V = []; 
        for q, y in ((r, 0 * a), (r * 1.10, top), (r * 1.10 - .06, top), (r - .06, 0 * a)): V.append(np.c_[np.sin(a) * q, y, -np.cos(a) * q])
        A = np.array(V); i = np.arange(k); j = (i + 1) % k; F = []
        for m_ in range(4): u, v = m_ * k, ((m_ + 1) % 4) * k; F += [np.stack([u + i, u + j, v + j], 1), np.stack([u + i, v + j, v + i], 1)]
        m = Mesh(A.reshape(-1, 3), np.vstack(F), None, 40); T = m.V[m.F]; m = m.flip() if (np.cross(T[:, 0], T[:, 1]) * T[:, 2]).sum() < 0 else m; return m.move(0, s[1] / 2 - .20, 0)
    g.put("head", body_, metal, "crown"); g.put("head", ring2, metal.tint(p.shift(metal.color, .15)), "crown ring"); g.put("head", lambda s: join(*[ball(.055, 8).move(math.sin(a) * (s[0] / 2 + .105), s[1] / 2 - .20 + tall + .03, -math.cos(a) * (s[0] / 2 + .105)) for a in np.arange(n) / n * 2 * math.pi + math.pi / n * 0]), metal.tint(p.shift(metal.color, .15)), "pearls"); g.put("head", lambda s: join(*[lathe([(0, -.02), (.075, -.02), (.075, .01), (.045, .05), (0, .05)], 6).shade(5).point((math.sin(a), 0, -math.cos(a))).move(math.sin(a) * (s[0] / 2 + .07), s[1] / 2 - .06, -math.cos(a) * (s[0] / 2 + .07)) for a in np.arange(n) / n * 2 * math.pi]), jewel or p.gem("#e8283c", .2), "jewels", sharp=1.5); return g


def wizard_hat(g, cloth=None, band=None):
    cloth = cloth or p.cloth("#4b2e83"); g.put("head", lambda s: lathe([(.02, 1.75), (.12, 1.42), (.30, .95), (.52, .42), (.66, .12), (1.18, .02), (1.20, -.05), (.62, .02), (.44, .40), (0, .9)], 26).bumps(.02, .4, 2).warp(lambda P: P + np.c_[.42 * np.clip(P[:, 1] - .5, 0, 9) ** 2 * .55, -.10 * np.clip(P[:, 1] - .8, 0, 9), .10 * np.clip(P[:, 1] - .5, 0, 9)]).turn(x=6).move(0, s[1] / 2 - .22, 0), cloth, "hat"); g.put("head", lambda s: lathe([(.695, .06), (.71, .10), (.62, .28), (.56, .27), (.60, .08)], 26).turn(x=6).move(0, s[1] / 2 - .20, 0), band or p.leather("#c9952f"), "hat band"); g.put("head", lambda s: plate(rect(.26, .26, .04) - rect(.14, .14, .02), .05, .015).move(0, s[1] / 2 - .0, -s[2] / 2 - .115), p.gold(), "hat buckle"); g.trim(.33, tilt=6); return g


def cap(g, cloth=None, peak=None, back=False):
    cloth = cloth or p.cloth("#c8322f"); q = 1 if back else -1; g.put("head", lambda s: dome(s, .08, .12, tall=1.6), cloth, "cap"); g.put("head", lambda s: plate(curve((-.58, 0), (-.50, .40), (0, .62), (.50, .40), (.58, 0), n=5), .05, .015).dense(.12).warp(lambda P: P + np.c_[0 * P[:, 0], 0 * P[:, 0], -.22 * (P[:, 0] / .6) ** 2]).turn(x=q * 90).move(0, .17, q * (s[2] / 2 + .0)) , peak or cloth.tint(p.shift(cloth.color, -.25)), "peak"); g.put("head", lambda s: ball(.06, 8).move(0, s[1] / 2 + .135, 0), cloth, "button"); g.trim(.20); return g


def hood(g, cloth=None):
    cloth = cloth or p.cloth("#2c3a34"); g.put("head", lambda s: (block(s[0] + .34, s[1] + .30, s[2] + .34, .42).move(0, .05, .03).join(limb((0, .55, .25), (0, .62, .78), .34, .10), .22).join(block(1.75, .22, 1.18, .11).move(0, -.60, .02), .20).cut(block(s[0] + .06, s[1] + .40, s[2] + .06, .36).move(0, -.12, 0), .03).cut(ball_(.60).scale(.96, 1.02, 1.0).move(0, -.06, -.72), .06)).mesh(1500, 56), cloth, "hood"); return g


def hair(g, kind="spiky", color="#2b1d14", tip=None):
    """spiky (anime), bob, long, short"""
    pt = p.Paint(color, .55, layers=[p.vary(.10, .25), p.grain(p.shift(color, -.45), .55, .10, "y", False), p.shade(.45, .20), p.edges(tip or p.shift(color, .45), .03, .5, .3)])
    def locks(s):
        w, h, d = s; cap_ = dome(s, .07, .02, tall=1.5) - box(w * .80, .50, .5, .05).move(0, .02, -d / 2 - .05); r = np.random.default_rng(4); L = []
        if kind == "spiky": dirs = [(a, e) for e, n_ in ((12, 9), (38, 8), (66, 5)) for a in np.linspace(0, 360, n_, False) + e]; 
        else: dirs = []
        for a, e in dirs:
            a, e = math.radians(a), math.radians(e); u = _a([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)]); front = -u[2] > .5
            if front and u[1] < .5: u = u * [1, 0, 1] + [0, .35, 0]
            u /= np.linalg.norm(u); base = u * [w / 2 - .02, h / 2 - .02, d / 2 - .02] + [0, .06, 0]; ln = r.uniform(.42, .62); end = base + u * ln + [0, .10, .10]; L.append(tube([base - u * .12, base + u * ln * .45 + [0, .07, 0], end], np.linspace(.24, .012, 9), 6, smooth=4))
        fr = {"spiky": [(-.52, .30), (-.24, .13), (.02, .09), (.26, .14), (.53, .32)], "bob": [(-.52, .34), (-.27, .10), (0, .09), (.27, .10), (.52, .34)], "long": [(-.53, .46), (-.26, .11), (.04, .08), (.30, .13), (.54, .50)], "short": [(-.4, .16), (-.1, .20), (.2, .18), (.45, .16)]}[kind]
        for x, ln in fr: L.append(tube([(x * .85, .52, -d / 2 + .12), (x, .30, -d / 2 - .10), (x * 1.04 + .03, .32 - ln, -d / 2 - .09)], np.linspace(.17, .015, 9), 6, smooth=4))
        if kind in ("bob", "long"):
            lo = -.52 if kind == "bob" else -1.45
            for a in np.linspace(-118, 118, 11): a = math.radians(a); u = _a([math.sin(a), 0, math.cos(a)]); b = u * [w / 2 + .03, 0, d / 2 + .05]; L.append(tube([b * .8 + [0, .48, 0], b * 1.06 + [0, .05, 0], b * (1.10 if kind == "bob" else 1.0) + [0, (lo + .1) * .6, .02], b * (.94 if kind == "bob" else .92) + [0, lo, .05 if kind == "long" else 0]], np.interp(np.linspace(0, 1, 13), [0, .2, .7, 1], [.12, .22, .19, .02]), 6, smooth=4))
        if kind in ('spiky', 'short'): L.append(dome(s, .055, -.34) - box(2, 2, d).move(0, 0, -d * .60) - box(w * .66, .5, 2).move(0, -.46, 0).turn(z=0))          # down the back of the head
        m = fuse(cap_, *L).tidy(.004); return m.cut((0, math.cos(math.radians(g.hat[1])), math.sin(math.radians(g.hat[1]))), g.hat[0]) if g.hat else m
    g.put("head", locks, pt, "hair"); return g


# ---------------------------------------------------------------- back
def cape(g, cloth=None, length=3.1, width=1.9, clasp=None, seed=2):
    cloth = cloth or p.cloth("#9c1f2b")
    def sheet_(s):
        n, k = 13, 17; t = np.linspace(0, 1, n); u = np.linspace(-1, 1, k); top = s[1] / 2 - .02; F = []
        for a in t: w = width * (.90 + .28 * a) / 2; wave = .11 * a ** .8 * np.cos(u * 3 * math.pi + seed) + .05 * a * np.cos(u * 7 + 1.7); y = top - length * a * (1 - .03 * u * u) - .0; z = s[2] / 2 + .10 + .50 * a ** 1.5 + wave - (np.abs(u) ** 4) * .26 * (1 - a); F.append(np.c_[u * w, np.full(k, 1.0) * y, z])
        A = np.array(F); th = .05; back = A + [0, 0, th]; R = [np.vstack([A[i], back[i][::-1]]) for i in range(n)]; m = rings(R); m.angle = 60; return m
    g.put("torso", sheet_, cloth, "cape"); g.put("torso", lambda s: tube([(-.86, s[1] / 2 - .10, -.38), (-.90, s[1] / 2 + .05, .1), (-.55, s[1] / 2 + .04, s[2] / 2 + .08), (.55, s[1] / 2 + .04, s[2] / 2 + .08), (.90, s[1] / 2 + .05, .1), (.86, s[1] / 2 - .10, -.38)], .12, 8, smooth=4), cloth.tint(p.shift(cloth.color, -.15)), "cape collar"); g.put("torso", lambda s: join(*[ball(.13, 10).scale(1, 1, .7).move(x, s[1] / 2 - .13, -.48) for x in (-.84, .84)]), clasp or p.gold(), "clasps"); return g


def wings(g, kind="angel", paint=None, span=3.0):
    """angel (feathers), dragon (skin between bones)"""
    if kind == "angel":
        pt = paint or p.Paint("#f3f1ea", .8, layers=[p.shade(.35, .1), p.edges("#ffffff", .03, .5, .2), p.fade("#c9d4e6", .0, .6, "y", .5)])
        def one(s):
            L = []; bone = smooth_curve([(.20, .30, 0), (.75, .95, .20), (span * .52, 1.25, .30), (span * .72, .95, .30)], 6); L.append(tube(bone, np.linspace(.13, .05, len(bone)), 8))
            for row, (n, ln, w, dz) in enumerate(((10, 1.75, .34, .06), (9, 1.05, .30, .0), (7, .62, .26, -.06))):
                for i in range(n): t = (i + .4) / n; b = bone[int(t * (len(bone) - 1))]; a = math.radians(-100 + 78 * t ** 1.4); l = ln * (.72 + .42 * math.sin(t * 2.4)); f = plate(curve((0, -.06), (w * .5, l * .30), (w * .46, l * .78), (0, l), (-w * .42, l * .72), (-w * .46, l * .25), n=3), .035).turn(z=math.degrees(a) - 90).move(b[0], b[1] + .03, b[2] + dz + .012 * i); L.append(f)
            m = join(*L); return m
    else:
        pt = paint or p.skin("#7a2327")
        def one(s):
            root, wrist = _a([.18, .25, 0]), _a([span * .42, 1.30, .28]); tips = [_a([span * .95, .95, .38]), _a([span * .86, .02, .40]), _a([span * .62, -.70, .36]), _a([.26, -.62, .08])]; L = [tube([root, (root + wrist) / 2 + [0, .22, .06], wrist], np.linspace(.12, .09, 9), 8, smooth=4)] + [tube([wrist, (wrist + t) / 2 + [.05, .12, .06], t], np.linspace(.08, .02, 9), 7, smooth=4) for t in tips[:3]] + [cone(.07, .3, 6).move(*(wrist + [0, .15, 0]))]; s2 = path("M " + " L ".join(f"{a[0]:.3f} {-a[1]:.3f}" for a in (root, wrist)) + "".join(f" Q {(a[0] * .5 + b[0] * .5) * .86 + wrist[0] * .14:.3f} {-((a[1] + b[1]) / 2 * .72 + wrist[1] * .28):.3f} {b[0]:.3f} {-b[1]:.3f}" for a, b in zip([wrist, *tips[:3]], tips) if True)[0:] + " Z") if False else poly(*_scallop(root, wrist, tips)); sk = plate(s2, .03).dense(.35).warp(lambda P: P + np.c_[P[:, 0] * 0, P[:, 0] * 0, .28 * np.clip(P[:, 0] / (span * .42), 0, 1.4) ** .8 + .02]); return join(*L, sk)
    g.put("torso", lambda s: join(one(s), one(s).mirror("x", False)).turn(y=0).move(0, -.10, s[2] / 2 + .06), pt, "wings"); return g


def _scallop(root, wrist, tips):
    P = [root[:2], wrist[:2], tips[0][:2]]
    for a, b in zip(tips[:-1], tips[1:]):
        m = (a[:2] + b[:2]) / 2 * .80 + wrist[:2] * .20
        for t in np.linspace(0, 1, 7)[1:]: P.append((1 - t) ** 2 * a[:2] + 2 * t * (1 - t) * m + t * t * b[:2])
    return P


def backpack(g, cloth=None, strap=None): cloth, strap = cloth or p.cloth("#5a6b3a"), strap or p.leather(); g.put("torso", lambda s: wrap(box(1.15, 1.10, .50, .14).move(0, -.08, 0), box(.95, .18, .40, .08).move(0, .56, 0)).move(0, .02, s[2] / 2 + .32), cloth, "bag"); g.put("torso", lambda s: box(.80, .50, .20, .07).move(0, -.26, s[2] / 2 + .62), cloth.tint(p.shift(cloth.color, .10)), "pocket"); g.put("torso", lambda s: join(*[box(.13, .62, .06, .02).move(x, .28, s[2] / 2 + .60) for x in (-.32, .32)], *[tube([(x, .55, s[2] / 2 + .10), (x, s[1] / 2 + .05, .30), (x, s[1] / 2 + .04, -.30), (x, .30, -s[2] / 2 - .06), (x, -.45, -s[2] / 2 - .05), (x * 1.55, -.60, 0), (x, -.52, s[2] / 2 + .12)], .07, 6, smooth=4).scale(1, 1, 1) for x in (-.62, .62)]), strap, "straps"); g.put("torso", lambda s: join(*[box(.17, .12, .05, .015).move(x, .12, s[2] / 2 + .635) for x in (-.32, .32)]), p.gold(), "buckles"); return g
