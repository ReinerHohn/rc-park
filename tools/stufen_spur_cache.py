#!/usr/bin/env python3
"""stufen_spur_cache.py - STUFEN-CACHE fuer JEDE Kettenstufe ueber die Datei-Spur (30.11.2026, Laufzeit Phase 2; Nutzer 30.11.: "Wir muessen deutlich schneller werden").
Schalter RCPARK_STUFEN_CACHE=1 in tools/gesamtkette.py (_lauf_einmal), Standard AUS bis ein Bitgleich-Lauf (tools/lauf_bitgleich.py) Treffer + gleiche Ausgaben belegt.
WARUM: Stufen rechnen nach Neustart/Wiederholung mit denselben Eingaben neu (1128c/d: bauplan_oeffnungen_aussen 243+214 s, bauplan_ebenen 268+242 s doppelt,
a/b/c je wolken_vereinen ~5 min; Doku/projekt/pipeline/stufen_graph.md 'groesster ungenutzter Hebel'). Derselbe Spur-Schluessel wie tools/bau_cache.py, je Stufe.
WIE: Stufe ohne Treffer laeuft unter strace (tools/datei_spur.py, ohnehin bei RCPARK_STUFEN_SPUR=1). Eintrag = Befehl + Umgebung (ohne fluechtige/Schalter-Variablen)
+ JEDE gelesene Datei (Inhalt-sha1; Bibliotheken/venvs Groesse+mtime) + nur gepruefte Dateien (Datei: Groesse + Inhalt bis STAT_INHALT_MB, sonst Groesse+mtime;
Ordner: 'd'), vergeblich gesuchte Pfade, gelistete Ordner (Namensliste) -> Ausgaben (Inhalt als blobs/<sha1>, Verknuepfungen als Ziel), geloeschte Dateien,
rc und stdout der Stufe. Treffer: alles stimmt -> Ausgaben atomar zurueck (neue mtime, 'frisch' gilt), Geloeschtes loeschen, stdout + rc wie damals (die Kette
liest stdout, z. B. 'ERGEBNIS:' der Bauten) - Stufe NICHT gerechnet. KEIN Eintrag (Grund in der Kettenzeile), wenn: rc nicht ok, Zeitlimit, Stufe liest und
ueberschreibt dieselbe Datei (auch Anhaengen/O_RDWR, datei_spur 30.11.: jsonl-Verlaeufe), liest Kettenbericht/-log (befundliste, tauschtest, laufzeit),
eine Eingabe wurde waehrend der Stufe geaendert (fremder Schreiber, z. B. Parallelgruppe), Ausgaben > MAX_EINTRAG_GB, Platz < MIN_FREI_GB.
ANNAHME (30.11.): nur gepruefte (stat) Dateien zaehlen ueber Inhalt statt mtime - zurueckgeschriebene Ausgaben bekommen eine neue mtime, die Reihenfolge 'neuer als'
bleibt wie bei einem echten Lauf (Treffer schreibt in Kettenreihenfolge). Hash-Merker je Pfad (Groesse, mtime_ns, inode) spart erneutes Lesen grosser Eingaben.
Ablage: RCPARK_STUFEN_CACHE_DIR_SPUR (Standard /media/oem/rcdaten/rc-park_tmp/stufen_spur_cache)/{<stufe>/<id>.json, blobs/<sha1>}, je Stufe MAX_EINTRAEGE,
gesamt MAX_GB (aelteste weg). Verwandt/Vorlaeufer: tools/bau_cache.py (Bau, gleicher Schluessel), tools/stufen_cache.py (draehte, Eingaben von Hand),
tools/datei_spur.py, tools/lauf_bitgleich.py, tools/kette_probe_ns.sh (Probelauf mit echten Pfaden). Test: tools/test_stufen_spur_cache.py. Nur Standardbibliothek.
IN-PLACE-STUFEN (06.12.2026, cache-inplace): Stufe liest und ueberschreibt dieselbe Datei (lesen_vor_schreiben, z. B. nicht_gebaut.json, fenster_auto.json; 52 Stufen / 34,9 min im
Lauf main1206a). Frueher: nie ein Eintrag. Jetzt: Eingangs-Abdruck VOR der Stufe (vorher(), nur fuer Dateien, die ein frueherer Lauf als In-place gelernt hat, Ablage inplace_lernen/<stufe>.json)
-> Eintrag mit 'vor' {Pfad: sha1 des Eingangs}; Treffer nur wenn der Eingang jetzt gleich 'vor' ist, dann Ausgang (blob) zurueck. Ablauf: Lauf 1 lernt die Pfade (kein Eintrag), Lauf 2 Eintrag
(UNBESTAETIGT, kein Treffer), Lauf 3 mit gleichem Eingang rechnet und vergleicht: gleicher Ausgang = bestaetigt (deterministisch belegt), anderer = Stufe 'unbestaendig' (nie Treffer, bis sich
Befehl/gelesene Dateien/Werkzeugcode aendern); ab Lauf 4 Treffer. Ausgeschlossen: angehaengte Verlaeufe/Logs (.jsonl/.log - jede Ausfuehrung ist ein Ereignis), Kettenbericht, Ordner/Verknuepfung,
Datei > STAT_INHALT_MB, Pfad nicht vorher bekannt. Env RCPARK_STUFEN_INPLACE=0 schaltet aus.
CLI: stufen_spur_cache.py zeigen [<stufe>]   (Eintraege + ob sie jetzt treffen wuerden)
     stufen_spur_cache.py inplace [<kettenlog>]   (Trockenlauf: In-place-Stufen des Logs mit Laufzeit/Datei/Ausschlussgrund + gelernter Stand)"""
