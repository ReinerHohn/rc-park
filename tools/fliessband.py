#!/usr/bin/env python3
"""fliessband.py - FLIESSBAND der Gesamtkette: Mess-Tore, die nichts mehr am Bau steuern, laufen auf einem SCHNAPPSCHUSS als Nebenprozess, waehrend die Kette
weiterlaeuft (01.12.2026, Nutzer wiederholt: "GPU und CPU sollen dauernd gleichzeitig Arbeit haben"; Spec Doku/projekt/pipeline/planer.md 'steuert_bau').
Synonyme: Fliessband, Nebenprozess, Hintergrund-Tor, Schnappschuss, Tor nebenher, CPU-Bau / GPU-Messung.
Verwandt/Vorlaeufer: tools/stufen_parallel.py (Gruppen nebeneinander, BLOCKIEREND; _Weiche, nachreichen, bedarf, budget, oom_in - wiederverwendet),
tools/ablaufplaner.py (steuert_bau aus der Datei-Spur, Simulation fliessband_simulieren = dieselbe Regel), tools/datei_spur.py (Lesemenge des Nebenprozesses),
tools/stufen_cache.py frische_schluessel (Inhalt der Schnappschuss-Quellen), tools/lauf_bitgleich.py (Beleg: gleiche Ausgaben wie linear).

Schalter (01.12.2026 STANDARD AN, Nutzer: "in Kette 1201c drin"): RCPARK_PLANER=0 oder RCPARK_FLIESSBAND=0 schaltet ab; RCPARK_FLIESSBAND=1 erzwingt an.
Beleg Bitgleich: tools/test_planer_schalter.py (Dummy-Kurzkette linear vs Fliessband, lauf_bitgleich rc 0); voller Bitgleich-Lauf Schwabentor (kette_probe_ns fbB gegen fbA) OFFEN. Aus, wenn RCPARK_STUFEN_SPUR=1 (Messlauf, strace kann
nicht verschachteln) oder strace fehlt (ohne Lesemenge keine Frische-Pruefung). 04.12.2026: RCPARK_STUFEN_PARALLEL=1 schaltet NICHT mehr alles ab (vorher
schlossen sich beide Beschleuniger aus, Lauf 1204f): nur Stufen, die laut Graph der Parallelgruppen (stufen_parallel.GRAPH/graph_eintrag) in einer Gruppe laufen,
nimmt das Fliessband/Vorziehen aus (parallelgruppe(); sonst liefen sie doppelt); eine Gruppe, die neben Nebenprozessen startet, wartet per vor_gruppe() bis die
Summe ins Budget passt. Test tools/test_fliessband_parallel.py.
ABLAUF je Tor:
  starten()   an einer Stelle NACH der letzten Stufe, deren Ausgaben das Tor liest (Beleg Spur spurA, ablaufplaner steuert_bau). Schnappschuss-Ordner
              (pfade.arbeits_wurzel): 'ein' = Kopie (STL), 'aus' = Ausgaben gehen in den Schnappschuss (vorhandene vorab kopiert: Lesen-vor-Schreiben,
              z. B. konvergenz.jsonl). Start nur mit GEMESSENEM Bedarf (stufen_parallel.bedarf) und VRAM <= min(Kettenbuchung RCPARK_GPU_MB, 6500).
              Der Nebenprozess laeuft unter strace (datei_spur) -> echte Lesemenge.
  vor_stufe() von gesamtkette.lauf() vor JEDER Stufe des Hauptfadens: Stufe ungemessen ODER VRAM/RAM-Summe ueber Budget -> erst auf den Nebenprozess warten
              (29.11. OOM bestand_tor 5055 + konvergenz 4439 MiB darf nie wieder passieren).
  einsammeln() an der ALTEN Stelle des Tors: warten; VERWORFEN (-> Aufrufer rechnet das Tor wie bisher im Hauptfaden, Urteil geht nie verloren) wenn
              Nebenprozess abgestuerzt/OOM, Frische-Schluessel der Quellen anders, oder eine gelesene Datei/ein gelisteter Ordner nach dem Start geaendert
              (bzw. eine gesuchte Datei neu da) ist. Sonst: geaenderte/neue Ausgaben aus dem Schnappschuss an die echten Pfade (Schnappschuss-Pfade in
              Text-Ausgaben zurueckgebildet), stdout/Teil-Log/Bericht-Eintraege an DIESER Stelle (gleiche Reihenfolge wie linear) -> (t_start, (rc, ausgabe)).
              Der Aufrufer wertet wie bisher aus (gleicher Code) -> rot bleibt rot, nichts wird verspaetet gruen.
  beenden()   im Abschluss der Kette: nicht eingesammelte Nebenprozesse abwarten und VERWERFEN (linear haette das Tor gar nicht gerechnet).
Bericht: Notizen 'parallel_fliessband_<tor>' (lauf_bitgleich ignoriert parallel_*). ANNAHME: Aenderungen unter tools/ und .git waehrend des Laufs zaehlen
nicht als 'veraltet' (Code-Stand, kein Kettendatum); fluechtige Ordner (Temp, GPU-Warteschlange) ebenso.
06.12.2026 Frische (Befund Doppelrechnung): mtime ist nur Ausloeser; harmlos = Ordner nur gestatet und weiter Ordner, oder gleicher Inhalt wie direkt vor dem Start
(Abdruck der im Vorlauf gelernten Lesemenge, RCPARK_FLIESSBAND_ABDRUCK); Pfade ueber datei_spur.kanonisch (Symlink-Schreibweisen vereint).
Test: tools/test_fliessband.py. Nur Standardbibliothek.
"""
import os, io, sys, json, time, shutil, hashlib, tempfile, threading
import stat as _stat_mod

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import stufen_parallel as SPa

