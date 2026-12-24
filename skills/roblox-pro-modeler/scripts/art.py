"""Pictures for screens: real 3D things and characters, lit like key art and finished like a drawing (outline, rim light, glow, clean colours).

item("flame_blade", 512) -> PIL RGBA       names in ITEMS. item(model, 512, yaw=.., pitch=..) takes any Model of yours
hero("ronin", 900)       -> PIL RGBA       names in HEROES. hero(dict(outfit=..., gear=..., weapon=..., pose=..., face=...), 900) for your own
pet("dragon")            -> Model          cat dragon bunny fox slime
All are remembered on disk, so the second time they are there at once."""
import functools, hashlib, io, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import arms, blob, body, deps, draw, props, render, wear
import gear as armour
import paint as p
from icons import blur
from model import Model
from paint import rgb, shift
from shapes import *
from shapes import _a
F = np.float32

# ------------------------------------------------------------------------------------------------ from a render to a drawing
def pop(items, size=512, yaw=30, pitch=12, rim="#9fe0ff", rim2=None, edge="#120c1e", line=.012, glow=None, sat=1.22, lamps=(), light="studio", fov=24, roll=0, fit=.90, clay=False, sun=None):
    """items -> cut out picture. rim: light on the upper right border, rim2 on the lower left, line: outline (part of the size, 0 = none), glow: (colour, how) behind it"""
    n = int(size * 1.0); big = 1.4 if size < 700 else 1.0; q = int(n * big); _, m = render.picture(items, yaw, pitch, (96, 96), light=light, ground=False, fov=fov, returns=True, zoom=.6, ss=1); b = m.point(lambda v: 255 if v > 40 else 0).getbbox() or (0, 0, 96, 96); full = .6 * .95 * 48 / max(48 - b[0], b[2] - 48, 48 - b[1], b[3] - 48, 6)      # first a thumbnail: how near may the camera come
    im, m = render.picture(items, yaw, pitch, (q, q), light=light, ground=False, fov=fov, lamps=lamps, returns=True, zoom=full, sun=sun, exposure=1.12); C = np.asarray(im, F) / 255; A = np.asarray(m, F) / 255
    if roll: C = np.asarray(Image.fromarray((C * 255).astype(np.uint8)).rotate(roll, Image.BICUBIC), F) / 255; A = np.asarray(Image.fromarray((A * 255).astype(np.uint8)).rotate(roll, Image.BICUBIC), F) / 255
    l = C.mean(2, keepdims=True); C = l + (C - l) * sat; C = np.clip(C, 0, 1); C = C + .16 * (C * C * (3 - 2 * C) - C) * 1.6                                                    # stronger colour, a soft S curve
    far = blur(A, q * (.012 if line >= .01 else .0065)); gy, gx = np.gradient(blur(A, q * .009)); g = np.hypot(gx, gy) + 1e-6; inner = np.clip((1 - far) * 2.1, 0, 1) * A; side = np.clip(-(gx * .72 - gy * .70) / g, 0, 1); C = C + (1 - C) * (inner * np.clip(side * 1.5 - .25, 0, 1) * .95)[..., None] * rgb(rim).astype(F)
    if rim2: C = C + (1 - C) * (inner * np.clip(-side * 0 + np.clip((gx * .72 - gy * .70) / g, 0, 1) * 1.5 - .35, 0, 1) * .8)[..., None] * rgb(rim2).astype(F)
    out = np.zeros((q, q, 4), F)
    def over(c, a): a = a[..., None]; b = out[..., 3:]; t = a + b * (1 - a); out[..., :3] = np.where(t > 1e-5, (c * a + out[..., :3] * b * (1 - a)) / np.maximum(t, 1e-5), out[..., :3]); out[..., 3:] = t
    if glow: over(rgb(glow[0]).astype(F), np.clip(blur(A, q * .05) * 1.5 * glow[1], 0, 1) * .85)
    if line: r = max(1.0, q * line); e = np.clip(blur(A, r * .75) * 5.2 - .16, 0, 1); over(rgb(edge).astype(F), e)
    over(C, np.clip(A * 1.02, 0, 1)); im = Image.fromarray((out.clip(0, 1) * 255 + .5).astype(np.uint8), "RGBA"); return trim(im, size, fit)
def trim(im, size, fit=.90):
    b = im.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
    if not b: return im.resize((size, size))
    w, h = b[2] - b[0], b[3] - b[1]; k = size * fit / max(w, h); cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; r = size / k / 2; return im.transform((size, size), Image.EXTENT, (cx - r, cy - r, cx + r, cy + r), Image.BICUBIC)
def _keep(kind):
    """remembers pictures on disk under made/, by their words and by the code that makes them"""
    def deco(f):
        @functools.wraps(f)
        def g(what, size=512, **k):
            if not isinstance(what, str): return f(what, size, **k)
            h = hashlib.sha1(f"{what}{size}{sorted(k.items())!r}{_code()}".encode()).hexdigest()[:16]; path = os.path.join(deps.HOME, "made", f"{kind}-{what}-{h}.png")
            if os.path.exists(path): im = Image.open(path); im.load(); return im
            im = f(what, size, **k); os.makedirs(os.path.dirname(path), exist_ok=True); im.save(path + ".tmp", "PNG"); os.replace(path + ".tmp", path); return im
        return g
    return deco
