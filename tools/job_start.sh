#!/bin/bash
# job_start.sh NAME LOGDATEI BEFEHL... - lange Jobs (Nullstart, SfM, Optimierer) als eigener systemd-Benutzerdienst starten.
# Grund (2026-11-03): Claude Code beendet seine Hintergrund-Shells bei Speicherknappheit, wenn die Sitzung untaetig ist -> Nullstart mitten in der
# Registrierung abgeschossen. Ein systemd-Dienst haengt nicht an der Sitzung; MemoryHigh bremst bei Knappheit (Auslagerung) statt zu toeten.
# GPU-Sperre (G5): enthaelt der Befehl ein Werkzeug aus tools/gpu_werkzeuge.txt, wartet der Start (60 s Takt, Hinweis alle 10 min), solange
#   (a) /media/oem/scan/rc-park_daten/.gpu_lock (Jobname PID Zeit) auf einen laufenden Job zeigt ODER (b) nvidia-smi fremde Compute-Prozesse zeigt.
#   (JOB_NVSMI=<cmd> ersetzt nvidia-smi, nur fuer Tests.) Der Job schreibt die Sperre beim Start und loescht sie am Ende (nur wenn sie seinen Namen traegt). JOB_OHNE_GPU_SPERRE=1 ueberspringt alles.
# VRAM-BUDGET (6.11., modelle/GPU_PARALLEL_UNTERSUCHUNG.md): JOB_GPU_MB=<MiB> (z.B. 2500) = dieser Job darf PARALLEL zu anderen GPU-Jobs laufen, wenn belegter VRAM + Budget <= JOB_GPU_LIMIT_MB
#   (Standard 7000 von 8188; Absturz ab ~7,8 GB Summe gemessen). Er beachtet eine Exklusiv-Sperre, schreibt selbst KEINE (Exklusiv-Jobs warten ueber nvidia-smi auf ihn). Der Job muss sein Budget selbst einhalten
#   (SIFT: max_image_size 1600 = RCPARK_SIFT_MAX=1600, Torch: PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True + torch.cuda.set_per_process_memory_fraction).
#   Ohne JOB_GPU_MB nimmt job_start.sh das Budget aus tools/gpu_budget.txt (Zeile '<werkzeug.py> <MiB> ...', gleicher Treffer wie gpu_werkzeuge.txt); kein Eintrag = exklusiv.
# Status:  systemctl --user status rcpark-NAME   |  Abbruch: systemctl --user stop rcpark-NAME  |  Ende: Zeile "JOB_ENDE rc=<n>" im Log
set -e
NAME="$1"; LOG="$2"; shift 2
[ -n "$NAME" ] && [ -n "$LOG" ] && [ $# -gt 0 ] || { echo "Aufruf: job_start.sh NAME LOGDATEI BEFEHL..."; exit 2; }
mkdir -p "$(dirname "$LOG")" || { echo "Logordner nicht anlegbar: $(dirname "$LOG")"; exit 2; }      # 17.11.2026: fehlender Logordner liess den Dienst sofort mit rc 1 enden (nur im Journal sichtbar)
python3 "$(dirname "$0")/platz_pruefen.py" --daten-min-gb "${RCPARK_DATEN_MIN_GB:-15}" || exit 3   # Nutzer 10.11. abends: Standard 5 GB. Nutzer 7.11. nachts: "scheiss auf die 10 GB" -> RCPARK_DATEN_MIN_GB=5 nur bewusst setzen   # Platztor (G1)
if systemctl --user is-active --quiet "rcpark-$NAME"; then echo "rcpark-$NAME laeuft schon"; exit 1; fi
LOCK=/media/oem/scan/rc-park_daten/.gpu_lock
GPUJOB=0; BUDGET=${JOB_GPU_MB:-0}; LIMIT=${JOB_GPU_LIMIT_MB:-7000}
if [ "${JOB_OHNE_GPU_SPERRE:-0}" != "1" ]; then
  while read -r W; do
    [ -n "$W" ] || continue
    case "$*" in *"$W"*) GPUJOB=1
      [ -z "${JOB_GPU_MB:-}" ] && { BUDGET=$(awk -v w="$W" '$1==w {print $2; exit}' "$(dirname "$0")/gpu_budget.txt" 2>/dev/null | tr -dc 0-9); BUDGET=${BUDGET:-0}; }   # Budget aus tools/gpu_budget.txt (ohne Eintrag = exklusiv)
      break;; esac
  done < "$(dirname "$0")/gpu_werkzeuge.txt"
