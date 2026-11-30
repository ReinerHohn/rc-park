#!/usr/bin/env python3
"""Stop-Hook Bericht-Waechter (Selbstverbesserung 30.11.2026, Nutzer: "Ja, den Selbstverbesserungsassistent bitte einbauen").

Anlass: Memory feedback-pruefung-ist-nicht-bau (30.11.: bessere Tore als Fortschritt gemeldet, Turmkoerper blieb LoD2+Raster).
Fortschritt am Modell zaehlt nur mit der Bauweise-Zahl (tools/bauweise_bilanz.py, "BAUWEISE x/N") UND dem Nebeneinander-Bild.
Meldet die letzte Antwort einen Fortschritt/eine Verbesserung am Modell/an der Kette ohne "BAUWEISE <x>/<N>", wird das Beenden
einmal blockiert. Saetze mit Verneinung/Bedingung ("noch nicht", "nur wenn", "sobald") zaehlen nicht. Fehler blockieren nie.
"""
import json, re, sys

FORTSCHRITT = re.compile(r"(fortschritt|verbessert|besser geworden|deutlich besser|jetzt besser|gewinn\b|gewonnen|"
                         r"übernommen|uebernommen|gemergt|nach main|erreicht)", re.I)
GEGENSTAND = re.compile(r"(kette|modell|bauteil|teilbau|schwabentor|martinstor|zone|turm|galerie|fenster|dach|wand|tür|tuer)", re.I)
BEDINGT = re.compile(r"(nicht|kein|noch|sobald|wenn|falls|nur bei|erst|ob |soll|würde|wuerde|könnte|koennte|sonst|\?)", re.I)
BAUWEISE = re.compile(r"bauweise\D{0,20}\d+\s*/\s*\d+", re.I)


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
    if BAUWEISE.search(text):
        return None
    for satz in re.split(r"(?<=[.!?\n])", text):
        if FORTSCHRITT.search(satz) and GEGENSTAND.search(satz) and not BEDINGT.search(satz):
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
              "BERICHT-WAECHTER: Fortschritt am Modell nur mit Bauweise-Zahl (tools/bauweise_bilanz.py -> 'BAUWEISE x/N "
              "vorher -> nachher') und Nebeneinander-Bild melden; Pruefung ist nicht Bau. Ergaenze die Zahl oder formuliere "
              f"den Satz als ungemessen: \"{s[:200]}\""}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
