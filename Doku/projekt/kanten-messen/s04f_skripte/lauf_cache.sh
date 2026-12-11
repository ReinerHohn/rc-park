#!/bin/bash
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True OMP_NUM_THREADS=4
cd /media/oem/rcdaten/tmp/s04f_richtung
CACHE=/media/oem/rcdaten/tmp/s04e_pose/infos_o8_o4.pkl nice -n 15 /media/oem/scan/venv-seg/bin/python -W ignore -I messen_f.py /home/oem/git/rc-park/.claude/worktrees/agent-adef49653cd8bec75 /media/oem/rcdaten/tmp/s04f_richtung
echo "RC $?"
