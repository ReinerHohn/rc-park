#!/bin/bash
# Teillauf zum Dreiervergleich 28.11.2026: misst die STL in $1 (Komma-Liste) im selben Ordner, JE STL EIN EIGENER PROZESS.
# Grund (29.11. 00:06): ein Prozess fuer alle STL behielt die Netz-Caches jedes STL (foto_diff/teil_fotoform, Schluessel Pfad) -> 4,3 GB RSS + 14 GB Swap
# nach 3 STL, Swap voll. teil_fotoform setzt einen abgebrochenen Lauf ueber <mess>.tmp.teil fort.
# Start: tools/job_start.sh dreiervergleich <log> bash <dieses Skript> bestand,bestand_a
set -eu
H=$(cd "$(dirname "$0")" && pwd)
IFS=, read -ra L <<< "$1"
for nm in "${L[@]}"; do bash "$H/lauf_1128.sh" --nur_messen "$nm"; done
