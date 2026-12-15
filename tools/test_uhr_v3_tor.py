#!/usr/bin/env python3
"""test_uhr_v3_tor.py - Probe des V3-Uhr-Finder-Tors (tools/uhr_v3_tor.py, 14.12.2026, G5). Attrappen aus ECHTEN Werten der Kurzkette 221616 / Bezug 190911.
  1 Zone V3 2,45 gegen alt 0,90 (Nord-Uhr) -> alt gewinnt
  2 Zone V3 0,50 gegen alt 0,90 -> V3 gewinnt
  3 Unterschied < GLEICHSTAND (0,91 gegen 0,90) -> alt
  4 nicht gemessen (None) -> alt (kein Baukasten ohne Tor)
  5 zone_summe: Gesims 4,7 m unter der Uhrmitte zaehlt, Fleck der Gegenuhr (11,7 m entfernt) und Fleck 6 m ueber der Uhr zaehlen nicht
  6 Generator: U['v3_tor'] gewaehlt 'alt' -> bauteile.uhren_aus_json ueberspringt uhr_v3_bauen (Quelltextprobe), ERZWINGEN ueberstimmt
Aufruf: tools/py tools/test_uhr_v3_tor.py   (CPU, < 2 s)"""
import os, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import uhr_v3_tor as T

fehler = []
def pruefe(name, ok):
    print(("    ok    " if ok else "    ROT   ") + name)
    if not ok: fehler.append(name)

pruefe("1 V3 2,45 gegen alt 0,90 -> alt", T.entscheiden_v3(2.45, 0.90)[0] == "alt")
pruefe("2 V3 0,50 gegen alt 0,90 -> v3", T.entscheiden_v3(0.50, 0.90)[0] == "v3")
pruefe("3 Gleichstand 0,91 gegen 0,90 -> alt", T.entscheiden_v3(0.91, 0.90)[0] == "alt" and T.entscheiden_v3(0.86, 0.90)[0] == "alt")
pruefe("4 nicht gemessen -> alt", T.entscheiden_v3(None, 0.9)[0] == "alt" and T.entscheiden_v3(0.1, None)[0] == "alt")
P = (3.73, 15.48, 32.386); r = 2.5015
bf = [dict(mitte=[3.4, 13.2, 27.7], schwere=1.061),      # Gesims unter der Uhr (z 4,7 m tiefer, Abstand 2,3 m)
      dict(mitte=[3.5, 15.6, 30.6], schwere=1.43),       # rest_rueckschritt in der Uhr
      dict(mitte=[-7.9, 16.1, 33.8], schwere=0.188),     # Gegenuhr-Seite (11,7 m weg)
      dict(mitte=[3.5, 15.0, 40.0], schwere=0.7)]        # 7,6 m ueber der Uhrmitte
s, n = T.zone_summe(bf, P, r)
pruefe(f"5 zone_summe zaehlt Gesims + Uhr, nicht Gegenseite/Hoehe (Summe {s}, n {n})", n == 2 and abs(s - 2.491) < 1e-6)
q = open(os.path.join(HIER, "bauteile.py"), encoding="utf-8").read()
pruefe("6 Generator liest v3_tor.gewaehlt + RCPARK_UHR_V3_ERZWINGEN", 'RCPARK_UHR_V3_ERZWINGEN' in q and '(U.get("v3_tor") or {}).get("gewaehlt") != "alt"' in q)
# 7-9 (15.12.2026, Kette 000654 entschied Nord 'v3' auf 30 Kameras, Vollsatz sagt alt): STABILE Entscheidung ueber zwei unabhaengige Kameraschnitte
pruefe("7 Nord echte Werte: Schnitt a V3 8,87 < alt 10,96, Vollsatz-Zone V3 9,44 > alt 7,32 -> alt", T.entscheiden_schnitte([(8.87, 10.96), (9.44, 7.32)])[0] == "alt")
pruefe("8 beide Schnitte V3 vorn (Sued Lauf 1: 2,41 < 4,47 und 2,0 < 3,0) -> v3", T.entscheiden_schnitte([(2.41, 4.47), (2.0, 3.0)])[0] == "v3")
pruefe("9 nur ein Schnitt / ein Schnitt None -> alt", T.entscheiden_schnitte([(2.41, 4.47)])[0] == "alt" and T.entscheiden_schnitte([(2.41, 4.47), (None, 3.0)])[0] == "alt")
pruefe("10 Gleichstand in einem Schnitt (V3 7,80 / alt 7,76) -> alt", T.entscheiden_schnitte([(2.41, 4.47), (7.80, 7.76)])[0] == "alt")
print("ERGEBNIS: " + ("alle Pruefungen bestanden" if not fehler else f"{len(fehler)} ROT"))
sys.exit(1 if fehler else 0)
