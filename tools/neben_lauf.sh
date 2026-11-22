#!/bin/bash
# neben_lauf.sh LOG NEUSTARTS RAM_MB -- BEFEHL...  - Huelle eines Nebenjobs (JOB_KLASSE=neben, tools/job_start.sh), 22.11.2026.
# Startet BEFEHL in eigener Prozessgruppe (PID -> LOG.pid, damit tools/neben_bremse.py nur ihn beenden kann, nicht diese Huelle) und meldet das Ende:
#   rc des Befehls                         normal
#   rc 75 + Zeile 'NEBEN_VERDRAENGT ...'    von der Bremse beendet (Marke LOG.verdraengt) oder vom Kernel wegen MemoryMax/Speicher (memory.events oom_kill stieg)
# NEUSTARTS > 0: nach Verdraengung warten, bis MemAvailable >= RAM_MB + 1000 MiB (Pruefung alle 30 s, hoechstens 6 h), dann BEFEHL neu (bis zu NEUSTARTS mal).
# Der Befehl muss dafuer wiederholbar sein (Zwischenstaende/Ausgabe ueberschreiben) - Standard ist 0 (kein Neustart).
LOG="$1"; NEU="${2:-0}"; RAM="${3:-2000}"; shift 3; [ "$1" = "--" ] && shift
CGD="/sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)"
oomk() { awk '/^oom_kill / {print $2}' "$CGD/memory.events" 2>/dev/null || echo 0; }
versuch=0
bremse_zeilen() { [ -f "$LOG.bremse" ] && { echo "--- neben_bremse ($(grep -c 'Stufe' "$LOG.bremse") Stufenwechsel):"; grep 'Stufe' "$LOG.bremse" | tail -20; }; }
trap bremse_zeilen EXIT
while :; do
  rm -f "$LOG.verdraengt"; vor=$(oomk)
  setsid "$@" & P=$!; echo "$P" > "$LOG.pid"
  wait "$P"; rc=$?; nach=$(oomk); rm -f "$LOG.pid"
  grund=""
  [ -f "$LOG.verdraengt" ] && grund="von neben_bremse beendet ($(cat "$LOG.verdraengt" | tr -d '\n'))"
  [ -z "$grund" ] && [ "${nach:-0}" -gt "${vor:-0}" ] && grund="Kernel-OOM in der eigenen cgroup (MemoryMax), oom_kill $vor -> $nach"
  [ -z "$grund" ] && exit "$rc"
  echo "$(date +%FT%T) NEBEN_VERDRAENGT rc=$rc versuch=$versuch: $grund"
  [ "$versuch" -ge "$NEU" ] && exit 75
  versuch=$((versuch + 1)); t0=$(date +%s)
  until [ "$(awk '/^MemAvailable/ {printf "%d", $2/1024}' /proc/meminfo)" -ge $((RAM + 1000)) ]; do
    [ $(( $(date +%s) - t0 )) -gt 21600 ] && { echo "NEBEN_VERDRAENGT: 6 h kein Platz fuer Neustart"; exit 75; }
    sleep 30
  done
  echo "$(date +%FT%T) NEBEN_NEUSTART $versuch/$NEU (MemAvailable >= $((RAM + 1000)) MiB)"
done