fi
# 20.11.2026 (Auswertung 43 Sitzungen: 234 "Killed", 103 CUDA-OOM): laut warnen, wenn ein vermutlicher GPU-Job ohne Buchung startet.
if [ -z "${JOB_GPU_MB:-}" ] && [ "${BUDGET:-0}" = "0" ] && [ "$GPUJOB" = "0" ]; then
  case "$*" in *venv-seg*|*venv-colmap*|*colmap*|*flexglue*|*cuda*) echo "WARNUNG job_start: Befehl sieht nach GPU aus, aber ohne JOB_GPU_MB und ohne Eintrag in tools/gpu_budget.txt - laeuft UNGEBUCHT neben anderen GPU-Jobs (OOM-Gefahr). JOB_GPU_MB=<MiB> setzen oder JOB_GPU_MB=0 fuer reine CPU." >&2;; esac
fi
[ -z "${JOB_RAM_MB:-}" ] && echo "HINWEIS job_start: ohne JOB_RAM_MB (Standard 2000 MiB Buchung); grosse Jobs mit JOB_RAM_MB=11000." >&2
# BUCHUNG statt Messung (15.11.2026, Nutzer "macht das"): bisher (a) griff die Sperre nur bei Werkzeugnamen aus gpu_werkzeuge.txt - Skriptjobs mit JOB_GPU_MB
# liefen ungebremst - und (b) wurde der freie VRAM nur GEMESSEN: zwei fast gleichzeitige Starts sahen beide "frei" (3x CUDA out of memory am 15.11.).
# Jetzt: JOB_GPU_MB > 0 macht jeden Job zum GPU-Job; das Budget wird unter flock in $BUCH (NAME MiB ZEIT) gebucht. Start nur, wenn
# max(Summe der Buchungen laufender Jobs, gemessener VRAM) + Budget <= Grenze. Buchungen toter Jobs (aelter als 120 s, Dienst nicht aktiv) verfallen.
BUCH=/media/oem/scan/rc-park_daten/.gpu_buchung
[ "${JOB_OHNE_GPU_SPERRE:-0}" != "1" ] && [ "${BUDGET:-0}" -gt 0 ] 2>/dev/null && GPUJOB=1
buchen() {  # gibt 0 zurueck und bucht, wenn Platz ist; sonst 1 und setzt GRUND
  exec 9>>"$BUCH.lock"; flock 9
  local jetzt sum=0 n mb t tmp; jetzt=$(date +%s); tmp=$(mktemp)
  while read -r n mb t; do
    [ -n "$n" ] || continue
    if systemctl --user is-active --quiet "rcpark-$n" 2>/dev/null || [ $((jetzt - ${t:-0})) -lt 120 ]; then echo "$n $mb $t" >> "$tmp"; [ "$n" != "$NAME" ] && sum=$((sum + mb)); fi
  done < <(cat "$BUCH" 2>/dev/null)
  USED=$(${JOB_NVSMI:-nvidia-smi} --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -dc 0-9); USED=${USED:-0}
  local basis=$sum; [ "$USED" -gt "$basis" ] && basis=$USED
  if [ $((basis + BUDGET)) -gt "$LIMIT" ]; then GRUND="VRAM-Buchung: gebucht ${sum} MiB / gemessen ${USED} MiB + Job ${BUDGET} MiB > Grenze ${LIMIT} MiB"; mv "$tmp" "$BUCH"; flock -u 9; return 1; fi
  grep -v "^$NAME " "$tmp" > "$BUCH" 2>/dev/null || : > "$BUCH"; echo "$NAME $BUDGET $jetzt" >> "$BUCH"; rm -f "$tmp"; flock -u 9; return 0
}
if [ "$GPUJOB" = 1 ]; then
  T0=$(date +%s); LAST=$T0
  while :; do
    GRUND=""
    if [ -f "$LOCK" ]; then
      read -r LN LP _ < "$LOCK" || true
      if [ -n "$LN" ] && [ "$LN" != "$NAME" ] && { systemctl --user is-active --quiet "rcpark-$LN" 2>/dev/null || { [ -n "$LP" ] && kill -0 "$LP" 2>/dev/null; }; }; then
        GRUND="GPU belegt durch $LN"
      fi
    fi
    if [ -z "$GRUND" ] && [ "$BUDGET" -gt 0 ]; then
      buchen || true
    elif [ -z "$GRUND" ] && [ -n "$(${JOB_NVSMI:-nvidia-smi} --query-compute-apps=pid --format=csv,noheader 2>/dev/null | tr -d ' \n')" ]; then
      GRUND="GPU belegt durch fremden Prozess (nvidia-smi: $(${JOB_NVSMI:-nvidia-smi} --query-compute-apps=pid --format=csv,noheader | tr '\n' ' '))"
    fi
    [ -z "$GRUND" ] && break
    NOW=$(date +%s)
    if [ "$LAST" = "$T0" ] || [ $((NOW-LAST)) -ge 600 ]; then echo "$(date +%T) $GRUND, warte (seit $((NOW-T0)) s)"; LAST=$NOW; fi
    sleep 60
  done
  [ "$BUDGET" -gt 0 ] || echo "$NAME $$ $(date +%FT%T)" > "$LOCK"      # Budget-Jobs laufen parallel, ohne Exklusiv-Sperre
