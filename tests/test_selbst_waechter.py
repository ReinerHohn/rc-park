#!/usr/bin/env python3
"""Tests Selbstverbesserung 30.11.2026: agenten_waechter, bericht_waechter, befund_status (Schnelltest-Zeile)."""
import os, sys, json, tempfile, importlib.util, datetime as dt

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lade(name, pfad):
    s = importlib.util.spec_from_file_location(name, os.path.join(R, pfad))
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


aw = lade("aw", ".claude/hooks/agenten_waechter.py")
bw = lade("bw", ".claude/hooks/bericht_waechter.py")
bs = lade("bs", "tools/befund_status.py")
fehler = 0


def pruef(bed, text):
    global fehler
    print(("    ok " if bed else "    FEHLER ") + text)
    fehler += 0 if bed else 1


T = tempfile.mkdtemp(prefix="test_selbst_")
verd = os.path.join(T, "verdeckt_abnahme_x.md")
open(verd, "w").write("# Liste\n- Wasserspeier unterhalb Dachtraufe fehlen komplett Nordseite Mittelachse\n")
# Seit 09.12. verlangt der Waechter 'Planschritt: <ID>' (planschritt_gruende); GUT nutzt die erlaubte AUSNAHME-Form (Datum + Zitat),
# damit der Test nicht von der echten Plan-Datei (/media/oem/rcdaten, 24-h-Frist) abhaengt.
GUT = ("Quelle: Abweichungsfinder Befund AB3\nBAUWEISE vorher: 19/125\nBericht: Skill geladen: v3-rezept\n"
       "Planschritt: AUSNAHME Testauftrag, Nutzer 09.12.2026 \"Skill oder Workflow, der verhindert, dass du in Einzelfixes verzettelt\"\n"
       "Baue die Kante.")
pruef(aw.pruefe_auftrag({"prompt": GUT}, {}, verd) == [], "guter Auftrag geht durch")
pruef(len(aw.pruefe_auftrag({"prompt": GUT}, {"a": {}, "b": {}, "c": {}, "d": {}}, verd)) == 1, "fuenfter lokaler Bau-Agent wird verweigert")
drei = {"a": {}, "b": {}, "c": {}, "d": {}}
pruef(aw.pruefe_auftrag({"prompt": GUT + "\nORT: pod"}, drei, verd) == [], "Pod-Agent neben 3 lokalen erlaubt (Nutzer 07.12. lokal/remote getrennt)")
pruef(len(aw.pruefe_auftrag({"prompt": GUT + "\nORT: pod"}, dict(drei, p1={"ort": "pod"}, p2={"ort": "pod"}), verd)) == 1, "dritter Pod-Agent verweigert")
pruef(aw.pruefe_auftrag({"prompt": GUT}, {"a": {}, "b": {}, "c": {}, "p1": {"ort": "pod"}, "p2": {"ort": "pod"}}, verd) == [], "Pod-Agenten belegen keinen lokalen Platz")
pruef(len(aw.pruefe_auftrag({"prompt": GUT + "\nauch ort: pod irgendwo im Satz"}, drei, verd)) == 1, "ORT: pod nur als eigene Zeile")
pruef(aw.pruefe_auftrag({"prompt": "x", "subagent_type": "Explore"}, {"a": {}, "b": {}}, verd) == [], "Explore ausgenommen")
g = aw.pruefe_auftrag({"prompt": GUT.replace("Abweichungsfinder Befund AB3", "Nutzer-Hinweis")}, {}, verd)
pruef(any("verdeckte" in x for x in g), "Quelle Nutzer verweigert")
pruef(any("Quelle" in x for x in aw.pruefe_auftrag({"prompt": GUT.split("\n", 1)[1]}, {}, verd)), "fehlende Quelle verweigert")
pruef(any("BAUWEISE" in x for x in aw.pruefe_auftrag({"prompt": GUT.replace("BAUWEISE vorher: 19/125", "")}, {}, verd)),
      "fehlende BAUWEISE verweigert")
pruef(any("Skill" in x for x in aw.pruefe_auftrag({"prompt": GUT.replace("Skill geladen", "")}, {}, verd)), "fehlendes Skill geladen")
leck = GUT + "\nAn der Nordseite fehlen die Wasserspeier unterhalb der Dachtraufe in der Mittelachse."
pruef(any("verdeckten" in x for x in aw.pruefe_auftrag({"prompt": leck}, {}, verd)), "Leck der verdeckten Liste verweigert")
pruef(aw.pruefe_auftrag({"prompt": GUT + "\nDachtraufe Nordseite pruefen."}, {}, verd) == [], "einzelne Woerter sind kein Leck")

