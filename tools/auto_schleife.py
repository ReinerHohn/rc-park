#!/usr/bin/env python3
"""auto_schleife.py - die Agenten-Schleife OHNE Hauptsitzung (04.12.2026, Nutzer ~18:55: "nicht du sollst es starten, sondern die Kette soll
also automatisch starten" + Wahl "Merge nur bei allen Toren gruen (Empfohlen)").
Verwandt/Vorlaeufer: Skill kette-schleife (0_DURCHBRUCH_AGENTEN_SCHLEIFE.md, von Hand), .claude/workflows/nach-dem-lauf.js (Plan M3, Pruefen je Klasse),
tools/kurzkette.py (Merge-Tor Kurzkette), tools/ketten_probelauf.sh, tools/job_start.sh. Versucht 11.11. (✗): Kreis-Agenten unter `claude -p` warteten im
Hintergrund -> Zug endete leer. Daher hier: jeder Modell-Schritt ist EIN `claude -p` im Vordergrund mit Zeitdeckel; Warten macht dieses Programm selbst.

ABLAUF je Kettenlauf (Zustandsmaschine, Protokoll <AUS>/<datum>/protokoll.md, Morgenbericht <AUS>/bericht_<datum>.md):
  1 warten     bis JOB_ENDE im Kettenlog (Vordergrund, Deckel).
  2 pruefen    claude -p: Skill lauf-auswerten (maschinell, ohne Rueckfrage) + gespeicherter Workflow nach-dem-lauf -> vorschlaege_nach_dem_lauf.json.
  3 waehlen    Klassen mit Skeptiker haelt=True und vorschlag echter_mangel_bauen | widerlegt_tor_reparieren, hoechstens MAX_AGENTEN (2).
  4 agenten    je Klasse git-Worktree NUR unter WT_WURZEL (Datenplatte; Root-Platz!), claude -p im Worktree, Auftrag mit Quelle = rote Klasse
               (maschinell), BAUWEISE vorher, OBERSTE REGEL, Skill-Namen. Parallel, mit Zeitdeckel.
  5 merge_tor  je Zweig in eigener Integrations-Arbeitskopie: main + Zweig mergen, Schnelltest (nur vorbestehende Zeile 'Befund-Status' erlaubt),
               Kurzkette GRUEN und Bauweise nicht schlechter. Nur dann Merge nach main + push. Sonst Zweig bleibt liegen (Bericht).
  6 naechster  Kurzkette auf main, dann naechster voller Kettenlauf (gleicher Startbefehl) -> zurueck zu 1, UNBEGRENZT (Nutzer 04.12.: "Warum maximal 3? Noe.") bis STOP-Datei oder Sperre.
NIE: Duldung setzen (braucht Nutzerzitat), verdeckte Abnahmeliste lesen/weitergeben, Worktree unter /home, --force, pkill, Settings/Hooks aendern.
Rechte fuer claude -p nur per Kommandozeile (--permission-mode acceptEdits --allowedTools ...); Hooks des Projekts gelten weiter.

Aufruf:  auto_schleife.py lauf --log <kettenlog> [--objekt schwabentor-1122] [--max_laeufe 0=unbegrenzt] [--trocken]
         auto_schleife.py stop          (legt STOP-Datei an; die Schleife endet nach dem laufenden Schritt)
         als Job: JOB_RAM_MB=1500 bash tools/job_start.sh auto-schleife-<x> <log> python3 -I tools/auto_schleife.py lauf --log <kettenlog>
Test: tools/test_auto_schleife.py (claude/Kurzkette/Schnelltest als Attrappen). Python: Standardbibliothek."""
import os, re, sys, json, time, shutil, argparse, subprocess

T = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(T)
AUS = os.environ.get("AUTO_SCHLEIFE_AUS", "/media/oem/scan/rc-park_daten/auto_schleife")
WT_WURZEL = os.environ.get("AUTO_SCHLEIFE_WT", "/media/oem/rcdaten/rc-park_wt")
JOBLOGS = "/media/oem/scan/rc-park_daten/job_logs"
VERDECKT = "/media/oem/scan/rc-park_daten/verdeckte_abnahme"
MAX_AGENTEN = 2                     # Nutzerregel: max 2 Agenten + 1 Kette (Memory immer-maximal-parallel)
BAU_VORSCHLAEGE = ("echter_mangel_bauen", "widerlegt_tor_reparieren")
ERLAUBT_ROT = ("Befund-Status",)    # vorbestehende Schnelltest-Zeile (offene Befunde ohne Entscheidung), kein Code-Fehler
DECKEL = dict(warten=4 * 3600, pruefen=3600, agent=3 * 3600, schnelltest=2400, kurzkette=1800)
REGEL = ("OBERSTE REGEL: GESTALT NUR AUS FOTOKANTEN - Masse/Konturen/Dach/Kaesten/Baender kommen aus Fotokanten (Sweep, Wandbild); dichte Wolke/LoD2/DOM1 "
         "NUR Lage-Veto, Hoehe, Gegenprobe - nie Quelle der Gestalt, auch nicht als Rueckfall.")
