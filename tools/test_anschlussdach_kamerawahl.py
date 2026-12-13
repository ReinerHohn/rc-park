#!/usr/bin/env python3
"""test_anschlussdach_kamerawahl.py - KAMERAWAHL der Anschlussdach-Stufe verwirft keine guten Fotos (Folgeauftrag 13.12.2026, Klasse 'stiller Eingabeverlust /
Kamerawahl ohne Sicht', Skill klassen-absicherung).

Befund: die Hand-Probe (/media/oem/rcdaten/tmp/treppenanschluss_1212) mass das Anschlussdach des Schwabentor-Treppenturms aus 11 VORHANDENEN Fotos; die Kamerawahl
von tools/anschlussdach_mass.py verwarf davon u. a.
  - commons_orig2__054: Sichtpruefung lag auf dem Wanddreieck HINTER dem Anschlussdach, das im Modell ohne Anschlussdach der Kegel verdeckt (0,44 < 0,5);
  - IMG_20261126_164120: Zuwendungsfilter (Kamera nah am Turm knapp unter der Dachebene, Sinus -0,05) - das Foto zeigt Traufe und Umriss der Ostseite.
Test (echte Daten, je 1 Kamera, ~1 min CPU): Mini-Objektordner mit genau diesen zwei K-Dateien -> main -> beide Fotos muessen die Sichtpruefung bestehen
(trichter frei_sehend = 2). Rot mit dem Stand vor dem Fix (ANSCHLUSSDACH_MODUL=<alte Datei>): frei_sehend 0.
Fehlen die Echtdaten (Kurzketten-Stand geloescht), meldet der Test UEBERSPRUNGEN (rc 0).
Verwandt: tools/test_anschlussdach.py (synthetisch), tools/anschlussdach_mass.py.
"""
import os, sys, json, tempfile, shutil, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
BASIS = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/repo"
FOTOS = ["commons_orig2__054", "IMG_20261126_164120"]


def main():
    od = os.path.join(BASIS, "modelle/schwabentor-1122"); stl = os.path.join(BASIS, "modelle/stl/schwabentor-1122_1-87.stl"); kz = os.path.join(od, "audit/koerper_auto.json")
    ks = [os.path.join(od, "messprotokoll", f"K-{n}.json") for n in FOTOS]
    if not all(os.path.exists(p) for p in [stl, kz] + ks):
        print("UEBERSPRUNGEN: Echtdaten fehlen (" + BASIS + ")"); return 0
    pfad = os.environ.get("ANSCHLUSSDACH_MODUL") or os.path.join(HIER, "anschlussdach_mass.py")
    sp = importlib.util.spec_from_file_location("anschlussdach_mass_t", pfad); AM = importlib.util.module_from_spec(sp); sp.loader.exec_module(AM)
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
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
