#!/usr/bin/env python3
"""test_mond_verdeckung.py - P-D 16.12.2026 (Kurzkette kurz_20261216_092156, 'MASSLISTE TOR ROT: rc 3, 2 rot / 48 geprueft' = mond.r + mond.abstand der Uhr f00,
'nur 1 glaubwuerdige Werte aus 1 Fotos'). Ursache: KEIN Messfehler des Tors - der Minutenzeiger lag in 9 von 11 guten Fotos (gegen 11:30) ueber dem Mond, der
gegenueber dem Stundenzeiger steht; uhren_wandbild zaehlt nur 'freie' Monde (> 25 Grad vom Minutenzeiger). Klasse 'zeitveraenderliche Verdeckung': das Mass
bleibt ROT (Regel >= 3 Fotos), aber Tor-Zeile mit Ursache + Fotoauftrag (Uhrzeitfenster, die zu meiden sind) statt stumm '1 Foto'.
Rein: mond_zeitfenster (Geometrie der Zeiger), massliste_tor.aus_uhr auf einer Uhren-JSON wie im Lauf (Werte von kurz_20261216_092156).
Aufruf: tools/py tools/test_mond_verdeckung.py   rc 0 = gruen."""
import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uhren_wandbild as UW, massliste_tor as MT

FEHLER = []
def pruef(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: FEHLER.append(text)

def _in(fenster, hhmm):
    t = int(hhmm[:2]) * 60 + int(hhmm[3:])
    return any(int(a[:2]) * 60 + int(a[3:5]) <= t <= int(a[6:8]) * 60 + int(a[9:]) for a in fenster)

print("A Zeitfenster: Minutenzeiger ueber dem Mond (gegenueber Stundenzeiger)")
F = UW.mond_zeitfenster()
pruef(_in(F, "11:30"), f"11:30 gesperrt (Lauf: Stunde 346 Grad, Minute 179-190 Grad) - {F[:4]}")
pruef(not _in(F, "10:00") and not _in(F, "15:00"), "10:00 und 15:00 frei")
pruef(9 <= len(F) <= 11, f"etwa ein Fenster je 65 min zwischen 8 und 18 Uhr ({len(F)})")

print("B Massliste-Tor: ROT bleibt ROT, aber mit Ursache + Fotoauftrag")
fa = UW.mond_fotoauftrag(1, 10, 11)
U = {"f00": {"uhren": [{"vektor": {"zeiger": {"mond": {"r": 0.3223, "abstand": 1.0306}}, "punkte": {"fotos_gut": [{"foto": i} for i in range(11)], "werte": {
    "mond.r": {"wert": None, "n": 1, "je_foto_daten": [{"foto": 12, "wert": 0.3388}], "art": "exakt", "fotoauftrag": fa, "verdeckung": {"grund": "Minutenzeiger ueber dem Mond (< 25 Grad)"}},
    "mond.abstand": {"wert": None, "n": 1, "je_foto_daten": [{"foto": 12, "wert": 1.015}], "art": "exakt"}}}}}]}}
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td, "uhren_auto.json"); json.dump(U, open(p, "w"))
    out, _ = MT.aus_uhr(p, 0.0696)
r = {m["mass"]: m for m in out}
pruef(r["mond.r"]["status"] == "rot", "mond.r bleibt ROT (1 Foto < 3)")
pruef("Fotoauftrag" in r["mond.r"]["grund"] and "Minutenzeiger" in r["mond.r"]["grund"] and r["mond.r"].get("fotoauftrag"), f"Grund nennt Ursache + Fotoauftrag ({r['mond.r']['grund'][:110]})")
pruef(r["mond.abstand"]["status"] == "rot" and not r["mond.abstand"].get("fotoauftrag"), "ohne Fotoauftrag in der Messung: unveraendert")

print("ERGEBNIS:", "alles gruen" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
