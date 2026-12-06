#!/usr/bin/env python3
"""vram_profil.py - ECHTER VRAM-Bedarf einer GPU-Stufe (torch.cuda.max_memory_allocated) neben dem REGISTRIERTEN (nvidia-smi, tools/auslastung_messen.baum).
Auftrag bedarf-real 05.12.2026 (Verwandt: tools/stufen_parallel.py bedarf_fortschreiben, tools/auslastung_messen.py baum, tools/fassade_ortho.py gpu_mb_spitze, tools/fehlteile_finden.py PROF; Befund LZ1: Parallelgruppen mono/tor 'KEINE Ersparnis', VRAM gemessen 3500+3500 bzw. 5055+4439 > buchbar 6500).
Unterschied (Attrappe /media/oem/rcdaten/tmp/vram_attrappe.py, 3 Laeufe je Modus, Deckel 140 MiB): nvidia-smi = CUDA-Kontext (~95 MiB) + max_reserved; max_reserved = max_allocated
+ 5-13 MiB Zwischenspeicher bei wechselnden Blockgroessen; expandable_segments aendert die Spitze nicht (+10 MiB), empty_cache an der Phasengrenze senkt nur den Stand NACH der
Phase (226 -> 94 MiB), nicht die Spitze. Grosse Luecken zwischen echt und registriert kommen daher aus dem DECKEL (render_kern.frei_vram: Blockgroesse = 0,25 x (Deckel - belegt) / 200 B;
foto_diff_batch Deckel = RCPARK_GPU_MB - 300; teil_fotoform Kinderzahl = (Buchung - 500) // 2300), nicht aus vergessenem empty_cache.

Aufruf in einem GPU-Werkzeug nach dem torch-Import:  import vram_profil; vram_profil.start("relief_aus_fotos_mono")
Schreibt beim Prozessende EINE JSON-Zeile (t, pid, ppid, werkzeug, alloc_max_mb, reserved_max_mb, deckel_mb) an RCPARK_VRAM_PROFIL (Datei; gesamtkette setzt sie je Lauf), ohne die Variable
nichts; ohne CUDA/torch nichts; nie ein Fehler im Werkzeug, nie stdout (Ausgaben der Werkzeuge werden von Stufen geparst). Auswertung: stufen_parallel.bedarf_fortschreiben
(Feld vram_echt_mb = Summe der alloc_max je Stufenfenster = obere Schranke bei gleichzeitigen Prozessen)."""
import os, sys, json, time, atexit

MB = 2 ** 20


def start(werkzeug):
    ziel = os.environ.get("RCPARK_VRAM_PROFIL")
    if not ziel: return False
    atexit.register(_schreiben, werkzeug, ziel); return True


def _schreiben(werkzeug, ziel):
    try:
        t = sys.modules.get("torch")
        if t is None or not t.cuda.is_available() or not t.cuda.is_initialized(): return
        z = dict(t=round(time.time(), 1), pid=os.getpid(), ppid=os.getppid(), werkzeug=werkzeug, alloc_max_mb=round(t.cuda.max_memory_allocated() / MB),
                 reserved_max_mb=round(t.cuda.max_memory_reserved() / MB), deckel_mb=round(t.cuda.get_per_process_memory_fraction(0) * t.cuda.get_device_properties(0).total_memory / MB))
        with open(ziel, "a") as f: f.write(json.dumps(z) + "\n")           # eine Zeile < PIPE_BUF: Anhaengen mehrerer Prozesse ohne Sperre unvermischt
    except Exception: pass
