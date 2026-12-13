#!/usr/bin/env python3
"""auto_schleife.py - die Agenten-Schleife OHNE Hauptsitzung (04.12.2026, Nutzer ~18:55: "nicht du sollst es starten, sondern die Kette soll
also automatisch starten" + Wahl "Merge nur bei allen Toren gruen (Empfohlen)").
Verwandt/Vorlaeufer: Skill kette-schleife (0_DURCHBRUCH_AGENTEN_SCHLEIFE.md, von Hand), .claude/workflows/nach-dem-lauf.js (Plan M3, Pruefen je Klasse),
tools/kurzkette.py (Merge-Tor Kurzkette), tools/ketten_probelauf.sh, tools/job_start.sh. Versucht 11.11. (✗): Kreis-Agenten unter `claude -p` warteten im
Hintergrund -> Zug endete leer. Daher hier: jeder Modell-Schritt ist EIN `claude -p` im Vordergrund mit Zeitdeckel; Warten macht dieses Programm selbst.

ABLAUF ab 05.12.2026 (Nutzer, Interview: "Versatz ist OK, die GPU soll nicht mehr auf Agenten warten") - UEBERLAPPUNG, Versatz 1 Lauf:
  1 warten     auf JOB_ENDE der Kette N. Waehrenddessen (ueberwache): fertige Agenten (aus der Vorrunde) -> Merge-Probe + Schnelltest (nice 15) in der
               Integrationskopie (Datenplatte), freie Plaetze -> wartende Auftraege starten. /home/oem/git/rc-park (R0) wird dabei NICHT veraendert.
  2 pruefen    claude -p: Skill lauf-auswerten (maschinell) + Workflow nach-dem-lauf -> vorschlaege_nach_dem_lauf.json.   (Kette steht: audit/ wird sonst ueberschrieben)
  2b bilanz    tools/abweichung_bilanz.py: Konvergenz-Messgroesse (Summe Schwere der Abweichungsflecken), Abgleich mit dem Vorlauf, ARBEITSPAKETE.
  3 waehlen    ERSTE Quelle: Flecken-Pakete (nach Schwere, ohne erschoepfte, ohne Fleck/Klasse, an der schon ein Agent/eine Probe haengt); NACHRANGIG: Klassen mit
               Skeptiker haelt=True und echter_mangel_bauen | widerlegt_tor_reparieren. Zusammen hoechstens MAX_AGENTEN (2) GLEICHZEITIG (inkl. uebernommener).
  4 merge      (Kette N ist zu Ende, R0 darf sich aendern) die in Schritt 1 geprobten gruenen Zweige: Integrationskopie auf main neu aufbauen, Kurzkette GRUEN +
               Bauweise nicht schlechter (rot bei >1 Zweig -> Praefix in Probe-Reihenfolge: letzte Zweige zurueckstellen, naechste Kette neu proben, nach 2 Versuchen liegen), dann Merge nach main + push,
               abgelehnte Zweige mit Grund in .claude/zweige_entschieden.json, eigene Worktrees sauber entfernen. Nichts gemergt waehrend eine Kette laeuft.
  5 naechster  Kette N+1 SOFORT auf main: Kurzkette nur, wenn keine gruene zum Commit existiert (kurzkette.py sperre; nach gruenem Gate + Fast-Forward-Merge ist sie da).
  6 agenten    DANN Agenten fuer die Flecken/Klassen aus Kette N (Worktree NUR unter WT_WURZEL, claude -p, Auftrag mit Quelle, BAUWEISE, OBERSTE REGEL) - sie arbeiten
               WAEHREND Kette N+1; zurueck zu 1 mit Log N+1, UNBEGRENZT (Nutzer 04.12.: "Warum maximal 3? Noe.") bis STOP-Datei oder Sperre.
  VERSATZ: ein Fix aus den Befunden von Lauf N steckt frueh in Lauf N+2 (gemergt nach Ende N+1). MERGE-BUCH im Protokoll/Bericht nennt je Zweig, aus welchem Lauf er
  stammt und VOR welcher Kette er gemergt wurde; das Konvergenzurteil ordnet einen Fix dem ERSTEN Lauf zu, der ihn enthaelt (Bericht: 'gemergt vor dieser Kette').
  Tore unveraendert (nur 'Befund-Status' erlaubt rot; Bestand-Tor/Rueckschritt-Sperre in job_start/kurzkette; nie Duldung). Genau EINE Kette (Warteschlange).
NIE: Duldung setzen (braucht Nutzerzitat), verdeckte Abnahmeliste lesen/weitergeben, Worktree unter /home, --force, pkill, Settings/Hooks aendern.
Rechte fuer claude -p nur per Kommandozeile (--permission-mode acceptEdits --allowedTools ...); Hooks des Projekts gelten weiter.

Aufruf:  auto_schleife.py lauf --log <kettenlog> [--objekt schwabentor-1122] [--max_laeufe 0=unbegrenzt] [--trocken]
         auto_schleife.py stop          (legt STOP-Datei an; die Schleife endet nach dem laufenden Schritt)
         als Job: JOB_RAM_MB=1500 bash tools/job_start.sh auto-schleife-<x> <log> python3 -I tools/auto_schleife.py lauf --log <kettenlog>
         auto_schleife.py bereit [--objekt X]   (NUR LESEN: was fehlt zum Scharfstellen? Blocker-Liste + der EINE Startbefehl; rc 0 bereit, 3 nicht bereit)
         --log auto = juengstes kette-<obj>-*.log (ohne _abgebrochen)
08.12.2026 (Leerlauf-Untersuchung, Nacht 07./08.12.: Rechner stand 00:57-01:45 und ab 02:25): kann der naechste Lauf nicht starten (Kurzkette main ROT/
VERWEIGERT, Sperre), endete die Schleife sofort und BEENDETE laufende Agenten. Jetzt: Grund als Nachtfrage (tools/vorab_tor.py -> nachtfragen.md), dann
AUSLAUFEN: Agenten fuer die Befunde des letzten Laufs starten bzw. fertig arbeiten lassen und proben (Integrationskopie, nichts nach main), erst dann Ende.
Test: tools/test_auto_schleife.py (claude/Kurzkette/Schnelltest als Attrappen). Python: Standardbibliothek."""
import os, re, sys, json, glob, time, shutil, argparse, subprocess

T = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(T)
sys.path.insert(0, T)
import abweichung_bilanz as AB
import merge_blocker as MB          # 05.12.2026 Merge-Blocker: Merge ohne Abbruch an erzeugten Indexen/Logbuechern
import vorab_tor as VT              # 08.12.2026 Nachtfragen statt stillem Ende (nachts nicht fragen, Frage fuer den Morgen notieren)
AUS = os.environ.get("AUTO_SCHLEIFE_AUS", "/media/oem/scan/rc-park_daten/auto_schleife")
WT_WURZEL = os.environ.get("AUTO_SCHLEIFE_WT", "/media/oem/rcdaten/rc-park_wt")
JOBLOGS = "/media/oem/scan/rc-park_daten/job_logs"
VERDECKT = "/media/oem/scan/rc-park_daten/verdeckte_abnahme"
MAX_AGENTEN = 2                     # Nutzerregel: max 2 Agenten + 1 Kette (Memory immer-maximal-parallel); jetzt GLEICHZEITIG, auch uebernommene aus der Vorrunde
POLL_S = 30                         # Takt der Ueberwachung waehrend die Kette laeuft (Agenten, Proben, JOB_ENDE)
PROBE_VERSUCHE_MAX = 2              # ein Zweig, der als Kombination/Praefix scheitert, wird hoechstens so oft neu geprobt, dann liegt er
SCHNELL_NICE = ["nice", "-n", "15"]  # Merge-Probe laeuft neben der Kette (Nutzer 05.12.: Schnelltest mit nice 15)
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


def nachtfrage(P, titel, zeilen):
    """Nie still auf den Nutzer warten (08.12.): Grund fuer den Morgen in nachtfragen.md, Schleife arbeitet weiter, soweit moeglich."""
    try: neu = VT.frage_notieren("auto_schleife:" + titel[:40], "Auto-Schleife: " + titel, zeilen)
    except OSError as e: P(f"NACHTFRAGE nicht schreibbar ({e}): {titel}"); return
    P(f"NACHTFRAGE {'notiert' if neu else 'schon notiert'} ({VT.NACHTFRAGEN}): {titel}")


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


def schluessel_wahl(w):
    """Identitaet einer Arbeit ueber Laeufe hinweg: Spur des Leitflecks bzw. Klassenname (Dedup gegen laufende Agenten/Proben, Versatz 1 Lauf)."""
    return w["paket"]["leit_spur"] if w["quelle"] == "fleck" else str(w["v"].get("klasse", "?"))


def arbeit_waehlen(pakete, vorschlaege, max_n=MAX_AGENTEN, ausser=()):
    """Methode 05.12.: Flecken-Pakete des Abweichungsfinders ZUERST (aktive, nach Schwere), Tor-Klassen nur auf freien Plaetzen.
    ausser: Schluessel, an denen schon ein Agent laeuft/eine Probe haengt (Versatz: der Fleck steht im naechsten Lauf noch, sein Fix ist erst eine Kette spaeter drin).
    -> (wahl, rest) mit Eintraegen dict(quelle='fleck', paket=...) | dict(quelle='klasse', v=...)."""
    A = [dict(quelle="fleck", paket=p) for p in pakete if not p.get("erschoepft")]
    w, r = klassen_waehlen(vorschlaege, max_n=10 ** 6)
    alle = [x for x in A + [dict(quelle="klasse", v=v) for v in w] if schluessel_wahl(x) not in set(ausser)]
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
        "Flecken im Paket: " + "; ".join(f"#{f['id']} {f['art']} z {f['mitte'][2]:.1f} S {f['schwere']} Quote {f.get('quote')} Abw {f.get('abweichung_m')} m"
                                         + (f" Tiefenprobe {f['tiefenprobe']} {f.get('tiefenprobe_versatz_m')} m" if f.get("tiefenprobe") else "")
                                          + (f" [Teilfleck {f.get('teil_nr')} von Sammelfleck {f['teil_von']}, Anteil {f.get('anteil')}, Kante {f.get('richtung_art')} "
                                             f"Richtung {f.get('richtung')}, Normale {f.get('normale')}, Kasten {f.get('kasten')}]" if f.get("teil_von") else "")
                                          for f in fl[:8]),
        *(["TEILFLECK: Der Finder hat einen Sammelfleck in Teile je Kante/Flaeche zerlegt; dieses Paket ist NUR der genannte Teil (Lage, Kasten, Kantenrichtung). "
           "Die anderen Teile sind eigene Pakete - nicht mitbearbeiten."] if any(f.get("teil_von") for f in fl) else []),
        *(["FOTO-BELEG PRUEFEN: Wolkenprobe unsicher (Fleck " + ", ".join(f"#{f['id']}" for f in fl if f.get("wolkenprobe_unsicher")) + "): "
           + "; ".join(f.get("wolkenprobe_grund") or "" for f in fl if f.get("wolkenprobe_unsicher"))[:400]
           + ". Der Fleck ist NICHT ausgeblendet; zuerst am Foto entscheiden (Doku/projekt/kanten-messen/wolke_foto_widerspruch_1213.md)."]
          if any(f.get("wolkenprobe_unsicher") for f in fl) else []),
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


# Nutzer 07.12.2026 ~23:20: "arbeite effizient ... fuer jede Aufgabe den guenstigsten Agentenmodell". Pruefen + erster Agentenversuch sonnet,
# ab dem zweiten Versuch am selben Fleck opus (Eskalation nur, wo das guenstige Modell schon gescheitert ist). Abschaltbar per Umgebung.
MODELL_PRUEFEN = os.environ.get("AUTO_MODELL_PRUEFEN", "sonnet")
MODELL_AGENT = os.environ.get("AUTO_MODELL_AGENT", "sonnet")
MODELL_ESKALATION = os.environ.get("AUTO_MODELL_ESKALATION", "opus")


def agent_modell(fruehere_versuche):
    """Guenstigstes Modell zuerst; erst nach einem gescheiterten Versuch am selben Fleck das teure."""
    return MODELL_ESKALATION if fruehere_versuche >= 1 else MODELL_AGENT


def claude(prompt, cwd, deckel, log_pfad, modell=None):
    modell = modell or MODELL_PRUEFEN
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


