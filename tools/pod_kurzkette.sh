#!/bin/bash
# pod_kurzkette.sh - EIN Befehl: GANZE Kurzkette (tools/kurzkette.py lauf) auf einem Runpod-Pod als ZWEITER RECHNER (Nutzer 07.12.2026: "RunPod als zweiter
# Rechner fuer ganze Kurzketten der Agenten"). Ergebnis gleich wie lokal: gleiche absolute Pfade (Volume = /media/oem), gleiche mtimes, gleiche venvs.
# Ablauf: (1) Dateiliste (tools/pod_kk/manifest.py: Stand, Repo, venvs, Bedarf aus der Stufen-Spur, Fingerabdruck-Pfade; Rest = Attrappe)
#   (2) NUR GEAENDERTES als tar-Pakete per S3 aufs Network-Volume ghhv7k1089 (tools/pod_kk/hochladen.py, Zustand je Volume)
#   (3) Pod anlegen (Volume unter /media/oem), Kostenbremse-Waechter, warten bis SSH  (4) tools/pod_kk/pod_lauf.sh: apt, herrichten (Pakete auspacken,
#   mtime_ns, Verknuepfungen, Attrappen), Kurzkette unter strace, Spur pruefen (Attrappe gelesen = ROT)  (5) kleinen Ergebnisteil des kurz_*-Ordners per rsync an
#   DENSELBEN lokalen Pfad (/media/oem/rcdaten/rc-park_kurzkette/<ziel>/kurz_*), Rest bleibt auf dem Volume  (6) Pod LOESCHEN (auch bei Fehler/Abbruch,
#   trap) + per `pod list` pruefen  (7) ENOENT-Pfade der Spur, die LOKAL existieren = Luecke im Hochladen (WARNUNG)  (8) Zeile in modelle/stufen_ort.json.
# Aufruf: tools/pod_kurzkette.sh --repo <worktree> [--stand <stand>] [--ziel schwabentor-1122] [--fotos 3] [--stufen_log <kurzkette.log>]
#           [--gpu "ID=PREIS_H,..."] [--max_usd 4] [--trocken | --nur_hochladen] [-- <weitere kurzkette-Argumente>]
#   --stand       Standard: neuester eingefrorener Stand (bauteil_schleife.neuester_stand)
#   --stufen_log  Bedarf nur fuer die Stufen dieses Kurzkette-Logs (schneller Erstupload); ohne: alle Stufen des Laufs, aus dem der Stand stammt
#   --gpu         Reihenfolge; Preis aus get-gpu-type (Secure, EU-RO-1) mitgeben, kein Preis = Abbruch. Guthaben vorher per MCP get-balance (CLI kann es nicht)
#   --trocken     Dateiliste + was hochzuladen waere, KEIN Upload, KEIN Pod
# Ende: <lauf>/pod_kurzkette.log letzte Zeile "JOB_ENDE rc=<n>", <lauf>/pod_kurzkette.json (Zeiten, MB, USD), <lauf> = /media/oem/rcdaten/rc-park_kurzkette/_pod/lauf_<zeit>
# rc: Kurzkette-rc (0 gruen, 5 rot, 2 verweigert, 1 Absturz) | 2 Aufruf | 3 Dateiliste | 4 Upload | 5 Pod-Start/SSH | 6 Attrappe gelesen | 7 Ergebnis nicht geholt
#     | 20 Pod nicht geloescht (laut!) | 30 Signal | 40-43 Pod-Umgebung (pod_lauf.sh)
# Schluessel nur aus ~/.runpod (api_key, rclone_env.sh), nie ausgegeben. Test: tools/test_pod_kurzkette.sh (falsches runpodctl/ssh/rclone, kein Geld).
set -u
HIER=$(cd "$(dirname "$0")" && pwd)
RPC=${RPC:-$HOME/.local/bin/runpodctl}; SSH=${POD_SSH:-ssh}; RSYNC=${POD_RSYNC:-rsync}; RCLONE=${POD_RCLONE:-$HIER/pod_kk/rclone_rp.sh}
IMAGE=${POD_IMAGE:-runpod/pytorch:2.2.0-cu1320-torch2150-ubuntu2404}; VOL=${POD_VOL:-ghhv7k1089}; DC=${POD_DC:-EU-RO-1}; CUDA=13.2
WURZEL=${RCPARK_KURZKETTE_WURZEL:-/media/oem/rcdaten/rc-park_kurzkette}
GPUS="NVIDIA A100 80GB PCIe=2.09"; MAXUSD=4; REPO=; STAND=; ZIEL=schwabentor-1122; FOTOS=3; SLOG=; TROCKEN=0; NURHOCH=0; ZUS=()
while [ $# -gt 0 ]; do case "$1" in
  --repo) REPO=$(realpath -s "$2"); shift 2;; --stand) STAND=$(realpath -s "$2"); shift 2;; --ziel) ZIEL=$2; shift 2;; --fotos) FOTOS=$2; shift 2;;
  --stufen_log) SLOG=$2; shift 2;; --gpu) GPUS=$2; shift 2;; --max_usd) MAXUSD=$2; shift 2;; --trocken) TROCKEN=1; shift;; --nur_hochladen) NURHOCH=1; shift;;
  --) shift; ZUS=("$@"); break;; *) echo "unbekannt: $1"; exit 2;; esac; done
