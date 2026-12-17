#!/usr/bin/env python3
"""bauteil_schleife.py - SCHNELLE BAUTEIL-SCHLEIFE (TEILBAU): ein Bauteil neu messen + bauen + Detailbild + Bestand-Tor seiner Zone + Handvergleich-Zeile,
auf den EINGEFRORENEN Ergebnissen des letzten vollen Kettenlaufs, in einem EIGENEN Ausgabeordner (25.11.2026).
Verwandt/Vorlaeufer: tools/gesamtkette.py (fuehrt die Stufen selbst aus: --teilbau PLAN, nichts dupliziert), tools/ketten_probelauf.sh + tools/ketten_probe.py
(ganze Kette in einer KOPIE), tools/code_stand.py (Stand-Schluessel der Erzeuger), tools/teile_abstand.py (je Bauteil einzeln bauen), bauteile.zwischenstand
(Generator-Zwischenspeicher), tools/ebenen_schleife.py / tools/koerper_schleife.py (Schleifen je Bauteilart ohne Kettenlauf).

WARUM (Kette kette-schwabentor-null-1122zd, `gesamtkette.py ... --ab bauen`): 248 min je Lauf, davon nur 39 min in den 48 Stufen bauplan_*/bauen_*; der Rest
(seiten_luecken 68, bestand_tor 42, fassaden_kette 40, konvergenz 22 min ...) aendert sich nicht, wenn nur der Code EINES Bauteils geaendert wurde. Eine
Rueckmeldung alle 4 h buendelte viele Fixes ohne Zuordnung. Der Handbau kam weit, weil er je Bauteil in Minuten mass, baute und das Bild ansah.

  bauteil_schleife.py liste
  bauteil_schleife.py einfrieren <ziel> [--repo REPO] [--wurzel W]       nach einem VOLLEN Lauf (CPU, Kopie ~1,5 GB, ~1 min) -> W/<ziel>/stand_<laufstart>/
  bauteil_schleife.py fortschreiben <ziel> <kurz_dir> [--stand BASIS] [--wurzel W]   12.12.: BEENDETE Kurzkette -> neuer Stand W/<ziel>/stand_<zeit>/ (Kopf fortschreiben())
  bauteil_schleife.py plan <ziel> <bauteil> [--stand DIR] [--wurzel W]   Stufen, Guard, erwartete Dauer (SCHAETZUNG aus den Stufenzeiten des Standes); schreibt nichts
  bauteil_schleife.py lauf <ziel> <bauteil> [--stand DIR] [--wurzel W]   Teilbau (als Job, Skill langer-job) -> W/<ziel>/teil_<bauteil>_<zeit>/
  bauteil_schleife.py naechste <ziel> [--datei F]                         RUECKKOPPLUNG (29.11.): Auftrag aus modelle/<ziel>/audit/naechste_runde.json (eine Rueckprojektion)
  bauteil_schleife.py lauf <ziel> naechste [...]                          Teilbau der ersten Familie dieser Liste
  bauteil_schleife.py pruefen <stand>                                     HUELLE (29.11.): "Stand ist geschlossen" (rc 0) oder Liste der Aussenverweise (rc 5); schreibt nichts
  bauteil_schleife.py schliessen <stand> [--trocken] [--heutige_lage]     alten Stand nachtraeglich schliessen (tools/stand_huelle.py); --trocken = nur zeigen
Standard W = /media/oem/rcdaten/rc-park_teilbau (gross, nie Root). <bauteil> = Name aus hand_vergleich (galerie, uhr, tor, ...; `liste`).

ABLAUF lauf: Stand (Objektordner modelle/<ziel>, Generator-Rumpf, STL, Datenordner fassade/fassade_fein/kanten/ebenen/bauplan, Kettenbericht) -> Kopie in den
Ausgabeordner; dort repo/ = Ueberlagerung des Repos (tools -> Code DIESES Arbeitsbaums, modelle/<ziel> = Kopie, Rest Verknuepfungen) und daten/ (Kopie; pipe und
fotos nur verknuepft, nur gelesen). Dann `repo/tools/gesamtkette.py --teilbau plan.json`: nur die Mess-Stufen dieses Bauteils (FAMILIEN) laufen, alle anderen Stufen
geben das rc des eingefrorenen Laufs zurueck (keine Rechnung, Belege nur auf Existenz, nie beiseite), Bau nur wenn seit dem letzten Bau eine Stufe gerechnet hat
(mindestens einmal), danach neben_details --nur <zonen>, bestand_tor --nur_zonen <zonen> --teilbau (schreibt den Bestand NIE fort), hand_vergleich.
Ergebnis: <aus>/TEILBAU.txt + teilbau_ergebnis.json, Zeile "TEILBAU - kein Ersatz fuer den vollen Lauf"; Detailbilder repo/modelle/<ziel>/audit/neben_detail_<zone>.jpg.

GUARD (Stand-Mechanik tools/code_stand.py, keine zweite): einfrieren schreibt je Stufe des vollen Laufs (Gruppen kanten..bauplan = was ein Lauf `--ab bauen` neu
rechnet; sfm/tore/dach haengen nach der Kettenregel nur an Eingaben) den CODE-STAND ihrer Werkzeuge - aus dem Repo des Laufs, nur wenn keine der Dateien nach dem
Laufstart geaendert wurde (sonst 'unbekannt'); hat gesamtkette den Stand BEIM STUFENSTART aufgezeichnet (code_stand_fein, seit 25.11.), gilt dieser.
Immer code_stand fein (seit 26.11. ERREICHBARKEIT, code_stand.py Kopf): es zaehlt nur der Code, den die Stufe ALS PROGRAMM erreicht - __main__-Bloecke von
Hilfsmodulen und Funktionen, die nur der Generator beim Bau aufruft (fassaden_kette.anbauen -> relief_einsatz.koerper, bauteile, nischen_fenster), nicht;
per Unterprozess gestartete Werkzeuge (relief_einsatz.py, steine_aus_foto.py, ...) dafuer mit; nicht beweisbare Nutzung -> ganze Datei. Je Datei ein
Fingerabdruck (code_stand_teile) -> der Grund nennt die geaenderten Dateien. lauf/plan rechnet den CODE-STAND mit dem Code dieses Arbeitsbaums neu: weicht er ab (oder unbekannt), ist die
eingefrorene Ausgabe dieser Stufe veraltet -> Gruppe kanten/fototor/fenster/bauplan: wird im Teilbau mitgerechnet ('nachgezogen', Dauer steht im Plan);
Gruppe fassaden (NICHT_TEILBAR: schreibt ins SfM-Netz pipe/openmvs und loescht die Mono-Reliefs vor dem Neurechnen): VERWEIGERT (rc 2) mit Grund, voller Lauf noetig.
Bau-Bausteine (Tuer/Fenster/Relief-Koerper/Gewaende) laufen im Generator - jeder Teilbau baut neu, ihre Aenderung macht keinen Stand veraltet.
Ebenso verweigert: fehlende eingefrorene Eingabe, letzter Lauf ohne Ergebnis/abgebrochen, Kette laeuft gerade fuer dieses Objekt, zu wenig Platz.
HUELLE (29.11.2026, stand_20261129_032940: ebenen.json zeigte auf die LIVE-sweep.npz, Lauf 1129b ueberschrieb sie, Pod fehlten sie): einfrieren schreibt alle
Verweise in json/npz des Standes, die in die kopierten Quellen (Datenordner-Teile DATEN_KOPIE, modelle/<ziel>, Generator, STL) zeigen, auf die Kopie um, kopiert
sonstige Aussendateien nach <stand>/aussen/ (Grenze stand_huelle.AUSSEN_MAX_ANTEIL) bzw. haelt zu grosse/Fotos/Ordner per Fingerabdruck fest (aussen.json);
eine Aussendatei, die NACH dem Laufende geaendert wurde, wird nicht uebernommen (laute Zeile); nicht schliessbar (unlesbare json/npz) = verweigert. lauf verweigert einen nicht geschlossenen Stand (pruefen) und schreibt in
der Teilbau-Kopie die Stand-Pfade auf die Kopie um (ein Teilbau liest/schreibt nie im Stand oder im Live-Ordner).
Exit: 0 Teilbau gelaufen (Urteil im Ergebnis), 2 verweigert (Guard), 3 Aufruf, 4 Teilbau-Kette mit Fehler, 5 pruefen: Stand nicht geschlossen.
"""
import os, sys, re, ast, json, glob, time, shutil, subprocess

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T)
sys.path.insert(0, T)
from code_stand import stand_und_teile, teile_unterschied, erreichbar
import stand_huelle as SH

WURZEL = os.environ.get("RCPARK_TEILBAU_WURZEL", "/media/oem/rcdaten/rc-park_teilbau")
DATEN = "/media/oem/scan/rc-park_daten"
PY = "/media/oem/scan/venv-seg/bin/python"
STUFEN_GRUPPEN = ["bauen", "kanten", "fototor", "fassaden", "fenster", "bauplan"]      # Reihenfolge wie gesamtkette.STUFEN; was ein Lauf --ab bauen neu rechnet
GUARD_GRUPPEN = ("kanten", "fototor", "fassaden", "fenster", "bauplan")                # deren eingefrorene Ausgaben der Guard gegen den Code-Stand prueft
TEIL_GRUPPEN = ("kanten", "fototor", "fenster", "bauplan")                              # im Teilbau ausfuehrbar (fassaden nicht teilbar, siehe Kopf)
NICHT_TEILBAR = {"fassaden": "fassaden_netz schreibt den Netzausschnitt ins SfM-Netz pipe/openmvs (im Teilbau nur verknuepft, gehoert dem vollen Lauf), "
                             "mono_* loeschen die Mono-Reliefs vor dem Neurechnen, fassaden_kette braucht ~50 min GPU (Lauf 1122zi2: 3066 s)"}
IMMER = ("hand_vergleich", "neben_details", "bestand_tor", "bauen_teilbau", "bauweise_bilanz")   # laufen in jedem Teilbau (30.11.: + Bauweise-Bilanz)
IMMER_PRAEFIX = ("generator_erneuern",)
DATEN_KOPIE = ("fassade", "fassade_fein", "kanten", "ebenen", "bauplan", "messkoerper.stl", "gesamtkette_bericht.json")
DATEN_VERKNUEPFT = ("pipe", "fotos", "video_frames")                                    # nur gelesen
HINWEIS = "TEILBAU - kein Ersatz fuer den vollen Lauf"

