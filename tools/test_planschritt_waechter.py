#!/usr/bin/env python3
"""Test Planschritt-Pflicht im Agenten-Waechter (Nutzer 09.12.2026: Methode statt Einzelfixes). Fuenf Faelle + Gegenprobe."""
import importlib.util, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pfade
spec = importlib.util.spec_from_file_location("aw", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude", "hooks", "agenten_waechter.py"))
aw = importlib.util.module_from_spec(spec); spec.loader.exec_module(aw)
fehler = 0
def pruefe(name, ok, info=""):
    global fehler
    print(("  ok    " if ok else "  FEHLER ") + name + (" " + info if info and not ok else ""))
    if not ok: fehler += 1
d = pfade.temp_ordner("planschritt_test")
plan = os.path.join(d, "plan_befunde_2026-12-09.md")
open(plan, "w").write("# Plan\n- S1 Finder Dachterm\n- S2 Eckquader f00\n")
G = lambda t: aw.planschritt_gruende(t, d)
pruefe("1. ohne Planschritt-Zeile -> Grund", len(G("Quelle: befund\nBAUWEISE vorher: 55/66")) == 1)
pruefe("2. gueltige ID in frischem Plan -> ok", G("Planschritt: S2 Eckquader") == [])
pruefe("3. unbekannte ID -> Grund", len(G("Planschritt: S9")) == 1 and "nicht in" in G("Planschritt: S9")[0])
alt = time.time() - 30 * 3600; os.utime(plan, (alt, alt))
pruefe("4. Plan aelter als 24 h -> Grund", len(G("Planschritt: S1")) == 1 and "alt" in G("Planschritt: S1")[0])
pruefe("5. Ausnahme ohne Zitat -> Grund", len(G("Planschritt: AUSNAHME wollte ich")) == 1)
pruefe("6. Ausnahme mit Nutzerzitat+Datum -> ok", G('Planschritt: AUSNAHME Nutzer 09.12.2026 "Ja, mach das sofort bitte"') == [])
os.remove(plan)
pruefe("7. keine Plan-Datei -> Grund plan-schleife", len(G("Planschritt: S1")) == 1 and "plan-schleife" in G("Planschritt: S1")[0])
ti = {"subagent_type": "general-purpose", "prompt": "Quelle: befund KET1\nBAUWEISE vorher: 55/66\nSkill geladen: x\nPlanschritt: S1"}
gr = aw.pruefe_auftrag(ti, {}, muster="/nonexistent/*", plan_dir=d)
pruefe("8. pruefe_auftrag nennt fehlenden Plan (ganzer Auftrag)", any("plan" in x.lower() for x in gr), str(gr))
ti2 = dict(ti, subagent_type="Explore")
pruefe("9. Lese-Agent ausgenommen", aw.pruefe_auftrag(ti2, {}, muster="/nonexistent/*", plan_dir=d) == [])
shutil.rmtree(d, ignore_errors=True)
print("test_planschritt_waechter: %d Fehler" % fehler)
sys.exit(1 if fehler else 0)
