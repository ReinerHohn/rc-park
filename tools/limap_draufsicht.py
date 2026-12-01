#!/usr/bin/env python3
"""limap_draufsicht.py - Bild (28.11.2026, LIMAP-Test): 3D-Linien eines limap_zone-Laufs im Wandrahmen der Zone, links ANSICHT (u-z),
rechts DRAUFSICHT (u-w, w = vor der Wand), dazu A-Sweep-Punkte grau und Referenzkanten rot. Gruen = am Holdout belegt (bewertung/limap_senkrecht),
hellgruen = unbelegt. Nur Bild. Aufruf (venv-limap): limap_draufsicht.py ZONE.json LAUF SWEEP_A.npz BILD.jpg [--titel T] [--belegt LB.npy]
Verwandt: tools/limap_senkrecht.py (gleiche LIMAP-Testreihe T2, Zahlen statt Bild), tools/limap_proto.py - dieses Werkzeug nur Bild
"""
import sys, os, json
from pathlib import Path
import numpy as np
import cv2

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from limap_zone import opt  # noqa: E402


def main():
    zone = json.load(open(sys.argv[1])); lauf = Path(sys.argv[2]); SA = np.load(sys.argv[3])["P"]; aus = sys.argv[4]
    ax = np.array(zone["box_ax"], float); c = np.array(zone["box_c"], float); h = np.array(zone["box_h"], float)
    loc = lambda X: (np.asarray(X, float) - c) @ ax.T
    L = np.load(lauf / "linien.npy"); B = np.load(opt("--belegt", "")) if "--belegt" in sys.argv else np.zeros((0, 2, 3))
    s = 900 / max(2 * h[0], 2 * h[1]); W1 = int(2 * h[0] * s) + 40; H1 = int(2 * h[1] * s) + 60
    sw = 300 / (2 * h[2]); H2 = int(2 * h[2] * sw) + 30
    img = np.full((H1 + H2, max(W1, 900), 3), 255, np.uint8)
    A = lambda q: (int(20 + (q[0] + h[0]) * s), int(40 + (h[1] - q[1]) * s))                      # Ansicht u-z
    D = lambda q: (int(20 + (q[0] + h[0]) * s), int(H1 + 10 + (h[2] - q[2]) * sw))               # Draufsicht u-w (unten; oben = vor der Wand)
    q = loc(SA); q = q[(np.abs(q) <= h).all(1)]
    for p in q[::max(1, len(q) // 20000)]:
        cv2.circle(img, A(p), 1, (190, 190, 190), -1); cv2.circle(img, D(p), 1, (190, 190, 190), -1)
    for r in zone.get("ref", []):
        a, b = loc(r["P"]); cv2.line(img, A(a), A(b), (0, 0, 255), 2); cv2.line(img, D(a), D(b), (0, 0, 255), 2)
    for segs, col, w in ((L, (150, 230, 150), 1), (B, (0, 150, 0), 2)):
        for sg in segs:
            a, b = loc(sg)
            if not ((np.abs(a) <= h).all() and (np.abs(b) <= h).all()): continue
            cv2.line(img, A(a), A(b), col, w, cv2.LINE_AA); cv2.line(img, D(a), D(b), col, w, cv2.LINE_AA)
    y0 = D(np.array([0, 0, 0]))[1]; cv2.line(img, (20, y0), (W1 - 20, y0), (255, 0, 0), 1)
    cv2.putText(img, opt("--titel", lauf.name) + " | oben Ansicht u-z, unten Draufsicht u-w (blau = Wandebene, nach oben = vor der Wand, w 3-fach gestreckt)", (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    cv2.putText(img, "grau A-Sweep, rot Referenz, hellgruen LIMAP, dunkelgruen belegt", (10, H1 + H2 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)
    cv2.imwrite(aus, img, [cv2.IMWRITE_JPEG_QUALITY, 85]); print("Bild", aus)


if __name__ == "__main__":
    main()
