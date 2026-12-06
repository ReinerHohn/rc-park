#!/usr/bin/env python3
"""test_drehprofil_punkte.py - DREHPROFIL ALS PUNKTE (V3-Rezept) fuer Laterne/Haube: tools/drehprofil_punkte.py + bauteile.laterne_aus_block (29.11.2026). Ohne Dateien, < 10 s.

Anlass (Auftrag 29.11. 17:30, Plan PLAN_HANDMODELL_IN_KETTE.md UMSETZUNG): die Kette mass die Laternenhaube als Sehstrahl-Huelle (k-kleinster Wert) bzw. Median der
Halbbreiten - aus Fotos von schraeg unten (Hoehenwinkel 30-54 Grad am Schwabentor) verschmiert die Ellipse jedes Rings bis r*tan(e) ueber seine Hoehe: Bauch-Plateau,
Hals zu hoch/zu duenn (Stand 032940: Krempe z 49,76, Taille r 0,05). Das V3-Rezept: wenige PROFILPUNKTE (Krempe, Bauch, Hals, Knauf, Spitze) je Foto, Mehrheit/MAD.
Gepruefte Faelle (synthetische Silhouetten mit echter Abbildung drehkoerper_aus_fotos.ebene_abbilden, Fotos von 45 Grad unten + ein flaches):
 1. Direkte Punkte (Maxima/Spitze) und Synthese-Punkte (Hals, Form) treffen das wahre Profil (Bauch z +-0,1, r +-0,06; Hals z +-0,2; Spitze +-0,1).
 2. Mehrheit/MAD wirft ein Foto mit falscher Kamera (Hoehe +1,5 m) und eines mit Fremdkoerper (doppelt so breit) hinaus, statt zu mitteln.
 3. Querschnitt der Haube: rund, wenn die Bauchbreiten richtungsunabhaengig sind; Krempe 4-Eck (Breite haengt vom Blickwinkel ab).
 4. bauteile.laterne_aus_block nimmt den Block 'profil_punkte' (gueltig) vor der Huelle; die gebaute Haube hat bei der Bauchhoehe den gemessenen Radius.
 5. Zu wenige Fotos (< 3) oder nur eine Richtung -> Block ungueltig mit Grund (kein Bau aus einem Foto).
"""
import sys, os, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

WAHR = dict(z_rahmen=47.96, krempe=(48.30, 1.20), n_krempe=4, phase_krempe=3.0, fuss=(48.40, 0.85), bauch=(49.40, 1.25), hals=(51.30, 0.12),
            form=(2.0, 1.5), knauf=(51.62, 0.18), spitze=52.80)
A = np.array([-2.2, 15.3])


def wahres_beob(az, el, dist=40.0, dz=0.0, breit=1.0, rausch=0.01, seed=0):
    """Silhouette (Ebene durch die Achse) eines Fotos aus Richtung az mit Hoehenwinkel el auf den wahren Koerper (Krempe 4-Eck, Rest rund)."""
    import drehprofil_punkte as DP
    from drehkoerper_aus_fotos import querschnitt_einheit
    rng = np.random.default_rng(seed)
    C = np.array([A[0] + dist * math.cos(math.radians(az)), A[1] + dist * math.sin(math.radians(az)), 49.5 - dist * math.tan(math.radians(el))])
    zg = np.round(np.arange(46.3, 53.6, 0.05), 3)
    B = dict(C=C.tolist(), az=az, A0=A, zg=zg, l=np.full(len(zg), np.nan), r=np.full(len(zg), np.nan), nr=f"f{az:.0f}_{el:.0f}", el=el)
    teile = DP.laterne_teile(WAHR, r_pfosten_silh=0.75)
    l = np.full(len(zg), np.inf); r = np.full(len(zg), -np.inf)
    for zs, rs, n, ph in teile:
        lp, rp = DP.vorhersage(B, A, zs, rs, querschnitt_einheit(n, ph))
        l = np.fmin(l, np.where(np.isfinite(lp), lp, np.inf)); r = np.fmax(r, np.where(np.isfinite(rp), rp, -np.inf))
    ok = np.isfinite(l) & np.isfinite(r)
    w = np.where(ok, (r - l) / 2 * breit + rng.normal(0, rausch, len(zg)), np.nan)
    B["l"], B["r"] = -w, w; B["zg"] = zg + dz
    return B


def satz(extra=()):
    fotos = [wahres_beob(az, 45.0, dz=d, seed=i) for i, (az, d) in enumerate([(-14, 0.1), (-8, -0.15), (168, 0.05), (176, -0.1), (-116, 0.0), (-94, 0.12), (60, -0.05), (120, 0.08)])]
    fotos.append(wahres_beob(-110, 12.0, seed=9))
    return fotos + list(extra)


