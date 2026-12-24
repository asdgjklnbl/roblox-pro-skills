-- Plays every clip in ReplicatedStorage.ProAnimations on its own dummy. Studio only: temporary ids do not work in a published game.
local ACP = game:GetService("AnimationClipProvider")
local Players = game:GetService("Players")
local RigReader = require(game:GetService("ReplicatedStorage"):WaitForChild("RigReader"))
local Weapon = require(game:GetService("ReplicatedStorage"):WaitForChild("Weapon"))
local function look()
	local d = Instance.new("HumanoidDescription")
	d.HeadColor, d.LeftArmColor, d.RightArmColor = Color3.fromRGB(245, 205, 48), Color3.fromRGB(245, 205, 48), Color3.fromRGB(245, 205, 48)
	d.TorsoColor = Color3.fromRGB(13, 105, 172); d.LeftLegColor, d.RightLegColor = Color3.fromRGB(75, 151, 75), Color3.fromRGB(75, 151, 75)
	return d
end
local clips = game:GetService("ReplicatedStorage"):WaitForChild("ProAnimations"):GetChildren()
table.sort(clips, function(a, b) return a.Name < b.Name end)
local col = {R6 = 0, R15 = 0}
for _, clip in clips do
	local rig = clip.Name:match("_(R%d+)$") or "R15"
	local model = Players:CreateHumanoidModelFromDescriptionAsync(look(), Enum.HumanoidRigType[rig])
	model.Name = clip.Name
	local x = (col[rig] % 8) * 9 - 31
	local z = math.floor(col[rig] / 8) * 22 + (rig == "R6" and 0 or 11)
	col[rig] += 1
	model:PivotTo(CFrame.new(x, 10, z))
	RigReader.ground(model, 0) -- reads this character: every body stands on the floor
	model.HumanoidRootPart.Anchored = true
	Weapon.attach(model, clip) -- only when the move was made with one
	model.Humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
	model.Parent = workspace
	local gui = Instance.new("BillboardGui"); gui.Size = UDim2.fromScale(8, 1); gui.StudsOffset = Vector3.new(0, 3.4, 0); gui.Adornee = model.Head
	local text = Instance.new("TextLabel"); text.Size = UDim2.fromScale(1, 1); text.BackgroundTransparency = 1; text.TextScaled = true
	text.TextColor3 = Color3.new(1, 1, 1); text.TextStrokeTransparency = 0; text.Text = clip.Name; text.Parent = gui; gui.Parent = model
	local anim = Instance.new("Animation"); anim.AnimationId = tostring(ACP:RegisterAnimationClip(clip))
	local animator = model.Humanoid:FindFirstChildOfClass("Animator") or Instance.new("Animator", model.Humanoid)
	local track = animator:LoadAnimation(anim)
	track.Priority = Enum.AnimationPriority.Action4
	task.spawn(function()
		while track.Length == 0 do task.wait() end
		if clip.Loop then track.Looped = true; track:Play(0) return end
		track.Looped = false
		while model.Parent do track:Play(0.05); task.wait(track.Length + 0.45) end
	end)
end
