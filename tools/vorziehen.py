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


# 16.12.2026 P-O (Kurzlaeufe 161602/150641/142148): zwei Abbrueche, die nur am Vorziehen lagen, nicht an der Stufe.
# (a) BLOCK_OK: Glied endet regulaer mit rc != 0 (koerper_schleife rc 3, seriell ok=(0, 3)) -> der Block-Faden brach ab, rund_umriss + rund_huelle
#     (~130 s) liefen jedes Mal linear nach. Jetzt gilt je Glied dessen ok (stufen_befehle.jsonl 'ok', sonst lauf()-Aufruf in gesamtkette.py).
# (b) EZ_EIGEN: vorgezogene Stufe und Hauptfaden schrieben dieselbe <audit>/eingabe_zaehlung.json(.sperre) -> 'nach dem Start auch real geaendert'
#     -> verworfen (durchfahrt_innen 224-253 s + 178 s Warten). Jetzt zaehlt die vorgezogene Stufe in eine eigene JSON im Overlay-Ordner
#     (RCPARK_EINGABE_ZAEHLUNG_NEBEN, jeder Eintrag merkt sein Ziel); an der alten Stelle uebernommen = eingespielt (eingabe_zaehlung.neben_einspielen).
# Schalter fuer das alte Verhalten: RCPARK_VORZIEHEN_BLOCK_OK=0, RCPARK_VORZIEHEN_EZ_EIGEN=0. Test tools/test_vorziehen_ok_zaehlung.py.
def _block_ok_an(): return os.environ.get("RCPARK_VORZIEHEN_BLOCK_OK", "1") != "0"
def _ez_eigen_an(): return os.environ.get("RCPARK_VORZIEHEN_EZ_EIGEN", "1") != "0"


def ok_aus_code(pfad=None):
    """{stufe: ok} aus den lauf(B, "<stufe>", ..., ok=(..)) -Aufrufen in gesamtkette.py (eine Zeile; Rueckfall fuer Plaene aus stufen_befehle.jsonl ohne 'ok')."""
    import re
    try: src = open(pfad or os.path.join(os.path.dirname(os.path.abspath(__file__)), "gesamtkette.py"), encoding="utf-8").read()
    except OSError: return {}
    out = {}
    for z in src.splitlines():
        for seg in z.split('lauf(B, "')[1:]:                                                 # je Aufruf bis zum naechsten auf derselben Zeile
            n = seg.split('"', 1)[0]; o = re.search(r"\bok=\(([\d, ]+)\)", seg)
            if o and re.fullmatch(r"[\w.\-]+", n): out.setdefault(n, [int(v) for v in o.group(1).split(",") if v.strip()])
    return out


def _glied_ok(x):
    """ok-Menge eines vorgezogenen Glieds (Plan-Eintrag x)."""
    if not _block_ok_an(): return (0,)
    o = x.get("ok") or ok_aus_code().get(x["stufe"])
    return tuple(int(v) for v in o) if o else (0,)


def _mit_ez(c_, sd, name):
    """Befehl mit eigener Zaehl-JSON im Overlay-Ordner (Schalter RCPARK_VORZIEHEN_EZ_EIGEN). -> (befehl, pfad oder None)."""
    if not _ez_eigen_an(): return c_, None
    p = os.path.join(sd, f"ez_{name}.json")
    return ["env", f"RCPARK_EINGABE_ZAEHLUNG_NEBEN={p}"] + list(c_), p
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
        for g in E.get("block") or []: _PLAN[f"{g['stufe']}#{g['k']}"] = E          # 08.12.2026 Kettenblock: jedes Glied hat eine alte Stelle
    return f"VORZIEHEN: an, {len(_PLAN)} Stufen im Plan ({os.path.basename(p)}, Vorlauf {P.get('quelle', '?')})"


def _env_sig(env=None):
    env = os.environ if env is None else env
    return {k: v for k, v in env.items() if k.startswith("RCPARK_") and k not in ("RCPARK_SPUR_AKTIV",)}


