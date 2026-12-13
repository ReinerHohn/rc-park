#!/usr/bin/env python3
"""test_anschlussdach_kamerawahl.py - KAMERAWAHL der Anschlussdach-Stufe verwirft keine guten Fotos (Folgeauftrag 13.12.2026, Klasse 'stiller Eingabeverlust /
Kamerawahl ohne Sicht', Skill klassen-absicherung).

Befund: die Hand-Probe (/media/oem/rcdaten/tmp/treppenanschluss_1212) mass das Anschlussdach des Schwabentor-Treppenturms aus 11 VORHANDENEN Fotos; die Kamerawahl
von tools/anschlussdach_mass.py verwarf davon u. a.
  - commons_orig2__054: Sichtpruefung lag auf dem Wanddreieck HINTER dem Anschlussdach, das im Modell ohne Anschlussdach der Kegel verdeckt (0,44 < 0,5);
  - IMG_20261126_164120: Zuwendungsfilter (Kamera nah am Turm knapp unter der Dachebene, Sinus -0,05) - das Foto zeigt Traufe und Umriss der Ostseite.
K2: Verdeckung im Lochkamera-Tiefenbild mit Lochkamera-Koordinaten (Gegenprobe Codex 13.12., synthetisch).
K1 (echte Daten, je 1 Kamera, ~1 min CPU): Mini-Objektordner mit genau diesen zwei K-Dateien -> main -> beide Fotos muessen die Sichtpruefung bestehen
(trichter frei_sehend = 2). Rot mit dem Stand vor dem Fix (ANSCHLUSSDACH_MODUL=<alte Datei>): frei_sehend 0.
Fehlen die Echtdaten (Kurzketten-Stand geloescht), meldet der Test UEBERSPRUNGEN (rc 0).
Verwandt: tools/test_anschlussdach.py (synthetisch), tools/anschlussdach_mass.py.
"""
import os, sys, json, tempfile, shutil, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
BASIS = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/repo"
FOTOS = ["commons_orig2__054", "IMG_20261126_164120"]


def modul():
    pfad = os.environ.get("ANSCHLUSSDACH_MODUL") or os.path.join(HIER, "anschlussdach_mass.py")
    sp = importlib.util.spec_from_file_location("anschlussdach_mass_t", pfad); AM = importlib.util.module_from_spec(sp); sp.loader.exec_module(AM); return AM


def k2_verzeichnung():
    """K2 (Gegenprobe Codex 13.12.): Sichtpruefung im Lochkamera-Tiefenbild mit LOCHKAMERA-Koordinaten. Kamera im Ursprung, Blick +z, starke Verzeichnung
    k1 = -2; schmaler Quader bei z 5 verdeckt einen Punkt bei z 10 genau in Lochkamera-Projektion; mit verzeichneten Koordinaten (alt) liegt der Zugriff
    ~25 px daneben und der Punkt gilt faelschlich als sichtbar."""
    import numpy as np, trimesh, render_kern as rk
    AM = modul()
    box = trimesh.creation.box(extents=(0.1, 0.4, 0.2)); box.apply_translation((1.3, 0.0, 5.0))
    K = dict(rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 0.0], f_px=1000.0, cx=1000.0, cy=750.0, k1=-2.0, bild=[2000, 1500])
    X = np.array([[2.6, 0.0, 10.0]])
    F = AM.Foto("k2", K, None, box, rk, X); sicht = bool(F.sichtbar(X)[0])
    ok = not sicht
    print(("ok  " if ok else "ROT ") + f" K2 Verdeckung im Tiefenbild mit Lochkamera-Koordinaten (k1 -2): Punkt hinter Quader sichtbar={sicht} (soll False)")
    return ok


def k3_deckt():
    """K3 (Folgeauftrag 13.12.): eine Modell-Umrisskante, die PARALLEL auf der Hypothesenkante liegt, DECKT sie (Abtastpunkte zaehlen); quer kreuzend bleibt sie
    ausgeblendet. Kamera im Ursprung, Quader bei z 5 (linke Kante x 1,25 -> senkrechte Umrisslinie im Bild); Hypothesenkante senkrecht genau auf dem Umriss
    (hinter dem Quader bei z 10, x 2,5). Alt: ausgeblendet (Kante unsichtbar - so sah am Schwabentor kein Foto die Ost-Kehllinie neben dem Kegelumriss)."""
    import numpy as np, trimesh, render_kern as rk
    AM = modul()
    box = trimesh.creation.box(extents=(0.5, 2.0, 0.02)); box.apply_translation((1.5, 0.0, 5.0))
    K = dict(rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 0.0], f_px=1000.0, cx=1000.0, cy=750.0, k1=0.0, bild=[2000, 1500])
    X = np.stack([np.full(9, 2.5), np.linspace(-0.6, 0.6, 9), np.full(9, 10.0)], 1)
    F = AM.Foto("k3", K, None, box, rk, X)
    try:
        par = F.an_modellkante(X, np.ones(9), np.zeros(9)); quer = F.an_modellkante(X, np.zeros(9), np.ones(9))
    except TypeError:
        par = quer = F.an_modellkante(X)                                                                 # alter Stand ohne Richtung
    ok = (not par.any()) and quer.mean() >= 0.8
    print(("ok  " if ok else "ROT ") + f" K3 parallele Modellkante deckt die Hypothesenkante: ausgeblendet parallel {par.mean():.2f} (soll 0), quer {quer.mean():.2f} (soll >= 0,8)")
    return ok


def main():
    k2 = k2_verzeichnung() & k3_deckt()
    od = os.path.join(BASIS, "modelle/schwabentor-1122"); stl = os.path.join(BASIS, "modelle/stl/schwabentor-1122_1-87.stl"); kz = os.path.join(od, "audit/koerper_auto.json")
    ks = [os.path.join(od, "messprotokoll", f"K-{n}.json") for n in FOTOS]
    if not all(os.path.exists(p) for p in [stl, kz] + ks):
        print("UEBERSPRUNGEN: Echtdaten fehlen (" + BASIS + ")"); return 0 if k2 else 1
    AM = modul()
    tmp = tempfile.mkdtemp(prefix="anschlussdach_kw_", dir="/media/oem/rcdaten/tmp" if os.path.isdir("/media/oem/rcdaten/tmp") else None)
    try:
        od2 = os.path.join(tmp, "modelle", "schwabentor-1122"); os.makedirs(os.path.join(od2, "messprotokoll"))
        obj = json.load(open(os.path.join(od, "objekt.json"))); obj["fotos_dir"] = os.path.join(BASIS, obj["fotos_dir"])
        json.dump(obj, open(os.path.join(od2, "objekt.json"), "w"))
        for p in ks: os.symlink(p, os.path.join(od2, "messprotokoll", os.path.basename(p)))
        aus = os.path.join(tmp, "audit"); AM.main([os.path.join(od2, "objekt.json"), "--koerper", kz, "--stl", stl, "--aus", aus])
        D = json.load(open(os.path.join(aus, "anschlussdach.json")))["daecher"][0]; tr = D.get("trichter") or {}
        fs = int(tr.get("frei_sehend", 0)); ok = fs == len(FOTOS)
        print(("ok  " if ok else "ROT ") + f" K1 Kamerawahl behaelt die Hand-Probenfotos {FOTOS}: frei_sehend {fs} von {len(FOTOS)} (Trichter {tr})")
        return 0 if ok and k2 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