# FAMILIEN je Bauteilart (Namen = Bauteile von tools/hand_vergleich.py, keine Objektnamen): Mess-Stufen der Kette (Name in tools/gesamtkette.py, '*' = Praefix) und
# Zonen-Praefixe der Erkennung (tools/neben_details.py / bestand_tor.py). Jede Familie beginnt bei der Stufe, die ihre Bauliste NEU schreibt (Folgestufen
# aendern sie an Ort und Stelle - ohne Neuschreiben wuerden sie eine schon bearbeitete Liste ein zweites Mal bearbeiten).
# FOLGE: misst das GEBAUTE Modell und korrigiert es im letzten Bau (bauteile.hoehen_aus_json) - ein eingefrorener Wert stammt vom alten Modell; laeuft darum in
# jeder Familie mit (wie im vollen Lauf nach dem Bau des Bauplans), kostet ~10 s + einen Bau.
FOLGE_STUFEN = ["bauplan_hoehen"]
_NACHBAU = ("bauplan_koerper_schleife", "bauplan_rund_umriss", "bauplan_rund_huelle", "bauplan_spitze_umriss", "bauplan_traufe_foto", "bauplan_dachflaeche_foto", "bauplan_dach_punkte", "bauplan_vorbau_fototor")
_VORBAU = ["bauplan_sweep_f*", "bauplan_vorbauten", "bauplan_ebenen", "bauplan_ebenen_masse", "bauplan_galerie_punkte", "bauplan_vorbau_beleg", "bauplan_vorbau_fototor"]
_TOR = ["oeffnungen_bogen", "oeffnungen_durchfahrt", "bauplan_oeffnungen_wandbild", "bauplan_oeffnungen_durchfahrt", "bauplan_durchfahrt_innen", "bauplan_bogen_gewaende"]
FAMILIEN = {
    "galerie": dict(stufen=_VORBAU, zonen=["vorbau_"]),
    "vordach": dict(stufen=_VORBAU + ["bauplan_vordach_profil"], zonen=["vordach_", "vorbau_"]),
    "uhr": dict(stufen=["bauplan_uhren", "bauplan_uhren_variante"], zonen=["uhr_"]),      # 29.11.: + Rueckprojektions-Tor Raster/Vektor (tools/uhr_variante.py)
    "tor": dict(stufen=_TOR, zonen=["oeffnung_"]),
    "tor_durchfahrt": dict(stufen=_TOR, zonen=["oeffnung_"]),
    "rundbogenfenster": dict(stufen=["fenster_bauen_liste", "bauplan_fenster_tiefe", "bauplan_nischen_fenster", "bauplan_schlitze", "bauplan_loch_gewaende", "bauplan_oeffnung_bauart",
                                     "bauplan_laibung", "bauplan_sohlbank", "bauplan_gewaende_vorderseite", "bauplan_fenster_form_tor", "bauplan_zylinder_oeffnungen"], zonen=["fenster_"]),   # 02.12. KET51: Tuer auf dem Rundkoerper
    "laterne": dict(stufen=["bauplan_spitze_umriss", "bauplan_laterne_foto"], zonen=["laterne", "spitze"]),
    "zeltdach_ueberstand": dict(stufen=["bauplan_traufe_foto", "bauplan_dachflaeche_foto", "bauplan_dach_punkte"], zonen=["dachflaeche", "traufe", "traufkasten"]),   # 29.11.: ohne Zonen kein Detailbild/Bestand-Urteil im Teilbau (PROOF R1 Runde 3)
    "treppenturm": dict(stufen=["bauplan_koerper_schleife", "bauplan_rund_umriss", "bauplan_rund_huelle", "bauplan_zylinder_schlitze"], zonen=["rund"]),   # 09.12. TOR72: Schlitzfenster im Schaft
    "umgang": dict(stufen=["bauplan_umgang"], zonen=["umgang"]),
    "eckquader": dict(stufen=["bauplan_ortsteine"], zonen=["ortsteine"]),
    "linien": dict(stufen=["bauplan_linien"], zonen=["linien_"]),
    "turmkoerper": dict(stufen=["bauplan_wandlage", "bauplan_dach_punkte", "bauplan_turm_massliste", "bauplan_traufband_kanten", "bauplan_turm_massliste_stirn"], zonen=["dachflaeche", "traufe", "traufkasten", "wand_", "linien_"]),   # 30.11.: Turmkoerper V3-Rezept (tools/turm_vektor.py)
}


class Verweigert(Exception):
    pass


# ------------------------------------------------------------------ Stufenkarte aus tools/gesamtkette.py (Syntaxbaum, kein Handverzeichnis)
def _name_von(k):
    """Stufenname aus dem 2. Argument von lauf()/bauen(): Konstante -> 'x'; f"x{i}" oder "x" + y -> 'x*'; sonst None."""
    if isinstance(k, ast.Constant) and isinstance(k.value, str): return k.value
    if isinstance(k, ast.JoinedStr) and k.values and isinstance(k.values[0], ast.Constant): return k.values[0].value + "*"
    if isinstance(k, ast.BinOp) and isinstance(k.left, ast.Constant) and isinstance(k.left.value, str): return k.left.value + "*"
    return None


def stufen_karte(quelltext):
    """{stufenname: dict(gruppe, werkzeuge)} fuer jeden lauf()/bauen()-Aufruf in gesamtkette.py. Gruppe = erstes dran("X") im naechsten umgebenden if;
    Werkzeuge = 'tools/<x>.py|.sh'-Konstanten im Befehl (bauen() -> bauen_abnehmen.sh)."""
    baum = ast.parse(quelltext); karte = {}

    def dran_von(test):
        for k in ast.walk(test):
            if isinstance(k, ast.Call) and isinstance(k.func, ast.Name) and k.func.id == "dran" and k.args and isinstance(k.args[0], ast.Constant): return k.args[0].value
        return None

    def gehe(k, gruppe):
        if isinstance(k, ast.If):
            g = dran_von(k.test) or gruppe
            gehe(k.test, gruppe)
            for c in k.body: gehe(c, g)
            for c in k.orelse: gehe(c, gruppe)
            return
        if isinstance(k, ast.Call) and isinstance(k.func, ast.Name) and k.func.id in ("lauf", "bauen") and len(k.args) >= 2:
            n = _name_von(k.args[1])
            if n:
                w = ["bauen_abnehmen.sh"] if k.func.id == "bauen" else sorted({os.path.basename(c.value) for c in ast.walk(k.args[2]) if isinstance(c, ast.Constant) and isinstance(c.value, str)
                                                                               and re.fullmatch(r"tools/\w+\.(py|sh)", c.value)}) if len(k.args) > 2 else []
                e = karte.setdefault(n, dict(gruppe=gruppe, werkzeuge=[]))
                e["werkzeuge"] = sorted(set(e["werkzeuge"]) | set(w))
                if e["gruppe"] is None: e["gruppe"] = gruppe
        for c in ast.iter_child_nodes(k): gehe(c, gruppe)

    gehe(baum, None)
    return karte


def karte_eintrag(karte, name):
    """Eintrag zu einem konkreten Stufennamen (exakt, sonst laengster passender Praefix 'x*')."""
    if name in karte: return karte[name]
    p = [k for k in karte if k.endswith("*") and name.startswith(k[:-1])]
    return karte[max(p, key=len)] if p else None


def passt(name, muster):
    """Stufenname gegen Familienmuster ('x' exakt, 'x*' Praefix)."""
    return any(name == m or (m.endswith("*") and name.startswith(m[:-1])) for m in muster)


# ------------------------------------------------------------------ Folgestufen mit gleicher Ausgabe (TOR103, 06.12.2026)
SPUR_NAME = "stufen_spur.jsonl"       # Datei-Spur je Stufe eines vollen Laufs mit RCPARK_STUFEN_SPUR=1 (tools/datei_spur.py, tools/stufen_graph.py)


def spur_pfad(stand_dir, ziel):
    """Spur des Standes, sonst die des Live-Datenordners (Schreibmengen je Stufe haengen am Code, nicht am Lauf). None = keine."""
    for p in (os.path.join(stand_dir, "daten", SPUR_NAME), os.path.join(DATEN, ziel, SPUR_NAME)):
        if os.path.exists(p): return p
    return None


def spur_laden(pfad):
    """-> {stufe: dict(ausgaben=[..], eingaben=[..])} aus dem JUENGSTEN Eintrag je Stufe (Ausgaben + Geloeschtes; Eingaben = Inhalt gelesen, datei_spur)."""
    D = {}
    for z in open(pfad, errors="replace"):
        try: e = json.loads(z)
        except ValueError: continue
        if e.get("stufe"): D[e["stufe"]] = dict(ausgaben=list(e.get("ausgaben") or []) + list(e.get("geloescht") or []), eingaben=list(e.get("eingaben") or []))
    return D


def folgestufen_schreibend(reihe, laufen, spur, teilbar):
    """VERLORENE ANREICHERUNG im Teilbau (TOR103): eine laufende Stufe A schreibt Datei F frisch; eine SPAETERE eingefrorene Stufe B schreibt ebenfalls F
    (reichert in place an, z. B. bauplan_bogen_gewaende -> audit/oeffnungen_auto.json). Laeuft A ohne B, ist Bs Beitrag weg (Mischzustand). Darum laeuft B mit
    (transitiv). Reine LESER von F bleiben im Teilbau eingefroren (veraltet = Sache des vollen Laufs, sonst zieht objekt.json/STL die halbe Kette nach);
    die Kurzkette zieht sie dagegen mit (folgestufen(lesend=True), 07.12.2026 TOR124).
    reihe = Stufen in Kettenreihenfolge, laufen = Menge, spur = spur_laden(), teilbar(n) -> bool.
    -> ({stufe: grund}, [spaetere teilbare Stufen ohne Spur-Eintrag - Schreibmenge unbekannt])."""
    F = folgestufen(reihe, laufen, spur, teilbar)
    return F["mitgezogen"], F["unbekannt"]


def folgestufen(reihe, laufen, spur, teilbar, lesend=False, melden=lambda n: False):
    """Ein Durchgang in Kettenreihenfolge ueber die Datei-Spur. Spaetere eingefrorene Stufe n laeuft mit, wenn sie
      WAW (TOR103): eine Datei schreibt, die eine laufende Stufe vor ihr schreibt -> 'mitgezogen' {n: 'schreibt F wie die laufende Stufe X ...'};
      RAW (lesend=True, 07.12.2026 TOR124: bauplan_vorbauten neu, Leser bauplan_vordach_profil eingefroren -> vordach_profil.json alt, STL-Vordach flach):
          eine Datei LIEST (spur 'eingaben' = Inhalt gelesen), die eine laufende Stufe vor ihr schreibt -> 'gelesen' {n: 'liest F von X ...'}.
    Beides transitiv (die Ausgaben einer mitlaufenden Stufe zaehlen wie die der laufenden). Nicht teilbare Leser laufen nicht: melden(n) True ->
    'nicht_geprueft' [(n, grund)] (laut, z. B. Gruppe fassaden). Stufen ohne Spur-Eintrag -> 'unbekannt' (teilbare). Im Teilbau ist der Inhalt von F nach einer
    laufenden Stufe deren NEUE Ausgabe (eingefrorene Schreiber laufen nicht) - darum zaehlt jeder laufende Schreiber vor n, nicht nur der letzte.
    -> dict(mitgezogen, gelesen, nicht_geprueft, unbekannt)."""
    lauf = set(laufen); mit = {}; gel = {}; ng = []; unbekannt = []; schreibt = {}
    erste = min((i for i, n in enumerate(reihe) if n in lauf), default=len(reihe))
    for i, n in enumerate(reihe):
        if n not in lauf and i >= erste:
            tb = teilbar(n)
            if n not in spur:
                if tb: unbekannt.append(n)
                continue
            x = sorted(f for f in spur[n].get("ausgaben", []) if f in schreibt) if tb else []
            r = sorted(f for f in spur[n].get("eingaben", []) if f in schreibt) if lesend else []
            if x:
                lauf.add(n); mit[n] = f"schreibt {x[0]} wie die laufende Stufe {schreibt[x[0]]} (Beitrag ginge verloren)" + (f" +{len(x) - 1} Dateien" if len(x) > 1 else "")
            elif r:
                grund = f"liest {r[0]} von {schreibt[r[0]]}" + (f" +{len(r) - 1} Dateien" if len(r) > 1 else "")
                if tb: lauf.add(n); gel[n] = grund
                elif melden(n): ng.append((n, grund))
        if n in lauf:
            for f in (spur.get(n) or {}).get("ausgaben", []): schreibt.setdefault(f, n)
    return dict(mitgezogen=mit, gelesen=gel, nicht_geprueft=ng, unbekannt=unbekannt)


# ------------------------------------------------------------------ Stand des vollen Laufs
def letzter_voller_lauf(B):
    """Index des LAUF_START des letzten VOLLEN Laufs (kein Teilbau/Teillauf) und dessen Ergebnis; Verweigert, wenn er nicht sauber zu Ende lief."""
    S = B.get("schritte") or []; E = B.get("lauf_ergebnis") or {}
    st = [i for i, e in enumerate(S) if e.get("stufe") == "LAUF_START" and not e.get("teilbau")]
    if not st: raise Verweigert("Kettenbericht ohne LAUF_START - kein voller Lauf")
    i0 = st[-1]
    if not E.get("zeit") or E["zeit"] < S[i0].get("zeit", ""): raise Verweigert(f"letzter Lauf (Start {S[i0].get('zeit')}) ohne Ergebnis - laeuft noch oder abgebrochen; nach dem Laufende einfrieren")
    if E.get("abbruch"): raise Verweigert(f"letzter Lauf abgebrochen: {E['abbruch'][:200]}")
    return i0, E


