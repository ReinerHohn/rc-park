#!/usr/bin/env python3
"""test_zweige_zurueckgestellt_baucode.py - ein 'zurueckgestellt'-Eintrag in .claude/zweige_entschieden.json darf keinen BAUCODE verstecken.

Anlass 19.12.2026 (Nutzer: 'Das Steinrelief ist wieder am Arsch'): Ich trug steinrelief-v3weg-1218 als 'zurueckgestellt (Messgeraete)' ein, ohne die Dateien der
offenen Commits anzusehen; fuenf davon waren Baucode (tools/fassaden_kette.py, tools/quader_raster.py). Die Kette lief danach ohne das Steinrelief.
Regel: Steht 'zurueckgestellt' im Eintrag und aendert der Zweig gegen origin/main Baucode (tools/*.py ausser test_*, *_mess*, Doku), muss der Eintrag
'BAUCODE-GEPRUEFT' tragen (= ich habe die Dateien gelesen und benannt). Zweig nicht mehr vorhanden -> uebersprungen (kein Fehler).
Selbsttest: synthetische Eintraege.
"""
import json, os, re, subprocess, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAU = re.compile(r"^tools/(?!test_)[^/]+\.py$")
def baucode(dateien):
    return [d for d in dateien if BAU.match(d) and "_mess" not in d and not d.startswith("tools/versuche/")]
def zweigdateien(z):
    for ref in ("origin/" + z, z):
        if subprocess.run(["git", "-C", W, "rev-parse", "-q", "--verify", ref], capture_output=True).returncode == 0:
            r = subprocess.run(["git", "-C", W, "diff", "--name-only", "origin/main...%s" % ref], capture_output=True, text=True)
            return r.stdout.split() if r.returncode == 0 else None
    return None
def pruefen(eintraege, dateien_von):
    fehler = []
    for z, v in eintraege.items():
        if not isinstance(v, str) or not re.search(r"zur(ue|ü)ckgestellt", v, re.I): continue
        if "BAUCODE-GEPRUEFT" in v: continue
        d = dateien_von(z)
        if d is None: continue
        b = baucode(d)
        if b: fehler.append("%s: zurueckgestellt, aber Baucode im Zweig (%s ...) - Eintrag muss BAUCODE-GEPRUEFT mit Dateinamen nennen" % (z, ", ".join(b[:3])))
    return fehler
n = 0
def ok(c, t):
    global n
    print(("ok   " if c else "FEHLER ") + t); n += 0 if c else 1
ok(pruefen({"a": "ZURUECKGESTELLT: Messgeraete"}, lambda z: ["tools/fassaden_kette.py", "tools/steinrelief_mess/x.py"]) != [], "Selbsttest: Baucode versteckt -> Fehler")
ok(pruefen({"a": "zurueckgestellt BAUCODE-GEPRUEFT: nur fec20311b"}, lambda z: ["tools/fassaden_kette.py"]) == [], "Selbsttest: BAUCODE-GEPRUEFT -> ok")
ok(pruefen({"a": "zurueckgestellt"}, lambda z: ["tools/steinrelief_mess/x.py", "tools/test_x.py", "Doku/a.md"]) == [], "Selbsttest: nur Messgeraet/Test/Doku -> ok")
ok(pruefen({"a": "in main"}, lambda z: ["tools/fassaden_kette.py"]) == [], "Selbsttest: nicht zurueckgestellt -> ok")
E_ = json.load(open(os.path.join(W, ".claude", "zweige_entschieden.json")))
ALT = set(json.load(open(os.path.join(W, "tools", "zweige_zurueckgestellt_baseline.json")))["zweige"])
f = pruefen(E_, zweigdateien)
neu = [x for x in f if x.split(":")[0] not in ALT]
print("Altbestand (nie auf Verlust geprueft, Ratsche): %d Zweige, neue Faelle: %d" % (len([x for x in f if x.split(":")[0] in ALT]), len(neu)))
ok(not neu, "keine NEUEN zurueckgestellt-Eintraege mit Baucode ohne BAUCODE-GEPRUEFT" + ("" if not neu else ": " + " | ".join(neu)))
print("FEHLER gesamt: %d" % n); sys.exit(1 if n else 0)
