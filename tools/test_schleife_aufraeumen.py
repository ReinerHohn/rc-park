#!/usr/bin/env python3
"""test_schleife_aufraeumen.py - Auto-Schleife 1205b (05.12.2026) stand 08:40 still, zwei Fehlerklassen. Attrappen, < 10 s, Standardbibliothek + git.
A  Die Schleife blockierte sich selbst: ihre Worktrees (auto_<lauf>_<i>, auto-int-*) blieben liegen -> Schnelltest rot "Worktrees: 43 vorhanden, 13 gemergt+sauber".
   Pruefung: nach merge_versuch werden die eigenen Worktrees entfernt - nur sauber (status --porcelain leer), ohne --force, nie ausserhalb WT_WURZEL,
   Zweige bleiben, abgelehnte Zweige mit Grund in zweige_entschieden.json; AUFRAEUMEN=False -> nur 'wuerde entfernen'.
B  Der eingefrorene Stand wurde vom Folgelauf geoeffnet (KET83: <daten>/foto_suche/fs_*.jpg als 'fest' gehalten, Folgelauf schrieb sie neu).
   B1 Stand bleibt nach simuliertem Folgelauf geschlossen (Laufausgaben werden kopiert); Gegenprobe: echtes Foto geaendert -> offen (nicht gelockert).
   B2 Kurzkette VERWEIGERT wegen offenem Stand -> Schleife friert EINMAL neu ein und versucht erneut (statt 'wartet auf Nutzer').
Aufruf: python3 -I tools/test_schleife_aufraeumen.py -> rc 0 alles ok, 1 Fehler."""
import os, sys, json, time, shutil, tempfile, subprocess
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
F = []
def pruef(ok, t):
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F.append(t)

