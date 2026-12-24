# The pose spec

One JSON file describes the move once; the engine solves it for R6 and for R15. `//` comments are allowed.
Copy the nearest file from `examples/` and change it: that is faster and better than an empty page.

- [Axes and units](#axes-and-units)
- [Top level](#top-level)
- [A key](#a-key)
- [Tracks](#tracks)
- [Easing](#easing)
- [R6 and R15 differences](#r6-and-r15-differences)
- [Weapons and props](#weapons-and-props)
- [Mistakes that cost the most time](#mistakes-that-cost-the-most-time)

## Axes and units

The character looks forward, the floor is at 0. Every position is `[right, up, fwd]` in studs, every angle in degrees, all from **the character's own** right and left. The standard body is 5 studs tall, an arm is about 2 studs long, a leg 2.

| word | plus means |
|---|---|
| `right` `up` `fwd` | to its right, up, forward |
| `lean` | chest forward (bowing) |
| `turn` | chest to its **left** (counter-clockwise from above). Right shoulder comes forward |
| `tilt` | sideways to its right |
| `swing` | limb forward and up. 90 = straight ahead, 180 = overhead, -40 = behind |
| `raise` | limb away from the body, to the side |
| `twist` | limb turns inward around its own length |
| `elbow` `knee` | bend; 0 = straight |

## Top level

| field | meaning |
|---|---|
| `name` | file and clip name |
| `kind` | `m1` `heavy` `finisher` `idle` `walk` `run` `jump` `land` `dash` `hit` `block` `emote` `other`. Picks the timing rules and the default priority |
| `keys` | the list of keys, in time order, first at 0 |
| `loop` | true for idle, walk, run. The last key becomes a copy of the first |
| `priority` | `Core` `Idle` `Movement` `Action` `Action2` `Action3` `Action4` |
| `speed` | 1.2 plays everything 20% faster, no other edit needed |
| `after` | written by `remix --split` for a clip that goes on from the hit before it. Keep it: it joins the clips without a jump, and the checker then knows that the hit before was the wind-up |
| `lag` | frames a track runs late: `{"head": 1, "armL": 2}`. This is what makes a body look like it is made of parts. Never lag the limb that hits |
| `events` | markers for code: `[{"f": 14, "name": "Hit", "value": 1}]` |
| `prop` | a weapon: `{"length": 4, "hand": "R", "shape": "hammer"}`. Shapes: `sword` (default) `dagger` `hammer` `axe` `spear` `staff` `gun` |
| `strike` | `handR` `handL` `footR` `footL` `prop`: which part hits, if the checker guesses wrong |
| `poses` | your own named poses, usable in `pose` |
| `rigs` | `["R6"]` or `["R15"]` to make only one |
| `length` | total seconds, if longer than the last key |
| `travel` | true if the feet are meant to move over the floor |
| `exclude` | parts left out of the export, so another animation can own them (for example legs for an upper-body attack) |
| `auto_drop` `auto_clear` | on by default: the body sinks a little when a foot could not reach; hands are pushed out of the chest and head |
| `camera` | a film camera for finishers: `[{"f": 0, "from": [5, 3, 8], "at": [0, 3, 0], "fov": 55}]`, measured from the character's feet, `"cut": true` jumps instead of gliding. `make` writes `<name>_Camera.luau` for `Juice.camera`; see `finisher` |
| `r6_lean` | how much further R6 leans in strong poses; see [R6 and R15 differences](#r6-and-r15-differences) |
| `note` | free text |

## A key

```json
{"f": 14, "label": "contact", "ease": "snap",
 "body": {"fwd": 0.5, "lean": 18, "turn": 62},
 "armR": {"aim": [0, 4.1, 7]}, "armL": {"hand": [-0.9, 0.1, -0.2]},
 "R6": {"armL": {"hand": [-1.4, 0.2, -0.6]}}}
```

- Time: `f` (frames, 60 per second) or `t` (seconds). One of the two.
- `label`: free, but `contact`, `hit` and `impact` mark the exact frame of the hit. Every m1, heavy and finisher needs one.
- `pose`: start from a named pose: `stand`, `guard` (left foot leads), `sword_guard`, or your own. `"mirror": true` flips it.
- A key only states **what changes**. A track that a key does not mention keeps moving smoothly to its next mention. To hold a part still, state it again.
- `ease` on the key counts for every track in it; `ease` inside a track counts for that track.
- `R6` / `R15`: extra values for that body only.

## Tracks

**body** (`right up fwd lean turn tilt`): the whole torso. `up` -0.3 is a light crouch, -1.0 deep. The feet stay where they are and the knees bend by themselves.

**hips** (`lean turn tilt`, R15): the hips against the chest. Left alone, they take their share of the turn.

**head** (`lean turn tilt`): the head looks forward at the target by itself, however the chest turns. These angles are added. `"follow": 1` glues it to the chest.

**armR / armL**, one of:
- `swing raise twist elbow`: angles. Best for free arms: walks, dances, relaxed arms. On R15 the palm follows with `wrist` (bend), `wrist_side` and `wrist_twist` (palm up or down), in any of the arm forms.
- `hand: [r, u, f]`: palm position measured **from the middle of the chest**, turning with it. Best for guards and loading. `"space": "world"` measures from the floor instead, and `"pin": true` with it nails the hand there. `elbow_out` 0..1 lifts the elbow (default 0.35).
- `aim: [r, u, f]`: straight arm towards a **world** point. Best for the moment of a punch: aim at the target's chin, `[0, 4.1, 7]`.
- `"hold": true` with `at`: this hand grips the weapon held by the other one. `at` is the distance in studs along the weapon: 0.8 = in front of the first hand, -0.5 = behind it. State it in the first key and it keeps holding; change `at` to let the hand slide.

**legR / legL**, one of:
- `foot: [r, u, f]` in **world** studs, with `yaw` (toes out), `pitch` (plus = heel up). Default choice: planted feet stay planted. `"slide": true` tells the checker a foot is meant to move.
- `swing raise twist knee ankle`: angles, for kicks and air poses.

**prop**, one of:
- `aim: [r, u, f]`: the weapon points at a **world** point. The easy way: `[0, 9, -3]` raised behind the head, `[0, 4, 8]` at the target, `[0, 0.6, 6.4]` a hammer head on the ground.
- `extend yaw roll`: angles against the hand. `extend` 0 = square to the arm, 90 = in line with it.

## Easing

`ease` describes how the motion **arrives at** that key.

| ease | feels like | use on |
|---|---|---|
| `snap` / `in` | hangs, then slams in at full speed | the contact key |
| `out` | leaves fast, brakes | wind-up, follow-through |
| `whip` | almost there at once, then creeps | very fast poses with a moving hold |
| `drift` | slow creeping | holds, so nothing freezes |
| `inout` | soft both ways | back to guard |
| `settle` / `back` | overshoots and returns | landing, stopping, cartoony |
| `auto` | flows through the key without stopping | walks, runs, breakdown keys |
| `linear` `hold` | robot / jump | rarely |

## R6 and R15 differences

- R6 has no elbows, knees or waist. **The block arm lies where the R15 forearm is, a bit in front of it**, the way professionals place it. It is not glued to the shoulder, and a gap there is right. The engine solves a hidden jointed arm and lays the block on its forearm: a bent arm sits on the forearm, a hanging arm goes back to its shoulder, a straight strike shoots out past the shoulder by about half an arm.
- So write arms once, for R15. Read an `armR` with `elbow: 90` on R6 as "a horizontal block in front of the chest", not as a bent arm.
- `reach` in an arm (studs, -0.8 to 0.8) slides the R6 block along itself: plus = further out past the fist. Use it for one key that needs more stretch, `"R6": {"armR": {"reach": 0.3}}`.
- `R6` arm values are for poses that read badly as a block, mostly a hand folded close to its own shoulder: move that hand 0.3-0.6 studs forward (see `m1_right`, key `windup`).
- **Blocks stay out of each other.** The engine moves an R6 arm out of the head, chest and legs by itself; an arm that holds a weapon turns around its grip. A leg has no knee, so when the body sinks the planted feet go further out and the body comes up a little, instead of the leg going into the torso. `check` says `blocks` when something is still inside: give that key an `R6` hand further out or in front. Two hands on a weapon above the head never fit an R6 body: let the second hand go during the wind-up, point it at the target, and grab again on the hit (see `hammer_slam`).
- On R15 the elbow swings out by itself when a forearm would sit inside the chest or the head; the hand stays where the pose puts it. If `check` still says `blocks`, the hand is too close to the body: move it forward.
- The torso tells the pose on R6. In the strong keys of `m1`, `heavy`, `finisher` and `dash` the engine leans the R6 torso further by itself (a guard stays as it is). `r6_lean` at the top level sets how much: 1 = same as R15, 1.5 = the default of a punch. A key with its own `R6` lean or tilt is left alone.
- Always look at both sheets. Fix one body with an `R6` or `R15` block, never by spoiling the shared key.
- Fingers do not exist on either standard body.

## Weapons and props

`"prop": {"length": 4, "hand": "R"}` draws the weapon in the preview and exports a joint called `Handle` (a Motor6D from the hand to the weapon). Without that Motor6D in the game the sword sticks to the hand at one angle: see `studio.md`.
Wind-up: blade at its highest or furthest point. Contact: arm and blade nearly in one line towards the target. Follow-through: the blade travels on past the body, 60 degrees or more.

## Mistakes that cost the most time

- `turn` the wrong way round. Right punch: wind-up **minus** (right shoulder back), contact **plus** (right shoulder forward).
- A foot target out of reach of the crouch: the leg pops. Lower `body.up` or bring the foot closer.
- `hand` for the hit instead of `aim`: the fist ends up short.
- `ease: "out"` on the contact key: the fist brakes before it hits.
- Moving only the arm. If the chest does not turn 60-120 degrees between wind-up and contact, no arm pose saves the punch.
