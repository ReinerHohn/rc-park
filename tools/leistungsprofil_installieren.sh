#!/bin/bash
# leistungsprofil_installieren.sh - richtet den Benutzerdienst rcpark-leistungsprofil ein (startet bei jedem Login, haelt das Profil "performance"). Kein sudo.
# Verwandt: tools/leistungsprofil_halten.sh (der Dienst selbst), tools/cpu_leistung_installieren.sh; Vorlaeufer: keiner.
set -e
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
echo "installiert: rcpark-leistungsprofil ($(systemctl --user is-active rcpark-leistungsprofil)), Profil jetzt: $(powerprofilesctl get)"
