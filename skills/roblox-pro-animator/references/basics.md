# From zero: how to animate, and with which tool

Read this first if you have never animated. It assumes nothing. Ten minutes here save hours of guessing.

- [What an animation is](#what-an-animation-is)
- [The two bodies](#the-two-bodies)
- [Which tool for which job](#which-tool-for-which-job)
- [Your first move, step by step](#your-first-move-step-by-step)
- [The twelve ideas behind every good move](#the-twelve-ideas-behind-every-good-move)
- [Why it looks bad: symptom, cause, cure](#why-it-looks-bad-symptom-cause-cure)
- [Numbers worth knowing](#numbers-worth-knowing)
- [What the paid plugins do, and what does it here](#what-the-paid-plugins-do-and-what-does-it-here)

## What an animation is

A few **poses** (keys) at certain **times**, and a rule for how the body travels between them (**ease**). The computer fills in the rest. So there are only three things to get right, in this order:

1. **Poses**: each one readable as a still picture. Bad poses cannot be saved by anything that follows.
2. **Timing**: how many frames lie between them (60 frames = 1 second). Few frames = fast and strong, many = slow or heavy.
3. **Ease**: does it arrive with a bang (`snap`), softly (`out`), or keep creeping (`drift`)?

A move is a sentence: *get ready, do it, feel it, come back.* In keys: guard, wind-up, contact, follow-through, guard.

## The two bodies

| | R6 | R15 |
|---|---|---|
| parts | 6 blocks: head, torso, 2 arms, 2 legs | 15 parts, with elbows, knees, waist, wrists, ankles |
| what tells the story | the **torso**: lean and turn, and the outline | the chain: hips, waist, chest, shoulder, elbow, hand, one after the other |
| arms | a block where the **forearm** would be, free of the shoulder | real arms: mind the elbow |
| legs | straight blocks: wide stance, one line with the back | knees bend: never lock both |
| weak spot | arm melts into the torso | everything arrives at the same time, looks like a robot |
| joints | `Motor6D`s of the torso | one per part, or `AnimationConstraint`s on upgraded avatars: same names, same clip |

An R6 clip does not play on R15 or the other way round. This skill writes both from one spec, and `toolbox.py read` turns a finished clip of one body into the other.

How to know which one is in front of you: count the parts of an arm. One block = R6; two and a hand = R15. In Studio read `Humanoid.RigType`. In a picture or video `mocap.py --look` says it, together with 2D or 3D.

## Which tool for which job

| you have | you want | use |
|---|---|---|
| an idea in words | a move | `toolbox.py guide <kind>`, copy the example it names, change the keys, `roanim.py make` |
| a video (person, anime, Roblox, drawn or 3D) | the same move | `mocap.py clip.mp4 --quality ...` |
| one picture | that pose as a key | `mocap.py picture.png` |
| an existing Roblox animation | see it, judge it, change it, move it to the other body | `toolbox.py read file.rbxmx` |
| an animation that shakes (recorded, captured) | calm motion, crisp hits | `toolbox.py clean file.rbxmx` |
| an animation inside Studio, or only its id | a file | `assets/ReadClip.luau`, then `toolbox.py read` |
| a good move | the other hand, stronger, faster | `roanim.py remix --mirror --power --speed` |
| several hits | a combo, one clip per click | `roanim.py remix a b c --split` and `assets/Combo.luau` |
| an attack that must play while walking | only the upper body | `roanim.py remix a.json --only upper` |
| a finished hit that feels weak in the game | impact | `assets/Juice.luau`: hit stop, shake, view push, trail |
| a finisher | a film camera | `camera` in the spec and `Juice.camera` |
| a move that is nearly good | the last ten percent | `roanim.py judge`, then `polish` |

## Your first move, step by step

A right punch, for both bodies.

1. `python scripts/toolbox.py guide m1`. It prints the poses, the timing and the nearest example.
2. Copy `examples/m1_right.json`. Read its keys aloud: *guard at 0, wound up at 7, hit at 14, a little further at 18, back at 38.*
3. Change **one** thing: contact `body.lean` from its value to 10 more. `roanim.py check`, then `frame move.json 14 --view side`. See what a number does before you change the next one.
4. Work from big to small: body first, then feet, then the hitting arm, then the other arm, then the head, then wrists.
5. `make`, and look at both sheets. Name what you see in words: "the left arm hides in front of the chest". Fix that one thing. Repeat.
6. `judge`. Under 85: read which mark is low, the cure is in the table below.
7. Build it in Studio (`studio.md`), watch it at normal speed, then at a quarter.

## The twelve ideas behind every good move

The classic principles, in the words of this tool.

| idea | what to type |
|---|---|
| **Anticipation**: go the other way first | a wind-up key with the opposite `turn`, `ease: "out"` |
| **Hang**: hold the wind-up while it still creeps | a second wind-up key 5-8 frames later, a bit further, `ease: "drift"` |
| **Snap**: almost no frames before the hit | 3-7 frames, `ease: "snap"` |
| **Follow-through**: go past the hit | a key 4-8 frames after contact, 5-10 degrees more turn, `ease: "out"` |
| **Overlap**: parts arrive one after another | `lag: {"head": 1, "armL": 2}`; hips before chest before arm |
| **Arcs**: hands travel in curves | a breakdown key half way, moved sideways; check the arc sheet |
| **Weight**: the body sinks when it lands, and the heavy part leads | `up` lower on impact, rise slowly |
| **Line of action**: one curve from foot to head | `lean`, `tilt` and the back foot together |
| **Outline**: readable as a black shape | side view, no limb in front of the torso |
| **Exaggeration**: a third more than real | lean 35-55 at contact, not 10 |
| **Contrast**: slow, then fast, then still | long hang, short strike, held pose |
| **Life when standing still** | `drift` in every hold; never two equal keys |

## Why it looks bad: symptom, cause, cure

| it looks | because | do |
|---|---|---|
| like a robot | everything starts and stops together | `lag`, hips one or two frames early |
| weak | no wind-up, or the torso stands still | turn 60+ degrees between wind-up and contact |
| floating | the hips stay at one height | `up` lower in wind-up and landing |
| like skating | feet move while they carry weight | same `foot` in both keys, or lift it |
| mushy | the hit is slower than the wind-up | fewer frames before contact, `snap` |
| frozen | a hold with two equal keys | `drift` a few degrees |
| shaky | too many keys, or a raw capture | delete keys; `toolbox.py clean` |
| like falling | lean without a leg under it | front foot forward, wide stance |
| broken elbow or knee | target too close or behind | move the `hand` out, change `elbow_out` |
| fine alone, weak in the game | no impact | hit stop, shake, sound on the `Hit` marker |

## Numbers worth knowing

At 60 frames a second:

| part of a hit | light | heavy |
|---|---|---|
| wind-up | 5-8 | 12-20 |
| hang | 0-3 | 5-10 |
| strike | 3-5 | 5-7 |
| follow-through | 3-5 | 6-10 |
| hold | 2-5 | 8-14 |
| back to guard | 12-20 | 25-40 |
| hit stop in the game | 2-3 | 5-8 |

Torso at contact: lean 20-35 light, 35-55 heavy; turn 60-90 from the wind-up. Stance 1.6-2 studs in a guard, 2.5-3.5 in a lunge. Breathing in an idle: 0.05-0.12 studs up and down, once in 2-3 seconds.

## What the paid plugins do, and what does it here

| known from plugins | here |
|---|---|
| dragging hands and feet, joints follow | `hand`, `aim`, `foot` targets, solved for both bodies |
| easing curves and presets | `ease`, made for fights: `snap` `whip` `drift` `settle` ... |
| ghosts of the neighbouring frames | the arc sheet and the 3D viewer of `make` |
| mirror, copy poses, scale time | `remix --mirror`, `poses`, `remix --speed` |
| R6 to R15 converter | `toolbox.py read` |
| video to animation | `mocap.py`, which also compares its result with the video |
| smoothing | `toolbox.py clean` |
| camera, field of view and shake tracks | `camera` in the spec, `Juice.luau` |
| weapons in the hand | `prop`, `Weapon.luau` |
| nothing comparable | numbers that say what is wrong (`check`), a mark (`judge`), and a tool that improves the move by itself (`polish`) |
