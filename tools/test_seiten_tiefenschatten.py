#!/usr/bin/env python3
"""test_seiten_tiefenschatten.py - SICHTBLATT ZEIGT VEKTORSCHICHT-RELIEF (26.11.2026, tools/seiten_audit.tiefen_streiflicht).
Anlass: Lauf 1122zj, audit/seiten.jpg zeigte auf Nord/Sued/West kein Wandrelief, keine Uhr, keine Bogen-Umrandung - Verdacht Relief verloren. Ursache war das
BILD, nicht das STL: relief_einsatz baut seit 26.11. Hoehenschichten (Deckflaechen parallel zur Wand, Flanken senkrecht); in der exakt frontalen Ortho-Ansicht
haben alle Deckflaechen dieselbe Normale und die Flanken 0 Pixel -> einfarbig. Tiefenbild-Gegenprobe: Relief im STL vollstaendig (Hochpass > 1 cm auf ~10 %
der Seitenflaeche wie im Bestand 25.11.). CPU (trimesh-Strahlen statt GPU-Raster), < 60 s. Werte sind Testgeometrie, keine Objektmasse.
  1 ROTE PROBE   echter relief_einsatz-Koerper (Vektorschichten) mit der alten Flaechenschattierung: Wandflaeche nahezu einfarbig (Relief unsichtbar).
  2 TAUSCHTEST   mit Streiflicht: Vektorschichten und Zellraster (OHNE_RELIEF_KONTUR-Weg, kontur=False) gleich gut sichtbar (Kontrast-Verhaeltnis 0,5..2),
                 Quader und Scheibe an der Stelle sichtbar.
  3 NEUTRAL      ebene schraege Flaeche (Dach) und leere Pixel unveraendert; grosser Sprung (Silhouette > STREIF_MAX) ohne Scheinlicht im Saum.
  4 STUFE        synthetische 2-cm-Stufe: Kante hebt sich um >= 30 Grauwerte ab, Licht von oben links (Oberkante hell, Unterkante dunkel)."""
import sys, os
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
import relief_einsatz as RE, seiten_audit as SA
import trimesh, shutil

F = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: F.append(text)

PX = 0.02; BP = 0.03                                                     # Relief-Raster / Bildpixel (Sichtblatt hat ~6 cm, hier feiner fuer kleine Testwand)


def relief(td):
    W, H = 150, 100; jj, ii = np.meshgrid(np.arange(W), np.arange(H)); u = 0.1 + (jj + .5) * PX; z = (H - 1 - ii + .5) * PX
    quader = (np.abs(u - 1.0) < 0.35) & (np.abs(z - 1.0) < 0.25); scheibe = np.hypot(u - 2.3, z - 1.1) < 0.4
    rel = 0.04 * quader + 0.07 * scheibe
    f = os.path.join(td, "r.npz"); np.savez(f, rel=rel.astype(np.float32), a=np.array([0.0, 0.0]), t=np.array([1.0, 0.0]), n=np.array([0.0, -1.0]), u0=0.1, z0=0.0, px=PX); return f


def bild(m, streif):
    """Frontale Ortho-Ansicht (Blick +y) wie seiten_audit.ortho_schnell, aber per trimesh-Strahl: Flaechenschattierung, optional Streiflicht. -> (Bild, Tiefe)."""
    M = m.to_mesh(); T = trimesh.Trimesh(np.asarray(M.vert_properties)[:, :3].astype(float), np.asarray(M.tri_verts), process=False)
    us = np.arange(0.2, 3.0, BP); zs = np.arange(1.9, 0.1, -BP); U, Z = np.meshgrid(us, zs)
    o = np.c_[U.ravel(), np.full(U.size, -5.0), Z.ravel()]; d = np.tile([0.0, 1.0, 0.0], (U.size, 1))
    tri, ray, loc = T.ray.intersects_id(o, d, multiple_hits=False, return_locations=True)
    dep = np.full(U.size, np.inf); fid = np.full(U.size, -1); dep[ray] = loc[:, 1] + 5.0; fid[ray] = tri
    dep = dep.reshape(U.shape); fid = fid.reshape(U.shape); img = np.full(U.shape, 235, np.uint8); tr = fid >= 0
    lit = np.clip(np.asarray(T.face_normals) @ np.array([0.35, -0.45, 0.82]), 0, 1); img[tr] = (70 + 170 * (0.25 + 0.75 * lit[fid[tr]])).astype(np.uint8)
    if streif: img = SA.tiefen_streiflicht(img, np.where(tr, dep, np.nan))
    return img, (U, Z)