SCHALTER = "RCPARK_FLIESSBAND"
PLANER = "RCPARK_PLANER"       # 01.12.2026 Hauptschalter Ablaufplaner (Standard AN, 0 = aus); RCPARK_FLIESSBAND explizit gesetzt gewinnt
VRAM_GRENZE_MB = 6500          # Spec planer.md / CLAUDE.md: VRAM-Summe <= 6500 MiB je Kettenbuchung (7000 Rechnergrenze - 500 Reserve)
TEXT_ENDUNGEN = (".json", ".jsonl", ".md", ".txt", ".csv", ".html")
_LAUFEND = {}                  # name -> Paket (gestartet, noch nicht eingesammelt)
ABDRUCK = "RCPARK_FLIESSBAND_ABDRUCK"   # 06.12.2026 Ordner der gelernten Lesemengen je Tor (Standard <rc-park_tmp>/fliessband_abdruck)
ABDRUCK_WURZEL = None          # Tests setzen den Ordner hier (Vorrang vor dem Standard, nach der Variable), damit nie die echte Lesemenge ueberschrieben wird
ABDRUCK_MAX_B = 64 << 20       # je Datei hoechstens 64 MiB hashen (groessere: kein Abdruck -> mtime-Regel wie bisher, also verwerfen)
ABDRUCK_SUMME_B = 512 << 20    # je Start hoechstens 512 MiB hashen, juengste Dateien zuerst (ANNAHME: umgeschrieben werden Dateien dieses Kettenlaufs, keine alten Rohdaten)



def ordner_weg(pfad):
    """01.12.2026 Overlay-Arbeitsordner (vorziehen.py, unshare -rm + overlayfs) haben das Unterverzeichnis `work` mit Rechten d--------- ;
    shutil.rmtree(ignore_errors=True) liess sie als Temp-Reste stehen (Schnelltest 'Temp-Reste', 11:40). Erst Rechte setzen, dann loeschen."""
    import stat as _st
    try:
        for w, ds, fs in os.walk(pfad):
            for d in ds:
                q = os.path.join(w, d)
                try:
                    if not os.path.islink(q): os.chmod(q, (os.stat(q).st_mode | _st.S_IRWXU))
                except OSError: pass
            try: os.chmod(w, os.stat(w).st_mode | _st.S_IRWXU)
            except OSError: pass
    except OSError: pass
    shutil.rmtree(pfad, ignore_errors=True)

def _fluechtig():
    """Pfad-Anfaenge, deren Aenderung nicht als 'Eingabe veraltet' zaehlt (Temp, GPU-Warteschlange, Code, git)."""
    w = [tempfile.gettempdir(), "/proc/", "/sys/", "/dev/", "/run/", "/media/oem/scan/rc-park_tmp", "/media/oem/rcdaten/tmp", "/usr/", "/lib/", "/etc/",
         os.path.expanduser("~/.cache/"), os.path.expanduser("~/.venvs/"), "/media/oem/scan/venv-", os.path.join(os.path.dirname(T), "tools"),
         "/media/oem/scan/rc-park_daten/lod2_cache"]   # 08.12.2026: inhaltsadressierter Cache (lod2_gebaeude: Schluessel Pfad+Groesse+mtime+Auswahl) - Schreiben dort
                                                        # aendert kein Ergebnis; blockierte koerper_schleife ('schreibt ausserhalb der Wurzeln') und damit den Ast rund_*
    try:
        import gpu_slot; w += [gpu_slot.DIR, os.path.realpath(gpu_slot.DIR)]
    except Exception: pass
    try:
        import pfade; w.append(pfade.arbeits_wurzel()[0])
    except Exception: pass
    return tuple(x.rstrip("/") for x in w if x)


