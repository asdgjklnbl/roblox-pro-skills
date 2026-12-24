--!strict
-- Plays effects of the roblox-pro-modeler skill (.rbxfx) live, without uploading anything. Use it on the client.
-- local fx = FxKit.read(bytes)                      bytes from ModelKit.fetch / ModelKit.load
-- FxKit.play(fx, CFrame, scale?)                    plays once in the world (a "loop" effect runs until handle:Stop())
-- FxKit.attach(fx, part, offset?, scale?)           stays on a part: fire on a torch, aura on HumanoidRootPart
-- FxKit.trail(fx, part)                             sword trail between the Attachments TrailTop and TrailBottom of the part
-- FxKit.shake(how, seconds)                         camera shake for this player
-- FxKit.screen("impact" | "hurt" | "speed" | "focus" | "flash" | "heal", color?, seconds?)     what the player's own screen does. Small and short: it loses its force when every hit does it
-- FxKit.number(position, "128", { color=, crit=, top= })  a damage number that jumps up and falls. top = false: hidden behind walls (and the only way to see it in a picture of Studio's screen_capture)
-- FxKit.ghosts(character, seconds, color?)          pictures of the character left behind by a dash
-- FxKit.weather(fx)                                 rain, snow, leaves or motes that go along with the camera; returns the handle
-- FxKit.motion = true                               shows shakes and flashes also to players who have switched reduced motion on (for your own tests only)
local AssetService = game:GetService("AssetService")
local Debris = game:GetService("Debris")
local EncodingService = game:GetService("EncodingService")
local HttpService = game:GetService("HttpService")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local GuiService = game:GetService("GuiService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local FxKit = { motion = false }

local function calm(): boolean
	return GuiService.ReducedMotionEnabled and not FxKit.motion
end

export type Handle = { Root: BasePart, Stop: (self: Handle) -> () }

function FxKit.read(bytes: any): any
	local b = if type(bytes) == "string" then buffer.fromstring(bytes) else bytes
	if buffer.readu32(b, 0) == 0xFD2FB528 then
		b = EncodingService:DecompressBuffer(b, Enum.CompressionAlgorithm.Zstd)
	end
	local n = buffer.readu32(b, 0)
	local fx = HttpService:JSONDecode(buffer.readstring(b, 4, n))
	fx.data, fx.at, fx.made = b, 4 + n, {}
	return fx
end

-- whole picture (particles read flipbooks themselves) or one frame of it (beams cannot)
local function content(fx: any, name: string, frame: number?): Content
	local key = name .. (frame or "")
	if fx.made[key] then
		return fx.made[key]
	end
	local p = fx.pictures[name]
	local w, h, at, side = p[1], p[2], fx.at + p[3], p[4]
	local px
	if frame then
		local m = w // side
		px = buffer.create(m * m * 4)
		local x, y = (frame % side) * m, (frame // side) * m
		for row = 0, m - 1 do
			buffer.copy(px, row * m * 4, fx.data, at + ((y + row) * w + x) * 4, m * 4)
		end
		w, h = m, m
	else
		px = buffer.create(w * h * 4)
		buffer.copy(px, 0, fx.data, at, w * h * 4)
	end
	local image = AssetService:CreateEditableImage({ Size = Vector2.new(w, h) })
	image:WritePixelsBuffer(Vector2.zero, Vector2.new(w, h), px)
	-- particles, beams and trails show nothing when they get the EditableImage itself: it must be turned into fixed content first
	local result, fixed = AssetService:CreateDataModelContentAsync(Content.fromObject(image))
	assert(result == Enum.CreateContentResult.Success, "picture was refused: " .. tostring(result))
	image:Destroy() -- gives the memory back
	fx.made[key] = fixed
	return fx.made[key]
end

local function numbers(list: any, k: number?): NumberSequence
	local keys = {}
	for i, p in list do
		keys[i] = NumberSequenceKeypoint.new(math.clamp(p[1], 0, 1), p[2] * (k or 1))
	end
	keys[1] = NumberSequenceKeypoint.new(0, keys[1].Value)
	if keys[#keys].Time < 1 then
		table.insert(keys, NumberSequenceKeypoint.new(1, keys[#keys].Value))
	end
	return NumberSequence.new(keys)
end

local function colors(list: any): ColorSequence
	local keys = {}
	for i, p in list do
		keys[i] = ColorSequenceKeypoint.new(math.clamp(p[1], 0, 1), Color3.new(p[2][1], p[2][2], p[2][3]))
	end
	keys[1] = ColorSequenceKeypoint.new(0, keys[1].Value)
	if keys[#keys].Time < 1 then
		table.insert(keys, ColorSequenceKeypoint.new(1, keys[#keys].Value))
	end
	return ColorSequence.new(keys)
end

local function ghost(name: string, size: Vector3, at: CFrame): Part
	local p = Instance.new("Part")
	p.Name, p.Size, p.CFrame, p.Transparency = name, size, at, 1
	p.CanCollide, p.CanTouch, p.CanQuery, p.Massless, p.CastShadow = false, false, false, true, false
	p.Anchored = true
	return p
end

local GRIDS = { [2] = Enum.ParticleFlipbookLayout.Grid2x2, [4] = Enum.ParticleFlipbookLayout.Grid4x4, [8] = Enum.ParticleFlipbookLayout.Grid8x8 }

local function emitter(fx: any, l: any, k: number): ParticleEmitter
	local e = Instance.new("ParticleEmitter") :: any
	e.Name, e.Enabled = l.name, false
	e.TextureContent = content(fx, l.texture)
	local side = fx.pictures[l.texture][4]
	if side > 1 then
		e.FlipbookLayout = GRIDS[side]
		if side >= 4 then
			e.FlipbookMode = Enum.ParticleFlipbookMode.OneShot
		else
			e.FlipbookMode, e.FlipbookStartRandom = Enum.ParticleFlipbookMode.Random, true
			e.FlipbookFramerate = NumberRange.new(20)
		end
	end
	e.Lifetime = NumberRange.new(l.life[1], l.life[2])
	local flat = l.face == "ground"
	e.Speed = if flat and l.speed[2] == 0 then NumberRange.new(0.01) else NumberRange.new(l.speed[1] * k, l.speed[2] * k)
	e.SpreadAngle = if flat or l.inward then Vector2.zero else Vector2.new(math.min(l.spread, 180), math.min(l.spread, 180))
	e.EmissionDirection = Enum.NormalId.Top
	e.Size, e.Transparency, e.Color = numbers(l.size, k), numbers(l.clear), colors(l.color)
	e.LightEmission, e.LightInfluence, e.Brightness = l.add, l.world, l.bright
	e.Rotation, e.RotSpeed = NumberRange.new(l.turn[1], l.turn[2]), NumberRange.new(l.spin[1], l.spin[2])
	e.Drag, e.Acceleration = l.drag, Vector3.new(l.acc[1], l.acc[2], l.acc[3]) * k
	e.Squash, e.ZOffset, e.LockedToPart = numbers(l.squash), l.z * 0.5 * k, l.stick
	e.Orientation = if flat then Enum.ParticleOrientation.VelocityPerpendicular
		elseif l.face == "velocity" then Enum.ParticleOrientation.VelocityParallel
		elseif l.face == "up" then Enum.ParticleOrientation.FacingCameraWorldUp
		else Enum.ParticleOrientation.FacingCamera
	-- a sphere sends its particles outwards from its middle and a disc along its axis: only take the sphere when they may go anywhere
	local ball = l.area_kind == "ball" or l.area_kind == "shell"
	e.Shape = if ball and (l.inward or l.area > 0 and l.spread >= 180) then Enum.ParticleEmitterShape.Sphere
		elseif ball or l.area == 0 then Enum.ParticleEmitterShape.Box
		else Enum.ParticleEmitterShape.Disc
	e.ShapeStyle = if l.area_kind == "ball" or l.area_kind == "disc" then Enum.ParticleEmitterShapeStyle.Volume else Enum.ParticleEmitterShapeStyle.Surface
	e.ShapeInOut = if l.inward then Enum.ParticleEmitterShapeInOut.Inward else Enum.ParticleEmitterShapeInOut.Outward
	e.Rate = l.rate
	return e
end

local function start(fx: any, at: CFrame, scale: number, host: BasePart?): Handle
	local loop = fx.kind == "loop"
	local root = ghost("Fx_" .. fx.name, Vector3.one * 0.05, at)
	local running, emitters = true, {}
	local function hang(p: BasePart)
		if host then
			p.Anchored = false
			local w = Instance.new("WeldConstraint")
			w.Part0, w.Part1, w.Parent = host, p, p
		end
		p.Parent = root
	end
	if host then
		root.Anchored = false
		local w = Instance.new("WeldConstraint")
		w.Part0, w.Part1, w.Parent = host, root, root
	end
	root.Parent = workspace
	for _, l in fx.layers do
		local d = Vector3.new(l.dir[1], l.dir[2], l.dir[3]).Unit
		local turn = if d.Y > 0.999 then CFrame.identity else CFrame.fromRotationBetweenVectors(Vector3.yAxis, d)
		local a = math.max(l.area * 2 * scale, 0.05)
		-- the disc shape lies flat when the particles leave through the top
		local part = ghost(l.name, if l.area_kind == "disc" or l.area_kind == "circle" then Vector3.new(a, 0.05, a) else Vector3.one * a, at * CFrame.new(0, l.up * scale, 0) * turn)
		hang(part)
		local e = emitter(fx, l, scale)
		e.Parent = part
		table.insert(emitters, e)
		task.delay(l.delay, function()
			if not running then
				return
			end
			if l.burst > 0 then
				e:Emit(l.burst)
			end
			if l.rate > 0 then
				e.Enabled = true
				if not loop then
					task.wait(l.lasts)
					e.Enabled = false
				end
			end
		end)
	end
	for _, s in fx.lights do
		local light = Instance.new("PointLight")
		light.Color, light.Brightness, light.Range = Color3.new(s.color[1], s.color[2], s.color[3]), 0, math.min(s.reach * scale, 60)
		light.Parent = root
		task.delay(s.delay, function()
			light.Brightness = s.bright
			if not loop then
				TweenService:Create(light, TweenInfo.new(s.time, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Brightness = 0 }):Play()
			elseif s.flicker > 0 then
				while running and light.Parent do
					light.Brightness = s.bright * (1 + (math.noise(os.clock() * 7, s.reach) * 2) * s.flicker)
					task.wait(0.05)
				end
			end
		end)
	end
	for i, s in fx.beams do
		task.delay(s.delay, function()
			local a, b, beam = Instance.new("Attachment"), Instance.new("Attachment"), Instance.new("Beam") :: any
			a.Position, b.Position = Vector3.new(s.frm[1], s.frm[2], s.frm[3]) * scale, Vector3.new(s.to[1], s.to[2], s.to[3]) * scale
			local side = fx.pictures[s.texture][4]
			beam.Attachment0, beam.Attachment1, beam.FaceCamera, beam.Segments = a, b, true, 1
			beam.TextureMode, beam.TextureLength, beam.TextureSpeed = Enum.TextureMode.Stretch, 1, 0
			beam.Width0, beam.Width1 = s.width[1] * 3 * scale, s.width[2] * 3 * scale
			beam.Color, beam.Transparency = colors(s.color), numbers(s.clear)
			beam.LightEmission, beam.LightInfluence, beam.Brightness = s.add, 0, s.bright
			a.Parent, b.Parent, beam.Parent = root, root, root
			local till, n = os.clock() + s.time, i
			repeat
				beam.TextureContent = content(fx, s.texture, n % (side * side))
				n += 1
				task.wait(0.05)
			until os.clock() >= till or not s.jitter and task.wait(math.max(till - os.clock(), 0)) and false or not root.Parent
			beam:Destroy()
		end)
	end
	local handle = { Root = root } :: any
	function handle.Stop()
		running = false
		for _, e in emitters do
			e.Enabled = false
		end
		Debris:AddItem(root, 4)
	end
	if not loop then
		Debris:AddItem(root, fx.length + 1)
		if RunService:IsClient() and RunService:IsRunning() then
			for _, s in fx.shakes do
				local camera = workspace.CurrentCamera
				local far = (camera.CFrame.Position - at.Position).Magnitude
				FxKit.shake(s.how * math.clamp(1 - far / (s.reach * scale), 0, 1), s.time)
			end
		end
	end
	return handle
end

function FxKit.play(fx: any, at: CFrame, scale: number?): Handle
	return start(fx, at, scale or 1, nil)
end

function FxKit.attach(fx: any, part: BasePart, offset: CFrame?, scale: number?): Handle
	return start(fx, part.CFrame * (offset or CFrame.identity), scale or 1, part)
end

function FxKit.trail(fx: any, part: BasePart): { Trail }
	local made = {}
	for _, s in fx.trails do
		local t = Instance.new("Trail") :: any
		t.Attachment0, t.Attachment1 = part:FindFirstChild(s.top), part:FindFirstChild(s.bottom)
		assert(t.Attachment0 and t.Attachment1, part.Name .. " needs the Attachments " .. s.top .. " and " .. s.bottom)
		t.TextureContent = content(fx, s.texture)
		t.TextureMode, t.Lifetime, t.MinLength = Enum.TextureMode.Stretch, s.life, 0.02
		t.Color, t.Transparency, t.WidthScale = colors(s.color), numbers(s.clear), numbers(s.width)
		t.LightEmission, t.LightInfluence, t.Brightness, t.FaceCamera = s.add, 0, s.bright, false
		t.Enabled, t.Parent = false, part -- switch Enabled on only while the weapon really swings
		table.insert(made, t)
	end
	return made
end

function FxKit.shake(how: number, seconds: number)
	if how <= 0.01 or calm() then
		return
	end
	local began, seed = os.clock(), math.random() * 100
	local link
	link = RunService.PreRender:Connect(function()
		local t = (os.clock() - began) / seconds
		if t >= 1 then
			link:Disconnect()
			return
		end
		local k, n = how * (1 - t) ^ 2, os.clock() * 22
		local camera = workspace.CurrentCamera
		camera.CFrame *= CFrame.new(math.noise(n, seed) * k, math.noise(seed, n) * k, 0) * CFrame.Angles(0, 0, math.noise(n, seed, 5) * k * 0.05)
	end)
end

-- ------------------------------------------------------------------------------------------------ the player's own screen
local function over(name: string): ScreenGui
	local gui = Instance.new("ScreenGui")
	gui.Name, gui.IgnoreGuiInset, gui.DisplayOrder, gui.ResetOnSpawn = "FxScreen_" .. name, true, 50, false
	gui.Parent = (Players.LocalPlayer :: Player):WaitForChild("PlayerGui")
	return gui
end
local function tween(i: Instance, t: number, goal: any, style: Enum.EasingStyle?, way: Enum.EasingDirection?): Tween
	local w = TweenService:Create(i, TweenInfo.new(t, style or Enum.EasingStyle.Quad, way or Enum.EasingDirection.Out), goal)
	w:Play()
	return w
end
-- four soft borders in one colour: what the corner of the eye sees
local function vignette(gui: ScreenGui, color: Color3, deep: number): CanvasGroup
	local g = Instance.new("CanvasGroup")
	g.Size, g.BackgroundTransparency, g.GroupTransparency = UDim2.fromScale(1, 1), 1, 1
	for i, s in { { 0, 0, 1, deep, 90 }, { 0, 1 - deep, 1, deep, 270 }, { 0, 0, deep * 0.7, 1, 0 }, { 1 - deep * 0.7, 0, deep * 0.7, 1, 180 } } do
		local f = Instance.new("Frame")
		f.Position, f.Size, f.BackgroundColor3, f.BorderSizePixel = UDim2.fromScale(s[1], s[2]), UDim2.fromScale(s[3], s[4]), color, 0
		local u = Instance.new("UIGradient")
		u.Transparency, u.Rotation, u.Parent = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.25), NumberSequenceKeypoint.new(0.45, 0.75), NumberSequenceKeypoint.new(1, 1) }), s[5], f
		f.Parent = g
	end
	g.Parent = gui
	return g
end
local function show(kind: string, color: Color3?, seconds: number?)
	local quiet = calm()
	if kind == "impact" and not quiet then -- two frames of hard contrast, then back: the drawn "impact frame"
		local c = Instance.new("ColorCorrectionEffect")
		c.Saturation, c.Contrast, c.Brightness, c.TintColor = -1, 1.6, 0.12, color or Color3.new(1, 1, 1)
		c.Parent = workspace.CurrentCamera
		task.wait(0.05)
		c.Contrast, c.Brightness = 0.9, -0.12
		task.wait(0.035)
		tween(c, 0.10, { Saturation = 0, Contrast = 0, Brightness = 0, TintColor = Color3.new(1, 1, 1) })
		Debris:AddItem(c, 0.2)
	elseif kind == "flash" then
		local gui = over(kind)
		local f = Instance.new("Frame")
		f.Size, f.BackgroundColor3, f.BorderSizePixel, f.BackgroundTransparency = UDim2.fromScale(1, 1), color or Color3.new(1, 1, 1), 0, if quiet then 0.75 else 0.25
		f.Parent = gui
		tween(f, seconds or 0.25, { BackgroundTransparency = 1 })
		Debris:AddItem(gui, (seconds or 0.25) + 0.1)
	elseif kind == "hurt" or kind == "heal" then
		local gui = over(kind)
		local g = vignette(gui, color or (if kind == "hurt" then Color3.fromRGB(214, 20, 34) else Color3.fromRGB(80, 235, 130)), 0.30)
		tween(g, 0.05, { GroupTransparency = 0 }).Completed:Wait()
		tween(g, seconds or 0.55, { GroupTransparency = 1 })
		Debris:AddItem(gui, (seconds or 0.55) + 0.1)
	elseif kind == "speed" and not quiet then -- needles from the border towards the middle, new ones every few frames
		local gui, till, rng = over(kind), os.clock() + (seconds or 0.4), Random.new()
		local needles = {}
		for i = 1, 34 do
			local f = Instance.new("Frame")
			f.AnchorPoint, f.BorderSizePixel, f.BackgroundColor3 = Vector2.new(0.5, 0.5), 0, color or Color3.new(1, 1, 1)
			local u = Instance.new("UIGradient")
			u.Transparency, u.Parent = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.5, 0.55), NumberSequenceKeypoint.new(1, 0.1) }), f
			f.Parent = gui
			needles[i] = f
		end
		while os.clock() < till do
			for i, f in needles do
				-- in pixels, because a turned Frame turns round its own middle: from a wide ring round the hero out over the border, thin and clear at the inner end
				local a, w = (i + rng:NextNumber(-0.4, 0.4)) / #needles * math.pi * 2, gui.AbsoluteSize
				local from = Vector2.new(math.cos(a) * w.X, math.sin(a) * w.Y) * rng:NextNumber(0.27, 0.42)
				local long = w.X * 0.42
				local mid = w / 2 + from + from.Unit * long / 2
				f.Position, f.Size, f.Rotation = UDim2.fromOffset(mid.X, mid.Y), UDim2.fromOffset(long, rng:NextInteger(2, 6)), math.deg(math.atan2(from.Y, from.X))
			end
			task.wait(0.045)
		end
		gui:Destroy()
	elseif kind == "focus" then -- the world goes soft, the view comes a little nearer: for a finisher or an opened prize
		local camera, b = workspace.CurrentCamera, Instance.new("BlurEffect")
		b.Size, b.Parent = 0, camera
		local fov, t = camera.FieldOfView, seconds or 0.6
		tween(b, 0.12, { Size = 14 })
		if not quiet then
			tween(camera, 0.12, { FieldOfView = fov - 9 })
		end
		task.wait(t)
		tween(b, 0.3, { Size = 0 })
		tween(camera, 0.3, { FieldOfView = fov })
		Debris:AddItem(b, 0.4)
	end
end

function FxKit.screen(kind: string, color: Color3?, seconds: number?) -- comes back at once, the fight goes on
	task.spawn(show, kind, color, seconds)
end

function FxKit.number(at: Vector3, words: string, options: any?)
	local o = options or {}
	local crit = o.crit == true
	local spot = ghost("FxNumber", Vector3.one * 0.05, CFrame.new(at))
	local gui, label, line = Instance.new("BillboardGui"), Instance.new("TextLabel"), Instance.new("UIStroke")
	gui.Size, gui.AlwaysOnTop, gui.LightInfluence, gui.MaxDistance = UDim2.fromScale(crit and 7 or 5, crit and 2.8 or 2), o.top ~= false, 0, 160
	label.Size, label.AnchorPoint, label.Position, label.BackgroundTransparency = UDim2.fromScale(1, 1), Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), 1
	label.Text, label.TextScaled, label.Font = words, true, Enum.Font.Bangers
	label.TextColor3 = o.color or (if crit then Color3.fromRGB(255, 206, 40) else Color3.new(1, 1, 1))
	line.Thickness, line.Color, line.Parent = crit and 4 or 3, Color3.fromRGB(24, 12, 20), label
	label.Parent, gui.Parent, spot.Parent = gui, spot, workspace
	local scale = Instance.new("UIScale")
	scale.Scale, scale.Parent = crit and 2.4 or 1.7, label
	tween(scale, crit and 0.16 or 0.12, { Scale = 1 }, Enum.EasingStyle.Back)
	local side, began = (math.random() - 0.5) * 7, os.clock()
	local link
	link = RunService.PreRender:Connect(function()
		local t = os.clock() - began
		gui.StudsOffsetWorldSpace = Vector3.new(side * t, 9 * t - 11 * t * t + 1, 0)
		label.Rotation = if crit then math.sin(t * 40) * math.max(0, 0.3 - t) * 30 else 0
		if t > 0.5 then
			local a = math.clamp((t - 0.5) / 0.3, 0, 1)
			label.TextTransparency, line.Transparency = a, a
		end
		if t > 0.8 then
			link:Disconnect()
			spot:Destroy()
		end
	end)
end

function FxKit.ghosts(character: Model, seconds: number, color: Color3?)
	local till = os.clock() + seconds
	task.spawn(function()
	while os.clock() < till and character.Parent do
		local folder = Instance.new("Model")
		folder.Name = "FxGhost"
		for _, p in character:GetDescendants() do
			if p:IsA("BasePart") and p.Transparency < 1 and p.Name ~= "HumanoidRootPart" then
				local c = p:Clone()
				for _, x in c:GetChildren() do
					if not x:IsA("DataModelMesh") then
						x:Destroy()
					end
				end
				c.Anchored, c.CanCollide, c.CanTouch, c.CanQuery, c.CastShadow = true, false, false, false, false
				c.Material, c.Color, c.Transparency, c.CFrame = Enum.Material.Neon, color or Color3.fromRGB(120, 215, 255), 0.55, p.CFrame
				c.Parent = folder
				tween(c, 0.28, { Transparency = 1 })
			end
		end
		folder.Parent = workspace
		Debris:AddItem(folder, 0.32)
		task.wait(0.05)
	end
	end)
end

function FxKit.weather(fx: any, scale: number?): Handle
	local h = start(fx, CFrame.new(workspace.CurrentCamera.CFrame.Position), scale or 1, nil) :: any
	local parts = {}
	for _, p in h.Root:GetChildren() do
		if p:IsA("BasePart") then
			parts[p] = h.Root.CFrame:ToObjectSpace(p.CFrame)
		end
	end
	local link = RunService.PreRender:Connect(function()
		local c = workspace.CurrentCamera.CFrame
		local flat = Vector3.new(c.LookVector.X, 0, c.LookVector.Z)
		local base = CFrame.new(c.Position + (if flat.Magnitude > 0.1 then flat.Unit * 12 else Vector3.zero) - Vector3.yAxis * 6)
		h.Root.CFrame = base
		for p, o in parts do
			p.CFrame = base * o
		end
	end)
	local stop = h.Stop
	function h.Stop(s)
		link:Disconnect()
		stop(s)
	end
	return h
end

return FxKit
