#!/usr/bin/env python3
"""test_kette_preflight.py - PREFLIGHT der Gesamtkette (tools/kette_preflight.py, 25.11.2026: 23 % Kettenzeit 1122* durch Infrastruktur).
Verwandt/Vorlaeufer: tools/test_kette_generator_fehlt.py (GENERATOR_FEHLT), tools/test_kette_beleg.py.
Synthetischer Baum (tools/gesamtkette.py-Attrappe, Generator, objekt.json, daten/): gruen -> 0 Befunde; je eine rote Probe je Befundart (Generator fehlt,
Generator-Argument fehlt, Syntax per Import, bash -n, Werkzeug fehlt, undefinierter Name, Arbeitsbaum ohne unversionierte Eingabe, tote Verknuepfung, STL fehlt bei
reinem Lesen, fotos_dir fehlt, Platz); Gegenproben (Kommentar-Nennung zaehlt nicht, ohne Baustufe kein GENERATOR_FEHLT, 'anlegen' legt objekt.json an).
Am echten Repo: alle von gesamtkette.py gerufenen Werkzeuge kompilieren; gesamtkette ruft pruefen() vor der ersten Stufe und bricht bei Rot mit abschluss(3) ab."""
import os, sys, ast, json, shutil, tempfile, time
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import kette_preflight as K
F_ = 0
def pruef(b, t):
    global F_
    print(("  ok   " if b else "  FEHLER ") + t)
    if not b: F_ += 1
codes = lambda F: sorted({c for c, _ in F})
ALLE = ["bauen", "kanten", "fassaden", "seiten", "html"]

td = __import__("pfade").temp_ordner(prefix="preflight_")
def baum(r):
    os.makedirs(os.path.join(r, "tools")); os.makedirs(os.path.join(r, "modelle", "obj")); os.makedirs(os.path.join(r, "modelle", "stl")); os.makedirs(os.path.join(r, "daten", "obj", "fotos"))
    shutil.copy(os.path.join(HIER, "code_stand.py"), os.path.join(r, "tools"))
    open(os.path.join(r, "tools", "gesamtkette.py"), "w").write('"""Doku nennt tools/doku_nur.py"""\nimport os\n# Kommentar nennt tools/kommentar_nur.py\nC = ["python3", "tools/a.py"]\nS = ["bash", "tools/b.sh"]\n')
    open(os.path.join(r, "tools", "a.py"), "w").write("import c\nprint(c.X)\n")
    open(os.path.join(r, "tools", "c.py"), "w").write("X = 1\n")
    open(os.path.join(r, "tools", "b.sh"), "w").write("#!/bin/bash\necho ok\n")
    open(os.path.join(r, "modelle", "obj_gen.py"), "w").write("import sys\nsys.path.insert(0, 'tools')\nimport c\n")
    json.dump(dict(generator="SCALE=87 python3 modelle/obj_gen.py modelle/stl/obj_1-87.stl daten/obj/fotos", stl="modelle/stl/obj_1-87.stl", fotos_dir="daten/obj/fotos"),
              open(os.path.join(r, "modelle", "obj", "objekt.json"), "w"))
    open(os.path.join(r, "modelle", "stl", "obj_1-87.stl"), "wb").write(b"\0" * 84)
R = os.path.join(td, "r"); baum(R)
P = lambda **k: K.pruefen(R, "obj", "obj", dran=k.pop("dran", ALLE), undefiniert=False, **k)

