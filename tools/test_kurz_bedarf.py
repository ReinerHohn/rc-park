#!/usr/bin/env python3
"""test_kurz_bedarf.py - KURZE STUFEN bekommen einen GEMESSENEN Bedarf (10.12.2026, Plan M2 'Beschleunigung', Kurzlauf kurz_20261210_004631).
Befund: 9 Stufen (0-11 s) standen als 'Bedarf ungemessen' im Vorziehen-Plan; Grund: bedarf_fortschreiben braucht >= 2 Auslastungsproben (Takt ~10 s).
Folge: nie vorziehbar UND fliessband.vor_stufe liess den Hauptfaden vor ihnen auf jede vorgezogene Stufe warten (grundkoerper 61 s, gewaende_vorderseite 34+161 s).
Fix: gesamtkette._warten_rusage (os.wait4 -> ru_maxrss je Stufe, Bericht-Feld ram_max_prozess_mb) + stufen_parallel.kurz_bedarf (RAM = ru_maxrss bzw. hoehere Probe,
VRAM 0 NUR wenn die Datei-Spur der Stufe kein GPU-Geraet zeigt).
ROT am alten Stand: Teil 1 (kurze CPU-Stufen bleiben ungemessen), Teil 3 (_warten_rusage fehlt). Synthetisch, < 5 s, keine GPU.
Aufruf: python3 -I tools/test_kurz_bedarf.py  -> rc 0 = alle ok, 1 = FEHLT-Zeilen."""
import json, os, re, subprocess, sys, inspect

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import stufen_parallel as SP
import kette_grenze as KG
FEHLER = []


def pruef(bed, text):
    print(("ok    " if bed else "FEHLT ") + text, flush=True)
    if not bed: FEHLER.append(text)


def lauf_bauen(d, stufen):
    """stufen = [(name, start, sekunden, ram_max|None, proben[(dt, ram, vram)])] -> bericht, auslastung."""
    S = [dict(stufe="LAUF_START", ok=True)]; P = []
    for n, t0, sek, rm, pr in stufen:
        e = dict(stufe=n, rc=0, ok=True, start=t0, sekunden=sek)
        if rm is not None: e["ram_max_prozess_mb"] = rm
        S.append(e)
        for dt, r, v in pr: P.append(dict(t=t0 + dt, ram_kette_mb=r, vram_kette_mb=v, kinder_n=1))
    b = os.path.join(d, "gesamtkette_bericht.json"); json.dump(dict(schritte=S), open(b, "w"))
    a = os.path.join(d, "auslastung.jsonl"); open(a, "w").write("".join(json.dumps(p) + "\n" for p in P))
    return b, a


def spur_schreiben(d, eintraege, geraete=True):
    """geraete=True: Eintraege wie datei_spur ab 10.12.2026 (Feld 'geraete' = geoeffnete GPU-Geraete, /dev/nvidia* aus 'eingaben' hierher);
    geraete=False: altes Format (datei_spur.AUSSEN filtert /dev/ -> GPU-Nutzung NICHT sichtbar)."""
    p = os.path.join(d, "stufen_spur.jsonl")
    def e_(n, e):
        g = [x for x in e if x.startswith("/dev/nvidia")]
        q = dict(stufe=n, eingaben=[x for x in e if x not in g] if geraete else [x for x in e if not x.startswith("/dev/")], nur_stat=[], ausgaben=[])
        if geraete: q["geraete"] = g
        return q
    open(p, "w").write("".join(json.dumps(e_(n, e)) + "\n" for n, e in eintraege))
    return p


