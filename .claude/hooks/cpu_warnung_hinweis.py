#!/usr/bin/env python3
"""UserPromptSubmit-Hook (30.11.2026): neue Zeilen aus cpu_warnungen.log (tools/cpu_deckel_waechter.py) und gpu_warnungen.log
in den Kontext geben, damit Claude sie in der naechsten Antwort dem Nutzer meldet. Merkt sich die gelesene Groesse je Datei.
Anlass: 2 Tage 31-W-Deckel unbemerkt (Nutzer: "Wir brauchen einen Waechter, der merkt, wenn die CPU-Grenze wieder runterrutscht").
Fehler blockieren nie (exit 0)."""
import json, os, sys

DATEIEN = [os.environ.get("RCPARK_CPU_WARNLOG", "/media/oem/scan/rc-park_daten/cpu_warnungen.log")]
STAND = os.path.expanduser("~/.cache/rcpark/warnungen_gelesen.json")


def main():
    try:
        st = json.load(open(STAND))
    except Exception:
        st = {}
    neu = []
    for p in DATEIEN:
        try:
            g = os.path.getsize(p)
        except OSError:
            continue
        alt = st.get(p, 0) if st.get(p, 0) <= g else 0
        if g > alt:
            with open(p, encoding="utf-8", errors="replace") as f:
                f.seek(alt); neu += f.read().splitlines()[-5:]
        st[p] = g
    try:
        os.makedirs(os.path.dirname(STAND), exist_ok=True); json.dump(st, open(STAND, "w"))
    except Exception:
        pass
    if neu:
        print("CPU-DECKEL-WAECHTER meldet (dem Nutzer sofort sagen, Ursache pruefen):\n" + "\n".join(neu))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
