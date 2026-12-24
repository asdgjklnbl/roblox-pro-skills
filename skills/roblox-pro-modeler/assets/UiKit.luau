--!strict
-- Builds the screens of the roblox-pro-modeler skill (.rbxui) as real ScreenGui objects and brings them to life. Client side.
-- local ui = UiKit.read(bytes)                     bytes from ModelKit.fetch (Studio) or ModelKit.load (stored in the place)
-- local gui = UiKit.build(ui, playerGui)           real Frames, TextLabels, UICorners …: can be looked at and changed in the Explorer
-- gui:set("health_a", 0.4)                         a bar runs there (with a white trail), a number counts up, a text is replaced, a switch flips
-- gui:on("buy_flame_blade", function(value) end)   buttons, switches (true/false), sliders (0..1). "*" hears everything
-- gui:cool("skill1", 5)   gui:open()   gui:close()  (true: at once)   gui:fill("goods", list, function(card, entry, i) end)
-- gui:tap(name)  gui:yes(name)  gui:no(name)       plays a press, a "done!", a "not enough" (shake, red). Real presses play by themselves, in the hand of the look
-- gui:fly("claim", "coins", 12)                    coins fly from a button into the purse
-- gui:keys(true)                                   the keys drawn on the slots press them (Input Action System)
-- No chat and no typing fields here on purpose: Roblox takes games down that show unfiltered player text or hold conversations outside TextChatService.
local AssetService = game:GetService("AssetService")
local EncodingService = game:GetService("EncodingService")
local GuiService = game:GetService("GuiService")
local HttpService = game:GetService("HttpService")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local UiKit = {}
UiKit.__index = UiKit

local AT = { tl = { 0, 0 }, t = { 0.5, 0 }, tr = { 1, 0 }, l = { 0, 0.5 }, c = { 0.5, 0.5 }, r = { 1, 0.5 }, bl = { 0, 1 }, b = { 0.5, 1 }, br = { 1, 1 } }
local EASE = { Bounce = Enum.EasingStyle.Bounce, Back = Enum.EasingStyle.Back, Quint = Enum.EasingStyle.Quint, Quad = Enum.EasingStyle.Quad, Sine = Enum.EasingStyle.Sine, Linear = Enum.EasingStyle.Linear }
local KEYS = { ["1"] = "One", ["2"] = "Two", ["3"] = "Three", ["4"] = "Four", ["5"] = "Five", ["6"] = "Six", ["7"] = "Seven", ["8"] = "Eight", ["9"] = "Nine", ["0"] = "Zero" }

function UiKit.read(bytes: any): any
	local b = if type(bytes) == "string" then buffer.fromstring(bytes) else bytes
	if buffer.readu32(b, 0) == 0xFD2FB528 then
		b = EncodingService:DecompressBuffer(b, Enum.CompressionAlgorithm.Zstd)
	end
	local n = buffer.readu32(b, 0)
	local ui = HttpService:JSONDecode(buffer.readstring(b, 4, n))
	ui.data, ui.from, ui.made = b, 4 + n, {}
	return ui
end

-- ids: { [picture key] = "rbxassetid://…" } when the pictures were uploaded; otherwise they are painted from the file
-- a phone may hold only a few editable pictures: a big one becomes fixed content and the editable copy is given back
local function keep(image: any): Content
	if image.Size.X * image.Size.Y >= 65536 then
		local ok, result, content = pcall(function()
			return AssetService:CreateDataModelContentAsync(Content.fromObject(image))
		end)
		if ok and result == Enum.CreateContentResult.Success then
			image:Destroy()
			return content
		end
	end
	return Content.fromObject(image)
end

local function picture(ui: any, key: string, ids: any): Content?
	if ids and ids[key] then
		return Content.fromUri(ids[key])
	end
	if ui.made[key] then
		return ui.made[key]
	end
	local p = ui.pics[key]
	local size = Vector2.new(p[1], p[2])
	local px = buffer.create(p[1] * p[2] * 4)
	buffer.copy(px, 0, ui.data, ui.from + p[3], p[1] * p[2] * 4)
	local ok, image = pcall(function()
		return AssetService:CreateEditableImage({ Size = size })
	end)
	if not ok or not image then
		return nil -- the game does not allow Mesh / Image APIs: save the screen with native=True or upload the pictures
	end
	image:WritePixelsBuffer(Vector2.zero, size, px)
	ui.made[key] = keep(image)
	return ui.made[key]
end

local function make(class: string, props: any, parent: Instance?): any
	local i = Instance.new(class) :: any
	for k, v in props do
		i[k] = v
	end
	i.Parent = parent
	return i
end
local function colors(stops: any): ColorSequence
	local keys = {}
	for i, s in stops do
		if i == 1 and s[1] > 0 then
			table.insert(keys, ColorSequenceKeypoint.new(0, Color3.fromHex(s[2])))
		end
		table.insert(keys, ColorSequenceKeypoint.new(s[1], Color3.fromHex(s[2])))
		if i == #stops and s[1] < 1 then
			table.insert(keys, ColorSequenceKeypoint.new(1, Color3.fromHex(s[2])))
		end
	end
	return ColorSequence.new(keys)
end
local function plain(stops: any): boolean
	for _, s in stops do
		if s[2] ~= stops[1][2] then
			return false
		end
	end
	return true
end
local function paint(target: any, prop: string, stops: any, angle: number)
	if plain(stops) then
		target[prop] = Color3.fromHex(stops[1][2])
	else
		target[prop] = Color3.new(1, 1, 1)
		make("UIGradient", { Color = colors(stops), Rotation = angle }, target)
	end
end
local function corner(o: any, b: any)
	if b.circle then
		make("UICorner", { CornerRadius = UDim.new(0.5, 0) }, o)
	elseif b.corners then
		local c = b.corners
		make("UICorner", { TopLeftRadius = UDim.new(0, c[1]), TopRightRadius = UDim.new(0, c[2]), BottomRightRadius = UDim.new(0, c[3]), BottomLeftRadius = UDim.new(0, c[4]) }, o)
	elseif b.r > 0 then
		make("UICorner", { CornerRadius = UDim.new(0, b.r) }, o)
	end
end
-- strokes and shadows are given relative to the size of the box, so they grow and shrink with it
local function stroke(o: any, stops: any, width: number, side: number, where: Enum.BorderStrokePosition, clear: number)
	local s = make("UIStroke", { ApplyStrokeMode = Enum.ApplyStrokeMode.Border, StrokeSizingMode = Enum.StrokeSizingMode.ScaledSize, Thickness = width / side, BorderStrokePosition = where, Transparency = clear, LineJoinMode = Enum.LineJoinMode.Round })
	paint(s, "Color", stops, 62)
	s.Parent = o
end
local function shadow(o: any, w: number, h: number, dx: number, dy: number, blur: number, grow: number, color: string, how: number, inset: boolean)
	local m = math.min(w, h)
	make("UIShadow", { Offset = UDim2.fromScale(dx / w, dy / h), BlurRadius = UDim.new(blur / m, 0), Spread = UDim2.fromScale(grow / w, grow / h), Color = Color3.fromHex(color), Transparency = 1 - how, Inset = inset, ZIndex = if inset then 1 else -1, ShowBehindParent = false }, o)
