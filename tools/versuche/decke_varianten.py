# P-D Decke: Varianten-STL fuer die NUTZERWAHL (nur Ansicht/gepaarte Messung, kein Generator): Bestand-STL + Deckenkasten je Tiefenabschnitt
# angehoben (manifold-Differenz nur am Koerper, der die Durchfahrt enthaelt). Hoehen kommen aus decke_teilflaechen.json (Fotokanten), nie aus der Wolke.
# Aufruf: python tools/versuche/decke_varianten.py <bestand-repo> <aus.stl> "w0:w1:z,w0:w1:z,..." [--du_links 0.34 --du_rechts 0.41]
import sys, os, json, numpy as np, trimesh
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HIER))
K = sys.argv[1].rstrip("/") + "/"; ausp = sys.argv[2]
abschn = [tuple(float(v) for v in s.split(":")) for s in sys.argv[3].split(",") if s]
obj = json.load(open(K + "modelle/schwabentor-1122/objekt.json")); s = obj.get("stl_massstab", 87) / 1000.0
O = json.load(open(K + "modelle/schwabentor-1122/audit/oeffnungen_auto.json"))["f00"]
I = [x for x in O["oeffnungen"] if x.get("durchfahrt")][0]["innen"]
o = np.array(O["o"]); d = np.array(O["d"]); n = np.array(O["n"]); DECKE = I["decke"]
roh = trimesh.load(K + "modelle/stl/schwabentor-1122_1-87.stl", process=True)
V = roh.vertices * s; off = np.array([V[:, 0].min() + V[:, 0].max(), V[:, 1].min() + V[:, 1].max(), 0]) / 2; off[2] = V[:, 2].min()
if obj.get("zentrierung", "huelle") != "huelle": off[:] = 0
def kasten(u0, u1, z0, z1, w0, w1):
    # Kasten im f00-Rahmen (u entlang d, w = Tiefe ab Stirn = -n) -> rohes STL-Koordinatensystem
    P = [o + u * d - w * n for u in (u0, u1) for w in (w0, w1)]
    ec = np.array([[p[0], p[1], z] for p in P for z in (z0, z1)])
    hull = trimesh.convex.convex_hull((ec + off) / s); return hull
teile = roh.split(only_watertight=False); print("TEILE", len(teile))
ul, ur = I["u_links"], I["u_rechts"]
schnitt = [kasten(ul + 0.02, ur - 0.02, DECKE - 0.02, z, w0, w1) for w0, w1, z in abschn if z > DECKE + 0.02]
mitte = ((o + 0.5 * (ul + ur) * d - 5.8 * n).tolist()[:2] + [DECKE + 0.01])
neu = []
for t in teile:
    lo, hi = t.bounds * s - [off, off]
    if not (np.all(lo[:2] < np.array(mitte[:2])) and np.all(hi[:2] > np.array(mitte[:2])) and lo[2] < DECKE < hi[2]) or not schnitt:
        neu.append(t); continue
    print("KOERPER Durchfahrt", len(t.faces), "wasserdicht", t.is_watertight)
    # Torgeschoss massiv ueber der neuen Decke (wie Generator z_massiv = Decke + Gewoelbe): Hohlraum des Turms beginnt sonst 0,5 m ueber der alten Decke
    # -> eine angehobene Decke stiesse in den Hohlraum. Fuellkasten liegt ganz im Hohlraum/Mauerwerk (Hohlraum w 0,5..11,3, u Mitte +-5,7 gemessen).
    zmax = max(z for _, _, z in abschn); fuell = kasten(ul - 0.5, ur + 0.5, DECKE - 0.02, zmax + 0.5, I["stirn_vorn"] - 0.15, I["dicke"] - I["stirn_hinten"] + 0.15)
    r = t.union(fuell, engine="manifold")
    for k in schnitt: r = r.difference(k, engine="manifold")
    print("NACH DIFFERENZ", len(r.faces), "wasserdicht", r.is_watertight); neu.append(r)
erg = trimesh.util.concatenate(neu); erg.export(ausp); print("AUS", ausp, len(erg.faces))
