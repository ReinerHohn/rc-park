#!/usr/bin/env python3
"""stand_huelle.py - GESCHLOSSENER STAND: ein eingefrorener Stand (tools/bauteil_schleife.py einfrieren) darf nicht still an Dateien AUSSERHALB des Standes haengen (29.11.2026).
Verwandt/Vorlaeufer: tools/bauteil_schleife.py (einfrieren/lauf/pruefen/schliessen rufen dies auf; verknuepft_im_stand() = Vorlaeufer nur fuer Verknuepfungen unter
repo/modelle), tools/code_stand.py (Code-Stand des Standes), tools/kette_preflight.py:teilbau_in_objekt (Gegenrichtung: Teilbau-Pfade in der echten objekt.json).
Synonyme: eingefroren ist nicht eingefroren, Live-Daten, Aussenverweis, absoluter Pfad, Stand haengt am Datenordner, Reproduzierbarkeit, Pod fehlt Datei.

ANLASS: stand_20261129_032940 (schwabentor-1122): daten/ebenen/ebenen.json verwies mit ABSOLUTEN Pfaden auf /media/oem/scan/rc-park_daten/<ziel>/ebenen/<id>/sweep.npz
(Live-Ordner) statt auf die Kopie im Stand; Kettenlauf 1129b ueberschrieb sie 13:27-13:35, auf dem Pod fehlten sie (Bestand-Tor: 22 Eingangswerte NICHT GEMESSEN).
Ursache-Klasse: einfrieren kopierte die ORDNER, schrieb aber die Verweise IN den Dateien nicht um - jede Stufe, die einen Pfad aus einer eingefrorenen JSON liest,
las weiter den Live-Stand. Messung am Stand 032940: 2341 Aussenverweise (154 in Live-Ordner der kopierten Daten, 127 Dateien sonst ausserhalb 5,5 GB, ...).

VERWEIS = JSON-Zeichenkette (beliebig tief), die als GANZES ein absoluter Pfad ist (keine Leerzeichen; Logzeilen mit eingebettetem Pfad liest kein Werkzeug als Datei),
npz-Feld mit Text-Dtype ebenso, und jede Verknuepfung im Stand. stand.json (Herkunft: repo/daten des Laufs) wird bewusst NICHT geprueft. Aussen = zeigt nicht in den Stand.
ARTEN je Aussenverweis (aussenverweise()):
  abgebildet  - liegt unter einer Quelle, die in den Stand KOPIERT wurde (Abbildung Quelle -> Stand) -> schliessen() schreibt um (der eigentliche Fehler vom 29.11.)
  kopieren    - Datei sonst ausserhalb -> schliessen() kopiert nach <stand>/aussen/<absoluter pfad> + schreibt um (kleinste zuerst bis zur Grenze AUSSEN_MAX_ANTEIL)
  fest        - nicht kopiert, Fingerabdruck in <stand>/aussen.json (Datei: Groesse+mtime; Ordner: Anzahl+Summe+neueste mtime): Fotos (unveraenderlich, ist_foto),
                was die Kopiergrenze sprengt (gross: SfM, LoD2) und Ordner ausserhalb. pruefen vergleicht: stimmt -> geschlossen, geaendert/fehlt -> ROT
                05.12.2026 (KET83): LAUFAUSGABEN sind nie 'fest' (laufausgabe_praedikat: mtime >= Laufstart oder unter dem Datenordner des Objekts) -> kopiert
  verknuepft  - liegt unter einer erklaerten Nur-Lese-Verknuepfung des Standes (bauteil_schleife.DATEN_VERKNUEPFT: daten/pipe, fotos, video_frames) -> erlaubt, gezaehlt
  tot         - Ziel existiert nicht -> auf <stand>/aussen/... umgeschrieben (kann nie wieder still live werden)
  ordner      - Ordner ausserhalb ohne Fingerabdruck -> offen
  repo_wurzel - (02.12.2026) genau die Wurzel eines git-Arbeitsbaums ("wurzel": ...) = Buchfuehrung, keine Eingabe -> erlaubt, gezaehlt
  veraltet    - (01.12.2026) Alt-Stand hielt ein Bild in einem Werkzeug-Ausgabeordner (ist_erzeugt: audit*/abweichungen*) als 'fest'; es wurde seitdem
                ueberschrieben -> offen; schliessen biegt den Verweis laut ins Leere unter aussen/ (wie 'nach dem Laufende geaendert'). Unveraendert -> kopieren.
                Neue Staende: Ausgabebilder sind nie 'fest', sondern werden kopiert (Fingerabdruck haelt nur, was kein Lauf an Ort neu schreibt).
GESCHLOSSEN = keine offenen Verweise (abgebildet/kopieren/tot/ordner) und jeder Fingerabdruck stimmt.
NACH DEM LAUFENDE geaenderte Aussendatei (schliessen nur_bis): wird NICHT kopiert (kaeme aus heutiger Lage, nicht vom Laufzeitpunkt), Verweis zeigt unter aussen/ ins
Leere, Liste laut im Bericht + aussen.json 'nach_laufende_nicht_uebernommen' (ein Teilbau, der sie braucht, scheitert sichtbar statt still heute zu lesen).
Aufruf (Diagnose, schreibt nichts): stand_huelle.py <stand> [--abbildung QUELLE=STAND ...] [--json] -> rc 0 geschlossen, 1 Aussenverweise (Liste), 3 Aufruf.
Test: tools/test_stand_huelle.py. Python: Standardbibliothek + numpy (nur npz; ohne numpy: npz NICHT GEPRUEFT = nicht geschlossen).
"""
import os, sys, json, shutil, zipfile

