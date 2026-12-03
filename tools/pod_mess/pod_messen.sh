#!/bin/bash
# pod_messen.sh - Foto-F1 (dreiervergleich.py) auf dem Runpod-Messplatz statt auf dem lokalen Rechenplatz. Lokal wird NICHT gerechnet (nur rsync).
# Aufruf: pod_messen.sh --objekt <objekt.json> --aus <lokaler Ausgabeordner> [--werkzeug <tools-Ordner>] [--par N] [--saat <Ordner>] [--messen a,b] [--warten SEK]
#             --stl name=pfad [--stl ...] -- <uebrige dreiervergleich-Argumente, z. B. --sigma_ref k1128i --nur_zonen dachflaeche,traufe --fotos_alle_zonen --vereinigt_aus _keins>
#   --werkzeug  tools-Ordner des Worktrees, dessen Code messen soll (Standard /home/oem/git/rc-park/tools)
#   --saat      Ordner mit zonen.json, sigma/, teile/_vereinigt (Standard Dreiervergleich 28.11.); nur wenn --aus noch kein zonen.json hat
#   --messen    nur diese Namen messen (Standard: alle --stl); die Auswertung braucht mess_<name>.json fuer ALLE --stl
#   --stoermaske <Ordner>  mit Stoermaske messen (<Ordner>/<objekt>/<foto>.png, z. B. .../pod_mess_1129/stoermasken); eigene Metrik, nie mit Laeufen ohne Maske mischen
#   --par       Messprozesse nebeneinander (Standard 4; gemessen 29.11., siehe LIESMICH.md)
# Pfade auf dem Pod = dieselben absoluten Pfade wie lokal (/media/oem und /home/oem zeigen dort auf /workspace/mess1129/wurzel, bleibt auf dem Volume).
# Ende: letzte Zeile "JOB_ENDE rc=<n>" in <aus>/pod_messen.log (0 = gemessen + gespiegelt). Zugang: pod.env neben diesem Skript (POD_HOST, POD_PORT; kein Geheimnis).
set -u
HIER=$(cd "$(dirname "$0")" && pwd); . "$HIER/pod.env"
WERK=/home/oem/git/rc-park/tools; SAAT=/media/oem/rcdaten/tmp/dreiervergleich_1128/lauf; PAR=4; OBJ=; AUS=; MESSEN=; WARTEN=5400; STM=; STLA=(); GEM=()
while [ $# -gt 0 ]; do case "$1" in
  --objekt) OBJ=$(realpath -s "$2"); shift 2;; --aus) AUS=$(realpath -ms "$2"); shift 2;; --werkzeug) WERK=$(realpath -s "$2"); shift 2;; --par) PAR=$2; shift 2;;
  --saat) SAAT=$2; shift 2;; --messen) MESSEN=$2; shift 2;; --warten) WARTEN=$2; shift 2;; --stoermaske) STM=$(realpath -s "$2"); shift 2;; --stl) STLA+=("$2"); shift 2;; --) shift; GEM=("$@"); break;;
  *) echo "unbekannt: $1"; exit 2;; esac; done
