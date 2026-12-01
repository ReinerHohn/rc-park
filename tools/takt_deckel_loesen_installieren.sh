#!/bin/bash
# takt_deckel_loesen_installieren.sh - richtet den Systemdienst takt_deckel_loesen ein. MIT sudo: sudo bash tools/takt_deckel_loesen_installieren.sh
# Zurueck: sudo systemctl disable --now takt_deckel_loesen. Journal: journalctl -u takt_deckel_loesen
set -e; [ "$(id -u)" -eq 0 ] || { echo "bitte mit sudo starten"; exit 1; }
[ -w /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq ] || { echo "kein cpufreq - nichts zu tun"; exit 0; }
R="$(cd "$(dirname "$0")/.." && pwd)"
cat > /etc/systemd/system/takt_deckel_loesen.service <<UNIT
[Unit]
Description=rc-park: Takt-Deckel (scaling_max_freq) sofort loesen, zaehlt Rueckkehr
[Service]
ExecStart=/bin/bash $R/tools/takt_deckel_loesen.sh
Restart=always
RestartSec=3
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload && systemctl enable --now takt_deckel_loesen.service
sleep 2; systemctl is-active takt_deckel_loesen.service; sort -u /sys/devices/system/cpu/cpu*/cpufreq/scaling_max_freq | tr '\n' ' '