def stufen_des_laufs(B, i0):
    """{stufe: dict(rc, sekunden)} der im Lauf ab i0 wirklich GESTARTETEN Stufen (Eintraege mit rc und sekunden; letzte Ausfuehrung zaehlt)."""
    out = {}
    for e in (B.get("schritte") or [])[i0 + 1:]:
        if e.get("stufe") == "LAUF_START": break
        if "rc" in e and "sekunden" in e and not e.get("eingefroren"):
            out[e["stufe"]] = dict(rc=e["rc"], sekunden=e["sekunden"], **{k: e[k] for k in ("werkzeuge_lauf", "code_stand_fein", "code_stand_teile") if k in e})
    return out


def kette_laeuft(ziel):
    """True, wenn gerade eine gesamtkette.py fuer dieses Ziel laeuft (ohne pkill-Muster, nur lesen)."""
    try: r = subprocess.run(["pgrep", "-af", "gesamtkette[.]py"], capture_output=True, text=True).stdout
    except OSError: return False
    return any(re.search(r"--ziel[ =]" + re.escape(ziel) + r"(\s|$)", z) and "--teilbau" not in z for z in r.splitlines())


def _repo_des_objekts(ziel, repo=None):
    """Repo, in dem der volle Lauf den Objektordner schrieb: --repo, sonst dieses Repo oder der Haupt-Arbeitsbaum (git common dir)."""
    kand = [repo] if repo else [ROOT]
    if not repo:
        try: kand.append(os.path.dirname(os.path.abspath(subprocess.run(["git", "-C", ROOT, "rev-parse", "--git-common-dir"], capture_output=True, text=True).stdout.strip())))
        except OSError: pass
    for r in kand:
        if r and os.path.exists(os.path.join(r, "modelle", ziel, "objekt.json")) and os.path.isdir(os.path.join(r, "modelle", ziel, "audit")): return os.path.abspath(r)
    raise Verweigert(f"kein Objektordner modelle/{ziel} mit audit/ in {kand}")


def _platz(pfad, noetig_b, reserve_gb=None):
    # 29.11.2026: Mindestplatz 15 GB gilt fuer die interne SSD (CLAUDE.md); auf dem Mess-Pod (Pod-Platte 40 GB, geteilt) per RCPARK_TEILBAU_RESERVE_GB kleiner
    reserve_gb = float(os.environ.get("RCPARK_TEILBAU_RESERVE_GB", "15")) if reserve_gb is None else reserve_gb
    os.makedirs(pfad, exist_ok=True); frei = shutil.disk_usage(pfad).free
    if frei < noetig_b + reserve_gb * 2 ** 30: raise Verweigert(f"zu wenig Platz auf {pfad}: frei {frei / 2 ** 30:.1f} GB < {noetig_b / 2 ** 30:.1f} GB + {reserve_gb} GB Mindestplatz")


def _groesse(p):
    if os.path.islink(p): return 0
    if os.path.isfile(p): return os.path.getsize(p)
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(p) for f in fs if not os.path.islink(os.path.join(d, f)))


OBJ_VERKNUEPFT = ("sfm",)   # Eintraege des Stand-Objektordners, die die Teilbau-Kopie nur VERKNUEPFT (gross, nur gelesen: dichte Wolke)


def _kopie(q, z, verknuepft=()):
    """Datei/Ordner kopieren (Verknuepfungen bleiben Verknuepfungen); Eintraege in 'verknuepft' (Namen erster Ebene) nur verknuepfen."""
    if os.path.isdir(q) and not os.path.islink(q):
        os.makedirs(z, exist_ok=True)
        for n in os.listdir(q):
            if n in verknuepft: os.symlink(os.path.realpath(os.path.join(q, n)), os.path.join(z, n))
            elif os.path.isdir(os.path.join(q, n)) and not os.path.islink(os.path.join(q, n)): shutil.copytree(os.path.join(q, n), os.path.join(z, n), symlinks=True)
            else: shutil.copy2(os.path.join(q, n), os.path.join(z, n), follow_symlinks=False)
    else: shutil.copy2(q, z, follow_symlinks=False)


def verknuepft_im_stand(stand_dir, ziel):
    """28.11.2026 (Teilbau schrieb in die ECHTE objekt.json): Eintraege des Standes unter repo/modelle, die Verknuepfungen sind (statt Kopien).
    Ursache: einfrieren() aus einer Arbeitskopie (merge_probe34), deren modelle/<ziel> eine Verknuepfung auf den Haupt-Checkout war - _kopie() kopierte die
    VERKNUEPFUNG; der Teilbau (ueberlagerung) schrieb dann objekt.json 'fassade_fein'/'teilbau' + audit/relief ueber sie in den echten Objektordner und der volle Lauf
    las das Wandbild des Teilbaus. -> Liste [(pfad, ziel_der_verknuepfung)]; leer = Stand ist eingefroren."""
    SM = os.path.join(stand_dir, "repo", "modelle")
    kand = [os.path.join(SM, n) for n in (os.listdir(SM) if os.path.isdir(SM) else []) if n != "stl"]
    kand += [os.path.join(SM, "stl", n) for n in (os.listdir(os.path.join(SM, "stl")) if os.path.isdir(os.path.join(SM, "stl")) else [])]
    return [(p, os.path.realpath(p)) for p in kand if os.path.islink(p)]


def einfrieren(ziel, repo=None, wurzel=WURZEL, daten=None):
    """Stand des letzten VOLLEN Laufs sichern -> <wurzel>/<ziel>/stand_<laufstart>/ {repo/modelle/<ziel>, <ziel>_gen.py, stl/<STL>, daten/..., stand.json}."""
    if kette_laeuft(ziel): raise Verweigert(f"es laeuft gerade eine Kette fuer {ziel} - nach dem Laufende einfrieren")
    repo = _repo_des_objekts(ziel, repo); D = daten or os.path.join(DATEN, ziel); Z = os.path.join(repo, "modelle", ziel)
    bp = os.path.join(D, "gesamtkette_bericht.json")
    if not os.path.exists(bp): raise Verweigert(f"{bp} fehlt")
    B = json.load(open(bp)); i0, E = letzter_voller_lauf(B); start = B["schritte"][i0]["zeit"]
    t_start = time.mktime(time.strptime(start, "%Y-%m-%d %H:%M:%S"))
    obj = json.load(open(os.path.join(Z, "objekt.json"))); stl = os.path.join(repo, obj.get("stl") or f"modelle/stl/{ziel}_1-87.stl"); gen = os.path.join(repo, "modelle", f"{ziel}_gen.py")
    for p in (stl, gen, os.path.join(D, "fassade", "fassaden.json")):
        if not os.path.exists(p): raise Verweigert(f"eingefrorene Eingabe fehlt: {p}")
    karte = stufen_karte(open(os.path.join(repo, "tools", "gesamtkette.py")).read())
    gel = stufen_des_laufs(B, i0); stufen = {}
    for n, e in gel.items():
        k = karte_eintrag(karte, n); g = (k or {}).get("gruppe"); w = (k or {}).get("werkzeuge") or []
        x = dict(e, gruppe=g, werkzeuge=w)
        cl = x.pop("code_stand_fein", None); wl = x.pop("werkzeuge_lauf", None); tl_ = x.pop("code_stand_teile", None)
        if g in GUARD_GRUPPEN and w:
            if cl and sorted(wl or []) == sorted(w): x.update(code_stand=cl, code_stand_quelle="beim Stufenstart (gesamtkette)", **({"code_stand_teile": tl_} if tl_ else {}))   # wirklich gelaufener Code
            else:
                neu_ = [os.path.basename(p) for p in erreichbar(*w, wurzel=os.path.join(repo, "tools")) if os.path.exists(p) and os.path.getmtime(p) > t_start]
                if neu_: x.update(code_stand=None, grund=f"nach dem Laufstart geaendert: {', '.join(neu_[:6])}")
                else:
                    cs_, te_ = stand_und_teile(*w, wurzel=os.path.join(repo, "tools"))
                    x.update(code_stand=cs_, code_stand_teile=te_, code_stand_quelle="beim Einfrieren (Dateien aelter als der Laufstart)")
        stufen[n] = x
    sd = os.path.join(wurzel, ziel, "stand_" + start.replace("-", "").replace(" ", "_").replace(":", ""))
    if os.path.exists(os.path.join(sd, "stand.json")): print(f"Stand schon eingefroren: {sd}"); return sd
    try:                                   # 09.12.2026 S2/WER163: Finder-Bezug der Kurzketten-Restkarte aus dem Finder DIESES Laufs (nur bei festem Fotosatz, sonst laut)
        import restkarte_vergleich as RV
        print(RV.bezug_schreiben(Z, os.path.join(D, "abweichungen", "kette", "abweichungen.json"), stl, f"einfrieren {ziel} Lauf {start}", lauf="stand_" + start.replace("-", "").replace(" ", "_").replace(":", ""))[1])
    except Exception as e: print(f"FINDER-BEZUG NICHT GESCHRIEBEN: {type(e).__name__}: {e}")
    quellen = [Z, stl, gen] + [os.path.join(D, n) for n in DATEN_KOPIE if os.path.exists(os.path.join(D, n))]
    _platz(wurzel, int((1 + SH.AUSSEN_MAX_ANTEIL) * sum(_groesse(q) for q in quellen)))      # + Aussendateien der Huelle (hoechstens AUSSEN_MAX_ANTEIL x Stand)
    tmp = sd + ".tmp"
    if os.path.exists(tmp): raise Verweigert(f"{tmp} existiert (abgebrochenes Einfrieren?) - ansehen, dann beiseite legen")
    os.makedirs(os.path.join(tmp, "repo", "modelle", "stl"))
    # 28.11.2026: realpath - ist modelle/<ziel> (Generator, STL) in der Arbeitskopie eine Verknuepfung, wird der INHALT eingefroren, nicht die Verknuepfung
    _kopie(os.path.realpath(Z), os.path.join(tmp, "repo", "modelle", ziel)); _kopie(os.path.realpath(gen), os.path.join(tmp, "repo", "modelle", os.path.basename(gen)))
    _kopie(os.path.realpath(stl), os.path.join(tmp, "repo", "modelle", "stl", os.path.basename(stl)))
    os.makedirs(os.path.join(tmp, "daten"))
    for n in DATEN_KOPIE:
        if os.path.exists(os.path.join(D, n)): _kopie(os.path.join(D, n), os.path.join(tmp, "daten", n))
    for n in DATEN_VERKNUEPFT:
        if os.path.exists(os.path.join(D, n)): os.symlink(os.path.realpath(os.path.join(D, n)), os.path.join(tmp, "daten", n))
    json.dump(dict(ziel=ziel, quelle=B.get("quelle"), lauf_start=start, lauf_ende=E.get("zeit"), lauf_rc=E.get("rc"), repo=repo, daten=D,
                   stl=os.path.relpath(stl, repo), stufen=stufen, eingefroren=time.strftime("%Y-%m-%d %H:%M:%S"), hinweis=HINWEIS + " (Eingabe-Stand)"),
              open(os.path.join(tmp, "stand.json"), "w"), indent=1, ensure_ascii=False)
    try: zh, of_ = huelle_schliessen(tmp, ziel, D, Z, stl, gen, repo, nur_bis=time.mktime(time.strptime(E["zeit"], "%Y-%m-%d %H:%M:%S")) if E.get("zeit") else None,
                                     lauf_start=t_start)
    except ValueError as e: raise Verweigert(f"Stand nicht schliessbar ({tmp} bleibt zum Ansehen): {e}")
    # 01.12.2026: frueher wurde 'offen' verworfen -> 'EINGEFROREN' rc 0 fuer einen Stand, den pruefen/Kurzkette sofort ablehnten (stand_20261130_175459)
    if of_: raise Verweigert(f"Stand nach schliessen NICHT GESCHLOSSEN ({tmp} bleibt zum Ansehen): " + " | ".join(zh[:14]))
    os.rename(tmp, sd); SH.umschreiben_in(sd, {tmp: sd})
    aj = os.path.join(sd, "aussen.json")
    if os.path.exists(aj):
        t_ = open(aj).read().replace(tmp + "/", sd + "/"); open(aj, "w").write(t_)
    for z_ in zh: print(z_)
    print(f"EINGEFROREN: {sd} (Lauf {start} .. {E.get('zeit')}, {len(stufen)} Stufen, davon Code-Stand unbekannt: "
          f"{sum(1 for s in stufen.values() if s.get('gruppe') in GUARD_GRUPPEN and s.get('werkzeuge') and not s.get('code_stand'))})")
    return sd


