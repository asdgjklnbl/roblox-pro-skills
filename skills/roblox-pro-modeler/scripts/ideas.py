"""Screens built on an IDEA, not on a skin: the menu is a comic page, a sky of soap bubbles, a pop-up book, a golden treasure hall.
idea("slash" | "bubbles" | "book" | "gold", level=3, title="…", …) -> ui.Screen      choices() -> one numbered picture of all of them, for the person to choose from
level: 1 simple (flat, light, for weak phones)   2 great (painted)   3 ultra (everything: layers, echoes, sparkles, light)
The rule for a new idea: say in one sentence what the screen IS (a book, a bubble bath, a poster) and let EVERY part obey it - the button is a ribbon in the book, never a grey box on top of it."""
import functools, hashlib, inspect, math, os
import numpy as np
from PIL import Image, ImageOps
import art, deps, ui as V, uipaint as U_
import poster as P
from poster import Art, F, GOLD, logo, sm
from paint import rgb, shift
from uistyle import Theme
N, group, plain, box, text, pic, icon = V.N, V.group, V.plain, V.box, V.text, V.pic, V.icon

@functools.lru_cache(1)
def _code(): d = os.path.dirname(os.path.abspath(__file__)); return hashlib.sha1(b"".join(open(os.path.join(d, n), "rb").read() for n in ("poster.py",))).hexdigest()
def keep(f):
    """a painted picture is made once and then read from disk"""
    src = inspect.getsource(f)
    @functools.wraps(f)
    def g(*a, **k):
        p = os.path.join(deps.HOME, "made", f"big-{f.__name__}-" + hashlib.sha1((repr(a) + repr(sorted(k.items())) + str(_code()) + src + str(art._code() if 'art.' in src else 0)).encode()).hexdigest()[:16] + ".png")
        if not os.path.exists(p): os.makedirs(os.path.dirname(p), exist_ok=True); f(*a, **k).save(p + ".tmp", "PNG", compress_level=3); os.replace(p + ".tmp", p)
        return p
    return g
@keep
def title(*a, **k): return logo(*a, **k)
@keep
def thing_(name, how="", w=512): im = art.hero(name[1:], w) if name[0] == "@" else art.item(name, w); im = ImageOps.mirror(im) if "m" in how else im; return P.sticker(im, w * .014) if "s" in how else im
@keep
def echo(name, color, a=1.0, how="", w=512): im = art.hero(name[1:], w) if name[0] == "@" else art.item(name, w); return P.shape_of(ImageOps.mirror(im) if "m" in how else im, color, a)
@keep
def bubble_(n, tone): return P.bubble(n, tone)
@keep
def jelly_(w, h, c, r=.5): return P.jelly(w, h, c, 2.0, r)
@keep
def burst_(n, c, e): return P.burst(n, c, e)
@keep
def ribbon_(w, h, c): return P.bookmark(w, h, c)
def fit(path, w, x=0, y=0, at="c", **k):
    """a picture node that keeps its own proportions: only the width is given"""
    with Image.open(path) as im: q = im.height / im.width
    return pic(path, w, round(w * q, 1), x, y, at, **k)
def Image_blur(r): from PIL import ImageFilter; return ImageFilter.GaussianBlur(r)
def goods_(name, w=420):
    """any ready thing or creature, drawn in ink, as a picture on disk"""
    import atelier
    p = os.path.join(deps.HOME, "made", f"goods-{name}-{w}.png")
    if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(atelier.__file__): atelier.item_cel(name, w, yaw={"sunblade": 80, "tidebow": 78, "starstaff": 80, "reaver": 78, "nodachi": 82, "fang": 80, "railgun": 76, "oathshield": 22, "grimoire": 24}.get(name, 28), roll={"sunblade": 40, "starstaff": 48, "reaver": 48, "nodachi": 42, "fang": 38, "railgun": 24}.get(name, 0)).save(p)
    return p
def keep_face(who, flip=False, n=300):
    """the face of a character for a small frame"""
    import atelier
    p = os.path.join(deps.HOME, "made", f"face-{who}-{flip}.png")
    if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(atelier.__file__): im = atelier.hero_cel(who, 900, 2, line=1.8, yaw=14, pitch=2); im = im.crop(im.getbbox()); r = int(max(im.size) * .47); cx, cy = im.width // 2, int(im.height * .53); im = im.crop((cx - r, cy - r, cx + r, cy + r)).resize((n, n), Image.LANCZOS); m = Image.new("L", (n, n)); from PIL import ImageDraw; ImageDraw.Draw(m).rounded_rectangle((8, 8, n - 9, n - 9), 26, fill=255); o = Image.new("RGBA", (n, n)); o.paste(im, (0, 0), Image.composite(im.getchannel("A"), Image.new("L", (n, n)), m)); (ImageOps.mirror(o) if flip else o).save(p)
    return p
def card_slot(T, back_, size, what, s, x, y, at, key=None, cool=0, name=None, ink="#141014", idle=None, count=None):
    """a slot whose body is a picture of its own (torn paper, a stone socket)"""
    b = pic(back_, size, size, x, y, at, name=name, act=name, press=True, idle=idle); b.add(icon(T, what, s, 0, 0, "c", "nature", style="chunky", edge=ink))
    if cool: b.add(plain(T, size * .74, size * .74, 0, 0, "c", fill="black", alpha=.55, r=8), text(T, f"{cool * 8:.0f}", size, size * .5, 0, 0, "c", size=size * .40, font="num", color="white", al="c", say=("#07080d", 5), name=(name or "") + "_time"))
    if count is not None: b.add(text(T, count, size - 20, 26, -12, -10, "br", size=25, font="num", color="white", al="r", say=(ink, 5)))
    if key: b.add(plain(T, 28, 28, 0, 8, "b", fill=ink, r=6, line="white", lw=2, pc=True, keycap=key).add(text(T, key, 60, 22, 0, 0, "c", size=20, font="BuilderSansBold", color="white", al="c")))
    return b
back = lambda path, **k: pic(path, 4000, 4000, 0, 0, "c", back=True, name="painted", **k)
def scaled(n, q):
    """a whole group made smaller or bigger, with everything in it"""
    for z in n.walk():
        for a in ("x", "y", "w", "h", "size", "sw"):
            if z.get(a) is not None: z[a] = round(z[a] * q, 2)
        if z.get("box"): b = z["box"]; b.update({a: b[a] * q for a in ("r", "lw", "ow", "lip", "gap", "lw2") if b.get(a)})
    return n
