#!/usr/bin/env python3
"""stufen_cache.py - KETTENSTUFE UEBERSPRINGEN, WENN EINGABEN + CODE-STAND GLEICH SIND (29.11.2026, Nutzer: "Zeit ist das Allerwichtigste").
Erster Nutzer: Stufe 'draehte' (tools/wolke_draehte.py, Lauf 1129a 367 s, liest nur die dichte Wolke + Farben + sicht.npz, schreibt nur Anzeige/Bericht),
Schalter RCPARK_DRAEHTE_CACHE=1 in tools/gesamtkette.py (Standard AUS bis ein Probelauf Treffer + gleiche sha1 der Ausgaben belegt).

SCHLUESSEL (sha1) = Befehl (argv) + je --ein-Datei der INHALT (sha1; .npz: Name + Groesse + CRC32 jedes Mitglieds - np.savez schreibt die Uhrzeit in den Zip-Kopf,
Bytes aendern sich bei gleichem Inhalt; CRC32 ist ueber die entpackten Daten) + code_stand.code_stand(--code ...) (Werkzeug samt tools-Importen, Inhalt).
Lehre 22.11.2026 (Zwischenstand ohne Code-Stand ging schief, tools/code_stand.py Kopf): Code-Stand ist Pflicht (--code fehlt -> rc 2, kein Lauf).
Treffer: jede --aus-Datei aus der Ablage zurueck (Kopie, atomar per os.replace, NEUE mtime - kette_beleg 'frisch' gilt, Inhalt bitgleich zum frueheren Lauf).
Kein Treffer: Befehl laufen lassen; rc 0 UND alle --aus vorhanden -> Eintrag (Ausgaben kopiert, schluessel.json zuletzt = Erfolgsmarke). rc != 0, fehlende
Ausgabe, Eingabe waehrend des Laufs geaendert, unter MIN_FREI_GB frei -> kein Eintrag (Grund in der Ausgabe). Ohne Schalter ruft gesamtkette den Befehl direkt.
Ablage: RCPARK_STUFEN_CACHE_DIR (Standard /media/oem/scan/rc-park_tmp/stufen_cache)/<name>/<schluessel>/, je Name hoechstens MAX_EINTRAEGE (aelteste weg).
Unter strace (RCPARK_STUFEN_SPUR) unschaedlich: Treffer liest die Eingaben und schreibt die Ausgaben -> die Spur zeigt dieselben Mengen.
Verwandt: tools/bau_cache.py (Generator per strace-Spur), tools/tiefe_lokal.py ablage (Zwischenstand je Schluessel), tools/code_stand.py, tools/lauf_bitgleich.py.
Test: tools/test_stufen_cache.py. Nur Standardbibliothek.
CLI: stufen_cache.py --name N --ein D ... --code W.py ... --aus D ... -- <befehl ...>   (rc = rc des Befehls bzw. 0 bei Treffer)
"""
import os, sys, json, time, shutil, hashlib, zipfile, argparse, subprocess, tempfile

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
MAX_EINTRAEGE = 2             # je Stufe (draehte ~440 MB je Eintrag: Anzeige-Wolke 388 MB + Farben 48 MB)
MIN_FREI_GB = 15              # wie tools/bau_cache.py (Mindestplatz, Memory feedback-interne-ssd-nur-noetiges)


def ablage(name, env=None):
    env = os.environ if env is None else env
    return os.path.join(env.get("RCPARK_STUFEN_CACHE_DIR") or "/media/oem/scan/rc-park_tmp/stufen_cache", name)


def inhalt(p):
    """Inhalt-Fingerabdruck einer Eingabe; 'fehlt' wenn nicht da. .npz: Mitglieder (Name, Groesse, CRC32) statt Bytes (Zip-Zeitstempel)."""
    if not os.path.isfile(p): return "fehlt"
    if p.endswith(".npz"):
        try:
            with zipfile.ZipFile(p) as z: return "npz:" + hashlib.sha1(json.dumps(sorted((i.filename, i.file_size, i.CRC) for i in z.infolist())).encode()).hexdigest()
        except zipfile.BadZipFile: pass
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def schluessel(cmd, ein, code):
    import code_stand as CS
    roh = dict(cmd=list(cmd), ein={os.path.abspath(p): inhalt(p) for p in ein}, code=CS.code_stand(*code))
    return hashlib.sha1(json.dumps(roh, sort_keys=True).encode()).hexdigest()[:20], roh


