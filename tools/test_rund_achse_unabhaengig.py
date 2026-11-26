#!/usr/bin/env python3
"""test_rund_achse_unabhaengig.py - Rundkoerper-ACHSE unabhaengig vom Vormodell + Haube robust gegen kleine Achsfehler (25.11.2026).

Anlass (Kette 1122zd, Treppenturm): rund_aus_umriss mass Achse/Radius mit dem Vorlauf-STL als Verdecker - zirkulaer (Tauschtest Kameras x Vormodell: r folgte dem
Vormodell); rund_aus_huelle verwarf darauf die Haube ('Spitze nicht ueber der Traufe': einzelne Rauschzeilen ueber bestaetigtem Himmel wurden Spitze), das
LoD2-Prisma ragte als flacher Klotz ueber den Turmkopf. Synthetisch (keine Bauwerkswerte):
 A) zonen: Hauptkoerper bis 9,9 m, Himmel darueber, einzelne Rauschzeile r 0,05 bei 11,5 m -> Spitze = Oberkante des Hauptkoerpers (ROT alter Weg: Spitze 11,5).
 B) Huelle mit Achsfehler +-0,2 m (einseitige Silhouetten, Rauschzeilen in 5 Fotos): Dach gueltig (direkt oder per Nachsuche in der Toleranz), Traufe/Spitze +-0,3 m.
 C) Umriss: weisser Zylinder r 1,3 an einen Hauptkoerper angebaut; Vormodell im STL mit FEHLLAGE (+0,2 / -0,2 m, Radius +0,25 / -0,1) vereinigt. Verdecker
    'unabhaengig' (STL ausserhalb der Suchzone + LoD2-artige Nachbarprismen in der Zone): Ergebnis fuer beide Vormodelle gleich (<= 3 cm) und wahr (Mitte <= 8 cm,
    r <= 5 cm). Alter Weg ('stl') wird nur ausgegeben (die Turminnen-Luecke des vereinigten STL ist synthetisch klein, der Weg trifft hier ebenfalls).
 D) lod2_kreis (U-foermiger Grundriss: Bogen + gerade Anschlusskanten) -> Kreis nur aus dem Bogen; kanten_kreis (Ringkante 150 Grad + Ausreisser); achse_tor:
    Gegenprobe ausserhalb der Toleranz = warnung, Mitte fern von allen Lagequellen = rot, sonst gruen."""
import sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rund_aus_huelle as RH, rund_aus_umriss as RU, drehkoerper_aus_fotos as DK

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)


# ---- A) zonen: Rauschzeile ueber bestaetigtem Himmel ----
print("A) Spitze = Oberkante des Hauptkoerpers")
zs = np.round(np.arange(1.0, 14.0, 0.1), 2); r = np.where(zs < 8.0, 1.3, np.clip(1.4 * (9.9 - zs) / 1.9, 0, None)); r[zs > 9.9] = 0.0
r[np.isclose(zs, 11.5)] = 0.05
Z, g = RH.zonen(zs, r, 1.3)
pruef(Z is not None and abs(Z["z_spitze"] - 9.8) <= 0.15, f"Spitze {Z and Z['z_spitze']} (Soll ~9,8; Rauschzeile 11,5 ist kein Dach)")
pruef(Z is not None and abs(Z["z_traufe"] - 8.0) <= 0.3, f"Traufe {Z and Z['z_traufe']} (Soll ~8,0)")
voll, leer = r > RH.SPITZE_R, r <= RH.SPITZE_R; alt = None                    # ROT-Probe: alter Weg = oberste Koerperzeile mit Himmel darueber
for i in np.where(voll)[0][::-1]:
    if (leer & (zs > zs[i]) & (zs <= zs[i] + 1.0)).any(): alt = float(zs[i]); break
pruef(alt is not None and abs(alt - 11.5) < 1e-6 and abs(RH.spitze_zusammenhaengend(zs, voll, leer) - 9.8) <= 0.15, f"ROT-Probe: alter Weg Spitze {alt} (Rauschzeile), neu {RH.spitze_zusammenhaengend(zs, voll, leer)}")

