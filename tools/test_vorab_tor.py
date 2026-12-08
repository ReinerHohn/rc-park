#!/usr/bin/env python3
"""test_vorab_tor.py - tools/vorab_tor.py + Einbindung in tools/job_warten.sh (08.12.2026, Leerlauf-Untersuchung: Platz erst beim Start verweigert).
Attrappen: Temp-Ordner mit kurz_*-Laeufen, VORAB_FREI_GB statt echter Platzabfrage, job_start.sh-Attrappe (startet NIE einen echten Job). < 5 s."""
import os, sys, subprocess, shutil
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import pfade
F = 0
def pruef(ok, t):
    global F
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F += 1

tmp = pfade.temp_ordner("test_vorab_tor_")
kk = os.path.join(tmp, "kk"); sw = os.path.join(tmp, "stand"); nf = os.path.join(tmp, "nachtfragen.md"); ps = os.path.join(tmp, "ps.txt"); ref = os.path.join(tmp, "befunde.json")
laeufe = ["kurz_20261207_100000", "kurz_20261207_110000", "kurz_20261207_120000", "kurz_20261207_130000", "kurz_20261207_140000", "kurz_20261207_150000"]
for n in laeufe:
    os.makedirs(os.path.join(kk, "obj", n, "repo"))
    with open(os.path.join(kk, "obj", n, "x.bin"), "wb") as f_: f_.truncate(int(5.7 * 2 ** 30))      # duenn besetzt: du -sb zaehlt 5,7 GiB, Platte 0
st = os.path.join(sw, "obj", "stand_20261207_090000")
for x in ("repo", "daten", "aussen"):
    os.makedirs(os.path.join(st, x))
    with open(os.path.join(st, x, "f"), "wb") as f_: f_.truncate(int(1.9 * 2 ** 30))                 # Stand 5,7 GiB wie 08.12.
open(os.path.join(st, "stand.json"), "w").write("{}")
open(ps, "w").write("bash pod_kurzkette.sh --stufen_log /x/kurz_20261207_110000/kurzkette.log\n")
open(ref, "w").write('{"TOR1": {"beleg": "/x/kurz_20261207_120000/bild.jpg"}}')
E = dict(os.environ, VORAB_KK_WURZEL=kk, VORAB_STAND_WURZEL=sw, VORAB_NACHTFRAGEN=nf, VORAB_PS=ps, VORAB_REF=ref, VORAB_BUCHUNG=tmp)

def vt(*a, frei="100"):
    r = subprocess.run([sys.executable, "-I", os.path.join(T, "vorab_tor.py"), *a], capture_output=True, text=True, env=dict(E, VORAB_FREI_GB=frei), timeout=60)
    return r.returncode, r.stdout + r.stderr

rc, o = vt("pruefen", "--art", "kurzkette", "--ziel", "obj", "--name", "k1", "--notieren", frei="100")
pruef(rc == 0 and "VORAB frei" in o and not os.path.exists(nf), f"genug Platz: rc 0, keine Nachtfrage (rc {rc})")
rc, o = vt("pruefen", "--art", "kurzkette", "--ziel", "obj", "--name", "k2", "--notieren", "--bedarf_gb", "5.7", frei="15.9")
pruef(rc == 6 and "VORAB VERWEIGERT Platz" in o and "fehlen 4.8 GB" in o, f"Fall 08.12. 03:15 (frei 15.9 < 5.7 + 15): rc 6, Fehlbetrag genannt (rc {rc})")
txt = open(nf).read() if os.path.exists(nf) else ""
pruef("Platz fuer k2" in txt and "kurz_20261207_100000" in txt, "Nachtfrage geschrieben, nennt Kandidaten")
pruef("kurz_20261207_150000" not in txt.split("Kandidaten OHNE Bezug")[1].split("\n- ")[0] if "Kandidaten OHNE Bezug" in txt else False, "juengste Laeufe sind keine Kandidaten")
pruef("kurz_20261207_110000 (in laufendem Befehl)" in txt, "Lauf in laufendem Befehl (Pod --stufen_log) geschuetzt")
pruef("kurz_20261207_120000" in txt and "Beleg in befunde.json" in txt, "Lauf mit Beleg-Bezug getrennt gekennzeichnet")
rc2, o2 = vt("pruefen", "--art", "kurzkette", "--ziel", "obj", "--name", "k3", "--notieren", "--bedarf_gb", "5.7", frei="15.9")
pruef(rc2 == 6 and "schon notiert" in o2 and open(nf).read().count("<!-- frage:") == 1, "zweite Verweigerung am selben Tag: kein Doppel-Eintrag")
pruef(all(os.path.isdir(os.path.join(kk, "obj", n)) for n in laeufe), "nichts geloescht (nur lesen)")
pruef("rm -r" in txt and "Ja, loeschen" in txt and "Platz fuer 2 Kurzketten, Ziel 3" in txt, "Befehl fuer den Morgen (Vorrat: nur 2 freie Kandidaten = 2 Laeufe, ehrlich genannt) steht in der Datei, ausgefuehrt wird er nicht")
src = open(os.path.join(T, "vorab_tor.py")).read().split('"""', 2)[2].split("def _loeschbar")[0]
pruef("rmtree" not in src and "os.remove" not in src and "unlink" not in src and '"rm"' not in src, "Code loescht nirgends")
rc, o = vt("kandidaten", "--ziel", "obj")
pruef(rc == 0 and o.count("kurz_") == len(laeufe), "kandidaten listet alle Laeufe")
rc, o = vt("pruefen", "--art", "kurzkette", "--ziel", "obj", frei="100")
pruef(rc == 0 and "Bedarf Kurzkette" in o, "Bedarf aus dem juengsten Stand (repo+daten+aussen), wie kurzkette.py")

