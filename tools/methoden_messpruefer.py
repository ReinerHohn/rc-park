#!/usr/bin/env python3
"""methoden_messpruefer.py - METHODENMAENGEL ZAEHLEN STATT VERMUTEN (08.12.2026, Methoden-Review: Mehr-Agenten-Review fand die Maengel nicht, die erst
Zaehlen / Hash-Vergleich / git sichtbar machten). Katalog: tools/methodenmaengel.json + Doku/projekt/pipeline/methodenmaengel_katalog.md.
Verwandt: tools/kette_urteil.py, tools/kurzkette.py, tools/abweichung_bilanz.py, tools/eingabe_zaehlung.py (Quellen der Messungen); Vorlaeufer: keiner (vorher Mehr-Agenten-Review per Workflow).

NUR LESEN UND ZAEHLEN: keine GPU, kein Kettenlauf, kein Schreiben ausser --json. Ein Detektor je KLASSE (nicht je Fall):
  eingabe_verlust       audit/eingabe_zaehlung.json (rote Ladestellen) + Log-Zeilen 'x von y Kameras/Fotos' + Grundmenge je Stelle gegen die groesste
                        registrierte Menge; fehlt die Zaehlung ganz -> 'ungezaehlt' (Verlust nicht messbar)
  veraltete_kopie       jede audit/*.json mit stl_sha1/stl_sha (oberste Ebene) gegen sha1 UND sha256 des echten STL; hoch, wenn die Datei den
                        Zeitstempel des Laufs traegt (getarnte Kopie), sonst mittel
  messgeraet_wechsel    <x>_version + 'werkzeug' im Ergebnis gegen die Funktion <x>_version() im Code des Laufs (AST-Auszug, gleiche Rechnung)
  messlatte_bewegt      zwischen zwei Laeufen: Nenner (N), Bauweise-Stand, Stufenzahl, finder_version, Stand-Ordner verschieden -> 'nicht vergleichbar'
  fix_nicht_in_stand    gebaute Befunde (tools/befunde_status.json, Commits im Beleg) bzw. --commits: Vorfahr des Pruefstands? (git merge-base
                        --is-ancestor); Code-Commit (tools/*.py) vs Beleg-Commit (nur Doku/JSON) getrennt; Lauf-Commit nach dem Fix ohne Fix = hoch
  tor_nur_rot           Lauf ohne Gewinn-Ausgang (kein urteil.json mit BESSER) + Tor-Werkzeuge ohne Gewinn-Wort im Code (Zusammenfassung)
  fehlalarm_inventur    git cherry <basis> <zweig> '+'-Commits, deren Betreff in <basis> schon steht (Historien-Neuschreibung)
  rauschband_fehlt      Tor-Ergebnis im Lauf ohne Feld rausch*/null* + Tor-Werkzeuge ohne Nullkontrolle im Code (Zusammenfassung)
  bericht_zahl_ungeprueft  Zahlen aus einem Bericht (BAUWEISE x/N, n Stufen, stl_sha1) gegen die Rohdateien der Laeufe; --behauptung datei::a.b==wert
  ressourcen_brach      Platte (Root > 90 %, rcdaten < Bedarf), Platz-/Verweigert-Zeilen im Laufprotokoll, Maschine idle (Last, GPU, keine Buchung)
                        waehrend Befunde offen sind
  quelle_falsch         Detektor liest falsche/alte Datei: Messpruefer-Quelltext nennt 'abweichungen.json' (Repo-Kopie) ausserhalb von finder_ausgabe()
  byte_gleich_bei_codewechsel  dieselbe Ergebnisdatei byte-gleich in >= 3 Laeufen, obwohl ihr Werkzeug (Feld werkzeug) in den Laeufen verschieden ist
  unerklaerte_aenderung Generischer Auffaenger: jede Ergebnisgroesse, die sich gegen den Vorlauf um mehr als ihr Rauschband aendert, ohne dass ein
                        Urteil (tools/kette_urteil.py -> <lauf>/urteil.json) eine Ursache nennt

Aufruf:
  python3 -I tools/methoden_messpruefer.py [--lauf DIR ...] [--pruefstand REF ...] [--commits ID=HASH ...] [--befunde tools/befunde_status.json]
        [--zweige Z ...] [--basis origin/main] [--bericht DATEI] [--behauptung "datei::a.b==wert" ...] [--ressourcen] [--nur k1,k2] [--json AUS]
  --lauf: Kurzketten-Ordner (kurzkette_ergebnis.json, repo/modelle/<ziel>/audit) oder ein audit-Ordner. Reihenfolge = zeitlich (fuer Vergleiche).
rc 0 = kein Befund 'hoch', 1 = mind. ein Befund 'hoch', 2 = nichts zu pruefen. Jede Zeile: 'MANGEL <klasse> [<schwere>] <ort>: <befund> | Beleg: <beleg>'.
Tests: tools/test_methoden_messpruefer.py (synthetische Attrappe je Klasse + Nullkontrolle), tools/test_methodenmaengel_abdeckung.py (Katalog)."""
import os, re, sys, json, ast, time, glob, hashlib, argparse, subprocess

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
SCHWEREN = ("hoch", "mittel", "niedrig", "info")
# Rauschbaender fuer unerklaerte_aenderung (Groesse -> (absolut, relativ)). Zaehlgroessen ohne Zufall: Band 0.
# Bestenliste: 2-cm-Lagekontrolle des Finders = 23 % neue Flecken (Doku/projekt/pipeline/finder_rueckblick_1208.md) -> ANNAHME 25 % relativ.
RAUSCHBAND = {"bauweise_neu": (0, 0), "bauweise_N": (0, 0), "rot_anzahl": (0, 0), "bestand_rueckschritte": (0, 0), "stufen": (0, 0),
              "bestenliste_rot": (2, 0.25), "bestenliste_laenge_m": (0, 0.25)}
EINGABE_SCHWELLE = 0.05          # wie eingabe_zaehlung.lade (Standard): > 5 % ohne Grund = rot
GEWINN_RE = re.compile(r"BESSER|GEWINN|Gewinn|gewinn|besser als|verbessert")
NULL_RE = re.compile(r"rausch|Rausch|RAUSCH|nullkontroll|Nullkontroll|NULLKONTROLL|null_kontroll|nullprobe|Nullprobe")
PLATZ_RE = re.compile(r"(platz_pruefen[^\n]{0,80}rc\s*3|VORAB VERWEIGERT|zu wenig Platz|No space left|Speicher voll|OOM|Out of memory)", re.I)


