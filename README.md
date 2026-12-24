# Roblox Pro Skills

**English** · [العربية](README.ar.md)

Two AI skills that make professional Roblox animations, 3D monsters, effects, places and game UI. No Blender, no uploads. For Claude, Gemini and other AI agents.

![A knight in front of a flying dragon, with a fight HUD](images/dragon.jpg)

You write what you want in plain words. The AI builds it, looks at its own pictures, fixes what is wrong and hands you files for Roblox Studio.

| Moves for R6 and R15 | Monsters with a real skeleton |
|---|---|
| ![A knight strikes with a sword](images/knight-strike.gif) | ![A dragon flies on the spot](images/dragon-flies.gif) |

## The two skills

| Skill | What it makes |
|---|---|
| [`roblox-pro-animator`](skills/roblox-pro-animator/SKILL.md) | Punches, combos, kicks, sword slashes, finishers, walks, runs, idles, emotes, whole movement styles. From a description or from a video. Every move for R6 **and** R15 |
| [`roblox-pro-modeler`](skills/roblox-pro-modeler/SKILL.md) | Weapons, pets, monsters and people with bones, clothes, effects, light, whole places, drawings, icons, lettering and game UI |

## Monsters

| Fire bird | Oni boss |
|---|---|
| ![A burning bird above a night valley](images/phoenix.jpg) | ![A red oni with a spiked club, with an adventure HUD](images/oni.jpg) |

## Game UI

| | |
|---|---|
| ![Shop](images/ui-shop.jpg) | ![Main menu](images/ui-menu.jpg) |
| ![New pet](images/ui-reward.jpg) | ![Inventory](images/ui-inventory.jpg) |

19 kinds of screens in 15 looks, for computer and phone. They come as Roblox UI with animated buttons, and as a web page you can try.

**Every picture on this page was drawn by the skills themselves.** They are not Studio screenshots, so light and shadows look a little different in the game. Draw the monster scenes again yourself with [`showcase/shots.py`](showcase/shots.py).

## Install

**Claude Code**

```
/plugin marketplace add asdgjklnbl/roblox-pro-skills
/plugin install roblox-pro-skills@roblox-pro-skills
```

**Any other agent that reads skills** (Gemini, Codex and others): download this repository and copy the two folders inside `skills/` into the skills folder of your agent. For Claude Code by hand that is `~/.claude/skills/`.

Then say to the AI: *"Run the setup of roblox-pro-modeler."*

You need Python 3.10 or newer. Roblox Studio is only needed to put the results into your game. Turning a **video** into an animation needs one more step, `setup_mocap.py`, which downloads about 1 GB.

## Try it

- "Make a four-hit sword combo for R6 and R15, heavy last hit."
- "Turn this video into an animation for my character."
- "Make a fire dragon boss that walks, roars and breathes fire."
- "Give me four shop designs for a pet game, I will pick one."
- "Make the light in my map look like a real sunset."

## Is it safe?

Everything is readable source code; read it before you install it, as you should with any skill. Short version, details in [SECURITY.md](SECURITY.md):

- No account, no password, no Roblox cookie, no tracking.
- Your models, videos and pictures stay on your computer.
- Model downloads for video reading are checked against fixed SHA-256 values.

## Good to know

- A weak computer? Put an empty file named `LIGHT` into a skill folder: about half the time and memory, smaller pictures, no video reading.
- Tested on Windows 11 with Python 3.12 and 3.14. Linux should work but has not been tested on a real machine.
- The AI does the work, so results differ with the model you use. Say what you do not like and let it try again.

## Licence

[MIT](LICENSE). Libraries and models that setup downloads keep their own licences, listed in [SECURITY.md](SECURITY.md).

Not made by, endorsed by or connected with Roblox Corporation. "Roblox" is a trademark of its owner.
