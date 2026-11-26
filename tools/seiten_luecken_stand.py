#!/usr/bin/env python3
"""seiten_luecken_stand.py - STAND der Kettenstufe seiten_luecken (--download --holen) samt Gewinn-Probe (seiten_wiederholung): UEBERSPRINGEN, wenn die Eingaben
gegenueber dem letzten Lauf unveraendert sind UND der letzte Lauf 'kein messbarer Gewinn' ergab - dann gilt dessen Ergebnis (audit/seiten_luecken.json) weiter.
Verwandt/Vorlaeufer: tools/code_stand.py (Code-Stand), seiten_luecken.py 'versucht_<schluessel>'/'kandidaten_versucht' (Marke INNERHALB des Nachholens - griff in
1122zb..zf nicht: Kandidatenbestand/Skripttext aendern sich mit jedem Code-Stand), seiten_wiederholung.py (Gewinn-Tor), gesamtkette fotosatz.json (Fotosatz-Hash der SfM).

WARUM (Analyse 25.11.2026): seiten_luecken kostete in 1122zb/zd/ze/zf zusammen 280 min, immer rc 3, 0-1 neue Kamera, "kein messbarer Gewinn (< 0.05)" - jedesmal
dieselbe Fotoliste, dasselbe SfM-Buendel. Der Lauf rechnete die bekannte Antwort neu.
EINGABEN (je ein Teil-Hash, der Log nennt, welcher sich aenderte):
  fotos    Namen + Groessen der Bilder in fotos_dir (Kandidatenbestand)
  buendel  Inhalt aller *.bin des SfM-Ordners (--sparse: Kameras, Bilder, Punkte)
  waende   Wandgeometrie aus fassaden.json (id, n, d, o, u, z; mm)
  objekt   objekt.json-Felder, die seiten_luecken liest (Lage, Name/Ort fuer die Netzsuche, fotos_dir)
  code     CODE-STAND (tools/code_stand.py) von seiten_luecken.py + NACHHOL_WERKZEUGE + Gewinn-Probe (seiten_wiederholung, fassade_ortho, kameras_nachtragen_tor)
FRISCHE: die Downloads von seiten_luecken gelten RCPARK_DOWNLOAD_FRISCH_H Stunden (Standard wie dort: 24; 0 = immer laden) - aelter als das, kann das Netz neue Bilder
  haben -> neu rechnen. SEITEN_NEU=1 (wie in seiten_luecken) erzwingt den Lauf.
Datei: <daten>/seiten_luecken_stand.json {schluessel, teile, schluessel_nach, zeit, t, rc, kein_gewinn, bericht}. Test: tools/test_seiten_luecken_stand.py.
Python: nur Standardbibliothek."""
import os, re, ast, sys, json, glob, time, hashlib

T = os.path.dirname(os.path.abspath(__file__))
OBJEKT_FELDER = ("rahmen", "rahmen_wand", "koordinate_utm", "name", "ort", "seiten_konvention", "fotos_dir", "bildquellen", "lod2")
GEWINN_WERKZEUGE = ("seiten_wiederholung.py", "fassade_ortho.py", "kameras_nachtragen_tor.py")


def _h(x): return hashlib.sha1(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:12]


