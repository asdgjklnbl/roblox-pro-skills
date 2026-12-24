"""More screens built on an idea (see ideas.py): each IS a thing from its world.
manga    fight HUD as a torn comic page: brush strokes for health, a cut-in of the eyes when the ultimate is ready
globes   adventure HUD of brass and glass: health and mana are liquid in two globes, sockets of carved stone between them
visor    shooter HUD inside a helmet: thin curved lines of light round the aim, everything else stays free
stall    a shop that is a market stall with an owl behind the counter and price tags on strings
capsule  a capsule machine for eggs or items: glass dome, crank, and the ODDS on a plate (Roblox demands them for paid random things)
treasure a main menu that is a treasure map: islands are places, a dotted way leads to the red X"""
import math
import numpy as np
from PIL import Image, ImageOps
import art, atelier, ideas as I, letters, poster as P, ui as V, uipaint as U_
from atelier import nz
from ideas import N, back, box, fit, group, icon, keep, pic, plain, text, thing_
from paint import rgb, shift
from poster import Art, F, metal, sm
from uistyle import Theme, RARE
st = atelier.st
def say(words, style, w, h, x=0, y=0, at="tl", T=None, **k): return V.lettering(T or Theme("arena"), words, w, h, x, y, at, style=style, **k)
def cut(A, m, r=2.0): return np.clip(m - P.blur(m, r * A.k), 0, 1) * 2

# ================================================================ 1  the comic page fight
@keep
def stroke_(w, h, colors, seed=1, flip=False, frame=True):
    """a health bar that is one stroke of a wet brush"""
    A = Art(w + 40, h + 30, 2.0); X, Y = A.X - 20, A.Y - 15; e = (nz(X, 0 * Y, 60, seed) * 4 + nz(X, 0 * Y, 14, seed + 1) * 2.0); f = (nz(X, 0 * Y, 50, seed + 2) * 4 + nz(X, 0 * Y, 12, seed + 3) * 2.0); taper = st(X, -2, 26) * (1 - st(X, w - 34 + nz(Y, 0 * X, 5, seed + 4) * 26, w + 2)); m = np.clip((np.minimum(Y - 3 - e, h - 3 - f - Y)) * A.k + .5, 0, 1) * (taper > .5); m = P.blur(m, .5 * A.k)
    dry = st(nz(X, Y, 2.6, seed + 6, (26, 1)), .25, .5) * st(X, w * .55, w * .98); m = m * (1 - dry * .9)
    A.put(m, list(colors)); A.dark(m * np.clip((Y - h * .62) / (h * .4), 0, 1), .30); A.glow(m * st(nz(X, Y, 3.2, seed + 8, (30, 1)), .1, .4) * np.clip(1 - Y / (h * .7), 0, 1), "#ffffff", .34); im = A.image(); return ImageOps.mirror(im) if flip else im
@keep
def torn(w, h, color="#f7f0e0", seed=1, edge="#141014"):
    """a scrap of torn paper with an inked border"""
    A = Art(w + 24, h + 24, 2.0); X, Y = A.X - 12, A.Y - 12; g = lambda s, a, b: nz(a, b, 16, s) * 3 + nz(a, b, 4.5, s + 9) * 1.4; d = np.minimum.reduce([X - 2 - g(seed, Y, 0 * X), w - 2 - X - g(seed + 1, Y, 0 * X), Y - 2 - g(seed + 2, X, 0 * Y), h - 2 - Y - g(seed + 3, X, 0 * Y)]); m = np.clip(d * A.k + .5, 0, 1); A.drop(m, 3, 5, 4, .5); A.put(m, edge); i = np.clip((d - 3.2) * A.k + .5, 0, 1); A.put(i, "#ffffff"); i2 = np.clip((d - 5.2 - nz(X, Y, 7, seed + 5) * 1.2) * A.k + .5, 0, 1); A.put(i2, [shift(color, .1), color, shift(color, -.10)]); A.dark(i2 * st(nz(X, Y, 3, seed + 7), .2, .6), .10); return A.image()
@keep
def eyes(who, w, h, tone="#d81f30"):
    """the cut-in: only the eyes of a character, in a slanted strip"""
    im = atelier.hero_cel(who, 1500, True, line=1.3); im = im.crop(im.getbbox()); A = Art(w + 30, h + 30, 2.0); q = lambda d: [(15 + h * .28 - d, 15 - d), (15 + w + d, 15 - d), (15 + w - h * .28 + d, 15 + h + d), (15 - d, 15 + h + d)]; m = A.mask(q(4)); A.drop(m, 4, 7, 6, .5); A.put(m, "#141014"); A.put(A.mask(q(1.5)), "#ffffff"); i = A.mask(q(-2)); A.put(i, [tone, shift(tone, -.55)]); a = np.abs(A.Y - 15 - h / 2); L = st(nz(A.X, A.Y, 5, 3, (40, 1)), .1, .3); A.put(i * L, "#ffffff", .35); B = Art(A.w, A.h, A.k); fw = w * 1.02; B.paste(im, 15 + w * .52, 15 + h * .5 + fw * im.height / im.width * .27, fw); A.put(B.A[..., 3] * i, B.A[..., :3]); return A.image()
