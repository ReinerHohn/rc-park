#!/usr/bin/env python3
"""vorziehen.py - ABLAUFPLANER, Ausfuehrung AUSSER DER REIHE (01.12.2026, Spec Doku/projekt/pipeline/planer.md; Nutzer: "Listenplanung echt laufen lassen").
Synonyme: Vorziehen, spekulative Ausfuehrung, Listenplanung Echtbetrieb, Overlay-Schnappschuss, Planer Ausfuehrung, out-of-order.
Verwandt: tools/ablaufplaner.py (Pakete + Abhaengigkeiten aus der Datei-Spur, Simulation), tools/fliessband.py (Nebenprozess, Budget, veraltet(), Einsammeln -
WIEDERVERWENDET), tools/datei_spur.py (strace-Lesemenge), tools/lauf_bitgleich.py (Beleg), tools/test_vorziehen.py (Test).

IDEE: Eine Stufe j, deren Abhaengigkeiten laut Datei-Spur schon vor der Stufe s fertig sind, startet VOR s als Nebenprozess - mit DEMSELBEN Befehl, aber in
einem eigenen Mount-Namensraum (unshare -rm, ohne root) mit OVERLAY ueber Repo, Datenordner und Bestand: sie liest den echten Stand, alle Schreibzugriffe
landen in einer oberen Schicht. An ihrer ALTEN Stelle (gesamtkette.lauf mit gleichem Namen + Vorkommen) wird geprueft und erst dann die obere Schicht an die
echten Pfade kopiert (Loeschungen angewandt), stdout/Teil-Log/Bericht-Eintraege an DIESER Stelle - wie linear. Sonst VERWORFEN -> Stufe rechnet wie bisher.
VERWORFEN wenn: Befehl an der Stelle anders als vorgezogen (Plan aus Vorlauf), RCPARK_*-Umgebung anders, Absturz/OOM, eine gelesene/gelistete Datei nach dem
Start geaendert (fliessband.veraltet, strace-Lesemenge), eine von j geschriebene Datei nach dem Start auch von anderen geaendert, Schreiben ausserhalb der
Overlay-Wurzeln (nicht fluechtig), Kette endet vorher. -> Ergebnis ist entweder gleich linear oder wird linear nachgerechnet; nie gelockert.
PLAN (Datei Doku/projekt/pipeline/vorziehen_<ziel>.json, erzeugt mit --plan aus Bericht+Spur+Kettenlog eines Vorlaufs): je Stufe j {stufe, k (Vorkommen),
start_vor 'name#k', argv (mit {JOB} fuer den Jobnamen), wurzeln}. Nur: Abhaengigkeit 'spur' belegt, Bedarf gemessen (stufen_bedarf.json), Dauer >= MIN_S,
Befehl vollstaendig bekannt, kein Bau (bauen_abnehmen.sh), liest nicht den Kettenbericht, schreibt nur unter den Wurzeln, nicht schon Fliessband-Tor.
Schalter: wie Fliessband (fliessband.an: Standard AN, RCPARK_PLANER=0 / RCPARK_FLIESSBAND=0 aus); RCPARK_VORZIEHEN=0 schaltet nur das Vorziehen ab.
CLI: vorziehen.py --plan --bericht B.json --spur S.jsonl --log KETTENLOG|<daten>/stufen_befehle.jsonl --ziel Z [--job JOBNAME] [--aus PLAN.json]
     [--auslastung J.jsonl] [--wurzel W ...] (Wurzeln der KETTE: Repo zuerst, dann Daten, Bestand; Standard aus pfade.ROOT)
     rc 0 = Plan geschrieben, 2 = Eingabe fehlt. Nur Standardbibliothek.
"""
import os, io, sys, json, time, shutil, stat, threading

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import fliessband as FB
import stufen_parallel as SPa