CLAUDE = os.environ.get("AUTO_CLAUDE", "claude")          # Test: Attrappe
WERKZEUGE = "Bash Read Edit Write Glob Grep Skill Workflow Agent"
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


def merge_tor(schnell, kurz):
    """Nutzerentscheidung 04.12.: Merge nach main nur, wenn ALLE gruen. -> (ok, gruende)."""
    g = []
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


def runde(log, objekt, P, trocken=False):
    """Ein Kettenlauf -> Pruefen -> Agenten -> Merge-Tor. -> dict fuer den Bericht."""
    lauf = laufname(log); E = dict(lauf=lauf, log=log, agenten=[], gemergt=[], liegen=[])
    rc = warten(log)
    if rc is None: P(f"STOP/Zeitdeckel beim Warten auf {log}"); E["ende"] = "warten"; return E
    P(f"Lauf {lauf} JOB_ENDE rc={rc}"); E["rc"] = rc
    vd = os.path.join(AUS, "laeufe", lauf); os.makedirs(vd, exist_ok=True)
    vj = f"/media/oem/scan/rc-park_daten/rot_inventar/{objekt}/laeufe/{lauf}/vorschlaege_nach_dem_lauf.json"
    pr = (f"Kettenlauf {lauf} ({log}) ist fertig. Fuehre den Skill lauf-auswerten fuer dieses Log maschinell aus (keine Rueckfragen, kein SendUserFile; Bildpfade "
          f"und Fehlerliste in {vd}/auswertung.md schreiben). Danach den gespeicherten Workflow nach-dem-lauf ausfuehren mit args "
          f"{{\"objekt\": \"{objekt}\", \"lauf\": \"{lauf}\", \"max_klassen\": 6, \"heute\": \"{time.strftime('%Y-%m-%d')}\"}}. Warte im Vordergrund auf sein Ende. "
          f"Ergebnisdatei: {vj}. Nichts mergen, nichts dulden, keine Agenten ausser dem Workflow starten.")
    if not trocken: claude(pr, R0, DECKEL["pruefen"], os.path.join(vd, "pruefen.log"))
    if not trocken and not os.path.isfile(vj):   # einmal wiederholen, nur der Workflow (Auswertung liegt schon vor), laut im Protokoll
        P(f"keine Vorschlagsdatei nach 'pruefen' - EINE Wiederholung nur Workflow nach-dem-lauf")
        claude(pr.split("Danach ", 1)[-1].replace("den gespeicherten", "Fuehre den gespeicherten", 1), R0, DECKEL["pruefen"], os.path.join(vd, "pruefen.log"))
    if not os.path.isfile(vj): P(f"keine Vorschlagsdatei {vj} - Runde endet"); E["ende"] = "pruefen"; return E
    V = json.load(open(vj)).get("vorschlaege", [])
    wahl, rest = klassen_waehlen(V)
    P(f"{len(V)} Klassen geprueft, {len(wahl)} zum Bauen gewaehlt, {len(rest)} warten (max {MAX_AGENTEN})")
    bw0 = bauweise(objekt); procs = []
    for i, v in enumerate(wahl):
        zweig = f"auto-{lauf}-{i}"; wt = wt_pfad(f"auto_{lauf}_{i}")
        if not trocken:
            rc_w, out = sh(["git", "worktree", "add", "-q", "-b", zweig, wt, "main"], cwd=R0)
            if rc_w: P(f"Worktree {wt} nicht angelegt: {out[:200]}"); continue
        a = auftrag(v.get("klasse", "?"), v, objekt, lauf, bw0, wt, zweig)
        lp = os.path.join(vd, f"agent_{i}.log"); E["agenten"].append(dict(klasse=v.get("klasse"), zweig=zweig, log=lp))
        if trocken: continue
        cmd = [CLAUDE, "-p", a, "--model", "opus", "--permission-mode", "acceptEdits", "--allowedTools", WERKZEUGE]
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


