#!/usr/bin/env python3
"""test_stufen_zeiten.py - Wanduhr je Stufe + Cache-Bilanz (tools/stufen_zeiten.py, gesamtkette._lauf_einmal; 18.12.2026). Synthetisch, CPU, < 15 s, KEIN echter Lauf.
 1 Summen: Fake-Schrittliste (Hauptfaden/vorgezogen, TREFFER/rechnen) -> Wanduhr, Hauptfaden gerechnet, Treffer, gespart, Gruende; Zeile im Wortlaut
 2 Grund-Klassen aus den Texten von stufen_spur_cache.suchen (leer = 'kein Eintrag')
 3 Kein-Eintrag-Test: > KEIN_EINTRAG_MAX_ANTEIL ohne Grund -> Warnung (ROT); darunter / Kaltstart -> still
 4 Fake-Kette ueber gesamtkette._lauf_einmal (Dummy-Python-Stufen, Cache an): Felder faden/cache/Zeiten im Schritt; im Thread -> 'vorgezogen'; Treffer 2. Lauf
 5 schreiben(): stufen_zeiten.json + Bilanzzeile
 6 Register: KEIN_EINTRAG_MAX_ANTEIL steht im Schwellen-Register
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_stufen_zeiten.py"""
import os, sys, json, shutil, tempfile, contextlib, io, threading

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import stufen_zeiten as SZ

fehler = []


def ok(b, t):
    print(("ok    " if b else "FEHLER ") + t)
    if not b: fehler.append(t)


def S(n, m0, m1, faden, cache, kl=None, damals=None, rc=0):
    return dict(stufe=n, rc=rc, sekunden=round(m1 - m0), mono0=m0, mono1=m1, start_wall=1e9 + m0, ende_wall=1e9 + m1, faden=faden, cache_ergebnis=cache, cache_klasse=kl, damals_s=damals)


