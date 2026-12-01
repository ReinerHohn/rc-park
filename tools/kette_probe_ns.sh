#!/bin/bash
# kette_probe_ns.sh grund | LAUF [gesamtkette-Argumente ...]
#   VOLLER KETTENLAUF AUF EINER KOPIE, mit den ECHTEN Pfaden (30.11.2026, Laufzeit Phase 2: Spur-Lauf + Bitgleich-Laeufe Schwabentor, Doku/projekt/pipeline/stufen_graph.md).
# WARUM: die Kette schreibt fest nach /media/oem/scan/rc-park_daten/<ziel> (126 GB beim Schwabentor), ins Repo (modelle/<ziel>, audit, bestand) und nach
#   /media/oem/rcdaten/rc-park_bestand/<ziel>; Pfade stehen absolut in JSONs. Eine umbenannte Kopie (wie tools/ketten_probelauf.sh mit kprobe_kaufhaus)
#   waere nicht derselbe Lauf. Hier laeuft die Kette in einem eigenen Mount-Namensraum (unshare -rm, ohne root): Kopien werden UEBER die echten Pfade
#   gebunden - die Kette sieht dieselben Pfade, schreibt aber nur in die Kopie. Live-Daten, Haupt-Checkout und .git bleiben unberuehrt (.git nur lesbar).
# Orte: P=${RCPARK_PROBE_NS:-/media/oem/rcdaten/rc-park_tmp/ketten_probe_schwab} (Marke .ketten_probe Pflicht):
#   grund_daten  Kopie von rc-park_daten/<ziel> ohne die grossen pipe/sfm.alt_*/dicht.alt_* (dort Verknuepfung auf orig_daten = Live-Ordner nur lesbar)
#   grund_repo   Kopie des Haupt-Checkouts samt ungetrackter Dateien (ohne .git, .claude/worktrees); im Lauf ersetzt durch tools/ DIESES Arbeitsbaums
#   grund_bestand, grund_cache  rc-park_bestand/<ziel> und rc-park_tmp/stufen_cache (Draehte-Cache) - gleiche Startlage je Lauf
#   arbeit/      wird vor JEDEM Lauf per rsync --delete auf grund_* zurueckgesetzt (gleiche Startlage = Voraussetzung fuer tools/lauf_bitgleich.py)
#   laeufe/LAUF/{daten,repo,bestand}  nach dem Lauf alle seit dem Start geschriebenen Dateien + geloescht.txt; job-Log wie ueblich
# Aufruf NUR als Job (Skill langer-job), allein (keine andere Kette):
#   JOB_RAM_MB=11000 JOB_GPU_MB=6500 bash tools/job_start.sh probe-NAME LOG env RCPARK_STUFEN_SPUR=1 bash tools/kette_probe_ns.sh NAME
#   Standard-Argumente der Kette: schwab_auto --ziel schwabentor-1122 --ab bauen --dicht-stufe schnell (wie Lauf 1130b), Umgebung wie 1130b
#   (RCPARK_BESTAND_EINZELN=1 RCPARK_DRAEHTE_CACHE=1 RCPARK_EBENEN_BREITE=2); weitere RCPARK_* aus der Aufrufumgebung werden durchgereicht.
#   grund: Grundstand (neu) anlegen (nur lesen der Quellen, ~15 min).
# rc: rc der Kette; 3 = Voraussetzung fehlt. Verwandt: tools/ketten_probelauf.sh (kleines Objekt, Ablaufpruefung), tools/lauf_bitgleich.py, tools/stufen_graph.py.
set -u
P=${RCPARK_PROBE_NS:-/media/oem/rcdaten/rc-park_tmp/ketten_probe_schwab}
ZIEL=${PROBE_ZIEL:-schwabentor-1122}; QUELLE=${PROBE_QUELLE:-schwab_auto}
REPO=${PROBE_REPO:-/home/oem/git/rc-park}
CODE=$(cd "$(dirname "$0")/.." && pwd)
LIVE_D=${PROBE_LIVE_D:-$(readlink -f /media/oem/scan/rc-park_daten/$ZIEL)}; LIVE_B=${PROBE_LIVE_B:-/media/oem/rcdaten/rc-park_bestand/$ZIEL}; LIVE_C=${PROBE_LIVE_C:-/media/oem/scan/rc-park_tmp/stufen_cache}   # PROBE_LIVE_*: nur Test
[ -f "$P/.ketten_probe" ] || { echo "VORAUSSETZUNG FEHLT: $P/.ketten_probe (nur markierte Probe-Ordner)"; exit 3; }
[ $# -ge 1 ] || { sed -n '2,24p' "$0"; exit 3; }
LAUF=$1; shift
if [ "$LAUF" = grund ]; then
  set -e; date
  mkdir -p "$P/orig_daten"
  rsync -a --delete --exclude='/pipe/sfm.alt_*' --exclude='/pipe/dicht.alt_20261123_045941' "$LIVE_D/" "$P/grund_daten/"
  for n in $(cd "$LIVE_D/pipe" && ls -d sfm.alt_* dicht.alt_20261123_045941 2>/dev/null); do ln -sfn "$P/orig_daten/pipe/$n" "$P/grund_daten/pipe/$n"; done
  rsync -a --delete --exclude='/.git' --exclude='/.claude/worktrees' "$REPO/" "$P/grund_repo/"; mkdir -p "$P/grund_repo/.git"
  rsync -a --delete "$LIVE_B/" "$P/grund_bestand/"; rsync -a --delete "$LIVE_C/" "$P/grund_cache/"
  date; du -sh "$P"/grund_*; exit 0
fi
[ -d "$P/grund_daten/pipe" ] && [ -d "$P/grund_repo/tools" ] || { echo "VORAUSSETZUNG FEHLT: Grundstand (kette_probe_ns.sh grund)"; exit 3; }
ANDERE=$([ -n "${PROBE_BEFEHL:-}" ] || pgrep -af "[g]esamtkette\.py" | cut -c1-160)
[ -z "$ANDERE" ] || { echo "VORAUSSETZUNG FEHLT: es laeuft schon eine Kette: $ANDERE"; exit 3; }
A=$P/arbeit; mkdir -p "$A"/{daten,repo,bestand,cache}
echo "[$(date +%H:%M:%S)] Arbeitskopie zuruecksetzen"
rsync -a --delete "$P/grund_daten/" "$A/daten/"
rsync -a --delete --exclude='/.git' "$P/grund_repo/" "$A/repo/"; mkdir -p "$A/repo/.git"
git -C "$CODE" ls-files tools | rsync -a --files-from=- "$CODE/" "$A/repo/"          # Code: tools/ dieses Arbeitsbaums (auch uncommittete Aenderungen)
rsync -a --delete "$P/grund_bestand/" "$A/bestand/"; rsync -a --delete "$P/grund_cache/" "$A/cache/"
echo "CODE $CODE $(git -C "$CODE" rev-parse --short HEAD) $(git -C "$CODE" status --porcelain tools | wc -l) uncommittet" | tee "$A/code.txt"
# 01.12.: feste Cache-Ordner (pfade.cache_ordner) in den Namensraum - fbA/spurA schrieben stoermaske/roh/bericht.json im GEMEINSAMEN Cache -> Teilbau-Stand offen
mkdir -p "$A/rctmp"; for c in stoermaske fotoform_cache; do [ -d "/media/oem/scan/rc-park_tmp/$c" ] && rsync -a --delete "/media/oem/scan/rc-park_tmp/$c/" "$A/rctmp/$c/"; done
sleep 1; touch "$A/START"; sleep 1
UMG="RCPARK_CACHE_WURZEL=$A/rctmp PYTHONUNBUFFERED=1RCPARK_BESTAND_EINZELN=${RCPARK_BESTAND_EINZELN:-1} RCPARK_DRAEHTE_CACHE=${RCPARK_DRAEHTE_CACHE:-1} RCPARK_EBENEN_BREITE=${RCPARK_EBENEN_BREITE:-2}"
ARGS="${*:-$QUELLE --ziel $ZIEL --ab bauen --dicht-stufe schnell}"
echo "[$(date +%H:%M:%S)] KETTE im Namensraum: $UMG $ARGS (RCPARK_STUFEN_SPUR=${RCPARK_STUFEN_SPUR:-} RCPARK_STUFEN_PARALLEL=${RCPARK_STUFEN_PARALLEL:-} RCPARK_STUFEN_CACHE=${RCPARK_STUFEN_CACHE:-} RCPARK_BAU_CACHE=${RCPARK_BAU_CACHE:-})"
unshare -rm bash -c "set -e
  mount --bind '$LIVE_D' '$P/orig_daten'; mount -o remount,bind,ro '$P/orig_daten'
  mount --bind '$REPO/.git' '$A/repo/.git'; mount -o remount,bind,ro '$A/repo/.git'
  mount --bind '$A/daten' '$LIVE_D'; mount --bind '$A/bestand' '$LIVE_B'; mount --bind '$A/cache' '$LIVE_C'
  mount --rbind '$A/repo' '$REPO'
  cd '$REPO'; set +e
  env $UMG ${PROBE_BEFEHL:-/media/oem/scan/venv-seg/bin/python -I tools/gesamtkette.py} $ARGS"     # PROBE_BEFEHL: nur Test (Dummy statt Kette)
RC=$?
echo "[$(date +%H:%M:%S)] KETTE rc $RC - sichere Ausgaben nach $P/laeufe/$LAUF"
L=$P/laeufe/$LAUF; rm -rf "$L"; mkdir -p "$L"
for t in daten repo bestand cache; do
  (cd "$A/$t" && find . -path ./.git -prune -o \( -type f -o -type l \) -newer "$A/START" -print) > "$L/$t.neu.txt"
  rsync -a --files-from="$L/$t.neu.txt" "$A/$t/" "$L/$t/"
  rsync -ain --delete --exclude='/.git' "$P/grund_$t/" "$A/$t/" 2>/dev/null | grep -E '^[>c][fdL]\+{7}' > "$L/$t.fehlt_im_lauf.txt"   # im Grund, im Lauf geloescht/umbenannt
done
cp "$A/code.txt" "$L/"; echo "[$(date +%H:%M:%S)] gesichert: $(cat "$L"/*.neu.txt | wc -l) Dateien"
exit $RC
