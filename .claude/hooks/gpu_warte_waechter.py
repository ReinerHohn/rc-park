#!/usr/bin/env python3
"""Stop-Hook: Claude darf nicht "warte auf die GPU" sagen, wenn die GPU frei ist.

Anlass (Nutzer 30.11.2026, 2x): "die GPU ist seit Jahren frei ... du sagst, die GPU wird nicht genutzt, dabei ist sie frei" /
"Du wartest immer auf die GPU". Ursache: Claude hat einen fremden Dienst (rcpark-editordraht, ein Editor-Server ohne GPU) wegen der
GPU-Aufraeumzeile im job_start-Befehl fuer einen GPU-Job gehalten und "starte, sobald die GPU frei ist" gemeldet, OHNE nvidia-smi,
.gpu_lock und .gpu_buchung zu pruefen. Dabei wartet tools/job_start.sh selbst auf GPU/RAM - ein Job wird nie zurueckgehalten.
Der Hook misst selbst: Antwort vertagt wegen GPU UND GPU frei (kein Lock, keine Buchung, < 1000 MiB, < 10 %) -> Beenden blockiert.
Fehler im Hook blockieren nie (exit 0).
"""
import json, os, re, subprocess, sys

DATEN = "/media/oem/scan/rc-park_daten"
MUSTER = re.compile(r"(sobald (die )?gpu frei|wenn (die )?gpu frei|warte\w* (auf|bis) (die )?gpu|gpu (ist )?(noch )?(belegt|besetzt|gesperrt)"
                    r"|gpu wird frei|nach (dem|der) [^.\n]{0,40}gpu frei)", re.I)
VERNEINT = re.compile(r"(gpu ist frei|war falsch|nicht belegt)", re.I)


def letzte_antwort(pfad):
    teile = []
    with open(pfad, encoding="utf-8") as f:
        for z in f:
            try:
                e = json.loads(z)
            except Exception:
                continue
            if e.get("type") == "user" and isinstance((e.get("message") or {}).get("content"), str):
                teile = []
            elif e.get("type") == "assistant":
                for c in (e.get("message") or {}).get("content") or []:
                    if isinstance(c, dict) and c.get("type") == "text":
                        teile.append(c.get("text", ""))
    return "\n".join(teile)


def gpu_frei():
    for n in (".gpu_lock", ".gpu_buchung"):
        p = os.path.join(DATEN, n)
        if os.path.exists(p) and open(p).read().strip():
            return False, f"{n} belegt"
    out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, timeout=5).stdout.strip().split(",")
    util, mem = int(out[0]), int(out[1])
    return (util < 10 and mem < 1000), f"{util} %, {mem} MiB, kein Lock, keine Buchung"


def main():
    try:
        d = json.load(sys.stdin)
        if d.get("stop_hook_active"):
            return 0
        text = letzte_antwort(d["transcript_path"])
        treffer = [s.strip() for s in re.split(r"(?<=[.!?\n])", text) if MUSTER.search(s) and not VERNEINT.search(s)]
        if not treffer:
            return 0
        frei, info = gpu_frei()
    except Exception:
        return 0
    if frei:
        print(json.dumps({"decision": "block", "reason":
              f"GPU IST FREI ({info}). Nicht auf die GPU warten (Nutzer 30.11.: 'Du wartest immer auf die GPU'). Job jetzt per "
              f"tools/job_start.sh starten - job_start wartet selbst auf GPU/RAM. Satz korrigieren: \"{treffer[0][:200]}\""}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
