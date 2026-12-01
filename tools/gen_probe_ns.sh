#!/bin/bash
# gen_probe_ns.sh NAME [env-Zuweisungen ...]
#   EIN Generatorbau (wie bauen_abnehmen.sh, ohne Abnahme) auf einer KOPIE des Repos mit echten Pfaden, Zeit je Generatorzeile (zeilenzeit) + sha1 des STL
#   (30.11.2026, Laufzeit Generator: Beleg "byte-gleiches STL vorher/nachher" fuer RCPARK_VORBEREITUNG_CACHE und Vektorisierungen).
# Wie tools/kette_probe_ns.sh: eigener Mount-Namensraum (unshare -rm); Repo-Kopie $P/gen_repo (aus grund_repo, tools/ aus DIESEM Arbeitsbaum) ueber dem Haupt-Checkout,
#   Datenordner des Objekts NUR LESBAR (ein Schreibversuch scheitert laut). gen_repo wird NUR bei 'zuruecksetzen' auf den Grund gesetzt (sonst bleibt der Stand
#   zwischen den Bauten - wie in einer Kette, in der mehrere Bauten nacheinander laufen).
#   gen_probe_ns.sh zuruecksetzen       gen_repo = grund_repo + tools dieses Arbeitsbaums
#   gen_probe_ns.sh NAME [VAR=wert ...]  Bau -> $P/gen/NAME.log (ZEILENZEIT-Zeilen) + NAME.stl.sha1 ; rc = rc des Generators
# Nur als Job (Skill langer-job), allein (keine Kette): JOB_CPU=alle JOB_RAM_MB=8000 JOB_GPU_MB=0 bash tools/job_start.sh gen-NAME LOG bash tools/gen_probe_ns.sh NAME ...
set -u
P=${RCPARK_PROBE_NS:-/media/oem/rcdaten/rc-park_tmp/ketten_probe_schwab}; ZIEL=${PROBE_ZIEL:-schwabentor-1122}; REPO=/home/oem/git/rc-park
CODE=$(cd "$(dirname "$0")/.." && pwd); LIVE_D=$(readlink -f /media/oem/scan/rc-park_daten/$ZIEL)
[ -f "$P/.ketten_probe" ] && [ -d "$P/grund_repo/tools" ] || { echo "VORAUSSETZUNG FEHLT: $P/.ketten_probe + grund_repo (kette_probe_ns.sh grund)"; exit 3; }
NAME=${1:?NAME}; shift; mkdir -p "$P/gen"
if [ "$NAME" = zuruecksetzen ]; then
  rsync -a --delete --exclude='/.git' "$P/grund_repo/" "$P/gen_repo/"; mkdir -p "$P/gen_repo/.git"
  git -C "$CODE" ls-files tools | rsync -a --files-from=- "$CODE/" "$P/gen_repo/"; echo "gen_repo zurueckgesetzt"; exit 0
fi
git -C "$CODE" ls-files tools | rsync -a --files-from=- "$CODE/" "$P/gen_repo/"                  # aktueller Code, Daten/Stand bleiben
GEN=$(python3 -c "import json;print(json.load(open('$P/gen_repo/modelle/$ZIEL/objekt.json'))['generator'])")
STL=$(python3 -c "import json;print(json.load(open('$P/gen_repo/modelle/$ZIEL/objekt.json'))['stl'])")
ZZ="$REPO/tools/zeilenzeit.py";   # 01.12.2026: Pfad IM Namensraum (Kopie in gen_repo) - aus einem Worktree war $CODE dort verdeckt (rc 2)
 PYG=$(echo "$GEN" | grep -o '[^ ]*python[^ ]*' | head -1); GEND=$(echo "$GEN" | grep -o 'modelle/[^ ]*_gen.py')
VARS=$(echo "$GEN" | grep -o '^\([A-Z_]*=[^ ]* \)*')
echo "[$(date +%H:%M:%S)] BAU $NAME: $VARS $* $PYG zeilenzeit $GEND"
unshare -rm bash -c "set -e
  mount --bind '$REPO/.git' '$P/gen_repo/.git'; mount -o remount,bind,ro '$P/gen_repo/.git'
  mount --bind '$LIVE_D' '$LIVE_D'; mount -o remount,bind,ro '$LIVE_D'
  mount --rbind '$P/gen_repo' '$REPO'
  cd '$REPO'; set +e
  env $VARS $* $(eval echo $PYG) -I '$ZZ' '$GEND'" > "$P/gen/$NAME.log" 2>&1
RC=$?
SHA=$(sha1sum "$P/gen_repo/$STL" | cut -d' ' -f1); echo "$SHA" > "$P/gen/$NAME.stl.sha1"
echo "[$(date +%H:%M:%S)] BAU $NAME rc $RC STL sha1 $SHA"; grep -E "ZEILENZEIT|VORBEREITUNG|Relief-Vorbereitung|Traceback|Error" "$P/gen/$NAME.log" | head -16
exit $RC
