# Timing: the numbers, and what each warning wants

60 frames = 1 second. The numbers come from three places: official Roblox animations that were opened and measured, 311 combat clips by Roblox animators measured automatically (895 hits with a still camera), and what the animators say in their tutorials. They are starting points; a style may break them on purpose.

## Lengths

| kind | whole move | start to hit | hit to end |
|---|---|---|---|
| `m1` light attack | 0.30-0.80 s | 5-19 frames | 7-30 frames |
| `heavy` | 0.65-1.80 s | 15-54 | 15-60 |
| `finisher` | 1.2-8 s | free | free |
| `idle` | 1.4-5 s (official: R15 3.8, R6 1.0) | | |
| `walk` | 0.60-1.25 s (official: 0.67) | | |
| `run` | 0.40-0.80 s (official: 0.65) | | |
| `dash` `land` `hit` | 0.2-0.8 s | | |

## Inside a hit

| part | frames | why |
|---|---|---|
| wind-up | 4-10 light, 15+ heavy | the bigger the action, the bigger and longer the wind-up |
| burst | 3-6 (measured middle: 4 at 30 fps, fast quarter: 2) | from the far end of the wind-up to contact |
| contact | 1 key, then 2 frames almost still | the eye needs the hit to register |
| follow-through | 3-6 | the body carries on 10-15 degrees past the hit |
| recovery | 14-24 | slow and readable: the player sees when they can act again |

- **Player attacks**: the button must answer at once. Keep the wind-up short, or use a 1-2 frame micro wind-up, and put the weight into the recovery.
- **Enemy attacks**: the wind-up is the warning. Hold it (12-30 frames) so the player can react, and leave a long recovery as the player's turn.
- **Combos**: each hit starts from the end pose of the last one, not from guard. 14-22 frames between hits. The last one gets twice the wind-up.

## Overlap

Hips and chest first, then the hitting arm, then the free arm (+1-2 frames), then the head (+1-2). `lag` does this. The limb that hits is never late.

## What the checker says, and the first thing to try

| message | first try |
|---|---|
| `contact` (fail) | label the hit key `contact` |
| `loop seam` (fail) | make the last key equal to the first, or remove it |
| `floor` | raise `body.up` or the foot target |
| `weapon floor` | aim the weapon higher after the hit, or raise the arm |
| `foot slide` | same `foot` numbers in both keys, or `"slide": true` if it is a step |
| `detached` / `shake` | the leg cannot reach: lower `body.up`, bring the foot closer |
| `shaking` | the frame is named. Two keys too close with opposite moves, or `lag` on an arm that hits. Remove the lag or move one key 2-3 frames |
| `pop` | a part turns too far in one frame: one more frame, or a breakdown key. On a leg: do not let it go fully straight |
| `clipping` | move the hand out, or add `raise` |
| `blocks` | R6: a whole arm or leg is inside another part. Give that key an `R6` hand further out or in front; for a leg, open the stance or raise `body.up`. R15: a forearm is inside the chest or head, move that hand forward or out |
| `power` | contact closer to the wind-up, or a wider wind-up |
| `brakes early` | `ease: "snap"` on contact |
| `anticipation` | load the opposite way first |
| `arms only` | more `turn` between wind-up and contact |
| `slow strike` | fewer frames between wind-up and contact |
| `follow-through` | a key 3-6 frames after contact that carries turn and lean further |
| `frozen` | let the hold drift 2-5 degrees |
| `no overlap` | `lag` for head and free arm |
| `twinning` | offset one arm in angle or time |
| `balance` / `stance` | feet wider, towards the lean |
| `lifeless` / `busy idle` | idle moves 2-6 degrees, one part late |
| `same side` / `no bounce` | opposite arm and leg; body low on the down pose, high on the up pose |

A warning is a question, not an order. Leave it when the picture is better that way, and say why.

## The judge's marks

`judge` gives 0-100 per body. `rules` (the checker), `smooth` (no shaking), `overlap`, and for attacks `power` (speed of the hit), `torso` (turn), `reach` (limb stretched when it lands), `carry` (follow-through), `snap` (short burst), `contrast` (slow parts against fast parts), `silhouette` (pose readable as a shape). 90+ with a good-looking sheet is done. 100 with an ugly sheet is not: the judge cannot see style, character or story.
