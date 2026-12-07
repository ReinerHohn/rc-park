#!/usr/bin/env python3
"""test_abweichung_kamerarest.py - BEWEIS fuer die Klasse 'Kamerarest an kleinen, hohen Teilen wird zuviel_umriss' (07.12.2026, Auftrag AF3-FINDER).

ANLASS: Abweichungsfinder Lauf main1206d Fleck #1 West zuviel_umriss (-2,3, 15,3, 52,2) S 2,29, 28/55 Fotos = Knauf der Turmspitze. Zweig af-spitze belegte:
die Knaufmitte liegt je Foto um +-0,3-0,7 m anders (Kamerahoehe an der Spitze, wie profil_punkte.registrierung), die flachen Fotos sind sich einig (+0,1 m).
Der Finder prueft den Umriss nur EINSEITIG: zuviel_umriss (Modell im Foto-Himmel) zaehlt, die Gegenseite (Foto-Knauf ueber dem Modell) waere fehlt_umriss,
braucht aber SegFormer-'building' - Knauf/Nadel heissen 'sky'/'streetlight'. Unter symmetrischem Kamerarest ragt das Modell in rund der Haelfte der Fotos
ueber die Silhouette -> Quote ~0,5 >= MIN_QUOTE 0,3 -> Fleck, obwohl das Modell in der Mitte liegt.
WAHRHEIT (synthetisch, bekannt): Turm 8 x 8 x 20 m + Kegel (r 2,5, h 4) + Nadel (r 0,06, ab z 23,9) + Knauf (Kugel r 0,25 bei z 24,65; Nadel
fuehrt 1 m darueber weiter) - Nadel duenner als die Himmelsbereinigung (5 px), Knauf darueber ein abgeloester Block wie am Schwabentor. Die FOTOS sind mit je Foto um die
Turmmitte gekippter Kamera aufgenommen (Kamerarest wie SfM: Spitze +-dz_i, Fuss gegenlaeufig), die Kameras im Finder sind die nominellen.
  K0 Kamerarest: Modell = Wahrheit, dz_i = +-0,8..1,2 x 0,4 bzw. 0,7 m abwechselnd (af-spitze: +-0,3-0,7) -> KEIN zuviel_umriss mit Schwere > 0 an der Spitze (z >= 24); ALT: Befund S > 0.
  K1 Gegenprobe erfundener Fehler: Modell-Knauf 0,8 m zu hoch (Nadel laenger), gleicher Kamerarest -> zuviel_umriss an der Spitze bleibt (Schwere > 0).
  K2 Gegenprobe erfundener Fehler: Modell-Knauf r 0,6 statt 0,25 (zu dick), gleicher Kamerarest -> zuviel_umriss bleibt (Schwere > 0).
  K3 Nullkontrolle: kein Kamerarest, Modell = Wahrheit -> kein zuviel_umriss an der Spitze.
  K4 Sichtbarkeit (nie still): jeder zuviel_umriss-Befund traegt 'umriss_probe' (zu/gegen/passt je Foto); mindestens ein K0-Befund steht als 'kamerarest_umriss'
     (Schwere 0, schwere_roh) in der Liste.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_kamerarest.py   (~60 s, CPU)
"""
import sys, os, json, math, shutil, glob
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichungsfinder as T

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def spitze(dz=0.0, r_knauf=0.25, knauf_z=24.65):
    """Rumpf (Turm + Kegel) und Spitze (Nadel + Knauf, um dz verschoben) getrennt; Rueckgabe Mesh."""
    rumpf = T.turm(band=False)
    n = trimesh.creation.cylinder(radius=0.06, height=knauf_z + 1.0 - 23.9, sections=12); n.apply_translation([0, 0, 0.5 * (23.9 + knauf_z + 1.0) + dz])
    k = trimesh.creation.icosphere(subdivisions=3, radius=r_knauf); k.apply_translation([0, 0, knauf_z + dz])
    return trimesh.util.concatenate([rumpf, n, k])


def test_himmel_bereinigen():
    """K6 Himmelsbereinigung direkt (Arbeitsbild 1280 x 960): Knauf (14 x 14 px) auf 3 px duenner Nadel (18 px lang) bleibt Bauwerk; Leitung am Turm,
    Isolator auf der Leitung ~100 px weiter und freier Fleck im Himmel bleiben Himmel (Leitungen weg wie bisher)."""
    H, W = 960, 1280; ns = np.zeros((H, W), np.uint8)
    ns[600:, 500:800] = 1                                         # Turm (Bodenblock)
    ns[582:600, 649:652] = 1                                      # Nadel 3 px
    ns[568:582, 643:657] = 1                                      # Knauf
    cv2.line(ns, (799, 610), (1279, 300), 1, 2)                   # Leitung am Turm
    p_ = (np.array([799, 610]) + 100 * np.array([480, -310]) / np.hypot(480, 310)).astype(int)
    ns[p_[1] - 4:p_[1] + 4, p_[0] - 4:p_[0] + 4] = 1                 # Isolator auf der Leitung
    ns[100:110, 200:210] = 1                                      # freier Fleck (Vogel)
    if not hasattr(AF, "himmel_bereinigen"): pruef(False, "K6 himmel_bereinigen fehlt (alter Finder: Bereinigung im Rumpf von himmel())"); return
    sky = AF.himmel_bereinigen(ns == 0)
    pruef(not sky[575, 650], "K6 Knauf auf duenner Nadel bleibt Bauwerk (nicht Himmel); ALT: Himmel")
    pruef(sky[590, 650] and sky[p_[1], p_[0]] and sky[105, 205] and sky[int(610 - 310 * 0.6), int(799 + 480 * 0.6)],
          "K6 Nadel, Leitung, Isolator auf der Leitung und freier Fleck bleiben Himmel")
    pruef(not sky[800, 650], "K6 Turm bleibt Bauwerk")