SCHALTER = "RCPARK_VORZIEHEN"
MIN_S = 20                      # kuerzere Stufen lohnen den Namensraum/strace nicht
PLAN_DIR = os.path.join(os.path.dirname(T), "Doku", "projekt", "pipeline")
AUSGABE_STUFEN = ("malplan",)     # reine Ausgabe (Bemalen/Druck), kein Tor, nichts am Modell: nur mit RCPARK_MIT_AUSGABE=1 (Nutzer 02.12.: 'nur das Noetige, schnelle Loops')
_PLAN = {}                      # 'name#k' -> Eintrag
_START = {}                     # 'name#k' (start_vor) -> [Eintraege]
_ZAEHLER = {}                   # name -> Vorkommen in diesem Lauf (Hauptfaden)
_GELAUFEN = set()               # Schluessel, deren alte Stelle schon vorbei ist
_WURZELN = []
_CWD = [None]                   # Arbeitsordner der Stufen (= erste Wurzel, Repo): nach dem Mount neu betreten, sonst sieht der Prozess die untere Schicht


def an(env=None):
    env = os.environ if env is None else env
    return FB.an(env) and env.get(SCHALTER, "1") != "0"


def plan_pfad(ziel):
    return os.path.join(PLAN_DIR, f"vorziehen_{ziel}.json")


def laden(ziel, wurzeln, env=None, pfad=None, cwd=None):
    """Plan fuer das Ziel laden (nichts da = nichts vorziehen). wurzeln = Overlay-Wurzeln dieses Laufs (Repo, Daten, Bestand). cwd = Arbeitsordner der Stufen
    (Standard erste Wurzel; Teilbau 07.12.2026: eine Wurzel = Ausgabeordner, Stufen laufen in <aus>/repo). -> Zeile fuer Log/Bericht."""
    _PLAN.clear(); _START.clear(); _ZAEHLER.clear(); _GELAUFEN.clear(); _WURZELN[:] = [os.path.realpath(w) for w in wurzeln if w and os.path.isdir(w)]
    _CWD[0] = cwd or (_WURZELN[0] if _WURZELN else None)
    if not an(env): return "VORZIEHEN: aus (Schalter)"
    g = FB.grund_aus(env)
    if g: return f"VORZIEHEN: nicht moeglich ({g})"
    if not shutil.which("unshare"): return "VORZIEHEN: nicht moeglich (unshare fehlt)"
    p = pfad or plan_pfad(ziel)
    try: P = json.load(open(p))
    except (OSError, ValueError): return f"VORZIEHEN: kein Plan fuer {ziel} ({os.path.relpath(p, os.path.dirname(T))})"
    for E in P.get("pakete") or []:
        if E.get("stufe") in AUSGABE_STUFEN and (env if env is not None else os.environ).get("RCPARK_MIT_AUSGABE") != "1": continue   # 02.12.2026 reine Ausgabestufen laufen nicht mehr im Standard (auch nicht vorgezogen)
        k = f"{E['stufe']}#{E['k']}"; _PLAN[k] = E; _START.setdefault(E["start_vor"], []).append(E)
    return f"VORZIEHEN: an, {len(_PLAN)} Stufen im Plan ({os.path.basename(p)}, Vorlauf {P.get('quelle', '?')})"


def _env_sig(env=None):
    env = os.environ if env is None else env
    return {k: v for k, v in env.items() if k.startswith("RCPARK_") and k not in ("RCPARK_SPUR_AKTIV",)}


def schluessel(name):
    """Vorkommen zaehlen (nur Hauptfaden). -> 'name#k'."""
    k = _ZAEHLER.get(name, 0); _ZAEHLER[name] = k + 1
    return f"{name}#{k}"


def _argv(E, env=None):
    env = os.environ if env is None else env
    job = env.get("RCPARK_JOB", "")
    return [a.replace("{JOB}", job) for a in E["argv"]]


def _whiteout(st_):
    return stat.S_ISCHR(st_.st_mode) and st_.st_rdev == 0


def _opak(d):
    for a in ("user.overlay.opaque", "trusted.overlay.opaque"):
        try:
            if os.getxattr(d, a, follow_symlinks=False) == b"y": return True
        except OSError: pass
    return False


