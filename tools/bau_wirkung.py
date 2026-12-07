#!/usr/bin/env python3
"""bau_wirkung.py - BAU-WIRKUNG nach JEDER Bau-Stufe der Gesamtkette (bauen_abnehmen.sh ohne --nur-pruefen): hat der Bau wirklich ein neues, plausibles STL geschrieben?
Verwandt/Vorlaeufer: tools/kette_beleg.py stl_pruefen (STL frisch + > 0 Dreiecke, in bauen_abnehmen.sh; 1122u), gesamtkette 'bauen_stl' (nur Notiz, kein Abbruch),
tools/code_stand.py (Code-Stand fein), tools/kette_preflight.py (GENERATOR_FEHLT vor dem Lauf).

WARUM (Analyse 25.11.2026): 1122ze rechnete 4,5 h am STL des Vorlaufs (Generator fehlte, alle Bauten rc 2 nach 0 s, Notiz 'bauen_stl' rot, Kette lief weiter);
konvergenz.jsonl zeigte STL-Hash zd = ze = 1e16acb1162c - niemand wertete das rot. 1122u: leeres STL (84 Byte) mit rc 0. Jede dieser Lagen ist SOFORT nach dem Bau
erkennbar; weiterrechnen misst nur ein falsches Modell.
ROT (-> gesamtkette bricht ab, Zeile 'FEHLER BAU_WIRKUNG <stufe>: ...'):
  R1 STL fehlt, unlesbar oder 0 Dreiecke.
  R2 STL seit dem Start dieser Bau-Stufe NICHT neu geschrieben (Generator lief nicht / brach ab).
  R3 STL kleiner als MIN_ANTEIL x Bezugsgroesse; Bezug = Median der letzten VERLAUF_N angenommenen Groessen DIESER Bau-Stufe in frueheren Laeufen (Stand-Datei;
     ohne Verlauf kein R3 - 'bauen' (Massenmodell) ist viel kleiner als das Endmodell des Vorlaufs). Ein Bruchteil des Vorlaufs derselben Stufe ist kein Umbau, sondern
     ein zerfallener Bau (Generator-Ausnahme mit Teilmodell, leere Gruppen).
  R4 STL-Inhalt (sha1) UND Begleitausgaben (elemente.json, seit 04.12.) gleich dem letzten Lauf DIESER Bau-Stufe, obwohl der CODE-STAND des Generators (Generator-Datei + benutzter Teil seiner tools-Importe,
     code_stand fein, Kommentare nicht gezaehlt) sich geaendert hat -> der neue Code wirkt nicht (Fall zd = ze).
Stand: <daten>/bau_wirkung.json {stufe: {sha, groesse, generator_fingerabdruck, zeit, groessen[...]}} - nur angenommene Bauten werden eingetragen. Schluessel
bewusst OHNE 'code'/'stand' und Dateiname nicht *stand.json: tools/ketten_probe.py marken verstellt Code-Staende (Szenario 2, Cache-Probe) - hier ist es kein Cache,
sondern ein Tor; verstellt wuerde R4 bei unveraendertem Generator falsch rot.
Test: tools/test_bau_wirkung.py. Python: nur Standardbibliothek."""
import os, io, re, sys, json, time, hashlib, tokenize, statistics

T = os.path.dirname(os.path.abspath(__file__))
MIN_ANTEIL = 0.25        # Klasse B, Register tools/schwellen_register.json
VERLAUF_N = 5            # angenommene Groessen je Stufe fuer den Median-Bezug


def _sha(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:12]


def _ohne_kommentare(q):
    """Quelltext ohne Kommentare (Zeilen bleiben erhalten); bei Tokenfehler unveraendert."""
    try:
        z = q.splitlines(keepends=True)
        for t in tokenize.generate_tokens(io.StringIO(q).readline):
            if t.type == tokenize.COMMENT:
                (r, c0), (_, c1) = t.start, t.end; s = z[r - 1]; z[r - 1] = s[:c0] + s[c1:]
        return "".join(z)
    except (tokenize.TokenError, IndentationError, SyntaxError): return q


def generator_datei(root, obj, ziel):
    for t in str(obj.get("generator") or "").split():
        if t.endswith(".py"): return os.path.join(root, t)
    return os.path.join(root, "modelle", f"{ziel}_gen.py")


def code_stand_generator(gen, wurzel):
    """Code-Stand des Generators: Generator-Datei (ohne Kommentare) + Hilfsmodule aus <wurzel> mit dem nachweislich benutzten Teil (code_stand fein),
    ebenfalls ohne Kommentare. Fehlt der Generator: 'fehlt'."""
    if not os.path.isfile(gen): return "fehlt"
    sys.path.insert(0, wurzel); import ast, code_stand as CS
    h = hashlib.sha1()
    for p in CS.dateien(gen, wurzel=wurzel):
        if p.endswith("_cache.py") and os.path.abspath(p) != os.path.abspath(gen): continue   # 07.12.2026 main1207c: Cache-Module aendern die Gestalt nie (Schluessel-Fix = R4-Fehlalarm)
        q = _ohne_kommentare(open(p, encoding="utf-8", errors="replace").read()); h.update(os.path.basename(p).encode() + b"\0")
        if os.path.abspath(p) == os.path.abspath(gen): h.update(q.encode()); continue
        m = os.path.basename(p)[:-3]; benutzt = set()
        for i in CS.dateien(gen, wurzel=wurzel):
            if i == p: continue
            n = CS.nutzung(i, m)
            if n is None: benutzt = None; break
            benutzt |= n
        teil = None
        if benutzt is not None:
            try: teil = CS._teil_stand_roh((q, ast.parse(q)), benutzt)
            except SyntaxError: teil = None
        h.update(teil[0] if teil else q.encode())
    return h.hexdigest()[:12]


