#!/usr/bin/env python3
"""test_methodenmaengel_abdeckung.py - der Methodenmaengel-Katalog darf nicht still veralten (08.12.2026).
Prueft tools/methodenmaengel.json: jeder Eintrag hat id/klasse/titel/beleg und einen Detektor, der existiert:
  'methoden_messpruefer:<klasse>' -> <klasse> steht in methoden_messpruefer.KLASSEN | Pfad einer Pruefung (Datei muss im Repo liegen) |
  'nicht_automatisch' -> Feld 'grund' mit mind. 20 Zeichen (warum kein Zaehler ihn findet).
Ausserdem: jede Detektor-Klasse des Messpruefers hat mind. einen Katalogeintrag; ids eindeutig; ein synthetischer Eintrag ohne Detektor/Grund MUSS rot sein
(Selbstprobe des Tests). rc 0 = gruen, 1 = FEHLER-Zeilen.
  python3 -I tools/test_methodenmaengel_abdeckung.py [katalog.json]"""
import os, sys, json
HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)
sys.path.insert(0, HIER)
import methoden_messpruefer as M

PFLICHT = ("id", "klasse", "titel", "beleg", "detektor")


def fehler_des_katalogs(K, root=ROOT):
    F = []; ids = set(); E = K.get("maengel") or []
    if not E: return ["Katalog leer"]
    for e in E:
        wer = e.get("id", "?")
        for f in PFLICHT:
            if not str(e.get(f) or "").strip(): F.append(f"{wer}: Feld '{f}' fehlt")
        if wer in ids: F.append(f"{wer}: id doppelt")
        ids.add(wer)
        d = str(e.get("detektor") or "")
        if d.startswith("methoden_messpruefer:"):
            if d.split(":", 1)[1] not in M.KLASSEN: F.append(f"{wer}: Detektor-Klasse '{d}' gibt es im Messpruefer nicht")
        elif d == "nicht_automatisch":
            if len(str(e.get("grund") or "").strip()) < 20: F.append(f"{wer}: 'nicht_automatisch' ohne Grund (>= 20 Zeichen)")
        elif d:
            if not os.path.exists(os.path.join(root, d)): F.append(f"{wer}: Detektor-Datei {d} existiert nicht")
    benutzt = {str(e.get("detektor", "")).split(":", 1)[1] for e in E if str(e.get("detektor", "")).startswith("methoden_messpruefer:")}
    for k in M.KLASSEN:
        if k not in benutzt: F.append(f"Messpruefer-Klasse {k} ohne Katalogeintrag (Detektor ohne Fall?)")
    return F


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    p = argv[0] if argv else os.path.join(HIER, "methodenmaengel.json")
    K = json.load(open(p)); F = fehler_des_katalogs(K)
    # Selbstprobe: ein neuer Eintrag ohne Detektor und ohne Grund muss ROT machen, sonst prueft der Test nichts
    kaputt = dict(K, maengel=list(K["maengel"]) + [dict(id="MM_PROBE", klasse="neu", titel="Probe", beleg="Probe", detektor="")])
    if not any("MM_PROBE" in f for f in fehler_des_katalogs(kaputt)): F.append("Selbstprobe: Eintrag ohne Detektor wurde NICHT rot")
    kaputt2 = dict(K, maengel=list(K["maengel"]) + [dict(id="MM_PROBE2", klasse="neu", titel="Probe", beleg="Probe", detektor="nicht_automatisch")])
    if not any("MM_PROBE2" in f for f in fehler_des_katalogs(kaputt2)): F.append("Selbstprobe: 'nicht_automatisch' ohne Grund wurde NICHT rot")
    for f in F: print("FEHLER", f)
    E = K["maengel"]; auto = sum(str(e["detektor"]).startswith("methoden_messpruefer:") for e in E); na = sum(e["detektor"] == "nicht_automatisch" for e in E)
    andere = sum(bool(e.get("detektor")) for e in E) - auto - na
    print(f"test_methodenmaengel_abdeckung: {len(E)} Maengel, {auto} Messpruefer, {andere} andere Pruefung, {na} nicht automatisch - {len(F)} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