def schluessel(name):
    """Vorkommen zaehlen (nur Hauptfaden). -> 'name#k'."""
    k = _ZAEHLER.get(name, 0); _ZAEHLER[name] = k + 1
    return f"{name}#{k}"


def cache_treffer(name, argv, env=None):
    """17.12.2026 B4b2 (Nullpaar kurz_20261217_154736/163507): vorgezogene Stufen laufen als 'env ..._NEBEN=<fliessband_vz_<zufall>> unshare ...' mit eigener
    strace-Spur -> je Lauf anderer Befehl, nie ein Stufen-Cache-Treffer und kein Eintrag. Haette die Stufe AN IHRER STELLE einen Treffer (gleicher Befehl,
    gleiche Eingaben laut stufen_spur_cache.suchen), wird sie nicht vorgezogen: dort kostet sie Sekunden statt Minuten. -> Eintrag-id oder None.
    Ein Treffer hier ist nur eine Vorhersage; aendert sich ein Eingang bis zur Stelle, rechnet die Stufe dort normal (nur Parallelitaet verloren)."""
    env = os.environ if env is None else env
    if env.get("RCPARK_STUFEN_CACHE") != "1" or env.get("RCPARK_SPUR_AKTIV") == "1": return None
    try:
        import stufen_spur_cache as SSC
        E_, _ = SSC.suchen(name, argv, env)
        return E_["id"] if E_ else None
    except Exception: return None


def _ohne_temp(Z, sd):
    """Zusammenfassung der Fliessband-Spur ohne die Temp-Pfade des Nebenprozesses (Schnappschuss-Ordner sd, 'fliessband_vz_*'): sie stehen nie in einem Cache-Eintrag."""
    sd = (sd or "").rstrip("/"); S = {sd, os.path.realpath(sd)} - {""}
    weg = lambda p: "fliessband_vz_" in p or any(p == x or p.startswith(x + "/") for x in S)
    return {k: ([p for p in v if not weg(p)] if isinstance(v, list) else v) for k, v in Z.items()}


def cache_speichern(P, cmd, rc, out, env=None, Z=None):
    """18.12.2026 (Zweig cache-fliessband-1218): uebernommene vorgezogene Stufe -> Stufen-Cache-Eintrag aus ihrer EIGENEN Spur (P.roh; gesamtkette._lauf_einmal macht fuer sie
    keine zweite Spur, sonst blieb jeder Eintrag aus). Schluessel = Befehl an der alten Stelle (cmd, nicht der Overlay-Befehl). Nur bei RCPARK_STUFEN_CACHE=1.
    In-place-Stufen (lesen_vor_schreiben) bekommen hier keinen Eintrag (Eingangs-Abdruck VOR dem Start fehlt). -> (id | None, Grund)."""
    env = os.environ if env is None else env
    import stufen_spur_cache as SSC, datei_spur as DS
    if not SSC.an(env): return None, "Stufen-Cache aus"
    if env.get("RCPARK_SPUR_AKTIV") == "1": return None, "aeussere Spur aktiv"
    try:
        if Z is None:
            if not os.path.exists(P.roh) or os.path.getsize(P.roh) == 0: return None, "Spur leer (strace lief nicht)"
            Z = DS.zusammenfassen(DS.kanonisch(DS.lesen(P.roh)), ohne=("/tmp",))
        Z = _ohne_temp(Z, P.sd)
        if Z.get("lesen_vor_schreiben"): return None, "In-place-Stufe (liest und ueberschreibt dieselbe Datei) - kein Eingangs-Abdruck aus der Fliessband-Spur"
        ez = None
        if getattr(P, "ez", None) and os.path.exists(P.ez): ez = open(P.ez).read()
        return SSC.speichern(P.stufe, list(cmd), env, Z, P.t0, rc, out, None, ez=ez)
    except Exception as x: return None, f"{type(x).__name__}: {x}"[:200]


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


