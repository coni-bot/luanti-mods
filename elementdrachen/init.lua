-- elementdrachen: vier Drachen der Elemente (Feuer, Wasser, Erde, Luft)
-- Eigene Modelle/Texturen/Partikel, eigene einfache KI - keine harte Abhaengigkeit
-- von der Mineclonia-Mobs-API, damit Versionswechsel den Mod nicht kippen.

local modname = core.get_current_modname()
local S = core.settings
local PI = math.pi
local YAW_OFFSET = S:get_bool("elementdrachen_flip_direction", false) and PI or 0
local rnd = math.random
local burning = rawget(_G, "mcl_burning")

local function range(t) return t[1] + (t[2] - t[1]) * rnd() end

-- ---------------------------------------------------------------- Bodendaten
local function nodedef(pos)
	local n = core.get_node_or_nil(pos)
	return n and core.registered_nodes[n.name], n
end

local function group_at(pos, group)
	local def, n = nodedef(pos)
	return n ~= nil and core.get_item_group(n.name, group) > 0
end

local function is_water(pos) return group_at(pos, "water") end

local function in_liquid(pos)
	local _, n = nodedef(pos)
	return n ~= nil and core.get_item_group(n.name, "liquid") > 0
end

local function ground_dist(pos, maxd)
	local p = vector.round(pos)
	for d = 0, maxd do
		local def = nodedef({x = p.x, y = p.y - d, z = p.z})
		if def and def.walkable then return d end
	end
	return maxd
end

-- Abstand bis zur Wasseroberflaeche ueber der Position (0 = schon an Luft)
local function surface_dist(pos)
	for d = 0, 8 do
		if not is_water({x = pos.x, y = pos.y + d, z = pos.z}) then return d end
	end
	return 8
end

local function drop_first_existing(pos, list)
	for _, item in ipairs(list or {}) do
		if core.registered_items[item] then
			core.add_item(pos, item)
			return
		end
	end
end

local function free_above(x, y, z, need)
	for i = 1, need do
		local def = nodedef({x = x, y = y + i, z = z})
		if not def or def.walkable or (def.liquidtype and def.liquidtype ~= "none") then
			return false
		end
	end
	return true
end

-- ---------------------------------------------------------------- Ziele & Schaden
local function nearest_player(pos, radius)
	if not radius or radius <= 0 then return nil end
	local best, bestd
	for _, obj in ipairs(core.get_objects_inside_radius(pos, radius)) do
		if obj:is_player() and obj:get_hp() > 0 then
			local p = obj:get_pos()
			local d = p and vector.distance(pos, p)
			if d and (not bestd or d < bestd) then best, bestd = obj, d end
		end
	end
	return best, bestd
end

local function can_see(from, target, check)
	if not check then return true end
	local tpos = target:get_pos()
	if not tpos then return false end
	local eye = {x = from.x, y = from.y + 1.2, z = from.z}
	local tgt = {x = tpos.x, y = tpos.y + 0.9, z = tpos.z}
	if core.line_of_sight then
		local ok = core.line_of_sight(eye, tgt)
		return ok ~= false
	end
	return true
end

-- normierte waagerechte Richtung von 'from' nach 'to' (nie Nullvektor)
local function dir_to(from, to)
	local dx, dz = to.x - from.x, to.z - from.z
	local len = math.sqrt(dx * dx + dz * dz)
	if len < 0.001 then return {x = 0, y = 0, z = 1} end
	return {x = dx / len, y = 0, z = dz / len}
end

local function hurt(self, target, dmg, knock)
	if not target or target:get_hp() <= 0 then return end
	-- Standard-Punch: das Spiel wertet Ruestung und Tool-Caps aus
	target:punch(self.object, 1.0, {
		full_punch_interval = 1.0,
		damage_groups = {fleshy = dmg},
	})
	if knock then
		local tp = target:get_pos()
		local sp = self.object:get_pos()
		if tp and sp then
			local d = dir_to(sp, tp)
			pcall(target.add_velocity, target, {
				x = d.x * knock, y = knock * 0.6, z = d.z * knock,
			})
		end
	end
