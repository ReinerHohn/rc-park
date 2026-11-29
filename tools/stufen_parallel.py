#!/usr/bin/env python3
"""stufen_parallel.py - PARALLELGRUPPEN der Gesamtkette (28.11.2026, Nutzer: Kette ~2,6 h, 28 Kerne + GPU fast leer, Stufen strikt nacheinander).
Verwandt: tools/bau_parallel.py (Vorbereitung im Generatorlauf parallel), tools/gesamtkette.py (Aufrufer), tools/auslastung_messen.py, tools/gpu_buchung.py; tools/fassaden_kette.py parallel_plaetze (Budget-Regel), tools/job_start.sh (VRAM-Buchung), tools/stufen_graph.py + tools/datei_spur.py (Graph aus der echten Spur), tools/laufzeit_bericht.py.

Schalter RCPARK_STUFEN_PARALLEL=1 (Standard AUS, bis ein echter Probelauf gleiche Ausgaben belegt). Ohne Schalter, bei weniger als 2 Stufen, bei einer
Datei-Kollision (Schreib-Schreib oder Lesen-nach-Schreiben zwischen zwei Stufen der Gruppe) oder wenn die Summe der Stufenbedarfe das Budget uebersteigt,
gibt ausfuehren() {} zurueck -> die Kette laeuft den ALTEN sequentiellen Weg (gleicher Code wie vorher). Sonst laufen die Stufen in Faeden nebeneinander,
jede ueber gesamtkette.lauf() (Speichermangel-Wiederholung, Zeitlimit, Platztor, Absturz-Erkennung unveraendert) mit
  - eigener Bericht-Kopie (B['schritte'] wird erst nach dem Ende in GRUPPENREIHENFOLGE angehaengt -> gleiche Reihenfolge wie sequentiell),
  - eigenem Teil-Log <log>.<stufe>.teil (live lesbar), nach dem Ende in Gruppenreihenfolge an das Kettenlog angehaengt (Block '=== stufe' bleibt zusammen),
  - eigener stdout-Weiche (Zeilen '[hh:mm:ss] stufe:' + '    rc N (S s)' je Stufe zusammen, nach dem Ende in Gruppenreihenfolge).
Budget: RAM = min(MemAvailable, RCPARK_RAM_MB - 1500 [Kette selbst]) (wie fassaden_kette.parallel_plaetze), VRAM = RCPARK_GPU_MB (Buchung der Kette in
tools/job_start.sh, dort gegen die Rechnergrenze 7000 MiB gebucht), ohne Buchung 7000 - belegter VRAM (nvidia-smi). Bedarf je Stufe: BEDARF (ANNAHME,
ueberschreibbar per RCPARK_PARALLEL_BEDARF='{"konvergenz": [4000, 2700]}').
Abhaengigkeitsgraph (Beleg je Stufe mit Zeilennummern): GRAPH / NICHT_PARALLEL unten; laufzeit_bericht.py nennt damit je Top-Stufe 'parallelisierbar'.
Test: tools/test_stufen_parallel.py (Dummy-Stufen: gleiche Dateien bitgleich, kuerzer, Kollision -> sequentiell, Fehler wie vorher, Budget, Platztor).
28.11.2026 (Nachtrag) GRUPPE 'tor' = bestand_tor + konvergenz an der Stelle von bestand_tor (ende_gruppen): in vollen Laeufen kann die Gruppe 'ende' nicht greifen
(bestand_tor ueberholte stufigkeit_tor/bestand_diff, die bestand/ lesen). konvergenz ueberholt dort nur freiraum_tor/tauschtest/schwellen_beleg (Graph unten, Beleg);
ihre Ausgabe (Bericht/Log/stdout) wird ZURUECKGEHALTEN und an ihrer alten Stelle nachgereicht (ausfuehren(zurueck=...), nachreichen) -> tauschtest liest denselben
Bericht wie vorher, Log/Bericht in alter Reihenfolge. Gemessen (Job-Logs 1122zl/1122zm/1127b): bestand_tor 552/596/1924 s, konvergenz 726/974/1054 s.
"""
import os, io, sys, json, time, fnmatch, threading, subprocess

