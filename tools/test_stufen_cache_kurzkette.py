#!/usr/bin/env python3
"""test_stufen_cache_kurzkette.py - Klasse "Beschleuniger da, aber in der Kurzkette nie wirksam" (17.12.2026, Nutzer: "Seit Wochen versuche ich diese
Kette zu beschleunigen und du nutzt noch nicht mal Cache. Wie konnte das passieren?"). Drei Schichten, jede fuer sich genug fuer 0 Treffer:
  S1 Schalter RCPARK_STUFEN_CACHE Standard AUS (30.11.), tools/kurzkette.py setzt ihn nie, Startbefehle auch nicht (nur auto_schleife.py).
  S2 gesamtkette._scache_an() / _spur_vorher(): 'and not _TB' - im Teilbau (= JEDE Kurzkette) seit Einfuehrung (94a195861) still aus.
  S3 Schluessel = absolute Pfade (Befehl, Eingaben, Ausgaben); jede Kurzkette rechnet in einem neuen kurz_<zeit>/ -> nie gleich. 37 von 133 Text-
     ausgaben in kurz_20261217_102929 enthalten den Laufpfad -> 'gleicher Schluessel' braucht Platzhalter <LAUF> in Schluessel, Pfaden und Textinhalt.
Synthetisch (Dummy-Stufe, strace), < 15 s:
  1 (S2+S3) Teilbau, zwei Laufwurzeln mit gleichem Inhalt (Eingabe nennt die eigene Wurzel): zweiter Lauf TREFFER; Ausgabe bitgleich zu einem frischen
    Lauf in Wurzel 2 (Laufpfad im Textinhalt umgeschrieben), stdout mit Wurzel 2.
  2 Inhalt wirklich anders (ausser dem Laufpfad) -> rechnen.
  3 Binaerausgabe (NUL-Bytes) mit Laufpfad -> KEIN Eintrag (Umschreiben wuerde Formate zerstoeren), Grund genannt.
  4 (S1) kurzkette.beschleuniger_umgebung: ohne Aufruferumgebung -> RCPARK_STUFEN_CACHE=1 + Laufwurzel; ausdrueckliches =0 bleibt 0.
rc 0 = gruen, 1 = FEHLER."""
import os, sys, json, shutil, tempfile, contextlib, io

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import gesamtkette as GK, datei_spur as DS, stufen_spur_cache as SSC


@contextlib.contextmanager
def umg(**kw):
    alt = {k: os.environ.get(k) for k in kw}
    for k, v in kw.items():
        if v is None: os.environ.pop(k, None)
        else: os.environ[k] = v
    try: yield
    finally:
        for k, v in alt.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v