fi
# RAM-BUCHUNG (18.11.2026, Kaufhaus gk2d: Fusion + Druck-Job gleichzeitig -> OOM-Kill; je Job MemoryHigh 11G, Rechner 15 GB): JOB_RAM_MB=<MiB> (Standard 2000)
# wird unter flock in $RBUCH gebucht; Start erst, wenn Summe der Buchungen laufender Jobs + eigene <= JOB_RAM_LIMIT_MB (Standard 85 % MemTotal). MemoryHigh = max(Buchung, 2G) nur bei gesetztem JOB_RAM_MB
# (JOB_MEMORY_HIGH setzt es weiter von Hand). Grosse Jobs (Fusion, Mapper, Kette) mit JOB_RAM_MB=11000 starten. JOB_OHNE_RAM_SPERRE=1 = ohne Warten.
RBUCH=${JOB_RAM_BUCHUNG:-/media/oem/scan/rc-park_daten/.ram_buchung}; RAM_MB=${JOB_RAM_MB:-2000}; RAM_LIMIT=${JOB_RAM_LIMIT_MB:-$(awk '/^MemTotal/ {printf "%d", $2 * 0.85 / 1024}' /proc/meminfo)}
# JOB-KLASSEN (22.11.2026, Nutzer: "nicht abstuerzen, sondern ein bisschen einschraenken, dass es stabil nebeneinander laeuft"; Beweis modelle/REGELUNG_NEBENEINANDER_2026-11-22.md):
#   JOB_KLASSE=haupt  (Standard fuer gesamtkette.py): wie bisher; OOMScoreAdjust bleibt 100 (niedriger geht ohne Rechte nicht).
#   JOB_KLASSE=neben  Proben/Pruefstand/Agenten-Rechnungen: Buchung in $RBUCH_N (die Hauptbuchung sieht sie nicht - Haupt hat Vorrang), Start erlaubt bis
#                     Rechnergrenze + JOB_NEBEN_SWAP_MB (Standard min(6000, halber freier Swap)); MemoryHigh = JOB_RAM_MB (Bremse durch Auslagern statt Kill),
#                     MemoryMax = JOB_NEBEN_MAX_MB (Standard 2 x JOB_RAM_MB, letzte Grenze: Kernel-OOM nur in DIESER cgroup), MemorySwapMax, OOMScoreAdjust 900
#                     (im System-OOM stirbt zuerst der Nebenjob), OOMPolicy=continue, CPUWeight 20; tools/neben_bremse.py (Dienst NAME-bremse) engt bei Speicherdruck
#                     weiter ein, friert ein + lagert aus, beendet erst bei vollem Swap; tools/neben_lauf.sh meldet das als rc 75 'NEBEN_VERDRAENGT'
#                     und startet mit JOB_NEBEN_NEUSTART=<n> neu, sobald Speicher frei ist. Ohne JOB_KLASSE und fuer alle anderen Jobs: unveraendert.
KLASSE=${JOB_KLASSE:-}; [ -z "$KLASSE" ] && case "$*" in *gesamtkette.py*) KLASSE=haupt;; esac
RBUCH_N="${RBUCH}_neben"; NEBEN_UEBER=0
if [ "$KLASSE" = neben ]; then NEBEN_UEBER=${JOB_NEBEN_SWAP_MB:-$(awk '/^SwapFree/ {s = $2 / 2048; printf "%d", (s > 6000 ? 6000 : s)}' /proc/meminfo)}; fi
# RAM JE STUFE (20.11.2026, tools/ram_buchung.py): mit RCPARK_RAM_JE_STUFE=1 bucht eine GESAMTKETTE beim Start nur JOB_RAM_START_MB (Standard 500) und hebt/senkt ihre Buchung je Stufe selbst;
# JOB_RAM_MB bleibt ihre OBERGRENZE (MemoryHigh, RCPARK_RAM_MB im Dienst). Ohne den Schalter und fuer alle anderen Jobs unveraendert: Buchung = JOB_RAM_MB fuer den ganzen Lauf.
RAM_OBER=$RAM_MB
JE_STUFE=0; [ "${RCPARK_RAM_JE_STUFE:-0}" = "1" ] && case "$*" in *gesamtkette.py*) JE_STUFE=1;; esac
[ "$KLASSE" = haupt ] && [ -n "${JOB_RAM_START_MB:-}" ] && JE_STUFE=1          # 22.11.2026: jeder Hauptjob, der seine Buchung selbst nachfuehrt (tools/ram_buchung.py), z.B. Versuch lastprobe --buchen
if [ "$JE_STUFE" = 1 ]; then RAM_MB=${JOB_RAM_START_MB:-500}; [ "$RAM_MB" -gt "$RAM_OBER" ] && RAM_MB=$RAM_OBER
  echo "RAM je Stufe: Startbuchung $RAM_MB MiB, Obergrenze ${JOB_RAM_MB:-keine (nur Rechnergrenze $RAM_LIMIT)} MiB"; fi
