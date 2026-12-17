#!/usr/bin/env python3
"""test_laterne_krempe_glocke_facetten.py - P-W 17.12.2026 (eigene Sichtpruefung 3D-Seite k224400/k004231 gegen Fotos 114655/033/087):
(a) Teller/Krempe unter der Zwiebel falsch herum (Trichter: Schuerze vom Rahmen schraeg hinauf zur Kante, nie gemessen),
(b) Glocke zwischen den Pfosten fehlt (Innenkoerper war keine Messgroesse, Befund WER164),
(c) Zwiebel facettiert (Profil 12 Stuetzpunkte, Sehne am Fuss bis 0,17 m neben der Kurve; Stufigkeits-Tor 'glatte Kruemmung nie stufig'),
(d) Finder/Abdeckung: Sammelelement 'Laterne ... z 46.01..47.91, Krempe z 48.41 ... Nadel bis z 52.81' bekam nur die Pfostenzone.
Echte Eingabe: tools/testdaten/p_w_laterne_1217.json (laterne_foto aus kurz_20261217_004231, gekuerzt). Rot auf dem Stand vor P-W, gruen danach.
Aufruf: tools/py tools/test_laterne_krempe_glocke_facetten.py   (rc 0 = gruen)"""
import sys, os, json, math
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import drehprofil_punkte as DP, bauteile as BT, endmodell_tor as ET

FEHLER = []
def ok(c, t): print(("    ok   " if c else "    ROT  ") + t); (None if c else FEHLER.append(t))

LF = json.load(open(os.path.join(H_, "testdaten", "p_w_laterne_1217.json"))); A = LF["achse"]


def koerper(lp):
    import trimesh
    k, hin = BT.laterne(**lp); m = k.to_mesh(); return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts), hin


def r_schnitt(m, z):
    s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: return None, None
    P = np.asarray(s.vertices)[:, :2]; d = np.hypot(P[:, 0] - A[0], P[:, 1] - A[1]); return float(d.min()), float(d.max())


def test_facetten():
    """(c) Profil dicht genug: jede Sehne <= PROFIL_PFEIL neben der gemessenen Kurve; Stufigkeits-Tor meldet die alte 12-Punkt-Zwiebel als FACETTIERT, die neue nicht."""
    blk = LF["profil_punkte"]; z, r = DP.laterne_profil(blk); P = DP.punkte_als_P(blk)
    zf_, rf_ = DP.haube_profil(P, dz=0.002)                                      # feine Kurve (Fuss .. Hals + Knauf)
    sel = zf_ <= z[-1] + 1e-9; zf_, rf_ = zf_[sel], rf_[sel]
    pf = float(getattr(DP, "PROFIL_PFEIL", 0.0035))
    Q = np.c_[zf_, rf_]; p0 = np.c_[z[:-1], r[:-1]]; d = np.c_[z[1:], r[1:]] - p0                   # senkrechter Abstand Kurvenpunkt -> Polygon
    t = np.clip(((Q[:, None, :] - p0[None]) * d[None]).sum(2) / np.maximum((d * d).sum(1), 1e-12)[None], 0, 1)
    ab = float(np.max(np.min(np.linalg.norm(Q[:, None, :] - (p0[None] + t[..., None] * d[None]), axis=2), axis=1)))
    ok(ab <= pf + 1e-3, f"C1 Profil {len(z)} Punkte: groesster Abstand Kurve-Polygon {1000 * ab:.1f} mm <= Pfeil {1000 * pf:.1f} mm (+1 mm Abtastung)")
    import stufigkeit_tor as ST
    if not hasattr(ST, "FACETTE_MAX"): ok(False, "C2 Stufigkeits-Tor hat kein Facetten-Mass"); return
    lp, _ = BT.laterne_aus_block(LF)
    zf, rf = P["fuss"]; zb, rb = P["bauch"]; zh, rh = P["hals"]; a, b = P["form"]      # alter Stand: 12 Punkte (n_fuss 4, n_schweif 7)
    alt = [(zf + t * (zb - zf), rf + (rb - rf) * DP.unterteil(t, 2.0)) for t in np.linspace(0, 1, 5)[:-1]] + \
          [(zb + t * (zh - zb), rh + (rb - rh) * max(0.0, 1 - t ** a) ** b) for t in np.linspace(0, 1, 8)]
    for nm, hb in (("alt 12 Punkte", alt), ("neu", lp["haube"])):
        m, _ = koerper(dict(lp, haube=hb, z_fuss=46.26)); M_ = ST.messen(m, 0.0151); U = ST.urteil({}, {"laterne": M_})["zonen"]["laterne"]
        soll = nm.startswith("alt")
        ok(bool((U.get("facetten") or {}).get("facettiert")) == soll, f"C2 {nm}: FACETTIERT {U.get('facetten')} (soll {soll})")