SCHALTER = "RCPARK_STUFEN_PARALLEL"
GPU_GRENZE_MB = 7000          # Rechnergrenze (CLAUDE.md, tools/job_start.sh JOB_GPU_LIMIT_MB)
KETTE_SELBST_MB = 1500        # wie fassaden_kette.parallel_plaetze: Job-Buchung minus 1,5 GB fuer die Kette selbst
VRAM_RESERVE_MB = 500         # Xorg (gemessen 29.11. 4 MiB) + Kettenprozess selbst vor der ersten GPU-Stufe; job_start bucht nur bei gemessen + Buchung <= 7000
KETTE_RAM_MIN_MB = 11000      # Kettenbuchung bisher (job_start.sh Kopf: grosse Jobs JOB_RAM_MB=11000; Laeufe 1128d/1129a/1129b); fassaden_kette plant mit der ganzen Buchung

# ANNAHME (kein gemessener Spitzenwert je Stufe vorhanden, Stand 28.11.): (RAM MiB, VRAM MiB). foto_diff Spitze 1102-1330 MiB (tools/gpu_budget.txt);
# konvergenz = foto_diff_batch mit 2 Faeden (2 x 1330) + danach teil_fotoform; bestand_tor = teil_fotoform im Prozess (1 foto_diff gleichzeitig); malplan CPU.
# Nach dem ersten echten Lauf mit Auslastungsmessung (audit/laufzeit.json 'stufen') ersetzen.
BEDARF = {"bestand_tor": (3000, 1500), "konvergenz": (4000, 2700), "malplan": (1500, 0)}
# 28.11.2026 Gruppe 'mono' (mono_<wand>, gesamtkette.mono_waende): VRAM = --gpu_mb 3500 (set_per_process_memory_fraction, relief_aus_fotos_mono.py:212) = harte Obergrenze
# je Prozess; RAM ANNAHME 3000 (Fotos + Wandbilder je Wand). 2 gleichzeitig brauchen 7000 MiB VRAM -> nur mit Kettenbuchung RCPARK_GPU_MB >= 7000 (sonst sequentiell).
BEDARF_MUSTER = {"mono_": (3000, 3500)}
# Gruppe 'tor' = 7000 MiB RAM + 4200 MiB VRAM (ANNAHME s. o.); Kettenbuchung 1128d: RCPARK_RAM_MB 11000 (-> 9500), RCPARK_GPU_MB 6500 -> passt; sonst Rueckfall sequentiell.

