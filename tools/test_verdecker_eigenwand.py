#!/usr/bin/env python3
"""test_verdecker_eigenwand.py - Fotowahl/Verdeckung der Fotostufe haengt NICHT vom Vorlauf-Relief der eigenen Wand ab (TOR88, 05.12.2026).
Befund: fassaden_kette gab fuer Wand w00 im Lauf auto12050603 4 statt 5 Fotos / 186 statt 151 Steine, weil steine_aus_foto die Verdeckung gegen das
Modell-STL des VORLAUFS prueft - und dieses STL enthaelt das Relief genau der Wand, die gerade neu abgeleitet wird (Steine/Putz des letzten Laufs). Messung
(Schwabentor w00, Foto od_03, Verdecker-Dreiecke): Schwerpunkt-Abstand zur Wandebene -0,02..+0,56 m, Normale waagrecht = die EIGENE Wand verdeckt sich
bei streifendem Blick selbst (Tiefenvorsprung 0,6-0,7 m trotz 2 cm Relief); ohne STL 208 Steine, mit Vorlauf-STL A/B 151 (Wandausschnitt 1,5 % der Punkte anders).
Soll (tools/verdecker_eigenwand.py ohne_eigenwand):
 1. Zwei Vorlaeufe mit VERSCHIEDENEM Relief der eigenen Wand -> nach dem Ausschneiden bitgleiche Sichtmaske (vorher nicht).
 2. Ein echter Verdecker vor der Wand (Dachueberstand/Vorbau > Toleranz) bleibt Verdecker.
 3. Nachbarwand (anderer u-Bereich, Ecke) bleibt erhalten.
 4. Nichts zu schneiden / Wand ohne Dreiecke -> Netz unveraendert, Zaehler 0 (kein stilles Verhalten: Zaehler wird gemeldet).
 5. Quelltext: keine Einzelfall-Literale (Wandnamen/Objektnamen) im Funktionskoerper; steine_aus_foto ruft die Funktion auf und meldet den Zaehler."""
import sys, os, re, inspect, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
fehler = []
def fail(m): fehler.append(m); print("FEHLER:", m)
try:
    import trimesh, verdecker_eigenwand as VE
except Exception as e:
    print("FEHLER: Modul tools/verdecker_eigenwand.py fehlt oder nicht importierbar:", type(e).__name__, str(e)[:100]); sys.exit(1)

def wand_mit_relief(bump, seed):
    """Wandebene x=0 (aussen +x), u = y 0..8, z 0..20; Relief = Boxen (Steine) der Hoehe `bump` an zufaelligen Stellen (Vorlauf-Stand)."""
    rng = np.random.default_rng(seed); teile = []
    g = trimesh.creation.box(extents=[0.02, 8, 20]); g.apply_translation([-0.01, 4, 10]); teile.append(g)
    for _ in range(120):
        b = trimesh.creation.box(extents=[bump, 0.3, 0.2]); b.apply_translation([bump / 2, rng.uniform(0.3, 7.7), rng.uniform(0.3, 19.7)]); teile.append(b)
    return trimesh.util.concatenate(teile)

def sicht(mm, C, P, tol=0.6):
    """sichtbar wie fassade_ein_foto.sichtbar: erster Treffer vor dem Punkt um mehr als tol = verdeckt (Strahl Kamera -> Punkt)."""
    d = P - C; L = np.linalg.norm(d, axis=1); r = d / L[:, None]
    loc, ir, _ = mm.ray.intersects_location(np.repeat(C[None], len(P), 0), r, multiple_hits=False)
    erst = np.full(len(P), np.inf); erst[ir] = np.linalg.norm(loc - C, axis=1)
    return ~(erst < L - tol)

