#!/usr/bin/env python3
"""test_stufe_mischstreifen.py - Veto 'Wandstufe statt Band' (linien_bauteile.stufe_statt_band) darf ein echtes Gesims nicht verwerfen,
nur weil seine angenommene Unterseite etwas zu hoch liegt und der Pruefstreifen darunter die EIGENE untere Profilschicht des Gesimses mitnimmt.

Fall (08.12.2026, Kurzkette int1208b kurz_20261208_120747, Zweig fix-west-f03-1208): Gesims f00 Nord z 27,575-27,745 (Ausladung 0,10)
'VERWORFEN - Wandstufe statt Band: Sweep 0.2-0.6 m unter der Unterseite steht +0.238 m vor'. Sweep derselben Wand (unveraendert in beiden Laeufen):
z 26,8-27,2 ~ 0 (Wand), z 27,2-27,4 +0,28..+0,37 (unterste Gesimsschicht), 27,4-27,8 +0,10..+0,15, darueber Ruecksprung (Absatz).
Die Unterseite kam aus den Einzelorthos (Wandbild-Hoehe, Messflaeche lotrecht statt Anzug: +0,105 m gegen main) -> Streifen 26,975-27,375 halb Wand,
halb Gesims -> Median +0,238 >= 0,10 -> Veto. Klasse: MEDIAN UEBER EINEN MISCHSTREIFEN - eine Wandstufe (Sockel/Platte) steht im GANZEN Streifen vor,
ein Gesims nur in seiner obersten Schicht. Regel jetzt: jede belegte Teilschicht (STUFE_SCHICHT_M) muss vorstehen.
Ohne GPU, synthetisch. rc 0 = gruen."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import linien_bauteile as L

fehler = []
def pruef(ok, text):
    print(("ok   " if ok else "ROT  ") + text)
    if not ok: fehler.append(text)

rng = np.random.default_rng(7)
def feld(schichten):
    """schichten = [(z_lo, z_hi, w)] -> Sweep-Punkte (u, z, w, ref) auf u 0..10."""
    U, Z, W, R = [], [], [], []
    for zl, zh, w in schichten:
        n = 300; U.append(rng.uniform(0, 10, n)); Z.append(rng.uniform(zl, zh, n)); W.append(rng.normal(w, 0.02, n)); R.append(rng.integers(0, 20, n))
    return np.concatenate(U), np.concatenate(Z), np.concatenate(W), np.concatenate(R)

B = dict(typ="gesims", u0=0.0, u1=10.0, z0=27.575, z1=27.745, ausladung=0.10, kanten=[dict(z=27.66)],
         annahmen=["Hoehe nicht als Kantenpaar gemessen: Unterseite als 45-Grad-Schraege = gemessene Ausladung 0.10 m"])
# (a) echtes Gesims, Unterseite 0,2 m zu hoch angenommen: Streifen 26,975-27,375 = 0,2 m Wand + 0,175 m unterste Gesimsschicht (+0,33)
misch = feld([(26.6, 27.2, 0.0), (27.2, 27.4, 0.33), (27.4, 27.8, 0.12)])
g = L.stufe_statt_band(B, *misch)
pruef(g is None, f"(a) Gesims mit Mischstreifen (Wand ~0 unten, eigene Profilschicht +0,33 oben) bleibt Band: {str(g)[:140]}")
# (b) echte Wandstufe (Sockel/Platte steht im ganzen Streifen vor) wird weiter verworfen
platte = feld([(26.6, 27.6, 0.20), (27.6, 27.8, 0.12)])
g2 = L.stufe_statt_band(B, *platte)
pruef(g2 is not None and "Wandstufe" in g2, f"(b) vorstehende Flaeche im ganzen Streifen = Wandstufe, verworfen: {str(g2)[:140]}")
# (c) echtes Band, Wand darunter zurueck: bleibt
g3 = L.stufe_statt_band(B, *feld([(26.6, 27.6, 0.0), (27.6, 27.8, 0.12)]))
pruef(g3 is None, f"(c) echtes Band ueber lotrechter Wand bleibt: {g3}")
# (d) duenn belegte untere Schicht entscheidet nicht allein (Rueckfall auf den ganzen Streifen wie bisher)
u, z, w, r = feld([(27.0, 27.4, 0.20)]); keep = ~((z < 27.175) & (np.arange(len(z)) % 20 != 0))
g4 = L.stufe_statt_band(B, u[keep], z[keep], w[keep], r[keep])
pruef(g4 is not None, f"(d) Platte, untere Schicht fast leer: Entscheid aus den belegten Schichten = Wandstufe: {str(g4)[:120]}")

print("GRUEN" if not fehler else f"ROT: {len(fehler)} Pruefung(en)")
sys.exit(1 if fehler else 0)