end

-- Blickrichtung von 'from' nach 'to' (Modelle schauen nach +z)
local function yaw_to(from, to)
	if not to then return nil end
	local dx, dz = to.x - from.x, to.z - from.z
	if math.abs(dx) + math.abs(dz) < 0.001 then return nil end
	return math.atan2(-dx, dz)
end

-- Blickrichtung weg von 'to'
local function yaw_from(from, to)
	if not to then return nil end
	local dx, dz = from.x - to.x, from.z - to.z
	if math.abs(dx) + math.abs(dz) < 0.001 then return nil end
	return math.atan2(-dx, dz)
end

local function shove(obj, vec)
	if not obj then return end
	if not pcall(obj.add_velocity, obj, vec) then
		pcall(obj.set_velocity, obj, vec)
	end
end

local function ignite(obj, secs)
	if burning and burning.set_on_fire and not S:get_bool("elementdrachen_peaceful", false) then
		pcall(burning.set_on_fire, obj, secs)
	end
end

-- ---------------------------------------------------------------- Partikel
local function burst(pos, texture, amount, spread, speed, size, life, glow, acc)
	return core.add_particlespawner({
		amount = amount, time = 0.4,
		minpos = {x = pos.x - spread, y = pos.y - spread, z = pos.z - spread},
		maxpos = {x = pos.x + spread, y = pos.y + spread, z = pos.z + spread},
		minvel = {x = -speed, y = -speed * 0.5, z = -speed},
		maxvel = {x = speed, y = speed, z = speed},
		minacc = acc or {x = 0, y = 0, z = 0},
		maxacc = acc or {x = 0, y = 0, z = 0},
		minexptime = life * 0.6, maxexptime = life,
		minsize = size * 0.6, maxsize = size,
		texture = texture, glow = glow or 0,
		collisiondetection = false,
	})
end

-- gerichteter Strahl aus dem Maul
local function stream(mouth, dir, texture, amount, speed, size, life, glow, acc)
	return core.add_particlespawner({
		amount = amount, time = 0.35,
		minpos = mouth, maxpos = mouth,
		minvel = {x = dir.x * speed * 0.8, y = dir.y * speed * 0.8 + 0.3, z = dir.z * speed * 0.8},
		maxvel = {x = dir.x * speed, y = dir.y * speed + 1.0, z = dir.z * speed},
		minacc = acc or {x = 0, y = 0, z = 0},
		maxacc = acc or {x = 0, y = 0, z = 0},
		minexptime = life * 0.6, maxexptime = life,
		minsize = size * 0.6, maxsize = size,
		texture = texture, glow = glow or 0,
		collisiondetection = false,
	})
end

local function ring(pos, radius, texture, amount, size, life, glow, up)
	local step = 12
	for i = 1, step do
		local a = i / step * 2 * PI
		local p = {x = pos.x + math.cos(a) * radius, y = pos.y + 0.2, z = pos.z + math.sin(a) * radius}
		core.add_particlespawner({
			amount = amount, time = 0.25,
			minpos = p, maxpos = p,
			minvel = {x = math.cos(a) * 2, y = up * 0.6, z = math.sin(a) * 2},
			maxvel = {x = math.cos(a) * 4, y = up, z = math.sin(a) * 4},
			minacc = {x = 0, y = -1, z = 0}, maxacc = {x = 0, y = -4, z = 0},
			minexptime = life * 0.6, maxexptime = life,
			minsize = size * 0.5, maxsize = size,
			texture = texture, glow = glow or 0,
			collisiondetection = false,
		})
	end
end

-- ---------------------------------------------------------------- Element-Faehigkeiten
local FX = {}

