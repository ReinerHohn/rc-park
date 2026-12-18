#!/usr/bin/env python3
"""Agenten-Waechter (Selbstverbesserung 30.11.2026, Nutzer: "Ja, den Selbstverbesserungsassistent bitte einbauen").

Anlass: 30.11. liefen 6-7 Agenten parallel (Last 112/28, Teilbauten nie gestartet), Nutzerhinweise gingen zweimal als
Bauauftrag an Agenten (Memory feedback-beobachtung-nur-als-abnahme), Fortschritt wurde ohne Bauweise-Zahl gemeldet.

Modi (erstes Argument):
  pre    PreToolUse auf "Agent": verweigert den Start, wenn
         - schon MAX_AGENTEN Bau-Agenten laufen (Nutzer 30.11.: max. 3 Agenten + 1 Kette, vorher 2),
         - der Auftrag keine Zeile "Quelle: <maschinell>" hat oder die Quelle der Nutzer ist,
         - die Zeile "BAUWEISE vorher:" fehlt (Wert oder "n/a (Werkzeug)"),
         - "Skill geladen" nicht verlangt wird (CLAUDE.md),
         - die Zeile "Planschritt: <ID>" fehlt oder die ID nicht in der neuesten plan_*.md (<= 24 h) steht (Nutzer 09.12.2026, Skill plan-schleife),
         - der Auftrag eine Zeile der verdeckten Abnahmeliste weitgehend wiedergibt.
  start  SubagentStart: Agent in ~/.cache/rcpark/agenten_laufend.json eintragen.
  stop   SubagentStop: Agent austragen.
Ausgenommen sind reine Lese-/Such-Agenten (AUSGENOMMEN). Fehler im Hook selbst blockieren nie (exit 0).
Zaehlstand ansehen/korrigieren: python3 .claude/hooks/agenten_waechter.py liste | leeren | eintragen <id> <typ>
"""
import glob, json, os, re, sys, time

MAX_AGENTEN = 4   # LOKAL. Nutzer 30.11. 16:45: 3 Agenten + 1 Kette; 07.12. 20:00 "Entscheide du" -> 4 (CPU-Last kommt von Jobs, die warteschlange.py weiter begrenzt)
# Nutzer 07.12.2026: "Das 3 gilt fuer lokal und Runpod ist doch unabhaengig ... Du musst unterscheiden zwischen lokal und remote."
# Auftrag mit Zeile "ORT: pod" rechnet auf RunPod (lokal nur Hochladen/kleine Tests) -> eigener Zaehler MAX_POD_AGENTEN.
MAX_POD_AGENTEN = 2
ORT_POD = re.compile(r"^\s*ORT\s*:\s*(pod|runpod|remote)\b", re.I | re.M)
VORMERK_S = 120   # pre merkt "naechster Start ist ein Pod-Agent" vor; SubagentStart (ohne Auftragstext) uebernimmt die Marke
VERFALL_S = 8 * 3600
AUSGENOMMEN = {"explore", "plan", "web-fetch", "claude-code-guide", "statusline-setup"}
QUELLEN_OK = ("maschine", "blindpruefer", "blindprüfer", "abweichungsfinder", "tor", "bauweise", "kette", "test",
              "plan", "befund", "werkzeug", "irrfahrt")
STAND = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "rcpark", "agenten_laufend.json")
VERDECKT = os.path.expanduser("~/.claude/projects/-home-oem-git-rc-park/verdeckt_abnahme_*.md")
STOPP = set("aber alles auch beim beide damit dann diese dieser durch eine einem einen einer etwa fehlt foto fotos haben "
            "keine nicht noch ohne oder sein seite sind statt ueber unter vorne wird wurde zwischen".split())