def kurz_beendet(K):
    """(3) Kurzkette als Ganzes BEENDET? -> (kurzkette_ergebnis, bericht, i0 des LAUF_START der Kurzkette, teilbau_ergebnis). Verweigert sonst.
    Beendet = kurzkette_ergebnis.json (schreibt kurzkette.auswerten als LETZTES) da, juenger als das Kettenende, teilbau_ergebnis nach dem Start, nicht abgebrochen."""
    ej = os.path.join(K, "kurzkette_ergebnis.json"); bp = os.path.join(K, "daten", "gesamtkette_bericht.json")
    if not os.path.exists(ej): raise Verweigert(f"Kurzkette {K} nicht beendet (kurzkette_ergebnis.json fehlt - laeuft noch oder abgebrochen)")
    if not os.path.exists(bp): raise Verweigert(f"{bp} fehlt")
    EK = json.load(open(ej)); B = json.load(open(bp)); S = B.get("schritte") or []
    st = [i for i, e in enumerate(S) if e.get("stufe") == "LAUF_START" and e.get("teilbau")]
    if not st: raise Verweigert(f"Kettenbericht in {K} ohne LAUF_START einer Kurzkette/eines Teilbaus")
    i0 = st[-1]; t0 = S[i0].get("zeit", ""); TE = B.get("teilbau_ergebnis") or {}
    if not TE.get("zeit") or TE["zeit"] < t0: raise Verweigert(f"Kurzkette {K} nicht beendet: kein teilbau_ergebnis nach dem Start {t0}")
    if TE.get("abbruch"): raise Verweigert(f"Kurzkette {K} abgebrochen: {str(TE['abbruch'])[:200]}")
    if (EK.get("zeit") or "") < TE["zeit"]: raise Verweigert(f"Kurzkette {K} nicht beendet: kurzkette_ergebnis.json ({EK.get('zeit')}) aelter als das Kettenende ({TE['zeit']})")
    return EK, B, i0, TE


def kurz_laeuft(ziel, K):
    """True, wenn eine gesamtkette.py (auch --teilbau) fuer dieses Ziel oder ein Prozess mit dem Kurzketten-Ordner in der Befehlszeile laeuft (nur lesen)."""
    try: r = subprocess.run(["pgrep", "-af", "gesamtkette[.]py|kurzkette[.]py"], capture_output=True, text=True).stdout
    except OSError: return False
    return any(K in z or ("gesamtkette" in z and re.search(r"--ziel[ =]" + re.escape(ziel) + r"(\s|$)", z)) for z in r.splitlines())


def _lauf_ok(B, i0):
    """{stufe: ok} der im Lauf ab i0 wirklich gestarteten Stufen (letzte Ausfuehrung zaehlt)."""
    out = {}
    for e in (B.get("schritte") or [])[i0 + 1:]:
        if e.get("stufe") == "LAUF_START": break
        if "rc" in e and "sekunden" in e and not e.get("eingefroren"): out[e["stufe"]] = e.get("ok", e.get("rc") == 0)
    return out


def _commit_tools(repos, commit, ziel_dir):
    """tools/ des Commits per git archive nach ziel_dir (INHALT des Commits: unabhaengig von Arbeitsbaum, mtime und Startort). -> Pfad oder None."""
    for r in repos:
        if not r or not os.path.isdir(r): continue
        try:
            a = subprocess.run(["git", "-C", r, "archive", commit, "tools"], capture_output=True, timeout=300)
            if a.returncode != 0: continue
            subprocess.run(["tar", "-x", "-C", ziel_dir], input=a.stdout, check=True, timeout=300)
            return os.path.join(ziel_dir, "tools")
        except (OSError, subprocess.SubprocessError): continue
    return None