def ns_befehl(cmd, schichten, roh, cwd=None):
    """cmd unter strace in einem Namensraum mit Overlay je (wurzel, oben, arbeit)."""
    import shlex, datei_spur as DS
    m = "; ".join(f"mount -t overlay overlay -o lowerdir={shlex.quote(w)},upperdir={shlex.quote(o)},workdir={shlex.quote(a)} {shlex.quote(w)}" for w, o, a in schichten)
    return ["unshare", "-rm", "sh", "-c", f"set -e; {m}; cd {shlex.quote(cwd or _CWD[0] or os.getcwd())}; exec \"$@\"", "sh"] + DS.befehl(cmd, roh)


def starten(B, key, log, lauf, notiz, env=None):
    """Vor der Stufe `key` (Hauptfaden): alle Plan-Stufen mit start_vor == key als Nebenprozess starten, sofern Budget frei (sonst NICHT starten -> linear)."""
    env = os.environ if env is None else env
    _GELAUFEN.add(key)
    for E in _START.get(key, []):
        k = f"{E['stufe']}#{E['k']}"; name = E["stufe"]
        if k in _GELAUFEN or ("vz:" + k) in FB._LAUFEND: continue
        b = SPa.bedarf(name, None, env); ram, gpu = FB.budget(env)
        lauf_b = [P0.bedarf for P0 in FB._LAUFEND.values() if P0.faden.is_alive()]
        g = ("Bedarf ungemessen" if b is None else
             f"Budget: RAM {b[0]}+{sum(x[0] for x in lauf_b)} > {ram}" if b[0] + sum(x[0] for x in lauf_b) > ram else
             f"Budget: VRAM {b[1]}+{sum(x[1] for x in lauf_b)} > {gpu}" if b[1] + sum(x[1] for x in lauf_b) > gpu else None)
        pg = FB.parallelgruppe(name, env)                               # 04.12.2026: Gruppenmitglied (RCPARK_STUFEN_PARALLEL=1) laeuft dort, nicht doppelt vorgezogen
        if pg: g = f"laeuft in Parallelgruppe '{pg}' ({SPa.SCHALTER}=1, stufen_parallel.GRAPH) - nicht vorgezogen"
        w = [x for x in E.get("wurzeln") or [] if os.path.realpath(x) in _WURZELN]
        if g is None and len(w) != len(E.get("wurzeln") or []): g = f"Overlay-Wurzel fehlt in diesem Lauf ({E.get('wurzeln')} vs {_WURZELN})"
        if g:
            notiz(B, f"parallel_vorziehen_{name}", True, gestartet=False, grund=g, start_vor=key); continue
        sd = FB.ordner("vz_" + name); schichten = []
        for i, x in enumerate(w):
            o, a = os.path.join(sd, f"oben{i}"), os.path.join(sd, f"arbeit{i}"); os.makedirs(o); os.makedirs(a); schichten.append((os.path.realpath(x), o, a))
        P = FB.Paket("vz:" + k); P.stufe = name; P.sd = sd; P.bedarf = b; P.budget = (ram, gpu); P.ein = []; P.aus = []; P.quellen = []
        import stufen_cache as SC
        P.schluessel = SC.frische_schluessel(ein=[]); P.schichten = schichten; P.argv = _argv(E, env); P.env = _env_sig(env)
        P.roh = os.path.join(sd, "spur_roh.txt"); P.teil = f"{log}.vz_{name}.teil"
        if os.path.exists(P.teil): os.remove(P.teil)
        P.Bt = dict(schritte=[], _pfad=P.teil + ".bericht.json"); P.buf = io.StringIO()
        if not isinstance(sys.stdout, SPa._Weiche): sys.stdout = SPa._Weiche(sys.stdout)
        W = sys.stdout; c_ = ns_befehl(P.argv, schichten, P.roh); P.t0 = time.time(); P.ok = (0,)

        def faden(P=P, c_=c_, W=W):
            W.lokal.buf = P.buf
            try: P.res = lauf(P.Bt, P.stufe, c_, P.teil, ok=(0,), timeout=E.get("timeout"))
            except SystemExit as e: P.fehler = f"SystemExit {e.code}"
            except Exception as e: P.fehler = f"{type(e).__name__}: {e}"[:300]
            finally: P.ende_t = time.time()
        P.faden = threading.Thread(target=faden, name=f"vorziehen_{name}"); FB._LAUFEND[P.name] = P
        print(f"[{time.strftime('%H:%M:%S')}] VORZIEHEN {name} (#{E['k']}): startet vor {key} statt an ihrer Stelle (Overlay {sd}; RAM {b[0]}/{ram} VRAM {b[1]}/{gpu} MiB)", flush=True)
        P.faden.start()