function FX.fire(self, target)
	local pos = self.object:get_pos()
	local tpos = target:get_pos()
	if not (pos and tpos) then return end
	local mouth = {x = pos.x, y = pos.y + ((self.def and self.def.mouth) or 1.2), z = pos.z}
	local aim = vector.direction(mouth, {x = tpos.x, y = tpos.y + 0.9, z = tpos.z})
	stream({x = mouth.x + aim.x * 0.9, y = mouth.y, z = mouth.z + aim.z * 0.9},
		aim, "elementdrachen_particle_fire.png", 18, 11, 7, 0.55, 13,
		{x = 0, y = 1, z = 0})
	burst({x = tpos.x, y = tpos.y + 0.9, z = tpos.z},
		"elementdrachen_particle_fire.png", 22, 0.5, 2.4, 8, 0.9, 13, {x = 0, y = 2.5, z = 0})
	ignite(target, 4)
	hurt(self, target, self.def.attack.dmg, 2.5)
end

function FX.water(self, target)
	local pos = self.object:get_pos()
	local tpos = target:get_pos()
	if not (pos and tpos) then return end
	local mouth = {x = pos.x, y = pos.y + ((self.def and self.def.mouth) or 1.2), z = pos.z}
	local aim = vector.direction(mouth, {x = tpos.x, y = tpos.y + 0.8, z = tpos.z})
	stream({x = mouth.x + aim.x * 0.9, y = mouth.y, z = mouth.z + aim.z * 0.9},
		aim, "elementdrachen_particle_water.png", 16, 9, 6, 0.6, 3,
		{x = 0, y = -4, z = 0})
	burst({x = tpos.x, y = tpos.y + 0.8, z = tpos.z},
		"elementdrachen_particle_water.png", 18, 0.6, 2.2, 6, 0.8, 3, {x = 0, y = -5, z = 0})
	-- Loeschwasser: offenes Feuer im Umkreis ersticken
	if core.find_nodes_in_area then
		local p = vector.round(tpos)
		local nodes = core.find_nodes_in_area(
			{x = p.x - 3, y = p.y - 2, z = p.z - 3},
			{x = p.x + 3, y = p.y + 2, z = p.z + 3},
			{"mcl_fire:fire"})
		for _, np in ipairs(nodes or {}) do
			local n = core.get_node_or_nil(np)
			if n and n.name == "mcl_fire:fire" then
				core.set_node(np, {name = "air"})
				burst(np, "elementdrachen_particle_wind.png", 6, 0.3, 1, 5, 0.8, 4, {x = 0, y = 1, z = 0})
			end
		end
	end
	if burning and burning.extinguish then pcall(burning.extinguish, target) end
	hurt(self, target, self.def.attack.dmg, 4)
end

function FX.earth(self, target)
	local pos = self.object:get_pos()
	if not pos then return end
	ring({x = pos.x, y = pos.y, z = pos.z}, 2.6,
		"elementdrachen_particle_dust.png", 5, 9, 1.1, 0, 2.5)
	burst({x = pos.x, y = pos.y + 0.3, z = pos.z},
		"elementdrachen_particle_dust.png", 20, 1.6, 2.4, 8, 1.2, 0, {x = 0, y = -1, z = 0})
	-- Druckwelle: alle Spieler im Umkreis werden getroffen und hochgeschleudert
	local dmg = self.def.attack.dmg
	for _, obj in ipairs(core.get_objects_inside_radius(pos, 4.5)) do
		if obj ~= self.object then
			if obj:is_player() and obj:get_hp() > 0 then
				hurt(self, obj, dmg)
				local d = dir_to(pos, obj:get_pos())
				shove(obj, {x = d.x * 5, y = 6, z = d.z * 5})
			end
		end
	end
end

function FX.air(self, target)
	local pos = self.object:get_pos()
	local tpos = target:get_pos()
	if not (pos and tpos) then return end
	ring({x = pos.x, y = pos.y + 0.6, z = pos.z}, 1.8,
		"elementdrachen_particle_wind.png", 6, 7, 1.0, 8, 3)
	burst({x = tpos.x, y = tpos.y + 1.0, z = tpos.z},
		"elementdrachen_particle_wind.png", 16, 0.8, 3, 7, 0.8, 8, {x = 0, y = 3, z = 0})
	local d = dir_to(pos, tpos)
	shove(target, {x = d.x * 7, y = 4.5, z = d.z * 7})
	self.flee = 4