def shut(nodes, level):
    """takes away what belongs to a higher level"""
    out = [n for n in nodes if n.get("lv", 0) <= level]
    for n in out:
        n["kids"] = shut(n["kids"], level)
        if level < 2: n.pop("idle", None); n.pop("enter", None)
    return out

# ================================================================================================ 1  the comic page
@keep
def slash_back(level):
    A = Art(1280, 720); A.put(A.all, ["#fffaf0", "#e8ddc8"]); red = [(566, -10), (1290, -10), (1290, 730), (306, 730)]; edge = lambda d: [(566 - d, -10), (1290, -10), (1290, 730), (306 - d, 730)]
    dots = lambda g, r: A.mask(lambda X, Y: (r - np.hypot((X * .7071 + Y * .7071) % g - g / 2, (Y * .7071 - X * .7071) % g - g / 2)) * A.k + .5)
    if level > 1: A.put(dots(13, 6.6 * np.clip(A.Y / 720 * 1.05 + (1 - A.X / 520) * .35 - .62, 0, 1)), "#141214", .22)
    A.put(A.mask(edge(40)), "#141214"); A.put(A.mask(edge(16)), "#ffffff"); m = A.mask(red); A.put(m, ["#ff4a4f", "#e01a30", "#7a0616"], 1, 60)
    if level > 1:
        cx, cy = 905, 330; a = np.arctan2(A.Y - cy, A.X - cx); r = np.hypot(A.X - cx, A.Y - cy); g = np.random.default_rng(5); n = 110; w = g.uniform(.12, .9, n); kind = g.random(n); u = (a / 6.2832 + .5) * n; i = np.clip(u.astype(int), 0, n - 1); near = np.clip((r - g.uniform(150, 330, n)[i]) / 240, 0, 1); t = np.clip((w[i] * .5 * near - np.abs(u - i - .5)) * r * .06 + .5 * (near > .02), 0, 1) * m; A.put(t * (kind[i] < .5), "#5c0410", .62); A.put(t * (kind[i] > .72), "#ffd0c8", .50); A.glow(A.light(cx, cy, 420, 380, 1.6) * m, "#ff9a7a", .62)
        d = (A.Y - (640 - (A.X - 330) * .56)) * .872; rough = (A.noise(40, 3, (4, 1)) - .5) * 70 + (A.noise(9, 6, (6, 1)) - .5) * 26; s = np.clip((98 - np.abs(d) + rough) * .8, 0, 1) * np.clip((A.X - 392 + (A.noise(12, 8) - .5) * 120) / 14, 0, 1); u = A.X * .872 - A.Y * .489; dry = np.clip((U_._cloud(u, d, 3.4, 11, (26, 1)) - .10 - .52 * np.clip(np.abs(d) / 105, 0, 1) ** 1.6) * 6, 0, 1); A.put(s * dry, "#120a10", .97)
        for x, y, q in [(452 + g.normal(0, 60), 560 + g.normal(0, 70), abs(g.normal(0, 7)) + 1.5) for _ in range(26)]: A.put(A.disc(x, y, q, q * g.uniform(.7, 1.2)), "#120a10")
        A.put(dots(15, 8.5 * np.clip((A.X - 760) / 560 + (A.Y - 330) / 520 - .85, 0, 1)) * m, "#2a0208", .75)
    return A.image()
def slash(level=3, name="BLADE RUSH", line="SEASON 4   //   BLOOD MOON   //   DOUBLE XP THIS WEEKEND   //   NEW MAP: RED TEMPLE   //", hero="ronin", options=(("Play", "sword"), ("Modes", "target"), ("Shop", "cart"), ("Team", "users"), ("Settings", "gear")), coins="12,480", gems="350", event=("BOSS RAID", "02:14:33")):
    T = Theme("ink"); a, b = (name.split(" ") + [""])[:2]; bl = "#141214"; o = [back(slash_back(1 if level < 2 else 3), focus=(.62, .4))]; H = 940
    o += [pic(echo("@" + hero, "#120a10", 1.0, "m", 700), H, H, 246 + 34, -66 + 6, "tl", lv=3, art=True, name="echo", touch=dict(x=300, y=-90)), pic(echo("@" + hero, "#ffd21e", 1.0, "m", 700), H, H, 246 - 20, -66 - 10, "tl", lv=3, art=True, name="echo2", touch=dict(x=246, y=-106)), pic(thing_("@" + hero, "m", 1000), H, H, 246, -66, "tl", art=True, name="hero", enter="slide", touch=dict(x=266, y=-96))]
    lg = group(520, 230, 30, 40, name="logo", touch=dict(x=70, y=92, k=.66)); lg.add(fit(title(a, "Bangers", 150, fill=("#ff5a5a", "#c80f26"), rims=((6, bl), (15, "#ffffff")), depth=(10, bl), lean=.12, turn=6), 352, 0, 0, "tl", enter="slide"), fit(title(b, "Bangers", 150, fill=("#ffffff", "#ffe9a8"), rims=((6, bl), (15, "#e01a30")), depth=(10, bl), lean=.12, turn=6), 300, 150, 92, "tl", enter="slide")) if b else lg.add(fit(title(a, "Bangers", 150, fill=("#ff5a5a", "#c80f26"), rims=((6, bl), (15, "#ffffff")), depth=(10, bl), lean=.12, turn=6), 480, 0, 20, "tl")); o.append(lg)
    m = group(480, 380, 14, 312, name="menu", touch=dict(x=66, y=272, k=.84)); y = 0
    for j, (n, ic) in enumerate(options):
        x = 116 - y * .35
        if j == 0: q = plain(T, 372, 88, x, y, fill=[bl, "#2a0a10"], shape="slant", r=26, shadow=(9, 9, 0, "#e01a30", 1), line="white", lw=4, act="play", press=True, main=True, name="play", enter="slide"); q.add(icon(T, ic, 76, 34, -2, "l", "nature", style="chunky", edge=bl), text(T, n, 220, 76, 122, 0, "l", size=72, font="num", color="white", up=True)); y += 100
        else: q = plain(T, 262, 56, x, y, fill="white", shape="slant", r=17, line=bl, lw=4, shadow=(6, 6, 0, bl, 1), act=n.lower(), press=True, enter="slide", wait=j * .05); q.add(icon(T, ic, 38, 26, 0, "l", bl, style="flat"), text(T, n, 170, 46, 78, 0, "l", size=42, font="num", color=bl, up=True)); y += 64
        m.add(q)
    o.append(m); star = pic(burst_(300, "#ffd21e", bl), 104, 104, 296, 448, "tl", art=True, name="new", idle="pulse", lv=2, touch=dict(x=312, y=388, k=.84)); star.add(text(T, "NEW!", 90, 40, -2, 0, "c", size=36, font="num", color=bl, al="c")); o.append(star)
    ev = plain(T, 372, 96, -34, -76, "br", fill=[bl, "#2b1016"], shape="slant", r=24, line="#ffd21e", lw=4, shadow=(8, 8, 0, "#000000", .55), act="event", press=True, name="event", lv=2, touch=dict(x=-92, y=-50, k=.8)); ev.add(icon(T, "skull", 78, 34, 0, "l", "nature", style="chunky", edge=bl), text(T, event[0], 210, 48, 128, -20, "l", size=46, font="num", color="#ffd21e"), text(T, event[1], 210, 36, 126, 22, "l", size=34, font="num", color="white", name="event_time")); o.append(ev)
    for j, (ic, v) in enumerate((("gem", gems), ("coin", coins))): o.append(plain(T, 196, 54, -22 - j * 206, 16, "tr", fill=[bl, "#2a2428"], shape="slant", r=16, line="white", lw=3, name="money_" + ic, touch=dict(k=.92)).add(icon(T, ic, 50, 14, -1, "l", "nature", style="chunky", edge=bl), text(T, v, 110, 42, 76, 0, "l", size=40, font="num", color="white", name=ic + "s")))
    o.append(plain(T, 2600, 46, 0, 8, "b", fill=bl, shape="plain", art=True, name="ticker").on(w=1290, touch=dict(hide=True)).add(text(T, line, 1240, 36, 20, -3, "l", size=32, font="num", color="#ffd21e"))); return T, o

