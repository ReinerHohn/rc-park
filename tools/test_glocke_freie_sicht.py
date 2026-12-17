#!/usr/bin/env python3
"""test_glocke_freie_sicht.py - P1-L 17.12.2026: "Glocke - sind die Fotos wirklich uneinig?" (Bau-Tor 4 besser / 12 schlechter, kurz_20261217_031419).
Ursache (gemessen, /media/oem/rcdaten/tmp/p1l_teller_glocke_1217): laterne_aus_fotos.glocke_zeilen nahm 'dunkel an der Achse zwischen den Pfosten' als Innenkoerper.
Von steil unten (Hoehenwinkel 40-50 Grad, die scharfen Nahfotos) liegt HINTER der Achse aber die Krempen-UNTERSICHT der fernen Seite: sie erscheint in der Achsenebene
bis R tan(e) ~ 1,4 m unter der Kante (z 48,36 -> ~46,9) als dunkle Raute, die nach unten spitz zulaeuft -> 'Glocke' z 46,88..47,73, breiter nach oben.
Fotos, die die Achse frei vor Himmel sehen, zeigen dort Himmel -> Bau-Tor 'uneinig'. Messmodell-Fehler, keine Uneinigkeit der Fotos.
KLASSE: Innenkoerper-/Zusatzteil-Messung ohne Sichtbarkeitspruefung gegen das gebaute Modell (Hintergrund hinter der Messstelle nicht modelliert; wie MM72 Kamerawahl
ohne Sicht, aber je Pixel). Fix: laterne_aus_fotos.freie_sicht - Sehstrahl Kamera -> Achsenebene gegen die gebaute Laterne OHNE das gesuchte Teil; nur Pixel, deren
Strahl das Modell nirgends trifft (Hintergrund laut Modell Himmel), zaehlen fuer Messung und Bau-Tor.
Test: echte Laternengeometrie (testdaten/p_w_laterne_1217.json), synthetische Kameras, 'Foto' = Strahltreffer gegen die Laterne (mit/ohne Glocke).
Rot auf dem Stand vor dem Fix (Phantom-Innenkoerper im steilen Blick, freie_sicht fehlt), gruen danach. Aufruf: tools/py tools/test_glocke_freie_sicht.py"""
import sys, os, json, math
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

FEHLER = []
def ok(c, t): print(("    ok   " if c else "    ROT  ") + t); (None if c else FEHLER.append(t))

LF = json.load(open(os.path.join(H_, "testdaten", "p_w_laterne_1217.json")))
A = np.array(LF["achse"], float); ZK = 48.36; D_MIN = 0.0696


def netz(glocke=None):
    import bauteile as BT, trimesh
    lp, _ = BT.laterne_aus_block(dict(LF, glocke=None)); k, _ = BT.laterne(**dict(lp, z_fuss=46.26)); m_ = k.to_mesh()
    m = trimesh.Trimesh(m_.vert_properties[:, :3], m_.tri_verts)
    if glocke:                                                   # Innenkoerper als Zylinder (r, z0, z1) auf der Achse
        g = trimesh.creation.cylinder(radius=glocke[0], height=glocke[2] - glocke[1], sections=48); g.apply_translation([A[0], A[1], 0.5 * (glocke[1] + glocke[2])])
        m = trimesh.util.concatenate([m, g])
    return m, lp


def kamera(az_grad, el_grad, d=14.0):
    az = math.radians(az_grad); C = np.array([A[0] + d * math.cos(az), A[1] + d * math.sin(az), ZK - d * math.tan(math.radians(el_grad))])
    q = np.array([math.sin(az), -math.cos(az)]); return C, q


def foto(m, C, q, zs, xs):
    """'Foto' der Achsenebene: 1 = Sehstrahl trifft die Laterne (dunkel), 0 = Himmel."""
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    r = RayMeshIntersector(m); X = np.array([[A[0] + x * q[0], A[1] + x * q[1], z] for z in zs for x in xs]); d = X - C
    return r.intersects_any(np.repeat(C[None], len(X), 0), d).reshape(len(zs), len(xs)).astype(float)


def pfosten_x(lp, C):
    import laterne_aus_fotos as LA
    az = math.degrees(math.atan2(C[1] - A[1], C[0] - A[0])); return LA.ecken_x(lp["n"], lp["phase_grad"], az, lp["r_pfosten"])[0]


def test_steil_kein_phantom():
    import laterne_aus_fotos as LA
    m, lp = netz(); xs = np.round(np.arange(-1.6, 1.6, 0.01), 3); zs = np.round(np.arange(46.6, 48.25, 0.05), 2)
    for az, el in ((47.0, 48.0), (12.0, 45.0), (-133.0, 43.0)):
        C, q = kamera(az, el); S = foto(m, C, q, zs, xs); px = pfosten_x(lp, C)
        alt = LA.glocke_zeilen(S, xs, 0.0, px, lp["b_pfosten"] / 2)
        n_alt = sum(1 for h in alt if h is not None and h >= D_MIN / 2)
        if not hasattr(LA, "freie_sicht"): ok(False, f"S0 az {az:g} el {el:g}: laterne_aus_fotos.freie_sicht fehlt (Messung ohne Sicht gegen das Modell; alt {n_alt} Phantom-Zeilen)"); continue
        frei = LA.freie_sicht(C, A, q, zs, xs, LA.strahl_netz(m))
        neu = LA.glocke_zeilen(S, xs, 0.0, px, lp["b_pfosten"] / 2, maske_zeilen=~frei)
        n_neu = sum(1 for h in neu if h is not None and h >= D_MIN / 2)
        print(f"      az {az:g} el {el:g}: alt {n_alt} Zeilen 'Innenkoerper' (ohne Glocke im Modell), neu {n_neu}")
        ok(n_neu == 0, f"S1 az {az:g} el {el:g}: ohne Glocke kein Innenkoerper aus der Krempen-Untersicht dahinter (neu {n_neu} Zeilen, alt {n_alt})")