@functools.lru_cache(1)
def _code(): d = os.path.dirname(os.path.abspath(__file__)); return hashlib.sha1(b"".join(open(os.path.join(d, n), "rb").read() for n in ("art.py", "arms.py", "props.py", "gear.py", "wear.py", "render.py"))).hexdigest()

# ------------------------------------------------------------------------------------------------ pets
def pet(kind="cat", color=None, name=None):
    """a round toy animal, 2.2 studs tall, looking to -Z"""
    c = color or dict(cat="#ff9d3f", dragon="#4fd06a", bunny="#f7eef8", fox="#ff7a2e", slime="#3fd8ff")[kind]; m = Model(name or f"pet_{kind}", "character", 9000); lite = shift(c, .5); B = blob; dark = shift(c, -.42); eye = p.Paint("#1b1426", .12); toy = lambda q: p.Paint(q, .42, layers=[p.shade(.30, .20, .14)])
    if kind == "slime": b = B.ball_(1.05, .95, 1.0).move(0, .86, 0).join(B.ball_(.34, .6).move(0, 1.75, 0), .5).join(B.ball_(1.15, .35, 1.1).move(0, .25, 0), .4); m.add("body", b.mesh(3000), toy(c)); hy, hz, hr = 1.0, -.92, .92
    else:
        b = B.ball_(.72, .78, .66).move(0, .72, .12).join(B.limb((-.40, .16, -.18), (-.40, .28, -.30), .26), .14).join(B.limb((.40, .16, -.18), (.40, .28, -.30), .26), .14).join(B.limb((-.56, .86, -.30), (-.70, .55, -.62), .20, .17), .10).join(B.limb((.56, .86, -.30), (.70, .55, -.62), .20, .17), .10); h = B.ball_(1.0, .88, .90).move(0, 1.95, -.10).join(B.ball_(.42, .30, .30).move(0, 1.66, -.82), .22); m.add("body", b.mesh(2200), toy(c)); m.add("belly", B.ball_(.50, .58, .40).move(0, .70, -.26).mesh(700), toy(lite)); m.add("head", h.mesh(3000), toy(c)); hy, hz, hr = 1.98, -.90, 1.0
        m.add("snout", B.ball_(.40, .27, .26).move(0, 1.64, -.90).mesh(600), toy(lite))
    if kind in ("cat", "fox"):
        for s in (-1, 1): q = cone(.42 if kind == "cat" else .46, .82 if kind == "cat" else 1.05, 20).move(0, .4, 0).scale(1, 1, .55).turn(z=-s * 24).move(s * .58, 2.52, -.02); m.add(f"ear{s}", q.shade(80), toy(c)); m.add(f"ear in{s}", cone(.25, .52, 16).move(0, .3, 0).scale(1, 1, .4).turn(z=-s * 24).move(s * .60, 2.54, -.20).shade(80), toy("#ffc4cf" if kind == "cat" else "#3a2230"))
        m.add("tail", B.snake([(0, .5, .7), (.35, .7, 1.2), (.75, 1.3, 1.25), (.70, 1.9, 1.0)], [.17, .20, .26 if kind == "fox" else .2, .12]).mesh(900), toy(c)); m.add("nose", ball(.085, 12, .06, .06).move(0, 1.76, -1.16), eye)
        if kind == "cat": [m.add(f"stripe{i}", B.ball_(.10, .26, .12).move(x, 2.70 - abs(x) * .3, -.50).mesh(160), toy(dark)) for i, x in enumerate((-.26, 0, .26))]
    if kind == "bunny":
        for s in (-1, 1): m.add(f"ear{s}", B.limb((s * .34, 2.6, 0), (s * .55, 3.75, .10), .24, .20).mesh(700), toy(c)); m.add(f"ear in{s}", B.limb((s * .36, 2.8, -.14), (s * .54, 3.62, -.06), .13, .10).mesh(400), toy("#ffb3c8"))
        m.add("tail", B.ball_(.30).move(0, .62, .85).mesh(300), toy("#ffffff")); m.add("nose", ball(.08, 12, .055, .05).move(0, 1.76, -1.14), p.Paint("#ff7f9d", .4))
    if kind == "dragon":
        for s in (-1, 1): m.add(f"horn{s}", cone(.20, .75, 18).move(0, .37, 0).turn(z=-s * 26, x=-14).move(s * .50, 2.62, .10).shade(80), toy("#fff0c8")); w = curve((0, 0), (.55, .85), (1.25, 1.05), (1.05, .55), (1.18, .15), (.78, .12), (.62, -.22), (.32, -.05)); q = plate(w, .10, .03).turn(y=0).move(.42, .75, .62); m.add(f"wing{s}", (q if s > 0 else q.mirror(keep=False)).shade(50), toy("#ffb23f")); m.add(f"nostril{s}", ball(.05, 8).move(s * .13, 1.74, -1.14), toy(dark))
        m.add("tail", B.snake([(0, .45, .7), (.2, .30, 1.3), (.6, .55, 1.75)], [.32, .22, .10]).mesh(900), toy(c)); m.add("tail tip", cone(.24, .42, 4).turn(z=-60, y=20).move(.78, .72, 1.86), toy("#ffb23f")); [m.add(f"spike{i}", cone(.15, .34, 12).move(0, .15, 0).turn(x=a).move(0, y, z).shade(80), toy("#ffb23f")) for i, (y, z, a) in enumerate(((2.86, .10, 0), (2.68, .52, 34), (1.35, .78, 60), (.95, .86, 74)))]
    for s in (-1, 1):
        e = ball(.235, 20, .29, .10).move(s * .40, hy + .05, hz - (.07 if kind != "slime" else -.05)).turn(y=-s * 20, about=(s * .40, hy, hz)); m.add(f"eye{s}", e, eye); m.add(f"shine{s}", ball(.085, 12, .10, .04).move(s * .40 - .07, hy + .17, hz - (.18 if kind != "slime" else .06)), p.Paint("#ffffff", .2, 0, .9)); m.add(f"shine2{s}", ball(.04, 10, .045, .03).move(s * .40 + .07, hy - .08, hz - (.17 if kind != "slime" else .05)), p.Paint("#ffffff", .2, 0, .7)); m.add(f"cheek{s}", ball(.13, 12, .08, .04).move(s * .66, hy - .22, hz + (.13 if kind != "slime" else .16)).turn(y=-s * 30, about=(s * .66, hy, hz + .14)), p.Paint("#ff8fa3", .7))
    k = m.bones("pet"); k.opt["own"] = ("Ear", "Wing")                                                  # it breathes, hops, is happy: m.moves()
    if kind == "slime": k.bone("Hips", (0, .30, 0), (0, .8, 0), None, .9); k.bone("Head", (0, 1.0, 0), (0, 2.0, 0), "Hips", .8); k.bind("Head", "eye*", "shine*", "cheek*")
    else:
        k.bone("Hips", (0, .40, .15), (0, .75, .12), None, .65); k.bone("Chest", (0, .8, .10), (0, 1.25, 0), "Hips", .6); k.bone("Head", (0, 1.32, -.05), (0, 2.4, -.10), "Chest", .9); k.bind("Head", "head", "snout", "nose", "eye*", "shine*", "cheek*", "stripe*", "horn*", "nostril*")
        if kind in ("cat", "fox", "bunny"): k.both("Ear", (.55, 2.5, -.02) if kind != "bunny" else (.34, 2.6, 0), (.80, 3.2, 0) if kind != "bunny" else (.55, 3.75, .1), "Head", .2); [k.bind(d + "Ear", f"ear{s}", f"ear in{s}") for d, s in (("Left", -1), ("Right", 1))]
        if kind in ("cat", "fox"): k.chain("Tail", [(0, .5, .7), (.35, .7, 1.2), (.75, 1.3, 1.25), (.70, 1.9, 1.0)], "Hips", .25); k.bend("tail")
        if kind == "bunny": k.bind("Hips", "tail")
        if kind == "dragon": k.chain("Tail", [(0, .45, .7), (.2, .30, 1.3), (.6, .55, 1.75)], "Hips", .3); k.bend("tail"); k.bind("Tail2", "tail tip"); k.both("Wing1", (.42, .85, .62), (1.5, 1.5, .62), "Chest", .3); k.bind("RightWing1", "wing1").bind("LeftWing1", "wing-1")
    return m.stand() if m.name.startswith("pet_") else m

