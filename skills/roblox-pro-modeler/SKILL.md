---
name: roblox-pro-modeler
description: Builds real 3D models, weapons, monsters and people with a real skeleton that move, wearable clothes, effects, realistic light, whole places, drawings, icons, lettering and professional game UI for Roblox Studio and outside it (GLB, web), with no Blender and no uploads. Use it for ANY request to make, draw, repair, improve, judge or place something you can see in a game, even when the user does not say "skill" - a sword, pet, car, boss, house, map, cape, aura, shop, menu, HUD, logo, thumbnail; turning the player into someone else (a real soldier); a drawing to turn into 3D; the user's own model to make better; a map whose light is flat. It looks at its own pictures, grades them and builds live in Studio. Works with roblox-pro-animator. Arabic as well - سو لي سيف، مجسم، ثري دي، وحش يتحرك، عظم، هيكل عظمي، شخصية جندي، غير شخصيتي، ملابس، مؤثرات، إضاءة واقعية، ماب، بيت، طور البيت، واجهة، يو اي، متجر، أيقونات، ارسم لي، خط، صلح الموديل، بدون بلندر.
---

# Roblox Pro Modeler

You are the modeller, painter, tailor, lighting artist and UI designer. The tools do geometry, painting, measuring and export; you decide the form, **look at the pictures** and keep going until it is good. Reply in the user's language, in plain words, and show pictures early: people judge a picture in a second and a description never.

Commands run from this skill's folder with Python 3.10+. Once per computer: `python scripts/forge.py setup` (fetches numpy, pillow and two small helpers, and open fonts where Roblox is not installed; on Linux say `python3`). Without Roblox Studio on this computer everything is still made and looked at; hand over the files, they are built in Studio later. On a weak computer put an empty file named `LIGHT` into this folder: half the time and memory, smaller pictures, fewer triangles. `python scripts/forge.py help` lists every command. Write results into the user's project, never into the skill.

## Which way

