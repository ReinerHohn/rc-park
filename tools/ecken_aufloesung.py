"""Aufloesungsmass + Geaest-/Rauschmass der Fotowahl fuer die Ecken-Klickseite (14.12.2026, Plan G1, Zweig fotowahl-aufloesung-1214; Messgeraet, aendert nichts am Modell).
Klasse (Kontaktbild L9/B9/R10): Foto zeigt den Punkt, aber (a) zu kleine Abbildung - der Kandidatenraum ist im Foto nicht aufloesbar (R ames vf_221: Kandidat wenige Pixel gross) oder
(b) Strukturrauschen im Ausschnitt - kahles Geaest vor Himmel (L ames vf_017), das das Gruenfilter (nur Laub) nicht sieht.
(a) aufloesung: tor_px = f_px * tor_meter.METER_TOR / Tiefe = Pixel je Torbreite (genau die Toleranz, mit der ecken_klickseite.lagebeleg arbeitet). Kandidatenradius_px = radius_m * f_px / Tiefe.
    Foto nur in die Hauptliste, wenn tor_px >= AUFLOES_MIN_PX (>= ~1 px je 1,2 cm am Objekt).
(b) rausch_mass im Ausschnitt (auf <= 400 px verkleinert): Kantendichte (Anteil Pixel mit Gradient > 8 Grauwert/px), 'unkoh' = Anteil der kantenreichen 15-px-Bloecke mit Richtungskohaerenz < 0,5
    (viele Richtungen), 'dunkel_fein' = Anteil feiner dunkler Kantenpixel in hellem Umfeld (Aeste vor Himmel). rauschig = Dichte >= RAUSCH_DICHTE UND (unkoh >= RAUSCH_UNKOH ODER dunkel_fein >= RAUSCH_DKL).
    Dazwischen (Dichte > ABZUG_AB) nur Rangabzug (rang_faktor, nie unter 0,5), kein Aus. Ehrlich: die Beispiele vf_221/vf_002 trennt das Rauschmass NICHT (Dichte 0,33/0,31 nahe den Positiven bis 0,27);
    sie fallen ueber die Aufloesung bzw. den Rangabzug. Beleg: Doku/projekt/pipeline/ecken_klickseite_1214/regel_aufloesung.md, tools/schwellen_register.json.
Aufruf als Bibliothek: bewerte(K, P, bgr) -> dict(ok, art, grund, faktor, aufl, rausch). Kein eigener Lauf. Test tools/test_ecken_fotowahl_aufloesung.py.
Verwandt: tools/ecken_klickseite.py (sichtfotos_je_ecke), tools/ecken_fotowahl.py (auswahl_lage zurueck=), tools/ecken_kantenpruefung.py (relevanz_mass), tools/tor_meter.py"""
import math
import numpy as np, cv2
import tor_meter as TM

AUFLOES_MIN_PX = 9.5   # Pixel je Torbreite (METER_TOR 0,12 m) mindestens; Positive >= 10,0 (L commons 192), Negative <= 9,3 (R vf_002), 6,5 (L vf_017), 4,2 (R vf_221); Luecke 9,3-10,0 (Register)
RAUSCH_DICHTE = 0.45   # Kantendichte (Anteil Pixel mit Gradient > 8) ab der ein Ausschnitt als Geaest/Rauschen gilt (zusammen mit RAUSCH_UNKOH/RAUSCH_DKL); Positive <= 0,274, vf_017 0,55 (Register)
RAUSCH_UNKOH = 0.45    # Anteil richtungsunkoharenter kantenreicher Bloecke; Positive <= 0,35, vf_017 0,49 (Register)
RAUSCH_DKL = 0.03      # Anteil feiner dunkler Kanten in hellem Umfeld (Aeste vor Himmel); Positive <= 0,015, vf_017 0,048 (Register)
ABZUG_AB = 0.28        # Kantendichte, ab der der Rang bis RAUSCH_DICHTE linear auf 0,5 faellt (Positive <= 0,274); ANNAHME, nur Rangfolge (Register)
GRAD_KANTE = 8.0       # Grauwertgradient je Pixel, ab dem ein Pixel als Kantenpixel zaehlt (Sobel/8 nach Gauss 1 px); Arbeitswert (Register)


def _tiefe(K, X):
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; return float((R @ np.asarray(X, float) + np.array(K["t"], float))[2])