def merge_versuch(zweig, lauf, objekt, P):
    """Merge-Tor in eigener Integrations-Arbeitskopie (Datenplatte); nur bei allen Toren gruen nach main."""
    iz = f"auto-int-{zweig}"; iw = wt_pfad(iz)
    rc, out = sh(["git", "worktree", "add", "-q", "-b", iz, iw, "main"], cwd=R0)
    if rc: return False, [f"Integrations-Worktree: {out[:200]}"]
    rc, out = sh(["git", "merge", "--no-edit", zweig], cwd=iw)
    if rc: sh(["git", "merge", "--abort"], cwd=iw); return False, [f"Merge-Konflikt: {out[:200]}"]
    rc_s, ts = job(f"auto-schnelltest-{zweig}", ["bash", "tools/schnelltest.sh"], 2000, cwd=iw, deckel=DECKEL["schnelltest"])
    rc_k, tk = job(f"auto-kurzkette-{zweig}", ["python3", "-I", "tools/kurzkette.py", "lauf", "--repo", iw, "--ziel", objekt], 6000, 2500, cwd=iw,
                   deckel=DECKEL["kurzkette"])
    ok, g = merge_tor(schnelltest_urteil(ts), kurzkette_urteil(tk))
    if not ok: P(f"Zweig {zweig} NICHT gemergt: {'; '.join(g)}"); return False, g
    if sh(["git", "status", "--porcelain", "tools"], cwd=R0)[1].strip(): return False, ["main hat uncommittete tools-Aenderungen - Merge verschoben"]
    rc, out = sh(["git", "merge", "--no-edit", iz], cwd=R0)
    if rc: sh(["git", "merge", "--abort"], cwd=R0); return False, [f"Merge nach main: {out[:200]}"]
    sh(["python3", "-I", "tools/baum_erzeugen.py"], cwd=R0)
    sh(["git", "add", "modelle/INDEX.md", "tools/INDEX.md", "tools/index"], cwd=R0)
    sh(["git", "commit", "-q", "-m", f"auto_schleife: Index nach Merge {zweig}"], cwd=R0)
    sh(["git", "push", "-q", "origin", "main"], cwd=R0, deckel=300)
    P(f"Zweig {zweig} nach main gemergt + gepusht (Schnelltest ok, {kurzkette_urteil(tk)[1][:120]})")
    sh(["git", "worktree", "remove", iw], cwd=R0)          # sauber, ohne --force
    return True, []


def naechster_lauf(objekt, n, P):
    """Kurzkette auf main (Pflicht), dann voller Lauf. -> Logpfad oder None. Duldungen werden NIE gesetzt: sperrt etwas, wartet die Schleife auf den Nutzer."""
    rc, tk = job(f"auto-kurzkette-main-{n}", ["python3", "-I", "tools/kurzkette.py", "lauf", "--repo", R0, "--ziel", objekt], 6000, 2500)
    ok, g = kurzkette_urteil(tk)
    if not ok: P(f"naechster Lauf wartet auf Nutzer: Kurzkette main {g}"); return None
    name = f"kette-{objekt.split('-')[0]}-auto{time.strftime('%m%d%H%M')}"; log = os.path.join(JOBLOGS, f"{name}.log")
    py = "/media/oem/scan/venv-seg/bin/python"; gk = "tools/gesamtkette.py"   # eigene Befehlszeile enthaelt das Wort nicht (Falle kette_laeuft/pgrep)
    env = dict(os.environ, JOB_RAM_MB="11000", JOB_GPU_MB="6500")
    rc, out = sh(["bash", "tools/job_start.sh", name, log, "env", *START_ENV, py, "-I", gk, "schwab_auto", "--ziel", objekt, "--ab", "dach", "--bis", "vergleich"],
                 cwd=R0, env=env)
    if "gestartet" not in out: P(f"naechster Lauf nicht gestartet (wartet auf Nutzer): {out.strip()[-300:]}"); return None
    P(f"naechster Lauf gestartet: {name}"); return log


def bericht(tag, runden):
    p = os.path.join(AUS, f"bericht_{tag}.md"); z = [f"# Auto-Schleife {tag}", "", "## Fehlerliste zuerst"]
    for E in runden:
        for l in E.get("liegen", []): z.append(f"- Lauf {E['lauf']}: Zweig {l['zweig']} ({l['klasse']}) NICHT gemergt: {'; '.join(l['gruende'])}")
        if E.get("ende"): z.append(f"- Lauf {E.get('lauf')}: Runde endete bei '{E['ende']}'")
    z += ["", "## Gemergt"] + [f"- {g['zweig']} ({g['klasse']})" for E in runden for g in E.get("gemergt", [])]
    z += ["", "## Laeufe"] + [f"- {E['lauf']} rc={E.get('rc')} Log {E['log']}, Auswertung {AUS}/laeufe/{E['lauf']}/auswertung.md" for E in runden]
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
        E = runde(log, a.objekt, P, trocken=a.trocken); runden.append(E); bericht(tag, runden)
        if E.get("ende") or a.trocken or gestoppt() or (a.max_laeufe and n + 1 >= a.max_laeufe): break
        log = naechster_lauf(a.objekt, n, P)
        if not log: break
    print("BERICHT:", bericht(tag, runden)); return 0


if __name__ == "__main__":
    sys.exit(main())
