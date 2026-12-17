#!/bin/bash
# Offline-Kettenabschnitt bauplan_loch_gewaende .. portal_profil + Generator auf der Kopie von kurz_20261217_102929 (P0-A Teil 3).
# Aufruf: EBENE=loch|wand ZWEI=dicht|innen|aussen seg.sh TAG   -> /media/oem/rcdaten/tmp/p0a_f04/stl_TAG.stl
set -eu
A=/media/oem/rcdaten/tmp/p0a_f04; cd $A/repo
D=/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261217_102929/daten
Z=$A/repo/modelle/schwabentor-1122; FA=$Z/audit/fenster_auto.json; ZJ=$Z/objekt.json; PY=/media/oem/scan/venv-seg/bin/python
cp $Z/audit/fenster_auto_vor_loch.json $FA
cp /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261217_102929/daten/fassade/elemente.json $A/fassade/elemente.json
$PY -W ignore -I $A/lg_lauf.py $FA $A/fassade $D/fassade_fein --oeffnungen $Z/audit/oeffnungen_aussen.json --oeffnungen_auto $Z/audit/oeffnungen_auto.json --objekt $ZJ | grep "SCHALTER\|^f04 tuer" | cut -c1-600
$PY -W ignore -I tools/oeffnung_bauart.py $FA $D/fassade_fein --bilder | tail -1 | cut -c1-200
$PY -W ignore -I tools/laibung_aus_fotos.py $FA $D/fassade_fein $ZJ | tail -1 | cut -c1-200
$PY -W ignore -I tools/sohlbank_aus_fotos.py $FA $D/fassade_fein $ZJ | tail -1 | cut -c1-200
$PY -W ignore -I tools/gewaende_vorderseite.py $FA $D/fassade_fein $ZJ | grep "f04 tuer" | cut -c1-400 || true
$PY -W ignore -I tools/portal_profil.py $FA $ZJ --daten $D | grep "f04 tuer" | cut -c1-400 || true
SCALE=87 MINMM=0.8 nice -n 5 ~/.venvs/rcpark/bin/python modelle/schwabentor-1122_gen.py > $A/gen_$1.log 2>&1
cp modelle/stl/schwabentor-1122_1-87.stl $A/stl_$1.stl; cp $FA $A/fenster_$1.json; cp $Z/elemente.json $A/elemente_$1.json
grep -o "f04 u 0.1[0-9][^\"]*" $Z/elemente.json | sort -u | cut -c1-300
echo SEG_FERTIG $1
