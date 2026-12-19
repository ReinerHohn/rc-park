#!/usr/bin/env python3
"""test_wahl_lage_messen.py - WIRKUNG der Wahl-Klasse 'lage' (19.12.2026, Zweig fenster-lage-1219).

Befund: Finder-Arbeitsliste (Kurzkette 092236) fuehrt zone:fenster_f00_u22_z235-254 als 'lage' -> peil_anker, Pruefauftrag 'zone_lage'
('Versatz Modellkante gegen Fotokante in der Zone'). Den Pruefauftrag misst NIEMAND: zone_lage steht nur als Text in tools/abweichung_wahl.py, die
Stelle bleibt auf der Arbeitsliste, egal ob das Modell inzwischen stimmt oder weiter verschoben ist (Klasse: Arbeitsliste ohne Messung). Fix:
abweichung_wahl.lage_pruefen (Modellkanten gegen Fotokanten je Foto, gepaart ueber ein 3D-Versatzgitter, richtungstreu) + lage_urteil (>= 3 Fotos,
Mehrheit, Gegenprobe mit bekannter Dosis) + Wirkung in stufe() (Feld 'lage', Messung an der Arbeitslisten-Zeile).

  A lage_pruefen findet einen bekannten Bildversatz (Modellkanten gegen verschobene Fotokanten) auf 1 Gitterschritt
  B lage_urteil: 3 Ansichten, gleicher 3D-Versatz 0,12/0/-0,08 m -> 'verschoben', Versatz auf 1 Gitterschritt
  C lage_urteil: kein Versatz -> 'ok' (Versatz <= LAGE_TOL_M)
  D lage_urteil: nur 2 Fotos -> 'unbestimmt' (Regel >= 3 Fotos)
  E Arbeitsliste: Messung haengt an der 'lage'-Zeile (messung.urteil), andere Klassen unberuehrt
Rot vor dem Fix: lage_pruefen/lage_urteil/lage_anhaengen fehlen (AttributeError).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_wahl_lage_messen.py   (rc 0 = alle gruen)"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichung_wahl as AW

FEHL = []


def pruef(ok, text):
    print(("OK   " if ok else "ROT  ") + text)
    if not ok: FEHL.append(text)


def szene(H=220, W=220):
    """Grauwertbild: Wand hell, Rundbogenfenster dunkel, Nische mittel (zwei verschachtelte Umrisse, wie f00) -> (grau, Kanten)."""
    import cv2
    g = np.full((H, W), 200, np.uint8)
    cv2.rectangle(g, (60, 70), (160, 180), 150, -1); cv2.ellipse(g, (110, 70), (50, 40), 0, 180, 360, 150, -1)
    cv2.rectangle(g, (95, 95), (125, 180), 40, -1); cv2.ellipse(g, (110, 95), (15, 15), 0, 180, 360, 40, -1)
    return g, cv2.Canny(g, 50, 120) > 0


def verschoben(g, dx, dy):
    import cv2
    return cv2.warpAffine(g, np.float32([[1, 0, dx], [0, 1, dy]]), (g.shape[1], g.shape[0]), borderMode=cv2.BORDER_REPLICATE)


def ansicht(J, delta):
    """Foto = Modellszene um J @ delta (px) verschoben; Modell = Szene. -> lage_pruefen-Ergebnis."""
    import cv2
    mg, mk = szene(); sh = np.asarray(J, float) @ np.asarray(delta, float)
    fg = verschoben(mg, sh[0], sh[1]); fe = cv2.Canny(fg, 50, 120) > 0
    maske = np.zeros(mg.shape, bool); maske[20:200, 20:200] = True
    return AW.lage_pruefen(fe, mk, maske, J, AW.lage_gitter(), foto_grau=fg, modell_grau=mg)


try:
    G = AW.lage_gitter(); st = AW.LAGE_SCHRITT_M
    J1 = np.array([[100.0, 0.0, 0.0], [0.0, 0.0, -100.0]])            # frontal: Welt-x nach rechts, z nach oben (Bild-y nach unten)
    J2 = np.array([[70.0, 70.0, 0.0], [0.0, 0.0, -100.0]])            # schraeg von links
    J3 = np.array([[70.0, -70.0, 0.0], [5.0, 0.0, -100.0]])           # schraeg von rechts
    d_true = np.array([0.12, 0.0, -0.08])
    r = ansicht(J1, d_true); b = G[int(np.argmax(r["treffer"]))]
    pruef(np.max(np.abs(J1 @ (b - d_true))) <= 100 * st + 1e-6, f"A bekannter Bildversatz wiedergefunden: bester Versatz {np.round(b, 3).tolist()} (wahr {d_true.tolist()}, Bild nur x/z)")
    je = [dict(foto=f"v{i}", **ansicht(J, d_true)) for i, J in enumerate((J1, J2, J3))]
    u = AW.lage_urteil(je, G)
    pruef(u["urteil"] == "verschoben" and np.max(np.abs(np.asarray(u["versatz_m"]) - d_true)) <= st + 1e-6,
          f"B 3 Ansichten, gleicher 3D-Versatz -> verschoben {u.get('versatz_m')} ({u['urteil']}: {u.get('grund')})")
    je0 = [dict(foto=f"v{i}", **ansicht(J, np.zeros(3))) for i, J in enumerate((J1, J2, J3))]
    u0 = AW.lage_urteil(je0, G)
    pruef(u0["urteil"] == "ok" and np.linalg.norm(u0["versatz_m"]) <= AW.LAGE_TOL_M, f"C kein Versatz -> ok ({u0['urteil']}: {u0.get('versatz_m')})")
    pruef(AW.lage_urteil(je[:2], G)["urteil"] == "unbestimmt", "D nur 2 Fotos -> unbestimmt (>= 3 Fotos)")
    A = [dict(klasse="lage", fleck="zone:x", auftrag="peil_anker"), dict(klasse="fehlt", fleck="zone:x", auftrag="bauen_aus_fotokanten")]
    AW.lage_anhaengen(A, [dict(fleck="zone:x", urteil="ok", versatz_m=[0.0, 0.0, 0.0], n_gemessen=5)])
    pruef(A[0].get("messung", {}).get("urteil") == "ok" and "messung" not in A[1], "E Messung an der lage-Zeile, andere Klasse unberuehrt")
except AttributeError as x:
    pruef(False, f"Wirkung 'lage' fehlt: {x}")

print("ERGEBNIS:", "alle gruen" if not FEHL else f"{len(FEHL)} ROT")
sys.exit(1 if FEHL else 0)
