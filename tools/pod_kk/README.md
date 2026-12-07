# Kurzkette auf Runpod (`tools/pod_kurzkette.sh`)

RunPod als zweiter Rechner fuer GANZE Kurzketten (Nutzerentscheidung 07.12.2026). Ein Befehl:

    tools/pod_kurzkette.sh --repo <worktree> [--stand <stand>] [--stufen_log <kurzkette.log>] --gpu "NVIDIA A100 80GB PCIe=2.09" --max_usd 4

Vorher Preis (`get-gpu-type`, Secure, EU-RO-1) und Guthaben (`get-balance`, MCP) lesen.

## Wie gleiche Ergebnisse entstehen
- Das Network-Volume ghhv7k1089 wird auf dem Pod unter **/media/oem** eingehaengt: Stand, Repo, venv-seg/venv-colmap, Fotos, SfM liegen unter
  DENSELBEN absoluten Pfaden wie lokal. Pfade ausserhalb (/home/oem/..., /usr/lib/python3/dist-packages) liegen auf dem Volume unter `_pod_wurzel/`
  und werden beim Start auf die Pod-Platte gebracht. Image `runpod/pytorch:...-ubuntu2404` hat Python 3.12.3 wie Mint 22.1.
- `manifest.py` baut die Dateiliste: Stand + Repo + venvs ganz, **Bedarf** = `eingaben` der Stufen-Spur (`stufen_spur.jsonl`) des Laufs, aus dem
  der Stand eingefroren wurde, Fingerabdruck-Pfade des Standes (`aussen.json`). Grosse ungelesene Dateien werden **Attrappen** (Groesse + mtime_ns,
  duenn - MooseFS zaehlt sie nicht gegen die Quota), damit stand_huelle-Fingerabdruecke und Verzeichnislisten stimmen.
- `hochladen.py`: nur Geaendertes (Groesse + mtime_ns gegen `rc-park_kurzkette/_pod/hochgeladen_<volume>.json`); kleine Dateien als tar (pax:
  mtime ns, Verknuepfungen), grosse einzeln per `rclone copy`. Upload lokal ~2,4 MB/s; einzelne PUTs > 100 s brechen mit HTTP 524 ab (16-MB-Teile).
- `herrichten.py` (Pod): Pakete auspacken, mtime_ns setzen, Verknuepfungen, Attrappen; fehlende echte Datei = rc 5.
- `pod_lauf.sh` (Pod): Kurzkette unter `strace` (open/openat/execve); `spur_pruefen.py`: **Attrappe gelesen = ROT (rc 6)**, ENOENT-Liste; lokal
  meldet `pod_kurzkette.sh` ENOENT-Pfade, die lokal existieren, als Luecke (WARNUNG).
- Kurzkette-Ausgabe (~6 GB Standkopie) liegt auf der Pod-Platte (`/media/oem/rcdaten/rc-park_kurzkette` -> `/root/kk_wurzel`); zurueck kommt nur der
  kleine Teil (Top-Dateien, neue Dateien unter repo/modelle, neue JSONs unter daten) an denselben lokalen Pfad.

## Grenzen / offen
- Volume-Quota 100 GB war am 07.12. voll (rc 44,6, mess1129 17,3, rc_kette 16,5 GB alte Pod-Daten) - Entscheidung Nutzer: vergroessern oder loeschen.
- Neue Staende kosten je bis 6 GB Upload (noch keine Wiederverwendung gleicher Dateien aus aelteren Staenden).
- Test ohne Pod: `bash tools/test_pod_kurzkette.sh` (im Schnelltest).
