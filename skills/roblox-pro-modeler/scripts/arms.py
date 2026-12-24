"""Weapons whose parts always sit the right way round. Every weapon: palm at (0,0,0), working end along -Z, cutting edge down (-Y), top up (+Y).
That is exactly how a Roblox hand holds it. The guard of a sword lies in the plane of the blade (Y), never across its flat side (X)."""
import math
import numpy as np
from shapes import *
from shapes import _a
import paint as p


def out(m):
    T = m.V[m.F]; return m.flip() if (np.cross(T[:, 0], T[:, 1]) * T[:, 2]).sum() < 0 else m


def blade(length, width, thick, kind="fuller", tip=.22, curve=0.0, back=0.0, n=16, shape=None, groove=.42):
    """a blade along -Z, its back end at z=0. kind: fuller (two edges and a groove), diamond, single (one edge below, thick back), flat.
    curve: how far the point rises (katana). shape: function t(0..1) -> width factor for fantasy outlines. back: how far the blunt neck reaches"""
    t = np.unique(np.r_[np.linspace(0, 1 - tip, max(4, n // 2)), 1 - tip * (1 - np.linspace(0, 1, n // 2 + 2)) ** 1.0]); R = []
    for a in t:
        u = max(0, (a - (1 - tip)) / tip); f = 1 - .10 * a; f = f * max(0, 1 - u ** 1.9) ** .78 if kind != "single" else f; f = f * (shape(a) if shape else 1); w = max(width / 2 * f, 1e-4); th = max(thick / 2 * (1 - .35 * a) * (1 - .75 * u), .004); g = min(1, max(0, (a - .02) / .05)) * (1 - min(1, max(0, (a - (1 - tip) * .86) / .10)))
        g2 = math.sqrt(1 - min(1, max(0, (a - (1 - tip) * .72) / ((1 - tip) * .25))) ** 2.2) if kind == "fuller" else 1
        if kind == "single": lo = -w + (width * u ** 1.6 * .98 if u else 0); q = [(lo, 0), (lo + (w - lo) * .42, th), (w - (w - lo) * .12, th), (w, th * .55)]; ring = [(x, y) for y, x in q] + [(-x, y) for y, x in q[::-1] if x > 0]
        else:
            q = {"diamond": [(1, 0), (.0, 1), (-1, 0)], "flat": [(1, 0), (.72, 1), (-.72, 1), (-1, 0)], "fuller": [(1, 0), (.58, .86), (.04 + .27 * g2, 1), (.02 + .13 * g2, 1 - g * groove), (-.02 - .13 * g2, 1 - g * groove), (-.04 - .27 * g2, 1), (-.58, .86), (-1, 0)]}[kind]; ring = [(x * th, y * w) for y, x in q] + [(-x * th, y * w) for y, x in q[::-1] if x > 0]
        R.append([(x, y + curve * a * a, -a * length) for x, y in ring])
    m = rings(R); m.angle = 12; return m


def guard(kind="cross", span=1.15, thick=.16, deep=.2):
    """the hand guard, along Y (the plane of the blade), centre at the origin. cross, wing (tips swept forward), disc (tsuba), crown"""
    if kind == "disc": return cyl(span / 2, thick * .7, n=28, bevel=.02).turn(x=90).scale(.92, 1, 1)
    if kind == "crown": return fuse(*[tube(smooth_curve([(0, 0, 0), (0, s * span * .30, -.03), (0, s * span * .47, -.20), (0, s * span * .40, -.42)], 5), np.linspace(deep * .55, .02, 16), 8, smooth=0) for s in (1, -1)], box(deep, .34, deep * 1.15, .05))
    k = -.16 if kind == "wing" else 0; arm = tube(smooth_curve([(0, 0, 0), (0, span * .25, k * .15), (0, span * .5, k)], 5), np.linspace(thick * .62, thick * .42, 11), 8); tip = ball(thick * .66, 10).move(0, span * .5, k); return fuse(arm, arm.mirror("y", False), tip, tip.mirror("y", False), box(deep, .34, deep, .045))


def handle(length, r=.105, kind="wrap", flat=.8):
    """a grip along Z, centre at the origin, a little flat so that the hand feels the edge. wrap (a band wound round it), ribs, plain. -> (core, band or None)"""
    z = np.linspace(-length / 2, length / 2, 9); core = tube(np.c_[z * 0, z * 0, z], r * (1 + .10 * np.cos(z / length * 2 * math.pi)), 12).scale(flat, 1.1, 1)
    if kind == "plain": return core, None
    turns = max(3, round(length / .13))
    if kind == "ribs": return core, join(*[torus(r * 1.02, r * .20, 12, 6, "z").scale(flat, 1.1, 1).move(0, 0, a) for a in np.linspace(-length * .42, length * .42, turns)])
    a = np.linspace(0, turns * 2 * math.pi, turns * 9); return core, tube(np.c_[np.cos(a) * r * 1.03 * flat, np.sin(a) * r * 1.13, np.linspace(-length * .46, length * .46, len(a))], r * .17, 5)


def sword(m, length=3.3, width=.40, thick=.13, kind="fuller", guard_kind="cross", span=1.15, grip=.95, metal=None, trim=None, hold=None, jewel=None, curve=0.0, tip=.22, shape=None, pommel="ball"):
    """a whole sword. length = blade. A one-hand sword has grip .8-1, a two-hand one 1.5-1.9 (then the second hand gets its place too)"""
    metal, trim, hold = metal or p.steel(), trim or p.gold(), hold or p.leather(); two = grip > 1.35; c = (grip / 2 - .42) if two else 0; f = c - grip / 2                # f = where the guard starts
    core, band = handle(grip, .10 if not two else .11); m.add("grip", core.move(0, 0, c), hold.tint(p.shift(hold.color, -.35)))
    if band is not None: m.add("grip band", band.move(0, 0, c), hold)
    g = guard(guard_kind, span); half = g.size[2] / 2 if guard_kind != "crown" else .11; half = min(half, .11); gz = f - half + .02; m.add("guard", g.move(0, 0, gz), trim); m.add("collar", torus(.115, .035, 16, 8, "z").scale(.85, 1.12, 1).move(0, 0, f + .045), trim)
    m.add("blade", blade(length, width, thick, kind, tip, curve, shape=shape).move(0, 0, gz - half + .05), metal, sharp=1.0); m.add("blade neck", box(thick * 1.5, width * .86, .13, .03).move(0, 0, gz - half - .04), trim)
    e = c + grip / 2; q = {"ball": ball(.155, 14).scale(.9, 1, .9), "disc": cyl(.19, .13, bevel=.035, n=20, axis="x"), "nut": ball(.17, 6).shade(5), "ring": torus(.13, .045, 18, 8, "x")}[pommel]; m.add("pommel", q.move(0, 0, e + .10), trim); m.add("end collar", torus(.115, .032, 16, 8, "z").scale(.85, 1.12, 1).move(0, 0, e - .03), trim)
    if jewel is not None:
        s = lathe([(0, -.05), (.10, -.01), (.10, .02), (.062, .07), (0, .07)], 8).shade(5)
        for sd in (1, -1): m.add("jewel" + ("" if sd > 0 else " 2"), s.point((sd, 0, 0)).scale(1, 1.15, 1).move(sd * .10, 0, gz), jewel, sharp=1.6)
    tipz = gz - half + .05 - length; m.grip((0, 0, 0), second=(0, 0, c + .42) if two else None); m.socket("Tip", (0, curve, tipz), (0, 0, -1)); m.socket("TrailTop", (0, curve * .9, tipz + .1), (0, 0, -1)); m.socket("TrailBottom", (0, 0, gz - .4), (0, 0, -1)); return m


def pole(m, front, back, r=.085, paint=None, name="shaft", sag=0.0): z = np.linspace(-front, back, 9); return m.add(name, tube(np.c_[z * 0, sag * np.sin(np.linspace(0, math.pi, 9)), z], r * (1 + .08 * np.cos(np.linspace(0, 4 * math.pi, 9))), 10).scale(.88, 1.12, 1), paint or p.wood())


def axe(m, reach=2.9, head=1.25, double=False, metal=None, trim=None, hold=None, wood=None, thick=.34):
    """an axe: the cutting edge looks down (-Y), the head sits at the front end"""
    metal, trim = metal or p.iron(), trim or p.bronze(); pole(m, reach + .22, .75, .09, wood); z = -reach
    s = curve((.10, .24), (-.34, .34), (-.78, .62), (-.98, .60), (-1.10, 0), (-.98, -.60), (-.78, -.62), (-.34, -.34), (.10, -.24), n=5).scale(head / 1.24); b = plate(s, thick, [(0, .06), (.16, .42), (.34, .72), (.5, 1)]); b = b.turn(z=90).warp(lambda P: P) if False else Mesh(np.c_[b.V[:, 2], b.V[:, 0], b.V[:, 1]], b.F, None, 22)
    b = out(b).move(0, 0, z); m.add("head", fuse(b, b.mirror("y", False)) if double else b, metal.add(*([p.polish("y", -1, .17 * head)] + ([p.polish("y", 1, .17 * head)] if double else [])))); m.add("socket", box(thick * 1.1, .40, .60, .07).move(0, 0, z), trim)
    if not double: m.add("spike", cone(.13, .55, 8).turn(z=0).move(0, .40, z), metal)
    m.add("cap", cone(.13, .34, 8).turn(x=-90).move(0, 0, z - .42), trim); m.add("end", ball(.14, 10).move(0, 0, .78), trim)
    for i, a in enumerate((-.25, .25)): m.add("ring" + str(i), torus(.105, .03, 14, 6, "z").scale(.9, 1.12, 1).move(0, 0, a - .1), trim)
    core, band = handle(.62, .108); hold = hold or p.leather(); m.add("grip", core.move(0, 0, -.1), hold.tint(p.shift(hold.color, -.3))); m.add("grip band", band.move(0, 0, -.1), hold); m.grip((0, 0, 0), second=(0, 0, .55)); m.socket("Tip", (0, -.9 * head / 1.24, z), (0, -1, 0)); m.socket("TrailTop", (0, -1.0 * head / 1.24, z - .5), (0, 0, -1)); m.socket("TrailBottom", (0, -1.0 * head / 1.24, z + .5), (0, 0, -1)); return m


def hammer(m, reach=2.9, size=(1.0, 1.9, 1.0), metal=None, trim=None, hold=None, wood=None):
    """a war hammer: the striking faces look along Y"""
    metal, trim = metal or p.iron(), trim or p.gold(); pole(m, reach + .15, .8, .10, wood or p.wood()); z = -reach; X, Y, Z = size; mid = box(X * .78, Y * .62, Z * .78, .08); end = wrap(box(X, .16, Z, .06).move(0, Y / 2 - .10, 0), box(X * .80, .1, Z * .80, .05).move(0, Y / 2 - .42, 0)); m.add("head", mid.move(0, 0, z), metal); m.add("faces", join(end, end.mirror("y", False)).move(0, 0, z), metal); m.add("bands", join(*[box(X * .84, .10, Z * .84, .025).move(0, y, z) for y in (-.19, .19)]), trim)
    m.add("cap", lathe([(0, 0), (.24, 0), (.20, .10), (.08, .22), (0, .24)], 8).shade(20).point((0, 0, -1)).move(0, 0, z - Z * .39), trim); m.add("collar", cyl(.17, .2, .13, .03, 12).turn(x=90).move(0, 0, z + Z * .45), trim); m.add("end", ball(.16, 10).move(0, 0, .82), trim); core, band = handle(.8, .118); hold = hold or p.leather(); m.add("grip", core, hold.tint(p.shift(hold.color, -.3))); m.add("grip band", band, hold); m.grip((0, 0, 0), second=(0, 0, .55)); m.socket("Tip", (0, -Y / 2, z), (0, -1, 0)); m.socket("TrailTop", (0, 0, z - .45), (0, 0, -1)); m.socket("TrailBottom", (0, 0, z + .6), (0, 0, -1)); return m


def spear(m, front=3.2, back=2.0, head=1.1, metal=None, trim=None, wood=None):
    metal, trim = metal or p.steel(), trim or p.bronze(); pole(m, front, back, .08, wood); m.add("head", blade(head, .42, .14, "diamond", .75, shape=lambda t: .45 + .75 * math.sin(min(1, t * 3.2) * math.pi / 2)).move(0, 0, -front + .05), metal); m.add("collar", join(cone(.14, .30, 10).turn(x=-90).move(0, 0, -front - .02), torus(.10, .035, 14, 6, "z").move(0, 0, -front + .16)), trim); m.add("foot", cone(.11, .3, 10).turn(x=90).move(0, 0, back + .1), trim); m.grip((0, 0, 0), second=(0, 0, .9)); m.socket("Tip", (0, 0, -front - head), (0, 0, -1)); m.socket("TrailTop", (0, 0, -front - head * .9), (0, 0, -1)); m.socket("TrailBottom", (0, 0, -front), (0, 0, -1)); return m


def staff(m, front=2.9, back=2.3, orb=.32, glow="#59d3ff", wood=None, trim=None):
    trim = trim or p.gold(); pole(m, front, back, .095, wood or p.old_wood()); z = -front - orb * 1.15; claws = [tube(smooth_curve([(.06, 0, -front + .1), (orb * 1.05, 0, -front - orb * .35), (orb * 1.18, 0, z - orb * .3), (orb * .55, 0, z - orb * 1.25)], 5), np.linspace(.075, .02, 16), 7).turn(z=90 * i) for i in range(4)]; m.add("claws", join(*claws), trim); m.add("cup", lathe([(0, 0), (.10, 0), (.13, .08), (orb * .62, .08 + orb * .42), (orb * .52, .08 + orb * .46), (0, .16)], 14).point((0, 0, -1)).move(0, 0, -front + .02), trim); m.add("orb", ball(orb, 10).shade(5).turn(x=20, y=15).move(0, 0, z), p.gem(glow, .6), sharp=1.4); m.add("collar", join(torus(.12, .045, 14, 8, "z").move(0, 0, -front + .12), torus(.115, .035, 14, 8, "z").move(0, 0, -front + .3)), trim); m.add("foot", cone(.12, .32, 10).turn(x=90).move(0, 0, back + .1), trim); m.grip((0, 0, 0), second=(0, 0, .9)); m.socket("Tip", (0, 0, z), (0, 0, -1)); m.socket("Orb", (0, 0, z), (0, 0, -1)); m.lamp((0, 0, z), glow, 1.2, 9); return m


def shield(m, size=2.3, kind="round", face=None, rim=None, emblem=None):
    """held by a grip at the origin; the face looks forward (-Z)"""
    rim = rim or p.iron(); face = face or p.painted_wood("#2f5f9a")
    s = disc(size / 2, 40) if kind == "round" else curve((0, .62), (-.46, .56), (-.5, .1), (-.36, -.32), (0, -.66), (.36, -.32), (.5, .1), (.46, .56), n=5).scale(size) if kind == "kite" else rect(size * .62, size, .12)
    dome = lambda P: P - np.c_[P[:, 0] * 0, P[:, 0] * 0, .30 * size / 2.3 * np.clip(1 - (P[:, 0] ** 2 + P[:, 1] ** 2) / (size * .62) ** 2, 0, 1)]
    m.add("board", plate(s, .10).dense(.24).warp(dome).move(0, 0, -.40), face); m.add("rim", plate(s.grow(.05) - s.grow(-.10), .20, .03).dense(.3).warp(dome).move(0, 0, -.40), rim); 
    if emblem is None: m.add("boss", lathe([(0, .22), (.16, .19), (.27, .08), (.32, 0), (.32, -.05), (0, -.05)], 20).point((0, 0, -1)).move(0, 0, -.72), rim)
    if emblem is not None: m.add("emblem", plate(emblem.scale(size * .30 / max(np.abs(emblem.bounds[0]).max(), emblem.bounds[1].max())), .16, .03).move(0, 0, -.74), p.gold(), sharp=1.3)
    m.add("grip", join(tube([(0, -.42, 0), (0, .42, 0)], .085, 10), *[tube(smooth_curve([(0, y, 0), (0, y * 1.15, -.2), (0, y * 1.3, -.67)], 3), .06, 8) for y in (-.40, .40)]), p.leather()); m.grip((0, 0, 0)); return m


def gun(m, length=2.4, body=None, dark=None, accent=None):
    """a blaster: the barrel looks along -Z, the grip hangs down through the palm"""
    body, dark, accent = body or p.carbon("#3a3f47"), dark or p.carbon("#1d2025"), accent or p.neon("#39e6ff"); L = length
    g = plate(poly((.16, .20), (-.13, .20), (-.02, -.42), (.24, -.46), (.30, -.36)), .20, .045).turn(y=-90); m.add("grip", g, dark); s = poly((.42, .24), (.42, .52), (.20, .62), (-L * .52, .62), (-L * .60, .54), (-L * .60, .30), (-L * .30, .22)); m.add("frame", plate(s, .30, .05).turn(y=-90), body); m.add("barrel", join(cyl(.10, L * .44, bevel=.02, n=14).turn(x=90).move(0, .44, -L * .78), cyl(.14, .20, bevel=.03, n=14).turn(x=90).move(0, .44, -L * .98)), dark); m.add("bore", cyl(.065, .03, n=12).turn(x=90).move(0, .44, -L * .98 - .11), p.plain("#08090b", .9, False)); m.add("lights", join(*[box(.33, .05, L * .32, .015).move(0, .47, -L * .26)]), accent)
    m.add("sight", join(box(.07, .10, .16, .02).move(0, .67, -L * .46), box(.12, .10, .12, .02).move(0, .67, .22)), dark); m.add("guard", tube(smooth_curve([(0, .22, -.12), (0, -.06, -.16), (0, -.12, -.32), (0, .0, -.46), (0, .24, -.48)], 4), .028, 6), dark); m.add("trigger", box(.05, .20, .05, .015).turn(x=-12).move(0, .10, -.24), accent); m.add("magazine", box(.20, .50, .30, .04).turn(x=-8).move(0, .02, -L * .42), dark); m.grip((0, -.08, .10), second=(0, .10, -L * .42), turn=-90); m.socket("Muzzle", (0, .44, -L * .98 - .14), (0, 0, -1)); m.socket("Tip", (0, .44, -L * .98 - .14), (0, 0, -1)); return m
