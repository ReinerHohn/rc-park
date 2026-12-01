#!/usr/bin/env python3
"""test_zylinder_oeffnung_mass.py - synthetisch, CPU, Sekunden (30.11.2026, Befund Tuer f04 Schwabentor auf dem runden Treppenturm: Kette F1 0,11-0,28, V3 0,378,
ebene Orthos zeigen die Tuer nicht -> kein Fotomass). Verwandt: test_loch_gewaende.py (ebene Waende), test_galerie_punkte.py.
  1. messen: Abwicklung mit Putz (hell), Sandstein-Gewaende (mittel), Tuerblatt (dunkel) -> Loch- und Gewaendekanten +-2 Zellen, Oberkanten.
  2. messen: linke Haelfte ungesehen (Schraegfoto) -> rechte Kanten trotzdem, linke None (nicht geraten).
  3. frontal: Kanten aus Fotos mit Blickwinkel tan -0,8..1,2, Flaeche 0,30 m hinter dem Kreis (az = a - dr*tan/g) + 2 Ausreisser (Schild) -> Lage +-0,3 Grad,
     dr +-0,03 m; ROTE PROBE: Median ohne Blickwinkel (alter Weg Mehrheit) liegt bei schiefer Fotoverteilung > 1 Grad daneben.
  4. bauteile.zylinder_tuer_spaet: Zylinder r 1,6 -> Loch (Blatt r 1,35) und Gewaende (Stirn r 1,65) im Schnitt z 1,2; OHNE_ZYLINDER_TUER=1 = voller Zylinder (rote Probe);
     ungueltiger Eintrag -> nicht gebaut + Beleg nicht_gebaut.
  5. --art schlitz: schlitze() je Abwicklung, schlitze_buendeln je Ort (>= 3 Fotos und EINIG, Naht +-180), bauteile.zylinder_schlitze_spaet (rote Probe OHNE_ZYLINDER_SCHLITZE=1)."""
import os, sys, json, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import zylinder_oeffnung_mass as Z

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

# 1. messen
c = 0.01; nz, nu = 380, 330; zz = 3.6 - (np.arange(nz) + 0.5) * c
B = np.full((nz, nu, 3), 200, np.uint8); rng = np.random.default_rng(1)
gl, gr, go = 80, 225, int((3.6 - 2.75) / c); il, ir, io, iu = 108, 195, int((3.6 - 2.40) / c), int((3.6 - 0.33) / c)
B[go:, gl:gr] = 80; B[io:iu, il:ir] = 30; B[iu:] = 60
B = np.clip(B.astype(int) + rng.normal(0, 4, B.shape), 0, 255).astype(np.uint8); ges = np.ones((nz, nu), bool)
m, grund = Z.messen(B, ges, c, zz)
pruef(m is not None and abs(m["il"] - il) <= 2 and abs(m["ir"] - (ir - 1)) <= 2 and abs(m["io"] - io) <= 2, f"1. Lochkanten {m and (m['il'], m['ir'], m['io'])}, Soll {il}, {ir - 1}, {io} ({grund})")
pruef(m is not None and m["gl"] is not None and m["gr"] is not None and abs(m["gl"] - (gl - 1)) <= 2 and abs(m["gr"] - gr) <= 2 and m["go"] is not None and abs(m["go"] - (go - 1)) <= 2,
      f"1. Gewaendekanten {m and (m['gl'], m['gr'], m['go'])}, Soll {gl - 1}, {gr}, {go - 1}")
