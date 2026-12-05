#!/usr/bin/env python3
"""auto_schleife.py - die Agenten-Schleife OHNE Hauptsitzung (04.12.2026, Nutzer ~18:55: "nicht du sollst es starten, sondern die Kette soll
also automatisch starten" + Wahl "Merge nur bei allen Toren gruen (Empfohlen)").
Verwandt/Vorlaeufer: Skill kette-schleife (0_DURCHBRUCH_AGENTEN_SCHLEIFE.md, von Hand), .claude/workflows/nach-dem-lauf.js (Plan M3, Pruefen je Klasse),
tools/kurzkette.py (Merge-Tor Kurzkette), tools/ketten_probelauf.sh, tools/job_start.sh. Versucht 11.11. (✗): Kreis-Agenten unter `claude -p` warteten im
Hintergrund -> Zug endete leer. Daher hier: jeder Modell-Schritt ist EIN `claude -p` im Vordergrund mit Zeitdeckel; Warten macht dieses Programm selbst.

ABLAUF je Kettenlauf (Zustandsmaschine, Protokoll <AUS>/<datum>/protokoll.md, Morgenbericht <AUS>/bericht_<datum>.md):
  1 warten     bis JOB_ENDE im Kettenlog (Vordergrund, Deckel).
  2 pruefen    claude -p: Skill lauf-auswerten (maschinell, ohne Rueckfrage) + gespeicherter Workflow nach-dem-lauf -> vorschlaege_nach_dem_lauf.json.
  2b bilanz    (05.12.2026, Methode CLAUDE.md: "Der Abweichungsfinder ist der Motor der Schleife") tools/abweichung_bilanz.py schreibt die
               Konvergenz-Messgroesse (Summe Schwere der Flecken aus audit/abweichungen.json) fort, gleicht jeden Fleck gegen den Vorlauf ab
               (neu/verschwunden/gleich) und buendelt die Flecken zu ARBEITSPAKETEN (Lage, Art, Fotos, Element oder 'ohne Bauteil').
  3 waehlen    ERSTE Quelle: Arbeitspakete des Abweichungsfinders (nach Schwere, ohne erschoepfte = 2 Laeufe mit Agent und noch da);
               NACHRANGIG (nur freie Plaetze): Klassen mit Skeptiker haelt=True und vorschlag echter_mangel_bauen | widerlegt_tor_reparieren.
               Zusammen hoechstens MAX_AGENTEN (2).
  4 agenten    je Klasse git-Worktree NUR unter WT_WURZEL (Datenplatte; Root-Platz!), claude -p im Worktree, Auftrag mit Quelle = rote Klasse
               (maschinell), BAUWEISE vorher, OBERSTE REGEL, Skill-Namen. Parallel, mit Zeitdeckel.
  5 merge_tor  je Zweig in eigener Integrations-Arbeitskopie: main + Zweig mergen, Schnelltest (nur vorbestehende Zeile 'Befund-Status' erlaubt),
               Kurzkette GRUEN und Bauweise nicht schlechter. Nur dann Merge nach main + push. Sonst Zweig bleibt liegen (Bericht).
               Konvergenz (Schwere der Abweichungsflecken) darf nicht schlechter werden: die Kurzkette laeuft nur bis 'bauplan' (kein Finder) ->
               Urteil im NAECHSTEN vollen Lauf (Stufe 2b), schlechter = Fehlerzeile im Bericht mit den gemergten Zweigen der Vorrunde.
               Danach (05.12.) beide eigenen Worktrees sauber entfernen (AUFRAEUMEN), abgelehnte Zweige mit Grund in .claude/zweige_entschieden.json.
               Kurzkette VERWEIGERT 'nicht geschlossen' -> einmal bauteil_schleife.py einfrieren + Wiederholung (kurzkette_job).
  6 naechster  Kurzkette auf main, dann naechster voller Kettenlauf (gleicher Startbefehl) -> zurueck zu 1, UNBEGRENZT (Nutzer 04.12.: "Warum maximal 3? Noe.") bis STOP-Datei oder Sperre.
NIE: Duldung setzen (braucht Nutzerzitat), verdeckte Abnahmeliste lesen/weitergeben, Worktree unter /home, --force, pkill, Settings/Hooks aendern.
Rechte fuer claude -p nur per Kommandozeile (--permission-mode acceptEdits --allowedTools ...); Hooks des Projekts gelten weiter.

Aufruf:  auto_schleife.py lauf --log <kettenlog> [--objekt schwabentor-1122] [--max_laeufe 0=unbegrenzt] [--trocken]
         auto_schleife.py stop          (legt STOP-Datei an; die Schleife endet nach dem laufenden Schritt)
         als Job: JOB_RAM_MB=1500 bash tools/job_start.sh auto-schleife-<x> <log> python3 -I tools/auto_schleife.py lauf --log <kettenlog>
Test: tools/test_auto_schleife.py (claude/Kurzkette/Schnelltest als Attrappen). Python: Standardbibliothek."""
import os, re, sys, json, time, shutil, argparse, subprocess

T = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(T)
sys.path.insert(0, T)
import abweichung_bilanz as AB
import merge_blocker as MB          # 05.12.2026 Merge-Blocker: Merge ohne Abbruch an erzeugten Indexen/Logbuechern
AUS = os.environ.get("AUTO_SCHLEIFE_AUS", "/media/oem/scan/rc-park_daten/auto_schleife")
WT_WURZEL = os.environ.get("AUTO_SCHLEIFE_WT", "/media/oem/rcdaten/rc-park_wt")
JOBLOGS = "/media/oem/scan/rc-park_daten/job_logs"
VERDECKT = "/media/oem/scan/rc-park_daten/verdeckte_abnahme"
MAX_AGENTEN = 2                     # Nutzerregel: max 2 Agenten + 1 Kette (Memory immer-maximal-parallel)
BAU_VORSCHLAEGE = ("echter_mangel_bauen", "widerlegt_tor_reparieren")
ERLAUBT_ROT = ("Befund-Status",)    # vorbestehende Schnelltest-Zeile (offene Befunde ohne Entscheidung), kein Code-Fehler
DECKEL = dict(warten=4 * 3600, pruefen=3600, agent=3 * 3600, schnelltest=2400, kurzkette=1800, einfrieren=3600)
REGEL = ("OBERSTE REGEL: GESTALT NUR AUS FOTOKANTEN - Masse/Konturen/Dach/Kaesten/Baender kommen aus Fotokanten (Sweep, Wandbild); dichte Wolke/LoD2/DOM1 "
         "NUR Lage-Veto, Hoehe, Gegenprobe - nie Quelle der Gestalt, auch nicht als Rueckfall.")
CLAUDE = os.environ.get("AUTO_CLAUDE", "claude")          # Test: Attrappe
WERKZEUGE = "Bash Read Edit Write Glob Grep Skill Workflow Agent"
# 05.12.2026 Auto-Schleife 1205b stand 08:40 still: Schnelltest rot "Worktrees: 43 vorhanden, 13 gemergt+sauber (aufraeumbar)" - die Schleife legte je Zweig
# auto_<lauf>_<i> + auto-int-* an und raeumte (abgelehnt) nie bzw. (gemergt) nur den Integrations-Worktree. Jetzt nach JEDEM merge_versuch beide eigenen
# Worktrees entfernen: `git worktree remove` OHNE --force, nur wenn `git status --porcelain` leer, nur unter WT_WURZEL; Zweige bleiben.
AUFRAEUMEN = True    # Nutzer 05.12.2026 ~09:35 auf "Darf ich die gemergten, sauberen Agenten-Worktrees entfernen, ohne --force, und darf die Schleife das kuenftig selbst tun?": "Ja"
ZWEIGE_ENTSCHIEDEN = os.path.join(R0, ".claude", "zweige_entschieden.json")
START_ENV = ("RCPARK_STUFEN_CACHE=1", "RCPARK_STUFEN_PARALLEL=1", "RCPARK_BAU_CACHE=1", "MIT_FOTO_SUCHE=1", "MIT_FOTO_SUCHE_UEBERNAHME=1")


def stop_pfad(): return os.path.join(AUS, "STOP")
def gestoppt(): return os.path.exists(stop_pfad())


class Prot:
    def __init__(self, tag):
        self.d = os.path.join(AUS, tag); os.makedirs(self.d, exist_ok=True); self.p = os.path.join(self.d, "protokoll.md")
    def __call__(self, z):
        z = f"- {time.strftime('%H:%M:%S')} {z}"; print(z, flush=True)
        with open(self.p, "a") as f: f.write(z + "\n")


def wt_pfad(name):
    """Worktree-Pfad NUR auf der Datenplatte (04.12.: zweimal PLATZ ZU KNAPP durch Agenten-Worktrees unter /home)."""
    p = os.path.realpath(os.path.join(WT_WURZEL, re.sub(r"[^A-Za-z0-9_.-]", "_", name)))
    if p.startswith("/home") or not p.startswith(os.path.realpath(WT_WURZEL)): raise ValueError(f"Worktree-Pfad {p} nicht unter {WT_WURZEL}")
    return p


def laufname(log):
    """kette-<obj>-<lauf>.log -> <lauf> (letztes Stueck nach '-'), z. B. kette-schwabentor-1204g.log -> 1204g."""
    return os.path.basename(log).rsplit(".log", 1)[0].rsplit("-", 1)[-1]


def job_ende(log):
    """-> rc (int) wenn JOB_ENDE im Log steht, sonst None."""
    try: m = re.findall(r"JOB_ENDE rc=(\d+)", open(log, errors="replace").read())
    except OSError: return None
    return int(m[-1]) if m else None


def warten(log, deckel=DECKEL["warten"], schritt=30):
    t0 = time.time()
    while time.time() - t0 < deckel:
        rc = job_ende(log)
        if rc is not None: return rc
        if gestoppt(): return None
        time.sleep(schritt)
    return None


def klassen_waehlen(vorschlaege, max_n=MAX_AGENTEN):
    """Nur bestaetigte Klassen (Skeptiker haelt) mit Bau-/Tor-Vorschlag; duldung/unklar/strittig nie automatisch."""
    gut = []
    for v in vorschlaege:
        p = v.get("pruefung") or {}; s = v.get("skeptiker") or {}
        vs = p.get("vorschlag") or v.get("vorschlag"); haelt = s.get("haelt", v.get("haelt"))
        if haelt is True and vs in BAU_VORSCHLAEGE: gut.append(v)
    return gut[:max_n], gut[max_n:]


def arbeit_waehlen(pakete, vorschlaege, max_n=MAX_AGENTEN):
    """Methode 05.12.: Flecken-Pakete des Abweichungsfinders ZUERST (aktive, nach Schwere), Tor-Klassen nur auf freien Plaetzen.
    -> (wahl, rest) mit Eintraegen dict(quelle='fleck', paket=...) | dict(quelle='klasse', v=...)."""
    A = [dict(quelle="fleck", paket=p) for p in pakete if not p.get("erschoepft")]
    w, r = klassen_waehlen(vorschlaege, max_n=10 ** 6)
    alle = A + [dict(quelle="klasse", v=v) for v in w]
    return alle[:max_n], alle[max_n:]


