"""testgeraet.py - Geraetewahl der Schnelltests (10.12.2026, Befund WER170, Nutzerregel 03.12.: alles was auf die GPU kann, auf die GPU).

Vorher stand in 7 Tests fest `--geraet cpu` ("Waechter-Test ohne GPU", historisch ohne Pruefung, ob die GPU dasselbe liefert): 3 Prozesse x 8 Kerne,
Last 64 auf 28 Threads, GPU leer. Jetzt: geraet() = "cuda", wenn eine CUDA-Karte sichtbar ist (CUDA_VISIBLE_DEVICES= macht sie unsichtbar -> "cpu"),
sonst "cpu"; ist weniger als VRAM_FREI_MIN_MIB frei, ebenfalls "cpu" (dann env_cpu() nutzen). RCPARK_TEST_GERAET=cpu|cuda erzwingt (z. B. fuer die Messung alt/neu). Test: tools/test_geraet_cpu_begruendet.py.
Bleibt ein Test auf der CPU, weil der CPU-Pfad der Pruefling ist, steht dort `# GERAET-CPU: <Begruendung>` und env_cpu() begrenzt die Rechenfaeden.
Verwandt: tools/test_geraet_cpu_begruendet.py (Pruefer dieser Geraetewahl), tools/gpu_budget.txt (VRAM-Buchung), tools/job_start.sh (RCPARK_JOB-Buchung)
Aufruf: import testgeraet as TG; TG.geraet(); TG.env_cpu(os.environ)."""
import os

VRAM_FREI_MIN_MIB = 1200   # freier GPU-Speicher, ab dem ein Test auf cuda geht; darunter cpu (Kette 2500 + Tests <= 800 MiB, Summe <= 7000)
FAEDEN = "2"   # BLAS/OMP-Faeden je Test-Prozess: 8 parallele Tests x 28 Kerne ueberbuchten sonst die Maschine (Last 64 auf 28 Threads)


def geraet():
    w = (os.environ.get("RCPARK_TEST_GERAET") or "").strip().lower()
    if w in ("cpu", "cuda"): return w
    if os.environ.get("CUDA_VISIBLE_DEVICES") == "": return "cpu"
    try:
        import torch
        if not torch.cuda.is_available(): return "cpu"
        return "cuda" if torch.cuda.mem_get_info()[0] / 2**20 >= VRAM_FREI_MIN_MIB else "cpu"   # GPU voll (z. B. Kette + Agenten) -> CPU mit begrenzten Faeden
    except Exception:
        return "cpu"


def env_cpu(env=None):
    """Umgebung fuer Unterprozesse, die rechnen: Faeden auf FAEDEN begrenzt (ausser der Aufrufer setzt weniger)."""
    e = dict(os.environ if env is None else env)
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        try: e[k] = str(min(int(e.get(k, FAEDEN)), int(FAEDEN)))
        except ValueError: e[k] = FAEDEN
    return e
