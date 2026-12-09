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
# 09.12.2026: RCPARK_PLATZ_TOR=test_ersetzt (wie gesamtkette.platz_tor_rc, nur Tests, nie in echten Jobs): test_warteschlange/test_kurzkette scheiterten an der ECHTEN Root-Platte (2,2 GB < 3) und starteten dabei das Aufraeumen
[ "${RCPARK_PLATZ_TOR:-}" = test_ersetzt ] || python3 "$(dirname "$0")/platz_pruefen.py" --daten-min-gb "${RCPARK_DATEN_MIN_GB:-15}" || exit 3   # Nutzer 10.11. abends: Standard 5 GB. Nutzer 7.11. nachts: "scheiss auf die 10 GB" -> RCPARK_DATEN_MIN_GB=5 nur bewusst setzen   # Platztor (G1)
if systemctl --user is-active --quiet "rcpark-$NAME"; then echo "rcpark-$NAME laeuft schon"; exit 1; fi
LOCK=/media/oem/scan/rc-park_daten/.gpu_lock
GPUJOB=0; BUDGET=${JOB_GPU_MB:-0}; LIMIT=${JOB_GPU_LIMIT_MB:-7000}
# 07.12.2026 HAENGER-WAECHTER (Nutzer "nie wieder haengen"; Kurzkette wartete 1 h in ram_buchen, nur Logzeile alle 600 s): jede Warteschleife unten
# traegt sich je Takt (JOB_WARTE_TAKT, Standard 60 s) in tools/haenger_waechter.py ein. Wartet sie >= JOB_HAENGER_S (900 s), obwohl RAM/GPU real frei
# sind, oder auf den eigenen Eltern-Job (ZYKLUS), meldet der Waechter laut (stderr, haenger_warnungen.log, Befund quelle werkzeug).
# JOB_WARTE_MAX_S=<s> (Standard 0 = unbegrenzt, Ketten warten berechtigt Stunden) bricht mit Exit 9 und Zeile HOECHSTWARTEZEIT ab.
# ELTERN (Zyklus-Schutz): laeuft job_start INNERHALB eines Jobs (RCPARK_JOB gesetzt, z. B. wolken_vereinen_stufe.sh aus einem Nachlauf), wartet der Eltern-Job
# auf dieses Kind - seine Buchung darf das Kind nicht sperren: RAM zaehlt sofort gemessen (ram_wirksam), VRAM nur gemessen (nvidia-smi), seine
# Exklusiv-Sperre/GPU-Prozesse und sein Warteschlangenplatz sperren das Kind nicht.
TAKT=${JOB_WARTE_TAKT:-${JOB_WS_TAKT:-60}}; HW="$(dirname "$0")/haenger_waechter.py"; ELTERN=${RCPARK_JOB:-}
warte_takt() {   # art t0 grund -> Eintrag + Bewertung (laute Meldung macht der Waechter); Hoechstwartezeit -> Exit 9
  python3 -I "$HW" warte "$NAME" "$1" "$2" "${JOB_RAM_MB:-2000}" "${BUDGET:-0}" "$3" > /dev/null || true
  if [ "${JOB_WARTE_MAX_S:-0}" -gt 0 ] 2>/dev/null && [ $(( $(date +%s) - $2 )) -ge "$JOB_WARTE_MAX_S" ]; then
    echo "HOECHSTWARTEZEIT: $NAME wartet seit $(( $(date +%s) - $2 )) s >= JOB_WARTE_MAX_S=$JOB_WARTE_MAX_S ($3) - Abbruch Exit 9" >&2
    python3 -I "$HW" fertig "$NAME" "$1" || true; exit 9
  fi
}
warte_ende() { python3 -I "$HW" fertig "$NAME" "$1" 2>/dev/null || true; }
eltern_pid() { [ -n "$ELTERN" ] && grep -qs "rcpark-$ELTERN.service" "${JOB_PROC:-/proc}/$1/cgroup"; }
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
# 30.11.2026 KURZKETTEN-SPERRE (Irrfahrt-Bericht 2 B, Nutzer 30.11.): eine volle Kette (gesamtkette.py ohne --teilbau) startet nur mit GRUENEM Ergebnis von
# tools/kurzkette.py zum SELBEN Commit (tools/ sauber). Repo = Ordner einer absolut genannten tools/gesamtkette.py, sonst das Arbeitsverzeichnis.
# Notausstieg nur RCPARK_KURZKETTE_NOTAUS=<Grund> (Zeile im Log + <wurzel>/notaus.log).
case "$*" in *gesamtkette.py*) case "$*" in *--teilbau*) ;; *)
  KK_REPO=$(pwd); for a_ in "$@"; do case "$a_" in /*/tools/gesamtkette.py) KK_REPO=$(dirname "$(dirname "$a_")");; esac; done
  KK_RC=0; KK_T=$(python3 -I "$(dirname "$0")/kurzkette.py" sperre "$KK_REPO") || KK_RC=$?; echo "$KK_T"
  [ "$KK_RC" = 0 ] || { echo "LANGLAUF GESPERRT (Exit 7): $NAME startet nicht - erst Kurzkette (08.12.: Finder-Arbeitsliste braucht 7500 MB): JOB_RAM_MB=8300 JOB_GPU_MB=2500 bash tools/job_start.sh kurzkette-<x> <log> python3 -I tools/kurzkette.py lauf --repo $KK_REPO"; exit 7; }
  case "$KK_T" in *NOTAUSSTIEG*) { echo "$KK_T" >> "$LOG.notaus"; } 2>/dev/null || true;; esac;;
  esac;;
esac
# 30.11.2026 WARTESCHLANGE (Irrfahrt-Bericht 2 G, Nutzer 30.11.): hoechstens 1 Kette + 2 andere schwere Jobs (tools/entscheidungen.json warteschlange,
# tools/warteschlange.py). Voll -> warten (60 s Takt, Hinweis alle 10 min); JOB_WARTESCHLANGE=ablehnen -> sofort Exit 6. Notausstieg JOB_OHNE_WARTESCHLANGE=1 (laute Zeile).
WS_KL=$(python3 -I "$(dirname "$0")/warteschlange.py" klasse "${JOB_RAM_MB:-2000}" "${BUDGET:-0}" "$*" 2>/dev/null || echo leicht)
if [ "${JOB_OHNE_WARTESCHLANGE:-0}" = "1" ]; then echo "NOTAUSSTIEG WARTESCHLANGE: JOB_OHNE_WARTESCHLANGE=1 - $NAME ($WS_KL) startet ohne Pruefung $(date +%FT%T)" >&2
elif [ "$WS_KL" != "leicht" ]; then
  T0=$(date +%s); LAST=$T0
  until WS_T=$(python3 -I "$(dirname "$0")/warteschlange.py" pruefen "$NAME" "$WS_KL"); do
    [ "${JOB_WARTESCHLANGE:-warten}" = "ablehnen" ] && { echo "$WS_T - abgelehnt (JOB_WARTESCHLANGE=ablehnen)"; exit 6; }
    NOW=$(date +%s); if [ "$LAST" = "$T0" ] || [ $((NOW-LAST)) -ge 600 ]; then echo "$(date +%T) $WS_T, warte (seit $((NOW-T0)) s)"; LAST=$NOW; fi
    warte_takt warteschlange "$T0" "$WS_T"; sleep "$TAKT"
  done; warte_ende warteschlange
fi
# 29.11.2026 (Lauf 1129b: RCPARK_STUFEN_PARALLEL=1 ohne JOB_GPU_MB -> RCPARK_GPU_MB=0 -> Parallelgruppen still sequentiell): Kette mit Schalter -> Buchung gegen
# den Vorschlag aus stufen_parallel.BEDARF pruefen (python3 tools/stufen_parallel.py --vorschlag); zu klein = laute WARNUNG mit dem genauen Zusatz fuer den Startbefehl.
case "$*" in *gesamtkette.py*) case "$*" in *RCPARK_STUFEN_PARALLEL=1*) [ "${RCPARK_STUFEN_PARALLEL:-}" = "" ] && RCPARK_STUFEN_PARALLEL=1;; esac
  if [ "${RCPARK_STUFEN_PARALLEL:-}" = "1" ]; then VS=$(python3 -I "$(dirname "$0")/stufen_parallel.py" --vorschlag 2>/dev/null); VR=$(echo "$VS" | sed -n 's/.*JOB_RAM_MB=\([0-9]*\).*/\1/p'); VG=$(echo "$VS" | sed -n 's/.*JOB_GPU_MB=\([0-9]*\).*/\1/p')
    if [ -n "$VG" ] && { [ "${JOB_GPU_MB:-0}" -lt "$VG" ] || [ "${JOB_RAM_MB:-2000}" -lt "$VR" ]; } 2>/dev/null; then
      echo "WARNUNG job_start: Kette mit RCPARK_STUFEN_PARALLEL=1, aber Buchung JOB_RAM_MB=${JOB_RAM_MB:-2000} JOB_GPU_MB=${JOB_GPU_MB:-0} < Vorschlag $VS - Parallelgruppen laufen sonst SEQUENTIELL. Start mit: $VS bash tools/job_start.sh ..." >&2; fi; fi;;
