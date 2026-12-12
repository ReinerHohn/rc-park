#!/usr/bin/env python3
"""flecken_rangliste.py - RANGLISTE DER FINDER-FLECKEN JE SEITE x HOEHENBAND + URSACHE (welche Kettenstufe hat dort die Gestalt entschieden) (12.12.2026).
Synonyme: Fleck-Rangliste, Flecken je Wand, Hoehenband, Ursachenstufe, Fleck zur Ursache, welche Stufe entschied, Stufenurteil je Wand, Arbeitsliste nach Sichtbarkeit.
Verwandt: tools/abweichungsfinder.py (Flecken + Zonenliste 'abdeckung', bauteil_beschriftung), tools/rot_inventar.py (rote Meldungen je Lauf),
tools/befund_status.py (Entscheidung je Befund), tools/tiefenprobe_flecken.py (Nachprobe je Fleck), tools/lauf_kurz.py (zeigt die Top 5).

Aufruf:  python3 -I tools/flecken_rangliste.py <objekt-ordner> [--liste <abweichungen_liste.json>] [--lauf <kurz_ordner>] [--json <aus.json>]
                [--band_min_m 3.0] [--top 10]
  <objekt-ordner> = modelle/<obj> (elemente.json, objekt.json, audit/, relief/). Ohne --liste: <objekt>/audit/abweichungen_liste.json.
  --lauf: Laufordner mit kurzkette.log + daten/gesamtkette.log + daten/stufen_befehle.jsonl (Standard: <objekt>/../../.. bzw. daten_dir(obj)).
  Ausgabe: <objekt>/audit/flecken_rangliste.json (bzw. --json) + hoechstens ~15 Konsolenzeilen. NUR LESEN, keine GPU, Sekunden.
  rc 0 = geschrieben; rc 2 = Eingabe fehlt/unlesbar (Finder-Liste ohne 'befunde', elemente.json fehlt) - laut, nie still.

WARUM: Der Finder liefert Flecken (Arbeitsliste, CLAUDE.md METHODE), aber (a) keine Rangfolge je Wandbereich und (b) keinen Weg vom Fleck zur URSACHE.
OBERSTE REGEL: dieses Werkzeug baut nichts und bewertet keine Gestalt neu - es ordnet nur vorhandene Befunde und zitiert vorhandene Stufenurteile.

1. RANGLISTE: Gruppe = Seite (Feld 'seite' des Befunds, Finder-Konvention) x Hoehenband (z = mitte[2]).
   HOEHENBAENDER aus den Daten: Kanten = z0/z1 aller Finder-Zonen ('abdeckung', ohne lage_unbekannt) -> gierig zusammengefasst, bis ein Band
   >= band_min_m hoch ist; Bandgrenzen liegen so auf echten Bauteilkanten (Gesims, Fensterbank, Ortsteinlage), nicht auf einem festen Raster.
   ANNAHME: band_min_m 3,0 m ~ eine Geschosshoehe (Parameter --band_min_m); ohne Zonen gleich breite Baender dieser Hoehe.
   KENNZAHL K = Summe 'schwere' der Modellflecken der Gruppe. Begruendung: 'schwere' ist die Sichtbarkeits-Gewichtung des Finders selbst (Abweichung x
   Flaeche x Fotoanteil, beim Zerlegen flaechenanteilig erhalten); ihre Summe ist die Konvergenz-Messgroesse der Auto-Schleife (CLAUDE.md METHODE),
   also ist K genau der Anteil dieser Gruppe daran. Flaeche (m2) und Anzahl stehen daneben, gehen aber nicht ein (sonst doppelt gezaehlt).
   SCHEINFLECKEN: klasse != 'modell' (ungeprueft, fremdobjekt, ...) werden je Gruppe getrennt gezaehlt (n_schein + Klassen), nie in K. Ohne Feld
   'klasse' gilt der Befund als Modellfleck.
2. URSACHE je Gruppe: Kandidaten = Bauteile (elemente.json + Finder-Zonen anderer Herkunft wie fenster_bau.json/koerper_auto) ueber
   (a) bauteil/bauteile des Befunds (Gewicht 1,0 erstes / 0,5 weitere; x 0,5 wenn bauteil_vermerk 'Grundriss-Scheibe'/'unsicher'),
   (b) LAGE: gleiche Seite UND z-Bereich enthaelt die Befundhoehe (+-0,5 m); Gewicht 0,3 x min(1, Bandhoehe / Bauteilhoehe) - ganze Wand zaehlt
       schwach, ein Bauteil in Bandgroesse voll. Seite eines Bauteils: Zonenmitte (Finder-Rahmen, Mitte = Modellmitte der Liste) oder ueber seine
       Wand-Kennungen (fNN/wNN) -> Mehrheit der Seiten aus Befunden/Zonen derselben Wand (gelernt aus dem Lauf, keine Tabelle).
   Punkte = Summe schwere x Gewicht. ENTSCHEIDENDE STUFE = Kandidat mit den meisten Punkten; Werkzeug aus 'quelle' (tools/<x>.py oder Modulname,
   der als tools/<x>.py existiert), dazu bauweise / verworfen / hinweis.
   STUFENURTEIL fuer genau diese Wand (fNN/wNN des Bauteils): (1) Logzeile der Stufe, die tools/<x>.py aufrief (daten/gesamtkette.log Block
   '=== <stufe>', kurzkette.log), Zeile mit der Wandkennung; (2) Feld einer Datei des Werkzeugs (audit/relief/*.json, Name enthaelt den Werkzeugnamen
   oder Kopf 'quelle'/'werkzeug' nennt ihn): Knoten mit id/fassade/wand/name = Wand, Feld urteil/grund/status/uebernommen/... woertlich + Pfad.
   Nichts gefunden -> 'URSACHE UNBEKANNT: <was fehlt>' (laut, nie geraten). Gruppe ohne jeden Kandidaten -> 'kein Bauteil - Formauftrag'.
3. Kopf der Ausgabe: stl_sha1 + finder_version aus der Liste, liste_sha1/elemente_sha1/werkzeug_sha1 = sha1 des INHALTS (Frische per Inhalt, nicht mtime).
"""
import argparse, glob, hashlib, json, os, re, sys, time