end
local function box(n: any, holder: any)
	local b, w, h = n.b, n.w, n.h
	local m = math.min(w, h)
	local face = holder
	local lip = if b.lip then b.lip[1] else 0
	if lip > 0 then
		local under = make("Frame", { Name = "Lip", BorderSizePixel = 0, Size = UDim2.new(1, 0, 1, lip), BackgroundColor3 = Color3.fromHex(b.lip[2]) }, holder)
		corner(under, b)
		if b.outer then
			stroke(under, b.outer[1], b.outer[2], m, Enum.BorderStrokePosition.Outer, 0)
		end
		if b.shadow then
			local s = b.shadow
			shadow(under, w, h + lip, s[1], s[2], s[3], 0, s[4], s[5], false)
		end
		if b.glow then
			shadow(under, w, h + lip, 0, 0, b.glow[1] * 1.3, b.glow[1] * 0.3, b.glow[2], b.glow[3], false)
		end
		face = make("Frame", { Name = "Face", BorderSizePixel = 0, Size = UDim2.fromScale(1, 1) }, holder)
		holder.BackgroundTransparency = 1
	elseif n.press and n.toggle == nil then -- the skin of a button is a piece of its own, so that it can be squashed while the words stay whole
		face = make("Frame", { Name = "Face", BorderSizePixel = 0, Size = UDim2.fromScale(1, 1) }, holder)
	end
	corner(face, b)
	if b.f then
		face.BackgroundTransparency = 1 - b.al
		paint(face, "BackgroundColor3", b.f, b.ang)
		if b.fade then
			local g = face:FindFirstChildOfClass("UIGradient") or make("UIGradient", {}, face)
			local keys = {}
			for i = 2, #b.fade do
				table.insert(keys, NumberSequenceKeypoint.new((i - 2) / (#b.fade - 2), 1 - b.fade[i]))
			end
			g.Rotation = b.fade[1]
			g.Transparency = NumberSequence.new(keys)
		end
	else
		face.BackgroundTransparency = 1
	end
	if b.gloss then
		local g = make("Frame", { Name = "Gloss", BorderSizePixel = 0, BackgroundColor3 = Color3.new(1, 1, 1), Size = UDim2.fromScale(1, 0.46) }, face)
		corner(g, { r = b.r, circle = b.circle })
		make("UIGradient", { Rotation = 90, Transparency = NumberSequence.new(1 - b.gloss, 1 - b.gloss * 0.55) }, g)
	end
	if b.inner then
		shadow(face, w, h, 0, 0, b.inner[1] * 1.2, 0, b.inner[2], b.inner[3], true)
	end
	if b.line then
		stroke(face, b.line[1], b.line[2], m, Enum.BorderStrokePosition.Inner, 1 - b.line[3])
	end
	if lip == 0 then
		if b.outer then
			stroke(face, b.outer[1], b.outer[2], m, Enum.BorderStrokePosition.Outer, 0)
		end
		if b.shadow then
			local s = b.shadow
			shadow(face, w, h, s[1], s[2], s[3], 0, s[4], s[5], false)
		end
		if b.glow then
			shadow(face, w, h, 0, 0, b.glow[1] * 1.3, b.glow[1] * 0.3, b.glow[2], b.glow[3], false)
		end
	end
end
local function pictures(self: any, tiles: any, holder: any, name: string, tint: Color3?): { any }
	local out = {}
	for _, t in tiles do
		local i = make("ImageLabel", { Name = name, BackgroundTransparency = 1, Position = UDim2.fromOffset(t[2], t[3]), Size = UDim2.fromOffset(t[4], t[5]), ScaleType = Enum.ScaleType.Stretch }, holder)
		if tint then
			i.ImageColor3 = tint
		end
		local c = picture(self.ui, t[1], self.ids)
		if c then
			i.ImageContent = c
		end
		i:SetAttribute("Picture", t[1])
		table.insert(out, i)
	end
	return out
end
local function sweepAt(gradients: { UIGradient }, v: number)
	local s
	if v <= 0.001 then
		s = NumberSequence.new(1)
	elseif v >= 0.998 then
		s = NumberSequence.new(0.32)
	else
		s = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(1 - v, 1), NumberSequenceKeypoint.new(math.min(1 - v + 0.001, 0.9995), 0.32), NumberSequenceKeypoint.new(1, 0.32) })
	end
	for _, g in gradients do
		g.Transparency = s
	end
end

local function build(self: any, n: any, parent: any, order: number): any
	local a = AT[n.a]
	local class = if n.press then "ImageButton" else "Frame"
	local o
	if n.k == "text" then
		o = make("TextLabel", { Text = n.s, TextSize = n.size, TextWrapped = n.wrap or false, BackgroundTransparency = 1, FontFace = Font.new("rbxasset://fonts/families/" .. n.font[1] .. ".json", (Enum.FontWeight :: any)[n.font[2]]), TextXAlignment = if n.al == "l" then Enum.TextXAlignment.Left elseif n.al == "r" then Enum.TextXAlignment.Right else Enum.TextXAlignment.Center, TextYAlignment = if n.va == "t" then Enum.TextYAlignment.Top elseif n.va == "b" then Enum.TextYAlignment.Bottom else Enum.TextYAlignment.Center })
		paint(o, "TextColor3", n.c, 90)
		if n.st then
			make("UIStroke", { Color = Color3.fromHex(n.st[1]), StrokeSizingMode = Enum.StrokeSizingMode.ScaledSize, Thickness = n.st[2] / n.size, LineJoinMode = Enum.LineJoinMode.Round }, o)
		end
	else
		o = make(class, { BackgroundTransparency = 1, BorderSizePixel = 0 })
		if n.press then
			o.AutoButtonColor = false
		end
	end
	o.Name = n.n or n.act or (string.upper(string.sub(n.k, 1, 1)) .. string.sub(n.k, 2) .. order)
	o.AnchorPoint = Vector2.new(a[1], a[2])
	o.Position = UDim2.new(a[1], n.x, a[2], n.y)
	if n.press then -- a button grows and shrinks about its middle
		o.AnchorPoint = Vector2.new(0.5, 0.5)
		o.Position += UDim2.fromOffset((0.5 - a[1]) * n.w, (0.5 - a[2]) * n.h)
	end
	o.Size = UDim2.fromOffset(n.w, n.h)
	o.ZIndex = order
	if n.clip then
		o.ClipsDescendants = true
	end
	if n.turn then
		o.Rotation = n.turn
	end
	for _, k in { "act", "flip", "slide", "keycap", "enter", "wait", "idle", "count" } do
		if n[k] ~= nil then
			o:SetAttribute(k, n[k])
		end
	end
	o.Parent = parent
	if n.robux and not self.ids then
		-- the Robux sign of Roblox itself
		make("TextLabel", { Name = "Robux", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Text = utf8.char(0xE002), TextScaled = true, FontFace = Font.fromEnum(Enum.Font.BuilderSansBold), TextColor3 = Color3.fromHex(n.robux) }, o)
	elseif n.cover then
		-- a picture behind everything: it fills any screen, what hangs over is cut off, the focus point stays in view
		o.ClipsDescendants = true
		local image = pictures(self, n.p, o, "Art")[1]
		local w, h, fx, fy = n.cover[1], n.cover[2], n.cover[3], n.cover[4]
		local function fill()
			local s = o.AbsoluteSize
			local k = math.max(s.X / w, s.Y / h)
			if k > 0 then
				image.Size = UDim2.fromOffset(math.ceil(w * k), math.ceil(h * k))
				image.Position = UDim2.fromOffset((s.X - w * k) * fx, (s.Y - h * k) * fy)
			end
		end
		o:GetPropertyChangedSignal("AbsoluteSize"):Connect(fill)
		task.defer(fill)
	elseif n.p then
		pictures(self, n.p, o, "Art")
	end
	if n.b then
		box(n, o)
	end
	local item: any = { n = n, o = o, home = o.Position, k = 1, push = 1, beat = 1 }
	table.insert(self.items, item)
	self.of[n] = item
	if n.n then
		self.names[n.n] = self.names[n.n] or {}
		table.insert(self.names[n.n], item)
	end
	for i, q in n.kids or {} do
		if q.n and n.sweep ~= nil and string.find(q.n, "_time") then
			q.above = true
		end
		build(self, q, o, i + 2)
	end
	if n.sweep ~= nil then
		local g = {}
		if n.m then
			for _, i in pictures(self, n.m, o, "Cooldown", Color3.fromHex("05060a")) do
				i.ZIndex = 60
				table.insert(g, make("UIGradient", { Type = Enum.GradientType.Conical, Rotation = -90 }, i))
			end
		else
			local f = make("Frame", { Name = "Cooldown", BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.fromHex("05060a"), ZIndex = 60 }, o)
			corner(f, n.b)
			table.insert(g, make("UIGradient", { Type = Enum.GradientType.Conical, Rotation = -90 }, f))
		end
		item.sweep = g
		sweepAt(g, n.sweep)
		for _, c in o:GetChildren() do
			if c:IsA("TextLabel") or c:FindFirstChildWhichIsA("TextLabel") then -- the number and the key stay in front of the shade
				c.ZIndex = 70
			end
		end
	end
	return o
end

local function tween(o: Instance, t: number, style: Enum.EasingStyle, goal: any, way: Enum.EasingDirection?): Tween
	local w = TweenService:Create(o, TweenInfo.new(t, style, way or Enum.EasingDirection.Out), goal)
	w:Play()
	return w
end

-- Roblox listens to one UIScale of an object only, so every piece has one: its place in the window (k) x the finger (push) x its heartbeat (beat)
local function scaler(item: any): UIScale
	item.us = item.us or item.scale or make("UIScale", { Name = "Grow" }, item.o)
	return item.us
end
local function rescale(self: any, item: any)
	if not item.coming and not self.leaving then
		scaler(item).Scale = math.max(0.02, item.k * item.push * item.beat)
	end
end

-- the same rule as in ui.py: every root hangs on a corner or edge of the safe area and has one scale
function UiKit:layout()
	local view = self.main.AbsoluteSize
	local full = self.back.AbsoluteSize
	if view.X < 2 then
		return
	end
	local touch = self.touch
	if touch == nil then
		touch = UserInputService.PreferredInput == Enum.PreferredInput.Touch
	end
	local k0 = math.min(math.max(math.min(full.X / 1280, full.Y / 720), if touch then 0.62 else 0.5), 1.6)
	self.k = k0
	for _, r in self.roots do
		local n, o = r.n, r.o
		if not n.back then
			local t = if touch and n.touch then n.touch else {}
			local k = k0 * (t.k or 1)
			if n.window then
				k = math.min(k, 0.94 * view.X / n.w, 0.95 * view.Y / (n.h + 40))
			end
			local a = AT[t.at or n.a]
			o.AnchorPoint = Vector2.new(a[1], a[2])
			o.Position = UDim2.new(a[1], (t.x or n.x) * k0, a[2], (t.y or n.y) * k0)
			if n.press then
				o.AnchorPoint = Vector2.new(0.5, 0.5)
				o.Position += UDim2.fromOffset((0.5 - a[1]) * n.w * k, (0.5 - a[2]) * n.h * k)
			end
			r.scale.Scale = k * r.push * r.beat
			local other = r.k ~= k or r.place ~= o.Position
			r.k, r.place = k, o.Position
			if other and r.coming then -- the window changed its size while this piece was still on its way in: it starts again, toward the new place
				self:_enter(r, 0)
			end
		end
	end
	for _, i in self.items do
		if i.n.to or i.n.pc or (i.n.touch and i.n.touch.hide) then
			i.o.Visible = if i.n.to then touch else not touch
		end
	end
end

local function say(self: any, act: string?, value: any, object: any)
	for _, f in self.heard[act or ""] or {} do
		task.spawn(f, value, object)
	end
	for _, f in self.heard["*"] or {} do
		task.spawn(f, act, value, object)
	end
end
function UiKit:on(act: string, f: (...any) -> ())
	self.heard[act] = self.heard[act] or {}
	table.insert(self.heard[act], f)
end
function UiKit:find(name: string): any
	local L = self.names[name]
	return L and L[1].o
end

local function comma(v: number): string
	local s = tostring(math.floor(math.abs(v) + 0.5)):reverse():gsub("(%d%d%d)", "%1,"):reverse():gsub("^,", "")
	return (if v < 0 then "-" else "") .. s
end
function UiKit:set(name: string, value: any)
	for _, item in self.names[name] or {} do
		local n, o = item.n, item.o
		if n.bar ~= nil then
			local v = math.clamp(value, 0, 1)
			local down = v < (item.value or n.bar)
			item.value = v
			for _, c in o:GetChildren() do
				local part = if c.Name == name .. "_fill" then 1 elseif c.Name == name .. "_lag" then 2 else 0
				if part > 0 then
					local full = c:FindFirstChildWhichIsA("GuiObject") :: any
					local goal = { Size = if n.tall then UDim2.fromOffset(c.Size.X.Offset, full.Size.Y.Offset * v) else UDim2.fromOffset(full.Size.X.Offset * v, c.Size.Y.Offset) } -- tall: a globe or a pillar that fills from below
					if part == 1 then
						tween(c, if down then 0.12 else 0.35, Enum.EasingStyle.Quad, goal)
					elseif down then
						task.delay(0.35, tween, c, 0.45, Enum.EasingStyle.Quad, goal, Enum.EasingDirection.In)
					else
						c.Size = goal.Size
					end
				elseif c:GetAttribute("knob") then
					c.Position = UDim2.new(0.5, (v - 0.5) * (n.w - 10), 0.5, 0)
				end
			end
			if down and n.w > 250 and not n.slide then -- a hit is felt
				local p = o.Position
				for i = 1, 4 do
					task.delay(i * 0.03, function()
						o.Position = if i == 4 then p else p + UDim2.fromOffset(math.random(-5, 5), math.random(-3, 3))
					end)
				end
			end
		elseif n.toggle ~= nil then
			item.value = value
			for _, c in o:GetChildren() do
				if c:GetAttribute("knob") then
					tween(c, 0.16, Enum.EasingStyle.Back, { Position = UDim2.new(0.5, if value then 26 else -26, 0.5, 0) })
				end
			end
			tween(o, 0.16, Enum.EasingStyle.Quad, { BackgroundColor3 = Color3.fromHex(if value then "35b85c" else "3a4050") })
			local g = o:FindFirstChildOfClass("UIGradient")
			if g then
				g:Destroy()
			end
		else
			local t = if o:IsA("TextLabel") then o else o:FindFirstChildWhichIsA("TextLabel", true)
			if t then
				local from = tonumber((t.Text:gsub("[^%d%.%-]", "")))
				if type(value) == "number" and from then
					task.spawn(function()
						local mine = {}
						item.run = mine
						local s = os.clock()
						while item.run == mine do
							local q = math.min(1, (os.clock() - s) / 0.5)
							t.Text = comma(from + (value - from) * (1 - (1 - q) ^ 3))
							if q >= 1 then
								break
							end
							RunService.Heartbeat:Wait()
						end
					end)
				else
					t.Text = tostring(value)
				end
			end
		end
	end
end
function UiKit:cool(name: string, seconds: number)
	for _, item in self.names[name] or {} do
		if item.sweep then
			local mine = {}
			item.run = mine
			task.spawn(function()
				local s = os.clock()
				local clock = item.o:FindFirstChild(name .. "_time") :: any
				if not clock then
					clock = make("TextLabel", { Name = name .. "_time", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 70, TextColor3 = Color3.new(1, 1, 1), TextSize = item.n.w * 0.42, FontFace = Font.fromEnum(Enum.Font.BuilderSansExtraBold) }, item.o)
					make("UIStroke", { Thickness = 3 }, clock)
				end
				item.busy = seconds > 0
				while item.run == mine do
					local left = seconds - (os.clock() - s)
					sweepAt(item.sweep, math.max(0, left / seconds))
					clock.Text = if left <= 0 then "" elseif left < 1 then string.format("%.1f", left) else tostring(math.ceil(left))
					if left <= 0 then
						item.busy = false
						if item.press then -- ready again: a jump and a flash
							self:_ready(item)
						end
						break
					end
					RunService.Heartbeat:Wait()
				end
			end)
		end
	end
end

-- fills a list (shop cards, bag places, rows) from data: the pieces already there are used again, the rest is hidden
function UiKit:fill(name: string, data: { any }, f: (any, any, number) -> ())
	local list = self:find(name)
	local kids = {}
	for _, c in list:GetChildren() do
		if c:IsA("GuiObject") then
			table.insert(kids, c)
		end
	end
	table.sort(kids, function(a, b)
		return a.ZIndex < b.ZIndex
	end)
	for i, c in kids do
		c.Visible = data[i] ~= nil
		if data[i] ~= nil then
			f(c, data[i], i)
		end
	end
end

-- ---------------------------------------------------------------- how a button feels under the finger
-- Every look has its own hand (ui.py: Theme "candy:punch", or feel="…" on one button). k, d: how stiff and how damped the spring is. down: size while held.
-- squash: how flat the skin goes. tilt: degrees it is knocked round. hop: how high its picture jumps. bits: what flies off
local FEEL: any = {
	jelly = { k = 430, d = 11, down = 0.95, squash = 0.17, tilt = 2, hop = 15, near = 1.06, bits = "bubble", light = 0.55 },
	punch = { k = 950, d = 23, down = 0.88, squash = 0.05, tilt = 5, hop = 10, near = 1.05, bits = "shard", light = 0.4, echo = 0.22 },
	gleam = { k = 420, d = 24, down = 0.95, squash = 0.02, tilt = 0, hop = 9, near = 1.045, bits = "spark", sheen = true },
	ring = { k = 620, d = 32, down = 0.965, squash = 0.015, tilt = 0, hop = 6, near = 1.035, bits = "line", ripple = true, echo = 0.16 },
	stamp = { k = 720, d = 20, down = 0.93, squash = 0.09, tilt = 2.5, hop = 7, near = 1.04, bits = "dust", light = 0.7 },
	pixel = { k = 900, d = 44, down = 0.92, squash = 0.04, tilt = 0, hop = 12, near = 1.05, bits = "square", light = 0.3, steps = true },
}
local function spring(m: any, f: any, dt: number, to: number, stiff: number?)
	for _ = 1, 2 do
		m.v += ((to - m.x) * f.k * (stiff or 1) - m.v * f.d) * dt * 0.5
		m.x += m.v * dt * 0.5
	end
end
-- a white cut-out of a picture (half as fine): light that lies exactly on a button of any form
local function white(ui: any, key: string): Content?
	local name = key .. "_white"
	if ui.made[name] == nil then
		ui.made[name] = false
		local p = ui.pics[key]
		local w, h = p[1] // 2, p[2] // 2
		local px = buffer.create(w * h * 4)
		buffer.fill(px, 0, 255)
		local from = ui.from + p[3] + 3
		for y = 0, h - 1 do
			for x = 0, w - 1 do
				buffer.writeu8(px, (y * w + x) * 4 + 3, buffer.readu8(ui.data, from + (y * 2 * p[1] + x * 2) * 4))
			end
		end
		pcall(function()
			local image = AssetService:CreateEditableImage({ Size = Vector2.new(w, h) })
			image:WritePixelsBuffer(Vector2.zero, image.Size, px)
			ui.made[name] = Content.fromObject(image)
		end)
	end
	return ui.made[name] or nil
end
-- a little four-pointed star, painted here
local function starlet(ui: any): Content?
	if ui.made.starlet == nil then
		ui.made.starlet = false
		local s = 40
		local px = buffer.create(s * s * 4)
		buffer.fill(px, 0, 255)
		for y = 0, s - 1 do
			for x = 0, s - 1 do
				local a, b = math.abs(x + 0.5 - s / 2) / (s / 2), math.abs(y + 0.5 - s / 2) / (s / 2)
				buffer.writeu8(px, (y * s + x) * 4 + 3, math.clamp((1 - (a ^ 0.55 + b ^ 0.55)) * 9, 0, 1) * 255)
			end
		end
		pcall(function()
			local image = AssetService:CreateEditableImage({ Size = Vector2.new(s, s) })
			image:WritePixelsBuffer(Vector2.zero, image.Size, px)
			ui.made.starlet = Content.fromObject(image)
		end)
	end
	return ui.made.starlet or nil
end
-- the player has switched animations off in the system: then nothing flies, sways or slides in. A button still answers the finger, only smaller.
-- options.motion = true (or gui.motion = true, from a switch in the settings of the game) shows everything anyway
local function calm(self: any): boolean
	if self.motion ~= nil then
		return not self.motion
	end
	return GuiService.ReducedMotionEnabled
end

-- the skins of a button: what gets squashed, lit and echoed
local function skins(self: any, item: any): any
	if item.skins then
		return item.skins
	end
	local L, o, n = {}, item.o, item.n
	for _, c in o:GetChildren() do
		if c.Name == "Face" or c.Name == "Lip" or c.Name == "Art" then
			table.insert(L, { o = c, p = c.Position, s = c.Size, art = c.Name == "Art", face = c.Name == "Face", lip = c.Name == "Lip" })
		end
	end
	local kids = {}
	for _, q in n.kids or {} do
		local i = self.of[q]
		if i then
			local moves = i.n.idle == "float" or i.n.idle == "bounce" or i.n.enter
			table.insert(kids, { o = i.o, p = i.home, free = not moves })
			if q.k == "icon" and not item.icon then
				item.icon = { o = i.o, p = i.home, r = i.n.turn or 0, free = not moves, h = { x = 0, v = 0 }, t = { x = 0, v = 0 } }
			end
		end
	end
	item.skins, item.kids = L, kids
	return L
end
local function light(self: any, skin: any): any
	if skin.light == nil then
		local i
		if skin.art then
			local key = skin.o:GetAttribute("Picture")
			local c = if key and not (self.ids and self.ids[key]) then white(self.ui, key) else nil
			i = c and make("ImageLabel", { Name = "Light", BackgroundTransparency = 1, ImageTransparency = 1, Size = UDim2.fromScale(1, 1), ImageContent = c, ZIndex = 40 }, skin.o)
		elseif skin.face then
			i = make("Frame", { Name = "Light", BorderSizePixel = 0, BackgroundTransparency = 1, BackgroundColor3 = Color3.new(1, 1, 1), Size = UDim2.fromScale(1, 1), ZIndex = 40 }, skin.o)
			local c = skin.o:FindFirstChildOfClass("UICorner")
			if c then
				c:Clone().Parent = i
			end
		end
		skin.light = i or false
		skin.fade = if skin.art then "ImageTransparency" else "BackgroundTransparency"
		skin.tone = if skin.art then "ImageColor3" else "BackgroundColor3"
		if i then
			skin.beam = make("UIGradient", { Enabled = false }, i)
		end
	end
	return skin.light
end
local function band(q: any, i: any): any
	if q.wave then
		q.wave.Parent = nil
	end
	q.beam.Parent = i
	return q.beam
end
local function flash(self: any, item: any, clear: number, color: Color3?, time: number?)
	for _, q in skins(self, item) do
		local i = light(self, q)
		if i then
			band(q, i).Enabled = false
			i[q.tone] = color or Color3.new(1, 1, 1)
			i[q.fade] = clear
			tween(i, time or 0.3, Enum.EasingStyle.Quad, { [q.fade] = 1 })
		end
	end
end
-- a band of light that runs over the button
local function sheen(self: any, item: any, time: number, how: number)
	for _, q in skins(self, item) do
		local i = light(self, q)
		if i then
			band(q, i)
			i[q.tone], i[q.fade] = Color3.new(1, 1, 1), 0
			q.beam.Rotation = 18
			q.beam.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.36, 1), NumberSequenceKeypoint.new(0.5, 1 - how), NumberSequenceKeypoint.new(0.64, 1), NumberSequenceKeypoint.new(1, 1) })
			q.beam.Offset = Vector2.new(-0.9, 0)
			q.beam.Enabled = true
			local mine = tween(q.beam, time, Enum.EasingStyle.Sine, { Offset = Vector2.new(0.9, 0) }, Enum.EasingDirection.InOut)
			mine.Completed:Once(function(state)
				if state == Enum.PlaybackState.Completed then
					i[q.fade] = 1
				end
			end)
		end
	end