def _datei_sha(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def nachhol_werkzeuge(wurzel=T):
    """NACHHOL_WERKZEUGE aus seiten_luecken.py (Syntaxbaum, ohne Import - cv2/numpy nicht noetig)."""
    try:
        for k in ast.parse(open(os.path.join(wurzel, "seiten_luecken.py")).read()).body:
            if isinstance(k, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "NACHHOL_WERKZEUGE" for t in k.targets): return tuple(ast.literal_eval(k.value))
    except (OSError, SyntaxError, ValueError): pass
    return ("seiten_luecken.py",)


def eingaben(objekt_json, fassaden_dir, sparse, root=None, wurzel=T):
    """-> dict(schluessel, teile{fotos, buendel, waende, objekt, code})."""
    root = root or os.path.dirname(wurzel)
    try: obj = json.load(open(objekt_json))
    except Exception: obj = {}
    fd = obj.get("fotos_dir") or ""; fd = fd if os.path.isabs(fd) else os.path.join(root, fd)
    fotos = sorted((os.path.basename(f), os.path.getsize(f)) for f in glob.glob(os.path.join(fd, "*")) if f.lower().endswith((".jpg", ".jpeg", ".png")) and os.path.exists(f))
    buendel = sorted((os.path.basename(p), _datei_sha(p)) for p in glob.glob(os.path.join(sparse or "", "*.bin")))
    try: W = [[f_.get("id"), [round(float(v), 3) for k in ("n", "d", "o", "u", "z") for v in (f_.get(k) or [])]] for f_ in json.load(open(os.path.join(fassaden_dir, "fassaden.json")))["fassaden"]]
    except Exception: W = None
    sys.path.insert(0, wurzel); import code_stand as CS
    teile = dict(fotos=_h(fotos), buendel=_h(buendel), waende=_h(W), objekt=_h({k: obj.get(k) for k in OBJEKT_FELDER}),
                 code=CS.code_stand(*(tuple(nachhol_werkzeuge(wurzel)) + GEWINN_WERKZEUGE), wurzel=wurzel))
    if not fotos: teile["fotos"] = "leer"
    if not buendel: teile["buendel"] = "leer"
    return dict(schluessel=_h(teile), teile=teile)


def frisch_h():
    """Frische der Downloads in Stunden - dieselbe Umgebungsvariable und derselbe Standard wie seiten_luecken.download_zeile (FH=${RCPARK_DOWNLOAD_FRISCH_H:-24})."""
    try: return float(os.environ.get("RCPARK_DOWNLOAD_FRISCH_H", "24"))
    except ValueError: return 0.0


def entscheiden(stand_pfad, E, jetzt=None):
    """-> (ueberspringen: bool, grund: str, bericht: dict|None)."""
    jetzt = time.time() if jetzt is None else jetzt
    if os.environ.get("SEITEN_NEU") == "1": return False, "SEITEN_NEU=1 erzwingt den Lauf", None
    try: S = json.load(open(stand_pfad))
    except FileNotFoundError: return False, "kein Stand eines frueheren Laufs", None
    except Exception as e: return False, f"Stand unlesbar ({type(e).__name__})", None
    if not S.get("kein_gewinn"): return False, f"letzter Lauf ({S.get('zeit')}) ohne Urteil 'kein messbarer Gewinn' - neu", None
    if not isinstance(S.get("bericht"), dict): return False, "letzter Lauf ohne gesicherten Bericht", None
    if "leer" in (E["teile"].get("fotos"), E["teile"].get("buendel")): return False, "Fotos oder SfM-Buendel leer - kein Vergleich", None
    if E["schluessel"] not in (S.get("schluessel"), S.get("schluessel_nach")):
        diff = [k for k, v in E["teile"].items() if (S.get("teile") or {}).get(k) != v and (S.get("teile_nach") or {}).get(k) != v]
        return False, f"Eingaben geaendert ({', '.join(diff) or '?'}) seit {S.get('zeit')} - neu", None
    fh = frisch_h(); alter_h = (jetzt - float(S.get("t") or 0)) / 3600
    if fh <= 0 or alter_h >= fh: return False, f"letzter Lauf {alter_h:.1f} h alt >= Download-Frische {fh:g} h (RCPARK_DOWNLOAD_FRISCH_H) - Netzquellen neu befragen", None
    return True, (f"uebersprungen: Eingaben unveraendert (Fotos, Buendel, Waende, Objekt, Code-Stand {E['teile']['code']}) seit {S.get('zeit')} ({alter_h:.1f} h), "
                  f"damals rc {S.get('rc')} 'kein messbarer Gewinn' - Ergebnis des Vorlaufs weiterverwendet (neu erzwingen: SEITEN_NEU=1)"), S["bericht"]


def merken(stand_pfad, E_vor, E_nach, rc, bericht, kein_gewinn):
    """Stand nach einem echten Lauf schreiben (kein_gewinn=False: Stand gilt nicht als ueberspringbar)."""
    S = dict(schluessel=E_vor["schluessel"], teile=E_vor["teile"], schluessel_nach=(E_nach or E_vor)["schluessel"], teile_nach=(E_nach or E_vor)["teile"],
             zeit=time.strftime("%Y-%m-%d %H:%M:%S"), t=time.time(), rc=rc, kein_gewinn=bool(kein_gewinn), bericht=bericht)
    try: sys.path.insert(0, T); __import__("json_sicher").schreiben(stand_pfad, S)
    except Exception: json.dump(S, open(stand_pfad, "w"), indent=1)
    return S


if __name__ == "__main__": print(__doc__); sys.exit(0)