# ABHAENGIGKEITSGRAPH der Endstufen (Code-Lesen 28.11.2026; Zeilennummern = Stand des Commits, der diese Datei einfuehrt). Gruppe 'ende' = malplan + bestand_tor + konvergenz, startet NACH neben_details.
GRAPH = {
    "malplan": dict(gruppe="ende",      # Partner bestand_tor/konvergenz sind in vollen Laeufen nicht an dieser Stelle frei (ende_gruppen) -> praktisch sequentiell
                    liest="<daten>/fassade_fein|fassade/ortho_f*.png + fassaden.json (tools/malplan.py:230,238,482), objekt.json",
                    schreibt="audit/malplan.json (malplan.py:539), audit/malplan.md (:462), audit/malplan_<wand>.jpg"),
    "bestand_tor": dict(gruppe="tor",
                        liest="objekt.json + End-STL (bestand_tor.py:183-184), audit/neben_details.json (:86), audit/*_auto.json + vordach_profil.json "
                              "(neben_details.fassaden_rahmen :143), <daten>/fassade/fassaden.json (:89), messprotokoll/K-*.json (:104), <daten>/ebenen/ebenen.json "
                              "+ audit/ebenen_masse.json (:160-164), bestand/bestand.json (:187), Fotos",
                        schreibt="bestand/bestand.json (:151,:206,:220), audit/bestand_tor.json (:207,:221), /media/oem/rcdaten/rc-park_bestand/<obj>/<zeit> (:139-142), "
                                 "Temp tempfile.mkdtemp (:198) + teil_fotoform tff_k_* (teil_fotoform.py:230, je Prozess eigen); teil_fotoform ohne --aus/--bilder schreibt "
                                 "keine Berichtdatei (:389,:428); foto_diff-Punktcache nur mit FD_PUNKTE_DIR und dann unter flock (foto_diff.py:223)"),
    "konvergenz": dict(gruppe="tor",
                       liest="objekt.json + End-STL (konvergenz.py:535-538), audit/neben_details.json (:569), messprotokoll/K-*.json (:574), "
                             "audit/*_auto.json (fassaden_rahmen), Fotos, dichte Wolke (konvergenz_wolke/formsitz/hoehensitz)",
                       schreibt="audit/konvergenz_fotosatz.json (:582), audit/konvergenz.jsonl (:738-739), audit/konvergenz.png (:740), audit/formsitz.jpg (:648), "
                                "audit/hoehensitz.jpg (:659), audit/wiederholstreuung.json (konvergenz.py:876, Nachtrag 28.11.), <daten>/konvergenz/<lauf>/ (:588; foto_diff_batch, teil_fotoform.json, wolke/, formsitz/hoehensitz.json), "
                                "Temp konv_teile_* (:618)"),
}
# Ergebnis: keine Datei, die eine Stufe der Gruppe schreibt, wird von einer anderen gelesen oder geschrieben; keine schreibt STL, objekt.json, neben_details.json.
# ZWISCHENSTUFEN, die konvergenz in Gruppe 'tor' ueberholt (alter Weg: bestand_tor -> freiraum_tor -> tauschtest -> schwellen_beleg -> konvergenz), Stand merge-1128 393155472:
#   freiraum_tor  liest Zonen/STL/bestand/ + <daten>/dicht, schreibt NUR audit/freiraum_tor.json (freiraum_tor.py:492,498) + audit/freiraum_<bauteil>.jpg (:386);
#                 konvergenz liest davon nichts (audit-Lesen nur *_auto.json/vordach_profil via neben_details.fassaden_rahmen :143, neben_details.json, fotosatz, jsonl).
#   tauschtest    liest Bericht ('stufe' je Schritt ab n_start, tauschtest.py:178-181) + MESS_STUFEN-Dateien (konvergenz nicht darunter), schreibt audit/tauschtest.json (:220).
#                 Den Bericht-Eintrag von konvergenz haelt die Gruppe zurueck (nachreichen an alter Stelle) -> derselbe Bericht wie vorher.
#   schwellen_beleg liest aus audit/*.json (seit Laufbeginn) NUR Bloecke 'schwellen_herleitung' (schwellen_beleg.py:122-140); konvergenz schreibt in audit/ nur
#                 konvergenz_fotosatz.json (:686) und wiederholstreuung.json (:876), beide ohne diesen Schluessel (konvergenz.py/wiederholstreuung.py enthalten ihn nicht;
#                 Waechter: test_stufen_parallel K) -> Auftrag 'ohne_schluessel', Zwischenstufe 'nur_schluessel' (konflikte).
#   Umgekehrt schreibt keine der drei eine Eingabe von konvergenz (STL, objekt.json, neben_details.json, *_auto.json, messprotokoll, Fotos, Wolke).
# RESTRISIKO (kein Datei-Konflikt im Sinn des Graphen): gemeinsame Caches, die beide Stufen bei Fehlen anlegen - <obj>/himmelsmaske/<foto>.png (foto_pick.himmel_cached,
#   nicht atomar; Inhalt nur vom Foto abhaengig, ein Teilstand liest sich als None -> Neuberechnung), sigma-Referenz (teil_fotoform.py:219-225, atomar per os.link).
# 28.11.2026 GRUPPE 'mono' (gesamtkette.mono_waende, an der Stelle der Mono-Schleife; Breite nach VRAM-Buchung):
GRAPH["mono_<wand>"] = dict(gruppe="mono",
    liest="relief/<wand>_misch|_voll.npz (Argument 1), objekt.json (relief_aus_fotos_mono.py: fotos_dir, :230), messprotokoll/K-*.json (:232), Fotos, <daten>/messkoerper.stl (--stl)",
    schreibt="relief/<wand>_mono.npz (:381), .jpg (:395), .json (:326 rc 4 / :400); --zwischen nur auf Wunsch (Kette setzt es nicht)")
