#!/usr/bin/env bash
# Headless-Test fuer elementdrachen inkl. Testmodul (Spawn + Faehigkeiten).
set -uo pipefail

USERPATH=$HOME/.local/share/luanti
export MINETEST_USER_PATH=$USERPATH
export MINETEST_GAME_PATH=$USERPATH/games
SERVER=/usr/games/luantiserver
WORLD=mcl-test
WDIR=$USERPATH/worlds/$WORLD
CONF=$USERPATH/$WORLD.conf
LOG=$USERPATH/$WORLD.log
TESTMOD=${1:-$HOME/.hermes/cache/scratch/edtest/elementdrachen_test}

mkdir -p "$WDIR/worldmods"
rm -rf "$WDIR/worldmods/elementdrachen" "$WDIR/worldmods/elementdrachen_test"
cp -r /home/coni/luanti-mods/elementdrachen "$WDIR/worldmods/elementdrachen"
if [ -d "$TESTMOD" ]; then
	cp -r "$TESTMOD" "$WDIR/worldmods/elementdrachen_test"
fi

BEFORE=$(wc -l < "$LOG" 2>/dev/null || echo 0)
timeout 40 "$SERVER" --world "$WDIR" --gameid mineclonia \
	--config "$CONF" --logfile "$LOG" >/dev/null 2>&1
NEW=$(tail -n +$((BEFORE + 1)) "$LOG")

echo "--- ERROR/WARNING ---"
printf '%s\n' "$NEW" | grep -E "ERROR|WARNING" || echo "(keine)"
echo "--- elementdrachen ---"
printf '%s\n' "$NEW" | grep -E "elementdrachen" || echo "(keine)"
echo "--- Test ---"
printf '%s\n' "$NEW" | grep -E "\[edtest\]" || echo "(kein Testoutput)"
echo "--- Serverstart ---"
printf '%s\n' "$NEW" | grep -E "Server for gameid|listening" || echo "(kein Listen-Status)"
