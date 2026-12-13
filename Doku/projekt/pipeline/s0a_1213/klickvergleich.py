"""Vergleiche Einzel- und Zweitklick an archivierten Ecken-Kandidaten."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def lesen(pfad):
    return json.loads(pfad.read_text())


def projektionen(punkte, kamera):
    f = kamera["f_px"]
    matrix = np.array([[f, 0, kamera["cx"]], [0, f, kamera["cy"]], [0, 0, 1.0]])
    versatz = kamera.get("rahmen_verschiebung") or [0, 0, 0]
    pixel, _ = cv2.projectPoints(
        punkte + versatz, np.array(kamera["rvec"]), np.array(kamera["t"]),
        matrix, np.array([kamera.get("k1", 0), 0.0, 0.0, 0.0]),
    )
    return pixel[:, 0, :]


def vergleichen(peilung, referenz, kameraordner):
    punkte = np.array([peilung["punkt"]] + [a["punkt"] for a in peilung["alternativen"]])
    if len(punkte) < 2:
        raise ValueError("Für den Vergleich sind mindestens zwei Kandidaten nötig.")
    marken = referenz.get("kameras") or [
        {"foto": name, "markiert_px": pixel} for name, pixel in referenz["marken"].items()
    ]
    if len(marken) < 3 or len({m["foto"] for m in marken}) != len(marken):
        raise ValueError("Mindestens drei verschiedene markierte Fotos nötig.")
    pro_foto = []
    fehler = []
    diagonalen = []
    for marke in marken:
        pfad = kameraordner / f"K-{marke['foto']}.json"
        pruefsumme = marke.get("kameradatei_sha256")
        if pruefsumme and hashlib.sha256(pfad.read_bytes()).hexdigest() != pruefsumme:
            raise ValueError(f"Kamerastand weicht ab: {pfad}")
        kamera = lesen(pfad)["kamera"]
        pixel = projektionen(punkte, kamera)
        pro_foto.append(pixel)
        fehler.append(np.linalg.norm(pixel - marke["markiert_px"], axis=1))
        diagonalen.append(np.linalg.norm(kamera["bild"]))
    uv = np.array(pro_foto)
    fehler = np.array(fehler)
    relativ = fehler / np.array(diagonalen)[:, None]
    versuche = []
    for i, reihe in enumerate(fehler):
        erste, zweite = np.argsort(reihe)[:2]
        trennung = np.linalg.norm(uv[:, erste] - uv[:, zweite], axis=1) / diagonalen
        trennung[i] = -1
        j = int(trennung.argmax())
        sieger = int((relativ[i] + relativ[j]).argmin())
        andere = np.delete(fehler[:, sieger], [i, j])
        versuche.append({
            "erstes_foto": marken[i]["foto"], "einzelwahl": int(erste) + 1,
            "zweites_foto": marken[j]["foto"], "paarwahl": sieger + 1,
            "median_unbenutzte_marken_px": round(float(np.median(andere)), 2),
        })
    return versuche


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("peilung", type=Path)
    parser.add_argument("marken", type=Path)
    parser.add_argument("punkt")
    parser.add_argument("kameraordner", type=Path)
    args = parser.parse_args()
    print(json.dumps(vergleichen(lesen(args.peilung), lesen(args.marken)["punkte"][args.punkt],
                                 args.kameraordner), indent=2))
