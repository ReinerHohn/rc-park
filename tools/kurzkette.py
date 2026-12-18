#!/usr/bin/env python3
"""kurzkette.py - 5-MINUTEN-KURZKETTE vor jedem Langlauf (30.11.2026, Irrfahrt-Bericht 2 B, Nutzerentscheidung 30.11.).
WARUM: Rueckschritte wurden erst nach Stunden bemerkt - 1120 -> 1122: 11/11 auf 4/11, 21 Laeufe lang, weil referenz_hand.json fehlte und der Handvergleich still
uebersprungen wurde; 1128e lief ohne merge-1128 (171 Commits); 25.11. Kette 4,5 h am alten STL. Die Kurzkette prueft in Minuten, ob der Code DIESES Commits
auf dem eingefrorenen Wolken-/Kamerastand baut und nicht schlechter ist; ohne gruenes Ergebnis zum selben Commit startet tools/job_start.sh keine volle Kette.
Verwandt: tools/bauteil_schleife.py (Stand, Ueberlagerung, Teilbau-Mechanik - hier wiederverwendet: planen(kurz=...), ueberlagerung, huelle_pruefen),
tools/gesamtkette.py --teilbau (Bau, neben_details, bestand_tor --nur_zonen --max_fotos, hand_vergleich, bauweise_bilanz), tools/bauweise_bilanz.py, tools/ketten_probelauf.sh
(Stufenfolge auf einem kleinen Objekt - prueft den Ablauf, nicht die Bauweise). Vorlaeufer: keiner mit Sperre.

ABLAUF lauf: (1) Codestand = HEAD des Repos, tools/ ohne uncommittete Aenderung (sonst ROT: Ergebnis gehoerte zu keinem Commit). (2) Stand = --stand oder neuester
eingefrorener Stand (bauteil_schleife.neuester_stand), geschlossen, referenz_hand.json vorhanden (sonst ROT, Fall 1122). (3) Bezug: Bauweise-Bilanz des Standes.
(4) Teilbau-Kopie nach --wurzel, gesamtkette --teilbau mit den abgeleiteten Stufen (STUFENLISTE unten; --stufen nur Zusatz) + Bau + Detailbilder + Bestand-Tor je Zone auf
--fotos Fotos + Handvergleich + Bauweise-Bilanz. Veraltete Messstufen werden NICHT nachgezogen, sondern als 'veraltet' gemeldet (die prueft der volle Lauf).
(5) Pruefungen: Kette rc 0/4/6 ohne Absturz, keine Stufe im Kettenbericht abgestuerzt (07.12. KET107: rc 4 verdeckte rc-1-Bauabsturz; 'STUFE
ABGESTUERZT <name>'), STL neuer als der Start UND als der Start der letzten Baustufe ('STL ALTSTAND'), Codestand am Ende unveraendert (05.12.: HEAD-Wechsel nur mit *.md/.claude//Doku/ =
gleich, WARNUNG nennt die Dateien; tools/merge_blocker.relevanz), Bauweise x >= Stand, kein NEUER BESTAND RUECKSCHRITT, kein BESTENLISTE RUECKSCHRITT
(07.12. TOR125/126: tools/bestenliste_tor.py, neues STL gegen Bestenliste + Stand mit allen Fotokameras - 'geerbt' gibt es dort nicht),
Handvergleich gelaufen (referenz_hand), Dauer <= --ziel_min (sonst WARNUNG 'zu langsam' - Ziel, kein Sperrgrund: Generator allein
braucht 8-10 min, Messung 30.11.; eine Dauer-Sperre haette jeden Langlauf blockiert); Tor stille-eingabe-verlust (08.12., nur WARNUNG + Feld
eingabeverlust, kein Rot). Ergebnis: <aus>/kurzkette_ergebnis.json und <wurzel>/ergebnisse/<commit>.json.
(6) 08.12.2026 (Methoden-Review Lauf 3): Stufe abweichungsfinder_liste (finder_liste: fester Fotosatz <repo>/modelle/<ziel>/bestand/finder_fotosatz.json,
Buchung >= 7500 MB RAM / 1800 MiB GPU, nur lauf ohne Fliessband, RCPARK_KURZKETTE_FINDER=0 schaltet ab) -> audit/abweichungen_liste.json = ARBEITSLISTE,
kein Rueckschritt-Kriterium (ROT nur 'VERALTETE FLECKENLISTE', stl_sha1 != STL der Kette); danach tools/kette_urteil.py -> <aus>/urteil.json + urteil.md
(Ampel NEU/GEERBT/BESSER/GLEICH je Region/Bauteil, reine Ausgabe).
(7) 08.12.2026 (Fall 1208f, Orchestrator aus dem Hauptordner): STARTWAECHTER-Zeile 'KURZKETTE CODE: kurzkette.py aus <Pfad> (sha), Repo-Kopie von <Pfad> (HEAD)',
ROT wenn das ausgefuehrte kurzkette.py nicht <repo>/tools/kurzkette.py ist und sich inhaltlich unterscheidet; danach tools/methoden_messpruefer.py (Feld
messpruefer, nur WARNUNG, kein Rot) und Pruefung 'erwartete Ausgaben vorhanden' (finder_liste, eingabeverlust, urteil, messpruefer -> Feld ausgaben_fehlen +
'KURZKETTE AUSGABE FEHLT'). Test tools/test_kurzkette_waechter.py.
(8) 11.12.2026 MM79 (P-J): Stufe tiefenprobe_flecken (tiefenprobe_kurz) NACH abweichungsfinder_liste: tools/tiefenprobe_flecken.py nachprobe auf Finder-Liste +
STL dieses Laufs -> <aus>/tiefenprobe + Kopie <aus>/repo/modelle/<ziel>/audit/tiefenprobe/abweichungen_liste_tiefenprobe.json (Spalte 'tiefenprobe', additiv).
Frische per Inhalt (stl_sha1/liste_sha1), GPU-Budget aus gpu_budget.txt (Buchung kleiner -> CPU, laut), ROT nur bei 'nicht gelaufen'/'alle nicht messbar'/
Finder-Liste angefasst; RCPARK_KURZKETTE_TIEFENPROBE=0 aus. Pruefstufen nach dem Bau stehen in PRUEFSTUFEN (Zeile in 'ableiten'). Test tools/test_kurzkette_tiefenprobe.py.
  kurzkette.py finder_plan <kurz_dir> -> Trockenlauf: Finder-Befehl + Buchungspruefung, rechnet nichts.
  kurzkette.py lauf [--ziel schwabentor-1122] [--stand DIR] [--repo R] [--fotos 3] [--stufen m1,m2] [--wurzel W] [--ziel_min 10]   (als Job, Skill langer-job)
  kurzkette.py sperre <repo>    -> rc 0: gruenes Ergebnis zum HEAD (und tools/ sauber), sonst rc 8 'KURZKETTE SPERRE: ...'. Ohne Ergebnis zum HEAD zaehlt das des
                                   juengsten Vorfahren mit Ergebnis, wenn dazwischen nur Pfade ohne Kettenbezug liegen (05.12., Zeile nennt sie).
                                   Notausstieg RCPARK_KURZKETTE_NOTAUS=<Grund> -> rc 0, laute Zeile + <wurzel>/notaus.log
  kurzkette.py codestand <repo> -> HEAD und ob tools/ sauber ist
  kurzkette.py ableiten [--stand DIR] [--repo R | --tools T] [--stufen m1,m2] -> Trockenlauf: abgeleitete Stufenliste ('KURZKETTE ERGAENZT: <stufe> (<grund>)')
STUFENLISTE (07.12.2026 TOR124): lauf leitet sie SELBST ab (stufen_ableiten): Stufen mit geaendertem Werkzeug + --stufen (nur Zusatz) + transitiv alle
  teilbaren Leser/Mitschreiber ihrer Ausgaben (Datei-Spur); jede Ergaenzung laut, nicht teilbare als 'NICHT GEPRUEFT'.
  kurzkette.py sammel --repo R --zweig a=2d6a91399 --zweig c=9a2e41820@tools/linien_bauteile.py ...  -> mehrere Zweige nacheinander, je Zone gepaart gegen
                                   den Basislauf (HEAD; ein gruenes Ergebnis zum HEAD mit gleichem Stand/Fotos wird wiederverwendet), Zweig mit Rueckschritt faellt raus
rc lauf: 0 GRUEN, 5 ROT (Liste), 2 verweigert (Stand/Platz/Kette laeuft), 1 Absturz.
"""
import os, re, sys, json, time, shutil, hashlib, argparse, subprocess

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T); sys.path.insert(0, T)
import bauteil_schleife as BS
import ergebnis_wiederverwendung as EW

WURZEL = os.environ.get("RCPARK_KURZKETTE_WURZEL", "/media/oem/rcdaten/rc-park_kurzkette")
PY = "/media/oem/scan/venv-seg/bin/python"
RC_ROT, RC_VERWEIGERT, RC_SPERRE = 5, 2, 8
F1_TOL = 0.05                     # geerbter F1-Rueckschritt zaehlt als NEU, wenn er um mehr als das tiefer liegt als im Stand (ANNAHME 30.11.: 3 statt 8 Fotos streuen so)
GUT_RC_KETTE = (0, 4, 6)          # gesamtkette: 0 alles ok, 4 rote Stufe(n), 6 Bestand/Stufigkeit - Urteile stehen einzeln in den Pruefungen; 3/1 = Abbruch/Absturz
# 07.12.2026 KET107: Absturzmerkmale im Bericht-'fehler' einer Stufe (Texte aus gesamtkette._lauf_einmal) - rc 4 der Kette verdeckt sie sonst; BAU_STUFE = Stufen,
# die das STL schreiben (bauen, bauen_mit_*; 'bauen_stl' ist eine Notiz ohne start)
ABSTURZ_MUSTER = r"Python-Absturz|lief nicht bis zur Ergebniszeile|vom System beendet|ZEITLIMIT"
BAU_STUFE = r"^bauen(_mit_\w+)?$"


# 08.12.2026 (Kurzkette 1208g/h/i: dreimal 'Codestand waehrend des Laufs geaendert: tools/befunde_status.json'): vom Hook/Befund-Werkzeug laufend
# geschriebene ZUSTANDSDATEIEN sind kein Code und machen den Lauf nicht unwiederholbar.
ZUSTANDSDATEIEN = {"tools/befunde_status.json"}


def codestand(repo):
    """-> dict(head, sauber, geaendert[]): HEAD und uncommittete Aenderungen unter tools/ und modelle/*_gen.py."""
    g = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, timeout=60).stdout
    head = g("rev-parse", "HEAD").strip()   # 30.11.: Porcelain nicht strippen (fuehrendes Leerzeichen der 1. Zeile = Statusspalte); erzeugte Doku (*.md, tools/INDEX) ist kein Code
    st = [z[3:] for z in g("status", "--porcelain", "--", "tools", "modelle/*_gen.py").splitlines()
          if z.strip() and not z.rstrip().endswith(".md") and z[3:].strip() not in ZUSTANDSDATEIEN]
    return dict(head=head, sauber=not st, geaendert=st[:20])


def codestand_vergleich(repo, C0, C1):
    """05.12.2026 (Nacht 04./05.12.: Kurzkette main ROT nur wegen Doku-Commit ebf0fb017 CLAUDE.md): HEAD-Wechsel zaehlt nur, wenn sich KETTENRELEVANTE
    Pfade aendern (tools/merge_blocker.relevanz: *.md, .claude/, Doku/ nicht; alles andere relevant). -> (rot oder None, hinweis oder None).
    Hinweis nennt die ignorierten Dateien (nie still gruen)."""
    import merge_blocker as MB
    if C1["geaendert"] != C0["geaendert"]:
        return f"Codestand waehrend des Laufs geaendert ({C0['head'][:12]} -> {C1['head'][:12]}, uncommittet: {', '.join(C1['geaendert'][:5]) or '-'})", None
    if C1["head"] == C0["head"]: return None, None
    R = MB.relevanz(repo, C0["head"], C1["head"])
    if R["relevant"]:
        return (f"Codestand waehrend des Laufs geaendert ({C0['head'][:12]} -> {C1['head'][:12]}, kettenrelevant: {', '.join(R['relevant'][:5])}"
                f"{' ...' if len(R['relevant']) > 5 else ''})"), None
    return None, (f"HEAD-Wechsel ohne Kettenbezug {C0['head'][:12]} -> {C1['head'][:12]} - gleicher Codestand, ignoriert ({len(R['ignoriert'])}): "
                  f"{', '.join(R['ignoriert'][:8])}{' ...' if len(R['ignoriert']) > 8 else ''}")


def ergebnis_vorfahr(repo, head, wurzel=WURZEL, tiefe=200):
    """05.12.2026: kein Ergebnis zum HEAD -> juengster Vorfahr (rev-list, max tiefe) MIT Ergebnis, sofern Vorfahr..HEAD keine kettenrelevanten Pfade aendert.
    -> (commit, ignoriert[]) oder (None, grund). Der erste Vorfahr mit Ergebnis entscheidet (aelteres gruenes Ergebnis hinter einem roten zaehlt nicht)."""
    import merge_blocker as MB
    r = subprocess.run(["git", "-C", repo, "rev-list", f"--max-count={tiefe}", head], capture_output=True, text=True, timeout=60)
    for c in r.stdout.split()[1:]:
        if not os.path.exists(ergebnis_pfad(c, wurzel)): continue
        R = MB.relevanz(repo, c, head)
        if R["relevant"]: return None, f"juengstes Ergebnis {c[:12]}, aber kettenrelevant geaendert: {', '.join(R['relevant'][:5])}"
        return c, R["ignoriert"]
    return None, f"kein Ergebnis in den letzten {tiefe} Commits"


def ergebnis_pfad(head, wurzel=WURZEL):
    return os.path.join(wurzel, "ergebnisse", f"{head}.json")


def rueckschritte_offen(repo, zeit=None):
    """Tor-Befunde (Quelle 'tor', z. B. Bestand-Rueckschritte per .claude/hooks/rueckschritt_waechter.py, und 'rot' vom Rot-Sammler tools/rot_inventar.py) ohne
    Entscheidung -> Liste 'ID: Text [status]' VOLLSTAENDIG. Entscheidung = gebaut/widerlegt ODER gueltig geduldet (Status 'geduldet', 'bis' heute oder spaeter,
    Nutzerzitat; tools/befund_status.py setzen ... --status geduldet). Abgelaufene Duldung sperrt wieder (Zeile 'GEDULDET ABGELAUFEN'); in_arbeit sperrt.
    Logik in befund_status.sperrt_langlauf (eine Stelle fuer Befundliste, Kurzkette, Merge-Sperre; Plan rote_meldungen M5).
    Datei: $RCPARK_BEFUNDE oder <repo>/tools/befunde_status.json. Fehlt/kaputt -> leer (Schnelltest prueft die Datei)."""
    import befund_status as BST
    p = os.environ.get("RCPARK_BEFUNDE") or os.path.join(repo, "tools", "befunde_status.json")
    try: b = json.load(open(p)).get("befunde") or {}
    except (OSError, ValueError, AttributeError): return []
    it = b.items() if isinstance(b, dict) else ((x.get("id", "?"), x) for x in b)
    aus = []
    for k, v in it:
        g = BST.sperrt_langlauf(v, zeit)
        if g: aus.append(f"{k}: {v.get('text', '')} [{g if g.startswith('GEDULDET') else v.get('status')}]")
    return aus


def sperre(repo, wurzel=WURZEL, zeit=None):
    """-> (rc, text). 0 = Langlauf darf starten. zeit (datetime, Standard jetzt) nur fuer Tests der Duldungsfrist."""
    # Nutzer 01.12.2026: "Alle Rueckschritte muessen bearbeitet werden. Erst dann darf ein neuer Loop laufen." - gilt auch beim Notausstieg.
    # 04.12.2026 M5: Dauerhafte Ausnahme = Befundstatus 'geduldet' (bis + Zitat, tools/befund_status.py) - ein eingetragener Befund bestraft den Eintragenden nicht mehr.
    offen = rueckschritte_offen(repo, zeit)
    # NOTWEG fuer EINEN Lauf (Nutzer 04.12.2026 "Lauf starten + Tuer parallel", rueckwaertskompatibel): Ausnahme NUR je benannter Befund-ID und NUR mit Nutzerzitat,
    # Befund bleibt offen. RCPARK_RUECKSCHRITT_GEDULDET="TOR55,TOR56|<Nutzerzitat mit Datum>"; ohne Zitat oder fuer nicht genannte IDs sperrt es weiter.
    gd = os.environ.get("RCPARK_RUECKSCHRITT_GEDULDET", "")
    ids, _, zitat = gd.partition("|")
    ids = {x.strip() for x in ids.split(",") if x.strip()}
    if offen and ids and len(zitat.strip()) >= 10:
        geduldet = [x for x in offen if x.split(":", 1)[0] in ids]
        offen = [x for x in offen if x.split(":", 1)[0] not in ids]
        if geduldet:
            t = f"RUECKSCHRITT GEDULDET (Nutzer: {zitat.strip()}) {time.strftime('%Y-%m-%d %H:%M:%S')}: " + "; ".join(geduldet)
            try:
                os.makedirs(wurzel, exist_ok=True); open(os.path.join(wurzel, "notaus.log"), "a").write(t + "\n")
            except OSError: pass
            print("WARNUNG " + t)
    if offen: return RC_SPERRE, (f"RUECKSCHRITT-SPERRE: {len(offen)} Tor-Befund(e) ohne Entscheidung (gebaut/widerlegt mit Beleg, oder Nutzer duldet: "
                                 f"tools/befund_status.py setzen <ID ...> --status geduldet --bis JJJJ-MM-TT --zitat '<Nutzerzitat mit Datum>') - erst bearbeiten, dann neuer Lauf:\n- "
                                 + "\n- ".join(offen))
    na = os.environ.get("RCPARK_KURZKETTE_NOTAUS")
    if na:
        t = f"KURZKETTE NOTAUSSTIEG: RCPARK_KURZKETTE_NOTAUS='{na}' - Langlauf startet OHNE Kurzkette ({repo}, {time.strftime('%Y-%m-%d %H:%M:%S')})"
        try:
            os.makedirs(wurzel, exist_ok=True); open(os.path.join(wurzel, "notaus.log"), "a").write(t + "\n")
        except OSError: pass
        return 0, t
    C = codestand(repo)
    if not C["head"]: return RC_SPERRE, f"KURZKETTE SPERRE: {repo} ist kein git-Repo"
    if not C["sauber"]: return RC_SPERRE, f"KURZKETTE SPERRE: uncommittete Aenderungen unter tools/ ({', '.join(C['geaendert'][:5])}) - erst committen, dann Kurzkette zum Commit"
    p = ergebnis_pfad(C["head"], wurzel); bez = C["head"]; zusatz = ""
    if not os.path.exists(p):          # 05.12.2026: reine Doku-Commits nach dem Ergebnis (*.md, .claude/, Doku/) = gleicher Codestand
        v, ign = ergebnis_vorfahr(repo, C["head"], wurzel)
        if v:
            p, bez = ergebnis_pfad(v, wurzel), v
            zusatz = f" - HEAD {C['head'][:12]} unterscheidet sich nur ohne Kettenbezug ({len(ign)} Dateien: {', '.join(ign[:5])}{' ...' if len(ign) > 5 else ''})"
        else: zusatz = f" ({ign})"
    try: E = json.load(open(p))
    except (OSError, ValueError): return RC_SPERRE, f"KURZKETTE SPERRE: kein Kurzketten-Ergebnis zum Commit {C['head'][:12]}{zusatz} - zuerst: tools/kurzkette.py lauf --repo {repo} (Job)"
    if not E.get("gruen"): return RC_SPERRE, f"KURZKETTE SPERRE: Kurzkette zum Commit {bez[:12]} ROT{zusatz}: " + "; ".join(E.get("rot") or [])[:300]
    return 0, f"KURZKETTE gruen zum Commit {bez[:12]} ({E.get('zeit')}, {E.get('dauer_min')} min){zusatz}"


def _schluessel(x):
    """'fenster_tuer_f04 F1 0.79->0.27' -> ('fenster_tuer_f04', 0.27); 'BAUTEIL fenster f01 (...) fehlt ...' -> (Text bis 'fehlt'/'Hoehe'/Zahl, None)."""
    m = re.match(r"(.*?) F1 [0-9.]+->([0-9.]+)", x)
    if m: return m.group(1), float(m.group(2))
    return re.split(r" fehlt| Hoehe | Tiefensprung| NICHT GEMESSEN| \d+->", x)[0], None


