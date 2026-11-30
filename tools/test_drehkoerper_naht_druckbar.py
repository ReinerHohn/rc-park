#!/usr/bin/env python3
"""test_drehkoerper_naht_druckbar.py - Laterne/Zwiebel als EIN nahtloser Drehkoerper + Nadel druckbar (Blindpruefung 30.11.2026, Befund 17).

Anlass: Blindpruefung des Kettenmodells wand1 (/media/oem/rcdaten/tmp/blindpruefung_1130/befunde.md Nr. 17, Beleg nah_laterne.jpg):
 (a) Spitze der Turmzwiebel ~0,4 mm (< 0,8 mm Druckmindestmass): bauteile.laterne baute die Nadel als Kegelstumpf r -> 0,6 r, r schon auf d_min/2 verdickt
     -> oben 0,6 x 0,8 mm = 0,48 mm; dazu misst ein 16-Eck-Schnitt quer zur Flachseite nur r cos(11,25 Grad).
 (b) Kerben im Zwiebelbauch: die Haube war eine Vereinigung konvexer Huellen JE RINGPAAR mit 1e-4 m Ueberlappung; wo das Profil nach oben schmaler wird,
     steht der Deckelring der unteren Huelle um einen Hauch vor -> waagrechte Mikro-Stufen an JEDER Profilhoehe (Teilbau 1130: 1056 waagrechte Dreiecke),
     im Endmodell nach Verschweissen sichtbare Kerben/Luecken (wand1: 0,12 m2 waagrecht im Haubenband).
Klasse: Drehkoerper aus Ringpaar-Huellen statt EINES Drehprofils; Mindestmass nur am Eingang (Radius) statt am gebauten Querschnitt.
Pruefungen (synthetisch, < 5 s):
 A) Haube rund (48-Eck) und n-Eck (8): keine waagrechten Flaechen zwischen Haubenfuss und Hals (ausser keinen), ein Koerper, wasserdicht.
 B) Nadel: jeder waagrechte Schnitt von Knaufoberkante bis 2 cm unter der Spitze ist in JEDER Richtung >= d_min breit (0,8 mm bei 1:87).
 C) Profil bleibt erhalten: Bauchbreite des Baus = Profil-Bauch (+-2 %), Halsbreite >= d_min.
ROT-Probe: der alte Bau (Ringpaar-Huellen, Kegelnadel) faellt in A und B durch - die Pruefung misst also den Fehler.
D) Tor tools/drehkoerper_profil_tor.py: neu gruen, alt rot (Stufen + Druck), falsches Fotoprofil rot.
Aufruf: python3 tools/test_drehkoerper_naht_druckbar.py  (rc 0 = alles gruen)."""
import sys, os, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauteile as BT
import trimesh

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

D_MIN = 0.8 * 87 / 1000.0
A = (10.0, 20.0)
HAUBE = [(48.48, 0.25), (48.7, 0.92), (48.92, 1.13), (49.14, 1.23), (49.36, 1.27), (49.64, 1.23), (49.92, 1.13), (50.21, 0.96), (50.49, 0.74), (50.77, 0.5), (51.05, 0.26), (51.34, 0.1)]
LP = dict(achse=A, n=4, phase_grad=2.0, r_pfosten=0.667, b_pfosten=0.176, z_fuss=46.41, z_pfosten_oben=47.91,
          krempe=dict(z_kante=48.41, r_kante=1.31, dicke=D_MIN), haube=HAUBE, knauf=(51.96, 0.25), nadel=(52.81, 0.03), massstab=87.0)


def tri(m):
    g = m.to_mesh(); return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)


def waagrecht_haube(t, z0, z1):
    c = t.triangles_center; n = t.face_normals
    sel = (c[:, 2] > z0) & (c[:, 2] < z1) & (np.hypot(c[:, 0] - A[0], c[:, 1] - A[1]) < 1.5)
    return int((sel & (np.abs(n[:, 2]) > 0.99)).sum())


