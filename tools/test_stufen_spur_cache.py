#!/usr/bin/env python3
"""test_stufen_spur_cache.py - Test des Stufen-Caches ueber die Datei-Spur (tools/stufen_spur_cache.py + gesamtkette._lauf_einmal, RCPARK_STUFEN_CACHE=1; 30.11.2026).
Dummy-Stufen (Python-Einzeiler) in einem Temp-Ordner, synthetisch, < 10 s:
 A erster Lauf: rechnen + Eintrag; B Ausgabe geloescht, zweiter Lauf: TREFFER, Ausgabe bitgleich zurueck, stdout + rc wie damals, Verknuepfung bleibt Verknuepfung,
   geloeschte Datei wieder geloescht; C Eingabe geaendert -> rechnen (neues Ergebnis); D Anhaengen (jsonl-Verlauf) -> kein Eintrag (datei_spur: O_APPEND = Lesen vor
   Schreiben); E Stufe liest den Kettenbericht -> kein Eintrag; F Schalter aus -> kein Cache-Feld, gleiche Ausgabe; G Schalter-Variablen (RCPARK_STUFEN_PARALLEL)
   aendern den Schluessel nicht; H rc nicht ok -> kein Eintrag. Ohne strace: uebersprungen."""
import os, sys, json, shutil, tempfile, contextlib, io

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import gesamtkette as GK, datei_spur as DS, stufen_spur_cache as SSC


@contextlib.contextmanager
def umg(**kw):
    alt = {k: os.environ.get(k) for k in kw}
    os.environ.update({k: v for k, v in kw.items() if v is not None})
    for k, v in kw.items():
        if v is None: os.environ.pop(k, None)
    try: yield
    finally:
        for k, v in alt.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v


def main():
    if not DS.verfuegbar(): print("UEBERSPRUNGEN: strace fehlt"); return 0
    SSC.MIN_FREI_GB = 0                                                       # Test: Platzregel aus (Root/Temp knapp)
    basis = "/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else os.path.expanduser("~")   # nicht /tmp: die Kette wertet /tmp nie aus
    w = tempfile.mkdtemp(prefix="test_stufen_spur_cache_", dir=basis); fehler = []
    ok = lambda b, t: (print(("ok    " if b else "FEHLER ") + t, file=sys.stderr), None if b else fehler.append(t))
    a, b, l, x = (os.path.join(w, n) for n in ("a.txt", "b.txt", "b_link", "weg.txt"))
    open(a, "w").write("eins"); open(x, "w").write("x")
    code = (f"import os; s=open({a!r}).read(); open({b!r},'w').write(s.upper()); "
            f"os.path.lexists({l!r}) and os.remove({l!r}); os.symlink('b.txt', {l!r}); os.path.exists({x!r}) and os.remove({x!r}); print('ERGEBNIS:', s.upper())")
    cmd = [sys.executable, "-I", "-c", code]; log = os.path.join(w, "k.log")
    B = dict(schritte=[], _pfad=os.path.join(w, "gesamtkette_bericht.json"))
    E = lambda: B["schritte"][-1]
    with umg(RCPARK_STUFEN_CACHE="1", RCPARK_STUFEN_CACHE_DIR_SPUR=os.path.join(w, "cache"), RCPARK_PLATZ_TOR="test_ersetzt", RCPARK_STUFEN_SPUR=None, RCPARK_SPUR_AKTIV=None), \
         contextlib.redirect_stdout(io.StringIO()):
        rc, out = GK._lauf_einmal(B, "probe", cmd, log)
        ok(rc == 0 and str(E().get("cache", "")).startswith("eintrag") and open(b).read() == "EINS", f"A erster Lauf rechnet + Eintrag ({E().get('cache')})")
        os.remove(b); open(x, "w").write("x")
        with umg(RCPARK_STUFEN_PARALLEL="1"):
            rc2, out2 = GK._lauf_einmal(B, "probe", cmd, log)
        ok(rc2 == 0 and str(E().get("cache", "")).startswith("treffer"), f"B Treffer ({E().get('cache')}); G Schalter-Variable aendert Schluessel nicht")
        ok(os.path.exists(b) and open(b).read() == "EINS" and out2 == out and "ERGEBNIS: EINS" in out2, "B Ausgabe + stdout wie damals")
        ok(os.path.islink(l) and os.readlink(l) == "b.txt" and not os.path.exists(x), "B Verknuepfung als Verknuepfung, Geloeschtes geloescht")
        open(a, "w").write("zwei")
        rc3, out3 = GK._lauf_einmal(B, "probe", cmd, log)
        ok(not str(E().get("cache", "")).startswith("treffer") and open(b).read() == "ZWEI", f"C Eingabe geaendert -> rechnen ({E().get('cache')})")
        j = os.path.join(w, "verlauf.jsonl")
        GK._lauf_einmal(B, "anhaengen", [sys.executable, "-I", "-c", f"open({j!r},'a').write('z\\n')"], log)
        ok("kein Eintrag" in str(E().get("cache")) and "dieselbe Datei" in str(E().get("cache")), f"D Anhaengen -> kein Eintrag ({E().get('cache')})")
        open(B["_pfad"], "w").write("{}")
        GK._lauf_einmal(B, "bericht", [sys.executable, "-I", "-c", f"print(open({B['_pfad']!r}).read())"], log)
        ok("Kettenbericht" in str(E().get("cache")), f"E Bericht lesen -> kein Eintrag ({E().get('cache')})")
        GK._lauf_einmal(B, "rot", [sys.executable, "-I", "-c", "import sys; sys.exit(5)"], log)
        ok("nicht ok" in str(E().get("cache")), f"H rc nicht ok -> kein Eintrag ({E().get('cache')})")
    with umg(RCPARK_STUFEN_CACHE=None, RCPARK_PLATZ_TOR="test_ersetzt"), contextlib.redirect_stdout(io.StringIO()):
        os.remove(b); GK._lauf_einmal(B, "probe", cmd, log)
        ok("cache" not in E() and open(b).read() == "ZWEI", "F Schalter aus -> kein Cache, gleiche Ausgabe")
    shutil.rmtree(w, ignore_errors=True)
    print(f"{len(fehler)} Fehler"); return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
