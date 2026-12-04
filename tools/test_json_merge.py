#!/usr/bin/env python3
"""test_json_merge.py - Test fuer den Git-Merge-Treiber tools/json_merge.py (04.12.2026).
Anlass: Merge Tuer-Zweig a0ebf276 (04.12.) - Konflikte in tools/befunde_status.json + tools/schwellen_register.json, von Hand je Schluessel/ID geloest.
Prueft: Register (Objekt) beide Seiten neue Schluessel; Befundliste je 'id' (Status auf einer Seite geaendert, andere Seite neuer Befund -> keine doppelten IDs);
beide aendern denselben Befund verschieden -> Konflikt; Liste ohne id wie bisher. ECHTER FALL: git merge-tree-Nachbau mit Commits d8efd549c^/main-Stand.
ROTE PROBE: alte Listenregel (JSON-Identitaet) erzeugt bei Statusaenderung doppelte IDs. Aufruf: python3 -I tools/test_json_merge.py"""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json_merge as JM

F = 0
def pruef(ok, txt):
    global F
    print(("    ok " if ok else "FEHLER ") + txt); F += 0 if ok else 1

# Register: beide Seiten fuegen verschiedene Schluessel hinzu
b = {"a": {"wert": 1}}; o = dict(b, x={"wert": 2}); t = dict(b, y={"wert": 3})
r = JM.merge(b, o, t); pruef(set(r) == {"a", "x", "y"}, f"Register beide neuen Schluessel: {sorted(r)}")

# Befunde: Status bei uns geaendert, bei denen neuer Befund + anderer Status geaendert
B = {"befunde": [{"id": "T1", "status": "offen"}, {"id": "T2", "status": "offen"}]}
O = copy.deepcopy(B); O["befunde"][0]["status"] = "gebaut"
T = copy.deepcopy(B); T["befunde"][1]["status"] = "widerlegt"; T["befunde"].append({"id": "T3", "status": "offen"})
r = JM.merge(B, O, T); ids = [x["id"] for x in r["befunde"]]; st = {x["id"]: x["status"] for x in r["befunde"]}
pruef(ids == ["T1", "T2", "T3"], f"je id, keine Doppelten: {ids}")
pruef(st == {"T1": "gebaut", "T2": "widerlegt", "T3": "offen"}, f"beide Statusaenderungen + neuer Befund: {st}")

# beide aendern denselben Befund verschieden -> Konflikt
O2 = copy.deepcopy(B); O2["befunde"][0]["status"] = "gebaut"; T2 = copy.deepcopy(B); T2["befunde"][0]["status"] = "widerlegt"
try: JM.merge(B, O2, T2); pruef(False, "gleicher Befund verschieden geaendert muss Konflikt sein")
except JM.Konflikt as e: pruef(True, f"gleicher Befund verschieden -> Konflikt ({e})")

# dieselbe id auf beiden Seiten neu angelegt (GPU-Wache-Befund, echter Fall 04.12.): gleicher Status -> unsere; anderer Status -> Konflikt
O3 = copy.deepcopy(B); O3["befunde"].append({"id": "G", "status": "offen", "erstellt": "11:10"})
T3 = copy.deepcopy(B); T3["befunde"].append({"id": "G", "status": "offen", "erstellt": "07:54"})
r = JM.merge(B, O3, T3); g = [x for x in r["befunde"] if x["id"] == "G"]
pruef(len(g) == 1 and g[0]["erstellt"] == "11:10", f"beide neu, gleicher Status -> unsere Fassung: {g}")
T3["befunde"][-1]["status"] = "gebaut"
try: JM.merge(B, O3, T3); pruef(False, "beide neu, verschiedener Status muss Konflikt sein")
except JM.Konflikt: pruef(True, "beide neu, verschiedener Status -> Konflikt")

# Liste ohne id: alte Regel
r = JM.merge([1, 2], [1, 2, 3], [1, 2, 4]); pruef(r == [1, 2, 3, 4], f"Liste ohne id wie bisher: {r}")

# ROTE PROBE: alte Identitaetsregel - derselbe Befund auf beiden Seiten verschieden geaendert -> still doppelte ID statt Konflikt
def alte_liste(b, o, t):
    bi = {JM.ident(x) for x in b}; oi = {JM.ident(x) for x in o}; ti = {JM.ident(x) for x in t}
    return [x for x in o if JM.ident(x) not in bi - ti] + [x for x in t if JM.ident(x) not in bi and JM.ident(x) not in oi]
alt_ids = [x["id"] for x in alte_liste(B["befunde"], O2["befunde"], T2["befunde"])]
pruef(len(alt_ids) != len(set(alt_ids)), f"ROTE PROBE alte Regel erzeugt doppelte IDs: {alt_ids}")

# ECHTER FALL: Merge Tuer-Zweig 04.12. (Konflikt von Hand geloest) - Treiber muss dasselbe Ergebnis (IDs + Status) liefern
import subprocess
def git(*a): return subprocess.run(["git", *a], capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
m = git("log", "--format=%H", "-1", "--grep=Merge Tuer f04 Portal mit Profil").stdout.strip()
if not m: print("    (echter Fall uebersprungen: Merge-Commit nicht im Verlauf)")
else:
    p1, p2 = git("rev-parse", m + "^1").stdout.strip(), git("rev-parse", m + "^2").stdout.strip(); mb = git("merge-base", p1, p2).stdout.strip()
    for datei in ("tools/befunde_status.json", "tools/schwellen_register.json"):
        b_, o_, t_, e_ = (json.loads(git("show", f"{c}:{datei}").stdout) for c in (mb, p1, p2, m))
        try: r = JM.merge(b_, o_, t_)
        except JM.Konflikt as e: pruef(False, f"echter Fall {datei}: Konflikt {e}"); continue
        if datei.endswith("befunde_status.json"):
            gl = {x["id"]: x.get("status") for x in r["befunde"]} == {x["id"]: x.get("status") for x in e_["befunde"]}
            ids = [x["id"] for x in r["befunde"]]
            pruef(gl and len(ids) == len(set(ids)), f"echter Fall {datei}: {len(ids)} Befunde, IDs eindeutig, Status == Hand-Merge")
        else:
            pruef(r == e_, f"echter Fall {datei}: {len(r)} Schluessel == Hand-Merge")

print(f"test_json_merge: {F} Fehler"); sys.exit(1 if F else 0)
