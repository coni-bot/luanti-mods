# Luanti-Mods — Plan

Sammlung von Mod-Ideen und Umsetzungsplan. Zielplattform: **Mineclonia** (MineClone2-Fork)
auf **Luanti 5.10**.

## 1. Ideen-Sammlung

> Hier sammeln wir, was die Mod(s) tun sollen. Status: `Idee` → `geplant` → `in Arbeit` → `fertig`.

| # | Idee | Typ | Status | Notizen |
|---|------|-----|--------|---------|
| 1 | Extra Zoo: fünf friedliche Tiere (Kristallhase, Bernsteinschildkröte, Leuchtfalter, Neonpinguin, Wolkenschaf) | Kreaturen | fertig | eigene .obj-Modelle, eigene einfache KI, `/zoo`-Befehl |
| 2 | Elementdrachen: Feuer, Wasser, Erde, Luft | Kreaturen mit Fähigkeiten | fertig | `.obj`-Modelle + Partikel, Feuerstrahl, Wasserstrahl (löscht Feuer), Erdstampfer, Windstoß, `/drachen`-Befehl |
| 3 | Tiere: Hai, Mini-Schildkröte, Flamingo, große Eidechse | Kreaturen mit Spawn-Eiern | fertig | nur per Ei aus dem Inventar spawnbar (kein Spawn beim Weltstart), Eier craftbar, `/tiere`-Befehl; Modelle im Klotz-Stil der Mineclonia-Mobs (Cuboide + 64x64-Pixelart) |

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

Für Kreaturen reicht „lädt ohne Fehler" nicht: `tools/test_elementdrachen.sh` legt zusätzlich
eine Test-Mod in `worldmods/`, baut ein Testgelände, prüft Spawnpositionen, ruft `on_step`
und die Element-Fähigkeiten mit Attrappen-Objekten auf und zählt PASS/FAIL im Log
(45 Prüfungen). Ohne echten Spieler werden Entities vom Server deaktiviert, deshalb
arbeiten diese Prüfungen mit Attrappen statt mit laufenden Objekten.

Grenzen: Headless = Laden, Registrieren, Mapgen, Crafting-Graph, Spawnlogik, Fähigkeiten-Code.
Sichtbares Verhalten (Texturen, Sounds, GUI, Balancing, Bewegung im Bild) muss im echten Spiel
geprüft werden.

## 4. Konventionen für unsere Mods

- Struktur: ein Ordner pro Mod direkt im Repo (`<modname>/{init.lua, mod.conf, settingtypes.txt,
  README.txt, models/, textures/}`) — der Ordner selbst ist das fertige Mod, keine ZIPs im Repo.
- `mod.conf`: `name`, `title`, `description`, `optional_depends`, `min_minetest_version = 5.10`.
  Keine harten Abhängigkeiten außer dem, was fürs Registrieren nötig ist.
- Namespaces: `mcl_core` (Stein/Holz), `mcl_sounds`, `mcl_mobs`, `mcl_armor`,
  `mcl_farming`, `mcl_crafting_table`; Itemstrings `<modname>:<item>`
- Kreaturen: eigene `core.register_entity`-Definitionen statt `mcl_mobs`, damit Änderungen an
  der Mobs-API den Mod nicht kippen. Panels/Flügel als Box-Stacks, `visual = "mesh"`.
- Modelle: handgeschriebene `.obj` aus achsenparallelen Boxen, **10 Einheiten = 1 Block**
  (Entity-Meshes werden vom Engine so skaliert), Ursprung an den Füßen, Blickrichtung +Z.
  Texturen als Atlas (32×32 bei Extra Zoo, 64×64 bei den Drachen), je 16-px-Zelle ein
  Materialbereich, 1 px Rand gegen Filter-Bleeding.
- Eigene Partikel-Texturen im Mod statt Verweise auf Game-interne Dateien.
- Deutsche Beschreibungen, keine Übersetzungsdateien; Sounds nur, wenn eine echte Datei vorliegt.
- Lizenz: Code MIT, Modelle/Texturen/Partikel CC-BY-SA 4.0 (wie Mineclonia) — pro Mod in README.

## 5. Offen / nächste Schritte

- [x] Idee #1 festlegen
- [x] Repo-Struktur für mehrere Mods (`<name>/` im Wurzelverzeichnis) anlegen
- [x] Erste Mod: Skelett mit `mod.conf` + `init.lua` + Platzhalter-Textur
- [x] Headless-Test im Log grün
- [x] Mod-Ordner direkt im Repo ablegen (kein ZIP nötig — Ordner nach `mods/` kopieren)
- [x] Zweite Mod: Elementdrachen inkl. Test-Mod und Modell-Generator (`tools/`)
- [ ] Elementdrachen im echten Spiel prüfen (Texturen, Flügel, Balancing der Fähigkeiten)
- [ ] Bei Gefallen: Drachen-Drops als eigene Craftitems mit Rezepten (Schuppen → Rüstung?)
