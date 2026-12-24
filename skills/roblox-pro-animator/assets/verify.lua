-- Run with execute_luau (Edit) in a place made by `roanim.py place`. Plays each clip in the engine and measures every body part against the preview.
local Http, ACP, Players = game:GetService("HttpService"), game:GetService("AnimationClipProvider"), game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local expected = Http:JSONDecode(RS.ProAnimationsExpected.Value)
local out, rigs = {}, {}
local function rigFor(kind)
	if not rigs[kind] then
		local m = Players:CreateHumanoidModelFromDescriptionAsync(Instance.new("HumanoidDescription"), Enum.HumanoidRigType[kind])
		m.HumanoidRootPart.Anchored = true; m:PivotTo(CFrame.new(0, 50, 0)); m.Parent = workspace; rigs[kind] = m
	end
	return rigs[kind]
end
local Weapon = require(RS.Weapon)
local names = {} for n in expected do table.insert(names, n) end table.sort(names)
for _, name in names do
	local rig = rigFor(name:match("_(R%d+)$")); local animator = rig.Humanoid:FindFirstChildOfClass("Animator") or Instance.new("Animator", rig.Humanoid)
	local clip = RS.ProAnimations[name]; local held = Weapon.attach(rig, clip)
	local anim = Instance.new("Animation"); anim.AnimationId = tostring(ACP:RegisterAnimationClip(clip))
	local track = animator:LoadAnimation(anim); local t0 = os.clock()
	while track.Length == 0 and os.clock() - t0 < 4 do task.wait() end
	track:Play(0, 1, 0)
	local worst, at, part = 0, 0, "-"
	for _, s in expected[name] do
		track.TimePosition = s.t; animator:StepAnimations(1 / 60)
		local cf, joints, tries = {HumanoidRootPart = CFrame.identity}, {}, 0
		for _, d in rig:GetDescendants() do
			if d:IsA("Motor6D") then table.insert(joints, {d.Part0.Name, d.Part1.Name, d.C0, d.C1, d.Transform})
			elseif d:IsA("AnimationConstraint") then table.insert(joints, {d.Attachment0.Parent.Name, d.Attachment1.Parent.Name, d.Attachment0.CFrame, d.Attachment1.CFrame, d.Transform}) end
		end
		repeat tries += 1 for _, j in joints do if cf[j[1]] and not cf[j[2]] then cf[j[2]] = cf[j[1]] * j[3] * j[5] * j[4]:Inverse() end end until tries > 8
		for p, c in s.cf do
			local want = CFrame.new(table.unpack(c)); local _, a = (cf[p].Rotation:Inverse() * want.Rotation):ToAxisAngle()
			local e = (cf[p].Position - want.Position).Magnitude + math.abs(a) * 0.5
			if e > worst then worst, at, part = e, s.t, p end
		end
	end
	track:Stop(0); animator:StepAnimations(1); if held then Weapon.remove(rig) end
	table.insert(out, ("%s  %s  length %.3f  worst %.3f studs (%s at %.2fs)"):format(worst < 0.1 and "OK  " or "BAD ", name, track.Length, worst, part, at))
end
for _, m in rigs do m:Destroy() end
return table.concat(out, "\n")
