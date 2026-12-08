#!/usr/bin/env python3
"""Stop-Hook: JEDE GPU-Wache-Warnung muss ernst genommen werden (Nutzer 09.12.2026: "du musst einen Hook einbauen, dass wir jede Warnung ernst nehmen").

Anlass: Die GPU-Wache schrieb 350 Warnungen (172x 'rechnet auf CPU-Kernen ohne GPU'); der Befund GPU-bauplan_traufe_foto stand seit 05.12. als 'PRIORITAET 1' auf
offen, traufe_aus_fotos.py rechnete in jeder Kurzkette auf 21 Kernen. Ursache: die 24-h-Regel (tools/befund_status.py) wirkte nur als Schnelltest-Rot - dort
als 'bekannter Altfehler' abgetan; der Stop-Hook rueckschritt_waechter prueft nur Rueckschritt-Zeilen und Zweige.
Dieser Hook nutzt EINE Quelle mit dem Messpruefer (tools/methoden_messpruefer.d_gpu_warnung_ohne_folge, in_arbeit_ok): Werkzeug mit Warnungen ohne Befund oder mit
Befund > 24 h auf 'offen' -> Beenden blockiert. Aufloesung: Agent/Zweig starten und Befund auf in_arbeit mit Beleg setzen (oder gebaut/widerlegt mit Beleg).
Fehler im Hook blockieren nie (exit 0); stop_hook_active -> exit 0 (keine Endlosschleife). Test: tools/test_warnung_waechter.py.
"""
import json, os, sys, importlib.util

REPO = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def mangel(log=None, befunde=None):
    sp = importlib.util.spec_from_file_location("mm", os.path.join(REPO, "tools", "methoden_messpruefer.py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m.d_gpu_warnung_ohne_folge(log=log, befunde_datei=befunde, in_arbeit_ok=True)


def meldung(b):
    return "\n".join(f"- {x['ort']}: {x['befund']}" for x in b)


def main():
    try:
        d = json.load(sys.stdin)
        if d.get("stop_hook_active"): return 0
        b = mangel(os.environ.get("GPU_WARN_LOG"), os.environ.get("WARN_BEFUNDE"))
    except Exception:
        return 0
    if not b: return 0
    print(json.dumps({"decision": "block", "reason":
        "GPU-WARNUNG NICHT ERNST GENOMMEN (Nutzer 09.12.: jede Warnung ernst nehmen; Nutzerregel 'alles auf die GPU'). Je Werkzeug jetzt handeln, nicht beenden:\n"
        + meldung(b) + "\nAufloesen: GPU-Port-Agent/Zweig starten (Skill tools-pruefen, Messung alt/neu) UND Befund eintragen: "
        "python3 -I tools/befund_status.py setzen <GPU-id> --status in_arbeit --beleg \"<Zweig/Agent>\" (neu: befund_status.py neu --quelle werkzeug --objekt schwabentor-1122 --text \"GPU <werkzeug>: ...\"); "
        "Huelle ohne eigene Rechnung (kurzkette.py, lauf.sh): --status widerlegt --beleg \"Huelle, rechnende Werkzeuge einzeln befundet\"."}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