def ns_befehl(cmd, schichten, roh, cwd=None, unten=None):
    """cmd unter strace in einem Namensraum mit Overlay je (wurzel, oben, arbeit). unten (08.12.2026 Kettenblock) = {wurzel: [obere Schichten der Vorglieder,
    juengste zuerst]} -> zusaetzliche untere Schichten ueber der echten Wurzel (das Glied sieht die Ausgaben seiner Vorglieder, nicht den realen Stand)."""
    import shlex, datei_spur as DS
    unten = unten or {}
    m = "; ".join(f"mount -t overlay overlay -o lowerdir={shlex.quote(':'.join(list(unten.get(w) or []) + [w]))},upperdir={shlex.quote(o)},"
                  f"workdir={shlex.quote(a)} {shlex.quote(w)}" for w, o, a in schichten)
    return ["unshare", "-rm", "sh", "-c", f"set -e; {m}; cd {shlex.quote(cwd or _CWD[0] or os.getcwd())}; exec \"$@\"", "sh"] + DS.befehl(cmd, roh)


def starten(B, key, log, lauf, notiz, env=None):
    """Vor der Stufe `key` (Hauptfaden): alle Plan-Stufen mit start_vor == key als Nebenprozess starten, sofern Budget frei (sonst NICHT starten -> linear)."""
    env = os.environ if env is None else env
    _GELAUFEN.add(key)
    for E in _START.get(key, []):
        k = f"{E['stufe']}#{E['k']}"; name = E["stufe"]
        if k in _GELAUFEN or ("vz:" + k) in FB._LAUFEND: continue
        if E.get("block"):
            _block_starten(B, key, E, log, lauf, notiz, env); continue
        b = SPa.bedarf(name, None, env); ram, gpu = FB.budget(env)
        lauf_b = [P0.bedarf for P0 in FB._LAUFEND.values() if P0.faden.is_alive()]
        g = ("Bedarf ungemessen" if b is None else
             f"Budget: RAM {b[0]}+{sum(x[0] for x in lauf_b)} > {ram}" if b[0] + sum(x[0] for x in lauf_b) > ram else
             f"Budget: VRAM {b[1]}+{sum(x[1] for x in lauf_b)} > {gpu}" if b[1] + sum(x[1] for x in lauf_b) > gpu else None)
        pg = FB.parallelgruppe(name, env)                               # 04.12.2026: Gruppenmitglied (RCPARK_STUFEN_PARALLEL=1) laeuft dort, nicht doppelt vorgezogen
        if pg: g = f"laeuft in Parallelgruppe '{pg}' ({SPa.SCHALTER}=1, stufen_parallel.GRAPH) - nicht vorgezogen"
        w = [x for x in E.get("wurzeln") or [] if os.path.realpath(x) in _WURZELN]
        if g is None and len(w) != len(E.get("wurzeln") or []): g = f"Overlay-Wurzel fehlt in diesem Lauf ({E.get('wurzeln')} vs {_WURZELN})"
        if g is None:
            t_ = cache_treffer(name, _argv(E, env), env)
            if t_: g = f"Stufen-Cache-Treffer {t_} an ihrer Stelle - nicht vorgezogen"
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
        W = sys.stdout; c_, P.ez = _mit_ez(ns_befehl(P.argv, schichten, P.roh), sd, name); P.t0 = time.time(); P.ok = (0,)

        def faden(P=P, c_=c_, W=W):
            W.lokal.buf = P.buf
            try: P.res = lauf(P.Bt, P.stufe, c_, P.teil, ok=(0,), timeout=E.get("timeout"))
            except SystemExit as e: P.fehler = f"SystemExit {e.code}"
            except Exception as e: P.fehler = f"{type(e).__name__}: {e}"[:300]
            finally: P.ende_t = time.time()
        P.faden = threading.Thread(target=faden, name=f"vorziehen_{name}"); FB._LAUFEND[P.name] = P
        print(f"[{time.strftime('%H:%M:%S')}] VORZIEHEN {name} (#{E['k']}): startet vor {key} statt an ihrer Stelle (Overlay {sd}; RAM {b[0]}/{ram} VRAM {b[1]}/{gpu} MiB)", flush=True)
        P.faden.start()


