#!/usr/bin/env python3
"""test_ketten_probelauf_sperre.py - PROBELAUF ENTKOPPELT von der MERGE-SPERRE (25.11.2026: ketten_probelauf.sh brach bei aktiver Sperre mit Exit 4 ab ->
die Probelaeufe fuer Probe 33/34 liefen nie). Verwandt/Vorlaeufer: tools/test_bestand_tor.py (Teil 7: Sperre + RCPARK_SPERRE_TEST), tools/test_ketten_probelauf.py.
Sperre per RCPARK_MERGE_SPERRE_WURZEL (synthetischer bestand_tor.json mit Rueckschritt), nichts wird gerechnet (--plan bzw. Abbruch an den Voraussetzungen,
RCPARK_PROBE_WURZEL = leerer Testordner, kein Grundstand):
  1 Sperre aktiv, --plan: der Plan LAEUFT (Befehle S1/S2 erscheinen), Ende 'MERGE weiterhin GESPERRT', Exit nie 0 (4, oder 3 wenn eine Voraussetzung fehlt).
  2 Sperre aktiv, ohne --plan: kommt an der Sperre VORBEI bis zur Voraussetzungspruefung (Kopfzeile KETTEN-PROBELAUF), Exit 3 (nicht 0), Zeile 'MERGE weiterhin GESPERRT'.
  3 merge_sperre.sh bleibt unveraendert rot (Exit 1, 'MERGE GESPERRT') - die Sperre selbst ist nicht aufgeweicht.
  4 ohne Sperre: keine Sperrzeile.
  5 rote Probe: Kopie des Skripts mit dem alten Verhalten (exit 4 an der Sperre) bzw. ohne Endfalle faellt durch die Pruefung."""
import os, sys, json, shutil, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HIER = os.path.dirname(os.path.abspath(__file__)); SH = os.path.join(HIER, "ketten_probelauf.sh")
F_ = 0
def pruef(b, t):
    global F_
    print(("  ok   " if b else "  FEHLER ") + t)
    if not b: F_ += 1
td = __import__("pfade").temp_ordner(prefix="probesperre_"); M = os.path.join(td, "modelle"); os.makedirs(os.path.join(M, "o1", "audit"))
json.dump(dict(zeit="2026-11-25 20:00", rueckschritt=["vorbau_f00 F1 0.41 < Bestand 0.55"]), open(os.path.join(M, "o1", "audit", "bestand_tor.json"), "w"))
LEER = os.path.join(td, "leer"); os.makedirs(LEER)
env = lambda wurzel: {k: v for k, v in dict(os.environ, RCPARK_MERGE_SPERRE_WURZEL=wurzel, RCPARK_PROBE_WURZEL=os.path.join(td, "probe")).items() if k not in ("RCPARK_SPERRE_TEST", "RCPARK_JOB")}
def lauf(sh, args, wurzel): return subprocess.run(["bash", sh] + args, capture_output=True, text=True, env=env(wurzel), timeout=120)

def urteil(sh):
    """True, wenn das Skript bei aktiver Sperre laeuft und trotzdem nie gruen meldet."""
    ok = True
    r = lauf(sh, ["--plan"], M); o = r.stdout
    ok &= "S1 cache:" in o and "MERGE weiterhin GESPERRT" in o and r.returncode != 0 and (r.returncode == 4 or (r.returncode == 3 and "VORAUSSETZUNG FEHLT" in o))
    r2 = lauf(sh, [], M); o2 = r2.stdout
    ok &= "KETTEN-PROBELAUF" in o2 and "MERGE weiterhin GESPERRT" in o2 and r2.returncode == 3
    return ok, r, r2

ok, r, r2 = urteil(SH)
pruef("S1 cache:" in r.stdout and "MERGE GESPERRT" in r.stdout, f"1 Sperre aktiv, --plan: Plan laeuft trotzdem (Exit {r.returncode})")
pruef("MERGE weiterhin GESPERRT" in r.stdout and r.returncode != 0 and (r.returncode == 4 or "VORAUSSETZUNG FEHLT" in r.stdout),
      f"1 Ende 'MERGE weiterhin GESPERRT', Exit nie 0 ({r.returncode}; {[z for z in r.stdout.splitlines() if 'weiterhin' in z][:1]})")
