#!/usr/bin/env python3
"""test_vorbereitung_cache.py - Aufgaben-Cache der Relief-Vorbereitung ueber die Datei-Spur (tools/bau_parallel.py, RCPARK_VORBEREITUNG_CACHE=1; 30.11.2026).
Zwei Dummy-Aufgaben (lesen Datei, schreiben Datei, drucken, liefern Wert) ueber prozess_map, synthetisch < 10 s:
 A erster Bau: beide rechnen, Ergebnis/Ausgabe wie ohne Cache; B Ausgaben geloescht, zweiter Bau: 2/2 Treffer, Dateien bitgleich zurueck, Ergebnis + Ausgabe gleich;
 C Eingabe einer Aufgabe geaendert -> genau diese rechnet neu (Frische = Inhalt, Lehre UH1), Ergebnis neu; D eine nur GEPRUEFTE Datei (exists) neu angelegt -> rechnen;
 E Schalter aus -> rechnet, gleiches Ergebnis. Ohne strace: uebersprungen."""
import os, sys, io, shutil, tempfile, contextlib

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import bau_parallel as BP, datei_spur as DS, stufen_spur_cache as SSC


def aufgabe(ein, aus, marke):
    s = open(ein).read(); open(aus, "w").write(s.upper()); print(f"rechne {os.path.basename(ein)}")
    return dict(n=len(s), marke=os.path.exists(marke))


def main():
    if not DS.verfuegbar(): print("UEBERSPRUNGEN: strace fehlt"); return 0
    SSC.MIN_FREI_GB = 0
    basis = "/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else os.path.expanduser("~")    # nicht /tmp (zaehlt in der Spur nie)
    w = tempfile.mkdtemp(prefix="test_vorbereitung_cache_", dir=basis); F = []
    ok = lambda b, t: (print(("ok    " if b else "FEHLER ") + t), None if b else F.append(t))
    e1, e2, a1, a2, mk = (os.path.join(w, n) for n in ("e1.txt", "e2.txt", "a1.txt", "a2.txt", "marke"))
    open(e1, "w").write("eins"); open(e2, "w").write("zwei")
    auf = [((e1, a1, mk), {}), ((e2, a2, mk), {})]
    alt = {k: os.environ.get(k) for k in ("RCPARK_VORBEREITUNG_CACHE", "RCPARK_STUFEN_CACHE_DIR_SPUR", "RCPARK_BAU_PROZESSE", "RCPARK_BAU_SERIELL", "RCPARK_SPUR_AKTIV")}
    os.environ.update(RCPARK_STUFEN_CACHE_DIR_SPUR=os.path.join(w, "cache"), RCPARK_BAU_PROZESSE="2"); os.environ.pop("RCPARK_BAU_SERIELL", None); os.environ.pop("RCPARK_SPUR_AKTIV", None)

    def bau(cache):
        if cache: os.environ["RCPARK_VORBEREITUNG_CACHE"] = "1"
        else: os.environ["RCPARK_VORBEREITUNG_CACHE"] = "0"          # 01.12.2026: Standard AN, aus nur per =0
        b = io.StringIO()
        with contextlib.redirect_stdout(b): R = BP.prozess_map("test_vorbereitung_cache", "aufgabe", auf, name="Test")
        return R, b.getvalue()
    try:
        R0, o0 = bau(False)
        R1, o1 = bau(True)
        ok(R1 == R0 and "0/2 Treffer" in o1 and "rechne e1" in o1 and open(a1).read() == "EINS", f"A erster Bau rechnet, Ergebnis wie ohne Cache ({o1.strip().splitlines()[-1][-40:]})")
        os.remove(a1); os.remove(a2)
        R2, o2 = bau(True)
        ok("2/2 Treffer" in o2 and R2 == R0, f"B zweiter Bau: 2/2 Treffer, gleiches Ergebnis ({o2.strip().splitlines()[-1][-30:]})")
        ok(open(a1).read() == "EINS" and open(a2).read() == "ZWEI" and "rechne e1" in o2, "B Dateien bitgleich zurueck, Ausgabe der Aufgabe wie damals")
        open(e1, "w").write("drei")
        R3, o3 = bau(True)
        ok("1/2 Treffer" in o3 and R3[0]["n"] == 4 and open(a1).read() == "DREI", f"C Eingabe geaendert -> nur diese Aufgabe neu ({o3.strip().splitlines()[-1][-30:]})")
        open(mk, "w").write("x")
        R4, o4 = bau(True)
        ok("0/2 Treffer" in o4 and R4[0]["marke"] is True, f"D neu vorhandene (vorher fehlende) Datei -> rechnen ({o4.strip().splitlines()[-1][-30:]})")
        R5, o5 = bau(False)
        ok(R5 == R4 and "Treffer" not in o5, "E Schalter aus -> gleiches Ergebnis, kein Cache")
    finally:
        for k, v in alt.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
        shutil.rmtree(w, ignore_errors=True)
    ok(BP.cache_an({}) and not BP.cache_an({"RCPARK_VORBEREITUNG_CACHE": "0"}), "F Standard AN ohne Variable (01.12.2026), =0 schaltet ab")
    ok("--seccomp-bpf" in DS.befehl(["true"], "/dev/null"), "G Datei-Spur mit --seccomp-bpf (Kern stoppt nur bei Dateiaufrufen, nicht bei jedem futex der TBB-Faeden)")
    print(f"{len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