def main():
    test_himmel_bereinigen()
    tmp = __import__("pfade").temp_ordner(prefix="abwf_kamrest_")
    try:
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
        json.dump([], open(os.path.join(od, "elemente.json"), "w"))
        n = 10
        def fotos(rest, welt=None):
            """Kamerarest wie SfM: jedes Foto mit einer um den Drehpunkt (Turmmitte z 12) gekippten Kamera (Achse = Bildwaagerechte) aufgenommen - die Spitze
            wandert um +-rest m, der Fuss gegenlaeufig um ~rest m, die Kameras im Finder sind die nominellen."""
            for f_ in glob.glob(os.path.join(od, "messprotokoll", "K-*.json")): os.remove(f_)
            piv = np.array([0.0, 0.0, 12.0])
            for i in range(n):
                az = 2 * math.pi * i / n + 0.3; C = np.array([38 * math.cos(az), 38 * math.sin(az), 2.0 + 8 * (i % 3)])
                k = T.kamera(C, T=(0, 0, 16.0), f=1000.0, W=960, H=1280); nr = f"k{i}"
                json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
                dz = (rest if i % 2 == 0 else -rest) * (1.0 + 0.2 * ((i // 2) % 3 - 1))       # +-0,8..1,2 x rest an der Spitze, abwechselnd (symmetrisch)
                d_ = dz / (24.65 - piv[2]); R0, _ = cv2.Rodrigues(np.array(k["rvec"])); achse = R0[0]          # Bildwaagerechte (Welt)
                Rd, _ = cv2.Rodrigues(achse * d_); C2 = piv + Rd @ (C - piv); R2 = R0 @ Rd.T
                kf = dict(k, rvec=cv2.Rodrigues(R2)[0].ravel().tolist(), t=(-R2 @ C2).tolist())
                im, sky = T.foto(welt if welt is not None else spitze(), kf); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
                cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        def lauf(m, name):
            p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
            rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", str(n), "--breite", "1280",
                          "--ohne_seg", "--bilder", "0", "--elemente", "aus"])
            return rc, json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))["befunde"]
        def oben(B, arten=("zuviel_umriss",)):
            return [b for b in B if b["art"] in arten and b["mitte"][2] >= 24.0]
        def kurz(B): return [(b["art"], b["mitte"], b["schwere"], b.get("n_fotos"), b.get("umriss_probe")) for b in B][:4]
        fotos(0.0)
        rc, B = lauf(spitze(), "null")
        pruef(rc == 0 and not [b for b in oben(B) if b["schwere"] > 0], f"K3 Nullkontrolle ohne Kamerarest: kein zuviel_umriss an der Spitze {kurz(oben(B))}")
        kr = []
        for rest in (0.4, 0.7):
            fotos(rest)
            rc, B = lauf(spitze(), f"kamerarest{rest}")
            pruef(rc == 0 and not [b for b in oben(B) if b["schwere"] > 0], f"K0 Kamerarest +-{rest} m an der Spitze -> kein zuviel_umriss mit Schwere > 0: {kurz(oben(B))}")
            kr += oben(B, ("kamerarest_umriss",))
        pruef(bool(kr) and all(b["schwere"] == 0 and b.get("schwere_roh", 0) > 0 and b.get("umriss_probe") for b in kr),
              f"K4 Kamerarest steht sichtbar als kamerarest_umriss (Schwere 0, schwere_roh, umriss_probe): {kurz(kr)}")
        fotos(0.4)
        rc, B = lauf(spitze(dz=0.8), "knauf_hoch")
        z = [b for b in oben(B) if b["schwere"] > 0]
        pruef(bool(z), f"K1 Gegenprobe Knauf 0,8 m zu hoch bleibt zuviel_umriss (Schwere > 0): {kurz(oben(B, ('zuviel_umriss', 'kamerarest_umriss')))}")
        pruef(all(b.get("umriss_probe") for b in z), f"K4 zuviel_umriss traegt umriss_probe: {kurz(z)}")
        rc, B = lauf(spitze(r_knauf=0.6), "knauf_dick")
        pruef(bool([b for b in oben(B) if b["schwere"] > 0]), f"K2 Gegenprobe Knauf r 0,6 statt 0,25 bleibt zuviel_umriss: {kurz(oben(B, ('zuviel_umriss', 'kamerarest_umriss')))}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{'ALLE PRUEFUNGEN BESTANDEN' if not F else f'{len(F)} FEHLER'}")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
