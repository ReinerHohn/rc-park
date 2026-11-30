#!/usr/bin/env python3
"""Stop-Hook: verhindert, dass Claude den Nutzer wieder um ein Zollstock-/Vor-Ort-Mass fuer den Massstab bittet.

Anlass (Nutzer 30.11.2026): "Ich habe dir doch schon das Durchfahrt-verboten-Schild gezeigt, damit kannst du doch alles
kalibrieren ... ich vertraue dir nicht mehr. Du hast den Massstab jetzt vergessen." Der Massstab ist entschieden:
tools/normteil_massstab.py (Lauf 5, k 0,9697 +- 0,0093, 2 Serien) + Laser 0,9692. Regel in CLAUDE.md (MASSSTAB).
Liest die letzte Antwort aus dem Transkript; fordert sie ein Zollstock-/Vor-Ort-Mass an, wird das Beenden einmal
blockiert und Claude muss die Antwort korrigieren. Fehler im Hook selbst blockieren nie (exit 0).
"""
import json, re, sys

MUSTER = re.compile(
    r"(zollstock|vor-ort-ma(ß|ss)|ma(ß|ss)band|durchfahrt[^.\n]{0,30}(messen|mi(ß|ss)t|nachmessen))", re.I)
FORDERUNG = re.compile(r"(fehlt|brauch|bitte|offen|liefern|miss |messen|nachmessen|warte|bedingung|entscheid)", re.I)
VERNEINT = re.compile(r"(nie wieder|nicht mehr|nicht nötig|nicht noetig|statt (dem |des )?zollstock|ohne zollstock)", re.I)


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


def verstoss(text):
    for satz in re.split(r"(?<=[.!?\n])", text):
        if MUSTER.search(satz) and FORDERUNG.search(satz) and not VERNEINT.search(satz):
            return satz.strip()
    return None


def main():
    try:
        d = json.load(sys.stdin)
        if d.get("stop_hook_active"):
            return 0
        s = verstoss(letzte_antwort(d["transcript_path"]))
    except Exception:
        return 0
    if s:
        print(json.dumps({"decision": "block", "reason":
              "MASSSTAB IST ENTSCHIEDEN (Nutzer 30.11.): Verkehrsschild, tools/normteil_massstab.py k 0,9697 +- 0,0093 "
              "(2 Serien) + Laser 0,9692. Nie wieder Zollstock/Vor-Ort-Mass verlangen. Korrigiere diesen Satz in deiner "
              f"Antwort: \"{s[:200]}\""}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