TEXT_ENDUNG = (".json",)
NPZ_ENDUNG = (".npz",)
FOTO_ENDUNG = (".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff")
OHNE = ("stand.json", "aussen.json")                 # Herkunfts-/Huellenbuchfuehrung, keine Eingaben
# Schwelle (Register tools/schwellen_register.json, Herleitung kopiergrenze()): Anteil der zusaetzlich kopierten Aussendateien an der Groesse des Standes selbst.
AUSSEN_MAX_ANTEIL = 1.0
# Hoechstzahl Schliess-Runden (Verweise n-ter Ordnung in Aussenkopien); kein Schwellwert der Messung, nur Schutz vor Endlosschleife - nicht erreicht = offen + laut.
MAX_RUNDEN = 12


# 01.12.2026 (Kurzkette 1201j/k VERWEIGERT, stand_20261201_050348: 69 'fest' mit geaendertem Fingerabdruck): Werkzeug-AUSGABEORDNER. Ein Bild darunter ist
# kein Foto, sondern ein Anzeige-/Auditbild, das JEDER spaetere Lauf an Ort neu schreibt (merge_probe34/.../audit/foto_auftrag.png, kette_integ/.../audit/
# freiraum_fehl_*.jpg, <daten>/abweichungen/kette/bilder/b001.jpg). Als 'fest' (Fingerabdruck) wurde der Stand beim naechsten Lauf irgendwo still OFFEN.
# Klasse: Ordner-Bestandteil beginnt mit einem dieser Praefixe (gesamtkette/abweichung_*: --aus <...>/abweichungen, alle Pruefwerkzeuge: modelle/<obj>/audit*).
ERZEUGT_ORDNER_PRAEFIX = ("audit", "abweichungen")


def ist_erzeugt(p):
    """Liegt p in einem Werkzeug-Ausgabeordner (ERZEUGT_ORDNER_PRAEFIX)? Dann wird es von spaeteren Laeufen ueberschrieben -> kopieren, nie Fingerabdruck."""
    return any(t.lower().startswith(ERZEUGT_ORDNER_PRAEFIX) for t in os.path.normpath(p).split(os.sep)[:-1])


def ist_foto(p):
    """Standard-Praedikat 'unveraenderlich': Fotodatei (Originale/Videobilder/Bilder werden nicht an Ort ueberschrieben - der Fingerabdruck prueft es).
    Bilder in Werkzeug-Ausgabeordnern (ist_erzeugt) sind KEINE Fotos: sie werden kopiert (01.12.2026)."""
    return p.lower().endswith(FOTO_ENDUNG) and not ist_erzeugt(p)


def _unter(p, wurzel):
    p = os.path.normpath(p); w = os.path.normpath(wurzel)
    return p == w or p.startswith(w.rstrip(os.sep) + os.sep)


def ist_pfad(s):
    return isinstance(s, str) and len(s) > 1 and s.startswith("/") and not any(c.isspace() for c in s) and "\x00" not in s


def _strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for k, v in o.items(): yield from _strings(k); yield from _strings(v)
    elif isinstance(o, list):
        for v in o: yield from _strings(v)


