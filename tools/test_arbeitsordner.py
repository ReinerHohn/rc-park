#!/usr/bin/env python3
"""test_arbeitsordner.py - Fehlerklasse "Werkzeug legt grosse Zwischendateien im System-/tmp (Root) ab und raeumt bei Abbruch/Fehler/Ende nicht auf"
(29.11.2026: /tmp/endmodell_zonen_* je 2,45 GB vom 28.11. + 10 bestand_zonen_*, Root 2,2 GB frei). CPU, < 5 s:
  A  pfade.arbeitsordner: Ausnahme im Block -> Ordner weg; Ordner liegt NICHT auf der Root-Platte; RCPARK_ARBEIT_BEHALTEN=1 laesst ihn stehen
  S  SIGTERM (systemd-Stopp/Kill der Kette) im Block -> Ordner weg
  W  Rueckfall: nur Root-Ordner verfuegbar -> laute WARNUNG
  E  endmodell_tor.main: Zonen-Ausschnitt bricht mit Ausnahme ab -> Arbeitsordner weg, lag nicht unter /tmp
  B  bestand_tor.main: dasselbe
  K  Klassen-Waechter: kein Werkzeug der Liste ARBEIT_PFLICHT ruft tempfile.mkdtemp/TemporaryDirectory selbst auf
Aufruf: python3 -I tools/test_arbeitsordner.py   (Umgebung mit numpy, z. B. /media/oem/scan/venv-seg/bin/python)
"""
import os, sys, re, json, shutil, signal, subprocess, tempfile, textwrap
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import pfade as PF
F = 0
ARBEIT_PFLICHT = ("endmodell_tor.py", "bestand_tor.py", "stufigkeit_tor.py", "vorbau_fototor.py", "bau_parallel.py")


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def auf_root(p):
    p = os.path.abspath(p)
    while not os.path.exists(p): p = os.path.dirname(p)
    return os.stat(p).st_dev == os.stat("/").st_dev


def teil_a():
    print("A Kontextmanager")
    gesehen = []
    try:
        with PF.arbeitsordner("test_ao_") as d:
            gesehen.append(d); open(os.path.join(d, "x.bin"), "wb").write(b"0" * 1000); raise RuntimeError("Abbruch")
    except RuntimeError: pass
    pruef(gesehen and not os.path.exists(gesehen[0]), f"Ausnahme -> Ordner weg ({gesehen[0] if gesehen else '-'})")
    pruef(gesehen and not auf_root(gesehen[0]) and not gesehen[0].startswith("/tmp/"), "Ordner liegt auf der Datenplatte, nicht auf Root/tmp")
    os.environ["RCPARK_ARBEIT_BEHALTEN"] = "1"
    with PF.arbeitsordner("test_ao_beh_") as d: pass
    os.environ.pop("RCPARK_ARBEIT_BEHALTEN")
    pruef(os.path.isdir(d), "RCPARK_ARBEIT_BEHALTEN=1 -> bleibt stehen (Fehlersuche)"); shutil.rmtree(d, ignore_errors=True)
    print("S SIGTERM")
    code = textwrap.dedent(f"""
        import sys, os, time; sys.path.insert(0, {HIER!r}); import pfade as PF
        with PF.arbeitsordner("test_ao_sig_") as d:
            print(d, flush=True); time.sleep(30)
    """)
    p = subprocess.Popen([sys.executable, "-I", "-c", code], stdout=subprocess.PIPE, text=True)
    d = p.stdout.readline().strip(); p.send_signal(signal.SIGTERM); p.wait(10)
    pruef(d and not os.path.exists(d), f"SIGTERM -> Ordner weg (rc {p.returncode})")
    print("W Rueckfall")
    alt = PF.TEMP_KANDIDATEN; PF.TEMP_KANDIDATEN = (); env = {k: os.environ.pop(k, None) for k in ("RCPARK_TMP", "TMPDIR")}
    try: w, warn = PF.arbeits_wurzel()
    finally:
        PF.TEMP_KANDIDATEN = alt
        for k, v in env.items():
            if v is not None: os.environ[k] = v
    pruef(warn and "WARNUNG" in warn and auf_root(w), f"nur Root -> {w}: {(warn or '')[:70]}")