# Einbindung job_warten.sh: Kopie mit job_start-Attrappe (sicher: startet nie einen echten Job)
jw = os.path.join(tmp, "tools"); os.makedirs(jw)
shutil.copy(os.path.join(T, "job_warten.sh"), jw); shutil.copy(os.path.join(T, "vorab_tor.py"), jw)
mark = os.path.join(tmp, "job_start_gerufen")
open(os.path.join(jw, "job_start.sh"), "w").write(f"#!/bin/bash\necho gerufen > {mark}\necho 'rcpark-x gestartet'\n")
os.unlink(nf)
r = subprocess.run(["bash", os.path.join(jw, "job_warten.sh"), "kurz-t", os.path.join(tmp, "l.log"), "python3", "-I", "tools/kurzkette.py", "lauf", "--ziel", "obj"],
                   capture_output=True, text=True, env=dict(E, VORAB_FREI_GB="15.9", JOB_WARTEN_MAX_S="1", JOB_WARTEN_TAKT="1"), timeout=60)
pruef(r.returncode == 6 and "VORAB VERWEIGERT" in r.stdout and not os.path.exists(mark), f"job_warten: Kurzkette ohne Platz -> Exit 6, job_start NICHT gerufen (rc {r.returncode})")
pruef(os.path.exists(nf), "job_warten: Nachtfrage notiert")
r = subprocess.run(["bash", os.path.join(jw, "job_warten.sh"), "anders", os.path.join(tmp, "l2.log"), "echo", "hallo"],
                   capture_output=True, text=True, env=dict(E, VORAB_FREI_GB="1", JOB_WARTEN_MAX_S="1", JOB_WARTEN_TAKT="1"), timeout=60)
pruef(os.path.exists(mark) and "VORAB" not in r.stdout, "job_warten: andere Jobs unberuehrt (kein Vorab-Tor, job_start gerufen)")


# --- raeumen (08.12.2026): selbst loeschen ohne Bezug, nur Dummy unter pfade.temp_ordner ---
lg = os.path.join(tmp, "aufgeraeumt.log"); E["VORAB_LOG"] = lg
for n in laeufe:      # job_warten (oben) ruft jetzt selbst raeumen auf und hat den aeltesten Lauf geloescht -> Dummy wiederherstellen
    if not os.path.isdir(os.path.join(kk, "obj", n)): os.makedirs(os.path.join(kk, "obj", n, "repo")); open(os.path.join(kk, "obj", n, "x.bin"), "wb").truncate(int(5.7 * 2 ** 30))