end

-- ---------------------------------------------------------------- Drachen
local SPECIES = {
	feuer = {
		desc = "Feuerdrache",
		box = {-0.6, 0, -0.9, 0.6, 1.6, 1.0},
		hp = 40, speed = 2.4, gravity = 8, fly = true, hover = {3, 7},
		glow = 6, count = 1, mouth = 1.35,
		walk = {2, 6}, idle = {1.5, 4},
		attack = {effect = "fire", dmg = 5, range = 9, cooldown = 7, sense = 15, chase = true, sight = true},
		spawn_nodes = {"group:grass_block", "group:stone", "group:sand"},
		spawn_interval = 60, spawn_chance = 700,
		drops = {"mcl_core:coal_lump", "mcl_core:flint", "mcl_core:charcoal_lump"},
	},
	wasser = {
		desc = "Wasserdrache",
		box = {-0.6, 0, -1.5, 0.6, 1.35, 1.0},
		hp = 34, speed = 1.0, water_speed = 2.6, gravity = 10, swim = true,
		glow = 2, count = 2, mouth = 1.25,
		walk = {3, 7}, idle = {2, 6},
		attack = {effect = "water", dmg = 3, range = 10, cooldown = 6, sense = 12, retaliate = true},
		spawn_nodes = {"group:water"}, spawn_interval = 45, spawn_chance = 220,
		drops = {"mcl_ocean:prismarine_shard", "mcl_ocean:prismarine_crystals", "mcl_core:clay_lump"},
	},
	erde = {
		desc = "Erdrache",
		box = {-0.75, 0, -1.2, 0.75, 1.5, 1.1},
		hp = 60, speed = 1.0, gravity = 12, armor = 60, step = 1.0,
		glow = 0, count = 2, mouth = 1.1,
		walk = {3, 8}, idle = {2, 6},
		attack = {effect = "earth", dmg = 4, range = 4.5, cooldown = 8, sense = 7, retaliate = true, sight = true},
		spawn_nodes = {"group:stone", "group:dirt", "group:grass_block"},
		spawn_interval = 50, spawn_chance = 380,
		drops = {"mcl_core:iron_nugget", "mcl_core:clay_lump", "mcl_core:emerald"},
	},
	luft = {
		desc = "Luftdrache",
		box = {-0.45, 0, -0.9, 0.45, 1.1, 0.8},
		hp = 24, speed = 4.0, gravity = 5, fly = true, hover = {9, 16},
		glow = 3, count = 2, mouth = 1.1, spawn_hover = 14,
		walk = {2, 5}, idle = {1, 3},
		attack = {effect = "air", dmg = 0, range = 7, cooldown = 5, sense = 9, flee = true},
		spawn_nodes = {"group:grass_block", "group:stone"},
		spawn_interval = 55, spawn_chance = 520,
		drops = {"mcl_dye:white", "mcl_core:snowblock", "mcl_core:ice"},
	},
}
local ORDER = {"feuer", "wasser", "erde", "luft"}

