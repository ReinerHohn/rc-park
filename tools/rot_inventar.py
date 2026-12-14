#!/usr/bin/env python3
"""rot_inventar.py - ROT-SAMMLER (Massnahme M1, .claude/auftraege/rote_meldungen_plan.md, 04.12.2026): JEDE rote Meldung eines Kettenlaufs
mit stabiler Kennung, Zustandswechsel gegen den Vorlauf und Abdeckung durch Befunde (nur ueber das Feld kennungen[] in tools/befunde_status.json).

Anlass (Lauf 1204a, Nutzer 04.12.: "warum hat niemand auf diese roten Meldungen gehoert?"): FREIRAUM ROT an vorbau_f00 (seit 1130d) und
ENDMODELL_TOR ROT rund_x2y23z1 standen im Log, wurden nie Befund. Ursachen U1-U13 im Plan: kein Weg Log -> Befundliste, Handauswertung greppt
nur 'RUECKSCHRITT|STUFIGKEIT ROT|ERGEBNIS DES LAUFS', audit/*.json-Felder ungelesen (U11), Koordinaten-Kennungen wandern (U7),
gesamtkette_bericht.json je Lauf ueberschrieben (U12). Der verworfene Erstentwurf (rote_zeilen.py: Log-Regex, Textabgleich, Rundung) hatte
genau diese Fehler.

QUELLEN in dieser Reihenfolge, je Tor-Typ gilt die erste, die ihn hat (keine Doppelzaehlung):
  1 audit/*.json DIESES Laufs (mtime >= Laufstart): Felder rot/rueckschritt/verschlechtert/schlechter/falsch auf oberster Ebene; sonst
    verschachtelte urteil/status-Felder mit Rot-Wort; bestanden/ok=False oben. Tor-JSON (Name enthaelt ein Torwort, TORWORTE) ohne
    erkennbares Rot-/Urteilsfeld wird selbst als Rot 'TOR OHNE ROT-FELD' gemeldet (kein stilles Tor).
  2 gesamtkette_bericht.json, nur der Abschnitt dieses Laufs (ab LAUF_START): Notizen mit ok=False ODER nicht leerer rot-Liste
    (Modus 'melden' setzt ok=True - U5).
  3 Log nur als Rueckfall fuer Typen, die 1+2 nicht haben (Langzeilen 'XYZ ROT: ...', '  stufe: <Rot-Wort>'; beide Logordner).
Erkennung GENERISCH (Feldnamen/Rot-Woerter), keine Liste von Tornamen.

KENNUNG (stabil, keine Rundung): Typ (Tor-Name ohne Endungswoerter) + Zone ('naechste Zone X', sonst Name vor '@') + Art; Meldungen mit
Ortsangabe (x4.5y17.5z15.9, 'u -1.93, z 24.23', Dezimalzahlen) werden mit Toleranz tol_m gegen frueher gesehene Kennungen desselben
Typ/Zone/Art abgeglichen (naechste zuerst, eins zu eins). Gedaechtnis ausserhalb von tools/: <daten>/rot_inventar/<objekt>/kennungen.json.
KLASSE = Typ + Zone (Ziffern -> '#', wenn die Zone aus dem Meldungsnamen stammt) bzw. Typ + Grund (Dict-Meldungen) bzw. Typ + oberster
JSON-Schluessel + Urteil (verschachtelte Urteile) - Einheit der Entscheidung (M3). Grenze: Element-Nummern im Namen (ortsteine_e80,
elemente.json#n) wandern weiter -> solche Eintraege erscheinen je Lauf als 'neue Kennung'; die Klasse (ortsteine_e#) bleibt stabil.
ZUSTANDSWECHSEL je Kennung gegen den letzten Lauf, der denselben Typ gemessen hat: 'neue Kennung' (= erstmals rot; eine Kennung
entsteht nur bei Rot), 'wieder rot' (frueher rot, im Vorlauf nicht), 'Klasse waechst' (Anzahl der Klasse groesser; Flaeche wird nur angezeigt - keine belegte Rauschgrenze). Dauerrot bleibt IMMER
in der Liste, mit Alter in Laeufen (aufeinanderfolgende Laeufe dieses Typs mit Rot).
ENTSCHEIDUNG: ein Befund nennt die Kennung oder die Klasse in kennungen[]. Befund gebaut/widerlegt + Zustandswechsel = Entscheidung veraltet;
Status 'geduldet' mit Feld 'bis' in der Vergangenheit = abgelaufen. Textabgleich gibt es NICHT (deckte im Entwurf fremde Stellen).

Aufruf:
  python3 -I tools/rot_inventar.py <objekt> [--lauf 1204a] [--start "2026-12-04 09:14:42"] [--audit DIR] [--bericht DATEI] [--log DATEI]
         [--befunde tools/befunde_status.json] [--daten DIR] [--tol-m 0.5] [--aus DATEI] [--eintragen-vorschlag DATEI] [--kurz]
  Standard: Laufname aus RCPARK_JOB bzw. Logname, Start = letzter LAUF_START im Bericht, Audit = modelle/<objekt>/audit.
Ausgabe: <audit>/rot_inventar.json (Schema: siehe ergebnis()), Zeile 'ROT-INVENTAR: N rot, ohne Entscheidung M, Zustandswechsel K',
  Zeile 'ROT-KLASSEN: ...', je Eintrag ohne Entscheidung UNGEKUERZT ('OHNE ENTSCHEIDUNG ...'), sortiert nach Zustandswechsel, dann Alter.
  Kopie je Lauf: <daten>/rot_inventar/<objekt>/laeufe/<lauf>/{rot_inventar.json, gesamtkette_bericht_lauf.json} (U12).
  --eintragen-vorschlag DATEI: NUR eine JSON-Vorschlagsdatei (neue Befunde je Klasse + Zuordnungshilfe fuer alte Befunde ohne kennungen[]);
  schreibt nie in tools/befunde_status.json und nie unter tools/.
rc: 0 = alles Rot hat eine Entscheidung, 3 = Eintraege ohne Entscheidung, 2 = Eingabe fehlt/Fehler.
Test: tools/test_rot_inventar.py (synthetisch + echter Fall 1129a/1130d/1201h/1204a). Verwandt: tools/befund_status.py, tools/kein_durchlass.py,
  tools/gpu_wache_befund.py (automatischer Befund mit fester ID).
"""
import argparse, datetime as dt, glob, json, math, os, re, sys

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import ROOT, DATEN, JOB_LOGS, GROSS, objekt_dir