def konvergenz_schritt(objekt, lauf, P, abw_json=None, erwarteter_hash=None, ketten_rc=None):
    """Stufe 2b: Bilanz fortschreiben -> (pakete, eintrag). Nie still: fehlende/alte Datei steht im Protokoll, dann nur Tor-Klassen."""
    try: K = AB.fortschreiben(objekt, lauf, abw_json, erwarteter_hash=erwarteter_hash, ketten_rc=ketten_rc)
    except Exception as e: P(f"KONVERGENZ: abweichung_bilanz abgestuerzt ({type(e).__name__}: {str(e)[:200]}) - nur Tor-Klassen"); return [], dict(fehler=str(e)[:200])
    if K.get("fehler"): P(f"KONVERGENZ: {K['fehler']} - nur Tor-Klassen"); return [], K
    b, ab = K["bilanz"], K["abgleich"]
    P(f"KONVERGENZ {lauf}: Schwere {b['summe_schwere']}, Flecken {b['n_flecken']} | gegen {K['vorlauf']}: gleich {ab['gleich']}, neu {ab['neu']}, "
      f"verschwunden {ab['verschwunden']} | Messbezug {K.get('vergleichslauf') or '-'}: {K['konvergenz']} | Pakete {K['pakete_n']} ({K['pakete_aktiv']} aktiv)")
    # 05.12. (Methoden-Review Punkt 2): Urteil nur ausserhalb des Rauschbands; fehlende Satzfotos und Messgeraet-/SfM-Wechsel LAUT ins Protokoll
    P(f"KONVERGENZ {K.get('tiefenprobe') or 'TIEFENPROBE ?'}")                                    # 11.12.2026 MM79: laut, auch wenn sie fehlt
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


def auswerten(log, objekt, P, trocken=False, abw_json=None, ausser=()):
    """Stufen 1-3 fuer EINE Kette: warten bis JOB_ENDE, Bilanz/Pakete (2b), pruefen (2), waehlen (3). -> (E, wahl, rest). E['ende'] gesetzt = Runde endet hier.
    Startet KEINE Agenten (das macht schleife() erst NACH dem Start der naechsten Kette)."""
    lauf = laufname(log); E = dict(lauf=lauf, log=log, agenten=[], gemergt=[], liegen=[])
    rc = warten(log)
    if rc is None: P(f"STOP/Zeitdeckel beim Warten auf {log}"); E["ende"] = "warten"; return E, [], []
    P(f"Lauf {lauf} JOB_ENDE rc={rc}"); E["rc"] = rc
    if rc not in (0, 6):
        P(f"KONVERGENZ ausgesetzt: Kettenabbruch rc={rc}")
        E["ende"] = "kettenabbruch"
        return E, [], []
    vd = os.path.join(AUS, "laeufe", lauf); os.makedirs(vd, exist_ok=True)
    if trocken and abw_json is not None:
        pakete, K = konvergenz_schritt(objekt, lauf, P, abw_json)
    else:
        with open(log) as f:
            messungen = [m.group(1) for zeile in f
                         if (m := re.fullmatch(r"ABWEICHUNGSFINDER AUDIT SHA256 ([0-9a-f]{64})\s*", zeile))]
        if len(messungen) == 1:
            pakete, K = konvergenz_schritt(objekt, lauf, P, erwarteter_hash=messungen[0], ketten_rc=rc)
        else:
            grund = "kein eindeutiger Finder-Pruefabdruck im Kettenlog"
            P(f"KONVERGENZ ausgesetzt: {grund}")
            pakete, K = [], dict(fehler=grund)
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
        if not pakete: P(f"keine Vorschlagsdatei {vj} und keine Flecken-Pakete - Runde endet"); E["ende"] = "pruefen"; return E, [], []
        P(f"keine Vorschlagsdatei {vj} - Arbeit nur aus Flecken-Paketen")
    wahl, rest = arbeit_waehlen(pakete, V, ausser=ausser)
    n_dup = sum(1 for p in pakete if not p.get("erschoepft") and p.get("leit_spur") in set(ausser))
    P(f"{sum(1 for p in pakete if not p.get('erschoepft'))} Flecken-Pakete + {len(V)} Klassen ({n_dup} schon in Arbeit/Probe, uebersprungen), gewaehlt: "
      f"{', '.join(w['paket']['id'] if w['quelle'] == 'fleck' else w['v'].get('klasse', '?') for w in wahl) or '-'} (max {MAX_AGENTEN}), {len(rest)} warten")
    return E, wahl, rest


def plan_agenten(wahl, objekt, E, P, trocken=False):
    """Auftragsdatensaetze (Zweig, Worktree-Pfad, Auftrag) je Wahl; legt NICHTS an (Worktree + Prozess macht agent_starten). Haengt sie an E['agenten']."""
    lauf = E["lauf"]; vd = os.path.join(AUS, "laeufe", lauf); bw0 = bauweise(objekt); aus = []
    for i, w in enumerate(wahl):
        zweig = freier_zweig(f"auto-{lauf}-{i}") if not trocken else f"auto-{lauf}-{i}"; wt = wt_pfad(zweig.replace("-", "_"))
        if w["quelle"] == "fleck":
            p = w["paket"]; a = auftrag_fleck(p, objekt, lauf, bw0, wt, zweig, bilder_sichern(p, vd), E["konvergenz"]["text"] or "")
            name = f"fleck {p['id']}"
        else:
            v = w["v"]; a = auftrag(v.get("klasse", "?"), v, objekt, lauf, bw0, wt, zweig); name = v.get("klasse")
        if VERDECKT in a: raise ValueError("verdeckte Abnahmeliste darf nie in einen Auftrag")
        rec = dict(klasse=name, quelle=w["quelle"], zweig=zweig, wt=wt, log=os.path.join(vd, f"agent_{i}.log"), auftrag=a, schluessel=schluessel_wahl(w),
                   spur=(w["paket"]["leit_spur"] if w["quelle"] == "fleck" else None), aus_lauf=lauf, gestartet=False)
        E["agenten"].append(rec); aus.append(rec)
    return aus


def runde(log, objekt, P, trocken=False, abw_json=None):
    """Trockenlauf/Einzelrunde ohne Merge und Kette: auswerten + Plan. -> E (nur mit trocken=True veraendert das nichts ausser Bilanz/Bericht)."""
    E, wahl, rest = auswerten(log, objekt, P, trocken, abw_json)
    if not E.get("ende"): plan_agenten(wahl, objekt, E, P, trocken)
    return E


def agent_prozess(cmd, cwd, logpfad):
    """Der eine Prozess-Start (Test: Attrappe)."""
    return subprocess.Popen(cmd, cwd=cwd, stdout=open(logpfad, "a"), stderr=subprocess.STDOUT)


