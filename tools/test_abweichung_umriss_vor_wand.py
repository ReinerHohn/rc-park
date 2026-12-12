#!/usr/bin/env python3
"""test_abweichung_umriss_vor_wand.py - Finder-Luecke "Umriss vor Wand" (12.12.2026, Befund KET184, Auftrag FLECK_ZU_GESTALT Punkt 6, MM35).

Klasse: ein KRUMMER Koerper (Kegelhaube, Rundturm) steht im Foto VOR einer Modellwand. Sein Umriss gegen die Wand ist ein streifender Umriss (Normale
quer zum Sehstrahl). modellkanten() erkannte einen Tiefensprung nur am Abstand des HINTEREN Punkts von der Tangentialebene des VORDEREN Punkts - bei
streifender Normale liegt der Sehstrahl fast IN dieser Ebene, der Wandpunkt dahinter hat Abstand ~0 -> kein Sprung, kein Verdeckungsumriss (mu), keine
innere Kante (mi). Folge: umriss_innen und zuviel_kante sahen den Umriss nie; eine falsche/fehlende obere Form vor der Wand blieb ohne Befund
(gegen Himmel misst zuviel_umriss/fehlt_umriss, dort war es nie blind).

Szene (Bruchstein-Textur wie test_abweichung_bogen_umriss): Turm 8 x 8 x 24 m; vor der +x-Wand ein Rundturm (r 1,6 m, h 10 m) mit Kegelhaube
(Fuss r 2,0 m auf z 10, Spitze z 14,5) - Haube steht oberhalb des Rundturm-Wandkopfs ganz vor der Turmwand (Turm 24 m hoch, nie Himmel dahinter).
  E  Einheit modellkanten: Zylinder vor Wand, Kamera seitlich -> mu traegt den streifenden Umriss (>= 60 % der Zylinderhoehe in Pixeln).
  F  Modell mit zu FLACHER Haube (Spitze z 12,0 statt 14,5) -> Befund (umriss_innen/zuviel_kante/fehlt_kante/versetzt, S >= 0,3, >= 3 Fotos)
     im oberen Haubenkasten (z >= 12).
  G  Gegenprobe Modell = Wahrheit -> kein Befund > 0,3 im Haubenkasten.
  N  Nullkontrolle Kamera-Rauschen 0,1 m / 0,1 Grad, Modell = Wahrheit -> kein Befund > 0,3 im Haubenkasten.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_umriss_vor_wand.py   (~1-2 min, CPU)
"""
import sys, os, math
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichung_bogen_umriss as TB

F = []
RT = dict(x=5.6, y=0.0, r=1.6, h=10.0)
HAUBE = dict(r=2.0, z0=10.0, spitze=14.5)
FORM = ("umriss_innen", "zuviel_kante", "fehlt_kante", "versetzt", "fehlt_bogen")


def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def welt(spitze=HAUBE["spitze"]):
    kern = TB.box(-4, 4, -4, 4, 0, 24)
    z = trimesh.creation.cylinder(radius=RT["r"], height=RT["h"], sections=96); z.apply_translation([RT["x"], RT["y"], RT["h"] / 2])
    k = trimesh.creation.cone(radius=HAUBE["r"], height=spitze - HAUBE["z0"], sections=96); k.apply_translation([RT["x"], RT["y"], HAUBE["z0"]])
    return trimesh.util.concatenate([kern, z, k])


def kameras():
    L = []
    for az in (-55, -40, -25, 25, 40, 55):   # Haube steht aus allen Standpunkten ganz vor der Turmwand (kein Himmel dahinter)
        for j, h in enumerate((3.0, 9.0, 15.0)):
            a = math.radians(az); C = np.array([RT["x"] + 26 * math.cos(a), RT["y"] + 26 * math.sin(a), h])
            L.append((C, (RT["x"], RT["y"], 11.0), f"s{az:+d}_{j}"))
    return L


KASTEN = ((RT["x"] - HAUBE["r"] - 0.4, -HAUBE["r"] - 0.4, 12.0), (RT["x"] + HAUBE["r"] + 0.4, HAUBE["r"] + 0.4, HAUBE["spitze"] + 0.5))


