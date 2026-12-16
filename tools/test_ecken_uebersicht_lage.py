#!/usr/bin/env python3
"""Test Lage des gelben Kreises/Rahmens in der Uebersicht der Klickseite (14.12.2026, Zweig uebersicht-lage-1214; synthetisch, < 30 s, CPU; tools/py).
Anlass: L6 - der Kreis lag in der Uebersicht auf glatter Steinwand neben einem Kabel, die Ausschnitte der anderen Fotos zeigten den Innenwinkel.
Ursache (Klasse): Das Uebersichtsfoto wurde nach Abbildungsgroesse gewaehlt, aus einer ANDEREN Fotoliste als die Seite (bei --fotoliste) und ohne zu pruefen, ob die Pose dieses Fotos den Punkt
auf die Ecke legt (Posenklasse 'grob' ist kein Lagebeleg: 113428 lag ~600 px daneben). Die Projektion selbst (k1, Bildgroesse, Hoch-/Querformat, EXIF) war richtig.
U1 Projektion: bekannter Punkt, Uebersichtskamera -> roter Marker im Foto (unabhaengig gerechnet, mit k1) liegt im Uebersichtsbild auf dem gelben Kreis (+- 3 px) - Querformat, Hochformat,
   EXIF-gedrehte Datei (Orientation 6), auf die Haelfte verkleinertes Foto.
U2 Die Uebersicht stammt aus den Fotos der Seite (nie aus einem Foto, das nicht auf der Seite steht).
U3 Lagebeleg: Foto mit richtiger Pose -> ok; Foto mit 600 px verschobener Pose (naechste Kamera, groesste Abbildung) -> kein Beleg, wird NICHT Uebersichtsfoto (alte Regel wuerde es waehlen).
U4 Ohne jedes Beleg-Foto: Uebersicht trotzdem, aber lage.ok False + sichtbare Warnung auf der Seite; Seite nennt, was im Rahmen zu sehen sein muss und markiert Fotos 'Lage unbelegt'.
Verwandt: tools/ecken_klickseite.py, tools/test_ecken_lesbar.py"""
import sys, os, json, base64
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ecken_klickseite as KS
import pfade

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

def kamera(C, ziel, f=1500.0, W=2000, H=1500, k1=-0.05, cx=None):
    z = np.array(ziel, float) - C; z /= np.linalg.norm(z); x = np.cross([0, 0, 1.0], z); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2 if cx is None else cx, cy=H / 2, k1=k1, bild=[W, H])

def pixel_unabhaengig(K, X):
    """Pinhole + k1 ohne KS.projiziere (eigene Rechnung)."""
    R = cv2.Rodrigues(np.array(K["rvec"]))[0]; p = R @ np.asarray(X, float) + np.array(K["t"]); x, y = p[0] / p[2], p[1] / p[2]; d = 1 + K["k1"] * (x * x + y * y)
    return np.array([K["f_px"] * x * d + K["cx"], K["f_px"] * y * d + K["cy"]])

def ecke_foto(W, H, uv, marker=False):
    """Heller Grund, zwei dunkle Balken kreuzen sich in uv (Kantenschnitt); optional roter Marker."""
    im = np.full((H, W, 3), (200, 205, 210), np.uint8); u, v = int(round(uv[0])), int(round(uv[1]))
    cv2.line(im, (u - 400, v + 130), (u + 400, v - 130), (40, 40, 40), 9); cv2.line(im, (u + 60, v - 400), (u - 60, v + 400), (40, 40, 40), 9)
    rng = np.random.RandomState(1); im = np.clip(im.astype(int) + rng.randint(-6, 7, im.shape), 0, 255).astype(np.uint8)
    if marker: cv2.circle(im, (u, v), 7, (0, 0, 255), -1)
    return im

def gelb_mitte(bild, nahe, r=40):
    h, w = bild.shape[:2]; x0, y0 = max(0, int(nahe[0]) - r), max(0, int(nahe[1]) - r); k = bild[y0:int(nahe[1]) + r, x0:int(nahe[0]) + r].astype(int)
    m = (k[..., 2] > 200) & (k[..., 1] > 200) & (k[..., 0] < 90); ys, xs = np.nonzero(m)
    return None if len(xs) < 10 else (xs.mean() + x0, ys.mean() + y0)

