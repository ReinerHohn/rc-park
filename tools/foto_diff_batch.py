#!/usr/bin/env python3
"""foto_diff_batch.py - foto_diff fuer MEHRERE Fotos (und optional mehrere Kameravarianten / Netze) in EINEM Prozess (Register BS8).
  venv-seg/bin/python -I tools/foto_diff_batch.py modelle/<obj>/objekt.json --aus DIR --stl NAME=pfad.stl [--stl ...] --fotos 000,004,... \
      [--maske-dir DIR (<nr>.png) | --maske-muster 'DIR/{nr}.png'] [--modus punkt|raster] [--threads 3] [--k-ordner NAME=DIR ...] [--fd-arg=--glaettung=0.18]
Aenderungen gegenueber 'foto_diff.py je Foto als eigener Prozess' (foto_diff.py selbst bleibt UNVERAENDERT, wird importiert, main() je Foto aufgerufen -> gleiche Rechnung):
  - Importe/Netz/Oberflaechen-Stichprobe EINMAL je Prozess (foto_diff._NETZ), optional zusaetzlich auf Platte (--punkte-cache = FD_PUNKTE_DIR, bitgleich, Saat 0) -> naechster Prozess spart 4-5 s.
  - Punktmodus: torch wird NICHT importiert (render_kern._T = False; entspricht CUDA_VISIBLE_DEVICES='' ohne den 8-s-Import).
  - Fotos laufen in --threads Faeden (Punktmodus: CPU-Schritte ueberlappen; Raster: GPU-Raster des einen Fotos laeuft waehrend CPU-Schritte (Kosten, Distanzen) des anderen).
  - Raster: VRAM-Deckel per torch.cuda.set_per_process_memory_fraction aus JOB_GPU_MB, sonst Job-Buchung RCPARK_GPU_MB - 300 (vram_deckel_mb; ohne beides 1500 MiB).
    CUDA-OOM eines Fotos im geteilten Lauf -> dasselbe Foto ALLEIN wiederholt (GpuTor; Vermerk 'wiederholt' im Ergebnis, HINWEIS-Zeile); auch allein OOM ->
    FEHLER-Zeile mit Deckel + Fehler 'auch allein' (Werkzeugfehler, nie still). Rasterblock nach eigenem Deckel (render_kern.frei_vram), nicht nach freier Karte.
  - Kameravarianten: --k-ordner NAME=DIR: DIR/messprotokoll/K-<nr>.json ersetzt die K-Datei (sonst Original); Ausgabe je Variante in eigenem Ordner.
Ausgabe: <aus>/<name>/<nr>/foto_diff_<nr>.json (+ jpg) - dieselben Felder wie foto_diff (kosten_lr, versatz, modellkanten_px ...) wie modell_wettbewerb p2/<kandidat>/<nr>.
Zusammenfassung: <aus>/batch_ergebnis.json (name|nr -> kosten_lr, modellkanten_px, sek)."""
import sys, os, json, time, threading, argparse
TOOLS = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, TOOLS)


class GpuTor:
    """Raster: Fotos laufen in Faeden GETEILT unter EINEM Prozess-Deckel; ein Foto mit CUDA-OOM wird ALLEIN wiederholt (neue Fotos warten,
    laufende werden fertig, Speicher geleert). 04.12.2026 (Befund KET73, Kette 1204a): die alte Wiederholung (3x, 8 s Pause) lief NEBEN dem
    anderen Foto weiter -> 10 von 20 Fotos still 'Messfehler', wechselnde Fotos je Lauf, konvergenz nicht reproduzierbar."""
    def __init__(self): self.c = threading.Condition(); self.aktiv = 0; self.allein = False
    def __enter__(self):                                                                    # geteilt
        with self.c: self.c.wait_for(lambda: not self.allein); self.aktiv += 1
    def __exit__(self, *a):
        with self.c: self.aktiv -= 1; self.c.notify_all()
    def exklusiv(self, fn):
        with self.c:
            self.c.wait_for(lambda: not self.allein); self.allein = True                     # keine neuen Fotos mehr
            self.c.wait_for(lambda: self.aktiv == 0)                                          # laufende fertig
        try: return fn()
        finally:
            with self.c: self.allein = False; self.c.notify_all()


def _ist_oom(ex): return "OutOfMemory" in type(ex).__name__ or "out of memory" in str(ex).lower()   # wie fassade_ortho._ist_oom


class DeckelOutOfMemoryError(MemoryError):
    """Foto passt auch ALLEIN nicht unter den VRAM-Deckel (Name enthaelt 'OutOfMemory' wie torch, fuer Aufrufer, die danach suchen)."""


