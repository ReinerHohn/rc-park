#!/usr/bin/env python3
"""test_linien_zonen_beschnitt.py - KET103 (06.12.2026): eine waagerechte Fotokante, die eine Ausschlusszone (Ortstein-Pfeiler, Fenster, Uhr ...) nur
TEILWEISE quert, ist nur 'vor', wenn ihr Teil AUSSERHALB der Zone es allein bestaetigt (linien_bauteile.zonen_beschnitt + zonen_bestaetigen);
bestaetigte und alle anderen Kanten bleiben unveraendert (Laenge, Masse).
Aufruf: python3 -I tools/test_linien_zonen_beschnitt.py   (nur numpy, < 1 s). rc 0 = gruen, 1 = Fehler.
Rot-Probe: OHNE_ZONEN_BESCHNITT=1 (alter Weg, wie in wand_messen) oder LINIEN_PFAD=<alte linien_bauteile.py> -> rot.

Fall (echte Lage, Lauf main1206b + Kurzlauf KET103 auf int-integration-1206c): Sued f01 Kante z 9,77 u 0,45..5,95. Links (u 0,45..3,57) gemaltes Drachenbild
auf Putz (Sweep der Kante dort ~0,04, Durchgang 0,36 = keine durchgehende Kante), rechts (u 3,57..5,98) Ortstein-Lage z 9,49-9,95 (ortsteine_auto) - Buckelquader,
die selbst vor der Putzflaeche stehen (Sweep 0,17-0,26). in_zone sperrt erst ab 50 % Ueberlappung (hier 44 %) -> ganze Kante gemessen -> Median der gemischten
Punkte 'vor' -> Linien-Bauteil 'verdachung' a 0,14-0,19. Foto: keine Verdachung (bestand/beweis_verdachung_f01_z96_phantom_1206.jpg, 6 Einzelorthos).
Gegenproben: (a) Gesims, das ueber die Ortsteine laeuft und auch im freien Teil vorsteht, bleibt 'vor' MIT voller Laenge; (b) Kante ohne Zonenberuehrung
unveraendert; (c) Kante, deren freier Teil < RUN_MIN_M ist, wird kein Bauteil (Tiefe nur in der Zone messbar)."""
import os, sys, importlib.util
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_zb", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
DMIN = 0.07; fehler = []; rng = np.random.default_rng(3)
ZONE = (-6.05, 5.98, 0.0, 37.0)
ORTSTEIN = (3.569, 5.981, 9.487, 9.947, "Ortstein-Lage (ortsteine_auto: Steinbreite ab Fotokante)")


def punkte(stuecke, z0, nfotos=12):
    """stuecke = [(u_a, u_b, w_mittel, n)] -> Sweep-Punkte einer waagerechten Kante bei z0 (u, z, w, ref = Fotoindex)."""
    U, Z, W, F = [], [], [], []
    for a, b, wm, n in stuecke:
        U.append(rng.uniform(a, b, n)); Z.append(z0 + rng.normal(0, 0.01, n)); W.append(wm + rng.normal(0, 0.02, n)); F.append(rng.integers(0, nfotos, n))
    return np.concatenate(U), np.concatenate(Z), np.concatenate(W), np.concatenate(F)


def messen(u, z, w, ref, R):
    """Wie wand_messen ohne Einzelfotos: Kanten finden -> Zonen-Sperre -> (Schatten freier Teil) -> Sweep-Entscheid -> (Bestaetigung)."""
    roh = L.kanten_finden(u, z, w, ref, ZONE, DMIN)
    for K in roh: K["aus"] = L.in_zone(K["u0"], K["u1"], K["z"], R)
    kand = [K for K in roh if not K.get("aus")]
    neu = hasattr(L, "zonen_beschnitt") and os.environ.get("OHNE_ZONEN_BESCHNITT") != "1"
    sch = L.zonen_beschnitt(kand, u, z, w, ref, R, ZONE) if neu else []
    for K in kand + sch: L.ausladung_entscheiden(K, DMIN)
    if neu: L.zonen_bestaetigen(kand)
    return kand


# 1) KET103: Malerei (flach, wenige Punkte) + Ortstein-Pfeiler (steht vor, dichte Kantenpunkte) -> KEIN vorstehendes Linien-Bauteil
u, z, w, ref = punkte([(0.45, 3.57, 0.02, 600), (3.57, 5.95, 0.20, 900)], 9.77)
k = messen(u, z, w, ref, [ORTSTEIN])
vor = [K for K in k if K["zustand"] == "vor"]
if vor: fehler.append(f"KET103 Malerei+Ortstein: Kante z {vor[0]['z']:.2f} u {vor[0]['u0']:.2f}..{vor[0]['u1']:.2f} als 'vor' a {vor[0]['ausladung']:.3f} "
                      f"({vor[0]['ausladung_aus']}) - Tiefe aus der Ortstein-Zone gemischt")