def block_budget(G_, ram, gpu, lauf_b, env=None):
    """Budget-Entscheidung eines Kettenblocks (Bedarf = groesster der Glieder, Register stufen_bedarf.json) -> (grund | None, bedarf). Eigene Funktion fuer
    tools/test_bedarf_pss.py (15.12.2026: Block traufe_foto -> dachflaeche_foto 'Budget: RAM 15795+0 > 6800' wegen RSS-Summe eines fork-Pools)."""
    bs = [SPa.bedarf(g["stufe"], None, env) for g in G_]
    if any(b is None for b in bs): return "Bedarf ungemessen", None
    b = (max(x[0] for x in bs), max(x[1] for x in bs))
    if b[0] + sum(x[0] for x in lauf_b) > ram: return f"Budget: RAM {b[0]}+{sum(x[0] for x in lauf_b)} > {ram}", b
    if b[1] + sum(x[1] for x in lauf_b) > gpu: return f"Budget: VRAM {b[1]}+{sum(x[1] for x in lauf_b)} > {gpu}", b
    return None, b


def _block_starten(B, key, E, log, lauf, notiz, env):
    """08.12.2026 KETTENBLOCK: Glieder E['block'] nacheinander in EINEM Faden; Glied j sieht die oberen Schichten der Glieder < j (ns_befehl unten=),
    schreibt in eine eigene obere Schicht. Je Glied ein Paket 'vz:name#k' (an_der_stelle prueft + uebernimmt es an SEINER alten Stelle wie eine Einzelstufe).
    Budget = groesster Bedarf der Glieder (laufen nacheinander), nur am ersten Glied gebucht. Glied rc != 0 -> folgende Glieder laufen nicht (-> linear)."""
    G_ = E["block"]; ram, gpu = FB.budget(env)
    lauf_b = [P0.bedarf for P0 in FB._LAUFEND.values() if P0.faden.is_alive()]
    g, b = block_budget(G_, ram, gpu, lauf_b, env)
    for x in G_:
        pg = FB.parallelgruppe(x["stufe"], env)
        if pg and not g: g = f"Glied {x['stufe']} laeuft in Parallelgruppe '{pg}' - nicht vorgezogen"
        if f"{x['stufe']}#{x['k']}" in _GELAUFEN and not g: g = f"Glied {x['stufe']} schon vorbei"
    w = [x for x in E.get("wurzeln") or [] if os.path.realpath(x) in _WURZELN]
    if g is None and len(w) != len(E.get("wurzeln") or []): g = f"Overlay-Wurzel fehlt in diesem Lauf ({E.get('wurzeln')} vs {_WURZELN})"
    if g is None:
        t_ = [x["stufe"] for x in G_ if cache_treffer(x["stufe"], _argv(x, env), env)]
        if t_: g = f"Stufen-Cache-Treffer an ihrer Stelle fuer {', '.join(t_)} - Block nicht vorgezogen"
    if g:
        notiz(B, f"parallel_vorziehen_{E['stufe']}", True, gestartet=False, grund=g, start_vor=key, block=[x["stufe"] for x in G_]); return
    sd = FB.ordner("vz_blk_" + E["stufe"]); W_ = [os.path.realpath(x) for x in w]
    if not isinstance(sys.stdout, SPa._Weiche): sys.stdout = SPa._Weiche(sys.stdout)
    Wch = sys.stdout; import stufen_cache as SC
    zustand = dict(verworfen=None, offen=len(G_), sd=sd)
    PP = []
    for j, x in enumerate(G_):
        kj = f"{x['stufe']}#{x['k']}"; schichten = []
        for i, wz in enumerate(W_):
            o, a = os.path.join(sd, f"g{j}_oben{i}"), os.path.join(sd, f"g{j}_arbeit{i}"); os.makedirs(o); os.makedirs(a); schichten.append((wz, o, a))
        P = FB.Paket("vz:" + kj); P.stufe = x["stufe"]; P.sd = sd; P.bedarf = b if j == 0 else (0, 0); P.budget = (ram, gpu)
        P.ein = []; P.aus = []; P.quellen = []; P.schluessel = SC.frische_schluessel(ein=[]); P.schichten = schichten
        P.vorschichten = [(wz, o) for Q in reversed(PP) for (wz, o, _) in Q.schichten]
        P.argv = _argv(x, env); P.env = _env_sig(env); P.roh = os.path.join(sd, f"g{j}_spur_roh.txt"); P.teil = f"{log}.vz_{x['stufe']}.teil"
        if os.path.exists(P.teil): os.remove(P.teil)
        P.Bt = dict(schritte=[], _pfad=P.teil + ".bericht.json"); P.buf = io.StringIO(); P.t0 = time.time(); P.ok = _glied_ok(x); P.block = zustand
        P.ez = _mit_ez([], sd, f"g{j}")[1]
        P.timeout = x.get("timeout"); PP.append(P)

    def faden(PP=PP, Wch=Wch):
        for j, P in enumerate(PP):
            Wch.lokal.buf = P.buf
            unten = {wz: [o for (w2, o) in P.vorschichten if w2 == wz] for wz, _, _ in P.schichten}
            P.t0 = time.time()
            c_ = ns_befehl(P.argv, P.schichten, P.roh, unten=unten)
            if P.ez: c_ = ["env", f"RCPARK_EINGABE_ZAEHLUNG_NEBEN={P.ez}"] + c_
            try: P.res = lauf(P.Bt, P.stufe, c_, P.teil, ok=P.ok, timeout=P.timeout)
            except SystemExit as e: P.fehler = f"SystemExit {e.code}"
            except Exception as e: P.fehler = f"{type(e).__name__}: {e}"[:300]
            finally: P.ende_t = time.time()
            if P.res is None or P.res[0] not in P.ok:
                for Q in PP[j + 1:]: Q.fehler = f"Vorglied {P.stufe} im Block ohne rc {'/'.join(map(str, P.ok))} ({P.fehler or (P.res or ['?'])[0]}) - nicht gerechnet"; Q.ende_t = time.time()
                return
    t = threading.Thread(target=faden, name=f"vorziehen_blk_{E['stufe']}")
    for P in PP: P.faden = t; FB._LAUFEND[P.name] = P
    print(f"[{time.strftime('%H:%M:%S')}] VORZIEHEN BLOCK {' -> '.join(x['stufe'] for x in G_)}: startet vor {key} statt an ihren Stellen "
          f"(Overlay {sd}; RAM {b[0]}/{ram} VRAM {b[1]}/{gpu} MiB)", flush=True)
    t.start()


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
                if not stat.S_ISDIR(st_.st_mode) and st_.st_mtime >= P.t0 and not FB.wie_vorschicht(P, r):   # Kettenblock: Uebernahme eines Vorglieds
                    G.append(f"{r} nach dem Start auch real geaendert")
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
    G = []; blk = getattr(P, "block", None)
    if blk is not None: blk["offen"] -= 1
    if blk is not None and blk.get("verworfen"): G.append(f"Vorglied im Block verworfen ({blk['verworfen']}) - Glied las dessen Ausgaben")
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
        if blk is not None and not blk.get("verworfen"): blk["verworfen"] = P.stufe
        FB._verwerfen(P, B, notiz, "; ".join(G[:6])[:500], log); return None
    n = _uebernehmen(P)
    if getattr(P, "ez", None) and os.path.exists(P.ez):                                  # (b) eigene Zaehl-JSON an ihre Ziele (wie linear geschrieben)
        import eingabe_zaehlung as EZ
        print(f"    VORZIEHEN {P.stufe}: Eingabe-Zaehlung eingespielt ({EZ.neben_einspielen(P.ez)} Stellen)", flush=True)
    rc, out = P.res
    if rc in ok and rc != 124:                                                           # 18.12.2026: Eintrag aus der Fliessband-Spur (an der Stelle uebernommen = wie linear gerechnet)
        i_, g_ = cache_speichern(P, cmd, rc, out, env)
        if i_ or g_ != "Stufen-Cache aus": print(f"    STUFEN-CACHE {P.stufe}: " + (f"eintrag {i_} (aus Fliessband-Spur)" if i_ else f"kein Eintrag: {g_}")[:300], flush=True)
    S = P.Bt["schritte"]
    for e in S:
        if e.get("stufe") == P.stufe: e["ok"] = rc in ok and e.get("ok", True) if "fehler" in e else rc in ok
    SPa.nachreichen(B, log, dict(stdout=P.buf.getvalue(), teil=P.teil, schritte=S))
    if os.path.exists(P.Bt["_pfad"]): os.remove(P.Bt["_pfad"])
    FB._LAUFEND.pop(P.name, None)
    if blk is None or blk["offen"] <= 0: FB.ordner_weg(P.sd)          # Kettenblock: Schichten bleiben, bis das letzte Glied geprueft ist (Vorschicht-Vergleich)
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
    befehle = argv_aus_log(kettenlog); oks = ok_aus_log(kettenlog)
    R0 = os.path.realpath(wurzeln[0]) if wurzeln else None                    # erste Wurzel = Repo der Kette (cwd der Stufen)
    wurzeln = sorted({os.path.realpath(w) for w in (wurzeln or [])})
    fb_tore = {r.get("tor") for r in (AP._graph_json(stufen_graph or AP.STUFEN_GRAPH_JSON).get("fliessband") or [])}
    zaehl = {}; keys = []
    for p in P:
        k = zaehl.get(p["stufe"], 0); zaehl[p["stufe"]] = k + 1; keys.append((p["stufe"], k))
    out, weg = [], {}
    F = FB._fluechtig()

    def tauglich(i):
        """-> (Grund oder None, argv, Overlay-Wurzeln) fuer Stufe i OHNE Dauer- und Positionsregel (gilt fuer Einzelstufe und Kettenblock)."""
        p = P[i]; name, k = keys[i]
        if p.get("abh") != "spur": return "Abhaengigkeit nicht aus Spur", None, None
        if name in fb_tore: return "Fliessband-Tor", None, None
        if SPa.bedarf(name) is None: return "Bedarf ungemessen", None, None
        a = (befehle.get(name) or [None] * (k + 1))[k] if k < len(befehle.get(name) or []) else None
        if not a: return "Befehl unbekannt/gekuerzt", None, None
        if "tools/bauen_abnehmen.sh" in a: return "Bau", None, None
        if any(x.endswith("gesamtkette_bericht.json") for x in p.get("liest") or []): return "liest Kettenbericht", None, None
        aussen = [x for x in p.get("schreibt") or [] if not FB._ist_fluechtig(x, F) and not x.startswith("/tmp/") and not _unter(x, wurzeln)]
        if aussen: return "schreibt ausserhalb der Wurzeln", None, None
        w_ = (sorted({os.path.realpath(w) for w in lauf_wurzeln}) if lauf_wurzeln else
              sorted({w for x in p.get("schreibt") or [] for w in wurzeln if _unter(x, [w])} | ({R0} if R0 else set())))
        for alt, neu in (ersetzen or {}).items(): a = [x.replace(alt, neu) for x in a]
        return None, [x.replace(job, "{JOB}") if job else x for x in a], w_

    def start_pos(blk):
        d = {ix[h] for q in blk for h in P[q].get("haengt_an") or [] if h in ix} - set(blk)
        return (max(d) + 1) if d else 0

    # 08.12.2026 KETTENBLOCK (Echtlauf kurz_20261207_211625: Graph-Schranke 34,4 min, Vorziehen-Plan nur 40,5 von 42,8 min; Kurzlauf 105634: Schranke 17,4,
    # Einzel-Vorziehen 22,1 von 22,9 min). Ursache: eine Stufe, deren Abhaengigkeit DIREKT vor ihr liegt, ist einzeln nie vorziehbar ('keine Vorziehung
    # moeglich', 19 Stufen) - ganze Seitenaeste (z. B. koerper_schleife -> rund_umriss -> rund_huelle, 155 s neben traufe -> dach) blieben seriell.
    # Fix: zusammenhaengende Folge [i..m] des Hauptfadens als EIN Nebenprozess (Glieder nacheinander, jedes Glied liest die oberen Schichten der vorigen),
    # Abhaengigkeiten des Blocks = Abhaengigkeiten der Glieder ausserhalb des Blocks. Jedes Glied wird an SEINER alten Stelle geprueft und uebernommen.
    # Auswahl: Kandidaten (Einzelstufe = Block der Laenge 1) nach geschaetztem Gewinn min(Blockdauer, Hauptfaden-Dauer zwischen Start und alter Stelle),
    # gierig ohne Ueberlappung. Schalter RCPARK_VORZIEHEN_BLOCK=0 -> nur Einzelstufen (Verhalten bis 07.12.).
    T_ = [tauglich(i) for i in range(len(P))]
    block_an = os.environ.get("RCPARK_VORZIEHEN_BLOCK", "1") != "0"
    kand = []
    for i in range(len(P)):
        if T_[i][0]: continue
        for m in range(i, len(P) if block_an else i + 1):
            if m > i and T_[m][0]: break
            s = start_pos(range(i, m + 1))
            if s >= i: break                                                  # weitere Glieder fuegen nur Abhaengigkeiten hinzu: s faellt nie
            d_blk = sum(P[q]["dauer_s"] for q in range(i, m + 1))
            if d_blk < min_s: continue
            kand.append((min(d_blk, sum(P[q]["dauer_s"] for q in range(s, i))), i, m, s))
    belegt = set()
    for gew, i, m, s in sorted(kand, key=lambda x: (-x[0], x[1], x[2])):
        if gew <= 0 or belegt & set(range(i, m + 1)): continue
        belegt |= set(range(i, m + 1)); gl = []
        for q in range(i, m + 1):
            o_ = (oks.get(keys[q][0]) or [None] * (keys[q][1] + 1))[keys[q][1]] if keys[q][1] < len(oks.get(keys[q][0]) or []) else None
            gl.append(dict(stufe=keys[q][0], k=keys[q][1], argv=T_[q][1], dauer_s=P[q]["dauer_s"], wurzeln=T_[q][2], **({"ok": o_} if o_ else {})))
        E = dict(stufe=keys[i][0], k=keys[i][1], start_vor=f"{keys[s][0]}#{keys[s][1]}", vorgezogen_um=i - s, dauer_s=sum(x["dauer_s"] for x in gl),
                 argv=gl[0]["argv"], wurzeln=sorted({w for x in gl for w in x["wurzeln"]}), gewinn_s=round(gew, 1),
                 haengt_an=sorted({h for q in range(i, m + 1) for h in P[q].get("haengt_an") or [] if h in ix and not i <= ix[h] <= m}))
        if m > i: E["block"] = gl
        out.append((i, E))
    out = [E for _, E in sorted(out, key=lambda x: x[0])]
    for i, p in enumerate(P):
        if i in belegt: continue
        name = keys[i][0]
        g = T_[i][0] or (f"kuerzer {min_s} s" if p["dauer_s"] < min_s else "keine Vorziehung moeglich")
        weg.setdefault(g, []).append(name)
    return dict(quelle=os.path.basename(os.path.dirname(bericht)) + " / " + os.path.basename(kettenlog), ziel=ziel, zeit=time.strftime("%Y-%m-%d %H:%M"),
                hinweis="erzeugt mit tools/vorziehen.py --plan; Abhaengigkeiten aus Datei-Spur (ablaufplaner haengt_an); Befehle aus dem Kettenlog des Vorlaufs",
                pakete=out, nicht=dict((g, sorted(set(v))[:40]) for g, v in weg.items()))


def ok_aus_log(pfad):
    """<daten>/stufen_befehle.jsonl -> {name: [ok je Vorkommen | None]} (16.12.2026, gesamtkette._befehl_merken schreibt ok); Kettenlog *.log -> {}."""
    if not pfad.endswith(".jsonl"): return {}
    Z = [json.loads(z) for z in open(pfad) if z.strip()]
    job = Z[-1].get("job") if Z else None; out = {}
    for e in Z:
        if e.get("job") != job: continue
        n, k = e["schluessel"].rsplit("#", 1); L = out.setdefault(n, [])
        while len(L) <= int(k): L.append(None)
        L[int(k)] = e.get("ok")
    return out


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