def im_haube(b, rand=0.3): return all(KASTEN[0][i] - rand <= b["mitte"][i] <= KASTEN[1][i] + rand for i in range(3))


def form_befunde(e, s_min):
    return [b for b in e["befunde"] if (set(b.get("teil_arten") or [b["art"]]) & set(FORM)) and im_haube(b) and b["schwere"] >= s_min]


def einheit():
    """E: modellkanten auf einem gerenderten Zylinder vor Wand (ohne Finder-Lauf)."""
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    z = trimesh.creation.cylinder(radius=RT["r"], height=RT["h"], sections=96); z.apply_translation([RT["x"], RT["y"], RT["h"] / 2])
    cyl = trimesh.util.concatenate([TB.box(-4, 4, -4, 4, 0, 24), z])
    a = math.radians(48); C = np.array([RT["x"] + 26 * math.cos(a), RT["y"] + 26 * math.sin(a), 5.0])
    k = TB.kamera(C, (RT["x"], RT["y"], 6.0), "s"); import cv2
    cam = dict(k=k, R=cv2.Rodrigues(np.array(k["rvec"]))[0], nr="e")
    W, H = k["bild"]; P0 = dict(W=W, H=H, f=k["f_px"], cx=k["cx"], cy=k["cy"])
    hit, depth, nrm, cosv, R, t, _ = AF.rendern(cam, RayMeshIntersector(cyl), cyl, P0)
    u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    Xc = np.stack([(u - P0["cx"]) / P0["f"] * depth, (v - P0["cy"]) / P0["f"] * depth, depth], -1)
    P3 = (np.nan_to_num(Xc) - t) @ R
    ms, mi, mw, mu = AF.modellkanten(hit, depth, nrm, punkte=P3, verdeckung=True)
    # Zylinderpixel (Abstand zur Achse ~ r) an der Grenze zur Wand: Zeilen mit mu auf dem Zylinder zaehlen
    rr = np.hypot(P3[..., 0] - RT["x"], P3[..., 1] - RT["y"]); zyl = hit & (np.abs(rr - RT["r"]) < 0.15) & (P3[..., 2] > 0.5) & (P3[..., 2] < RT["h"] - 0.5)
    zeilen = np.unique(np.nonzero(zyl)[0]); mit = np.unique(np.nonzero(zyl & mu)[0])
    ant = len(mit) / max(1, len(zeilen))
    pruef(ant >= 0.6, f"E modellkanten: streifender Zylinderumriss vor Wand traegt mu in {ant:.0%} der Zeilen (>= 60 %)")


def main():
    einheit()
    tmp = __import__("pfade").temp_ordner(prefix="abw_uw_")
    kams = kameras(); wahr = welt()
    sz = TB.szene(tmp, wahr, kams)
    rc, e = TB.lauf(sz, welt(spitze=12.0), "flach")
    B = form_befunde(e, 0.3); B = [b for b in B if b["n_fotos"] >= 3]
    pruef(rc == 0 and bool(B), f"F Haube zu flach (Spitze 12,0 statt 14,5) vor Wand -> Befund im Haubenkasten: {TB.kurz(B)} | alle {TB.kurz(e['befunde'])}")
    rc, e = TB.lauf(sz, wahr, "wahr")
    g = form_befunde(e, 0.3)
    pruef(rc == 0 and not g, f"G Gegenprobe Modell = Wahrheit -> kein Befund > 0,3 im Haubenkasten: {TB.kurz(g)}")
    tmp2 = os.path.join(tmp, "rauschen"); os.makedirs(tmp2)
    sz2 = TB.szene(tmp2, wahr, kams, rauschen=0.1)
    rc, e = TB.lauf(sz2, wahr, "wahr_rauschen")
    n = form_befunde(e, 0.3)
    pruef(rc == 0 and not n, f"N Nullkontrolle Kamera-Rauschen -> kein Befund > 0,3 im Haubenkasten: {TB.kurz(n)}")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
