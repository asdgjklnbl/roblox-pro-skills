# Video → Roblox animation

`scripts/mocap.py` watches a clip, fits a skeleton to the character in it, checks that skeleton against the video again and again, corrects it, and moves the result onto R6 and R15. It reads real people, drawn characters and Roblox characters.

- [Before the first run](#before-the-first-run)
- [Ask for the level first](#ask-for-the-level-first)
- [Running it](#running-it)
- [One picture](#one-picture)
- [What comes out](#what-comes-out)
- [Read the result with your own eyes](#read-the-result-with-your-own-eyes)
- [From capture to professional](#from-capture-to-professional)
- [When it goes wrong](#when-it-goes-wrong)
- [What to tell the user honestly](#what-to-tell-the-user-honestly)

## Before the first run

`python scripts/setup_mocap.py --check` says whether the readers are there. If not, `python scripts/setup_mocap.py` fetches them once: about 1 GB, in the folder `ProAnimator` in the user's home folder. Tell the user the size and the place and get their yes first.

The clip has to be a file. If the user only has a link, ask them for the file.

## Ask for the level first

If the user has not named one, ask, in their language, before running:

| | for | what it does |
|---|---|---|
| **super** (فائق) | the final animation | every frame, seven looks each, hands and fingers, up to 8 correction rounds |
| **medium** (متوسط) | most moves | every frame, three looks, hands, up to 3 rounds |
| **weak** (ضعيف) | seeing the idea | every 2nd-3rd frame, one round |

Without `--quality` the tool prints this question and stops, so it cannot be forgotten.

## Running it

```
python scripts/mocap.py clip.mp4 --quality super --name Kick --kind heavy -o out
```

Useful options:
- `--look`: numbers the characters in `<name>_who.jpg` and says for each one what it is: a person, an R6 or an R15 character, drawn flat (2D) or a 3D picture. Use it whenever more than one is visible, look at the picture, then `--who N`.
- `--start 2.1 --end 3.4` (seconds): cut to the move itself. The single most useful option: a 1-3 second move gives a better and much faster result than a whole clip.
- `--kind`: same list as in a spec. It chooses the priority and what the checker expects.
- `--loop`: finds the best place to loop. For walks, runs, idles, dances.
- `--travel stay|keep|auto`: stay on the spot, or keep the ground covered. Games usually want `stay`.
- `--subject person|drawing|roblox` and `--body R6|R15`: when the guess printed under "readers" is wrong.
- `--rig file.json`: the user's own character (see `studio.md`).

Long clips take minutes. Run them in the background and tell the user.

## One picture

```
python scripts/mocap.py pose.png --name Windup -o out
```

Takes a photo, drawing, comic panel or a frame of a video (png, jpg, webp, bmp) and prints the pose as a ready key: `"body"`, `"armR"`, `"legL"` and so on. No level is needed. Uses:
- **Story poses from references**: the user sends a wind-up and a contact picture. Read both, put the two keys in one spec, add guard, timing and follow-through yourself.
- **Repairing a capture**: save the one video frame that went wrong, crop it so that the character is large, read it alone, and replace that key.
- A pose you cannot describe in numbers: find or draw a picture of it.
Look at `_compare.jpg` here too. A flat drawing hides depth even more than a video does, so check the side view on the sheet.

## What comes out

| file | use |
|---|---|
| `<name>_compare.mp4` / `.jpg` | the video next to the skeleton and the Roblox bodies. **Look at the jpg every time** |
| `<name>_R6_sheet.png`, `<name>_R15_sheet.png` | the poses |
| `<name>_R6.lua` / `.rbxmx`, same for R15 | into Studio, see `studio.md` |
| `<name>.spec.json` | the same motion as an open spec: a short list of keys you can edit, judge, polish and remix |
| `<name>_report.json` | the difference overall and per body part, certainty, finger curl |
| `<name>.html` | 3D viewer |

## Read the result with your own eyes

The number at the end ("difference from the video, % of body height") says how well the skeleton covers the picture. It cannot see depth mistakes: an arm pointing at the camera and one pointing away look alike in one picture. So:
1. Open `_compare.jpg`. For each column: same side forward? Same knee bent? Hands at the same height? Facing the same way?
2. Below 1% is close; 1-2% is usable; above 2% look for the part that is off in the report.
3. `certainty` under 0.6 means a flat drawing or an unclear view: check left/right and front/back with extra care.
4. `not_visible` lists parts the camera never saw. They are invented. Say so. In a half-body shot the legs simply stand on both feet: give them a pose of their own in the open spec when the move needs one.

If a part is wrong in one stretch, correct those keys in `<name>.spec.json`: read the pose from the video frame and write it, as with any spec. Then run `roanim.py make` on it and compare with the video frame again. Repeat until nothing you can name is different.

## From capture to professional

A capture copies the performer, with their hesitations. A game move is cleaner and stronger. For the open spec:
1. `roanim.py judge <name>.spec.json`: what is weak as an animation.
2. Fix timing first (shorter burst, longer hold on contact), then push the story poses (`remix --power 1.15`).
3. `roanim.py polish` for the small things.
Ask the user which they want when it is not clear: **as in the video** (keep the capture) or **stronger than the video** (work on the spec).

## When it goes wrong

| symptom | do |
|---|---|
| NOBODY FOUND / NO USABLE SHOT | `--look`; another `--start`; `--subject` |
| wrong character followed | `--look`, then `--who N` |
| Roblox character read as the wrong body | `--body R6` or `--body R15` |
| facing backwards, left and right swapped | check `_compare.jpg`; try a `--start` where the face is visible; mirror with `roanim.py remix --mirror` if everything is swapped |
| camera cuts | the tool takes one shot and prints the times of the cuts: run each one with `--start/--end`, then join them with `remix a b` |
| very fast, blurred hits | normal: the tool bridges the blur. Set the contact key yourself in the spec |
| two characters touching | cut to the stretch where they are apart, or animate the contact by hand |
| effects cover the body | same: cut, or write those keys yourself |
| it stops without a clear message | the readers' own messages are in `proanim_mocap.log` in the system's temp folder |

## What to tell the user honestly

- One camera cannot show what is behind the body. Hidden limbs are an estimate, and depth is weaker than what the picture shows: the same high kick filmed by two cameras gave limb directions that differed by 18 degrees (median), most for an arm hidden behind the body. A second video of the same move from another side is worth looking at when you correct the keys.
- Hands follow the wrist, softened: the hand of a block body is a thin slab and looks snapped off when it bends as far as a real one.
- Standard R6 and R15 bodies have **no finger joints**. The fingers are measured and stored in the report, and the palm turns the R15 wrist, but fingers will not be seen moving unless the character is a custom rig with finger bones.
- Roblox characters: R6 or R15, and 2D or 3D, came out right on all 24 test clips with a known answer (four moves, three views, rendered and drawn); the limbs were off by 13 degrees on average, more in a deep lunge than in a jab. In an R6 video the place of a loose arm is found to about 0.6 studs, and the error is mostly depth: set that key's `R6` hand by eye when it matters. A block that would end up inside the head or the torso is moved out by itself. What goes wrong most is an arm that points towards or away from the camera: it can come out mirrored in depth. The front view then looks right, so check the side view on the sheet.
- R6 has no elbows and knees. The R6 arm is laid on the forearm of the person in the video, a bit in front, as professionals do; the upper arm is not shown. When the video itself shows an R6 character, its arms keep the place they have there, also when they float away from the shoulder.
- Animations copied from someone else's video may belong to them. If the user plans to sell or publish one, mention it once.