[ -n "$REPO" ] && [ -d "$REPO/tools" ] || { sed -n 2,20p "$0"; exit 2; }
if [ -z "$STAND" ]; then STAND=$(cd "$REPO/tools" && python3 -I -c "import bauteil_schleife as B; print(B.neuester_stand('$ZIEL', B.WURZEL))" 2>/dev/null); fi
[ -f "$STAND/stand.json" ] || { echo "FEHLER: Stand '$STAND' ohne stand.json"; exit 2; }
IFS=, read -ra GL <<< "$GPUS"
for g in "${GL[@]}"; do python3 -c "import sys; float(sys.argv[1])" "${g##*=}" 2>/dev/null || { echo "FEHLER: kein Preis fuer '$g' (ID=PREIS_H aus get-gpu-type)"; exit 2; }; done
LAUF=${POD_LAUF_DIR:-$WURZEL/_pod/lauf_$(date +%Y%m%d_%H%M%S)}; mkdir -p "$LAUF"; LOG=$LAUF/pod_kurzkette.log; exec > >(tee -a "$LOG") 2>&1; TEE=$!
ZUSTAND=$WURZEL/_pod/hochgeladen_$VOL.json; ZUSATZ=${POD_ZUSATZ:-$WURZEL/_pod/zusatz_bedarf.txt}
POD_ID=; POD_ID_ALT=; T_START=0; T_SSH=0; WACHE=0; GPU_ID=; PREIS=0; T0=$(date +%s); H=; P=; declare -A ZT
SO=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=15 -o ServerAliveInterval=30)
rk() { RUNPOD_API_KEY=$(cat ~/.runpod/api_key 2>/dev/null) "$RPC" "$@"; }
pod_weg() {   # Pod loeschen + per Liste pruefen; idempotent
  [ -n "$POD_ID" ] || return 0
  local t=$(date +%s) i
  for i in 1 2 3; do rk pod delete "$POD_ID" > "$LAUF/loeschen.txt" 2>&1; sleep ${POD_LOESCH_PAUSE:-3}
    if ! rk pod list 2>/dev/null | grep -q "\"$POD_ID\""; then
      echo "$(date '+%F %T') Pod $POD_ID GELOESCHT (pod list ohne ihn, $(( $(date +%s) - t )) s)"; ZT[loeschen]=$(( $(date +%s) - t )); POD_ID=; return 0; fi; done
  echo "$(date '+%F %T') FEHLER: Pod $POD_ID nach 3 Versuchen noch in pod list - SOFORT von Hand loeschen (runpodctl pod delete $POD_ID)"; return 1; }
bericht() { local rc=$1 leb=0 usd=0
  [ "$T_START" != 0 ] && leb=$(( $(date +%s) - T_START )) && usd=$(python3 -c "print(round($leb/3600*$PREIS,3))")
  { printf '{"rc": %s, "pod_id": "%s", "gpu": "%s", "preis_h": %s, "pod_lebenszeit_s": %s, "usd": %s, "gesamt_s": %s, "stand": "%s", "repo": "%s"' \
      "$rc" "$POD_ID_ALT" "$GPU_ID" "$PREIS" "$leb" "$usd" "$(( $(date +%s) - T0 ))" "$STAND" "$REPO"
    for k in "${!ZT[@]}"; do printf ', "%s": "%s"' "$k" "${ZT[$k]}"; done; echo '}'; } > "$LAUF/pod_kurzkette.json"
  [ "$T_START" != 0 ] && echo "Pod-Lebenszeit ${leb} s, Kosten ~${usd} USD (Preis $PREIS USD/h, $GPU_ID)"; }