def test_punkte_treffen():
    import drehprofil_punkte as DP
    P = DP.punkte_laterne(satz(), A, z_pfosten_oben=WAHR["z_rahmen"], r_pfosten_silh=0.75, n_krempe=4, phase_krempe=3.0)
    assert P["gueltig"], P.get("grund")
    p = P["punkte"]
    assert abs(p["bauch"]["z"] - 49.40) <= 0.1 and abs(p["bauch"]["r"] - 1.25) <= 0.06, p["bauch"]
    assert abs(p["knauf"]["z"] - 51.62) <= 0.12 and abs(p["spitze"]["z"] - 52.80) <= 0.12, (p["knauf"], p["spitze"])
    assert abs(p["hals"]["z"] - 51.30) <= 0.2 and p["hals"]["r"] <= 0.2, p["hals"]
    assert abs(p["krempe"]["r"] - 1.20) <= 0.08, p["krempe"]
    for k in ("bauch", "knauf", "spitze", "hals"): assert p[k]["n"] >= 3 and "mad" in p[k], (k, p[k])


def test_mehrheit_wirft_ausreisser():
    import drehprofil_punkte as DP
    schlecht = [wahres_beob(30, 45.0, dz=1.5, seed=11), wahres_beob(-60, 45.0, breit=2.0, seed=12)]
    P = DP.punkte_laterne(satz(schlecht), A, z_pfosten_oben=WAHR["z_rahmen"], r_pfosten_silh=0.75, n_krempe=4, phase_krempe=3.0)
    assert P["gueltig"], P.get("grund")
    weg = set(P["punkte"]["bauch"]["weg"]) | set(P.get("fotos_weg", {}))
    assert "f30_45" in weg and "f-60_45" in weg, weg
    assert abs(P["punkte"]["bauch"]["r"] - 1.25) <= 0.06 and abs(P["punkte"]["bauch"]["z"] - 49.40) <= 0.1, P["punkte"]["bauch"]


def test_mehrheit_mad():
    import drehprofil_punkte as DP
    m = DP.mehrheit({"a": 1.0, "b": 1.02, "c": 0.99, "d": 1.01, "e": 2.0}, tol_min=0.05)
    assert abs(m["wert"] - 1.005) < 0.02 and m["weg"] == ["e"] and m["n"] == 4, m
    assert DP.mehrheit({"a": 1.0, "b": 1.1}, tol_min=0.05)["wert"] is None       # < 3 Fotos: kein Mass


def test_querschnitt():
    import drehprofil_punkte as DP
    az = [-14, -8, 168, 176, -116, -94, 60, 120]
    rund = {f"f{a}": (a, 1.25 + 0.01 * ((i % 3) - 1)) for i, a in enumerate(az)}
    q = DP.querschnitt_aus_breiten(rund)
    assert q["art"] == "rund", q
    from drehkoerper_aus_fotos import querschnitt_einheit
    eck = {f"f{a}": (a, 1.2 * DP.silh_faktor(4, 3.0, a)) for a in az}
    q4 = DP.querschnitt_aus_breiten(eck, n_kand=(4,), phase_fest=3.0)
    assert q4["art"] == "n-eck" and q4["n"] == 4 and abs(q4["R"] - 1.2) < 0.02, q4


def test_zu_wenig_fotos():
    import drehprofil_punkte as DP
    P = DP.punkte_laterne(satz()[:2], A, z_pfosten_oben=WAHR["z_rahmen"], r_pfosten_silh=0.75, n_krempe=4, phase_krempe=3.0)
    assert not P["gueltig"] and P.get("grund"), P
    eine = [wahres_beob(-14 + k, 45.0, seed=20 + k) for k in range(4)]                 # alle aus einem Sektor
    P2 = DP.punkte_laterne(eine, A, z_pfosten_oben=WAHR["z_rahmen"], r_pfosten_silh=0.75, n_krempe=4, phase_krempe=3.0)
    assert not P2["gueltig"] and "Richtung" in (P2.get("grund") or ""), P2