def fortschreiben(ziel, kurz_dir, stand=None, wurzel=WURZEL):
    """STAND FORTSCHREIBEN (12.12.2026, Nutzer: "diese langen Zyklen, das ist eine Katastrophe"): Basis-Stand + BEENDETE Kurzkette -> neuer Stand
    <wurzel>/<ziel>/stand_<zeit der Kurzkette>/. Stufen, die die Kurzkette wirklich gerechnet hat: rc/Zeit der Kurzkette, Code-Stand = stand_und_teile der Werkzeuge
    im KURZKETTEN-COMMIT (git archive; nie Arbeitsbaum/mtime); Kurzkette mit uncommittetem/waehrend des Laufs geaendertem Code -> code_stand None.
    Alle anderen Stufen vom Basis-Stand; ihr Code-Stand bleibt nur, wenn er dem Code des Commits gleicht, sonst code_stand None + Grund (Teile bleiben, damit
    Guard/Kurzkette den Unterschied nennen). Fehlgeschlagene Stufen (ok False / teilbau_ergebnis.fehlgeschlagen) -> 'fehlgeschlagen': True (Guard rechnet neu).
    Daten/STL/Modellordner aus der Kurzkette; Huelle wie einfrieren (alle Verweise in Kurzkette/Basis-Stand auf den neuen Stand)."""
    K = os.path.abspath(kurz_dir).rstrip("/")
    if kette_laeuft(ziel) or kurz_laeuft(ziel, K): raise Verweigert(f"es laeuft gerade eine Kette/Kurzkette fuer {ziel} - nach dem Laufende fortschreiben")
    EK, B, i0, TE = kurz_beendet(K)
    if EK.get("ziel") and EK["ziel"] != ziel: raise Verweigert(f"Kurzkette gilt fuer {EK['ziel']}, nicht {ziel}")
    basis = os.path.abspath(stand or EK.get("stand") or "")
    if not EK.get("stand") or os.path.realpath(basis) != os.path.realpath(EK["stand"]):
        raise Verweigert(f"Basis {basis} ist nicht der Stand, auf dem die Kurzkette rechnete ({EK.get('stand')}) - ihre Daten stammen von dort")
    SB = json.load(open(os.path.join(basis, "stand.json")))
    kz = os.path.basename(K); m_ = re.search(r"(\d{8}_\d{6})", kz)
    if not m_: raise Verweigert(f"Kurzketten-Ordner {kz} ohne Zeitstempel JJJJMMTT_HHMMSS")
    sd = os.path.join(wurzel, ziel, "stand_" + m_.group(1))
    if os.path.exists(os.path.join(sd, "stand.json")): print(f"Stand schon fortgeschrieben: {sd}"); return sd
    tmp = sd + ".tmp"
    if os.path.exists(tmp): raise Verweigert(f"{tmp} existiert (abgebrochenes Fortschreiben?) - ansehen, dann beiseite legen")
    rot = [str(r) for r in EK.get("rot") or []]
    code_rot = [r for r in rot if "nicht committet" in r or "waehrend des Laufs geaendert" in r]
    commit = EK.get("commit"); start = B["schritte"][i0]["zeit"]; ende = EK["zeit"]
    gel = stufen_des_laufs(B, i0); ok_k = _lauf_ok(B, i0)
    fehl_k = {n for n, o in ok_k.items() if not o} | (set(TE.get("fehlgeschlagen") or []) & set(gel))
    ib = [i for i, e in enumerate(B["schritte"]) if e.get("stufe") == "LAUF_START" and not e.get("teilbau") and e.get("zeit") == SB.get("lauf_start")]
    ok_b = _lauf_ok(B, ib[-1]) if ib else {}
    try: PL = json.load(open(os.path.join(K, "plan.json")))
    except (OSError, ValueError): PL = {}
    ng = {}
    for x in PL.get("nicht_geprueft") or []:
        if isinstance(x, (list, tuple)) and x: ng[x[0]] = str(x[1:])[:200]
    ohne_code = f"Kurzkette {kz} ohne sauberen Commit ({'; '.join(code_rot)[:160] or 'kein Commit'})"
    os.makedirs(os.path.join(wurzel, ziel), exist_ok=True)
    import tempfile
    with tempfile.TemporaryDirectory(dir=os.path.join(wurzel, ziel), prefix=".code_") as cd:
        ct = _commit_tools([EK.get("repo"), SB.get("repo"), ROOT], commit, cd) if commit and not code_rot else None
        if commit and not code_rot and not ct: raise Verweigert(f"Commit {commit} in keinem Repo gefunden ({EK.get('repo')}, {SB.get('repo')}, {ROOT}) - Code-Stand nicht bestimmbar")
        karte = stufen_karte(open(os.path.join(ct, "gesamtkette.py")).read()) if ct else {}
        cache = {}
        def cs(w):
            if tuple(w) not in cache: cache[tuple(w)] = stand_und_teile(*w, wurzel=ct)
            return cache[tuple(w)]
        stufen = {}; n_neu_code = 0
        for n, e in SB["stufen"].items():                                     # Basis: nur, was die Kurzkette nicht gerechnet hat
            if n in gel: continue
            x = dict(e, quelle=e.get("quelle") or "basis")
            if ok_b.get(n) is False: x["fehlgeschlagen"] = True
            if x.get("gruppe") in GUARD_GRUPPEN and x.get("werkzeuge"):
                if n in ng: x.update(code_stand=None, grund=f"Eingabe in der Kurzkette {kz} neu gerechnet, Stufe nicht nachgerechnet (nicht teilbar): {ng[n]}"[:400])
                elif not ct: x.update(code_stand=None, grund=ohne_code + " - Code-Stand nicht pruefbar")
                elif x.get("code_stand"):
                    w = (karte_eintrag(karte, n) or {}).get("werkzeuge") or x["werkzeuge"]; c_, t_ = cs(w)
                    if c_ != x["code_stand"]:
                        dif = teile_unterschied(x.get("code_stand_teile") or {}, t_) if x.get("code_stand_teile") else []
                        x.update(code_stand=None, grund=f"Code im Kurzketten-Commit {commit[:12]} geaendert, in der Kurzkette {kz} nicht nachgerechnet"
                                                         + (f" ({', '.join(dif[:8])})" if dif else "") + f" - Ausgabe vom Basis-Stand {SB.get('lauf_start')}")
            stufen[n] = x
        for n, e in gel.items():                                              # von der Kurzkette wirklich gerechnet
            k = karte_eintrag(karte, n) or {}; eb = SB["stufen"].get(n) or {}
            g = k.get("gruppe", eb.get("gruppe")); w = k.get("werkzeuge") or eb.get("werkzeuge") or []
            x = dict(rc=e["rc"], sekunden=e["sekunden"], gruppe=g, werkzeuge=w, quelle="kurzkette", kurzkette=kz)
            if n in fehl_k: x["fehlgeschlagen"] = True
            if g in GUARD_GRUPPEN and w:
                if ct: c_, t_ = cs(w); x.update(code_stand=c_, code_stand_teile=t_, code_stand_quelle=f"Kurzketten-Commit {commit[:12]} (git archive)"); n_neu_code += 1
                else: x.update(code_stand=None, grund=ohne_code + " - Ergebnis gehoert zu keinem Code-Stand")
            stufen[n] = x
    # Kopie: Modellordner/Generator/STL/Daten aus der Kurzkette, Aussendateien der Kurzkette (= Kopie der Basis-Huelle)
    KR = os.path.join(K, "repo"); KD = os.path.join(K, "daten"); KZ = os.path.join(KR, "modelle", ziel)
    kstl = os.path.join(KR, SB["stl"]); kgen = os.path.join(KR, "modelle", f"{ziel}_gen.py")
    for p in (KZ, kstl, kgen, os.path.join(KD, "fassade", "fassaden.json")):
        if not os.path.exists(p): raise Verweigert(f"Ausgabe der Kurzkette fehlt: {p}")
    quellen = [KZ, kstl, kgen, os.path.join(K, "aussen")] + [os.path.join(KD, n) for n in DATEN_KOPIE]
    _platz(wurzel, int((1 + SH.AUSSEN_MAX_ANTEIL) * sum(_groesse(q) for q in quellen if os.path.exists(q))))
    os.makedirs(os.path.join(tmp, "repo", "modelle", "stl"))
    _kopie(os.path.realpath(KZ), os.path.join(tmp, "repo", "modelle", ziel)); _kopie(os.path.realpath(kgen), os.path.join(tmp, "repo", "modelle", os.path.basename(kgen)))
    _kopie(os.path.realpath(kstl), os.path.join(tmp, "repo", "modelle", "stl", os.path.basename(kstl)))
    os.makedirs(os.path.join(tmp, "daten"))
    for n in DATEN_KOPIE:
        if os.path.exists(os.path.join(KD, n)): _kopie(os.path.join(KD, n), os.path.join(tmp, "daten", n))
    for n in DATEN_VERKNUEPFT:
        if os.path.lexists(os.path.join(KD, n)): os.symlink(os.path.realpath(os.path.join(KD, n)), os.path.join(tmp, "daten", n))
    if os.path.isdir(os.path.join(K, "aussen")): shutil.copytree(os.path.join(K, "aussen"), os.path.join(tmp, "aussen"), symlinks=True)
    verschwunden = []
    if os.path.exists(os.path.join(basis, "aussen.json")):          # Fingerabdruecke/Buchfuehrung der Basis-Huelle (Pfade auf den neuen Stand)
        AJ = json.loads(open(os.path.join(basis, "aussen.json")).read().replace(basis.rstrip("/") + "/", tmp + "/"))
        # 12.12.2026 (echter Fall: Basis stand_20261207_103053 hielt den Ordner .../stand_20261129_032940/.../audit als 'fest', der Ordner wurde danach entfernt ->
        # Basis selbst nicht mehr geschlossen): 'fest'-Ziel, das nicht mehr existiert, war nie im Stand (nur Fingerabdruck) -> Eintrag weg, schliessen biegt den
        # Verweis als 'tot' unter aussen/ ins Leere (kann nie wieder still live werden); laut gezaehlt.
        verschwunden = sorted(p for p in (AJ.get("fest") or {}) if not os.path.lexists(p))
        for p in verschwunden: AJ["fest"].pop(p)
        json.dump(AJ, open(os.path.join(tmp, "aussen.json"), "w"), indent=1, ensure_ascii=False)
        if verschwunden: print(f"ACHTUNG: {len(verschwunden)} 'fest'-Aussenziele der Basis existieren nicht mehr (Verweis wird tot unter aussen/): " + ", ".join(verschwunden[:5]))
    oj = os.path.join(tmp, "repo", "modelle", ziel, "objekt.json")
    o = json.load(open(oj)); o.pop("teilbau", None); json.dump(o, open(oj, "w"), indent=1, ensure_ascii=False)
    fehl = sorted(n for n, x in stufen.items() if x.get("fehlgeschlagen"))
    unbek = sorted(n for n, x in stufen.items() if x.get("gruppe") in GUARD_GRUPPEN and x.get("werkzeuge") and not x.get("code_stand"))
    json.dump(dict(ziel=ziel, quelle=SB.get("quelle"), lauf_start=start, lauf_ende=ende, lauf_rc=TE.get("rc"), repo=SB.get("repo"), daten=SB.get("daten"), stl=SB["stl"],
                   stufen=stufen, eingefroren=time.strftime("%Y-%m-%d %H:%M:%S"), hinweis=HINWEIS + " (Eingabe-Stand, aus Kurzkette fortgeschrieben)",
                   fortgeschrieben=dict(basis=basis, basis_lauf_start=SB.get("lauf_start"), kurzkette=K, commit=commit, kurz_gruen=EK.get("gruen"), kurz_rot=rot[:20],
                                        gerechnet=sorted(gel), fehlgeschlagen=fehl, code_stand_unbekannt=unbek, fest_verschwunden=verschwunden)),
              open(os.path.join(tmp, "stand.json"), "w"), indent=1, ensure_ascii=False)
    ab = huelle_abbildung(tmp, ziel, KD, KZ, kstl, kgen, KR)
    # 12.12.2026: "wurzel": <kurz>/repo (Buchfuehrung bestand_tor.json/gesamtkette_bericht.json) ist kein git-Arbeitsbaum -> war 'fest'-Ordner mit Fingerabdruck
    # ueber die Ueberlagerung (Verknuepfungen ins Haupt-Repo) und kippte nach dem Fortschreiben auf ROT (Kurzkette verweigert). Die Wurzel selbst auf den Stand abbilden.
    for q, z in ((KR, os.path.join(tmp, "repo")), (os.path.join(K, "aussen"), os.path.join(tmp, "aussen")), (os.path.join(basis, "aussen"), os.path.join(tmp, "aussen")),
                 (os.path.join(basis, "daten"), os.path.join(tmp, "daten")), (os.path.join(basis, "repo", "modelle", ziel), os.path.join(tmp, "repo", "modelle", ziel)),
                 (os.path.join(basis, "repo", "modelle", "stl"), os.path.join(tmp, "repo", "modelle", "stl")),
                 (os.path.join(basis, "repo", "modelle", os.path.basename(kgen)), os.path.join(tmp, "repo", "modelle", os.path.basename(kgen)))):
        for x in {os.path.normpath(q), os.path.realpath(q)}: ab[x] = z
    t_ende = time.mktime(time.strptime(ende, "%Y-%m-%d %H:%M:%S")); t_start = time.mktime(time.strptime(start, "%Y-%m-%d %H:%M:%S"))
    try: zh, of_ = SH.schliessen(tmp, ab, VERKNUEPFT_IM_STAND, nur_bis=t_ende, laufausgabe=SH.laufausgabe_praedikat(t_start, [K, SB.get("daten")]))
    except ValueError as e: raise Verweigert(f"Stand nicht schliessbar ({tmp} bleibt zum Ansehen): {e}")
    if of_: raise Verweigert(f"Stand nach schliessen NICHT GESCHLOSSEN ({tmp} bleibt zum Ansehen): " + " | ".join(zh[:14]))
    os.rename(tmp, sd); SH.umschreiben_in(sd, {tmp: sd})
    aj = os.path.join(sd, "aussen.json")
    if os.path.exists(aj):
        t_ = open(aj).read().replace(tmp + "/", sd + "/"); open(aj, "w").write(t_)
    for z_ in zh: print(z_)
    ok_h, zp = huelle_pruefen(sd)
    if not ok_h: raise Verweigert(f"fortgeschriebener Stand {sd} nach dem Umbenennen NICHT GESCHLOSSEN: " + " | ".join(zp[:8]))
    if not EK.get("gruen"): print(f"WARNUNG: Kurzkette war NICHT gruen ({len(rot)} rot: {'; '.join(r[:90] for r in rot[:3])}) - der Stand traegt ihr Ergebnis")
    print(f"FORTGESCHRIEBEN: {sd} (Basis {os.path.basename(basis)} + Kurzkette {kz}, Commit {(commit or '-')[:12]}): {len(stufen)} Stufen, davon gerechnet {len(gel)} "
          f"(Code-Stand aus dem Commit {n_neu_code}), FEHLGESCHLAGEN: {len(fehl)} ({', '.join(fehl[:8])}), Code-Stand unbekannt/veraltet: {len(unbek)} ({', '.join(unbek[:10])})")
    return sd


def staende(wurzel=WURZEL):
    """AUFRAEUM-HINWEIS (25.11.2026): alle Staende (stand_*) und Teilbau-Ausgaben (teil_*) unter <wurzel> mit Groesse und Alter -> Liste von dict.
    LOESCHT NIE etwas (Loeschen nur nach ausdruecklichem Ja des Nutzers; Verknuepfungen pipe/fotos zaehlen nicht mit)."""
    out = []
    for p in sorted(glob.glob(os.path.join(wurzel, "*", "stand_*")) + glob.glob(os.path.join(wurzel, "*", "teil_*"))):
        if not os.path.isdir(p): continue
        try: alter_h = (time.time() - os.path.getmtime(p)) / 3600
        except OSError: continue
        out.append(dict(pfad=p, ziel=os.path.basename(os.path.dirname(p)), art="stand" if os.path.basename(p).startswith("stand_") else "teilbau",
                        gb=round(_groesse(p) / 2 ** 30, 2), alter_h=round(alter_h, 1), unfertig=p.endswith(".tmp")))
    return out


def staende_hinweis(wurzel=WURZEL, alt_h=48):
    """Textzeilen fuer 'liste': je Stand/Teilbau Groesse + Alter, Summe, Hinweis auf alte (> alt_h Stunden) - nur Hinweis, kein Loeschen."""
    S = staende(wurzel)
    if not S: return [f"Staende unter {wurzel}: keine"]
    z = [f"Staende/Teilbauten unter {wurzel} ({len(S)}, zusammen {sum(s['gb'] for s in S):.1f} GB) - NICHTS wird automatisch geloescht:"]
    for s in S: z.append(f"  {s['art']:7s} {s['gb']:6.2f} GB  {s['alter_h']:6.1f} h alt  {s['pfad']}" + ("  (UNFERTIG .tmp)" if s["unfertig"] else ""))
    alt = [s for s in S if s["alter_h"] > alt_h]
    if alt: z.append(f"HINWEIS: {len(alt)} aelter als {alt_h} h ({sum(s['gb'] for s in alt):.1f} GB) - aufraeumen nur nach Ja des Nutzers (tools/auslagern.sh bzw. von Hand)")
    return z


def neuester_stand(ziel, wurzel=WURZEL):
    s = sorted(glob.glob(os.path.join(wurzel, ziel, "stand_*", "stand.json")))
    if not s: raise Verweigert(f"kein eingefrorener Stand unter {os.path.join(wurzel, ziel)} - zuerst: bauteil_schleife.py einfrieren {ziel} (nach einem vollen Lauf)")
    return os.path.dirname(s[-1])


def _stand_groesse(stand_dir, cache=None):
    k = ("groesse", stand_dir)
    if cache is None or k not in cache:
        g = sum(_groesse(os.path.join(stand_dir, x)) for x in ("repo", "daten"))
        if cache is None: return g
        cache[k] = g
    return cache[k]


