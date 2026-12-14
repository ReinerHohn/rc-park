#!/usr/bin/env python3
"""test_uhr_variante_abbruch.py - KET126 (07.12.2026, Kurzkette int1207e): Kette rc 1, 'Abbruch in bauplan_uhren_variante ohne Meldung im Kettenlog'.
KLASSE: eine Mess-/Entscheidungsstufe stirbt an einer unbehandelten Ausnahme (kaputte/leere Zifferblatt-Datei, Uhr ohne Mass) -> rc 1, Traceback nur auf stderr,
die Kette nimmt rc 1 nicht als erlaubt (ok=(0,3,4,5)) und bricht ab; im Log steht keine Ursache. Soll: jede Ausnahme in main() -> Meldung 'UHR-VARIANTE: Abbruch <Ausnahme>'
samt Traceback auf stdout (Kettenlog), rc 5 (= Messung gescheitert, Raster bleibt; in der Kette erlaubt). argparse-Fehler (rc 2) bleiben.
Aufruf: tools/py tools/test_uhr_variante_abbruch.py"""
import os, sys, json, subprocess, tempfile
HIER = os.path.dirname(os.path.abspath(__file__)); F = 0


def pruef(ok, t):
    global F
    print(("    ok    " if ok else "    FEHLER ") + t); F += (not ok)


def lauf(args):
    r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(HIER, "uhr_variante.py")] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return r.returncode, r.stdout, r.stderr


def main():
    with tempfile.TemporaryDirectory() as t:
        open(os.path.join(t, "kaputt.npz"), "wb").write(b"kein npz")
        uj = os.path.join(t, "uhren_auto.json")
        json.dump({"f00": {"uhren": [{"u": 0.0, "z": 30.0, "zifferblatt": "kaputt.npz"}]}}, open(uj, "w"))
        rc, o, e = lauf([uj, "--druck"])
        pruef(rc == 5, f"kaputte Zifferblatt-Datei -> rc 5 (Messung gescheitert, Raster bleibt), war {rc}")
        pruef("UHR-VARIANTE: Abbruch" in o, "Ursache auf stdout (Kettenlog), nicht nur auf stderr")
        pruef("Traceback" in o, "Zeile der Ausnahme (Traceback) im stdout-Log")
        uj2 = os.path.join(t, "leer.json"); json.dump({"f00": {"uhren": []}}, open(uj2, "w"))
        rc, o, e = lauf([uj2, "--druck"]); pruef(rc == 3, f"Gegenprobe: keine Uhr -> rc 3 wie bisher, war {rc}")
        rc, o, e = lauf([]); pruef(rc == 2, f"Gegenprobe: fehlendes Argument -> argparse rc 2, war {rc}")
    print("ERGEBNIS: " + ("GRUEN" if F == 0 else f"{F} FEHLER")); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
