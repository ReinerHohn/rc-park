"""gpu_slot.py - gemeinsame GPU-Warteschlange fuer alle schweren GPU-Werkzeuge (rechnerweit, ueber Prozesse und Kreis-Spuren).

Warum (Messung 10.11. mittags, teil_fotoform 2 Fotos, 5 fremde GPU-Jobs im Hintergrund): 1 allein 66-70 s, 2 gleichzeitig 79 s (gut),
3 gleichzeitig 400 s statt 200 s nacheinander (Einbruch: VRAM voll -> Warten/Wiederholen). 8 Spuren mit je bauen_abnehmen (xargs -P 4 Fotodiagnosen)
+ eigenen Agenten-Pruefungen starteten bis zu ~30 GPU-Prozesse. Ergebnis jedes Werkzeugs bleibt gleich, nur die Reihenfolge aendert sich.

Nutzung am Anfang von main():  import gpu_slot; gpu_slot.belegen("teil_fotoform")
  - haelt einen Platz bis Prozessende (atexit + tote PIDs werden freigegeben)
  - Kindprozesse erben RCPARK_GPU_SLOT und belegen nichts zusaetzlich (kein Verklemmen Eltern/Kind)
  - Plaetze: RCPARK_GPU_SLOTS (Vorgabe 2; 10.11. gemessen: 2 gleichzeitig = fast doppelter Durchsatz, 3 = halber Durchsatz, L-KR30), Zulassung zusaetzlich nur bei >= RCPARK_GPU_FREI_MIB freiem VRAM (Vorgabe 1500)
  - RCPARK_GPU_SLOT=aus schaltet die Schlange ab (z. B. fuer Tests)
"""
import os, time, json, fcntl, atexit, subprocess

DIR = os.environ.get("RCPARK_GPU_SLOT_DIR", "/media/oem/scan/rc-park_kreis/gpu_slots")


def _hw():   # tools/haenger_waechter.py (07.12.2026: Warten sichtbar, Befund bei >= 15 min trotz freier GPU); -I setzt den Skriptordner nicht in sys.path
    import importlib.util
    sp = importlib.util.spec_from_file_location("haenger_waechter", os.path.join(os.path.dirname(os.path.abspath(__file__)), "haenger_waechter.py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m

def _frei_mib():
    try:
        return float(subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                                    capture_output=True, text=True, timeout=10).stdout.split()[0])
    except Exception:
        return 1e9

def _lebende():
    n = []
    for f in os.listdir(DIR):
        if not f.endswith(".slot"): continue
        pid = f[:-5]
        if pid.isdigit() and os.path.exists(f"/proc/{pid}"): n.append(pid)
        else:
            try: os.remove(os.path.join(DIR, f))
            except OSError: pass
    return n

def belegen(name="", max_warten=7200):
    if os.environ.get("RCPARK_GPU_SLOT"): return   # Elternprozess haelt schon einen Platz / abgeschaltet
    os.makedirs(DIR, exist_ok=True)
    plaetze = int(os.environ.get("RCPARK_GPU_SLOTS", "2")); frei_min = float(os.environ.get("RCPARK_GPU_FREI_MIB", "1500"))
    t0, gemeldet = time.time(), False
    while True:
        with open(os.path.join(DIR, "mutex.lock"), "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            belegt = _lebende()
            if len(belegt) < plaetze and (not belegt or _frei_mib() >= frei_min):
                p = os.path.join(DIR, f"{os.getpid()}.slot")
                json.dump({"name": name, "start": time.strftime("%H:%M:%S")}, open(p, "w"))
                os.environ["RCPARK_GPU_SLOT"] = str(os.getpid())
                atexit.register(lambda: os.path.exists(p) and os.remove(p))
                if gemeldet:
                    print(f"[gpu_slot] {name}: Platz nach {time.time() - t0:.0f} s Warten", flush=True)
                    try: _hw().fertig(f"{name or 'gpu_slot'}-{os.getpid()}", "gpu_slot")
                    except Exception: pass
                return
        if not gemeldet:
            print(f"[gpu_slot] {name}: warte auf GPU-Platz ({len(belegt)}/{plaetze} belegt)", flush=True); gemeldet = True
        try:   # 07.12.2026: Warten sichtbar machen (tools/haenger_waechter.py; Befund bei >= 15 min trotz freier GPU), hoechstens 1x je Minute
            if int(time.time() - t0) % 60 < 3: _hw().warte(f"{name or 'gpu_slot'}-{os.getpid()}", "gpu_slot", t0, 0, int(frei_min), f"GPU-Plaetze {len(belegt)}/{plaetze} belegt (pids {' '.join(belegt)})", pid=os.getpid(), eltern="")
        except Exception: pass
        if time.time() - t0 > max_warten:
            print(f"[gpu_slot] {name}: nach {max_warten} s ohne Platz - laufe trotzdem", flush=True); return
        time.sleep(3)


def versuchen(name="", frei_min=None):
    """07.12.2026 WEICHE (Hausregel "GPU frei -> GPU, sonst sofort CPU" statt warten): wie belegen(), aber OHNE Warten. -> True = Platz gehalten (bis
    Prozessende, wie belegen) bzw. Prozess haelt schon einen; False = alle Plaetze belegt oder < frei_min MiB VRAM frei (Vorgabe RCPARK_GPU_FREI_MIB 1500,
    anders als belegen() auch beim ersten Platz geprueft: fremde Jobs ohne Platz belegen ebenfalls VRAM) -> Aufrufer nimmt den CPU-Weg.
    RCPARK_GPU_SLOT gesetzt (Platz schon gehalten / Schlange aus) -> True. Test: tools/test_gpu_weiche.py."""
    if os.environ.get("RCPARK_GPU_SLOT"): return True
    os.makedirs(DIR, exist_ok=True)
    plaetze = int(os.environ.get("RCPARK_GPU_SLOTS", "2"))
    frei_min = float(os.environ.get("RCPARK_GPU_FREI_MIB", "1500")) if frei_min is None else float(frei_min)
    with open(os.path.join(DIR, "mutex.lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)                                       # Mutex nur fuer die Zaehlung (Millisekunden), nicht fuer den Platz
        belegt = _lebende()
        if len(belegt) >= plaetze or _frei_mib() < frei_min: return False
        p = os.path.join(DIR, f"{os.getpid()}.slot")
        json.dump({"name": name, "start": time.strftime("%H:%M:%S"), "weiche": True}, open(p, "w"))
        os.environ["RCPARK_GPU_SLOT"] = str(os.getpid())
        atexit.register(lambda: os.path.exists(p) and os.remove(p))
        return True
