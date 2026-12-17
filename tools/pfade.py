#!/usr/bin/env python3
"""pfade.py - EINE Stelle fuer Projektpfade und Python-Umgebungen (20.11.2026; bisher 179 Werkzeuge mit hart eingetragenen Objektnamen, 57 mit Datenpfad).
Neue Werkzeuge: `from pfade import ROOT, DATEN, objekt_dir, daten_dir, PY` statt Pfade selbst zu schreiben. Ohne Abhaengigkeiten, jede Umgebung.
  python3 tools/pfade.py            zeigt alle Pfade und prueft, ob sie da sind (rc 1 = etwas fehlt)"""
import os, sys, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools"); MODELLE = os.path.join(ROOT, "modelle")
SCAN = "/media/oem/scan"; GROSS = "/media/oem/rcdaten"                 # scan = Datenplatte (knapp), rcdaten = 2-TB-Platte fuer Grossdaten
DATEN = os.path.join(SCAN, "rc-park_daten"); JOB_LOGS = os.path.join(DATEN, "job_logs")
PY = {"seg": os.path.join(SCAN, "venv-seg/bin/python"), "col": os.path.join(SCAN, "venv-colmap/bin/python"), "gen": os.path.expanduser("~/.venvs/rcpark/bin/python")}
COLMAP = os.path.join(SCAN, "colmap-build/prefix/bin/colmap")


def objekt_dir(obj):
    """modelle/<obj> (objekt.json, masstabelle.json, audit/)."""
    return os.path.join(MODELLE, obj)


def objekt_json(obj):
    return os.path.join(objekt_dir(obj), "objekt.json")


def daten_dir(obj, anlegen=False):
    """Grossdaten eines Objekts: /media/oem/scan/rc-park_daten/<obj> (darf Symlink nach rcdaten sein)."""
    d = os.path.join(DATEN, obj)
    if anlegen: os.makedirs(d, exist_ok=True)
    return d


def hauptordner(root=None):
    """Hauptordner (Haupt-Checkout) eines git-Worktrees: RCPARK_HAUPTORDNER, sonst aus <root>/.git ('gitdir: <haupt>/.git/worktrees/<name>'); kein Worktree -> None.
    08.12.2026 (TOR78 Kranz): ein aus dem Worktree gestarteter Job ohne RCPARK_HAUPTORDNER verlor still 893 von 1319 Kameras (fotos_dir nur im Hauptordner)."""
    h = os.environ.get("RCPARK_HAUPTORDNER")
    if h: return h
    g = os.path.join(root or ROOT, ".git")
    if os.path.isfile(g):
        try: z = open(g, encoding="utf-8").read().strip()
        except OSError: return None
        if z.startswith("gitdir:"):
            p = os.path.normpath(z[7:].strip()); teile = p.split(os.sep)
            if len(teile) >= 3 and teile[-2] == "worktrees" and teile[-3] == ".git": return os.sep.join(teile[:-3]) or os.sep
    return None


def repo_pfad(rel, root=None):
    """Pfad einer Repo-Eingabe (objekt.json 'fotos_dir', 'stl', ...): absolut -> unveraendert; sonst <root>/<rel>. Fehlt es dort und ist RCPARK_HAUPTORDNER gesetzt
    (tools/schnelltest.sh in einem git-Worktree: unversionierte Eingaben wie daten/<obj>/fotos, modelle/stl/*.stl liegen nur im Hauptordner), dann <haupt>/<rel> -
    NUR ZUM LESEN (22.11.2026: jeder Agent verlor eine Runde an 3 roten Schnelltest-Zeilen wegen fehlender unversionierter Eingaben)."""
    if os.path.isabs(rel): return rel
    p = os.path.join(root or ROOT, rel); h = hauptordner(root)
    if not os.path.exists(p) and h and os.path.exists(os.path.join(h, rel)): return os.path.join(h, rel)
    return p


def foto_aus_k(kamera):
    """Bild einer K-Datei-Kamera, das NICHT im fotos_dir liegt: kamera['bild_datei'] (tools/kameras_zusatz.py, 28.11.2026: vorbereitete Handybilder der
    Zusatzordner - der Sammelordner bleibt unveraendert, seine Namensliste ist der Fotosatz-Hash der SfM-Stufe). -> [pfad] oder [] (Leser: 'glob(...) or foto_aus_k(kk)')."""
    p = (kamera or {}).get("bild_datei") if isinstance(kamera, dict) else None
    return [p] if p and os.path.isfile(p) else []


FOTO_ENDUNGEN = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp")


class FotoMehrdeutig(ValueError):
    """Zu einem Kameranamen passen mehrere Fotos - nie still eines waehlen (17.12.2026, Fund kamera1)."""