NICHT_PARALLEL = {
    "neben_details": "schreibt audit/neben_details.json (neben_details.py:527), das bestand_tor (bestand_tor.py:86) und konvergenz (konvergenz.py:569) lesen -> VOR der Gruppe",
    "befundliste": "liest Bericht + Log aller Stufen davor (gesamtkette.py befundliste --ab-schritt/--log) -> nach der Gruppe",
    "laufzeit": "liest das Kettenlog aller Stufen -> nach der Gruppe",
    "fassaden_kette": "schreibt relief/<wand>* + audit/fassaden_kette.json, die bauen_mit_fassaden und mono_* lesen (gesamtkette.py:871-886, Stand 28.11.); RAM-Plan nutzt die ganze Buchung",
    "mono_messkoerper": "schreibt <daten>/messkoerper.stl, das mono_<wand> sofort liest (gesamtkette.py:877,886); dauert 1 s (Lauf 1127b) - kein Hebel",
    "bauplan_oeffnungen_aussen": "liest bauplan/tiefe (von bauplan_innenwaende, gesamtkette.py:933-935), schreibt audit/oeffnungen_aussen.json, das bauplan_rueckwand sofort liest (:939)",
    "bauplan_koerper_schleife": "liest dach_profil.json der Dachstufen davor (gesamtkette.py:1046-1058), baut mit --erst_bauen selbst (STL/objekt.json) -> bauen_mit_wolkenkoerpern liest (:1059-1073)",
    "bauen": "schreibt das STL, das fast jede Folgestufe liest (gesamtkette.py bauen(), Kopf)",
}


def graph_eintrag(name):
    """GRAPH-Eintrag einer Stufe; mono_<wand> -> 'mono_<wand>' (mono_messkoerper ausgenommen: NICHT_PARALLEL)."""
    if name in GRAPH: return GRAPH[name]
    return GRAPH["mono_<wand>"] if name.startswith("mono_") and name not in NICHT_PARALLEL else None


def an(env=None):
    return (os.environ if env is None else env).get(SCHALTER) == "1"


def _norm(p):
    return os.path.realpath(os.path.abspath(p))


def _beruehrt(a, b):
    """Gleiche Datei, eine liegt im Ordner der anderen, oder ein Muster (fnmatch, '*') trifft die andere."""
    a, b = _norm(a), _norm(b)
    if a == b or a.startswith(b + os.sep) or b.startswith(a + os.sep): return True
    return ("*" in a and fnmatch.fnmatch(b, a)) or ("*" in b and fnmatch.fnmatch(a, b))


def konflikte(auftraege):
    """-> Liste 'x schreibt P, y schreibt/liest Q' fuer jedes Paar mit Schreib-Schreib- oder Lese-nach-Schreib-Beruehrung.
    Ausnahme (belegt, s. GRAPH): liest y aus seinen Dateien NUR den Schluessel y['nur_schluessel'] und schreibt x ihn nie (x['ohne_schluessel']), ist Lesen kein Konflikt."""
    out = []
    for i, A in enumerate(auftraege):
        for B_ in auftraege[i + 1:]:
            for (X, Y) in ((A, B_), (B_, A)):
                for w in X.get("schreibt") or []:
                    for art in ("schreibt", "liest"):
                        if X is B_ and art == "schreibt": continue          # Schreib-Schreib nur einmal je Paar melden
                        if art == "liest" and Y.get("nur_schluessel") and Y["nur_schluessel"] in (X.get("ohne_schluessel") or ()): continue
                        for q in Y.get(art) or []:
                            if _beruehrt(w, q): out.append(f"{X['name']} schreibt {w}, {Y['name']} {art} {q}")
    return out


def ueberholt(auftraege, zwischen, reihe=None):
    """Die Gruppe startet VOR allen Zwischenstufen (gesamtkette: an der Stelle von malplan). zwischen = Stufen des alten Wegs danach: dict(name, vor=<Gruppenstufe,
    vor der sie lag>, liest, schreibt). Gruppenstufe i ueberholt jede Zwischenstufe mit vor = Gruppenstufe 0..i. Beruehrt sie eine davon (konflikte), bleibt sie an ihrer alten
    Stelle (sequentiell) und zaehlt fuer die spaeteren Gruppenstufen selbst als ueberholte Stufe. 28.11.2026 (Merge in merge-1128: stufigkeit_tor/bestand_diff lesen
    bestand/, das bestand_tor fortschreibt - parallel vorgezogen haette es den Vergleichsstand der beiden Tore veraendert).
    reihe = alte Reihenfolge ALLER moeglichen Gruppenstufen (auch die in diesem Lauf fehlenden, sonst wuerde eine Zwischenstufe vor einer fehlenden Stufe uebersehen).
    -> (bleiben [Auftraege], gruende [Text])."""
    reihe = list(reihe or [A["name"] for A in auftraege]); bleiben, raus, gruende = [], [], []
    for A in auftraege:
        vor_ = [S for S in zwischen if S.get("vor") in reihe[:reihe.index(A["name"]) + 1]] + raus
        k = [x for S in vor_ for x in konflikte([A, S])]
        if k: raus.append(A); gruende.append(f"{A['name']} bleibt an alter Stelle: {k[0]}")
        else: bleiben.append(A)
    return bleiben, gruende


