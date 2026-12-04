#!/usr/bin/env python3
"""test_foto_diff_batch_oom.py - Befund KET73 (04.12.2026): foto_diff_batch (Raster, 2 Faeden) lieferte bei 2500-MiB-Kettenbuchung
(Deckel 2200 MiB per set_per_process_memory_fraction) fuer 6-11 von 20 Fotos 'CUDA out of memory' bei 5 GiB freier Karte, wechselnde Fotos
-> konvergenz nicht reproduzierbar (rc 0 <-> rc 4 'Messfehler grob 11/20'). Klasse: (a) render_kern bemass den Rasterblock nach dem freien
Speicher der KARTE (mem_get_info), nicht nach dem eigenen Deckel; (b) zwei Fotos teilen den Deckel, die OOM-Wiederholung lief neben dem
anderen Foto weiter (8 s Pause aendern nichts) -> Foto still als Fehler.
Synthetisch, OHNE GPU und ohne torch-Import (Attrappen fuer torch/render_kern/foto_diff/fehlteile_finden), < 5 s:
  1. Zwei Fotos passen einzeln, aber nicht zusammen unter den Deckel -> JEDES Foto liefert einen Wert (Wiederholung ALLEIN), laut vermerkt.
  2. Ein Foto passt auch allein nicht -> Fehler mit 'allein' + laute FEHLER-Zeile mit Deckel, Rest liefert Werte, kein Haenger.
  3. Andere Fehler (ValueError) werden NICHT wiederholt; Punktmodus unveraendert (kein Deckel, keine Wiederholung).
  4. render_kern.frei_vram: freier Speicher = min(Karte frei, eigener Deckel - belegt).
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_foto_diff_batch_oom.py   (rc 0 = gruen)"""
import sys, os, io, json, types, time, tempfile, threading, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
SCHLAF = time.sleep; fehler = []


def pruef(ok, text):
    print(("OK   " if ok else "ROT  ") + text)
    if not ok: fehler.append(text)


class OutOfMemoryError(RuntimeError): pass        # Name wie torch.cuda.OutOfMemoryError


class GPU:
    """Attrappe: ein Prozess-Deckel (Anteil * gesamt); jedes Foto belegt 'bedarf' MiB fuer 'dauer' s."""
    def __init__(self, gesamt=7802.0): self.gesamt = gesamt; self.anteil = 1.0; self.belegt = 0.0; self.lock = threading.Lock(); self.aufrufe = {}
    def deckel(self): return self.anteil * self.gesamt


def attrappen(gpu, bedarf, dauer=0.12):
    cuda = types.SimpleNamespace(OutOfMemoryError=OutOfMemoryError, empty_cache=lambda: None, is_available=lambda: True,
                                 get_device_properties=lambda i: types.SimpleNamespace(total_memory=int(gpu.gesamt * 2**20)),
                                 set_per_process_memory_fraction=lambda x, *a: setattr(gpu, "anteil", x),
                                 get_per_process_memory_fraction=lambda *a: gpu.anteil,
                                 memory_allocated=lambda *a: int(gpu.belegt * 2**20), mem_get_info=lambda *a: (int(5.4 * 2**30), int(gpu.gesamt * 2**20)))
    torch = types.ModuleType("torch"); torch.cuda = cuda
    rk = types.ModuleType("render_kern"); rk._T = None
    ff = types.ModuleType("fehlteile_finden"); ff.k_datei = lambda objp, obj, root, nr: None
    fd = types.ModuleType("foto_diff")
    def main(argv):
        nr = argv[1]; b = bedarf(nr)
        with gpu.lock:
            gpu.aufrufe[nr] = gpu.aufrufe.get(nr, 0) + 1
            if nr.startswith("kaputt"): raise ValueError("kein OOM")
            if gpu.belegt + b > gpu.deckel(): raise OutOfMemoryError(f"CUDA out of memory (Attrappe {nr}: {gpu.belegt:.0f}+{b:.0f} > {gpu.deckel():.0f} MiB)")
            gpu.belegt += b
        try: SCHLAF(dauer); return dict(kosten_lr=0.5, modellkanten_px=100, versatz=dict(versatz_m=0.1))
        finally:
            with gpu.lock: gpu.belegt -= b
    fd.main = main
    return dict(torch=torch, render_kern=rk, fehlteile_finden=ff, foto_diff=fd)


def lauf_mit(gpu, bedarf, fotos, aus, env_mb="2500", modus="raster"):
    alt = {k: sys.modules.get(k) for k in ("torch", "render_kern", "fehlteile_finden", "foto_diff", "foto_diff_batch")}
    sys.modules.update(attrappen(gpu, bedarf)); sys.modules.pop("foto_diff_batch", None)
    env_alt = {k: os.environ.get(k) for k in ("RCPARK_GPU_MB", "JOB_GPU_MB", "FD_RASTER", "PYTORCH_CUDA_ALLOC_CONF", "CUDA_VISIBLE_DEVICES", "FD_GPU")}
    os.environ["RCPARK_GPU_MB"] = env_mb; os.environ.pop("JOB_GPU_MB", None)
    try:
        import foto_diff_batch as FDB
        FDB.time = types.SimpleNamespace(time=time.time, sleep=lambda s: None)     # Pausen der Wiederholung im Test nicht abwarten
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            erg = FDB.lauf(["obj.json", "--aus", aus, "--stl", "m=x.stl", "--fotos", ",".join(fotos), "--modus", modus, "--threads", "2"])
        return erg, buf.getvalue()
    finally:
        for k, v in alt.items():
            if v is None: sys.modules.pop(k, None)
            else: sys.modules[k] = v
        for k, v in env_alt.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v