def manga(level=3, left="YOU", right="RIVAL", hp=(.78, .46), time=74, combo=17, power=1.0, me="ronin", foe="cyber", skills=(("fist", "1", 0), ("fire", "2", .55), ("bolt", "3", 0), ("shield", "4", 0)), ult="G"):
    T = Theme("ink"); o = []; W, H = 368, 46; bl = "#141014"
    for i, (nm, who, v) in enumerate(((left, me, hp[0]), (right, foe, hp[1]))):
        s = 1 if i == 0 else -1; at = "tl" if i == 0 else "tr"; side = "l" if i == 0 else "r"; g = group(W + 120, 130, s * 78, 12, at, name="side_" + "ab"[i], touch=dict(x=s * (160 if i == 0 else 30), k=.74)); f = I.keep_face(who, i == 1); col = ("#8dff7a", "#2fbf3f") if v > .5 else ("#ffd24a", "#f08a1f") if v > .25 else ("#ff6a5a", "#d8141f"); nm_ = "health_" + "ab"[i]
        track = pic(stroke_(W, H, ("#3a3034", "#1d171b"), 3 + i, i == 1), W + 40, H + 30, s * 86, -3, at, name=nm_, bar=v, flip=i == 1 or None); g.add(track)
        for part, vv, cc in (("lag", min(1, v + .08), ("#ffffff", "#ffd8a0")), ("fill", v, col)): c = N("group", round((W + 40) * vv, 1), H + 30, 0, 0, side, clip=True, name=f"{nm_}_{part}", part=part); track.add(c.add(pic(stroke_(W, H, cc, 3 + i, i == 1), W + 40, H + 30, 0, 0, side)))
        g.add(pic(torn(104, 104, "#e0303c" if i == 0 else "#2f6fd8", 4 + i), 128, 128, s * -10, -4, at, art=True), pic(f, 112, 112, s * -2, 2, at, name="face_" + "ab"[i]), text(T, nm, 260, 36, s * 124, 56, at, size=34, font="num", color="white", al=side, say=(bl, 5), up=True)); o.append(g)
    t = group(132, 118, 0, 6, "t", name="clock"); t.add(pic(torn(112, 84, "#fff8e8", 9), 136, 108, 0, 0, "t", art=True), text(T, time, 110, 70, 0, 18, "t", size=66, font="num", color=bl, al="c", name="time")); o.append(t)
    c = group(330, 200, 36, -60, "l", name="combo", turn=-7, touch=dict(x=52, y=-26, k=.8)); c.add(pic(I.burst_(360, "#ffd21e", bl), 214, 214, 0, 0, "l", art=True, lv=2), text(T, combo, 180, 100, 18, -8, "l", size=98, font="num", color="#ffffff", al="c", say=(bl, 5), name="combo_number"), say("HITS", "comic", 150, 70, 176, 22, "l", art=True, name="hits")); o.append(c)
    if power >= 1: o.append(pic(eyes(me, 310, 100), 340, 130, 10, -74, "bl", art=True, name="cut_in", enter="slide", idle="pulse", lv=2, touch=dict(hide=True)))
    p = group(330, 64, 14, -12, "bl", name="power_box", touch=dict(at="b", x=-120, y=-8, k=.8)); track = pic(stroke_(284, 34, ("#3a3034", "#1d171b"), 8), 324, 64, 0, 0, "bl", name="power", bar=power); q = N("group", 324 * power, 64, 0, 0, "l", clip=True, name="power_fill", part="fill"); track.add(q.add(pic(stroke_(284, 34, ("#fff08a", "#ffb01f"), 8), 324, 64, 0, 0, "l"))); p.add(track, text(T, "ULTIMATE", 230, 34, 34, -13, "bl", size=30, font="num", color="white", say=(bl, 5))); o.append(p)
    n = len(skills); b = group(n * 104 + 134, 138, 0, -14, "b", name="skills", touch=dict(hide=True))
    for j, (ic, key, cd) in enumerate(skills): b.add(I.card_slot(T, torn(88, 88, "#fff3dc", 11 + j), 112, ic, 66, j * 104 - 4, -12, "bl", key, cd, f"skill{j + 1}", bl))
    b.add(I.card_slot(T, torn(108, 108, "#ff4a4f", 21), 134, "crown", 86, 4, -12, "br", ult, 0, "ult", bl, "pulse" if power >= 1 else None)); o.append(b); a = group(372, 340, -22, -18, "br", name="skills_touch", touch_only=True)
    for j, ((ic, key, cd), (x, y)) in enumerate(zip(skills, ((-262, -4), (-250, -112), (-172, -196), (-66, -236)))): a.add(I.card_slot(T, torn(88, 88, "#fff3dc", 11 + j), 100, ic, 60, x, y, "br", None, cd, f"skill{j + 1}", bl))
    a.add(I.card_slot(T, torn(108, 108, "#ff4a4f", 21), 104, "crown", 66, 14, -132, "br", None, 0, "ult", bl)); o.append(a); return T, o

# ================================================================ 2  brass and glass
@keep
def globe(d, tone, v=.72, seed=1, part="all"):
    """a glass ball full of glowing liquid in a brass claw. part: back (empty ball), liquid (full to the brim, cut by the bar), front (glass and claw)"""
    A = Art(d + 60, d + 60, 2.0); c = (d + 60) / 2; R = d / 2; x, y = (A.X - c) / R, (A.Y - c) / R; r = np.hypot(x, y); ring_ = np.clip((1.16 - r) * R * A.k, 0, 1) * np.clip((r - .95) * R * A.k, 0, 1); m = A.disc(c, c, R * .99); lv = 1 - 2 * v if part != "liquid" else -1.2
    if part in ("all", "back"): o = A.disc(c, c, R * 1.17); A.drop(o, 0, 8, 9, .6); A.put(o, "#1a0f08"); A.put(m, ["#2a2230", "#0c0910"])
    if part == "back": return A.image()
    wave = lv + .045 * np.sin(x * 5 + seed) + .02 * np.sin(x * 11); liq = np.clip((y - wave) * R * A.k, 0, 1) * m * (part != "front"); z = np.sqrt(np.clip(1 - r * r, 0, 1)); q = nz(A.X, A.Y, d * .28, seed, (1, 1.3)); A.put(liq, [shift(tone, .30), tone, shift(tone, -.55)]); A.glow(liq * st(q, .0, .6) * z, shift(tone, .55), .65); A.dark(liq * st(1 - z, .55, 1), .55); s = np.clip(1 - np.abs(y - wave) * R / 3, 0, 1) * m; A.glow(s, shift(tone, .8), .95); g = np.random.default_rng(seed)
    for _ in range(16): a, b = g.uniform(-.7, .7), g.uniform(lv + .1, .9); u = g.uniform(1.5, 5); A.glow(A.disc(c + a * R, c + b * R, u) * liq * (np.hypot((A.X - c - a * R) / u, (A.Y - c - b * R) / u) > .5), "#ffffff", .6)
    if part == "liquid": return A.image()
    if part == "front": A.put(np.exp(-(((x + .34) / .26) ** 2 + ((y + .52) / .14) ** 2)) * m, "#ffffff", .75); A.put(np.exp(-((r - .90) / .035) ** 2) * np.clip(-x * .5 + y * .8 - .35, 0, 1) * m, "#ffffff", .5); A.put(ring_ * 0, "#000")
    A.glow(np.exp(-(((x + .34) / .26) ** 2 + ((y + .52) / .14) ** 2)) * m, "#ffffff", .85); A.glow(np.exp(-((r - .90) / .035) ** 2) * np.clip(-x * .5 + y * .8 - .35, 0, 1) * m, "#ffffff", .7); A.put(ring_, metal(ring_, 7 * A.k))
    for k in range(4): a = math.pi / 4 + k * math.pi / 2; px, py = c + math.cos(a) * R * 1.10, c + math.sin(a) * R * 1.10; q = A.disc(px, py, R * .15); A.drop(q, 0, 3, 3, .5); A.puff(q, ["#ffe9a0", "#b8781f"], R * .05, 1, .9); A.puff(A.disc(px, py, R * .075), [shift(tone, .45), shift(tone, -.25)], R * .03, 1, .9)
    return A.image()
