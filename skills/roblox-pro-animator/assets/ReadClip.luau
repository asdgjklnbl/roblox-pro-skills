-- Reads an animation that is inside Studio and returns it as text for `toolbox.py read clip.json`.
-- Run it with execute_luau in Edit mode (or paste it into the command bar and copy the output). Change nothing but the first line:
--   an animation id ("rbxassetid://123"), the path of a KeyframeSequence, a folder with several, or nil = what is selected in the Explorer.
-- Only animations the user owns or may use can be loaded by id.
local WHAT: any = nil

local clips = {}
local function add(x: Instance)
	if x:IsA("KeyframeSequence") then
		table.insert(clips, x)
	elseif x:IsA("Animation") then
		local clip = game:GetService("AnimationClipProvider"):GetAnimationClipAsync(x.AnimationId)
		clip.Name = x.Name
		add(clip)
	else
		for _, y in x:GetDescendants() do
			if y:IsA("KeyframeSequence") or y:IsA("Animation") then add(y) end
		end
	end
end
if type(WHAT) == "string" or type(WHAT) == "number" then
	local id = if type(WHAT) == "number" then "rbxassetid://" .. WHAT else WHAT
	add(game:GetService("AnimationClipProvider"):GetAnimationClipAsync(id))
elseif typeof(WHAT) == "Instance" then
	add(WHAT)
else
	for _, x in game:GetService("Selection"):Get() do add(x) end
end
if #clips == 0 then return "nothing found: select a KeyframeSequence, an Animation or a folder, or write the id in the first line" end

local function short(x: number): number return math.round(x * 1e5) / 1e5 end
local all = {}
for _, clip in clips do
	local keys = {}
	for _, key in clip:GetKeyframes() do
		local poses, marks = {}, {}
		for _, d in key:GetDescendants() do
			if d:IsA("Pose") and d.Weight > 0 then
				local v = { d.CFrame:GetComponents() }
				for i, x in v do v[i] = short(x) end
				table.insert(v, d.EasingStyle.Value)
				table.insert(v, d.EasingDirection.Value)
				poses[d.Name] = v
			end
		end
		for _, m in key:GetMarkers() do table.insert(marks, { m.Name, m.Value }) end
		table.insert(keys, { t = short(key.Time), poses = poses, marks = marks })
	end
	table.insert(all, { name = clip.Name, loop = clip.Loop, priority = clip.Priority.Name, keys = keys })
end
return game:GetService("HttpService"):JSONEncode(all)