T = os.path.dirname(os.path.abspath(__file__))
WAND_RE = re.compile(r"(?<![A-Za-z0-9])([fw]\d\d)(?![0-9])")
Z_RE = re.compile(r"\bz\s*(-?\d+(?:[.,]\d+)?)\s*(?:\.\.|-|bis)\s*(-?\d+(?:[.,]\d+)?)")
ZONE_Z_RE = re.compile(r"_z(-?\d+)-(\d+)\b")
URTEIL_FELDER = ("urteil", "grund", "status", "uebernommen", "entscheidung", "ergebnis", "verworfen", "tor", "bestanden", "zeile", "rc", "hinweis")
URTEIL_WORT = re.compile(r"verworfen|ROT|nicht gebaut|BELEGT|KEIN URTEIL|bestanden|ANNAHME|gruen|GRUEN|strittig|uebernommen|fehlt|UNGEPRUEFT|VARIANTE", re.I)
UNSICHER_RE = re.compile(r"Grundriss-Scheibe|unsicher", re.I)
LAGE_TOL_M = 0.5
DATEI_MAX_B = 4_000_000                                # groessere JSON (Finder-Liste ~1 MB ist ausgeschlossen) nicht laden - im Kopf gezaehlt


def sha1_datei(p, n=16):
    try: return hashlib.sha1(open(p, "rb").read()).hexdigest()[:n]
    except OSError: return None


def seite_von(nx, ny, konv):
    """Wie tools/fotokanten_tor.seite_von (dort numpy-Umfeld; hier Standardbibliothek) - dieselbe Regel wie die Befund-Seite des Finders."""
    if abs(nx) >= abs(ny): return konv.get("+x" if nx >= 0 else "-x", "+x" if nx >= 0 else "-x")
    return konv.get("+y" if ny >= 0 else "-y", "+y" if ny >= 0 else "-y")


def kuerzen(s, n=160):
    s = " ".join(str(s).split()); return s if len(s) <= n else s[:n - 1] + "…"


def _f(x):
    return float(str(x).replace(",", "."))


def werkzeug_stamm(texte, tools_dir=T):
    """Werkzeugname (ohne .py) aus quelle/herkunft/gestalt_quelle: zuerst 'tools/<x>.py', dann jedes Wort, das als tools/<x>.py existiert."""
    for t in texte:
        m = re.search(r"tools/([A-Za-z0-9_]+)\.py", str(t or ""))
        if m: return m.group(1)
    for t in texte:
        for w in re.findall(r"[a-z][a-z0-9_]{3,}", str(t or "")):
            if os.path.exists(os.path.join(tools_dir, w + ".py")): return w
    return None


def z_bereich(e, zone=None):
    if zone and zone.get("z") and not zone.get("lage_unbekannt"): return float(zone["z"][0]), float(zone["z"][1])
    if isinstance(e, dict):
        if isinstance(e.get("z0"), (int, float)) and isinstance(e.get("z1"), (int, float)): return float(e["z0"]), float(e["z1"])
        m = Z_RE.search(str(e.get("element") or ""))
        if m:
            a, b = _f(m.group(1)), _f(m.group(2)); return min(a, b), max(a, b)
    if zone:
        m = ZONE_Z_RE.search(str(zone.get("element") or ""))
        if m: return int(m.group(1)) / 10.0, int(m.group(2)) / 10.0
    return None


