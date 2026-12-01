#!/bin/bash
# takt_deckel_loesen.sh - setzt scaling_max_freq sofort auf cpuinfo_max_freq zurueck, sobald ein Kern gedeckelt wird (Nutzer 01.12.2026 "2 GHz ist zu wenig").
# BEFUND (4 Stresstests 17:49-18:14): unter CPU-Last auf fast allen Kernen taucht nach ~14 s ein Deckel von 2,0 GHz auf (nicht Hitze: 62-78 C, nicht GPU, nicht thermald);
# Schreiber unbekannt (kein dmesg-Eintrag). Dieser Dienst loest den Deckel sofort; er zaehlt, wie oft er zurueckkommt (Journal) = Beleg fuer den Schreiber.
# Sicherheit: nur wenn CPU-Paket < TMAX (92 C) - darueber bleibt der Deckel (Hitzeschutz der Firmware nicht aushebeln).
# Braucht Root. Dienst: sudo bash tools/takt_deckel_loesen_installieren.sh. Test: bash tools/test_takt_deckel_loesen.sh (SYSROOT/TEMPFILE ueberschreibbar)
SYSROOT=${SYSROOT:-/sys/devices/system/cpu}; TMAX=${TMAX:-92}; T=${T:-0.5}; ZAEHLER=0
# ein Durchgang: schreibt cpuinfo_max -> scaling_max bei jedem gedeckelten Kern; gibt die Zahl der geloesten Kerne aus
loesen() { local n=0 d mx hw; for d in "$SYSROOT"/cpu[0-9]*/cpufreq; do
    mx=$(cat "$d/scaling_max_freq" 2>/dev/null) || continue; hw=$(cat "$d/cpuinfo_max_freq" 2>/dev/null) || continue
    [ -n "$mx" ] && [ -n "$hw" ] && [ "$mx" -lt "$hw" ] && { echo "$hw" > "$d/scaling_max_freq" && n=$((n+1)); }; done; echo "$n"; }
temp() { local h; if [ -n "$TEMPFILE" ]; then echo $(( $(cat "$TEMPFILE") / 1000 )); return; fi
  for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name 2>/dev/null)" = coretemp ] && { echo $(( $(cat $h/temp1_input) / 1000 )); return; }; done; echo 0; }
[ "${1:-}" = "--nur-funktion" ] && return 0 2>/dev/null
[ "$(id -u)" -eq 0 ] || { echo "bitte mit sudo starten"; exit 1; }
echo "takt_deckel_loesen: laeuft (TMAX $TMAX C, Takt $T s)"
while :; do
  if [ "$(temp)" -lt "$TMAX" ]; then n=$(loesen)
    if [ "$n" -gt 0 ]; then ZAEHLER=$((ZAEHLER+1)); echo "DECKEL GELOEST #$ZAEHLER: $n Kerne, CPU $(temp) C, $(date +%T)"; fi; fi
  sleep "$T"
done
