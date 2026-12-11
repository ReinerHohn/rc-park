#!/usr/bin/env python3
"""test_kanten_tiefenprobe_nah.py - Synthetik fuer tools/kanten_tiefenprobe_nah.py (11.12.2026, Finder-Luecke Sued-Torbogen, P-J). Ohne GPU (CPU erzwungen).
Szene: Wand 0,8 m dick (Vorderflaeche x = 0, Normale -x) mit Oeffnung y -1..1, z 0..2 (Laibung = Tiefenkante), Hintergrund-Ebene x = 3; Fotos = Strahl-Render
mit Lambert-Licht (jede Flaeche eigener Grauwert) aus Nahkameras (~6 m, ~1,3 cm/px).
  T1 NULL       Modell = Wahrheit -> alle gemessenen Abschnitte 'passt', |Versatz| <= 1 Gitterschritt, keine 'abweichung'.
  T2 QUER       Sturz 0,25 m zu tief (Oeffnung 1,75 statt 2,0 hoch) -> Sturz-Vorderkante 'abweichung', quer ~ +0,25 (Kante liegt hoeher = weg von der Mitte).
  T3 TIEFE      Wand-Vorderflaeche 0,2 m zu weit vorn (x -0,2) -> Vorderkanten 'abweichung', Versatz tiefe ~ +0,2 (in die Wand), quer ~ 0.
  T4 PARALLAXE  Modell hat die Laibungs-Hinterkante (x 0,8) als VORDERE Kante (Wand nur 0,1 m dick, an der Hinterflaeche) - der Sued-Torbogen-Fall:
                von vorn faellt die Modellkante im Bild fast auf die echte Hinterkante. Nahkameras aus mehreren Richtungen -> Versatz tiefe ~ -0,7 erkannt,
                mit Fenster 0,3 m als 'Spitze am Fensterrand' bzw. mit Fenster 0,9 m als 'abweichung'. Nie 'passt'.
  T5 EINE RICHTUNG  nur Kameras aus einer Richtung -> Tiefe 'unbestimmt' (tiefe_bestimmt False), Querversatz weiter gemessen ('abweichung').
  T6 NACHBARKANTE  dunkles Band 0,4 m ueber dem Sturz (staerkere parallele Kante, wie Steinring-Oberkante am Scheitel) -> Sturz bleibt 'passt'
                (kontrastunabhaengige Fotokanten + naechste Spitze; mit Gradientenbetrag sprang die Spitze auf das Band, quer +0,4).
Rot mit altem Stand: das Werkzeug gab es nicht (Finder sah den Tiefenfehler nur als 'zuviel' 0,08-0,10 m im Bild).
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_kanten_tiefenprobe_nah.py  (rc 0 gruen, 1 rot)"""
import os, sys, math
os.environ["RCPARK_TIEFENPROBE_GPU"] = "cpu"
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np, trimesh
import kanten_tiefenprobe_nah as KT, fotowahl as FW

FEHLER = []
def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b


def wand(vorn=0.0, hinten=0.8, sturz=2.0):
    return box(vorn, hinten, -3, 3, -0.5, 4).difference(box(vorn - 1, hinten + 1, -1, 1, -1, sturz))


def kamera(name, C, ziel=(0.4, 0.0, 1.4), W=480, H=360, f=450.0):
    C = np.asarray(C, float); z = KT._norm(np.asarray(ziel) - C); x = KT._norm(np.cross(z, [0, 0, -1.0])); y = np.cross(z, x)
    R = np.stack([x, y, z]); return FW.Kam(name, R, -R @ C, f, W / 2, H / 2, W, H)


def rendern(szene, k, alb):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    u, v = np.meshgrid(np.arange(k.W) + 0.5, np.arange(k.H) + 0.5)
    d = np.stack([(u - k.cx) / k.f, (v - k.cy) / k.f, np.ones_like(u)], -1).reshape(-1, 3) @ k.R; d = KT._norm(d)
    fid = RayMeshIntersector(szene).intersects_first(np.repeat(k.C[None], len(d), 0), d)
    L = KT._norm([-0.6, -0.35, 0.7]); n = szene.face_normals[np.maximum(fid, 0)]
    hell = 0.25 + 0.75 * np.clip(n @ L, 0, 1); hell = hell * alb[np.maximum(fid, 0)]; hell[fid < 0] = 0.9
    rng = np.random.default_rng(1); img = hell.reshape(k.H, k.W) * 220 + rng.normal(0, 2.0, (k.H, k.W))
    return np.clip(img, 0, 255).astype(np.uint8)