def B(klasse, schwere, ort, befund, beleg):
    assert schwere in SCHWEREN
    return dict(klasse=klasse, schwere=schwere, ort=str(ort), befund=befund, beleg=beleg)


def zeile(b): return f"MANGEL {b['klasse']} [{b['schwere']}] {b['ort']}: {b['befund']} | Beleg: {b['beleg']}"


def _lade(p):
    try: return json.load(open(p))
    except (OSError, ValueError): return None


def _git(repo, *args, timeout=60):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout


# ------------------------------------------------------------------ Lauf lesen
def lauf_lesen(d):
    """-> dict(name, dir, ergebnis, audit, repo, logs, start, stl, ziel). Kurzketten-Ordner oder blosser audit-Ordner."""
    d = os.path.abspath(d); E = _lade(os.path.join(d, "kurzkette_ergebnis.json"))
    if E is not None:
        ziel = E.get("ziel") or ""; repo = os.path.join(d, "repo")
        audit = os.path.join(repo, "modelle", ziel, "audit"); stl = os.path.join(repo, "modelle", "stl", f"{ziel}_1-87.stl")
        logs = [p for p in (os.path.join(d, "kurzkette.log"), os.path.join(d, "daten", "gesamtkette.log")) if os.path.isfile(p)]
    else:
        ziel = os.path.basename(os.path.dirname(d)); audit = d; repo = os.path.dirname(os.path.dirname(os.path.dirname(d)))
        stl = os.path.join(repo, "modelle", "stl", f"{ziel}_1-87.stl"); logs = sorted(glob.glob(os.path.join(d, "*.log")))
    m = re.search(r"(\d{8})_(\d{6})", os.path.basename(d)); start = None
    if m: start = time.mktime(time.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S"))
    elif E and E.get("zeit"):
        try: start = time.mktime(time.strptime(E["zeit"], "%Y-%m-%d %H:%M:%S")) - 60 * float(E.get("dauer_min") or 0)
        except ValueError: pass
    return dict(name=os.path.basename(d), dir=d, ergebnis=E or {}, audit=audit, repo=repo, logs=logs, start=start, stl=stl, ziel=ziel)


def finder_ausgabe(L):
    """Echte Finder-Ausgabe DIESES Laufs (nicht die getrackte Repo-Kopie audit/abweichungen.json vom 07.12.): <lauf>/finder/liste/abweichungen.json,
    sonst audit/abweichungen_liste.json; None = der Lauf hat den Finder nicht ausgefuehrt (dann bleibt nur die Kopie als Quelle)."""
    for p in (os.path.join(L["dir"], "finder", "liste", "abweichungen.json"), os.path.join(L["audit"], "abweichungen_liste.json")):
        if os.path.isfile(p): return p
    return None


def ergebnis_jsons(L, ordner=None):
    """Zu pruefende Ergebnis-JSON eines Laufs (Standard: audit/). Hat der Lauf eine echte Finder-Ausgabe, ersetzt sie die Repo-Kopie audit/abweichungen.json."""
    ordner = ordner or [L["audit"]]; ps = []
    for od in ordner: ps += sorted(glob.glob(os.path.join(od, "*.json")))
    fa = finder_ausgabe(L)
    if fa and L["audit"] in ordner:
        kopie = os.path.abspath(os.path.join(L["audit"], "abweichungen.json"))
        ps = [p for p in ps if os.path.abspath(p) != kopie]
        if fa not in ps: ps.append(fa)
    return ps


_SHA = {}


def stl_hashes(p):
    if p not in _SHA:
        try:
            h1, h2 = hashlib.sha1(), hashlib.sha256()
            with open(p, "rb") as f:
                for blk in iter(lambda: f.read(1 << 20), b""): h1.update(blk); h2.update(blk)
            _SHA[p] = (h1.hexdigest(), h2.hexdigest())
        except OSError: _SHA[p] = None
    return _SHA[p]


def _passt(kurz, hashes): return bool(hashes) and any(h.startswith(str(kurz).lower()) for h in hashes)


# ------------------------------------------------------------------ 1 eingabe_verlust
LOG_VERLUST_RE = re.compile(r"(?:WARNUNG|EINGABEVERLUST)(?:\s+EINGABEVERLUST)?\s+([A-Za-z_][\w.]*):\s*(\d+) von (\d+) (Kameras|Fotos|Bilder|Masken)")


def d_eingabe_verlust(L):
    out, ort = [], L["name"]; p = os.path.join(L["audit"], "eingabe_zaehlung.json"); Z = _lade(p)
    st = list(((Z or {}).get("stellen") or {}).values())
    for e in st:
        if e.get("rot"):
            out.append(B("eingabe_verlust", "hoch", f"{ort}:{e.get('name')}", f"{e.get('verlust')} von {e.get('erwartet')} {e.get('was', '')} verloren "
                         f"({100 * float(e.get('anteil') or 0):.1f} % > {100 * float(e.get('schwelle') or EINGABE_SCHWELLE):.0f} %) {str(e.get('grund', ''))[:100]}", p))
    kam = [e for e in st if e.get("was") == "Kameras" and e.get("erwartet")]
    if kam:                                     # Grundmenge je Stelle gegen die groesste registrierte Menge (stiller Vorverlust VOR dem Zaehlen)
        reg = max(int(e["erwartet"]) for e in kam)
        for e in kam:
            if int(e["erwartet"]) < reg * (1 - EINGABE_SCHWELLE):
                out.append(B("eingabe_verlust", "hoch", f"{ort}:{e.get('name')}", f"Grundmenge {e['erwartet']} < registriert {reg} "
                             f"({100 * (1 - int(e['erwartet']) / reg):.1f} % schon vor dem Zaehlen weg)", p))
    seen = set()
    for lg in L["logs"]:
        try: txt = open(lg, errors="replace").read()
        except OSError: continue
        for m in LOG_VERLUST_RE.finditer(txt):
            stelle = m.group(1); v, n = int(m.group(2)), int(m.group(3)); k = (stelle, v, n, m.group(4))
            if k in seen or n == 0: continue
            seen.add(k); a = v / n
            if any(e.get("name") == stelle for e in st): continue       # schon aus der Zaehl-JSON gemeldet
            out.append(B("eingabe_verlust", "hoch" if a > EINGABE_SCHWELLE else "niedrig", f"{ort}:{stelle}",
                         f"Log: {v} von {n} {m.group(4)} verloren ({100 * a:.1f} %)", os.path.basename(lg)))
    if Z is None:
        out.append(B("eingabe_verlust", "mittel", ort, "KEINE Eingabezaehlung (audit/eingabe_zaehlung.json fehlt): stiller Verlust an Ladestellen "
                     "nicht messbar, nur laute Log-Warnungen sichtbar", p))
    return out


# ------------------------------------------------------------------ 2 veraltete_kopie
SHA_RE = re.compile(rb'"(stl_sha1|stl_sha)"\s*:\s*"([0-9a-fA-F]{8,64})"')


def d_veraltete_kopie(L, ordner=None):
    out = []; ordner = ordner or [L["audit"], os.path.join(L["dir"], "bestenliste")]
    if True:
        for p in ergebnis_jsons(L, ordner):
            try:
                with open(p, "rb") as f: kopf = f.read(1 << 16)
            except OSError: continue
            if not SHA_RE.search(kopf): continue
            J = _lade(p) if os.path.getsize(p) < 60e6 else None
            if not isinstance(J, dict): continue
            kurz = J.get("stl_sha1") or J.get("stl_sha")
            if not kurz: continue                                 # nur oberste Ebene: Verweise auf andere STL (Bezug, verlauf) zaehlen nicht
            stl = J.get("stl") or L["stl"]
            if not os.path.isabs(stl): stl = os.path.join(L["repo"], stl)
            h = stl_hashes(stl)
            if h is None or _passt(kurz, h): continue
            getarnt = L.get("start") is not None and os.path.getmtime(p) >= L["start"]
            out.append(B("veraltete_kopie", "hoch" if getarnt else "mittel", f"{L['name']}:{os.path.basename(p)}",
                         f"stl_sha {kurz[:16]} != echtes STL {h[0][:16]} ({'Zeitstempel des Laufs - sieht aktuell aus' if getarnt else 'Datei aelter als der Lauf'})",
                         f"{p} vs {stl}"))
    return out


# ------------------------------------------------------------------ 3 messgeraet_wechsel
def code_version(tools_dir, werkzeug, funktion):
    """Fuehrt NUR die Funktion <funktion> aus <tools_dir>/<werkzeug> aus (AST-Auszug, keine Modul-Importe) -> gleiche Rechnung wie das Werkzeug."""
    p = os.path.join(tools_dir, os.path.basename(werkzeug))
    try: m = ast.parse(open(p).read())
    except (OSError, SyntaxError): return None
    for k in m.body:
        if isinstance(k, ast.FunctionDef) and k.name == funktion:
            ns = {"os": os, "__file__": p}
            exec(compile(ast.Module(body=[k], type_ignores=[]), p, "exec"), ns)
            try: return ns[funktion](tools_dir) if k.args.args else ns[funktion]()
            except Exception: return None
    return None


def d_messgeraet_wechsel(L):
    out = []; tools_dir = os.path.join(L["repo"], "tools")
    for p in ergebnis_jsons(L):
        try:
            with open(p, "rb") as f: kopf = f.read(4096)
        except OSError: continue
        if b"_version" not in kopf or b"werkzeug" not in kopf: continue
        J = _lade(p) if os.path.getsize(p) < 60e6 else None
        if not isinstance(J, dict) or not J.get("werkzeug"): continue
        for k, v in J.items():
            if not k.endswith("_version") or not isinstance(v, str): continue
            ist = code_version(tools_dir, J["werkzeug"], k)
            if ist and ist != v:
                out.append(B("messgeraet_wechsel", "hoch", f"{L['name']}:{os.path.basename(p)}", f"{k} im Ergebnis {v} != Code des Laufs {ist}: "
                             f"gemessen mit anderem Messgeraet als dem, das der Lauf enthaelt", f"{p}; {tools_dir}/{os.path.basename(J['werkzeug'])}"))
    return out


# ------------------------------------------------------------------ 4 messlatte_bewegt
def latte(L):
    E = L["ergebnis"]; bw = E.get("bauweise") or {}
    fv = None; fj = finder_ausgabe(L) or os.path.join(L["audit"], "abweichungen.json")
    if os.path.isfile(fj):
        with open(fj, "rb") as f: kopf = f.read(8192)
        m = re.search(rb'"finder_version"\s*:\s*"(\w+)"', kopf); fv = m.group(1).decode() if m else None
        m = re.search(rb'"kameras"\s*:\s*(\d+)', kopf); kam = int(m.group(1)) if m else None
    else: kam = None
    return dict(N=bw.get("N_neu"), N_stand=bw.get("N_stand"), neu=bw.get("neu"), stand_wert=bw.get("stand"), stufen=len(E.get("stufen") or []) or None,
                finder_version=fv, kameras=kam, stand=E.get("stand"), commit=(E.get("commit") or "")[:10],
                misch=list(E.get("nicht_geprueft") or []))


def d_messlatte_bewegt(LL):
    out = []
    for L in LL:
        x = latte(L)
        if x["N"] is not None and x["N_stand"] is not None and x["N"] != x["N_stand"]:
            out.append(B("messlatte_bewegt", "hoch", L["name"], f"Bauweise {x['neu']}/{x['N']} gegen Stand {x['stand_wert']}/{x['N_stand']}: Nenner verschieden "
                         "-> x/N gegen Stand NICHT vergleichbar (Urteil je Bauteil mit festem Nenner: tools/kette_urteil.py)", f"{L['dir']}/kurzkette_ergebnis.json#bauweise"))
        if x["misch"]:                           # Teilbau auf gemischtem Stand: Urteil trennt echten Rueckschritt nicht vom Mischzustand
            out.append(B("messlatte_bewegt", "mittel", L["name"], f"MISCHSTAND: {len(x['misch'])} Stufe(n) von der Kurzkette NICHT geprueft ({str(x['misch'][0])[:110]})",
                         f"{L['dir']}/kurzkette_ergebnis.json#nicht_geprueft"))
    for A, Bn in zip(LL, LL[1:]):
        a, b = latte(A), latte(Bn); diff = []
        for k, was in (("N", "Nenner N"), ("N_stand", "Nenner des Standes"), ("stufen", "Stufenzahl"), ("finder_version", "finder_version"), ("kameras", "Kamerasatz des Finders"),
                        ("stand", "Stand-Ordner")):
            if a[k] is not None and b[k] is not None and a[k] != b[k]: diff.append(f"{was} {a[k]} -> {b[k]}")
        if diff:
            out.append(B("messlatte_bewegt", "hoch" if any(d.startswith(("Nenner", "finder", "Stand", "Kamerasatz")) for d in diff) else "mittel", f"{A['name']} -> {Bn['name']}",
                         "NICHT VERGLEICHBAR: " + "; ".join(diff), "kurzkette_ergebnis.json (bauweise, stufen, stand) + audit/abweichungen.json (finder_version)"))
    return out


# ------------------------------------------------------------------ 5 fix_nicht_in_stand
HASH_RE = re.compile(r"\b[0-9a-f]{9,40}\b")


def fixe_aus_befunden(p, repo):
    """-> [(id, commit)] aus gebauten Befunden: Hashes im Beleg/Verlauf, die im Repo als Commit existieren."""
    d = _lade(p) or {}; out = []
    for b in d.get("befunde") or []:
        if b.get("status") != "gebaut": continue
        txt = " ".join([str(b.get("beleg") or "")] + [str(v) for v in b.get("verlauf") or []])
        for h in dict.fromkeys(HASH_RE.findall(txt)):
            if re.fullmatch(r"\d+", h): continue
            rc, typ = _git(repo, "cat-file", "-t", h)
            if rc == 0 and typ.strip() == "commit": out.append((b.get("id"), h))
    return out


def commit_art(repo, c):
    rc, s = _git(repo, "show", "--name-only", "--format=", c)
    dateien = [x for x in s.split("\n") if x.strip()]
    code = [x for x in dateien if x.endswith((".py", ".sh", ".js")) and not os.path.basename(x).startswith("test_")]
    return ("code" if code else "beleg"), dateien


def patch_aequivalent(repo, c, ref):
    """True, wenn <ref> einen Commit mit gleicher patch-id wie <c> enthaelt (git cherry <ref> <c>: Zeile '- <c>'). Hash-Vergleich allein meldet
    umgehaengte Fixes (cherry-pick, Rebase, Merge-Neuschreibung) faelschlich als fehlend (MM19: TOR131 6323553f1 steckt als 9da9f054f in main)."""
    rc, o = _git(repo, "cherry", ref, c)
    if rc != 0: return False
    cv = (_git(repo, "rev-parse", c)[1] or "").strip()
    return any(z.startswith("- ") and z[2:].strip() == cv for z in o.splitlines())


def d_fix_nicht_in_stand(repo, fixe, pruefstaende):
    """fixe [(id, commit)], pruefstaende [(name, ref, startzeit|None)]: Lauf-Pruefstand mit Startzeit -> hoch nur, wenn der Fix VOR dem Lauf existierte."""
    out = []
    for fid, c in fixe:
        art, dateien = commit_art(repo, c)
        rc, ct = _git(repo, "log", "-1", "--format=%ct %s", c); cz = float(ct.split()[0]) if rc == 0 and ct.strip() else None
        betreff = ct.split(" ", 1)[1].strip()[:90] if rc == 0 and " " in ct else ""
        for name, ref, start in pruefstaende:
            rc2, _ = _git(repo, "merge-base", "--is-ancestor", c, ref)
            if rc2 == 0: continue
            if rc2 == 1 and patch_aequivalent(repo, c, ref): continue      # gleicher Patch unter anderem Hash (cherry-pick/Rebase) = im Stand
            if rc2 != 1:
                out.append(B("fix_nicht_in_stand", "mittel", f"{fid}@{name}", f"nicht pruefbar (git rc {rc2}: Commit oder Stand {ref} fehlt im Repo)", c)); continue
            if start is not None and cz is not None and cz > start: continue       # Fix entstand erst nach dem Lauf
            schwere = "hoch" if art == "code" else "niedrig"
            out.append(B("fix_nicht_in_stand", schwere, f"{fid}@{name}", f"{'CODE' if art == 'code' else 'Beleg'}-Commit {c[:9]} ('{betreff}') ist KEIN Vorfahr von "
                         f"{ref[:12]}" + (" - der Lauf mass ohne diesen Fix" if start else "") + (f" [{len(dateien)} Dateien, Code: "
                         f"{', '.join(x for x in dateien if x.endswith(('.py', '.sh', '.js')))[:120]}]" if art == "code" else " [nur Doku/Daten]"),
                         f"git merge-base --is-ancestor {c[:9]} {ref[:12]} -> rc 1"))
    return out


# ------------------------------------------------------------------ 12 quelle_falsch / 13 byte_gleich_bei_codewechsel
_QUELLEN_AUSNAHME = ("finder_ausgabe", "ergebnis_jsons", "latte")


def d_quelle_falsch(quelltext=None):
    """Detektor liest falsche/alte Datei: die getrackte Repo-Kopie 'abweichungen.json' darf im Messpruefer nur in finder_ausgabe/ergebnis_jsons/latte
    (dort als Rueckfall bzw. Ausschluss) vorkommen; jede andere Funktion muss ueber finder_ausgabe(L) lesen (MM12/MM13)."""
    if quelltext is None: quelltext = open(os.path.join(HIER, "methoden_messpruefer.py")).read()
    out = []
    for k in ast.parse(quelltext).body:
        if not isinstance(k, ast.FunctionDef) or k.name in _QUELLEN_AUSNAHME or k.name == "d_quelle_falsch": continue
        for n in ast.walk(k):
            if isinstance(n, ast.Constant) and n.value == "abweichungen.json":
                out.append(B("quelle_falsch", "hoch", f"methoden_messpruefer.{k.name}", f"liest 'abweichungen.json' direkt (Repo-Kopie vom 07.12.) statt finder_ausgabe(L)",
                             f"Zeile {n.lineno}")); break
    return out


def _sha256_datei(p, ersetze=()):
    """sha256 der Datei; ersetze = Pfadpraefixe des Laufs, die vorher durch '<LAUF>' ersetzt werden (die Kopien unterscheiden sich nur in Laufpfaden)."""
    try:
        with open(p, "rb") as f: b = f.read()
    except OSError: return None
    for e in sorted((x for x in ersetze if x), key=len, reverse=True): b = b.replace(e.encode(), b"<LAUF>")
    return hashlib.sha256(b).hexdigest()


def d_byte_gleich_bei_codewechsel(LL, n_min=3):
    """Dieselbe Ergebnisdatei (Name, Inhalt byte-gleich bis auf die Laufpfade) in >= n_min Laeufen, obwohl das erzeugende Werkzeug (Feld 'werkzeug' im JSON, Datei im repo/
    des Laufs) sich zwischen diesen Laeufen aendert: die Datei wurde nicht neu erzeugt, sondern mitkopiert (MM12: abweichungen.json 396281 Byte in allen Laeufen)."""
    grp = {}
    for L in LL:
        for p in sorted(glob.glob(os.path.join(L["audit"], "*.json"))):
            J = _lade(p) if os.path.getsize(p) < 60e6 else None
            if not isinstance(J, dict) or not J.get("werkzeug"): continue
            wp = os.path.join(L["repo"], J["werkzeug"]); wh = _sha256_datei(wp) or "fehlt"; fh = _sha256_datei(p, (L["repo"], L["dir"]))
            if fh: grp.setdefault((os.path.basename(p), fh), []).append((L["name"], wh))
    out = []
    for (name, fh), lst in grp.items():
        if len(lst) >= n_min and len({w for _, w in lst if w != "fehlt"}) > 1:      # "fehlt" (Werkzeug nicht im Repo des Laufs) zaehlt nicht als eigener Stand
            out.append(B("byte_gleich_bei_codewechsel", "hoch", name, f"byte-gleich in {len(lst)} Laeufen ({fh[:8]}), obwohl das Werkzeug in {len({w for _, w in lst})} Staenden vorliegt "
                         f"- Datei mitkopiert statt neu erzeugt", "; ".join(f"{a}:{w[:8]}" for a, w in lst)))
    return out


# ------------------------------------------------------------------ 6 tor_nur_rot
def tor_werkzeuge(tools_dir):
    return sorted(p for p in glob.glob(os.path.join(tools_dir, "*.py")) if re.search(r"(^|_)tor(_|\.py$)", os.path.basename(p)) and not os.path.basename(p).startswith("test_"))


def d_tor_nur_rot(L=None, tools_dir=None):
    out = []
    if L is not None:
        U = _lade(os.path.join(L["dir"], "urteil.json")); E = L["ergebnis"]
        gewinn = bool(U and ((U.get("zaehl") or {}).get("BESSER") is not None)) or any(k in E for k in ("besser", "gewinn", "gewinne"))
        if not gewinn:
            out.append(B("tor_nur_rot", "mittel", L["name"], f"Lauf hat keinen Gewinn-Ausgang (kein urteil.json, Ergebnis kennt nur {sorted(k for k in ('gruen', 'rot', 'warnung') if k in E)}):"
                         " Gewinne bleiben unsichtbar", f"{L['dir']}/kurzkette_ergebnis.json"))
    if tools_dir:
        ohne = [os.path.basename(p) for p in tor_werkzeuge(tools_dir) if not GEWINN_RE.search(open(p, errors="replace").read())]
        alle = tor_werkzeuge(tools_dir)
        if ohne:
            out.append(B("tor_nur_rot", "niedrig", tools_dir, f"{len(ohne)} von {len(alle)} Tor-Werkzeugen ohne Gewinn-Wort (BESSER/Gewinn) im Code, z. B. "
                         + ", ".join(ohne[:8]), "grep GEWINN_RE tools/*tor*.py"))
    return out


# ------------------------------------------------------------------ 7 fehlalarm_inventur
def d_fehlalarm_inventur(repo, basis, zweige):
    out = []; rc, s = _git(repo, "log", "--format=%s", basis, timeout=120)
    if rc != 0: return [B("fehlalarm_inventur", "mittel", basis, "Basis nicht lesbar", "git log")]
    betreffe = set(x.strip() for x in s.split("\n") if x.strip())
    for z in zweige:
        rc, c = _git(repo, "cherry", basis, z, timeout=120)
        if rc != 0:                              # nie still: ein nicht pruefbarer Zweig ist selbst ein Befund
            out.append(B("fehlalarm_inventur", "mittel", z, f"git cherry {basis} {z} rc {rc}: Inventur fuer diesen Zweig nicht pruefbar", "git cherry")); continue
        plus =[x.split()[1] for x in c.split("\n") if x.startswith("+ ")]
        doppelt = []
        for h in plus:
            _, sub = _git(repo, "log", "-1", "--format=%s", h)
            if sub.strip() in betreffe: doppelt.append(h[:9])
        if doppelt:
            out.append(B("fehlalarm_inventur", "mittel", z, f"git cherry meldet {len(plus)} 'neue' Commits, davon {len(doppelt)} mit gleichem Betreff schon in {basis} "
                         f"(Fehlalarm nach Historien-Neuschreibung; echt neu hoechstens {len(plus) - len(doppelt)})", "z. B. " + ", ".join(doppelt[:5])))
    return out


# ------------------------------------------------------------------ 8 rauschband_fehlt
def d_rauschband_fehlt(L=None, tools_dir=None):
    out = []
    if L is not None:
        ohne = []
        for p in sorted(glob.glob(os.path.join(L["audit"], "*tor*.json")) + glob.glob(os.path.join(L["dir"], "bestenliste", "*tor*.json"))):
            if os.path.getsize(p) > 60e6: continue
            J = _lade(p)
            if not isinstance(J, dict): continue
            if not NULL_RE.search(json.dumps(list(_schluessel(J)))): ohne.append(os.path.relpath(p, L["dir"]) if p.startswith(L["dir"]) else os.path.basename(p))
        if ohne:
            out.append(B("rauschband_fehlt", "mittel", L["name"], f"{len(ohne)} Tor-Ergebnisse ohne Rauschband/Nullkontrolle im Ergebnis: {', '.join(ohne[:8])}"
                         " - Rot/Gruen ist dort nicht von Lauf-zu-Lauf-Rauschen trennbar", L["audit"]))
    if tools_dir:
        alle = tor_werkzeuge(tools_dir); ohne = [os.path.basename(p) for p in alle if not NULL_RE.search(open(p, errors="replace").read())]
        if ohne:
            out.append(B("rauschband_fehlt", "niedrig", tools_dir, f"{len(ohne)} von {len(alle)} Tor-Werkzeugen ohne Rauschband/Nullkontrolle im Code, z. B. "
                         + ", ".join(ohne[:8]), "grep NULL_RE tools/*tor*.py"))
    return out


def _schluessel(o, tiefe=0):
    if tiefe > 3: return
    if isinstance(o, dict):
        for k, v in o.items():
            yield k; yield from _schluessel(v, tiefe + 1)
    elif isinstance(o, list):
        for v in o[:3]: yield from _schluessel(v, tiefe + 1)


# ------------------------------------------------------------------ 9 bericht_zahl_ungeprueft
def _feld(J, pfad):
    for t in pfad.split("."):
        if isinstance(J, list) and t.lstrip("-").isdigit(): J = J[int(t)] if -len(J) <= int(t) < len(J) else None
        elif isinstance(J, dict): J = J.get(t)
        else: return None
        if J is None: return None
    return J


def d_bericht_zahl(text, LL, behauptungen=(), quelle="Bericht"):
    out = []
    belegt_bw = {}; stufen = set(); shas = set()
    for L in LL:
        bw = L["ergebnis"].get("bauweise") or {}
        for a, n in ((bw.get("neu"), bw.get("N_neu")), (bw.get("stand"), bw.get("N_stand"))):
            if a is not None: belegt_bw.setdefault((a, n), L["name"])
        if L["ergebnis"].get("stufen"): stufen.add(len(L["ergebnis"]["stufen"]))
        for m in re.finditer(r"(\d+) Stufen", L["ergebnis"].get("ergebnis_zeile") or ""): stufen.add(int(m.group(1)))
        h = stl_hashes(L["stl"])
        if h: shas.update(h)
    if text and LL:
        for m in re.finditer(r"BAUWEISE[^0-9\n]{0,30}(\d+)\s*/\s*(\d+)", text, re.I):
            k = (int(m.group(1)), int(m.group(2)))
            if k not in belegt_bw:
                out.append(B("bericht_zahl_ungeprueft", "hoch", quelle, f"Zahl 'Bauweise {k[0]}/{k[1]}' steht in keiner Rohdatei der Laeufe "
                             f"(belegt: {', '.join(f'{a}/{n}' for a, n in belegt_bw)})", "kurzkette_ergebnis.json#bauweise"))
        for m in re.finditer(r"(\d+) Stufen", text):
            if stufen and int(m.group(1)) not in stufen:
                out.append(B("bericht_zahl_ungeprueft", "mittel", quelle, f"'{m.group(0)}' in keinem Lauf (gezaehlt: {sorted(stufen)})", "kurzkette_ergebnis.json#stufen"))
        for m in re.finditer(r"stl_sha1?\W{1,4}([0-9a-f]{8,})", text):
            if shas and not any(h.startswith(m.group(1)) for h in shas):
                out.append(B("bericht_zahl_ungeprueft", "mittel", quelle, f"stl_sha {m.group(1)} gehoert zu keinem STL der Laeufe", "sha1/sha256 der Lauf-STL"))
    for b in behauptungen:
        try: datei, rest = b.split("::", 1); pfad, wert = rest.split("==", 1)
        except ValueError:
            out.append(B("bericht_zahl_ungeprueft", "mittel", quelle, f"Behauptung nicht lesbar: {b}", "Format datei::a.b==wert")); continue
        ist = _feld(_lade(datei), pfad.strip())
        if ist is None or str(ist).strip() != wert.strip():
            out.append(B("bericht_zahl_ungeprueft", "hoch", quelle, f"Behauptung {pfad}={wert.strip()} stimmt nicht: Rohdatei sagt {ist!r}", datei))
    return out


# ------------------------------------------------------------------ 10 ressourcen_brach
def ressourcen_messen(befunde_datei=None):
    st = os.statvfs("/"); root_pct = 100 * (1 - st.f_bavail / st.f_blocks)
    frei = {}
    for p in ("/media/oem/rcdaten", "/media/oem/scan"):
        try: s = os.statvfs(p); frei[p] = s.f_bavail * s.f_frsize / 1e9
        except OSError: pass
    try: last = float(open("/proc/loadavg").read().split()[0])
    except (OSError, ValueError): last = None
    gpu = None
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        gpu = float(r.stdout.split()[0]) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.TimeoutExpired, ValueError): pass
    buch = 0
    for p in ("/media/oem/scan/rc-park_daten/.ram_buchung", "/media/oem/scan/rc-park_daten/.gpu_buchung"):
        try: buch += sum(1 for z in open(p) if z.strip())
        except OSError: pass
    d = _lade(befunde_datei or os.path.join(HIER, "befunde_status.json")) or {}
    offen = sum(1 for b in d.get("befunde") or [] if b.get("status") in ("offen", "in_arbeit"))
    return dict(root_pct=root_pct, frei_gb=frei, last=last, kerne=os.cpu_count(), gpu_pct=gpu, buchungen=buch, offen=offen)