def auftrag_fleck(p, objekt, lauf, bauweise_vorher, wt, zweig, bilder=(), konvergenz=""):
    """Agentenauftrag je Arbeitspaket des Abweichungsfinders (Quelle maschinell). Nie die verdeckte Abnahmeliste."""
    fl = p["flecken"]; el = p.get("element") or ("KEIN Bauteil in elemente.json = FEHLENDE GEOMETRIE (gueltige Arbeit: Geometrie aus Fotokanten neu bauen)"
                                                 if p["familie"] == "fehlt" else "kein Bauteil zugeordnet")
    return "\n".join([
        f"Quelle: abweichungsfinder Fleck {p['leit_spur']} (Paket {p['id']}, Lauf {lauf}, audit/abweichungen.json) - maschinell",
        f"BAUWEISE vorher: {bauweise_vorher}",
        f"KONVERGENZ vorher: {konvergenz}",
        "", REGEL, "Bauen NUR aus Fotokanten (Kanten-Sweep mit SfM-Kameras, Wandbild); Wolke/LoD2/DOM1 nur Veto/Hoehe/Gegenprobe.", "",
        f"RC-Park, Objekt {objekt}. Du arbeitest NUR im git-Worktree {wt} (Zweig {zweig}); keinen weiteren Worktree anlegen, im Hauptordner nichts aendern.",
        "Skills laden: `bugfix`, `bauteil-runde` (Bau) bzw. `tore-pruefen` (falls der Fleck ein Messfehler des Finders ist), `tools-pruefen`; je Zeile 'Skill geladen: <name>' im Bericht.",
        f"ABWEICHUNG (Foto gegen Modell, ganze Kamera, ohne Zonen): Art {'/'.join(p['arten'])}, Seite {p['seite']}, Mitte x {p['mitte'][0]:.2f} y {p['mitte'][1]:.2f} "
        f"z {p['mitte'][2]:.2f} m, Kasten {p['kasten']}, Schwere {p['schwere']:.2f}, seit {p['laeufe_gesehen']} Lauf/Laeufen, Element: {el}.",
        "Flecken im Paket: " + "; ".join(f"#{f['id']} {f['art']} z {f['mitte'][2]:.1f} S {f['schwere']} Quote {f.get('quote')} Abw {f.get('abweichung_m')} m" for f in fl[:8]),
        f"Fotos ({p['n_fotos']}, haeufigste zuerst): " + ", ".join(p["fotos"][:15]),
        "Detailbilder (Foto | Modell | Differenz): " + (", ".join(bilder) if bilder else "keine (nur Befunde mit Rang <= --bilder haben ein Bild)"),
        "Ziel: Ursache als KLASSE in der Kette finden (welche Kettenstufe/welcher generische Baustein erzeugt die Abweichung oder laesst die Geometrie aus) und "
        "generisch beheben (tools/bauteile.py bzw. Kettenstufe) - KEIN Spezialtor und keine Sonderregel je Bauteil/Objekt, keine Objektwerte im Code. "
        "Zeigen die Fotos, dass der Fleck kein Formfehler ist (Schatten, Wandgemaelde, Stoerer, Kamera), dann den Detektor des Finders generisch fixen.",
        "Vor dem ersten Ansatz: python3 -I tools/wissen_suchen.py \"<Fleck in eigenen Worten>\" und die Versucht-Zeilen lesen.",
        "Test zuerst rot (Attrappe der Abweichung), dann generischer Fix, gruen. Nur betroffene Einzeltests (kein voller Schnelltest, keine Kette/Kurzkette - das macht "
        "das Merge-Tor; die Konvergenz prueft der naechste volle Lauf). Commit auf deinem Zweig + push; NICHT nach main mergen. "
        "tools/befunde_status.json nur mit befund_status.py neu, nie 'geduldet'. Keine Hooks/Settings, nie pkill, keine Dateien > 1 MB ohne LFS.",
        "Bericht (letzte Ausgabe): Fehlerliste zuerst, Ursache als Klasse, Test rot->gruen woertlich, Zweig + Commits, erwartete Wirkung auf den Fleck, 'BAUWEISE nachher: ...'."])


def auftrag(klasse, v, objekt, lauf, bauweise_vorher, wt, zweig):
    p = v.get("pruefung") or {}
    return "\n".join([
        f"Quelle: rote Klasse \"{klasse}\" aus rot_inventar Lauf {lauf} (Workflow nach-dem-lauf, Skeptiker haelt) - maschinell",
        f"BAUWEISE vorher: {bauweise_vorher}",
        "", REGEL, "",
        f"RC-Park, Objekt {objekt}. Du arbeitest NUR im git-Worktree {wt} (Zweig {zweig}); keinen weiteren Worktree anlegen, im Hauptordner nichts aendern.",
        "Skills laden: `bugfix`, `bauteil-runde` (bei Bau) bzw. `tore-pruefen` (bei Tor), `tools-pruefen`; je Zeile 'Skill geladen: <name>' im Bericht.",
        f"Vorschlag der Pruefung: {p.get('vorschlag')}. Begruendung: {str(p.get('begruendung', ''))[:1500]}",
        f"Naechster Schritt laut Pruefung: {str(p.get('naechster_schritt') or v.get('naechster_schritt') or '')[:2500]}",
        "Vor dem ersten Ansatz: python3 -I tools/wissen_suchen.py \"<Befund in eigenen Worten>\" und die Versucht-Zeilen lesen.",
        "Test zuerst rot, dann generischer Fix (keine Objektwerte), gruen. Nur betroffene Einzeltests (kein voller Schnelltest, keine Kette/Kurzkette - das macht "
        "das Merge-Tor). Commit auf deinem Zweig + push; NICHT nach main mergen. tools/befunde_status.json nur mit befund_status.py neu, nie 'geduldet'. "
        "Keine Hooks/Settings, nie pkill, keine Dateien > 1 MB ohne LFS.",
        "Bericht (letzte Ausgabe): Fehlerliste zuerst, Ursache als Klasse, Test rot->gruen woertlich, Zweig + Commits, 'BAUWEISE nachher: ...'."])


