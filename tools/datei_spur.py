#!/usr/bin/env python3
"""datei_spur.py - DATEI-SPUR eines Befehls (strace -f, alle Dateizugriffe auch von Kindprozessen und C-Bibliotheken): was er LIEST, SCHREIBT, LOESCHT,
nur PRUEFT (stat/exists) oder vergeblich sucht (ENOENT). Grundlage fuer
  - tools/bau_cache.py  (Bau nur neu, wenn sich eine gelesene Eingabe geaendert hat; 28.11.2026, 12 Bauten = 28,9 min in den Laeufen integ-1128a..d),
  - gesamtkette RCPARK_STUFEN_SPUR=1 (Lese-/Schreibmenge JE STUFE -> tools/stufen_graph.py -> unabhaengige Stufen fuer tools/stufen_parallel.py).
Verwandt/Vorlaeufer: tools/stufen_parallel.py (GRAPH von Hand aus Code-Lesen), tools/code_stand.py (Code-Stand fein), tools/kette_beleg.py (Frische einer Ausgabe),
tools/laufzeit_bericht.py (Zeit je Stufe), tools/auslastung_messen.py (Kerne/GPU je Stufe).

WARUM strace und nicht ein Python-Audit-Hook: Generator und Stufen lesen auch ueber C (cv2.imread, np.load-mmap, trimesh/manifold) und starten Kindprozesse
(teils mit python -I, dort greift kein sitecustomize). strace -f sieht jeden Systemaufruf; -y schreibt Verzeichnis- und Ergebnis-Deskriptoren als absolute Pfade
(strace >= 6: 'openat(AT_FDCWD</arbeits/ordner>, "rel", ...) = 3</abs/datei>'), daher kein Nachfuehren des Arbeitsordners noetig.
Kosten: nur die Dateiaufrufe werden angehalten (Python-Importe ~ tausende stat); Rechenzeit (numpy/manifold/CUDA) bleibt unberuehrt. Messung Phase 2.

Rollen je Pfad (erstes Ereignis entscheidet, ob es eine EINGABE ist): R gelesen (Inhalt), L Verzeichnis gelistet, S nur stat/exists/access, N gesucht + fehlte,
W geschrieben/angelegt/Ziel einer Umbenennung, D geloescht/Quelle einer Umbenennung.
API: befehl(cmd, spur) -> strace-Kommando; lesen(spur) -> {pfad: [rollen in Reihenfolge]}; zusammenfassen(ereignisse) -> dict(eingaben, ausgaben, geloescht,
fehlend, gelistet, nur_stat, lesen_vor_schreiben, geraete = geoeffnete /dev/nvidia*). Nur Standardbibliothek.
CLI: datei_spur.py lauf SPUR.json -- CMD ...   (fuehrt CMD unter strace aus, rc = rc von CMD, schreibt die Zusammenfassung)
     datei_spur.py zeigen ROH.txt              (Zusammenfassung einer rohen strace-Ausgabe)
"""
import os, re, sys, json, codecs, shutil, tempfile, subprocess

SPUR_AKTIV = "RCPARK_SPUR_AKTIV"      # gesetzt, solange ein Befehl unter strace laeuft: verschachteltes strace kann nicht anhaengen (ptrace belegt)
# Nie Ein-/Ausgabe: Kernel-/Geraetedateien, Python-Bytecode-Ablage (wird neu erzeugt), Sperrdateien.
AUSSEN = ("/proc/", "/sys/", "/dev/", "/run/")
GPU_GERAETE = ("/dev/nvidia",)        # 10.12.2026: CUDA oeffnet /dev/nvidiactl, /dev/nvidia0, /dev/nvidia-uvm -> Feld 'geraete' der Zusammenfassung
_ZEILE = re.compile(r"^(\d+)\s+(.*)$")
_AUFRUF = re.compile(r"^([a-z0-9_]+)\((.*)\)\s+=\s+(.*)$", re.S)
_STR = re.compile(r'"((?:[^"\\]|\\.)*)"')
_DECO = re.compile(r"<((?:[^<>\\]|\\.)*)>")
_SCHREIB_FLAGS = ("O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC", "O_APPEND")


def verfolgt(env=None):
    """04.12.2026 KET81 (Lauf 1204i): Grund, warum strace hier NICHT anhaengen kann (verschachtelt), sonst None.
    RCPARK_SPUR_AKTIV=1 (eigene aeussere Spur) oder /proc/self/status TracerPid != 0 (irgendein Tracer, z. B. strace -f eines Elternprozesses)."""
    env = os.environ if env is None else env
    if env.get(SPUR_AKTIV) == "1": return f"aeussere Datei-Spur aktiv ({SPUR_AKTIV}=1)"
    try:
        for z in open("/proc/self/status"):
            if z.startswith("TracerPid:") and z.split()[1] != "0": return f"Prozess wird schon verfolgt (TracerPid {z.split()[1]})"
    except OSError: pass
    return None


