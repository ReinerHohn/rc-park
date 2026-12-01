#!/bin/bash
# leistungsprofil_halten.sh - haelt das Leistungsprofil dauerhaft auf "performance" (Nutzer 01.12.2026: "Es muss immer auf Performance stehen", nach Reboot stand es
# wieder auf balanced; balanced = Firmware-Profil begrenzt den Takt: Kettenkern 3800 statt 5100 MHz, gemessen in Kette 1201c). power-profiles-daemon vergisst das Profil beim
# Neustart/Standby. Dieser Dienst (Benutzerdienst, kein sudo noetig) prueft alle 15 s und stellt es zurueck. Installation: tools/leistungsprofil_installieren.sh
# Verwandt: tools/cpu_leistung_regler.sh (PL1 nach Temperatur), tools/hpwmi_pruefen.sh (Sitzungsbeginn zeigt das Profil), tools/luefter_adaptiv.sh; Vorlaeufer: keiner.
# Zurueck auf balanced: systemctl --user stop rcpark-leistungsprofil; powerprofilesctl set balanced
SOLL=${RCPARK_PROFIL:-performance}; T=${RCPARK_PROFIL_TAKT:-15}
while true; do
  [ "$(powerprofilesctl get 2>/dev/null)" = "$SOLL" ] || powerprofilesctl set "$SOLL" 2>/dev/null
  sleep "$T"
done