def claude(prompt, cwd, deckel, log_pfad, modell="opus"):
    """Ein Modell-Schritt im VORDERGRUND (11.11.-Lehre). -> rc (None = Zeitdeckel)."""
    if VERDECKT in prompt: raise ValueError("verdeckte Abnahmeliste darf nie in einen Auftrag")
    cmd = [CLAUDE, "-p", prompt, "--model", modell, "--permission-mode", "acceptEdits", "--allowedTools", WERKZEUGE]
    # 04.12.2026 Lauf 1204i: claude -p beendete den Workflow nach-dem-lauf nach 10 min ("Background tasks still running 10m after the last turn ...
    # stopping them") -> keine Vorschlagsdatei -> Nacht-Schleife stand. Ceiling 0 = auf Hintergrundaufgaben warten; Zeitdeckel bleibt `deckel`.
    env = dict(os.environ, CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="0")
    with open(log_pfad, "a") as L:
        try: return subprocess.run(cmd, cwd=cwd, stdout=L, stderr=subprocess.STDOUT, timeout=deckel, env=env).returncode
        except subprocess.TimeoutExpired: L.write("\nZEITDECKEL\n"); return None


def schnelltest_urteil(text):
    """-> (ok, rote Zeilen ausser den erlaubten vorbestehenden)."""
    rot = [z.strip() for z in text.splitlines() if re.match(r"^\s*FEHLER\b", z)]
    fremd = [z for z in rot if not any(e in z for e in ERLAUBT_ROT)]
    return (not fremd and "SCHNELLTEST:" in text), fremd


def kurzkette_urteil(text):
    """-> (ok, grund): KURZKETTE GRUEN und Bauweise nachher >= vorher (Zaehler x, Anteil x/N)."""
    m = re.search(r"KURZKETTE (GRUEN|ROT|VERWEIGERT)[^\n]*", text)
    if not m: return False, "keine KURZKETTE-Zeile"
    if m.group(1) != "GRUEN": return False, m.group(0)[:200]
    b = re.search(r"Bauweise (\d+)/(\d+) -> (\d+)/(\d+)", m.group(0))
    if b:
        x0, n0, x1, n1 = map(int, b.groups())
        if x1 < x0 or x1 / max(n1, 1) < x0 / max(n0, 1) - 1e-9: return False, f"BAUWEISE schlechter {x0}/{n0} -> {x1}/{n1}"
    return True, m.group(0)[:200]


def merge_tor(schnell, kurz, konv=None):
    """Nutzerentscheidung 04.12.: Merge nach main nur, wenn ALLE gruen. konv = (ok|None, text) der Konvergenz-Messgroesse, falls im Tor
    verfuegbar (None = nicht gemessen -> Urteil im naechsten vollen Lauf). ok kommt aus abweichung_bilanz.konvergenz_urteil: False NUR bei
    'schlechter' ausserhalb des Rauschbands (tools/abweichung_rauschen.json, 05.12.; vorher Toleranz 0). -> (ok, gruende)."""
    g = []
    if konv and konv[0] is False: g.append("Konvergenz: " + konv[1])
    ok_s, fremd = schnell
    if not ok_s: g.append("Schnelltest rot: " + "; ".join(fremd[:3]) if fremd else "Schnelltest ohne Ergebnis")
    ok_k, gk = kurz
    if not ok_k: g.append("Kurzkette: " + gk)
    return (not g), g