esac
# BUCHUNG statt Messung (15.11.2026, Nutzer "macht das"): bisher (a) griff die Sperre nur bei Werkzeugnamen aus gpu_werkzeuge.txt - Skriptjobs mit JOB_GPU_MB
# liefen ungebremst - und (b) wurde der freie VRAM nur GEMESSEN: zwei fast gleichzeitige Starts sahen beide "frei" (3x CUDA out of memory am 15.11.).
# Jetzt: JOB_GPU_MB > 0 macht jeden Job zum GPU-Job; das Budget wird unter flock in $BUCH (NAME MiB ZEIT) gebucht. Start nur, wenn
# max(Summe der Buchungen laufender Jobs, gemessener VRAM) + Budget <= Grenze. Buchungen toter Jobs (aelter als 120 s, Dienst nicht aktiv) verfallen.
BUCH=/media/oem/scan/rc-park_daten/.gpu_buchung
[ "${JOB_OHNE_GPU_SPERRE:-0}" != "1" ] && [ "${BUDGET:-0}" -gt 0 ] 2>/dev/null && GPUJOB=1
buchen() {  # gibt 0 zurueck und bucht, wenn Platz ist; sonst 1 und setzt GRUND
  exec 9>>"$BUCH.lock"; flock 9; NAMEN=""
  local jetzt sum=0 n mb t tmp; jetzt=$(date +%s); tmp=$(mktemp)
  while read -r n mb t; do
    [ -n "$n" ] || continue
    if systemctl --user is-active --quiet "rcpark-$n" 2>/dev/null || [ $((jetzt - ${t:-0})) -lt 120 ]; then echo "$n $mb $t" >> "$tmp"
      if [ -n "$ELTERN" ] && [ "$n" = "$ELTERN" ]; then [ -z "$ZYK_G" ] && { ZYK_G=1; echo "ZYKLUS-SCHUTZ GPU: Eltern-Job $n (gebucht $mb MiB) wartet auf $NAME - zaehlt nur gemessen (nvidia-smi)" >&2; }
      elif [ "$n" != "$NAME" ]; then sum=$((sum + mb)); NAMEN="$NAMEN $n:$mb"; fi; fi
  done < <(cat "$BUCH" 2>/dev/null)
  USED=$(${JOB_NVSMI:-nvidia-smi} --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -dc 0-9); USED=${USED:-0}
  local basis=$sum; [ "$USED" -gt "$basis" ] && basis=$USED
  if [ $((basis + BUDGET)) -gt "$LIMIT" ]; then GRUND="VRAM-Buchung: gebucht ${sum} MiB (${NAMEN# }) / gemessen ${USED} MiB + Job ${BUDGET} MiB > Grenze ${LIMIT} MiB"; mv "$tmp" "$BUCH"; flock -u 9; return 1; fi
  grep -v "^$NAME " "$tmp" > "$BUCH" 2>/dev/null || : > "$BUCH"; echo "$NAME $BUDGET $jetzt" >> "$BUCH"; rm -f "$tmp"; flock -u 9; return 0
}
if [ "$GPUJOB" = 1 ]; then
  T0=$(date +%s); LAST=$T0
  while :; do
    GRUND=""
    if [ -f "$LOCK" ]; then
      read -r LN LP _ < "$LOCK" || true
      # 07.12.: LP ist die PID der job_start-Shell, die gleich nach dem Start endet - als Beleg nur in den ersten 120 s (Start laeuft gerade), sonst
      # hielte eine wiederverwendete PID die Sperre eines toten Dienstes fuer immer. Sperre des Eltern-Jobs sperrt das Kind nicht (Zyklus).
      if [ -n "$LN" ] && [ "$LN" != "$NAME" ] && [ "$LN" != "$ELTERN" ] && { systemctl --user is-active --quiet "rcpark-$LN" 2>/dev/null || { [ -n "$LP" ] && [ $(( $(date +%s) - $(stat -c %Y "$LOCK" 2>/dev/null || echo 0) )) -lt 120 ] && kill -0 "$LP" 2>/dev/null; }; }; then
        GRUND="GPU belegt durch $LN"
      fi
    fi
    if [ -z "$GRUND" ] && [ "$BUDGET" -gt 0 ]; then
      buchen || true
    elif [ -z "$GRUND" ]; then
      FREMD=""; for p_ in $(${JOB_NVSMI:-nvidia-smi} --query-compute-apps=pid --format=csv,noheader 2>/dev/null | tr -dc '0-9\n'); do eltern_pid "$p_" || FREMD="$FREMD $p_"; done
      [ -n "$FREMD" ] && GRUND="GPU belegt durch fremden Prozess (nvidia-smi:$FREMD)"
    fi
    [ -z "$GRUND" ] && break
    NOW=$(date +%s)
    if [ "$LAST" = "$T0" ] || [ $((NOW-LAST)) -ge 600 ]; then echo "$(date +%T) $GRUND, warte (seit $((NOW-T0)) s)"; LAST=$NOW; fi
    warte_takt gpu "$T0" "$GRUND"; sleep "$TAKT"
  done; warte_ende gpu
  [ "$BUDGET" -gt 0 ] || echo "$NAME $$ $(date +%FT%T)" > "$LOCK"      # Budget-Jobs laufen parallel, ohne Exklusiv-Sperre