def ende_gruppen(auftraege, zwischen):
    """Endstufen (gesamtkette.ende_auftraege, alte Reihenfolge malplan, bestand_tor, konvergenz) + Zwischenstufen (ende_zwischen) -> (ende, tor, gruende).
    ende = Gruppe an der Stelle von malplan (wie bisher, ueberholt-gesperrt); tor = Gruppe bestand_tor + konvergenz an der Stelle von bestand_tor, wenn bestand_tor
    nicht in 'ende' laufen darf: konvergenz wartet dann auf 'tor' (neben malplan ~1 min, neben bestand_tor 9-32 min Gewinn). In 'tor' ueberholt bestand_tor nichts,
    konvergenz die Zwischenstufen mit vor='konvergenz' (ueberholt -> Sperre bleibt). Gruppen mit < 2 Stufen = [] (sequentiell)."""
    reihe = ("malplan", "bestand_tor", "konvergenz"); nm = lambda L: [A["name"] for A in L]
    ende, gruende = ueberholt(auftraege, zwischen, reihe=reihe); gruende = list(gruende)
    if "bestand_tor" in nm(auftraege) and "bestand_tor" not in nm(ende) and "konvergenz" in nm(ende):
        ende = [A for A in ende if A["name"] != "konvergenz"]; gruende.append("konvergenz wartet auf Gruppe 'tor' (neben bestand_tor statt neben malplan)")
    if len(ende) < 2: ende = []
    rest = [A for A in auftraege if A["name"] in ("bestand_tor", "konvergenz") and A["name"] not in nm(ende)]
    tor, g2 = ueberholt(rest, [S for S in zwischen if S.get("vor") == "konvergenz"], reihe=("bestand_tor", "konvergenz")); gruende += g2
    if nm(tor) != ["bestand_tor", "konvergenz"]: tor = []
    return ende, tor, gruende


def nachreichen(B, log, paket):
    """Zurueckgehaltene Ausgabe einer Gruppenstufe (ausfuehren(zurueck=...)) an ihrer ALTEN Stelle anhaengen: stdout, Teil-Log ans Kettenlog, Bericht-Eintraege. Einmal."""
    if not paket or paket.get("erledigt"): return
    paket["erledigt"] = True; sys.stdout.write(paket["stdout"]); sys.stdout.flush()
    if os.path.exists(paket["teil"]):
        with open(log, "a") as L, open(paket["teil"], errors="replace") as T: L.write(T.read())
        os.remove(paket["teil"])
    B["schritte"].extend(paket["schritte"])


def bedarf(name, A=None, env=None):
    env = os.environ if env is None else env
    if A and A.get("ram_mb") is not None: return int(A["ram_mb"]), int(A.get("gpu_mb") or 0)
    try: u = json.loads(env.get("RCPARK_PARALLEL_BEDARF") or "{}")
    except Exception: u = {}
    if name in u: return int(u[name][0]), int(u[name][1])
    if name in BEDARF: return BEDARF[name]
    return next((v for k, v in BEDARF_MUSTER.items() if name.startswith(k)), (2000, 0))


def nicht_gelaufen(B, gruppe, grund, log, notiz, **mehr):
    """29.11.2026 (Lauf 1129b: Schalter an, aber ohne JOB_GPU_MB gestartet -> RCPARK_GPU_MB=0 -> Rueckfall STILL, nur ein Bericht-Hinweis): Rueckfall bei
    GESETZTEM Schalter ist ein Befund. Laute Zeile 'WARNUNG PARALLEL NICHT GELAUFEN' auf stdout UND im Kettenlog + Bericht-Eintrag parallel_<gruppe> mit
    parallel_gelaufen=False und Grund (ok bleibt True: der sequentielle Weg ist korrekt, nur langsamer - kein Tor)."""
    z = f"WARNUNG PARALLEL NICHT GELAUFEN: Gruppe {gruppe} sequentiell (alter Weg) - Grund: {grund}"
    print(z, flush=True)
    try:
        with open(log, "a") as L: L.write(z + "\n")
    except OSError: pass
    notiz(B, f"parallel_{gruppe}", True, hinweis=f"parallel NICHT gelaufen, Grund: {grund}", parallel_gelaufen=False, grund=grund, **mehr)