ram_buchen() {
  exec 8>>"$RBUCH.lock"; flock 8
  local jetzt sum=0 n mb t tmp; jetzt=$(date +%s); tmp=$(mktemp)
  while read -r n mb t; do
    [ -n "$n" ] || continue
    if systemctl --user is-active --quiet "rcpark-$n" 2>/dev/null || [ $((jetzt - ${t:-0})) -lt 120 ]; then echo "$n $mb $t" >> "$tmp"; [ "$n" != "$NAME" ] && sum=$((sum + mb)); fi
  done < <(cat "$RBUCH" 2>/dev/null)
  local ziel="$RBUCH" tmpn
  if [ "$KLASSE" = neben ]; then                                       # Nebenjob: Neben-Buchungen zaehlen mit, er bucht in der eigenen Datei und darf bis in den Swap-Anteil
    mv "$tmp" "$RBUCH"; tmp=$(mktemp); ziel="$RBUCH_N"
    while read -r n mb t; do
      [ -n "$n" ] || continue
      if systemctl --user is-active --quiet "rcpark-$n" 2>/dev/null || [ $((jetzt - ${t:-0})) -lt 120 ]; then echo "$n $mb $t" >> "$tmp"; [ "$n" != "$NAME" ] && sum=$((sum + mb)); fi
    done < <(cat "$RBUCH_N" 2>/dev/null)
  fi
  if [ $((sum + RAM_MB)) -gt $((RAM_LIMIT + NEBEN_UEBER)) ]; then RGRUND="RAM-Buchung: gebucht ${sum} MiB + Job ${RAM_MB} MiB > Grenze ${RAM_LIMIT} MiB$([ "$NEBEN_UEBER" -gt 0 ] && echo " + Swap-Anteil Nebenjob ${NEBEN_UEBER} MiB") ($(cut -d' ' -f1,2 "$tmp" | tr '\n' ' '))"; mv "$tmp" "$ziel"; flock -u 8; return 1; fi
  grep -v "^$NAME " "$tmp" > "$ziel" 2>/dev/null || : > "$ziel"; echo "$NAME $RAM_MB $jetzt" >> "$ziel"; rm -f "$tmp"; flock -u 8; return 0
}
if [ "${JOB_OHNE_RAM_SPERRE:-0}" != "1" ]; then
  T0=$(date +%s); LAST=$T0
  until ram_buchen; do
    NOW=$(date +%s); if [ "$LAST" = "$T0" ] || [ $((NOW-LAST)) -ge 600 ]; then echo "$(date +%T) $RGRUND, warte (seit $((NOW-T0)) s)"; LAST=$NOW; fi; sleep 60
  done
