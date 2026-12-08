#!/bin/bash
# job_warten.sh NAME LOGDATEI BEFEHL... - job_start.sh + WARTEN AUF DAS ENDE in EINEM Aufruf (07.12.2026 nachts, Nutzer: "Sichere das ab, wir haetten
# eine ganze Nacht verloren": Sammel-Kurzkette war um 00:57 fertig, der Warter war ein zweiter, vergessener Schritt -> 25 min Stillstand).
# Verwendung: IMMER mit run_in_background=true aufrufen (Bash-Werkzeug). Dann kommt beim Ende des Jobs automatisch eine Benachrichtigung
# mit Ergebnis; es gibt keinen zweiten Schritt, den man vergessen kann. Gleiche Umgebung wie job_start.sh (JOB_RAM_MB, JOB_GPU_MB ...).
# Ausgabe am Ende: Uhrzeit, rc, die wichtigsten Ergebniszeilen. Exit 0 = Job rc 0, sonst rc des Jobs; 3 = Job nicht gestartet;
# 4 = Dienst endete OHNE Zeile JOB_ENDE (SIGKILL/OOM/Absturz - laut melden, nie still bleiben).
# JOB_WARTEN_TAKT (Standard 15 s), JOB_WARTEN_MAX_S (Standard 0 = unbegrenzt).
NAME="$1"; LOG="$2"
[ -n "$NAME" ] && [ -n "$LOG" ] && [ $# -ge 3 ] || { echo "Aufruf: job_warten.sh NAME LOGDATEI BEFEHL..."; exit 2; }
D="$(cd "$(dirname "$0")" && pwd)"
OUT=$(bash "$D/job_start.sh" "$@" 2>&1); RC=$?
echo "$OUT" | tail -5
if [ "$RC" != 0 ] || ! echo "$OUT" | grep -q "gestartet"; then echo "JOB_WARTEN: $NAME NICHT gestartet (rc $RC)"; exit 3; fi
T0=$(date +%s); TAKT=${JOB_WARTEN_TAKT:-15}; MAX=${JOB_WARTEN_MAX_S:-0}; AUS=0
while :; do
  if grep -q "^JOB_ENDE rc=" "$LOG" 2>/dev/null; then break; fi
  if ! systemctl --user is-active --quiet "rcpark-$NAME"; then
    AUS=$((AUS + 1)); [ "$AUS" -ge 3 ] && break      # 3 Takte inaktiv ohne JOB_ENDE = abgeschossen
  else AUS=0; fi
  if [ "$MAX" -gt 0 ] && [ $(( $(date +%s) - T0 )) -ge "$MAX" ]; then echo "JOB_WARTEN: $NAME Hoechstwartezeit $MAX s - Job laeuft weiter"; exit 5; fi
  sleep "$TAKT"
done
ENDE=$(grep "^JOB_ENDE rc=" "$LOG" 2>/dev/null | tail -1)
echo "JOB_WARTEN: $NAME fertig $(date +%H:%M), nach $(( ($(date +%s) - T0) / 60 )) min: ${ENDE:-OHNE JOB_ENDE (abgeschossen?)}"
grep -E "KURZKETTE (GRUEN|ROT)|ROT:|RUECKSCHRITT|BAUWEISE|ERGEBNIS|FEHLER|Traceback|SPEICHER-SPITZE" "$LOG" 2>/dev/null | tail -8 | cut -c1-240
[ -n "$ENDE" ] || exit 4
RCJ=${ENDE#JOB_ENDE rc=}; exit "${RCJ:-1}"
