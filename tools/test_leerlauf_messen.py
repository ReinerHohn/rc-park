#!/usr/bin/env python3
"""test_leerlauf_messen.py - tools/leerlauf_messen.py mit synthetischer Messung (kuehlung_live-Format) und Journal-Attrappe (08.12.2026).
Nachgestellt: Nacht 07./08.12. - Kurzkette endet ROT 00:57 -> Luecke; Kurzkette verweigert sofort (rc 2) in der Luecke; Pod-Job zaehlt nicht als lokale Arbeit. < 3 s."""
import os, sys, json, subprocess, datetime as dt
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import pfade
F = 0
def pruef(ok, t):
    global F
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F += 1

tmp = pfade.temp_ordner("test_leerlauf_")
mess = os.path.join(tmp, "mess.jsonl"); jour = os.path.join(tmp, "journal.txt"); nf = os.path.join(tmp, "nachtfragen.md")
def ts(h, m, tag=8): return dt.datetime(2026, 12, tag, h, m).timestamp()
def iso(h, m, tag=8): return dt.datetime(2026, 12, tag, h, m).astimezone().isoformat(timespec="seconds")
# Messung 00:00-01:58, 3-s-Takt: arbeitet bis 00:57, leer bis 01:45, arbeitet bis 01:50, dann 8 min leer
with open(mess, "w") as f:
    t = ts(0, 0)
    while t < ts(1, 58):
        voll = t < ts(0, 57) or ts(1, 45) <= t < ts(1, 50)
        f.write(json.dumps(dict(t=t, kerne=20.0 if voll else 0.5, gpu_w=30.0 if voll else 4.7)) + "\n"); t += 3
J = [f"{iso(0, 20)} host systemd[1]: Started rcpark-kurz-a.service - x",
     f"{iso(0, 20)} host systemd[1]: Started rcpark-kurz-a-gpuwache.service - x",
     f"{iso(0, 57)} host systemd[1]: rcpark-kurz-a.service: Main process exited, code=exited, status=5/NOTINSTALLED",
     f"{iso(0, 57)} host systemd[1]: rcpark-kurz-a.service: Consumed 1h CPU time.",
     f"{iso(1, 0)} host systemd[1]: Started rcpark-podkk-lauf1.service - x",
     f"{iso(1, 27)} host systemd[1]: Started rcpark-kurz-b.service - x",
     f"{iso(1, 27)} host systemd[1]: rcpark-kurz-b.service: Main process exited, code=exited, status=2/INVALIDARGUMENT",
     f"{iso(1, 27)} host systemd[1]: rcpark-kurz-b.service: Consumed 10s CPU time.",
     f"{iso(1, 45)} host systemd[1]: Started rcpark-kurz-c.service - x",
     f"{iso(1, 50)} host systemd[1]: rcpark-kurz-c.service: Consumed 5min CPU time.",
     f"{iso(1, 50)} host systemd[1]: Started rcpark-kuehlung-live.service - x"]
open(jour, "w").write("\n".join(J) + "\n")
open(nf, "w").write("# Nachtfragen\n\n## 08.12. 01:28 Platz fuer kurz-b (/x)\n<!-- frage:platz:/x:2026-12-08 -->\n- Anlass\n")
E = dict(os.environ, LEERLAUF_MESS=mess, LEERLAUF_JOURNAL=jour, LEERLAUF_NACHTFRAGEN=nf, LEERLAUF_OHNE_PROBE="1")

def lm(*a, jetzt=None):
    e = dict(E); e["LEERLAUF_JETZT"] = str(jetzt) if jetzt else ""
    r = subprocess.run([sys.executable, "-I", os.path.join(T, "leerlauf_messen.py"), *a], capture_output=True, text=True, env=e, timeout=60)
    return r.returncode, r.stdout + r.stderr

rc, o = lm("luecken", "--von", "2026-12-08 00:00", "--bis", "2026-12-08 02:00")
z = [l for l in o.splitlines() if l.startswith("LUECKE")]
pruef(rc == 0 and len(z) == 1 and "00:57 - 01:45 48 min" in z[0], f"eine Luecke 00:57-01:45 (48 min) gefunden, die 8-min-Restluecke ab 01:50 nicht (--min 10) ({z})")
pruef(z and "[d] kurz-a endete 00:57 ROT (rc 5)" in z[0], "Grund d: Kurzkette endete ROT ohne Folgeschritt")
pruef(z and "[b] kurz-b 01:27 sofort verweigert" in z[0], "Grund b: Start-Verweigerung (rc 2) in der Luecke")
pruef(z and "[c] Nachtfrage 01:28" in z[0], "Grund c: Nachtfrage aus nachtfragen.md")
pruef(z and "nur Pod-Job lief: podkk-lauf1" in z[0] and "kuehlung" not in o, "Pod-Job = lokal leer, Dauerdienst kuehlung-live zaehlt nie")
pruef("LEERLAUF GESAMT 48 min" in o, "Summe der Luecken")
rc, o = lm("luecken", "--von", "2026-12-08 00:00", "--bis", "2026-12-08 02:00", "--min", "5")
pruef(o.count("LUECKE") == 2, "mit --min 5 auch die Restluecke ab 01:50")
rc, o = lm("zeile", jetzt=ts(1, 30))
pruef(rc == 1 and o.startswith("Leerlauf seit 00:57: 33 min") and "[d]" in o, f"zeile: 'Leerlauf seit 00:57: 33 min' + Grund, rc 1 ({o.strip()[:90]})")
rc, o = lm("zeile", jetzt=ts(0, 30))
pruef(rc == 0 and o.startswith("Rechner arbeitet"), "zeile: arbeitet -> rc 0")
rc, o = lm("zeile", jetzt=ts(5, 0))
pruef(rc == 1 and "nur Job-Zeiten" in o and "Leerlauf seit 01:50" in o, f"zeile ohne frische Messung: aus Job-Zeiten (letzter lokaler Job 01:50) ({o.strip()[:80]})")
e = dict(E, LEERLAUF_MESS=os.path.join(tmp, "fehlt.jsonl"))
r = subprocess.run([sys.executable, "-I", os.path.join(T, "leerlauf_messen.py"), "luecken", "--von", "2026-12-08 00:00", "--bis", "2026-12-08 02:00"], capture_output=True, text=True, env=e)
pruef(r.returncode == 2 and "keine Messdaten" in r.stdout, "ohne Messung: laut rc 2, nie still 'kein Leerlauf'")
print(f"test_leerlauf_messen: {F} Fehler"); sys.exit(1 if F else 0)
