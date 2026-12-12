# Luanti-Mods — Plan

Sammlung von Mod-Ideen und Umsetzungsplan. Zielplattform: **Mineclonia** (MineClone2-Fork)
auf **Luanti 5.10**.

## 1. Ideen-Sammlung

> Hier sammeln wir, was die Mod(s) tun sollen. Status: `Idee` → `geplant` → `in Arbeit` → `fertig`.

| # | Idee | Typ | Status | Notizen |
|---|------|-----|--------|---------|
| 1 | _offen_ | – | – | – |

Offene Fragen, die pro Idee geklärt werden müssen:

- Was macht die Mod genau? (Verhalten, Rezepte, Drops)
- Braucht sie Texturen (16×16, Mineclonia-Stil) oder vorhandene wiederverwenden?
- Abhängigkeiten: `mcl_core`, `mcl_sounds`, `mcl_mobs`, `mcl_armor`, `mcl_farming`, …?
- Nur Survival, nur Creative, oder beides?
- Übersetzungen nötig (de/en)?

## 2. Umgebung (verified)

| Komponente | Wert |
|---|---|
| OS | Debian 13 (trixie), aarch64, Raspberry Pi 4 |
| Server-Binary | `/usr/games/luantiserver` — Luanti 5.10.0 (LuaJIT 2.1) |
| Installiert via | `apt install luanti-server` (zieht `luanti-data`, `luanti-game-minetest`) |
| Game | Mineclonia 0.124.1 → `~/.local/share/luanti/games/mineclonia` (85 MB, braucht Luanti ≥ 5.10) |
| User-Path | `~/.local/share/luanti` — **muss** per `MINETEST_USER_PATH` gesetzt werden |
| Test-Welt | `~/.local/share/luanti/worlds/mcl-test` (gameid `mineclonia`) |
| Test-Config | `~/.local/share/luanti/mcl-test.conf` (`bind_address = 127.0.0.1`, Port 30099) |
| Test-Log | `~/.local/share/luanti/mcl-test.log` |
| Freier Platz | ~201 GB auf `/` — unkritisch |

Hinweise:

- Das Debian-Paket aktiviert automatisch einen `luanti-server.service` (Default-Welt,
  Port 30000). Wurde gestoppt und **disabled** — Tests laufen manuell auf 127.0.0.1.
- Der Debian-Build hat als User-Path `~/.minetest` einkompiliert (nicht `~/.luanti`).
  Deshalb bei **jedem** Aufruf `MINETEST_USER_PATH` und `MINETEST_GAME_PATH` setzen,
  sonst findet der Server weder Spiel noch Welt-Mods.

## 3. Test-Workflow (headless)

```bash
export MINETEST_USER_PATH=/home/coni/.local/share/luanti
export MINETEST_GAME_PATH=/home/coni/.local/share/luanti/games

# Mod in die Testwelt legen (schneller als ins Game zu kopieren):
#   $MINETEST_USER_PATH/worlds/mcl-test/worldmods/<modname>/

timeout 75 /usr/games/luantiserver \
  --world $MINETEST_USER_PATH/worlds/mcl-test --gameid mineclonia \
  --config $MINETEST_USER_PATH/mcl-test.conf \
  --logfile $MINETEST_USER_PATH/mcl-test.log

grep -nE "ERROR|WARNING|<modname>" $MINETEST_USER_PATH/mcl-test.log
```

1. Mod als `worldmods/<modname>/` in die Testwelt legen (überschreibt nichts im Game).
2. Server starten (siehe oben), `timeout` beendet ihn nach 75 s mit SIGTERM = saubere Shutdown-Zeit.
3. Log prüfen: Lua-Fehler beim Laden, unbekannte Nodes, fehlende Texturen, Rezept-Konflikte.
4. `core.log("action", "[modname] …")` im Mod ist der einfachste Nachweis, dass Registrierung lief.
5. Verhalten im Spiel (Texturen, Sounds, GUI, Balancing) testet Conny auf dem Client.

Verifiziert am 2026-12-12: Mineclonia 0.124.1 lädt komplett, Server lauscht auf
127.0.0.1:30099, eine Probe-Mod (Node + Rezept) wurde fehlerfrei registriert.

Grenzen: Headless = Laden, Registrieren, Mapgen, Crafting-Graph. Sichtbares
Verhalten (Texturen, Sounds, GUI, Balancing) muss im echten Spiel geprüft werden.

## 4. Konventionen für unsere Mods

- Struktur: `mods/<modname>/{init.lua, mod.conf, textures/, locale/, README.md}`
- `mod.conf`: `name`, `description`, `depends = mcl_core, mcl_sounds`, `min_minetest_version = 5.10`
- Namespaces: `mcl_core` (Stein/Holz), `mcl_sounds`, `mcl_mobs`, `mcl_armor`,
  `mcl_farming`, `mcl_crafting_table`; Itemstrings `<modname>:<item>`
- Texturen 16×16 PNG, transparent wo nötig; Sounds via `mcl_sounds.*_defaults()`
- Gruppen statt Einzelabfragen: `cracky`, `choppy`, `oddly_breakable_by_hand`,
  `pickaxey`, `axey`, `shovely`, `flammable`, `deco_block`
- Deutsche + englische Übersetzung ab Tag 1 (`locale/template.txt`)
- Lizenz: Code MIT, Texturen CC-BY-SA 4.0 (wie Mineclonia) — pro Mod in README

## 5. Offen / nächste Schritte

- [ ] Idee #1 festlegen
- [ ] Repo-Struktur für mehrere Mods (`mods/<name>/`) anlegen
- [ ] Erste Mod: Skelett mit `mod.conf` + `init.lua` + Platzhalter-Textur
- [ ] Headless-Test im Log grün
- [ ] ZIP für Client-Installation bauen