def verfuegbar(env=None):
    """strace vorhanden UND hier keine aeussere Spur (verschachteltes strace scheitert mit PTRACE_TRACEME EPERM)."""
    return shutil.which("strace") is not None and verfolgt(env) is None


_STRACE_ARG = {"-o", "-s", "-e", "-p", "-u", "-E", "-P", "-a", "-b", "-I", "-X", "-O", "-S", "-U"}


def _strace_teile(cmd):
    """cmd enthaelt eine strace-Huelle (auch eingebettet, z. B. vorziehen: unshare ... sh -c ... strace ... cmd)? -> (spur-Datei | '', Befehl ohne diese Huelle), sonst None."""
    cmd = list(cmd)
    k = next((j for j, x in enumerate(cmd) if os.path.basename(str(x)) == "strace"), None)
    if k is None: return None
    vor, cmd = cmd[:k], cmd[k:]
    i, spur = 1, ""
    while i < len(cmd) and str(cmd[i]).startswith("-") and cmd[i] != "--":
        if cmd[i] in _STRACE_ARG and i + 1 < len(cmd):
            if cmd[i] == "-o": spur = cmd[i + 1]
            i += 2
        else: i += 1
    if i < len(cmd) and cmd[i] == "--": i += 1
    return spur, vor + cmd[i:]


def spur_von(cmd):
    """Spur-Datei, wenn cmd schon eine strace-Huelle ist (z. B. Fliessband-Nebenprozess), sonst None."""
    t = _strace_teile(cmd)
    return (t[0] or "-") if t else None


def ohne_spur(cmd):
    """Alle strace-Huellen entfernen -> der eigentliche Befehl (Rueckfall nach PTRACE-Fehler)."""
    cmd = list(cmd); t = _strace_teile(cmd)
    while t: cmd = t[1]; t = _strace_teile(cmd)
    return cmd


def ptrace_fehler(text):
    """strace konnte nicht anhaengen (verschachtelt, ptrace_scope, Container)?"""
    t = text or ""
    return "strace:" in t and ("PTRACE_TRACEME" in t or "ptrace(" in t) and ("nicht zul" in t or "not permitted" in t or "EPERM" in t)


def befehl(cmd, spur):
    """strace-Huelle um cmd (Liste). -f Kinder/Faeden, -qq ohne Anhaenge-Meldungen, -s 4096 volle Pfade, -y Deskriptoren als Pfade, nur Dateiaufrufe.
    04.12.2026 KET81: nie verschachteln - ist cmd schon eine strace-Huelle, bleibt er unveraendert (die eigene Spur-Datei bleibt dann LEER; Aufrufer pruefen
    vorher spur_von(cmd) und melden 'keine zweite Spur', leere Spur ergibt nie einen Cache-Eintrag)."""
    if spur_von(cmd): return list(cmd)
    return ["strace", "-f", "-qq", "-s", "4096", "-y", "-o", spur, "-e", "trace=%file"] + list(cmd)


def _dek(s):
    try: return codecs.escape_decode(s.encode("latin-1", "backslashreplace"))[0].decode("utf-8", "surrogateescape")
    except Exception: return s


def _abs(pfad, basis):
    if not pfad: return None
    p = pfad if pfad.startswith("/") else os.path.join(basis or "/", pfad)
    return os.path.normpath(p)


def _dirfd_basis(arg):
    """'AT_FDCWD</a/b>' oder '3</a/b>' -> '/a/b'."""
    m = _DECO.search(arg or "")
    return _dek(m.group(1)) if m else None


def _ok(ret):
    return not ret.lstrip().startswith("-1")


def _enoent(ret):
    return "ENOENT" in ret or "ENOTDIR" in ret