def d_ressourcen_brach(R, LL=(), bedarf_gb=20.0):
    out = []
    if R.get("root_pct") is not None and R["root_pct"] > 90:
        out.append(B("ressourcen_brach", "hoch", "/", f"Root {R['root_pct']:.0f} % belegt (> 90 %): Kette/Platz-Tor stoppt", "statvfs /"))
    for p, g in (R.get("frei_gb") or {}).items():
        if g < bedarf_gb: out.append(B("ressourcen_brach", "hoch", p, f"nur {g:.1f} GB frei < Bedarf {bedarf_gb:.0f} GB (Kurzkette ~5,7 + Reserve 15)", f"statvfs {p}"))
    if (R.get("buchungen") == 0 and R.get("offen", 0) > 0 and R.get("last") is not None and R.get("kerne")
            and R["last"] / R["kerne"] < 0.2 and (R.get("gpu_pct") is None or R["gpu_pct"] < 10)):
        out.append(B("ressourcen_brach", "hoch", "Maschine", f"BRACH: Last {R['last']:.1f}/{R['kerne']} Kerne, GPU {R.get('gpu_pct')} %, 0 Buchungen, "
                     f"aber {R['offen']} Befunde offen/in_arbeit", "/proc/loadavg, nvidia-smi, .ram_buchung/.gpu_buchung, befunde_status.json"))
    for L in LL:
        for lg in L["logs"]:
            try: txt = open(lg, errors="replace").read()
            except OSError: continue
            tr = sorted(set(m.group(1)[:60] for m in PLATZ_RE.finditer(txt)))
            if tr: out.append(B("ressourcen_brach", "hoch", f"{L['name']}:{os.path.basename(lg)}", f"Ressourcen-Stopp im Lauf: {'; '.join(tr[:4])}", lg))
    return out