def test_flach_glocke_gemessen():
    import laterne_aus_fotos as LA
    if not hasattr(LA, "freie_sicht"): ok(False, "G0 freie_sicht fehlt"); return
    g = (0.22, 47.10, 47.60); m, lp = netz(glocke=g); m0, _ = netz(); xs = np.round(np.arange(-1.6, 1.6, 0.01), 3); zs = np.round(np.arange(46.6, 48.25, 0.05), 2)
    for az, el in ((47.0, 26.0), (-43.0, 32.0)):
        C, q = kamera(az, el, d=20.0); S = foto(m, C, q, zs, xs); px = pfosten_x(lp, C)
        frei = LA.freie_sicht(C, A, q, zs, xs, LA.strahl_netz(m0))
        H = LA.glocke_zeilen(S, xs, 0.0, px, lp["b_pfosten"] / 2, maske_zeilen=~frei)
        drin = [h for z, h in zip(zs, H) if g[1] + 0.06 <= z <= g[2] - 0.06 and h is not None]
        ok(len(drin) >= 4 and all(abs(h - g[0]) <= 0.05 for h in drin), f"G1 az {az:g} el {el:g}: Glocke r {g[0]} in {len(drin)} Zeilen gemessen {[round(h, 2) for h in drin][:6]}")
        aus = [h for z, h in zip(zs, H) if (z < g[1] - 0.1 or z > g[2] + 0.1) and h is not None and h >= D_MIN / 2]
        ok(not aus, f"G2 az {az:g} el {el:g}: ausserhalb der Glocke kein Innenkoerper ({len(aus)} Zeilen)")
        # Bau-Tor gepaart mit Sichtmaske: Glocke im Foto -> besser; ohne Glocke im Foto -> nicht besser
        rz = [g[0] if g[1] <= z <= g[2] else None for z in zs]
        o, mi = LA.glocke_paar_foto(S, xs, 0.0, px, lp["b_pfosten"] / 2, rz, maske_zeilen=~frei)
        S0 = foto(m0, C, q, zs, xs); o0, mi0 = LA.glocke_paar_foto(S0, xs, 0.0, px, lp["b_pfosten"] / 2, rz, maske_zeilen=~frei)
        ok(mi - o >= 0.05 and mi0 - o0 <= -0.05, f"G3 az {az:g} el {el:g}: gepaart mit Glocke {mi - o:+.2f} (besser), ohne Glocke {mi0 - o0:+.2f} (schlechter)")


def test_kamerawahl_nach_sicht():
    """MM72: Zusatzfotos fuer den Innenkoerper nach freier Sicht durch das Pfostenfeld (nicht nach px/m): steile Nahblicke (Krempe dahinter) raus, flache Fernblicke
    zwischen den Pfosten rein. Kamera als dict wie flaeche_ortho (rvec, t, f_px, cx, cy)."""
    import laterne_aus_fotos as LA, cv2
    if not hasattr(LA, "glocke_fotos_waehlen"): ok(False, "W0 laterne_aus_fotos.glocke_fotos_waehlen fehlt (Kamerawahl fuer den Innenkoerper ohne Sicht)"); return
    import flaeche_ortho as FO
    m, lp = netz(); zg = np.round(np.arange(46.45, 48.36, 0.05), 2)
    def kam(az, el, d):
        C, q = kamera(az, el, d); Z = np.array([A[0], A[1], 47.3]) - C; Z /= np.linalg.norm(Z); X = np.cross(Z, [0, 0, 1.0]); X /= np.linalg.norm(X); Y = np.cross(Z, X)
        R = np.array([X, Y, Z]); rv = cv2.Rodrigues(R)[0].ravel(); return dict(rvec=rv.tolist(), t=(-R @ C).tolist(), f_px=3000.0, cx=2000.0, cy=1500.0)
    kand = [(200.0, 47.0, "steil_nah", kam(47.0, 48.0, 13.0), "-", 1.0), (90.0, 47.0, "flach_fern", kam(47.0, 22.0, 40.0), "-", 1.0),
            (120.0, 2.0, "flach_pfosten_vorn", kam(2.0 + 45.0 - 45.0, 22.0, 40.0), "-", 1.0)]
    aus, Z = LA.glocke_fotos_waehlen(kand, A, zg, LA.strahl_netz(m), FO)
    nrs = [k[2] for k in aus]; print(f"      gewaehlt {nrs}, Zaehler {Z}")
    ok(nrs[:1] == ["flach_fern"], f"W1 flacher Fernblick zwischen den Pfosten zuerst (meiste freie Zeilen), vor dem steilen Nahblick mit mehr px/m ({nrs})")
    ok("flach_pfosten_vorn" not in nrs, f"W3 Pfosten vor der Achse -> kein freier Blick, nicht gewaehlt ({nrs})")
    ok(Z["zugelassen"] == 3 and Z["frei"] == len(nrs), f"W2 Trichter im Zaehler (zugelassen {Z['zugelassen']}, frei {Z['frei']}, gewaehlt {Z['gewaehlt']})")


if __name__ == "__main__":
    for f in (test_steil_kein_phantom, test_flach_glocke_gemessen, test_kamerawahl_nach_sicht):
        print(f.__name__)
        try: f()
        except Exception as ex: ok(False, f"{f.__name__}: {type(ex).__name__} {ex}")
    print(f"{len(FEHLER)} Fehler" + (": " + "; ".join(FEHLER[:4]) if FEHLER else ""))
    sys.exit(1 if FEHLER else 0)