import os, re, sys, json, time, shutil, hashlib, tempfile, threading

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import bau_cache as BC

SCHALTER = "RCPARK_STUFEN_CACHE"
MAX_EINTRAEGE = 3             # je Stufe
MAX_GB = 80                   # alle Stufen zusammen (rcdaten: 534 GB frei am 30.11.)
MAX_EINTRAG_GB = 8            # eine Stufe (wolken_vereinen ~1,4 GB)
MIN_FREI_GB = float(os.environ.get("RCPARK_STUFEN_CACHE_MIN_FREI_GB", "15"))   # 17.12.: rcdaten 18 GB frei -> Messlauf darf tiefer (bewusst setzen)
STAT_INHALT_MB = 256          # nur gepruefte Dateien bis zu dieser Groesse ueber Inhalt, groessere ueber Groesse+mtime
BERICHT_NAMEN = ("gesamtkette_bericht.json", "gesamtkette.log")
SONDER_ORDNER = ("blobs", "inplace_lernen")     # keine Stufen-Ordner
VERLAUF_ENDUNGEN = (".jsonl", ".ndjson", ".log")   # angehaengte Verlaeufe: jede Ausfuehrung ist ein Ereignis, Treffer wuerde die Zeile verschlucken
# zusaetzlich zu bau_cache.UMGEBUNG_FLUECHTIG: Schalter, die nur Reihenfolge/Cache/Spur steuern (sonst wuerde jeder Schalterwechsel alles verfehlen)
# 17.12.2026 B4b2: Planer-/Reihenfolge-Schalter (Vorziehen-Plan, Fliessband, Planer) - Nullpaar K1/K2 0 Treffer nur wegen RCPARK_VORZIEHEN_PLAN (test_cache_umgebung)
FLUECHTIG_EXTRA = re.compile(r"^(RCPARK_VORZIEHEN\w*|RCPARK_FLIESSBAND\w*|RCPARK_PLANER\w*|RCPARK_STUFEN_\w+|RCPARK_BAU_CACHE\w*|RCPARK_PARALLEL_BEDARF|RCPARK_SPUR_\w+|RCPARK_GLATT_CACHE|RCPARK_VORBEREITUNG_CACHE|PYTHONUNBUFFERED)$")   # GLATT_CACHE: Temp-Ordner je Bau (Putzkarte), Inhalt ueber gepruefte Wandbilder im Schluessel
_SPERRE = threading.RLock()     # Faeden einer Parallelgruppe: Merker + Blob-Aufraeumen
_HASH = {}                    # pfad -> (groesse, mtime_ns, inode, sha1)


def an(env=None): return (os.environ if env is None else env).get(SCHALTER) == "1"


def ablage(env=None):
    env = os.environ if env is None else env
    return env.get("RCPARK_STUFEN_CACHE_DIR_SPUR") or "/media/oem/rcdaten/rc-park_tmp/stufen_spur_cache"


