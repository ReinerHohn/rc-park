#!/bin/bash
# lokal_llm.sh - kostenloses lokales Vision-Modell (Ollama, Qwen2.5-VL-7B, Apache-2.0) NUR bei freier GPU (11.12.2026).
# Aufruf: tools/lokal_llm.sh status|start|stop|pull
# Modelle liegen auf /media/oem/rcdaten/ollama (nie auf Root). Server nur bei Bedarf, nie als Dienst (6 GB VRAM).
# Regel: start verweigert, wenn eine Kette/ein Finder-Job GPU gebucht hat (.gpu_buchung) oder < 6500 MiB VRAM frei.
set -u
export OLLAMA_MODELS=/media/oem/rcdaten/ollama OLLAMA_HOST=127.0.0.1:11434 OLLAMA_KEEP_ALIVE=2m
MODELL=${LOKAL_MODELL:-qwen2.5vl:7b}
BUCH=/media/oem/scan/rc-park_daten/.gpu_buchung
frei() { nvidia-smi --query-gpu=memory.total,memory.used --format=csv,noheader,nounits | awk -F, '{print $1-$2}'; }
laeuft() { curl -s -m 2 http://$OLLAMA_HOST/api/tags >/dev/null 2>&1; }
case "${1:-status}" in
  status) laeuft && echo "ollama laeuft ($MODELL), VRAM frei $(frei) MiB" || echo "ollama aus, VRAM frei $(frei) MiB"; ollama list 2>/dev/null | head -5;;
  pull) laeuft || { nohup ollama serve >/media/oem/rcdaten/ollama/serve.log 2>&1 & sleep 4; }; ollama pull "$MODELL"; laeuft && pkill -u "$USER" -x ollama; echo "PULL_FERTIG $MODELL";;
  start)
    if [ -s "$BUCH" ]; then echo "VERWEIGERT: GPU gebucht: $(cut -c1-80 "$BUCH" | head -2 | tr '\n' ' ')"; exit 3; fi
    F=$(frei); [ "$F" -lt 6500 ] && { echo "VERWEIGERT: nur $F MiB VRAM frei (< 6500)"; exit 3; }
    laeuft || { nohup ollama serve >/media/oem/rcdaten/ollama/serve.log 2>&1 & sleep 4; }; laeuft && echo "ollama gestartet" || { echo "FEHLER: Server startet nicht"; exit 1; };;
  stop) pkill -u "$USER" -x ollama; sleep 2; echo "ollama gestoppt, VRAM frei $(frei) MiB";;
  *) echo "status|start|stop|pull"; exit 2;;
esac
