"""The drawing studio: painted worlds, characters in ink and flat tones (anime), and finished key art for a game: thumbnail, icon, poster.
world("valley", 1280, 720)            a painting in layers, far to near: valley dusk city forest ocean lava space castle temple snow
cel(items, 900, yaw=, pitch=)         any 3D thing or character as a drawing: ink lines that swell, two hard shadow tones, a rim of light
hero_cel("ronin")  item_cel("wolf")   ready ones, any name from art.HEROES or forge.py list
splash("BLADE RUSH", hero="ronin", scene="lava")   a whole picture 1920x1080 with logo, light, sparks, depth        icon_("ronin", scene="lava") 512x512
What makes a drawing strong: three values (dark, middle, light) that work without colour, one light direction, shadows that change hue and not only get darker, a silhouette you read at thumb size, and rest around the busy place."""
import functools, hashlib, math, os
import numpy as np
from PIL import Image, ImageFilter
import art, deps, poster as P, render, uipaint as U
from icons import blur
from paint import rgb, shift
from poster import Art, logo
F = np.float32
st = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a + 1e-9), 0, 1))
lerp = lambda a, b, t: a * (1 - t) + b * t

def nz(X, Y, size, seed=0, stretch=(1, 1), octaves=4):
    """soft painterly noise, about -1 .. 1, at any warped coordinates (computed small, drawn large)"""
    from shapes import noise
    X, Y = np.broadcast_arrays(np.asarray(X, F), np.asarray(Y, F)); s = 4 if min(X.shape) > 200 else 1; x, y = np.nan_to_num(X[::s, ::s]) / stretch[0], np.nan_to_num(Y[::s, ::s]) / stretch[1]; q = np.clip(noise(np.stack([x.ravel(), y.ravel(), np.full(x.size, seed * 7.31)], 1), size, seed, octaves).reshape(x.shape) * 1.55, -1, 1).astype(F); return q if s == 1 else np.asarray(Image.fromarray(q).resize((X.shape[1], X.shape[0]), Image.BICUBIC), F)

# ================================================================ 3D things as drawings
def cel(items, size=900, yaw=30, pitch=8, ink="#1a0f1e", line=1.0, shade=None, rim="#ffffff", rim_side=1, sun=None, tones=(.16, .52), fov=26, fit=.92, sat=1.12, roll=0):
    """items -> PIL RGBA drawing. ink: line colour, line: thickness, shade: hue the shadows lean to (default: cooler), rim: colour of the light at the border, rim_side 1 right, -1 left"""
    _, m = render.picture(items, yaw, pitch, (96, 96), ground=False, fov=fov, returns=True, zoom=.6, ss=1); b = m.point(lambda v: 255 if v > 40 else 0).getbbox() or (0, 0, 96, 96); z = .6 * .95 * 48 / max(48 - b[0], b[2] - 48, 48 - b[1], b[3] - 48, 6); y = math.radians(yaw)
    sun = sun or (lambda s: (s[0] * math.cos(y) - s[2] * math.sin(y), s[1], s[0] * math.sin(y) + s[2] * math.cos(y)))((-.52 * rim_side, .74, -.62)); n = int(size * 1.5); L = render.picture(items, yaw, pitch, (n, n), ground=False, fov=fov, zoom=z, sun=sun, returns="layers", ss=1); C, N, li, cov = L["base"], L["N"], L["light"], L["cover"]; g = np.where(cov, 1, 0).astype(F)
    li = blur(li.astype(F), n * .0012); hue = rgb(shade) if shade else None; lum = C.mean(2, keepdims=True); C = np.clip(lum + (C - lum) * sat, 0, 1); dark = C * (np.array([.60, .52, .74], F) if hue is None else (hue * .55 + .30)); deep = C * (np.array([.36, .28, .52], F) if hue is None else hue * .42 + .06); soft = .5 / (n * .012); t1, t2 = st(li, tones[0] - .035, tones[0] + .035)[..., None], st(li, tones[1] - .03, tones[1] + .03)[..., None]
    under = st(-N[..., 1], .25, .60)[..., None]; out = lerp(dark, C, t1); out = lerp(out, deep, under * (1 - t1) * .65); out = out + (1 - out) * (t2 * .10); met = L["metal"][..., None]; h = N[..., 0] * .55 + N[..., 1] * .80; band = np.maximum(st(h, .55, .60) * (1 - st(h, .74, .79)), .8 * st(h, .90, .93)); out = lerp(out, 1 - (1 - out) * .28, (band * met[..., 0])[..., None] * .85); out = lerp(out, out * .55, (st(-h, .1, .16) * met[..., 0])[..., None] * .55)
    d = np.where(np.isinf(L["depth"]), 0, L["depth"]); D = d.max() - d[cov].min() if cov.any() else 1; e = np.zeros((n, n), F); it = L["item"]; w = max(1, int(round(n * .0011 * line)))
    for ax, s in ((0, w), (1, w)):
        q = np.roll(d, s, ax); o = np.roll(cov, s, ax); both = cov & o; jump = np.abs(d - q) > D * .022 + .012 * np.abs(d) * 0; turn = (N * np.roll(N, s, ax)).sum(2) < .50; tint = np.abs(L["base"] - np.roll(L["base"], s, ax)).max(2) > .34; e = np.maximum(e, (both & (jump | turn | ((it != np.roll(it, s, ax)) & (np.abs(d - q) > D * .008)))) * 1.0); e = np.maximum(e, (both & tint) * .55)
    e = np.clip(blur(e.astype(F), n * .0010 * line) * 2.3, 0, 1) * g; swell = .75 + .5 * nz(*np.meshgrid(np.arange(n, dtype=F), np.arange(n, dtype=F)), n * .10, 4); inner = blur(g, n * .010); gy, gx = np.gradient(blur(g, n * .007)); gm = np.hypot(gx, gy) + 1e-6; side = np.clip(-(gx * .80 * rim_side - gy * .60) / gm * -1 * -1, 0, 1); rim_ = st((1 - inner) * 2, .30, .42) * st(side, .35, .5) * g; out = lerp(out, 1 - (1 - out) * (1 - rgb(rim).astype(F)), (rim_ * .92)[..., None]); gl = np.clip(L["glow"], 0, 1)[..., None]; out = lerp(out, np.clip(C * 1.25 + .15, 0, 1), gl); out = lerp(out, rgb(ink).astype(F), (e * np.clip(swell, .5, 1.15) * .95).clip(0, 1)[..., None])
    r = n * .0040 * line; ol = np.clip(blur(g, r) * (3.4 + 1.6 * swell) - .30, 0, 1); a = np.maximum(ol, g); im = np.dstack([lerp(rgb(ink).astype(F), out, g[..., None]), a]); im = Image.fromarray((im.clip(0, 1) * 255 + .5).astype(np.uint8), "RGBA"); im = im.rotate(roll, Image.BICUBIC) if roll else im; return art.trim(im, size, fit)
