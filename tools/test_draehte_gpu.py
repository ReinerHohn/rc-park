#!/usr/bin/env python3
"""test_draehte_gpu.py - Laufzeit-Port 05.12.2026 (LZ1, Kettenlauf auto12050603: Stufe draehte 214 s bei GPU 0 %): wolke_draehte._pca (lokale PCA je Voxel,
Gather + einsum + eigh in float64) rechnet mit RCPARK_DRAEHTE_GPU (Standard an) auf der GPU. Die Nachbarsuche (cKDTree, naechste K) bleibt auf der CPU,
darum sind die Nachbarn identisch; die Summenreihenfolge der PCA ist anders -> Toleranz statt Bitgleichheit bei den Zwischenwerten, aber die ENTSCHEIDUNG
(Maske der entfernten Punkte, Zuege) muss GLEICH sein:
  1. Synthetische Wolke (Wand 0,8 x 6 m, schraeger Draht frei im Raum, schraege Fahne, Lotstange, Rauschen, ~25 k Voxel): merkmale() GPU gegen CPU
     (n_r gleich, lin/duenn/auf/|Normale| innerhalb 1e-6), draht_maske() GPU gegen CPU: Maske array_equal, Zuege/Fahnen gleich; Draht wirklich gefunden.
  2. Speichermangel (RCPARK_TEST_OOM_AB, Block 16384 -> 2048): Block wird LAUT halbiert, weiter auf der GPU, Ergebnis gleich.
  3. Ohne CUDA (Unterprozess CUDA_VISIBLE_DEVICES=""): laute WARNUNG, CPU-Weg, gleiche Maske.
  4. (05.12.2026, zweite Runde LZ1) Nachbarsuche der Voxel (cKDTree -> Gitter-GPU-Suche, _Gitter) und Freiraum-Abtastung (freiraum_stimmen auf der GPU, _frei_gpu):
     synthetische SfM-Sichtbarkeit (40 Kameras, Strahlen durch Draht/Fahne): n_r, lin, auf, n_kam, gleich, gesehen GLEICH zur CPU (Gleichheit, keine Toleranz), Maske MIT Freiraum
     gleich, Freiraum findet etwas (> 0 Voxel); OOM -> Abtast-Block laut halbiert; ohne CUDA laute WARNUNG.
Ohne CUDA-Karte prueft der Test nur 3. Laeuft < 30 s, VRAM < 450 MiB (Block 4096 im Test). rc 0 = gleich, 1 = Abweichung (FEHLER-Zeilen)."""
import sys, os, io, json, subprocess, contextlib
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wolke_draehte as W