def main():
    fehler = []
    ok = lambda b, t: (print(("ok    " if b else "FEHLER ") + t, file=sys.stderr), None if b else fehler.append(t))
    # 4 (S1) zuerst: braucht kein strace
    import kurzkette as KK
    f = getattr(KK, "beschleuniger_umgebung", None)
    ok(f is not None, "4 kurzkette.beschleuniger_umgebung fehlt (Schalter haengt an der Aufruferumgebung)")
    if f:
        e = f({}, "/x/kurz_1")
        ok(e.get("RCPARK_STUFEN_CACHE") == "1" and e.get("RCPARK_STUFEN_CACHE_WURZEL") == "/x/kurz_1", f"4 ohne Aufruferumgebung: Cache an + Laufwurzel ({e})")
        e = f({"RCPARK_STUFEN_CACHE": "0"}, "/x/kurz_1")
        ok(e.get("RCPARK_STUFEN_CACHE") == "0", "4 ausdrueckliches RCPARK_STUFEN_CACHE=0 des Aufrufers bleibt 0")
    if not DS.verfuegbar(): print("UEBERSPRUNGEN (strace fehlt): Faelle 1-3"); return 1 if fehler else 0
    SSC.MIN_FREI_GB = 0
    basis = "/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else os.path.expanduser("~")
    w = tempfile.mkdtemp(prefix="test_stufen_cache_kurz_", dir=basis)
    try:
        def wurzel(n, inhalt="eins"):
            L = os.path.join(w, n); os.makedirs(os.path.join(L, "daten"), exist_ok=True)
            json.dump(dict(quelle=os.path.join(L, "daten", "x.png"), wert=inhalt), open(os.path.join(L, "daten", "ein.json"), "w"))
            return L
        def cmd(L, binaer=False):
            ein, aus = os.path.join(L, "daten", "ein.json"), os.path.join(L, "daten", "aus.json" if not binaer else "aus.bin")
            code = (f"import json; d=json.load(open({ein!r})); s=json.dumps(dict(gelesen={ein!r}, wert=d['wert'].upper(), quelle=d['quelle'])); "
                    + (f"open({aus!r},'wb').write(b'\\x00'+s.encode())" if binaer else f"open({aus!r},'w').write(s)") + f"; print('ERGEBNIS', {aus!r})")
            return [sys.executable, "-I", "-c", code]
        B = dict(schritte=[], _pfad=os.path.join(w, "gesamtkette_bericht.json")); E = lambda: B["schritte"][-1]; log = os.path.join(w, "k.log")
        GK._TB.clear(); GK._TB.update(dict(gelaufen=set(), bauteil="kurzkette"))                     # Teilbau wie jede Kurzkette
        try:
            with umg(RCPARK_STUFEN_CACHE="1", RCPARK_STUFEN_CACHE_DIR_SPUR=os.path.join(w, "cache"), RCPARK_PLATZ_TOR="test_ersetzt", RCPARK_STUFEN_SPUR=None,
                     RCPARK_SPUR_AKTIV=None), contextlib.redirect_stdout(io.StringIO()):
                L1, L2, L3 = wurzel("kurz_1"), wurzel("kurz_2"), wurzel("kurz_3")
                with umg(RCPARK_STUFEN_CACHE_WURZEL=L1): GK._lauf_einmal(B, "probe", cmd(L1), log)
                ok(str(E().get("cache", "")).startswith("eintrag"), f"1 Teilbau: erster Lauf legt Eintrag an ({E().get('cache')})")
                # frische Referenz in Wurzel 3 (gleicher Inhalt), ohne Cache
                with umg(RCPARK_STUFEN_CACHE="0", RCPARK_STUFEN_CACHE_WURZEL=L3): _, out3 = GK._lauf_einmal(B, "probe", cmd(L3), log)
                with umg(RCPARK_STUFEN_CACHE_WURZEL=L2): rc2, out2 = GK._lauf_einmal(B, "probe", cmd(L2), log)
                ok(str(E().get("cache", "")).startswith("treffer"), f"1 zweite Laufwurzel, gleicher Inhalt -> TREFFER ({E().get('cache')})")
                a2 = open(os.path.join(L2, "daten", "aus.json")).read() if os.path.exists(os.path.join(L2, "daten", "aus.json")) else None
                a3 = open(os.path.join(L3, "daten", "aus.json")).read()
                ok(a2 == a3.replace(L3, L2), f"1 Ausgabe = frischer Lauf (Laufpfad umgeschrieben): {a2!r}")
                ok(L2 in (out2 or "") and L1 not in (out2 or ""), "1 stdout nennt Wurzel 2, nie Wurzel 1")
                L4 = wurzel("kurz_4", inhalt="zwei")
                with umg(RCPARK_STUFEN_CACHE_WURZEL=L4): GK._lauf_einmal(B, "probe", cmd(L4), log)
                ok(not str(E().get("cache", "")).startswith("treffer") and "ZWEI" in open(os.path.join(L4, "daten", "aus.json")).read(), f"2 anderer Inhalt -> rechnen ({E().get('cache')})")
                with umg(RCPARK_STUFEN_CACHE_WURZEL=L1): GK._lauf_einmal(B, "binaer", cmd(L1, binaer=True), log)
                ok("kein Eintrag" in str(E().get("cache")) and "Laufpfad" in str(E().get("cache")), f"3 Binaerausgabe mit Laufpfad -> kein Eintrag ({E().get('cache')})")
        finally:
            GK._TB.clear()
    finally:
        shutil.rmtree(w, ignore_errors=True)
    print("GRUEN test_stufen_cache_kurzkette" if not fehler else f"ROT test_stufen_cache_kurzkette: {len(fehler)} Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
