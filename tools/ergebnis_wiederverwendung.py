#!/usr/bin/env python3
"""ergebnis_wiederverwendung.py - STUFENERGEBNIS EINES VORLAUFS UEBERNEHMEN, WENN STL + EINGABEN + CODE GLEICH SIND (10.12.2026, Plan B1 Laufzeit).
Synonyme: Ergebnis wiederverwenden, Vorlauf uebernehmen, gleiches STL, Inhalts-Schluessel, Stufen-Cache ueber Laeufe, Finder nicht doppelt rechnen.
Verwandt/Vorlaeufer: tools/stufen_cache.py (frische_schluessel, inhalt - hier wiederverwendet; Ablage dort nur fuer EINEN Pfadsatz), tools/bau_cache.py
(Lesemenge per strace, umgebung, STAT_STATT_HASH - wiederverwendet), tools/datei_spur.py (strace-Spur), tools/code_stand.py (fein = erreichbarer Code),
tools/fliessband.py (Abdruck der Lesemenge). Neu hier: Pfade jedes Laufs werden auf Platzhalter normalisiert (<LAUF>, <REPO>, ...), damit ein Ergebnis
aus kurz_<A> in kurz_<B> gilt - stufen_cache/bau_cache treffen ueber Laufordner nie, weil jeder Kurzlauf einen eigenen Ordner hat.

WARUM (Befund 10.12.2026): fuenf Kurzketten bauten bytegleich dieselbe STL (md5 c69d44d1), rechneten aber je Lauf Finder (~300 s), Erfindungs-Tor (~80 s)
und Bestenliste neu. Offline-Messung (Bericht B1, Doku/projekt/pipeline/laufzeit.md): bei gleichem STL + gleichem erreichbarem Code waren die Ausgaben nach
Normalisierung (Laufpfad, Zeitfelder) bytegleich; mit dem groben Code-Stand (ganze Importdateien) waere nur 1 von 18 Stufenlaeufen uebernehmbar gewesen.

SCHLUESSEL (beides muss stimmen):
  INHALT einer Eingabe = Text: Laufpfade -> Platzhalter, Zeitstempel -> <Z> (objekt.json traegt den Laufpfad, annahme_register.json die Teilbau-Zeit -
           roh waeren sie in JEDEM Kurzlauf 'anders'); Binaer: Bytes (.npz Mitglieds-CRC).
  KOPF   = stufen_cache.frische_schluessel(werte = Inhalt der Dateien, die als Argument im Befehl stehen (u. a. das STL) + Stufenname + Befehl normalisiert
           + code_stand(<werkzeug>, fein=True) (erreichbarer Code samt tools-Importen und per Unterprozess gestarteter Werkzeuge) + Umgebung ohne Fluechtiges).
  LESEMENGE = alles, was die Stufe beim Rechnen las (strace): Inhalt je gelesener Datei (Bibliotheken/venv: Groesse+mtime), Namensliste je gelistetem
           Ordner, 'fehlt' je vergeblich gesuchter Datei, Art+Groesse je nur gepruefter Datei. Ausgenommen: eigener Ausgabeordner, Code-Dateien des
           Werkzeugordners (stehen im Kopf), fluechtige Ordner (Temp, inhaltsadressierte Caches, ~/.cache, GPU-Warteschlange).
TREFFER: Ausgaben (alle Dateien, die die Stufe in ihren Ausgabeordner schrieb) zurueck, Platzhalter -> Pfade DIESES Laufs, Zeitstempel des Quell-Stufenlaufs
  (JJJJ-MM-TT HH:MM:SS im Fenster Start..Ende) -> jetzt; Konsolenausgabe des Quelllaufs ins Log; <aus>/.wiederverwendet.json nennt Quelle + Schluessel.
  Zeile 'WIEDERVERWENDET <stufe>: ... gespart N s'. KEIN Treffer: Zeile 'WIEDERVERWENDUNG <stufe>: RECHNEN - <Grund>' (laut, nie still), rechnen unter strace,
  Eintrag nur wenn rc in ok_rc, Lesemenge vorhanden, NICHTS ausserhalb des Ausgabeordners geschrieben (sonst fehlte beim Treffer eine Nebenwirkung) und
  keine Eingabe waehrend des Laufs geaendert.
FREIGABE: nur Stufen mit Nullpaar-Beleg in tools/wiederverwendung_freigabe.json (zwei Laeufe, gleiches STL + Code, Ausgaben normalisiert bytegleich) -
  nicht-deterministische / GPU-verrauschte Stufen ohne Beleg rechnen immer (Zeile nennt den Grund). Schalter RCPARK_WIEDERVERWENDUNG=0 = alles rechnen.
GUARD + RUECKFALL: jeder Fehler in Pruefen/Zurueckschreiben -> rechnen (Grund im Log); fehlt strace oder laeuft eine aeussere Spur -> rechnen, kein Eintrag.
ANNAHME: eine Stufe entscheidet nicht nach Zeitstempeln IN ihren Eingaben (die sind normalisiert); nur gepruefte (stat) Dateien zaehlen mit Art+Groesse, nicht mtime (Laufkopien haben eigene mtime); eine Stufe, die Daten nur per mtime vergleicht,
  waere nicht erfasst. Ablage: RCPARK_WIEDERVERWENDUNG_DIR (Standard <RCPARK_CACHE_WURZEL|/media/oem/scan/rc-park_tmp>/wiederverwendung)/<stufe>/<kopf>/.
Test: tools/test_ergebnis_wiederverwendung.py. Nur Standardbibliothek.
CLI: ergebnis_wiederverwendung.py zeigen [stufe]
"""
import os, re, sys, json, time, shutil, hashlib, tempfile, subprocess

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import stufen_cache as SC
import datei_spur as DS
import bau_cache as BC