[ -n "$OBJ" ] && [ -n "$AUS" ] && [ ${#STLA[@]} -gt 0 ] || { sed -n 2,9p "$0"; exit 2; }
mkdir -p "$AUS/_pod" "$AUS/teile" "$AUS/sigma"; LOG=$AUS/pod_messen.log
exec > >(tee -a "$LOG") 2>&1
ende() { echo "$(date '+%F %T') JOB_ENDE rc=$1"; sleep 0.3; exit $1; }
SSHO="-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=20 -o ServerAliveInterval=30 -p $POD_PORT"
pod() { ssh $SSHO root@$POD_HOST "$@"; }
T0=$(date +%s); echo "$(date '+%F %T') pod_messen START aus=$AUS par=$PAR"
# Saat wie dv_lauf.sh (gleiche Zonen, gleiche Fotokanten, gleicher Bildbereich)
[ -f "$AUS/zonen.json" ] || cp "$SAAT/zonen.json" "$AUS/" || ende 2
[ -f "$AUS/sigma/ref.stl" ] || cp -r "$SAAT/sigma/." "$AUS/sigma/"
[ -d "$AUS/teile/_vereinigt" ] || cp -r "$SAAT/teile/_vereinigt" "$AUS/teile/"
NAMEN=(); STLP=(); : > "$AUS/_pod/stl.args"
for e in "${STLA[@]}"; do n=${e%%=*}; p=$(realpath -s "${e#*=}"); NAMEN+=("$n"); STLP+=("$p"); printf -- '--stl\n%s=%s\n' "$n" "$p" >> "$AUS/_pod/stl.args"; done
if [ -n "$MESSEN" ]; then tr ',' '\n' <<< "$MESSEN" > "$AUS/_pod/namen"; else printf '%s\n' "${NAMEN[@]}" > "$AUS/_pod/namen"; fi
ERG=ergebnis; : > "$AUS/_pod/gem.args"; i=0
while [ $i -lt ${#GEM[@]} ]; do
  if [ "${GEM[$i]}" = "--ergebnis_name" ]; then ERG=${GEM[$((i + 1))]}; i=$((i + 2)); continue; fi
  printf '%s\n' "${GEM[$i]}" >> "$AUS/_pod/gem.args"; i=$((i + 1)); done
echo "$WERK" > "$AUS/_pod/tools"; echo "$OBJ" > "$AUS/_pod/objekt"; echo "$PAR" > "$AUS/_pod/par"; echo "$ERG" > "$AUS/_pod/ergebnis_name"
cp "$HIER/pod_lauf.sh" "$AUS/_pod/pod_lauf.sh"; cp "$HIER/dv_stm.py" "$AUS/_pod/"; printf "%s" "$STM" > "$AUS/_pod/stoermaske"; rm -f "$AUS/_pod/lauf.log"
# 03.12.2026: Wolken-Verdeckung (teil_fotoform liest RCPARK_WOLKE_VERDECKUNG) lokal gesetzt -> auch auf dem Pod (Standard-Wolke lot2 ist eine Kaufhaus-Wolke, fremde Objekte: aus)
printf "%s" "${RCPARK_WOLKE_VERDECKUNG:-}" > "$AUS/_pod/wolke_verdeckung"
python3 -I "$HIER/dateiliste.py" "$OBJ" "$AUS" "$WERK" "${STLP[@]}" > "$AUS/_pod/hoch.txt" || { echo "FEHLER Dateiliste (siehe FEHLT oben)"; ende 3; }
[ -z "$STM" ] || echo "$STM" >> "$AUS/_pod/hoch.txt"
# Pod einrichten (jedes Mal, billig): Pfad-Spiegel auf dem Volume, Temp auf der Pod-Platte, Umgebung vorhanden?
pod 'set -e; if [ -d /media/oem ] && [ ! -L /media/oem ]; then echo "FEHLER: /media/oem ist auf dem Pod ein echter Ordner statt der Verknuepfung aufs Volume (ein rsync OHNE -K hat sie ersetzt, 29.11. 13:23) - Daten landen auf der Pod-Platte. Heilen: LIESMICH.md"; exit 9; fi; W=/workspace/mess1129/wurzel; mkdir -p $W/media/oem/scan $W/home/oem /media /root/tmp_mess
     [ -L /media/oem ] || ln -sfn $W/media/oem /media/oem; [ -L /home/oem ] || ln -sfn $W/home/oem /home/oem
     [ -L $W/media/oem/scan/rc-park_tmp ] || ln -sfn /root/tmp_mess $W/media/oem/scan/rc-park_tmp
     [ -x /workspace/venv_mess/bin/python ] || { echo "venv_mess fehlt (LIESMICH.md: Umgebung)"; exit 9; }' || { echo "FEHLER: Pod nicht erreichbar/eingerichtet (pod.env pruefen: get-pod -> ssh.direct)"; ende 9; }
# Ausgabeordner auf die schnelle Pod-Platte (Netz-Volume: 780 kleine Bilder spiegeln = 3,5 min); Ergebnis liegt danach ohnehin lokal
pod "[ -e '$AUS' ] || { mkdir -p '/root/aus$AUS' \"\$(dirname '$AUS')\" && ln -sfn '/root/aus$AUS' '$AUS'; }; rm -f '$AUS/_pod/lauf.log'" 2>/dev/null
# gleiche STL (Inhalt) nur einmal hochladen: Ablage auf dem Volume /workspace/mess1129/stl_sha/<sha1>.stl (50 MB = ~45 s ueber WLAN)
for p in "${STLP[@]}"; do echo "$(sha1sum "$p" | cut -c1-40) $p"; done > "$AUS/_pod/stl_sha.txt"
pod 'mkdir -p /workspace/mess1129/stl_sha; while read h p; do s=/workspace/mess1129/stl_sha/$h.stl; if [ -f $s ]; then mkdir -p "$(dirname "$p")"; ln -sfn $s "$p"; echo "$p"; fi; done' < "$AUS/_pod/stl_sha.txt" > "$AUS/_pod/stl_vorhanden.txt"
grep -vxFf "$AUS/_pod/stl_vorhanden.txt" "$AUS/_pod/hoch.txt" > "$AUS/_pod/hoch2.txt"; echo "STL schon auf dem Pod: $(wc -l < "$AUS/_pod/stl_vorhanden.txt") von ${#STLP[@]}"
t=$(date +%s)
# 4 parallele Stroeme (ein ssh-Strom 1,2-1,7 MB/s, Leitung ~2,8-3,0 MB/s; 29.11.): Eintraege in Dateien aufloesen, Liste teilen, je Teil ein rsync
tr '\n' '\0' < "$AUS/_pod/hoch2.txt" | xargs -0 -r -I{} find -L {} -type f ! -path '*__pycache__*' ! -path '*/_dv_*' ! -name pod_messen.log 2>/dev/null > "$AUS/_pod/hoch_dateien.txt"
rm -f "$AUS/_pod"/hoch.teil.*; split -n r/4 "$AUS/_pod/hoch_dateien.txt" "$AUS/_pod/hoch.teil."; hrc=0; hp=()
for f in "$AUS/_pod"/hoch.teil.*; do rsync -tzLK --no-owner --no-group --relative --files-from="$f" -e "ssh $SSHO" / root@$POD_HOST:/ & hp+=($!); done
for p in "${hp[@]}"; do wait $p || hrc=1; done
[ $hrc = 0 ] || { echo "FEHLER Hochladen"; ende 10; }
pod 'while read h p; do s=/workspace/mess1129/stl_sha/$h.stl; [ -e $s ] || cp "$p" $s; done' < "$AUS/_pod/stl_sha.txt"
echo "$(date '+%F %T') hochgeladen ($(( $(date +%s) - t )) s)"
pod "nohup setsid bash '$AUS/_pod/pod_lauf.sh' '$AUS' > /dev/null 2>&1 < /dev/null &"
# EINMALIGER Warter mit Ende-Marke und Zeitlimit
timeout $WARTEN ssh $SSHO root@$POD_HOST "until grep -q JOB_ENDE '$AUS/_pod/lauf.log' 2>/dev/null; do sleep 10; done"; wrc=$?
rsync -rt --exclude=pod_lauf.sh -e "ssh $SSHO" "root@$POD_HOST:$AUS/" "$AUS/" || { echo "FEHLER Spiegeln"; ende 11; }
[ $wrc = 0 ] || { echo "FEHLER: Zeitlimit $WARTEN s, Pod-Lauf laeuft evtl. noch ($AUS/_pod/lauf.log)"; ende 12; }
cat "$AUS/_pod/lauf.log"; echo "--- Zeiten:"; cat "$AUS/_pod/zeiten.txt" 2>/dev/null
prc=$(sed -n 's/.*JOB_ENDE rc=\([0-9]*\).*/\1/p' "$AUS/_pod/lauf.log" | tail -1)
echo "$(date '+%F %T') gespiegelt: $(ls "$AUS"/mess_*.json 2>/dev/null | wc -l) Messungen, $(find "$AUS/bilder" -type f 2>/dev/null | wc -l) Bilder, gesamt $(( $(date +%s) - T0 )) s"
ende ${prc:-13}
