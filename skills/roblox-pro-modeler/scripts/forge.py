"""One door to every tool.   python scripts/forge.py <command> …        `forge.py help` lists them, `forge.py api shapes` prints how a tool is used"""
import contextlib, inspect, io, os, re, runpy, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for s in (sys.stdout, sys.stderr):
    with contextlib.suppress(Exception): s.reconfigure(encoding="utf-8", errors="replace")
import deps
MODULES = "shapes blob paint detail model arms epic relics beasts wild town props gear wear body fx power draw icons art poster atelier letters ui uistyle ideas stages people bones uipaint scene quality fix remake viewer render export".split()

HELP = """
setup                                 once: puts two small helper libraries into your home folder
list [what]                           what is ready: weapons props creatures items heroes gear fx icons looks games screens ideas lights textures
api <module> [name]                   how to use a tool, from its own notes: """ + " ".join(MODULES) + """
make  recipe.py [-o out]              runs a recipe, checks every model, draws it and saves .rbxmesh .glb .obj .png, _close.png (the loupe) and .html (turn it by hand)
item  name [-o out] [--tier 0-5] [--color #hex]      a ready thing as a finished model (sword scythe katana trident storm_hammer car dragon golem, every prop, every pet)
board name name …  [-o out.png]       numbered pictures to choose from (names as in `item`; sword:4 = tier 4)
zoom  name|recipe.py [-o out.png]     the loupe: the finest pieces large, each from its best side
moves name|recipe.py [clip clip …] [-o out.png]     a creature or person moving: every clip as a row of pictures (idle walk run attacks hit die), with what bends badly. --book my.moves.json adds what the animator wrote
view  name name … [-o show.html]      one page to turn and zoom them by hand, for the user (also on a phone)
upgrade file.studio.json [--level 1-3] [-o out]      a model from the user's own game, read with ReadModel.luau, built again better, with before and after
puff  drawing.png [--tall 3]          any drawing with a clear background becomes a round 3D thing
fix   old.glb|obj [--tall 5] [--turn 180] [--tris N] [--kind prop]     closes holes, turns faces, reduces, shades, packs
words "LEVEL UP" [-o out.png]         this word in every lettering, numbered (Arabic too)
word  "BLADE RUSH" fire [--bend arch] [--under swoosh] [--behind splash] [--size 200] [-o out.png]     one word or title as a picture. "BLADE|RUSH" = two lines locked together
font  fire candy … [-o out]           a whole picture alphabet for the running game (.rbxfont): UiKit.word writes any English word or number with it
draw  valley|ronin|wolf …  [-o out.png]    a painted world, or a character or thing in ink (atelier)
thumb "BLADE RUSH" ronin lava [--foe oni] [--style comic] [-o out.png]     key art 1920x1080 for the game's page
gameicon ronin lava [-o out.png]      the square icon 512x512 for the game's page
ideas [menus|huds|shops] [--level 3] [-o out.png]     the big ideas in one numbered picture
idea  slash|bubbles|book|gold|treasure|manga|globes|visor|stall|capsule [--level 1-3] [-o out]    saves that screen for Roblox (.rbxui) and the web (.html), with pictures and a check
looks "what the game is" [screen]     one screen in the four looks that suit the game, numbered
ui    screen look [-o out] [--native] one screen: files, pictures, check
fx    name [--color #hex] [-o out]    an effect: .rbxfx, picture, check
scene camp|village|shrine|recipe.py [--light sunset] [--real 1-3] [-o out]   a whole place: .rbxscene, pictures, map, check
light name [--real 1-3]               light for the user's own open place, as Luau: 1 like a game, 2 natural, 3 like a photograph. Without a name: a picture of the choices (--scene village)
icon  name [--style chunky] [--size 256] [-o out.png]
serve folder [--port 8791]            hands the files to Studio on this computer only. Run it in the background; it prints the Luau to paste
""".strip()

def opts(a):
    o, r = {}, []; i = 0
    while i < len(a):
        if a[i] in ("-o", "--out"): o["out"] = a[i + 1]; i += 2
        elif a[i].startswith("--"):
            k = a[i][2:]
            if k in ("native", "fast", "still"): o[k] = True; i += 1
            else: o[k] = a[i + 1]; i += 2
        else: r.append(a[i]); i += 1
    return r, o
