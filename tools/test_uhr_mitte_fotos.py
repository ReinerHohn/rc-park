#!/usr/bin/env python3
"""test_uhr_mitte_fotos.py - Uhr-Mitte aus den Fotos statt aus dem Wandbild (09.12.2026, Planschritt G3: Sued-Uhr 18 cm unter der Fotomitte, Nord-Uhr
schwankte zwischen Laeufen 31,83..32,37 m). KLASSE: Lage eines Bauteils aus EINEM Bild (feines Wandbild = Bezugsfoto auf der Messflaeche).
Synthetisch (netzfrei, < 30 s), Werte sind Testgeometrie, kein Objektmass:
  (1) VIELE VARIANTEN in einem Test: drei Uhren (Ring vor / hinter / in der Messflaeche, Wandbild-Mitte +-0,1..0,3 m daneben, verschiedene Hoehen und
      Kamerasaetze) -> mitte_aus_fotos trifft u/z <= 2 cm, Tiefe w <= 5 cm; Ziffernring (0,65 R) als Stoerkreis im Bild.
  (2) GEGENPROBE: Wandbild-Mitte schon richtig -> bleibt (<= 1 cm).
  (3) NICHTS GEFUNDEN: leere Fotos -> ok False mit Grund, mitte_setzen laesst u/z unveraendert und schreibt 'ROT UHR-MITTE'.
  (4) EIN STANDPUNKT: alle Kameras an einem Ort (< foto_suche.STANDPUNKT_M) -> ok False (V3-Rezept B1: >= 3 Standpunkte).
  (5) QUELLTEXT: mitte_aus_fotos/mitte_setzen ohne Objekt-/Fassaden-/Foto-Literale.
ECHT (optional, nicht im Schnelltest): --echt <uhren_auto.json> <objekt.json> <daten> - prueft je Uhr, dass die gespeicherte Mitte die Foto-Mitte ist
  (|z_gespeichert - z_fotos| <= max(3 SE, foto_suche.TOL_M)); rot = Mitte nicht aus den Fotos (alter Stand)."""
import os, sys, re, json, inspect
import numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import fotowahl as FW, foto_suche as FS
import uhren_wandbild as UW

