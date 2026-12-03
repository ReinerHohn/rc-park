#!/bin/bash
# pod_lauf.sh <aus> - laeuft AUF DEM POD (von pod_messen.sh hochgeladen nach <aus>/_pod/). Liest <aus>/_pod/{tools,objekt,par,namen,stl.args,gem.args}.
# Vorstufe (Zonen-Teile schneiden, ein Prozess) -> je STL ein Messprozess, PAR nebeneinander -> Auswertung. Ende: "JOB_ENDE rc=<n>" in <aus>/_pod/lauf.log.
set -u
AUS=$1; P=$AUS/_pod
exec >> "$P/lauf.log" 2>&1
TOOLS=$(cat $P/tools); OBJ=$(cat $P/objekt); PAR=$(cat $P/par); mapfile -t NAMEN < $P/namen; mapfile -t STL < $P/stl.args; mapfile -t GEM < $P/gem.args
ERG=$(cat $P/ergebnis_name)
PY="/workspace/venv_mess/bin/python -W ignore -I"; DV=$TOOLS/versuche/dreiervergleich_1128/dreiervergleich.py
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True TMPDIR=/root/tmp_mess RCPARK_GPU_SLOT_DIR=/root/gpu_slots RCPARK_GPU_SLOTS=$PAR
mkdir -p /root/tmp_mess /root/gpu_slots
# 01.12.2026 (Lauf echt_1201b, L4 23 GB, PAR 4): teil_fotoform startet seit 30.11. je Messung bis zu 4 Kindprozesse nach FREIEM VRAM ('auto');
# 4 Messungen sahen je 23 GB frei -> 16 Kinder -> CUDA out of memory (v3_a rc 6). Deckel je Messung = (VRAM gesamt - 2000) / PAR (RCPARK_GPU_MB, wie die Kettenbuchung).
WV=$(tr -d '[:space:]' < $P/wolke_verdeckung 2>/dev/null); [ -n "$WV" ] && export RCPARK_WOLKE_VERDECKUNG=$WV && echo "Wolken-Verdeckung: $WV (RCPARK_WOLKE_VERDECKUNG aus dem lokalen Aufruf)"
VRG=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1 | tr -d ' ')
[ -n "$VRG" ] && export RCPARK_GPU_MB=${RCPARK_GPU_MB:-$(( (VRG - 2000) / PAR ))} && echo "RCPARK_GPU_MB=$RCPARK_GPU_MB je Messung (VRAM $VRG MiB, PAR $PAR)"
if [ -n "$(tr -d '[:space:]' < $P/stoermaske 2>/dev/null)" ]; then export RCPARK_STOERMASKE=an RCPARK_STOERMASKE_DIR=$(cat $P/stoermaske); echo "Stoermaske an: $RCPARK_STOERMASKE_DIR"
  if grep -q -- '"--stoermaske"' $DV; then DVA=$DV; GEM+=(--stoermaske an); echo "Schalter --stoermaske im Code vorhanden"; else DVA="$P/dv_stm.py $TOOLS"; echo "Code ohne Schalter: Huelle dv_stm.py"; fi
