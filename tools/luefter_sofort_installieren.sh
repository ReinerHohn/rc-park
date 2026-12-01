#!/bin/bash
# luefter_sofort_installieren.sh - stoppt luefter-last + luefter_adaptiv, richtet luefter_sofort als Systemdienst ein. MIT sudo: sudo bash tools/luefter_sofort_installieren.sh
# Zurueck: sudo systemctl disable --now luefter_sofort; sudo systemctl enable --now luefter-last luefter_adaptiv
set -e; [ "$(id -u)" -eq 0 ] || { echo "bitte mit sudo starten"; exit 1; }
ls /sys/devices/platform/hp-wmi/hwmon/hwmon*/pwm1_enable >/dev/null 2>&1 || { echo "keine hp-wmi-Luefterschnittstelle - nichts zu tun"; exit 0; }
R="$(cd "$(dirname "$0")/.." && pwd)"
systemctl disable --now luefter-last.service luefter_adaptiv.service 2>/dev/null || true
cat > /etc/systemd/system/luefter_sofort.service <<UNIT
[Unit]
Description=rc-park: Luefter sofort voll bei CPU-/GPU-Last (ersetzt luefter-last + luefter_adaptiv)
[Service]
ExecStart=/bin/bash $R/tools/luefter_sofort.sh
Restart=always
RestartSec=3
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload && systemctl enable --now luefter_sofort.service
sleep 3; systemctl is-active luefter_sofort.service; cat /sys/devices/platform/hp-wmi/hwmon/hwmon*/pwm1_enable