# ------------------------------------------------------------------ Plan + Guard
def planen(stand_dir, bauteil, code_tools=T, kurz=None, lesend=False, cache=None):
    """Plan des Teilbaus: laufen (Familie + nachgezogene veraltete Stufen), ab-Gruppe, rc der eingefrorenen Stufen, Zonen, Dauer-Schaetzung. Verweigert bei Guard.
    kurz = Liste von Stufenmustern (30.11.2026 KURZKETTE, tools/kurzkette.py): NUR diese Stufen + Bau; veraltete eingefrorene Stufen werden NICHT nachgezogen und
    nicht verweigert, sondern in 'veraltet' gemeldet (die Kurzkette prueft den Generator, der volle Lauf die Messstufen); 'veraltet_teile' {stufe: geaenderte Dateien}.
    lesend=True (07.12.2026 TOR124, nur Kurzkette): spaetere Stufen, die eine Ausgabe einer laufenden Stufe LESEN, laufen transitiv mit ('gelesen' {stufe: grund});
    nicht teilbare Leser der Guard-Gruppen stehen in 'nicht_geprueft'.
    cache = dict, den der Aufrufer fuer MEHRERE planen()-Aufrufe auf demselben unveraenderten Code/Stand mitgibt (kurzkette.stufen_ableiten: Code-Stand je
    Werkzeugsatz + Standgroesse nur einmal rechnen); None = alles frisch."""
    if kurz is None and bauteil not in FAMILIEN: raise Verweigert(f"Bauteil '{bauteil}' unbekannt - bekannt: {', '.join(sorted(FAMILIEN))}")
    S = json.load(open(os.path.join(stand_dir, "stand.json"))); ziel = S["ziel"]
    F = dict(stufen=list(kurz) + (FOLGE_STUFEN if kurz else []), zonen=[]) if kurz is not None else dict(FAMILIEN[bauteil], stufen=FAMILIEN[bauteil]["stufen"] + FOLGE_STUFEN)
    karte = stufen_karte(open(os.path.join(code_tools, "gesamtkette.py")).read())
    fehlt = [p for p in (os.path.join(stand_dir, "repo", "modelle", ziel, "objekt.json"), os.path.join(stand_dir, "repo", S["stl"]),
                         os.path.join(stand_dir, "repo", "modelle", f"{ziel}_gen.py"), os.path.join(stand_dir, "daten", "fassade", "fassaden.json"),
                         os.path.join(stand_dir, "daten", "gesamtkette_bericht.json")) if not os.path.exists(p)]
    for n, e in S["stufen"].items():                                        # Eingaben, die der volle Lauf geschrieben hat, muessen im Stand liegen
        if n == "kanten" and e["rc"] == 0 and not os.path.exists(os.path.join(stand_dir, "daten", "kanten", "kam_wahl.json")): fehlt.append("daten/kanten/kam_wahl.json")
        if n == "bauplan_ebenen" and e["rc"] == 0 and not os.path.exists(os.path.join(stand_dir, "daten", "ebenen", "ebenen.json")): fehlt.append("daten/ebenen/ebenen.json")
    if fehlt: raise Verweigert("eingefrorene Eingabe fehlt: " + "; ".join(fehlt))
    for m in F["stufen"]:
        k = karte.get(m) or karte_eintrag(karte, m.rstrip("*"))
        if not k: raise Verweigert(f"Familie {bauteil}: Stufe {m} gibt es in tools/gesamtkette.py nicht (umbenannt?) - FAMILIEN anpassen")
        if k["gruppe"] not in TEIL_GRUPPEN: raise Verweigert(f"Familie {bauteil}: Stufe {m} liegt in Gruppe {k['gruppe']} (nicht teilbar)")
    laufen = set(); nachgezogen = {}; verweigert = []; veraltet = {}; veraltet_teile = {}
    for n, e in S["stufen"].items():
        if passt(n, F["stufen"]): laufen.add(n); continue
        if e.get("gruppe") not in GUARD_GRUPPEN or not e.get("werkzeuge") or n.startswith(("bauen", "abnahme_nach")) or n in IMMER or n.startswith(IMMER_PRAEFIX): continue   # Bauten laufen ohnehin neu
        k = karte_eintrag(karte, n); w = (k or {}).get("werkzeuge") or e["werkzeuge"]
        ck = ("teile", code_tools, tuple(w))
        if cache is not None and ck in cache: jetzt, jt = cache[ck]
        else:
            jetzt, jt = stand_und_teile(*w, wurzel=code_tools)       # nur der Code, den die Stufe als Programm erreicht (code_stand.py Kopf ERREICHBARKEIT)
            if cache is not None: cache[ck] = (jetzt, jt)
        if e.get("code_stand") and jetzt == e["code_stand"] and not e.get("fehlgeschlagen"): continue      # 12.12.2026: fehlgeschlagen im Stand = nie frisch
        dif = teile_unterschied(e["code_stand_teile"], jt) if e.get("code_stand_teile") else []
        grund = (f"im Stand fehlgeschlagen (rc {e.get('rc')}" + (f", {e['quelle']}" if e.get("quelle") else "") + ")") if e.get("fehlgeschlagen") and e.get("code_stand") == jetzt else e.get("grund") or f"CODE-STAND {e.get('code_stand')} -> {jetzt} ({', '.join(w)}" + (f"; geaendert: {', '.join(dif[:8])}" if dif else
                                   "; Stand ohne code_stand_teile = vor dem Format 'fein2' (26.11.2026) eingefroren - nach dem naechsten vollen Lauf neu einfrieren" if e.get("code_stand") and not e.get("code_stand_teile") else "") + ")"
        if kurz is not None: veraltet[n] = grund; veraltet_teile[n] = dif
        elif e["gruppe"] in TEIL_GRUPPEN: nachgezogen[n] = grund; laufen.add(n)
        else: verweigert.append(f"{n} [{e['gruppe']}]: {grund}")
    if kurz is not None:      # 10.12.2026 M1: Kurzketten-Stufe, die der Stand nicht kennt (neu seit dem Stand) - sichtbar in 'laufen' (laeuft ueber muster)
        laufen |= {m for m in F["stufen"] if not m.endswith("*") and m in karte and m not in S["stufen"] and (karte[m].get("gruppe") in TEIL_GRUPPEN)}
    sp = spur_pfad(stand_dir, ziel); spur = spur_laden(sp) if sp else {}
    teilbar = lambda n: (not n.startswith(("bauen", "abnahme_nach")) and n not in IMMER and not n.startswith(IMMER_PRAEFIX)
                         and (karte_eintrag(karte, n) or S["stufen"].get(n) or {}).get("gruppe") in TEIL_GRUPPEN)
    melden = lambda n: (not n.startswith(("bauen", "abnahme_nach")) and n not in IMMER and not n.startswith(IMMER_PRAEFIX)
                        and (karte_eintrag(karte, n) or S["stufen"].get(n) or {}).get("gruppe") in GUARD_GRUPPEN)
    FS = folgestufen(list(S["stufen"]), laufen, spur, teilbar, lesend=lesend, melden=melden)     # TOR103 verlorene Anreicherung; TOR124 Leser (nur lesend)
    mitgezogen, gelesen, folge_unbekannt = FS["mitgezogen"], FS["gelesen"], FS["unbekannt"]
    laufen |= set(mitgezogen) | set(gelesen)
    for n in list(mitgezogen) + list(gelesen): veraltet.pop(n, None); nachgezogen.pop(n, None)
    if verweigert: raise Verweigert("eingefrorene Ausgaben VERALTET gegen den Code dieses Arbeitsbaums, Gruppe nicht teilbar - voller Lauf noetig: " + "; ".join(verweigert[:8])
                                    + "".join(f" | WARUM {g} nicht teilbar: {NICHT_TEILBAR[g]}" for g in sorted({v.split("[")[1].split("]")[0] for v in verweigert}) if g in NICHT_TEILBAR))
    gruppen = {(karte_eintrag(karte, n) or S["stufen"].get(n) or {}).get("gruppe") for n in laufen} | {(karte.get(m) or karte_eintrag(karte, m.rstrip("*")))["gruppe"] for m in F["stufen"]}
    ab = min((g for g in gruppen if g in TEIL_GRUPPEN), key=STUFEN_GRUPPEN.index, default="bauplan")
    sek = lambda n: (S["stufen"].get(n) or {}).get("sekunden") or 0
    bz = sorted(sek(n) for n in S["stufen"] if n.startswith("bauen_mit")); bau = bz[len(bz) // 2] if bz else 150      # Median der Bauten des vollen Laufs
    nd_alle = sek("neben_details"); bt_alle = sek("bestand_tor")
    try: nd_ = json.load(open(os.path.join(stand_dir, "repo", "modelle", ziel, "audit", "neben_details.json"))).get("bauteile") or []
    except (OSError, ValueError): nd_ = []
    zn = [b["name"] for b in nd_ if any(b.get("name", "").startswith(z) for z in F["zonen"])]
    try: bz_ = list((json.load(open(os.path.join(stand_dir, "repo", "modelle", ziel, "bestand", "bestand.json"))).get("zonen") or {}))
    except (OSError, ValueError): bz_ = []
    anteil_nd = len(zn) / max(1, len(nd_)); n_bz = len({z for z in bz_ + zn if any(z.startswith(p) for p in F["zonen"])})
    n_bau = 1 + any((karte_eintrag(karte, n) or {}).get("gruppe") == "fenster" for n in laufen) + ((S["stufen"].get("bauplan_hoehen") or {}).get("rc") == 0) + any(passt(n, F["stufen"]) for n in _NACHBAU)
    dauer = dict(stufen_s=sum(sek(n) for n in laufen), bau_s=bau * n_bau, neben_details_s=round(nd_alle * anteil_nd) if zn else 0,
                 bestand_tor_s=round(bt_alle * n_bz / max(1, len(set(bz_) | set(b["name"] for b in nd_)))) if n_bz else 0,
                 kopie_s=round(_stand_groesse(stand_dir, cache) / 2 ** 20 / 150))
    dauer["summe_min"] = round(sum(dauer.values()) / 60, 1)
    return dict(ziel=ziel, quelle=S.get("quelle"), bauteil=bauteil, stand=os.path.abspath(stand_dir), lauf_start=S["lauf_start"], ab=ab,
                laufen=sorted(laufen), muster=F["stufen"], nachgezogen=nachgezogen, veraltet=veraltet, zonen=F["zonen"], zonen_gefunden=zn,
                mitgezogen=mitgezogen, gelesen=gelesen, nicht_geprueft=FS["nicht_geprueft"], folge_unbekannt=folge_unbekannt, veraltet_teile=veraltet_teile,
                spur=sp or "KEINE - Folgestufen mit gleicher Ausgabe nicht pruefbar (voller Lauf mit RCPARK_STUFEN_SPUR=1 schreibt sie)",
                rc={n: e["rc"] for n, e in S["stufen"].items()}, dauer=dauer, hinweis=HINWEIS)


def plan_laden(pfad, root, ziel):
    """Fuer tools/gesamtkette.py --teilbau: Plan lesen und pruefen (laeuft nur im eigenen Ausgabeordner, nie auf dem Datenordner des vollen Laufs)."""
    P = json.load(open(pfad))
    if P.get("ziel") != ziel: raise SystemExit(f"TEILBAU: Plan gilt fuer {P.get('ziel')}, nicht fuer --ziel {ziel}")
    if os.path.realpath(root) != os.path.realpath(P.get("repo", "")): raise SystemExit(f"TEILBAU nur im eigenen Ausgabeordner: Kette liegt in {root}, Plan verlangt {P.get('repo')}")
    if os.path.realpath(P["daten"]) == os.path.realpath(os.path.join(DATEN, ziel)) or not os.path.realpath(P["daten"]).startswith(os.path.realpath(P["aus"])):
        raise SystemExit(f"TEILBAU: Datenordner {P['daten']} ist nicht der eigene Ausgabeordner - verweigert (der volle Lauf darf nie ueberschrieben werden)")
    return dict(P, laufen=set(P["laufen"]), gelaufen=[], seit_bau=False, gebaut=False)


def entscheid(TB, name):
    """None = Stufe laeuft im Teilbau; sonst (rc, '') des eingefrorenen Laufs. Bau ('bauen*') nur, wenn seit dem letzten Bau eine Stufe gerechnet hat."""
    if name.startswith("bauen") and name != "bauen_teilbau":
        if not TB["seit_bau"]: return (0, "")
        TB["seit_bau"] = False; TB["gebaut"] = True; TB["gelaufen"].append(name); return None
    if name in TB["laufen"] or passt(name, TB["muster"]) or name in IMMER or name.startswith(IMMER_PRAEFIX):
        if name == "bauen_teilbau": TB["seit_bau"] = False; TB["gebaut"] = True
        elif name not in IMMER: TB["seit_bau"] = True
        TB["gelaufen"].append(name); return None
    return (TB["rc"].get(name), "")


# ------------------------------------------------------------------ Teilbau ausfuehren
VERKNUEPFT_IM_STAND = tuple("daten/" + n for n in DATEN_VERKNUEPFT)


def huelle_abbildung(stand, ziel, D, Z, stl, gen, repo):
    """Quelle (Live) -> Kopie im Stand fuer alles, was einfrieren kopiert (je auch ueber realpath erreichbar)."""
    ab = {}
    def zu(q, z):
        for x in {os.path.normpath(q), os.path.realpath(q)}: ab[x] = z
    for n in DATEN_KOPIE + DATEN_VERKNUEPFT: zu(os.path.join(D, n), os.path.join(stand, "daten", n))
    zu(Z, os.path.join(stand, "repo", "modelle", ziel)); zu(os.path.join(repo, "modelle", ziel), os.path.join(stand, "repo", "modelle", ziel))
    zu(gen, os.path.join(stand, "repo", "modelle", os.path.basename(gen))); zu(stl, os.path.join(stand, "repo", "modelle", "stl", os.path.basename(stl)))
    return ab


def huelle_schliessen(stand, ziel, D, Z, stl, gen, repo, nur_bis=None, trocken=False, lauf_start=None):
    """lauf_start (Epoche) + Datenordner D -> Laufausgaben (vom Lauf geschrieben bzw. im Datenordner, in den jeder Folgelauf schreibt) werden KOPIERT, nie per
    Fingerabdruck 'fest' (05.12.2026 KET83: <D>/foto_suche/fs_*.jpg als 'fest' -> Folgelauf schrieb sie neu -> Kurzkette VERWEIGERT 'nicht geschlossen')."""
    ab = huelle_abbildung(stand, ziel, D, Z, stl, gen, repo); la = SH.laufausgabe_praedikat(lauf_start, [D])
    if trocken:
        A, u = SH.aussenverweise(stand, ab, VERKNUEPFT_IM_STAND, laufausgabe=la)
        neu_ = sorted({a["pfad"] for a in A if a["art"] == "kopieren" and nur_bis and os.path.getmtime(a["pfad"]) > nur_bis})
        return SH.zeilen(A, u) + [f"  NACH dem Laufende geaendert (kaeme aus heutiger Lage): {len(neu_)}"] + [f"    {p}" for p in neu_[:20]], SH.offen(A, u)
    return SH.schliessen(stand, ab, VERKNUEPFT_IM_STAND, nur_bis=nur_bis, laufausgabe=la)


def _abbildung_aus_stand(stand_dir):
    try: S = json.load(open(os.path.join(stand_dir, "stand.json")))
    except (OSError, ValueError): return {}
    r_, z_ = S.get("repo"), S.get("ziel")
    if not (r_ and z_ and S.get("daten") and S.get("stl")): return {}
    return huelle_abbildung(stand_dir, z_, S["daten"], os.path.join(r_, "modelle", z_), os.path.join(r_, S["stl"]), os.path.join(r_, "modelle", f"{z_}_gen.py"), r_)


def huelle_pruefen(stand_dir):
    """-> (geschlossen, zeilen). Jeder Verweis aus dem Stand heraus ist offen, ausser erklaerte Nur-Lese-Verknuepfungen (DATEN_VERKNUEPFT) und stimmende
    Fingerabdruecke; Verweise in die LIVE-Quellen des Standes (stand.json repo/daten) heissen 'abgebildet' (kopiert, aber nicht umgeschrieben = Fehler 29.11.)."""
    A, u = SH.aussenverweise(stand_dir, _abbildung_aus_stand(stand_dir), VERKNUEPFT_IM_STAND)
    return not SH.offen(A, u), SH.zeilen(A, u)


def ueberlagerung(stand_dir, aus, ziel, quelle_repo, code_tools=T):
    """<aus>/repo = Repo-Ueberlagerung (tools -> Code dieses Arbeitsbaums; modelle/<ziel>, Generator-Rumpf, STL = Kopie des Standes; alles andere verknuepft
    auf das Repo des vollen Laufs, nur gelesen) und <aus>/daten = Kopie der Daten des Standes (pipe/fotos verknuepft)."""
    R = os.path.join(aus, "repo"); os.makedirs(os.path.join(R, "modelle", "stl"))
    os.symlink(os.path.realpath(code_tools), os.path.join(R, "tools"))
    for n in os.listdir(quelle_repo):
        if n not in ("tools", "modelle", ".git") and not os.path.lexists(os.path.join(R, n)): os.symlink(os.path.join(quelle_repo, n), os.path.join(R, n))
    SM = os.path.join(stand_dir, "repo", "modelle"); eigen = set(os.listdir(SM)) - {"stl"}
    for n in os.listdir(os.path.join(quelle_repo, "modelle")):
        if n not in eigen and n != "stl": os.symlink(os.path.join(quelle_repo, "modelle", n), os.path.join(R, "modelle", n))
    for n in os.listdir(os.path.join(quelle_repo, "modelle", "stl")) if os.path.isdir(os.path.join(quelle_repo, "modelle", "stl")) else []:
        if n not in os.listdir(os.path.join(SM, "stl")) and not n.startswith(ziel + "_"): os.symlink(os.path.join(quelle_repo, "modelle", "stl", n), os.path.join(R, "modelle", "stl", n))
    for n in eigen: _kopie(os.path.join(SM, n), os.path.join(R, "modelle", n), verknuepft=OBJ_VERKNUEPFT if n == ziel else ())
    for n in os.listdir(os.path.join(SM, "stl")): _kopie(os.path.join(SM, "stl", n), os.path.join(R, "modelle", "stl", n))
    _kopie(os.path.join(stand_dir, "daten"), os.path.join(aus, "daten"), verknuepft=DATEN_VERKNUEPFT)
    oj = os.path.join(R, "modelle", ziel, "objekt.json")
    if not os.path.realpath(oj).startswith(os.path.realpath(aus) + os.sep):      # 28.11.2026: nie ueber eine Verknuepfung in die echte objekt.json schreiben
        raise Verweigert(f"objekt.json der Teilbau-Kopie {oj} liegt in Wahrheit unter {os.path.realpath(oj)} (ausserhalb von {aus}) - verweigert, der volle Lauf wuerde die Teilbau-Eintraege lesen")
    # 29.11.2026: Stand-Pfade in der Kopie auf die Kopie umschreiben - sonst liest/schreibt der Teilbau ueber absolute Pfade im Stand selbst
    SM_ab = {os.path.join(stand_dir, "daten"): os.path.join(aus, "daten"), os.path.join(SM, "stl"): os.path.join(R, "modelle", "stl")}
    SM_ab.update({os.path.join(SM, n): os.path.join(R, "modelle", n) for n in eigen})
    if os.path.isdir(os.path.join(stand_dir, "aussen")):                   # Aussendateien der Huelle (Caches wie fototor_bezug) - der Teilbau darf sie nicht im Stand aendern
        _kopie(os.path.join(stand_dir, "aussen"), os.path.join(aus, "aussen")); SM_ab[os.path.join(stand_dir, "aussen")] = os.path.join(aus, "aussen")
    SH.umschreiben_in(os.path.join(aus, "daten"), SM_ab); [SH.umschreiben_in(os.path.join(R, "modelle", n), SM_ab) for n in eigen if os.path.isdir(os.path.join(R, "modelle", n))]
    # 04.12.2026 (TOR55): umschreiben_in bildete auch die NUR VERKNUEPFTEN Eintraege (sfm = dichte Wolke, Stand bleibt Quelle) auf die Kopie ab -> sfm zeigte auf
    # sich selbst, W fehlte, gesamtkette ueberging still den Wolkenkoerper-Block (bauplan_rund_umriss/rund_huelle) in jeder Kurzkette. Ziel wieder = Stand.
    for n in OBJ_VERKNUEPFT:
        q_, z_ = os.path.join(SM, ziel, n), os.path.join(R, "modelle", ziel, n)
        if os.path.islink(z_) and os.path.lexists(q_): os.unlink(z_); os.symlink(os.path.realpath(q_), z_)
    o = json.load(open(oj))
    o["fassade_fein"] = os.path.join(aus, "daten", "fassade_fein")          # Bau (fassaden_kette.fein_ordner) liest das feine Wandbild der Kopie, nicht des vollen Laufs
    o["teilbau"] = dict(hinweis=HINWEIS, stand=stand_dir)
    json.dump(o, open(oj, "w"), indent=1, ensure_ascii=False)
    wahlen_ueberlagern(R, ziel, code_tools)
    bezug_ueberlagern(R, ziel, code_tools)
    return R


BEZUG_DATEIEN = ("bestand.json", "bauteile.json")      # versionierter Bestand-Bezug (Nutzerentscheide streichen/ersetzen mit Freigabe, tools/bestand_ersetzen.py)


def bezug_ueberlagern(R, ziel, code_tools=T, log=print):
    """17.12.2026 P0-A: der Bestand-Bezug (modelle/<ziel>/bestand/bestand.json + bauteile.json) kommt aus dem CODE-Stand, nicht aus dem eingefrorenen Stand.
    Anlass: Nutzerentscheid 14.12. (37011fca7: Phantom f03 West z 34,31 gestrichen, Zone fenster_tuer_f04 auf 0,548) erreichte die Kurzketten 1217r/s nie, weil
    modelle/<ziel>/ aus stand_20261212_102242 kopiert wurde -> Bestand-Tor meldete das gestrichene Phantom weiter als 'fehlt' (sperrte main).
    Nur Dateien, die im Code-Stand existieren und sich unterscheiden; alle anderen Dateien in bestand/ bleiben. -> Liste der ersetzten Dateien (laut im Log)."""
    q = os.path.join(os.path.dirname(os.path.realpath(code_tools)), "modelle", ziel, "bestand"); z = os.path.join(R, "modelle", ziel, "bestand"); neu = []
    for n in BEZUG_DATEIEN:
        qp, zp = os.path.join(q, n), os.path.join(z, n)
        if not os.path.isfile(qp): continue
        if os.path.isfile(zp) and open(qp, "rb").read() == open(zp, "rb").read(): continue
        os.makedirs(z, exist_ok=True)
        if os.path.lexists(zp): os.unlink(zp)
        shutil.copyfile(qp, zp); neu.append(n)
    log(f"BESTAND-BEZUG aus dem Code-Stand: {', '.join(neu)} ersetzt ({q})" if neu else f"BESTAND-BEZUG: Kopie = Code-Stand ({q})")
    return neu


def wahlen_ueberlagern(R, ziel, code_tools=T, log=print):
    """15.12.2026 P-D: versionierte Nutzerwahlen (modelle/<ziel>/wahlen/, tools/nutzer_wahl.py) kommen aus dem CODE-Stand (Arbeitsbaum der tools), nicht aus dem
    eingefrorenen Stand - sonst verliert jede Kurzkette eine neu abgelegte Wahl still (kurz_20261215_151747: Ordner fehlte in der Kopie, Anschlussdach rc 3).
    Ersetzt den Ordner der Kopie ganz (eine im Code geloeschte Wahl gilt auch in der Kopie nicht mehr). -> Liste der Dateien."""
    import nutzer_wahl as NW
    q = os.path.join(os.path.dirname(os.path.realpath(code_tools)), "modelle", ziel, NW.WAHL_ORDNER); z = os.path.join(R, "modelle", ziel, NW.WAHL_ORDNER)
    if os.path.lexists(z): (os.unlink if os.path.islink(z) else shutil.rmtree)(z)
    if not os.path.isdir(q): log(f"NUTZERWAHLEN: keine ({q} fehlt)"); return []
    shutil.copytree(q, z); n = sorted(os.listdir(z)); log(f"NUTZERWAHLEN aus dem Code-Stand: {', '.join(n) or 'keine'} ({q})"); return n


def ergebnis(P, aus, rc_kette):
    """Teilbau-Ergebnis aus den Berichten der Kopie: Handvergleich-Zeile(n) des Bauteils, Bestand-Urteil der Zonen, Detailbilder."""
    A = os.path.join(aus, "repo", "modelle", P["ziel"], "audit"); lade = lambda n: (json.load(open(os.path.join(A, n))) if os.path.exists(os.path.join(A, n)) else None)
    hv = lade("hand_vergleich.json") or {}; bt = lade("bestand_tor.json") or {}; nd = lade("neben_details.json") or {}
    fam = [b for b, F in FAMILIEN.items() if F["stufen"] == FAMILIEN[P["bauteil"]]["stufen"]]
    hand = [e for e in hv.get("bauteile") or [] if e.get("bauteil") in fam]
    wahl = lambda z: any(z.startswith(p) for p in P["zonen"])
    zonen = {z: e for z, e in (bt.get("zonen") or {}).items() if wahl(z)}
    bilder = [os.path.join(A, os.path.basename(b["bild"])) for b in nd.get("bauteile") or [] if b.get("bild") and wahl(b.get("name", ""))]
    try: B = json.load(open(os.path.join(aus, "daten", "gesamtkette_bericht.json"))); TE = B.get("teilbau_ergebnis") or {}
    except (OSError, ValueError): TE = {}
    E = dict(hinweis=HINWEIS, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), ziel=P["ziel"], bauteil=P["bauteil"], stand=P["stand"], lauf_start=P["lauf_start"],
             rc_kette=rc_kette, fehlgeschlagen=TE.get("fehlgeschlagen"), gelaufen=TE.get("gelaufen"), nachgezogen=P["nachgezogen"],
             hand=[dict(bauteil=e["bauteil"], urteil=e["urteil"], falsch={k: f"{v.get('ist')} statt {v.get('soll')}" for k, v in (e.get("masse") or {}).items() if not v.get("ok")}) for e in hand],
             bestand=dict(rueckschritt=[r for r in bt.get("rueckschritt") or []], zonen={z: e.get("urteil") + (f" {e['alt']:.3f}->{e['neu']:.3f}" if "d" in e else "") for z, e in zonen.items()}) if bt else None,
             bilder=bilder, dauer_min=round((time.time() - P["_t0"]) / 60, 1), dauer_schaetzung_min=P["dauer"]["summe_min"])
    json.dump(E, open(os.path.join(aus, "teilbau_ergebnis.json"), "w"), indent=1, ensure_ascii=False)
    z = [f"{HINWEIS}: {P['bauteil']} am Stand {P['lauf_start']} ({E['dauer_min']} min, Schaetzung {E['dauer_schaetzung_min']} min, Kette rc {rc_kette})"]
    z += [f"  HAND {h['bauteil']}: {h['urteil']}" + (" - " + ", ".join(f"{k} {v}" for k, v in h["falsch"].items()) if h["falsch"] else "") for h in E["hand"]] or ["  HAND: keine Zeile (Bauteil nicht in referenz_hand.json?)"]
    z += ([f"  BESTAND {zz}: {u}" for zz, u in E["bestand"]["zonen"].items()] + [f"  BESTAND RUECKSCHRITT: {r}" for r in E["bestand"]["rueckschritt"]]) if E["bestand"] else ["  BESTAND: kein Urteil (keine Zone / Tor nicht gelaufen)"]
    z += [f"  BILD {b}" for b in bilder] + ([f"  NACHGEZOGEN (Code-Stand veraltet): {', '.join(P['nachgezogen'])}"] if P["nachgezogen"] else [])
    open(os.path.join(aus, "TEILBAU.txt"), "w").write("\n".join(z) + "\n"); print("\n".join(z), flush=True)
    return E