# ---- B) Huelle mit Achsfehler ----
print("B) Huelle bei Achsfehler +-0,2 m")
rng = np.random.default_rng(11); A = np.array([0.0, 0.0]); ZS = np.round(np.arange(1.0, 15.0, 0.1), 2)
Z_T, R_S, R_T, Z_S = 9.0, 1.3, 1.45, 11.2
def wahr(z):
    z = np.asarray(z, float); rr = np.zeros_like(z); rr[z < Z_T] = R_S; h = (z >= Z_T) & (z <= Z_S); rr[h] = R_T * (1 - (z[h] - Z_T) / (Z_S - Z_T)); return rr
def fotos(rausch=True):
    zf = np.arange(0.5, Z_S + 0.001, 0.01); rf = wahr(zf); quer = DK.querschnitt_einheit(); out = []
    for i, az in enumerate([-160, -130, -100, -70, -40, -10, 15, 40, 70, 100, 130, 155, 175]):
        d = 13.0 + 2 * (i % 3); u = np.array([math.cos(math.radians(az)), math.sin(math.radians(az))]); C = np.r_[A + d * u, 1.6]
        B = dict(C=[float(v) for v in C], az=float(az), A0=A.copy(), zg=ZS.copy(), nr=f"s{i}")
        l, rr = DK.silhouette_vorhersage(B, A, zf, rf, quer, dz=0.01); l = l + rng.normal(0, 0.01, len(ZS)); rr = rr + rng.normal(0, 0.01, len(ZS))
        if i % 2 == 0: rr = np.where(np.isfinite(rr) | np.isnan(rr), np.inf, rr)          # Hauptkoerper hinter einer Seite
        l = np.where(ZS < 4.0, -np.inf, l); rr = np.where(ZS < 4.0, np.inf, rr)
        if rausch and i < 5:                                                            # Rauschzeilen (Maskenfehler) 1,5 m ueber der Spitze in 5 Fotos
            m_ = np.isclose(ZS, Z_S + 1.5) | np.isclose(ZS, Z_S + 1.6); l = np.where(m_, -0.06, l); rr = np.where(m_, 0.06, rr)
        B.update(l=l, r=rr); out.append(B)
    return out
FB = fotos()
for dA in ([0.2, 0.0], [-0.2, 0.0], [0.0, 0.2], [0.0, -0.2]):
    E = RH.huelle_messen(FB, A + dA, ZS, 1.4, log=lambda *a: None, achse_tol=0.25)
    pruef(E.get("gueltig") is True and abs(E["z_traufe"] - Z_T) <= 0.3 and abs(E["z_spitze"] - Z_S) <= 0.3,
          f"Achse {dA}: gueltig {E.get('gueltig')} ({E.get('grund')}), Traufe {E.get('z_traufe')} Spitze {E.get('z_spitze')} (wahr {Z_T}/{Z_S})"
          + (f", nachgesucht -> {E['achse_nachgesucht'].get('achse')}" if E.get("achse_nachgesucht") else ""))

