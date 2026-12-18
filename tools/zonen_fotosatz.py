#!/usr/bin/env python3
"""zonen_fotosatz.py - TEILSATZ des festen Fotosatzes: nur die Fotos, die eine 3D-Stelle sehen (18.12.2026, Beschleuniger Vormessung).

Anlass: ein Finder-Lauf ueber 160 Fotos dauert 160-320 s; eine Aenderung an EINEM Bauteil (Fenster, Randzone) sehen aber nur 15-40 Fotos.
Die anderen Fotos liefern exakt Differenz 0 und verduennen die gepaarte Statistik (glatt_f03_100: 34 schlechter / 1 besser, aber t nur 2,5).
Dieses Werkzeug waehlt aus einem festen Satz (kamera_liste) die Fotos, in denen die Stelle (Mitte + Radius, Modellkoordinaten in m) im Bild liegt,
vor der Kamera, gross genug (--min_px) und - wenn die Wandnormale gegeben ist - von vorn gesehen (--max_winkel). Dazu je Foto cm je Pixel an der
Stelle in ORIGINALaufloesung und im Arbeitsbild des Finders (--breite), damit sichtbar ist, welche Fotos ein Detail ueberhaupt aufloesen.
Ausgabe: JSON wie finder_fotosatz.json (kamera_liste = Teilsatz, Reihenfolge wie im Quellsatz) fuer abweichungsfinder.py --kameras_wie /
messnachweis.py --fotosatz. Der Teilsatz ist eine VORMESSUNG: der Beweis fuer einen Merge bleibt der volle Satz (andere Stellen duerfen nicht
schlechter werden). GRENZE: keine Verdeckungspruefung (Baum, Nachbarhaus, Eigenverdeckung ausser ueber die Normale) und keine Verzeichnung -
Fotos am Bildrand koennen faelschlich drin sein; das kostet nur Rechenzeit, verfaelscht aber nichts (ihre Differenz ist 0).
Aufruf: python3 -I tools/zonen_fotosatz.py SATZ.json --k_dir modelle/<obj>/messprotokoll --mitte X,Y,Z --radius R --aus teilsatz.json
        [--normale NX,NY,NZ] [--max_winkel 75] [--min_px 60] [--breite 1280] [--max_cm_px 0]
Test: tools/test_zonen_fotosatz.py. Verwandt: tools/rest_gepaart.py (Auswertung), tools/messnachweis.py (teilsaetze = Zufalls-Teilsaetze)."""
import sys, os, json, math, argparse
import numpy as np


def rodrigues(r):
    r = np.asarray(r, float); th = float(np.linalg.norm(r))
    if th < 1e-12: return np.eye(3)
    k = r / th; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * (K @ K)


def sicht(k, mitte, radius, normale=None, breite=1280):
    """Kamera k (rvec, t, f_px, cx, cy, bild=[w, h]) gegen eine Kugel (mitte, radius) -> dict(im_bild, px, cm_px_orig, cm_px_arbeit, winkel_grad) oder None (hinter der Kamera)."""
    R = rodrigues(k["rvec"]); t = np.asarray(k["t"], float); X = np.asarray(mitte, float); p = R @ X + t
    if p[2] <= 0.1: return None
    w, h = k["bild"]; f = float(k["f_px"]); u = f * p[0] / p[2] + float(k.get("cx", w / 2)); v = f * p[1] / p[2] + float(k.get("cy", h / 2))
    r_px = f * radius / p[2]; m_px = p[2] / f                                         # Meter je Pixel an der Stelle (Originalaufloesung)
    s = min(1.0, breite / max(w, h))
    win = None
    if normale is not None:
        n = np.asarray(normale, float); n = n / (np.linalg.norm(n) or 1.0); C = -R.T @ t; b = C - X; b = b / (np.linalg.norm(b) or 1.0)
        win = math.degrees(math.acos(max(-1.0, min(1.0, float(n @ b)))))
    return dict(im_bild=bool(-r_px <= u <= w + r_px and -r_px <= v <= h + r_px), px=2 * r_px, cm_px_orig=100 * m_px, cm_px_arbeit=100 * m_px / s, winkel_grad=win)