def foto_zu_nr(fotos_dir, nr):
    """EXAKTE Zuordnung Kamera/Foto-Nr -> Foto im fotos_dir (17.12.2026, Kleinfehler-Fund kamera1: glob(nr + '_*') vor glob(nr + '.*') gab der
    Kamera 'nr' das fremde Bild 'nr_2.jpg', schwabentor-1122 45 K-Dateien). -> [pfad] oder [] (Leser: 'foto_zu_nr(fd, nr) or foto_aus_k(kk)').
    1) Basisname == nr, Endung aus FOTO_ENDUNGEN (gross/klein egal); mehrere (nr.jpg + nr.png) -> FotoMehrdeutig.
    2) sonst Altbenennung '<nr>_<Originalname>' (martinstor 030_Freiburg_...jpg): genau EIN Kandidat; mehrere -> FotoMehrdeutig;
       nur 'nr_<Ziffern>' (Kopie/anderes Bild wie vf_020_2) -> FotoMehrdeutig (Kamera nr hat kein eigenes Foto, fremdes nicht nehmen)."""
    if not fotos_dir or not nr: return []
    e = glob.escape(nr); ok = lambda p: os.path.splitext(p)[1].lower() in FOTO_ENDUNGEN and os.path.isfile(p)
    ex = sorted(p for p in glob.glob(os.path.join(fotos_dir, e + ".*")) if ok(p) and os.path.splitext(os.path.basename(p))[0] == nr)
    if len(ex) == 1: return ex
    if ex: raise FotoMehrdeutig(f"Foto zu '{nr}' mehrdeutig: {[os.path.basename(p) for p in ex]}")
    alt = sorted(p for p in glob.glob(os.path.join(fotos_dir, e + "_*")) if ok(p))
    if not alt: return []
    rest = [os.path.splitext(os.path.basename(p))[0][len(nr) + 1:] for p in alt]
    if len(alt) > 1 or rest[0].isdigit():
        raise FotoMehrdeutig(f"Foto zu '{nr}': kein {nr}.<endung>, nur Praefix-Kandidaten {[os.path.basename(p) for p in alt]} (anderes Bild?)")
    return alt


CACHE_WURZEL_STD = os.path.join(SCAN, "rc-park_tmp")


def cache_ordner(name):
    """01.12.2026 Fehlerklasse 'Probelauf im Namensraum schreibt in GEMEINSAME feste Cache-Ordner' (foto_stoermaske roh/bericht.json -> Fingerabdruck eines
    eingefrorenen Teilbau-Stands geaendert, Kurzkette verweigert): fester Cache-/Arbeitsordner eines Werkzeugs = <RCPARK_CACHE_WURZEL oder
    /media/oem/scan/rc-park_tmp>/<name>. Ein Probelauf setzt RCPARK_CACHE_WURZEL in seinen Namensraum (tools/ketten_probelauf.sh). Test: tools/test_cache_namensraum.py."""
    return os.path.join(os.environ.get("RCPARK_CACHE_WURZEL") or CACHE_WURZEL_STD, name)


def schreibe_wenn_anders(pfad, inhalt):
    """Cache-/Berichtsschreiber: schreibt pfad NUR, wenn sich der Inhalt (str = UTF-8 oder bytes) aendert - sonst bleibt die Datei (mtime!) unberuehrt
    (stand_huelle-Fingerabdruck zaehlt mtime). Atomar (Zwischendatei + replace). -> True = geschrieben, False = Inhalt war gleich."""
    b = inhalt.encode("utf-8") if isinstance(inhalt, str) else bytes(inhalt)
    try:
        with open(pfad, "rb") as fh:
            if fh.read() == b: return False
    except OSError: pass
    d = os.path.dirname(os.path.abspath(pfad)); os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, f".{os.path.basename(pfad)}.{os.getpid()}.tmp")
    try:
        with open(tmp, "wb") as fh: fh.write(b)
        os.replace(tmp, pfad)
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    return True


def json_wenn_anders(pfad, obj, **kw):
    """json.dump-Ersatz fuer Cache-Berichte (Standard ensure_ascii=False, indent=1) ueber schreibe_wenn_anders."""
    import json
    kw.setdefault("ensure_ascii", False); kw.setdefault("indent", 1)
    return schreibe_wenn_anders(pfad, json.dumps(obj, **kw))


TEMP_KANDIDATEN =(os.path.join(GROSS, "tmp"), os.path.join(SCAN, "rc-park_tmp"))   # 22.11.2026: Root (48 GB) lief zweimal voll, u. a. /tmp/test_vordach_* je 23 MB nach jedem Schnelltest


def temp_wurzel():
    """Wurzel fuer Temp-Ordner, NIE Root, wenn es anders geht: $TMPDIR (gesetzt, vorhanden, beschreibbar) -> /media/oem/rcdaten/tmp -> /media/oem/scan/rc-park_tmp
    -> System-Temp (nur wenn keine Datenplatte eingehaengt ist; die Unterordner liegen AUF der Platte, fehlt sie, fehlt auch der Ordner)."""
    for k in (os.environ.get("TMPDIR") or "",) + TEMP_KANDIDATEN:
        if k and os.path.isdir(k) and os.access(k, os.W_OK): return k
    import tempfile
    return tempfile.gettempdir()