def _keep(f):
    """drawings are kept on disk, by their words and the code that made them"""
    @functools.wraps(f)
    def g(*a, **k):
        src = hashlib.sha1(b"".join(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), n), "rb").read() for n in ("atelier.py", "art.py", "render.py"))).hexdigest(); p = os.path.join(deps.HOME, "made", f"ink-{f.__name__}-" + hashlib.sha1(f"{a!r}{sorted(k.items())!r}{src}".encode()).hexdigest()[:16] + ".png")
        if os.path.exists(p): im = Image.open(p); im.load(); return im
        im = f(*a, **k); os.makedirs(os.path.dirname(p), exist_ok=True); im.save(p + ".tmp", "PNG", compress_level=3); os.replace(p + ".tmp", p); return im
    return g
@_keep
def hero_cel(what="ronin", size=900, bust=False, **k):
    """a character from art.HEROES in ink. bust=True: head and shoulders. Change anything: pose=, weapon=, face=, yaw="""
    d = {**art.HEROES[what], **{a: v for a, v in k.items() if a in ("pose", "weapon", "face", "hair", "extra", "tip")}}; I = art._body(d); o = {a: v for a, v in k.items() if a not in ("pose", "weapon", "face", "hair", "extra", "tip")}
    if bust:
        import body; R, c, s = body.frames("R15", art.POSE.get(d["pose"], d["pose"]))["Head"]; I = [i for i in I if (i.V[:, 1].max() > c[1] - 1.6 if bust == 1 else i.V[:, 1].min() > c[1] - 1.05)]                    # bust=2: only the head
    return cel(I, size, **{"yaw": d["yaw"], "pitch": d["pitch"], "rim": d["rim"], **o})
@_keep
def item_cel(name, size=700, yaw=35, pitch=12, **k):
    import forge
    m = forge.thing(name); m.finish(); return cel(m.items(), size, yaw, pitch, **k)

# ================================================================ painted worlds
def lumps(A, discs, light=(-.5, -.75), tones=3):
    """many balls as one soft body (clouds, tree heads, smoke): -> (mask, brightness 0..1 in painterly steps)"""
    z = np.full(A.all.shape, -1.0, F); nx, ny = np.zeros_like(z), np.zeros_like(z)
    for x, y, r in discs:
        x0, x1 = int(max(0, (x - r) * A.k)), int(min(A.W, (x + r) * A.k + 1)); y0, y1 = int(max(0, (y - r) * A.k)), int(min(A.H, (y + r) * A.k + 1))
        if x0 >= x1 or y0 >= y1: continue
        q = (slice(y0, y1), slice(x0, x1)); dx, dy = (A.X[q] - x) / r, (A.Y[q] - y) / r; h = np.sqrt(np.clip(1 - dx * dx - dy * dy, 0, 1)); hz = np.where(h > 0, h * r - (y - 0) * .0, -1); on = hz > z[q]; z[q] = np.where(on, hz, z[q]); nx[q] = np.where(on, dx, nx[q]); ny[q] = np.where(on, dy, ny[q])
    m = np.clip(blur((z > 0).astype(F), .7 * A.k), 0, 1); b_ = max(1.2, np.median([d[2] for d in discs]) * .12) * A.k; s = blur(np.clip((nx * light[0] + ny * light[1]) * .55 + .5, 0, 1) * (z > 0), b_) / np.maximum(blur((z > 0).astype(F), b_), .05); w = A.noise(14, 5) - .5; s = s + w * .14; o = sum(st(s, (i + .5) / tones - .07, (i + .5) / tones + .07) for i in range(tones)) / tones; return m, o
def cumulus(A, cx, cy, w, h, seed=1, lit="#ffffff", mid=None, low="#8fa6d8", a=1.0, light=(-.5, -.75), flat=True):
    """a heaped cloud: towers that grow from a flat base, light on one side"""
    g = np.random.default_rng(seed); D = []; T = [(g.uniform(-.42, .42), g.uniform(.5, 1.0)) for _ in range(max(3, int(w / 90)))]
    for i in range(int(26 + w / 14)): t, k = T[g.integers(len(T))]; u = g.random() ** .8; x = t + g.normal() * .13 * (1.25 - u); y = u * k * (1 - (abs(t) * 1.5) ** 2 * .7); D.append((cx + x * w, cy - y * h, (w * .040 + h * .115 * (1.15 - u)) * g.uniform(.7, 1.25)))
    D += [(cx + x * w, cy - h * .02, w * .05 * (1.3 - abs(x) * 1.6)) for x in np.linspace(-.52, .52, 15)]; m, s = lumps(A, D, light); m = m * np.clip((cy + h * .05 - A.Y) / (h * .05), 0, 1) if flat else m; mid = mid or shift(rgb(lit) * .55 + rgb(low) * .45, .05); C = np.where((s < .5)[..., None], lerp(rgb(low), rgb(mid), (s * 2)[..., None]), lerp(rgb(mid), rgb(lit), (s * 2 - 1)[..., None])); base = np.clip((A.Y - (cy - h * .30)) / (h * .35), 0, 1)[..., None]; A.put(m, (C * (1 - base * .35) + rgb(low) * base * .35).astype(F), a); return A
def ridge(A, y0, amp, size, seed, rough=5):
    """the height line of a mountain chain, for every column"""
    x = np.arange(A.W, dtype=F) / A.k; q = np.zeros_like(x); s, a = size, 1.0
    for o in range(rough): q += (1 - 2 * np.abs(nz(x[None], np.full((1, A.W), seed * 37.0 + o * 11, F), s, seed + o)[0])) * a; s *= .48; a *= .50
    return (y0 - q * amp).astype(F)
