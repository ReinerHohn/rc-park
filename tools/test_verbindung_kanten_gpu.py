#!/usr/bin/env python3
"""test_verbindung_kanten_gpu.py - GPU-Weg von verbindung_kanten.stuetzung (09.12.2026, Zweig verbindung-stufe-1208) = CPU-Weg.

Anlass (Koordinator 09.12., Regel 'alles auf die GPU'): luecken_aus_kanten lief auf einem Kern; Profil Treppendach (278 s): stuetzung 82 s kumuliert
(30 %). stuetzung hat jetzt einen torch-Weg (_stuetzung_gpu, alle Ansichten auf einmal) ab GPU_MIN_STRECKEN Strecken.
Synthetik (Anschlussdach-Szene, 18 Ansichten): G1 2000 zufaellige Strecken in der Kiste + die echten Dachkanten, mit und ohne Gegenprobe:
'sieht' und 'anteil' gleich (erlaubt: <= 0,1 % abweichende Zellen durch Rundung an Pixel-/Klassengrenzen, float64 auf beiden Seiten);
G2 bewerten() gleiche angenommene Strecken. Ohne CUDA: Hinweis, kein Fehler (CPU-Weg ist dann der einzige).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_verbindung_kanten_gpu.py
"""
import sys, os, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verbindung_kanten as VK
import test_abweichung_anbaudach as TD
import test_luecken_aus_kanten as TL
import test_verbindung_kanten as TV

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def main():
    dev = VK._gpu_geraet()
    if dev is None:
        print("HINWEIS: keine CUDA-GPU sichtbar - GPU-Weg nicht pruefbar, CPU-Weg allein (kein Fehler)"); print("ALLE OK"); return 0
    wahr, modell = TD.anbau(True), TD.anbau(False); W_ = TD.WAND_Y
    kasten = np.array([[-2.0, W_ - 0.5, 9.5], [2.0, W_ + 2.5, 13.0]])
    K = [c["k"] for c in TL.kameras(wahr)]; V = TV.ansichten(wahr, modell, kasten, K)
    rng = np.random.default_rng(3); n = 2000
    A = kasten[0] + rng.random((n, 3)) * (kasten[1] - kasten[0]); B = kasten[0] + rng.random((n, 3)) * (kasten[1] - kasten[0])
    A = np.vstack([A, [[0, W_ + 0.02, 12.2], [1.5, W_ + 0.02, 10.4]]]); B = np.vstack([B, [[0, TD.ACHSE[1] - 0.25, 12.2], [0, W_ + 0.02, 12.2]]])
    for gegen in (False, True):
        t0 = time.time(); Sc, Ac = VK._stuetzung_cpu(V, A, B, gegen); tc = time.time() - t0
        VK._stuetzung_gpu(V, A[:70], B[:70], gegen, dev)                           # Aufwaermen (Stapel, Kernel)
        t0 = time.time(); Sg, Ag = VK._stuetzung_gpu(V, A, B, gegen, dev); tg = time.time() - t0
        ds = float((Sc != Sg).mean()); da = float((np.abs(Ac - Ag) > 1e-6).mean())
        pruef(ds <= 1e-3 and da <= 1e-3, f"G1 gegen={gegen}: {len(V)} Ansichten x {len(A)} Strecken, sieht abweichend {ds:.5f}, anteil abweichend {da:.5f}; "
              f"CPU {tc:.2f} s, GPU {tg:.2f} s (x{tc / max(tg, 1e-6):.1f})")
        bc, bg = VK.bewerten(Sc, Ac, V), VK.bewerten(Sg, Ag, V)
        pruef(np.array_equal(bc["ok"], bg["ok"]) and bool(bc["ok"][-2:].any()), f"G2 gegen={gegen}: angenommen CPU {int(bc['ok'].sum())} / GPU {int(bg['ok'].sum())}, "
              f"Dachkanten {bc['ok'][-2:].tolist()}")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
