-- tierpark: Hai, Mini-Schildkroete, Flamingo und grosse Eidechse.
-- Die Tiere kommen NICHT beim Weltstart und nicht per ABM in die Welt, sondern
-- nur ueber Spawn-Eier aus dem Inventar (rechtsklick auf den Boden).
-- Eigene Modelle/Texturen, eigene einfache KI - keine harte Abhaengigkeit von
-- der Mineclonia-Mobs-API.

local modname = core.get_current_modname()
local S = core.settings
local PI = math.pi
local rnd = math.random
local YAW_OFFSET = S:get_bool("tierpark_flip_direction", false) and PI or 0

local function range(t) return t[1] + (t[2] - t[1]) * rnd() end

-- ---------------------------------------------------------------- Arten
local SPECIES = {
	hai = {
		desc = "Hai",
		box = {-0.45, 0, -1.35, 0.45, 0.92, 1.35},
		scale = 1.0, hp = 14, speed = 1.7, gravity = 10, water = true,
		walk = {4, 9}, idle = {0.5, 2},
		depth = {1.2, 3.0},
		drops = {"mcl_mobitems:fish_raw", "mcl_fishing:fish_raw", "mcl_mobitems:cod"},
	},
	schildkroete = {
		desc = "Mini-Schildkroete",
		box = {-0.17, 0, -0.22, 0.17, 0.20, 0.22},
		scale = 0.62, hp = 4, speed = 0.45, gravity = 10, swim = true,
		walk = {3, 8}, idle = {3, 9},
		drops = {"mcl_core:sand", "mcl_ocean:seagrass"},
	},
	flamingo = {
		desc = "Flamingo",
		box = {-0.22, 0, -0.28, 0.22, 1.30, 0.28},
		scale = 1.0, hp = 6, speed = 0.7, gravity = 10, wader = true,
		walk = {2, 6}, idle = {3, 10},
		drops = {"mcl_mobitems:feather", "mcl_dye:pink"},
	},
	eidechse = {
		desc = "Grosse Eidechse",
		box = {-0.24, 0, -1.10, 0.24, 0.50, 1.10},
		scale = 1.0, hp = 8, speed = 1.5, gravity = 12, climb = 1.0,
		walk = {2, 6}, idle = {1.5, 5}, hop = 3.0,
		drops = {"mcl_mobitems:leather", "mcl_core:sand"},
	},
}
local ORDER = {"hai", "schildkroete", "flamingo", "eidechse"}

-- ---------------------------------------------------------------- Hilfsfunktionen
local function nodedef(pos)
	local n = core.get_node_or_nil(pos)
	return n and core.registered_nodes[n.name], n
end

local function is_water(pos)
	local _, n = nodedef(pos)
	return n ~= nil and core.get_item_group(n.name, "water") > 0
end

local function in_liquid(pos)
	local _, n = nodedef(pos)
	return n ~= nil and core.get_item_group(n.name, "liquid") > 0
end

local function walkable(pos)
	local def = nodedef(pos)
	return def ~= nil and def.walkable == true
end

local function surface_dist(pos)
	for d = 0, 10 do
		if not is_water({x = pos.x, y = pos.y + d, z = pos.z}) then return d end
	end
	return 10
end