def mountains(A, y0, amp, size, seed, lit, dark, haze, how=.4, snow=None, light=-1):
    """a chain with planes of light and shadow; the foot sinks into haze"""
    h = ridge(A, y0, amp, size, seed); d = A.Y - h[None]; m = np.clip(d * A.k + .5, 0, 1); q = np.zeros_like(m); s = size * .30
    for i in range(3): u = A.X + d * (.55 + .2 * i) * light * (1 if i % 2 else -.6); q += nz(u, d * .35 + seed * 50, s, seed + 20 + i, (.8, 2.2)) / (i + 1); s *= .5
    slope = np.gradient(blur(np.repeat(h[None], 3, 0), 6)[1]); q = q + np.clip(slope * light * 1.6, -.7, .7)[None]; t = st(q, -.05, .10); C = lerp(rgb(dark), rgb(lit), t[..., None])
    if snow is not None: line = amp * .75 + amp * .55 * nz(A.X, d * .5, size * .16, seed + 40); sn = st(line - d, 0, 5); C = lerp(C, lerp(rgb(snow) * np.array([.62, .72, .95]), rgb(snow), t[..., None]), sn[..., None])
    f = np.clip(how + np.clip(d / (amp * 4), 0, 1) * (1 - how) * .85, 0, 1)[..., None]; A.put(m, lerp(C, rgb(haze), f).astype(F)); return h
def pines(A, line, n, size, seed, color, haze="#ffffff", how=0.0, light=None):
    """a row of firs standing on a line of heights"""
    g = np.random.default_rng(seed); L = []; Q = []
    for i in range(n):
        x = g.uniform(-20, A.w + 20); s = size * g.uniform(.6, 1.25); y = float(np.interp(x, np.arange(A.W) / A.k, line)) + s * .10; k = 6; pts = [(x, y - s)]
        for j in range(1, k): w = s * .20 * (j / k) ** .85; yy = y - s + s * .86 * j / k; pts += [(x + w * g.uniform(.85, 1.1), yy + s * .03), (x + w * .50, yy - s * .005)]
        pts += [(x + s * .025, y - s * .12), (x + s * .025, y), (x - s * .025, y), (x - s * .025, y - s * .12)]
        for j in range(k - 1, 0, -1): w = s * .20 * (j / k) ** .85; yy = y - s + s * .86 * j / k; pts += [(x - w * .50, yy - s * .005), (x - w * g.uniform(.85, 1.1), yy + s * .03)]
        L.append(pts); Q.append([(a, b) if a < x else (x + (a - x) * .1, b) for a, b in pts])
    c = lerp(rgb(color), rgb(haze), how); m = A.mask(L) if len(L) > 1 else A.mask(L[0]); A.put(m, c.astype(F) * np.ones((*m.shape, 1), F))
    if light: A.put(A.mask(Q), light, .35 * (1 - how))
def grass(A, y, n, size, seed, colors, wind=.25):
    g = np.random.default_rng(seed); G = [[] for _ in colors]
    for i in range(n): x = g.uniform(-10, A.w + 10); s = size * g.uniform(.5, 1.3); yy = y + g.uniform(0, 14) + 6 * math.sin(x / 90); b = wind * s * g.uniform(.4, 1.5); w = s * .055; G[int(g.integers(len(colors)))].append([(x - w, yy + 30), (x + w, yy + 30), (x + b * .45 + w * .7, yy - s * .55), (x + b, yy - s), (x + b * .45 - w * .5, yy - s * .55)])
    for c, L in zip(colors, G): q = A.mask(L) if len(L) > 1 else None; None if q is None else A.put(q, c if isinstance(c, str) else np.broadcast_to(np.asarray(c, F), (*q.shape, 3)))
def shafts(A, x, y, color="#fff2c0", how=.35, n=9, seed=2, spread=1.0):
    """light that falls through from a point"""
    a = np.arctan2(A.Y - y, A.X - x); r = np.hypot(A.X - x, A.Y - y); q = nz(a * 60 * spread, r * .02, 7, seed); A.glow(st(q, .02, .5) * np.clip(1 - r / (A.w * .85), 0, 1) ** 1.4, color, how)
def stars(A, n=260, seed=3, top=.75, c="#ffffff"):
    g = np.random.default_rng(seed)
    for _ in range(n): x, y, q = g.uniform(0, A.w), A.h * top * g.random() ** 1.3, abs(g.normal(0, .8)) + .4; A.glow(A.light(x, y, q * 2.6, p=1.4), c, g.uniform(.4, 1))
    for _ in range(9): x, y, q = g.uniform(0, A.w), g.uniform(0, A.h * top * .8), g.uniform(5, 11); u, v = np.abs(A.X - x), np.abs(A.Y - y); A.glow(np.clip(1 - (np.sqrt(u / q) + np.sqrt(v / q)), 0, 1) * 2, c, .9)
def _valley(A, pal, seed=1, castle_=False, snow_=False):
    sky, sun, cl, far, near, green, dark = pal; w, h = A.w, A.h; hz = h * .60; A.put(A.all, sky); sx, sy = w * .72, h * .26; A.glow(A.light(sx, sy, w * .55, p=2.2), sun, .85); A.glow(A.disc(sx, sy, h * .045, soft=2), "#ffffff", 1); cumulus(A, w * .20, h * .43, w * .46, h * .36, seed + 1, cl[0], None, cl[1]); cumulus(A, w * .88, h * .46, w * .40, h * .24, seed + 2, cl[0], None, cl[1]); cumulus(A, w * .54, h * .20, w * .20, h * .08, seed + 3, cl[0], None, cl[1], .8); haze = lerp(rgb(sky[-1]), rgb(sun), .30)
    mountains(A, hz + h * .06, h * .25, w * .30, seed + 4, far[0], far[1], haze, .34, "#ffffff"); mountains(A, hz + h * .12, h * .15, w * .17, seed + 7, near[0], near[1], haze, .30, "#ffffff" if snow_ else None)
    if castle_: _castle(A, w * .56, hz + h * .10, h * .46, haze)
    l1 = ridge(A, hz + h * .13, h * .022, w * .25, seed + 9, 3); m = np.clip((A.Y - l1[None]) * A.k, 0, 1); A.put(m, [lerp(rgb(green[0]), haze, .30), rgb(green[1])]); pines(A, l1, 60, h * .070, seed + 10, dark, haze, .34, green[0]); x = A.X / w; ry = hz + h * .20
    l2 = ridge(A, hz + h * .22, h * .030, w * .34, seed + 12, 3); m = np.clip((A.Y - l2[None]) * A.k, 0, 1); A.put(m, [green[0], green[1]]); patch = st(nz(A.X, A.Y * 3.2, w * .10, seed + 13), .0, .25) * m; A.put(patch, green[0], .55); river = np.clip(1 - np.abs(A.X - (w * .52 + np.sin((A.Y - hz) / h * 9) * w * .07 * np.clip((A.Y - hz) / h * 3, 0, 1.4))) / (4 + np.clip(A.Y - l2.mean(), 0, 999) * .34), 0, 1); rm = st(river, .02, .14) * m; A.put(rm, [lerp(rgb(sky[1]), rgb("#ffffff"), .35), rgb(sky[0])]); A.glow(rm * st(nz(A.X, A.Y * 6, 30, 4), .2, .4), "#ffffff", .5); pines(A, l2 + h * .02, 26, h * .15, seed + 14, dark, haze, .12, green[0])
    l3 = ridge(A, h * .93, h * .035, w * .30, seed + 16, 3); m = np.clip((A.Y - l3[None]) * A.k, 0, 1); A.put(m, [shift(green[1], -.10), dark]); shafts(A, sx, sy, sun, .30, seed=seed); pines(A, l3 + h * .01, 7, h * .42, seed + 17, shift(dark, -.35)); grass(A, h * .97, 420, h * .085, seed + 18, [shift(green[1], -.25), green[1], shift(green[0], -.05)]); g = np.random.default_rng(seed)
    for _ in range(40): px, py, q = g.uniform(0, w), g.uniform(h * .90, h * .99), g.uniform(2, 5); A.put(A.disc(px, py, q), ["#ffffff", "#ffd84a", "#ff8fb0"][g.integers(3)])
    for i in range(7): bx, by, q = w * .40 + i * 17 + g.uniform(-6, 6), h * .30 - i * 5 + g.uniform(-9, 9), g.uniform(5, 9); A.put(A.line([(bx - q, by - q * .45), (bx - q * .4, by - q * .55), (bx, by), (bx + q * .4, by - q * .55), (bx + q, by - q * .45)], 1.7), dark, .8)
    A.dark(np.clip(np.hypot((A.X - w / 2) / (w * .62), (A.Y - h * .48) / (h * .66)) - .72, 0, 1) * 1.3, .55, dark); return A
