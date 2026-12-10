#!/usr/bin/env python3
"""test_drehprofil_gleichstand.py - Laternenhaube: GLEICHSTAND im Synthese-Raster + Formbeiwert des Haubenunterteils (09.12.2026, Plan G2).

Anlass: Abweichungsfinder 07.12./09.12. Fleck West z 47,8 (S 1,98), Plan G2 "Zwiebel zu voll". Nachrechnung der Kurzkette kurz_20261209_181526 (echte Eingaben,
tools/testdaten/g2_laterne_181526_punkte_beob.json): der Haubenfuss r stand in 16 von 31 Fotos (= Mehrheit) auf 0,253 = 0,2 x Bauch = UNTERER RASTERRAND. Ursache-KLASSE:
min() ueber ein Raster nimmt bei gleichem Restfehler den ersten Wert - ein Parameter, den ein Foto nicht sieht (Haubenfuss hinter der Krempe, von unten), landet
stumm am Rand und gewinnt die Mehrheit; dazu war der Unterteil Fuss -> Bauch eine feste Viertelellipse ohne Formbeiwert (Modell dort im Median +5,6 cm breiter als
die Fotokante). Fix (tools/drehprofil_punkte.py): wahl() (gleich gute Rasterwerte -> Mitte, > Haelfte gleich -> keine Stimme), Unterteil nur in Zeilen, in denen die
Haube die Fotokante bildet; Formbeiwert p des Unterteils als Baustein (Superellipse, im Lauf fest p 2: Fotos uneinig).
Gepruefte Faelle (< 60 s, ohne Netz, ohne GPU):
 A. wahl(): eindeutiges Minimum -> Wert, beobachtbar; flache Restkurve -> Mitte statt Rand, nicht beobachtbar; leer -> None.
 B. ECHTE EINGABEN (Kurzlauf 181526): kein Synthese-Mehrheitswert stumm am Rasterrand; Mehrheit nur aus Fotos, die den Parameter sehen; im Mittel ueber alle
    Fotos nicht schlechter als vorher (+1 mm). (Mit offenem p-Raster waere der Unterteil-Fehler +0,056 -> +0,026 m - die Fotos sind dort aber uneinig,
    p bleibt im Lauf fest 2, siehe FORM_U.)
 C. GENERALISIERUNG (Baustein mit offenem p-Raster): synthetische Zwiebeln mit eingezogenem (p 0,7), geradem (p 1,0) und vollem (p 3,0) Unterteil, Fotos von 45 Grad unten + flach: der
    gemessene Radius auf halber Hoehe Fuss -> Bauch trifft die Wahrheit (alte feste Viertelellipse verfehlt p 0,7 und p 1,0).
 D. GEGENPROBE: Wahrheit = Viertelellipse (p 2) bleibt getroffen; alter Block ohne 'u' baut dasselbe Profil wie vorher (Viertelellipse).
 E. Quelltext: wahl/unterteil/synthese_foto ohne Bauwerks-Hoehen (Literale 4x,xx/5x,xx).
"""
import sys, os, json, math, re, inspect
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import drehprofil_punkte as DP
import test_drehprofil_punkte as T0

DATEI = os.path.join(H, "testdaten", "g2_laterne_181526_punkte_beob.json")
F = []


def ok(b, msg):
    print(("    ok   " if b else "    FEHL ") + msg)
    if not b: F.append(msg)


def test_wahl():
    v, s = DP.wahl([(0.30, 1), (0.10, 2), (0.25, 3), (0.40, 4)]); ok(v == 2 and s, f"A1 eindeutiges Minimum -> 2, beobachtbar ({v}, {s})")
    v, s = DP.wahl([(0.079, 0.2), (0.079, 0.3), (0.0795, 0.4), (0.080, 0.5), (0.0805, 0.6), (0.09, 0.7)])
    ok(v == 0.4 and not s, f"A2 flache Restkurve -> Mitte 0.4 statt Rand 0.2, nicht beobachtbar ({v}, {s})")
    v, s = DP.wahl([(np.inf, 1), (np.inf, 2)]); ok(not s, f"A3 keine Zeile (Rest inf) -> nicht beobachtbar ({v}, {s})")
    ok(DP.wahl([]) == (None, False), "A4 leer -> None")


