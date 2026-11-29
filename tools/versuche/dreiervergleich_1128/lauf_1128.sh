#!/bin/bash
# Dreiervergleich 28.11.2026 (Schwabentor): V3 roh + im Rahmen, Bestand 24.11. roh + im Rahmen, Kette 1128i - Foto-F1 je Zone, gleiche Fotos/Kameras/Bereiche.
# Vorher: rahmen_lauf_1128.sh (schreibt die ausgerichteten STL nach $O/stl). Start: tools/job_start.sh dreiervergleich <log> bash <dieses Skript>
set -eu
H=$(cd "$(dirname "$0")" && pwd); HAUPT=${HAUPT:-/home/oem/git/rc-park}; O=${O:-/media/oem/rcdaten/tmp/dreiervergleich_1128}
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
nice -n 10 /media/oem/scan/venv-seg/bin/python -W ignore -I "$H/dreiervergleich.py" --objekt "$HAUPT/modelle/schwabentor-1122/objekt.json" \
  --stl k1128i=/media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1128i_2026-11-28_2203.stl \
  --stl v3="$HAUPT/modelle/stl/schwab_v3_1-87.stl" --stl v3_a="$O/stl/v3_ausgerichtet.stl" \
  --stl bestand=/media/oem/rcdaten/rc-park_bestand/schwabentor-1122/2026-11-25_0227/schwabentor-1122_1-87.stl --stl bestand_a="$O/stl/bestand_ausgerichtet.stl" \
  --sigma_ref k1128i --aus "$O/lauf" "$@"
