"""Makes whole game screens from one line, in any look, for Roblox Studio AND for the web.
    T = Theme("arena"); S = Screen("hud", T, hud_fight(T, left="KAI", right="REN"))
    S.picture("pc") .picture("phone")     what the player sees, without Studio
    S.check()                             reads the picture and the layout: contrast, sizes, fingers, overlaps, safe areas …
    S.save("out")                         out/hud.rbxui (UiKit.luau builds real ScreenGui objects) + out/hud.html (web) + pictures
A node: N(kind, w, h, x, y, at, **settings). kind: box text icon pic rays group. `at` = the point of the parent it hangs on AND its own anchor: tl t tr l c r bl b br.
x, y go right and down from there. Settings: name act touch(dict of changes on phones, hide=True) clip pc(only with keyboard) move(enter) idle sweep"""
import base64, contextlib, copy, io, json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps
import icons, render, uipaint as U
from paint import rgb, shift
from uistyle import GAMES, RARE, THEMES, Theme, contrast, hexa, lum, pick

AT = {"tl": (0, 0), "t": (.5, 0), "tr": (1, 0), "l": (0, .5), "c": (.5, .5), "r": (1, .5), "bl": (0, 1), "b": (.5, 1), "br": (1, 1)}
class N(dict):
    def __init__(s, kind, w, h, x=0, y=0, at="tl", **k): super().__init__(kind=kind, w=w, h=h, x=x, y=y, at=at, kids=[], **{a: b for a, b in k.items() if b is not None})
    def add(s, *kids): s["kids"] += [q for k in kids if k for q in (k if isinstance(k, (list, tuple)) and not isinstance(k, dict) else [k])]; return s
    def on(s, **k): s.update(k); return s
    def walk(s):
        yield s
        for q in s["kids"]: yield from q.walk()
    def find(s, name): return next((q for q in s.walk() if q.get("name") == name), None)
group = lambda w, h, x=0, y=0, at="tl", **k: N("group", w, h, x, y, at, **k)
_BOX = "shape r corners fill ang alpha fade line lw la lang line2 lw2 la2 gap outer ow lip lipc gloss top glow shadow inner tex texhow orn ornc ornat ornw gemc seed".split()
def box(T, part, w, h, x=0, y=0, at="tl", **k): own = {a: k.pop(a) for a in list(k) if a in _BOX}; return N("box", w, h, x, y, at, box=T.look(part, **own), **k)
def plain(T, w, h, x=0, y=0, at="tl", fill="bg", **k): own = {a: k.pop(a) for a in list(k) if a in _BOX}; return N("box", w, h, x, y, at, box=T.look("", shape=own.pop("shape", "round"), r=own.pop("r", 0), fill=fill, **own), **k)
def text(T, s, w, h, x=0, y=0, at="tl", size=22, font="body", color="ink", al="l", va="c", say=None, up=False, wrap=False, low=.6, **k):
    """font: title body num. say: outline (True: as titles of the look, or (colour, width))"""
    f = dict(title=T.title, body=T.body, num=T.num, label=T.label).get(font, font); s = str(s); s = s.upper() if up and T.d["up"] else s; o = T.d["say"] if say is True else say; col = T.c(T.d["title"]) if color == "title" else T.c(color); size = U.fit(s, f, size, w, h, low)
    return N("text", w, h, x, y, at, text=s, size=round(size, 1), font=f, color=col, al=al, va=va, wrap=wrap or None, stroke=o and T.c(o[0]), sw=o and round(o[1] * max(size, 16) / 40, 1), **k)
def icon(T, what, size, x=0, y=0, at="c", color="white", style=None, **k):
    """color "nature": the thing's own colours (flat looks draw it in one ink instead)"""
    style = style or T.d["icon"]; k.setdefault("edge", T.p["out"]); return N("icon", size, size, x, y, at, icon=what, color=(color if style not in ("flat", "line") else T.c("ink")) if color == "nature" else T.c(color), style=style, **k)
def pic(path, w, h, x=0, y=0, at="c", **k): return N("pic", w, h, x, y, at, pic=path, **k)
WORDS = dict(royal="gold", candy="candy", arena="comic", neon="neon", forge="stone", ink="brush", tactic="cyber", haunt="drip", glass=None, cozy="wood", pixel="pixel", cosmic="magic", sweet="sticker", speed="chrome", voyage="gold")      # which lettering belongs to which look
def lettering(T, words, w, h, x=0, y=0, at="tl", style=None, size=200, alt=None, **k):
    """big words as a drawn picture in the lettering of this look (letters.py), as large as fits into w x h. style: another one. How it is drawn: bend=, first=, swap=, under=, behind=. alt: the plain text node that stands in where pictures cannot be used"""
    import letters
    how = {a: k.pop(a) for a in ("bend", "how", "first", "swap", "under", "behind", "color") if a in k}; st = style or WORDS.get(T.name.split(":")[0]) or "comic"; st = "comic" if st == "brush" and T.light else st; p = letters.path(words, st, size, **how)
    from PIL import Image
    with Image.open(p) as im: q = min(w / im.width, h / im.height); W, H = im.width * q, im.height * q
    n = pic(p, round(W, 1), round(H, 1), x, y, at, **k); n["alt"] = alt; n["says"] = words; return n
def rays(T, size, x=0, y=0, at="c", color="gold", how=.55, **k): return N("rays", size, size, x, y, at, color=T.c(color), how=how, idle="spin", **k)
def thing(T, what, size, x=0, y=0, at="c", color="nature", **k): return pic(what, size, size, x, y, at, **k) if not isinstance(what, str) or "." in what else icon(T, what, size, x, y, at, color, **{**({"style": "tone"} if T.d["icon"] == "flat" else {}), **k})      # goods are always in colour, also where the signs are flat
GOODS_ART = dict(chest="chest", sword="flame_blade", bow="frost_bow", egg="egg", shield="shield", boot="boots", pet="dragon", potion="potion", gem="gem", crown="crown", trophy="trophy", star="star", coin="coin_pile")
def prize(T, what, size, x=0, y=0, at="c", color="nature", **k):
    """something the player can win or buy: a real 3D picture (assets/goods) where there is one, else the drawn sign. Any own picture works too: a path or a PIL image, for example art.item(my_model)"""
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "goods", str(GOODS_ART.get(what) if isinstance(what, str) else None) + ".png"); return pic(f, size * 1.12, size * 1.12, x, y - (size * .06 if at[0] == "t" else 0), at, **k) if color == "nature" and T.d["feel"] != "pixel" and T.name.split(":")[0] != "pixel" and os.path.exists(f) else thing(T, what, size, x, y, at, color, **k)
_hue = dict(primary="accent", buy="good", second="card", danger="bad", gold="gold", two="accent2")
tint = lambda T, c: [T.c(c + "+.22") if not c.startswith("#") else hexa(shift(c, .22)), T.c(c + "-.18") if not c.startswith("#") else hexa(shift(c, -.18))]


# ---------------------------------------------------------------- pieces
def button(T, label, w=220, h=60, x=0, y=0, at="tl", kind="primary", icon_=None, act=None, size=None, sub=None, **k):
    c = T.d.get("second", "card") if kind == "second" else _hue.get(kind, kind); base = T.p.get(c, c); ink = T.on(base, True); q = {}
    if T.d["button"].get("lip"): q["lipc"] = hexa(shift(base, -.42))
    if T.d["button"].get("glow"): q["glow"] = (T.d["button"]["glow"][0], base, T.d["button"]["glow"][2] if kind != "second" else 0)
    b = box(T, "button", w, h, x, y, at, fill=tint(T, c), act=act or label.lower().replace(" ", "_"), press=True, main=kind in ("primary", "buy", "gold") or None, **q, **k); size = size or min(h * .52, 34); f = T.label; label = label.upper() if T.d["up"] else label; ic = h * .56 if icon_ else 0; room = w - 34 - (T.d["button"].get("r", 0) if T.d["button"]["shape"] in ("slant", "hex", "brush") else 0) * 1.2; tw = room - (ic + 8 if ic else 0); size = U.fit(label, f, size, tw, h * .9 if not sub else h * .5, .5); W = min(U.width(label, f, size), tw) if label else 0; whole = W + (ic + (8 if label else 0) if ic else 0); up = -h * .03 if not sub else -h * .14; say = (T.d["say"][0], T.d["say"][1] * .8) if T.d["say"] and ink == "#ffffff" else None
    if ic: b.add(icon(T, icon_, ic, -whole / 2 + ic / 2, up if label else 0, "c", ink if T.d["icon"] in ("flat", "line", "glow") else "nature" if icon_ in icons.NATURE and T.d["icon"] == "chunky" else ink))
    if label: b.add(text(T, label, W + 8, size * 1.1, whole / 2 - W / 2, up, "c", size=size, font=f, color=ink, al="c", say=say))
    if sub: b.add(text(T, sub, w - 40, 22, 0, h * .24, "c", size=20, color=ink, al="c", say=say))
    return b
def meter(T, name, value, w=300, h=30, x=0, y=0, at="tl", color="good", icon_=None, label=None, flip=False, parts=0, size=None, full=None, lag=0, **k):
    """a bar that can be set live. value 0..1, flip empties toward the right side, parts: thin marks"""
    s = T.d["bar"]; e = (s.get("lw") or 0) if s.get("line") else 0; track = box(T, "bar", w, h, x, y, at, fill=["bg-.35", "bg"], name=name, bar=value, flip=flip or None, **k)
    if s["shape"] == "slant" and flip: track["box"]["shape"] = "slant2"
    iw, ih = w - 2 * e, h - 2 * e; look = dict(shape=track["box"]["shape"], r=max(0, s.get("r", 0) * (ih / h)) if s["shape"] != "round" else max(0, s.get("r", 0) - e), fill=[(0, T.c(color + "+.35")), (.48, T.c(color + "+.05")), (.52, T.c(color + "-.10")), (1, T.c(color + "-.30"))])
    if s.get("gloss"): look["gloss"] = s["gloss"]
    if s.get("alpha"): look["alpha"] = 1
    side = "r" if flip else "l"; lag = min(1, value + lag)
    for nm, v, f in ((name + "_lag", lag, [T.c("white"), T.c("gold")]), (name + "_fill", value, look["fill"])):
        c = N("group", round(iw * v, 1), ih, -e if flip else e, 0, side, clip=True, name=nm, part="lag" if nm.endswith("_lag") else "fill", idle=None); c.add(N("box", iw, ih, 0, 0, side, box=T.look("", **{**look, "fill": f}))); track.add(c)
    if full: track["full"] = full
    for i in range(1, parts): track.add(plain(T, 2, ih, e + iw * i / parts, 0, "l", fill="black", alpha=.45))
    z = size or min(max(h * .72, 18), 26)
    if label: track.add(text(T, label, w - 30, z * 1.05, (12 if icon_ else 0), 0, "c", size=z, font="num", color="white", al="c", say=(T.p["out"] if not T.light else T.p["ink"], 3.2), name=name + "_text"))
    if icon_: track.add(icon(T, icon_, h * 1.45, h * .15 if not flip else -h * .15, 0, side, color, style="chunky" if T.d["icon"] in ("chunky", "tone") else None).on(x=-h * .55 if not flip else h * .55))
    return track
