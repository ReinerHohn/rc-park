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
HIER="$(cd "$(dirname "$0")" && pwd)"
# 11.12.2026 (Befund WER179): Messfenster, Zaehler und Zuordnung in gpu_wache_stufe.py --minute. Vorher nannte die Wache das Skript, das ZUM MELDEZEITPUNKT
# lief (Momentaufnahme der Blatt-Prozesse), und die Stufe aus dem Job-Log (bei Kurzketten immer '-'): 4x 'bogen_gewaende.py', gerechnet hatte
# durchfahrt_innen_fotos.py. Jetzt: Proben alle 5 s, CPU-Sekunden je Werkzeug im Fenster, Stufe aus dem Stufenlog (fd 1/2 der Job-Prozesse),
# Zaehler nur bei zwei Fenstern mit DEMSELBEN Werkzeug vorn (Nachfolger KET40), Meldung mit 'zuordnung=cpu-zeit'. Test: tools/test_gpu_wache_stufe.py
ZU="${XDG_RUNTIME_DIR:-/tmp}/rcpark_gpu_wache_$NAME.json"; echo '{}' > "$ZU"
while systemctl --user is-active --quiet "$U"; do
  [ -f "$D/cpu.stat" ] || break
  M=$(nice -n 15 python3 -I "$HIER/gpu_wache_stufe.py" --minute "$ZU" "$D" "$LOG" "$U" 2>/dev/null); rc=$?
  [ "$rc" = 3 ] && break
  [ "$rc" = 0 ] || { sleep 60; continue; }          # Werkzeug kaputt: nicht im Kreis drehen
  if [ -n "$M" ]; then
    echo "$M" >> "$LOG"; echo "$M" >> "$WL"
    # 03.12.2026 (Nutzer: "Ja, bau den Waechter ein"): zweite Meldung desselben Schluessels -> GPU-Befund PRIORITAET 1 in tools/befunde_status.json
    python3 -I "$HIER/gpu_wache_befund.py" "$WL" >> "$LOG" 2>&1
  fi
done
