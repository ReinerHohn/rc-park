#!/usr/bin/env python3
"""test_schnelltest_gpu_flex.py - FLEXIBLE Pruefungen: CPU-erzwungene Tests mit GPU-faehigem Code laufen auf der GPU, wenn diese frei ist.

Aufruf: python3 -I tools/test_schnelltest_gpu_flex.py      (synthetisch, ~10 s, keine GPU-Last, kein echter Test laeuft)
Anlass (Nutzer 07.12.2026): "Doch die Tests umzustellen lohnt sich, wenn die GPU gerade nichts macht, dann kann man es doch parallel zur CPU
machen, egal ob es schneller als die CPU". Gemessen vorher: 48 Zeilen mit CUDA_VISIBLE_DEVICES= (1849 s), GPU-Warteschlange 938 s, CPU 4673 s.
Fest umstellen wuerde die (serielle) GPU-Warteschlange zum Engpass machen; deshalb Klasse g=2: der GPU-Arbeiter holt sie sich nur, wenn keine
reine GPU-Pruefung bereitsteht, sonst laufen sie unveraendert auf CPU-Arbeitern.
Prueft an einer Kopie von tools/schnelltest.sh mit Attrappen (sleep + Zeitstempel + Wert von CUDA_VISIBLE_DEVICES):
  1. Plan: CPU-erzwungene Zeile mit GPU-Code = gpu=2; mit "nur_cpu" = gpu=0; reine GPU-Zeile = gpu=1.
  2. Volle CPU-Plaetze + freie GPU: eine flexible Pruefung startet sofort auf der GPU (CUDA_VISIBLE_DEVICES nicht gesetzt), neben den CPU-Pruefungen.
  3. Auf CPU-Arbeitern behaelt eine flexible Pruefung die CPU-Erzwingung; "nur_cpu" laeuft nie auf der GPU.
  4. Nie zwei Pruefungen gleichzeitig auf der GPU (reine GPU + flexible auf GPU ueberlappen nicht); reine GPU-Pruefung hat Vorrang.
  5. Ergebniszeilen, Zusammenfassung und rc parallel == seriell.
rc 0 = alles gruen, 1 = mindestens ein FEHLER.
"""
import os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
from test_schnelltest_gpu_warteschlange import baue, lauf

fehler = 0


def pruefe(bed, text):
    global fehler
    print(("    ok     " if bed else "    FEHLER ") + text)
    fehler += 0 if bed else 1


def attrappe(name, dauer, art, z, ergebnis="ok"):
    """art: cpu | gpu (reine GPU-Zeile) | flex (CPU erzwungen, Code GPU-faehig) | nurcpu (wie flex, aber Marke nur_cpu)."""
    kenn = "echo cpu" if art == "cpu" else "echo --gpu"
    vor = "CUDA_VISIBLE_DEVICES= " if art in ("flex", "nurcpu") else ""
    marke = " # nur_cpu" if art == "nurcpu" else ""
    melde = {"ok": f'ok "{name}" || rot "{name}"', "rot": f'rot "{name}" || rot "{name}"'}[ergebnis]
    return (f"k=$({vor}bash -c 'echo \"a $EPOCHREALTIME ${{CUDA_VISIBLE_DEVICES-unset}}\" > {z}/{name}; sleep {dauer}; "
            f"echo \"e $EPOCHREALTIME\" >> {z}/{name}; {kenn}'); [ $? = 0 ] && {melde}{marke}")


def fenster(z, name):
    a = e = cvd = None
    for zl in open(os.path.join(z, name)).read().split("\n"):
        if zl.startswith("a "):
            _, t, cvd = zl.split(" ", 2); a = float(t.replace(",", "."))
        if zl.startswith("e "):
            e = float(zl[2:].replace(",", "."))
    return a, e, cvd