def waende_von(*texte):
    s = set()
    for t in texte:
        if isinstance(t, dict): t = json.dumps(t, ensure_ascii=False)
        s.update(WAND_RE.findall(str(t or "")))
    return sorted(s)


def modellmitte(abd, befunde):
    """Mitte, gegen die der Finder 'seite' bildet: Zonen mit lage_unbekannt tragen genau diese Modellmitte (abweichungsfinder.abdeckung mitte_m).
    Sonst ANNAHME: Mitte des Befund-Kastens aller Flecken."""
    for z in abd:
        if z.get("lage_unbekannt") and z.get("mitte"): return list(z["mitte"][:2]), "Finder-Zone lage_unbekannt (Modellmitte)"
    P = [b["mitte"] for b in befunde if b.get("mitte")]
    if not P: return None, "keine"
    return [0.5 * (min(p[0] for p in P) + max(p[0] for p in P)), 0.5 * (min(p[1] for p in P) + max(p[1] for p in P))], \
        "ANNAHME: Mitte des Kastens aller Befundmitten (keine lage_unbekannt-Zone)"


def baender(abd, befunde, band_min_m):
    kanten = sorted({round(float(v), 2) for z in abd if not z.get("lage_unbekannt") and z.get("z") for v in z["z"][:2]})
    zs = [float(b["mitte"][2]) for b in befunde if b.get("mitte")]
    lo = min(kanten[:1] + zs + [0.0]); hi = max(kanten[-1:] + zs + [lo + band_min_m])
    if not kanten:                                                       # ohne Zonen: gleich breite Baender (ANNAHME band_min_m)
        kanten = [lo + i * band_min_m for i in range(1, int((hi - lo) / band_min_m) + 1)]
    B, a = [], lo
    for k in kanten:
        if k >= a + band_min_m and k < hi: B.append([round(a, 2), round(k, 2)]); a = k
    if B and hi - a < 0.5 * band_min_m: B[-1][1] = round(hi + 1e-6, 2)      # kurzer Rest an das letzte Band
    else: B.append([round(a, 2), round(hi + 1e-6, 2)])
    return B


def band_von(z, B):
    for i, (a, b) in enumerate(B):
        if a - 1e-6 <= z <= b + 1e-6: return i
    return 0 if z < B[0][0] else len(B) - 1


def bauteile_aufbauen(E, abd, tools_dir=T):
    """Kandidaten: je Eintrag aus elemente.json (mit seiner Finder-Zone, falls es eine gibt) + jede Zone anderer Herkunft. -> dict name -> Bauteil."""
    zone_je_idx, zonen = {}, {}
    for z in abd:
        m = re.match(r"elemente\.json#(\d+)", str(z.get("herkunft") or ""))
        if m: zone_je_idx.setdefault(int(m.group(1)), z)
        zonen[z.get("element")] = z
    BT = {}
    for i, e in enumerate(E):
        if not isinstance(e, dict): continue
        z = zone_je_idx.get(i)
        nm = z["element"] if z else f"elemente.json#{i}"
        gq = e.get("gestalt_quelle") if isinstance(e.get("gestalt_quelle"), dict) else {}
        BT[nm] = dict(name=nm, idx=i, herkunft=f"elemente.json#{i}", text=str(e.get("element") or ""), quelle=str(e.get("quelle") or ""),
                      stamm=werkzeug_stamm([e.get("quelle"), gq.get("werkzeug")], tools_dir), bauweise=e.get("bauweise"), verworfen=e.get("verworfen"),
                      hinweis=e.get("hinweis"), z=z_bereich(e, z), waende=waende_von(e.get("element"), gq.get("fassade"), z and z.get("element")),
                      waende_quelle=waende_von(e.get("quelle")), zone=z)
    for nm, z in zonen.items():
        if nm in BT or re.match(r"elemente\.json#", str(z.get("herkunft") or "")): continue
        h = str(z.get("herkunft") or "")
        BT[nm] = dict(name=nm, idx=None, herkunft=h, text=h, quelle=h, stamm=werkzeug_stamm([h], tools_dir), bauweise=None, verworfen=None, hinweis=None,
                      z=z_bereich(None, z), waende=waende_von(nm, h), waende_quelle=[], zone=z)
    return BT


ECKE_VERHAELTNIS = 0.7      # Zone mit |dx|/|dy| beide gross (Gebaeudeecke) hat keine eindeutige Seite; 0,7 ~ Diagonale +-10 Grad. ANNAHME (kein Register)
MEHRHEIT = 2.0 / 3.0       # Wand -> Seite nur bei klarer Mehrheit der Stimmen; sonst unbestimmt (laut als None im Kopf, nie geraten)