end
-- the form of the button runs outward and fades
local function echo(self: any, item: any, grow: number, color: Color3)
	local o, n = item.o, item.n
	local w, h = n.w, n.h
	for _, q in skins(self, item) do
		local i
		if q.art then
			local key = q.o:GetAttribute("Picture")
			local c = if key and not (self.ids and self.ids[key]) then white(self.ui, key) else nil
			if c then
				local a = AT.c
				i = make("ImageLabel", { Name = "Echo", BackgroundTransparency = 1, ImageContent = c, ImageColor3 = color, ImageTransparency = 0.25, AnchorPoint = Vector2.new(a[1], a[2]), Position = q.p + UDim2.fromOffset(q.s.X.Offset / 2, q.s.Y.Offset / 2), Size = q.s, ZIndex = -5 }, o)
				tween(i, 0.45, Enum.EasingStyle.Quint, { Size = q.s + UDim2.fromOffset(h * grow * 2, h * grow * 2), ImageTransparency = 1 })
			end
		elseif q.face then
			i = make("Frame", { Name = "Echo", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1), ZIndex = -5 }, o)
			local c = q.o:FindFirstChildOfClass("UICorner")
			if c then
				c:Clone().Parent = i
			end
			local s = make("UIStroke", { Color = color, Thickness = 4, Transparency = 0.1 }, i)
			tween(i, 0.45, Enum.EasingStyle.Quint, { Size = UDim2.new(1, h * grow * 2, 1, h * grow * 2) })
			tween(s, 0.45, Enum.EasingStyle.Quad, { Transparency = 1, Thickness = 1 })
		end
		if i then
			task.delay(0.5, i.Destroy, i)
		end
	end