local function register_dragon(id, def)
	local name = modname .. ":" .. id
	def.name = name
	def.id = id
	local g = def.gravity or 10
	local need = math.max(2, math.ceil((def.box[5] or 1) - (def.box[2] or 0)) + 1)

	core.register_entity(name, {
		initial_properties = {
			physical = true,
			collide_with_objects = not def.fly,
			collisionbox = def.box,
			selectionbox = def.box,
			visual = "mesh",
			mesh = "elementdrachen_" .. id .. ".obj",
			textures = {"elementdrachen_" .. id .. ".png"},
			visual_size = {x = 1, y = 1, z = 1},
			backface_culling = false,
			stepheight = def.step or 0.6,
			glow = def.glow or 0,
			hp_max = def.hp,
			makes_footstep_sound = false,
			pointable = true,
		},

		on_activate = function(self, staticdata)
			self.def = def
			self.state = "idle"
			self.timer = range({0.2, 2})
			self.yaw = rnd() * 2 * PI
			self.flee = 0
			self.vy = 0
			self.alt_t = 0
			self.sense_t = 0
			self.cd = range({0.5, 2})
			self.wet = false
			self.object:set_acceleration({x = 0, y = def.fly and 0 or -g, z = 0})
			self.object:set_armor_groups({fleshy = def.armor or 100})
			self.object:set_yaw(self.yaw + YAW_OFFSET)
			-- Feuer- und Wasserdrache brennen nicht
			if id == "feuer" or id == "wasser" then
				self.fire_resistant = true
				if burning and burning.extinguish then pcall(burning.extinguish, self.object) end
			end
		end,

		on_step = function(self, dtime, moveresult)
			local obj = self.object
			local pos = obj:get_pos()
			if not pos then return end
			local peaceful = S:get_bool("elementdrachen_peaceful", false)
			local atk = def.attack

			self.timer = self.timer - dtime
			self.cd = self.cd - dtime
			self.sense_t = self.sense_t - dtime
			self.alt_t = self.alt_t - dtime
			if self.flee > 0 then self.flee = self.flee - dtime end

			-- Zielerfassung (gedrosselt, damit nicht jeder Server-Tick sucht)
			if self.sense_t <= 0 and atk then
				self.sense_t = 0.7
				local t, d = nearest_player(pos, atk.sense)
				self.target, self.tdist = t, d
			end
			local target = self.target
			if target and (not target:get_pos() or target:get_hp() <= 0) then
				target, self.target = nil, nil
			end
			if target then
				self.tdist = vector.distance(pos, target:get_pos())
			end

			local mode = "wander"
			local spd = def.speed
			local desired_yaw

			if not peaceful and target and atk then
				if self.tdist <= atk.range and self.cd <= 0 and can_see(pos, target, atk.sight) then
					self.cd = atk.cooldown
					FX[atk.effect](self, target)
					if atk.flee then self.flee = math.max(self.flee or 0, 4) end
					mode = atk.flee and "flee" or (atk.chase and "hold" or "wander")
				elseif atk.chase and self.tdist < atk.sense then
					desired_yaw = yaw_to(pos, target:get_pos())
					mode = self.tdist > 3.5 and "chase" or "hold"
				elseif atk.flee and self.tdist < atk.sense then
					desired_yaw = yaw_from(pos, target:get_pos())
					mode = "flee"
				end
			end

			if self.flee > 0 and target then
				desired_yaw = yaw_from(pos, target:get_pos()) or desired_yaw
				mode = "flee"
			end

			if not atk or not target then
				-- normaler Wechsel zwischen stehen und umherlaufen
				if self.timer <= 0 then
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
				if self.state ~= "walk" then mode = "hold" end
			end

			if desired_yaw then
				self.yaw = desired_yaw
				obj:set_yaw(self.yaw + YAW_OFFSET)
			end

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

			if blocked and mode ~= "hold" then
				if def.fly or rnd() < 0.5 then
					self.yaw = self.yaw + PI * (0.6 + rnd() * 0.8)
					obj:set_yaw(self.yaw + YAW_OFFSET)
				elseif on_ground then
					vy = math.sqrt(2 * g * 1.35)
				end
			end

			-- Schwimmen: knapp unter der Wasseroberflaeche halten
			local wet = in_liquid({x = pos.x, y = pos.y + 0.4, z = pos.z})
			if def.swim then
				if wet ~= self.wet then
					self.wet = wet
					obj:set_acceleration({x = 0, y = wet and 0 or -g, z = 0})
				end
				if wet then
					spd = def.water_speed
					local sd = surface_dist({x = pos.x, y = pos.y + 0.4, z = pos.z})
					if sd < 1.2 then vy = -0.8
					elseif sd > 3.5 then vy = 1.2
					else vy = vy * 0.6 end
				end
			end

			-- Fliegen: Hoehe ueber dem Boden regeln
			if def.fly then
				if self.alt_t <= 0 then
					self.alt_t = 0.8
					local d = ground_dist(pos, 22)
					local lo, hi = def.hover[1], def.hover[2]
					if d < lo then self.vy = 1.6
					elseif d > hi then self.vy = -1.6
					elseif rnd() < 0.3 then self.vy = (rnd() - 0.5) * 1.4 end
				end
				vy = self.vy
			end

			local move = mode ~= "hold"
			if mode == "flee" then spd = spd * 1.5 end
			if mode == "chase" then spd = spd * 1.1 end
			local set_speed = move and spd or 0
			obj:set_velocity({
				x = -math.sin(self.yaw) * set_speed,
				y = vy,
				z = math.cos(self.yaw) * set_speed,
			})
		end,

		on_punch = function(self, puncher, tflp, caps, dir)
			-- kein 'return true': der Standard-Schaden des Spiels bleibt aktiv
			if dir then
				self.yaw = math.atan2(-dir.x, dir.z)
				self.object:set_yaw(self.yaw + YAW_OFFSET)
			end
			self.state = "walk"
			local peaceful = S:get_bool("elementdrachen_peaceful", false)
			local atk = def.attack
			if atk and not peaceful and puncher and puncher:is_player() then
				if atk.flee then
					self.flee = 4
				elseif atk.retaliate and self.cd <= 0.5 then
					-- sofortige Antwort: Wasserstrahl bzw. Stampfer
					self.cd = atk.cooldown
					core.after(0.4, function()
						if self.object and self.object:get_pos() then
							if puncher:get_pos() then FX[atk.effect](self, puncher) end
						end
					end)
				end
			end
		end,

		on_death = function(self, killer)
			local pos = self.object:get_pos()
			if not pos then return end
			drop_first_existing(pos, def.drops)
			if rnd() < 0.5 then drop_first_existing(pos, def.drops) end
		end,
	})

	def.need = need