LOG_ORDNER = (JOB_LOGS, os.path.join(GROSS, "rc-park_tmp", "logs"))
# Felder auf oberster Ebene, die eine Rot-Liste tragen (Liste = Eintraege, bool True / Zahl > 0 = rot ohne Einzelliste)
ROT_FELDER = ("rot", "rueckschritt", "verschlechtert", "verschlechterung", "schlechter", "schlechter_als_bestand", "falsch")
URTEIL_FELDER = ("urteil", "status", "ampel")
# Rot-Woerter (Grundregel CLAUDE.md: ungemessen = ROT); 'nicht'/'kein' davor hebt auf (ausser in den Wendungen selbst)
ROT_WORT = re.compile(r"(?i)(?<!nicht )(?<!kein )\b(rot|falsch|schlechter|verschlechter\w*|rueckschritt\w*|nicht belegt|widerspruch|kein urteil|nicht gemessen|ungemessen)\b")
TORWORTE = ("tor", "waechter", "veto", "pruefung")              # Namensteil eines Tor-JSONs (Wort zwischen '_'), nicht Tornamen
ENDUNGEN = ("tor", "waechter", "urteil", "ergebnis", "rot", "rueckschritt", "vergleich", "bilanz", "json")
LOG_ROT = re.compile(r"(?:\(melden\) )?\b([A-Z][A-Z0-9_]*(?:[ -][A-Z][A-Z0-9_]*)*) (ROT|RUECKSCHRITT|FALSCH)\b:?\s*(.*)")
LOG_ZUSAMMENFASSUNG = re.compile(r"^\s*(?:ERGEBNIS|OHNE ENTSCHEIDUNG|ROT-INVENTAR|ROT-KLASSEN|ZUORDNUNGSHILFE)\b")   # Schlussblock der Kette + eigene Ausgabe (M2: Kette druckt sie ins Log) - Wiederholung
LOG_STUFE = re.compile(r"^\s{2,}([a-z][a-z0-9_]*): (?![{\[])(.+)$")
ORT_GEKLEBT = re.compile(r"@x(-?\d+(?:\.\d+)?)y(-?\d+(?:\.\d+)?)z(-?\d+(?:\.\d+)?)")
ORT_FREI = re.compile(r"(?<![A-Za-z0-9_])([xyzu]) ?([+-]?\d+\.\d+)")
ZONE = re.compile(r"naechste Zone ([A-Za-z0-9_\-]+)")
FLAECHE = re.compile(r"(\d+(?:\.\d+)?) m2")
ID_FELDER = ("kennung", "id", "zone", "name", "bauteil", "element", "foto", "fassade")


# ---------------------------------------------------------------- Einlesen
def typ_norm(name):
    """'endmodell_tor_urteil' / 'ENDMODELL_TOR' / 'endmodell_tor.json' -> 'endmodell' (Endungswoerter weg, Kleinbuchstaben)."""
    t = [x for x in re.split(r"[_\- .]+", os.path.basename(str(name)).lower()) if x]
    while len(t) > 1 and t[-1] in ENDUNGEN: t.pop()
    return "_".join(t)


def _skelett(s):
    return re.sub(r"\d+", "#", s or "")


def eintrag(typ, roh, quelle):
    """Eine rote Meldung (str oder dict) -> dict(typ, subjekt, art, zone, ort, m2, text, grund, quelle)."""
    grund = None
    if isinstance(roh, dict):
        name = next((str(roh[k]) for k in ID_FELDER if roh.get(k) not in (None, "")), None)
        grund = roh.get("grund") or roh.get("text")
        text = json.dumps(roh, ensure_ascii=False)
        subjekt = (name.split(":")[0].strip() if name else "*")
    else:
        text = str(roh).strip()
        w = text.split()
        subjekt = (w[0].rstrip(":;,") if w else "*")
        if subjekt.isupper() and len(w) > 1 and not subjekt.endswith(":"):      # 'BAUTEIL fenster ...', 'EINGANG f00_vb0:...'
            subjekt = subjekt + " " + w[1].rstrip(":;,")
    ort = None
    m = ORT_GEKLEBT.search(subjekt)
    if m: ort = dict(zip("xyz", map(float, m.groups())))
    else:
        kopf = subjekt if not isinstance(roh, str) else re.split(r": | - ", text, maxsplit=1)[0]     # Ort steht im Kopf, nicht in der Begruendung
        f = ORT_FREI.findall(kopf)
        if f and len({k for k, _ in f}) == len(f): ort = {k: float(v) for k, v in f}
    art = subjekt
    if ort:
        art = ORT_GEKLEBT.sub("@x#y#z#", subjekt)
        art = re.sub(r"(?<![A-Za-z0-9_])([xyzu]) ?[+-]?\d+\.\d+", r"\1#", art)
    z = ZONE.search(text)
    zone = z.group(1) if z else (subjekt.split("@")[0] if "@" in subjekt else None)
    fl = FLAECHE.search(text)
    return dict(typ=typ, subjekt=subjekt, art=art, zone=zone, ort=ort, m2=float(fl.group(1)) if fl else None,
                text=text, grund=grund, quelle=quelle)