def worktree_prozesse(agent_id):
    """Zahl laufender Prozesse, deren Befehlszeile den Worktree des Agenten nennt (agent-<id>)."""
    marke = ("agent-" + agent_id).encode()
    n = 0
    try: eigen = open("/proc/self/cgroup").read()   # 16.12.: laeuft der Waechter selbst in einem rcpark-Job (Schnelltest), teilen Kinder diese cgroup -> zaehlen mit
    except Exception: eigen = ""
    for p in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            cmd = open(p, "rb").read()
            # 07.12. Nutzer "Ja" (Haenger): Jobs (job_start.sh, systemd rcpark-*) begrenzt warteschlange.py, sie belegen keinen Agentenplatz
            if marke not in cmd or b"job_start.sh" in cmd or ("rcpark-" in (cg := open(p[:-7] + "cgroup").read()) and cg != eigen):
                continue
            # 07.12. Nutzer "Waechter" (Fund H8): reine Warter (sleep bzw. until/while-Schleife mit sleep) rechnen nicht
            if cmd.split(b"\0")[0].endswith(b"sleep") or (b"sleep" in cmd and (b"until " in cmd or b"while " in cmd)):
                continue
            n += 1
        except Exception:
            pass
    return n


AGENT_AUSGABE = os.environ.get("RCPARK_AGENT_AUSGABE", "/tmp/claude-*/*/*/tasks/{id}.output")
STILL_S = 20 * 60   # 07.12.: per TaskStop beendeter Agent bekam kein SubagentStop und blockierte einen Platz


def agent_still(agent_id):
    """True, wenn die Ausgabedatei des Agenten seit STILL_S nicht mehr geschrieben wurde; ohne Datei False (zaehlt weiter)."""
    for f in glob.glob(AGENT_AUSGABE.format(id=agent_id)):
        try:
            return time.time() - os.stat(f).st_mtime > STILL_S
        except OSError:
            pass
    return False


def stand_lesen(alle=False):
    """Laufende Bau-Agenten. 30.11.: SubagentStop kommt auch, wenn ein Agent nur auf eigene Hintergrundjobs wartet
    (Abweichungsfinder rechnete weiter) -> gestoppte Agenten zaehlen, solange Prozesse in ihrem Worktree laufen."""
    try:
        d = json.load(open(STAND))
    except Exception:
        d = {}
    t = time.time()
    d = {k: v for k, v in d.items() if t - v.get("start", 0) < VERFALL_S}
    if alle:
        return d
    return {k: v for k, v in d.items() if not k.startswith("_") and
            (worktree_prozesse(k) > 0 or (not v.get("gestoppt") and not agent_still(k)))}


def stand_schreiben(d):
    os.makedirs(os.path.dirname(STAND), exist_ok=True)
    with open(STAND + ".tmp", "w") as f:
        json.dump(d, f, indent=1)
    os.replace(STAND + ".tmp", STAND)


def woerter(s):
    return {w for w in re.findall(r"[a-zäöüß]{5,}", s.lower()) if w not in STOPP}


def verdeckt_treffer(prompt, muster=VERDECKT):
    pw = woerter(prompt)
    for pfad in glob.glob(muster):
        for z in open(pfad, encoding="utf-8"):
            if not re.match(r"\s*([-*]|\d+[.)])\s", z):
                continue
            w = woerter(z)
            if len(w) >= 4 and len(w & pw) / len(w) >= 0.6:
                return os.path.basename(pfad)
    return None


PLAN_DIR = os.environ.get("RCPARK_PLAN_DIR", "/media/oem/rcdaten/tmp/plan_schleife")
PLAN_ALTER_S = 24 * 3600
PLAN_SCHRITT = re.compile(r"planschritt\s*:\s*([^\n]+)", re.I)
ZITAT_DATUM = re.compile(r"\d{1,2}\.\d{1,2}\.(\d{2,4})?|\d{4}-\d{2}-\d{2}")


def neuester_plan(plan_dir):
    """(pfad, alter_s, text) der neuesten plan_*.md im Ordner, sonst None."""
    dateien = glob.glob(os.path.join(plan_dir, "plan_*.md"))
    if not dateien:
        return None
    pfad = max(dateien, key=os.path.getmtime)
    return pfad, time.time() - os.path.getmtime(pfad), open(pfad, errors="replace").read()