def _leeren():
    import gc; gc.collect()
    try:
        import torch; torch.cuda.empty_cache()
    except Exception: pass


def _mit_wiederholung(fn, argv_, modus, tor=None, deckel_mb=None, n_allein=2, pause=8.0):
    """Ein Foto messen -> (Ergebnis, Vermerk). Raster + CUDA-OOM im geteilten Lauf -> ALLEIN wiederholen (bis n_allein-mal, Pause nur fuer
    fremde Last auf der Karte), laut gemeldet; scheitert es auch allein, OOM mit 'auch allein ... Deckel' weiterreichen. Rechnung selbst unveraendert."""
    if modus != "raster": return fn(argv_), None
    tor = tor or GpuTor(); nr = argv_[1] if len(argv_) > 1 else "?"
    try:
        with tor: return fn(argv_), None
    except BaseException as ex:
        if not _ist_oom(ex): raise
        grund = (str(ex).splitlines() or [type(ex).__name__])[0][:100]
    print(f"HINWEIS foto_diff_batch: {nr} CUDA-OOM im geteilten Lauf ({grund}) -> allein wiederholt (VRAM-Deckel {deckel_mb or 0:.0f} MiB)", flush=True)
    for i in range(n_allein):
        def einmal():
            _leeren(); return fn(argv_)
        try: return tor.exklusiv(einmal), f"allein nach OOM (Versuch {i + 1})"
        except BaseException as ex:
            if not _ist_oom(ex): raise
            grund = (str(ex).splitlines() or [type(ex).__name__])[0][:100]
        _leeren()
        if i < n_allein - 1: time.sleep(pause)
    print(f"FEHLER foto_diff_batch: {nr} CUDA-OOM auch ALLEIN ({n_allein}x) unter VRAM-Deckel {deckel_mb or 0:.0f} MiB - Buchung (JOB_GPU_MB/RCPARK_GPU_MB) "
          f"zu klein fuer dieses Foto, Werkzeugfehler, kein Datenbefund", flush=True)
    raise DeckelOutOfMemoryError(f"CUDA-OOM auch allein unter Deckel {deckel_mb or 0:.0f} MiB: {grund}")


def vram_deckel_mb(env):
    """VRAM-Deckel des Rastermodus in MiB: JOB_GPU_MB (ausdruecklich), sonst die Job-Buchung RCPARK_GPU_MB (tools/job_start.sh) minus ~300 MiB Treiber-Grundlast
    (wie fassade_ortho.gpu_budget_mb), mindestens 1000; ohne beides 1500 (Wert bis 24.11.).
    24.11.2026 (Kette 1122zb, Stufe konvergenz): Kette gebucht mit RCPARK_GPU_MB=6000, JOB_GPU_MB nicht gesetzt -> Deckel 1500 MiB; alle 20 Fotos des
    Fotosatzes 'CUDA out of memory' bei 6 GiB freier Karte (je 3 Versuche mit 8 s Pause), grobes F1 'kein Beleg (Datendecke -> Fotoauftrag)' auf allen Seiten."""
    j = env.get("JOB_GPU_MB")
    if j: return float(j)
    b = int(float(env.get("RCPARK_GPU_MB") or 0))
    return float(max(1000, b - 300)) if b > 0 else 1500.0