def min_breite(t, z):
    """kleinste Breite des Schnitts bei z ueber 36 Richtungen (Projektion der Schnittpunkte) - None = leer."""
    s = t.section([0, 0, 1], [A[0], A[1], z])
    if s is None: return None
    p = np.asarray(s.vertices)[:, :2]
    return min(float(np.ptp(p @ np.array([math.cos(w), math.sin(w)]))) for w in np.radians(np.arange(0, 180, 5)))


def pruefe(lp, name, erwartet_gruen=True):
    m, hin = BT.laterne(**lp); t = tri(m)
    erg = {}
    erg["teile"] = len(t.split(only_watertight=False)); erg["dicht"] = bool(t.is_watertight)
    erg["waag"] = waagrecht_haube(t, 48.6, 51.25)
    zs = np.arange(lp["knauf"][0] + lp["knauf"][1] + 0.05, lp["nadel"][0] - 0.02, 0.05)
    br = [min_breite(t, z) for z in zs]; erg["nadel_min"] = min([b for b in br if b is not None] or [0.0]); erg["nadel_leer"] = sum(b is None for b in br)
    erg["bauch"] = min_breite(t, 49.36); erg["hals"] = min_breite(t, 51.3)
    g = m.to_mesh(); tw = trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=True)   # wie stl_schreiben: Ecken verschweisst
    erg["geschweisst_teile"] = len(tw.split(only_watertight=False))
    print(f"  {name}: {erg}")
    return erg


print("A/B/C neuer Bau (rund 48-Eck):")
e = pruefe(dict(LP, n_haube=48, phase_haube=0.0), "rund")
pruef(e["teile"] == 1 and e["dicht"] and e["geschweisst_teile"] == 1, f"ein wasserdichter Koerper, auch nach Verschweissen ({e['teile']}/{e['geschweisst_teile']} Teile, dicht {e['dicht']})")
pruef(e["waag"] == 0, f"keine waagrechten Stufen/Kerben im Haubenband (gefunden {e['waag']})")
pruef(e["nadel_leer"] == 0 and e["nadel_min"] >= D_MIN - 1e-4, f"Nadel ueberall >= {D_MIN * 1000 / 87:.1f} mm (min {e['nadel_min'] * 1000 / 87:.2f} mm, leere Schnitte {e['nadel_leer']})")
pruef(abs(e["bauch"] - 2 * 1.27 * math.cos(math.pi / 48)) < 0.02 * 2.54, f"Bauchbreite {e['bauch']:.3f} m = Profil 2 x 1,27 (+-2 %)")
pruef(e["hals"] is not None and e["hals"] >= D_MIN - 1e-4, f"Hals >= d_min ({e['hals']})")

print("A n-Eck (8, Phase 22,5):")
e8 = pruefe(dict(LP, n_haube=8, phase_haube=22.5), "8-Eck")
pruef(e8["teile"] == 1 and e8["dicht"] and e8["waag"] == 0, f"8-Eck-Haube nahtlos ({e8['waag']} waagrechte, {e8['teile']} Teile)")
t8 = tri(BT.laterne(**dict(LP, n_haube=8, phase_haube=22.5))[0]); s = t8.section([0, 0, 1], [A[0], A[1], 49.36]); p = np.asarray(s.vertices)[:, :2] - np.array(A)
w = np.degrees(np.arctan2(p[:, 1], p[:, 0])); r = np.hypot(p[:, 0], p[:, 1]); wk = w[r > 0.99 * r.max()]
pruef(len(wk) > 0 and min(abs(((x - 22.5 + 22.5) % 45) - 22.5) for x in wk) < 1.0, f"8-Eck-Ecken bei Phase 22,5 + k 45 Grad (Ecken {np.round(np.sort(wk), 1)[:8]})")

