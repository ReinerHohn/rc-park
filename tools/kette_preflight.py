#!/usr/bin/env python3
"""kette_preflight.py <ziel> [<quelle>] [--stufen bauen,kanten,...] - PREFLIGHT der Gesamtkette VOR der ersten Stufe (< 1 min, nur CPU, schreibt nichts).
Verwandt/Vorlaeufer: GENERATOR_FEHLT in tools/gesamtkette.py (25.11.2026, jetzt hier: generator_fehlt()), tools/kette_beleg.py (Beleg NACH einer Stufe),
tools/test_undefinierte_namen.py (pyflakes), tools/platz_pruefen.py (Platztor je Stufe), tools/code_stand.py (Importsuche).

WARUM (Analyse 25.11.2026, 37 Kettenlogs kette-schwabentor-null-1122*): 13,4 von 57 h Kettenzeit (23 %) wertlos durch Infrastruktur - 1122ze 4,5 h am alten STL
(Generator fehlte im Arbeitsbaum), zwei Fehlstarts wegen fehlender daten/*-Verknuepfungen, 1122r/q5-q95 NameError erst nach 20 min Rechnung. Alles davon war VOR der
ersten Stufe in Sekunden erkennbar.
PRUEFT (jede Verletzung = eine Zeile 'FEHLER <CODE>: ...', die Kette bricht ab):
  OBJEKT_FEHLT        modelle/<ziel>/objekt.json fehlt/unlesbar (ausser Stufe 'anlegen' laeuft und legt es an).
  GENERATOR_FEHLT     Generator (Pfad aus objekt.json 'generator', sonst modelle/<ziel>_gen.py) fehlt, sobald eine BAUENDE Stufe dran ist (bauen..seiten).
  EINGABE_FEHLT       Pfad-Argumente des Generatorbefehls (daten/..., modelle/...) fehlen; Ausgabeordner des STL fehlt/nicht beschreibbar; tote Verknuepfung
                      unter daten/<ziel>, daten/<quelle>, fotos_dir; fotos_dir fehlt, obwohl ein Foto lesende Stufe ohne vorheriges Sammeln dran ist.
  STL_FEHLT           nur lesende Stufen (kanten..druck) ohne Bau, aber das STL fehlt.
  ARBEITSBAUM_UNVOLLSTAENDIG  Kette laeuft aus einem git-Arbeitsbaum, im Haupt-Checkout gibt es eine UNVERSIONIERTE Eingabe (Generator, objekt.json, daten/<ziel>,
                      daten/<quelle>, modelle/stl), die hier fehlt (Fall 1122ze) -> einhaengen (ln -s <haupt>/<pfad> <hier>/<pfad>).
  WERKZEUG_FEHLT / SYNTAX  jedes tools/*.py|sh, das gesamtkette.py als Zeichenkette aufruft (Kommentare zaehlen nicht), samt rekursiver tools-Importe und Generator:
                      vorhanden, compile() (in-memory, kein .pyc) bzw. bash -n.
  UNDEFINIERT         neue undefinierte Namen (tools/test_undefinierte_namen.py, pyflakes) in einem dieser Werkzeuge (Fall q5,q95 im Kommentar). Fehlt pyflakes: Hinweis.
  PLATZ               Platztor (Aufrufer reicht die Funktion herein, gesamtkette: platz_tor_rc/platz_fehler).
  TEILBAU_IN_OBJEKT   (28.11.2026) voller Lauf (kein --teilbau), aber objekt.json traegt den Teilbau-Marker 'teilbau' oder 'fassade_fein' zeigt ausserhalb
                      von <daten>/<ziel> (z. B. rc-park_teilbau/.../teil_*/daten/fassade_fein) - Kette 1127b/1128a lasen so das Wandbild eines Teilbaus vom 26.11.
Aufruf als Werkzeug: rc 0 = alles da, 3 = PREFLIGHT ROT. In der Kette: gesamtkette.main() ruft pruefen() vor der ersten Stufe. Test: tools/test_kette_preflight.py.
Python: nur Standardbibliothek (python3 -I)."""
import os, re, sys, ast, json, shlex, subprocess, argparse