def lauf(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--aus", required=True)
    ap.add_argument("--stl", action="append", required=True, help="NAME=pfad.stl (mehrfach)"); ap.add_argument("--fotos", required=True)
    ap.add_argument("--maske-dir"); ap.add_argument("--maske-muster"); ap.add_argument("--modus", choices=["punkt", "raster"], default="punkt")
    ap.add_argument("--threads", type=int, default=3); ap.add_argument("--k-ordner", action="append", default=[]); ap.add_argument("--punkte-cache")
    ap.add_argument("--fd-arg", action="append", default=[]); a = ap.parse_args(argv)
    if a.modus == "punkt":
        os.environ["FD_RASTER"] = "0"; os.environ.pop("FD_GPU", None); os.environ["CUDA_VISIBLE_DEVICES"] = ""
    else:
        os.environ["FD_RASTER"] = "1"; os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    if a.punkte_cache and a.modus == "punkt": os.environ["FD_PUNKTE_DIR"] = a.punkte_cache
    import render_kern as RK; mb = None                                                        # mb = VRAM-Deckel (nur Raster)
    if a.modus == "punkt": RK._T = False                                                       # kein torch-Import im Punktmodus (gleiches Verhalten wie ohne CUDA)
    else:
        import torch; mb = vram_deckel_mb(os.environ); tot = torch.cuda.get_device_properties(0).total_memory / 2**20
        torch.cuda.set_per_process_memory_fraction(min(1.0, mb / tot))
        import vram_profil; vram_profil.start("foto_diff_batch")                                 # 05.12.2026: echte Spitze -> RCPARK_VRAM_PROFIL (nie stdout)
    import fehlteile_finden as FF, foto_diff as FD
    tl = threading.local(); orig_k = FF.k_datei; kdirs = dict(k.split("=", 1) for k in a.k_ordner)
    def k_datei(objp, obj, root, nr):                                                           # Kameravariante je Faden
        d = getattr(tl, "kdir", None)
        if d:
            p = os.path.join(d, "messprotokoll", f"K-{nr}.json")
            if os.path.exists(p): return p
        return orig_k(objp, obj, root, nr)
    FF.k_datei = k_datei
    stls = [s.split("=", 1) for s in a.stl]; fotos = a.fotos.split(","); varianten = [("", None)] if not kdirs else list(kdirs.items())
    aufg = [(n, p, nr, vn, vd) for (n, p) in stls for (vn, vd) in varianten for nr in fotos]
    erg = {}; lock = threading.Lock(); it = iter(aufg)
    def maske(nr): return a.maske_muster.format(nr=nr) if a.maske_muster else (os.path.join(a.maske_dir, nr + ".png") if a.maske_dir else None)
    tor = GpuTor()
    def messen(t):                                                                              # EINE Stelle fuer Warmlauf und Faeden
        n, p, nr, vn, vd = t; tl.kdir = vd; name = n + (("@" + vn) if vn else ""); out = os.path.join(a.aus, name, nr); t0 = time.time()
        argv_ = [a.objekt, nr, "--stl", p, "--aus", out] + (["--bewertung-maske", maske(nr)] if maske(nr) else []) + a.fd_arg
        try: e, vermerk = _mit_wiederholung(FD.main, argv_, a.modus, tor, mb)
        except BaseException as ex:                                                              # z. B. OOM auch allein: Aufgabe als Fehler vermerken, Rest laeuft weiter
            with lock: erg[f"{name}|{nr}"] = dict(fehler=type(ex).__name__ + ": " + str(ex)[:160])
            _leeren(); return
        z = dict(kosten_lr=e.get("kosten_lr"), modellkanten_px=e.get("modellkanten_px"), versatz_m=(e.get("versatz") or {}).get("versatz_m"), sek=round(time.time() - t0, 2))
        if vermerk: z["wiederholt"] = vermerk
        with lock: erg[f"{name}|{nr}"] = z
    def arbeiter():
        while True:
            with lock:
                t = next(it, None)
            if t is None: return
            messen(t)
    # erste Aufgabe allein (Netz-Stichprobe/Importe einmal), danach parallel
    t0 = time.time()   # Warmlauf = erste Aufgabe allein (Importe/Stichprobe einmal, kein _NETZ.clear()-Wettlauf), Rest im Faden-Pool
    it = iter(aufg); messen(next(it))
    ths = [threading.Thread(target=arbeiter) for _ in range(max(1, a.threads))]
    [t.start() for t in ths]; [t.join() for t in ths]
    gesamt = round(time.time() - t0, 2); os.makedirs(a.aus, exist_ok=True)
    json.dump(dict(gesamt_sek=gesamt, n=len(aufg), modus=a.modus, threads=a.threads, ergebnisse=erg), open(os.path.join(a.aus, "batch_ergebnis.json"), "w"), indent=1)
    print(f"foto_diff_batch: {len(aufg)} Aufgaben in {gesamt} s ({gesamt / len(aufg):.2f} s je Foto)")
    fe = [k for k, v in erg.items() if "fehler" in v]
    wd = [k for k, v in erg.items() if v.get("wiederholt")]
    if wd: print(f"HINWEIS foto_diff_batch: {len(wd)} von {len(aufg)} Aufgaben nach CUDA-OOM allein wiederholt (Wert gleich, nur langsamer) - VRAM-Deckel {mb:.0f} MiB fuer {a.threads} Faeden knapp")
    if fe: print(f"FEHLER foto_diff_batch: {len(fe)} von {len(aufg)} Aufgaben ohne Ergebnis (z. B. {fe[0]}: {erg[fe[0]]['fehler'][:90]})" + (f" - VRAM-Deckel {mb:.0f} MiB (JOB_GPU_MB/RCPARK_GPU_MB)" if a.modus == "raster" else ""))
    return erg


if __name__ == "__main__":
    e_ = lauf(); sys.exit(2 if e_ and all("fehler" in v for v in e_.values()) else 0)      # 24.11.2026: alle Aufgaben gescheitert (1122zb: 20/20 OOM) lief mit rc 0
