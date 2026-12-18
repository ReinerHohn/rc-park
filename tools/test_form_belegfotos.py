#!/usr/bin/env python3
"""test_form_belegfotos.py - Fotowahl der Formseite nimmt ZUERST die Belegfotos der Kettenstufe (15.12.2026, Plan P-D, Klasse 'Fotowahl der Formseite kennt die Daten der Stufe nicht')
+ Linien der Varianten mit Sichtpruefung je Punkt (verdeckt = gestrichelt, nie ueber die Fassade gezeichnet). Attrappen aus echten Zahlen der Kurzkette kurz_20261214_183105
(oeffnungen_auto f00 Durchfahrt innen_foto: kameras_hinein 27, fotos 26, kameras_sicht 2 Seiten), keine echten Fotos/GPU.
Pruefklassen: (B) Belegnamen aus den Stufenfeldern; (W) Wahl: Pose + Sicht der Variantenlinien statt Punkt-Ecken-Lagebeleg, Kamera IM Torweg bleibt; (Z) Zeichnung: verdeckte Linien gestrichelt."""
import sys, os, json, copy, tempfile
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import form_klickseite as FK

FAIL = []
def pruefe(c, t):
    print(("ok   " if c else "FAIL ") + t)
    if not c: FAIL.append(t)

# ---- Attrappe Stufe (echte Zaehlung: 27 hinein, 26 nach NCC, 2 Seiten kameras_sicht)
HIN = [f"hin_{i:02d}" for i in range(26)]
STUFE = dict(kameras_hinein=27, fotos=list(HIN), kameras_sicht=dict(links=dict(im_bild=287, frei=47, gewaehlt=["hin_03", "sl_a", "sl_b"]), rechts=dict(im_bild=200, frei=30, gewaehlt=["sr_a", "sl_a"])))

# ---- B Belegnamen
n, q = FK.belegnamen("durchfahrt", STUFE)
pruefe(n[:26] == HIN and n[26:] == ["sl_a", "sl_b", "sr_a"] and len(n) == 29, "B1 Durchfahrt: 26 Stufenfotos zuerst, dann kameras_sicht (ohne Doppel) = 29")
pruefe("fotos" in q and "kameras_sicht" in q, "B2 Quelle nennt die Stufenfelder")
nu, _ = FK.belegnamen("umgang", dict(waende=[dict(id="f00", fotos=[dict(foto="u1", mpp=0.01), dict(foto="u2")]), dict(id="f01", fotos=[dict(foto="u1")]), dict(id="f03", fotos=None)]))
pruefe(nu == ["u1", "u2"], "B3 Umgang: waende[].fotos[].foto, ohne Doppel")
nt, qt = FK.belegnamen("traufe", dict(fotos=120, kandidaten=[]))
pruefe(nt == [] and qt, "B4 Traufe: Stufe nennt nur eine Zahl -> keine Namen, Grund genannt (Rueckfall auf die Punkt-Fotowahl)")
pruefe(FK.belegnamen("durchfahrt", {})[0] == [], "B5 leere Stufe: keine Namen")

# ---- Geometrie-Attrappe: Fassade x = 0 (Normale -x zeigt nach aussen), Torweg x in [0, 6], Decke z 7
def kamera(C, ziel, name, klasse="gut", f=1000.0, W=2000, H=1500):
    C = np.asarray(C, float); z = np.asarray(ziel, float) - C; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); rv = cv2.Rodrigues(R)[0].ravel()
    return dict(rvec=rv.tolist(), t=(-R @ C).tolist(), f_px=f, cx=W / 2, cy=H / 2, bild=[W, H], k1=0.0, sfm_guete=dict(klasse=klasse))

stirn = np.array([[0.0, y, z] for y, z in ((-2, 0), (2, 0), (-2, 4), (2, 4), (0, 6))])
var = [FK.var("D1", "a", "a", "q", dict(x=1), [("Stirnbogen", "a", stirn), ("Scheitel", "b", np.array([[0.0, 0, 6], [6.0, 0, 6]]))]),
       FK.var("D2", "b", "b", "q", dict(x=2), [("Stirnbogen", "a", stirn), ("Decke", "b", np.array([[0.1, -2, 7], [0.1, 2, 7], [6, 2, 7], [6, -2, 7], [0.1, -2, 7]]))])]
