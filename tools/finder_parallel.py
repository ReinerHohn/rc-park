#!/usr/bin/env python3
"""finder_parallel.py - FOTOSCHLEIFE DES ABWEICHUNGSFINDERS PARALLEL, BITGLEICH (18.12.2026, Plan P0-C Werkzeug-Beschleuniger).
Anlass: baseline1218 finder.log - Laden 34 s, SegFormer 20 s, dann 160 Fotos NACHEINANDER (1,2-2,9 s je Foto, ~266 s von 340 s), Prozess nutzte ~4,5 von
28 Kernen. Hier: Modell/Ray/Nachbarn/Seg einmal im Hauptprozess laden, dann N Worker per fork (copy-on-write, Modell nicht neu laden), je Worker
abweichungsfinder.foto_messen fuer einen Teil der Fotos; der Hauptprozess nimmt die Ergebnisse IN DER ALTEN FOTOREIHENFOLGE an.
BITGLEICH: foto_messen schreibt Modulzustand (RESTKARTE/RK_FOTOS/RK_C/REST/NACHBAR_*/ZEITV_PX/FOTO_CACHE_ZAEHLER). Der Worker leert ihn vor jedem Foto und
gibt den Beitrag dieses Fotos zurueck; der Hauptprozess addiert ihn in Fotoreihenfolge (je Zelle/Spalte genau eine Addition je Foto, wie seriell ->
gleiche Gleitkomma-Summen). Anderer Modulzustand, den foto_messen aendert, ist ein harter Fehler (Waechter _fingerabdruck), nie still.
GPU: der Fremdverdecker (wolke_verdeckung.Verdecker, CUDA) bleibt im Hauptprozess; Worker rufen zkarte/verdeckt per Pipe dort auf (gleiche GPU-Rechnung
wie seriell). Ein Worker-Fehler -> laute Zeile, Rest SERIELL im Hauptprozess (Ergebnis gleich, nur langsamer).
Schalter RCPARK_FINDER_PARALLEL: "0" = seriell (alter Weg), "auto"/"1"/leer = Worker nach Kernen + freiem RAM (RCPARK_RAM_MB der Job-Buchung bzw.
MemAvailable), Zahl >= 2 = so viele Worker. Wirksamkeit im Log: "BESCHLEUNIGER Finder: N Worker, Schleife X s statt ~Y s (Summe Einzelzeiten)".
Test: tools/test_abweichung_parallel.py (synthetisch: parallel == seriell, mit Verdecker-Pipe). Beweis echt: Logbuch/Bericht P0-C 18.12."""
import os, sys, time, traceback, threading, pickle

SCHALTER = "RCPARK_FINDER_PARALLEL"
STANDARD = "auto"       # Standard AN seit Bitgleich-Beweis 18.12. (finderpar1218: alt == seriell == 3 Worker); "0" = seriell
MAX_WORKER = 4          # A Speicher: Hauptprozess ~4-8 GB (631k Dreiecke + Infos aller Fotos), 15-GB-Rechner; Messung 18.12. siehe WORKER_MB
WORKER_MB = 1500        # B zusaetzlicher eigener Speicher (PSS) je Worker, gemessen 18.12. am Schwabentor (Render 1280 px + Foto-Cache), Puffer inkl.
RESERVE_MB = 2500       # B frei zu lassender Speicher (Hauptprozess waechst um die Infos aller Fotos, Pickle-Puffer)
ZUSTAND = ("RESTKARTE", "RK_FOTOS", "RK_C", "REST", "NACHBAR_PX", "NACHBAR_HIMMEL_PX", "NACHBAR_UNTER_DACH", "ZEITV_PX")
NICHT_ZUSTAND = ("_FC", "FOTO_CACHE_ZAEHLER")    # Cache (nur Tempo, Kopien) bzw. getrennt gezaehlt
VERD_RUFE = dict(n=0)   # Aufrufe des Verdeckers per Pipe (Hauptprozess-Faeden)
LETZTE = {}             # Bericht des letzten Laufs (Tests/Diagnose)


def _mem_mb(feld="MemAvailable"):
    try:
        for z in open("/proc/meminfo"):
            if z.startswith(feld + ":"): return int(z.split()[1]) // 1024
    except OSError: pass
    return None