# 2. linke Haelfte ungesehen
g2 = ges.copy(); g2[:, :150] = False; B2 = B.copy(); B2[:, :150] = 0
m2, _ = Z.messen(B2, g2, c, zz)
pruef(m2 is not None and m2["il"] is None and m2["ir"] is not None and abs(m2["ir"] - (ir - 1)) <= 2, f"2. Schraegfoto: links {m2 and m2['il']} (Soll None), rechts {m2 and m2['ir']}")
# 3. frontal
r = 1.665; g = np.pi / 180 * r; a_soll, dr_soll = -14.0, -0.30
tans = np.array([-0.8, -0.55, 0.1, 0.35, 0.36, 0.72, 0.86, 0.87, 0.88, 1.18, 1.2])
w = a_soll - dr_soll * tans / g + rng.normal(0, 0.15, len(tans)); w[3] += 6.0; w[8] -= 5.0
a_, st = Z.frontal(list(zip(w, tans)), r)
pruef(a_ is not None and abs(a_ - a_soll) < 0.3 and st.get("dr") is not None and abs(st["dr"] - dr_soll) < 0.03, f"3. frontal: Lage {a_ and round(a_, 2)} (Soll {a_soll}), dr {st.get('dr')} (Soll {dr_soll}), {st}")
m_alt, _ = Z.mehrheit(list(w))
pruef(m_alt is None or abs(m_alt - a_soll) > 1.0, f"3. ROTE PROBE Mehrheit ohne Blickwinkel: {m_alt and round(m_alt, 2)} (> 1 Grad daneben)")

# 4. Bau
from manifold3d import Manifold as M
import bauteile as BT
def voll_bei(km, x, y, z):
    import trimesh
    t = km.to_mesh(); tm = trimesh.Trimesh(np.asarray(t.vert_properties)[:, :3], np.asarray(t.tri_verts), process=False); return bool(tm.contains([[x, y, z]])[0])
zyl = M.cylinder(4.0, 1.6, 1.6, 96).translate((10.0, 20.0, 0.0))
oe = dict(art="tuer", rund_id="rund0", gueltig=True, gestalt_quelle=dict(id="fm:test", werkzeug="zylinder_oeffnung_mass", art="foto", n_fotos=5), az_frontal=0.0,
          y0=-0.45, y1=0.40, z0=0.3, z1=2.4, g_y0=-0.67, g_y1=0.67, g_z1=2.75, r_blatt=1.35, r_gewaende=1.65)
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td, "zylinder_oeffnungen.json"); json.dump(dict(achse=[10.0, 20.0], oeffnungen=[oe]), open(p, "w"))
    k, bel = BT.zylinder_tuer_spaet(zyl, p)
    pruef(not voll_bei(k, 11.45, 20.0, 1.2) and voll_bei(k, 11.30, 20.0, 1.2), f"4. Loch bis Blatt r 1,35: r 1,45 leer, r 1,30 voll")
    pruef(voll_bei(k, 11.58, 20.4, 1.2) and not voll_bei(k, 11.447, 20.75, 1.2) and not voll_bei(zyl, 11.58, 20.4, 1.2), "4. Gewaende-Stirn: r 1,63 bei y 0,4 voll (Zylinder allein leer), bei y 0,75 leer")
    pruef(len(bel) == 1 and bel[0].get("gestalt_quelle", {}).get("id") == "fm:test", f"4. Beleg mit gestalt_quelle ({bel and bel[0].get('element')})")
    os.environ["OHNE_ZYLINDER_TUER"] = "1"; k0, _ = BT.zylinder_tuer_spaet(zyl, p); del os.environ["OHNE_ZYLINDER_TUER"]
    pruef(voll_bei(k0, 11.45, 20.0, 1.2), "4. ROTE PROBE OHNE_ZYLINDER_TUER=1: kein Loch (alter Stand)")
    json.dump(dict(achse=[10.0, 20.0], oeffnungen=[dict(oe, gueltig=False, y0=None, gestalt_quelle=None)]), open(p, "w"))
    k2, bel2 = BT.zylinder_tuer_spaet(zyl, p)
    pruef(voll_bei(k2, 11.45, 20.0, 1.2) and bel2 and bel2[0].get("rolle") == "nicht_gebaut", "4. ungueltig -> nicht gebaut + Beleg nicht_gebaut")