# 17.12.2026 LAUFWURZEL (Nutzer: "Seit Wochen versuche ich diese Kette zu beschleunigen und du nutzt noch nicht mal Cache"): jede Kurzkette rechnet in einem
# NEUEN kurz_<zeit>/ -> Befehl, Eingabe-/Ausgabepfade und 37 von 133 Textausgaben (kurz_20261217_102929) enthalten den Laufpfad -> Schluessel nie gleich.
# RCPARK_STUFEN_CACHE_WURZEL=<Laufordner> (kurzkette.beschleuniger_umgebung): Laufpfad -> Platzhalter <LAUF> in Schluessel, allen Pfaden, Eingabe-Hashes
# und Textausgaben (beim Zurueckschreiben die neue Wurzel). Binaerausgabe mit Laufpfad -> kein Eintrag. Ohne Variable: alles wie bisher.
PLATZHALTER = "<LAUF>"


def _wurzeln(env=None):
    w = (os.environ if env is None else env).get("RCPARK_STUFEN_CACHE_WURZEL")
    if not w: return []
    return sorted({os.path.abspath(w).rstrip("/"), os.path.realpath(w).rstrip("/")}, key=len, reverse=True)


def _wre(W, b=False):
    alt = "|".join(re.escape(w) for w in W)
    return re.compile((f"(?:{alt})(?![A-Za-z0-9_])").encode() if b else f"(?:{alt})(?![A-Za-z0-9_])")


def norm(x, env=None):
    W = _wurzeln(env)
    return _wre(W).sub(PLATZHALTER, x) if W and isinstance(x, str) else x


def denorm(x, env=None):
    w = (os.environ if env is None else env).get("RCPARK_STUFEN_CACHE_WURZEL")
    return x.replace(PLATZHALTER, os.path.abspath(w).rstrip("/")) if w and isinstance(x, str) else x


_NHASH = {}


def inhalt_n(p, env=None):
    """-> (Groesse, sha1, enthaelt_wurzel) des Inhalts mit Laufpfad -> <LAUF> (ohne Wurzel: wie sha())."""
    W = _wurzeln(env)
    if not W: return os.path.getsize(p), sha(p), False
    s = os.stat(p); m = (p, s.st_size, s.st_mtime_ns, s.st_ino, tuple(W))
    with _SPERRE: h = _NHASH.get(m)
    if h: return h
    d = open(p, "rb").read(); n = _wre(W, True).sub(PLATZHALTER.encode(), d)
    h = (len(n), hashlib.sha1(n).hexdigest(), n != d)
    with _SPERRE: _NHASH[m] = h
    return h


def _sicher(name): return re.sub(r"[^A-Za-z0-9_.-]", "_", name)[:80]


LAUF_ORDNER = re.compile(r"(/rc-park_kurzkette/[^/]+/)kurz_\d{8}_\d{6}")   # 18.12.2026: je Kurzlauf neuer Ordner (RCPARK_BAUWEISE_VERGLEICH) -> sonst 0 Treffer


def umgebung(env):
    return {k: LAUF_ORDNER.sub(r"\1<LAUF>", v) for k, v in BC.umgebung(env).items() if not FLUECHTIG_EXTRA.match(k)}


# 18.12.2026 (Zweig cache-fliessband-1218; Zweilauf kurz_20261218_162119/171934: 20 vorgezogene Stufen nie ein Treffer): Befehle vorgezogener Stufen tragen Zufalls-/Laufanteile
# (fliessband_vz_<stufe>_<zufall>, Overlay-lowerdir mit .../rc-park_kurzkette/<obj>/kurz_<Zeit>). NUR im Schluessel/Vergleichstext eng normiert - NICHT breit auf Datumsmuster
# (Fotonamen IMG_<Datum>_<Zeit> duerfen nie verklebt werden): Laufzeit nur direkt hinter '/rc-park_kurzkette/<obj>/', Temp-Name nur als Pfadteil 'fliessband_vz_...'.
_LAUF_RE = re.compile(r"(/rc-park_kurzkette/[^/\s:,=]+/)kurz_\d{8}_\d{6}(?![A-Za-z0-9])")
_VZ_RE = re.compile(r"fliessband_vz_\w+")


def _kn(x, env=None):
    """Schluessel-Normalform: Laufwurzel -> <LAUF> (wie norm), Laufordner-Zeit und Fliessband-Temp-Name -> Platzhalter."""
    x = norm(x, env)
    return _VZ_RE.sub("fliessband_vz_<ZUFALL>", _LAUF_RE.sub(r"\1kurz_<ZEIT>", x)) if isinstance(x, str) else x