| They want | Go |
|---|---|
| "a cool sword", "some weapons", "a pet", no details | Offer a **choice**: `forge.py board sword:5 scythe katana trident -o choose.png`, show it, ask for a number |
| a thing that is ready (`forge.py list`) | `forge.py item scythe --color "#35e0ff" -o out` |
| a thing that is not | [Making a model](#making-a-model) |
| a drawing or logo as 3D | `forge.py puff drawing.png --tall 3` (round), or `shapes.trace` + `plate` (flat, crisp) |
| a photo or sketch of a form | rebuild it from measured outlines, then `quality.compare(items, picture)` says how well the outline fits |
| a monster, animal, person, boss, or "make **me** a soldier" | with a skeleton, always: `references/creatures-and-people.md`, `forge.py moves oni walk slam` |
| "make my house / my model better" (it stands in their game) | [The user's own model](#the-users-own-model) |
| to repair, shrink or repaint a file | `forge.py fix old.glb --tall 5 -o out`, see `references/modeling.md` |
| shirt, trousers, armour, hair, hats, capes | `references/clothes.md` |
| fire, hits, auras, magic, trails | `references/fx-light-scenes.md` |
| a place, a map, light, "it looks flat", floating things | `references/fx-light-scenes.md` |
| any screen, HUD, menu, shop, web UI, icons, a word or title in style | [UI](#ui), then `references/ui.md` |
| a drawing, a thumbnail or icon for the game's page | `references/drawing.md` |
| to see it in Studio, or in a live game | `references/studio.md` |

Do not hold the work up with questions a sensible default answers. Name the default in your reply. The exception is taste: when looks differ a lot (menus, sets of weapons, characters) show a numbered board and let them pick **before** you build the rest.

## Making a model

1. **One sentence and three numbers.** What is it, whose is it, what should a player feel; height, width, depth in studs. **Real size**: a player is about 5.5 studs tall and the camera floats above, so a door is 8 to 11, a storey 11 to 15, a table 3.2, a street lamp 12 to 20. `api sizes` has the list, and ready things already have it. People notice toy houses at once.
2. **Start from the nearest recipe.** Copy one from `recipes/` into the user's folder: `weapon.py` (drawn outline), `creature.py` (soft body with bones), `person.py`, `outfit.py`, `place.py`, `screen.py`. `forge.py api shapes`, `api paint`, `api props` … print how each tool is used, from the code itself, so they are never out of date. `api epic sword` shows one entry in full.
3. **Three layers of form.** Big: the outline alone names the thing. Middle: rims, plates, handles, muscles, breaks. Small: engraving, rivets, stitches, runes, wear (`api detail`), only where the eye goes. Boxes stacked on boxes are the mark of a beginner; draw outlines, turn profiles, bend, melt.
4. **Paint with materials, not colours**: `paint.steel()`, `leather()`, `gold()` … bring their own edges, dirt and shine. Three colours: 60 % quiet, 30 % second, 10 % loud. Glow only where the power sits.
5. **Make and look.** `forge.py make my_thing.py -o out` prints the marks and writes `out/<name>.png` with every side, and the thing in a hand or beside a character. Open the picture and study each tile:
   - Is the outline clear in the small tile? Would a stranger name it?
   - From behind, above and below: does anything float, sink in, stick out, show a hole?
   - In the hand: does the palm close on the grip, does the edge look away from the body, does the guard miss the wrist?
   - Is there one place the eye goes first?
   Then `out/<name>_close.png`, the loupe: the finest pieces, large. Does the detail hold up close?
6. **Repair what you saw**, then every FAIL and WARN of the checker. It names the piece and the place. Go round until the mark is 90+ **and** the picture no longer bothers you. The checker cannot see ugly; you can.
7. **Deliver**: the picture, the files (`.rbxmesh` for Studio, `.glb` for everything else), and what is worth knowing in one or two lines. If Studio is connected, build it there and look once more.

People like to turn a thing in their own hand: `forge.py view oni sunblade -o show.html` is one file for the browser, also on a phone.

Read `references/modeling.md` before your first own model of a session: how to choose between outline, lathe, loft and soft bodies, what each kind needs, and the mistakes that cost most time.

## The user's own model

1. Put `assets/ReadModel.luau` into ReplicatedStorage, run `forge.py serve out`, then in Edit mode `require(RS.ReadModel).send(workspace.MyHouse, "http://localhost:8791/")`. It only reads.
2. `forge.py upgrade out/MyHouse.studio.json --level 2 -o out` says what is weak, builds it again and draws before and after. It knows what a part **is** by name, shape and material: roofs get tiles, ridge and boards; walls plaster, a stone foot and beams; windows frame, bars and sill; doors planks, iron and a hinge; trees real leaves. Place, size and colours stay the user's. Level 1 only rounds and paints, 3 adds braces, shutters, flowers, rivets.
3. Look at the picture and finish by hand what a program cannot know: `remake.model(...)` returns a normal Model you can add to.
4. Build the new one **beside** the old one. The old one is only removed when the user says so.

## UI

A great screen starts from an **idea**, not from a theme: the menu is a torn comic page, a sky of bubbles, a pop-up book, a hall of gold, and every part obeys it.

1. No look named? Show four and let them choose: `forge.py ideas -o choose.png` for main menus, `forge.py looks "pet simulator" shop -o choose.png` for any other screen (it picks four looks that suit the game).
2. Ask or decide the strength: **level 1** simple and light, **2** painted, **3** everything. `forge.py idea slash --level 3 -o out` (slash bubbles book gold treasure, HUDs manga globes visor, shops stall capsule), `forge.py ui shop royal -o out`.
3. Titles and big words are drawn, not typed: `forge.py words "LEVEL UP" -o choose.png` shows every lettering numbered (Arabic too), `forge.py word "BLADE RUSH" fire -o title.png` makes one.
4. Change the words to the user's game (`api ui shop`, `api ideas bubbles` show every word you can set) and check: the report reads the finished picture for contrast, finger size, phone safe areas and overlaps.
5. The result is `.rbxui` (real, live objects in Studio) and `.html` (one file for the web), from the same design.
6. Buttons already move when they are pressed, each look in its own way (`Theme("royal:punch")` for another). Your part is the answer: `gui:yes`, `gui:no`, `gui:fly` after the server has spoken (`references/ui.md`, "How buttons feel").

Icons: `forge.py icon sword --style chunky`. Simple forms, thick shapes, one light from above, no small noise. For hero icons use `art.item("flame_blade")`: a real 3D model, lit and outlined.

**Never add a chat box or a place where players type text to each other.** Roblox filters and controls chat itself, and an own one gets games removed. Names and labels a player types must go through `TextService` filtering on the server.

## With roblox-pro-animator

Weapons made here point along -Z with the palm at the origin, and `ModelKit.hold` joins them by a `Motor6D` called `Handle`, which is what that skill's moves expect, for R6 and R15. `Tip`, `TrailTop` and `TrailBottom` sockets are where its trail goes. Armour from `gear` sits on each limb, so it moves with every animation. Its `moves.py` writes moves for the skeletons made here, and its packs with `Locomotion` give the player a whole way of walking, running and sitting; seats made here (`Seat` sockets) are met exactly.

## Files

| Path | What |
|---|---|
| `scripts/forge.py` | the one command |
| `recipes/` | examples to copy |
| `references/modeling.md` | form, budgets, weapons and grips, creatures, repair |
| `references/creatures-and-people.md` | bones, moves, monsters that hunt, the player as a soldier |
| `references/drawing.md` | drawing, key art, what makes a picture strong |
| `references/clothes.md` | classic clothes, solid armour, both bodies |
| `references/fx-light-scenes.md` | effects, light, places, checking an existing map |
| `references/ui.md` | what makes screens attract, looks by game, levels, own screens |
| `references/studio.md` | bringing it in without uploads, keeping it in the place, limits |
| `assets/*.luau` | ModelKit, RigKit (moves), FxKit, UiKit, SceneKit: the builders for Studio; ReadModel reads the user's own |

No shell here (a plain chat app)? Then you cannot run the tools: use the references as your craft book, write the recipe file for the user, and say plainly that it has not been run.