def test_bauteil_nimmt_punkte():
    import drehprofil_punkte as DP, bauteile as BT
    P = DP.punkte_laterne(satz(), A, z_pfosten_oben=WAHR["z_rahmen"], r_pfosten_silh=0.75, n_krempe=4, phase_krempe=3.0)
    LF = dict(gueltig=True, achse=A.tolist(), z_fuss=46.3, profil=[[47.0, 0.75, 9], [48.0, 0.8, 9], [49.0, 1.0, 9]],
              zonen=dict(z_pfosten_unten=46.8, z_pfosten_oben=47.96, z_krempe=49.76, r_krempe=1.2, z_taille=50.76, r_taille=0.05, z_bauch=50.9, r_bauch=0.06, z_hals=51.6, r_hals=0.02,
                         z_knauf=51.86, r_knauf=0.08),
              pfosten=dict(n=4, phase=3.0, R=0.67, breite=0.17, silh_faktor=0.987), haube=dict(n=5, eindeutig=False), profil_punkte=P)
    lp, hq = BT.laterne_aus_block(LF, {"spitze_z": 53.2})
    assert "Profilpunkte" in hq, hq
    assert abs(lp["krempe"]["z_kante"] - P["punkte"]["krempe"]["z"]) < 1e-6
    assert lp["n_haube"] >= 32, lp["n_haube"]
    assert abs(lp["nadel"][0] - P["punkte"]["spitze"]["z"]) < 1e-6
    k, hin = BT.laterne(**lp)
    zb = P["punkte"]["bauch"]["z"]; s = k.slice(zb).bounds()
    r_ = (s[2] - s[0]) / 2
    assert abs(r_ - P["punkte"]["bauch"]["r"]) < 0.05, (r_, P["punkte"]["bauch"])
    LF2 = dict(LF, profil_punkte=dict(P, gueltig=False))
    r2 = BT.laterne_aus_block(LF2, {"spitze_z": 53.2})                               # ungueltige Punkte -> alter Weg (hier: zu wenig Huellenprofil -> None)
    assert r2 is None or "Profilpunkte" not in r2[1], r2


def _knauf_flach_beob(az, el, wahr, c, dist=40.0, dz=0.0, rausch=0.01, seed=0):
    """Wie wahres_beob, aber Knauf als ABGEPLATTETES Drehellipsoid (waagrecht r, senkrecht c) - Profil HIER im Test gebaut (unabhaengig vom Pruefling).
    Silhouette fein (5 mm) abgebildet und an den 5-cm-Zeilen PUNKTWEISE abgetastet wie eine Fotozeile (1-2 cm Pixel), nicht als Bandmaximum."""
    import drehprofil_punkte as DP
    from drehkoerper_aus_fotos import querschnitt_einheit
    rng = np.random.default_rng(seed)
    C = np.array([A[0] + dist * math.cos(math.radians(az)), A[1] + dist * math.sin(math.radians(az)), 49.5 - dist * math.tan(math.radians(el))])
    zg = np.round(np.arange(46.3, 53.6, 0.05), 3); zf = np.round(np.arange(46.3, 53.6, 0.005), 4)
    B = dict(C=C.tolist(), az=az, A0=A, zg=zf, l=np.full(len(zf), np.nan), r=np.full(len(zf), np.nan), nr=f"k{az:.0f}_{el:.0f}", el=el)
    ohne = dict(wahr, knauf=None, spitze=None); teile = DP.laterne_teile(ohne, r_pfosten_silh=0.75)
    zn, rn = wahr["knauf"]; zh, rh = wahr["hals"]
    zk = [zh + 1e-3, zn - c] + list(np.linspace(zn - c, zn + c, 41)[1:]) + [zn + c + 1e-3, wahr["spitze"]]
    rk = [rh, 0.6 * rn] + [rn * math.sqrt(max(0.0, 1 - ((z - zn) / c) ** 2)) for z in np.linspace(zn - c, zn + c, 41)[1:]] + [0.03, 0.01]
    teile.append((np.array(zk), np.array(rk), None, 0.0))
    l = np.full(len(zf), np.inf); r = np.full(len(zf), -np.inf)
    for zs, rs, n, ph in teile:
        lp, rp = DP.vorhersage(B, A, zs, rs, querschnitt_einheit(n, ph))
        l = np.fmin(l, np.where(np.isfinite(lp), lp, np.inf)); r = np.fmax(r, np.where(np.isfinite(rp), rp, -np.inf))
    ix = np.searchsorted(zf, zg - 1e-6); l, r = l[ix], r[ix]                       # Fotozeile = Punkt, nicht Band
    ok = np.isfinite(l) & np.isfinite(r); w = np.where(ok, (r - l) / 2 + rng.normal(0, rausch, len(zg)), np.nan)
    B["l"], B["r"] = -w, w; B["zg"] = zg + dz
    return B