F, H = P(); pruef(F == [], f"gruen: synthetischer Baum ohne Befund ({F})")
# Werkzeugliste: Zeichenketten ja, Kommentar/Modul-Doku nein
w = K.kette_werkzeuge(R); pruef("a.py" in w and "b.sh" in w and "kommentar_nur.py" not in w and "doku_nur.py" not in w, f"Werkzeuge nur aus Zeichenketten ({w})")
# Generator fehlt
os.rename(os.path.join(R, "modelle", "obj_gen.py"), os.path.join(td, "gen.bak"))
F, _ = P(); pruef("GENERATOR_FEHLT" in codes(F), f"rot: Generator fehlt -> GENERATOR_FEHLT ({codes(F)})")
F, _ = P(dran=["html", "vergleich"]); pruef("GENERATOR_FEHLT" not in codes(F) and F == [], f"Gegenprobe: nur lesende Stufen brauchen keinen Generator ({codes(F)})")
pruef(K.generator_fehlt(R, "obj").startswith("FEHLER GENERATOR_FEHLT: modelle/obj_gen.py fehlt"), "generator_fehlt(): Zeile wie bisher in gesamtkette")
os.rename(os.path.join(td, "gen.bak"), os.path.join(R, "modelle", "obj_gen.py"))
# Generator-Argument (daten/...) fehlt + fotos_dir fehlt
shutil.rmtree(os.path.join(R, "daten", "obj", "fotos"))
F, _ = P(); pruef("EINGABE_FEHLT" in codes(F) and any("daten/obj/fotos (Argument des Generators)" in t for _, t in F), f"rot: Generator-Argument daten/obj/fotos fehlt ({F[:1]})")
pruef(any("fotos_dir daten/obj/fotos fehlt" in t for _, t in F), "rot: fotos_dir fehlt bei Foto-Stufen ohne Sammeln")
F2, H2 = P(dran=["sammeln", "html"]); pruef(not any("fotos_dir" in t for _, t in F2) and any("fotos_dir" in h for h in H2), "Gegenprobe: mit 'sammeln' nur Hinweis")
os.makedirs(os.path.join(R, "daten", "obj", "fotos"))
# tote Verknuepfung daten/<quelle>
os.symlink(os.path.join(td, "gibtsnicht"), os.path.join(R, "daten", "quelle2"))
F, _ = K.pruefen(R, "obj", "quelle2", dran=ALLE, undefiniert=False); pruef(any("daten/quelle2 ist eine tote Verknuepfung" in t for _, t in F), f"rot: tote Verknuepfung daten/<quelle> ({codes(F)})")
os.remove(os.path.join(R, "daten", "quelle2"))
# STL fehlt bei reinem Lesen
os.rename(os.path.join(R, "modelle", "stl", "obj_1-87.stl"), os.path.join(td, "stl.bak"))
F, _ = P(dran=["html", "vergleich"]); pruef(codes(F) == ["STL_FEHLT"], f"rot: STL fehlt, kein Bau, Stufe html liest es ({codes(F)})")
F, _ = P(); pruef("STL_FEHLT" not in codes(F), "Gegenprobe: mit Bau-Stufe kein STL_FEHLT (der Bau schreibt es)")
os.rename(os.path.join(td, "stl.bak"), os.path.join(R, "modelle", "stl", "obj_1-87.stl"))
# Syntax per Import (c.py), bash -n, Werkzeug fehlt
open(os.path.join(R, "tools", "c.py"), "w").write("X = (1\n")
F, _ = P(); pruef(any(c == "SYNTAX" and "c.py" in t for c, t in F), f"rot: Syntaxfehler in einem IMPORTIERTEN Hilfsmodul ({F})")
open(os.path.join(R, "tools", "c.py"), "w").write("X = 1\n")
open(os.path.join(R, "tools", "b.sh"), "w").write("#!/bin/bash\nif then fi\n")
F, _ = P(); pruef(any(c == "SYNTAX" and "b.sh" in t for c, t in F), f"rot: bash -n ({codes(F)})")
open(os.path.join(R, "tools", "b.sh"), "w").write("#!/bin/bash\necho ok\n")
os.remove(os.path.join(R, "tools", "a.py"))
F, _ = P(); pruef(any(c == "WERKZEUG_FEHLT" and "a.py" in t for c, t in F), f"rot: gerufenes Werkzeug fehlt ({codes(F)})")
open(os.path.join(R, "tools", "a.py"), "w").write("import c\nprint(c.X)\n")
# undefinierter Name (Attrappe von test_undefinierte_namen.py: Format wie das Original)
open(os.path.join(R, "tools", "test_undefinierte_namen.py"), "w").write("print(\"    FEHLER a.py:2 undefinierter Name 'q5'\")\nprint(\"    FEHLER fremd.py:1 undefinierter Name 'z'\")\nprint('FEHLER undefinierte Namen: 2 neu')\nraise SystemExit(1)\n")
F, _ = K.pruefen(R, "obj", "obj", dran=ALLE); pruef([c for c, _ in F] == ["UNDEFINIERT"] and "a.py:2" in F[0][1], f"rot: undefinierter Name in gerufenem Werkzeug, fremde Datei nicht ({F})")
open(os.path.join(R, "tools", "test_undefinierte_namen.py"), "w").write("print('FEHLER pyflakes fehlt: ...')\nraise SystemExit(1)\n")
F, H = K.pruefen(R, "obj", "obj", dran=ALLE); pruef(F == [] and any("pyflakes" in h for h in H), "pyflakes fehlt -> Hinweis, kein Abbruch")
os.remove(os.path.join(R, "tools", "test_undefinierte_namen.py"))
# objekt.json fehlt: rot, ausser 'anlegen' laeuft
os.rename(os.path.join(R, "modelle", "obj", "objekt.json"), os.path.join(td, "obj.bak"))
F, _ = P(); pruef("OBJEKT_FEHLT" in codes(F), "rot: objekt.json fehlt")
F, _ = P(dran=["anlegen"] + ALLE); pruef("OBJEKT_FEHLT" not in codes(F) and "GENERATOR_FEHLT" not in codes(F), f"Gegenprobe: 'anlegen' legt objekt.json an ({codes(F)})")
os.rename(os.path.join(td, "obj.bak"), os.path.join(R, "modelle", "obj", "objekt.json"))
# Platz
F, _ = P(platz=lambda: "nur 1.0 GB frei"); pruef(codes(F) == ["PLATZ"], "rot: Platz")
# Arbeitsbaum (Fall 1122ze): Haupt-Checkout hat Generator + daten/<ziel>, Arbeitsbaum nicht
HC = os.path.join(td, "haupt"); baum(HC); os.makedirs(os.path.join(HC, ".git", "worktrees", "w1"))
W = os.path.join(td, "w1"); baum(W); open(os.path.join(W, ".git"), "w").write(f"gitdir: {HC}/.git/worktrees/w1\n")
pruef(K.haupt_checkout(W) == HC and K.haupt_checkout(HC) is None, "Haupt-Checkout eines Arbeitsbaums erkannt")
F, _ = K.pruefen(W, "obj", "obj", dran=ALLE, undefiniert=False); pruef(F == [], f"gruen: vollstaendiger Arbeitsbaum ({F})")
shutil.rmtree(os.path.join(W, "daten", "obj")); os.remove(os.path.join(W, "modelle", "obj_gen.py"))
F, _ = K.pruefen(W, "obj", "obj", dran=ALLE, undefiniert=False)
pruef(sum(c == "ARBEITSBAUM_UNVOLLSTAENDIG" for c, _ in F) == 2 and any("ln -s" in t and "daten/obj" in t for _, t in F), f"rot: Arbeitsbaum ohne Generator und daten/obj -> 2x ARBEITSBAUM_UNVOLLSTAENDIG ({codes(F)})")