td = tempfile.mkdtemp(prefix="test_schleife_aufr_", dir="/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else None)
os.environ["AUTO_SCHLEIFE_AUS"] = os.path.join(td, "aus"); WT = os.path.join(td, "wt"); os.makedirs(WT); os.environ["AUTO_SCHLEIFE_WT"] = WT
import auto_schleife as A
import stand_huelle as SH
import bauteil_schleife as BS
PROT = []
P = lambda z: PROT.append(z)

def git(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True)

# ---------------------------------------------------------------- A
R = os.path.join(td, "repo"); os.makedirs(os.path.join(R, ".claude"))
git("init", "-q", "-b", "main", cwd=R); git("config", "user.email", "t@t", cwd=R); git("config", "user.name", "t", cwd=R)
open(os.path.join(R, ".claude", "zweige_entschieden.json"), "w").write("{}\n"); open(os.path.join(R, "a.txt"), "w").write("a")
git("add", "-A", cwd=R); git("commit", "-q", "-m", "init", cwd=R)
A.R0 = R; A.WT_WURZEL = WT; A.ZWEIGE_ENTSCHIEDEN = os.path.join(R, ".claude", "zweige_entschieden.json")
befehle = []; sh0 = A.sh
def sh_spion(cmd, *a, **k):
    befehle.append(list(cmd)); return sh0(cmd, *a, **k)
A.sh = sh_spion
wa, wi, wd = os.path.join(WT, "auto_x_0"), os.path.join(WT, "auto-int-auto-x-0"), os.path.join(WT, "auto_x_1")
for w, b in ((wa, "auto-x-0"), (wi, "auto-int-auto-x-0"), (wd, "auto-x-1")): git("worktree", "add", "-q", "-b", b, w, "main", cwd=R)
open(os.path.join(wd, "neu.txt"), "w").write("uncommittet")
try:
    A.AUFRAEUMEN = False
    A.aufraeumen_nach_merge("auto-x-0", False, ["Kurzkette: ROT"], [wa, wi], P, R)
    pruef(os.path.isdir(wa) and os.path.isdir(wi) and any("wuerde entfernen" in z and wa in z for z in PROT), "A AUFRAEUMEN=False: nichts entfernt, Logzeile 'wuerde entfernen'")
    A.AUFRAEUMEN = True; PROT.clear()
    A.aufraeumen_nach_merge("auto-x-0", False, ["Kurzkette: KURZKETTE ROT"], [wa, wi], P, R)
    A.aufraeumen_nach_merge("auto-x-1", True, [], [wd], P, R)
    pruef(not os.path.exists(wa) and not os.path.exists(wi), "A abgelehnter Zweig: Agent- und Integrations-Worktree (sauber) entfernt")
    pruef(os.path.isdir(wd) and os.path.exists(os.path.join(wd, "neu.txt")) and any("bleibt" in z and wd in z for z in PROT), "A unsauberer Worktree bleibt (Logzeile), Datei unangetastet")
    pruef(all(git("rev-parse", "--verify", "-q", "refs/heads/" + b, cwd=R).returncode == 0 for b in ("auto-x-0", "auto-int-auto-x-0", "auto-x-1")), "A Zweige bleiben erhalten")
    ze = json.load(open(A.ZWEIGE_ENTSCHIEDEN))
    pruef("auto-x-0" in ze and "KURZKETTE ROT" in ze["auto-x-0"] and "auto-x-1" not in ze, "A abgelehnter Zweig mit Grund in zweige_entschieden.json, gemergter nicht")
    pruef("zweige_entschieden" in git("log", "-1", "--format=%s", cwd=R).stdout and not git("status", "--porcelain", "a.txt", cwd=R).stdout, "A zweige_entschieden.json committet (nur diese Datei)")
    wr = [c for c in befehle if c[:3] == ["git", "worktree", "remove"]]
    pruef(wr and not any(x in ("--force", "-f") for c in befehle for x in c), f"A git worktree remove ohne --force ({len(wr)} Aufrufe)")
    PROT.clear(); r = A.worktree_entfernen("/home/oem/irgendwo/auto_x_9", P, R)
    pruef(r == "nicht unter WT_WURZEL", "A nie ausserhalb WT_WURZEL / unter /home")
    rufer = A.merge_phase.__code__.co_names
    pruef("aufraeumen_nach_merge" in rufer, "A merge_phase ruft aufraeumen_nach_merge (gemergt UND abgelehnt; seit 05.12. Ueberlappung, vorher merge_versuch)")
except AttributeError as e: pruef(False, f"A Aufraeumen fehlt in auto_schleife: {e}")
finally: A.sh = sh0

# ---------------------------------------------------------------- B1
D = os.path.join(td, "live", "obj"); fs = os.path.join(D, "foto_suche", "fs_ab12.jpg"); os.makedirs(os.path.dirname(fs))
FO = os.path.join(td, "fotos_orig"); os.makedirs(FO); foto = os.path.join(FO, "IMG_1.jpg"); open(foto, "wb").write(b"\xff\xd8orig")
t_alt = time.time() - 3600; os.utime(foto, (t_alt, t_alt))
t_start = time.time() - 60
open(fs, "wb").write(b"\xff\xd8" + b"a" * 50)                    # im Lauf geschrieben
fs2 = os.path.join(td, "anderswo", "ausgabe", "x.jpg"); os.makedirs(os.path.dirname(fs2)); open(fs2, "wb").write(b"\xff\xd8b")   # ausserhalb D, im Lauf geschrieben
S = os.path.join(td, "stand"); os.makedirs(os.path.join(S, "daten"))
json.dump(dict(fenster=[fs, fs2], foto=foto), open(os.path.join(S, "daten", "fenster_auto.json"), "w"))
try:
    zh, of = BS.huelle_schliessen(S, "obj", D, os.path.join(td, "Z"), os.path.join(td, "x.stl"), os.path.join(td, "g.py"), os.path.join(td, "r"),
                                  nur_bis=time.time() + 5, lauf_start=t_start)
    j = json.load(open(os.path.join(S, "daten", "fenster_auto.json")))
    pruef(not of and j["fenster"][0] == SH.aussen_ziel(S, fs) and j["fenster"][1] == SH.aussen_ziel(S, fs2) and j["foto"] == foto,
          f"B1 einfrieren: Laufausgaben (im Datenordner / im Lauf geschrieben) KOPIERT, Originalfoto fest ({j})")
    time.sleep(0.02); open(fs, "wb").write(b"\xff\xd8" + b"b" * 50); open(fs2, "wb").write(b"\xff\xd8c")   # FOLGELAUF: gleicher Name, gleiche Groesse
    Av, u = SH.aussenverweise(S, None, BS.VERKNUEPFT_IM_STAND)
    pruef(not SH.offen(Av, u), f"B1 Stand bleibt nach simuliertem Folgelauf geschlossen ({SH.zeilen(Av, u)[0][:90]})")
    open(foto, "ab").write(b"x"); Av, u = SH.aussenverweise(S, None, BS.VERKNUEPFT_IM_STAND)
    pruef(bool(SH.offen(Av, u)), "B1 Gegenprobe (Pruefung NICHT gelockert): Originalfoto geaendert -> offen")
except TypeError as e: pruef(False, f"B1 Laufausgaben-Praedikat fehlt (alter Code): {e}")

# ---------------------------------------------------------------- B2
aufrufe = []
def job_attrappe(name, cmd, ram, gpu=0, cwd=None, deckel=0):
    aufrufe.append((name, cmd))
    if "einfrieren" in cmd: return 0, "EINGEFROREN: /x/stand_neu (Lauf ...)"
    n_kk = sum(1 for _, c in aufrufe if "tools/kurzkette.py" in c)
    if n_kk == 1: return 2, "KURZKETTE VERWEIGERT: Stand /x/stand_alt nicht geschlossen: STAND NICHT GESCHLOSSEN: 12 Aussenverweise"
    return 0, "KURZKETTE GRUEN: Commit abc, 3.0 min, Bauweise 60/67 -> 60/67"
job0, sh0 = A.job, A.sh; A.job = job_attrappe; A.sh = lambda *a, **k: (1, "Attrappe: nicht gestartet")
try:
    PROT.clear(); A.naechster_lauf("obj", 0, P)
    ein = [c for _, c in aufrufe if "einfrieren" in c]
    pruef(len(ein) == 1 and "obj" in ein[0], f"B2 Kurzkette VERWEIGERT (Stand offen) -> genau einmal neu eingefroren ({len(ein)})")
    pruef(sum(1 for _, c in aufrufe if "tools/kurzkette.py" in c) == 2 and not any("wartet auf Nutzer: Kurzkette" in z for z in PROT),
          "B2 danach Kurzkette erneut, GRUEN -> kein 'wartet auf Nutzer'")
    aufrufe.clear()
    A.job = lambda name, cmd, *a, **k: (aufrufe.append((name, cmd)), (0, "EINGEFROREN") if "einfrieren" in cmd else (2, "KURZKETTE VERWEIGERT: Stand /x nicht geschlossen: 1"))[1]
    PROT.clear(); A.naechster_lauf("obj", 1, P)
    pruef(sum(1 for _, c in aufrufe if "einfrieren" in c) == 1 and any("wartet auf Nutzer" in z for z in PROT), "B2 bleibt offen -> nur EIN Versuch, dann wartet auf Nutzer (keine Endlosschleife)")
    aufrufe.clear(); A.job = lambda name, cmd, *a, **k: (aufrufe.append((name, cmd)), (5, "KURZKETTE ROT: Bauweise 60/67 -> 59/67"))[1]
    PROT.clear(); A.naechster_lauf("obj", 2, P)
    pruef(not any("einfrieren" in c for _, c in aufrufe), "B2 Kurzkette ROT (kein Stand-Problem) -> kein Neu-Einfrieren")
except AttributeError as e: pruef(False, f"B2 fehlt: {e}")
finally: A.job, A.sh = job0, sh0

shutil.rmtree(td, ignore_errors=True)
print(f"test_schleife_aufraeumen: {'ALLES OK' if not F else str(len(F)) + ' FEHLER'}")
sys.exit(1 if F else 0)
