"""Verwandt: tools/ecken_peilung_tor.py, tools/anschlussdach_mass.py (Projektion), Doku/projekt/pipeline/restfehler_ursache_1213. Meter-Auswertung fuer Pixel-Tore der Ecken-Triangulation (13.12.2026, Plan F, Zweig tore-meter-1213). ERGAENZUNG, ersetzt kein px-Tor.
Ursache: Doku/projekt/pipeline/restfehler_ursache_1213/README.md - Restfehler in px haengt am Abstand Kamera-Punkt (nah 173 px/m, fern 80 px/m), in Metern am Objekt
streuen alle Ecken gleich (~0,08-0,13 m). Je Foto: m = px * Entfernung(Kamera, Punkt) / f_px (f_px aus der SfM-Kamera K-*.json); Median je Punkt.
Aufruf als Bibliothek: meter_je_foto(K, P, px), meter_median(K_liste, P, px_liste), urteil(median_m). Kein eigener Lauf. Keine rc-Wirkung bestehender Werkzeuge."""
import numpy as np, cv2

# Arbeitswert, KEINE unabhaengige Schwelle: obere Grenze der gemessenen Punkt-Unschaerfe 0,078-0,13 m aus DENSELBEN Daten (Register tools/schwellen_register.json)
METER_TOR = 0.12


def kamera_zentrum(K):
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]
    return -R.T @ np.array(K["t"], float)


def meter_je_foto(K, P, px):
    """px (Restfehler in Originalpixeln) -> Meter am Objekt am Punkt P (3D, Modellkoordinaten)."""
    d = float(np.linalg.norm(kamera_zentrum(K) - np.asarray(P, float)))
    return float(px) * d / float(K["f_px"]), d


def meter_median(Ks, P, pxs):
    """Median ueber Fotos -> (median_m, median_entfernung_m, liste_m)."""
    mm, dd = zip(*[meter_je_foto(K, P, p) for K, p in zip(Ks, pxs)])
    return float(np.median(mm)), float(np.median(dd)), list(mm)


def urteil(median_m, grenze=None):
    return "GRUEN" if median_m <= (METER_TOR if grenze is None else grenze) else "ROT"