def main():
    fake = [S("a", 100, 160, "haupt", "rechnen", "Eingabe geaendert"), S("b", 160, 161, "haupt", "TREFFER", None, 300), S("c", 100, 220, "vorgezogen", "rechnen", "kein Eintrag"),
            S("d", 161, 200, "haupt", "aus"), S("e", 200, 230, "haupt", "rechnen", "kein Eintrag")]
    z = SZ.zusammenfassen(fake); b = z["bilanz"]
    ok(b["wanduhr_s"] == 130 and b["hauptfaden_gerechnet_s"] == 60 + 39 + 30, f"1 Wanduhr 130 / Hauptfaden gerechnet 129 ({b['wanduhr_s']}/{b['hauptfaden_gerechnet_s']})")
    ok(b["treffer"] == 1 and b["gespart_s"] == 299 and b["rechnungen"] == 3 and b["gruende"] == {"Eingabe geaendert": 1, "kein Eintrag": 2}, f"1 Treffer/gespart/Gruende ({b})")
    t = SZ.zeile(z)
    ok(t.startswith("WANDUHR gesamt 130 s, Hauptfaden gerechnet 129 s, Cache-Treffer 1 (spart ca. 299 s laut damals-gerechnet), Rechnungen 3 nach Grund: ") and "kein Eintrag=2" in t, "1 Zeile: " + t)
    ok(SZ.grund_klasse([]) == "kein Eintrag" and SZ.grund_klasse(["x1: Eingabe geaendert (Inhalt): /p"]) == "Eingabe geaendert"
       and SZ.grund_klasse(["x1: anderer Befehl/Umgebung"]) == "Befehl/Umgebung anders" and SZ.grund_klasse(["x: Seltsames"]) == "sonstiger Grund", "2 Grund-Klassen")
    w = SZ.kein_eintrag_pruefen(z)
    ok(w is None, "3 2 von 4 cachefaehigen (50 %) = Schwelle, nicht darueber -> still")
    mild = SZ.zusammenfassen([S("p", 0, 1, "haupt", "rechnen", "kein Eintrag"), S("q", 1, 2, "haupt", "rechnen", "Eingabe geaendert"), S("r", 2, 3, "haupt", "TREFFER", None, 5), S("s", 3, 4, "haupt", "TREFFER", None, 5)])
    ok(SZ.kein_eintrag_pruefen(mild) is None, "3 1 von 4 (25 %) -> still")
    schlecht = SZ.zusammenfassen([S(f"s{i}", i, i + 1, "haupt", "rechnen", "kein Eintrag") for i in range(8)] + [S("t", 9, 10, "haupt", "TREFFER", None, 5)])
    ok("WARNUNG" in (SZ.kein_eintrag_pruefen(schlecht) or ""), "3 8 von 9 'kein Eintrag' -> Warnung")
    ok(SZ.kein_eintrag_pruefen(schlecht, warm=False) is None, "3 bewusster Kaltstart -> still")
    ok(SZ.kein_eintrag_pruefen(SZ.zusammenfassen([S("x", 0, 1, "haupt", "aus")])) is None, "3 ohne cachefaehige Stufen -> still")
    d = tempfile.mkdtemp(prefix="test_stufen_zeiten_"); zl = []
    try:
        r = SZ.schreiben(d, fake, zl.append)
        ok(bool(r) and os.path.exists(os.path.join(d, "stufen_zeiten.json")) and json.load(open(os.path.join(d, "stufen_zeiten.json")))["bilanz"]["treffer"] == 1 and bool(zl) and zl[0].startswith("WANDUHR"), "5 schreiben: Datei + Zeile")
        ok(SZ.schreiben(d, [dict(stufe="ohne")], zl.append) is None, "5 Schritte ohne Zeitfelder -> None")
        import gesamtkette as GK, datei_spur as DS, stufen_spur_cache as SSC
        if not DS.verfuegbar(): print("UEBERSPRUNGEN 4: strace fehlt")
        else:
            SSC.MIN_FREI_GB = 0
            basis = "/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else os.path.expanduser("~")
            w4 = tempfile.mkdtemp(prefix="test_stufen_zeiten_k_", dir=basis)
            a, bb = os.path.join(w4, "a.txt"), os.path.join(w4, "b.txt"); open(a, "w").write("eins")
            cmd = [sys.executable, "-I", "-c", f"open({bb!r},'w').write(open({a!r}).read().upper())"]; log = os.path.join(w4, "k.log")
            B = dict(schritte=[], _pfad=os.path.join(w4, "gesamtkette_bericht.json")); alt = dict(os.environ)
            os.environ.update(RCPARK_STUFEN_CACHE="1", RCPARK_STUFEN_CACHE_DIR_SPUR=os.path.join(w4, "cache"), RCPARK_PLATZ_TOR="test_ersetzt")
            for k in ("RCPARK_STUFEN_SPUR", "RCPARK_SPUR_AKTIV"): os.environ.pop(k, None)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    GK._lauf_einmal(B, "probe", cmd, log); e1 = B["schritte"][-1]
                    os.remove(bb); GK._lauf_einmal(B, "probe", cmd, log); e2 = B["schritte"][-1]
                    open(a, "w").write("zwei"); GK._lauf_einmal(B, "probe", cmd, log); e3 = B["schritte"][-1]
                    th = threading.Thread(target=lambda: GK._lauf_einmal(B, "faden", [sys.executable, "-I", "-c", "pass"], log)); th.start(); th.join(); e4 = B["schritte"][-1]
            finally: os.environ.clear(); os.environ.update(alt)
            ok(e1.get("faden") == "haupt" and e1.get("cache_ergebnis") == "rechnen" and e1.get("cache_klasse") == "kein Eintrag" and e1.get("mono1", -1) >= e1.get("mono0", 0) and bool(e1.get("ende_wall")),
               f"4 1. Lauf: haupt/rechnen/kein Eintrag ({ {k: e1.get(k) for k in ('faden', 'cache_ergebnis', 'cache_klasse')} })")
            ok(e2.get("cache_ergebnis") == "TREFFER" and e2.get("damals_s") is not None, f"4 2. Lauf TREFFER (damals_s {e2.get('damals_s')})")
            ok(e3.get("cache_ergebnis") == "rechnen" and e3.get("cache_klasse") == "Eingabe geaendert", f"4 geaenderte Eingabe -> rechnen/{e3.get('cache_klasse')}")
            ok(e4.get("faden") == "vorgezogen", f"4 im Thread -> vorgezogen ({e4.get('faden')})")
            z4 = SZ.zusammenfassen(B["schritte"]); ok(z4["bilanz"]["treffer"] == 1 and z4["bilanz"]["wanduhr_s"] >= 0, f"4 Bilanz ueber Fake-Kette: {SZ.zeile(z4)[:120]}")
            shutil.rmtree(w4, ignore_errors=True)
    finally: shutil.rmtree(d, ignore_errors=True)
    reg = json.load(open(os.path.join(T, "schwellen_register.json")))["eintraege"]
    ok("tools/stufen_zeiten.py:KEIN_EINTRAG_MAX_ANTEIL" in reg, "6 Schwelle im Register")
    print(f"{len(fehler)} Fehler"); return 1 if fehler else 0


if __name__ == "__main__": sys.exit(main())
