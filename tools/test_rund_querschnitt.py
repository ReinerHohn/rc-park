#!/usr/bin/env python3
"""test_rund_querschnitt.py - Rundkoerper-QUERSCHNITT aus der Fototextur + Huelle nur als Obergrenze (25.11.2026).

Anlass (Treppenturm Schwabentor, Tuer Nord f04; Bestand-Tor 1122zd 0,81 -> 0,70): der Umriss-Kreis legt die Nordflaeche auf 3,12 m (Bestand 3,30), der Tuer-Test wollte
'weiter aussen'. Am Foto geklaert: die Nordtangente war NICHT gesperrt; der Querschnitt ist an der Anschlussseite abgeflacht (LoD2 Bogen + gerade Kante), der Kreis
(getragen von West-/Suedbogen) liegt dort 0,06-0,15 m zu weit aussen; die Fototextur (Ebenen-Sweep, 24 Fotos, beide Haelften einig) zeigt die Flaeche bei 2,94-3,06 m.
Verwandt/Vorlaeufer: tools/test_rund_achse_unabhaengig.py (Achse), tools/test_rund_eigenverdeckung.py (Verdecker), tools/test_rund_huelle.py (Huelle).
Synthetisch (keine Bauwerkswerte):
 A) texturierter Zylinder r 1,3, an +x bis z 5 auf x <= 1,15 abgeflacht (d -0,15), darueber rund; 16 Kameras -> flaechen_probe: Sektor 0 unten d -0,15 +-0,04 (gueltig),
    Sektoren 90/180 d 0 +-0,04; querschnitt_tor WARNUNG + Kappung Sektor 0 (abstand 1,15 +-0,04, ab z 0). Gegenprobe: unabgeflachter Zylinder -> GRUEN, keine Kappung.
 B) bauteile.rund_kappen: Kappung schneidet den Zylinder auf x <= 1,15 (nur z 0..5), ROT-Probe alter Weg (ohne Kappung) x max 1,30; Guard: Ebene < 0,5 r vor der Achse verworfen.
 C) rund_aus_huelle.schaft_begrenzen: Huelle nur Obergrenze, Kranzband bleibt (ROT-Probe alter Weg: ganzes Profil = Huellenradius, Kranz weg)."""
import sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rund_aus_umriss as RU, rund_aus_huelle as RH, flaeche_ortho as FO

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)


import trimesh, cv2
R, XF, ZF, ZT = 1.3, 1.15, 5.0, 8.0
rng = np.random.default_rng(5); GS = 0.04; G = rng.uniform(0, 1, (int(4.4 / GS) + 2, int(4.4 / GS) + 2, int(9.0 / GS) + 2))
G = cv2.GaussianBlur(G.reshape(G.shape[0], -1).astype(np.float32), (0, 0), 0.7).reshape(G.shape)        # leicht geglaettetes 3D-Rauschen = Steinstruktur
def textur(P):
    q = (P - [-2.2, -2.2, 0.0]) / GS; i = np.clip(np.floor(q).astype(int), 0, np.array(G.shape) - 2); f = np.clip(q - i, 0, 1); v = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1): v = v + G[i[:, 0] + a, i[:, 1] + b, i[:, 2] + c] * np.where(a, f[:, 0], 1 - f[:, 0]) * np.where(b, f[:, 1], 1 - f[:, 1]) * np.where(c, f[:, 2], 1 - f[:, 2])
    return 70 + 140 * v

def turm(flach=True):
    zyl = trimesh.creation.cylinder(radius=R, height=ZT, sections=128); zyl.apply_translation([0, 0, ZT / 2])
    if not flach: return zyl
    unten = trimesh.creation.cylinder(radius=R, height=ZF, sections=128); unten.apply_translation([0, 0, ZF / 2])
    unten = unten.slice_plane([XF, 0, 0], [-1, 0, 0], cap=True)
    oben = trimesh.creation.cylinder(radius=R, height=ZT - ZF, sections=128); oben.apply_translation([0, 0, ZF + (ZT - ZF) / 2])
    return trimesh.util.concatenate([unten, oben])