def zone_seite(z, mitte, konv, min_abstand_m=1.0):
    if not z or z.get("lage_unbekannt") or z.get("lage") or not z.get("mitte") or mitte is None: return None
    dx, dy = z["mitte"][0] - mitte[0], z["mitte"][1] - mitte[1]
    if max(abs(dx), abs(dy)) < min_abstand_m: return None                 # Zone um die Mitte (ganze Wandflaeche/Grundriss-Scheibe): Seite unbestimmt
    if min(abs(dx), abs(dy)) > ECKE_VERHAELTNIS * max(abs(dx), abs(dy)): return None   # Eckbauteil: zwei Seiten
    return seite_von(dx, dy, konv)


def wand_seiten(BT, befunde, mitte, konv):
    """Seite je Wandkennung, gelernt aus diesem Lauf (keine Tabelle): Stimmen aus Modellbefunden (Seite des Finders) an Bauteilen dieser Wand
    (ohne 'Grundriss-Scheibe'-Beschriftung) + Zonen mit eindeutiger Lage; Seite nur bei Mehrheit >= MEHRHEIT. Eine wNN, die ein Element zusammen
    mit genau einer fNN nennt ('Fassade w01 ... (Fassade f00)'), erbt deren Seite (Verweis schlaegt Stimmen: Eckbauteile stimmen fuer zwei Seiten)."""
    st, ln = {}, {}
    def stimme(w, s):
        if s and s != "Innen": st.setdefault(w, {}); st[w][s] = st[w].get(s, 0) + 1
    for b in befunde:
        for n in b.get("bauteile") or ([b["bauteil"]] if b.get("bauteil") else []):
            if UNSICHER_RE.search(str(b.get("bauteil_vermerk") or "")): continue
            for w in (BT.get(n) or {}).get("waende") or []: stimme(w, b.get("seite"))
    for bt in BT.values():
        s = zone_seite(bt["zone"], mitte, konv)
        for w in bt["waende"]: stimme(w, s)
        fs = sorted({w for w in bt["waende"] + bt.get("waende_quelle", []) if w.startswith("f")})
        if len(fs) == 1:
            for w in bt["waende"]:
                if w.startswith("w"): ln.setdefault(w, {}); ln[w][fs[0]] = ln[w].get(fs[0], 0) + 1
    out = {}
    for w, v in st.items():
        s, n = max(v.items(), key=lambda kv: kv[1])
        if n >= MEHRHEIT * sum(v.values()): out[w] = s
    for w, v in ln.items():
        f = max(v.items(), key=lambda kv: kv[1])[0]
        if f in out: out[w] = out[f]; st[w] = dict(st.get(w) or {}, verweis=f)
    return out, st


def bauteil_seite(bt, ws, mitte, konv):
    s = zone_seite(bt["zone"], mitte, konv)
    if s: return s
    ss = {ws[w] for w in bt["waende"] if w in ws}
    return ss.pop() if len(ss) == 1 else None


# ------------------------------------------------------------------ Urteilsquellen
def log_bloecke(lauf):
    """Stufenbloecke aus daten/gesamtkette.log ('=== <stufe>') und kurzkette.log ('[hh:mm:ss] <stufe>: <befehl>' + eingerueckte Zeilen),
    Werkzeug je Stufe aus kurzkette.log-Befehl bzw. daten/stufen_befehle.jsonl. -> (Liste (pfad, stufe, [(nr, zeile)]), stufe->werkzeuge, gelesen)"""
    werk, bl, gelesen = {}, [], []
    if not lauf: return bl, werk, gelesen
    dd = os.path.join(lauf, "daten") if os.path.isdir(os.path.join(lauf, "daten")) else lauf      # Kurzlauf: <lauf>/daten; voller Lauf: daten_dir(obj)
    sb = os.path.join(dd, "stufen_befehle.jsonl")
    if os.path.exists(sb):
        gelesen.append(sb)
        for z in open(sb, errors="replace"):
            try: d = json.loads(z)
            except ValueError: continue
            st = str(d.get("schluessel") or "").split("#")[0]
            werk.setdefault(st, set()).update(re.findall(r"([A-Za-z0-9_]+)\.py", " ".join(map(str, d.get("argv") or []))))
    for p, kopf in ((os.path.join(dd, "gesamtkette.log"),re.compile(r"^=== (\S+)\s")),
                    (os.path.join(lauf, "kurzkette.log"), re.compile(r"^\[\d\d:\d\d:\d\d\] ([A-Za-z0-9_]+): (.*)$"))):
        if not os.path.exists(p): continue
        gelesen.append(p); akt = None
        for nr, z in enumerate(open(p, errors="replace"), 1):
            z = z.rstrip("\n"); m = kopf.match(z)
            if m:
                akt = (os.path.relpath(p, lauf), m.group(1), []); bl.append(akt)
                if m.lastindex and m.lastindex >= 2: werk.setdefault(m.group(1), set()).update(re.findall(r"([A-Za-z0-9_]+)\.py", m.group(2)))
            elif akt is not None: akt[2].append((nr, z))
    return bl, werk, gelesen