def szene_bilder(kams, band=False):
    w = wand(); hg = box(3.0, 3.2, -6, 6, -1, 6); teile = [w, hg]; al = [np.full(len(w.faces), 0.8), np.full(len(hg.faces), 0.35)]
    if band:   # dunkles Band 0,4-0,6 m ueber dem Sturz auf der Vorderflaeche (Farbe, 1 cm vor der Wand): parallele, staerkere Nachbarkante (Steinring am Scheitel)
        bd = box(-0.01, 0.0, -3, 3, 2.4, 2.6); teile.append(bd); al.append(np.full(len(bd.faces), 0.05))
    s = trimesh.util.concatenate(teile); alb = np.concatenate(al)
    return {n: rendern(s, k, alb) for n, k in kams.items()}


KASTEN = [-0.5, 1.0, -1.5, 1.5, 0.5, 2.5]
N = np.array([-1.0, 0.0, 0.0])


def lauf(modell, kams, bilder, **kw):
    pr = KT.kanten_proben(modell, KASTEN, N)
    mess = KT.proben_messen(pr, kams, bilder, modell, **kw)
    ab = KT.auswerten(pr, mess); KT.zusammenfassen(ab); return ab


def sturz_vorn(ab, z_soll, tol=0.06):
    """Abschnitte der Sturz-Vorderkante (waagrecht, vorderste Kante des Modells: Tiefe < 0,05, z ~ z_soll, |y| < 0,8)."""
    return [e for e in ab if e["tiefe_m"] < 0.05 and abs(e["tangente"][1]) > 0.9 and abs(e["mitte"][2] - z_soll) < tol and abs(e["mitte"][1]) < 0.8]