def schluessel(cmd, env):
    return hashlib.sha1(json.dumps([[_kn(c, env) for c in cmd], {k: _kn(v, env) for k, v in umgebung(env).items()}], sort_keys=True).encode("utf-8", "surrogateescape")).hexdigest()


def unterschied(E, cmd, env):
    """Konkrete Abweichung eines Eintrags gegen Befehl+Umgebung jetzt (statt 'anderer Befehl/Umgebung'). Alte Eintraege ohne 'umgebung': nur Befehl."""
    c = [_kn(x, env) for x in cmd]; ec = E.get("cmd_schluessel") or E.get("cmd") or []
    for i in range(max(len(c), len(ec))):
        a, b = (ec[i] if i < len(ec) else None), (c[i] if i < len(c) else None)
        if a != b: return f"Befehl Teil {i}: damals {str(a)[:80]!r}, jetzt {str(b)[:80]!r}"
    if "umgebung" in E:
        u = {k: _kn(v, env) for k, v in umgebung(env).items()}; eu = E["umgebung"]
        for k in sorted(set(u) | set(eu)):
            if u.get(k) != eu.get(k): return f"Umgebung {k}: damals {str(eu.get(k))[:80]!r}, jetzt {str(u.get(k))[:80]!r}"
    return "anderer Befehl/Umgebung (Eintrag aus aelterem Stand, Unterschied nicht aufloesbar)"


def sha(p):
    """Inhalt-sha1 mit Merker (Groesse, mtime_ns, inode unveraendert -> gemerkter Wert)."""
    s = os.stat(p); m = (s.st_size, s.st_mtime_ns, s.st_ino)
    with _SPERRE: h = _HASH.get(p)
    if h and h[:3] == m: return h[3]
    v = BC._sha(p)
    with _SPERRE: _HASH[p] = m + (v,)
    return v


def _stat_wert(p, env=None):
    if os.path.islink(p): return ["l", norm(os.readlink(p), env)]
    if os.path.isdir(p): return ["d"]
    if not os.path.isfile(p): return None
    if p.startswith(BC.STAT_STATT_HASH): s = os.stat(p); return ["m", s.st_size, s.st_mtime_ns]
    s = os.stat(p)
    return ["i"] + list(inhalt_n(p, env)[:2]) if s.st_size <= STAT_INHALT_MB * 2**20 else ["m", s.st_size, s.st_mtime_ns]


def abweichung(E, env=None):
    """None = alles wie beim Eintrag, sonst erster Grund. Pfade mit <LAUF> (Eintrag mit Laufwurzel) -> Wurzel dieses Laufs."""
    D = (lambda q: denorm(q, env)) if E.get("wurzel") else (lambda q: q)
    for p, h in (E.get("vor") or {}).items():                        # In-place: Eingang JETZT = Eingang beim Eintrag
        p = D(p)
        if not os.path.isfile(p) or os.path.getsize(p) > STAT_INHALT_MB * 2**20 or inhalt_n(p, env)[1] != h: return f"In-place-Eingang geaendert: {p}"
    for p, s in E["eingaben"].items():
        p = D(p)
        if not os.path.isfile(p): return f"Eingabe fehlt: {p}"
        g, h, _ = inhalt_n(p, env)
        if g != s[0]: return f"Eingabe geaendert (Groesse): {p}"
        if h != s[1]: return f"Eingabe geaendert (Inhalt): {p}"
    for p, s in E["nur_stat"].items():
        p = D(p)
        try: w = _stat_wert(p, env)
        except OSError: w = None
        if w != s: return f"gepruefte Datei/Ordner geaendert: {p}"
    for p in E["fehlend"]:
        if os.path.lexists(D(p)): return f"neu vorhanden (vorher gesucht, fehlte): {D(p)}"
    aus = [D(q) for q in E["ausgaben"]]
    for p, h in E["gelistet"].items():
        if BC._liste(D(p), aus) != h: return f"Verzeichnisinhalt geaendert: {D(p)}"
    return None


def _eintraege(name, env=None):
    d = os.path.join(ablage(env), _sicher(name)); L = []
    for n in (os.listdir(d) if os.path.isdir(d) else []):
        if n.endswith(".json"):
            try: L.append(json.load(open(os.path.join(d, n))))
            except Exception: pass
    return sorted(L, key=lambda e: -e.get("zeit", 0))