import pfade
d = pfade.temp_ordner("test_kurz_bedarf_")
if True:
    # ---- Teil 1: viele Varianten in EINEM Lauf
    t = 1_000_000.0
    b, a = lauf_bauen(d, [
        ("kurz_cpu", t, 1, 300, []),                                        # 0 Proben, keine GPU in der Spur -> (300, 0)
        ("kurz_cpu_probe", t + 10, 3, 250, [(1, 800, 0)]),                 # 1 Probe mit hoeherem Baumwert -> 800
        ("kurz_gpu", t + 20, 2, 400, []),                                  # Spur zeigt /dev/nvidia0 -> ungemessen (Gegenprobe)
        ("kurz_ohne_spur", t + 30, 1, 100, []),                            # keine Spur -> ungemessen
        ("kurz_alt", t + 40, 1, None, []),                                 # alter Bericht ohne ram_max -> ungemessen
        ("lang", t + 50, 40, 999, [(5, 1200, 300), (15, 1300, 310), (25, 1250, 305)]),   # normaler Weg, unveraendert (ru_maxrss zaehlt hier nicht)
    ])
    sp = spur_schreiben(d, [("kurz_cpu", ["/media/x/a.json", "/usr/lib/libc.so"]), ("kurz_cpu_probe", ["/media/x/b.json"]),
                            ("kurz_gpu", ["/dev/nvidiactl", "/media/x/c.json"]), ("lang", ["/media/x/d.json"])])
    reg = os.path.join(d, "reg.json")
    try: z, n = SP.bedarf_fortschreiben(b, a, register=reg, lauf="t1", env={}, spur=sp)
    except TypeError:                                                       # alter Stand ohne spur= -> sichtbar rot statt Absturz
        pruef(False, "bedarf_fortschreiben kennt spur= nicht (alter Stand)"); z, n = SP.bedarf_fortschreiben(b, a, register=reg, lauf="t1", env={})
    R = json.load(open(reg))["stufen"]
    pruef(R.get("kurz_cpu", {}).get("ram_mb") == 300 and R["kurz_cpu"].get("vram_mb") == 0, f"kurze CPU-Stufe (0 Proben) -> RAM 300 aus ru_maxrss, VRAM 0 aus Spur: {R.get('kurz_cpu')}")
    pruef(R.get("kurz_cpu_probe", {}).get("ram_mb") == 800, f"kurze Stufe mit 1 Probe: hoeherer Baumwert 800 schlaegt ru_maxrss 250: {R.get('kurz_cpu_probe', {}).get('ram_mb')}")
    pruef("kurz_gpu" not in R and any("kurz_gpu" in x and "GPU" in x for x in z), "kurze Stufe MIT GPU in der Spur bleibt ungemessen, Grund im Log (Gegenprobe)")
    pruef("kurz_ohne_spur" not in R and any("kurz_ohne_spur" in x and "Spur" in x for x in z), "kurze Stufe ohne Spur bleibt ungemessen (GPU unbelegt)")
    pruef("kurz_alt" not in R and any("kurz_alt" in x and "ram_max_prozess_mb" in x for x in z), "alter Bericht ohne ram_max_prozess_mb bleibt ungemessen, Grund sichtbar")
    pruef(R.get("lang", {}).get("ram_mb") == 1300 and R["lang"].get("vram_mb") == 310, f"lange Stufe: Baumproben wie bisher (1300/310), ru_maxrss 999 aendert nichts: {R.get('lang', {}).get('ram_mb')}/{R.get('lang', {}).get('vram_mb')}")
    pruef(SP.bedarf("kurz_cpu", env={"RCPARK_STUFEN_BEDARF": reg}) == (300, 0), "bedarf() liefert den neuen Wert (Planer/Vorziehen/vor_stufe lesen ihn)")
    # nichts gefunden: Lauf ohne kurze Stufen -> Register unveraendert sichtbar
    d2 = os.path.join(d, "leer"); os.makedirs(d2)
    b2, a2 = lauf_bauen(d2, [("lang", t, 40, None, [(5, 1000, 0), (15, 1000, 0)])])
    try: z2, n2 = SP.bedarf_fortschreiben(b2, a2, register=os.path.join(d2, "r.json"), lauf="t2", env={}, spur=os.path.join(d2, "fehlt.jsonl"))
    except TypeError: z2, n2 = SP.bedarf_fortschreiben(b2, a2, register=os.path.join(d2, "r.json"), lauf="t2", env={})
    pruef(n2 == 1 and z2[0].startswith("BEDARF-REGISTER fortgeschrieben"), f"ohne kurze Stufen: nur die lange, Kopfzeile sichtbar ({z2[0][:60]})")

    # ---- Teil 1b (10.12.2026 M2 Laufzeit, Befund: gpu_stufen_aus_spur auf der ECHTEN Spur 0 von 134 Stufen GPU, obwohl 23 Stufen allein > 100 MiB
    # VRAM zeigten - datei_spur.AUSSEN filtert /dev/, gesamtkette filtert /usr/ - die alte Regel "kein /dev/nvidia in der Spur = VRAM 0" war BLIND):
    # Spur im ALTEN Format (ohne Feld 'geraete') darf nie VRAM 0 belegen, auch nicht fuer eine Stufe, die wirklich die GPU nutzt.
    d3 = os.path.join(d, "altformat"); os.makedirs(d3)
    b3, a3 = lauf_bauen(d3, [("kurz_gpu_alt", t, 2, 400, []), ("kurz_cpu_alt", t + 10, 1, 300, []),
                             ("lang_alt", t + 20, 40, 999, [(5, 1200, 300), (15, 1300, 310)])])      # Proben vorhanden (sonst bricht fortschreiben frueh ab)
    sp3 = spur_schreiben(d3, [("kurz_gpu_alt", ["/dev/nvidiactl", "/dev/nvidia0", "/media/x/c.json"]), ("kurz_cpu_alt", ["/media/x/a.json"]),
                              ("lang_alt", ["/media/x/d.json"])], geraete=False)
    reg3 = os.path.join(d3, "reg.json")
    try: z3, _ = SP.bedarf_fortschreiben(b3, a3, register=reg3, lauf="t3", env={}, spur=sp3)
    except TypeError: z3, _ = SP.bedarf_fortschreiben(b3, a3, register=reg3, lauf="t3", env={})
    R3 = (json.load(open(reg3)).get("stufen") or {}) if os.path.exists(reg3) else {}
    pruef("kurz_gpu_alt" not in R3, f"altes Spurformat (/dev gefiltert): GPU-Stufe bekommt KEIN VRAM 0 ({R3.get('kurz_gpu_alt')})")
    pruef("kurz_cpu_alt" not in R3 and any("kurz_cpu_alt" in x and "unbelegt" in x for x in z3),
          f"altes Spurformat: auch die CPU-Stufe bleibt ungemessen (GPU-Nutzung unbelegt), Grund sichtbar ({[x for x in z3 if 'kurz_cpu_alt' in x][:1]})")
    G3 = SP.gpu_stufen_aus_spur(sp3)
    pruef(G3.get("kurz_cpu_alt") is None and G3.get("kurz_gpu_alt") is None, f"gpu_stufen_aus_spur: altes Format -> None (unbelegt), nie False: {G3}")
    G1 = SP.gpu_stufen_aus_spur(sp)
    pruef(G1.get("kurz_cpu") is False and G1.get("kurz_gpu") is True, f"gpu_stufen_aus_spur: neues Format mit 'geraete' -> False/True belegt: {G1}")
    # datei_spur: GPU-Geraete aus einer rohen strace-Spur (gleiche Zeilenform wie strace -f -y -e trace=%file)
    import datei_spur as DS
    roh = ['101 openat(AT_FDCWD</w>, "/dev/nvidiactl", O_RDWR|O_CLOEXEC) = 3</dev/nvidiactl>\n',
           '101 openat(AT_FDCWD</w>, "/dev/nvidia0", O_RDWR|O_CLOEXEC) = 4</dev/nvidia0>\n',
           '101 openat(AT_FDCWD</w>, "/dev/null", O_RDONLY) = 5</dev/null>\n',
           '101 openat(AT_FDCWD</w>, "/media/x/e.json", O_RDONLY|O_CLOEXEC) = 6</media/x/e.json>\n']
    Zg = DS.zusammenfassen(DS.ereignisse(roh)); Zc = DS.zusammenfassen(DS.ereignisse(roh[2:]))
    pruef(Zg.get("geraete") == ["/dev/nvidia0", "/dev/nvidiactl"] and Zc.get("geraete") == [] and "/dev/nvidiactl" not in Zg.get("eingaben", []),
          f"datei_spur.zusammenfassen: Feld 'geraete' (GPU {Zg.get('geraete')}, CPU {Zc.get('geraete')}), /dev bleibt aus den Eingaben")
    pruef(all(isinstance(v, list) for v in Zg.values()), "zusammenfassen: alle Felder Listen (gesamtkette filtert je Feld per Listen-Comprehension)")
    # echte Spur des vollen Laufs (falls vorhanden): keine einzige Stufe darf dort als 'GPU-frei belegt' gelten (altes Format)
    ECHT = "/media/oem/scan/rc-park_daten/schwabentor-1122/stufen_spur.jsonl"
    if os.path.exists(ECHT):
        GE = SP.gpu_stufen_aus_spur(ECHT); falsch = sorted(k for k, v in GE.items() if v is False)
        pruef(not falsch, f"echte Spur 07.12. ({len(GE)} Stufen): 0 Stufen faelschlich GPU-frei (alt: {len(falsch)}, z. B. {falsch[:3]})")

    # ---- Teil 2: KG.stufen reicht das Feld durch
    St, _ = KG.stufen(b, 1)
    pruef([s.get("ram_max_prozess_mb") for s in St][:2] == [300, 250], "kette_grenze.stufen reicht ram_max_prozess_mb durch")