def planschritt_gruende(p, plan_dir=PLAN_DIR):
    """Nutzer 09.12.2026 ("Du musst die METHODE fixen", "Skill oder Workflow, der verhindert, dass du in Einzelfixes verzettelt"):
    jeder Auftrag gehoert zu einem Schritt der aktuellen Plan-Datei (Skill plan-schleife). Zeile 'Planschritt: <ID>', die ID steht in der
    neuesten plan_*.md (hoechstens 24 h alt). Ausnahme nur: 'Planschritt: AUSNAHME <Grund>, Nutzer <Datum> "<Zitat>"'."""
    m = PLAN_SCHRITT.search(p)
    if not m:
        return ["Zeile 'Planschritt: <ID>' fehlt (ID aus der neuesten Plan-Datei in " + plan_dir + "; fehlt/zu alt: Skill plan-schleife ausfuehren, "
                "Nutzer 09.12.: Methode statt Einzelfixes)."]
    wert = m.group(1).strip()
    if wert.lower().startswith("ausnahme"):
        if ZITAT_DATUM.search(wert) and re.search(r"[\"'„“].{8,}[\"'“”]", wert):
            return []
        return ["Planschritt AUSNAHME braucht ein Nutzerzitat mit Datum (Nutzer <Datum> \"<Zitat>\")."]
    try:
        plan = neuester_plan(plan_dir)
    except Exception as e:                      # Hook-Fehler blockieren nie
        return []
    if plan is None:
        return ["Keine Plan-Datei (plan_*.md) in " + plan_dir + ": zuerst Skill plan-schleife ausfuehren."]
    pfad, alter, text = plan
    if alter > PLAN_ALTER_S:
        return [f"Plan-Datei {os.path.basename(pfad)} ist {alter / 3600:.0f} h alt (> 24 h): zuerst Skill plan-schleife ausfuehren."]
    ident = wert.split()[0].strip(".,;:()[]").lower()
    if not ident or ident not in text.lower():
        return [f"Planschritt-ID '{ident}' steht nicht in {os.path.basename(pfad)}."]
    return []


def pruefe_auftrag(ti, laufend, muster=VERDECKT, plan_dir=PLAN_DIR):
    """Liefert Liste von Verweigerungsgruenden (leer = ok)."""
    typ = (ti.get("subagent_type") or "general-purpose").lower()
    if typ in AUSGENOMMEN:
        return []
    p = ti.get("prompt") or ""
    g = []
    pod = bool(ORT_POD.search(p))
    n_pod = sum(1 for v in laufend.values() if v.get("ort") == "pod")
    n_lok = len(laufend) - n_pod
    if pod and n_pod >= MAX_POD_AGENTEN:
        g.append(f"Schon {n_pod} Pod-Agenten laufen (max. {MAX_POD_AGENTEN}, Nutzer 07.12.: lokal und remote getrennt).")
    if not pod and n_lok >= MAX_AGENTEN:
        g.append(f"Schon {n_lok} lokale Bau-Agenten laufen ({', '.join(v.get('typ', '?') + ':' + k[:8] for k, v in laufend.items() if v.get('ort') != 'pod')}); "
                 f"Nutzer 30.11.: max. {MAX_AGENTEN} Agenten + 1 Kette. Warten, bis einer fertig ist (Zaehlstand falsch? "
                 f"python3 .claude/hooks/agenten_waechter.py liste). Rechnet der Auftrag auf RunPod: Zeile 'ORT: pod'.")
    # Nutzer 17.12.2026 ("du ergaenzt den Hook"): reiner Lese-Auftrag fuer den Modell-Benchmark braucht Quelle/BAUWEISE/Skill/Planschritt nicht.
    # Gilt NUR bei erster Zeile "BENCHMARK (reiner Lese-Auftrag)" UND Eingabedateien unter .../scratchpad/bench/in/; Agentenzahl-Grenze oben bleibt.
    if p.lstrip().startswith("BENCHMARK (reiner Lese-Auftrag)") and "/scratchpad/bench/in/" in p:
        return g
    m = re.search(r"quelle\s*:\s*([^\n]+)", p, re.I)
    if not m:
        g.append("Zeile 'Quelle: <maschinell>' fehlt (Befund-ID aus tools/befunde_status.json, Tor, Abweichungsfinder, "
                 "Bauweise-Bilanz, Werkzeug). Nutzerhinweise gehen nie an Agenten, nur in die verdeckte Abnahme.")
    else:
        q = m.group(1).lower()
        if re.search(r"nutzer|meister|user|hinweis des", q):
            g.append("Quelle ist der Nutzer: Nutzerhinweise nur als verdeckte Abnahme (Memory feedback-beobachtung-nur-als-abnahme). "
                     "Erst muss ein maschineller Finder es selbst finden.")
        elif not any(k in q for k in QUELLEN_OK):
            g.append(f"Quelle '{m.group(1)[:60]}' nicht als maschinell erkennbar (erlaubt: {', '.join(QUELLEN_OK)}).")
    if not re.search(r"bauweise\s+vorher\s*:", p, re.I):
        g.append("Zeile 'BAUWEISE vorher: <x/N aus tools/bauweise_bilanz.py>' fehlt (bei reinem Werkzeug: 'BAUWEISE vorher: n/a (Werkzeug)'); "
                 "Bericht muss 'BAUWEISE nachher' liefern.")
    if "skill geladen" not in p.lower():
        g.append("Auftrag verlangt nicht die Berichtszeile 'Skill geladen: <name>' (CLAUDE.md).")
    g.extend(planschritt_gruende(p, plan_dir))
    v = verdeckt_treffer(p, muster)
    if v:
        g.append(f"Auftrag gibt eine Zeile der verdeckten Abnahmeliste ({v}) wieder. Inhalt NIE an Agenten; "
                 "nur maschinelle Befunde per ID weitergeben.")
    return g


