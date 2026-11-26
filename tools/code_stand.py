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
globals()/eval/exec/sys.modules/getattr(<Modul>)/__import__. Importe des Hilfsmoduls zaehlen weiter ganz (rekursiv).
ERREICHBARKEIT (26.11.2026, ersetzt die FEIN-Regel oben fuer code_stand(fein=True); nutzung/_teil_stand_roh bleiben fuer tools/bau_wirkung.py): Anlass Teilbau
'stand_20261126_013724' VERALTET (fassaden_kette ce2399 -> c0f097, Gruppe fassaden nicht teilbar): gezaehlt wurden ganze genannte Werkzeuge, jeder
__main__-Block eines Hilfsmoduls (zog ueber main() alle Funktionen herein: nischen_fenster 31/31, relief_einsatz 8/8) und Hilfsmodule, die fassaden_kette nur
in Bau-Funktionen (anbauen, freiraeume - laufen im Generator, nicht in der Stufe) importiert. Jede Aenderung an Tuer/Fenster/Relief brauchte einen vollen Lauf.
JETZT zaehlt der Code, den die Werkzeuge ALS PROGRAMM nachweislich ausfuehren koennen (erreichbar()): Einstieg = Modulebene + __main__-Block des genannten
Werkzeugs; von dort jede def/class, deren Name in erreichtem Code steht (rekursiv, ueber Modulgrenzen: M.attr, from M import x, __import__("M").x);
importiertes Hilfsmodul = Modulebene OHNE __main__-Block; per Unterprozess gestartetes Werkzeug (Zeichenkette 'x.py'/'tools/x.py' in erreichtem Code,
z. B. lauf([.., "relief_einsatz.py", ..])) = Einstieg MIT __main__ (frueher gar nicht gesehen - Schutz STAERKER). Modulebene: Aufrufe, if/try, Importe aus
tools/ und reine Nebenwirkungs-Importe zaehlen immer; reine Zuweisungen (ohne Aufruf) und Fremd-Importe je Name nur, wenn erreichter Code den Namen nennt.
Gezaehlt wird der Quelltext ohne Kommentare/Leerzeilen/Doku-Zeichenketten von def/class (tokenize; Doku zaehlt doch, wenn die Datei .__doc__ liest).
GANZ (wie bisher, nie aufweichen): Modul als Wert (getattr(M, ..), f(M), h = M), from M import *, Untermodul, benutzter Name im Modul nicht definiert,
erreichter Code mit globals()/eval/exec/vars()/sys.modules/__import__(berechnet). GRENZE: Programmnamen aus f-Strings/berechneten Pfaden sieht die Suche
nicht (wie bisher); .sh-Werkzeuge zaehlen als ganze Datei ohne Folgesuche. teile()/stand_und_teile() -> je Datei ein Fingerabdruck (Begruendung 'welche
Datei hat den Stand geaendert', teile_unterschied). Jeder bis 26.11. eingefrorene feine Stand ist damit ungueltig (neues Format 'fein2')."""
import os, re, io, sys, ast, hashlib, tokenize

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


def _ist_main_block(k):
    """True fuer `if __name__ == "__main__":` (auch umgekehrt geschrieben) auf Modulebene."""
    if not (isinstance(k, ast.If) and isinstance(k.test, ast.Compare) and len(k.test.ops) == 1 and isinstance(k.test.ops[0], ast.Eq)): return False
    a, b = k.test.left, k.test.comparators[0]
    ist = lambda x, y: isinstance(x, ast.Name) and x.id == "__name__" and isinstance(y, ast.Constant) and y.value == "__main__"
    return ist(a, b) or ist(b, a)


_INFO = {}
_PROGRAMM = re.compile(r"(?:.*/)?(\w+)\.py")


def _norm(zeilen, von, bis, doks=()):
    """Quelltext der Zeilen von..bis (1-basiert) als Zeichenfolge OHNE Kommentare, Leerzeilen, Zeilenumbrueche in Klammern und Doku-Zeichenketten (doks =
    {(zeile, spalte)}); Einrueckung bleibt als Marke. Verhalten aendert sich nur mit dem, was hier steht."""
    src = "".join(zeilen[von - 1:bis]); out = []
    try:
        for t in tokenize.generate_tokens(io.StringIO(src).readline):
            if t.type in (tokenize.COMMENT, tokenize.NL, tokenize.ENDMARKER): continue
            if t.type == tokenize.STRING and (t.start[0] + von - 1, t.start[1]) in doks: out.append("<doku>"); continue
            out.append({tokenize.NEWLINE: "\n", tokenize.INDENT: "<I>", tokenize.DEDENT: "<D>"}.get(t.type, t.string))
    except (tokenize.TokenError, IndentationError, SyntaxError): return src
    return " ".join(out)


def _ist_doku(k):
    return isinstance(k, ast.Expr) and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str)


