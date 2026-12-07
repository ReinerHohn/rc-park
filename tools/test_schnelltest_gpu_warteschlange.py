#!/usr/bin/env python3
"""test_schnelltest_gpu_warteschlange.py - GPU-Pruefungen des Schnelltests laufen in einer EIGENEN Warteschlange neben den CPU-Arbeitern.

Aufruf: python3 -I tools/test_schnelltest_gpu_warteschlange.py      (synthetisch, ~5 s, keine GPU-Last, kein echter Test laeuft)
Anlass (Befund KET93, 05.12.2026, schnelltest-int-gpu-1205.log): "6 Arbeiter, 468 Pruefungen, davon 91 GPU nacheinander", GPU 0 % in dieser Phase,
Wache "rechnet auf 27 CPU-Kernen ohne GPU": GPU-Pruefungen belegten einen der CPU-Plaetze und warteten, bis die langsamen CPU-Pruefungen
Platz machten -> am Ende lief die GPU-Reihe allein.
Prueft an einer Kopie von tools/schnelltest.sh, deren Pruefbereich durch Attrappen ersetzt ist (sleep + Zeitstempel in Dateien):
  1. die erste GPU-Pruefung startet, waehrend CPU-Pruefungen laufen (Zeitfenster ueberlappen), obwohl alle CPU-Plaetze belegt sind;
  2. GPU-Pruefungen laufen untereinander nie gleichzeitig (1 GPU-Arbeiter);
  3. Ausgabe (ok/FEHLER/UEBERSPRUNGEN-Zeilen in Originalreihenfolge), Fehler-/Uebersprungen-Zahl und rc == serieller Lauf (SCHNELLTEST_JOBS=1).
rc 0 = alles gruen, 1 = mindestens ein FEHLER.
"""
import os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner

HIER = os.path.dirname(os.path.abspath(__file__))
fehler = 0


def pruefe(bed, text):
    global fehler
    print(("    ok     " if bed else "    FEHLER ") + text)
    fehler += 0 if bed else 1


def attrappe(name, dauer, gpu, z, ergebnis="ok"):
    """Eine Pruefzeile im Stil des Schnelltests; Start/Ende als Zeitstempel in z/<name>. GPU-Kennung wie echte Tests: '--gpu' in der Zeile."""
    kenn = "echo --gpu" if gpu else "echo cpu"
    melde = {"ok": f'ok "{name}" || rot "{name}"', "rot": f'rot "{name}" || rot "{name}"',
             "ueb": f'ueb "{name}" || rot "{name}"'}[ergebnis]
    return (f'k=$(echo "a $EPOCHREALTIME" > {z}/{name}; sleep {dauer}; echo "e $EPOCHREALTIME" >> {z}/{name}; {kenn}); '
            f'[ $? = 0 ] && {melde}')


def baue(wurzel, zeilen):
    quelle = open(os.path.join(HIER, "schnelltest.sh"), encoding="utf-8").read()
    a, e = "#>>> PRUEFUNGEN\n", "#<<< PRUEFUNGEN\n"
    i, j = quelle.index("\n" + a) + 1, quelle.index("\n" + e) + 1      # die Marker-Zeilen selbst (nicht die im Kommentar oben)
    kopf = "".join(z for z in quelle[:i].splitlines(True) if not z.startswith("k=$("))    # echte Pruefzeilen im Kopf (Zeilen 27-32) weglassen
    neu = kopf + a + "\n".join(zeilen) + "\n" + quelle[j:]
    os.makedirs(os.path.join(wurzel, "tools"), exist_ok=True)
    open(os.path.join(wurzel, "tools", "schnelltest.sh"), "w", encoding="utf-8").write(neu)
    return os.path.join(wurzel, "tools", "schnelltest.sh")


def lauf(skript, jobs, wurzel):
    env = dict(os.environ, SCHNELLTEST_JOBS=str(jobs), XDG_CACHE_HOME=os.path.join(wurzel, "cache"), TMPDIR=wurzel,
               RCPARK_SCHNELLTEST_NICE="15", SCHNELLTEST_GPU_N=os.environ.get("SCHNELLTEST_GPU_N", "1"),
               SCHNELLTEST_VRAM_FREI_MB=os.environ.get("SCHNELLTEST_VRAM_FREI_MB", "0"))
    env.pop("SCHNELLTEST_PLAN", None)
    r = subprocess.run(["bash", skript], cwd=wurzel, env=env, capture_output=True, text=True, timeout=120)
    zeilen = [z for z in r.stdout.splitlines() if re.match(r"  (ok |FEHLER|UEBERSPRUNGEN)", z)]
    return r, zeilen


