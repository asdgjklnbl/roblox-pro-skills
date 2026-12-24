"""Scenes: puts models where they belong, lights them, and checks the place like a level designer. No Roblox needed to look at it.

s = Scene("camp", light="sunset", ground="grass", size=90, spawn=(0, 30))
s.path([(0, 30), (0, 4)], width=5)
s.add("house", props.house(), at=(0, -18), face="spawn")          front towards the spawn, stands on the ground by itself
s.add("potion", props.potion(), on="table")                       dropped onto the table top
s.add("torch", props.torch(), against="house", side="front", along=5, up=6)
s.row("fence", props.fence(), (-20, 10), (20, 10));  s.circle("bench", props.bench(), "fire", 7, 3);  s.scatter("tree", [props.tree(seed=i) for i in (1, 2, 3)], 24, gap=7)
s.block("wall", (20, 10, 1), (0, 5, -30), material="Brick");  s.lamp((0, 6, 0));  s.way("spawn", "house");  s.focus("house")
print(s.report());  s.picture("hero");  s.picture("eye");  s.map();  s.save("out")       out/camp.rbxscene for assets/SceneKit.luau

Studs. x goes right, z comes towards you, the front of a thing is -Z, y = 0 is the ground. A character is 5 tall and 4 wide."""
import json, math, os, struct
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import body, export, render, sizes
from paint import rgb
from shapes import _a, box, noise

# ------------------------------------------------------------------------------------------------ light
# view = what the picture maker uses: sky, horizon, ground light, sun colour, sun strength, picture top, picture bottom. clear = how dark an unlit place is for a player (0..1)
def _l(ar, feel, clock, lat, bright, amb, out, view, clear, air, bloom=(.35, 24, 1.4), color=(0, .08, .08, "#ffffff"), rays=.04, spec=.7, diff=.6, expo=0.0, clouds=None, top="#000000"):
    return dict(ar=ar, feel=feel, clock=clock, lat=lat, view=view, clear=clear, haze=air, lighting=dict(Brightness=bright, Ambient=amb, OutdoorAmbient=out, EnvironmentDiffuseScale=diff, EnvironmentSpecularScale=spec, ExposureCompensation=expo, ColorShift_Top=top), bloom=bloom, color=color, rays=rays, clouds=clouds)
LIGHT = dict(  # air = Atmosphere: density, offset, colour, decay, glare, haze
    day=_l("نهار", "clear and friendly, colours read best: simulators, towns, obbies", 14, 20, 3.0, "#46505f", "#8d98a8", ((.55, .72, 1.0), (.85, .9, .95), (.38, .36, .32), (1, .95, .84), 2.6, (.36, .60, .92), (.80, .88, .95)), 1, (.28, .1, "#c7dcf0", "#6b88a8", 0, 1.2), clouds=(.55, .6, "#ffffff")),
    morning=_l("صباح", "soft and calm, long shadows: villages, starts of a story", 7.6, 10, 2.6, "#4a4a5c", "#8f94a6", ((.60, .70, .95), (1.0, .86, .72), (.34, .32, .32), (1, .84, .62), 2.3, (.52, .68, .90), (1.0, .88, .74)), .9, (.34, .15, "#f3dcc4", "#c99a78", .15, 1.8), rays=.09, color=(.02, .05, .06, "#fff6ea"), clouds=(.45, .5, "#fff0e0")),
    sunset=_l("غروب", "warm and dramatic, everything has an edge of light: adventures, boss gates", 17.6, 12, 2.8, "#4a3b52", "#8d6f7d", ((.45, .42, .72), (1.0, .62, .40), (.28, .22, .24), (1, .62, .32), 2.6, (.36, .34, .60), (1.0, .62, .42)), .75, (.36, .2, "#ffb489", "#a24f5c", .5, 2.2), bloom=(.6, 28, 1.2), rays=.14, color=(0, .12, .14, "#fff0e2"), top="#3a1d0a", clouds=(.52, .62, "#ffc9ae")),
    night=_l("ليل", "blue and quiet, warm lamps are what the eye follows: towns at night, camps", 0.2, 20, 1.6, "#2a3048", "#39415e", ((.10, .14, .30), (.14, .18, .32), (.05, .05, .09), (.55, .68, 1), .8, (.03, .04, .11), (.08, .11, .22)), .22, (.30, .0, "#5a6a99", "#1b2038", 0, 1.0), bloom=(.9, 30, .9), rays=0, color=(.02, .12, .02, "#e4ebff"), spec=.5),
    dark=_l("مظلم / رعب", "almost black, fog, only what the lamp touches is seen: horror, dungeons, caves", 0, 0, .4, "#121318", "#15171d", ((.10, .10, .13), (.12, .12, .15), (.05, .05, .06), (.9, .92, 1), .30, (.02, .02, .03), (.06, .06, .08)), .08, (.52, .0, "#23262e", "#08090c", 0, 3.4), bloom=(.7, 26, .9), rays=0, color=(-.01, .16, -.22, "#e9efea"), spec=.25, diff=.2),
    overcast=_l("غائم", "flat and serious, no hard shadows: war, cities, sad scenes", 12.5, 30, 1.6, "#5a5f66", "#9aa0a8", ((.70, .74, .80), (.80, .82, .85), (.36, .36, .36), (.92, .95, 1), .9, (.58, .63, .69), (.76, .79, .82)), .7, (.40, .1, "#b9c0c8", "#7a828c", 0, 2.4), rays=0, color=(0, .06, -.18, "#f2f6fa"), clouds=(.95, .85, "#c9ced6")),
    snow=_l("ثلج", "cold and bright, blue shade: winter maps", 10.5, 48, 2.6, "#5b6c86", "#a5b6cf", ((.70, .82, 1.0), (.90, .95, 1.0), (.62, .68, .78), (1, .96, .90), 1.9, (.62, .76, .92), (.90, .94, .98)), .95, (.42, .2, "#e3eefb", "#a9bfdb", .1, 2.6), color=(.02, .04, -.05, "#f3f8ff"), clouds=(.75, .7, "#f4f8ff")),
    desert=_l("صحراء", "hot, hazy, strong sun: sand maps, ruins", 13.2, 8, 3.4, "#5c4e3e", "#b09a7c", ((.62, .72, .90), (1.0, .88, .66), (.52, .42, .30), (1, .90, .68), 2.8, (.46, .62, .82), (.98, .86, .66)), 1, (.38, .25, "#f0d9b0", "#c79a62", .3, 2.6), color=(.02, .10, .04, "#fff4e0"), rays=.08),
    neon=_l("نيون / مدينة ليل", "dark blue with pink and cyan glow: cyber cities, clubs", 0.5, 20, 1.2, "#241d3d", "#2c2650", ((.14, .10, .34), (.36, .14, .44), (.05, .05, .12), (.62, .60, 1), .55, (.04, .03, .12), (.24, .10, .32)), .24, (.40, .0, "#4b2f7a", "#1a1238", .2, 1.9), bloom=(1.3, 34, .8), rays=0, color=(.02, .18, .22, "#efe6ff"), spec=1.0),
    magic=_l("سحري", "violet dusk with bright glow: wizards, portals, dreams", 18.4, 14, 2.2, "#43356b", "#6d5aa0", ((.42, .34, .82), (.86, .52, .86), (.22, .18, .34), (1, .74, .92), 1.7, (.20, .15, .44), (.74, .46, .78)), .55, (.36, .1, "#b893f0", "#4a2c86", .35, 1.8), bloom=(1.0, 32, 1.0), rays=.08, color=(.02, .12, .18, "#f7ecff"), clouds=(.5, .6, "#e3b8ff")),
    lava=_l("بركان", "black rock and orange light from below: hell, volcanos, final bosses", 0.4, 0, 1.0, "#3b1c14", "#48231a", ((.30, .12, .10), (.80, .30, .14), (.62, .22, .08), (1, .55, .30), .8, (.08, .03, .04), (.46, .16, .08)), .28, (.46, .0, "#7a2a16", "#1c0906", .4, 3.0), bloom=(1.1, 30, .9), rays=0, color=(0, .18, .12, "#ffeadf"), spec=.5),
    indoor=_l("داخل بيت", "warm and close, no sky: houses, shops, lobbies", 13, 20, 1.6, "#6a5f55", "#7d7368", ((.72, .66, .60), (.86, .78, .68), (.44, .38, .32), (1, .90, .74), 1.1, (.30, .27, .25), (.50, .45, .40)), .5, (.12, 0, "#d9c8b4", "#6a5a4a", 0, .4), bloom=(.45, 24, 1.2), rays=0, color=(0, .08, .05, "#fff5e8"), diff=.9))
# How real the light should be. The same hour of the day, answered three ways. What makes light look real: ONE strong source, shadows that are dark but coloured by the sky, white that is never fully white, lamps with the colour of real bulbs, and air you can see
REAL = {
    1: dict(name="game", ar="\u0644\u0639\u0628\u0629", feel="flat and friendly: soft shadows, bright dark sides, strong colours. Simulators, obbies, tycoons", style="Soft", quality=False, amb=1.55, sun=.82, spec=.35, soft=2.6, film=0.0, bounce=.30, sat=.16, con=.02, bloom=1.35, haze=.55, dof=0.0, lamp=1.0, expo=.06),
    2: dict(name="natural", ar="\u0648\u0627\u0642\u0639\u064a \u0639\u0627\u062f\u064a", feel="real shadows, colours still a little stronger than life. Fights, RPG, role play, towns", style="Realistic", quality=False, amb=1.0, sun=1.0, spec=.8, soft=1.0, film=.35, bounce=.35, sat=0.0, con=.04, bloom=1.0, haze=1.0, dof=0.0, lamp=1.15, expo=0.0),
    3: dict(name="real", ar="\u0648\u0627\u0642\u0639\u064a \u0645\u0631\u0629", feel="like a photograph: deep shadows, quiet colours, real lamps, a far away that blurs. Horror, story, showcases, war, cars", style="Realistic", quality=True, amb=.46, sun=1.28, spec=1.0, soft=.75, film=1.0, bounce=.75, sat=-.13, con=.10, bloom=.62, haze=1.25, dof=.16, lamp=1.5, expo=.22)}