def _verweise(knoten, alias, wurzel):
    """(lokale Namen, Modulverweise {(modul, name | '<oben>' | '<einstieg>' | None=ganz)}, Grund fuer 'dynamisch' oder None) der Syntaxknoten einer Einheit."""
    namen = set(); mv = set(); dyn = None; eltern = {}; doks = set(); da = lambda m: os.path.isfile(os.path.join(wurzel, m + ".py"))
    for k0 in knoten:
        for k in ast.walk(k0):
            for c in ast.iter_child_nodes(k): eltern[c] = k
            if isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and k.body and _ist_doku(k.body[0]): doks.add(id(k.body[0].value))
    imp_call = lambda k: isinstance(k, ast.Call) and ((isinstance(k.func, ast.Name) and k.func.id == "__import__") or (isinstance(k.func, ast.Attribute) and k.func.attr == "import_module"))
    for k0 in knoten:
        for k in ast.walk(k0):
            if isinstance(k, ast.Name):
                namen.add(k.id); e = eltern.get(k)
                if k.id in ("globals", "eval", "exec") or (k.id == "vars" and isinstance(e, ast.Call) and e.func is k and not e.args): dyn = dyn or f"{k.id}()"
                if k.id == "__import__" and not (isinstance(e, ast.Call) and e.func is k): dyn = dyn or "__import__ als Wert"
                if k.id in alias:
                    attr = e.attr if isinstance(e, ast.Attribute) and e.value is k else None   # Modul als Wert (getattr(M, x), f(M), h = M) -> None = ganz
                    for m in alias[k.id]: mv |= {(m, "<oben>"), (m, attr)}
            elif isinstance(k, ast.Attribute):
                namen.add(k.attr)
                if k.attr == "modules": dyn = dyn or "sys.modules"
            elif isinstance(k, ast.Import):
                for a in k.names:
                    m = a.name.split(".")[0]
                    if da(m): mv |= {(m, "<oben>")} | ({(m, None)} if "." in a.name else set())
            elif isinstance(k, ast.ImportFrom) and k.module and not k.level:
                m = k.module.split(".")[0]
                if da(m):
                    mv.add((m, "<oben>"))
                    for a in k.names: mv.add((m, None if a.name == "*" or "." in k.module else a.name))
            elif imp_call(k):
                if k.args and isinstance(k.args[0], ast.Constant) and isinstance(k.args[0].value, str):
                    m = k.args[0].value.split(".")[0]; e = eltern.get(k)
                    if da(m): mv |= {(m, "<oben>"), (m, e.attr if isinstance(e, ast.Attribute) and e.value is k and "." not in k.args[0].value else None)}
                else: dyn = dyn or "Import mit berechnetem Namen"
            elif isinstance(k, ast.Constant) and isinstance(k.value, str) and id(k) not in doks:
                s = _PROGRAMM.fullmatch(k.value.strip())                                 # Unterprozess/LAUF: 'tools/x.py' oder 'x.py' -> x laeuft als PROGRAMM (mit __main__)
                if s and da(s.group(1)): mv.add((s.group(1), "<einstieg>"))
    return namen, mv, dyn