def neue_rueckschritte(neu, stand, gepaart=None):
    """Rueckschritte dieses Laufs, die der eingefrorene Stand NICHT schon hatte (geerbte rote Bauteile sind Sache des vollen Laufs/Bauteil-Agenten;
    die Kurzkette sperrt nur, was DIESER Commit verschlechtert). F1-Eintraege: neu, wenn > F1_TOL tiefer als im Stand.
    gepaart = {zone: F1 des STAND-STLs, in DIESEM Lauf mit denselben Fotos und demselben Messcode gemessen} (stand_gegenmessung). 04.12.2026 KET54: der Stand
    stand_20261201_221443 hatte fenster_tuer_f04 im vollen Lauf (8 Fotos) als MESSARTEFAKT (eigener Bereich 0,727 -> 0,629, vereinigt 'gleich') - also NICHT in
    seiner Rueckschritt-Liste; die Kurzkette (3 Fotos) mass 0,756 -> 0,587/0,579 und meldete das als NEU, obwohl das Stand-STL selbst mit denselben 3 Fotos
    0,596 hat (Bisect Kurzkette je Codestand: Stand-Code 1fce7d860 0,608 'gleich', e5e409309 Werkstein-Umriss 0,593, ea107dc63 Messzonen-Auswahl 0,579 -
    zusammen -0,029 < F1_TOL, Urteil kippt nur, weil d = -0,16 am Stand schon auf der Schwelle lag). Liegt fuer eine Zone eine gepaarte Messung vor,
    entscheidet sie (gleiches Protokoll schlaegt 8-Foto-Liste): neu nur, wenn F1 > F1_TOL unter dem Stand-STL liegt."""
    S = {}
    for x in stand or []:
        k, v = _schluessel(str(x)); S[k] = v
    G = gepaart or {}
    out = []
    for x in neu or []:
        k, v = _schluessel(str(x))
        if v is not None and G.get(k) is not None:
            if v < G[k] - F1_TOL: out.append(str(x))
            continue
        if k not in S or (v is not None and S[k] is not None and v < S[k] - F1_TOL): out.append(str(x))
    return out


def stand_gegenmessung(ctx, zonen):
    """GEPAARTER STAND-BEZUG (04.12.2026, KET54): das eingefrorene Stand-STL mit DENSELBEN Argumenten wie das Bestand-Tor dieses Laufs messen (ALLE Zonen des
    Laufs - bestand_tor --max_fotos waehlt je Zone die Fotos, die in den meisten Zonen vorkommen; mit nur den roten Zonen kaeme ein anderer Fotosatz heraus
    (Probe 212cd2144: 113426/114112/114122 statt 114112/114122/153335, Bestand-F1 0,777 statt 0,756) -, --max_fotos, Code dieses Commits; nur --stl anders).
    Nur wenn nach der Stand-Liste noch F1-Rueckschritte als NEU gelten (kostet sonst nichts). Schreibt nur nach <aus>/stand_bezug/ (eigener Bericht, Diff,
    Zonen-STLs; --teilbau: Bestand wird nie fortgeschrieben). -> ({zone: F1 Stand-STL}, Grund-Text oder None) fuer die Zonen in 'zonen', nur wenn der
    Bestand-F1 beider Messungen gleich ist (gleiche Fotos). Fehlschlag/anderer Fotosatz -> Zone fehlt + Grund: der Aufrufer behaelt das Urteil NEU."""
    oj = json.load(open(os.path.join(ctx["R"], "modelle", ctx["ziel"], "objekt.json")))
    stl_s = os.path.join(ctx["stand"], "repo", oj.get("stl") or f"modelle/stl/{ctx['ziel']}_1-87.stl")
    if not os.path.isfile(stl_s): return {}, f"Stand-STL fehlt ({stl_s})"
    sb = os.path.join(ctx["aus"], "stand_bezug"); os.makedirs(os.path.join(sb, "teile"), exist_ok=True); aus_j = os.path.join(sb, "bestand_tor_stand.json")
    cmd = bestand_cmd(ctx) + ["--stl", stl_s, "--aus", aus_j, "--diff_aus", os.path.join(sb, "bestand_diff_stand.json"), "--teile_dir", os.path.join(sb, "teile")]
    with open(os.path.join(ctx["aus"], "kurzkette.log"), "a") as L:
        L.write(f"\n[{time.strftime('%H:%M:%S')}] stand_gegenmessung (Stand-STL, gleiche Fotos): {' '.join(cmd)}\n"); L.flush()
        rb = subprocess.run(cmd, cwd=ctx["R"], stdout=L, stderr=subprocess.STDOUT, env=ctx.get("env") or os.environ, timeout=3600).returncode
    J = _lade(aus_j)
    if rb not in (0, 2, 5) or not J: return {}, f"Stand-Gegenmessung rc {rb} ohne Bericht ({aus_j})"
    N = (_lade(os.path.join(ctx["R"], "modelle", ctx["ziel"], "audit", "bestand_tor.json")) or {}).get("zonen") or {}
    out, anders = {}, []
    for z in zonen:
        e, n = (J.get("zonen") or {}).get(z) or {}, N.get(z) or {}
        if e.get("neu") is None or e.get("alt") is None or n.get("alt") is None: anders.append(f"{z} nicht gemessen"); continue
        if abs(e["alt"] - n["alt"]) > 0.005: anders.append(f"{z} anderer Fotosatz (Bestand-F1 {e['alt']:.3f} gegen {n['alt']:.3f})"); continue
        out[z] = e["neu"]
    return out, ("; ".join(anders) or None)


def _lade(p):
    try: return json.load(open(p))
    except (OSError, ValueError): return None


def neue_stufen(S, karte, tools):
    """NEUE STUFE SEIT DEM STAND (10.12.2026, Planschritt M1: Kurzkette kurz_20261210_113528 'umgang_eckbeleg_rc': None - die am 10.12. eingebaute Stufe
    bauplan_umgang_eckbeleg stand nicht im Stand vom 07.12., zweig_stufen/planen gehen nur ueber S['stufen'], bauteil_schleife.entscheid gab still rc None
    zurueck; der Umgang wurde ohne eck_beleg gebaut, alle Ecken offen). Klasse: eine Stufe, deren Werkzeug der eingefrorene volle Lauf nie erreicht hat, laeuft
    in keiner Kurzkette, bis ein voller Lauf neu eingefroren ist.
    Regel: Stufe in der Karte von tools/gesamtkette.py, nicht im Stand, Gruppe mit Guard (keine Bauten/IMMER/Muster 'x*'), und mindestens ein DIREKTES Werkzeug
    kommt in keinem code_stand_teile des Standes vor (= Datei war fuer den vollen Lauf unerreichbar/neu). Stufen, deren Werkzeug der Stand kennt, liefen im vollen
    Lauf nur wegen ihrer Bedingung nicht - die bleiben draussen (wie im vollen Lauf).
    -> ({teilbar: grund}, {nicht_teilbar: grund})."""
    bekannt = set()
    for e in S["stufen"].values():
        t = e.get("code_stand_teile")
        if isinstance(t, dict): bekannt |= set(t)
        bekannt |= {os.path.basename(w) for w in e.get("werkzeuge") or []}
    ja, nein = {}, {}
    for n, e in sorted(karte.items()):
        if n.endswith("*") or n in S["stufen"] or n.startswith(("bauen", "abnahme_nach")) or n in BS.IMMER or n.startswith(BS.IMMER_PRAEFIX): continue
        if e.get("gruppe") not in BS.GUARD_GRUPPEN or not e.get("werkzeuge"): continue
        w = [x for x in e["werkzeuge"] if os.path.basename(x) not in bekannt]
        if not w: continue
        g = f"NEUE Stufe seit dem Stand (Werkzeug {', '.join(w)} im eingefrorenen Lauf nie erreicht)"
        (ja if e["gruppe"] in BS.TEIL_GRUPPEN else nein)[n] = g
    return ja, nein


def stufen_ableiten(stand, tools, hand=()):
    """STUFENLISTE SELBST ABLEITEN (07.12.2026, Befund TOR124: Kurzkette kurz_20261207_152114 auf int-integration-1207e GRUEN, obwohl bauplan_vordach_profil
    nicht lief - bauplan_vorbauten schrieb vorbauten_auto.json neu (z_anschluss 20,25), vordach_profil.json blieb 17,03 aus dem Stand, STL-Vordach flach).
    Klasse: nachgelagerte LESER einer neu gerechneten Stufe blieben still eingefroren; die Liste kam von Hand (Skill sammel-kurzkette).
    (1) Stufen, deren DIREKTES Werkzeug der Code in 'tools' gegen den Stand aendert (code_stand_teile des Standes, Regel wie zweig_stufen: nur Kopf der Stufe),
    (2) die Hand-Liste 'hand' (wird nur ERGAENZT), (3) transitiv jede spaetere teilbare Stufe, die eine Ausgabe einer laufenden Stufe LIEST oder mitschreibt
    (Datei-Spur stufen_spur.jsonl: eingaben/ausgaben je Stufe; BS.planen(lesend=True) -> BS.folgestufen).
    -> dict(kurz=[Muster fuer planen], laufen=[...], plan=P, ergaenzt={stufe: grund} (nicht in 'hand'), nicht_geprueft=[Text], unbekannt=[...], sekunden).
    Nicht teilbare geaenderte/lesende Stufen (Gruppe fassaden) -> 'nicht_geprueft' (die Kurzkette kann sie NICHT pruefen, erst der volle Lauf)."""
    t0 = time.time(); hand = [s for s in hand if s]
    C = {}                                                                       # Code-Stand je Werkzeugsatz nur einmal (zwei planen-Aufrufe, Ziel < 10 s)
    P0 = BS.planen(stand, "kurzkette", tools, kurz=list(hand), cache=C)
    geaendert = {d.lstrip("+-") for dif in (P0.get("veraltet_teile") or {}).values() for d in dif}
    ja, nein = zweig_stufen(stand, tools, tools, geaendert)
    # 12.12.2026 (fortgeschriebener Stand stand_20261212_102242): 'geaendert' ist die Vereinigung der Diffs ALLER veralteten Stufen - eine Stufe, deren eigener
    # Code-Stand gleich ist (frisch gerechnet), wurde trotzdem ergaenzt, weil ihr Werkzeug im Diff einer ANDEREN veralteten Stufe stand (bauplan_vorbauten). Nur eigene.
    ve_ = P0.get("veraltet") or {}
    ja = [n for n in ja if n in ve_]; nein = [(n, g) for n, g in nein if n in ve_]
    S = json.load(open(os.path.join(stand, "stand.json"))); karte = BS.stufen_karte(open(os.path.join(tools, "gesamtkette.py")).read())
    werk = lambda n: [w for w in (BS.karte_eintrag(karte, n) or {}).get("werkzeuge") or (S["stufen"].get(n) or {}).get("werkzeuge") or [] if w in geaendert]
    ergaenzt = {n: f"Werkzeug {', '.join(werk(n))} gegen den Stand geaendert" for n in ja if not BS.passt(n, hand)}
    neu_ja, neu_nein = neue_stufen(S, karte, tools)                              # 10.12.2026 M1: Stufe NEU seit dem Stand lief nie (umgang_eckbeleg_rc None)
    ergaenzt.update({n: g for n, g in neu_ja.items() if not BS.passt(n, hand)})
    # 12.12.2026 (bauteil_schleife.fortschreiben): im Stand FEHLGESCHLAGENE teilbare Stufe ist nie frisch. Gleicher Code + keine neu gerechnete Eingabe = gleiches
    # Ergebnis; ein Neurechnen zog am echten Stand stand_20261212_102242 ueber die Leser (bauplan_oeffnungen_aussen -> rueckwand -> objekt.json) 58 statt 4 Stufen
    # nach. Darum: laut gemeldet + in 'veraltet' (Ergebnis: veraltet_nicht_nachgezogen), neu gerechnet nur mit RCPARK_KURZKETTE_FEHLGESCHLAGEN=1 oder wenn
    # Code/Eingabe sie ohnehin nachziehen.
    fehl = {n: f"im Stand fehlgeschlagen (rc {e.get('rc')}, {e.get('quelle') or 'basis'})" for n, e in S["stufen"].items()
            if e.get("fehlgeschlagen") and not BS.passt(n, hand) and not n.startswith(("bauen", "abnahme_nach")) and n not in BS.IMMER
            and not n.startswith(BS.IMMER_PRAEFIX) and (BS.karte_eintrag(karte, n) or e).get("gruppe") in BS.TEIL_GRUPPEN}
    if os.environ.get("RCPARK_KURZKETTE_FEHLGESCHLAGEN") == "1": ergaenzt.update({n: g for n, g in fehl.items() if n not in ergaenzt})
    kurz = list(hand) + sorted(ergaenzt)
    P = BS.planen(stand, "kurzkette", tools, kurz=kurz, lesend=True, cache=C)
    for n, g in sorted((P.get("gelesen") or {}).items()):
        if not BS.passt(n, hand): ergaenzt[n] = g
    ng = [f"Stufe {n} (Gruppe {g}): Werkzeug {', '.join(werk(n))} geaendert - nicht teilbar, von der Kurzkette NICHT geprueft" for n, g in nein]
    ng += [f"Stufe {n}: {g} - nicht teilbar, von der Kurzkette NICHT geprueft" for n, g in P.get("nicht_geprueft") or []]
    ng += [f"Stufe {n}: {g} - nicht teilbar, von der Kurzkette NICHT geprueft" for n, g in sorted(neu_nein.items())]
    return dict(kurz=kurz, laufen=P["laufen"], plan=P, ergaenzt=ergaenzt, nicht_geprueft=ng, unbekannt=P.get("folge_unbekannt") or [],
                fehlgeschlagen={n: g for n, g in fehl.items() if n not in P["laufen"]},
                sekunden=round(time.time() - t0, 1))


# 11.12.2026 (Klassen-Absicherung MM73 fuer Pruefstufen): Stufen, die kurzkette.auswerten NACH dem Bau selbst aufruft (nicht ueber gesamtkette, daher nicht in
# stufen_ableiten). Reihenfolge = Aufrufreihenfolge in auswerten; tools/test_kurzkette_tiefenprobe.py prueft Quelltext + Laufzeit (Stufe laeuft wirklich).
PRUEFSTUFEN = (("kamera_kanten_guete", "kanten_guete_kurz", "immer (RCPARK_KANTEN_GUETE=0 aus)"),
               ("bestenliste_tor", "bestenliste_pruefung", "immer"),
               ("erfindung_tor", "erfindung_pruefung", "wenn ANNAHME-Register da"),
               ("abweichungsfinder_liste", "finder_liste", "lauf ohne Fliessband (RCPARK_KURZKETTE_FINDER=0 aus)"),
               ("tiefenprobe_flecken", "tiefenprobe_kurz", "nach abweichungsfinder_liste (RCPARK_KURZKETTE_TIEFENPROBE=0 aus)"),
               ("flecken_rangliste", "flecken_rangliste_kurz", "nach abweichungsfinder_liste, reine Ausgabe (Fehler nur laut, nie Abbruch)"),
               ("massliste_tor", "massliste_tor_kurz", "nach Bau, wenn Uhr-/Dach-Punktmasse vorliegen"),
               ("methoden_messpruefer", "messpruefer_kurz", "immer, reine Ausgabe"))


def ableitung_melden(A):
    """Laute Zeilen der Ableitung (Log der Kurzkette, Trockenlauf)."""
    print("KURZKETTE PRUEFSTUFEN NACH DEM BAU (kurzkette.auswerten): " + ", ".join(f"{n} [{b}]" for n, _, b in PRUEFSTUFEN), flush=True)
    for n, g in sorted(A["ergaenzt"].items()): print(f"KURZKETTE ERGAENZT: {n} ({g})", flush=True)
    for n, g in sorted((A["plan"].get("mitgezogen") or {}).items()): print(f"KURZKETTE MITGEZOGEN (TOR103, gleiche Ausgabe): {n}: {g}", flush=True)
    for x in A["nicht_geprueft"]: print(f"KURZKETTE NICHT GEPRUEFT: {x}", flush=True)
    for n, g in sorted((A.get("fehlgeschlagen") or {}).items()): print(f"KURZKETTE FEHLGESCHLAGEN IM STAND, NICHT NEU GERECHNET: {n} ({g}; RCPARK_KURZKETTE_FEHLGESCHLAGEN=1 rechnet neu)", flush=True)
    s = (A["plan"].get("dauer") or {}).get("stufen_s")
    print(f"KURZKETTE ABLEITUNG: {len(A['laufen'])} Stufen ({len(A['ergaenzt'])} ergaenzt, Stufenzeit im vollen Lauf ~{round((s or 0) / 60, 1)} min), "
          f"Ableitung {A['sekunden']} s", flush=True)


def vorzieh_plan(ziel, stand, aus, wurzel=WURZEL, spur=None, min_s=None):
    """KURZKETTE NEBENEINANDER (07.12.2026, kurz_20261207_181903: 44,4 min > Ziel 10, Last 4/28 Threads, GPU 0 %; gesamtkette lud Planer/Vorziehen im Teilbau nie).
    Vorhandene Mechanik tools/vorziehen.py (Overlay-Namensraum, Uebernahme an der alten Stelle oder VERWORFEN -> linear; Budget/Bedarf wie Fliessband),
    KEINE zweite Planerlogik: vorziehen.plan_bilden auf (1) Befehle + Dauern des JUENGSTEN frueheren Kurzlaufs auf DEMSELBEN Stand (<vorlauf>/daten/
    stufen_befehle.jsonl, gesamtkette_bericht.json), (2) Abhaengigkeiten aus der Datei-Spur des vollen Laufs (spur, Pfadraum stand.json repo/daten/Bestand),
    (3) Pfade des Vorlaufs -> dieser Ausgabeordner. Stufenwahl allein aus Spur/Bedarf/Dauer (kein Stufenname hier). Ein falscher Plan kostet nur Zeit:
    jede Abweichung (Befehl, Eingabe geaendert, Schreiben ausserhalb) verwirft das Vorziehen und die Stufe rechnet linear.
    -> (Planpfad <aus>/vorziehen_plan.json oder None, Zeile)."""
    import vorziehen as VZ
    st = os.path.abspath(stand); basis = os.path.join(wurzel, ziel); v = None
    for n in sorted(os.listdir(basis) if os.path.isdir(basis) else [], reverse=True):
        d = os.path.join(basis, n)
        if not n.startswith("kurz_") or os.path.realpath(d) == os.path.realpath(aus): continue
        if not all(os.path.exists(os.path.join(d, "daten", f)) for f in ("stufen_befehle.jsonl", "gesamtkette_bericht.json")): continue
        if os.path.abspath(str((_lade(os.path.join(d, "plan.json")) or {}).get("stand"))) != st: continue
        v = d; break
    if not v: return None, f"VORZIEHEN-PLAN: kein frueherer Kurzlauf mit Befehlen auf Stand {stand} unter {basis} (Vorlauf fehlt) - Stufen linear"
    if not (spur and os.path.exists(spur)): return None, f"VORZIEHEN-PLAN: Datei-Spur fehlt ({spur}) - Stufen linear"
    S = _lade(os.path.join(stand, "stand.json")) or {}
    sw = [x for x in (S.get("repo"), S.get("daten") and os.path.realpath(S["daten"]), os.path.join(os.environ.get("RCPARK_BESTAND_DATEN", "/media/oem/rcdaten/rc-park_bestand"), ziel)) if x]
    bf = os.path.join(v, "daten", "stufen_befehle.jsonl")
    try: job = json.loads(open(bf).read().strip().splitlines()[-1]).get("job") or ""
    except (OSError, ValueError, IndexError): job = ""
    try:
        PL = VZ.plan_bilden(os.path.join(v, "daten", "gesamtkette_bericht.json"), spur, bf, ziel, job, wurzeln=sw, lauf_wurzeln=[aus],
                            ersetzen={v: aus}, **({"min_s": min_s} if min_s is not None else {}))
    except Exception as e: return None, f"VORZIEHEN-PLAN FEHLER {type(e).__name__}: {e} (Vorlauf {v}) - Stufen linear"
    PL["vorlauf"] = v
    p = os.path.join(aus, "vorziehen_plan.json"); json.dump(PL, open(p, "w"), indent=1, ensure_ascii=False)
    return p, (f"VORZIEHEN-PLAN: {len(PL['pakete'])} Stufen vorziehbar (" + ", ".join(f"{e['stufe']} vor {e['start_vor']}" for e in PL["pakete"])[:400]
               + f"); Vorlauf {os.path.basename(v)}, Spur {spur}; nicht: " + ", ".join(f"{g} {len(x)}" for g, x in PL["nicht"].items()) + f" -> {p}")