fehler = []
def pruef(b, t):
    print(("OK     " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)


def kamera(name, C, ziel, f=3600.0, W=4000, H_=3000):          # Handy 12 MP
    C = np.asarray(C, float); v = np.asarray(ziel, float) - C; ez = v / np.linalg.norm(v); ex = np.cross(ez, [0, 0, 1.0]); ex /= np.linalg.norm(ex); ey = np.cross(ez, ex)
    R = np.stack([ex, ey, ez]); return FW.Kam(name, R, -R @ C, f, W / 2, H_ / 2, W, H_)


def bilder(kams, F, u, z, w, r):
    B = {}
    for nm, k in kams.items():
        b = np.full((k.H, k.W), 200, np.uint8)                              # helle Wand, dunkle Scheibe, mittleres Innenfeld (Ziffernring = Stoerkreis)
        for rr, col in ((r, 60), (0.65 * r, 140)):
            t_ = np.linspace(0, 2 * np.pi, 720, endpoint=False)                   # Wahrheit unabhaengig vom Werkzeug: Welt x = u, y = w, z
            x, y, _ = k.proj(np.c_[u + rr * np.cos(t_), w + 0 * t_, z + rr * np.sin(t_)]); cv2.fillPoly(b, [np.c_[x, y].round().astype(np.int32)], col, cv2.LINE_AA)
        B[nm] = b
    return B


if not hasattr(UW, "mitte_aus_fotos"):                                  # alter Stand: Mitte nur aus dem Wandbild -> sichtbar ROT statt Absturz
    pruef(False, "(0) uhren_wandbild.mitte_aus_fotos fehlt - Uhr-Mitte kommt nur aus dem Wandbild (EIN Bezugsfoto)")
    print(f"ERGEBNIS: {len(fehler)} Fehler: " + " | ".join(fehler)); sys.exit(1)
F = dict(id="t0", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])          # Welt x = u, y = w (aussen), z = z
VAR = [  # (Wahrheit u, z, w), Wandbild-Versatz (du, dz), Radius, Kameras (x, y, Hoehe)
    ((0.10, 30.0, -0.40), (0.05, 0.25), 2.5, [(-20, 40, 1.5), (0, 35, 1.6), (15, 60, 1.2), (-5, 12, 1.7), (8, 15, 1.5)]),
    ((-0.20, 24.0, 0.30), (-0.10, -0.30), 2.0, [(10, 30, 1.5), (-12, 25, 1.4), (0, 55, 2.0), (4, 10, 1.6)]),
    ((0.00, 18.0, 0.00), (0.00, 0.12), 1.5, [(-8, 20, 1.5), (6, 22, 1.5), (0, 40, 1.3)]),
]
for i, ((u, z, w), (du, dz), r, Cs) in enumerate(VAR):
    kams = {f"k{i}_{j}": kamera(f"k{i}_{j}", (cx, cy, ch), (u, w, z)) for j, (cx, cy, ch) in enumerate(Cs)}; B = bilder(kams, F, u, z, w, r)
    M = UW.mitte_aus_fotos(F, dict(u=u + du, z=z + dz, d_aussen=2 * r), kams, B.get, w0=0.0)
    pruef(M["ok"] and abs(M["u"] - u) <= 0.02 and abs(M["z"] - z) <= 0.02 and abs(M["w"] - w) <= 0.05,
          f"(1) Variante {i}: Wahrheit u {u} z {z} w {w}, Wandbild {u + du:.2f}/{z + dz:.2f} -> {M.get('u')}/{M.get('z')} w {M.get('w')} ({M['grund'][:120]})")
    if i == 0:
        M2 = UW.mitte_aus_fotos(F, dict(u=u, z=z, d_aussen=2 * r), kams, B.get, w0=w)
        pruef(abs(M2["u"] - u) <= 0.01 and abs(M2["z"] - z) <= 0.01, f"(2) Gegenprobe: Wandbild-Mitte richtig -> bleibt ({M2.get('u')}/{M2.get('z')}, {M2['grund'][:80]})")
        leer = {k_: np.full((kk.H, kk.W), 90, np.uint8) for k_, kk in kams.items()}
        M3 = UW.mitte_aus_fotos(F, dict(u=u + du, z=z + dz, d_aussen=2 * r), kams, leer.get, w0=0.0)
        pruef(not M3["ok"] and M3.get("grund"), f"(3) leere Fotos -> nicht belegt: {M3.get('grund')}")
        U = dict(u=u + du, z=z + dz, d_aussen=2 * r)
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): UW.mitte_setzen(U, F, "/nicht/da/objekt.json", "/nicht/da/fassade_fein", {})
        pruef(U["u"] == u + du and U["z"] == z + dz and "ROT UHR-MITTE" in buf.getvalue() and not U["mitte_fotos"]["ok"],
              f"(3) mitte_setzen ohne Kameras: Wandbild bleibt, laut ROT ({buf.getvalue().strip()[:120]})")
        k1 = {f"s{j}": kamera(f"s{j}", (0.2 * j, 35, 1.5), (u, w, z)) for j in range(4)}; B1 = bilder(k1, F, u, z, w, r)
        M4 = UW.mitte_aus_fotos(F, dict(u=u + du, z=z + dz, d_aussen=2 * r), k1, B1.get, w0=0.0)
        pruef(not M4["ok"] and "Standpunkt" in M4.get("grund", ""), f"(4) ein Standpunkt (4 Fotos < {FS.STANDPUNKT_M} m) -> nicht belegt: {M4.get('grund')}")

import ast, textwrap
for fn in (UW.mitte_aus_fotos, UW.mitte_setzen):
    t_ = ast.parse(textwrap.dedent(inspect.getsource(fn))).body[0]; t_.body = t_.body[1:]      # ohne Docstring und Kommentare
    src = ast.unparse(t_)
    lit = re.findall(r"\b(?:f0\d|schwab\w*|IMG_\d+|\d{2}\.\d+)\b", src)
    pruef(not lit, f"(5) {fn.__name__} ohne Objekt-/Foto-Literale: {lit}")

if len(sys.argv) > 1 and sys.argv[1] == "--echt":
    uj, objp, daten = sys.argv[2:5]; J = json.load(open(uj))
    FF = {f["id"]: f for f in json.load(open(os.path.join(daten, "fassade_fein", "fassaden.json")))["fassaden"]}
    kams, bl, _ = FS.kameras_objekt(objp, daten)
    from wandbild_daten import messflaeche_w
    for fid, Fa in J.items():
        for U in (Fa.get("uhren") or []) if isinstance(Fa, dict) else []:
            M = UW.mitte_aus_fotos(FF[fid], U, kams, bl, w0=float(messflaeche_w(FF[fid], U["z"])))
            tol = max(3 * float(M.get("z_se") or 0), FS.TOL_M); dzz = (M.get("z") or float("nan")) - U["z"]
            pruef(M["ok"] and abs(dzz) <= tol and abs(M["u"] - U["u"]) <= tol,
                  f"ECHT {fid}: gespeichert u {U['u']} z {U['z']} - Fotos u {M.get('u')} z {M.get('z')} w {M.get('w')} (dz {dzz:+.3f}, Tol {tol:.3f}; {M.get('grund', '')[:150]})")

print(f"ERGEBNIS: {len(fehler)} Fehler" + (": " + " | ".join(fehler) if fehler else ""))
sys.exit(1 if fehler else 0)
