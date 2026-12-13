#!/bin/bash
# gepaart_messen.sh ALT.stl NEU.stl TAG AUSORDNER KURZKETTE/daten [objekt] - gepaarte Messung als gebuchter Job (GPU 2000 MiB, RAM 7500 MB) mit Warter, eine Ergebniszeile.
# Verwandt: tools/gepaart_messen.py. Das Platz-Tor von job_start.sh wird NICHT umgangen (Root >= 3 GB frei noetig, vorher tools/vorab_check.py).
# WICHTIG: als eigener Bash-Aufruf mit run_in_background=true starten (Warter-Waechter), die Ergebniszeile steht danach in der Logdatei und in AUS/gepaart_<TAG>.json.
set -u; R=$(cd "$(dirname "$0")/.." && pwd); [ $# -ge 5 ] || { echo "Aufruf: $0 ALT.stl NEU.stl TAG AUS DATEN [objekt]"; exit 2; }
LOG=/media/oem/scan/rc-park_daten/job_logs/gepaart-$3.log
JOB_GPU_MB=2000 JOB_RAM_MB=7500 bash "$R/tools/job_warten.sh" "gepaart-$3" "$LOG" /media/oem/scan/venv-seg/bin/python -I "$R/tools/gepaart_messen.py" "$1" "$2" --tag "$3" --aus "$4" --daten "$5" --repo "$R" ${RCPARK_DATEN_REPO:+--daten_repo "$RCPARK_DATEN_REPO"} ${6:+--objekt "$6"}
grep -h '^{' "$LOG" | tail -1
