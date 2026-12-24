--!strict
-- Builds the scenes of the roblox-pro-modeler skill (.rbxscene) and looks after places that already exist.
-- SceneKit.build(bytes, ModelKit, parent)      ground, paths, blocks, things, lamps and the light of the whole place. Returns the folder.
--                                              In a game call it in a SERVER script: every player gets the whole map, and nobody falls through it
-- SceneKit.polish(folder, bytes, ModelKit)     in a CLIENT script afterwards: shine, relief and glowing windows, nearest things first, as much as this machine holds
-- SceneKit.light(bytes)                        only the light. SceneKit.undo() puts the light back that was there before
-- SceneKit.inspect(root)                       looks at ANY map: floating, sunk, unanchored, shimmering, stacked in each other, too many lamps
-- SceneKit.repair(list)                        puts right what inspect() can put right (drops floating things, anchors). Returns what it did
local EncodingService = game:GetService("EncodingService")
local HttpService = game:GetService("HttpService")
local Lighting = game:GetService("Lighting")
local SceneKit = {}

local function open(bytes: any): buffer
	local b = if type(bytes) == "string" then buffer.fromstring(bytes) else bytes
	if buffer.readu32(b, 0) == 0xFD2FB528 then
		b = EncodingService:DecompressBuffer(b, Enum.CompressionAlgorithm.Zstd)
	end
	return b
end
function SceneKit.read(bytes: any): (any, buffer, number)
	local b = open(bytes)
	local n = buffer.readu32(b, 0)
	return HttpService:JSONDecode(buffer.readstring(b, 4, n)), b, 4 + n
end
local function color(c: any): Color3
	return Color3.new(c[1], c[2], c[3])
end
local function make(class: string, props: any, parent: Instance?): any
	local i = Instance.new(class) :: any
	for k, v in props do
		i[k] = v
	end
	i.Parent = parent
	return i
end

-- ------------------------------------------------------------------------------------------------ light
local MINE = { DepthOfFieldEffect = true, Atmosphere = true, BloomEffect = true, ColorCorrectionEffect = true, SunRaysEffect = true }
local before: any = nil
function SceneKit.light(from: any)
	local L = if type(from) == "table" then from else SceneKit.read(from).light
	SceneKit.undo()
	before = { set = {}, off = {}, made = {}, clouds = nil }
	for name, v in L.set do
		pcall(function() -- a few settings are closed to the scripts of a running game: those are skipped, the rest still counts
			local old = (Lighting :: any)[name];
			(Lighting :: any)[name] = if type(v) == "table" then color(v) else v
			before.set[name] = old
		end)
	end
	before.set.GlobalShadows = Lighting.GlobalShadows
	Lighting.GlobalShadows = true
	pcall(function() -- the scripts of a running game may not change these two: run SceneKit.light once in Edit mode as well, then the place keeps them
		before.style, before.quality = Lighting.LightingStyle, Lighting.PrioritizeLightingQuality
		Lighting.LightingStyle = (Enum.LightingStyle :: any)[L.style or "Realistic"]
		Lighting.PrioritizeLightingQuality = L.real == 3
	end)
	for _, c in Lighting:GetChildren() do -- what was there is kept aside, not deleted
		if MINE[c.ClassName] then
			table.insert(before.off, c)
			c.Parent = nil
		end
	end
	local function add(class: string, props: any)
		table.insert(before.made, make(class, props, Lighting))
	end
	local a = L.air
	add("Atmosphere", { Density = a[1], Offset = a[2], Color = color(a[3]), Decay = color(a[4]), Glare = a[5], Haze = a[6] })
	add("BloomEffect", { Intensity = L.bloom[1], Size = L.bloom[2], Threshold = L.bloom[3] })
	add("ColorCorrectionEffect", { Brightness = L.color[1], Contrast = L.color[2], Saturation = L.color[3], TintColor = color(L.color[4]) })
	if L.rays > 0 then
		add("SunRaysEffect", { Intensity = L.rays, Spread = 0.8 })
	end
	if (L.dof or 0) > 0 then -- the far away goes a little soft, like in a photograph
		add("DepthOfFieldEffect", { FarIntensity = L.dof, NearIntensity = 0, FocusDistance = 30, InFocusRadius = 60 })
	end
	local terrain = workspace.Terrain
	if L.clouds and not terrain:FindFirstChildOfClass("Clouds") then
		table.insert(before.made, make("Clouds", { Cover = L.clouds[1], Density = L.clouds[2], Color = color(L.clouds[3]) }, terrain))
	end
