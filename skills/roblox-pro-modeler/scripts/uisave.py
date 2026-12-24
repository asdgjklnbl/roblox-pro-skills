"""Turns a Screen into files: .rbxui for UiKit.luau (Roblox Studio) and one .html page (web). Shapes Roblox can draw itself stay real, editable objects (Frame, UICorner, UIStroke, UIGradient, UIShadow);
only cut, leaning, textured or decorated pieces and icons become pictures. native=True keeps everything real (no pictures but icons), for games that must not use the Allow Mesh / Image APIs setting."""
import base64, hashlib, html, io, json, math, os, struct
import numpy as np
from PIL import Image
import icons, ui, uipaint as U
from export import squeeze
from paint import rgb, shift
from uistyle import hexa

_KEEP = dict(name="n", act="act", press="press", main="main", enter="enter", idle="idle", wait="wait", window="window", back="back", bar="bar", flip="flip", slide="slide", toggle="toggle", knob="knob", keycap="keycap", count="count", type="type", list="list", small="small", part="part", turn="turn", touch="touch", touch_only="to", pc="pc", clip="clip", full="full", sweep="sweep", quiet="quiet", chosen="chosen", feel="feel", tall="tall")
_stops = lambda c: [[round(t, 3), hexa(q)] for t, q in U.stops(c)]
def simple(b, native=False): return b.get("shape", "round") in ("round", "plain", "circle") and (native or not (b.get("tex") or b.get("orn") or b.get("lw2"))) or native
def real(b, w, h, native=False):
    """a box in words Roblox and CSS know"""
    sh = b.get("shape", "round"); m = min(w, h); r = m / 2 if sh == "circle" else 0 if sh == "plain" else b.get("r", 0) if sh == "round" else min(b.get("r", 0) * .5, 12); o = dict(r=round(min(r, m / 2), 2))
    if sh == "circle": o["circle"] = True
    if b.get("corners"): o["corners"] = [round(q, 1) for q in b["corners"]]
    if b.get("fill") is not None: o.update(f=_stops(b["fill"]), ang=b.get("ang", 90), al=round(b.get("alpha", 1), 3)); b.get("fade") and o.update(fade=[b["fade"][0], *b["fade"][1:]])
    if b.get("lw"): o["line"] = [_stops(b["line"]), b["lw"], b.get("la", 1)]
    if b.get("ow"): o["outer"] = [_stops(b["outer"]), b["ow"]]
    if b.get("lip"): o["lip"] = [b["lip"], hexa(b.get("lipc", "#000000"))]
    if b.get("gloss"): o["gloss"] = b["gloss"]
    for q in ("shadow", "glow", "inner"):
        if b.get(q): v = list(b[q]); i = 3 if q == "shadow" else 1; v[i] = hexa(v[i]); o[q] = v
    return o
class Book:
    """pictures, each kept once"""
    def __init__(s, web): s.web, s.pics, s.big, s.at = web, {}, bytearray(), 0
    def put(s, im, lossy=False):
        A = np.asarray(im.convert("RGBA")).copy(); A[A[..., 3] == 0] = 0; key = hashlib.md5(A.tobytes()).hexdigest()[:10]
        if key not in s.pics:
            if s.web: f = io.BytesIO(); Image.fromarray(A[..., :3] if lossy else A).save(f, "WEBP", quality=84 if lossy else 90, method=4); s.pics[key] = "data:image/webp;base64," + base64.b64encode(f.getvalue()).decode()
            else: s.pics[key] = [A.shape[1], A.shape[0], len(s.big)]; s.big += A.tobytes()
        return key
    def tiles(s, im, x, y, w, h, top=1024):
        """a picture laid over the place x y w h, cut where it is larger than one picture may be"""
        W, H = im.size; nx, ny = (1, 1) if s.web else (math.ceil(W / top), math.ceil(H / top)); o = []
        for j in range(ny):
            for i in range(nx): a, b, c, d = i * W // nx, j * H // ny, (i + 1) * W // nx, (j + 1) * H // ny; o.append([s.put(im.crop((a, b, c, d))), *(round(v, 2) for v in (x + w * a / W, y + h * b / H, w * (c - a) / W, h * (d - b) / H))])
        return o
