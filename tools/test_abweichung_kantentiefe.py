#!/usr/bin/env python3
"""test_abweichung_kantentiefe.py - BEWEIS fuer die Finder-Art 'kantentiefe' (06.12.2026, Befund BL15 Durchfahrt-Decke, Grenze aus Zweig finder-innen
0030d4120): GLATTER Formfehler - Modellflaeche ohne Modellkante dort, wo die Fotos Kanten zeigen, aber in anderer Tiefe. Der Kantenvergleich im Bild
sieht das nie (keine Modellkante, Fotokanten kurz unter MIN_LINIE_M). Neu: Fotokanten (auch kurze LSD-Segmente) per Tiefen-Sweep entlang des
Sehstrahls in mehreren Fotos verorten und den Abstand zur Modellflaeche messen.
Verwandt: tools/abweichungsfinder.py (kantentiefe, kt_quelle), tools/test_abweichung_innen.py (Szene Durchfahrt, Kameras), tools/test_abweichungsfinder.py
(kamera, foto), tools/kanten_tiefe_sweep.py (gleiches Prinzip ueber Stabilitaetskarten, GPU).

Szene D (innen) = Turm 8 x 8 x 20 m mit Durchfahrt (wie test_abweichung_innen): Wahrheit flache Decke 7,0 m mit dunklen Balkenstuecken 0,35 x 0,25 m
(Kanten kuerzer als MIN_LINIE_M), Innenflaechen gleich hell (weisser Putz: Ecke Wand/Decke im Foto unsichtbar). Szene F (Fassade) = glatter Turm, auf der
+x-Fassade dunkle Platten 0,3 x 0,3 m (1 cm stark).
  D0 Luecke reproduziert: die Kanten-/Umriss-Arten melden an der Decke nichts Deutliches (S < 0,5) - sonst prueft der Test nicht die Grenze.
  D1 Modell Gewoelbe (Scheitel 6,5): Befund 'kantentiefe' an der Decke innen, >= 3 Fotos, Fotokanten HINTER der Modellflaeche (tiefe_m > 0), seite Innen.
  D2 Gegenprobe Modell flache Decke 7,0 ohne Balken (6 cm): kein kantentiefe innen mit Schwere > 0,3.
  D3 Nullkontrolle Modell = Wahrheit: kein kantentiefe irgendwo.
  F1 Fassade +x im Modell 0,6 m zu weit vorn: kantentiefe an +x mit tiefe_m > +0,3.   F2 Fassade 0,5 m zu weit hinten: tiefe_m < -0,3.
     Beide: KEIN Befund mit falschem Vorzeichen (regelmaessiges Plattenraster = Fehlzuordnung entlang der Epipolaren; Konkurrenz-Anteil KT_ANTEIL).
  F3 Gegenprobe glatter Turm (Platten 1 cm): kein kantentiefe.
  Q  Quelltext: kantentiefe() ohne Einzelfall-Literale (Durchfahrt/Decke/Fassade/Fotonamen).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_kantentiefe.py   (~2 min, CPU)
"""
import sys, os, json, math, inspect, re
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichungsfinder as TA
import test_abweichung_innen as TI

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def balkendecke():
    """Wahrheit D: Turm mit Durchfahrt, flache Decke 7,0, Balkenstuecke darunter (Kanten 0,25-0,35 m)."""
    T = [TI.turm_durchfahrt("flach")]
    for x in np.arange(-3.0, 3.01, 0.8):
        for y in np.arange(-1.6, 1.61, 0.8): T.append(TI.box(x - 0.175, x + 0.175, y - 0.125, y + 0.125, 6.94, 7.0))
    return T


