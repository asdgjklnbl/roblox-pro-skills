"""The two Roblox bodies as plain round boxes, to judge sizes: what a weapon looks like in the hand, how clothes sit, how big a door is."""
import math
import numpy as np
from shapes import box, ball, _a, rot, join
from render import Item

SKIN = (.87, .70, .53); BLUE = (.24, .38, .62); GREEN = (.36, .47, .30)
R15 = {'Head': (1.16, 1.18, 1.16), 'UpperTorso': (1.943, 1.698, 1.004), 'LowerTorso': (1.991, .401, 1.004), 'UpperArm': (1.001, 1.242, 1.002), 'LowerArm': (1.001, 1.118, 1.002), 'Hand': (.984, .316, 1.028), 'UpperLeg': (.993, 1.363, .973), 'LowerLeg': (.993, 1.301, .973), 'Foot': (1.009, .312, 1.001)}
R6 = {'Head': (1.2, 1.2, 1.2), 'Torso': (2, 2, 1), 'Arm': (1, 2, 1), 'Leg': (1, 2, 1)}


def _chain(kind):
    """name -> (parent, joint point in the parent, joint point in the part, size)"""
    if kind == "R6":
        o = {"Torso": (None, None, None, R6["Torso"]), "Head": ("Torso", (0, 1, 0), (0, -.5, 0), R6["Head"])}
        for n, s in (("Right", 1), ("Left", -1)): o[n + " Arm"] = ("Torso", (s, .5, 0), (-.5 * s, .5, 0), R6["Arm"]); o[n + " Leg"] = ("Torso", (s, -1, 0), (.5 * s, 1, 0), R6["Leg"])
        return o
    o = {"LowerTorso": (None, None, None, R15["LowerTorso"]), "UpperTorso": ("LowerTorso", (0, .2003, 0), (0, -.849, 0), R15["UpperTorso"]), "Head": ("UpperTorso", (0, .849, 0), (0, -.576, 0), R15["Head"])}
    for n, s in (("Right", 1), ("Left", -1)):
        o[n + "UpperArm"] = ("UpperTorso", (.9716 * s, .5975, 0), (-.5005 * s, .4189, 0), R15["UpperArm"]); o[n + "LowerArm"] = (n + "UpperArm", (0, -.355, 0), (0, .2747, 0), R15["LowerArm"]); o[n + "Hand"] = (n + "LowerArm", (0, -.5322, 0), (0, .1316, 0), R15["Hand"])
        o[n + "UpperLeg"] = ("LowerTorso", (.49785 * s, -.2003, 0), (0, .4714, 0), R15["UpperLeg"]); o[n + "LowerLeg"] = (n + "UpperLeg", (0, -.4493, 0), (0, .4133, 0), R15["LowerLeg"]); o[n + "Foot"] = (n + "LowerLeg", (0, -.5965, 0), (0, .106, 0), R15["Foot"])
    return o


POSES = {   # joint turns in degrees (x, y, z). Arm forward = +x
    "stand": {}, "tpose": {"RightArm": (0, 0, 90), "LeftArm": (0, 0, -90)}, "apose": {"RightArm": (0, 0, 28), "LeftArm": (0, 0, -28), "RightLeg": (0, 0, 7), "LeftLeg": (0, 0, -7)},
    "hold": {"RightArm": (52, 0, 6), "RightLowerArm": (22, 0, 0), "LeftArm": (-8, 0, -8)}, "aim": {"RightArm": (90, -4, 0), "LeftArm": (-6, 0, -6)}, "guard": {"RightArm": (78, -22, 0), "RightLowerArm": (18, 0, 0), "LeftArm": (72, 34, 0), "LeftLowerArm": (24, 0, 0)}, "walk": {"RightArm": (-32, 0, 4), "LeftArm": (32, 0, -4), "RightLeg": (28, 0, 0), "LeftLeg": (-28, 0, 0), "LeftLowerLeg": (-22, 0, 0), "RightLowerArm": (16, 0, 0), "LeftLowerArm": (26, 0, 0)}}


def frames(kind="R15", pose="stand"):
    """name -> (R, centre, size), feet on y = 0, looking along -Z"""
    P = POSES[pose] if isinstance(pose, str) else pose; o = {}
    for n, (par, a, b, size) in _chain(kind).items():
        if par is None: o[n] = (np.eye(3), _a([0, 0, 0]), size); continue
        key = n.replace(" ", ""); key = key.replace("UpperArm", "Arm").replace("UpperLeg", "Leg") if "Upper" in key and "Torso" not in key else key; Rp, cp, _ = o[par]; R = Rp @ rot(*P[key]) if key in P else Rp; o[n] = (R, cp + Rp @ _a(a) - R @ _a(b), size)
    low = min((c[1] - np.abs(R[1]) @ _a(s) / 2) for R, c, s in o.values()); return {n: (R, c - [0, low, 0], s) for n, (R, c, s) in o.items()}


def mesh_of(name, size):
    if name == "Head": return box(*size, bevel=.34, n=3).shade(60)
    return box(*size, bevel=.09, n=2).shade(50)


def color_of(name): return SKIN if "Head" in name or "Arm" in name or "Hand" in name else BLUE if "Torso" in name else GREEN


def items(kind="R15", pose="stand", colors=None, face=True):
    o = []
    for n, (R, c, s) in frames(kind, pose).items():
        m = mesh_of(n, s); o.append(Item(m.V, m.F, m.corner_normals(), color=(colors or {}).get(n, color_of(n)), rough=.75).moved(R, c))
        if n == "Head" and face:
            e = join(*[ball(.075, 10, .13, .03).move(x, .06, -s[2] / 2 + .005) for x in (-.22, .22)], box(.34, .05, .03, .01).move(0, -.24, -s[2] / 2 + .005)); o.append(Item(e.V, e.F, e.corner_normals(), color=(.10, .10, .12), rough=.4).moved(R, c))
    return o


def palm(kind="R15", pose="hold", hand="R"):
    """(R, point) of the frame a weapon sits in: the same place the Handle joint uses"""
    n = "Right" if hand == "R" else "Left"; R, c, _ = frames(kind, pose)[n + " Arm" if kind == "R6" else n + "Hand"]; return R, c + R @ _a([0, -1.0 if kind == "R6" else -.12, 0])


def holding(weapon_items, kind="R15", pose="hold", hand="R", at=(0, 0, 0), turn=0):
    """the body with the weapon in its hand. at = the grip point of the weapon"""
    R, c = palm(kind, pose, hand); R = R @ rot(turn, 0, 0); return items(kind, pose) + [i.moved(R, c - R @ _a(at)) for i in weapon_items]
