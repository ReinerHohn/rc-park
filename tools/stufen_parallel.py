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
tools/job_start.sh, dort gegen die Rechnergrenze 7000 MiB gebucht), ohne Buchung 0 (29.11.: vorher 7000 - belegt, 1129b OOM). Bedarf je Stufe: GEMESSEN (modelle/stufen_bedarf.json, bedarf_messen),
ungemessen = sequentiell; ueberschreibbar per RCPARK_PARALLEL_BEDARF='{"konvergenz": [3407, 4439]}'. OOM in einer Gruppe -> laut + Gruppe fuer den Lauf aus.
05.12.2026 (Auftrag bedarf-real, Befund LZ1: mono 3500+3500 und tor 5055+4439 > buchbar 6500 -> 'KEINE Ersparnis', 10,2 min Fliessband-Wartezeit): (1) mono-Deckel 3500 -> 2200 (+100 Kontext = 2300 Bedarf; 2 passen);
(2) Register fortschreiben: bedarf_fortschreiben() am Kettenende (laufzeit_bericht), nur Stufen, die die Baummessung (auslastung_messen.baum) ALLEIN sah; CLI --bedarf_fortschreiben;
(3) echter Bedarf (torch max_memory_allocated, tools/vram_profil.py) neben registriertem (nvidia-smi) im Register. Test M-S in tools/test_stufen_parallel.py.
Abhaengigkeitsgraph (Beleg je Stufe mit Zeilennummern): GRAPH / NICHT_PARALLEL unten; laufzeit_bericht.py nennt damit je Top-Stufe 'parallelisierbar'.
Test: tools/test_stufen_parallel.py (Dummy-Stufen: gleiche Dateien bitgleich, kuerzer, Kollision -> sequentiell, Fehler wie vorher, Budget, Platztor).
28.11.2026 (Nachtrag) GRUPPE 'tor' = bestand_tor + konvergenz an der Stelle von bestand_tor (ende_gruppen): in vollen Laeufen kann die Gruppe 'ende' nicht greifen
(bestand_tor ueberholte stufigkeit_tor/bestand_diff, die bestand/ lesen). konvergenz ueberholt dort nur freiraum_tor/tauschtest/schwellen_beleg (Graph unten, Beleg);
ihre Ausgabe (Bericht/Log/stdout) wird ZURUECKGEHALTEN und an ihrer alten Stelle nachgereicht (ausfuehren(zurueck=...), nachreichen) -> tauschtest liest denselben
Bericht wie vorher, Log/Bericht in alter Reihenfolge. Gemessen (Job-Logs 1122zl/1122zm/1127b): bestand_tor 552/596/1924 s, konvergenz 726/974/1054 s.
"""
import os, io, sys, json, time, fnmatch, threading, subprocess, statistics

SCHALTER = "RCPARK_STUFEN_PARALLEL"
GPU_GRENZE_MB = 7000          # Rechnergrenze (CLAUDE.md, tools/job_start.sh JOB_GPU_LIMIT_MB)
KETTE_SELBST_MB = 1500        # wie fassaden_kette.parallel_plaetze: Job-Buchung minus 1,5 GB fuer die Kette selbst
VRAM_RESERVE_MB = 500         # Xorg (gemessen 29.11. 4 MiB) + Kettenprozess selbst vor der ersten GPU-Stufe; job_start bucht nur bei gemessen + Buchung <= 7000
KETTE_RAM_MIN_MB = 11000      # Kettenbuchung bisher (job_start.sh Kopf: grosse Jobs JOB_RAM_MB=11000; Laeufe 1128d/1129a/1129b); fassaden_kette plant mit der ganzen Buchung

# BEDARF je Stufe = GEMESSENE Spitzen (RAM MiB, VRAM MiB) allein gelaufener Stufen aus der Auslastungsmessung (bedarf_messen -> Register modelle/stufen_bedarf.json,
# RCPARK_STUFEN_BEDARF = anderer Pfad). 29.11.2026 (Kette 1129b, Gruppe tor mit ANNAHME bestand_tor 1500 + konvergenz 2700 = 4200 MiB VRAM gestartet ->
# konvergenz CUDA OutOfMemory, +20 min statt -9,5 min): gemessen sind bestand_tor 4453/5055/4633 MiB, konvergenz 4439 MiB (1128g/1128h/1129a) = 9,5 GB > 7000.
# REGEL: Stufe ohne gemessenen Bedarf -> Gruppe sequentiell + laute Zeile (nie mehr ANNAHME). Ausnahme: Aufrufer gibt ram_mb/gpu_mb im Auftrag (Tests).
# ANNAHME bleibt: Probenabstand der Auslastungsmessung ~10 s kann kurze Spitzen verfehlen (Spitze eher unterschaetzt -> VRAM_RESERVE_MB bleibt frei).
BEDARF_REGISTER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "modelle", "stufen_bedarf.json")
OOM_MUSTER = ("CUDA out of memory", "OutOfMemoryError", "CUBLAS_STATUS_ALLOC_FAILED", "cudaErrorMemoryAllocation")
MONO_GPU_MB = 2200            # relief_aus_fotos_mono --gpu_mb (set_per_process_memory_fraction, relief_aus_fotos_mono.py:212) = harte Obergrenze des ALLOKATORS je Prozess (gesamtkette.mono_waende
                              # uebergibt genau diesen Wert). 05.12.2026 (Auftrag bedarf-real, Befund LZ1): vorher 3500 -> 2 x 3500 = 7000 > buchbar 6500 -> Gruppe mono nie parallel (4,8 min je Lauf
                              # sequentiell). GEMESSEN (nvidia-smi ganze Karte, Laeufe 1204b2-auto12050603 ohne Fremdlast, 7 Waende): Spitzen 199-1210 MiB (sauber), Register-Maximum 1545, nur
                              # in zwei Laeufen mit Fremdlast 1924/2768; Kontext 96 MiB (Attrappe). 2200 = 1,4 x Register-Maximum, 1,8 x sauberes Maximum. Das Werkzeug passt seine Bloecke dem Deckel
                              # an (render_kern.frei_vram: Block ~ Deckel, Ergebnis reihenfolgefrei/bitgleich, test_raster_block) und ueberschreitet ihn nie (OOM statt Ueberlauf -> OOM-Rueckfall).
MONO_KONTEXT_MB = 100         # CUDA-Kontext je Prozess (Attrappe 05.12.: 94-96 MiB) liegt ZUSAETZLICH zum Allokator-Deckel -> Bedarf mono = max(gemessen, MONO_GPU_MB + MONO_KONTEXT_MB) = 2300; 2 x 2300 <= 6500
BEDARF_FENSTER = 5            # Fortschreibung: Register = Maximum der letzten 5 sauber gemessenen Laeufe (Ausreisser verschwinden nach 5 Laeufen, Anstieg wirkt sofort)
_ABGESCHALTET = {}            # gruppe -> Grund (OOM in diesem Lauf): weitere Aufrufe derselben Gruppe sequentiell
_ENTSCHIEDEN = set()          # 04.12.2026 Gruppen, ueber die ausfuehren() in diesem Lauf schon entschieden hat (parallel ODER Rueckfall sequentiell)
_PARALLEL_STUFEN = set()      # 04.12.2026 Stufen, die in diesem Lauf wirklich in einer Gruppe liefen (fliessband.parallelgruppe: nur die sind 'doppelt'-gefaehrdet)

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


def bedarf_register(env=None):
    env = os.environ if env is None else env
    try: return (json.load(open(env.get("RCPARK_STUFEN_BEDARF") or BEDARF_REGISTER)).get("stufen")) or {}
    except (OSError, ValueError): return {}


def bedarf(name, A=None, env=None):
    """(RAM MiB, VRAM MiB) oder None = ungemessen. Reihenfolge: Auftrag (ram_mb/gpu_mb), RCPARK_PARALLEL_BEDARF, gemessenes Register (Name; 'mono_*' = groesste
    gemessene Mono-Wand)."""
    env = os.environ if env is None else env
    if A and A.get("ram_mb") is not None: return int(A["ram_mb"]), int(A.get("gpu_mb") or 0)
    try: u = json.loads(env.get("RCPARK_PARALLEL_BEDARF") or "{}")
    except Exception: u = {}
    if name in u: return int(u[name][0]), int(u[name][1])
    R = bedarf_register(env)
    if name in R and not name.startswith("mono_"): return int(R[name]["ram_mb"]), int(R[name]["vram_mb"])
    gl = [v for k, v in R.items() if k.startswith("mono_")] if name.startswith("mono_") else []
    if name.startswith("mono_") and name in R: gl = [R[name]]
    if gl: return max(int(v["ram_mb"]) for v in gl), max([int(v["vram_mb"]) for v in gl] + [mono_bedarf_vram()])
    return None


def mono_bedarf_vram():
    """VRAM-Bedarf einer Mono-Wand = Allokator-Deckel + CUDA-Kontext (Untergrenze fuer die Planung, auch wenn gemessene Spitzen kleiner sind)."""
    return MONO_GPU_MB + MONO_KONTEXT_MB


def bedarf_messen(bericht, auslastung_dir):
    """Spitzen je Stufe aus ALLEN Laeufen im Bericht, deren Auslastungsdatei (<auslastung_dir>/*.jsonl) das Laufende abdeckt; nur allein gelaufene Stufen
    (parallel=None). RAM = groesstes ram_frei des Laufs - ram_frei (wie kette_grenze), VRAM. -> {stufe: dict(ram_mb, vram_mb, laeufe, belege)}."""
    _h = os.path.dirname(os.path.abspath(__file__))
    if _h not in sys.path: sys.path.insert(0, _h)
    import glob as _g, kette_grenze as KG
    PP = {os.path.basename(f): KG.proben_lesen(f) for f in sorted(_g.glob(os.path.join(auslastung_dir, "*.jsonl")))}
    PP = {k: v for k, v in PP.items() if v}
    S, L = KG.laeufe(bericht); out = {}
    for lauf in range(1, len(L) + 1):
        St, _ = KG.stufen(bericht, lauf)
        if not St: continue
        t0, t1 = St[0]["start"], St[-1]["start"] + St[-1]["sekunden"]
        q = next((k for k, P in PP.items() if P[0]["t"] <= t0 + 600 and P[-1]["t"] >= t1 - 600), None)
        if not q: continue
        KG.auslastung_je_stufe(St, PP[q])
        for s in St:
            if s.get("parallel") or not s.get("proben") or s.get("vram_spitze") is None or s.get("ram_spitze") is None: continue
            kv = s.get("vram_kette_spitze"); v_ = s["vram_spitze"] if kv is None else kv; qu = "karte" if kv is None else "prozess"       # 06.12.2026: Prozessbaum der Kette, sonst ganze Karte (ehrlich gekennzeichnet)
            e = out.setdefault(s["stufe"], dict(ram_mb=0, vram_mb=0, laeufe=0, belege=[], _v=[], _q=[]))
            e["ram_mb"] = max(e["ram_mb"], int(round(s["ram_spitze"]))); e["vram_mb"] = max(e["vram_mb"], int(round(v_))); e["laeufe"] += 1; e["_v"].append(int(round(v_))); e["_q"].append(qu)
            if len(e["belege"]) < 6: e["belege"].append(f"{q} {time.strftime('%m-%d %H:%M', time.localtime(s['start']))} VRAM {int(v_)} ({qu}) RAM {int(s['ram_spitze'])} ({s['proben']} Proben)")
    for e in out.values():
        v, q_ = e.pop("_v"), e.pop("_q"); e["vram_typisch_mb"] = int(statistics.median(v)); e["vram_quelle"] = q_[0] if len(set(q_)) == 1 else "gemischt"
    return out


def _profil_lesen(pfad):
    out = []
    try:
        for z in open(pfad, errors="replace"):
            try: out.append(json.loads(z))
            except Exception: pass
    except OSError: pass
    return out


GPU_GERAET = ("/dev/nvidia", "libcuda.so")


def gpu_stufen_aus_spur(pfad):
    """10.12.2026 M2: Datei-Spur (tools/datei_spur.py, <daten>/stufen_spur.jsonl) -> {stufe: True | False | None}.
    True  = irgendein Spureintrag der Stufe oeffnete ein GPU-Geraet/libcuda; False = ALLE Eintraege tragen das Feld 'geraete' (datei_spur ab 10.12.2026) und
    keiner zeigt die GPU; None = GPU-Nutzung UNBELEGT (Eintrag im alten Format: datei_spur.AUSSEN filtert /dev/, gesamtkette filtert /usr/ - dort ist
    'kein /dev/nvidia' kein Beleg; echte Spur 07.12.: 0 von 134 Stufen GPU, obwohl 23 Stufen allein > 100 MiB VRAM zeigten). Stufen ohne Spur fehlen.
    Nie ein Fehler."""
    out = {}
    try:
        for z in open(pfad, errors="replace"):
            try: e = json.loads(z)
            except ValueError: continue
            n = e.get("stufe")
            if not n: continue
            g = any(isinstance(x, str) and any(m in x for m in GPU_GERAET) for k in ("eingaben", "nur_stat", "ausgaben", "geraete") for x in (e.get(k) or []))
            g = True if g else (False if isinstance(e.get("geraete"), list) else None)
            alt = out.get(n, False)
            out[n] = True if (alt is True or g is True) else (None if (n in out and alt is None) or g is None else False)
    except OSError: pass
    return out


def kurz_bedarf(s, pb, gpu_spur):
    """10.12.2026 M2 KURZE STUFEN (Kurzlauf kurz_20261210_004631: 9 Stufen 0-11 s 'Bedarf ungemessen' -> nie vorziehbar, und der Hauptfaden wartete vor
    ihnen auf jede vorgezogene Stufe, 256 s): Bedarf ohne >= 2 Auslastungsproben nur, wenn BEIDES belegt ist:
    RAM = ru_maxrss des Stufenprozesses (gesamtkette._warten_rusage, Feld ram_max_prozess_mb; groesster Einzelprozess) bzw. die hoehere Baumprobe im Fenster,
    VRAM = 0 nur, wenn die Datei-Spur der Stufe KEIN GPU-Geraet zeigt (gpu_stufen_aus_spur); GPU in der Spur oder Stufe ohne Spur -> ungemessen.
    -> (ram_mb, vram_mb) oder Grund (str)."""
    r = s.get("ram_max_prozess_mb")
    if r is None: return "kein ram_max_prozess_mb im Bericht (Lauf vor 10.12.2026)"
    if s["stufe"] not in gpu_spur: return "keine Datei-Spur (GPU-Nutzung unbelegt)"
    g = gpu_spur[s["stufe"]]
    if g is None: return "Spur ohne Feld 'geraete' (altes Format, /dev gefiltert) - GPU-Nutzung unbelegt"
    if g: return "Spur zeigt GPU-Geraet - VRAM braucht Proben"
    return max([int(r)] + [int(p["ram_kette_mb"]) for p in pb]), 0


def bedarf_fortschreiben(bericht, auslastung, ab_schritt=0, register=None, lauf="", profil=None, env=None, spur=None):
    """REGISTER SELBSTAKTUALISIEREND (05.12.2026, Auftrag bedarf-real, Befund LZ1): jeder volle Lauf schreibt den Bedarf der Stufen fort, die ER ALLEIN gesehen hat. Aufruf am Kettenende
    (laufzeit_bericht, Auslastungsmessung liegt vor), laut im Log, nie still, nie ein Kettenfehler. Quelle = Baummessung der Auslastungsproben (auslastung_messen.baum: ram_kette_mb /
    vram_kette_mb / kinder_n nur der Kettenprozesse, KEINE Fremdlast - die Altmessung nahm ganze Karte/MemAvailable-Differenz: stufigkeit_tor 5108 MiB RAM bei CPU-Stufe, bestand_tor 7791 MiB VRAM).
    Regeln: Stufe zaehlt nur, wenn (1) nicht in einer Parallelgruppe (Bericht 'parallel'), (2) JEDE Probe im Stufenfenster kinder_n <= 1 (kein Nebenprozess/Fliessband gleichzeitig),
    (3) >= 2 Proben mit Baumdaten und nvidia-smi-Wert; kuerzere Stufen (< 2 Takte, z. B. tauschtest 0 s) bleiben ungemessen und werden genannt (Messtakt ~10 s sieht sie nicht).
    Fortschreibung: ram_mb/vram_mb = Maximum der letzten BEDARF_FENSTER Laeufe (verlauf); der erste Baumwert ersetzt einen Altwert der Altmessung ('messart' fehlt). Zusatz vram_echt_mb/
    vram_reserviert_mb aus RCPARK_VRAM_PROFIL (tools/vram_profil.py, Summe der Prozess-Spitzen max_memory_allocated/reserved im Stufenfenster = obere Schranke) nur zur Anzeige.
    -> (zeilen, n_geaendert); schreibt atomar (tmp + os.replace) unter flock."""
    env = os.environ if env is None else env
    _h = os.path.dirname(os.path.abspath(__file__))
    if _h not in sys.path: sys.path.insert(0, _h)
    import kette_grenze as KG
    pfad = register or env.get("RCPARK_STUFEN_BEDARF") or BEDARF_REGISTER
    P = KG.proben_lesen(auslastung); St, _ = KG.stufen(bericht, ab_schritt=int(ab_schritt))
    gpu_spur = gpu_stufen_aus_spur(spur if spur is not None else (env.get("RCPARK_STUFEN_SPUR_AUS") or os.path.join(os.path.dirname(os.path.abspath(bericht)), "stufen_spur.jsonl")))
    prof = _profil_lesen(profil or env.get("RCPARK_VRAM_PROFIL") or "") if (profil or env.get("RCPARK_VRAM_PROFIL")) else []
    z = []; neu = {}; abgelehnt = {}
    if not P: return [f"BEDARF-REGISTER nicht fortgeschrieben: keine Auslastungsproben ({auslastung})"], 0
    if not any(p.get("ram_kette_mb") is not None for p in P): return ["BEDARF-REGISTER nicht fortgeschrieben: Proben ohne Baumdaten (alter Messprozess) - keine Altmessung (ganze Karte/Rechner) als Bedarf"], 0
    for s in St:
        n = s["stufe"]; ps = [p for p in P if s["start"] <= (p.get("t") or 0) < s["start"] + s["sekunden"]]
        if s.get("parallel"): abgelehnt.setdefault(n, f"in Parallelgruppe '{s['parallel']}'"); continue
        pb = [p for p in ps if p.get("ram_kette_mb") is not None and p.get("vram_kette_mb") is not None]
        if len(pb) < 2:
            k_ = kurz_bedarf(s, pb, gpu_spur)
            if isinstance(k_, str): abgelehnt.setdefault(n, f"{len(pb)} Proben ({round(s['sekunden'])} s, Messtakt ~10 s); {k_}"); continue
            e = neu.setdefault(n, dict(ram=0, vram=0, proben=0, echt=None, resv=None, kurz=True, arten=set()))
            e["ram"] = max(e["ram"], k_[0]); e["vram"] = max(e["vram"], k_[1]); e["proben"] += len(pb); e["arten"] |= {p.get("ram_messart") or "rss" for p in pb}; continue
        if any((p.get("kinder_n") or 0) >= 2 for p in ps): abgelehnt.setdefault(n, "Nebenprozess gleichzeitig (kinder_n >= 2)"); continue
        e = neu.setdefault(n, dict(ram=0, vram=0, proben=0, echt=None, resv=None, arten=set()))
        e["arten"] |= {p.get("ram_messart") or "rss" for p in pb}
        e["ram"] = max(e["ram"], max(p["ram_kette_mb"] for p in pb)); e["vram"] = max(e["vram"], max(p["vram_kette_mb"] for p in pb)); e["proben"] += len(pb)
        pf = [q for q in prof if s["start"] <= (q.get("t") or 0) <= s["start"] + s["sekunden"] + 2]
        if pf: e["echt"] = max(e["echt"] or 0, sum(q.get("alloc_max_mb") or 0 for q in pf)); e["resv"] = max(e["resv"] or 0, sum(q.get("reserved_max_mb") or 0 for q in pf))
    for n in list(abgelehnt):
        if n in neu: del abgelehnt[n]                                           # mind. ein Vorkommen sauber gemessen -> zaehlt
    if not neu:
        return ["BEDARF-REGISTER nicht fortgeschrieben: keine Stufe allein gesehen"] + [f"  ungemessen {n}: {g}" for n, g in sorted(abgelehnt.items())[:12]], 0
    import fcntl
    lauf = lauf or time.strftime("%m-%d %H:%M"); zeit = time.strftime("%Y-%m-%d %H:%M")
    with open(pfad + ".lock", "a") as L:
        fcntl.flock(L, fcntl.LOCK_EX)
        try: J = json.load(open(pfad))
        except (OSError, ValueError): J = dict(quelle="tools/stufen_parallel.py bedarf_fortschreiben", hinweis="", stufen={})
        R = J.setdefault("stufen", {}); ge = 0
        for n, e in sorted(neu.items()):
            # 15.12.2026 H4: RAM-Messart je Probe (auslastung_messen.baum: 'pss' | 'rss'). PSS ersetzt eine RSS-Baumreihe ganz (RSS zaehlte fork-Erbe je Arbeiter:
            # bauplan_dachflaeche_foto 15795 > MemTotal), nie umgekehrt (eine RSS-Probe verdraengt keine PSS-Reihe).
            art = "baum_pss" if e.get("arten", set()) <= {"pss"} else "baum"; alt_art = (R.get(n) or {}).get("messart")
            if alt_art == "baum_pss" and art != "baum_pss":
                z.append(f"  {n}: RSS-Probe verworfen (Register hat PSS-Reihe)"); continue
            alt = R.get(n); vl = [list(v) for v in (alt or {}).get("verlauf") or []] if (alt or {}).get("messart") == art else []
            vl = (vl + [[lauf, e["ram"], e["vram"]]])[-BEDARF_FENSTER:]
            ram, vram = max(v[1] for v in vl), max(v[2] for v in vl)
            q = dict(ram_mb=ram, vram_mb=vram, laeufe=int((alt or {}).get("laeufe") or 0) + 1, messart=art, verlauf=vl,
                     belege=(((alt or {}).get("belege") or []) + [f"{lauf} {zeit} VRAM {e['vram']} RAM {e['ram']} ({e['proben']} Proben, " + ("kurze Stufe: RAM ru_maxrss, VRAM 0 laut Datei-Spur" if e.get("kurz") else "Baummessung allein") + ")"])[-6:])
            if e["echt"] is not None: q["vram_echt_mb"] = e["echt"]; q["vram_reserviert_mb"] = e["resv"]
            R[n] = q
            if not alt or (int(alt["ram_mb"]), int(alt["vram_mb"])) != (ram, vram):
                ge += 1; z.append(f"  {n}: RAM {alt['ram_mb'] if alt else '-'} -> {ram}, VRAM {alt['vram_mb'] if alt else '-'} -> {vram}" + (f" (echt alloc {e['echt']} / reserviert {e['resv']})" if e["echt"] is not None else "")
                         + (" [ersetzt Altmessung ganze Karte/Rechner]" if alt and alt.get("messart") not in ("baum", "baum_pss") else "")
                         + (" [ersetzt RSS-Baumreihe durch PSS]" if alt and alt.get("messart") == "baum" and art == "baum_pss" else ""))
        J["fortgeschrieben"] = zeit
        os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True)
        tmp = pfad + f".tmp{os.getpid()}"; json.dump(J, open(tmp, "w"), indent=1, ensure_ascii=False); os.replace(tmp, pfad)
        fcntl.flock(L, fcntl.LOCK_UN)
    kopf = f"BEDARF-REGISTER fortgeschrieben (Lauf {lauf}): {len(neu)} Stufen allein gesehen, {ge} geaendert -> {pfad}"
    rest = [f"  ungemessen {n}: {g}" for n, g in sorted(abgelehnt.items()) if not n.startswith(("parallel", "LAUF"))][:12]
    return [kopf] + z[:30] + rest, ge


def oom_in(texte):
    return next((m for t in texte if t for m in OOM_MUSTER if m in t), None)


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


def _gruppen_bedarf(env=None):
    return {"tor": [bedarf("bestand_tor", env=env), bedarf("konvergenz", env=env)], "ende": [bedarf(k, env=env) for k in ("malplan", "bestand_tor", "konvergenz")],
            "mono": [bedarf("mono_w00", env=env)] * 2}


def buchung_vorschlag():
    """Buchung (RAM MiB, VRAM MiB) fuer eine Kette mit RCPARK_STUFEN_PARALLEL=1. RAM: groesste Gruppe aus BEDARF (tor/ende = Summe, mono = 2 x BEDARF_MUSTER)
    + KETTE_SELBST_MB, mindestens KETTE_RAM_MIN_MB (fassaden_kette plant mit der ganzen Buchung). VRAM: GPU_GRENZE_MB - VRAM_RESERVE_MB = das Groesste, was
    job_start.sh buchen KANN (es startet nur bei gemessen + Buchung <= Grenze; Xorg/Kette belegen immer etwas, 7000 waere nie buchbar) - auch fassaden_kette
    (Feinplaetze tiefe_lokal 2 x 2300) nutzt die ganze Buchung. Gruppen ueber dieser Grenze (mono 2 x 3500 = 7000) bleiben sequentiell und melden das laut."""
    g = GPU_GRENZE_MB - VRAM_RESERVE_MB
    pass_ = [v for v in _gruppen_bedarf().values() if v and all(b is not None for b in v) and sum(b[1] for b in v) <= g]    # nur Gruppen, die gemessen passen
    ram = max((sum(b[0] for b in v) for v in pass_), default=0) + KETTE_SELBST_MB
    return max(ram, KETTE_RAM_MIN_MB), g


def gruppen_ueber_buchung():
    """Gruppen, deren VRAM-Summe auch mit buchung_vorschlag nicht passt (-> bleiben sequentiell; Liste fuer kette_grenze 'was noch ginge')."""
    g = buchung_vorschlag()[1]; out = []
    for n, v in _gruppen_bedarf().items():
        if any(b is None for b in v): out.append(f"{n}: Bedarf ungemessen (Register modelle/stufen_bedarf.json)"); continue
        if sum(b[1] for b in v) > g: out.append(f"{n}: VRAM gemessen {' + '.join(str(b[1]) for b in v)} = {sum(b[1] for b in v)} MiB > buchbar {g} MiB")
    return out


def start_pruefung(env=None):
    """Beim Kettenstart: Schalter an, aber Buchung kleiner als buchung_vorschlag -> Grund-Text (sonst None). Schalter aus -> None (gewollt sequentiell)."""
    env = os.environ if env is None else env
    if not an(env): return None
    r, g = buchung_vorschlag(); hr = int(env.get("RCPARK_RAM_MB") or 0); hg = int(env.get("RCPARK_GPU_MB") or 0)
    if hr >= r and hg >= g: return None
    return (f"Schalter {SCHALTER}=1, aber Kettenbuchung RCPARK_RAM_MB={hr} RCPARK_GPU_MB={hg} < Bedarf der groessten passenden Gruppe ({r}/{g} MiB, gemessen modelle/stufen_bedarf.json) - "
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
    g = int(env.get("RCPARK_GPU_MB") or 0)          # 29.11.2026: NUR die Buchung zaehlt. Vorher ohne Buchung 7000 - belegt (1129b: 6985 MiB 'frei' bei RCPARK_GPU_MB=0) -
    return frei, max(0, min(g, GPU_GRENZE_MB))      # ungebuchter VRAM gehoert niemandem fest (andere Jobs/Kette selbst) -> GPU-Gruppen ohne Buchung sequentiell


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
    """Wie _ausfuehren; merkt sich zusaetzlich (04.12.2026, fliessband.parallelgruppe), dass ueber `gruppe` entschieden ist und welche Stufen parallel liefen."""
    _ENTSCHIEDEN.add(gruppe)
    try: r = _ausfuehren(B, gruppe, auftraege, log, lauf, notiz, abschluss_halter, env, zurueck, breite)
    except SystemExit:
        _PARALLEL_STUFEN.update(A["name"] for A in auftraege); raise
    _PARALLEL_STUFEN.update(r.keys()); return r


def entschieden_ohne(name):
    """True, wenn jede Gruppe, in der `name` laut GRAPH laufen kann, in diesem Lauf schon entschieden ist und `name` dabei NICHT parallel lief (Rueckfall/
    nicht dabei) - dann laeuft die Stufe nur noch an ihrer alten Stelle und darf aufs Fliessband/vorgezogen werden. 'ende' und 'tor' fassen dieselben Tore an:
    lief die Stufe in IRGENDEINER Gruppe (_PARALLEL_STUFEN), bleibt sie ausgenommen; ist ihre Graph-Gruppe noch offen -> False (konservativ ausgenommen).
    GRENZE: eine Gruppe, die je Lauf mehrfach aufgerufen wird (mono), gilt ab dem ersten Aufruf als entschieden; ein spaeterer paralleler Aufruf verwirft dann
    nur einen vorgezogenen Nebenlauf (beenden), das Ergebnis bleibt linear-gleich - Budget per fliessband.vor_gruppe."""
    e = graph_eintrag(name)
    if not e or name in _PARALLEL_STUFEN: return False
    return e.get("gruppe") in _ENTSCHIEDEN


def _ausfuehren(B, gruppe, auftraege, log, lauf, notiz, abschluss_halter=None, env=None, zurueck=(), breite=None):
    """auftraege: [dict(name, cmd, ok=(0,), timeout=None, liest=[...], schreibt=[...], ram_mb/gpu_mb optional)] in SEQUENTIELLER Reihenfolge.
    breite=None: alle gleichzeitig (Gruppen 'ende'/'tor'); breite=k (28.11.2026, Gruppe 'mono'): hoechstens k gleichzeitig, Start in Reihenfolge, k nach Budget verkleinert
    (breite_nach_budget; < 2 = sequentiell, alter Weg).
    -> {} = nicht parallel (Aufrufer laeuft den alten Weg), sonst {name: (rc, ausgabe, t_start)} fuer jede Stufe; Stufen in 'zurueck': (rc, ausgabe, t_start, paket) -
    ihre Ausgabe (stdout, Teil-Log, Bericht) bleibt liegen, bis der Aufrufer sie an ihrer alten Stelle nachreicht (nachreichen); bei Abbruch sofort."""
    env = os.environ if env is None else env
    if not an(env) or len(auftraege) < 2: return {}
    if gruppe in _ABGESCHALTET:
        nicht_gelaufen(B, gruppe, f"fuer diesen Lauf abgeschaltet ({_ABGESCHALTET[gruppe]})", log, notiz); return {}
    ug = [A["name"] for A in auftraege if bedarf(A["name"], A, env) is None]
    if ug:
        nicht_gelaufen(B, gruppe, f"Bedarf ungemessen: {', '.join(ug)} (keine Auslastungsmessung allein gelaufen; Register modelle/stufen_bedarf.json, "
                       f"python3 tools/stufen_parallel.py --bedarf_messen <bericht> <auslastung-Ordner>)", log, notiz); return {}
    k = konflikte(auftraege)
    if k:
        nicht_gelaufen(B, gruppe, "Datei-Kollision", log, notiz, konflikte=k[:8]); return {}
    _fb = sys.modules.get("fliessband")                                 # 04.12.2026: Fliessband/Vorziehen laufen jetzt auch mit diesem Schalter - Nebenprozesse
    if _fb is not None and threading.current_thread() is threading.main_thread():      # zaehlen zum Budget: erst warten, bis Gruppe (breite: die 2 groessten) daneben passt
        _bd = sorted((bedarf(A["name"], A, env) for A in auftraege), key=lambda b: -b[1])[:(None if breite is None else 2)]
        _w = _fb.vor_gruppe(gruppe, sum(b[0] for b in _bd), sum(b[1] for b in _bd))
        if _w: notiz(B, f"parallel_{gruppe}_wartete_fliessband", True, gewartet=_w[:6])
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
    oom = oom_in([bufs[i].getvalue() for i in range(n)] + [(res[i] or (None, ""))[1] for i in range(n)] + [p_["stdout"] for p_ in pakete.values()]
                 + [open(t, errors="replace").read() if os.path.exists(t) else "" for t in teil])
    if oom:                                                             # 29.11.2026 (1129b konvergenz OOM in Gruppe tor): nie still - Gruppe fuer diesen Lauf aus
        _ABGESCHALTET[gruppe] = f"OOM '{oom}' im Lauf"
        z = (f"WARNUNG PARALLEL GESCHEITERT: Gruppe {gruppe} OOM ('{oom}') bei VRAM {bg}/{gpu} MiB - Gruppe fuer diesen Lauf abgeschaltet; "
             f"Bedarf in modelle/stufen_bedarf.json pruefen")
        print(z, flush=True)
        with open(log, "a") as L: L.write(z + "\n")
        notiz(B, f"parallel_{gruppe}_gescheitert", True, hinweis="parallel gescheitert: OOM", parallel_gescheitert="OOM", muster=oom,
              stufen=[A["name"] for A in auftraege], vram_budget=gpu, vram_bedarf=bg)
    code = next((c for c in ende if c is not None), None)
    if code is not None:
        for nm_ in pakete: nachreichen(B, log, pakete[nm_])
        if abschluss_halter and abschluss_halter[0]: abschluss_halter[0](code)
        raise SystemExit(code)
    return {A["name"]: res[i] + ((pakete[A["name"]],) if A["name"] in pakete else ()) for i, A in enumerate(auftraege)}


if __name__ == "__main__":                                              # python3 tools/stufen_parallel.py --vorschlag -> 'JOB_RAM_MB=.. JOB_GPU_MB=..' (job_start.sh nutzt es)
    if "--vorschlag" in sys.argv: print(vorschlag_text())
    if "--typisch_ergaenzen" in sys.argv:                               # 06.12.2026 --typisch_ergaenzen <bericht.json> <auslastung-Ordner> [--aus Register]: NUR vram_typisch_mb/vram_quelle/vram_laeufe_typisch
        i = sys.argv.index("--typisch_ergaenzen"); aus = sys.argv[sys.argv.index("--aus") + 1] if "--aus" in sys.argv else BEDARF_REGISTER   # an vorhandene Stufen anfuegen,
        M = bedarf_messen(sys.argv[i + 1], sys.argv[i + 2]); Reg = json.load(open(aus)); n = 0                                              # Maxima/RAM des Registers bleiben unberuehrt
        for k, v in Reg["stufen"].items():
            if k in M: v["vram_typisch_mb"] = M[k]["vram_typisch_mb"]; v["vram_quelle"] = M[k]["vram_quelle"]; v["vram_laeufe_typisch"] = M[k]["laeufe"]; n += 1
        Reg["hinweis_typisch"] = (f"{time.strftime('%Y-%m-%d')}: vram_typisch_mb = Median der Laufspitzen je Stufe (robust gegen Fremdlast einzelner Laeufe); vram_quelle 'karte' = ganze Karte "
                                  f"(Auslastung ohne PID-Feld), 'prozess' = Prozessbaum der Kette (vram_kette_mb)")
        json.dump(Reg, open(aus, "w"), indent=1, ensure_ascii=False); print(f"{n} Stufen um vram_typisch_mb ergaenzt -> {aus}")
    if "--bedarf_fortschreiben" in sys.argv:                           # --bedarf_fortschreiben <bericht.json> <auslastung.jsonl> [--ab_schritt N] [--aus register.json] [--lauf NAME]
        i = sys.argv.index("--bedarf_fortschreiben"); g = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
        zz, _ = bedarf_fortschreiben(sys.argv[i + 1], sys.argv[i + 2], int(g("--ab_schritt", 0)), register=g("--aus"), lauf=g("--lauf", ""))
        print("\n".join(zz))
    if "--bedarf_messen" in sys.argv:                                   # --bedarf_messen <bericht.json> <auslastung-Ordner> [--aus modelle/stufen_bedarf.json]
        i = sys.argv.index("--bedarf_messen"); aus = sys.argv[sys.argv.index("--aus") + 1] if "--aus" in sys.argv else BEDARF_REGISTER
        M = bedarf_messen(sys.argv[i + 1], sys.argv[i + 2])
        json.dump(dict(quelle=f"tools/stufen_parallel.py --bedarf_messen {sys.argv[i + 1]} {sys.argv[i + 2]}", zeit=time.strftime("%Y-%m-%d %H:%M"),
                       hinweis="Spitzen allein gelaufener Stufen (Proben ~10 s, kurze Spitzen koennen fehlen)", stufen=M), open(aus, "w"), indent=1, ensure_ascii=False)
        print(f"{len(M)} Stufen gemessen -> {aus}; " + ", ".join(f"{k} VRAM {v['vram_mb']} RAM {v['ram_mb']}" for k, v in sorted(M.items()) if k in ("bestand_tor", "konvergenz", "malplan")))