def buchung_grund(env=None):
    """Zusatz zum Grund: ohne Kettenbuchung (RCPARK_GPU_MB=0) zaehlt nur der gerade freie VRAM (ungebucht) - Startbefehl ohne JOB_GPU_MB."""
    env = os.environ if env is None else env
    return "" if int(env.get("RCPARK_GPU_MB") or 0) > 0 else " | Kette OHNE VRAM-Buchung gestartet (RCPARK_GPU_MB=0: job_start ohne JOB_GPU_MB) - Vorschlag: " + vorschlag_text()


def buchung_vorschlag():
    """Buchung (RAM MiB, VRAM MiB) fuer eine Kette mit RCPARK_STUFEN_PARALLEL=1. RAM: groesste Gruppe aus BEDARF (tor/ende = Summe, mono = 2 x BEDARF_MUSTER)
    + KETTE_SELBST_MB, mindestens KETTE_RAM_MIN_MB (fassaden_kette plant mit der ganzen Buchung). VRAM: GPU_GRENZE_MB - VRAM_RESERVE_MB = das Groesste, was
    job_start.sh buchen KANN (es startet nur bei gemessen + Buchung <= Grenze; Xorg/Kette belegen immer etwas, 7000 waere nie buchbar) - auch fassaden_kette
    (Feinplaetze tiefe_lokal 2 x 2300) nutzt die ganze Buchung. Gruppen ueber dieser Grenze (mono 2 x 3500 = 7000) bleiben sequentiell und melden das laut."""
    gr = {"tor": [BEDARF["bestand_tor"], BEDARF["konvergenz"]], "ende": [BEDARF[k] for k in ("malplan", "bestand_tor", "konvergenz")],
          "mono": [BEDARF_MUSTER["mono_"]] * 2}
    ram = max(sum(b[0] for b in v) for v in gr.values()) + KETTE_SELBST_MB
    return max(ram, KETTE_RAM_MIN_MB), GPU_GRENZE_MB - VRAM_RESERVE_MB


def gruppen_ueber_buchung():
    """Gruppen, deren VRAM-Summe auch mit buchung_vorschlag nicht passt (-> bleiben sequentiell; Liste fuer kette_grenze 'was noch ginge')."""
    g = buchung_vorschlag()[1]; out = []
    if 2 * BEDARF_MUSTER["mono_"][1] > g: out.append(f"mono: 2 x {BEDARF_MUSTER['mono_'][1]} MiB VRAM > buchbar {g} MiB (relief_aus_fotos_mono --gpu_mb)")
    return out


def start_pruefung(env=None):
    """Beim Kettenstart: Schalter an, aber Buchung kleiner als buchung_vorschlag -> Grund-Text (sonst None). Schalter aus -> None (gewollt sequentiell)."""
    env = os.environ if env is None else env
    if not an(env): return None
    r, g = buchung_vorschlag(); hr = int(env.get("RCPARK_RAM_MB") or 0); hg = int(env.get("RCPARK_GPU_MB") or 0)
    if hr >= r and hg >= g: return None
    return (f"Schalter {SCHALTER}=1, aber Kettenbuchung RCPARK_RAM_MB={hr} RCPARK_GPU_MB={hg} < Bedarf der groessten Gruppe ({r}/{g} MiB, stufen_parallel.BEDARF) - "
            f"Gruppen mit zu grossem Bedarf laufen sequentiell; Startbefehl mit {vorschlag_text()} (tools/job_start.sh)")


def vorschlag_text():
    r, g = buchung_vorschlag(); return f"JOB_RAM_MB={r} JOB_GPU_MB={g}"


def _gpu_belegt_mb():
    try: return int(float(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.split()[0]))
    except Exception: return None