class Pool:
    """Zustand ueber die Runden (Ueberlappung): laufende Agenten, wartende Auftraege, zu probende Zweige, die gruene Integrationskopie, Ablehnungen."""
    def __init__(self, objekt):
        self.objekt = objekt; self.laufend = []; self.wartend = []; self.queue = []; self.int = None; self.liegen = []
    def in_arbeit(self):
        s = {a["schluessel"] for a in self.laufend + self.wartend + [q["a"] for q in self.queue]}
        if self.int: s |= {a["schluessel"] for a in self.int["bereit"]}
        return s
    def frei(self): return MAX_AGENTEN - len(self.laufend)


def agent_starten(a, pool, P):
    """Worktree (nur WT_WURZEL, von main) + claude -p im Hintergrund-Prozess (unser eigenes Warten/Pollen). -> True wenn gestartet."""
    rc_w, out = sh(["git", "worktree", "add", "-q", "-b", a["zweig"], a["wt"], "main"], cwd=R0)
    if rc_w: P(f"Worktree {a['wt']} nicht angelegt: {out[:200]}"); pool.liegen.append(dict(a=a, gruende=[f"Worktree nicht angelegt: {out[:120]}"], entscheiden=False)); return False
    vorher = len(AB.versuche_laden(pool.objekt).get(a["spur"], [])) if a["spur"] else 0
    if a["spur"]: AB.versuch_eintragen(pool.objekt, [a["spur"]], a["aus_lauf"])
    a["modell"] = agent_modell(vorher); P(f"Modell {a['modell']} (fruehere Versuche an diesem Fleck: {vorher})")
    cmd = [CLAUDE, "-p", a["auftrag"], "--model", a["modell"], "--permission-mode", "acceptEdits", "--allowedTools", WERKZEUGE]
    a["proc"] = agent_prozess(cmd, a["wt"], a["log"]); a["t0"] = time.time(); a["gestartet"] = True; pool.laufend.append(a)
    P(f"Agent gestartet: {a['zweig']} ({a['klasse']}) im Worktree {a['wt']}")
    return True


def agenten_fuellen(pool, P):
    """Freie Plaetze (hoechstens MAX_AGENTEN gleichzeitig) mit wartenden Auftraegen fuellen."""
    while pool.wartend and pool.frei() > 0 and not gestoppt():
        agent_starten(pool.wartend.pop(0), pool, P)


def ueberwache(pool, log, P):
    """Waehrend Kette `log` laeuft (Schritt 1): Agenten abholen (fertig -> Probe-Warteschlange), freie Plaetze fuellen, ein fertiger Zweig nach dem anderen
    in die Integrationskopie (Merge-Probe + Schnelltest nice 15). R0 bleibt unberuehrt. -> rc der Kette, None bei STOP/Zeitdeckel."""
    t_start = time.time()
    while True:
        rc = job_ende(log)
        if rc is not None: return rc
        if gestoppt() or time.time() - t_start > DECKEL["warten"]: return None
        if not pool_takt(pool, laufname(log), P): time.sleep(POLL_S)


def pool_takt(pool, lauf, P):
    """Ein Takt: fertige Agenten -> Probe-Warteschlange, freie Plaetze fuellen, EINEN Zweig proben. -> True wenn geprobt (sofort weiter)."""
    for a in list(pool.laufend):
        r = a["proc"].poll()
        if r is None and time.time() - a["t0"] > DECKEL["agent"]:
            a["proc"].terminate(); r = "Zeitdeckel"; P(f"Agent {a['zweig']} Zeitdeckel - beendet (Zweig wird trotzdem geprobt)")
        if r is not None:
            pool.laufend.remove(a); pool.queue.append(dict(a=a, versuche=a.get("versuche", 0))); P(f"Agent {a['zweig']} fertig (rc {r}) - kommt in die Merge-Probe")
    agenten_fuellen(pool, P)
    if pool.queue:
        q = pool.queue.pop(0)
        try: probe(pool, q, lauf, P)
        except Exception as e: pool.liegen.append(dict(a=q["a"], gruende=[f"Merge-Probe abgestuerzt: {type(e).__name__}: {str(e)[:160]}"], entscheiden=True)); P(f"Merge-Probe {q['a']['zweig']} ABGESTUERZT: {e}")
        return True
    return False


def auslaufen(pool, lauf, P):
    """08.12.2026: der naechste Lauf kann nicht starten (wartet auf Nutzer) -> statt Agenten zu beenden: Agenten starten/fertig arbeiten lassen und proben
    (Integrationskopie, R0 unberuehrt), bis nichts mehr zu tun ist, STOP oder Zeitdeckel. Gruene Zweige bleiben fuer den Morgen bereit (nicht gemergt)."""
    t0 = time.time(); deckel = DECKEL["agent"] + 2 * DECKEL["schnelltest"]
    P(f"AUSLAUFEN: {len(pool.laufend)} Agenten laufen, {len(pool.wartend)} warten, {len(pool.queue)} zu proben - Rechner arbeitet weiter, nichts nach main")
    while (pool.laufend or pool.queue or (pool.wartend and pool.frei() > 0)) and not gestoppt() and time.time() - t0 < deckel:
        if not pool_takt(pool, lauf, P): time.sleep(POLL_S)
    P(f"AUSLAUFEN fertig nach {int((time.time() - t0) / 60)} min: bereit (gruen geprobt, nicht gemergt) {len(pool.int['bereit']) if pool.int else 0}, liegen {len(pool.liegen)}")


def integration_anlegen(lauf):
    """Integrationskopie (Datenplatte) = main + bisher gruene Zweige; Zweig auto-int-<lauf>. Basis = main-Commit jetzt (waehrend der Kette aendert sich main nicht)."""
    iz = freier_zweig(f"auto-int-{lauf}"); iw = wt_pfad(iz)
    rc, out = sh(["git", "worktree", "add", "-q", "-b", iz, iw, "main"], cwd=R0)
    if rc: raise RuntimeError(f"Integrations-Worktree: {out[:200]}")
    return dict(iz=iz, iw=iw, basis=sh(["git", "rev-parse", "main"], cwd=R0)[1].strip(), bereit=[])