# 08.12.: kill nur der Waechter-Subshell liess ihr `sleep $MAXS` (Stunden) mit unserem stdout leben -> tee blieb haengen (Leck je Lauf). Kinder mit.
wache_weg() { [ "$WACHE" != 0 ] && { pkill -P "$WACHE" 2>/dev/null; kill "$WACHE" 2>/dev/null; }; WACHE=0; }
ende() { local rc=$1; wache_weg; pod_weg || rc=20
  bericht "$rc"; echo "$(date '+%F %T') JOB_ENDE rc=$rc"; exec >&- 2>&-; wait "$TEE" 2>/dev/null; exit "$rc"; }
trap 'echo "Abbruch (Signal)"; ende 30' INT TERM HUP
echo "$(date '+%F %T') pod_kurzkette START repo=$REPO ($(git -C "$REPO" rev-parse --short HEAD 2>/dev/null)) stand=$STAND ziel=$ZIEL lauf=$LAUF"
# (1) Dateiliste
t=$(date +%s); SL=(); [ -n "$SLOG" ] && SL=(--stufen_log "$SLOG")
python3 -I "$HIER/pod_kk/manifest.py" --stand "$STAND" --repo "$REPO" "${SL[@]}" --zusatz "$ZUSATZ" --aus "$LAUF" || { echo "FEHLER: Dateiliste"; ende 3; }
ZT[manifest_s]=$(( $(date +%s) - t ))
# (2) Hochladen (nur Geaendertes)
t=$(date +%s); TR=(); [ $TROCKEN = 1 ] && TR=(--trocken)
python3 -I "$HIER/pod_kk/hochladen.py" --manifest "$LAUF/manifest.jsonl" --zustand "$ZUSTAND" --ziel "rp:$VOL/_pod_kk/pakete" --rclone "$RCLONE" \
  --bericht "$LAUF/hochladen.json" --gross_mb "${POD_GROSS_MB:-16}" "${TR[@]}" || { echo "FEHLER: Hochladen (Zustand bleibt beim letzten vollstaendigen Paket; erneut aufrufen)"; ende 4; }
ZT[hoch_s]=$(( $(date +%s) - t )); ZT[hoch_mb]=$(python3 -I -c "import json; print(json.load(open('$LAUF/hochladen.json')).get('mb', 0))")
[ $TROCKEN = 1 ] && { echo "TROCKEN: kein Pod"; ende 0; }
[ $NURHOCH = 1 ] && { echo "NUR HOCHLADEN: kein Pod"; ende 0; }
# (3) Pod anlegen: GPUs der Reihe nach
for g in "${GL[@]}"; do GPU_ID=${g%=*}; PREIS=${g##*=}
  echo "$(date '+%F %T') Pod anlegen: $GPU_ID ($PREIS USD/h Secure, $DC, Volume $VOL unter /vol, /media/oem lokal, Image $IMAGE)"
  rk pod create --name "rcpark-kk-$(date +%m%d%H%M)" --image "$IMAGE" --gpu-id "$GPU_ID" --cloud-type SECURE --data-center-ids "$DC" --network-volume-id "$VOL" \
    --volume-mount-path /vol --container-disk-in-gb 80 --ports 22/tcp --min-cuda-version $CUDA > "$LAUF/anlegen.json" 2>&1
  POD_ID=$(python3 -I -c "import json,sys; print(json.load(open(sys.argv[1])).get('id',''))" "$LAUF/anlegen.json" 2>/dev/null)
  if [ -n "$POD_ID" ]; then T_START=$(date +%s); POD_ID_ALT=$POD_ID; break; fi
  echo "  nicht angelegt: $(head -c 300 "$LAUF/anlegen.json" | tr '\n' ' ')"; done
[ -n "$POD_ID" ] || { echo "FEHLER: keine der GPUs anlegbar (Bestand?)"; ende 5; }
MAXS=$(python3 -c "print(int(float('$MAXUSD')/float('$PREIS')*3600))"); echo "$(date '+%F %T') Pod $POD_ID angelegt; Kostenbremse: spaetestens nach $MAXS s geloescht"
( sleep "$MAXS"; echo "$(date '+%F %T') KOSTENBREMSE: Pod $POD_ID wird geloescht"; rk pod delete "$POD_ID" > /dev/null 2>&1 ) & WACHE=$!
for i in $(seq 1 ${POD_SSH_VERSUCHE:-90}); do
  rk pod get "$POD_ID" > "$LAUF/pod.json" 2>/dev/null
  read -r H P ST <<< "$(python3 -I - "$LAUF/pod.json" <<'EOF'
import json, sys
try: d = json.load(open(sys.argv[1]))
except Exception: print("- - ?"); sys.exit()
s = d.get("ssh") or {}; di = s.get("direct") or s
ip = di.get("ip") or di.get("host") or ""; port = di.get("port") or ""
if not ip:
    for m in (d.get("runtime") or {}).get("ports") or d.get("portMappings") or []:
        if isinstance(m, dict) and str(m.get("privatePort")) == "22" and m.get("isIpPublic"): ip, port = m.get("ip"), m.get("publicPort")
print(ip or "-", port or "-", d.get("runtimeStatus") or d.get("desiredStatus") or "?")
EOF
)"
  if [ "$H" != "-" ] && [ "$P" != "-" ] && $SSH "${SO[@]}" -p "$P" root@"$H" true 2>/dev/null; then
    T_SSH=$(date +%s); ZT[start_bis_ssh_s]=$(( T_SSH - T_START )); echo "$(date '+%F %T') SSH bereit nach $(( T_SSH - T_START )) s ($ST)"; break; fi
  [ "$ST" = "error" ] && { echo "FEHLER: Pod-Status error"; ende 5; }
  sleep ${POD_SSH_PAUSE:-10}; done