def _ist_fluechtig(p, F):
    return any(p == f or p.startswith(f + "/") for f in F) or "/.git/" in p or p.endswith("/.git") or "_git_objekte" in p


def an(env=None):
    """01.12.2026 (Nutzer: Planer + Fliessband in Kette 1201c STANDARDMAESSIG AN): RCPARK_FLIESSBAND gesetzt -> "1" = an, sonst aus (expliziter Schalter
    gewinnt); ungesetzt -> Hauptschalter RCPARK_PLANER (Standard "1" = an; RCPARK_PLANER=0 schaltet Planer und Fliessband ab)."""
    env = os.environ if env is None else env
    v = env.get(SCHALTER)
    if v not in (None, ""): return v == "1"
    return env.get(PLANER, "1") != "0"


def endtor_vorziehen(env=None):
    """Fruehstart der beiden Endpruefungen nur fuer Vergleichslaeufe auf einer Arbeitskopie."""
    env = os.environ if env is None else env
    return an(env) and env.get("RCPARK_ENDTORE_VORZIEHEN") == "1"


def planer_zeile(env=None):
    """Startzeile der Kette: Planer-Stand mit Grund, falls das Fliessband nicht laufen kann (ohne Buchung, Spur-Lauf, Parallelgruppen, strace fehlt)."""
    env = os.environ if env is None else env
    if not an(env): return f"PLANER: AUS ({SCHALTER}={env.get(SCHALTER)!r}, {PLANER}={env.get(PLANER)!r}) - Tore linear an ihrer Stelle"
    g = grund_aus(env)
    if g: return f"PLANER: an, FLIESSBAND NICHT MOEGLICH ({g}) - Tore linear an ihrer Stelle"
    ram, gpu = budget(env)
    aus_ = gruppen_stufen(env)
    endtore = ("endmodell_tor/konvergenz auf Schnappschuss (Vergleichslauf)" if endtor_vorziehen(env)
               else "endmodell_tor/konvergenz ohne spekulativen Schnappschuss")
    return (f"PLANER: an (Standard; abschalten {PLANER}=0) - FLIESSBAND {endtore}, Budget RAM {ram} / VRAM {gpu} MiB" + (f"; ausgenommen (laufen in ihrer Parallelgruppe, {SPa.SCHALTER}=1): {', '.join(aus_)}" if aus_ else ""))


def parallelgruppe(name, env=None):
    """04.12.2026: Gruppe, in der die Stufe `name` bei RCPARK_STUFEN_PARALLEL=1 laeuft (Graph stufen_parallel.GRAPH ueber graph_eintrag; mono_<wand> inklusive),
    sonst None. Solche Stufen nehmen Fliessband und Vorziehen aus - sie liefen sonst doppelt (Nebenprozess + Gruppe). Kein Stufenname hart."""
    if not SPa.an(env): return None
    e = SPa.graph_eintrag(name)
    if not e or SPa.entschieden_ohne(name): return None                 # Gruppe schon entschieden und Stufe lief dort NICHT (Rueckfall, z. B. 'tor' VRAM 5055+4439 > 6500)
    return e.get("gruppe")


def gruppen_stufen(env=None):
    """Namen aller Graph-Stufen mit Gruppe (fuer die Startzeile), leer bei Schalter aus."""
    if not SPa.an(env): return []
    return sorted(f"{k} ({e['gruppe']})" for k, e in SPa.GRAPH.items() if e.get("gruppe"))