def _rot_wert(v):
    return isinstance(v, str) and bool(ROT_WORT.search(v))


NICHT_BEURTEILBAR = re.compile(r"(?i)\bnicht beurteilbar\b")
HINWEIS_STUFEN = ("HINWEIS", "KEINE FOTOS")


def _hinweis_knoten(v):
    """04.12.2026 TOR77: Knoten, dessen Unterurteile nur HINWEIS sind: eigenes urteil 'nicht beurteilbar' (Kinder eines nicht beurteilbaren Fotos
    sind kein Beleg - 1204b2: Fassaden N/S eines gesperrten Fotos zaehlten rot) oder ausdruecklich als Hinweis eingestufter Befund (stufe HINWEIS/KEINE FOTOS)."""
    return isinstance(v, dict) and (bool(NICHT_BEURTEILBAR.search(str(v.get("urteil", "")))) or str(v.get("stufe", "")) in HINWEIS_STUFEN)


def _verschachtelt(d, pfad=(), hinweise=None):
    """(pfad, feld, wert) fuer jedes urteil/status/ampel-Feld; rot=True; Listen-Elemente heissen nach ihrem id-Feld, sonst #i.
    Unterurteile eines Hinweis-Knotens (_hinweis_knoten) werden NICHT geliefert, sondern in `hinweise` (Liste) gesammelt - nie still verworfen."""
    if isinstance(d, dict):
        stumm = _hinweis_knoten(d)
        for k, v in d.items():
            if k in URTEIL_FELDER and isinstance(v, str): yield pfad, k, v
            elif k == "rot" and v is True and pfad: yield pfad, k, "rot=True"
            if isinstance(v, (dict, list)):
                if not stumm: yield from _verschachtelt(v, pfad + (k,), hinweise)
                else:
                    for x in _verschachtelt(v, pfad + (k,), hinweise):
                        if hinweise is not None: hinweise.append(x)
    elif isinstance(d, list):
        for i, e in enumerate(d):
            n = next((str(e[k]) for k in ID_FELDER if isinstance(e, dict) and isinstance(e.get(k), (str, int))), f"#{i}")
            yield from _verschachtelt(e, pfad + (n,), hinweise)


def _massgeblich(d):
    """04.12.2026 TOR77: Pfad des Urteils, das fuer ROT zaehlt -> (pfad-tupel, feld) oder None. Erklaert ueber 'rot_massgeblich': 'gesamt/urteil'
    (tools/foto_tor_bezug.py) oder Konvention: Unter-Dict 'gesamt' mit Text-Urteil = Urteil des ganzen Tors (Vereinigung der Einzelurteile, z. B. Mittel
    ueber Fotos). Einzelurteile darunter werden HINWEIS (1204b2: 18 Einzelfoto-/Fassadenurteile rot, obwohl je Foto nur ~83 % Vorzeichen). Tore ohne
    gesamt-Urteil bleiben je Eintrag rot (keine Stummschaltung)."""
    if not isinstance(d, dict): return None
    rm = d.get("rot_massgeblich")
    if isinstance(rm, str) and "/" in rm:
        t = tuple(x for x in rm.split("/") if x); return (t[:-1], t[-1])
    if isinstance(d.get("gesamt"), dict) and isinstance(d["gesamt"].get("urteil"), str): return (("gesamt",), "urteil")
    return None


def _pfad_subjekt(d, pf):
    """Urteil des ganzen Tors ('*'): oberste Ebene oder ein einzelnes Unter-Dict der obersten Ebene (z. B. gesamt.urteil); sonst der Pfad."""
    if not pf or (len(pf) == 1 and isinstance(d, dict) and isinstance(d.get(pf[0]), dict)): return "*"
    return "/".join(pf)


def _verschachtelt_eintrag(typ, d, pf, feld, wert, q):
    """Verschachteltes Urteil -> Eintrag; Klasse = Typ + oberster Schluessel + Urteil (ohne Ziffern), nicht der Einzelpfad
    (fototor: 'fotos: schlechter' statt einer Klasse je Foto/Fassade)."""
    e = eintrag(typ, _pfad_subjekt(d, pf) + f": {wert}", f"{q}#{'/'.join(pf) or feld}")
    e["klasse_basis"] = f"{_skelett(pf[0]) if pf else '*'}: {_skelett(wert)[:60]}"
    return e


def ist_tor_name(datei):
    return any(t in TORWORTE for t in re.split(r"[_.\-]+", os.path.basename(datei).lower()[:-5]))