end

for id, def in pairs(SPECIES) do register_dragon(id, def) end

-- ---------------------------------------------------------------- Spawnen
local function spawn_pos(id, x, y, z)
	local def = SPECIES[id]
	if def.swim then
		for yy = y + 8, y - 10, -1 do
			if is_water({x = x, y = yy, z = z}) and not is_water({x = x, y = yy + 1, z = z}) then
				local above = nodedef({x = x, y = yy + 1, z = z})
				if above and not above.walkable and above.liquidtype == "none" then
					return {x = x, y = yy + 0.5, z = z}
				end
			end
		end
		return nil
	end
	for yy = y + 12, y - 12, -1 do
		local defn, n = nodedef({x = x, y = yy, z = z})
		if defn and defn.walkable
			and core.get_item_group(n.name, "leaves") == 0
			and core.get_item_group(n.name, "tree") == 0 then
			if free_above(x, yy, z, def.need) then
				local p = {x = x, y = yy + 1.0, z = z}
				if def.fly then
					local hy = def.spawn_hover or def.hover[1]
					-- nur hoch spawnen, wenn dort auch Luft ist
					if not free_above(x, yy + 1, z, hy + 1) then hy = 1 end
					p.y = p.y + hy
				end
				return p
			end
			-- Boden ohne Luft darueber (Baum, Steilhang, Hoehle): weiter unten suchen
		end
	end
	return nil
end

local function count_nearby(pos, radius)
	local counts = {}
	for _, obj in ipairs(core.get_objects_inside_radius(pos, radius)) do
		local ent = obj:get_luaentity()
		if ent and ent.name then counts[ent.name] = (counts[ent.name] or 0) + 1 end
	end
	return counts
end