def stand_log(lauf, waende_alle):
    """Rueckfall fuer EINGEFRORENE Stufen eines Kurzlaufs: Log des Eingabe-Stands (kurzkette_ergebnis.json 'stand' -> stand.json 'daten' ->
    gesamtkette.log + stufen_befehle.jsonl), je Stufe nur der LETZTE Block bis zum Laufende des Stands, nur Zeilen mit einer Wandkennung.
    Ehrlich markiert: aelterer Lauf - die Gestalt kann seither durch Kurzlaeufe fortgeschrieben sein. -> (Bloecke, stufe->werkzeuge, gelesen)"""
    try:
        st = json.load(open(os.path.join(lauf, "kurzkette_ergebnis.json"))).get("stand")
        S = json.load(open(os.path.join(st, "stand.json"))); dd = S.get("daten")
    except (OSError, ValueError, TypeError, AttributeError): return [], {}, []
    gl, sb = os.path.join(dd or "", "gesamtkette.log"), os.path.join(dd or "", "stufen_befehle.jsonl")
    if not dd or not os.path.exists(gl): return [], {}, []
    werk = {}
    if os.path.exists(sb):
        for z in open(sb, errors="replace"):
            try: d = json.loads(z)
            except ValueError: continue
            werk.setdefault(str(d.get("schluessel") or "").split("#")[0], set()).update(re.findall(r"([A-Za-z0-9_]+)\.py", " ".join(map(str, d.get("argv") or []))))
    ende = str(S.get("lauf_ende") or "9999")
    rx = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(sorted(set(waende_alle)) or ["f99"]) + r")(?![0-9])")
    kopf = re.compile(r"^=== (\S+)\s+\[([^\]]+)\]"); letzte, akt = {}, None
    for nr, z in enumerate(open(gl, errors="replace"), 1):
        if z.startswith("=== "):
            m = kopf.match(z)
            if m and m.group(2) <= ende: akt = (gl + f" (Stand, Block {m.group(2)})", m.group(1), []); letzte[m.group(1)] = akt
            else: akt = None
        elif akt is not None and rx.search(z): akt[2].append((nr, z.rstrip("\n")[:600]))
    return list(letzte.values()), werk, [gl]


def json_dateien(od, ausschluss):
    L = []
    for p in sorted(glob.glob(os.path.join(od, "audit", "*.json")) + glob.glob(os.path.join(od, "relief", "*.json")) + glob.glob(os.path.join(od, "*.json"))):
        b = os.path.basename(p)
        if b in ausschluss or b.startswith("abweichungen") or b.endswith(".frische.json"): continue
        L.append(p)
    return L


class Dateien:
    """Faule JSON-Ablage: Kopf 'quelle'/'werkzeug' je Datei, Inhalt nur einmal geladen."""
    def __init__(self, pfade):
        self.pfade, self.cache, self.zu_gross = pfade, {}, []
    def laden(self, p):
        if p not in self.cache:
            try:
                if os.path.getsize(p) > DATEI_MAX_B: self.zu_gross.append(p); self.cache[p] = None
                else: self.cache[p] = json.load(open(p))
            except (OSError, ValueError): self.cache[p] = None
        return self.cache[p]
    def zum_werkzeug(self, stamm):
        out = []
        for p in self.pfade:
            b = os.path.basename(p)
            if stamm in b or (len(stamm) > 6 and stamm.split("_")[0] in b and len(stamm.split("_")[0]) > 5):
                out.append(p); continue
            d = self.laden(p)
            if isinstance(d, dict) and stamm in str(d.get("quelle") or "")[:200] + str(d.get("werkzeug") or "")[:200]: out.append(p)
        return out


def _wand_knoten(d, w, pfad=""):
    """Knoten, die zur Wand w gehoeren: dict mit id/fassade/wand/name == w (oder w_...), oder Schluessel == w (oder w_...)."""
    if isinstance(d, dict):
        for k in ("id", "fassade", "wand", "name", "seite"):
            v = d.get(k)
            if isinstance(v, str) and (v == w or v.startswith(w + "_")): yield pfad, d; break
        for k, v in d.items():
            if (k == w or k.startswith(w + "_")) and isinstance(v, (dict, list, str)): yield f"{pfad}.{k}", (v if isinstance(v, dict) else {"wert": v})
            elif isinstance(v, (dict, list)): yield from _wand_knoten(v, w, f"{pfad}.{k}")
    elif isinstance(d, list):
        for i, v in enumerate(d[:500]): yield from _wand_knoten(v, w, f"{pfad}[{i}]")


def _z_passt(k_, z):
    if not z or not isinstance(k_, dict): return True
    a, b = k_.get("z0"), k_.get("z1")
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)): return True
    return a <= z[1] + LAGE_TOL_M and b >= z[0] - LAGE_TOL_M