def _castle(A, x, y, s, haze, wall="#d9cbb8", roof="#4a5fa8", lit=True):
    c = lambda v, t=.28: lerp(rgb(v), haze, t).astype(F)
    def tower(cx, w, h, r): q = [(cx - w / 2, y), (cx - w / 2, y - h), (cx + w / 2, y - h), (cx + w / 2, y)]; A.put(A.mask(q), c(wall)); A.put(A.mask([(cx + w * .1, y), (cx + w * .1, y - h), (cx + w / 2, y - h), (cx + w / 2, y)]), c(shift(wall, -.32, -.3)), .8); A.put(A.mask([(cx - w * .62, y - h + w * .10), (cx - w * .62, y - h - w * .14), (cx + w * .62, y - h - w * .14), (cx + w * .62, y - h + w * .10)]), c(shift(wall, -.12))); A.put(A.mask([(cx - w * .72, y - h - w * .10), (cx, y - h - r), (cx + w * .72, y - h - w * .10)]), c(roof)); A.put(A.mask([(cx + w * .05, y - h - w * .10), (cx, y - h - r), (cx + w * .72, y - h - w * .10)]), c(shift(roof, -.35)), .8); A.put(A.mask([(cx, y - h - r - w * .35), (cx + w * .5, y - h - r - w * .22), (cx, y - h - r - w * .08)]), "#e2483f"); [A.glow(A.disc(cx - w * .12, y - h * f, w * .075, w * .15), "#ffd27a", 1) for f in (.45, .72) if lit]
    A.put(A.mask([(x - s * .46, y), (x - s * .46, y - s * .26), (x + s * .46, y - s * .26), (x + s * .46, y)]), c(shift(wall, -.10))); [A.put(A.mask([(x + i * s * .052 - s * .015, y - s * .255), (x + i * s * .052 - s * .015, y - s * .285), (x + i * s * .052 + s * .015, y - s * .285), (x + i * s * .052 + s * .015, y - s * .255)]), c(shift(wall, -.10))) for i in range(-8, 9)]
    for dx, w, h, r in ((-.40, .11, .42, .20), (.40, .11, .40, .20), (-.20, .10, .60, .22), (.22, .10, .55, .22), (.0, .15, .78, .30), (.12, .06, .88, .16), (-.10, .055, .70, .14)): tower(x + dx * s, w * s, h * s, r * s)