def slot(T, what=None, size=84, x=0, y=0, at="tl", rare=None, count=None, key=None, cool=0, name=None, act=None, picked=False, color=None, level=None, **k):
    r = T.c(rare) if rare else None; q = dict(fill=["slot+.10", "slot-.12"] if not r else [hexa(shift(r, -.18)), hexa(shift(r, -.62))])
    if rare: q["line"] = [hexa(shift(r, .5)), r]
    if picked: q.update(line="white", lw=(T.d["slot"].get("lw") or 3) + 2, glow=(14, T.p["accent"], .8))
    b = box(T, "slot", size, size, x, y, at, name=name, act=act or name, press=True if (act or name) else None, sweep=cool if (cool or key) else None, **q, **k)
    if what: b.add(thing(T, what, size * .68, 0, 0, "c", color or "nature"))
    if cool: b.add(text(T, f"{cool * 8:.0f}", size, size * .5, 0, 0, "c", size=size * .42, font="num", color="white", al="c", say=("#07080d", 4), name=(name or "") + "_time"))
    if count is not None: b.add(text(T, count, size - 12, 24, -7, -4, "br", size=max(20, size * .25), font="num", color="white", al="r", say=(T.p["out"], 4)))
    if level: b.add(text(T, level, size - 12, 22, 7, 4, "tl", size=20, font="num", color="white", al="l", say=(T.p["out"], 4)))
    if key: b.add(plain(T, 26 + 9 * (len(key) - 1), 26, 0, 13, "b", fill="ink" if not T.light else "white", r=6, pc=True, keycap=key).add(text(T, key, 60, 22, 0, 0, "c", size=20, font="BuilderSansBold", color="bg" if not T.light else "ink", al="c")))
    return b
def pill(T, what, value, w=170, h=46, x=0, y=0, at="tl", name=None, color="nature", more=None, **k):
    b = box(T, "pill", w, h, x, y, at, fill=["bg", "bg-.25"] if not T.light else ["bg2", "bg"], **k); b.add(icon(T, what, h * 1.02, -h * .14, 0, "l", color, style="chunky" if T.d["icon"] in ("chunky", "tone") else None), text(T, value, w - h * 1.1 - (h * .9 if more else 14), h * .72, h * .98, 0, "l", size=h * .60, font="num", color="ink", name=name, al="l"))
    if more: b.add(button(T, "", h * .78, h * .78, -h * .11, 0, "r", "buy", "plus", act=more).on(small=True)); b["kids"][-1]["box"].update(shape="round", r=h * .25, lip=0, ow=0)
    return b
def window(T, title, w=1080, h=610, name="window", icon_=None, close=True, x=0, y=0, at="c", body=None):
    """a window with its title in the manner of the look. returns (window, inside): put your things in `inside` (y=0 is under the title)"""
    head = T.d["head"]; p = box(T, "panel", w, h, x, y, at, fill=["bg2", "bg"], name=name, window=True, enter=T.d["move"][0]); e = (T.d["panel"].get("lw") or 0); H = 78; tx = title.upper() if T.d["up"] else title; tw = U.width(tx, T.title, 42)
    lean = {"notch": 40, "wedge": 30, "slant2": 30, "plaque": 34, "cut": 22}.get(T.d["panel"]["shape"], 30)
    if head == "bar":
        c = [T.c("accent+.18"), T.c("accent-.10")]; r = max(0, T.d["panel"].get("r", 0) - e); p.add(plain(T, w - 2 * e, H, 0, e, "t", fill=c, r=r, corners=(r, r, 0, 0), shape="round" if T.d["panel"]["shape"] == "round" else "plain", gloss=.2 if T.d["button"].get("gloss") else None) if T.d["panel"]["shape"] != "pixel" else plain(T, w - 48, H - 14, 0, 14, "t", fill=c, shape="pixel", r=9)); p.add(text(T, title, w - 220, 50, 26 + (58 if icon_ else 0), e + 14, size=44, font="title", color="title", say=True, up=True)); top = H + e
        if icon_: p.add(icon(T, icon_, 58, 20, e + 10, "tl", "nature"))
    elif head in ("plate", "tab"):
        W = max(300, tw + 130 + (50 if icon_ else 0)); q = dict(fill=tint(T, "accent2" if head == "plate" and T.name.startswith(("royal", "voyage")) else "accent" if head == "tab" else "bg2")); pl = box(T, "button" if head == "tab" else "pill", W, 72, 0, -36 if head == "tab" else -34, "t", **q)
        if head == "tab" and T.d["button"].get("lip"): pl["box"]["lipc"] = T.c("accent-.42")
        if head == "plate": pl["box"].update(shape="hex", r=26, lw=max(3, pl["box"].get("lw") or 0), shadow=(0, 6, 10, "#000000", .5))
        if pl["box"].get("glow"): pl["box"]["glow"] = (12, T.p["accent"], .5)
        pl.add(text(T, title, W - 70 - (56 if icon_ else 0), 50, 26 if icon_ else 0, -2, "c", size=42, font="title", color="title" if head == "plate" or not T.light else "white", al="c", say=True, up=True)); p.add(pl); top = 54
        if icon_: pl.add(icon(T, icon_, 50, 26, -1, "l", "nature"))
    elif head == "brush":
        p.add(plain(T, tw + 150, 80, -14, -26, "tl", fill="accent", shape="brush", r=8, seed=4), text(T, title, tw + 40, 54, 46, -14, size=48, font="title", color="title", say=True, up=True)); top = 66
    else:
        p.add(plain(T, 8, 42, lean, 26, fill="accent", glow=(8, "accent", .7) if T.d["panel"].get("glow") else None), text(T, title, w - 260, 50, lean + 22, 22, size=44, font="title", color="title", say=True, up=True), plain(T, w - 2 * lean, 2, 0, 84, "t", fill=["accent", "bg2"], ang=0)); top = 92
    if close: c = button(T, "", 54, 54, 16 if head == "tab" else -16, -20 if head == "tab" else 15 + e * .5 if head in ("bar", "left") else 16, "tr", "danger", "close", act="close"); c["box"].update(r=min(c["box"].get("r") or 0, 14)); c.on(small=True, main=None); p.add(c.on(x=c["x"] - (22 if T.d["panel"]["shape"] == "wedge" else 0)))
    m = 26 + e; ins = group(w - 2 * m, h - top - m - 4, 0, top + 6, "t", name=(name + "_body")); p.add(ins); return p, ins
def tabs(T, names, w, h=54, x=0, y=0, on=0, side=False, gap=10):
    o = []; n = len(names); W = w if side else (w - gap * (n - 1)) / n
    for i, (nm, ic) in enumerate(names):
        a = i == on; q = dict(fill=tint(T, "accent") if a else ["card+.06", "card-.06"]); b = box(T, "card", W, h, x + (0 if side else i * (W + gap)), y + (i * (h + gap) if side else 0), act="tab_" + nm.lower(), press=True, chosen=a or None, **q); b["box"].pop("tex", None); b["box"].pop("glow", None); b["box"].pop("shadow", None); ink = T.on(T.p["accent" if a else "card"], a and contrast("#ffffff", T.p["accent"]) > 2.4); f = T.label; tw = U.width(nm.upper() if T.d["up"] else nm, f, 24); o.append(b.add(icon(T, ic, h * .62, 14, 0, "l", "nature" if T.d["icon"] in ("chunky", "tone") else ink), text(T, nm, W - h * .60 - 34, 30, h * .60 + 24, 0, "l", size=24, font=f, color=ink, up=True, say=(T.d["say"][0], T.d["say"][1] * .8) if a and T.d["say"] and ink == "#ffffff" else None)))
    return o
def ribbon(T, words, x=0, y=0, at="tl", color="gold", size=22): W = U.width(words.upper(), T.num, size) + 34; b = plain(T, W, size + 12, x, y, at, fill=tint(T, color), shape="ribbon" if T.d["button"]["shape"] not in ("slant", "brush") else "slant", r=10, idle="pulse"); return b.add(text(T, words.upper(), W - 20, size + 4, 0, -1, "c", size=size, font="num", color=T.on(T.p.get(color, color)), al="c", say=(hexa(shift(T.c(color), -.6)), 3) if T.on(T.p.get(color, color)) == "#ffffff" else None))
def price(T, cost, money, w, h, x=0, y=0, at="b", act=None, can=True): return button(T, str(cost), w, h, x, y, at, "buy" if can else "second", dict(coins="coin", gems="gem", robux="robux").get(money, money), act=act)
def goods(T, name, what, cost, money="coins", rare="common", tag=None, w=230, h=236, x=0, y=0, color=None, count=None, act=None):
    r = T.c(rare); b = box(T, "card", w, h, x, y, fill=[hexa(rgb(T.p["card"]) * .55 + rgb(r) * .45), hexa(rgb(T.p["card"]) * .85 + rgb(r) * .15)], rare=rare, act="look_" + name.lower().replace(" ", "_"), press=True, quiet=True); ink = T.on(b["box"]["fill"][0]); H = h - 122; f = T.label
    b.add(rays(T, H * 1.25, 0, 8, "t", "white", .32).on(y=10 - H * .12), prize(T, what, H * (.92 if tag else 1.0), 0, 20 if tag else 10, "t", color or "nature"), text(T, name, w - 24, 28, 0, -72, "b", size=25, font=f, color=ink, al="c", up=True))
    if count: b.add(text(T, count, 90, 28, -12, -106, "br", size=25, font="num", color="white", al="r", say=(T.p["out"], 4)))
    b.add(price(T, cost, money, w - 28, 50, 0, -14, "b", act=act or "buy_" + name.lower().replace(" ", "_")))
    if tag: b.add(ribbon(T, tag, 0, -14, "t"))
    return b


# ---------------------------------------------------------------- screens: every one returns a list of nodes that hang on the screen
def portrait(T, what, size, x=0, y=0, at="tl", color="accent", level=None):
    b = box(T, "slot", size, size, x, y, at, fill=tint(T, color)); b.add(thing(T, what, size * .74, 0, 0, "c", "white" if what in ("user", "users") else "nature"))
    if level: b.add(plain(T, 44, 30, 0, 12, "b", fill="gold", r=8, line="out", lw=2).add(text(T, level, 40, 24, 0, 0, "c", size=22, font="num", color=T.on(T.p["gold"]), al="c")))
    return b