SCHALTER = "RCPARK_WIEDERVERWENDUNG"
FLUECHTIG_ENV = "RCPARK_WIEDERVERWENDUNG_FLUECHTIG"   # zusaetzliche inhaltsadressierte Arbeitsordner (os.pathsep-Liste), siehe _fluechtig
FREIGABE = os.path.join(T, "wiederverwendung_freigabe.json")
MAX_EINTRAEGE = 4             # je Stufe (Finder ~8 MB, Bestenliste ~2 MB, Erfindung ~0,5 MB je Eintrag)
MIN_FREI_GB = 15              # wie stufen_cache/bau_cache (Mindestplatz scan)
TEXT_MAX_MB = 64              # groessere Dateien als Bytes (keine Normalisierung), Lesen ganzer Riesentexte vermeiden
# 10.12. Probe erfindung_tor: strace ohne Filter im Kernel 156,7 s statt ~85 s (jeder Systemaufruf haelt an, CUDA-ioctl/futex); --seccomp-bpf haelt nur die
# verfolgten Dateiaufrufe an. RCPARK_WIEDERVERWENDUNG_SECCOMP=0 schaltet ab (aeltere strace-Versionen).
SECCOMP = os.environ.get("RCPARK_WIEDERVERWENDUNG_SECCOMP", "1") != "0"
_ZEIT = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")
_ZFMT = "%Y-%m-%d %H:%M:%S"


def an(env=None):
    return (os.environ if env is None else env).get(SCHALTER, "1") != "0"


def ablage(env=None):
    env = os.environ if env is None else env
    if env.get("RCPARK_WIEDERVERWENDUNG_DIR"): return env["RCPARK_WIEDERVERWENDUNG_DIR"]
    import pfade
    return os.path.join(env.get("RCPARK_CACHE_WURZEL") or pfade.CACHE_WURZEL_STD, "wiederverwendung")


def freigabe(name, datei=None):
    """-> (frei, grund). Freigabe nur mit Nullpaar-Beleg (Liste 'nullpaar' mit >= 2 Laeufen)."""
    try: F = json.load(open(datei or FREIGABE)).get("stufen") or {}
    except (OSError, ValueError) as e: return False, f"Freigabe-Register unlesbar ({type(e).__name__})"
    e = F.get(name)
    if not e: return False, f"nicht freigegeben (kein Nullpaar-Beleg in {os.path.basename(datei or FREIGABE)})"
    if len(e.get("nullpaar") or []) < 2: return False, "Freigabe ohne Nullpaar (>= 2 Laeufe mit bytegleicher Ausgabe noetig)"
    return True, "freigegeben (Nullpaar " + ", ".join(map(str, e["nullpaar"][:3])) + ")"


