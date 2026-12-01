#!/bin/bash
# Test: synthetischer sysfs-Baum, 4 Kerne, 2 gedeckelt -> loesen() setzt sie auf cpuinfo_max und meldet 2; zweiter Durchgang 0.
cd "$(dirname "$0")/.."; D=$(mktemp -d); trap 'rm -rf "$D"' EXIT; SYSROOT=$D
for i in 0 1 2 3; do mkdir -p $D/cpu$i/cpufreq; echo 5500000 > $D/cpu$i/cpufreq/cpuinfo_max_freq; echo 5500000 > $D/cpu$i/cpufreq/scaling_max_freq; done
echo 2000000 > $D/cpu1/cpufreq/scaling_max_freq; echo 2000000 > $D/cpu3/cpufreq/scaling_max_freq
. tools/takt_deckel_loesen.sh --nur-funktion; f=0
n1=$(loesen); n2=$(loesen); v=$(cat $D/cpu3/cpufreq/scaling_max_freq)
[ "$n1" = 2 ] || { echo "FEHLER erster Durchgang loeste $n1 statt 2"; f=1; }
[ "$n2" = 0 ] || { echo "FEHLER zweiter Durchgang loeste $n2 statt 0"; f=1; }
[ "$v" = 5500000 ] || { echo "FEHLER cpu3 steht auf $v"; f=1; }
echo 95000 > $D/t; TEMPFILE=$D/t; [ "$(temp)" = 95 ] || { echo "FEHLER temp"; f=1; }
[ $f = 0 ] && echo "takt_deckel_loesen: ok (2 Kerne geloest, danach 0, Temperaturquelle)"; exit $f