def aus_json(audit, start_ts, hinweise=None):
    """Quelle 1. -> (eintraege, gemessene typen, frische dateien, veraltete dateien, tore ohne rot-feld).
    hinweise (Liste, optional): rote Unterurteile, die nur Hinweis sind (_massgeblich / _hinweis_knoten), als Eintraege mit Feld 'hinweis_grund'."""
    E, typen, frisch, alt, ohne = [], set(), [], [], []
    H = hinweise if hinweise is not None else []
    for p in sorted(glob.glob(os.path.join(audit, "*.json"))):
        b = os.path.basename(p)
        if b == "rot_inventar.json": continue
        if start_ts is not None and os.path.getmtime(p) < start_ts:
            alt.append(b); continue
        try: d = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError) as e:
            E.append(eintrag(typ_norm(b), f"JSON UNLESBAR: {type(e).__name__} {e}", "json:" + b)); typen.add(typ_norm(b)); frisch.append(b); continue
        frisch.append(b); typ = typ_norm(b); q = "json:" + b; erkannt = False
        if isinstance(d, dict):
            oben = [k for k in ROT_FELDER if k in d]
            for k in oben:
                v = d[k]; erkannt = True
                if isinstance(v, list): E.extend(eintrag(typ, x, f"{q}#{k}") for x in v)
                elif v is True or (isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0):
                    un = []; hier = [_verschachtelt_eintrag(typ, d, pf, f, w, q) for pf, f, w in _verschachtelt(d, (), un) if _rot_wert(w)]
                    H.extend(dict(_verschachtelt_eintrag(typ, d, pf, f, w, q), hinweis_grund="unter 'nicht beurteilbar'/Hinweis-Befund") for pf, f, w in un if _rot_wert(w))
                    E.extend(hier or [eintrag(typ, f"* {k}={v}", f"{q}#{k}")])
            for k in ("bestanden", "ok"):
                if k in d and isinstance(d[k], bool):
                    erkannt = True
                    if d[k] is False and not oben: E.append(eintrag(typ, f"* {k}=False" + (f" urteil={d['urteil']}" if isinstance(d.get("urteil"), str) else ""), f"{q}#{k}"))
            if not oben:
                mg = _massgeblich(d); un = []
                for pf, f, w in _verschachtelt(d, (), un):
                    erkannt = True
                    if not _rot_wert(w): continue
                    if mg is None or (tuple(pf), f) == mg: E.append(_verschachtelt_eintrag(typ, d, pf, f, w, q))
                    else: H.append(dict(_verschachtelt_eintrag(typ, d, pf, f, w, q), hinweis_grund=f"massgeblich ist {'/'.join(mg[0] + (mg[1],))}"))
                H.extend(dict(_verschachtelt_eintrag(typ, d, pf, f, w, q), hinweis_grund="unter 'nicht beurteilbar'/Hinweis-Befund") for pf, f, w in un if _rot_wert(w))
        elif isinstance(d, list):
            un = []
            for pf, f, w in _verschachtelt(d, (), un):
                erkannt = True
                if _rot_wert(w): E.append(_verschachtelt_eintrag(typ, d, pf, f, w, q))
            H.extend(dict(_verschachtelt_eintrag(typ, d, pf, f, w, q), hinweis_grund="unter 'nicht beurteilbar'/Hinweis-Befund") for pf, f, w in un if _rot_wert(w))
        if erkannt: typen.add(typ)
        elif ist_tor_name(b):
            typen.add(typ); ohne.append(b)
            E.append(eintrag(typ, "TOR OHNE ROT-FELD: " + b + " hat kein Feld rot/urteil/status/bestanden - das Tor meldet nichts (Pflichtfeld 'rot' fehlt)", q))
    return E, typen, frisch, alt, ohne


def bericht_abschnitt(bericht, start=None):
    """Abschnitt eines Laufs aus gesamtkette_bericht.json: ab LAUF_START mit zeit == start (Prefix), sonst der letzte."""
    B = json.load(open(bericht, encoding="utf-8")); S = B.get("schritte", [])
    ls = [i for i, s in enumerate(S) if s.get("stufe") == "LAUF_START"]
    if not ls: return B, S, None
    i = ls[-1]
    if start:
        tr = [j for j in ls if str(S[j].get("zeit", "")).startswith(start[:16])]
        if not tr: raise ValueError(f"LAUF_START {start} nicht im Bericht {bericht}")
        i = tr[-1]
    j = next((k for k in ls if k > i), len(S))
    return B, S[i:j], S[i].get("zeit")


def aus_bericht(schritte):
    """Quelle 2: Notizen ok=False oder mit nicht leerer rot-Liste."""
    E, typen = [], set()
    for s in schritte:
        st = s.get("stufe", "");
        if st == "LAUF_START": continue
        typ = typ_norm(st); rot = s.get("rot"); q = "bericht:" + st
        if "rot" in s or "urteil" in s or "ok" in s: typen.add(typ)
        if isinstance(rot, list) and rot:
            E.extend(eintrag(typ, x, q) for x in rot)
        elif s.get("ok") is False:
            f = s.get("fehler")
            if isinstance(f, str) and f:
                m = re.match(r"^(?:[A-Z][A-Z0-9_ -]* (?:ROT|RUECKSCHRITT)|\d+ rot): (.*)$", f, re.S)
                teile = [t for t in m.group(1).split("; ") if t.strip()] if m else []
                E.extend(eintrag(typ, t, q) for t in teile) if teile else E.append(eintrag(typ, "* " + f, q))
            else:
                ende = s.get("ende"); rest = {k: v for k, v in s.items() if k not in ("stufe", "ok", "ende", "start", "sekunden")}
                txt = (ende[-1] if isinstance(ende, list) and ende else json.dumps(rest, ensure_ascii=False))
                E.append(eintrag(typ, f"* ok=False rc {s.get('rc')}: {txt}", q))
    return E, typen


def aus_log(text):
    """Quelle 3 (Rueckfall): Klartextzeilen; dict-Abbilder ('stufe: {...}') werden uebersprungen (stehen als Klartext daneben)."""
    E, typen = [], set()
    for nr, z in enumerate(text.splitlines(), 1):
        if ": {" in z or LOG_ZUSAMMENFASSUNG.match(z): continue
        gefunden = False
        for seg in z.split(" | "):
            m = LOG_ROT.search(seg)
            if not m: continue
            gefunden = True; typ = typ_norm(m.group(1)); typen.add(typ)
            for t in [t for t in m.group(3).split("; ") if t.strip()] or ["*"]:
                if t.count("(") > t.count(")"): continue          # abgeschnittene Langzeile (Ort/Zone unvollstaendig) - steht vollstaendig in eigener Zeile
                E.append(eintrag(typ, t, f"log:{nr}"))
        if not gefunden:
            m = LOG_STUFE.match(z)
            if m and _rot_wert(m.group(2)):
                typ = typ_norm(m.group(1)); typen.add(typ); E.append(eintrag(typ, "* " + m.group(2), f"log:{nr}"))
    return E, typen


