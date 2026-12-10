#!/usr/bin/env python3
"""rueckschritt_bilder.py NEU_KURZKETTE_ORDNER --vorlauf BEZUG_KURZKETTE_ORDNER [--aus ORDNER] [--min_m 15] [--max 12] - Bildpflicht fuer Rueckschritt-Stellen (10.12.2026).
Anlass: Stand 004631 (Nord-Konsole zu Kasten) ging auf die 3D-Seite, obwohl der Finder die Stelle selbst gemeldet hatte (Fleck 'rest_rueckschritt' bei [3.6,18.8,9.3], Bestenliste
57 m statt 13 m). Die festen sechs Ansichten von ansicht_pflicht.py schauen nicht auf die Stellen, die der Stand NEU verschlechtert hat; niemand las die Rueckschritt-Liste.
Verfahren (generisch, ohne Ortswerte): Stellen = (a) Bestenliste-Regionen, deren rote Kante im neuen Lauf um >= min_m ueber dem Bezug liegt (3-m-Umkreis), plus
(b) alle Finder-Flecken 'rest_rueckschritt' des neuen Laufs. Je Stelle ein Bild nebeneinander BEZUG | NEU, Blick von aussen (Richtung Turmmitte -> Stelle) mit dem STL beider Staende.
Ergebnis: <aus>/rueckschritt_bilder.json (Liste der Stellen, Pfade) + Blatt-Bilder. ansicht_pflicht.py --rueckschritt ... uebernimmt das ins Pruefzeichen; der Hook verlangt es.
Verwandt: tools/ansicht_pflicht.py, tools/modell_ansicht.py, tools/restkarte_vergleich.py, .claude/hooks/ansicht_waechter.py, tools/kurzkette.py (Bestenliste, Urteil). Vorlaeufer: keiner."""
import sys, os, json, math, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); PY = "/media/oem/scan/venv-seg/bin/python"
MITTE_XY = (-2.0, 17.0)   # B Turmmitte im Modellrahmen (Grundriss-Mitte der Bounding Box x -8,9..5,1; y ca. 9..25) - nur Blickrichtung, keine Gestalt
ABSTAND_M = 14.0; HOEHE_PLUS = 2.0; BRENN = 1800

def stl_von(d): return os.path.join(d, "repo", "modelle", "stl", "schwabentor-1122_1-87.stl")
def rot(d):
    j = json.load(open(os.path.join(d, "bestenliste", "bestenliste_tor.json")))
    return [(tuple(float(v) for v in (x.get("ort") or x.get("mitte"))), float(x.get("laenge_m") or 0)) for x in j.get("rot_global", j.get("rot")) or []]   # S03: globales Rot
def finder(d):
    p = os.path.join(d, "repo", "modelle", "schwabentor-1122", "audit", "abweichungen_liste.json")
    return json.load(open(p)).get("befunde", []) if os.path.exists(p) else []
def stellen(neu, bezug, min_m, mx):
    R0 = rot(bezug); S = []
    for o, l in rot(neu):
        dn = l; db = sum(b for q, b in R0 if math.dist(q, o) <= 3.0)
        if dn - db >= min_m: S.append(dict(art="bestenliste", mitte=list(o), neu_m=round(dn), bezug_m=round(db), gewicht=dn - db))
    for x in finder(neu):
        if x.get("art") == "rest_rueckschritt" and x.get("mitte"):
            S.append(dict(art="rest_rueckschritt", mitte=[float(v) for v in x["mitte"]], schwere=round(float(x.get("schwere") or 0), 2), gewicht=float(x.get("schwere") or 0) * 100))
    S.sort(key=lambda s: -s["gewicht"]); out = []
    for s in S:   # nahe Stellen zusammenfassen (Bild zeigt 3-m-Umgebung)
        if all(math.dist(s["mitte"], t["mitte"]) > 3.0 for t in out): out.append(s)
    return out[:mx]
def ansicht(stl, p, aus):
    dx, dy = p[0] - MITTE_XY[0], p[1] - MITTE_XY[1]; n = math.hypot(dx, dy) or 1.0
    von = (p[0] + dx / n * ABSTAND_M, p[1] + dy / n * ABSTAND_M, p[2] + HOEHE_PLUS)
    r = subprocess.run([PY, "-I", os.path.join(HERE, "modell_ansicht.py"), aus, "--stl", stl, "--von", *map(str, von), "--nach", *map(str, p), "--f", str(BRENN), "--groesse", "700", "600"], capture_output=True, text=True)
    return os.path.exists(aus) and r.returncode == 0
def main(a):
    if len(a) < 3 or "--vorlauf" not in a: sys.exit(__doc__)
    neu = a[0].rstrip("/"); bezug = a[a.index("--vorlauf") + 1].rstrip("/")
    aus = a[a.index("--aus") + 1] if "--aus" in a else os.path.join("/media/oem/rcdaten/tmp/rueckschritt_bilder", os.path.basename(neu)); os.makedirs(aus, exist_ok=True)
    min_m = float(a[a.index("--min_m") + 1]) if "--min_m" in a else 15.0; mx = int(a[a.index("--max") + 1]) if "--max" in a else 12
    import cv2
    S = stellen(neu, bezug, min_m, mx); res = []
    for i, s in enumerate(S, 1):
        b0 = os.path.join(aus, f"s{i:02d}_bezug.jpg"); b1 = os.path.join(aus, f"s{i:02d}_neu.jpg")
        ok = ansicht(stl_von(bezug), s["mitte"], b0) and ansicht(stl_von(neu), s["mitte"], b1)
        if ok:
            A, B = cv2.imread(b0), cv2.imread(b1); t = f"#{i} {s['art']} {[round(v, 1) for v in s['mitte']]}  BEZUG | NEU"
            bl = np.hstack([A, B]); cv2.putText(bl, t, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2); b = os.path.join(aus, f"stelle_{i:02d}.jpg"); cv2.imwrite(b, bl); s["bild"] = b
        else: s["bild"] = None
        res.append(s)
    json.dump(dict(neu=neu, bezug=bezug, min_m=min_m, stellen=res), open(os.path.join(aus, "rueckschritt_bilder.json"), "w"), indent=1)
    print(f"RUECKSCHRITT-BILDER {len(res)} Stellen (neu {os.path.basename(neu)} gegen {os.path.basename(bezug)}) -> {aus}")
    for s in res: print("  ", s["art"], [round(v, 1) for v in s["mitte"]], s.get("neu_m", s.get("schwere")), s.get("bild"))
if __name__ == "__main__": main(sys.argv[1:])
