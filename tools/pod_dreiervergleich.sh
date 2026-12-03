#!/bin/bash
# pod_dreiervergleich.sh - EIN Befehl: Dreiervergleich (Foto-F1 je Zone, tools/versuche/dreiervergleich_1128/dreiervergleich.py) auf einem Runpod-Pod
# statt lokal (01.12.2026, Nutzer: "Run-Pod immer, wo es Zeit spart. Zeit ist alles."; lokal nur 15 GB RAM, Kette + Agenten konkurrieren).
# Ablauf: Pod anlegen (Netz-Volume ghhv7k1089, EU-RO-1, Image wie Messplatz 29.11.) -> warten bis SSH -> tools/pod_mess/pod_messen.sh
#   (STL/Fotos/tools per rsync hoch, rechnen, Ergebnis lokal spiegeln) -> Pod LOESCHEN (auch bei Fehler/Abbruch, trap) -> per `pod list` pruefen
#   -> Zeile in modelle/stufen_ort.json (stufen_ort.py pod_lauf, mit start_s = Pod-Start bis SSH + Loeschen).
# Kostenbremse: --max_usd (Standard 1,50) -> harte Lebenszeit des Pods = max_usd / preis_h; ein Waechter loescht den Pod danach, egal was laeuft.
# Guthaben kann die CLI nicht lesen (runpodctl user = 401): VOR dem Aufruf `get-balance` (MCP) lesen; Regel: nie unter 5 USD.
# Aufruf:
#   tools/pod_dreiervergleich.sh --aus <neuer Ordner auf rcdaten> --stl name=pfad [--stl ...] [--objekt modelle/<obj>/objekt.json]
#       [--gpu "ID=PREIS_H,ID=PREIS_H"] [--max_usd 1.5] [--werkzeug <tools-Ordner>] [--saat <Ordner mit zonen.json/sigma/teile>] [--par 4]
#       [--stoermaske <Ordner>|--ohne_stoermaske] [--trocken] -- <dreiervergleich-Argumente, z. B. --sigma_ref k1130d [--nur_zonen ...]>
#   --gpu      Reihenfolge der Versuche (Preis aus list-gpu-types/get-gpu-type lesen und mitgeben; kein Preis = Abbruch)
#   --trocken  nur pruefen + Plan ausgeben (Dateiliste, Preis, Lebenszeit), KEIN Pod
# Ende: letzte Zeile "JOB_ENDE rc=<n>" in <aus>/pod_dreiervergleich.log; Ergebnis <aus>/ergebnis.txt (+ .json, mess_*.json, bilder/).
# Verwandt: tools/pod_mess/pod_messen.sh (Messplatz 29.11., Kopie aus /media/oem/rcdaten/tmp/pod_mess_1129), tools/stufen_ort.py (Register),
#   modelle/CLOUD_RUNPOD.md, Doku/projekt/betrieb/rechner-jobs.md, tools/test_pod_dreiervergleich.sh (Test ohne Pod, falsches runpodctl).
# Schluessel nur aus ~/.runpod/api_key, wird nie ausgegeben.
set -u
HIER=$(cd "$(dirname "$0")" && pwd); ROOT=$(dirname "$HIER")
RPC=${RPC:-$HOME/.local/bin/runpodctl}                       # Test ersetzt das durch ein falsches runpodctl
IMAGE=${POD_IMAGE:-runpod/pytorch:2.2.0-cu1320-torch2150-ubuntu2404}   # venv_mess auf dem Volume nutzt torch/numpy aus diesem Image (LIESMICH 29.11.)
VOL=ghhv7k1089; DC=EU-RO-1; CUDA=13.2
GPUS="NVIDIA RTX PRO 4000 Blackwell=0.57,NVIDIA L4=0.69"; MAXUSD=1.5; AUS=; OBJ=$ROOT/modelle/schwabentor-1122/objekt.json
WERK=/home/oem/git/rc-park/tools; SAAT=; PAR=4; STM=/media/oem/scan/rc-park_tmp/stoermaske; TROCKEN=0; STLA=(); GEM=()
while [ $# -gt 0 ]; do case "$1" in
  --aus) AUS=$(realpath -ms "$2"); shift 2;; --stl) STLA+=(--stl "$2"); shift 2;; --objekt) OBJ=$(realpath -s "$2"); shift 2;;
  --gpu) GPUS=$2; shift 2;; --max_usd) MAXUSD=$2; shift 2;; --werkzeug) WERK=$(realpath -s "$2"); shift 2;; --saat) SAAT=$2; shift 2;;
  --par) PAR=$2; shift 2;; --stoermaske) STM=$2; shift 2;; --ohne_stoermaske) STM=; shift;; --trocken) TROCKEN=1; shift;;
  --) shift; GEM=("$@"); break;; *) echo "unbekannt: $1"; exit 2;; esac; done