def vor_gruppe(gruppe, ram_g, gpu_g):
    """04.12.2026: vor dem Start einer Parallelgruppe (stufen_parallel.ausfuehren, Hauptfaden) mit Bedarf (ram_g, gpu_g): passt sie neben die laufenden
    Nebenprozesse (Fliessband/Vorziehen)? Sonst auf sie warten (aeltester zuerst), bis die Summe ins Budget VOR deren Start passt. -> [Wartegruende]."""
    W = []
    while True:
        P_ = [P for P in _LAUFEND.values() if P.faden.is_alive()]
        if not P_: return W
        ram = min(P.budget[0] for P in P_); gpu = min(P.budget[1] for P in P_)
        lr = sum(P.bedarf[0] for P in P_); lg = sum(P.bedarf[1] for P in P_)
        grund = (f"VRAM {gpu_g}+{lg} > {gpu}" if gpu_g + lg > gpu else f"RAM {ram_g}+{lr} > {ram}" if ram_g + lr > ram else None)
        if not grund: return W
        P = P_[0]; t_ = time.time(); P.faden.join(); s_ = round(time.time() - t_)
        P.gewartet.append(f"Gruppe {gruppe} ({grund}) {s_} s"); W.append(f"{P.name}: {grund} {s_} s")
        print(f"    FLIESSBAND: Gruppe {gruppe} wartete {s_} s auf {P.name} ({grund})", flush=True)


def grund_aus(env=None):
    """None = Fliessband moeglich, sonst Grund (Text)."""
    env = os.environ if env is None else env
    if not an(env): return f"{SCHALTER} nicht gesetzt"
    if env.get("RCPARK_STUFEN_SPUR") == "1": return "RCPARK_STUFEN_SPUR=1 (Messlauf; strace kann nicht verschachteln)"
    try:
        import datei_spur
        v_ = datei_spur.verfolgt(env)                                    # 04.12.2026 KET81: unter aeusserer Spur kann der Nebenprozess nicht unter strace laufen
        if v_: return f"Kette laeuft schon unter einer Spur: {v_} (strace kann nicht verschachteln)"
        if not datei_spur.verfuegbar(env): return "strace fehlt (ohne Lesemenge keine Frische-Pruefung)"
    except Exception as e: return f"datei_spur nicht ladbar ({type(e).__name__})"
    return None


def budget(env=None):
    """(RAM MiB, VRAM MiB) fuer Hauptstufe + Nebenprozess zusammen."""
    ram, gpu = SPa.budget(env)
    return ram, min(gpu, VRAM_GRENZE_MB)


