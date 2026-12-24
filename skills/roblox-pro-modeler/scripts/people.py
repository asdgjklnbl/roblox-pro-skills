"""People with a real skeleton, in true proportions (7.5 heads tall, 5.9 studs = 1.65 m next to a player of 5.5).
A player can become them (RigKit.wear) and they can live in the game (RigKit.npc).
soldier(look="forest" | "desert" | "urban" | "snow" | "black", pack=True)
Own ones: body(m, ...) gives the bones, sleeves, trousers, gloves and boots; put your own gear on it and bind it to a bone. See soldier() for how."""
import math
import numpy as np
from shapes import *
from shapes import _a
from blob import *
from model import Model
import paint as p, detail as D
from paint import Paint, shade, edges, vary, shift, step, fade
from detail import toward, times
from props import _keyed

TAU = math.tau
LOOKS = dict(forest=("#5f6b41", "#39452b", "#8a7a55", "#1f261b", "#5a5a40", "#4a3a2a"), desert=("#c2a87c", "#9c7f56", "#d9c7a0", "#7a6244", "#a88c60", "#8a6a44"), urban=("#8b9096", "#5c6268", "#b4b8bb", "#33383d", "#4c5157", "#2c2e33"), snow=("#e8ebee", "#c3cad1", "#f7f9fa", "#8d979f", "#9aa3aa", "#4c5157"), black=("#2b2e33", "#212429", "#373b41", "#16181b", "#26292d", "#1c1d20"))
SH, EL, WR = _a([.64, 4.72, .02]), _a([1.25, 3.93, .06]), _a([1.74, 3.24, -.05]); HI, KN, AN = _a([.31, 3.05, .02]), _a([.36, 1.68, -.05]), _a([.39, .40, .06])


def man_bones(m, fingers=True, **opt):
    """the skeleton of a grown person, arms a little away from the body (as body() draws it)"""
    k = m.bones("man"); k.opt.update(style="hero", arms_out=7, does=("punch", "punch2", "kick", "hit", "stagger", "die"), **opt)
    k.bone("Hips", (0, 3.15, .03), (0, 3.45, .03), None, .42); k.bone("Spine", (0, 3.5, .03), (0, 3.98, .02), "Hips", .42); k.bone("Chest", (0, 4.0, .02), (0, 4.82, .03), "Spine", .50); k.bone("Neck", (0, 4.84, .05), (0, 5.03, .01), "Chest", .20); k.bone("Head", (0, 5.07, .0), (0, 5.76, -.02), "Neck", .36)
    k.both("UpperArm", SH, EL, "Chest", .21); k.both("LowerArm", EL, WR, "*UpperArm", .17); d = (WR - EL) / np.linalg.norm(WR - EL); k.both("Hand", WR, WR + d * .34, "*LowerArm", .13)
    if fingers:
        for n, a, b in _fingers(): k.both(n, a, b, "*Hand" if n.endswith("1") else "*" + n[:-1] + "1", .05)
    k.both("UpperLeg", HI, KN, "Hips", .30); k.both("LowerLeg", KN, AN, "*UpperLeg", .20); k.both("Foot", AN, (.41, .14, -.26), "*LowerLeg", .19); k.both("Toes", (.41, .12, -.28), (.42, .10, -.58), "*Foot", .15); return k
def _hand(q):
    """from the plan of a hand (hangs down, palm to -x, thumb to -z) to the end of the arm"""
    d = WR - EL; q = _a(q); a = math.atan2(d[0], -d[1]); M = rot(z=math.degrees(a)); return q @ M.T + WR
def _fingers():
    o = []
    for j, (z, L) in enumerate(((-.125, .29), (-.042, .33), (.042, .31), (.12, .25))): y = -.37 + .02 * abs(j - 1.3); o += [(f"Finger{j + 1}1", _hand((0, y, z)), _hand((-.01, y - L * .5, z * 1.04))), (f"Finger{j + 1}2", _hand((-.01, y - L * .5, z * 1.04)), _hand((-.03, y - L, z * 1.06)))]
    return o + [("Thumb1", _hand((-.01, -.09, -.13)), _hand((-.05, -.21, -.24))), ("Thumb2", _hand((-.05, -.21, -.24)), _hand((-.08, -.34, -.28)))]