def _schicht_dateien(o):
    for w_, ds, fs in os.walk(o):
        for n in ds + fs:
            yield os.path.join(w_, n)


def _pruefen_schichten(P):
    """Gruende gegen das Uebernehmen (leer = ok): von j geschriebene Datei nach dem Start auch real geaendert."""
    G = []
    for wurzel, o, _ in P.schichten:
        for f in _schicht_dateien(o):
            r = os.path.join(wurzel, os.path.relpath(f, o))
            try:
                st_ = os.lstat(r)
                if not stat.S_ISDIR(st_.st_mode) and st_.st_mtime >= P.t0: G.append(f"{r} nach dem Start auch real geaendert")
            except OSError: pass
    return G


def _schreibt_aussen(P):
    """Schreibzugriffe (strace) ausserhalb der Overlay-Wurzeln und nicht fluechtig -> Liste."""
    import datei_spur as DS
    try: Z = DS.zusammenfassen(DS.lesen(P.roh))
    except Exception as e: return [f"Spur nicht lesbar ({type(e).__name__})"]
    F = FB._fluechtig() + (P.sd.rstrip("/"),)
    W = [w for w, _, _ in P.schichten]
    return [p for p in list(Z.get("ausgaben", [])) + list(Z.get("geloescht", []))
            if not FB._ist_fluechtig(p, F) and not _unter(p, W) and not p.startswith("/tmp/")]


def _unter(p, W):
    """p (wie strace ihn sah, evtl. ueber Verknuepfung) unter einer der Wurzeln W (realpath)?"""
    for q in {p, os.path.realpath(p)}:
        if any(q == w or q.startswith(w + "/") for w in W): return True
    return False


def _uebernehmen(P):
    """Obere Schichten an die echten Pfade: Dateien kopieren (mtime = jetzt, wie linear), Whiteouts loeschen, opake Ordner ersetzen. -> Anzahl."""
    n = 0
    for wurzel, o, _ in P.schichten:
        for w_, ds, fs in os.walk(o):
            rel = os.path.relpath(w_, o); ziel_d = os.path.normpath(os.path.join(wurzel, rel))
            if rel != "." and _opak(w_) and os.path.isdir(ziel_d):
                for x in os.listdir(ziel_d):
                    if not os.path.exists(os.path.join(w_, x)):
                        q = os.path.join(ziel_d, x); shutil.rmtree(q) if os.path.isdir(q) and not os.path.islink(q) else os.remove(q); n += 1
            for d in list(ds):
                q, z = os.path.join(w_, d), os.path.join(ziel_d, d); st_ = os.lstat(q)
                if os.path.islink(q):
                    if os.path.lexists(z): os.remove(z) if not os.path.isdir(z) or os.path.islink(z) else shutil.rmtree(z)
                    os.symlink(os.readlink(q), z); ds.remove(d); n += 1
                elif os.path.lexists(z) and not os.path.isdir(z): os.remove(z); os.makedirs(z)
                else: os.makedirs(z, exist_ok=True)
            for f in fs:
                q, z = os.path.join(w_, f), os.path.join(ziel_d, f); st_ = os.lstat(q)
                if _whiteout(st_):
                    if os.path.isdir(z) and not os.path.islink(z): shutil.rmtree(z)
                    elif os.path.lexists(z): os.remove(z)
                elif stat.S_ISLNK(st_.st_mode):
                    if os.path.lexists(z): os.remove(z)
                    os.symlink(os.readlink(q), z)
                else:
                    tmp = z + f".vz.{os.getpid()}.tmp"; shutil.copyfile(q, tmp); os.chmod(tmp, stat.S_IMODE(st_.st_mode)); os.replace(tmp, z)
                n += 1
    return n


