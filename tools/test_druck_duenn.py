#!/usr/bin/env python3
"""test_druck_duenn.py - DRUCKBARKEIT Hohlwand + Spitze (30.11.2026, Blindpruefer Befund 6 und 17), synthetisch, venv-seg (manifold3d, trimesh, shapely).

  1. Hohlkasten 4 x 4 x 4 m (aushoehlen, Wand WAND_MM 1,2 mm H0), Fenster durchgebrochen, DANACH Fugen 0,8 mm breit / 0,7 mm tief eingeschnitten
     (wie spaete Fugen/Relief-Schnitte) -> druck_duenn ROT, wenn mindestwand aus (OHNE_MINDESTWAND=1 = rote Probe).
  2. Gleich mit mindestwand (stl_schreiben) -> druck_duenn GRUEN; Aussenseite unveraendert (Material nur im Hohlraum ergaenzt), Fenster noch offen, 1 Koerper.
  3. Fenster zugesetzt -> entlueften bohrt Schacht -> mindestwand haelt den Schacht offen (kein eingeschlossener Hohlraum = 1 Flaechenkoerper).
  4. Spitze: spitze_stumpf liefert Kopfradius >= MINMM/2 x SCALE; laterne-Nadel endet nicht unter dem Druckradius.
rc 0 = alle bestanden, 1 = Fehler.
"""
import os, sys
os.environ.setdefault("SCALE", "87"); os.environ.setdefault("MINMM", "0.8")
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np, trimesh
import bauteile as BT, druck_duenn as DD, pfade
from manifold3d import Manifold as M

F = []
def pruef(ok, txt): print(("  ok  " if ok else "  FEHLER ") + txt); (None if ok else F.append(txt))

K = 1000.0 / 87.0; D = 1.2 * 87 / 1000.0
T = pfade.temp_ordner("druck_duenn_")


def kasten(fenster_zu=False):
    BT.DURCH.clear(); BT.HOHL.clear()
    k = M.cube((4.0, 4.0, 4.0))
    fen = M.cube((0.8, 1.0, 1.2)).translate((1.6, -0.5, 1.4))               # Fenster in der Wand y = 0
    k, n_off, _ = BT.aushoehlen(k, d=D, schnitte=[fen], fenster=[], min_m3=0.1)
    if fenster_zu: k = k + M.cube((0.8, D, 1.2)).translate((1.6, 0.0, 1.4))
    for z in (0.5, 1.0, 3.0, 3.5):                                           # spaete Fugen 0,8 mm breit, 0,7 mm tief (H0) in Wand x = 0
        k = k - M.cube((0.7 * 87 / 1000.0, 3.0, 0.8 * 87 / 1000.0)).translate((-0.01, 0.5, z))
    return k, n_off


def schreiben(k, name, ohne):
    os.environ["MIT_MINDESTWAND"] = "0" if ohne else "1"   # 03.12.: mindestwand nur noch auf Wunsch (Standard aus)
    p = os.path.join(T, name); BT.stl_schreiben(k.scale((K, K, K)), p); return p


k, n_off = kasten(); pruef(n_off == 1, f"Aufbau: Fenster offen ({n_off})")
p_rot = schreiben(k, "rot.stl", True); S_rot = DD.duenne_stellen(trimesh.load(p_rot, force="mesh"), 0.8, 2.0)
pruef(len(S_rot) > 0, f"1. ROTE PROBE ohne mindestwand: {len(S_rot)} duenne Querschnittstellen (soll > 0)")
k, _ = kasten(); p_gr = schreiben(k, "gruen.stl", False); m_gr = trimesh.load(p_gr, force="mesh"); m_rot = trimesh.load(p_rot, force="mesh")
S_gr = DD.duenne_stellen(m_gr, 0.8, 2.0)
pruef(len(S_gr) == 0, f"2. mit mindestwand: {len(S_gr)} duenne Stellen (soll 0) {[s['mitte'] for s in S_gr[:3]]}")
pruef(np.allclose(m_gr.bounds, m_rot.bounds, atol=1e-3), "2. Aussenmass unveraendert")
pruef(m_gr.volume > m_rot.volume + 1.0 and m_gr.volume - m_rot.volume < 0.05 * m_rot.volume, f"2. Material nur ergaenzt: +{m_gr.volume - m_rot.volume:.1f} mm3")
P = np.array([[2.0 * K, -5.0, 2.0 * K]]); loc, _, _ = m_gr.ray.intersects_location(P, np.array([[0.0, 1.0, 0.0]]))
pruef(len(loc) == 0 or loc[:, 1].min() > (4.0 - D) * K - 0.5, f"2. Fenster bleibt Durchbruch (erster Treffer y {loc[:, 1].min() if len(loc) else None})")
pruef(len(m_gr.split(only_watertight=False)) == 1, f"2. ein Koerper ({len(m_gr.split(only_watertight=False))})")

k, _ = kasten(fenster_zu=True); k, bel = BT.entlueften(k); pruef(len(BT.HOHL.get("schaechte", [])) == 1, f"3. Aufbau: Entlueftungsschacht gebohrt ({len(BT.HOHL.get('schaechte', []))})")
m3 = trimesh.load(schreiben(k, "zu.stl", False), force="mesh")
pruef(len(m3.split(only_watertight=False)) == 1, f"3. Schacht offen nach mindestwand: {len(m3.split(only_watertight=False))} Flaechenkoerper (soll 1)")

r_min = 0.4 * 87 / 1000.0
pts = np.array(BT.spitze_stumpf([0.0, 0.0], [10.0, 0.5], 12.0)); r_ = np.hypot(pts[:, 0], pts[:, 1])
pruef(r_.min() >= r_min - 1e-6 and pts[:, 2].max() <= 12.0 + 1e-9, f"4. Spitzenstumpf Radius {r_.min():.4f} m >= {r_min:.4f}")
lk, _ = BT.laterne(achse=[0.0, 0.0], n=8, phase_grad=0.0, r_pfosten=1.0, b_pfosten=0.15, z_fuss=0.0, z_pfosten_oben=2.0,
                   krempe=dict(z_kante=2.2, r_kante=1.3, dicke=0.1), haube=[(2.3, 1.1), (3.0, 0.4), (3.5, 0.1)], nadel=(5.0, 0.03))
mm_ = lk.to_mesh(); V = np.asarray(mm_.vert_properties)[:, :3]; top = V[V[:, 2] > V[:, 2].max() - 1e-6]
pruef(np.hypot(top[:, 0], top[:, 1]).max() >= r_min - 1e-4, f"4. Nadelkopf Radius {np.hypot(top[:, 0], top[:, 1]).max():.4f} m >= {r_min:.4f} (vorher 0,6 x Nadel = 0,021)")

print("test_druck_duenn:", "alle Pruefungen bestanden" if not F else f"{len(F)} FEHLER"); sys.exit(1 if F else 0)
