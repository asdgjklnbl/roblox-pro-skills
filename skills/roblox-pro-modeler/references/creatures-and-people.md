# Creatures and people that move

Contents: why bones · ready ones · your own creature · your own person · looking at the moves · into the game · the player becomes someone else · what goes wrong

## Why bones
A creature made of loose pieces is a house with eyes: hollow, stiff, nothing bends. Everything alive gets **one closed skin** for the body and a **skeleton** inside it. Then the skin bends at the knee, and it can stand, walk, attack, be hit and die. The checker warns when a `character` has no skeleton. Do this without being asked: a person who asks for a monster wants one that moves.

## Ready ones
`forge.py item oni` (wolf dragon golem mech phoenix unicorn, pets, `soldier`, `soldier:desert` urban snow black) are complete with bones and moves. `forge.py moves oni walk slam die -o moves.png` shows them moving.

## Your own creature
Copy `recipes/creature.py`. After the body is built:
```python
k = m.bones("man")                                  # man: stands on two legs · beast: four legs, or tail and wings · bird: lives in the air · pet: small, hops
k.bone("Hips", (0, 2.0, 0), (0, 2.7, 0), None, 1.1) # name, joint, far end, parent, how thick the body is round it
k.both("UpperArm", (1.4, 4.4, 0), (2.3, 2.6, -.2), "Chest", .55)      # the right one; the left one is mirrored
k.chain("Tail", [p0, p1, p2, p3], "Hips", .3)       # tails, long necks, tentacles
k.bind("Head", "head", "horn*", "eye*")             # hard pieces that ride on one bone
k.bend("cloth*")                                    # small pieces that bend all the same
```
Joints lie **inside** the limb, at the knee, not at the skin; `r` is about the radius there. `api bones` lists the names each plan knows. `k.opt.update(style="heavy", does=("punch", "slam", "roar", "hit", "stagger", "die"))` chooses how it walks (hero heavy zombie robot cute scared) and what it can do. Fingers are only needed when the hands are seen closely or hold things.
Model it in a pose that is easy to bend: arms a little away from the body, knees almost straight, legs not touching.

## Your own person
Copy `recipes/person.py`. `people.man_bones(m)` gives the bones of a grown person (39 with fingers), `people.body(m, cloth, glove, boot)` the clothes as one skin with folds, gloves and boots. Your work is what tells who it is: head or mask, hat, vest, belt, cape. Things that lie on the body (vests, straps) are cut from the body itself so that they fit: `people._torso().over(gap, thick).keep(block(...))`. Read `people.soldier()` for a full example. A real person is 7 to 7.5 heads tall; more head is a toy, less a giant.

## Looking at the moves
`forge.py moves my_thing.py walk run slam die -o moves.png`: each clip as a row. Look for skin that tears at shoulder and hip (r too small, joint too far out), feet that slide or sink, hard pieces that stay behind (bind them), arms through the belly (`opt["arms_out"]`).
Other moves: write them with roblox-pro-animator, then there `python scripts/moves.py my_attack.json -o my.moves.json`, and here `m.moves("my.moves.json")` or `forge.py moves … --book my.moves.json`. They fit every body with the plan `man`.

## Into the game
The `.rbxmesh` carries skin, bones and clips. Nothing is uploaded. `forge.py serve out` puts the kits and the bytes (`ReplicatedStorage.ForgeFiles`) into the place.
```lua
-- one server Script
local RigKit = require(game.ReplicatedStorage.RigKit)
local Bodies = game.ReplicatedStorage.ForgeFiles
local oni = RigKit.npc(Bodies.oni, { at = CFrame.new(0, 0, -40), health = 300 })
RigKit.hunt(oni, { sight = 60, damage = 15, attacks = { "slam", "claw" } })   -- walks about, runs after players, attacks, dies
RigKit.play(oni, "roar")                                                       -- or by hand; a function as third argument is called on the hit frame

-- one LocalScript in StarterPlayerScripts
require(game.ReplicatedStorage.RigKit).start()                                 -- moves every body on this screen
```
`oni.Humanoid:TakeDamage(20)` makes it flinch; at 0 it falls and is removed after a few seconds.

## The player becomes someone else
```lua
RigKit.wear(player.Character, Bodies.soldier)     -- server. R6 or R15
RigKit.shed(player.Character)                     -- his own body again
```
The avatar is hidden, not removed: speed, hitbox, tools and every animation go on working, and the new body follows them bone by bone. On R6 the elbows and knees, which R6 does not have, are worked out. A held Tool goes to the new hand and the fingers close round it. Do it again on `CharacterAdded`. Only bodies with the plan `man` can be worn.
With `Locomotion` and a pack of roblox-pro-animator the person also walks in a style of his own.

## What goes wrong
- *Nothing moves*: `RigKit.start()` is missing on the client.
- *Attacks push the player along*: `solid` too big; `npc(folder, { solid = Vector3.new(4, 5, 4) })`.
- *It stands in the ground or floats*: the model was not put on the floor with `m.stand()` before `finish()`.
- *Too heavy*: a body is 1.5 to 4 MB in the place. Two to six kinds are fine; copies of one kind cost little.