_CODE = {}


def frische_schluessel(ein=(), code=(), werte=None):
    """FRISCHE EINES MESS-ZWISCHENSTANDS (Befund UH1 30.11.2026: dreiervergleich nahm mess_*.json / sigma/ref.stl / Zonen-Teile, sobald die Datei existierte ->
    Uhr-Variante entschied 3 Laeufe lang auf der Messung vom 29.11.). Schluessel = INHALT jeder Eingabe in Reihenfolge (nicht Pfad/mtime: shutil.copy2 behaelt
    die alte mtime) + code_stand der Werkzeuge (Inhalt samt tools-Importen) + Parameter 'werte' (json). Zusammen mit merken/ist_frisch/frisch_oder_weg."""
    import code_stand as CS
    ck = tuple(code)
    if ck and ck not in _CODE: _CODE[ck] = CS.code_stand(*ck)
    roh = dict(ein=[inhalt(p) for p in ein], code=_CODE.get(ck), werte=werte)
    return hashlib.sha1(json.dumps(roh, sort_keys=True, default=str).encode()).hexdigest()[:20]


def marke(ausgabe):
    """Pfad der Frische-Marke: Ordner -> <ordner>/.frische.json, Datei -> <datei>.frische.json."""
    return os.path.join(ausgabe, ".frische.json") if os.path.isdir(ausgabe) else ausgabe.rstrip("/") + ".frische.json"


def merken(ausgabe, k, info=None):
    """Nach erfolgreicher Rechnung: Marke mit Schluessel schreiben (atomar). Ausgabe muss existieren."""
    m = marke(ausgabe); t = m + f".{os.getpid()}.tmp"
    json.dump(dict(schluessel=k, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), info=info), open(t, "w")); os.replace(t, m)


def marke_weg(ausgabe):
    m = marke(ausgabe)
    if os.path.exists(m): os.remove(m)


def ist_frisch(ausgabe, k):
    """-> (frisch, grund). Ohne Marke = Stand vor der Frische-Pruefung = NICHT frisch (nie still uebernehmen)."""
    if not os.path.exists(ausgabe): return False, "fehlt"
    m = marke(ausgabe)
    if not os.path.exists(m): return False, "ohne Frische-Marke (alter Stand)"
    try: k0 = json.load(open(m)).get("schluessel")
    except Exception as x: return False, f"Marke unlesbar ({type(x).__name__})"
    return (True, "Eingaben gleich") if k0 == k else (False, f"Eingaben/Code geaendert (Schluessel {k0} -> {k})")


def frisch_oder_weg(ausgabe, k, was=""):
    """True = wiederverwenden. Sonst Ausgabe (Datei oder Ordner) + Marke entfernen, Grund ausgeben, False (Aufrufer rechnet neu und ruft merken)."""
    ok, grund = ist_frisch(ausgabe, k)
    if ok: print(f"{was}: wiederverwendet ({grund})", flush=True); return True
    if os.path.exists(ausgabe):
        print(f"{was}: VERALTET - {grund} -> neu", flush=True)
        m = marke(ausgabe)
        if os.path.isdir(ausgabe): shutil.rmtree(ausgabe)
        else: os.remove(ausgabe)
        if os.path.exists(m): os.remove(m)
    return False


def _frei_gb(p):
    try: st = os.statvfs(p); return st.f_bavail * st.f_frsize / 2**30
    except OSError: return 0.0


def holen(name, k, aus, env=None):
    """Treffer -> Ausgaben zurueck, True. Kein (vollstaendiger) Eintrag -> False."""
    d = os.path.join(ablage(name, env), k)
    try: m = json.load(open(os.path.join(d, "schluessel.json")))
    except (OSError, ValueError): return False
    if m.get("schluessel") != k or sorted(m.get("aus") or []) != sorted(os.path.abspath(p) for p in aus): return False
    for i, p in enumerate(m["aus"]):
        if not os.path.isfile(os.path.join(d, f"a{i}")): return False
    for i, p in enumerate(m["aus"]):
        os.makedirs(os.path.dirname(p), exist_ok=True); fd, tmp = tempfile.mkstemp(prefix=".stufen_cache_", dir=os.path.dirname(p)); os.close(fd)
        shutil.copyfile(os.path.join(d, f"a{i}"), tmp); os.replace(tmp, p)
    os.utime(d); return True


