-- extrazoo: fuenf neue friedliche Tiere (eigene Modelle/Texturen, eigene einfache KI)
-- Keine harte Abhaengigkeit von Mineclonia-Mobs-API -> robust gegen Versionsaenderungen.

local modname = core.get_current_modname()
local S = core.settings
local PI = math.pi
local YAW_OFFSET = S:get_bool("extrazoo_flip_direction", false) and PI or 0
local rnd = math.random

local function range(t) return t[1] + (t[2] - t[1]) * rnd() end

-- ---------------------------------------------------------------- Tierdefinitionen
local SPECIES = {
	kristallhase = {
		desc = "Kristallhase", box = {-0.3, 0, -0.3, 0.3, 0.65, 0.3},
		speed = 2.0, hop = 3.6, hp = 6, gravity = 12, count = 3,
		walk = {2, 4}, idle = {1.5, 5},
		drops = {"mcl_mobitems:rabbit_hide", "mcl_mobitems:string"},
	},
	schildkroete = {
		desc = "Bernsteinschildkroete", box = {-0.42, 0, -0.42, 0.42, 0.5, 0.42},
		speed = 0.45, hp = 10, gravity = 10, count = 2,
		walk = {3, 7}, idle = {3, 8},
		drops = {"mcl_core:gold_nugget", "mcl_core:sand"},
	},
	leuchtfalter = {
		desc = "Leuchtfalter", box = {-0.15, 0, -0.15, 0.15, 0.25, 0.15},
		speed = 1.5, hp = 3, count = 3, fly = true, glow = 12, scale = 1.6,
		walk = {2, 5}, idle = {0.3, 1},
		drops = {"mcl_mobitems:glowstone_dust", "mcl_core:glowstone_dust", "mcl_dye:yellow"},
	},
	neonpinguin = {
		desc = "Neonpinguin", box = {-0.3, 0, -0.3, 0.3, 1.0, 0.3},
		speed = 1.1, hp = 8, gravity = 10, count = 2, glow = 3,
		walk = {2, 5}, idle = {2, 6},
		drops = {"mcl_mobitems:feather", "mcl_core:snowball"},
	},
	wolkenschaf = {
		desc = "Wolkenschaf", box = {-0.45, 0, -0.45, 0.45, 1.0, 0.45},
		speed = 0.9, hp = 8, gravity = 3.5, count = 2,
		walk = {2, 6}, idle = {2, 6},
		drops = {"mcl_wool:white", "mcl_wool:pink"},
	},
}
local ORDER = {"kristallhase", "schildkroete", "leuchtfalter", "neonpinguin", "wolkenschaf"}

-- ---------------------------------------------------------------- Hilfsfunktionen
local function nodedef(pos)
	local n = core.get_node_or_nil(pos)
	return n and core.registered_nodes[n.name], n
end

local function ground_dist(pos, maxd)
	local p = vector.round(pos)
	for d = 0, maxd do
		local def = nodedef({x = p.x, y = p.y - d, z = p.z})
		if def and def.walkable then return d end
	end
	return maxd
end

local function in_liquid(pos)
	local _, n = nodedef(pos)
	return n and core.get_item_group(n.name, "liquid") > 0
end

local function drop_first_existing(pos, list)
	for _, item in ipairs(list or {}) do
		if core.registered_items[item] then
			core.add_item(pos, item)
			return
		end
	end
end

