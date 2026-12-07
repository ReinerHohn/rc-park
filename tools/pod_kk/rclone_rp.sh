#!/bin/bash
# rclone_rp.sh - rclone mit dem Runpod-S3-Remote "rp:" (Volume-Zugang, 07.12.2026). Schluessel nur aus ~/.runpod/rclone_env.sh (nie einchecken, nie ausgeben).
# Aufruf wie rclone: tools/pod_kk/rclone_rp.sh lsf rp:ghhv7k1089/_pod_kk
[ -f "$HOME/.runpod/rclone_env.sh" ] || { echo "FEHLER: ~/.runpod/rclone_env.sh fehlt (Runpod-S3-Zugang)" >&2; exit 3; }
. "$HOME/.runpod/rclone_env.sh"
exec "${RCLONE:-$HOME/.local/bin/rclone}" "$@"