def test_knauf_abgeplattet():
    """AF-SPITZE (06.12.2026, Abweichungsfinder main1206d #1 West zuviel_umriss z 52,2, 28 Fotos): der Knauf des Schwabentors ist eine flache LINSE
    (Breite ~0,5 m, Hoehe ~0,25 m; commons_orig2__052/033/087, IMG_20261123_154847), die Kette baute eine KUGEL mit dem gemessenen Breitenradius -> Modell
    ragt ober- und unterhalb der Linse in den Himmel (Hals, Nadelfuss). Ursache-Klasse: Formklasse eines kleinen Drehteils fest angenommen (Kugel), nur die
    Breite gemessen. Erwartet: senkrechte Halbachse c je Foto aus der Halbwertshoehe flacher Blicke (<= 30 Grad, Perspektive r sin e herausgerechnet),
    Mehrheit/MAD; Bau als Drehellipsoid. Ohne flache Fotos bleibt es bei der Kugel mit ANNAHME (nie erfinden)."""
    import drehprofil_punkte as DP, bauteile as BT
    W = dict(WAHR, knauf=(51.75, 0.24)); c_wahr = 0.11
    fotos = [_knauf_flach_beob(az, el, W, c_wahr, dz=d, seed=i) for i, (az, el, d) in enumerate(
        [(-14, 40, 0.1), (-8, 45, -0.15), (168, 35, 0.05), (176, 45, -0.1), (-116, 30, 0.0), (-94, 50, 0.12), (60, 40, -0.05), (120, 45, 0.08), (-110, 12, 0.0),
         (-100, 14, 0.05), (150, 18, -0.08)])]
    P = DP.punkte_laterne(fotos, A, z_pfosten_oben=W["z_rahmen"], r_pfosten_silh=0.75, n_krempe=4, phase_krempe=3.0)
    assert P["gueltig"], P.get("grund")
    kn = P["punkte"]["knauf"]
    assert abs(kn["z"] - 51.75) <= 0.12 and abs(kn["r"] - 0.24) <= 0.05, kn
    assert kn.get("c") is not None and abs(kn["c"] - c_wahr) <= 0.05 and kn.get("n_c", 0) >= 3, kn
    # Kugel bleibt Kugel (keine Abplattung erfunden): WAHR hat einen kugeligen Knauf r 0,18, drei flache Blicke dazu
    flach = [wahres_beob(az, el, seed=30 + i) for i, (az, el) in enumerate([(-100, 14), (150, 18), (30, 25)])]
    P2 = DP.punkte_laterne(satz(flach), A, z_pfosten_oben=WAHR["z_rahmen"], r_pfosten_silh=0.75, n_krempe=4, phase_krempe=3.0)
    k2 = P2["punkte"]["knauf"]; assert k2.get("c") is not None and abs(k2["c"] - 0.18) <= 0.05, k2
    # nur steile Fotos (wie satz(): 45 Grad + ein 12-Grad-Foto) -> keine Hoehe, Kugel als ANNAHME
    P3 = DP.punkte_laterne(satz(), A, z_pfosten_oben=WAHR["z_rahmen"], r_pfosten_silh=0.75, n_krempe=4, phase_krempe=3.0)
    k3 = P3["punkte"]["knauf"]; assert k3.get("c") is None and "ANNAHME" in (k3.get("c_grund") or ""), k3
    # Bau: Drehellipsoid - ueber z + 1,6 c nur noch die Nadel (Druckmindestmass), unter der Linse nur der Hals
    LF = dict(gueltig=True, achse=A.tolist(), z_fuss=46.3, profil=[[47.0, 0.75, 9]], zonen=dict(z_pfosten_unten=46.8, z_pfosten_oben=47.96),
              pfosten=dict(n=4, phase=3.0, R=0.67, breite=0.17, silh_faktor=0.987), haube=dict(n=5, eindeutig=False), profil_punkte=P)
    lp, hq = BT.laterne_aus_block(LF, {"spitze_z": 53.2})
    assert len(lp["knauf"]) == 3 and abs(lp["knauf"][2] - kn["c"]) < 1e-6, lp["knauf"]
    k, _ = BT.laterne(**lp)
    zk_, rk_, ck_ = lp["knauf"]
    b = k.slice(zk_).bounds(); assert abs((b[2] - b[0]) / 2 - rk_) < 0.03, (b, rk_)
    for z in (zk_ + 1.6 * ck_, zk_ - 1.6 * ck_):
        b = k.slice(z).bounds(); assert (b[2] - b[0]) / 2 <= 0.6 * rk_, (z, b, lp["knauf"])


if __name__ == "__main__":
    fe = 0
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            try: f(); print("OK  ", n)
            except Exception as e: fe += 1; print("FEHL", n, type(e).__name__, str(e)[:300])
    print(f"{fe} Fehler"); sys.exit(1 if fe else 0)
