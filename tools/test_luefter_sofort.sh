#!/bin/bash
# Test der Entscheidung von luefter_sofort.sh (rein, ohne Root/Hardware): Last oder Hitze -> voll, sonst nicht.
cd "$(dirname "$0")/.."; . tools/luefter_sofort.sh --nur-funktion
f=0; chk() { [ "$(voll_noetig $1 $2 $3 $4)" = "$5" ] || { echo "FEHLER voll_noetig $1 $2 $3 $4 erwartet $5"; f=1; }; }
chk 5 0 45 40 0     # leer + kuehl: Automatik
chk 95 0 62 45 1    # CPU-Last: SOFORT voll, auch bei noch kuehler CPU (Kern des Fixes)
chk 3 80 45 48 1    # GPU-Last
chk 3 0 61 40 1     # CPU heiss
chk 3 0 40 56 1     # GPU heiss
chk 19 14 59 54 0   # knapp unter allen Schwellen
[ $f = 0 ] && echo "luefter_sofort: Entscheidung ok (6 Faelle)"; exit $f