# echtes Repo: alle gerufenen Werkzeuge kompilieren (gruen), Laufzeit
root = os.path.dirname(HIER); t0 = time.time(); w = K.kette_werkzeuge(root)
import code_stand as CS
alle = set(CS.dateien(*[n for n in w if n.endswith(".py")], wurzel=HIER)) | {os.path.join(HIER, n) for n in w}
fs = K._syntax(sorted(alle)); pruef(fs == [] and len(alle) > 50, f"echtes Repo: {len(alle)} gerufene Werkzeuge vorhanden und syntaktisch gueltig in {time.time() - t0:.1f} s ({fs[:2]})")
# gesamtkette: pruefen() vor der ersten Stufe, Rot -> abschluss(3) (Quelltext)
s = open(os.path.join(HIER, "gesamtkette.py")).read(); ast.parse(s)
i = s.find("KPF.pruefen(ROOT"); j = s.find('    if dran("anlegen"):'); k = s.find("if F_pf: return abschluss(3", i)
pruef(0 < i < k < j, "gesamtkette.main: PREFLIGHT vor der ersten Stufe, Rot -> return abschluss(3, ...)")
import importlib.util as IU      # nicht per Name: kette_preflight.pruefen() hat die Attrappen-Baeume vorn in sys.path gesetzt
sp_ = IU.spec_from_file_location("gesamtkette_echt", os.path.join(HIER, "gesamtkette.py")); GK = IU.module_from_spec(sp_); sp_.loader.exec_module(GK)
os.environ["RCPARK_PREFLIGHT"] = "test_aus"
pruef(GK.KPF_TEST_AUS("_schnelltest_kette") and not GK.KPF_TEST_AUS("schwabentor-1122") and not GK.KPF_TEST_AUS("kprobe_kaufhaus"),
      "Test-Schalter RCPARK_PREFLIGHT=test_aus wirkt NUR fuer Testobjekte '_schnelltest*' (echte Objekte: Preflight nie abschaltbar)")
os.environ.pop("RCPARK_PREFLIGHT"); pruef(not GK.KPF_TEST_AUS("_schnelltest_kette"), "ohne Schalter auch fuer Testobjekte an")
g = s.find('kette_preflight").generator_fehlt(ROOT'); b = s.find('lauf(B, "bauen",')
pruef(0 < g < b and "raise SystemExit(3)" in s[g:b], "gesamtkette: generator_fehlt() (eine Stelle) vor dem ersten Bau, SystemExit(3)")
shutil.rmtree(td, ignore_errors=True)
print(f"test_kette_preflight: {F_} Fehler"); sys.exit(1 if F_ else 0)