# ================================================================================================ 2  the sky of soap bubbles
@keep
def sky_back(level):
    A = Art(1280, 720); A.put(A.all, ["#4fb9ff", "#9adcff", "#ffd9f2", "#ffb8dc"]); g = np.random.default_rng(8)
    if level < 2: return A.image()
    a = np.arctan2(A.Y - 380, A.X - 640); r = np.hypot(A.X - 640, A.Y - 380); A.glow(A.light(640, 370, 640, 560, 1.5), "#fff6d8", .85); A.glow(np.clip(np.sin(a * 11 + .4) * 6, 0, 1) * np.clip(1 - r / 900, 0, 1) * np.clip(r / 200, 0, 1), "#ffffff", .22)
    def cloud(cx, cy, w, n, seed, top="#ffffff", low="#ffc3e4", a=1.0):
        q = np.random.default_rng(seed); m = np.zeros_like(A.all)
        for i in range(n): t = (i + .5) / n * 2 - 1; R = w * (.16 + .13 * (1 - t * t)) * q.uniform(.8, 1.2); m = np.maximum(m, A.disc(cx + t * w * .5, cy - R * .35 * q.uniform(.4, 1.3), R))
        m *= np.clip((cy + w * .10 - A.Y) / (w * .22), 0, 1) if a < 1 else 1; A.puff(m, [top, top, low], w * .030, .26, .0) if a == 1 else A.put(m, [top, low], a)
    for q in ((180, 250, 360, 7, 1), (1110, 210, 400, 7, 2), (640, 150, 300, 6, 3)): cloud(*q, a=.45)
    cloud(640, 770, 1100, 11, 6, "#ffffff", "#ffd6ee"); cloud(80, 705, 620, 9, 4); cloud(1200, 710, 660, 9, 5); A.put(np.clip((A.Y - 545) / 120, 0, 1), ["#fff4fb", "#ffd0ea"], .96)
    for _ in range(46): x, y, q = g.uniform(0, 1280), g.uniform(0, 640), abs(g.normal(0, 9)) + 3; A.put(A.disc(x, y, q) * np.clip(np.hypot(A.X - x, A.Y - y) / q * 1.3 - .55, .10, 1), "#ffffff", .55); A.put(A.disc(x - q * .35, y - q * .4, q * .2), "#ffffff", .9)
    for _ in range(30): x, y, q = g.uniform(40, 1240), g.uniform(30, 560), g.uniform(5, 15); u, v = np.abs(A.X - x), np.abs(A.Y - y); A.glow(np.clip(1 - (np.sqrt(u / q) + np.sqrt(v / q)), 0, 1) * 2.2, "#ffffff", 1)
    return A.image()
