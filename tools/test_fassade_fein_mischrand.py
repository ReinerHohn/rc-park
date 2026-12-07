#!/usr/bin/env python3
"""test_fassade_fein_mischrand.py - das feine Wandbild (fassade_fein.py) hat KEINE dunklen Nahtlinien aus dem Mischrand ausgerichteter Fotos (06.12.2026, TOR104).

Befund (Kette main1206d, Schwabentor West f03): der Lichtschlitz u +1,03 z 28,8-31,0 (Bestand, 12 von 13 Fotos) fehlte im Modell. Ursache in zwei Teilen:
  1. ABW106 (Aufloesungsgrenze je Hoehenband, kamera_baender.band_grenzen) schneidet die Einzelorthos an Bandgrenzen (z 27/30/33) ab - die Datenraender
     liegen jetzt MITTEN in der Wand, mit Luecken dazwischen, die nur das grobe Wandbild fuellt.
  2. fassade_fein.py zieht die Fotos per warpPerspective (INTER_LINEAR) aufs Bezugsfoto: die Randzeile mischt Foto und Schwarz (L halb so hell). Die Maske
     'innen' (>= 0,999 ganz im Foto) wurde berechnet, aber 'gueltig' (Summe > 0) nahm den Mischrand trotzdem als Daten - wo kein anderes Foto hinsieht,
     wurde er ins Mosaik geschrieben: 1 Zelle hohe dunkle Linie (L 42 statt 70) quer ueber die Wand. schlitze_wandbild verband Schlitz und Linie zu einer
     Komponente 0,69 x 2,24 m (Fuellung 0,27, 'zu gross') -> nicht einmal als Kandidat gezeichnet.
  Dazu: 6f7a60484 haengte info.append('ausgerichtet') hinter einen Kommentar - fein.json nannte nur das Bezugsfoto (ortsteine 'mosaik_fotos' 1 statt 6).
Prueft Ende-zu-Ende an synthetischen Einzelbildern (drei Fotos, zwei um Bruchteile eines Pixels versetzt, gemeinsame Luecke wie eine Bandgrenze):
  A kein Datenpixel des Mosaiks ist deutlich dunkler als die Wand (Mischrand = keine Daten)
  B fein.json fuehrt die ausgerichteten Fotos
  D Abdeckungsfoto: ein Foto ausserhalb der k besten, das allein einen Wandstreifen zeigt, fuellt ihn (07.12.2026, f03 oben)
  C Leser ortsteine.mosaik_karte / einzeln_laden (Stufe 2 = 2x2-Mittel): ein Block aus Datenpixel + 'kein Foto'-Schwarz wird nicht halb so hell (vorher
    PIL reduce: Wandrand an ungerader Zeile -> Linie L/2, main1206d West z 29,9 genau so)
< 10 s, CPU."""
import os, sys, json, tempfile, subprocess
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import wandbild_daten as WD
fehler = []