def lauf(): return sorted(n for n in os.listdir(os.path.join(kk, "obj")) if n.startswith("kurz_"))
# Reihenfolge alt->neu: 100000 frei, 110000 laufender Befehl, 120000 Beleg, 130000 frei, 140000+150000 juengste 2; --behalten raeumen min. 3 -> auch 130000 geschuetzt
rc, o = vt("raeumen", "--art", "kurzkette", "--ziel", "obj", "--name", "r1", "--bedarf_gb", "5.7", frei="100")
pruef(rc == 0 and lauf() == sorted(laeufe) and not os.path.exists(lg), "raeumen: genug Platz -> nichts geloescht, kein Log")
rc, o = vt("raeumen", "--art", "kurzkette", "--ziel", "obj", "--name", "r2", "--bedarf_gb", "5.7", frei="15.9")
pruef(rc == 0 and "kurz_20261207_100000" not in lauf() and len(lauf()) == 5, f"raeumen: nur soweit noetig (fehlen 4.8 GB = ein 5,7-GB-Lauf), aeltester weg (rc {rc}) {o[-200:]}")
pruef(all(n in lauf() for n in laeufe[1:]), "raeumen: Lauf in laufendem Befehl, Beleg-Lauf, juengste 3 bleiben")
lt = open(lg).read() if os.path.exists(lg) else ""
pruef(lt.count("\n") == 1 and "kurz_20261207_100000" in lt and "5.70 GB" in lt and "Platz fuer Job r2" in lt, "raeumen: genau eine Logzeile (Zeit, Pfad, GB, Grund)")
rc, o = vt("raeumen", "--art", "kurzkette", "--ziel", "obj", "--name", "r3", "--bedarf_gb", "5.7", frei="0")
pruef(rc == 6 and "reicht NICHT" in o and all(n in lauf() for n in laeufe[1:]), f"raeumen: Kandidaten reichen nicht -> rc 6, Geschuetzte bleiben (rc {rc})")
rc, o = vt("raeumen", "--art", "allgemein", "--pfad", tmp, "--bedarf_gb", "5", frei="0")
pruef(rc == 2 and len(lauf()) == 5, "raeumen nur fuer Kurzketten")
# Pfadpruefung direkt
os.environ.update(VORAB_KK_WURZEL=kk, VORAB_PS=ps, VORAB_REF=ref, VORAB_LOG=lg)
import importlib; vtm = importlib.import_module("vorab_tor")
pruef(vtm._loeschbar(os.path.join(kk, "obj", "kurz_20261207_130000")) == "", "_loeschbar: gueltiger Pfad ok")
ausser = os.path.join(tmp, "ausserhalb"); os.makedirs(os.path.join(ausser, "obj", "kurz_20261207_080000", "repo"))
pruef(vtm._loeschbar(os.path.join(ausser, "obj", "kurz_20261207_080000")) != "", "_loeschbar: falsche Wurzel verweigert")
os.symlink(os.path.join(ausser, "obj", "kurz_20261207_080000"), os.path.join(kk, "obj", "kurz_20261207_090000"))
pruef(vtm._loeschbar(os.path.join(kk, "obj", "kurz_20261207_090000")) == "Symlink", "_loeschbar: Symlink-Lauf verweigert")
os.symlink(os.path.join(ausser, "obj"), os.path.join(kk, "objlink"))
pruef("Symlink" in vtm._loeschbar(os.path.join(kk, "objlink", "kurz_20261207_080000")), "_loeschbar: Symlink als Objektordner verweigert")
os.makedirs(os.path.join(kk, "obj", "kurz_falsch", "repo")); os.makedirs(os.path.join(kk, "obj", "kurz_20261207_070000"))
pruef(vtm._loeschbar(os.path.join(kk, "obj", "kurz_falsch")) != "" and vtm._loeschbar(os.path.join(kk, "obj", "kurz_20261207_070000")) != "", "_loeschbar: falsches Namensmuster / ohne repo verweigert")
rc, o = vt("raeumen", "--art", "kurzkette", "--ziel", "obj", "--name", "r4", "--bedarf_gb", "5.7", frei="0")
pruef(os.path.isdir(os.path.join(ausser, "obj", "kurz_20261207_080000")) and os.path.isdir(os.path.join(kk, "obj", "kurz_falsch")), "raeumen: Symlink-Ziel und falsch benannte Ordner unangetastet")
# job_warten: Exit 6 -> einmal raeumen, neu pruefen
for n in list(lauf()):
    if n not in laeufe: shutil.rmtree(os.path.join(kk, "obj", n)) if not os.path.islink(os.path.join(kk, "obj", n)) else os.unlink(os.path.join(kk, "obj", n))
for n in laeufe:
    if not os.path.isdir(os.path.join(kk, "obj", n)): os.makedirs(os.path.join(kk, "obj", n, "repo"))
if os.path.exists(mark): os.unlink(mark)
r = subprocess.run(["bash", os.path.join(jw, "job_warten.sh"), "kurz-r", os.path.join(tmp, "l3.log"), "python3", "-I", "tools/kurzkette.py", "lauf", "--ziel", "obj"],
                   capture_output=True, text=True, env=dict(E, VORAB_FREI_GB="15.9", JOB_WARTEN_MAX_S="1", JOB_WARTEN_TAKT="1"), timeout=60)
pruef("RAEUMEN" in r.stdout, f"job_warten: Exit 6 loest einmal raeumen aus ({r.stdout[-200:]!r})")
pruef(r.returncode == 6 and not os.path.exists(mark), f"job_warten: FREI_GB fest 15.9 -> nach raeumen weiter zu wenig Platz? rc {r.returncode}")

print(f"test_vorab_tor: {F} Fehler"); sys.exit(1 if F else 0)