W_, H_, F_ = 400, 560, 520.0
def bilder(mesh):
    rs = mesh.ray; out = []
    for i, az in enumerate([-60, -45, -30, -15, 0, 15, 30, 45, 60, 75, 95, 115, 135, 160, 185, 210]):
        a = math.radians(az); d = 7.0 + (i % 3); C = np.array([d * math.cos(a), d * math.sin(a), 1.6 + (i % 2) * 1.2]); zv = np.array([0, 0, 3.8]) - C; zv /= np.linalg.norm(zv)
        xv = np.cross(zv, [0, 0, 1.0]); xv /= np.linalg.norm(xv); yv = np.cross(zv, xv); Rm = np.stack([xv, yv, zv])
        c = dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=(-Rm @ C).tolist(), f_px=F_, cx=W_ / 2, cy=H_ / 2)
        u, v = np.meshgrid(np.arange(W_) + 0.5, np.arange(H_) + 0.5); dw = np.stack([(u - W_ / 2) / F_, (v - H_ / 2) / F_, np.ones_like(u)], -1).reshape(-1, 3) @ Rm
        dw /= np.linalg.norm(dw, axis=1)[:, None]; tri, ri, loc = rs.intersects_id(np.broadcast_to(C, dw.shape), dw, multiple_hits=False, return_locations=True)
        img = np.full(W_ * H_, 200.0); img[ri] = textur(loc); img = np.clip(img.reshape(H_, W_) + rng.normal(0, 3, (H_, W_)), 0, 255).astype(np.uint8)
        B = RU.Bild(c, img, (0, 0, W_, H_), FO.projektion, 1.0, grau=True); B.C = C; B.Cxy = C[:2]; out.append(B)
    return out

# ---- A) Probe am abgeflachten und am runden Zylinder ----
print("A) flaechen_probe / querschnitt_tor")
for flach in (True, False):
    BB = bilder(turm(flach)); PR = RU.flaechen_probe(BB, 0.0, 0.0, lambda z: R, 0.3, 7.5, sektoren=[0, 90, 180]); Q = RU.querschnitt_tor(PR, 0.0, 0.0)
    for p in PR: print(f"      {'flach' if flach else 'rund '} Sektor {p['theta']:4d} z {p['z0']}-{p['z1']}: gueltig {p['gueltig']} d {p.get('d')} streuung {p.get('streuung')} fotos {p.get('fotos')} ({p.get('grund')})")
    unten0 = [p for p in PR if p["theta"] == 0 and p["z1"] <= ZF - 0.1]; rest = [p for p in PR if p["theta"] != 0 or p["z0"] >= ZF + 0.1]
    soll = XF - R if flach else 0.0
    gu0 = [p for p in unten0 if p["gueltig"]]
    pruef(len(gu0) >= 2 and all(abs(p["d"] - soll) <= 0.04 for p in gu0), f"{'flach' if flach else 'rund'}: Sektor 0 unter z {ZF}: d {[p['d'] for p in gu0]} (Soll {soll:+.2f} +-0,04, {len(gu0)} gueltige Baender)")
    gu = [p for p in rest if p["gueltig"]]
    pruef(len(gu) >= 3 and all(abs(p["d"]) <= 0.04 for p in gu), f"{'flach' if flach else 'rund'}: runde Sektoren/oberes Band d {[p['d'] for p in gu]} (Soll 0 +-0,04)")
    if flach:
        k0 = [k for k in Q["kappung"] if k["theta"] == 0]
        pruef(Q["status"] == "warnung" and len(Q["warnungen"]) >= 2, f"Tor {Q['status']} mit {len(Q['warnungen'])} Warnungen (Ursache genannt: {Q['warnungen'][:1]})")
        pruef(len(k0) == 1 and abs(k0[0]["abstand"] - XF) <= 0.04 and k0[0]["z0"] == 0.0 and k0[0]["z1"] <= ZF + 0.5, f"Kappung Sektor 0: {k0}")
        pruef(not [k for k in Q["kappung"] if k["theta"] != 0], f"keine Kappung an runden Sektoren ({[k['theta'] for k in Q['kappung']]})")
        KAP = Q["kappung"]
    else:
        pruef(Q["status"] == "gruen" and not Q["kappung"], f"Gegenprobe rund: Tor {Q['status']}, Kappung {Q['kappung']}")

# ---- B) Generator: Kappung ----
print("B) bauteile.rund_kappen")
import bauteile as BT
from manifold3d import Manifold as M
zyl = M.cylinder(ZT, R, R, 96)
alt = zyl.bounding_box(); pruef(abs(alt[3] - R) < 0.01, f"ROT-Probe alter Weg (ohne Kappung): x max {alt[3]:.3f} = Kreis {R} statt Flaeche {XF}")
neu, bel = BT.rund_kappen(zyl, KAP, 0.0, 0.0, R)
mu = trimesh.Trimesh(*[np.asarray(a) for a in (neu.to_mesh().vert_properties[:, :3], neu.to_mesh().tri_verts)])
xu = mu.vertices[mu.vertices[:, 2] < ZF - 0.6][:, 0].max(); xo = mu.vertices[mu.vertices[:, 2] > ZF + 0.6][:, 0].max()
pruef(abs(xu - XF) <= 0.05 and abs(xo - R) <= 0.01, f"gekappt: x max unten {xu:.3f} (Soll {XF}), oben {xo:.3f} (rund {R}); Beleg {bel[0]['element'] if bel else None}")
_, bel2 = BT.rund_kappen(zyl, [dict(theta=0, nx=1.0, ny=0.0, abstand=0.4, z0=0.0, z1=3.0, d=-0.9, r_kreis=R)], 0.0, 0.0, R)
pruef(bel2 and "verworfen" in bel2[0]["element"], f"Guard: Ebene 0,4 m vor der Achse (< 0,5 r) verworfen ({bel2[0]['element'] if bel2 else None})")