A = np.array([0.0, 0.0]); t = np.array([0.0, 1.0]); n = np.array([1.0, 0.0])
C = np.array([30.0, 4.0, 10.0]); C = np.array([6.0, -9.0, 10.0])        # streifender Blick auf die Wand (Winkel ~33 Grad zur Wandebene)
gy, gz = np.meshgrid(np.linspace(0.3, 7.7, 30), np.linspace(0.5, 19.5, 40)); P = np.c_[np.zeros(gy.size), gy.ravel(), gz.ravel()]
V1 = wand_mit_relief(0.45, 1); V2 = wand_mit_relief(0.45, 2)          # zwei Vorlaeufe: gleiche Wand, anderes Relief (Steine an anderen Stellen)
# Stand VOR dem Fix: die Masken der beiden Vorlaeufe unterscheiden sich (Beleg, dass der Test den Fehler sieht)
if (sicht(V1, C, P) == sicht(V2, C, P)).all(): fail("Vorbedingung: Relief der Vorlaeufe aendert die Sichtmaske nicht - Test sieht den Fehler nicht")
k = dict(A=A, t=t, n=n, ebene=0.0, u0=0.0, u1=8.0, z0=0.0, z1=20.0)
M1, n1 = VE.ohne_eigenwand(V1, **k); M2, n2 = VE.ohne_eigenwand(V2, **k)
if n1 <= 0 or n2 <= 0: fail(f"Zaehler entfernter Dreiecke 0 ({n1}, {n2}) - Eigenwand nicht erkannt")
if not (sicht(M1, C, P) == sicht(M2, C, P)).all(): fail("1. Sichtmaske haengt nach dem Ausschneiden noch am Relief des Vorlaufs")
# 2. echter Verdecker vor der Wand (1,5..2,5 m, waagrechter Dachueberstand ueber z 12..13): bleibt
dach = trimesh.creation.box(extents=[2.0, 8, 0.3]); dach.apply_translation([1.5, 4, 12.5])
for V, nm in ((V1, "V1"), (V2, "V2")):
    M, _ = VE.ohne_eigenwand(trimesh.util.concatenate([V, dach]), **k)
    ohne = sicht(trimesh.util.concatenate([V, dach]), np.array([6.0, 4.0, 5.0]), P[P[:, 2] > 14.0])
    mit = sicht(M, np.array([6.0, 4.0, 5.0]), P[P[:, 2] > 14.0])
    if mit.all() and not ohne.all(): fail(f"2. Dachueberstand ({nm}) verdeckt nicht mehr, seit die Eigenwand ausgeschnitten wird")
    if mit.all(): fail(f"2. Dachueberstand ({nm}) verdeckt gar nichts (Testaufbau) ")
# 3. Nachbarwand: Eckstreifen (Stirnflaeche am Wandende, innerhalb RAND_U) fliegt raus (Relief dort = Vorlauf), der Wandkoerper (Ecken > Band vor der Wandebene) bleibt;
#    eine Wand weiter weg (u > u1 + RAND_U) bleibt ganz
nb0 = trimesh.creation.box(extents=[6, 0.02, 20]); nb0.apply_translation([3, 8.6, 10])
Me, ne = VE.ohne_eigenwand(trimesh.util.concatenate([V1, nb0]), **k)
if not (0 < ne - n1 <= 2) or len(Me.faces) != len(M1.faces) + len(nb0.faces) - (ne - n1): fail(f"3. Eckstreifen: {ne - n1} Dreiecke zusaetzlich entfernt (erwartet 1-2 Stirnflaechen)")
nb = trimesh.creation.box(extents=[6, 0.02, 20]); nb.apply_translation([3, 8.0 + VE.RAND_U + 1.0, 10])
Mn, nn_ = VE.ohne_eigenwand(trimesh.util.concatenate([V1, nb]), **k)
if len(Mn.faces) != len(M1.faces) + len(nb.faces): fail(f"3. Nachbarwand angeschnitten ({len(Mn.faces)} statt {len(M1.faces) + len(nb.faces)} Dreiecke)")
# 4. leeres Ergebnis sichtbar
leer = trimesh.creation.box(extents=[1, 1, 1]); leer.apply_translation([50, 50, 5])
Ml, nl = VE.ohne_eigenwand(leer, **k)
if nl != 0 or len(Ml.faces) != len(leer.faces): fail("4. Netz ohne Eigenwand wurde veraendert / Zaehler != 0")
# 5. Quelltext
src = inspect.getsource(VE.ohne_eigenwand); code = "\n".join(l.split("#")[0] for l in src.splitlines())
code = re.sub(r'""".*?"""', "", code, flags=re.S)
if re.search(r"w0\d|schwab|martins|kaufhaus", code, re.I): fail("5. Einzelfall-Literal im Funktionskoerper")
sa = open(os.path.join(HIER, "steine_aus_foto.py")).read()
if "ohne_eigenwand" not in sa or "Eigenwand" not in sa: fail("5. steine_aus_foto.py ruft ohne_eigenwand nicht auf / meldet den Zaehler nicht")
print("ALLE PRUEFUNGEN BESTANDEN" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
