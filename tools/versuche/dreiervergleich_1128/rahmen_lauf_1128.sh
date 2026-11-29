#!/bin/bash
# Rahmenpruefung Dreiervergleich 28.11.2026: V3 (neu + 20.11.), Bestand 25.11., Kette 1128i gegen die dichte Wolke schwabentor-1122.
set -eu
H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd); HAUPT=${HAUPT:-/home/oem/git/rc-park}
O=${O:-/media/oem/rcdaten/tmp/dreiervergleich_1128}; mkdir -p "$O/stl"
nice -n 10 /media/oem/scan/venv-seg/bin/python -I "$H/rahmen_pruefen.py" \
  --wolke /media/oem/scan/rc-park_daten/schwabentor-1122/wolke_anzeige/punkte_modell_schwabentor-1122.npy \
  --stl v3="$HAUPT/modelle/stl/schwab_v3_1-87.stl" \
  --stl v3_1120=/media/oem/rcdaten/tmp/stl_staende/schwab_v3_handmodell_20261120.stl \
  --stl bestand=/media/oem/rcdaten/rc-park_bestand/schwabentor-1122/2026-11-25_0227/schwabentor-1122_1-87.stl \
  --stl k1128i=/media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1128i_2026-11-28_2203.stl \
  --aus "$O/rahmen.json" --ausgerichtet_dir "$O/stl"
