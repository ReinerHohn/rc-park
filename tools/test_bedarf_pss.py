#!/usr/bin/env python3
"""test_bedarf_pss.py - WAECHTER Klasse "Stufenbedarf als RSS-SUMME eines fork-Pools = geerbte Seiten je Arbeiter doppelt -> Stufe nie vorgezogen"
(15.12.2026, H4; Synonyme: Vorziehen blockiert, Budget RAM 15795, fork-Erbe, PSS statt RSS, Bedarfsregister aufgeblaeht).
Anlass: kurz_20261215_124004 'parallel_vorziehen_bauplan_traufe_foto: Budget: RAM 15795+0 > 6800' - 15795 = Register bauplan_dachflaeche_foto (Baummessung
Summe RSS von 1 + 28 fork-Arbeitern aus dachflaeche_aus_umriss.je_foto_parallel; MemTotal 15691 MiB, ru_maxrss der Stufe 958 MiB).
  A ECHTE PROZESSE: Kind belegt 200 MiB, forkt 4 schlafende Arbeiter -> baum() misst < 2 x 200 MiB (PSS), ram_messart 'pss' (vorher RSS ~1000 -> ROT)
  B REGISTER: PSS-Proben ersetzen eine RSS-Baumreihe (15795) ganz (messart baum_pss, verlauf neu); eine spaetere RSS-Probe verdraengt sie nicht
  C VORZIEHEN: Block bauplan_traufe_foto -> bauplan_dachflaeche_foto mit PSS-Register startet (kein 'Budget:'-Grund), mit RSS-Wert 15795 blockiert
Ohne GPU, < 10 s."""
import os, sys, json, time, shutil, tempfile, subprocess, signal
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import auslastung_messen as AM, stufen_parallel as SP
F = []
def pruef(b, t):
    print(("OK   " if b else "ROT  ") + t)
    if not b: F.append(t)

# A echte Prozesse
KIND = r"""
import os, sys, time
b = bytearray(200 * 2**20)
for i in range(0, len(b), 4096): b[i] = 1
for _ in range(4):
    if os.fork() == 0:
        time.sleep(60); os._exit(0)
print("bereit", flush=True); time.sleep(60)
"""
p = subprocess.Popen([sys.executable, "-I", "-c", KIND], stdout=subprocess.PIPE, text=True, start_new_session=True)
try:
    p.stdout.readline(); time.sleep(0.5)
    M = AM._ppid_map()
    bm = AM.baum(os.getpid(), os.getpid(), {})
    rss = sum(r for pid, (pp, r) in M.items() if pid == p.pid or pp == p.pid)
    pruef(rss > 800, f"A Vorbedingung: RSS-Summe Kind + 4 Arbeiter {rss} MiB (> 800 = geerbte Seiten mehrfach)")
    pruef(bm.get("ram_messart") == "pss" and bm["ram_kette_mb"] < 400, f"A baum() misst PSS: {bm.get('ram_kette_mb')} MiB ({bm.get('ram_messart')}), Soll < 400 (echt ~200)")
finally:
    os.killpg(p.pid, signal.SIGKILL); p.wait()

# B Register
import pfade; d = pfade.temp_ordner("test_bedarf_pss_"); t0 = 1.8e9; reg = os.path.join(d, "reg.json")
json.dump(dict(stufen=dict(bauplan_dachflaeche_foto=dict(ram_mb=15795, vram_mb=0, laeufe=10, messart="baum", verlauf=[["L-alt", 15795, 0]], belege=[]))), open(reg, "w"))
json.dump(dict(schritte=[dict(stufe="LAUF_START", ok=True), dict(stufe="bauplan_dachflaeche_foto", rc=0, ok=True, sekunden=40, start=t0)]), open(os.path.join(d, "b.json"), "w"))
def proben(name, ram, art):
    q = os.path.join(d, name)
    with open(q, "w") as f:
        for i in range(0, 50, 10):
            e = dict(t=t0 + i, kerne=1.0, vram_mb=0, ram_frei_mb=9000, ram_kette_mb=ram, vram_kette_mb=0, kinder_n=1)
            if art: e["ram_messart"] = art
            f.write(json.dumps(e) + "\n")
    return q
zz, ng = SP.bedarf_fortschreiben(os.path.join(d, "b.json"), proben("pss.jsonl", 1500, "pss"), 0, register=reg, lauf="L-pss", spur=os.path.join(d, "keine"))
R = json.load(open(reg))["stufen"]["bauplan_dachflaeche_foto"]
pruef(R["ram_mb"] == 1500 and R["messart"] == "baum_pss" and R["verlauf"] == [["L-pss", 1500, 0]], f"B PSS ersetzt RSS-Reihe: {R['ram_mb']} {R['messart']} {R['verlauf']}")
zz, ng = SP.bedarf_fortschreiben(os.path.join(d, "b.json"), proben("rss.jsonl", 9000, None), 0, register=reg, lauf="L-rss", spur=os.path.join(d, "keine"))
R = json.load(open(reg))["stufen"]["bauplan_dachflaeche_foto"]
pruef(R["ram_mb"] == 1500 and R["messart"] == "baum_pss", f"B RSS-Probe verdraengt PSS-Reihe nicht: {R['ram_mb']} {R['messart']}")

# C Vorziehen (vorziehen.block_budget = Entscheidung in _block_starten)
import vorziehen as VZ
BLOCK = [dict(stufe="bauplan_traufe_foto", k=0), dict(stufe="bauplan_dachflaeche_foto", k=0)]
def grund(reg_): return VZ.block_budget(BLOCK, 6800, 2500, [], dict(os.environ, RCPARK_STUFEN_BEDARF=reg_))[0]
reg_c = os.path.join(d, "reg_c.json")
R2 = json.load(open(reg)); R2["stufen"]["bauplan_traufe_foto"] = dict(ram_mb=959, vram_mb=0, messart="baum_pss", verlauf=[], belege=[]); json.dump(R2, open(reg_c, "w"))
reg_alt = os.path.join(d, "reg_alt.json")
R3 = json.load(open(reg_c)); R3["stufen"]["bauplan_dachflaeche_foto"]["ram_mb"] = 15795; json.dump(R3, open(reg_alt, "w"))
pruef(grund(reg_alt) == "Budget: RAM 15795+0 > 6800", f"C Gegenprobe RSS-Register blockiert wie im Lauf: {grund(reg_alt)}")
pruef(grund(reg_c) is None, f"C PSS-Register: Block traufe_foto -> dachflaeche_foto passt ins Budget 6800 ({grund(reg_c)})")

print(f"test_bedarf_pss: {'ALLES OK' if not F else str(len(F)) + ' ROT'}")
sys.exit(1 if F else 0)