def tore():
    import numpy  # noqa: F401  (Tore brauchen numpy)
    tmp = PF.temp_ordner("test_ao_obj_"); od = os.path.join(tmp, "obj"); os.makedirs(od); op = os.path.join(od, "objekt.json"); json.dump({}, open(op, "w"))
    for name in ("endmodell_tor", "bestand_tor"):
        print(("E " if name == "endmodell_tor" else "B ") + name)
        M = __import__(name); import bestand_tor as BT
        gesehen = []
        def schneiden(stl, obj, Z, td):
            gesehen.append(td); open(os.path.join(td, "z.stl"), "wb").write(b"0" * 1000); raise RuntimeError("Abbruch beim Ausschneiden")
        alt = {}
        def setz(mod, k, v): alt[(mod, k)] = getattr(mod, k); setattr(mod, k, v)
        if name == "endmodell_tor":
            setz(M, "zonen_ableiten", lambda *a, **k: {"z": dict(geo=dict(art="kasten"))}); setz(M, "fotos_je_zone", lambda *a, **k: {"z": ["f1"]})
            setz(BT, "teile_ausschneiden", schneiden); argv = [op, "--bbox", "0,0,1,1,1", "--stl", os.path.join(tmp, "x.stl"), "--bestand", os.path.join(tmp, "b.json"), "--aus", os.path.join(tmp, "a.json")]
        else:
            setz(M, "bestand_lesen", lambda *a, **k: None); setz(M, "eingang_voll", lambda *a, **k: dict(zaehl={})); setz(M, "bestand_diff", lambda *a, **k: dict(rot=[]))
            setz(M, "diff_schreiben", lambda *a, **k: None); setz(M, "zonen_einfrieren", lambda *a, **k: {"z": dict(geo=dict(art="kasten"), fotos=["f1"])})
            setz(M, "teile_ausschneiden", schneiden); argv = [op, "--stl", os.path.join(tmp, "x.stl"), "--bestand", os.path.join(tmp, "b.json"), "--aus", os.path.join(tmp, "a.json"), "--daten", tmp]
        envt = os.environ.pop("TMPDIR", None)
        try:
            try: M.main(argv); ex = None
            except RuntimeError as e: ex = e
        finally:
            for (mod, k), v in alt.items(): setattr(mod, k, v)
            if envt is not None: os.environ["TMPDIR"] = envt
        pruef(ex is not None and gesehen, f"{name}: Ausschnitt lief und brach ab ({ex})")
        pruef(gesehen and not os.path.exists(gesehen[0]), f"{name}: Arbeitsordner nach Abbruch weg ({gesehen[0] if gesehen else '-'})")
        pruef(gesehen and not gesehen[0].startswith("/tmp/") and not auf_root(gesehen[0]), f"{name}: Arbeitsordner nicht auf Root/tmp")
        for g in gesehen: shutil.rmtree(g, ignore_errors=True)


def main():
    for k in ("RCPARK_ARBEIT_BEHALTEN",): os.environ.pop(k, None)
    if hasattr(PF, "arbeitsordner"): teil_a()
    else: pruef(False, "pfade.arbeitsordner/arbeits_wurzel fehlt")
    tore()
    print("K Klassen-Waechter")
    roh = [f"{n}:{i + 1}" for n in ARBEIT_PFLICHT for i, z in enumerate(open(os.path.join(HIER, n))) if re.search(r"tempfile\.(mkdtemp|TemporaryDirectory)\(", z.split("#")[0])]
    pruef(not roh, "kein eigenes tempfile.mkdtemp/TemporaryDirectory in " + ", ".join(ARBEIT_PFLICHT) + (": " + ", ".join(roh) if roh else ""))
    print(f"test_arbeitsordner: {'OK' if F == 0 else str(F) + ' FEHLER'}")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
