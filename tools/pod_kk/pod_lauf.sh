#!/bin/bash
# pod_lauf.sh - AUF DEM POD (07.12.2026, tools/pod_kurzkette.sh): Pod herrichten + EINE Kurzkette mit Datei-Spur rechnen. Volume unter /media/oem.
# Aufruf (per ssh, nohup): bash /root/kk/pod_lauf.sh <stand> <repo> <ziel> <fotos> [kurzkette-Zusatzargumente...]
# Liest /root/kk/{manifest.jsonl,manifest_kopf.json,herrichten.py,spur_pruefen.py}. Log /root/kk/pod_lauf.log, letzte Zeile "JOB_ENDE rc=<n>".
# rc: 0 Kurzkette gruen; sonst rc der Kurzkette (5 rot, 2 verweigert, 1 Absturz) bzw. 40 Image ohne python3.12, 41 apt, 4/5 herrichten, 6 Attrappe gelesen.
# Zeiten je Abschnitt in /root/kk/zeiten.txt (abschnitt sekunden).
set -u
K=/root/kk; L=$K/pod_lauf.log; STAND=$1; REPO=$2; ZIEL=$3; FOTOS=$4; shift 4
exec >> "$L" 2>&1
z() { echo "$1 $(( $(date +%s) - $2 ))" >> $K/zeiten.txt; }
ende() { echo "$(date '+%F %T') JOB_ENDE rc=$1"; exit "$1"; }
echo "$(date '+%F %T') POD_LAUF START stand=$STAND repo=$REPO"; nproc; free -g | sed -n 2p; nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
[ -x /usr/bin/python3.12 ] || { echo "FEHLER: Image ohne /usr/bin/python3.12 (venvs zeigen darauf)"; ende 40; }
/usr/bin/python3.12 -V
t=$(date +%s)
NOETIG=""; for b in strace rsync git pgrep tar; do command -v $b > /dev/null || NOETIG="$NOETIG $b"; done
[ -f /usr/lib/x86_64-linux-gnu/libGL.so.1 ] || NOETIG="$NOETIG libgl1"; [ -f /usr/lib/x86_64-linux-gnu/libglib-2.0.so.0 ] || NOETIG="$NOETIG libglib2.0-0"
# Systembibliotheken der ersetzten dist-packages (manifest_kopf 'apt', lokal per ldd + dpkg -S; 08.12.: PIL ohne libimagequant)
for p in $(python3 -I -c "import json; print(' '.join(json.load(open('$K/manifest_kopf.json')).get('apt') or []))"); do
  dpkg -s "$p" > /dev/null 2>&1 || SYSLIB="${SYSLIB:-} $p"; done
if [ -n "$NOETIG" ]; then P=$(echo "$NOETIG" | sed 's/pgrep/procps/'); echo "apt:$P"
  { apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq $P; } > $K/apt.log 2>&1 || { tail -5 $K/apt.log; echo "FEHLER: apt$P"; ende 41; }; fi
if [ -n "${SYSLIB:-}" ]; then n=$(echo $SYSLIB | wc -w); echo "apt Systembibliotheken: $n"   # weich: Mint-eigene Namen fehlen in Ubuntu -> einzeln, laut
  { [ -n "$NOETIG" ] || apt-get update -qq; DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends $SYSLIB; } >> $K/apt.log 2>&1 || {
    f=0; for p in $SYSLIB; do DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends "$p" >> $K/apt.log 2>&1 || { f=$((f+1)); echo "WARNUNG apt: $p nicht installierbar"; }; done
    echo "WARNUNG: $f von $n Systembibliotheks-Paketen fehlen"; }; fi