def _fluechtig(env):
    w = [tempfile.gettempdir(), os.path.expanduser("~/.cache"), os.path.expanduser("~/.nv"), "/media/oem/scan/rc-park_tmp", "/media/oem/rcdaten/tmp",
         env.get("RCPARK_CACHE_WURZEL") or "", "/media/oem/scan/rc-park_daten/lod2_cache"]
    # 12.12.2026 (fassaden_kette je Wand): weitere INHALTSADRESSIERTE Arbeitsordner des Aufrufers (z. B. tiefe_lokal/<wand>_fein mit fused_schluessel-Ablage),
    # Liste mit os.pathsep. Nur Ordner eintragen, deren Inhalt per Schluessel aus gelesenen Eingaben gewaehlt wird - sonst ginge eine Eingabe still verloren.
    w += [x for x in (env.get(FLUECHTIG_ENV) or "").split(os.pathsep) if x]
    try:
        import gpu_slot; w += [gpu_slot.DIR]
    except Exception: pass
    out = set()
    for x in w:
        if x: out.add(x.rstrip("/")); out.add(os.path.realpath(x).rstrip("/"))
    return tuple(sorted(out))


def _unter(p, d):
    d = d.rstrip("/"); return p == d or p.startswith(d + "/")


def _ist_fluechtig(p, F, W):
    """Fluechtig = unter Temp/Cache-Ordner UND nicht unter einer Laufwurzel (ein Laufordner in /tmp bleibt Eingabe)."""
    if p.endswith("/__pycache__") or "/__pycache__/" in p: return True    # Bytecode-Ablage (wird neu erzeugt, Quelle zaehlt im Kopf)
    return any(_unter(p, f) for f in F) and not any(_unter(p, q) for q, _ in W["hin"])


def wurzeln(paare):
    """[(platzhalter, pfad)] -> dict(hin=[(pfad, platzhalter)] inkl. realpath, laengste zuerst (verschachtelte Ordner); zurueck=[(platzhalter, abspath)])."""
    hin, zur = set(), []
    for ph, p in paare:
        if not p: continue
        a = os.path.abspath(p).rstrip("/"); zur.append((ph, a))
        for q in {a, os.path.realpath(p).rstrip("/")}: hin.add((q, ph))
    return dict(hin=sorted(hin, key=lambda x: -len(x[0])), zurueck=sorted(zur, key=lambda x: -len(x[0])))


def norm(s, W):
    for p, ph in W["hin"]: s = s.replace(p, ph)
    return s


def denorm(s, W):
    for ph, p in W["zurueck"]: s = s.replace(ph, p)
    return s


def werkzeug_von(cmd):
    return next((str(x) for x in cmd if str(x).endswith(".py") and os.path.isfile(str(x))), None)


def inhalt(p, W):
    """Inhalt-Fingerabdruck einer Eingabe UNABHAENGIG VOM LAUF: Text (kein NUL, utf-8) mit Laufpfaden -> Platzhalter und Zeitstempeln -> <Z>
    (objekt.json traegt den Laufpfad, annahme_register.json die Schreibzeit des Teilbaus - Messung 10.12.: sonst in JEDEM Kurzlauf 'anders');
    sonst stufen_cache.inhalt (Bytes, .npz ueber Mitglieds-CRC)."""
    if not os.path.isfile(p) or p.endswith(".npz"): return SC.inhalt(p)
    with open(p, "rb") as f: kopf_ = f.read(8192)
    if b"\0" in kopf_ or os.path.getsize(p) > TEXT_MAX_MB * 2**20: return SC.inhalt(p)
    try: t = open(p, "rb").read().decode("utf-8")
    except UnicodeDecodeError: return SC.inhalt(p)
    return "t:" + hashlib.sha1(_ZEIT.sub("<Z>", norm(t, W)).encode("utf-8")).hexdigest()


