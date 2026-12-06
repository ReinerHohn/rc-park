#!/usr/bin/env python3
"""test_linien_kappa_flach.py - kappa SICHER flach ist eine Foto-Messung: keine Uebertragung einer fremden Ausladung (04.12.2026, BAUWEISE-Luecke Kette 1204a).
Aufruf: python3 -I tools/test_linien_kappa_flach.py   (nur numpy, < 1 s). rc 0 = gruen, 1 = Fehler. LINIEN_PFAD=<alte Datei> prueft eine andere Fassung (rot-Probe).

Echte Werte aus modelle/schwabentor-1122/audit/linien_auto.json (Kette 1204a, 04.12. 10:15):
  #133 Verdachung f00 z 9,392 u 3,73..6,15: Sweep Median -0,006 IQR 0,255 (35 Fotos), kappa d_wand -0,048 +- 0,008 (11 Fotos, Spanne 1,14) - Foto: Lagerfuge
       (TOR30 widerlegt, bestand/beweis_band_f00_z9_phantom_1201.jpg, 13 Fotos). Lauf 1204a: 'unbestimmt' -> Profil von f01 uebertragen (ANNAHME) -> UNGEMESSEN rot.
  #139 Band f01 z 6,057 u 2,7..5,7: Sweep Median 0,0 IQR 0,195 (13 Fotos), kappa d_wand -0,034 +- 0,006 (24 Fotos, Spanne 1,03) - Foto: Lagerfuge zwischen
       Buckelquadern (/media/oem/rcdaten/tmp/bw_luecken_1204/f01_band_z6.jpg). Lauf 1204a: Profil von f03 uebertragen -> UNGEMESSEN rot.
  Gegenproben (muessen bleiben): kappa-Kanten 1204a (f01 z 9,747 kappa 0,122 +- 0,036 / 30 Fotos - NACHTRAG 06.12. KET103: am Foto PHANTOM (Drachenbild +
  Ortstein-Pfeiler), gefangen VOR ausladung_entscheiden in linien_bauteile.zonen_beschnitt; hier nur Zahlenbeispiel; f01 z 19,145 0,132 +- 0,015 / 19 echt),
  Band f03 z 6,44 (Sweep 0,088; kappa 0,058 +- 0,012 - obere Grenze 0,082 >= Druckmass, also NICHT 'sicher flach'), kappa mit grosser Streuung
  (f02 z 27,8: 0,468 +- 0,6 aus 6 Fotos) bleibt unbestimmt, zu kleine Blickspanne (f03 z 4,387 Spanne 0,16 -> ok, Spanne 0,05 -> unbestimmt).
Verwandt: tools/linien_bauteile.py (ausladung_entscheiden, unbestimmte_melden (frueher ausladung_uebertragen)), tools/test_linien_kappa_uebertragen.py."""
import os, sys, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_kf", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
DMIN = 0.07; fehler = []


def kante(z, u0, u1, n, med, q25, q75, dw, s, nk, spanne, resid=0.01, dg=0.8):
    return dict(z=z, u0=u0, u1=u1, fotos=n, punkte=500, w_med=med, w_q25=q25, w_q75=q75, durchgang=dg, durchgang_fotos=nk,
                kappa=dict(d=dw, d_wand=dw, streuung=s, z=z, fotos=nk, spanne=spanne, resid_mad=resid))


# Phantome 1204a: kappa sicher flach -> 'flach', nicht 'unbestimmt'
K133 = kante(9.392, 3.73, 6.15, 35, -0.006, -0.043, 0.212, -0.048, 0.008, 11, 1.136, 0.005, 0.711)
K139 = kante(6.057, 2.7, 5.7, 13, 0.0, -0.022, 0.173, -0.034, 0.006, 24, 1.035, 0.006, 0.833)
for name, K in (("#133 Verdachung f00 z 9,39 (TOR30 Lagerfuge)", K133), ("#139 Band f01 z 6,06 (Lagerfuge Buckelquader)", K139)):
    L.ausladung_entscheiden(K, DMIN)
    if K["zustand"] != "flach" or K.get("ausladung") != 0.0:
        fehler.append(f"{name}: kappa sicher flach, aber Zustand '{K['zustand']}' ({K.get('ausladung_aus')}) - wird von einer anderen Wand uebertragen")