def _urteil_feld(kn, pf, tiefe=3, z=None):
    """Erstes Urteilsfeld im Wandknoten, sonst in seinen Kindern (Breitensuche bis 'tiefe'): z. B. kanten[1].tor. Kinder mit z0/z1 ausserhalb
    des z-Bereichs des Bauteils werden uebergangen (Ortsteine Wandanfang vs. Wandende)."""
    schicht = [(pf, kn)]
    for _ in range(tiefe + 1):
        naechste = []
        for p_, k_ in schicht:
            if isinstance(k_, dict):
                for f in URTEIL_FELDER + ("wert",):
                    v = k_.get(f)
                    if v not in (None, "", [], {}) and not isinstance(v, (dict, list)) or (f in ("tor", "verworfen") and v): return f"{p_}.{f}", v
                naechste += [(f"{p_}.{k}", v) for k, v in k_.items() if isinstance(v, (dict, list))]
            elif isinstance(k_, list): naechste += [(f"{p_}[{i}]", v) for i, v in enumerate(k_[:50]) if _z_passt(v, z)]
        schicht = naechste
    return None, None


def urteil_datei(D, od, stamm, waende, z=None):
    for p in D.zum_werkzeug(stamm):
        d = D.laden(p)
        if d is None: continue
        for w in waende:
            for pf, kn in _wand_knoten(d, w):
                f, v = _urteil_feld(kn, pf.lstrip("."), z=z)
                if f is None: continue
                return dict(art="datei", pfad=os.path.relpath(p, od), feld=f.lstrip("."), wand=w,
                            text=kuerzen(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False), 220))
    return None


def urteil_log(BL, werk, stamm, waende, art="log"):
    """Zeile mit der Wandkennung im Block einer Stufe, die tools/<stamm>.py aufrief; bevorzugt Zeilen mit Urteilswort, sonst die letzte."""
    stufen = {s for s, ws in werk.items() if stamm in ws}
    lief = False
    for p, st, zeilen in BL:
        if st not in stufen: continue
        lief = True
        for w in waende:
            rx = re.compile(r"(?<![A-Za-z0-9])" + w + r"(?![0-9])")
            tr = [(nr, z) for nr, z in zeilen if rx.search(z)]
            if not tr: continue
            nr, z = next(((n, z) for n, z in tr if URTEIL_WORT.search(z)), tr[-1])
            return dict(art=art, pfad=p, zeile=nr, stufe=st, wand=w, text=kuerzen(z.strip(), 220)), True
    return None, lief


def urteil_suchen(bt, BL, werk, D, od, waende_seite=(), SL=None):
    """Urteil der Stufe des Bauteils fuer seine Wand(e); Bauteil ohne fNN/wNN (Umgang, Laterne - umlaufend) -> Waende der Gruppenseite
    (gelernte Zuordnung wand_seiten). Reihenfolge: Log dieses Laufs, Datei des Werkzeugs, Stand-Log (eingefrorene Stufe). -> (urteil|None, fehltext|None)"""
    if not bt.get("stamm"): return None, f"URSACHE UNBEKANNT: Quelle nennt kein Werkzeug ({kuerzen(bt.get('quelle'), 70)})"
    waende = bt.get("waende") or sorted(waende_seite)
    if not waende: return None, f"URSACHE UNBEKANNT: Bauteil ohne Wandkennung fNN/wNN und Seite ohne gelernte Wand - Stufenurteil {bt['stamm']} nicht zuordenbar"
    u, lief = urteil_log(BL, werk, bt["stamm"], waende)
    if u: return u, None
    u = urteil_datei(D, od, bt["stamm"], waende, bt.get("z"))
    if u: return u, None
    lief_s = False
    if SL:
        u, lief_s = urteil_log(SL[0], SL[1], bt["stamm"], waende, art="log_stand")
        if u:
            u["hinweis"] = "aus dem Log des Eingabe-Stands (aelterer Lauf; Gestalt kann seither fortgeschrieben sein)"; return u, None
    nd = len(D.zum_werkzeug(bt["stamm"]))
    return None, (f"URSACHE UNBEKANNT: {bt['stamm']}.py - keine Logzeile zu {'/'.join(waende)} "
                  f"({'Stufe lief, Wand nicht genannt' if lief else 'Stufe lief in diesem Lauf nicht'}"
                  f"{'; Stand-Log: Stufe ohne Zeile zur Wand' if lief_s else ('; Stand-Log ohne diese Stufe' if SL else '; kein Stand-Log')}), "
                  f"kein Urteilsfeld in {nd} Datei(en) des Werkzeugs")