def kopf(name, cmd, W, env, werkzeug=None, umgebung_ohne=()):
    """-> (schluessel, roh). Code fein (erreichbar), Argument-Dateien per Inhalt, Befehl/Umgebung normalisiert."""
    import code_stand as CS
    w = werkzeug or werkzeug_von(cmd)
    if not w: raise ValueError("kein Werkzeug (.py) im Befehl - Code-Stand Pflicht (Lehre 22.11.)")
    code = CS.code_stand(w, wurzel=os.path.dirname(os.path.abspath(w)), fein=True)
    ein = [str(x) for x in cmd if os.path.isfile(str(x)) and str(x) != w]
    umg = {k: norm(v, W) for k, v in BC.umgebung(env).items() if k not in (SCHALTER, FLUECHTIG_ENV) and k not in umgebung_ohne}
    roh = dict(name=name, cmd=[norm(str(x), W) for x in cmd], code=code, umgebung=hashlib.sha1(json.dumps(umg, sort_keys=True).encode("utf-8", "surrogateescape")).hexdigest()[:16],
               ein={norm(p, W): inhalt(p, W) for p in ein})
    return SC.frische_schluessel(werte=roh), roh


def abdruck(p, art, W):
    """Fingerabdruck eines Pfads nach Rolle (R gelesen, L gelistet, N gesucht/fehlte, S nur geprueft)."""
    if art == "N": return "fehlt" if not os.path.lexists(p) else "da"
    if not os.path.lexists(p): return "fehlt"
    if os.path.isdir(p):
        if art != "L": return "d"
        try: return "L:" + hashlib.sha1("\n".join(sorted(os.listdir(p))).encode("utf-8", "surrogateescape")).hexdigest()
        except OSError: return "unlesbar"
    if art == "S": return f"f{os.path.getsize(p)}"
    if p.startswith(BC.STAT_STATT_HASH):
        s = os.stat(p); return f"s{s.st_size}:{s.st_mtime_ns}"
    return inhalt(p, W)


def lesemenge(Z, aus, W, werkzeug, env):
    """strace-Zusammenfassung -> {pfad_normalisiert: [rolle, abdruck]}."""
    F = _fluechtig(env); wd = os.path.dirname(os.path.realpath(werkzeug)); auss = {os.path.abspath(aus), os.path.realpath(aus)}
    M = {}
    for art, liste in (("R", Z.get("eingaben")), ("L", Z.get("gelistet")), ("N", Z.get("fehlend")), ("S", Z.get("nur_stat"))):
        for p in liste or ():
            if any(_unter(p, a) for a in auss) or _ist_fluechtig(p, F, W): continue
            if os.path.dirname(p) in (wd, os.path.join(wd, "__pycache__")) and (p.endswith((".py", ".pyc")) or art in ("L", "N")): continue   # Code: im Kopf
            if p == wd and art in ("L", "S"): continue
            M.setdefault(norm(p, W), [art, abdruck(p, art, W)])
    return M


def abweichung(E, W):
    """None = Lesemenge wie beim Eintrag, sonst erster Grund."""
    for q, (art, a) in sorted(E["lesemenge"].items()):
        p = denorm(q, W); b = abdruck(p, art, W)
        if b != a: return f"Eingabe geaendert ({art}): {p} ({a[:14]} -> {b[:14]})"
    return None


def _eintraege(name, env):
    d = os.path.join(ablage(env), name); L = []
    if not os.path.isdir(d): return L
    for k in os.listdir(d):
        try: E = json.load(open(os.path.join(d, k, "eintrag.json"))); E["_dir"] = os.path.join(d, k); L.append(E)
        except (OSError, ValueError): pass
    return sorted(L, key=lambda e: -e.get("zeit", 0))


def suchen(name, k, W, env):
    """-> (Eintrag | None, grund)."""
    L = _eintraege(name, env)
    if not L: return None, "kein Eintrag (erster Lauf dieser Stufe)"
    K = [e for e in L if e.get("kopf") == k]
    if not K:
        roh = L[0].get("roh") or {}
        return None, f"Kopf anders (STL/Argument-Dateien/Code/Befehl) als {len(L)} Eintrag/Eintraege; juengster: Code {roh.get('code')}, Quelle {L[0].get('lauf')}"
    gr = []
    for E in K:                                                              # gleicher Kopf, je Lesemenge-Variante ein Eintrag
        a = abweichung(E, W)
        if a is None: return E, "Lesemenge gleich"
        gr.append(a)
    return None, gr[0] + (f" (+{len(gr) - 1} weitere Variante(n))" if len(gr) > 1 else "")


