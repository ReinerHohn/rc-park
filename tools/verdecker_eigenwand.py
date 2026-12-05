#!/usr/bin/env python3
"""verdecker_eigenwand.py - Verdecker-Netz fuer die Fotostufe OHNE das Relief der Wand, die gerade neu abgeleitet wird (TOR88, 05.12.2026).
Problem: tools/steine_aus_foto.py (Stufe fassaden_kette 5c/Quader-Tor) prueft die Verdeckung der Wandpunkte gegen das Modell-STL des VORLAUFS. Das STL enthaelt
das Relief (Steine/Putz) genau dieser Wand aus dem letzten Lauf -> bei streifendem Blick verdeckt sich die Wand selbst (Tiefenvorsprung 0,6-0,7 m trotz 2 cm
Relief), die Sichtmaske, die Fotowahl (5 statt 4 Fotos), die Quader-Mehrheit und die Steinzahl (151 statt 186) haengen vom Vorlauf ab = Rauschquelle fuer jede
Konvergenzmessung. Fix: Dreiecke der EIGENEN Wandplatte (alle Ecken im Abstandsband zur Wandebene, Schwerpunkt im u/z-Bereich des Reliefs) fliegen aus dem
Verdecker-Netz; echte Verdecker (Dachueberstand, Vorbau, Turm > Band vor der Wand, Nachbarwaende ausserhalb des u-Bereichs) bleiben.
Verwandt: tools/selbstbau_verdecker.py (gleiche Regel "Messung rechnet nicht gegen das eigene Ergebnis", dort Vorbauten aus audit/vorbauten_auto.json), tools/fassade_ein_foto.py:sichtbar (die Sichtpruefung).
Aufruf in tools/steine_aus_foto.py; Test tools/test_verdecker_eigenwand.py (Schnelltest)."""
import numpy as np

BAND_INNEN = 1.0     # m hinter der Wandebene (Rueckseite des Reliefs, Wandkern)
BAND_AUSSEN = 1.2    # m vor der Wandebene: Relief (Steine, Putz) UND Bauteile der Wand aus dem Vorlauf (Gesimse/Baender bis 0,6 m, Vorbau-Ausladung; Messung w00: Rest-Verdecker 0,2-0,56 m vor der Ebene, Normale waagrecht = Gesims)
RAND_U = 1.5         # m seitlich ueber die Wandenden hinaus: Eckstreifen der Nachbarwand (Relief dort = Vorlauf; Messung w00: Rest-Verdecker u -0,5..-0,2 = Nachbarwand-Spitze)
RAND_Z = 0.3         # m ueber/unter dem z-Bereich des Reliefs


def ohne_eigenwand(mm, A, t, n, ebene, u0, u1, z0, z1, innen=BAND_INNEN, aussen=BAND_AUSSEN, rand_u=RAND_U, rand_z=RAND_Z):
    """-> (Netz ohne Eigenwand, Anzahl entfernter Dreiecke). mm = trimesh in m; A (x,y) Wandanfang, t Wandrichtung, n Aussennormale (waagrecht, Einheitsvektoren),
    ebene = Abstand der Wandebene von A entlang n, u0..u1 / z0..z1 = Bereich des Reliefs. Nichts zu schneiden -> mm unveraendert, Anzahl 0."""
    import trimesh
    A = np.asarray(A, float)[:2]; t = np.asarray(t, float)[:2]; n = np.asarray(n, float)[:2]
    if mm is None or not len(mm.faces): return mm, 0
    T = np.asarray(mm.triangles, float); dn = (T[:, :, :2] - A) @ n - float(ebene); c = T.mean(1); cu = (c[:, :2] - A) @ t
    eigen = (dn >= -innen).all(1) & (dn <= aussen).all(1) & (cu >= u0 - rand_u) & (cu <= u1 + rand_u) & (c[:, 2] >= z0 - rand_z) & (c[:, 2] <= z1 + rand_z)
    if not eigen.any(): return mm, 0
    return trimesh.Trimesh(np.asarray(mm.vertices), np.asarray(mm.faces)[~eigen], process=False), int(eigen.sum())