# ------------------------------------------------------------------ Hauptteil
def rangliste(od, liste=None, lauf=None, band_min_m=3.0, top=10, tools_dir=T):
    liste = liste or os.path.join(od, "audit", "abweichungen_liste.json")
    L = json.load(open(liste)); befunde = L.get("befunde")
    if not isinstance(befunde, list): raise ValueError(f"Finder-Liste ohne 'befunde': {liste}")
    ep = os.path.join(od, "elemente.json"); E = json.load(open(ep))
    if isinstance(E, dict): E = next((v for v in E.values() if isinstance(v, list)), [])
    try: obj = json.load(open(os.path.join(od, "objekt.json")))
    except (OSError, ValueError): obj = {}
    konv = {k: v for k, v in (obj.get("seiten_konvention") or {}).items() if k in ("+x", "-x", "+y", "-y")}
    abd = [z for z in (L.get("abdeckung") or []) if isinstance(z, dict)]
    mitte, mitte_q = modellmitte(abd, befunde)
    B = baender(abd, befunde, band_min_m)
    BT = bauteile_aufbauen(E, abd, tools_dir)
    ws, ws_st = wand_seiten(BT, [b for b in befunde if b.get("klasse", "modell") == "modell"], mitte, konv)
    for bt in BT.values(): bt["seite"] = bauteil_seite(bt, ws, mitte, konv)
    BL, werk, logs = log_bloecke(lauf)
    SL = stand_log(lauf, list(ws) + [w for bt in BT.values() for w in bt["waende"]]) if lauf else ([], {}, [])
    logs = logs + SL[2]
    D = Dateien(json_dateien(od, {"elemente.json", os.path.basename(liste), "flecken_rangliste.json"}))

    G = {}
    for b in befunde:
        if not b.get("mitte"): continue
        s = b.get("seite") or "?"
        if s == "Innen" and b.get("seite_aussen"): s = b["seite_aussen"]   # Finder: Fleck im Modellinneren, Aussenseite = Kamera-Seite (Treppendach 12.12.)
        bi = band_von(float(b["mitte"][2]), B)
        g = G.setdefault((s, bi), dict(seite=s, band=B[bi], K=0.0, n=0, flaeche_m2=0.0, n_schein=0, schein_klassen={}, befunde=[], schein=[], _p={}))
        kl = b.get("klasse", "modell")
        if kl != "modell":
            g["n_schein"] += 1; g["schein_klassen"][kl] = g["schein_klassen"].get(kl, 0) + 1; g["schein"].append(b.get("id")); continue
        sw = float(b.get("schwere") or 0.0); g["K"] += sw; g["n"] += 1; g["flaeche_m2"] += float(b.get("flaeche_m2") or 0.0); g["befunde"].append(b.get("id"))
        namen = b.get("bauteile") or ([b["bauteil"]] if b.get("bauteil") else [])
        f_uns = 0.5 if UNSICHER_RE.search(str(b.get("bauteil_vermerk") or "")) else 1.0
        for j, n in enumerate(namen):
            if n not in BT: continue
            f_s = 0.5 if BT[n]["seite"] and BT[n]["seite"] != s else 1.0           # Bauteil liegt nachweislich auf einer anderen Seite
            g["_p"][n] = g["_p"].get(n, 0.0) + sw * (1.0 if j == 0 else 0.5) * f_uns * f_s
        z = float(b["mitte"][2]); bh = B[bi][1] - B[bi][0]
        for n, bt in BT.items():
            if bt["seite"] != s or not bt["z"]: continue
            if bt["z"][0] - LAGE_TOL_M <= z <= bt["z"][1] + LAGE_TOL_M:
                g["_p"][n] = g["_p"].get(n, 0.0) + sw * 0.3 * min(1.0, bh / max(bt["z"][1] - bt["z"][0], 1e-3))
    gruppen = sorted(G.values(), key=lambda g: (-g["K"], -g["n"]))
    for r, g in enumerate(gruppen):
        kand = sorted(g.pop("_p").items(), key=lambda kv: -kv[1])
        g["K"] = round(g["K"], 3); g["flaeche_m2"] = round(g["flaeche_m2"], 3); g["rang"] = r + 1
        g["kandidaten"] = []
        for n, p in kand[:3]:
            bt = BT[n]
            g["kandidaten"].append(dict(bauteil=n, punkte=round(p, 3), herkunft=bt["herkunft"], werkzeug=bt["stamm"], quelle=kuerzen(bt["quelle"], 200),
                                        bauweise=bt["bauweise"], verworfen=bt["verworfen"], hinweis=kuerzen(bt["hinweis"], 200) if bt["hinweis"] else None,
                                        waende=bt["waende"], seite=bt["seite"], seite_passt=(bt["seite"] == g["seite"]) if bt["seite"] else None, z=bt["z"]))
        if g["n"] == 0:
            g["ursache"] = "nur Scheinflecken - keine Ursache gesucht"; g["urteil"] = None; continue
        if not kand:
            g["ursache"] = "kein Bauteil - Formauftrag"; g["urteil"] = None; continue
        if r < max(top, 10):
            u, fehl = urteil_suchen(BT[kand[0][0]], BL, werk, D, od, [w for w, s_ in ws.items() if s_ == g["seite"]], SL)
            g["urteil"] = u; g["ursache"] = (f"{BT[kand[0][0]]['stamm']}.py" if u else fehl)
        else:
            g["urteil"] = None; g["ursache"] = f"{BT[kand[0][0]]['stamm'] or '?'}.py (Urteil nur fuer die Top {max(top, 10)} gesucht)"
    kl = {}
    for b in befunde: kl[b.get("klasse", "modell")] = kl.get(b.get("klasse", "modell"), 0) + 1
    return dict(werkzeug="tools/flecken_rangliste.py", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), objekt=os.path.abspath(od), liste=os.path.abspath(liste),
                stl_sha1=L.get("stl_sha1"), finder_version=L.get("finder_version"), liste_sha1=sha1_datei(liste), elemente_sha1=sha1_datei(ep),
                werkzeug_sha1=sha1_datei(os.path.abspath(__file__)), band_min_m=band_min_m, baender=B, mitte=mitte, mitte_quelle=mitte_q,
                kennzahl="K = Summe schwere der Modellflecken (klasse == modell)", klassen=kl, wand_seiten=ws,
                wand_seiten_stimmen={w: v for w, v in ws_st.items()}, logs=logs, dateien_zu_gross=D.zu_gross, gruppen=gruppen)


