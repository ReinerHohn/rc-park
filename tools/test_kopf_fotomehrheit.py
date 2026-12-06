#!/usr/bin/env python3
"""test_kopf_fotomehrheit.py - Bauteil nur aus der MEHRHEIT der Fotos, die die Stelle sehen (06.12.2026, Fleck auto12051636#2 Teil "Kasten ueber der Uhr"), < 5 s, CPU.

Aufruf: tools/py tools/test_kopf_fotomehrheit.py   (rc 0 = alle Proben gruen, rc 1 = Fehler)
Verwandt: tools/test_linien_kopf_statt_loch.py (Parallaxe-Veto derselben Stelle, 05.12.), tools/gestalt_quelle.py (gueltig), tools/linien_bauteile.py (balkenkoepfe).
Befund: Abweichungsfinder Lauf auto12051636 Fleck 2 Sued, Teil 3 "Kasten ueber der Uhr" (10-16 % der Fleckflaeche, x -8,0..-7,6, y 13,2..14,3, z 35,3..36,0):
elemente.json 'Balkenkopf-Reihe f01: 2 von 2 gebaut, z 35.40-35.80' (gestalt_quelle linien_bauteile n_fotos 3, fotos []). Fotos commons_orig2__052/__044: dort
glatter Putz; die echten Konsolen sitzen 1 m tiefer (z ~34,2-34,8). Sweep f01 (ebenen/f01_wand/sweep.npz): Kantenhaufen u -3,05 aus 3 von 24 Referenzfotos, die die
Umgebung sehen, u 1,05 aus 4 von 19; echte Koepfe 19 von 24 bzw. 19 von 28.
KLASSE: 'n_fotos >= 3' ist ein absoluter Zaehler - eine Sweep-MINDERHEIT (Sichtstrahl-Schmiere, Randhaufen) belegt damit eine Gestalt, obwohl die Mehrheit der
Fotos, die dieselbe Stelle sehen, dort nichts zeigt ("Fotos uneinig -> Teil nicht bauen", SPEC_GESTALT_AUS_FOTOKANTEN). Die Parallaxe-Gegenprobe (05.12.) greift
nur, wenn sie messbar ist; ohne Messung blieb die Minderheit gebaut.
Regel (generisch): (1) gestalt_quelle.gueltig: traegt eine Foto-Messung fotos_gesehen, braucht n_fotos >= MEHRHEIT_SEHEND x fotos_gesehen, sonst ungueltig (rot in
quellen_waechter/BAUWEISE). (2) linien_bauteile zaehlt je Kopf fotos_gesehen (Referenzfotos mit Sweep-Punkten im Umkreis) und verwirft Minderheits-Haufen mit Grund;
die Reihe gibt fotos_gesehen an die gestalt_quelle weiter. (3) Kein stilles Verschwinden: Einzelkopf ohne Reihe/Beleg steht mit Grund in der Verwurfsliste.
Gegenproben: Kopf aus 18 von 24 Fotos bleibt; Messung ohne fotos_gesehen unveraendert gueltig; Reihe ohne Umgebungspunkte (Test 05.12.) unveraendert.
"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import linien_bauteile as L
import gestalt_quelle as GQ
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def wand(rng, n_ref=24, n=200):
    """Glatte Wand u -5..5, z 33..37 (w ~ 0) aus n_ref Referenzfotos: jedes Foto SIEHT die ganze Flaeche."""
    P = np.c_[rng.uniform(-5, 5, n_ref * n), rng.uniform(33, 37, n_ref * n), rng.normal(0, 0.02, n_ref * n)]
    return P, np.repeat(np.arange(n_ref), n)


def kopf(rng, uc, refs, z0=35.4, z1=35.8, w=0.28, n=60):
    return np.c_[rng.uniform(uc - 0.35, uc + 0.35, n), rng.uniform(z0, z1, n), rng.normal(w, 0.02, n)], rng.choice(refs, n)


def lauf(P, R, messen=None):
    dmin = 0.0696; zone = [-6, 6, 0, 40]
    return L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], R, zone, [], 0.3, 39.0, [], dmin, messen)


def main():
    rng = np.random.default_rng(11)
    # (1) gestalt_quelle.gueltig: Mehrheit der sehenden Fotos
    ok3, g3 = GQ.gueltig(GQ.messung("linien_bauteile", n_fotos=3, fotos_gesehen=24, typ="balkenkopf_reihe"))
    pruef(not ok3 and "Mehrheit" in g3, f"ROT-FALL gestalt_quelle 3 von 24 sehenden Fotos ist KEIN Fotobeleg: {ok3} {g3}")
    ok18, g18 = GQ.gueltig(GQ.messung("linien_bauteile", n_fotos=18, fotos_gesehen=24))
    pruef(ok18, f"Gegenprobe: 18 von 24 sehenden Fotos gueltig: {g18}")
    ok_alt, g_alt = GQ.gueltig(GQ.messung("linien_bauteile", n_fotos=3))
    pruef(ok_alt, f"Gegenprobe: Messung ohne fotos_gesehen bleibt wie bisher gueltig: {g_alt}")

    # (2) Phantom-Reihe wie f01 z 35,4-35,8: zwei Sweep-Haufen aus 3 von 24 Fotos, Parallaxe nicht messbar (messen -> None)
    Pw, Rw = wand(rng)
    a, ra = kopf(rng, -3.05, [0, 1, 2]); b, rb = kopf(rng, 1.05, [3, 4, 5])
    P = np.vstack([Pw, a, b]); R = np.concatenate([Rw, ra, rb])
    for nm, me in (("ohne Parallaxe-Funktion", None), ("Parallaxe nicht messbar", lambda h: None)):
        rk, Hk = lauf(P, R, me)
        pruef(not rk, f"ROT-FALL {nm}: Sweep-Minderheit (3 von 24 sehenden Fotos) baut keine Reihe: {[(r['n'], r['u'], r['z0']) for r in rk]}")
        gr = [str(h.get("verworfen")) for h in Hk]
        pruef(sum("Mehrheit" in g for g in gr) >= 2, f"{nm}: beide Haufen mit Grund 'Mehrheit' verworfen: {[g[:90] for g in gr]}")

    # Gegenprobe: echte Reihe aus 18 von 24 Fotos bleibt, traegt fotos_gesehen weiter
    a, ra = kopf(rng, -3.05, list(range(18)), n=200); b, rb = kopf(rng, 1.05, list(range(6, 24)), n=200)   # echte Koepfe f01: 171-332 Punkte
    P2 = np.vstack([Pw, a, b]); R2 = np.concatenate([Rw, ra, rb])
    rk2, _ = lauf(P2, R2)
    pruef(len(rk2) == 1 and rk2[0]["n"] == 2, f"Gegenprobe: Reihe aus 18 von 24 Fotos gebaut: {[(r['n'], r['u']) for r in rk2]}")
    pruef(bool(rk2) and isinstance(rk2[0].get("fotos_gesehen"), int) and rk2[0]["fotos_gesehen"] >= 18,
          f"Reihe traegt fotos_gesehen fuer die gestalt_quelle: {rk2[0].get('fotos_gesehen') if rk2 else None}")
    if rk2:
        okr, gr_ = GQ.gueltig(GQ.messung("linien_bauteile", n_fotos=int(rk2[0]["fotos"]), fotos_gesehen=rk2[0]["fotos_gesehen"]))
        pruef(okr, f"Gegenprobe: gestalt_quelle der echten Reihe gueltig: {gr_}")

    # (3) kein stilles Verschwinden: Mehrheits-Einzelkopf ohne Partner und ohne sichere Parallaxe steht mit Grund in der Verwurfsliste
    a, ra = kopf(rng, -3.05, list(range(18)), n=200)
    P3 = np.vstack([Pw, a]); R3 = np.concatenate([Rw, ra])
    rk3, Hk3 = lauf(P3, R3, lambda h: dict(d=0.234, streuung=0.135, fotos=4, d_ortho=0.16))
    pruef(not rk3, f"Einzelkopf mit unsicherer Parallaxe (0,234 +- 0,135) wird nicht gebaut: {[(r['n'], r['u']) for r in rk3]}")
    pruef(any("Einzelkopf ohne Reihenpartner" in str(h.get("verworfen")) and abs(h["u"] + 3.05) < 0.3 for h in Hk3),
          f"ROT-FALL Einzelkopf verschwindet nicht still - Grund in der Verwurfsliste: {[(round(h['u'], 2), str(h.get('verworfen'))[:70]) for h in Hk3]}")

    print("ERGEBNIS:", "alle Proben gruen" if not F else f"{F} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