def beob_laden():
    R = json.load(open(DATEI)); A = np.array(R["achse"], float); out = []
    for B in R["punkte_beob"]:
        w = np.array([np.nan if v is None else v for v in B["w"]], float)
        out.append(dict(B, zg=np.array(B["zg"], float), l=-w, r=w, A0=A))
    return R, A, out


def band_fehler(R, A, beob, blk, z0, z1):
    """Je Foto (registriert) Median(Modell - Foto) der Halbbreite im Band z0..z1 und mittlerer Absolutfehler ueber die ganze Laterne ab Pfostenoberkante."""
    P = DP.punkte_als_P(blk); by = {B["nr"]: B for B in beob}; sg = []; ab = []
    for nr in blk["fotos"]:
        B = dict(by[nr]); B["zg"] = B["zg"] - blk["registrierung"].get(nr, 0.0); wm = DP.halbbreite(B)
        wp = DP.vorhersage_breite(B, A, P, R["Z_med"]["r_pfosten_silh"]); g = np.isfinite(wm) & np.isfinite(wp)
        s = g & (B["zg"] >= z0) & (B["zg"] < z1); a = g & (B["zg"] >= P["z_rahmen"]) & (B["zg"] <= P["knauf"][0] + 0.3)
        if s.any(): sg.append(float(np.median(wp[s] - wm[s])))
        if a.any(): ab.append(float(np.mean(np.abs(wp[a] - wm[a]))))
    return float(np.median(sg)), float(np.median(ab))


def test_echte_eingaben():
    R, A, beob = beob_laden(); Z = R["Z_med"]
    blk = DP.punkte_laterne(beob, A, Z["z_pfosten_oben"], Z["r_pfosten_silh"], n_krempe=4, phase_krempe=2.0)
    ok(blk["gueltig"], f"B0 Block gueltig ({blk.get('grund')})")
    if not blk["gueltig"]: return
    p = blk["punkte"]; rb = p["bauch"]["r"]; rand = 0.2 * rb
    benannt = any("Fussradius" in a or "fuss_r" in a for a in blk.get("annahmen", []))
    ok(p["fuss"]["r"] > rand + 1e-3 or benannt, f"B1 Haubenfuss r {p['fuss']['r']} nicht stumm am Rasterrand {rand:.3f} (vorher {R['vorher']['fuss_r']} = Rand)")
    am_rand = sum(1 for s in blk["synthese"].values() if abs(s["fuss_r"] - rand) < 1e-3 and "fuss_r" not in s.get("unsichtbar", []))
    ok(am_rand < len(blk["synthese"]) / 2, f"B2 Fotos mit Fuss am Rasterrand ohne Sichtbarkeit: {am_rand}/{len(blk['synthese'])} (vorher 16/31)")
    seh = sum(1 for s in blk["synthese"].values() if "fuss_r" not in s.get("unsichtbar", []))
    ok(p["fuss"]["n"] <= seh, f"B3 Fussradius-Mehrheit nur aus Fotos, die ihn sehen: n {p['fuss']['n']} <= {seh} sehend von {len(blk['synthese'])}")
    zf, zb = p["fuss"]["z"], p["bauch"]["z"]
    u, m = band_fehler(R, A, beob, blk, zf + 0.2, zb)
    ok(m <= R["vorher"]["median_abs_m"] + 0.001, f"B4 mittlerer |Modell-Foto| ganze Laterne {m:.4f} m <= vorher {R['vorher']['median_abs_m']} + 1 mm (Unterteil {u:+.3f}, vorher {R['vorher']['unterhaube_m']:+.3f})")
    ok(any("Fuss -> Bauch" in a for a in blk["annahmen"]), "B5 Form des Unterteils als ANNAHME/Messung im Beleg benannt")