def bubbles(level=3, name="PET POP!", hero="dragon", places=(("Shop", "chest", "#ffe2a8"), ("Eggs", "egg", "#c8f0ff"), ("Boost", "potion", "#ffc8e8"), ("Pets", "cat", "#ffd8b8"), ("Rank", "trophy", "#fff0b0"), ("Gifts", "star", "#e2d0ff")), coins="12.4M", gems="4,820", play="PLAY", pet="Rare dragon", sub="Level 12"):
    T = Theme("candy"); o = [back(sky_back(1 if level < 2 else 3))]; R = 372; c = group(R, R, 0, 34, "c", name="hero", idle="float", touch=dict(y=6, k=.82)); ink = "#24326e"
    c.add(N("rays", 640, 640, 0, 0, "c", color="#fff3b0", how=.55, idle="spin", lv=3), pic(bubble_(620, "#fff2fb"), R, R, 0, 0, "c", name="film").on(z=3), pic(thing_(hero, "", 640), R * .80, R * .80, 0, -4, "c", name="pet"), pic(bubble_(620, "#fff2fb"), R, R, 0, 0, "c", lv=3)); o.append(c)
    o.append(fit(title(name, "FredokaOne", 150, fills=[("#ffe14a", "#ff9a1f"), ("#ff8ad0", "#ff3f9a"), ("#8af0ff", "#2aa8ff"), ("#a8ff7a", "#3cc92f"), ("#ffd84a", "#ff8a1f"), ("#c9a0ff", "#8a4bff")], rims=((9, "#ffffff"), (18, "#2a3a8a")), depth=(12, "#1c2866"), wob=5, hop=4, arc=.7), 452, -26, 14, "t", name="logo", enter="pop", touch=dict(x=-20, y=2, k=.74)))
    spots = ((-476, -96, 214), (-306, 96, 176), (-512, 196, 182), (476, -96, 214), (306, 96, 176), (512, 196, 182)); tones = ("#ff9a1f", "#2aa8ff", "#ff4fa0", "#ff7a3a", "#ffb400", "#8a5bff")
    for j, ((n, it, tone), (x, y, s)) in enumerate(zip(places, spots)):
        q = group(s, s, x, y, "c", name="b_" + n.lower(), act=n.lower(), press=True, idle="float", wait=j * .3, enter="pop", touch=dict(x=round(x * 1.04), y=round(y * .86 + 12), k=.88)); f = "BuilderSansExtraBold"; W = V.U.width(n, "FredokaOne", 34) + 46
        q.add(pic(thing_(it, "", 512), s * .74, s * .74, 0, -s * .05, "c", name="pic_" + n.lower()), pic(bubble_(420, tone), s, s, 0, 0, "c", lv=1), plain(T, W, 46, 0, 8, "b", fill=[V.hexa(shift(tones[j], .22)), V.hexa(shift(tones[j], -.10))], r=23, outer=ink, ow=4, lip=0, gloss=.25, line="white", lw=2.5).add(text(T, n, W - 12, 36, 0, -1, "c", size=34, color="white", al="c", say=(ink, 4)))); o.append(q)
        if n in ("Shop", "Gifts"): q.add(plain(T, 40, 40, -s * .10, s * .06, "tr", fill=["#ff6a6a", "#f02a3a"], r=20, outer="white", ow=4, idle="pulse").add(text(T, "!" if n == "Gifts" else "3", 30, 32, 0, -1, "c", size=30, color="white", al="c")))
    b = pic(jelly_(330, 100, "#4fdc3a"), 374, 144, 0, -4, "b", name="play", act="play", press=True, main=True, idle="shine", enter="pop", touch=dict(y=8, k=.9)); b.add(text(T, play, 300, 76, 0, -5, "c", size=74, font="title", color="white", al="c", say=("#12641a", 6))); o.append(b)
    for j, (ic, v) in enumerate((("gem", gems), ("coin", coins))): o.append(plain(T, 178, 50, -22 - j * 196, 18, "tr", fill=["#ffffff", "#dff0ff"], r=25, outer=ink, ow=4, name="money_" + ic, touch=dict(k=.9)).add(icon(T, ic, 60, -12, -1, "l", "nature", style="chunky", edge=ink), text(T, v, 112, 38, 54, 0, "l", size=36, color=ink, name=ic + "s")))
    return T, o

# ================================================================================================ 3  the pop-up book
@keep
def book_back(level):
    A = Art(1280, 720); X, Y = A.X, A.Y; pl = (Y / 104).astype(int); g = np.random.default_rng(3); sh = g.uniform(-.12, .12, 9)[np.clip(pl, 0, 8)]; A.put(A.all, "#8a5630"); w = np.sin((Y + 16 * A.noise(170, 3, (3, 1)) + pl * 37) * .30 + A.noise(60, 9, (6, 1)) * 9) * .10 + (A.noise(4, 1, (26, 1)) - .5) * .32 + sh; A.A[..., :3] *= (1 + w * (1 if level > 1 else .4))[..., None]; A.dark(np.clip(1.6 - np.abs(Y % 104), 0, 1), .75); A.glow(np.clip(1.4 - np.abs(Y % 104 - 3), 0, 1), "#ffd9a0", .22); A.glow(A.light(560, 300, 900, 620, 1.3), "#ffcf86", .34); A.dark(np.clip(np.hypot((X - 600) / 800, (Y - 340) / 460) - .55, 0, 1) * 1.5, .85, "#2a1030"); return A.image()
