--!strict
-- Gives a character a whole way of moving: idle, walk, run, sprint, crouch, jump, fall, land, climb, swim, sit, drive, rest on the ground, carry a Tool. The clips come from a Pack_<style>.luau of pack.py,
-- so NOTHING HAS TO BE UPLOADED, and it works in a published game. On top of the clips it adds what no clip can know:
--   he leans into turns and when he starts or stops, the knees take a landing by how hard it was, the hips turn when he walks sideways or backwards,
--   the steps fit the ground speed so that feet do not slide, the head looks where the player looks,
--   he sits ON a Seat of any height, not in it or above it, his feet find the floor, and in a VehicleSeat his hands are on the wheel.
--
--   -- LocalScript in StarterPlayerScripts (every client moves every character it sees, so nothing has to be sent)
--   local Locomotion = require(RS.Locomotion)
--   Locomotion.all(require(RS.Pack_ninja), { onStep = function(char, foot, speed) end, onLand = function(char, power) end, onJump = function(char) end })
--   Locomotion.start(npc, require(RS.Pack_zombie))                  -- one character; returns a handle
--   handle:style(require(RS.Pack_hurt), 0.4)                        -- changes the style, blended
--   handle.crouch = true        handle.look = Vector3 | BasePart    -- crouch; look at something
--   handle.rest = true                                              -- sits down on the ground until he walks
--   handle:stop()                                                   -- Roblox's own Animate takes over again
-- Attacks and emotes played with an Animator at priority Action or higher lie on top as usual.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Locomotion = {}

type Clip = { n: number, len: number, loop: boolean, speed: number, frames: { [string]: { CFrame } } }

-- ------------------------------------------------------------------------------------------------ reading a pack
local B64: { [number]: number } = {}
for i = 1, 64 do
	B64[string.byte("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", i)] = i - 1
