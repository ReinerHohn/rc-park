#!/usr/bin/env bash
# test_job_start_ram_gemessen.sh - RAM-Buchung zaehlt laufende Jobs mit gemessener Spitze x 1,5 statt Vollbuchung (07.12.2026,
# Haenger 1 h: Messjob buchte 6500 MiB, Spitze 1,3 GB, Kurzkette wartete). Synthetisch, ohne systemd-Job (RAM_PEAK_TEST).
# Aufruf: bash tools/test_job_start_ram_gemessen.sh   rc 0 = alles gruen
cd "$(dirname "$0")/.." || exit 2
F=0; ok(){ if [ "$1" = "$2" ]; then echo "  ok     $3 ($1)"; else echo "  FEHLER $3: ist $1, soll $2"; F=$((F+1)); fi; }
eval "$(sed -n '/^ram_wirksam() {/,/^}/p' tools/job_start.sh)"
type ram_wirksam >/dev/null 2>&1 || { echo "FEHLER ram_wirksam fehlt in job_start.sh"; exit 1; }
J=100000; GB=1073741824
ok "$(RAM_PEAK_TEST=$((GB*13/10)) ram_wirksam x 6500 $((J-700)) $J)" 1996 "laeuft 700 s, Spitze 1,3 GB -> 1,5 x Spitze statt 6500"
ok "$(RAM_PEAK_TEST=$((GB*13/10)) ram_wirksam x 6500 $((J-100)) $J)" 6500 "erst 100 s alt -> volle Buchung (Spitze noch nicht aussagekraeftig)"
ok "$(RAM_PEAK_TEST=$((GB*6)) ram_wirksam x 6500 $((J-700)) $J)" 6500 "Spitze x 1,5 ueber Buchung -> nie erhoehen"
ok "$(RAM_PEAK_TEST=$((GB/10)) ram_wirksam x 6500 $((J-700)) $J)" 1000 "winzige Spitze -> mindestens 1000 MiB"
ok "$(RAM_PEAK_TEST=abc ram_wirksam x 6500 $((J-700)) $J)" 6500 "keine Messung -> volle Buchung"
ok "$(JOB_RAM_GEMESSEN=0 RAM_PEAK_TEST=$((GB*13/10)) ram_wirksam x 6500 $((J-700)) $J)" 6500 "abschaltbar mit JOB_RAM_GEMESSEN=0"
[ "$F" = 0 ] && echo "alle ok" || echo "FEHLER ($F)"; exit $((F > 0))