def lauf(ziel, stand=None, repo=ROOT, fotos=3, stufen=(), wurzel=WURZEL, ziel_min=10.0, kette_cmd=None, getrennt=False):
    """getrennt=True (FLIESSBAND, Sammel-Kurzkette): die Kette baut OHNE Bestand-Tor und lauf() gibt den Kontext zurueck; auswerten(ctx) misst danach
    (bestand_tor auf dem fertigen STL) und prueft - so kann der naechste Zweig schon bauen, waehrend dieser misst."""
    t0 = time.time(); rot = []; C0 = codestand(repo)
    sw_z, sw_rot = startwaechter(repo); print(sw_z, flush=True)                      # 08.12.2026 Fall 1208f: Orchestrator != Repo-Kopie -> ROT, laut
    for r_ in sw_rot: print(f"KURZKETTE ROT/ABBRUCH-WARNUNG: {r_}", flush=True)
    rot += sw_rot
    if not C0["sauber"]: rot.append(f"Codestand nicht committet (tools/: {', '.join(C0['geaendert'][:5])}) - Ergebnis gehoert zu keinem Commit")
    if BS.kette_laeuft(ziel): raise BS.Verweigert(f"es laeuft gerade eine Kette fuer {ziel}")
    mg_ok, mg_z, MG = messgeraet_vorab(repo, ziel, env=None if not getrennt else {"RCPARK_KURZKETTE_FINDER": "0"}); print(f"KURZKETTE {mg_z}", flush=True)
    if not mg_ok: raise BS.Verweigert(mg_z)                                          # 17.12.2026 P0-C: vor Kopie und Bau, kein Lauf mit fremdem Lineal
    stand = os.path.abspath(stand or BS.neuester_stand(ziel, BS.WURZEL))
    ok_h, zh = BS.huelle_pruefen(stand)
    if not ok_h: raise BS.Verweigert(f"Stand {stand} nicht geschlossen: " + " | ".join(zh[:4]))
    if BS.verknuepft_im_stand(stand, ziel): raise BS.Verweigert(f"Stand {stand} nicht eingefroren (Verknuepfung statt Kopie)")
    SM = os.path.join(stand, "repo", "modelle", ziel)
    if not os.path.exists(os.path.join(SM, "referenz_hand.json")): rot.append(f"referenz_hand.json fehlt im Stand ({SM}) - Handvergleich liefe nicht (Fall 1122: 21 Laeufe still)")
    S = json.load(open(os.path.join(stand, "stand.json")))
    A = stufen_ableiten(stand, os.path.join(repo, "tools"), list(stufen)); P = A["plan"]        # 07.12.2026 TOR124: Liste selbst ableiten, Hand-Liste nur Zusatz
    ableitung_melden(A)
    B_ = _lade(os.path.join(SM, "bestand", "bestand.json")) or {}; BT_stand = (_lade(os.path.join(SM, "audit", "bestand_tor.json")) or {}).get("rueckschritt") or []
    P["zonen"] = sorted((B_.get("zonen") or {}).keys()) or [""]
    aus = os.path.join(wurzel, ziel, f"kurz_{time.strftime('%Y%m%d_%H%M%S')}"); os.makedirs(os.path.dirname(aus), exist_ok=True)
    BS._platz(os.path.dirname(aus), sum(BS._groesse(os.path.join(stand, x)) for x in ("repo", "daten", "aussen")))
    os.makedirs(aus)
    bz = os.path.join(aus, "bauweise_stand.json")
    subprocess.run([sys.executable, "-I", os.path.join(T, "bauweise_bilanz.py"), SM, "--aus", bz, "--ohne_vergleich"], capture_output=True, text=True, timeout=120)
    BZ0 = _lade(bz) or {}          # GEPAART (TOR84): Stand mit DERSELBEN Zaehlregel (Code dieses Zweigs) neu gezaehlt, nicht der gespeicherte Wert des Stands
    print(f"KURZKETTE BAUWEISE-BEZUG: Stand neu gezaehlt mit Zaehlregel {BZ0.get('regel') or 'r1'} ({os.path.join(T, 'bauweise_bilanz.py')}): {BZ0.get('x')}/{BZ0.get('N')}"
          + (f" (gespeichert im Stand {(_lade(os.path.join(SM, 'audit', 'bauweise_bilanz.json')) or {}).get('x')}/{(_lade(os.path.join(SM, 'audit', 'bauweise_bilanz.json')) or {}).get('N')})"), flush=True)
    t_kopie = time.time(); R = BS.ueberlagerung(stand, aus, ziel, S["repo"], os.path.join(repo, "tools")); t_kopie = round(time.time() - t_kopie)
    P.update(repo=R, daten=os.path.join(aus, "daten"), aus=aus, bauteil="kurzkette", ergaenzt=A["ergaenzt"], nicht_geprueft_text=A["nicht_geprueft"]); pj = os.path.join(aus, "plan.json"); json.dump(P, open(pj, "w"), indent=1, ensure_ascii=False)
    oj = json.load(open(os.path.join(R, "modelle", ziel, "objekt.json"))); stl = os.path.join(R, oj.get("stl") or f"modelle/stl/{ziel}_1-87.stl")
    print(f"KURZKETTE {ziel}: Commit {C0['head'][:12]}, Stand {stand}, Stufen {P['laufen'] or 'keine (nur Generator)'}, veraltet nicht nachgezogen {len(P['veraltet'])}, "
          f"{len(P['zonen'])} Zonen x {fotos} Fotos, Kopie {t_kopie} s -> {aus}", flush=True)
    if P.get("folge_unbekannt") or not os.path.exists(str(P.get("spur"))):
        print(f"KURZKETTE WARNUNG Folgestufen ohne Datei-Spur ({len(P.get('folge_unbekannt') or [])}: {', '.join((P.get('folge_unbekannt') or [])[:8])}) - "
              f"verlorene Anreicherung dort nicht ausschliessbar; Spur: {P.get('spur')}", flush=True)
    vz_p, vz_z = vorzieh_plan(ziel, stand, aus, wurzel=wurzel, spur=P.get("spur")); print(vz_z, flush=True)      # 07.12.2026: unabhaengige Stufen nebeneinander
    env = dict(beschleuniger_umgebung(os.environ, aus), RCPARK_TEILBAU="1", RCPARK_BAUWEISE_VERGLEICH=bz, RCPARK_BESTAND_MAX_FOTOS=str(fotos), **({"OHNE_BESTAND_TOR": "1"} if getrennt else {}),
               **({"RCPARK_VORZIEHEN_PLAN": vz_p} if vz_p else {}))
    t_k = time.time()
    cmd = kette_cmd or [PY, "-u", "-I", os.path.join(R, "tools", "gesamtkette.py"), P.get("quelle") or ziel, "--ziel", ziel, "--ab", P["ab"], "--bis", "bauplan", "--teilbau", pj]
    import kette_codestand as KC; SW = KC.schalter(env)                     # 16.12.2026 P-D: Schalter des Laufs sichtbar (kurz_20261215_170753 RCPARK_FORM_WAHL stand nirgends)
    WA = sorted(os.listdir(os.path.join(R, "modelle", ziel, "wahlen"))) if os.path.isdir(os.path.join(R, "modelle", ziel, "wahlen")) else []
    print(f"KURZKETTE SCHALTER DES LAUFS: {' '.join(f'{k}={v}' for k, v in SW.items()) or 'keine'}; Nutzerwahlen {', '.join(WA) or 'keine'}", flush=True)
    with open(os.path.join(aus, "kurzkette.log"), "w") as L:
        L.write(f"SCHALTER DES LAUFS (kurzkette): {' '.join(f'{k}={v}' for k, v in SW.items()) or 'keine'}\nNUTZERWAHLEN (modelle/{ziel}/wahlen): {', '.join(WA) or 'keine'}\n"); L.flush()
        rk = subprocess.run(cmd, cwd=R, stdout=L, stderr=subprocess.STDOUT, env=env).returncode
    t_k = round(time.time() - t_k)
    ctx = dict(ziel=ziel, stand=stand, repo=repo, fotos=fotos, wurzel=wurzel, ziel_min=ziel_min, t0=t0, rot=rot, C0=C0, SM=SM, P=P, BT_stand=BT_stand, aus=aus, bz=bz,
               R=R, stl=stl, rk=rk, t_k=t_k, t_kopie=t_kopie, getrennt=getrennt, env=env, schalter=SW, nutzerwahlen=WA, kette_echt=kette_cmd is None,
               messgeraet=dict(MG or {}, zeile=mg_z), finder_version=(MG or {}).get("finder_version"),
               finder_liste=not getrennt and os.environ.get("RCPARK_KURZKETTE_FINDER", "1") != "0",
               kanten_guete=not getrennt and os.environ.get("RCPARK_KANTEN_GUETE", "1") != "0",
               tiefenprobe=not getrennt and os.environ.get("RCPARK_KURZKETTE_TIEFENPROBE", "1") != "0")      # M1d: Fliessband ohne (GPU/RAM neben dem naechsten Bau)     # Sammel/Fliessband: kein Finder (7,4 GB neben dem naechsten Bau)
    if getrennt: return ctx
    ap_ = auslastung_auswertung(P["daten"], env)                             # 16.12.2026 P-O: Auswertung (Finder ...) mitmessen - die Messung der gesamtkette endete schon
    try: return auswerten(ctx)
    finally: auslastung_ende(ap_)


def auslastung_auswertung(daten, env, takt=10.0):
    """P-O 16.12.2026 (kurz_20261216_182027: letzte Auslastungsprobe 18:45:26, Finder ab 18:47:39 -> Auswertung ~20 min ungemessen): tools/auslastung_messen.py
    haengt an der gesamtkette (--eltern) und endet mit ihr. Fuer die Auswertung zweite Messung mit --eltern = Kurzkette in DIESELBE <daten>/auslastung/<job>.jsonl
    (auslastung_messen haengt an). Wie gesamtkette nur mit RCPARK_JOB, RCPARK_AUSLASTUNG=0 schaltet ab. -> Popen oder None; nie ein Kettenfehler (laut)."""
    job = env.get("RCPARK_JOB")
    if not job or env.get("RCPARK_AUSLASTUNG") == "0": return None
    try:
        return subprocess.Popen([sys.executable, "-I", os.path.join(T, "auslastung_messen.py"), os.path.join(daten, "auslastung", job + ".jsonl"), "--eltern", str(os.getpid()),
                                 "--takt", str(takt)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e: print(f"WARNUNG Auslastungsmessung der Auswertung nicht gestartet: {type(e).__name__}: {e}", flush=True); return None


def auslastung_ende(p):
    if p is None: return
    try: p.terminate(); p.wait(timeout=30)
    except Exception:
        try: p.kill()
        except Exception: pass


def bestand_cmd(ctx):
    """Bestand-Tor wie gesamtkette.ende_auftraege im Teilbau (--nur_zonen/--teilbau/--max_fotos)."""
    P = ctx["P"]
    return [PY, "-W", "ignore", "-I", "tools/bestand_tor.py", os.path.join("modelle", ctx["ziel"], "objekt.json"), "--daten", P["daten"],
            "--nur_zonen", ",".join(P["zonen"]), "--teilbau", P["bauteil"], "--max_fotos", str(ctx["fotos"])]


def stufen_pruefung(bericht, stl, t0):
    """07.12.2026 KET107 (Lauf kurz2 kurz_20261207_024858 GRUEN trotz rc-1-Absturz von bauen_mit_wolkenkoerpern/bauen_mit_hoehen): gesamtkette faengt
    Stufen-Abstuerze ab (Bericht ok=False + fehler, Log 'FEHLER: Python-Absturz', kein 'Traceback') und endet mit rc 4 = 'rote Stufe' - fuer die Kurzkette
    nicht von einem roten Pruefstand unterscheidbar; das STL der FRUEHEREN Baustufe war 'neuer als der Start'. Darum aus dem Kettenbericht DIESES Laufs
    (Schritte mit start >= t0): -> Liste ROT-Zeilen: je Stufe mit Absturzmerkmal (ABSTURZ_MUSTER im fehler, rc < 0 = Signal, rc 124 = Zeitlimit)
    'STUFE ABGESTUERZT <name>', und 'STL ALTSTAND', wenn das STL aelter ist als der Start der LETZTEN Baustufe (BAU_STUFE). Bericht fehlt/kaputt -> []
    (die Pruefungen 'STL neuer als Start'/Log bleiben)."""
    try: S = [s for s in json.load(open(bericht)).get("schritte") or [] if isinstance(s, dict) and isinstance(s.get("start"), (int, float)) and s["start"] >= int(t0)]
    except (OSError, ValueError, AttributeError): return []
    rot = []
    for s in S:
        f, rc = str(s.get("fehler") or ""), s.get("rc")
        if re.search(ABSTURZ_MUSTER, f) or (isinstance(rc, int) and (rc < 0 or rc == 124)):
            rot.append(f"STUFE ABGESTUERZT {s.get('stufe')} (rc {rc}): {f[:160] or 'ohne Fehlertext'}")
    bau = [s for s in S if re.match(BAU_STUFE, str(s.get("stufe")))]
    if bau and os.path.exists(stl):
        b = max(bau, key=lambda s: s["start"])
        if os.path.getmtime(stl) < b["start"]:
            rot.append(f"STL ALTSTAND: {stl} ({time.strftime('%H:%M:%S', time.localtime(os.path.getmtime(stl)))}) aelter als der Start der letzten Baustufe "
                       f"{b.get('stufe')} ({time.strftime('%H:%M:%S', time.localtime(b['start']))}, rc {b.get('rc')}) - gemessen wurde ein frueherer Bau")
    return rot


def lauf_start_ab(bericht, t0):
    """04.12.2026 (Kurzkette 1204g ROT 'LAUF_START 16:54:39 nicht im Bericht'): t0 ist der Start der KURZKETTE; der innere Kettenlauf schreibt
    seinen LAUF_START erst nach der Kopie (16:55:23). -> erster LAUF_START mit zeit >= t0 (Sekunde abgerundet). Keiner -> ValueError (laut, nie ein alter Lauf)."""
    ab = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(t0)))
    if not os.path.exists(bericht): return ab          # kein Bericht (Teilbau ohne Kettenbericht): Verhalten wie bisher, rot_inventar meldet selbst
    S = json.load(open(bericht)).get("schritte", [])
    z = sorted(s.get("zeit", "") for s in S if s.get("stufe") == "LAUF_START" and s.get("zeit", "") >= ab)
    if not z: raise ValueError(f"kein LAUF_START ab {ab} im Bericht {bericht} (innerer Kettenlauf hat nicht begonnen)")
    return z[0]


def rot_inventar_kurz(ziel, audit, daten, aus, t0):
    """04.12.2026 Plan rote Meldungen M2: ROT-SAMMLER (tools/rot_inventar.py, M1) auf den Teilbau dieses Kurzlaufs -> <aus>/rot_inventar.json + Zeile
    'ROT-INVENTAR: N rot, ohne Entscheidung M, Zustandswechsel K'. Gedaechtnis der vollen Laeufe nur lesen (Kurzlauf verstellt deren Laufreihe nicht).
    Rot ohne Entscheidung sperrt hier NICHT (Dauerrot der vollen Laeufe; Entscheidung je Klasse = M3). Fehler -> (None, 'ROT-INVENTAR FEHLER: ...')."""
    try:
        import rot_inventar as RI
        bericht = os.path.join(daten, "gesamtkette_bericht.json")
        R = RI.inventar(ziel, lauf=os.path.basename(aus), start=lauf_start_ab(bericht, t0), audit=audit,
                        bericht=bericht, log=os.path.join(aus, "kurzkette.log"), gedaechtnis="lesen")
        j = os.path.join(aus, "rot_inventar.json"); RI._schreiben(j, R)
        return dict(zeile=R["zeile"], json=j, n_rot=R["n_rot"], n_ohne_entscheidung=R["n_ohne_entscheidung"], n_zustandswechsel=R["n_zustandswechsel"]), None
    except Exception as e: return None, f"ROT-INVENTAR FEHLER: {type(e).__name__}: {e} (tools/rot_inventar.py; rote Meldungen des Kurzlaufs NICHT gesammelt)"


RC_STL_UNVERAENDERT = 9


def messgeraet_vorab(repo, ziel, fv=None, env=None):
    """17.12.2026 P0-C (KET73/WER162/KET195, Klasse messgeraet_wechsel MM70): Messgeraet des Finders (Code-Hash + Pool-Hash aus Fotosatz/Kantenbeleg des
    Orchestrator-Repos, wie finder_cmd/finder_env) muss in <repo>/modelle/<ziel>/messgeraet_eingefroren.json stehen. -> (ok, zeile, kennung).
    Vorher nur Hinweis 'FINDER-CODE GEWECHSELT' in finder_liste (3 von 7 Laeufen 17.12. nicht vergleichbar). Finder aus (RCPARK_KURZKETTE_FINDER=0) -> ok."""
    env = os.environ if env is None else env
    if env.get("RCPARK_KURZKETTE_FINDER", "1") == "0": return True, "MESSGERAET-PRUEFUNG AUS (Finder abgeschaltet)", None
    import messgeraet_eingefroren as ME
    K = ME.kennung(repo, ziel, os.path.join(repo, "tools"), fv=fv)
    ok, z = ME.pruefen(repo, ziel, K)
    return ok, z, K


def stl_unveraendert(ctx):
    """17.12.2026 P0-C: STL dieses Laufs byteidentisch zum Vorlauf (gepaarter_vorlauf, Abstammung) UND gleicher Finder -> Messung waere Wiederholung
    (kurz_20261217_135150/_164222: STL f456c650b321959b zweimal ~25 min gemessen). -> (True|False, zeile). RCPARK_KURZKETTE_GLEICHES_STL=1 misst trotzdem."""
    if (ctx.get("env") or {}).get("RCPARK_KURZKETTE_GLEICHES_STL") == "1": return False, "GLEICHES STL ERLAUBT (RCPARK_KURZKETTE_GLEICHES_STL=1)"
    vs, g = gepaarter_vorlauf(ctx)
    if not vs: return False, f"kein Vorlauf-STL ({g})"
    import messgeraet_eingefroren as ME
    vd = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(vs))))   # <vorlauf>/repo/modelle/stl/<ziel>_1-87.stl
    fv_v = (_lade(os.path.join(vd, "finder", "liste", "abweichungen.json")) or {}).get("finder_version")
    return ME.stl_gleich_vorlauf(ctx["stl"], vs, ctx.get("finder_version"), fv_v)


def gepaarter_vorlauf(ctx):
    """10.12.2026 S03 ZONEN-TOR: STL des juengsten frueheren Kurzlaufs auf demselben Stand, dessen Commit VORFAHR dieses Commits ist (kette_urteil.vorlauf_waehlen,
    gleiche Wurzel). Guard: Vorlauf ohne STL, abgebrochen (Teilstand/Ketten-rc) oder mit nicht neu gebautem STL zaehlt nicht -> (None, Grund) = globales Urteil.
    ctx['vorlauf_gepaart'] = Pfad erzwingt (Tests/Nachmessung), = '' schaltet aus. -> (stl oder None, grund)."""
    if "vorlauf_gepaart" in ctx: return (ctx["vorlauf_gepaart"] or None), "vorgegeben"
    import kette_urteil as KU_
    try: d, g = KU_.vorlauf_waehlen(ctx["aus"], ctx.get("stand"), commit=(ctx.get("C0") or {}).get("head"))
    except Exception as e: return None, f"Vorlaufwahl abgestuerzt ({type(e).__name__}: {e})"[:200]
    if not d: return None, g
    E = _lade(os.path.join(d, "kurzkette_ergebnis.json")) or {}
    stl = os.path.join(d, "repo", "modelle", "stl", f"{ctx['ziel']}_1-87.stl")
    if not os.path.isfile(stl): return None, f"{g}: STL fehlt ({stl})"
    if (E.get("teilstand") or {}).get("abbruch"): return None, f"{g}: Vorlauf ist TEILSTAND (Kette brach ab) - nicht als Bezug"
    if E.get("kette_rc") is not None and E.get("kette_rc") not in GUT_RC_KETTE: return None, f"{g}: Vorlauf Ketten-rc {E.get('kette_rc')} - nicht als Bezug"
    if any(str(r).startswith("STL nicht neu gebaut") for r in E.get("rot") or []): return None, f"{g}: Vorlauf-STL nicht neu gebaut - nicht als Bezug"
    return stl, g


# 12.12.2026 AUSWERTUNG NEBENEINANDER (Nutzer: "kleinere Aenderungen iterativ schneller", Kurzkette kurz_20261212_123534 Auswertung ~19 min seriell):
# Pruefstufen laufen im Vorab-Faden (AuswertungVorab unten); auswerten() ruft sie trotzdem an der ALTEN Stelle in der ALTEN Reihenfolge auf und bekommt dort
# das Ergebnis (Rot-Zeilen, Ausgabe, Log-Bloecke, Eingabe-Zaehlung in alter Reihenfolge). _FADEN.teil gesetzt = Stufe laeuft im Vorab-Faden: Log in eine
# eigene Teil-Datei, Eingabe-Zaehlung erst beim Abholen einspielen (sonst mischen zwei Stufen ihre Zeilen ins Kettenlog und EW.lauf schneidet die fremde
# Konsole als 'konsole' in den Wiederverwendungs-Eintrag).
import threading, functools
_FADEN = threading.local()