T = os.path.dirname(os.path.abspath(__file__)); ROOT_STD = os.path.dirname(T)
STUFEN_BAU = ("bauen", "kanten", "fototor", "fassaden", "fenster", "bauplan", "seiten")      # Stufen, in denen gesamtkette bauen_abnehmen.sh ruft (dachfoto/fassaden/fenster/bauplan/Wiederholung)
STUFEN_SAMMELN = ("anlegen", "commons", "video", "vorpruefen", "sammeln")                   # legen fotos_dir (Sammelordner) neu an
STUFEN_FOTOS = ("sfm", "tore", "kanten", "fototor", "fassaden", "fenster", "bauplan", "seiten")   # lesen Fotos ueber fotos_dir
STUFEN_STL = ("kanten", "fototor", "fassaden", "fenster", "bauplan", "seiten", "draehte", "html", "vergleich", "druck")   # lesen das STL


def _obj(root, ziel):
    try: return json.load(open(os.path.join(root, "modelle", ziel, "objekt.json"))), ""
    except FileNotFoundError: return None, "fehlt"
    except Exception as e: return None, f"unlesbar ({type(e).__name__}: {e})"[:160]


def generator_pfad(root, ziel, obj=None):
    """Generator-Datei (relativ zu root): erstes *.py-Argument von objekt.json 'generator', sonst modelle/<ziel>_gen.py."""
    for t in _woerter((obj or {}).get("generator") or ""):
        if t.endswith(".py"): return t
    return os.path.join("modelle", f"{ziel}_gen.py")


def _woerter(cmd):
    try: return shlex.split(cmd)
    except ValueError: return cmd.split()


def generator_fehlt(root, ziel, obj=None):
    """'' oder die Zeile 'FEHLER GENERATOR_FEHLT: ...' (einzige Stelle dieser Pruefung; gesamtkette ruft sie im Preflight und vor dem ersten Bau)."""
    if obj is None: obj = _obj(root, ziel)[0]
    g = generator_pfad(root, ziel, obj)
    if os.path.isfile(os.path.join(root, g)): return ""
    return (f"FEHLER GENERATOR_FEHLT: {g} fehlt unter {root} - kein Bau moeglich, alle Folgestufen wuerden ein frueheres STL messen; Abbruch "
            f"(Arbeitsbaum? Datei ist nicht versioniert - einhaengen oder --ab anlegen)")


def haupt_checkout(root):
    """Haupt-Checkout, wenn root ein git-Arbeitsbaum ist (.git ist eine Datei 'gitdir: <haupt>/.git/worktrees/<n>'), sonst None."""
    g = os.path.join(root, ".git")
    if not os.path.isfile(g): return None
    try: z = open(g).read().strip()
    except OSError: return None
    m = re.match(r"gitdir:\s*(.+?)/\.git/worktrees/[^/]+$", z)
    return m.group(1) if m and os.path.isdir(m.group(1)) and os.path.realpath(m.group(1)) != os.path.realpath(root) else None


def kette_werkzeuge(root, gk="tools/gesamtkette.py"):
    """tools/*.py|sh, die gesamtkette.py in ZEICHENKETTEN nennt (Aufrufe; Kommentare/Modul-Doku nicht) -> sortierte Namen (Basisnamen)."""
    q = open(os.path.join(root, gk), encoding="utf-8", errors="replace").read(); b = ast.parse(q)
    doku = {id(b.body[0].value)} if b.body and isinstance(b.body[0], ast.Expr) and isinstance(b.body[0].value, ast.Constant) else set()
    n = {os.path.basename(gk)}
    for k in ast.walk(b):
        if isinstance(k, ast.Constant) and isinstance(k.value, str) and id(k) not in doku:
            n.update(re.findall(r"tools/(\w+\.(?:py|sh))\b", k.value))
    return sorted(n)


def _syntax(pfade):
    """[(code, text)] fuer fehlende Dateien, Python-Syntaxfehler (compile in-memory) und bash -n."""
    f = []
    for p in pfade:
        if not os.path.isfile(p): f.append(("WERKZEUG_FEHLT", f"{p} fehlt (wird von der Kette aufgerufen)")); continue
        if p.endswith(".py"):
            try: compile(open(p, "rb").read(), p, "exec", dont_inherit=True)
            except SyntaxError as e: f.append(("SYNTAX", f"{p}:{e.lineno}: {e.msg}"))
            except (ValueError, OSError) as e: f.append(("SYNTAX", f"{p}: {type(e).__name__} {e}"[:200]))
        elif p.endswith(".sh"):
            r = subprocess.run(["bash", "-n", p], capture_output=True, text=True)
            if r.returncode: f.append(("SYNTAX", f"{p}: bash -n: {(r.stderr.strip().splitlines() or ['?'])[-1][:160]}"))
    return f