GPU_WARN_LOG = "/media/oem/scan/rc-park_daten/gpu_warnungen.log"
GPU_WARN_RE = re.compile(r"^(\S+) WARNUNG GPU-WACHE: \S+ stufe=\S+ werkzeug=(\S+) rechnet auf (\d+) CPU-Kernen ohne GPU")
GPU_WARN_ORCHESTER = ("kurzkette.py", "gesamtkette.py", "schnelltest.sh", "probe2.sh")      # Huelle, nicht das rechnende Werkzeug


def d_gpu_warnung_ohne_folge(log=None, befunde_datei=None, tage=5, min_warn=3, min_kerne=4, frist_h=24, in_arbeit_ok=False):
    """09.12.2026 (Nutzer: 'CPU Vollgas, GPU macht nichts'): die GPU-Wache schrieb 350 Warnungen (172x 'rechnet auf CPU-Kernen ohne GPU'), nie wurde daraus ein
    Befund/Agent -> Werkzeug traufe_aus_fotos.py lief in jeder Kurzkette auf 21 Kernen. MANGEL: ein rechnendes Werkzeug mit >= min_warn Warnungen in den letzten
    `tage` Tagen (>= min_kerne Kerne), das in KEINEM Befund vorkommt (Warnung ohne Folge) ODER dessen Befund > frist_h offen/in_arbeit steht (Befund ohne Abarbeitung; 05.12. angelegt, 4 Tage liegen geblieben)."""
    log = log or os.environ.get("GPU_WARN_LOG", GPU_WARN_LOG); out = []
    try: zeilen = open(log, errors="replace").read().splitlines()
    except OSError: return out
    grenze = time.time() - tage * 86400; je = {}
    for z in zeilen:
        m = GPU_WARN_RE.match(z)
        if not m or m.group(2) in GPU_WARN_ORCHESTER or int(m.group(3)) < min_kerne: continue
        if " stufe=- " in z and "zuordnung=cpu-zeit" not in z: continue     # 11.12. WER179: Altformat = Momentaufnahme, Werkzeug unbelegt (gpu_wache_befund.momentaufnahme)
        try: t = time.mktime(time.strptime(m.group(1)[:19], "%Y-%m-%dT%H:%M:%S"))
        except ValueError: continue
        if t >= grenze: e = je.setdefault(m.group(2), dict(n=0, kerne=0)); e["n"] += 1; e["kerne"] = max(e["kerne"], int(m.group(3)))
    d = _lade(befunde_datei or os.path.join(HIER, "befunde_status.json")) or {}
    bef = d.get("befunde") or []
    for w, e in sorted(je.items(), key=lambda kv: -kv[1]["n"]):
        mit = [x for x in bef if w in json.dumps(x, ensure_ascii=False)]
        if not mit:
            if e["n"] < min_warn: continue
            out.append(B("ressourcen_brach", "hoch", w, f"{e['n']} GPU-Wache-Warnungen in {tage} Tagen (bis {e['kerne']} CPU-Kerne ohne GPU), in keinem Befund = Warnung ohne Folge, "
                         f"Nutzerregel 'alles auf die GPU' verletzt", log)); continue
        alt = []
        for x in mit:
            if x.get("status") not in (("offen",) if in_arbeit_ok else ("offen", "in_arbeit")): continue      # Hook: in_arbeit (mit Zweig/Agent) gilt als angenommen
            try: t0 = time.mktime(time.strptime(str(x.get("erstellt"))[:16], "%Y-%m-%dT%H:%M"))      # Befund-Zeit ohne Sekunden (...T06:57+01:00)
            except ValueError: continue
            if time.time() - t0 > frist_h * 3600: alt.append((x.get("id"), (time.time() - t0) / 86400))
        if alt:
            out.append(B("ressourcen_brach", "hoch", w, f"{e['n']} GPU-Wache-Warnungen in {tage} Tagen (bis {e['kerne']} CPU-Kerne ohne GPU); Befund {alt[0][0]} seit {alt[0][1]:.1f} Tagen "
                         f"offen/in_arbeit (> {frist_h} h) = Befund ohne Abarbeitung, Nutzerregel 'alles auf die GPU' verletzt", log))
    return out