# ---- Teil 3: gesamtkette._warten_rusage (echter Prozess): gleicher rc, RAM-Spitze gemessen; Signal; schon eingesammelt
try:
    import gesamtkette as GK
    W = GK._warten_rusage
except Exception as x:
    W = None; pruef(False, f"gesamtkette._warten_rusage fehlt ({type(x).__name__})")
if W:
    p = subprocess.Popen([sys.executable, "-I", "-c", "import sys; b = bytearray(150 * 2**20); b[::4096] = b'x' * len(b[::4096]); sys.exit(3)"])
    m = W(p)
    pruef(p.returncode == 3 and m is not None and m >= 150, f"rc 3 bleibt rc 3, RAM-Spitze {m} MiB >= 150")
    p = subprocess.Popen([sys.executable, "-I", "-c", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"])
    m = W(p); pruef(p.returncode == -9 and m is not None, f"Signal 9 -> rc -9 wie p.wait() ({p.returncode})")
    p = subprocess.Popen([sys.executable, "-I", "-c", "pass"]); p.wait()
    m = W(p); pruef(p.returncode == 0 and m is None, "schon eingesammelt (Zeitlimit-Faden) -> rc bleibt, Messung None statt Fehler")
    q = subprocess.run([sys.executable, "-I", "-c", "print('a'); print('b')"], capture_output=True, text=True)
    p = subprocess.Popen([sys.executable, "-I", "-c", "print('a'); print('b')"], stdout=subprocess.PIPE, text=True)
    out = "".join(p.stdout); W(p)
    pruef(out == q.stdout and p.returncode == q.returncode, "stdout + rc bytegleich zu subprocess.run (Nullbeweis Ablauf)")

# ---- Teil 4: Quelltext - keine Stufennamen im Fix
for f in [getattr(SP, n_, None) for n_ in ("kurz_bedarf", "gpu_stufen_aus_spur")]:
    if f is None: pruef(False, "kurz_bedarf/gpu_stufen_aus_spur fehlt"); continue
    k = re.sub(r'""".*?"""', "", inspect.getsource(f), flags=re.S)
    pruef(not re.search(r"bauplan_|grundkoerper|gewaende|turm_|hand_vergleich|bauweise", k), f"{f.__name__}: keine Stufennamen im Code")

print(f"{'FEHLER ' + str(len(FEHLER)) if FEHLER else 'alle ok'}")
sys.exit(1 if FEHLER else 0)