def ereignisse(zeilen):
    """Rohe strace-Zeilen -> Liste (pfad, rolle) in Reihenfolge. Faeden: '<unfinished ...>' / '<... x resumed>' werden je Prozess zusammengesetzt."""
    offen, cwd, out = {}, {}, []
    for z in zeilen:
        m = _ZEILE.match(z.rstrip("\n"))
        if not m: continue
        pid, rest = m.group(1), m.group(2)
        if rest.startswith("+++") or rest.startswith("---"): continue
        if rest.endswith("<unfinished ...>"): offen[pid] = rest[: -len("<unfinished ...>")]; continue
        r_ = re.match(r"^<\.\.\. [a-z0-9_]+ resumed>(.*)$", rest)
        if r_: rest = offen.pop(pid, "") + r_.group(1)
        a = _AUFRUF.match(rest)
        if not a: continue
        name, args, ret = a.group(1), a.group(2), a.group(3)
        teile = [t.strip() for t in re.split(r",\s(?=(?:[^\"]*\"[^\"]*\")*[^\"]*$)", args)]   # Kommas ausserhalb von "..."
        strs = [_dek(s) for s in _STR.findall(args)]
        b0 = _dirfd_basis(teile[0]) if teile and ("AT_FDCWD" in teile[0] or re.match(r"^\d+<", teile[0])) else None
        if b0 and "AT_FDCWD" in teile[0]: cwd[pid] = b0
        basis = b0 or cwd.get(pid)
        if name in ("openat", "open", "creat", "openat2"):
            if not strs: continue
            p = _abs(strs[0], basis); fl = args
            if _ok(ret):
                d = _DECO.search(ret); pz = _dek(d.group(1)) if d else p
                if name != "creat" and "O_EXCL" not in fl and ("O_APPEND" in fl or ("O_RDWR" in fl and "O_TRUNC" not in fl)):   # O_EXCL = neue Datei (mkstemp)
                    out += [(pz, "R"), (pz, "W")]      # 30.11.2026: Anhaengen/Aendern an Ort = alter Inhalt bleibt Teil des Ergebnisses -> Lesen vor Schreiben (Cache: kein Eintrag)
                elif name == "creat" or any(f in fl for f in _SCHREIB_FLAGS): out.append((pz, "W"))
                elif "O_DIRECTORY" in fl: out.append((pz, "L"))
                elif "O_PATH" in fl: out.append((pz, "S"))
                else: out.append((pz, "R"))
            elif _enoent(ret): out.append((p, "N"))
        elif name in ("stat", "lstat", "newfstatat", "fstatat64", "statx", "access", "faccessat", "faccessat2", "readlink", "readlinkat", "statfs", "getxattr", "lgetxattr"):
            if not strs or (name in ("newfstatat", "statx", "fstatat64") and strs[0] == "" and "AT_EMPTY_PATH" in args): continue   # fstat ueber Deskriptor
            p = _abs(strs[0], basis)
            if _ok(ret): out.append((p, "S"))
            elif _enoent(ret): out.append((p, "N"))
        elif name in ("execve", "execveat"):
            if strs and _ok(ret): out.append((_abs(strs[0], basis), "R"))
        elif name in ("unlink", "unlinkat", "rmdir"):
            if strs and _ok(ret): out.append((_abs(strs[-1] if name == "unlinkat" else strs[0], basis), "D"))
        elif name in ("rename", "renameat", "renameat2"):
            if len(strs) >= 2 and _ok(ret):
                if name == "rename": q_, z_ = _abs(strs[0], basis), _abs(strs[1], basis)
                else:
                    ziel_b = _dirfd_basis(teile[2]) if len(teile) > 2 else basis
                    q_, z_ = _abs(strs[0], basis), _abs(strs[1], ziel_b or basis)
                out += [(q_, "D"), (z_, "W")]
        elif name in ("mkdir", "mkdirat", "link", "linkat", "symlink", "symlinkat", "truncate", "chmod", "fchmodat", "utimensat", "utime", "utimes"):
            if strs and _ok(ret): out.append((_abs(strs[-1] if name in ("link", "linkat", "symlink", "symlinkat", "mkdirat", "fchmodat", "utimensat") else strs[0], basis), "W"))
    return out


def kanonisch(ev):
    """06.12.2026 (Befund Fliessband 'eingaben <daten>/konvergenz/<lauf>/formsitz.json nach dem Start geaendert'): strace -y meldet geoeffnete Dateien
    AUFGELOEST (Deskriptor-Pfad = realpath), stat/unlink/rename aber WOERTLICH. Liegt ein Ordner hinter einem Symlink (z. B. /media/oem/scan/rc-park_daten/<obj>
    -> /media/oem/rcdaten/...), zerfaellt eine Datei in zwei Pfade: tmp+os.replace (W) unter dem Symlink, Lesen (R) unter dem Ziel -> eigene Ausgabe sah wie
    fremde Eingabe aus. Hier jeden Pfad auf realpath(Ordner)/Name abbilden (letzte Komponente bleibt, ein Symlink selbst bleibt er selbst), Reihenfolge bleibt."""
    m = {}
    def k(p):
        if not p: return p
        d, b = os.path.split(p)
        if d not in m: m[d] = os.path.realpath(d) if d else d
        return os.path.join(m[d], b) if b else m[d]
    return [(k(p), r) for p, r in ev]


def lesen(spur):
    with open(spur, errors="replace") as f: return ereignisse(f)


def _innen(p, aussen=AUSSEN, ohne=()):
    if not p or p.startswith(aussen): return False
    if "/__pycache__/" in p or p.endswith(".lock"): return False
    return not any(p == o or p.startswith(o.rstrip("/") + "/") for o in ohne)