def fenster(z, name):
    a = e = None
    for zl in open(os.path.join(z, name)).read().split("\n"):
        if zl.startswith("a "): a = float(zl[2:].replace(",", "."))
        if zl.startswith("e "): e = float(zl[2:].replace(",", "."))
    return a, e


def main():
    w = temp_ordner("test_st_gpu_")
    z = os.path.join(w, "zeit"); os.makedirs(z)
    # 2 CPU-Plaetze, beide mit langen CPU-Pruefungen belegt; dahinter 3 GPU-Pruefungen + kurze CPU-Pruefungen mit rot/ueb
    pr = [attrappe("cpu_lang1", 1.6, False, z), attrappe("cpu_lang2", 1.6, False, z),
          attrappe("gpu1", 0.4, True, z), attrappe("gpu2", 0.4, True, z, "rot"), attrappe("gpu3", 0.4, True, z, "ueb"),
          attrappe("cpu_kurz1", 0.2, False, z, "rot"), attrappe("cpu_kurz2", 0.2, False, z, "ueb"), attrappe("cpu_kurz3", 0.2, False, z)]
    skript = baue(w, pr)
    plan = subprocess.run(["bash", skript], cwd=w, capture_output=True, text=True, timeout=60,
                          env=dict(os.environ, SCHNELLTEST_JOBS="2", SCHNELLTEST_PLAN="1", XDG_CACHE_HOME=os.path.join(w, "cache"), TMPDIR=w))
    ngpu = len(re.findall(r"PLAN \d+ job gpu=1", plan.stdout))
    pruefe(ngpu == 3, f"Attrappen: 3 Pruefungen als GPU erkannt (erkannt: {ngpu})")

    r_par, z_par = lauf(skript, 2, w)
    fen = {n: fenster(z, n) for n in ("cpu_lang1", "cpu_lang2", "gpu1", "gpu2", "gpu3")}
    cpu_ende = min(fen["cpu_lang1"][1], fen["cpu_lang2"][1])
    g1a = fen["gpu1"][0]
    pruefe(g1a < cpu_ende, f"GPU-Warteschlange laeuft NEBEN vollen CPU-Plaetzen: gpu1 startet {g1a - fen['cpu_lang1'][0]:+.2f} s, "
                           f"erste lange CPU-Pruefung endet {cpu_ende - fen['cpu_lang1'][0]:+.2f} s")
    g = sorted(fen[n] for n in ("gpu1", "gpu2", "gpu3"))
    pruefe(all(g[i][1] <= g[i + 1][0] + 1e-3 for i in range(2)), "GPU-Pruefungen untereinander nacheinander (1 GPU-Arbeiter)")
    m = re.search(r"\(parallel: .*\)", r_par.stdout)
    pruefe(bool(m) and "GPU-Warteschlange" in m.group(0), f"Kopfzeile nennt die GPU-Warteschlange: {m.group(0)[:150] if m else 'fehlt'}")

    r_ser, z_ser = lauf(skript, 1, w)
    pruefe(z_par == z_ser, "Ergebniszeilen parallel == seriell (Reihenfolge + Inhalt)" + ("" if z_par == z_ser else f": {z_par} vs {z_ser}"))
    pruefe(r_par.returncode == r_ser.returncode == 2, f"rc = Fehlerzahl 2 (parallel {r_par.returncode}, seriell {r_ser.returncode})")
    zus = lambda r: re.sub(r", \d+ s$", "", next((x for x in r.stdout.splitlines() if x.startswith("SCHNELLTEST:")), ""))
    pruefe(zus(r_par) == zus(r_ser) == "SCHNELLTEST: 2 Fehler, 2 uebersprungen",
           f"Zusammenfassung gleich: '{zus(r_par)}' / '{zus(r_ser)}'")
    print("FEHLER" if fehler else "alle ok", f"({fehler} Fehler)")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