def zeile(g, n=210):
    u = g.get("urteil")
    ut = (f"{'Stand-Log ' + u['stufe'] if u['art'] == 'log_stand' else u['pfad']}:{u.get('zeile', u.get('feld'))} {u['text']}" if u else "")
    k = (g.get("kandidaten") or [{}])[0]
    s = (f"#{g['rang']} {g['seite']} z {g['band'][0]:.1f}-{g['band'][1]:.1f}: K {g['K']:.2f} (n {g['n']}, {g['flaeche_m2']:.2f} m2"
         + (f", +{g['n_schein']} Schein" if g["n_schein"] else "") + f") <- {k.get('bauteil', '-')}"
         + (f" (liegt {k['seite']}!)" if k.get("seite_passt") is False else "") + f" [{k.get('bauweise') or '-'}] "
         + (f"{g['ursache']} | {ut}" if u else g["ursache"]))
    return kuerzen(s, n)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("objekt"); ap.add_argument("--liste"); ap.add_argument("--lauf"); ap.add_argument("--json")
    ap.add_argument("--band_min_m", type=float, default=3.0); ap.add_argument("--top", type=int, default=10)
    a = ap.parse_args(argv)
    od = os.path.abspath(a.objekt)
    lauf = a.lauf
    if lauf is None:
        k = os.path.abspath(os.path.join(od, "..", "..", ".."))
        if os.path.exists(os.path.join(k, "kurzkette.log")): lauf = k
        else:                                                                   # voller Lauf: Logs im Datenordner des Objekts
            sys.path.insert(0, T); from pfade import daten_dir
            dd = daten_dir(os.path.basename(od)); lauf = dd if os.path.exists(os.path.join(dd, "gesamtkette.log")) else None
    try: R = rangliste(od, a.liste, lauf, a.band_min_m, a.top)
    except (OSError, ValueError) as ex:
        print(f"FLECKEN-RANGLISTE FEHLER: {ex}", flush=True); return 2
    aus = a.json or os.path.join(od, "audit", "flecken_rangliste.json")
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True)
    json.dump(R, open(aus, "w"), indent=1, ensure_ascii=False)
    G = R["gruppen"]; topn = G[:a.top]
    konkret = sum(1 for g in topn if g.get("urteil")); unb = sum(1 for g in topn if str(g.get("ursache", "")).startswith("URSACHE UNBEKANNT"))
    form = sum(1 for g in topn if g.get("ursache") == "kein Bauteil - Formauftrag")
    print(f"FLECKEN-RANGLISTE: {R['klassen'].get('modell', 0)} Modellflecken in {sum(1 for g in G if g['n'])} Gruppen Seite x Band "
          f"({len(R['baender'])} Baender aus Zonenkanten, min {a.band_min_m} m), Schein getrennt {sum(g['n_schein'] for g in G)}; K = Summe Schwere", flush=True)
    for g in topn: print("  " + zeile(g), flush=True)
    arten = {}
    for g in topn:
        if g.get("urteil"): arten[g["urteil"]["art"]] = arten.get(g["urteil"]["art"], 0) + 1
    print(f"  Top {len(topn)}: Stufenurteil {konkret} ({', '.join(f'{k} {v}' for k, v in sorted(arten.items()))}), URSACHE UNBEKANNT {unb}, Formauftrag {form}"
          + (f"; LOG FEHLT (kein Laufordner) - nur Dateiurteile" if not R["logs"] else "") + f" -> {aus}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