def kelvin(k):
    """the colour of a real light: candle 1900, bulb 2700, halogen 3200, morning 4000, noon 5500, cloudy 6800, blue shade 9000 -> (r, g, b)"""
    t = k / 100; c = lambda v: float(np.clip(v / 255, 0, 1)); return _a([c(255 if t <= 66 else 329.7 * (t - 60) ** -.1332), c(99.47 * math.log(t) - 161.1 if t <= 66 else 288.1 * (t - 60) ** -.0755), c(255 if t >= 66 else 0 if t <= 19 else 138.5 * math.log(t - 10) - 305.0)])
LAMP = dict(candle=1900, fire=2000, torch=2050, lantern=2200, bulb=2700, warm=3000, street=2300, shop=4000, office=4600, screen=7500, moon=8500)
def settings(light="day", real=2, look=None):
    """everything Roblox is told for this light at this level: dict(set=Lighting values, air, bloom, color, rays, clouds, dof, lamp)"""
    L, Q = LIGHT[light], REAL[real]; c3 = lambda c: [round(float(v), 4) for v in rgb(c)]; dim = lambda c: [round(float(min(1, v * Q["amb"])), 4) for v in rgb(c)]; li = {k: c3(v) if isinstance(v, str) else v for k, v in L["lighting"].items()}; li["Ambient"], li["OutdoorAmbient"] = dim(L["lighting"]["Ambient"]), dim(L["lighting"]["OutdoorAmbient"]); li["Brightness"] = round(li["Brightness"] * Q["sun"], 3); li["EnvironmentDiffuseScale"] = round(min(1, li["EnvironmentDiffuseScale"] * (1.6 if real == 3 else 1.1 if real == 2 else .6)), 3); li["EnvironmentSpecularScale"] = round(min(1, max(li["EnvironmentSpecularScale"], .4) * (Q["spec"] + .4)), 3); li["ExposureCompensation"] = round(li["ExposureCompensation"] + Q["expo"], 3); li["ShadowSoftness"] = {1: .9, 2: .35, 3: .18}[real] if light != "overcast" else .95; li["PrioritizeLightingQuality"] = Q["quality"]; li.update(ClockTime=L["clock"], GeographicLatitude=L["lat"]); li.update({k: c3(v) if isinstance(v, str) else v for k, v in (look or {}).items() if k != "notes"})
    z = L["haze"]; b = L["bloom"]; c = L["color"]; return dict(name=light, real=real, style=Q["style"], set=li, air=[round(z[0] * (.8 + .2 * Q["haze"]), 3), z[1], c3(z[2]), c3(z[3]), z[4], round(z[5] * Q["haze"], 3)], bloom=[round(b[0] * Q["bloom"], 3), b[1], round(b[2] + (.5 if real == 3 else 0), 3)], color=[c[0], round(c[1] + Q["con"], 3), round(c[2] + Q["sat"], 3), c3(c[3])], rays=round(L["rays"] * (1.0 if real < 3 else .8), 3), clouds=[*L["clouds"][:2], c3(L["clouds"][2])] if L["clouds"] else None, dof=Q["dof"], lamp=round(float(np.clip(1.30 - L["view"][4] * .42, .10, 1)) * (1.0, 1.0, .85)[real - 1], 3))                  # lamps are weak against the sun, as in life
def luau(light="day", real=2):
    """Luau text that gives ANY open place this light (Edit mode), for the user's own map. SceneKit.undo() brings the old one back"""
    def w(v): return "{ " + ", ".join(f"{k} = {w(x)}" for k, x in v.items()) + " }" if isinstance(v, dict) else "{ " + ", ".join(map(w, v)) + " }" if isinstance(v, (list, tuple)) else "nil" if v is None else ("true" if v else "false") if isinstance(v, bool) else json.dumps(v)
    return "local S = require(game.ReplicatedStorage.SceneKit)\nS.light(" + w(settings(light, real)) + ")\nS.lamps(workspace, " + str(round(max(.35, settings(light, real)["lamp"] * REAL[real]["lamp"]), 2)) + ") -- real lamp colours, shadows for the strongest, fires flicker"
GROUND = dict(  # Roblox material, colour, second colour, how patchy
    grass=("Grass", "#5e8f3e", "#77a848", .55), dirt=("Ground", "#7a5a3c", "#937149", .5), sand=("Sand", "#dcc591", "#ebd8a8", .4), snow=("Snow", "#e9f1f8", "#d2e0ee", .4), stone=("Slate", "#77787c", "#8c8d91", .5), concrete=("Concrete", "#9a9b9d", "#a9aaab", .3), asphalt=("Asphalt", "#48494d", "#55565a", .35), wood=("WoodPlanks", "#8a6040", "#9b6f4b", .3), tile=("Marble", "#cfd0d4", "#dcdde0", .2), basalt=("Basalt", "#38343a", "#4a4247", .5), leaves=("LeafyGrass", "#4d7a38", "#648f3f", .55), metal=("DiamondPlate", "#6e737a", "#7d8289", .3))
SOFT = {"grass", "flower", "grass tuft", "leaves"}
def sun_of(clock, lat): a, t = math.radians(lat - 23.5), (clock - 6) / 12 * math.pi; v = _a([math.cos(t) * math.cos(a), math.sin(t) * math.cos(a), math.sin(a)]); return v if v[1] > .02 else _a([-v[0], max(-v[1], .25), -v[2]])   # below the horizon the moon shines from the other side
def _turn(d): a = math.radians(d); return _a([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])                                  # like CFrame.Angles(0, a, 0)


class Thing:
    def __init__(s, name, model, at, turn, scale, **k): s.name, s.model, s.at, s.turn, s.scale = name, model, _a(at), float(turn), float(scale); s.hang = k.get("hang", False) or model.hang; s.use, s.solid, s.sink, s.on, s.group = k.get("use", False), k.get("solid", True), k.get("sink", 0), k.get("on"), k.get("group"); s._g = None
    @property
    def R(s): return _turn(s.turn) * s.scale
    def shape(s):
        """(corners, triangles, is it a door) in the world"""
        if s._g is None or s._g[0] != (tuple(s.at), s.turn, s.scale):
            if not hasattr(s.model, "_low"): P = getattr(s.model, "final", None) or [p["mesh"] for p in s.model.pieces]; k = np.cumsum([0] + [len(m.V) for m in P]); s.model._low = np.vstack([m.V for m in P]), np.vstack([m.F + o for m, o in zip(P, k)]), np.concatenate([np.full(len(m.F), q["unit"] in ("Door", "Lid")) for m, q in zip(P, s.model.pieces)])
            V, F, D = s.model._low; s._g = ((tuple(s.at), s.turn, s.scale), V @ s.R.T + s.at, F, D)
        return s._g[1:]
    @property
    def box(s): V = s.shape()[0]; return V.min(0), V.max(0)
    @property
    def front(s): return _turn(s.turn) @ _a([0, 0, -1])


