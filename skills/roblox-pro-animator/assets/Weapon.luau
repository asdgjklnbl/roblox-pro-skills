-- Puts a weapon in a character's hand on the joint that weapon moves animate (a Motor6D and a part, both called Handle).
-- Weapon.attach(character, clip)          a stand-in in the shape the move was made for (clip = the KeyframeSequence)
-- Weapon.attach(character, clip, blade)   your own part or MeshPart: it points along its own -Z and is held at its back end
-- Weapon.remove(character)                takes it away again
local Weapon = {}

function Weapon.info(clip)
	local text = clip:GetAttribute("Weapon")
	return text and game:GetService("HttpService"):JSONDecode(text)
end

local function loose(part)
	part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery, part.Massless = false, false, false, false, true
end

function Weapon.remove(character)
	for _, d in character:GetDescendants() do
		if d.Name == "Handle" and (d:IsA("Motor6D") or d:IsA("BasePart")) then d:Destroy() end
	end
end

function Weapon.attach(character, clip, blade)
	local info = Weapon.info(clip)
	if not info then return nil end
	local hand = character:FindFirstChild(info.hand)
	if not hand then return nil, "no part called " .. info.hand end
	Weapon.remove(character)
	local grip = Instance.new("Motor6D")
	grip.Name, grip.C0 = "Handle", CFrame.new(table.unpack(info.grip))
	local handle = blade
	if handle then
		grip.C1 = CFrame.new(0, 0, handle.Size.Z / 2)
	else
		handle = Instance.new("Part")
		handle.Size, handle.Transparency = Vector3.new(0.2, 0.2, 0.2), 1
		for _, b in info.boxes do
			local p = Instance.new("Part")
			p.Name, p.Size, p.Color, p.Material = "Piece", Vector3.new(table.unpack(b.size)), Color3.fromRGB(table.unpack(b.color)), Enum.Material.SmoothPlastic
			loose(p)
			local w = Instance.new("Weld")
			w.Part0, w.Part1, w.C0 = handle, p, CFrame.new(table.unpack(b.at))
			w.Parent, p.Parent = p, handle
		end
	end
	handle.Name = "Handle"
	loose(handle)
	grip.Part0, grip.Part1 = hand, handle
	grip.Parent, handle.Parent = hand, character
	return handle
end

return Weapon