# ------------------------------------------------------------------ 11 unerklaerte_aenderung
def groessen(L):
    E = L["ergebnis"]; bw = E.get("bauweise") or {}
    J = _lade(os.path.join(L["dir"], "bestenliste", "bestenliste_tor.json")) or {}
    rot = J.get("rot_global", J.get("rot"))                          # S03 10.12.: Zeitreihe bleibt auf dem globalen Urteil (mit Zonen-Tor ist 'rot' das sperrende)
    rot = rot if isinstance(rot, list) else None
    bst =E.get("bestand") or {}
    rs = bst.get("zonen") if isinstance(bst, dict) and isinstance(bst.get("zonen"), list) else None
    return dict(bauweise_neu=bw.get("neu"), bauweise_N=bw.get("N_neu"), rot_anzahl=len(E["rot"]) if isinstance(E.get("rot"), list) else None,
                bestand_rueckschritte=len(rs) if rs is not None else None, stufen=len(E.get("stufen") or []) or None,
                bestenliste_rot=len(rot) if rot is not None else None, bestenliste_laenge_m=round(sum(float(r.get("laenge_m") or 0) for r in rot), 1) if rot else None)


ERKLAERT_DURCH = {"bauweise_neu": "bauteile", "bauweise_N": "bauteile", "bestenliste_rot": "regionen", "bestenliste_laenge_m": "regionen",
                  "bestand_rueckschritte": "bestand", "rot_anzahl": None, "stufen": None}


