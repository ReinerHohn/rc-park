#!/usr/bin/env python3
"""drehkoerper_profil_tor.py - TOR "Formklasse/Profil" fuer Drehkoerper (Laterne/Zwiebel/Knauf, Tuermchen-Haube): gebautes Modell gegen das FOTO-Profil r(z).

Anlass: Blindpruefung 30.11.2026 (wand1, Befunde 16/17, /media/oem/rcdaten/tmp/blindpruefung_1130/befunde.md): Kerben im Zwiebelbauch und eine 0,4-0,5-mm-Nadel
fielen keinem Tor auf - Foto-F1 sieht weder Mikrostufen noch Mindestmasse. Dieses Tor misst am STL selbst, je Drehkoerper aus den Fotomessungen:
 PROFIL: Umkreisradius des STL-Schnitts je Foto-Profilhoehe gegen r_foto (Profilpunkte aus >= 3 Fotos, Mehrheit/MAD: drehprofil_punkte) - Abweichung
         > max(TOL_M, TOL_REL * r_foto) = ROT (Formklasse falsch / Profil daneben). Quelle der Sollform = Fotosilhouetten, nie Wolke.
 STUFEN: waagrechte Dreiecke im Profilband (ohne die gemessenen Enden) - Flaeche > STUFE_M2 = ROT (Naht/Kerben, Klasse Ringpaar-Huellen).
 DRUCK:  schmalste Breite des Schnitts (36 Richtungen) von der obersten Profilhoehe bis 2 cm unter die Spitze >= d_min (MINMM x SCALE) - sonst ROT.
V3 ist NICHT die Wahrheit: das Tor darf auch V3 rot melden (gleicher Massstab ueber --skala).
Aufruf: tools/py drehkoerper_profil_tor.py --stl X.stl --objekt_dir modelle/<obj> [--skala 87 | --skala 1] [--aus tor.json]
  objekt_dir/audit/dach_profil.json (laterne_foto.profil_punkte) und audit/koerper_auto.json (haufen[].dach.profil, Tuermchen). rc 0 = alle gruen, 3 = ROT.
Verwandt: tools/drehprofil_punkte.py (Drehprofil aus Fotos, V3-Rezept), tools/drehkoerper_aus_fotos.py (Silhouetten-Drehkoerper) - dieses Tor misst nur das gebaute Profil gegen das Foto, baut nichts
"""
import os, sys, json, math, argparse
import numpy as np
import trimesh

TOL_M = 0.08          # Profilabweichung mind. 8 cm: Fotoraster 5 cm + Kameralage (drehprofil_punkte TOL_Z 0,10 / MAD Bauch 0,05)
TOL_REL = 0.08        # ... bzw. 8 % des Fotoradius (Bauchbreite streut 2-5 %, laterne_aus_fotos; Querschnitt n-Eck/rund bis cos(pi/8) = 8 %)
STUFE_M2 = 0.002      # waagrechte Flaeche im Profilband: 20 cm2 (alter Bau Laterne 0,005 m2, wand1 0,12 m2; ein Druckpixel 0,8 mm^2 x 87^2 = 0,005 m2)
MINMM = float(os.environ.get("MINMM", "0.8")); SCALE = float(os.environ.get("SCALE", "87"))


def schnitt(t, A, z):
    s = t.section([0, 0, 1], [A[0], A[1], z])
    if s is None: return None
    p = np.asarray(s.vertices)[:, :2]; d = np.hypot(p[:, 0] - A[0], p[:, 1] - A[1]); return p[d < 3.0]   # nur nahe der Achse (Dach/Wand weg)


def radius_richtungen(p, A, r_max, n=72):
    """Radius des Drehkoerpers aus dem Schnitt: je Richtungssektor (n) der groesste Achsabstand < r_max, dann MEDIAN ueber die Sektoren (eine angrenzende Wand
    belegt nur einige Sektoren und verschiebt den Median nicht). None = kein Schnitt."""
    if p is None or not len(p): return None
    d = np.hypot(p[:, 0] - A[0], p[:, 1] - A[1]); w = np.arctan2(p[:, 1] - A[1], p[:, 0] - A[0]); k = d < r_max
    if not k.any(): return None
    b = ((w[k] + math.pi) / (2 * math.pi) * n).astype(int) % n; r = np.zeros(n); np.maximum.at(r, b, d[k]); r = r[r > 0]
    return float(np.median(r)) if len(r) >= n // 4 else None


def breite_min(p):
    return min(float(np.ptp(p @ np.array([math.cos(w), math.sin(w)]))) for w in np.radians(np.arange(0, 180, 5)))