def suchen(name, cmd, env=None):
    """-> (Eintrag | None, Gruende je geprueftem Eintrag)."""
    env = os.environ if env is None else env; k = schluessel(cmd, env); gr = []
    for E in _eintraege(name, env):
        if E.get("schluessel") != k: gr.append(f"{E['id']}: {unterschied(E, cmd, env)}"); continue
        if E.get("vor") and not E.get("bestaetigt"): gr.append(f"{E['id']}: In-place-Eintrag noch unbestaetigt (Determinismus erst beim naechsten Lauf mit gleichem Eingang belegt)"); continue
        try: a = abweichung(E, env)
        except OSError as x: a = f"Pruefung gescheitert: {x}"
        if a is None: return E, gr
        gr.append(f"{E['id']}: {a}")
    return None, gr


def wiederherstellen(E, env=None):
    """Ausgaben an ihren Ort (atomar per os.replace, neue mtime), Verknuepfungen neu, Geloeschtes loeschen. -> stdout der Stufe.
    Eintrag mit Laufwurzel: <LAUF> in Pfaden, Verknuepfungszielen, Textausgaben (E['text_norm']) und stdout -> Wurzel dieses Laufs."""
    bl = os.path.join(ablage(env), "blobs"); wz = bool(E.get("wurzel")); D = (lambda q: denorm(q, env)) if wz else (lambda q: q)
    tn = set(E.get("text_norm") or ())
    for p0, s in E["ausgaben"].items():
        p = D(p0)
        if s == "d": os.makedirs(p, exist_ok=True); continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if isinstance(s, list) and s[0] == "l":
            tmp = os.path.join(os.path.dirname(p), f".stufen_cache_l_{os.getpid()}_{threading.get_ident()}")
            if os.path.lexists(tmp): os.remove(tmp)
            os.symlink(D(s[1]), tmp); os.replace(tmp, p); continue
        if os.path.isdir(p) and not os.path.islink(p): raise OSError(f"Ausgabe {p} ist jetzt ein Ordner")
        fd, tmp = tempfile.mkstemp(prefix=".stufen_cache_", dir=os.path.dirname(p)); os.close(fd)
        if p0 in tn:
            with open(os.path.join(bl, s), "rb") as f: d = f.read()
            open(tmp, "wb").write(d.replace(PLATZHALTER.encode(), D(PLATZHALTER).encode()))
        else: shutil.copyfile(os.path.join(bl, s), tmp)
        os.chmod(tmp, E.get("rechte", {}).get(p0, 0o644)); os.replace(tmp, p)
    for p in E["geloescht"]:
        p = D(p)
        if os.path.islink(p) or os.path.isfile(p): os.remove(p)
    if E.get("ez"):                                              # 18.12.2026: Eingabe-Zaehlung der (vorgezogenen) Stufe wie beim Rechnen eintragen
        try:
            import eingabe_zaehlung as EZ
            fd, tz = tempfile.mkstemp(prefix=".stufen_cache_ez_", suffix=".json", dir=ablage(env)); os.close(fd)
            open(tz, "w").write(D(E["ez"])); EZ.neben_einspielen(tz); os.remove(tz)
        except Exception as x: print(f"WARNUNG Stufen-Cache: Eingabe-Zaehlung nicht eingespielt ({type(x).__name__}: {x})", file=sys.stderr, flush=True)
    with open(os.path.join(bl, E["stdout"]), errors="replace") as f: return D(f.read())


def _frei_gb(p):
    try: st = os.statvfs(p); return st.f_bavail * st.f_frsize / 2**30
    except OSError: return 0.0


def _blob(bl, p=None, text=None):
    if text is not None:
        s = hashlib.sha1(text.encode("utf-8", "surrogateescape")).hexdigest(); z = os.path.join(bl, s)
        if not os.path.exists(z): open(z + ".tmp", "w", errors="surrogateescape").write(text); os.replace(z + ".tmp", z)
        return s
    s = sha(p); z = os.path.join(bl, s)
    if not os.path.exists(z): shutil.copyfile(p, z + f".{os.getpid()}.tmp"); os.replace(z + f".{os.getpid()}.tmp", z)
    return s


def _lernpfad(name, env=None): return os.path.join(ablage(env), "inplace_lernen", _sicher(name) + ".json")