rng = np.random.default_rng(11); H, W = 400, 240; zl = 0.01
wand = cv2.GaussianBlur(rng.integers(60, 250, (H, W, 3)).astype(np.uint8), (5, 5), 1.2)
LUECKE = (190, 212)                                                                    # Zeilen ohne jedes Foto (wie eine Bandgrenze mit strengerer Aufloesungsgrenze)
versatz = [(0.0, 0.0), (0.45, 0.55), (-0.35, 0.6)]                                   # Bruchteile eines Pixels: nach der Homographie Mischrand mit Schwarz
with tempfile.TemporaryDirectory() as d:
    ed = os.path.join(d, "ortho_fx_einzeln"); os.makedirs(ed); fotos = {}
    for k, (dx, dy) in enumerate(versatz):
        M = np.float32([[1, 0, dx], [0, 1, dy]])
        im = cv2.warpAffine(wand, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        y0, y1 = int(np.floor(LUECKE[0] + dy)), int(np.ceil(LUECKE[1] + dy)); im[y0:y1] = 0
        im = WD.heben(im, im.sum(2) > 0)
        cv2.imwrite(os.path.join(ed, f"p{k}.png"), im); fotos[f"p{k}"] = dict(zellen=int(H * W) - k, guete_median=1.0)
    json.dump(dict(fassaden=[dict(id="fx", fotos=fotos, raster=dict(zelle=zl, u0=0.0, z1=4.0, nu=W, nz=H))]), open(os.path.join(d, "fassaden.json"), "w"))
    r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "fassade_fein.py"), d], capture_output=True, text=True, env=dict(os.environ, RCPARK_NANMEDIAN_GPU="0"))
    out = cv2.imread(os.path.join(d, "ortho_fx_fein.png"))
    if out is None: fehler.append(f"A: fassade_fein schrieb kein Wandbild (rc {r.returncode}: {r.stderr[-300:]})")
    else:
        rep = json.load(open(os.path.join(d, "fein.json")))["fx"]; ref = [x for x in rep["fotos"] if x["rolle"] == "bezug"][0]["foto"]
        dx, dy = versatz[int(ref[1:])]
        soll = cv2.warpAffine(wand, np.float32([[1, 0, dx], [0, 1, dy]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.int32).sum(2)
        s = out.astype(np.int32).sum(2); dat = WD.hat_daten(out); dat[:4] = dat[-4:] = False; dat[:, :4] = dat[:, -4:] = False   # Bildrand: Homographie-Rand, nicht Thema
        dunkel = dat & (s < 0.7 * soll)
        if dunkel.any():
            zz = sorted(set(np.nonzero(dunkel)[0].tolist()))
            fehler.append(f"A: {int(dunkel.sum())} Datenzellen des Mosaiks < 70 % der Wandhelligkeit (Mischrand mit Schwarz als Daten), Zeilen {zz[:8]}")
        if not (~WD.hat_daten(out[LUECKE[0] + 2:LUECKE[1] - 2, 5:-5])).all(): fehler.append("A: Luecke ohne Foto hat Daten im Mosaik")
        n_a = sum(1 for x in rep["fotos"] if x["rolle"] == "ausgerichtet")
        if n_a != 2: fehler.append(f"B: fein.json fuehrt {n_a} ausgerichtete Fotos statt 2 (Rollen {[x['rolle'] for x in rep['fotos']]})")

# C: Leser verkleinern ohne Schwarz einzumischen
import ortsteine as O
with tempfile.TemporaryDirectory() as d:
    im = np.full((41, 30, 3), 180, np.uint8); im[21:] = 0                                 # Datenrand an ungerader Zeile (21): Block 20/21 halb Daten, halb leer
    cv2.imwrite(os.path.join(d, "ortho_fx_fein.png"), im[..., ::-1])
    kl, hell, rgb, daten, _ = O.mosaik_karte(d, "fx", 2)
    if rgb.shape[:2] != (21, 15): fehler.append(f"C: mosaik_karte Form {rgb.shape[:2]} statt (21, 15)")
    s_ = rgb.astype(np.int32).sum(2); dd = daten & (s_ < 0.9 * 540)
    if dd.any(): fehler.append(f"C: mosaik_karte: {int(dd.sum())} Datenzellen am Rand dunkler (Summe {sorted(set(s_[dd].tolist()))[:3]} statt 540) - Schwarz eingemischt")
    if daten[11:].any(): fehler.append("C: mosaik_karte: leere Bloecke als Daten")
    cv2.imwrite(os.path.join(d, "e.png"), im[..., ::-1]); E = O.einzeln_laden([os.path.join(d, "e.png")], (21, 15), 2)
    if not E or (WD.hat_daten(E[0]["rgb"]) & (E[0]["rgb"].astype(np.int32).sum(2) < 0.9 * 540)).any(): fehler.append("C: einzeln_laden mischt Schwarz in Randbloecke")
# D (07.12.2026, Sammel-Kurzkette 1207a: f03 oben 49 % -> 20 % Daten, oberes Westfenster 'fehlt'): ein Foto ausserhalb der k besten, das als EINZIGES einen
# Wandstreifen zeigt (Hoehenband nach ABW106), gehoert ins Mosaik - sonst bleibt der Streifen schwarz. Ende-zu-Ende mit --k 2.
with tempfile.TemporaryDirectory() as d:
    ed = os.path.join(d, "ortho_fx_einzeln"); os.makedirs(ed); fotos = {}
    for k, (z0, z1_, q) in enumerate([(120, H, 2.0), (110, H, 1.9), (0, 130, 1.0)]):   # zwei grosse Fotos unten, ein schwaecheres zeigt allein den oberen Streifen
        im = wand.copy(); im[:z0] = 0; im[z1_:] = 0; im = WD.heben(im, im.sum(2) > 0)
        cv2.imwrite(os.path.join(ed, f"q{k}.png"), im); fotos[f"q{k}"] = dict(zellen=int((z1_ - z0) * W), guete_median=q)
    json.dump(dict(fassaden=[dict(id="fx", fotos=fotos, raster=dict(zelle=zl, u0=0.0, z1=4.0, nu=W, nz=H))]), open(os.path.join(d, "fassaden.json"), "w"))
    r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "fassade_fein.py"), d, "--k", "2"], capture_output=True, text=True, env=dict(os.environ, RCPARK_NANMEDIAN_GPU="0"))
    out = cv2.imread(os.path.join(d, "ortho_fx_fein.png"))
    if out is None: fehler.append(f"D: fassade_fein schrieb kein Wandbild (rc {r.returncode}: {r.stderr[-300:]})")
    else:
        oben = WD.hat_daten(out[5:105, 5:-5]).mean()
        if oben < 0.9: fehler.append(f"D: oberer Wandstreifen (nur Foto 3 von 3 zeigt ihn, ausserhalb --k 2) im Mosaik nur zu {oben:.0%} belegt - Abdeckungsfoto fehlt")
        rep = json.load(open(os.path.join(d, "fein.json")))["fx"]; bz = [x["foto"] for x in rep["fotos"] if x["rolle"] == "bezug"]
        if bz and bz[0] == "q2": fehler.append("D: Abdeckungsfoto wurde Bezug (Bezug nur aus den k besten)")
for f in fehler: print("FEHLER", f)
print(f"test_fassade_fein_mischrand: {len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