def nodes(roots, book, native=False, sharp=1.5):
    def one(n):
        if native and n.get("alt") is not None: n = n["alt"]                                          # drawn words become text again
        o = dict(k=n["kind"], w=round(n["w"], 2), h=round(n["h"], 2), x=round(n["x"], 2), y=round(n["y"], 2), a=n["at"]); o.update({b: n[a] for a, b in _KEEP.items() if n.get(a) is not None and n.get(a) is not False or a in ("toggle", "sweep", "bar") and n.get(a) is not None})
        kd = n["kind"]; w, h = n["w"], n["h"]
        if kd == "box":
            b = n["box"]
            if n.get("back") or simple(b, native): o["b"] = real(b, w, h, native)
            else: q = sharp if max(w, h) < 640 else min(sharp, 1.3); im = U.box(dict(b, w=w, h=h), q); p = U.pad_of(b); o["p"] = book.tiles(im, -p, -p, im.width / q, im.height / q)
            if n.get("sweep") is not None and not simple(b, native): m = U.box(dict(shape=b.get("shape", "round"), r=b.get("r", 0), fill="#ffffff", w=w, h=h, seed=b.get("seed", 0)), 1); o["m"] = book.tiles(m, -3, -3, m.width, m.height)
        elif kd == "text":
            f = U.FONTS[n["font"]]; o.update(s=n["text"], size=n["size"], font=[f[0], f[1]], web=[f[3], f[4], round(1 if n["font"] not in U.FONTS else U.em(n["font"]), 4)], c=_stops(n["color"]), al=n.get("al", "l"), va=n.get("va", "c"))
            if n.get("wrap"): o["wrap"] = True
            if n.get("sw"): o["st"] = [hexa(n["stroke"]), n["sw"]]
        elif kd == "icon":
            z = min(256, max(48, round(w * 2))); o["p"] = book.tiles(icons.draw(n["icon"], z, n["color"], n["style"], n["edge"], .13 if w < 150 else .07), 0, 0, w, h)
            if n["icon"] == "robux": o["robux"] = n["color"] if isinstance(n["color"], str) and n["color"].startswith("#") else "#ffffff"
        elif kd == "rays": o["p"] = book.tiles(U.rays(w, min(1, 512 / w), n["color"], 14, n["how"]), 0, 0, w, h)
        elif kd == "pic" and n.get("back"):                                            # fills the whole screen whatever its shape: the edges are cut, `focus` stays in view
            im = (Image.open(n["pic"]) if isinstance(n["pic"], str) else n["pic"]).convert("RGBA"); fx, fy = n.get("focus") or (.5, .5); im.thumbnail((1600, 1600) if book.web else (1024, 1024), Image.LANCZOS); o["cover"] = [im.width, im.height, fx, fy]; o["p"] = [[book.put(im, lossy=True), 0, 0, round(w, 2), round(h, 2)]]
        elif kd == "pic": im = Image.open(n["pic"]) if isinstance(n["pic"], str) else n["pic"]; im = im.convert("RGBA"); q = min(w / im.width, h / im.height); im.thumbnail((int(im.width * q * (2 if max(w, h) < 200 else 1.4)) + 1, int(im.height * q * (2 if max(w, h) < 200 else 1.4)) + 1), Image.LANCZOS); W, H = im.width, im.height; q = min(w / W, h / H); o["p"] = book.tiles(im, (w - W * q) / 2, (h - H * q) / 2, W * q, H * q)
        if n["kids"]: o["kids"] = [one(q) for q in n["kids"] if not (native and q.get("drawn"))]
        return o
    return [one(n) for n in roots if not (native and n.get("drawn"))]
def rbxui(screen, native=False):
    b = Book(False); T = screen.T; head = dict(name=screen.name, theme=T.name, hud=screen.hud, move=dict(zip(("enter", "time", "ease", "press"), T.d["move"])), feel=T.d["feel"], accent=T.c("accent"), gold=T.c("gold"), nodes=nodes(screen.nodes, b, native), pics=b.pics); J = json.dumps(head, separators=(",", ":"), ensure_ascii=False).encode(); return squeeze(struct.pack("<I", len(J)) + J + bytes(b.big))


# ---------------------------------------------------------------- web page
def _grad(st, ang, al=1.0, fade=None):
    rgba = lambda c, a: "rgba(%d,%d,%d,%.3f)" % (*(int(v * 255) for v in rgb(c)), a)
    if fade: return f"linear-gradient({fade[0] + 90}deg," + ",".join(f"{rgba(st[0][1], a * al)} {i / (len(fade) - 2) * 100:.0f}%" for i, a in enumerate(fade[1:])) + ")"
    return rgba(st[0][1], al) if len({c for _, c in st}) == 1 else f"linear-gradient({ang + 90}deg," + ",".join(f"{rgba(c, al)} {t * 100:.0f}%" for t, c in st) + ")"
