#!/usr/bin/env python3
"""ecken_beispiel_bild.py - Beispielbild "So sieht die gemeinte Stelle aus" aus einem Seitenfoto mit gewaehltem Kandidaten (14.12.2026, Plan G1).
Schneidet aus dem Foto (SfM-Kamera, verzeichnete Projektion wie tools/ecken_klickseite.projiziere) einen Ausschnitt um den Punkt, zeichnet einen grossen roten Kreis
und den Satz, Breite < 400 px (Standard 380), JPEG nach tools/ecken_beispiele/<art>_<ecke>.jpg; Quelle nur Ecken mit hoher Stuetzung (Auftrag), nie als Gestalt (nur Anschauung).
Aufruf: tools/py tools/ecken_beispiel_bild.py --foto <jpg> --kamera <K-name.json> --punkt x,y,z --aus tools/ecken_beispiele/traufe_R.jpg [--halb 130]
rc 0 geschrieben, 2 Eingabefehler.
Verwandt: tools/ecken_klickseite.py, tools/ecken_beschreibung.json, tools/ecken_kantenpruefung.py, tools/test_ecken_beispiel.py"""
import sys, os, json, argparse
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ecken_klickseite as KS

BREITE = 380
SATZ = "So sieht die gemeinte Stelle aus"


def beispiel_bild(foto, K, punkt, halb=130):
    im = cv2.imread(foto)
    if im is None: raise FileNotFoundError(foto)
    WK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[0]; sf = im.shape[1] / float(WK); u, v = KS.projiziere(K, punkt)[0] * sf; h = halb * sf
    x0 = int(min(max(0, u - h), im.shape[1] - 2 * h)); y0 = int(min(max(0, v - h), im.shape[0] - 2 * h)); c = im[y0:int(y0 + 2 * h), x0:int(x0 + 2 * h)]
    s = BREITE / float(c.shape[1]); k = cv2.resize(c, (BREITE, int(round(c.shape[0] * s))), interpolation=cv2.INTER_AREA); a, b = int((u - x0) * s), int((v - y0) * s)
    cv2.circle(k, (a, b), 34, (255, 255, 255), 7); cv2.circle(k, (a, b), 34, (0, 0, 255), 4)
    cv2.rectangle(k, (0, 0), (BREITE, 30), (0, 0, 0), -1); cv2.putText(k, SATZ, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 1, cv2.LINE_AA)
    return k


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--foto", required=True); ap.add_argument("--kamera", required=True)
    ap.add_argument("--punkt", required=True); ap.add_argument("--aus", required=True); ap.add_argument("--halb", type=float, default=130.0); a = ap.parse_args(argv)
    try:
        K = json.load(open(a.kamera))["kamera"]; P = [float(x) for x in a.punkt.split(",")]; assert len(P) == 3
        k = beispiel_bild(a.foto, K, P, a.halb)
    except (OSError, ValueError, KeyError, AssertionError) as x: print("BEISPIELBILD FEHLER:", x); return 2
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); cv2.imwrite(a.aus, k, [cv2.IMWRITE_JPEG_QUALITY, 80])
    print(f"BEISPIELBILD {k.shape[1]}x{k.shape[0]} px, {os.path.getsize(a.aus)/1024:.0f} kB -> {a.aus}"); return 0


if __name__ == "__main__":
    sys.exit(main())