def _sha(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def _abdruck_datei(name, env=None):
    env = os.environ if env is None else env
    d = env.get(ABDRUCK) or ABDRUCK_WURZEL
    if not d:
        import pfade; d = os.path.join(pfade.CACHE_WURZEL_STD, "fliessband_abdruck")
    return os.path.join(d, f"{name}.json")


def _merkmal(p, art):
    """Was der Nebenprozess von p sehen konnte: gelesene/gestatete Datei -> sha1 des Inhalts, gelisteter Ordner -> sha1 der Namen; sonst None (kein Abdruck)."""
    try:
        if art == "gelistet":
            return "ls:" + hashlib.sha1("\0".join(sorted(os.listdir(p))).encode("utf-8", "surrogateescape")).hexdigest() if os.path.isdir(p) else None
        if os.path.isfile(p) and os.path.getsize(p) <= ABDRUCK_MAX_B: return "sha1:" + _sha(p)
    except OSError: pass
    return None


def abdruck_nehmen(datei):
    """06.12.2026: Inhalts-Abdruck der Lesemenge, die dieses Tor im VORLAUF gelesen hat (gelernt in veraltet()), unmittelbar bevor der Nebenprozess startet.
    -> {"<art>\t<pfad>": merkmal}. Ohne gelernte Lesemenge leer (dann gilt fuer geaenderte Pfade die alte mtime-Regel = verwerfen)."""
    try: L = json.load(open(datei))
    except (OSError, ValueError): return {}
    K = []
    for art in ("eingaben", "nur_stat", "gelistet"):
        for p in L.get(art, []):
            try: st = os.stat(p)
            except OSError: continue
            K.append((-st.st_mtime, art, p, st.st_size if art != "gelistet" else 0))
    A, summe = {}, 0
    for _, art, p, gr in sorted(K):
        if gr > ABDRUCK_MAX_B or summe + gr > ABDRUCK_SUMME_B: continue
        m = _merkmal(p, art)
        if m: A[f"{art}\t{p}"] = m; summe += gr
    return A


def _dateien(p):
    if os.path.isfile(p): return [p]
    out = []
    for w, _, fs in os.walk(p):
        out += [os.path.join(w, f) for f in fs]
    return out


class Paket:
    def __init__(s, name):
        s.name = name; s.faden = None; s.res = None; s.fehler = None; s.gewartet = []; s.ende_t = None
        s.abdruck = {}; s.abdruck_datei = None; s.harmlos = []          # 06.12.2026 Inhalts-Abdruck (nur starten() lernt; vorziehen.py ohne Abdruck = mtime-Regel)


def ordner(name):
    """Neuer Schnappschuss-Ordner (Datenplatte, pfade.arbeits_wurzel)."""
    import pfade
    w, warn = pfade.arbeits_wurzel()
    if warn: print(warn, flush=True)
    return tempfile.mkdtemp(prefix=f"fliessband_{name}_", dir=w)


def starten(B, name, cmd, log, lauf, notiz, sd, ein=(), aus=(), ok=(0,), timeout=None, env=None):
    """Tor `name` als Nebenprozess starten. sd = Schnappschuss-Ordner (ordner()); cmd nutzt schon die Schnappschuss-Pfade.
    ein = [(echt, kopie)] werden jetzt kopiert (Frische-Schluessel ueber die echten Quellen); aus = [(echt, kopie)] Datei oder Ordner: vorhandene echte DATEIEN
    werden vorab kopiert (Lesen-vor-Schreiben), nach dem Lauf gehen geaenderte/neue Dateien unter 'kopie' nach 'echt'.
    -> True = laeuft nebenher, False = nicht gestartet (Grund als Notiz; Aufrufer rechnet an der alten Stelle wie bisher)."""
    env = os.environ if env is None else env
    g = grund_aus(env)
    b = SPa.bedarf(name, None, env)
    ram, gpu = budget(env)
    pg = parallelgruppe(name, env) if g is None else None
    if pg: g = f"laeuft in Parallelgruppe '{pg}' ({SPa.SCHALTER}=1, stufen_parallel.GRAPH) - nicht doppelt nebenher"
    if g is None and b is None: g = "Bedarf ungemessen (modelle/stufen_bedarf.json)"
    if g is None and b[1] > gpu: g = f"VRAM {b[1]} > Budget {gpu} MiB (Kettenbuchung RCPARK_GPU_MB, Grenze {VRAM_GRENZE_MB})"
    if g is None and b[0] > ram: g = f"RAM {b[0]} > frei {ram} MiB"
    if g is not None:
        if an(env): notiz(B, f"parallel_fliessband_{name}", True, gestartet=False, grund=g)
        shutil.rmtree(sd, ignore_errors=True); return False
    for P0 in list(_LAUFEND.values()):                                   # zweites Tor: erst, wenn beide zusammen ins Budget passen
        if P0.faden.is_alive() and (P0.bedarf[1] + b[1] > gpu or P0.bedarf[0] + b[0] > ram):
            P0.gewartet.append(f"start {name}"); P0.faden.join()
    import stufen_cache as SC, datei_spur as DS
    P = Paket(name); P.sd = sd; P.bedarf = b; P.budget = (ram, gpu); P.ok = tuple(ok); P.ein = list(ein); P.aus = list(aus)
    for e, k in P.ein:
        os.makedirs(os.path.dirname(k), exist_ok=True); shutil.copyfile(e, k)
    for e, k in P.aus:
        if os.path.isfile(e): os.makedirs(os.path.dirname(k), exist_ok=True); shutil.copyfile(e, k)
        elif not os.path.exists(e) and not os.path.splitext(k)[1]: os.makedirs(k, exist_ok=True)
        elif os.path.isdir(e): os.makedirs(k, exist_ok=True)
    P.quellen = [e for e, _ in P.ein] + [e for e, _ in P.aus if os.path.isfile(e) or not os.path.exists(e)]
    P.schluessel = SC.frische_schluessel(ein=P.quellen)
    P.vorher = {f: _sha(f) for _, k in P.aus for f in _dateien(k) if os.path.exists(k)}
    P.abdruck_datei = _abdruck_datei(name, env); P.abdruck = {}; P.harmlos = []
    P.roh = os.path.join(sd, "spur_roh.txt"); P.teil = f"{log}.{name}.fliessband.teil"
    if os.path.exists(P.teil): os.remove(P.teil)
    P.Bt = dict(schritte=[], _pfad=P.teil + ".bericht.json"); P.buf = io.StringIO()
    if not isinstance(sys.stdout, SPa._Weiche): sys.stdout = SPa._Weiche(sys.stdout)
    W = sys.stdout; P.t0 = time.time(); c_ = DS.befehl(cmd, P.roh)

    def faden():
        W.lokal.buf = P.buf
        try: P.abdruck = abdruck_nehmen(P.abdruck_datei)                # vor dem Start des Nebenprozesses: Inhalt, den er gleich liest (Hauptfaden wartet nicht)
        except Exception as e: print(f"    FLIESSBAND {name}: HINWEIS Abdruck nicht genommen ({type(e).__name__}: {e}) - mtime-Regel", flush=True)
        try: P.res = lauf(P.Bt, name, c_, P.teil, ok=P.ok, timeout=timeout)
        except SystemExit as e: P.fehler = f"SystemExit {e.code}"
        except Exception as e: P.fehler = f"{type(e).__name__}: {e}"[:300]
        finally: P.ende_t = time.time()
    P.faden = threading.Thread(target=faden, name=f"fliessband_{name}"); _LAUFEND[name] = P
    print(f"[{time.strftime('%H:%M:%S')}] FLIESSBAND {name}: nebenher auf Schnappschuss {sd} (RAM {b[0]}/{ram} MiB, VRAM {b[1]}/{gpu} MiB; "
          f"Ausgabe an der alten Stelle, live: {P.teil})", flush=True)
    P.faden.start(); return True


def laeuft(name=None):
    return [n for n, P in _LAUFEND.items() if P.faden.is_alive() and (name is None or n == name)]


def vor_stufe(name, env=None):
    """Vor jeder Stufe des Hauptfadens: passt sie neben die laufenden Nebenprozesse? Sonst warten (ungemessen = warten)."""
    if threading.current_thread() is not threading.main_thread() or not _LAUFEND: return
    env = os.environ if env is None else env
    b = SPa.bedarf(name, None, env)
    for P in list(_LAUFEND.values()):
        if not P.faden.is_alive(): continue
        ram, gpu = P.budget                                              # Budget VOR dem Start (MemAvailable spaeter enthaelt den Nebenprozess schon)
        grund = "Bedarf ungemessen" if b is None else (f"VRAM {b[1]}+{P.bedarf[1]} > {gpu}" if b[1] + P.bedarf[1] > gpu else
                                                    f"RAM {b[0]}+{P.bedarf[0]} > {ram}" if b[0] + P.bedarf[0] > ram else None)
        if grund:
            t_ = time.time(); P.faden.join(); P.gewartet.append(f"{name} ({grund}) {round(time.time() - t_)} s")
            print(f"    FLIESSBAND: {name} wartete {round(time.time() - t_)} s auf {P.name} ({grund})", flush=True)


def wie_vorschicht(P, p):
    """08.12.2026 KETTENBLOCK (vorziehen.py): Glied j las p aus der oberen Schicht eines VORGLIEDS (P.vorschichten = [(wurzel, oben)], juengste zuerst);
    dessen Uebernahme an seiner alten Stelle hat p real geaendert. Harmlos genau dann, wenn der reale Stand jetzt GLEICH der Schicht ist, die das Glied sah
    (Datei inhaltsgleich, Whiteout = real geloescht, Ordner = real Ordner, Verknuepfung = gleiches Ziel). Sonst (oder p in keiner Vorschicht) -> False."""
    import filecmp
    for wurzel, o in getattr(P, "vorschichten", None) or ():
        for q_ in {p, os.path.realpath(p)}:
            if not (q_ == wurzel or q_.startswith(wurzel + "/")): continue
            q = os.path.join(o, os.path.relpath(q_, wurzel))
            if not os.path.lexists(q): continue
            st_ = os.lstat(q)
            if _stat_mod.S_ISCHR(st_.st_mode) and st_.st_rdev == 0: return not os.path.lexists(q_)
            if _stat_mod.S_ISLNK(st_.st_mode): return os.path.islink(q_) and os.readlink(q_) == os.readlink(q)
            if _stat_mod.S_ISDIR(st_.st_mode): return os.path.isdir(q_)
            try: return os.path.isfile(q_) and not os.path.islink(q_) and filecmp.cmp(q_, q, shallow=False)
            except OSError: return False
    return False


def veraltet(P, jetzt=None):
    """Gruende, warum das Ergebnis des Nebenprozesses NICHT dem linearen Lauf entspricht (leer = frisch)."""
    import stufen_cache as SC, datei_spur as DS
    G = []
    if SC.frische_schluessel(ein=P.quellen) != P.schluessel: G.append("Schnappschuss-Quelle geaendert (frische_schluessel)")
    if not os.path.exists(P.roh) or os.path.getsize(P.roh) == 0:        # 04.12.2026 KET81: strace lief nicht (Rueckfall ohne Spur) -> keine Frische-Pruefung moeglich
        return G + ["Lesemenge leer (strace lief nicht, z. B. SPUR-RUECKFALL) - ohne Frische-Pruefung nie uebernehmen"]
    try: Z = DS.zusammenfassen(DS.kanonisch(DS.lesen(P.roh)))           # 06.12.2026: Symlink-Schreibweisen vereinen (eigene Ausgabe sonst 'fremde Eingabe')
    except Exception as e: return G + [f"Lesemenge nicht lesbar ({type(e).__name__}: {e})"[:200]]
    F = _fluechtig() + (P.sd.rstrip("/"),); eigen = set(Z.get("ausgaben", [])) | set(Z.get("geloescht", []))
    eigen_ordner = set()                                                 # Ordner ueber eigenen Ausgaben (z. B. <daten>/konvergenz/<lauf>): ihre mtime aendert der Nebenprozess selbst
    for p in eigen:
        d = os.path.dirname(p)
        while d and d != "/" and d not in eigen_ordner: eigen_ordner.add(d); d = os.path.dirname(d)
    # 06.12.2026 (Befund Doppelrechnung: endmodell_tor/konvergenz in JEDEM Lauf verworfen, 'nur_stat .../audit' bzw. 'eingaben .../formsitz.json'):
    # mtime ist nur der Ausloeser. Harmlos ist eine Aenderung, die der Nebenprozess nicht sehen konnte: (a) Ordner nur gestatet (exists/isdir) und weiter ein
    # Ordner - neue Dateien darin aendern nur seine mtime; (b) gleicher Inhalt wie unmittelbar vor dem Start (Abdruck: Datei sha1, gelisteter Ordner Namen).
    # ANNAHME: Inhalt zwischendurch A->B->A ohne Spur bleibt unentdeckt; ein Werkzeug, das die mtime einer nur gestateten Datei auswertet, bleibt durch (b) gedeckt.
    lern = {}; P.harmlos = []
    for art in ("eingaben", "nur_stat", "gelistet"):
        for p in Z.get(art, []):
            if p in eigen or _ist_fluechtig(p, F) or (p in eigen_ordner and os.path.isdir(p)): continue
            lern.setdefault(art, []).append(p)
            try: m = os.path.getmtime(p)
            except OSError:
                if wie_vorschicht(P, p): P.harmlos.append(f"{p} (wie Vorglied im Block geloescht)"); continue
                G.append(f"{art} {p} nach dem Start geloescht"); continue
            if m < P.t0: continue
            if wie_vorschicht(P, p): P.harmlos.append(f"{p} (Inhalt wie Vorglied im Block)"); continue
            alt = P.abdruck.get(f"{art}\t{p}")
            if art == "nur_stat" and os.path.isdir(p) and not (alt or "").startswith("sha1:"):
                P.harmlos.append(f"{p} (Ordner nur gestatet)"); continue
            if alt and alt == _merkmal(p, art): P.harmlos.append(f"{p} (Inhalt gleich)"); continue
            G.append(f"{art} {p} nach dem Start geaendert" + ("" if alt else " (kein Inhalts-Abdruck vom Start)"))
    if P.abdruck_datei:                                                  # Lesemenge fuer den naechsten Start lernen (klein: nur Pfade)
        try:
            import pfade; os.makedirs(os.path.dirname(P.abdruck_datei), exist_ok=True); pfade.json_wenn_anders(P.abdruck_datei, lern)
        except Exception as e: print(f"    FLIESSBAND {P.name}: HINWEIS Lesemenge nicht gelernt ({type(e).__name__}: {e})", flush=True)
    for p in Z.get("fehlend", []):
        if p not in eigen and not _ist_fluechtig(p, F) and os.path.exists(p): G.append(f"fehlend {p} nach dem Start angelegt")
    P.lesemenge = {k: len(v) for k, v in Z.items()}
    return G


def _abbilden(P, text):
    for e, k in sorted(P.ein + P.aus, key=lambda x: -len(x[1])): text = text.replace(k, e)
    return text


def _verwerfen(P, B, notiz, grund, log=None):
    _LAUFEND.pop(P.name, None)
    if os.path.exists(P.teil):
        if log:
            with open(log, "a") as L, open(P.teil, errors="replace") as T_: L.write(f"\n=== FLIESSBAND {P.name} VERWORFEN: {grund[:300]}\n" + T_.read())
        os.remove(P.teil)
    if os.path.exists(P.Bt["_pfad"]): os.remove(P.Bt["_pfad"])
    ordner_weg(P.sd)
    notiz(B, f"parallel_fliessband_{P.name}", True, verworfen=True, grund=grund[:400], gewartet=P.gewartet[:8],
          hinweis="Tor wird an der alten Stelle im Hauptfaden gerechnet (Urteil geht nicht verloren)")
    print(f"    FLIESSBAND {P.name} VERWORFEN: {grund[:300]}", flush=True)


def einsammeln(B, log, name, notiz):
    """An der ALTEN Stelle des Tors. -> (t_start, (rc, ausgabe)) oder None (nicht gestartet/verworfen -> Aufrufer rechnet wie bisher)."""
    P = _LAUFEND.get(name)
    if P is None: return None
    t_w = time.time(); P.faden.join(); gewartet_s = round(time.time() - t_w)
    if P.fehler or P.res is None:
        _verwerfen(P, B, notiz, f"Nebenprozess abgebrochen: {P.fehler}", log); return None
    texte = [P.buf.getvalue(), P.res[1]] + ([open(P.teil, errors="replace").read()] if os.path.exists(P.teil) else [])
    oom = SPa.oom_in(texte)
    if oom:
        _verwerfen(P, B, notiz, f"OOM '{oom}' im Nebenprozess", log); return None
    G = veraltet(P)
    if G:
        _verwerfen(P, B, notiz, "Eingabe veraltet: " + "; ".join(G[:6]) + (f" (+{len(G) - 6})" if len(G) > 6 else ""), log); return None
    kopiert = []
    for e, k in P.aus:                                                  # geaenderte/neue Ausgaben an die echten Pfade (Text: Schnappschuss-Pfade zurueck)
        for f in _dateien(k) if os.path.exists(k) else []:
            if f == P.roh or (P.vorher.get(f) == _sha(f) and os.path.getmtime(f) < P.t0): continue     # neu geschrieben (auch gleicher Inhalt: Frische per mtime) oder geaendert
            ziel = e if os.path.isfile(k) else os.path.join(e, os.path.relpath(f, k))
            if ziel in kopiert: continue
            os.makedirs(os.path.dirname(ziel), exist_ok=True); tmp = ziel + f".fliessband.{os.getpid()}.tmp"
            if f.endswith(TEXT_ENDUNGEN):
                with open(f, errors="surrogateescape") as Q, open(tmp, "w", errors="surrogateescape") as Zf: Zf.write(_abbilden(P, Q.read()))
            else: shutil.copyfile(f, tmp)
            os.replace(tmp, ziel); kopiert.append(ziel)
    rc, out = P.res; out = _abbilden(P, out)
    S = json.loads(_abbilden(P, json.dumps(P.Bt["schritte"], ensure_ascii=False)))      # Eintraege wie linear (kein Zusatzfeld: lauf_bitgleich vergleicht sie)
    if os.path.exists(P.teil):
        with open(P.teil, errors="replace") as T_: t_ = _abbilden(P, T_.read())
        with open(P.teil, "w") as T_: T_.write(t_)
    SPa.nachreichen(B, log, dict(stdout=_abbilden(P, P.buf.getvalue()), teil=P.teil, schritte=S))
    if os.path.exists(P.Bt["_pfad"]): os.remove(P.Bt["_pfad"])
    _LAUFEND.pop(name, None); ordner_weg(P.sd)
    dauer = round((P.ende_t or time.time()) - P.t0)
    notiz(B, f"parallel_fliessband_{name}", True, rc=rc, dauer_s=dauer, gewartet_an_der_stelle_s=gewartet_s, nebenher_s=max(0, dauer - gewartet_s),
          gewartet=P.gewartet[:8], kopiert=[os.path.basename(k) for k in kopiert][:40], lesemenge=getattr(P, "lesemenge", None),
          harmlos_geaendert=len(P.harmlos), harmlos_beispiele=P.harmlos[:5])
    return P.t0, (rc, out)


def beenden(B, notiz, log=None):
    """Abschluss der Kette: nicht eingesammelte Nebenprozesse abwarten und verwerfen (linear waere das Tor nie gelaufen)."""
    for n in list(_LAUFEND):
        P = _LAUFEND[n]; P.faden.join(); _verwerfen(P, B, notiz, "Kette endete vor der Stelle des Tors", log)