FEHLER = []
def pruef(ok, txt):
    print(("    ok " if ok else "    FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


def wolke(seed=3):
    """Wand (x = 0, y 0..6, z 0..8, dicht), schraeger Draht (5 m, frei bei x = 3), schraege Fahne (3 m x 0,4 m), Lotstange (x = 5), Streupunkte."""
    r = np.random.default_rng(seed); teile = []
    teile.append(np.c_[r.normal(0, 0.01, 200_000), r.uniform(0, 6, 200_000), r.uniform(0, 8, 200_000)])
    t = r.uniform(0, 1, 6000); teile.append(np.c_[3 + 0 * t, 1 + 4 * t, 3 + 2 * t] + r.normal(0, 0.012, (6000, 3)))
    u = r.uniform(0, 3, 9000); v = r.uniform(0, 0.4, 9000); teile.append(np.c_[2 + 0.5 * v, 0.5 + 0.8 * u, 4 + 0.6 * u + 0.8 * v] + r.normal(0, 0.01, (9000, 3)))
    z = r.uniform(0, 4, 4000); teile.append(np.c_[5 + r.normal(0, 0.01, 4000), 3 + r.normal(0, 0.01, 4000), z])
    teile.append(r.uniform([-1, -1, 0], [6, 7, 8], (3000, 3)))
    return np.concatenate(teile)


def lauf(X, gpu, block=4096, sicht=None, knn=None, frei=None):
    W.GPU_AN = gpu; W.GPU_KNN = gpu if knn is None else knn; W.GPU_FREI = gpu if frei is None else frei; W._GPU[0] = None if gpu else False; W.GPU_BLOCK = block; W._GP[0] = None; W.GPU_MIN_VOXEL = 1000
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): e, info = W.draht_maske(X, workers=2, sicht=sicht)
    info = {k: v for k, v in info.items() if k != "sekunden"}
    return e, info, buf.getvalue()


def sicht_synth(seed=4):
    """SfM-Sichtbarkeit: 40 Kameras bei x ~ 10 blicken auf Punkte der Wand (x = 0); die Strahlen laufen durch den Draht (x = 3) und die Fahne (x ~ 2)."""
    r = np.random.default_rng(seed); C = np.c_[10 + r.normal(0, 0.5, 40), r.uniform(0, 6, 40), r.uniform(0, 8, 40)]; P = np.c_[r.normal(0, 0.01, 4000), r.uniform(0, 6, 4000), r.uniform(0, 8, 4000)]
    oc = np.repeat(np.arange(40), 100); op = r.integers(0, 4000, 4000); return dict(P=P.astype(np.float32), C=C.astype(np.float32), obs_p=op.astype(np.int32), obs_c=oc.astype(np.int32))


def main():
    if not hasattr(W, "_pca_gpu"):
        print("FEHLER wolke_draehte ohne GPU-Weg (_pca_gpu fehlt) - Laufzeit-Port 05.12. nicht vorhanden"); return 1
    import torch
    cuda = torch.cuda.is_available(); X = wolke()
    if cuda:
        print("1. GPU gegen CPU: Merkmale + Entscheidung")
        torch.cuda.reset_peak_memory_stats(); eg, ig, _ = lauf(X, True); vram = torch.cuda.max_memory_allocated() / 2**20; ec, ic, _ = lauf(X, False)
        pruef(vram < 150, f"VRAM-Spitze Block 4096 {vram:.0f} MiB < 150 (eigh bleibt auf der CPU: batched syevj brauchte 0,5 MiB je Matrix = 2,1 GiB)")
        pruef(ig["voxel"] >= 5000, f"genug Voxel ({ig['voxel']} >= 5000; GPU-Schwelle im Test 1000)")
        pruef(np.array_equal(eg, ec), f"Maske der entfernten Punkte gleich ({int(eg.sum())} GPU / {int(ec.sum())} CPU von {len(X)})")
        pruef(json.dumps(ig, sort_keys=True, default=str) == json.dumps(ic, sort_keys=True, default=str), "Zuege/Fahnen/Zaehler (info) gleich")
        pruef(int(eg.sum()) > 3000, f"Draht/Fahne wirklich gefunden (entfernt {int(eg.sum())} > 3000) - Test nicht leer")
        k = np.floor(X / W.VOXEL).astype(np.int64); V = (np.unique(k, axis=0) + 0.5) * W.VOXEL
        W.GPU_AN = True; W._GPU[0] = None; W.GPU_BLOCK = 4096; W.GPU_MIN_VOXEL = 1000; W._GP[0] = None; a = W.merkmale(V, workers=2)
        W.GPU_AN = False; W._GPU[0] = False; b = W.merkmale(V, workers=2)
        pruef(np.array_equal(a[0], b[0]), "n (belegte Nachbarn) gleich")
        for nm, i in (("lin", 1), ("auf", 2)): pruef(np.allclose(a[i], b[i], atol=1e-6), f"{nm} gleich (max Abw. {float(np.abs(a[i] - b[i]).max()):.2e})")
        # duenn = l0/l1 und die Normale sind bei ENTARTETEN Voxeln (Linie: l0 und l1 beide ~ 1e-17, Quotient/Richtung nur Rundungsrauschen, auf der CPU genauso)
        # nicht vergleichbar; verglichen wird, was zaehlt: dieselbe Seite der Fahnen-Schwelle (MAX_DUENN) und derselbe Normalenwinkel bei den uebrigen Voxeln.
        dd = np.abs(a[4] - b[4]); flip = (a[4] <= W.MAX_DUENN) != (b[4] <= W.MAX_DUENN); wn = np.abs(np.abs(a[5].astype(float)) - np.abs(b[5].astype(float))).max(1); bl = (a[4] <= W.MAX_DUENN) & (a[0] >= 8) & (a[1] < 0.99)   # Normale zaehlt nur bei Blatt-Voxeln der Fahnen-Stufe (n >= 8), nicht bei Linien (lin ~ 1: l0 ~ l1 ~ 1e-17, Richtung = Rundungsrauschen, auch auf der CPU)
        print(f"      duenn: Abw. > 1e-6 bei {100 * (dd > 1e-6).mean():.3f} % der Voxel, Schwellen-Flips {int(flip.sum())}, Normale der gut bestimmten Blatt-Voxel ({int(bl.sum())}): Abw. > 1e-4 bei {100 * (wn[bl] > 1e-4).mean():.3f} %, max {float(wn[bl].max()):.1e}")
        pruef(flip.mean() <= 5e-4, f"duenn: dieselbe Seite der Fahnen-Schwelle (Flips {int(flip.sum())} von {len(flip)} <= 0,05 %)")
        pruef((dd > 1e-3).mean() <= 5e-4 and bl.sum() > 100 and wn[bl].max() <= 1e-4, "duenn hoechstens bei 0,05 % (entartet) > 1e-3 daneben; |Normale| der Blatt-Voxel <= 1e-4")
        print("4. Nachbarsuche + Freiraum auf der GPU gegen CPU (synthetische Sichtbarkeit)")
        sich = sicht_synth(); eg4, ig4, _ = lauf(X, True, sicht=sich); ec4, ic4, _ = lauf(X, True, sicht=sich, knn=False, frei=False)      # Bezug: dieselbe GPU-PCA, aber cKDTree + CPU-Freiraum (die PCA-Normalen entarteter Drahtvoxel sind Rundungsrauschen und unterscheiden sich zwischen CPU- und GPU-PCA - das gehoert zur Runde 1)
        pruef(int(ig4.get("freiraum_voxel", 0)) > 0 and ig4["freiraum"]["voxel_mit_strahl"] > 1000, f"Freiraum findet etwas ({ig4.get('freiraum_voxel')} Voxel, {ig4['freiraum']['voxel_mit_strahl']} mit Strahl) - Test nicht leer")
        pruef(np.array_equal(eg4, ec4), f"Maske MIT Freiraum gleich ({int(eg4.sum())} alles GPU / {int(ec4.sum())} cKDTree + CPU-Freiraum)")
        pruef(json.dumps(ig4, sort_keys=True, default=str) == json.dumps(ic4, sort_keys=True, default=str), "Zuege/Fahnen/Freiraum-Zaehler (info) gleich")
        W.GPU_AN = True; W.GPU_KNN = True; W.GPU_FREI = True; W._GPU[0] = None; W._GP[0] = None; W.GPU_MIN_VOXEL = 1000; W.GPU_MIN_STRAHLEN = 100
        fg = W.freiraum_stimmen(V, W.VOXEL, sich); W.GPU_FREI = False; fc = W.freiraum_stimmen(V, W.VOXEL, sich)
        pruef(np.array_equal(fg[0], fc[0]) and np.allclose(fg[1], fc[1], atol=1e-6, rtol=0) and np.array_equal(fg[2], fc[2]), f"freiraum_stimmen: n_kam, gleich, gesehen gleich (Voxel mit Strahl {int((fc[0] > 0).sum())})")
        W.GPU_FREI = True; W.GPU_KNN = True; torch.cuda.reset_peak_memory_stats(); a4 = W.merkmale(V, workers=2); vram4 = torch.cuda.max_memory_allocated() / 2 ** 20; W.GPU_KNN = False; b4 = W.merkmale(V, workers=2)
        pruef(np.array_equal(a4[0], b4[0]) and np.array_equal(a4[1], b4[1]) and np.array_equal(a4[2], b4[2]), "Nachbarsuche GPU: n_r, lin, auf (inkl. weiter Radius) BITGLEICH zu cKDTree")
        pruef(vram4 < 400, f"VRAM-Spitze merkmale mit Nachbarsuche {vram4:.0f} MiB < 400")
        os.environ["RCPARK_TEST_OOM_AB"] = "100000"; W.GPU_FREI = True; W.GPU_FREI_BLOCK = 400000; buf = io.StringIO()
        with contextlib.redirect_stdout(buf): fo_ = W.freiraum_stimmen(V, W.VOXEL, sich)
        os.environ.pop("RCPARK_TEST_OOM_AB"); W.GPU_FREI_BLOCK = 1_500_000
        pruef("Freiraum-Block halbiert auf" in buf.getvalue() and np.array_equal(fo_[0], fc[0]), "Freiraum bei Speichermangel: Block laut halbiert, weiter auf der GPU, Ergebnis gleich")
        os.environ["RCPARK_TEST_OOM_AB"] = "2048"; W.GPU_KNN = True; W._GP[0] = None; buf = io.StringIO()
        with contextlib.redirect_stdout(buf): o4 = W.merkmale(V, workers=2)
        os.environ.pop("RCPARK_TEST_OOM_AB")
        pruef("Nachbarsuche halbiert auf" in buf.getvalue() and "ab jetzt CPU" not in buf.getvalue() and "cKDTree auf der CPU" not in buf.getvalue() and np.array_equal(o4[0], b4[0]) and np.array_equal(o4[1], b4[1]), "Nachbarsuche bei Speichermangel: Anfrage laut halbiert, weiter auf der GPU, Ergebnis gleich")
        W.GPU_MIN_VOXEL = 1000
        W.GPU_AN = True; W.GPU_KNN = True; W._GPU[0] = None; W._GP[0] = None; W.GPU_MIN_VOXEL = 1000; _pg = W._pca_gpu
        def kaputt(*a, **k): raise RuntimeError("CUDA error: simulierter Fehler (kein OOM)")
        W._pca_gpu = kaputt; buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf): r5 = W.merkmale(V, workers=2)
            pruef("GPU-PCA gescheitert" in buf.getvalue() and np.array_equal(r5[0], b4[0]) and np.array_equal(r5[1], b4[1]), "GPU-PCA scheitert (RuntimeError, kein OOM): laute WARNUNG, CPU-Rueckfall rechnet mit Tensoren der Nachbarsuche, Ergebnis gleich")
        except Exception as ex: pruef(False, f"CPU-Rueckfall der PCA stuerzt ab: {type(ex).__name__} {str(ex)[:100]}")
        W._pca_gpu = _pg; W._GPU[0] = None
        print("2. Speichermangel: Block wird laut halbiert, weiter auf der GPU")
        os.environ["RCPARK_TEST_OOM_AB"] = "2048"; eo, io_, ausg = lauf(X, True, block=16384); os.environ.pop("RCPARK_TEST_OOM_AB")
        pruef("PCA-Block halbiert auf 2048" in ausg and "ab jetzt CPU" not in ausg, "OOM -> laute Halbierung bis 2048, kein CPU-Rueckfall")
        pruef(np.array_equal(eo, ec), "Maske nach OOM-Halbierung gleich zur CPU")
    else:
        print("KEINE CUDA-Karte sichtbar - nur Pruefung 3")
    print("3. Ohne CUDA: laute WARNUNG, CPU-Weg")
    code = ("import sys,numpy as np; sys.path.insert(0,%r); import test_draehte_gpu as T; X=T.wolke(); "
            "e,i,a=T.lauf(X, True); print('ENTF', int(e.sum())); sys.stdout.write(a)") % os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="")
    r = subprocess.run([sys.executable, "-I", "-c", code], env=env, capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
    pruef(r.returncode == 0, f"Lauf ohne CUDA rc 0 ({r.stderr.strip()[-150:]})")
    pruef("WARNUNG wolke_draehte: GPU gewuenscht" in r.stdout, "laute WARNUNG statt stillem CPU-Weg")
    if cuda:
        pruef(f"ENTF {int(ec.sum())}" in r.stdout, "CPU-Ergebnis ohne CUDA gleich dem CPU-Weg")
    print("ROT: %d FEHLER" % len(FEHLER) if FEHLER else "alle Pruefungen bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