def probe(pool, q, lauf, P):
    """Merge-Probe EINES fertigen Zweigs in der Integrationskopie (Merge ohne Konflikt, Schnelltest mit nice 15, nur 'Befund-Status' darf rot sein). Gruen -> bereit
    (Merge nach main erst NACH Ende der Kette). Rot/Konflikt -> Integration zurueck, Zweig liegt (Grund). R0 wird nicht veraendert."""
    a = q["a"]; zw = a["zweig"]
    if pool.int is None: pool.int = integration_anlegen(lauf)
    I = pool.int; vor = sh(["git", "rev-parse", "HEAD"], cwd=I["iw"])[1].strip()
    ok_m, out = MB.mergen(I["iw"], zw, neu_erzeugen=False, log=P)
    if not ok_m: pool.liegen.append(dict(a=a, gruende=[f"Merge-Konflikt: {out[:200]}"], entscheiden=True)); P(f"Zweig {zw} Merge-Probe: Konflikt - {out[:160]}"); return
    rc_s, ts = job(f"auto-schnelltest-{zw}-v{q['versuche']}", SCHNELL_NICE + ["bash", "tools/schnelltest.sh"], 2000, cwd=I["iw"], deckel=DECKEL["schnelltest"])
    ok, g = merge_tor(schnelltest_urteil(ts), (True, ""))
    if ok: I["bereit"].append(a); P(f"Zweig {zw}: Merge-Probe + Schnelltest GRUEN (Merge nach Ende der laufenden Kette {lauf})"); return
    sh(["git", "reset", "-q", "--hard", vor], cwd=I["iw"])           # nur die EIGENE Integrationskopie zuruecksetzen
    pool.liegen.append(dict(a=a, gruende=g, entscheiden=True)); P(f"Zweig {zw} Merge-Probe ROT, nicht gemergt: {'; '.join(g)}")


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


def aufraeumen_nach_merge(zweig, ok, gruende, wts, P, repo=None):
    if not ok: zweig_entschieden(zweig, "; ".join(gruende) or "Merge-Tor rot", P, repo)
    for w in wts: worktree_entfernen(w, P, repo)
    wa = os.path.join(repo or R0, "tools", "worktrees_aufraeumen.sh")
    if AUFRAEUMEN and os.path.isfile(wa):
        rc, out = sh(["bash", wa], cwd=repo or R0)
        for z in out.splitlines()[:20]: P(z)


def integration_aufbauen(I, zweige, P):
    """Integrationskopie (eigene Kopie auf der Datenplatte) auf den jetzigen main zuruecksetzen und die Zweige in Probe-Reihenfolge mergen. -> (ok, Grund)."""
    sh(["git", "reset", "-q", "--hard", "main"], cwd=I["iw"])
    for z in zweige:
        ok, out = MB.mergen(I["iw"], z, neu_erzeugen=False, log=P)
        if not ok: return False, f"Merge {z} in die Integration: {out[:200]}"
    return True, ""


def _zu_meld(a, gruende, entscheiden=True): return dict(zweig=a["zweig"], klasse=a["klasse"], aus_lauf=a.get("aus_lauf"), gruende=list(gruende), entscheiden=entscheiden, a=a)


def merge_phase(pool, objekt, lauf, P):
    """Schritt 4 - NUR aufrufen, wenn die Kette `lauf` zu Ende ist (R0 darf sich aendern). Die in der Kette geprobten gruenen Zweige: Integration auf main neu aufbauen,
    Kurzkette GRUEN + Bauweise nicht schlechter (Praefix-Rueckfall bei Rot), main hat sich nicht kettenrelevant bewegt, keine uncommitteten tools-Aenderungen in R0 -> Merge
    nach main + push. Konflikt/Rot -> zurueckgestellt (hoechstens PROBE_VERSUCHE_MAX Proben) oder liegt mit Grund in zweige_entschieden. STOP -> kein Merge, laut.
    -> (gemergt, liegen): Listen von dict(zweig, klasse, aus_lauf, gruende)."""
    G = []; L = []; I = pool.int; pool.int = None
    bereit = list(I["bereit"]) if I else []
    for z in pool.liegen: L.append(_zu_meld(z["a"], z["gruende"], z.get("entscheiden", True)))
    pool.liegen = []
    zurueck = []     # (a, Grund, zaehlt) -> zurueckgestellt oder liegen
    if bereit and gestoppt():
        P(f"STOP-Datei: Merge-Phase uebersprungen, {len(bereit)} gruene Zweige bleiben liegen (nicht abgelehnt): {', '.join(a['zweig'] for a in bereit)}")
        L += [_zu_meld(a, ["STOP vor dem Merge (Merge-Probe gruen, Zweig bereit)"], entscheiden=False) for a in bereit]; bereit = []
    if bereit:
        main_head = sh(["git", "rev-parse", "main"], cwd=R0)[1].strip(); rel = MB.relevanz(R0, I["basis"], main_head)
        if rel["relevant"]:
            zurueck += [(a, f"main hat sich seit der Merge-Probe kettenrelevant geaendert ({', '.join(rel['relevant'][:3])}) - neu proben", False) for a in bereit]; bereit = []
    angenommen = []
    for k in range(len(bereit), 0, -1):
        if gestoppt(): break
        kand = bereit[:k]; ok_b, gr = integration_aufbauen(I, [a["zweig"] for a in kand], P)
        if not ok_b: P(f"Integration {k} Zweig(e): {gr}"); continue
        rc_k, tk = kurzkette_job(f"auto-kurzkette-{lauf}-k{k}", I["iw"], objekt, P, cwd=I["iw"])
        ok, g = merge_tor((True, []), kurzkette_urteil(tk), konv=None)   # Konvergenz: Urteil im naechsten vollen Lauf (Kurzkette ohne Finder)
        if ok: angenommen = kand; break
        P(f"Kurzkette fuer {k} Zweig(e) ({', '.join(a['zweig'] for a in kand)}) nicht gruen: {'; '.join(g)}" + (" - Praefix versuchen" if k > 1 else ""))
    if bereit and not angenommen and gestoppt():     # STOP mitten in den Gates: nichts gemergt, Zweige bleiben bereit (kein Versuch verbraucht, nicht abgelehnt)
        L += [_zu_meld(a, ["STOP waehrend der Merge-Phase (Merge-Probe gruen)"], entscheiden=False) for a in bereit]; bereit = []
    rest = [a for a in bereit if a not in angenommen]
    grund_rest = "Kurzkette/Integration der Kombination nicht gruen" + (f" (gruen war nur: {', '.join(a['zweig'] for a in angenommen)})" if angenommen else "")
    zurueck += [(a, grund_rest, True) for a in rest]
    if angenommen:
        if sh(["git", "status", "--porcelain", "tools"], cwd=R0)[1].strip():
            zurueck += [(a, "main hat uncommittete tools-Aenderungen - Merge verschoben", False) for a in angenommen]; angenommen = []
    if angenommen:
        # 05.12.2026 (Fall auto-1204j-1): lokale Aenderungen an erzeugten Dateien verwirft MB.mergen (Logzeile), an anderen Dateien des Merges = nicht mergen
        ok_m, out = MB.mergen(R0, I["iz"], log=P)
        if not ok_m: zurueck += [(a, f"Merge nach main: {out[:200]}", True) for a in angenommen]; angenommen = []
        else:
            sh(["git", "push", "-q", "origin", "main"], cwd=R0, deckel=300)
            for a in angenommen: G.append(_zu_meld(a, [], entscheiden=False))
            P(f"Zweige nach main gemergt + gepusht (Schnelltest in der Probe + Kurzkette gruen): {', '.join(a['zweig'] for a in angenommen)}")
    for a, grund, zaehlt in zurueck:
        v = a.get("versuche", 0) + (1 if zaehlt else 0)
        if zaehlt and v >= PROBE_VERSUCHE_MAX: L.append(_zu_meld(a, [grund, f"{v} Proben ohne Erfolg"])); P(f"Zweig {a['zweig']} liegt: {grund}")
        else: a["versuche"] = v; pool.queue.append(dict(a=a, versuche=v)); P(f"Zweig {a['zweig']} zurueckgestellt (Probe {v}/{PROBE_VERSUCHE_MAX}): {grund}")
    for m in G + L:                       # Aufraeumen nur fuer ENTSCHIEDENE Zweige (gemergt oder abgelehnt); STOP-/Worktree-Fehler-Zweige bleiben unberuehrt
        if m["entscheiden"] or not m["gruende"]: aufraeumen_nach_merge(m["zweig"], not m["gruende"], m["gruende"], [m["a"]["wt"]], P)
    if I: worktree_entfernen(I["iw"], P)
    return ([{k: v for k, v in m.items() if k != "a"} for m in G], [{k: v for k, v in m.items() if k != "a"} for m in L])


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