def env_unterschied(a, b):
    """01.12.2026 (Kette 1201d starb hier mit TypeError: join ueber Tupel): Unterschied zweier RCPARK_-Signaturen als Text 'K=V, ...' (immer str)."""
    return ", ".join(sorted(f"{k}={v}" for k, v in set(a.items()) ^ set(b.items())))[:200]


def an_der_stelle(B, log, key, cmd, ok, notiz, env=None):
    """An der ALTEN Stelle (gesamtkette.lauf, Hauptfaden). -> (rc, ausgabe) wie linear, oder None (nichts vorgezogen / verworfen -> Aufrufer rechnet)."""
    P = FB._LAUFEND.get("vz:" + key)
    if P is None: return None
    t_w = time.time(); P.faden.join(); gew = round(time.time() - t_w)
    G = []
    if list(cmd) != P.argv: G.append("Befehl an der Stelle anders als vorgezogen: " + " ".join(cmd)[:200])
    if _env_sig(env) != P.env: G.append("RCPARK_-Umgebung anders: " + env_unterschied(_env_sig(env), P.env))
    if P.fehler or P.res is None: G.append(f"Nebenprozess abgebrochen: {P.fehler}")
    else:
        oom = SPa.oom_in([P.buf.getvalue(), P.res[1]] + ([open(P.teil, errors="replace").read()] if os.path.exists(P.teil) else []))
        if oom: G.append(f"OOM '{oom}'")
    if not G: G += FB.veraltet(P)
    if not G: G += _pruefen_schichten(P)
    if not G:
        a_ = _schreibt_aussen(P)
        if a_: G.append("schrieb ausserhalb der Overlay-Wurzeln: " + ", ".join(a_[:4]))
    if G:
        FB._verwerfen(P, B, notiz, "; ".join(G[:6])[:500], log); return None
    n = _uebernehmen(P)
    rc, out = P.res
    S = P.Bt["schritte"]
    for e in S:
        if e.get("stufe") == P.stufe: e["ok"] = rc in ok and e.get("ok", True) if "fehler" in e else rc in ok
    SPa.nachreichen(B, log, dict(stdout=P.buf.getvalue(), teil=P.teil, schritte=S))
    if os.path.exists(P.Bt["_pfad"]): os.remove(P.Bt["_pfad"])
    FB._LAUFEND.pop(P.name, None); FB.ordner_weg(P.sd)
    dauer = round((P.ende_t or time.time()) - P.t0)
    # 07.12.2026 (Kurzkette kurz_20261207_211625: traufe_foto '99 s gespart', aber vorbau_fototor wartete 99 s auf sie): Wartezeiten ANDERER Stufen auf diesen
    # Nebenprozess (fliessband.vor_stufe/vor_gruppe, Eintraege '... N s' in P.gewartet) abziehen - sonst meldet das Log Gewinn, wo keiner war.
    w_ = sum(int(x.rsplit(" ", 2)[-2]) for x in P.gewartet if str(x).endswith(" s") and str(x).rsplit(" ", 2)[-2].isdigit())
    netto = max(0, dauer - gew - w_)
    notiz(B, f"parallel_vorziehen_{P.stufe}", True, rc=rc, dauer_s=dauer, gewartet_an_der_stelle_s=gew, andere_warteten_s=w_, gespart_s=netto, uebernommen=n,
          gewartet=P.gewartet[:8], lesemenge=getattr(P, "lesemenge", None))
    print(f"    VORZIEHEN {P.stufe}: uebernommen ({n} Pfade, {dauer} s gerechnet, hier {gew} s gewartet, andere Stufen warteten {w_} s -> netto {netto} s gespart)", flush=True)
    return rc, out