def _deckt(hoeher, typ):
    """Typ einer niedrigeren Quelle ist gedeckt, wenn eine hoehere ihn gleich oder als Wortpraefix/-suffix hat."""
    return any(h == typ or h.startswith(typ + "_") or typ.startswith(h + "_") or h.endswith("_" + typ) or typ.endswith("_" + h) for h in hoeher)


def zusammenfuehren(quelle_json, weitere):
    """JSON dieses Laufs ist vollstaendig: deckt seinen Typ ganz (Bericht/Log dieses Typs fallen weg). Bericht und Log werden fuer die
    uebrigen Typen VEREINIGT, weil die Notizen Listen kuerzen (gesamtkette.py notiz rot=...[:12]: 1201h 12 von 14 FREIRAUM-Stellen);
    Log-Typen mit anderem Namen desselben Tors (DURCHLASS / kein_durchlass) werden dem Berichtstyp zugeschlagen. -> (eintraege, typen)."""
    E1, T1 = quelle_json
    hoeher = set(T1) | {e["typ"] for e in E1}; aus = list(E1); rest = set()
    for E, typen in weitere:
        for e in E:
            if _deckt(hoeher, e["typ"]): continue
            m = next((t for t in sorted(rest) if _deckt({t}, e["typ"])), None)
            if m: e["typ"] = m
            aus.append(e)
        for t in sorted(set(typen) | {e["typ"] for e in E}):
            if not _deckt(hoeher, t) and not _deckt(rest, t): rest.add(t)
    hoeher |= rest
    zus = {}
    for e in aus:
        k = (e["typ"], e["subjekt"], json.dumps(e["ort"], sort_keys=True))
        if k not in zus: zus[k] = dict(e, texte=[e["text"]], quellen=[e["quelle"]]); continue
        z = zus[k]
        if e["text"] not in z["texte"]: z["texte"].append(e["text"])
        if e["quelle"] not in z["quellen"]: z["quellen"].append(e["quelle"])
        if not z["zone"] and e["zone"]: z["zone"] = e["zone"]
        if len(e["text"]) > len(z["text"]): z["text"] = e["text"]
    return list(zus.values()), hoeher


# ---------------------------------------------------------------- Kennung, Gedaechtnis, Zustand
def _abstand(a, b):
    if not a or not b or set(a) != set(b): return None
    return math.sqrt(sum((a[k] - b[k]) ** 2 for k in a))


def klasse_von(e):
    if e.get("klasse_basis"): return f"{e['typ']}|{e['klasse_basis']}"
    if e.get("grund"): return f"{e['typ']}|{_skelett(e['grund'])[:80]}"
    if e.get("zone") and e["zone"] != e["subjekt"]: return f"{e['typ']}|{e['zone']}"
    return f"{e['typ']}|{_skelett(e['art'])}"


def kennungen_vergeben(E, G, lauf, zeit, tol_m):
    """Jedem Eintrag eine stabile Kennung; Ortsabgleich mit Toleranz tol_m (m) gegen G['kennungen'] (gleicher Typ/Zone/Art), eins zu eins."""
    K = G.setdefault("kennungen", {})
    for e in E:
        if not e["ort"]: e["kennung"] = f"{e['typ']}|{e['subjekt']}"
    gruppen = {}
    for e in E:
        if e["ort"]: gruppen.setdefault((e["typ"], e["zone"] or "", e["art"]), []).append(e)
    for (typ, zone, art), L in gruppen.items():
        praefix = f"{typ}|{zone}|{art}"
        kand = {k: v for k, v in K.items() if v.get("gruppe") == praefix}
        paare = []
        for i, e in enumerate(L):
            for k, v in kand.items():
                ds = [x for x in (_abstand(e["ort"], v.get("letzter_ort")), _abstand(e["ort"], v.get("erst_ort"))) if x is not None]
                if ds and min(ds) <= tol_m: paare.append((min(ds), i, k))
        paare.sort()
        frei_e, frei_k = set(range(len(L))), set(kand)
        for d, i, k in paare:
            if i in frei_e and k in frei_k:
                L[i]["kennung"] = k; L[i]["ort_abstand_m"] = round(d, 3); frei_e.discard(i); frei_k.discard(k)
        n = len(kand)
        for i in sorted(frei_e, key=lambda i: sorted(L[i]["ort"].items())):
            n += 1
            while f"{praefix}#{n}" in K: n += 1
            L[i]["kennung"] = f"{praefix}#{n}"
    for e in E:
        k = K.get(e["kennung"])
        if k is None:
            K[e["kennung"]] = dict(typ=e["typ"], zone=e["zone"], gruppe=f"{e['typ']}|{e['zone'] or ''}|{e['art']}" if e["ort"] else None,
                                   erst_lauf=lauf, erst_zeit=zeit, erst_ort=e["ort"], letzter_lauf=lauf, letzter_zeit=zeit, letzter_ort=e["ort"])
        else:
            if zeit < k.get("erst_zeit", zeit): k.update(erst_lauf=lauf, erst_zeit=zeit, erst_ort=e["ort"])
            if zeit >= k.get("letzter_zeit", ""): k.update(letzter_lauf=lauf, letzter_zeit=zeit, letzter_ort=e["ort"])
        e["klasse"] = klasse_von(e)