def _erklaert(U, k):
    if not U: return False
    teil = ERKLAERT_DURCH.get(k)
    if teil is None: return bool(U.get("zeile"))
    T = U.get(teil)
    if teil == "bauteile": T = (T or {}).get("zeilen")
    return any(isinstance(t, dict) and t.get("ampel") in ("NEU", "BESSER") and (t.get("grund") or t.get("text")) for t in (T or []))


def d_unerklaerte_aenderung(vor, nach, band=None):
    band = band or RAUSCHBAND; out = []; a, b = groessen(vor), groessen(nach); U = _lade(os.path.join(nach["dir"], "urteil.json"))
    for k, (absb, relb) in band.items():
        x, y = a.get(k), b.get(k)
        if x is None or y is None: continue
        d = abs(float(y) - float(x)); grenze = max(absb, relb * abs(float(x)))
        if d > grenze and not _erklaert(U, k):
            out.append(B("unerklaerte_aenderung", "mittel", f"{vor['name']} -> {nach['name']}:{k}", f"{k} {x} -> {y} (|d| {d:g} > Rauschband {grenze:g}) "
                         f"ohne Ursache in einem Urteil ({'kein urteil.json' if not U else 'urteil.json nennt keine'})", f"{nach['dir']}/urteil.json"))
    return out