def hud_fight(T, left="YOU", right="RIVAL", hp=(.78, .46), time=74, wins=(1, 0), combo=17, power=1.0, skills=(("fist", "1", 0), ("fire", "2", .55), ("bolt", "3", 0), ("shield", "4", 0)), ult=("crown", "G"), faces=("user", "skull")):
    o = []; W = 420
    for i, (nm, at) in enumerate(((left, "tl"), (right, "tr"))):
        s = 1 if i == 0 else -1; c = "accent2" if i == 0 else "accent"; al = "l" if i == 0 else "r"
        o.append(group(W + 90, 118, s * 86, 18, at, name="side_" + "ab"[i], touch=dict(x=s * (166 if i == 0 else 40), k=.76)).add(meter(T, "health_" + "ab"[i], hp[i], W, 40, s * 78, 6, at, "good" if hp[i] > .5 else "gold" if hp[i] > .25 else "bad", flip=i == 1, lag=.10), portrait(T, faces[i], 86, 0, 0, at, c), text(T, nm, 260, 32, s * 100, 52, at, size=30, font="title", color="white", al=al, say=True if T.d["say"] else (T.p["out"], 4), up=True), *[plain(T, 20, 20, s * (W + 36 - j * 30), 57, at, fill="gold" if j < wins[i] else "bg", shape="diamond", line="white", lw=2.5, name=f"win_{'ab'[i]}{j + 1}") for j in range(2)]))
    o.append(box(T, "slot", 104, 84, 0, 14, "t", fill=["bg2", "bg"], shape="hex" if T.d["slot"]["shape"] == "slant" else None or T.d["slot"]["shape"] if T.d["slot"]["shape"] != "circle" else "round", r=20 if T.d["slot"]["shape"] in ("slant", "circle") else T.d["slot"].get("r", 0)).add(text(T, time, 84, 58, 0, 0, "c", size=56, font="num", color="gold" if not T.light else "ink", al="c", name="time")))
    o.append(group(300, 130, 44, -70, "l", name="combo", turn=-6, touch=dict(x=60, y=-20)).add(text(T, combo, 190, 96, 0, 0, "tl", size=96, font="num", color=["#ffffff", T.c("gold")], say=(T.p["out"], 3.2), name="combo_number"), text(T, "HITS", 150, 40, 8 + U.width(str(combo), T.num, 96), 44, size=38, font="title", color="white", say=(T.p["out"], 4)), text(T, "2,480 DAMAGE", 240, 28, 6, 96, size=25, font="body", color="gold", say=(T.p["out"], 3.4), name="damage")))
    o.append(group(340, 70, 30, -26, "bl", name="power_box", touch=dict(at="b", x=-120, y=-14)).add(text(T, "ULTIMATE", 240, 28, 6, 0, size=26, font="title", color="white", say=True if T.d["say"] else (T.p["out"], 4), up=True), meter(T, "power", power, 330, 32, 0, 0, "bl", "gold", full="glow", parts=4)))
    n = len(skills); S = 82; bar = group(n * (S + 12) + 118, 124, 0, -26, "b", name="skills", touch=dict(hide=True)); x = 0
    for j, (ic, key, cd) in enumerate(skills): bar.add(slot(T, ic, S, x, -14, "bl", key=key, cool=cd, name=f"skill{j + 1}")); x += S + 12
    bar.add(slot(T, ult[0], 108, 0, -14, "br", key=ult[1], name="ult", picked=power >= 1).on(idle="pulse" if power >= 1 else None)); o.append(bar)
    arc = group(330, 300, -22, -18, "br", name="skills_touch", touch_only=True)  # around the jump button, where the right thumb reaches
    for j, ((ic, key, cd), (x, y)) in enumerate(zip(skills, ((-250, -8), (-238, -104), (-176, -182), (-88, -222)))): arc.add(slot(T, ic, 84, x + 10, y, "br", cool=cd, name=f"skill{j + 1}"))
    arc.add(slot(T, ult[0], 84, 4, -192, "br", name="ult", picked=power >= 1)); o.append(arc.on(w=350, h=310)); return o
def hud_adventure(T, name="Hero", level=24, hp=.72, mana=.55, stamina=.9, coins="12,480", gems="350", quest=("The Lost Forge", "Find 3 fire stones", "1 / 3"), items=(("sword", "rare", None), ("bow", "epic", "24"), ("potion", None, "5"), ("wand", "legendary", None), (None, None, None)), picked=0, xp=.62, face="user"):
    o = [group(400, 122, 84, 18, name="player", touch=dict(x=176, y=10, k=.84)).add(portrait(T, face, 96, 0, 0, level=level), text(T, name, 260, 28, 112, 0, size=27, font="title", color="white", say=(T.p["out"], 4.5)), meter(T, "health", hp, 270, 30, 110, 30, color="bad", label="720 / 1000"), meter(T, "mana", mana, 226, 20, 110, 65, color="rare"), meter(T, "stamina", stamina, 190, 16, 110, 90, color="gold"))]
    o.append(group(210, 330, -24, 20, "tr", name="corner", touch=dict(k=.86)).add(box(T, "slot", 178, 178, 0, 0, "tr", fill=["#3c6a4e", "#24463a"], shape="circle" if T.d["slot"]["shape"] in ("circle", "round") else None or T.d["slot"]["shape"], name="map").add(plain(T, 60, 26, -20, 18, "c", fill="#5d8f63", r=13), plain(T, 44, 70, 34, -22, "c", fill="#3a6f94", r=20), icon(T, "up", 26, 0, 0, "c", "gold", "chunky"), icon(T, "flag", 24, 40, 34, "c", "bad", "chunky")), pill(T, "coin", coins, 178, 42, 0, 194, "tr", name="coins"), pill(T, "gem", gems, 178, 42, 0, 244, "tr", name="gems")))
    o.append(box(T, "card", 290, 112, 24, 186, fill=["bg2", "bg"], alpha=.92, name="quest", touch=dict(hide=True)).add(icon(T, "scroll", 36, 12, 12, "tl", "gold"), text(T, quest[0], 220, 28, 56, 14, size=24, font="title", color="gold" if not T.light else "ink", name="quest_title"), text(T, quest[1], 266, 26, 14, 48, size=21, color="ink", name="quest_text"), meter(T, "quest_bar", .33, 200, 14, 14, 86, color="good"), text(T, quest[2], 60, 24, -12, 78, "tr", size=21, font="num", color="ink", al="r")))
    n = len(items); S = 78; bar = group(n * (S + 8) - 8, 118, 0, -18, "b", name="hotbar", touch=dict(k=.9)); [bar.add(slot(T, w, S, j * (S + 8), -18, "bl", rare=r, count=c, key=str(j + 1), name=f"item{j + 1}", picked=j == picked)) for j, (w, r, c) in enumerate(items)]; bar.add(meter(T, "xp", xp, bar["w"], 14, 0, 0, "t", "accent")); o.append(bar); return o