else if [ "$KLASSE" = neben ]; then echo "$NAME $RAM_MB $(date +%s)" >> "$RBUCH_N"; else echo "$NAME $RAM_MB $(date +%s)" >> "$RBUCH"; fi; fi
[ -z "${JOB_MEMORY_HIGH:-}" ] && [ -n "${JOB_RAM_MB:-}" ] && JOB_MEMORY_HIGH="$(( RAM_OBER > 2048 ? RAM_OBER : 2048 ))M"   # ohne JOB_RAM_MB bleibt die alte Grenze 11G
systemctl --user reset-failed "rcpark-$NAME" 2>/dev/null || true
CMD=$(printf '%q ' "$@")
# 15.11.2026 (Recherche Durchsatz + Messung: SIFT 14 min statt < 1 min, weil CPU-Ausrichtungen alle Kerne belegten): GPU-Jobs bekommen CPU-Vorrang
# (CPUWeight 1000, alle Kerne); reine CPU-Jobs (JOB_GPU_MB=0) laufen mit CPUWeight 20 auf den 12 langsamen Kernen 16-27 (JOB_CPU=alle hebt das auf).
# 20.11.2026: Orchestratoren (Gesamtkette, SfM, Mapper, dichte Wolke) sind KEINE Nebenjobs - ohne GPU-Buchung landeten sie auf den 12 langsamen Kernen
# (Kette martinstor-1120: SfM > 3 h statt 110 min, Abbruch am Zeitlimit; die 16 schnellen Faeden standen leer). Sie bekommen immer alle Kerne.
case "$*" in *gesamtkette.py*|*pipeline_objekt.py*|*iphone_sfm.py*|*global_mapper*|*"colmap mapper"*|*patch_match_stereo*|*stereo_fusion*|*flexglue*) JOB_CPU=alle;; esac
if [ "${BUDGET:-0}" -gt 0 ] 2>/dev/null || [ "${JOB_CPU:-}" = "alle" ]; then CPUW=1000; PIN=""; else CPUW=20; PIN="taskset -c ${JOB_CPU_KERNE:-16-27} "; fi
KPROPS=(); HUELLE=""
if [ "$KLASSE" = neben ]; then
  NMAX=${JOB_NEBEN_MAX_MB:-$((2 * RAM_MB))}; [ "$NMAX" -gt "$RAM_LIMIT" ] && NMAX=$RAM_LIMIT
  JOB_MEMORY_HIGH="$(( RAM_MB > 512 ? RAM_MB : 512 ))M"; [ "${CPUW}" -gt 100 ] && CPUW=100
  KPROPS=(-p MemoryMax="${NMAX}M" -p MemorySwapMax="$(( NEBEN_UEBER > 1024 ? NEBEN_UEBER : 1024 ))M" -p OOMScoreAdjust=900 -p OOMPolicy=continue)
  HUELLE="bash $(printf '%q' "$(cd "$(dirname "$0")" && pwd)/neben_lauf.sh") $(printf '%q' "$LOG") ${JOB_NEBEN_NEUSTART:-0} $RAM_MB -- "
  echo "Nebenjob: MemoryHigh $JOB_MEMORY_HIGH, MemoryMax ${NMAX}M, Swap bis $(( NEBEN_UEBER > 1024 ? NEBEN_UEBER : 1024 ))M, OOMScoreAdjust 900, Bremse rcpark-$NAME-bremse"
