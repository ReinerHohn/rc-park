#!/usr/bin/env python3
"""Test Lesbarkeit der Klickseite (14.12.2026, Plan G1; synthetisch, < 10 s, CPU; braucht cv2/numpy -> tools/py). Tore: Doku/projekt/pipeline/ecken_klickseite_1214/regel_lesbar.md
L1 Beschreibung je Ecke (L, R, B) aus tools/ecken_beschreibung.json steht im HTML; fehlender Eintrag -> ValueError.
L2 Uebersichtsbild vorhanden (< 900 px), gelber Kreis liegt auf der Projektion des Kandidaten-Mittelpunkts, Ausschnittsrahmen eingezeichnet.
L3 Ausschnitte >= 320 px (Originalpixel), auch am Bildrand (verschoben statt beschnitten).
L4 Gruenfilter verwirft ein synthetisches Laubbild, behaelt ein Wandbild mit Kante; Strukturfilter verwirft glatten Putz.
L5 Taste "Foto taugt nicht": im HTML, im Export-Feld verworfen_fotos und beim Einlesen (ecken_wahl_lesen) durchgereicht; kaputtes Feld -> rc 2.
Verwandt: tools/ecken_klickseite.py, tools/ecken_wahl_lesen.py, tools/test_ecken_klickseite.py"""
import sys, os, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ecken_klickseite as KS
import ecken_wahl_lesen as WL
import pfade

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

def kamera(C, ziel, f=1500.0, W=2000, H=1500, k1=-0.05, cx=None):
    z = np.array(ziel, float) - C; z /= np.linalg.norm(z); x = np.cross([0, 0, 1.0], z); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2 if cx is None else cx, cy=H / 2, k1=k1, bild=[W, H])