@keep
def book_art(level):
    """the open book with a paper world standing on it. 1180 x 660"""
    A = Art(1180, 660, 1.4); X, Y = A.X, A.Y; g = np.random.default_rng(4); L0, R0, T0, B0, C = 40, 1140, 96, 612, 590
    bow = lambda x, up: up + 13 * np.sin(np.clip(np.abs(x - C) / 550, 0, 1) * math.pi) - 15 * np.exp(-((x - C) / 38.0) ** 2) * -1
    xs = np.linspace(L0, R0, 90); page = lambda o=0, d=0: [(x, bow(x, T0 - o)) for x in np.linspace(L0 - o + d, R0 + o - d, 90)] + [(x, bow(x, B0 + o)) for x in np.linspace(R0 + o - d, L0 - o + d, 90)]; cov = A.mask(sm([(14, 84), (C, 92), (1166, 84), (1172, 340), (1166, 640), (C, 648), (14, 640), (8, 340)], n=1)); A.drop(cov, 6, 18, 20, .6); A.puff(cov, ["#a8322e", "#8a2226", "#5e141c"], 7, .8, .3)
    for x, y, a, b in ((14, 84, 1, 1), (1166, 84, -1, 1), (14, 640, 1, -1), (1166, 640, -1, -1)): m = A.mask([(x, y), (x + a * 62, y), (x, y + b * 62)]); A.put(m, P.metal(m, 7))
    for i in range(7, 0, -1): m = A.mask(page(i * 1.7)); A.put(m, "#fff3d6" if i % 2 else "#cdb287")
    m = A.mask(page()); A.put(m, "#fff6e0"); A.A[..., :3] *= (1 + ((A.noise(3, 1) - .5) * .05 + (A.noise(90, 2) - .5) * .06) * m)[..., None]; A.dark(np.exp(-np.abs(X - C) / 46) * m, .52, "#a06a3a"); A.dark(np.exp(-np.abs(X - C) / 7) * m, .5, "#5a3018"); A.glow(np.exp(-((X - C - 120) / 60) ** 2) * m, "#ffffff", .5); A.glow(np.exp(-((X - C + 120) / 60) ** 2) * m, "#ffffff", .5); fr = A.line([(78, 132), (540, 132), (540, 580), (78, 580)], 2.5, True); A.put(fr, "#c79a5a", .8)
    # the paper world on the right page
    def paper(pts, c, lift=1.0, rim=5, clip=None): m = A.mask(sm(pts) if len(pts) > 4 else pts); m = m if clip is None else m * clip; e = np.clip(P.blur(m, rim * .7 * A.k) * 5.5 - .3, 0, 1) if rim else m; e = e if clip is None else e * clip; A.drop(e, 5 * lift, 8 * lift, 7 * lift, .38, "#3a2030"); A.put(e, "#fffdf4") if rim else None; A.put(m, [shift(c, .13), c, shift(c, -.08)]); A.A[..., :3] *= (1 + (A.noise(2.6, 7) - .5) * .07 * m)[..., None]; A.glow(np.clip(m - P._move(m, 1.5 * A.k, 1.5 * A.k), 0, 1), "#ffffff", .35)
    win = A.mask([(622, 60), (1116, 60), (1116, 590), (622, 590)]); sky = A.mask([(626, 128), (1108, 128), (1108, 582), (626, 582)]); A.put(sky, ["#58b8e8", "#a8e0f0", "#ffe9b8"]); a = np.arctan2(Y - 250, X - 870); A.glow(np.clip(np.sin(a * 12) * 5, 0, 1) * sky * np.clip(1 - np.hypot(X - 870, Y - 250) / 430, 0, 1), "#fff4c8", .5); A.dark(np.exp(-np.abs(X - 626) / 18) * sky, .35)
    sun = [(980 + math.cos(i * math.pi / 14) * (62 if i % 2 else 48), 176 + math.sin(i * math.pi / 14) * (62 if i % 2 else 48)) for i in range(28)]; A.put(A.line([(980, 96), (980, 130)], 2), "#8a6a4a"); paper([*sun], "#ffb52e", 1, 4) if False else None; m = A.mask(sun); e = np.clip(P.blur(m, 4 * A.k) * 5.5 - .3, 0, 1); A.drop(e, 4, 7, 6, .35); A.put(e, "#fffdf4"); A.put(m, ["#ffd65a", "#ff9f2a"]); A.put(A.disc(980, 176, 34), ["#ffe98a", "#ffc23a"])
    paper([(626, 400), (690, 318), (752, 372), (830, 270), (910, 366), (985, 300), (1060, 372), (1108, 330), (1108, 590), (626, 590)], "#7fb8d8", .8, 4, sky)
    cas = [(764, 492), (764, 250), (776, 250), (776, 262), (788, 262), (788, 250), (800, 250), (800, 318), (826, 318), (826, 196), (846, 150), (866, 196), (866, 318), (892, 318), (892, 250), (904, 250), (904, 262), (916, 262), (916, 250), (928, 250), (928, 492)]; Z = -104; cas = [(x + Z, y) for x, y in cas]; m = A.mask(cas); e = np.clip(P.blur(m, 3.4 * A.k) * 5.5 - .3, 0, 1); A.drop(e, 6, 8, 7, .4); A.put(e, "#fffdf4"); A.put(m, ["#d8b8f0", "#a87ad8", "#8458b8"]); A.put(A.mask([(822 + Z, 200), (846 + Z, 142), (870 + Z, 200)]), ["#ff7a6a", "#d8403f"])
    for x, y in ((782, 300), (910, 300), (846, 236), (846, 280)): x += Z; A.put(A.mask(sm([(x - 6, y + 11), (x - 6, y - 4), (x, y - 11), (x + 6, y - 4), (x + 6, y + 11)])), "#ffe48a")
    A.put(A.line([(846 + Z, 146), (846 + Z, 112)], 2.5), "#7a4a2a"); A.put(A.mask([(847 + Z, 112), (880 + Z, 121), (847 + Z, 131)]), "#ffb52e")
    paper([(626, 450), (720, 392), (820, 440), (930, 384), (1030, 432), (1108, 392), (1108, 590), (626, 590)], "#4fae8a", 1, 5, sky)
    def tree(x, y, s, c): A.put(A.mask([(x - 5 * s, y), (x + 5 * s, y), (x + 4 * s, y - 40 * s), (x - 4 * s, y - 40 * s)]), "#8a5a34"); [paper([(x - w * s, y - h * s), (x, y - (h + 48) * s), (x + w * s, y - h * s), (x, y - (h - 8) * s)], c, .7, 3.5) for w, h in ((38, 26), (31, 52), (23, 76))]
    tree(668, 500, 1.0, "#2f8f6a"); tree(1062, 486, 1.15, "#2f8f6a"); paper([(620, 520), (740, 470), (880, 512), (1010, 462), (1118, 502), (1130, 612), (612, 612)], "#6cc04a", 1.2, 6, A.mask([(612, 100), (1136, 100), (1136, 606), (612, 606)])); paper([(604, 580), (700, 548), (850, 578), (1000, 540), (1140, 566), (1146, 640), (600, 640)], "#3f9a3e", 1.3, 6, A.mask([(604, 100), (1144, 100), (1144, 626), (604, 626)]))
    def puffy(x, y, s): A.put(A.line([(x, 96), (x, y)], 1.8), "#8a6a4a", .9); m = np.maximum.reduce([A.disc(x + a * s, y + b * s, r * s) for a, b, r in ((-34, 6, 20), (-10, -6, 27), (20, 0, 23), (40, 9, 16))]) * np.clip((y + 20 * s - Y) + .5, 0, 1); A.drop(m, 5, 8, 6, .35); A.put(m, ["#ffffff", "#e8eef8"])
    puffy(860, 196, .9); puffy(1064, 262, .85); [paper([(x, 566 - h), (x + 7, 560 - h), (x + 14, 566 - h), (x + 7, 574 - h)], c, .4, 2) for x, h, c in ((640, 8, "#ff7a9a"), (752, 4, "#ffd23e"), (1086, 22, "#ff7a9a"), (1040, 8, "#ffffff"))]
    return A.image()
