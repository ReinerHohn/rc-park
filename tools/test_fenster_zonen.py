#!/usr/bin/env python3
"""test_fenster_zonen.py - SEHEN FUER JEDES FEATURE: jedes gebaute Fenster hat eine eigene Messzone (30.11.2026, Befund 1130a).
Befund: Fenster/Schlitze (audit/fenster_bau.json) lagen in keiner Zone von endmodell_tor und waren kein Bauteil in abdeckung_bauteile - die Rueckprojektion
konnte je Fenster weder 'fehlt' noch 'erfunden' sagen, der Bestandsschutz in schlitze_wandbild landete immer bei 'kein Urteil'.
Proben (synthetisch, ohne GPU):
  1. endmodell_tor.zonen_ableiten: je Fenster eine Wandkasten-Zone (Rahmen o/d/n der Fassade, Rand, Kasten ohne Rand im Feld 'kasten'), auch Schlitz 0,32 x 0,18 m.
  2. abdeckung_bauteile: jedes Fenster ist ein Bauteil, seine Zone deckt es; ohne Messung ROT 'nicht gemessen', mit >= 3 Fotos gemessen.
  3. schlitze_wandbild.rueckprojektion_laden liest die Zone (Kasten + Fassade) aus dem Endmodell-Bericht, bestand_schutz meldet ihr Urteil statt 'kein Urteil';
     Befund 'erfunden' -> Verwurf erlaubt.
Aufruf: python3 tools/test_fenster_zonen.py (venv mit numpy/scipy; < 5 s).
"""
import sys, os, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
import endmodell_tor as ET, abdeckung_bauteile as AB, schlitze_wandbild as SW
n_ok = 0


def ok(b, t):
    global n_ok
    if not b: print("FEHLER:", t); sys.exit(1)
    n_ok += 1; print("    ok", t)


od = temp_ordner("fenster_zonen_"); os.makedirs(os.path.join(od, "audit"))
FB = {"f01": dict(o=[-7.94, 14.90], d=[0.044, -0.999], n=[-0.999, -0.044], fenster=[
          dict(u0=2.499, u1=2.869, z0=33.917, z1=34.787, tiefe=0.12, quelle="schlitze_wandbild"),
          dict(u0=-0.661, u1=0.299, z0=23.057, z1=24.597, tiefe=0.12, quelle="nischen_fenster")]),
      "f03": dict(o=[-1.55, 21.22], d=[0.999, 0.041], n=[-0.041, 0.999], fenster=[dict(u0=4.165, u1=4.482, z0=19.571, z1=19.751, quelle="schlitze_wandbild")])}
json.dump(FB, open(os.path.join(od, "audit", "fenster_bau.json"), "w"))
bbox, ztop = (-10.0, 7.0, 6.0, 25.0), 52.8

# 1. Zonen
Z = ET.zonen_ableiten(od, None, bbox, ztop)
fz = {z: e for z, e in Z.items() if z.startswith("fenster_")}
ok(len(fz) == 3, f"je gebautem Fenster eine Zone: {sorted(fz)}")
e = [v for v in fz.values() if v["kasten"]["z0"] == 33.917][0]
ok(e["fassade"] == "f01" and e["geo"]["art"] == "fassade" and e["geo"]["n"] == FB["f01"]["n"] and abs(e["geo"]["u0"] - (2.499 - ET.FENSTER_RAND)) < 1e-9,
   "Wandkasten im Rahmen der Fassade (o/d/n aus fenster_bau.json), Rand um den Kasten")
ok(e["geo"]["w0"] < -0.12 < 0 < e["geo"]["w1"], "Tiefe: Laibung hinter der Wandebene, Gewaende davor")
ok(any(v["kasten"]["z1"] - v["kasten"]["z0"] < 0.2 for v in fz.values()), "auch der Schlitz 0,32 x 0,18 m hat eine Zone")

# 2. Abdeckung
B = [b for b in AB.bauteile(od, bbox, ztop) if b["name"].startswith("fenster_")]
ok(len(B) == 3, "jedes Fenster ist ein Bauteil der Abdeckung")
U = AB.urteilen(B, Z, {})
ok(all(x["urteil"] == "ROT" and "nicht gemessen" in x["befunde"] and x["zonen"] for x in U["bauteile"]), "ohne Messung: ROT 'nicht gemessen', aber eine Zone deckt es")
U = AB.urteilen(B, Z, {z: dict(f1=0.7, n=4) for z in fz})
ok(all(x["urteil"] != "ROT" and x["zone"].startswith("fenster_") for x in U["bauteile"]), "mit >= 3 Fotos gemessen in der eigenen Fensterzone")

# 3. Bestandsschutz liest das Urteil der Fensterzone
zs = sorted(fz)
bericht = dict(zonen={z: dict(urteil="BELEGT", befunde=(["erfunden"] if fz[z]["kasten"]["z0"] == 33.917 else []), fassade=fz[z]["fassade"], kasten=fz[z]["kasten"]) for z in zs})
p = os.path.join(od, "endmodell_tor.json"); json.dump(bericht, open(p, "w"))
rp = SW.rueckprojektion_laden(p)
ok(len(rp) == 3, f"rueckprojektion_laden: {len(rp)} Fensterzonen mit Kasten")
best = [dict(familie="fenster", fassade="f01", u0=2.50, u1=2.87, z0=33.92, z1=34.79), dict(familie="fenster", fassade="f03", u0=4.165, u1=4.482, z0=19.571, z1=19.751)]
k1 = dict(u0=2.449, u1=2.789, z0=33.747, z1=34.567)                         # Kandidat 1130a f01 z 34,3
bs = SW.bestand_schutz(k1, "f01", best, rp)
ok(bs and bs["erfunden"] and "kein Urteil" not in bs["rueckprojektion"], f"f01 z 34,3: Urteil der Fensterzone statt 'kein Urteil' ({bs and bs['rueckprojektion']})")
bs3 = SW.bestand_schutz(dict(u0=4.17, u1=4.48, z0=19.57, z1=19.75), "f03", best, rp)
ok(bs3 and not bs3["erfunden"] and "BELEGT" in bs3["rueckprojektion"], "Schlitz f03 0,32 x 0,18 m: Zone (ohne Rand) zugeordnet, BELEGT")
print(f"ALLE {n_ok} PROBEN BESTANDEN")