def kurzkette_gruen(repo):
    """Gibt es eine GRUENE Kurzkette zum HEAD von repo? (kurzkette.py sperre: Ergebnis zum Commit oder zum juengsten Vorfahren, nach dem nur Doku kam.) -> (bool, Text)."""
    rc, out = sh(["python3", "-I", os.path.join(R0, "tools", "kurzkette.py"), "sperre", repo], deckel=120)
    z = [l for l in out.splitlines() if l.startswith("KURZKETTE") or l.startswith("RUECKSCHRITT")]
    return (rc == 0 and bool(z) and z[-1].startswith("KURZKETTE gruen")), (z[-1] if z else out.strip()[-200:])[:240]


def kette_starten(objekt, n, P):
    """Voller Kettenlauf als Job auf main (Warteschlange: genau EINE Kette; job_start prueft Kurzketten-Sperre/Codestand selbst). -> Logpfad oder None."""
    name = f"kette-{objekt.split('-')[0]}-auto{time.strftime('%m%d%H%M')}"; log = os.path.join(JOBLOGS, f"{name}.log")
    py = "/media/oem/scan/venv-seg/bin/python"; gk = "tools/gesamtkette.py"   # eigene Befehlszeile enthaelt das Wort nicht (Falle kette_laeuft/pgrep)
    env = dict(os.environ, JOB_RAM_MB="11000", JOB_GPU_MB="6500")
    rc, out = sh(["bash", "tools/job_start.sh", name, log, "env", *START_ENV, py, "-I", gk, "schwab_auto", "--ziel", objekt, "--ab", "dach", "--bis", "vergleich"],
                 cwd=R0, env=env)
    if "gestartet" not in out:
        P(f"naechster Lauf nicht gestartet (wartet auf Nutzer): {out.strip()[-300:]}")
        nachtfrage(P, "voller Lauf nicht gestartet", [f"- job_start: `{out.strip()[-300:]}`", "- Agenten der letzten Runde laufen aus und werden geprobt (nichts nach main)."]); return None
    P(f"naechster Lauf gestartet: {name}"); return log


def naechster_lauf(objekt, n, P):
    """Naechste Kette SOFORT (Ueberlappung 05.12.): Kurzkette auf main nur, wenn zum aktuellen main-Commit noch keine gruene existiert (nach gruenem Gate + Fast-Forward-
    Merge oder ohne Merge ist sie da -> wiederverwendet), dann voller Lauf. -> Logpfad oder None. Duldungen werden NIE gesetzt: sperrt etwas, wartet die Schleife auf den Nutzer."""
    ok, t = kurzkette_gruen(R0)
    if ok: P(f"Kurzkette zum aktuellen main-Commit schon gruen - wiederverwendet ({t[:140]})")
    else:
        rc, tk = kurzkette_job(f"auto-kurzkette-main-{n}-{time.strftime('%m%d%H%M')}", R0, objekt, P)
        ok, g = kurzkette_urteil(tk)
        if not ok:
            P(f"naechster Lauf wartet auf Nutzer: Kurzkette main {g}")
            gz = [l.strip() for l in tk.splitlines() if re.match(r"\s*(ROT:|KURZKETTE (ROT|VERWEIGERT))", l)][:6]
            nachtfrage(P, "Kurzkette main nicht gruen", [f"- {x[:300]}" for x in (gz or [str(g)[:300]])]
                       + ["- Agenten der letzten Runde laufen aus und werden geprobt (nichts nach main)."]); return None
    return kette_starten(objekt, n, P)