def _lernen_lesen(name, env=None):
    try: return json.load(open(_lernpfad(name, env)))
    except Exception: return {}


def _lernen_schreiben(name, L, env=None):
    p = _lernpfad(name, env); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + f".{os.getpid()}.tmp", "w") as f: json.dump(L, f)
    os.replace(p + f".{os.getpid()}.tmp", p)


def inplace_an(env=None): return (os.environ if env is None else env).get("RCPARK_STUFEN_INPLACE", "1") != "0"


def vorher(name, env=None):
    """Eingangs-Abdruck VOR der Stufe: {Pfad: sha1 | None (fehlt)} fuer die Dateien, die ein frueherer Lauf als 'liest und ueberschreibt' gelernt hat."""
    if not inplace_an(env): return {}
    v = {}
    for pn in _lernen_lesen(name, env).get("pfade", []):
        p = denorm(pn, env)
        try: v[pn] = inhalt_n(p, env)[1] if os.path.isfile(p) and not os.path.islink(p) and os.path.getsize(p) <= STAT_INHALT_MB * 2**20 else None
        except OSError: v[pn] = None
    return v


def inplace_ausschluss(p):
    """Grund, warum eine In-place-Datei nie zwischengespeichert wird, sonst None."""
    if os.path.basename(p) in BERICHT_NAMEN: return f"liest Kettenbericht/-log ({p}) - aendert sich in jedem Lauf"
    if p.endswith(VERLAUF_ENDUNGEN): return f"liest und ueberschreibt dieselbe Datei ({p}): angehaengter Verlauf/Log - jede Ausfuehrung ist ein Ereignis, ein Treffer verschluckt die Zeile"
    if os.path.islink(p) or os.path.isdir(p): return f"In-place-Ziel ist Ordner/Verknuepfung ({p})"
    if os.path.isfile(p) and os.path.getsize(p) > STAT_INHALT_MB * 2**20: return f"In-place-Datei > {STAT_INHALT_MB} MB ({p})"
    return None


def _inplace(name, cmd, env, Z, vor, ein):
    """In-place-Stufe (lesen_vor_schreiben): -> (Grund | None, E-Zusatz). Lernt Pfade, belegt Determinismus (gleicher Eingang+Befehl+Code -> gleicher Ausgang)."""
    for p in Z["lesen_vor_schreiben"]:
        g = inplace_ausschluss(p)
        if g: return g, None
    lv = [norm(p, env) for p in Z["lesen_vor_schreiben"]]
    if not inplace_an(env): return f"liest und ueberschreibt dieselbe Datei ({lv[0]}) - In-place aus (RCPARK_STUFEN_INPLACE=0)", None
    Lr = _lernen_lesen(name, env); Lr["pfade"] = sorted(set(lv))
    k = schluessel(cmd, env); fp = hashlib.sha1(json.dumps(ein, sort_keys=True).encode()).hexdigest()
    vor = vor or {}
    if set(lv) - set(vor) or any(vor.get(p) is None for p in lv):
        Lr.pop("letzte", None); _lernen_schreiben(name, Lr, env)
        return f"liest und ueberschreibt dieselbe Datei ({lv[0]}) - Pfad gelernt, Eintrag ab dem naechsten Lauf (Eingangs-Abdruck fehlte)", None
    nach = {p: (inhalt_n(denorm(p, env), env)[1] if os.path.isfile(denorm(p, env)) else None) for p in lv}
    letzte = Lr.get("letzte") or {}; vorh = {p: vor[p] for p in lv}; bestaetigt = False
    if letzte.get("schluessel") == k and letzte.get("fp") == fp and letzte.get("vor") == vorh:
        if letzte.get("nach") == nach: bestaetigt = True
        else: Lr["unbestaendig"] = fp
    if Lr.get("unbestaendig") == fp:
        Lr["letzte"] = dict(schluessel=k, fp=fp, vor=vorh, nach=nach); _lernen_schreiben(name, Lr, env)
        return f"liest und ueberschreibt dieselbe Datei ({lv[0]}) - gleicher Eingang, anderer Ausgang (nicht deterministisch, nie Treffer)", None
    Lr["letzte"] = dict(schluessel=k, fp=fp, vor=vorh, nach=nach); _lernen_schreiben(name, Lr, env)
    return None, dict(vor=vorh, bestaetigt=bestaetigt)