def _ersetze(o, f):
    if isinstance(o, str): return f(o)
    if isinstance(o, dict): return {_ersetze(k, f): _ersetze(v, f) for k, v in o.items()}
    if isinstance(o, list): return [_ersetze(v, f) for v in o]
    return o


def _np():
    try:
        import numpy as np; return np
    except ImportError: return None


def _npz_strings(p, np):
    with np.load(p, allow_pickle=False) as z:
        for k in z.files:
            try: a = z[k]
            except ValueError: continue                     # Objekt-Arrays (pickle) werden nicht geladen
            if a.dtype.kind in "US":
                for s in a.ravel().tolist(): yield s.decode("utf-8", "replace") if isinstance(s, bytes) else s


def _alle_dateien(stand):
    for d, ds, fs in os.walk(stand):
        ds[:] = [x for x in ds if not os.path.islink(os.path.join(d, x))]
        for f in fs: yield os.path.join(d, f)


def verweise(stand):
    """-> (Liste dict(datei, quelle json|npz|link, pfad), Liste nicht pruefbarer Dateien)."""
    V = []; unpruefbar = []; np = None
    for d, ds, fs in os.walk(stand):
        for x in list(ds):
            if os.path.islink(os.path.join(d, x)): V.append(dict(datei=os.path.relpath(os.path.join(d, x), stand), quelle="link", pfad=os.readlink(os.path.join(d, x)))); ds.remove(x)
        for f in fs:
            p = os.path.join(d, f); rel = os.path.relpath(p, stand)
            if os.path.islink(p): V.append(dict(datei=rel, quelle="link", pfad=os.readlink(p))); continue
            if rel in OHNE: continue
            if f.endswith(TEXT_ENDUNG):
                try: o = json.load(open(p))
                except (ValueError, UnicodeDecodeError, OSError) as e: unpruefbar.append(f"{rel}: {type(e).__name__}"); continue
                V += [dict(datei=rel, quelle="json", pfad=s) for s in sorted(set(_strings(o))) if ist_pfad(s)]
            elif f.endswith(NPZ_ENDUNG):
                np = np or _np()
                if np is None: unpruefbar.append(f"{rel}: numpy fehlt - npz NICHT GEPRUEFT"); continue
                try: V += [dict(datei=rel, quelle="npz", pfad=s) for s in sorted(set(_npz_strings(p, np))) if ist_pfad(s)]
                except (OSError, ValueError, zipfile.BadZipFile) as e: unpruefbar.append(f"{rel}: {type(e).__name__}")
    for v in V:
        if v["quelle"] == "link" and not v["pfad"].startswith("/"): v["pfad"] = os.path.normpath(os.path.join(stand, os.path.dirname(v["datei"]), v["pfad"]))
    return V, unpruefbar


def _abbilden(p, abbildung):
    for q, z in sorted(abbildung.items(), key=lambda t: -len(t[0])):
        q = os.path.normpath(q)
        if _unter(p, q): return z if os.path.normpath(p) == q else os.path.normpath(z + p[len(q):])
    return None


def _groesse(p):
    try: return os.path.getsize(p)
    except OSError: return 0


def aussen_ziel(stand, p):
    return os.path.join(stand, "aussen", os.path.normpath(p).lstrip("/"))


def ist_repo_wurzel(p):
    """02.12.2026 (KET51, stand_20261201_221443 'nicht geschlossen' nur wegen "wurzel": "/home/oem/git/rc-park" in bestand.json/bestand_tor.json/
    gesamtkette_bericht.json): der Verweis auf die WURZEL eines git-Arbeitsbaums (Ordner mit .git) ist Buchfuehrung (wo lief es), keine Eingabe - der Stand
    traegt sein eigenes repo/. Als 'fest'-Ordner fingerabgedrueckt wurde jeder Stand mit dem naechsten Commit im Hauptordner ROT. Nur genau die Wurzel,
    nie Dateien/Ordner darunter (die bleiben abgebildet/kopieren/fest)."""
    p = os.path.normpath(p)
    return os.path.isdir(p) and os.path.exists(os.path.join(p, ".git"))