def lauf(ziel, bauteil, stand_dir=None, wurzel=WURZEL, aus=None, code_tools=T, kette_cmd=None):
    if kette_laeuft(ziel): raise Verweigert(f"es laeuft gerade eine Kette fuer {ziel} (CPU/GPU gehoeren ihr; ein Teilbau rechnet nicht parallel)")
    t0 = time.time(); stand_dir = stand_dir or neuester_stand(ziel, wurzel)
    ok_h, zh = huelle_pruefen(stand_dir)
    if not ok_h: raise Verweigert(f"Stand {stand_dir} ist NICHT GESCHLOSSEN (haengt an Dateien ausserhalb, die ein anderer Lauf ueberschreiben kann): " + " | ".join(zh[:6])
                                  + f" -> nach dem naechsten vollen Lauf neu einfrieren oder: bauteil_schleife.py schliessen {stand_dir} --trocken")
    P = planen(stand_dir, bauteil, code_tools)
    S = json.load(open(os.path.join(stand_dir, "stand.json")))
    vk = verknuepft_im_stand(stand_dir, ziel)
    if vk: raise Verweigert(f"Stand {stand_dir} ist NICHT eingefroren: " + "; ".join(f"{os.path.relpath(p, stand_dir)} -> {q}" for p, q in vk[:4])
                            + " (Verknuepfung statt Kopie - ein Teilbau schriebe in den echten Objektordner). Nach dem naechsten vollen Lauf neu einfrieren: bauteil_schleife.py einfrieren " + ziel)
    aus = os.path.abspath(aus or os.path.join(wurzel, ziel, f"teil_{bauteil}_{time.strftime('%Y%m%d_%H%M%S')}"))
    if os.path.exists(aus): raise Verweigert(f"{aus} existiert - eigener Ordner je Teilbau")
    _platz(os.path.dirname(aus), sum(_groesse(os.path.join(stand_dir, x)) for x in ("repo", "daten")))
    os.makedirs(aus); R = ueberlagerung(stand_dir, aus, ziel, S["repo"], code_tools)
    P.update(repo=R, daten=os.path.join(aus, "daten"), aus=aus, _t0=t0); pj = os.path.join(aus, "plan.json"); json.dump(P, open(pj, "w"), indent=1, ensure_ascii=False)
    print(f"TEILBAU {bauteil} ({HINWEIS}): Stand {stand_dir}, ab {P['ab']}, Stufen {', '.join(P['laufen'])}; Schaetzung {P['dauer']['summe_min']} min -> {aus}", flush=True)
    cmd = kette_cmd or [PY, "-u", "-I", os.path.join(R, "tools", "gesamtkette.py"), P.get("quelle") or ziel, "--ziel", ziel, "--ab", P["ab"], "--bis", "bauplan", "--teilbau", pj]
    with open(os.path.join(aus, "teilbau.log"), "w") as L:
        r = subprocess.run(cmd, cwd=R, stdout=L, stderr=subprocess.STDOUT, env=dict(os.environ, RCPARK_TEILBAU="1"))
    return ergebnis(P, aus, r.returncode)