def albedo_putz(mesh, dunkel_ab):
    """Innenflaechen der Durchfahrt gleich hell (weisser Putz, Ecke Wand/Decke unsichtbar), Balken (Flaechen ab Index dunkel_ab) dunkel."""
    n = np.asarray(mesh.face_normals); c = np.asarray(mesh.triangles_center)
    hell = 60 + 160 * np.abs(n @ np.array([0.5, 0.3, 0.8]) / np.linalg.norm([0.5, 0.3, 0.8]))
    v = np.asarray(mesh.triangles); e = 1e-6
    wand = (np.abs(n[:, 1]) > 0.99) & (np.abs(np.abs(v[:, :, 1]) - 2.0) < e).all(1)                 # Seitenwaende y = +-2 (ganze Flaeche, oben verdeckt)
    im_gang = (np.abs(v[:, :, 1]) <= 2.0 + e).all(1) & (v[:, :, 2] <= 7.0 + e).all(1)
    stirn = (np.abs(n[:, 0]) > 0.99) & (np.abs(v[:, :, 0]) >= 4.0 - e).all(1)                    # Aussenfront der Boegen bleibt normal schattiert
    a = np.ones(len(n)); innen = wand | (im_gang & ~stirn); innen[dunkel_ab:] = False; del c
    a[innen] = 200.0 / hell[innen]; a[dunkel_ab:] = 70.0 / hell[dunkel_ab:]
    return a


def platten_turm(x_front=4.0, platten=True):
    """Szene F: glatter Turm 8 x 8 x 20, +x-Fassade bei x_front; optional dunkle Platten 0,3 x 0,3 x 0,01 auf der Wahrheitsfassade x 4,0."""
    T = [TI.box(-4, x_front, -4, 4, 0, 20)]
    if platten:
        for y in np.arange(-3.0, 3.01, 0.7):
            for z in np.arange(2.0, 16.01, 0.7): T.append(TI.box(4.0, 4.01, y - 0.15, y + 0.15, z - 0.15, z + 0.15))
    return T


