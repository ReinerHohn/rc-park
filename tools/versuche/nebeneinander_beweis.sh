#!/bin/bash
# nebeneinander_beweis.sh SZENARIO [OUT]  - Beweis der Job-Klassen-Regelung mit SYNTHETISCHER Last (tools/versuche/lastprobe.py), 22.11.2026.
# Szenarien (Hauptjob H, Nebenjob N; Zahlen = belegte GB, Zufallsinhalt, jede Seite wird je Runde angefasst):
#   allein_h   H 9 GB allein (Bezugszeit)            allein_n   N 6 GB allein
#   A          H 9 + N 6, NEUE Regelung (JOB_KLASSE haupt/neben, Bremse)
#   B          H 9 -> waechst nach 40 s auf 12 + N 4, NEUE Regelung
#   CA / CB    wie A / B, HEUTIGE Regelung (beide Jobs nur MemoryHigh = Buchung, keine Klasse/Bremse; Buchungssperre umgangen = "Buchung von Hand gesenkt")
#   klein      H 2 + N 2, neue Regelung (Probelauf)
# Sicherheit: bricht ab, wenn ein rcpark-kette-* laeuft oder Gesamtlast > MemAvailable + halber SwapFree; jeder Lastprozess hat MemoryMax (Notbremse)
# und RuntimeMaxSec 900; Units heissen rcpark-lastprobe-*; eigene Buchungsdatei (die echten Buchungen bleiben unberuehrt).
# Ergebnis: OUT/<szenario>/{h.log,n.log,profil_*.csv,ergebnis.txt}
set -u
SZ="$1"; OUT="${2:-/media/oem/rcdaten/tmp/regelung_1122/beweis}"; T="$(cd "$(dirname "$0")/.." && pwd)"; D="$OUT/$SZ"; mkdir -p "$D"
LP="$T/versuche/lastprobe.py"; RB="$D/rb"; : > "$RB"; : > "${RB}_neben"
HG=9; NG=6; HW=""; NR=200; HR=120; HZ=12; LIM=""
case "$SZ" in A|CA) ;; B|CB) NG=4; HW="--wachsen-auf 12 --wachsen-nach-s 40"; NR=400;; klein) HG=2; NG=2;; allein_h) NG=0;; allein_n) HG=0;; allein_hB) NG=0; HW="--wachsen-auf 12 --wachsen-nach-s 40";;
  # Kleinversuche (Koordinator 22.11.: neben laufenden Jobs nur 2+2 GB): Rechnergrenze per JOB_RAM_LIMIT_MB=4000 auf "kleinen Rechner" gesetzt -> die BUCHUNG verdraengt
  kB|kCB|k_allein_h) HG=2; NG=2; HZ=3; HW="--wachsen-auf 3 --wachsen-nach-s 40"; NR=400; LIM=4000; [ "$SZ" = k_allein_h ] && NG=0; [ "$SZ" = kCB ] && LIM="";;   # kCB = heute: keine Klassen, keine Bremse, Grenze wirkt nicht
  *) echo "Szenario?"; exit 2;; esac