aw.STAND = os.path.join(T, "stand.json")
import time
aw.stand_schreiben({"zzkeinprozess1": {"typ": "g", "start": time.time(), "gestoppt": time.time()},
                    "zzlaeuft2": {"typ": "g", "start": time.time()}})
pruef(list(aw.stand_lesen()) == ["zzlaeuft2"], "gestoppter Agent ohne Worktree-Prozess zaehlt nicht mehr, laufender schon")
# 07.12. Haenger: (a) per TaskStop beendeter Agent ohne SubagentStop, Ausgabe seit 30 min still -> zaehlt nicht
#                 (b) gestoppter Agent, dessen einziger Prozess ein Job (job_start.sh) ist -> zaehlt nicht
import subprocess
aw.AGENT_AUSGABE = os.path.join(T, "{id}.output")
for i, alter in (("zzstill3", 1800), ("zzaktiv4", 60)):
    open(os.path.join(T, i + ".output"), "w").close(); os.utime(os.path.join(T, i + ".output"), (time.time() - alter,) * 2)
job = subprocess.Popen(["bash", "-c", "sleep 30", "job_start.sh", "/x/agent-zzjob5"])
time.sleep(0.3)
aw.stand_schreiben({"zzstill3": {"typ": "g", "start": time.time()}, "zzaktiv4": {"typ": "g", "start": time.time()},
                    "zzjob5": {"typ": "g", "start": time.time(), "gestoppt": time.time()}})
warter = subprocess.Popen(["bash", "-c", "until false; do sleep 1; done; : /x/agent-zzwarter6"])
rechner = subprocess.Popen(["bash", "-c", "while :; do :; done; : /x/agent-zzrechner7"])
time.sleep(0.3)
wz = (aw.worktree_prozesse("zzwarter6"), aw.worktree_prozesse("zzrechner7"))
warter.kill(); rechner.kill()
pruef(wz[0] == 0 and wz[1] >= 1, f"reiner until/sleep-Warter zaehlt nicht, rechnender Prozess schon ({wz})")
gez = sorted(aw.stand_lesen())
job.kill()
pruef(gez == ["zzaktiv4"], f"stiller Agent und gestoppter Agent mit nur Job zaehlen nicht, aktiver schon ({gez})")
pruef(bw.verstoss("Die Galerie ist jetzt deutlich besser.") is not None, "Fortschritt ohne BAUWEISE blockiert")
pruef(bw.verstoss("Galerie deutlich besser, BAUWEISE 19/125 -> 23/125.") is None, "mit BAUWEISE ok")
pruef(bw.verstoss("Die Zweige sind noch nicht übernommen.") is None, "verneinter Satz ok")
pruef(bw.verstoss("Kernel-Modul ok, Last 43.") is None, "Statusmeldung ok")

os.environ["RCPARK_BEFUNDE"] = os.path.join(T, "b.json")
alt = (dt.datetime.now().astimezone() - dt.timedelta(hours=30)).isoformat(timespec="minutes")
bs.speichern({"frist_h": 24, "befunde": [{"id": "B1", "quelle": "tor", "text": "t", "erstellt": alt, "status": "in_arbeit", "beleg": "x"}]})
pruef(bs.main(["--pruefen"]) == 1, "in_arbeit ueber 24 h = ROT")
pruef(bs.main(["setzen", "B1", "--status", "gebaut"]) == 2, "gebaut ohne Beleg verweigert")
pruef(bs.main(["setzen", "B1", "--status", "widerlegt", "--beleg", "foto.jpg"]) == 0 and bs.main(["--pruefen"]) == 0,
      "widerlegt mit Beleg = gruen")
pruef(bs.main(["neu", "--quelle", "nutzer", "--text", "x"]) == 2, "Quelle Nutzer in Statusdatei verweigert")
del os.environ["RCPARK_BEFUNDE"]
pruef(bs.fehler_der_datei(bs.laden()) == [], "echte tools/befunde_status.json fehlerfrei")
import shutil; shutil.rmtree(T)
print("FEHLER" if fehler else "alle ok", fehler)
sys.exit(1 if fehler else 0)
