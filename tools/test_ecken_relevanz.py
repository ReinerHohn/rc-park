#!/usr/bin/env python3
"""test_ecken_relevanz.py - Relevanzfilter der Ecken-Fotowahl (14.12.2026, synthetisch, < 3 s). Tore: Doku/projekt/pipeline/ecken_klickseite_1214/regel_relevanz.md T1.
Aufruf: tools/py tools/test_ecken_relevanz.py   rc 0 = alles ok.
Verwandt: tools/ecken_kantenpruefung.py (relevanz_mass, relevanz_urteil), tools/ecken_fotowahl.py (auswahl_relevanz), tools/ecken_klickseite.py."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
import ecken_kantenpruefung as KP
import ecken_fotowahl as EF

F = 0
def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1

rng = np.random.default_rng(1214)
def glatt(a): return cv2.GaussianBlur(a.astype(np.float32), (0, 0), 1.5)
def kante():                       # senkrechte Kante in der Mitte (Wand | Stein)
    a = np.full((600, 600), 200.0, np.float32); a[:, :300] = 90.0; return glatt(a) + rng.normal(0, 1, a.shape).astype(np.float32)
def ecke():                        # Wand-Dach-Ecke: senkrechte + waagerechte Kante
    a = kante(); a[300:, 300:] = 40.0; return glatt(a)
flaeche = np.full((600, 600), 190.0, np.float32) + rng.normal(0, 1, (600, 600)).astype(np.float32)
dunkel = kante() * 0.15
fern = np.full((600, 600), 190.0, np.float32); fern[:, :60] = 60.0; fern = glatt(fern)       # Kante nur am Rand, 250 px vom Punkt
P = [(300.0, 300.0)]

m_k = KP.relevanz_mass(kante(), P); m_e = KP.relevanz_mass(ecke(), P)
for nm, g, erw in (("Kantenbild", kante(), True), ("Eckenbild", ecke(), True), ("einfarbige Flaeche", flaeche, False), ("dunkles Bild", dunkel, False), ("Struktur nur weit vom Punkt", fern, False)):
    ok, grund = KP.relevanz_urteil(KP.relevanz_mass(g, P))
    pruef(ok == erw and (ok or bool(grund)), f"{nm}: {'bleibt' if ok else 'verworfen'} ({grund or 'ok'})")
pruef(m_e["zweit_mittel"] > m_k["zweit_mittel"] * 1.5, f"Zwei-Richtungs-Struktur (Ecke) hat hoehere Zweitstaerke als reine Kante ({m_e['zweit_mittel']:.1f} > {m_k['zweit_mittel']:.1f})")
pruef(set(m_k["staerke"]) == {12, 25, 50}, f"mehrskalig: Skalen {sorted(m_k['staerke'])}")

# Auswahl: hoechste Relevanz zuerst, Blickwinkel >= 20 Grad zu den schon gewaehlten
X = np.zeros(3)
def kc(name, az):
    C = 10.0 * np.array([np.sin(np.radians(az)), -np.cos(np.radians(az)), 0.0]); return (100.0, az, 0.0, C, name, {}, "/x/" + name)
liste = [(kc("a_rang1", 0), 9.0), (kc("b_nah_an_a", 5), 8.0), (kc("c_rang3", 30), 7.0), (kc("d_schwach", 60), 1.0), (kc("e_rang4", -40), 6.0)]
wahl, sp = EF.auswahl_relevanz(liste, X, 3, spreiz_min=20.0)
pruef([c[4] for c in wahl] == ["a_rang1", "c_rang3", "e_rang4"], f"Auswahl nach Relevanz, 5-Grad-Nachbar uebersprungen ({[c[4] for c in wahl]})")
pruef(sp >= 20.0, f"Blickspreizung {sp} Grad >= 20")
print("FEHLER gesamt:", F); sys.exit(1 if F else 0)
