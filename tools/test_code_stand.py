#!/usr/bin/env python3
"""Fester Test (Sekunden, nur Standardbibliothek) fuer tools/code_stand.py (22.11.2026, Nulllauf kette-schwabentor-null-1122c: Zwischenstaende ohne Code-Stand -> Fix lief nie).
  1 Hilfsmodul aendert sich (Import in einer Funktion) -> Code-Stand anders; unbeteiligte Datei aendert sich -> gleich; Fremdbibliothek (json) zaehlt nicht; Kreisimport endet
  2 Nachstufe der Seitenmodelle: sfm_seiten_modelle.NACHSTUFE nennt Vereinen (Klappung + Foto-GPS) und Tore; ihr Code-Stand steckt in den Stand-Dateien des Vereinens
  3 Verdrahtung: pipeline_objekt.py prueft 'nachstufe_code' und ruft iphone_sfm.py mit RCPARK_SFM_NUR_NACHSTUFE=1; iphone_sfm.py bricht in diesem Modus vor jedem Mapper ab,
    wenn etwas Teures neu zu rechnen waere. Den Kettenablauf mit Attrappen prueft tools/test_seiten_modelle.py (Abschnitte 4f und 5).
Python: python3 -I tools/test_code_stand.py"""
import os, sys, tempfile, shutil
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from pfade import temp_ordner                                         # 22.11.2026: Temp nicht auf Root, beim Ende aufgeraeumt (auch nach assert)
from code_stand import code_stand, dateien

S = temp_ordner("test_code_stand_")
try:
    open(os.path.join(S, "a.py"), "w").write("import json, os\ndef f():\n    from b import g\n    return g()\n")
    open(os.path.join(S, "b.py"), "w").write("import a\ndef g(): return 1\n")              # Kreisimport a <-> b
    open(os.path.join(S, "c.py"), "w").write("x = 1\n")
    d = [os.path.basename(p) for p in dateien("a.py", wurzel=S)]; assert d == ["a.py", "b.py"], f"eingerechnete Dateien {d}"
    s0 = code_stand("a.py", wurzel=S); assert len(s0) == 12 and s0 == code_stand("a.py", wurzel=S), "Code-Stand nicht stabil"
    open(os.path.join(S, "c.py"), "w").write("x = 2\n"); assert code_stand("a.py", wurzel=S) == s0, "unbeteiligte Datei aendert den Code-Stand"
    open(os.path.join(S, "b.py"), "w").write("import a\ndef g(): return 2\n"); s1 = code_stand("a.py", wurzel=S); assert s1 != s0, "geaendertes Hilfsmodul nicht erkannt"
    assert code_stand("a.py", "fehlt.py", wurzel=S) != s1, "fehlende Datei nicht eingerechnet"
    print(f"ok 1: Code-Stand {s0} -> {s1} nach Aenderung im Hilfsmodul, unbeteiligte Datei/Fremdbibliothek zaehlen nicht, Kreisimport endet")
finally: shutil.rmtree(S, ignore_errors=True)

