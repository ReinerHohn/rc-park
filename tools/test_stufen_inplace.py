#!/usr/bin/env python3
"""test_stufen_inplace.py - In-place-Stufen im Stufen-Cache (tools/stufen_spur_cache.py inplace-Teil; 06.12.2026, Zweig cache-inplace).
Stufen, die dieselbe Datei lesen und ueberschreiben, bekamen nie einen Eintrag (Lauf main1206a: 52 Stufen, 34,9 min). Dummy-Stufen (Python-Einzeiler), synthetisch, < 15 s:
 A Lauf 1: kein Eintrag, Pfad gelernt; Lauf 2: Eintrag UNBESTAETIGT; Lauf 3 (Eingang wie Lauf 2): rechnet, gleicher Ausgang -> bestaetigt;
 B Lauf 4 (Eingang zurueckgesetzt): TREFFER, Datei bitgleich wie echter Lauf, Stufe nicht gerechnet (Zaehlerdatei unveraendert);
 C Eingang geaendert (neuer Inhalt) -> kein Treffer, Ergebnis aus dem neuen Eingang;
 D nicht deterministische Stufe (Zufall in der Datei): gleicher Eingang, anderer Ausgang -> 'nicht deterministisch', nie Treffer;
 E Nebenwirkung: angehaengter Verlauf (.jsonl) -> ausgeschlossen, Stufe rechnet jedes Mal; F Kettenbericht lesen+schreiben -> ausgeschlossen;
 G RCPARK_STUFEN_INPLACE=0 -> wie frueher (kein Eintrag). Ohne strace: uebersprungen."""
import os, sys, shutil, tempfile, contextlib, io

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import gesamtkette as GK, datei_spur as DS, stufen_spur_cache as SSC
from test_stufen_spur_cache import umg
from pfade import temp_ordner


def main():
    if not DS.verfuegbar(): print("UEBERSPRUNGEN: strace fehlt"); return 0
    SSC.MIN_FREI_GB = 0
    w = temp_ordner("test_stufen_inplace_"); fehler = []
    ok = lambda b, t: (print(("ok    " if b else "FEHLER ") + t, file=sys.stderr), None if b else fehler.append(t))
    f, z, j = (os.path.join(w, n) for n in ("zustand.json", "zaehler.txt", "verlauf.jsonl"))
    open(f, "w").write("a")
    # deterministisch: liest f, haengt "!" an (Ersetzen), zaehlt Ausfuehrungen in einer Datei, die NICHT gelesen wird (nur geschrieben, anderer Name je Aufruf waere Nebenwirkung -> hier nur stdout)
    code = f"import os; s=open({f!r}).read(); open({f!r}+'.t','w').write(s+'!'); os.replace({f!r}+'.t',{f!r}); print('GERECHNET', s)"
    cmd = [sys.executable, "-I", "-c", code]; log = os.path.join(w, "k.log")
    B = dict(schritte=[], _pfad=os.path.join(w, "gesamtkette_bericht.json")); E = lambda: str(B["schritte"][-1].get("cache", ""))
    lauf = lambda n, c: GK._lauf_einmal(B, n, c, log)
    with umg(RCPARK_STUFEN_CACHE="1", RCPARK_STUFEN_CACHE_DIR_SPUR=os.path.join(w, "cache"), RCPARK_PLATZ_TOR="test_ersetzt", RCPARK_STUFEN_SPUR=None, RCPARK_SPUR_AKTIV=None, RCPARK_STUFEN_INPLACE=None), \
         contextlib.redirect_stdout(io.StringIO()):
        lauf("ip", cmd); ok("kein Eintrag" in E() and "gelernt" in E() and open(f).read() == "a!", f"A1 Lauf 1: kein Eintrag, Pfad gelernt ({E()})")
        open(f, "w").write("a!"); lauf("ip", cmd); ok(E().startswith("eintrag") and open(f).read() == "a!!", f"A2 Lauf 2: Eintrag ({E()})")
        open(f, "w").write("a!"); lauf("ip", cmd); ok(open(f).read() == "a!!" and not E().startswith("treffer"), f"A3 Lauf 3: unbestaetigt -> rechnet, Ausgang gleich ({E()})")
        open(f, "w").write("a!"); rc, out = lauf("ip", cmd)
        ok(E().startswith("treffer") and "GERECHNET" in out and open(f).read() == "a!!", f"B Lauf 4: TREFFER, Datei bitgleich a!! ({E()})")
        open(f, "w").write("a!"); os.utime(f, (1, 1)); lauf("ip", cmd); ok(E().startswith("treffer") and open(f).read() == "a!!", "B2 Treffer unabhaengig von mtime des Eingangs")
        open(f, "w").write("neu"); lauf("ip", cmd); ok(not E().startswith("treffer") and open(f).read() == "neu!", f"C Eingang geaendert -> rechnen, 'neu!' ({E()})")
        # D nicht deterministisch
        codeD = f"import os; s=open({f!r}).read(); open({f!r},'w').write(s[:1]+os.urandom(4).hex())"
        cD = [sys.executable, "-I", "-c", codeD]
        for i in range(4): open(f, "w").write("x"); lauf("zufall", cD)
        ok("nicht deterministisch" in E() and not E().startswith("treffer"), f"D Zufallsstufe nie Treffer ({E()})")
        # E Verlauf anhaengen
        cE = [sys.executable, "-I", "-c", f"open({j!r},'a').write('z\\n')"]
        for i in range(4): lauf("verlauf", cE)
        ok("kein Eintrag" in E() and "Verlauf" in E() and "dieselbe Datei" in E() and open(j).read() == "z\n" * 4, f"E angehaengter Verlauf ausgeschlossen, jede Ausfuehrung zaehlt ({E()})")
        # F Bericht
        open(B["_pfad"], "w").write("{}")
        cF = [sys.executable, "-I", "-c", f"p={B['_pfad']!r}; s=open(p).read(); open(p,'w').write(s)"]
        for i in range(3): lauf("bericht", cF)
        ok("kein Eintrag" in E() and "Kettenbericht" in E(), f"F Kettenbericht in place ausgeschlossen ({E()})")
    with umg(RCPARK_STUFEN_CACHE="1", RCPARK_STUFEN_CACHE_DIR_SPUR=os.path.join(w, "cache2"), RCPARK_PLATZ_TOR="test_ersetzt", RCPARK_STUFEN_INPLACE="0"), contextlib.redirect_stdout(io.StringIO()):
        for i in range(3): open(f, "w").write("q"); lauf("aus", cmd)
        ok("kein Eintrag" in E() and "In-place aus" in E(), f"G Schalter aus -> wie frueher ({E()})")
    shutil.rmtree(w, ignore_errors=True)
    print(f"{len(fehler)} Fehler"); return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
