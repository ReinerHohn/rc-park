#!/usr/bin/env python3
"""test_bau_wirkung.py - BAU-WIRKUNG nach jeder Bau-Stufe (tools/bau_wirkung.py; 1122ze 4,5 h am alten STL, STL-Hash zd = ze; 1122u leeres STL rc 0).
Verwandt/Vorlaeufer: tools/test_kette_beleg.py (stl_pruefen), tools/test_kette_generator_fehlt.py.
Synthetisch: gruener Bau wird eingetragen; R1 leeres STL, R2 STL nicht neu geschrieben, R3 Bruchteil frueherer Bauten, R4 gleicher Inhalt trotz geaendertem
Generator-Code -> rot. Gegenproben: nur Kommentar geaendert, unbenutzte Funktion eines Hilfsmoduls geaendert -> kein R4; benutzte Funktion geaendert -> R4.
Kette: gesamtkette.lauf (nach den Speicher-Wiederholungen) mit einer Attrappe 'bauen_abnehmen.sh' (bash -c ...) - Bau ohne neues STL bricht mit SystemExit(3) und Zeile FEHLER BAU_WIRKUNG ab,
Bau mit frischem STL laeuft weiter; --nur-pruefen und Teilbau werden nicht geprueft."""
import os, sys, io, json, time, shutil, tempfile, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bau_wirkung as BW
F_ = 0
def pruef(b, t):
    global F_
    print(("  ok   " if b else "  FEHLER ") + t)
    if not b: F_ += 1
def stl(p, n, alt_s=0):
    open(p, "wb").write(b"\0" * 80 + n.to_bytes(4, "little") + bytes(range(50)) * n)
    if alt_s: t = time.time() - alt_s; os.utime(p, (t, t))

td = __import__("pfade").temp_ordner(prefix="bauwirkung_"); W = os.path.join(td, "tools"); os.makedirs(W)
open(os.path.join(W, "hilfe.py"), "w").write("def benutzt():\n    return 1\n\n\ndef unbenutzt():\n    return 2\n")
gen = os.path.join(td, "gen.py"); open(gen, "w").write("import hilfe\nprint(hilfe.benutzt())  # Kommentar A\n")
S = os.path.join(td, "bau_wirkung.json"); st = os.path.join(td, "m.stl")
def bau(n, stufe="bauen", alt_s=0, merken=True):
    v = BW.vorher(st, gen, wurzel=W); time.sleep(0.01); stl(st, n, alt_s); return BW.nachher(v, stufe, S, merken=merken)

r = bau(1000); pruef(r == [] and json.load(open(S))["bauen"]["groessen"] == [84 + 50 * 1000], f"gruen: erster Bau eingetragen ({r})")
r = bau(0); pruef(len(r) == 1 and r[0].startswith("R1") and "0 Dreiecke" in r[0], f"R1 leeres STL (84 Byte) rot ({r})")
v = BW.vorher(st, gen, wurzel=W); stl(st, 1000, alt_s=3600); r = BW.nachher(v, "bauen", S)
pruef(any(x.startswith("R2") for x in r), f"R2 STL vor dem Baustart geschrieben (Generator lief nicht) rot ({[x[:40] for x in r]})")
r = bau(100); pruef(any(x.startswith("R3") for x in r), f"R3 STL 10 % des Medians frueherer Bauten rot ({[x[:60] for x in r]})")
r = bau(900); pruef(r == [], f"Gegenprobe: 90 % der frueheren Groesse gruen ({r})")
r = bau(500, stufe="bauen_mit_fassaden"); pruef(r == [], "Gegenprobe: andere Stufe hat eigenen Bezug (kein R3 ohne Verlauf)")
# R4: gleiche Bytes, Generator-Code geaendert
r = bau(900); pruef(r == [], "gleicher Inhalt, gleicher Code: gruen")
open(gen, "w").write("import hilfe\nprint(hilfe.benutzt())  # Kommentar B ganz anders\n"); r = bau(900)
pruef(r == [], f"Gegenprobe: nur Kommentar im Generator geaendert -> kein R4 ({r})")
open(os.path.join(W, "hilfe.py"), "w").write("def benutzt():\n    return 1\n\n\ndef unbenutzt():\n    return 3\n"); r = bau(900)
pruef(r == [], f"Gegenprobe: unbenutzte Funktion des Hilfsmoduls geaendert -> kein R4 (code_stand fein) ({r})")
open(os.path.join(W, "hilfe.py"), "w").write("def benutzt():\n    return 7\n\n\ndef unbenutzt():\n    return 3\n"); r = bau(900)
pruef(len(r) == 1 and r[0].startswith("R4"), f"R4 gleicher STL-Inhalt trotz geaenderter BENUTZTER Funktion rot (Fall zd = ze) ({[x[:50] for x in r]})")
r = bau(901); pruef(r == [], "Gegenprobe: neuer Code + neuer Inhalt gruen")
# 07.12.2026 main1207c: Cache-Schluessel-Fix in bau_cache.py (vom Generator erreichbar) -> R4-Fehlalarm-Abbruch. Cache-Module duerfen die Gestalt nie aendern -> nicht im Code-Stand.
open(os.path.join(W, "mein_cache.py"), "w").write("def schluessel():\n    return 1\n")
open(gen, "w").write("import hilfe, mein_cache\nprint(hilfe.benutzt(), mein_cache.schluessel())\n"); r = bau(902)
open(os.path.join(W, "mein_cache.py"), "w").write("def schluessel():\n    return 2\n"); r = bau(902)
pruef(r == [], f"Cache-Modul (*_cache.py) geaendert, STL gleich -> kein R4 (Fall main1207c) ({[x[:50] for x in r]})")
# R4 mit Begleitausgabe (04.12.2026, Lauf 1204e: TOR75-Fix aendert nur elemente.json, STL bytegleich -> war Fehlalarm-Abbruch)
el = os.path.join(W, "elemente.json"); open(el, "w").write('{"e": 1}')
def bau_b(n, inhalt):
    v = BW.vorher(st, gen2, wurzel=W, begleit=[el]); time.sleep(0.01); stl(st, n); open(el, "w").write(inhalt); return BW.nachher(v, "bauen_b", S)
