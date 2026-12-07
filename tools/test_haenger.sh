#!/usr/bin/env bash
# test_haenger.sh - HAENGER/DEADLOCKS in tools/job_start.sh (07.12.2026, Auftrag "weitere Haenger dieser Klasse"): synthetisch, ohne GPU, ohne echte Dienste.
# Laeuft job_start.sh als KOPIE in einer Sandbox (alle Pfade /media/oem/scan/rc-park_daten -> Sandbox; systemctl/systemd-run/nvidia-smi als Attrappen),
# echte Buchungsdateien bleiben unberuehrt. Faelle (je Klasse Fund + Gegenprobe):
#   H1 Warten unsichtbar: Job wartet > Haenger-Schwelle, RAM real frei -> Befund (quelle werkzeug) + Hoechstwartezeit laut; Gegenprobe RAM knapp -> kein Befund
#   H2 Zyklus RAM:   Kind-Job (RCPARK_JOB=eltern) wartet auf die Buchung seines eigenen Eltern-Jobs -> Eltern zaehlt gemessen, Kind startet; Gegenprobe fremder Job wartet
#   H3 Zyklus GPU:   dasselbe fuer die VRAM-Buchung; Gegenprobe fremde Buchung wartet
#   H4 Exklusiv-Sperre .gpu_lock des Eltern-Jobs / GPU-Prozess des Eltern-Jobs blockiert das Kind nicht mehr
#   H5 tote .gpu_lock (Dienst inaktiv, PID wiederverwendet) verfaellt; Gegenprobe frische Sperre (Start laeuft gerade) haelt
#   H6 'systemctl stop' (SIGTERM an die ganze Gruppe) -> trotzdem JOB_ENDE + Buchung geloescht (Warter auf JOB_ENDE haengen sonst bis zu ihrem Deckel)
# Aufruf: bash tools/test_haenger.sh [pfad/zu/job_start.sh]   rc 0 = alles gruen.  ROT-Probe: git show <alt>:tools/job_start.sh > /tmp/alt.sh; bash tools/test_haenger.sh /tmp/alt.sh
T=$(cd "$(dirname "$0")" && pwd); JS=${1:-$T/job_start.sh}
SB=$(mktemp -d "${TMPDIR:-/tmp}/haenger_test.XXXXXX") || exit 2; trap 'rm -rf "$SB"' EXIT
F=0; ok(){ if [ "$1" = "$2" ]; then echo "  ok     $3"; else echo "  FEHLER $3: ist '$1', soll '$2'"; F=$((F+1)); fi; }
mkdir -p "$SB/tools" "$SB/bin" "$SB/proc"
D="$SB/daten"
for f in warteschlange.py entscheidungen.py entscheidungen.json gpu_werkzeuge.txt gpu_budget.txt haenger_waechter.py befund_status.py schwellen_register.json; do [ -f "$T/$f" ] && cp "$T/$f" "$SB/tools/"; done
sed "s#/media/oem/scan/rc-park_daten#$D#g" "$JS" > "$SB/tools/job_start.sh"
echo 'import sys; sys.exit(0)' > "$SB/tools/platz_pruefen.py"; echo 'import sys; sys.exit(0)' > "$SB/tools/speicher_wache.py"; printf '#!/bin/sh\nexit 0\n' > "$SB/tools/gpu_wache.sh"
[ -f "$SB/tools/haenger_waechter.py" ] && sed -i "s#/media/oem/scan/rc-park_daten#$D#g" "$SB/tools/haenger_waechter.py"
# Attrappen: systemctl (aktiv = Namen in FAKE_AKTIV; MemoryPeak = FAKE_PEAK), systemd-run (Argumente NUL-getrennt mitschreiben), nvidia-smi (FAKE_GPU_USED/FAKE_GPU_PIDS)
cat > "$SB/bin/systemctl" <<'EOF'
#!/bin/bash
a="$*"; u=""; for x in "$@"; do case "$x" in rcpark-*) u=${x#rcpark-}; u=${u%.service};; esac; done
case "$a" in
  *is-active*) for n in $FAKE_AKTIV; do [ "$n" = "$u" ] && exit 0; done; exit 3;;
  *MemoryPeak*) echo "${FAKE_PEAK:-}";;
  *list-units*) for n in $FAKE_AKTIV; do echo "rcpark-$n.service loaded active running x"; done;;
