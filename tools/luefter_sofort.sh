#!/bin/bash
# luefter_sofort.sh - EIN Luefterregler fuer den OMEN (hp-wmi: pwm1_enable 0 = voll, 2 = BIOS-Automatik). Ersetzt luefter-last + luefter_adaptiv.
# WARUM (Nutzer 01.12.2026 "immer wieder faellt er runter"; Stresstest 17:49/17:55): beide alten Regler fuhren die Luefter erst nach GPU-/CPU-Temperatur
# hoch (Takt 5 s, Schwelle 75 C) -> Luefter 0 U/min waehrend die CPU in 3 s auf 96-97 C sprang; danach hing der Takt-Deckel bei 2,0 GHz fest.
# Hier: voll SOFORT bei Last (CPU-Auslastung oder GPU-Auslastung), Takt 1 s; zurueck auf Automatik erst nach NACH s kuehl UND leer (Hysterese).
# Braucht Root (sysfs). Dienst: sudo bash tools/luefter_sofort_installieren.sh   Beenden: stellt Automatik (2) wieder her.
CPU_LAST=${CPU_LAST:-20}; GPU_LAST=${GPU_LAST:-15}; CPU_T=${CPU_T:-60}; GPU_T=${GPU_T:-55}; NACH=${NACH:-90}; T=${T:-1}
# Reine Entscheidung (testbar): voll <cpu_last%> <gpu_last%> <cpu_c> <gpu_c> -> "1" wenn volle Drehzahl noetig
voll_noetig() { [ "$1" -ge "$CPU_LAST" ] || [ "$2" -ge "$GPU_LAST" ] || [ "$3" -ge "$CPU_T" ] || [ "$4" -ge "$GPU_T" ] && echo 1 || echo 0; }
[ "${1:-}" = "--nur-funktion" ] && return 0 2>/dev/null
PWM=$(ls /sys/devices/platform/hp-wmi/hwmon/hwmon*/pwm1_enable 2>/dev/null | head -1)
[ -z "$PWM" ] && { echo "kein pwm1_enable (hp-wmi?)"; exit 1; }
[ "$(id -u)" -eq 0 ] || { echo "bitte mit sudo starten"; exit 1; }
CT=$(for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name 2>/dev/null)" = coretemp ] && echo $h/temp1_input; done | head -1)
trap 'echo 2 > "$PWM"; exit 0' INT TERM
zustand=-1; kuehl_seit=0; vor=($(head -1 /proc/stat)); gpu_zeit=0; g_last=0; g_c=0
while :; do
  jetzt=($(head -1 /proc/stat)); dt=0; di=0
  for i in 1 2 3 4 5 6 7 8 9 10; do dt=$(( dt + ${jetzt[$i]:-0} - ${vor[$i]:-0} )); done; di=$(( ${jetzt[4]} + ${jetzt[5]:-0} - ${vor[4]} - ${vor[5]:-0} )); vor=("${jetzt[@]}")
  c_last=0; [ "$dt" -gt 0 ] && c_last=$(( 100 * (dt - di) / dt ))
  c_c=$(( $(cat "$CT") / 1000 ))
  if [ $(( $(date +%s) - gpu_zeit )) -ge 3 ]; then   # nvidia-smi nur alle 3 s (kostet ~50 ms)
    IFS=, read -r g_last g_c < <(nvidia-smi --query-gpu=utilization.gpu,temperature.gpu --format=csv,noheader,nounits 2>/dev/null | head -1); g_last=${g_last// /}; g_c=${g_c// /}; g_last=${g_last:-0}; g_c=${g_c:-0}; gpu_zeit=$(date +%s)
  fi
  if [ "$(voll_noetig "$c_last" "$g_last" "$c_c" "$g_c")" = 1 ]; then kuehl_seit=0; neu=0
  else [ "$kuehl_seit" -eq 0 ] && kuehl_seit=$(date +%s); neu=$zustand; [ "$neu" = -1 ] && neu=2
    [ $(( $(date +%s) - kuehl_seit )) -ge "$NACH" ] && neu=2; fi
  # voll jede Sekunde neu schreiben: die Firmware setzt pwm1_enable von selbst auf Automatik (2) zurueck (01.12.: 89 C bei pwm1_enable 2); Automatik nur bei Aenderung
  if [ "$neu" = 0 ] || [ "$neu" != "$zustand" ]; then echo "$neu" > "$PWM"; fi; zustand=$neu
  sleep "$T"
done