fi
# RAM-BUCHUNG (18.11.2026, Kaufhaus gk2d: Fusion + Druck-Job gleichzeitig -> OOM-Kill; je Job MemoryHigh 11G, Rechner 15 GB): JOB_RAM_MB=<MiB> (Standard 2000)
# wird unter flock in $RBUCH gebucht; Start erst, wenn Summe der Buchungen laufender Jobs + eigene <= JOB_RAM_LIMIT_MB (Standard 85 % MemTotal). MemoryHigh = max(Buchung, 2G) nur bei gesetztem JOB_RAM_MB
# (JOB_MEMORY_HIGH setzt es weiter von Hand). Grosse Jobs (Fusion, Mapper, Kette) mit JOB_RAM_MB=11000 starten. JOB_OHNE_RAM_SPERRE=1 = ohne Warten.
RBUCH=/media/oem/scan/rc-park_daten/.ram_buchung; RAM_MB=${JOB_RAM_MB:-2000}; RAM_LIMIT=${JOB_RAM_LIMIT_MB:-$(awk '/^MemTotal/ {printf "%d", $2 * 0.85 / 1024}' /proc/meminfo)}
# 07.12.2026 (Haenger 1 h: Messjob buchte 6500 MiB, nutzte 1,3 GB, Kurzkette wartete; Nutzer "nie wieder haengen"):
# Ein Job, der schon RAM_GEMESSEN_S laeuft, zaehlt mit min(Buchung, gemessene Spitze x 1,5, mind. 1000 MiB) statt der vollen Buchung.
# Spitze = systemd MemoryPeak (cgroup v2). Nur Senken, nie Erhoehen; MemoryHigh des Jobs bleibt seine Buchung.
ram_wirksam() {   # name buchung_mb start jetzt -> wirksame MiB
  local n=$1 mb=$2 t=${3:-0} jetzt=$4 pk w
  [ "${JOB_RAM_GEMESSEN:-1}" = 1 ] && [ $((jetzt - t)) -ge "${RAM_GEMESSEN_S:-600}" ] || { echo "$mb"; return; }
  pk=${RAM_PEAK_TEST:-$(systemctl --user show "rcpark-$n" -p MemoryPeak --value 2>/dev/null)}
  case "$pk" in ''|*[!0-9]*) echo "$mb"; return;; esac
  w=$(( pk * 3 / 2 / 1048576 )); [ "$w" -lt 1000 ] && w=1000; [ "$w" -lt "$mb" ] && echo "$w" || echo "$mb"
}
ram_buchen() {
  exec 8>>"$RBUCH.lock"; flock 8
  local jetzt sum=0 n mb t tmp; jetzt=$(date +%s); tmp=$(mktemp)
  while read -r n mb t; do
    [ -n "$n" ] || continue
    if systemctl --user is-active --quiet "rcpark-$n" 2>/dev/null || [ $((jetzt - ${t:-0})) -lt 120 ]; then echo "$n $mb $t" >> "$tmp"
      if [ -n "$ELTERN" ] && [ "$n" = "$ELTERN" ]; then w_=$(ram_wirksam "$n" "$mb" 0 "$jetzt"); sum=$((sum + w_))   # Eltern wartet auf dieses Kind: sofort gemessen
        [ -z "$ZYK_R" ] && [ "$w_" -lt "$mb" ] && { ZYK_R=1; echo "ZYKLUS-SCHUTZ RAM: Eltern-Job $n (gebucht $mb MiB) wartet auf $NAME - zaehlt gemessen $w_ MiB" >&2; }
      elif [ "$n" != "$NAME" ]; then sum=$((sum + $(ram_wirksam "$n" "$mb" "$t" "$jetzt"))); fi; fi
  done < <(cat "$RBUCH" 2>/dev/null)
  if [ $((sum + RAM_MB)) -gt "$RAM_LIMIT" ]; then RGRUND="RAM-Buchung: gebucht ${sum} MiB + Job ${RAM_MB} MiB > Grenze ${RAM_LIMIT} MiB ($(cut -d' ' -f1,2 "$tmp" | tr '\n' ' '))"; mv "$tmp" "$RBUCH"; flock -u 8; return 1; fi
  grep -v "^$NAME " "$tmp" > "$RBUCH" 2>/dev/null || : > "$RBUCH"; echo "$NAME $RAM_MB $jetzt" >> "$RBUCH"; rm -f "$tmp"; flock -u 8; return 0
}
if [ "${JOB_OHNE_RAM_SPERRE:-0}" != "1" ]; then
  T0=$(date +%s); LAST=$T0
  until ram_buchen; do
    NOW=$(date +%s); if [ "$LAST" = "$T0" ] || [ $((NOW-LAST)) -ge 600 ]; then echo "$(date +%T) $RGRUND, warte (seit $((NOW-T0)) s)"; LAST=$NOW; fi
    warte_takt ram "$T0" "$RGRUND"; sleep "$TAKT"
  done; warte_ende ram