def r_halb(P):
    zf, rf = P["fuss"]; zb, rb = P["bauch"]; zs, rs = DP.haube_profil(P, dz=0.01); zm = (zf + zb) / 2
    return float(np.interp(zm, zs, rs)), zm


def test_generalisierung():
    """Baustein mit offenem p-Raster (im Lauf fest p 2, siehe drehprofil_punkte.FORM_U): erkennt verschiedene Unterteile, statt sie in die Viertelellipse zu zwingen."""
    alt = T0.WAHR; fu = DP.FORM_U; DP.FORM_U = (0.7, 1.0, 1.3, 1.6, 2.0, 2.5, 3.0)
    try: _generalisierung(alt)
    finally: DP.FORM_U = fu


def _generalisierung(alt):
    for p_, soll_alt_falsch in ((0.7, True), (1.0, False), (3.0, False), (2.0, False)):
        T0.WAHR = dict(alt, form_u=p_)
        try:
            blk = DP.punkte_laterne(T0.satz(), T0.A, z_pfosten_oben=T0.WAHR["z_rahmen"], r_pfosten_silh=0.75, n_krempe=4, phase_krempe=3.0)
        finally:
            wahr = dict(T0.WAHR); T0.WAHR = alt
        if not blk["gueltig"]: ok(False, f"C p {p_}: Block ungueltig ({blk.get('grund')})"); continue
        P = DP.punkte_als_P(blk); rw, zm = r_halb(dict(wahr)); rg, _ = r_halb(P)
        ra, _ = r_halb(dict(P, form_u=2.0, fuss=(P["fuss"][0], 0.2 * P["bauch"][1])))      # alter Stand: Viertelellipse, Fuss am Rasterrand
        tol = 0.08
        ok(abs(rg - rw) <= tol, f"{'D' if p_ == 2.0 else 'C'} Unterteil p {p_}: r(z {zm:.2f}) gemessen {rg:.3f} wahr {rw:.3f} (alt {ra:.3f}), p gemessen {P['form_u']}")
        if soll_alt_falsch: ok(abs(ra - rw) > tol, f"C p {p_}: alter Stand haette verfehlt (|{ra:.3f} - {rw:.3f}| > {tol})")


def test_alter_block():
    blk = dict(punkte=dict(krempe=dict(z=48.3, r=1.2), fuss=dict(z=48.37, r=0.8), bauch=dict(z=49.4, r=1.25), hals=dict(z=51.3, r=0.12), form=dict(a=2.0, b=1.5),
                           knauf=dict(z=51.6, r=0.18), spitze=dict(z=52.8)), z_rahmen=47.9, querschnitt_krempe=dict(n=4, phase=0.0), querschnitt_haube=dict(art="rund"))
    z, r = DP.laterne_profil(blk)
    t = (z[1] - z[0]) / (49.4 - 48.37); soll = 0.8 + (1.25 - 0.8) * math.sqrt(1 - (1 - t) ** 2)
    ok(abs(r[1] - soll) < 1e-9, f"D2 alter Block ohne 'u' -> Viertelellipse wie bisher ({r[1]:.4f} = {soll:.4f})")


def test_quelltext():
    for f in (DP.wahl, DP.unterteil, DP.synthese_foto):
        src = re.sub(r"#.*", "", inspect.getsource(f)); src = re.sub(r'"""[\s\S]*?"""', "", src)
        lit = re.findall(r"(?<![\w.])[45]\d\.\d+", src)
        ok(not lit, f"E {f.__name__}: keine Bauwerks-Hoehen im Code ({lit})")


if __name__ == "__main__":
    for t in (test_wahl, test_echte_eingaben, test_generalisierung, test_alter_block, test_quelltext):
        print(t.__name__)
        try: t()
        except Exception as e: ok(False, f"{t.__name__}: {type(e).__name__}: {e}")      # alter Stand (ohne wahl/form_u) = ROT, kein Absturz der Suite
    print(f"\n{len(F)} Fehler" + (": " + "; ".join(F) if F else ""))
    sys.exit(1 if F else 0)