end
-- a wave of light from the place that was touched, never outside of the button
local function ripple(self: any, item: any, at: Vector2?)
	for _, q in skins(self, item) do
		local i = light(self, q)
		if i then
			local a, s = q.o.AbsolutePosition, q.o.AbsoluteSize
			local p = if at then (at - a) / s - Vector2.new(0.5, 0.5) else Vector2.zero
			local g = q.wave or make("UIGradient", { Type = Enum.GradientType.Radial, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(0.72, 0.1), NumberSequenceKeypoint.new(0.86, 0.5), NumberSequenceKeypoint.new(1, 1) }) }, nil)
			q.wave = g
			q.beam.Parent, g.Parent = nil, i
			g.Offset, g.Scale = Vector2.new(math.clamp(p.X, -0.5, 0.5), math.clamp(p.Y, -0.5, 0.5)), 0.08
			i[q.tone], i[q.fade] = Color3.new(1, 1, 1), 0.2
			tween(g, 0.5, Enum.EasingStyle.Quad, { Scale = 2.6 })
			tween(i, 0.5, Enum.EasingStyle.Quad, { [q.fade] = 1 }, Enum.EasingDirection.In)
		end
	end
end

-- pieces that fly over the whole screen: a few plain frames with a real throw, gone after half a second
local function sky(self: any): any
	if not self.sky then
		self.sky = make("Frame", { Name = "Sky", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 10000, Active = false }, self.main)
	end
	return self.sky