def _vorab_faehig(fn):
    """Pruefstufe, deren Ergebnis ein Vorab-Faden schon gerechnet haben kann: steht fn.__name__ in ctx['_vorab'] (nur Hauptfaden, auswerten), wird das
    Ergebnis abgeholt (wartet, Ausnahme des Fadens wird HIER geworfen = gleiche Stelle wie seriell), sonst wie bisher gerechnet."""
    @functools.wraps(fn)
    def w(ctx, *a, **k):
        V = ctx.get("_vorab") if isinstance(ctx, dict) else None
        if V is not None and V.hat(fn.__name__): return V.holen(fn.__name__)
        return fn(ctx, *a, **k)
    w._vorab_echt = fn
    return w


def stufe_laufen(ctx, name, cmd, aus, env=None):
    """10.12.2026 Plan B1 (fuenf Kurzketten, STL c69d44d1 bytegleich, je Lauf Finder ~300 s + Erfindung ~80 s + Bestenliste neu gerechnet): Pruefstufe nach
    dem Bau ueber tools/ergebnis_wiederverwendung.py - Ergebnis eines Vorlaufs uebernehmen, wenn STL/Argumente + erreichbarer Code + gelesene Eingaben
    gleich sind (Pfade normalisiert: <LAUF> = dieser Kurzlauf, <REPO> = gepruefter Checkout), sonst rechnen (laute Zeile mit Grund). Die Eingabe-Zaehlung
    der Stufe (eingabe_zaehlung) geht in IHREN Ausgabeordner (sonst Nebenwirkung ausserhalb = kein Eintrag) und wird danach ins Audit eingespielt
    (bei Uebernahme mit Zeit = jetzt, damit das Tor stille-eingabe-verlust sie als Teil dieses Laufs wertet). -> (rc, info)."""
    log = os.path.join(ctx["aus"], "kurzkette.log"); env = dict(env or ctx.get("env") or os.environ); os.makedirs(aus, exist_ok=True)
    teil = getattr(_FADEN, "teil", None)                                         # 12.12.2026: im Vorab-Faden eigenes Teil-Log, Zaehlung nachreichen
    if teil is not None: log = f"{log}.{name}.teil"; teil["logs"].append(log)
    import eingabe_zaehlung as EZ
    ziel_z = EZ.pfad(os.path.join(ctx["R"], "modelle", ctx["ziel"], "audit")) if not env.get("RCPARK_EINGABE_ZAEHLUNG") else env["RCPARK_EINGABE_ZAEHLUNG"]
    zj = os.path.join(aus, EZ.DATEI); env["RCPARK_EINGABE_ZAEHLUNG"] = zj
    with open(log, "a") as L: L.write(f"\n[{time.strftime('%H:%M:%S')}] {name}: {' '.join(cmd)}\n")
    rc, info = EW.lauf(name, cmd, aus, log=log, paare=[("<LAUF>", ctx["aus"]), ("<REPO>", ctx.get("repo") or ctx["R"])], cwd=ctx["R"], env=env,
                       timeout=3600, ok_rc=(0, RC_ROT), lauf_name=os.path.basename(ctx["aus"].rstrip("/")))
    if teil is not None:
        teil["zaehlung"].append((zj, ziel_z, bool(info.get("wiederverwendet")), info)); info["eingabe_zaehlung"] = f"nachgereicht -> {ziel_z}"
        return rc, info
    n = EZ.einspielen(zj, ziel_z, jetzt=bool(info.get("wiederverwendet")))
    info["eingabe_zaehlung"] = f"{n} Stelle(n) -> {ziel_z}"
    return rc, info


# 17.12.2026 KLASSE "Beschleuniger-Schalter Standard AUS, Aufrufer vergisst ihn" (Nutzer: "Seit Wochen versuche ich diese Kette zu beschleunigen und du nutzt noch
# nicht mal Cache. Wie konnte das passieren?"; 07.12. schon einmal: job_start reichte die Variable nicht durch). Die Kurzkette setzt ihre Beschleuniger SELBST,
# unabhaengig von der Aufruferumgebung; ausdrueckliches =0 des Aufrufers gilt. Register + Inventar-Test: tools/beschleuniger_register.json,
# tools/test_beschleuniger_schalter.py. Stufen-Cache braucht die Laufwurzel (Platzhalter <LAUF>, tools/stufen_spur_cache.py).
BESCHLEUNIGER_STANDARD = {"RCPARK_STUFEN_CACHE": "1"}


def beschleuniger_umgebung(env, aus):
    e = dict(env)
    for k, v in BESCHLEUNIGER_STANDARD.items(): e.setdefault(k, v)
    e["RCPARK_STUFEN_CACHE_WURZEL"] = os.path.abspath(aus)
    return e


def cache_bilanz(logpfad):
    """-> dict(treffer, gerechnet, eintraege, gespart_s, zeile) aus den STUFEN-CACHE-Zeilen des Kettenlogs (Laufzeit-Waechter 17.12.)."""
    tr = re_ = ein = 0; gesp = 0.0; gruende = {}
    try: L = open(logpfad, errors="replace").read().splitlines()
    except OSError: L = []
    import re as _re
    for z in L:
        if "STUFEN-CACHE" not in z: continue
        if ": TREFFER " in z:
            tr += 1; m = _re.search(r"zurueck in ([0-9.]+) s \(damals ([0-9.]+) s", z)
            if m: gesp += float(m.group(2)) - float(m.group(1))
        elif ": rechnen (" in z:
            re_ += 1; g = z.split(": rechnen (", 1)[1][:90]; g = _re.sub(r"^[0-9_a-f]+: ", "", g); gruende[g[:60]] = gruende.get(g[:60], 0) + 1
        elif ": eintrag " in z: ein += 1
    zeile = (f"CACHE: {tr} Treffer von {tr + re_} cachefaehigen Stufen, {gesp:.0f} s gespart, {ein} neue Eintraege"
             + (f"; haeufigste Fehlgruende: {'; '.join(f'{n}x {g}' for g, n in sorted(gruende.items(), key=lambda x: -x[1])[:3])}" if gruende else ""))
    return dict(treffer=tr, gerechnet=re_, eintraege=ein, gespart_s=round(gesp), zeile=zeile)


@_vorab_faehig
def bestenliste_pruefung(ctx, lauf_fn=None):
    """07.12.2026 TOR125/TOR126 (Klasse: Rueckschritt gegen den BESTEN Stand bleibt still): das Bestand-Tor oben vergleicht nur Zonen und nennt im Stand
    schon Rotes 'geerbt' - kurz1207e erbte so Vordach-Ende und Phantom-Balken von main1207c. Hier: tools/bestenliste_tor.py, neues STL gegen die Bestenliste
    (modelle/<ziel>/bestand/bestenliste.json des Repos) UND den eingefrorenen Stand, alle Fotokameras. -> (rot-Zeilen, info). lauf_fn(cmd, aus) -> rc (Tests).
    rc 5 = ungedeckter Rueckschritt -> ROT; rc 2/sonst = kein Urteil -> ROT (nie still)."""
    ziel, aus = ctx["ziel"], os.path.join(ctx["aus"], "bestenliste")
    st_stl = os.path.join(ctx["stand"], "repo", "modelle", "stl", f"{ziel}_1-87.stl")
    # 07.12.2026 TOR129: Objekt/Kameras aus der Teilbau-Kopie R (eingefrorener Stand: messprotokoll/K-*.json, Fotos) - die objekt.json des Repos hat in
    # einem Worktree keine SfM-Daten (nicht in git) -> 'keine Kameras' in jeder Agenten-Kurzkette. Code = R/tools (geprueftes Repo, wie die Kette), nicht T.
    werkzeug = os.path.join(ctx["R"], "tools", "bestenliste_tor.py")
    cmd = [PY, "-W", "ignore", "-I", werkzeug if os.path.exists(werkzeug) else os.path.join(T, "bestenliste_tor.py"), "pruefen", os.path.join(ctx["R"], "modelle", ziel, "objekt.json"),
           "--neu", ctx["stl"], "--aus", aus,
           "--liste", os.path.join(ctx["repo"], "modelle", ziel, "bestand", "bestenliste.json")] + (["--vorlauf", st_stl] if os.path.exists(st_stl) else [])
    vg, vg_grund = gepaarter_vorlauf(ctx)                                        # 10.12.2026 S03 ZONEN-TOR: gegen den Vorlauf-LAUF (Vorfahr-Commit), nicht nur den Stand
    if vg: cmd += ["--vorlauf_gepaart", vg]
    t = time.time(); wv = {}
    if lauf_fn: rc = lauf_fn(cmd, aus)
    else:
        # 15.12.2026 H2: Masken-Cache der Bestenliste ist inhaltsadressiert (Schluessel nach Inhalt, 08.12.) -> fluechtig fuer die Wiederverwendung
        env_b = dict(ctx.get("env") or os.environ); env_b["RCPARK_FLUECHTIG"] = os.pathsep.join(x for x in (env_b.get("RCPARK_FLUECHTIG"),
                     env_b.get("RCPARK_BESTENLISTE_CACHE") or "/media/oem/rcdaten/rc-park_bestenliste_cache") if x)
        rc, wv = stufe_laufen(ctx, "bestenliste_tor", cmd, aus, env=env_b)
    # 15.12.2026 H2: Audit-Kopie HIER statt per --audit in der Stufe - die Stufe schreibt so nur in ihren Ausgabeordner (Bedingung der Ergebnis-Wiederverwendung,
    # Ablehnung 10.12. in tools/wiederverwendung_freigabe.json); Inhalt gleich (bestenliste_tor.py kopierte dieselbe Datei).
    if os.path.isfile(os.path.join(aus, "bestenliste_tor.json")):
        _ad = os.path.join(ctx["R"], "modelle", ziel, "audit"); os.makedirs(_ad, exist_ok=True)
        shutil.copy(os.path.join(aus, "bestenliste_tor.json"), os.path.join(_ad, "bestenliste_tor.json"))
    J = _lade(os.path.join(aus, "bestenliste_tor.json")) or {}
    info = dict(rc=rc, sekunden=round(time.time() - t), wiederverwendung=wv.get("zeile"), rot=len(J.get("rot") or []), gedeckt=len(J.get("gedeckt") or []), unter_schwelle=len(J.get("unter_schwelle") or []),
                referenzen=[r.get("name") for r in J.get("referenzen") or []], json=os.path.join(aus, "bestenliste_tor.json"))
    ZT = J.get("zonen_tor") or {}
    info["zonen_tor"] = dict(vorlauf=vg, grund=vg_grund, aktiv=ZT.get("aktiv"), zeile=ZT.get("zeile") or f"ZONEN-TOR AUS: {vg_grund} - globales Urteil",
                             rot_global=len(J.get("rot_global") or []) if ZT.get("aktiv") else None,
                             geerbt=[e.get("text", e.get("kennung", "?"))[:300] for e in ZT.get("geerbt") or []],
                             warnung_ausserhalb=[e.get("text", e.get("kennung", "?"))[:300] for e in ZT.get("warnung_ausserhalb") or []])   # S03 (b): warnt, sperrt nicht
    if rc == 0: return [], info
    if rc == 5 and J.get("rot"):
        if ZT.get("aktiv"):
            return [f"BESTENLISTE RUECKSCHRITT ZONEN-TOR ({len(J['rot'])} Region(en) gegen den gepaarten Vorlauf {vg} schlechter, Bilder {aus}/bilder z*.jpg; "
                    f"{len(ZT.get('geerbt') or [])} geerbt sperren nicht): " + "; ".join(e.get("text", e.get("kennung", "?")) for e in J["rot"])[:900]], info
        return [f"BESTENLISTE RUECKSCHRITT ({len(J['rot'])} Region(en) schlechter als der beste bekannte Stand, Bilder {aus}/bilder): "
                + "; ".join(e.get("text", e.get("kennung", "?")) for e in J["rot"])[:900]], info
    return [f"BESTENLISTE-TOR KEIN URTEIL (rc {rc}, {aus}/bestenliste_tor.json, Log kurzkette.log) - Rueckschritt gegen den besten Stand ungeprueft"], info


@_vorab_faehig
def erfindung_pruefung(ctx, lauf_fn=None):
    """09.12.2026 TOR132 Nachbesserung (Klasse: Gebautes aus ANNAHME-Zweig ohne Fotobeleg bleibt still - Umgang-Eckmauer, Bestenliste belohnte sie):
    tools/erfindung_tor.py auf das ANNAHME-Register des Laufs (R/modelle/<ziel>/audit/annahme_register.json, gestalt_quelle.annahme). -> (rot-Zeilen, info).
    rc 5 = Erfindung ohne Fotobeleg -> ROT; Register fehlt -> WARNUNG im info (alter Generatorstand), rc 2/sonst = kein Urteil -> ROT (nie still)."""
    ziel, aus = ctx["ziel"], os.path.join(ctx["aus"], "erfindung")
    reg = os.path.join(ctx["R"], "modelle", ziel, "audit", "annahme_register.json")
    if not os.path.exists(reg): return [], dict(rc=None, warnung=f"ANNAHME-Register fehlt ({reg}) - Erfindungs-Tor nicht gelaufen")
    werkzeug = os.path.join(ctx["R"], "tools", "erfindung_tor.py")
    cmd = [PY, "-W", "ignore", "-I", werkzeug if os.path.exists(werkzeug) else os.path.join(T, "erfindung_tor.py"), "pruefen", os.path.join(ctx["R"], "modelle", ziel, "objekt.json"),
           "--stl", ctx["stl"], "--register", reg, "--elemente", os.path.join(ctx["R"], "modelle", ziel, "elemente.json"), "--aus", aus]
    t = time.time(); wv = {}
    if lauf_fn: rc = lauf_fn(cmd, aus)
    else: rc, wv = stufe_laufen(ctx, "erfindung_tor", cmd, aus)
    J = _lade(os.path.join(aus, "erfindung_tor.json")) or {}
    info = dict(rc=rc, sekunden=round(time.time() - t), wiederverwendung=wv.get("zeile"), rot=len(J.get("rot") or []), mit_ort=J.get("n_mit_ort"), ohne_ort=J.get("n_ohne_ort"), json=os.path.join(aus, "erfindung_tor.json"))
    if rc == 0: return [], info
    if rc == 5 and J.get("rot"):
        return [f"ERFINDUNG OHNE FOTOBELEG ({len(J['rot'])} ANNAHME-Teil(e), Bilder {aus}/bilder): " + "; ".join(e.get("text", "?") for e in J["rot"])[:900]], info
    return [f"ERFINDUNGS-TOR KEIN URTEIL (rc {rc}, {aus}/erfindung_tor.json, Log kurzkette.log) - ANNAHME-Geometrie ungeprueft"], info


# 08.12.2026 Methoden-Review Lauf 3 (Doku/projekt/pipeline/finder_rueckblick_1208.md): FINDER ALS ARBEITSLISTE - KEIN Rueckschritt-Tor (0 von 3 ueber dem
# Rauschband, 2 cm Lage = 23 % neue Flecken). Fester Fotosatz aus <repo>/modelle/<ziel>/bestand/finder_fotosatz.json (kamera_liste), Messung 08.12.:
# 160 Kameras 241-263 s, Speicherspitze 7,4 GB (mit 4500 MB Buchung Auslagerung, bis 2x so lang) -> Buchung des Kurzketten-Jobs pruefen.
FINDER_RAM_MB, FINDER_GPU_MB = 7500, 1800
FINDER_FOTOSATZ = os.path.join("bestand", "finder_fotosatz.json")
# 09.12.2026 (Finder-Luecke KET147, tools/restkarte_vergleich.py): Bezug fuer den gepaarten Restkarten-Vergleich = Finder-Liste (abweichungen.json MIT
# 'restkarte') des besten Stands auf demselben Fotosatz. Liegt sie vor, misst der Finder Rueckschritte als Flecken 'rest_rueckschritt' (zaehlen in der
# Schwere-Summe) und die Zeile 'RESTKARTE ...' steht in info/zeile. Fehlt sie: laute Zeile, kein Rot (Bezug erst nach dem ersten Finder-Lauf mit Restkarte).
FINDER_BEZUG = os.path.join("bestand", "finder_bezug.json")
# 09.12.2026 (Methoden-Review Rangliste 1): nicht gelaufene Finder-Stufe = ROT (rc 5), nie nur laute Zeile; Abschalten nur bewusst (RCPARK_KURZKETTE_FINDER=0, Sammel/Fliessband).
NICHT_GELAUFEN_ZUSATZ = " - ROT: Flecken-Liste dieses Laufs fehlt; die getrackte audit/abweichungen.json (Altstand) zaehlt nicht (bewusst aus: RCPARK_KURZKETTE_FINDER=0)"


# 10.12.2026 M1d (Nutzer-JA 10.12.): KAMERA-BEWERTUNG ALS STUFE DER KURZKETTE. Die Verbraucher (bestenliste_tor/aenderung_foto_tor, erfindung_tor ->
# fotokanten_tor.kameras_waehlen) laufen hier in kurzkette.py, nicht im Teilbau der gesamtkette -> die Stufe auch hier, nach dem Bau, vor ihnen.
# Der FINDER der Kurzkette bekommt den Beleg des Laufs NICHT (finder_env): sein fester Fotosatz darf nicht am STL haengen (Messgeraet = Satz + Code).
KANTEN_GUETE_BESTAND = os.path.join("bestand", "kamera_kanten_guete.json")


def kanten_guete_kurz(ctx, lauf_fn=None):
    """STUFE kamera_kanten_guete der Kurzkette: tools/kamera_kanten_guete.py auf das STL DIESES Laufs -> <R>/modelle/<ziel>/audit/kamera_kanten_guete.json.
    -> (rot, info). rc != 0 / Datei fehlt / anderes STL -> ROT 'KANTENBELEG NICHT GELAUFEN' und die Datei wird zu *.veraltet umbenannt (die Verbraucher
    waehlen dann wie vor M1, nie mit einem Beleg eines anderen STL). ctx['kanten_guete'] False (Fliessband/RCPARK_KANTEN_GUETE=0) -> laute Zeile, kein Rot."""
    import kamera_kanten_guete as KKG
    ziel = ctx["ziel"]; kgj = os.path.join(ctx["R"], "modelle", ziel, "audit", "kamera_kanten_guete.json"); env = ctx.get("env") or os.environ
    if not ctx.get("kanten_guete"):
        if os.path.exists(kgj): os.replace(kgj, kgj + ".veraltet")
        return [], dict(zeile="KANTENBELEG AUS (Fliessband/Sammel oder RCPARK_KANTEN_GUETE=0): Kameras wie vor M1 (nur SfM-gut)")
    ga, gz = KKG.geraet_args(env)
    w = os.path.join(ctx["R"], "tools", "kamera_kanten_guete.py")
    cmd = [PY, "-W", "ignore", "-I", w if os.path.exists(w) else os.path.join(T, "kamera_kanten_guete.py"), os.path.join(ctx["R"], "modelle", ziel, "objekt.json"),
           "--stl", ctx["stl"], "--wurzel", ctx["R"], "--aus", kgj] + ga
    t = time.time()
    if lauf_fn: rc = lauf_fn(cmd, os.path.dirname(kgj))
    else:
        with open(os.path.join(ctx["aus"], "kurzkette.log"), "a") as L:
            L.write(f"\n[{time.strftime('%H:%M:%S')}] kamera_kanten_guete ({gz}): {' '.join(cmd)}\n"); L.flush()
            try: rc = subprocess.run(cmd, cwd=ctx["R"], stdout=L, stderr=subprocess.STDOUT, env=env, timeout=3600).returncode
            except subprocess.TimeoutExpired: rc = -9
    ok, grund = KKG.frisch(kgj, ctx["stl"], t)
    info = dict(rc=rc, sekunden=round(time.time() - t), geraet=gz, json=kgj)
    if rc != 0 or not ok:
        if os.path.exists(kgj): os.replace(kgj, kgj + ".veraltet")
        info["zeile"] = f"KANTENBELEG NICHT GELAUFEN: rc {rc}, {grund} ({kgj}, Log kurzkette.log) - Bestenliste/Erfindungs-Tor waehlen Kameras wie vor M1"
        return [info["zeile"]], info
    J = _lade(kgj) or {}; z = J.get("zaehlung") or {}
    info.update(n=J.get("n"), gehoben=sum(v for k, v in z.items() if k.split("|")[0] in ("None", "grob") and k.endswith("|kanten_gut")), stl_sha1=J.get("stl_sha1"))
    info["zeile"] = f"KANTENBELEG: {info['n']} Kameras bewertet, {info['gehoben']} ohne Klasse/grob per Kantenbeleg zugelassen, {info['sekunden']} s ({gz}) -> {kgj}"
    return [], info


def finder_env(ctx):
    """Umgebung des Finders der Kurzkette (fester Fotosatz = festes Messgeraet): RCPARK_KANTEN_GUETE = eingefrorener Beleg <repo>/modelle/<ziel>/
    bestand/kamera_kanten_guete.json (gehoert zum Fotosatz) oder '0' (Satz nur aus SfM-gut) - NIE der Beleg dieses Laufs (haengt am STL)."""
    env = dict(ctx.get("env") or os.environ)
    b = os.path.join(ctx["repo"], "modelle", ctx["ziel"], KANTEN_GUETE_BESTAND)
    env["RCPARK_KANTEN_GUETE"] = b if os.path.exists(b) else "0"
    return env