def budget(env=None):
    """(RAM MiB, VRAM MiB) fuer die ganze Gruppe."""
    env = os.environ if env is None else env
    try: frei = int([z.split()[1] for z in open("/proc/meminfo") if z.startswith("MemAvailable")][0]) // 1024
    except Exception: frei = 3000
    if env.get("RCPARK_RAM_MB"): frei = min(frei, int(env["RCPARK_RAM_MB"]) - KETTE_SELBST_MB)
    g = int(env.get("RCPARK_GPU_MB") or 0)
    if g <= 0:
        b = _gpu_belegt_mb(); g = max(0, GPU_GRENZE_MB - b) if b is not None else 0
    return frei, min(g, GPU_GRENZE_MB)


class _Weiche(io.TextIOBase):
    """stdout je Faden: Faeden mit eigenem Puffer schreiben dorthin, alle anderen auf das echte stdout."""
    def __init__(s, echt): s.echt = echt; s.lokal = threading.local()
    def write(s, t):
        b = getattr(s.lokal, "buf", None)
        return (b if b is not None else s.echt).write(t)
    def flush(s):
        if getattr(s.lokal, "buf", None) is None: s.echt.flush()
    def writable(s): return True


def breite_nach_budget(bedarfe, ram, gpu, breite):
    """Groesste Breite k <= breite, bei der die k GROESSTEN Bedarfe zusammen in RAM und VRAM passen (dann passt jede Auswahl von k gleichzeitig laufenden Stufen)."""
    k = min(int(breite), len(bedarfe))
    while k >= 2:
        r_ = sum(sorted((b[0] for b in bedarfe), reverse=True)[:k]); g_ = sum(sorted((b[1] for b in bedarfe), reverse=True)[:k])
        if r_ <= ram and g_ <= gpu: return k, r_, g_
        k -= 1
    return k, None, None