def rot_mitte(bild):
    b = bild.astype(int); m = (b[..., 2] > 200) & (b[..., 1] < 70) & (b[..., 0] < 70); ys, xs = np.nonzero(m)
    return None if len(xs) < 5 else (xs.mean(), ys.mean())

tmp = pfade.temp_ordner("uebersicht_lage_test_")
KAND = np.array([[0, 0, 10.0], [0.3, 0.3, 10.0], [-0.3, 0, 10.3], [0.2, -0.3, 9.8]]); X0 = KAND.mean(0)

# ---------- U1 Projektion, vier Bildlagen ----------
FAELLE = (("Querformat", 2000, 1500, 1.0, None), ("Hochformat", 1500, 2000, 1.0, None), ("EXIF gedreht (Orientation 6)", 1500, 2000, 1.0, 6), ("Foto auf die Haelfte verkleinert", 2000, 1500, 0.5, None))
for name, W, H, skala, exif in FAELLE:
    C = np.array([20.0, 6.0, 9.0]); K = kamera(C, X0 + [0.4, 0.1, 0.3], W=W, H=H, cx=W / 2 + 40)
    uv = pixel_unabhaengig(K, X0); im = ecke_foto(W, H, uv, marker=True)
    if skala != 1.0: im = cv2.resize(im, None, fx=skala, fy=skala, interpolation=cv2.INTER_AREA)
    pfad = os.path.join(tmp, "u1.jpg")
    if exif:
        from PIL import Image
        quer = cv2.rotate(im, cv2.ROTATE_90_COUNTERCLOCKWISE)
        pi = Image.fromarray(cv2.cvtColor(quer, cv2.COLOR_BGR2RGB)); ex = Image.Exif(); ex[274] = 6; pi.save(pfad, quality=95, exif=ex)
    else: cv2.imwrite(pfad, im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    gel = cv2.imread(pfad); pruefe(gel.shape[1] == int(W * skala) and gel.shape[0] == int(H * skala), f"U1 {name}: Foto wird {gel.shape[1]} x {gel.shape[0]} gelesen (erwartet {int(W * skala)} x {int(H * skala)})")
    kand = [(1000.0, 0, 0, C, "f", K, pfad)]; ueb = KS.uebersicht_bauen(kand, X0, KAND, 0.6, radius_m=0.5)
    if ueb is None: pruefe(False, f"U1 {name}: keine Uebersicht"); continue
    bild = cv2.imdecode(np.frombuffer(base64.b64decode(ueb["b64"]), np.uint8), cv2.IMREAD_COLOR); s = ueb["w"] / float(W)
    soll = pixel_unabhaengig(K, KAND.mean(0)) * s; rot = rot_mitte(bild); gl = gelb_mitte(bild, soll)
    # Marker liegt auf X0 = Mitte der Kandidaten (KAND.mean == X0), also muss der gelbe Kreis auf dem roten Marker sitzen
    pruefe(rot is not None and gl is not None and np.hypot(rot[0] - gl[0], rot[1] - gl[1]) <= 3.0 and np.hypot(soll[0] - gl[0], soll[1] - gl[1]) <= 3.0,
           f"U1 {name}: Kreis {None if gl is None else np.round(gl, 1).tolist()} | Marker {None if rot is None else np.round(rot, 1).tolist()} | erwartet {np.round(soll, 1).tolist()} (+- 3 px)")

# ---------- U2/U3: Seite mit gutem und verschobenem Foto ----------
Cs = [np.array(c, float) for c in ([20, 0, 10], [14, 14, 10], [0, 20, 11])]; Cnah = np.array([7.0, 2.0, 10.0])
fotos, kand_alle = [], []
def foto(name, C, cx_fehler=0.0):
    K_wahr = kamera(C, X0 + [0.2, 0.1, 0.1]); uv = pixel_unabhaengig(K_wahr, X0); pfad = os.path.join(tmp, name + ".jpg"); cv2.imwrite(pfad, ecke_foto(2000, 1500, uv), [cv2.IMWRITE_JPEG_QUALITY, 92])
    K = dict(K_wahr, cx=K_wahr["cx"] + cx_fehler); return dict(name=name, K=K, pfad=pfad, kamera_sha256="k" * 64)
for n, C in enumerate(Cs): fotos.append(foto(f"gut{n}", C))
schlecht = foto("falsche_pose", Cnah, cx_fehler=600.0)                      # naechste Kamera, Pose um 600 px daneben (Fall 113428)
seite_fotos = fotos[:2] + [schlecht]; X = KAND.mean(0)
alt = KS.uebersicht_bauen(KS.fotos_als_kand(seite_fotos, X), X, KAND, 1.0, radius_m=0.5)
pruefe(alt["foto"] == "falsche_pose", f"U3 Gegenprobe (alte Regel ohne Lagepruefung): waehlt {alt['foto']} (das Foto mit falscher Pose, groesste Abbildung)")
ueb, lagen = KS.uebersicht_fuer_seite(seite_fotos, KAND)
pruefe(lagen["gut0"]["ok"] and lagen["gut1"]["ok"], f"U3 Fotos mit richtiger Pose haben Lagebeleg (Abstand {lagen['gut0']['abstand_px']} / {lagen['gut1']['abstand_px']} px)")
pruefe(not lagen["falsche_pose"]["ok"], f"U3 Foto mit 600 px verschobener Pose: kein Lagebeleg ({lagen['falsche_pose']['grund'] or lagen['falsche_pose']})")
pruefe(ueb is not None and ueb["foto"] in ("gut0", "gut1") and ueb["lage"]["ok"] and ueb["lage_belegt"] == 2 and ueb["lage_geprueft"] == 3, f"U3 Uebersicht aus Foto {ueb and ueb['foto']} mit Lagebeleg ({ueb and ueb['lage_belegt']} von {ueb and ueb['lage_geprueft']})")
pruefe(ueb["foto"] in [f["name"] for f in seite_fotos], "U2 Uebersichtsfoto steht auf der Seite")
# U2: Auswahl aus Fremdliste (nicht auf der Seite) darf nie vorkommen, auch wenn sie die groesste Abbildung hat
fremd = foto("fremd_nicht_auf_seite", np.array([6.0, -2.0, 10.0]))
u2, _ = KS.uebersicht_fuer_seite(fotos[:2], KAND); pruefe(u2["foto"] in ("gut0", "gut1") and u2["foto"] != fremd["name"], "U2 Fremdfoto (nicht in der Seitenliste) wird nie Uebersicht")

# ---------- U4: kein Beleg-Foto, Seite warnt ----------
nur_schlecht = [foto("schlecht_a", Cnah, 600.0), foto("schlecht_b", Cs[0], -500.0)]
u4, l4 = KS.uebersicht_fuer_seite(nur_schlecht, KAND)
pruefe(u4 is not None and u4["lage"]["ok"] is False and u4["lage_belegt"] == 0, f"U4 ohne Beleg-Foto: Uebersicht da, lage.ok False ({u4 and u4['lage'].get('grund')})")
ecke = dict(name="L", kandidaten=[dict(punkt=p.tolist(), stimmen=s) for p, s in zip(KAND, (17, 14, 10, 9))], fotos=nur_schlecht + fotos[:1], uebersicht=u4, lagen=dict(l4, gut0=KS.lagebeleg(fotos[0]["K"], fotos[0]["pfad"], KAND)))
sp = os.path.join(tmp, "seite.html"); info = KS.seite_bauen([ecke], sp, kamera_bezug="synthetisch"); html = open(sp, encoding="utf-8").read(); E = info["daten"]["ecken"][0]
BS = json.load(open(KS.BESCHREIBUNG))["ecken"]["L"]["satz"]
pruefe(BS in json.dumps(E["beschreibung"], ensure_ascii=False) and "Im Rahmen muss zu sehen sein" in html and "ACHTUNG: Kein Seitenfoto" in html and "Lage unbelegt" in html,
       "U4 Seite erklaert, was im Rahmen zu sehen sein muss, warnt ohne Beleg und markiert Fotos 'Lage unbelegt'")
pruefe(E["uebersicht"]["lage"]["ok"] is False and E["fotos"][0]["lage"]["ok"] is False and E["fotos"][2]["lage"]["ok"] is True, "U4 Seitendaten tragen lage je Foto (schlecht False, gut True)")

print("FEHLER:", len(FEHLER)); sys.exit(1 if FEHLER else 0)