def zustand(E, G, lauf, zeit, typen):
    """Zustandswechsel + Alter je Eintrag; traegt den Lauf ins Gedaechtnis ein (ersetzt einen frueheren Eintrag desselben Laufs)."""
    LF = G.setdefault("laeufe", {})
    LF.pop(lauf, None)
    vor = sorted(((v["zeit"], n) for n, v in LF.items() if v["zeit"] < zeit))
    def vorlauf(typ):
        return next((n for z, n in reversed(vor) if typ in LF[n]["typen"]), None)
    kl = {}
    for e in E: kl.setdefault(e["klasse"], []).append(e)
    for e in E:
        typ = e["typ"]; vl = vorlauf(typ); kn = G["kennungen"][e["kennung"]]
        e["vorlauf"] = vl
        e["rot_im_vorlauf"] = bool(vl and e["kennung"] in LF[vl]["rot"])
        e["erst_lauf"] = kn["erst_lauf"]
        alter = 1
        for z, n in reversed(vor):
            if typ not in LF[n]["typen"]: continue
            if e["kennung"] in LF[n]["rot"]: alter += 1
            else: break
        e["alter_laeufe"] = alter
        w = []
        if kn["erst_lauf"] == lauf: w.append("neue Kennung")
        elif vl and not e["rot_im_vorlauf"]: w.append("wieder rot")
        vk = LF[vl]["klassen"].get(e["klasse"], {}).get("n", 0) if vl else None
        e["klasse_n"] = len(kl[e["klasse"]]); e["klasse_n_vorlauf"] = vk
        if vk is not None and len(kl[e["klasse"]]) > vk: w.append("Klasse waechst")
        e["zustandswechsel"] = w
    LF[lauf] = dict(zeit=zeit, typen=sorted(typen), rot=sorted({e["kennung"] for e in E}),
                    klassen={k: dict(n=len(L), m2=round(sum(e["m2"] or 0 for e in L), 3)) for k, L in kl.items()})


def befunde_laden(pfad):
    try: d = json.load(open(pfad, encoding="utf-8"))
    except (OSError, ValueError): return []
    b = d.get("befunde", d) if isinstance(d, dict) else d
    if isinstance(b, dict): b = [dict(v, id=k) for k, v in b.items()]
    return [x for x in b if isinstance(x, dict)]


def entscheidung(E, befunde, heute=None):
    """Abdeckung NUR ueber kennungen[] (Kennung oder Klasse). Kein Textabgleich."""
    heute = heute or dt.date.today().isoformat()
    for e in E:
        e["befund"] = e["befund_status"] = None; e["entschieden"] = False; e["entscheidung_hinweis"] = None
        for b in befunde:
            ks = b.get("kennungen") or []
            if e["kennung"] not in ks and e["klasse"] not in ks: continue
            e["befund"], e["befund_status"] = b.get("id"), b.get("status")
            if b.get("status") in ("gebaut", "widerlegt") and e["zustandswechsel"]:
                e["entscheidung_hinweis"] = f"Entscheidung {b.get('status')} veraltet: Zustandswechsel {', '.join(e['zustandswechsel'])}"
            elif b.get("status") == "geduldet" and str(b.get("bis") or "") < heute:
                e["entscheidung_hinweis"] = f"geduldet bis {b.get('bis')} abgelaufen"
            else:
                e["entschieden"] = True; e["entscheidung_hinweis"] = None; break


def zuordnungshilfe(E, befunde):
    """Einmalige Hilfe: alte Befunde OHNE kennungen[] -> Kandidaten (Zone als ganzes Wort im Text UND Typ-Wort im Text). Nur Vorschlag.
    Befunde 'gebaut'/'widerlegt' ohne kennungen[] erscheinen mit widerspruch=True (S05 14.12.2026: TOR75/TOR121 widerlegt, Bestand-Tor
    fenster_tuer_f04 blieb trotzdem 10 Laeufe dauerrot und sperrte main, KET127 entstand als Duplikat) - Entscheidung bleibt NUR ueber kennungen[]."""
    aus = []
    zahl = lambda s: set(re.findall(r"\d+\.\d{2,}", (s or "").replace(",", ".")))       # Messwerte/Orte mit >= 2 Nachkommastellen

    def stelle(e):
        """Zone; fehlt sie (Bestand-Meldungen ohne 'naechste Zone', S05: zone None), das Subjekt der Kennung ohne Typ und laufende Nummer."""
        if e.get("zone"): return e["zone"]
        s = re.sub(r"#\d*$", "", (e.get("kennung") or "").split("|", 1)[-1]).strip("|")
        return s or None

    def passt(e, w, tl, t):
        s = stelle(e)
        if not s or not all(x in w for x in re.findall(r"[A-Za-z0-9_\-]+", s)): return False
        gemeinsam = zahl(e.get("text")) & zahl(t)                                         # gleicher Bezugs-/Ortswert (0.727, 34.31)
        if not re.search(r"\d", s) and not gemeinsam: return False                        # Subjekt ohne Ziffer (BAUTEIL fenster) allein ist zu allgemein
        return e["typ"].split("_")[0] in tl or bool(gemeinsam)

    for b in befunde:
        if b.get("kennungen"): continue
        erledigt = b.get("status") in ("gebaut", "widerlegt")
        t = (b.get("text") or "")
        w = set(re.findall(r"[A-Za-z0-9_\-]+", t)); tl = t.lower()
        kand = [e for e in E if passt(e, w, tl, t)]
        if kand:
            h = (f"WIDERSPRUCH: Befund {b.get('status')}, Tor an derselben Stelle weiter rot - Bezug mit Nutzerfreigabe korrigieren "
                 f"(tools/bestand_ersetzen.py / tools/bestand_zone_neu.py) oder Befund wieder oeffnen; erst dann kennungen[] eintragen") if erledigt else \
                "PRUEFEN: nur die Stellen uebernehmen, die der Befund wirklich meint (Ort/Text); Zone allein reicht nicht"
            aus.append(dict(befund=b.get("id"), status=b.get("status"), widerspruch=erledigt, text=t,
                            kandidaten=[dict(kennung=e["kennung"], klasse=e["klasse"], ort=e["ort"], text=e["text"]) for e in kand], hinweis=h))
    return aus


