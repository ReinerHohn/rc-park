#!/usr/bin/env python3
"""test_galerie_streben_phantom.py - fester Test (05.12.2026, Befund BL1/BL2 Nordgalerie, Ist-Pruefung auf Stand auto12050603).
Bild audit/neben_detail_vorbau_f00.jpg: offene Laube + 6 Konsolen stehen (BL1/BL2 behoben), aber UNTER der Galerie stehen 7 statt 6 Streben - die letzten drei
im halben Abstand (u 2.63 / 3.45 / 4.30; Foto IMG_20261106_113206: 6 gleichmaessige Streben, Abstand ~1.55 m). Ursache (galerie_punkte.json 'orte'):
streben_je_ort nimmt einen Ort schon bei >= 3 dunklen Fotos und >= 60 % der ENTSCHEIDENDEN (hell+dunkel) - der Ort u 3.446 ist in 34 von 40 guten Fotos
'unbestimmt' (dunkel 6, hell 0) -> 100 % von 6 Fotos = Strebe. Der echte Endort u 4.299 sieht in Zahlen gleich aus (dunkel 4, unbestimmt 36: Endstrebe vor dem
dunklen Steinpfeiler). Klasse: Ort ohne Mehrheit der guten Fotos wird gebaut, weil nur die Entscheider zaehlen.
Fix: bauteile.streben_ohne_phantome - ein Ort ohne Mehrheit (dunkel < 50 % der guten Fotos) gilt nur, wenn eine ebenfalls aus Fotokanten TRIANGULIERTE Konsole
(ebenen_masse konsolen.lage, 28+ Fotos je Konsole) innerhalb der Konsolenbreite + ORT_TOL liegt; sonst nicht gebaut + Beleg. Ohne Orte (Zahlenmehrheit) oder ohne
Konsolen unveraendert.
  1. Realdaten 05.12.: 7 Orte, 6 Konsolen -> 6 Streben, verworfen genau u 3.446 (Grund im Beleg).
  2. Endstrebe vor dem Steinpfeiler (dunkel 4, unbestimmt 36) MIT Konsole bleibt.
  3. Ort mit Mehrheit (dunkel >= 50 %) bleibt auch ohne Konsole (Konsole kann fehlen, Strebe steht am Foto).
  4. Zahlenmehrheit (keine 'orte') und fehlende Konsolen: unveraendert.
  5. Ergebnis haelt u/mad/orte parallel (Laenge), anzahl nachgefuehrt.
  6. ROTE PROBE OHNE_STREBEN_PHANTOM=1: alter Weg laesst 7 Streben.
< 2 s, CPU."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import bauteile as B

F = []
def pruef(ok, t):
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F.append(t)

# Realdaten audit/galerie_punkte.json (streben) + audit/ebenen_masse.json (f00_vb0.konsolen.lage), Stand auto12050603
ST = dict(anzahl=7, u=[-3.605, -2.026, -0.508, 1.059, 2.625, 3.446, 4.299], mad=[0.034, 0.017, 0.018, 0.014, 0.009, 0.083, 0.044], fotos_gut=40, einig=4, methode="je_ort",
          orte=[dict(dunkel=32, hell=0, unbestimmt=8), dict(dunkel=35, hell=0, unbestimmt=5), dict(dunkel=30, hell=1, unbestimmt=9), dict(dunkel=30, hell=3, unbestimmt=7),
                dict(dunkel=29, hell=0, unbestimmt=11), dict(dunkel=6, hell=0, unbestimmt=34), dict(dunkel=4, hell=0, unbestimmt=36)])
KO = [[-3.645, -3.52], [-2.083, -1.833], [-0.583, -0.307], [1.093, 1.293], [2.592, 2.842], [4.155, 4.405]]

if not hasattr(B, "streben_ohne_phantome"):
    pruef(False, "bauteile.streben_ohne_phantome fehlt (Stand vor dem Fix: 7 Streben unter 6 Konsolen)")
else:
    S2, verw = B.streben_ohne_phantome(ST, KO)
    pruef(len(S2["u"]) == 6 and S2["anzahl"] == 6, f"7 Orte + 6 Konsolen -> 6 Streben (ist {len(S2['u'])})")
    pruef([round(u, 2) for u in S2["u"]] == [-3.6, -2.03, -0.51, 1.06, 2.62, 4.3], f"Streben u {S2['u']}")
    pruef(len(verw) == 1 and abs(verw[0]["u"] - 3.446) < 1e-6 and "Konsole" in verw[0]["grund"], f"verworfen genau u 3.446 mit Grund: {verw}")
    pruef(4.299 in S2["u"], "Endstrebe vor dem Steinpfeiler (dunkel 4, unbestimmt 36) bleibt, weil eine Konsole bei 4.28 steht")
    pruef(len(S2["mad"]) == 6 and len(S2["orte"]) == 6, "u, mad, orte bleiben parallel")
    S3, v3 = B.streben_ohne_phantome(ST, [])
    pruef(len(S3["u"]) == 7 and not v3, "ohne triangulierte Konsolen keine Pruefung moeglich -> unveraendert")
    ST_M = dict(ST, orte=[dict(o) for o in ST["orte"]]); ST_M["orte"][5] = dict(dunkel=26, hell=2, unbestimmt=12)
    S4, v4 = B.streben_ohne_phantome(ST_M, KO)
    pruef(len(S4["u"]) == 7 and not v4, "Ort mit Mehrheit der guten Fotos (26 von 40 dunkel) bleibt auch ohne Konsole")
    ST_Z = {k: v for k, v in ST.items() if k not in ("orte", "methode")}
    S5, v5 = B.streben_ohne_phantome(ST_Z, KO)
    pruef(len(S5["u"]) == 7 and not v5, "Zahlenmehrheit (keine 'orte') unveraendert")
    os.environ["OHNE_STREBEN_PHANTOM"] = "1"
    S6, v6 = B.streben_ohne_phantome(ST, KO)
    pruef(len(S6["u"]) == 7, "ROTE PROBE OHNE_STREBEN_PHANTOM=1: alter Weg, 7 Streben")
    del os.environ["OHNE_STREBEN_PHANTOM"]
    ST_in = dict(ST); streben_vorher = list(ST["u"]); B.streben_ohne_phantome(ST_in, KO)
    pruef(ST_in["u"] == streben_vorher and len(ST_in["u"]) == 7, "Eingabe wird nicht veraendert")

print("FEHLER: %d" % len(F) if F else "ALLES OK")
sys.exit(1 if F else 0)