# ------------------------------------------------------------------------------------------------ things
def _sword(**k): m = Model("s", "weapon"); arms.sword(m, **k); return m
def bow_(color="#6fd8ff", wood="#3a5fb0"):
    m = Model("bow", "weapon"); t = np.linspace(-1, 1, 40); L = np.stack([-.95 * (1 - t ** 2) + .22 * np.abs(t) ** 5, t * 2.0, 0 * t], 1); m.add("bow", tube(L, .11, 10, smooth=1), p.Paint(wood, .35, layers=[p.shade(.3, .2)])); m.add("grip", tube(L[17:23], .16, 10), p.gold())
    for s in (-1, 1): m.add(f"tip{s}", cone(.20, .75, 6).turn(z=180 if s < 0 else 0).move(.22, s * 2.15, 0), p.gem(color, .5)); m.add(f"leaf{s}", cone(.17, .85, 5).turn(z=60 * s if s > 0 else 120).move(-.62, s * 1.05, 0), p.gem(color, .4))
    m.add("string", cyl(.025, 3.9, n=6).move(.20, 0, 0), p.neon("#d8f6ff")); m.add("arrow", cyl(.05, 3.2, n=8, axis="x").move(-.55, 0, 0), p.Paint("#eef4ff", .5)); m.add("head", cone(.22, .62, 4).turn(z=90).move(-2.3, 0, 0), p.gem(color, .7)); [m.add(f"feather{i}", box(.55, .26, .03).turn(x=60 * i).move(.95, 0, 0), p.Paint("#ffffff", .8)) for i in range(3)]; return m
