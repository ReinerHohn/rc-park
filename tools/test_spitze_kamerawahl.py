#!/usr/bin/env python3
"""test_spitze_kamerawahl.py - LATERNE FEHLT, weil spitze_aus_umriss die Kameras alphabetisch kappte (28.11.2026). Ohne echte Dateien, < 30 s.

Anlass (Kette 1128g, Schwabentor-1122): Laterne/Zwiebel mit Knauf fehlte auf dem Turmdach. Ursache: seit Commit 53ee60c89 (flaeche_ortho.kameras_laden nimmt die
registrierten Zusatzfotos ueber kamera.bild_datei auf, +390 Kameras 'IMG_2026...') standen die Zusatzfotos alphabetisch VOR 'commons_'/'eigen__';
spitze_aus_umriss nahm sorted(cams)[:--max-fotos 400] -> 390 Zusatzfotos (ohne Himmelsmaske im Cache: 'keine Himmelsmaske' 393) + 10 Bestandsfotos,
nur 4 Fotos aus 2 Richtungen sahen die Spitze -> rc 4 -> Stufe bauplan_laterne_foto uebersprungen (rc 3) -> keine Laterne gebaut.

A) Ende-zu-Ende: 400 Kameras 'IMG_*' ohne Himmelsmaske (alphabetisch zuerst) + 12 Kameras 'eigen__*' rundum mit analytischer Himmelsmaske einer Turmspitze
   mit Laterne. Soll: Spitze gueltig (rc 0), Spitze auf 0,3 m, >= 10 Fotos. ROT mit dem alten Weg (rc 4, 'Spitze nur in 0 Fotos').
B) Kappung --max-fotos 6 waehlt ueber die Blickrichtungen verteilt (>= 3 Sektoren), nicht die ersten 6 Namen.
C) reihenfolge(): Rundlauf ueber Sektoren, jeder Sektor kommt vor der zweiten Kamera eines Sektors."""
import sys, os, json, math, tempfile, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, flaeche_ortho as FO, spitze_aus_umriss as SU

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

AX = np.array([1.0, -2.0]); Z_TRAUFE, Z_HALS, Z_KREMPE, Z_HAUBE, Z_NADEL0, Z_SPITZE = 40.0, 46.0, 48.5, 50.5, 51.5, 53.0
def halb(z):
    if z < Z_TRAUFE: return 3.0, True
    if z < Z_HALS: return 3.6 - 2.8 * (z - Z_TRAUFE) / (Z_HALS - Z_TRAUFE), True
    if z < Z_KREMPE: return 0.8, False
    if z < Z_HAUBE: return 1.3, False
    if z < Z_NADEL0: return 1.3 - 1.1 * (z - Z_HAUBE) / (Z_NADEL0 - Z_HAUBE), False
    if z <= Z_SPITZE: return 0.15, False
    return None, False
def ring(z):
    h, e = halb(z)
    if h is None: return None
    if e: return np.array([[AX[0] + sx * h, AX[1] + sy * h, z] for sx in (-1, 1) for sy in (-1, 1)])
    return np.array([[AX[0] + h * math.cos(w), AX[1] + h * math.sin(w), z] for w in np.linspace(0, 2 * math.pi, 32, endpoint=False)])
WI, HI, F = 1000, 1400, 900.0
def kamera(az, dist, h, ziel_z=40.0):
    C = np.array([AX[0] + dist * math.cos(az), AX[1] + dist * math.sin(az), h]); zv = np.array([AX[0], AX[1], ziel_z]) - C; zv /= np.linalg.norm(zv)
    xv = np.cross(zv, [0, 0, 1.0]); xv /= np.linalg.norm(xv); yv = np.cross(zv, xv); Rm = np.stack([xv, yv, zv])
    return dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=(-Rm @ C).tolist(), f_px=F, cx=WI / 2, cy=HI / 2, k1=0.0)
def maske(c):
    m = np.zeros((HI, WI), np.uint8); zs = np.arange(0.0, Z_SPITZE + 1e-9, 0.04)
    for a, b in zip(zs[:-1], zs[1:]):
        P = np.vstack([r for r in (ring(a), ring(min(b, Z_SPITZE))) if r is not None]); p, zc, _ = FO.projektion(P, c)
        if (zc > 0).all(): cv2.fillConvexPoly(m, cv2.convexHull(np.round(p).astype(np.int32)), 255)
    return m == 0