def pool_beenden(pool, P, runden):
    """Ende der Schleife (STOP, Sperre, Fehler): laufende Agenten beenden (ihr Zweig bleibt, nichts wird gemergt), uebrige Zweige laut melden. Konsistenz: kein halber Merge."""
    for a in list(pool.laufend):
        try: a["proc"].terminate()
        except Exception: pass
        P(f"Agent {a['zweig']} beendet (Schleife endet) - Zweig bleibt, nicht gemergt"); pool.laufend.remove(a)
        if runden: runden[-1]["liegen"].append(dict(zweig=a["zweig"], klasse=a["klasse"], aus_lauf=a.get("aus_lauf"), gruende=["Schleife endete waehrend der Agent arbeitete"], entscheiden=False))
    rest = [q["a"] for q in pool.queue] + (pool.int["bereit"] if pool.int else [])
    for a in rest:
        P(f"Zweig {a['zweig']} nicht gemergt (Schleife endet) - bleibt liegen")
        if runden: runden[-1]["liegen"].append(dict(zweig=a["zweig"], klasse=a["klasse"], aus_lauf=a.get("aus_lauf"), gruende=["Schleife endete vor dem Merge"], entscheiden=False))
    if pool.int: P(f"Integrationskopie bleibt bestehen: {pool.int['iw']} (sauber entfernen: git worktree remove, ohne --force)")


def schleife(log, objekt, P, max_laeufe=0, trocken=False, runden=None, abw_json=None, tag=None):
    """Die Ueberlappungs-Schleife (siehe Kopfkommentar). log = Log der LAUFENDEN/zuletzt gestarteten Kette. -> runden (Liste E je Kette)."""
    runden = runden if runden is not None else []; pool = Pool(objekt); n = -1
    try:
        while True:
            n += 1
            if max_laeufe and n >= max_laeufe: break
            if gestoppt(): P("STOP-Datei - Schleife endet"); break
            if not trocken and ueberwache(pool, log, P) is None:           # Schritt 1: Agenten/Probe waehrend die Kette laeuft, R0 unberuehrt
                P(f"STOP/Zeitdeckel beim Warten auf {log} - kein Merge, keine neue Kette"); runden.append(dict(lauf=laufname(log), log=log, agenten=[], gemergt=[], liegen=[], ende="warten")); break
            E, wahl, rest = auswerten(log, objekt, P, trocken, abw_json, ausser=pool.in_arbeit()); runden.append(E)
            if E.get("ende"): break
            if trocken: plan_agenten(wahl, objekt, E, P, True); break
            gm, lg = merge_phase(pool, objekt, E["lauf"], P)               # Schritt 4: Kette ist zu Ende, jetzt darf main sich aendern
            E["gemergt"] += gm; E["liegen"] += lg
            if tag: bericht(tag, runden, objekt)
            if (max_laeufe and n + 1 >= max_laeufe) or gestoppt(): P("STOP-Datei bzw. Laufzahl erreicht - keine weitere Kette" if gestoppt() else "Laufzahl erreicht - keine weitere Kette"); break
            nxt = naechster_lauf(objekt, n, P)                              # Schritt 5: SOFORT (Kurzkette nur wenn keine gruene zum Commit)
            if not nxt:                                                     # 08.12.: nicht still enden - Agenten fuer N arbeiten trotzdem (ohne Kette N+1)
                if not gestoppt():
                    if pool.wartend: P(f"{len(pool.wartend)} Auftraege aus der Vorrunde verfallen: {', '.join(a['zweig'] for a in pool.wartend)}")
                    pool.wartend = plan_agenten(wahl, objekt, E, P); auslaufen(pool, E["lauf"], P)
                E["ende"] = "wartet auf Nutzer (naechster Lauf nicht gestartet, Nachtfrage notiert)"; break
            name = os.path.basename(nxt)[:-4] if nxt.endswith(".log") else os.path.basename(nxt); E["naechste_kette"] = name
            for g in gm: g["vor_kette"] = name
            P(f"MERGE-BUCH: vor Kette {name} gemergt: " + (", ".join(f"{g['zweig']} (aus Lauf {g.get('aus_lauf')})" for g in gm) or "nichts")
              + f" | abgelehnt/zurueckgestellt: {', '.join(l_['zweig'] for l_ in lg) or 'nichts'} | Fixes erstmals in dieser Kette (Versatz 1 Lauf)")
            if pool.wartend: P(f"{len(pool.wartend)} Auftraege aus der Vorrunde nicht gestartet (verfallen mit dem Lauf): {', '.join(a['zweig'] for a in pool.wartend)}")
            pool.wartend = [] if gestoppt() else plan_agenten(wahl, objekt, E, P)   # Schritt 6: Agenten fuer N arbeiten WAEHREND N+1
            agenten_fuellen(pool, P)
            if tag: bericht(tag, runden, objekt)
            log = nxt
    except Exception as e:
        import traceback
        P(f"SCHLEIFE ABGESTUERZT ({type(e).__name__}: {str(e)[:200]}) - Schleife endet, nichts halb gemergt; " + traceback.format_exc().strip().splitlines()[-3:][0][:200])
        if runden: runden[-1]["ende"] = "absturz"
    finally:
        pool_beenden(pool, P, runden)
        if tag: bericht(tag, runden, objekt)
    return runden


def bericht(tag, runden, objekt="schwabentor-1122"):
    p = os.path.join(AUS, f"bericht_{tag}.md"); z = [f"# Auto-Schleife {tag}", "", "## Fehlerliste zuerst"]
    for k, E in enumerate(runden):
        kv = E.get("konvergenz") or {}
        if kv.get("ok") is False:
            vor = [g["zweig"] for g in (runden[k - 1].get("gemergt", []) if k else [])]
            z.append(f"- Lauf {E['lauf']}: {kv.get('text')} - vor DIESER Kette gemergt (Fix erstmals in diesem Lauf, Versatz 1 Lauf): {', '.join(vor) or 'nichts (Ursache ausserhalb der Schleife)'}")
        if kv.get("ok") is None and kv.get("text"): z.append(f"- Lauf {E['lauf']}: Konvergenz ohne Urteil: {kv['text']}")
        if kv.get("erschoepft"): z.append(f"- Lauf {E['lauf']}: Flecken-Pakete erschoepft (2 Laeufe mit Agent, Fleck bleibt -> Methode wechseln/Nutzer): {', '.join(kv['erschoepft'])}")
        for l in E.get("liegen", []): z.append(f"- Lauf {E['lauf']}: Zweig {l['zweig']} ({l['klasse']}) NICHT gemergt: {'; '.join(l['gruende'])}")
        if E.get("ende"): z.append(f"- Lauf {E.get('lauf')}: Runde endete bei '{E['ende']}'")
    z += ["", "## Gemergt (Konvergenz prueft die ERSTE Kette, die den Zweig enthaelt)"] + [f"- {g['zweig']} ({g['klasse']}) aus Lauf {g.get('aus_lauf', '?')}, gemergt vor Kette {g.get('vor_kette', '?')}"
                                                                                      for E in runden for g in E.get("gemergt", [])]
    z += ["", "## Merge-Buch (welche Zweige in welcher Kette stecken; Agenten arbeiten WAEHREND der Folgekette, gemergt wird nach deren Ende)"]
    for k, E in enumerate(runden):
        drin = [g["zweig"] for g in (runden[k - 1].get("gemergt", []) if k else [])]
        z.append(f"- Kette {E['lauf']} enthaelt neu: {', '.join(drin) or 'nichts'}; danach gemergt vor Kette {E.get('naechste_kette', '-')}: {', '.join(g['zweig'] for g in E.get('gemergt', [])) or 'nichts'}")
    z += ["", "## Konvergenzverlauf (Abweichungsfinder, Summe Schwere; tools/abweichung_bilanz.py)", AB.verlauf_text(objekt)]
    z += ["", "## Laeufe"] + [f"- {E['lauf']} rc={E.get('rc')} Log {E['log']}, Auswertung {AUS}/laeufe/{E['lauf']}/auswertung.md, Agenten: "
                              f"{', '.join(a_['quelle'] + ':' + str(a_['klasse']) + ('' if a_.get('gestartet', True) else ' (nicht gestartet)') for a_ in E.get('agenten', [])) or '-'}" for E in runden]
    open(p, "w").write("\n".join(z) + "\n"); return p