def aufloesung(K, P, meter=None):
    """Aufloesung der Kandidatengruppe P (N,3, Modellkoordinaten) im Foto der Kamera K -> dict(tiefe_m, px_je_m, tor_px, radius_px, radius_m). Tiefe <= 0.5 m: Nullwerte (nicht sichtbar)."""
    meter = TM.METER_TOR if meter is None else meter
    P = np.atleast_2d(np.asarray(P, float)); X = P.mean(0); r = float(np.linalg.norm(P - X, axis=1).max()) if len(P) > 1 else 0.0; z = _tiefe(K, X)
    if z < 0.5: return dict(tiefe_m=z, px_je_m=0.0, tor_px=0.0, radius_px=0.0, radius_m=r)
    pm = float(K["f_px"]) / z
    return dict(tiefe_m=z, px_je_m=pm, tor_px=pm * meter, radius_px=pm * r, radius_m=r)


def aufloesung_urteil(a, minimum=None):
    """-> (ok, Grund oder ''): Pixel je Torbreite >= AUFLOES_MIN_PX."""
    minimum = AUFLOES_MIN_PX if minimum is None else minimum
    if a["tor_px"] <= 0: return False, "Punkt hinter der Kamera oder zu nah"
    if a["tor_px"] < minimum: return False, f"zu klein abgebildet ({a['tor_px']:.1f} px je {TM.METER_TOR:g} m < {minimum:g}; Kandidatenkreis {a['radius_px']:.0f} px, Abstand {a['tiefe_m']:.0f} m)"
    return True, ""


def rausch_mass(bgr):
    """Geaest-/Rauschmass eines Ausschnitts (BGR oder Grau, <= 400 px) -> dict(dichte, unkoh, dunkel_fein). None/leer -> Nullwerte."""
    n = dict(dichte=0.0, unkoh=0.0, dunkel_fein=0.0)
    if bgr is None or getattr(bgr, "size", 0) == 0: return n
    s = 400.0 / max(bgr.shape[:2]); k = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else bgr
    g = cv2.cvtColor(k, cv2.COLOR_BGR2GRAY).astype(np.float32) if k.ndim == 3 else k.astype(np.float32); gb = cv2.GaussianBlur(g, (0, 0), 1.0)
    gx = cv2.Sobel(gb, cv2.CV_32F, 1, 0, ksize=3) / 8.0; gy = cv2.Sobel(gb, cv2.CV_32F, 0, 1, ksize=3) / 8.0; kant = np.hypot(gx, gy) > GRAD_KANTE
    jxx = cv2.boxFilter(gx * gx, -1, (15, 15)); jyy = cv2.boxFilter(gy * gy, -1, (15, 15)); jxy = cv2.boxFilter(gx * gy, -1, (15, 15))
    sp = jxx + jyy; d = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2); koh = np.where(sp > 1e-3, d / np.maximum(sp, 1e-9), 0.0); lok = sp > 4.0
    hell_umf = cv2.boxFilter((gb > 150).astype(np.float32), -1, (9, 9)) > 0.3
    return dict(dichte=float(kant.mean()), unkoh=float(((koh < 0.5) & lok).sum() / max(1, lok.sum())) if lok.any() else 0.0,
                dunkel_fein=float(((gb < 110) & hell_umf & kant).sum() / max(1, hell_umf.sum())))


def rausch_urteil(m):
    """-> (ok, Grund oder ''): rauschig = Dichte >= RAUSCH_DICHTE und (unkoh >= RAUSCH_UNKOH oder dunkel_fein >= RAUSCH_DKL)."""
    if m["dichte"] >= RAUSCH_DICHTE and (m["unkoh"] >= RAUSCH_UNKOH or m["dunkel_fein"] >= RAUSCH_DKL):
        return False, f"Geaest/Rauschen (Kantendichte {m['dichte']:.2f}, richtungsunkoharent {m['unkoh']:.2f}, feine dunkle Kanten {m['dunkel_fein']:.3f})"
    return True, ""


def rang_faktor(m):
    """Rangabzug fuer dichte Ausschnitte unterhalb der Hartgrenze: 1,0 bis ABZUG_AB, dann linear bis 0,5 bei RAUSCH_DICHTE (nie darunter)."""
    return 1.0 - 0.5 * min(1.0, max(0.0, (m["dichte"] - ABZUG_AB) / (RAUSCH_DICHTE - ABZUG_AB)))


def bewerte(K, P, bgr):
    """Foto-Urteil fuer die Hauptliste: Aufloesung zuerst, dann Rauschen -> dict(ok, art ('aufloesung'|'rauschen'|''), grund, faktor (Rangfaktor), aufl, rausch)."""
    a = aufloesung(K, P); r = rausch_mass(bgr); f = rang_faktor(r)
    ok, grund = aufloesung_urteil(a); art = "aufloesung"
    if ok: ok, grund = rausch_urteil(r); art = "rauschen"
    return dict(ok=ok, art="" if ok else art, grund=grund, faktor=f, aufl=a, rausch=r)