def _city(A, seed=1):
    w, h = A.w, A.h; A.put(A.all, ["#0a0822", "#2a1050", "#8a1f6e", "#ff5a7a"]); A.glow(A.light(w * .5, h * .60, w * .62, h * .5, 1.6), "#ff6aa8", .75); sm_ = A.disc(w * .5, h * .40, h * .20, soft=1.5); A.put(sm_, ["#fff0a8", "#ff9a5a", "#ff3f8a"]); [A.put(sm_ * (np.abs(A.Y - (h * .40 + i * h * .030)) < h * .0032 * (i + 1.5)), "#8a1f6e", 1) for i in range(0, 7)]; g = np.random.default_rng(seed); hz = h * .66
    for lay, (n, hmin, hmax, c, win) in enumerate(((46, .10, .34, "#4a1a66", .25), (30, .14, .46, "#2a1248", .5), (18, .18, .64, "#140a28", 1.0))):
        X0 = np.linspace(-.05, 1.05, n) * w
        for i, x in enumerate(X0):
            if lay == 2 and abs(x - w / 2) < w * .17: continue
            bw = w / n * g.uniform(.8, 1.5); bh = h * (hmin + (hmax - hmin) * g.random() ** 1.6) * (1 if lay < 2 else .6 + .8 * abs(x / w - .5)); q = [(x - bw / 2, hz + 5), (x - bw / 2, hz - bh), (x + bw / 2, hz - bh), (x + bw / 2, hz + 5)]; m = A.mask(q); A.put(m, [shift(c, .12), c]); A.put(A.mask([(x - bw / 2, hz), (x - bw / 2, hz - bh), (x - bw / 2 + 2 + lay, hz - bh), (x - bw / 2 + 2 + lay, hz)]), "#ff5aa0" if x < w / 2 else "#4ad8ff", .55); s = (4.5, 6.5, 9)[lay]; u, v = np.floor((A.X - x) / s), np.floor((A.Y - hz) / (s * 1.4)); on = (np.sin(u * 12.99 + v * 78.2 + i * 3.1) * 43758.5 % 1 > .66) & (((A.X - x) / s) % 1 > .32) & (((A.Y - hz) / (s * 1.4)) % 1 > .40); A.put(m * on, ["#ffd98a", "#7ae8ff", "#ff9ad0"][i % 3], win * .85)
            if lay == 2 and g.random() < .75: c2 = ["#ff2f8a", "#2de8ff", "#ffd23a", "#8aff5a"][g.integers(4)]; sw, sh = bw * g.uniform(.24, .5), bh * g.uniform(.25, .5); sx, sy = x + (bw * .30 if x < w / 2 else -bw * .30), hz - bh * .62; r = A.mask([(sx - sw / 2, sy - sh / 2), (sx + sw / 2, sy - sh / 2), (sx + sw / 2, sy + sh / 2), (sx - sw / 2, sy + sh / 2)]); A.glow(blur(r, 14 * A.k), c2, .9); A.put(r, "#12081e"); A.put(np.clip(r - blur(r, 1.4 * A.k) * 1.0, 0, 1) * 2.4, c2); [A.put(A.mask([(sx - sw * .28, sy - sh * .36 + j * sh * .20), (sx + sw * g.uniform(-.05, .30), sy - sh * .36 + j * sh * .20), (sx + sw * .2, sy - sh * .28 + j * sh * .20), (sx - sw * .28, sy - sh * .28 + j * sh * .20)]), c2) for j in range(4)]
    k = int(hz * A.k); road = A.A[k - 1:: -1][: A.H - k]; road = np.vstack([road, np.repeat(road[-1:], max(0, A.H - k - len(road)), 0)]); Y = np.arange(A.H - k); sh = (np.sin(Y[:, None] * .35 + np.arange(A.W)[None] * .008) * (2 + Y[:, None] * .05)).astype(int); ref = road[Y[:, None], np.clip(np.arange(A.W)[None] + sh, 0, A.W - 1), :3]; ref = np.stack([blur(ref[..., i], 2.2 * A.k) for i in range(3)], 2); A.A[k:, :, :3] = ref * .62 + rgb("#0c0818").astype(F) * .38; f = np.clip((A.Y - hz) / (h - hz), 0, 1); m = (A.Y > hz)
    for i in range(-6, 7): A.glow(A.line([(w / 2 + i * w * .035, hz), (w / 2 + i * w * .30, h + 10)], 1.6) * m, "#ff5ac0", .55)
    for i in range(8): A.glow(A.line([(0, hz + (h - hz) * (i / 8) ** 2), (w, hz + (h - hz) * (i / 8) ** 2)], 1.4), "#2de8ff", .40)
    for _ in range(300): x, y, q = g.uniform(0, w), g.uniform(0, h), g.uniform(10, 34); A.glow(A.line([(x, y), (x - q * .16, y + q)], .9) if q > 26 else A.light(x, y, 2, q * .6, 1.2), "#cfe8ff", .30)
    A.dark(np.clip(np.hypot((A.X - w / 2) / (w * .6), (A.Y - h * .5) / (h * .64)) - .7, 0, 1) * 1.4, .6); return A
def _forest(A, seed=1, c=("#0a2a3a", "#1f6a6a", "#7ae0b8"), glow_="#a8ffd8"):
    w, h = A.w, A.h; A.put(A.all, [c[1], c[2], c[1]]); A.glow(A.light(w * .52, h * .36, w * .42, h * .55, 1.5), glow_, .95); g = np.random.default_rng(seed)
    for lay in range(4):
        t = lay / 3; col = lerp(rgb(c[2]), rgb(c[0]), .25 + .75 * t); n = (22, 14, 9, 5)[lay]
        for i in range(n):
            x = g.uniform(-.03, 1.03) * w
            if lay > 1 and abs(x - w * .5) < w * (.10 + .08 * lay): x += math.copysign(w * .20, x - w * .5)
            r = (6, 13, 26, 56)[lay] * g.uniform(.7, 1.3) * w / 1280; ln = g.normal(0, r * .5); gy = h * (.66 + .09 * lay); pts = [(x - r * 1.9, gy + r * .4), (x - r * .75, gy - r * 1.6), (x - r * .55 + ln, -10), (x + r * .55 + ln, -10), (x + r * .75, gy - r * 1.6), (x + r * 2.0, gy + r * .4)]; m = A.mask(P.sm(pts, n=4)); A.put(m, col.astype(F) * np.ones((*m.shape, 1), F)); A.glow(m * np.clip(1 - np.abs(A.X - (x + math.copysign(r * .55, w * .52 - x) + ln * (1 - A.Y / gy))) / (r * .35), 0, 1), glow_, .40 * (1 - t * .45))
            if lay == 3: tx = nz(A.X, A.Y, 9, 6, (1, 7)); A.dark(m * st(tx, .1, .4), .5)
        ln2 = ridge(A, h * (.67 + .09 * lay), h * .02, w * .2, seed + lay * 5, 4); m = np.clip((A.Y - ln2[None]) * A.k, 0, 1); A.put(m, col.astype(F) * np.ones((*m.shape, 1), F) * .92); D = [(x_ * w, h * (.02 + .16 * abs(x_ - .5) ** 1.3 * (1 + lay * .5)) * g.uniform(.2, 1.25), g.uniform(.012, .034) * w * (.7 + .3 * lay)) for x_ in g.uniform(-.02, 1.02, 90)]; q, s = lumps(A, D, (0, 1)); A.put(q, lerp(col * .85, rgb(glow_) * .6 + col * .4, s[..., None] * .55).astype(F)); shafts(A, w * .56, -h * .25, glow_, .16, seed=seed + lay)
    for _ in range(9): x = g.choice([g.uniform(.03, .28), g.uniform(.72, .97)]) * w; y = h * g.uniform(.80, .95); s = g.uniform(14, 40); A.put(A.mask(P.sm([(x - s * .14, y), (x - s * .08, y - s * .8), (x + s * .08, y - s * .8), (x + s * .14, y)], n=4)), "#d9fff0"); q = A.mask(P.sm([(x - s * .6, y - s * .7), (x - s * .4, y - s * 1.15), (x, y - s * 1.35), (x + s * .4, y - s * 1.15), (x + s * .6, y - s * .7), (x, y - s * .62)], n=5)); A.glow(A.light(x, y - s * .9, s * 2.8, p=2), "#5affd8", .8); A.puff(q, ["#8affea", "#1fa0b0"], s * .12, 1, .6)
    grass(A, h * .985, 360, h * .10, seed + 9, [c[0], shift(c[1], -.35), shift(c[1], -.12)])
    for _ in range(70): x, y, q = g.uniform(0, w), g.uniform(h * .2, h), abs(g.normal(0, 2)) + 1.2; A.glow(A.light(x, y, q * 3.4, p=1.8), "#e8ffb0", 1)
    A.dark(np.clip(np.hypot((A.X - w / 2) / (w * .56), (A.Y - h * .46) / (h * .62)) - .62, 0, 1) * 1.6, .72, c[0]); return A