def main():
    modus = sys.argv[1] if len(sys.argv) > 1 else "pre"
    if modus == "liste":
        for k, v in stand_lesen(alle=True).items():
            if k.startswith("_"): continue
            print(k, v.get("typ"), v.get("ort", "lokal"), time.strftime("%H:%M", time.localtime(v.get("start", 0))),
                  "gestoppt" if v.get("gestoppt") else "laeuft", f"{worktree_prozesse(k)} Prozesse im Worktree")
        return 0
    if modus == "leeren":
        stand_schreiben({}); return 0
    if modus == "eintragen":
        d = stand_lesen(alle=True); d[sys.argv[2]] = {"typ": sys.argv[3] if len(sys.argv) > 3 else "?", "start": time.time()}
        stand_schreiben(d); return 0
    try:
        e = json.load(sys.stdin)
    except Exception:
        return 0
    try:
        if modus == "start":
            typ = (e.get("agent_type") or "?").lower()
            if typ not in AUSGENOMMEN and e.get("agent_id"):
                d = stand_lesen(alle=True); vm = d.pop("_pod_vormerk", None)
                ort = "pod" if vm and time.time() - vm.get("zeit", 0) < VORMERK_S else "lokal"
                d = {k: v for k, v in d.items() if k in stand_lesen()}
                d[e["agent_id"]] = {"typ": typ, "start": time.time(), "ort": ort}; stand_schreiben(d)
            return 0
        if modus == "stop":
            d = stand_lesen(alle=True)
            i = e.get("agent_id") or ""
            if i in d:
                d[i]["gestoppt"] = time.time()
                stand_schreiben(d)
            return 0
        if e.get("tool_name") != "Agent":
            return 0
        ti = e.get("tool_input") or {}
        g = pruefe_auftrag(ti, stand_lesen())
        if not g and ORT_POD.search(ti.get("prompt") or ""):
            d = stand_lesen(alle=True); d["_pod_vormerk"] = {"zeit": time.time(), "start": time.time()}; stand_schreiben(d)
    except Exception:
        return 0
    if g:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
              "permissionDecisionReason": "AGENTEN-WAECHTER: " + " | ".join(g)}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