pruef("KETTEN-PROBELAUF" in r2.stdout and r2.returncode == 3 and "MERGE weiterhin GESPERRT" in r2.stdout,
      f"2 Sperre aktiv, echter Aufruf: an der Sperre vorbei bis zu den Voraussetzungen, Exit {r2.returncode} (nicht 0/gruen)")
pruef(not os.path.exists(os.path.join(td, "probe")), "nichts angelegt/gerechnet (Testordner der Probe leer)")
r3 = subprocess.run(["bash", os.path.join(HIER, "merge_sperre.sh"), "o1"], capture_output=True, text=True, env=env(M))
pruef(r3.returncode == 1 and "MERGE GESPERRT" in r3.stdout, f"3 merge_sperre.sh bleibt rot (Exit {r3.returncode})")
r4 = lauf(SH, ["--plan"], LEER); sb = subprocess.run(["bash", os.path.join(HIER, "merge_sperre.sh")], capture_output=True, text=True, env=env(LEER)).returncode
pruef(sb != 0 or "MERGE weiterhin GESPERRT" not in r4.stdout, f"4 ohne Sperre keine Sperrzeile (merge_sperre rc {sb}, Probelauf rc {r4.returncode})")
# 1b Endfalle allein (der volle Probelauf ist hier nicht startbar): Probelauf ok (exit 0) + Sperre -> Exit 4 + Zeile 'PROBELAUF ok, MERGE weiterhin GESPERRT'; rot bleibt rot
q = open(SH).read(); i = q.find("sperre_ende() {"); j = q.find("trap sperre_ende EXIT")
fn = q[i:j]
for rc_in, soll, zeile in ((0, 4, "PROBELAUF ok, MERGE weiterhin GESPERRT"), (1, 1, "PROBELAUF rc 1, MERGE weiterhin GESPERRT"), (2, 2, "PROBELAUF rc 2, MERGE weiterhin GESPERRT")):
    r5 = subprocess.run(["bash", "-c", f'HIER="{HIER}"; SPERRE_RC=1\n{fn}\ntrap sperre_ende EXIT\nexit {rc_in}'], capture_output=True, text=True, env=env(M))
    pruef(i > 0 and r5.returncode == soll and zeile in r5.stdout, f"1b Probelauf rc {rc_in} + Sperre -> Exit {r5.returncode} (Soll {soll}), '{zeile}'")
r5 = subprocess.run(["bash", "-c", f'HIER="{HIER}"; SPERRE_RC=0\n{fn}\ntrap sperre_ende EXIT\nexit 0'], capture_output=True, text=True, env=env(LEER))
sb0 = subprocess.run(["bash", os.path.join(HIER, "merge_sperre.sh")], capture_output=True, text=True, env=env(LEER)).returncode
pruef(sb0 != 0 or (r5.returncode == 0 and "GESPERRT" not in r5.stdout), f"1b ohne Sperre: Probelauf ok bleibt Exit 0 (merge_sperre rc {sb0}, Exit {r5.returncode})")
# 5 rote Proben: Kopien neben den Originalen der Helfer (HIER bestimmt merge_sperre.sh/ketten_probe.py)
alt = open(SH).read(); K = os.path.join(td, "kopie"); os.makedirs(K)
for n in ("merge_sperre.sh", "schwellen_beleg.py", "schwellen_register.json", "ketten_probe.py"): os.symlink(os.path.join(HIER, n), os.path.join(K, n))
def kopie(text):
    p = os.path.join(K, "ketten_probelauf.sh"); open(p, "w").write(text); return p
ok_k, _, _ = urteil(kopie(alt)); pruef(ok_k, "Kopie des neuen Skripts besteht in der Testumgebung (Vergleichsbasis der roten Proben)")
a1 = alt.replace('  echo "MERGE GESPERRT (merge_sperre.sh rc $SPERRE_RC) - der Probelauf laeuft trotzdem', '  exit 4; echo "x')
pruef(a1 != alt and not urteil(kopie(a1))[0], "5 rote Probe: altes Verhalten (exit 4 an der Sperre) faellt durch")
a2 = alt.replace("trap sperre_ende EXIT", ":")
pruef(a2 != alt and not urteil(kopie(a2))[0], "5 rote Probe: ohne Endfalle (Sperre am Ende nicht gemeldet, Exit 0 moeglich) faellt durch")
shutil.rmtree(td, ignore_errors=True)
print(f"test_ketten_probelauf_sperre: {F_} Fehler"); sys.exit(1 if F_ else 0)