def test_krempe_flach():
    """(a) 17.12.2026 Bau-Tor-Runde (tools/test_laterne_bautor.py): flache Platte nur mit Beleg (krempe form 'flach'); Standard = Vorlauf-Form (Bestenliste: flach ROT).
    Mit form 'flach': keine Trichter-Schuerze unter der Kante. Silhouetten-Modell der Messung: Krempe beginnt an der Kante."""
    lp, _ = BT.laterne_aus_block(LF); lpf = dict(lp, krempe=dict(lp["krempe"], form="flach")); m, _ = koerper(dict(lpf, z_fuss=46.26)); zk = lp["krempe"]["z_kante"]; r_a = lp["r_pfosten"] + lp["b_pfosten"] / 2
    for dz in (0.05, 0.15):
        _, rmax = r_schnitt(m, zk - dz)
        ok(rmax is not None and rmax <= r_a * math.sqrt(2) + 0.02, f"A1 form flach: Schnitt {dz:.2f} m unter der Krempenkante: r max {rmax} <= Rahmen-Ecke {r_a * math.sqrt(2):.3f}")
    # P1-L 17.12.2026: Silhouetten-Modell folgt der GEBAUTEN Form (tools/test_laterne_mess_gleich_bau.py): 'flach' nur mit krempe_form im Block
    T = DP.laterne_teile(dict(DP.punkte_als_P(LF["profil_punkte"]), krempe_form="flach"), r_pfosten_silh=0.75); zs, rs, n, ph = T[1]
    ok(abs(zs[0] - LF["profil_punkte"]["punkte"]["krempe"]["z"]) < 1e-6, f"A2 Silhouetten-Modell krempe_form flach: Krempe beginnt an der Kante (z {zs[0]:.2f}), keine Schuerze vom Rahmen")


def test_glocke():
    """(b) Innenkoerper: Messung je Zeile (synthetisch) und Bau aus dem echten Block (Material auf der Achse zwischen den Pfosten, ein Koerper)."""
    import laterne_aus_fotos as LA
    if not hasattr(LA, "glocke_zeilen"): ok(False, "B1 laterne_aus_fotos misst keinen Innenkoerper (glocke_zeilen fehlt)"); ok(False, "B2 -"); return
    x = np.arange(-1.0, 1.0, 0.01); posts = np.array([-0.65, 0.65]); S = np.zeros((3, len(x)))
    S[0, np.abs(x) <= 0.25] = 1.0; S[0, np.abs(np.abs(x) - 0.65) <= 0.09] = 1.0          # Glocke r 0,25 + 2 Pfosten
    S[1, np.abs(np.abs(x) - 0.65) <= 0.09] = 1.0                                         # nur Pfosten: Himmel an der Achse
    S[2, :] = 1.0                                                                        # Untersicht: alles dunkel -> nicht messbar
    H = LA.glocke_zeilen(S, x, 0.0, posts, 0.09)
    ok(H[0] is not None and abs(H[0] - 0.25) <= 0.02 and H[1] == 0.0 and H[2] is None, f"B1 Zeilen: Glocke {H[0]} (0,25), Himmel {H[1]} (0), Untersicht {H[2]} (None)")
    H2 = LA.glocke_zeilen(S[:1] * 0 + np.where(np.abs(x) <= 0.25, 1.0, 0.0), x, 0.0, np.array([0.0]), 0.09)
    ok(H2[0] is not None and abs(H2[0] - 0.25) <= 0.02, f"B1b Pfosten vor der Achse: Glocke ragt beidseits heraus -> {H2[0]} (0,25)")
    # 17.12.2026 Bau-Tor (tools/test_laterne_bautor.py): gebaut wird die Glocke nur mit bestandenem gepaartem Urteil - hier als bestanden gesetzt, geprueft wird der Bau
    lp, _ = BT.laterne_aus_block(dict(LF, glocke=dict(LF["glocke"], bau_tor=dict(bauen=True)))); m, hin = koerper(dict(lp, z_fuss=46.26)); g = LF["glocke"]; zm = 0.5 * (g["z_unten"] + g["z_oben"])
    innen = bool(m.contains([[A[0], A[1], zm]])[0])
    ok(innen, f"B2 Glocke gebaut: Punkt auf der Achse bei z {zm:.2f} (zwischen den Pfosten) liegt im Koerper ({innen})")
    ok(len(m.split(only_watertight=False)) == 1, "B3 Laterne mit Glocke ist EIN Koerper (Joch bis zum Rahmen, keine Insel)")


def test_finder_zone():
    """(d) Sammelelement: Hoehenbereich ueber alle Teilhoehen; Rundung bleibt beim ersten Bereich."""
    e = dict(element="Laterne aus Fotokanten: 4 Pfosten (b 0.18 m, Umkreis 0.67 m) z 46.01..47.91, Krempe z 48.41 (r 1.30), Haube zwiebel 48-Eck bis Hals z 51.31, "
                     "Knauf (51.96, 0.251), Nadel bis z 52.81")
    ok(ET.element_bereich(e, 52.81) == (46.01, 52.81), f"D1 Laterne-Element -> {ET.element_bereich(e, 52.81)} (soll 46.01..52.81)")
    e2 = dict(element="Band f00 z 3.78-3.84 m, u -5.52..-3.27, Ausladung 0.09 m")
    ok(ET.element_bereich(e2, 52.81) == (3.78, 3.84), f"D2 einfacher Bereich unveraendert -> {ET.element_bereich(e2, 52.81)}")


if __name__ == "__main__":
    for f in (test_facetten, test_krempe_flach, test_glocke, test_finder_zone):
        print(f.__name__)
        try: f()
        except Exception as ex: ok(False, f"{f.__name__}: {type(ex).__name__} {ex}")
    print(f"{len(FEHLER)} Fehler" + (": " + "; ".join(FEHLER[:4]) if FEHLER else ""))
    sys.exit(1 if FEHLER else 0)
