-- ReadModel: takes a model that already stands in Studio and writes it down as text, so that forge.py upgrade can look at it, judge it and build it better.
-- Edit mode:   local R = require(game.ReplicatedStorage.ReadModel)
--              R.send(workspace.MyHouse, "http://localhost:8791/")     -- while `forge.py serve folder` runs; or print(R.text(workspace.MyHouse)) for small ones
-- It only reads. Meshes are read where Roblox allows it (your own ones); others come as their box and are named in `closed`.
local AssetService, HttpService = game:GetService("AssetService"), game:GetService("HttpService")
local ReadModel = {}

local function r(v) return math.round(v * 1000) / 1000 end
local function mesh(p: MeshPart)
	local ok, em = pcall(function() return AssetService:CreateEditableMeshAsync(p.MeshContent) end)
	if not ok or not em then return nil end
	local at, V, F = {}, {}, {}
	local k = p.Size / p.MeshSize
	for i, id in em:GetVertices() do
		local q = em:GetPosition(id)
		at[id] = i - 1
		V[#V + 1], V[#V + 2], V[#V + 3] = r(q.X * k.X), r(q.Y * k.Y), r(q.Z * k.Z)
	end
	for _, f in em:GetFaces() do
		local a = em:GetFaceVertices(f)
		F[#F + 1], F[#F + 2], F[#F + 3] = at[a[1]], at[a[2]], at[a[3]]
	end
	em:Destroy()
	return { V = V, F = F }
end

function ReadModel.read(root: Instance)
	local list = root:IsA("BasePart") and { root } or {}
	for _, d in root:GetDescendants() do if d:IsA("BasePart") then table.insert(list, d) end end
	assert(#list > 0, root.Name .. " has no parts in it")
	local origin = root:IsA("PVInstance") and root:GetPivot() or list[1].CFrame
	local out, closed = {}, {}
	for i, p in list do
		local c = { origin:ToObjectSpace(p.CFrame):GetComponents() }
		for j, v in c do c[j] = r(v) end
		local kind = p.ClassName
		if p:IsA("Part") then kind = p.Shape.Name
		elseif p:IsA("WedgePart") then kind = "Wedge" elseif p:IsA("CornerWedgePart") then kind = "CornerWedge" end
		local sm = p:FindFirstChildWhichIsA("DataModelMesh")
		if sm and sm:IsA("SpecialMesh") and sm.MeshType == Enum.MeshType.Sphere then kind = "Ball" elseif sm and sm:IsA("CylinderMesh") then kind = "Cylinder" end
		local e = { name = p.Name, kind = kind, size = { r(p.Size.X), r(p.Size.Y), r(p.Size.Z) }, cf = c, color = p.Color:ToHex(), material = p.Material.Name, clear = r(p.Transparency), group = p.Parent ~= root and p.Parent.Name or nil, anchored = p.Anchored, collide = p.CanCollide }
		if p:IsA("MeshPart") then
			local m = mesh(p)
			if m then e.V, e.F = m.V, m.F else table.insert(closed, p.Name) end
		elseif p:IsA("PartOperation") then table.insert(closed, p.Name) end
		for _, l in p:GetChildren() do
			if l:IsA("Light") then e.light = { color = l.Color:ToHex(), bright = r(l.Brightness), reach = r((l :: any).Range or 16) } end
		end
		out[i] = e
		if i % 200 == 0 then task.wait() end
	end
	return { name = root.Name, parts = out, closed = closed }
end
function ReadModel.text(root: Instance) return HttpService:JSONEncode(ReadModel.read(root)) end
function ReadModel.send(root: Instance, url: string)
	local d = ReadModel.read(root)
	HttpService:PostAsync(url .. HttpService:UrlEncode(d.name:gsub("%W", "_")) .. ".studio.json", HttpService:JSONEncode(d))
	return ("%s: %d parts read%s"):format(d.name, #d.parts, #d.closed > 0 and (", only the boxes of " .. table.concat(d.closed, ", ", 1, math.min(8, #d.closed))) or "")
end
return ReadModel