def naechste_runde(pfad):
    """29.11.2026 RUECKKOPPLUNG (Nutzer 21:45): audit/naechste_runde.json (tools/abdeckung_bauteile.py aus der einen Rueckprojektion tools/rueckprojektion.py)
    -> Auftragsliste [dict(bauteil=<Familie>, zonen, befunde, eintraege)] in der Reihenfolge der Datei (verschlechtert > nicht gemessen > fehlt > erfunden >
    zu klein > zu gross). Zuordnung Zone -> Familie ueber FAMILIEN[...]['zonen'] (Praefix, laengster Treffer); ohne Familie: bauteil None (Zeile 'keine Familie')."""
    J = json.load(open(pfad)); out = []; idx = {}
    for e in J.get("auftrag") or []:
        zz = [z for z in ([e.get("zone")] + list(e.get("zonen") or []) + [e.get("bauteil")]) if z]
        tr = sorted(((len(p), b) for b, F in FAMILIEN.items() for p in F["zonen"] for z in zz if z.startswith(p)), reverse=True)
        b = tr[0][1] if tr else None
        if b not in idx: idx[b] = len(out); out.append(dict(bauteil=b, zonen=[], befunde=[], eintraege=[]))
        A = out[idx[b]]; A["eintraege"].append(e)
        A["zonen"] += [z for z in zz[:1] if z not in A["zonen"]]; A["befunde"] += [x for x in e.get("befunde") or [] if x not in A["befunde"]]
    out.sort(key=lambda A: A["bauteil"] is None)
    return out


def main(a):
    if not a or a[0] in ("-h", "--help"): print(__doc__); return 3
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or not a[i - 1].startswith("--"))]
    w = opt("--wurzel", WURZEL)
    try:
        if pos[0] == "liste":
            for b, F in FAMILIEN.items(): print(f"  {b:20s} Stufen {', '.join(F['stufen'])}; Zonen {', '.join(F['zonen']) or '-'}")
            for z_ in staende_hinweis(w): print(z_)
            return 0
        if pos[0] == "naechste":
            pf = opt("--datei") or os.path.join(ROOT, "modelle", pos[1], "audit", "naechste_runde.json")
            if not os.path.exists(pf): raise Verweigert(f"{pf} fehlt - erst ein voller Lauf (Stufe abdeckung_bauteile schreibt die Liste)")
            L = naechste_runde(pf)
            for A in L: print(f"  {A['bauteil'] or '(keine Familie)':20s} {', '.join(A['befunde'])}: {', '.join(A['zonen'])[:160]}")
            print(f"NAECHSTE RUNDE: {sum(1 for A in L if A['bauteil'])} Familien als Auftrag ({pf}); Start: bauteil_schleife.py lauf {pos[1]} naechste")
            return 0
        if pos[0] == "einfrieren": einfrieren(pos[1], opt("--repo"), w); return 0
        if pos[0] == "fortschreiben": fortschreiben(pos[1], pos[2], opt("--stand"), w); return 0
        if pos[0] == "pruefen":
            ok_h, zh = huelle_pruefen(os.path.abspath(pos[1])); print("\n".join(zh)); return 0 if ok_h else 5
        if pos[0] == "schliessen":
            sd = os.path.abspath(pos[1]); S = json.load(open(os.path.join(sd, "stand.json"))); r_ = S["repo"]; z_ = S["ziel"]
            ende = None if "--heutige_lage" in a else time.mktime(time.strptime(S["lauf_ende"], "%Y-%m-%d %H:%M:%S"))
            try: zh, of = huelle_schliessen(sd, z_, S["daten"], os.path.join(r_, "modelle", z_), os.path.join(r_, S["stl"]), os.path.join(r_, "modelle", f"{z_}_gen.py"), r_,
                                           nur_bis=ende, trocken="--trocken" in a, lauf_start=time.mktime(time.strptime(S["lauf_start"], "%Y-%m-%d %H:%M:%S")))
            except ValueError as e: raise Verweigert(str(e))
            print("\n".join(zh)); return 0 if not of or "--trocken" in a else 5
        if pos[0] == "plan":
            P = planen(opt("--stand") or neuester_stand(pos[1], w), pos[2])
            print(json.dumps({k: P[k] for k in ("bauteil", "stand", "ab", "laufen", "nachgezogen", "zonen", "zonen_gefunden", "dauer")}, indent=1, ensure_ascii=False)); return 0
        if pos[0] == "lauf":
            if pos[2] == "naechste":   # erste Familie der Rueckkopplungsliste (audit/naechste_runde.json des Objekts)
                pf = opt("--datei") or os.path.join(ROOT, "modelle", pos[1], "audit", "naechste_runde.json")
                L = [A for A in (naechste_runde(pf) if os.path.exists(pf) else []) if A["bauteil"]]
                if not L: raise Verweigert(f"keine Familie mit Befund in {pf}")
                print(f"NAECHSTE RUNDE: {L[0]['bauteil']} ({', '.join(L[0]['befunde'])}; Zonen {', '.join(L[0]['zonen'])[:120]})", flush=True); pos[2] = L[0]["bauteil"]
            E = lauf(pos[1], pos[2], opt("--stand"), w, opt("--aus")); return 0 if E["rc_kette"] in (0, 4, 6) and not E.get("fehlgeschlagen") else 4
    except Verweigert as e:
        print(f"VERWEIGERT ({HINWEIS}): {e}", flush=True); return 2
    except IndexError: print(__doc__); return 3
    print(__doc__); return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
