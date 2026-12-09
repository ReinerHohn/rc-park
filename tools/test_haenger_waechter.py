#!/usr/bin/env python3
"""test_haenger_waechter.py - tools/haenger_waechter.py synthetisch (07.12.2026): Bewertung je Warter (tot/zyklus/haenger/berechtigt),
einmal je Warte-Episode melden, tote Eintraege verfallen, gpu_buchung.belegen traegt sich ein und meldet (vorher: 6 h nur Logzeile).
Eigene Temp-Pfade (RCPARK_WARTEN_DIR, RCPARK_BEFUNDE); echte Buchungs-/Befunddateien bleiben unberuehrt. rc 0 = gruen."""
import os, sys, json, time, re, tempfile, shutil, subprocess, importlib, inspect
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
SB = __import__("pfade").temp_ordner("haenger_wt_")
os.environ.update(RCPARK_WARTEN_DIR=os.path.join(SB, "warten"), RCPARK_BEFUNDE=os.path.join(SB, "befunde.json"), JOB_HAENGER_S="1", HW_MEMAVAILABLE_MB="12000", JOB_NVSMI="echo 500")
import haenger_waechter as HW
HW.DATEN = SB
F = 0
def ok(b, t):
    global F
    print(("  ok     " if b else "  FEHLER ") + t); F += (not b)
def befunde():
    try: return json.load(open(os.environ["RCPARK_BEFUNDE"]))["befunde"]
    except Exception: return []
tot = subprocess.Popen(["true"]); tot.wait()                      # garantiert tote PID
J = time.time(); ich = os.getpid(); nie = lambda n: False; immer = lambda n: True
E = lambda **k: dict(dict(name="job", art="ram", pid=ich, seit=J - 1000, ram_mb=2000, gpu_mb=0, grund="RAM-Buchung (fremd 9000)", eltern=""), **k)
# viele Varianten in einem Test: je Art (ram/gpu/warteschlange/gpu_phase/gpu_slot) frei vs. knapp
for art, g in (("ram", 0), ("gpu", 2000), ("warteschlange", 0), ("gpu_phase", 2500), ("gpu_slot", 1500)):
    ok(HW.bewerten(E(art=art, gpu_mb=g), J, 12000, 500, 900, nie)[0] == "haenger", f"{art}: wartet 1000 s, RAM/GPU frei -> haenger")
    ok(HW.bewerten(E(art=art, gpu_mb=g, ram_mb=13000), J, 12000, 500, 900, nie)[0] == "berechtigt", f"{art}: RAM real knapp -> berechtigt")
    if g: ok(HW.bewerten(E(art=art, gpu_mb=g), J, 12000, 6000, 900, nie)[0] == "berechtigt", f"{art}: VRAM real knapp -> berechtigt")
ok(HW.bewerten(E(), J, None, None, 900, nie)[0] == "berechtigt", "Messung fehlt -> nicht 'frei' (kein Fehlalarm)")
ok(HW.bewerten(E(seit=J - 10), J, 12000, 500, 900, nie)[0] == "kurz", "unter Schwelle -> kurz")
ok(HW.bewerten(E(pid=tot.pid), J, 12000, 500, 900, nie)[0] == "tot", "tote PID -> tot")
ok(HW.bewerten(E(eltern="kette-a", grund="RAM-Buchung ... (kette-a 11000 fremd 9000)", seit=J - 5), J, 0, 9000, 900, immer)[0] == "zyklus", "Eltern im Wartegrund + aktiv -> ZYKLUS sofort")
ok(HW.bewerten(E(eltern="kette-a", grund="RAM-Buchung ... (kette-ab 11000)", seit=J - 5), J, 0, 9000, 900, immer)[0] == "kurz", "Gegenprobe: aehnlicher Name kette-ab ist nicht der Eltern-Job")
ok(HW.bewerten(E(eltern="kette-a", grund="(kette-a 11000)", seit=J - 5), J, 0, 9000, 900, nie)[0] == "kurz", "Gegenprobe: Eltern nicht mehr aktiv -> kein Zyklus")
# einmal je Episode melden, neue Episode neu
z, _ = HW.warte("kk1", "ram", J - 1000, 2000, 0, "RAM-Buchung (fremd 9000)", pid=ich, eltern="")
z2, _ = HW.warte("kk1", "ram", J - 1000, 2000, 0, "RAM-Buchung (fremd 9000)", pid=ich, eltern="")
ok(z == z2 == "haenger" and len(befunde()) == 1 and befunde()[0]["quelle"] == "werkzeug", "Haenger -> genau 1 Befund (quelle werkzeug) je Episode")
HW.warte("kk1", "ram", J - 2000, 2000, 0, "RAM-Buchung (fremd 9000)", pid=ich, eltern="")
ok(len(befunde()) == 2, "neue Warte-Episode -> neuer Befund")
ok(os.path.exists(os.path.join(SB, "haenger_warnungen.log")), "Zeile in haenger_warnungen.log")
HW.fertig("kk1", "ram"); ok(not os.listdir(os.environ["RCPARK_WARTEN_DIR"]), "fertig -> Eintrag weg")
# pruefen: tote verfallen, lebende bleiben
HW._schreiben(HW._datei("tot", "ram"), E(name="tot", pid=tot.pid)); HW._schreiben(HW._datei("lebt", "gpu"), E(name="lebt", art="gpu", seit=J))
R = HW.pruefen(); n = sorted(os.listdir(os.environ["RCPARK_WARTEN_DIR"]))
ok(n == ["lebt.gpu.json"] and [z for z, _ in R].count("tot") == 1, "pruefen: toter Warter verfaellt, lebender bleibt")
# gpu_buchung.belegen: wartet -> traegt sich ein und meldet; Platz -> Eintrag weg
os.environ.update(RCPARK_JOB="kette-x", RCPARK_GPU_MB="2500")
import gpu_buchung as GB; importlib.reload(GB)
GB.BUCH = os.path.join(SB, ".gpu_buchung"); open(GB.BUCH, "w").write(f"fremd 6500 {int(J)}\n")
GB._aktiv = lambda n: True; GB._gemessen = lambda: 300; schlaf = []
def sl(s):
    schlaf.append(s); open(GB.BUCH, "w").write("") if len(schlaf) >= 3 else None
GB.time.sleep = sl; HW.HAENGER_S = 0; os.environ["JOB_HAENGER_S"] = "0"
HW_alt = GB.HW.gpu_belegt_mb; GB.HW.gpu_belegt_mb = lambda: 300
vor = len(befunde()); GB.belegen(warte_s=3600); GB.HW.gpu_belegt_mb = HW_alt
ok(len(befunde()) == vor + 1 and "kette-x" in befunde()[-1]["text"], "gpu_buchung.belegen: wartet trotz freier GPU -> Befund")
ok(not os.path.exists(HW._datei("kette-x", "gpu_phase")), "gpu_buchung.belegen: nach Platz Eintrag weg")
ok("kette-x 2500" in open(GB.BUCH).read(), "gpu_buchung.belegen: danach gebucht")
# Quelltext-Beweis: keine Job-/Objektnamen in der Bewertung
src = re.sub(r"#.*", "", inspect.getsource(HW.bewerten))
ok(not re.search(r"kurz-|kette-|podkk|schwab|martinstor|kuehlung", src), "bewerten ohne Einzelfall-Literale")
shutil.rmtree(SB, ignore_errors=True)
print(f"test_haenger_waechter: {F} Fehler"); sys.exit(1 if F else 0)
