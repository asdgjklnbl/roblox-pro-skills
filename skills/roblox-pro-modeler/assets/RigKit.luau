--!strict
-- Life for models with a skeleton (bones.py): monsters that walk, bite, roar and die, and whole new bodies for the players.
-- Put the .rbxmesh bytes into the place first, so that the server and every player can read them:
--   ModelKit.store(ReplicatedStorage.Bodies, "wolf", bytes)          (in Edit mode; it is saved with the place)
-- SERVER script
--   local wolf = RigKit.npc(ReplicatedStorage.Bodies.wolf, { at = CFrame.new(0, 5, 0), health = 200, walk = 8 })   a Model with a Humanoid: MoveTo, TakeDamage … work
--   RigKit.play(wolf, "bite", function() … damage here … end)        any clip of the model; the function runs at the moment of the hit
--   RigKit.hunt(wolf, { sight = 60, damage = 15 })                   a simple mind: walks about, runs after players, attacks, dies
--   RigKit.wear(player.Character, ReplicatedStorage.Bodies.soldier)  the player becomes this body, R6 or R15; all his animations and tools go on working
--   RigKit.shed(player.Character)                                    his own body again
-- CLIENT script, once:  RigKit.start()                               moves every body on this screen (and gives it its shine)
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ModelKit = require(script.Parent:WaitForChild("ModelKit")) :: any
local RigKit = {}
local TAG = "RigKitBody"

local function vec(a: any): Vector3
	return Vector3.new(a[1], a[2], a[3])
end
local function turn(q: any): CFrame -- w x y z
	return CFrame.new(0, 0, 0, q[2], q[3], q[4], q[1])
end