def _tag(n):
    k = n["k"]; ax, ay = ui.AT[n["a"]]; css = [f"--x:{n['x']};--y:{n['y']};--w:{n['w']};--h:{n['h']};--ax:{ax};--ay:{ay}"]; cls = ["n", k]; at = []; inner = ""
    t = n.get("touch") or {}; cls += [c for c, on in (("to", n.get("to")), ("pc", n.get("pc")), ("clip", n.get("clip")), ("press", n.get("press")), ("quiet", n.get("quiet")), ("main", n.get("main")), ("window", n.get("window")), ("back", n.get("back")), ("tohide", t.get("hide")), ("idle-" + str(n.get("idle")), n.get("idle") and not (n.get("idle") == "shine" and "p" in n and "b" not in n)), ("enter-" + str(n.get("enter")), n.get("enter"))) if on]
    if n.get("wait"): css.append(f"--wait:{n['wait']}s")
    if n.get("turn"): css.append(f"rotate:{n['turn']}deg")
    if t: at.append(f"data-touch='{json.dumps(t)}'")
    for q in ("n", "act", "part", "tall", "knob", "bar", "flip", "slide", "toggle", "sweep", "keycap", "type", "count", "full", "feel"):
        if q in n and n[q] is not None: at.append(f'data-{q}="{html.escape(str(n[q]).lower() if isinstance(n[q], bool) else str(n[q]))}"')
    if "b" in n:
        b = n["b"]; r = "50%" if b.get("circle") else " ".join(f"{q}px" for q in b["corners"]) if b.get("corners") else f"{b['r']}px"; s = [f"border-radius:{r}"]; sh = []; ow = b["outer"][1] if b.get("outer") else 0; lip = b["lip"][0] if b.get("lip") else 0
        if "f" in b: s.append("background:" + _grad(b["f"], b["ang"], b["al"], b.get("fade")))
        if b.get("inner"): g, c, a = b["inner"]; sh.append(f"inset 0 0 {g}px {_grad([[0, c]], 0, a)}")
        if lip: sh.append(f"0 calc({lip}px*var(--lp,1)) 0 {b['lip'][1]}"); css.append(f"--lip:{lip}")
        if n.get("press") and b.get("f"): css.append(f"--own:{b['f'][0][1]}")
        if ow: c = b["outer"][0][0][1]; sh += [f"0 0 0 {ow}px {c}"] + ([f"0 calc({lip}px*var(--lp,1)) 0 {ow}px {c}"] if lip else [])
        if b.get("glow"): g, c, a = b["glow"]; sh.append(f"0 0 {g * 1.4}px {ow + g * .25:.1f}px {_grad([[0, c]], 0, a * .9)}")
        if b.get("shadow"): dx, dy, bl, c, a = b["shadow"]; sh.append(f"{dx}px {dy + lip}px {bl * 1.6}px {ow}px {_grad([[0, c]], 0, a)}")
        if sh: s.append("box-shadow:" + ",".join(sh))
        inner += f'<i class="skin" style="{";".join(s)}"></i>'
        if b.get("gloss"): inner += f'<i class="gloss" style="border-radius:{r};opacity:{b["gloss"]}"></i>'
        if b.get("line"): st, lw, la = b["line"]; inner += f'<i class="line" style="border-radius:{r};padding:{lw}px;background:{_grad(st, 62, la)}"></i>'
    if n.get("cover"): fx, fy = n["cover"][2:]; inner += f'<img alt="" draggable="false" class="p" data-p="{n["p"][0][0]}" style="inset:0;width:100%;height:100%;object-fit:cover;object-position:{fx * 100:.0f}% {fy * 100:.0f}%">'
    else:
      for p in n.get("p", []): inner += f'<img alt="" draggable="false" class="p" data-p="{p[0]}" style="left:{p[1]}px;top:{p[2]}px;width:{p[3]}px;height:{p[4]}px">'
    if n.get("sweep") is not None: r = n.get("b", {}).get("r", 4); inner += f'<i class="sweep" style="--v:{n["sweep"]};border-radius:{"50%" if n.get("b", {}).get("circle") else str(r) + "px"}"' + (f' data-m="{n["m"][0][0]}"' if n.get("m") else "") + "></i>"
    if n.get("idle") == "shine" and "p" in n and "b" not in n: q = n["p"][0]; inner += f'<i class="shine" data-m="{q[0]}" style="left:{q[1]}px;top:{q[2]}px;width:{q[3]}px;height:{q[4]}px"></i>'
    kids = "".join(_tag(q) for q in n.get("kids", []))
    if k == "text":
        c = n["c"]; em = n["web"][2]; flat = len({q[1] for q in c}) == 1; fam = n["web"][0].split(":")[0]; wt = n["web"][0].split("@")[1] if "@" in n["web"][0] else "400"; s = f"font:{wt} {n['size'] * em:.2f}px/{n['size']}px '{fam}',{n['web'][1]},sans-serif;justify-content:{dict(t='flex-start', c='center', b='flex-end')[n['va']]};text-align:{dict(l='left', c='center', r='right')[n['al']]};white-space:{'pre-line' if n.get('wrap') else 'pre'};"
        st = f"-webkit-text-stroke:{n['st'][1] * 2}px {n['st'][0]};" if n.get("st") else ""; word = html.escape(n["s"]); fill = f"color:{c[0][1]}" if flat else f"background:{_grad(c, 90)};-webkit-background-clip:text;background-clip:text;color:transparent"
        inner = (f'<span class="o" style="{st}color:{n["st"][0]}">{word}</span>' if st else "") + f'<span class="f" style="{fill}">{word}</span>'; css.append(s)
    if n.get("press"): at.append('role="button" tabindex="0"' + (f' aria-label="{html.escape(str(n["act"]).replace("_", " "))}"' if n.get("act") else ""))
    return f'<div class="{" ".join(cls)}" {" ".join(at)} style="{";".join(css)}">{inner}{kids}</div>'