# ---- C) Umriss: Vormodell mit Fehllage ----
print("C) Umriss-Achse unabhaengig vom Vormodell")
import trimesh, cv2, flaeche_ortho as FO
R5, X5, Y5, ZT5 = 1.3, 0.0, 0.0, 8.0
haus = trimesh.creation.box(extents=[7.0, 6.0, 14.0]); haus.apply_translation([-1.2, -3.9, 7.0])       # x -4,7..2,3 / y -6,9..-0,9 : Zylinder ragt nach +y heraus
wahr5 = trimesh.creation.cylinder(radius=R5, height=ZT5, sections=96); wahr5.apply_translation([X5, Y5, ZT5 / 2])
szene = trimesh.util.concatenate([haus, wahr5]); nh = len(haus.faces); rs_ = szene.ray
W5, H5, F5 = 360, 480, 420.0; rng = np.random.default_rng(7); kam = []
for i, az in enumerate(np.radians(list(np.linspace(10, 80, 8)) + list(np.linspace(100, 170, 6)) + [-50, -25, 195])):
    d = 11 + 2 * (i % 3); C = np.array([X5 + d * math.cos(az), Y5 + d * math.sin(az), 1.6 + (i % 3)]); zv = np.array([X5, Y5, 4.0]) - C; zv /= np.linalg.norm(zv)
    xv = np.cross(zv, [0, 0, 1.0]); xv /= np.linalg.norm(xv); yv = np.cross(zv, xv); Rm = np.stack([xv, yv, zv])
    c = dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=(-Rm @ C).tolist(), f_px=F5, cx=W5 / 2, cy=H5 / 2)
    u, v = np.meshgrid(np.arange(W5) + 0.5, np.arange(H5) + 0.5); dw = np.stack([(u - W5 / 2) / F5, (v - H5 / 2) / F5, np.ones_like(u)], -1).reshape(-1, 3) @ Rm
    dw /= np.linalg.norm(dw, axis=1)[:, None]; tri, ri, loc = rs_.intersects_id(np.broadcast_to(C, dw.shape), dw, multiple_hits=False, return_locations=True)
    img = (90 + 50 * (np.floor(u / 23) % 2) + 30 * np.sin(v / 17)).ravel(); st = tri < nh; L = loc[st]
    quader = (L[:, 0] > 1.7) & (((np.floor(L[:, 2] / 0.6)) % 2 == 0) | (L[:, 0] > 2.05))               # Eckquader an der Hausecke neben dem Zylinder
    img[ri[st]] = np.where(quader, 60, 222); img[ri[~st]] = 214 - 6 * ((np.floor(loc[~st][:, 2] / 0.5) % 2))
    kam.append((c, C, np.clip(img.reshape(H5, W5) + rng.normal(0, 5, (H5, W5)), 0, 255).astype(np.uint8)))
teile = [dict(poly=np.array([[-4.7, -6.9], [2.3, -6.9], [2.3, -0.9], [-4.7, -0.9]]), z_traufe=14.0, z_first=16.0),         # "LoD2" Hauptkoerper
         dict(poly=np.array([[X5 + 1.35 * math.cos(t), Y5 + 1.35 * math.sin(t)] for t in np.linspace(0, math.pi, 13)] + [[-1.35, -0.9], [1.35, -0.9]]), z_traufe=8.0, z_first=8.0)]
zs5 = list(np.round(np.arange(0.75, ZT5, 0.5), 2)); start5 = (X5 + 0.25, Y5 + 0.2, 1.5); rad = RU.SUCHE_R[1] * start5[2] + RU.SUCHE_MITTE + RU.ZONE_RAND
def messen(it, nm, eg):
    bilder = []; IK = RU.Innenkarte(it, nm, start5[0], start5[1], RU.SUCHE_R[1] * start5[2] + RU.SUCHE_MITTE + 0.3, zs5, eg)
    for c, C, im in kam:
        B = RU.Bild(c, im, (0, 0, W5, H5), FO.projektion); B.Cxy = C[:2]; B.C = C; B.sperre = RU.Sperrkarte(it, nm, c, C, (0, 0, W5, H5), eg); B.sperre.innen = IK
        B.hinter_nah = RU.HINTERGRUND_NAH * start5[2]; bilder.append(B)
    return RU.vermessen(bilder, start5, zs5)
erg_u, erg_s = [], []
for (dx, dy, rv) in ((0.0, 0.2, R5 + 0.25), (0.0, -0.2, R5 - 0.1)):
    vorm = trimesh.creation.cylinder(radius=rv, height=ZT5, sections=48); vorm.apply_translation([X5 + dx, Y5 + dy, ZT5 / 2]); stl = haus.union(vorm)
    H_ = dict(kasten=[-2, -2, 0.0, 2.5, 2.5, ZT5], kreis=dict(x=X5 + dx, y=Y5 + dy, r=rv), profil=None, kreis_wolke=None)
    mu = RU.verdecker_unabhaengig(stl, teile, start5[0], start5[1], rad, ZT5 + 3.0)
    Uu = messen(mu.ray, np.asarray(mu.face_normals), ()); Us = messen(stl.ray, np.asarray(stl.face_normals), RU.eigenkoerper(H_))
    erg_u.append(Uu); erg_s.append(Us)
    print(f"    Vormodell {dx:+.1f}/{dy:+.1f} r {rv:.2f}: unabhaengig x {Uu['x']} y {Uu['y']} r {Uu['r']} | alter Weg (stl) x {Us['x']} y {Us['y']} r {Us['r']}")