end
local BITS: any = {
	bubble = { size = { 10, 24 }, speed = { 190, 460 }, pull = -260, drag = 3.2, life = { 0.5, 0.9 } },
	spark = { size = { 14, 30 }, speed = { 170, 470 }, pull = 420, drag = 2.6, life = { 0.5, 0.9 } },
	shard = { size = { 20, 46 }, speed = { 640, 1450 }, pull = 0, drag = 6, life = { 0.26, 0.48 } },
	line = { size = { 16, 32 }, speed = { 280, 560 }, pull = 0, drag = 5.2, life = { 0.28, 0.46 } },
	dust = { size = { 18, 42 }, speed = { 100, 280 }, pull = -40, drag = 4, life = { 0.4, 0.7 } },
	square = { size = { 10, 18 }, speed = { 230, 500 }, pull = 900, drag = 1.2, life = { 0.4, 0.65 } },
}
local function burst(self: any, o: any, kind: string, many: number, own: Color3)
	if calm(self) or #self.bits > 90 then
		return
	end
	local how, home = BITS[kind], sky(self)
	local half = o.AbsoluteSize / 2
	local k = (self.k or 1) * math.clamp(0.7 + half.Y * 2 / (self.k or 1) / 75, 0.95, 2.1) -- a big button throws bigger pieces
	local middle = o.AbsolutePosition + half - home.AbsolutePosition
	local tones = { Color3.new(1, 1, 1), Color3.fromHex(self.ui.gold), own }
	local between = function(a: any)
		return a[1] + (a[2] - a[1]) * math.random()
	end
	for i = 1, many do
		local a = (i + math.random() * 0.8) / many * math.pi * 2
		local d = Vector2.new(math.cos(a), math.sin(a))
		local rim = 1 / math.max(math.abs(d.X) / math.max(half.X, 1), math.abs(d.Y) / math.max(half.Y, 1))
		local p = middle + d * (rim + 4 * k) -- from the rim outward: the words stay readable
		local z = between(how.size) * k
		local tone = tones[i % #tones + 1]
		local f: any
		local star = if kind == "spark" or (kind == "bubble" and i % 3 == 0) then starlet(self.ui) else nil
		if star then
			f = make("ImageLabel", { BackgroundTransparency = 1, ImageContent = star, ImageColor3 = tone, Size = UDim2.fromOffset(z * 1.3, z * 1.3), Rotation = math.random(0, 90) }, home)
		else
			f = make("Frame", { BorderSizePixel = 0, BackgroundColor3 = tone, Size = UDim2.fromOffset(z, z) }, home)
			if kind == "bubble" then
				f.BackgroundTransparency = 0.45
				make("UICorner", { CornerRadius = UDim.new(0.5, 0) }, f)
				make("UIStroke", { Color = Color3.new(1, 1, 1), Thickness = 1.5 * k, Transparency = 0.15 }, f)
			elseif kind == "dust" then
				f.BackgroundColor3, f.BackgroundTransparency = Color3.fromHex("cdb893"), 0.35
				make("UICorner", { CornerRadius = UDim.new(0.5, 0) }, f)
			elseif kind == "shard" or kind == "line" then
				f.Size = UDim2.fromOffset(z, if kind == "line" then math.max(2, 3 * k) else math.max(2, z * 0.13))
				f.Rotation = math.deg(a)
				if kind == "shard" then
					make("UIGradient", { Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.55, 0), NumberSequenceKeypoint.new(1, 0) }) }, f)
				end
			elseif kind == "spark" then
				f.Rotation = 45
			end
		end
		f.AnchorPoint, f.Position = Vector2.new(0.5, 0.5), UDim2.fromOffset(p.X, p.Y)
		table.insert(self.bits, { o = f, p = p, v = d * between(how.speed) * k, pull = how.pull * k, drag = how.drag, t = 0, life = between(how.life), w = f.Size.X.Offset, h = f.Size.Y.Offset, r = f.Rotation, turn = if kind == "shard" or kind == "line" then 0 else math.random(-260, 260), grow = kind == "dust", grid = if kind == "square" then 6 * k else nil })
	end
	self:wake()
end
local function fly(self: any, b: any, dt: number): boolean
	b.t += dt
	local t = b.t / b.life
	if t >= 1 then
		b.o:Destroy()
		if b.done then
			b.done()
		end
		return true
	end
	if b.t < 0 then
		return false
	end
	if b.to then -- a coin on its way to the purse: first out, then in a curve home, faster and faster
		local e = t * t * (3 - 2 * t)
		local u = 1 - e
		b.p = b.from * u * u + b.over * 2 * u * e + b.to * e * e
		b.o.Visible = true
	else
		b.v = b.v * math.exp(-b.drag * dt) + Vector2.new(0, b.pull * dt)
		b.p += b.v * dt
	end
	local s = if b.grow then 0.6 + t * 0.9 elseif b.to then 1 - 0.35 * t else 1 - t * t
	local x, y = b.p.X, b.p.Y
	if b.grid then
		x, y = math.round(x / b.grid) * b.grid, math.round(y / b.grid) * b.grid
		s = if t > 0.6 then 0.5 else 1
	else
		b.o.Rotation = b.r + b.turn * b.t
	end
	b.o.Position, b.o.Size = UDim2.fromOffset(x, y), UDim2.fromOffset(b.w * s, b.h * s)
	if b.grow then
		b.o.BackgroundTransparency = 0.45 + 0.55 * t
	end
	return false
end

-- one clock moves everything that is in motion and stops when all is still
local function pose(self: any, item: any, f: any)
	local m = item.motion
	local s, q, r, y = m.s.x, m.q.x, m.r.x, m.y.x
	if f.steps then
		s, q, y, r = math.round(s * 25) / 25, math.round(q * 20) / 20, math.round(y / 3) * 3, 0
	end
	item.push = s
	rescale(self, item)
	item.o.Rotation = (item.n.turn or 0) + r
	local w, h = item.n.w, item.n.h
	for _, k in item.skins do
		if k.art then
			local px, py, sx, sy = k.p.X.Offset, k.p.Y.Offset, k.s.X.Offset, k.s.Y.Offset
			k.o.Position = UDim2.fromOffset(w / 2 + (px - w / 2) * (1 + q), h * 0.86 + (py - h * 0.86) * (1 - q) + y)
			k.o.Size = UDim2.fromOffset(sx * (1 + q), sy * (1 - q))
		else
			k.o.Position = UDim2.new(-q / 2, 0, q * 0.86, if k.lip then 0 else y)
			k.o.Size = UDim2.new(1 + q, 0, 1 - q, k.s.Y.Offset)
		end
	end
	for _, k in item.kids do
		if k.free and not (item.icon and item.icon.o == k.o) then
			k.o.Position = k.p + UDim2.fromOffset(0, y + q * h * 0.36)
		end
	end
	local i = item.icon
	if i then
		if i.free then
			i.o.Position = i.p + UDim2.fromOffset(0, y + q * h * 0.36 - i.h.x)
		end
		i.o.Rotation = i.r + i.t.x
	end
end
function UiKit:wake()
	if self.clock then
		return
	end
	self.clock = RunService.RenderStepped:Connect(function(dt)
		dt = math.min(dt, 1 / 24)
		for item, f in self.moving do
			local m = item.motion
			spring(m.s, f, dt, m.s.to)
			spring(m.q, f, dt, m.q.to)
			spring(m.r, f, dt, m.r.to, 0.7)
			spring(m.y, f, dt, m.y.to, 1.4)
			local i = item.icon
			local rest = math.abs(m.s.v) + math.abs(m.q.v) + (math.abs(m.r.v) + math.abs(m.y.v)) * 0.02 + math.abs(m.s.x - m.s.to) * 9 + math.abs(m.q.x - m.q.to) * 9 + math.abs(m.r.x - m.r.to) * 0.1
			if i then
				spring(i.h, f, dt, 0, 0.8)
				spring(i.t, f, dt, i.to or 0, 0.6)
				rest += (math.abs(i.h.v) + math.abs(i.t.v)) * 0.02 + math.abs(i.h.x) * 0.1 + math.abs(i.t.x - (i.to or 0)) * 0.1
			end
			if rest < 0.04 or not item.o.Parent then
				m.s.x, m.q.x, m.r.x, m.y.x = m.s.to, m.q.to, m.r.to, m.y.to
				if i then
					i.h.x, i.t.x = 0, i.to or 0
				end
				self.moving[item] = nil
			end
			pose(self, item, f)
		end
		for i = #self.bits, 1, -1 do
			if fly(self, self.bits[i], dt) then
				table.remove(self.bits, i)
			end
		end
		if next(self.moving) == nil and #self.bits == 0 then
			self.clock:Disconnect()
			self.clock = nil
		end
	end)
end
local function hand(self: any, item: any): (any, any)
	local f = FEEL[item.n.feel or self.ui.feel or "gleam"] or FEEL.gleam
	if not item.motion then
		skins(self, item)
		item.motion = { s = { x = 1, v = 0, to = 1 }, q = { x = 0, v = 0, to = 0 }, r = { x = 0, v = 0, to = 0 }, y = { x = 0, v = 0, to = 0 } }
	end
	self.moving[item] = f
	self:wake()
	return f, item.motion
end
local function near(self: any, item: any, on: boolean)
	if os.clock() < (item.later or 0) then
		return -- it is still coming in
	end
	local f, m = hand(self, item)
	local small = item.n.quiet
	item.over = on
	m.s.to = if on then (if small then 1.02 else f.near) else 1
	m.q.to, m.y.to = 0, 0
	if on and not calm(self) then
		m.s.v += if small then 0.2 else 0.9
		if item.icon then
			item.icon.t.v += 130
			item.icon.h.v += f.hop * 9
		end
		if not small then
			sheen(self, item, 0.5, if f.sheen then 0.6 else 0.32)
		end
	end
	if string.find(item.n.act or "", "^close") then
		m.r.to = if on then 90 else 0
	end
end
local function down(self: any, item: any)
	local f, m = hand(self, item)
	local small = item.n.quiet
	local b = item.n.b
	m.s.to = if small then 0.98 else f.down
	m.y.to = if b and b.lip then b.lip[1] * 0.85 else 2
	m.q.to = f.squash * (if small then 0.12 else math.min(1, 90 / item.n.h))
	m.s.v -= if small then 0.3 else 2.2