[ "$T_SSH" != 0 ] || { echo "FEHLER: SSH nicht bereit (letzter Status $ST)"; ende 5; }
# (4) Skripte + Dateiliste auf den Pod, Lauf im Hintergrund (nohup), Warten mit Zeitlimit = Kostenbremse
$SSH "${SO[@]}" -p "$P" root@"$H" "mkdir -p /root/kk" && \
  $RSYNC -a -e "$SSH ${SO[*]} -p $P" "$HIER/pod_kk/"{herrichten.py,spur_pruefen.py,pod_lauf.sh} "$LAUF/manifest.jsonl" "$LAUF/manifest_kopf.json" root@"$H":/root/kk/ \
  || { echo "FEHLER: Skripte nicht auf den Pod kopiert"; ende 5; }
ZQ=; [ ${#ZUS[@]} -gt 0 ] && ZQ=$(printf '%q ' "${ZUS[@]}")   # 08.12.: leeres ZUS ergab '' -> kurzkette.py "unrecognized arguments" (rc 2, 0,67 USD)
$SSH "${SO[@]}" -p "$P" root@"$H" "nohup bash /root/kk/pod_lauf.sh '$STAND' '$REPO' '$ZIEL' '$FOTOS' $ZQ > /dev/null 2>&1 &" || { echo "FEHLER: pod_lauf.sh nicht gestartet"; ende 5; }
echo "$(date '+%F %T') pod_lauf.sh gestartet"; T_L=$(date +%s); prc=
while [ $(( $(date +%s) - T_START )) -lt "$MAXS" ]; do
  sleep ${POD_WARTE_PAUSE:-60}
  z=$($SSH "${SO[@]}" -p "$P" root@"$H" "tail -n 1 /root/kk/pod_lauf.log 2>/dev/null" 2>/dev/null)
  case "$z" in *"JOB_ENDE rc="*) prc=$(echo "$z" | sed 's/.*JOB_ENDE rc=\([0-9]*\).*/\1/'); break;; esac
  kill -0 "$WACHE" 2>/dev/null || { echo "FEHLER: Kostenbremse hat den Pod geloescht, bevor die Kurzkette fertig war"; POD_ID=; ende 5; }
done
ZT[pod_lauf_s]=$(( $(date +%s) - T_L ))
[ -n "$prc" ] || { echo "FEHLER: kein JOB_ENDE innerhalb der Kostenbremse"; ende 5; }
# (5) Ergebnis holen: Protokolle + kleiner Teil des kurz_*-Ordners an denselben lokalen Pfad
t=$(date +%s)
$RSYNC -a -e "$SSH ${SO[*]} -p $P" root@"$H":/root/kk/{pod_lauf.log,zeiten.txt,herrichten.json,spur.json,kurzkette.out,spur.txt.gz} "$LAUF/" 2>/dev/null
sed -n '/POD_LAUF START/,$p' "$LAUF/pod_lauf.log" 2>/dev/null | tail -n 25 | cut -c1-300
KD=$(grep -o "$WURZEL/$ZIEL/kurz_[0-9_]*" "$LAUF/kurzkette.out" 2>/dev/null | tail -1)
ERG=7
if [ -n "$KD" ]; then
  $SSH "${SO[@]}" -p "$P" root@"$H" "cd '$KD' && { find . -maxdepth 1 -type f; find repo/modelle -newer plan.json -type f 2>/dev/null; find daten -newer plan.json -type f -name '*.json' 2>/dev/null; }" > "$LAUF/runter.txt" 2>/dev/null
  mkdir -p "$KD"; $RSYNC -a --no-owner --no-group --files-from="$LAUF/runter.txt" -e "$SSH ${SO[*]} -p $P" root@"$H":"$KD/" "$KD/" && ERG=0
  C=$(python3 -I -c "import json; print(json.load(open('$KD/kurzkette_ergebnis.json')).get('commit',''))" 2>/dev/null)
  if [ -n "$C" ]; then mkdir -p "$WURZEL/ergebnisse"
    if [ -f "$WURZEL/ergebnisse/$C.json" ]; then $RSYNC -a -e "$SSH ${SO[*]} -p $P" root@"$H":"$WURZEL/ergebnisse/$C.json" "$KD/ergebnis_commit_pod.json" 2>/dev/null
      echo "HINWEIS: lokales $WURZEL/ergebnisse/$C.json bleibt; Pod-Fassung in $KD/ergebnis_commit_pod.json"
    else $RSYNC -a -e "$SSH ${SO[*]} -p $P" root@"$H":"$WURZEL/ergebnisse/$C.json" "$WURZEL/ergebnisse/" 2>/dev/null; fi; fi
  echo "Ergebnis: $KD ($(wc -l < "$LAUF/runter.txt") Dateien, $(du -sh "$KD" 2>/dev/null | cut -f1)); Rest bleibt auf dem Volume"
fi
ZT[runter_s]=$(( $(date +%s) - t )); ZT[kurz]=$KD; ZT[pod_rc]=$prc
wache_weg; pod_weg || ende 20
# (7) Luecken: ENOENT auf dem Pod, lokal vorhanden
python3 -I - "$LAUF/spur.json" > "$LAUF/luecken.txt" <<'EOF'
import json, os, sys
try: E = json.load(open(sys.argv[1])).get("enoent") or []
except (OSError, ValueError): E = []
for p in E:
    if os.path.exists(p) and "/__pycache__/" not in p: print(p)
EOF
nl=$(wc -l < "$LAUF/luecken.txt"); ZT[luecken]=$nl
# 08.12. A100-Lauf 7 (rc 6: 6 Attrappen gelesen): Luecken + gelesene Attrappen dauerhaft als Zusatz-Bedarf merken -> der naechste Aufruf laedt sie
# echt hoch (manifest.py --zusatz). Selbstheilend statt Handliste.
python3 -I - "$LAUF/spur.json" "$LAUF/luecken.txt" "$ZUSATZ" <<'EOF'
import json, os, sys
try: A = json.load(open(sys.argv[1])).get("attrappe_gelesen") or []
except (OSError, ValueError): A = []
alt = set(open(sys.argv[3]).read().split("\n")) if os.path.exists(sys.argv[3]) else set()
neu = [p for p in A + open(sys.argv[2]).read().split("\n") if p and p not in alt and os.path.isfile(p)]
if neu:
    with open(sys.argv[3], "a") as f: f.write("".join(p + "\n" for p in neu))
    print(f"ZUSATZ-BEDARF: {len(neu)} Dateien fuer den naechsten Lauf gemerkt ({sys.argv[3]})")
EOF
[ "$nl" -gt 0 ] && { echo "WARNUNG: $nl Pfade fehlten auf dem Pod, existieren lokal (Luecke im Hochladen - Liste $LAUF/luecken.txt):"; head -n 10 "$LAUF/luecken.txt"; }
# (8) Register
if [ -n "$KD" ] && [ -n "$(sed -n 's/^kurzkette \([0-9]*\)/\1/p' "$LAUF/zeiten.txt" 2>/dev/null)" ]; then
  ks=$(sed -n 's/^kurzkette \([0-9]*\)/\1/p' "$LAUF/zeiten.txt"); hs=$(sed -n 's/^herrichten \([0-9]*\)/\1/p' "$LAUF/zeiten.txt")
  python3 -I "$HIER/stufen_ort.py" eintragen --stufe kurzkette --ort "pod:$(echo "$GPU_ID" | tr ' ' '_')" --rechen_s "$ks" --hoch_s "${ZT[hoch_s]}" \
    --hoch_mb "${ZT[hoch_mb]}" --runter_s "${ZT[runter_s]}" --preis_h "$PREIS" --beleg "$KD" \
    --notiz "pod_kurzkette.sh: Pod-Start bis SSH ${ZT[start_bis_ssh_s]:-?} s, herrichten ${hs:-?} s, Gesamt $(( $(date +%s) - T0 )) s, rc $prc, Luecken $nl" \
    || echo "WARNUNG: Register-Zeile nicht geschrieben"; fi
[ "$ERG" = 0 ] || { echo "FEHLER: Ergebnis nicht geholt (kurz-Ordner unbekannt)"; [ "$prc" = 0 ] && prc=7; }
ende "$prc"