def objekt_bauen(td, n_ohne=400, n_mit=12):
    os.makedirs(os.path.join(td, "messprotokoll")); fd = os.path.join(td, "fotos"); os.makedirs(fd); au = os.path.join(td, "audit"); hc = os.path.join(au, "himmel_cache"); os.makedirs(hc)
    for i in range(n_ohne):                                                                 # Zusatzfotos: alphabetisch zuerst, Himmelsmaske fehlt (noch nicht gerechnet)
        nr = f"IMG_20261126_{i:06d}"; c = kamera(2 * math.pi * i / n_ohne, 30.0, 1.6)
        open(os.path.join(fd, nr + ".jpg"), "wb").write(b"x"); json.dump(dict(kamera=c), open(os.path.join(td, "messprotokoll", f"K-{nr}.json"), "w"))
    masken = []
    for i in range(n_mit):
        nr = f"eigen__{i:03d}"; c = kamera(2 * math.pi * i / n_mit + 0.2, 55 + 8 * (i % 3), 1.6 + (i % 2) * 6)
        open(os.path.join(fd, nr + ".jpg"), "wb").write(b"x"); json.dump(dict(kamera=c), open(os.path.join(td, "messprotokoll", f"K-{nr}.json"), "w")); masken.append((nr, c))
    for nr, c in masken: cv2.imwrite(os.path.join(hc, f"umriss_{nr}.png"), (maske(c) * 255).astype(np.uint8))   # nach den Fotos geschrieben (mtime >= Foto)
    prof = [[round(z, 2), -h, h, -h, h, 500, []] for z in np.arange(Z_TRAUFE - 4, 49.0, 0.5) for h in [halb(z)[0]]]
    json.dump(dict(o=AX.tolist(), d=[1, 0], n=[0, 1], z0=Z_TRAUFE - 4, schritt=0.5, wand_halb=[3, 3], scheiben=prof, achse_uv=[0.0, 0.0]), open(os.path.join(au, "dach_profil.json"), "w"))
    oj = os.path.join(td, "objekt.json"); json.dump(dict(name="test", fotos_dir=fd), open(oj, "w")); return oj

with tempfile.TemporaryDirectory() as td:
    oj = objekt_bauen(td)
    r = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "spitze_aus_umriss.py"), oj], capture_output=True, text=True, timeout=600)
    E = json.load(open(os.path.join(td, "audit", "dach_profil.json"))).get("spitze_foto", {})
    print("     " + " | ".join(l for l in r.stdout.splitlines() if l.startswith(("Fotos mit", "SPITZE", "UNGUELTIG")))[:300])
    pruef(r.returncode == 0 and E.get("gueltig"), f"A) 400 Kameras ohne Maske vorn: Spitze trotzdem gueltig (rc {r.returncode}, {E.get('grund')}) - sonst fehlt die Laterne")
    pruef(E.get("fotos", 0) >= 10, f"A) Fotos mit Spitze {E.get('fotos')} (Soll >= 10 von 12 Bestandsfotos)")
    pruef(E.get("spitze_z") is not None and abs(E["spitze_z"] - Z_SPITZE) <= 0.3, f"A) Spitze z {E.get('spitze_z')} (Soll {Z_SPITZE} +- 0,3)")
    r = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "spitze_aus_umriss.py"), oj, "--max-fotos", "6", "--nur-messen"], capture_output=True, text=True, timeout=600)
    z = [l for l in r.stdout.splitlines() if l.startswith("Fotos mit")]
    sek = len(z[0].split("Sektoren [")[1].split("]")[0].split(",")) if z and "Sektoren [" in z[0] and "[]" not in z[0] else 0
    pruef(sek >= 3, f"B) --max-fotos 6: Auswahl ueber {sek} Richtungssektoren verteilt (Soll >= 3): {z[0][:160] if z else r.stdout[-200:]}")

if hasattr(SU, "reihenfolge"):
    eintr = [(f"n{i:02d}", az) for i, az in enumerate([1, 2, 3, 4, 50, 100, 181, 182, 270])]
    o = SU.reihenfolge(eintr, 45)
    erste = [int((dict(eintr)[n] % 360) // 45) for n in o[:5]]
    pruef(len(o) == len(eintr) and len(set(erste)) == 5, f"C) reihenfolge: erste 5 aus 5 Sektoren ({erste})")
else: pruef(False, "C) spitze_aus_umriss.reihenfolge fehlt")

print(f"{'FEHLER: ' + str(len(fehler)) if fehler else 'alle Tests bestanden'}")
sys.exit(1 if fehler else 0)