def crop_(path):
    """the liquid picture without its empty border above and below, so that 0 and 1 are the foot and the brim"""
    im = Image.open(path).convert("RGBA"); k = im.height / 196; return im.crop((0, int(19 * k), im.width, int(177 * k)))
@keep
def shelf(w, h):
    """the carved stone and brass beam between the globes"""
    A = Art(w + 40, h + 50, 2.0); x0, y0 = 20, 30; P_ = [(x0, y0 + 14), (x0 + 30, y0 + 14), (x0 + 46, y0), (x0 + w - 46, y0), (x0 + w - 30, y0 + 14), (x0 + w, y0 + 14), (x0 + w, y0 + h), (x0, y0 + h)]; m = A.mask(P_); A.drop(m, 0, 6, 8, .6); A.put(m, metal(m, 6 * A.k)); i = np.clip(P.blur(m, 5 * A.k) * 5 - 4, 0, 1); A.put(i, ["#4a4038", "#2c2520", "#1a1512"]); t = nz(A.X, A.Y, 26, 3); A.put(i * st(t, .1, .3), "#5a4e44", .5); c = np.abs(nz(A.X, A.Y, 44, 6)); A.dark(i * (1 - st(c, .01, .04)), .7); A.glow(cut(A, i, 1.6) * (A.Y < y0 + h * .4), "#ffe0a8", .45)
    for s in (-1, 1): cx = x0 + w / 2 + s * w * .0; [A.put(q, metal(q, 3 * A.k)) for q in [A.mask(sm([(x0 + w / 2 + s * 10, y0 + 2), (x0 + w / 2 + s * 60, y0 - 16), (x0 + w / 2 + s * 120, y0 - 6), (x0 + w / 2 + s * 170, y0 + 3), (x0 + w / 2 + s * 110, y0 + 5)], n=6))]]
    q = A.mask([(x0 + w / 2 - 20, y0 + 2), (x0 + w / 2, y0 - 24), (x0 + w / 2 + 20, y0 + 2), (x0 + w / 2, y0 + 22)]); A.drop(q, 0, 3, 3, .5); A.put(q, metal(q, 4 * A.k)); q = A.mask([(x0 + w / 2 - 12, y0 + 1), (x0 + w / 2, y0 - 14), (x0 + w / 2 + 12, y0 + 1), (x0 + w / 2, y0 + 14)]); A.puff(q, ["#ff8a7a", "#c81430"], 4, 1, .9); return A.image()
@keep
def socket(d, tone=None):
    A = Art(d + 16, d + 16, 2.0); c = d / 2 + 8; R = d / 2; o = lambda r: A.mask([(c + math.cos(a) * r, c + math.sin(a) * r) for a in np.arange(8) * math.pi / 4 + math.pi / 8]); m = o(R * 1.04); A.drop(m, 0, 3, 4, .6); A.put(m, metal(m, 4 * A.k)); i = o(R * .90); b = rgb(tone) if tone else rgb("#3a3444"); A.put(i, [shift(b, -.65), shift(b, -.25)]); A.glow(i * A.light(c, c + R * .4, R * 1.1), shift(b, .3), .5 if tone else .2); A.dark(i * np.clip((c - R * .45 - A.Y) / (R * .4), 0, 1), .55); return A.image()
def globes(level=3, hp=.72, mana=.55, hp_text="720", mana_text="110", coins="12,480", gems="350", quest=("The Lost Forge", "Find 3 fire stones", "1 / 3"), items=(("sword", "rare", None), ("bow", "epic", "24"), ("potion", "uncommon", "5"), ("wand", "legendary", None), ("fire", None, None)), xp=.62, level_=24):
    T = Theme("royal"); o = []; dk = "#150c06"; W = 520; g = group(W + 330, 200, 0, 0, "b", name="bar", touch=dict(k=.66, y=0)); g.add(pic(shelf(W, 92), W + 40, 142, 0, -4, "b", art=True, name="shelf"))
    for s, tone, v, t, nm in ((-1, "#e0202c", hp, hp_text, "health"), (1, "#2a6cf0", mana, mana_text, "mana")): g.add((lambda ball: ball.add(N("group", 196, round(158 * v, 1), 0, -20, "b", clip=True, name=nm + "_fill", part="fill").add(pic(crop_(globe(150, tone, 1, 2 + s, "liquid")), 196, 158, 0, 0, "b")), pic(globe(150, tone, v, 2 + s, "front"), 196, 196, 0, 0, "c")))(pic(globe(150, tone, v, 2 + s, "back"), 196, 196, s * (W / 2 + 62), 0, "b", name=nm, bar=v, tall=True)), text(T, t, 110, 44, s * (W / 2 + 62), -86, "b", size=38, font="num", color="white", al="c", say=(dk, 5), name=nm + "_text"))
    n = len(items)
    for j, (ic, r, ct) in enumerate(items): g.add(I.card_slot(T, socket(78, RARE.get(r)), 90, ic, 54, (j - (n - 1) / 2) * 92, -30, "b", str(j + 1), 0, f"item{j + 1}", dk, count=ct))
    g.add(V.meter(T, "xp", xp, W - 130, 14, 0, -8, "b", "gold")); o.append(g); lv = group(74, 60, 0, -130, "b", name="level_box", touch=dict(y=-88, k=.9)); o.append(lv.add(text(T, level_, 70, 44, 0, 0, "c", size=42, font="num", color="#ffe9a8", al="c", say=(dk, 5), name="level")))
    q = plain(T, 318, 108, 22, 84, fill=["#f6e6c2", "#dcc190"], r=6, line=["#8a5a20", "#5a3410"], lw=4, shadow=(0, 6, 10, "#000000", .45), name="quest", touch=dict(hide=True)); q.add(icon(T, "scroll", 40, 12, 12, "tl", "#a8641f", style="chunky"), text(T, quest[0], 240, 32, 60, 12, size=27, font="title", color="#5a2408", name="quest_title"), text(T, quest[1], 280, 28, 18, 50, size=23, color="#3f2a14", name="quest_text"), text(T, quest[2], 80, 26, -14, 76, "tr", size=23, font="num", color="#8a3a10", al="r")); o.append(q)
    for j, (ic, v) in enumerate((("coin", coins), ("gem", gems))): o.append(plain(T, 176, 46, -22, 18 + j * 54, "tr", fill=["#2c2520", "#15100c"], r=23, line=["#fff2b8", "#a86a1c"], lw=2.5, name="money_" + ic, touch=dict(k=.86)).add(icon(T, ic, 50, -10, -1, "l", "nature", style="chunky", edge=dk), text(T, v, 114, 36, 50, 0, "l", size=30, font="num", color="#fff0c4", name=ic + "s")))
    return T, o

