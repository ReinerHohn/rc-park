#!/usr/bin/env python3
"""test_wolkenprobe_markierung.py - 13.12.2026: Finder-Befund 'strittig' (Fotos eben, Wolkenprobe widerspricht) wird NUR gekennzeichnet
(wolkenprobe_unsicher + wolkenprobe_grund), nie unterdrueckt (Zweig finder-wolke-3d-1213 wurde verworfen: 3D-Test mit Schwere 0 versteckte echte Fehler).
Prueft die echten Funktionen gruppe_werten / abweichung_bilanz.pakete / auto_schleife.arbeit_waehlen + auftrag_fleck (Attrappe, ohne GPU, < 3 s):
 (1) strittig (Wolke +-0,30 m, Fotos eben): Feld gesetzt, Grund nennt Vorzeichen + Punktzahl; Schwere/Art IDENTISCH zum Lauf ohne Malerei-Probe (Delta 0);
 (2) NICHT strittig (Probe sagt nein / Wolke flach = farbkante_flach / ohne Wolke) tragen das Feld nicht;
 (3) Attrappe/Phantomschutz: andere Wolke (wd +-0,5 m) liefert dieselbe Schwere wie ohne Probe - Kennzeichnung aendert keine Zahl;
 (4) Konsument: Paket mit gekennzeichnetem Fleck bleibt in der Arbeitsliste (nicht ausgeblendet), Reihenfolge nach Schwere unveraendert, Auftrag nennt 'FOTO-BELEG PRUEFEN'.
Aufruf: tools/py tools/test_wolkenprobe_markierung.py  (rc 0 = gruen)."""
import os, sys
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import abweichungsfinder as AF
import abweichung_bilanz as AB
import auto_schleife as AS
F = 0


def pruef(ok, t):
    global F
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F += 1


P = np.random.default_rng(3).normal(size=(80, 3)) * 0.3 + np.array([3.3, 18.3, 25.6])
infos = {n: dict(nr=n) for n in range(4)}


def wert(wm, probe):
    alt = AF.bildfest_probe, AF.farb_probe
    AF.bildfest_probe = lambda fl_, i_, art: (False, {}, [])
    AF.farb_probe = lambda fl_, i_, art: (probe, dict(punkte=40, dz_med_m=0.01))
    try:
        fl = [dict(nr=n, fl_m2=0.5, teil_m=2.0, abw_m=0.3, wolke_m=(None if wm is None else wm)) for n in range(4)]
        return AF.gruppe_werten("fehlt_kante", fl, [1.0] * 4, P, infos, None, False)[0]
    finally:
        AF.bildfest_probe, AF.farb_probe = alt


for wm in (0.30, -0.30, 0.5, -0.5):
    a, o = wert(wm, True), wert(wm, False)
    pruef(a.get("wolkenprobe_unsicher") is True and "Wolkenpunkte 4" in a.get("wolkenprobe_grund", "") and "Probepunkte 40" in a["wolkenprobe_grund"]
          and ("+" if wm > 0 else "-") in a["wolkenprobe_grund"].split("Vorzeichen")[1][:2],
          f"(1/3) wd {wm:+.2f}: Feld gesetzt, Grund {a.get('wolkenprobe_grund', '')[:70]}")
    pruef(a["schwere"] == o["schwere"] and a["art"] == o["art"] == "fehlt_kante", f"(1/3) wd {wm:+.2f}: Schwere {a['schwere']} = ohne Probe {o['schwere']} (Delta 0), Art {a['art']}")
pruef("wolkenprobe_unsicher" not in wert(0.30, False), "(2) Probe sagt nein: kein Feld")
fk = wert(0.05, True)
pruef(fk["art"] == "farbkante_flach" and "wolkenprobe_unsicher" not in fk, "(2) Wolke flach (belegt, Schwere 0): kein Feld")
pruef("wolkenprobe_unsicher" not in wert(0.15, True), "(2) im Band (weiches Band): kein Feld")
pruef(wert(None, True).get("art") == "farbkante_flach" and "wolkenprobe_unsicher" not in wert(None, True), "(2) ohne Wolke: kein Feld")
# (4) Konsument
fle = []
for i, (wm, probe, s) in enumerate(((0.30, True, 0), (0.30, False, 0))):
    b = wert(wm, probe); b.update(id=i + 1, spur=f"s{i}", seite="Nord", bild=None, fotos=["a.jpg", "b.jpg"]); fle.append(b)
fle[1]["mitte"] = [x + 30 for x in fle[1]["mitte"]]; fle[1]["kasten"] = [[x + 30 for x in k] for k in fle[1]["kasten"]]
Pk = AB.pakete(fle, 2.0)
mark = [p for p in Pk if p["wolkenprobe_unsicher"]]
pruef(len(Pk) == 2 and len(mark) == 1 and any(f["wolkenprobe_unsicher"] for f in mark[0]["flecken"]), f"(4) beide Pakete in der Liste ({len(Pk)}), davon 1 gekennzeichnet")
wahl, rest = AS.arbeit_waehlen(Pk, [], max_n=5)
pruef(len(wahl) == 2, f"(4) arbeit_waehlen blendet das gekennzeichnete Paket nicht aus ({len(wahl)} von 2)")
txt = AS.auftrag_fleck(mark[0], "schwabentor-1122", "t", "x", "/wt", "zw")
pruef("FOTO-BELEG PRUEFEN" in txt and "NICHT ausgeblendet" in txt, "(4) Auftrag nennt 'FOTO-BELEG PRUEFEN'")
ohne = [p for p in Pk if not p["wolkenprobe_unsicher"]][0]
pruef("FOTO-BELEG PRUEFEN" not in AS.auftrag_fleck(ohne, "schwabentor-1122", "t", "x", "/wt", "zw"), "(4) ungekennzeichnetes Paket: kein Hinweis")
print("FEHLER gesamt:", F)
sys.exit(1 if F else 0)
