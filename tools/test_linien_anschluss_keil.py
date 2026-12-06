#!/usr/bin/env python3
"""test_linien_anschluss_keil.py - fester Test (06.12.2026, TOR102) fuer linien_bauteile.bauteil_aus_profil: ein WANDNAHER Anschluss (TOR97-Regel, Kante
'unbestimmt', Sweep-Median an der Wand) weit unter der vorstehenden Kante darf den gebauten Querschnitt nicht zum KEIL machen.

Anlass Endmodell-Tor Lauf main1206c (schwabentor-1122): gesims_f03_z268-279 F1 0.871 -> 0.130, ortsteine_f03_z274-323 (Zone ueber die ganze Wandbreite,
enthaelt das Gesims) 0.557 -> 0.093. Gebaut wurde Profil [[26.829, 0], [27.584, 0.102], [27.654, 0.102]]: bauteile.linien_profil nimmt die KONVEXE HUELLE der
Profilpunkte -> eine 0,75 m hohe Schraege (dz/da 7,4) von der Wand bis zur Plattenkante, die in keinem Foto zu sehen ist (Fotos IMG_20261123_153435/153445,
IMG_20261106_114050, openverse ov_0038: Sandsteinlage buendig mit den Ortsteinen, dunkle vorstehende Platte oben). Gemessen ist nur: z 26.83 'steht nicht vor'
(Median -0,006, 63 Fotos) und z 27.584 'vor 0,102' (62 Fotos). Was dazwischen liegt, ist ungemessen -> wie bei einer einzelnen Kante die 45-Grad-Unterseite
(ANNAHME, druckbar), die Steinlage darunter buendig; die Lage des Bauteils (z0 = Unterkante der Steinlage aus den Fotokanten) bleibt.
  1. ROT vor dem Fix: Querschnitt-Schraege dz/da 7,4 > 1.
  2. Fix: Querschnitt ab z 27.482 (= 27.584 - 0.102), z0 bleibt 26.829 (Bauteil-Lage), Herleitung 'buendig' als ANNAHME.
  3. Gegenprobe: wandnaher Anschluss innerhalb von 45 Grad (z 27.50) bleibt Querschnittspunkt; 'flach' gemessene Anschluesse unveraendert (eigene Klasse, offen).
  4. TOR97 bleibt: tools/test_linien_anschluss_wandnah.py (Schnelltest).
< 1 s, CPU. Verwandt: tools/linien_bauteile.py (profile_bilden, bauteil_aus_profil), tools/bauteile.py (linien_profil = konvexe Huelle)."""
import os, sys, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_keil", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
DMIN = 0.07; F = []
def pruef(ok, t):
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F.append(t)

def kante(z, u0, u1, n, med, q25, q75, kp=None):
    return dict(z=z, u0=u0, u1=u1, fotos=n, punkte=2000, w_med=med, w_q25=q25, w_q75=q75, kappa=kp or {})

def bauen(unten):
    os.environ.pop("OHNE_ANSCHLUSS_WANDNAH", None)
    K = [unten, kante(27.584, -5.10, 6.67, 62, 0.102, 0.03, 0.17)]
    for k in K: L.ausladung_entscheiden(k, DMIN)
    return [L.bauteil_aus_profil(p, 11.8, [], DMIN) for p in L.profile_bilden(K, DMIN)]

def max_schraege(B):
    """groesstes dz/da zwischen Profilpunkten, an denen die Ausladung von der Wand (0) aus waechst (Unterseite)."""
    p = sorted(B["profil"]); r = 0.0
    for (z0, a0), (z1, a1) in zip(p, p[1:]):
        if a1 > a0 + 1e-6 and a0 < 1e-6: r = max(r, (z1 - z0) / (a1 - a0))
    return r

u_b = lambda: kante(26.829, -4.85, 6.67, 63, -0.006, -0.083, 0.092, dict(d=-0.292, d_wand=-0.169, streuung=0.723, z=27.04, fotos=3, spanne=0.343, resid_mad=0.004))
B = bauen(u_b())
pruef(len(B) == 1, f"ein Gesims ({len(B)})")
if B:
    b = B[0]
    pruef(max_schraege(b) <= 1.0 + 1e-6, f"1./2. Querschnitt ohne Keil: Unterseite dz/da {max_schraege(b):.1f} <= 1 (Profil {b['profil']})")
    pruef(min(z for z, _ in b["profil"]) >= 27.584 - 0.102 - 1e-3, f"2. Querschnitt beginnt an der 45-Grad-Unterseite (>= 27.482): {min(z for z, _ in b['profil'])}")
    pruef(abs(b["z0"] - 26.829) < 0.01 and b["z1"] >= 27.58, f"2. Bauteil-Lage bleibt die Steinlage aus den Fotokanten z {b['z0']}..{b['z1']}")
    pruef(any("buendig" in a for a in b.get("annahmen", [])), f"2. Herleitung 'buendig' im Bauteil: {b.get('annahmen')}")
    pruef(abs(b["ausladung"] - 0.102) < 1e-6, f"2. Ausladung = gemessene der oberen Kante ({b['ausladung']})")
B = bauen(kante(27.50, -4.85, 6.67, 63, -0.006, -0.083, 0.092))
pruef(len(B) == 1 and abs(min(z for z, _ in B[0]["profil"]) - 27.50) < 1e-3, f"3. Anschluss innerhalb 45 Grad bleibt Querschnittspunkt: {B[0]['profil'] if B else None}")
B = bauen(kante(26.829, -4.85, 6.67, 63, -0.006, -0.03, 0.03))
pruef(len(B) == 1 and abs(min(z for z, _ in B[0]["profil"]) - 26.829) < 1e-3, f"3. 'flach' gemessener Anschluss unveraendert: {B[0]['profil'] if B else None}")
print(f"test_linien_anschluss_keil: {len(F)} Fehler"); sys.exit(1 if F else 0)