def speichern(name, cmd, env, Z, t0, rc, stdout, vor=None, ez=None):
    """Zusammenfassung der Spur (datei_spur.zusammenfassen, VOLL - auch Bibliotheken) -> Eintrag. -> (id | None, Grund)."""
    env = os.environ if env is None else env
    if Z is None: return None, "keine Spur (strace fehlt oder aeussere Spur aktiv)"
    b = [p for p in Z["eingaben"] + Z["nur_stat"] if os.path.basename(p) in BERICHT_NAMEN]
    if b: return None, f"liest Kettenbericht/-log ({b[0]}) - aendert sich in jedem Lauf"
    gb = sum(os.path.getsize(p) for p in Z["ausgaben"] if os.path.isfile(p) and not os.path.islink(p)) / 2**30
    if gb > MAX_EINTRAG_GB: return None, f"Ausgaben {gb:.1f} GB > {MAX_EINTRAG_GB} GB"
    ab = ablage(env); bl = os.path.join(ab, "blobs"); os.makedirs(bl, exist_ok=True); os.makedirs(os.path.join(ab, _sicher(name)), exist_ok=True)
    if _frei_gb(ab) - gb < MIN_FREI_GB: return None, f"unter {MIN_FREI_GB} GB frei auf {ab}"
    ein, nst = {}, {}; N = lambda q: norm(q, env)
    for p in Z["eingaben"]:
        if not os.path.isfile(p): continue
        if p.startswith(BC.STAT_STATT_HASH): nst[p] = _stat_wert(p, env); continue
        if os.path.getmtime(p) >= t0: return None, f"Eingabe {p} waehrend der Stufe geaendert (fremder Schreiber?)"
        ein[N(p)] = list(inhalt_n(p, env)[:2])
    for p in Z["nur_stat"]:
        try: w = _stat_wert(p, env)
        except OSError: w = None
        if w is not None: nst[N(p)] = w
    zus = {}
    if Z["lesen_vor_schreiben"]:
        g, zus = _inplace(name, cmd, env, Z, vor, ein)
        if g: return None, g
    aus, rechte, tn = {}, {}, []; W = _wurzeln(env)
    for p in Z["ausgaben"]:
        if os.path.islink(p): aus[N(p)] = ["l", N(os.readlink(p))]; continue
        if os.path.isdir(p): aus[N(p)] = "d"; continue
        if not os.path.isfile(p): continue
        if W and inhalt_n(p, env)[2]:                                        # 17.12.: Ausgabe nennt den Laufpfad
            d = open(p, "rb").read()
            if b"\x00" in d: return None, f"Binaerausgabe {p} enthaelt den Laufpfad - Umschreiben wuerde das Format zerstoeren"
            aus[N(p)] = _blob(bl, text=_wre(W, True).sub(PLATZHALTER.encode(), d).decode("utf-8", "surrogateescape")); tn.append(N(p))
        else: aus[N(p)] = _blob(bl, p)
        rechte[N(p)] = os.stat(p).st_mode & 0o7777
    roh = list(Z["ausgaben"])
    E = dict(id=time.strftime("%Y%m%d_%H%M%S") + "_" + os.urandom(3).hex(), zeit=time.time(), stufe=name, cmd=[N(c) for c in cmd], cmd_schluessel=[_kn(c, env) for c in cmd],
             umgebung={k: _kn(v, env) for k, v in umgebung(env).items()}, schluessel=schluessel(cmd, env),
             eingaben=ein, nur_stat=nst, fehlend=[N(p) for p in Z["fehlend"] if not os.path.lexists(p)],
             gelistet={N(p): BC._liste(p, roh) for p in Z["gelistet"] if BC._liste(p, roh) is not None}, ausgaben=aus, rechte=rechte,
             geloescht=[N(p) for p in Z["geloescht"] if not os.path.lexists(p)], rc=rc, stdout=_blob(bl, text=norm(stdout or "", env)), gb=round(gb, 3),
             lauf_s=round(time.time() - t0, 1), **({"ez": norm(ez, env)} if ez else {}), **({"wurzel": True, "text_norm": tn} if W else {}), **zus)
    pj = os.path.join(ab, _sicher(name), E["id"] + ".json"); json.dump(E, open(pj + ".tmp", "w")); os.replace(pj + ".tmp", pj)
    try: _aufraeumen(name, env)                                               # Blob-Loeschen nur > 1 h alt (laufende speichern() anderer Faeden/Prozesse)
    except OSError: pass
    return E["id"], ("In-place bestaetigt, " if zus and zus["bestaetigt"] else "In-place UNBESTAETIGT (Treffer ab naechstem gleichen Lauf), " if zus else "") + f"{len(ein)} Eingaben, {len(nst)} gepruefte, {len(E['fehlend'])} fehlend, {len(E['gelistet'])} Listen, {len(aus)} Ausgaben ({gb:.2f} GB)"