end
-- let go: it springs back past its size, its picture jumps, light runs over it and pieces fly
local function pop(self: any, item: any, at: Vector2?, big: boolean?)
	local f, m = hand(self, item)
	local n = item.n
	local small = n.quiet
	m.s.to, m.q.to, m.y.to = if item.over then (if small then 1.02 else f.near) else 1, 0, 0
	local quiet = calm(self)
	local fit = math.min(1, 90 / n.h) * (if quiet then 0.6 else 1) -- a big card must not wobble like a small button
	m.s.v += if small then 0.5 else 2.6 * (if big then 1.5 elseif quiet then 0.6 else 1)
	m.q.v -= f.squash * (if small then 2 else 17 * fit)
	m.r.v += (if math.random() < 0.5 then -1 else 1) * f.tilt * (if small or quiet then 2 else 26 * fit)
	if item.icon then
		item.icon.h.v += f.hop * 26
		item.icon.t.v += (if math.random() < 0.5 then -1 else 1) * 420
	end
	if small then
		return
	end
	local own = Color3.fromHex(if n.b and n.b.f then n.b.f[1][2] else self.ui.accent)
	if f.ripple then
		ripple(self, item, at)
	elseif f.sheen then
		sheen(self, item, 0.38, 0.95)
	else
		flash(self, item, f.light)
	end
	if quiet then
		return
	end
	if f.echo then
		echo(self, item, f.echo, if f.ripple then own:Lerp(Color3.new(1, 1, 1), 0.35) else Color3.new(1, 1, 1))
	end
	burst(self, item.o, f.bits, if big then 26 elseif n.main then 16 else 9, own)
end
-- from your own code. gui:tap("play") plays the press. gui:yes("buy_flame_blade") a bigger one: it worked. gui:no("buy_flame_blade") shakes its head and goes red: not enough coins
function UiKit:tap(name: string)
	self:_play(name, function(item)
		pop(self, item)
	end)
end
function UiKit:yes(name: string)
	self:_play(name, function(item)
		pop(self, item, nil, true)
		if not calm(self) then
			echo(self, item, 0.35, Color3.fromHex(self.ui.gold))
		end
	end)
end
function UiKit:no(name: string)
	self:_play(name, function(item)
		hand(self, item)
		flash(self, item, 0.25, Color3.fromHex("ff2f3d"), 0.45)
		if item.shaking then
			return
		end
		item.shaking = true
		local home = item.o.Position
		task.spawn(function()
			local t0 = os.clock()
			while os.clock() - t0 < 0.42 and item.o.Parent do
				local t = (os.clock() - t0) / 0.42
				item.o.Position = home + UDim2.fromOffset(math.sin(t * math.pi * 7) * 11 * (1 - t), 0)
				RunService.RenderStepped:Wait()
			end
			item.o.Position = home
			item.shaking = nil
		end)
	end)
end
function UiKit:_play(name: string, f: (any) -> ())
	for _, item in self.items do
		if item.press and (item.n.act == name or item.n.n == name) then
			f(item)
		end
	end
end
-- gui:fly("claim", "coins", 12)   the picture beside the number (a coin, a gem) flies there from a button, piece by piece, and the purse jumps. Call it when the server has said yes
function UiKit:fly(from: string, to: string, many: number?, done: (() -> ())?)
	local goal = self:find(to)
	local start: any
	for _, item in self.items do
		if item.n.act == from or item.n.n == from then
			start = item.o
			break
		end
	end
	local art, purse: any, any
	for _ = 1, 3 do -- the number itself, or the pill round it: the sign in there is what flies
		for _, item in self.items do
			if item.o == goal then
				skins(self, item)
				if item.icon then
					purse, art = item, item.icon.o:FindFirstChildWhichIsA("ImageLabel", true)
				end
			end
		end
		if art or not goal then
			break
		end
		goal = goal.Parent
	end
	if not start or not art or calm(self) then
		if done then
			done()
		end
		return
	end
	local home = sky(self)
	local a = start.AbsolutePosition + start.AbsoluteSize / 2 - home.AbsolutePosition
	local b = art.AbsolutePosition + art.AbsoluteSize / 2 - home.AbsolutePosition
	local z = math.max(18, art.AbsoluteSize.Y)
	local n = math.clamp(many or 8, 1, 24)
	for i = 1, n do
		local c = make("ImageLabel", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(z, z), Visible = false }, home)
		c.ImageContent = art.ImageContent
		local side = (math.random() - 0.5) * 2
		local out = Vector2.new(side * 190, -60 - math.random() * 150) * (self.k or 1)
		table.insert(self.bits, { o = c, p = a, from = a, to = b, over = a + out, t = -(i - 1) * 0.045, life = 0.62 + math.random() * 0.12, w = z * 1.25, h = z * 1.25, r = math.random(-30, 30), turn = math.random(-200, 200), done = function()
			if purse then
				local _, m = hand(self, purse)
				m.s.v = math.max(m.s.v, 1.9)
				if purse.icon then
					purse.icon.h.v += 60
				end
			end
			if i == n and done then
				done()
			end
		end })
	end
	self:wake()
end

function UiKit:_ready(item: any)
	local _, m = hand(self, item)
	m.s.v += 3.2
	flash(self, item, 0.2, nil, 0.4)
end

local function buttons(self: any)
	for _, item in self.items do
		local n, o = item.n, item.o
		if n.press then
			item.press = true
			o.Selectable = not n.quiet
			local function once() -- one press, however many events tell of it
				if os.clock() - (item.last or 0) > 0.05 then
					item.last = os.clock()
					item.click()
				end
			end
			-- fingers may hit a little beside a small button
			local reach = make("Frame", { Name = "Reach", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, 24, 1, 24), ZIndex = -1, Visible = not n.quiet }, o)
			reach.InputBegan:Connect(function(i)
				if i.UserInputType == Enum.UserInputType.Touch then
					item.reach = true
				end
			end)
			reach.InputEnded:Connect(function(i)
				if i.UserInputType == Enum.UserInputType.Touch and item.reach then
					item.reach = false
					local p, q, z = i.Position, o.AbsolutePosition, o.AbsoluteSize
					if p.X < q.X or p.Y < q.Y or p.X > q.X + z.X or p.Y > q.Y + z.Y then
						once()
					end
				end
			end)
			o.MouseEnter:Connect(function()
				near(self, item, true)
				say(self, "hover", n.act, o)
			end)
			o.MouseLeave:Connect(function()
				near(self, item, false)
			end)
			o.SelectionGained:Connect(function()
				near(self, item, true)
			end)
			o.SelectionLost:Connect(function()
				near(self, item, false)
			end)
			o.MouseButton1Down:Connect(function(x: number, y: number)
				item.at = Vector2.new(x, y)
				item.held = o.AbsolutePosition + o.AbsoluteSize / 2
				item.half = o.AbsoluteSize / item.push / 2 + Vector2.new(14, 14)
				down(self, item)
			end)
			o.InputBegan:Connect(function(i)
				if i.UserInputType == Enum.UserInputType.Touch then
					item.finger = i
				end
			end)
			-- a held button is smaller, so a finger on its rim would let go beside it and the press would be lost: what counts is the button as it was
			table.insert(self.links, UserInputService.InputEnded:Connect(function(i)
				if item.held and (i.UserInputType == Enum.UserInputType.MouseButton1 or i == item.finger) then
					local c, far = item.held, Vector2.new(i.Position.X, i.Position.Y)
					item.held = nil
					local still = (o.AbsolutePosition + o.AbsoluteSize / 2 - c).Magnitude < 14
					if still and math.abs(far.X - c.X) <= item.half.X and math.abs(far.Y - c.Y) <= item.half.Y then
						once()
					else
						near(self, item, false)
					end
				end
			end))
			item.click = function()
				if self.leaving then
					return
				end
				if item.busy then -- still cooling down
					self:no(n.act or n.n)
					return
				end
				pop(self, item, item.at)
				item.at = nil
				if n.toggle ~= nil then
					local v = item.value
					if v == nil then
						v = n.toggle
					end
					self:set(n.n, not v)
					say(self, n.n, not v, o)
				else
					say(self, n.act or n.n, n.n, o)
				end
			end
			o.Activated:Connect(function(i)
				local pointer = i and (i.UserInputType == Enum.UserInputType.MouseButton1 or i.UserInputType == Enum.UserInputType.Touch)
				if item.held or not pointer then -- a pointer that let go was heard above already
					item.held = nil
					once()
				end
			end)
		elseif n.slide then
			local b = make("TextButton", { Name = "Drag", BackgroundTransparency = 1, Text = "", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, 20, 1, 30), ZIndex = 80 }, o)
			local held: InputObject?
			local function at(x: number)
				local v = math.clamp((x - o.AbsolutePosition.X) / o.AbsoluteSize.X, 0, 1)
				self:set(n.n, v)
				for _, t in self.names[n.n .. "_number"] or {} do
					t.o.Text = tostring(math.round(v * 100))
				end
				say(self, n.n, v, o)
			end
			b.InputBegan:Connect(function(i)
				if i.UserInputType == Enum.UserInputType.MouseButton1 or i.UserInputType == Enum.UserInputType.Touch then
					held = i
					at(i.Position.X)
				end
			end)
			table.insert(self.links, UserInputService.InputChanged:Connect(function(i)
				if held and (i == held or i.UserInputType == Enum.UserInputType.MouseMovement) then
					at(i.Position.X)
				end
			end))
			table.insert(self.links, UserInputService.InputEnded:Connect(function(i)
				if held and (i == held or i.UserInputType == Enum.UserInputType.MouseButton1) then
					held = nil
				end
			end))
		end
	end