def finder_schritte(stl):
    """09.12.2026 S2 (Folgeauftrag S3): Bauschritte <stl>.schritte.npz des Generators AUSDRUECKLICH mit dem STL an den Finder (Element-ID je Dreieck).
    -> (Argumente, Zeile). Nur frisch (npz nicht aelter als das STL, der Generator schreibt sie nach dem STL); alt = 'aus' (sonst IDs eines anderen Baus);
    fehlt = laut (Generator-Rumpf des eingefrorenen Stands ohne element_ids -> Zuordnung nach Lage)."""
    p = stl + ".schritte.npz"
    if not os.path.exists(p): return [], f"ELEMENT-ID FEHLT: {os.path.basename(p)} nicht geschrieben (Generator-Rumpf des Stands ohne element_ids) - Bauteil aus Zonen-Kasten"
    if os.path.exists(stl) and os.path.getmtime(p) + 1 < os.path.getmtime(stl):
        return ["--schritte", "aus"], f"ELEMENT-ID VERALTET: {os.path.basename(p)} aelter als das STL (anderer Bau) - nicht benutzt, Bauteil aus Zonen-Kasten"
    return ["--schritte", p], f"ELEMENT-ID: Bauschritte {os.path.basename(p)}"


def finder_cmd(ctx, fotosatz):
    R, ziel = ctx["R"], ctx["ziel"]; w = os.path.join(R, "tools", "abweichungsfinder.py")
    return [PY, "-W", "ignore", "-I", w if os.path.exists(w) else os.path.join(T, "abweichungsfinder.py"), os.path.join(R, "modelle", ziel, "objekt.json"),
            "--stl", ctx["stl"], "--name", "liste", "--aus", os.path.join(ctx["aus"], "finder"), "--kameras", "0", "--kameras_wie", fotosatz, "--bilder", "30"] \
        + (["--daten", ctx["P"]["daten"]] if (ctx.get("P") or {}).get("daten") else []) + finder_schritte(ctx["stl"])[0] \
        + (["--bezug", bz] if os.path.exists(bz := os.path.join(ctx.get("repo") or R, "modelle", ziel, FINDER_BEZUG)) else [])


def massliste_tor_kurz(ctx, lauf_fn=None):
    """Generisches Punktmass-Tor auf den Messquellen des Kurzlauf-Repo-Abbilds.
    Ohne Uhr-/Dach-Punktquelle nicht anwendbar; vorhandene Quelle mit fehlenden/roten Massen sperrt."""
    R, ziel = ctx["R"], ctx["ziel"]
    O = os.path.join(R, "modelle", ziel, "objekt.json"); A = os.path.join(R, "modelle", ziel, "audit")
    u = os.path.join(A, "uhren_auto.json"); d = os.path.join(A, "dach_punkte.json"); out = os.path.join(A, "massliste.json")
    if not os.path.isfile(u) and not os.path.isfile(d):
        return [], dict(zeile="MASSLISTE TOR NICHT ANWENDBAR: keine Punktmassquelle Uhr/Dach im ersten Umfang", nicht_anwendbar=True)
    w = os.path.join(R, "tools", "massliste_tor.py")
    cmd = [PY, "-W", "ignore", "-I", w if os.path.isfile(w) else os.path.join(T, "massliste_tor.py"), O,
           "--uhr-json", u, "--dach-json", d, "--aus", out]
    t = time.time()
    if lauf_fn: rc = lauf_fn(cmd, A)
    else: rc, _ = stufe_laufen(ctx, "massliste_tor", cmd, A)
    J = _lade(out) or {}
    info = dict(rc=rc, sekunden=round(time.time() - t, 1), json=out, status=J.get("status"), geprueft=J.get("geprueft"), rot=J.get("rot"))
    if rc != 0 or J.get("status") != "gruen":
        info["zeile"] = f"MASSLISTE TOR ROT/NICHT GELAUFEN: rc {rc}, Status {J.get('status')}, {J.get('rot')} rot / {J.get('geprueft')} geprueft ({out})"
        return [info["zeile"]], info
    info["zeile"] = f"MASSLISTE TOR GRUEN: {J.get('geprueft')} Foto-Masse geprueft ({out})"
    return [], info


@_vorab_faehig
def finder_liste(ctx, lauf_fn=None, trocken=False):
    """STUFE abweichungsfinder_liste (nach der Bauphase, reine Arbeitsliste): Finder auf das STL DIESES Kurzlaufs mit FESTEM Fotosatz -> <R>/modelle/<ziel>/audit/
    abweichungen_liste.json (+ fotosatz, fotosatz_sha1). Die alte Kopie audit/abweichungen.json (stl_sha1 eines Repo-Stands) wird NICHT benutzt.
    -> (rot, info). ROT nur 'VERALTETE FLECKENLISTE' (stl_sha1 der Liste != STL der Kette). Kein Fotosatz / Buchung zu klein / Finder-rc != 0 / keine Liste -> ROT 'FINDER-LISTE NICHT GELAUFEN' (09.12.)."""
    ziel = ctx["ziel"]; fs = os.path.join(ctx["repo"], "modelle", ziel, FINDER_FOTOSATZ); env = finder_env(ctx)        # M1d: nie Kantenbeleg des Laufs
    if not os.path.exists(fs):
        z = f"FINDER-LISTE NICHT GELAUFEN: fester Fotosatz fehlt ({fs})"; return [z + NICHT_GELAUFEN_ZUSATZ], dict(zeile=z, nicht_gelaufen=True)
    fs_sha = hashlib.sha1(open(fs, "rb").read()).hexdigest()[:16]; cmd = finder_cmd(ctx, fs)
    if env.get("RCPARK_JOB"):
        ram, gpu = int(env.get("RCPARK_RAM_MB") or 0), int(env.get("RCPARK_GPU_MB") or 0)
        if ram < FINDER_RAM_MB or gpu < FINDER_GPU_MB:
            z = (f"FINDER-LISTE NICHT GELAUFEN: Buchung des Jobs RAM {ram}/GPU {gpu} MB < Bedarf {FINDER_RAM_MB}/{FINDER_GPU_MB} "
                 f"(Kurzkette mit JOB_RAM_MB>={FINDER_RAM_MB} JOB_GPU_MB>={FINDER_GPU_MB} starten)")
            return [z + NICHT_GELAUFEN_ZUSATZ], dict(zeile=z, nicht_gelaufen=True, fotosatz=fs, fotosatz_sha1=fs_sha)
    if trocken: return [], dict(zeile="FINDER-LISTE PLAN: " + " ".join(cmd), cmd=cmd, fotosatz=fs, fotosatz_sha1=fs_sha)
    t = time.time(); aus = os.path.join(ctx["aus"], "finder"); wv = {}
    if lauf_fn: rc = lauf_fn(cmd, aus)
    else: rc, wv = stufe_laufen(ctx, "abweichungsfinder_liste", cmd, aus, env=env)
    info = dict(rc=rc, sekunden=round(time.time() - t), fotosatz=fs, fotosatz_sha1=fs_sha, kanten_guete=env.get("RCPARK_KANTEN_GUETE"), wiederverwendung=wv.get("zeile"))
    J = _lade(os.path.join(aus, "liste", "abweichungen.json"))
    if rc != 0 or not J:
        info["zeile"] = f"FINDER-LISTE NICHT GELAUFEN: keine Liste (rc {rc}, {aus}/liste, Log kurzkette.log) - Arbeitsliste fehlt"; info["nicht_gelaufen"] = True
        return [info["zeile"] + NICHT_GELAUFEN_ZUSATZ], info
    J.update(fotosatz=fs, fotosatz_sha1=fs_sha)
    ziel_j = os.path.join(ctx["R"], "modelle", ziel, "audit", "abweichungen_liste.json"); os.makedirs(os.path.dirname(ziel_j), exist_ok=True)
    json.dump(J, open(ziel_j, "w"), indent=1, ensure_ascii=False)
    s = hashlib.sha1(open(ctx["stl"], "rb").read()).hexdigest()[:16]
    info.update(json=ziel_j, stl_sha1=s, n=len(J.get("befunde") or []), summe=round(sum(float(b.get("schwere") or 0) for b in J.get("befunde") or []), 3))
    if str(J.get("stl_sha1") or "")[:16] != s:
        info["zeile"] = f"VERALTETE FLECKENLISTE: stl_sha1 {J.get('stl_sha1')} != STL der Kette {s}"
        return [f"VERALTETE FLECKENLISTE: {ziel_j} stl_sha1 {J.get('stl_sha1')} != STL der Kette {s} ({ctx['stl']})"], info
    # M1d 10.12.2026: abweichungsfinder --kameras_wie nimmt nur Satzkameras, die kameras_waehlen noch liefert - ein fehlendes Satzfoto schrumpft den Satz STILL
    # (Restkarte: Strafe = Kappe -> 'schlechter' ohne Modellaenderung). Satz nicht ganz gewaehlt = anderes Messgeraet -> ROT.
    satz = (_lade(fs) or {}).get("kamera_liste") or []; gew = {str(x) for x in J.get("kamera_liste") or []}
    fehlt_s = [k for k in satz if str(k) not in gew] if "kamera_liste" in J else []
    if "kamera_liste" not in J: info["fotosatz_pruefung"] = "NICHT PRUEFBAR: Finder-Liste ohne kamera_liste (alter Finder) - Vollstaendigkeit des Satzes ungeprueft"
    if fehlt_s:
        info["fotosatz_fehlt"] = fehlt_s
        return [f"FINDER-FOTOSATZ UNVOLLSTAENDIG: {len(fehlt_s)} von {len(satz)} Satzkameras nicht gewaehlt ({', '.join(map(str, fehlt_s[:5]))}) - "
                f"anderes Messgeraet, Liste nicht mit dem Bezug vergleichbar (RCPARK_KANTEN_GUETE={env.get('RCPARK_KANTEN_GUETE')})"], info
    rkv = J.get("restkarte_vergleich") or {}
    info["restkarte"] = ((f"RUECKSCHRITT (Finder-Restwert gegen {FINDER_BEZUG}) " if rkv.get("urteil") == "schlechter" else "") + f"RESTKARTE {rkv.get('text')}" if rkv else
                         (f"RESTKARTE OHNE BEZUG: {FINDER_BEZUG} fehlt - Rueckschritt unter Fleckschwellen ungeprueft" if J.get("restkarte") else "RESTKARTE FEHLT (Finder ohne Restkarte)"))
    fv_b = (_lade(bz_p) or {}).get("finder_version") if rkv and os.path.exists(bz_p := os.path.join(ctx["repo"], "modelle", ziel, FINDER_BEZUG)) else None
    if fv_b and J.get("finder_version") and fv_b != J["finder_version"]:      # 09.12. S2: Bezug mit anderem Finder-Code = anderes Lineal -> laut
        info["restkarte"] += f" | FINDER-CODE GEWECHSELT (Bezug {fv_b}, Lauf {J['finder_version']}): Aenderung kann vom Messgeraet stammen - Bezug neu einfrieren"
    info["element_ids"] = finder_schritte(ctx["stl"])[1] + (f" ({(J.get('element_ids') or {}).get('elemente')} Elemente)" if (J.get("element_ids") or {}).get("aktiv") else "")
    info["zeile"] = f"FINDER-ARBEITSLISTE: {info['n']} Flecken, Summe Schwere {info['summe']}, Fotosatz {fs_sha}, STL {s}, {info['sekunden']} s -> {ziel_j} | {info['restkarte']} | {info['element_ids']}"
    return [], info


# 11.12.2026 MM79 (P-J): TIEFENPROBE JE FINDER-FLECK als Stufe NACH der Finder-Liste. Der Finder vergleicht Kanten nur IM BILD; tools/tiefenprobe_flecken.py
# nachprobe misst je Kantenfleck die Tiefe mit Nahkameras (Rauschband tools/tiefenprobe_rauschen.json) -> KOPIE der Liste mit Spalte 'tiefenprobe'.
# NUR ARBEITSLISTE: kein Rueckschritt-Kriterium, Schwere/finder_version/Flecken unveraendert (Spalte additiv, kein Linealwechsel des Finders).
# ROT nur, wenn die Stufe nicht lief/nichts mass (Klasse 'neue Stufe laeuft nie' MM73) oder die Finder-Liste anfasste. Schalter RCPARK_KURZKETTE_TIEFENPROBE=0.
TIEFENPROBE_WERKZEUG = "tiefenprobe_flecken.py"
TIEFENPROBE_FELDER_FEST = ("finder_version", "stl_sha1", "anzahl")       # Kopf der Finder-Liste, den die Kopie unveraendert tragen muss


def gpu_budget_mb(werkzeug, datei=None):
    """VRAM-Budget (MiB) eines Werkzeugs aus tools/gpu_budget.txt (eine Quelle fuer job_start und Kette, keine Zahl im Code). -> int oder None."""
    try:
        for z in open(datei or os.path.join(T, "gpu_budget.txt")):
            t = z.split()
            if len(t) >= 2 and not z.startswith("#") and t[0] == werkzeug and t[1].isdigit(): return int(t[1])
    except OSError: pass
    return None


@_vorab_faehig
def tiefenprobe_kurz(ctx, FL, lauf_fn=None):
    """STUFE tiefenprobe_flecken (MM79) nach finder_liste: Eingabe = Finder-Liste DIESES Laufs (FL['json']) + STL der Kette, Ausgabe NUR <aus>/tiefenprobe
    (Rechnen, ueber ergebnis_wiederverwendung) und die Kopie AB.tiefenprobe_pfad(<R>/modelle/<ziel>/audit/abweichungen_liste.json) im eigenen Repo-Abbild.
    -> (rot, info). Frische per INHALT: Kopf der Kopie stl_sha1 == STL der Kette und liste_sha1 == Finder-Liste (nicht per mtime von Code).
    Laut: 'TIEFENPROBE NICHT GELAUFEN' (ROT), 'TIEFENPROBE NICHT MESSBAR n von m' (Teilverlust: Zeile; alle Kantenflecken ohne Urteil: ROT)."""
    import abweichung_bilanz as AB
    env = dict(ctx.get("env") or os.environ)
    if not ctx.get("tiefenprobe", True):
        return [], dict(zeile="TIEFENPROBE AUS (RCPARK_KURZKETTE_TIEFENPROBE=0 bzw. Fliessband/Sammel): Spalte tiefenprobe fehlt, Arbeitsliste nur nach Schwere", aus=True)
    if not FL or FL.get("nicht_gelaufen") or not FL.get("json") or not os.path.isfile(FL["json"]):
        return [], dict(zeile="TIEFENPROBE NICHT GELAUFEN: keine Finder-Liste dieses Laufs (Folge von FINDER-LISTE, dort ROT)", nicht_gelaufen=True, folge=True)
    lj = FL["json"]; sha = lambda p: hashlib.sha1(open(p, "rb").read()).hexdigest(); l_sha0 = sha(lj); stl_sha = sha(ctx["stl"])
    R, ziel = ctx["R"], ctx["ziel"]; w = os.path.join(R, "tools", TIEFENPROBE_WERKZEUG); w = w if os.path.exists(w) else os.path.join(T, TIEFENPROBE_WERKZEUG)
    rj = os.path.join(os.path.dirname(w), "tiefenprobe_rauschen.json")
    aus = os.path.join(ctx["aus"], "tiefenprobe"); kopie_l = os.path.join(aus, "abweichungen_liste_tiefenprobe.json")
    cmd = [PY, "-W", "ignore", "-I", w, "nachprobe", os.path.join(R, "modelle", ziel, "objekt.json"), "--liste", lj, "--stl", ctx["stl"], "--aus", aus,
           "--aus_liste", kopie_l, "--rauschen", rj]
    budget = gpu_budget_mb(TIEFENPROBE_WERKZEUG); geraet = "GPU frei -> GPU, sonst CPU (kante_gpu.geraet_flexibel)"
    if env.get("RCPARK_JOB") and budget and int(env.get("RCPARK_GPU_MB") or 0) < budget:
        env["RCPARK_TIEFENPROBE_GPU"] = "cpu"; geraet = f"CPU: Buchung GPU {env.get('RCPARK_GPU_MB')} < Budget {budget} MiB (gpu_budget.txt)"
    t = time.time(); wv = {}
    if lauf_fn: rc = lauf_fn(cmd, aus)
    else: rc, wv = stufe_laufen(ctx, "tiefenprobe_flecken", cmd, aus, env=env)
    info = dict(rc=rc, sekunden=round(time.time() - t), geraet=geraet, budget_mib=budget, wiederverwendung=wv.get("zeile"), liste=lj, cmd=cmd)
    def nicht(g):
        info.update(zeile=f"TIEFENPROBE NICHT GELAUFEN: {g} (rc {rc}, {aus}, Log kurzkette.log) - Spalte tiefenprobe fehlt", nicht_gelaufen=True)
        return [info["zeile"]], info
    if l_sha0 != sha(lj): return nicht(f"Finder-Liste {lj} waehrend der Stufe VERAENDERT (Spalte muss additiv in einer Kopie stehen)")
    J = _lade(kopie_l)
    if rc != 0 or not J: return nicht("keine Kopie der Liste geschrieben")
    k = J.get("tiefenprobe_nachprobe") or {}
    if k.get("stl_sha1") != stl_sha: return nicht(f"VERALTET: stl_sha1 {str(k.get('stl_sha1'))[:12]} != STL der Kette {stl_sha[:12]}")
    l_inh = AB.liste_sha1(lj)
    if k.get("liste_sha1") != l_inh: return nicht(f"VERALTET: liste_sha1 {str(k.get('liste_sha1'))[:12]} != Finder-Liste {l_inh[:12]}")
    L0 = _lade(lj) or {}; B0, B1 = L0.get("befunde") or [], J.get("befunde") or []
    fremd = [f for f in TIEFENPROBE_FELDER_FEST if L0.get(f) != J.get(f)] + (["befunde (Anzahl)"] if len(B0) != len(B1) else []) \
        + [f"befund {i}" for i, (a, b) in enumerate(zip(B0, B1)) if {q: v for q, v in b.items() if q != "tiefenprobe"} != a][:5]
    if fremd: return nicht(f"Kopie NICHT additiv ({', '.join(fremd)} geaendert) - Schwere/Flecken/finder_version duerfen sich nicht aendern")
    z = k.get("zaehlung") or {}; info.update(zaehlung=z, stl_sha1=stl_sha[:16], liste_sha1=l_sha0[:16])
    ziel_k = AB.tiefenprobe_pfad(os.path.join(R, "modelle", ziel, "audit", "abweichungen_liste.json")); os.makedirs(os.path.dirname(ziel_k), exist_ok=True)
    shutil.copyfile(kopie_l, ziel_k); info["json"] = ziel_k
    if ziel_k != kopie_l and os.path.realpath(os.path.dirname(lj)) != os.path.realpath(os.path.join(R, "modelle", ziel, "audit")):
        info["hinweis"] = f"Finder-Liste nicht im Audit dieses Laufs ({lj}) - Kopie liegt trotzdem nur unter {ziel_k}"
    reihe = [(i, b) for i, b in enumerate(B1) if (b.get("tiefenprobe") or {}).get("urteil") == "abweichung"]
    reihe.sort(key=lambda e: -float(e[1].get("schwere") or 0))
    info["abweichung_vorn"] = [dict(nr=i, art=b.get("art"), mitte=b.get("mitte"), schwere=b.get("schwere"), versatz_m=b["tiefenprobe"].get("versatz_m")) for i, b in reihe]
    nm = int(z.get("nicht_messbar") or 0); n = int(z.get("kantenflecken") or 0)
    info["zeile"] = (f"TIEFENPROBE: {n} Kantenflecken, Urteile {z.get('urteile')}, abweichung zuerst: "
                     + (", ".join(f"#{e['nr']} {e['art']} {e['versatz_m']} m (S {e['schwere']})" for e in info["abweichung_vorn"][:6]) or "-")
                     + (f" | NICHT MESSBAR {nm} von {n} ({z.get('nicht_messbar_gruende')})" if nm else "") + f", {info['sekunden']} s ({geraet}) -> {ziel_k}")
    if n and nm >= n:
        info["nicht_messbar_alle"] = True
        return [f"TIEFENPROBE NICHT MESSBAR: alle {n} Kantenflecken ohne Urteil ({z.get('nicht_messbar_gruende')}) - Probe hat nichts gemessen ({aus})"], info
    return [], info


def urteil_schreiben(ctx):
    """08.12.2026 EIN URTEIL JE AENDERUNG (tools/kette_urteil.py): reine Ausgabe <aus>/urteil.json + urteil.md nach dem Ergebnis; aendert E/rot nicht. -> Zeile."""
    try:
        import kette_urteil as KU
        U = KU.urteil(ctx["aus"], stl=ctx.get("stl")); KU.schreiben(U, ctx["aus"]); return U["zeile"]
    except Exception as e: return f"URTEIL FEHLER {type(e).__name__}: {e} (tools/kette_urteil.py; Ergebnis unberuehrt)"
