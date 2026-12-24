--!strict
-- What makes a good animation feel strong in the game: hit stop, camera shake, a push of the view, a trail behind the fist or blade,
-- and a camera that moves with a finisher. Put it in ReplicatedStorage, use it from a LocalScript.
--
--   local Juice = require(path.Juice)
--   local track = animator:LoadAnimation(anim)
--   Juice.hit(track, character, { power = 1 })          -- reacts to every marker "Hit" in the clip. power: 0.6 light, 1 normal, 1.6 heavy, 2 finisher
--   Juice.camera(track, character, shots)               -- shots from the spec field "camera", written by roanim.py make as <name>_Camera.luau
--   track:Play()
--
-- Only for the player who sees it. The server decides who was hit. Everything puts itself back when the track stops.

local RunService = game:GetService("RunService")

export type HitOptions = {
	power: number?, -- strength of everything together
	stop: number?, -- hit stop in seconds (default 0.055 * power)
	shake: number?, -- studs (default 0.22 * power)
	push: number?, -- degrees the view narrows for a moment (default 5 * power)
	trail: BasePart?, -- the part that draws the trail: the fist, the foot or the blade
	color: Color3?,
	onHit: ((marker: string?) -> ())?, -- sound, sparks, ask the server
}
export type Shot = { t: number, from: Vector3, at: Vector3, fov: number, cut: boolean? }

local Juice = {}

-- one small shake that dies out. Smooth noise, not random jumps, so it reads as force and not as a broken camera
function Juice.shake(size: number, seconds: number?)
	local life = seconds or 0.28
	local started, seed = os.clock(), math.random() * 100
	local name = "JuiceShake" .. tostring(seed)
	RunService:BindToRenderStep(name, Enum.RenderPriority.Camera.Value + 2, function()
		local age = os.clock() - started
		if age >= life then
			RunService:UnbindFromRenderStep(name)
			return
		end
		local camera = workspace.CurrentCamera
		if not camera then return end
		local k = size * (1 - age / life) ^ 2
		local x, y = math.noise(seed, age * 26) * 2, math.noise(seed + 9, age * 26) * 2
		camera.CFrame *= CFrame.new(x * k, y * k, 0) * CFrame.Angles(0, 0, math.rad(x * k * 3))
	end)
end

-- the view narrows at once and opens slowly again
local pushing = 0
function Juice.push(degrees: number, seconds: number?)
	local camera = workspace.CurrentCamera
	if not camera then return end
	pushing += 1
	local mine, life, started = pushing, seconds or 0.25, os.clock()
	local before = camera:GetAttribute("JuiceFov") or camera.FieldOfView
	camera:SetAttribute("JuiceFov", before)
	local link: RBXScriptConnection
	link = RunService.PreRender:Connect(function()
		local k = math.clamp((os.clock() - started) / life, 0, 1)
		if mine == pushing then camera.FieldOfView = before - degrees * (1 - k) ^ 3 end
		if k >= 1 or mine ~= pushing then
			link:Disconnect()
			if mine == pushing then
				camera.FieldOfView = before
				camera:SetAttribute("JuiceFov", nil)
			end
		end
	end)
end

local function trailOn(part: BasePart, color: Color3): Trail
	local s = part.Size
	local a, b = Instance.new("Attachment"), Instance.new("Attachment")
	-- along the longest side of the part: a blade draws a wide sheet, a fist a narrow one
	local long = if s.X >= s.Y and s.X >= s.Z then Vector3.xAxis elseif s.Y >= s.Z then Vector3.yAxis else Vector3.zAxis
	local half = math.max(s.X, s.Y, s.Z) / 2
	a.Position, b.Position = long * half, -long * half * 0.2
	local t = Instance.new("Trail")
	t.Attachment0, t.Attachment1 = a, b
	t.Lifetime, t.MinLength, t.LightEmission, t.FaceCamera = 0.13, 0.05, 0.6, true
	t.Color = ColorSequence.new(color)
	t.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(1, 1) })
	t.WidthScale = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(1, 0.2) })
	t.Enabled = false
	a.Parent, b.Parent, t.Parent = part, part, part
	return t