def _undefiniert(root, namen):
    """Neue undefinierte Namen (tools/test_undefinierte_namen.py) in den Werkzeugen <namen> -> ([(code, text)], hinweis)."""
    t = os.path.join(root, "tools", "test_undefinierte_namen.py")
    if not os.path.isfile(t): return [], "test_undefinierte_namen.py fehlt - nicht geprueft"
    try: r = subprocess.run(["python3", "-I", t], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired: return [], "undefinierte Namen: Zeitlimit - nicht geprueft"
    if "pyflakes fehlt" in r.stdout: return [], "pyflakes fehlt (~/.venvs/rcpark) - undefinierte Namen nicht geprueft"
    f = [("UNDEFINIERT", m.group(0).strip()) for m in re.finditer(r"FEHLER (\S+?\.py):(\d+) undefinierter Name '([^']+)'", r.stdout) if m.group(1) in namen]
    return f, ""


def teilbau_in_objekt(obj, daten=None, ziel=""):
    """TEILBAU_IN_OBJEKT (28.11.2026): Teilbau-Eintraege in der objekt.json eines VOLLEN Laufs -> Liste Fehlertexte (mit der Zeile, die zu entfernen ist).
    Ursache damals: Stand aus einer Arbeitskopie mit verknuepftem modelle/<ziel> eingefroren, Teilbau schrieb ueber die Verknuepfung in die echte objekt.json."""
    out = []; o = obj or {}; mo = f"modelle/{ziel}/objekt.json" if ziel else "objekt.json"
    if o.get("teilbau"): out.append(f"{mo} enthaelt den Teilbau-Marker \"teilbau\": {json.dumps(o['teilbau'], ensure_ascii=False)[:200]} - Schluessel entfernen")
    q = o.get("fassade_fein")
    if q:
        aussen = "rc-park_teilbau" in str(q).split(os.sep) or bool(daten and os.path.isabs(q) and not os.path.realpath(q).startswith(os.path.realpath(daten) + os.sep))
        if aussen: out.append(f"{mo} Zeile \"fassade_fein\": \"{q}\" zeigt ausserhalb des Datenordners {daten or '<daten>/' + ziel} (Teilbau-/Fremd-Wandbild) - Schluessel entfernen")
    return out


def pruefen(root, ziel, quelle=None, dran=(), platz=None, undefiniert=True, teilbau=False, daten=None):
    """-> (fehler [(code, text)], hinweise [text]). dran = Namen der Stufen dieses Laufs. platz = Funktion () -> '' | Fehlertext.
    teilbau = Lauf ist ein Teilbau (dort gehoeren 'teilbau'/'fassade_fein' in die Kopie); daten = Datenordner des Laufs (gesamtkette: D)."""
    F, H = [], []; dran = set(dran)
    obj, why = _obj(root, ziel)
    if obj is not None and not teilbau: F += [("TEILBAU_IN_OBJEKT", t_) for t_ in teilbau_in_objekt(obj, daten, ziel)]
    if obj is None and "anlegen" not in dran: F.append(("OBJEKT_FEHLT", f"modelle/{ziel}/objekt.json {why} - zuerst Stufe 'anlegen' (--ab anlegen)"))
    baut = bool(dran & set(STUFEN_BAU)); liest = bool(dran & set(STUFEN_STL))
    if obj is not None or "anlegen" not in dran:
        g = generator_pfad(root, ziel, obj); stl = (obj or {}).get("stl") or os.path.join("modelle", "stl", f"{ziel}_1-87.stl")
        if baut:
            z = generator_fehlt(root, ziel, obj)
            if z: F.append(("GENERATOR_FEHLT", z.split(": ", 1)[1]))
            for t in _woerter((obj or {}).get("generator") or "")[1:]:                 # Pfad-Argumente des Generatorbefehls (z. B. daten/kaufhaus_gk/fotos)
                if "=" in t or t.startswith("-") or t.endswith(".py") or not re.match(r"^(daten|modelle)/", t): continue
                if os.path.normpath(t) == os.path.normpath(stl): continue
                if not os.path.exists(os.path.join(root, t)): F.append(("EINGABE_FEHLT", f"{t} (Argument des Generators) fehlt unter {root}" + (" - tote Verknuepfung" if os.path.islink(os.path.join(root, t)) else "")))
            od = os.path.dirname(os.path.join(root, stl))
            if not os.path.isdir(od) or not os.access(od, os.W_OK): F.append(("EINGABE_FEHLT", f"Ausgabeordner des STL {os.path.relpath(od, root)} fehlt oder ist nicht beschreibbar"))
        elif liest and not os.path.isfile(os.path.join(root, stl)): F.append(("STL_FEHLT", f"{stl} fehlt - Stufen {', '.join(sorted(dran & set(STUFEN_STL)))} lesen es, kein Bau in diesem Lauf"))
    for n_ in [ziel] + ([quelle] if quelle and quelle != ziel else []):
        p = os.path.join(root, "daten", n_)
        if os.path.islink(p) and not os.path.exists(p): F.append(("EINGABE_FEHLT", f"daten/{n_} ist eine tote Verknuepfung (-> {os.readlink(p)})"))
    fd = (obj or {}).get("fotos_dir")
    if fd and not os.path.isabs(fd):
        p = os.path.join(root, fd)
        if os.path.islink(p) and not os.path.exists(p): F.append(("EINGABE_FEHLT", f"fotos_dir {fd} ist eine tote Verknuepfung (-> {os.readlink(p)})"))
        elif not os.path.exists(p):
            if dran & set(STUFEN_SAMMELN): H.append(f"fotos_dir {fd} fehlt - die Stufe sammeln legt den Sammelordner neu an (sonst Commons als Basis)")
            elif dran & set(STUFEN_FOTOS): F.append(("EINGABE_FEHLT", f"fotos_dir {fd} fehlt unter {root} - Stufen {', '.join(sorted(dran & set(STUFEN_FOTOS)))} lesen die Fotos daraus, kein Sammeln in diesem Lauf"))
    H_ = haupt_checkout(root)
    if H_:
        kand = [os.path.join("modelle", ziel, "objekt.json"), generator_pfad(root, ziel, obj), os.path.join("modelle", "stl"), os.path.join("daten", ziel)]
        if quelle and quelle != ziel: kand += [os.path.join("modelle", quelle, "objekt.json"), os.path.join("daten", quelle)]
        for k in kand:
            if os.path.lexists(os.path.join(H_, k)) and not os.path.lexists(os.path.join(root, k)):
                F.append(("ARBEITSBAUM_UNVOLLSTAENDIG", f"{k} fehlt im Arbeitsbaum {root}, liegt aber (unversioniert) im Haupt-Checkout - einhaengen: ln -s {os.path.join(H_, k)} {os.path.join(root, k)}"))
    try: w = kette_werkzeuge(root)
    except (OSError, SyntaxError) as e: F.append(("SYNTAX", f"tools/gesamtkette.py: {type(e).__name__} {e}"[:200])); w = []
    sys.path.insert(0, os.path.join(root, "tools"))
    try:
        import code_stand as CS
        py = [n_ for n_ in w if n_.endswith(".py") and os.path.isfile(os.path.join(root, "tools", n_))]
        gp = os.path.join(root, generator_pfad(root, ziel, obj)) if baut else None
        alle = set(CS.dateien(*py, wurzel=os.path.join(root, "tools"))) | ({os.path.abspath(p_) for p_ in CS.dateien(gp, wurzel=os.path.join(root, "tools"))} if gp and os.path.isfile(gp) else set())
    except Exception as e: H.append(f"Importsuche (code_stand) gescheitert: {type(e).__name__} {e}"[:160]); alle = set()
    alle |= {os.path.join(root, "tools", n_) for n_ in w}
    F += _syntax(sorted(alle))
    if undefiniert:
        f_, h_ = _undefiniert(root, {os.path.basename(p_) for p_ in alle}); F += f_
        if h_: H.append(h_)
    if platz:
        z = platz()
        if z: F.append(("PLATZ", z))
    return F, H


def zeilen(F, H, n_werkzeuge=None):
    out = [f"FEHLER {c}: {t}" for c, t in F] + [f"HINWEIS preflight: {h}" for h in H]
    out.append(f"PREFLIGHT {'ROT: ' + str(len(F)) + ' Befund(e) - Abbruch vor der ersten Stufe' if F else 'ok'}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("ziel"); ap.add_argument("quelle", nargs="?"); ap.add_argument("--root", default=ROOT_STD)
    ap.add_argument("--stufen", default="bauen,kanten,fototor,fassaden,fenster,bauplan,seiten,html,vergleich"); ap.add_argument("--ohne-undefiniert", action="store_true")
    a = ap.parse_args(argv)
    F, H = pruefen(a.root, a.ziel, a.quelle, dran=[s for s in a.stufen.split(",") if s], undefiniert=not a.ohne_undefiniert)
    for z in zeilen(F, H): print(z)
    return 3 if F else 0


if __name__ == "__main__": sys.exit(main())