def fingerabdruck(p):
    """Datei: Groesse + mtime_ns; Ordner (rekursiv, ohne Verknuepfungen zu verfolgen): Anzahl, Summe, neueste mtime_ns."""
    if os.path.isdir(p):
        n = s = m = 0
        for f in _alle_dateien(p):
            try: st = os.lstat(f)
            except OSError: continue
            n += 1; s += st.st_size; m = max(m, st.st_mtime_ns)
        return dict(ordner=True, anzahl=n, groesse=s, mtime_ns=m)
    st = os.stat(p); return dict(groesse=st.st_size, mtime_ns=st.st_mtime_ns)


def laufausgabe_praedikat(lauf_start=None, ausgabe_wurzeln=()):
    """05.12.2026 (KET83, Kurzkette 1205b VERWEIGERT: stand_20261205_032754 hielt <daten>/foto_suche/fs_*.jpg als 'fest' - geschrieben 04:33 IM Lauf
    03:27-05:11, Folgelauf auto12050603 schrieb sie 07:07 gleichnamig neu -> Fingerabdruck falsch, Stand offen). Gleiche Klasse wie 01.12. (audit*/abweichungen*),
    aber der Ordnername-Katalog ERZEUGT_ORDNER_PRAEFIX kennt nie alle Ausgabeordner. ALLGEMEIN: eine Datei ist LAUFAUSGABE (wird kopiert, nie 'fest'), wenn
    (a) ihre mtime >= Laufstart ist (der Lauf hat sie geschrieben) oder (b) sie unter einem Ordner liegt, in den Laeufe schreiben (Datenordner des Objekts;
    erklaerte Nur-Lese-Verknuepfungen pipe/fotos/video_frames sind vorher 'verknuepft'). -> Praedikat pfad -> bool (oder None ohne Angaben)."""
    W = [x for w in ausgabe_wurzeln if w for x in {os.path.normpath(w), os.path.realpath(w)}]
    if lauf_start is None and not W: return None
    def ist(p):
        p = os.path.normpath(p)
        if any(_unter(p, w) or _unter(os.path.realpath(p), w) for w in W): return True
        try: return lauf_start is not None and os.path.getmtime(p) >= lauf_start
        except OSError: return False
    return ist


def aussenverweise(stand, abbildung=None, verknuepft=(), fest=ist_foto, laufausgabe=None):
    """Alle Aussenverweise des Standes mit Art und Groesse. abbildung {quelle: ziel im stand}; verknuepft = Pfade relativ zum Stand erklaerter
    Nur-Lese-Verknuepfungen (z. B. daten/pipe); fest = Praedikat pfad -> bool fuer unveraenderliche Dateien (Fingerabdruck statt Kopie);
    laufausgabe = Praedikat (laufausgabe_praedikat): Laufausgaben werden NIE 'fest', sondern kopiert (05.12.2026, KET83)."""
    erzeugt = lambda p: ist_erzeugt(p) or bool(laufausgabe and laufausgabe(p))
    stand = os.path.abspath(stand); abbildung = abbildung or {}
    V, unpruefbar = verweise(stand)
    vk_stand = [os.path.join(stand, r) for r in verknuepft if os.path.islink(os.path.join(stand, r))]
    vk_ziele = [os.path.realpath(x) for x in vk_stand]
    FA = {}; GR = set()
    try: AJ = json.load(open(os.path.join(stand, "aussen.json"))); FA = AJ.get("fest") or {}; GR = set(AJ.get("zu_gross_nicht_kopiert") or [])
    except (OSError, ValueError): pass
    A = []
    for v in V:
        p = os.path.normpath(v["pfad"])
        if v["quelle"] == "link" and os.path.join(stand, v["datei"]) in vk_stand: A.append(dict(v, art="verknuepft", groesse=0)); continue
        if _unter(p, stand):
            if any(_unter(p, s) for s in vk_stand): A.append(dict(v, art="verknuepft", groesse=0))
            continue
        if any(_unter(p, w) for w in vk_ziele): A.append(dict(v, art="verknuepft", groesse=0)); continue
        if ist_repo_wurzel(p): A.append(dict(v, art="repo_wurzel", groesse=0)); continue
        z = _abbilden(p, abbildung)
        if z is not None: A.append(dict(v, art="abgebildet", ziel=z, groesse=0)); continue
        da = os.path.exists(p)
        if p in FA and p not in GR and not (FA[p] or {}).get("ordner") and p.lower().endswith(FOTO_ENDUNG) and erzeugt(p):
            # Alt-Stand (vor 01.12.2026): Ausgabebild als 'fest' festgehalten. Unveraendert -> jetzt kopieren; geaendert -> Inhalt vom Laufzeitpunkt ist weg
            # ('veraltet', offen; schliessen biegt den Verweis laut ins Leere unter aussen/ wie eine nach dem Laufende geaenderte Datei).
            if da and FA[p] == fingerabdruck(p): A.append(dict(v, art="kopieren", groesse=_groesse(p), ziel=aussen_ziel(stand, p), war_fest=True))
            else: A.append(dict(v, art="veraltet", groesse=_groesse(p), ziel=aussen_ziel(stand, p)))
            continue
        if p in FA or (da and os.path.isfile(p) and fest(p) and not (laufausgabe and laufausgabe(p))):
            fa = FA.get(p); A.append(dict(v, art="fest", groesse=_groesse(p), fingerabdruck_ok=(da and fa == fingerabdruck(p)) if fa else None)); continue
        if not da: A.append(dict(v, art="tot", groesse=0, ziel=aussen_ziel(stand, p)))
        elif os.path.isdir(p): A.append(dict(v, art="ordner", groesse=0))
        else: A.append(dict(v, art="kopieren", groesse=_groesse(p), ziel=aussen_ziel(stand, p)))
    return A, unpruefbar