def pic(o, name):
    """where a picture goes: -o may be a file or a folder"""
    f = o.get("out", name); f = f if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) else os.path.join(f, re.sub(r'[<>:"/\\|?*]', "_", name)); os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True); return f
def thing(name, **k):
    """a Model by its name: sword:4, scythe, barrel, cat …"""
    import arms, art, beasts, epic, people, props, relics, town, wild
    n, _, t = name.partition(":"); n = n.replace("-", "_").replace(" ", "_"); c = {"color": k["color"]} if k.get("color") else {}
    if n == "sword": return epic.sword(int(t or k.get("tier") or 3), **c)
    if n == "soldier" and (t or k.get("look")): return people.soldier(t or k["look"])
    for d in (relics.READY, beasts.READY, people.READY, wild.READY, town.READY):
        if n in d: ks = inspect.signature(d[n]).parameters; return d[n](**({"seed": int(t)} if t and "seed" in ks else {}), **({next(k for k in ("color", "leaf", "roof_color", "cap", "water") if k in ks): k_ for k_ in c.values()} if c and any(k in ks for k in ("color", "leaf", "roof_color", "cap", "water")) else {}))
    for d in (epic.WEAPONS, epic.THINGS):
        if n in d: return d[n](**c)
    if n in ("cat", "bunny", "fox", "slime") or name.startswith("pet_"): return art.pet(n.replace("pet_", ""), **c)
    if n in props.READY or n.replace("_", " ") in props.READY: f = props.READY.get(n) or props.READY[n.replace("_", " ")]; return f(**(c if "color" in inspect.signature(f).parameters else {}))
    if n in art.ITEMS: m = art.ITEMS[n][0](); m.name = n; return m
    raise SystemExit(f"'{name}' is not a ready thing. See: forge.py list, or write a recipe (references/modeling.md)")
def look(m, path=None):
    """the picture to judge a model by: big view, all sides, and beside or in the hand of a character"""
    import body, render
    I = m.items() if getattr(m, "parts", None) else m.draft(); V = [("hero", I), ("front", I), ("right", I), ("back", I), ("top", I)]; weapon = m.kind == "weapon"; big = max(m.size)
    if weapon and m.hold: V.append(((35, 8), body.holding(I, "R6", "hold", m.hold["hand"], m.hold["at"], m.hold["turn"]))); V.append(((150, 8), body.holding(I, "R15", "hold", m.hold["hand"], m.hold["at"], m.hold["turn"]))); V.append(((-40, 8), body.holding(I, "R15", "hold", m.hold["hand"], m.hold["at"], m.hold["turn"])))
    elif big < 60:
        import numpy as np; lo = m.body().lo; man = [i.moved(np.eye(3), (lo[0] - 3.2, 2.5 if min(i.V[:, 1].min() for i in body.items("R15")) < -1 else 0, 0)) for i in body.items("R15")]; V.append(((25, 10), I + man))
    ims = []
    for v, J in V:
        y, p_ = render.SIDES.get(v, v) if isinstance(v, str) else v; ims.append(render.label(render.picture(J, y, p_, (420, 420), light="studio"), v if isinstance(v, str) else "in the hand" if weapon else "size"))
    im = render.tiles(ims, 4)
    if path: im.save(path)
    return im
def finish(m, out, fast=False):
    import deps, export, quality; fast = fast or deps.LIGHT
    t = time.time(); m.finish(); r = quality.report(m); b = export.save(m, out, look(m)); import viewer; None if fast else (viewer.close(m).save(b + "_close.png"), viewer.html(m, b + ".html")); print(r.text()); [print("  note ", n) for n in m.notes]; print(f"  {b}.rbxmesh .glb .obj .png{'' if fast else ' _close.png .html'}   {time.time() - t:.0f}s", flush=True); return r

def made(g):
    """the models a recipe wants to hand over"""
    import model
    L = [m for m in model.ALL if m.pieces and not hasattr(m, "rig")]; return [g["model"]] if "model" in g and "models" not in g else g.get("models", L)