end
function SceneKit.undo()
	if not before then
		return
	end
	for _, i in before.made do
		i:Destroy()
	end
	for _, i in before.off do
		i.Parent = Lighting
	end
	for name, v in before.set do
		pcall(function()
			(Lighting :: any)[name] = v
		end)
	end
	if before.style then
		pcall(function()
			Lighting.LightingStyle, Lighting.PrioritizeLightingQuality = before.style, before.quality
		end)
	end
	before = nil
end

-- the colours of real lamps, by what the thing is called
local LAMPS = { { "candle", 1900 }, { "fire", 2000 }, { "torch", 2050 }, { "flame", 2000 }, { "lantern", 2200 }, { "street", 2300 }, { "lamp", 2700 }, { "bulb", 2700 }, { "chandelier", 2600 }, { "screen", 7500 }, { "monitor", 7500 }, { "neon", 0 }, { "light", 3000 } }
function SceneKit.kelvin(k: number): Color3
	local t = k / 100
	local r = if t <= 66 then 255 else 329.7 * (t - 60) ^ -0.1332
	local g = if t <= 66 then 99.47 * math.log(t) - 161.1 else 288.1 * (t - 60) ^ -0.0755
	local b = if t >= 66 then 255 elseif t <= 19 then 0 else 138.5 * math.log(t - 10) - 305
	return Color3.fromRGB(math.clamp(r, 0, 255), math.clamp(g, 0, 255), math.clamp(b, 0, 255))
end
-- Gives every lamp in a map the colour and reach of a real one, adds a light to glowing parts that have none, and shadows for the `most` strongest.
-- Fires get the attribute "Flicker"; SceneKit.flicker() in a LocalScript makes them live. Returns how many it touched
function SceneKit.lamps(root: Instance, strength: number?, most: number?): number
	local k, list = strength or 1, {}
	for _, d in root:GetDescendants() do
		if d:IsA("BasePart") and d.Transparency < 1 then
			local light = d:FindFirstChildWhichIsA("Light", true)
			if light or d.Material == Enum.Material.Neon then
				local n = (d.Name .. " " .. (if d.Parent then d.Parent.Name else "")):lower()
				local temp = nil
				for _, e in LAMPS do
					if n:find(e[1] :: string) then
						temp = e[2]
						break
					end
				end
				local size = d.Size.Magnitude
				if not light and size < 12 then
					light = Instance.new("PointLight")
					light.Range, light.Brightness = math.clamp(8 + size * 3, 8, 26), 1
					light.Color = d.Color
					light.Name = "SceneKitLight"
					light.Parent = d
				end
				if light then
					local _, s = light.Color:ToHSV()
					if temp and temp > 0 and s < 0.75 then
						light.Color = SceneKit.kelvin(temp)
					end
					light.Brightness = math.clamp(light.Brightness * k, 0.4, 8)
					if n:find("fire") or n:find("torch") or n:find("candle") or n:find("flame") then
						light:SetAttribute("Flicker", light.Brightness)
					end
					table.insert(list, light)
				end
			end
		end
	end
	table.sort(list, function(a, b)
		return a.Brightness * ((a :: any).Range or 16) > b.Brightness * ((b :: any).Range or 16)
	end)
	for i, l in list do
		l.Shadows = i <= (most or 16)
	end
	return #list
end
-- in a LocalScript: fires breathe. Returns a function that stops it
function SceneKit.flicker(root: Instance?): () -> ()
	local L = {}
	for _, d in (root or workspace):GetDescendants() do
		if d:IsA("Light") and d:GetAttribute("Flicker") then
			table.insert(L, { d, d:GetAttribute("Flicker"), math.random() * 100 })
		end
	end
	local c = game:GetService("RunService").Heartbeat:Connect(function()
		local t = os.clock()
		for _, e in L do
			e[1].Brightness = e[2] * (0.86 + 0.22 * math.noise(t * 3.1, e[3]) + 0.12 * math.noise(t * 11, e[3], 4))
		end
	end)
	return function()
		c:Disconnect()
	end
end

-- ------------------------------------------------------------------------------------------------ building
local function still(name: string, size: Vector3, at: CFrame, c: Color3, material: string, parent: Instance): any
	return make("Part", { Name = name, Size = size, CFrame = at, Color = c, Material = (Enum.Material :: any)[material], Anchored = true, TopSurface = Enum.SurfaceType.Smooth, BottomSurface = Enum.SurfaceType.Smooth }, parent)