esac; exit 0
EOF
cat > "$SB/bin/systemd-run" <<'EOF'
#!/bin/bash
for x in "$@"; do printf '%s\0' "$x"; done > "$FAKE_SR.$(date +%s%N)"; exit 0
EOF
cat > "$SB/bin/nvsmi" <<'EOF'
#!/bin/bash
case "$*" in *compute-apps*) for p in $FAKE_GPU_PIDS; do echo "$p"; done;; *) echo "${FAKE_GPU_USED:-0}";; esac
EOF
chmod +x "$SB/bin/"*
export PATH="$SB/bin:$PATH" JOB_NVSMI="$SB/bin/nvsmi" RCPARK_WS_AKTIV="" RCPARK_BEFUNDE="$SB/befunde.json" RCPARK_WARTEN_DIR="$SB/warten" RCPARK_DATEN_MIN_GB=0 \
       RCPARK_OHNE_GPU_WACHE=1 RCPARK_OHNE_SPEICHERWACHE=1 JOB_WARTE_TAKT=1 JOB_HAENGER_S=1 JOB_WARTE_MAX_S=3 JOB_RAM_LIMIT_MB=10000 FAKE_SR="$SB/sr"
unset RCPARK_JOB JOB_GPU_MB JOB_OHNE_GPU_SPERRE JOB_OHNE_RAM_SPERRE
lauf() {   # lauf NAME [befehl...] -> rc; gestartet = systemd-run fuer rcpark-NAME aufgerufen
  local n=$1; shift; rm -rf "$D" "$SB"/sr.* "$RCPARK_BEFUNDE" "$RCPARK_WARTEN_DIR"; mkdir -p "$D"; vorbereiten
  ( cd "$SB" && timeout 20 bash tools/job_start.sh "$n" "$SB/log/$n.log" "${@:-true}" ) > "$SB/out.txt" 2>&1; RC=$?
  START=nein; cat "$SB"/sr.* 2>/dev/null | tr '\0' '\n' | grep -q "^rcpark-$n\$" && START=ja
}
befund() { python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); print(','.join(b['quelle'] for b in d['befunde']))" "$RCPARK_BEFUNDE" 2>/dev/null; }
J=$(date +%s)
echo "H1 Warten sichtbar (RAM-Buchung fremd 9000, Grenze 10000, RAM real frei)"
vorbereiten(){ echo "fremd 9000 $J" > "$D/.ram_buchung"; }
FAKE_AKTIV=fremd HW_MEMAVAILABLE_MB=12000 JOB_RAM_MB=2000 lauf h1
ok "$(befund)" "werkzeug" "Haenger-Befund in befunde_status (quelle werkzeug)"
ok "$RC/$START" "9/nein" "Hoechstwartezeit JOB_WARTE_MAX_S -> Exit 9, kein Start"
ok "$(grep -c 'HOECHSTWARTEZEIT' "$SB/out.txt")" "1" "laute Zeile HOECHSTWARTEZEIT"
ok "$(ls "$RCPARK_WARTEN_DIR" 2>/dev/null | wc -l)" "0" "Warte-Eintrag nach dem Ende entfernt"
FAKE_AKTIV=fremd HW_MEMAVAILABLE_MB=1000 JOB_RAM_MB=2000 lauf h1g
ok "$(befund)" "" "Gegenprobe RAM real knapp -> berechtigtes Warten, kein Befund"
echo "H2 Zyklus RAM (Kind wartet auf die Buchung seines Eltern-Jobs, Eltern 10 s alt, Spitze 1 GB)"
vorbereiten(){ echo "eltern 9000 $((J-10))" > "$D/.ram_buchung"; }
RCPARK_JOB=eltern FAKE_AKTIV=eltern FAKE_PEAK=1073741824 HW_MEMAVAILABLE_MB=12000 JOB_RAM_MB=2000 lauf h2
ok "$START" "ja" "Kind startet (Eltern zaehlt gemessen 1,5 x Spitze statt 9000)"
ok "$(grep -c 'ZYKLUS' "$SB/out.txt")" "1" "laute Zeile ZYKLUS"
vorbereiten(){ echo "fremd 9000 $((J-10))" > "$D/.ram_buchung"; }
RCPARK_JOB=eltern FAKE_AKTIV=fremd FAKE_PEAK=1073741824 HW_MEMAVAILABLE_MB=1000 JOB_RAM_MB=2000 lauf h2g
ok "$START" "nein" "Gegenprobe fremder junger Job -> Kind wartet weiter"
echo "H3 Zyklus GPU (Eltern bucht 6500 MiB VRAM, nutzt 800)"
vorbereiten(){ echo "eltern 6500 $J" > "$D/.gpu_buchung"; }
RCPARK_JOB=eltern FAKE_AKTIV=eltern FAKE_GPU_USED=800 HW_MEMAVAILABLE_MB=12000 JOB_GPU_MB=2000 lauf h3
ok "$START" "ja" "Kind startet (Eltern-VRAM gemessen statt gebucht)"
vorbereiten(){ echo "fremd 6500 $J" > "$D/.gpu_buchung"; }
RCPARK_JOB=eltern FAKE_AKTIV=fremd FAKE_GPU_USED=800 HW_MEMAVAILABLE_MB=12000 JOB_GPU_MB=2000 lauf h3g
ok "$START" "nein" "Gegenprobe fremde VRAM-Buchung -> wartet"
echo "H4 Exklusiv-Sperre und GPU-Prozess des Eltern-Jobs"
vorbereiten(){ echo "eltern 1 $(date +%FT%T)" > "$D/.gpu_lock"; }
RCPARK_JOB=eltern FAKE_AKTIV=eltern HW_MEMAVAILABLE_MB=12000 lauf h4 nullstart.py
ok "$START" "ja" "Kind des Sperrhalters startet (laeuft in dessen Exklusivitaet)"
RCPARK_JOB=anderer FAKE_AKTIV=eltern HW_MEMAVAILABLE_MB=12000 lauf h4g nullstart.py
ok "$START" "nein" "Gegenprobe fremder Sperrhalter -> wartet"
vorbereiten(){ mkdir -p "$SB/proc/4711"; echo "0::/user.slice/user@1000.service/app.slice/rcpark-eltern.service" > "$SB/proc/4711/cgroup"; }
RCPARK_JOB=eltern FAKE_AKTIV=eltern FAKE_GPU_PIDS=4711 JOB_PROC="$SB/proc" HW_MEMAVAILABLE_MB=12000 lauf h4p nullstart.py
ok "$START" "ja" "GPU-Prozess des Eltern-Jobs blockiert das exklusive Kind nicht"
RCPARK_JOB=anderer FAKE_AKTIV=eltern FAKE_GPU_PIDS=4711 JOB_PROC="$SB/proc" HW_MEMAVAILABLE_MB=12000 lauf h4pg nullstart.py
ok "$START" "nein" "Gegenprobe GPU-Prozess eines fremden Jobs -> wartet"
echo "H5 tote .gpu_lock (Dienst inaktiv, PID lebt = wiederverwendet)"
vorbereiten(){ echo "tot $$ 2026-12-01T00:00:00" > "$D/.gpu_lock"; touch -d '-1 hour' "$D/.gpu_lock"; }
FAKE_AKTIV="" HW_MEMAVAILABLE_MB=12000 lauf h5 nullstart.py
ok "$START" "ja" "alte Sperre eines inaktiven Dienstes verfaellt trotz lebender (fremder) PID"
vorbereiten(){ echo "startet $$ $(date +%FT%T)" > "$D/.gpu_lock"; }
FAKE_AKTIV="" HW_MEMAVAILABLE_MB=12000 lauf h5g nullstart.py
ok "$START" "nein" "Gegenprobe frische Sperre (Start laeuft gerade, PID lebt) -> wartet"
echo "H6 systemctl stop (SIGTERM an die Gruppe) -> JOB_ENDE + Buchung weg"
vorbereiten(){ :; }
HW_MEMAVAILABLE_MB=12000 JOB_RAM_MB=2000 lauf h6 sleep 30
W=$(cat "$SB"/sr.* 2>/dev/null | tr '\0' '\n' | tail -1); mkdir -p "$SB/log"
if [ "$START" = ja ] && [ -n "$W" ]; then
  { setsid /bin/bash -c "$W" & P=$!; sleep 1; kill -TERM -- -"$P" 2>/dev/null; wait "$P" 2>/dev/null; } 2>/dev/null
  ok "$(grep -c '^JOB_ENDE' "$SB/log/h6.log" 2>/dev/null)" "1" "JOB_ENDE auch nach SIGTERM"
  ok "$(grep -c '^h6 ' "$D/.ram_buchung" 2>/dev/null)" "0" "RAM-Buchung nach SIGTERM geloescht"
else ok "$START" "ja" "h6 gestartet"; fi
echo "H7 Warteschlangenplatz des Eltern-Jobs (2 schwere laufen, eines davon der Eltern-Job)"
vorbereiten(){ :; }
RCPARK_JOB=eltern RCPARK_WS_AKTIV="eltern=schwer,fremd=schwer" HW_MEMAVAILABLE_MB=12000 JOB_RAM_MB=5000 lauf h7
ok "$START" "ja" "schweres Kind des schweren Eltern-Jobs startet"
RCPARK_JOB=anderer RCPARK_WS_AKTIV="eltern=schwer,fremd=schwer" HW_MEMAVAILABLE_MB=12000 JOB_RAM_MB=5000 lauf h7g
ok "$START" "nein" "Gegenprobe ohne Eltern-Bezug -> Warteschlange voll, wartet"
[ "$F" = 0 ] && echo "test_haenger: alle ok" || echo "test_haenger: FEHLER ($F)"; exit $((F > 0))