@keep
def tag(w, h): A = Art(w + 24, h + 60, 2.0); m = A.mask([(26, 36), (w - 6, 36), (w + 12, 36 + h / 2), (w - 6, 36 + h), (26, 36 + h), (8, 36 + h / 2)][:5] + [(12, 36 + h)] + [(12, 36)]); A.put(A.line([(w * .5, 0), (w * .5, 42)], 2.2), "#e8d2a8"); A.drop(m, 4, 7, 6, .45); A.put(m, ["#fff3d2", "#f0d49a"]); A.put(m * (1 - P.blur(m, 5)) * 1.4, "#b98a4a", .5); A.put(A.line([(20, 43), (w - 9, 43), (w + 4, 36 + h / 2), (w - 9, 29 + h), (20, 29 + h)], 1.6, True), "#b07a3a", .7); A.put(A.disc(w * .5, 45, 6), "#7a4a24"); A.put(A.disc(w * .5, 46, 4), "#2f1a10"); return A.image()
@keep
def seal(n=300, c="#c8262f"): A = Art(n, n, 1.6); a = np.arctan2(A.Y - n / 2, A.X - n / 2); r = np.hypot(A.X - n / 2, A.Y - n / 2); m = np.clip((n * .43 + n * .018 * (np.sin(a * 5 + 1) + np.sin(a * 9) + .7 * np.sin(a * 13 + 2)) - r) * A.k, 0, 1).astype(F); A.drop(m, 5, 9, 9, .5); A.puff(m, [shift(c, .10), c, shift(c, -.2)], n * .045, 1.1, .8); i = A.disc(n / 2, n / 2, n * .335); A.dark(np.clip(P.blur(i, 4) - .0, 0, 1) * i, .30); ring = np.clip((n * .014 - np.abs(r - n * .335)) * A.k, 0, 1); A.puff(ring, shift(c, .12), 3, 1, .5); return A.image()
def book(level=3, name=("TINY", "TALES"), chapter="Chapter 4", place="The Whispering Woods", hero="kid", options=(("Shop", "chest", "#d8433f"), ("Bag", "bag", "#e08a1f"), ("Friends", "users", "#3f8f4a"), ("Settings", "gear", "#3a72b8")), coins="2,480", stars="12 / 20", play="Play"):
    T = Theme("cozy:stamp"); ink = "#5a2f18"; o = [back(book_back(1 if level < 2 else 3))]; b = group(1180, 660, -72, 22, "c", name="book", enter="rise", touch=dict(x=-24, y=12, k=.90))
    for j, (n, ic, c) in enumerate(options): q = pic(ribbon_(196, 62, c), 212, 78, 1126, 150 + j * 92, "tl", name="mark_" + n.lower(), act=n.lower(), press=True, enter="slide", wait=.1 + j * .06); q.add(icon(T, ic, 46, 40, -4, "l", "nature", style="chunky", edge="#3a1c10") if ic in V.icons.NAMES else pic(thing_(ic), 50, 50, 36, -4, "l"), text(T, n, 108, 40, 88, -4, "l", size=32, font="title", color="white", say=("#3a1c10", 3))); b.add(q)
    b.add(pic(book_art(level), 1180, 660, 0, 0, "tl", name="pages")); o.append(b)
    b.add(fit(title(name[0], "DenkOne", 120, fill=("#ff9a4a", "#e2562a"), rims=((7, "#fff8e4"), (13, ink)), depth=(7, ink), wob=3, hop=2), 262, 178, 116, "tl", enter="pop", name="logo"), fit(title(name[1], "DenkOne", 120, fill=("#8ad05a", "#3f9a3e"), rims=((7, "#fff8e4"), (13, ink)), depth=(7, ink), wob=3, hop=2), 306, 156, 202, "tl", enter="pop", name="logo2"))
    b.add(text(T, chapter, 440, 34, 90, 350, size=31, font="title", color="#b5542a", al="c"), text(T, place, 440, 36, 90, 381, size=33, font="title", color=ink, al="c"), plain(T, 150, 2.5, 235, 420, fill="#c79a5a", r=1), icon(T, "star", 40, 226, 427, "tl", "nature", style="chunky", edge=ink), text(T, stars, 130, 36, 276, 430, size=32, font="num", color=ink, name="stars"))
    s = pic(seal(300), 192, 192, 214, 468, "tl", name="play", act="play", press=True, main=True, idle="pulse", enter="pop"); s.add(text(T, play, 160, 70, 0, -4, "c", size=60, font="title", color="#fff2d8", al="c", say=("#5e0c14", 5))); b.add(s)
    b.add(pic(thing_("@" + hero, "s", 900), 450, 450, 716, 176, "tl", name="hero", enter="rise", wait=.15)); scaled(b, .915); t = pic(tag(150, 54), 174, 114, -60, 0, "tr", name="money", touch=dict(x=-70, k=.92)); t.add(icon(T, "coin", 44, 20, 6, "l", "nature", style="chunky", edge=ink), text(T, coins, 100, 38, 68, 6, "l", size=33, font="num", color=ink, name="coins")); o.append(t)
    if level > 2: o += [pic(thing_("potion"), 190, 190, -44, 34, "bl", art=True, name="potion", touch=dict(hide=True)), pic(thing_("coin_pile"), 230, 230, 40, 78, "br", art=True, name="gold", touch=dict(hide=True))]
    return T, o

