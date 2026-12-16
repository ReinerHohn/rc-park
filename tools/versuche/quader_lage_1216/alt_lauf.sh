#!/bin/bash
# alter Code (HEAD quader_raster) fuer gepaarte Messung; Argument: Wand (w05, w00, w07)
W=${1:-w05}
WT=/home/oem/git/rc-park/.claude/worktrees/agent-a7e0ac2583a94dd0e
S=/tmp/claude-29999/s/679559159377/scratchpad/alt
RUN=/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602
cp $WT/tools/stein_oberflaeche.py $S/
cd $S && PYTHONPATH=$WT/tools nice -n 15 ~/.venvs/rcpark/bin/python -W ignore stein_oberflaeche.py $RUN/repo/modelle/schwabentor-1122/relief/${W}_misch.npz $RUN/daten/fassade_fein --kameras $RUN/repo/modelle/schwabentor-1122/messprotokoll --aus /media/oem/rcdaten/tmp/quader_lage_1216/alt >/dev/null 2>&1
echo rc $?