# ================================================================ 3  inside the helmet
@keep
def arc(d, frm, to, w=10, tone="#39e6ff", v=1.0, ticks=0, soft=True):
    """a curved bar of light round the aim. v: how much of it is lit"""
    A = Art(d + 60, d + 60, 1.6); c = (d + 60) / 2; R = d / 2; r = np.hypot(A.X - c, A.Y - c); a = np.degrees(np.arctan2(A.Y - c, A.X - c)); t = (a - frm) / (to - frm); t = np.where(t < -.5, (a + 360 - frm) / (to - frm), t); on = (t >= 0) & (t <= 1); band = np.clip((w / 2 - np.abs(r - R)) * A.k + .5, 0, 1) * on; gap = np.ones_like(r) if not ticks else (np.abs((t * ticks) % 1 - .5) < .46).astype(F); A.put(band * gap, "#06121a", .62); lit = band * gap * (t <= v); A.put(P.blur(lit, 5 * A.k) * .7, tone, .55); A.put(lit, [shift(tone, .45), tone]); A.put(np.clip(1.1 - np.abs(r - R - w * .95), 0, 1) * on, tone, .75); return A.image()
@keep
def glass(level):
    """the rim of the helmet: dark corners, a thin line of light, a breath of dirt"""
    A = Art(1280, 720, 1.0); x, y = (A.X - 640) / 640, (A.Y - 350) / 370; d = np.abs(x) ** 3.4 + np.abs(y) ** 3.0; A.put(st(d, .92, 1.30), "#04080c", .96); A.put(np.clip(1 - np.abs(d - .93) / .012, 0, 1), "#39e6ff", .55); A.put(np.clip(1 - np.abs(d - .97) / .010, 0, 1), "#0c2a38", .9); A.put(st(1 - np.abs((x + y * .5) - .62) / .10, 0, 1) * (d < .92), "#c8f4ff", .05); A.put(st(1 - np.abs((x + y * .5) - .86) / .03, 0, 1) * (d < .92), "#c8f4ff", .06); return A.image()