[ -n "$LIM" ] && export JOB_RAM_LIMIT_MB=$LIM
if systemctl --user list-units 'rcpark-kette-*' --no-legend --state=active | grep -q .; then echo "ABBRUCH: Kettenlauf aktiv"; exit 3; fi
AV=$(awk '/^MemAvailable/ {printf "%d", $2/1024}' /proc/meminfo); SF=$(awk '/^SwapFree/ {printf "%d", $2/1024}' /proc/meminfo)
MAXG=$(awk -v h="$HG" -v n="$NG" -v w="$HW" -v z="$HZ" 'BEGIN {m = h; if (w != "") m = z; print m + n}')
GRENZE=$(( AV + SF / 2 )); BRAUCHT=$(awk -v g="$MAXG" 'BEGIN {printf "%d", g * 1024}')
echo "MemAvailable $AV MiB, SwapFree $SF MiB, Last bis $BRAUCHT MiB, Grenze $GRENZE MiB" | tee "$D/ergebnis.txt"
[ "$BRAUCHT" -gt "$GRENZE" ] && { echo "ABBRUCH: Last ueber MemAvailable + halber Swap" | tee -a "$D/ergebnis.txt"; exit 3; }
for u in h n; do systemctl --user stop "rcpark-lastprobe-$u" "rcpark-lastprobe-$u-bremse" 2>/dev/null; systemctl --user reset-failed "rcpark-lastprobe-$u" 2>/dev/null; rm -f "$D/$u.log"*; done
export JOB_RAM_BUCHUNG="$RB" JOB_GPU_MB=0 JOB_OHNE_GPU_SPERRE=1 RCPARK_OHNE_GPU_WACHE=1 JOB_RUNTIME_MAX_S=900 RCPARK_DATEN_MIN_GB=1 JOB_CPU=alle
t0=$(date +%s)
if [ "$HG" != 0 ]; then
  HMG=$HG; [ -n "$HW" ] && HMG=$HZ; HMAX=$(( HMG * 1024 + 1500 ))
  if [ "${SZ:0:1}" = C ] || [ "${SZ:0:2}" = kC ]; then JOB_RAM_MB=$(( HMG * 1024 + 1000 )) JOB_MEMORY_MAX="${HMAX}M" bash "$T/job_start.sh" lastprobe-h "$D/h.log" python3 -I "$LP" --gb "$HG" --rampe-s 20 --runden "$HR" --pause-s 0.3 $HW >/dev/null
  else JOB_KLASSE=haupt JOB_RAM_MB=$(( HMG * 1024 + 1000 )) JOB_RAM_START_MB=$(( HG * 1024 + 500 )) JOB_MEMORY_MAX="${HMAX}M" bash "$T/job_start.sh" lastprobe-h "$D/h.log" env RCPARK_RAM_BUCHUNG="$RB" python3 -I "$LP" --gb "$HG" --rampe-s 20 --runden "$HR" --pause-s 0.3 --buchen $HW >/dev/null; fi
  systemd-run --user --unit rcpark-lastprobe-profil-h --collect -p RuntimeMaxSec=950 python3 -I "$T/speicher_profil.py" messen --unit rcpark-lastprobe-h --aus "$D/profil_h.csv" --takt 1 >/dev/null 2>&1
  sleep 5
fi
if [ "$NG" != 0 ]; then
  NMB=$(( NG * 1024 + 200 ))
  if [ "${SZ:0:1}" = C ] || [ "${SZ:0:2}" = kC ]; then JOB_OHNE_RAM_SPERRE=1 JOB_RAM_MB=$NMB JOB_MEMORY_MAX="$(( NG * 1024 + 1500 ))M" bash "$T/job_start.sh" lastprobe-n "$D/n.log" python3 -I "$LP" --gb "$NG" --rampe-s 20 --runden "$NR" --pause-s 0.2 >/dev/null
  else JOB_KLASSE=neben JOB_RAM_MB=$NMB JOB_NEBEN_MAX_MB=$(( NG * 1024 + 1500 )) bash "$T/job_start.sh" lastprobe-n "$D/n.log" python3 -I "$LP" --gb "$NG" --rampe-s 20 --runden "$NR" --pause-s 0.2 >/dev/null; fi
  systemd-run --user --unit rcpark-lastprobe-profil-n --collect -p RuntimeMaxSec=950 python3 -I "$T/speicher_profil.py" messen --unit rcpark-lastprobe-n --aus "$D/profil_n.csv" --takt 1 >/dev/null 2>&1
fi
# warten, bis beide fertig sind (hoechstens 16 min)
while [ $(( $(date +%s) - t0 )) -lt 960 ] && { systemctl --user is-active --quiet rcpark-lastprobe-h || systemctl --user is-active --quiet rcpark-lastprobe-n; }; do sleep 2; done
for u in h n; do
  [ -f "$D/$u.log" ] || continue
  echo "$u: $(grep -E '^FERTIG|JOB_ENDE|NEBEN_VERDRAENGT|NEBEN_NEUSTART' "$D/$u.log" | tr '\n' ' ')" | tee -a "$D/ergebnis.txt"
  grep -c 'Stufe' "$D/$u.log.bremse" 2>/dev/null | sed 's/^/  Bremse-Stufenwechsel: /' | tee -a "$D/ergebnis.txt"
  grep -E 'Stufe [0-9]->' "$D/$u.log.bremse" 2>/dev/null | cut -c12-200 | head -12 | tee -a "$D/ergebnis.txt"
done
for u in h n; do [ -f "$D/profil_$u.csv" ] && awk -F, -v u=$u 'NR > 1 {if ($3 > a) a = $3; if ($5 > s) s = $5; if (m == "" || $10 < m) m = $10; if ($6 > p) p = $6} END {print "  " u ": anon max " a " MiB, swap max " s " MiB, MemAvailable min " m " MiB, PSI some max " p}' "$D/profil_$u.csv" | tee -a "$D/ergebnis.txt"; done
journalctl -k --since "@$t0" --no-pager -q 2>/dev/null | grep -iE "oom|killed process" | head -5 | tee -a "$D/ergebnis.txt"
echo "Dauer gesamt $(( $(date +%s) - t0 )) s" | tee -a "$D/ergebnis.txt"
