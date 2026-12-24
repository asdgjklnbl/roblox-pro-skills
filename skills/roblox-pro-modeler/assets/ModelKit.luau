--!strict
-- Builds models of the roblox-pro-modeler skill (.rbxmesh, .rbxpic) live, without uploading anything.
-- ModelKit.fetch(url)                     bytes from the little server of `forge.py send` (Studio only)
-- ModelKit.build(bytes)                   -> Model: MeshParts with pictures, sockets (Attachments), lamps, moving units on Motor6Ds
-- ModelKit.hold(character, model)         puts a weapon in the hand on a Motor6D called Handle (what animations expect)
-- ModelKit.wear(character, model)         armour, hats, hair, capes: every piece on its own limb
-- ModelKit.dress(character, shirt, pants) classic clothes from .rbxpic bytes
-- ModelKit.store(parent, name, bytes) / ModelKit.load(folder)   keeps the bytes in the place, so that a script can build them when the game starts
-- WHERE to build, so that nothing is ever missing for a player:
--   on the SERVER (maps, houses, everything people stand on): shapes and colours reach every player and there is no memory limit. The shine
--   (normal, roughness, metal, glow) cannot be sent: ModelKit.surfaces / SceneKit.polish add it on each player's own machine, as much as it can hold
--   in a CLIENT script (a weapon, a pet, one hero piece): everything at once, but a player's machine holds only some 40-80 pictures of 512
-- Nothing of this is saved in the place file: the script builds it every time the game starts.
-- In a published game "Allow Mesh / Image APIs" (Experience Settings > Security) must be on.
local AssetService = game:GetService("AssetService")
local EncodingService = game:GetService("EncodingService")
local HttpService = game:GetService("HttpService")
local RunService = game:GetService("RunService")
local ModelKit = {}

local function open(bytes: any): buffer
	local b = if type(bytes) == "string" then buffer.fromstring(bytes) else bytes
	if buffer.len(b) > 4 and buffer.readu32(b, 0) == 0xFD2FB528 then
		b = EncodingService:DecompressBuffer(b, Enum.CompressionAlgorithm.Zstd)
	end
	return b
end

function ModelKit.fetch(url: string): string
	return HttpService:GetAsync(url, true)
end

function ModelKit.read(bytes: any): (any, buffer, number)
	local b = open(bytes)
	local n = buffer.readu32(b, 0)
	return HttpService:JSONDecode(buffer.readstring(b, 4, n)), b, 4 + n
end

local function picture(b: buffer, at: number, spec: any): EditableImage
	local w, h = spec[1], spec[2]
	local image = AssetService:CreateEditableImage({ Size = Vector2.new(w, h) })
	local px = buffer.create(w * h * 4)
	buffer.copy(px, 0, b, at + spec[3], w * h * 4)
	image:WritePixelsBuffer(Vector2.zero, Vector2.new(w, h), px)
	return image
end

-- Editable pictures and meshes are dear: a phone may only hold a few. So each becomes fixed content at once and the editable copy is given back
local function opaque(thing: any): Content
	local result, content = AssetService:CreateDataModelContentAsync(Content.fromObject(thing))
	assert(result == Enum.CreateContentResult.Success, "content was refused: " .. tostring(result))
	thing:Destroy()
	return content
end

