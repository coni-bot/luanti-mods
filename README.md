# luanti-mods

Mods for [Luanti](https://www.luanti.org/) (formerly Minetest), built to run on
[Mineclonia](https://codeberg.org/Mineclonia/Mineclonia) — a survival game for Luanti in the
spirit of Minecraft, forked from MineClone2.

## What this is

A small, personal collection of mods: one idea at a time, written in Lua, tested against a
real Mineclonia install before it goes anywhere. Nothing here is a framework, a modpack or a
port of someone else's work — just things that were missing while playing.

The repository is currently in its **planning stage**. Ideas are collected in
[`Plan.md`](Plan.md) and worked off one by one; the first mod has not been written yet, so
`mods/` does not exist so far.

## Why Mineclonia

Mineclonia's modding API is close to Minecraft's conventions (`mcl_core`, `mcl_sounds`,
`mcl_mobs`, `mcl_armor`, …), which makes mods that describe *content* — a material, a tool, a
creature, a block — short and readable. Because it is a fork of MineClone2 rather than a
from-scratch game, most existing `mcl_*` knowledge transfers, and the game ships its own API
documentation (`API.md`, `GROUPS.md`) inside the game directory.

Target runtime: **Luanti ≥ 5.10**, currently developed against 5.10.0 + Mineclonia 0.124.1.

## How work happens here

1. **Idea** — added to the table in `Plan.md` with what it should do, which types it touches
   (node, item, tool, mob, gameplay tweak) and what it depends on.
2. **Mod** — one folder per mod under `mods/<modname>/`, structured as
   `init.lua`, `mod.conf`, `textures/`, `locale/`, `README.md`.
3. **Test** — every mod is loaded by a headless Luanti server on a throwaway Mineclonia world
   before it is handed over. That catches Lua errors, unknown node names, missing textures and
   recipe conflicts. What it cannot catch — how it looks, sounds and feels — gets checked in
   the real game.
4. **Ship** — the finished mod folder is zipped for a client-side install.

## Layout

```
Plan.md            idea collection + environment notes + conventions
mods/<modname>/    one directory per mod (created with the first mod)
```

## Requirements

- Luanti 5.10 or newer
- Mineclonia (the mods are written against its API, not against `minetest_game`)
- For testing on a server: `luanti-server` (Debian/Ubuntu) or the Luanti release build

## License

Intended split, matching Mineclonia's own model: **code MIT, textures and other assets
CC-BY-SA 4.0**. A `LICENSE` file will be added together with the first mod.

## Links

- Luanti: <https://www.luanti.org/> · API docs: <https://api.luanti.org/>
- Mineclonia: <https://codeberg.org/Mineclonia/Mineclonia>
- Modding book (general Minetest/Luanti modding): <https://rubenwardy.com/minetest_modding_book/>