-- ---------------------------------------------------------------- Entities
for id, def in pairs(SPECIES) do
	local name = modname .. ":" .. id
	def.name = name
	local g = def.gravity or 10
	local jump_v = math.sqrt(2 * g * 1.35)

	core.register_entity(name, {
		initial_properties = {
			physical = true,
			collide_with_objects = not def.fly,
			collisionbox = def.box,
			selectionbox = def.box,
			visual = "mesh",
			mesh = "extrazoo_" .. id .. ".obj",
			textures = {"extrazoo_" .. id .. ".png"},
			visual_size = {x = def.scale or 1, y = def.scale or 1, z = def.scale or 1},
			backface_culling = false,
			stepheight = def.fly and 0 or 0.6,
			glow = def.glow or 0,
			hp_max = def.hp,
			makes_footstep_sound = false,
		},

		on_activate = function(self, staticdata)
			self.state = "idle"
			self.timer = range({0.2, 2})
			self.yaw = rnd() * 2 * PI
			self.flee = 0
			self.vy = 0
			self.alt_t = 0
			self.object:set_acceleration({x = 0, y = def.fly and 0 or -g, z = 0})
			self.object:set_armor_groups({fleshy = 100})
			self.object:set_yaw(self.yaw + YAW_OFFSET)
		end,

		on_step = function(self, dtime, moveresult)
			local obj = self.object
			local pos = obj:get_pos()
			if not pos then return end

			-- Zustandswechsel: laufen <-> stehen
			self.timer = self.timer - dtime
			if self.flee > 0 then self.flee = self.flee - dtime end
			if self.timer <= 0 and self.flee <= 0 then
				if self.state == "idle" then
					self.state = "walk"
					self.timer = range(def.walk)
					self.yaw = rnd() * 2 * PI
					obj:set_yaw(self.yaw + YAW_OFFSET)
				else
					self.state = "idle"
					self.timer = range(def.idle)
				end
			end
			local moving = self.state == "walk" or self.flee > 0

			-- Kollisionen auswerten
			local on_ground, blocked = false, false
			if moveresult then
				on_ground = moveresult.touching_ground
				for _, c in ipairs(moveresult.collisions or {}) do
					if c.type == "node" and c.axis ~= "y" then blocked = true end
				end
			end

			local vel = obj:get_velocity() or {x = 0, y = 0, z = 0}
			local vy = vel.y

			if blocked and moving then
				if def.fly or rnd() < 0.5 then
					self.yaw = self.yaw + PI * (0.6 + rnd() * 0.8)
					obj:set_yaw(self.yaw + YAW_OFFSET)
				elseif on_ground then
					vy = jump_v
				end
			end

			-- Hoppeln (Hase)
			if def.hop and moving and on_ground and vy <= 0.1 then vy = def.hop end

			-- Fliegen: Flughoehe ueber dem Boden regeln
			if def.fly then
				self.alt_t = self.alt_t - dtime
				if self.alt_t <= 0 then
					self.alt_t = 0.8
					local d = ground_dist(pos, 12)
					if d < 2.5 then self.vy = 1.2
					elseif d > 6 then self.vy = -1.2
					elseif rnd() < 0.35 then self.vy = (rnd() - 0.5) * 1.6 end
				end
				vy = self.vy
			elseif in_liquid({x = pos.x, y = pos.y + 0.2, z = pos.z}) then
				vy = 1.6 -- an der Wasseroberflaeche treiben
			end

			local spd = 0
			if moving then spd = def.speed * ((self.flee > 0) and 2 or 1) end
			obj:set_velocity({x = -math.sin(self.yaw) * spd, y = vy, z = math.cos(self.yaw) * spd})
		end,

		on_punch = function(self, puncher, tflp, tool_caps, dir)
			-- Standardschaden bleibt erhalten (kein 'return true'); zusaetzlich: wegrennen
			if dir then
				self.yaw = math.atan2(-dir.x, dir.z)
				self.object:set_yaw(self.yaw + YAW_OFFSET)
			end
			self.state = "walk"
			self.flee = 3
		end,

		on_death = function(self, killer)
			local pos = self.object:get_pos()
			if pos then drop_first_existing(pos, def.drops) end
		end,
	})
end