# ---------------------------------------------------------------- Ablauf
def _unter_tools(p):
    return os.path.realpath(p).startswith(os.path.realpath(os.path.join(ROOT, "tools")) + os.sep)


def _schreiben(p, d):
    if _unter_tools(p): raise PermissionError(f"rot_inventar schreibt nie unter tools/: {p}")
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def log_finden(objekt, lauf):
    job = os.environ.get("RCPARK_JOB")
    for o in LOG_ORDNER:
        if job and os.path.exists(os.path.join(o, job + ".log")): return os.path.join(o, job + ".log")
    for o in LOG_ORDNER:
        L = sorted(glob.glob(os.path.join(o, f"kette-{objekt}*-{lauf}.log")))
        if lauf and L: return L[-1]
    return None


def sortierschluessel(e):
    rang = {"neue Kennung": 0, "Klasse waechst": 1, "wieder rot": 2}
    return (0 if e["zustandswechsel"] else 1, min((rang[w] for w in e["zustandswechsel"]), default=9), -e["alter_laeufe"], e["klasse"], e["kennung"])


def zeile_eintrag(e):
    w = ", ".join(e["zustandswechsel"]) or "dauerrot"
    h = f"; {e['entscheidung_hinweis']}" if e.get("entscheidung_hinweis") else ""
    return (f"OHNE ENTSCHEIDUNG [{w}; Alter {e['alter_laeufe']} Laeufe, erst {e['erst_lauf']}{h}] {e['kennung']} (Klasse {e['klasse']}, "
            f"{'/'.join(e['quellen'])}): {' || '.join(e['texte'])}")


def inventar(objekt, lauf=None, start=None, audit=None, bericht=None, log=None, befunde=None, daten=None, tol_m=0.5, gedaechtnis=True, heute=None):
    """Kern (fuer Kette/Tests): -> ergebnis-dict. Schreibt Gedaechtnis + Laufkopie unter <daten>/rot_inventar/<objekt>/.
    gedaechtnis=True lesen+schreiben, 'lesen' nur lesen (Teilbau/Teillauf/Kurzkette duerfen die Laufreihe der vollen Laeufe nicht verstellen), False ohne."""
    daten = daten or os.path.join(DATEN, "rot_inventar")
    audit = audit if audit is not None else os.path.join(objekt_dir(objekt), "audit")
    bericht = bericht if bericht is not None else os.path.join(DATEN, objekt, "gesamtkette_bericht.json")
    befunde = befunde or os.path.join(HIER, "befunde_status.json")
    B, abschnitt, lauf_start = ({}, [], None)
    if bericht and os.path.exists(bericht): B, abschnitt, lauf_start = bericht_abschnitt(bericht, start)
    lauf_start = lauf_start or start
    if not lauf_start: raise ValueError("Laufstart unbekannt: --start angeben oder gesamtkette_bericht.json mit LAUF_START")
    lauf = lauf or (os.environ.get("RCPARK_JOB", "").rsplit("-", 1)[-1] or None) or (os.path.basename(log)[:-4].rsplit("-", 1)[-1] if log else None) or lauf_start.replace(" ", "_")
    log = log if log is not None else log_finden(objekt, lauf)
    start_ts = dt.datetime.strptime(lauf_start[:19], "%Y-%m-%d %H:%M:%S").timestamp() if len(lauf_start) >= 19 else None
    HW = []
    E1, T1, frisch, alt, ohne = aus_json(audit, start_ts, HW) if audit and os.path.isdir(audit) else ([], set(), [], [], [])
    E2, T2 = aus_bericht(abschnitt)
    E3, T3 = aus_log(open(log, errors="replace").read()) if log and os.path.exists(log) else ([], set())
    E, typen = zusammenfuehren((E1, T1), [(E2, T2), (E3, T3)])
    gp = os.path.join(daten, objekt, "kennungen.json")
    G = json.load(open(gp, encoding="utf-8")) if gedaechtnis and os.path.exists(gp) else {"objekt": objekt, "kennungen": {}, "laeufe": {}}
    kennungen_vergeben(E, G, lauf, lauf_start, tol_m)
    zustand(E, G, lauf, lauf_start, typen | {e["typ"] for e in E})
    BF = befunde_laden(befunde)
    entscheidung(E, BF, heute)
    E.sort(key=sortierschluessel)
    ohne_e = [e for e in E if not e["entschieden"]]
    kl = {}
    for e in E:
        k = kl.setdefault(e["klasse"], dict(n=0, m2=0.0, ohne_entscheidung=0, vorlauf_n=e["klasse_n_vorlauf"], waechst="Klasse waechst" in e["zustandswechsel"]))
        k["n"] += 1; k["m2"] = round(k["m2"] + (e["m2"] or 0), 3); k["ohne_entscheidung"] += 0 if e["entschieden"] else 1
    R = dict(werkzeug="tools/rot_inventar.py", version=1, objekt=objekt, lauf=lauf, lauf_start=lauf_start, zeit=dt.datetime.now().isoformat(timespec="seconds"),
             tol_m=tol_m, quellen=dict(audit=audit, json_frisch=frisch, json_veraltet=alt, bericht=bericht if abschnitt else None, log=log,
                                       typen_rang=sorted(typen)),
             n_rot=len(E), n_ohne_entscheidung=len(ohne_e), n_zustandswechsel=sum(1 for e in E if e["zustandswechsel"]), n_klassen=len(kl),
             n_klassen_ohne_entscheidung=sum(1 for k in kl.values() if k["ohne_entscheidung"]),
             tore_ohne_rot_feld=ohne, klassen=kl, eintraege=E, zuordnungshilfe=zuordnungshilfe(E, BF),
             n_hinweise=len(HW), hinweise=[dict(typ=h["typ"], subjekt=h["subjekt"], text=h["text"][:200], quelle=h["quelle"], grund=h["hinweis_grund"]) for h in HW])      # TOR77: nicht rot, aber sichtbar
    R["zeile"] = f"ROT-INVENTAR: {R['n_rot']} rot, ohne Entscheidung {R['n_ohne_entscheidung']}, Zustandswechsel {R['n_zustandswechsel']}"
    if gedaechtnis is True:                                                  # 'lesen' (Teilbau/Kurzkette, M2): Vorlauf/Alter aus dem Gedaechtnis, aber nichts eintragen
        _schreiben(gp, G)
        ld = os.path.join(daten, objekt, "laeufe", re.sub(r"[^A-Za-z0-9_.-]", "_", lauf))
        _schreiben(os.path.join(ld, "rot_inventar.json"), R)
        if abschnitt: _schreiben(os.path.join(ld, "gesamtkette_bericht_lauf.json"), dict({k: v for k, v in B.items() if k != "schritte"}, schritte=abschnitt))
    return R


