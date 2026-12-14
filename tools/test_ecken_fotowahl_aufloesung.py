#!/usr/bin/env python3
"""test_ecken_fotowahl_aufloesung.py - Fotowahl der Klickseite: Aufloesungsmass + Geaest-/Rauschmass (14.12.2026, Zweig fotowahl-aufloesung-1214; synthetisch, < 10 s, CPU; tools/py).
Anlass (Kontaktbild L9/B9/R10): L ames vf_017 = kahle Aeste vor Himmel (Gruenfilter sieht nur Laub), R ames vf_221 = Kandidat nur wenige Pixel gross, R vf_002 klein/unklar. Klasse:
Foto zeigt den Punkt, aber nicht aufloesbar (zu kleine Abbildung) oder durch Strukturrauschen (Geaest) gestoert; die Wahl kannte weder px je Meter noch Rauschen.
T1 aufloesung: tor_px = f_px * METER_TOR / Tiefe; nah = ok, fern (zu kleine Abbildung) = nicht ok mit Zahl im Grund; Punkt hinter der Kamera = nicht ok
T2 rausch_mass: synthetische Aeste (viele duenne dunkle Linien vor hellem Himmel, alle Richtungen) = rauschig; gute Ecke (Dach/Wand, grosse Kanten) und regelmaessiges Ziegelmuster = nicht rauschig
T3 bewerte: Reihenfolge Aufloesung vor Rauschen, Grund + Art; gute Ecke nah = ok
T4 rang_faktor: 1,0 bis ABZUG_AB, danach fallend, nie < 0,5; hartes Aus nur ueber rausch_urteil
T5 auswahl_lage(zurueck=): zurueckgestellte Fotos nie in der Hauptliste, eingeklappt (weitere) mit Grund, Lagebeleg nie berechnet, Zaehlung + Zeile; zu wenige ohne sie -> wieder zugelassen (Notfall, Zeile nennt es)
T6 Verdrahtung: ecken_klickseite.sichtfotos_je_ecke ruft ecken_aufloesung.bewerte und uebergibt zurueck=
Verwandt: tools/ecken_aufloesung.py, tools/ecken_fotowahl.py (auswahl_lage), tools/ecken_klickseite.py, tools/tor_meter.py, Doku/projekt/pipeline/ecken_klickseite_1214/regel_aufloesung.md"""
import os, sys, inspect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2

F = 0
def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1

import ecken_aufloesung as EA, ecken_fotowahl as EF, tor_meter as TM

def kam(z, f=3000.0, t=(0.0, 0.0, None)):
    return {"rvec": [0.0, 0.0, 0.0], "t": [0.0, 0.0, float(z)], "f_px": f, "cx": 2000.0, "cy": 1500.0, "bild": [4000, 3000]}

P = np.array([[0.0, 0.0, 0.0], [0.3, 0.0, 0.1], [0.0, 0.3, -0.1]])

# T1
a_nah = EA.aufloesung(kam(20.0), P); a_fern = EA.aufloesung(kam(100.0), P)
pruef(abs(a_nah["tor_px"] - 3000.0 * TM.METER_TOR / (20.0 + P.mean(0)[2])) < 0.5, f"T1 tor_px = f*METER_TOR/Tiefe ({a_nah['tor_px']:.1f})")
pruef(EA.aufloesung_urteil(a_nah)[0], "T1 nah (18 px je Tor) = aufloesbar")
ok_f, gr_f = EA.aufloesung_urteil(a_fern)
pruef((not ok_f) and "zu klein" in gr_f and f"{a_fern['tor_px']:.1f}" in gr_f, f"T1 fern = zu klein abgebildet, Zahl im Grund: '{gr_f}'")
pruef(not EA.aufloesung_urteil(EA.aufloesung(kam(-5.0), P))[0], "T1 Punkt hinter der Kamera = nicht ok")
pruef(a_nah["px_je_m"] > a_fern["px_je_m"] and a_nah["radius_px"] > a_fern["radius_px"], "T1 px je m und Kandidatenradius in px fallen mit der Entfernung")

# T2
rng = np.random.RandomState(7)
ast = np.full((400, 400, 3), 225, np.uint8)
for _ in range(260):
    x, y = rng.randint(0, 400, 2); w = rng.uniform(0, np.pi); l = rng.randint(30, 120)
    cv2.line(ast, (int(x), int(y)), (int(x + l * np.cos(w)), int(y + l * np.sin(w))), (40, 40, 40), int(rng.randint(1, 3)))