-- ---------------------------------------------------------------- Spawnen
local function find_spawn_y(x, y, z)
	for yy = y + 12, y - 12, -1 do
		local def, n = nodedef({x = x, y = yy, z = z})
		if def and def.walkable
				and core.get_item_group(n.name, "leaves") == 0
				and core.get_item_group(n.name, "tree") == 0 then
			local a = nodedef({x = x, y = yy + 1, z = z})
			local b = nodedef({x = x, y = yy + 2, z = z})
			if a and b and not a.walkable and not b.walkable
					and a.liquidtype == "none" and b.liquidtype == "none" then
				return yy + 0.55
			end
			return nil -- Boden gefunden, aber nicht frei -> hier nicht spawnen
		end
	end
end

local function spawn_species(id, x, y, z)
	local sy = find_spawn_y(x, y, z)
	if not sy then return false end
	if SPECIES[id].fly then sy = sy + 2.5 end
	return core.add_entity({x = x, y = sy, z = z}, SPECIES[id].name) ~= nil
end

local function count_nearby(pos, radius)
	local counts = {}
	for _, obj in ipairs(core.get_objects_inside_radius(pos, radius)) do
		local ent = obj:get_luaentity()
		if ent and ent.name then counts[ent.name] = (counts[ent.name] or 0) + 1 end
	end
	return counts
end

local function populate(player, force)
	local ppos = vector.round(player:get_pos())
	local counts = force and {} or count_nearby(ppos, 48)
	local spawned = 0
	for _, id in ipairs(ORDER) do
		local def = SPECIES[id]
		local missing = def.count - (counts[def.name] or 0)
		local tries = 0
		while missing > 0 and tries < 40 do
			tries = tries + 1
			local ang, dist = rnd() * 2 * PI, 4 + rnd() * 10
			local x = math.floor(ppos.x + math.cos(ang) * dist)
			local z = math.floor(ppos.z + math.sin(ang) * dist)
			if spawn_species(id, x, ppos.y, z) then
				missing = missing - 1
				spawned = spawned + 1
			end
		end
	end
	return spawned
end

core.register_on_joinplayer(function(player)
	if not S:get_bool("extrazoo_spawn_on_join", true) then return end
	local pname = player:get_player_name()
	core.after(5, function()
		local p = core.get_player_by_name(pname)
		if not p then return end
		local n = populate(p, false)
		if n > 0 then
			core.chat_send_player(pname, "[Extra Zoo] " .. n .. " neue Tiere sind in deiner Naehe erschienen. Schau dich um!")
		end
	end)
end)

-- Langsames natuerliches Spawnen auf Grasbloecken
if S:get_bool("extrazoo_natural_spawn", true) then
	core.register_abm({
		label = "Extra Zoo natural spawn",
		nodenames = {"group:grass_block"},
		neighbors = {"air"},
		interval = 40,
		chance = 300,
		catch_up = false,
		action = function(pos)
			local total = 0
			for _, c in pairs(count_nearby(pos, 40)) do total = total + c end
			if total >= 8 then return end
			local id = ORDER[rnd(#ORDER)]
			spawn_species(id, pos.x, pos.y, pos.z)
		end,
	})
end

-- ---------------------------------------------------------------- Chat-Befehl
core.register_chatcommand("zoo", {
	params = "[clear]",
	description = "Spawnt je Tierart mehrere Tiere in deiner Naehe; '/zoo clear' entfernt alle Extra-Zoo-Tiere im Umkreis von 80 Bloecken",
	privs = {give = true},
	func = function(name, param)
		local player = core.get_player_by_name(name)
		if not player then return false, "Kein Spieler." end
		if param == "clear" then
			local n = 0
			for _, obj in ipairs(core.get_objects_inside_radius(player:get_pos(), 80)) do
				local ent = obj:get_luaentity()
				if ent and ent.name and ent.name:sub(1, #modname + 1) == modname .. ":" then
					obj:remove(); n = n + 1
				end
			end
			return true, n .. " Tiere entfernt."
		end
		return true, populate(player, true) .. " Tiere gespawnt."
	end,
})