# ... und damit keine Uebertragung: Quelle f01-Verdachung 0,165 (kappa) / f03-Band 0,088 (Sweep) an gleicher Hoehe
Bq = dict(typ="verdachung", z0=9.623, z1=10.529, u0=1.95, u1=5.965, ausladung=0.165, profil=[[9.623, 0.0], [9.747, 0.122], [10.301, 0.165], [10.529, 0.0]],
          kanten=[dict(z=9.747, aus="kappa (30 Fotos, +-0.036)", kappa=dict(d=0.048, d_wand=0.122, streuung=0.036, fotos=30))])
waende = {"f01": dict(bauteile=[Bq], unbestimmt=[]), "f00": dict(bauteile=[], unbestimmt=[K for K in (K133,) if K["zustand"] == "unbestimmt"])}
L.unbestimmte_melden(waende, DMIN)
if waende["f00"]["bauteile"]: fehler.append(f"#133: Profil von f01 trotzdem uebertragen ({waende['f00']['bauteile'][0].get('ausladung_aus')})")

# Gegenproben: echte kappa-Kanten bleiben 'vor', unsichere bleiben 'unbestimmt'
for z, med, q25, q75, dw, s, nk, sp_ in ((9.747, 0.03, -0.05, 0.16, 0.122, 0.036, 30, 1.57), (19.145, 0.03, -0.04, 0.12, 0.132, 0.015, 19, 2.5)):
    K = kante(z, 0.0, 5.0, 40, med, q25, q75, dw, s, nk, sp_); L.ausladung_entscheiden(K, DMIN)
    if K["zustand"] != "vor": fehler.append(f"echte kappa-Kante z {z} verloren ({K['ausladung_aus']})")
K = kante(6.385, 0.4, 5.15, 29, 0.03, -0.05, 0.15, 0.058, 0.012, 28, 0.262); L.ausladung_entscheiden(K, DMIN)
if K["zustand"] == "flach": fehler.append(f"Band f03 kappa 0,058 +- 0,012 (obere Grenze 0,082 >= Druckmass) als sicher flach verworfen ({K['ausladung_aus']})")
K = kante(27.8, -2.79, -1.04, 3, -0.642, -0.656, -0.629, 0.468, 0.6, 6, 0.257); L.ausladung_entscheiden(K, DMIN)
if K["zustand"] != "unbestimmt": fehler.append(f"f02 z 27,8 kappa 0,468 +- 0,6: Zustand {K['zustand']} statt unbestimmt")
K = kante(4.387, -1.85, 1.4, 29, 0.0, -0.1, 0.1, -0.053, 0.015, 33, 0.05); L.ausladung_entscheiden(K, DMIN)
if K["zustand"] != "unbestimmt": fehler.append(f"Blickspanne 0,05 < K_SPANNE: Zustand {K['zustand']} statt unbestimmt (kappa ohne Hebel ist keine Messung)")
K = kante(4.387, -1.85, 1.4, 29, 0.0, -0.1, 0.1, -0.053, 0.015, 2, 0.5); L.ausladung_entscheiden(K, DMIN)
if K["zustand"] != "unbestimmt": fehler.append(f"kappa aus 2 Fotos: Zustand {K['zustand']} statt unbestimmt")
K = kante(7.0, 0.0, 3.0, 20, 0.0, -0.1, 0.1, -0.02, 0.05, 20, 1.0); L.ausladung_entscheiden(K, DMIN)
if K["zustand"] != "unbestimmt": fehler.append(f"kappa -0,02 +- 0,05 (obere Grenze 0,08 >= Druckmass): Zustand {K['zustand']} statt unbestimmt")
for f in fehler: print("FEHLER", f)
print(f"test_linien_kappa_flach: {len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