# ================================================================================================ 4  the golden hall
@keep
def hall_back(level):
    A = Art(1280, 720); X, Y = A.X, A.Y; C = 640; A.put(A.all, ["#0c1626", "#0a1020", "#05060e"]); g = np.random.default_rng(6)
    if level > 1:
        for s, how in ((210, .9), (120, .6)): q = np.abs(A.noise(s, 3) + .45 * A.noise(s * .4, 5) + .2 * A.noise(s * .15, 7) - .83); A.put(np.clip(1 - q / .010, 0, 1) * how * np.clip(A.noise(140, 9) * 2.4 - .9, 0, 1), "#c9973f", .42); A.glow(np.clip(1 - q / .09, 0, 1) ** 2, "#274a6a", .22)
    arch = lambda r, top: [(C - r, 640)] + [(C + math.cos(t) * -r, top + r - math.sin(t) * r) for t in np.linspace(0, math.pi, 60)] + [(C + r, 640)]
    m = A.mask(arch(300, 92)); A.put(m, ["#0f4a5e", "#0b2c4a", "#071428"]); a = np.arctan2(Y - 420, X - C); r = np.hypot(X - C, Y - 420); A.glow(A.light(C, 380, 330, 380, 1.3) * m, "#4fd8ff", .55); fan = np.clip((np.sin(a * 26) - .55) * 9, 0, 1) * m * np.clip((r - 60) / 60, 0, 1); A.put(fan, P.metal(fan, 2.5), .85 if level > 1 else .4); A.glow(np.clip(np.sin(a * 13 + .5) * 3, 0, 1) * m * np.clip(1 - r / 420, 0, 1), "#ffe9a0", .30)
    if level > 1:
        for rr in (120, 200, 280): q = np.clip(1.6 - np.abs(r - rr), 0, 1) * m; A.put(q, "#ffe08a", .7)
    def gold(q, w=3): A.drop(q, 0, 4, 6, .6); A.put(q, P.metal(q, w * A.k))
    for d, w in ((0, 13), (22, 4), (34, 2.5)): gold(A.line(arch(300 + d, 92 - d), w), w * .5)
    for s in (-1, 1):
        for i, x in enumerate((392, 412, 432)): gold(A.line([(C + s * x, 60 + i * 26), (C + s * x, 640)], 3 if i else 5), 2)
    f = A.mask([(-10, 636), (1290, 636), (1290, 730), (-10, 730)]); A.put(f, ["#1a2b44", "#070b16"]); A.glow(f * A.light(C, 640, 520, 90, 1.2), "#ffd98a", .55); [A.put(A.line([(C + i * 60, 636), (C + i * 190, 730)], 1.4) * f, "#d9a64a", .5) for i in range(-9, 10)] if level > 1 else None; gold(A.mask([(-10, 632), (1290, 632), (1290, 640), (-10, 640)]), 3)
    for y, h, w, w2 in ((536, 30, 150, 158), (564, 34, 200, 210), (596, 44, 262, 276)): q = A.mask([(C - w, y), (C + w, y), (C + w2, y + h), (C - w2, y + h)]); A.drop(q, 0, 8, 10, .6); A.put(q, U_ramp(A, C, w2)); A.put(A.disc(C, y, w, 15), ["#fff3c0", "#d9a23a"]); A.dark(A.disc(C, y + 1, w - 10, 11), .28, "#7a4a10")
    if level > 1:
        for s in (-1, 1): A.glow(A.mask([(C + s * 250, -10), (C + s * 330, -10), (C + s * 90, 600), (C - s * 130, 600)], 16) * np.clip(1 - Y / 700, 0, 1), "#fff0b8", .30)
        for _ in range(150): x, y, q = g.uniform(0, 1280), g.uniform(0, 640), abs(g.normal(0, 1.3)) + .5; A.glow(A.light(x, y, q * 3.5, p=1.6), "#ffd97a", .9)
    A.dark(np.clip(np.hypot((X - C) / 760, (Y - 340) / 470) - .62, 0, 1) * 1.6, .8); return A.image()
def U_ramp(A, C, w): t = np.clip((A.X - C + w) / (2 * w), 0, 1); return V.U.ramp([(0, "#5a3408"), (.12, "#d9a23a"), (.30, "#fff3c0"), (.45, "#c58a28"), (.62, "#8a5614"), (.80, "#f0c25a"), (.92, "#b07a20"), (1, "#4a2a06")], t)
@keep
def pennant(w, h, c):
    A = Art(w + 40, h + 46, 2.0); x0, y0 = 20, 22; Q = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h - 44), (x0 + w / 2, y0 + h), (x0, y0 + h - 44)]; m = A.mask(Q); A.drop(m, 0, 10, 12, .6); A.put(m, [shift(c, .10), c, shift(c, -.35)]); fold = np.sin((A.X - x0) / w * 12.5 + .6) * .5; A.dark(m * np.clip(-fold, 0, 1), .30); A.glow(m * np.clip(fold, 0, 1), "#ffffff", .10); u, v = (A.X - x0) / 24, (A.Y - y0) / 34; A.glow(m * np.clip(.10 - np.abs(np.abs((u % 1) - .5) + np.abs((v % 1) - .5) - .36), 0, 1) * 6, "#ffe9a8", .10)
    ins = lambda d: [(x0 + d, y0), (x0 + w - d, y0), (x0 + w - d, y0 + h - 44 - d * .5), (x0 + w / 2, y0 + h - d * 1.15), (x0 + d, y0 + h - 44 - d * .5)]
    for d, wd in ((3.5, 6), (13, 2)): q = A.line(ins(d) + [ins(d)[0]], wd) * m; A.put(q, P.metal(q, wd * .8))
    q = A.mask(sm([(8, y0 - 9), (w + 32, y0 - 9), (w + 32, y0 + 7), (8, y0 + 7)], n=2)); A.drop(q, 0, 6, 6, .6); A.put(q, P.metal(q, 9)); [(A.drop(k, 0, 3, 4, .5), A.puff(k, ["#ffe9a0", "#c98d24"], 5, 1, .9)) for k in (A.disc(11, y0 - 1, 11), A.disc(w + 29, y0 - 1, 11))]
    cx, cy, R = x0 + w / 2, y0 + 92, w * .36; k = A.disc(cx, cy, R + 7); A.drop(k, 0, 5, 7, .5); A.put(k, P.metal(k, 7)); i = A.disc(cx, cy, R); A.put(i, [shift(c, -.55), shift(c, -.15)]); A.glow(i * A.light(cx, cy, R, p=1.0), shift(c, .5), .75); return A.image()
@keep
def plaque(w, h):
    A = Art(w + 60, h + 50, 2.0); x, y = 30, 18; c = 26; Q = lambda d: [(x + c - d * .4, y - d), (x + w - c + d * .4, y - d), (x + w + d, y + h / 2), (x + w - c + d * .4, y + h + d), (x + c - d * .4, y + h + d), (x - d, y + h / 2)]; o = A.mask(Q(7)); A.drop(o, 0, 10, 10, .6); A.put(o, "#3a1e04"); m = A.mask(Q(4)); A.put(m, P.metal(m, 6)); i = A.mask(Q(-5)); A.put(i, ["#fff2b8", "#f5c64f", "#d9962a", "#b87416"]); A.glow(i * np.clip((y + h * .46 - A.Y) * 1.0, 0, 1), "#ffffff", .34); j = A.line(Q(-10), 1.6, True); A.put(j, "#8a5210", .7)
    for s in (0, 1): gx = x + (w + 2 if s else -2); q = A.mask([(gx - 15, y + h / 2), (gx, y + h / 2 - 20), (gx + 15, y + h / 2), (gx, y + h / 2 + 20)]); A.drop(q, 0, 4, 4, .5); A.put(q, P.metal(q, 4)); q = A.mask([(gx - 9, y + h / 2), (gx, y + h / 2 - 13), (gx + 9, y + h / 2), (gx, y + h / 2 + 13)]); A.puff(q, ["#ff6a7a", "#c8142f"], 4, 1, .9)
    return A.image()