fi
[ "$KLASSE" = haupt ] && [ -n "${JOB_HAUPT_LOW_MB:-}" ] && KPROPS+=(-p MemoryLow="${JOB_HAUPT_LOW_MB}M")
[ -n "${JOB_MEMORY_MAX:-}" ] && KPROPS+=(-p MemoryMax="$JOB_MEMORY_MAX")          # Notbremse (Versuche), sonst ohne
[ -n "${JOB_RUNTIME_MAX_S:-}" ] && KPROPS+=(-p RuntimeMaxSec="$JOB_RUNTIME_MAX_S")
systemd-run --user --unit "rcpark-$NAME" --collect -p MemoryHigh="${JOB_MEMORY_HIGH:-11G}" -p CPUWeight="$CPUW" "${KPROPS[@]}" --setenv=RCPARK_JOB_KLASSE="${KLASSE:-}" --setenv=RCPARK_JOB="$NAME" --setenv=RCPARK_GPU_MB="${BUDGET:-0}" --setenv=RCPARK_RAM_MB="${JOB_RAM_MB:-2000}" --setenv=RCPARK_RAM_JE_STUFE="${RCPARK_RAM_JE_STUFE:-0}" --setenv=RCPARK_NETZ_PARALLEL="${RCPARK_NETZ_PARALLEL:-0}" -p WorkingDirectory="$(pwd)" \
  /bin/bash -c "$HUELLE$PIN$CMD > '$LOG' 2>&1; rc=\$?; echo \"JOB_ENDE rc=\$rc\" >> '$LOG'; [ \"\$(cut -d' ' -f1 '$LOCK' 2>/dev/null)\" = '$NAME' ] && rm -f '$LOCK'; ( flock 9; sed -i '/^$NAME /d' '$BUCH' 2>/dev/null ) 9>>'$BUCH.lock'; ( flock 8; sed -i '/^$NAME /d' '$RBUCH' 2>/dev/null; [ -f '$RBUCH_N' ] && sed -i '/^$NAME /d' '$RBUCH_N' 2>/dev/null ) 8>>'$RBUCH.lock'; [ \$rc -ne 0 ] && echo \"\$(date +%FT%T) $NAME rc=\$rc log=$LOG | \$(grep -v JOB_ENDE '$LOG' | tail -2 | tr '\\n' ' ' | cut -c1-300)\" >> /media/oem/scan/rc-park_daten/job_fehler.log; exit \$rc"
if [ "${RCPARK_OHNE_GPU_WACHE:-0}" != "1" ]; then                    # GPU-Wache (Lehre 14.11.: CPU-Werkzeug lief unbemerkt auf 18 Kernen, GPU 0 %)
  systemd-run --user --unit "rcpark-$NAME-gpuwache" --collect -p WorkingDirectory="$(pwd)" /bin/bash "$(cd "$(dirname "$0")" && pwd)/gpu_wache.sh" "$NAME" "$LOG" >/dev/null 2>&1 || true
fi
if [ "$KLASSE" = neben ]; then                                        # Bremse des Nebenjobs (endet mit ihm; kein Cron)
  BENV=(); for v in BREMSE_ENG_MB BREMSE_HALT_MB BREMSE_FREI_MB BREMSE_SWAP_MIN_MB BREMSE_MIN_HIGH_MB BREMSE_TAKT_S JOB_RAM_LIMIT_MB; do [ -n "${!v:-}" ] && BENV+=(--setenv="$v=${!v}"); done
  systemd-run --user --unit "rcpark-$NAME-bremse" --collect -p MemoryMin=64M -p CPUWeight=200 "${BENV[@]}" /usr/bin/python3 -I "$(cd "$(dirname "$0")" && pwd)/neben_bremse.py" --unit "rcpark-$NAME" --log "$LOG" --buchung "$RBUCH" --high-mb "$(( RAM_MB > 512 ? RAM_MB : 512 ))" >/dev/null 2>&1 || echo "WARNUNG: Bremse rcpark-$NAME-bremse nicht gestartet" >&2
fi
echo "gestartet: rcpark-$NAME -> $LOG"
