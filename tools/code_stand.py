#!/usr/bin/env python3
"""code_stand.py <werkzeug.py> [...] - CODE-STAND fuer Zwischenstaende: Fingerabdruck der beteiligten Werkzeuge (Inhalt, nicht Zeit) samt ihrer Hilfsmodule aus tools/.

WARUM (22.11.2026, Nulllauf kette-schwabentor-null-1122c): die Stufe 'sfm' uebernahm die Zwischenstaende von 02:39 (seiten_modelle.json 'teil_a_allein', sparse/0), obwohl seit
05:40 der Rueckfall Foto-GPS (tools/seiten_gps_vereinen.py) in main war - die Stand-Dateien kannten nur die EINGABEN (Groesse + Zeit), nicht den Code. Der Fix lief nie.
REGEL: teure Rechenschritte (Merkmale, Paare, Mapper je Teil, dichte Wolke je Teil) haengen nur an ihren Eingaben; BILLIGE Folgeschritte (Vereinen, Einsetzen, Tore) tragen
zusaetzlich code_stand(<ihre Werkzeuge>) in ihrer Stand-Datei und laufen neu, sobald sich dieser Code aendert.
code_stand(*werkzeuge) -> 12 Hex-Zeichen (sha1 ueber Name + Inhalt jeder Datei); dateien(*werkzeuge) -> die eingerechneten Dateien. Eingerechnet werden die genannten Dateien und
REKURSIV alle Module, die sie aus tools/ importieren (import x / from x import y, auch innerhalb von Funktionen; Fremdbibliotheken nicht). Fehlende Datei -> Name mit 'fehlt'.
GRENZE: Aufrufe per Unterprozess (subprocess, LAUF) sieht die Importsuche nicht - solche Werkzeuge muss der Aufrufer selbst nennen. Kommentaraenderungen zaehlen mit (lieber
einmal zu oft neu als den Fix nicht ausfuehren). Nur Standardbibliothek (laeuft in jeder Umgebung).
FEIN (25.11.2026, Teilbau-Schleife tools/bauteil_schleife.py): code_stand(..., fein=True) rechnet ein HILFSMODUL (nicht die genannten Werkzeuge selbst) nur mit dem Teil
ein, den seine Importeure nachweislich benutzen: Anweisungen auf Modulebene (ohne Doku-Zeichenketten) + alle Funktionen/Klassen, die von den benutzten Namen aus
erreichbar sind (Namen im Rumpf, rekursiv). GRUND: fassaden_kette nutzt aus der 2557-Zeilen-Datei bauteile.py nur Wand/_umriss_prisma/eckquader_aus_relief - jede
Bausteinaenderung machte den eingefrorenen Fassaden-Stand ungueltig. NIE AUFWEICHEN: die ganze Datei zaehlt (wie ohne fein), sobald die Nutzung nicht beweisbar ist -
Modulname anders als 'M.attr' benutzt (Weitergabe, getattr(M, ..), from M import *), benutzter Name im Modul nicht definiert, oder erreichbarer Code mit
globals()/eval/exec/sys.modules/getattr(<Modul>)/__import__. Importe des Hilfsmoduls zaehlen weiter ganz (rekursiv)."""
import os, sys, ast, hashlib

T = os.path.dirname(os.path.abspath(__file__))
_BAUM = {}


def _baum(pfad):
    """(Quelltext, Syntaxbaum) einer Datei, zwischengespeichert nach (Pfad, Groesse, Zeit); None bei Fehler."""
    try: st = os.stat(pfad)
    except OSError: return None
    k = (pfad, st.st_size, st.st_mtime_ns)
    if k not in _BAUM:
        try: q = open(pfad, encoding="utf-8", errors="replace").read(); _BAUM[k] = (q, ast.parse(q))
        except (OSError, SyntaxError, ValueError): _BAUM[k] = None
    return _BAUM[k]


