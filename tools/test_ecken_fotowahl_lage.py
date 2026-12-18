#!/usr/bin/env python3
"""test_ecken_fotowahl_lage.py - Fotowahl der Klickseite nur mit Lagebeleg (14.12.2026, Zweig fotowahl-lage-1214; synthetisch, < 10 s, CPU; tools/py).
Anlass: L7 - Seitenfotos mit 'Lage unbelegt: naechster Kantenschnitt 65 px vom Kandidaten (erlaubt 23 px)' wurden trotzdem als Klickfoto angeboten (Klasse: Warnung statt Auswahl).
T1 unbelegte Fotos nie in der Hauptliste (auch wenn sie den hoechsten Rang haben); Rangfolge + Blickspreizung >= 20 Grad unter den belegten bleiben.
T2 Pool: ein belegtes Foto mit niedrigem Rang hinter vielen unbelegten wird noch gefunden (Pool > n).
T3 weniger als 2 belegte -> notfall True, Hinweistext 'Zu wenige Fotos mit belegter Lage'; unbelegte duerfen als weitere genutzt werden.
T4 Zaehlung belegt/verworfen im Ergebnis (Seitenkopf nennt sie, nie still).
T5 Seite: weitere Fotos eingeklappt (Taste), Tor fuer den eigenen Punkt: Tipp in Foto ohne Lagebeleg wird ausserhalb des Notfalls nicht gezaehlt.
Verwandt: tools/ecken_fotowahl.py (auswahl_lage), tools/ecken_klickseite.py, tools/test_ecken_relevanz.py, tools/test_ecken_uebersicht_lage.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import ecken_fotowahl as EF

F = 0
def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1

X = np.zeros(3)
def kc(name, az):
    C = 10.0 * np.array([np.sin(np.radians(az)), -np.cos(np.radians(az)), 0.0]); return (100.0, az, 0.0, C, name, {}, "/x/" + name)
def lage(ok): return dict(ok=ok, abstand_px=5.0 if ok else 65.0, tol_px=23.0, grund="" if ok else "naechster Kantenschnitt 65 px vom Kandidaten (erlaubt 23 px)")

# T1/T4: hoechster Rang ist unbelegt
liste = [(kc("u1_rang1", 0), 9.0), (kc("u2_rang2", 40), 8.5), (kc("b1_rang3", 80), 8.0), (kc("b2_nah", 85), 7.5), (kc("b3_rang5", -60), 7.0), (kc("b4_rang6", 140), 6.0), (kc("u3", -120), 5.0)]
lagen = {c[4]: lage(c[4].startswith("b")) for c, _ in liste}
E = EF.auswahl_lage(liste, lagen, X, n=5)
namen = [c[4] for c in E["wahl"]]
pruef(not any(n.startswith("u") for n in namen), f"T1 unbelegte nie in der Hauptliste ({namen})")
pruef(namen == ["b1_rang3", "b3_rang5", "b4_rang6"], f"T1 Rangfolge + Spreizung >= 20 Grad unter den belegten (b2 5 Grad neben b1 uebersprungen): {namen}")
pruef(E["spreizung"] >= 20.0, f"T1 Blickspreizung {E['spreizung']} Grad >= 20")
pruef(E["n_belegt"] == 4 and E["n_unbelegt"] == 3 and E["n_geprueft"] == 7, f"T4 Zaehlung belegt/unbelegt/geprueft {E['n_belegt']}/{E['n_unbelegt']}/{E['n_geprueft']}")
pruef([c[4] for c in E["weitere"]] == ["u1_rang1", "u2_rang2", "u3"], f"T1 unbelegte stehen nur unter 'weitere' ({[c[4] for c in E['weitere']]})")
pruef(E["notfall"] is False and E["hinweis"] == "", "T3 genug belegte -> kein Notfall, kein Hinweis")
pruef("belegt" in E["zeile"] and "4" in E["zeile"] and "3" in E["zeile"], f"T4 Kopfzeile nennt Anzahl: '{E['zeile']}'")

# T2/T3: Pool, nur das letzte Foto ist belegt
viele = [(kc(f"u{i}", 30 * i - 150), 10.0 - i) for i in range(10)] + [(kc("b_spaet", 170), 0.5)]
lg2 = {c[4]: lage(c[4] == "b_spaet") for c, _ in viele}
E2 = EF.auswahl_lage(viele, lg2, X, n=5)
pruef([c[4] for c in E2["wahl"]] == ["b_spaet"], f"T2 spaetes belegtes Foto aus dem Pool gefunden ({[c[4] for c in E2['wahl']]})")
pruef(E2["notfall"] is True and "Zu wenige Fotos mit belegter Lage" in E2["hinweis"], f"T3 <2 belegt -> Hinweis ({E2['hinweis'][:70]})")
pruef(len(E2["weitere"]) >= 2, f"T3 unbelegte nutzbar als weitere ({len(E2['weitere'])})")
E4 = EF.auswahl_lage([], {}, X, n=5)
pruef(E4["notfall"] is True and E4["wahl"] == [] and E4["weitere"] == [], "T3 leere Eingabe -> Notfall, nichts gewaehlt, kein Absturz")

# T5: Seitentext
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ecken_klickseite.py")).read()
pruef("Weitere Fotos (Lage nicht belegt, nur im Notfall)" in src, "T5 Seite hat eingeklappte Liste 'Weitere Fotos (Lage nicht belegt, nur im Notfall)'")
pruef("e.hinweis" in src, "T5 roter Hinweis im Seitentext")
pruef("ohne Lagebeleg" in src, "T5 Tor eigener Punkt: Tipp ohne Lagebeleg wird gemeldet")
print("FEHLER gesamt:", F); sys.exit(1 if F else 0)
