#!/bin/bash
export RCPARK_KANTEN_GUETE=/media/oem/rcdaten/tmp/m1c_kameras/kanten_guete4_cuda.json RCPARK_EINGABE_ZAEHLUNG=/media/oem/rcdaten/tmp/s04f_richtung/eingabe_zaehlung.json
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True OMP_NUM_THREADS=4
cd /media/oem/rcdaten/tmp/s04f_richtung
LAUF=/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261210_230349 nice -n 15 /media/oem/scan/venv-seg/bin/python -W ignore -I messen_f.py /home/oem/git/rc-park/.claude/worktrees/agent-adef49653cd8bec75 /media/oem/rcdaten/tmp/s04f_richtung
echo "RC $?"