t0 = time.time()
with tempfile.TemporaryDirectory() as tmp:
    # 1. Deckel 2200 MiB, je Foto 1300 MiB: allein passt es, zwei zugleich nicht (wie 1204a: 'Tried to allocate 32 MiB' bei 5 GiB freier Karte)
    gpu = GPU(); fotos = [f"f{i:02d}" for i in range(7)]
    erg, out = lauf_mit(gpu, lambda nr: 1300.0, fotos, os.path.join(tmp, "a"))
    ohne = sorted(k for k, v in erg.items() if "fehler" in v)
    pruef(not ohne, f"1. jedes Foto liefert einen Wert, obwohl zwei Fotos zusammen den Deckel sprengen (ohne Wert: {ohne or 'keins'})")
    wied = [k for k, v in erg.items() if v.get("wiederholt")]
    pruef(all(erg[k].get("kosten_lr") == 0.5 for k in erg), "1. Werte gleich dem Einzellauf (kosten_lr 0,5 je Foto)")
    pruef(bool(wied) and "allein wiederholt" in out, f"1. Wiederholung ALLEIN laut gemeldet und im Ergebnis vermerkt ({len(wied)} Fotos, Zeile {'da' if 'allein wiederholt' in out else 'fehlt'})")
    be = json.load(open(os.path.join(tmp, "a", "batch_ergebnis.json")))
    pruef(be.get("n") == 7 and len(be.get("ergebnisse", {})) == 7, "1. batch_ergebnis.json vollstaendig")

    # 2. ein Foto braucht 2600 MiB > Deckel 2200: auch allein OOM -> Fehler mit 'allein', laute Zeile mit Deckel, Rest hat Werte
    gpu = GPU(); fotos = ["f00", "gross", "f02", "f03"]
    erg, out = lauf_mit(gpu, lambda nr: 2600.0 if nr == "gross" else 1300.0, fotos, os.path.join(tmp, "b"))
    fg = erg.get("m|gross", {}).get("fehler", "")
    pruef("allein" in fg, f"2. zu grosses Foto: Fehler sagt 'auch allein' (Fehler: {fg[:90]!r})")
    pruef(any(z.startswith("FEHLER") and "gross" in z and "Deckel" in z for z in out.splitlines()), "2. laute FEHLER-Zeile nennt Foto und Deckel")
    pruef(all("fehler" not in erg[f"m|{n}"] for n in ("f00", "f02", "f03")), "2. uebrige Fotos liefern Werte")

    # 3. andere Fehler nicht wiederholen
    gpu = GPU(); erg, out = lauf_mit(gpu, lambda nr: 100.0, ["f00", "kaputt1"], os.path.join(tmp, "c"))
    pruef(gpu.aufrufe.get("kaputt1") == 1 and "ValueError" in erg["m|kaputt1"].get("fehler", ""), f"3. ValueError genau einmal versucht ({gpu.aufrufe.get('kaputt1')}x), als Fehler vermerkt")

    # 3b. Punktmodus unveraendert: kein Deckel, keine Wiederholung, Werte da
    gpu = GPU(); erg, out = lauf_mit(gpu, lambda nr: 0.0, ["f00", "f01", "f02"], os.path.join(tmp, "d"), modus="punkt")
    pruef(len(erg) == 3 and all(v.get("kosten_lr") == 0.5 and "wiederholt" not in v for v in erg.values()) and gpu.anteil == 1.0, "3b. Punktmodus: 3 Werte, kein Deckel gesetzt")

# 4. render_kern: Rasterblock nach eigenem Deckel, nicht nach freier Karte
sys.modules.pop("render_kern", None); import render_kern as RK
gpu = GPU(); gpu.anteil = 2200 / gpu.gesamt; gpu.belegt = 300.0; T = attrappen(gpu, lambda nr: 0)["torch"]
f = getattr(RK, "frei_vram", None)
w = f(T) / 2**20 if f else None
pruef(w is not None and abs(w - 1900) < 1, f"4. render_kern.frei_vram = Deckel 2200 - belegt 300 = 1900 MiB statt Karte frei 5530 MiB (ist {w})")
gpu.anteil = 1.0; gpu.belegt = 0.0
w = f(T) / 2**20 if f else None
pruef(w is not None and abs(w - 5.4 * 1024) < 1, f"4. ohne Deckel unveraendert = Karte frei 5530 MiB (ist {w})")

dt = time.time() - t0
pruef(dt < 5, f"Laufzeit {dt:.1f} s < 5 s")
print(f"test_foto_diff_batch_oom: {'GRUEN' if not fehler else f'ROT ({len(fehler)} Fehler)'}")
sys.exit(1 if fehler else 0)
