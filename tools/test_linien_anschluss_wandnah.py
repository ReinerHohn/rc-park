#!/usr/bin/env python3
"""test_linien_anschluss_wandnah.py - fester Test (06.12.2026, TOR97) fuer linien_bauteile.profile_bilden: Wandanschluss eines Gesimses aus einer Kante,
deren Sweep-MEDIAN an der Wand liegt, deren Streuung aber knapp ueber der 'flach'-Schwelle (IQR >= 2 x Druckmindestmass) liegt.

Anlass Bestand-Tor Lauf main1206b (schwabentor-1122): 'BAUTEIL linie_gesims f03 (West, u +0.91, z 27.24, 11.52 x 0.79 m) Hoehe 0.79 -> 0.17 m'.
Laufwerte f03 (audit/linien_auto.json main1206b, Paarlauf /media/oem/rcdaten/tmp/tor96/lin_L1):
  z 26.829  u -4.85..6.67  63 Fotos  Sweep Median -0.006, q25 -0.083, q75 +0.092 (IQR 0.175 >= 0.14)  kappa -0.292 +- 0.723 (3 Fotos)  -> 'unbestimmt'
  z 27.584  u -5.10..6.67  62 Fotos  Sweep Median +0.102, q25 +0.03                                                         -> 'vor' 0.10
Ergebnis main1206b: Gesims nur aus der oberen Kante (Unterseite 45-Grad-ANNAHME, 27.48..27.65 = 0,17 m) + die untere Kante als eigenes Bauteil mit dem Profil von
f01 'uebertragen' (26.23..26.90). Bestand 01.12.: EIN Gesims 26.84..27.63, Ausladung 0.103 (dieselben zwei Kanten). Fotos (IMG_20261123_153433_633e77f0,
online_orig__od_03, eigen IMG_20261106_*): ein rotes Sandsteinband zwischen den Putzfeldern, Unterkante am Putz.
  1. ROT ohne Regel (OHNE_ANSCHLUSS_WANDNAH=1): Profil hat keinen Wandanschluss unten -> Bauteil 0,17 m hoch.
  2. mit Regel: Wandanschluss z 26.829 -> Bauteil 26.83..27.65 (Hoehe ~0,82), Herleitung als ANNAHME im Bauteil.
  3. Gegenprobe: unbestimmte Kante mit Sweep-Median VOR der Wand (+0,12) wird kein Anschluss (seit KET105 Stirn-Unterkante mit Ausladung > 0); Kante aus < MIN_FOTOS Fotos auch nicht.
< 1 s, CPU. Verwandt: tools/linien_bauteile.py (ausladung_entscheiden, profile_bilden, unbestimmte_melden (frueher ausladung_uebertragen)), tools/test_linien_kappa_uebertragen.py."""
import os, sys, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_aw", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
DMIN = 0.07; F = []
def pruef(ok, t):
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F.append(t)

def kante(z, u0, u1, n, med, q25, q75, kp=None):
    return dict(z=z, u0=u0, u1=u1, fotos=n, punkte=2000, w_med=med, w_q25=q25, w_q75=q75, kappa=kp or {})

def bauen(unten, env=None):
    alt = os.environ.get("OHNE_ANSCHLUSS_WANDNAH")
    if env: os.environ["OHNE_ANSCHLUSS_WANDNAH"] = "1"
    else: os.environ.pop("OHNE_ANSCHLUSS_WANDNAH", None)
    try:
        K = [unten, kante(27.584, -5.10, 6.67, 62, 0.102, 0.03, 0.17)]
        for k in K: L.ausladung_entscheiden(k, DMIN)
        P = L.profile_bilden(K, DMIN)
        return K, [L.bauteil_aus_profil(p, 11.8, [], DMIN) for p in P]
    finally:
        if alt is None: os.environ.pop("OHNE_ANSCHLUSS_WANDNAH", None)
        else: os.environ["OHNE_ANSCHLUSS_WANDNAH"] = alt

u_b = lambda: kante(26.829, -4.85, 6.67, 63, -0.006, -0.083, 0.092, dict(d=-0.292, d_wand=-0.169, streuung=0.723, z=27.04, fotos=3, spanne=0.343, resid_mad=0.004))
K, B = bauen(u_b(), env=True)
pruef(K[0]["zustand"] == "unbestimmt", f"Eingang: untere Kante bleibt 'unbestimmt' ({K[0]['zustand']}, {K[0]['ausladung_aus']})")
pruef(len(B) == 1 and B[0]["z1"] - B[0]["z0"] < 0.3, f"1. rote Probe ohne Regel: Gesims nur {[(b['z0'], b['z1']) for b in B]}")
K, B = bauen(u_b())
pruef(len(B) == 1 and abs(B[0]["z0"] - 26.829) < 0.01 and B[0]["z1"] >= 27.58, f"2. Wandanschluss z 26.829 -> Gesims {[(b['z0'], b['z1']) for b in B]}")
pruef(len(B) == 1 and any("Wandanschluss" in a for a in B[0].get("annahmen", [])), f"2. Herleitung im Bauteil: {B[0].get('annahmen') if B else None}")
pruef(len(B) == 1 and abs(B[0]["ausladung"] - 0.102) < 1e-6, f"2. Ausladung bleibt die gemessene der oberen Kante ({B[0]['ausladung'] if B else None})")
_, B = bauen(kante(26.829, -4.85, 6.67, 63, 0.12, -0.05, 0.3))
# 06.12.2026 KET105: dieselbe Kante (Median VOR der Wand) ist seither die Unterkante der STIRN (Ausladung > 0, test_linien_unterkante_stirn) - weiter kein Wandanschluss
pruef(len(B) == 1 and not any("Wandanschluss" in a for a in B[0].get("annahmen", [])) and all(a_ > 0 for _, a_ in B[0]["profil"]),
      f"3. Median vor der Wand (+0,12) ist kein Anschluss (Profil {[b['profil'] for b in B]})")
_, B = bauen(kante(26.829, -4.85, 6.67, 2, -0.006, -0.083, 0.092))
pruef(len(B) == 1 and B[0]["z0"] > 27.0, f"3. Kante aus 2 Fotos ist kein Anschluss {[(b['z0'], b['z1']) for b in B]}")
print(f"test_linien_anschluss_wandnah: {len(F)} Fehler"); sys.exit(1 if F else 0)