gen2 = os.path.join(W, "gen2.py"); open(gen2, "w").write("import hilfe\nprint(hilfe.benutzt())\n")
r = bau_b(700, '{"e": 1}'); pruef(r == [], f"Begleit: erster Bau eingetragen ({r})")
open(os.path.join(W, "hilfe.py"), "w").write("def benutzt():\n    return 8\n\n\ndef unbenutzt():\n    return 3\n")
r = bau_b(700, '{"e": 2, "Portal mit Profil": 1}')
pruef(r == [], f"R4 NICHT bei gleichem STL, wenn die Bauteilliste (Begleitausgabe) sich mit dem neuen Code aendert (1204e) ({[x[:50] for x in r]})")
open(os.path.join(W, "hilfe.py"), "w").write("def benutzt():\n    return 9\n\n\ndef unbenutzt():\n    return 3\n")
r = bau_b(700, '{"e": 2, "Portal mit Profil": 1}')
pruef(len(r) == 1 and r[0].startswith("R4"), f"R4 bleibt rot: neuer Code, STL UND Bauteilliste gleich ({[x[:50] for x in r]})")
os.remove(gen); v = BW.vorher(st, gen, wurzel=W); pruef(v["code_stand"] == "fehlt", "Generator fehlt -> Code-Stand 'fehlt' (R4 faellt weg, R2 greift)")
s = json.load(open(S)); pruef(all("code_stand" not in e and "generator_fingerabdruck" in e for e in s.values()),
                              "Stand-Schluessel ohne 'code'/'stand' (ketten_probe marken verstellt ihn nicht)")

# Kette: _lauf_einmal mit Attrappe
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"
import gesamtkette as GK
R = os.path.join(td, "root"); os.makedirs(os.path.join(R, "modelle", "o")); os.makedirs(os.path.join(R, "modelle", "stl")); os.makedirs(os.path.join(R, "daten"))
json.dump(dict(generator="python3 modelle/o_gen.py", stl="modelle/stl/o.stl"), open(os.path.join(R, "modelle", "o", "objekt.json"), "w"))
open(os.path.join(R, "modelle", "o_gen.py"), "w").write("pass\n"); stl(os.path.join(R, "modelle", "stl", "o.stl"), 50, alt_s=3600)
stl(os.path.join(td, "neu.stl"), 60)
GK.ROOT = R; B = dict(schritte=[], _pfad=os.path.join(R, "daten", "bericht.json")); log = os.path.join(R, "daten", "k.log")
out = io.StringIO(); rc = None
with contextlib.redirect_stdout(out):
    try: GK.lauf(B, "bauen", ["bash", "-c", "echo ERGEBNIS: nichts gebaut", "tools/bauen_abnehmen.sh", "o"], log, ok=(0, 1))
    except SystemExit as e: rc = e.code
pruef(rc == 3 and "FEHLER BAU_WIRKUNG bauen: R2" in out.getvalue() and B["schritte"][-1]["ok"] is False, f"Kette: Bau ohne neues STL -> SystemExit(3) + Zeile FEHLER BAU_WIRKUNG (rc {rc})")
out = io.StringIO(); rc = "kein Abbruch"
with contextlib.redirect_stdout(out):
    try: GK.lauf(B, "bauen", ["bash", "-c", f"cp {td}/neu.stl modelle/stl/o.stl; echo ERGEBNIS: gebaut", "tools/bauen_abnehmen.sh", "o"], log, ok=(0, 1))
    except SystemExit as e: rc = e.code
pruef(rc == "kein Abbruch" and B["schritte"][-1]["ok"] is True and os.path.isfile(os.path.join(R, "daten", "bau_wirkung.json")), f"Kette: Bau mit frischem STL laeuft weiter, Stand eingetragen ({rc})")
stl(os.path.join(td, "neu.stl"), 61); m_ = os.path.join(td, "erster_versuch"); out = io.StringIO(); rc = "kein Abbruch"
with contextlib.redirect_stdout(out):
    try: GK.lauf(B, "bauen", ["bash", "-c", f"if [ -f {m_} ]; then cp {td}/neu.stl modelle/stl/o.stl; echo ERGEBNIS: gebaut; else touch {m_}; echo MemoryError; exit 137; fi", "tools/bauen_abnehmen.sh", "o"], log, ok=(0, 1))
    except SystemExit as e: rc = e.code
pruef(rc == "kein Abbruch" and "SPEICHERMANGEL" in out.getvalue() and B["schritte"][-1]["ok"] is True, f"Kette: Speichermangel im 1. Versuch -> Wiederholung baut, Bau-Wirkung erst danach geprueft ({rc})")
pruef(GK._bau_wirkung_vorher(["bash", "tools/bauen_abnehmen.sh", "o", "--nur-pruefen"]) is None, "Abnahme --nur-pruefen wird nicht geprueft (baut nicht)")
GK._TB["x"] = 1; pruef(GK._bau_wirkung_vorher(["bash", "tools/bauen_abnehmen.sh", "o"]) is None, "Teilbau wird nicht geprueft"); GK._TB.clear()
shutil.rmtree(td, ignore_errors=True)
print(f"test_bau_wirkung: {F_} Fehler"); sys.exit(1 if F_ else 0)