def _folds(P):
    """cloth: it creases where the body bends, and hangs loose in between"""
    X = P.copy(); X[:, 0] = np.abs(X[:, 0]); o = noise(X, .30, 3, 2) * .010
    for c, r, f, amp in ((EL, .26, 34, .020), (KN, .30, 30, .024), (AN + _a([0, .30, 0]), .22, 40, .026), (_a([0, 3.55, 0]), .30, 30, .014), (SH + _a([-.08, -.16, 0]), .22, 26, .014), (HI + _a([0, -.1, 0]), .26, 24, .014)):
        d = X - c; w = np.exp(-(d[:, 1] / r) ** 2 * 1.4) * (np.abs(d[:, 0]) < .7); o = o + w * amp * np.sin(d[:, 1] * f + noise(X, .22, 7, 1) * 2.6 + d[:, 2] * 7)
    return o
def _torso(): return melt(.22, ball_(.55, .60, .345).move(0, 4.32, .0), ball_(.47, .52, .315).move(0, 3.80, .02), ball_(.50, .38, .35).move(0, 3.22, .03), limb((.12, 4.86, .05), (.60, 4.74, .03), .15, .19), limb((-.12, 4.86, .05), (-.60, 4.74, .03), .15, .19), limb((0, 4.8, .06), (0, 5.02, .03), .225, .205), limb((.05, 4.86, .06), (.44, 4.80, .04), .17, .15), limb((-.05, 4.86, .06), (-.44, 4.80, .04), .17, .15))
def _half():
    a = melt(.10, limb(SH, EL, .205, .165), limb(EL, WR, .170, .118), ball_(.18, .20, .18).move(*(SH * .62 + EL * .38 + _a([.02, .02, -.02]))))
    l = melt(.14, limb(HI, KN, .315, .215), limb(KN, AN + _a([0, .20, 0]), .205, .165), ball_(.185, .34, .20).move(.38, 1.28, .08), ball_(.215, .15, .215).move(.385, .72, .05), ball_(.30, .34, .33).move(.27, 3.02, .09)); return a.join(l, .02)
def body(m, cloth, glove, boot, pockets=True, tris=6500):
    """uniform, gloves and boots of a person: one closed skin that bends on the bones"""
    H = _half(); u = _torso().join(H.mirror(), .14)
    if pockets:
        for s in (-1, 1): u = u.join(block(.13, .44, .36, .04).turn(z=-s * 2).move(s * .625, 2.30, .02), .03).join(block(.15, .10, .38, .03).turn(z=-s * 2).move(s * .632, 2.53, .02), .015)
    m.add("uniform", u.add(_folds, .05).mesh(tris, 132), cloth, sharp=1.3)
    g = melt(.05, *[block(.155, .40, .33, .07).move(0, -.20, 0)], limb((0, .10, 0), (0, -.02, 0), .125, .11)); P = lambda q, a: q
    fing = [(a, b) for n, a, b in _fingers()]; hand = Blob(lambda Q, f=g.f: f((Q - WR) @ rot(z=math.degrees(math.atan2((WR - EL)[0], -(WR - EL)[1])))), WR - .6, WR + .6); hand = Blob(hand.f, _a([1.55, 2.55, -.45]), _a([2.45, 3.50, .40])); G = hand
    for i, (a, b) in enumerate(fing): r = .055 if i < 8 else .06; G = G.join(limb(a, b, r, r * .92), .022 if i % 2 else .035)
    q = G.mesh(1100, 84); f = q.scale(-1, 1, 1); m.add("glove1", q, glove, sharp=1.5); m.add("glove-1", f, glove, sharp=1.5)
    for s in (-1, 1):
        b = melt(.09, limb((.385, .74, .06), (.39, .28, .07), .180, .185), ball_(.185, .17, .20).move(.395, .17, .13), limb((.40, .20, .0), (.415, .155, -.36), .175, .155), ball_(.165, .12, .17).move(.415, .13, -.42)).cut(half((0, 1, 0), .045), .01); m.add(f"boot{s}", b.mesh(900, 72).scale(s, 1, 1), boot, sharp=1.4); so = poly(*[(x * .5, z) for x, z in ((.30, -.62), (.38, -.50), (.40, -.30), (.34, -.05), (.37, .15), (.33, .30), (.18, .36), (-.18, .36), (-.33, .30), (-.36, .1), (-.33, -.1), (-.39, -.32), (-.36, -.52), (-.22, -.62))]).round(.04)
        m.add(f"sole{s}", plate(so, .09, .02).turn(x=90).move(.40, .046, 0).scale(s, 1, 1), Paint("#1d1b19", .9, layers=[p.bands("#0e0d0c", .02, .07, "z"), shade()])); m.add(f"laces{s}", join(*[tube([(.40 - w, y, z + .035), (.40, y + .012, z), (.40 + w, y, z + .035)], .016, 5) for y, z, w in ((.70, -.105, .09), (.62, -.115, .09), (.54, -.122, .09), (.46, -.13, .09), (.385, -.155, .085), (.335, -.225, .08), (.31, -.30, .07))]).scale(s, 1, 1), p.plain("#26221d", .9))
    return u