du = math.hypot(erg_u[0]["x"] - erg_u[1]["x"], erg_u[0]["y"] - erg_u[1]["y"]); dru = abs(erg_u[0]["r"] - erg_u[1]["r"])
pruef(du <= 0.03 and dru <= 0.03, f"unabhaengig: beide Vormodelle gleich (Mitte {du:.3f}, r {dru:.3f} <= 0,03)")
for Uu in erg_u:
    pruef(math.hypot(Uu["x"] - X5, Uu["y"] - Y5) <= 0.08 and abs(Uu["r"] - R5) <= 0.05, f"unabhaengig wahr: x {Uu['x']} y {Uu['y']} r {Uu['r']} (wahr {X5}/{Y5} r {R5})")
mz = RU.verdecker_unabhaengig(stl, teile, start5[0], start5[1], rad, ZT5 + 3.0); cz = mz.triangles_center
pruef(not ((np.hypot(cz[:, 0] - (X5 + dx), cz[:, 1] - (Y5 + dy)) < rv + 0.05) & (np.hypot(cz[:, 0] - (X5 + dx), cz[:, 1] - (Y5 + dy)) > rv - 0.05) & (cz[:, 1] > -0.8) & (cz[:, 2] < ZT5 - 0.1)).any(),
      "Verdecker 'unabhaengig' enthaelt keine Vormodell-Mantelflaeche")

# ---- D) Lagequellen + Tor ----
print("D) Lagequellen (LoD2-Bogen, Fotokanten-Ring) und achse_tor")
lk = RU.lod2_kreis(teile, 0.1, 0.3)
pruef(lk is not None and math.hypot(lk["x"] - X5, lk["y"] - Y5) <= 0.03 and abs(lk["r"] - 1.35) <= 0.03, f"lod2_kreis aus dem Bogen: {lk} (wahr {X5}/{Y5} r 1,35; gerade Anschlusskanten zaehlen nicht)")
t = np.radians(np.linspace(-30, 120, 80)); KP = np.c_[0.4 + 1.6 * np.cos(t), -0.3 + 1.6 * np.sin(t), np.full(80, 10.0)] + np.random.default_rng(3).normal(0, 0.01, (80, 3))
KP = np.vstack([KP, np.c_[np.random.default_rng(4).uniform(-2, 2.5, (40, 2)), np.full(40, 10.0)]])
kk = RU.kanten_kreis(KP.astype(np.float32), 0.5, 0.0, 1.5, 9.5, 10.5)
pruef(kk is not None and math.hypot(kk["x"] - 0.4, kk["y"] + 0.3) <= 0.05 and abs(kk["r"] - 1.6) <= 0.05, f"kanten_kreis Ring 150 Grad + Ausreisser: {kk}")
P_ = dict(x=1.0, y=2.0, r=1.5)
T1 = RU.achse_tor(P_, dict(x=0.01, y=0.01, r=0.01), dict(stl=dict(x=1.02, y=2.01, r=1.51)), dict(wolke=dict(x=1.3, y=2.1, r=1.6)))
T2 = RU.achse_tor(P_, dict(x=0.01, y=0.01, r=0.01), dict(stl=dict(x=1.0, y=2.2, r=1.7)), dict(wolke=dict(x=1.3, y=2.1, r=1.6)))
T3 = RU.achse_tor(P_, dict(x=0.01, y=0.01, r=0.01), {}, dict(wolke=dict(x=1.9, y=2.1, r=1.6), lod2_bogen=dict(x=1.0, y=2.7, r=1.5)))
pruef((T1["status"], T2["status"], T3["status"]) == ("gruen", "warnung", "rot"), f"achse_tor gruen/warnung/rot: {T1['status']}/{T2['status']}/{T3['status']}")

print(("OK" if not fehler else "FEHLER") + " rund_achse_unabhaengig" + ("" if not fehler else ": " + "; ".join(fehler)))
sys.exit(0 if not fehler else 1)