local function mesh(b: buffer, at: number, q: any, rig: any?): MeshPart
	local em = AssetService:CreateEditableMesh()
	local n, t, k = q.n, q.t, q.half / 32767
	local P, N, U = table.create(n), table.create(n), table.create(n)
	for i = 0, n - 1 do
		local p, m, u = at + q.pos + i * 6, at + q.nrm + i * 3, at + q.uv + i * 4
		P[i + 1] = Vector3.new(buffer.readi16(b, p) * k, buffer.readi16(b, p + 2) * k, buffer.readi16(b, p + 4) * k)
		N[i + 1] = Vector3.new(buffer.readi8(b, m), buffer.readi8(b, m + 1), buffer.readi8(b, m + 2)).Unit
		U[i + 1] = Vector2.new(buffer.readu16(b, u) / 65535, 1 - buffer.readu16(b, u + 2) / 65535)
	end
	local v = em:BatchAdd(Enum.MeshAttribute.Vertex, P)
	local nn = em:BatchAdd(Enum.MeshAttribute.Normal, N)
	local uu = em:BatchAdd(Enum.MeshAttribute.UV, U)
	local F, V3, F3, N3, U3 = table.create(t), table.create(t * 3), table.create(t * 3), table.create(t * 3), table.create(t * 3)
	local step = if q.wide then 4 else 2
	local at3 = at + q.tri
	local function index(i: number): number
		return (if q.wide then buffer.readu32(b, at3 + i * step) else buffer.readu16(b, at3 + i * step)) + 1
	end
	for i = 0, t - 1 do
		F[i + 1] = { v[index(i * 3)], v[index(i * 3 + 1)], v[index(i * 3 + 2)] }
	end
	local f = em:BatchAdd(Enum.MeshAttribute.Face, F)
	for i = 0, t * 3 - 1 do
		local c = index(i)
		V3[i + 1], F3[i + 1], N3[i + 1], U3[i + 1] = v[c], f[i // 3 + 1], nn[c], uu[c]
	end
	em:BatchSetVertexFaceAttributes(V3, F3, N3)
	em:BatchSetVertexFaceAttributes(V3, F3, U3)
	local wanted, centre = {}, Vector3.new(q.center[1], q.center[2], q.center[3])
	local function joint(i: number): Vector3
		local p = rig.at[i]
		return Vector3.new(p[1], p[2], p[3])
	end
	if rig and q.skin then -- the skin hangs on bones: every point follows up to four of them
		for _, k0 in q.skin.bones do
			local i = k0
			while i > 0 do
				wanted[i] = true
				i = rig.parent[i]
			end
		end
		local bones, list = {}, {}
		for i, name in rig.names do
			if wanted[i] then
				bones[i] = (em :: any):AddBone({ Name = "Bone" .. name, ParentId = bones[rig.parent[i]], CFrame = CFrame.new(joint(i) - centre), Virtual = false })
			end
		end
		for i, k0 in q.skin.bones do
			list[i] = bones[k0]
		end
		for i = 0, n - 1 do
			local ids, pulls = {}, {}
			for j = 0, 3 do
				local w = buffer.readu8(b, at + q.skin.pull + i * 4 + j)
				if w > 0 then
					table.insert(ids, list[buffer.readu8(b, at + q.skin.ids + i * 4 + j) + 1])
					table.insert(pulls, w / 255)
				end
			end
			(em :: any):SetVertexBones(v[i + 1], ids);
			(em :: any):SetVertexBoneWeights(v[i + 1], pulls)
		end
	end
	local part = AssetService:CreateMeshPartAsync(opaque(em))
	local made = {}
	for i, name in if next(wanted) then rig.names else {} do -- the bones that RigKit turns. They only bend the part they are in, so each part has its own
		if wanted[i] then
			local up = rig.parent[i]
			local bone = Instance.new("Bone")
			bone.Name, bone.CFrame = "Bone" .. name, -- not the plain name: the Animator of an avatar would take a bone called Head for its own
				 CFrame.new(joint(i) - (if up > 0 then joint(up) else centre))
			bone.Parent = if up > 0 then made[up] else part
			made[i] = bone
		end
	end
	return part
end

-- the middle colour of a picture: what the part shows while its picture is loading, or if there is no room for the picture
local function middle(b: buffer, at: number, spec: any): Color3
	local n = spec[1] * spec[2]
	local r, g, c, k = 0, 0, 0, 0
	for i = 0, n - 1, math.max(1, n // 400) do
		local p = at + spec[3] + i * 4
		if buffer.readu8(b, p + 3) > 100 then
			r += buffer.readu8(b, p)
			g += buffer.readu8(b, p + 1)
			c += buffer.readu8(b, p + 2)
			k += 255
		end
	end
	return if k > 0 then Color3.new(r / k, g / k, c / k) else Color3.new(0.6, 0.6, 0.6)
end

-- every second point of a picture: normal, roughness and metal stay good at half the size, for a quarter of the memory
local function small(b: buffer, at: number, spec: any): EditableImage
	local w, h = spec[1] // 2, spec[2] // 2
	local px = buffer.create(w * h * 4)
	local from, row = at + spec[3], spec[1] * 4
	for y = 0, h - 1 do
		local a, o = from + y * 2 * row, y * w * 4
		for x = 0, w - 1 do
			buffer.writeu32(px, o + x * 4, buffer.readu32(b, a + x * 8))
		end
	end
	local image = AssetService:CreateEditableImage({ Size = Vector2.new(w, h) })
	image:WritePixelsBuffer(Vector2.zero, Vector2.new(w, h), px)
	return image
end

local KEYS = { color = "ColorMap", normal = "NormalMap", rough = "RoughnessMap", metal = "MetalnessMap", glow = "EmissiveMask" }
-- the shine of one part. Roblox takes only live pictures here (no fixed content), and those live only where they were made. nil = no room or not allowed
local function shine(b: buffer, at: number, q: any, half: boolean): (SurfaceAppearance?, number)
	local set, used, all = {} :: any, 0, {}
	local ok, made = pcall(function()
		for name, spec in q.maps do
			if KEYS[name] then
				local less = half and name ~= "color" and spec[1] >= 128
				local image = (if less then small(b, at, spec) else picture(b, at, spec)) :: any
				table.insert(all, image)
				set[KEYS[name]] = Content.fromObject(image)
				used += spec[1] * spec[2] * (if less then 1 else 4)
			end
		end
		return (AssetService :: any):CreateSurfaceAppearanceAsync(set)
	end)
	if not ok then
		for _, image in all do
			image:Destroy()
		end
		return nil, 0
	end
	if q.maps.glow then
		made.EmissiveStrength = q.glow or 1.4
	end
	return made, used
end

-- the shine of a whole model, for parts that the server has built: { [part name] = SurfaceAppearance }, bytes used. Client only
function ModelKit.surfaces(bytes: any, most: number?): ({ [string]: SurfaceAppearance }, number)
	local head, b, at = ModelKit.read(bytes)
	local out, twins, used = {}, {}, 0
	for _, q in head.parts do
		if q.clear == 0 then
			local key = q.twin or q.name
			if twins[key] == nil and used < (most or math.huge) then
				local s, n = shine(b, at, q, true)
				used += n
				twins[key] = s or false
			end
			out[q.name] = if twins[key] then twins[key] else nil
		end
	end
	return out, used
end

local function vec(a: any): Vector3
	return Vector3.new(a[1], a[2], a[3])
end

local function join(kind: string, a: BasePart, c: BasePart, at: CFrame): JointInstance
	local j = Instance.new(kind) :: any
	j.Name = if kind == "Motor6D" then c.Name else "Weld"
	j.Part0, j.Part1 = a, c
	j.C0, j.C1 = a.CFrame:ToObjectSpace(at), c.CFrame:ToObjectSpace(at)
	j.Parent = c
	return j
end

-- options.look = "full" (shine and all, stays where it is made) or "plain" (shape and colour, reaches every player). Without it: plain on a running server, full elsewhere
function ModelKit.build(bytes: any, options: any?): Model
	local head, b, at = ModelKit.read(bytes)
	local running = RunService:IsRunning()
	local plain = if options and options.look then options.look == "plain" else running and RunService:IsServer()
	local model = Instance.new("Model")
	model.Name = head.name
	model:SetAttribute("Kind", head.kind)
	local looks: { [string]: any }, units: { [string]: BasePart } = {}, {}
	local bones = if type(head.rig) == "table" then head.rig else nil -- a skeleton, which RigKit moves (a text here means gear for R6 or R15)
	if bones then
		model:SetAttribute("Plan", bones.plan)
	end
	local loose = head.kind ~= "prop" and head.kind ~= "building" and head.kind ~= "scenery"
	for _, q in head.parts do
		local part = mesh(b, at, q, bones)
		part.Name = q.name
		part.CFrame = CFrame.new(vec(q.center))
		part.Material = if q.clear > 0 then Enum.Material.Glass elseif q.matte then Enum.Material.Sand else Enum.Material.SmoothPlastic -- matte: no glare where the shine is not there (yet)
		part.Transparency = q.clear
		part.Anchored = false
		part.CanCollide, part.CanTouch, part.CanQuery, part.Massless = not loose, not loose, not loose, loose
		local look = looks[q.twin or q.name]
		if not look then
			look = { mean = if q.maps.color then middle(b, at, q.maps.color) else Color3.new(1, 1, 1) }
			if q.clear == 0 and not plain then
				look.shine = shine(b, at, q, running)
			end
			if not look.shine and q.maps.color then
				local ok, content = pcall(function()
					return opaque(picture(b, at, q.maps.color))
				end)
				look.color = if ok then content else nil
			end
			looks[q.name] = look
		end
		part.Color = look.mean
		if look.shine then
			look.shine:Clone().Parent = part
		elseif look.color then
			part.TextureContent = look.color
		end
		if plain and q.clear == 0 then
			part:SetAttribute("Look", q.name) -- the client finds its shine by this
		end
		units[q.unit] = units[q.unit] or part
		part.Parent = model
	end
	local main = units.Main or units[head.parts[1].unit]
	model.PrimaryPart = main
	main.PivotOffset = main.CFrame:Inverse() -- the pivot is where the model has its zero: the palm, or the ground under a thing
	if not head.rig or bones then
		for _, q in head.parts do
			local part = model:FindFirstChild(q.name) :: BasePart
			local u = head.units[q.unit]
			if part ~= main then
				local first = units[q.unit]
				if part ~= first then
					join("Weld", first, part, part.CFrame)
				else
					local parent = units[u.parent or "Main"] or main
					local motor = join(if u.hinge then "Motor6D" else "Weld", parent, part, CFrame.new(vec(u.pivot)))
					if u.hinge then
						motor:SetAttribute("Axis", vec(u.hinge))
						if u.limits then
							motor:SetAttribute("Limits", NumberRange.new(u.limits[1], u.limits[2]))
						end
					end
				end
				part.Parent = main
			end
		end
	end
	for name, s in head.sockets do
		local a = Instance.new("Attachment")
		a.Name = name
		local dir = Vector3.new(s[4], s[5], s[6])
		a.CFrame = main.CFrame:ToObjectSpace(CFrame.lookAlong(vec(s), dir, if math.abs(dir.Y) > 0.99 then Vector3.zAxis else Vector3.yAxis))
		a.Parent = main
		if string.sub(name, 1, 4) == "Seat" then -- a place to sit: walk into it and the character sits down
			local seat = Instance.new("Seat")
			seat.Name, seat.Size, seat.Transparency, seat.CanCollide, seat.Massless = name, Vector3.new(1.7, 0.2, 1.3), 1, false, true
			seat.TopSurface, seat.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
			seat.CFrame = CFrame.lookAlong(vec(s) - Vector3.yAxis * 0.1, dir)
			seat.Anchored = main.Anchored
			local weld = Instance.new("WeldConstraint")
			weld.Part0, weld.Part1, weld.Parent = main, seat, seat
			seat.Parent = model
		end
	end
	for _, l in head.lamps do
		local a, light = Instance.new("Attachment"), Instance.new("PointLight")
		local host = units[l.unit] or main
		a.Name, a.CFrame = "Lamp", host.CFrame:ToObjectSpace(CFrame.new(vec(l.at)))
		light.Color, light.Brightness, light.Range, light.Shadows = Color3.new(l.color[1], l.color[2], l.color[3]), l.bright, l.reach, true
		light.Parent, a.Parent = a, host
	end
	if head.hold then
		model:SetAttribute("Hand", head.hold.hand)
		model:SetAttribute("Turn", head.hold.turn)
	end
	return model
end

-- joints instead of Anchored: anchored = true for things that stand still in the map
function ModelKit.place(model: Model, at: CFrame, parent: Instance?)
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
		end
	end
	model:PivotTo(at)
	model.Parent = parent or workspace
	return model
end

function ModelKit.hold(character: Model, model: Model, hand: string?): BasePart
	local side = if (hand or model:GetAttribute("Hand") or "R") == "L" then "Left" else "Right"
	local r6 = character:FindFirstChild(side .. " Arm") :: BasePart?
	local palm = r6 or character:FindFirstChild(side .. "Hand") :: BasePart?
	assert(palm, "this character has no " .. side .. " hand")
	local main = model.PrimaryPart :: BasePart
	local grip = main:FindFirstChild("Grip") :: Attachment?
	main.Name = "Handle"
	local motor = Instance.new("Motor6D")
	motor.Name, motor.Part0, motor.Part1 = "Handle", palm, main
	motor.C0 = CFrame.new(0, if r6 then -1 else -0.12, 0) * CFrame.Angles(math.rad((model:GetAttribute("Turn") or 0) :: number), 0, 0)
	motor.C1 = if grip then CFrame.new(grip.Position) else CFrame.new(0, 0, main.Size.Z / 2)
	main.CFrame = palm.CFrame * motor.C0 * motor.C1:Inverse()
	motor.Parent = palm
	main.Parent = character
	model:Destroy()
	return main
end

function ModelKit.wear(character: Model, model: Model): Folder
	local folder = Instance.new("Folder")
	folder.Name = model.Name
	for _, part in model:GetChildren() do
		if part:IsA("BasePart") then
			local limb = character:FindFirstChild((part.Name:gsub("Glass$", ""))) :: BasePart?
			if limb then
				local weld = Instance.new("Weld")
				weld.Part0, weld.Part1, weld.C0 = limb, part, part.CFrame
				part.CFrame = limb.CFrame * weld.C0
				weld.Parent, part.Parent = part, folder
			end
		end
	end
	folder.Parent = character
	model:Destroy()
	return folder
end

function ModelKit.dress(character: Model, shirt: any?, pants: any?)
	for class, bytes in { Shirt = shirt, Pants = pants } :: { [string]: any } do
		local b = open(bytes)
		local content = opaque(picture(b, 8, { buffer.readu32(b, 0), buffer.readu32(b, 4), 0 }))
		local old = character:FindFirstChildOfClass(class :: any)
		if old then
			old:Destroy()
		end
		local item = Instance.new(class :: any) :: any
		item.Name = class
		item[class .. "TemplateContent"] = content
		item.Parent = character
	end
end

function ModelKit.store(parent: Instance, name: string, bytes: string): Folder
	local folder = Instance.new("Folder")
	folder.Name = name
	local text = buffer.tostring(EncodingService:Base64Encode(buffer.fromstring(bytes)))
	local n = 0
	for i = 1, #text, 190000 do
		n += 1
		local v = Instance.new("StringValue")
		v.Name, v.Value = string.format("%03d", n), text:sub(i, i + 189999)
		v.Parent = folder
	end
	folder.Parent = parent
	return folder
end

function ModelKit.load(folder: Instance): buffer
	local all = folder:GetChildren()
	table.sort(all, function(a, b)
		return a.Name < b.Name
	end)
	local text = table.create(#all)
	for i, v in all do
		text[i] = (v :: StringValue).Value
	end
	return EncodingService:Base64Decode(buffer.fromstring(table.concat(text)))
end

return ModelKit