local function ground_dist(pos, maxd)
	local p = vector.round(pos)
	for d = 0, maxd do
		if walkable({x = p.x, y = p.y - d, z = p.z}) then return d end
	end
	return maxd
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
	local scale = def.scale or 1

	core.register_entity(name, {
		initial_properties = {
			physical = true,
			collide_with_objects = false,
			collisionbox = def.box,
			selectionbox = def.box,
			visual = "mesh",
			mesh = modname .. "_" .. id .. ".obj",
			textures = {modname .. "_" .. id .. ".png"},
			visual_size = {x = scale, y = scale, z = scale},
			backface_culling = false,
			stepheight = def.climb or 0.6,
			hp_max = def.hp,
			makes_footstep_sound = false,
			pointable = true,
		},

		on_activate = function(self, staticdata)
			self.state = "idle"
			self.timer = range({0.2, 1.5})
			self.yaw = rnd() * 2 * PI
			self.flee = 0
			self.vy = 0
			self.depth_t = 0
			-- Schwerkraft immer aktiv; Wassertiere regeln ihre Tiefe ueber die
			-- Geschwindigkeit, die jeden Tick neu gesetzt wird.
			self.object:set_acceleration({x = 0, y = -g, z = 0})
			self.object:set_armor_groups({fleshy = 100})
			self.object:set_yaw(self.yaw + YAW_OFFSET)
		end,

		on_step = function(self, dtime, moveresult)
			local obj = self.object
			local pos = obj:get_pos()
			if not pos then return end
			local in_water = in_liquid({x = pos.x, y = pos.y + 0.3, z = pos.z})

			-- Zustandswechsel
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

			local on_ground, blocked = false, false
			if moveresult then
				on_ground = moveresult.touching_ground
				for _, c in ipairs(moveresult.collisions or {}) do
					if c.type == "node" and c.axis ~= "y" then blocked = true end
				end
			end

			local vel = obj:get_velocity() or {x = 0, y = 0, z = 0}
			local vy = vel.y
			local spd = 0

			if def.water then
				-- Hai: schwimmt nur im Wasser, auf dem Trockenen zappelt er
				if in_water then
					local sd = surface_dist(pos)
					local want = def.depth[1] + (def.depth[2] - def.depth[1]) * 0.5
					vy = (want - sd) * 0.8
					vy = math.max(-1.2, math.min(1.2, vy))
					if moving then spd = def.speed * ((self.flee > 0) and 2 or 1) end
					if blocked then
						self.yaw = self.yaw + PI * (0.6 + rnd() * 0.8)
						obj:set_yaw(self.yaw + YAW_OFFSET)
					end
				else
					vy = (on_ground and rnd() < 0.08) and 1.1 or vy
					spd = moving and 0.15 or 0
				end
			else
				if in_water then
					-- Landsaeuger im Wasser: treiben und planschen
					vy = 1.2
					spd = moving and (def.speed * 0.5) or 0
				else
					if blocked and moving then
						if on_ground and rnd() < 0.5 then
							vy = jump_v
						else
							self.yaw = self.yaw + PI * (0.6 + rnd() * 0.8)
							obj:set_yaw(self.yaw + YAW_OFFSET)
						end
					end
					if def.hop and moving and on_ground and vy <= 0.1 then vy = def.hop end
					if moving then spd = def.speed * ((self.flee > 0) and 2 or 1) end
				end
			end

			obj:set_velocity({x = -math.sin(self.yaw) * spd, y = vy, z = math.cos(self.yaw) * spd})
		end,

		on_punch = function(self, puncher, tflp, tool_caps, dir)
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

-- ---------------------------------------------------------------- Spawn-Eier
-- Die Eier sind normale Inventar-Items: rechtsklick auf den Boden setzt das
-- Tier dort ab und verbraucht das Ei (im Kreativmodus nicht).
local function spawn_animal(id, pos)
	local created = core.add_entity(pos, modname .. ":" .. id)
	return created ~= nil
end

local function place_animal(id, placer, pointed_thing)
	local def = SPECIES[id]
	if pointed_thing.type ~= "node" then return false, "Auf den Boden zielen." end
	local under = pointed_thing.under
	local above = pointed_thing.above
	local target = above
	local water_here = is_water({x = under.x, y = under.y, z = under.z})

	if def.water then
		if not (water_here or is_water(above)) then
			return false, "Der Hai braucht Wasser."
		end
		target = water_here and under or above
	end
	if walkable(target) then
		target = {x = target.x, y = target.y + 1, z = target.z}
	end
	if not spawn_animal(id, target) then
		return false, "Hier ist kein Platz."
	end
	return true
end

for _, id in ipairs(ORDER) do
	local def = SPECIES[id]
	local itemname = modname .. ":ei_" .. id
	core.register_craftitem(itemname, {
		description = def.desc .. "-Ei",
		_tt_help = "Rechtsklick auf den Boden: " .. def.desc .. " erscheint",
		inventory_image = modname .. "_ei_" .. id .. ".png",
		stack_max = 16,
		groups = {tierpark_egg = 1},
		on_place = function(itemstack, placer, pointed_thing)
			if not placer or not placer:is_player() then return itemstack end
			local ok, msg = place_animal(id, placer, pointed_thing)
			if not ok then
				core.chat_send_player(placer:get_player_name(), "[Tierpark] " .. msg)
				return itemstack
			end
			if not core.is_creative_enabled(placer:get_player_name()) then
				itemstack:take_item(1)
			end
			return itemstack
		end,
	})
end

-- Rezepte: Ei + arttypische Zutat (Schapeless, damit Reihenfolge egal ist)
local RECIPES = {
	ei_hai = {"mcl_throwing:egg", "mcl_ocean:prismarine_shard"},
	ei_schildkroete = {"mcl_throwing:egg", "mcl_ocean:seagrass"},
	ei_flamingo = {"mcl_throwing:egg", "mcl_dye:pink"},
	ei_eidechse = {"mcl_throwing:egg", "mcl_core:sand"},
}
for item, parts in pairs(RECIPES) do
	local out = modname .. ":" .. item
	if core.registered_items[out] then
		local all = true
		for _, p in ipairs(parts) do
			if not core.registered_items[p] then all = false end
		end
		if all then
			core.register_craft({type = "shapeless", output = out, recipe = parts})
		end
	end
end

-- ---------------------------------------------------------------- Befehl
core.register_chatcommand("tiere", {
	params = "[art] [anzahl] | clear",
	description = "Setzt Tiere aus (hai, schildkroete, flamingo, eidechse); '/tiere clear' entfernt sie",
	privs = {give = true},
	func = function(name, param)
		local player = core.get_player_by_name(name)
		if not player then return false, "Kein Spieler." end
		local ppos = player:get_pos()
		if param == "clear" then
			local n = 0
			for _, obj in ipairs(core.get_objects_inside_radius(ppos, 80)) do
				local ent = obj:get_luaentity()
				if ent and ent.name and ent.name:sub(1, #modname + 1) == modname .. ":" then
					obj:remove()
					n = n + 1
				end
			end
			return true, n .. " Tiere entfernt."
		end
		local art, num = param:match("^(%a+)%s*(%d*)$")
		local count = tonumber(num) or 1
		local ids = {}
		if art and art ~= "" then
			if not SPECIES[art] then
				return false, "Unbekannte Art. Arten: " .. table.concat(ORDER, ", ")
			end
			ids = {art}
		else
			ids = ORDER
		end
		local spawned = 0
		for _, id in ipairs(ids) do
			for _ = 1, count do
				local ok = false
				for _ = 1, 20 do
					local ang, dist = rnd() * 2 * PI, 2 + rnd() * 4
					local p = {
						x = ppos.x + math.cos(ang) * dist,
						y = ppos.y + 1,
						z = ppos.z + math.sin(ang) * dist,
					}
					if SPECIES[id].water then
						if is_water(p) then ok = spawn_animal(id, p) end
					else
						local d = nodedef(p)
						if d and not d.walkable and not in_liquid(p) then
							ok = spawn_animal(id, p)
						end
					end
					if ok then break end
				end
				if ok then spawned = spawned + 1 end
			end
		end
		if spawned == 0 then
			return false, "Kein Platz gefunden" .. (SPECIES[ids[1]].water and " (Hai braucht Wasser)." or ".")
		end
		return true, spawned .. " Tier(e) gesetzt."
	end,
})
