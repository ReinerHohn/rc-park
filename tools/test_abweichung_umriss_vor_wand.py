#!/usr/bin/env python3
"""test_abweichung_umriss_vor_wand.py - Finder-Luecke "Umriss vor Wand" (12.12.2026, Befund KET184, Auftrag FLECK_ZU_GESTALT Punkt 6, MM35).

Klasse: ein KRUMMER Koerper (Kegelhaube, Rundturm) steht im Foto VOR einer Modellwand. Sein Umriss gegen die Wand ist ein streifender Umriss (Normale
quer zum Sehstrahl). modellkanten() erkannte einen Tiefensprung nur am Abstand des HINTEREN Punkts von der Tangentialebene des VORDEREN Punkts - bei
streifender Normale liegt der Sehstrahl fast IN dieser Ebene, der Wandpunkt dahinter hat Abstand ~0 -> kein Sprung, kein Verdeckungsumriss (mu), keine
innere Kante (mi). Folge: umriss_innen und zuviel_kante sahen den Umriss nie; eine ZU GROSSE/zu spitze obere Form vor der Wand (Modellumriss, wo das
Foto Wand zeigt) blieb ohne Befund. Die zu KLEINE Form fand fehlt_kante schon (Fotoumriss auf der Modellwand, gerade Linie mit Farbkante) - F2 sichert
das als Kontrolle. Gegen Himmel misst zuviel_umriss/fehlt_umriss, dort war es nie blind.

Szene (Bruchstein-Textur wie test_abweichung_bogen_umriss, Haube gleich hell wie die Wand): Turm 8 x 8 x 24 m; vor der +x-Wand ein Rundturm (r 1,6 m,
h 10 m) mit GLOCKENhaube (eingeschwungen, Fuss r 2,0 m auf z 10, Spitze z 14,5) - Haube steht oberhalb des Rundturm-Wandkopfs ganz vor der Turmwand
(Turm 24 m hoch, Kameras so gewaehlt, dass nie Himmel dahinter liegt).
  E  Einheit modellkanten: Zylinder vor Wand, Kamera seitlich -> mu traegt den streifenden Umriss (>= 60 % der Zylinderhoehe in Pixeln).
  K  Modell mit falscher Formklasse: KEGEL statt Glocke (gleicher Fuss, gleiche Spitze) -> Befund (umriss_innen/zuviel_kante/fehlt_kante/fehlt_bogen/
     versetzt, S >= 0,3, >= 3 Fotos) im oberen Haubenkasten (z >= 12). ALTER CODE 12.12.: rot (kein Befund).
  F1 Modell mit zu SPITZER Glocke (Spitze z 17,0 statt 14,5) -> Befund im oberen Haubenkasten. ALTER CODE: rot.
  GRENZE (gemessen 12.12.): zu FLACHE Glocke (Spitze 12,0) ohne Farbkante findet weder alter noch neuer Code (Fotoumriss liegt auf der Modellwand, die
  duenne obere Glocke hebt sich nur durch Schattierung ab); mit Farbkante (Albedo 0,55) fanden beide fehlt_kante. Nicht Teil dieser Klasse.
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
SPITZ = 17.0
# Haube und Wand GLEICH hell (nur Bruchstein-Textur): schwerster Fall, keine Farbkante am Umriss - Messung 12.12. mit Albedo 0,55 (Kupfer vor Putz) fand der
# alte Code die Kegelhaube schwach ueber fehlt_bogen (6 Fotos, S 0,6), mit 1,0 gar nicht; der neue in beiden Faellen ueber umriss_innen (S 0,5-1,1).
ALB_HAUBE = 1.0
FORM = ("umriss_innen", "zuviel_kante", "fehlt_kante", "versetzt", "fehlt_bogen")


def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def haube(spitze, profil):
    """Drehkoerper um die Rundturmachse: 'kegel' (gerade Flanke) oder 'glocke' (eingeschwungene Flanke r = R (1 - s)^2, Abweichung zum Kegel bis R/4)."""
    if profil == "kegel":
        k = trimesh.creation.cone(radius=HAUBE["r"], height=spitze - HAUBE["z0"], sections=96)
    else:
        s = np.linspace(0, 1, 25); rz = [(0.0, 0.0)] + [(HAUBE["r"] * (1 - v) ** 2, v * (spitze - HAUBE["z0"])) for v in s[:-1]] + [(0.0, spitze - HAUBE["z0"])]
        k = trimesh.creation.revolve(np.array(rz), sections=96)
    k.apply_translation([RT["x"], RT["y"], HAUBE["z0"]]); return k


def welt(spitze=HAUBE["spitze"], albedo=False, profil="glocke"):
    """Mesh; albedo=True -> (Mesh, Albedo je Flaeche): Haube dunkler als die Wand (Kupfer/Schiefer vor Putz/Stein - wie echt eine Farbkante am Umriss)."""
    kern = TB.box(-4, 4, -4, 4, 0, 24)
    z = trimesh.creation.cylinder(radius=RT["r"], height=RT["h"], sections=96); z.apply_translation([RT["x"], RT["y"], RT["h"] / 2])
    k = haube(spitze, profil)
    m = trimesh.util.concatenate([kern, z, k])
    if not albedo: return m
    a = np.ones(len(m.faces)); a[len(kern.faces) + len(z.faces):] = ALB_HAUBE
    return m, a


def kameras():
    L = []
    for az in (-55, -40, -25, 25, 40, 55):   # Haube steht aus allen Standpunkten ganz vor der Turmwand (kein Himmel dahinter)
        for j, h in enumerate((3.0, 9.0, 15.0)):
            a = math.radians(az); C = np.array([RT["x"] + 26 * math.cos(a), RT["y"] + 26 * math.sin(a), h])
            L.append((C, (RT["x"], RT["y"], 11.0), f"k{az:+d}_{j}"))   # k = Weitwinkel (ganzer Turm im Bild)
    return L


KASTEN = ((RT["x"] - HAUBE["r"] - 0.4, -HAUBE["r"] - 0.4, 12.0), (RT["x"] + HAUBE["r"] + 0.4, HAUBE["r"] + 0.4, SPITZ + 0.5))


def im_haube(b, z0=KASTEN[0][2], rand=0.3):
    k0 = (KASTEN[0][0], KASTEN[0][1], z0); return all(k0[i] - rand <= b["mitte"][i] <= KASTEN[1][i] + rand for i in range(3))


def form_befunde(e, s_min, z0=KASTEN[0][2]):
    return [b for b in e["befunde"] if (set(b.get("teil_arten") or [b["art"]]) & set(FORM)) and im_haube(b, z0) and b["schwere"] >= s_min]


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
    kams = kameras(); wahr, alb = welt(albedo=True)
    sz = TB.szene(tmp, wahr, kams, albedo=alb)
    for key, sp, pr, z0, txt in (("K", HAUBE["spitze"], "kegel", 12.0, "als Kegel statt Glocke"), ("F1", SPITZ, "glocke", 12.0, "zu spitz")):
        rc, e = TB.lauf(sz, welt(spitze=sp, profil=pr), key)
        B = [b for b in form_befunde(e, 0.3, z0) if b["n_fotos"] >= 3]
        pruef(rc == 0 and bool(B), f"{key} Haube {txt} (Spitze {sp} statt {HAUBE['spitze']}) vor Wand -> Befund im Haubenkasten: {TB.kurz(B)} | alle {TB.kurz(e['befunde'])}")
    rc, e = TB.lauf(sz, wahr, "wahr")
    g = form_befunde(e, 0.3, HAUBE["z0"] + 0.5)
    pruef(rc == 0 and not g, f"G Gegenprobe Modell = Wahrheit -> kein Befund > 0,3 im Haubenkasten: {TB.kurz(g)}")
    tmp2 = os.path.join(tmp, "rauschen"); os.makedirs(tmp2)
    sz2 = TB.szene(tmp2, wahr, kams, rauschen=0.1, albedo=alb)
    rc, e = TB.lauf(sz2, wahr, "wahr_rauschen")
    n = form_befunde(e, 0.3, HAUBE["z0"] + 0.5)
    pruef(rc == 0 and not n, f"N Nullkontrolle Kamera-Rauschen -> kein Befund > 0,3 im Haubenkasten: {TB.kurz(n)}")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