def _lava(A, seed=1):
    w, h = A.w, A.h; A.put(A.all, ["#160612", "#3a0a1c", "#a8201a", "#ff7a2a"]); hz = h * .62; A.glow(A.light(w * .5, hz, w * .6, h * .45, 1.5), "#ffae4a", .8); [cumulus(A, x * w, y * h, k * w, .30 * h, seed + i, "#b0382a", "#54182a", "#1c0a18", 1, (.0, .9), False) for i, (x, y, k) in enumerate(((.10, .22, .52), (.88, .20, .55), (.46, .08, .60)))]; mountains(A, hz + h * .03, h * .20, w * .24, seed + 4, "#7a2420", "#2c0d1a", "#ff8a3a", .28, None, 1); v = w * .5; t_ = np.linspace(0, 1, 14); cw = .050 + .27 * t_ ** 1.9 + .012 * np.sin(t_ * 19); cone_ = [(v - w * a_, hz + 14 - h * .32 * (1 - b_)) for a_, b_ in zip(cw, t_)] + [(v + w * a_, hz + 14 - h * .32 * (1 - b_)) for a_, b_ in zip(cw[::-1] * 1.05, t_[::-1])]; m = A.mask(cone_); A.put(m, ["#5a1c26", "#200a16"]); tx = nz(A.X + (A.Y - hz) * np.sign(A.X - v) * .8, A.Y * .5, 34, 9, (.8, 2)); A.put(m * st(tx, .05, .12), "#7a2c2c", .75); A.dark(m * st(A.X - v, 0, w * .10), .35, "#0c0410"); A.glow(A.light(v, hz - h * .32, w * .16, h * .26, 1.6), "#ffb04a", 1); g = np.random.default_rng(seed)
    for i in range(7): x = v + g.uniform(-.04, .04) * w; pts = [(x, hz - h * .30)]; [pts.append((pts[-1][0] + (pts[-1][0] - v) * .22 + g.normal(0, 9), pts[-1][1] + h * .05)) for _ in range(7)]; q = A.line(pts, 5) * m; A.glow(blur(q, 6 * A.k) * 2, "#ff5a1a", .9); A.put(q, "#ffd27a")
    m = (A.Y > hz).astype(F); A.put(m, ["#ff9a3a", "#d8380f", "#7a120c"]); dd = np.clip((A.Y - hz) / (h - hz), .02, 1); q = nz((A.X - v) / (.35 + dd), 160 * np.log(dd * 40 + 1), 46, 5, (1.5, .8)); A.put(m * st(q, .02, .10), ["#5a1a18", "#26090f"], .95); A.glow(m * np.clip(1 - np.abs(q - .02) / .10, 0, 1), "#fff0a0", .95)
    for s in (-1, 1): L = [(v + s * w * .56, h + 20), (v + s * w * .56, h * .50), (v + s * w * .47, h * .56), (v + s * w * .43, h * .68), (v + s * w * .34, h * .76), (v + s * w * .29, h * .88), (v + s * w * .20, h + 20)]; q = A.mask(L); A.put(q, ["#3a1420", "#12060e"]); t = nz(A.X, A.Y, 46, 7 + s, (1, 1.8)); A.put(q * st(t, .12, .16), "#5a1f24", .8); A.glow(np.clip(blur(q, 5 * A.k) * (1 - q) * 3, 0, 1) * m, "#ffd27a", .8); A.glow(np.clip(q - blur(q, 3 * A.k), 0, 1) * 1.6, "#ff7a2a", .9)
    for _ in range(170): x, y, q = g.uniform(0, w), g.uniform(0, h), abs(g.normal(0, 1.7)) + .8; A.glow(A.light(x, y, q * 3.2, p=1.6), "#ffb04a", 1)
    A.dark(np.clip(np.hypot((A.X - w / 2) / (w * .60), (A.Y - h * .52) / (h * .64)) - .68, 0, 1) * 1.5, .65, "#1a0410"); return A
def _ocean(A, seed=1, night=False):
    w, h = A.w, A.h; sky = ["#2a8fe8", "#7ac8ff", "#e8f6ff"] if not night else ["#0a1238", "#1f3a7a", "#4a7ab8"]; A.put(A.all, sky); hz = h * .56; A.glow(A.light(w * .30, h * .22, w * .5, p=2), "#fff6d0", .8); A.glow(A.disc(w * .30, h * .22, h * .05, soft=2), "#ffffff", 1); lo = "#8ab0e0" if not night else "#2a4484"; [cumulus(A, x * w, hz + 4, k * w, y * h, seed + i, "#ffffff" if not night else "#a8c0f0", None, lo) for i, (x, y, k) in enumerate(((.78, .46, .48), (.08, .26, .36), (.44, .16, .30)))]; m = (A.Y > hz).astype(F); d = np.clip((A.Y - hz) / (h - hz), 0, 1); A.put(m, ["#4ab8e0", "#1a7ac0", "#0f4a90"] if not night else ["#2a5a9a", "#12306a", "#081a40"]); q = nz(A.X, np.clip(A.Y - hz, 0, None) ** .72 * 9, 90, seed + 3, (1.6, .6)); A.put(m * st(q, .10, .16), "#8ae0f0", .55); A.put(m * st(-q, .16, .22), "#0c3f80", .50); sp = nz(A.X, np.clip(A.Y - hz, 0, None) ** .7 * 14, 34, seed + 6, (2.4, .5)); A.glow(m * st(sp, .30, .36) * np.clip(1 - np.abs(A.X - w * .30) / (w * (.06 + .22 * d)), 0, 1), "#ffffff", .95)
    for x, s in ((.80, .16), (.94, .10)): D = [(x * w + dx * s * w, hz + 8 - dy * s * w, r * s * w) for dx, dy, r in ((-.3, .05, .30), (.0, .16, .36), (.3, .06, .30), (.12, .40, .20), (-.1, .32, .22))]; q, t = lumps(A, D); q = q * (A.Y < hz + 6); A.put(q, lerp(rgb("#2f7a5a"), rgb("#9ad86a"), t[..., None]).astype(F)); A.put(A.mask([(x * w - s * w * .75, hz + 9), (x * w - s * w * .5, hz - 2), (x * w + s * w * .5, hz - 2), (x * w + s * w * .75, hz + 9)]), "#ffe9b0")
    for i in range(3): y = h * (.80 + .085 * i); ln = y + 10 * np.sin(np.arange(A.W) / A.k / (120 - 20 * i) + i * 2) + 5 * np.sin(np.arange(A.W) / A.k / 37 + i); q = np.clip((A.Y - ln[None]) * A.k, 0, 1); A.put(q, [["#2a9ad0", "#1a78b8"], ["#1f88c4", "#14609e"], ["#166aa8", "#0c3f78"]][i]); foam = np.clip(1 - np.abs(A.Y - ln[None] - 3) / (4 + 2 * i), 0, 1); A.put(foam, "#ffffff", .95); f2 = st(nz(A.X, A.Y - ln[None], 16, 9 + i, (1.6, .8)), .18, .26) * np.clip(1 - (A.Y - ln[None]) / (26 + 12 * i), 0, 1) * q; A.put(f2, "#e8fbff", .8)
    g = np.random.default_rng(seed); [A.put(A.line([(bx - q, by - q * .45), (bx - q * .4, by - q * .55), (bx, by), (bx + q * .4, by - q * .55), (bx + q, by - q * .45)], 2.2), "#ffffff" if night else "#27507a", .9) for bx, by, q in [(w * g.uniform(.45, .72), h * g.uniform(.16, .36), g.uniform(7, 15)) for _ in range(6)]]; return A