def offen(A, unpruefbar=()):
    """Verweise, die den Stand NICHT geschlossen sein lassen + unpruefbare Dateien."""
    o = [a for a in A if a["art"] in ("abgebildet", "kopieren", "tot", "ordner", "veraltet") or (a["art"] == "fest" and a.get("fingerabdruck_ok") is not True)]
    return o + [dict(datei=u, quelle="?", pfad="", art="unpruefbar", groesse=0) for u in unpruefbar]


def eigengroesse(stand):
    return sum(_groesse(f) for f in _alle_dateien(stand))


def kopiergrenze(stand_bytes, anteil=AUSSEN_MAX_ANTEIL):
    """Herleitung AUSSEN_MAX_ANTEIL: der Stand ist die Kopie dessen, was der Lauf SCHREIBT (032940: 1,8 GB). Was darueber hinaus kopiert werden muesste, ist eine
    andere Datenklasse (Eingaben wie SfM-Modelle 1,1-1,9 GB, LoD2 1,5 GB) - sie wird nicht still verdoppelt, sondern per Fingerabdruck festgehalten.
    Grenze = anteil x Groesse des Standes (der Stand waechst hoechstens auf das Doppelte)."""
    return int(anteil * stand_bytes)


def zeilen(A, unpruefbar=(), max_n=8):
    o = offen(A, unpruefbar)
    n_vk = sum(a["art"] == "verknuepft" for a in A); n_f = sum(a["art"] == "fest" and a.get("fingerabdruck_ok") is True for a in A)
    if not o: return [f"Stand ist geschlossen (Verweise: {n_vk} ueber erklaerte Nur-Lese-Verknuepfungen, {n_f} ausserhalb mit stimmendem Fingerabdruck)"]
    z = [f"STAND NICHT GESCHLOSSEN: {len(o)} Aussenverweise ({n_vk} verknuepft erlaubt, {n_f} Fingerabdruck stimmt)"]
    for art in ("abgebildet", "kopieren", "tot", "ordner", "veraltet", "fest", "unpruefbar"):
        g = [a for a in o if a["art"] == art]
        if not g: continue
        z.append(f"  {art}{' (Fingerabdruck fehlt/geaendert)' if art == 'fest' else ' (Ausgabebild seit dem Einfrieren ueberschrieben)' if art == 'veraltet' else ''}: {len(g)} Verweise in {len({a['datei'] for a in g})} Dateien, "
                 f"{sum({a['pfad']: a['groesse'] for a in g}.values()) / 2 ** 20:.1f} MB ({len({a['pfad'] for a in g})} Ziele)")
        z += [f"    {a['datei']} -> {a['pfad']}" + (f" ({a['groesse'] / 2 ** 20:.1f} MB)" if a["groesse"] else "") for a in sorted(g, key=lambda a: -a["groesse"])[:max_n]]
    return z


def _umschreiben_json(p, f):
    o = json.load(open(p)); n = _ersetze(o, f)
    if n != o: json.dump(n, open(p, "w"), indent=1, ensure_ascii=False); return True
    return False


