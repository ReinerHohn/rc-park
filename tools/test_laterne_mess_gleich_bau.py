#!/usr/bin/env python3
"""test_laterne_mess_gleich_bau.py - P1-L 17.12.2026: MESSMODELL = BAUMODELL (Klasse, nicht Laterne-Sonderfall).
Befund: Kurzkette kurz_20261217_081022 (int-integration-1217r) Bestenliste-Tor z 48,5/49,0 SCHLECHTER als main1206d UND Vorlauf, nur die Laterne geaendert.
Ursache: drehprofil_punkte.laterne_teile (Silhouetten-Vorhersage der Synthese je Foto) sagte die Krempe als FLACHE Platte voraus, bauteile.laterne baute die
SCHUERZE (Rahmen -> Kante). Die Synthese passte Krempe/Fussradius an eine nie gebaute Form an: Fussradius 0,317 -> 0,823 m, MAD 0,063 -> 0,443 m (Fotos
uneinig), Krempe z 48,41 -> 48,26; der gebaute Haubenfuss wurde voll (r 0,37 -> 1,07 m bei z 48,5).
Pruefungen (echte Eingabe tools/testdaten/p_w_laterne_1217.json):
 M1 je Krempenform: Radius des GEBAUTEN Koerpers knapp unter der Krempenkante = Radius der VORHERSAGE der Messung (+- TOL_M).
 M2 Block -> Bau: 'krempe_form' im Messblock bestimmt die gebaute Form (ohne Feld = KREMPE_FORM, gleiche Quelle wie die Messung).
 M3 punkte_laterne schreibt die benutzte Form in den Block (sonst baut der Bau eine andere als gemessen).
Rot auf int-integration-1217r (M1 schuerze/Standard, M3), gruen nach P1-L. Aufruf: tools/py tools/test_laterne_mess_gleich_bau.py (rc 0 = gruen)"""
import sys, os, json, copy
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import drehprofil_punkte as DP, bauteile as BT

FEHLER = []
def ok(c, t): print(("    ok   " if c else "    ROT  ") + t); (None if c else FEHLER.append(t))

LF0 = json.load(open(os.path.join(H_, "testdaten", "p_w_laterne_1217.json"))); A = LF0["achse"]
# TOL_M (B, abgeleitet): Schuerze im Bau beginnt am Rahmen OBEN (z_rahmen + b_pfosten) mit Umkreis r_pfosten + b_pfosten, im Silhouettenmodell am Rahmen mit
# r_pfosten_silh - knapp unter der Kante (5 % der Schuerzenhoehe) liegen beide < 0,05 m auseinander; flach gegen Schuerze dort ~0,4-0,5 m.
TOL_M = 0.10


def koerper(lp):
    import trimesh
    k, _ = BT.laterne(**dict(lp, z_fuss=lp["z_pfosten_oben"] - 1.6)); m = k.to_mesh(); return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts)


def r_bau(m, z):
    s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: return None
    P = np.asarray(s.vertices)[:, :2]; return float(np.hypot(P[:, 0] - A[0], P[:, 1] - A[1]).max())


def r_mess(P, z, r_pf):
    r = 0.0
    for zs, rs, n, ph in DP.laterne_teile(P, r_pfosten_silh=r_pf):
        if zs[0] - 1e-9 <= z <= zs[-1] + 1e-9: r = max(r, float(np.interp(z, zs, rs)))
    return r


def mit_form(form):
    LF = copy.deepcopy(LF0)
    if form: LF["profil_punkte"]["krempe_form"] = form
    else: LF["profil_punkte"].pop("krempe_form", None)
    return LF


def test_m1_m2():
    r_pf = float(LF0["profil_punkte"].get("r_pfosten_silh") or 0.75)
    for form in (None, "schuerze", "flach"):
        LF = mit_form(form); lp, _ = BT.laterne_aus_block(LF); P = DP.punkte_als_P(LF["profil_punkte"])
        zk = lp["krempe"]["z_kante"]; zr1 = lp["z_pfosten_oben"] + lp["b_pfosten"]; z = zk - 0.05 * max(zk - zr1, 0.02) - 0.005
        rb, rm = r_bau(koerper(lp), z), r_mess(P, z, r_pf)
        ok(rb is not None and abs(rb - rm) <= TOL_M, f"M1 Form {form or 'Standard'}: z {z:.3f} (unter Kante {zk:.2f}) gebaut r {rb if rb is None else round(rb, 3)} "
                                                       f"= Messmodell r {rm:.3f} (+-{TOL_M})")
        soll = form or getattr(DP, "KREMPE_FORM", "flach")          # vor P1-L: Messung immer flach
        ist = lp["krempe"].get("form") or "schuerze"
        ok(ist == soll,f"M2 Block krempe_form {form} -> gebaut '{ist}' (soll '{soll}')")


def test_m3():
    import test_drehprofil_punkte as T0
    blk = DP.punkte_laterne(T0.satz(), T0.A, z_pfosten_oben=T0.WAHR["z_rahmen"], r_pfosten_silh=0.75)
    ok(blk.get("krempe_form") in ("schuerze", "flach"), f"M3 Messblock nennt die benutzte Krempenform: {blk.get('krempe_form')}")


if __name__ == "__main__":
    for f in (test_m1_m2, test_m3):
        print(f.__name__)
        try: f()
        except Exception as ex: ok(False, f"{f.__name__}: {type(ex).__name__} {ex}")
    print(f"{len(FEHLER)} Fehler" + (": " + "; ".join(FEHLER[:4]) if FEHLER else ""))
    sys.exit(1 if FEHLER else 0)