# ------------------------------------------------------------------ Ablauf
KLASSEN = ("eingabe_verlust", "veraltete_kopie", "messgeraet_wechsel", "messlatte_bewegt", "fix_nicht_in_stand", "tor_nur_rot", "fehlalarm_inventur",
           "rauschband_fehlt", "bericht_zahl_ungeprueft", "ressourcen_brach", "unerklaerte_aenderung",
           "quelle_falsch", "byte_gleich_bei_codewechsel")


def pruefen(laeufe=(), repo=ROOT, pruefstaende=(), commits=(), befunde=None, zweige=(), basis="origin/main", bericht=None, behauptungen=(),
            ressourcen=False, nur=None, tools_dir=None, R=None):
    nur = set(nur or KLASSEN); LL = [lauf_lesen(d) for d in laeufe]; out = []
    for L in LL:
        if "eingabe_verlust" in nur: out += d_eingabe_verlust(L)
        if "veraltete_kopie" in nur: out += d_veraltete_kopie(L)
        if "messgeraet_wechsel" in nur: out += d_messgeraet_wechsel(L)
        if "tor_nur_rot" in nur: out += d_tor_nur_rot(L)
        if "rauschband_fehlt" in nur: out += d_rauschband_fehlt(L)
    if "messlatte_bewegt" in nur and LL: out += d_messlatte_bewegt(LL)
    if "byte_gleich_bei_codewechsel" in nur and len(LL) >= 3: out += d_byte_gleich_bei_codewechsel(LL)
    if "quelle_falsch" in nur and (LL or commits or befunde or zweige or ressourcen or R is not None): out += d_quelle_falsch()
    if "unerklaerte_aenderung" in nur:
        for a, b in zip(LL, LL[1:]): out += d_unerklaerte_aenderung(a, b)
    if "fix_nicht_in_stand" in nur and (commits or befunde):
        fixe = list(commits) + (fixe_aus_befunden(befunde, repo) if befunde else [])
        ps = [(p, p, None) for p in pruefstaende] + [(L["name"], L["ergebnis"]["commit"], L["start"]) for L in LL if L["ergebnis"].get("commit")]
        out += d_fix_nicht_in_stand(repo, fixe, ps)
    if tools_dir:
        if "tor_nur_rot" in nur: out += d_tor_nur_rot(None, tools_dir)
        if "rauschband_fehlt" in nur: out += d_rauschband_fehlt(None, tools_dir)
    if "fehlalarm_inventur" in nur and zweige: out += d_fehlalarm_inventur(repo, basis, zweige)
    if "bericht_zahl_ungeprueft" in nur and (bericht or behauptungen):
        txt = open(bericht, errors="replace").read() if bericht else ""
        out += d_bericht_zahl(txt, LL, behauptungen, quelle=os.path.basename(bericht) if bericht else "Behauptung")
    if "ressourcen_brach" in nur and (ressourcen or R is not None): out += d_ressourcen_brach(R if R is not None else ressourcen_messen(befunde), LL) + d_gpu_warnung_ohne_folge(befunde_datei=befunde)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lauf", nargs="*", default=[]); ap.add_argument("--repo", default=ROOT); ap.add_argument("--pruefstand", nargs="*", default=[])
    ap.add_argument("--commits", nargs="*", default=[], help="ID=HASH"); ap.add_argument("--befunde"); ap.add_argument("--zweige", nargs="*", default=[])
    ap.add_argument("--basis", default="origin/main"); ap.add_argument("--bericht"); ap.add_argument("--behauptung", nargs="*", default=[])
    ap.add_argument("--ressourcen", action="store_true"); ap.add_argument("--tore", action="store_true", help="Tor-Werkzeuge im Code mitpruefen (Zusammenfassung)")
    ap.add_argument("--nur"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    commits = [tuple(c.split("=", 1)) if "=" in c else (c, c) for c in a.commits]
    if not (a.lauf or commits or a.befunde or a.zweige or a.bericht or a.behauptung or a.ressourcen or a.tore):
        print("METHODEN-MESSPRUEFER: nichts zu pruefen (--lauf/--commits/--befunde/--zweige/--bericht/--ressourcen/--tore)"); return 2
    out = pruefen(a.lauf, a.repo, a.pruefstand, commits, a.befunde, a.zweige, a.basis, a.bericht, a.behauptung, a.ressourcen,
                  a.nur.split(",") if a.nur else None, os.path.join(a.repo, "tools") if a.tore else None)
    for b in sorted(out, key=lambda b: SCHWEREN.index(b["schwere"])): print(zeile(b))
    zl = {k: sum(b["klasse"] == k for b in out) for k in KLASSEN}; hoch = sum(b["schwere"] == "hoch" for b in out)
    print(f"METHODEN-MESSPRUEFER: {len(out)} Befunde, {hoch} hoch - " + ", ".join(f"{k} {v}" for k, v in zl.items() if v))
    if a.json:
        json.dump(dict(werkzeug="tools/methoden_messpruefer.py", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), laeufe=a.lauf, befunde=out, zaehl=zl), open(a.json, "w"),
                  indent=1, ensure_ascii=False)
    return 1 if hoch else 0


if __name__ == "__main__":
    sys.exit(main())