def egg_():
    m = Model("egg", "prop"); t = np.linspace(0, math.pi, 34); r = np.sin(t) * (1 - .16 * np.cos(t)); y = -np.cos(t) * 1.32; prof = np.stack([r, y], 1); prof[[0, -1], 0] = 0
    def zig(k): a = np.arctan2(k.P[:, 2], k.P[:, 0]); tri = np.abs((a * 7 / math.pi) % 2 - 1) * .24; q = k.P[:, 1] - .05 - tri + .12; k.color[(q > -.17) & (q < .17)] = rgb("#33c5ff"); k.color[(q > .17) & (q < .25)] = rgb("#ffd23e"); k.color[(q < -.17) & (q > -.25)] = rgb("#ffd23e"); d = np.minimum(cells(k.P, .52, 4)[0], 9); 
    m.add("egg", lathe(prof, 48).shade(80), p.Paint("#fff4df", .22, layers=[zig, p.spots("#ff8fb8", .42, 1.0, .20, 12, 1), p.shade(.26, .18)])); return m
def star3(color="#ffc928"): m = Model("star", "prop"); s = star(5, 1.2, .56).round(.10); [m.add(n, plate(s.scale(k), t, [(0, .86), (.05, .95), (.13, 1.0)] if t > .4 else .05).shade(60).move(0, 0, z), q) for n, k, t, z, q in (("star", 1, .55, 0, p.Paint(color, .22, .25, .05, layers=[p.shade(.35, .22, .2)])), ("mid", .60, .16, -.32, p.Paint(shift(color, .45), .25, 0, .15)))]; return m
def coins(n=1):
    m = Model("coin", "prop"); g = np.random.default_rng(4); L = [((0, 0, 0), (0, 0, 0))] if n == 1 else [((g.normal(0, .9), .13 + .24 * (i // 7), g.normal(0, .6)), (g.normal(0, 9), g.uniform(0, 360), g.normal(0, 9))) for i in range(n)]
    for i, (at, tn) in enumerate(L):
        a = ("z" if n == 1 else "y"); q = join(cyl(1.0, .22, bevel=.05, n=40, axis=a) - cyl(.80, .08, n=40, axis=a).move(*((0, 0, -.10) if n == 1 else (0, .10, 0)))); s = plate(star(5, .58, .52).round(.05), .20); s = s if n == 1 else s.turn(x=90); k = 1 if n == 1 else .62; m.add(f"coin{i}", (q + s).scale(k).turn(*tn).move(*at), p.Paint("#ffbf2a", .20, .55, .04, layers=[p.shade(.35, .2, .1), p.edges("#fff3b0", .03, .8, .1)]))
    return m.stand() if m.name.startswith("pet_") else m
def crystal(color="#35c8ff", n=5):
    m = Model("crystal", "prop"); g = np.random.default_rng(2)
    for i in range(n): r, h = (.52, 2.5) if i == 0 else (g.uniform(.20, .32), g.uniform(.9, 1.7)); a = i * 2.4; q = join(cyl(r, h, r * .92, n=6), cone(r * .92, r * 1.5, 6).move(0, h / 2, 0)) if False else fuse(cyl(r, h, r * .9, n=6), cone(r * .9, r * 1.6, 6).move(0, h / 2 + r * .8 - .001, 0)); m.add(f"c{i}", q.stand(0).turn(x=0 if i == 0 else 26 * math.cos(a), z=6 if i == 0 else 26 * math.sin(a)).move(0 if i == 0 else math.sin(-a) * .62, 0, 0 if i == 0 else math.cos(a) * .55).shade(12), p.gem(color if i % 2 == 0 else shift(color, .18), .35))
    return m.stand() if m.name.startswith("pet_") else m
def gem3(color="#35c8ff"): m = Model("gem", "prop"); m.add("gem", fuse(cyl(1.15, .5, .72, n=8).move(0, .55, 0), cyl(.01, 1.35, 1.15, n=8).move(0, -.37, 0)).shade(8), p.gem(color, .3)); return m
def crown3(color="#ffbe2e"):
    m = Model("crown", "prop"); gold = p.Paint(color, .20, .55, .05, layers=[p.shade(.35, .2, .1), p.edges("#fff3b0", .02, .5, .05)]); m.add("band", cyl(1.05, .42, 1.10, .06, 40) - cyl(.92, 1, n=40), gold)
    for i in range(6): a = i * 60; q = plate(poly((-.50, 0), (.50, 0), (.16, .55), (0, 1.15), (-.16, .55)), .12).turn(x=-8).move(0, .15, -1.02).turn(y=a); m.add(f"point{i}", q, gold); m.add(f"ball{i}", ball(.15, 14).move(0, 1.36, -1.19).turn(y=a), p.Paint("#ff3b5c", .1, 0, .15) if i % 2 == 0 else p.Paint("#39b8ff", .1, 0, .15)); m.add(f"jewel{i}", ball(.13, 12, .13, .08).move(0, .02, -1.09).turn(y=a + 30), p.Paint("#38c6ff" if i % 2 else "#ff3b5c", .08, 0, .2))
    m.add("cushion", blob.ball_(.92, .70, .92).move(0, .30, 0).mesh(900), p.cloth("#b3203f")); return m
def trophy3():
    m = Model("trophy", "prop"); g = p.Paint("#ffbe2e", .18, .55, .05, layers=[p.shade(.35, .2, .1), p.edges("#fff3b0", .03, .7, .1)]); pr = [(0, -1.1), (.75, -1.1), (.75, -.92), (.30, -.80), (.16, -.55), (.16, -.30), (.42, -.12), (.80, .35), (.95, 1.0), (1.02, 1.05), (.92, 1.05), (.86, 1.0), (.60, .30), (0, .05)]; m.add("cup", lathe(pr, 40).shade(50), g); m.add("base", cyl(.85, .42, .80, .05, 32).move(0, -1.32, 0), p.Paint("#4a2a5e", .3))
    for s in (-1, 1): m.add(f"handle{s}", tube([(s * .86, .86, 0), (s * 1.28, .92, 0), (s * 1.46, .60, 0), (s * 1.30, .22, 0), (s * .98, .02, 0), (s * .50, -.04, 0)], .095, 10, smooth=5), g)
    m.add("star", star3("#fff0a0").body().scale(.34).move(0, .48, -.86), p.Paint("#fff4c0", .2, .1, .3)); return m
def boots3(color="#ff5a3c"):
    m = Model("boots", "prop"); B = blob
    for s in (-1, 1):
        x = s * .62; b = B.limb((x, 1.55, .25), (x, .50, .22), .40, .36).join(B.limb((x, .34, .20), (x, .30, -.62), .36, .34), .22).cut(B.block(3, .5, 4).move(0, -.22, 0)); m.add(f"boot{s}", b.mesh(1500), p.Paint(color, .35, layers=[p.shade(.3, .2)])); m.add(f"cuff{s}", torus(.42, .13, 24).move(x, 1.62, .25), p.Paint("#fff4e0", .7)); m.add(f"sole{s}", B.limb((x, .10, .28), (x, .10, -.70), .40, .38).cut(B.block(3, .5, 4).move(0, .43, 0)).mesh(600), p.Paint("#2a2238", .6)); m.add(f"strap{s}", box(.86, .16, .16, .04).move(x, .82, -.10), p.gold()); w = curve((0, 0), (.2, .45), (.95, .75), (.75, .42), (.85, .22), (.55, .14), (.5, -.04)); q = plate(w, .09, .03).turn(y=-90).move(s * 1.05, .75, .35); m.add(f"wing{s}", q, p.Paint("#ffffff", .5, 0, .12))
    return m.stand() if m.name.startswith("pet_") else m
def _chest_open(): m = props.chest(open=1) if False else props.chest(); return m
def _pile(m): c = coins(26); [m.add("pile" + q["name"], q["mesh"].scale(.62).move(0, 1.55, 0), q["paint"]) for q in c.pieces]; return m
ITEMS = dict(  # model, yaw, pitch, roll, look
    flame_blade=(lambda: _sword(length=3.5, width=.62, thick=.17, kind="fuller", guard_kind="wings", span=1.5, grip=1.0, metal=p.Paint("#ff7a2a", .18, .35, .35, layers=[p.fade("#ffe27a", .1, .9, "z", 1), p.edges("#fff6c8", .05, .95, .1)]), trim=p.gold(), hold=p.leather("#5a1f2a"), jewel=p.gem("#ff3b2a", .5)), 90, 0, 45, dict(rim="#ffd88a", rim2="#ff5a2a", glow=("#ff6a1f", .75))),
    dragon_sword=(lambda: _sword(length=3.6, width=.58, thick=.17, kind="fuller", guard_kind="wings", span=1.7, grip=1.0, metal=p.Paint("#7fe0ff", .14, .35, .25, layers=[p.fade("#ffffff", .1, .9, "z", 1), p.edges("#ffffff", .05, .95, .1)]), trim=p.gold(), hold=p.leather("#1f2f6a"), jewel=p.gem("#2ad0ff", .5)), 90, 0, 45, dict(rim="#ffffff", rim2="#3a7bff", glow=("#2a9dff", .7))),
    frost_bow=(bow_, 0, 4, -38, dict(rim="#ffffff", rim2="#4a8bff", glow=("#4ac8ff", .6))), egg=(egg_, 20, 8, -10, dict(rim="#ffffff", rim2="#ffb0d0")), boots=(boots3, 128, 14, 0, dict(rim="#fff0c0", rim2="#ff9a6a")), star=(star3, 18, 6, -8, dict(rim="#ffffff", rim2="#ff9a2a", glow=("#ffb020", .5))), coin=(coins, 28, 8, 0, dict(rim="#ffffff", rim2="#ff9a2a")), coin_pile=(lambda: coins(34), 20, 26, 0, dict(rim="#ffffff", rim2="#ff9a2a")),
    crystal=(crystal, 20, 12, 0, dict(rim="#ffffff", rim2="#7a5aff", glow=("#35b0ff", .6))), gem=(gem3, 22, 16, 0, dict(rim="#ffffff", rim2="#6a5aff")), crown=(crown3, 16, 14, -6, dict(rim="#ffffff", rim2="#ff8a2a", glow=("#ffb52a", .45))), trophy=(trophy3, 10, 6, 0, dict(rim="#ffffff", rim2="#ff8a2a")), potion=(lambda: props.potion(color="#ff1f6a"), 20, 10, 12, dict(rim="#ffffff", rim2="#ff6ad0", glow=("#ff4a9a", .45), sat=2.1)),
    shield=(lambda: (lambda m: (arms.shield(m, 2.6, "round", p.Paint("#2f6fe0", .3, .2, layers=[p.shade(.3, .2)]), p.gold()), m)[1])(Model("sh", "weapon")), 24, 6, 0, dict(rim="#ffffff", rim2="#5a8bff")), chest=(lambda: _pile(props.chest(color="#a8582a", metal=p.gold())), 26, 20, 0, dict(rim="#fff0c0", rim2="#ff9a3a", glow=("#ffb52a", .6), turn={"Lid": 78})),
    **{k: ((lambda k=k: pet(k)), 24, 8, 0, dict(rim="#ffffff", rim2=c)) for k, c in dict(cat="#ff8a5a", dragon="#ffe27a", bunny="#b49aff", fox="#ffcf5a", slime="#7affd8").items()})
@_keep("item")
def item(what, size=512, yaw=None, pitch=None, roll=None, **look):
    if isinstance(what, str): make, y, t, r, q = ITEMS[what]; m = make(); q = {**q, **look}
    else: m, y, t, r, q = what, 30, 14, 0, dict(look)
    turn = q.pop("turn", None)
    if turn or not isinstance(what, str) and hasattr(m, "parts"): m.finish(512); I = m.items(turn)
    else: m.finish(512); I = m.items()
    return pop(I, size, y if yaw is None else yaw, t if pitch is None else pitch, roll=r if roll is None else roll, **q)

# ------------------------------------------------------------------------------------------------ faces and characters
def face(kind="cool", iris="#ff5a3c", skin="#f2c9a2", brow="#2a1a18", n=512):
    """the picture on the front of the head. kind: cool, happy, angry, girl, mask, shades"""
    im = Image.new("RGB", (n * 2, n * 2), tuple(int(v * 255) for v in rgb(skin))); d = ImageDraw.Draw(im); N = n * 2; P = lambda L: [((x * .5 + .5) * N, (.5 - y * .5) * N) for x, y in L]; hx = lambda c: tuple(int(v * 255) for v in rgb(c)); bez = lambda pts: P(smooth_curve(_a(pts), 10, True)); sk = rgb(skin)
    d.polygon(bez([(-.9, -.35), (-.45, -.42), (-.3, -.62), (-.6, -.8)]), fill=hx(sk * .97)); L = im.filter(ImageFilter.GaussianBlur(N * .03)); im.paste(L); d = ImageDraw.Draw(im)
    for s in (-1, 1):
        M = lambda pts: [(s * x, y) for x, y in pts]
        if kind == "shades": continue
        tall = dict(girl=.36, happy=.33).get(kind, .25); ins = dict(angry=-.10, cool=-.05).get(kind, .02); wt = [(.16, -.02), (.18, tall * .62 + ins), (.38, tall + .02), (.62, tall * .92), (.68, tall * .3), (.58, -.10), (.32, -.13)]
        d.polygon(bez(M(wt)), fill=(255, 255, 255)); m = Image.new("L", im.size, 0); ImageDraw.Draw(m).polygon(bez(M(wt)), fill=255); e = Image.new("RGB", im.size, (255, 255, 255)); g = ImageDraw.Draw(e); x, y, rx, ry = s * .40 - .02 * s, tall * .42, .155, tall * .62
        for i in range(24): t = i / 23; c = rgb(iris) * (.34 + .9 * t) if t < .72 else rgb(iris) * .5 + .5 * np.minimum(1, rgb(iris) + .35); g.ellipse([*P([(x - rx * (1 - t * .15), y + ry * (1 - t * 1.0))])[0], *P([(x + rx * (1 - t * .15), y - ry)])[0]], fill=hx(np.clip(c, 0, 1)))
        g.ellipse([*P([(x - rx * .45, y + ry * .52)])[0], *P([(x + rx * .45, y - ry * .40)])[0]], fill=(14, 10, 20)); g.rectangle([*P([(x - .5, tall + .1)])[0], *P([(x + .5, tall * .86)])[0]], fill=(190, 196, 220)); g.ellipse([*P([(x - rx * .80, y + ry * .74)])[0], *P([(x - rx * .05, y + ry * .20)])[0]], fill=(255, 255, 255)); g.ellipse([*P([(x + rx * .20, y - ry * .32)])[0], *P([(x + rx * .55, y - ry * .62)])[0]], fill=(255, 255, 255)); im.paste(e, mask=m); d = ImageDraw.Draw(im)
        d.polygon(bez(M([(.10, tall * .45 + ins), (.18, tall * .80 + ins), (.38, tall + .09), (.64, tall + .05), (.80, tall * .70), (.70, tall * .72), (.60, tall * .92), (.38, tall - .01), (.20, tall * .60 + ins)])), fill=(26, 16, 26)); up = dict(angry=.02, cool=.05).get(kind, .14); inn = dict(angry=-.16, cool=-.10).get(kind, .02); d.polygon(bez(M([(.12, tall + up + .06 + inn), (.40, tall + up + .17), (.76, tall + up + .12), (.72, tall + up + .06), (.40, tall + up + .08), (.12, tall + up - .04 + inn)])), fill=hx(brow))
        if kind in ("girl", "happy"): b = Image.new("L", im.size, 0); ImageDraw.Draw(b).ellipse([*P([(s * .62 - .16, -.18)])[0], *P([(s * .62 + .16, -.34)])[0]], fill=120); im.paste(Image.new("RGB", im.size, hx("#ff7a7a")), mask=b.filter(ImageFilter.GaussianBlur(N * .02))); d = ImageDraw.Draw(im)
    if kind == "shades": d.polygon(bez([(-.86, .30), (-.1, .30), (.1, .30), (.86, .30), (.74, -.10), (.30, -.12), (.06, .12), (-.06, .12), (-.30, -.12), (-.74, -.10)]), fill=(16, 14, 24)); d.polygon(P([(-.66, .24), (-.44, .24), (-.62, -.04), (-.72, 0)]), fill=(90, 110, 170)); d.polygon(P([(.30, .24), (.52, .24), (.34, -.06), (.24, 0)]), fill=(90, 110, 170))
    if kind == "mask": d.rectangle([*P([(-1.1, -.16)])[0], *P([(1.1, -1.1)])[0]], fill=(30, 26, 40)); d.line(P([(-1, -.16), (0, -.05), (1, -.16)]), fill=(200, 60, 70), width=int(N * .016))
    elif kind in ("happy", "girl"): d.polygon(bez([(-.20, -.42), (0, -.46), (.20, -.42), (.12, -.62), (-.12, -.62)]), fill=(120, 30, 40)); d.polygon(bez([(-.10, -.60), (0, -.54), (.10, -.60), (0, -.64)]), fill=(255, 130, 130))
    elif kind == "angry": d.polygon(P([(-.24, -.42), (.24, -.42), (.20, -.58), (-.20, -.58)]), fill=(255, 255, 255), outline=(40, 20, 26)); d.line(P([(-.24, -.42), (.24, -.42), (.20, -.58), (-.20, -.58), (-.24, -.42)]), fill=(40, 20, 26), width=int(N * .014)); d.line(P([(-.22, -.50), (.22, -.50)]), fill=(120, 100, 110), width=int(N * .008))
    else: d.line(P([(-.10, -.50), (.06, -.50), (.20, -.43)]), fill=(70, 30, 30), width=int(N * .016), joint="curve")
    return np.asarray(im.resize((n, n), Image.LANCZOS), F) / 255
def head(R, c, size, pic):
    m = box(*size, bevel=.34, n=3).shade(60); fn, _ = m.face_normals(); T = m.V[m.F]; uv = np.stack([T[..., 0] / size[0] * .92 + .5, T[..., 1] / size[1] * .92 + .5], 2)        # seen from the front +X is on the left
    uv[..., 0] = 1 - uv[..., 0]; off = fn[:, 2] > -.35; uv[off] = (.02, .98); return render.Item(m.V, m.F, m.corner_normals(), uv, dict(color=pic), rough=.72).moved(R, c)
POSE = dict(
    power={"RightLeg": (10, 0, 15), "LeftLeg": (-12, 0, -17), "LeftLowerLeg": (-8, 0, 0), "RightArm": (-26, 0, 44), "RightLowerArm": (34, 0, 0), "LeftArm": (18, 20, -26), "LeftLowerArm": (72, 0, 0), "UpperTorso": (4, -16, 0), "Head": (-6, 14, 0)},
    ready={"RightLeg": (20, 0, 12), "RightLowerLeg": (-26, 0, 0), "LeftLeg": (-20, 0, -14), "LeftLowerLeg": (-16, 0, 0), "RightArm": (60, 10, 26), "RightLowerArm": (30, 0, 0), "LeftArm": (64, 26, -8), "LeftLowerArm": (46, 0, 0), "UpperTorso": (-8, -18, 0), "Head": (4, 18, 0)},
    wave={"RightArm": (20, 0, 142), "RightLowerArm": (18, 0, 22), "LeftArm": (-8, 0, -16), "LeftLowerArm": (24, 0, 0), "RightLeg": (0, 0, 6), "LeftLeg": (6, 0, -8), "UpperTorso": (0, -6, 4), "Head": (0, 6, -6)},
    fly={"RightLeg": (26, 0, 8), "RightLowerLeg": (-74, 0, 0), "LeftLeg": (-24, 0, -10), "LeftLowerLeg": (-34, 0, 0), "RightArm": (-34, 0, 62), "RightLowerArm": (28, 0, 0), "LeftArm": (96, 26, -20), "LeftLowerArm": (18, 0, 0), "UpperTorso": (-14, -20, 0), "Head": (10, 22, 0)})
def _ronin():
    o = wear.Outfit("ronin"); o.top(p.cloth("#1d1b2a"), sleeves=.0, neck="v"); o.jacket(p.cloth("#c81f35"), p.cloth("#f0e6d8"), open=.36, sleeves=.62); o.sash(p.cloth("#f2c14a")) if False else None; o.trousers(p.cloth("#16141f"), trim="#c81f35"); o.belt(p.cloth("#f2b63a"), height=.22); o.shoes(p.leather("#2b1f24"), height=.34); o.gloves(p.leather("#1a1822"), height=.40); return o
def _mage():
    o = wear.Outfit("mage"); o.top(p.cloth("#3b2f8f"), sleeves=.95, neck="round"); o.jacket(p.cloth("#5a3fd0"), p.cloth("#ffd45a"), open=.26, sleeves=.8); o.trousers(p.cloth("#2a2260")); o.belt(p.leather("#c9902f"), height=.16, buckle=p.gold()); o.shoes(p.leather("#3a2a6a"), height=.36); o.gloves(p.leather("#4a3a8a"), height=.62); return o
def _cyber():
    o = wear.Outfit("cyber"); o.top(p.Paint("#15161f", .5), sleeves=.9, neck="high" if False else "round"); o.jacket(p.Paint("#20232f", .35), p.neon("#ff2d78"), open=.30, sleeves=.87); o.stripe(p.neon("#2df0ff"), "arm", .10); o.trousers(p.Paint("#14151c", .5), seam=True); o.stripe(p.neon("#ff2d78"), "leg", .08); o.belt(p.Paint("#2a2d3a", .3), height=.16); o.shoes(p.Paint("#e8f0ff", .4), height=.36, sole="#2df0ff"); o.gloves(p.Paint("#0f1016", .4), height=.3); return o
def _kid():
    o = wear.Outfit("kid"); o.top(p.cloth("#ffd23e"), sleeves=.45, neck="round"); o.trousers(p.denim("#3a78d8")); o.shoes(p.cloth("#ff4f5e"), height=.34, laces="#ffffff"); o.belt(p.leather("#7a4a2a"), height=.12); return o
HEROES = dict(
    ronin=dict(outfit=_ronin, face=("cool", "#ff4a3c", "#f3c9a4", "#2a1618"), hair=("spiky", "#2a1a2e", "#e8323f"), weapon="flame_blade", pose="power", yaw=22, pitch=2, rim="#ffd0a0", rim2="#ff3b2a", extra=()),
    knight=dict(outfit=_mage, face=("cool", "#3fb0ff", "#f6d3b2", "#c89a3a"), hair=("spiky", "#f3c94a", "#fff2b0"), weapon="dragon_sword", pose="power", yaw=-20, pitch=2, rim="#ffffff", rim2="#8a5aff", extra=("armor", "cape")),
    cyber=dict(outfit=_cyber, face=("shades", "#2df0ff", "#e8b893", "#181420"), hair=("spiky", "#f0f4ff", "#ff2d9a"), weapon=None, pose="ready", yaw=24, pitch=2, rim="#2df0ff", rim2="#ff2d9a", extra=()),
    kid=dict(outfit=_kid, face=("happy", "#3f8bff", "#ffd3ac", "#7a4520"), hair=("spiky", "#8a4e24", "#c77a3a"), weapon=None, pose="wave", yaw=14, pitch=4, rim="#ffffff", rim2="#ffb35a", extra=()))
def _body(d):
    """all the solid parts of a character -> (items, height)"""
    o = d["outfit"](); pose = POSE.get(d["pose"], d["pose"]) if isinstance(d["pose"], str) else d["pose"]; fr = body.frames("R15", pose); I = wear.dressed(o.image("shirt"), o.image("pants"), "R15", pose, rgb(d["face"][2])); R, c, s = fr["Head"]; hs = [i for i in I if np.linalg.norm((i.V.min(0) + i.V.max(0)) / 2 - c) < .75 and i.V[:, 1].min() > c[1] - .75]; I = [i for i in I if not any(i is h for h in hs)] + [head(R, c, s, face(*d["face"]))]
    g = armour.Gear("hero", rigs=("R15",))
    if d.get("hair"): armour.hair(g, d["hair"][0], d["hair"][1], d["hair"][2])
    if "armor" in d["extra"]: armour.chest(g, p.steel("#cfd8ea"), p.gold(), p.gem("#35b0ff", .4), belly=False); armour.shoulders(g, p.steel("#cfd8ea"), p.gold()); armour.bracers(g, p.steel("#cfd8ea"), p.gold())
    if "cape" in d["extra"]: armour.cape(g, p.cloth("#8a1f3f"))
    g.finish(); I += g.items("R15", pose)
    if d.get("weapon"): m = ITEMS[d["weapon"]][0](); m.finish(512); R, c = body.palm("R15", pose, "R"); T = rot(*d.get("tip", (-62, 0, 0))); I += [i.moved(R @ T, c) for i in m.items()]
    return I
@_keep("hero")
def hero(what, size=900, bust=False, **k):
    """a posed character. bust=True: head and shoulders for portraits"""
    d = {**(HEROES[what] if isinstance(what, str) else what), **k}; I = _body(d)
    if bust: R, c, s = body.frames("R15", POSE.get(d["pose"], d["pose"]))["Head"]; q = 1.45; I = [i for i in I if (i.V.max(0)[1] > c[1] - 1.5)]; im = pop(I, int(size * 2.2), d["yaw"], d["pitch"], rim=d["rim"], rim2=d["rim2"], line=.006); return im
    return pop(I, size, d["yaw"], d["pitch"], rim=d["rim"], rim2=d["rim2"], line=.0065, fov=30)