else echo "$NAME $RAM_MB $(date +%s)" >> "$RBUCH"; fi
[ -z "${JOB_MEMORY_HIGH:-}" ] && [ -n "${JOB_RAM_MB:-}" ] && JOB_MEMORY_HIGH="$(( RAM_MB > 2048 ? RAM_MB : 2048 ))M"   # ohne JOB_RAM_MB bleibt die alte Grenze 11G
systemctl --user reset-failed "rcpark-$NAME" 2>/dev/null || true
CMD=$(printf '%q ' "$@")
# 15.11.2026 (Recherche Durchsatz + Messung: SIFT 14 min statt < 1 min, weil CPU-Ausrichtungen alle Kerne belegten): GPU-Jobs bekommen CPU-Vorrang
# (CPUWeight 1000, alle Kerne); reine CPU-Jobs (JOB_GPU_MB=0) laufen mit CPUWeight 20 auf den 12 langsamen Kernen 16-27 (JOB_CPU=alle hebt das auf).
# 20.11.2026: Orchestratoren (Gesamtkette, SfM, Mapper, dichte Wolke) sind KEINE Nebenjobs - ohne GPU-Buchung landeten sie auf den 12 langsamen Kernen
# (Kette martinstor-1120: SfM > 3 h statt 110 min, Abbruch am Zeitlimit; die 16 schnellen Faeden standen leer). Sie bekommen immer alle Kerne.
case "$*" in *gesamtkette.py*|*pipeline_objekt.py*|*iphone_sfm.py*|*global_mapper*|*"colmap mapper"*|*patch_match_stereo*|*stereo_fusion*|*flexglue*) JOB_CPU=alle;; esac
if [ "${BUDGET:-0}" -gt 0 ] 2>/dev/null || [ "${JOB_CPU:-}" = "alle" ]; then CPUW=1000; PIN=""; else
  # 27.11.2026 (Nutzer: "Katastrophe"): die Bindung an die 12 langsamen E-Kerne 16-27 galt IMMER, auch bei leerer GPU -> Fusion/Vereinigen liefen nur auf E-Kernen (3,9 GHz).
  # Jetzt nur, wenn die GPU gerade Rechenprozesse hat (GPU-Zufuehrer behalten die schnellen Kerne, Messung 15.11.); sonst alle 28 Kerne. JOB_CPU_KERNE=<liste> erzwingt eine Bindung, JOB_CPU=alle hebt sie auf.
  CPUW=20; PIN=""
  if [ -n "${JOB_CPU_KERNE:-}" ]; then PIN="taskset -c $JOB_CPU_KERNE "
  # 01.12.2026 15:10 (Nutzer, 2. htop-Foto MIT Kette: E-Kerne 100 %, 14 P-Kerne leer, Stufe bauen nutzt nur 1 Kern): KEINE Kernbindung mehr, auch nicht bei laufender Kette.
  # CPUWeight 20 (oben) laesst der Kette ohnehin Vorrang, wenn beide Kerne brauchen; sonst duerfen CPU-Jobs ALLE 28 Kerne nutzen. Nur JOB_CPU_KERNE=<liste> bindet (von Hand).
  else echo "HINWEIS job_start: CPU-Job ohne Kernbindung (alle 28 Kerne; Vorrang der Kette per CPUWeight 20)" >&2; fi
