#!/usr/bin/env python3
"""Mini-Test (< 20 s, ohne GPU) fuer tools/bau_cache.py + tools/datei_spur.py (28.11.2026, Laufzeit der Kette: Wiederholbauten mit gleichen Eingaben).
Spiel-Generator in einem Ordner auf der Datenplatte (nicht /tmp: /tmp zaehlt in der Spur nie als Ein-/Ausgabe): liest objekt.json (Python), eine Datei per
Kindprozess 'cat' (wie C-Bibliotheken/Unterprozesse), importiert ein Hilfsmodul, listet audit/ per glob, prueft eine fehlende Datei, schreibt STL + elemente.json.
Prueft: 1. Bau -> Eintrag; 2. gleiche Eingaben -> TREFFER, Generator nicht gestartet, Ausgaben bitgleich zurueck (auch nach Loeschen); 3. jede Eingabeart
geaendert (Inhalt, Kindprozess-Datei, Hilfsmodul, neue vorher fehlende Datei, neue Datei im gelisteten Ordner, Umgebung, Befehl) -> neu gebaut;
4. rc != 0 -> kein Eintrag, rc durchgereicht; 5. Lesen+Ueberschreiben derselben Datei -> kein Eintrag; 6. Schalter aus -> alter Weg, keine Ablage;
7. datei_spur.ereignisse auf festen strace-Zeilen (Faeden unfinished/resumed, renameat2, unlinkat, ENOENT relativ)."""
import os, sys, json, shutil, tempfile, subprocess
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import bau_cache as BC, datei_spur as DS

F = []
def ok(b, t):
    print(("ok   " if b else "FEHL ") + t)
    if not b: F.append(t)

# 7. Parser ohne strace
Z = ['100 openat(AT_FDCWD</w>, "a.json", O_RDONLY|O_CLOEXEC) = 3</w/a.json>\n',
     '100 newfstatat(AT_FDCWD</w>, "fehlt.json", 0x7ff, 0) = -1 ENOENT (No such file or directory)\n',
     '101 openat(AT_FDCWD</w>, "out.stl", O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC <unfinished ...>\n',
     '100 openat(AT_FDCWD</w>, "audit", O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY) = 4</w/audit>\n',
     '101 <... openat resumed>) = 5</w/out.stl>\n',
     '100 renameat2(AT_FDCWD</w>, "t.tmp", AT_FDCWD</w>, "e.json", RENAME_NOREPLACE) = 0\n',
     '100 unlinkat(AT_FDCWD</w>, "alt.json", 0) = 0\n',
     '100 openat(AT_FDCWD</w>, "a.json", O_RDWR) = 3</w/a.json>\n',
     '100 openat(AT_FDCWD</w>, "caf\\303\\251.txt", O_RDONLY) = 6</w/caf\\303\\251.txt>\n']
z_ = DS.zusammenfassen(DS.ereignisse(Z))
ok(z_["fehlend"] == ["/w/fehlt.json"] and "/w/out.stl" in z_["ausgaben"] and z_["gelistet"] == ["/w/audit"], f"Parser: fehlend/ausgaben/gelistet {z_['fehlend']} {z_['ausgaben']} {z_['gelistet']}")
ok("/w/e.json" in z_["ausgaben"] and "/w/t.tmp" in z_["geloescht"] and "/w/alt.json" in z_["geloescht"], "Parser: renameat2 Ziel = Ausgabe, Quelle + unlinkat = geloescht")
ok(z_["lesen_vor_schreiben"] == ["/w/a.json"] and "/w/a.json" not in z_["eingaben"], "Parser: gelesen, dann selbst ueberschrieben -> lesen_vor_schreiben")
ok("/w/café.txt" in z_["eingaben"], "Parser: Umlaut-Pfad (strace-Oktal) dekodiert")

if not DS.verfuegbar():
    print("SKIP Spur-Teil: strace fehlt"); sys.exit(1 if F else 0)