end
-- options: at = CFrame of the middle of the scene, light = false keeps the light of the place, ground = false builds no ground
function SceneKit.build(bytes: any, ModelKit: any, parent: Instance?, options: any?): Folder
	local opt = options or {}
	local head, b, from = SceneKit.read(bytes)
	local base: CFrame = opt.at or CFrame.new()
	local folder = make("Folder", { Name = head.name })
	if opt.ground ~= false then
		local g = make("Folder", { Name = "Ground" }, folder)
		still("Ground", Vector3.new(head.size[1], 4, head.size[2]), base * CFrame.new(0, -2, 0), color(head.ground[2]), head.ground[1], g)
		for i, p in head.paths do
			local h = 0.06 + i * 0.012 -- every path a little higher than the one before: two surfaces at one height would shimmer
			for k, q in p.points do
				local a = Vector3.new(q[1], 0, q[3])
				local disc = still("PathTurn", Vector3.new(h * 2, p.width, p.width), base * CFrame.new(a) * CFrame.Angles(0, 0, math.pi / 2), color(p.color), p.material, g)
				disc.Shape = Enum.PartType.Cylinder
				local z = p.points[k + 1]
				if z then
					local e = Vector3.new(z[1], 0, z[3])
					still("Path", Vector3.new(p.width, (h - 0.006) * 2, (e - a).Magnitude), base * CFrame.lookAt((a + e) / 2, e), color(p.color), p.material, g)
				end
			end
		end
	end
	local blocks = make("Folder", { Name = "Blocks" }, folder)
	for _, q in head.blocks do
		local p = still(q.name, Vector3.new(q.size[1], q.size[2], q.size[3]), base * CFrame.new(q.at[1], q.at[2], q.at[3]) * CFrame.Angles(0, math.rad(q.turn), 0), color(q.color), q.material, blocks)
		p.CanCollide, p.Transparency = q.solid, q.clear
	end
	local things = make("Folder", { Name = "Things" }, folder)
	local first: { [number]: Model } = {}
	for i, q in head.things do
		local n = q[2] + 1
		if not first[n] then
			local m = head.models[n]
			local bit = buffer.create(m[3])
			buffer.copy(bit, 0, b, from + m[2], m[3])
			local ok, made = pcall(ModelKit.build, bit)
			if ok then
				for _, p in made:GetDescendants() do
					if p:GetAttribute("Look") then
						p:SetAttribute("Look", n .. ":" .. p:GetAttribute("Look"))
					end
				end
			else -- one thing that cannot be made must never take the rest of the map with it
				warn("SceneKit: " .. q[1] .. " could not be built, a plain block stands in its place: " .. tostring(made))
				made = make("Model", { Name = q[1] })
				made.PrimaryPart = make("Part", { Name = "Main", Size = Vector3.new(4, 4, 4), CFrame = CFrame.new(0, 2, 0), Color = Color3.fromRGB(150, 140, 125) }, made)
				made.PrimaryPart.PivotOffset = CFrame.new(0, -2, 0)
			end
			first[n] = made
		end
		local model = first[n]:Clone()
		model.Name = q[1]
		local where = things
		if q[9] ~= "" then
			where = things:FindFirstChild(q[9] .. "s") or make("Folder", { Name = q[9] .. "s" }, things)
		end
		ModelKit.place(model, CFrame.new(), folder)
		if math.abs(q[7] - 1) > 1e-3 then
			model:ScaleTo(q[7])
		end
		model:PivotTo(base * CFrame.new(q[3], q[4], q[5]) * CFrame.Angles(0, math.rad(q[6]), 0))
		model.Parent = where
		if q[8] == 0 then
			for _, p in model:GetDescendants() do
				if p:IsA("BasePart") then
					p.CanCollide, p.CanTouch, p.CanQuery = false, false, false
					p.CastShadow = p.CastShadow and q[1] ~= "Horizon" -- hills far away must not take the evening sun
				end
			end
		end
		if i % 20 == 0 then
			task.wait()
		end
	end
	for _, m in first do
		m:Destroy()
	end
	local lamps = make("Folder", { Name = "Lamps" }, folder)
	for i, l in head.lamps do
		local p = make("Part", { Name = "Lamp" .. i, Size = Vector3.one * 0.4, CFrame = base * CFrame.new(l.at[1], l.at[2], l.at[3]), Transparency = 1, Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false }, lamps)
		make("PointLight", { Color = color(l.color), Brightness = l.bright, Range = l.reach, Shadows = i <= 12 }, p)
	end
	local marks = make("Folder", { Name = "Effects" }, folder)
	for _, e in head.effects do -- FxKit.play / FxKit.loop at these points
		make("Part", { Name = e[1], Size = Vector3.one * 0.4, CFrame = base * CFrame.new(e[2][1], e[2][2], e[2][3]), Transparency = 1, Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false }, marks)
	end
	folder:SetAttribute("Spawn", base * Vector3.new(head.spawn[1], head.spawn[2] + 3, head.spawn[3]))
	folder:SetAttribute("Face", base:VectorToWorldSpace(Vector3.new(head.face[1], 0, head.face[3])))
	local weak = if type(head.light) == "table" then head.light.lamp or 1 else 1
	if weak ~= 1 then
		for _, l in folder:GetDescendants() do
			if l:IsA("Light") then
				l:SetAttribute("Full", l.Brightness) -- what it is at night, for games whose day goes on
				l.Brightness *= weak
			end
		end
	end
	folder.Parent = parent or workspace
	if opt.light ~= false then
		SceneKit.light(head.light)
	end
	folder:SetAttribute("Built", true)
	return folder
