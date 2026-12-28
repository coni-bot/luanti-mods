# luanti-mods

Mods for [Luanti](https://www.luanti.org/) (formerly Minetest), built to run on
[Mineclonia](https://codeberg.org/Mineclonia/Mineclonia) — a survival game for Luanti in the
spirit of Minecraft, forked from MineClone2.

## What this is

A small, personal collection of mods: one idea at a time, written in Lua, tested against a
real Mineclonia install before it goes anywhere. Nothing here is a framework, a modpack or a
port of someone else's work — just things that were missing while playing.

Two mods exist so far:

| Mod | What it adds |
|---|---|
| [`extrazoo/`](extrazoo) | Five peaceful animals (crystal hare, amber tortoise, glow moth, neon penguin, cloud sheep), each with its own `.obj` model and a simple homegrown AI. Chat command `/zoo`. |
| [`elementdrachen/`](elementdrachen) | Four elemental dragons — fire, water, earth, air — with their own models, textures, particles and abilities: fire breath, extinguishing water jet, ground stomp, wind gust. Chat command `/drachen`. |
| [`tierpark/`](tierpark) | Four animals — shark, mini turtle, flamingo, big lizard — that never spawn on their own: they come out of craftable spawn eggs right-clicked from the inventory. Chat command `/tiere`. |

All of them are self-contained folders: drop one into `mods/` (or a world's `worldmods/`) and it runs.
No dependency on the `mcl_mobs` framework, so a change in the game's mob API cannot break them.

Ideas for what comes next are collected in [`Plan.md`](Plan.md).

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
2. **Mod** — one folder per mod in the repository root, structured as
   `init.lua`, `mod.conf`, `settingtypes.txt`, `README.txt`, `models/`, `textures/`.
3. **Test** — every mod is loaded by a headless Luanti server on a throwaway Mineclonia world
   before it is handed over. That catches Lua errors, unknown node names, missing textures and
   recipe conflicts. Creatures get a dedicated test mod (`tools/test_elementdrachen.sh`) that
   also exercises spawn placement, `on_step` and the abilities with stand-in objects, because
   the engine shuts entities down when no player is online. What headless cannot catch — how it
   looks, sounds and feels — gets checked in the real game.
4. **Ship** — the mod folder itself is the deliverable: copy `<modname>/` into the game's
   `mods/` directory (or into a world's `worldmods/`). No archives in the repository.

## Layout

```
Plan.md            idea collection + environment notes + conventions
extrazoo/          first mod: five peaceful animals
elementdrachen/    second mod: four elemental dragons
tierpark/          third mod: shark, mini turtle, flamingo, lizard (egg-spawned)
tools/             asset generator, model previewer, headless test runner
```

Model and texture generation is scripted: `tools/gen_elementdrachen_skin.py` (dragons),
`tools/gen_tiere_assets.py` (tierpark) on top of the shared lofting kit `tools/meshkit.py`
writes the `.obj` meshes and the 64×64 texture atlases, `tools/preview_models.py` renders
turnaround sheets with a small software rasterizer so the shapes can be checked without a
graphical client.

## Requirements

- Luanti 5.10 or newer
- Mineclonia (the mods are written against its API, not against `minetest_game`)
- For testing on a server: `luanti-server` (Debian/Ubuntu) or the Luanti release build

## License

Intended split, matching Mineclonia's own model: **code MIT, textures and other assets
CC-BY-SA 4.0**. Each mod's `README.txt` repeats the split for its own files.

## Links

- Luanti: <https://www.luanti.org/> · API docs: <https://api.luanti.org/>
- Mineclonia: <https://codeberg.org/Mineclonia/Mineclonia>
- Modding book (general Minetest/Luanti modding): <https://rubenwardy.com/minetest_modding_book/>