def sh(cmd, cwd=None, deckel=600, env=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=deckel, env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def job(name, cmd, ram, gpu=0, cwd=R0, deckel=3600):
    """Rechnung als systemd-Job (Skill langer-job), Vordergrund-Warten auf JOB_ENDE. -> (rc, logtext)."""
    log = os.path.join(JOBLOGS, f"{name}.log")
    env = dict(os.environ, JOB_RAM_MB=str(ram), JOB_GPU_MB=str(gpu))
    rc, out = sh(["bash", os.path.join(R0, "tools", "job_start.sh"), name, log] + cmd, cwd=cwd, env=env)
    if "gestartet" not in out: return rc or 9, out
    rc = warten(log, deckel=deckel, schritt=15)
    return (rc if rc is not None else 124), open(log, errors="replace").read()


def bauweise(objekt, repo=R0):
    try:
        b = json.load(open(os.path.join(repo, "modelle", objekt, "audit", "bauweise_bilanz.json")))
        return f"{b['x']}/{b['N']}"
    except Exception: return "unbekannt (bauweise_bilanz.json nicht lesbar)"


def konvergenz_schritt(objekt, lauf, P, abw_json=None):
    """Stufe 2b: Bilanz fortschreiben -> (pakete, eintrag). Nie still: fehlende/alte Datei steht im Protokoll, dann nur Tor-Klassen."""
    try: K = AB.fortschreiben(objekt, lauf, abw_json)
    except Exception as e: P(f"KONVERGENZ: abweichung_bilanz abgestuerzt ({type(e).__name__}: {str(e)[:200]}) - nur Tor-Klassen"); return [], dict(fehler=str(e)[:200])
    if K.get("fehler"): P(f"KONVERGENZ: {K['fehler']} - nur Tor-Klassen"); return [], K
    b, ab = K["bilanz"], K["abgleich"]
    P(f"KONVERGENZ {lauf}: Schwere {b['summe_schwere']}, Flecken {b['n_flecken']} | gegen {K['vorlauf']}: gleich {ab['gleich']}, neu {ab['neu']}, "
      f"verschwunden {ab['verschwunden']} | {K['konvergenz']} | Pakete {K['pakete_n']} ({K['pakete_aktiv']} aktiv)")
    # 05.12. (Methoden-Review Punkt 2): Urteil nur ausserhalb des Rauschbands; fehlende Satzfotos und Messgeraet-/SfM-Wechsel LAUT ins Protokoll
    if K.get("satz_fehlt"): P(f"KONVERGENZ: SATZFOTO FEHLT {len(K['satz_fehlt'])} ({', '.join(K['satz_fehlt'][:6])}) - zaehlt mit Strafe, Ursache klaeren")
    if K.get("urteil_grund") in ("messgeraet", "bruch"): P(f"KONVERGENZ: {K['konvergenz'][:200]}")
    if not K.get("frisch", True): P("KONVERGENZ: abweichungen.json ist dieselbe Datei wie im Vorlauf (Finder lief nicht) - keine Flecken-Arbeit"); return [], K
    return K["pakete"], K


def bilder_sichern(p, vd):
    """Detailbilder des Pakets in den Laufordner kopieren (der Finder ueberschreibt bilder/ beim naechsten Lauf)."""
    aus = []
    for b in p.get("bilder", [])[:4]:
        try:
            z = os.path.join(vd, "flecken", f"{p['id'].replace('#', '_')}_{os.path.basename(b)}"); os.makedirs(os.path.dirname(z), exist_ok=True)
            shutil.copyfile(b, z); aus.append(z)
        except OSError: pass
    return aus


def runde(log, objekt, P, trocken=False, abw_json=None):
    """Ein Kettenlauf -> Bilanz/Arbeitspakete -> Pruefen -> Agenten (Flecken zuerst) -> Merge-Tor. -> dict fuer den Bericht."""
    lauf = laufname(log); E = dict(lauf=lauf, log=log, agenten=[], gemergt=[], liegen=[])
    rc = warten(log)
    if rc is None: P(f"STOP/Zeitdeckel beim Warten auf {log}"); E["ende"] = "warten"; return E
    P(f"Lauf {lauf} JOB_ENDE rc={rc}"); E["rc"] = rc
    vd = os.path.join(AUS, "laeufe", lauf); os.makedirs(vd, exist_ok=True)
    pakete, K = konvergenz_schritt(objekt, lauf, P, abw_json)
    E["konvergenz"] = dict(ok=K.get("konvergenz_ok"), text=K.get("konvergenz") or K.get("fehler"), schwere=(K.get("bilanz") or {}).get("summe_schwere"),
                           erschoepft=[p["id"] for p in pakete if p.get("erschoepft")][:10])
    vj = f"/media/oem/scan/rc-park_daten/rot_inventar/{objekt}/laeufe/{lauf}/vorschlaege_nach_dem_lauf.json"
    pr = (f"Kettenlauf {lauf} ({log}) ist fertig. Fuehre den Skill lauf-auswerten fuer dieses Log maschinell aus (keine Rueckfragen, kein SendUserFile; Bildpfade "
          f"und Fehlerliste in {vd}/auswertung.md schreiben). Danach den gespeicherten Workflow nach-dem-lauf ausfuehren mit args "
          f"{{\"objekt\": \"{objekt}\", \"lauf\": \"{lauf}\", \"max_klassen\": 6, \"heute\": \"{time.strftime('%Y-%m-%d')}\"}}. Warte im Vordergrund auf sein Ende. "
          f"Ergebnisdatei: {vj}. Nichts mergen, nichts dulden, keine Agenten ausser dem Workflow starten.")
    if not trocken: claude(pr, R0, DECKEL["pruefen"], os.path.join(vd, "pruefen.log"))
    if not trocken and not os.path.isfile(vj):   # einmal wiederholen, nur der Workflow (Auswertung liegt schon vor), laut im Protokoll
        P(f"keine Vorschlagsdatei nach 'pruefen' - EINE Wiederholung nur Workflow nach-dem-lauf")
        claude(pr.split("Danach ", 1)[-1].replace("den gespeicherten", "Fuehre den gespeicherten", 1), R0, DECKEL["pruefen"], os.path.join(vd, "pruefen.log"))
    V = json.load(open(vj)).get("vorschlaege", []) if os.path.isfile(vj) else []
    if not os.path.isfile(vj):
        if not pakete: P(f"keine Vorschlagsdatei {vj} und keine Flecken-Pakete - Runde endet"); E["ende"] = "pruefen"; return E
        P(f"keine Vorschlagsdatei {vj} - Arbeit nur aus Flecken-Paketen")
    wahl, rest = arbeit_waehlen(pakete, V)
    P(f"{sum(1 for p in pakete if not p.get('erschoepft'))} Flecken-Pakete + {len(V)} Klassen, gewaehlt: "
      f"{', '.join(w['paket']['id'] if w['quelle'] == 'fleck' else w['v'].get('klasse', '?') for w in wahl) or '-'} (max {MAX_AGENTEN}), {len(rest)} warten")
    bw0 = bauweise(objekt); procs = []
    for i, w in enumerate(wahl):
        zweig = freier_zweig(f"auto-{lauf}-{i}") if not trocken else f"auto-{lauf}-{i}"; wt = wt_pfad(zweig.replace("-", "_"))
        if not trocken:
            rc_w, out = sh(["git", "worktree", "add", "-q", "-b", zweig, wt, "main"], cwd=R0)
            if rc_w: P(f"Worktree {wt} nicht angelegt: {out[:200]}"); continue
        if w["quelle"] == "fleck":
            p = w["paket"]; a = auftrag_fleck(p, objekt, lauf, bw0, wt, zweig, bilder_sichern(p, vd), E["konvergenz"]["text"] or "")
            name = f"fleck {p['id']}"
            if not trocken: AB.versuch_eintragen(objekt, [p["leit_spur"]], lauf)
        else:
            v = w["v"]; a = auftrag(v.get("klasse", "?"), v, objekt, lauf, bw0, wt, zweig); name = v.get("klasse")
        lp = os.path.join(vd, f"agent_{i}.log"); E["agenten"].append(dict(klasse=name, quelle=w["quelle"], zweig=zweig, log=lp, auftrag=a))
        if trocken: continue
        cmd = [CLAUDE, "-p", a, "--model", "opus", "--permission-mode", "acceptEdits", "--allowedTools", WERKZEUGE]
        if VERDECKT in a: raise ValueError("verdeckte Abnahmeliste darf nie in einen Auftrag")
        procs.append((subprocess.Popen(cmd, cwd=wt, stdout=open(lp, "a"), stderr=subprocess.STDOUT), zweig, wt))
    t0 = time.time()
    for pr_, zweig, wt in procs:
        try: pr_.wait(timeout=max(60, DECKEL["agent"] - (time.time() - t0)))
        except subprocess.TimeoutExpired: pr_.terminate(); P(f"Agent {zweig} Zeitdeckel - beendet (Zweig bleibt, nicht gemergt)")
    for a in E["agenten"]:
        if trocken: continue
        ok, gruende = merge_versuch(a["zweig"], lauf, objekt, P)
        (E["gemergt"] if ok else E["liegen"]).append(dict(zweig=a["zweig"], klasse=a["klasse"], gruende=gruende))
    return E


def freier_zweig(basis):
    """05.12. Lauf 1205a: Neustart auf gleichem Lauf -> 'Branch auto-1204j-0 existiert bereits', 0 Agenten. Zweig + Worktree-Pfad nie wiederverwenden."""
    for s in [""] + [f"-r{k}" for k in range(2, 100)]:
        z = basis + s
        if sh(["git", "rev-parse", "--verify", "-q", "refs/heads/" + z], cwd=R0)[0] and not any(os.path.exists(wt_pfad(x)) for x in (z, z.replace("-", "_"))): return z
    raise ValueError(f"kein freier Zweigname fuer {basis}")


def worktree_entfernen(wt, P, repo=None):
    """Eigenen Worktree der Schleife SAUBER entfernen (05.12.2026): nur unter WT_WURZEL (nie /home), nur wenn `git status --porcelain` leer, `git worktree remove`
    OHNE --force (gesperrte/unsaubere bleiben, Logzeile). Der Zweig bleibt. AUFRAEUMEN=False -> nur Logzeile 'wuerde entfernen'. -> 'entfernt'|'wuerde'|Grund."""
    repo = repo or R0
    wt = os.path.realpath(wt)
    if wt.startswith("/home") or os.path.dirname(wt) != os.path.realpath(WT_WURZEL): P(f"Worktree nicht entfernt (nicht direkt unter {WT_WURZEL}): {wt}"); return "nicht unter WT_WURZEL"
    if not os.path.isdir(wt): return "fehlt"
    rc, st = sh(["git", "-C", wt, "status", "--porcelain"])
    if rc or st.strip(): P(f"Worktree bleibt (nicht sauber, {len(st.splitlines())} Zeilen): {wt}"); return "unsauber"
    if not AUFRAEUMEN: P(f"wuerde entfernen: {wt}"); return "wuerde"
    rc, out = sh(["git", "worktree", "remove", wt], cwd=repo)          # sauber, ohne --force
    if rc: P(f"Worktree bleibt (git worktree remove: {out.strip()[:160]}): {wt}"); return "fehler"
    P(f"Worktree entfernt (sauber, Zweig bleibt): {wt}"); return "entfernt"


def zweig_entschieden(zweig, grund, P, repo=None):
    """Abgelehnten Zweig mit Grund in .claude/zweige_entschieden.json (zweige_inventur zaehlt ihn dann nicht als vergessen); Commit NUR dieser Datei."""
    repo = repo or R0; pf = ZWEIGE_ENTSCHIEDEN
    try: d = json.load(open(pf))
    except (OSError, ValueError): d = {}
    d[zweig] = f"abgelehnt (Auto-Schleife {time.strftime('%d.%m.%Y %H:%M')}): {grund}"[:400]
    json.dump(d, open(pf, "w"), indent=1, ensure_ascii=False); open(pf, "a").write("\n")
    rc, out = sh(["git", "commit", "-q", "-m", f"zweige_entschieden: {zweig} abgelehnt (Auto-Schleife)", "--", os.path.relpath(pf, repo)], cwd=repo)
    if rc: P(f"zweige_entschieden: Commit fehlgeschlagen ({out.strip()[:160]})")


def merge_versuch(zweig, lauf, objekt, P):
    """Merge-Tor + Aufraeumen (05.12.2026): danach beide eigenen Worktrees (Agent, Integration) sauber entfernen, gemergt ODER abgelehnt; abgelehnte
    Zweige mit Grund in .claude/zweige_entschieden.json. Danach tools/worktrees_aufraeumen.sh (aeltere gemergte, saubere Worktrees, ohne --force)."""
    iz = freier_zweig(f"auto-int-{zweig}"); iw = wt_pfad(iz)
    try: ok, g = _merge_versuch(zweig, lauf, objekt, P, iz, iw)
    except Exception as e: ok, g = False, [f"Merge-Versuch abgestuerzt: {type(e).__name__}: {str(e)[:160]}"]
    aufraeumen_nach_merge(zweig, ok, g, [wt_pfad(zweig.replace("-", "_")), iw], P)
    return ok, g


def aufraeumen_nach_merge(zweig, ok, gruende, wts, P, repo=None):
    if not ok: zweig_entschieden(zweig, "; ".join(gruende) or "Merge-Tor rot", P, repo)
    for w in wts: worktree_entfernen(w, P, repo)
    wa = os.path.join(repo or R0, "tools", "worktrees_aufraeumen.sh")
    if AUFRAEUMEN and os.path.isfile(wa):
        rc, out = sh(["bash", wa], cwd=repo or R0)
        for z in out.splitlines()[:20]: P(z)


def _merge_versuch(zweig, lauf, objekt, P, iz, iw):
    """Merge-Tor in eigener Integrations-Arbeitskopie (Datenplatte); nur bei allen Toren gruen nach main."""
    rc, out = sh(["git", "worktree", "add", "-q", "-b", iz, iw, "main"], cwd=R0)
    if rc: return False, [f"Integrations-Worktree: {out[:200]}"]
    ok_m, out = MB.mergen(iw, zweig, neu_erzeugen=False, log=P)       # 05.12.: erzeugte Indexe = eigene Seite, Logbuecher union (tools/merge_blocker.py)
    if not ok_m: return False, [f"Merge-Konflikt: {out[:200]}"]
    rc_s, ts = job(f"auto-schnelltest-{zweig}", ["bash", "tools/schnelltest.sh"], 2000, cwd=iw, deckel=DECKEL["schnelltest"])
    rc_k, tk = kurzkette_job(f"auto-kurzkette-{zweig}", iw, objekt, P, cwd=iw)
    ok, g = merge_tor(schnelltest_urteil(ts), kurzkette_urteil(tk), konv=None)   # Kurzkette endet bei 'bauplan' ohne Finder -> Konvergenz im naechsten vollen Lauf
    if not ok: P(f"Zweig {zweig} NICHT gemergt: {'; '.join(g)}"); return False, g
    if sh(["git", "status", "--porcelain", "tools"], cwd=R0)[1].strip(): return False, ["main hat uncommittete tools-Aenderungen - Merge verschoben"]
    # 05.12.2026 (Fall auto-1204j-1: KURZKETTE GRUEN, Merge brach an lokalem modelle/INDEX.md + inhalt/LOGBUCH ab): lokale Aenderungen an erzeugten
    # Dateien verwerfen (Logzeile), an anderen Dateien des Merges = nicht mergen mit Liste; danach baum_erzeugen + Commit nur der Indexpfade
    ok_m, out = MB.mergen(R0, iz, log=P)
    if not ok_m: return False, [f"Merge nach main: {out[:200]}"]
    sh(["git", "push", "-q", "origin", "main"], cwd=R0, deckel=300)
    P(f"Zweig {zweig} nach main gemergt + gepusht (Schnelltest ok, {kurzkette_urteil(tk)[1][:120]})")
    return True, []          # Worktrees entfernt merge_versuch -> aufraeumen_nach_merge (sauber, ohne --force)


def stand_offen(text):
    """Kurzkette VERWEIGERT, weil der eingefrorene Stand nicht (mehr) geschlossen ist (KET83: Folgelauf hat Laufausgaben ueberschrieben)."""
    return bool(re.search(r"KURZKETTE VERWEIGERT[^\n]*nicht geschlossen", text, re.I))


def kurzkette_job(name, repo, objekt, P, cwd=R0):
    """Kurzkette als Job; VERWEIGERT wegen offenem Stand -> EINMAL selbst neu einfrieren (bauteil_schleife.py einfrieren, Stand des letzten vollen Laufs)
    und erneut versuchen, statt 'wartet auf Nutzer' (05.12.2026, Schleife 1205b stand 08:40). -> (rc, text)."""
    cmd = ["python3", "-I", "tools/kurzkette.py", "lauf", "--repo", repo, "--ziel", objekt]
    rc, tk = job(name, cmd, 6000, 2500, cwd=cwd, deckel=DECKEL["kurzkette"])
    if not stand_offen(tk): return rc, tk
    P(f"Kurzkette {name}: Stand offen - einmal neu einfrieren ({objekt}) und wiederholen")
    rc_e, te = job(f"{name}-einfrieren", ["nice", "-n", "15", "ionice", "-c3", os.path.join(R0, "tools", "py"), os.path.join(R0, "tools", "bauteil_schleife.py"),
                                          "einfrieren", objekt], 3000, cwd=R0, deckel=DECKEL["einfrieren"])
    z = [l for l in te.splitlines() if "EINGEFROREN" in l or "schon eingefroren" in l or "Verweigert" in l or "VERWEIGERT" in l]
    P(f"neu einfrieren rc {rc_e}: {(z[-1] if z else te.strip()[-200:])[:240]}")
    return job(f"{name}-n", cmd, 6000, 2500, cwd=cwd, deckel=DECKEL["kurzkette"])


def naechster_lauf(objekt, n, P):
    """Kurzkette auf main (Pflicht), dann voller Lauf. -> Logpfad oder None. Duldungen werden NIE gesetzt: sperrt etwas, wartet die Schleife auf den Nutzer."""
    rc, tk = kurzkette_job(f"auto-kurzkette-main-{n}", R0, objekt, P)
    ok, g = kurzkette_urteil(tk)
    if not ok: P(f"naechster Lauf wartet auf Nutzer: Kurzkette main {g}"); return None
    name = f"kette-{objekt.split('-')[0]}-auto{time.strftime('%m%d%H%M')}"; log = os.path.join(JOBLOGS, f"{name}.log")
    py = "/media/oem/scan/venv-seg/bin/python"; gk = "tools/gesamtkette.py"   # eigene Befehlszeile enthaelt das Wort nicht (Falle kette_laeuft/pgrep)
    env = dict(os.environ, JOB_RAM_MB="11000", JOB_GPU_MB="6500")
    rc, out = sh(["bash", "tools/job_start.sh", name, log, "env", *START_ENV, py, "-I", gk, "schwab_auto", "--ziel", objekt, "--ab", "dach", "--bis", "vergleich"],
                 cwd=R0, env=env)
    if "gestartet" not in out: P(f"naechster Lauf nicht gestartet (wartet auf Nutzer): {out.strip()[-300:]}"); return None
    P(f"naechster Lauf gestartet: {name}"); return log


def bericht(tag, runden, objekt="schwabentor-1122"):
    p = os.path.join(AUS, f"bericht_{tag}.md"); z = [f"# Auto-Schleife {tag}", "", "## Fehlerliste zuerst"]
    for k, E in enumerate(runden):
        kv = E.get("konvergenz") or {}
        if kv.get("ok") is False:
            vor = [g["zweig"] for g in (runden[k - 1].get("gemergt", []) if k else [])]
            z.append(f"- Lauf {E['lauf']}: {kv.get('text')} - gemergt in der Vorrunde: {', '.join(vor) or 'nichts (Ursache ausserhalb der Schleife)'}")
        if kv.get("ok") is None and kv.get("text"): z.append(f"- Lauf {E['lauf']}: Konvergenz ohne Urteil: {kv['text']}")
        if kv.get("erschoepft"): z.append(f"- Lauf {E['lauf']}: Flecken-Pakete erschoepft (2 Laeufe mit Agent, Fleck bleibt -> Methode wechseln/Nutzer): {', '.join(kv['erschoepft'])}")
        for l in E.get("liegen", []): z.append(f"- Lauf {E['lauf']}: Zweig {l['zweig']} ({l['klasse']}) NICHT gemergt: {'; '.join(l['gruende'])}")
        if E.get("ende"): z.append(f"- Lauf {E.get('lauf')}: Runde endete bei '{E['ende']}'")
    z += ["", "## Gemergt (Konvergenz prueft der naechste volle Lauf)"] + [f"- {g['zweig']} ({g['klasse']})" for E in runden for g in E.get("gemergt", [])]
    z += ["", "## Konvergenzverlauf (Abweichungsfinder, Summe Schwere; tools/abweichung_bilanz.py)", AB.verlauf_text(objekt)]
    z += ["", "## Laeufe"] + [f"- {E['lauf']} rc={E.get('rc')} Log {E['log']}, Auswertung {AUS}/laeufe/{E['lauf']}/auswertung.md, Agenten: "
                              f"{', '.join(f'{a_['quelle']}:{a_['klasse']}' for a_ in E.get('agenten', [])) or '-'}" for E in runden]
    open(p, "w").write("\n".join(z) + "\n"); return p


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["lauf", "stop"]); ap.add_argument("--log")
    ap.add_argument("--objekt", default="schwabentor-1122"); ap.add_argument("--max_laeufe", type=int, default=0, help="0 = unbegrenzt (Nutzer 04.12.: kein Nachtdeckel), Ende nur per STOP-Datei oder Sperre"); ap.add_argument("--trocken", action="store_true")
    a = ap.parse_args(argv)
    os.makedirs(AUS, exist_ok=True)
    if a.modus == "stop": open(stop_pfad(), "w").write(time.strftime("%Y-%m-%d %H:%M:%S")); print("STOP gesetzt:", stop_pfad()); return 0
    if not a.log: print("--log <kettenlog> fehlt"); return 2
    tag = time.strftime("%Y%m%d_%H%M"); P = Prot(tag); runden = []; log = a.log
    n = -1
    while True:
        n += 1
        if a.max_laeufe and n >= a.max_laeufe: break
        if gestoppt(): P("STOP-Datei - Schleife endet"); break
        E = runde(log, a.objekt, P, trocken=a.trocken); runden.append(E); bericht(tag, runden, a.objekt)
        if E.get("ende") or a.trocken or gestoppt() or (a.max_laeufe and n + 1 >= a.max_laeufe): break
        log = naechster_lauf(a.objekt, n, P)
        if not log: break
    print("BERICHT:", bericht(tag, runden, a.objekt)); return 0


if __name__ == "__main__":
    sys.exit(main())