# ---------------------------------------------------------------- Plan aus einem Vorlauf
def plan_bilden(bericht, spur, kettenlog, ziel, job="", wurzeln=None, auslastung=None, stufen_graph=None, min_s=MIN_S, lauf_wurzeln=None, ersetzen=None):
    """lauf_wurzeln/ersetzen (07.12.2026, KURZKETTE/Teilbau, tools/kurzkette.vorzieh_plan): Spur stammt aus dem VOLLEN Lauf (Pfade unter 'wurzeln'), Befehle
    und Bericht aus einem frueheren Teilbau mit anderem Ausgabeordner. Dann: 'schreibt ausserhalb' wird gegen 'wurzeln' (Pfadraum der Spur) geprueft, Overlay-
    Wurzeln jeder Stufe = lauf_wurzeln (Pfadraum DIESES Laufs), argv-Teile alt -> neu nach 'ersetzen' {alt: neu}. Alles andere wie im vollen Lauf."""
    import ablaufplaner as AP, kette_grenze as KG
    St, _ = KG.stufen(bericht, 1)
    SP = AP.bedingt_ergaenzen(KG.spur_zuordnen(St, spur), stufen_graph or AP.STUFEN_GRAPH_JSON)
    frei0 = KG.auslastung_je_stufe(St, KG.proben_lesen(auslastung)) if auslastung else None
    R = AP.simulieren(St, SP, frei0, None, {}, fliessband=None)          # keine ANNAHME-Kandidaten: nur Spur-Abhaengigkeiten
    P = sorted(R["pakete_annahme"], key=lambda p: p["id"]); ix = {p["id"]: i for i, p in enumerate(P)}
    befehle = argv_aus_log(kettenlog)
    R0 = os.path.realpath(wurzeln[0]) if wurzeln else None                    # erste Wurzel = Repo der Kette (cwd der Stufen)
    wurzeln = sorted({os.path.realpath(w) for w in (wurzeln or [])})
    fb_tore = {r.get("tor") for r in (AP._graph_json(stufen_graph or AP.STUFEN_GRAPH_JSON).get("fliessband") or [])}
    zaehl = {}; keys = []
    for p in P:
        k = zaehl.get(p["stufe"], 0); zaehl[p["stufe"]] = k + 1; keys.append((p["stufe"], k))
    out, weg = [], {}
    for i, p in enumerate(P):
        name, k = keys[i]
        def nein(g): weg.setdefault(g, []).append(name)
        if p.get("abh") != "spur": nein("Abhaengigkeit nicht aus Spur"); continue
        if p["dauer_s"] < min_s: nein(f"kuerzer {min_s} s"); continue
        if name in fb_tore: nein("Fliessband-Tor"); continue
        if SPa.bedarf(name) is None: nein("Bedarf ungemessen"); continue
        d = [ix[h] for h in p.get("haengt_an") or [] if h in ix]
        s = (max(d) + 1) if d else 0
        if s >= i: nein("keine Vorziehung moeglich"); continue
        a = (befehle.get(name) or [None] * (k + 1))[k] if k < len(befehle.get(name) or []) else None
        if not a: nein("Befehl unbekannt/gekuerzt"); continue
        if "tools/bauen_abnehmen.sh" in a: nein("Bau"); continue
        if any(x.endswith("gesamtkette_bericht.json") for x in p.get("liest") or []): nein("liest Kettenbericht"); continue
        F = FB._fluechtig()
        aussen = [x for x in p.get("schreibt") or [] if not FB._ist_fluechtig(x, F) and not x.startswith("/tmp/") and not _unter(x, wurzeln)]
        if aussen: nein("schreibt ausserhalb der Wurzeln"); continue
        w_ = (sorted({os.path.realpath(w) for w in lauf_wurzeln}) if lauf_wurzeln else
              sorted({w for x in p.get("schreibt") or [] for w in wurzeln if _unter(x, [w])} | ({R0} if R0 else set())))
        for alt, neu in (ersetzen or {}).items(): a = [x.replace(alt, neu) for x in a]
        out.append(dict(stufe=name, k=k, start_vor=f"{keys[s][0]}#{keys[s][1]}", vorgezogen_um=i - s, dauer_s=p["dauer_s"],
                        argv=[x.replace(job, "{JOB}") if job else x for x in a], wurzeln=w_, haengt_an=p.get("haengt_an")))
    return dict(quelle=os.path.basename(os.path.dirname(bericht)) + " / " + os.path.basename(kettenlog), ziel=ziel, zeit=time.strftime("%Y-%m-%d %H:%M"),
                hinweis="erzeugt mit tools/vorziehen.py --plan; Abhaengigkeiten aus Datei-Spur (ablaufplaner haengt_an); Befehle aus dem Kettenlog des Vorlaufs",
                pakete=out, nicht=dict((g, sorted(set(v))[:40]) for g, v in weg.items()))