def stl_dreiecke(p):
    sys.path.insert(0, T); import kette_beleg as KB
    return KB.stl_dreiecke(p)


def vorher(stl, gen, wurzel=T, begleit=None):
    """Zustand vor dem Bau: dict(stl, t0, groesse_vor, code_stand, begleit). begleit = weitere Generator-Ausgaben (z. B. modelle/<ziel>/elemente.json),
    die R4 mitvergleicht (04.12.2026, Lauf 1204e: TOR75-Fix aendert nur die Bauteilliste, STL absichtlich bytegleich -> R4 Fehlalarm)."""
    return dict(stl=stl, t0=time.time(), groesse_vor=os.path.getsize(stl) if os.path.isfile(stl) else 0, code_stand=code_stand_generator(gen, wurzel),
                begleit=list(begleit or []))


def _sha_begleit(pfade):
    """Gemeinsamer Fingerabdruck der vorhandenen Begleitausgaben; None ohne Begleitdatei."""
    da = [p for p in pfade if os.path.isfile(p)]
    if not da: return None
    return hashlib.sha1("|".join(f"{os.path.basename(p)}:{_sha(p)}" for p in sorted(da)).encode()).hexdigest()[:12]


def nachher(v, stufe, stand_pfad, merken=True):
    """-> Liste roter Befunde (leer = Bau wirkt). Angenommene Bauten werden in <stand_pfad> eingetragen (merken=False: nur pruefen)."""
    stl = v["stl"]; rot = []
    try: S = json.load(open(stand_pfad)) if os.path.isfile(stand_pfad) else {}
    except ValueError: S = {}
    alt = S.get(stufe) or {}
    if not os.path.isfile(stl): return [f"R1 {os.path.basename(stl)} fehlt nach dem Bau"]
    n = stl_dreiecke(stl); g = os.path.getsize(stl)
    if n <= 0: return [f"R1 {os.path.basename(stl)}: {'unlesbar/kaputt' if n < 0 else '0 Dreiecke (leeres Modell)'} ({g} Byte)"]
    if os.path.getmtime(stl) < v["t0"] - 2.0:
        rot.append(f"R2 {os.path.basename(stl)} wurde von dieser Bau-Stufe NICHT neu geschrieben (Stand {time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(stl)))}) - "
                   f"Generator lief nicht oder brach ab; alle Folgestufen wuerden das Modell eines frueheren Baus messen")
    gr = [x for x in (alt.get("groessen") or []) if x > 0]; bezug = statistics.median(gr) if gr else 0      # nur DIESELBE Stufe: 'bauen' (Massenmodell) ist viel kleiner als das Endmodell des Vorlaufs
    if bezug and g < MIN_ANTEIL * bezug:
        rot.append(f"R3 {os.path.basename(stl)} nur {g} Byte = {g / bezug:.0%} des Bezugs {bezug:.0f} Byte (Median der letzten {len(gr)} angenommenen Bauten dieser Stufe), Grenze {MIN_ANTEIL:.0%} - zerfallener Bau")
    sha = _sha(stl); sb = _sha_begleit(v.get("begleit") or [])
    fa = alt.get("generator_fingerabdruck")
    # R4 nur, wenn AUCH die Begleitausgaben (Bauteilliste) gleich sind: eine Code-Aenderung, die nur Bauteil-Bericht/Vektor-Elemente aendert, wirkt (1204e).
    # Alter Stand ohne Begleit-Fingerabdruck + jetzt Begleitdatei vorhanden = nicht vergleichbar -> kein R4 (einmalig nach Umstellung; R1-R3 gelten weiter).
    if alt.get("sha") == sha and fa and v["code_stand"] not in ("fehlt", fa) and alt.get("sha_begleit") == sb:
        rot.append(f"R4 STL-Inhalt {sha} gleich dem letzten Lauf dieser Stufe ({alt.get('zeit')}), aber Code-Stand des Generators {fa} -> {v['code_stand']} - "
                   f"der neue Code wirkt nicht (Fall 1122zd = 1122ze)")
    if not rot and merken:
        S[stufe] = dict(sha=sha, sha_begleit=sb, groesse=g, dreiecke=n, generator_fingerabdruck=v["code_stand"], zeit=time.strftime("%Y-%m-%d %H:%M:%S"), groessen=(gr + [g])[-VERLAUF_N:])
        try:
            sys.path.insert(0, T); __import__("json_sicher").schreiben(stand_pfad, S)
        except Exception: json.dump(S, open(stand_pfad, "w"), indent=1)
    return rot


if __name__ == "__main__": print(__doc__); sys.exit(0)
