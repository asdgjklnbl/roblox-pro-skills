--!strict
-- Plays a combo that was made with `roanim.py remix a b c --split`: one clip per hit, every click plays the next one.
-- A click that comes early is remembered and used at the marker "Next", the end of the follow-through. No click: the clip walks back to guard by itself.
--
--   local Combo = require(path.Combo)
--   local combo = Combo.new(animator, { anim1, anim2, anim3 }, {
--       onHit = function(index: number, track: AnimationTrack) end,   -- the contact frame: hitstop, sound, ask the server to check the hit
--   })
--   combo:press()      -- call this from your own attack button
--   combo:cancel()     -- stunned, dead, weapon put away
--
-- Client side only: it shows the move. The server decides who was hit and how much it hurts.

export type Options = { onHit: ((number, AnimationTrack) -> ())?, onEnd: ((number) -> ())?, speed: number?, fade: number?, pause: number? }

local Combo = {}
Combo.__index = Combo

function Combo.new(animator: Animator, clips: { Animation }, options: Options?)
	local o: Options = options or {}
	local self = setmetatable({
		tracks = {} :: { AnimationTrack },
		links = {} :: { RBXScriptConnection },
		index = 0, open = false, waiting = false, readyAt = 0,
		onHit = o.onHit, onEnd = o.onEnd, speed = o.speed or 1, fade = o.fade or 0.06, pause = o.pause or 0.25,
	}, Combo)
	for i, clip in clips do
		local track = animator:LoadAnimation(clip)
		track.Priority = Enum.AnimationPriority.Action
		track.Looped = false
		table.insert(self.tracks, track)
		table.insert(self.links, track:GetMarkerReachedSignal("Hit"):Connect(function()
			if self.index == i and self.onHit then self.onHit(i, track) end
		end))
		table.insert(self.links, track:GetMarkerReachedSignal("Next"):Connect(function()
			if self.index ~= i then return end
			self.open = true
			if self.waiting then self:_play(i + 1) end
		end))
		table.insert(self.links, track.Stopped:Connect(function()
			if self.index ~= i then return end -- the next hit has already taken over
			self.index, self.open, self.waiting = 0, false, false
			self.readyAt = os.clock() + (if i == #self.tracks then self.pause else 0)
			if self.onEnd then self.onEnd(i) end
		end))
	end
	return self
end

function Combo._play(self: any, i: number)
	local before, track = self.tracks[self.index], self.tracks[i]
	self.index, self.open, self.waiting = i, false, false
	track:Play(self.fade, 1, self.speed)
	if before then before:Stop(self.fade) end
end

function Combo.press(self: any): boolean
	if self.index == 0 then
		if os.clock() < self.readyAt then return false end
		self:_play(1)
	elseif self.index >= #self.tracks then return false
	elseif self.open then self:_play(self.index + 1)
	else self.waiting = true end
	return true
end

function Combo.cancel(self: any)
	local track = self.tracks[self.index]
	self.index, self.open, self.waiting = 0, false, false
	if track then track:Stop(0.1) end
end

function Combo.destroy(self: any)
	self:cancel()
	for _, link in self.links do link:Disconnect() end
	for _, track in self.tracks do track:Destroy() end
	table.clear(self.links); table.clear(self.tracks)
end

return Combo