def _importe(pfad, wurzel):
    """Namen der Module aus <wurzel>, die die Datei importiert (alle Ebenen des Syntaxbaums)."""
    b = _baum(os.path.abspath(pfad))
    if b is None: return []
    baum = b[1]
    n = set()
    for k in ast.walk(baum):
        if isinstance(k, ast.Import): n.update(a.name.split(".")[0] for a in k.names)
        elif isinstance(k, ast.ImportFrom) and k.module and not k.level: n.add(k.module.split(".")[0])
        elif (isinstance(k, ast.Call) and k.args and isinstance(k.args[0], ast.Constant) and isinstance(k.args[0].value, str)      # 23.11.2026: __import__("json_sicher") und
              and ((isinstance(k.func, ast.Name) and k.func.id == "__import__") or (isinstance(k.func, ast.Attribute) and k.func.attr == "import_module"))):   # importlib.import_module("x") zaehlten nicht mit
            n.add(k.args[0].value.split(".")[0])
    return sorted(m for m in n if os.path.isfile(os.path.join(wurzel, m + ".py")))


def dateien(*werkzeuge, wurzel=T):
    """Genannte Werkzeuge (Name in <wurzel> oder Pfad) + rekursiv ihre Hilfsmodule aus <wurzel> -> sortierte Liste absoluter Pfade."""
    offen = [w if os.path.isabs(w) else os.path.join(wurzel, w) for w in werkzeuge]; fertig = set()
    while offen:
        p = os.path.abspath(offen.pop())
        if p in fertig: continue
        fertig.add(p)
        if os.path.isfile(p): offen += [os.path.join(wurzel, m + ".py") for m in _importe(p, wurzel)]
    return sorted(fertig)


_DYNAMISCH = {"globals", "eval", "exec", "__import__", "vars"}


_NUTZ = {}


def _nutzung_alle(importeur):
    """{modul: set benutzter Namen | None (nicht beweisbar)} fuer alle per Name importierten Module einer Datei (ein Durchgang, zwischengespeichert)."""
    b = _baum(importeur)
    if b is None: return None
    if id(b) in _NUTZ: return _NUTZ[id(b)][1]
    baum = b[1]; out = {}; alias = {}; eltern = {}
    for k in ast.walk(baum):
        for c in ast.iter_child_nodes(k): eltern[c] = k
    def setz(m, n):
        if out.get(m, set()) is not None:
            if n is None: out[m] = None
            else: out.setdefault(m, set()).add(n)
    for k in ast.walk(baum):
        if isinstance(k, ast.Import):
            for a in k.names:
                if "." in a.name: out[a.name.split(".")[0]] = None                    # Paket-Untermodul: nicht vorgesehen
                else: alias.setdefault(a.asname or a.name, set()).add(a.name); out.setdefault(a.name, set())
        elif isinstance(k, ast.ImportFrom) and k.module and not k.level:
            m = k.module.split(".")[0]
            for a in k.names: setz(m, None if a.name == "*" or "." in k.module else a.name)
        elif (isinstance(k, ast.Call) and k.args and isinstance(k.args[0], ast.Constant) and isinstance(k.args[0].value, str)
              and ((isinstance(k.func, ast.Name) and k.func.id == "__import__") or (isinstance(k.func, ast.Attribute) and k.func.attr == "import_module"))):
            e = eltern.get(k); m = k.args[0].value.split(".")[0]
            setz(m, e.attr if isinstance(e, ast.Attribute) and e.value is k and "." not in k.args[0].value else None)   # sonst Modulobjekt weitergereicht
    for k in ast.walk(baum):
        if isinstance(k, ast.Name) and k.id in alias:
            e = eltern.get(k)
            for m in alias[k.id]: setz(m, e.attr if isinstance(e, ast.Attribute) and e.value is k else None)   # Modul als Wert (getattr(M, x), f(M), M = ...)
    _NUTZ[id(b)] = (b, out)
    return out


def nutzung(importeur, modul):
    """Namen, die <importeur> aus dem Hilfsmodul <modul> benutzt -> set; None = nicht beweisbar (ganze Datei zaehlen); leeres set = importiert es nicht."""
    a = _nutzung_alle(importeur)
    return None if a is None else a.get(modul, set())


_TEIL = {}


def _teil_stand(pfad, benutzt):
    """Fingerabdruck-Bytes des benutzten Teils eines Moduls; None = nicht beweisbar (ganze Datei)."""
    b = _baum(pfad)
    if b is None: return None
    k_ = (id(b), frozenset(benutzt))
    if k_ not in _TEIL: _TEIL[k_] = (b, _teil_stand_roh(b, benutzt))
    return _TEIL[k_][1]                                                               # (Bytes, Umfang) oder None