# 5. Schlitzfenster (30.11.2026 Blindpruefung Nr. 7: Treppentuermchen ohne Schlitze): schlitze() findet 2 Schlitze, nicht den breiten Fleck/Verdeckungsrand;
#    schlitze_buendeln: Ort aus 4 von 5 Fotos gilt, Fund aus 1 Foto (Draht) nicht; Naht +-180 = ein Ort; Bau schneidet radial, OHNE_ZYLINDER_SCHLITZE=1 = rote Probe
B5 = np.full((600, 400, 3), 210, np.uint8); B5[100:180, 50:65] = 25; B5[300:420, 250:268] = 25; B5[450:520, 100:250] = 25; g5 = np.ones((600, 400), bool); g5[:, 380:] = False; B5[200:300, 370:379] = 25
zz5 = 6.0 - (np.arange(600) + 0.5) * c; S5 = Z.schlitze(B5, g5, c, zz5)
pruef(len(S5) == 2 and abs(S5[0]["b"] - 0.15) < 0.02 and abs(S5[1]["z1"] - 3.0) < 0.02, f"5. zwei Schlitze (breiter Fleck + Rand am Ungesehenen nicht): {[(round(f['b'], 2), round(f['z0'], 2), round(f['z1'], 2)) for f in S5]}")
funde = [(f"f{i}", 30.0 + 0.3 * i, 0.2 * i - 0.4, 0.15, 4.2, 5.0) for i in range(4)] + [("f9", 80.0, 0.0, 0.1, 2.0, 2.5)]
gb = lambda n, az_, z_: True; gb.fotos = ["f0", "f1", "f2", "f3", "f9"]
O5 = Z.schlitze_buendeln(funde, gb, 1.6)
pruef(sum(o["gueltig"] for o in O5) == 1 and O5[0]["gueltig"] and abs(O5[0]["azimut"] - 30.5) < 1.5 and O5[0]["n_fotos"] == 4, f"5. Buendel: 1 gueltig (4/5 Fotos), Draht-Fund verworfen: {[(o['azimut'], o['n_fotos'], o['gueltig']) for o in O5]}")
gw = lambda n, az_, z_: True; gw.fotos = ["w0", "w1", "w2", "w3"]
Ow = Z.schlitze_buendeln([(f"w{i}", (178.5 + 0.8 * i + 180.0) % 360.0 - 180.0, 0.0, 0.15, 6.0, 6.4) for i in range(4)], gw, 1.6)
pruef(len(Ow) == 1 and Ow[0]["gueltig"] and abs(abs(Ow[0]["azimut"]) - 179.7) < 1.0, f"5. Naht +-180: Funde bei 178,5..-179,1 Grad = EIN Ort ({[(o['azimut'], o['n_fotos']) for o in Ow]})")
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td, "zylinder_schlitze.json")
    json.dump(dict(achse=[10.0, 20.0], radius=1.6, rund_id="rund0", oeffnungen=[dict(O5[0], azimut=0.0, z0=1.0, z1=2.0, gestalt_quelle=dict(id="fm:t5"))] + O5[1:]), open(p, "w"))
    k5, bel5 = BT.zylinder_schlitze_spaet(zyl, p)
    pruef(not voll_bei(k5, 11.5, 20.0, 1.5) and voll_bei(k5, 11.2, 20.0, 1.5) and voll_bei(k5, 11.5, 20.2, 1.5) and len(bel5) == 1, "5. Schlitz radial bis r 1,30 geschnitten, daneben voll, 1 Beleg")
    os.environ["OHNE_ZYLINDER_SCHLITZE"] = "1"; k6, _ = BT.zylinder_schlitze_spaet(zyl, p); del os.environ["OHNE_ZYLINDER_SCHLITZE"]
    pruef(voll_bei(k6, 11.5, 20.0, 1.5), "5. ROTE PROBE OHNE_ZYLINDER_SCHLITZE=1: kein Schlitz")

if FEHLER: print("FEHLER test_zylinder_oeffnung_mass:", len(FEHLER)); sys.exit(1)
print("    ok test_zylinder_oeffnung_mass")