def recipe(path):
    import model
    model.ALL.clear(); sys.path.insert(0, os.path.dirname(os.path.abspath(path))); return runpy.run_path(path, run_name="recipe")
def main(a):
    if not a or a[0] in ("help", "-h", "--help"): print(HELP); return 0
    cmd, (r, o) = a[0], opts(a[1:]); out = o.get("out", "forge_out")
    if cmd == "setup": return deps.setup()
    need = dict(item=1, board=1, zoom=1, view=1, moves=1, upgrade=1, puff=1, fix=1, word=1, font=1, draw=1, thumb=1, idea=1, looks=1, ui=1, fx=1, scene=1, icon=1, make=1, api=1).get(cmd, 0)
    if len(r) < need: print(f"'{cmd}' needs a name. It is used like this:\n" + "\n".join(l for l in HELP.splitlines() if re.match(rf"{cmd}\b|zoom.*" if cmd == "zoom" else rf"{cmd}\b", l))); return 2
    if deps.missing(): print("first run:  python scripts/forge.py setup   (missing: " + ", ".join(deps.missing()) + ")"); return 1
    if cmd == "list":
        import art, arms, beasts, draw, epic, fx, people, relics, town, wild, ideas, props, scene, ui, uistyle, icons
        L = dict(weapons=["sword:0 … sword:5 (common uncommon rare epic legendary mythic)"] + [k for k in epic.WEAPONS if k != "sword"] + ["build your own: arms.sword/axe/hammer/spear/staff/shield/gun, epic.cut(drawn outline)"], heroes_weapons=list(relics.READY), beasts=list(beasts.READY), people=["soldier"] + [f"soldier:{k}" for k in people.LOOKS if k != "forest"] + ["your own: recipes/person.py"], nature=list(wild.READY) + ["(name:2 = another seed)"], buildings=list(town.READY), creatures=["dragon", "golem", "car"] + ["cat", "bunny", "fox", "slime", "pet_dragon"], props=list(props.READY), items=list(art.ITEMS), heroes=list(art.HEROES), gear=[n for n, f in inspect.getmembers(__import__("gear"), inspect.isfunction) if f.__module__ == "gear" and list(inspect.signature(f).parameters)[:1] == ["g"]], fx=list(fx.READY), icons=list(icons.NAMES) if hasattr(icons, "NAMES") else [], looks=list(uistyle.THEMES), games=list(uistyle.GAMES), screens=list(ui.SCREENS), lettering=list(__import__("letters").STYLES), worlds=list(__import__("atelier").WORLDS), ideas=[f"{k} ({v[1]})" for k, v in ideas.IDEAS.items()], lights=list(scene.LIGHT), textures=list(draw.TEXTURES))
        for k, v in L.items():
            if not r or r[0] == k: print(f"{k}: " + ", ".join(map(str, v)))
    elif cmd == "api":
        m = __import__(r[0]); want = r[1] if len(r) > 1 else None
        if not want: print(inspect.getdoc(m) or "")
        for n, f in list(vars(m).items()):
            if getattr(f, "__module__", None) != r[0] or n.startswith("_") or want and n != want: continue
            f = inspect.unwrap(f)
            try: s = str(inspect.signature(f))
            except (TypeError, ValueError): s = ""
            d = " ".join((inspect.getdoc(f) or "").split()); print(f"\n{'class ' if inspect.isclass(f) else ''}{n}{re.sub(' object at 0x[0-9a-fA-F]+', '', s)}" + (f"\n    {d if want else d[:330]}" if d and not d.startswith(n + '(') else ""))
            if inspect.isclass(f):
                for k, g in vars(f).items():
                    if callable(g) and not k.startswith("_"): d = " ".join((inspect.getdoc(g) or "").split()); print(f"    .{k}{str(inspect.signature(g)).replace('(s, ', '(').replace('(s)', '()')}" + (f"   {d[:240]}" if d else ""))
    elif cmd == "make":
        import model
        model.ALL.clear(); os.makedirs(out, exist_ok=True); os.environ["FORGE_OUT"] = out; sys.path.insert(0, os.path.dirname(os.path.abspath(r[0]))); g = runpy.run_path(r[0], run_name="recipe"); L = made(g)
        import gear, wear, quality, export
        bad = [finish(m, out).fails for m in L if m.pieces]
        for q in [v for v in g.values() if isinstance(v, gear.Gear)]:
            q.finish(); dress = next((v for v in g.values() if isinstance(v, wear.Outfit)), None); import render, body
            for rig, m in q.models.items(): export.save(m, out, render.sheet((dress.items(rig) if dress else body.items(rig)) + q.items(rig), size=(360, 460))); rr = quality.worn_report(q, rig); print(rr.text() if hasattr(rr, "text") else rr); bad.append(getattr(rr, "fails", []))
        for d in [v for v in g.values() if isinstance(v, wear.Outfit)]: d.save(os.path.join(out, d.name)); d.show(os.path.join(out, d.name + "_worn.png")); print(f"  {out}/{d.name}: shirt and trousers saved")
        return 1 if any(bad) else 0
    elif cmd == "item": [finish(thing(n, **o), out) for n in r]
    elif cmd == "board":
        import epic
        P = ["#ff5a4a", "#3aa0ff", "#5fd35a", "#b25cff", "#ffb52e", "#38e0ff", "#ff6ab0", "#aab2bf"]; C = []
        for i, n in enumerate(r): m = thing(n); t = int(n.split(":")[1]) if n.startswith("sword:") else None; C.append((m, epic.TIERS[t][0] if t is not None else n.replace("_", " "), epic.TIERS[t][1] if t is not None else "", epic.TIERS[t][2] if t is not None else P[i % 8]))
        f = pic(o, "board.png"); epic.board(C, min(3, len(C)) if len(C) != 4 else 2).save(f); print(f)
    elif cmd == "moves":
        import bones; from PIL import Image
        for m in (made(recipe(r[0])) if r[0].endswith(".py") else [thing(r[0], **o)]):
            if not m.skeleton: print(f"{m.name} has no skeleton. forge.py api bones shows how to give it one"); continue
            m.finish(); C = m.moves(o.get("book")); bad = [n for n in r[1:] if n not in C]; print(f"{m.name}: {len(m.skeleton.b)} bones, clips: " + ", ".join(C)); [print(f"  no clip '{n}'") for n in bad]; [print("  weak  ", b) for b in bones.check(m)]; ims = [bones.strip(m, n, int(o.get("n", 6)), (230, 270)) for n in ([n for n in r[1:] if n in C] or [n for n in C if n not in ("fall", "land", "climb", "sit_idle")])]; im = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims))); y = 0
            for i in ims: im.paste(i, (0, y)); y += i.height
            f = pic(o, m.name + "_moves.png"); im.save(f); print("  " + f)
    elif cmd in ("zoom", "view"):
        import viewer; L = [m for n in r for m in (made(recipe(n)) if n.endswith(".py") else [thing(n, **o)])]; [m.finish() for m in L]
        if cmd == "view": f = o.get("out", "show.html"); f = f if f.endswith(".html") else os.path.join(f, "show.html"); os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True); print(viewer.html(L, f), f"{os.path.getsize(f) / 1e6:.1f} MB")
        else:
            for m in L: f = pic(o, m.name + "_close.png") if len(L) == 1 or not os.path.splitext(o.get("out", ""))[1] else m.name + "_close.png"; viewer.close(m, int(o.get("n", 9))).save(f); print(f)
    elif cmd == "upgrade":
        import remake, render
        d = remake.read(r[0]); print(f"{d['name']}: {len(d['parts'])} parts"); [print("  weak  ", w) for w in remake.judge(d)]; m = remake.model(d, int(o.get("level", 2))); finish(m, out); A, B = remake.before(d), m.items(); f = os.path.join(out, m.name + "_before_after.png"); render.tiles([render.label(render.picture(I, y, 16, (620, 520)), w) for y in (32, -140) for I, w in ((A, "before"), (B, "after"))], 2).save(f); print("  " + f)
    elif cmd == "puff": import epic; finish(epic.puffed(r[0], float(o.get("tall", 3)), name=os.path.splitext(os.path.basename(r[0]))[0]).stand(), out)
    elif cmd == "fix":
        import fix
        m, did = fix.mend(r[0], o.get("kind", "prop"), float(o["tall"]) if "tall" in o else None, float(o.get("turn", 0)), int(o["tris"]) if "tris" in o else None); [print("  done ", d) for d in did]; finish(m, out)
    elif cmd == "ideas": import ideas; f = pic(o, "ideas.png"); ideas.choices(dict(menus=["slash", "bubbles", "book", "gold", "treasure"], huds=["manga", "globes", "visor"], shops=["stall", "capsule"]).get(r[0] if r else "", None), level=int(o.get("level", 3)), device=o.get("device", "pc")).save(f); print(f)
    elif cmd == "words": import letters; f = pic(o, "words.png"); letters.board(r[0] if r else "LEVEL UP").save(f); print(f); print("  " + "  ".join(f"{i + 1} {n} ({s.say})" for i, (n, s) in enumerate(letters.STYLES.items())))
    elif cmd == "word":
        import letters
        k = {a: o[a] for a in ("bend", "under", "behind", "color") if a in o}; k.update({a: float(o[a]) for a in ("how", "first") if a in o}); st = r[1] if len(r) > 1 else "comic"; sz = int(o.get("size", 200)); f = pic(o, "word.png"); (letters.title(r[0].split("|"), st, sz, **k) if "|" in r[0] else letters.word(r[0], st, sz, **k)).save(f); print(f)
    elif cmd == "font": import letters; [print(letters.save_sheet(n, out) + ".rbxfont .png") for n in r]
    elif cmd == "draw":
        import art, atelier
        for n in r: f = pic(o, n + ".png") if len(r) == 1 or not os.path.splitext(o.get("out", ""))[1] else n + ".png"; (atelier.world(n, int(o.get("width", 1920)), int(o.get("width", 1920)) * 9 // 16) if n in atelier.WORLDS else atelier.hero_cel(n, int(o.get("size", 1000))) if n in art.HEROES else atelier.item_cel(n, int(o.get("size", 1000)))).save(f); print(f)
    elif cmd == "thumb": import atelier; f = pic(o, "thumbnail.png"); atelier.splash(r[0], *(r[1:3] or ["ronin", "lava"]), foe=o.get("foe"), style=o.get("style", "comic"), side=int(o.get("side", 1))).save(f); print(f)
    elif cmd == "gameicon": import atelier; f = pic(o, "icon.png"); atelier.icon_(*(r[:2] or ["ronin", "lava"])).save(f); print(f)
    elif cmd == "idea": import ideas, uisave; s = ideas.idea(r[0], int(o.get("level", 3))); b = uisave.save(s, out); print(s.report()); print(f"  {b}.rbxui .html _pc.png _phone.png")
    elif cmd == "looks": import ui; im, p = ui.options(r[0], r[1] if len(r) > 1 else None); f = pic(o, "looks.png"); im.save(f); print(f); [print(f"  {i + 1}  {q['theme']:16} {q['role']}  {q['why']}") for i, q in enumerate(p["options"])]
    elif cmd == "ui": import ui, uisave; s = ui.screen(r[0], r[1] if len(r) > 1 else "royal"); b = uisave.save(s, out, native="native" in o); print(s.report()); print(f"  {b}.rbxui .html _pc.png _phone.png")
    elif cmd == "fx":
        import fx
        for n in r: e = fx.READY[n](**({"color": o["color"]} if "color" in o else {})); q = e.report(); print(q if isinstance(q, str) else q.text() if hasattr(q, "text") else q); print("  " + e.save(out) + ".rbxfx .png")
    elif cmd == "scene":
        import scene
        if r[0] in scene.READY: L = [scene.READY[r[0]](*(r[1:] or [o["light"]] if "light" in o or r[1:] else []), **({"real": int(o["real"])} if "real" in o else {}))]
        else: sys.path.insert(0, os.path.dirname(os.path.abspath(r[0]))); L = [v for v in runpy.run_path(r[0], run_name="recipe").values() if isinstance(v, scene.Scene)]
        for s in L: s.finish(); print(s.report()); print("  " + s.save(out) + ".rbxscene .png _map.png")
    elif cmd == "light":
        import scene, render
        if r: print(scene.luau(r[0], int(o.get("real", 1 if __import__("deps").LIGHT else 2)))); return 0
        s = scene.READY[o.get("scene", "camp")](); I = s.items(); T = []
        for q in (1, 2, 3): s.real = q; T.append(render.label(s.picture("eye", (900, 540), items=I), f"{q}  {scene.REAL[q]['name']}"))
        f = pic(o, "light.png"); render.tiles(T, 1).save(f); print(f)
    elif cmd == "icon": import icons; f = pic(o, r[0] + ".png"); icons.draw(r[0], int(o.get("size", 256)), o.get("color", "nature"), o.get("style", "tone")).save(f); print(f)
    elif cmd == "serve": serve(r[0] if r else out, int(o.get("port", 8791)))
    else: print(f"unknown command '{cmd}'\n"); print(HELP); return 2
    return 0

def luau(folder, port):
    """the code for Studio's command bar or an execute_luau tool, Edit mode"""
    F = [os.path.relpath(os.path.join(d, f), folder).replace(os.sep, "/") for d, _, fs in os.walk(folder) for f in fs]; kind = lambda e: sorted(f for f in F if f.endswith(e)); q = lambda L: "{" + ", ".join(f'"{f}"' for f in L) + "}"
    return f'''local H, RS = game:GetService("HttpService"), game:GetService("ReplicatedStorage")
local U = "http://localhost:{port}/"
local get = function(f) return H:GetAsync(U .. f, true) end
for _, n in {{"ModelKit", "RigKit", "FxKit", "UiKit", "SceneKit", "ReadModel"}} do -- the builders, and the reader for your own models
	local s = RS:FindFirstChild(n) or Instance.new("ModuleScript")
	s.Name, s.Source, s.Parent = n, get(n .. ".luau"), RS
end
local K = require(RS.ModelKit)
local files = RS:FindFirstChild("ForgeFiles") or Instance.new("Folder")
files.Name, files.Parent = "ForgeFiles", RS
local x = 0
for _, f in {q(kind(".rbxmesh"))} do -- models: a look now, and their bytes kept in the place for the game
	local bytes = get(f)
	local m = K.build(bytes)
	local size = m:GetExtentsSize()
	K.place(m, CFrame.new(x + size.X / 2, 0, 0), workspace) x += size.X + 3
	local old = files:FindFirstChild(m.Name) if old then old:Destroy() end
	K.store(files, m.Name, bytes)
	task.wait()
end
for _, f in {q(kind(".rbxui") + kind(".rbxfont") + kind(".rbxfx") + kind(".rbxscene") + kind(".rbxpic"))} do -- screens, effects, scenes, shirts: kept in the place
	local n = f:match("([^/]+)%.%w+$")
	local old = files:FindFirstChild(n) if old then old:Destroy() end
	K.store(files, n, get(f))
end
return #files:GetChildren() .. " files are in ReplicatedStorage.ForgeFiles"'''
def serve(folder, port):
    import http.server, functools
    folder = os.path.abspath(folder); kit = os.path.join(HERE, "..", "assets")
    class H(http.server.SimpleHTTPRequestHandler):
        def translate_path(s, path):
            n = os.path.basename(path.split("?")[0]); return os.path.join(kit, n) if n.endswith(("Kit.luau", "ReadModel.luau", "ReadUi.luau")) else super().translate_path(path)
        def do_POST(s):
            """what ReadModel.send and ReadUi.send bring from Studio: only text files with our endings, only into this folder"""
            n = re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.basename(s.path.split("?")[0])); size = int(s.headers.get("Content-Length") or 0)
            if not n.endswith(".studio.json") or size > 60_000_000: s.send_error(400); return
            b = s.rfile.read(size); open(os.path.join(folder, n), "wb").write(b); print("got", n, len(b), flush=True); s.send_response(200); s.end_headers(); s.wfile.write(b"ok")
        def log_message(s, *a): pass
    print(f"serving {folder} on this computer only: http://localhost:{port}/   (stop it when Studio has the files)\n\n----- run this in Studio, Edit mode -----\n" + luau(folder, port), flush=True); http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(H, directory=folder)).serve_forever()

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