def zusammenfassen(ev, ohne=()):
    """ev = ereignisse(...). ohne = Ordner, die nie zaehlen (Temp). -> dict mit sortierten Listen.
    eingaben  = erstes Ereignis R (Inhalt gelesen, bevor ER schrieb); nur_stat = erstes Ereignis S und nie gelesen; fehlend = erstes Ereignis N (vor eigenem Schreiben);
    gelistet  = L; ausgaben = je geschrieben (W), am Ende nicht geloescht; geloescht = zuletzt D; lesen_vor_schreiben = Pfad mit R vor einem eigenen W (Platz-Aenderung)."""
    rollen = {}
    for p, r in ev:
        if _innen(p, ohne=ohne): rollen.setdefault(p, []).append(r)
    ein, stat_, fehl, gel, aus, weg, lvs = [], [], [], [], [], [], []
    for p, rs in rollen.items():
        erst = rs[0]; w_ = "W" in rs or "D" in rs
        if erst == "R": ein.append(p)
        elif erst == "S" and "R" not in rs:
            if not w_: stat_.append(p)                                        # eigene Ausgabe vorher nur geprueft (exists vor dem Schreiben) -> keine Eingabe
        elif erst == "S" and "R" in rs and (not w_ or rs.index("R") < min(rs.index(x) for x in ("W", "D") if x in rs)): ein.append(p)
        elif erst == "N" and not w_: fehl.append(p)
        if erst == "L" or ("L" in rs and not w_): gel.append(p)
        if w_:
            if "R" in rs and rs.index("R") < min(rs.index(x) for x in ("W", "D") if x in rs): lvs.append(p)
            (weg if rs[max(i for i, x in enumerate(rs) if x in "WD")] == "D" else aus).append(p)
    S = lambda L: sorted(set(L))
    gel = S(gel); ein = S(x for x in ein if x not in set(lvs))
    # 10.12.2026 M2 Laufzeit: GPU-Geraete, die die Stufe geoeffnet hat (vor dem AUSSEN-Filter; /dev/ zaehlt nie als Ein-/Ausgabe). Feld IMMER da (leer = keine
    # GPU geoeffnet) - nur so ist 'GPU-frei' belegbar (stufen_parallel.gpu_stufen_aus_spur; vorher 0 von 134 Stufen GPU, obwohl 23 > 100 MiB VRAM zeigten).
    ger = S(p for p, r in ev if p and p.startswith(GPU_GERAETE) and r in ("R", "W"))
    return dict(eingaben=ein, nur_stat=S(stat_), fehlend=S(fehl), gelistet=gel, ausgaben=S(aus), geloescht=S(weg), lesen_vor_schreiben=S(lvs), geraete=ger)


def lauf(cmd, ohne=(), cwd=None, env=None, roh=None):
    """cmd unter strace ausfuehren -> (rc, zusammenfassung | None). Ohne strace oder unter aeusserer Spur: (rc, None) - Befehl laeuft trotzdem."""
    env = dict(os.environ if env is None else env)
    if not verfuegbar(env) or spur_von(cmd):
        return subprocess.run(cmd, cwd=cwd, env=env).returncode, None
    fd, sp = tempfile.mkstemp(prefix="datei_spur_", suffix=".txt"); os.close(fd)
    env[SPUR_AKTIV] = "1"
    try:
        rc = subprocess.run(befehl(cmd, sp), cwd=cwd, env=env).returncode
        if rc != 0 and os.path.getsize(sp) == 0:                         # KET81: strace startete den Befehl gar nicht (PTRACE-Fehler) - nie still rc 1:
            print("SPUR-RUECKFALL datei_spur: strace konnte nicht anhaengen (leere Spur) - Befehl einmal OHNE Spur wiederholt (keine Lesemenge)", file=sys.stderr, flush=True)
            env.pop(SPUR_AKTIV, None)
            return subprocess.run(cmd, cwd=cwd, env=env).returncode, None
        ev = lesen(sp)
        if roh: shutil.copy(sp, roh)
    finally:
        if os.path.exists(sp): os.remove(sp)
    tmp = [tempfile.gettempdir()] + list(ohne)
    return rc, zusammenfassen(ev, ohne=tmp)


def main(argv):
    if len(argv) >= 2 and argv[0] == "zeigen":
        print(json.dumps({k: (v if len(v) <= 40 else v[:40] + [f"... +{len(v) - 40}"]) for k, v in zusammenfassen(lesen(argv[1])).items()}, indent=1, ensure_ascii=False)); return 0
    if len(argv) >= 3 and argv[0] == "lauf" and "--" in argv:
        i = argv.index("--"); rc, z = lauf(argv[i + 1:])
        json.dump(z, open(argv[1], "w"), indent=1, ensure_ascii=False); return rc
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