else DVA=$DV; if grep -q -- '"--stoermaske"' $DV; then GEM+=(--stoermaske aus); fi; fi
ende() { kill $WACHE 2>/dev/null; echo "$(date '+%F %T') JOB_ENDE rc=$1"; exit $1; }
WACHE=0
echo "$(date '+%F %T') START PAR=$PAR Namen=${NAMEN[*]} Tools=$TOOLS"
$PY -c "import torch,cv2,trimesh,numpy,sys; print('torch',torch.__version__,'cuda',torch.cuda.is_available(),'cv2',cv2.__version__,'trimesh',trimesh.__version__,'numpy',numpy.__version__); sys.exit(0 if torch.cuda.is_available() else 4)" || { echo "FEHLER: keine GPU/Umgebung"; ende 4; }
# Auslastung mitschreiben (nur waehrend dieses Laufs; endet mit dem Lauf)
( while true; do echo "$(date +%T) $(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits | tr -d ' ') ram_mb=$(free -m | awk 'NR==2{print $3}') proz=$(pgrep -fc "dreiervergleich|dv_stm")"; sleep 5; done > $P/last.log ) & WACHE=$!
# Vorstufe: Teile aller STL schneiden + Sigma-Referenz, OHNE zu messen (Name __vorstufe__ gibt es nicht -> KeyError nach dem Schneiden = gewollt)
t0=$(date +%s)
$PY $DVA --objekt "$OBJ" --aus "$AUS" "${STL[@]}" "${GEM[@]}" --nur_messen __vorstufe__ > $P/vorstufe.log 2>&1
grep -q "KeyError: '__vorstufe__'" $P/vorstufe.log || { echo "FEHLER Vorstufe:"; tail -5 $P/vorstufe.log; ende 5; }
# 03.12.2026 (Kaufhaus zonen_fremd_0312: Pod rechnete zonen.json neu, waehlte 12 nie hochgeladene Fotos, 0 Teile still): Zonen + Fotosatz stehen VOR dem Pod fest
# (pod_dreiervergleich.sh verlangt zonen.json). Bestimmt die Vorstufe sie neu, fehlt eine Frische-Eingabe auf dem Pod -> abbrechen statt falsch messen.
grep -q "zonen.json: wiederverwendet" $P/vorstufe.log || { echo "FEHLER: Vorstufe hat zonen.json NICHT wiederverwendet (Pod wuerde Zonen/Fotosatz neu bestimmen - Eingabe fehlt auf dem Pod?):"; grep -E "zonen.json|RUECKFALL|HINWEIS fotos_waehlen" $P/vorstufe.log | head -5 | cut -c1-300; ende 5; }
grep -E "Zonen|ausgeschnitten" $P/vorstufe.log; echo "vorstufe $(( $(date +%s) - t0 )) s" >> $P/zeiten.txt
messen() { local nm=$1 t=$(date +%s)
  $PY $DVA --objekt "$OBJ" --aus "$AUS" "${STL[@]}" "${GEM[@]}" --nur_messen $nm > $P/mess_$nm.log 2>&1; local rc=$?
  [ -f "$AUS/mess_$nm.json" ] || rc=6
  echo "$nm $(( $(date +%s) - t )) s rc=$rc par=$PAR" >> $P/zeiten.txt; echo "$(date '+%F %T') ENDE $nm rc=$rc ($(( $(date +%s) - t )) s)"; return $rc; }
fehler=0; laufend=0
for nm in "${NAMEN[@]}"; do
  [ -f "$AUS/mess_$nm.json" ] && { echo "$nm schon gemessen"; continue; }
  messen $nm & laufend=$((laufend + 1))
  if [ $laufend -ge $PAR ]; then wait -n || fehler=1; laufend=$((laufend - 1)); fi
done
while [ $laufend -gt 0 ]; do wait -n || fehler=1; laufend=$((laufend - 1)); done
if grep -il "falling back to cpu" $P/mess_*.log 2>/dev/null; then echo "FEHLER: Falling back to CPU"; ende 7; fi
[ $fehler = 0 ] || { echo "FEHLER in einer Messung:"; tail -n 4 $P/mess_*.log | cut -c1-300; ende 1; }
$PY $DVA --objekt "$OBJ" --aus "$AUS" "${STL[@]}" "${GEM[@]}" --nur_auswerten --ergebnis_name "$ERG" > $P/auswertung.log 2>&1 || { tail -5 $P/auswertung.log; ende 8; }
cat "$AUS/$ERG.txt" 2>/dev/null || echo "(keine Auswertung: nicht alle Messungen der --stl-Liste vorhanden)"
echo "Spitze VRAM MiB: $(cut -d' ' -f2 $P/last.log | cut -d, -f1 | sort -n | tail -1)  Spitze RAM MB: $(sed 's/.*ram_mb=\([0-9]*\).*/\1/' $P/last.log | sort -n | tail -1)"
ende 0