def soldier(look="forest", pack=True):
    """a modern soldier: camouflage uniform with folds, plate carrier with pouches, helmet, headset, goggles, balaclava, knee pads, boots, backpack with a radio"""
    c = LOOKS[look]; m = Model(f"soldier_{look}" if look != "forest" else "soldier", "character", 20000, texture=1024); m.pages = 2; m.want.clear()
    seam = lambda k: (k.bump.__iadd__(k.noise(.05, 2, 9) * .004)); camo = lambda s=1.0: p.camo(*c[:4]).add(p.weave(.022, .10), seam, shade(.46, .16, .10), edges(shift(c[0], .25), .018, .35, .4), p.dirt(shift(c[5], -.45), .22, .7))
    web = Paint(c[4], .95, roblox="Fabric", layers=[p.weave(.020, .16), toward(shift(c[4], -.35), lambda k: .8 * (np.abs(((k.R[:, 1] / .115) % 1) - .5) < .17) * (np.abs(((k.R[:, 0] / .16) % 1) - .5) < .44) * (np.abs(k.N[:, 2]) > .5)), lambda k: k.bump.__iadd__(.008 * (np.abs(((k.R[:, 1] / .115) % 1) - .5) < .17) * (np.abs(k.N[:, 2]) > .5)), shade(.46, .18, .12), edges(shift(c[4], .35), .016, .5, .4), p.dirt(shift(c[5], -.5), .2, .6)])
    bag = Paint(shift(c[4], .03), .95, roblox="Fabric", layers=[p.weave(.020, .14), p.stitches(.03, .045, shift(c[4], .4)), shade(.44, .18, .14), edges(shift(c[4], .35), .014, .55, .4)]); dark = Paint("#24262a", .55, layers=[vary(.06), shade(.35, .2), edges("#6b7078", .012, .5, .4)]); strap = Paint(shift(c[4], -.28), .95, layers=[p.weave(.018, .2), shade(.35, .15)])
    boot = Paint(c[5], .8, roblox="Leather", layers=[vary(.08, .3), lambda k: k.bump.__iadd__(k.noise(.05, 3, 3) * .006), toward(shift(c[5], -.3), lambda k: .7 * step(k.P[:, 1], .50, .54) * step(.72 - k.P[:, 1], 0, .02)), shade(.42, .16), edges(shift(c[5], .35), .016, .5, .3), p.dirt("#7a6a50", .35, .4)]); glove = Paint("#2a2b2c" if look != "desert" else "#8f744c", .9, roblox="Fabric", layers=[p.weave(.018, .16), vary(.08, .2), shade(.42, .2), edges(None, .012, .4, .4)])
    k = man_bones(m); u = body(m, camo(), glove, boot); k.bend("uniform", "glove*", "boot*", "balaclava", "sole*"); T = _torso().join(_half().mirror(), .14)
    # head
    H = melt(.12, ball_(.285, .37, .345).move(0, 5.46, .0), ball_(.205, .20, .22).move(0, 5.21, -.12), ball_(.05, .075, .07).move(0, 5.36, -.345), limb((0, 5.2, .02), (0, 4.93, .05), .185, .215)); m.add("balaclava", H.mesh(1500, 76), Paint("#2c2e30" if look not in ("desert", "snow") else shift(c[1], -.05), .97, roblox="Fabric", layers=[p.bands("#1c1d1f", .010, .030, "y"), lambda k: k.bump.__iadd__(k.noise(.07, 2, 4) * .008), shade(.4, .2)]))
    hv = ball_(.385, .385, .455).move(0, 5.56, .015); cut = lambda q: q.cut(half((0, 1, 0), 5.545).turn(x=0), .015) if False else q; he = Blob(lambda P: np.maximum(hv.f(P), -(P[:, 1] - (5.50 + .085 * step(np.abs(P[:, 0]), .20, .34) * step(-P[:, 2] + .16, 0, .1) * step(P[:, 2] + .30, 0, .1) - .10 * step(P[:, 2], .10, .30) + .07 * step(-P[:, 2], .20, .40)))), hv.lo, hv.hi)
    m.add("helmet", he.mesh(1700, 80), camo().add(p.bands(shift(c[0], -.35), .010, .62, "x")), sharp=1.3); m.add("helmet rim", tube(np.stack([np.sin(a := np.linspace(0, TAU, 40, False)) * .384, 5.50 + .085 * step(np.abs(np.sin(a) * .384), .20, .34) * step(-(-np.cos(a) * .455 + .015) + .16, 0, .1) * step((-np.cos(a) * .455 + .015) + .30, 0, .1) - .10 * step(-np.cos(a) * .455 + .015, .10, .30) + .07 * step(np.cos(a) * .455 - .015, .20, .40), -np.cos(a) * .452 + .015], 1), .020, 6, closed=True), dark)
    for s in (-1, 1): m.add(f"rail{s}", join(box(.035, .075, .36, .01).move(s * .385, 5.655, .02), box(.05, .05, .08, .01).move(s * .39, 5.655, -.13), box(.05, .05, .08, .01).move(s * .39, 5.655, .13)), dark); m.add(f"ear cup{s}", join(cyl(.135, .10, bevel=.03, n=20).scale(1, 1, 1.25).turn(z=90).move(s * .335, 5.40, .03), box(.03, .16, .05, .01).move(s * .37, 5.52, .03)), Paint(shift(c[4], -.2), .6, layers=[shade(.35, .2), edges(None, .012, .5, .3)])); m.add(f"chin strap{s}", tube([(s * .30, 5.50, -.16), (s * .275, 5.27, -.17), (s * .11, 5.06, -.25), (0, 5.035, -.265)], [(.030, .009)] * 4, 6, smooth=5), strap); m.add(f"strap back{s}", tube([(s * .31, 5.45, .16), (s * .285, 5.27, -.10)], [(.028, .009)] * 2, 6), strap)
    m.add("nvg mount", join(box(.15, .15, .05, .012).turn(x=-12).move(0, 5.735, -.432), box(.09, .06, .09, .012).move(0, 5.70, -.475), cyl(.022, .13, n=10).turn(z=90).move(0, 5.70, -.515)), dark); m.add("patch", box(.20, .11, .012, .004).turn(x=62).move(0, 5.925, .15), Paint("#1c1d1f", .97, layers=[p.weave(.02, .3)])); m.add("strobe", box(.10, .05, .13, .02).turn(x=22).move(0, 5.93, .10), dark)
    a = np.radians(np.linspace(-68, 68, 15)); gl = lambda r, h, y, zc=.03: [np.stack([np.sin(a) * (r - .035), np.full(15, y + dy), -np.cos(a) * r + zc], 1) for dy in (h, -h)]; up, dn = gl(.385, .085, 5.435); mid_ = np.stack([np.sin(a) * .365, np.full(15, 5.435), -np.cos(a) * .402 + .03], 1); dn[:, 1] += .055 * np.exp(-(np.degrees(a) / 13) ** 2)
    import epic; m.add("goggles", epic._sheet(np.stack([up, mid_, dn]), .02), Paint("#3a2410" if look != "snow" else "#20303c", .06, .35, layers=[toward("#e08a2c" if look != "urban" else "#4a90c8", lambda k: .75 * step(k.h + k.P[:, 0] * .5, .35, 1.0)), toward("#ffffff", lambda k: .55 * step(np.sin(k.P[:, 0] * 9 + k.P[:, 1] * 16 + 1.0), .97, .99))]), sharp=1.5); m.add("goggle frame", join(tube(np.vstack([up, dn[::-1]]), .030, 7, closed=True)), dark); m.add("goggle strap", join(*[tube([(s * .32, 5.435, -.11), (s * .345, 5.50, .05), (s * .30, 5.60, .30), (0, 5.62, .47)], [(.045, .010)] * 4, 6, smooth=5) for s in (-1, 1)]), strap); m.add("mic", tube([(-.36, 5.36, -.03), (-.33, 5.24, -.22), (-.17, 5.19, -.36)], [.012, .012, .028], 6, smooth=4), dark)
    # plate carrier, cut from the body itself so that it fits
    sh = T.over(.015, .075); reg = lambda *b: sh.keep(melt(.0, *b), .012); front = reg(block(.90, 1.02, .9, .06).move(0, 4.12, -.45), block(.84, .96, .9, .06).move(0, 4.16, .47)).cut(melt(.02, limb((.76, 4.62, 0), (1.1, 4.3, 0), .33, .3), limb((-.76, 4.62, 0), (-1.1, 4.3, 0), .33, .3), ball_(.27, .24, .5).move(0, 4.92, -.1)), .015); st = sh.keep(block(.17, .7, 1.1, .02).move(.30, 4.72, .02).join(block(.17, .7, 1.1, .02).move(-.30, 4.72, .02)), .01); cum = T.over(.01, .06).keep(block(1.6, .44, 1.2, .02).move(0, 3.86, 0), .01).cut(block(.7, .6, 1.4, .02).move(1.02, 3.86, 0), .0) if False else T.over(.01, .06).keep(block(1.30, .42, 1.2, .02).move(0, 3.88, 0), .01)
    m.add("vest", front.join(st, .015).join(cum, .01).mesh(3000, 112), web, sharp=1.2); zf = -.47
    for i, x in enumerate((-.25, 0, .25)): m.add(f"mag{i}", join(box(.215, .40, .13, .025).move(x, 3.90, zf + .02), box(.225, .13, .15, .03).move(x, 4.06, zf + .015), box(.05, .10, .02, .006).move(x, 3.97, zf - .065)), bag); m.add(f"mag top{i}", box(.15, .10, .075, .015).turn(x=4).move(x, 4.155, zf + .02), dark)
    m.add("admin", join(box(.42, .24, .07, .02).move(.02, 4.44, -.405), box(.42, .06, .085, .02).move(.02, 4.545, -.405)), bag); m.add("flag", box(.20, .105, .014, .003).move(.03, 4.44, -.447), Paint(c[2], .95, layers=[p.weave(.02, .2), toward(c[3], lambda k: step(np.sin(k.P[:, 1] * 180), .0, .4)), p.stitches(.012, .03, "#20201c")])); m.add("grenade", join(ball(.075, 14, .095).move(.44, 4.10, -.37), cyl(.03, .06, n=10).move(.44, 4.215, -.37), box(.02, .10, .035, .006).move(.485, 4.18, -.37), torus(.03, .007, 12, 5, "z").move(.40, 4.235, -.37)), Paint("#46502f", .6, layers=[p.stones(.045, .010, "#20251a", 4, .2), shade(.35, .2)])); m.add("radio", join(box(.15, .32, .11, .02).move(-.45, 4.06, -.33), cyl(.014, .55, .008, n=8).move(-.49, 4.48, -.31), cyl(.022, .04, n=10).move(-.42, 4.24, -.33)), dark); m.add("radio pouch", box(.18, .22, .14, .025).move(-.45, 3.99, -.33), bag); m.add("wire", tube([(-.45, 4.24, -.33), (-.40, 4.45, -.40), (-.22, 4.75, -.26), (-.30, 5.02, -.05), (-.34, 5.30, .04)], .012, 5, smooth=5), dark); m.add("tourniquet", join(box(.07, .26, .06, .015).turn(z=6).move(.40, 4.40, -.36), cyl(.013, .16, n=6).turn(z=8).move(.40, 4.41, -.395)), Paint("#b5532a" if look != "black" else "#3a3d42", .8, layers=[shade()]))
    if pack: m.add("backpack", melt(.03, block(.74, .92, .30, .09).move(0, 4.28, .60), block(.56, .48, .20, .06).move(0, 4.12, .78), block(.70, .22, .32, .08).move(0, 4.72, .58), *[block(.14, .46, .24, .05).move(s * .42, 4.10, .58) for s in (-1, 1)]).mesh(1100, 72), web); m.add("pack straps", join(*[box(.055, .02, .06, .006).move(s * .20, y, z) for s in (-1, 1) for y, z in ((3.90, .885), (4.33, .885))], *[tube([(s * .20, 4.80, .72), (s * .20, 4.55, .775), (s * .20, 4.36, .895), (s * .20, 3.92, .895), (s * .20, 3.80, .72)], [(.030, .010)] * 5, 6, smooth=4) for s in (-1, 1)]), strap); m.add("roll", cyl(.125, .80, bevel=.03, n=20).turn(z=90).move(0, 3.70, .60), camo())
    # belt, holster, pads
    a = np.linspace(0, TAU, 32, False); m.add("belt", tube(np.stack([np.cos(a) * .52, 3.44 + 0 * a, np.sin(a) * .385 + .03], 1), [(.028, .075)] * 32, 8, closed=True), strap); m.add("buckle", D.buckle(.17, .14, .035).move(0, 3.44, -.385), dark); [m.add(f"belt pouch{i}", join(box(.22, .24, .14, .035).turn(y=t).move(x, 3.40, z), box(.23, .08, .155, .03).turn(y=t).move(x, 3.50, z)), bag) for i, (x, z, t) in enumerate(((-.48, -.16, 62), (-.38, .34, -38), (.36, .36, 38)))]
    m.add("holster", join(box(.10, .40, .20, .03).move(.66, 2.78, -.02), box(.03, .30, .12, .01).move(.60, 3.12, .02)), bag); m.add("pistol", join(box(.065, .20, .10, .015).turn(x=-14).move(.665, 3.04, .05), box(.06, .08, .22, .012).move(.665, 2.965, -.01)), dark); m.add("thigh strap", join(*[tube(np.stack([np.cos(a) * .315 + .325, y + .02 * np.cos(a), np.sin(a) * .315 + .0], 1), [(.010, .030)] * 32, 6, closed=True) for y in (2.84, 2.66)]), strap)
    for s in (-1, 1): m.add(f"knee{s}", melt(.03, ball_(.175, .235, .095).move(.36, 1.70, -.235), ball_(.12, .13, .07).move(.36, 1.70, -.29)).mesh(420, 44).scale(s, 1, 1), Paint(shift(c[4], -.32), .55, layers=[shade(.35, .22), edges(shift(c[4], .3), .012, .55, .35)])); m.add(f"knee strap{s}", join(*[tube(np.stack([np.cos(a) * r + .365, y + 0 * a, np.sin(a) * r - .03], 1), [(.009, .028)] * 32, 6, closed=True) for y, r in ((1.82, .232), (1.56, .222))]).scale(s, 1, 1), strap)
    for q in m.pieces:                                                                                 # the head sits low on the shoulders
        if q["name"].startswith(("balaclava", "helmet", "rail", "ear cup", "chin strap", "strap back", "nvg", "patch", "strobe", "goggle", "mic")): q["mesh"] = q["mesh"].move(0, -.09, 0)
    k.bind("Chest", "vest", "mag*", "admin", "flag", "grenade", "radio*", "tourniquet", "backpack", "pack straps", "roll", "wire").bind("Hips", "belt*", "buckle").bind("Head", "helmet*", "rail*", "ear cup*", "chin strap*", "strap back*", "nvg mount", "patch", "strobe", "goggle*", "mic").bind("RightUpperLeg", "holster", "pistol", "thigh strap"); [k.bind(d + "LowerLeg", f"knee{s}", f"knee strap{s}") for d, s in (("Left", -1), ("Right", 1))]; return m.stand()

READY = dict(soldier=soldier)
for _n, _f in list(READY.items()): READY[_n] = globals()[_f.__name__] = _keyed(_f)
