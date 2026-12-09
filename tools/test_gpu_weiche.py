#!/usr/bin/env python3
"""test_gpu_weiche.py - WEICHE "GPU frei -> GPU, sonst sofort CPU" (07.12.2026, Hausregel: was auf GPU und CPU gleich gut geht, wird flexibel).
Prueft gpu_slot.versuchen (nie warten) und kante_gpu.geraet_flexibel (Schalter) in einem eigenen Platz-Ordner (RCPARK_GPU_SLOT_DIR, echte Schlange unberuehrt):
  1. Plaetze belegt -> versuchen False in < 1 s (kein Warten), geraet_flexibel None (CPU-Weg), Absage gemerkt.
  2. zu wenig VRAM frei -> False.
  3. Platz frei -> True, Platzdatei dieses Prozesses, danach geraet_flexibel = cuda ohne neue Frage.
  4. Schalter: RCPARK_GPU_WEICHE=cpu -> None, =gpu -> cuda auch bei voller Schlange; Kern-Schalter vor dem globalen.
  5. Ergebnis gleich: kante_signiert._rand_punkte_karte ueber die Weiche belegt (CPU) == frei (GPU), np.array_equal.
Aufruf: tools/py tools/test_gpu_weiche.py   rc 0 = bestanden, 1 = Fehler. Ohne CUDA laufen nur 1-2 + Schalter cpu."""
import os, sys, time, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # pfade.temp_ordner (09.12.: Temp auf der Datenplatte, test_temp_ordner)
D = __import__("pfade").temp_ordner("gpu_weiche_")
os.environ["RCPARK_GPU_SLOT_DIR"] = D; os.environ.pop("RCPARK_GPU_SLOT", None); os.environ.pop("RCPARK_GPU_WEICHE", None)
os.environ["RCPARK_GPU_SLOTS"] = "2"; os.environ["RCPARK_GPU_FREI_MIB"] = "0"
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import numpy as np
import gpu_slot, kante_gpu as KG

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

def voll():
    for pid in (1, os.getppid()): open(os.path.join(D, f"{pid}.slot"), "w").write("{}")

def leer():
    for f in os.listdir(D):
        if f.endswith(".slot"): os.remove(os.path.join(D, f))
    os.environ.pop("RCPARK_GPU_SLOT", None); KG._WEICHE.clear()

try:
    print("1. Schlange voll -> sofort CPU")
    voll(); t0 = time.time(); v = gpu_slot.versuchen("test_weiche"); dt = time.time() - t0
    pruef(v is False and dt < 1.0, f"versuchen = {v} nach {dt:.2f} s (soll False ohne Warten)")
    pruef(not os.environ.get("RCPARK_GPU_SLOT") and not os.path.exists(os.path.join(D, f"{os.getpid()}.slot")), "kein Platz genommen")
    pruef(KG.geraet_flexibel("test_weiche") is None, "geraet_flexibel = None (CPU-Weg)")
    pruef("nein" in KG._WEICHE, "Absage gemerkt (keine nvidia-smi-Frage je Aufruf)")

    print("2. zu wenig VRAM")
    leer(); pruef(gpu_slot.versuchen("test_weiche", frei_min=1e12) is False, "frei_min 1e12 MiB -> False")

    cuda = KG.geraet() is not None
    print("4. Schalter")
    voll(); os.environ["RCPARK_GPU_WEICHE"] = "cpu"; pruef(KG.geraet_flexibel("test_weiche") is None, "RCPARK_GPU_WEICHE=cpu -> None")
    if cuda:
        os.environ["RCPARK_GPU_WEICHE"] = "gpu"; pruef(KG.geraet_flexibel("test_weiche") is not None, "RCPARK_GPU_WEICHE=gpu -> cuda trotz voller Schlange")
        os.environ["RCPARK_TEST_KERN_GPU"] = "cpu"; pruef(KG.geraet_flexibel("test_weiche", "RCPARK_TEST_KERN_GPU") is None, "Kern-Schalter cpu schlaegt global gpu")
        os.environ.pop("RCPARK_TEST_KERN_GPU")
    os.environ.pop("RCPARK_GPU_WEICHE")

    if cuda:
        import kante_signiert as KS
        rng = np.random.default_rng(3); H, W = 600, 700
        md = np.full((H, W), np.inf); md[50:550, 60:650] = 20.0 + rng.random((500, 590))
        fin = np.zeros((H, W), bool); fin[100:500, 120:600] = True; fin[250:300, 300:400] = False
        td = np.where(fin, md - 0.5, np.inf); vis = fin.copy(); vis[100:140, 120:300] = False
        KS.RAND_GPU_MIN_PX = 0; KS.GPU_MESSUNG = "an"
        print("5. Ergebnis gleich ueber die Weiche (belegt = CPU, frei = GPU)")
        leer(); voll(); aufrufe = []; k0 = KG.rand_masken_kern
        KG.rand_masken_kern = lambda *a, **k: (aufrufe.append(1), k0(*a, **k))[1]
        c = KS._rand_punkte_karte(fin, vis, td, md, innen=True, knick=True); n_c = len(aufrufe)
        print("3. Platz frei -> GPU")
        leer(); KG._WEICHE.clear()
        g = KS._rand_punkte_karte(fin, vis, td, md, innen=True, knick=True); n_g = len(aufrufe) - n_c
        KG.rand_masken_kern = k0
        pruef(n_c == 0 and n_g == 1, f"Weg: belegt {n_c} GPU-Aufrufe (soll 0), frei {n_g} (soll 1)")
        pruef(os.environ.get("RCPARK_GPU_SLOT") == str(os.getpid()) and os.path.exists(os.path.join(D, f"{os.getpid()}.slot")), "Platz gehalten (Platzdatei dieses Prozesses)")
        pruef(KG.geraet_flexibel("test_weiche") is not None, "danach geraet_flexibel = cuda (Platz gilt bis Prozessende)")
        gleich = all(np.array_equal(a, b) for a, b in zip(c, g)) and len(c[0]) > 100
        pruef(gleich, f"rand_punkte CPU (belegt) == GPU (frei): {len(c[0])} Randpunkte, alle Felder gleich")
    else:
        print("   (ohne CUDA: 3 und 5 uebersprungen)")
finally:
    shutil.rmtree(D, ignore_errors=True)

print("ERGEBNIS:", "BESTANDEN" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