def eingabeverlust_kurz(A, t0):
    """08.12.2026 Klasse STILLER EINGABEVERLUST (kurz_20261208_120747: dach_punkte 608/1286 Kameras ohne Himmelsmaske): Tor stille-eingabe-verlust
    (tools/eingabe_verlust_tor.py) liest nur <A>/eingabe_zaehlung.json, Eintraege ab dem Start t0 (kopierter Stand = 'alt'). -> (warn-Zeilen, info).
    Bewusst NUR WARNUNG, kein Rot-Kriterium (Schwelle/Rot erst nach Messung eines Laufs); kein Urteil = WARNUNG, nie still."""
    try:
        import eingabe_verlust_tor as EVT
        p = EVT.datei(A); rc, z, zus = EVT.pruefen(p, seit=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(t0))))
    except Exception as e: return [f"stille-eingabe-verlust FEHLER: {type(e).__name__}: {e}"], dict(rc=-1)
    info = dict(rc=rc, json=p, **zus, zeilen=z)
    if rc == 0: return [], info
    return [("EINGABEVERLUST (Tor stille-eingabe-verlust, nur Warnung): " if rc == 1 else "") + " | ".join(z)[:1200]], info


def startwaechter(repo, datei=None):
    """08.12.2026 STARTWAECHTER (Kurzkette 1208f: kurzkette.py aus dem HAUPTORDNER, Repo-Kopie aus dem Sammelzweig -> der alte Orchestrator kannte
    finder_liste/eingabeverlust nicht, beide fehlten STILL). -> (Zeile 'KURZKETTE CODE: ...', rot[]). ROT, wenn das ausgefuehrte kurzkette.py nicht unter
    <repo>/tools liegt UND sich inhaltlich von <repo>/tools/kurzkette.py unterscheidet (inhaltsgleiche Kopie = Hinweis)."""
    datei = os.path.realpath(datei or os.path.abspath(__file__)); rk = os.path.realpath(os.path.join(repo, "tools", "kurzkette.py"))
    sha = lambda p: hashlib.sha1(open(p, "rb").read()).hexdigest()[:8] if os.path.exists(p) else "fehlt"
    try: head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=60).stdout.strip()[:8] or "?"
    except Exception: head = "?"
    z = f"KURZKETTE CODE: kurzkette.py aus {datei} (sha {sha(datei)}), Repo-Kopie von {os.path.realpath(repo)} (HEAD {head})"
    if datei == rk: return z, []
    if sha(datei) == sha(rk): return z + f" - anderer Ordner, inhaltsgleich mit {rk}", []
    return z, [f"KURZKETTE CODE nicht aus dem Repo: ausgefuehrt {datei} (sha {sha(datei)}) != {rk} (sha {sha(rk)}) - Orchestrator und Repo-Kopie "
               f"verschieden (Fall 1208f: Stufen des Repos fehlen still); mit {rk} starten"]


# 12.12.2026: FLECKEN-RANGLISTE nach der Finder-Liste (tools/flecken_rangliste.py, nur lesen, Sekunden): Flecken je Seite x Hoehenband + Ursachenstufe mit
# woertlichem Stufenurteil. REINE AUSGABE: rc != 0 / Ausnahme / keine Datei -> laute Zeile im kurzkette.log + Ergebnisfeld, NIE Abbruch, kein Rot.
# Frische per INHALT: liste_sha1 der Ausgabe == sha1 der Finder-Liste dieses Laufs (ausgaben_pruefen), nicht per mtime.
FLECKEN_RANGLISTE_WERKZEUG = "flecken_rangliste.py"


def flecken_rangliste_kurz(ctx, FL, lauf_fn=None):
    """-> info dict(rc, json, liste_sha1, zeile). FL = Ergebnis von finder_liste (braucht FL['json']). lauf_fn(cmd, aus) -> rc (Tests)."""
    lj = (FL or {}).get("json")
    if not lj or not os.path.exists(lj):
        return dict(rc=None, zeile=f"FLECKEN-RANGLISTE NICHT GELAUFEN: keine Finder-Liste dieses Laufs ({(FL or {}).get('zeile') or 'finder_liste fehlt'})")
    od = os.path.dirname(os.path.dirname(lj)); j = os.path.join(od, "audit", "flecken_rangliste.json")
    w = os.path.join(ctx["R"], "tools", FLECKEN_RANGLISTE_WERKZEUG)
    cmd = [sys.executable, "-I", w if os.path.exists(w) else os.path.join(T, FLECKEN_RANGLISTE_WERKZEUG), od, "--liste", lj, "--lauf", ctx["aus"], "--json", j]
    t = time.time(); log = os.path.join(ctx["aus"], "kurzkette.log")
    try:
        if lauf_fn: rc = lauf_fn(cmd, ctx["aus"])
        else:
            with open(log, "a") as L:
                L.write(f"\n[{time.strftime('%H:%M:%S')}] flecken_rangliste: {' '.join(cmd)}\n"); L.flush()
                rc = subprocess.run(cmd, cwd=ctx["repo"], stdout=L, stderr=subprocess.STDOUT, timeout=300).returncode
    except Exception as e: rc = f"{type(e).__name__}: {e}"
    try: sha = hashlib.sha1(open(lj, "rb").read()).hexdigest()[:16]
    except OSError as e: sha = f"unlesbar ({e})"
    J = _lade(j) if os.path.exists(j) else None
    if rc != 0 or not isinstance(J, dict) or J.get("liste_sha1") != sha:
        z = (f"FLECKEN-RANGLISTE FEHLER (reine Ausgabe, Kette laeuft weiter): rc {rc}, "
             + ("keine Datei" if not J else f"liste_sha1 {J.get('liste_sha1')} != Finder-Liste {sha} (veraltet)") + f" - {j}, Log {log}")
        try:
            with open(log, "a") as L: L.write(z + "\n")
        except OSError: pass
        return dict(rc=rc, json=j, liste_sha1=sha, zeile=z, fehler=True, sekunden=round(time.time() - t, 1))
    G = J.get("gruppen") or []; top = G[:10]
    return dict(rc=0, json=j, liste_sha1=sha, sekunden=round(time.time() - t, 1), gruppen=len(G),
                top=[dict(rang=g.get("rang"), seite=g.get("seite"), band=g.get("band"), K=g.get("K"), ursache=str(g.get("ursache"))[:200]) for g in G[:5]],
                zeile=f"FLECKEN-RANGLISTE: {len(G)} Gruppen, Top 10 mit Stufenurteil {sum(1 for g in top if g.get('urteil'))}, "
                      f"URSACHE UNBEKANNT {sum(1 for g in top if str(g.get('ursache', '')).startswith('URSACHE UNBEKANNT'))} -> {j}")


def messpruefer_kurz(ctx, lauf_fn=None):
    """08.12.2026: tools/methoden_messpruefer.py nach JEDEM Kurzlauf (Rueckblick 52 Befunde, lief nach keinem Kurzlauf) - REINE AUSGABE, kein Rot-Kriterium.
    --lauf <Vorlauf (kette_urteil.vorlauf_finden)> <aus> [--befunde <repo>/tools/befunde_status.json --pruefstand <commit>] --json <aus>/messpruefer.json.
    lauf_fn(cmd, aus) -> rc (Tests). -> (warn-Zeilen, info)."""
    aus = ctx["aus"]; j = os.path.join(aus, "messpruefer.json"); w = os.path.join(ctx["R"], "tools", "methoden_messpruefer.py")
    try:
        import kette_urteil as KU
        vor = KU.vorlauf_finden(aus, ctx.get("stand"))
    except Exception: vor = None
    bf = os.path.join(ctx["repo"], "tools", "befunde_status.json"); head = (ctx.get("C0") or {}).get("head")
    cmd = [sys.executable, "-I", w if os.path.exists(w) else os.path.join(T, "methoden_messpruefer.py"), "--lauf"] + ([vor] if vor else []) + [aus, "--repo", ctx["repo"]] \
        + (["--befunde", bf, "--pruefstand", head] if os.path.exists(bf) and head else []) + ["--json", j]
    t = time.time()
    if lauf_fn: rc = lauf_fn(cmd, aus)
    else:
        with open(os.path.join(aus, "kurzkette.log"), "a") as L:
            L.write(f"\n[{time.strftime('%H:%M:%S')}] methoden_messpruefer: {' '.join(cmd)}\n"); L.flush()
            try: rc = subprocess.run(cmd, cwd=ctx["repo"], stdout=L, stderr=subprocess.STDOUT, timeout=600).returncode
            except Exception as e: rc = f"{type(e).__name__}"
    J = _lade(j) if os.path.exists(j) and os.path.getmtime(j) >= int(ctx["t0"]) else None
    if not J: return [f"METHODEN-MESSPRUEFER KEIN ERGEBNIS (rc {rc}, {j})"], dict(rc=rc, zeile=f"METHODEN-MESSPRUEFER KEIN ERGEBNIS (rc {rc})")
    b = J.get("befunde") or []; hoch = sum(x.get("schwere") == "hoch" for x in b)
    zl = ", ".join(f"{k} {v}" for k, v in (J.get("zaehl") or {}).items() if v)
    info = dict(rc=rc, json=j, vorlauf=vor, n=len(b), hoch=hoch, zaehl=J.get("zaehl"), sekunden=round(time.time() - t),
                zeile=f"METHODEN-MESSPRUEFER: {len(b)} Befunde, {hoch} hoch ({zl or '-'}; Vorlauf {os.path.basename(vor) if vor else 'keiner'}) -> {j}")
    return ([f"METHODEN-MESSPRUEFER (nur Ausgabe, kein Rot): {len(b)} Befunde, {hoch} hoch"] if hoch else []), info


def ausgaben_pruefen(ctx, E):
    """08.12.2026: erwartete Ausgaben eines Kurzlaufs vorhanden? (finder_liste nur, wenn eingeschaltet; eingabeverlust mit Urteil rc 0/1; urteil.json und
    messpruefer.json in diesem Lauf geschrieben). -> Liste 'name: grund' der fehlenden."""
    aus, t0 = ctx["aus"], int(ctx["t0"]); neu = lambda p: os.path.exists(p) and os.path.getmtime(p) >= t0; fe = []
    if ctx.get("finder_liste"):
        fl = (E.get("finder_liste") or {}).get("json")
        if not (fl and neu(fl)): fe.append(f"finder_liste: {(E.get('finder_liste') or {}).get('zeile') or 'Stufe lief nicht'}")
        tp = E.get("tiefenprobe") or {}                                          # 11.12.2026 MM79: Stufe nach dem Finder (bewusst aus = kein Fehlen)
        if ctx.get("tiefenprobe", True) and not tp.get("aus") and not (tp.get("json") and neu(tp["json"])):
            fe.append(f"tiefenprobe: {tp.get('zeile') or 'Stufe lief nie (tiefenprobe_kurz nicht aufgerufen)'}")
        fr = E.get("flecken_rangliste") or {}                                   # 12.12.2026: Frische per Inhalt (liste_sha1), nicht mtime
        fl_sha = hashlib.sha1(open(fl, "rb").read()).hexdigest()[:16] if fl and os.path.exists(fl) else None
        if not fr: fe.append("flecken_rangliste: Stufe lief nie (flecken_rangliste_kurz nicht aufgerufen)")
        elif fr.get("fehler") or not fl_sha or (_lade(fr.get("json") or "") or {}).get("liste_sha1") != fl_sha:
            fe.append(f"flecken_rangliste: {'FEHLER rc ' + str(fr.get('rc')) if fr.get('fehler') else 'veraltet (liste_sha1 != Finder-Liste)'} (Zeile im kurzkette.log)")
    ev = E.get("eingabeverlust") or {}
    if ev.get("rc") not in (0, 1): fe.append(f"eingabeverlust: kein Urteil (rc {ev.get('rc')})")
    if not neu(os.path.join(aus, "urteil.json")): fe.append(f"urteil: {aus}/urteil.json nicht geschrieben")
    if not neu(os.path.join(aus, "messpruefer.json")): fe.append(f"messpruefer: {aus}/messpruefer.json nicht geschrieben")
    return fe


# ---------------------------------------------------------------- AUSWERTUNG NEBENEINANDER (12.12.2026)
# Abhaengigkeiten (gelesen + Lesemengen der Wiederverwendungs-Eintraege kurz_20261212_123534, strace): kamera_kanten_guete -> Bestenliste/Erfindung (bleibt
# davor, seriell); abweichungsfinder_liste -> tiefenprobe_flecken (liest die Liste); Bestenliste und Erfindung teilen den GLOBALEN Segmentierungs-/Himmels-
# Cache /media/oem/scan/rc-park_daten/<obj>/abweichungen/{seg,himmel} (aenderung_foto_tor.umgebung, Schreiben nicht atomar) -> bleiben NACHEINANDER in einer
# Spur. Finder (eigener seg/himmel im Laufordner) und Tiefenprobe lesen nichts, was Bestenliste/Erfindung schreiben (<audit>/bestenliste_tor.json,
# bestenliste-Cache), und umgekehrt (Finder-Liste nach audit/ liest keiner der beiden). RAM: Finder Spitze 7,4 GB (FINDER_RAM_MB) passt neben nichts in
# die Kurzketten-Buchung (8300) -> PLAN: Finder ALLEIN, danach Tiefenprobe || (Bestenliste -> Erfindung). Massliste-Tor (0 s) bleibt an seiner Stelle.
# Bedarf je Stufe aus dem gemessenen Register modelle/stufen_bedarf.json ('kurz_<werkzeug>', RAM/VRAM MiB; tools/stufen_parallel.bedarf, Uebersteuerung
# RCPARK_PARALLEL_BEDARF), Budget = Buchung des Jobs (stufen_parallel.budget: RCPARK_RAM_MB - 1500, RCPARK_GPU_MB). Ungemessen / ueber Budget / ohne
# Job-Buchung / Attrappen (Tests) / Schalter RCPARK_KURZKETTE_PARALLEL=0 -> SERIELL wie bisher (laute Zeile). Messung je Lauf (RSS + VRAM je Werkzeug,
# nvidia-smi + /proc alle 1 s) -> <aus>/auswertung_parallel.json (nicht im Ergebnis: das bleibt bitgleich zum seriellen Lauf). Test tools/test_kurzkette_parallel.py.
PARALLEL_SCHALTER = "RCPARK_KURZKETTE_PARALLEL"
VORAB_SPUREN = (("bestenliste_pruefung", "erfindung_pruefung"), ("tiefenprobe_kurz",))      # nach finder_liste; Spur = nacheinander, Spuren nebeneinander
VORAB_WERKZEUG = dict(bestenliste_pruefung="bestenliste_tor", erfindung_pruefung="erfindung_tor", finder_liste="abweichungsfinder", tiefenprobe_kurz="tiefenprobe_flecken")
VORAB_REIHE = ("bestenliste_pruefung", "erfindung_pruefung", "finder_liste", "tiefenprobe_kurz")   # alte Aufrufreihenfolge in auswerten (Nachreichen)


def vorab_plan(ctx, besten_fn=None):
    """-> (True/False, Zeile, Bedarf). Nebeneinander nur, wenn alles belegt ist (siehe Kopf)."""
    env = ctx.get("env") or os.environ; g = globals()
    if env.get(PARALLEL_SCHALTER, "1") == "0": return False, f"Schalter {PARALLEL_SCHALTER}=0", {}
    if not ctx.get("finder_liste") or not ctx.get("tiefenprobe", True):
        return False, "Finder/Tiefenprobe aus (Fliessband/Schalter) - Bestenliste und Erfindung teilen den Segmentierungs-Cache, nichts nebeneinander", {}
    if besten_fn is not None or ctx.get("erfindung_fn") or not all(getattr(g[n], "_vorab_echt", None) for n in VORAB_REIHE):
        return False, "Stufen-Attrappen (Test) - seriell", {}
    if not env.get("RCPARK_JOB"): return False, "keine Job-Buchung (RCPARK_JOB fehlt) - ohne Buchung nichts nebeneinander", {}
    import stufen_parallel as SP
    B = {n: SP.bedarf("kurz_" + VORAB_WERKZEUG[n], env=env) for s in VORAB_SPUREN for n in s}
    fehlt = [f"kurz_{VORAB_WERKZEUG[n]}" for n, b in B.items() if b is None]
    if fehlt: return False, f"Bedarf ungemessen ({', '.join(fehlt)}; Register {env.get('RCPARK_STUFEN_BEDARF') or SP.BEDARF_REGISTER}) - seriell", B
    ram, gpu = SP.budget(env)
    r_ = sum(max(B[n][0] for n in s) for s in VORAB_SPUREN); g_ = sum(max(B[n][1] for n in s) for s in VORAB_SPUREN)
    z = f"Bedarf RAM {r_} / VRAM {g_} MiB, Budget RAM {ram} / VRAM {gpu} MiB (Buchung RCPARK_RAM_MB {env.get('RCPARK_RAM_MB')}, RCPARK_GPU_MB {env.get('RCPARK_GPU_MB')})"
    if r_ > ram or g_ > gpu: return False, f"ueber Budget: {z} - seriell", B
    return True, z, B


