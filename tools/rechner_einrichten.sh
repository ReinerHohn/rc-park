#!/bin/bash
# rechner_einrichten.sh - EINMAL je Rechner (idempotent): Git-Hooks (Geheimnisse, Dateien > 1 MB ohne LFS) und Leistungsprofil dauerhaft "performance".
# Das Leistungsprofil richtet zusaetzlich der SessionStart-Hook in .claude/settings.json bei jedem Sitzungsstart selbst ein (Nutzer 01.12.2026: "in diesem Repo muss beim
# ersten Start der PC auf Power gesetzt werden"). Verwandt: tools/git_hooks/installieren.sh, tools/leistungsprofil_installieren.sh; Vorlaeufer: keiner.
cd "$(dirname "$0")/.." || exit 1
bash tools/git_hooks/installieren.sh 2>&1 | tail -2
bash tools/leistungsprofil_installieren.sh