basis = "/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else os.path.join(os.path.dirname(T), ".test_tmp")
os.makedirs(basis, exist_ok=True)
W = tempfile.mkdtemp(prefix="test_bau_cache_", dir=basis); Z0 = tempfile.mkdtemp(prefix="test_bau_cache_zaehler_", dir=tempfile.gettempdir())
# AUSNAHME System-Temp (29.11., bewusst): der Zaehler (wenige Bytes, im finally entfernt) muss AUSSERHALB der vom Bau-Cache erfassten Pfade liegen -
# auf der Datenplatte gilt z.txt als Ausgabe des Baus und wird bei einem Treffer zurueckgeschrieben (Fall 3 schlug dann fehl, selbst geprueft).
try:
    os.makedirs(os.path.join(W, "audit")); os.makedirs(os.path.join(W, "stl"))
    open(os.path.join(W, "objekt.json"), "w").write('{"hoehe": 3}')
    open(os.path.join(W, "audit", "fenster_auto.json"), "w").write('[1, 2]')
    open(os.path.join(W, "kind.txt"), "w").write("k1")
    open(os.path.join(W, "hilfe.py"), "w").write("FAKTOR = 2\n")
    open(os.path.join(W, "gen.py"), "w").write(
        "import os, sys, json, glob, subprocess\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nimport hilfe\n"
        "o = json.load(open('objekt.json')); n = len(glob.glob('audit/*.json'))\n"
        "k = subprocess.run(['cat', 'kind.txt'], capture_output=True, text=True).stdout\n"
        "x = 'mit' if os.path.exists('audit/zusatz.json') else 'ohne'\n"
        "open(os.environ['ZAEHLER'], 'a').write('1')\n"
        "open('stl/m.stl', 'w').write(f\"{o['hoehe'] * hilfe.FAKTOR} {n} {k} {x} {os.environ.get('SCALE')}\")\n"
        "json.dump(dict(n=n), open('elemente.json', 'w'))\n"
        "sys.exit(int(os.environ.get('GEN_RC', '0')))\n")
    zl = os.path.join(Z0, "z.txt")
    env = dict(os.environ, RCPARK_BAU_CACHE="1", RCPARK_BAU_CACHE_DIR=os.path.join(W, "_cache"), ZAEHLER=zl); env.pop(DS.SPUR_AKTIV, None)
    GEN = "SCALE=87 python3 -I gen.py"
    n_ = lambda: len(open(zl).read()) if os.path.exists(zl) else 0
    stl = os.path.join(W, "stl", "m.stl")
    def bau(gen=GEN, e=None): return BC.bauen("probe", gen, env=e or env, cwd=W)

    rc = bau(); ok(rc == 0 and n_() == 1 and len(BC._eintraege(BC.ablage("probe", env))) == 1, f"1. erster Bau rc {rc}, Generatorlaeufe {n_()}, Eintrag angelegt")
    s1 = open(stl).read(); E = BC._eintraege(BC.ablage("probe", env))[0]
    ok(any(p.endswith("/kind.txt") for p in E["eingaben"]) and any(p.endswith("/hilfe.py") for p in E["eingaben"]) and any(p.endswith("/audit/zusatz.json") for p in E["fehlend"])
       and any(p.endswith("/audit") for p in E["gelistet"]), "1. Spur: Kindprozess-Datei, Hilfsmodul, fehlende Datei, gelisteter Ordner im Eintrag")
    rc = bau(); ok(rc == 0 and n_() == 1 and open(stl).read() == s1, f"2. gleiche Eingaben -> Treffer, Generator nicht gestartet (Laeufe {n_()})")
    os.remove(stl); os.remove(os.path.join(W, "elemente.json"))
    rc = bau(); ok(rc == 0 and n_() == 1 and open(stl).read() == s1 and json.load(open(os.path.join(W, "elemente.json"))) == {"n": 1}, "2. Ausgaben geloescht -> aus der Ablage bitgleich zurueck")

    def aendern(text, tun, rueck=None):
        vor = n_(); tun(); bau(); ok(n_() == vor + 1, f"3. {text} -> neu gebaut")
        if rueck: rueck(); bau()
    aendern("objekt.json Inhalt", lambda: open(os.path.join(W, "objekt.json"), "w").write('{"hoehe": 4}'))
    aendern("Datei des Kindprozesses (cat)", lambda: open(os.path.join(W, "kind.txt"), "w").write("k2"))
    aendern("Hilfsmodul (Import)", lambda: open(os.path.join(W, "hilfe.py"), "w").write("FAKTOR = 3\n"))
    aendern("vorher fehlende Datei jetzt da", lambda: open(os.path.join(W, "audit", "zusatz.json"), "w").write("{}"))
    aendern("neue Datei im gelisteten Ordner", lambda: open(os.path.join(W, "audit", "neu.txt"), "w").write("x"))
    vor = n_(); bau(gen="SCALE=88 python3 -I gen.py"); ok(n_() == vor + 1, "3. Befehl (SCALE) geaendert -> neu gebaut")
    vor = n_(); bau(e=dict(env, OHNE_HOHL="1")); ok(n_() == vor + 1, "3. Umgebung geaendert -> neu gebaut")
    vor = n_(); bau(e=dict(env, RCPARK_JOB="anderer-job")); ok(n_() == vor, "3. nur fluechtige Variable (RCPARK_JOB) anders -> Treffer")

    ne = len(BC._eintraege(BC.ablage("probe", env))); open(os.path.join(W, "objekt.json"), "w").write('{"hoehe": 9}')
    rc = bau(e=dict(env, GEN_RC="1")); ok(rc == 1 and len(BC._eintraege(BC.ablage("probe", env))) == ne, f"4. Generator rc 1 -> rc {rc} durchgereicht, kein Eintrag")
    open(os.path.join(W, "gen2.py"), "w").write("import os\nv = open('objekt.json').read()\nopen('objekt.json', 'w').write(v)\nopen(os.environ['ZAEHLER'], 'a').write('1')\n")
    ne = len(BC._eintraege(BC.ablage("probe", env))); bau(gen="python3 -I gen2.py"); vor = n_(); bau(gen="python3 -I gen2.py")
    ok(len(BC._eintraege(BC.ablage("probe", env))) == ne and n_() == vor + 1, "5. liest + ueberschreibt objekt.json -> kein Eintrag, immer neu")
    e_aus = dict(env, RCPARK_BAU_CACHE="0", RCPARK_BAU_CACHE_DIR=os.path.join(W, "_cache_aus")); vor = n_()
    rc = BC.bauen("probe", GEN, env=e_aus, cwd=W); ok(rc == 0 and n_() == vor + 1 and not os.path.exists(os.path.join(W, "_cache_aus")), "6. Schalter aus -> alter Weg, keine Ablage")
    vor = n_(); rc = BC.bauen("probe", GEN, env=dict(env, **{DS.SPUR_AKTIV: "1", "RCPARK_BAU_CACHE_DIR": os.path.join(W, "_cache_aussen")}), cwd=W)
    ok(rc == 0 and n_() == vor + 1 and not BC._eintraege(BC.ablage("probe", dict(env, RCPARK_BAU_CACHE_DIR=os.path.join(W, "_cache_aussen")))), "6. aeussere Spur aktiv -> bauen ohne Eintrag")
finally:
    shutil.rmtree(W, ignore_errors=True); shutil.rmtree(Z0, ignore_errors=True)
print(f"{len(F)} Fehler"); sys.exit(1 if F else 0)