def _aufraeumen(name, env=None):
    ab = ablage(env)
    with _SPERRE:
        for e in _eintraege(name, env)[MAX_EINTRAEGE:]:
            try: os.remove(os.path.join(ab, _sicher(name), e["id"] + ".json"))
            except OSError: pass
        alle = []
        for d in os.listdir(ab):
            if d not in SONDER_ORDNER and os.path.isdir(os.path.join(ab, d)):
                for n in os.listdir(os.path.join(ab, d)):
                    if n.endswith(".json"):
                        try: alle.append((json.load(open(os.path.join(ab, d, n))), os.path.join(ab, d, n)))
                        except Exception: pass
        alle.sort(key=lambda x: -x[0].get("zeit", 0)); gb = 0.0; behalten = set()
        for e, pj in alle:
            gb += e.get("gb", 0)
            if gb > MAX_GB and pj != alle[0][1]:
                try: os.remove(pj)
                except OSError: pass
            else: behalten |= {s for s in e["ausgaben"].values() if isinstance(s, str) and s != "d"} | {e["stdout"]}
        bl = os.path.join(ab, "blobs")
        for b in os.listdir(bl):
            if b not in behalten and not b.endswith(".tmp") and time.time() - os.path.getmtime(os.path.join(bl, b)) > 3600:   # junge Blobs: Eintrag evtl. gerade im Entstehen
                try: os.remove(os.path.join(bl, b))
                except OSError: pass


def log_inplace(logpfad):
    """Trockenlauf: aus einem Kettenlog alle Stufen 'kein Eintrag: liest und ueberschreibt dieselbe Datei' -> [dict(name, s, datei, grund, cmd)]; grund = Ausschluss oder None."""
    res = []; cur = None
    for z in open(logpfad, errors="replace"):
        m = re.match(r"^\[\d\d:\d\d:\d\d\] (\S+): (.*)", z)
        if m: cur = dict(name=m.group(1), cmd=m.group(2)[:120], datei=None)
        m = re.match(r"\s+STUFEN-CACHE \S+: kein Eintrag: liest und ueberschreibt dieselbe Datei \((.*?)\)", z)
        if m and cur: cur["datei"] = m.group(1)
        m = re.match(r"\s+rc (-?\d+) \((\d+) s\)", z)
        if m and cur:
            if cur["datei"]: cur["s"] = int(m.group(2)); cur["grund"] = inplace_ausschluss(cur["datei"]); res.append(cur)
            cur = None
    return res


def main(a):
    if a and a[0] == "inplace":
        L = log_inplace(a[1] if len(a) > 1 else "/media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main1206a.log")
        for r in sorted(L, key=lambda r: -r["s"]):
            g = _lernen_lesen(r["name"]); print(f"{r['s']:5d} s  {r['name']:34s} {r['datei']}  [{('AUSGESCHLOSSEN: ' + r['grund']) if r['grund'] else 'in-place-faehig'}; gelernt: {'ja' if g.get('pfade') else 'nein'}]")
        ok = [r for r in L if not r["grund"]]
        print(f"{len(L)} Stufen {sum(r['s'] for r in L) / 60:.1f} min; in-place-faehig {len(ok)} Stufen {sum(r['s'] for r in ok) / 60:.1f} min; ausgeschlossen {len(L) - len(ok)} Stufen {sum(r['s'] for r in L if r['grund']) / 60:.1f} min")
        return 0
    if a and a[0] == "zeigen":
        ab = ablage(); namen = a[1:] or sorted(d for d in (os.listdir(ab) if os.path.isdir(ab) else []) if d not in SONDER_ORDNER)
        for n in namen:
            for E in _eintraege(n):
                print(n, E["id"], f"{len(E['eingaben'])} Eingaben, {len(E['ausgaben'])} Ausgaben, {E['gb']} GB, Lauf {E.get('lauf_s')} s:", abweichung(E) or "PASST (Treffer)")
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