# 4 ERREICHBARKEIT (26.11.2026, Teilbau stand_20261126_013724 VERALTET durch Bau-Bausteine): fein zaehlt nur, was das Werkzeug ALS PROGRAMM erreicht
import code_stand as CS
S = temp_ordner("test_code_stand_fein_")
try:
    D = {"w.py": "import h\nimport subprocess\ndef nur_bau():\n    from h import bau\n    return bau()\ndef main():\n    \"\"\"Doku.\"\"\"\n    subprocess.run(['python3', 'tools/p.py'])  # Programm\n    return h.mess(1)\n"
              "if __name__ == '__main__':\n    main()\n",
         "h.py": "import json\nK = 2\nB = 5\ndef mess(x):\n    return x * K\ndef bau():\n    return json.dumps(B)\nif __name__ == '__main__':\n    print(bau())\n",
         "p.py": "def main():\n    return 1\nif __name__ == '__main__':\n    main()\n"}
    def stand(**neu):
        for n, t in dict(D, **neu).items(): open(os.path.join(S, n), "w").write(t)
        CS._BAUM.clear(); CS._INFO.clear(); return CS.code_stand("w.py", wurzel=S, fein=True)
    s0 = stand(); r = lambda n, a, b: D[n].replace(a, b)
    gleich = [("h.py", "return json.dumps(B)", "return json.dumps(B + 1)", "Bau-Funktion des Hilfsmoduls"), ("h.py", "B = 5", "B = 6", "Konstante nur der Bau-Funktion"),
              ("h.py", "print(bau())", "print(bau(), 1)", "__main__-Block des Hilfsmoduls"), ("w.py", "\"\"\"Doku.\"\"\"", "\"\"\"Doku neu.\"\"\"", "Doku-Zeichenkette"),
              ("w.py", "# Programm", "# Programm starten", "Kommentar"), ("w.py", "return bau()", "return bau() or 1", "nie aufgerufene Funktion des Werkzeugs")]
    for n, a, b, was in gleich: assert stand(**{n: r(n, a, b)}) == s0, f"4: {was} geaendert -> Stand darf GLEICH bleiben"
    rot = [("h.py", "return x * K", "return x * K * 2", "erreichte Funktion des Hilfsmoduls"), ("h.py", "K = 2", "K = 3", "Konstante der erreichten Funktion"),
           ("p.py", "return 1", "return 2", "per Unterprozess gestartetes Werkzeug"), ("w.py", "    main()\n", "    main(); main()\n", "__main__-Block des Werkzeugs"),
           ("h.py", "K = 2\n", "K = 2\nprint(K)\n", "Aufruf auf Modulebene des Hilfsmoduls"), ("h.py", "def mess(x):\n    return x * K", "def mess(x):\n    return eval('x * K')", "eval im erreichten Code")]
    for n, a, b, was in rot: assert stand(**{n: r(n, a, b)}) != s0, f"4 ROTE PROBE: {was} geaendert -> Stand muss sich AENDERN"
    stand(**{"h.py": r("h.py", "def mess(x):", "def mess2(x):")}); A = {}; CS.code_stand("w.py", wurzel=S, fein=True, aufschluss=A)
    assert A["h.py"].startswith("ganz") and "mess" in A["h.py"], f"4 ROTE PROBE: h.mess erreicht, in h nicht definiert -> ganze Datei ({A['h.py']})"
    stand(); t0 = CS.teile("w.py", wurzel=S); stand(**{"p.py": r("p.py", "return 1", "return 3")})
    assert CS.teile_unterschied(t0, CS.teile("w.py", wurzel=S)) == ["p.py"], "4: teile_unterschied nennt die geaenderte Datei"
    print(f"ok 4: Erreichbarkeit - {len(gleich)} Aenderungen ausserhalb des Programmpfads lassen den Stand gleich, {len(rot)} rote Proben aendern ihn, Grund je Datei")
finally: shutil.rmtree(S, ignore_errors=True)
A = {}; CS.code_stand("fassaden_kette.py", fein=True, aufschluss=A)                # echtes Werkzeug: Bau-Bausteine nicht, Unterprozess-Werkzeuge schon
assert "bauteile.py" not in A and "nischen_fenster.py" not in A and "relief_einsatz.py" in A and "mit __main__" in A["relief_einsatz.py"] and "steine_aus_foto.py" in A, \
    f"4: fassaden_kette erreicht {sorted(A)}"
print("ok 4b: fassaden_kette (Stufe) zaehlt relief_einsatz/steine_aus_foto als Programm, nicht bauteile/nischen_fenster (nur Generator-Bau)")

q = lambda n: open(os.path.join(T, n)).read()
sm = q("sfm_seiten_modelle.py")
assert all(w in sm.split("NACHSTUFE = (")[1].split(")")[0] for w in ("seiten_vereinen.py", "seiten_gps_vereinen.py", "seiten_blick_tor.py", "gps_seiten_pruefen.py")), "NACHSTUFE unvollstaendig"
assert sm.count('code_stand("seiten_vereinen.py"') == 1 and sm.count('code_stand("seiten_gps_vereinen.py"') == 1 and 'ber["nachstufe_code"]' in sm, "Vereinen ohne Code-Stand in der Stand-Datei"
print("ok 2: Nachstufe (Klappung, Foto-GPS, Blick-Tor, GPS-Seiten-Tor) traegt den Code-Stand")
po, ip = q("pipeline_objekt.py"), q("iphone_sfm.py")
assert "seiten_nachstufe_veraltet(daten)" in po and 'RCPARK_SFM_NUR_NACHSTUFE="1"' in po, "pipeline_objekt prueft den Code-Stand der Nachstufe nicht"
assert ip.count("if NUR_NACHSTUFE and not") == 2 and ip.index("if NUR_NACHSTUFE and not _db_ok") < ip.index("SE.extrahieren_mit_tor(") and ip.index("if NUR_NACHSTUFE and not _sm") < ip.index("_konsens(f\"{w}/sparse_konsens\")"), \
    "iphone_sfm NUR NACHSTUFE bricht nicht vor Merkmalssuche/Mapper ab"
assert "code_stand('lod2_gebaeude.py')" in q("sfm_lod2_ausrichten.py"), "LoD2-Cache ohne Code-Stand des Lesers"
print("ok 3: Verdrahtung pipeline_objekt -> iphone_sfm (nur Nachstufe), Schutz vor teurem Neurechnen, LoD2-Cache mit Code-Stand")