# B2 30.11.2026 (Stufe am Probenende): Kappung endet nur am Ende des Probenbereichs (kein rundes Band darueber) -> bis zum Schaftende
pruef(all(k.get("offen_oben") is False for k in KAP), f"B2 Kappung mit rundem Band darueber: offen_oben False ({[k.get('offen_oben') for k in KAP]})")
KO = dict(theta=0, nx=1.0, ny=0.0, abstand=XF, z0=0.0, z1=ZF, d=XF - R, r_kreis=R)
probe_o = [dict(theta=0, z0=z, z1=z + 1.5, gueltig=True, d=XF - R) for z in np.arange(0.0, ZF - 0.1, 1.5)]
neu3, bel3 = BT.rund_kappen(zyl, [KO], 0.0, 0.0, R, z_schaft=ZT, probe=probe_o)
m3 = trimesh.Trimesh(*[np.asarray(a) for a in (neu3.to_mesh().vert_properties[:, :3], neu3.to_mesh().tri_verts)])
xo3 = m3.vertices[m3.vertices[:, 2] > ZF + 0.6][:, 0].max()
pruef(abs(xo3 - XF) <= 0.05 and "Schaftende" in bel3[0]["element"], f"B2 Probe endet ohne rundes Band -> Abflachung bis Schaftende: x max oben {xo3:.3f} (Soll {XF}); {bel3[0]['element'][-70:]}")
neu4, _ = BT.rund_kappen(zyl, [KO], 0.0, 0.0, R, z_schaft=ZT, probe=probe_o + [dict(theta=0, z0=ZF, z1=ZF + 1.5, gueltig=True, d=0.0)])
m4 = trimesh.Trimesh(*[np.asarray(a) for a in (neu4.to_mesh().vert_properties[:, :3], neu4.to_mesh().tri_verts)])
pruef(abs(m4.vertices[m4.vertices[:, 2] > ZF + 0.6][:, 0].max() - R) <= 0.01, "B2 Gegenprobe: rundes Band darueber gemessen -> Stufe bleibt (echt)")
os.environ["KAPPUNG_PROBENENDE"] = "1"; neu5, _ = BT.rund_kappen(zyl, [KO], 0.0, 0.0, R, z_schaft=ZT, probe=probe_o); del os.environ["KAPPUNG_PROBENENDE"]
m5 = trimesh.Trimesh(*[np.asarray(a) for a in (neu5.to_mesh().vert_properties[:, :3], neu5.to_mesh().tri_verts)])
pruef(abs(m5.vertices[m5.vertices[:, 2] > ZF + 0.6][:, 0].max() - R) <= 0.01, "B2 ROTE PROBE KAPPUNG_PROBENENDE=1: alte Stufe am Probenende")

# ---- C) Huelle nur als Obergrenze ----
print("C) rund_aus_huelle.schaft_begrenzen")
P = [[z, 1.60, 50] for z in np.arange(1.25, 11.3, 0.5)] + [[11.48, 1.60, 50], [11.5, 1.889, 50], [11.899, 1.889, 50], [11.919, 1.60, 50]]
K = dict(gueltig=True, z_unterkante=11.5, z_oberkante=11.899, r=1.889)
N1, b1 = RH.schaft_begrenzen(P, 1.637, K)
pruef(all(abs(p[1] - q[1]) < 1e-9 for p, q in zip(P, N1)), f"Huelle 1,637 > Umriss 1,60: Profil unveraendert (begrenzt {b1['hoehen_begrenzt']})")
pruef([p[1] for p in N1 if 11.5 <= p[0] <= 11.899] == [1.889, 1.889], f"Kranzband bleibt r 1,889 ({[p for p in N1 if 11.4 < p[0] < 12]})")
N2, b2 = RH.schaft_begrenzen(P, 1.55, K)
pruef(all(p[1] <= 1.55 for p in N2 if not 11.5 <= p[0] <= 11.899) and [p[1] for p in N2 if 11.5 <= p[0] <= 11.899] == [1.889, 1.889], f"Huelle 1,55 < Umriss: Schaft begrenzt ({b2['hoehen_begrenzt']} Hoehen), Kranz bleibt")
alt_ = [[p[0], 1.637, p[2]] for p in P]                                                       # ROT-Probe: bis 25.11. ersetzte der Huellenradius das ganze Profil
pruef(max(p[1] for p in alt_) < 1.7 and max(p[1] for p in N1) > 1.85, f"ROT-Probe alter Weg: Kranz weg (max r {max(p[1] for p in alt_)}), neu {max(p[1] for p in N1)}")

print("FEHLER:", len(fehler)); sys.exit(1 if fehler else 0)