print("ROT-Probe: alter Bau (Ringpaar-Huellen + Kegelnadel, Stand bis 30.11.2026 nachgebaut) muss durchfallen")
from manifold3d import Manifold as M, OpType
hb = [(z, max(r, D_MIN / 2)) for z, r in HAUBE]
alt = [M.hull_points(BT._ring_n(list(A), 48, 0.0, ra, za) + BT._ring_n(list(A), 48, 0.0, rb, zb + 1e-4)) for (za, ra), (zb, rb) in zip(hb[:-1], hb[1:])]
z_ob = LP["knauf"][0] + LP["knauf"][1] * 0.8; rn = D_MIN / 2
alt.append(M.cylinder(LP["nadel"][0] - z_ob + 0.02, rn, rn * 0.6, 16).translate((A[0], A[1], z_ob - 0.02)))
alt.append(M.sphere(LP["knauf"][1], 32).translate((A[0], A[1], LP["knauf"][0])))
ta = tri(M.batch_boolean(alt, OpType.Add))
wa = waagrecht_haube(ta, 48.6, 51.25); zs = np.arange(LP["knauf"][0] + LP["knauf"][1] + 0.05, LP["nadel"][0] - 0.02, 0.05)
na = min(b for b in (min_breite(ta, z) for z in zs) if b is not None)
pruef(wa > 0, f"ROT-Probe: alter Bau hat Stufen ({wa})")
pruef(na < D_MIN - 1e-3, f"ROT-Probe: alte Nadel unter d_min ({na * 1000 / 87:.2f} mm)")

print("TOR drehkoerper_profil_tor (Formklasse/Profil, Stufen, Druck) - neu GRUEN, alt ROT, falsches Profil ROT:")
import drehkoerper_profil_tor as DT
prof = [(z, r) for z, r in HAUBE]
tn = tri(BT.laterne(**dict(LP, n_haube=48, phase_haube=0.0))[0])
gn = DT.pruefe_koerper(tn, "neu", A, prof, LP["nadel"][0], D_MIN); ga = DT.pruefe_koerper(ta, "alt", A, prof, LP["nadel"][0], D_MIN)
gf = DT.pruefe_koerper(tn, "falsch", A, [(z, 1.3 * r) for z, r in prof], LP["nadel"][0], D_MIN)
pruef(gn["gruen"], f"Tor: neuer Bau gruen ({gn['rot']})")
pruef(any(r.startswith("STUFEN") for r in ga["rot"]) and any(r.startswith("DRUCK") for r in ga["rot"]), f"Tor: alter Bau ROT mit Stufen + Druck ({ga['rot']})")
pruef(any(r.startswith("PROFIL") for r in gf["rot"]), f"Tor: 30 % zu breites Fotoprofil -> PROFIL rot ({gf['rot'][:1]})")

print("E) Tuermchen-Haube (bauteile.kegeldach_teile): Traufbrett + Profil als EIN Drehkoerper, keine Stufen, Spitze >= d_min")
PR = [(11.9, 1.93), (12.05, 1.79), (12.2, 1.65), (12.35, 1.49), (12.5, 1.34), (12.8, 1.07), (13.1, 0.79), (13.4, 0.52), (13.7, 0.27), (14.0, 0.12)]
KD = dict(gueltig=True, z_traufe=11.9, r_traufe=1.93, z_spitze=14.0, profil=[list(p) for p in PR], aufsatz=[])
kd, bel = BT.kegeldach_teile(KD, A[0], A[1], [(10.0, 1.68), (11.0, 1.68), (11.8, 1.68)])
tk = tri(M.batch_boolean(kd[1], OpType.Add)) if kd else None
gk = DT.pruefe_koerper(tk, "haube", A, PR, None, D_MIN) if tk is not None else dict(gruen=False, rot=["nicht gebaut"], stufen_m2=None)
pruef(kd is not None and gk["gruen"], f"Tuermchen-Haube nahtlos + Profil im Fotomass ({gk['rot']}, Stufen {gk['stufen_m2']} m2)")
zt = max(tk.vertices[:, 2]) if tk is not None else 0; p_ = DT.schnitt(tk, A, zt - 0.02) if tk is not None else None
pruef(p_ is not None and DT.breite_min(p_) >= 0.98 * D_MIN, f"Haubenspitze 2 cm unter dem Ende >= d_min ({None if p_ is None else round(DT.breite_min(p_) * 1000 / 87, 2)} mm)")

print(f"\n{len(fehler)} Fehler")
sys.exit(1 if fehler else 0)