def szene(tmp, name, wahr_teile, kams, albedo_fn):
    od = os.path.join(tmp, name, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); hc = os.path.join(od, "audit", "himmel_cache"); os.makedirs(hc)
    fd = os.path.join(tmp, name, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, name, "modelle", "stl")); sd = os.path.join(tmp, name, "seg"); os.makedirs(sd)
    json.dump({"1": "building", "2": "sky", "3": "road"}, open(os.path.join(sd, "namen.json"), "w"))
    obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
               seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
    op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
    n0 = len(wahr_teile[0].faces); wahr = trimesh.util.concatenate(wahr_teile); alb = albedo_fn(wahr, n0)
    for C, T, nr in kams:
        k = TA.kamera(C, T=T); json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
        im, sky = TA.foto(wahr, k, albedo=alb); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
        seg = np.where(sky, 2, 1).astype(np.uint8); seg[-40:] = 3; cv2.imwrite(os.path.join(sd, f"{nr}.png"), seg)
        cv2.imwrite(os.path.join(hc, f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
    return dict(tmp=os.path.join(tmp, name), op=op, sd=sd)


def lauf(sz, m, name, extra=()):
    p = os.path.join(sz["tmp"], "modelle", "stl", name + ".stl"); m.export(p)
    rc = AF.main([sz["op"], "--stl", p, "--root", sz["tmp"], "--aus", os.path.join(sz["tmp"], "aus"), "--name", name, "--kameras", "0", "--breite", "800",
                  "--seg_dir", sz["sd"], "--wolke", "aus", "--elemente", "aus", "--bilder", "0", *extra])
    return rc, json.load(open(os.path.join(sz["tmp"], "aus", name, "abweichungen.json")))


def kt(e): return [b for b in e["befunde"] if b["art"] == "kantentiefe"]
def kurz(L): return [(b["art"], b.get("seite"), [round(v, 1) for v in b["mitte"]], b["schwere"], b.get("n_fotos"), b.get("tiefe_m")) for b in L][:5]


def main():
    tmp = __import__("pfade").temp_ordner(prefix="abw_kt_")
    # ---- Szene D: Durchfahrt mit Balkendecke
    kams = [(np.array([40 * math.cos(2 * math.pi * i / 8 + 0.3), 40 * math.sin(2 * math.pi * i / 8 + 0.3), 3.0 + 20 * (i % 2)]), (0, 0, 12.0), f"k{i}") for i in range(8)]
    kams += [(C, T, f"innen{i}") for i, (C, T) in enumerate(TI.innen_kameras())]
    kams += [(np.array([5.5 * sx, 0.8 * sy, 1.7]), (0.0, -0.3 * sy, 6.5), f"tief{i}") for i, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1)))]
    sz = szene(tmp, "D", balkendecke(), kams, albedo_putz)
    def decke(b): return abs(b["mitte"][0]) <= 3.4 and abs(b["mitte"][1]) <= 2.2 and 4.4 <= b["mitte"][2] <= 7.6
    rc, e = lauf(sz, TI.turm_durchfahrt("gewoelbe"), "gewoelbe")
    alt = [b for b in e["befunde"] if decke(b) and b["art"] not in ("kantentiefe", "ungeprueft") and b["schwere"] >= 0.5]
    pruef(rc == 0 and not alt, f"D0 Luecke reproduziert: Kanten-/Umriss-Arten an der Decke ohne deutlichen Befund {kurz(alt)}")
    d1 = [b for b in kt(e) if decke(b)]
    pruef(rc == 0 and any(b["n_fotos"] >= 3 and b["tiefe_m"] > 0 and b["schwere"] > 0 and b["seite"] == "Innen" for b in d1),
          f"D1 Gewoelbe statt flacher Balkendecke -> kantentiefe innen an der Decke, Fotokanten hinter dem Modell: {kurz(d1)} | alle kt {kurz(kt(e))} | "
          f"Probe {e.get('kantentiefe')}")
    rc, e = lauf(sz, trimesh.util.concatenate([TI.turm_durchfahrt("flach")]), "flach")
    d2 = [b for b in kt(e) if decke(b) and b["schwere"] > 0.3]
    pruef(rc == 0 and not d2, f"D2 Gegenprobe flache Decke ohne Balken -> kein kantentiefe innen > 0,3: {kurz(d2)} | Probe {e.get('kantentiefe')}")
    rc, e = lauf(sz, trimesh.util.concatenate(balkendecke()), "wahr")
    pruef(rc == 0 and not kt(e), f"D3 Nullkontrolle Modell = Wahrheit -> kein kantentiefe: {kurz(kt(e))}")
    # ---- Szene F: Fassade mit Platten (anderes Bauteil, andere Richtung, beide Vorzeichen)
    kams = [(np.array([40 * math.cos(a), 40 * math.sin(a), 3.0 + 20 * (i % 2)]), (0, 0, 12.0), f"k{i}") for i, a in enumerate(np.radians(np.arange(75, 290, 42)))]
    kams += [(np.array([16.0, y, z]), (4.0, 0.3 * y, z + 3.0), f"front{i}") for i, (y, z) in enumerate((y, z) for y in (-8.0, 0.0, 8.0) for z in (1.7, 5.0, 8.5))]
    sz = szene(tmp, "F", platten_turm(), kams, lambda m, n0: np.r_[np.ones(n0), np.full(len(m.faces) - n0, 0.35)])
    def front(b): return b["mitte"][0] >= 3.0 and abs(b["mitte"][1]) <= 4.5
    for nm, xf, sgn in (("F1", 4.6, 1), ("F2", 3.5, -1)):
        rc, e = lauf(sz, trimesh.util.concatenate(platten_turm(xf, False)), nm)
        f_ = [b for b in kt(e) if front(b)]
        pruef(rc == 0 and any(sgn * b["tiefe_m"] > 0.3 and b["n_fotos"] >= 3 for b in f_) and all(sgn * b["tiefe_m"] > 0 for b in kt(e)),
              f"{nm} Fassade {xf - 4.0:+.1f} m -> kantentiefe an +x mit Vorzeichen {sgn:+d}, kein Befund mit falschem Vorzeichen (Wiederholmuster): {kurz(f_)} | alle kt {kurz(kt(e))} | Probe {e.get('kantentiefe')}")
    rc, e = lauf(sz, trimesh.util.concatenate(platten_turm(4.0, False)), "F3")
    pruef(rc == 0 and not [b for b in kt(e) if b["schwere"] > 0.3], f"F3 Gegenprobe glatter Turm (Platten 1 cm) -> kein kantentiefe: {kurz(kt(e))} | Probe {e.get('kantentiefe')}")
    # ---- Q Quelltext ohne Einzelfall-Literale
    fn = getattr(AF, "kantentiefe", None)
    if fn is None: pruef(False, "Q kantentiefe() fehlt")
    else:
        src = "\n".join(l.split("#")[0] for l in inspect.getsource(fn).split("\n")); src = re.sub(r'"""[\s\S]*?"""', "", src)
        lit = re.findall(r"durchfahrt|decke|fassade|gewoelbe|schwabentor|\.jpg|\.png", src, re.I)
        pruef(not lit, f"Q kantentiefe() ohne Einzelfall-Literale: {lit}")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