def _space(A, seed=1):
    w, h = A.w, A.h; A.put(A.all, ["#0a0620", "#1a0f48", "#2a1458"]); n1, n2 = nz(A.X, A.Y, w * .28, seed, (1.4, 1)), nz(A.X, A.Y, w * .20, seed + 4, (1.2, 1)); f = nz(A.X, A.Y, w * .05, seed + 7); A.glow(st(n1 + f * .5, .05, .85), "#6a34e0", .55); A.glow(st(n2 + f * .6, .20, .95), "#ff4fa8", .50); A.glow(st(-n1 + f * .6, .25, .95), "#2ac8ff", .42); A.dark(st(-n2 + f * .4, .15, .7), .55, "#06041a"); stars(A, 420, seed, 1.0); g = np.random.default_rng(seed)
    def planet(x, y, r, c, ring=None, bands=0):
        def rg(front):
            q = np.hypot((A.X - x) * .96 + (A.Y - y) * .28, ((A.Y - y) * .96 - (A.X - x) * .28) * 3.4) / r; m = st(q, 1.30, 1.33) * (1 - st(q, 2.02, 2.06)) * (.55 + .45 * np.sin(q * 38)); side = ((A.Y - y) * .96 - (A.X - x) * .28) > 0; A.put(m * (side if front else ~side), ring, .85)
        A.glow(A.light(x, y, r * 1.7, p=2.4), c[0], .5); rg(False) if ring else None; m = A.disc(x, y, r); dx, dy = (A.X - x) / r, (A.Y - y) / r; z = np.sqrt(np.clip(1 - dx * dx - dy * dy, 0, 1)); s = np.clip(-dx * .62 - dy * .50 + z * .60, 0, 1); t = .5 + .5 * np.sin((dy + .22 * dx) * bands + nz(A.X, A.Y, r * .5, 3) * 2.4) if bands else st(nz(A.X, A.Y, r * .42, int(x) % 9), -.1, .25); C = lerp(rgb(c[0]), rgb(c[1]), t[..., None]); C = C * (.12 + .95 * st(s, .05, .75)[..., None]); C = C + (st(1 - z, .55, 1) * st(s, .2, .8))[..., None] * rgb(c[0]) * .6; A.put(m, C.clip(0, 1).astype(F)); rg(True) if ring else None
    planet(w * .76, h * .34, h * .26, ("#ffb86a", "#e0603a"), "#ffe0b0", 15); planet(w * .17, h * .70, h * .13, ("#6ae0ff", "#2f7fd8")); planet(w * .42, h * .16, h * .045, ("#d8d0e8", "#8a80a8")); planet(w * .55, h * 1.60, h * .86, ("#7a5ae0", "#4a2fa8"))
    for _ in range(3): x, y = g.uniform(.1, .6) * w, g.uniform(.05, .35) * h; q = np.clip(1 - np.abs((A.Y - y) + (A.X - x) * .45) / 2.2, 0, 1) * np.clip((A.X - x) / 160, 0, 1) * (A.X - x < 160); A.glow(q, "#ffffff", .9)
    return A
PAL = dict(valley=(["#1f7fe0", "#63b8f5", "#d8f0ff"], "#fff4c8", ("#ffffff", "#8fb0e4"), ("#9db4dc", "#5f7cb4"), ("#7fa08c", "#456a78"), ("#8ed04a", "#3f8f3a"), "#1f4a3a"), dusk=(["#2f2a78", "#a04a98", "#ff8f6a", "#ffd08a"], "#ffd27a", ("#ffe0b8", "#8a4a90"), ("#b06a90", "#5a3a7a"), ("#8a4a70", "#3f2a5a"), ("#b0803f", "#5a3f4a"), "#2a1838"), snow=(["#6a9ad8", "#b0d4f4", "#f0f8ff"], "#ffffff", ("#ffffff", "#a8bfe4"), ("#c8d8f0", "#8098c8"), ("#b8ccec", "#6f88b8"), ("#f4f9ff", "#b8cdea"), "#2f4a6a"))
WORLDS = dict(valley=lambda A, s: _valley(A, PAL["valley"], s), dusk=lambda A, s: _valley(A, PAL["dusk"], s), snow=lambda A, s: _valley(A, PAL["snow"], s, snow_=True), castle=lambda A, s: _valley(A, PAL["dusk"], s, True), kingdom=lambda A, s: _valley(A, PAL["valley"], s, True), city=_city, forest=_forest, haunted=lambda A, s: _forest(A, s, ("#0a0e1c", "#27304e", "#7a86b8"), "#b8c4ff"), lava=_lava, ocean=_ocean, space=_space)
@_keep
def world(kind="valley", w=1280, h=720, seed=1, k=1.25): return WORLDS[kind](Art(w, h, k), seed).image()

