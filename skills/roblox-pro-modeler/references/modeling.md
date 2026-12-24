# Modeling

Contents: axes · which tool for which form · budgets · weapons and grips · creatures · things and vehicles · paint · moving parts · repair · mistakes that cost time

## Axes
Units are studs. +X right, +Y up, front = -Z (Roblox). Things stand on y = 0 (`m.stand()`). A weapon has its palm at (0,0,0), its working end along -Z, its cutting edge down (-Y). A character is 5 tall, 4 wide, 1 deep; the hand closes round about 0.25.

## Which tool for which form
| Form | Tool |
|---|---|
| fantasy blade, axe head, wing, fin, sign, emblem: anything you can draw from the side | `curve(...)` or `poly(...)` → `epic.cut(shape, thick, "blade" / "round" / "bevel")`, or `plate(shape, thick, edge=[...])` |
| pot, barrel, column, wheel, potion, lamp | `lathe([(radius, height), ...])` |
| horn, tail, rope, branch, handle, hose | `tube(points, [radii], smooth=6)` |
| body whose outline changes along its length: boat, car, boot | `loft` or `rings` |
| face, creature, muscle, cloud, slime, rock, helmet | `blob`: `ball_`, `limb`, `snake`, `.join(b, soft)`, `.cut(b)`, `.mesh(tris, detail)` |
| machine or building part | `box(x, y, z, bevel=.05, n=2)`: a bevel catches light, a sharp box looks dead |
| logo or drawing | `trace(picture)` → `plate`; round toy: `epic.puffed(picture)` |
| many of one | `.ring(n)`, `.row(n, step)`, `.mirror()` |
Ready with character, to use or to read before an own one: `api relics` (hero weapons), `api town`, `api wild`, `api beasts`, `api people`.
Then `.bend`, `.twist`, `.taper`, `.bumps`, `.facet` (low-poly look), `.warp(fn)`.

## Budgets (checked by `finish()`, which reduces what is too much)
Prop 3,000 · weapon 5,000 · character or boss up to 14,000 · worn accessory at most 4,000 (Roblox's rule) · one MeshPart at most 20,000 triangles. Pictures at most 1024. Give the face, emblem and blade `sharp=1.5` to `2`; the inside of a cape `.6`. `Model(name, kind, tris)` sets it.

## Weapons and grips
`epic.grip_(m, length, hold, trim)` or `arms.handle` makes a grip round the origin and tells the model where the palm is (`m.grip(at, hand, second, turn)`). One hand: grip 0.8 to 1.0. Two hands: 1.5 to 1.9 and `second=(0, 0, z)`. Guard in the plane of the blade (Y), never across its flat side. Shield: grip in the middle, face to -Z. Gun: `arms.gun`, the grip hangs down. Always add `Tip`, `TrailTop`, `TrailBottom`; for guns `Muzzle`.
Rarity must show without words: common = plain steel; rare = colour and a gem; epic = other outline; legendary = gold, wings, glow; mythic = broken pieces that hover, runes, light. `epic.evolve("sword")` shows how the same sword climbs. Pieces that hover on purpose: `m.floats = ("shard",)`.

## Creatures
Everything alive gets bones: read `references/creatures-and-people.md`. Here is only the form.
Model the big masses as one `blob` that melts (`soft` .2 to .5), then put eyes, teeth, horns, claws and plates on as own pieces with their own paint. Head larger than life (a boss 1.2 to 1.35 times, a pet half its height). Eyes: ball, pupil, a small white light point; brows give the mood. Feet need a flat sole. A pose that leans or turns the head is alive; perfect symmetry is a statue. Look from the front at game distance first: if the face does not read there, detail will not save it.

## Things and vehicles
Real things have thickness, rims, feet, hinges and a reason to stand. Wheels are units with a hinge along X. Add sockets for what the game needs: `Seat`, `Exhaust`, `Door`. Trees and rocks: `props.tree(seed=…)`; use several seeds, one tree copied is seen at once.

## Paint
A paint is a list of layers, `paint.steel().add(paint.scratches())`. `shade` and `edges` make any colour look finished; `vary` keeps large faces alive; `fade` leads the eye to the tip; `where(test, layer)` puts snow or moss on top only. Darker means cooler, lighter means warmer. Toy games: `plain`, `toon`, strong colours, few layers. Dark games: `rust`, `dirt`, low saturation, one light colour.

## The finest layer
`api detail`. Patterns (`scroll filigree braid flames circuit runes laurel`) are cut in, raised or laid in with metal or light: `gold().add(engrave(filigree(2, .6), "x"))`. Machines: `panels`, `rivets`, `lights`. Nature: `bark`, `feathers`, `tufts`, `leafy`. Whole materials: `damascus hamon enamel car_paint pearl velvet silk obsidian brushed`. Also `chips` for old stone, `chain`, `rope`, `drape` for cloth with folds.
One zone gets it, the rest stays quiet. Then `forge.py zoom thing -o close.png` and look at each piece large: lines broken? pattern stretched or mirrored? too fine to see? Detail finer than .02 studs is lost.

## Moving parts
`m.unit("Lid", pivot=(0, 2, .9), hinge=(1, 0, 0), limits=(0, 100))` and `m.add(..., unit="Lid")`. ModelKit makes a Motor6D from it, so a script turns it with `Transform`. Look at it open: `m.items(turn={"Lid": 80})`.

## Repair a file that exists
`forge.py fix old.glb --tall 5 --turn 180 --tris 3000 --kind prop -o out` (GLB, GLTF, OBJ). It joins loose corners, drops double faces, turns faces outward, covers holes, keeps the old picture and puts soft shade over it, sets size and ground, reduces, checks. Files made for glTF look to +Z: `--turn 180`.
A model made of parts in the user's game: `forge.py upgrade` (SKILL.md, "The user's own model").
For exact edits use it from Python: `m, did = fix.mend("old.glb")`, then `for q in m.pieces: print(q["name"], q["mesh"].size)`; swap one: `q["paint"] = paint.gold()`, `q["mesh"] = q["mesh"].scale(1, 1.2, 1)`, `m.add(...)`, `m.finish()`. A piece reported as STILL NOT CLOSED should be built anew. Only work on files the user may change.

## Mistakes that cost time
- Judging from one side. Bad joints show from behind and above.
- Everything detailed: nothing stands out. Keep quiet areas.
- Pieces that only touch. Sink them .02 to .05 into each other, or they float after rounding.
- Two faces in one plane shimmer. Move one by .01.
- Thin parts (under .04) vanish at distance. Fantasy likes thick.
- Pure black, pure white and full saturation over large areas look cheap.
- Text on a model mirrored on the back side: use `epic.both`.