def ausfuehren(B, gruppe, auftraege, log, lauf, notiz, abschluss_halter=None, env=None, zurueck=(), breite=None):
    """auftraege: [dict(name, cmd, ok=(0,), timeout=None, liest=[...], schreibt=[...], ram_mb/gpu_mb optional)] in SEQUENTIELLER Reihenfolge.
    breite=None: alle gleichzeitig (Gruppen 'ende'/'tor'); breite=k (28.11.2026, Gruppe 'mono'): hoechstens k gleichzeitig, Start in Reihenfolge, k nach Budget verkleinert
    (breite_nach_budget; < 2 = sequentiell, alter Weg).
    -> {} = nicht parallel (Aufrufer laeuft den alten Weg), sonst {name: (rc, ausgabe, t_start)} fuer jede Stufe; Stufen in 'zurueck': (rc, ausgabe, t_start, paket) -
    ihre Ausgabe (stdout, Teil-Log, Bericht) bleibt liegen, bis der Aufrufer sie an ihrer alten Stelle nachreicht (nachreichen); bei Abbruch sofort."""
    env = os.environ if env is None else env
    if not an(env) or len(auftraege) < 2: return {}
    k = konflikte(auftraege)
    if k:
        nicht_gelaufen(B, gruppe, "Datei-Kollision", log, notiz, konflikte=k[:8]); return {}
    ram, gpu = budget(env); br = sum(bedarf(A["name"], A, env)[0] for A in auftraege); bg = sum(bedarf(A["name"], A, env)[1] for A in auftraege)
    if breite is not None:
        k_, r_, g_ = breite_nach_budget([bedarf(A["name"], A, env) for A in auftraege], ram, gpu, breite)
        if k_ < 2:
            nicht_gelaufen(B, gruppe, f"Budget reicht nicht fuer 2 gleichzeitig (RAM {ram} MiB, VRAM {gpu} MiB frei/gebucht)" + buchung_grund(env), log, notiz); return {}
        breite, br, bg = k_, r_, g_
    elif br > ram or bg > gpu:
        nicht_gelaufen(B, gruppe, f"Budget reicht nicht (RAM {br}/{ram} MiB, VRAM {bg}/{gpu} MiB)" + buchung_grund(env), log, notiz); return {}
    n = len(auftraege); teil = [f"{log}.{A['name']}.teil" for A in auftraege]
    Bt = [dict(schritte=[], _pfad=t + ".bericht.json") for t in teil]; bufs = [io.StringIO() for _ in auftraege]; res = [None] * n; ende = [None] * n
    for t in teil:
        if os.path.exists(t): os.remove(t)
    echt = sys.stdout; W = _Weiche(echt)
    print(f"[{time.strftime('%H:%M:%S')}] PARALLEL {gruppe}: {', '.join(A['name'] for A in auftraege)} (RAM {br}/{ram} MiB, VRAM {bg}/{gpu} MiB; "
          f"Ausgabe je Stufe nach Gruppenende, live: {log}.<stufe>.teil)", flush=True)
    halt_alt = abschluss_halter[0] if abschluss_halter else None
    if abschluss_halter: abschluss_halter[0] = None                     # Abbruch (Platztor) erst nach dem Zusammenfuehren, im Hauptfaden

    def eins(i, A):
        W.lokal.buf = bufs[i]; t0 = time.time()
        try:
            rc, out = lauf(Bt[i], A["name"], A["cmd"], teil[i], ok=tuple(A.get("ok") or (0,)), timeout=A.get("timeout"))
        except SystemExit as e:
            ende[i] = e.code if isinstance(e.code, int) else 3; rc, out = ende[i], ""
        except Exception as e:
            rc, out = 1, f"Traceback (most recent call last):\n{type(e).__name__}: {e}"
            Bt[i]["schritte"].append(dict(stufe=A["name"], rc=1, ok=False, sekunden=round(time.time() - t0), fehler=f"Parallelgruppe {gruppe}: {type(e).__name__} {e}"[:200]))
        res[i] = (rc, out, t0)

    reihe = list(enumerate(auftraege)); sperre = threading.Lock()
    def arbeiter():                                                     # breite=k: k Faeden holen die Stufen in Reihenfolge
        while True:
            with sperre:
                if not reihe or any(c is not None for c in ende): return
                i, A = reihe.pop(0)
            eins(i, A)
    t_g = time.time(); sys.stdout = W
    try:
        if breite is None: fd = [threading.Thread(target=eins, args=(i, A), name=f"stufe_{A['name']}") for i, A in enumerate(auftraege)]
        else: fd = [threading.Thread(target=arbeiter, name=f"{gruppe}_{k}") for k in range(breite)]
        for f in fd: f.start()
        for f in fd: f.join()
    finally:
        sys.stdout = echt
        if abschluss_halter: abschluss_halter[0] = halt_alt
    wand = round(time.time() - t_g)
    pakete = {}
    with open(log, "a") as L:
        for i, A in enumerate(auftraege):
            for e in Bt[i]["schritte"]: e.setdefault("parallel", gruppe)
            if os.path.exists(Bt[i]["_pfad"]): os.remove(Bt[i]["_pfad"])
            if A["name"] in zurueck:
                pakete[A["name"]] = dict(stdout=bufs[i].getvalue(), teil=teil[i], schritte=Bt[i]["schritte"]); continue
            echt.write(bufs[i].getvalue())
            if os.path.exists(teil[i]):
                with open(teil[i], errors="replace") as T: L.write(T.read())
                os.remove(teil[i])
            B["schritte"].extend(Bt[i]["schritte"])
    echt.flush()
    summe = sum(e.get("sekunden") or 0 for i in range(n) for e in Bt[i]["schritte"])
    notiz(B, f"parallel_{gruppe}", True, stufen=[A["name"] for A in auftraege], wand_s=wand, summe_s=summe, ersparnis_s=summe - wand,
          rc_je_stufe={A["name"]: (res[i][0] if res[i] else None) for i, A in enumerate(auftraege)}, **({"breite": breite} if breite else {}))
    code = next((c for c in ende if c is not None), None)
    if code is not None:
        for nm_ in pakete: nachreichen(B, log, pakete[nm_])
        if abschluss_halter and abschluss_halter[0]: abschluss_halter[0](code)
        raise SystemExit(code)
    return {A["name"]: res[i] + ((pakete[A["name"]],) if A["name"] in pakete else ()) for i, A in enumerate(auftraege)}


if __name__ == "__main__":                                              # python3 tools/stufen_parallel.py --vorschlag -> 'JOB_RAM_MB=.. JOB_GPU_MB=..' (job_start.sh nutzt es)
    if "--vorschlag" in sys.argv: print(vorschlag_text())