z apt $t; t=$(date +%s)
# Volume unter /vol, /media/oem LOKAL (Kopien, mtime ns exakt): MooseFS speichert mtime nur in ganzen Sekunden -> Fingerabdruecke der Stand-Huelle
# passten nicht (08.12. CPU-Probe: HUELLE OFFEN, 4309 Verweise). POD_VOLM=/media/oem = alter Weg (Volume direkt).
VOLM=${POD_VOLM:-/vol}; UML=(); [ "$VOLM" != /media/oem ] && UML=(--vol "$VOLM" --umlenken /media/oem)
mkdir -p /home/oem /media/oem "$VOLM/_pod_kk/pakete"; mountpoint -q "$VOLM" || echo "WARNUNG: $VOLM ist kein Einhaengepunkt (Volume?)"
python3 -I $K/herrichten.py --manifest $K/manifest.jsonl --kopf $K/manifest_kopf.json --pakete "$VOLM/_pod_kk/pakete" --bericht $K/herrichten.json --attrappen $K/attrappen.txt "${UML[@]}"
hr=$?; z herrichten $t; [ $hr = 0 ] || ende $hr
# Umgebung wie der lokale Job (HOME/USER oem, deutsche Zeit, git ohne Besitzer-Sperre, Speicherbuchung wie job_start)
export HOME=/home/oem USER=oem LOGNAME=oem TZ='CET-1CEST,M3.5.0,M10.5.0/3' LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0='*'
# gesamtkette.platte_fehler verlangt einen Einhaengepunkt fuer die Datenplatte (lokal /media/oem/scan); auf dem Pod ist /media/oem/scan ein Ordner
# der Pod-Platte (80 GB) -> Pruefung auf den echten Einhaengepunkt $VOLM lenken (RCPARK_DATEN wird NUR dort gelesen; Pfade bleiben gleich). 08.12. rc 2.
export RCPARK_DATEN=$VOLM
export RCPARK_RAM_MB=${RCPARK_RAM_MB:-11000} RCPARK_GPU_MB=${RCPARK_GPU_MB:-6000} RCPARK_JOB=pod-kurzkette RCPARK_TEILBAU_RESERVE_GB=${RCPARK_TEILBAU_RESERVE_GB:-2}
export PATH=/home/oem/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
# Kurzkette-Ausgabe (Kopie des Standes, ~6 GB je Lauf) auf die Pod-Platte statt aufs Volume (Quota 100 GB, 07.12.): gleicher Pfad, Verknuepfung
KW=/media/oem/rcdaten/rc-park_kurzkette; mkdir -p /root/kk_wurzel "$(dirname $KW)"
if [ ! -L $KW ]; then [ -e $KW ] && mv $KW $KW.alt_$(date +%s); ln -s /root/kk_wurzel $KW; fi
cd "$REPO" || ende 42
git -C "$REPO" rev-parse HEAD || { echo "FEHLER: git im Repo nicht lesbar"; ende 43; }
if [ "${KK_PROBE:-0}" = 1 ]; then   # Probe (CPU-Pod, Dummy vor dem teuren Lauf): Importe, git, Huelle des Standes auf dem Pod
  /media/oem/scan/venv-seg/bin/python -I -c "import numpy, scipy, cv2, torch, trimesh; print('venv-seg ok', numpy.__version__, cv2.__version__, torch.__version__)" || ende 44
  /home/oem/.venvs/rcpark/bin/python -I -c "import numpy, trimesh; print('rcpark ok', numpy.__version__, trimesh.__version__)" || ende 44
  git -C "$REPO" status --porcelain -- tools | head -5; echo "git status rc ${PIPESTATUS[0]}"
  /media/oem/scan/venv-seg/bin/python -I -c "
import sys; sys.path.insert(0, 'tools'); import bauteil_schleife as BS
ok, z = BS.huelle_pruefen('$STAND'); print('HUELLE', 'geschlossen' if ok else 'OFFEN'); print('\n'.join(z[:12]))
sys.exit(0 if ok else 45)"; ende $?
fi
t=$(date +%s)
strace -f --seccomp-bpf -y -e trace=open,openat,creat,execve -o $K/spur.txt \
  /media/oem/scan/venv-seg/bin/python -u -I "$REPO/tools/kurzkette.py" lauf --ziel "$ZIEL" --stand "$STAND" --repo "$REPO" --fotos "$FOTOS" "$@" > $K/kurzkette.out 2>&1
krc=$?; z kurzkette $t; tail -n 12 $K/kurzkette.out | cut -c1-400
t=$(date +%s)
python3 -I $K/spur_pruefen.py $K/spur.txt --attrappen $K/attrappen.txt --aus $K/spur.json; src=$?; z spur $t
gzip -f $K/spur.txt
[ $src = 6 ] && { echo "ROT: Attrappe gelesen - Ergebnis nicht verwertbar (Datei fehlt im Hochladen)"; ende 6; }
ende $krc
