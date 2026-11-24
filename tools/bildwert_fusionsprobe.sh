#!/bin/bash
# bildwert_fusionsprobe.sh PIPE OBJEKT_JSON AUSRICHTUNG_JSON BILDWERT_AUS [ZIEL]  -  Messung "reicht Stufe 1?" (tools/bildwert_stufen.py, 24.11.2026)
# Fusion aus VORHANDENEN Tiefenkarten (PIPE/dicht/stereo, nur gelesen, Spiegel-Workspace mit Symlinks unter ZIEL) fuer drei Bildmengen:
#   alle   = PIPE/dicht/stereo/fusion.cfg,  stufe1 = BILDWERT_AUS/stufe1.txt,  zufall = gleich viele Zufallsbilder (Saat 0) = NULLPROBE
# je Menge tools/teilfusion.py (wie pipeline_objekt Stufe schnell: min_num_pixels 3, 1600 px, photometric; OHNE Draht-/Quellfilter, fuer alle gleich),
# Wolke in den Modellrahmen (bildwert_stufen --in_modell), Formsitz (tools/formsitz.py --wolke) und Punkte/Belegung je Wand (bildwert_stufen --vergleich alle X).
# GRENZE: die Tiefenkarten wurden mit ALLEN Bildern als Quellbildern gerechnet - Stufe 1 allein (PatchMatch nur mit Stufe-1-Quellen) kann schlechter sein.
# Nur als Job (CPU, RAM ~5 GB):  JOB_GPU_MB=0 JOB_RAM_MB=6000 tools/job_start.sh bildwert-fusion LOG bash tools/bildwert_fusionsprobe.sh ...
set -u
PIPE=$1; OBJ=$2; AUSR=$3; BW=$4; ZIEL=${5:-/media/oem/scan/rc-park_tmp/bildwert/fusion}
HIER=$(cd "$(dirname "$0")" && pwd); PYC=/media/oem/scan/venv-colmap/bin/python; PYS=/media/oem/scan/venv-seg/bin/python
mkdir -p "$ZIEL"; ST="$PIPE/dicht/stereo"
grep -v '^__' "$ST/fusion.cfg" | grep -v '^ *$' > "$ZIEL/alle.txt"
cp "$BW/stufe1.txt" "$ZIEL/stufe1.txt"
N=$(wc -l < "$ZIEL/stufe1.txt")
$PYC -I -c "import random,sys; L=[l.strip() for l in open(sys.argv[1]) if l.strip()]; random.seed(0); print('\n'.join(sorted(random.sample(L,int(sys.argv[2])))))" "$ZIEL/alle.txt" "$N" > "$ZIEL/zufall.txt"
echo "Bilder: alle $(wc -l < "$ZIEL/alle.txt"), stufe1 $N, zufall $(wc -l < "$ZIEL/zufall.txt")"
for V in stufe1 zufall alle; do
  WS="$ZIEL/ws_$V"; mkdir -p "$WS/stereo"
  for x in images sparse; do [ -e "$WS/$x" ] || ln -s "$PIPE/dicht/$x" "$WS/$x"; done
  for x in depth_maps normal_maps patch-match.cfg; do [ -e "$WS/stereo/$x" ] || ln -s "$ST/$x" "$WS/stereo/$x"; done
  cp "$ZIEL/$V.txt" "$WS/stereo/fusion.cfg"
  if [ ! -s "$WS/fused.ply" ]; then
    t0=$(date +%s); $PYC -I "$HIER/teilfusion.py" "$WS" "$WS/fused.ply" --min_num_pixels 3 --max_image_size 1600 --input_type photometric 2>&1 | tail -3
    echo "FUSION $V: $(( $(date +%s) - t0 )) s"
  fi
  $PYC -I "$HIER/bildwert_stufen.py" --sparse "$PIPE/dicht/sparse" --ausrichtung "$AUSR" --in_modell "$WS/fused.ply" "$ZIEL/$V.npy" --aus "$ZIEL" | tail -1
  OMP_NUM_THREADS=4 $PYS -I "$HIER/formsitz.py" "$OBJ" --wolke "$ZIEL/$V.npy" --json "$ZIEL/formsitz_$V.json" --bild "$ZIEL/formsitz_$V.jpg" 2>&1 | tail -6
done
for V in stufe1 zufall; do
  $PYC -I "$HIER/bildwert_stufen.py" --sparse "$PIPE/dicht/sparse" --ausrichtung "$AUSR" --objekt "$OBJ" --vergleich "$ZIEL/alle.npy" "$ZIEL/$V.npy" --aus "$ZIEL/vergleich_$V" | head -30
done
echo "BILDWERT_FUSIONSPROBE_ENDE"
