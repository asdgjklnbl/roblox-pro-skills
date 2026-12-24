--!strict
-- Reads any R6 or R15 character: joints, part sizes, limb lengths and where its floor is.
-- Works from the joints only, so it does not matter how the character is standing, turned, scaled or posed.
local RigReader = {}

export type Joint = {name: string, parent: string, part: string, c0: CFrame, c1: CFrame, instance: Instance?}
export type Rig = {
	kind: string, root: string, rootY: number, scale: number, joints: {Joint}, byPart: {[string]: Joint},
	parts: {[string]: Vector3}, rest: {[string]: CFrame}, class: string, missing: {string}, extra: {string},
}

local NEED = {
	R6 = {"Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg"},
	R15 = {"LowerTorso", "UpperTorso", "Head", "RightUpperArm", "RightLowerArm", "RightHand", "LeftUpperArm", "LeftLowerArm", "LeftHand",
		"RightUpperLeg", "RightLowerLeg", "RightFoot", "LeftUpperLeg", "LeftLowerLeg", "LeftFoot"},
}

function RigReader.findRig(inst: Instance?): Model?
	local at: Instance? = inst
	while at and at ~= workspace and at ~= game do
		if at:IsA("Model") and at:FindFirstChild("HumanoidRootPart") then return at end
		at = at.Parent
	end
	return nil
end

function RigReader.read(model: Model): (Rig?, string?)
	local root = model:FindFirstChild("HumanoidRootPart")
	if not root or not root:IsA("BasePart") then return nil, "This model has no HumanoidRootPart" end
	local scale = model:GetScale()
	local joints: {Joint}, byPart: {[string]: Joint}, parts: {[string]: Vector3} = {}, {}, {}
	local class = "none"
	parts[root.Name] = root.Size / scale
	for _, d in model:GetDescendants() do
		local a: Instance?, b: Instance?, c0, c1 = nil, nil, CFrame.identity, CFrame.identity
		if d:IsA("Motor6D") then
			a, b, c0, c1 = d.Part0, d.Part1, d.C0, d.C1
		elseif d:IsA("AnimationConstraint") and d.Attachment0 and d.Attachment1 then
			a, b, c0, c1 = d.Attachment0.Parent, d.Attachment1.Parent, d.Attachment0.CFrame, d.Attachment1.CFrame
		end
		if a and b and a:IsA("BasePart") and b:IsA("BasePart") and not d:FindFirstAncestorOfClass("Accessory") and not byPart[b.Name] then
			-- the engine multiplies a pose's offset by the model scale, so everything here is kept at scale 1
			local j = {name = d.Name, parent = a.Name, part = b.Name, c0 = c0.Rotation + c0.Position / scale, c1 = c1.Rotation + c1.Position / scale, instance = d}
			table.insert(joints, j)
			byPart[b.Name] = j
			parts[a.Name] = a.Size / scale
			parts[b.Name] = b.Size / scale
			class = d.ClassName
		end
	end
	local rest = {[root.Name] = CFrame.identity}
	for _ = 1, 16 do
		for _, j in joints do
			if rest[j.parent] and not rest[j.part] then rest[j.part] = rest[j.parent] * j.c0 * j.c1:Inverse() end
		end
	end
	local kind = if parts.Torso then "R6" elseif parts.UpperTorso then "R15" else ""
	if kind == "" then return nil, "This is not an R6 or R15 character" end
	local missing, known, extra = {}, {[root.Name] = true}, {}
	for _, n in NEED[kind] do known[n] = true; if not rest[n] then table.insert(missing, n) end end
	for n in parts do if not known[n] then table.insert(extra, n) end end
	local low = math.huge
	for name, cf in rest do
		if name:find("Leg") or name:find("Foot") then
			local h = parts[name] / 2
			for _, x in {-1, 1} do for _, y in {-1, 1} do for _, z in {-1, 1} do low = math.min(low, (cf * (h * Vector3.new(x, y, z))).Y) end end end
		end
	end
	return {kind = kind, root = root.Name, rootY = if low == math.huge then 3 else -low, scale = scale, joints = joints, byPart = byPart, parts = parts, rest = rest, class = class, missing = missing, extra = extra}, nil
end

-- puts the character on the floor in its rest pose, whatever its size or pivot is
function RigReader.ground(model: Model, floorY: number)
	local rig = RigReader.read(model)
	if not rig then return end
	local root = model:FindFirstChild("HumanoidRootPart") :: BasePart
	model:PivotTo(model:GetPivot() + Vector3.new(0, floorY + rig.rootY * rig.scale - root.Position.Y, 0))
end

-- plain table for roanim.py --rig file.json
function RigReader.export(rig: Rig): any
	local function r(x: number) return math.round(x * 1e5) / 1e5 end
	local function cf(c: CFrame) local t = {c:GetComponents()}; for i, v in t do t[i] = r(v) end; return t end
	local parts, joints = {}, {}
	for n, s in rig.parts do parts[n] = {r(s.X), r(s.Y), r(s.Z)} end
	for _, j in rig.joints do table.insert(joints, {j.name, j.parent, j.part, cf(j.c0), cf(j.c1)}) end
	return {kind = rig.kind, root = rig.root, root_y = r(rig.rootY), scale = r(rig.scale), parts = parts, joints = joints}
end

-- the same table back to a rig (the default bodies the library was made for)
function RigReader.import(t: any): Rig
	local joints: {Joint}, byPart: {[string]: Joint}, parts: {[string]: Vector3} = {}, {}, {}
	for n, v in t.parts do parts[n] = Vector3.new(v[1], v[2], v[3]) end
	for _, q in t.joints do
		local j = {name = q[1], parent = q[2], part = q[3], c0 = CFrame.new(table.unpack(q[4])), c1 = CFrame.new(table.unpack(q[5]))}
		table.insert(joints, j)
		byPart[q[3]] = j
	end
	local rest = {[t.root] = CFrame.identity}
	for _ = 1, 16 do for _, j in joints do if rest[j.parent] and not rest[j.part] then rest[j.part] = rest[j.parent] * j.c0 * j.c1:Inverse() end end end
	return {kind = t.kind, root = t.root, rootY = t.root_y, scale = 1, joints = joints, byPart = byPart, parts = parts, rest = rest, class = "none", missing = {}, extra = {}}
end

return RigReader
