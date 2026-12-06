#!/usr/bin/env python3
"""test_wandbild_dunkel_ist_daten.py - ein sehr dunkles Loch im Wandbild ist DATEN, nicht "kein Foto" (06.12.2026, ABW105 Ost f02 Lichtschlitz).

Befund (Kette main1206b): Wandbilder kodieren "kein Foto" als Schwarz, die Leser (ortsteine.py, schlitze_wandbild.py) nehmen Summe > 30 als Daten.
Die Erzeuger schrieben echte Fotopixel ungehoben - der schwarze Schlitz (od_04: 90 von 384 Zellen Summe <= 30) galt als ungesehen, im Mosaik
als 115 leere Zellen ('angeschnitten', Fuellung 0,44) -> Schlitz verworfen. Prueft:
  A fassade_fein.py (Ende-zu-Ende, drei synthetische Einzelbilder mit schwarzem Schlitz): Schlitz im ortho_<fid>_fein.png hat Daten, Rand ausserhalb
    der Fotos bleibt schwarz (kein Mischrand als Daten).
  B fassade_ortho.py: beide Schreibstellen (fusioniertes Wandbild + Einzelbilder) laufen ueber wandbild_daten.heben.
  C Lesersicht schlitze_wandbild.kanten_im_foto: Einzelbild mit geschwaerztem Schlitz -> Kasten (vorher None = 'sieht die Zone nicht').
< 10 s, CPU."""
import os, sys, json, tempfile, subprocess, re
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import wandbild_daten as WD
fehler = []

# A: fassade_fein Ende-zu-Ende
rng = np.random.default_rng(7); H, W = 400, 200; zl = 0.02
wand = cv2.GaussianBlur(rng.integers(90, 230, (H, W, 3)).astype(np.uint8), (3, 3), 0)
wand[150:250, 90:100] = rng.integers(1, 6, (100, 10, 3)).astype(np.uint8)        # Schlitz 0,2 x 2 m, fast schwarz (wie od_04)
with tempfile.TemporaryDirectory() as d:
    ed = os.path.join(d, "ortho_fx_einzeln"); os.makedirs(ed)
    fotos = {}
    for k in range(3):
        im = wand.copy()                                                            # Einzelbild wie vor dem Fix geschrieben (Schlitz Summe 3..15)
        im[:, :20 + 5 * k] = 0                                                      # links je Foto ein Streifen ohne Foto
        cv2.imwrite(os.path.join(ed, f"p{k}.png"), im); fotos[f"p{k}"] = dict(zellen=int(H * W), guete_median=1.0)
    json.dump(dict(fassaden=[dict(id="fx", fotos=fotos, raster=dict(zelle=zl, u0=0.0, z1=8.0, nu=W, nz=H))]), open(os.path.join(d, "fassaden.json"), "w"))
    r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "fassade_fein.py"), d], capture_output=True, text=True, env=dict(os.environ, RCPARK_NANMEDIAN_GPU="0"))
    out = cv2.imread(os.path.join(d, "ortho_fx_fein.png"))
    if out is None: fehler.append(f"A: fassade_fein schrieb kein Wandbild (rc {r.returncode}: {r.stderr[-300:]})")
    else:
        s = out.astype(np.int32).sum(2); sl = s[155:245, 92:98]
        if (sl <= WD.DATEN_SCHWELLE).any(): fehler.append(f"A: Schlitz im feinen Wandbild {int((sl <= WD.DATEN_SCHWELLE).sum())} von {sl.size} Zellen 'ohne Foto' (Summe <= 30)")
        if (s[:, :19] > WD.DATEN_SCHWELLE).any(): fehler.append("A: Streifen ohne jedes Foto hat Daten")

# B: fassade_ortho schreibt beide Bilder gehoben
src = open(os.path.join(HIER, "fassade_ortho.py")).read()
if not re.search(r"img\s*=\s*WD\.heben\(img", src): fehler.append("B: fassade_ortho: fusioniertes Wandbild ohne wandbild_daten.heben")
if not re.search(r"b_\[x\[0\]\]\s*=\s*WD\.heben\(", src): fehler.append("B: fassade_ortho: Einzelbilder ohne wandbild_daten.heben")
src2 = open(os.path.join(HIER, "fassade_fein.py")).read()
if "WD.heben(" not in src2: fehler.append("B: fassade_fein: Mosaik ohne wandbild_daten.heben")

# C: Lesersicht
import schlitze_wandbild as S
R = dict(u0=0.0, z1=8.0, c=zl, form=(H, W))
k = dict(u0=90 * zl, u1=100 * zl, z0=8.0 - 250 * zl, z1=8.0 - 150 * zl)
i0, i1, j0, j1 = 100, 300, 40, 150
r_c = S.kanten_im_foto(WD.heben(wand), i0, i1, j0, j1, R, k)
if not isinstance(r_c, tuple): fehler.append(f"C: gehobenes Einzelbild mit schwarzem Schlitz -> {r_c} statt Kasten")
for f in fehler: print("FEHLER", f)
print(f"test_wandbild_dunkel_ist_daten: {len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