end

local function idles(self: any)
	if calm(self) then
		return
	end
	local L = {}
	for _, item in self.items do
		if item.n.idle and item.n.idle ~= "shine" then
			table.insert(L, { o = item.o, how = item.n.idle, item = item })
		elseif item.n.idle == "shine" then
			local face = item.o:FindFirstChild("Face") or item.o
			local f = make("Frame", { Name = "Shine", BorderSizePixel = 0, BackgroundColor3 = Color3.new(1, 1, 1), Size = UDim2.fromScale(1, 1), ZIndex = 2 }, face)
			local c = face:FindFirstChildOfClass("UICorner")
			if c then
				c:Clone().Parent = f
			end
			local g = make("UIGradient", { Rotation = 20, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.42, 1), NumberSequenceKeypoint.new(0.5, 0.55), NumberSequenceKeypoint.new(0.58, 1), NumberSequenceKeypoint.new(1, 1) }), Offset = Vector2.new(-1, 0) }, f)
			if item.n.p and not item.n.b then
				f:Destroy()
			else
				table.insert(L, { o = g, how = "shine" })
			end
		end
	end
	if #L == 0 then
		return
	end
	table.insert(self.links, RunService.RenderStepped:Connect(function()
		if not self.main.Enabled then
			return
		end
		local t = os.clock()
		for _, q in L do
			local o, i = q.o, q.item
			if q.how == "shine" then
				o.Offset = Vector2.new(math.min(1, (t % 3.4) / 1.1) * 2 - 1, 0)
			elseif q.how == "spin" then
				o.Rotation = t * 14 % 360
			elseif i.coming or self.leaving or i.shaking then
				continue -- it is on its way in or out
			elseif q.how == "pulse" then
				i.beat = 1 + 0.025 * (1 + math.sin(t * 4))
				rescale(self, i)
			else
				local y = if q.how == "float" then math.sin(t * 2.4) * 6 else -math.max(0, math.sin(t * 3.6)) ^ 2 * 9
				o.Position = (if i.scale then i.place else i.home) + UDim2.fromOffset(0, y * i.k)
			end
		end
	end))
end

function UiKit:_enter(item: any, wait: number)
	local m, o, how = self.ui.move, item.o, item.n.enter
	local style = EASE[m.ease] or Enum.EasingStyle.Quint
	local home = if item.scale then item.place else item.home
	item.later = os.clock() + wait + m.time
	local what, goal: any = o, nil
	if how == "pop" or how == "step" then
		what = scaler(item)
		what.Scale = item.k * 0.4
		goal = { Scale = item.k }
	elseif how ~= "fade" then
		o.Position = home + (if how == "slide" then UDim2.fromOffset(-140, 0) elseif how == "drop" then UDim2.fromOffset(0, -120) else UDim2.fromOffset(0, 90))
		goal = { Position = home }
	end
	if goal then
		local mine = {}
		item.coming = mine
		task.delay(wait, function()
			if item.coming == mine then
				tween(what, m.time, style, goal)
				task.wait(m.time)
				if item.coming == mine then
					item.coming = nil
				end
			end
		end)
	end
end
function UiKit:open()
	self.leaving = nil
	for _, w in self.going or {} do -- called while it was still closing
		w:Cancel()
	end
	for _, item in self.items do
		item.coming = nil
	end
	self.main.Enabled, self.back.Enabled = true, true
	self:layout()
	self:_whole()
	local m = self.ui.move
	for _, item in self.items do
		local n, o = item.n, item.o
		if n.back then
			local a = item.clear
			o.BackgroundTransparency = 1
			tween(o, m.time, Enum.EasingStyle.Quad, { BackgroundTransparency = a })
		elseif n.enter and not calm(self) then
			self:_enter(item, n.wait or 0)
		end
		if n.type then
			o.MaxVisibleGraphemes = 0
			tween(o, #n.s / 45, Enum.EasingStyle.Linear, { MaxVisibleGraphemes = utf8.len(o.Text) or #o.Text })
		end
	end
	if UserInputService.PreferredInput == Enum.PreferredInput.Gamepad then
		for _, item in self.items do
			if item.n.main then
				GuiService.SelectedObject = item.o
				break
			end
		end
	end
end
-- everything back in its place, whatever was moving
function UiKit:_whole()
	for _, item in self.roots do
		local o = item.o
		if item.n.back then
			o.BackgroundTransparency = item.clear
			for _, i in o:GetChildren() do
				if i:IsA("ImageLabel") then
					i.ImageTransparency = 0
				end
			end
		else
			o.Position, item.scale.Scale = item.place, item.k
		end
	end
end
-- the pieces leave by the nearest edge, a window shrinks away. now = true: gone at once
function UiKit:close(now: boolean?)
	if GuiService.SelectedObject and GuiService.SelectedObject:IsDescendantOf(self.main) then
		GuiService.SelectedObject = nil
	end
	if not self.main.Enabled or self.leaving then
		return
	end
	local mine = {}
	self.leaving = mine
	for _, item in self.items do
		item.coming = nil
	end
	local function off()
		if self.leaving == mine then
			self.main.Enabled, self.back.Enabled = false, false
			self.leaving = nil
			if self.main.Parent then
				self:_whole()
			end
		end
	end
	if now or calm(self) then
		off()
		return
	end
	local time = 0.26
	self.going = {}
	local function go(...)
		if self.leaving == mine then
			table.insert(self.going, tween(...))
		end
	end
	for _, item in self.roots do
		local n, o = item.n, item.o
		if n.back then
			task.delay(0.1, go, o, time - 0.06, Enum.EasingStyle.Quad, { BackgroundTransparency = 1 })
			for _, i in o:GetChildren() do
				if i:IsA("ImageLabel") then
					task.delay(0.1, go, i, time - 0.06, Enum.EasingStyle.Quad, { ImageTransparency = 1 })
				end
			end
		else
			local a = AT[n.a]
			local x, y = if a[1] < 0.5 then -1 elseif a[1] > 0.5 then 1 else 0, if a[2] < 0.5 then -1 elseif a[2] > 0.5 then 1 else 0
			if n.window or (x == 0 and y == 0) then
				go(item.scale, time, Enum.EasingStyle.Back, { Scale = item.k * 0.05 }, Enum.EasingDirection.In)
			elseif x ~= 0 then
				go(o, time, Enum.EasingStyle.Quint, { Position = item.place + UDim2.fromOffset(x * (n.w + 160) * item.k, 0) }, Enum.EasingDirection.In)
			else
				go(o, time, Enum.EasingStyle.Quint, { Position = item.place + UDim2.fromOffset(0, y * (n.h + 160) * item.k) }, Enum.EasingDirection.In)
			end
		end
	end
	task.delay(time + 0.02, off)
end
function UiKit:keys(on: boolean)
	if self.context then
		self.context:Destroy()
		self.context = nil
	end
	if not on then
		return
	end
	local context = make("InputContext", { Name = self.ui.name .. "Keys" }, self.main)
	self.context = context
	local function owner(o: any): any
		for _, item in self.items do
			if item.o == o and item.click then
				return item
			end
		end
		return if o.Parent and o.Parent ~= self.main then owner(o.Parent) else nil
	end
	for _, item in self.items do
		local key = item.n.keycap
		local code = key and (KEYS[key] or key)
		local to = key and owner(item.o)
		if to and pcall(function()
			return (Enum.KeyCode :: any)[code]
		end) then
			local action = make("InputAction", { Name = to.o.Name, Type = Enum.InputActionType.Bool }, context)
			make("InputBinding", { KeyCode = (Enum.KeyCode :: any)[code] }, action)
			action.Pressed:Connect(function()
				if self.main.Enabled then
					down(self, to)
					to.click()
				end
			end)
		end
	end
end
function UiKit:destroy()
	for _, c in self.links do
		c:Disconnect()
	end
	if self.clock then
		self.clock:Disconnect()
	end
	self.back:Destroy()
	self.main:Destroy()
end

-- options: ids (uploaded pictures), touch (true/false to look at one kind of screen), order (DisplayOrder), still (no life, for a look in Edit mode), motion (true: all animations, also when the system of the player asks for less)
function UiKit.build(ui: any, parent: Instance, options: any?): any
	local opt = options or {}
	local self: any = setmetatable({ ui = ui, motion = opt.motion, ids = opt.ids, touch = opt.touch, items = {}, of = {}, names = {}, roots = {}, heard = {}, links = {}, bits = {}, moving = {} }, UiKit)
	local order = opt.order or (if ui.hud then 1 else 10)
	-- two ScreenGuis straight under PlayerGui, no folder round them: when a character dies, Roblox empties PlayerGui and keeps only ScreenGuis with ResetOnSpawn = false
	self.back = make("ScreenGui", { Name = ui.name .. "_back", ResetOnSpawn = false, IgnoreGuiInset = true, ScreenInsets = Enum.ScreenInsets.None, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, DisplayOrder = order })
	self.main = make("ScreenGui", { Name = ui.name, ResetOnSpawn = false, ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, DisplayOrder = order + 1 })
	for i, n in ui.nodes do
		local o = build(self, n, if n.back then self.back else self.main, i)
		local item = self.items[#self.items]
		for _, q in self.items do
			if q.o == o then
				item = q
			end
		end
		table.insert(self.roots, item)
		item.clear = o.BackgroundTransparency
		if n.back then
			o.AnchorPoint, o.Position = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5)
			o.Size = if n.w < 3000 then UDim2.new(0, 0, 1, 80) else UDim2.new(1, 80, 1, 80)
			if n.cover then
				o.Size = UDim2.fromScale(1, 1)
			elseif n.w < 3000 then
				o.AnchorPoint, o.Position, o.Size = Vector2.new(0, 0.5), UDim2.fromScale(0, 0.5), UDim2.new(0.95, 0, 1, 80)
			end
		else
			item.scale = make("UIScale", { Name = "Fit" }, o)
			item.k, item.place = 1, o.Position
		end
	end
	for _, item in self.items do
		if item.n.knob then
			item.o:SetAttribute("knob", true)
		end
	end
	self.back.Parent = parent
	self.main.Parent = parent
	self:layout()
	if not opt.still then
		buttons(self)
		idles(self)
		table.insert(self.links, self.main:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
			self:layout()
		end))
		table.insert(self.links, UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(function()
			self:layout()
		end))
	end
	return self