local function total_counts(counts)
	local n = 0
	for name, c in pairs(counts) do
		if name:sub(1, #modname + 1) == modname .. ":" then n = n + c end
	end
	return n
end

local function try_spawn(id, x, y, z)
	local p = spawn_pos(id, x, y, z)
	if not p then return false end
	if core.is_protected and core.is_protected(p, "") then return false end
	return core.add_entity(p, SPECIES[id].name) ~= nil
end

local function populate(player, force)
	local pp = player:get_pos()
	if not pp then return 0 end
	local ppos = vector.round(pp)
	local counts = force and {} or count_nearby(ppos, 48)
	local spawned = 0
	for _, id in ipairs(ORDER) do
		local def = SPECIES[id]
		local missing = def.count - (counts[def.name] or 0)
		local tries = 0
		while missing > 0 and tries < 50 do
			tries = tries + 1
			local ang, dist = rnd() * 2 * PI, 4 + rnd() * 12
			local x = math.floor(ppos.x + math.cos(ang) * dist)
			local z = math.floor(ppos.z + math.sin(ang) * dist)
			if try_spawn(id, x, ppos.y, z) then
				missing = missing - 1
				spawned = spawned + 1
			end
		end
	end
	return spawned
end

core.register_on_joinplayer(function(player)
	if not S:get_bool("elementdrachen_spawn_on_join", true) then return end
	local pname = player:get_player_name()
	core.after(6, function()
		local p = core.get_player_by_name(pname)
		if not p then return end
		local n = populate(p, false)
		if n > 0 then
			core.chat_send_player(pname,
				"[Elementdrachen] " .. n .. " Drachen sind in deiner Naehe erschienen. Vorsicht bei Feuer und Erde!")
		end
	end)
end)

-- Natuerliches Spawnen (jede Art mit eigenen Knoten und eigener Obergrenze)
if S:get_bool("elementdrachen_natural_spawn", true) then
	for id, def in pairs(SPECIES) do
		core.register_abm({
			label = "Elementdrachen: " .. def.desc,
			nodenames = def.spawn_nodes,
			neighbors = {"air"},
			interval = def.spawn_interval,
			chance = def.spawn_chance,
			catch_up = false,
			action = function(pos)
				local counts = count_nearby(pos, 44)
				if (counts[def.name] or 0) >= def.count then return end
				if total_counts(counts) >= 9 then return end
				try_spawn(id, pos.x, pos.y, pos.z)
			end,
		})
	end
end

-- ---------------------------------------------------------------- Chat-Befehl
core.register_chatcommand("drachen", {
	params = "[clear|feuer|wasser|erde|luft]",
	description = "Spawnt Drachen in deiner Naehe. '/drachen clear' entfernt alle Elementdrachen im Umkreis von 80 Bloecken.",
	privs = {give = true},
	func = function(name, param)
		local player = core.get_player_by_name(name)
		if not player then return false, "Kein Spieler." end
		param = (param or ""):lower():gsub("%s", "")
		if param == "clear" then
			local n = 0
			for _, obj in ipairs(core.get_objects_inside_radius(player:get_pos(), 80)) do
				local ent = obj:get_luaentity()
				if ent and ent.name and ent.name:sub(1, #modname + 1) == modname .. ":" then
					obj:remove()
					n = n + 1
				end
			end
			return true, n .. " Drachen entfernt."
		end
		if param == "" then
			return true, populate(player, true) .. " Drachen gespawnt."
		end
		if SPECIES[param] then
			local ppos = vector.round(player:get_pos())
			local n = 0
			for _ = 1, SPECIES[param].count + 1 do
				local ang, dist = rnd() * 2 * PI, 3 + rnd() * 10
				local x = math.floor(ppos.x + math.cos(ang) * dist)
				local z = math.floor(ppos.z + math.sin(ang) * dist)
				if try_spawn(param, x, ppos.y, z) then n = n + 1 end
			end
			return true, n .. "x " .. SPECIES[param].desc .. " gespawnt."
		end
		return false, "Unbekannt. Nutze: /drachen [clear|feuer|wasser|erde|luft]"
	end,
})

core.log("action", "[" .. modname .. "] vier Elementdrachen registriert (feuer, wasser, erde, luft)")

-- Interna fuer Werkzeuge/Tests (z. B. Spawn- und Faehigkeitenpruefung im Headless-Server)
elementdrachen = {
	species = SPECIES,
	fx = FX,
	populate = populate,
	spawn = try_spawn,
	spawn_pos = spawn_pos,
}
