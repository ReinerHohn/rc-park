#!/usr/bin/env python3
"""test_luecken_nullkontrolle.py - MESSGROESSE DER NULLKONTROLLE in luecken_aus_kanten (09.12.2026, Zweig verbindung-stufe-1208).

Anlass: Echtlauf Treppendach bestand alle Tore, gesperrt nur von 3 ERSTSUCH-Linien auf Quaderfugen (Nullstelle N1 Suedwand z 8,8), die nie einen Koerper
ergaben. Koordinator 09.12.: Nullkontrolle misst die Rate FALSCH GEBAUTER KOERPER der ganzen Stufe (Linie -> Koerper -> 3 Stichproben -> Tor -> Freiraum),
nicht jede Erstsuch-Linie; alte Zaehlung bleibt Zusatzausgabe (WARNUNG).
Synthetik (Anschlussdach-Szene, gemalte Quader = Textur im Foto, nicht im Modell, auf der ganzen Wand +y):
  Q1 Nullstellen auf der Quaderwand (benannt, --null_bei) + automatische: Schein-KOERPER 0; Erstsuch-Linien werden gezaehlt und gemeldet (Zusatzausgabe).
  Q2 Anschlussdach (echte Luecke) wird gebaut, wenn die Nullkontrolle 0 Schein-Koerper hat - auch wenn Erstsuch-Linien an Nullstellen liegen.
  Q3 N3-Klasse: Finder-Fleck auf der flachen Quaderwand ohne fehlendes Teil (nur Textur) -> KEIN Koerper (weder Kandidat gebaut noch Schein-Koerper).
  Q4 alte Messgroesse (Standard, ohne RCPARK_LUECKEN_NULL_KOERPER=1 / NULL_GANZE_STUFE=False): Zahl der Linien bestimmt 'schein' (Rueckweg erhalten).
STAND 09.12.: ROT (Q1 2 Schein-Koerper N1/N5 auf Textur, Q2 dadurch nicht gebaut, Q3 1 Schein-Koerper). 13.12.: verbindung_kanten.textur_probe (Flaechen-Erklaerung + Parallaxe), Q3 Fotos ohne Dach.
  Ursache: Freiraum 'ungesehen' (1 Kameragruppe) sperrt nicht; echtes Dach K1 ist ebenso 'ungesehen' (6 Zeugen, 1 Gruppe) -> Sperren wuerde Q2 toeten.
  Q4 alte Messgroesse jetzt via RCPARK_LUECKEN_NULL_KOERPER (Standard alt).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_luecken_nullkontrolle.py
"""
import sys, os, math
import numpy as np, trimesh, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import luecken_aus_kanten as LK
LK.BAUEN = True
LK.NULL_GANZE_STUFE = True   # neue Messgroesse pruefen (Standard bleibt alt, s. luecken_aus_kanten.py)
import test_abweichungsfinder as TA
import test_abweichung_anbaudach as TD
import test_luecken_aus_kanten as TL
import test_verbindung_kanten as TV

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def quaderwand(m):
    """Gemalte Quader (4 mm Platten, Albedo 0,35..1,0) auf der ganzen Wand +y (x -3,8..3,8, z 1..19), wie Mauerwerk vor dem Treppendach."""
    rng = np.random.default_rng(1); T = [m]; alb = [np.ones(len(m.faces))]
    for z0 in np.arange(1.0, 19.0, 0.4):
        for x0 in np.arange(-3.8 + rng.uniform(0, 0.3), 3.6, 0.65):
            b = TV.box(x0, x0 + rng.uniform(0.35, 0.6), TD.WAND_Y, TD.WAND_Y + 0.004, z0, z0 + 0.32); T.append(b); alb.append(np.full(len(b.faces), rng.uniform(0.35, 1.0)))
    return trimesh.util.concatenate(T), np.concatenate(alb)