end

-- on each player's machine: the shine that the server cannot send. options.most = megabytes for it (40). Returns how many kinds of things have it
function SceneKit.polish(folder: Instance, bytes: any, ModelKit: any, options: any?): number
	local left = ((options and options.most) or 40) * 1048576
	local head, b, from = SceneKit.read(bytes)
	local kinds: { [number]: any } = {}
	local function kind(p: Instance): (number?, string?)
		local n, name = string.match(tostring(p:GetAttribute("Look") or ""), "^(%d+):(.+)$")
		return tonumber(n), name
	end
	local function dress(p: Instance)
		local n, name = kind(p)
		if not n or not name or p:FindFirstChildOfClass("SurfaceAppearance") then
			return
		end
		if kinds[n] == nil then
			kinds[n] = false
			if left > 0 then
				local m = head.models[n]
				local bit = buffer.create(m[3])
				buffer.copy(bit, 0, b, from + m[2], m[3])
				local ok, set, used = pcall(ModelKit.surfaces, bit, left)
				if ok then
					kinds[n] = set
					left -= used
				end
				task.wait()
			end
		end
		local s = kinds[n] and kinds[n][name]
		if s then
			s:Clone().Parent = p
		end
	end
	while not folder:GetAttribute("Built") do
		task.wait(0.1)
	end
	local eye = workspace.CurrentCamera.CFrame.Position
	local all = {}
	for _, p in folder:GetDescendants() do
		if p:IsA("MeshPart") and kind(p) then
			table.insert(all, { p, ((p :: MeshPart).Position - eye).Magnitude })
		end
	end
	table.sort(all, function(x, y)
		return x[2] < y[2]
	end)
	for _, q in all do
		dress(q[1])
	end
	folder.DescendantAdded:Connect(function(p) -- things that come in later when the game streams the map
		if p:IsA("MeshPart") then
			dress(p)
		end
	end)
	local n = 0
	for _, k in kinds do
		n += if k then 1 else 0
	end
	return n
end

-- ------------------------------------------------------------------------------------------------ looking at a place that is already there
local function whole(i: Instance): (CFrame, Vector3)
	if i:IsA("Model") then
		return i:GetBoundingBox()
	end
	return (i :: BasePart).CFrame, (i :: BasePart).Size
end
local function lowest(at: CFrame, size: Vector3): (Vector3, Vector3)
	local h = size / 2
	local x, y, z = at.RightVector * h.X, at.UpVector * h.Y, at.LookVector * h.Z
	local r = Vector3.new(math.abs(x.X) + math.abs(y.X) + math.abs(z.X), math.abs(x.Y) + math.abs(y.Y) + math.abs(z.Y), math.abs(x.Z) + math.abs(y.Z) + math.abs(z.Z))
	return at.Position - r, at.Position + r
end
-- things = models that hold parts directly, and parts that belong to no model
local function things(root: Instance, out: { Instance })
	for _, c in root:GetChildren() do
		if c:IsA("Terrain") or c:IsA("Camera") or (c:IsA("Model") and c:FindFirstChildOfClass("Humanoid")) then
			continue
		elseif c:IsA("Model") and c:FindFirstChildWhichIsA("BasePart") or c:IsA("BasePart") then
			table.insert(out, c)
		else
			things(c, out)
		end
	end