def main():
    viele = {f"k{i}": kamera(f"k{i}", C) for i, C in enumerate([(-5.5, -3.0, 0.6), (-6.0, -1.0, 2.8), (-6.0, 0.5, 1.0), (-5.6, 2.5, 2.2), (-4.8, 3.6, 0.8), (-5.0, -3.6, 3.2)])}
    bilder = szene_bilder(viele)
    mpx = 6.0 / 450.0
    print(f"Szene: {len(viele)} Kameras, ~{100 * mpx:.1f} cm/px", flush=True)

    # T1 Null
    ab = lauf(wand(), viele, bilder)
    gem = [e for e in ab if e["urteil"] in ("passt", "abweichung")]
    pruef(len(gem) >= 6, f"T1 Null: {len(gem)} Abschnitte gemessen (>= 6)")
    abw = [e for e in gem if e["urteil"] == "abweichung"]
    pruef(not abw, f"T1 Null: keine 'abweichung' (gefunden {len(abw)}: {[ (e['mitte'], e['versatz_tiefe_m'], e['versatz_quer_m']) for e in abw][:3]})")
    sv = sturz_vorn(ab, 2.0)
    pruef(bool(sv) and all(abs(e["versatz_quer_m"]) <= 0.03 and abs(e["versatz_tiefe_m"]) <= 0.05 for e in sv if e["urteil"] == "passt") and any(e["urteil"] == "passt" for e in sv),
          f"T1 Null: Sturz-Vorderkante passt, |quer| <= 0,03, |tiefe| <= 0,05 ({[(e['urteil'], e['versatz_tiefe_m'], e['versatz_quer_m']) for e in sv]})")

    # T2 Querfehler: Sturz 0,25 m zu tief
    ab = lauf(wand(sturz=1.75), viele, bilder); sv = sturz_vorn(ab, 1.75)
    ok = [e for e in sv if e["urteil"] == "abweichung" and abs(e["versatz_quer_m"] - 0.25) <= 0.04]
    pruef(len(sv) > 0 and len(ok) >= 0.6 * len(sv), f"T2 Quer: Sturz-Vorderkante 'abweichung' quer ~ +0,25 in {len(ok)}/{len(sv)} Abschnitten ({[(e['urteil'], e['versatz_quer_m']) for e in sv]})")

    # T3 Tiefenfehler: Vorderflaeche 0,2 m zu weit vorn
    ab = lauf(wand(vorn=-0.2), viele, bilder); sv = sturz_vorn(ab, 2.0)
    ok = [e for e in sv if e["urteil"] == "abweichung" and e["tiefe_bestimmt"] and abs(e["versatz_tiefe_m"] - 0.2) <= 0.05 and abs(e["versatz_quer_m"]) <= 0.04]
    pruef(len(sv) > 0 and len(ok) >= 0.6 * len(sv), f"T3 Tiefe: Sturz-Vorderkante tiefe ~ +0,2 in {len(ok)}/{len(sv)} ({[(e['urteil'], e['versatz_tiefe_m'], e['versatz_quer_m']) for e in sv]})")

    # T4 Parallaxe-Fall: Modell-Vorderkante an der echten Hinterkante (Wand x 0,7..0,8)
    m4 = wand(vorn=0.7, hinten=0.8)
    ab = lauf(m4, viele, bilder); sv = sturz_vorn(ab, 2.0)
    pruef(len(sv) > 0 and all(e["urteil"] != "passt" or (abs(e["versatz_tiefe_m"] - 0.1) <= 0.12 and abs(e["versatz_quer_m"]) <= 0.04) for e in sv),
          f"T4 Parallaxe (Fenster 0,3): 'passt' nur an der echten Hinterkante (0,1 hinter der Modellkante, unter der Tiefenaufloesung) ({[(e['urteil'], e['versatz_tiefe_m'], e['versatz_quer_m']) for e in sv]})")
    ab = lauf(m4, viele, bilder, fenster_tiefe=0.9); sv = sturz_vorn(ab, 2.0)
    ok = [e for e in sv if e["urteil"] == "abweichung" and abs(e["versatz_tiefe_m"] + 0.7) <= 0.06]
    pruef(len(sv) > 0 and len(ok) >= 0.6 * len(sv), f"T4 Parallaxe (Fenster 0,9): tiefe ~ -0,7 in {len(ok)}/{len(sv)} ({[(e['urteil'], e['versatz_tiefe_m'], e['versatz_quer_m']) for e in sv]})")

    # T5 eine Richtung: alle Kameras fast auf einem Strahl zur Wandmitte (nur Abstand verschieden)
    eine = {f"e{i}": kamera(f"e{i}", (-d, 0.2 * d / 6, 1.4 + 0.05 * i)) for i, d in enumerate((4.5, 5.0, 5.5, 6.0))}
    b5 = szene_bilder(eine)
    ab = lauf(wand(sturz=1.75), eine, b5); sv = [e for e in sturz_vorn(ab, 1.75) if e["urteil"] in ("passt", "abweichung")]
    pruef(len(sv) > 0 and all(not e["tiefe_bestimmt"] for e in sv), f"T5 eine Richtung: Tiefe unbestimmt ({[(e['parallaxe_grad'], e['tiefe_bestimmt']) for e in sv]})")
    # quer: echte Vorderkante +0,25 ODER die Hinterkante der Laibung, die in der Zeile a = 0 bei ~ +0,19 liegt (eine Richtung trennt die Tiefen nicht)
    pruef(len(sv) > 0 and all(e["urteil"] == "abweichung" and 0.15 <= e["versatz_quer_m"] <= 0.3 for e in sv), f"T5 eine Richtung: quer weiter 'abweichung' +0,15..0,30 ({[e['versatz_quer_m'] for e in sv]})")

    # T6 staerkere parallele Nachbarkante 0,4 m ueber dem Sturz (Modell ohne Band, Sturz richtig): naechste Spitze, nicht die hoechste
    b6 = szene_bilder(viele, band=True)
    ab = lauf(wand(), viele, b6); sv = sturz_vorn(ab, 2.0)
    pruef(len(sv) > 0 and all(e["urteil"] == "passt" for e in sv), f"T6 Nachbarkante: Sturz passt trotz Band +0,4 ({[(e['urteil'], e['versatz_quer_m'], e.get('hoechste_spitze')) for e in sv]})")

    print("GRUEN" if not FEHLER else f"ROT {len(FEHLER)}", flush=True)
    return 0 if not FEHLER else 1


if __name__ == "__main__":
    sys.exit(main())