end
-- ------------------------------------------------------------------------------------------------ words made of pictures
-- local font = UiKit.font(bytes)                                    a .rbxfont of forge.py font
-- local w = UiKit.word(gui, "COMBO x12", font, { height = 90, at = UDim2.fromScale(0.5, 0.3), how = "slam" })
--       how: pop slam rise wave type shake none       w:set("COMBO x13") changes only what is new, and lets it jump       w:play("wave")       w:gone(0.3)
-- English letters, figures and signs. Arabic words are joined: draw them as one picture with forge.py word
function UiKit.font(bytes: any): any
	local b = if type(bytes) == "string" then buffer.fromstring(bytes) else bytes
	if buffer.readu32(b, 0) == 0xFD2FB528 then
		b = game:GetService("EncodingService"):DecompressBuffer(b, Enum.CompressionAlgorithm.Zstd)
	end
	local n = buffer.readu32(b, 0)
	local font = game:GetService("HttpService"):JSONDecode(buffer.readstring(b, 4, n))
	local px = buffer.create(font.w * font.h * 4)
	buffer.copy(px, 0, b, 4 + n, font.w * font.h * 4)
	local image = game:GetService("AssetService"):CreateEditableImage({ Size = Vector2.new(font.w, font.h) })
	image:WritePixelsBuffer(Vector2.zero, image.Size, px)
	font.content = keep(image)
	return font
end

local Word = {}
Word.__index = Word
local function set_letter(self: any, i: number, c: string, x: number): any
	local g = self.font.glyphs[c]
	local h = self.height
	local slot = self.slots[i]
	if not slot then
		local hold = make("Frame", { Name = "Letter" .. i, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5) }, self.frame)
		slot = { hold = hold, image = make("ImageLabel", { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ImageContent = self.font.content }, hold), scale = make("UIScale", {}, hold) }
		self.slots[i] = slot
	end
	local k = h / self.font.size
	slot.image.ImageRectOffset, slot.image.ImageRectSize = Vector2.new(g[1], g[2]), Vector2.new(g[3], g[4])
	slot.hold.Size = UDim2.fromOffset(g[3] * k, g[4] * k)
	slot.home = Vector2.new(x + g[5] * h + g[3] * k / 2, g[6] * h + g[4] * k / 2)
	slot.hold.ZIndex, slot.hold.Visible = i, true
	slot.char = c
	return slot
end
function Word:_spread()
	for _, s in self.slots do
		if s.hold.Visible then
			s.hold.Position = UDim2.fromOffset(s.home.X + self.pad, s.home.Y + self.pad)
		end
	end
end
function Word:set(words: string)
	words = tostring(words)
	if words == self.words then
		return
	end
	local h, x, n, fresh = self.height, 0, 0, {}
	for _, code in utf8.codes(if self.font.glyphs.a then words else words:upper():gsub("X(%d)", "x%1")) do
		local c = utf8.char(code)
		local g = self.font.glyphs[c] or self.font.glyphs[c:upper()]
		if g then
			n += 1
			local before = self.slots[n] and self.slots[n].hold.Visible and self.slots[n].char
			local slot = set_letter(self, n, if self.font.glyphs[c] then c else c:upper(), x)
			if self.words ~= "" and before ~= slot.char then
				table.insert(fresh, slot)
			end
			x += g[7] * h
		else
			x += self.font.space * h
		end
	end
	for i = n + 1, #self.slots do
		self.slots[i].hold.Visible = false
	end
	self.words = words
	self.frame.Size = UDim2.fromOffset(x + self.pad * 2, h + self.pad * 2)
	self:_spread()
	if not self.quiet then
		for _, s in fresh do -- only the figures that changed jump
			s.scale.Scale = 1.45
			tween(s.scale, 0.22, Enum.EasingStyle.Back, { Scale = 1 })
		end
	end
end
function Word:play(how: string?)
	if self.quiet or how == "none" then
		return
	end
	local n = 0
	for i, s in self.slots do
		if s.hold.Visible then
			n += 1
			local wait_, home = (n - 1) * 0.035, UDim2.fromOffset(s.home.X + self.pad, s.home.Y + self.pad)
			local h = self.height
			if how == "slam" then -- falls onto the screen from the front
				s.scale.Scale, s.image.ImageTransparency = 3.2, 1
				task.delay(wait_, function()
					tween(s.image, 0.08, Enum.EasingStyle.Linear, { ImageTransparency = 0 })
					tween(s.scale, 0.16, Enum.EasingStyle.Quint, { Scale = 1 }, Enum.EasingDirection.In).Completed:Wait()
					s.scale.Scale = 0.86
					tween(s.scale, 0.18, Enum.EasingStyle.Back, { Scale = 1 })
				end)
			elseif how == "rise" then
				s.hold.Position, s.image.ImageTransparency = home + UDim2.fromOffset(0, h * 0.7), 1
				task.delay(wait_, function()
					tween(s.image, 0.15, Enum.EasingStyle.Linear, { ImageTransparency = 0 })
					tween(s.hold, 0.34, Enum.EasingStyle.Back, { Position = home })
				end)
			elseif how == "wave" then
				task.delay(wait_ * 1.4, function()
					tween(s.hold, 0.14, Enum.EasingStyle.Sine, { Position = home - UDim2.fromOffset(0, h * 0.20) }).Completed:Wait()
					tween(s.hold, 0.36, Enum.EasingStyle.Bounce, { Position = home })
				end)
			elseif how == "type" then
				s.image.ImageTransparency = 1
				task.delay(wait_ * 1.6, function()
					s.image.ImageTransparency = 0
					s.scale.Scale = 1.25
					tween(s.scale, 0.12, Enum.EasingStyle.Quad, { Scale = 1 })
				end)
			elseif how == "shake" then
				task.spawn(function()
					for q = 1, 7 do
						s.hold.Position = home + UDim2.fromOffset((math.random() - 0.5) * h * 0.16 * (1 - q / 8), (math.random() - 0.5) * h * 0.16 * (1 - q / 8))
						task.wait(0.03)
					end
					s.hold.Position = home
				end)
			else -- pop
				s.scale.Scale = 0
				s.hold.Rotation = (if i % 2 == 0 then 18 else -18)
				task.delay(wait_, function()
					tween(s.scale, 0.30, Enum.EasingStyle.Back, { Scale = 1 })
					tween(s.hold, 0.34, Enum.EasingStyle.Back, { Rotation = 0 })
				end)
			end
		end
	end
end
function Word:gone(time: number?)
	local t = time or 0.25
	for _, s in self.slots do
		if s.hold.Visible then
			tween(s.image, t, Enum.EasingStyle.Quad, { ImageTransparency = 1 })
			if not self.quiet then
				tween(s.scale, t, Enum.EasingStyle.Back, { Scale = 0.6 }, Enum.EasingDirection.In)
			end
		end
	end
	task.delay(t + 0.05, function()
		self.frame:Destroy()
	end)
end
function UiKit.word(parent: Instance, words: string, font: any, options: any?): any
	local o = options or {}
	local self: any = setmetatable({ font = font, height = o.height or 72, slots = {}, words = "", pad = (o.height or 72) * 0.35 }, Word)
	self.quiet = game:GetService("GuiService").ReducedMotionEnabled and not o.motion
	self.frame = make("Frame", { Name = "Word", BackgroundTransparency = 1, AnchorPoint = o.anchor or Vector2.new(0.5, 0.5), Position = o.at or UDim2.fromScale(0.5, 0.5), Rotation = o.turn or 0, ZIndex = o.z or 60 }, parent)
	self:set(words)
	self:play(o.how or "pop")
	return self
end

return UiKit