elif not k or k[0]["zustand"] != "flach": fehler.append(f"KET103: freier Teil 3,1 m ist messbar flach - Urteil {[(K['zustand'], K.get('ausladung_aus')) for K in k]}")

# 2) Gegenprobe Gesims ueber den Ortsteinen: steht auch im freien Teil vor -> bleibt 'vor', volle Laenge, Masse der ganzen Kante
u, z, w, ref = punkte([(-5.8, 3.57, 0.18, 2000), (3.57, 5.45, 0.25, 500)], 9.77)
k = messen(u, z, w, ref, [ORTSTEIN])
vor = [K for K in k if K["zustand"] == "vor"]
if not vor: fehler.append(f"Gegenprobe Gesims ueber Ortstein: nicht mehr 'vor' ({[(K['z'], K['zustand'], K.get('ausladung_aus')) for K in k]})")
else:
    g = vor[0]
    if g["u1"] < 5.3 or g["u0"] > -5.6: fehler.append(f"Gegenprobe Gesims: Laenge beschnitten u {g['u0']:.2f}..{g['u1']:.2f} (soll volle Fotokante -5,8..5,45)")
    if not 0.15 <= g["ausladung"] <= 0.26: fehler.append(f"Gegenprobe Gesims: Ausladung {g['ausladung']:.3f} veraendert")

# 3) Gegenprobe Kante ohne Zone unveraendert
u, z, w, ref = punkte([(-3.0, 2.0, 0.13, 1200)], 19.04)
k = messen(u, z, w, ref, [ORTSTEIN])
if not k or k[0]["zustand"] != "vor" or abs(k[0]["u1"] - k[0]["u0"] - 5.0) > 0.3 or "zonen_beschnitt" in k[0]:
    fehler.append(f"Gegenprobe Kante ohne Zone veraendert: {[(K['u0'], K['u1'], K['zustand'], 'zonen_beschnitt' in K) for K in k]}")

# 4) freier Teil zu kurz (< RUN_MIN_M) -> kein Bauteil (die Tiefe gehoert der Zone)
u, z, w, ref = punkte([(2.9, 3.57, 0.02, 400), (3.57, 5.95, 0.20, 900)], 9.77)
R4 = [(3.2, 5.981, 9.487, 9.947, "Ortstein-Lage")]       # Zone deckt 2,8 von 3,05 m: in_zone sperrt ohnehin (>= 50 %) - Kontrolle der Sperre
k = messen(u, z, w, ref, R4)
if any(K["zustand"] == "vor" for K in k): fehler.append("Zone >= 50 %: Kante trotzdem gebaut")
u, z, w, ref = punkte([(2.87, 3.57, 0.02, 200), (3.57, 4.17, 0.20, 400)], 9.77)
R5 = [ORTSTEIN]                                          # Kante 1,3 m, davon 0,6 m (46 %) in der Zone -> in_zone laesst sie durch, frei nur 0,7 m
k = messen(u, z, w, ref, R5)
if any(K["zustand"] == "vor" for K in k): fehler.append(f"freier Teil 0,7 m < RUN_MIN_M: Kante trotzdem 'vor' ({[(K['u0'], K['u1'], K.get('ausladung_aus')) for K in k]})")

# 5) Gegenprobe Rueckschritt-Schutz (f00 z 5,81 Bogenansatz): ganze Kante NICHT vor (Zonenpunkte flach, viele), freier Teil allein steht vor (wenige Punkte)
#    -> kein neues Bauteil aus dem Ausschnitt
u, z, w, ref = punkte([(-4.02, -2.6, 0.12, 300), (-2.6, -1.52, 0.0, 700)], 5.81)
R6 = [(-2.6, -1.0, 5.0, 6.5, "Tor/Bogen (oeffnungen_auto)")]
k = messen(u, z, w, ref, R6)
if any(K["zustand"] == "vor" for K in k): fehler.append(f"Ausschnitt schafft neues Bauteil: {[(K['u0'], K['u1'], K.get('ausladung_aus')) for K in k if K['zustand'] == 'vor']}")

if fehler:
    for f in fehler: print("FEHLER", f)
    sys.exit(1)
print("OK test_linien_zonen_beschnitt: Teilueberlappung mit Ausschlusszone -> vor nur, wenn der freie Teil bestaetigt; Zonen-Tiefe baut kein Linien-Bauteil, Gesims ueber Ortstein bleibt, Ausschnitt schafft kein Bauteil; 6 Faelle")