def visor(level=3, hp=.86, armor=.5, ammo=(24, 120), time="4:12", score=("ALPHA", 32, "OMEGA", 28), kit=(("bolt", "Q", .4), ("shield", "E", 0)), warn="ENEMY 42M", tone="#39e6ff"):
    T = Theme("neon"); dk = "#04121a"; o = [pic(glass(1), 4000, 4000, 0, 0, "c", back=True, art=True, name="helmet", lv=2, through=True)]; g = group(420, 420, 0, 0, "c", name="aim", touch=dict(k=.62)); g.add(pic(arc(300, 128, 232, 12, "#ff5a5f" if hp < .3 else "#7dff9a", hp, 10), 360, 360, 0, 0, "c", name="health", art=True, through=True), pic(arc(300, 52, -52, 12, tone, armor, 10), 360, 360, 0, 0, "c", name="armor", art=True, through=True), icon(T, "crosshair", 60, 0, 0, "c", "white", style="flat", edge=dk, name="dot"), text(T, f"{hp * 100:.0f}", 90, 40, -34, 0, "l", size=34, font="num", color="#c8ffd6", al="r", say=(dk, 4), name="health_text"), text(T, f"{armor * 100:.0f}", 90, 40, 34, 0, "r", size=34, font="num", color="#c8f6ff", al="l", say=(dk, 4), name="armor_text")); o.append(g)
    t = group(520, 60, 0, 34, "t", name="score", touch=dict(k=.8, y=14)); t.add(plain(T, 116, 48, 0, 0, "c", fill="#04121a", alpha=.75, shape="cut", r=12, line=tone, lw=2).add(text(T, time, 104, 38, 0, 0, "c", size=33, font="num", color="white", al="c", name="time")))
    for s, nm, v, c in ((-1, score[0], score[1], "#4aa8ff"), (1, score[2], score[3], "#ff6a5a")): t.add(text(T, v, 90, 48, s * 110, 0, "c", size=44, font="num", color="white", al="c", say=(dk, 5), name="score_" + "ab"[s > 0]), text(T, nm, 110, 28, s * 200, 0, "c", size=24, font="num", color=V.hexa(shift(c, .45)), al="c", say=(dk, 5)), plain(T, 150, 4, s * 150, 30, "c", fill=c))
    o.append(t); a = group(300, 120, -96, -64, "br", name="ammo_box", touch=dict(at="r", x=-30, y=-96, k=.76)); a.add(text(T, ammo[0], 170, 92, -96, 0, "r", size=92, font="num", color="white", al="r", say=(dk, 6), name="ammo"), text(T, f"/ {ammo[1]}", 96, 40, 0, 16, "r", size=36, font="num", color="#c8f6ff", al="l", say=(dk, 5), name="ammo_rest"), *[plain(T, 5, 16, -8 - j * 9, -2, "br", fill="white" if j < ammo[0] * 30 // max(ammo[0], 30) else "#2a4a58") for j in range(30)]); o.append(a)
    k = group(220, 104, 100, -58, "bl", name="kit", touch=dict(hide=True)); [k.add(V.slot(T, ic, 82, j * 100, -16, "bl", key=key, cool=cd, name=f"skill{j + 1}")) for j, (ic, key, cd) in enumerate(kit)]; o.append(k); o.append(plain(T, 236, 40, 0, 118, "t", fill="#2a0c10", alpha=.80, shape="cut", r=10, line="#ff5a5f", lw=2, name="warn", idle="pulse", touch=dict(y=78, k=.8)).add(icon(T, "warn", 28, 12, 0, "l", "#ff8a7a", style="flat"), text(T, warn, 180, 30, 48, 0, "l", size=26, font="num", color="#ffd0c8", name="warn_text"))); return T, o

# ================================================================ 4  the market stall
@keep
def stall_back(level):
    A = Art(1280, 720); bg = atelier.world("valley", 1280, 720).convert("RGB").resize((A.W, A.H)).filter(I.Image_blur(5)); A.A[..., :3] = np.asarray(bg, F) / 255; A.A[..., 3] = 1; A.dark(A.all, .18, "#2a1a10"); wd = lambda m, c="#a86a34", s=1, across=False: (A.drop(m, 0, 8, 10, .5), A.put(m, [shift(c, .10), c, shift(c, -.25)]), A.put(m * st(np.sin((A.Y if not across else A.X) * .55 + nz(A.X, A.Y, 90, s, (5, 1) if not across else (1, 5)) * 9) * .5 + .5, .62, .95), shift(c, -.42), .45), A.glow(cut(A, m, 1.4) * .8, "#ffe0a8", .35))
    for x in (74, 1206): wd(A.mask([(x - 26, 40), (x + 26, 40), (x + 26, 740), (x - 26, 740)]), "#7a4a26", 3, True)
    m = A.mask([(100, 118), (1180, 118), (1180, 566), (100, 566)]); A.put(m, ["#4a2e1c", "#2c1a10"]); [A.dark(m * (np.abs((A.X - 100) % 90 - 45) > 43.4), .5) for _ in (0,)]; A.dark(m * np.clip((250 - A.Y) / 130, 0, 1), .6); A.glow(m * A.light(640, 300, 620, 380, 1.4), "#ffb45a", .40)
    for y in (330, 528): wd(A.mask([(88, y), (1192, y), (1200, y + 24), (80, y + 24)]), "#b8783e", y); A.dark(m * np.clip(1 - np.abs(A.Y - y - 40) / 18, 0, 1), .45)
    wd(A.mask([(20, 566), (1260, 566), (1280, 620), (0, 620)]), "#c98a48", 8); wd(A.mask([(24, 620), (1256, 620), (1256, 740), (24, 740)]), "#8f5a2e", 9); [A.dark(A.mask([(x, 622), (x + 3, 622), (x + 3, 740), (x, 740)]), .6) for x in range(130, 1240, 118)]
    n = 13; w = 1290 / n
    for i in range(n): x0 = -5 + i * w; q = A.mask([(x0 + (640 - x0) * .10, -10), (x0 + w + (640 - x0 - w) * .10, -10), (x0 + w, 104), (x0, 104)]); e = A.disc(x0 + w / 2, 104, w / 2, 34) * (A.Y > 103); c = ("#e2453c", "#fff4de")[i % 2]; k = np.maximum(q, e); A.drop(k, 0, 9, 8, .35); A.put(k, [shift(c, .08), c, shift(c, -.22)]); A.dark(k * np.clip(1 - np.abs(A.Y - 104) / 5, 0, 1), .25); A.glow(k * np.clip(1 - A.Y / 60, 0, 1), "#ffffff", .25)
    return A.image()
@keep
def tag_(w, h, tone="#fff1cf"):
    """a price tag of card on a string"""
    A = Art(w + 20, h + 34, 2.0); Q = [(10 + 12, 24), (w + 10 - 12, 24), (w + 10, 24 + 14), (w + 10, 24 + h), (10, 24 + h), (10, 24 + 14)]; A.put(A.line([(w / 2 + 10, 0), (w / 2 + 10, 32)], 2), "#e9d7b0"); m = A.mask(Q); A.drop(m, 1, 3, 3, .5); A.put(m, [shift(tone, .3), tone, shift(tone, -.10)]); A.dark(cut(A, m, 1.3), .35, "#7a4a20"); A.put(A.disc(w / 2 + 10, 33, 4.5), "#4a2e1c"); return A.image()
def stall(level=3, title="OWL'S STALL", coins="12,480", gems="350", items=(("sunblade", "Sunblade", 1200, "coin"), ("tidebow", "Tide Bow", 1500, "coin"), ("potion", "Speed Potion", 80, "gem"), ("oathshield", "Oath Shield", 900, "coin"), ("starstaff", "Star Staff", 2100, "coin"), ("egg", "Lucky Egg", 350, "gem"), ("grimoire", "Grimoire", 1800, "coin"), ("reaver", "Reaver", 2600, "coin")), deal=("TODAY", "-50%"), keeper="owl"):
    T = Theme("cozy"); dk = "#3a2010"; o = [back(stall_back(1 if level < 2 else 3))]; o.append(say(title, "wood", 520, 100, 0, 8, "t", T, name="title", enter="drop", bend="arch", how=.25, touch=dict(k=.8)))
    n = 4; S = 226; x0 = -((n - 1) * S) / 2 - 118
    for j, (it, nm, cost, mon) in enumerate(items[:8]):
        r, c = divmod(j, n); q = group(204, 190, x0 + c * S, -128 + r * 198 - 24, "c", name="buy_" + it, act="buy_" + it, press=True, enter="pop", wait=.05 * j, touch=dict(k=.98)); q.add(pic(I.goods_(it), 136, 136, -14, 8, "t", idle=None, name="pic_" + it), pic(tag_(104, 44), 124, 78, 58, 60, "t").add(icon(T, mon, 30, 16, 16, "l", "nature", style="chunky", edge=dk), text(T, f"{cost:,}", 72, 32, 46, 14, "l", size=27, font="num", color=dk)), text(T, nm, 200, 30, 0, -4, "b", size=25, font="title", color="#fff4d8", al="c", say=("#2a1608", 5))); o.append(q)
    k = group(232, 330, -14, -30, "br", name="keeper", touch=dict(k=.86)); k.add(pic(I.goods_(keeper, 700), 232, 232, 0, 0, "b", art=True, name="owl", idle="float"), pic(I.burst_(260, "#ffd21e", "#5a2408"), 142, 142, -20, 0, "t", name="deal", idle="pulse", lv=2).add(text(T, deal[0], 110, 28, 0, -20, "c", size=25, font="num", color=dk, al="c"), text(T, deal[1], 116, 44, 0, 12, "c", size=40, font="num", color="#c81f2a", al="c"))); o.append(k)
    for j, (ic, v) in enumerate((("coin", coins), ("gem", gems))): o.append(plain(T, 180, 48, 118 + j * 196, -34, "bl", fill=["#fff4d8", "#ecd2a0"], r=12, line="#6b3d1c", lw=4, name="money_" + ic, touch=dict(k=.94)).add(icon(T, ic, 52, -10, -1, "l", "nature", style="chunky", edge=dk), text(T, v, 116, 36, 50, 0, "l", size=30, font="num", color=dk, name=ic + "s")))
    x = V.button(T, "", 58, 58, -22, 18, "tr", "bad", "close", act="close"); o.append(x.on(main=None, name="close")); return T, o

# ================================================================ 5  the capsule machine
@keep
def machine(level, tone="#e8364f"):
    A = Art(520, 700, 1.6); c = 260; g = np.random.default_rng(4); body = [(70, 400), (450, 400), (474, 640), (46, 640)]; foot = A.mask([(30, 636), (490, 636), (500, 682), (20, 682)]); A.drop(foot, 0, 10, 14, .6); A.puff(foot, [shift(tone, -.2), shift(tone, -.55)], 12, 1, .5); m = A.mask(sm(body, n=2)); A.drop(m, 0, 6, 10, .4); A.puff(m, [shift(tone, .18), tone, shift(tone, -.32)], 26, 1, .5); d = A.disc(c, 236, 214, 206); A.drop(d, 0, 8, 12, .35); A.put(d, ["#24406a", "#101c38"], .96)
    cols = [("#ff6a7a", "#fff"), ("#5ac8ff", "#fff"), ("#ffd23a", "#fff"), ("#8aff8a", "#fff"), ("#c08aff", "#fff"), ("#ff9ad8", "#fff")]
    for i in range(46):
        a = g.uniform(0, 6.28); rr = math.sqrt(g.random()) * 168; x, y = c + math.cos(a) * rr, 288 + math.sin(a) * rr * .62
        if y < 190 or math.hypot((x - c) / 178, (y - 236) / 170) > 1: continue
        r = g.uniform(27, 34); t = g.uniform(-.9, .9); q = A.disc(x, y, r); cc = cols[g.integers(len(cols))]; A.drop(q, 0, 3, 4, .45); u = (A.X - x) * math.sin(t) + (A.Y - y) * math.cos(t); A.puff(q * (u > 0), [cc[0], shift(cc[0], -.25)], r * .3, 1, .8); A.puff(q * (u <= 0), ["#ffffff", "#dfe8f4"], r * .3, 1, .8); A.put(q * (np.abs(u) < 1.6), "#2a2038", .6)
    r = np.hypot((A.X - c) / 214, (A.Y - 236) / 206); A.glow(np.exp(-((r - .93) / .05) ** 2) * d, "#bfe6ff", .55); A.glow(np.exp(-(((A.X - 158) / 44) ** 2 + ((A.Y - 122) / 74) ** 2)) * d, "#ffffff", .75); A.glow(np.exp(-((r - .86) / .02) ** 2) * d * np.clip((A.X - c) / 200 + (A.Y - 236) / 300 - .3, 0, 1) * 2, "#ffffff", .8); ring = A.mask(sm([(52, 392), (468, 392), (478, 432), (42, 432)], n=2)); A.drop(ring, 0, 5, 6, .5); A.put(ring, metal(ring, 9 * A.k)); cap = A.mask(sm([(188, 52), (206, 14), (314, 14), (332, 52), (300, 62), (220, 62)], n=4)); A.puff(cap, [shift(tone, .2), shift(tone, -.25)], 12, 1, .7)
    s = A.disc(172, 536, 62); A.drop(s, 0, 5, 6, .5); A.put(s, metal(s, 8 * A.k)); A.put(A.disc(172, 536, 49), ["#fff4c8", "#e0a83a"]); slot_ = A.mask(sm([(292, 474), (424, 474), (430, 606), (286, 606)], n=3)); A.put(slot_, metal(slot_, 7 * A.k)); i = A.mask(sm([(304, 486), (412, 486), (417, 594), (299, 594)], n=3)); A.put(i, ["#0a0710", "#2a1a2c"]); A.glow(i * A.light(358, 600, 80), "#ffb45a", .7); return A.image()
@keep
def crank():
    A = Art(130, 130, 2.0); m = A.mask([[(52, 14), (78, 14), (78, 116), (52, 116)], [(14, 52), (116, 52), (116, 78), (14, 78)]]); m = np.clip(P.blur(m, 5 * A.k) * 4 - 1.5, 0, 1); A.drop(m, 0, 5, 5, .5); A.puff(m, ["#ffffff", "#c9d2e2", "#8a94aa"], 9, 1, .9); q = A.disc(65, 65, 17); A.puff(q, ["#ff8a7a", "#c81430"], 7, 1, .9); return A.image()
def capsule(level=3, title="LUCKY EGGS", odds=(("common", "Common", "60%"), ("rare", "Rare", "27%"), ("epic", "Epic", "10%"), ("legendary", "Legendary", "2.5%"), ("mythic", "Mythic", "0.5%")), cost="350", money="gem", gems="4,820", left="3", prizes=(("drake", "mythic"), ("unicorn", "legendary"), ("fox_pup", "epic"), ("axolotl", "rare"))):
    """The odds plate must stay and must be true: Roblox forbids paid random things without them (and check PolicyService)"""
    T = Theme("candy"); ink = "#1c2a78"; o = [back(I.sky_back(3 if level > 1 else 1))]; o.append(say(title, "candy", 560, 130, 0, 8, "t", T, name="title", enter="drop", bend="arch", how=.35, touch=dict(k=.8))); m = group(440, 592, 0, 44, "c", name="machine", enter="pop", touch=dict(y=22, k=.86)); m.add(pic(machine(3), 440, 592, 0, 0, "c", art=True, name="body"), pic(crank(), 104, 104, -75, 158, "c", name="crank", act="turn", press=True, idle="pulse")); o.append(m)
    p = plain(T, 296, 330, 40, 26, "l", fill=["#ffffff", "#e6f1ff"], r=26, outer=ink, ow=5, line="white", lw=4, shadow=(0, 8, 12, "#10204a", .3), name="odds", touch=dict(x=66, k=.86)); p.add(text(T, "Your chances", 260, 34, 0, 16, "t", size=29, font="title", color=ink, al="c")); o.append(p)
    for j, (r, nm, v) in enumerate(odds): p.add(plain(T, 262, 44, 0, 60 + j * 51, "t", fill=[V.hexa(shift(RARE[r], .10)), V.hexa(shift(RARE[r], -.22))], r=12, name="odd_" + r).add(text(T, nm, 160, 32, 14, 0, "l", size=26, color="white", say=(V.hexa(shift(RARE[r], -.72)), 5)), text(T, v, 90, 32, -14, 0, "r", size=27, font="num", color="white", al="r", say=(V.hexa(shift(RARE[r], -.72)), 5))))
    q = group(300, 330, -40, 26, "r", name="prizes", touch=dict(x=-60, k=.86)); o.append(q); q.add(plain(T, 296, 330, 0, 0, "c", fill=["#ffffff", "#ffeaf6"], r=26, outer=ink, ow=5, line="white", lw=4, shadow=(0, 8, 12, "#10204a", .3)).add(text(T, "Inside now", 260, 34, 0, 16, "t", size=29, font="title", color=ink, al="c")))
    for j, (it, r) in enumerate(prizes): q.add(plain(T, 126, 126, (j % 2 - .5) * 136, 62 + (j // 2) * 134, "t", fill=[V.hexa(shift(RARE[r], .30)), V.hexa(shift(RARE[r], -.10))], r=18, line="white", lw=3, name="prize_" + it).add(pic(I.goods_(it), 112, 112, 0, 0, "c", idle="float" if j < 1 else None)))
    m.on(quiet=True); b = pic(I.jelly_(300, 92, "#4fdc3a"), 344, 136, 0, -2, "b", name="open", act="open", press=True, main=True, idle="shine", touch=dict(y=6, k=.88)); b.add(text(T, "Open", 130, 58, -56, -5, "c", size=52, font="title", color="white", al="c", say=("#12641a", 6)), icon(T, money, 52, 34, -5, "c", "nature", style="chunky", edge="#12641a"), text(T, cost, 90, 48, 104, -5, "c", size=42, font="num", color="white", al="c", say=("#12641a", 6))); o.append(b)
    o.append(plain(T, 178, 50, -92, 18, "tr", fill=["#ffffff", "#dff0ff"], r=25, outer=ink, ow=4, name="money_" + money, touch=dict(k=.9)).add(icon(T, money, 60, -12, -1, "l", "nature", style="chunky", edge=ink), text(T, gems, 112, 38, 54, 0, "l", size=34, color=ink, name=money + "s"))); x = V.button(T, "", 58, 58, -20, 14, "tr", "bad", "close", act="close"); o.append(x.on(main=None, name="close")); return T, o

# ================================================================ 6  the treasure map
@keep
def chart(level):
    A = Art(1280, 720); X, Y = A.X, A.Y; A.put(A.all, ["#5a3820", "#3a2212"]); A.dark(st(np.sin(Y * .30 + nz(X, Y, 160, 3, (7, 1)) * 12) * .5 + .5, .5, 1), .45); A.dark((np.abs(Y % 180 - 90) > 88.6), .7); g = np.random.default_rng(5); d = np.minimum.reduce([X - 60 - nz(Y, 0 * X, 60, 1) * 8 - nz(Y, 0 * X, 9, 2) * 4, 1224 - X - nz(Y, 0 * X, 50, 3) * 8 - nz(Y, 0 * X, 9, 4) * 4, Y - 34 - nz(X, 0 * Y, 70, 5) * 8 - nz(X, 0 * Y, 9, 6) * 4, 690 - Y - nz(X, 0 * Y, 60, 7) * 8 - nz(X, 0 * Y, 9, 8) * 4]); m = np.clip(d * A.k + .5, 0, 1); A.drop(m, 4, 12, 16, .7); A.put(m, ["#f7e6bd", "#ecd3a0", "#dcbc82"]); A.dark(m * st(nz(X, Y, 120, 9), .1, .7), .16, "#9a6a34"); A.dark(m * np.clip(1 - d / 46, 0, 1) ** 1.6, .55, "#8a5420"); A.dark(m * (np.abs(X - 640 - nz(Y, 0 * X, 80, 4) * 3) < 1.6), .25); A.glow(m * np.clip(1 - np.abs(X - 646) / 26, 0, 1), "#ffffff", .20); ink = "#4a2a14"
    for i in range(1, 9): A.put(A.line([(60 + i * 130, 40), (60 + i * 130, 688)], .8) * m, ink, .16); A.put(A.line([(66, 34 + i * 74), (1220, 34 + i * 74)], .8) * m, ink, .16)
    isl = ((250, 222, 116, 1), (560, 178, 92, 2), (930, 232, 128, 3), (330, 508, 120, 4), (690, 452, 104, 5)); S = np.full(X.shape, 999.0, F)
    for x, y, r, s in isl: a = np.arctan2(Y - y, X - x); q = np.hypot(X - x, (Y - y) * 1.25) / r + nz(np.cos(a) * 60 + s * 200, np.sin(a) * 60, 40, s) * .22 + nz(X, Y, 16, s) * .05; S = np.minimum(S, (q - 1) * r)
    for k, w in ((9, 1.6), (20, 1.3), (33, 1.0)): A.put(np.clip(w - np.abs(S - k), 0, 1) * m * (nz(X, Y, 24, k) > -.35), "#3f6a7a", .75)
    A.put(np.clip(.5 - S, 0, 1) * m, ["#cfd98a", "#a8bb62", "#8aa24e"]); A.put(np.clip(2.6 - np.abs(S), 0, 1) * m, ink); A.put(np.clip(1 - np.abs(S + 7) / 4, 0, 1) * m, "#f2e0a8", .9)
    for x, y, r, s in isl:
        for _ in range(9): u, v = x + g.uniform(-.55, .55) * r, y + g.uniform(-.42, .42) * r * .8; h = r * g.uniform(.14, .24); L = [(u - h * .8, v), (u, v - h * 1.2), (u + h * .8, v)]; A.put(A.mask(L), ["#f4e6b8", "#c8b878"]); A.put(A.mask([(u, v - h * 1.2), (u + h * .8, v), (u + h * .1, v)]), "#7a6a3a", .8); A.put(A.line(L, 1.6), ink)
    way = sm([(120, 640), (330, 560), (330, 420), (250, 270), (420, 180), (560, 210), (690, 330), (690, 450), (850, 400), (930, 262)], n=14, closed=False); L = np.r_[0, np.cumsum(np.hypot(*np.diff(way, axis=0).T))]
    for t in np.arange(0, L[-1], 24): p = [np.interp(t, L, way[:, i]) for i in (0, 1)]; q = [np.interp(min(t + 13, L[-1]), L, way[:, i]) for i in (0, 1)]; A.put(A.line([p, q], 4.2), "#a8281c", .92)
    cx, cy, R = 1112, 560, 78; [A.put(A.mask([(cx + math.cos(a) * R * k, cy + math.sin(a) * R * k), (cx + math.cos(a + .3) * R * .24, cy + math.sin(a + .3) * R * .24), (cx, cy), (cx + math.cos(a - .3) * R * .24, cy + math.sin(a - .3) * R * .24)]), c) for a, k, c in [(i * math.pi / 4, 1.0 if i % 2 == 0 else .62, "#8a3a1c" if i % 2 == 0 else "#c09050") for i in range(8)]]; A.put(np.clip(1.6 - np.abs(np.hypot(X - cx, Y - cy) - R * .80), 0, 1), ink)
    for _ in range(5): x, y = [(780, 580), (470, 330), (1060, 380), (180, 380), (820, 120)][_]; [A.put(A.line(sm([(x + i * 26 - 13, y), (x + i * 26, y - 7), (x + i * 26 + 13, y)], n=5, closed=False), 1.8), "#3f6a7a", .8) for i in range(3)]
    A.dark(np.clip(np.hypot((X - 640) / 760, (Y - 360) / 470) - .70, 0, 1) * 1.5, .65); return A.image()
@keep
def redx():
    A = Art(200, 200, 2.0); q = np.zeros_like(A.all)
    for s in (-1, 1): u = ((A.X - 100) * s + (A.Y - 100)) * .7071; v = ((A.X - 100) * -s + (A.Y - 100)) * .7071; q = np.maximum(q, np.clip((17 + nz(u, v, 12, 3 + s) * 5 - np.abs(v)) * A.k, 0, 1) * np.clip((82 + nz(v, u, 9, 5 + s) * 8 - np.abs(u)) * A.k, 0, 1))
    A.put(np.roll(q, (6, 4), (0, 1)), "#4a1008", .45); A.put(q, ["#ff4a3a", "#c81a14"]); A.dark(q * st(nz(A.X, A.Y, 7, 8), .25, .5), .35); return A.image()
@keep
def ship():
    A = Art(170, 170, 2.0); hull = A.mask(sm([(24, 104), (146, 104), (128, 140), (46, 140)], n=4)); A.drop(hull, 0, 5, 5, .5); A.puff(hull, ["#c07a3a", "#6a3a18"], 7, 1, .5); A.put(A.line([(86, 20), (86, 108)], 5), "#5a3014"); s = A.mask(sm([(90, 28), (138, 62), (134, 94), (90, 96)], n=5)); A.puff(s, ["#ffffff", "#e8d8b8"], 8, 1, .4); s = A.mask(sm([(82, 38), (44, 70), (46, 96), (82, 96)], n=5)); A.puff(s, ["#ff7a6a", "#c82a24"], 8, 1, .4); f = A.mask([(88, 10), (120, 18), (88, 28)]); A.put(f, "#1c1418"); return A.image()
def treasure(level=3, name="TIDE HUNTERS", places=(("Port", "home"), ("Crew", "users"), ("Forge", "hammer"), ("Fleet", "anchor"), ("Quests", "scroll")), coins="12,480", gems="350", play="SET SAIL"):
    T = Theme("voyage"); dk = "#2a1408"; o = [back(chart(1 if level < 2 else 3))]; spots = ((-390, -138), (-80, -182), (290, -128), (-310, 148), (50, 92)); o.append(say(name, "gold", 620, 118, 0, 4, "t", T, name="logo", enter="drop", bend="flag", how=.35, touch=dict(k=.78)))
    for j, ((n, ic), (x, y)) in enumerate(zip(places, spots)): w = V.U.width(n, T.label if hasattr(T, "label") else T.num, 30) + 74; q = plain(T, w, 48, x, y + 58, "c", fill=["#fff3d0", "#e6c78c"], shape="ribbon", r=12, line="#5a3010", lw=3.5, shadow=(0, 5, 6, "#2a1408", .5), act=n.lower(), press=True, name="go_" + n.lower(), enter="pop", wait=.08 * j, touch=dict(x=round(x * 1.0), y=round(y * .82 + 52))); q.add(icon(T, ic, 30, 24, 0, "l", "#8a3a1c", style="chunky"), text(T, n, w - 74, 34, 58, 0, "l", size=28, font="num", color=dk)); o.append(q)
    b = pic(redx(), 176, 176, 300, 148, "c", name="play", act="play", press=True, main=True, idle="pulse", enter="pop", touch=dict(x=300, y=104, k=.9)); b.add(say(play, "comic", 250, 84, 0, 62, "c", T, name="play_word")); o.append(b); o.append(pic(ship(), 124, 124, 20, -52, "l", name="ship", idle="float", art=True, lv=2, touch=dict(x=60)))
    for j, (ic, v) in enumerate((("coin", coins), ("gem", gems))): o.append(plain(T, 176, 48, 86 + j * 190, -30, "bl", fill=["#5a3318", "#2f190a"], r=10, line=["#ffe9a8", "#a8691f"], lw=3, name="money_" + ic, touch=dict(k=.9)).add(icon(T, ic, 50, -8, -1, "l", "nature", style="chunky", edge=dk), text(T, v, 116, 36, 50, 0, "l", size=30, font="num", color="#fff0c4", name=ic + "s")))
    return T, o
I.IDEAS.update(treasure=(treasure, "pirates, adventure, islands", "\u062e\u0631\u064a\u0637\u0629 \u0643\u0646\u0632"), manga=(manga, "fight HUD: comic page", "\u0634\u0627\u0634\u0629 \u0642\u062a\u0627\u0644: \u0635\u0641\u062d\u0629 \u0645\u0627\u0646\u062c\u0627"), globes=(globes, "RPG HUD: brass and glass", "\u0634\u0627\u0634\u0629 \u0645\u063a\u0627\u0645\u0631\u0629: \u0643\u0631\u0627\u062a \u0632\u062c\u0627\u062c"), visor=(visor, "shooter HUD: inside the helmet", "\u0634\u0627\u0634\u0629 \u0634\u0648\u062a\u0631: \u062f\u0627\u062e\u0644 \u0627\u0644\u062e\u0648\u0630\u0629"), stall=(stall, "shop: market stall", "\u0645\u062a\u062c\u0631: \u0628\u0633\u0637\u0629 \u0627\u0644\u0628\u0648\u0645\u0629"), capsule=(capsule, "eggs and spins: capsule machine", "\u0628\u064a\u0636: \u0645\u0627\u0643\u064a\u0646\u0629 \u0643\u0628\u0633\u0648\u0644\u0627\u062a"))
HUDS = ("manga", "globes", "visor")