def pruefe_koerper(t, name, A, profil, z_spitze=None, d_min=None):
    A = np.asarray(A, float); erg = dict(name=name, achse=A.tolist(), profil=[], rot=[])
    for z, rf in profil:
        p = schnitt(t, A, z + 1e-3); rm = radius_richtungen(p, A, 1.5 * rf + 0.3)
        if rm is None: rm = radius_richtungen(schnitt(t, A, z - 0.05), A, 1.5 * rf + 0.3)     # oberster Punkt: Spitze als Druckstumpf bis 5 cm tiefer gekappt
        tol = max(TOL_M, TOL_REL * rf); ok = rm is not None and abs(rm - rf) <= tol
        erg["profil"].append(dict(z=round(z, 3), r_foto=round(rf, 3), r_modell=None if rm is None else round(rm, 3), tol=round(tol, 3), ok=ok))
    nfalsch = sum(not q["ok"] for q in erg["profil"])
    if nfalsch: erg["rot"].append(f"PROFIL: {nfalsch}/{len(profil)} Hoehen ausserhalb der Fototoleranz")
    z0, z1 = profil[0][0], profil[-1][0]; c = t.triangles_center; n = t.face_normals
    rz = np.interp(c[:, 2], [q[0] for q in profil], [q[1] for q in profil])                       # nur Flaechen AM Drehkoerper (Nachbarwand/Gesimse weg)
    sel = (c[:, 2] > z0 + 0.06) & (c[:, 2] < z1 - 0.06) & (np.hypot(c[:, 0] - A[0], c[:, 1] - A[1]) < rz + 0.15) & (np.abs(n[:, 2]) > 0.99)
    erg["stufen_m2"] = round(float(t.area_faces[sel].sum()), 5); erg["stufen_dreiecke"] = int(sel.sum())
    if erg["stufen_m2"] > STUFE_M2: erg["rot"].append(f"STUFEN: {erg['stufen_m2']} m2 waagrecht im Profilband z {z0:.2f}..{z1:.2f} (Naht/Kerben)")
    if z_spitze and d_min:
        bs = []
        for z in np.arange(z1 + 0.05, z_spitze - 0.02, 0.05):
            p = schnitt(t, A, z)
            if p is not None: p = p[np.hypot(p[:, 0] - A[0], p[:, 1] - A[1]) < 0.5]                     # Nadel/Stange: nur der Kern um die Achse
            if p is not None and len(p) >= 3: bs.append((round(float(z), 2), breite_min(p)))
        erg["druck_min_m"] = round(min(b for _, b in bs), 4) if bs else None
        if bs and erg["druck_min_m"] < 0.98 * d_min:
            zs_ = [z for z, b in bs if b < 0.98 * d_min]
            erg["rot"].append(f"DRUCK: schmalste Breite {erg['druck_min_m'] * 1000 / SCALE:.2f} mm < {MINMM} mm bei z {zs_[0]}..{zs_[-1]}")
    erg["gruen"] = not erg["rot"]; return erg


def koerper_aus_objekt(od):
    """Sollprofile aus den Fotomessungen: Laterne (dach_profil.laterne_foto.profil_punkte), Rundkoerper-Hauben (koerper_auto haufen[].dach.profil)."""
    K = []; au = os.path.join(od, "audit")
    try:
        LF = json.load(open(os.path.join(au, "dach_profil.json"))).get("laterne_foto") or {}
        PP = LF.get("profil_punkte") or {}
        if PP.get("gueltig") and PP.get("profil"):
            K.append(dict(name="laterne", achse=LF["achse"], profil=[(float(z), float(r)) for z, r in PP["profil"]], z_spitze=float(PP["punkte"]["spitze"]["z"])))
    except FileNotFoundError: pass
    try:
        for i, H in enumerate(json.load(open(os.path.join(au, "koerper_auto.json"))).get("haufen") or []):
            D = H.get("dach") or {}
            if D.get("gueltig") and D.get("profil") and H.get("kreis"):
                zs = max([float(q.get("z_oben") or q.get("z1") or 0) for q in D.get("aufsatz") or []] + [float(D.get("z_spitze") or 0)])
                K.append(dict(name=f"rund{i}_haube", achse=[H["kreis"]["x"], H["kreis"]["y"]], profil=[(float(z), float(r)) for z, r in D["profil"]], z_spitze=zs or None))
    except FileNotFoundError: pass
    return K


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--stl", required=True); ap.add_argument("--objekt_dir", required=True)
    ap.add_argument("--skala", type=float, default=None, help="STL-Einheit: 87 = mm bei 1:87 (Standard: automatisch, z > 100 -> mm 1:SCALE), 1 = Meter")
    ap.add_argument("--aus"); a = ap.parse_args(argv)
    t = trimesh.load(a.stl, process=False)
    sk = a.skala if a.skala is not None else (SCALE if t.bounds[1][2] > 100 else 1.0)
    if sk != 1.0: t.apply_scale(sk / 1000.0)
    d_min = MINMM * SCALE / 1000.0; out = dict(stl=a.stl, skala=sk, d_min_m=d_min, tol=dict(TOL_M=TOL_M, TOL_REL=TOL_REL, STUFE_M2=STUFE_M2), koerper=[])
    for k in koerper_aus_objekt(a.objekt_dir):
        e = pruefe_koerper(t, k["name"], k["achse"], k["profil"], k.get("z_spitze"), d_min); out["koerper"].append(e)
        print(f"{k['name']}: " + ("GRUEN" if e["gruen"] else "ROT - " + "; ".join(e["rot"])) + f" (Stufen {e['stufen_m2']} m2, Druck min {e.get('druck_min_m')})")
    out["gruen"] = all(e["gruen"] for e in out["koerper"]) and bool(out["koerper"])
    if a.aus: json.dump(out, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return 0 if out["gruen"] else 3


if __name__ == "__main__":
    sys.exit(main())
