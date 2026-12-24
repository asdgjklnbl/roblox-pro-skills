# Into Roblox Studio

Nothing is uploaded: the files are read from this computer and built live from their bytes.

## With a Studio tool (MCP `execute_luau`)
1. Pick the right window. Ask before you change a place that is the user's own work; for trying things open a new place.
2. `python scripts/forge.py serve out` in the background. It answers only on this computer and prints ready Luau.
3. Run that Luau in Edit mode. It puts the kits into ReplicatedStorage, builds the models in Workspace for a look, and keeps all bytes in `ReplicatedStorage.ForgeFiles`. If HTTP requests are off in that place, ask the user to allow them (Game Settings > Security).
4. Take a screen capture from two sides and compare it with the preview. Then stop the server.

Without such a tool: give the user the `.glb` (Studio: File > Import 3D) or let them paste the printed Luau into the command bar while the server runs.

## In the running game
What these kits build is **not saved** with the place: a script builds it every time the game starts, from bytes that are kept in the place. Where it is built decides whether anything is missing:

| what | where | why |
|---|---|---|
| maps, houses, furniture, monsters, bodies | **server** Script | shape, colour and bones reach every player, nobody falls through, no memory limit |
| their shine (relief, metal, glow) | client, after it: `SceneKit.polish(folder, bytes, ModelKit)`; RigKit does it by itself | cannot be sent |
| effects, screens | client | they are for the eyes only |
| one weapon or pet in the hand | client, or server when others must see it | a player's machine holds only 40 to 80 pictures of 512 |

If things are invisible for the user, this is the reason nearly every time: a map built on the client ran out of memory, or the script never ran because the place was only opened, not played.
```lua
-- Script in ServerScriptService
local RS = game:GetService("ReplicatedStorage")
local ModelKit, SceneKit = require(RS.ModelKit), require(RS.SceneKit)
SceneKit.build(ModelKit.load(RS.ForgeFiles.village), ModelKit, workspace)      -- a whole place
ModelKit.place(ModelKit.build(ModelKit.load(RS.ForgeFiles.bench)), CFrame.new(10, 0, 4), workspace)
```
Seats: a model with a `Seat` socket gets a real Seat at the right height. Sitting people need roblox-pro-animator's `Locomotion`, or Roblox's own sitting pose.
On the client, a LocalScript in StarterPlayerScripts:
```lua
local RS = game:GetService("ReplicatedStorage")
local ModelKit, FxKit, UiKit = require(RS.ModelKit), require(RS.FxKit), require(RS.UiKit)
local files = RS:WaitForChild("ForgeFiles")
local player = game:GetService("Players").LocalPlayer
local character = player.Character or player.CharacterAdded:Wait()

ModelKit.hold(character, ModelKit.build(ModelKit.load(files.moon_blade)))   -- in the hand, on a Motor6D called Handle
local hit = FxKit.read(ModelKit.load(files.hit))                             -- read once, play often
local menu = UiKit.build(UiKit.read(ModelKit.load(files.menu_slash)), player.PlayerGui)
menu:on("play", function()
	menu:close()
	FxKit.play(hit, character:GetPivot() * CFrame.new(0, 0, -4))
end)
```
Read places from the character when something happens, not in the first moment of the script: a fresh character is still being moved to its spawn.
Damage, money and ownership are decided on the server; what the kits build is only the picture. For parts players must bump into, put simple invisible parts in the place.
A published game must have "Allow Mesh / Image APIs" on (Experience Settings > Security), which needs a verified owner. If the user does not want that, use the `.glb` import for models and `forge.py ui … --native` for screens (real objects only).

## Limits
Up to 20,000 triangles and 60,000 corners per mesh, pictures up to 1024. Building takes 0.2 to 0.5 s per model: build early, behind a loading screen, a few per frame. Many copies: build once, then `:Clone()`.

## Before you say it works
Press Play and look as the player does: at the spawn, from behind the character, at the size of the character. Walk up to things. Check that every piece is there, that feet stand on the ground and that sitting looks right. Switch off Roblox's own chat in a test window (`StarterGui:SetCoreGuiEnabled`), and never add one.

## Leave it tidy
Switch Play off, stop the server, remove test parts you made. Never upload, publish or change permissions unless the user asked for exactly that.