[ -n "$AUS" ] && [ ${#STLA[@]} -gt 0 ] || { sed -n 2,16p "$0"; exit 2; }
mkdir -p "$AUS"; LOG=$AUS/pod_dreiervergleich.log; exec > >(tee -a "$LOG") 2>&1
POD_ID=; T_START=0; T_SSH=0; WACHE=0; GPU_ID=; PREIS=
pod_weg() {   # Pod loeschen + per Liste pruefen; idempotent
  [ -n "$POD_ID" ] || return 0
  local t=$(date +%s) i
  for i in 1 2 3; do RUNPOD_API_KEY=$(cat ~/.runpod/api_key) "$RPC" pod delete "$POD_ID" > "$AUS/_platz/loeschen.txt" 2>&1; sleep 3
    if ! RUNPOD_API_KEY=$(cat ~/.runpod/api_key) "$RPC" pod list 2>/dev/null | grep -q "\"$POD_ID\""; then
      echo "$(date '+%F %T') Pod $POD_ID GELOESCHT (pod list ohne ihn, $(( $(date +%s) - t )) s)"; echo "$(( $(date +%s) - t ))" > "$AUS/_platz/loeschen_s"; POD_ID=; return 0; fi; done
  echo "$(date '+%F %T') FEHLER: Pod $POD_ID nach 3 Versuchen noch in pod list - SOFORT von Hand loeschen (delete-pod $POD_ID)"; return 1; }
ende() { local rc=$1; [ "$WACHE" != 0 ] && kill "$WACHE" 2>/dev/null; pod_weg || rc=20
  if [ "$T_START" != 0 ]; then local leb=$(( $(date +%s) - T_START )); echo "Pod-Lebenszeit ${leb} s, Kosten ~$(python3 -c "print(round($leb/3600*$PREIS,3))") USD (Preis $PREIS USD/h, $GPU_ID)"
    printf '{"gpu": "%s", "preis_h": %s, "lebenszeit_s": %s, "start_bis_ssh_s": %s, "loeschen_s": %s, "pod_id": "%s"}\n' "$GPU_ID" "$PREIS" "$leb" \
      "$(( T_SSH > 0 ? T_SSH - T_START : 0 ))" "$(cat "$AUS/_platz/loeschen_s" 2>/dev/null || echo null)" "${POD_ID_ALT:-}" > "$AUS/_platz/pod_kosten.json"; fi
  echo "$(date '+%F %T') JOB_ENDE rc=$rc"; sleep 0.3; exit $rc; }
trap 'echo "Abbruch (Signal)"; ende 30' INT TERM HUP
mkdir -p "$AUS/_platz"; echo "$(date '+%F %T') pod_dreiervergleich START aus=$AUS werkzeug=$WERK ($(cd "$WERK" && git rev-parse --short HEAD 2>/dev/null))"
# Messplatz-Skripte in den Lauf kopieren (pod_messen.sh liest pod.env neben sich)
cp "$HIER/pod_mess/"{pod_messen.sh,pod_lauf.sh,dateiliste.py,dv_stm.py} "$AUS/_platz/" || ende 2
[ -n "$SAAT" ] && [ ! -f "$AUS/zonen.json" ] && { cp "$SAAT/zonen.json" "$AUS/" && mkdir -p "$AUS/sigma" "$AUS/teile" && cp -r "$SAAT/sigma/." "$AUS/sigma/" && cp -r "$SAAT/teile/_vereinigt" "$AUS/teile/"; }
[ -f "$AUS/zonen.json" ] || { echo "FEHLER: --aus hat kein zonen.json und --saat fehlt (Zonen/Fotosatz muessen feststehen)"; ende 2; }
# 03.12. 18:40 (podverk: --werkzeug-Schnappschuss aelter als pod_lauf.sh -> Vorstufe meldete nie 'zonen.json: wiederverwendet', Pod 23 min/0,28 USD ohne Messung):
# Werkzeugstand muss die Pruefung von pod_lauf.sh erfuellen koennen, VOR dem Pod-Anlegen (auch im Trockenlauf).
grep -q 'zonen.json: wiederverwendet' "$WERK/versuche/dreiervergleich_1128/dreiervergleich.py" 2>/dev/null || { echo "FEHLER: --werkzeug $WERK zu alt (dreiervergleich meldet nie 'zonen.json: wiederverwendet', pod_lauf.sh bricht ab) - Schnappschuss aus aktuellem main (git archive HEAD tools)"; ende 2; }
STLP=(); for ((i = 1; i < ${#STLA[@]}; i += 2)); do STLP+=("$(realpath -s "${STLA[$i]#*=}")"); done
python3 -I "$AUS/_platz/dateiliste.py" "$OBJ" "$AUS" "$WERK" "${STLP[@]}" > "$AUS/_platz/plan_dateien.txt" || { echo "FEHLER Dateiliste"; ende 3; }
# Preis/Lebenszeit je GPU-Versuch
IFS=, read -ra GL <<< "$GPUS"
for g in "${GL[@]}"; do p=${g##*=}; python3 -c "import sys; float(sys.argv[1])" "$p" 2>/dev/null || { echo "FEHLER: kein Preis fuer '$g' (ID=PREIS_H aus der Katalog-Lesung)"; ende 2; }; done
echo "Plan: ${#STLP[@]} STL, $(wc -l < "$AUS/_platz/plan_dateien.txt") Upload-Eintraege, GPUs: $GPUS, max ${MAXUSD} USD je Lauf"
[ $TROCKEN = 1 ] && { echo "TROCKEN: kein Pod"; ende 0; }
# Pod anlegen: GPUs der Reihe nach (create setzt genau den Typ, kein Rueckfall; 400 = kein Bestand)
for g in "${GL[@]}"; do GPU_ID=${g%=*}; PREIS=${g##*=}
  echo "$(date '+%F %T') Pod anlegen: $GPU_ID ($PREIS USD/h Secure, $DC, Volume $VOL, Image $IMAGE)"
  RUNPOD_API_KEY=$(cat ~/.runpod/api_key) "$RPC" pod create --name "rcpark-dv-$(date +%m%d%H%M)" --image "$IMAGE" --gpu-id "$GPU_ID" --cloud-type SECURE \
    --data-center-ids $DC --network-volume-id $VOL --volume-mount-path /workspace --container-disk-in-gb 40 --ports 22/tcp --min-cuda-version $CUDA \
    > "$AUS/_platz/anlegen.json" 2>&1
  POD_ID=$(python3 -I -c "import json,sys; print(json.load(open(sys.argv[1])).get('id',''))" "$AUS/_platz/anlegen.json" 2>/dev/null)
  if [ -n "$POD_ID" ]; then T_START=$(date +%s); POD_ID_ALT=$POD_ID; break; fi
  echo "  nicht angelegt: $(head -c 300 "$AUS/_platz/anlegen.json" | tr '\n' ' ')"; done
[ -n "$POD_ID" ] || { echo "FEHLER: keine der GPUs anlegbar (Bestand?)"; ende 4; }
echo "$(date '+%F %T') Pod $POD_ID angelegt ($GPU_ID)"
# Kostenbremse: Waechter loescht den Pod nach max_usd/preis_h Sekunden (laeuft nur so lange wie dieser Lauf)
MAXS=$(python3 -c "print(int(float('$MAXUSD')/float('$PREIS')*3600))"); echo "Kostenbremse: Pod spaetestens nach $MAXS s geloescht"
( sleep "$MAXS"; echo "$(date '+%F %T') KOSTENBREMSE: Pod $POD_ID wird geloescht"; RUNPOD_API_KEY=$(cat ~/.runpod/api_key) "$RPC" pod delete "$POD_ID" > /dev/null 2>&1 ) & WACHE=$!
# warten bis ssh.direct (ip/port) da und Port antwortet (Zeitlimit 15 min)
for i in $(seq 1 ${POD_SSH_VERSUCHE:-90}); do
  RUNPOD_API_KEY=$(cat ~/.runpod/api_key) "$RPC" pod get "$POD_ID" > "$AUS/_platz/pod.json" 2>/dev/null
  read -r H P ST <<< "$(python3 -I - "$AUS/_platz/pod.json" <<'EOF'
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
  if [ "$H" != "-" ] && [ "$P" != "-" ] && ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=10 -p "$P" root@"$H" true 2>/dev/null; then
    T_SSH=$(date +%s); echo "$(date '+%F %T') SSH bereit nach $(( T_SSH - T_START )) s ($ST)"; break; fi
  [ "$ST" = "error" ] && { echo "FEHLER: Pod-Status error"; ende 5; }
  sleep ${POD_SSH_PAUSE:-10}; done
[ "$T_SSH" != 0 ] || { echo "FEHLER: SSH nach 15 min nicht bereit (letzter Status $ST)"; ende 5; }
printf 'POD_ID=%s\nPOD_HOST=%s\nPOD_PORT=%s\n' "$POD_ID" "$H" "$P" > "$AUS/_platz/pod.env"
# frischer Pod: rsync fehlt evtl. im Image (pod_messen.sh braucht es auf beiden Seiten)
ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -p "$P" root@"$H" \
  'command -v rsync >/dev/null || { apt-get update -qq >/dev/null && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq rsync >/dev/null; }; command -v rsync; nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; nproc; free -g | sed -n 2p' \
  || { echo "FEHLER: rsync auf dem Pod nicht einrichtbar"; ende 6; }
STMA=(); [ -n "$STM" ] && STMA=(--stoermaske "$STM")
bash "$AUS/_platz/pod_messen.sh" --objekt "$OBJ" --aus "$AUS" --werkzeug "$WERK" --par "$PAR" --saat "${SAAT:-$AUS}" --warten $(( MAXS - 120 )) \
  "${STMA[@]}" "${STLA[@]}" -- "${GEM[@]}" > "$AUS/_platz/pod_messen.out" 2>&1
mrc=$(sed -n 's/.*JOB_ENDE rc=\([0-9]*\).*/\1/p' "$AUS/pod_messen.log" 2>/dev/null | tail -1); mrc=${mrc:-14}
tail -n 6 "$AUS/pod_messen.log" | cut -c1-300
kill "$WACHE" 2>/dev/null; WACHE=0; pod_weg || { ende 20; }
# Register-Zeile (stufen_ort.py liest _pod/zeiten.txt + pod_messen.log; start_s = Pod-Start bis SSH + Loeschen)
if [ "$mrc" = 0 ]; then st=$(( T_SSH - T_START + $(cat "$AUS/_platz/loeschen_s" 2>/dev/null || echo 0) ))
  python3 -I "$HIER/stufen_ort.py" pod_lauf "$AUS" --stufe "${STUFE:-dreiervergleich}" --gpu "$(echo "$GPU_ID" | tr ' ' '_')" --preis_h "$PREIS" --start_s "$st" || echo "WARNUNG: Register-Zeile nicht geschrieben"; fi
ende "$mrc"