end
local function bytes(s: string): buffer
	local b, at = buffer.create(#s // 4 * 3), 0
	for i = 1, #s, 4 do
		local a, c, d, e = string.byte(s, i, i + 3)
		local v = B64[a] * 262144 + B64[c] * 4096 + (B64[d] or 0) * 64 + (B64[e] or 0)
		buffer.writeu8(b, at, v // 65536)
		buffer.writeu8(b, at + 1, v // 256 % 256)
		buffer.writeu8(b, at + 2, v % 256)
		at += 3
	end
	return b
end
local read: { [any]: { [string]: Clip } } = {}
local function clips(pack: any, rig: string): { [string]: Clip }
	local from = pack[rig]
	assert(from, `the pack '{pack.name}' has no clips for {rig}`)
	if read[from] then
		return read[from]
	end
	local out: { [string]: Clip } = {}
	for name, c in from do
		local b, at, frames = bytes(c.data), 0, {}
		for j, part in c.joints do
			local list = table.create(c.n)
			for i = 1, c.n do
				local x, y, z, w = buffer.readi16(b, at) / 32000, buffer.readi16(b, at + 2) / 32000, buffer.readi16(b, at + 4) / 32000, buffer.readi16(b, at + 6) / 32000
				at += 8
				local px, py, pz = 0, 0, 0
				if c.pos[j] == 1 then
					px, py, pz = buffer.readi16(b, at) / 2000, buffer.readi16(b, at + 2) / 2000, buffer.readi16(b, at + 4) / 2000
					at += 6
				end
				list[i] = CFrame.new(px, py, pz, x, y, z, w)
			end
			frames[part] = list
		end
		out[name] = { n = c.n, len = c.len, loop = c.loop, speed = c.speed, frames = frames }
	end
	read[from] = out
	return out
end
local function at(c: Clip, part: string, t: number): CFrame? -- t 0..1
	local list = c.frames[part]
	if not list then
		return nil
	end
	local f = if c.loop then (t % 1) * c.n else math.clamp(t, 0, 1) * (c.n - 1)
	local i = math.floor(f)
	local a = list[i % c.n + 1]
	local b = if c.loop then list[(i + 1) % c.n + 1] else list[math.min(i + 2, c.n)]
	return a:Lerp(b, f - i)
end

-- a weight on a spring: soft, but it overshoots a little like a body does
local function spring(freq: number, damp: number)
	local s = { x = 0, v = 0 }
	function s.step(to: number, dt: number): number
		local w = freq * 2 * math.pi
		local n = math.max(1, math.ceil(dt * w / 0.5))
		for _ = 1, n do
			local h = dt / n
			s.v += (w * w * (to - s.x) - 2 * damp * w * s.v) * h
			s.x += s.v * h
		end
		return s.x
	end
	return s
end

-- ------------------------------------------------------------------------------------------------ one character
local Mover = {}
Mover.__index = Mover
local GAITS = { "walk", "run", "sprint" }

local function joints(character: Model): { [string]: any }
	local J = {}
	for _, d in character:GetDescendants() do
		if d:IsA("Motor6D") and d.Part0 and d.Part1 then
			J[d.Part1.Name] = { d = d, c0 = d.C0.Rotation }
		elseif d.ClassName == "AnimationConstraint" then -- the newer joints
			local a, b = (d :: any).Attachment0, (d :: any).Attachment1
			if a and b then
				J[b.Parent.Name] = { d = d, c0 = a.CFrame.Rotation }
			end
		end
	end
	return J
end

function Mover._gather(self: any)
	self.J = joints(self.character)
	self.root = if self.rig == "R6" then "Torso" else "LowerTorso"
	self.chest = if self.rig == "R6" then "Torso" else "UpperTorso"
end

function Mover.style(self: any, pack: any, time: number?)
	local new = clips(pack, self.rig)
	if self.C then
		self.old, self.change, self.changing = self.C, 0, math.max(time or 0.3, 0.01)
	end
	self.C, self.pack = new, pack
end

function Mover.stop(self: any)
	self.dead = true
	for _, l in self.links do
		l:Disconnect()
	end
	for _, j in self.J do
		if j.d.Parent then
			j.d.Transform = CFrame.identity
		end
	end
	if self.animate then
		self.animate.Enabled = true
	end
end

local AIR = { [Enum.HumanoidStateType.Freefall] = true, [Enum.HumanoidStateType.Jumping] = true, [Enum.HumanoidStateType.FallingDown] = true }
local OFF = { [Enum.HumanoidStateType.Dead] = true, [Enum.HumanoidStateType.Physics] = true, [Enum.HumanoidStateType.Ragdoll] = true, [Enum.HumanoidStateType.PlatformStanding] = true }

-- where the hips have to be so that the thighs lie on the seat, and how far the knees can bend before the feet are in the floor
function Mover._seat(self: any, seat: BasePart)
	local J = self.J
	local rj, leg = J[self.root], J[if self.rig == "R6" then "Right Leg" else "RightUpperLeg"]
	if not rj or not leg then
		return
	end
	local function ends(d: any): (CFrame, CFrame)
		if d:IsA("Motor6D") then
			return d.C0, d.C1
		end
		return d.Attachment0.CFrame, d.Attachment1.CFrame
	end
	local a0, a1 = ends(rj.d)
	local b0 = ends(leg.d)
	local thigh: BasePart = self.character:FindFirstChild(if self.rig == "R6" then "Right Leg" else "RightUpperLeg")
	local hip = seat.CFrame:ToObjectSpace(self.hrp.CFrame) * (a0 * a1:Inverse() * b0)
	self.sink = math.clamp(seat.Size.Y / 2 + thigh.Size.Z / 2 - hip.Y, -2, 2)
	self.knee = 0
	if self.rig == "R15" then
		local shin, foot = self.character:FindFirstChild("RightLowerLeg"), self.character:FindFirstChild("RightFoot")
		if shin and foot then
			local long = shin.Size.Y + foot.Size.Y * 0.8
			local front = seat.CFrame * CFrame.new(0, seat.Size.Y / 2, -seat.Size.Z / 2 - 0.6)
			local rule = RaycastParams.new()
			rule.FilterDescendantsInstances = { self.character, seat }
			local hit = workspace:Raycast(front.Position, Vector3.yAxis * -(long + 0.3), rule)
			if hit and hit.Distance + thigh.Size.Z / 2 < long then
				self.knee = math.pi / 2 - math.asin(math.clamp((hit.Distance + thigh.Size.Z / 2) / long, 0.1, 1))
			end
		end
	end
end

function Mover._step(self: any, dt: number)
	local hum: Humanoid, root: BasePart = self.humanoid, self.hrp
	if self.dead or not root.Parent or not hum.Parent then
		return
	end
	dt = math.clamp(dt, 1 / 500, 0.1)
	local C, W, o = self.C, self.W, self.o
	local state = hum:GetState()
	local vel = root.AssemblyLinearVelocity
	local frame = root.CFrame
	local mine = frame:VectorToObjectSpace(vel)
	local flat = Vector3.new(mine.X, 0, mine.Z)
	local speed = flat.Magnitude
	local off = OFF[state] == true
	local seated = state == Enum.HumanoidStateType.Seated and C.sit_idle ~= nil
	local climbing, swimming = state == Enum.HumanoidStateType.Climbing, state == Enum.HumanoidStateType.Swimming
	local air = AIR[state] == true and hum.FloorMaterial == Enum.Material.Air

	-- 1 what he does -> how much of every clip
	local want: { [string]: number } = {}
	local seat = if seated then hum.SeatPart else nil
	if seated then
		if seat ~= self.seat then
			self.seat, self.sat = seat, 0
			if seat then
				self:_seat(seat)
			end
		end
		self.sat += dt
		self.air = false
		if seat and seat:IsA("VehicleSeat") and C.drive then
			want.drive = 1
		elseif self.sat < C.sit.len then
			want.sit = 1
		else
			want.sit_idle = 1
		end
	elseif self.seat then
		self.seat = nil
		self.drop.v -= 4 -- pushes himself up
	end
	if speed > 1 or air or self.crouch then
		self.rest = false
	end
	if seated then
		-- nothing else moves him
	elseif self.rest and C.floor then
		want.floor = 1
	elseif air then
		if not self.air then
			self.air, self.airSince, self.leap = true, 0, vel.Y > 8
			if self.leap and o.onJump then
				task.spawn(o.onJump, self.character)
			end
		end
		self.airSince += dt
		self.fell = math.max(-vel.Y, 0)
		if self.leap and self.airSince < C.jump.len * 0.85 and vel.Y > -6 then
			want.jump = 1
		else
			want.fall = 1
		end
	else
		if self.air then
			self.air = false
			local hard = math.clamp((self.fell - 12) / 70, 0, 1)
			self.drop.v -= 3 + 15 * hard
			if hard > 0.32 and speed < 7 then
				self.landing = 0
			end
			if o.onLand and self.airSince > 0.12 then
				task.spawn(o.onLand, self.character, hard)
			end
		end
		if climbing then
			want.climb = 1
		elseif swimming then
			local s = math.clamp(vel.Magnitude / 8, 0, 1)
			want.swim, want.swim_idle = s, 1 - s
		else
			local a, b, c = o.walkAt or 7, o.runAt or 15, o.sprintAt or 24
			if speed < 0.6 then
				want.idle = 1
			elseif speed < a then
				local k = math.clamp(speed / (a * 0.55), 0, 1)
				want.walk, want.idle = k, 1 - k
			elseif speed < b then
				local k = (speed - a) / (b - a)
				want.run, want.walk = k, 1 - k
			else
				local k = math.clamp((speed - b) / (c - b), 0, 1)
				want.sprint, want.run = k, 1 - k
			end
			if self.crouch and C.crouch then
				want = { crouch = 1 }
			end
			if want.idle == 1 then -- now and then he looks round
				self.bored += dt
				if self.bored > self.next and C.idle_look then
					want = { idle_look = 1 }
					if self.bored > self.next + C.idle_look.len then
						self.bored, self.next = 0, 7 + math.random() * 9
					end
				end
			else
				self.bored = 0
			end
		end
	end
	if self.landing then
		self.landing += dt / C.land.len
		if self.landing >= 1 or speed > 7 or air then
			self.landing = nil
		else
			local k = 1 - math.clamp((self.landing - 0.55) / 0.45, 0, 1)
			for n, w in want do
				want[n] = w * (1 - k)
			end
			want.land = k
		end
	end
	local quick = 1 - math.exp(-dt * (if air or self.landing or (seated and self.sat < 0.3) then 22 elseif want.floor or W.floor and W.floor > 0.02 then 7 else 11))
	local total = 0
	for n in C do
		W[n] = (W[n] or 0) + ((want[n] or 0) - (W[n] or 0)) * quick
		if W[n] < 0.002 then
			W[n] = 0
		end
		total += W[n]
	end

	-- 2 the time in every clip. All gaits share one phase, turned by the ground, so that feet do not slide
	local ahead = if mine.Z > speed * 0.25 and speed > 0.6 then -1 else 1
	local cycle, sum = 0, 0
	for _, n in GAITS do
		local c = C[n]
		if c and W[n] > 0 then
			cycle += (if c.speed > 0 then c.speed else 14) * c.len * W[n]
			sum += W[n]
		end
	end
	if self.crouch and C.crouch then
		cycle, sum = math.max(C.crouch.speed, 4) * C.crouch.len, 1
	end
	if sum > 0.01 and not air and not climbing and not swimming then
		local before = self.phase
		local rate = math.clamp(speed / (cycle / sum), 0.25, 3.2)
		self.phase = (before + dt * rate * ahead) % 1
		if o.onStep and speed > 3 then
			if (before > 0.75 and self.phase < 0.25) or (before < 0.25 and self.phase > 0.75) then
				task.spawn(o.onStep, self.character, "R", speed)
			elseif (before < 0.5) ~= (self.phase < 0.5) then
				task.spawn(o.onStep, self.character, "L", speed)
			end
		end
	end
	self.clock += dt
	local function time(n: string, c: Clip): number
		if n == "walk" or n == "run" or n == "sprint" or n == "crouch" then
			return self.phase
		elseif n == "jump" then
			return math.clamp((self.airSince + 0.10) / c.len, 0, 1) -- he is already in the air: the crouch is left out
		elseif n == "land" then
			return self.landing or 1
		elseif n == "sit" then
			return math.clamp((self.sat or 0) / c.len, 0, 1)
		elseif n == "sit_idle" then
			return if self.sat then math.max(self.sat - C.sit.len, 0) / c.len else 0
		elseif n == "climb" then
			self.climbed += dt * math.clamp(vel.Y / 7, -1.6, 1.6) / c.len
			return self.climbed
		elseif n == "idle_look" then
			return math.max(self.bored - self.next, 0) / c.len
		elseif n == "swim" then
			return self.clock * math.clamp(vel.Magnitude / 12, 0.6, 1.5) / c.len
		end
		return self.clock / c.len
	end

	-- 3 the body on top of the clips
	local _, spin = frame:VectorToObjectSpace(root.AssemblyAngularVelocity).X, root.AssemblyAngularVelocity.Y
	local push = (flat - self.flat) / dt
	self.flat = flat
	local on = if air or off or climbing or swimming or seated then 0 else 1
	local k = o.lean or 1
	local roll = self.roll.step(math.clamp(spin * speed * 0.011, -0.26, 0.26) * on * k, dt)
	local pitch = self.pitch.step(math.clamp(push.Z * 0.0022, -0.20, 0.20) * on * k, dt)
	local drop = self.drop.step(0, dt)
	local side = 0
	if speed > 1 and on == 1 then -- sideways: hips and legs turn to the way he goes, chest and head stay
		side = math.clamp(math.atan2(-mine.X * ahead, -mine.Z * ahead), -0.9, 0.9)
	end
	local hips = self.hips.step(side, dt)
	local yaw, up = 0, 0
	local look = self.look
	if look or self.me then
		local d = if look then (if typeof(look) == "Vector3" then look else (look :: BasePart).Position) - (frame.Position + Vector3.yAxis * 1.5) else workspace.CurrentCamera.CFrame.LookVector
		local l = frame:VectorToObjectSpace(d).Unit
		local a = math.atan2(-l.X, -l.Z)
		if math.abs(a) < 2.1 then -- not backwards through his own neck
			yaw, up = math.clamp(a, -1.0, 1.0), math.clamp(math.asin(math.clamp(l.Y, -1, 1)), -0.5, 0.55)
		end
	end
	local how = (o.lookAt or 1) * (if off or swimming then 0 else 1)
	yaw, up = self.yaw.step(yaw * how, dt), self.up.step(up * how, dt)

	-- 4 is an attack or an emote playing?
	local act = 0
	local animator = self.animator
	if animator then
		for _, t in animator:GetPlayingAnimationTracks() do
			if t.Priority.Value >= 2 and t.Priority.Value < 1000 then
				act = math.max(act, t.WeightCurrent)
			end
		end
	end
	if off then
		act = 1
	end

	-- 5 write the joints
	if self.old then
		self.change += dt / self.changing
		if self.change >= 1 then
			self.old = nil
		end
	end
	local lower = self.lower.step(if seated then self.sink or 0 else 0, dt)
	local bent = self.bent.step(if seated then self.knee or 0 else 0, dt)
	local steer = self.steer.step(if seated and seat and seat:IsA("VehicleSeat") then seat.SteerFloat else 0, dt)
	local tool = self.character:FindFirstChildOfClass("Tool")
	local carry = self.carry.step(if tool and tool.RequiresHandle and C.hold and act < 0.5 and not climbing and not swimming then 1 else 0, dt)
	local times: { [string]: number } = {}
	for n, c in C do
		if W[n] > 0 then
			times[n] = time(n, c)
		end
	end
	for part, j in self.J do
		local pose, have = CFrame.identity, 0
		for n, t in times do
			local q = at(C[n], part, t)
			if q and self.old and self.old[n] then
				local b = at(self.old[n], part, t)
				q = if b then b:Lerp(q, self.change) else q
			end
			if q then
				have += W[n]
				pose = if have == W[n] then q else pose:Lerp(q, W[n] / have)
			end
		end
		if have > 0 then
			if carry > 0.01 and self.hand[part] then -- the arm that carries a Tool
				local q = at(C.hold, part, self.clock / C.hold.len)
				pose = if q then pose:Lerp(q, math.min(carry, 1)) else pose
			end
			local extra: CFrame? = nil
			if part == self.root then
				extra = CFrame.new(0, (if seated then 0 else math.clamp(drop, -1.1, 0.25)) + lower, 0) * CFrame.Angles(pitch, hips * (if self.rig == "R6" then 0.55 else 0.9), roll)
			elseif part == "UpperTorso" then
				extra = CFrame.Angles(math.clamp(up * 0.12, -0.1, 0.1), -hips * 0.7 + yaw * 0.22, 0)
			elseif bent > 0.01 and (part == "RightLowerLeg" or part == "LeftLowerLeg") then
				extra = CFrame.Angles(bent, 0, 0)
			elseif math.abs(steer) > 0.01 and self.wheel[part] then -- one hand goes up on the wheel, the other one down
				extra = CFrame.Angles(self.wheel[part] * steer * 0.42, 0, 0)
			elseif part == "Head" then
				extra = CFrame.Angles(up * 0.75 - pitch * 0.6, (yaw * (if self.rig == "R6" then 0.8 else 0.62)) - hips * (if self.rig == "R6" then 0.55 else 0.2), -roll * 0.6)
			end
			if extra then
				pose = CFrame.new(j.c0:VectorToObjectSpace(extra.Position)) * (j.c0:Inverse() * extra.Rotation * j.c0) * pose
			end
			local d = j.d
			if act > 0.01 then
				local theirs = d.Transform
				if theirs ~= j.last then -- the Animator has moved this joint in this frame
					pose = pose:Lerp(theirs, act)
				end
			end
			d.Transform = pose
			j.last = d.Transform
		end
	end
end

function Locomotion.start(character: Model, pack: any, options: any?): any
	local hum = character:WaitForChild("Humanoid", 10) :: Humanoid
	local root = character:WaitForChild("HumanoidRootPart", 10) :: BasePart
	assert(hum and root, character.Name .. " has no Humanoid or HumanoidRootPart")
	local self: any = setmetatable({
		character = character, humanoid = hum, hrp = root, rig = hum.RigType.Name, o = options or {}, W = {}, links = {}, flat = Vector3.zero,
		phase = 0, clock = math.random() * 10, climbed = 0, bored = 0, next = 6 + math.random() * 6, airSince = 0, fell = 0, air = false, crouch = false,
		roll = spring(1.9, 0.62), pitch = spring(2.2, 0.55), drop = spring(2.6, 0.48), hips = spring(2.6, 0.9), yaw = spring(1.7, 0.95), up = spring(1.7, 0.95),
		lower = spring(3.2, 1), bent = spring(3, 1), steer = spring(2, 0.8), carry = spring(3, 1), rest = false,
		hand = { ["Right Arm"] = true, RightUpperArm = true, RightLowerArm = true, RightHand = true },
		wheel = { ["Right Arm"] = -1, RightUpperArm = -1, ["Left Arm"] = 1, LeftUpperArm = 1 },
		me = Players.LocalPlayer ~= nil and character == Players.LocalPlayer.Character,
	}, Mover)
	self:_gather()
	self:style(pack)
	self.W.idle = 1
	self.animator = hum:FindFirstChildOfClass("Animator")
	local animate = character:FindFirstChild("Animate")
	if animate and animate:IsA("LocalScript") and self.me then -- Roblox's own walk would lie underneath
		self.animate = animate
		animate.Enabled = false
		if self.animator then
			for _, t in self.animator:GetPlayingAnimationTracks() do
				t:Stop(0.1)
			end
		end
	end
	table.insert(self.links, character.DescendantAdded:Connect(function(d)
		if d:IsA("Motor6D") or d.ClassName == "AnimationConstraint" then
			task.defer(self._gather, self)
		end
	end))
	table.insert(self.links, RunService.PreSimulation:Connect(function(dt)
		local far = (workspace.CurrentCamera.CFrame.Position - root.Position).Magnitude
		self.wait = (self.wait or 0) + dt
		if far > 160 and self.wait < 0.066 and not self.me then -- far away: fifteen pictures a second are enough
			return
		end
		self:_step(self.wait)
		self.wait = 0
	end))
	table.insert(self.links, character.AncestryChanged:Connect(function(_, parent)
		if not parent and not self.dead then
			self.dead = true
			for _, l in self.links do
				l:Disconnect()
			end
		end
	end))
	return self
end

-- every player's character on this client, now and later. Returns a table: character -> handle
function Locomotion.all(pack: any, options: any?): { [Model]: any }
	local handles = {}
	local function add(p: Player)
		local function go(c: Model)
			handles[c] = Locomotion.start(c, pack, options)
		end
		p.CharacterAdded:Connect(go)
		if p.Character then
			task.spawn(go, p.Character)
		end
	end
	Players.PlayerAdded:Connect(add)
	for _, p in Players:GetPlayers() do
		add(p)
	end
	return handles
end

return Locomotion