-- ------------------------------------------------------------------ what the bytes say
local library: { [Instance]: any } = {}
local function book(folder: Instance): any
	if library[folder] then
		return library[folder]
	end
	local head, b, at = ModelKit.read(ModelKit.load(folder))
	local rig = head.rig
	assert(type(rig) == "table", folder.Name .. " has no skeleton: make it with m.bones(...) (bones.py)")
	local clips = {}
	for name, c in rig.clips do
		local rot, move = {}, table.create(c.n)
		for bone, from in c.rot do
			local list = table.create(c.n)
			for f = 0, c.n - 1 do
				local p = at + from + f * 8
				list[f + 1] = CFrame.new(0, 0, 0, buffer.readi16(b, p) / 32767, buffer.readi16(b, p + 2) / 32767, buffer.readi16(b, p + 4) / 32767, buffer.readi16(b, p + 6) / 32767)
			end
			rot[tonumber(bone) :: number] = list
		end
		for f = 0, c.n - 1 do
			local p = at + c.move + f * 12
			move[f + 1] = Vector3.new(buffer.readf32(b, p), buffer.readf32(b, p + 4), buffer.readf32(b, p + 8))
		end
		clips[name] = { n = c.n, fps = c.fps, loop = c.loop, speed = c.speed, hits = c.hits, rot = rot, move = move, length = (c.n - 1) / c.fps }
	end
	local low, high = Vector3.one * math.huge, -Vector3.one * math.huge
	for _, q in head.parts do
		low, high = low:Min(vec(q.center) - vec(q.size) / 2), high:Max(vec(q.center) + vec(q.size) / 2)
	end
	local index = {}
	for i, n in rig.names do
		index[n] = i
	end
	local o = { rig = rig, clips = clips, low = low, high = high, index = index, folder = folder, count = #rig.names }
	library[folder] = o
	return o
end
RigKit.book = book

-- which bones belong to the upper body: an attack while running leaves the legs alone
local function upper(k: any): { [number]: boolean }
	if k.upper then
		return k.upper
	end
	local set = {}
	for i, n in k.rig.names do
		local p = k.rig.parent[i]
		set[i] = (p > 0 and set[p]) or (p > 0 and k.rig.parent[p] == 0 and not string.find(n, "Leg") and not string.find(n, "Tail")) or false
	end
	k.upper = set
	return set
end

-- ------------------------------------------------------------------ server
local function skin(folder: Instance): Model
	local model = ModelKit.build(ModelKit.load(folder), { look = "plain" })
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide, d.CanTouch, d.CanQuery, d.Massless, d.Anchored = false, false, false, true, false
		end
	end
	return model
end

-- a creature that lives in the game. options: at, health, walk, run, name, parent, solid (size of the body that blocks and is hit)
function RigKit.npc(folder: Instance, options: any?): Model
	local o, k = options or {}, book(folder)
	local size = k.high - k.low
	local hips = vec(k.rig.at[1])
	local wide = math.min(size.X, size.Z)
	local solid: Vector3 = o.solid or Vector3.new(math.clamp(wide * 0.62, 1.2, hips.Y * 1.2), math.max(1, hips.Y * 0.9), math.clamp(math.min(size.Z, wide * 1.6) * 0.62, 1.2, hips.Y * 2))
	local model = Instance.new("Model")
	model.Name = o.name or folder.Name
	local root = Instance.new("Part")
	root.Name, root.Size, root.Transparency, root.CanCollide, root.TopSurface = "HumanoidRootPart", solid, 1, true, Enum.SurfaceType.Smooth
	root.CustomPhysicalProperties = PhysicalProperties.new(0.7, 0.3, 0)
	local middle = Vector3.new(0, math.max(hips.Y, solid.Y / 2 + 0.4), 0)
	root.CFrame, root.Parent = CFrame.new(middle), model
	model.PrimaryPart = root
	local body = skin(folder)
	body.Name = "Body"
	local main = body.PrimaryPart :: BasePart
	local weld = Instance.new("Weld")
	weld.Name, weld.Part0, weld.Part1, weld.C0 = "Body", root, main, root.CFrame:Inverse() * main.CFrame
	weld.Parent, body.Parent = main, model
	local human = Instance.new("Humanoid")
	human.RigType, human.HipHeight = Enum.HumanoidRigType.R15, middle.Y - solid.Y / 2
	human.RequiresNeck, human.BreakJointsOnDeath, human.AutomaticScalingEnabled = false, false, false
	human.MaxHealth = o.health or 100
	human.Health = human.MaxHealth
	human.WalkSpeed = o.walk or (k.clips.walk and math.max(4, k.clips.walk.speed)) or 8
	human.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
	human.Parent = model
	human:SetStateEnabled(Enum.HumanoidStateType.Climbing, false)
	model:SetAttribute("Run", o.run or (k.clips.run and k.clips.run.speed) or human.WalkSpeed * 2)
	local from = Instance.new("ObjectValue")
	from.Name, from.Value, from.Parent = "Book", folder, model
	model:PivotTo((o.at or CFrame.new()) * CFrame.new(0, middle.Y, 0))
	model.Parent = o.parent or workspace
	pcall(function()
		root:SetNetworkOwner(nil)
	end)
	CollectionService:AddTag(model, TAG)
	human.Died:Connect(function()
		root.Anchored = true
		RigKit.play(model, "die")
		task.delay(o.stay or 6, function()
			model:Destroy()
		end)
	end)
	local health = human.Health
	human.HealthChanged:Connect(function(now)
		if now < health - 0.5 and now > 0 then
			local clip = if health - now > human.MaxHealth * 0.25 and k.clips.stagger then "stagger" else "hit"
			if os.clock() - ((model:GetAttribute("Flinch") or 0) :: number) > 0.7 and not RigKit.busy(model) then
				model:SetAttribute("Flinch", os.clock())
				RigKit.play(model, clip)
			end
		end
		health = now
	end)
	return model
end

-- plays a clip once for everybody. hit(number) runs on the server at each hit moment. Returns how long the clip is
function RigKit.play(model: Model, name: string, hit: ((number) -> ())?, speed: number?): number
	local from = model:FindFirstChild("Book") :: ObjectValue?
	local k = from and from.Value and book(from.Value)
	local c = k and k.clips[name]
	if not c then
		return 0
	end
	local s = speed or 1
	local n = ((model:GetAttribute("ActNumber") or 0) :: number) + 1
	model:SetAttribute("ActNumber", n)
	model:SetAttribute("Act", string.format("%s|%d|%.3f|%.3f", name, n, s, workspace:GetServerTimeNow()))
	model:SetAttribute("Busy", os.clock() + c.length / s)
	if hit then
		for i, t in c.hits do
			task.delay(t / s, function()
				local human = model:FindFirstChildOfClass("Humanoid")
				if model.Parent and human and human.Health > 0 and model:GetAttribute("ActNumber") == n then
					hit(i)
				end
			end)
		end
	end
	return c.length / s
end
function RigKit.busy(model: Model): boolean
	return ((model:GetAttribute("Busy") or 0) :: number) > os.clock()
end

local function nearest(at: Vector3, reach: number): (Model?, number)
	local best, far = nil, reach
	for _, p in Players:GetPlayers() do
		local c = p.Character
		local r = c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
		local h = c and c:FindFirstChildOfClass("Humanoid")
		if r and h and h.Health > 0 and (r.Position - at).Magnitude < far then
			best, far = c, (r.Position - at).Magnitude
		end
	end
	return best, far
end

-- a simple mind. options: sight, reach, damage, rest (seconds between attacks), attacks = {"bite", "claw"}, home = radius of its walks, onHit(character)
function RigKit.hunt(model: Model, options: any?)
	local o = options or {}
	local human, root = model:FindFirstChildOfClass("Humanoid") :: Humanoid, model.PrimaryPart :: BasePart
	local k = book((model:FindFirstChild("Book") :: any).Value)
	local attacks = o.attacks or {}
	if #attacks == 0 then
		for _, n in { "bite", "claw", "slam", "punch", "stomp" } do
			if k.clips[n] then
				table.insert(attacks, n)
			end
		end
	end
	local home, walk, run = root.Position, human.WalkSpeed, (model:GetAttribute("Run") or 16) :: number
	local reach = o.reach or math.max(4, (k.high.Z - k.low.Z) / 2 + root.Size.Z / 2 + 1.5)
	local angry, wait = false, 0
	task.spawn(function()
		while model.Parent and human.Health > 0 do
			local prey, far = nearest(root.Position, o.sight or 50)
			if RigKit.busy(model) then
				human:Move(Vector3.zero)
			elseif prey then
				local at = (prey.PrimaryPart or prey:FindFirstChild("HumanoidRootPart")) :: BasePart
				if not angry then
					angry = true
					if k.clips.roar then
						human:Move(Vector3.zero)
						root.CFrame = CFrame.lookAt(root.Position, Vector3.new(at.Position.X, root.Position.Y, at.Position.Z))
						RigKit.play(model, "roar")
					end
				elseif far < reach then
					human:Move(Vector3.zero)
					local flat = Vector3.new(at.Position.X, root.Position.Y, at.Position.Z)
					if (flat - root.Position).Magnitude > 0.1 then
						root.CFrame = root.CFrame:Lerp(CFrame.lookAt(root.Position, flat), 0.5)
					end
					if os.clock() > wait and #attacks > 0 then
						local name = attacks[math.random(#attacks)]
						local t = RigKit.play(model, name, function()
							local ahead = root.CFrame:PointToObjectSpace(at.Position)
							if ahead.Magnitude < reach * 1.35 and ahead.Z < 1 then
								if o.onHit then
									o.onHit(prey)
								end
								local h = prey:FindFirstChildOfClass("Humanoid")
								if h then
									h:TakeDamage(o.damage or 10)
								end
							end
						end)
						wait = os.clock() + t + (o.rest or 0.5)
					end
				else
					human.WalkSpeed = run
					human:MoveTo(at.Position - (at.Position - root.Position).Unit * reach * 0.7)
				end
			else
				angry = false
				human.WalkSpeed = walk
				if math.random() < 0.05 then
					local a = math.random() * math.pi * 2
					human:MoveTo(home + Vector3.new(math.cos(a), 0, math.sin(a)) * math.random() * (o.home or 20))
				end
			end
			task.wait(0.12)
		end
	end)
end

-- the player's own body is hidden, not removed: hitboxes, tools, speed and animations stay as they are
local function hide(character: Model, body: Instance, on: boolean)
	for _, d in character:GetDescendants() do
		if d:IsDescendantOf(body) or d:FindFirstAncestorOfClass("Tool") then
			continue
		end
		if d:IsA("BasePart") and d.Name ~= "HumanoidRootPart" and (d.Parent == character or d:FindFirstAncestorOfClass("Accessory")) and d.Name ~= "Handle" or d:IsA("BasePart") and d:FindFirstAncestorOfClass("Accessory") then
			if on then
				d:SetAttribute("Was", d:GetAttribute("Was") or d.Transparency)
				d.Transparency = 1
			else
				d.Transparency = (d:GetAttribute("Was") or 0) :: number
			end
		elseif d:IsA("Decal") then
			if on then
				d:SetAttribute("Was", d:GetAttribute("Was") or d.Transparency)
				d.Transparency = 1
			else
				d.Transparency = (d:GetAttribute("Was") or 0) :: number
			end
		end
	end
end
local function ground(character: Model): number -- from the middle of the root down to the floor
	local human, root = character:FindFirstChildOfClass("Humanoid") :: Humanoid, character:FindFirstChild("HumanoidRootPart") :: BasePart
	return if human.RigType == Enum.HumanoidRigType.R6 then root.Size.Y / 2 + 2 * (root.Size.Y / 2) + human.HipHeight else root.Size.Y / 2 + human.HipHeight
end

function RigKit.wear(character: Model, folder: Instance): Model
	RigKit.shed(character)
	local k = book(folder)
	assert(k.rig.fit, folder.Name .. " does not stand like a person: only a body with the plan man can be worn")
	local root = character:WaitForChild("HumanoidRootPart") :: BasePart
	local body = skin(folder)
	body.Name = "WornBody"
	local main = body.PrimaryPart :: BasePart
	local weld = Instance.new("Weld")
	weld.Name, weld.Part0, weld.Part1 = "Body", root, main
	weld.C0 = CFrame.new(0, -ground(character), 0) * main.CFrame -- the model stands on its own zero
	weld.Parent = main
	local from = Instance.new("ObjectValue")
	from.Name, from.Value, from.Parent = "Book", folder, body
	main.CFrame = root.CFrame * weld.C0
	body.Parent = character
	hide(character, body, true)
	local late = character.DescendantAdded:Connect(function(d) -- hats and clothes that arrive later
		if d:IsA("BasePart") and not d:IsDescendantOf(body) then
			task.defer(hide, character, body, true)
		end
	end)
	body.Destroying:Once(function()
		late:Disconnect()
	end)
	CollectionService:AddTag(body, TAG)
	return body
end
function RigKit.shed(character: Model)
	local old = character:FindFirstChild("WornBody")
	if old then
		hide(character, old, false)
		old:Destroy()
	end
end

-- ------------------------------------------------------------------ client
local alive: { [Model]: any } = {}

local function collect(model: Instance, k: any): { { Bone } } -- per bone number: its copy in every part
	local out = {}
	for i = 1, k.count do
		out[i] = {}
	end
	for _, d in model:GetDescendants() do
		local i = d:IsA("Bone") and k.index[string.sub(d.Name, 5)]
		if i then
			table.insert(out[i], d)
		end
	end
	return out
end
local function polish(model: Instance, k: any)
	task.spawn(function()
		if k.shine == nil then
			k.shine = false
			local ok, set = pcall(ModelKit.surfaces, ModelKit.load(k.folder), 24 * 1048576)
			k.shine = ok and set or false
		end
		for _, p in model:GetDescendants() do
			local s = p:IsA("MeshPart") and k.shine and k.shine[p:GetAttribute("Look")]
			if s and not p:FindFirstChildOfClass("SurfaceAppearance") then
				s:Clone().Parent = p
			end
		end
	end)
end
local function apply(a: any, pose: { CFrame })
	for i, bones in a.bones do
		local t = pose[i]
		for _, bone in bones do
			bone.Transform = t
		end
	end
end
local function sample(k: any, c: any, t: number, out: { CFrame })
	local f = t * c.fps
	if c.loop then
		f %= (c.n - 1)
	else
		f = math.clamp(f, 0, c.n - 1)
	end
	local i = math.min(math.floor(f), c.n - 1)
	local j, x = math.min(i + 1, c.n - 1) + 1, f - i
	i += 1
	for b = 1, k.count do
		local r = c.rot[b]
		out[b] = if r then r[i]:Lerp(r[j], x) else CFrame.identity
	end
	out[1] = CFrame.new(c.move[i]:Lerp(c.move[j], x)) * out[1]
end

local function life(a: any, dt: number) -- a creature
	local k, root = a.k, a.root
	local v = root.AssemblyLinearVelocity
	local flat = Vector3.new(v.X, 0, v.Z).Magnitude
	a.pace = a.pace + (flat - a.pace) * math.min(1, dt * 10)
	local C, want = k.clips, "idle"
	local human = a.human
	local state = human and human:GetState()
	if a.model:GetAttribute("Fly") and C.fly then
		want = "fly"
	elseif state == Enum.HumanoidStateType.Freefall and math.abs(v.Y) > 12 and (C.fly or C.fall) then
		want = if C.fly then "fly" else "fall"
	elseif a.pace > 0.6 then
		want = if C.run and C.walk and a.pace > (C.walk.speed * 0.45 + C.run.speed * 0.55) * (if a.clip == "run" then 0.85 else 1) then "run" elseif C.walk then "walk" else "idle"
	end
	local moving = want == "walk" or want == "run"
	if want ~= a.clip then
		a.old, a.fade = table.clone(a.base), 0
		if not (moving and (a.clip == "walk" or a.clip == "run")) then
			a.t = 0
		else
			a.t = a.t / C[a.clip].length * C[want].length -- the same foot goes on
		end
		a.clip = want
	end
	local c = C[want] or C.idle
	a.t += dt * (if moving and c.speed > 0 then math.clamp(a.pace / c.speed, 0.5, 1.7) else 1)
	sample(k, c, a.t, a.base)
	a.fade = math.min(1, a.fade + dt / 0.22)
	if a.fade < 1 then
		local x = a.fade * a.fade * (3 - 2 * a.fade)
		for i = 1, k.count do
			a.base[i] = a.old[i]:Lerp(a.base[i], x)
		end
	end
	local act = a.model:GetAttribute("Act")
	if act ~= a.said then
		a.said = act
		local name, _, speed, at = string.match(tostring(act), "^(.-)|(%d+)|([%d%.]+)|([%d%.]+)$")
		local late = workspace:GetServerTimeNow() - (tonumber(at) or 0)
		if name and C[name] and late < C[name].length / (tonumber(speed) or 1) + (if name == "die" then 60 else 0) then
			a.act, a.speed, a.at = name, tonumber(speed) or 1, math.max(0, late) * (tonumber(speed) or 1)
			a.into = if a.act == "die" then 0 else math.min(late * 8, 0.6)
			a.before = table.clone(a.pose)
		end
	end
	local pose = a.pose
	table.move(a.base, 1, k.count, 1, pose)
	if a.act then
		local q = C[a.act]
		a.at += dt * a.speed
		local stay = a.act == "die"
		local x = math.min(1, a.at / a.speed / 0.09)
		if not stay then
			x *= math.clamp((q.length - a.at) / a.speed / 0.2, 0, 1)
		end
		x = x * x * (3 - 2 * x)
		sample(k, q, a.at, a.over)
		local top = if moving and not stay then upper(k) else nil
		for i = 1, k.count do
			if not top or top[i] then
				pose[i] = pose[i]:Lerp(a.over[i], x)
			end
		end
		if a.at >= q.length and not stay then
			a.act = nil
		end
	end
	apply(a, pose)
end

-- a worn body: reads the live avatar and lays the same pose on the bones, whatever animation made it
local SIDES = { "Right", "Left" }
local function between(a: CFrame, b: CFrame, x: number): CFrame
	return a:Lerp(b, x)
end
local function face(down: Vector3, front: Vector3): CFrame -- a turn whose -Y goes along down and whose -Z looks to front
	local y = -down.Unit
	local z = -(front - y * front:Dot(y))
	z = if z.Magnitude > 1e-4 then z.Unit else Vector3.zAxis
	return CFrame.fromMatrix(Vector3.zero, y:Cross(z), y, z)
end
local function limb(from: Vector3, to: Vector3, la: number, lb: number, bend: Vector3): (CFrame, CFrame) -- two bones from a joint to a point, folding towards bend
	local d = to - from
	local r = math.clamp(d.Magnitude, math.abs(la - lb) + 0.01, (la + lb) * 0.998)
	local way = if d.Magnitude > 1e-3 then d.Unit else -Vector3.yAxis
	local out = bend - way * bend:Dot(way)
	out = if out.Magnitude > 1e-3 then out.Unit else Vector3.zAxis
	local x = (la * la + r * r - lb * lb) / (2 * r)
	local knee = from + way * x + out * math.sqrt(math.max(0, la * la - x * x))
	return CFrame.fromMatrix(knee, Vector3.xAxis, Vector3.yAxis), CFrame.new(from + way * r)
end
local function worn(a: any, dt: number)
	local k, char, root = a.k, a.character, a.root
	local rig, I = k.rig, k.index
	local base = root.CFrame.Rotation:Inverse()
	local G: { [string]: CFrame } = {}
	local function world(name: string): CFrame?
		local p = char:FindFirstChild(name) :: BasePart?
		return if p then base * p.CFrame.Rotation else nil
	end
	local floor = a.floor
	local leg = k.leg / 2
	local low, sway = math.huge, Vector3.zero
	local r6 = a.r6
	if not r6 then
		local hip, chest, head = world("LowerTorso"), world("UpperTorso"), world("Head")
		if not hip or not chest or not head then
			return
		end
		G.Hips, G.Spine, G.Chest, G.Neck, G.Head = hip, between(hip, chest, 0.5), chest, between(chest, head, 0.5), head
		for _, s in SIDES do
			for _, n in { "UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot" } do
				local w = world(s .. n)
				if w then
					G[s .. n] = if k.turns[s .. n] then w * k.turns[s .. n] else w
				end
			end
			local foot = char:FindFirstChild(s .. "Foot") :: BasePart?
			if foot then
				local at = root.CFrame:ToObjectSpace(foot.CFrame)
				local h = foot.Size / 2
				for _, x in { -1, 1 } do
					for _, z in { -1, 1 } do
						low = math.min(low, (at * Vector3.new(h.X * x, -h.Y, h.Z * z)).Y + floor)
					end
				end
			end
		end
		local lt = char:FindFirstChild("LowerTorso") :: BasePart
		sway = root.CFrame:PointToObjectSpace(lt.Position)
		leg = k.leg / a.leg
	else
		local torso, head = char:FindFirstChild("Torso") :: BasePart?, char:FindFirstChild("Head") :: BasePart?
		if not torso or not head then
			return
		end
		local t = root.CFrame:ToObjectSpace(torso.CFrame)
		local chest, h = t.Rotation, base * head.CFrame.Rotation
		sway = t.Position
		G.Chest, G.Hips, G.Spine = chest, between(CFrame.identity, chest, 0.55), between(CFrame.identity, chest, 0.8)
		G.Neck, G.Head = between(chest, h, 0.5), h
		for _, s in SIDES do
			local sd = if s == "Right" then 1 else -1
			local arm, foot = char:FindFirstChild(s .. " Arm") :: BasePart?, char:FindFirstChild(s .. " Leg") :: BasePart?
			if arm then -- the block is where the forearm is: its lower end is the fist
				local at = t:ToObjectSpace(root.CFrame:ToObjectSpace(arm.CFrame))
				local shoulder = Vector3.new(sd * 1.5, 0.75, 0)
				local fist = at * Vector3.new(0, -arm.Size.Y / 2 + 0.15, 0)
				local reach = (fist - shoulder) / 1.75
				local la, lb = k.size[s .. "UpperArm"], k.size[s .. "LowerArm"]
				local top = at * Vector3.new(0, arm.Size.Y / 2 - 0.3, 0) - shoulder
				local want = reach * (la + lb)
				local hint = top - (if want.Magnitude > 0.01 then want.Unit * top:Dot(want.Unit) else Vector3.zero) + Vector3.new(sd * 0.12, -0.10, 0.45)
				local elbow, wrist = limb(Vector3.zero, want * 0.985, la, lb, hint)
				local front = at.Rotation.LookVector
				local up = face(elbow.Position, front)
				local fore = face(wrist.Position - elbow.Position, front)
				G[s .. "UpperArm"], G[s .. "LowerArm"] = chest * up * k.turns[s .. "UpperArm"], chest * fore * k.turns[s .. "LowerArm"]
				G[s .. "Hand"] = chest * fore * k.turns[s .. "Hand"]
			end
			if foot then -- the block has no knee: it bends while the leg comes forward, as a real one does
				local at = root.CFrame:ToObjectSpace(foot.CFrame)
				local hip = t * Vector3.new(sd * 0.5, -1, 0)
				local sole = at * Vector3.new(0, -foot.Size.Y / 2, 0)
				for _, z in { -1, 1 } do -- the lowest corner of the block touches the ground, not its middle
					low = math.min(low, (at * Vector3.new(0, -foot.Size.Y / 2, z * foot.Size.Z / 2)).Y + floor)
				end
				local d = (sole - hip) / 2
				local swing = math.atan2(-d.Z, -d.Y)
				local speed = (swing - (a.swing[s] or swing)) / math.max(dt, 1e-3)
				a.swing[s] = swing
				a.knee[s] = a.knee[s] + (math.clamp(speed * 0.10, 0, 0.42) - a.knee[s]) * math.min(1, dt * 16)
				local la, lb = k.size[s .. "UpperLeg"], k.size[s .. "LowerLeg"]
				local want = d * (la + lb) * (0.992 - a.knee[s] * 0.55)
				local front = at.Rotation.LookVector
				local knee, ankle = limb(Vector3.zero, want, la, lb, front)
				G[s .. "UpperLeg"] = face(knee.Position, front) * k.turns[s .. "UpperLeg"]
				G[s .. "LowerLeg"] = face(ankle.Position - knee.Position, front) * k.turns[s .. "LowerLeg"]
				local tilt = math.clamp(swing * 0.9, -0.7, 0.35) - a.knee[s] * 1.1
				G[s .. "Foot"] = CFrame.lookAlong(Vector3.zero, Vector3.new(front.X, 0, front.Z)).Rotation * CFrame.Angles(tilt, 0, 0)
			end
		end
	end
	for _, s in SIDES do
		if I[s .. "Toes"] and G[s .. "Foot"] then
			local f = G[s .. "Foot"]
			G[s .. "Toes"] = f * CFrame.Angles(math.clamp(math.asin(math.clamp(-f.LookVector.Y, -1, 1)), 0, 0.7), 0, 0)
		end
	end
	-- turns against the parent, and where the feet end up
	local pose, W, P = a.pose, a.W, a.P
	local grip = a.grip
	for i, n in rig.names do
		local up = rig.parent[i]
		local pw = if up > 0 then W[up] else CFrame.identity
		local g = G[n]
		if not g then
			local h = k.hand[n]
			g = pw * (if h then h[1]:Lerp(h[2], grip[string.sub(n, 1, 1)]) else CFrame.identity)
		end
		W[i] = g
		pose[i] = pw:Inverse() * g
		P[i] = if up > 0 then P[up] + pw * (k.at[i] - k.at[up]) else k.at[i]
	end
	local sole = math.huge
	for n, points in k.soles do
		local i = I[n]
		for _, p in points do
			sole = math.min(sole, (P[i] + W[i] * p).Y)
		end
	end
	local move = Vector3.new(sway.X * leg, (if low < math.huge then math.max(0, low) * leg else 0) - sole, sway.Z * leg)
	pose[1] = CFrame.new(move) * pose[1].Rotation
	apply(a, pose)
	-- what the avatar holds goes to the hand of the new body
	local seat = root.CFrame * CFrame.new(0, -floor, 0)
	for _, s in SIDES do
		local palm = char:FindFirstChild(if r6 then s .. " Arm" else s .. "Hand") :: BasePart?
		local i = I[s .. "Hand"]
		local held = false
		for _, j in if palm then palm:GetChildren() else {} do
			if (j:IsA("Weld") or j:IsA("Motor6D")) and (j.Name == "RightGrip" or j.Name == "Handle" or j.Name == "LeftGrip") and j.Part1 then
				held = true
				a.first[j] = a.first[j] or j.C0
				local hand = (P[i] + move) + W[i] * (k.tip[i] - k.at[i]) * 0.55
				local flat = if r6 then W[i] * k.turns[s .. "Hand"]:Inverse() else W[i] * k.turns[s .. "Hand"]:Inverse()
				local there = seat * (CFrame.new(hand) * flat) -- the middle of the closed fist, turned like the avatar's hand
				local lift = if r6 then CFrame.new(0, 1, 0) else CFrame.new(0, (palm :: BasePart).Size.Y * 0.4, 0)
				j.C0 = (palm :: BasePart).CFrame:ToObjectSpace(there) * lift * a.first[j]
			end
		end
		local key = string.sub(s, 1, 1)
		grip[key] = grip[key] + ((if held then 1 else 0) - grip[key]) * math.min(1, dt * 12)
	end
end

local function enter(model: Model)
	if alive[model] then
		return
	end
	local from = model:WaitForChild("Book", 10) :: ObjectValue?
	while from and not from.Value do
		task.wait(0.1)
	end
	if not from or not model.Parent then
		return
	end
	local k = book(from.Value :: Instance)
	local mine = model.Name == "WornBody"
	local a: any = { model = model, k = k, bones = collect(model, k), pose = {}, base = {}, over = {}, W = {}, P = {}, t = math.random() * 3, clip = "", fade = 1, pace = 0, worn = mine, swing = {}, knee = { Right = 0, Left = 0 }, grip = { R = 0, L = 0 }, first = {} }
	for i = 1, k.count do
		a.pose[i], a.base[i], a.over[i] = CFrame.identity, CFrame.identity, CFrame.identity
	end
	if mine then
		a.character = model.Parent
		a.root = a.character:WaitForChild("HumanoidRootPart")
		a.human = a.character:FindFirstChildOfClass("Humanoid")
		a.r6, a.floor = a.human.RigType == Enum.HumanoidRigType.R6, ground(a.character)
		if not k.turns then
			k.turns, k.hand, k.soles, k.at, k.tip, k.size = {}, {}, {}, {}, {}, {}
			for n, q in k.rig.fit.turn do
				k.turns[n] = turn(q)
			end
			for n, q in k.rig.fit.hand do
				k.hand[n] = { turn(q[1]), turn(q[2]) }
			end
			for n, q in k.rig.fit.soles do
				k.soles[n] = { vec(q[1]), vec(q[2]) }
			end
			for i, n in k.rig.names do
				k.at[i], k.tip[i] = vec(k.rig.at[i]), vec(k.rig.tip[i])
				k.size[n] = (k.tip[i] - k.at[i]).Magnitude
			end
			k.leg = k.at[k.index.RightUpperLeg].Y
		end
		local up, foot = a.character:FindFirstChild("RightUpperLeg"), a.character:FindFirstChild("RightFoot")
		a.leg = if a.r6 then 2 else math.max(1, a.floor - (a.root.Size.Y / 2) + 0.35)
		if up and foot then
			a.leg = math.max(1, up.Size.Y + a.character.RightLowerLeg.Size.Y * 0.75 + foot.Size.Y)
		end
	else
		a.root = model:WaitForChild("HumanoidRootPart")
		a.human = model:WaitForChild("Humanoid", 5)
	end
	alive[model] = a
	if #a.bones[1] == 0 then -- the bones are still on their way
		task.delay(0.5, function()
			a.bones = collect(model, k)
		end)
	end
	polish(model, k)
end

local started = false
function RigKit.start()
	if started then
		return
	end
	started = true
	CollectionService:GetInstanceAddedSignal(TAG):Connect(function(m)
		enter(m :: Model)
	end)
	CollectionService:GetInstanceRemovedSignal(TAG):Connect(function(m)
		alive[m :: Model] = nil
	end)
	for _, m in CollectionService:GetTagged(TAG) do
		task.spawn(enter, m)
	end
	RunService.PreRender:Connect(function(dt)
		local eye = (workspace.CurrentCamera :: Camera).CFrame.Position
		for model, a in alive do
			local far = (a.root.Position - eye).Magnitude
			a.skip = (a.skip or 0) + dt
			if far < 130 or (far < 400 and a.skip > 1 / 15) then -- far ones move in bigger steps
				local step = a.skip
				a.skip = 0
				if a.worn then
					worn(a, step)
				else
					life(a, step)
				end
			end
		end
	end)
end
-- one still pose, for pictures and for looking at a clip in Edit mode
function RigKit.pose(model: Instance, folder: Instance, clip: string, t: number)
	local k = book(folder)
	local pose = {}
	sample(k, k.clips[clip], t, pose)
	apply({ bones = collect(model, k) }, pose)
end

return RigKit