def vorschlag(R):
    """--eintragen-vorschlag: neue Befunde je Klasse ohne Entscheidung (kennungen[] gefuellt) + Zuordnungshilfe. Wird NICHT eingetragen."""
    je = {}
    for e in R["eintraege"]:
        if not e["entschieden"]: je.setdefault(e["klasse"], []).append(e)
    neu = [dict(quelle="tor", objekt=R["objekt"], kennungen=sorted({e["kennung"] for e in L}),
                text=f"{k} ({len(L)} rot, Lauf {R['lauf']}; {', '.join(sorted({w for e in L for w in e['zustandswechsel']})) or 'dauerrot'}, Alter bis {max(e['alter_laeufe'] for e in L)} Laeufe): {L[0]['text']}")
           for k, L in je.items()]
    return dict(hinweis="NUR VORSCHLAG - eintragen nach Pruefung mit tools/befund_status.py (kennungen[] von Hand uebernehmen); rot_inventar.py schreibt nie in befunde_status.json",
                lauf=R["lauf"], neue_befunde=neu, zuordnungshilfe=R["zuordnungshilfe"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("objekt"); ap.add_argument("--lauf"); ap.add_argument("--start", help="LAUF_START-Zeit 'YYYY-MM-DD HH:MM:SS' (Standard: letzter im Bericht)")
    ap.add_argument("--audit"); ap.add_argument("--bericht"); ap.add_argument("--log"); ap.add_argument("--befunde"); ap.add_argument("--daten")
    ap.add_argument("--tol-m", type=float, default=0.5, help="Ortsabgleich der Kennungen in m (Plan M1: 0,5 m; Rundung auf 1 m wanderte z 13,7 vs 13,3)")
    ap.add_argument("--aus", help="Ausgabe statt <audit>/rot_inventar.json"); ap.add_argument("--eintragen-vorschlag", metavar="DATEI")
    ap.add_argument("--kurz", action="store_true", help="nur die Kopfzeilen (Liste steht im JSON)")
    a = ap.parse_args(argv)
    try:
        R = inventar(a.objekt, a.lauf, a.start, a.audit, a.bericht, a.log, a.befunde, a.daten, a.tol_m)
        aus = a.aus or os.path.join(a.audit or os.path.join(objekt_dir(a.objekt), "audit"), "rot_inventar.json")
        _schreiben(aus, R)
        if a.eintragen_vorschlag: _schreiben(a.eintragen_vorschlag, vorschlag(R))
    except (OSError, ValueError, PermissionError) as e:
        print(f"ROT-INVENTAR FEHLER: {type(e).__name__}: {e}"); return 2
    print(R["zeile"])
    print(f"ROT-KLASSEN: {R['n_klassen']} Klassen, ohne Entscheidung {R['n_klassen_ohne_entscheidung']}; Tore ohne Rot-Feld: {', '.join(R['tore_ohne_rot_feld']) or 'keine'}; "
          f"Quellen: {len(R['quellen']['json_frisch'])} JSON dieses Laufs ({len(R['quellen']['json_veraltet'])} veraltet, nicht gezaehlt), "
          f"Bericht {'ja' if R['quellen']['bericht'] else 'nein'}, Log {R['quellen']['log'] or 'nein'}; JSON: {aus}")
    if R["zuordnungshilfe"]:
        print(f"ZUORDNUNGSHILFE: {len(R['zuordnungshilfe'])} alte Befunde ohne kennungen[] haben Kandidaten ({', '.join(z['befund'] for z in R['zuordnungshilfe'])}) - "
              f"Vorschlag mit --eintragen-vorschlag, nichts wird eingetragen")
        for z in R["zuordnungshilfe"]:
            if z.get("widerspruch"):
                print(f"ZUORDNUNGSHILFE WIDERSPRUCH: {z['befund']} {z['status']}, rot weiter an {', '.join(k['kennung'] for k in z['kandidaten'])} - {z['hinweis']}")
    if not a.kurz:
        for e in R["eintraege"]:
            if not e["entschieden"]: print(zeile_eintrag(e))
    return 3 if R["n_ohne_entscheidung"] else 0


if __name__ == "__main__":
    sys.exit(main())