fi
# 07.12.2026 (Nutzer "ich dachte, wir haben durch Caches eine Beschleunigung"): systemd-run erbt die Umgebung NICHT -> RCPARK_STUFEN_CACHE=1 u. a.
# kamen in keinem Job an (Cache in allen vollen Laeufen still aus). Alle RCPARK_*-Variablen des Aufrufers durchreichen (ausser den hier gesetzten).
RC_ENV=(); while IFS='=' read -r k_ _; do case "$k_" in RCPARK_JOB|RCPARK_GPU_MB|RCPARK_RAM_MB) ;; RCPARK_*) RC_ENV+=("--setenv=$k_=${!k_}");; esac; done < <(env | grep -E '^RCPARK_[A-Z0-9_]*=')
[ ${#RC_ENV[@]} -gt 0 ] && echo "job_start: reiche ${#RC_ENV[@]} RCPARK_*-Variable(n) an den Job durch: $(printf '%s ' "${RC_ENV[@]}" | sed 's/--setenv=//g' | cut -c1-300)"
systemd-run --user --unit "rcpark-$NAME" --collect -p MemoryHigh="${JOB_MEMORY_HIGH:-11G}" -p CPUWeight="$CPUW" "${RC_ENV[@]}" --setenv=RCPARK_JOB="$NAME" --setenv=RCPARK_GPU_MB="${BUDGET:-0}" --setenv=RCPARK_RAM_MB="${JOB_RAM_MB:-2000}" -p WorkingDirectory="$(pwd)" \
  /bin/bash -c "trap : TERM; $PIN$CMD > '$LOG' 2>&1; rc=\$?; echo \"JOB_ENDE rc=\$rc\" >> '$LOG'; [ \"\$(cut -d' ' -f1 '$LOCK' 2>/dev/null)\" = '$NAME' ] && rm -f '$LOCK'; ( flock 9; sed -i '/^$NAME /d' '$BUCH' 2>/dev/null ) 9>>'$BUCH.lock'; ( flock 8; sed -i '/^$NAME /d' '$RBUCH' 2>/dev/null ) 8>>'$RBUCH.lock'; [ \$rc -ne 0 ] && echo \"\$(date +%FT%T) $NAME rc=\$rc log=$LOG | \$(grep -v JOB_ENDE '$LOG' | tail -2 | tr '\\n' ' ' | cut -c1-300)\" >> /media/oem/scan/rc-park_daten/job_fehler.log; exit \$rc"
if [ "${RCPARK_OHNE_GPU_WACHE:-0}" != "1" ]; then                    # GPU-Wache (Lehre 14.11.: CPU-Werkzeug lief unbemerkt auf 18 Kernen, GPU 0 %)
  systemd-run --user --unit "rcpark-$NAME-gpuwache" --collect -p WorkingDirectory="$(pwd)" /bin/bash "$(cd "$(dirname "$0")" && pwd)/gpu_wache.sh" "$NAME" "$LOG" >/dev/null 2>&1 || true
fi
[ "${RCPARK_OHNE_SPEICHERWACHE:-0}" = 1 ] || systemd-run --user --unit "rcpark-$NAME-speicherwache" --collect -p WorkingDirectory="$(pwd)" python3 -I "$(cd "$(dirname "$0")" && pwd)/speicher_wache.py" "$NAME" "$LOG" >/dev/null 2>&1 || true   # 01.12.2026: RAM+Swap je Prozess, Bombe -> Befund
echo "gestartet: rcpark-$NAME -> $LOG"