def main():
    w = temp_ordner("test_st_flex_")
    z = os.path.join(w, "zeit"); os.makedirs(z)
    pr = [attrappe("cpu_lang1", 2.0, "cpu", z), attrappe("cpu_lang2", 2.0, "cpu", z),
          attrappe("flex1", 0.5, "flex", z), attrappe("flex2", 0.5, "flex", z, "rot"), attrappe("flex3", 0.5, "flex", z),
          attrappe("nurcpu1", 0.3, "nurcpu", z), attrappe("gpu1", 0.6, "gpu", z), attrappe("cpu_kurz", 0.2, "cpu", z)]
    skript = baue(w, pr)
    plan = subprocess.run(["bash", skript], cwd=w, capture_output=True, text=True, timeout=60,
                          env=dict(os.environ, SCHNELLTEST_JOBS="2", SCHNELLTEST_PLAN="1", XDG_CACHE_HOME=os.path.join(w, "cache"), TMPDIR=w))
    namen = ["cpu_lang1", "cpu_lang2", "flex1", "flex2", "flex3", "nurcpu1", "gpu1", "cpu_kurz"]
    g = {namen[int(m.group(1))]: m.group(2) for m in re.finditer(r"PLAN (\d+) job gpu=(\d)", plan.stdout) if int(m.group(1)) < len(namen)}
    pruefe(g.get("flex1") == g.get("flex2") == g.get("flex3") == "2", f"flexible Zeilen als gpu=2 erkannt: {g}")
    pruefe(g.get("nurcpu1") == "0", f"'nur_cpu' bleibt gpu=0 (ist {g.get('nurcpu1')})")
    pruefe(g.get("gpu1") == "1" and g.get("cpu_lang1") == "0", f"reine GPU-Zeile gpu=1, CPU-Zeile gpu=0 ({g.get('gpu1')}, {g.get('cpu_lang1')})")

    os.environ.pop("CUDA_VISIBLE_DEVICES", None)   # 07.12.: Schnelltest ruft diesen Test mit CUDA_VISIBLE_DEVICES= auf -> Attrappen erbten es, Test rot nur im vollen Lauf
    os.environ["SCHNELLTEST_FREI_MB"] = "0"   # Speichertor aus: im vollen Schnelltest neben einer Kurzkette sonst seriell (07.12.: Test rot unter Last)
    r_par, z_par = lauf(skript, 2, w)
    fen = {n: fenster(z, n) for n in ("cpu_lang1", "cpu_lang2", "flex1", "flex2", "flex3", "nurcpu1", "gpu1")}
    auf_gpu = [n for n in ("flex1", "flex2", "flex3") if fen[n][2] == "unset"]
    auf_cpu = [n for n in ("flex1", "flex2", "flex3") if fen[n][2] == ""]
    pruefe(len(auf_gpu) >= 1, f"mindestens eine flexible Pruefung lief auf der GPU (ohne CUDA_VISIBLE_DEVICES): {auf_gpu}")
    pruefe(len(auf_gpu) + len(auf_cpu) == 3, f"jede flexible Pruefung lief genau einmal, CPU-Seite mit Erzwingung: gpu {auf_gpu}, cpu {auf_cpu}")
    cpu_ende = min(fen["cpu_lang1"][1], fen["cpu_lang2"][1])
    erst = min(fen[n][0] for n in auf_gpu) if auf_gpu else 9e99
    pruefe(erst < cpu_ende, f"flexible GPU-Pruefung startet neben vollen CPU-Plaetzen ({erst - fen['cpu_lang1'][0]:+.2f} s vor "
                            f"{cpu_ende - fen['cpu_lang1'][0]:+.2f} s)")
    pruefe(fen["nurcpu1"][2] == "", f"'nur_cpu' lief mit CPU-Erzwingung (CUDA_VISIBLE_DEVICES='{fen['nurcpu1'][2]}')")
    gpu_fen = sorted([fen["gpu1"][:2]] + [fen[n][:2] for n in auf_gpu])
    pruefe(all(gpu_fen[i][1] <= gpu_fen[i + 1][0] + 1e-3 for i in range(len(gpu_fen) - 1)),
           f"nie zwei Pruefungen gleichzeitig auf der GPU ({len(gpu_fen)} GPU-Fenster)")
    pruefe(fen["gpu1"][0] <= min(fen[n][0] for n in auf_gpu) + 1e-3 if auf_gpu else True,
           "reine GPU-Pruefung hat Vorrang vor flexiblen")
    m = re.search(r"\(parallel: .*\)", r_par.stdout)
    pruefe(bool(m) and "flexibel" in m.group(0), f"Kopfzeile nennt flexible Pruefungen: {m.group(0)[:170] if m else 'fehlt'}")
    pruefe("auf der GPU gelaufen" in r_par.stdout, "Abschlusszeile nennt, wie viele flexible auf der GPU liefen")

    r_ser, z_ser = lauf(skript, 1, w)
    pruefe(z_par == z_ser, "Ergebniszeilen parallel == seriell" + ("" if z_par == z_ser else f": {z_par} vs {z_ser}"))
    pruefe(r_par.returncode == r_ser.returncode == 1, f"rc = Fehlerzahl 1 (parallel {r_par.returncode}, seriell {r_ser.returncode})")
    # 6. GPU-Breite 2 (07.12., GPU-Reihe = laengster Strang): zwei reine GPU-Pruefungen laufen gleichzeitig, nie drei
    z2 = os.path.join(w, "zeit2"); os.makedirs(z2)
    pr2 = [attrappe(f"g{i}", 0.8, "gpu", z2) for i in range(3)] + [attrappe("c0", 0.2, "cpu", z2)]
    w2 = os.path.join(w, "b2"); os.makedirs(w2)
    sk2 = baue(w2, pr2)
    os.environ["SCHNELLTEST_GPU_N"] = "2"
    r2, _ = lauf(sk2, 2, w2)
    os.environ.pop("SCHNELLTEST_GPU_N")
    f2 = sorted(fenster(z2, f"g{i}")[:2] for i in range(3))
    ueber = lambda a, b: a[0] < b[1] - 1e-3 and b[0] < a[1] - 1e-3
    pruefe(ueber(f2[0], f2[1]), f"GPU-Breite 2: zwei GPU-Pruefungen gleichzeitig ({[round(x[0] - f2[0][0], 2) for x in f2]})")
    pruefe(not (ueber(f2[0], f2[2]) and ueber(f2[1], f2[2])), "GPU-Breite 2: nie drei gleichzeitig")
    print("FEHLER" if fehler else "alle ok", f"({fehler} Fehler)")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
