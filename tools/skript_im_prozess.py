#!/usr/bin/env python3
"""skript_im_prozess.py - ein Python-WERKZEUGSKRIPT im laufenden Prozess ausfuehren statt als Unterprozess (10.12.2026, Planschritt M2 Laufzeit).

WARUM: tools/ebenen_bauplan.py startete je Ebene zwei Kanten-Sweeps (tools/kanten_tiefe_sweep_flaeche.py) als Unterprozess - Kurzkette 10.12.: 14 Starts,
jeder mit Python-Start + Import torch/cv2/trimesh + CUDA-Kontext neu (Befund 07.12.: ~1,1 s je Start, dazu die Kontext-Initialisierung im Sweep selbst).
Im Prozess zahlt das der Aufrufer EINMAL. Das Skript laeuft UNVERAENDERT (runpy, __name__ == "__main__", eigenes sys.argv), Ausgabe und Fehler wie beim
Unterprozess in einem subprocess.CompletedProcess (returncode, stdout, stderr) -> Aufrufer bleiben gleich.
GRENZEN: nicht faden-sicher (sys.argv/sys.stdout sind prozessweit) - Aufrufer mit Faeden nehmen den Unterprozess (sperre wartet, ein Lauf zur Zeit);
das Skript darf keinen Zustand ueber Modul-Globals ausserhalb seines eigenen Namensraums hinterlassen (eigene Globals verfallen nach jedem Lauf).
Abschalter: RCPARK_SKRIPT_IM_PROZESS=0 -> immer Unterprozess (alter Weg).
API: lauf(skript, args, im_prozess=None, python=sys.executable) -> CompletedProcess; im_prozess_an() -> bool.
Test: tools/test_skript_im_prozess.py (Sweep alt/neu bitgleich, Fehlerpfad, Abschalter, kein Zustand zwischen zwei Laeufen).
Verwandt: tools/ebenen_bauplan.py (Nutzer), tools/kanten_tiefe_sweep_flaeche.py (Skript), Doku/projekt/betrieb/laufzeit-gpu.md."""
import io, gc, os, sys, runpy, threading, traceback, subprocess, contextlib

_SPERRE = threading.Lock()


def im_prozess_an(env=None):
    return (os.environ if env is None else env).get("RCPARK_SKRIPT_IM_PROZESS", "1") != "0"


def _unterprozess(skript, args, python):
    return subprocess.run([python, "-I", skript] + [str(a) for a in args], capture_output=True, text=True)


def lauf(skript, args, im_prozess=None, python=None):
    """skript mit args ausfuehren. im_prozess None = Schalter RCPARK_SKRIPT_IM_PROZESS (Standard an). Rueckgabe CompletedProcess(args, rc, stdout, stderr)."""
    python = python or sys.executable; args = [str(a) for a in args]
    if im_prozess is None: im_prozess = im_prozess_an()
    if not im_prozess: return _unterprozess(skript, args, python)
    skript = os.path.abspath(skript); out, err = io.StringIO(), io.StringIO(); rc = 0
    with _SPERRE:
        argv0, pfad0 = sys.argv[:], sys.path[:]
        sys.argv = [skript] + args
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try: runpy.run_path(skript, run_name="__main__")
                except SystemExit as e: rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
                except Exception: traceback.print_exc(file=err); rc = 1
        finally:
            sys.argv = argv0; sys.path[:] = pfad0
            gc.collect()                                               # Namensraum des Skripts haengt in einem Zyklus (Funktion -> __globals__) - Tensoren/Arrays jetzt frei
            try:
                import torch
                if torch.cuda.is_initialized(): torch.cuda.empty_cache()      # VRAM wie beim Prozessende an andere Stufen zurueck
            except Exception: pass
    return subprocess.CompletedProcess([python, "-I", skript] + args, rc, out.getvalue(), err.getvalue())


if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    r = lauf(sys.argv[1], sys.argv[2:]); sys.stdout.write(r.stdout); sys.stderr.write(r.stderr); sys.exit(r.returncode)