def kontrast(img, sel):
    """Mittlerer Betrag der Grauwert-Nachbardifferenz im Bereich sel (Kanten sichtbar = gross; einfarbig = 0)."""
    g = img.astype(float); dx = np.abs(np.diff(g, axis=1))[:-1, :]; dy = np.abs(np.diff(g, axis=0))[:, :-1]; s = sel[:-1, :-1]
    return float(dx[s].mean() + dy[s].mean())


td = temp_ordner("test_seiten_tiefenschatten_")
try:
    f = relief(td)
    mk = RE.koerper(f, tiefe=0.05, kontur=True, rand_auslauf=False); mr = RE.koerper(f, tiefe=0.05, kontur=False, rand_auslauf=False)
    ak, (U, Z) = bild(mk, False); ar, _ = bild(mr, False); nk, _ = bild(mk, True); nr, _ = bild(mr, True)
    rand = (np.hypot(np.minimum(np.abs(U - 0.65), np.abs(U - 1.35)), 0) < 0.05) & (np.abs(Z - 1.0) < 0.2)       # senkrechte Quaderkanten
    rand |= (np.abs(np.hypot(U - 2.3, Z - 1.1) - 0.4) < 0.05)                                                    # Scheibenrand
    ka, kr_a, kn, kr_n = kontrast(ak, rand), kontrast(ar, rand), kontrast(nk, rand), kontrast(nr, rand)
    pruef(ka < 2.0, f"1 ROTE PROBE alte Schattierung, Vektorschichten: Kantenkontrast {ka:.2f} Grauwerte (Relief unsichtbar; Zellraster {kr_a:.2f})")
    pruef(kn >= 10 and 0.5 <= kn / max(kr_n, 1e-9) <= 2.0, f"2 TAUSCHTEST Streiflicht: Vektorschichten {kn:.1f}, Zellraster {kr_n:.1f} (Verhaeltnis {kn / max(kr_n, 1e-9):.2f}, Soll 0,5..2)")
    flach = (np.abs(U - 1.7) < 0.15) & (np.abs(Z - 0.5) < 0.15)
    pruef(kontrast(nk, flach) < 1.0 and np.abs(nk[flach].astype(int) - ak[flach].astype(int)).max() <= 1, f"2 glatte Wand bleibt glatt (Kontrast {kontrast(nk, flach):.2f})")
    # 3 neutral: schraege Ebene (Dach, 5 cm/px), leere Pixel, grosser Sprung
    yy, xx = np.mgrid[0:60, 0:80]; D = 100.0 + 0.05 * yy + 0.02 * xx; im0 = np.full(D.shape, 150, np.uint8)
    r3 = SA.tiefen_streiflicht(im0, D); pruef(np.abs(r3.astype(int) - 150).max() <= 1, f"3 schraege Ebene unveraendert (max {np.abs(r3.astype(int) - 150).max()})")
    D2 = D.copy(); D2[:, :20] = np.inf; D2[:, 50:] += 1.5; r4 = SA.tiefen_streiflicht(im0, D2)
    pruef((r4[:, :20] == 150).all() and np.abs(r4.astype(int) - 150).max() <= 1, f"3 Leere + Sprung 1,5 m ohne Scheinlicht (max {np.abs(r4.astype(int) - 150).max()})")
    # 4 Stufe 2 cm: erhabenes Feld; Oberkante (zum Licht) hell, Unterkante dunkel
    D5 = np.full((60, 80), 100.0); D5[20:40, 20:60] -= 0.02; r5 = SA.tiefen_streiflicht(im0, D5).astype(int) - 150
    pruef(r5[19, 30:50].max() >= 30 and r5[39, 30:50].min() <= -30 and np.abs(r5[5:12, 5:15]).max() <= 1,
          f"4 Stufe 2 cm: Oberkante {r5[19, 30:50].max():+d}, Unterkante {r5[39, 30:50].min():+d}, Flaeche {np.abs(r5[5:12, 5:15]).max()}")
finally:
    shutil.rmtree(td, ignore_errors=True)
print("ALLE OK" if not F else f"{len(F)} FEHLER"); sys.exit(1 if F else 0)
