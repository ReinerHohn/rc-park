#!/usr/bin/env python3
"""test_ebenen_breite.py - Zonen des Ebenen-Bauplans nebeneinander (tools/ebenen_bauplan.py zonen_laufen/breite_aus_umgebung, Schalter RCPARK_EBENEN_BREITE).
Lauf 1129a: bauplan_ebenen 613 s, 7 Zonen nacheinander. Synthetisch, CPU, < 3 s:
  1 Standard (ohne Schalter) = Breite 1 = alter Weg: Zonen nacheinander in Reihenfolge
  2 Breite nach Buchung: k=3, RCPARK_GPU_MB 6500, RCPARK_RAM_MB 11000 -> 2 (RAM (11000-1500)//EBENEN_RAM_MB) + Warnzeile; ohne Buchung -> 1
  3 Dummy-Zonen (schreiben nur in ihr e + eigenen Ordner, teilen einen Kartenordner unter Sperre): Breite 3 gleiche e-Inhalte und Dateien (sha1) wie Breite 1, kuerzer
  4 Ausnahme einer Zone kommt an (wie vorher Abbruch)
  5 Quelltext-Beweis: Rumpf von zone(e) = Rumpf der alten for-Schleife (Commit 233971325 = Stand vor der Aenderung) bis auf n_ok und _stabil
Aufruf: ~/.venvs/rcpark/bin/python -I tools/test_ebenen_breite.py
"""
import os, sys, io, re, time, json, hashlib, threading, subprocess, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ebenen_bauplan as EB
from pfade import temp_ordner
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def main():
    pruef(EB.breite_aus_umgebung(7, {}) == 1, "1 ohne Schalter Breite 1 (alter Weg)")
    o = io.StringIO()
    with contextlib.redirect_stdout(o): b = EB.breite_aus_umgebung(7, {"RCPARK_EBENEN_BREITE": "3", "RCPARK_GPU_MB": "6500", "RCPARK_RAM_MB": "11000"})
    pruef(b == min(3, (11000 - 1500) // EB.EBENEN_RAM_MB, 6500 // EB.EBENEN_VRAM_MB) and "WARNUNG EBENEN-BREITE" in o.getvalue(), f"2a Breite nach Buchung {b} + Warnzeile")
    with contextlib.redirect_stdout(io.StringIO()): b0 = EB.breite_aus_umgebung(7, {"RCPARK_EBENEN_BREITE": "3"})
    pruef(b0 == 1, "2b ohne Buchung (RCPARK_GPU_MB/RAM_MB fehlen) -> 1")
    d = temp_ordner("test_ebenen_breite_"); SD = os.path.join(d, "stabil"); os.makedirs(SD); sperre = threading.Lock()
    def lauf(breite, tag):
        E = [dict(id=f"f{i:02d}", dauer=0.15 + 0.05 * (i % 3)) for i in range(6)]; aus = os.path.join(d, tag)
        def zone(e):
            ed = os.path.join(aus, e["id"]); os.makedirs(ed, exist_ok=True)
            with sperre:
                k = os.path.join(SD, f"karte_{int(e['id'][1:]) % 3}.png")
                if not os.path.exists(k): open(k, "w").write("karte")
            time.sleep(e["dauer"]); open(os.path.join(ed, "sweep.npz"), "w").write(e["id"] * 50); e["punkte"] = len(e["id"]) * 7
        t = time.time(); EB.zonen_laufen(E, zone, breite); dt = time.time() - t
        h = {e["id"]: hashlib.sha1(open(os.path.join(aus, e["id"], "sweep.npz"), "rb").read()).hexdigest() for e in E}
        return E, h, dt
    E1, h1, t1 = lauf(1, "seriell"); E3, h3, t3 = lauf(3, "breit")
    pruef(E1 == E3 and [e["id"] for e in E3] == [f"f{i:02d}" for i in range(6)], "3a gleiche Zoneneintraege, gleiche Reihenfolge")
    pruef(h1 == h3, "3b gleiche Dateien je Zone (sha1)")
    pruef(t3 < 0.7 * t1, f"3c Breite 3 kuerzer ({t3:.2f} s statt {t1:.2f} s)")
    def kaputt(e):
        if e["id"] == "f02": raise RuntimeError("Zone kaputt")
    try: EB.zonen_laufen([dict(id=f"f{i:02d}") for i in range(4)], kaputt, 2); pruef(False, "4 Ausnahme einer Zone kommt an")
    except RuntimeError: pruef(True, "4 Ausnahme einer Zone kommt an")
    neu = open(os.path.join(HIER, "ebenen_bauplan.py")).read()
    try: alt = subprocess.run(["git", "show", "233971325:tools/ebenen_bauplan.py"], cwd=HIER, capture_output=True, text=True).stdout
    except Exception: alt = ""
    def rumpf(s, kopf):
        i = s.find(kopf)
        if i < 0: return None
        z = s[i:].split("\n")[1:]; out = []
        for l in z:
            if l.startswith("        ") or not l.strip(): out.append(l)
            else: break
        return [l for l in out if l.strip()]
    ra = rumpf(alt, "    for e in E:\n"); rn = rumpf(neu, "    def zone(e):")
    # 10.12.2026 M2: Sweep-Aufruf ueber ebenen_bauplan.sweep_starten (im Prozess bei breite 1, sonst Unterprozess; Argumente unveraendert, test_skript_im_prozess)
    sweep_ = lambda l: (l.replace('subprocess.run([PY, "-I", os.path.join(HIER, "kanten_tiefe_sweep_flaeche.py"), kw_,', 'sweep_starten([kw_,')
                        .replace('                                   "--nbdist"', '                                  "--nbdist"').replace('], capture_output=True, text=True)', '], BREITE)'))
    norm = lambda L: [sweep_(l.replace("n_ok += 1; ", "").replace('subprocess.run([PY, "-I", os.path.join(HIER, "stabil_alle.py"), kp, BILDER, SD], capture_output=True, text=True)', "_stabil(kp)")) for l in L]
    pruef(ra is not None and rn is not None and norm(ra) == rn, f"5 Rumpf zone(e) = alte Schleife bis auf n_ok/_stabil ({len(rn or [])} Zeilen)")
    print(f"{F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