_CSS = """*{box-sizing:border-box}html,body{margin:0;height:100%;overflow:hidden;background:#10131c}#ui{position:fixed;inset:0;overflow:hidden;user-select:none;-webkit-tap-highlight-color:transparent}
.n{position:absolute;width:calc(var(--w)*1px);height:calc(var(--h)*1px);left:calc(var(--ax)*100% + (var(--x) - var(--ax)*var(--w))*1px);top:calc(var(--ay)*100% + (var(--y) - var(--ay)*var(--h))*1px)}
.root{left:0;top:0;transform-origin:0 0}.back{left:0!important;top:0!important;width:100%!important;height:100%!important}.press{cursor:pointer}
.skin,.gloss,.line,.sweep{position:absolute;inset:0;pointer-events:none}.gloss{background:linear-gradient(#fff,#ffffff8c 45%,transparent 46%)}.line{-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0)}
.p{position:absolute;pointer-events:none;display:block}.clip{overflow:hidden}.text{display:flex;flex-direction:column;pointer-events:none}.text .o,.text .f{display:block}.text .o{position:absolute;left:0;right:0;paint-order:stroke;stroke-linejoin:round}.text .f{position:relative}
@property --v{syntax:'<number>';inherits:true;initial-value:0}.sweep{background:conic-gradient(transparent calc((1 - var(--v))*1turn),#05060aad 0);-webkit-mask-size:100% 100%;mask-size:100% 100%}
.press{transition:scale .22s cubic-bezier(.3,1.9,.5,1),filter .15s}.press>.skin,.press>.gloss,.press>.line,.press>.text,.press>.icon{transition:translate .1s}.press:hover{scale:1.045;filter:brightness(1.07)}.press.quiet:hover{scale:1.02}
.press.down{scale:var(--press);transition-duration:.06s;--lp:.15}.press.quiet.down{scale:.985}.press.down::after{inset:calc(-8px/var(--k) - 9%)}.press.down>.skin,.press.down>.gloss,.press.down>.line,.press.down>.text,.press.down>.icon{translate:0 calc(var(--lip,2)*.85px)}.press:focus-visible{outline:4px solid var(--gold);outline-offset:4px;border-radius:12px}
.fxl{position:absolute;pointer-events:none;overflow:hidden;z-index:2;-webkit-mask-size:100% 100%;mask-size:100% 100%}.fxl b{position:absolute;display:block}.press>.text,.press>.icon{z-index:3}.press>.pc,.press>.box{z-index:3}.echo{position:absolute;pointer-events:none;z-index:-1;-webkit-mask-size:100% 100%;mask-size:100% 100%}#sky{position:absolute;inset:0;z-index:9999;pointer-events:none;overflow:hidden}#sky i{position:absolute;left:0;top:0;display:block}
.touch .press::after{content:'';position:absolute;inset:calc(-8px/var(--k))}.touch .pc,.touch .tohide,body:not(.touch) .to{display:none}[data-part]{transition:width .25s ease-out}[data-part=lag]{transition:width .5s .35s ease-in}[data-knob]{transition:left .15s}
.shut{visibility:hidden;pointer-events:none}@keyframes pulse{50%{scale:1.05}}@keyframes float{50%{translate:0 -7px}}@keyframes spin{to{rotate:360deg}}@keyframes bounce{0%,60%,100%{translate:0}30%{translate:0 -9px}}@keyframes shine{0%,70%{background-position:180% 0}100%{background-position:-80% 0}}
.idle-pulse{animation:pulse 1.6s ease-in-out infinite}.idle-float{animation:float 2.6s ease-in-out infinite}.idle-spin{animation:spin 26s linear infinite}.idle-bounce{animation:bounce 1.8s ease-out infinite}.idle-shine::before{content:'';position:absolute;inset:4px;z-index:1;pointer-events:none;border-radius:14px;background:linear-gradient(105deg,transparent 40%,#ffffff8c 50%,transparent 60%) 0 0/60% 100% no-repeat;animation:shine 3.4s linear infinite}
@keyframes pop{0%{scale:.4;opacity:0}60%{scale:1.08}100%{scale:1;opacity:1}}@keyframes rise{0%{translate:0 60px;opacity:0}}@keyframes drop{0%{translate:0 -90px;opacity:0}70%{translate:0 10px}}@keyframes slide{0%{translate:-120px 0;opacity:0}}@keyframes fade{0%{opacity:0}}@keyframes step{0%{scale:.5}50%{scale:.8}}
.shine{position:absolute;pointer-events:none;-webkit-mask-size:100% 100%;mask-size:100% 100%;background:linear-gradient(105deg,transparent 40%,#ffffff8c 50%,transparent 60%) 0 0/60% 100% no-repeat;animation:shine 3.4s linear infinite}
.go .enter-pop{animation:pop var(--t) both;animation-delay:var(--wait,0s)}.go .enter-rise{animation:rise var(--t) cubic-bezier(.2,.9,.3,1) both}.go .enter-drop{animation:drop var(--t) both}.go .enter-slide{animation:slide var(--t) cubic-bezier(.2,.9,.3,1) both;animation-delay:var(--wait,0s)}.go .enter-fade,.go .back{animation:fade var(--t) both}.go .enter-step{animation:step var(--t) steps(3) both}
@media (prefers-reduced-motion:reduce){#ui:not(.motion) .n{animation:none!important;transition:none!important}#ui:not(.motion) .shine{display:none}}"""
_JS = """const ui=(()=>{const R=document.getElementById('ui'),all=(s,e=R)=>[...e.querySelectorAll(s)],by=n=>all(`[data-n="${n}"]`),H={},AT={tl:[0,0],t:[.5,0],tr:[1,0],l:[0,.5],c:[.5,.5],r:[1,.5],bl:[0,1],b:[.5,1],br:[1,1]};let touch=matchMedia('(pointer:coarse)').matches;
function lay(){const W=R.clientWidth,H=R.clientHeight;document.body.classList.toggle('touch',touch);const k0=Math.min(Math.max(Math.min(W/1280,H/720),touch?.62:.5),1.6);for(const e of all('.root')){if(e.classList.contains('back'))continue;const s=getComputedStyle(e),v=n=>+s.getPropertyValue('--'+n),t=touch&&e.dataset.touch?JSON.parse(e.dataset.touch):{};let k=k0*(t.k||1);const w=v('w'),h=v('h');if(e.classList.contains('window'))k=Math.min(k,.94*W/w,.95*H/(h+40));const a=t.at?AT[t.at]:[v('ax'),v('ay')];e.style.setProperty('--k',k);e.style.left=W*a[0]+(t.x??v('x'))*k0-w*k*a[0]+'px';e.style.top=H*a[1]+(t.y??v('y'))*k0-h*k*a[1]+'px';e.style.transform=`scale(${k})`}}
const say=(act,v,e)=>{(H[act]||[]).forEach(f=>f(v,e));(H['*']||[]).forEach(f=>f(act,v,e))};
function text(e,s){all('span',e).forEach(q=>q.textContent=s)}
function set(n,v){for(const e of by(n)){if(e.dataset.bar!==undefined){v=Math.min(1,Math.max(0,v));e.dataset.bar=v;for(const q of all('[data-part]',e)){const w=q.firstElementChild;if(e.dataset.tall!==undefined){q.style.setProperty('--h',(parseFloat(w.style.getPropertyValue('--h'))||w.offsetHeight)*v);q.style.height=w.offsetHeight*v+'px';continue}q.style.setProperty('--w',(parseFloat(w.style.getPropertyValue('--w'))||w.offsetWidth)*v);q.style.width=w.offsetWidth*v+'px'}const b=e.querySelector('[data-knob]');if(b)b.style.setProperty('--x',(v-.5)*(e.offsetWidth-10))}else if(e.dataset.toggle!==undefined){e.dataset.toggle=v}else{const t=e.classList.contains('text')?e:e.querySelector('.text');if(!t)continue;const a=parseFloat((t.textContent||'').replace(/[^0-9.-]/g,''));if(typeof v==='number'&&isFinite(a)){const t0=performance.now(),f=()=>{const q=Math.min(1,(performance.now()-t0)/500),z=a+(v-a)*(1-(1-q)**3);text(t,Math.round(z).toLocaleString('en-US'));if(q<1)requestAnimationFrame(f)};f()}else text(t,v)}}}
function cool(n,sec){for(const e of by(n)){const q=e.querySelector('.sweep');if(!q)continue;q.style.transition='none';q.style.setProperty('--v',1);q.offsetWidth;q.style.transition=`--v ${sec}s linear`;q.style.setProperty('--v',0)}}
function show(on,now){delete R.dataset.bye;R.getAnimations().forEach(a=>a.cancel());if(on){R.classList.remove('shut','go');R.offsetWidth;R.classList.add('go');return}if(now||calm()){R.classList.add('shut');return}if(R.classList.contains('shut'))return;R.dataset.bye=1;const a=R.animate([{opacity:1,transform:'none'},{opacity:0,transform:'scale(.9)'}],{duration:240,easing:'cubic-bezier(.6,-.3,.8,.4)'});setTimeout(()=>{if(a.playState!=='idle'){R.classList.add('shut');delete R.dataset.bye;a.cancel()}},235)}
const FE={jelly:{t:620,l:.5,b:'bubble',hop:16,k:[['1.10,.84'],['.93,1.13'],['1.06,.95'],['.98,1.03'],['1,1']]},punch:{t:340,l:.6,b:'shard',e:.22,hop:11,k:[['.88,.88',-5],['1.11,1.07',4],['.98,.99',-1.5],['1,1',0]]},gleam:{t:380,s:.95,b:'spark',hop:10,k:[['.95,.94'],['1.05,1.05'],['1,1']]},ring:{t:320,w:1,b:'line',e:.16,hop:7,k:[['.965,.965'],['1.03,1.03'],['1,1']]},stamp:{t:400,l:.35,b:'dust',hop:8,k:[['1.05,.88',0,5],['.98,1.06',-2,-3],['1.01,.99',1,0],['1,1',0,0]]},pixel:{t:300,l:.7,b:'square',hop:12,step:1,k:[['.92,.92'],['1.08,1.08'],['1,1']]}},
BT={bubble:[10,24,190,460,-260,3.2,.5,.9],spark:[14,30,170,470,420,2.6,.5,.9],shard:[20,46,640,1450,0,6,.26,.48],line:[16,32,280,560,0,5.2,.28,.46],dust:[18,42,100,280,-40,4,.4,.7],square:[10,18,230,500,900,1.2,.4,.65]},rnd=(a,b)=>a+(b-a)*Math.random(),calm=()=>!R.classList.contains('motion')&&matchMedia('(prefers-reduced-motion:reduce)').matches,css=(e,n)=>getComputedStyle(e).getPropertyValue(n).trim();
let sky;const hand=b=>FE[b.dataset.feel||R.dataset.feel]||FE.gleam;
function layer(b){const a=b.querySelector(':scope>.skin'),p=b.querySelector(':scope>.p'),L=document.createElement('i');L.className='fxl';if(a){L.style.inset=0;L.style.borderRadius=a.style.borderRadius}else if(p){for(const q of['left','top','width','height'])L.style[q]=p.style[q];L.style.webkitMaskImage=L.style.maskImage=`url(${p.src})`}else return null;(a||p).after(L);return L}
const gone=(a,...e)=>a.finished.catch(()=>0).then(()=>e.forEach(q=>q.remove()));
function flash(b,how,col='#fff',ms=300){const L=layer(b);if(L){L.style.background=col;gone(L.animate([{opacity:how},{opacity:0}],{duration:ms,easing:'ease-out'}),L)}}
function sheen(b,ms,how){const L=layer(b);if(L){const s=document.createElement('b');s.style.cssText=`inset:-20% 0;background:linear-gradient(105deg,transparent 34%,rgba(255,255,255,${how}) 50%,transparent 66%)`;L.append(s);gone(s.animate([{transform:'translateX(-90%)'},{transform:'translateX(90%)'}],{duration:ms,easing:'ease-in-out'}),L)}}
function wave(b,at){const L=layer(b);if(!L)return;const r=L.getBoundingClientRect(),k=r.width/L.offsetWidth||1,x=at?(at[0]-r.left)/k:L.offsetWidth/2,y=at?(at[1]-r.top)/k:L.offsetHeight/2,z=L.offsetWidth*1.15,s=document.createElement('b');s.style.cssText=`left:${x-z}px;top:${y-z}px;width:${2*z}px;height:${2*z}px;border-radius:50%;background:radial-gradient(#ffffff66,#ffffffd0 60%,#ffffff40 68%,transparent 70%)`;L.append(s);gone(s.animate([{transform:'scale(.04)',opacity:.9},{transform:'scale(1)',opacity:0}],{duration:520,easing:'cubic-bezier(.2,.7,.4,1)'}),L)}
function echo(b,g,col){const a=b.querySelector(':scope>.skin'),p=b.querySelector(':scope>.p'),L=document.createElement('i');L.className='echo';if(a)L.style.cssText=`inset:0;border-radius:${a.style.borderRadius};box-shadow:0 0 0 4px ${col}`;else if(p){for(const q of['left','top','width','height'])L.style[q]=p.style[q];L.style.background=col;L.style.webkitMaskImage=L.style.maskImage=`url(${p.src})`}else return;b.prepend(L);const w=b.offsetWidth,h=b.offsetHeight;gone(L.animate([{scale:'1',opacity:.85},{scale:`${1+2*g*h/w} ${1+2*g}`,opacity:0}],{duration:460,easing:'cubic-bezier(.1,.8,.3,1)'}),L)}
const heaven=()=>{if(!sky||!sky.isConnected){sky=document.createElement('div');sky.id='sky';R.append(sky)}return sky};
function burst(b,kind,n,own){if(calm())return;const S=heaven();if(S.childElementCount>120)return;const [z0,z1,v0,v1,g,dr,l0,l1]=BT[kind],r=b.getBoundingClientRect(),o=R.getBoundingClientRect(),K=(+css(b.closest('.root'),'--k')||1)*Math.min(2.1,Math.max(.95,.7+b.offsetHeight/75)),cx=r.left+r.width/2-o.left,cy=r.top+r.height/2-o.top,tone=['#fff',css(R,'--gold'),own];for(let i=0;i<n;i++){const a=(i+Math.random()*.8)/n*6.283,dx=Math.cos(a),dy=Math.sin(a),rim=1.04/Math.max(Math.abs(dx)/(r.width/2),Math.abs(dy)/(r.height/2)),z=rnd(z0,z1)*K,V=rnd(v0,v1)*K,life=rnd(l0,l1),c=tone[i%3],q=document.createElement('i'),star=kind==='spark'||kind==='bubble'&&i%3===0;let w=z,h=z,rot=Math.random()*90;
if(star)q.style.cssText=`background:${c};clip-path:polygon(50% 0,58% 42%,100% 50%,58% 58%,50% 100%,42% 58%,0 50%,42% 42%)`,w=h=z*1.35;else if(kind==='bubble')q.style.cssText=`border-radius:50%;background:${c}8c;border:${1.5*K}px solid #ffffffd8`;else if(kind==='dust')q.style.cssText=`border-radius:50%;background:#cdb893;opacity:.5`;else if(kind==='shard')q.style.cssText=`background:linear-gradient(90deg,transparent,${c} 55%);clip-path:polygon(0 50%,60% 0,100% 50%,60% 100%)`,h=z*.2,rot=a*57.3;else if(kind==='line')q.style.cssText=`background:${c}`,h=3*K,rot=a*57.3;else q.style.background=c;
q.style.width=w+'px';q.style.height=h+'px';S.append(q);const F=[],turn=kind==='shard'||kind==='line'?0:rnd(-260,260);let x=cx+dx*rim,y=cy+dy*rim,vx=dx*V,vy=dy*V;for(let s=0;s<=12;s++){const t=s/12,dt=life/12;F.push({transform:`translate(${x-w/2}px,${y-h/2}px) rotate(${rot+(kind==='square'?0:turn*t*life)}deg) scale(${kind==='dust'?.6+t*.9:1-t*t})`,...(kind==='dust'?{opacity:.5*(1-t)}:{})});const e=Math.exp(-dr*dt);vx*=e;vy=vy*e+g*K*dt;x+=vx*dt;y+=vy*dt}gone(q.animate(F,{duration:life*1000,easing:kind==='square'?'steps(7)':'linear'}),q)}}
function pop(b,at,big){const f=hand(b),small=b.classList.contains('quiet');const less=calm(),fit=(small?.12:Math.min(1,90/b.offsetHeight)*(big?1.4:1))*(less?.6:1);b.animate(f.k.map(([s,r=0,y=0])=>{const [sx,sy]=s.split(',').map(v=>1+(v-1)*fit);return{transform:`translateY(${y*fit}px) rotate(${r*fit}deg) scale(${sx},${sy})`}}),{duration:f.t,easing:f.step?'steps(2)':'ease-out',composite:'add'});
const ic=b.querySelector(':scope>.icon');if(ic)ic.animate([{transform:'none'},{transform:`translateY(${-f.hop}px) rotate(${Math.random()<.5?-14:14}deg)`,offset:.3},{transform:'translateY(3px) rotate(-4deg)',offset:.65},{transform:'none'}],{duration:f.t+120,easing:f.step?'steps(2)':'ease-out'});if(small)return;const own=css(b,'--own')||css(R,'--accent');if(f.w)wave(b,at);else if(f.s)sheen(b,400,f.s);else flash(b,f.l);if(less)return;if(f.e)echo(b,f.e,f.w?own:'#fff');burst(b,f.b,big?26:b.classList.contains('main')?16:9,own)}
const the=n=>all('.press').filter(b=>b.dataset.act===n||b.dataset.n===n);
const tap=n=>the(n).forEach(b=>pop(b)),yes=n=>the(n).forEach(b=>{pop(b,null,true);if(!calm())echo(b,.35,css(R,'--gold'))}),no=n=>the(n).forEach(b=>{flash(b,.75,'#ff2f3d',450);b.animate([0,11,-10,8,-6,4,-2,0].map(x=>({transform:`translateX(${x}px)`})),{duration:420,composite:'add'})});
function fly(from,to,n=8,done){const g=by(to)[0],P=g&&(g.closest('.box')||g),im=P&&(P.querySelector('.icon .p')||P.querySelector('.icon img')||P.querySelector('.p')),b=the(from)[0]||by(from)[0];if(!b||!im||calm()){done&&done();return}const S=heaven(),o=R.getBoundingClientRect(),A=b.getBoundingClientRect(),B=im.getBoundingClientRect(),z=Math.max(18,B.height)*1.25,ax=A.left+A.width/2-o.left,ay=A.top+A.height/2-o.top,bx=B.left+B.width/2-o.left,by_=B.top+B.height/2-o.top;n=Math.min(24,Math.max(1,n));for(let i=0;i<n;i++){const q=document.createElement('i'),mx=ax+rnd(-190,190),my=ay-rnd(60,210),turn=rnd(-200,200),F=[];q.style.cssText=`width:${z}px;height:${z}px;background:url(${im.src}) center/contain no-repeat;opacity:0`;S.append(q);for(let s=0;s<=14;s++){const t=s/14,e=t*t*(3-2*t),u=1-e;F.push({opacity:1,transform:`translate(${ax*u*u+mx*2*u*e+bx*e*e-z/2}px,${ay*u*u+my*2*u*e+by_*e*e-z/2}px) rotate(${turn*t}deg) scale(${1-.35*t})`})}const a=q.animate(F,{duration:rnd(620,740),delay:i*45});a.finished.then(()=>{q.remove();P.animate([{transform:'scale(1.16)'},{transform:'scale(1)'}],{duration:220,easing:'ease-out',composite:'add'});if(i===n-1&&done)done()})}}
R.addEventListener('pointerdown',e=>{const b=e.target.closest('.press');if(!b)return;b.classList.add('down');b._t=performance.now();const up=()=>{removeEventListener('pointerup',up);removeEventListener('pointercancel',up);setTimeout(()=>b.classList.remove('down'),Math.max(0,70-(performance.now()-b._t)))};addEventListener('pointerup',up);addEventListener('pointercancel',up)});
R.addEventListener('pointerover',e=>{const b=e.target.closest('.press');if(!b||b.contains(e.relatedTarget)||e.pointerType==='touch'||calm()||b.classList.contains('quiet'))return;sheen(b,520,.35);const ic=b.querySelector(':scope>.icon');if(ic)ic.animate([{transform:'none'},{transform:'translateY(-5px) rotate(-9deg)'},{transform:'rotate(6deg)'},{transform:'none'}],{duration:380,easing:'ease-out'})});
R.addEventListener('click',e=>{const b=e.target.closest('.press');if(!b||R.dataset.bye)return;if(+css(b.querySelector('.sweep')||R,'--v')>.02&&b.querySelector('.sweep')){no(b.dataset.act||b.dataset.n);return}pop(b,e.clientX?[e.clientX,e.clientY]:null);if(b.dataset.toggle!==undefined){const v=b.dataset.toggle!=='true';b.dataset.toggle=v;say(b.dataset.n,v,b);const k=b.querySelector('[data-knob]');if(k)k.style.setProperty('--x',v?26:-26);b.classList.toggle('off',!v)}else say(b.dataset.act||b.dataset.n,b.dataset.n,b)});
R.addEventListener('pointerdown',e=>{const s=e.target.closest('[data-slide]');if(!s)return;const m=q=>{const r=s.getBoundingClientRect(),v=Math.min(1,Math.max(0,(q.clientX-r.left)/r.width));set(s.dataset.n,v);by(s.dataset.n+'_number').forEach(t=>text(t,Math.round(v*100)));say(s.dataset.n,v,s)};m(e);const up=()=>{removeEventListener('pointermove',m);removeEventListener('pointerup',up)};addEventListener('pointermove',m);addEventListener('pointerup',up)});
addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&document.activeElement.classList.contains('press')){e.preventDefault();document.activeElement.click();return}const c=all('[data-keycap]').find(q=>q.dataset.keycap.toLowerCase()===e.key.toLowerCase());if(c&&!e.repeat){const b=c.closest('.press');b&&b.click()}});addEventListener('pointerdown',e=>{const t=e.pointerType==='touch';if(t!==touch){touch=t;lay()}},true);addEventListener('resize',lay);
all('[data-p]').forEach(q=>q.src=PICS[q.dataset.p]);all('[data-m]').forEach(q=>{q.style.webkitMaskImage=q.style.maskImage=`url(${PICS[q.dataset.m]})`});lay();show(true);return{set,cool,show,lay,tap,yes,no,fly,motion:on=>{R.classList.toggle('motion',on)},find:by,touch:v=>{touch=v;lay()},on:(a,f)=>(H[a]=H[a]||[]).push(f)}})();"""
def page(screen, scene=None, script=""):
    """one file, no other needed (only the fonts come from Google Fonts). In the page: ui.set("health", .4)  ui.on("play", f)  ui.cool("skill1", 5)  ui.show(false)  ui.yes("buy_flame_blade")  ui.no("buy_flame_blade")  ui.fly("claim", "coins", 12)
    Who has switched animations off in the system gets smaller presses, and nothing flies or slides in. ui.motion(true) shows all of it anyway: for a switch in the settings of the game"""
    b = Book(True); N = nodes(screen.nodes, b); T = screen.T; body = ""
    for n in N: q = _tag(n); body += q.replace('class="n ', 'class="n root ', 1)
    fams = sorted({w["web"][0] for r in N for w in _all(r) if w["k"] == "text"}); url = "https://fonts.googleapis.com/css2?" + "&".join("family=" + f.replace(" ", "+") for f in fams) + "&display=swap"; back = ""
    if scene: f = io.BytesIO(); ui.backdrop(scene, 1280, 720).save(f, "JPEG", quality=72); back = f"background:url(data:image/jpeg;base64,{base64.b64encode(f.getvalue()).decode()}) center/cover"
    return f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>{html.escape(screen.name)}</title><link rel="stylesheet" href="{html.escape(url)}"><style>{_CSS}</style></head><body style="{back}"><div id="ui" data-feel="{T.d["feel"]}" style="--accent:{T.c("accent")};--t:{T.d["move"][1]}s;--press:{T.d["move"][3]};--gold:{T.c("gold")}">{body}</div><script>const PICS={json.dumps(b.pics)};\n{_JS}\n{script}</script></body></html>'
def _all(n):
    yield n
    for q in n.get("kids", []): yield from _all(q)
def save(screen, folder, native=False, web=True, pictures=("pc", "phone")):
    os.makedirs(folder, exist_ok=True); base = os.path.join(folder, screen.name); open(base + ".rbxui", "wb").write(rbxui(screen, native))
    if web: open(base + ".html", "w", encoding="utf-8", newline="\n").write(page(screen, screen.scene))
    for d in pictures: screen.picture(d, size=1280 if d == "pc" else 1100).save(f"{base}_{d}.png")
    return base