def wandbild(W=2000, H=1500):
    im = np.full((H, W, 3), (190, 205, 215), np.uint8); cv2.rectangle(im, (W // 2 - 300, H // 2 - 200), (W // 2 + 300, H // 2 + 200), (60, 70, 80), -1)
    cv2.line(im, (0, H // 2 + 250), (W, H // 2 + 250), (30, 30, 30), 6); return im

def laubbild(W=2000, H=1500):
    rng = np.random.RandomState(3); im = np.zeros((H, W, 3), np.uint8)
    for _ in range(4000):
        c = (int(rng.randint(0, W)), int(rng.randint(0, H))); h = int(rng.randint(35, 60)); col = cv2.cvtColor(np.array([[[h, rng.randint(150, 255), rng.randint(90, 220)]]], np.uint8), cv2.COLOR_HSV2BGR)[0, 0]
        cv2.circle(im, c, int(rng.randint(8, 25)), tuple(int(v) for v in col), -1)
    return im

def putzbild(W=2000, H=1500):
    g = np.tile(np.linspace(200, 205, W, dtype=np.float32), (H, 1)); return cv2.merge([g, g + 5, g + 8]).astype(np.uint8)

X0 = np.array([0.0, 0.0, 10.0]); KAND = np.array([[0, 0, 10.0], [0.3, 0.3, 10.0], [-0.3, 0, 10.3], [0.2, -0.3, 9.8]])
Cs = [np.array(c, float) for c in ([20, 0, 10], [14, 14, 10], [0, 20, 11], [-12, 12, 10])]; Ks = [kamera(C, X0) for C in Cs]
tmp = pfade.temp_ordner("lesbar_test_")

# L4 Filter
for name, im, soll in (("Wand mit Kante", wandbild(), True), ("Laub", laubbild(), False), ("glatter Putz", putzbild(), False)):
    ok, grund, m = KS.foto_taugt(im); pruefe(ok == soll, f"L4 {name}: taugt={ok} ({grund or '-'}; Gruen {m['gruen']:.3f}, Struktur {m['struktur']:.1f})")
okL, gL, mL = KS.foto_taugt(laubbild()); pruefe(gL == "Vegetation" and mL["gruen"] > 5 * KS.GRUEN_MAX, f"L4 Laub scheitert am Gruenanteil ({mL['gruen']:.2f} > 5 x {KS.GRUEN_MAX})")
pruefe(KS.foto_taugt(putzbild())[1] == "ohne Struktur", "L4 Putz scheitert an der Struktur")

# L3 Fenster
uv = np.array([[60.0, 70.0], [90.0, 95.0]]); x0, y0, x1, y1 = KS.fenster(uv, 2000, 1500)
pruefe(x0 == 0 and y0 == 0 and x1 - x0 >= 320 and y1 - y0 >= 320, f"L3 Fenster am Bildrand verschoben, {x1-x0:.0f} x {y1-y0:.0f} px")
uv = np.array([[1950.0, 1450.0]]); x0, y0, x1, y1 = KS.fenster(uv, 2000, 1500); pruefe(x1 <= 2000 and y1 <= 1500 and x1 - x0 >= 320 and y1 - y0 >= 320, f"L3 Fenster am Gegenrand {x1-x0:.0f} x {y1-y0:.0f} px")

# Seite bauen
fotos, kand = [], []
for n, K in enumerate(Ks):
    pfad = os.path.join(tmp, f"foto{n}.jpg"); cv2.imwrite(pfad, wandbild()); fotos.append(dict(name=f"foto{n}", K=K, pfad=pfad, kamera_sha256=f"k{n}" * 16))
    kand.append((900.0 + n, 0.0, 0.0, Cs[n], f"foto{n}", K, pfad))
ecke = dict(name="L", kandidaten=[dict(punkt=p.tolist(), stimmen=s) for p, s in zip(KAND, (17, 14, 10, 9))], fotos=fotos)
ueb = KS.uebersicht_bauen(kand, X0, KAND, 1.0); ecke["uebersicht"] = ueb
seite = os.path.join(tmp, "seite.html"); info = KS.seite_bauen([ecke], seite, kamera_bezug="synthetisch"); html = open(seite, encoding="utf-8").read(); E = info["daten"]["ecken"][0]
BS = json.load(open(KS.BESCHREIBUNG))["ecken"]
pruefe(all(BS[n]["satz"] for n in ("L", "R", "B")), "L1 Beschreibung fuer L, R, B vorhanden")
pruefe(BS["L"]["satz"] in html and E["beschreibung"]["kurz"] == "linke Traufe" and "Gesucht: " in html, "L1 Beschreibungssatz der Ecke steht im HTML (Daten + Anzeige 'Gesucht:')")
try: KS.beschreibung_lesen("ZZ"); pruefe(False, "L1 fehlende Beschreibung -> ValueError")
except ValueError: pruefe(True, "L1 fehlende Beschreibung -> ValueError (keine Seite ohne Beschreibung)")
pruefe(ueb is not None and max(ueb["w"], ueb["h"]) < 900 and E["uebersicht"]["b64"] and "Uebersicht" in html, f"L2 Uebersichtsbild eingebettet, {ueb['w']} x {ueb['h']} px")
pm = KS.projiziere(Ks[0], KAND.mean(0))[0]; pruefe(np.allclose(ueb["kreis_px"], KS.projiziere(next(c[5] for c in kand if c[4] == ueb["foto"]), KAND.mean(0))[0]), "L2 Kreis = Projektion des Kandidaten-Mittelpunkts")
img = cv2.imdecode(np.frombuffer(__import__("base64").b64decode(ueb["b64"]), np.uint8), cv2.IMREAD_COLOR); s = ueb["w"] / float(cv2.imread(fotos[0]["pfad"]).shape[1])
kx, ky = int(ueb["kreis_px"][0] * s), int(ueb["kreis_px"][1] * s); ring = img[ky - 3:ky + 4, kx + 14:kx + 19]
pruefe(ring.size > 0 and ring[..., 2].mean() > 180 and ring[..., 1].mean() > 180 and ring[..., 0].mean() < 100, f"L2 gelber Kreis im Bild gezeichnet (Ring-Pixel BGR {ring.reshape(-1,3).mean(0).round().tolist()})")
pruefe(all(f["w"] >= 320 - 1e-6 and f["h"] >= 320 - 1e-6 for f in E["fotos"]), f"L3 Ausschnitte der Seite {[(round(f['w']), round(f['h'])) for f in E['fotos']][:2]} >= 320 px")
pruefe("Foto taugt nicht" in html and "verworfen_fotos" in html, "L5 Taste 'Foto taugt nicht' und Export-Feld verworfen_fotos in der Seite")

# L5 Einlesen
exp = dict(format=KS.EXPORT_FORMAT, kamera_bezug="synthetisch", seite_id=info["seite_id"], keine_wahl=[], verworfen_fotos=[dict(ecke="L", foto="foto2", foto_sha256="a" * 64)],
           wahlen=[dict(ecke="L", kandidat=2, punkt_m=KAND[1].tolist(), verfahren="einzelklick", zeit="z", klicks=[dict(foto="foto0", pixel_orig=[1.0, 2.0], foto_sha256="a" * 64, kamera_sha256="b" * 64, abstand_px=1.0)])])
ep = os.path.join(tmp, "exp.json"); json.dump(exp, open(ep, "w")); aus = os.path.join(tmp, "e.json"); rc = WL.main([ep, "--aus", aus]); J = json.load(open(aus))
pruefe(rc == 0 and J["verworfen_fotos"] == exp["verworfen_fotos"], "L5 Einlesen reicht verworfen_fotos durch")
exp.pop("verworfen_fotos"); json.dump(exp, open(ep, "w")); WL.main([ep, "--aus", aus]); pruefe(json.load(open(aus))["verworfen_fotos"] == [], "L5 Export ohne Feld (alt) -> leere Liste")
exp["verworfen_fotos"] = "kaputt"; json.dump(exp, open(ep, "w")); pruefe(WL.main([ep, "--aus", aus + "2"]) == 2, "L5 kaputtes Feld -> rc 2")

print("FEHLER:", len(FEHLER)); sys.exit(1 if FEHLER else 0)