def _ist_text(b):
    if b"\0" in b[:8192]: return False
    try: b.decode("utf-8"); return True
    except UnicodeDecodeError: return False


def _zeiten_auffrischen(s, t0, t1, jetzt):
    a, b = time.strftime(_ZFMT, time.localtime(int(t0))), time.strftime(_ZFMT, time.localtime(int(t1) + 1))
    return _ZEIT.sub(lambda m: jetzt if a <= m.group(0) <= b else m.group(0), s)


def zurueck(E, aus, W, log=None):
    """Ausgaben des Eintrags nach aus (atomar je Datei), Platzhalter -> Pfade, Zeitstempel des Quell-Stufenlaufs -> jetzt."""
    jetzt = time.strftime(_ZFMT)
    for rel, blob in sorted(E["ausgaben"].items()):
        p = os.path.join(aus, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        b = open(os.path.join(E["_dir"], "blobs", blob), "rb").read()
        if _ist_text(b): b = _zeiten_auffrischen(denorm(b.decode("utf-8"), W), E["t0"], E["t1"], jetzt).encode("utf-8")
        fd, tmp = tempfile.mkstemp(prefix=".wiederverwendung_", dir=os.path.dirname(p)); os.close(fd)
        open(tmp, "wb").write(b); os.replace(tmp, p)
    json.dump(dict(stufe=E["name"], kopf=E["kopf"], quelle=E.get("lauf"), quelle_zeit=time.strftime(_ZFMT, time.localtime(E["t0"])), gespart_s=E.get("sekunden"),
                   lesemenge=len(E["lesemenge"]), ausgaben=len(E["ausgaben"]), zeit=jetzt), open(os.path.join(aus, ".wiederverwendet.json"), "w"), indent=1, ensure_ascii=False)
    if log and E.get("konsole"):
        with open(log, "a") as L: L.write(_zeiten_auffrischen(denorm(E["konsole"], W), E["t0"], E["t1"], jetzt))


def _frei_gb(p):
    try: st = os.statvfs(p); return st.f_bavail * st.f_frsize / 2**30
    except OSError: return 0.0


def ablegen(name, k, roh, Z, aus, W, werkzeug, env, rc, t0, t1, konsole, lauf_name):
    """-> (ok, grund)."""
    if Z is None: return False, "keine Datei-Spur (strace fehlt oder aeussere Spur) - Lesemenge unbekannt"
    auss = {os.path.abspath(aus), os.path.realpath(aus)}; F = _fluechtig(env)
    draussen = [p for p in (Z.get("ausgaben") or []) + (Z.get("geloescht") or []) if not any(_unter(p, a) for a in auss) and not _ist_fluechtig(p, F, W)]
    if draussen: return False, f"schreibt ausserhalb des Ausgabeordners ({len(draussen)}, z. B. {draussen[0]}) - Nebenwirkung waere beim Treffer verloren"
    M = lesemenge(Z, aus, W, werkzeug, env)
    for q, (art, a) in M.items():
        p = denorm(q, W)
        if art == "R" and os.path.isfile(p) and os.path.getmtime(p) >= t0 and not p.startswith(BC.STAT_STATT_HASH): return False, f"Eingabe {p} waehrend des Laufs geaendert"
    aus_d = {}
    for w, _, fs in os.walk(aus):
        for f in fs:
            if f == ".wiederverwendet.json": continue
            aus_d[os.path.relpath(os.path.join(w, f), aus)] = os.path.join(w, f)
    if not aus_d: return False, "Ausgabeordner leer"
    b = os.path.join(ablage(env), name); os.makedirs(b, exist_ok=True)
    mb = sum(os.path.getsize(p) for p in aus_d.values()) / 2**20
    if _frei_gb(b) - mb / 1024 < MIN_FREI_GB: return False, f"unter {MIN_FREI_GB} GB frei auf {b}"
    d = os.path.join(b, k + "_" + hashlib.sha1(json.dumps(M, sort_keys=True).encode("utf-8", "surrogateescape")).hexdigest()[:8]); tmp = d + ".tmp"; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(os.path.join(tmp, "blobs"))
    aus_e = {}
    for rel, p in aus_d.items():
        x = open(p, "rb").read()
        if _ist_text(x): x = norm(x.decode("utf-8"), W).encode("utf-8")
        h = hashlib.sha1(x).hexdigest(); open(os.path.join(tmp, "blobs", h), "wb").write(x); aus_e[rel] = h
    json.dump(dict(name=name, kopf=k, roh=roh, lesemenge=M, ausgaben=aus_e, rc=rc, t0=t0, t1=t1, sekunden=round(t1 - t0, 1), konsole=norm(konsole, W),
                   lauf=lauf_name, zeit=time.time(), mb=round(mb, 1)), open(os.path.join(tmp, "eintrag.json"), "w"), indent=1, ensure_ascii=False)
    shutil.rmtree(d, ignore_errors=True); os.replace(tmp, d)
    alle = sorted((e for e in os.listdir(b) if not e.endswith(".tmp")), key=lambda e: os.path.getmtime(os.path.join(b, e)))
    for e in alle[:max(0, len(alle) - MAX_EINTRAEGE)]: shutil.rmtree(os.path.join(b, e), ignore_errors=True)
    return True, f"{len(aus_e)} Ausgaben ({mb:.1f} MB), Lesemenge {len(M)} Pfade"


def _rechnen(cmd, log, cwd, env, timeout, spur):
    """-> (rc, Zusammenfassung|None, konsole). Ausgabe ans Log (wie bisher), konsole = angehaengter Teil."""
    env = dict(env); Z = None; sp = None
    if spur and DS.verfuegbar(env) and not DS.spur_von(cmd):
        fd, sp = tempfile.mkstemp(prefix="wiederverwendung_spur_", suffix=".txt"); os.close(fd); env[DS.SPUR_AKTIV] = "1"
        lauf_cmd = DS.befehl(cmd, sp)
        if lauf_cmd[:1] == ["strace"] and SECCOMP: lauf_cmd = ["strace", "--seccomp-bpf"] + lauf_cmd[1:]   # nur Dateiaufrufe halten an (GPU-ioctl/futex nicht)
    else: lauf_cmd = list(cmd)
    vor = os.path.getsize(log) if log and os.path.exists(log) else 0
    try:
        with open(log or os.devnull, "a") as L:
            try: rc = subprocess.run(lauf_cmd, cwd=cwd, stdout=L, stderr=subprocess.STDOUT, env=env, timeout=timeout).returncode
            except subprocess.TimeoutExpired: rc = -9
        if sp:
            if rc != 0 and os.path.getsize(sp) == 0:                         # strace haengte nicht an (KET81) -> einmal ohne Spur, nie still
                with open(log or os.devnull, "a") as L:
                    L.write("SPUR-RUECKFALL: strace konnte nicht anhaengen - Stufe ohne Spur wiederholt (kein Eintrag)\n"); L.flush()
                    env.pop(DS.SPUR_AKTIV, None); vor = os.path.getsize(log) if log else 0
                    rc = subprocess.run(list(cmd), cwd=cwd, stdout=L, stderr=subprocess.STDOUT, env=env, timeout=timeout).returncode
            else: Z = DS.zusammenfassen(DS.kanonisch(DS.lesen(sp)))   # Fluechtiges filtert lesemenge/ablegen (Laufwurzel in /tmp bleibt Eingabe)
    finally:
        if sp and os.path.exists(sp): os.remove(sp)
    konsole = ""
    if log and os.path.exists(log):
        with open(log, "rb") as f: f.seek(vor); konsole = f.read().decode("utf-8", "replace")
    return rc, Z, konsole


def lauf(name, cmd, aus, log=None, paare=(), cwd=None, env=None, timeout=3600, ok_rc=(0,), werkzeug=None, freigabe_datei=None, lauf_name=None, freigabe_name=None,
         umgebung_ohne=()):
    """Stufe 'name' (Befehl cmd, schreibt nur nach aus) rechnen oder Ergebnis eines Vorlaufs uebernehmen. paare = [(platzhalter, pfad)] je Laufwurzel.
    -> (rc, info). info: wiederverwendet, grund, quelle, gespart_s, kopf, zeile. Jede Entscheidung als Zeile ins Log.
    freigabe_name: Eintrag im Freigabe-Register, wenn mehrere Ablagen (z. B. je Wand 'fassaden_wand_<objekt>_<wand>') EINE Freigabe teilen (Standard name).
    umgebung_ohne: Umgebungsvariablen ohne Wirkung aufs Ergebnis (Sperr-/Planungsvariablen, z. B. FASSADEN_GPU_SPERRE) - nicht im Kopf."""
    env = dict(os.environ if env is None else env); W = wurzeln(paare); t_p = time.time()
    def zeile(z):
        if log:
            with open(log, "a") as L: L.write(z + "\n")
        return z
    info = dict(wiederverwendet=False, stufe=name)
    frei, g_frei = freigabe(freigabe_name or name, freigabe_datei)
    k = roh = None
    if not an(env): grund = f"Schalter {SCHALTER}=0"
    elif not frei: grund = g_frei
    else:
        try:
            k, roh = kopf(name, cmd, W, env, werkzeug, umgebung_ohne); E, grund = suchen(name, k, W, env)
            if E is not None:
                zurueck(E, aus, W, log)
                info.update(wiederverwendet=True, grund=grund, quelle=E.get("lauf"), gespart_s=E.get("sekunden"), kopf=k, pruef_s=round(time.time() - t_p, 1),
                            zeile=zeile(f"WIEDERVERWENDET {name}: Ergebnis aus {E.get('lauf')} uebernommen (Kopf {k}: STL/Argumente + Code {roh['code']} gleich, "
                                        f"Lesemenge {len(E['lesemenge'])} Pfade gleich, {len(E['ausgaben'])} Ausgaben; Pruefung {time.time() - t_p:.1f} s, gespart {E.get('sekunden')} s)"))
                return E.get("rc", 0), info
        except Exception as e:                                               # Guard: nie am Cache scheitern -> rechnen
            grund = f"Pruefung gescheitert ({type(e).__name__}: {e}) - Rueckfall rechnen"; k = None
    info.update(grund=grund, kopf=k, zeile=zeile(f"WIEDERVERWENDUNG {name}: RECHNEN - {grund}"))
    m_alt = os.path.join(aus, ".wiederverwendet.json")
    if os.path.exists(m_alt): os.remove(m_alt)                               # frisch gerechnet = keine Herkunftsmarke
    t0 = time.time(); rc, Z, konsole = _rechnen(cmd, log, cwd, env, timeout, spur=bool(frei and an(env) and k))
    t1 = time.time(); info["sekunden"] = round(t1 - t0, 1)
    if k and rc in ok_rc:
        try: ok, g = ablegen(name, k, roh, Z, aus, W, werkzeug or werkzeug_von(cmd), env, rc, t0, t1, konsole, lauf_name)
        except Exception as e: ok, g = False, f"Ablage gescheitert ({type(e).__name__}: {e})"
        info["ablage"] = zeile(f"WIEDERVERWENDUNG {name}: {'Eintrag ' + k if ok else 'KEIN Eintrag'} ({g})")
    elif k: info["ablage"] = zeile(f"WIEDERVERWENDUNG {name}: KEIN Eintrag (rc {rc} nicht in {list(ok_rc)})")
    return rc, info


def main(argv):
    if argv[:1] == ["zeigen"]:
        env = os.environ; b = ablage(env)
        for n in sorted(os.listdir(b)) if os.path.isdir(b) else []:
            if argv[1:] and n != argv[1]: continue
            for E in _eintraege(n, env):
                print(f"{n}: {E['kopf']} Quelle {E.get('lauf')} {E.get('sekunden')} s, Lesemenge {len(E['lesemenge'])}, Ausgaben {len(E['ausgaben'])}, {E.get('mb')} MB")
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