def _teil_stand_roh(b, benutzt):
    q, baum = b; zeilen = q.splitlines(keepends=True)
    defs = {k.name: k for k in baum.body if isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    oben = [k for k in baum.body if k.__class__ not in (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            and not (isinstance(k, ast.Expr) and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str))]
    def_oben = set()                                                                  # auf Modulebene (ausserhalb def/class) gebundene Namen
    for k in oben:
        for x in ast.walk(k):
            if isinstance(x, ast.Name) and isinstance(x.ctx, (ast.Store, ast.Del)): def_oben.add(x.id)
            elif isinstance(x, ast.alias): def_oben.add((x.asname or x.name).split(".")[0])
            elif isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): def_oben.add(x.name)
    if any(n not in defs and n not in def_oben for n in benutzt): return None
    def namen_in(k):
        out = set()
        for x in ast.walk(k):
            if isinstance(x, ast.Name): out.add(x.id)
            elif isinstance(x, ast.Attribute):
                out.add(x.attr)
                if x.attr == "modules" or (isinstance(x.value, ast.Name) and x.value.id == "sys" and x.attr == "modules"): out.add("__sys_modules__")
        return out
    offen = set(benutzt)
    for k in oben: offen |= namen_in(k)
    erreicht = set(); gesehen = set()
    while offen:
        n = offen.pop()
        if n in gesehen: continue
        gesehen.add(n)
        if n in defs: erreicht.add(n); offen |= namen_in(defs[n]) - gesehen
    if gesehen & (_DYNAMISCH | {"__sys_modules__"}): return None
    stueck = lambda k: "".join(zeilen[min([k.lineno] + [d.lineno for d in getattr(k, "decorator_list", [])]) - 1:k.end_lineno])
    h = hashlib.sha1(b"fein\0")
    for k in oben: h.update(stueck(k).encode() + b"\0")
    for n in sorted(erreicht): h.update(n.encode() + b"\0" + stueck(defs[n]).encode() + b"\0")
    return h.digest(), f"{len(erreicht)}/{len(defs)} Funktionen/Klassen"


def code_stand(*werkzeuge, wurzel=T, fein=False, aufschluss=None):
    """Fingerabdruck (12 Hex-Zeichen) der Werkzeuge samt Hilfsmodulen; aendert sich, sobald sich eine dieser Dateien inhaltlich aendert.
    fein=True: Hilfsmodule nur mit dem nachweislich benutzten Teil (siehe Kopf FEIN); aufschluss (dict) bekommt je Datei 'ganz' oder 'fein: <n> Namen'."""
    h = hashlib.sha1(); alle = dateien(*werkzeuge, wurzel=wurzel)
    genannt = {os.path.abspath(w if os.path.isabs(w) else os.path.join(wurzel, w)) for w in werkzeuge}
    for p in alle:
        h.update(os.path.basename(p).encode() + b"\0"); teil = None
        if fein and p not in genannt and p.endswith(".py"):
            m = os.path.basename(p)[:-3]; benutzt = set()
            for i in alle:
                if i == p or not i.endswith(".py"): continue
                n = nutzung(i, m)
                if n is None: benutzt = None; break
                benutzt |= n
            if benutzt is not None: teil = _teil_stand(p, benutzt)
            if aufschluss is not None: aufschluss[os.path.basename(p)] = f"fein: {len(benutzt)} Namen benutzt, {teil[1]}" if teil is not None else "ganz"
        if teil is not None: h.update(teil[0]); continue
        try: h.update(hashlib.sha1(open(p, "rb").read()).digest())
        except OSError: h.update(b"fehlt")
    return h.hexdigest()[:12]


if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    fein = "--fein" in sys.argv; w = [x for x in sys.argv[1:] if x != "--fein"]; A = {}
    for p in dateien(*w): print(" ", os.path.relpath(p, T))
    print("CODE-STAND", code_stand(*w, fein=fein, aufschluss=A) + (" (fein)" if fein else ""))
    for n, v in sorted(A.items()): print(f"    {n}: {v}")
