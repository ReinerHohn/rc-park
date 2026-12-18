#!/usr/bin/env python3
"""test_cache_umgebung.py - Stufen-/Bau-Cache-Schluessel darf nicht vom Jobnamen abhaengen (05.12.2026, LZ1: 'STUFEN-CACHE <stufe>: rechnen (anderer Befehl/Umgebung)' bei
70 von 133 Stufen in JEDEM Lauf, Treffer 0 in auto12050327/-0603/-1152). Ursache (gemessen: Schluessel mit altem Job-Pfad bitgleich reproduziert): systemd setzt
MEMORY_PRESSURE_WATCH=/sys/fs/cgroup/.../rcpark-<JOBNAME>.service/memory.pressure; die Variable war nicht in UMGEBUNG_FLUECHTIG -> jeder Lauf ein neuer Schluessel.
Prueft: gleicher Befehl + Umgebung nur mit anderem MEMORY_PRESSURE_WATCH/_WRITE -> gleicher Schluessel (bau_cache und stufen_spur_cache); echte Variable (RCPARK_X) aendert ihn
weiterhin. rc 0 = gruen."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bau_cache as BC, stufen_spur_cache as SC
F = []
def pruef(ok, was):
    print(("ok   " if ok else "ROT  ") + was)
    if not ok: F.append(was)
cmd = ["/x/python", "-I", "tools/neben_details.py", "modelle/o/objekt.json", "--daten", "/d"]
basis = {"HOME": "/home/oem", "LANG": "de_DE.UTF-8", "RCPARK_STOERMASKE_ROH": "/r"}
a = dict(basis, MEMORY_PRESSURE_WATCH="/sys/fs/cgroup/user.slice/app.slice/rcpark-kette-auto12051152.service/memory.pressure", MEMORY_PRESSURE_WRITE="c29t")
b = dict(basis, MEMORY_PRESSURE_WATCH="/sys/fs/cgroup/user.slice/app.slice/rcpark-kette-auto12051417.service/memory.pressure", MEMORY_PRESSURE_WRITE="eHl6")
pruef(SC.schluessel(cmd, a) == SC.schluessel(cmd, b) == SC.schluessel(cmd, basis), "stufen_spur_cache.schluessel: Jobname im MEMORY_PRESSURE_WATCH aendert den Schluessel nicht")
pruef(BC.schluessel("gen", a) == BC.schluessel("gen", b) == BC.schluessel("gen", basis), "bau_cache.schluessel: dito")
# 07.12.2026: main1207b -> main1207c 0 Treffer: gesamtkette setzt RCPARK_VRAM_PROFIL=.../vram_profil_<RCPARK_JOB>.jsonl, Notausstieg-Text RCPARK_KURZKETTE_NOTAUS
# je Lauf anders. Klasse: jeder Wert, der den Jobnamen enthaelt, und Freitext-Begruendungen duerfen den Schluessel nicht aendern.
c = dict(basis, RCPARK_JOB="kette-x-main1207b", RCPARK_VRAM_PROFIL="/t/vram_profil_kette-x-main1207b.jsonl", RCPARK_KURZKETTE_NOTAUS="Grund A", RCPARK_NEU_MIT_JOB="/t/kette-x-main1207b/y")
d = dict(basis, RCPARK_JOB="kette-x-main1207c", RCPARK_VRAM_PROFIL="/t/vram_profil_kette-x-main1207c.jsonl", RCPARK_KURZKETTE_NOTAUS="Grund B", RCPARK_NEU_MIT_JOB="/t/kette-x-main1207c/y")
pruef(SC.schluessel(cmd, c) == SC.schluessel(cmd, d) == SC.schluessel(cmd, basis), "stufen_spur_cache.schluessel: Jobname in beliebiger Variable (VRAM_PROFIL) + Notausstieg-Text aendern den Schluessel nicht")
pruef(BC.schluessel("gen", c) == BC.schluessel("gen", d) == BC.schluessel("gen", basis), "bau_cache.schluessel: dito")
pruef(SC.schluessel(cmd, dict(basis, RCPARK_X="1")) != SC.schluessel(cmd, basis), "echte Variable (RCPARK_X) aendert den Schluessel weiterhin")
pruef(SC.schluessel(cmd + ["--neu"], basis) != SC.schluessel(cmd, basis), "anderer Befehl aendert den Schluessel weiterhin")
# 18.12.2026: Kurzkette setzt RCPARK_BAUWEISE_VERGLEICH=<Laufordner>/bauweise_stand.json je Lauf neu (kurz_JJJJMMTT_HHMMSS) -> Schluessel je Lauf anders, 0 Treffer in kurz-int1218mb.
# Inhalt der Datei steckt ueber die gelesene Eingabe im Eintrag; der Laufordnername darf den Schluessel nicht aendern.
e1 = dict(basis, RCPARK_BAUWEISE_VERGLEICH="/m/rc-park_kurzkette/schwabentor-1122/kurz_20261217_164222/bauweise_stand.json")
e2 = dict(basis, RCPARK_BAUWEISE_VERGLEICH="/m/rc-park_kurzkette/schwabentor-1122/kurz_20261218_143429/bauweise_stand.json")
e3 = dict(basis, RCPARK_BAUWEISE_VERGLEICH="/m/rc-park_kurzkette/schwabentor-1122/kurz_20261218_143429/anderer_name.json")
pruef(SC.schluessel(cmd, e1) == SC.schluessel(cmd, e2), "stufen_spur_cache.schluessel: Laufordner kurz_<Zeit> in RCPARK_BAUWEISE_VERGLEICH aendert den Schluessel nicht")
pruef(SC.schluessel(cmd, e2) != SC.schluessel(cmd, e3), "anderer Dateiname im Laufordner aendert den Schluessel weiterhin")
print("ALLES GRUEN" if not F else f"{len(F)} ROT"); sys.exit(1 if F else 0)
