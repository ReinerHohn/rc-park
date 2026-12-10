#!/bin/bash
# gpu_wache.sh NAME LOG - waehrend Job rcpark-NAME laeuft: alle 60 s CPU-Last (cgroup cpu.stat) und GPU-Nutzung (nvidia-smi compute-apps) pruefen.
# > 4 Kerne im Mittel UND kein Prozess des Jobs auf der GPU (2 Messungen hintereinander) -> WARNUNG ins Job-Log + /media/oem/scan/rc-park_daten/gpu_warnungen.log.
# Lehre 2026-11-14 (Nutzer: "warum macht die GPU nichts?"): video_suchen.py lief mit OpenCV-SIFT auf 18 Kernen, GPU 0 % - zweimal am selben Tag
# unbemerkt. Die Wache meldet so etwas nach 2 min, statt dass der Nutzer es sieht. Gestartet automatisch von tools/job_start.sh (RCPARK_OHNE_GPU_WACHE=1 schaltet ab).
NAME="$1"; LOG="$2"; U="rcpark-$NAME"; WL=/media/oem/scan/rc-park_daten/gpu_warnungen.log
# 10.12.2026 (Befund WER170): Schnelltest-Einheiten (Name enthaelt 'schnelltest') sind Sammlungen vieler kleiner Pruefungen, kein Kettenwerkzeug zum Portieren;
# ihre GPU-Nutzung steuert tools/schnelltest.sh selbst (GPU-Warteschlange, flexible Pruefungen, tools/testgeraet.py). Keine Warnung, kein Befund. Test: tools/test_geraet_cpu_begruendet.py
case "$NAME" in *schnelltest*) exit 0;; esac
sleep 20
CG=$(systemctl --user show -p ControlGroup --value "$U" 2>/dev/null); D="/sys/fs/cgroup$CG"
[ -n "$CG" ] && [ -f "$D/cpu.stat" ] || exit 0
alt=$(awk '/usage_usec/ {print $2}' "$D/cpu.stat"); schlecht=0; gemeldet=0; stufe_alt=""
HIER="$(cd "$(dirname "$0")" && pwd)"
while systemctl --user is-active --quiet "$U"; do
  sleep 60
  [ -f "$D/cpu.stat" ] || break
  neu=$(awk '/usage_usec/ {print $2}' "$D/cpu.stat"); kerne=$(( (neu - alt) / 60000000 )); alt=$neu
  gpu=0
  for p in $(nvidia-smi --query-compute-apps=pid --format=csv,noheader 2>/dev/null); do grep -qx "$p" "$D/cgroup.procs" 2>/dev/null && gpu=1; done
  # Stufenwechsel setzt den Zaehler zurueck: Meldung nur, wenn BEIDE Messungen in DERSELBEN Stufe liegen (Lehre KET40 01.12.: 24-s-Stufe bekam die Last der Minuten davor)
  stufe=$(python3 -I "$HIER/gpu_wache_stufe.py" "$LOG" 2>/dev/null | cut -d" " -f1); [ -n "$stufe" ] || stufe="-"
  [ "$stufe" = "$stufe_alt" ] || schlecht=0; stufe_alt="$stufe"
  if [ "$kerne" -gt 4 ] && [ "$gpu" = 0 ]; then schlecht=$((schlecht + 1)); else schlecht=0; fi
  if [ "$schlecht" -ge 2 ] && [ "$gemeldet" = 0 ]; then
    # 03.12.2026: Werkzeug = erstes .py/.sh-Skript eines Job-Prozesses (Schluessel, wenn keine Kettenstufe bekannt)
    # 09.12.2026 (KET148): Werkzeug = Skript der BLATT-Prozesse (das, was rechnet), nicht das haeufigste Skript - sonst hiess jede Kurzketten-Meldung 'kurzkette.py'
    wz=$(python3 -I "$HIER/gpu_wache_stufe.py" --werkzeug "$D/cgroup.procs" 2>/dev/null)
    M="$(date +%FT%T) WARNUNG GPU-WACHE: $U stufe=$stufe werkzeug=${wz:--} rechnet auf ${kerne} CPU-Kernen ohne GPU - Werkzeug auf GPU umstellen (Nutzerregel), Job pruefen"
    echo "$M" >> "$LOG"; echo "$M" >> "$WL"; gemeldet=1
    # 03.12.2026 (Nutzer: "Ja, bau den Waechter ein"): zweite Meldung desselben Schluessels -> GPU-Befund PRIORITAET 1 in tools/befunde_status.json
    python3 -I "$HIER/gpu_wache_befund.py" "$WL" >> "$LOG" 2>&1
  fi
done
