"""Test Schalter NACHZENTRIEREN der Ecken-Peilung (14.12.2026, Zweig peilung-nachzentrieren-1214, synthetisch, < 15 s, CPU).
Verwandt: tools/ecken_peilung.py (peilen, NACHZENTRIEREN), tools/test_ecken_peilung.py (gleiche Kamera-/Bildbasis), Doku/projekt/pipeline/peilung_nachzentrieren_1214/README.md.
A1 Ecke 0,615 m neben der Fenstermitte (Fenster r 0,6/0,5, Punkt knapp AUSSERHALB): Schalter AUS verwirft ("Punkt ausserhalb des Suchfensters", wie die Kette bei L).
A2 dieselbe Lage mit nachzentrieren=True: Ecke gefunden (<= 0,15 m), zweiter Durchgang bestaetigt.
A3 Schalter AUS: Ausgabe ohne Schluessel 'nachzentrieren' (Standard = unveraendert).
N1 Nullpunkt (glatte Wand, Struktur nur ausserhalb): auch mit nachzentrieren keine gueltige Ecke.
N2 Ecke weiter als 1,5 x Radius: kein Nachzentrieren (Punkt fehlt/zu weit), ungueltig.
N3 zweiter Durchgang liefert anderen Punkt (NACHZ_ABST_M unerreichbar gesetzt) -> ungueltig, kein dritter Durchgang."""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_ecken_peilung.py")).read().split("o = EP.peilen(fotos")[0]
P = A = B = EP = AM = bild = kams = fotos = None   # (durch exec aus dem Basistest gesetzt; Zeile nur fuer die statische Namenspruefung)
exec(src.replace("FEHLER = []", "").replace("def pruefe(ok, text):", "def _unused(ok, text):"))   # Kameras, Bild, Fotos, P, EP, AM aus dem Basistest

Z = P - np.array([0.615, 0.0, 0.0]); R_, RZ = 0.6, 0.5
try:
    a1 = EP.peilen(fotos, Z, R_, radius_z=RZ); pruefe(not a1["gueltig"] and a1["grund"].startswith("Punkt ausserhalb"), f"A1 AUS verwirft Ecke knapp am Fensterrand ({a1['grund'][:50]})")
    pruefe("nachzentrieren" not in a1, "A3 Schalter AUS: kein Schluessel 'nachzentrieren' in der Ausgabe")
    a2 = EP.peilen(fotos, Z, R_, radius_z=RZ, nachzentrieren=True)
    pruefe(a2["gueltig"] and a2["punkt"] is not None and np.linalg.norm(np.array(a2["punkt"]) - P) <= 0.15 and a2["nachzentrieren"]["angewandt"],
           f"A2 AN findet die Ecke ({a2['grund']}; {a2.get('nachzentrieren', {}).get('grund')})")
    P2 = P + [6.0, 0.0, -1.0]; ecke2 = [(P2, P2 + 5.0 * A), (P2, P2 + 5.0 * B)]
    glatt = [dict(name=f"g{i}", K=K, gray=bild(K, ecke2, i)) for i, K in enumerate(kams)]
    n1 = EP.peilen(glatt, Z, R_, radius_z=RZ, nachzentrieren=True); pruefe(not n1["gueltig"], f"N1 Nullpunkt bleibt ungueltig ({n1['grund'][:50]})")
    n2 = EP.peilen(fotos, P - np.array([1.2, 0.0, 0.0]), R_, radius_z=RZ, nachzentrieren=True)
    pruefe(not n2["gueltig"], f"N2 Ecke 1,2 m daneben (2 x Radius): ungueltig ({n2['grund'][:50]}; {n2.get('nachzentrieren', {}).get('grund', '')[:50]})")
    _alt = EP.NACHZ_ABST_M; EP.NACHZ_ABST_M = -1.0; n3 = EP.peilen(fotos, Z, R_, radius_z=RZ, nachzentrieren=True); EP.NACHZ_ABST_M = _alt
    pruefe(not n3["gueltig"] and "anderen Punkt" in n3["nachzentrieren"]["grund"], f"N3 Abstandsbedingung wirkt ({n3['nachzentrieren']['grund'][:60]})")
except TypeError as e:
    pruefe(False, f"Schalter nicht vorhanden: {e}")
print(f"test_ecken_nachzentrieren: {len(FEHLER)} Fehler"); sys.exit(1 if FEHLER else 0)