def _umschreiben_npz(p, f, np):
    with np.load(p, allow_pickle=False) as z: d = {k: z[k] for k in z.files}
    neu = {}
    for k, a in d.items():
        if a.dtype.kind in "US":
            alt = [s.decode() if isinstance(s, bytes) else s for s in a.ravel().tolist()]; nn = [f(s) for s in alt]
            if nn != alt: neu[k] = np.array(nn).reshape(a.shape)
    if not neu: return False
    gepackt = any(i.compress_type != zipfile.ZIP_STORED for i in zipfile.ZipFile(p).infolist())
    d.update(neu); tmp = p + ".umschreiben.npz"
    (np.savez_compressed if gepackt else np.savez)(tmp, **d); os.replace(tmp, p); return True


def umschreiben_in(wurzel, abbildung):
    """Alle Verweise (json/npz-Texte, Verknuepfungen) unter wurzel, die unter einer Quelle der Abbildung liegen, auf das Ziel umschreiben (Verknuepfte Ordner
    werden nicht betreten). Fuer Kopien eines Standes (Teilbau-Ordner, .tmp -> endgueltig). -> Liste umgeschriebener Dateien (relativ)."""
    V, _ = verweise(wurzel); karte = {}
    for v in V:
        z = _abbilden(os.path.normpath(v["pfad"]), abbildung)
        if z is not None: karte[os.path.normpath(v["pfad"])] = z
    f = lambda s: karte.get(os.path.normpath(s), s) if ist_pfad(s) else s
    geaendert = []; np = None
    for rel in sorted({v["datei"] for v in V if os.path.normpath(v["pfad"]) in karte}):
        p = os.path.join(wurzel, rel); q = next(v["quelle"] for v in V if v["datei"] == rel)
        if q == "link": z = f(os.readlink(p)); os.unlink(p); os.symlink(z, p); geaendert.append(rel)
        elif q == "json" and _umschreiben_json(p, f): geaendert.append(rel)
        elif q == "npz":
            np = np or _np()
            if _umschreiben_npz(p, f, np): geaendert.append(rel)
    return geaendert


