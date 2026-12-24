# Into Roblox Studio

- [Three ways in](#three-ways-in)
- [See it move](#see-it-move)
- [Read the user's own character](#read-the-users-own-character)
- [Weapons](#weapons)
- [Impact and camera](#impact-and-camera)
- [Get an animation out of Studio](#get-an-animation-out-of-studio)
- [Publish and play](#publish-and-play)
- [Traps](#traps)

If the Roblox Studio tools (MCP) are connected, use them. Studio changes often: when a call fails, look at the current docs instead of guessing.

## Three ways in

1. **Studio tools connected**: run the whole text of `<name>_R6.lua` / `<name>_R15.lua` with `execute_luau` in Edit mode. It builds a `KeyframeSequence` in `ServerStorage.ProAnimations` and checks itself: if the text was damaged on the way it stops with a checksum error. Paste it unchanged, never retype numbers.
2. **No tools**: the user drags `<name>_R15.rbxmx` from the folder into the Studio window, or pastes the `.lua` into the command bar.
3. **A place to look at everything**: `python scripts/roanim.py place a.json b.json -o out` writes `AnimationShowcase.rbxlx`. Open it and press Play: every move runs on its own dummy, R6 in front and R15 behind.

To let the user edit the keys in Studio's Animation Editor: right-click the KeyframeSequence, *Save to Roblox*, and import it in the editor on a rig of the same type; or give the character an `AnimSaves` ObjectValue that points at a folder with the sequence in it.

## See it move

In Edit mode, on a dummy (`rig`) of the right type:

```lua
local id = game:GetService("AnimationClipProvider"):RegisterAnimationClip(sequence) -- temporary id, Studio only
local anim = Instance.new("Animation"); anim.AnimationId = tostring(id)
local animator = rig.Humanoid:FindFirstChildOfClass("Animator") or Instance.new("Animator", rig.Humanoid)
local track = animator:LoadAnimation(anim)
while track.Length == 0 do task.wait() end
track:Play(0, 1, 0); track.TimePosition = 14/60; animator:StepAnimations(0) -- shows frame 14
```

Capture the screen at guard, wind-up, contact and follow-through and look at them. `assets/verify.lua` (in a place made by `place`) measures every body part against the preview; a difference above 0.05 studs means a wrong rig type or a changed file.

Dummies: `Players:CreateHumanoidModelFromDescriptionAsync(description, Enum.HumanoidRigType.R15)`. Give the HumanoidDescription body colours, or the dummy is black. Put its feet on the floor with `RigReader.ground(model, 0)`; never with a fixed height, because every body is different.

## Read the user's own character

Tall, small, muscular and custom bodies have other proportions. `assets/RigReader.luau` reads any R6 or R15 character from its joints:

```lua
-- RigReader is a ModuleScript holding assets/RigReader.luau
local rig, problem = RigReader.read(model)
return problem or game:GetService("HttpService"):JSONEncode(RigReader.export(rig))
```

Save the returned text as `myrig.json`, then `roanim.py make move.json --rig myrig.json` (or `mocap.py ... --rig myrig.json`): feet, hands and floor are solved for that body. `rig.missing` lists parts that are not there.

An animation made for the standard body also plays on other bodies; solving for the exact body matters for hands that touch something and for very short or long legs. R6 animations do not play on R15 characters or the other way round: ask or check which one the game uses (*Game Settings → Avatar*), or deliver both.

## Weapons

A move with a `prop` animates a joint called **Handle** (a Motor6D from the hand to a part that is also called `Handle`). `assets/Weapon.luau` makes it. Put it in a ModuleScript:

```lua
Weapon.attach(character, clip)          -- a stand-in in the shape the move was made for; clip = the KeyframeSequence
Weapon.attach(character, clip, blade)   -- the user's own part or MeshPart: points along its own -Z, held at its back end
Weapon.remove(character)
```

The grip and the hand are stored in the clip as the attribute `Weapon`. In a published game the clip itself is not there, only its id: write the joint once by hand on the server, `Part0` = the hand, `Part1` = the weapon, `C0 = CFrame.new(0, -1, 0)` for R6 (`Right Arm`) or `CFrame.new(0, -0.12, 0)` for R15 (`RightHand`), `C1 = CFrame.new(0, 0, blade.Size.Z/2)`.

A `Tool` makes its own weld called RightGrip, which holds the sword stiff: turn off `RequiresHandle` or remove that weld and use the joint above. Roblox finds the joint by the names of the parts, so the weapon part must be called `Handle`.

## Impact and camera

`assets/Juice.luau` goes into ReplicatedStorage and is used from a LocalScript. It listens to the marker `Hit` of the clip:

```lua
local Juice = require(ReplicatedStorage.Juice)
local track = animator:LoadAnimation(anim)
Juice.hit(track, character, { power = 1.6, trail = character["Right Arm"], onHit = playSound })
Juice.camera(track, character, require(ReplicatedStorage.finisher_Camera)) -- only when the spec has a `camera`
track:Play()
```

`power`: 0.6 light, 1 normal, 1.6 heavy, 2 finisher. The track must be played on the same client: a track that the server plays shows up there as another object and its markers do not arrive. Less is better: when every light hit shakes the screen, the heavy one has nothing left.

## Get an animation out of Studio

Run the text of `assets/ReadClip.luau` with `execute_luau` in Edit mode, with the id or the path of the animation in its first line. Save what it returns as `clip.json`, then `python scripts/toolbox.py read clip.json -o out`. Without the tools: right-click the KeyframeSequence, *Save to File*, choose `.rbxmx`, and read that.

## Publish and play

A real animation id only comes from uploading, and uploading is the user's decision: ask first. In Studio: right-click the sequence → *Save to Roblox* → copy the id. It must be owned by the same user or group that owns the game, or it will not load.

```lua
local track = animator:LoadAnimation(animation)      -- once, when the character spawns
track:Play(0.08)                                      -- 0.05-0.1 fade for attacks, 0.2 for walks
track:GetMarkerReachedSignal("Hit"):Connect(function() end) -- the exact contact frame
```

- Attacks `Action` or higher, walk and run `Movement`, idle `Idle`: otherwise the walk covers the attack.
- Walk, idle, run, sit: use a pack with `Locomotion` (SKILL.md, "A way of moving"), nothing to upload. Or change the ids inside the character's `Animate` script.
- A figure sits when a Seat takes it (`Seat:Sit(humanoid)`), never by laying it on the chair by hand: then height and feet are right.
- Hitstop: `track:AdjustSpeed(0)` for 0.04-0.08 s at the marker, then back to 1. This sells a hit more than anything else.
- Damage is decided on the server, not by the client's marker.

### A combo, one clip per click

`roanim.py remix m1_right m1_left hook_right uppercut_right --name m1 --split` writes `m1` (the whole combo, to look at and judge) and `m1_1` … `m1_4`. Each clip begins in the pose the one before ended in, has a `Hit` marker on the contact and, except for the last, a `Next` marker where the next click may take over, and returns to guard if no click comes. Build and send the numbered clips. [Combo.luau](../assets/Combo.luau) plays them: early clicks are remembered, late clicks still link, and `onHit(index, track)` fires on the contact frame. The user connects `combo:press()` to their own attack button.

## Traps

- **AnimationConstraint**: newer R15 characters have `AnimationConstraint` joints instead of `Motor6D`. Search for joints by both classes; animations play on both.
- `RegisterAnimationClip` ids work only in Studio and only in that session.
- `track.Length` is 0 until the clip has loaded: wait for it.
- A looped clip needs its first pose again at the end. The exporter does this.
- Anchored parts other than the root do not move. Keep only the HumanoidRootPart anchored on a dummy.