ecke = np.full((400, 400, 3), 225, np.uint8); cv2.fillPoly(ecke, [np.array([[0, 400], [0, 200], [200, 200], [400, 120], [400, 400]])], (140, 150, 160))
cv2.line(ecke, (200, 200), (200, 400), (60, 60, 60), 3); cv2.rectangle(ecke, (60, 260), (120, 340), (50, 50, 60), -1)
ziegel = np.full((400, 400, 3), 150, np.uint8)
for r in range(0, 400, 20):
    cv2.line(ziegel, (0, r), (400, r), (205, 205, 205), 2)
    for c in range((r // 20 % 2) * 20, 400, 40): cv2.line(ziegel, (c, r), (c, r + 20), (205, 205, 205), 2)
m_ast, m_ecke, m_zie = EA.rausch_mass(ast), EA.rausch_mass(ecke), EA.rausch_mass(ziegel)
pruef(not EA.rausch_urteil(m_ast)[0] and "Geaest" in EA.rausch_urteil(m_ast)[1], f"T2 Aeste rauschig (dichte {m_ast['dichte']:.2f}, unkoh {m_ast['unkoh']:.2f}, dunkel_fein {m_ast['dunkel_fein']:.3f}): '{EA.rausch_urteil(m_ast)[1]}'")
pruef(EA.rausch_urteil(m_ecke)[0], f"T2 gute Ecke nicht rauschig (dichte {m_ecke['dichte']:.2f})")
pruef(EA.rausch_urteil(m_zie)[0], f"T2 Ziegelmuster nicht rauschig (dichte {m_zie['dichte']:.2f}, unkoh {m_zie['unkoh']:.2f}, dunkel_fein {m_zie['dunkel_fein']:.3f})")
pruef(EA.rausch_mass(None)["dichte"] == 0.0, "T2 kein Ausschnitt -> Nullmass (nie Absturz)")

# T3
b1 = EA.bewerte(kam(100.0), P, ecke); b2 = EA.bewerte(kam(20.0), P, ast); b3 = EA.bewerte(kam(20.0), P, ecke); b4 = EA.bewerte(kam(100.0), P, ast)
pruef((not b1["ok"]) and b1["art"] == "aufloesung", f"T3 gute Ecke, aber zu fern: art {b1['art']} ('{b1['grund']}')")
pruef((not b2["ok"]) and b2["art"] == "rauschen", f"T3 nah, aber Aeste: art {b2['art']}")
pruef(b3["ok"] and b3["faktor"] == 1.0 and b3["grund"] == "", "T3 gute Ecke nah = ok, kein Rangabzug")
pruef(b4["art"] == "aufloesung", "T3 beides: Aufloesung zuerst genannt")

# T4
pruef(EA.rang_faktor(dict(dichte=0.10)) == 1.0 and EA.rang_faktor(dict(dichte=EA.ABZUG_AB)) == 1.0, "T4 unter ABZUG_AB kein Abzug")
fk = [EA.rang_faktor(dict(dichte=d)) for d in (0.30, 0.38, 0.45, 0.9)]
pruef(all(fk[i] >= fk[i + 1] for i in range(3)) and fk[0] < 1.0 and min(fk) >= 0.5, f"T4 Abzug steigt mit der Dichte, nie unter 0,5 ({[round(x, 2) for x in fk]})")

# T5
X = np.zeros(3)
def kc(name, az):
    C = 10.0 * np.array([np.sin(np.radians(az)), -np.cos(np.radians(az)), 0.0]); return (100.0, az, 0.0, C, name, {}, "/x/" + name)
def lage(ok): return dict(ok=ok, abstand_px=5.0, tol_px=23.0, grund="")
gut = [(kc(f"g{i}", 40 * i - 100), 5.0 - i * 0.1) for i in range(6)]
zur = [(kc("z_hoch", 10), 9.0, "zu klein abgebildet (4,2 px je 0,12 m)"), (kc("z_ast", 70), 8.0, "Geaest/Rauschen (Kantendichte 0,55)")]
gerufen = []
def hol(c): gerufen.append(c[4]); return lage(True)
E = EF.auswahl_lage(gut, hol, X, n=4, zurueck=zur)
haupt = [c[4] for c in E["wahl"]]; weit = [c[4] for c in E["weitere"]]
pruef(not any(n.startswith("z_") for n in haupt), f"T5 zurueckgestellte nie in der Hauptliste ({haupt})")
pruef("z_hoch" in weit and "z_ast" in weit, f"T5 eingeklappt unter weitere ({weit})")
pruef(not any(n.startswith("z_") for n in gerufen), "T5 Lagebeleg nie fuer zurueckgestellte berechnet")
pruef(E["lagen"]["z_hoch"]["ok"] is False and "zu klein" in E["lagen"]["z_hoch"]["grund"], f"T5 Grund steht im lagen-Eintrag ('{E['lagen'].get('z_hoch', {}).get('grund')}')")
pruef(E.get("n_zurueck") == 2 and "zurueckgestellt" in E["zeile"] and "1 x zu klein" in E["zeile"] and "1 x Geaest" in E["zeile"], f"T5 Zaehlung + Zeile: '{E['zeile']}'")
gerufen.clear()
E2 = EF.auswahl_lage(gut[:1], hol, X, n=4, zurueck=zur)
haupt2 = [c[4] for c in E2["wahl"]]
pruef(len(haupt2) >= 2 and not E2["notfall"] and E2.get("zurueck_zugelassen"), f"T5 nur 1 gutes Foto -> zurueckgestellte wieder zugelassen ({haupt2})")
pruef("wieder zugelassen" in E2["zeile"], f"T5 Zeile nennt die Zulassung: '{E2['zeile'][-160:]}'")
E3 = EF.auswahl_lage(gut, hol, X, n=4)
pruef(E3.get("n_zurueck", 0) == 0 and "zurueckgestellt" not in E3["zeile"], "T5 ohne zurueck: unveraendert (Zeile ohne Zusatz)")

# T6
import ecken_klickseite as KS
q = inspect.getsource(KS.sichtfotos_je_ecke)
pruef("ecken_aufloesung" in q and "bewerte" in q and "zurueck=" in q, "T6 sichtfotos_je_ecke ruft ecken_aufloesung.bewerte und uebergibt zurueck=")
pruef("rang_faktor" in inspect.getsource(EA.bewerte) or "faktor" in inspect.getsource(EA.bewerte), "T6 Rangabzug in bewerte")

print("FEHLER:", F) if F else print("test_ecken_fotowahl_aufloesung: alle gruen")
sys.exit(1 if F else 0)