def _auf_root(p):
    try: return os.stat(p).st_dev == os.stat("/").st_dev
    except OSError: return True


def arbeits_wurzel():
    """Wurzel fuer GROSSE Arbeitsordner: RCPARK_TMP -> TMPDIR -> TEMP_KANDIDATEN, nur Ordner, die NICHT auf der Root-Platte liegen (ein auf /tmp gesetztes TMPDIR
    zaehlt nicht). -> (pfad, warnung|None). Rueckfall System-Temp nur ohne Datenplatte, dann mit lauter WARNUNG."""
    for k in (os.environ.get("RCPARK_TMP") or "", os.environ.get("TMPDIR") or "") + tuple(TEMP_KANDIDATEN):
        if k and os.path.isdir(k) and os.access(k, os.W_OK) and not _auf_root(k): return k, None
    import tempfile
    t = tempfile.gettempdir()
    return t, f"WARNUNG ARBEITSORDNER AUF ROOT ({t}): keine Datenplatte beschreibbar (RCPARK_TMP/TMPDIR/{'/'.join(TEMP_KANDIDATEN)}) - Root-Platte kann volllaufen"


class _Abbruch(SystemExit):
    pass


def arbeitsordner(prefix="arbeit_", behalten=None):
    """29.11.2026 Fehlerklasse 'grosse Zwischendateien im System-/tmp (Root), bei Abbruch nie aufgeraeumt' (/tmp/endmodell_zonen_* je 2,45 GB vom 28.11.):
    Kontextmanager -> Ordner unter arbeits_wurzel(); wird IMMER entfernt (Ende, Ausnahme, sys.exit, SIGTERM/SIGHUP/SIGINT; nicht SIGKILL/Stromausfall -
    dafuer meldet der Schnelltest-Waechter liegengebliebene Ordner). RCPARK_ARBEIT_BEHALTEN=1 (oder behalten=True) laesst ihn zur Fehlersuche stehen (Pfad gemeldet).
    Nutzung: `with pfade.arbeitsordner("endmodell_zonen_") as td: ...`"""
    import contextlib, tempfile, shutil, signal, threading

    @contextlib.contextmanager
    def _cm():
        w, warn = arbeits_wurzel()
        if warn: print(warn, file=sys.stderr, flush=True)
        d = tempfile.mkdtemp(prefix=prefix, dir=w)
        beh = (os.environ.get("RCPARK_ARBEIT_BEHALTEN") == "1") if behalten is None else bool(behalten)
        alt = {}
        if threading.current_thread() is threading.main_thread():
            def _h(sig, _f): raise _Abbruch(128 + sig)
            for s in (signal.SIGTERM, signal.SIGHUP):
                try:
                    if signal.getsignal(s) in (signal.SIG_DFL, None): alt[s] = signal.signal(s, _h)
                except (ValueError, OSError): pass
        try:
            yield d
        finally:
            for s, h in alt.items():
                try: signal.signal(s, h)
                except (ValueError, OSError): pass
            if beh: print(f"(Arbeitsordner bleibt stehen: {d})", file=sys.stderr, flush=True)
            else: shutil.rmtree(d, ignore_errors=True)
    return _cm()


def temp_ordner(prefix="tmp_"):
    """Neuer Temp-Ordner unter temp_wurzel(), der beim Prozessende entfernt wird (atexit: auch nach Ausnahme/assert/sys.exit, nicht nach SIGKILL).
    RCPARK_TEST_BEHALTEN=1 laesst ihn zum Ansehen stehen (Pfad wird gemeldet). Ersatz fuer tempfile.mkdtemp in Tests und Selbsttests."""
    import tempfile, atexit, shutil
    d = tempfile.mkdtemp(prefix=prefix, dir=temp_wurzel())
    if os.environ.get("RCPARK_TEST_BEHALTEN") == "1": print(f"(Temp-Ordner bleibt stehen: {d})", file=sys.stderr)
    else: atexit.register(shutil.rmtree, d, True)
    return d


if __name__ == "__main__":
    fehlt = 0
    for n, p in [("ROOT", ROOT), ("SCAN", SCAN), ("GROSS", GROSS), ("DATEN", DATEN), ("JOB_LOGS", JOB_LOGS), ("COLMAP", COLMAP)] + [(f"PY[{k}]", v) for k, v in PY.items()]:
        ok = os.path.exists(p); fehlt += not ok; print(f"{'ok  ' if ok else 'FEHLT'} {n:9s} {p}")
    sys.exit(1 if fehlt else 0)
