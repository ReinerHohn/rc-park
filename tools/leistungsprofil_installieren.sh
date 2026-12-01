#!/bin/bash
# leistungsprofil_installieren.sh - richtet den Benutzerdienst rcpark-leistungsprofil ein (startet bei jedem Login, haelt das Profil "performance"). Kein sudo.
# Verwandt: tools/leistungsprofil_halten.sh (der Dienst selbst), tools/cpu_leistung_installieren.sh; Vorlaeufer: keiner.
# --still: leise und idempotent (SessionStart-Hook des Repos, 01.12.2026: beim ersten Start auf einem Rechner wird das Profil auf performance gesetzt und der Dienst eingerichtet).
set -e
command -v powerprofilesctl >/dev/null 2>&1 || { echo "Leistungsprofil: powerprofilesctl fehlt (power-profiles-daemon) - nicht eingerichtet"; exit 0; }
if systemctl --user is-enabled --quiet rcpark-leistungsprofil.service 2>/dev/null && systemctl --user is-active --quiet rcpark-leistungsprofil.service 2>/dev/null; then
  [ "${1:-}" = "--still" ] || echo "schon eingerichtet: rcpark-leistungsprofil aktiv, Profil: $(powerprofilesctl get)"; exit 0; fi
R="$(cd "$(dirname "$0")/.." && pwd)"; D="$HOME/.config/systemd/user"; mkdir -p "$D"
cat > "$D/rcpark-leistungsprofil.service" <<UNIT
[Unit]
Description=rc-park: Leistungsprofil dauerhaft auf performance halten

[Service]
ExecStart=/bin/bash $R/tools/leistungsprofil_halten.sh
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload && systemctl --user enable --now rcpark-leistungsprofil.service
echo "Leistungsprofil: Dienst rcpark-leistungsprofil neu eingerichtet (erster Start auf diesem Rechner)"; echo "installiert: rcpark-leistungsprofil ($(systemctl --user is-active rcpark-leistungsprofil)), Profil jetzt: $(powerprofilesctl get)"