def gold(level=3, name="AURELIA", hero="knight", places=(("Shop", "chest", "#8a1f3a"), ("Blades", "dragon_sword", "#1f3f9a"), ("Rank", "trophy", "#1f7a55"), ("Royal pass", "crown", "#5a2a9a")), coins="12,480", gems="350", play="ENTER", line="The crown waits for no one"):
    T = Theme("royal"); o = [back(hall_back(1 if level < 2 else 3))]; o.append(N("rays", 760, 760, 0, 16, "c", color="#ffe08a", how=.35, idle="spin", lv=3, name="rays", touch=dict(k=.8)))
    o.append(pic(thing_("@" + hero, "", 1000), 560, 560, -8, 8, "c", name="hero", enter="rise", touch=dict(y=16, k=.84))); f = "Bodoni"
    o.append(fit(title(name, "Bodoni", 140, fill=GOLD, rims=((4, "#1a0c04"),), depth=(7, "#4a2606"), mode="metal", tight=10, r=.035), 430, 0, 6, "t", name="logo", enter="drop", touch=dict(y=10, k=.70)))
    for j, (n, it, c) in enumerate(places):
        s = -1 if j < 2 else 1; i = j % 2; x = s * (540 - i * 176); q = group(160, 306, x, -36 + i * 44, "c", name="flag_" + n.lower().replace(" ", "_"), act=n.lower().replace(" ", "_"), press=True, enter="drop", wait=.1 + i * .08, idle=None, touch=dict(x=round(x * 1.07), y=-14 + i * 24, k=.80)); q.add(pic(pennant(156, 300, c), 196, 346, 0, 0, "c"), pic(thing_(it, "", 512), 134, 134, 0, 28, "t", idle="float"), text(T, n, 140, 36, 0, 180, "t", size=32, font=f, color=["#fff6d8", "#f0c25a"], al="c", say=("#1a0c04", 4)), icon(T, "right", 22, 0, 226, "t", "#ffd97a", style="flat")); o.append(q)
    b = pic(plaque(330, 86), 390, 136, 0, -6, "b", name="play", act="play", press=True, main=True, idle="shine", enter="rise", touch=dict(y=6, k=.86)); b.add(text(T, play, 280, 70, 0, -7, "c", size=60, font=f, color="#4a2404", al="c", say=("#fff0b0", 2))); o.append(b)
    for j, (ic, v) in enumerate((("gem", gems), ("coin", coins))): o.append(plain(T, 176, 46, -24 - j * 190, 18, "tr", fill=["#17243c", "#080d1a"], r=23, line=V.U.stops and ["#fff2b8", "#b97a20"], lw=2.5, shadow=(0, 5, 10, "#000000", .5), name="money_" + ic, touch=dict(k=.9)).add(icon(T, ic, 50, -10, -1, "l", "nature", style="chunky", edge="#140a04"), text(T, v, 114, 36, 48, 0, "l", size=33, font=f, color="#fff0c4", name=ic + "s")))
    return T, o

IDEAS = dict(slash=(slash, "fight, anime, action", "\u0642\u062a\u0627\u0644 \u0648\u0623\u0646\u0645\u064a: \u0635\u0641\u062d\u0629 \u0645\u0627\u0646\u062c\u0627"), bubbles=(bubbles, "pets, simulator, kids", "\u062d\u064a\u0648\u0627\u0646\u0627\u062a \u0648\u0633\u064a\u0645\u064a\u0648\u0644\u064a\u062a\u0631: \u0633\u0645\u0627\u0621 \u0641\u0642\u0627\u0639\u0627\u062a"), book=(book, "adventure, story, cozy", "\u0645\u063a\u0627\u0645\u0631\u0629 \u0648\u0642\u0635\u0629: \u0643\u062a\u0627\u0628 \u0648\u0631\u0642\u064a \u0645\u062c\u0633\u0645"), gold=(gold, "RPG, luxury, VIP", "\u0641\u062e\u0627\u0645\u0629 \u0648\u0645\u0645\u0627\u0644\u0643: \u0642\u0627\u0639\u0629 \u0627\u0644\u0630\u0647\u0628"))
LEVELS = {1: ("simple", "\u0628\u0633\u064a\u0637"), 2: ("great", "\u0645\u0645\u062a\u0627\u0632"), 3: ("ultra", "\u062e\u0627\u0631\u0642")}
def card(im, n, en, ar, width):
    """a picture with its number and name above it"""
    from PIL import ImageDraw
    im = im.convert("RGB").resize((width, round(im.height * width / im.width)), Image.LANCZOS); o = Image.new("RGB", (width, im.height + 58), (18, 20, 27)); d = ImageDraw.Draw(o); d.rounded_rectangle((10, 9, 50, 49), 10, fill=(255, 205, 64)); d.text((30, 29), str(n), font=U_.face("BuilderSansBold", 34), fill=(20, 20, 26), anchor="mm"); d.text((64, 29), en, font=U_.face("BuilderSansBold", 25), fill="white", anchor="lm"); f, s = U_._pick(ar, "BuilderSansBold"); d.text((width - 14, 29), s, font=U_.face(f, 27), fill=(255, 220, 130), anchor="rm"); o.paste(im, (0, 58)); return o
def choices(names=None, level=3, width=900, device="pc", **words):
    """every idea as one numbered picture: show this and let the person choose BEFORE you build"""
    import render; return render.tiles([card(idea(n, level, **words).picture(device, size=width), i + 1, n.upper() + "   " + IDEAS[n][1], IDEAS[n][2], width) for i, n in enumerate(names or IDEAS)], 2, 10, (18, 20, 27))
def levels(what, width=720, **words): import render; return render.tiles([card(idea(what, l, **words).picture("pc", size=width), l, LEVELS[l][0], LEVELS[l][1], width) for l in (1, 2, 3)], 3, 10, (18, 20, 27))
def idea(what, level=3, **words): T, o = IDEAS[what][0](level, **words); import stages; h = what in stages.HUDS; return V.Screen(("hud_" if h else "" if what in ("stall", "capsule") else "menu_") + what, T, shut(o, level), "arena" if what in ("manga", "visor") else "day", hud=h)
import stages                                                                         # six more: treasure manga globes visor stall capsule