class AuswertungVorab:
    """Faeden der Auswertung. starten(): Steuerfaden rechnet finder_liste, danach die Spuren aus VORAB_SPUREN nebeneinander (je Spur nacheinander).
    holen(name) (Hauptfaden, in alter Reihenfolge): wartet auf die Stufe, haengt ihr Teil-Log ans Kettenlog, spielt ihre Eingabe-Zaehlung ein, gibt das
    Ergebnis zurueck oder wirft ihre Ausnahme. Ausnahme in einer Stufe -> keine weitere Stufe startet (laufende Unterprozesse enden normal bzw. mit ihrem
    Zeitlimit); holen einer nie gestarteten Stufe wirft die erste Ausnahme. schliessen(): stoppt, wartet auf alle Faeden, reicht Liegengebliebenes nach
    (nie still), schreibt die Messung <aus>/auswertung_parallel.json. parallel=False: nur Messung (Bedarf fuer das Register), Stufen seriell wie bisher."""
    def __init__(s, ctx, parallel, zeile, bedarf=None, messen=True):
        s.ctx, s.parallel, s.zeile, s.bedarf, s.messen = ctx, parallel, zeile, bedarf or {}, messen
        s.fertig = {n: threading.Event() for n in VORAB_REIHE}; s.erg, s.teil, s.zeit, s.messung = {}, {}, {}, {}
        s.stopp = threading.Event(); s.fehler = None; s.steuer = None; s.mess = None; s.t0 = time.time(); s.geholt = set()

    def hat(s, name): return s.parallel and name in s.fertig and name not in s.geholt

    def _stufe(s, name, *a, **k):
        if s.stopp.is_set(): s.fertig[name].set(); return
        _FADEN.teil = s.teil[name] = dict(logs=[], zaehlung=[]); s.zeit[name] = [round(time.time() - s.t0, 1), None]
        try: s.erg[name] = ("ok", globals()[name]._vorab_echt(s.ctx, *a, **k))
        except BaseException as e: s.erg[name] = ("fehler", e); s.fehler = s.fehler or e; s.stopp.set()
        finally: _FADEN.teil = None; s.zeit[name][1] = round(time.time() - s.t0, 1); s.fertig[name].set()

    def _spur(s, namen):
        for n in namen:
            if n == "tiefenprobe_kurz":
                art, FL = s.erg.get("finder_liste", (None, None))
                if art != "ok": s.fertig[n].set(); continue                    # Finder warf -> seriell kaeme die Tiefenprobe nie dran
                s._stufe(n, FL[1], lauf_fn=s.ctx.get("tiefenprobe_lauf_fn"))
            else: s._stufe(n)

    def _steuer(s):
        s._stufe("finder_liste")
        sp = [threading.Thread(target=s._spur, args=(x,), name=f"kurz-vorab-{x[0]}", daemon=True) for x in VORAB_SPUREN]
        for t in sp: t.start()
        for t in sp: t.join()
        for n in VORAB_REIHE: s.fertig[n].set()                                 # nie ewig warten

    def starten(s):
        if s.parallel: s.steuer = threading.Thread(target=s._steuer, name="kurz-vorab", daemon=True); s.steuer.start()
        if s.messen: s.mess = threading.Thread(target=s._messen, name="kurz-vorab-messen", daemon=True); s.mess.start()
        return s

    def _nachreichen(s, name):
        import eingabe_zaehlung as EZ
        T_ = s.teil.pop(name, None)
        if not T_: return
        with open(os.path.join(s.ctx["aus"], "kurzkette.log"), "a") as L:
            for p in T_["logs"]:
                if os.path.exists(p): L.write(open(p, errors="replace").read()); os.remove(p)
        for zj, ziel_z, jetzt, info in T_["zaehlung"]: info["eingabe_zaehlung"] = f"{EZ.einspielen(zj, ziel_z, jetzt=jetzt)} Stelle(n) -> {ziel_z}"

    def holen(s, name):
        s.fertig[name].wait(); s.geholt.add(name); s._nachreichen(name)
        art, w = s.erg.get(name, (None, None))
        if art == "ok": return w
        s.schliessen()
        raise (w if art == "fehler" else (s.fehler or RuntimeError(f"Vorab-Stufe {name} lief nicht (Abbruch einer anderen Stufe)")))

    def _messen(s):
        """RSS (VmRSS) und VRAM (nvidia-smi je PID) der Nachfahren-Prozesse je Werkzeug + gleichzeitige Summen, alle 1 s."""
        me = os.getpid(); W = {v + ".py": k for k, v in VORAB_WERKZEUG.items()}; M = s.messung; nv = shutil.which("nvidia-smi")
        while not s.stopp.is_set():
            try:
                eltern, wz, rss = {}, {}, {}
                for p in os.listdir("/proc"):
                    if not p.isdigit(): continue
                    try:
                        st = open(f"/proc/{p}/stat").read(); eltern[int(p)] = int(st[st.rindex(")") + 2:].split()[1])
                        c = open(f"/proc/{p}/cmdline", "rb").read().decode("utf-8", "replace").split("\0")
                        w_ = next((w for w in W if any(x.endswith(w) for x in c)), None) if c and not c[0].endswith("strace") else None
                        if w_: wz[int(p)] = w_; rss[int(p)] = next((int(z.split()[1]) // 1024 for z in open(f"/proc/{p}/status") if z.startswith("VmRSS")), 0)
                    except (OSError, ValueError, IndexError): pass
                def nachfahr(p):
                    for _ in range(64):
                        p = eltern.get(p)
                        if p is None: return False
                        if p == me: return True
                    return False
                eigen = {p: w for p, w in wz.items() if nachfahr(p)}; vr = {}
                if nv and eigen:
                    o = subprocess.run([nv, "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
                    for z in o.splitlines():
                        q = [x.strip() for x in z.split(",")]
                        if len(q) == 2 and q[0].isdigit() and int(q[0]) in eigen and q[1].isdigit(): vr[int(q[0])] = int(q[1])
                je = {}
                for p, w in eigen.items(): je.setdefault(w, [0, 0]); je[w][0] += rss.get(p, 0); je[w][1] += vr.get(p, 0)
                for w, (r, v) in je.items():
                    e = M.setdefault(W[w], dict(rss_spitze_mb=0, vram_spitze_mib=0)); e["rss_spitze_mb"] = max(e["rss_spitze_mb"], r); e["vram_spitze_mib"] = max(e["vram_spitze_mib"], v)
                g = M.setdefault("_gleichzeitig", dict(rss_summe_spitze_mb=0, vram_summe_spitze_mib=0, max_stufen=0))
                g["rss_summe_spitze_mb"] = max(g["rss_summe_spitze_mb"], sum(r for r, _ in je.values()))
                g["vram_summe_spitze_mib"] = max(g["vram_summe_spitze_mib"], sum(v for _, v in je.values())); g["max_stufen"] = max(g["max_stufen"], len(je))
            except Exception as e: M["_fehler"] = f"{type(e).__name__}: {e}"[:200]
            s.stopp.wait(1.0)

    def schliessen(s):
        if s.steuer is not None and s.steuer.is_alive(): s.stopp.set(); s.steuer.join()     # Abbruch: nichts Neues starten, Laufendes abwarten
        s.stopp.set()
        if s.mess is not None: s.mess.join()
        for n in VORAB_REIHE: s._nachreichen(n)
        try:
            json.dump(dict(modus="nebeneinander" if s.parallel else "seriell", zeile=s.zeile, bedarf={"kurz_" + VORAB_WERKZEUG[n]: b for n, b in s.bedarf.items()},
                           zeiten_s=s.zeit, wand_s=round(time.time() - s.t0, 1), messung=s.messung,
                           fehler=None if s.fehler is None else f"{type(s.fehler).__name__}: {s.fehler}"[:300]),
                      open(os.path.join(s.ctx["aus"], "auswertung_parallel.json"), "w"), indent=1, ensure_ascii=False)
        except OSError: pass
        g = s.messung.get("_gleichzeitig") or {}
        return (f"KURZKETTE AUSWERTUNG {'NEBENEINANDER' if s.parallel else 'SERIELL'}: {round(time.time() - s.t0)} s ab Kantenbeleg, gleichzeitig hoechstens "
                f"{g.get('max_stufen')} Stufe(n), RSS-Summe {g.get('rss_summe_spitze_mb')} MB, VRAM-Summe {g.get('vram_summe_spitze_mib')} MiB -> {s.ctx['aus']}/auswertung_parallel.json")


def stl_abbruch(ctx):
    """17.12.2026 P0-C: Vorpruefung von auswerten(): byteidentisches STL + gleiches Messgeraet -> Ergebnis abbruch=stl_unveraendert (sonst None)."""
    if not ctx.get("getrennt") and ctx.get("finder_liste") and ctx.get("rk") in GUT_RC_KETTE + (None,) \
            and os.path.exists(ctx["stl"]) and os.path.getmtime(ctx["stl"]) > ctx.get("t0", 0):   # 17.12.2026 P0-C: byteidentisches STL + gleiches Messgeraet -> nicht messen
        su, su_z = stl_unveraendert(ctx)
        if su:
            E = dict(gruen=False, abbruch="stl_unveraendert", rot=[su_z], warnung=[], zeit=time.strftime("%Y-%m-%d %H:%M:%S"), commit=(ctx.get("C0") or {}).get("head"),
                     ziel=ctx["ziel"], stand=ctx.get("stand"), aus=ctx["aus"], kette_rc=ctx.get("rk"), messgeraet=ctx.get("messgeraet"),
                     dauer_min=round((time.time() - ctx.get("t0", time.time())) / 60, 1))
            json.dump(E, open(os.path.join(ctx["aus"], "kurzkette_ergebnis.json"), "w"), indent=1, ensure_ascii=False)
            print(f"KURZKETTE ABBRUCH {su_z} (kein Eintrag unter ergebnisse/, Messung des Vorlaufs gilt; trotzdem messen: RCPARK_KURZKETTE_GLEICHES_STL=1)", flush=True)
            return E
        print(f"KURZKETTE STL-VERGLEICH: {su_z}", flush=True)
    return None


def auswerten(ctx, bestand_fn=None, stand_fn=None, besten_fn=None, pruefer_fn=None):
    """Zweite Haelfte von lauf(): bei getrennt erst das Bestand-Tor messen, dann alle Pruefungen + Ergebnisdatei.
    stand_fn(ctx, zonen) -> ({zone: F1}, grund): Stand-STL gepaart messen (Standard stand_gegenmessung; Tests spielen sie)."""
    E_ab = stl_abbruch(ctx)                                                          # 17.12.2026 P0-C: STL unveraendert -> nicht messen
    if E_ab: return E_ab
    ziel, stand, repo, fotos, wurzel, ziel_min, t0, rot, C0, P, BT_stand, aus, bz, R, stl, rk, t_k, t_kopie = (ctx[k] for k in (
        "ziel", "stand", "repo", "fotos", "wurzel", "ziel_min", "t0", "rot", "C0", "P", "BT_stand", "aus", "bz", "R", "stl", "rk", "t_k", "t_kopie"))
    t_m = 0
    if ctx.get("getrennt"):
        t_m = time.time()
        if bestand_fn: bestand_fn(ctx)
        else:
            with open(os.path.join(aus, "kurzkette.log"), "a") as L:
                L.write(f"\n[{time.strftime('%H:%M:%S')}] bestand_tor (Fliessband, nach dem Bau): {' '.join(bestand_cmd(ctx))}\n"); L.flush()
                rb = subprocess.run(bestand_cmd(ctx), cwd=R, stdout=L, stderr=subprocess.STDOUT, env=ctx["env"], timeout=3600).returncode
            if rb not in (0, 2, 5): rot.append(f"Bestand-Tor rc {rb} (Fliessband-Messung)")
        t_m = round(time.time() - t_m)
    log = open(os.path.join(aus, "kurzkette.log"), errors="replace").read()
    erg_z = next((z for z in reversed(log.splitlines()) if "ERGEBNIS DES" in z), "")
    if rk not in GUT_RC_KETTE: rot.append(f"Kette rc {rk} (Abbruch/Absturz) - {aus}/kurzkette.log")
    st_rot = stufen_pruefung(os.path.join(P.get("daten") or aus, "gesamtkette_bericht.json"), stl, t0)      # 07.12.2026 KET107: Stufen-Absturz trotz Ketten-rc 4
    rot += st_rot
    if "Traceback" in log: rot.append("Traceback im Kettenlog")
    elif "Python-Absturz" in log and not any(r.startswith("STUFE ABGESTUERZT") for r in st_rot):
        rot.append("Python-Absturz im Kettenlog (Stufe nicht im Bericht) - " + next((z.strip() for z in log.splitlines() if "Python-Absturz" in z), "")[:200])
    if not (os.path.exists(stl) and os.path.getmtime(stl) > t0): rot.append(f"STL nicht neu gebaut ({stl} aelter als der Start) - Generator lief nicht")
    A = os.path.join(R, "modelle", ziel, "audit")
    BW = _lade(os.path.join(A, "bauweise_bilanz.json")); BZ = _lade(bz) or {}
    if not BW or os.path.getmtime(os.path.join(A, "bauweise_bilanz.json")) < t0: rot.append("Bauweise-Bilanz nicht in diesem Lauf geschrieben")
    elif BZ.get("regel") != BW.get("regel"): rot.append(f"BAUWEISE ungepaart: Stand Regel {BZ.get('regel')} != Lauf Regel {BW.get('regel')} - nicht vergleichbar")
    elif BZ.get("x") is not None and BW["x"] < BZ["x"]: rot.append(f"BAUWEISE gesunken: {BW['x']}/{BW['N']} < Stand {BZ['x']}/{BZ['N']} (gepaart, Regel {BZ.get('regel') or 'r1'})")
    BT = _lade(os.path.join(A, "bestand_tor.json")); geerbt_w = []; GP = {}
    if not BT or os.path.getmtime(os.path.join(A, "bestand_tor.json")) < t0: rot.append("Bestand-Tor nicht gelaufen (kein Vergleich je Bauteil)")
    else:
        nr = neue_rueckschritte(BT.get("rueckschritt"), BT_stand)
        z_f1 = sorted({_schluessel(x)[0] for x in nr if _schluessel(x)[1] is not None})
        if z_f1:                                                                     # 04.12.2026 KET54: gepaarter Stand-Bezug (gleiche Fotos, gleicher Messcode)
            GP, grund_ = (stand_fn or stand_gegenmessung)(ctx, z_f1)
            if grund_: geerbt_w.append(f"STAND-GEGENMESSUNG fehlgeschlagen ({grund_}) - F1-Rueckschritte bleiben NEU")
            nr2 = neue_rueckschritte(nr, [], gepaart=GP)
            for x in nr:
                if x not in nr2: k_, v_ = _schluessel(x); geerbt_w.append(f"GEERBT (Stand-STL mit denselben {fotos} Fotos {GP[k_]:.3f}, dieser Commit {v_:.3f}): {x} - Sache des vollen Laufs/Bauteil-Agenten")
            nr = nr2
        if nr: rot.append(f"BESTAND RUECKSCHRITT NEU (nicht schon im Stand): " + "; ".join(nr)[:400])
    KG_rot, KG = (ctx.get("kanten_guete_fn") or kanten_guete_kurz)(ctx)          # 10.12.2026 M1d: Kamera-Bewertung VOR ihren Verbrauchern (Bestenliste, Erfindung)
    rot += KG_rot; print(f"KURZKETTE {KG['zeile']}", flush=True)
    # 12.12.2026 AUSWERTUNG NEBENEINANDER: Stufen ggf. im Vorab-Faden (AuswertungVorab); die Aufrufe unten holen ihr Ergebnis in ALTER Reihenfolge ab.
    VP_ok, VP_z, VP_b = vorab_plan(ctx, besten_fn)
    VA = AuswertungVorab(ctx, VP_ok, VP_z, VP_b, messen=ctx.get("vorab_messen", bool((ctx.get("env") or {}).get("RCPARK_JOB")))).starten()
    print(f"KURZKETTE AUSWERTUNG {'NEBENEINANDER' if VP_ok else 'SERIELL'}: {VP_z}", flush=True)
    ctx["_vorab"] = VA
    try:
        BL_rot, BL = (besten_fn or bestenliste_pruefung)(ctx)                        # 07.12.2026 TOR125/126: gegen den BESTEN Stand, nicht nur den geerbten
        # 10.12.2026 KET168: abgebrochene Kette (rc 3, z. B. PLATZ ZU KNAPP vor bauen_mit_bauplan) = STL einer FRUEHEREN Baustufe. Die Bestenliste meldete dessen
        # fehlende Bauteile als Rueckschritt des Codes (kurz_20261209_232105). Rueckschritt-Zeilen dann ausdruecklich als TEILSTAND, nicht dem Code zuzuschreiben.
        import kette_urteil as KU_
        TS = KU_.teilstand(os.path.join(P.get("daten") or aus, "gesamtkette_bericht.json"))     # derselbe Bericht wie stufen_pruefung oben
        if TS and TS.get("abbruch"):
            rot.append(f"TEILSTAND: Kette brach ab bei {TS['abbruch']['stufe']} ({TS['abbruch']['fehler'][:120]}), fertige Baustufen {TS['bau_fertig']} - "
                       "Bestenliste/Finder/Urteil bewerten ein UNFERTIGES Modell; Rueckschritte NICHT dem Code zuschreiben, Lauf wiederholen")
            BL_rot = [f"TEILSTAND (nicht dem Code zuzuschreiben) - {z}" for z in BL_rot]
        rot += BL_rot
        ZT_ = (BL or {}).get("zonen_tor") or {}
        if ZT_.get("aktiv") and ZT_.get("geerbt"):                                   # S03: geerbte Rote sperren nicht, werden aber nie verschwiegen
            geerbt_w.append(f"BESTENLISTE GEERBT (Zonen-Tor, sperrt nicht; {ZT_.get('zeile')}): " + "; ".join(ZT_["geerbt"])[:1200])
        elif ZT_ and not ZT_.get("aktiv"): geerbt_w.append(f"BESTENLISTE {ZT_.get('zeile')}")
        if ZT_.get("aktiv") and ZT_.get("warnung_ausserhalb"):                       # S03 (b): ausserhalb der Zone schlechter, Geometrie gleich -> Verdeckung/Lineal
            geerbt_w.append("BESTENLISTE WARNUNG AUSSERHALB DER ZONE (sperrt nicht, Verdeckung/Lineal pruefen): " + "; ".join(ZT_["warnung_ausserhalb"])[:1200])
        EF_rot, EF = (ctx.get("erfindung_fn") or erfindung_pruefung)(ctx)            # 09.12.2026 TOR132: ANNAHME-Geometrie braucht Fotobeleg
        rot += EF_rot
        FL = None
        if ctx.get("finder_liste"):                                                  # 08.12.2026: Finder als Arbeitsliste (nur lauf(), Tests ohne den Schalter)
            FL_rot, FL = finder_liste(ctx); rot += FL_rot; print(f"KURZKETTE {FL['zeile']}", flush=True)
        TP = None
        if ctx.get("finder_liste"):                                                  # 11.12.2026 MM79: Tiefenprobe je Kantenfleck, NACH dem Finder (liest seine Liste)
            TP_rot, TP = tiefenprobe_kurz(ctx, FL, lauf_fn=ctx.get("tiefenprobe_lauf_fn")); rot += TP_rot; print(f"KURZKETTE {TP['zeile']}", flush=True)
    finally:
        ctx.pop("_vorab", None); VA_z = VA.schliessen()
    print(VA_z, flush=True)
    FR = flecken_rangliste_kurz(ctx, FL, lauf_fn=ctx.get("flecken_rangliste_lauf_fn")) if ctx.get("finder_liste") else None   # 12.12.: reine Ausgabe
    if FR is not None: print(f"KURZKETTE {FR['zeile']}", flush=True)
    ML_rot, ML = massliste_tor_kurz(ctx, lauf_fn=ctx.get("massliste_tor_lauf_fn")); rot += ML_rot; print(f"KURZKETTE {ML['zeile']}", flush=True)
    HV = os.path.join(A, "hand_vergleich.json")
    if not (os.path.exists(HV) and os.path.getmtime(HV) >= t0): rot.append("Handvergleich nicht gelaufen (referenz_hand?)")
    RI_, ri_fehler = rot_inventar_kurz(ziel, A, P.get("daten") or aus, aus, t0)          # 04.12.2026 M2: Fehler = ROT, nie still
    if ri_fehler: rot.append(ri_fehler)
    EV_w, EV = eingabeverlust_kurz(A, t0)                                          # 08.12.2026: stille Eingabeverluste nur als WARNUNG (nach Messung ggf. Rot)
    C1 = codestand(repo); cs_rot, cs_hinweis = codestand_vergleich(repo, C0, C1)      # 05.12.2026: Doku-Commit waehrend des Laufs = Hinweis, nicht ROT
    if cs_rot: rot.append(cs_rot)
    dauer = round((time.time() - t0) / 60, 1)
    CB = cache_bilanz(os.path.join(aus, "kurzkette.log")); print(f"KURZKETTE {CB['zeile']}", flush=True)   # 17.12.2026 Laufzeit-Waechter Stufen-Cache
    cb_w = ([f"STUFEN-CACHE 0 Treffer bei {CB['gerechnet']} cachefaehigen Stufen ({CB['zeile']})"] if CB["treffer"] == 0 and CB["gerechnet"] else []) + \
           ([f"STUFEN-CACHE nie gefragt (Schalter RCPARK_STUFEN_CACHE={(ctx.get('env') or {}).get('RCPARK_STUFEN_CACHE', os.environ.get('RCPARK_STUFEN_CACHE'))})"] if CB["treffer"] + CB["gerechnet"] == 0 and ctx.get("kette_echt") else [])
    warn = ([f"zu langsam: {dauer} min > Ziel {ziel_min} min"] if dauer > ziel_min else []) + cb_w + geerbt_w + ([cs_hinweis] if cs_hinweis else []) + EV_w + ([EF["warnung"]] if EF.get("warnung") else [])
    E = dict(gruen=not rot, rot=rot, warnung=warn, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), commit=C0["head"], repo=os.path.abspath(repo), ziel=ziel, stand=stand, aus=aus,
             dauer_min=dauer, sekunden=dict(kopie=t_kopie, kette=t_k, messung_getrennt=t_m), kette_rc=rk, ergebnis_zeile=erg_z[:1500], stufen=P["laufen"],
             veraltet_nicht_nachgezogen=sorted(P["veraltet"]), ergaenzt=P.get("ergaenzt") or {}, nicht_geprueft=P.get("nicht_geprueft_text") or [], bauweise=dict(stand=BZ.get("x"), N_stand=BZ.get("N"), neu=(BW or {}).get("x"), N_neu=(BW or {}).get("N"),
             klassen=(BW or {}).get("klassen"), zeile=(BW or {}).get("zeile")), bestand=dict(rueckschritt=(BT or {}).get("rueckschritt"), geerbt_aus_stand=len(BT_stand),
             stand_gepaart=GP, zonen={z: e.get("urteil") for z, e in ((BT or {}).get("zonen") or {}).items()}), bestenliste=BL, fotos_je_zone=fotos,
             rot_inventar=RI_ or dict(zeile=ri_fehler), eingabeverlust=EV, teilstand=TS, erfindung=EF, kanten_guete=KG, stufen_cache=CB)
    if FL is not None: E["finder_liste"] = FL
    import kette_codestand as KC_; E["schalter"] = ctx.get("schalter") if "schalter" in ctx else KC_.schalter(ctx.get("env") or os.environ)   # 16.12.2026 P-D
    E["nutzerwahlen"] = ctx.get("nutzerwahlen")
    # 17.12.2026 P0-C/WER162: uncommitteter Codestand des Laufs (3 Paare 14./15.12. gleicher Commit+Stand -> anderes STL; ohne dieses Feld ist "gleicher Code" unbelegt)
    E["codestand"] = dict(sauber=C0.get("sauber"), geaendert=C0.get("geaendert"), ende_sauber=C1.get("sauber"), ende_geaendert=C1.get("geaendert"))
    if TP is not None: E["tiefenprobe"] = {k_: v_ for k_, v_ in TP.items() if k_ != "cmd"}
    E["massliste_tor"] = ML
    if FR is not None: E["flecken_rangliste"] = FR
    json.dump(E, open(os.path.join(aus, "kurzkette_ergebnis.json"), "w"), indent=1, ensure_ascii=False)
    if C0["head"]:
        os.makedirs(os.path.join(wurzel, "ergebnisse"), exist_ok=True); json.dump(E, open(ergebnis_pfad(C0["head"], wurzel), "w"), indent=1, ensure_ascii=False)
    print(("KURZKETTE GRUEN" if not rot else "KURZKETTE ROT") + f": Commit {C0['head'][:12]}, {dauer} min (Kopie {t_kopie} s, Kette {t_k} s), Bauweise "
          f"{BZ.get('x')}/{BZ.get('N')} -> {(BW or {}).get('x')}/{(BW or {}).get('N')}" + ("".join(f"\n  ROT: {r}" for r in rot)) + ("".join(f"\n  WARNUNG: {r}" for r in warn)), flush=True)
    print(f"  {E['rot_inventar']['zeile']}" + (f" (Liste: {RI_['json']})" if RI_ else ""), flush=True)
    print(f"  Ergebnis {aus}/kurzkette_ergebnis.json; veraltete Messstufen (nicht nachgezogen, prueft der volle Lauf): {len(P['veraltet'])}", flush=True)
    print(f"  {urteil_schreiben(ctx)} (reine Ausgabe {aus}/urteil.md)", flush=True)            # 08.12.2026: EIN Urteil je Aenderung, kein Rot-Kriterium
    MP_w, MP = messpruefer_kurz(ctx, pruefer_fn)                                     # 08.12.2026: Messpruefer nach jedem Kurzlauf, reine Ausgabe
    print(f"  {MP['zeile']}" + "".join(f"\n  WARNUNG {w}" for w in MP_w), flush=True)
    E["messpruefer"] = MP
    fe = ausgaben_pruefen(ctx, E); E["ausgaben_fehlen"] = fe                        # 08.12.2026 Fall 1208f: fehlende Ausgaben laut, nie still
    for f_ in fe: print(f"KURZKETTE AUSGABE FEHLT: {f_}", flush=True)
    json.dump(E, open(os.path.join(aus, "kurzkette_ergebnis.json"), "w"), indent=1, ensure_ascii=False)
    if C0["head"]: json.dump(E, open(ergebnis_pfad(C0["head"], wurzel), "w"), indent=1, ensure_ascii=False)
    return E


# ---------------------------------------------------------------- SAMMEL-KURZKETTE (30.11.2026, Hauptlauf/Nutzer: "Wir muessen deutlich schneller werden")
# Mehrere wartende Zweige nacheinander auf DENSELBEN eingefrorenen Stand legen, je ZONE gepaart gegen den Basislauf (HEAD dieses Repos) vergleichen.
# Zweig-Angabe: name=ref[+ref...]; ref = Commit (cherry-pick) oder Commit@pfad|pfad (nur diese Dateien aus dem Commit, git apply --3way; z. B. Verdachung ohne Bogensteine).
# Je Zweig: temporaerer Worktree (detached, unter <wurzel>/sammel_*/wt_<name>) auf HEAD + refs, commit, lauf(); danach Worktree sauber entfernen.
# Urteil je Zone: d = F1(Zweig) - F1(Basis) auf demselben Fotosatz; schlechter, wenn d < -2 x max(se), besser, wenn d > +2 x max(se) (wie bestand_tor), sonst gleich;
# n < 3 = kein Urteil. Zweig FAELLT RAUS bei: Zone schlechter, Bauweise x sinkt gegen Basis, neue ROT-Zeile gegenueber Basis, nicht anwendbar.

def _zonen(E):
    """Zonenmass eines Laufs aus seinem Ausgabeordner: {zone: dict(neu, se, n)}."""
    BT = _lade(os.path.join(E["aus"], "repo", "modelle", E["ziel"], "audit", "bestand_tor.json")) or {}
    return {z: dict(neu=e.get("neu"), se=e.get("se") or e.get("streuung") or 0.0, n=e.get("n") or 0) for z, e in (BT.get("zonen") or {}).items()}


def zonen_vergleich(Z0, Z1):
    """-> {zone: (urteil, d)} mit urteil in besser/gleich/schlechter/kein Urteil."""
    out = {}
    for z in sorted(set(Z0) | set(Z1)):
        a, b = Z0.get(z) or {}, Z1.get(z) or {}
        if a.get("neu") is None or b.get("neu") is None or min(a.get("n") or 0, b.get("n") or 0) < 3: out[z] = ("kein Urteil", None); continue
        d = round(b["neu"] - a["neu"], 4); g = 2 * max(a.get("se") or 0.0, b.get("se") or 0.0)
        out[z] = ("schlechter" if d < -g else "besser" if d > g else "gleich", d)
    return out


def _rot_kern(r):
    return re.sub(r"[0-9.]+ ?min|Commit [0-9a-f]+|[0-9a-f]{12}", "", r)[:80]


def zweig_urteil(E0, E1, V):
    """-> (faellt_raus, gruende)."""
    g = [f"Zone {z} schlechter (d {d:+.3f})" for z, (u, d) in V.items() if u == "schlechter"]
    x0, x1 = (E0.get("bauweise") or {}).get("neu"), (E1.get("bauweise") or {}).get("neu")
    if x0 is not None and (x1 is None or x1 < x0): g.append(f"BAUWEISE {x0} -> {x1}")
    k0 = {_rot_kern(r) for r in E0.get("rot") or []}
    g += [f"neu ROT: {r[:200]}" for r in E1.get("rot") or [] if _rot_kern(r) not in k0 and not r.startswith("BAUWEISE")]
    return bool(g), g


def _git(repo, *a, **k):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, timeout=300, **k)


BAU_NEUTRAL = ("tools/schnelltest.sh", "tools/schwellen_register.json")   # Konflikte hier (und in *.md) beruehren den Bau nicht


def zweig_anlegen(basis, wt, refs, start="HEAD"):
    """Worktree wt (detached HEAD von basis) + refs anwenden und committen. -> (ok, text)."""
    r = _git(basis, "worktree", "add", "--detach", wt, start)
    if r.returncode: return False, "worktree add: " + r.stderr[-300:]
    for ref in refs:
        c, _, pf = ref.partition("@")
        if pf:
            d = _git(wt, "show", "--format=", c, "--", *pf.split("|")).stdout
            if not d.strip(): return False, f"{ref}: leerer Diff"
            r = subprocess.run(["git", "-C", wt, "apply", "--3way", "--index"], input=d, capture_output=True, text=True, timeout=300)
            if r.returncode: return False, f"{ref}: apply: " + (r.stderr or r.stdout)[-300:]
            r = _git(wt, "commit", "-q", "-m", f"Sammel-Kurzkette: {ref}")
        else:
            r = _git(wt, "cherry-pick", "-x", c)
            if r.returncode:
                kf = _git(wt, "diff", "--name-only", "--diff-filter=U").stdout.split()
                code = [f for f in kf if not (f.endswith(".md") or f in BAU_NEUTRAL)]
                if kf and not code:         # nur Doku/Register/Schnelltest im Konflikt: fuer den BAU ohne Belang -> Basisfassung behalten
                    for f in kf: _git(wt, "checkout", "--ours", "--", f); _git(wt, "add", "--", f)
                    r = _git(wt, "-c", "core.editor=true", "cherry-pick", "--continue")
                if r.returncode: _git(wt, "cherry-pick", "--abort"); return False, f"{c}: cherry-pick Konflikt in {', '.join(code or kf) or '?'}"
        if r.returncode: return False, f"{ref}: commit: " + (r.stderr or r.stdout)[-300:]
    return True, _git(wt, "rev-parse", "HEAD").stdout.strip()


def zweig_stufen(stand, basis_tools, zweig_tools, geaendert=()):
    """Stufen des Standes, deren erreichbarer Code der Zweig aendert (code_stand-Teile Basis vs Zweig). -> (teilbar[], nicht_teilbar[(stufe, gruppe)]).
    NUR direkte Werkzeuge der Stufe (Kopf der Stufe), nicht alles Erreichbare: sonst zieht eine Aenderung an einem Hilfsmodul (teil_fotoform, linien_bauteile)
    alle 13 Bauplan-/Fototor-Stufen nach (= 55 min, Messung 30.11.). Hilfsmodule wirken ueber den Generator/Bestand-Tor ohnehin mit.
    Teilbare (kanten/fototor/fenster/bauplan) laufen in der Kurzkette des Zweigs mit; nicht teilbare (fassaden) kann die Kurzkette NICHT pruefen."""
    S = json.load(open(os.path.join(stand, "stand.json"))); karte = BS.stufen_karte(open(os.path.join(zweig_tools, "gesamtkette.py")).read()); ja, nein = [], []
    for n, e in S["stufen"].items():
        if e.get("gruppe") not in BS.GUARD_GRUPPEN or not e.get("werkzeuge") or n.startswith(("bauen", "abnahme_nach")) or n in BS.IMMER: continue
        w = (BS.karte_eintrag(karte, n) or {}).get("werkzeuge") or e["werkzeuge"]
        if e["gruppe"] == "fototor": continue      # Fototor = Pruefung des Standes, baut keine Gestalt; teil_fotoform/foto_diff wirken ueber das Bestand-Tor mit
        if any(os.path.basename(x) in geaendert for x in w): (ja.append(n) if e["gruppe"] in BS.TEIL_GRUPPEN else nein.append((n, e["gruppe"])))
    return ja, nein


def zweig_entfernen(basis, wt):
    r = _git(basis, "worktree", "remove", wt)          # ohne --force: der Worktree ist committet; Rest bleibt stehen und wird gemeldet
    return r.returncode == 0 or print(f"  Worktree {wt} NICHT entfernt: {r.stderr.strip()[-200:]}", flush=True)


def sammel(ziel, zweige, stand=None, basis=ROOT, fotos=3, wurzel=WURZEL, ziel_min=10.0, lauf_fn=None, basis_commit=None, stufen_pruefen=True,
           fliessband=True, bau_fn=None, mess_fn=None):
    """zweige = [(name, [refs])]. -> Ergebnis-dict (auch <wurzel>/<ziel>/sammel_<zeit>.json).
    FLIESSBAND (Nutzeridee 30.11.: CPU und GPU stapeln): Zweig N misst (Bestand-Tor auf seinem fertigen STL) in einem Nebenfaden, waehrend Zweig N+1 baut.
    Zweige sind unabhaengig (eigene Ueberlagerung, eigener Worktree) - kein Ergebnisrisiko; Buchung des Jobs: ein Bau + eine Messung (VRAM <= 6500 MiB).
    lauf_fn gesetzt = alter Weg nacheinander (Tests); bau_fn/mess_fn ersetzen lauf(getrennt=True)/auswerten (Tests)."""
    band_ = fliessband and lauf_fn is None
    bau_fn = bau_fn or (lambda *a: lauf(*a, getrennt=True)); mess_fn = mess_fn or auswerten
    basis_fn = lauf_fn or (lambda *a: (mess_fn(bau_fn(*a)) if band_ else lauf(*a)))
    t0 = time.time()
    stand = os.path.abspath(stand or BS.neuester_stand(ziel, BS.WURZEL)); C = codestand(basis)
    if basis_commit: C = dict(head=_git(basis, "rev-parse", basis_commit).stdout.strip(), sauber=True)   # Zweige auf diesen Commit (z. B. letzter Basislauf)
    E0 = _lade(ergebnis_pfad(C["head"], wurzel)) if C["sauber"] else None
    if not (E0 and E0.get("stand") == stand and E0.get("fotos_je_zone") == fotos and os.path.isdir(E0.get("aus") or "-")):
        print(f"SAMMEL: Basislauf {C['head'][:12]}", flush=True)
        if basis_commit:
            wt0 = os.path.join(wurzel, ziel, f"wt_basis_{C['head'][:12]}"); ok0, t0_ = zweig_anlegen(basis, wt0, [], C["head"])
            if not ok0: raise BS.Verweigert(f"Basis-Worktree: {t0_}")
            try: E0 = basis_fn(ziel, stand, wt0, fotos, (), wurzel, ziel_min)
            finally: zweig_entfernen(basis, wt0)
        else: E0 = basis_fn(ziel, stand, basis, fotos, (), wurzel, ziel_min)
    else: print(f"SAMMEL: Basislauf wiederverwendet ({E0['aus']})", flush=True)
    Z0 = _zonen(E0); sd = os.path.join(wurzel, ziel, f"sammel_{time.strftime('%Y%m%d_%H%M%S')}"); os.makedirs(sd, exist_ok=True); R = []
    import threading, concurrent.futures as CF
    sperre_ = threading.Lock()

    def abschluss(name, refs, txt, wt, st_ja, st_nein, t1, E1):
        V = zonen_vergleich(Z0, _zonen(E1)) if E1.get("aus") else {}
        raus, g = zweig_urteil(E0, E1, V)
        ungeprueft = [f"Stufe {n} (Gruppe {gr}) nicht teilbar - Aenderung von der Kurzkette NICHT geprueft" for n, gr in st_nein]
        r = dict(name=name, refs=refs, commit=txt, raus=raus, gruende=g, ungeprueft=ungeprueft, stufen_mit=st_ja, bauweise=f"{(E0.get('bauweise') or {}).get('neu')} -> {(E1.get('bauweise') or {}).get('neu')}",
                 zonen={z: dict(urteil=u, d=d) for z, (u, d) in V.items()}, aus=E1.get("aus"), minuten=round((time.time() - t1) / 60, 1), sekunden=E1.get("sekunden"))
        zweig_entfernen(basis, wt)
        geaendert = ", ".join(f"{z} {u} {d:+.3f}" for z, (u, d) in V.items() if u in ("besser", "schlechter"))
        with sperre_:
            R.append(r)
            print(f"SAMMEL {name}: {'RAUS' if raus else 'BLEIBT (TEILWEISE UNGEPRUEFT)' if ungeprueft else 'BLEIBT'} - BAUWEISE {r['bauweise']}; Zonen: {geaendert or 'alle gleich/kein Urteil'}"
                  + ("".join(f"\n    {x}" for x in g + ungeprueft)), flush=True)

    def messen_und_abschliessen(a_, ctx):
        try: E1 = mess_fn(ctx)
        except Exception as x: E1 = dict(rot=[f"Messung abgestuerzt: {x}"], bauweise={}, aus=None)
        abschluss(*a_, E1)

    band = fliessband and lauf_fn is None; ex = CF.ThreadPoolExecutor(max_workers=1) if band else None; fut = []
    for name, refs in zweige:
        wt = os.path.join(sd, f"wt_{name}"); t1 = time.time()
        if band and len(fut) >= 2: fut[-2].result()        # hoechstens ein Bau + eine Messung gleichzeitig, eine wartet (Platz: je Zweig eine Ueberlagerung)
        ok, txt = zweig_anlegen(basis, wt, refs, C["head"])
        if not ok:
            with sperre_: R.append(dict(name=name, refs=refs, raus=True, gruende=[f"nicht anwendbar: {txt}"]))
            zweig_entfernen(basis, wt); print(f"SAMMEL {name}: RAUS - nicht anwendbar: {txt[:200]}", flush=True); continue
        gf = {os.path.basename(f) for f in _git(wt, "diff", "--name-only", f"{C['head']}..HEAD").stdout.split() if f.startswith("tools/") and f.endswith(".py")}
        try: st_ja, st_nein = zweig_stufen(stand, os.path.join(basis, "tools"), os.path.join(wt, "tools"), gf) if stufen_pruefen else ([], [])
        except Exception as x: st_ja, st_nein = [], [("?", f"Stufenkarte: {x}")]
        if st_ja: print(f"SAMMEL {name}: Zweig aendert teilbare Stufen {st_ja} - laufen mit (Basis lief sie NICHT nach: Vergleich enthaelt deren Drift seit dem Stand)", flush=True)
        a_ = (name, refs, txt, wt, st_ja, st_nein, t1)
        try:
            if band:
                ctx = bau_fn(ziel, stand, wt, fotos, tuple(st_ja), wurzel, ziel_min)
                print(f"SAMMEL {name}: gebaut ({round(time.time() - t1)} s) - Messung im Fliessband, naechster Zweig baut", flush=True)
                fut.append(ex.submit(messen_und_abschliessen, a_, ctx)); continue
            E1 = lauf_fn(ziel, stand, wt, fotos, tuple(st_ja), wurzel, ziel_min)
        except BS.Verweigert as e: E1 = dict(rot=[f"verweigert: {e}"], bauweise={}, aus=None)
        abschluss(*a_, E1)
    for f_ in fut: f_.result()
    if ex: ex.shutdown()
    R.sort(key=lambda r: [n for n, _ in zweige].index(r["name"]))
    S = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), basis=C["head"], stand=stand, fotos_je_zone=fotos, basis_aus=E0.get("aus"), minuten=round((time.time() - t0) / 60, 1),
             fliessband=bool(band_), bleiben=[r["name"] for r in R if not r["raus"]], ungeprueft={r["name"]: r["ungeprueft"] for r in R if r.get("ungeprueft")}, raus=[r["name"] for r in R if r["raus"]], zweige=R)
    json.dump(S, open(sd + ".json", "w"), indent=1, ensure_ascii=False)
    print(f"SAMMEL-ERGEBNIS ({S['minuten']} min): bleiben {S['bleiben']}, raus {S['raus']} -> {sd}.json", flush=True)
    return S


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["lauf", "sperre", "codestand", "sammel", "ableiten", "finder_plan"]); ap.add_argument("repo_pos", nargs="?")
    ap.add_argument("--ziel", default="schwabentor-1122"); ap.add_argument("--stand"); ap.add_argument("--repo", default=ROOT)
    ap.add_argument("--fotos", type=int, default=3); ap.add_argument("--stufen", default=""); ap.add_argument("--wurzel", default=WURZEL)
    ap.add_argument("--ziel_min", type=float, default=10.0)
    ap.add_argument("--tools", help="ableiten: Code-Ordner (Standard <repo>/tools)")
    ap.add_argument("--nacheinander", action="store_true", help="sammel: ohne Fliessband (Bau und Messung je Zweig nacheinander, Vergleichsmessung)")
    ap.add_argument("--basis_commit", help="sammel: Zweige auf diesen Commit legen; dessen Kurzketten-Ergebnis (gleicher Stand/Fotos) ist der Basislauf")
    ap.add_argument("--zweig", action="append", default=[], help="sammel: name=ref[+ref...], ref = Commit oder Commit@pfad|pfad")
    a = ap.parse_args(argv); repo = os.path.abspath(a.repo_pos or a.repo)
    if a.modus == "codestand": print(json.dumps(codestand(repo))); return 0
    if a.modus == "finder_plan":       # Trockenlauf der Finder-Stufe auf einem fertigen Kurzlauf (kein Rechnen, keine GPU)
        d = os.path.abspath(a.repo_pos or "."); E_ = _lade(os.path.join(d, "kurzkette_ergebnis.json")) or {}; z_ = E_.get("ziel") or a.ziel
        ctx = dict(ziel=z_, aus=d, repo=os.path.abspath(a.repo), R=os.path.join(d, "repo"), stl=os.path.join(d, "repo", "modelle", "stl", f"{z_}_1-87.stl"),
                   P=dict(daten=os.path.join(d, "daten")), env=dict(os.environ))
        _, I = finder_liste(ctx, trocken=True); print(I["zeile"], flush=True); return 0
    if a.modus == "sperre":
        rc, t = sperre(repo, a.wurzel); print(t, flush=True); return rc
    if a.modus == "ableiten":          # Trockenlauf: nur die Stufenliste (kein Lauf, keine GPU)
        try:
            A = stufen_ableiten(os.path.abspath(a.stand or BS.neuester_stand(a.ziel, BS.WURZEL)), os.path.abspath(a.tools or os.path.join(repo, "tools")),
                                [s for s in a.stufen.split(",") if s])
        except BS.Verweigert as e: print(f"KURZKETTE VERWEIGERT: {e}", flush=True); return RC_VERWEIGERT
        ableitung_melden(A); print("KURZKETTE STUFEN: " + ",".join(A["laufen"]), flush=True); return 0
    if a.modus == "sammel":
        zw = [(z.split("=", 1)[0], z.split("=", 1)[1].split("+")) for z in a.zweig if "=" in z]
        if not zw: print("sammel braucht --zweig name=ref[+ref]"); return 2
        try: S = sammel(a.ziel, zw, a.stand, repo, a.fotos, a.wurzel, a.ziel_min, basis_commit=a.basis_commit, fliessband=not a.nacheinander)
        except BS.Verweigert as e: print(f"KURZKETTE VERWEIGERT: {e}", flush=True); return RC_VERWEIGERT
        return 0
    try: E = lauf(a.ziel, a.stand, repo, a.fotos, [s for s in a.stufen.split(",") if s], a.wurzel, a.ziel_min)
    except BS.Verweigert as e: print(f"KURZKETTE VERWEIGERT: {e}", flush=True); return RC_VERWEIGERT
    if E.get("abbruch") == "stl_unveraendert": return RC_STL_UNVERAENDERT
    return 0 if E["gruen"] else RC_ROT


if __name__ == "__main__":
    sys.exit(main())
