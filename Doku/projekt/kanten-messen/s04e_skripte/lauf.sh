#!/bin/bash
export RCPARK_KANTEN_GUETE=/media/oem/rcdaten/tmp/m1c_kameras/kanten_guete4_cuda.json RCPARK_EINGABE_ZAEHLUNG=/media/oem/rcdaten/tmp/s04e_pose/eingabe_zaehlung.json
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2
cd /media/oem/rcdaten/tmp/s04e_pose
CUDA_VISIBLE_DEVICES= RENDER_CPU=1 nice -n 15 /media/oem/scan/venv-seg/bin/python -W ignore -I messen_e.py /home/oem/git/rc-park/.claude/worktrees/agent-a55123a105f5e8a43 /media/oem/rcdaten/tmp/s04e_pose
echo "RC $?"