def waehlen(liste, k_dir, mitte, radius, normale=None, max_winkel=75.0, min_px=60.0, breite=1280, max_cm_px=0.0):
    drin, raus = [], {}
    for nr in liste:
        try: k = json.load(open(os.path.join(k_dir, f"K-{nr}.json")))["kamera"]
        except Exception: raus[nr] = "keine Kameradatei"; continue
        s = sicht(k, mitte, radius, normale, breite)
        if s is None: raus[nr] = "hinter der Kamera"
        elif not s["im_bild"]: raus[nr] = "nicht im Bild"
        elif s["px"] < min_px: raus[nr] = f"zu klein ({s['px']:.0f} px)"
        elif s["winkel_grad"] is not None and s["winkel_grad"] > max_winkel: raus[nr] = f"zu schraeg/von hinten ({s['winkel_grad']:.0f} Grad)"
        elif max_cm_px and s["cm_px_orig"] > max_cm_px: raus[nr] = f"zu grob ({s['cm_px_orig']:.1f} cm/px)"
        else: drin.append((nr, s))
    return drin, raus


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("satz"); ap.add_argument("--k_dir", required=True); ap.add_argument("--mitte", required=True); ap.add_argument("--radius", type=float, required=True)
    ap.add_argument("--normale"); ap.add_argument("--max_winkel", type=float, default=75.0); ap.add_argument("--min_px", type=float, default=60.0)
    ap.add_argument("--breite", type=int, default=1280); ap.add_argument("--max_cm_px", type=float, default=0.0); ap.add_argument("--aus", required=True); a = ap.parse_args()
    S = json.load(open(a.satz)); L = S if isinstance(S, list) else (S.get("kamera_liste") or S.get("fotosatz") or [])
    mitte = [float(x) for x in a.mitte.split(",")]; normale = [float(x) for x in a.normale.split(",")] if a.normale else None
    drin, raus = waehlen(L, a.k_dir, mitte, a.radius, normale, a.max_winkel, a.min_px, a.breite, a.max_cm_px)
    if not drin: print(f"ZONEN-FOTOSATZ: KEIN Foto von {len(L)} sieht die Stelle {mitte} (r {a.radius} m) - nichts geschrieben"); return 3
    cm = sorted(s["cm_px_orig"] for _, s in drin); ca = sorted(s["cm_px_arbeit"] for _, s in drin); g = {}
    for v in raus.values(): g[v.split(" (")[0]] = g.get(v.split(" (")[0], 0) + 1
    json.dump(dict(zweck="Teilsatz fuer die Vormessung einer Stelle (tools/zonen_fotosatz.py); Beweis bleibt der volle Satz", quelle_satz=os.path.abspath(a.satz), mitte=mitte, radius_m=a.radius,
                   normale=normale, max_winkel=a.max_winkel, min_px=a.min_px, breite=a.breite, max_cm_px=a.max_cm_px, kamera_liste=[nr for nr, _ in drin],
                   je_foto={nr: {k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items()} for nr, s in drin}, ausgeschlossen=g), open(a.aus, "w"), indent=1)
    print(f"ZONEN-FOTOSATZ: {len(drin)} von {len(L)} Fotos sehen die Stelle {mitte} (r {a.radius} m); ausgeschlossen {g}")
    print(f"  cm je Pixel an der Stelle: Original Median {cm[len(cm) // 2]:.1f} (bestes {cm[0]:.1f}), Arbeitsbild {a.breite} px Median {ca[len(ca) // 2]:.1f} (bestes {ca[0]:.1f}); "
          f"{sum(1 for c in cm if c <= 1.5)} Fotos <= 1,5 cm/px im Original -> {a.aus}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
