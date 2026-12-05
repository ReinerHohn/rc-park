#!/bin/bash
# rechner_einrichten.sh - EINMAL je Rechner (idempotent): Git-Hooks (Geheimnisse, Dateien > 1 MB ohne LFS) Leistungsprofil dauerhaft "performance" und (nur OMEN/hp-wmi) Luefterdienst luefter_sofort.
# Das Leistungsprofil richtet zusaetzlich der SessionStart-Hook in .claude/settings.json bei jedem Sitzungsstart selbst ein (Nutzer 01.12.2026: "in diesem Repo muss beim
# ersten Start der PC auf Power gesetzt werden"). Verwandt: tools/git_hooks/installieren.sh, tools/leistungsprofil_installieren.sh; Vorlaeufer: keiner.
cd "$(dirname "$0")/.." || exit 1
bash tools/git_hooks/installieren.sh 2>&1 | tail -2
# JSON-Merge-Treiber (04.12.2026): befunde_status.json/schwellen_register.json/masstabelle.json je Schluessel bzw. id zusammenfuehren (.gitattributes merge=jsontabelle)
git config merge.jsontabelle.driver "python3 tools/json_merge.py %O %A %B" && echo "JSON-Merge-Treiber eingerichtet"
# Merge-Treiber erzeugte Indexdateien (05.12.2026, tools/merge_blocker.py): eigene Seite behalten, danach tools/baum_erzeugen.py
git config merge.erzeugt.name "erzeugte Indexdatei: eigene Seite, danach baum_erzeugen" && git config merge.erzeugt.driver true && echo "Merge-Treiber erzeugt eingerichtet"
bash tools/leistungsprofil_installieren.sh
# Luefter (nur Rechner mit hp-wmi-Luefterschnittstelle; Nutzer 01.12.2026): voll sofort bei Last statt erst bei Hitze. Braucht Root: ohne Passwort-sudo nur Hinweis.
if ls /sys/devices/platform/hp-wmi/hwmon/hwmon*/pwm1_enable >/dev/null 2>&1; then
  if systemctl is-active --quiet luefter_sofort.service 2>/dev/null; then echo "Luefter: luefter_sofort aktiv"
  elif sudo -n true 2>/dev/null; then sudo bash tools/luefter_sofort_installieren.sh
  else echo "Luefter: NICHT eingerichtet - bitte einmal in einem Terminal: sudo bash $(pwd)/tools/luefter_sofort_installieren.sh"; fi
else echo "Luefter: keine hp-wmi-Schnittstelle (anderer Rechner) - uebersprungen"; fi
# Takt-Deckel (scaling_max_freq 2,0 GHz unter Last, Nutzer 01.12.2026): Dienst loest ihn sofort. Braucht Root, sonst Hinweis.
if [ -w /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq ] || [ -e /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq ]; then
  if systemctl is-active --quiet takt_deckel_loesen.service 2>/dev/null; then echo "Takt-Deckel: takt_deckel_loesen aktiv"
  elif sudo -n true 2>/dev/null; then sudo bash tools/takt_deckel_loesen_installieren.sh
  else echo "Takt-Deckel: NICHT eingerichtet - bitte einmal: sudo bash $(pwd)/tools/takt_deckel_loesen_installieren.sh"; fi
fi