end
function SceneKit.inspect(root: Instance?, most: number?): { any }
	local base = root or workspace
	local all: { Instance } = {}
	things(base, all)
	local found = {}
	local function say(what: string, i: Instance, words: string, fix: any?)
		table.insert(found, { kind = what, object = i, text = i:GetFullName() .. ": " .. words, fix = fix })
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local lamps, tops = 0, {}
	for n, i in all do
		if n > (most or 2000) then
			break
		end
		local at, size = whole(i)
		local lo, hi = lowest(at, size)
		local h = hi.Y - lo.Y
		if size.X * size.Z < 60 * 60 then
			params.FilterDescendantsInstances = { i }
			local near, inside = math.huge, 0
			local x, z = (hi.X - lo.X) * 0.36, (hi.Z - lo.Z) * 0.36
			for _, d in { Vector3.zero, Vector3.new(x, 0, z), Vector3.new(-x, 0, z), Vector3.new(x, 0, -z), Vector3.new(-x, 0, -z) } do
				local from = Vector3.new((lo.X + hi.X) / 2, lo.Y + math.min(h * 0.5, 4), (lo.Z + hi.Z) / 2) + d
				local hit = workspace:Raycast(from, Vector3.new(0, -500, 0), params)
				if hit then
					local gap = lo.Y - hit.Position.Y
					near = math.min(near, gap)
					if gap < -0.6 then
						inside += 1
					end
				end
			end
			local touch = #workspace:GetPartBoundsInBox(at, size + Vector3.one * 0.3, (function()
				local o = OverlapParams.new()
				o.FilterType, o.FilterDescendantsInstances, o.MaxParts = Enum.RaycastFilterType.Exclude, { i }, 3
				return o
			end)())
			if near ~= math.huge and near > 0.15 and touch == 0 then
				say("floating", i, ("floats %.2f studs above what is below it"):format(near), { move = Vector3.new(0, -near, 0) })
			elseif near == math.huge and touch == 0 then
				say("nothing below", i, "there is nothing under it")
			elseif inside >= 4 then
				say("sunk", i, "is sunk into the ground or into another thing")
			end
		end
		local loose = {}
		for _, p in if i:IsA("BasePart") then { i } else i:GetDescendants() do
			if p:IsA("BasePart") then
				if not p.Anchored and #(p :: BasePart):GetJoints() == 0 then
					table.insert(loose, p)
				end
				if (p :: BasePart).Size.Y > 0.02 and (p :: BasePart).CFrame.UpVector.Y > 0.999 and (p :: BasePart).Transparency < 0.9 then
					table.insert(tops, p)
				end
			elseif p:IsA("Light") and p.Enabled and (p :: any).Shadows then
				lamps += 1
			end
		end
		if #loose > 0 then
			say("loose", i, #loose .. " parts are neither anchored nor joined: they fall when the game starts", { anchor = loose })
		end
		if n % 200 == 0 then
			task.wait()
		end
	end
	-- two flat tops at the same height that cover each other shimmer
	table.sort(tops, function(a, b)
		return a.Position.Y + a.Size.Y / 2 < b.Position.Y + b.Size.Y / 2
	end)
	for k = 1, #tops - 1 do
		for j = k + 1, math.min(k + 12, #tops) do
			local a, b = tops[k], tops[j]
			local dy = (b.Position.Y + b.Size.Y / 2) - (a.Position.Y + a.Size.Y / 2)
			if dy > 0.004 then
				break
			end
			local al, ah = lowest(a.CFrame, a.Size)
			local bl, bh = lowest(b.CFrame, b.Size)
			local w, d = math.min(ah.X, bh.X) - math.max(al.X, bl.X), math.min(ah.Z, bh.Z) - math.max(al.Z, bl.Z)
			if w > 0.3 and d > 0.3 and (a.Color ~= b.Color or a.Material ~= b.Material) and not (a:IsA("MeshPart") or b:IsA("MeshPart")) then
				say("shimmer", b, "its top lies exactly in the top of " .. a.Name .. ": the two will flicker", { move = Vector3.new(0, 0.03, 0) })
			end
		end
	end
	if lamps > 24 then
		table.insert(found, { kind = "lamps", text = lamps .. " lamps throw shadows: keep it for about 12, switch Shadows off on the others" })
	end
	return found
end
function SceneKit.repair(found: { any }): { string }
	local done = {}
	for _, q in found do
		if q.fix and q.fix.move then
			local at = (q.object :: any):GetPivot();
			(q.object :: any):PivotTo(at + q.fix.move)
			table.insert(done, q.object.Name .. " moved by " .. tostring(q.fix.move))
		elseif q.fix and q.fix.anchor then
			for _, p in q.fix.anchor do
				p.Anchored = true
			end
			table.insert(done, q.object.Name .. " anchored")
		end
	end
	return done
end
return SceneKit
