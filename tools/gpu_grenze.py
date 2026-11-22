#!/usr/bin/env python3
"""gpu_grenze.py - VRAM-Budget eines Jobs fuer torch-Werkzeuge EINHALTEN (22.11.2026). VRAM laesst sich nicht verdraengen wie RAM - also darf ein Werkzeug
nicht mehr belegen, als sein Job gebucht hat (tools/job_start.sh setzt RCPARK_GPU_MB aus JOB_GPU_MB / tools/gpu_budget.txt).

  import gpu_grenze; gpu_grenze.torch_deckel(torch)            # einmal nach 'import torch': set_per_process_memory_fraction(RCPARK_GPU_MB / Kartengroesse)
  erg = gpu_grenze.oom_kleiner(lambda s: rechne(teil=s), [1.0, 0.5, 0.25])   # bei CUDA-OOM: Cache leeren, mit kleinerem Faktor wiederholen
Ohne RCPARK_GPU_MB (oder 0 = exklusiv/CPU) und ohne CUDA tut torch_deckel NICHTS (Rueckgabe None) - Handaufrufe und exklusive Jobs bleiben wie bisher.
RCPARK_GPU_DECKEL_AUS=1 schaltet ab. Mit dem Deckel wirft torch beim Ueberschreiten ein OutOfMemoryError im EIGENEN Prozess, statt dass die Summe
auf der Karte ueber ~7,8 GB steigt und ein FREMDER Job stirbt (22.11.: Rundgang-Suche + SfM-Probe gleichzeitig -> GPU-OOM)."""
import os


def anteil(mb=None, gesamt_mb=None):
    """Anteil der Karte fuer mb MiB (None = RCPARK_GPU_MB); None, wenn kein Budget."""
    mb = int(os.environ.get("RCPARK_GPU_MB", "0") or 0) if mb is None else int(mb)
    if mb <= 0 or not gesamt_mb: return None
    return max(0.02, min(1.0, mb / float(gesamt_mb)))


def torch_deckel(torch=None, mb=None, geraet=0):
    if os.environ.get("RCPARK_GPU_DECKEL_AUS") == "1": return None
    if torch is None: import torch
    try:
        if not torch.cuda.is_available(): return None
        f = anteil(mb, torch.cuda.get_device_properties(geraet).total_memory / 1048576)
        if f is None: return None
        torch.cuda.set_per_process_memory_fraction(f, geraet); return f
    except Exception as e:
        print("HINWEIS gpu_grenze: Deckel nicht gesetzt:", e, flush=True); return None


def ist_oom(e):
    return type(e).__name__ in ("OutOfMemoryError",) or "out of memory" in str(e).lower() or "cudaErrorMemoryAllocation" in str(e)


def oom_kleiner(f, faktoren=(1.0, 0.5, 0.25), torch=None):
    """f(faktor) mit dem ersten Faktor; bei CUDA-OOM Cache leeren und mit dem naechsten wiederholen. Letzter Fehler wird weitergereicht."""
    for i, s in enumerate(faktoren):
        try: return f(s)
        except Exception as e:
            if not ist_oom(e) or i == len(faktoren) - 1: raise
            print(f"CUDA-OOM bei Faktor {s} - wiederhole mit {faktoren[i + 1]}", flush=True)
            try:
                if torch is None: import torch
                torch.cuda.empty_cache()
            except Exception: pass


if __name__ == "__main__":
    import sys
    assert anteil(0, 8188) is None and anteil(None, None) is None and abs(anteil(4094, 8188) - 0.5) < 1e-9 and anteil(99999, 8188) == 1.0
    class _OOM(Exception): pass
    _OOM.__name__ = "OutOfMemoryError"; n = []
    def g(s):
        n.append(s)
        if s > 0.3: raise _OOM("CUDA out of memory")
        return s
    assert oom_kleiner(g, (1.0, 0.5, 0.25), torch=type("T", (), {"cuda": type("C", (), {"empty_cache": staticmethod(lambda: None)})})) == 0.25 and n == [1.0, 0.5, 0.25]
    try: oom_kleiner(lambda s: 1 / 0); raise SystemExit("ZeroDivision muss durchgereicht werden")
    except ZeroDivisionError: pass
    print("ok gpu_grenze"); sys.exit(0)