def kameras(wahr, alb):
    W_ = TD.WAND_Y; K = TV.kameras((0.0, W_ + 0.6, 11.6), (45, 90, 135), 14.0, (13.0, 15.0, 17.0))
    K += TV.kameras((0.0, W_, 8.0), (40, 70, 110, 140), 30.0, (4.0, 10.0, 16.0))
    out = []
    for i, k in enumerate(K):
        im, _ = TA.foto(wahr, k, alb); R, _ = cv2.Rodrigues(np.array(k["rvec"], float)); C = -R.T @ np.array(k["t"], float)
        out.append(dict(nr=f"k{i:02d}", k=k, foto=im, R=R, C=C, az=math.degrees(math.atan2(C[1], C[0])) % 360))
    return out


NULL_BEI = [[-2.3, TD.WAND_Y, 16.5], [2.3, TD.WAND_Y, 16.5], [0.0, TD.WAND_Y, 4.5], [-2.3, TD.WAND_Y, 4.5], [2.3, TD.WAND_Y, 4.5]]


def main():
    rng = np.random.default_rng(0)
    wahr, alb = quaderwand(TD.anbau(True)); modell = TD.anbau(False); kams = kameras(wahr, alb); sw = TL.kantenstufe(modell, True, rng)
    R = LK.stufe(modell, kams, sw, befunde=[], max_kisten=1, null_bei=NULL_BEI, log=print)
    N = R["nullkontrolle"]
    pruef(N["auswertbar"] >= 6 and N["schein_koerper"] == 0 and "schein_linien" in N and N["messgroesse"].startswith("schein_koerper"),
          f"Q1 Nullkontrolle {N['auswertbar']}/{N['stellen']} Stellen (davon {len(NULL_BEI)} auf der Quaderwand): Schein-Koerper {N['schein_koerper']}, "
          f"Erstsuch-Linien {N['schein_linien']} (Zusatz) {[(n['name'], n['entscheidung'], n['schein_linien']) for n in N['kisten']]}")
    pruef(len(R["gebaut"]) >= 1 and N["ok"], f"Q2 Anschlussdach gebaut bei 0 Schein-Koerpern: {[(g['name'], g['klasse'], g['volumen_m3']) for g in R['gebaut']]} | "
          f"{[(k['name'], k['entscheidung'], (k.get('grund') or '')[:120]) for k in R['kandidaten']]}")
    # Q3 = N3-Klasse 'flache Quaderwand OHNE fehlendes Teil': Fotos der Quaderwand OHNE Anschlussdach. 13.12.2026: mit den Fotos MIT Dach legte die
    # automatische Nullstelle (ohne Kantenstufe nur 'Modellflaeche') ihre Kiste [-1.33..1.67, 2.5..5.5, 9.15..12.15] auf die ECHTE Traufe des fehlenden
    # Daches (x 1,5, z 10,4, y 4,0 -> 4,6; 8/8 Fotos, Flaechen-Erklaerung 0,07) - das ist kein Schein, sondern das Teil, das die Szene weglaesst.
    wahr3, alb3 = quaderwand(TD.anbau(False)); kams3 = kameras(wahr3, alb3)
    R3 = LK.stufe(modell, kams3, None, befunde=[dict(art="fehlt_kante", mitte=[2.3, TD.WAND_Y, 16.5], schwere=1.0)], max_kisten=1, log=print)
    pruef(not R3["gebaut"] and R3["nullkontrolle"]["schein_koerper"] == 0,
          f"Q3 N3-Klasse flache Quaderwand ohne Teil: nichts gebaut ({[(k['name'], k['entscheidung'], (k.get('grund') or '')[:120]) for k in R3['kandidaten']]})")
    LK.NULL_GANZE_STUFE = False
    try: R4 = LK.stufe(modell, kams, sw, befunde=[], max_kisten=0, null_bei=NULL_BEI[:2], log=lambda *a: None)
    finally: LK.NULL_GANZE_STUFE = True
    N4 = R4["nullkontrolle"]
    pruef(N4["schein"] == N4["schein_linien"] and N4["messgroesse"].startswith("schein_linien"), f"Q4 alte Messgroesse abrufbar: schein {N4['schein']} = Linien {N4['schein_linien']}")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