# ================================================================ finished key art
MOOD = dict(valley=("#ffffff", "#ffe27a"), dusk=("#ffd9a0", "#ff9a4a"), castle=("#ffd9a0", "#ffb84a"), kingdom=("#ffffff", "#ffe27a"), snow=("#ffffff", "#bfe8ff"), city=("#ff7ad0", "#2de8ff"), forest=("#c8ffe8", "#7affd0"), haunted=("#d0d8ff", "#9aa8ff"), lava=("#ffd08a", "#ff6a1f"), ocean=("#ffffff", "#8ae8ff"), space=("#c8a8ff", "#ff7ad8"))
def _front(A, mood, seed=1):
    """sparks and soft lights in front of everything"""
    g = np.random.default_rng(seed)
    for _ in range(110): x, y, q = g.uniform(0, A.w), g.uniform(0, A.h), abs(g.normal(0, 2.0)) + .9; A.glow(A.light(x, y, q * 3.2, p=1.6), mood[1], .95)
    for _ in range(9): x, y, q = g.uniform(0, A.w), g.uniform(A.h * .3, A.h), g.uniform(26, 80); A.glow(A.disc(x, y, q, soft=q * .35) * .10, mood[1], 1)
@_keep
def splash(name="BLADE RUSH", hero="ronin", scene="lava", w=1920, h=1080, foe=None, style="comic", bend=None, seed=1, side=1):
    """key art for a game: painted world, a drawn hero in front, an enemy behind, light, sparks, the name. side: 1 hero on the right, -1 on the left. style, bend: the lettering (letters.py)"""
    k = .75; W, H = w * k / k, h; mood = MOOD[scene]; bg = world(scene, 1280, 720, seed, w / 1280); A = Art(1280, 720, w / 1280); B = np.asarray(bg.resize((A.W, A.H)).filter(ImageFilter.GaussianBlur(w / 900)), F) / 255; A.A[:] = B; hx = 640 + side * 235
    a = np.arctan2(A.Y - 390, A.X - hx); r = np.hypot(A.X - hx, A.Y - 390); A.glow(A.light(hx, 380, 520, 460, 1.7), mood[0], .75); g = np.random.default_rng(seed); n = 84; u = (a / 6.2832 + .5) * n; i = np.clip(u.astype(int), 0, n - 1); q = np.clip((g.uniform(.1, .8, n)[i] * .5 - np.abs(u - i - .5)) * r * .07, 0, 1) * np.clip((r - g.uniform(260, 430, n)[i]) / 200, 0, 1); A.glow(q * (g.random(n)[i] < .5), "#ffffff", .40); A.dark(q * (g.random(n)[i] > .72), .35)
    if foe: im = item_cel(foe, 900, yaw=-28 * side, pitch=2, ink="#12081a", rim=mood[1], rim_side=-side); f = np.asarray(im, F) / 255; f[..., :3] = lerp(f[..., :3], rgb(mood[1]).astype(F) * .5, .35); A.paste(Image.fromarray((f * 255).astype(np.uint8), "RGBA"), hx + side * 150, 268, 760, 0, .97)
    im = hero_cel(hero, 1500, rim=mood[0], rim_side=side) if hero in art.HEROES else item_cel(hero, 1400, yaw=34 * -side, pitch=4, rim=mood[0], rim_side=side); im = im.transpose(Image.FLIP_LEFT_RIGHT) if side < 0 and hero in art.HEROES else im; sh = P.shape_of(im, "#0c0614", .55); A.paste(sh.filter(ImageFilter.GaussianBlur(16)), hx - side * 40 + 14, 420, 860); A.paste(im, hx - side * 40, 400, 860); A.dark(np.clip((A.Y - 560) / 200, 0, 1), .55, "#120818"); _front(A, mood, seed + 3)
    import letters
    parts = name.split(" ") if not isinstance(name, (list, tuple)) else list(name); parts = parts if len(parts) < 3 else [" ".join(parts[:len(parts) // 2]), " ".join(parts[len(parts) // 2:])]; im = letters.title(parts, style, 300, **({"bend": bend} if bend else {})); lw = min(590, 400 * im.width / im.height); A.drop(np.asarray(_canvas(A, im, 640 - side * 318, 345, lw).getchannel("A"), F) / 255, 0, 12, 18, .5); A.paste(im, 640 - side * 318, 345, lw)
    return A.image().convert("RGB").resize((w, h), Image.LANCZOS)
def V_(c, l): from ui import hexa; return hexa(shift(c, l))
def _canvas(A, im, x, y, w): B = Art(A.w, A.h, A.k); B.paste(im, x, y, w); return B.image()
@_keep
def icon_(hero="ronin", scene="lava", size=512, seed=1, yaw=None):
    """the square picture on the game's page: one face, huge, readable at 60 pixels"""
    A = Art(512, 512, size / 512 * 1.0); mood = MOOD[scene]; bg = world(scene, 1280, 720, seed).convert("RGB").resize((round(720 * 1.78), 720)); c = bg.crop((280, 0, 1000, 720)).resize((A.W, A.H)).filter(ImageFilter.GaussianBlur(size / 170)); A.A[..., :3] = np.asarray(c, F) / 255; A.A[..., 3] = 1; A.glow(A.light(256, 230, 300, p=1.5), mood[0], .85); a = np.arctan2(A.Y - 250, A.X - 256); A.glow(np.clip(np.sin(a * 12) * 5, 0, 1) * np.clip(np.hypot(A.X - 256, A.Y - 250) / 300, 0, 1), mood[1], .35)
    if hero in art.HEROES: im = hero_cel(hero, 1400, True, rim=mood[0], line=1.5, pitch=4, fit=1.0, **({"yaw": yaw} if yaw is not None else {})); im = im.crop(im.getbbox()); a_ = np.asarray(im.getchannel("A"), F); top = a_[: int(im.height * .22)].sum(0); cx = float(np.average(np.arange(im.width), weights=top + 1e-6)) / im.width; w = 880; A.paste(im, 256 + (.5 - cx) * w, 26 + w * im.height / im.width / 2, w)
    else: im = item_cel(hero, 1100, yaw=24 if yaw is None else yaw, pitch=6, line=1.5, rim=mood[0]); im = im.crop(im.getbbox()); w = min(470, 470 * im.width / im.height); A.paste(im, 256, 268, w)
    _front(A, mood, seed); e = np.clip(np.maximum(np.abs(A.X - 256), np.abs(A.Y - 256)) - 236, 0, 20) / 20; A.dark(e, .45, "#120818"); return A.image().convert("RGB")