def argv_aus_log(pfad):
    """Kettenlog '[hh:mm:ss] name: befehl' -> {name: [argv je Vorkommen | None wenn gekuerzt (220 Zeichen)]} - nur der LETZTE Lauf im Log.
    pfad *.jsonl = <daten>/stufen_befehle.jsonl (gesamtkette._befehl_merken, volle argv, ab 01.12.2026): Eintraege des letzten Jobs."""
    import re
    if pfad.endswith(".jsonl"):
        Z = [json.loads(z) for z in open(pfad) if z.strip()]
        job = Z[-1].get("job") if Z else None; out = {}
        for e in Z:
            if e.get("job") != job: continue
            n, k = e["schluessel"].rsplit("#", 1); L = out.setdefault(n, [])
            while len(L) <= int(k): L.append(None)
            L[int(k)] = e["argv"]
        return out
    rx = re.compile(r"^\[\d\d:\d\d:\d\d\] ([\w.\-]+): (.*)$"); out = {}
    for z in open(pfad, errors="replace"):
        z = z.rstrip("\n")
        if z.startswith("[") and "KETTE im Namensraum" in z: out = {}
        m = rx.match(z)
        if not m or m.group(1).isupper(): continue
        c = m.group(2)
        out.setdefault(m.group(1), []).append(c.split(" ") if len(c) < 220 and '"' not in c and "'" not in c else None)
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("--plan", action="store_true"); ap.add_argument("--bericht"); ap.add_argument("--spur"); ap.add_argument("--log")
    ap.add_argument("--ziel"); ap.add_argument("--job", default=""); ap.add_argument("--aus"); ap.add_argument("--auslastung")
    ap.add_argument("--wurzel", action="append", default=[])
    a = ap.parse_args(argv)
    if not (a.plan and a.bericht and a.spur and a.log and a.ziel): ap.print_help(); return 2
    from pfade import ROOT
    W = a.wurzel or [ROOT, f"/media/oem/scan/rc-park_daten/{a.ziel}", f"/media/oem/rcdaten/rc-park_bestand/{a.ziel}"]
    P = plan_bilden(a.bericht, a.spur, a.log, a.ziel, a.job, W, a.auslastung)
    aus = a.aus or plan_pfad(a.ziel)
    json.dump(P, open(aus, "w"), indent=1, ensure_ascii=False)
    print(f"VORZIEH-PLAN {aus}: {len(P['pakete'])} Stufen vorziehbar ({sum(p['dauer_s'] for p in P['pakete']) / 60:.1f} min Stufenzeit); nicht: " +
          ", ".join(f"{g} {len(v)}" for g, v in P["nicht"].items()))
    for p in P["pakete"]: print(f"  {p['stufe']}#{p['k']} ({p['dauer_s']:.0f} s) vor {p['start_vor']} (um {p['vorgezogen_um']} Stufen)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