def _eigen_mb():
    """(RSS, PSS, Spitze RSS) dieses Prozesses in MB (PSS teilt copy-on-write-Seiten fair auf die Prozesse)."""
    r = {}
    for d, k in (("/proc/self/status", ("VmRSS", "VmHWM")), ("/proc/self/smaps_rollup", ("Pss",))):
        try:
            for z in open(d):
                n = z.split(":")[0]
                if n in k: r[n] = int(z.split()[1]) // 1024
        except OSError: pass
    return r.get("VmRSS"), r.get("Pss"), r.get("VmHWM")


def worker_zahl(n_fotos, env=None):
    """-> (Worker, Grund). < 2 = seriell."""
    env = os.environ if env is None else env
    s = (env.get(SCHALTER) or STANDARD).strip().lower()
    if s in ("0", "aus", "nein", "seriell"): return 0, f"Schalter {SCHALTER}={s}"
    if s.isdigit() and int(s) >= 2: n, grund = int(s), f"Schalter {SCHALTER}={s}"
    else:
        kerne = os.cpu_count() or 2
        frei = _mem_mb()
        buch = env.get("RCPARK_RAM_MB")
        if buch and buch.isdigit():                       # Job-Buchung: Hauptprozess-RSS jetzt + Worker muessen hinein
            frei_b = int(buch) - (_eigen_mb()[0] or 0)
            frei = frei_b if frei is None else min(frei, frei_b)
        n_ram = MAX_WORKER if frei is None else max(0, (frei - RESERVE_MB) // WORKER_MB)
        n = int(min(MAX_WORKER, max(1, kerne // 4), n_ram))
        grund = f"auto: {kerne} Kerne, frei {frei} MB (Reserve {RESERVE_MB}, je Worker {WORKER_MB}) -> {n}"
    n = min(n, n_fotos)
    return (n if n >= 2 else 0), grund


def _fingerabdruck(AF):
    """Modulzustand ausser ZUSTAND/Cache: (id, Laenge) je Container - aendert foto_messen etwas anderes, waere die Parallelfassung nicht bitgleich."""
    fp = {}
    for k, v in vars(AF).items():
        if k in ZUSTAND or k in NICHT_ZUSTAND or k.startswith("__"): continue
        if isinstance(v, (dict, list, set)): fp[k] = (id(v), len(v))
    return fp


class _ZK:
    """Platzhalter fuer den GPU-Tensor zkarte im Worker: .cpu().numpy() wie torch, Rechnung bleibt im Hauptprozess."""
    def __init__(self, nr, arr): self.nr = nr; self.arr = arr
    def cpu(self): return self
    def numpy(self): return self.arr


class _VerdPipe:
    def __init__(self, conn): self.conn = conn
    def zkarte(self, *a, **k):
        self.conn.send(("zkarte", None, a, k)); r = self.conn.recv()
        if isinstance(r, BaseException): raise r
        return _ZK(*r)
    def verdeckt(self, zk, *a, **k):
        self.conn.send(("verdeckt", zk.nr, a, k)); r = self.conn.recv()
        if isinstance(r, BaseException): raise r
        return r


def _verd_dienst(VERD, conn, lock):
    """Hauptprozess-Faden je Worker: fuehrt zkarte/verdeckt auf dem echten Verdecker (GPU) aus."""
    zk = {}; n = 0
    while True:
        try: was, nr, a, k = conn.recv()
        except (EOFError, OSError): return
        try:
            with lock:
                VERD_RUFE["n"] += 1
                if was == "zkarte":
                    t = VERD.zkarte(*a, **k); n += 1; zk[n] = t
                    r = (n, t.cpu().numpy() if hasattr(t, "cpu") else t)
                else:
                    r = VERD.verdeckt(zk.pop(nr), *a, **k)
                    r = r.cpu().numpy() if hasattr(r, "cpu") else r
        except BaseException as ex: r = RuntimeError(f"Verdecker im Hauptprozess: {ex!r}")
        try: conn.send(r)
        except (EOFError, OSError): return


_W = {}                 # im Worker (per fork geerbt): AF, Fotos, Argumente


def _worker(wid, aufgaben, ergebnisse, conn):
    AF = _W["AF"]; kams = _W["kams"]; args = _W["args"]
    if AF.VERD is not None: AF.VERD = _VerdPipe(conn)
    fp0 = _fingerabdruck(AF)
    while True:
        i = aufgaben.get()
        if i is None: break
        for n in ZUSTAND: getattr(AF, n).clear()
        z0 = dict(AF.FOTO_CACHE_ZAEHLER); t = time.time(); err = None; r = None
        try: r = AF.foto_messen(kams[i], *args)
        except BaseException: err = traceback.format_exc()
        dt = time.time() - t
        fp = _fingerabdruck(AF)
        if err is None and fp != fp0:
            err = "foto_messen aenderte Modulzustand ausserhalb finder_parallel.ZUSTAND: " + ", ".join(sorted(k for k in set(fp) | set(fp0) if fp.get(k) != fp0.get(k)))
        delta = {n: getattr(AF, n) for n in ZUSTAND}
        zd = {k: AF.FOTO_CACHE_ZAEHLER[k] - z0.get(k, 0) for k in AF.FOTO_CACHE_ZAEHLER}
        # SOFORT serialisieren: Queue.put pickelt sonst spaeter im Feeder-Faden - dann ist der Zustand schon fuer das naechste Foto geleert
        try: ergebnisse.put(pickle.dumps((i, r, delta, zd, dt, err, wid, _eigen_mb()), protocol=pickle.HIGHEST_PROTOCOL))
        except BaseException: ergebnisse.put(pickle.dumps((i, None, {}, {}, dt, traceback.format_exc(), wid, _eigen_mb())))
    ergebnisse.put(("ende", wid, _eigen_mb()))


def anwenden(AF, delta, zd):
    """Beitrag eines Fotos in den Modulzustand des Hauptprozesses - Reihenfolge der Aufrufe = Fotoreihenfolge (bitgleich zu seriell)."""
    for key, z in delta.get("RESTKARTE", {}).items():
        g = AF.RESTKARTE.get(key)
        if g is None: g = AF.RESTKARTE[key] = [0.0, 0.0, 0.0, 0.0, 0.0, 0]
        for c in range(5): g[c] += z[c]
        g[5] += z[5]
    for key, s in delta.get("RK_FOTOS", {}).items(): AF.RK_FOTOS.setdefault(key, set()).update(s)
    AF.RK_C.update(delta.get("RK_C", {})); AF.REST.update(delta.get("REST", {}))
    AF.NACHBAR_PX.update(delta.get("NACHBAR_PX", {})); AF.NACHBAR_HIMMEL_PX.update(delta.get("NACHBAR_HIMMEL_PX", {}))
    AF.NACHBAR_UNTER_DACH.update(delta.get("NACHBAR_UNTER_DACH", set()))
    for el, d in delta.get("ZEITV_PX", {}).items():
        g = AF.ZEITV_PX.setdefault(el, {})
        for nr, v in d.items(): g[nr] = g.get(nr, 0) + v
    for k, v in zd.items(): AF.FOTO_CACHE_ZAEHLER[k] = AF.FOTO_CACHE_ZAEHLER.get(k, 0) + v


class Messer:
    """m = Messer(AF, fotos, args); je Foto in derselben Reihenfolge r, g = m(cam); m.ende() schreibt die Wirksamkeit.
    fotos = genau die Kameras, fuer die der Aufrufer foto_messen rufen wird (Reihenfolge!), args = foto_messen-Argumente nach cam."""

    def __init__(self, AF, fotos, args):
        self.AF, self.fotos, self.args = AF, list(fotos), tuple(args)
        VERD_RUFE["n"] = 0; self.pos = 0; self.puffer = {}; self.t0 = time.time(); self.t_einzel = 0.0; self.seriell_ab = None; self.fehler = None
        self.n, self.grund = worker_zahl(len(self.fotos)); self.speicher = {}; self.par = False
        if self.n >= 2:
            try: self._start()
            except Exception as ex:
                print(f"  BESCHLEUNIGER Finder: Start der Worker fehlgeschlagen ({ex!r}) - SERIELL", flush=True); self._stopp(); self.n = 0
        if not self.par: print(f"  BESCHLEUNIGER Finder: seriell ({self.grund})", flush=True)

    def _start(self):
        import multiprocessing as mp
        ctx = mp.get_context("fork")
        _W.update(AF=self.AF, kams=self.fotos, args=self.args)
        self.aufgaben = ctx.Queue(); self.ergebnisse = ctx.Queue(); self.procs = []; self.conns = []; self.faeden = []
        for w in range(self.n):                                       # erst forken (kein Queue-Faden im Elternprozess), dann Aufgaben
            a, b = ctx.Pipe(); p = ctx.Process(target=_worker, args=(w, self.aufgaben, self.ergebnisse, b), daemon=True); p.start(); b.close()
            self.procs.append(p); self.conns.append(a)
        for i in range(len(self.fotos)): self.aufgaben.put(i)
        for _ in range(self.n): self.aufgaben.put(None)
        self.par = True
        if self.AF.VERD is not None:
            lock = threading.Lock()
            for a in self.conns:
                f = threading.Thread(target=_verd_dienst, args=(self.AF.VERD, a, lock), daemon=True); f.start(); self.faeden.append(f)
        print(f"  BESCHLEUNIGER Finder: {self.n} Worker (fork) fuer {len(self.fotos)} Fotos ({self.grund})", flush=True)

    def _stopp(self):
        for p in getattr(self, "procs", []):
            if p.is_alive(): p.terminate()
        for p in getattr(self, "procs", []): p.join(5)
        for c in getattr(self, "conns", []):
            try: c.close()
            except OSError: pass
        self.par = False

    def _holen(self):
        import queue
        while self.pos not in self.puffer:
            try: x = self.ergebnisse.get(timeout=10)
            except queue.Empty:
                tot = [p for p in self.procs if p.exitcode not in (None, 0)]
                if tot: raise RuntimeError(f"Worker beendet (exitcode {[p.exitcode for p in tot]}, z. B. Speicher)")
                continue
            if isinstance(x, bytes): x = pickle.loads(x)
            if x[0] == "ende": self.speicher[x[1]] = x[2]; continue
            i, r, delta, zd, dt, err, wid, mb = x
            self.speicher[wid] = mb; self.puffer[i] = (r, delta, zd, dt, err)
        return self.puffer.pop(self.pos)

    def __call__(self, cam):
        AF = self.AF
        if self.par:
            if cam is not self.fotos[self.pos]: raise RuntimeError(f"Fotoreihenfolge: erwartet {self.fotos[self.pos]['nr']}, Aufruf {cam['nr']}")
            try:
                r, delta, zd, dt, err = self._holen()
                if err: raise RuntimeError(err.strip().splitlines()[-1] if "Modulzustand" not in err else err)
            except RuntimeError as ex:
                if "Modulzustand" in str(ex): self._stopp(); raise
                self.fehler = str(ex)[:300]; self.seriell_ab = self.pos; self._stopp()
                print(f"  WARNUNG BESCHLEUNIGER Finder: {self.fehler} - ab Foto {self.pos + 1}/{len(self.fotos)} SERIELL im Hauptprozess (Ergebnis gleich)", flush=True)
            else:
                self.pos += 1; self.t_einzel += dt; anwenden(AF, delta, zd); return r
        t = time.time(); r = AF.foto_messen(cam, *self.args); self.t_einzel += time.time() - t; self.pos += 1
        return r

    def ende(self):
        """Worker beenden, Wirksamkeit melden (Zahl im Lauf)."""
        if self.par:
            try:
                ende = time.time() + 30
                while len(self.speicher) < self.n and time.time() < ende:
                    try: x = self.ergebnisse.get(timeout=2)
                    except Exception: break
                    if x[0] == "ende": self.speicher[x[1]] = x[2]
            finally: self._stopp()
        dt = time.time() - self.t0; hm = _eigen_mb()
        sp = {w: v for w, v in self.speicher.items() if v}
        pss = sum((v[1] or 0) for v in sp.values())
        LETZTE.clear(); LETZTE.update(worker=self.n if self.seriell_ab is None else 0, fotos=len(self.fotos), schleife_s=round(dt, 1), einzel_s=round(self.t_einzel, 1),
                                      seriell_ab=self.seriell_ab, fehler=self.fehler, worker_mb={w: dict(rss=v[0], pss=v[1], spitze_rss=v[2]) for w, v in sp.items()},
                                      haupt_mb=dict(rss=hm[0], pss=hm[1], spitze_rss=hm[2]), verd_rufe=VERD_RUFE["n"])
        if self.n >= 2:
            print(f"  BESCHLEUNIGER Finder: {self.n} Worker, Schleife {dt:.0f} s statt ~{self.t_einzel:.0f} s (Summe Einzelzeiten), Faktor "
                  f"{self.t_einzel / max(dt, 1e-6):.1f}" + (f", ab Foto {self.seriell_ab + 1} SERIELL ({self.fehler})" if self.seriell_ab is not None else "")
                  + f"; Speicher Worker PSS {pss} MB gesamt, je Worker Spitze RSS {[v[2] for v in sp.values()]} MB, Hauptprozess RSS {hm[0]} MB (Spitze {hm[2]})", flush=True)
        else:
            print(f"  BESCHLEUNIGER Finder: seriell, Schleife {dt:.0f} s ({self.grund})", flush=True)
        return LETZTE