def ablegen(name, k, roh, aus, t0, env=None):
    """-> (ok, Grund)."""
    aus = [os.path.abspath(p) for p in aus]
    fehlt = [p for p in aus if not os.path.isfile(p)]
    if fehlt: return False, f"Ausgabe fehlt nach dem Lauf: {fehlt[0]}"
    for p in roh["ein"]:
        if os.path.isfile(p) and os.path.getmtime(p) >= t0: return False, f"Eingabe {p} waehrend des Laufs geaendert - nicht abgelegt"
    b = ablage(name, env); os.makedirs(b, exist_ok=True)
    mb = sum(os.path.getsize(p) for p in aus) / 2**20
    if _frei_gb(b) - mb / 1024 < MIN_FREI_GB: return False, f"unter {MIN_FREI_GB} GB frei auf {b} - nicht abgelegt"
    d = os.path.join(b, k); tmp = d + ".tmp"; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    for i, p in enumerate(aus): shutil.copyfile(p, os.path.join(tmp, f"a{i}"))
    json.dump(dict(schluessel=k, aus=aus, roh=roh, zeit=time.time(), lauf_s=round(time.time() - t0, 1), mb=round(mb, 1)), open(os.path.join(tmp, "schluessel.json"), "w"), indent=1)
    shutil.rmtree(d, ignore_errors=True); os.replace(tmp, d)
    alle = sorted((e for e in os.listdir(b) if not e.endswith(".tmp")), key=lambda e: os.path.getmtime(os.path.join(b, e)))
    for e in alle[:max(0, len(alle) - MAX_EINTRAEGE)]: shutil.rmtree(os.path.join(b, e), ignore_errors=True)
    return True, f"{len(aus)} Ausgaben ({mb:.0f} MB)"


def lauf(name, cmd, ein, code, aus, env=None, cwd=None):
    """-> rc. Ausgabe 'STUFEN-CACHE <name>: TREFFER/neu ...'."""
    if not code: print(f"STUFEN-CACHE {name}: FEHLER kein --code (Code-Stand Pflicht, Lehre 22.11.)", flush=True); return 2
    t_s = time.time(); k, roh = schluessel(cmd, ein, code)
    if holen(name, k, aus, env):
        print(f"STUFEN-CACHE {name}: TREFFER {k} - {len(ein)} Eingaben + Code-Stand {roh['code']} gleich; {len(aus)} Ausgaben zurueckgeschrieben in {time.time() - t_s:.1f} s; NICHT neu gerechnet", flush=True)
        return 0
    print(f"STUFEN-CACHE {name}: neu rechnen (kein Eintrag fuer Schluessel {k}, Pruefung {time.time() - t_s:.1f} s)", flush=True)
    t0 = time.time(); rc = subprocess.run(list(cmd), cwd=cwd, env=env).returncode
    if rc != 0: print(f"STUFEN-CACHE {name}: rc {rc} - kein Eintrag", flush=True); return rc
    ok, g = ablegen(name, k, roh, aus, t0, env); print(f"STUFEN-CACHE {name}: {'Eintrag ' + k if ok else 'KEIN Eintrag'} ({g})", flush=True)
    return rc


def befehl(name, cmd, ein, code, aus, py=None):
    """Befehl fuer gesamtkette.lauf: cmd eingewickelt in stufen_cache.py."""
    out = [py or sys.executable, "-I", os.path.join(T, "stufen_cache.py"), "--name", name]
    for p in ein: out += ["--ein", p]
    for c in code: out += ["--code", c]
    for p in aus: out += ["--aus", p]
    return out + ["--"] + list(cmd)


def main(argv):
    if "--" not in argv: print(__doc__); return 2
    i = argv.index("--"); ap = argparse.ArgumentParser(); ap.add_argument("--name", required=True); ap.add_argument("--ein", action="append", default=[])
    ap.add_argument("--code", action="append", default=[]); ap.add_argument("--aus", action="append", default=[]); a = ap.parse_args(argv[:i])
    return lauf(a.name, argv[i + 1:], a.ein, a.code, a.aus)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