def schliessen(stand,abbildung=None, verknuepft=(), fest=ist_foto, grenze_bytes=None, nur_bis=None, max_runden=MAX_RUNDEN, laufausgabe=None):
    """Schliesst den Stand: abgebildete Verweise umschreiben; Aussendateien kleinste zuerst bis grenze_bytes kopieren + umschreiben, der Rest (zu gross)
    und Ordner ausserhalb mit Fingerabdruck; tote umschreiben. nur_bis (Epoche, Laufende): eine zu kopierende Aussendatei mit mtime > nur_bis wird NICHT
    uebernommen (kaeme aus heutiger Lage), Verweis zeigt ins Leere unter aussen/. -> (zeilen, offen_danach).
    BIS ZUM FIXPUNKT (01.12.2026): eine nach aussen/ KOPIERTE Datei bringt ihre eigenen Aussenverweise in den Stand (zweite Ordnung: vorpruefung.json ->
    video_frames/Fotos/Ordner, quarantaene/sammlung.json -> Fotos). Frueher genau EINE Runde -> der frisch eingefrorene stand_20261130_175459 war sofort
    'NICHT GESCHLOSSEN' (2470). Jetzt Runden, bis keine Runde mehr etwas kopiert/umschreibt/festhaelt (Grenze gilt fuer die Summe aller Runden).
    laufausgabe (05.12.2026, KET83): Laufausgaben (laufausgabe_praedikat) werden kopiert statt fingerabgedrueckt - ein Folgelauf kann den Stand nicht mehr oeffnen."""
    stand = os.path.abspath(stand)
    g = kopiergrenze(eigengroesse(stand)) if grenze_bytes is None else grenze_bytes
    alt = {}
    try: alt = json.load(open(os.path.join(stand, "aussen.json")))
    except (OSError, ValueError): pass
    FA = dict(alt.get("fest") or {}); kop_alle, gross, spaet_alle, geaendert_alle, summe, runden = {}, [], [], [], 0, 0
    for runden in range(1, max_runden + 1):
        A, unp = aussenverweise(stand, abbildung, verknuepft, fest, laufausgabe)
        if unp: raise ValueError("nicht pruefbar: " + "; ".join(unp[:6]))
        kand = {}
        for a in A:
            if a["art"] == "kopieren" and os.path.normpath(a["pfad"]) not in gross: kand[os.path.normpath(a["pfad"])] = a
        spaet = sorted(p for p in kand if nur_bis is not None and os.path.getmtime(p) > nur_bis)
        spaet += sorted({os.path.normpath(a["pfad"]) for a in A if a["art"] == "veraltet"})     # Alt-Stand: Ausgabebild ueberschrieben -> nicht aus heutiger Lage
        for p in spaet: kand.pop(p, None)                      # kaeme aus heutiger Lage, nicht vom Laufzeitpunkt -> NICHT uebernommen (Verweis wird tot, laut gemeldet)
        kop, gross_neu = {}, []
        for p, a in sorted(kand.items(), key=lambda t: t[1]["groesse"]):
            if summe + a["groesse"] <= g: kop[p] = a; summe += a["groesse"]
            else: gross_neu.append(p)
        for p, a in kop.items():
            os.makedirs(os.path.dirname(a["ziel"]), exist_ok=True); shutil.copy2(p, a["ziel"])
        karte = {os.path.normpath(a["pfad"]): a["ziel"] for a in A if a["art"] in ("abgebildet", "tot") or (a["art"] == "kopieren" and os.path.normpath(a["pfad"]) in kop)}
        karte.update({p: aussen_ziel(stand, p) for p in spaet})
        geaendert = umschreiben_in(stand, karte)      # Karte exakter Pfade (Abbildung eines Pfades auf sich selbst = genau dieser Pfad)
        gross += gross_neu; fa_neu = 0
        for a in A:
            p = os.path.normpath(a["pfad"])
            if p not in FA and os.path.exists(p) and (a["art"] == "fest" or a["art"] == "ordner" or p in gross): FA[p] = fingerabdruck(p); fa_neu += 1
        for p in list(kop) + spaet:
            if p in FA and (ist_erzeugt(p) or (laufausgabe and laufausgabe(p))): FA.pop(p)        # Ausgabebild nicht mehr 'fest' (kopiert bzw. ins Leere umgebogen)
        kop_alle.update(kop); spaet_alle += spaet; geaendert_alle += geaendert
        if not (kop or geaendert or fa_neu or gross_neu): break
    json.dump(dict(hinweis="Aussenverweise des Standes (tools/stand_huelle.py): kopiert = Kopie unter aussen/, fest = nicht kopiert, Fingerabdruck",
                   fest=FA, kopiert={**(alt.get("kopiert") or {}), **{p: a["ziel"] for p, a in kop_alle.items()}}, zu_gross_nicht_kopiert=sorted(set(gross)),
                   nach_laufende_nicht_uebernommen=sorted(set((alt.get("nach_laufende_nicht_uebernommen") or []) + spaet_alle)),
                   umgeschrieben=sorted(set((alt.get("umgeschrieben") or []) + geaendert_alle)), grenze_bytes=g, runden=runden),
              open(os.path.join(stand, "aussen.json"), "w"), indent=1, ensure_ascii=False)
    A2, u2 = aussenverweise(stand, abbildung, verknuepft, fest, laufausgabe)
    z = [f"Huelle: {len(set(geaendert_alle))} Dateien umgeschrieben, {len(kop_alle)} Aussendateien kopiert ({summe / 2 ** 20:.1f} MB, Grenze {g / 2 ** 20:.0f} MB), "
         f"{len(set(gross))} zu gross (Fingerabdruck), {len(FA)} Fingerabdruecke, {runden} Runden (Verweise zweiter Ordnung in Aussenkopien)"]
    if spaet_alle: z += [f"  ACHTUNG {len(spaet_alle)} Aussendateien NACH dem Laufende geaendert - NICHT uebernommen (Verweis zeigt ins Leere unter aussen/, kaeme sonst aus heutiger Lage):"] + [f"    {p}" for p in spaet_alle[:12]]
    return z + zeilen(A2, u2), offen(A2, u2)


def main(a):
    if not a or a[0] in ("-h", "--help"): print(__doc__); return 3
    ab = {}; i = 1
    while i < len(a):
        if a[i] == "--abbildung" and i + 1 < len(a): q, z = a[i + 1].split("=", 1); ab[q] = z; i += 2
        else: i += 1
    A, u = aussenverweise(a[0], ab, verknuepft=("daten/pipe", "daten/fotos", "daten/video_frames"))
    if "--json" in a: print(json.dumps(dict(offen=offen(A, u)), indent=1, ensure_ascii=False))
    else: print("\n".join(zeilen(A, u)))
    return 1 if offen(A, u) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
