# Effects, light, places

## Effects
`forge.py fx hit fire aura --color "#35e0ff" -o out`: sheet of moments, marks, `.rbxfx` for FxKit. Own ones: `e = fx.Effect("ice_nova", "hit"); e.emit(...); e.light(...); e.shake(...)`.
Four layers make an effect: a **flash** (0.08 to 0.15 s, large, bright), a **shape** that tells what it is (ring, slash, bolt, circle), **bits** that fly in the direction of the force, and a **rest** (smoke, glow) that stays half a second longer. Fast start, slow end: high speed with drag. Colour goes from near white in the core to the main colour to dark. Two colours, not five. Small hits must stay small, or the big one means nothing. The report warns when an effect covers the fighters or cannot be seen by day.
**Strong ones** (`api power`): ground_slam heavy_hit crit claw energy_wave meteor tornado smite shadow black_hole flame_slash … · for moving: run_dust jump land dash teleport · weather: rain snowfall petals fireflies mist sunbeam · rewards: confetti coin_burst hatch unlock. They follow five beats: gather, flash (1 to 3 frames, the only pure white), shape, bits, rest, with a dark layer behind the bright one so that they are seen by day. `forge.py fx ground_slam meteor --color "#ff5a3c" -o out`.
**The player's own screen**: `FxKit.screen("impact" | "hurt" | "speed" | "focus" | "flash" | "heal")`, `FxKit.number(position, "128", {crit = true})`, `FxKit.ghosts(character, .4)` behind a dash, `FxKit.weather(fx)` goes along with the camera. Use the strong ones rarely: what happens at every hit is soon not seen.
Everything deserves an answer: a step raises dust, a landing presses it outward, a door creaks light, a coin sparkles, a button throws pieces (that one is in UiKit). Small for small things.
In time with an animation: play the hit on the contact frame, the trail from the start of the swing to just after contact.

## Light
**Three degrees**, chosen by the user or by the game: `forge.py light sunset --real 1|2|3`. 1 like a game: clear, colourful, everything readable, light for weak phones. 2 natural: softer shade, warm sun against a blue sky light, haze. 3 like a photograph: low sun, strong contrast, deep shade with light bounced into it, bloom only where it is truly bright, a little depth of field. `forge.py light -o choose.png` shows the three next to each other; offer them when the user speaks of light. For their open place `forge.py light day --real 3` prints Luau; `SceneKit.undo()` takes it back.
How real light works, and so how to build it: the sun is warm and hard, the sky is blue and soft and fills the shade, so shade is never grey. A lamp of 2700 K is orange beside daylight (`SceneKit.kelvin(2700)`). Light falls off with the square of the distance: many small lamps instead of one that reaches far. Bright things need dark ones beside them. Metal and glass only look real when there is something to mirror: a sky, a window, a lamp.
`scene.LIGHT`: day morning sunset night dark overcast snow desert neon magic lava indoor. Light has three jobs: show the way, set the mood, part the figure from the background. Warm lamps in cold surroundings pull players; put them at doors, chests and turns. Night is blue and readable, never black. Haze gives depth; too much washes colours out. Few shadow lamps: they are dear, 1 to 3 in view.

## Places
Sizes are real (`api sizes`): stand in the picture `eye` and ask whether you could walk through that door. Buildings and nature with character: `api town`, `api wild` (cottage tower stall windmill bridge shrine_gate …, oak pine blossom willow cliff waterfall …; `oak:2` is another seed). Mountains at the horizon: `far=True`.
`recipes/place.py`, `forge.py scene my_place.py -o out`. Say relations, not numbers: `on="table"`, `against="house", side="front", up=6`, `beside=`, `face="spawn"`, `.row`, `.circle`, `.scatter`. The tool drops things onto what is below them and keeps paths free. `s.way("spawn", "chest")` demands a free way; `s.focus(name)` names what must be seen first.
Look at `hero` (whole), `eye` (what a player sees at the spawn) and `_map.png` (blue ways, red places nobody can reach). A good place: one landmark, ways that lead to it, large, middle and small things, groups with gaps instead of an even spread, borders closed by nature rather than by invisible walls. Work big to small and stop while there is still empty ground.

In the game: the server builds it (`SceneKit.build`), each client adds the shine (`SceneKit.polish`), see `references/studio.md`.

## A map that exists in Studio
With SceneKit in ReplicatedStorage, Edit mode:
```lua
local S = require(game.ReplicatedStorage.SceneKit)
local found = S.inspect(workspace.Map, 40)   -- floating, sunk, unanchored, shimmering, stacked, too many lamps
for _, f in found do print(f.text) end
```
Tell the user what was found and what you would change; `S.repair(found)` moves and anchors parts, so run it on their own map only after they agree. `S.light(bytes)` sets the light of a scene file, `S.undo()` brings the old light back.