end

function Juice.hit(track: AnimationTrack, character: Model, options: HitOptions?): () -> ()
	local o: HitOptions = options or {}
	local power = o.power or 1
	local links: { RBXScriptConnection } = {}
	local made: { Instance } = {}
	local trail: Trail? = nil
	if o.trail then
		local t = trailOn(o.trail, o.color or Color3.new(1, 1, 1))
		trail = t
		table.insert(made, t)
		if t.Attachment0 and t.Attachment1 then
			table.insert(made, t.Attachment0)
			table.insert(made, t.Attachment1)
		end
		-- the trail lives only while the part is really fast
		local last: Vector3? = nil
		table.insert(links, RunService.PreRender:Connect(function(dt: number)
			local root = character.PrimaryPart
			if not root or not o.trail then return end
			local now = root.CFrame:PointToObjectSpace(o.trail.Position)
			if last and dt > 0 then t.Enabled = track.IsPlaying and (now - last).Magnitude / dt > 26 end
			last = now
		end))
	end
	local held = 0
	table.insert(links, track:GetMarkerReachedSignal("Hit"):Connect(function(value: string?)
		held += 1
		local mine, speed = held, if track.Speed > 0.05 then track.Speed else 1
		if o.onHit then o.onHit(value) end
		Juice.shake(o.shake or 0.22 * power, 0.2 + 0.1 * power)
		Juice.push(o.push or 5 * power)
		track:AdjustSpeed(0.02) -- not 0: a tiny creep keeps the pose alive
		task.delay(o.stop or 0.055 * power, function()
			if mine == held and track.IsPlaying then track:AdjustSpeed(speed) end
		end)
	end))
	local function clear()
		for _, link in links do link:Disconnect() end
		for _, thing in made do thing:Destroy() end
		table.clear(links)
		table.clear(made)
	end
	table.insert(links, track.Destroying:Connect(clear))
	return clear -- call it when the weapon is put away
end

local function between(a: number, b: number, k: number): number return a + (b - a) * k end

-- a camera that follows its own keys, measured from the character: from = where the camera stands, at = what it looks at
function Juice.camera(track: AnimationTrack, character: Model, shots: { Shot }): () -> ()
	local name = "JuiceCamera" .. tostring(math.random())
	local running, kind, fov = false, Enum.CameraType.Custom, 70
	local base = CFrame.identity
	local function stop()
		if not running then return end
		running = false
		RunService:UnbindFromRenderStep(name)
		local camera = workspace.CurrentCamera
		if camera then camera.CameraType, camera.FieldOfView = kind, fov end
	end
	local function start()
		local camera, root = workspace.CurrentCamera, character.PrimaryPart
		if running or not camera or not root or #shots == 0 then return end
		running, kind, fov = true, camera.CameraType, camera.FieldOfView
		local p = root.Position
		local look = root.CFrame.LookVector
		base = CFrame.lookAlong(Vector3.new(p.X, p.Y - 3, p.Z), Vector3.new(look.X, 0, look.Z)) -- on the floor under the character
		camera.CameraType = Enum.CameraType.Scriptable
		RunService:BindToRenderStep(name, Enum.RenderPriority.Camera.Value + 1, function()
			if not track.IsPlaying then stop() return end
			local t, i = track.TimePosition, 1
			while i < #shots and shots[i + 1].t <= t do i += 1 end
			local a, b = shots[i], shots[math.min(i + 1, #shots)]
			local k = if b.t > a.t and not b.cut then math.clamp((t - a.t) / (b.t - a.t), 0, 1) else 0
			k = k * k * (3 - 2 * k)
			camera.CFrame = CFrame.lookAt(base * a.from:Lerp(b.from, k), base * a.at:Lerp(b.at, k))
			camera.FieldOfView = between(a.fov, b.fov, k)
		end)
	end
	local begun = RunService.PreRender:Connect(function()
		if track.IsPlaying and not running then start() end
	end)
	return function()
		begun:Disconnect()
		stop()
	end
end

return Juice