def letzter_kettenlog(objekt):
    L = [p for p in glob.glob(os.path.join(JOBLOGS, f"kette-{objekt.split('-')[0]}-*.log")) if "_abgebrochen" not in p and not p.endswith(".notaus")]
    return max(L, key=os.path.getmtime) if L else None


def bereit(objekt, P=print):
    """NUR LESEN (08.12.2026): Was fehlt, damit der Nutzer die Schleife mit EINEM Befehl scharf stellt? -> rc 0 bereit, 3 nicht bereit."""
    B, I = [], []
    if gestoppt():
        try: seit = open(stop_pfad()).read().strip()
        except OSError: seit = "?"
        B.append(f"STOP-Datei {stop_pfad()} (seit {seit}) - der Startbefehl unten entfernt sie")
    log = letzter_kettenlog(objekt)
    if not log: B.append(f"kein Kettenlog {JOBLOGS}/kette-{objekt.split('-')[0]}-*.log - die Schleife startet an einer Kette (erst einen vollen Lauf)")
    else: I.append(f"Start-Log: {log} ({'fertig, JOB_ENDE rc ' + str(job_ende(log)) if job_ende(log) is not None else 'laeuft noch'})")
    rc_s, out = sh(["python3", "-I", os.path.join(R0, "tools", "kurzkette.py"), "sperre", R0], deckel=180)
    z = [l for l in out.splitlines() if l.startswith(("KURZKETTE", "RUECKSCHRITT", "LANGLAUF"))]
    if "RUECKSCHRITT-SPERRE" in out:
        n = len([l for l in out.splitlines() if l.startswith("- TOR")])
        B.append(f"RUECKSCHRITT-SPERRE auf main (rc {rc_s}): {n} Tor-Befund(e) ohne Entscheidung - kein voller Lauf startet (job_start Exit 7). "
                 "Je Befund: gebaut/widerlegt mit Beleg (Agent) oder Nutzer-Duldung mit Zitat. Liste: python3 -I tools/kurzkette.py sperre " + R0)
    elif not (rc_s == 0 and z and z[-1].startswith("KURZKETTE gruen")):
        I.append(f"keine gruene Kurzkette zum main-Commit ({(z[-1] if z else out.strip()[-160:])[:160]}): die Schleife startet zuerst eine - ROT -> Nachtfrage + Auslaufen")
    else: I.append(f"Kurzkette main gruen: {z[-1][:120]}")
    rc_v, ov = sh(["python3", "-I", os.path.join(T, "vorab_tor.py"), "pruefen", "--art", "kurzkette", "--ziel", objekt], deckel=300)
    if rc_v == 6: B.append("Platz: " + next((l for l in ov.splitlines() if l.startswith("VORAB VERWEIGERT")), "Kurzkette haette keinen Platz")[:240]
                           + " (Kandidaten: python3 -I tools/vorab_tor.py kandidaten)")
    if not shutil.which(CLAUDE): B.append(f"Befehl '{CLAUDE}' nicht gefunden (Agenten laufen als claude -p)")
    for x in I: P("  info  " + x)
    for x in B: P("  FEHLT " + x)
    befehl = (f"N=auto-schleife-$(date +%m%d%H%M); rm -f {stop_pfad()} && JOB_RAM_MB=1500 bash tools/job_start.sh $N {JOBLOGS}/$N.log "
              f"python3 -I tools/auto_schleife.py lauf --log auto --objekt {objekt}")
    harte = [b for b in B if not b.startswith("STOP-Datei")]
    P(("AUTO-SCHLEIFE BEREIT" if not harte else f"AUTO-SCHLEIFE NICHT BEREIT ({len(harte)} Blocker ausser STOP)") + f" - EIN Befehl (Nutzer, im Repo): {befehl}")
    return 0 if not harte else 3


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["lauf", "stop", "bereit"]); ap.add_argument("--log")
    ap.add_argument("--objekt", default="schwabentor-1122"); ap.add_argument("--max_laeufe", type=int, default=0, help="0 = unbegrenzt (Nutzer 04.12.: kein Nachtdeckel), Ende nur per STOP-Datei oder Sperre"); ap.add_argument("--trocken", action="store_true")
    a = ap.parse_args(argv)
    os.makedirs(AUS, exist_ok=True)
    if a.modus == "stop": open(stop_pfad(), "w").write(time.strftime("%Y-%m-%d %H:%M:%S")); print("STOP gesetzt:", stop_pfad()); return 0
    if a.modus == "bereit": return bereit(a.objekt)
    if a.log == "auto": a.log = letzter_kettenlog(a.objekt); print("Start-Log (auto):", a.log)
    if not a.log: print("--log <kettenlog> fehlt"); return 2
    tag = time.strftime("%Y%m%d_%H%M"); P = Prot(tag)
    runden = schleife(a.log, a.objekt, P, a.max_laeufe, a.trocken, tag=tag)
    print("BERICHT:", bericht(tag, runden, a.objekt)); return 0


if __name__ == "__main__":
    sys.exit(main())