K_in = kamera([1.0, 0, 1.6], [4.0, 0, 6.5], "innen")           # Kamera IM Torweg, schaut schraeg hinauf: Stirn liegt hinter/seitlich
K_aus = kamera([-12.0, 0, 8.0], [0, 0, 4], "aussen")           # von aussen, erhoeht (Fenster gegenueber)
K_weg = kamera([-12.0, 0, 1.6], [-12.0, 20, 1.6], "weg")       # schaut weg
K_sch = kamera([-10.0, 0, 1.6], [0, 0, 4], "schlecht", klasse="schlecht")
import pfade; d = pfade.temp_ordner("belegfotos_"); fotos = {}
for nm, K in (("innen", K_in), ("aussen", K_aus), ("weg", K_weg), ("schlecht", K_sch)):
    p = os.path.join(d, nm + ".jpg"); cv2.imwrite(p, np.full((1500, 2000, 3), 90, np.uint8)); fotos[nm] = dict(name=nm, K=K, pfad=p, kamera_sha256="x" + nm)

pts = FK.linienpunkte(var); pruefe(len(pts) > 40 and np.linalg.norm(np.diff(pts[:5], axis=0), axis=1).max() <= FK.STIRN_MIN + 1e-9, "W1 Linien verdichtet (Schritt <= STIRN_MIN)")
s_in = FK.punkte_sicht(K_in, pts); s_aus = FK.punkte_sicht(K_aus, pts)
pruefe((~s_in["vorn"]).any() and s_in["frei"].mean() > 0.2, "W2 Kamera im Torweg: Stirnpunkte hinter der Kamera, Decke sichtbar")
W, info = FK.belegfotos_waehlen([fotos[k] for k in ("weg", "schlecht", "innen", "aussen")], var, n=3)
nam = [f["name"] for f in W]
pruefe("innen" in nam and "aussen" in nam, "W3 Belegfotos: Kamera im Torweg UND von aussen gewaehlt (kein Punkt-Ecken-Lagebeleg, keine Stirnmitte im Bild noetig)")
pruefe("weg" not in nam and info["zaehlung"]["zu_wenig_sicht"] >= 1, "W4 Foto ohne Sicht auf die Linien: raus, gezaehlt")
pruefe("schlecht" not in nam and info["zaehlung"]["pose"] == 1, "W5 SfM 'schlecht': raus (Pose-Filter wie Ecken), gezaehlt")
pruefe(nam[0] == max(W, key=lambda f: f["sicht_anteil"])["name"], "W6 Rang nach sichtbarem Linienanteil")
pruefe("Belegfotos der Stufe" in info["zeile"] and "4" in info["zeile"], "W7 Kopfzeile nennt Zahl je Filterstufe")

# Bauteildaten: Kamera im Torweg wird NICHT mehr verworfen, weil die Stirn hinter ihr liegt
B = FK.bauteil_daten("durchfahrt", "t", "f", var, stirn.tolist(), [fotos["innen"], fotos["aussen"]])
pruefe([f["name"] for f in B["fotos"]] == ["innen", "aussen"], "W8 bauteil_daten: Foto mit Linien teils hinter der Kamera bleibt (vorher: verworfen)")

# ---- Z Verdeckung durch das Modell: Wand-Platte x in [-0.5, 0] mit Loch fuer den Torbogen -> Decke (hinter der Wand, oberhalb des Bogens) von aussen verdeckt
import trimesh
def platte(y0, y1, z0, z1): b = trimesh.creation.box(extents=[0.5, y1 - y0, z1 - z0]); b.apply_translation([-0.25, (y0 + y1) / 2, (z0 + z1) / 2]); return b
wand = trimesh.util.concatenate([platte(-6, -2, 0, 12), platte(2, 6, 0, 12), platte(-2, 2, 6, 12)])
ri = FK.ray_modell(wand)
s_v = FK.punkte_sicht(K_aus, pts, ri)
dk = np.array([abs(p[2] - 7) < 1e-6 and p[0] > 0.5 for p in pts])
pruefe(s_v["verdeckt"][dk].mean() > 0.9, "Z1 Decke hinter der Wand (oberhalb des Bogens) von aussen: verdeckt")
st = np.array([abs(p[0]) < 1e-6 and p[2] <= 4 for p in pts])
pruefe(not s_v["verdeckt"][st].any(), "Z2 Stirnpunkte an der Oeffnung: nicht verdeckt (Toleranz)")
ohne = FK.punkte_sicht(K_aus, pts); pruefe(not ohne["verdeckt"].any(), "Z3 ohne Modell: nichts verdeckt (wie bisher)")
crop = np.full((1500, 2000, 3), 90, np.uint8)
def farbpixel(ri_):
    im = FK.variante_zeichnen(crop, K_aus, (0, 0, 2000, 1500), 1.0, var[1], breite=800, ri=ri_); return int((np.abs(im.astype(int) - 90).sum(2) > 60).sum())
a, b = farbpixel(None), farbpixel(ri)
pruefe(0 < b < a, f"Z4 Zeichnung mit Modell: verdeckte Decke gestrichelt (weniger Farbpixel {b} < {a}, aber > 0)")

print(f"\n{'FEHLER: ' + str(len(FAIL)) if FAIL else 'alle Pruefungen bestanden'}"); sys.exit(1 if FAIL else 0)