def _info(pfad, wurzel):
    """Gliederung einer Datei (zwischengespeichert): Einheit '<oben>' = Modulebene ohne Doku/def/class/__main__-Block (dazu, nur fuer die Verweise, was beim
    Import auch fuer nie aufgerufene def/class laeuft: Dekoratoren, Vorgabewerte, Basisklassen, Klassenrumpf), '<main>' = der __main__-Block, je def/class eine
    Einheit (Quelltext samt Dekoratoren) -> dict(einheiten={name: (quelltext, verweise)}, defs, def_oben, def_main, ganz)."""
    b = _baum(pfad)
    if b is None: return None
    k_ = (id(b), wurzel)
    if k_ in _INFO: return _INFO[k_][1]
    q, baum = b; zeilen = q.splitlines(keepends=True)
    doku_attr = any(isinstance(x, ast.Attribute) and x.attr == "__doc__" for x in ast.walk(baum))     # f.__doc__ gelesen -> Doku-Zeichenketten zaehlen mit
    doks = set() if doku_attr else {(k.body[0].value.lineno, k.body[0].value.col_offset) for k in ast.walk(baum)
                                    if isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and k.body and _ist_doku(k.body[0])}
    stueck = lambda k: _norm(zeilen, min([k.lineno] + [d.lineno for d in getattr(k, "decorator_list", [])]), k.end_lineno, doks)
    defs = {k.name: k for k in baum.body if isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    oben = [k for k in baum.body if k.__class__ not in (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef) and not _ist_doku(k) and not _ist_main_block(k)]
    main = [k for k in baum.body if _ist_main_block(k)]
    alias = {}                                                                        # lokaler Name -> Modul aus <wurzel> (import M / import M as A, dateiweit)
    for k in ast.walk(baum):
        if isinstance(k, ast.Import):
            for a in k.names:
                if "." not in a.name and os.path.isfile(os.path.join(wurzel, a.name + ".py")): alias.setdefault(a.asname or a.name, set()).add(a.name)
    def gebunden(ks):
        out = set()
        for k in ks:
            for x in ast.walk(k):
                if isinstance(x, ast.Name) and isinstance(x.ctx, (ast.Store, ast.Del)): out.add(x.id)
                elif isinstance(x, ast.alias): out.add((x.asname or x.name).split(".")[0])
                elif isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): out.add(x.name)
        return out
    import_zeit = []
    for d in defs.values():
        import_zeit += list(d.decorator_list)
        if isinstance(d, ast.ClassDef): import_zeit += list(d.bases) + [x.value for x in d.keywords] + [s for s in d.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        else: import_zeit += [x for x in d.args.defaults + d.args.kw_defaults if x is not None]
    # BEDINGTE Modulebene: reine Zuweisungen (Konstante, Name, Attribut, Behaelter, Rechnung daraus - kein Aufruf) und Importe von Fremdbibliotheken, deren
    # Namen in der Datei benutzt werden, zaehlen nur, wenn erreichter Code einen ihrer Namen nennt. Alles andere (Aufrufe, if/try, Importe aus <wurzel>,
    # Importe nur fuer die Nebenwirkung) laeuft beim Import und zaehlt immer.
    benannt = {x.id for x in ast.walk(baum) if isinstance(x, ast.Name)} | {x.attr for x in ast.walk(baum) if isinstance(x, ast.Attribute)}
    rein = lambda v: v is None or all(isinstance(x, (ast.Constant, ast.Name, ast.Attribute, ast.Tuple, ast.List, ast.Set, ast.Dict, ast.UnaryOp, ast.BinOp, ast.BoolOp,
                                                     ast.Compare, ast.Load, ast.Store, ast.operator, ast.unaryop, ast.boolop, ast.cmpop, ast.keyword)) for x in ast.walk(v))
    ziele_ok = lambda ts: all(isinstance(t, ast.Name) or (isinstance(t, (ast.Tuple, ast.List)) and all(isinstance(e, ast.Name) for e in t.elts)) for t in ts)
    def bedingt(k):
        if isinstance(k, ast.Assign): return ziele_ok(k.targets) and rein(k.value)
        if isinstance(k, ast.AnnAssign): return ziele_ok([k.target]) and rein(k.value) and rein(k.annotation)
        return False
    fremd = lambda k: isinstance(k, (ast.Import, ast.ImportFrom)) and not getattr(k, "level", 0) and not any(
        os.path.isfile(os.path.join(wurzel, m.split(".")[0] + ".py")) for m in ([a.name for a in k.names] if isinstance(k, ast.Import) else [k.module or ""]))
    immer = []; bed = {}; bind = {}; texte = {}
    for k in oben:
        if fremd(k):                                                                  # je Name ein Import: 'import sys, os, json' -> drei Einheiten
            for a in k.names:
                n = (a.asname or a.name).split(".")[0]
                t = (f"import {a.name}" if isinstance(k, ast.Import) else f"from {k.module} import {a.name}") + (f" as {a.asname}" if a.asname else "")
                if a.name == "*" or n not in benannt: texte.setdefault("<oben>", []).append(t); continue      # Import nur fuer die Nebenwirkung: immer
                e = "<s:" + n + ">"; texte.setdefault(e, []).append(t); bind.setdefault(n, set()).add(e); bed.setdefault(e, [])
            continue
        if not bedingt(k): immer.append(k); continue
        n_ = sorted(gebunden([k])); e = "<s:" + ",".join(n_) + ">"; bed.setdefault(e, []).append(k)
        for n in n_: bind.setdefault(n, set()).add(e)
    zus = lambda e, ks: "".join(t + "\0" for t in texte.get(e, [])) + "".join(stueck(k) + "\0" for k in ks)
    E = {"<oben>": (zus("<oben>", immer), _verweise(immer + import_zeit, alias, wurzel)),
         "<main>": (zus("<main>", main), _verweise(main, alias, wurzel))}
    for e, ks in bed.items(): E[e] = (zus(e, ks), _verweise(ks, alias, wurzel))
    for n, d in defs.items(): E[n] = (stueck(d), _verweise([d], alias, wurzel))
    I = dict(einheiten=E, defs=set(defs), bind=bind, def_oben=gebunden(oben), def_main=gebunden(main), ganz=hashlib.sha1(q.encode("utf-8", "surrogateescape")).digest())
    _INFO[k_] = (b, I)
    return I


def erreichbar(*werkzeuge, wurzel=T):
    """ERREICHBARKEIT (26.11.2026, siehe Kopf): was die genannten Werkzeuge beim Lauf ALS PROGRAMM nachweislich ausfuehren koennen -> {pfad: dict(art, einheiten, grund)}.
    art 'fein' = nur die erreichten Einheiten zaehlen; 'ganz' = ganze Datei (Nutzung nicht beweisbar, grund); 'datei' = kein Python (.sh) oder fehlt."""
    zust = {}; offen = []
    def setz(p, was, grund=None):
        z = zust.setdefault(p, dict(art=None, einheiten=set(), grund=None))
        if z["art"] in ("ganz", "datei"): return
        if was == "<ganz>": z.update(art="ganz", grund=grund); offen.append((p, None)); return
        if was not in z["einheiten"]: z["einheiten"].add(was); offen.append((p, was))
    for w in werkzeuge:
        p = os.path.abspath(w if os.path.isabs(w) else os.path.join(wurzel, w))
        if p.endswith(".py") and _info(p, wurzel) is not None: setz(p, "<oben>"); setz(p, "<main>")
        elif p.endswith(".py") and os.path.exists(p): zust[p] = dict(art="ganz", einheiten=set(), grund="Syntaxfehler/unlesbar")
        else: zust[p] = dict(art="datei", einheiten=set(), grund="kein Python" if os.path.exists(p) else "fehlt")
    while offen:
        p, e = offen.pop(); I = _info(p, wurzel)
        if I is None: zust[p].update(art="ganz", grund="Syntaxfehler/unlesbar"); continue
        for e_ in (list(I["einheiten"]) if e is None else [e]):
            namen, mv, dyn = I["einheiten"][e_][1]
            if dyn: setz(p, "<ganz>", f"{dyn} in {e_}")
            for n in namen & I["defs"]: setz(p, n)
            for n in namen & set(I["bind"]):
                for e2 in I["bind"][n]: setz(p, e2)
            for m, x in mv:
                pm = os.path.abspath(os.path.join(wurzel, m + ".py")); Im = _info(pm, wurzel)
                if Im is None: zust.setdefault(pm, dict(art="ganz", einheiten=set(), grund="Syntaxfehler/unlesbar")); continue
                if x == "<einstieg>": setz(pm, "<oben>"); setz(pm, "<main>")
                elif x == "<oben>": setz(pm, "<oben>")
                elif x is None: setz(pm, "<ganz>", f"Modul als Wert / from * / Untermodul in {os.path.basename(p)}:{e_}")
                elif x in Im["defs"]: setz(pm, x)
                elif x in Im["def_oben"]:
                    setz(pm, "<oben>")
                    for e2 in Im["bind"].get(x, ()): setz(pm, e2)
                elif x in Im["def_main"]: setz(pm, "<oben>"); setz(pm, "<main>")
                else: setz(pm, "<ganz>", f"Name {x} in {m}.py nicht definiert (benutzt in {os.path.basename(p)}:{e_})")
    for z in zust.values():
        if z["art"] is None: z["art"] = "fein"
    return zust


def _teil_hash(p, z, wurzel):
    if z["art"] == "datei":
        try: return hashlib.sha1(open(p, "rb").read()).digest()
        except OSError: return b"fehlt"
    I = _info(p, wurzel)
    if I is None:
        try: return hashlib.sha1(open(p, "rb").read()).digest()
        except OSError: return b"fehlt"
    if z["art"] == "ganz": return I["ganz"]
    h = hashlib.sha1(b"fein2\0")
    for e in sorted(z["einheiten"]): h.update(e.encode() + b"\0" + I["einheiten"][e][0].encode("utf-8", "surrogateescape") + b"\0")
    return h.digest()


def teile(*werkzeuge, wurzel=T):
    """{datei: 12 Hex} je erreichter Datei (Fingerabdruck ihres erreichten Teils, wie code_stand fein) - Begruendung 'welche Datei hat den Stand geaendert'."""
    return stand_und_teile(*werkzeuge, wurzel=wurzel)[1]


def stand_und_teile(*werkzeuge, wurzel=T):
    """(code_stand(..., fein=True), teile(...)) in einem Durchgang."""
    h = hashlib.sha1(); t = {}
    for p, z in sorted(erreichbar(*werkzeuge, wurzel=wurzel).items()):
        d = _teil_hash(p, z, wurzel); h.update(os.path.basename(p).encode() + b"\0" + d); t[os.path.basename(p)] = d.hex()[:12]
    return h.hexdigest()[:12], t


def teile_unterschied(alt, neu):
    """Liste der Dateien, deren erreichter Teil sich zwischen zwei teile()-Ergebnissen unterscheidet ('x.py' geaendert, '+x.py' neu erreicht, '-x.py' nicht mehr)."""
    return ([n for n in sorted(set(alt) & set(neu)) if alt[n] != neu[n]] + ["+" + n for n in sorted(set(neu) - set(alt))] + ["-" + n for n in sorted(set(alt) - set(neu))])


def code_stand(*werkzeuge, wurzel=T, fein=False, aufschluss=None):
    """Fingerabdruck (12 Hex-Zeichen) der Werkzeuge samt Hilfsmodulen; aendert sich, sobald sich eine dieser Dateien inhaltlich aendert.
    fein=True: nur der beim Lauf als Programm erreichbare Code (Kopf FEIN); aufschluss (dict) bekommt je Datei 'fein: n/m Funktionen/Klassen' oder 'ganz (<grund>)'."""
    h = hashlib.sha1()
    if fein:
        for p, z in sorted(erreichbar(*werkzeuge, wurzel=wurzel).items()):
            h.update(os.path.basename(p).encode() + b"\0" + _teil_hash(p, z, wurzel))
            if aufschluss is not None:
                I = _info(p, wurzel) if z["art"] == "fein" else None
                aufschluss[os.path.basename(p)] = (f"fein: {len(z['einheiten'] & I['defs'])}/{len(I['defs'])} Funktionen/Klassen" + (", mit __main__" if "<main>" in z["einheiten"] else "")
                                                   if I else f"{z['art']} ({z['grund']})")
        return h.hexdigest()[:12]
    for p in dateien(*werkzeuge, wurzel=wurzel):
        h.update(os.path.basename(p).encode() + b"\0")
        try: h.update(hashlib.sha1(open(p, "rb").read()).digest())
        except OSError: h.update(b"fehlt")
    return h.hexdigest()[:12]


if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    fein = "--fein" in sys.argv; w = [x for x in sys.argv[1:] if x != "--fein"]; A = {}
    if not fein:
        for p in dateien(*w): print(" ", os.path.relpath(p, T))
    print("CODE-STAND", code_stand(*w, fein=fein, aufschluss=A) + (" (fein)" if fein else ""))
    for n, v in sorted(A.items()): print(f"    {n}: {v}")