class Scene:
    def __init__(s, name, light="day", ground="grass", size=80, spawn=(0, 0), seed=1, real=2, plan=1.0):
        """real: how true to life the light is. plan: the numbers you write for places, paths and the ground are multiplied by this (a small sketch becomes a map of real size)"""
        s.plan = float(plan); size = size * s.plan if np.isscalar(size) else tuple(v * s.plan for v in size); spawn = [v * s.plan for v in spawn]
        s.real = real                                                                                 # 1 game, 2 natural, 3 like a photograph
        s.name, s.light, s.ground, s.w = name, light, ground, (size, size) if np.isscalar(size) else tuple(size); s.spawn = _a([spawn[0], 0, spawn[-1]]); s.g = np.random.default_rng(seed); s.seed = seed
        s.things, s.blocks, s.lamps, s.paths, s.ways, s.effects, s.look, s._focus = [], [], [], [], [], [], {}, None; s.back = None
        if light not in LIGHT: raise ValueError(f"light is one of {', '.join(LIGHT)}")
    # ---- finding places
    def __getitem__(s, n):
        for t in s.things + s.blocks:
            if (t.name if isinstance(t, Thing) else t["name"]) == n: return t
        raise KeyError(f"nothing is called '{n}'. There are: " + ", ".join(sorted({t.name for t in s.things} | {b['name'] for b in s.blocks})))
    def _bounds(s, n):
        t = s[n]
        if isinstance(t, Thing): return t.box
        h = np.abs(_turn(t["turn"])) @ (_a(t["size"]) / 2); return _a(t["at"]) - h, _a(t["at"]) + h
    def spot(s, p):
        """a name, "spawn", (x, z) or (x, y, z) -> a point"""
        if isinstance(p, str):
            if p == "spawn": return s.spawn.copy()
            lo, hi = s._bounds(p); return _a([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
        k = 1.0 if isinstance(p, np.ndarray) else s.plan; p = [float(v) * k for v in p]; return _a([p[0], 0, p[1]] if len(p) == 2 else p)
    def _free(s, name):
        """the first keeps its name, the next ones are called tree2, tree3 ..."""
        names = {t.name for t in s.things} | {b["name"] for b in s.blocks}; k = 2; n = name
        while n in names: n = f"{name}{k}"; k += 1
        return n

    # ---- putting things
    def add(s, name, model, at=None, face=None, turn=None, scale=1.0, on=None, against=None, side="front", along=0.0, up=0.0, beside=None, gap=.4, use=False, solid=True, sink=0.0, hang=False, group=None):
        """at: (x, z) on the ground, (x, y, z) exactly there. face: a name, "spawn", a point, or degrees (0 looks to -Z, 90 to -X). turn: more degrees on top.
        on: stands on that thing (at = shift on it). against: its back touches that side (front back left right) of a thing or block; along = shift sideways, up = height (then it hangs).
        beside: next to a thing, on `side`, with a `gap`. sink: how deep it goes into the ground (rocks, trees). use: players walk up to it, so its front must stay free"""
        dirs = {"front": _a([0, 0, -1]), "back": _a([0, 0, 1]), "left": _a([-1, 0, 0]), "right": _a([1, 0, 0])}; t = Thing(s._free(name), model, (0, 0, 0), 0, scale, use=use, solid=solid, sink=sink, on=on, hang=hang or bool(against and up), group=group)
        if against or beside:
            o = s[against or beside]; base = o.turn if isinstance(o, Thing) else o["turn"]; n = _turn(base) @ dirs[side]; yaw = math.degrees(math.atan2(-n[0], -n[2])) if against else base; V = o.shape()[0] if isinstance(o, Thing) else s._corners(o); lo, hi = s._bounds(against or beside); c = (lo + hi) / 2; r = _turn(math.degrees(math.atan2(-n[0], -n[2]))) @ _a([1, 0, 0])
            t.turn = yaw + (turn or 0); mine = t.shape()[0]; mid = (mine.min(0) + mine.max(0)) / 2; reach = (V @ n).max()
            if against and up and isinstance(o, Thing):                                                     # the wall itself, not the eaves above it
                P = s._points(o, 6000)[0]; near = P[(np.abs(P @ r - (c @ r + along)) < .9) & (np.abs(P[:, 1] - lo[1] - up) < .9)]; reach = (near @ n).max() if len(near) else reach
            t.at = r * (c @ r + along - (mid @ r if abs(along) + 1 else 0)) + n * (reach + (0 if against else gap) - (mine @ n).min()); t.at[1] = lo[1] + up if up else s._ground(t)
        else:
            p = s.spot(on) if on and at is None else s.spot(at if at is not None else (0, 0)); p = s.spot(on) + p * _a([1, 0, 1]) if on and at is not None else p; t.at = p
            if face is not None: t.turn = float(face) if np.isscalar(face) and not isinstance(face, str) else (lambda d: math.degrees(math.atan2(-d[0], -d[2])))(s.spot(face) - p)
            t.turn += turn or 0
            if on: t.at[1] = s._ground(t, only=on)
            elif at is None or len(at) == 2 or isinstance(at, str): t.at[1] = s._ground(t, blocks=True) - sink
        s.things.append(t); return t
    def row(s, name, model, a, b, n=None, gap=0.0, face=None, turn=0, **k):
        """things side by side from a to b. n = how many, otherwise as many as fit. They stand along the line (a fence), unless face says something else"""
        a, b = s.spot(a), s.spot(b); L = np.linalg.norm(b - a); d = (b - a) / max(L, 1e-9); w = (model.size[0] if not isinstance(model, (list, tuple)) else model[0].size[0]) * k.get("scale", 1); n = n or max(1, int(L / (w + gap) + .12)); yaw = math.degrees(math.atan2(-d[2], d[0])); M = model if isinstance(model, (list, tuple)) else [model]
        return [s.add(name, M[i % len(M)], (a + d * L * ((i + .5) / n))[[0, 2]], face=yaw + turn if face is None else face, group=name, **k) for i in range(n)]
    def circle(s, name, model, center, r, n, face="in", start=0, **k):
        """things round a point. face: "in", "out" or anything add() takes"""
        c = s.spot(center); M = model if isinstance(model, (list, tuple)) else [model]; o = []
        for i in range(n): a = math.radians(start + 360 * i / n); p = c + r * s.plan * _a([math.sin(a), 0, math.cos(a)]); o.append(s.add(name, M[i % len(M)], p[[0, 2]], face=(c if face == "in" else 2 * p - c)[[0, 2]] if face in ("in", "out") else face, group=name, **k))
        return o
    def scatter(s, name, models, n, area=None, gap=2.0, clear=2.5, scale=(.85, 1.2), sink=.1, edge=None, clump=.45, **k):
        """n things like nature does it: turned and sized by chance, in loose groups, never on paths, ways, the spawn or other things.
        area: (x0, z0, x1, z1), default the whole ground. edge = 12: only in a border of 12 studs (a forest round a village). gap: free space between their feet. clear: how far they stay from paths"""
        M = models if isinstance(models, (list, tuple)) else [models]; W = _a(s.w) / 2 - 1; x0, z0, x1, z1 = [v * s.plan for v in area] if area else (-W[0], -W[1], W[0], W[1]); edge = edge and edge * s.plan; out = []; tries = 0; seeds = []
        feet = lambda t: (lambda V: (lambda lo, hi: ((lo + hi) / 2, max(hi[0] - lo[0], hi[2] - lo[2]) / 2 * (1.38 if t.model.kind == "building" else 1)))(V.min(0), V.max(0)))((lambda V: V[V[:, 1] < V[:, 1].min() + (99 if t.model.kind == "building" else 5.2)])(t.shape()[0])); old = [feet(t) for t in s.things] + [((lo + hi) / 2, float(np.linalg.norm((hi - lo)[[0, 2]]) / 2)) for lo, hi in (s._bounds(b["name"]) for b in s.blocks if b["solid"])]
        while len(out) < n and tries < n * 60:
            tries += 1; p = _a([s.g.uniform(x0, x1), 0, s.g.uniform(z0, z1)])
            if seeds and s.g.random() < clump: q = seeds[s.g.integers(len(seeds))]; p = q + _a([s.g.normal(0, gap * 1.9), 0, s.g.normal(0, gap * 1.9)])
            if not (x0 <= p[0] <= x1 and z0 <= p[2] <= z1) or (edge and max(abs(p[0]) - W[0], abs(p[2]) - W[1]) < -edge) or np.linalg.norm(p - s.spawn) < 5 + clear or any(_off(p, w["points"]) < w["width"] / 2 + clear for w in s.paths): continue
            t = Thing(s._free(name), M[int(s.g.integers(len(M)))], p, s.g.uniform(0, 360), s.g.uniform(*scale), sink=sink, group=name, solid=k.get("solid", True)); c, r = feet(t)
            if any(np.linalg.norm((c - a)[[0, 2]]) < r + b + (gap if i >= len(old) - len(out) else min(gap, 1)) for i, (a, b) in enumerate(old)): continue
            t.at[1] = s._ground(t, blocks=True) - sink * t.scale; s.things.append(t); out.append(t); old.append((c, r)); seeds.append(p)
        if len(out) < n: s.look.setdefault("notes", []).append(f"only {len(out)} of {n} '{name}' found a free place")
        return out
    def block(s, name, size, at, color="#8a8d92", material="SmoothPlastic", turn=0, solid=True, clear=0.0): s.blocks.append(dict(name=s._free(name), size=[float(v) for v in size], at=[float(v) for v in (at if len(at) == 3 else (at[0], size[1] / 2, at[1]))], color=color, material=material, turn=turn, solid=solid, clear=clear)); return s.blocks[-1]
    def path(s, points, width=5, ground="dirt"): s.paths.append(dict(points=[s.spot(p) for p in points], width=width * s.plan ** .8, ground=ground)); return s
    def way(s, a, b): s.ways.append((a, b)); return s                                                  # players must be able to walk from a to b
    def lamp(s, at, color="#ffd29a", bright=1.6, reach=18, kind="point"): s.lamps.append(dict(at=[float(v) for v in at], color=color, bright=bright, reach=reach, kind=kind)); return s
    def effect(s, name, at): s.effects.append((name, [float(v) for v in s.spot(at)])); return s
    def far(s, kind="hills", height=None, seed=1):
        """land beyond the map: hills mountains forest sea city dunes. Without it a map ends like a cut cake"""
        import wild
        s.back = wild.horizon(s.w, kind, height or max(s.w) * (.36 if kind != "mountains" else .42), seed, GROUND[s.ground][1]); return s
    def focus(s, name): s._focus = name; return s                                                      # what the eye should find first
    def tune(s, **k): s.look.update(k); return s                                                       # own values over the light: tune(Brightness=2.4, ClockTime=16)

    # ---- geometry
    def _corners(s, b): h = _a(b["size"]) / 2; return _a([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * h @ _turn(b["turn"]).T + _a(b["at"])
    def _points(s, t, per=0, dense=.45):
        """points all over the skin of a thing -> (points, door?)"""
        V, F, D = t.shape(); T = V[F]; A = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2; n = per or int(np.clip(A.sum() / dense ** 2, 200, 26000)); g = np.random.default_rng(3); i = g.choice(len(F), n, p=A / A.sum()); u, v = np.sqrt(g.random(n)), g.random(n); return T[i, 0] * (1 - u)[:, None] + T[i, 1] * (u * (1 - v))[:, None] + T[i, 2] * (u * v)[:, None], D[i]
    def _ground(s, t, only=None, blocks=False):
        """the height at which it comes to rest on what is below it"""
        V, F, _ = t.shape(); V = V - _a([0, t.at[1], 0]); lo, hi = V.min(0), V.max(0); rest = -lo[1] if only is None else -1e9; o = [q for q in s.things if q.name == only] if only else []; bl = [b for b in s.blocks if (b["name"] == only if only else blocks)]
        if not o and not bl: return float(rest)
        for V2, F2 in [q.shape()[:2] for q in o] + [(lambda m: (m.V @ _turn(b["turn"]).T + _a(b["at"]), m.F))(box(*b["size"])) for b in bl]:
            g = _gap(V, F, V2, F2)
            if g is not None: rest = max(rest, g)
        return float(rest if rest > -1e8 else -lo[1])

    # ---- looking
    def finish(s, texture=None):
        L = [m for m in dict.fromkeys([t.model for t in s.things] + ([s.back] if s.back else [])) if not hasattr(m, "parts")]
        import model
        [m.finish(texture) for m in L] if texture else model.paint_all(L)
        return s
    def _floor(s, n=1024):
        """the painted ground with its paths, for the picture"""
        _, a, b, how = GROUND[s.ground]; W = s.w; x, z = np.meshgrid((np.arange(n) + .5) / n * W[0] - W[0] / 2, (np.arange(n) + .5) / n * W[1] - W[1] / 2); P = np.stack([x.ravel(), 0 * x.ravel(), z.ravel()], 1); sm = P[:, [0, 2]].reshape(n, n, 2)[::4, ::4].reshape(-1, 2); Q = np.c_[sm[:, 0], 0 * sm[:, 0], sm[:, 1]]; up = lambda v: np.asarray(Image.fromarray(v.reshape(n // 4, n // 4).astype(np.float32)).resize((n, n), Image.BICUBIC))
        big = up(noise(Q, 9.0, s.seed, 3)); g = np.random.default_rng(s.seed); fine = g.normal(0, 1, (n, n)).astype(np.float32); fine = fine + np.roll(fine, 1, 0) + np.roll(fine, 1, 1) + np.roll(fine, (1, 1), (0, 1)); fine = fine / max(fine.std(), 1e-6); m = np.clip(.5 + big * how * 1.6, 0, 1)[..., None]; C = rgb(a) * (1 - m) + rgb(b) * m; C = C * (1 + .055 * fine[..., None]) * .86
        for p in s.paths: d = np.min([_seg(sm[:, 0], sm[:, 1], p["points"][i], p["points"][i + 1]) for i in range(len(p["points"]) - 1)], 0); d = up(d) + big * 1.1; k = np.clip((p["width"] / 2 - d) / .7 + .5, 0, 1)[..., None]; c = rgb(GROUND[p["ground"]][1]); C = C * (1 - k) + c * (1 + .07 * fine[..., None] + .16 * big[..., None]) * k
        k = 44; gx, gz = np.meshgrid(np.linspace(-.5, .5, k + 1), np.linspace(-.5, .5, k + 1)); V = np.stack([gx.ravel() * W[0], 0 * gx.ravel() - .005, gz.ravel() * W[1]], 1); i = (np.arange(k)[:, None] * (k + 1) + np.arange(k)[None]).ravel(); F = np.vstack([np.c_[i, i + k + 1, i + 1], np.c_[i + 1, i + k + 1, i + k + 2]]); uv = np.stack([gx.ravel() + .5, .5 - gz.ravel()], 1)[F]; return render.Item(V, F, np.tile(_a([0, 1.0, 0]), (len(F), 3, 1)), uv, dict(color=C.clip(0, 1).astype(np.float32)), rough=.92)
    def items(s, people=True, without=()):
        s.finish(); s._fl = getattr(s, "_fl", None) or s._floor(); back = s.back.items() if s.back else []; [setattr(i, "far", True) for i in back]; out = [s._fl] + back; same = {}
        for t in s.things: t.name in without or same.setdefault(id(t.model), []).append(t)
        for L in same.values():
            for it in L[0].model.items():                                                              # all copies of a model are painted at once
                n = len(it.V); V = np.vstack([it.V @ t.R.T + t.at for t in L]); F = np.vstack([it.F + i * n for i in range(len(L))]); N = np.vstack([it.N @ _turn(t.turn).T for t in L]); out.append(render.Item(V, F, N, np.vstack([it.uv] * len(L)), it.maps, clear=it.clear, rough=it.rough))
        for b in s.blocks: m = box(*b["size"], bevel=.04); out.append(render.Item(m.V, m.F, m.corner_normals(), color=rgb(b["color"]), rough=.35 if "etal" in b["material"] else .85, clear=b["clear"], glow=1.0 if b["material"] == "Neon" else 0).moved(_turn(b["turn"]), b["at"]))
        if people: out += [i.moved(_turn(math.degrees(math.atan2(-d[0], -d[2]))), s.spawn + _a([0, 3 if s._r6 else 0, 0]) - _a([0, s._sole, 0])) for d in [s._ahead()] for i in s._man()]
        return out
    _r6, _sole = False, 0.0
    def _man(s):
        try: import art; I = art._body(dict(art.HEROES["kid"], pose="stand", weapon=None)); I = [i.moved(np.eye(3), (0, 0, 0)) for i in I]
        except Exception: I = body.items("R15")
        s._sole = min(i.V[:, 1].min() for i in I); return I
    def _ahead(s): d = (s.spot(s._focus) if s._focus else _a([0, 0, 0])) - s.spawn; return d if np.linalg.norm(d[[0, 2]]) > .5 else _a([0, 0, -1.0])
    def _best(s, c, R):
        """from where the whole place is seen best: no crown of a tree in front of what matters"""
        big = [(lambda V: (V.min(0), V.max(0)))(s._points(t, 300, 0)[0]) for t in s.things if t.model.kind == "scenery" and t.model.size[1] * t.scale > 8]; want = [t.at + _a([0, min(6, t.model.size[1] * t.scale * .5), 0]) for t in s.things if t.model.kind != "scenery"] + [_a([s.spawn[0], 3, s.spawn[2]])]; sg = 1 if s.spawn[2] >= 0 else -1; best = (-1, None)
        for i, (a, h) in enumerate([(34.5, .62), (34.5, .85), (-34.5, .62), (-34.5, .85), (0, .75), (62, .75), (-62, .75), (150, .75), (-150, .75), (34.5, 1.2), (-34.5, 1.2)]):
            d = _a([math.sin(math.radians(a)) * .97, h, math.cos(math.radians(a)) * .97 * sg]); d = d / np.linalg.norm(d) * R * 2.0; e = c + d; free = 0
            for w in want:
                v = w - e; hit = False
                for lo, hi in big:
                    with np.errstate(all="ignore"): t0, t1 = (lo - e) / v, (hi - e) / v
                    if max(np.minimum(t0, t1).max(), 0) < min(np.maximum(t0, t1).min(), .97): hit = True; break
                free += not hit
            q = free / max(1, len(want)) - i * .012
            if q > best[0]: best = (q, d)
        return best[1]
    def picture(s, view="hero", size=(960, 600), people=True, items=None):
        """view: hero (from above, all of it), eye (behind the player at the spawn), top, or ((x, y, z) camera, (x, y, z) looks at)"""
        L = LIGHT["day" if view == "top" else s.light]; lamps = [(_a(q["at"]), rgb(q["color"]), q["bright"] * 1.5, q["reach"]) for q in s.lamps] + [(t.R @ _a(l["at"]) + t.at, l["color"], l["bright"] * 1.5, l["reach"] * t.scale) for t in s.things for l in t.model.lamps]; R = max(s.w) / 2
        if view == "hero": c = _a([0, 2, 0]); far_ = 2.6; eye = c + s._best(c, R); fov = 42
        elif view == "top": c = _a([0, 0, 0]); eye = _a([0, R * 2.72, .01]); fov = 42
        elif view == "eye": d = s._ahead(); d = d / np.linalg.norm(d); eye = s.spawn - d * 11 + _a([0, 7.5, 0]); c = s.spawn + d * 8 + _a([0, 4, 0]); fov = 62
        else: eye, c = _a(view[0]), _a(view[1]); fov = 60
        if view == "eye":                                                                             # the game camera never sits inside a tree
            P = {t.name: s._points(t, 500, 0)[0] for t in s.things if np.linalg.norm((t.at - eye)[[0, 2]]) < 26}; k = {n: np.clip((q - eye) @ d, -3, 10.0) for n, q in P.items()}; shut = [n for n, q in P.items() if np.linalg.norm(q - eye - k[n][:, None] * d, axis=1).min() < 3]; items = s.items(people, shut) if shut else items
        I = items or s.items(people); lamps = sorted(lamps, key=lambda l: np.linalg.norm(l[0] - c))[:14]; v = eye - c; D = np.linalg.norm(v); yaw, pitch = math.degrees(math.atan2(v[0], -v[2])), math.degrees(math.asin(np.clip(v[1] / D, -1, 1))); H = size[1] * 2; hor = .5 - math.tan(math.radians(pitch)) / math.tan(math.radians(fov / 2)) * -.5 if abs(pitch) < 60 else -9
        y = (np.arange(H) + .5) / H; k = np.clip((hor - y) / .55, 0, 1)[:, None] ** .7; V = L["view"]; bg = _sky(yaw, pitch, fov, size, L, s.seed) if view != "top" else _a(V[6]) * (1 - k) + _a(V[5]) * k; dens = L["haze"][0]
        Q = REAL[s.real]; far_ = 2.6 if view == "hero" else 1.0; V2 = (*(tuple(_a(V[i]) * (.35 + .65 * Q["amb"])) for i in range(3)), V[3], V[4] * Q["sun"] * (1.0 if s.real < 3 else 1.1), V[5], V[6]); day_ = float(np.clip(1.30 - V[4] * .42, .10, 1)); lamps = [(a_, c_, b_ * day_ * (.62, .62, .74)[s.real - 1], r_ * (1, 1, 1.25)[s.real - 1]) for a_, c_, b_, r_ in lamps]; sun = sun_of(L["clock"], L["lat"])
        im, dep = render.picture(I, yaw, pitch, size, center=c, span=2 * D * math.tan(math.radians(fov / 2)) / 1.10, raw_light=V2, sun=sun, lamps=lamps, ground=False, fov=fov, bg=bg, light="day", exposure=(1.06 * (1 - Q["film"]) + .80 * Q["film"]) * (1.0 if V[4] > 1 else 1.12), focus=(s.spawn + (c - eye) * _a([1, 0, 1]) / max(np.linalg.norm((c - eye)[[0, 2]]), 1e-6) * 34, 74) if view == "eye" else (_a([0, 0, 0]), R * 1.35), fog=None if view == "top" else (_a(V[6]) ** 2.2, 1100 * far_ * (1 - dens) ** 2 * (.35 if s.light == "dark" else 1) / (.6 + .4 * Q["haze"])), soft=Q["soft"] * (3 if s.light == "overcast" else 1), bounce=Q["bounce"], film=Q["film"], returns="depth")
        if view != "top":
            A = np.asarray(im, np.float32) / 255; B = render.look(yaw, pitch); f = size[1] / 2 / math.tan(math.radians(fov / 2)); q = sun @ B
            if L["rays"] > 0 and q[2] < -.05:                                                          # shafts of light: the bright sky is drawn out away from the sun
                sx, sy = size[0] / 2 + q[0] / -q[2] * f, size[1] / 2 - q[1] / -q[2] * f; sky_ = np.where(np.isinf(dep), 1, 0)[..., None] * np.clip(A - .55, 0, 1) * 1.4; small = Image.fromarray((sky_ * 255).clip(0, 255).astype(np.uint8)).resize((size[0] // 2, size[1] // 2)); acc = np.zeros((size[1] // 2, size[0] // 2, 3), np.float32); n = 20
                for i in range(n): k_ = 1 - .75 * i / n; acc += np.asarray(small.transform(small.size, Image.AFFINE, (k_, 0, sx / 2 * (1 - k_), 0, k_, sy / 2 * (1 - k_)), Image.BILINEAR), np.float32) / 255 * (1 - i / n)
                near = np.exp(-(((np.arange(size[0])[None] - sx) ** 2 + (np.arange(size[1])[:, None] - sy) ** 2) / (size[0] * .55) ** 2))[..., None]; A = A + np.asarray(Image.fromarray((acc / n * 2 * 255).clip(0, 255).astype(np.uint8)).resize(size, Image.BICUBIC), np.float32) / 255 * near * L["rays"] * 7 * rgb(L["color"][3])
            if Q["dof"] and view == "eye":
                bl = np.asarray(Image.fromarray((A.clip(0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(size[0] / 620)), np.float32) / 255; k_ = np.clip((np.where(np.isinf(dep), 999, dep) - 55) / 90, 0, 1)[..., None]; A = A * (1 - k_) + bl * k_
            im = Image.fromarray((A.clip(0, 1) * 255 + .5).astype(np.uint8))
        im = grade(im, L, s.real)
        if s.effects:
            import fx
            B = render.look(yaw, pitch); f = size[1] / 2 / math.tan(math.radians(fov / 2)); A = np.asarray(im, np.float32) / 255; A = A.copy()
            for n, at in s.effects:
                if n not in fx.READY: continue
                e = fx.READY[n](); w = max(4.0, float(e.view())); q = (_a(at) + _a([0, w * .28, 0]) - c) @ B; z = D - q[2]; r = int(w * f / z / 2) if z > 1 else 0
                if not 3 < r < 900: continue
                g = np.asarray(e.frame(min(.6, e.length * .5), size=2 * r, view=w, back=(0, 0, 0), center=(0, w * .28), figure=False), np.float32)[..., :3] / 255; g = (g - .035).clip(0); x, y = int(size[0] / 2 + q[0] * f / z), int(size[1] / 2 - q[1] * f / z); X0, Y0, X1, Y1 = max(0, x - r), max(0, y - r), min(size[0], x + r), min(size[1], y + r)
                if X1 > X0 and Y1 > Y0: g = g[Y0 - y + r:Y1 - y + r, X0 - x + r:X1 - x + r]; A[Y0:Y1, X0:X1] = 1 - (1 - A[Y0:Y1, X0:X1]) * (1 - g)
            im = Image.fromarray((A.clip(0, 1) * 255 + .5).astype(np.uint8))
        return im
    def map(s, size=900, items=None):
        """from above with names, the free ways (blue) and what a player cannot reach (red)"""
        im = s.picture("top", (size, size), items=items, people=False).convert("RGBA"); R = max(s.w) / 2; f = size / 2 / math.tan(math.radians(21)); px = lambda p: (size / 2 + p[0] / (R * 2.72 - p[1]) * f, size / 2 + p[2] / (R * 2.72 - p[1]) * f); W = s.walk(); lay = np.zeros((*W["reach"].shape, 4), np.uint8); lay[W["free"] & ~W["reach"]] = (235, 50, 50, 120); a, b = px((-s.w[0] / 2, 0, -s.w[1] / 2)), px((s.w[0] / 2, 0, s.w[1] / 2)); q = Image.fromarray(lay).resize((max(1, int(b[0] - a[0])), max(1, int(b[1] - a[1]))), Image.NEAREST); im.alpha_composite(q, (max(0, int(a[0])), max(0, int(a[1])))); d = ImageDraw.Draw(im)
        for w in s.ways:
            P = s._route(W, s.spot(w[0]), w[1])
            if P is not None: d.line([px(p) for p in P], fill=(60, 170, 255, 255), width=4)
        said = set()
        for t in s.things:
            if t.group in said: continue
            said.add(t.group or t.name); x, y = px(t.at); d.text((x, y), t.name, font=render.font(13, True), fill=(255, 255, 255), stroke_width=2, stroke_fill=(15, 17, 22), anchor="mm")
        x, y = px(s.spawn); d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=(255, 220, 60), outline=(20, 20, 20), width=2); return im.convert("RGB")
    def sheet(s):
        I = s.items()
        with ThreadPoolExecutor(__import__("deps").hands(2)) as ex: return render.tiles(list(ex.map(lambda v: s.picture(v, (900, 560), items=I), ("hero", "eye"))), 1)

    # ---- walking
    def walk(s, cell=None):
        """where a character (2 wide, 5 tall, steps of 2) can stand and what it reaches from the spawn"""
        cell = cell or (.5 if max(s.w) < 170 else .8); nx, nz = int(s.w[0] / cell), int(s.w[1] / cell); X, Z = np.meshgrid((np.arange(nx) + .5) * cell - s.w[0] / 2, (np.arange(nz) + .5) * cell - s.w[1] / 2); floor = np.zeros((nz, nx)); wall = np.zeros((nz, nx), bool)
        for b in sorted((b for b in s.blocks if b["solid"]), key=lambda b: b["at"][1]):
            q = np.stack([X - b["at"][0], 0 * X, Z - b["at"][2]], -1) @ _turn(b["turn"]); inn = (np.abs(q[..., 0]) < b["size"][0] / 2) & (np.abs(q[..., 2]) < b["size"][2] / 2); top, low = b["at"][1] + b["size"][1] / 2, b["at"][1] - b["size"][1] / 2; floor = np.where(inn & (low < floor + 5) & (top > floor), top, floor)
        put = lambda P: (((P[:, 2] + s.w[1] / 2) / cell).astype(int), ((P[:, 0] + s.w[0] / 2) / cell).astype(int))
        for t in s.things:
            if not t.solid or t.box[1][1] < t.at[1] + .9 and t.model.kind == "scenery": continue
            P, D = s._points(t); i, j = put(P); ok = ~D & (i >= 0) & (j >= 0) & (i < nz) & (j < nx); i, j, y = i[ok], j[ok], P[ok, 1]; h = y - floor[i, j]; hit = (h > 2.2) & (h < 5.0); wall[i[hit], j[hit]] = True; low = (h > .35) & (h <= 2.2)
            if t.box[1][1] - t.at[1] <= 2.2 and low.any(): np.maximum.at(floor, (i[low], j[low]), y[low])
        fat = wall.copy(); r = int(round(1.0 / cell))
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if a * a + b * b <= r * r + .5: fat |= _shift(wall, a, b, False)
        free = ~fat; reach = np.zeros_like(free); step = np.full(free.shape, -1, int); i, j = [int(np.clip(v[0], 0, m - 1)) for v, m in zip(put(s.spawn[None]), (nz, nx))]; reach[i, j] = True; step[i, j] = 0; k = 0; jump = False
        while True:
            k += 1; new = np.zeros_like(reach)
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)): new |= _shift(reach, a, b, False) & (floor - _shift(floor, a, b, 1e9) < 2.3)
            new &= free & ~reach
            if not new.any(): break
            reach |= new; step[new] = k
        return dict(free=free, reach=reach, floor=floor, step=step, cell=cell, start=bool(free[i, j]), put=put)
    def _near(s, W, target, r=3.0):
        """the reached cell closest to a target -> (cell, distance)"""
        t = None
        if isinstance(target, str) and target != "spawn":
            lo, hi = s._bounds(target); t = s[target]
            if isinstance(t, Thing) and "Door" in t.model.units: p = t.R @ _a(t.model.units["Door"]["pivot"]) + t.at + t.front * 2.0; lo = hi = p
            elif isinstance(t, Thing) and t.use: p = (lo + hi) / 2; p = p + t.front * (np.abs(t.front) @ ((hi - lo) / 2) + 1.6); lo = hi = p
        else: lo = hi = s.spot(target)
        i, j = np.nonzero(W["reach"]); c = W["cell"]; x, z = (j + .5) * c - s.w[0] / 2, (i + .5) * c - s.w[1] / 2; d = np.hypot(np.maximum(np.maximum(lo[0] - x, x - hi[0]), 0), np.maximum(np.maximum(lo[2] - z, z - hi[2]), 0))
        if not len(d): return None, 1e9
        k = int(np.argmin(d + W["step"][i, j] * 1e-4)); return (i[k], j[k]), float(d[k])
    def _route(s, W, a, target):
        q, d = s._near(W, target)
        if q is None or d > 3.0: return None
        c = W["cell"]; P = [q]; S = W["step"]
        while S[P[-1]] > 0:
            i, j = P[-1]; P.append(min(((i + u, j + v) for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= i + u < S.shape[0] and 0 <= j + v < S.shape[1] and S[i + u, j + v] >= 0), key=lambda n: S[n]))
        return [_a([(j + .5) * c - s.w[0] / 2, W["floor"][i, j], (i + .5) * c - s.w[1] / 2]) for i, j in P]
    def bright(s, P):
        """how well a player sees at these points, 0 black .. 1 day"""
        P = np.atleast_2d(P); L = np.full(len(P), LIGHT[s.light]["clear"], float)
        for at, b, r in [(_a(q["at"]), q["bright"], q["reach"]) for q in s.lamps] + [(t.R @ _a(l["at"]) + t.at, l["bright"], l["reach"] * t.scale) for t in s.things for l in t.model.lamps]: L += b * (1 - (np.linalg.norm(P + _a([0, 2, 0]) - at, axis=1) / r).clip(0, 1)) ** 2 * .55
        return L.clip(0, 1)

    # ---- the check
    def check(s):
        """-> dict(score, fails, warns, hints, facts)"""
        bad, warn, hint, F = [], [], list(s.look.get("notes", [])), {}; one = lambda t: f"'{t.name}'"; W2 = _a([s.w[0] / 2, 1e9, s.w[1] / 2]); B = {b["name"]: s._bounds(b["name"]) for b in s.blocks}
        for t in s.things:
            lo, hi = t.box; h = hi[1] - lo[1]
            if (hi < -W2).any() or (lo > W2).any(): bad.append(f"{one(t)} stands outside the ground")
            elif ((lo + hi) / 2 < -W2).any() or ((lo + hi) / 2 > W2).any(): warn.append(f"{one(t)} hangs over the edge of the ground")
            V, Fc, _ = t.shape(); gaps, held = [], []
            for V2, F2 in [(_a([[-W2[0], 0, -W2[2]], [-W2[0], 0, W2[2]], [W2[0], 0, W2[2]], [W2[0], 0, -W2[2]]]), np.array([[0, 1, 2], [0, 2, 3]]))] + [q.shape()[:2] for q in s.things if q is not t and _touch(q.box, (lo - _a([0, 60, 0]), hi))] + [(lambda m: (m.V @ _turn(b["turn"]).T + _a(b["at"]), m.F))(box(*b["size"])) for b in s.blocks if _touch(B[b["name"]], (lo - _a([0, 60, 0]), hi))]:
                g, k = _gap(V, Fc, V2, F2, True)
                if g is not None: gaps.append(-g); held.append(k)
            if t.hang:
                near = any(_touch((lo - .3, hi + .3), q.box) for q in s.things if q is not t) or any(_touch((lo - .3, hi + .3), b) for b in B.values())
                if not near: bad.append(f"{one(t)} hangs in the air: nothing is behind it. add(..., against=, side=, up=)")
            elif gaps:
                g = min(gaps, key=abs) if min(gaps) > -.02 else max([q for q in gaps if q <= .02], default=min(gaps)); g = min(q for q in gaps) if min(gaps) > .02 else g
                if g > .12: bad.append(f"{one(t)} floats {g:.2f} studs above what is below it")
                deep = -gaps[0]; may = max(t.sink * t.scale + .12, .35 * h if t.model.kind == "scenery" and h < 6 else .12 * h if t.model.kind == "scenery" else .2)
                if deep > may: bad.append(f"{one(t)} is {deep:.2f} studs deep in the ground")
                if g <= .12 and max(held) < .30: warn.append(f"{one(t)} stands on its edge only ({max(held):.0%} of its base is held)")
            k = t.model.kind; odd = sizes.judge(t.name, h) if not t.hang else None; odd and warn.append(odd + ". scale= or a model of the real size (sizes.py)")
            if k in ("prop", "building", "weapon", "armor") and not .7 <= t.scale <= 1.5: warn.append(f"{one(t)} is scaled by {t.scale:.2f}: it was made to fit a 5 stud character")
        for i, a in enumerate(s.things):                                                              # things in each other
            for b in s.things[i + 1:]:
                if not _touch(a.box, b.box, .1): continue
                wild = a.model.kind == b.model.kind == "scenery"; p, d = _inside(s, a, b, 4.5 if wild else 1e9)
                if d > (.6 if wild else .16): (warn if wild or d < .5 else bad).append(f"{one(a)} and {one(b)} stand in each other ({d:.1f} studs)")
            for b in s.blocks:
                if b["solid"] and _touch(a.box, B[b["name"]], .16) and a.on != b["name"]:
                    P = s._points(a, 900)[0]; q = np.abs((P - _a(b["at"])) @ _turn(b["turn"])) - _a(b["size"]) / 2; q = q[(q < 0).all(1)]
                    if len(q) and -q.max(1).min() > .2 + a.sink * a.scale: bad.append(f"{one(a)} is in the block '{b['name']}' ({-q.max(1).min():.1f} studs)")
        W = s.walk(); F["walkable"] = f"{W['reach'].mean():.0%}"
        if not W["start"]: bad.append("the spawn is inside something")
        shut = (W["free"] & ~W["reach"]).mean()
        if shut > .04: hint.append(f"{shut:.0%} of the free ground cannot be reached from the spawn (red in map())")
        dark = []
        for a, b in s.ways + [("spawn", t.name) for t in s.things if t.use and not any(t.name == w[1] for w in s.ways)] + ([("spawn", s._focus)] if s._focus and not any(s._focus == w[1] for w in s.ways) else []):
            P = s._route(W, s.spot(a), b)
            if P is None: bad.append(f"no way from {a} to '{b}': something blocks it ({s._near(W, b)[1]:.1f} studs missing)"); continue
            L = s.bright(P[::4]); low = float(np.sort(L)[:max(1, len(L) // 5)].mean())
            if low < .16: dark.append(f"the way to '{b}' is almost black in places ({low:.2f}); a lamp every {12 if s.light == 'dark' else 16} studs leads the player")
        warn += dark
        for t in s.things:
            if "Door" in t.model.units:
                p = t.R @ _a(t.model.units["Door"]["pivot"]) + t.at; c = p + _turn(t.turn) @ _a([2.2 * t.scale, 0, 3.5]); q = W["put"](c[None]); ok = 0 <= q[0][0] < W["reach"].shape[0] and 0 <= q[1][0] < W["reach"].shape[1]
                if ok and not W["reach"][max(0, q[0][0] - 2):q[0][0] + 3, max(0, q[1][0] - 2):q[1][0] + 3].any(): bad.append(f"nobody gets through the door of {one(t)}")
        if s._focus and s._focus in [t.name for t in s.things]:
            t = s[s._focus]; lo, hi = t.box; e, m = s.spawn + _a([0, 4.5, 0]), (lo + hi) / 2 + _a([0, (hi[1] - lo[1]) * .2, 0]); d = m - e; D = np.linalg.norm(d); d /= D; P = np.vstack([s._points(q, 2500)[0] for q in s.things if q is not t] + [np.zeros((1, 3)) - 999]); k = (P - e) @ d; near = np.linalg.norm(P - e - k[:, None] * d, axis=1); hide = ((near < .8) & (k > 1) & (k < D - max(hi - lo) * .45)).sum()
            if hide > 6: warn.append(f"from the spawn something stands in front of '{s._focus}', the thing to be seen first")
            if (hi - lo).max() / D < .16: hint.append(f"'{s._focus}' looks small from the spawn: closer, bigger, on a hill or with light on it")
        same = {}
        for t in s.things: same.setdefault((t.group, id(t.model)), []).append(t)
        for (g, _), L in same.items():
            if L[0].model.kind == "scenery" and len(L) > 3 and len({(round(t.turn) % 360, round(t.scale, 2)) for t in L}) < len(L) * .6: hint.append(f"{len(L)} equal '{g or L[0].name}' with the same turn and size look copied: use scatter() or other seeds")
        models = {id(t.model): t.model for t in s.things}; tri = lambda m: sum(len(p["F"]) for p in m.parts) if hasattr(m, "parts") else min(m.tris, sum(len(p["mesh"].F) for p in m.pieces)); F["triangles"] = sum(tri(t.model) for t in s.things); lamps = len(s.lamps) + sum(len(t.model.lamps) for t in s.things); F.update(things=len(s.things), models=len(models), lamps=lamps)
        if F["triangles"] > 500000: warn.append(f"{F['triangles']} triangles, phones like fewer than 500000: fewer copies or lighter models")
        if lamps > 24: warn.append(f"{lamps} lamps with shadows are heavy: keep shadows for the nearest ones")
        if s.light in ("night", "dark", "neon", "lava") and not lamps: warn.append("a dark light without a single lamp: nothing leads the eye")
        return dict(name=s.name, score=max(0, 100 - 14 * len(bad) - 4 * len(warn)), fails=bad, warns=warn, hints=hint, facts=F)
    def report(s): c = s.check(); return "\n".join([f"{c['name']} [{s.light}] {c['score']}/100"] + ["  WRONG  " + q for q in c["fails"]] + ["  weak   " + q for q in c["warns"]] + ["  idea   " + q for q in c["hints"]] + ["  " + ", ".join(f"{a} {b}" for a, b in c["facts"].items())])

    # ---- for the game
    def packed(s):
        """zstd( u32 head length, JSON head, models as ModelKit reads them )"""
        s.finish(); body_ = bytearray(); models = list(dict.fromkeys([t.model for t in s.things] + ([s.back] if s.back else []))); L = LIGHT[s.light]; M = []
        for m in models: b = export.packed(m, False, 2 if m.kind == "scenery" or len(models) > 14 else 1); M.append([m.name, len(body_), len(b)]); body_ += b; body_ += b"\0" * (-len(body_) % 4)
        c3 = lambda c: [round(float(v), 4) for v in rgb(c)]; r = lambda v: [round(float(x), 4) for x in v]
        head = dict(name=s.name, size=s.w, ground=[GROUND[s.ground][0], c3(GROUND[s.ground][1])], spawn=r(s.spawn), face=r(s._ahead()), models=M, things=[[t.name, models.index(t.model), *r(t.at), round(t.turn, 2), round(t.scale, 4), int(t.solid), t.group or ""] for t in s.things] + ([["Horizon", models.index(s.back), 0, 0, 0, 0, 1, 0, ""]] if s.back else []), blocks=[dict(b, color=c3(b["color"])) for b in s.blocks], lamps=[dict(l, color=c3(l["color"])) for l in s.lamps], paths=[dict(points=[r(p) for p in w["points"]], width=w["width"], material=GROUND[w["ground"]][0], color=c3(GROUND[w["ground"]][1])) for w in s.paths], effects=s.effects,
                    light=settings(s.light, s.real, s.look))
        j = json.dumps(head, separators=(",", ":")).encode(); j += b" " * (-(len(j) + 4) % 4); return export.squeeze(struct.pack("<I", len(j)) + j + bytes(body_))
    def save(s, folder, pictures=True):
        os.makedirs(folder, exist_ok=True); b = os.path.join(folder, s.name); open(b + ".rbxscene", "wb").write(s.packed())
        if pictures: s.sheet().save(b + ".png"); s.map().save(b + "_map.png")
        return b


# ------------------------------------------------------------------------------------------------ helpers
def _shift(A, a, b, fill):
    o = np.full_like(A, fill); h, w = A.shape; o[max(a, 0):h + min(a, 0), max(b, 0):w + min(b, 0)] = A[max(-a, 0):h + min(-a, 0), max(-b, 0):w + min(-b, 0)]; return o
def _seg(x, z, a, b): d = b - a; L = d[0] ** 2 + d[2] ** 2 or 1; t = np.clip(((x - a[0]) * d[0] + (z - a[2]) * d[2]) / L, 0, 1); return np.hypot(x - a[0] - t * d[0], z - a[2] - t * d[2])
def _off(p, pts): return min(float(_seg(p[0], p[2], pts[i], pts[i + 1])) for i in range(len(pts) - 1))
def _touch(a, b, eps=0.0): return bool((a[0] < b[1] - eps).all() and (b[0] < a[1] - eps).all())
def _gap(V, F, V2, F2, held=False):
    """how far V has to go UP so that it just rests on V2 (negative: it is that far above). held: also the part of its base that is carried"""
    lo, hi = np.maximum(V.min(0), V2.min(0)), np.minimum(V.max(0), V2.max(0))
    if lo[0] >= hi[0] - .02 or lo[2] >= hi[2] - .02: return (None, 0) if held else None
    k = min(8.0, 180 / max(hi[0] - lo[0], hi[2] - lo[2])); w, h = int((hi[0] - lo[0]) * k) + 2, int((hi[2] - lo[2]) * k) + 2; pr = lambda A, s: np.stack([(A[:, 0] - lo[0]) * k, (A[:, 2] - lo[2]) * k, s * A[:, 1] + 1e4], 1); low = render.raster(pr(V, 1), F, w, h)[1] - 1e4; low_all = V[:, 1].min(); mid = V[:, 1].min() + .6 * (V[:, 1].max() - V[:, 1].min())
    top = -(render.raster(pr(V2, -1), F2, w, h)[1] - 1e4); ok = np.isfinite(low) & np.isfinite(top)
    if not ok.any(): return (None, 0) if held else None
    if held: ok &= top < mid                                                                        # what is above its middle does not carry it
    if not ok.any(): return None, 0
    d = (top - low)[ok]; g = float(d.max()); base = np.isfinite(low) & (low < low_all + .15); n = base.sum(); whole = (V[:, 0].max() - V[:, 0].min()) * (V[:, 2].max() - V[:, 2].min()) * k * k; part = float((base & ok & (np.where(ok, top - low, -9) > g - .25)).sum() / max(n, 1)) * min(1, (w * h) / max(whole, 1) * 1.02); return (g, part) if held else g
def _inside(s, a, b, high=1e9):
    """points of a in b and of b in a -> (points, depth)"""
    best = (None, 0.0)
    for p, q in ((a, b), (b, a)):
        P = s._points(p, 700)[0]; lo, hi = q.box; P = P[((P > lo) & (P < hi)).all(1) & (P[:, 1] < max(a.at[1], b.at[1]) + high)]
        if not len(P): continue
        V, F, _ = q.shape(); T = V[F]; keep = (T[..., 1].max(1) > P[:, 1].min()) & (T[..., 1].min(1) < P[:, 1].max()) & (T[..., 2].max(1) > P[:, 2].min()) & (T[..., 2].min(1) < P[:, 2].max()); T = T[keep]
        if not len(T): continue
        y, z = P[:, 1:2] + 1.3e-4, P[:, 2:3] + 2.1e-4; A, B_, C = T[:, 0], T[:, 1], T[:, 2]; e = lambda U, W: (W[:, 1] - U[:, 1])[None] * (z - U[:, 2][None]) - (W[:, 2] - U[:, 2])[None] * (y - U[:, 1][None]); w0, w1, w2 = e(B_, C), e(C, A), e(A, B_); ar = w0 + w1 + w2; hit = ((w0 > 0) & (w1 > 0) & (w2 > 0)) | ((w0 < 0) & (w1 < 0) & (w2 < 0)); ar = np.where(np.abs(ar) < 1e-12, 1e-12, ar); x = (w0 * A[:, 0] + w1 * B_[:, 0] + w2 * C[:, 0]) / ar; n = (hit & (x > P[:, :1])) * np.sign(ar); wind = np.abs(n.sum(1)); I = P[wind > .5]
        if len(I) < 3: continue
        d = I.max(0) - I.min(0); push = min(np.minimum(I.max(0) - lo, hi - I.min(0)).min(), np.sort(d)[1] + .05); best = max(best, (I, float(push)), key=lambda v: v[1])
    return best
def _sky(yaw, pitch, fov, size, L, seed=1):
    """the painted sky of the picture: colour by height, sun with its glow, heaped clouds with lit borders, stars at night. In the game Roblox draws its own from the same light"""
    w, h = size[0], size[1]; B = render.look(yaw, pitch); f = h / 2 / math.tan(math.radians(fov / 2)); X, Y = np.meshgrid(np.arange(w) + .5 - w / 2, h / 2 - np.arange(h) - .5); D = np.stack([X / f, Y / f, -np.ones_like(X)], 2).reshape(-1, 3) @ B.T; D /= np.linalg.norm(D, axis=1, keepdims=True); V = L["view"]; e = D[:, 1]; k = np.clip(e / .62, 0, 1)[:, None] ** .62; C = _a(V[6]) * (1 - k) + _a(V[5]) * k; sun = sun_of(L["clock"], L["lat"]); night = V[4] < 1; a = (D @ sun).clip(-1, 1); sc = _a(V[3]); up = np.flatnonzero(e > -.05)
    if not night: C += sc * (np.exp(-(1 - a) / .012) * .55 + np.exp(-(1 - a) / .10) * .22)[:, None]; C = np.where((a > .99945)[:, None], 1.0, C)
    else:
        q = np.floor(D * 210).astype(int); from shapes import hash3; r = hash3(q[:, 0], q[:, 1], q[:, 2], 7); C += ((r > .9965) * (r - .9965) / .0035 * np.clip(e * 3, 0, 1))[:, None] * .9; m = D[:, :] - sun; d = np.linalg.norm(m, axis=1); C += _a([.75, .82, 1]) * (np.exp(-d / .06) * .25)[:, None]; moon = d < .034; C[moon] = _a([.93, .95, 1.0]) * (1 - .16 * (noise(D[moon], .02, 3, 2) > .1))[:, None]
    cl = L["clouds"]
    if cl and len(up):
        d = D[up]; az = np.arctan2(d[:, 0], d[:, 2]); el = d[:, 1]; T = np.stack([np.sin(az) * 1.0, el * 2.6, np.cos(az)], 1); T2 = np.stack([d[:, 0], d[:, 2], 0 * el], 1) / (el + .16)[:, None]; den = lambda o: noise(T + o, .42, seed + 3, 6, .55) * .80 + noise(T + o, 1.3, seed + 8, 2) * .75; base = den(0); th = .62 - cl[0] * .85 + np.abs(el - .16) * 1.1; m = np.clip((base - th) / .26, 0, 1); m = m * m * (3 - 2 * m); lit = np.clip((base - den(_a([sun[0] * .10, .11 + sun[1] * .12, sun[2] * .10]))) * 1.7 + .52, 0, 1)[:, None]; lit = lit * lit * (3 - 2 * lit); dark = _a(V[5]) * .55 + _a(V[6]) * .42; hi = rgb(cl[2]) * .55 + (sc * .55 + .45) * .50; col = dark * (1 - lit) + hi.clip(0, 1.05) * lit; col += sc * (np.exp(-(1 - a[up]) / .05) * (1 - m) * .5)[:, None]; m = (m * np.clip((el + .02) / .08, 0, 1) * .95)[:, None]; C[up] = C[up] * (1 - m) + col * m
    return np.repeat(np.repeat(C.clip(0, 1).reshape(h, w, 3), 2, 0), 2, 1)
def grade(im, L, real=2):
    """the colour of the light over the finished picture: glow of bright spots, contrast, saturation, tint (like Bloom and ColorCorrection)"""
    A = np.asarray(im, np.float32) / 255; b, c, s, t = L["color"]; k, r, th = L["bloom"]; Q = REAL[real]; c, s, k = c + Q["con"], s + Q["sat"], k * Q["bloom"]; lum = A.max(2, keepdims=True); g = np.asarray(Image.fromarray((np.clip((lum - .82) / .18, 0, 1) * A * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(im.width * r / 2400)), np.float32) / 255; A = A + g * k * .55
    A = (A - .5) * (1 + c) + .5 + b; m = A.mean(2, keepdims=True); A = (m + (A - m) * (1 + s)) * rgb(t); return Image.fromarray((A.clip(0, 1) * 255 + .5).astype(np.uint8))


# ------------------------------------------------------------------------------------------------ ready scenes, open for changes
def camp(light="night", real=2):
    import props as P, wild as N
    s = Scene("camp", light, "leaves", 76, spawn=(0, 26), real=int(real), plan=1.4); s.far("forest"); s.path([(0, 30), (0, 9)], 4.5); s.add("fire", P.campfire(), at=(0, 0)); s.circle("bench", P.bench(), "fire", 6.5, 3, start=60); s.add("barrel", P.barrel(), at=(9.5, -5)); s.add("crate", P.crate(), beside="barrel", side="right", gap=.6, turn=14); s.add("lantern", P.lantern(), on="crate"); s.add("chest", P.chest(), at=(-9, -4), face=(0, 4), use=True)
    s.scatter("pine", [N.spruce(seed=i) for i in (1, 2)] + [N.oak(seed=4)], 30, gap=2.4, edge=20, clear=3); s.scatter("rock", [P.rock(seed=i) for i in (1, 2)], 7, gap=3, sink=.35); s.scatter("bush", P.bush(), 9, gap=1.5); s.add("log", N.log(), at=(11, 7), turn=-40); s.scatter("fern", N.fern(), 18, gap=1.2, clear=.6, solid=False, sink=.02); s.scatter("grass", N.meadow(flowers=None, color="#5f7a3c"), 20, gap=1.0, clear=.6, solid=False, sink=.02); s.effect("fire", (0, .6, 0)); s.way("spawn", "chest"); s.focus("fire"); return s
def village(light="sunset", real=2):
    """a storybook village: ways lead to a fountain, the tower behind it is the landmark"""
    import props as P, town as T, wild as N
    s = Scene("village", light, "grass", 150, spawn=(0, 58), real=int(real), plan=1.8); s.far("hills"); s.path([(0, 70), (2, 34), (0, 18)], 8); s.path([(-52, 8), (-16, 4), (16, 4), (54, 10)], 6.5); s.path([(0, -8), (4, -40)], 6); s.path([(7.5, 7.5), (-7.5, 7.5), (-7.5, -7.5), (7.5, -7.5), (7.5, 7.5)], 9, "stone"); s.add("fountain", T.fountain(), at=(0, 0), solid=True); s.add("tower", T.tower(34), at=(6, -52), face=(2, 0))
    s.add("house", T.cottage(), at=(-25, -13), face=(-9, 8)); s.add("house", T.cottage(12, 10, 2, "#f0d9c0", "#4f6f9a", "#a8503f", "#ffd34a"), at=(27, -14), face=(10, 8)); s.add("house", T.cottage(12, 10, 3, "#e3e6d2", "#5f7a4a", "#c98a3a", "#ff8fb0"), at=(-35, 28), face=(-8, 26)); s.add("house", T.cottage(seed=4), at=(33, 32), face=(8, 28)); s.add("stall", T.stall(), at=(14.5, 18), face=(2, 20), use=True); s.add("stall", T.stall("#3f7fc0", ("#ffd34a", "#8a5ac8", "#e8452f"), 2), at=(-15, 16.5), face=(-2, 20), use=True); s.add("cart", T.cart(), at=(17, -30), face=(34, -20)); s.add("windmill", T.windmill(24), at=(-50, -42), face=(-10, 10))
    s.row("lamp", P.lamp_post(), (-6.6, 52), (-6.6, 24), 3, face=(0, 40)); s.row("lamp", P.lamp_post(), (8.4, 45), (8.4, 28), 2, face=(0, 40)); s.add("bench", P.bench(), at=(-11.5, 1), face=(0, 0)); s.add("bench", P.bench(), at=(11.5, 1), face=(0, 0)); s.add("barrel", P.barrel(), at=(21, 16)); s.add("crate", P.crate(), at=(21, 21), turn=18); s.add("barrel", P.barrel(), at=(-21, 13)); s.add("log", N.log(), at=(-27, 48), turn=30); s.row("fence", P.fence(), (16, 45), (48, 45)); s.row("fence", P.fence(), (-52, 45), (-20, 42))
    s.add("oak", N.oak(24, 5), at=(-16, 40), sink=.3); s.add("blossom", N.blossom(19), at=(45, 6), sink=.3); s.scatter("tree", [N.oak(seed=i) for i in (1, 2)] + [N.oak(19, 7, "#7fb23c")], 24, gap=3.0, edge=26, clear=4, sink=.3); s.scatter("spruce", [N.spruce(seed=1), N.spruce(26, 2)], 16, gap=3, edge=18, clear=4, sink=.3); s.scatter("rock", [P.rock(seed=i) for i in (1, 2)], 9, gap=3, sink=.35); s.scatter("fern", N.fern(), 14, gap=1.5, solid=False, sink=.02); s.scatter("meadow", [N.meadow(seed=1), N.meadow(5, 2, flowers=("#ff7fa8", "#ffffff")), N.meadow(5, 3, flowers=("#8f7bff", "#ffd23f"))], 74, gap=.6, clear=.7, solid=False, sink=.02, scale=(.9, 1.3))
    [s.way("spawn", n) for n in ("fountain", "house", "house2", "house3", "tower")]; s.focus("fountain"); return s
def shrine(light="magic", real=2):
    """gates over a path that climbs between blossom trees to a stone guardian; crystals and lanterns light the way"""
    import props as P, town as T, wild as N
    s = Scene("shrine", light, "grass", 130, spawn=(0, 52), real=int(real), plan=1.8); s.far("mountains"); s.path([(0, 62), (0, -26)], 7, "stone"); [s.add("gate", T.torii(12 + i, 11.5 + i * 1.2), at=(0, 34 - i * 17), face=180) for i in range(3)]; s.path([(9, -30), (-9, -30), (-9, -44), (9, -44), (9, -30)], 12, "stone"); s.add("guardian", T.statue(), at=(0, -37), face="spawn", scale=1.4); s.add("fall", N.waterfall(20, 8), at=(-36, -40), face=(-10, -10), sink=.6); s.add("cliff", N.cliff(24, 18, 12), at=(30, -48), face=(0, 0), sink=.4); s.add("cliff", N.cliff(18, 13, 9, 2), at=(55, -25), face=(0, 0), sink=.4); s.add("crystals", N.crystals(6, 1, "#c07aff"), at=(-13, -33), sink=.1); s.add("crystals", N.crystals(6, 2, "#c07aff"), at=(13, -33), sink=.1)
    s.row("lamp", P.lamp_post(9), (-7, 44), (-7, -12), 4, face=(0, 10)); s.row("lamp", P.lamp_post(9), (7, 44), (7, -12), 4, face=(0, 10)); s.scatter("blossom", [N.blossom(seed=2), N.blossom(17, 5), N.blossom(12, 8, "#f7a8cf")], 20, area=(-50, -20, 50, 60), gap=3, clear=5, sink=.3); s.scatter("spruce", [N.spruce(seed=1), N.spruce(28, 3)], 26, gap=2, edge=18, clear=6, sink=.3); s.scatter("shroom", N.shroom(7, glow="#7ae0ff", cap="#4a6ad8"), 5, gap=4, clear=4, sink=.05); s.scatter("rock", [P.rock(seed=i) for i in (1, 2)], 10, gap=3, sink=.35); s.scatter("meadow", [N.meadow(5, 1, "#5f9f6a", ("#ff9ad0", "#ffffff")), N.meadow(5, 2, "#5f9f6a", ("#c79aff",))], 60, gap=.6, clear=.7, solid=False, sink=.02, scale=(.9, 1.3)); s.scatter("fern", N.fern(), 12, gap=1.5, solid=False, sink=.02); s.way("spawn", "guardian"); s.focus("guardian"); return s
READY = dict(camp=camp, village=village, shrine=shrine)