def hud_sim(T, coins="1.25M", gems="4,820", goal=("Rebirth 3", .64, "640K / 1M"), menu=(("cart", "Shop", "accent2"), ("pet", "Pets", "accent"), ("bag", "Bag", "good"), ("trophy", "Quests", "gold"), ("gift", "Gifts", "bad"), ("gear", "Settings", "dim")), event=("2x COINS", "09:41"), ping=("Shop", "Gifts")):
    o = [group(210, 330, 22, 10, "l", name="menu", touch=dict(k=.86, y=-10, x=16))]
    for i, (ic, nm, c) in enumerate(menu):
        b = button(T, "", 92, 92, (i % 2) * 104, (i // 2) * 114, "tl", c if c != "dim" else "second", ic, act="open_" + nm.lower()); b["kids"][0].on(w=60, h=60, x=0, y=-6); b.on(main=None); big = 1 if T.d["up"] else 0; b.add(text(T, nm, 100, 26, 0, 7, "b", size=22, font="num", color="white", al="c", say=(T.p["out"] if not T.light else T.p["ink"], 5), up=True))
        if nm in ping: b.add(plain(T, 30, 30, 10, -10, "tr", fill="bad", shape="circle", line="white", lw=3, idle="bounce").add(text(T, "!", 24, 26, 0, 0, "c", size=24, font="BuilderSansExtraBold", color="white", al="c")))
        o[0].add(b)
    o.append(group(220, 112, -22, 0, "r", name="money", touch=dict(at="tr", y=16, x=-20)).add(pill(T, "coin", coins, 214, 50, 0, 0, "tr", name="coins", more="open_coins"), pill(T, "gem", gems, 214, 50, 0, 60, "tr", name="gems", more="open_gems")))
    o.append(group(460, 66, 0, 18, "t", name="goal", touch=dict(k=.85, x=-20)).add(text(T, goal[0], 300, 30, 0, 0, "t", size=28, font="title", color="white", al="c", say=True if T.d["say"] else (T.p["out"], 4), up=True), meter(T, "goal_bar", goal[1], 440, 30, 0, 32, "t", "good", label=goal[2])))
    o.append(box(T, "card", 196, 62, -22, 22, "tr", fill=tint(T, "accent2"), idle="pulse", name="event", touch=dict(hide=True)).add(icon(T, "clock", 42, 10, 0, "l", "gold"), text(T, event[0], 130, 28, 58, 5, size=24, font="num", color=T.on(T.p["accent2"])), text(T, event[1], 130, 26, 58, -5, "bl", size=22, font="num", color=T.on(T.p["accent2"]), name="event_time")))
    o.append(button(T, "SELL ALL", 270, 74, 0, -26, "b", "gold", "coin", act="sell", size=36, touch=dict(x=-40, k=.9))); return o
def hud_shooter(T, score=("BLUE", 32, "RED", 28), time="4:12", hp=.86, armor=.5, ammo=(24, 120), gun="gun", feed=(("NOVA", "gun", "DUST"), ("KAI", "target", "REX")), kit=(("bolt", "Q", .4), ("shield", "E", 0)), dot="crosshair"):
    out = (T.p["out"], 4); o = [icon(T, dot, 46, 0, 0, "c", "white", "flat", name="aim")]
    o.append(group(360, 62, 0, 14, "t", name="score").add(box(T, "pill", 124, 54, 0, 0, "tl", fill=tint(T, "#2f7fe0"), alpha=1).add(text(T, score[1], 100, 44, 0, 0, "c", size=40, font="num", color="white", al="c", name="score_a")), box(T, "slot", 104, 54, 0, 0, "t", fill=["bg2", "bg"], shape="plain", r=0).add(text(T, time, 96, 36, 0, 0, "c", size=32, font="num", color="ink", al="c", name="time")), box(T, "pill", 124, 54, 0, 0, "tr", fill=tint(T, "#d8402f"), alpha=1).add(text(T, score[3], 100, 44, 0, 0, "c", size=40, font="num", color="white", al="c", name="score_b"))))
    f = group(320, 80, -22, 20, "tr", name="feed", touch=dict(k=.85)); [f.add(box(T, "pill", 300, 34, 0, j * 40, "tr", fill="bg", alpha=.72).add(text(T, a, 110, 24, 14, 0, "l", size=21, color="#7fb8ff" if not T.light else "ink"), icon(T, ic, 26, 0, 0, "c", "ink", "flat"), text(T, b, 110, 24, -14, 0, "r", size=21, al="r", color="#ff9a8c" if not T.light else "ink"))) for j, (a, ic, b) in enumerate(feed)]; o.append(f)
    o.append(group(350, 78, 26, -26, "bl", name="life", touch=dict(at="b", x=-60, y=-14, k=.9)).add(text(T, round(hp * 100), 90, 60, 0, 0, "bl", size=58, font="num", color="white", say=out, name="health_number"), meter(T, "health", hp, 240, 20, 100, -8, "bl", "good" if hp > .4 else "bad", parts=4), meter(T, "armor", armor, 240, 10, 100, -36, "bl", "rare")))
    o.append(group(330, 96, -26, -26, "br", name="ammo_box", touch=dict(at="r", y=-20, x=-20, k=.9)).add(thing(T, gun, 96, 0, 0, "tr", "ink", style="flat") if isinstance(gun, str) and "." not in gun else pic(gun, 150, 60, 0, 0, "tr"), text(T, ammo[0], 120, 68, -112, 6, "br", size=66, font="num", color="white", al="r", say=out, name="ammo"), text(T, "/ " + str(ammo[1]), 100, 34, 0, -4, "br", size=32, font="num", color="white", al="l", say=out, name="ammo_left")).on(h=110))
    k = group(180, 100, 0, -26, "b", name="kit", touch=dict(hide=True)); [k.add(slot(T, ic, 72, j * 86, -14, "bl", key=key, cool=cd, name=f"skill{j + 1}", color="accent")) for j, (ic, key, cd) in enumerate(kit)]; o.append(k)
    a = group(330, 300, -20, -20, "br", name="shoot_touch", touch_only=True); a.add(slot(T, "target", 104, -138, -118, "br", name="shoot", color="white").on(keep=True)); [a.add(slot(T, ic, 76, -(244 if j == 0 else 250), -(4 if j == 0 else 96), "br", cool=cd, name=f"skill{j + 1}", color="accent")) for j, (ic, key, cd) in enumerate(kit)]; o.append(a); return o
def hud_horror(T, goal="Find the generator key", stamina=.6, battery=.35, use=("E", "Open the door"), items=("key", None, None)):
    out = (T.p["out"], 4); o = [group(520, 34, 34, 72, name="goal", touch=dict(x=10, y=92, k=.9)).add(plain(T, 4, 30, 0, 2, fill="accent"), text(T, goal, 490, 30, 18, 2, size=26, color="ink" if not T.light else "white", say=out, name="goal_text"))]
    o.append(meter(T, "stamina", stamina, 300, 8, 0, -34, "b", "ink" if not T.light else "white")); o.append(group(120, 40, -34, 30, "tr", name="light").add(icon(T, "bolt", 30, 0, 0, "l", "gold", "flat"), meter(T, "battery", battery, 78, 18, 0, 0, "r", "gold" if battery > .2 else "bad", parts=4)))
    o.append(group(420, 48, 0, 150, "c", name="use", act="use", press=True).add(plain(T, 60 + U.width(use[1], T.body, 28) + 34, 62, -12, 0, "l", fill="bg", alpha=.6, line="ink" if not T.light else "white", lw=2, r=8, touch_only=True), icon(T, "fist", 36, 6, 0, "l", "ink" if not T.light else "white", "flat", touch_only=True), plain(T, 46, 46, 0, 0, "l", fill="ink" if not T.light else "white", r=6, pc=True, keycap=use[0]).add(text(T, use[0], 40, 34, 0, 0, "c", size=30, font="BuilderSansBold", color="bg" if not T.light else "ink", al="c")), text(T, use[1], 350, 34, 60, 0, "l", size=28, color="white", say=out, name="use_text")).on(w=60 + U.width(use[1], T.body, 28) + 10))
    k = group(3 * 70 - 8, 62, 34, -30, "bl", name="bag", touch=dict(at="br", x=-196, y=-24)); [k.add(slot(T, it, 62, j * 70, 0, name=f"item{j + 1}", color="ink")) for j, it in enumerate(items)]; o.append(k); return o
def hud_race(T, place=2, of=8, lap="2 / 3", time="1:04.382", speed=214, unit="KM/H", boost=.7, near=(("REX", "-0.8"), ("YOU", ""), ("MIA", "+1.2"))):
    out = (T.p["out"], 3); suf = {1: "ST", 2: "ND", 3: "RD"}.get(place, "TH"); w = U.width(str(place), T.num, 130); o = [group(300, 140, 30, 58, name="place", touch=dict(x=14, y=100, k=.8)).add(text(T, place, 200, 130, 0, 0, size=130, font="num", color=["#ffffff", T.c("accent")], say=out, name="place_number"), text(T, suf, 90, 44, w + 14, 14, size=42, font="num", color="white", say=out), text(T, f"/ {of}", 90, 44, w + 14, 70, size=40, font="num", color="white", say=out))]
    o.append(group(260, 90, -28, 22, "tr", name="lap").add(text(T, "LAP " + lap, 240, 42, 0, 0, "tr", size=40, font="num", color="white", al="r", say=out, name="lap_text"), text(T, time, 240, 32, 0, 46, "tr", size=30, font="num", color="white", al="r", say=out, name="time"))); k = group(210, 120, 30, 20, "l", name="near", touch=dict(hide=True)); [k.add(box(T, "pill", 200, 36, 0, j * 42, fill=tint(T, "accent") if nm == "YOU" else "bg", alpha=1 if nm == "YOU" else .75).add(text(T, nm, 110, 26, 18, 0, "l", size=23, color=T.on(T.p["accent"]) if nm == "YOU" else "ink"), text(T, d, 70, 26, -16, 0, "r", size=23, font="num", al="r", color=T.on(T.p["accent"]) if nm == "YOU" else "ink"))) for j, (nm, d) in enumerate(near)]; o.append(k)
    o.append(group(330, 150, -30, -24, "br", name="speed_box", touch=dict(at="b", x=0, y=-10, k=.8)).add(text(T, speed, 250, 110, -80, -28, "br", size=112, font="num", color="white", al="r", say=out, name="speed"), text(T, unit, 76, 32, 0, -44, "br", size=28, font="num", color="white", say=out), meter(T, "boost", boost, 330, 24, 0, 0, "br", "accent2", full="glow", parts=5))); return o
def hud_defense(T, wave=(12, 30), hp=.8, money="1,850", next_="0:18", units=(("bow", "Archer", 250, "common"), ("fire", "Mage", 600, "rare"), ("hammer", "Smith", 900, "epic"), ("crown", "King", 2500, "legendary"), ("bolt", "Storm", 1800, "epic"))):
    o = [group(560, 84, 0, 16, "t", name="top", touch=dict(k=.85)).add(meter(T, "base", hp, 340, 34, 0, 40, "t", "good" if hp > .4 else "bad", icon_="heart", label="160 / 200"), text(T, f"WAVE {wave[0]} / {wave[1]}", 300, 36, 0, 0, "t", size=34, font="title", color="white", al="c", say=True if T.d["say"] else (T.p["out"], 4), name="wave"), button(T, "SKIP", 100, 60, 0, 22, "tr", "second", None, act="skip", size=24))]
    o.append(pill(T, "cash", money, 190, 50, -24, 20, "tr", name="money", color="good")); W = 124; k = group(len(units) * (W + 10) - 10, 172, 0, -18, "b", name="units", touch=dict(k=.86, x=-40))
    for j, (ic, nm, c, r) in enumerate(units): R = T.c(r); b = box(T, "card", W, 160, j * (W + 10), 0, "bl", fill=[hexa(rgb(T.p["card"]) * .5 + rgb(R) * .5), hexa(rgb(T.p["card"]) * .85 + rgb(R) * .15)], name=f"unit{j + 1}", act=f"place_{nm.lower()}", press=True); ok = c <= 1850; k.add(b.add(thing(T, ic, 80, 0, 10, "t"), text(T, nm, W - 14, 26, 0, 92, "t", size=22, font="num", color=T.on(b["box"]["fill"][0]), al="c"), plain(T, W - 20, 32, 0, -8, "b", fill="bg", alpha=.85, r=8).add(text(T, c, W - 26, 26, 0, 0, "c", size=24, font="num", color="#8dff9a" if ok else "#ff8a80", al="c")), plain(T, 26, 26, 6, 6, "tl", fill="ink" if not T.light else "white", r=6, pc=True, keycap=str(j + 1)).add(text(T, j + 1, 22, 22, 0, 0, "c", size=20, font="BuilderSansBold", color="bg" if not T.light else "ink", al="c"))))
    o.append(k); return o

GOODS = (("Star Chest", "chest", 499, "robux", "legendary", "best value", "x10 stars"), ("Flame Blade", "sword", 1200, "coins", "rare", None, None), ("Frost Bow", "bow", 1500, "coins", "epic", None, None), ("Lucky Egg", "egg", 350, "gems", "uncommon", "new", None), ("Shield", "shield", 900, "coins", "common", None, None), ("Speed Boots", "boot", 80, "gems", "rare", None, None), ("Dragon Pet", "pet", 950, "gems", "mythic", "limited", None))
def shop(T, title="Shop", items=GOODS, cats=(("Deals", "star"), ("Weapons", "sword"), ("Pets", "pet"), ("Boosts", "bolt")), coins="12,480", gems="350"):
    p, b = window(T, title, 1120, 640, "shop", "cart"); W, H = b["w"], b["h"]; head = T.d["head"] in ("bar", "left", "brush"); m = group(420, 50, -96, (20 if T.d["head"] != "brush" else 14) + (T.d["panel"].get("lw") or 0) * .5, "tr", name="shop_money").add(pill(T, "coin", coins, 176, 44, -190, 0, "tr", name="coins"), pill(T, "gem", gems, 176, 44, 0, 0, "tr", name="gems")) if head else None
    if m: p.add(m.on(x=m["x"] - (22 if T.d["panel"]["shape"] == "wedge" else 0)))
    top = 10 if head else 0; y0 = top + 66; b.add(group(W, 54, 0, top, name="tabs").add(*tabs(T, cats, W - (0 if head else (84 if T.d["head"] == "plate" else 0) + 348), 54)))
    if not head: b.add(pill(T, "coin", coins, 160, 44, -(84 if T.d["head"] == "plate" else 0) - 170, top + 5, "tr", name="coins"), pill(T, "gem", gems, 160, 44, -(84 if T.d["head"] == "plate" else 0), top + 5, "tr", name="gems"))
    first, rest = items[0], items[1:7]; gh = H - y0; FW = W * .27; g = 14; r = T.c(first[4])
    F_ = box(T, "card", FW, gh, 0, y0, fill=[hexa(shift(r, .1)), hexa(shift(r, -.45))], name="featured", enter="pop"); ink = T.on(F_["box"]["fill"][1]); say = (T.p["out"] if not T.light else T.p["ink"], 3.5); b.add(F_.add(rays(T, FW * 1.05, 0, 30, "t", "white", .5), prize(T, first[1], min(FW * .72, (gh - 262) / 1.12), 0, 74, "t", idle="float"), text(T, first[0], FW - 28, 40, 0, -136, "b", size=36, font="title", color="white", al="c", say=say, up=True), text(T, first[6] or "", FW - 28, 34, 0, -96, "b", size=30, font="num", color="white", al="c", say=say), price(T, first[2], first[3], FW - 36, 64, 0, -20, "b", act="buy_" + first[0].lower().replace(" ", "_")), ribbon(T, first[5], 0, 20, "t", "bad", 26) if first[5] else None))
    cw = (W - FW - 3 * g) / 3; ch = (gh - g) / 2; gr = group(W - FW - g, gh, FW + g, y0, name="goods", list=True); [gr.add(goods(T, n, i, c, mo, ra, tag, cw, ch, (j % 3) * (cw + g), (j // 3) * (ch + g), count=cn).on(enter="pop", wait=.08 + .05 * j)) for j, (n, i, c, mo, ra, tag, cn) in enumerate(rest)]; b.add(gr); return [p]
BAG = (("sword", "legendary", None), ("bow", "epic", None), ("shield", "rare", None), ("potion", "common", "12"), ("wand", "epic", None), ("boot", "uncommon", None), ("gem", "rare", "8"), ("key", "legendary", "2"), ("axe", "rare", None), ("egg", "mythic", None), ("scroll", "common", "5"), ("hammer", "uncommon", None), ("crown", "legendary", None), ("fire", "rare", "3"), ("leaf", "common", "40"))
def inventory(T, title="Inventory", items=BAG, places=20, picked=0, name="Dragon Sword", about="A blade that remembers every fire it has seen.", stats=(("sword", "Damage", 128, .86), ("bolt", "Speed", 74, .55), ("star", "Luck", 32, .30)), space="15 / 40"):
    p, b = window(T, title, 1100, 630, "inventory", "bag"); W, H = b["w"], b["h"]; S, g = 104, 12; top = 8; cols = 5; GW = cols * (S + g) - g; b.add(*tabs(T, (("All", "bag"), ("Weapons", "sword"), ("Items", "potion")), GW, 50, 0, top)); gr = group(GW, H - top - 62, 0, top + 62, name="bag", list=True, clip=True); rows = int((H - top - 62 + g) // (S + g)); s2 = min(S, (H - top - 62 - (rows - 1) * g) / rows)
    for j in range(min(places, cols * rows)): it = items[j] if j < len(items) else (None, None, None); gr.add(slot(T, it[0], s2, (j % cols) * (S + g) + (S - s2) / 2, (j // cols) * (s2 + g), rare=it[1], count=it[2], name=f"bag{j + 1}", picked=j == picked))
    b.add(gr); DW = W - GW - 24; it = items[picked]; r = T.c(it[1]); d = box(T, "card", DW, H - top, 0, top, "tr", fill=["card+.04", "card-.10"], name="detail"); ink = T.on(T.p["card"]); dk = lum(T.p["card"]) > .3
    pan = plain(T, DW - 36, 176, 0, 18, "t", fill=[hexa(shift(r, .05)), hexa(shift(r, -.55))], r=min(T.d["card"].get("r") or 0, 16)); d.add(pan.add(rays(T, 220, 0, 0, "c", "white", .45), prize(T, it[0], 148, 0, 0, "c", idle="float")), text(T, name, DW - 40, 38, 0, 204, "t", size=34, font="title", color=ink, al="c", name="item_name"), plain(T, 150, 30, 0, 246, "t", fill=it[1], r=8).add(text(T, it[1].upper(), 140, 24, 0, 0, "c", size=21, font="num", color=T.on(r), al="c")))
    d.add(text(T, about, DW - 44, 50, 0, 284, "t", size=21, color=ink, al="c", wrap=True, name="item_about")) if H > 470 else None; y = 344 if H > 470 else 290
    for ic, nm, v, f in stats: d.add(icon(T, ic, 30, 18, y - 1, "tl", "nature" if T.d["icon"] != "flat" else ink), text(T, nm, 104, 26, 56, y + 1, size=21, color=ink), meter(T, "stat_" + nm.lower(), f, DW - 56 - 104 - 80, 18, 164, y + 5, color="accent"), text(T, v, 54, 26, -18, y + 1, "tr", size=23, font="num", color=ink, al="r")); y += 34
    bw = (DW - 36 - 12) / 2; b.add(d.add(button(T, "Equip", bw, 58, 18, -18, "bl", "buy", act="equip"), button(T, "Sell", bw, 58, -18, -18, "br", "second", act="sell_item").on(main=None))); return [p]
PLACES = dict(royal=("castle", "knight"), candy=("kingdom", "kid"), arena=("lava", "ronin"), neon=("city", "cyber"), forge=("haunted", "knight"), ink=("dusk", "ronin"), tactic=("snow", "cyber"), haunt=("haunted", None), glass=("ocean", "kid"), cozy=("valley", "kid"), pixel=("valley", None), cosmic=("space", "drake"), sweet=("kingdom", "kid"), speed=("city", "cyber"), voyage=("ocean", "kid"))      # the painted world and the drawn figure that suit a look
def painted(kind, w=1280, h=720):
    """a painted world of atelier.py as the back of a whole screen"""
    import atelier, deps
    p = os.path.join(deps.HOME, "made", f"back-{kind}-{w}.png"); im = atelier.world(kind, w, h); q = None if os.path.exists(p) and os.path.getmtime(p) >= os.path.getmtime(atelier.__file__) else im.save(p); return pic(p, 4000, 4000, 0, 0, "c", back=True, name="painted", drawn=True)
def figure(who, w, x=0, y=0, at="c", **k):
    """a character (ronin knight cyber kid, or any name of forge.py list) drawn in ink"""
    import art, atelier, deps
    p = os.path.join(deps.HOME, "made", f"figure-{who}.png"); im = (atelier.hero_cel if who in art.HEROES else atelier.item_cel)(who, 1000); im = im.crop(im.getbbox()); q = None if os.path.exists(p) and os.path.getmtime(p) >= os.path.getmtime(atelier.__file__) else im.save(p); w = min(w, 640 * im.width / im.height); return pic(p, round(w, 1), round(w * im.height / im.width, 1), x, y, at, drawn=True, art=True, **k)
def menu(T, title="SKY BLADES", line="Season 4  ·  Rise of the Storm", options=(("Play", "play", "primary"), ("Shop", "cart", "second"), ("Friends", "users", "second"), ("Settings", "gear", "second")), version="v4.0.2", side="left", scene=None, hero=None):
    """scene, hero: names of atelier worlds and figures; None = what suits the look, False = nothing (the game itself is seen)"""
    P_ = PLACES.get(T.name.split(":")[0], (None, None)); scene, hero = P_[0] if scene is None else scene, P_[1] if hero is None else hero; o = [painted(scene)] if scene else []; o += [plain(T, 4000, 4000, 0, 0, "l" if side == "left" else "c", fill="black", alpha=.62 if not scene else .50, fade=(0, 1, .75, 0, 0) if side == "left" else (90, .3, .6, .9), name="shade", back=True).on(w=1500 if side == "left" else 4000)]; o += [figure(hero, 620 if hero in ("ronin", "knight", "cyber", "kid") else 560, 250, 34, "c", name="hero", enter="rise", idle="float" if hero not in ("ronin", "knight", "cyber", "kid") else None, touch=dict(x=190, y=20, k=.8))] if hero else []; g = group(560, 560, 80, 0, "l", name="main_menu", touch=dict(x=120, k=.92)); lines = title.split(" ") if U.width(title, T.title, 104) > 560 else [title]; y = 0; say = (T.d["say"][0], T.d["say"][1] * .8) if T.d["say"] else None
    for L in lines:
        s = U.fit(L, T.title, 112, 540, 120, .4); t = text(T, L, 556, s, 0, y, size=s, font="title", color="title" if not T.light else "white", say=say or (T.p["out"], 1.5), up=True, enter="slide", name="logo")
        if T.words: t["name"] = "logo" + str(lines.index(L) + 1); t = lettering(T, L, 540, 160 if len(lines) == 1 else 138, 0, y, alt=t, enter="slide", name=t["name"]); g.add(t); y += t["h"] * .88; continue
        g.add(t); y += s * .92
    g.add(text(T, line, 540, 30, 4, y + 12, size=26, color="white", say=(T.p["out"], 4))); y += 66
    for j, (nm, ic, kd) in enumerate(options): big = j == 0; h = 86 if big else 60; g.add(button(T, nm, 380 if big else 320, h, 0, y, "tl", kd, ic, act=nm.lower(), size=46 if big else 30, enter="slide", idle="shine" if big else None).on(main=big or None)); y += h + 14
    g.on(h=y); o += [g, text(T, version, 140, 24, -20, -14, "br", size=20, color="white", al="r", say=(T.p["out"], 4), touch=dict(hide=True))]; return o
def settings(T, title="Settings", rows=(("Music", "music", "slide", .7), ("Sounds", "sound", "slide", .9), ("Quality", "eye", "pick", "High"), ("Camera shake", "bolt", "on", True), ("Show players", "users", "on", False))):
    p, b = window(T, title, 760, 120 + 84 * len(rows), "settings", "gear"); W = b["w"]; ink = T.on(T.p["card"])
    for j, (nm, ic, kd, v) in enumerate(rows):
        r = box(T, "card", W, 70, 0, 10 + j * 82, fill=["card+.03", "card-.06"]); [r["box"].pop(q, None) for q in ("tex", "shadow")]; b.add(r); r.add(icon(T, ic, 42, 18, 0, "l", "nature" if T.d["icon"] != "flat" else ink), text(T, nm, 260, 34, 74, 0, "l", size=27, font="title" if not T.d["up"] else "num", color=ink)); id_ = nm.lower().replace(" ", "_")
        if kd == "slide": m = meter(T, id_, v, 270, 22, -92, 0, "r", "accent"); m["kids"].pop(0); m.on(slide=True).add(plain(T, 34, 34, (v - .5) * 260, 0, "c", fill=["white", "#d6dbe6"], shape="circle", line="out", lw=3, knob=True)); r.add(m, text(T, f"{v * 100:.0f}", 60, 30, -22, 0, "r", size=25, font="num", color=ink, al="r", name=id_ + "_number"))
        elif kd == "on": t = plain(T, 96, 44, -22, 0, "r", fill="good" if v else "slot", r=22, line="out" if T.light else "white", lw=3, act="toggle_" + id_, press=True, toggle=v, name=id_); r.add(t.add(plain(T, 32, 32, 26 if v else -26, 0, "c", fill=["white", "#d6dbe6"], shape="circle", knob=True), icon(T, "check" if v else "close", 22, -24 if v else 24, 0, "c", T.on(T.p["good"]) if v else T.on(T.p["slot"]), "flat")))
        else: r.add(button(T, "", 48, 48, -240, 0, "r", "second", "left", act=id_ + "_less").on(small=True), text(T, v, 160, 32, -76, 0, "r", size=26, font="num", color=ink, al="c", name=id_), button(T, "", 48, 48, -22, 0, "r", "second", "right", act=id_ + "_more").on(small=True))
    return [p]
def result(T, title="Victory", won=True, stars=3, rows=(("Hits", "sword", "48"), ("Best combo", "fire", "17"), ("Time", "clock", "1:26")), prizes=(("coin", "gold", "+850"), ("gem", "rare", "+20"), ("star", "epic", "+140 XP")), xp=.72, level=25):
    c = "gold" if won else "bad"; o = [plain(T, 4000, 4000, 0, 0, "c", fill="black", alpha=.66, name="shade", back=True)]; g = group(820, 640, 0, 0, "c", name="result", window=True, enter="pop"); g.add(rays(T, 760, 0, -120, "t", c, .5)); p = box(T, "panel", 760, 470, 0, 160, "t", fill=["bg2", "bg"]); g.add(p)
    if stars: [g.add(icon(T, "star", 116 if j == 1 else 88, (j - 1) * 120, (0 if j == 1 else 26), "t", "gold" if j < stars else "#6d7486", "chunky" if T.d["icon"] != "flat" else "tone", enter="pop", wait=.25 + j * .18)) for j in range(3)]
    s = U.fit(title, T.title, 88, 640, 90, .5); t = text(T, title, 740, 90, 0, 122, "t", size=s, font="title", color="title" if won else "white", al="c", say=(T.d["say"][0], T.d["say"][1]) if T.d["say"] else (T.p["out"], 2), up=True, enter="pop"); g.add(lettering(T, title, 600, 132, 0, 88, "t", alt=t, enter="pop", bend="arch", how=.35, color=None if won else "#8b93a6", name="title") if T.words else t); ink = "ink"; n = len(rows); w = (760 - 90 - 14 * (n - 1)) / n
    for j, (nm, ic, v) in enumerate(rows): q = box(T, "card", w, 92, 45 + j * (w + 14), 66, fill=["card+.03", "card-.06"]); [q["box"].pop(z, None) for z in ("tex", "shadow")]; i2 = T.on(T.p["card"]); p.add(q.add(icon(T, ic, 48, 14, 0, "l", "nature" if T.d["icon"] != "flat" else i2), text(T, v, w - 80, 40, 70, 10, size=36, font="num", color=i2, count=True), text(T, nm, w - 78, 26, 70, -12, "bl", size=21, color=i2)))
    n = len(prizes); [p.add(slot(T, ic, 104, (j - (n - 1) / 2) * 134, 176, "t", rare=co if co in RARE else "legendary", enter="pop", wait=.5 + j * .12).add(text(T, v, 130, 30, 0, 14, "b", size=26, font="num", color="white", al="c", say=(T.p["out"], 5)))) for j, (ic, co, v) in enumerate(prizes)]
    p.add(meter(T, "xp", xp, 560, 30, 0, 314, "t", "accent", label=f"LEVEL {level}"), button(T, "Continue", 260, 68, 140, -32, "b", "primary", "right", act="continue", size=34, idle="shine"), button(T, "Again", 220, 68, -140, -32, "b", "second", "refresh", act="again", size=30).on(main=None)); return o + [g]
def reward(T, name="Dragon Pet", what="pet", rare="legendary", chance="1 in 500", line="New!"):
    r = T.c(rare); say = (T.p["out"] if not T.light else T.p["ink"], 3.2); g = group(620, 620, 0, 0, "c", name="reward", window=True, enter="pop"); g.add(rays(T, 700, 0, -40, "t", r, .85), prize(T, what, 270, 0, 118, "t", idle="float", enter="pop"), (lambda t: lettering(T, line, 400, 100, 0, -8, "t", alt=t, enter="pop", name="line") if T.words else t)(text(T, line, 400, 64, 0, 14, "t", size=60, font="title", color="white", al="c", say=say, up=True)), text(T, name, 600, 64, 0, 404, "t", size=58, font="title", color=[hexa(shift(r, .75)), hexa(shift(r, .15))], al="c", say=say, up=True), plain(T, 330, 38, 0, 474, "t", fill=rare, r=10).add(text(T, f"{rare.upper()}  ·  {chance}", 310, 28, 0, 0, "c", size=24, font="num", color=T.on(r), al="c")), button(T, "Claim", 280, 72, 0, 0, "b", "buy", act="claim", size=38, idle="shine")); return [plain(T, 4000, 4000, 0, 0, "c", fill="black", alpha=.72, name="shade", back=True), g]
def daily(T, title="Daily gifts", day=4, gifts=(("coin", "500", None), ("gem", "20", None), ("potion", "x3", "uncommon"), ("chest", "Chest", "rare"), ("coin", "2,000", None), ("gem", "80", None), ("egg", "Epic egg", "epic"))):
    p, b = window(T, title, 980, 560, "daily", "gift"); W, H = b["w"], b["h"]; g = 14; top = 10; bw = 90; h = (H - top - g - 74) / 2; cw = (W * .72 - 2 * g) / 3
    for j, (ic, v, r) in enumerate(gifts):
        last = j == len(gifts) - 1; done, now = j + 1 < day, j + 1 == day; x, y, w, hh = ((W * .72 + g), top, W * .28 - g, 2 * h + g) if last else ((j % 3) * (cw + g), top + (j // 3) * (h + g), cw, h); f = tint(T, "good") if now else (tint(T, r) if T.d["say"] is not None else [hexa(shift(T.c(r), -.22)), hexa(shift(T.c(r), -.46))]) if last and r else ["card+.05", "card-.08"]; c = box(T, "card", w, hh, x, y, fill=f, name=f"day{j + 1}", act=f"claim{j + 1}" if now else None, press=now or None, idle="pulse" if now else None, enter="pop", wait=.06 + .05 * j); say = T.d["say"] is not None and (now or last); ink = T.on(T.p["good"] if now else r if last and r else T.p["card"], say); s = min(hh * .52, w * .62); bigger = (T.p["out"] if not T.light else T.p["ink"], 4) if ink == "#ffffff" and say else None
        if last: c.add(rays(T, w * 1.0, 0, -10, "c", "white", .5 if T.d["say"] is not None else .2))
        b.add(c.add(text(T, f"Day {j + 1}", w - 20, 28, 0, 10, "t", size=25, font="num", color=ink, al="c", say=bigger), prize(T, ic, s, 0, 2, "c", idle="float" if last else None), text(T, v, w - 16, 28, 0, -10, "b", size=25, font="num", color=ink, al="c", say=bigger)))
        if done: c.add(plain(T, w, hh, 0, 0, "c", fill="black", alpha=.42, r=T.d["card"].get("r", 0), shape=T.d["card"]["shape"]), plain(T, 54, 54, 0, 0, "c", fill="good", shape="circle", line="white", lw=4).add(icon(T, "check", 34, 0, 0, "c", "white", "flat")))
    b.add(button(T, "Claim day " + str(day), 320, 62, 0, 2, "b", "buy", "gift", act="claim", idle="shine")); return [p]
def dialog(T, who="Old Mara", say_="The gate opens only for those who bring the moon stone. Will you look for it?", choices=(("I will find it", "primary"), ("Tell me more", "second"), ("Goodbye", "second")), face="ghost"):
    g = group(1000, 312, 0, -30, "b", name="dialog", window=True, enter="rise", touch=dict(y=-8)); p = box(T, "panel", 1000, 252, 0, 0, "b", fill=["bg2", "bg"]); e = 28 + (T.d["panel"].get("lw") or 0); lean = 20 if T.d["panel"]["shape"] in ("wedge", "slant2") else 0; g.add(p); po = portrait(T, face, 180, e + lean, -e - 14, "bl", "accent2"); W = U.width(who.upper() if T.d["up"] else who, T.title, 32) + 60; nm = box(T, "pill", W, 50, e + 196 + lean, -228, "bl", fill=tint(T, "accent")); [nm["box"].pop(q, None) for q in ("alpha", "la")]; cx = 660
    g.add(po, nm.add(text(T, who, W - 34, 38, 0, 0, "c", size=32, font="title", color=T.on(T.p["accent"]), al="c", up=True, name="who")), text(T, say_, cx - e - 196 - lean - 10, 168, e + 198 + lean, -(e + 14), "bl", size=25, color="ink", wrap=True, va="t", name="say", type=True)); n = len(choices); h = min(62, (252 - 2 * e + 14 - 8 * (n - 1)) / n)
    [g.add(button(T, t, 1000 - cx - e + 6 - lean, h, -e + 4 - lean, -(e - 4) - (n - 1 - j) * (h + 8), "br", kd, act=f"choice{j + 1}", size=24).on(main=(j == 0) or None)) for j, (t, kd) in enumerate(choices)]; return [g]
def leaderboard(T, title="Top players", rows=(("Nova", "98,420"), ("Kai", "91,005"), ("Mia", "88,760"), ("Rex", "71,300"), ("Luna", "65,980"), ("Zed", "60,120")), me=("You", "12,480", 214), what="Wins"):
    p, b = window(T, title, 640, 640, "leaderboard", "trophy"); W, H = b["w"], b["h"]; top = 10; n = len(rows) + 1; h = (H - top - 8 * n) / n
    for j, (nm, v) in enumerate((*rows, me[:2])):
        mine = j == n - 1; c = ("gold", "#c9d3e2", "#d98d52")[j] if j < 3 else "accent" if mine else None; f = tint(T, c) if c else ["card+.03", "card-.06"]; r = box(T, "card", W, h, 0, top + j * (h + 8) + (8 if mine else 0), fill=f, name=f"row{j + 1}"); [r["box"].pop(q, None) for q in ("tex", "shadow")]; ink = T.on(f[0] if f[0].startswith("#") else T.p["card"]); b.add(r.add(text(T, me[2] if mine else j + 1, 62, h * .7, 16, 0, "l", size=min(34, h * .62), font="num", color=ink, al="c"), icon(T, "crown" if j == 0 else "user", h * .62, 92, 0, "l", "gold" if j == 0 and T.d["icon"] in ("chunky", "tone") else ink, "chunky" if j == 0 and T.d["icon"] in ("chunky", "tone") else "flat"), text(T, nm, 220, h * .7, 92 + h * .62 + 16, 0, "l", size=min(28, h * .55), color=ink), text(T, v, 170, h * .7, -22, 0, "r", size=min(30, h * .58), font="num", color=ink, al="r")))
    return [p]
def confirm(T, title="Buy it?", name="Flame Blade", what="sword", rare="rare", cost="1,200", money="coin", after="You keep 11,280"):
    p, b = window(T, title, 560, 350, "confirm"); W, H = b["w"], b["h"]; b.add(slot(T, what, 130, 0, 12, "tl", rare=rare), text(T, name, W - 156, 40, 152, 18, size=34, font="title", color="ink"), icon(T, money, 40, 152, 66, "tl", "nature"), text(T, cost, 200, 40, 198, 66, size=36, font="num", color="ink"), text(T, after, W - 156, 28, 152, 114, size=22, color="dim"), button(T, "Yes, buy", W * .56 - 8, 68, 0, -4, "br", "buy", "check", act="yes"), button(T, "Not now", W * .44 - 8, 68, 0, -4, "bl", "second", act="no").on(main=None)); return [plain(T, 4000, 4000, 0, 0, "c", fill="black", alpha=.55, name="shade", back=True), p]
def toasts(T, notes=(("check", "Quest finished", "+250 coins", "good"), ("gift", "New daily gift", "Open it now", "accent"), ("warn", "Bag is full", "Sell something first", "bad"))):
    g = group(380, 92 * len(notes), -24, -24, "br", name="toasts", touch=dict(at="t", x=0, y=80, k=.85))
    for j, (ic, a, b, c) in enumerate(notes): q = box(T, "card", 370, 78, 0, j * 90, "tr", fill=["bg2", "bg"], enter="slide", wait=j * .15); g.add(q.add(plain(T, 52, 52, 14, 0, "l", fill=tint(T, c), r=min(14, T.d["card"].get("r") or 0)).add(icon(T, ic, 38, 0, 0, "c", "white", "flat")), text(T, a, 280, 30, 80, 10, size=25, font="title", color="ink"), text(T, b, 280, 26, 80, -10, "bl", size=21, color="dim")))
    return [g]
def loading(T, title="SKY BLADES", tip="Tip: a perfect block returns half of the damage.", value=.64):
    s = U.fit(title, T.title, 120, 1000, 130, .4); return [plain(T, 4000, 4000, 0, 0, "c", fill=["bg2", "bg-.3"], name="shade", back=True), group(1000, 420, 0, 0, "c", name="loading").add(rays(T, 560, 0, -70, "t", "accent", .35), (lambda t: lettering(T, title, 860, 190, 0, 84, "t", alt=t, idle="float", name="title") if T.words else t)(text(T, title, 1000, 130, 0, 110, "t", size=s, font="title", color="title" if not T.light else "white", al="c", say=T.d["say"] or None, up=True, idle="float")), meter(T, "load", value, 620, 30, 0, -86, "b", "accent", label=f"{value * 100:.0f}%"), text(T, tip, 900, 32, 0, -24, "b", size=25, color="ink", al="c", name="tip"))]
SCREENS = dict(hud_fight=hud_fight, hud_adventure=hud_adventure, hud_sim=hud_sim, hud_shooter=hud_shooter, hud_horror=hud_horror, hud_race=hud_race, hud_defense=hud_defense, shop=shop, inventory=inventory, menu=menu, settings=settings, result=result, reward=reward, daily=daily, dialog=dialog, leaderboard=leaderboard, confirm=confirm, toasts=toasts, loading=loading)


# ---------------------------------------------------------------- placing and painting
DEVICES = dict(pc=(1920, 1080), laptop=(1366, 768), tablet=(1180, 820), phone=(844, 390))
def _scale(W, H, touch): return min(max(min(W / 1280, H / 720), .62 if touch else .5), 1.6)
def place(roots, W, H, touch=False, safe=(0, 0, 0, 0)):
    """[(node, x, y, scale, parent index, clip box)] in screen pixels: the same rule UiKit.luau and the web page follow"""
    out = []; L, Tp, R, B = safe; k0 = _scale(W, H, touch)
    def go(n, px, py, pw, ph, k, up, clip):
        if n.get("touch_only") and not touch or n.get("pc") and touch: return
        t = (n.get("touch") or {}) if touch else {}
        if t.get("hide"): return
        x, y, at = t.get("x", n["x"]), t.get("y", n["y"]), t.get("at", n["at"]); a, b = AT[at]
        if up is None: k = k0 * t.get("k", 1); k = min(k, .94 * pw / n["w"], .95 * ph / (n["h"] + 40)) if n.get("window") else k
        w, h = n["w"] * k, n["h"] * k; q = k if up is not None else 1 if n.get("back") else k0; X, Y = px + pw * a + x * q - w * a, py + ph * b + y * q - h * b; i = len(out); out.append((n, X, Y, k, up, clip)); c = clip
        if n.get("clip"): c = (X, Y, X + w, Y + h) if c is None else (max(c[0], X), max(c[1], Y), min(c[2], X + w), min(c[3], Y + h))
        for q in n["kids"]: go(q, X, Y, w, h, k, i, c)
    for n in roots:
        if n.get("back"): go(n, 0, 0, W, H, 1, None, None)
        else: go(n, L, Tp, W - L - R, H - Tp - B, 1, None, None)
    return out
_cache = {}
def paint(n, k):
    """(picture, dx, dy) of one node at scale k"""
    key = (json.dumps({a: b for a, b in n.items() if a in ("kind", "w", "h", "box", "text", "size", "font", "color", "al", "va", "wrap", "stroke", "sw", "icon", "style", "edge", "how", "sweep", "back", "focus")}, default=str, sort_keys=True), n.get("pic") if isinstance(n.get("pic"), str) else id(n.get("pic")), round(k, 3))
    if key in _cache: return _cache[key]
    kd = n["kind"]; r = None
    if kd == "box":
        s = dict(n["box"], w=n["w"], h=n["h"]); im = U.box(s, k); p = U.pad_of(s) * k
        if n.get("sweep"): im = U.sweep(im, n["sweep"], p, k)
        r = (im, p, p)
    elif kd == "text": im, p = U.words(n, k); r = (im, p * k, p * k)
    elif kd == "icon": r = (icons.draw(n["icon"], max(6, round(n["w"] * k)), n["color"], n["style"], n["edge"], .13 if n["w"] < 150 else .07), 0, 0)
    elif kd == "rays": r = (U.rays(n["w"], k, n["color"], 14, n["how"]), 0, 0)
    elif kd == "pic" and n.get("back"): im = Image.open(n["pic"]) if isinstance(n["pic"], str) else n["pic"]; r = (ImageOps.fit(im.convert("RGBA"), (round(n["w"] * k), round(n["h"] * k)), Image.LANCZOS, centering=n.get("focus") or (.5, .5)), 0, 0)
    elif kd == "pic": im = Image.open(n["pic"]) if isinstance(n["pic"], str) else n["pic"]; im = im.convert("RGBA"); q = min(n["w"] * k / im.width, n["h"] * k / im.height); im = im.resize((max(1, round(im.width * q)), max(1, round(im.height * q))), Image.LANCZOS); r = (im, -(n["w"] * k - im.width) / 2, -(n["h"] * k - im.height) / 2)
    _cache[key] = r; return r
def flat(roots, base, W, H, touch=False, safe=(0, 0, 0, 0), only=None):
    im = base.convert("RGBA"); P = place(roots, W, H, touch, safe)
    for n, x, y, k, up, clip in P:
        if n["kind"] == "group" or only and not only(n): continue
        if n.get("back"): x, y = max(x, -4), max(y, -4); n = dict(n, w=min(n["w"], (W + 8) / k), h=min(n["h"], (H + 8) / k)); x, y = -4, -4
        p, dx, dy = paint(n, k); X, Y = int(round(x - dx)), int(round(y - dy))
        if clip: c = [int(round(v)) for v in clip]; q = Image.new("RGBA", p.size, (0, 0, 0, 0)); a = (max(0, c[0] - X), max(0, c[1] - Y), min(p.width, c[2] - X), min(p.height, c[3] - Y)); p = q if a[2] <= a[0] or a[3] <= a[1] else (q.paste(p.crop(a), a[:2]) or q)
        if X < 0 or Y < 0: p = p.crop((max(0, -X), max(0, -Y), p.width, p.height)) if -X < p.width and -Y < p.height else None; X, Y = max(X, 0), max(Y, 0)
        if p is not None and p.width and p.height and X < W and Y < H: im.alpha_composite(p, (X, Y))
    return im, P
def backdrop(kind="day", W=1280, H=720, seed=1):
    """a stand-in for the game world, so the UI is judged in front of something"""
    if kind in ("day", "night", "arena", "dark"):
        with contextlib.suppress(Exception):
            import atelier
            im = atelier.world(dict(day="valley", night="city", arena="dusk", dark="haunted")[kind], 1280, 720).convert("RGB"); im = ImageOps.fit(im, (W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(W / 640))
            if kind != "dark":
                for who, cx, flip in ((("ronin", .40, False), ("knight", .60, True)) if kind == "arena" else (("cyber" if kind == "night" else "kid", .5, False),)): q = atelier.hero_cel(who, 1000); q = q.crop(q.getbbox()); q = ImageOps.mirror(q) if flip else q; h = int(H * .34); q = q.resize((int(q.width * h / q.height), h), Image.LANCZOS); ImageDraw.Draw(im, "RGBA").ellipse([W * cx - h * .34, H * .87, W * cx + h * .34, H * .91], fill=(0, 0, 0, 80)); im.paste(q, (int(W * cx - q.width / 2), int(H * .89 - h)), q)
            return im
    sky = dict(day=("#5fb4f2", "#cdeaff", "#6fb65a", "#3e8a47"), night=("#0b1030", "#3a3a78", "#1d2750", "#121a38"), arena=("#e08a5a", "#f7d9a8", "#b8895c", "#7a5238"), dark=("#0a0c0e", "#1c2222", "#171b1a", "#0c0f0f"))[kind]; w, h = 480, int(480 * H / W); Y, X = np.mgrid[:h, :w].astype(np.float32); A = U.ramp([sky[0], sky[1]], np.clip(Y / (h * .62), 0, 1)); g = np.random.default_rng(seed)
    for d, c, y0, am in ((0, shift(sky[2], .28), .54, .10), (1, rgb(sky[2]), .63, .07), (2, rgb(sky[3]), .78, .05)):
        t = X[0] / w * 6.28; line = h * (y0 + am * (np.sin(t * (1.3 + d) + g.random() * 6) * .6 + np.sin(t * (3.1 + d * 2) + g.random() * 6) * .3)); m = np.clip(Y - line, 0, 1)[..., None]; A = A * (1 - m) + (c * (1.05 - .35 * np.clip((Y - line) / (h * .4), 0, 1))[..., None]) * m
    im = Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(W / 420)); d = ImageDraw.Draw(im, "RGBA"); k = H / 720; c = tuple(int(v * 255) for v in shift(sky[3], -.35))
    if kind != "dark":
        for cx, s, col in (((W * .43, 1, (70, 110, 200)), (W * .58, -1, (200, 70, 60))) if kind == "arena" else ((W * .5, 1, (70, 110, 200)),)):  # blocky players
            y = H * .60; u = 26 * k; q = lambda x0, y0, x1, y1, cc: d.rectangle([cx + x0 * u, y + y0 * u, cx + x1 * u, y + y1 * u], fill=cc); d.ellipse([cx - 2.3 * u, y + 5.7 * u, cx + 2.3 * u, y + 6.5 * u], fill=(0, 0, 0, 70)); q(-.6, -1.2, .6, 0, (244, 204, 150)); q(-1, 0, 1, 2.9, col); q(-2, 0, -1.03, 2.9, (244, 204, 150)); q(1.03, 0, 2, 2.9, (244, 204, 150)); q(-1, 2.93, -.02, 6, (45, 52, 70)); q(.02, 2.93, 1, 6, (45, 52, 70))
    return im
def chrome(im, W, H, touch):
    """the places Roblox keeps for itself: top buttons, and thumb stick and jump on a phone"""
    L = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(L); x0 = 60 if touch else 16
    for i in range(2): d.ellipse([x0 + i * 52, 10, x0 + 44 + i * 52, 54], fill=(18, 18, 21, 150)); d.rounded_rectangle([x0 + 13 + i * 52, 23, x0 + 31 + i * 52, 41], 4, outline=(255, 255, 255, 230), width=2)
    if touch: s = 70; d.ellipse([W - 47 - 95, H - 20 - 70 - 21, W - 47 - 25, H - 20 - 21], fill=(255, 255, 255, 50), outline=(255, 255, 255, 150), width=2); d.ellipse([90, H - 150, 190, H - 50], outline=(255, 255, 255, 90), width=2)
    im.alpha_composite(L); return im


class Screen:
    def __init__(s, name, theme, nodes, scene="day", hud=None, roblox=True): s.name, s.T, s.nodes, s.scene, s.roblox = name, theme, nodes, scene, roblox; s.hud = not any(n.get("window") or n.get("back") for n in nodes) if hud is None else hud
    def frame(s, device): W, H = DEVICES[device] if isinstance(device, str) else device; touch = min(W, H) < 500 or device == "tablet"; safe = ((59, 0 if s.hud and False else 0, 47, 21) if min(W, H) < 500 else (0, 0, 0, 0)); return W, H, touch, safe
    def picture(s, device="pc", scene=None, guides=True, size=None):
        W, H, touch, safe = s.frame(device); im, P = flat(s.nodes, backdrop(scene or s.scene, W, H), W, H, touch, safe)
        if guides and s.roblox: chrome(im, W, H, touch)
        im = im.convert("RGB"); return im.resize((size, int(size * H / W)), Image.LANCZOS) if size else im

    # ---- the check
    def check(s, devices=("pc", "phone")):
        """reads the finished picture and the layout. returns a dict: score 0..100, fails, warns, facts. A HUD is tried in front of a bright and a dark world"""
        bad, warn, facts = [], [], {}
        def say(L, m): m not in L and L.append(m)
        for dv in devices:
            W, H, touch, safe = s.frame(dv); P = place(s.nodes, W, H, touch, safe); rect = [(x, y, x + n["w"] * k, y + n["h"] * k) for n, x, y, k, *_ in P]; label = lambda n: (n.get("name") or n.get("act") or n.get("text") or n.get("icon") or n["kind"])[:28]
            worlds = [backdrop(q, W, H) for q in (("day", "dark") if s.hud else (s.scene,))]; under = [np.asarray(flat(s.nodes, w, W, H, touch, safe, lambda n: n["kind"] != "text")[0].convert("RGB"), float) / 255 for w in worlds]; low = 1e9
            for i, (n, x, y, k, up, clip) in enumerate(P):
                a, b, c, d = rect[i]
                if n["kind"] == "text" and n["text"].strip():
                    px = n["size"] * k; low = min(low, px); w = max(U.width(t, n["font"], n["size"]) for t in (U.wrap(n["text"], n["font"], n["size"], n["w"]) if n.get("wrap") else n["text"].split("\n"))); rows = len(U.wrap(n["text"], n["font"], n["size"], n["w"])) if n.get("wrap") else n["text"].count("\n") + 1; big = px >= 24
                    if px < (9 if touch else 13): say(bad, f"{dv}: text '{n['text'][:24]}' is only {px:.0f}px high")
                    elif px < (10.5 if touch else 15): say(warn, f"{dv}: text '{n['text'][:24]}' is small ({px:.0f}px)")
                    if w > n["w"] * 1.03: say(bad, f"text '{n['text'][:24]}' is wider than its place ({w:.0f} > {n['w']:.0f})")
                    if rows * n["size"] > n["h"] * 1.25: say(bad, f"text '{n['text'][:24]}' is higher than its place")
                    cx = {"l": a, "c": (a + c - w * k) / 2, "r": c - w * k}[n.get("al", "l")]; box_ = [int(max(0, v)) for v in (cx, (b + d) / 2 - px * .4, cx + w * k, (b + d) / 2 + px * .4)]; ink = n["color"] if isinstance(n["color"], str) else n["color"][len(n["color"]) // 2]; worst = 99
                    for A in under:
                        q = A[box_[1]:min(H, box_[3]) or 1, box_[0]:min(W, box_[2]) or 1]
                        if q.size: worst = min(worst, contrast(ink, q.reshape(-1, 3).mean(0)))
                    if n.get("stroke") and (n.get("sw") or 0) >= 1.2: worst = max(worst, contrast(ink, n["stroke"]) * .8)
                    need = 3.0 if n["size"] >= 30 or len(n["text"]) < 3 else 3.6 if n["size"] >= 22 else 4.2
                    if worst < need * .72: say(bad, f"{dv}: '{n['text'][:24]}' cannot be read on what is behind it (contrast {worst:.1f}, needs {need})")
                    elif worst < need: say(warn, f"{dv}: '{n['text'][:24]}' is weak on what is behind it (contrast {worst:.1f}, better {need})")
                if n.get("back") or n.get("art") or n["kind"] == "rays": continue          # art=True: a picture that is meant to run over the border
                if (n.get("press") or n["kind"] in ("text", "icon") or up is None) and (a < -2 or b < -2 or c > W + 2 or d > H + 2) and not clip: say(bad, f"{dv}: '{label(n)}' leaves the screen")
                if n.get("press"):
                    m = min(c - a, d - b) + 16 * touch  # UiKit and the web page let a finger hit up to 8 px beside a small button
                    if touch and m < 36: say(bad, f"{dv}: button '{label(n)}' is too small for a finger ({m:.0f}px with the 8px around it, needs 40)")
                    elif touch and m < 40: say(warn, f"{dv}: button '{label(n)}' is small for a finger ({m:.0f}px with the 8px around it, better 44)")
                if s.roblox and s.hud and n["kind"] != "group" and up is not None:
                    hit = lambda z: a < z[2] - 2 and c > z[0] + 2 and b < z[3] - 2 and d > z[1] + 2; x0 = 60 if touch else 16; root = i
                    while P[root][4] is not None: root = P[root][4]
                    if hit((x0, 10, x0 + 96, 54)): say(bad, f"{dv}: '{label(P[root][0])}' lies under the Roblox buttons in the top left corner")
                    if touch and n.get("press") and hit((W - 142, H - 111, W - 72, H - 41)): say(bad, f"{dv}: '{label(n)}' lies on the jump button")
            tops = [i for i, q in enumerate(P) if q[4] is None and not q[0].get("back") and not q[0].get("art")]; kids = {}
            for i, q in enumerate(P): kids.setdefault(q[4], []).append(i)
            def solid(i): n = P[i][0]; return (n["kind"] in ("text",) or n.get("press") or n.get("bar") is not None or n["kind"] == "box" and n["box"].get("shape") != "ribbon" and (n["box"].get("alpha") or 1) > .5) and not n.get("back")
            def over(i, j): a, b = rect[i], rect[j]; w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1]); return max(0, w) * max(0, h) / max(1, min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])))
            deep = lambda i: [i] + [z for q in kids.get(i, []) for z in deep(q)]
            for a in range(len(tops)):
                for b in range(a + 1, len(tops)):
                    if not (P[tops[a]][0].get("quiet") or P[tops[b]][0].get("quiet")) and any(over(i, j) > .06 for i in deep(tops[a]) if solid(i) for j in deep(tops[b]) if solid(j)): say(bad, f"{dv}: '{label(P[tops[a]][0])}' and '{label(P[tops[b]][0])}' cover each other")
            for up, L in kids.items():
                B = [i for i in L if P[i][0].get("press")]
                for a in range(len(B)):
                    for b in range(a + 1, len(B)):
                        if over(B[a], B[b]) > .08 and not (P[B[a]][0].get("quiet") or P[B[b]][0].get("quiet")): say(bad, f"{dv}: buttons '{label(P[B[a]][0])}' and '{label(P[B[b]][0])}' cover each other")
            if s.hud:
                Z = np.zeros((90, 160), bool)
                for i, q in enumerate(P):
                    if q[0]["kind"] != "group" and not q[0].get("through"): a, b, c, d = rect[i]; Z[int(max(0, b / H * 90)):int(max(0, d / H * 90)), int(max(0, a / W * 160)):int(max(0, c / W * 160))] = True
                mid = Z[27:63, 48:112].mean(); facts[dv + "_covered"] = round(float(Z.mean()), 3); facts[dv + "_middle"] = round(float(mid), 3)
                if mid > .22: say(bad, f"{dv}: {mid:.0%} of the middle of the screen is covered, the game cannot be seen")
                if Z.mean() > (.42 if touch else .32): say(warn, f"{dv}: the HUD covers {Z.mean():.0%} of the screen")
            facts[dv + "_smallest_text"] = round(float(low), 1)
        every = [n for r in s.nodes for n in r.walk()]; fonts = {n["font"] for n in every if n["kind"] == "text"}; facts["fonts"] = sorted(fonts); main = [n for n in every if n.get("main")]; acts = [n for n in every if n.get("press")]
        if len(fonts) > 4: warn.append(f"{len(fonts)} fonts on one screen, 2 or 3 look calmer")
        if any(n.get("window") for n in every) and sum(1 for n in acts if not n.get("small") and n.get("box") and n["kids"] and min(n["w"], n["h"]) >= 50 and n.get("main", 0) is None) > 1 and not main: warn.append("no button stands out: one should be the main one")
        only = {id(q) for n in every if n.get("touch_only") for q in n.walk()}; names = [n["name"] for n in every if n.get("name") and id(n) not in only]; twice = {q for q in names if names.count(q) > 1}
        if twice: warn.append("the same name twice: " + ", ".join(sorted(twice)))
        if any(n.get("press") and not n.get("act") and not n.get("name") for n in every): warn.append("a button without `act`: the game cannot know what was pressed")
        facts["buttons"] = len(acts); facts["pieces"] = len(every)
        if len(every) > 420: warn.append(f"{len(every)} pieces, a phone likes fewer than 400")
        return dict(name=s.name, theme=s.T.name, score=max(0, 100 - 12 * len(bad) - 3 * len(warn)), fails=bad, warns=warn, facts=facts)
    def save(s, folder, **k):
        """native=True: no pictures except icons. web=False: only Roblox. pictures=("pc", "phone", "tablet")"""
        import uisave; return uisave.save(s, folder, **k)
    def report(s, **k): c = s.check(**k); return "\n".join([f"{c['name']} [{c['theme']}] {c['score']}/100"] + ["  WRONG  " + q for q in c["fails"]] + ["  weak   " + q for q in c["warns"]] + ["  " + ", ".join(f"{a} {b}" for a, b in c["facts"].items())])


# ---------------------------------------------------------------- options for the person who asked
WORLD = {"arena": "arena", "haunt": "dark", "neon": "night", "cosmic": "night", "forge": "dark", "tactic": "arena"}
def screen(what, look="royal", name=None, **words):
    """one ready screen: screen("shop", "candy", title="Pets")"""
    T = look if isinstance(look, Theme) else Theme(look); return Screen(name or what, T, SCREENS[what](T, **words), scene=WORLD.get(T.name.split(":")[0], "day"))
def options(words, what=None, looks=None, device="pc", width=960, **texts):
    """the same screen in the four looks that suit the asked game, numbered, so that the person can choose one -> (picture, pick(words)). Do this BEFORE building when no look was named.
    looks: other looks than the recommended ones, for example ("royal", "royal:gold", "ink")"""
    from concurrent.futures import ThreadPoolExecutor
    p = pick(words); what = what or p["screens"][0]; O = [dict(role="", role_ar="", theme=t, look=THEMES[t.split(":")[0]]["ar"], why=THEMES[t.split(":")[0]]["pulls"]) for t in looks] if looks else p["options"]; p["options"] = O; p["screen"] = what
    def one(j):
        o = O[j]; im = screen(what, o["theme"], **texts).picture(device, size=width); bar = Image.new("RGB", (width, 58), (18, 20, 27)); d = ImageDraw.Draw(bar); d.rounded_rectangle((12, 9, 52, 49), 10, fill=(255, 205, 64)); d.text((32, 29), str(j + 1), font=U.face("BuilderSansBold", 34), fill=(20, 20, 26), anchor="mm")
        d.text((66, 29), o["theme"].upper() + ("   " + o["role"] if o["role"] else ""), font=U.face("BuilderSansBold", 27), fill="white", anchor="lm")
        if o["role_ar"]: f, s = U._pick(o["role_ar"] + " - " + o["look"], "BuilderSansBold"); d.text((width - 16, 29), s, font=U.face(f, 27), fill=(255, 220, 130), anchor="rm")
        out = Image.new("RGB", (width, im.height + 58)); out.paste(bar, (0, 0)); out.paste(im, (0, 58)); return out
    with ThreadPoolExecutor(__import__("deps").hands(2)) as ex: ims = list(ex.map(one, range(len(O))))
    return render.tiles(ims, 2 if len(ims) > 1 else 1, 10, (18, 20, 27)), p
