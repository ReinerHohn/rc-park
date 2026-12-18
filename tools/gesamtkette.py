#!/usr/bin/env python3
"""gesamtkette.py - EINE Kette von den Bildquellen bis zur 3D-Seite, fuer jedes Objekt, mit Toren und Korrekturkreislauf.
Lehre Schwabentor 2026-11-14: Bausteine waren allgemein, die Kette nicht (Quellen von Hand, Clipwahl von Hand, Tore nur im Nullstart,
Lagefehler von Hand korrigiert). Nutzer: "bau die Gesamtkette und beweise es".

  /media/oem/scan/venv-seg/bin/python -I tools/gesamtkette.py <quelle_objekt> --ziel <neuer_name> [--ab stufe] [--bis stufe]
        [--fremd ORDNER ...] [--commons-kategorie "Category:..."] [--ohne-video] [--referenz-wolke npy] [--max-loesung 3]
Stufen (Bericht: /media/oem/scan/rc-park_daten/<ziel>/gesamtkette_bericht.json; jede Stufe ok/fehler/uebersprungen mit Grund):
  anlegen    modelle/<ziel>/objekt.json aus der Quelle (name, ort, lod2, rahmen, fotos_dir, ...) + Generator-Vorlage (LoD2+Dach);
             fehlen lod2/rahmen: tools/rahmen_aus_lod2.py (Gebaeude per GML-Namensattribut, Rahmen aus Grundriss, Gelaende DGM1)
  commons    optional: tools/commons_harvest.py --category (frei lizenziert) -> Fremdordner
  video      tools/video_suchen.py (GPU) -> tools/clips_waehlen.py (Regeln statt Sichtpruefung) -> tools/video_frames.py
  vorpruefen tools/bilder_vorpruefen.py (GPU, Videokette) gegen fotos_dir (vertrauenswuerdige Bilder)
  sammeln    tools/fotos_sammeln.py (Dubletten, Quelle im Namen)
  sfm        tools/pipeline_objekt.py fein (SfM mit Paarliste, Bildwahl, Tiefenkarten GPU, LoD2-Abgleich); VORSTUFE 'Lage frueh' (22.11.2026, tools/lage_frueh.py):
             erst pipeline_objekt --bis kameras, dann Ausrichtung + GPS-Tor + Lageproben auf dem duennen Netz, eindeutig durchgefallen -> Abbruch VOR der dichten Wolke
             (RCPARK_LAGE_FRUEH=1 Standard, =hinweis nur melden, =0 aus)
  tore       kamera_abdeckung, lage_gps_pruefen, wolke_grundriss_pruefen; KORREKTUR: faellt GPS (rc 3) oder Grundriss A (rc 3) durch,
             sfm_lod2_ausrichten --loesung 1..max probieren, die erste Loesung, die ALLE Tore besteht, gilt; sonst Abbruch mit Bericht
  dach       tools/dach_vermessen.py (DOM1, mit Wolke)
  bauen      tools/bauen_abnehmen.sh <ziel> (Generator aus Vorlage = LoD2 + Dach)
  kanten     KERNMETHODE (15.11.): tools/kantenstufe.py - SfM-Kameras -> Stabilkarten -> Kanten-Tiefen-Sweep um den MODELLFREIEN Messkoerper (22.11.: 2 m vor bis 0,5 m hinter LoD2-flach + Wandversatz, Wolke nur Lage-Veto; vorher Vormodell = Kreis) -> 3D-Kanten-F1 + Liste fehlender Kanten
  fototor    tools/kameras_aus_buendel.py (K-<foto>.json) + Fotowahl; gemessen wird erst NACH dem letzten Bau (fototor_endstand: tools/foto_diff.py + foto_tor_bezug --stand endmodell, TOR77 04.12.2026)
  (in fototor: tools/kamera_plausibel.py --beiseite; nach fenster: tools/umriss_tor.py --eintragen; fassaden/fenster/seiten siehe modelle/PIPELINE_FASSADEN.md)
  seiten     tools/seiten_luecken.py --holen (Fotos fuer ungesehene Waende nachregistrieren, Tor tools/kameras_nachtragen_tor.py); sehen BELEGTE neue Kameras eine ungesehene Wand
             und steigt deren Abdeckung messbar: EIN Teillauf ab fenster bis seiten im selben Lauf (tools/seiten_wiederholung.py, 23.11.2026)
             + (26.11.) Zusatzfotos (objekt.json 'zusatzfotos', registriert): tools/abdeckung_meldung.py -> audit/abdeckung_meldung.{json,md,png}, Schritt abdeckung_zusatz rot/gruen, kein Abbruch
  draehte    tools/wolke_draehte.py: Draehte/Oberleitung + Fahnen (Draht als schmales Blatt) + Freiraum (SfM-Strahlen durch Gewirr vor der Wand) aus einer KOPIE der Wolke -> <daten>/wolke_anzeige/ (nur Anzeige;
             Original + Wolke-Tore unveraendert), Bericht audit/wolke_draehte.json + audit/wolke_draehte.jpg (24.11.2026, Nutzerbefund 1122 Nordseite)
  html       tools/modell_3d_html.py -> <daten>/<ziel>_3d.html (Wolke = gefilterte Kopie, wenn neuer als das Original)
  vergleich  optional --referenz-wolke: Abstand neue Wolke -> bewiesene Wolke (Median, Anteil < 0,5 m) = Konvergenzbeweis
  (am Ende) tools/konvergenz.py -> audit/konvergenz.jsonl + konvergenz.png: F1 grob/fein je Seite auf FESTEM Fotosatz, Status steigt/PLATEAU/kein Beleg
  (28.11.) RCPARK_STUFEN_PARALLEL=1 (Standard AUS): malplan + bestand_tor + konvergenz nebeneinander (tools/stufen_parallel.py, Graph + Kollisions-/Budget-Rueckfall);
             Job-Laeufe messen die Auslastung (tools/auslastung_messen.py) -> Stufe laufzeit: Kerne/GPU je Stufe, Leerlauf, Kosten, Top-5 parallelisierbar, REGRESSION
  (immer am Ende) tools/befundliste.py -> audit/befunde.json + audit/befunde/bNN.jpg: sichtbare Fehler je Ort/Art/Beleg/Werkzeug fuer die Agenten-Schleife
  (am Ende, 30.11.) tools/abweichungsfinder.py -> audit/abweichungen.json (+ Bilder in <daten>/abweichungen/kette): Abweichungen OHNE Zonen/Bezugsmodell, 3D-gebuendelt
             ueber >= 3 Fotos, nach Schwere (RCPARK_ABWEICHUNGSFINDER=aus schaltet ab)
Umgebung: venv-seg (s.o.) oder `tools/py tools/gesamtkette.py ...`; Teilschritte mit pycolmap ruft die Kette selbst mit venv-colmap.
Exit: 0 = Kette durchgelaufen, 2 = Datenplatte fehlt / modelle/<ziel>/objekt.json fehlt, 3 = keine Lage besteht alle Tore oder Platz zu knapp,
      4 = Stufe gescheitert (Fotos sammeln, SfM, Tor/Ausrichtung abgestuerzt) - Grund steht im Bericht (abbruch).
"""
import sys, os, re, json, glob, shutil, subprocess, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = "/media/oem/scan/venv-seg/bin/python"; PYC = "/media/oem/scan/venv-colmap/bin/python"
STUFEN = ["anlegen", "commons", "video", "vorpruefen", "sammeln", "sfm", "tore", "dach", "bauen", "kanten", "fototor", "fassaden", "fenster", "bauplan", "seiten", "draehte", "html", "vergleich", "druck"]


def farbdatei(w):
    """Farbdatei zur Punktdatei: punkte_modell_<obj>.npy -> punkte_farben_<obj>.npy, vereinte Wolke punkte_modell.npy -> punkte_farben.npy.
    Nie die Punktdatei selbst (27.11.2026: Austausch mit Unterstrich traf die vereinte Wolke nicht, Koordinaten gingen als Farben an draehte -> RGBA-Absturz)."""
    d, n = os.path.split(w); f = os.path.join(d, n.replace("punkte_modell", "punkte_farben", 1))
    return f if f != w else w + ".farben_fehlt"

UEBERNEHMEN = ["name", "ort", "lod2", "rahmen", "rahmen_wand", "koordinate_utm", "hoehe_m", "fotos_dir", "seiten_konvention", "bildquellen"]


class _Erg:                                                                  # wie subprocess.CompletedProcess (returncode, stdout)
    def __init__(self, rc, out): self.returncode, self.stdout = rc, out


_ABSCHLUSS = [None]                                                          # Abschlussfunktion des laufenden Kettenlaufs (fuer Abbrueche aus lauf())
DATEN = "/media/oem/scan"                                                    # Datenplatte: alles Grosse liegt hier (CLAUDE.md); Test: RCPARK_DATEN
_TB = {}                                                                     # 25.11.2026 TEILBAU (tools/bauteil_schleife.py, --teilbau PLAN): Plan des Teilbaus, sonst leer
TEILLAUF = os.environ.get("RCPARK_TEILLAUF") == "1"                          # 23.11.2026: Wiederholung nach dem Nachholen (seiten_wiederholen) - kein Nachholen, kein zweites Wiederholen, keine Schlussberichte


def KPF_TEST_AUS(ziel):
    """True nur, wenn RCPARK_PREFLIGHT=test_aus UND das Ziel ein Testobjekt '_schnelltest*' ist (Tests von Abbruchwegen hinter dem Preflight).
    Fuer jedes echte Objekt wirkungslos - der Preflight laesst sich in Kettenlaeufen nicht abschalten (25.11.2026)."""
    return os.environ.get("RCPARK_PREFLIGHT") == "test_aus" and str(ziel).startswith("_schnelltest")


KB_frisch = lambda p_, seit_: __import__("kette_beleg").frisch(p_, seit_)


def platz_fehler(pfade, min_gb=None):
    """Freier Platz auf den Dateisystemen, auf denen `pfade` WIRKLICH liegen (Verknuepfungen aufgeloest). '' = in Ordnung, sonst Fehlertext.
    17.11.2026: tools/platz_pruefen.py sieht nur / und die Datenplatte; kaufhaus_gk/pipe ist aber eine Verknuepfung auf eine externe Platte - voll oder nicht eingehaengt blieb unbemerkt
    (alle `os.path.exists(pipe/...)` sind dann einfach falsch, die Stufen wurden still uebersprungen)."""
    min_gb = float(os.environ.get("RCPARK_PLATZ_MIN_GB", "5")) if min_gb is None else min_gb
    for p in pfade:
        if os.path.islink(p) and not os.path.exists(p): return f"{p} ist eine Verknuepfung auf {os.path.realpath(p)} - Ziel fehlt (Platte nicht eingehaengt?)"
        q = os.path.realpath(p)
        while not os.path.exists(q) and q != os.path.dirname(q): q = os.path.dirname(q)
        frei = shutil.disk_usage(q).free / 1e9
        if frei < min_gb: return f"nur {frei:.1f} GB frei auf der Platte von {p} (-> {os.path.realpath(p)}), Grenze {min_gb:g} GB"
    return ""


def platte_fehler(daten=None):
    """Die Datenplatte muss eingehaengt sein, sonst legt `os.makedirs` die Kettenordner still auf der Systemplatte an (dort ist kein Platz fuer SfM/Wolken)."""
    daten = daten or os.environ.get("RCPARK_DATEN", DATEN)
    return "" if os.path.ismount(daten) else f"Datenplatte {daten} ist nicht eingehaengt - die Kette wuerde ihre Ordner auf der Systemplatte anlegen"


def frisch(pfad, seit):
    """True, wenn die Datei existiert und seit dem Zeitpunkt `seit` (time.time() vor dem Stufenstart) geschrieben wurde - sonst ist sie die Ausgabe eines FRUEHEREN Laufs."""
    return os.path.exists(pfad) and os.path.getmtime(pfad) >= seit - 2.0


def fein_paar(P, FV):
    """--fein-Argumente (Buendel + passender Bildordner) fuer fassaden_kette/tiefe_lokal. 21.11.2026 (Kettenlauf 1121o/p: 'fein 0 %', 1172 s umsonst):
    frueher dicht/sparse (ENTZERRT, PINHOLE 1200x1600) + Originalfotos (verzerrt, 3000x4000) -> Geometriefilter verwarf alles.
    Jetzt: das VERZERRTE Quellbuendel der dichten Wolke (sfm/sparse_dicht, sonst sfm/sparse/0 - dicht/sparse ist dessen Entzerrung, gleiche Posen,
    also derselbe Rahmen wie dicht/fused.ply und SFM-AUSRICHTUNG) + Originalfotos in voller Aufloesung; sonst dicht/sparse + dicht/images (nur 1600 px).
    tiefe_lokal.paar_pruefen bricht bei einem unpassenden Paar mit rc 2 ab."""
    for q in (os.path.join(P, "sfm", "sparse_dicht"), os.path.join(P, "sfm", "sparse", "0")):
        if os.path.exists(os.path.join(q, "images.bin")) and os.path.isdir(FV): return ["--fein", q, FV]
    dd = os.path.join(P, "dicht")
    if os.path.exists(os.path.join(dd, "sparse", "images.bin")) and os.path.isdir(os.path.join(dd, "images")): return ["--fein", os.path.join(dd, "sparse"), os.path.join(dd, "images")]
    return []
import fliessband as _FB                         # 01.12.2026 FLIESSBAND (Standard AN seit 01.12. mittags; RCPARK_PLANER=0 oder RCPARK_FLIESSBAND=0 aus): Tore nebenher auf Schnappschuss
import ressourcen_prognose as _RP                # 06.12.2026 PROGNOSE-BERICHT (Stufe 1, Doku/projekt/betrieb/ressourcen-prognose.md): Prognose + Messung je Stufe, steuert nichts
import vorziehen as _VZ                        # 01.12.2026 VORZIEHEN (Ablaufplaner Echtbetrieb, Standard AN wie Fliessband; RCPARK_VORZIEHEN=0 aus): Stufen ausser der Reihe im Overlay
from speicher_muster import SPEICHER_MUSTER      # 23.11.2026: gemeinsames Muster mit der Fehlschlag-Marke von seiten_luecken (Speichermangel sperrt dort nicht mehr)


def speichermangel(rc, ausgabe, kernel_oom=False):
    """21.11.2026 (Nutzer: "immer wenn du wegen Speichermangel scheiterst, dann musst du im Lauf wiederholen"): Stufe scheiterte am Speicher (RAM oder GPU)?
    rc < 0 (vom System beendet: 9 = OOM-Killer, 6 = Abbruch nach fehlgeschlagener Anforderung), Speicher-Meldung in der Ausgabe (auch von Teilwerkzeugen) oder Kernel-OOM waehrend der Stufe."""
    if rc in (0, None): return False
    return rc in (-9, -6, 137, 134) or kernel_oom or bool(SPEICHER_MUSTER.search(ausgabe or ""))


def _kernel_oom_seit(t0):
    try:
        o = subprocess.run(["journalctl", "-k", "--since", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0)), "--no-pager", "-q"], capture_output=True, text=True, timeout=20).stdout
        return bool(re.search(r"out of memory|oom-kill|page allocation failure", o, re.I))
    except Exception: return False


def _speicher_abwarten(min_mb=3000, max_s=600):
    t_ = time.time()
    while time.time() - t_ < max_s:
        try: frei = int([z.split()[1] for z in open("/proc/meminfo") if z.startswith("MemAvailable")][0]) // 1024
        except Exception: return
        if frei >= min_mb: return
        time.sleep(15)


def lauf(B, name, cmd, log, ok=(0,), timeout=None, platz=()):
    """Stufe mit Wiederholung bei Speichermangel (RCPARK_SPEICHER_WIEDERHOL, Standard 2): erst warten, bis >= 3 GB RAM frei sind (hoechstens 10 min), dann dieselbe Stufe neu."""
    if _TB:                                                                  # TEILBAU: nur die Stufen des Bauteils (+ Bau/Tore) rechnen, sonst rc des eingefrorenen Laufs
        e_ = __import__("bauteil_schleife").entscheid(_TB, name)
        if e_ is not None: B["schritte"].append(dict(stufe=name, ok=True, eingefroren=True, rc_voll=e_[0])); return e_
    if __import__("threading").current_thread() is __import__("threading").main_thread():      # 01.12.2026 VORZIEHEN (tools/vorziehen.py): Vorkommen zaehlen, Befehl merken,
        k_vz = _VZ.schluessel(name); _befehl_merken(B, k_vz, cmd, ok)           # vorgezogenes Ergebnis an DIESER Stelle uebernehmen (sonst rechnen), Plan-Stufen vor dieser starten
        if _VZ._PLAN: _VZ.starten(B, k_vz, log, lauf, notiz)               # 07.12.2026: VOR dem Uebernehmen - sonst startete nie, was vor einer selbst vorgezogenen
        r_vz = _VZ.an_der_stelle(B, log, k_vz, cmd, ok, notiz) if _VZ._PLAN else None      # Stufe starten sollte (Kette s2 vor s1, s3 vor s2: s3 lief seriell)
        if r_vz is not None: return r_vz
    if _FB.laeuft(): _FB.vor_stufe(name)                                     # 01.12.2026 FLIESSBAND (tools/fliessband.py): Stufe passt neben das Tor nebenher? sonst warten
    n_ = int(os.environ.get("RCPARK_SPEICHER_WIEDERHOL", "2")); bw_ = _bau_wirkung_vorher(cmd)      # 25.11.2026 BAU-WIRKUNG (tools/bau_wirkung.py): nach der Bau-Stufe neues/plausibles STL, sonst Abbruch
    rp_ = _RP.vor(B, name, nebenlaeufig=__import__("threading").current_thread() is not __import__("threading").main_thread() or bool(_FB.laeuft()))   # 06.12.2026 PROGNOSE-BERICHT
    try:                                                                     # (tools/ressourcen_prognose.py, Stufe 1): nur eigene Datei, steuert nichts, wirft nie
        for v_ in range(n_ + 1):
            t0_ = time.time(); rc_, out_ = _lauf_einmal(B, name, cmd, log, ok, timeout, platz)
            if rc_ in ok or v_ >= n_ or not speichermangel(rc_, out_, _kernel_oom_seit(t0_)):
                if bw_: _bau_wirkung_nachher(bw_, name, B)
                return rc_, out_
            if B.get("schritte"): B["schritte"][-1]["speicher_wiederholung"] = v_ + 1
            print(f"    SPEICHERMANGEL in {name} (rc {rc_}) - warte auf freien Speicher und wiederhole ({v_ + 1}/{n_})", flush=True)
            _speicher_abwarten()
        return rc_, out_
    finally: _RP.nach(rp_, B, name)


def vorziehen_laden(ziel, D, env=None):
    """VORZIEHEN-Plan laden (tools/vorziehen.py). Voller Lauf: Plan Doku/projekt/pipeline/vorziehen_<ziel>.json, Overlay ueber Repo/Daten/Bestand.
    07.12.2026 TEILBAU/KURZKETTE (kurz_20261207_181903: 44,4 min seriell, Last 4/28, GPU 0 % - Planer/Vorziehen wurden im Teilbau nie geladen): Plan aus
    RCPARK_VORZIEHEN_PLAN (tools/kurzkette.vorzieh_plan: frueherer Kurzlauf + Spur des vollen Laufs), EINE Overlay-Wurzel = Ausgabeordner des Teilbaus
    (Repo-Kopie + Daten liegen darunter), Arbeitsordner = ROOT (<aus>/repo). Ohne Variable: linear, Zeile nennt den Grund. -> Zeile fuer Log/Bericht."""
    env = os.environ if env is None else env
    if _TB:
        p = env.get("RCPARK_VORZIEHEN_PLAN")
        if not p: return "VORZIEHEN: Teilbau ohne Plan (RCPARK_VORZIEHEN_PLAN nicht gesetzt, tools/kurzkette.vorzieh_plan) - Stufen linear"
        return _VZ.laden(ziel, [_TB.get("aus") or os.path.dirname(D)], env=env, pfad=p, cwd=ROOT)
    return _VZ.laden(ziel, [ROOT, D, os.path.join(env.get("RCPARK_BESTAND_DATEN", "/media/oem/rcdaten/rc-park_bestand"), ziel)], env=env)


def _befehl_merken(B, key, cmd, ok=None):
    """01.12.2026 VORZIEHEN: voller Befehl je Stufe/Vorkommen -> <daten>/stufen_befehle.jsonl (das Kettenlog kuerzt auf 220 Zeichen; Plan des naechsten Laufs,
    tools/vorziehen.py --plan --befehle). Nie ein Kettenfehler."""
    try:
        with open(os.path.join(os.path.dirname(B["_pfad"]), "stufen_befehle.jsonl"), "a") as f:
            f.write(json.dumps(dict(job=os.environ.get("RCPARK_JOB", ""), zeit=time.strftime("%Y-%m-%d %H:%M:%S"), schluessel=key, argv=[str(c) for c in cmd],
                                **({} if ok is None else dict(ok=[int(x) for x in ok]))), ensure_ascii=False) + "\n")   # 16.12. P-O: ok je Stufe fuer den Kettenblock (rc 3 = regulaer)
    except Exception: pass


def platz_tor_rc():
    """rc von tools/platz_pruefen.py (Platztor vor jeder Stufe). 24.11.2026: Tests der Kette (test_kette_stabil, Heredoc 'Kette lauf()/Kameraregeln', test_speicher_wiederholung)
    scheiterten mit 'PLATZ ZU KNAPP', nur weil die ECHTE Root-Platte voll war (und platz_pruefen startete dabei sogar das Aufraeumen). Tests setzen RCPARK_PLATZ_TOR=test_ersetzt
    -> rc 0 ohne Plattenblick. Nur der Test des Platztors selbst (tools/test_platz_tor_ersetzt.py) laesst es weg. Nie in Kettenlaeufen setzen."""
    if os.environ.get("RCPARK_PLATZ_TOR") == "test_ersetzt": return 0
    return subprocess.run(["python3", os.path.join(ROOT, "tools", "platz_pruefen.py")], capture_output=True).returncode


def _code_stand_stufe(name, cmd):
    """CODE-STAND (fein) der Werkzeuge einer Stufe BEIM START (25.11.2026, Teilbau-Schleife tools/bauteil_schleife.py): einfrieren braucht den Code-Stand, mit dem die
    Stufe WIRKLICH lief - nachtraegliche Aenderungen im Arbeitsbaum (mtime nach dem Laufstart) machten ihn sonst unbekannt. Kostet ~0,3 s je Stufe; nie ein Kettenfehler."""
    if _TB or name.startswith(("bauen", "abnahme")): return {}
    w = sorted({os.path.basename(c) for c in cmd if isinstance(c, str) and re.fullmatch(r"tools/\w+\.(py|sh)", c)})
    if not w: return {}
    try: cs_, te_ = __import__("code_stand").stand_und_teile(*w, wurzel=os.path.join(ROOT, "tools")); return dict(werkzeuge_lauf=w, code_stand_fein=cs_, code_stand_teile=te_)   # teile: je Datei, fuer die Begruendung im Teilbau
    except Exception as x: return dict(werkzeuge_lauf=w, code_stand_fehler=f"{type(x).__name__}: {x}"[:200])


def _scache_an():
    """30.11.2026 STUFEN-CACHE (Schalter RCPARK_STUFEN_CACHE=1, Standard AUS; tools/stufen_spur_cache.py): je Stufe Treffer -> Ausgaben + stdout zurueck statt rechnen."""
    # 17.12.2026 (Nutzer: "du nutzt noch nicht mal Cache"): 'not _TB' schloss JEDE Kurzkette (Teilbau) seit Einfuehrung aus. Teilbau jetzt erlaubt, wenn die
    # Laufwurzel gesetzt ist (RCPARK_STUFEN_CACHE_WURZEL, kurzkette.beschleuniger_umgebung): Schluessel/Pfade/Textinhalt mit Platzhalter <LAUF>.
    return (os.environ.get("RCPARK_STUFEN_CACHE") == "1" and (not _TB or bool(os.environ.get("RCPARK_STUFEN_CACHE_WURZEL")))
            and os.environ.get("RCPARK_SPUR_AKTIV") != "1")


def _spur_vorher(B, name, erzwingen=False):
    """28.11.2026 STUFEN-SPUR (Schalter RCPARK_STUFEN_SPUR=1, Standard AUS; nur Messlaeufe): Stufe unter strace (tools/datei_spur.py) -> Pfad der rohen Spur, sonst None.
    Ergebnis je Stufe eine Zeile in RCPARK_STUFEN_SPUR_AUS (Standard <daten>/stufen_spur.jsonl) -> tools/stufen_graph.py (echte Lese-/Schreibmengen, unabhaengige Stufen)."""
    if (os.environ.get("RCPARK_STUFEN_SPUR") != "1" and not erzwingen) or (_TB and not erzwingen): return None   # 17.12.: Teilbau + Stufen-Cache (erzwingen) erlaubt
    if not __import__("datei_spur").verfuegbar() or os.environ.get("RCPARK_SPUR_AKTIV") == "1": return None
    import tempfile
    fd, p = tempfile.mkstemp(prefix=f"spur_{re.sub(r'[^A-Za-z0-9_]', '_', name)[:40]}_", suffix=".txt", dir="/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else None); os.close(fd)
    return p


def _spur_nachher(B, name, sp, e, cache=None):
    """Rohe Spur -> Zusammenfassung (Bibliotheken/venvs weg) -> eine jsonl-Zeile; rohe Datei loeschen. Nie ein Kettenfehler.
    cache = (cmd, t0, stdout) bei RCPARK_STUFEN_CACHE=1: volle Zusammenfassung -> Eintrag (tools/stufen_spur_cache.speichern), nur wenn die Stufe ok war."""
    try:
        import datei_spur as DS_
        if not os.path.exists(sp) or os.path.getsize(sp) == 0:                                   # 04.12.2026 KET81: leere Spur = strace lief nicht -> nie ein Eintrag ohne Eingaben
            e["spur_fehler"] = "Spur leer (strace lief nicht) - kein Cache-Eintrag/Spurzeile"; print(f"    STUFEN-SPUR {name}: {e['spur_fehler']}", flush=True); return
        Z_ = DS_.zusammenfassen(DS_.lesen(sp), ohne=("/tmp",))
        if cache is not None:
            if e.get("ok") and e.get("rc") != 124:
                try:
                    t_c = time.time(); i_, g_ = __import__("stufen_spur_cache").speichern(name, cache[0], os.environ, Z_, cache[1], e.get("rc"), cache[2], cache[3] if len(cache) > 3 else None)
                    e["cache"] = ("eintrag " + i_) if i_ else ("kein Eintrag: " + g_)[:200]; e["cache_s"] = round(time.time() - t_c, 1)
                except Exception as x: e["cache"] = f"kein Eintrag: {type(x).__name__} {x}"[:200]
            else: e["cache"] = "kein Eintrag: Stufe nicht ok"
            print(f"    STUFEN-CACHE {name}: {e['cache']}" + (f" ({e['cache_s']} s)" if "cache_s" in e else ""), flush=True)
        if os.environ.get("RCPARK_STUFEN_SPUR") != "1": return
        weg_ = ("/usr/", "/lib/", "/etc/", "/opt/", os.path.expanduser("~/.venvs/"), "/media/oem/scan/venv-", os.path.expanduser("~/.cache/"))
        Z_ = {k: [p for p in v if not p.startswith(weg_)] for k, v in Z_.items()}
        aus = os.environ.get("RCPARK_STUFEN_SPUR_AUS") or os.path.join(os.path.dirname(B["_pfad"]), "stufen_spur.jsonl")
        with open(aus, "a") as f: f.write(json.dumps(dict(stufe=name, start=e.get("start"), sekunden=e.get("sekunden"), rc=e.get("rc"), **Z_), ensure_ascii=False) + "\n")
        e["spur"] = {k: len(v) for k, v in Z_.items()}
    except Exception as x: e["spur_fehler"] = f"{type(x).__name__}: {x}"[:200]
    finally:
        if os.path.exists(sp): os.remove(sp)


def _warten_rusage(p):
    """10.12.2026 M2 (Kurzlauf kurz_20261210_004631: 9 Stufen 'Bedarf ungemessen', alle < 2 Auslastungsproben a ~10 s; Hauptfaden wartete deshalb 256 s auf
    vorgezogene Stufen): Stufenprozess per os.wait4 einsammeln statt p.wait() -> gleicher rc, dazu ru_maxrss = RAM-Spitze des groessten Einzelprozesses
    (Stufenprozess + eingesammelte Nachfahren) in MiB. Misst nur, steuert nichts. Schon anderweitig eingesammelt (Zeitlimit-Faden) -> p.wait(), None."""
    try: _, st_, ru_ = os.wait4(p.pid, 0)
    except ChildProcessError: p.wait(); return None
    if p.returncode is None: p.returncode = os.waitstatus_to_exitcode(st_)
    return int(round(ru_.ru_maxrss / 1024))


def _lauf_einmal(B, name, cmd, log, ok=(0,), timeout=None, platz=(), _spur_rueckfall=None):
    """Eine Stufe starten. 16.11.2026 (Stabilisierung): Ausgabe laeuft ZEILENWEISE ins Log (vorher erst am Stufenende - eine 30-Minuten-Stufe war blind, ein Haenger nicht zu erkennen);
    Zeitlimit je Stufe (Standard RCPARK_STUFE_MAX_S = 3 h, die Prozessgruppe wird beendet) - ein Haenger auf einem Kern hielt am 16.11. die Kette stundenlang an."""
    import threading, signal
    if platz_tor_rc() != 0:      # Platztor VOR jeder Stufe (16.11.2026: Systemplatte lief mitten im Lauf unter 5 GB, die Stufe danach scheiterte halb)
        e = dict(stufe=name, rc=3, ok=False, sekunden=0, fehler="PLATZ ZU KNAPP vor Stufenstart (tools/platz_pruefen.py) - Kette haelt an"); B["schritte"].append(e); __import__("json_sicher").schreiben(B["_pfad"], B); print("    FEHLER: " + e["fehler"], flush=True)
        if _ABSCHLUSS[0] and __import__("threading").current_thread() is __import__("threading").main_thread(): _ABSCHLUSS[0](3)   # 17.11.2026 (01.12.: nie aus dem Fliessband-Faden): auch dieser Abbruch schreibt 'lauf_ergebnis' (sonst steht im Bericht das Ergebnis des VORIGEN Laufs)
        raise SystemExit(3)
    pf_ = platz_fehler(platz) if platz else ""
    if pf_:                                                                                           # 17.11.2026: Stufe schreibt auf eine andere Platte (Verknuepfung) - dort pruefen; kein Abbruch der Kette, die Stufe gilt als gescheitert
        e = dict(stufe=name, rc=3, ok=False, sekunden=0, fehler="PLATZ/PLATTE: " + pf_ + " - Stufe nicht gestartet"); B["schritte"].append(e); __import__("json_sicher").schreiben(B["_pfad"], B); print("    FEHLER: " + e["fehler"], flush=True); return 3, ""
    cs_ = _code_stand_stufe(name, cmd)
    t0 = time.time(); m0_ = time.monotonic(); zk_ = ["aus", None]   # 18.12.2026 WANDUHR je Stufe (tools/stufen_zeiten.py): zk_ = (Cache-Ergebnis, Grund-Klasse)
    print(f"[{time.strftime('%H:%M:%S')}] {name}: {' '.join(cmd)[:220]}", flush=True); timeout = timeout or float(os.environ.get("RCPARK_STUFE_MAX_S", "10800")); teile = []; abgelaufen = []; ram_max_ = None
    with open(log, "a") as L:
        L.write(f"\n=== {name}  [{time.strftime('%Y-%m-%d %H:%M:%S')}]\n"); L.flush()
        sc_ = _scache_an(); tr_ = None; vor_ = {}
        if sc_:                                                                                       # 30.11.2026 RCPARK_STUFEN_CACHE=1: Treffer -> nicht rechnen
            try:
                import stufen_spur_cache as SSC_
                t_c = time.time(); E_, gr_ = SSC_.suchen(name, cmd)
                if E_ is not None: tr_ = (E_, SSC_.wiederherstellen(E_), round(time.time() - t_c, 1)); zk_[:] = ["TREFFER", None]
                else:
                    zk_[:] = ["rechnen", __import__("stufen_zeiten").grund_klasse(gr_)]
                    vor_ = SSC_.vorher(name)                                                          # 06.12.2026 In-place-Stufen: Eingangs-Abdruck VOR dem Lauf (liest+ueberschreibt dieselbe Datei)
                    print(f"    STUFEN-CACHE {name}: rechnen ({'; '.join(gr_[:2]) if gr_ else 'kein Eintrag'}; Pruefung {time.time() - t_c:.1f} s)"[:400], flush=True)
            except Exception as x: tr_ = None; zk_[:] = ["rechnen", "Pruefung gescheitert"]; print(f"    STUFEN-CACHE {name}: rechnen (Pruefung/Zurueckschreiben gescheitert: {type(x).__name__} {x})"[:300], flush=True)
        if tr_ is not None:
            z_ = f"STUFEN-CACHE {name}: TREFFER {tr_[0]['id']} - Eingaben unveraendert, {len(tr_[0]['ausgaben'])} Ausgaben + stdout + rc {tr_[0]['rc']} zurueck in {tr_[2]} s (damals {tr_[0].get('lauf_s')} s gerechnet); NICHT neu gerechnet"
            print("    " + z_, flush=True); L.write(z_ + "\n" + tr_[1]); L.flush(); teile = [tr_[1]]; sp_ = None
        eigen_ = __import__("datei_spur").spur_von(cmd) if tr_ is None else None                     # 04.12.2026 KET81: Befehl hat schon eine eigene Spur (Fliessband) -> keine zweite Huelle
        if eigen_ and (sc_ or os.environ.get("RCPARK_STUFEN_SPUR") == "1"):                        # (strace in strace: PTRACE_TRACEME EPERM, 1204i endmodell_tor/konvergenz rc 1)
            z_ = f"STUFEN-SPUR {name}: keine zweite Spur (Befehl laeuft schon unter eigener strace-Spur {eigen_}, z. B. Fliessband) - kein Stufen-Cache-Eintrag/Spurzeile"
            print("    " + z_, flush=True); L.write(z_ + "\n"); L.flush()
        sp_ = None if (tr_ is not None or eigen_ or _spur_rueckfall) else _spur_vorher(B, name, erzwingen=sc_)   # 28.11.2026 RCPARK_STUFEN_SPUR=1: Lese-/Schreibmenge je Stufe (tools/datei_spur.py)
        p = None if tr_ is not None else subprocess.Popen(cmd if not sp_ else __import__("datei_spur").befehl(cmd, sp_), cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True,
                             env=None if not sp_ else dict(os.environ, **{__import__("datei_spur").SPUR_AKTIV: "1"}))
        def _stop():
            abgelaufen.append(1)
            try:
                os.killpg(p.pid, signal.SIGTERM)
                try: p.wait(timeout=10)
                except subprocess.TimeoutExpired: pass
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
        if p is not None:
            uhr = threading.Timer(timeout, _stop); uhr.daemon = True; uhr.start()
            for z in p.stdout: teile.append(z); L.write(z); L.flush()
            ram_max_ = _warten_rusage(p); uhr.cancel()
        if abgelaufen: L.write(f"ZEITLIMIT {timeout:.0f} s ueberschritten - Stufe beendet\n")
    r = _Erg((p.returncode if p is not None else tr_[0]["rc"]) if not abgelaufen else 124, "".join(teile) + (f"\nZEITLIMIT {timeout:.0f} s ueberschritten - Stufe beendet" if abgelaufen else ""))
    DS_ = __import__("datei_spur")
    if (sp_ or DS_.spur_von(cmd)) and r.returncode not in ok and not abgelaufen and DS_.ptrace_fehler(r.stdout):   # 04.12.2026 KET81: nie still rc 1 -
        if sp_ and os.path.exists(sp_): os.remove(sp_)                                                            # strace konnte nicht anhaengen -> einmal OHNE Spur
        g_ = f"SPUR-RUECKFALL {name}: strace konnte nicht anhaengen (PTRACE, rc {r.returncode}) - Stufe wird einmal OHNE strace wiederholt (keine Lesemenge, kein Cache-Eintrag)"
        print("    " + g_, flush=True)
        with open(log, "a") as L: L.write(g_ + "\n")
        return _lauf_einmal(B, name, DS_.ohne_spur(cmd), log, ok, timeout, platz, _spur_rueckfall=g_)
    e = dict(stufe=name, rc=r.returncode, ok=r.returncode in ok, sekunden=round(time.time() - t0), start=round(t0, 1), ende=r.stdout.strip().splitlines()[-3:] if r.stdout.strip() else [], **cs_)
    if _spur_rueckfall: e["spur_rueckfall"] = _spur_rueckfall
    if p is not None and ram_max_ is not None: e["ram_max_prozess_mb"] = ram_max_
    if r.returncode != 0 and "Traceback (most recent call last)" in r.stdout: e["ok"] = False; e["fehler"] = "Python-Absturz: " + ([z_ for z_ in r.stdout.strip().splitlines() if re.match(r"^[\w.]*(Error|Exception|Exit|Interrupt)\b", z_)] or r.stdout.strip().splitlines())[-1][:200]; print("    FEHLER: " + e["fehler"], flush=True)      # 16.11.2026: mehrere Stufen lassen rc 1/3/4 als Hinweis gelten - ein Absturz ist nie ein Hinweis
    if r.returncode < 0: e["ok"] = False; e["fehler"] = f"vom System beendet (Signal {-r.returncode}" + (", vermutlich Arbeitsspeicher voll" if r.returncode == -9 else "") + ")"; print("    FEHLER: " + e["fehler"], flush=True)      # 17.11.2026: rc -9 stand ohne Erklaerung im Bericht
    if "tools/bauen_abnehmen.sh" in cmd and "ERGEBNIS:" not in r.stdout: e["ok"] = False; e["fehler"] = "Bau/Abnahme lief nicht bis zur Ergebniszeile (Generator abgestuerzt oder vom System beendet?) - rc 1 heisst hier NICHT 'nur Pruefstand rot'"; print("    FEHLER: " + e["fehler"], flush=True)      # 16.11.2026: rc 1 galt als bestanden, ein Python-Absturz im Generator gibt aber auch rc 1
    if tr_ is not None: e["cache"] = "treffer " + tr_[0]["id"]; e["cache_s"] = tr_[2]
    try:   # 18.12.2026: Wanduhr (monotone Uhr + Wanduhrzeit), Faden, Cache-Ergebnis -> stufen_zeiten.json am Laufende; nie ein Kettenfehler
        e.update(__import__("stufen_zeiten").zeitfelder(m0_, t0, time.monotonic(), time.time(), "haupt" if threading.current_thread() is threading.main_thread() else "vorgezogen",
                                                         zk_[0], zk_[1], tr_[0].get("lauf_s") if tr_ is not None else None))
    except Exception as x: e["zeiten_fehler"] = f"{type(x).__name__}: {x}"[:120]
    if sp_: _spur_nachher(B, name, sp_, e, cache=(cmd, t0, r.stdout, vor_) if sc_ else None)
    B["schritte"].append(e); __import__("json_sicher").schreiben(B["_pfad"], B)
    print(f"    rc {r.returncode} ({e['sekunden']} s) {' | '.join(e['ende'])[:300]}", flush=True); return r.returncode, r.stdout


def _bau_wirkung_vorher(cmd):
    """Vor einer Bau-Stufe (bauen_abnehmen.sh <ziel> ohne --nur-pruefen): STL-Pfad, Startzeit und Code-Stand des Generators (tools/bau_wirkung.py); sonst None.
    Teilbau (tools/bauteil_schleife.py) nicht: eigener Ausgabeordner/eingefrorener Stand."""
    if _TB or "tools/bauen_abnehmen.sh" not in cmd or "--nur-pruefen" in cmd: return None
    try:
        import bau_wirkung as BW
        ziel = cmd[cmd.index("tools/bauen_abnehmen.sh") + 1]; obj = json.load(open(os.path.join(ROOT, "modelle", ziel, "objekt.json")))
        stl = os.path.join(ROOT, obj.get("stl") or os.path.join("modelle", "stl", f"{ziel}_1-87.stl"))
        return BW.vorher(stl, BW.generator_datei(ROOT, obj, ziel), wurzel=os.path.join(ROOT, "tools"),
                         begleit=[os.path.join(ROOT, "modelle", ziel, "elemente.json")])      # 04.12. R4: Bauteilliste mitvergleichen (1204e Fehlalarm)
    except Exception as x: print(f"    HINWEIS Bau-Wirkung nicht vorbereitet: {type(x).__name__} {x}"[:200], flush=True); return None


def _bau_wirkung_nachher(v, name, B):
    """Nach der Bau-Stufe (nach allen Speicher-Wiederholungen, lauf()): rote Befunde (R1 STL fehlt/leer, R2 nicht neu geschrieben, R3 Bruchteil frueherer Bauten,
    R4 gleicher Inhalt trotz neuem Generator-Code) -> letzter Schritt rot, Zeilen FEHLER BAU_WIRKUNG, Abbruch der Kette (SystemExit 3)."""
    import bau_wirkung as BW
    rot = BW.nachher(v, name, os.path.join(os.path.dirname(B["_pfad"]), "bau_wirkung.json"))
    if not rot: return
    if B.get("schritte"): e = B["schritte"][-1]; e["ok"] = False; e["fehler"] = "BAU_WIRKUNG: " + " | ".join(rot)[:600]; e["bau_wirkung"] = rot
    __import__("json_sicher").schreiben(B["_pfad"], B)
    for z_ in rot: print(f"FEHLER BAU_WIRKUNG {name}: {z_}", flush=True)                             # (1122ze: 4,5 h am alten STL, 1122u: leeres STL mit rc 0) - nie Stunden am falschen Modell weiterrechnen
    print(f"ABBRUCH: Bau-Stufe {name} ohne Wirkung - Folgestufen wuerden ein falsches Modell messen (Stand {os.path.join(os.path.dirname(B['_pfad']), 'bau_wirkung.json')})", flush=True)
    if _ABSCHLUSS[0]: _ABSCHLUSS[0](3)
    raise SystemExit(3)


_BAU_OFFEN = [None]
_FOTOTOR_WAHL = []                                                        # 04.12.2026 TOR77: Fotowahl der Stufe fototor -> fototor_endstand() nach dem letzten Bau


def bauen(B, name, ziel, log, zwischen=True):
    """Bau einer Kettenstufe. 21.11.2026 (Tempo, Kettenlauf 1121o: bauen_mit_fassaden/fenstern/bauplan/wolkenkoerpern je ~125 s, davon der groessere Teil Abnahme):
    Jeder dieser Bauten wird gebraucht - die naechste Stufe liest das STL (mono/fenster_ortho --stl, umriss_tor, koerper_schleife, ebenen_abweichung, kantenstufe) -,
    die ABNAHME (Pruefstand, Hoehen-Tor, Modell neben Foto, Umriss-Tor, Sichtblatt) aber nur fuer den letzten. zwischen=True -> RCPARK_NUR_BAUEN=1 (nur Generator,
    gleiches STL), die volle Abnahme holt abnahme_nachholen() auf dem ENDSTAND nach (kein Tor faellt weg). RCPARK_ZWISCHENABNAHME=1 = alter Ablauf (Abnahme nach jedem Bau)."""
    nur = zwischen and os.environ.get("RCPARK_ZWISCHENABNAHME") != "1"; alt = os.environ.get("RCPARK_NUR_BAUEN")
    if nur: os.environ["RCPARK_NUR_BAUEN"] = "1"
    try: r = lauf(B, name, ["bash", "tools/bauen_abnehmen.sh", ziel], log, ok=(0, 1))
    finally:
        if alt is None: os.environ.pop("RCPARK_NUR_BAUEN", None)
        else: os.environ["RCPARK_NUR_BAUEN"] = alt
    _BAU_OFFEN[0] = name if nur else None
    return r


def ebenen_schleife_stufe(B, ZR, Z, D, fo, KD, eb_, W, ziel, log, gp_):
    """27.11.2026 K7 (modelle/SPEC_VERFAHREN_RUNPOD_2026-11-27.md; modelle/METHODE_EBENEN_BAUPLAN.md Schritte 1 + 6): SCHALTER RCPARK_EBENEN_SCHLEIFE=1, Standard AUS
    (laufende Nachtkette/Bestand unberuehrt). Modell aus gemessenen Kanten statt Kanten aus dem Modell:
      (1) Ebenenfinder Schichtstapel (tools/ebenen_stapel.py -> ebenen_bauplan.py --stapel; Spitzen der Punktzahl + Wolke >= 80 %) -> <daten>/ebenen_stapel/ebenen.json
          (rc 3 = keine bestaetigte Zusatzebene -> die Ebenen der Stufe bauplan_ebenen);
      (2) Abweichungsschleife (tools/ebenen_schleife.py --neu_eigene --ohne_wandversatz: je Runde der groesste Fleck, Umbau nur bei steigender Kennzahl seiner Ebene, keine
          andere faellt, Wolke faellt nicht, erfundene Modellkanten steigen nicht; Wand setzt weiter wandlage_fotokanten.py).
    Guard/Fallback: Abbruch der Schleife (rc 2/Absturz) -> audit/schleife_korrekturen.json auf den Stand VOR der Schleife zurueck und neu bauen (= alter Weg).
    Gebaut wird ueber bauen() nur, wenn sich die Korrekturen geaendert haben. -> dict fuer erg_ (None = Schalter aus)."""
    if os.environ.get("RCPARK_EBENEN_SCHLEIFE") != "1": return None
    erg = {}
    if not (os.path.exists(os.path.join(eb_, "ebenen.json")) and os.path.exists(gp_)):
        notiz(B, "bauplan_ebenen_schleife", False, fehler=f"{eb_}/ebenen.json oder Generator fehlt - Schleife nicht gerechnet (alter Weg)"); return erg
    wo_ = ["--wolke", W] if W and os.path.exists(W) else []; st_ = os.path.join(D, "ebenen_stapel"); ein_ = eb_
    erg["ebenen_stapel_rc"] = lauf(B, "bauplan_ebenen_stapel", [PY, "-W", "ignore", "-I", "tools/ebenen_stapel.py", ZR, fo, KD, eb_, st_] + wo_, log, ok=(0, 3))[0]
    if erg["ebenen_stapel_rc"] == 0 and os.path.exists(os.path.join(st_, "ebenen.json")): ein_ = st_
    kp = os.path.join(Z, "audit", "schleife_korrekturen.json"); alt = open(kp).read() if os.path.exists(kp) else None
    rc = lauf(B, "bauplan_ebenen_schleife", [PY, "-W", "ignore", "-I", "tools/ebenen_schleife.py", ZR, ein_, "--neu_eigene", "--ohne_wandversatz"] + wo_, log, ok=(0, 3))[0]
    erg.update(ebenen_schleife_rc=rc, ebenen_schleife_ebenen=os.path.relpath(ein_, D))
    if rc not in (0, 3):                                                   # Abbruch: Korrekturen eines halben Laufs (Kandidat 'angenommen' None) nie bauen
        if alt is None:
            if os.path.exists(kp): os.remove(kp)
        else: open(kp, "w").write(alt)
        notiz(B, "bauplan_ebenen_schleife_fallback", False, fehler=f"ebenen_schleife rc {rc} - Korrekturen auf den Stand vor der Schleife zurueck, Neubau (alter Weg)")
        bauen(B, "bauen_nach_ebenen_schleife_abbruch", ziel, log); erg["ebenen_schleife_fallback"] = True; return erg
    neu = open(kp).read() if os.path.exists(kp) else None
    if neu != alt: bauen(B, "bauen_mit_ebenen_schleife", ziel, log)
    return erg


def mono_waende(B, FK, Z, ZR, stl_m, log):
    """Stufe 'mono' je Wand (tools/relief_aus_fotos_mono.py, Depth Anything V2 Small; Laeufe 1128c: 7 Waende 334 s nacheinander). -> (mono_w, mono_v, mono_u); schreibt w_['mono'] in FK.
    28.11.2026 PARALLELGRUPPE 'mono' (Schalter RCPARK_STUFEN_PARALLEL=1, Standard AUS): je Wand liest das Werkzeug relief/<wand>_misch|_voll.npz, objekt.json,
    messkoerper.stl, K-*.json, Fotos und schreibt NUR relief/<wand>_mono.{npz,jpg,json} (relief_aus_fotos_mono.py:326,381,395,400) -> Waende untereinander unabhaengig.
    Die Auswahl (welche Wand) haengt nicht von den Mono-Ergebnissen ab (Bedingungen nur auf FK, misch/voll, Messkoerper). Breite nach VRAM-Buchung (je Wand --gpu_mb stufen_parallel.MONO_GPU_MB
    = 2200 MiB Allokator-Obergrenze seit 05.12.2026, vorher 3500; Bedarf mono_bedarf_vram() 2300 inkl. Kontext), Auswertung in alter Reihenfolge. Leeres Ergebnis von ausfuehren (Schalter aus, Budget, Kollision) = alter Weg."""
    import stufen_parallel as SP_
    mono_w, mono_v, mono_u, plan = [], {}, [], []
    for w_ in FK.get("waende", []):                                   # TOR: Korrelation je Foto mit dem Scan-Bandpass >= 0,2 (schwaechere Fotos verwirft das Werkzeug; keins uebrig = rc 4 = Wand ohne Mono-Relief)
        rq_ = [os.path.join(Z, "relief", w_["name"] + e_ + ".npz") for e_ in ("_misch", "_voll")]; rq_ = [q_ for q_ in rq_ if os.path.exists(q_)]
        L_, z1m = float(w_.get("laenge", 0.0)), round(min(float(w_.get("z1", 0.0)), 10.0), 2)
        if w_.get("quader") is False and w_.get("steinzone"): z1m = round(min(z1m, float(w_["steinzone"][1])), 2)      # 24.11.2026 Quader-Tor je Zone: Putzwand mit Steinzone unten -> Mono nur in der Steinzone (Putz/Wandgemaelde korrelieren nicht mit dem Scan)
        if w_.get("aus") or w_.get("nur_foto") or not rq_ or not os.path.exists(stl_m) or L_ < 2.0 or z1m < 2.0: mono_u.append(w_.get("name")); continue
        mo = os.path.join(Z, "relief", w_["name"] + "_mono.npz")
        plan.append((w_, mo, L_, z1m, [PY, "-I", "tools/relief_aus_fotos_mono.py", rq_[0], ZR, mo, "--feld", "0.1", str(round(L_ - 0.1, 2)), "0", str(z1m), "--stl", stl_m, "--min_korr", "0.2", "--gpu_mb", str(SP_.MONO_GPU_MB)]
                     + (["--versatz_tor", "1", "--versatz_max", "20"] if os.environ.get("RCPARK_MONO_VERSATZ_TOR") == "1" else []), rq_))   # 18.12.2026 Versuch: Tor nach Registrierung (Sued w06 -15/-4 cm, r 0,30, EIN Foto) gab Stein-Spanne 7,7 cm (V3 3,6) + sichtbare Feldkante -> Standard AUS
    vor_ = {}
    if SP_.an() and len(plan) >= 2:
        for _, mo, _, _, _, _ in plan:
            for e_ in (".npz", ".jpg", ".json"):
                if os.path.exists(mo[:-4] + e_): os.remove(mo[:-4] + e_)      # wie unten (alter Weg je Wand direkt vor dem Lauf); kein Werkzeug liest die Mono-Datei einer anderen Wand
        auf_ = [dict(name="mono_" + w_["name"], cmd=c_, ok=(0, 3, 4), liest=rq_ + [stl_m, os.path.join(ROOT, ZR)], schreibt=[mo[:-4] + e_ for e_ in (".npz", ".jpg", ".json")]) for w_, mo, _, _, c_, rq_ in plan]
        vor_ = SP_.ausfuehren(B, "mono", auf_, log, lauf, notiz, _ABSCHLUSS, breite=int(os.environ.get("RCPARK_PARALLEL_BREITE_MONO", "2")))
    for w_, mo, L_, z1m, c_, _ in plan:
        if vor_: rc_ = vor_["mono_" + w_["name"]][0]
        else:
            for e_ in (".npz", ".jpg", ".json"):
                if os.path.exists(mo[:-4] + e_): os.remove(mo[:-4] + e_)      # Ergebnis eines frueheren Laufs gilt nicht (das Werkzeug ueberschreibt nie)
            rc_ = lauf(B, "mono_" + w_["name"], c_, log, ok=(0, 3, 4))[0]
        jm = mo[:-4] + ".json"; Jm = json.load(open(jm)) if os.path.exists(jm) else {}
        kor = [f_.get("korrelation_band_scan") for f_ in Jm.get("fotos", []) if "verworfen" not in f_]
        w_["mono"] = dict(rc=rc_, feld=[0.1, round(L_ - 0.1, 2), 0.0, z1m], korrelation=kor, fugen_f1=(Jm.get("fugenabgleich") or {}).get("feld"), datei=os.path.basename(mo) if rc_ == 0 and os.path.exists(mo) else None)
        mono_v[w_["name"]] = rc_
        if w_["mono"]["datei"]: mono_w.append(w_["name"])
    return mono_w, mono_v, mono_u


def abnahme_nachholen(B, ziel, log):
    """Volle Abnahme (bauen_abnehmen.sh --nur-pruefen) auf dem aktuellen STL, wenn der letzte Bau ein Zwischenbau ohne Abnahme war (bauen)."""
    if not _BAU_OFFEN[0] or _TB: return None                              # Teilbau: keine volle Abnahme (Detailbild + Bestand-Tor der Zone statt dessen)
    n = _BAU_OFFEN[0]; _BAU_OFFEN[0] = None
    return lauf(B, "abnahme_nach_" + n, ["bash", "tools/bauen_abnehmen.sh", ziel, "--nur-pruefen"], log, ok=(0, 1))


_KEIN_TB = object()


def _ende_gemeinsam(Z, D, ZJ, ziel):
    """Gemeinsame Lesemenge der Endstufen (Zonen/Kameras/End-STL), s. stufen_parallel.GRAPH."""
    AU = os.path.join(Z, "audit")
    try: stl = os.path.join(ROOT, json.load(open(ZJ)).get("stl") or "-")
    except Exception: stl = os.path.join(ROOT, "modelle", "stl", f"{ziel}_1-87.stl")
    return [ZJ, stl, os.path.join(AU, "neben_details.json"), os.path.join(AU, "*_auto.json"), os.path.join(AU, "vordach_profil.json"), os.path.join(Z, "messprotokoll"),
            os.path.join(D, "fassade"), os.path.join(D, "ebenen"), os.path.join(AU, "ebenen_masse.json")]


def ende_auftraege(Z, D, ZJ, ZR, ziel, gp_, mp_ein, lid, teillauf=False, env=None, tb=_KEIN_TB):
    """28.11.2026: Endstufen malplan / bestand_tor / konvergenz mit Lese-/Schreibmengen fuer tools/stufen_parallel.py (Belege: stufen_parallel.GRAPH).
    Bedingungen, Befehle, ok-Tupel und Zeitlimits = EXAKT der alte sequentielle Code (Stand merge-1128 f9ad05f9d: 'not _TB' fuer malplan/konvergenz,
    bestand_tor auch im Teilbau mit Zonen + '--nur_zonen/--teilbau', konvergenz '--grob KONVERGENZ_GROB|auto'); der sequentielle Weg ruft diese Funktion an der
    alten Stelle auf (Beweis: tools/test_stufen_parallel.py Teil I gegen eine woertliche Kopie des alten Codes). Reihenfolge = alte Reihenfolge. tb = Teilbau (_TB)."""
    env = os.environ if env is None else env
    tb = _TB if tb is _KEIN_TB else tb
    AU = os.path.join(Z, "audit")
    if not os.path.isdir(AU) or teillauf: return []
    gemeinsam = _ende_gemeinsam(Z, D, ZJ, ziel)
    out = []
    if mp_ein and not tb: out.append(dict(name="malplan", cmd=[PY, "-W", "ignore", "-I", "tools/malplan.py", mp_ein, "--aus", AU, "--objekt", ziel], ok=(0, 3),
                                          liest=[mp_ein, ZJ], schreibt=[os.path.join(AU, "malplan.json"), os.path.join(AU, "malplan.md"), os.path.join(AU, "malplan_*.jpg")]))
    if os.path.exists(gp_) and env.get("OHNE_BESTAND_TOR") != "1" and not (tb and not tb["zonen"]):
        out.append(dict(name="bestand_tor", cmd=[PY, "-W", "ignore", "-I", "tools/bestand_tor.py", ZR, "--daten", D] + (["--nur_zonen", ",".join(tb["zonen"]), "--teilbau", tb["bauteil"]] if tb else [])
                        + (["--max_fotos", str(env["RCPARK_BESTAND_MAX_FOTOS"])] if tb and env.get("RCPARK_BESTAND_MAX_FOTOS") else []),      # 30.11.2026 Kurzkette: wenige Fotos je Zone
                        ok=(0, 2, 5), timeout=3600, liest=gemeinsam + [os.path.join(Z, "bestand")], schreibt=[os.path.join(Z, "bestand"), os.path.join(AU, "bestand_tor.json")]))
    if not tb:
        out.append(dict(name="konvergenz", cmd=[PY, "-W", "ignore", "-I", "tools/konvergenz.py", ZR, "--lauf", lid, "--daten", D, "--grob", env.get("KONVERGENZ_GROB") or "auto"], ok=(0, 3), timeout=3600,
                        lid=lid, liest=gemeinsam + [os.path.join(AU, "konvergenz_fotosatz.json"), os.path.join(AU, "konvergenz.jsonl")],
                        schreibt=[os.path.join(AU, "konvergenz_fotosatz.json"), os.path.join(AU, "konvergenz.jsonl"), os.path.join(AU, "konvergenz.png"),
                                  os.path.join(AU, "formsitz.jpg"), os.path.join(AU, "hoehensitz.jpg"), os.path.join(AU, "wiederholstreuung.json"), os.path.join(D, "konvergenz", lid)],
                        ohne_schluessel=("schwellen_herleitung",)))      # Beleg stufen_parallel.GRAPH (schwellen_beleg), Waechter test_stufen_parallel K
    return out


def ende_zwischen(Z, D, ZJ, ziel, teillauf=False, tb=_KEIN_TB):
    """Stufen des alten Wegs ZWISCHEN den Endstufen (seit 25.11.: stufigkeit_tor + bestand_diff vor bestand_tor; freiraum_tor + tauschtest + schwellen_beleg vor
    konvergenz), mit Lese-/Schreibmengen. Die Parallelgruppe startet an der Stelle von malplan; eine Gruppenstufe, die eine davon UEBERHOLEN wuerde und eine
    ihrer Dateien beruehrt, bleibt an ihrer alten Stelle (stufen_parallel.ueberholt). Konservativ: schwellen_beleg liest alle audit/*.json (herleitungen_sammeln)."""
    tb = _TB if tb is _KEIN_TB else tb
    AU = os.path.join(Z, "audit")
    if not os.path.isdir(AU) or teillauf or tb: return []
    g = _ende_gemeinsam(Z, D, ZJ, ziel); be = os.path.join(Z, "bestand")
    try: tt_ = [os.path.join(Z, s_["datei"]) for s_ in __import__("tauschtest").MESS_STUFEN if s_.get("datei")]
    except Exception: tt_ = [os.path.join(AU, "*.json")]
    return [dict(name="stufigkeit_tor", vor="bestand_tor", liest=g + [be], schreibt=[os.path.join(AU, "stufigkeit_tor.json"), os.path.join(AU, "stufigkeit_*.jpg")]),
            dict(name="bestand_diff", vor="bestand_tor", liest=g + [be], schreibt=[os.path.join(AU, "bestand_diff.json")]),
            dict(name="freiraum_tor", vor="konvergenz", liest=g + [be, os.path.join(D, "dicht")], schreibt=[os.path.join(AU, "freiraum_tor.json"), os.path.join(AU, "freiraum_*.jpg")]),
            dict(name="tauschtest", vor="konvergenz", liest=tt_, schreibt=[os.path.join(AU, "tauschtest.json")]),
            dict(name="schwellen_beleg", vor="konvergenz", liest=[os.path.join(AU, "*.json")], nur_schluessel="schwellen_herleitung", schreibt=[os.path.join(AU, "schwellen_beleg.json")])]


RC_BESTAND_RUECKSCHRITT = 6


def bestand_rueckschritt(B, rc, pfad, t0, liste):
    """BESTAND-TOR auswerten (24.11.2026): rc 5 von tools/bestand_tor.py = Rueckschritt -> je Zone Zeile 'BESTAND RUECKSCHRITT: <zone> F1 alt->neu' ins Log (stdout),
    Notiz rot mit den Zonen, Zonen in 'liste' (Ergebniszeile + rc 6 am Laufende). rc 0/2 = Notiz gruen/Hinweis. Bericht muss in diesem Lauf geschrieben sein."""
    try:
        if not (os.path.exists(pfad) and os.path.getmtime(pfad) >= t0 - 1): raise FileNotFoundError("audit/bestand_tor.json nicht in diesem Lauf geschrieben")
        J = json.load(open(pfad))
    except Exception as e:
        notiz(B, "bestand_tor_urteil", rc != 1, hinweis=f"kein Bericht ({type(e).__name__} {e})"[:240], **({"fehler": f"Bestand-Tor abgestuerzt (rc {rc})"} if rc == 1 else {})); return []
    rs = list(J.get("rueckschritt") or [])
    if rc == 5 and not rs: rs = ["(Zone unbekannt - Bericht ohne Liste)"]
    ch = J.get("code_hinweis") or ""                                         # 28.11.2026 (1128e/f liefen ohne merge-1128): Codestand-Unterschied Bestand/Lauf = erste Ursache
    if rs and ch: print("CODESTAND-HINWEIS (erste Ursache pruefen): " + ch, flush=True)
    for r_ in rs: print("BESTAND RUECKSCHRITT: " + r_, flush=True)
    if rs:
        liste.extend(rs); notiz(B, "bestand_rueckschritt", False, zonen=rs, code_hinweis=ch, fehler=(f"CODESTAND: {ch[:200]} | " if ch else "") + "BESTAND RUECKSCHRITT: " + "; ".join(rs)[:400] + " - Bilder modelle/<objekt>/bestand/ gegen audit/neben_*.jpg ansehen; Merge gesperrt (tools/merge_sperre.sh)")
    else:
        notiz(B, "bestand_tor_urteil", True, urteil=J.get("urteil") or ("fortgeschrieben" if J.get("fortgeschrieben") else "kein Rueckschritt"),
              zonen={z: e.get("urteil") for z, e in (J.get("zonen") or {}).items()}, hinweis="rc 2 = kein Urteil (Bestand angelegt oder zu wenig Fotos)" if rc == 2 else "")
    return rs


def endmodell_befehl(ZR, D):
    return [PY, "-W", "ignore", "-I", "tools/endmodell_tor.py", ZR, "--daten", D]


def fliessband_start(B, name, ZR, Z, D, log, cmd, ok=(0,), timeout=None):
    """01.12.2026 FLIESSBAND (tools/fliessband.py, Standard AN [RCPARK_PLANER=0 aus], Beleg tools/test_planer_schalter.py): Tor `name` (endmodell_tor | konvergenz) als
    Nebenprozess auf einem Schnappschuss starten - STL kopiert, Ausgaben in den Schnappschuss (--aus/--bestand/--stl der Werkzeuge), eingesammelt an der ALTEN
    Stelle (endmodell_tore / _st). Beleg steuert_bau NEIN: Spur spurA 01.12. (tools/ablaufplaner.py steuert_bau): keine spaetere Bau-Stufe liest ihre Ausgaben;
    Leser nur abdeckung_bauteile/laufzeit/befundliste NACH der alten Stelle. -> True = laeuft nebenher."""
    # auto12051636: Audit-Aenderungen und laufbezogene Formsitz-Dateien entwerteten beide Schnappschuesse.
    # Die regulaeren Aufrufer rechnen nach den Produzenten bzw. uebernehmen eine fertige Parallelgruppe.
    if not _FB.endtor_vorziehen(): return False
    try:
        stl = os.path.join(ROOT, json.load(open(os.path.join(ROOT, ZR))).get("stl") or f"modelle/stl/{os.path.basename(Z)}_1-87.stl")
        if not os.path.exists(stl): notiz(B, f"parallel_fliessband_{name}", True, gestartet=False, grund=f"STL fehlt {stl}"); return False
        sd = _FB.ordner(name); s_stl = os.path.join(sd, "ein", os.path.basename(stl)); s_au = os.path.join(sd, "aus"); AU = os.path.join(Z, "audit")
        if name == "endmodell_tor":
            s_be = os.path.join(sd, "bestand", "endmodell_tor.json")
            c_ = list(cmd) + ["--stl", s_stl, "--aus", os.path.join(s_au, "endmodell_tor.json"), "--bestand", s_be]
            aus = [(os.path.join(AU, f), os.path.join(s_au, f)) for f in ("endmodell_tor.json", "naechste_runde.json")] + [(os.path.join(Z, "bestand", "endmodell_tor.json"), s_be)]
        elif name == "konvergenz":
            c_ = list(cmd) + ["--aus", s_au, "--stl", s_stl]
            aus = [(os.path.join(AU, f), os.path.join(s_au, f)) for f in ("konvergenz_fotosatz.json", "konvergenz.jsonl", "wiederholstreuung.json")]
        else: raise ValueError(f"kein Fliessband-Tor: {name}")
        return _FB.starten(B, name, c_, log, lauf, notiz, sd, ein=[(stl, s_stl)], aus=aus + [(AU, s_au)], ok=ok, timeout=timeout)
    except Exception as e:
        notiz(B, f"parallel_fliessband_{name}", True, gestartet=False, grund=f"{type(e).__name__}: {e}"[:300]); return False


def fototor_endstand(B, ZR, Z, KD, FV, wahl, log):
    """04.12.2026 TOR77 (Lauf 1204b2: 18 + 12 rote Foto-Tor-Stellen Fehlalarm, Tuer-Rueckschritt f04 TOR75 ungesehen): FOTO-TOR auf dem END-STL.
    Lief bis 04.12. in der Stufe 'fototor' gleich nach dem ersten 'bauen' und mass ein Zwischen-STL (Bezug 30.11. ebenso). Jetzt in main NACH dem letzten
    Bau + abnahme_nachholen (Nachweis tools/test_fototor_endstand.py A: Quelltext-Reihenfolge). wahl = Fotowahl der Stufe fototor (kam_wahl.json mit K-Datei).
    foto_diff je Foto (bis 6, audit/foto_diff_<foto>.json - konvergenz_bericht liest sie danach) + tools/foto_tor_bezug.py --stand endmodell --setzen_wenn_ok:
    URTEIL nur im Paarvergleich gegen den End-Bezug (17.11.: foto_diff-Zahlen allein trennen gut/schlecht nicht). rc 3 = belegte Verschlechterung (rot, Bezug bleibt),
    2 = nicht beurteilbar (kein End-Bezug -> einmalig angelegt; Zwischenstand-Bezug zaehlt nicht), 0 = gleich/besser (Bezug fortgeschrieben), 1 = Absturz."""
    if not wahl: return None
    kw = os.path.join(KD, "kam_wahl.json"); hat_k = lambda f: os.path.exists(os.path.join(Z, "messprotokoll", "K-" + os.path.splitext(f)[0] + ".json"))
    wahl = [f for f in wahl if hat_k(f)]                                 # K-Dateien koennen seit der Stufe fototor beiseitegelegt worden sein
    if not wahl: notiz(B, "fototor", False, fehler="KEIN Foto geprueft (K-Dateien der Fotowahl seit der Stufe fototor verschwunden) - Foto-Tor am Endmodell NICHT gelaufen"); return None
    for f in wahl: lauf(B, f"fototor_{os.path.splitext(f)[0]}", [PY, "-W", "ignore", "-I", "tools/foto_diff.py", ZR, os.path.splitext(f)[0]] + (["--bild", os.path.join(FV, f)] if os.path.exists(os.path.join(FV, f)) else []), log)   # 28.11.2026: Zusatzfoto (nicht im Sammelordner) -> foto_diff findet es ueber K bild_datei
    try: wahl_t = [f for f in (list(json.load(open(kw))) if os.path.exists(kw) else wahl) if hat_k(f)][:15]   # Urteil = Mittel ueber Fotos: mit 6 Fotos 83 %, mit ~10 sitzenden 92 % der deutlichen Faelle (Nachweis) -> bis 15 Fotos, ~10 s je Foto
    except (OSError, ValueError): wahl_t = wahl
    if not wahl_t: return None
    rc_t = lauf(B, "fototor_bezug", [PY, "-W", "ignore", "-I", "tools/foto_tor_bezug.py", ZR, "--fotos", ",".join(os.path.splitext(f)[0] for f in wahl_t), "--bilder_dir", FV, "--setzen_wenn_ok", "--stand", "endmodell"], log, ok=(0, 2, 3))[0]
    try: V_ = json.load(open(os.path.join(Z, "audit", "fototor_vergleich.json"))); g_ = V_["gesamt"]
    except Exception: V_, g_ = {}, {}
    st_ = dict(stl=V_.get("stl"), stl_sha=V_.get("stl_sha"), stand=V_.get("stand"))
    if rc_t == 3: notiz(B, "fototor_urteil", False, urteil="schlechter", gesamt=g_, **st_, fehler=f"BELEGTE VERSCHLECHTERUNG des Endmodells gegen den End-Bezug ({g_.get('schlechter')} von {g_.get('beurteilbar')} beurteilbaren Fotos schlechter, ueber der Rauschgrenze) - audit/fototor_<foto>.jpg ansehen; Bezug NICHT fortgeschrieben")
    elif rc_t == 2: notiz(B, "fototor_urteil", True, urteil="nicht beurteilbar", gesamt=g_, **st_, hinweis="KEIN Urteil (kein End-Bezug - ein Zwischenstand-Bezug zaehlt nicht - oder < 3 beurteilbare Fotos) - End-Bezug angelegt; erst der naechste Lauf vergleicht. Nicht als 'besser' lesen")
    elif rc_t == 0: notiz(B, "fototor_urteil", True, urteil=g_.get("urteil"), gesamt=g_, **st_, hinweis="Endmodell nicht schlechter als der End-Bezug; Bezug fortgeschrieben")
    else: notiz(B, "fototor_urteil", False, **st_, fehler=f"foto_tor_bezug abgestuerzt (rc {rc_t}) - KEIN Foto-Tor-Urteil am Endmodell")
    return rc_t


def endmodell_tore(B, ZR, Z, D, log):
    """28.11.2026 (Audit: Foto-Tor lief VOR dem Bauplan, Bestand-Tor ohne Zonen fuer Dach/Traufe/Kasten/Treppenturm - Wolkenscheiben-Dach blieb unentdeckt):
    am FERTIGEN Modell (nach dem letzten Bau) (a) QUELLEN-WAECHTER (tools/quellen_waechter.py: Gestalt aus Wolke/LoD2/DOM1 ohne Fotomass) und (b) ENDMODELL-TOR
    (tools/endmodell_tor.py: Foto-F1 je automatisch aus elemente.json/koerper_auto.json abgeleiteter Zone, rot unter Sollwert oder schlechter als Bestand).
    Modus je Werkzeug aus RCPARK_QUELLEN_MODUS / RCPARK_ENDTOR_MODUS (Standard 'melden': rc 0, Notiz ok=True mit 'rot'; 'streng' nach Nutzerfreigabe: Notiz rot)."""
    for name, cmd, bericht in (("quellen_waechter", ["python3", "-I", "tools/quellen_waechter.py", ZR], "quellen_waechter.json"),
                               ("endmodell_tor", endmodell_befehl(ZR, D), "endmodell_tor.json"),
                               # 29.11.2026 ABDECKUNGS-TOR (Tuermchenhaube 1129a in keiner Zone): jedes gebaute Bauteil gemessen? rot = keine Zone/< 3 Fotos, gelb = F1 klar unter dem Rest
                               ("abdeckung_bauteile", [PY, "-W", "ignore", "-I", "tools/abdeckung_bauteile.py", ZR, "--daten", D], "abdeckung_bauteile.json")):
        r_fb = _FB.einsammeln(B, log, name, notiz) if name == "endmodell_tor" else None      # 01.12.2026 FLIESSBAND: Ergebnis des Nebenprozesses an DIESER Stelle (None = wie bisher)
        if r_fb: t0, (rc_, _) = r_fb
        else: t0 = time.time(); rc_, _ = lauf(B, name, cmd, log, ok=(0, 2, 5), timeout=3600)
        pf = os.path.join(Z, "audit", bericht)
        try:
            if not (os.path.exists(pf) and os.path.getmtime(pf) >= t0 - 1): raise FileNotFoundError(f"audit/{bericht} nicht in diesem Lauf geschrieben")
            J = json.load(open(pf))
        except Exception as e:
            notiz(B, name + "_urteil", rc_ != 1, hinweis=f"kein Bericht ({type(e).__name__} {e})"[:240], **({"fehler": f"{name} abgestuerzt (rc {rc_})"} if rc_ == 1 else {})); continue
        rot = [r if isinstance(r, str) else f"{r.get('datei')}#{r.get('nr')} {r.get('name')}: {r.get('grund')}" for r in J.get("rot") or []]
        streng = J.get("modus") == "streng"
        for r_ in rot: print(("" if streng else "(melden) ") + name.upper() + " ROT: " + r_, flush=True)
        for g_ in (J.get("groesse") or [])[:30]: print("(melden) " + name.upper() + " GROESSE: " + str(g_)[:300], flush=True)   # 29.11.2026: Richtung zu klein/zu gross (Feld, kein eigenes Tor)
        notiz(B, name + "_urteil", not (rot and streng), modus=J.get("modus"), **(rot_voll(f"{name.upper()} ROT", rot) if streng else dict(rot=rot, n_rot=len(rot))),
              **({"verschlechtert": list(J["verschlechtert"])} if J.get("verschlechtert") else {}),      # 04.12.2026 M2: BESTAND-Zeile nennt Endmodell-Rueckschritte
              **({"groesse": [str(g_)[:200] for g_ in J["groesse"][:30]], "naechste_teilbau": (J.get("naechste_teilbau") or [])[:40]} if J.get("groesse") else {}),
              hinweis=(f"ROT (melden), nicht Kette kippend: {len(rot)} rot - Bericht audit/{bericht}; Umschalten auf streng nur nach Nutzerfreigabe" if rot and not streng else ""))


def bauweise_stufe(B, ZR, Z, log, voll):
    """30.11.2026 BAUWEISE-BILANZ (Irrfahrt-Bericht 2 A, Nutzerentscheidung 30.11.): letzte Stufe vor der ERGEBNIS-Zeile - je Element aus elemente.json die Bauweise
    (Vektor aus Fotomass / Raster / Huelle / LoD2 / Katalog / nicht gebaut, tools/bauweise_bilanz.py) -> B['bauweise_zeile'] 'BAUWEISE: x/N ...'.
    x kleiner als Bestand/Vorlauf (rc 5) oder nichts geprueft (rc 3) = rote Notiz. Bestand fortschreiben nur im vollen Lauf (voll=True); Teilbau/Kurzkette
    vergleicht gegen RCPARK_BAUWEISE_VERGLEICH (eingefrorener Stand), sonst Vorlauf."""
    t0 = time.time(); pf = os.path.join(Z, "audit", "bauweise_bilanz.json"); vg = os.environ.get("RCPARK_BAUWEISE_VERGLEICH")
    rc_, _ = lauf(B, "bauweise_bilanz", ["python3", "-I", "tools/bauweise_bilanz.py", ZR] + (["--fortschreiben"] if voll else []) + (["--vergleich", vg] if vg else []),
                  log, ok=(0, 3, 5), timeout=300)
    try:
        if not (os.path.exists(pf) and os.path.getmtime(pf) >= t0 - 1): raise FileNotFoundError("audit/bauweise_bilanz.json nicht in diesem Lauf geschrieben")
        J = json.load(open(pf)); B["bauweise_zeile"] = J.get("zeile")
        notiz(B, "bauweise_ergebnis", rc_ == 0, x=J.get("x"), N=J.get("N"), klassen=J.get("klassen"), bezug=J.get("bezug"),
              **({"fehler": "BAUWEISE ROT: " + "; ".join(J.get("rot") or [])} if rc_ == 5 else {}))
    except Exception as e:
        B["bauweise_zeile"] = f"BAUWEISE NICHT GEPRUEFT (rc {rc_}: {type(e).__name__} {e})"[:240]
        notiz(B, "bauweise_ergebnis", False, fehler=B["bauweise_zeile"])


def stufigkeit_urteil(B, rc, pfad, t0, liste):
    """STUFIGKEITS-TOR auswerten (25.11.2026, tools/stufigkeit_tor.py; Hoehenfeld als Gestalt zum DRITTEN Mal, Uhr verpixelt): rc 7 = eine Zone stufiger als im
    Bestand oder stufiger als die Fototoleranz -> je Zone Zeile 'STUFIGKEIT ROT: <zone> ...' ins Log, rote Notiz, Zonen in 'liste' (Ergebniszeile + rc 6).
    Bericht nicht in DIESEM Lauf geschrieben (Absturz, Stufe lief nicht) = 'STUFIGKEIT NICHT GEMESSEN' = ROT - nie still ueberspringen (wie Handstand)."""
    try:
        if not (os.path.exists(pfad) and os.path.getmtime(pfad) >= t0 - 1): raise FileNotFoundError("audit/stufigkeit_tor.json nicht in diesem Lauf geschrieben")
        J = json.load(open(pfad))
    except Exception as e:
        g_ = f"STUFIGKEIT NICHT GEMESSEN (rc {rc}: {type(e).__name__} {e})"[:240]; print(g_, flush=True); liste.append(g_)
        notiz(B, "stufigkeit_rot", False, fehler=g_); return [g_]
    rs = list(J.get("rot") or [])
    if rc == 7 and not rs: rs = ["(Zone unbekannt - Bericht ohne Liste)"]
    for r_ in rs: print("STUFIGKEIT ROT: " + r_, flush=True)
    if rs:
        liste.extend(rs); notiz(B, "stufigkeit_rot", False, zonen=rs, bilder=J.get("bilder"), fehler="STUFIGKEIT ROT: " + "; ".join(rs)[:400]
                                 + " - Bilder audit/stufigkeit_<zone>.jpg ansehen; Raster/Hoehenfeld als Gestalt -> Vektorkontur (ERKENNTNISSE 25.11.); Merge gesperrt (tools/merge_sperre.sh)")
    else:
        notiz(B, "stufigkeit_urteil", True, zonen={z: e.get("urteil") for z, e in (J.get("zonen") or {}).items()})
    return rs


def handstand_referenz(root, ziel, zj):
    """24.11.2026 (P1, PLAN_HANDMODELL_IN_KETTE: in 21 Laeufen 1122 lief der Handvergleich NIE - referenz_hand.json fehlte, Stufe still uebersprungen).
    -> (pfad | None, fehlt-Grund | None). Fehlt die Referenz, obwohl objekt.json eine nennt ('referenz_hand') oder ein Geschwister-Objekt (gleicher Name bis zum
    letzten '-', z. B. schwabentor-1120 fuer schwabentor-1122) eine hat, ist das ein Fehler ('HANDSTAND NICHT GEMESSEN'), kein stilles Ueberspringen."""
    z_ = os.path.join(root, "modelle", ziel); p = os.path.join(z_, "referenz_hand.json")
    if os.path.exists(p): return p, None
    try: kfg = (json.load(open(zj)) or {}).get("referenz_hand")
    except Exception: kfg = None
    if kfg: return None, f"objekt.json nennt referenz_hand '{kfg}', {p} fehlt"
    stamm = ziel.rsplit("-", 1)[0] if "-" in ziel else None
    gesch = sorted(q for q in glob.glob(os.path.join(root, "modelle", stamm + "-*", "referenz_hand.json")) if os.path.dirname(q) != z_) if stamm else []
    if gesch: return None, f"{p} fehlt, Geschwister-Objekt hat eine ({os.path.relpath(gesch[0], root)}) - kopieren/anpassen, sonst misst die Kette ihren Handstand nie"
    return None, None


def bauteile_zeile(hand, bestand_rs, B, n_start):
    """Zusatz zur Zeile ERGEBNIS DES LAUFS: 'x von N Bauteile PASST' (hand_vergleich) + Bestand-Urteil (bestand_tor)."""
    t = ""
    if hand: t += f" - BAUTEILE {hand[0].get('passt')} von {hand[0].get('gesamt')} PASST (Handstand)"
    elif any(e.get("stufe") == "handstand" and e.get("ok") is False for e in B.get("schritte", [])[n_start:]): t += " - HANDSTAND NICHT GEMESSEN"
    bt = [e for e in B.get("schritte", [])[n_start:] if e.get("stufe") in ("bestand_tor_urteil", "bestand_rueckschritt")]
    if bestand_rs: t += " - BESTAND: RUECKSCHRITT"
    elif bt: t += f" - BESTAND: {bt[-1].get('urteil') or 'ok'}"
    else: t += " - BESTAND: nicht gemessen"
    em = [x for e in B.get("schritte", [])[n_start:] for x in (e.get("verschlechtert") or [])]     # 04.12.2026 M2 (1204a: 'BESTAND: kein Rueckschritt' trotz 4 Endmodell-Rueckschritten)
    if em: t += f" - BESTAND ENDMODELL-RUECKSCHRITT ({len(em)}): " + "; ".join(map(str, em))
    return t


def rot_voll(kopf, rot):
    """04.12.2026 M2 (Plan rote Meldungen U5): rote Liste eines Tors UNGEKUERZT fuer notiz -> dict(rot, n_rot[, fehler]). Bis 04.12. rot[:12] / Fehlertext [:400]:
    1201h/1204a fehlten 2 von 14 FREIRAUM-Stellen (vorbau_f00) im Bericht. Volle Liste steht im Bericht (Feld rot) und im Tor-JSON."""
    rot = list(rot or [])
    return dict(rot=rot, n_rot=len(rot), **({"fehler": f"{kopf}: " + "; ".join(map(str, rot))} if rot else {}))


def ergebnis_rot_zeilen(B, n_start, rot):
    """04.12.2026 M2: Zeilen unter ERGEBNIS DES LAUFS - je rote Stufe der VOLLE Fehlertext (bis 04.12. [:200]: FREIRAUM nannte 2 von 14 Stellen), je Stufe im
    Modus 'melden' mit roter Liste 'ROT (melden)' + Anzahl + Ort der vollen Liste (die Stellen selbst stehen unter ROT-INVENTAR und als '(melden) X ROT:'-Zeilen)."""
    Z_ = [f"    {e['stufe']}: {e.get('fehler') or ' | '.join(e.get('ende', [])) or e.get('hinweis', '')}" for e in rot]
    for e in B.get("schritte", [])[n_start:]:
        if e.get("ok") is not False and isinstance(e.get("rot"), list) and e["rot"]:
            Z_.append(f"    {e['stufe']}: ROT (melden) {e.get('n_rot') or len(e['rot'])} rot - volle Liste: Bericht {B.get('_pfad')} Stufe {e['stufe']} Feld rot")
    return Z_


def rot_inventar_stufe(B, ziel, Z, D, notiz, nur_lesen=False, **kw):
    """04.12.2026 M2: ROT-SAMMLER (tools/rot_inventar.py, Plan M1) am Ende JEDES Laufs, nach allen Toren, vor dem ERGEBNIS-Block -> audit/rot_inventar.json
    (ohne audit-Ordner: <daten>/rot_inventar.json), B['rot_inventar'], -> Zeilen ['ROT-INVENTAR: ...', 'OHNE ENTSCHEIDUNG ...' je Eintrag UNGEKUERZT].
    nur_lesen (Teilbau/Teillauf/Abbruch): Gedaechtnis der vollen Laeufe nur lesen (sonst verstellt ein Teil-/Abbruchlauf deren Vorlauf/Alter). Fehler = rote Notiz + Zeile 'ROT-INVENTAR FEHLER: ...', die Kette laeuft weiter.
    Schreibt nie unter tools/ - die Befundliste traegt nur die Hauptsitzung/der Workflow nach dem Lauf ein. kw: daten/befunde/log (Tests)."""
    try:
        import rot_inventar as RI
        A_ = os.path.join(Z, "audit"); aus = os.path.join(A_ if os.path.isdir(A_) else D, "rot_inventar.json")
        R = RI.inventar(ziel, audit=A_, bericht=B["_pfad"], gedaechtnis="lesen" if nur_lesen else True, **kw); RI._schreiben(aus, R)
        B["rot_inventar"] = dict(zeile=R["zeile"], json=aus, lauf=R["lauf"], n_rot=R["n_rot"], n_ohne_entscheidung=R["n_ohne_entscheidung"], n_zustandswechsel=R["n_zustandswechsel"])
        return [f"{R['zeile']} (Liste: {aus})"] + [RI.zeile_eintrag(e) for e in R["eintraege"] if not e["entschieden"]]
    except Exception as e:
        z_ = f"ROT-INVENTAR FEHLER: {type(e).__name__}: {e} (tools/rot_inventar.py; rote Meldungen dieses Laufs NICHT gesammelt)"
        B["rot_inventar"] = dict(zeile=z_); print(z_, flush=True); notiz(B, "rot_inventar", False, fehler=z_); return [z_]


def verlauf_bauteile(z, hand, bestand_rs, B, n_start, rc):
    """Je Lauf eine Zeile audit/verlauf_bauteile.jsonl (lauf, zeit, x, N, je Bauteil Status, Bestand) - der Verlauf zeigt Rueckfaelle (1120 11/11 -> 1122 4/11)."""
    try:
        if not os.path.isdir(os.path.join(z, "audit")): return
        h = hand[0] if hand else {}
        bt = [e for e in B.get("schritte", [])[n_start:] if e.get("stufe") in ("bestand_tor_urteil", "bestand_rueckschritt")]
        zeile = dict(lauf=os.environ.get("RCPARK_JOB") or time.strftime("lauf_%Y%m%d_%H%M"), zeit=time.strftime("%Y-%m-%d %H:%M:%S"), x=h.get("passt"), N=h.get("gesamt"),
                     bauteile=h.get("bauteile") or {}, bestand=("RUECKSCHRITT" if bestand_rs else (bt[-1].get("urteil") if bt else None)), rueckschritt=list(bestand_rs), rc=rc)
        with open(os.path.join(z, "audit", "verlauf_bauteile.jsonl"), "a") as f_: f_.write(json.dumps(zeile, ensure_ascii=False) + "\n")
    except Exception as e: print("verlauf_bauteile nicht geschrieben:", type(e).__name__, e, flush=True)


def notiz(B, name, ok, **k):
    B["schritte"].append(dict(stufe=name, ok=ok, **k)); __import__("json_sicher").schreiben(B["_pfad"], B); print(f"    {name}: {k}", flush=True)


def rahmen_waechter(B, Z):
    """29.11.2026 (B1 LOGBUCH_KETTE_LAUFZEIT_2026-11-29: Stempel kippte 14/14 Laeufe mit der STL-Unterkante des Vorlaufs): Rahmen-Stempel der K-Dateien
    (messprotokoll/RAHMEN.json) als Notiz 'rahmen_stempel'; anderer Stempel als im Vorlauf = rote Notiz mit lauter Zeile."""
    import kamera_rahmen as KR_
    st = KR_.aktuell(os.path.join(Z, "messprotokoll")) or {}
    if not st.get("id"): notiz(B, "rahmen_stempel", False, fehler="kein Rahmen-Stempel (messprotokoll/RAHMEN.json) nach fototor_kameras"); return
    vor, zeile = KR_.stempel_wechsel(B.get("schritte"), st["id"])
    if zeile: print("    " + zeile, flush=True)
    notiz(B, "rahmen_stempel", zeile is None, rahmen=st["id"], T_=st.get("T_"), vorlauf=vor, **({"fehler": zeile} if zeile else {}))


def tor_urteil_notizen(B, erg, tag="", vereint=False):
    """25.11.2026 TOR-WIRKPROBE (tools/test_tor_wirkung.py, tools/tor_inventar.json): Urteile, die die Lage-Entscheidung NICHT kippen (lage_bestanden unveraendert,
    kein Abbruch), waren still - nur Logzeile. Jetzt je Urteil eine Notiz im Laufergebnis: rot (ok False -> 'NICHT in Ordnung: ...') bzw. 'OHNE URTEIL' (ok True,
    ohne_urteil=True -> eigener Teil der Ergebniszeile). vereint = sparse/0 aus Seitenmodellen vereint (Stuecke ohne gemeinsame Punkte erwartet, kein Zerfall)."""
    if erg.get("zerfall") == 3 and not vereint:
        notiz(B, f"tor_zerfall_rot{tag}", False, fehler="SfM-Modell ZERFALLEN (tools/modell_zerlegen.py rc 3): sparse/0 besteht aus mehreren Stuecken ohne gemeinsame Punkte - "
              "Regel 'globale Modelle erst modell_zerlegen'; Lage-Entscheidung unveraendert, Ergebnis mit Vorsicht")
    if erg.get("gps_seiten") == 3:
        notiz(B, f"tor_gps_seiten_rot{tag}", False, fehler="GPS-SEITEN-TOR rot (tools/gps_seiten_pruefen.py rc 3): >= 15 % der Kameras widersprechen ihrem Foto-GPS - "
              "Seitenverwechslung moeglich; Lage-Entscheidung unveraendert")
    if erg.get("kamera") == 2:
        notiz(B, f"tor_kamera_rot{tag}", False, fehler="KAMERAKRANZ-LUECKE > 90 Grad (tools/kamera_abdeckung.py rc 2): eine Seite ist ungesehen - Fotos suchen/Fotoauftrag, "
              "nie spiegeln; Lage-Entscheidung unveraendert")
    if "lot" in erg and erg.get("lot") is None:
        notiz(B, f"tor_lot_ohne_urteil{tag}", True, ohne_urteil=True, hinweis="LOT-TOR OHNE URTEIL (tools/lot_wandneigung.py rc 4/Absturz -> lage_proben.lot_rc None): Wandneigung nicht geprueft, Lage besteht ohne Lotprobe")
    if erg.get("gps") is None:
        notiz(B, f"tor_gps_ohne_urteil{tag}", True, ohne_urteil=True, hinweis="GPS-TOR OHNE URTEIL (keine Ausrichtung, erg['gps'] None): Lage besteht ohne GPS-Probe")


def kanten_veto_notiz(B, KD, seit):
    """25.11.2026: Ausnahme im Lage-Veto der Kantenstufe (kantenstufe.py: bericht['wolke_veto_ausgefallen']) endete still 'Kanten ohne Veto' -> rote Notiz."""
    kb = os.path.join(KD, "kanten_bericht.json")
    try:
        if not os.path.isfile(kb) or (seit is not None and os.path.getmtime(kb) < seit): return
        k = json.load(open(kb))
    except Exception as e: notiz(B, "kanten_wolke_veto", False, fehler=f"kanten_bericht.json nicht lesbar ({type(e).__name__}) - Wolken-Veto ungeprueft"); return
    if k.get("wolke_veto_ausgefallen"):
        notiz(B, "kanten_wolke_veto", False, fehler=f"WOLKEN-VETO AUSGEFALLEN: {str(k.get('wolke_veto'))[:240]} - Kantenpunkte ohne Lage-Veto (KERNMETHODE), Kanten-F1 und Folgestufen mit Vorsicht")


def beleg(B, name, pfade, seit, inhalt=None, folge="", altstand_beiseite=False):
    """23.11.2026 AUDIT STILLE ERFOLGE (tools/kette_beleg.py, modelle/AUDIT_STILLE_ERFOLGE_2026-11-23.md): die erwarteten Ausgaben einer Stufe muessen in DIESEM Lauf
    (seit Stufenstart `seit`) geschrieben sein und ihren sachlichen Mindestinhalt haben - sonst Zeile '<name>_beleg' NICHT in Ordnung mit Grund und Folge.
    seit=None = Erzeugerstufe lief in diesem Lauf nicht (Einstieg --ab ...): nur Existenz. altstand_beiseite: Altdateien -> .veraltet_<zeit> (nicht geloescht), damit kein
    Verbraucher sie als frisch liest. Rueckgabe True = belegt."""
    import kette_beleg as KB
    if _TB and name not in _TB["gelaufen"]: seit = None; altstand_beiseite = False      # Teilbau: eingefrorene Ausgabe - nur Existenz, nie beiseite
    f_ = KB.pruefen(pfade, seit, inhalt)
    if not f_: return True
    weg_ = KB.beiseite(pfade, seit) if altstand_beiseite else []
    notiz(B, f"{name}_beleg", False, fehler="; ".join(f_)[:400] + (f" - {folge}" if folge else ""), beiseite=[os.path.basename(w_) for w_ in weg_] or None)
    return False


def sweep_altstand(B, name, fo, i_, seit):
    """23.11.2026 AUDIT STILLE ERFOLGE (Lauf 1122t, bauplan_sweep_f01 rc 2 'nur 2 Fotos'): tools/fassade_tiefe.py endet bei zu wenigen Fotos VOR dem Schreiben - vorbauten_bauplan
    las dann vorbauten_f01.json + tiefe_f01.npz des Laufs von 12:25 (Fassadennummern koennen zwischen Laeufen wechseln). Was diese Stufe nicht neu schrieb, kommt beiseite
    (.veraltet_<zeit>, nicht geloescht); vorbauten_bauplan meldet dann ehrlich 'kein Sweep'. Die Stufe bleibt in Ordnung (rc 2/4 ist ein Urteil), der Schutz steht im Bericht."""
    import kette_beleg as KB
    if _TB and name not in _TB["gelaufen"]: return []                         # Teilbau: eingefrorener Sweep bleibt
    weg_ = KB.beiseite([os.path.join(fo, f"vorbauten_f{i_:02d}.json"), os.path.join(fo, f"tiefe_f{i_:02d}.npz"), os.path.join(fo, f"tiefe_f{i_:02d}.jpg")], seit)
    if weg_: notiz(B, f"{name}_altstand", True, beiseite=[os.path.basename(w_) for w_ in weg_], hinweis="Sweep schrieb in diesem Lauf nichts - Altstand eines frueheren Laufs beiseite, damit vorbauten_bauplan/seiten ihn nicht als frisch lesen")
    return weg_


def verbund_hinweise(B, sp, P, FV, log):
    """22.11.2026 HINWEIS-STUFEN nach der SfM (Recherche duenne Bruecken, Methoden 6 + 2): (a) Schwachstellen-Radar tools/verbund_schwachstellen.py -> sfm/radar.json
    (Format verbund_schwachstellen/1: Gelenkbilder, duenne Schnitte; Ausloeser fuer Nachmatchen/Kopplung), (b) Lotfeld tools/teil_verformung.py -> sfm/teil_verformung.json
    (Biegung/Knick ohne Zuordnungen). Nur Meldung, kein Abbruch; RCPARK_VERBUND_HINWEIS=0 schaltet beides ab, RCPARK_LOTFELD=0 nur (b)."""
    if os.environ.get("RCPARK_VERBUND_HINWEIS", "1") == "0": return
    for name, cmd, aus in (("radar", [PYC, "-I", "tools/verbund_schwachstellen.py", "--modell", sp], os.path.join(P, "sfm", "radar.json")),
                           ("lotfeld", [PYC, "-I", "tools/teil_verformung.py", sp, FV, "--max-n", "300", "--faeden", "4"], os.path.join(P, "sfm", "teil_verformung.json"))):
        if name == "lotfeld" and os.environ.get("RCPARK_LOTFELD", "1") == "0": continue
        t_h = time.time(); rc_ = lauf(B, f"hinweis_{name}", cmd + ["--aus", aus], log, ok=(0, 2, 3, 4))[0]
        if not beleg(B, f"hinweis_{name}", [aus], t_h, folge="Hinweis eines frueheren Laufs wird nicht gemeldet"): continue
        try: notiz(B, f"hinweis_{name}_urteil", rc_ in (0, 4), hinweis=json.load(open(aus)).get("zeile", "")[:400], json=aus)
        except Exception as e_: notiz(B, f"hinweis_{name}_urteil", False, fehler=f"{aus} nicht lesbar: {e_}")


def foto_auftrag_skizze(B, wann, ZR, Z, P, W, AU, FV, log):
    """22.11.2026 FOTOAUFTRAG FRUEH UND ALS BILD (tools/foto_auftrag_skizze.py): die Kette wusste nach der SfM, welche Seite fehlt (seiten_modelle.json 'fotoluecken'),
    der Nutzer erfuhr es erst auf Nachfrage und nur als Text. Jetzt: Skizze audit/foto_auftrag.png (Grundriss, Wandbelegung, nummerierte Standpunkte mit Blick und GPS)
    nach der SfM ('frueh') und am Laufende ('ende'); Bildpfad im Bericht -> dem Nutzer sofort schicken. Nur CPU, Sekunden. Abschalten: RCPARK_FOTOAUFTRAG_SKIZZE=0."""
    if os.environ.get("RCPARK_FOTOAUFTRAG_SKIZZE", "1") == "0" or not (os.path.exists(W) or os.path.exists(AU)): return
    smj = os.path.join(P, "sfm", "seiten_modelle.json"); aus = os.path.join(Z, "audit"); os.makedirs(aus, exist_ok=True)
    try:
        t_f = time.time()
        lauf(B, f"foto_auftrag_skizze_{wann}", [PY, "-W", "ignore", "-I", "tools/foto_auftrag_skizze.py", ZR, "--wolke", W, "--ausrichtung", AU, "--fotos", FV, "--aus", aus]
             + (["--seiten-modelle", smj] if os.path.isfile(smj) else []), log, ok=(0, 2))
        if not beleg(B, f"foto_auftrag_{wann}", [os.path.join(aus, "foto_auftrag.json")], t_f, folge="Fotoauftrag eines frueheren Laufs wird dem Nutzer NICHT als aktuell gemeldet"): return
        e = json.load(open(os.path.join(aus, "foto_auftrag.json")))
        notiz(B, f"foto_auftrag_{wann}", True, bild=e.get("bild"), text=e.get("text"), luecken=[f"{l_.get('seite')}: {l_.get('satz', '')[:160]}" for l_ in e.get("luecken") or []],
              standpunkte=len(e.get("standpunkte") or []), fotos=sum(s_.get("anzahl", 0) for s_ in e.get("standpunkte") or []),
              hinweis="SOFORT DEM NUTZER SCHICKEN (Bild + Standpunktliste aus dem Text); Foto vor Ort pruefen: tools/foto_auftrag_skizze.py --pruefen <json> <foto>" if e.get("luecken") else "keine Luecke")
    except Exception as e_: print(f"Fotoauftrag-Skizze ({wann}) nicht erzeugt: {type(e_).__name__} {e_}", flush=True)


def zusatz_aus_einpassung(Z):
    """27.11.2026 (Review-Punkt 4): Zusatzordner ohne Handeintrag in objekt.json - jede modelle/<ziel>/messprotokoll/*/einpassung.json
    (tools/teilmodell_spuren_einpassen.py) nennt 'ref' = <zusatz>/sparse_handy/0; der Zusatzordner ist dessen Grossvater. Nur existierende Ordner."""
    out = []
    for ep in sorted(glob.glob(os.path.join(Z, "messprotokoll", "*", "einpassung.json"))):
        try: ref = json.load(open(ep)).get("ref") or ""
        except Exception: continue
        o_ = os.path.dirname(os.path.dirname(os.path.normpath(ref))) if ref else ""
        if o_ and os.path.isfile(os.path.join(o_, "registrierung.json")) and o_ not in out: out.append(o_)
    return out


def zusatz_ordner(obj, Z=None):
    """Registrierte Zusatzfotos (Handy) aus objekt.json 'zusatzfotos' (Ordner oder Liste); ohne Eintrag automatisch aus messprotokoll/*/einpassung.json (Z).
    Gilt ein Ordner, wenn er selbst oder ein Unterordner (z. B. lg/) registrierung.json + sparse_handy/0/images.bin hat (tools/zusatzfotos_registrieren.py
    registrieren --aus). -> (gefunden, ohne_registrierung)."""
    w_ = obj.get("zusatzfotos") or []; w_ = [w_] if isinstance(w_, str) else list(w_); gef, fehlt = [], []
    if not w_ and Z: w_ = zusatz_aus_einpassung(Z)
    for o_ in w_:
        k_ = next((k for k in [o_] + sorted(glob.glob(os.path.join(o_, "*"))) if os.path.isfile(os.path.join(k, "registrierung.json"))
                   and os.path.isfile(os.path.join(k, "sparse_handy", "0", "images.bin"))), None)
        (gef if k_ else fehlt).append(k_ or o_)
    return gef, fehlt


def kanten_mit_zusatz(B, Z, AU, FV, KD, log, obj):
    """28.11.2026 (schwabentor-1122: 327 + 72 registrierte Handyfotos gingen NUR in die dichte Wolke, die Kantenstufe las nur die 903 Kameras der Ausrichtung):
    registrierte Zusatzordner (zusatz_ordner: objekt.json 'zusatzfotos' oder messprotokoll/*/einpassung.json) per tools/ausrichtung_zusatz.py (Rahmen-Tor an den
    gemeinsamen Referenzbildern) in eine KOPIE der Ausrichtung + Bild-Linkordner unter KD/zusatz. -> (ausrichtung, bilder) fuer die Kantenstufe; ohne Zusatz
    oder bei Fehler die Originale (Meldung). Abschalten: RCPARK_KANTEN_ZUSATZ=0."""
    zd = os.path.join(KD, "zusatz"); aj = os.path.join(zd, "ausrichtung_mit_zusatz.json"); ab = os.path.join(zd, "bilder"); t0 = time.time()
    def altstand_weg():                                                  # Linkordner eines frueheren Laufs nicht stehen lassen: ebenen_bauplan/vordach_profil nehmen ihn sonst als Bildordner
        if os.path.isdir(ab):
            for f_ in os.listdir(ab):
                if os.path.islink(os.path.join(ab, f_)): os.unlink(os.path.join(ab, f_))
            if not os.listdir(ab): os.rmdir(ab)
    if os.environ.get("RCPARK_KANTEN_ZUSATZ", "1") == "0": altstand_weg(); return AU, FV
    gef, _ = zusatz_ordner(obj, Z)
    if not gef: altstand_weg(); notiz(B, "kanten_zusatz", True, uebersprungen="keine registrierten Zusatzordner"); return AU, FV
    rc, _ = lauf(B, "kanten_zusatz", [PYC, "-I", "tools/ausrichtung_zusatz.py", "--ausrichtung", AU, "--fotos", FV, "--zusatz"] + gef + ["--aus_json", aj, "--aus_bilder", ab], log, ok=(0, 3))
    if rc != 0 or not frisch(aj, t0):
        altstand_weg(); notiz(B, "kanten_zusatz_ergebnis", rc == 3, ordner=gef, hinweis=f"rc {rc}: keine Zusatzkamera uebernommen - Kantenstufe mit den Kameras der Ausrichtung (Bericht {aj}.bericht.json)"); return AU, FV
    ber = json.load(open(aj + ".bericht.json"))
    notiz(B, "kanten_zusatz_ergebnis", True, neu=ber["neu_gesamt"], kameras=ber["kameras_gesamt"],
          ordner=[f"{e['ordner']}: rahmen {'ok' if e['rahmen_ok'] else 'ABGELEHNT ' + e.get('grund', '')}, neu {e['neu']}" for e in ber["ordner"]])
    return aj, ab


def k_zusatz(B, Z, ZR, AU, FV, log, obj):
    """28.11.2026 (schwabentor-1122: Kantenstufe nahm 399 Handyfotos, Foto-Tor/Wandbild/Foto-F1 lesen aber messprotokoll/K-*.json - fuer sie gab es keine):
    tools/kameras_zusatz.py schreibt K-Dateien der registrierten Zusatzordner (zusatz_ordner) im gueltigen Rahmen (RAHMEN.json, nach fototor_kameras),
    Rahmen-Tor wie ausrichtung_zusatz.py. Abschalten RCPARK_K_ZUSATZ=0 (oder RCPARK_KANTEN_ZUSATZ=0); dann und bei Fehler Rueckfall auf das Original
    (eigene Zusatz-K-Dateien beiseite, rote Notiz bei Fehler - kein stilles Weiter)."""
    weg = [PYC, "-I", "tools/kameras_zusatz.py", ZR, "--weg"]
    if os.environ.get("RCPARK_K_ZUSATZ", "1") == "0" or os.environ.get("RCPARK_KANTEN_ZUSATZ", "1") == "0":
        lauf(B, "k_zusatz_weg", weg, log, ok=(3,)); notiz(B, "k_zusatz", True, uebersprungen="abgeschaltet (RCPARK_K_ZUSATZ/RCPARK_KANTEN_ZUSATZ=0) - nur Original-K-Dateien"); return
    gef, _ = zusatz_ordner(obj, Z)
    if not gef: lauf(B, "k_zusatz_weg", weg, log, ok=(3,)); notiz(B, "k_zusatz", True, uebersprungen="keine registrierten Zusatzordner"); return
    rc, _ = lauf(B, "k_zusatz", [PYC, "-I", "tools/kameras_zusatz.py", ZR, "--ausrichtung", AU, "--fotos", FV, "--zusatz"] + gef, log, ok=(0, 3))
    bj = os.path.join(ROOT, obj.get("audit", os.path.join(os.path.relpath(Z, ROOT), "audit")), "kameras_zusatz.json")
    ber = json.load(open(bj)) if os.path.isfile(bj) else {}
    if rc not in (0, 3) or ber.get("rc") != rc:
        if ber.get("rc") != rc: lauf(B, "k_zusatz_weg", weg, log, ok=(3,))        # Absturz: Bericht fehlt/alt -> eigene K-Dateien sicher beiseite
        notiz(B, "k_zusatz_ergebnis", False, ordner=gef, fehler=f"rc {rc}: {ber.get('fehler') or 'Absturz'} - Zusatz-K-Dateien NICHT geschrieben, Foto-Tor/Wandbild/F1 nur mit den Original-Kameras ({bj})"); return
    notiz(B, "k_zusatz_ergebnis", True, geschrieben=ber.get("geschrieben", 0), verworfen=len(ber.get("verworfen") or []), beiseite=ber.get("beiseite", 0), rahmen=ber.get("rahmen"),
          ordner=[f"{e['ordner']}: rahmen {'ok' if e.get('rahmen_ok') else 'ABGELEHNT ' + str(e.get('grund') or e.get('fehler', ''))}, kandidaten {e.get('neu', 0)}" for e in ber.get("ordner") or []])


def abdeckung_zusatz(B, ZR, Z, AU, log, obj):
    """26.11.2026 (Spec Vollautomatik 1b-1d; Handyfotos Schwabentor: Bruecke/Treppe/Unterdurchgang fehlten im Netz und wurden nirgends gemeldet): nach der Registrierung
    von Zusatzfotos tools/abdeckung_meldung.py je Ordner -> audit/abdeckung_meldung.{json,md,png} (mehrere Ordner: audit/abdeckung_<ordner>/). Schritt 'abdeckung_zusatz'
    rot mit Grund (Zone nicht belegt/duenn + Fotoauftrag), gruen wenn alle Zonen belegt. Nur Meldung: KEIN Abbruch der Kette. Ohne 'zusatzfotos' uebersprungen."""
    gef, fehlt = zusatz_ordner(obj, Z)
    if not gef and not fehlt: notiz(B, "abdeckung_zusatz", True, uebersprungen="keine Zusatzfotos (objekt.json 'zusatzfotos' fehlt, keine messprotokoll/*/einpassung.json)"); return []
    for o_ in fehlt: notiz(B, "abdeckung_zusatz", False, fehler=f"Zusatzordner {o_} ohne registrierung.json + sparse_handy/0 - Registrierung lief nicht (tools/zusatzfotos_registrieren.py registrieren)")
    if not gef: return []
    if not os.path.exists(AU): notiz(B, "abdeckung_zusatz", False, fehler=f"{AU} fehlt - ohne SFM-Ausrichtung keine Kameras im Modellrahmen, keine Abdeckungsmeldung"); return []
    au_ = os.path.join(Z, "audit"); os.makedirs(au_, exist_ok=True); zon = os.path.join(Z, "abdeckung_zonen.json"); hw_ = ""
    if not os.path.exists(zon):                                          # ohne Zonenliste: Waende + Dach aus objekt.json, keine Sonderstellen (nichts geraten)
        zon = os.path.join(au_, "abdeckung_zonen_standard.json"); json.dump(dict(zweck="Standard der Kette: Waende aus objekt.json, Dach; Sonderstellen fehlen",
                                                                                  waende="auto", dach=True, sonderstellen=[]), open(zon, "w"), indent=1)
        hw_ = "modelle/<ziel>/abdeckung_zonen.json fehlt - nur Waende/Dach gemeldet, Sonderstellen (Anbauten, Bruecken) dort eintragen; "
    erg = []
    for o_ in gef:
        aus = au_ if len(gef) == 1 else os.path.join(au_, "abdeckung_" + os.path.basename(os.path.normpath(o_))); t0 = time.time()
        cmd = [PYC, "-I", "tools/abdeckung_meldung.py", "--objekt", ZR, "--zonen", zon, "--registrierung", os.path.join(o_, "registrierung.json"),
               "--sparse", os.path.join(o_, "sparse_handy", "0"), "--ausrichtung", AU, "--aus", aus]
        cmd += [x for n_, f_ in (("--bilder", "bilder"), ("--teilmodelle", "teilmodell")) if os.path.isdir(os.path.join(o_, f_)) for x in (n_, os.path.join(o_, f_))]
        rc, _ = lauf(B, "abdeckung_meldung", cmd, log, timeout=1800)
        j_ = os.path.join(aus, "abdeckung_meldung.json")
        if not frisch(j_, t0): notiz(B, "abdeckung_zusatz", False, ordner=o_, fehler=f"{j_} nicht geschrieben (rc {rc}) - Abdeckung UNBEKANNT"); continue
        m_ = json.load(open(j_)); offen = [f"{e['name']}: {e['status']} ({'; '.join(e['fehlt'])})" for e in m_["zonen"] if e["status"] != "belegt"]
        notiz(B, "abdeckung_zusatz", not offen, ordner=o_, eingeordnet=f"{m_['eingeordnet']}/{m_['fotos']}", gruende=m_["gruende"], nicht_belegt=offen,
              fotoauftrag=[a_["stelle"] for a_ in m_["fotoauftrag"]], bild=os.path.join(aus, "abdeckung_meldung.png"), md=os.path.join(aus, "abdeckung_meldung.md"),
              hinweis=hw_ + "ANSEHEN: Bild + Fotoauftrag im MD; im Modell gilt an nicht belegten Stellen 'nicht belegt' (kein Erfinden)")
        erg.append(m_)
        # Sonderstelle mit Lagedatei und offenen Teilen -> Fotoauftrag mit Karte (Fernfotos Hauptbau+Stelle, Nahfotos je Teil); nur Meldung
        for g_ in sorted({e.get("gruppe") for e in m_["zonen"] if e.get("gruppe") and e["status"] != "belegt"}):
            fa_ = os.path.join(aus, "fotoauftrag_" + g_.lower())
            lauf(B, "foto_auftrag_lage", [PY, "-I", "tools/foto_auftrag_lage.py", "--objekt", ZR, "--zonen", zon, "--meldung", j_, "--stelle", g_, "--aus", fa_], log, ok=(0, 1), timeout=900)
    return erg


def seiten_wiederholen(B, a, ZR, Z, D, fo, sl, t_sl, log, bp, py_kette=None):
    """23.11.2026 KETTENLUECKE (Lauf 1122q): Stufe seiten holte Fotos fuer ungesehene Waende nach (327 Kameras), aber erst NACH Wandbild/Bauplan/Bau - der Lauf baute ohne sie.
    Jetzt (tools/seiten_wiederholung.py): (1) ungesehene Waende mit >= 1 BELEGTEN neuen Kamera (audit/kameras_nachtragen_tor.json dieses Laufs), (2) Wandbild nur dieser
    Waende neu in <daten>/fassade_nachgeholt, (3) Abdeckung vorher/nachher mit dem Mass von seiten_luecken; steigt sie >= MIN_GEWINN -> (4) EIN Teillauf dieser Kette
    ab RCPARK_SEITEN_WIEDERHOLUNG_AB (Standard: seiten_wiederholung.startstufe = frueheste Stufe nach fototor, deren Werkzeuge K-Dateien lesen; 23.11.: fassaden) bis seiten mit RCPARK_TEILLAUF=1 (kein Nachholen, keine zweite Wiederholung). Der Bericht B wird danach neu
    geladen (der Teillauf schreibt dieselbe Datei). Rueckgabe True = Teillauf lief (seine Stufen stehen im Bericht), sonst False (wie bisher)."""
    import seiten_wiederholung as SW
    kand, grund = SW.kandidaten(os.path.join(Z, "audit", "kameras_nachtragen_tor.json"), sl, seit=t_sl)
    if not kand: notiz(B, "seiten_wiederholung", True, wiederholt=False, grund=grund); return False
    ids = ",".join(w_["id"] for w_ in kand); fn = fo + "_nachgeholt"; gj = os.path.join(Z, "audit", "seiten_gewinn.json")
    if os.path.isdir(fn): shutil.rmtree(fn)                               # eigener Ausgabeordner dieser Probe (Stand eines frueheren Laufs gilt nicht)
    sj = os.path.join(Z, "audit", "ortho_sperre.json"); sp_alt = os.environ.get("RCPARK_ORTHO_SPERRE"); gesperrt = None
    if os.path.exists(sj): os.remove(sj)                                  # Sperre eines frueheren Laufs gilt nicht
    def probe(name_o, name_g):                                            # Wandbild der Kandidaten (mit Einzelbildern fuer wandbild_einigkeit) + Gewinn-Tor (Abdeckung UND Deckungsgleichheit, 23.11.2026)
        if os.path.isdir(fn): shutil.rmtree(fn)
        t0_ = time.time()
        if lauf(B, name_o, [PY, "-W", "ignore", "-I", "tools/fassade_ortho.py", ZR, "--messflaeche", "eben", "--aus", fn, "--nur", ids, "--min-flaeche", "6", "--einzeln"], log)[0] != 0: return None, None
        rc_ = lauf(B, name_g, [PY, "-I", "tools/seiten_wiederholung.py", "gewinn", sl, fn, "--aus", gj, "--alt", fo] + ([] if gesperrt else ["--sperre-aus", sj]), log, ok=(0, 3))[0]
        return rc_, (json.load(open(gj)) if frisch(gj, t0_) else None)
    t0 = time.time(); rc_g, g = probe("seiten_gewinn_ortho", "seiten_gewinn")
    if rc_g is None:
        notiz(B, "seiten_wiederholung", False, wiederholt=False, fehler=f"Wandbild der Waende {ids} mit den neuen Kameras gescheitert - nachgeholte Kameras bleiben fuer diesen Lauf ungenutzt"); return False
    if rc_g == 3 and g and g.get("sperre") and os.path.exists(sj):        # (c) uneiniges Wandbild: EINMAL ohne die uneinigsten Fotos (wandbild_einigkeit.ausschluss_vorschlag); gilt dann auch fuer den Teillauf
        gesperrt = json.load(open(sj)); os.environ["RCPARK_ORTHO_SPERRE"] = sj; g0 = g.get("waende")
        rc_g, g = probe("seiten_gewinn_ortho_gesperrt", "seiten_gewinn_gesperrt")
        if rc_g != 0 or not g or not g.get("wiederholen"):
            if sp_alt is None: os.environ.pop("RCPARK_ORTHO_SPERRE", None)
            else: os.environ["RCPARK_ORTHO_SPERRE"] = sp_alt
            notiz(B, "seiten_wiederholung", rc_g in (0, 3), wiederholt=False, kandidaten=kand, gewinn=g0, gewinn_gesperrt=(g or {}).get("waende"), sperre=gesperrt,
                  grund="Abdeckung ohne Deckungsgleichheit - Kameras ungenau; auch ohne die uneinigsten Fotos kein Gewinn"); return False
    if rc_g != 0 or not g or not g.get("wiederholen"):
        mel_ = "; ".join(f"{w_['id']}: {w_['meldung']}" for w_ in (g or {}).get("waende") or [] if w_.get("meldung"))
        notiz(B, "seiten_wiederholung", rc_g in (0, 3), wiederholt=False, kandidaten=kand, gewinn=(g or {}).get("waende"),
              grund=(mel_ or "Abdeckung der ungesehenen Waende steigt nicht messbar") if rc_g == 3 else f"seiten_wiederholung gewinn rc {rc_g}"); return False
    ab_ = os.environ.get("RCPARK_SEITEN_WIEDERHOLUNG_AB"); ab_grund = "RCPARK_SEITEN_WIEDERHOLUNG_AB" if ab_ else ""      # 23.11.2026 (1122t: Sued-Relief der Stufe fassaden lief ohne die nachgeholten Kameras):
    if not ab_: ab_, ab_grund = SW.startstufe(open(os.path.abspath(__file__)).read(), STUFEN)                               # frueheste kamera-lesende Wandstufe nach fototor, nur bei echtem Gewinn (Einigkeits-Tor)
    cmd = SW.teillauf_befehl(py_kette or sys.executable, a.quelle, a.ziel, ab_, trotz_lage="--trotz-lage" in sys.argv)
    tB = dict(schritte=[], _pfad=os.path.join(D, "seiten_wiederholung_schritt.json")); alt = os.environ.get("RCPARK_TEILLAUF"); os.environ["RCPARK_TEILLAUF"] = "1"
    try: rc_t, _ = _lauf_einmal(tB, "seiten_wiederholung_teillauf", cmd, log, ok=(0, 4), timeout=2 * float(os.environ.get("RCPARK_STUFE_MAX_S", "10800")))      # rc 4 = eine Stufe des Teillaufs rot (steht einzeln im Bericht)
    finally:
        if alt is None: os.environ.pop("RCPARK_TEILLAUF", None)
        else: os.environ["RCPARK_TEILLAUF"] = alt
        if gesperrt is not None:
            if sp_alt is None: os.environ.pop("RCPARK_ORTHO_SPERRE", None)
            else: os.environ["RCPARK_ORTHO_SPERRE"] = sp_alt
    try: neu_ = json.load(open(bp))
    except Exception as e_: neu_ = None; print(f"Bericht nach dem Teillauf nicht lesbar ({type(e_).__name__} {e_}) - Stufen des Teillaufs fehlen im Bericht", flush=True)
    if neu_ and len(neu_.get("schritte") or []) >= len(B["schritte"]): B.clear(); B.update(neu_); B["_pfad"] = bp
    B["schritte"].extend(tB["schritte"])
    try: nach_ = {w_["nr"]: w_.get("abdeckung") for w_ in json.load(open(sl)).get("waende", [])} if os.path.getmtime(sl) > t0 else {}
    except Exception: nach_ = {}
    notiz(B, "seiten_wiederholung", rc_t in (0, 4), wiederholt=True, ab=ab_, ab_grund=ab_grund, teillauf_rc=rc_t, waende=[dict(w_, nachher_ortho=next((x_["nachher"] for x_ in g["waende"] if x_["id"] == w_["id"]), None), nachher_bericht=nach_.get(w_["nr"])) for w_ in kand],
          sperre=gesperrt, hinweis="ANSEHEN: audit/seiten.jpg, audit/neben_*.jpg - die nachgeholten Waende sind jetzt im Wandbild/Bau dieses Laufs; Teillauf-Stufen im Bericht nach LAUF_START ab=" + ab_)
    return True


def main():
    if os.environ.pop("RCPARK_PLATZ_TOR", None) is not None: print("ACHTUNG: RCPARK_PLATZ_TOR (nur fuer Tests) war gesetzt - im Kettenlauf entfernt, das Platztor gilt", flush=True)
    ap = argparse.ArgumentParser(); ap.add_argument("quelle"); ap.add_argument("--ziel", required=True)
    ap.add_argument("--trotz-lage", action="store_true", help="Fotostufen auch dann rechnen, wenn die Lage-Tore rot sind (nur zum Untersuchen)"); ap.add_argument("--ab", default="anlegen", choices=STUFEN); ap.add_argument("--bis", default="vergleich", choices=STUFEN)
    ap.add_argument("--fremd", nargs="*", default=[]); ap.add_argument("--commons-kategorie", default=""); ap.add_argument("--ohne-video", action="store_true"); ap.add_argument("--ohne-netz", action="store_true", help="Stufe commons: nur die Commons-Kategorie, keine weiteren Netzquellen (tools/netz_fotos_holen.py)")
    ap.add_argument("--ohne-weitere-fotos", action="store_true", help="nur fotos_dir + Commons/Video (alt); Standard: alle Fotoordner des Objekts unter rc-park_daten (tools/fotoquellen.py) als Fremdquelle vorpruefen")
    ap.add_argument("--dicht-stufe", default="schnell", choices=["grob", "schnell", "fein"], help="schnell = ohne geometrischen PatchMatch-Durchgang (Standard 15.11.2026); fein nur wenn ein Tor zweifelt"); ap.add_argument("--referenz-wolke", default=""); ap.add_argument("--max-loesung", type=int, default=3); ap.add_argument("--fotos", default="", help="fotos_dir ersetzen"); ap.add_argument("--mapper", default="", choices=["", "auto", "auto_alt", "global", "inkrementell", "konsens"], help="an iphone_sfm.py durchreichen; leer = dessen Standard (auto = Konsens zuerst, bei Datenmangel Meldung + alter Weg). konsens = erzwingen: zwei globale Laeufe + Rueckgrat (modelle/GLOBALER_MAPPER_STABIL.md)")
    ap.add_argument("--teilbau", default="", help="nur tools/bauteil_schleife.py: Plan eines TEILBAUS (ein Bauteil auf eingefrorenem Stand, eigener Ausgabeordner)")
    a = ap.parse_args()
    if a.teilbau:                                                             # 25.11.2026 TEILBAU - kein Ersatz fuer den vollen Lauf
        _TB.update(__import__("bauteil_schleife").plan_laden(a.teilbau, ROOT, a.ziel)); a.ab, a.bis = _TB["ab"], "bauplan"
    if platte_fehler(): print("ABBRUCH: " + platte_fehler(), flush=True); return 2                  # 17.11.2026: ohne eingehaengte Datenplatte entstand der Kettenordner auf der Systemplatte
    D = _TB["daten"] if _TB else f"/media/oem/scan/rc-park_daten/{a.ziel}"; os.makedirs(D, exist_ok=True); log = os.path.join(D, "gesamtkette.log"); log_ab = sum(1 for _ in open(log, errors="replace")) if os.path.exists(log) else 0; t_lauf = time.time()
    Z = os.path.join(ROOT, "modelle", a.ziel); ZJ = os.path.join(Z, "objekt.json"); ZR = os.path.relpath(ZJ, ROOT)
    bp = os.path.join(D, "gesamtkette_bericht.json")
    B = json.load(open(bp)) if os.path.exists(bp) and a.ab != "anlegen" else dict(quelle=a.quelle, ziel=a.ziel, start=time.strftime("%Y-%m-%d %H:%M"), schritte=[])
    B.setdefault("schritte", []).append(dict(stufe="LAUF_START", ok=True, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), ab=a.ab, bis=a.bis, **({"teilbau": _TB["bauteil"]} if _TB else {}))); n_start = len(B["schritte"])      # 16.11.2026: der Bericht haengt alle Laeufe aneinander - Marke, damit man den letzten findet
    if os.environ.get("RCPARK_STUFEN_SPUR") == "1": os.environ.setdefault("RCPARK_STUFEN_SPUR_AUS", os.path.join(D, "stufen_spur.jsonl"))      # 28.11.2026: auch Parallelgruppen (eigener Bericht) schreiben dorthin
    B["_pfad"] = bp; i0, i1 = STUFEN.index(a.ab), STUFEN.index(a.bis); dran = lambda s: i0 <= STUFEN.index(s) <= i1 and (not _TB or s in __import__("bauteil_schleife").TEIL_GRUPPEN)   # Teilbau: Gruppe fassaden nie (nicht teilbar)
    B.pop("schwellen_zeile", None)                                            # 25.11.2026: Zeile des Schwellen-Tors gilt nur fuer DIESEN Lauf
    QJ = os.path.join(ROOT, "modelle", a.quelle, "objekt.json"); P = os.path.join(D, "pipe")

    # 28.11.2026 AUSLASTUNG je Takt (tools/auslastung_messen.py; endet mit der Kette, kein Zeitplan) -> <daten>/auslastung/<job>.jsonl, Auswertung in der Stufe laufzeit.
    # Nur in Job-Laeufen (RCPARK_JOB), nie im Teillauf; RCPARK_AUSLASTUNG=0 schaltet ab.
    AUSL = os.path.join(D, "auslastung", os.environ.get("RCPARK_JOB", "") + ".jsonl"); _ausl_p = [None]
    if os.environ.get("RCPARK_JOB") and not TEILLAUF and os.environ.get("RCPARK_AUSLASTUNG") != "0":
        try:
            if os.path.exists(AUSL): os.remove(AUSL)
            os.environ["RCPARK_VRAM_PROFIL"] = os.path.join(__import__("pfade").arbeits_wurzel()[0], "vram_profil_" + os.environ["RCPARK_JOB"] + ".jsonl")      # 05.12.2026: echte VRAM-Spitze je GPU-Prozess (tools/vram_profil.py; Temp = fluechtig, ausserhalb der Overlay-Wurzeln von vorziehen), Auswertung stufen_parallel.bedarf_fortschreiben
            if os.path.exists(os.environ["RCPARK_VRAM_PROFIL"]): os.remove(os.environ["RCPARK_VRAM_PROFIL"])
            _ausl_p[0] = subprocess.Popen([sys.executable, "-I", os.path.join(ROOT, "tools", "auslastung_messen.py"), AUSL, "--eltern", str(os.getpid())],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _RP.AUSLASTUNG[0] = AUSL                                         # 06.12.2026 Prognose-Bericht liest die Messung je Stufe aus denselben Proben
        except Exception as e: print("Auslastungsmessung nicht gestartet:", type(e).__name__, e, flush=True)
    _BESTAND_RS = []                                                          # 24.11.2026: Zonen mit BESTAND RUECKSCHRITT in DIESEM Lauf (tools/bestand_tor.py)
    _HAND = []                                                                # 24.11.2026: Ergebnis hand_vergleich DIESES Laufs (x von N PASST)
    _STUFIG_RS = []                                                           # 25.11.2026: Zonen mit STUFIGKEIT ROT in DIESEM Lauf (tools/stufigkeit_tor.py)

    def abschluss(rc=0, abbruch=""):
        """Ende JEDES Laufs, auch der Abbrueche (17.11.2026: `return 3/4` mitten in der Kette liess 'lauf_ergebnis' und oft auch 'lage' des VORIGEN Laufs im Bericht stehen - der Bericht sah gut aus, der Lauf war abgebrochen)."""
        _ABSCHLUSS[0] = None
        try:                                                                   # 18.12.2026 WANDUHR gesamt/Hauptfaden/Cache-Wirksamkeit (tools/stufen_zeiten.py) + <laufordner>/stufen_zeiten.json
            def _zl(z_): print(z_, flush=True); open(log, "a").write(z_ + "\n")
            __import__("stufen_zeiten").schreiben(os.path.dirname(B["_pfad"]), B["schritte"][n_start:], _zl)
        except Exception as e: print("Stufenzeiten nicht geschrieben:", type(e).__name__, e, flush=True)
        _FB.beenden(B, notiz, log)                                             # 01.12.2026 FLIESSBAND: nicht eingesammelte Tore verwerfen (linear waeren sie nicht gelaufen)
        if _ausl_p[0] is not None:
            try: _ausl_p[0].terminate(); _ausl_p[0].wait(timeout=10)
            except Exception: pass
        if abbruch: print("ABBRUCH: " + abbruch, flush=True); notiz(B, "abbruch", False, fehler=abbruch)
        try:                                                                   # 15.11. (Nutzer): Warnungen aller Logs des Laufs in den Bericht - nichts ungelesen verwerfen
            sys.path.insert(0, os.path.join(ROOT, "tools")); import log_warnungen as LW
            w = LW.sammeln([log] + sorted(glob.glob(os.path.join(P, "*.log"))) + sorted(glob.glob(os.path.join(P, "sfm", "*.log"))), ab_zeile={log: log_ab}, seit=t_lauf)
            B["warnungen"] = [dict(n=e["n"], text=e["text"][:240], datei=os.path.basename(e["datei"]), zeile=e["zeile"]) for e in w[:40]]
            print(f"WARNUNGEN im Lauf: {len(w)} verschiedene (Bericht 'warnungen'); haeufigste: " + " | ".join(f"{e['n']}x {e['text'][:90]}" for e in w[:3]), flush=True)
        except Exception as e: print("Warnungen nicht gesammelt:", type(e).__name__, e, flush=True)
        try:                                                                   # 22.11.2026 VERLUSTBILANZ (tools/verlustbilanz.py): je Stufe rein/raus/verloren+Grund; stille Verluste = WARNUNG (Clip hBlkpdGf6LY ging ohne Zeile verloren)
            B.pop("verlustbilanz", None); import verlustbilanz as VB
            B["verlustbilanz"] = VB.bilanz(D, Z, B=B, n_start=n_start, seit=t_lauf, log=log, log_ab=log_ab); VB.drucken(B["verlustbilanz"], log)
            if B["verlustbilanz"]["warnungen"] and os.environ.get("RCPARK_VERLUST_ROT") == "1": notiz(B, "verlustbilanz", False, fehler="; ".join(B["verlustbilanz"]["warnungen"])[:400])
        except Exception as e: print("Verlustbilanz nicht erstellt:", type(e).__name__, e, flush=True)
        try: B["massstab_zeile"] = __import__("massstab_hoehe_tor").ergebnis_zeile(os.path.join(Z, "audit"), seit=t_lauf) or None   # 25.11.2026: Massstab- + Hoehen-Tor (mit Trennung) sichtbar
        except Exception as e: B["massstab_zeile"] = f"MASSSTAB-/HOEHEN-ZEILE NICHT GELESEN: {type(e).__name__} {e}"[:200]
        B.pop("bauweise_zeile", None)                                          # 30.11.2026 BAUWEISE-BILANZ (tools/bauweise_bilanz.py): letzte Stufe vor der Ergebniszeile
        if not TEILLAUF and os.path.isdir(os.path.join(Z, "audit")):
            try: bauweise_stufe(B, ZR, Z, log, voll=not _TB and not abbruch)
            except Exception as e: B["bauweise_zeile"] = f"BAUWEISE NICHT GEPRUEFT ({type(e).__name__} {e})"[:240]; notiz(B, "bauweise_ergebnis", False, fehler=B["bauweise_zeile"])
        try: __import__("kein_durchlass").markieren(B, n_start, notiz)      # 30.11.2026 KEIN DURCHLASS (Irrfahrt-Bericht 2 E): konflikt/nicht geprueft/uebersprungen/... bei ok=True -> ROT
        except Exception as e: B["durchlass_zeile"] = f"KEIN DURCHLASS NICHT GEPRUEFT ({type(e).__name__} {e})"[:200]; notiz(B, "kein_durchlass", False, fehler=B["durchlass_zeile"])
        B.pop("rot_inventar", None); _ri_zeilen = rot_inventar_stufe(B, a.ziel, Z, D, notiz, nur_lesen=bool(TEILLAUF or _TB or abbruch))   # 04.12.2026 M2: ROT-SAMMLER nach allen Toren (Gedaechtnis nur aus vollen Laeufen)
        ohne_u = [e["stufe"] for e in B["schritte"][n_start:] if e.get("ohne_urteil")]   # 25.11.2026: 'OHNE URTEIL' zaehlt nicht rot, steht aber in der Ergebniszeile
        rot = [e for e in B["schritte"][n_start:] if e.get("ok") is False]      # 16.11.2026: die Kette endete IMMER mit rc 0 - auch mit abgestuerzten Stufen
        rc = rc or (4 if rot else 0)
        if (_BESTAND_RS or _STUFIG_RS) and rc in (0, 4): rc = RC_BESTAND_RUECKSCHRITT      # 24.11.2026 BESTAND-TOR (25.11.: + STUFIGKEITS-TOR): eigener rc, die Ergebniszeile nennt die Zonen
        B["teilbau_ergebnis" if _TB else "teillauf_ergebnis" if TEILLAUF else "lauf_ergebnis"] = dict(**({"gelaufen": list(_TB["gelaufen"]), "hinweis": "TEILBAU - kein Ersatz fuer den vollen Lauf"} if _TB else {}), zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stufen=len(B["schritte"]) - n_start, fehlgeschlagen=[e["stufe"] for e in rot], ohne_urteil=ohne_u, rc=rc, abbruch=abbruch, verlust_warnungen=len((B.get("verlustbilanz") or {}).get("warnungen") or [])); __import__("json_sicher").schreiben(bp, B)
        print(f"ERGEBNIS DES {'TEILBAUS (TEILBAU - kein Ersatz fuer den vollen Lauf)' if _TB else 'TEILLAUFS (seiten_wiederholung)' if TEILLAUF else 'LAUFS'}: {len(B['schritte']) - n_start} Stufen, " + (f"{len(rot)} NICHT in Ordnung: " + ", ".join(e["stufe"] for e in rot) if rot else "alle in Ordnung") + (" - ABGEBROCHEN" if abbruch else "")
              + (" - OHNE URTEIL: " + ", ".join(ohne_u) if ohne_u else "")
              + ("".join(" - BESTAND RUECKSCHRITT: " + r_ for r_ in _BESTAND_RS)) + ("".join(" - STUFIGKEIT ROT: " + r_ for r_ in _STUFIG_RS)) + bauteile_zeile(_HAND, _BESTAND_RS, B, n_start)
              + (f" - {B['schwellen_zeile']}" if B.get("schwellen_zeile") else "") + (f" - {B['sicht_zeile']}" if B.get("sicht_zeile") else "")
              + (f" - {B['massstab_zeile']}" if B.get("massstab_zeile") else "") + (f" - {B['bauweise_zeile']}" if B.get("bauweise_zeile") else "") + (f" - {B['durchlass_zeile']}" if B.get("durchlass_zeile") else "")
              + (f" - {B['konvergenz_zeile']['zeile']}" if (B.get("konvergenz_zeile") or {}).get("ab") == n_start else "") + f" - {(B.get('rot_inventar') or {}).get('zeile')}", flush=True)   # 25.11.2026: nur die Zeile DIESES Laufs
        if not TEILLAUF and not _TB and not abbruch and os.path.isdir(os.path.join(Z, "audit")): verlauf_bauteile(Z, _HAND, _BESTAND_RS, B, n_start, rc)      # nie einen Objektordner anlegen
        for z_ in ergebnis_rot_zeilen(B, n_start, rot) + _ri_zeilen: print(z_, flush=True)      # 04.12.2026 M2: nichts Rotes gekuerzt
        cs_ = B.get("code_stand") or {}; print(f"CODESTAND DES LAUFS: {cs_.get('zweig') or ('DETACHED' if cs_.get('detached') else '?')} @{str(cs_.get('head') or 'kein git')[:9]} in {cs_.get('wurzel', ROOT)}" + (" - UEBERSTIMMT: " + "; ".join(cs_.get("sperre") or [])[:200] if cs_.get("ueberstimmt") else ""), flush=True)
        print("GESAMTKETTE_TEILBAU_ENDE" if _TB else "GESAMTKETTE_TEILLAUF_ENDE" if TEILLAUF else "GESAMTKETTE_ENDE", bp, flush=True); return rc      # Teillauf: eigene Marke (Waechter/Skills suchen GESAMTKETTE_ENDE)
    _ABSCHLUSS[0] = abschluss
    try:                                                                       # 28.11.2026 CODESTAND (tools/kette_codestand.py): 1128e/f liefen aus main ohne Integrationszweig merge-1128
        import kette_codestand as KC; _CS, _CS_G, _CS_SPERRE = KC.preflight(ROOT, a.ziel); B["code_stand"] = _CS; B["schritte"][n_start - 1]["code"] = _CS.get("head", "kein git")
    except Exception as e: _CS, _CS_G, _CS_SPERRE = {}, [], False; print("CODESTAND nicht bestimmt:", type(e).__name__, e, flush=True)
    if _CS_SPERRE: return abschluss(3, "CODESTAND GESPERRT: " + "; ".join(_CS_G)[:600] + " (ueberstimmen nur bewusst: RCPARK_PREFLIGHT_ZWEIG=0)")
    if _CS_G: notiz(B, "code_stand", True, hinweis="UEBERSTIMMT: " + "; ".join(_CS_G)[:400])
    pf_aus = KPF_TEST_AUS(a.ziel)                                            # nur Testobjekte '_schnelltest*' (tools/test_kette_stabil.py prueft Abbruchwege HINTER dem Preflight)
    if pf_aus: print(f"ACHTUNG: PREFLIGHT AUS (RCPARK_PREFLIGHT=test_aus, nur Testobjekt {a.ziel})", flush=True)
    if not TEILLAUF and not pf_aus:                                           # 25.11.2026 PREFLIGHT (tools/kette_preflight.py, < 1 min): 23 % der Kettenzeit 1122* waren Infrastruktur (Generator/daten fehlten
        t_pf = time.time(); import kette_preflight as KPF                     # im Arbeitsbaum, NameError, Syntax) - alles vor der ersten Stufe pruefbar. Rot -> Abbruch, nichts gerechnet.
        F_pf, H_pf = KPF.pruefen(ROOT, a.ziel, a.quelle, dran=[s_ for s_ in STUFEN if dran(s_)], teilbau=bool(_TB), daten=D,     # 28.11.: + TEILBAU_IN_OBJEKT
                                 platz=lambda: ("PLATZ ZU KNAPP (tools/platz_pruefen.py)" if platz_tor_rc() != 0 else platz_fehler([D])))
        for z_ in KPF.zeilen(F_pf, H_pf): print(z_, flush=True)
        notiz(B, "preflight", not F_pf, sekunden=round(time.time() - t_pf), **({"fehler": "; ".join(f"{c_}: {t_}" for c_, t_ in F_pf)[:800]} if F_pf else {}), **({"hinweise": H_pf} if H_pf else {}))
        if F_pf: return abschluss(3, f"PREFLIGHT ROT ({', '.join(sorted({c_ for c_, _ in F_pf}))}) - vor der ersten Stufe, nichts gerechnet")
    import stufen_parallel as SP_b                                            # 29.11.2026 (1129b: Schalter an, ohne JOB_GPU_MB gestartet -> Gruppen still sequentiell): Buchung beim Start pruefen
    _gb = SP_b.start_pruefung()
    if _gb: SP_b.nicht_gelaufen(B, "buchung", _gb, log, notiz)
    if not TEILLAUF:                                                          # 01.12.2026 PLANER (Standard AN, RCPARK_PLANER=0 aus): Stand + Grund sichtbar in Log und Bericht
        _pz = _FB.planer_zeile(); print(_pz, flush=True); notiz(B, "parallel_planer", True, hinweis=_pz[:300])     # 07.12.2026: auch im Teilbau (Kurzkette lief still seriell)
        _vz = vorziehen_laden(a.ziel, D)
        print(_vz, flush=True); notiz(B, "parallel_vorziehen", True, hinweis=_vz[:300])
    if os.path.islink(P) and not os.path.exists(P) and any(dran(s_) for s_ in ("sfm", "tore", "fassaden", "seiten")):      # 17.11.2026: kaufhaus_gk/pipe zeigt auf eine externe Platte; ist sie nicht eingehaengt, sind alle `exists(pipe/...)` falsch und die Stufen fielen still aus
        notiz(B, "pipe", False, fehler=f"{P} ist eine Verknuepfung auf {os.path.realpath(P)} - Ziel fehlt (Platte nicht eingehaengt?). Stufen sfm/tore/fassaden/seiten finden ihr SfM-Netz, die dichte Wolke und das Netz nicht")

    if dran("anlegen"):
        if not os.path.exists(ZJ):
            lauf(B, "anlegen", ["python3", "-I", "tools/objekt_anlegen.py", a.ziel], log)
        q = json.load(open(QJ)); z = json.load(open(ZJ))
        for k in UEBERNEHMEN:
            if k in q: z[k] = q[k]
        if a.fotos: z["fotos_dir"] = a.fotos
        z["gesamtkette"] = dict(quelle=a.quelle, hinweis="von tools/gesamtkette.py angelegt; Masse/Pruefungen nur aus Quellen dieser Kette")
        __import__("json_sicher").schreiben(ZJ, z)
        if not isinstance(z.get("lod2"), dict) or not z["lod2"].get("id") or "rahmen" not in z:          # von null: Gebaeude per GML-Name, Rahmen aus Grundriss
            lauf(B, "rahmen_aus_lod2", [PY, "-I", "tools/rahmen_aus_lod2.py", ZR, "--schreiben"], log); z = json.load(open(ZJ))
        notiz(B, "anlegen", bool(z.get("lod2", {}).get("id")) and "rahmen" in z, lod2=z.get("lod2", {}).get("id"), fotos_dir=z.get("fotos_dir"))
    if not os.path.exists(ZJ): return abschluss(2, f"{ZR} fehlt - zuerst Stufe 'anlegen' (--ab anlegen)")
    obj = json.load(open(ZJ)); fd = obj["fotos_dir"]; fd = fd if os.path.isabs(fd) else os.path.join(ROOT, fd)
    if obj.get("fotos_dir_quelle") and os.path.realpath(fd) == os.path.realpath(os.path.join(D, "fotos")):      # 17.11.2026: nach dem ersten Lauf zeigt fotos_dir auf den SAMMELORDNER (siehe unten). Ein Einstieg --ab commons..sammeln nahm ihn dann
        fd = obj["fotos_dir_quelle"]; fd = fd if os.path.isabs(fd) else os.path.join(ROOT, fd)                  # als 'eigene Fotos': alle Fremdbilder wurden zu eigen__eigen__..., die Namen passten nicht mehr zu Netz und K-Dateien, Fremdbilder bestaetigten sich selbst
    fremd = list(a.fremd); VF = os.path.join(D, "video_frames"); CO = os.path.join(D, "commons")
    if dran("vorpruefen") and os.path.isdir(fd):            # 22.11.2026 (schwabentor-1122): fotos_dir_quelle = alter Sammelordner, 311 von 504 'eigenen' Bildern waren Video-/Commons-/Online-Bilder ohne
        from fotos_sammeln import fremde_ordner              # Vorpruefung (Einblendungen -> config-7-Paare). Deren echte Ordner gehen als Fremdquelle in die Vorpruefung; fotos_sammeln nimmt sie nur von dort.
        fie = [d_ for d_ in fremde_ordner([fd]) if d_ not in fremd]; fremd += fie
        if fie: notiz(B, "fremd_in_eigen", True, ordner=len(fie), hinweis="Fremdbilder im eigenen Fotoordner -> Vorpruefung: " + "; ".join(fie[:30]))
    if not a.ohne_weitere_fotos and dran("vorpruefen"):      # 17.11.2026 (kaufhaus_gk gegen Handmodell grob3): nur fotos_dir (333) + Commons gesammelt; iPhone-Fotos, Handyserien, Nutzerfotos, Videobilder und Mapillary
        from fotoquellen import finden as fotoquellen_finden    # desselben Gebaeudes (rund 2700 Bilder in 46 Ordnern unter rc-park_daten/kaufhaus*) blieben liegen. Alle als Fremdquelle -> bilder_vorpruefen entscheidet je Bild.
        aus_ = list((obj.get("fotos_eingang") or {}).get("ausschluss") or []) + list(obj.get("fotos_ausschluss") or [])
        weitere = [d_ for d_, _ in fotoquellen_finden(fd, ziel=D, ausschluss=aus_) if d_ not in fremd]; fremd += weitere
        notiz(B, "weitere_fotos", True, ordner=len(weitere), hinweis="tools/fotoquellen.py: " + "; ".join(os.path.relpath(d_, os.path.dirname(D)) for d_ in weitere[:60]))

    kat = a.commons_kategorie or ((obj.get("bildquellen") or {}).get("commons", {}).get("kategorien") or [""])[0]   # objekt.json bildquellen
    if dran("commons") and kat:
        lauf(B, "commons", ["python3", "-I", "tools/commons_harvest.py", "--category", kat, "--max", "120", "--width", "1600", "--out", CO], log)
    NZ = os.path.join(D, "netz")                                         # 19.11.2026 (Nutzer: "der automatische Bilderholer muss in die Pipeline"): ALLE freien Netzquellen VOR der SfM (Openverse/Flickr, Commons-Umkreis,
    if dran("commons") and not a.ohne_netz:                              # Hochblicke) - bisher erst in der spaeten Stufe 'seiten', die bei gescheiterter Lage nie drankam. Zwischenspeicher 7 Tage (netz_stand.json).
        bw = [D] + [x_ for x_ in [os.path.join(os.path.dirname(D), a.quelle)] if os.path.isdir(x_) and os.path.realpath(x_) != os.path.realpath(D)]
        rc_n = lauf(B, "netz_fotos", [PY, "-I", "tools/netz_fotos_holen.py", ZR, "--aus", NZ, "--bekannt-wurzel"] + bw, log, ok=(0, 2), timeout=4 * 3600)[0]
        if rc_n == 2: notiz(B, "netz_fotos_quellen", False, fehler="keine Netzquelle erreicht (kein Netz?) - es wird nur mit dem Bestand gerechnet")
    if os.path.isdir(NZ) and NZ not in fremd: fremd.append(NZ)
    bild = lambda d: os.path.isdir(d) and any(f.lower().endswith((".jpg", ".jpeg", ".png")) for f in os.listdir(d))
    if not bild(fd):                                       # Lehre Martinstor 2026-11-14: eigene Fotos verloren (Auslagerungsplatte) -> Commons-Kategorie wird Basis
        if not bild(CO): notiz(B, "basis", False, fehler=f"keine Bilder in fotos_dir {fd} und keine Commons-Ernte (--commons-kategorie)"); return abschluss(1)
        fd = CO; obj["fotos_dir"] = CO; __import__("json_sicher").schreiben(ZJ, obj)
        notiz(B, "basis", True, fotos_dir=CO, hinweis="ANNAHME: Bilder der Commons-Kategorie zeigen das Objekt (Kategorie = Kuratierung); Ausreisser faellt die SfM")
    if os.path.isdir(CO) and CO not in fremd and os.path.realpath(CO) != os.path.realpath(fd): fremd.append(CO)

    if dran("video") and not a.ohne_video:
        VK = os.path.join(D, "video_kand")
        t_c = time.time(); cj = os.path.join(D, "clips.json")      # 17.11.2026: scheiterte die Suche (kein Netz) oder die Clipwahl, las die Kette die clips.json eines FRUEHEREN Laufs - oder stuerzte ohne Bericht ab, wenn es keine gab
        clips = []
        if lauf(B, "video_suchen", [PY, "-I", "tools/video_suchen.py", ZR, "--aus", VK, "--suchen", "12"], log)[0] == 0 and lauf(B, "clips_waehlen", ["python3", "-I", "tools/clips_waehlen.py", os.path.join(VK, "video_kandidaten.json"), "--objekt", ZR, "--aus", cj], log)[0] == 0:
            if frisch(cj, t_c): clips = json.load(open(cj)).get("gewaehlt", [])
            else: notiz(B, "video", False, fehler=f"{cj} wurde von der Clipwahl nicht neu geschrieben - alte Clipliste wird NICHT verwendet")
        else: notiz(B, "video", False, fehler="Videosuche/Clipwahl gescheitert - keine neuen Videobilder in diesem Lauf (Bilder frueherer Laeufe unter video_frames bleiben Fremdquelle)")
        for c in clips:
            if not bild(os.path.join(VF, c["id"])):      # 17.11.2026: 'Ordner existiert' galt als erledigt - ein gescheiterter Download (kaufhaus_gk: 12 leere Clip-Ordner, yt-dlp-Fehler) wurde nie wiederholt
                lauf(B, f"frames_{c['id']}", ["python3", "tools/video_frames.py", "--url", f"https://www.youtube.com/watch?v={c['id']}", "--out", os.path.join(VF, c["id"]),
                                              "--fps", str(c["fps"]), "--max", str(c["max"]), "--min-sharp", "20"], log)
    if os.path.isdir(VF): fremd.append(VF)

    vp = os.path.join(D, "vorpruefung.json")
    vp_ok = os.path.exists(vp)
    if dran("vorpruefen"):
        if fremd:
            t_v = time.time(); vp_ok = lauf(B, "vorpruefen", [PY, "-I", "tools/bilder_vorpruefen.py", ZR] + fremd + ["--aus", vp], log)[0] == 0 and frisch(vp, t_v)
            if not vp_ok: notiz(B, "vorpruefen_ergebnis", False, fehler="Vorpruefung gescheitert oder vorpruefung.json nicht neu geschrieben - Fremdbilder werden in diesem Lauf NICHT gesammelt (17.11.2026: vorher galt still die Liste eines frueheren Laufs)")
        else: notiz(B, "vorpruefen", True, uebersprungen="keine Fremdquellen"); vp_ok = False
    FV = os.path.join(D, "fotos")
    if dran("sammeln"):
        if lauf(B, "sammeln", ["python3", "-I", "tools/fotos_sammeln.py", FV, "--eigen", fd] + (["--geprueft", vp] if vp_ok else []), log)[0] != 0 or not bild(FV):
            return abschluss(4, f"Fotos sammeln gescheitert oder Sammelordner {FV} leer - die folgenden Stufen wuerden mit dem Ordner eines frueheren Laufs rechnen")

    if os.path.isdir(FV) and len(os.listdir(FV)) > 0:                    # 16.11.2026 (Kettenlauf schwab_auto: 0 Fotos auf allen Fassaden, IndexError in fassaden_kette): die Kameras K-<name> heissen nach den GESAMMELTEN Fotos,
        ln = os.path.join(ROOT, "daten", a.ziel, "fotos"); oj = json.load(open(ZJ))      # objekt.json zeigte aber noch auf den Fotoordner der Quelle. Verknuepfung daten/<ziel>/fotos -> Sammelordner, fotos_dir darauf.
        if os.path.realpath(os.path.join(ROOT, oj.get("fotos_dir", ""))) != os.path.realpath(FV):
            os.makedirs(os.path.dirname(ln), exist_ok=True)
            if os.path.isdir(ln) and not os.path.islink(ln) and not os.listdir(ln): os.rmdir(ln)      # leerer Ordner aus Stufe anlegen
            if not os.path.lexists(ln): os.symlink(FV, ln)
            if os.path.realpath(ln) == os.path.realpath(FV):
                oj.setdefault("fotos_dir_quelle", oj.get("fotos_dir")); oj["fotos_dir"] = os.path.relpath(ln, ROOT); __import__("json_sicher").schreiben(ZJ, oj); notiz(B, "fotos_dir", True, hinweis=f"fotos_dir -> {oj['fotos_dir']} (Sammelordner); vorher {oj['fotos_dir_quelle']}")
            else: notiz(B, "fotos_dir", False, fehler=f"{ln} existiert und zeigt nicht auf {FV}")

    P = os.path.join(D, "pipe")
    W = os.path.join(Z, "sfm", f"punkte_modell_{a.ziel}.npy"); AU = os.path.join(Z, "messprotokoll", f"SFM-AUSRICHTUNG-{a.ziel}.json")
    if dran("sfm"):
        # 17.11.2026: (1) scheiterte die SfM, rechneten Tore und alle Folgestufen mit Wolke/Ausrichtung eines FRUEHEREN Laufs weiter. (2) pipeline_objekt.py endet auch dann mit rc 0, wenn sein
        # LoD2-Abgleich abstuerzt (Zeile 'abgleich ... FEHLER' steht nur in pipe/pipeline.log) - dann sind Wolke und Ausrichtung alt. Beides: Abbruch statt stiller Weiterarbeit. 'lage' gilt bis zum naechsten Tor-Lauf als ungeprueft.
        # 19.11.2026: Fotosatz geaendert (neue Netzfotos/Videobilder) -> SfM NEU. Vorher galt 'sfm/sparse/0 existiert' als erledigt: neu geholte Bilder kamen nie ins Modell.
        import hashlib, sqlite3
        fsj = os.path.join(P, "fotosatz.json"); namen_ = sorted(os.listdir(FV)) if os.path.isdir(FV) else []; sha_ = hashlib.sha1("\n".join(namen_).encode()).hexdigest(); neu_sfm = []
        if os.path.isdir(os.path.join(P, "sfm", "sparse", "0")):
            alt_ = json.load(open(fsj)) if os.path.isfile(fsj) else None
            if alt_ is None:                                                    # Lauf vor dem 19.11.: Bildnamen aus der SfM-Datenbank
                try:
                    c_ = sqlite3.connect("file:" + os.path.join(P, "sfm", "db.db") + "?mode=ro", uri=True); nd_ = sorted(r_[0] for r_ in c_.execute("SELECT name FROM images")); c_.close()
                    alt_ = dict(n=len(nd_), sha=hashlib.sha1("\n".join(nd_).encode()).hexdigest())
                except Exception as e_: print("HINWEIS Fotosatz des alten SfM-Laufs nicht lesbar (wird wiederverwendet):", e_, flush=True)
            if alt_ and alt_.get("sha") != sha_:
                neu_sfm = ["--neu", "sfm"]; notiz(B, "sfm_neu", True, hinweis=f"Fotosatz geaendert ({alt_.get('n')} -> {len(namen_)} Bilder): SfM und dichte Wolke werden neu gerechnet, alter Stand beiseite (pipe/*.alt_<zeit>, nicht geloescht)")
        t_s = time.time(); _pipe = [PY, "-u", "-I", "tools/pipeline_objekt.py", a.ziel, FV, P, "--stufe", a.dicht_stufe] + (["--mapper", a.mapper] if a.mapper else []); _to = float(os.environ.get("RCPARK_STUFE_MAX_S", "43200"))   # 20.11.2026: SfM mind. 6 h - das 3-h-Standardlimit brach den globalen Mapper bei 2107 Bildern ab (rc 124)
        if os.environ.get("RCPARK_LAGE_FRUEH", "1") != "0":                   # 22.11.2026 VORSTUFE 'Lage frueh' (tools/lage_frueh.py): GPS-Tor + Lageproben auf dem duennen Netz VOR der dichten Wolke
            rc_s, _abbr = __import__("lage_frueh").sfm_mit_vorstufe(B, lauf, notiz, _pipe, neu_sfm, ZR, P, FV, a.ziel, log, _to, py=PY)
            if _abbr: json.dump(dict(n=len(namen_), sha=sha_, zeit=time.strftime("%Y-%m-%d %H:%M")), open(fsj, "w")); return abschluss(3, _abbr)   # SfM steht fuer diesen Fotosatz
        else: rc_s = lauf(B, "sfm", _pipe + neu_sfm, log, platz=[P], timeout=_to)[0]
        if rc_s == 0: json.dump(dict(n=len(namen_), sha=sha_, zeit=time.strftime("%Y-%m-%d %H:%M")), open(fsj, "w"))
        B["lage"] = dict(bestanden=None, hinweis="neue SfM - Lage-Tore noch nicht gelaufen (Stufe 'tore')")
        stj = os.path.join(P, "sfm", "sift_tor.json")                           # 24.11.2026: Pflicht-Tor der Merkmalssuche (tools/sift_einstellung.py) - fehlende Bilder ROT, nie still
        if os.path.isfile(stj) and os.path.getmtime(stj) >= t_s:
            try: st_ = json.load(open(stj))
            except Exception as e_: st_ = dict(rot=True, fehlend=["?"], optionen=f"sift_tor.json unlesbar: {e_}")
            notiz(B, "sift_tor", not st_.get("rot"), bilder=st_.get("bilder"), fehlend=len(st_.get("fehlend") or []), beispiele=(st_.get("fehlend") or [])[:5],
                  nachgeholt_cpu=len(st_.get("nachgeholt_cpu") or []), log_failed=st_.get("log_failed"), optionen=st_.get("optionen"))
        mwj = os.path.join(P, "sfm", "mapper_wahl.json")                         # 19.11.2026 (Nutzer): trug der Konsens-Mapper nicht, steht der DATENMANGEL als eigene rote Zeile im Bericht (nie still die langsamere/schlechtere Methode)
        try:
            mw = json.load(open(mwj)) if os.path.isfile(mwj) and os.path.getmtime(mwj) >= t_s else {}
            if mw.get("datenmangel"): print("ACHTUNG DATENMANGEL (Mapper): " + "; ".join(mw["datenmangel"].get("ursachen", [])) + " | ABHILFE: " + mw["datenmangel"].get("abhilfe", ""), flush=True); notiz(B, "datenmangel", False, mapper=mw.get("gewaehlt"), **mw["datenmangel"])
            elif mw: notiz(B, "mapper", True, gewaehlt=mw.get("gewaehlt"), sekunden=mw.get("konsens_sek") or mw.get("global_sek"))
            # 21.11.2026: Vorstufe 'seiten' der SfM (tools/sfm_seiten_vorstufe.py) - Bildteile ohne echte Verbindung und fehlende Seiten stehen als eigene Zeile im Bericht (nie still eine Seite weglassen)
            sv_ = mw.get("seiten") or {}; se_ = sv_.get("erkennung") or {}
            if se_: notiz(B, "seiten_vorstufe", not se_.get("getrennt") and not se_.get("meldungen"), bildteile=se_.get("teile"), fremde_bilder=se_.get("fremd"), verwechselt=se_.get("verwechselt_pruefer"), masken=sv_.get("masken_weg"),
                          mapper_db=os.path.basename(se_.get("db") or ""), modelle=mw.get("modelle"), meldungen=se_.get("meldungen"),
                          hinweis=("Seiten getrennt: je Seite ein Modell + Vereinen siehe Zeile 'seiten_modelle' (tools/sfm_seiten_modelle.py)" if se_.get("getrennt") else se_.get("hinweis") or ""))
            # 21.11.2026: Seitenmodelle (tools/sfm_seiten_modelle.py) - sparse/0 ist das VEREINTE Modell oder, wenn das Vereinen abgelehnt wurde, Teil A allein. Rot, sobald ein Teil
            # nicht vereint ist oder der Weg nicht lief; die Meldungen (welcher Teil, Pruefwerte aus vereinen.json) stehen woertlich im Bericht. Das Seiten-Blick-Tor (Stufe 'tore')
            # prueft danach sparse/0 = das vereinte Modell.
            sm_ = mw.get("seiten_modelle")
            if sm_: notiz(B, "seiten_modelle", bool(sm_.get("gerechnet")) and sm_.get("art") == "vereint" and not sm_.get("nicht_vereint"), art=sm_.get("art"), teil_a=sm_.get("teil_a"), vereint=sm_.get("vereint"),
                          nicht_vereint=sm_.get("nicht_vereint"), meldungen=sm_.get("meldungen"), grund=sm_.get("grund"), bericht=sm_.get("bericht"))
            elif se_.get("getrennt"): notiz(B, "seiten_modelle", False, fehler="Seiten getrennt, aber Seitenmodelle nicht gerechnet (RCPARK_SEITEN_MODELLE=0 oder erzwungener Mapper) - sparse/0 enthaelt nur einen Teil")
            elif sv_.get("abgeschaltet"): notiz(B, "seiten_vorstufe", False, fehler="Vorstufe 'seiten' abgeschaltet (RCPARK_SEITEN=0) - keine Masken, keine Seitenerkennung, Seiten-Blick-Tor ohne Urteil")
        except Exception as e_: print("HINWEIS mapper_wahl.json nicht lesbar:", e_, flush=True)
        if rc_s != 0: return abschluss(4, f"SfM gescheitert (rc {rc_s}) - Wolke/Ausrichtung eines frueheren Laufs werden NICHT weiterverwendet")
        alt = [x_ for x_ in (W, AU) if not frisch(x_, t_s)]
        if alt: return abschluss(4, "SfM endete mit rc 0, schrieb aber NICHT neu: " + ", ".join(os.path.relpath(x_, ROOT) for x_ in alt) + f" (LoD2-Abgleich gescheitert? {P}/pipeline.log) - alte Wolke/Ausrichtung werden nicht weiterverwendet")

    if dran("sfm") or dran("tore"): foto_auftrag_skizze(B, "frueh", ZR, Z, P, W, AU, FV, log)      # 22.11.2026: Fotoluecken sofort als Bild (vor den Toren - auch ein Abbruch dort hat dann den Auftrag)
    _sb = [None]                                                           # Ergebnis des Seiten-Blick-Tors (haengt nur am SfM-Modell, nicht an der Ausrichtung -> einmal je Lauf)
    def tore(tag):
        sp = os.path.join(P, "sfm", "sparse", "0"); erg = {}
        if not os.path.isdir(sp): notiz(B, f"tor_kamera{tag}", False, fehler=f"kein SfM-Netz {sp} - Kameraabdeckung und Insel-Tor NICHT geprueft (17.11.2026: wurden still uebersprungen)")
        if not os.path.exists(AU): notiz(B, f"tor_gps{tag}", False, fehler=f"keine Ausrichtung {AU} - GPS-Tor und Kamera-Gelaende-Tor NICHT geprueft")
        if os.path.isdir(sp): erg["kamera"] = lauf(B, f"tor_kamera{tag}", [PY, "-I", "tools/kamera_abdeckung.py", sp], log, ok=(0, 2))[0]
        erg["gps"] = lauf(B, f"tor_gps{tag}", [PY, "-I", "tools/lage_gps_pruefen.py", ZR, os.path.relpath(AU, ROOT), "--fotos", FV], log)[0] if os.path.exists(AU) else None
        # 22.11.2026 LAGEPROBEN der Ausrichtung (tools/lage_proben.py, in SFM-AUSRICHTUNG transformation.lage_proben): 'keine'/'mehrdeutig' = keine Loesung besteht alle
        # urteilsfaehigen unabhaengigen Proben (Oberkante/DOM1, Kamerahoehe, Wandfit mit Nachbarn) -> Lage nicht belegt, nicht modellieren (rc 3); 'belegt' = 0; sonst kein Urteil.
        try:
            import lage_proben as _LPR                                      # 22.11.2026: Regel als Funktion (lage_proben.tor_rc) - dieselbe im Lage-Pruefstand
            erg["lage_proben"], _lpt = _LPR.tor_rc(json.load(open(AU)).get("transformation") if os.path.exists(AU) else None)
            if _lpt: notiz(B, f"tor_lage_proben{tag}", erg["lage_proben"] != 3, hinweis=_lpt)
        except Exception as e_: erg["lage_proben"] = None; print("Lageproben nicht lesbar:", e_, flush=True)
        if os.path.exists(AU): erg["kamera_gelaende"] = lauf(B, f"tor_kamera_gelaende{tag}", ["python3", "-I", "tools/kamera_gelaende.py", ZR, os.path.relpath(AU, ROOT), "--fusion", os.path.join(P, "dicht", "stereo", "fusion.cfg")], log, ok=(0, 3))[0]   # Hinweis-Tor (15.11.): Bildgruppen unter Gelaende = Geisterwaende; 24.11.: Urteil ueber die Bilder der FUSION (sonst dauernd rot nach dem Neufusionieren)
        if os.path.isdir(sp):                                              # 20.11.2026 (Martinstor FlexGlue-Nacht): Hinweis-Tore Seitenverkleben - Modell aus punktlos getrennten Stuecken? Kameras gegen Foto-GPS auf der falschen Turmseite?
            erg["zerfall"] = lauf(B, f"tor_zerfall{tag}", [PYC, "-I", "tools/modell_zerlegen.py", sp, "--min-bilder", "10"], log, ok=(0, 3))[0]
            if erg["zerfall"] == 3 and os.path.isfile(os.path.join(sp, "vereint.json")):   # 21.11.2026: vereinte Seitenmodelle haben ABSICHTLICH keine gemeinsamen Punkte - ihre Lage zueinander kommt aus seiten_vereinen und wird vom Seiten-Blick-Tor geprueft
                notiz(B, f"tor_zerfall_hinweis{tag}", True, hinweis="sparse/0 ist aus Seitenmodellen vereint (sparse/0/vereint.json, tools/sfm_seiten_modelle.py): mehrere Stuecke ohne gemeinsame Punkte sind hier erwartet, kein Zerfall des Mappers")
            erg["gps_seiten"] = lauf(B, f"tor_gps_seiten{tag}", [PYC, "-I", "tools/gps_seiten_pruefen.py", sp, "--bilder", FV], log, ok=(0, 2, 3))[0]
            if tag == "":
                # 21.11.2026 HARTES Tor gegen Seitenverklebung (Martinstor: 51 Sued-Bilder auf der Nordwand, tor_zerfall meldete 'ein Stueck', GPS-Tor ohne GPS-Fotos): Bildgruppen, die
                # die Seitenerkennung als 'verwechselt' kennt, duerfen im Modell nicht in dieselbe Richtung blicken. rc 3 = verklebt -> Modell nicht weiterverwenden (Abbruch unten).
                sj_ = os.path.join(P, "sfm", "seiten.json")
                if os.path.isfile(sj_): _sb[0] = lauf(B, "tor_seiten_blick", [PYC, "-I", "tools/seiten_blick_tor.py", sp, sj_, "--aus", os.path.join(P, "sfm", "seiten_blick.json")], log)[0]
                else: notiz(B, "tor_seiten_blick", False, fehler=f"keine {sj_} - Seiten-Blick-Tor NICHT geprueft (SfM vor dem 21.11.2026 gerechnet oder Vorstufe 'seiten' abgeschaltet, RCPARK_SEITEN=0)")
                verbund_hinweise(B, sp, P, FV, log)
                # Sperrliste fuers Messen: Kameras, deren Brennweite das Modell nicht festlegt (wandern zwischen zwei Mapper-Laeufen zu 67-100 %), vereinigt mit der Liste der
                # unstabilen Kameras des Konsens-Mappers -> sfm/sperrliste_messen.txt (die dichte Wolke nimmt sie ueber tools/dicht_bildwahl.py --ohne, siehe pipeline_objekt.py)
                uns_ = os.path.join(P, "sfm", "konsens_arbeit", "unstabil.txt"); mwj_ = os.path.join(P, "sfm", "mapper_wahl.json")
                try: kons_ = os.path.isfile(uns_) and json.load(open(mwj_)).get("gewaehlt") == "konsens"
                except Exception: kons_ = False
                lauf(B, "brennweite_schaerfe", [PYC, "-I", "tools/brennweite_schaerfe.py", sp, "--aus", os.path.join(P, "sfm", "brennweite_schaerfe.json"), "--liste", os.path.join(P, "sfm", "unbestimmt.txt"),
                                                "--sperrliste", os.path.join(P, "sfm", "sperrliste_messen.txt")] + (["--vereinen", uns_] if kons_ else []), log)
                # 02.12.2026 HINWEIS-TOR KAMERAS JE GERAET (tools/kameras_gemeinsam.py --pruefen): je Geraet+Format Kameras gegen Brennweitenstufen; rc 3 = GELB
                # 'Einzelkameras statt gemeinsamer Kamera' (Schwabentor sparse_dicht: 320 Kameras bei 3 Stufen) -> sfm/kameras_je_geraet.json, kein Abbruch.
                lauf(B, "tor_kameras_je_geraet", [PYC, "-I", "tools/kameras_gemeinsam.py", sp, "--bilder", FV, "--pruefen", "--json", os.path.join(P, "sfm", "kameras_je_geraet.json")], log, ok=(0, 3))
            erg["seiten_blick"] = _sb[0]
        if os.path.isdir(sp): erg["insel"] = lauf(B, f"tor_insel{tag}", [PYC, "-I", "tools/kette_insel_pruefen.py", ZR, sp], log, ok=(0, 3))[0]   # 15.11. (Schwabentor): Bildketten ohne Fremdstuetze (Videoclip) = Faecher/Geisterwolke; schreibt audit/kette_insel.json
        erg["grundriss"] = lauf(B, f"tor_grundriss{tag}", [PY, "-I", "tools/wolke_grundriss_pruefen.py", ZR, "--wolke", W], log)[0] if os.path.exists(W) else None
        # 26.11.2026 DICHTE-DIAGNOSE (Schwabentor: duenne Wolke hinter dem Tor war Teilfusion-Verlust, nicht fehlende Fotos): je 5-m-Zelle Sparse/Kameras/Dichtpunkte -> FOTO/BASIS/RECHEN/OK; rc 3 = >= 5 RECHEN-Zellen (Hinweis-Tor, kein Abbruch).
        if os.path.isdir(sp) and os.path.exists(W): erg["dichte_diagnose"] = lauf(B, f"tor_dichte_diagnose{tag}", [PYC, "-I", "tools/dichte_diagnose.py", ZR, sp, W], log, ok=(0, 3))[0]
        # 22.11.2026 LOT-TOR Wandneigung (Kettenlauf 1122n: Modell 3,2 Grad gekippt, alle Lage-Tore gruen -> Tiefensweep 'nicht belastbar', Bilderker fehlt): gemeinsame
        # Kippung der Waende des Zielgebaeudes in der dichten Wolke, rc 3 = kippt > 2 cm/m -> Lage nicht bestanden (lage_proben.lage_bestanden, RCPARK_LOT_TOR=hinweis = nur melden).
        if os.path.exists(W):
            _rl = lauf(B, f"tor_lot{tag}", [PY, "-I", "tools/lot_wandneigung.py", ZR, "--wolke", W, "--ausrichtung", AU], log, ok=(0, 4))[0]
            erg["lot"] = __import__("lage_proben").lot_rc(_rl)
            # 25.11.2026 MASSSTAB-TOR HOEHE (tools/massstab_hoehe_tor.py): Massstab der Ausrichtung gegen Traufe (LoD2-Wandoberkante) UND Dach (DOM1) an der WOLKE,
            # GPS als waagerechte Gegenprobe; rc 3 = Traufe und Dach weichen gleichsinnig ab (Zahl + belegter Massstab in der Ergebniszeile), 4 = kein Urteil. Kein Abbruch.
            if os.environ.get("RCPARK_MASSSTAB_HOEHE", "1") != "0":
                erg["massstab_hoehe"] = lauf(B, f"tor_massstab_hoehe{tag}", [PY, "-I", "tools/massstab_hoehe_tor.py", ZR, "--wolke", W] + (["--ausrichtung", AU] if os.path.exists(AU) else []), log, ok=(0, 4))[0]
        # 22.11.2026 (Nulllauf schwabentor-1122f: Westwand ~3 m dick aus zwei per GPS vereinten Seitenteilen): je LoD2-Kante Wanddicke + Lageversatz der Seitenteile ->
        # audit/wand_dicke.json. NUR MESSUNG (kein Abbruch, Grenzen noch ANNAHME); abschalten: RCPARK_WANDDICKE=0.
        smj_ = os.path.join(P, "sfm", "seiten_modelle.json")
        if os.environ.get("RCPARK_WANDDICKE", "1") != "0" and os.path.isfile(smj_) and os.path.exists(AU):
            erg["wand_dicke"] = lauf(B, f"tor_wanddicke{tag}", [PYC, "-I", "tools/wand_dicke_tor.py", ZR, "--seiten", smj_, "--ausrichtung", AU, "--aus", os.path.join(Z, "audit", "wand_dicke.json")], log, ok=(0, 2, 3))[0]
        # 22.11.2026 REGEL "Teil nur bei belegter Lage" (tools/seiten_lage_beleg.py): weggelassene Seitenteile = FOTOLUECKE, sichtbar im Kettenergebnis (rot, kein Abbruch -
        # die Kette baut mit dem Hauptteil weiter, die Wand bleibt 'ungesehen' und geht in Fotoauftrag/seiten_luecken).
        if tag == "" and os.path.isfile(smj_):
            try: _fl = json.load(open(smj_)).get("fotoluecken") or []
            except Exception as e_: _fl = []; print("seiten_modelle.json nicht lesbar:", e_, flush=True)
            for f_ in _fl: notiz(B, f"seiten_fotoluecke_teil{f_.get('teil')}", False, fehler=f_.get("text"), grund=str(f_.get("grund"))[:400], fotos_noetig=f_.get("fotos_noetig"), azimut_grad=f_.get("azimut_grad"))
        if os.path.isdir(sp) and os.path.exists(AU):                       # 19.11.2026 (Martinstor, schiefe uebergrosse Haeuserzeile aus einem Fernclip): setzt eine Bildgruppe Punkte hoch ueber die LoD2-Hoehe? -> audit/wolke_gruppen.json
            erg["gruppen"] = lauf(B, f"tor_gruppen{tag}", [PYC, "-I", "tools/wolke_gruppen_pruefen.py", ZR, os.path.relpath(AU, ROOT), sp, "--schreiben"], log, ok=(0, 3))[0]
        return erg

    if dran("tore"):
        erg = tore("")
        if erg.get("seiten_blick") not in (0, None):                      # 21.11.2026: hartes Tor - eine andere Ausrichtung heilt ein verklebtes SfM-Modell nicht, deshalb kein Loesungs-Kreislauf
            B["lage"] = dict(tore=erg, bestanden=False, fehler="seiten_verklebt" if erg["seiten_blick"] == 3 else "tor_abgestuerzt"); __import__("json_sicher").schreiben(bp, B)
            if erg["seiten_blick"] == 3: return abschluss(3, "SEITEN-BLICK-TOR durchgefallen: aehnliche Seiten liegen im SfM-Modell aufeinander (pipe/sfm/seiten_blick.json) - Modell NICHT weiterverwenden, nicht modellieren. Abhilfe: Seiten getrennt rechnen und vereinen (tools/seiten_erkennen.py, tools/seiten_vereinen.py)")
            return abschluss(4, f"Seiten-Blick-Tor abgestuerzt (rc {erg['seiten_blick']}, Log ansehen) - KEIN Urteil ueber Seitenverklebung")
        bestanden = __import__("lage_proben").lage_bestanden           # 22.11.2026: eine Funktion fuer Kette und Lage-Pruefstand (Regel unveraendert)
        try:                                                             # 15.11.: Hoehen-Tor (DOM1-Laser gegen Modelldach) bei jedem neuen Objekt mit LoD2 in bauen_abnehmen einschalten
            _o = json.load(open(os.path.join(ROOT, ZR)))
            if _o.get("lod2", {}).get("id") and "hoehen_tor" not in _o: _o["hoehen_tor"] = True; __import__("json_sicher").schreiben(os.path.join(ROOT, ZR), _o)
        except Exception as e_: print("hoehen_tor nicht gesetzt:", e_, flush=True)
        def _gruppen_aus():                                                # Liste des Wolken-Gruppen-Tors nicht leer (leer = Ausrichtung selbst verdaechtig, dann nichts ausschliessen)
            try: return bool(json.load(open(os.path.join(Z, "audit", "wolke_gruppen.json"))).get("ausschliessen"))
            except Exception: return False
        _FVB = __import__("fusion_vorab")                                 # 24.11.2026: Ausloese-Regel als Funktion (dieselbe sagt in der Vorstufe die Neufusion voraus -> nur EINE Fusion je Lauf)
        if _FVB.noetig(erg, bestanden, _gruppen_aus):   # 15.11.: Geisterwand aus Kameras unter Gelaende -> ohne sie neu fusionieren (Minuten), Tore wiederholen; 19.11.: auch wenn das Gruppen-Tor Bilder nennt (unabhaengig vom GPS-Tor, das am Martinstor blind ist)
            rc_f, _ = lauf(B, "neu_fusionieren", [PYC, "-I", "tools/wolke_neu_fusionieren.py", ZR, P, "--stufe", a.dicht_stufe], log, ok=(0, 2), platz=[P])
            if rc_f == 0: erg = tore("_ohne_tiefe_kameras")
            if rc_f in (0, 2) and not bestanden(erg) and erg.get("grundriss") == 3:        # Haufen aus EINER Bildquelle (Geisterwand, Kameras nicht unter Gelaende) -> diese Bilder auch weg
                rc_h, _ = lauf(B, "neu_fusionieren_haufen", [PYC, "-I", "tools/wolke_neu_fusionieren.py", ZR, P, "--stufe", a.dicht_stufe, "--haufen"], log, ok=(0, 2))
                if rc_h == 0: erg = tore("_ohne_haufenquelle")
        elif _FVB.offen(P):                                                # 24.11.2026 RUECKFALL Vorab-Ausschluss: erste Fusion war gekuerzt, die Regel feuert nach der dichten Wolke aber NICHT -> Fusion mit der fusion.cfg von vorher
            rc_z, _ = lauf(B, "vorab_zurueck", [PYC, "-I", "tools/wolke_neu_fusionieren.py", ZR, P, "--stufe", a.dicht_stufe, "--vorab-zurueck"], log, ok=(0, 2), platz=[P])
            notiz(B, "fusion_vorab_rueckfall", rc_z in (0, 2), hinweis="Vorab-Ausschluss vor der ersten Fusion war nicht noetig (Tore nach der dichten Wolke loesen keine Neufusion aus) - zweite Fusion mit allen Bildern wie vor dem 24.11. (tools/fusion_vorab.py)")
            if rc_z == 0: erg = tore("_vorab_zurueck")
        kaputt = lambda e: e.get("gps") in (1, 4) or e.get("grundriss") in (1, 4)          # rc 1/4 = Werkzeug abgestuerzt/nicht geprueft (15.11.: CUDA out of memory) - kein Lage-Urteil
        if kaputt(erg): B["lage"] = dict(tore=erg, bestanden=False, fehler="tor_abgestuerzt"); return abschluss(4, f"Tor-Werkzeug abgestuerzt/nicht geprueft {erg} (Log ansehen, z. B. GPU-Speicher) - KEIN Lage-Urteil")
        k = 0
        while not bestanden(erg) and k < a.max_loesung:
            k += 1
            rc, out = lauf(B, f"korrektur_loesung{k}", [PY, "-u", "-I", "tools/sfm_lod2_ausrichten.py", ZR, "--kameras", os.path.join(P, "kameras.json"), "--dicht",
                                                        os.path.join(P, "dicht", "fused.ply"), "--name", a.ziel, "--radius", "30", "--schreiben", "--fotos", FV, "--loesung", str(k)], log, ok=(0, 5))
            if rc == 5: break
            if rc != 0: B["lage"] = dict(loesung=k, tore=erg, bestanden=False, fehler="ausrichtung_abgestuerzt"); return abschluss(4, f"Ausrichtung Loesung {k} abgestuerzt (rc {rc}) - KEIN Lage-Urteil")      # 17.11.2026: 'lage' blieb hier auf dem Stand des vorigen Laufs (evtl. 'bestanden')
            erg = tore(f"_l{k}")
            if kaputt(erg): B["lage"] = dict(loesung=k, tore=erg, bestanden=False, fehler="tor_abgestuerzt"); return abschluss(4, f"Tor-Werkzeug abgestuerzt {erg} - KEIN Lage-Urteil")
        B["lage"] = dict(loesung=k, tore=erg, bestanden=bestanden(erg)); __import__("json_sicher").schreiben(bp, B)
        print(f"    LAGE: Loesung {k}, Tore {erg} -> {'BESTANDEN' if bestanden(erg) else 'NICHT bestanden'}", flush=True)
        if not bestanden(erg) and k > 0:                                     # 17.11.2026 (Stabilitaetsrunde): nach gescheitertem Kreislauf lag die LETZTE Loesung auf der Platte (Martinstor: Loesung 3 von 10, Guete 0,9 %) - Loesung 0 zurueckschreiben
            lauf(B, "loesung0_zurueck", [PY, "-u", "-I", "tools/sfm_lod2_ausrichten.py", ZR, "--kameras", os.path.join(P, "kameras.json"), "--dicht", os.path.join(P, "dicht", "fused.ply"), "--name", a.ziel, "--radius", "30", "--schreiben", "--fotos", FV, "--loesung", "0"], log, ok=(0, 5))
            # 18.11.2026 (Kaufhaus gk2g --ab tore): die ersten Tore prueften die ALTE Ausrichtung der Stufe sfm; der Kreislauf rechnete mit neuem Code eine gute Loesung 0
            # (Guete 48 %, GPS-Veto bestanden), fand keine zweite (rc 5) - und die zurueckgeschriebene Loesung 0 wurde nie geprueft -> Abbruch. Jetzt: Tore auf der neuen Loesung 0.
            erg0 = tore("_l0neu")
            if kaputt(erg0): B["lage"] = dict(loesung=0, tore=erg0, bestanden=False, fehler="tor_abgestuerzt"); return abschluss(4, f"Tor-Werkzeug abgestuerzt {erg0} - KEIN Lage-Urteil")
            print(f"    LAGE: Loesung 0 neu gerechnet, Tore {erg0} -> {'BESTANDEN' if bestanden(erg0) else 'NICHT bestanden'}", flush=True)
            if bestanden(erg0): erg = erg0; B["lage"] = dict(loesung=0, tore=erg, bestanden=True, hinweis="Loesung 0 nach dem Kreislauf neu gerechnet und geprueft"); __import__("json_sicher").schreiben(bp, B)
        tor_urteil_notizen(B, erg, vereint=os.path.isfile(os.path.join(P, "sfm", "sparse", "0", "vereint.json")))     # 25.11.2026: stille Urteile des END-Stands sichtbar (rot / OHNE URTEIL), Lage-Entscheidung unveraendert
        if not bestanden(erg):
            return abschluss(3, "keine Lage besteht alle Tore - nicht modellieren (Bericht, audit/lage_gps.json, audit/wolke_grundriss.png)")

    if "bestanden" in (B.get("lage") or {}) and not B["lage"]["bestanden"] and "--trotz-lage" not in sys.argv:      # 17.11.2026: am Martinstor waren ALLE Lage-Tore rot (GPS widerspricht, Grundriss passt nicht) - die Kette baute trotzdem Fassaden aus dem falsch liegenden Netz (9 % Bilddaten, 0 Fenster)
        gesperrt = [s_ for s_ in ("kanten", "fototor", "fassaden", "fenster", "seiten") if dran(s_)]
        if gesperrt:
            notiz(B, "lage_tor", False, fehler=f"Lage des Fotonetzes ist NICHT belegt ({B['lage'].get('hinweis') or B['lage'].get('fehler') or ''} Tore {B['lage'].get('tore')}) - Stufen {', '.join(gesperrt)} uebersprungen. Erst Ausrichtung klaeren (mehr Fotos rundum, GPS, Stufe 'tore'); erzwingen: --trotz-lage")
            _dran0 = dran; dran = lambda s_: _dran0(s_) and s_ not in gesperrt
    # 27.11.2026 WOLKEN VEREINEN (Nutzer: "Ich dachte, das machst du automatisch. Wie machst du das in Zukunft? Immer vereinen."; Schwabentor: Handy-Wolke hatte Nord 4x weniger
    # Punkte als die alte, die Nachtkette rechnete nur auf ihr). Nach bestandenen Toren: frische Wolke W als Bezug + alle Wolken aus modelle/<ziel>/wolken.json (fehlt es: das der Quelle)
    # -> tools/wolke_vereinigen.py (Lagetore je Quelle und Block, Voxel-Gewinner; rc 3 = eine Zone vereint < beste Quelle). Nur bei rc 0 rechnen die Folgestufen mit der vereinten Wolke.
    if dran("tore") and os.path.exists(W) and os.environ.get("RCPARK_WOLKEN_VEREINEN", "1") != "0" and (B.get("lage") or {}).get("bestanden", True):
        _WVK = __import__("wolken_vereinen_kette"); n_wv, t_wv = _WVK.vorbereiten(ZJ, QJ if os.path.exists(QJ) else None, W)
        if n_wv < 2: notiz(B, "wolken_vereinen", True, hinweis=f"nur eine Wolke im Register ({t_wv}) - nichts zu vereinen")
        else:
            AWV = os.path.join(D, "wolken_vereint"); rc_wv, _ = lauf(B, "wolken_vereinen", _WVK.befehl(PYC, ZR, AWV), log, ok=(0, 3), platz=[D])
            ok_wv, txt_wv, W_wv = _WVK.ergebnis(AWV, rc_wv); notiz(B, "wolken_vereinen_ergebnis", ok_wv, hinweis=t_wv + " | " + txt_wv)
            if W_wv: W = W_wv; print(f"    WOLKE fuer die Folgestufen: {W}", flush=True)
    if dran("dach"):
        lauf(B, "dach", [PY, "-I", "tools/dach_vermessen.py", ZR] + (["--wolke", W] if os.path.exists(W) else []), log)
    gf_ = __import__("kette_preflight").generator_fehlt(ROOT, a.ziel) if dran("bauen") else ""      # 25.11.2026 (Kette 1122ze aus einem Arbeitsbaum: Generator fehlte, alle 5 Bauten rc 2, 4,5 h am ALTEN STL gemessen): ohne Generator sofort abbrechen
    if gf_:                                                                                         # (zweite Stelle nach dem PREFLIGHT: 'anlegen' kann objekt.json/Generator erst in diesem Lauf anlegen)
        print(gf_, flush=True); abschluss(3, "GENERATOR_FEHLT")
        raise SystemExit(3)
    if dran("bauen"):
        t_b = time.time(); lauf(B, "bauen", ["bash", "tools/bauen_abnehmen.sh", a.ziel], log, ok=(0, 1)); stl_b = os.path.join(ROOT, json.load(open(ZJ)).get("stl") or os.path.join("modelle", "stl", f"{a.ziel}_1-87.stl"))
        if not frisch(stl_b, t_b): notiz(B, "bauen_stl", False, fehler=f"{os.path.relpath(stl_b, ROOT)} wurde vom Bau NICHT neu geschrieben - Kanten, Foto-Tor, Fassadenbilder und 3D-Seite dieses Laufs zeigen das Modell eines frueheren Baus")      # 17.11.2026: nach gescheitertem Bau lasen alle Folgestufen das alte STL als frisch
    KD = os.path.join(D, "kanten"); t_k = None                          # t_k: Start der Kantenstufe in DIESEM Lauf (None = nicht gelaufen -> Kantendateien nur auf Existenz)
    AU_K, FV_K = AU, FV                                                  # 28.11.2026: Kantenstufe mit registrierten Zusatzfotos (kanten_mit_zusatz)
    # 29.11.2026 STUFE 'stoermaske' (Nutzerbefund fenster_f01: Laubfoto F1 0,94 als Bestfoto; Fehlerklasse "Verdeckung durch Dinge, die das Modell nie hat,
    # wird in Messung UND Formstufe nicht ausgeschlossen"): Rohmasken (tools/foto_stoermaske.py --roh, SegFormer/OWLv2, Gebaeude/Statuen nie maskiert) fuer alle
    # Fotos der Kanten-Ausrichtung (inkl. Zusatzfotos) VOR der ersten Fotokanten-Stufe; RCPARK_STOERMASKE_ROH gilt fuer alle Folgestufen dieses Laufs (Kanten-Sweep,
    # Traufzone, Ebenen-Bauplan ueber kanten_tiefe_sweep_flaeche; teil_fotoform/bestand_tor entzerren die Rohmaske mit der K-Kamera). RCPARK_STOERMASKE=aus = alter Weg (A/B).
    SS_ = __import__("stoer_sicht")
    if SS_.modus() == "an": os.environ["RCPARK_STOERMASKE_ROH"] = os.path.join(SS_.CACHE, a.ziel, "roh")
    if dran("kanten"):
        if os.path.exists(AU):
            AU_K, FV_K = kanten_mit_zusatz(B, Z, AU, FV, KD, log, json.load(open(ZJ)))
            if SS_.modus() == "an":
                rc_sm, _ = lauf(B, "stoermaske", [PY, "-W", "ignore", "-I", "tools/foto_stoermaske.py", a.ziel, "--roh", "--ausrichtung", AU_K, "--bilder", FV_K, "--kein_blick"], log, ok=(0, 3))
                if rc_sm != 0: notiz(B, "stoermaske_ergebnis", False, fehler=f"Stoermaske rc {rc_sm}: Fotos OHNE Maske (Zahl im Log 'STOERMASKE roh') - sie stimmen in Kanten-Sweep/Foto-F1 UNMASKIERT mit (Laub/Menschen koennen Kanten belegen)")
            else: notiz(B, "stoermaske", True, hinweis="RCPARK_STOERMASKE=aus - alter Weg ohne Stoermaske (A/B)")
            t_k = time.time()
            if lauf(B, "kanten", [PY, "-u", "-I", "tools/kantenstufe.py", ZR, "--ausrichtung", AU_K, "--bilder", FV_K, "--aus", KD] + (["--wolke", W] if os.path.exists(W) else []), log, ok=(0, 4))[0] == 4:      # 22.11.2026 KREISFALL: Suchraum = modellfreier Messkoerper (Standard der Kantenstufe), Wolke nur Lage-Veto      # 17.11.2026: rc 4 (< 6 Kameras sehen das Modell / < 2000 Kantenpunkte) stand als 'in Ordnung' im Bericht -
                notiz(B, "kanten_ergebnis", False, fehler="Kantenstufe OHNE Ergebnis (rc 4: zu wenige Kameras oder Kantenpunkte, kein Kanten-F1) - Kernmethode nicht erfuellt; Kameras/Stabilkarten pruefen (kanten_bericht.json 'fehler')")      # die Kernmethode (Fotokanten) lief leer
        else: notiz(B, "kanten", False, fehler=f"keine Ausrichtung {AU}")
    if t_k is not None:                                                  # 29.11.2026: Stoermaske der Formstufe sichtbar (fehlende Masken = rote Notiz mit Zahl)
        try: sm_k = json.load(open(os.path.join(KD, "kanten_bericht.json"))).get("stoermaske") or {}
        except Exception: sm_k = {}
        if SS_.modus() == "an" and (not sm_k or sm_k.get("fehlt")): notiz(B, "stoermaske_kanten", False, fehler=f"Kanten-Sweep: {len(sm_k.get('fehlt') or []) if sm_k else 'alle'} Stabilkarten OHNE Stoermaske (maskiert {sm_k.get('maskiert', 0)}) - Laub/Menschen belegen dort Kanten")
    if t_k is not None: kanten_veto_notiz(B, KD, t_k)                   # 25.11.2026: Veto-Ausnahme der Kantenstufe = rote Notiz 'WOLKEN-VETO AUSGEFALLEN'
    if t_k is not None:                                                  # 23.11.2026 AUDIT: kantenstufe endet bei fehlendem Suchraum (rc 4) VOR kam/kam_wahl, bei < 6 Kameras VOR dem Sweep -
        beleg(B, "kanten", [os.path.join(KD, n_) for n_ in ("kam.json", "kam_wahl.json", "sweep.npz")], t_k, altstand_beiseite=True,      # Foto-Tor, Ebenen-Bauplan, Vordach und
              folge="Altstaende beiseite; Foto-Tor, bauplan_ebenen/vordach_profil und kanten_fertig rechnen in diesem Lauf NICHT mit Kameras/Sweep eines frueheren Laufs")   # kanten_fertig lasen sonst den Stand eines frueheren Laufs
        if os.path.exists(os.path.join(KD, "kam_wahl.json")):            # 28.11.2026 NUTZUNGSBILANZ: erreichen registrierte Zusatzfotos (Handy) die Kantenstufe? (Fehler 28.11.: 399 Fotos nur in der dichten Wolke)
            rc_n, _ = lauf(B, "foto_nutzung", [PY, "-I", "tools/foto_nutzung_bilanz.py", ZR, "--ausrichtung", AU_K, "--kanten", KD, "--aus", os.path.join(Z, "audit", "foto_nutzung.json")], log, ok=(0, 3))
            if rc_n == 3: notiz(B, "foto_nutzung_ergebnis", False, fehler="registrierte Zusatzfotos erreichen die Kantenstufe NICHT (tools/foto_nutzung_bilanz.py, audit/foto_nutzung.json) - sie wirken nur in der dichten Wolke; kanten_mit_zusatz/zusatz_ordner pruefen")
    for s_ in ("fototor", "fassaden", "seiten"):                         # 17.11.2026: ohne Ausrichtung fielen diese Stufen STILL aus ("alle in Ordnung" bei 0 Stufen)
        if dran(s_) and not os.path.exists(AU): notiz(B, s_, False, fehler=f"keine Ausrichtung {AU} - Stufe {s_} NICHT gelaufen")
    if dran("fototor") and os.path.exists(AU):
        rc_k = lauf(B, "fototor_kameras", [PYC, "-I", "tools/kameras_aus_buendel.py", ZR, "--ausrichtung", AU, "--fotos", FV] + (["--sparse", os.path.join(P, "sfm", "sparse", "0")] if os.path.exists(os.path.join(P, "sfm", "sparse", "0", "images.bin")) else []), log)[0]
        if rc_k == 0: rahmen_waechter(B, Z)                               # 29.11.2026: Rahmen-Stempel im Bericht, Wechsel gegen den Vorlauf = laute Zeile
        if rc_k == 0: k_zusatz(B, Z, ZR, AU, FV, log, json.load(open(ZJ)))      # 28.11.2026: K-Dateien der Zusatzfotos (Handy), VOR kamera_plausibel / Foto-Tor / Wandbild / F1
        lauf(B, "kamera_plausibel", [PY, "-I", "tools/kamera_plausibel.py", Z, "--beiseite", "--tief=3"], log, ok=(0, 3))      # 16.11.2026: Kameras "am Mond" (Abstand/Zoom nicht trennbar) beiseitelegen, bevor ein Werkzeug sie benutzt
        kw = os.path.join(KD, "kam_wahl.json"); wahl = list(json.load(open(kw))) if os.path.exists(kw) else []
        wahl = [f for f in wahl if os.path.exists(os.path.join(Z, "messprotokoll", "K-" + os.path.splitext(f)[0] + ".json"))][:6]      # erst filtern, dann die besten 6 (vorher [:6] zuerst: waren die ersten 6 beiseitegelegt, blieb das Foto-Tor leer)      # 17.11.2026: beiseitegelegte (unplausible) Kameras standen noch in der Fotowahl der Kantenstufe -> 3 Stufen "keine Kamera" am Martinstor
        if rc_k != 0: notiz(B, "fototor", False, fehler=f"Kameras nicht geschrieben (fototor_kameras rc {rc_k}) - Foto-Tor NICHT gelaufen; K-Dateien eines frueheren Laufs sind fuer diese Ausrichtung nicht belegt"); wahl = []
        elif not wahl: notiz(B, "fototor", False, fehler=f"KEIN Foto geprueft ({kw} fehlt/leer oder alle gewaehlten Kameras beiseitegelegt) - das Foto-Tor ist damit NICHT bestanden (17.11.2026: lief mit 0 Fotos still durch)")
        # 04.12.2026 TOR77: foto_diff je Foto + foto_tor_bezug liefen HIER (nach dem ersten 'bauen') und massen ein ZWISCHEN-STL - danach bauen dachfoto, fassaden,
        # fenster, bauplan, foto_suche ... weiter. Jetzt nur Kameras + Fotowahl hier; gemessen wird das END-STL in fototor_endstand() nach der letzten Abnahme.
        _FOTOTOR_WAHL[:] = wahl
    # --- 17.11.2026 Stufe 'dachfoto' (gehoert zu fototor: braucht die Messkameras): Dachhoehe und Dachumriss aus der Himmelskante der Fotos (tools/dach_aus_fotos.py) ---
    # rc 0 belegt, 3 belegt mit gemeldetem Widerspruch zu DOM1/LoD2 oder zwischen Kameragruppen, 2 nicht belegt (DOM1-Dach bleibt). Belegt -> Block 'foto' in dach.json, neu bauen.
    if dran("fototor") and os.path.exists(AU) and os.path.exists(os.path.join(Z, "dach.json")):
        if lauf(B, "dachfoto", [PY, "-W", "ignore", "-I", "tools/dach_aus_fotos.py", ZR, "--schreiben"], log, ok=(0, 2, 3))[0] in (0, 3): lauf(B, "bauen_mit_fotodach", ["bash", "tools/bauen_abnehmen.sh", a.ziel], log, ok=(0, 1))
    # --- Ende Stufe 'dachfoto' ---
    gp_ = os.path.join(ROOT, "modelle", f"{a.ziel}_gen.py")           # 16.11.2026: schwab_auto hatte einen Generator aus einer alten Vorlage - Reliefs und Fenster wurden gerechnet, aber nie gebaut (Modell blieb bei 244 Dreiecken)
    if (dran("bauen") or dran("fassaden") or dran("fenster")) and os.path.exists(gp_) and not all(w_ in open(gp_).read() for w_ in ("fassaden_kette", "fenster_aus_json")): lauf(B, "generator_erneuern", ["python3", "tools/objekt_anlegen.py", a.ziel, "--generator-erneuern"], log, ok=(0, 3))      # unberuehrter alter Rumpf -> aktuelle Vorlage (alter bleibt als .alt_<zeit>)
    if (dran("fassaden") or dran("fenster")) and os.path.exists(gp_) and not all(w_ in open(gp_).read() for w_ in ("fassaden_kette", "fenster_aus_json")):
        notiz(B, "generator_vorlage", False, fehler=f"{os.path.basename(gp_)} ruft fassaden_kette.anbauen / bauteile.fenster_aus_json nicht auf - Ergebnisse der Stufen fassaden/fenster kommen NICHT ins Modell (Zeilen aus der Vorlage in tools/objekt_anlegen.py uebernehmen)")
    def dach_leer():                                                     # 17.11.2026: dach_vermessen schreibt bei Misserfolg (keine DOM1-Kachel) eine dach.json mit teile: [] - 'Datei existiert' reichte, fassaden_kette stuerzte daran ab
        try: return not json.load(open(os.path.join(Z, "dach.json"))).get("teile")
        except Exception: return True
    if dran("fassaden") and os.path.exists(AU) and dach_leer(): lauf(B, "dach_nachholen", [PY, "-I", "tools/dach_vermessen.py", ZR] + (["--wolke", W] if os.path.exists(W) else []), log)      # 17.11.2026: Einstieg ab 'fassaden' ohne dach.json -> fassaden_kette stuerzte ab (Martinstor)
    t_fk = None                                                          # Start der fassaden_kette in DIESEM Lauf mit rc 0 (sonst None)
    if dran("fassaden") and os.path.exists(AU):                         # 15.11.2026: Fassaden-Kette automatisch (Netz -> Relief je LoD2-Wand -> Putz per Fotofarbe -> Steine in Loechern), danach neu bauen
        dd = os.path.join(P, "dicht"); nz = os.path.join(P, "openmvs", "mesh_modell_ausschnitt.npz")
        t_n = time.time()
        if os.path.exists(os.path.join(dd, "fused.ply")) and lauf(B, "fassaden_netz", [PY, "-I", "tools/netz_aus_dicht.py", ZR, dd], log)[0] == 0 and frisch(nz, t_n):      # frisch: ein Netzausschnitt eines frueheren Laufs gilt nicht
            t_fk = time.time()
            if lauf(B, "fassaden_kette", [PY, "-I", "tools/fassaden_kette.py", ZR, "--netz", nz, "--fotosteine"] + fein_paar(P, FV), log)[0] == 0: bauen(B, "bauen_mit_fassaden", a.ziel, log)
            else: t_fk = None                                            # gescheitert: fassaden_kette.json gilt in diesem Lauf nicht (Stufe mono unten)   # --fein: lokale Feinrechnung der Tiefe je Wand (GPU, ~11 min je Wand)
        else: notiz(B, "fassaden", False, fehler=f"kein dichter Ordner ({dd}/fused.ply) oder Netzstufe ohne neues Ergebnis ({nz})")
    fk_beleg = not dran("fassaden") or beleg(B, "fassaden_kette", [os.path.join(Z, "audit", "fassaden_kette.json")], t_fk or time.time() + 9, folge=("fassaden_kette lief in diesem Lauf nicht mit rc 0 - " if t_fk is None else "") + "Stufe mono NICHT gelaufen (sie las sonst Relief/Wandliste eines frueheren Laufs und schrieb die alte Datei mit neuem Zeitstempel zurueck)") if os.path.exists(os.path.join(Z, "audit", "fassaden_kette.json")) else False   # 23.11.2026 AUDIT
    if dran("fassaden") and fk_beleg and os.environ.get("RCPARK_OHNE_MONO") != "1":      # 17.11.2026 Stufe 'mono' (nach relief_putz/steine der Fassaden-Kette): Feinrelief aus Einzelfotos,
        fkj = os.path.join(Z, "audit", "fassaden_kette.json"); FK = json.load(open(fkj)); stl_m = os.path.join(D, "messkoerper.stl"); mono_w = []; mono_v = {}; mono_u = []
        if lauf(B, "mono_messkoerper", [PY, "-W", "ignore", "-I", "tools/fassade_ortho.py", ZR, "--nur-messkoerper", stl_m], log)[0] != 0 and os.path.exists(stl_m): os.remove(stl_m)      # 22.11.2026 KREISFALL: Fotowahl (Sicht) gegen den modellfreien Messkoerper statt gegen das gebaute Modell      # tools/relief_aus_fotos_mono.py (Depth Anything V2 Small, Apache-2.0), Feld = Wand bis 10 m
        mono_w, mono_v, mono_u = mono_waende(B, FK, Z, ZR, stl_m, log)      # 28.11.2026: Schleife als Funktion (Parallelgruppe 'mono' hinter RCPARK_STUFEN_PARALLEL, Ablauf sonst wortgleich)
        json.dump(FK, open(fkj, "w"), indent=1, ensure_ascii=False)
        ok_m, f_m = __import__("kette_beleg").bearbeitet_urteil(mono_w, mono_v, mono_u)      # 24.11.2026 AUDIT Punkt 9: 0 Waende mit Mono-Relief war "in Ordnung"
        notiz(B, "mono", ok_m, waende=mono_w, **({} if ok_m else dict(fehler=f_m + ("" if os.path.exists(stl_m) else " - kein Messkoerper (mono_messkoerper gescheitert)"))), hinweis="ANSEHEN: relief/<wand>_mono.jpg (Foto | Scan | neu); fassaden_kette.anbauen baut <wand>_mono.npz ein (seit 21.11.2026; OHNE_MONO=1 schaltet ab)")
    if dran("fenster") and os.path.exists(AU):                          # 15.11.2026: Fenster automatisch (Mehrfoto-Ortho -> OWLv2 -> Scheiben gruppieren); Probe Nordgiebel Schwabentor-Nachbarhaus: 6 von 6 sichtbaren Fenstern, 1-4 cm
        fo = os.path.join(D, "fassade"); fa = os.path.join(Z, "audit", "fenster_auto.json"); t_fen = time.time()
        if lauf(B, "fenster_ortho", [PY, "-W", "ignore", "-I", "tools/fassade_ortho.py", ZR, "--messflaeche", "eben", "--aus", fo, "--einzeln", "--min-flaeche", "6"], log)[0] == 0:      # 22.11.2026 KREISFALL: Messorthos auf modellfreier Flaeche (LoD2 flach + Wandversatz aus Fotokanten), nie auf dem STL des vorigen Laufs (Tor 4,3/5,2 m je Lauf); Lauf von null braucht kein STL
            try: nfo = sum(len(f_.get("fotos") or {}) for f_ in json.load(open(os.path.join(fo, "fassaden.json")))["fassaden"])
            except Exception: nfo = 0
            if nfo == 0: notiz(B, "fenster_ortho_inhalt", False, fehler="KEIN Foto auf irgendeiner Fassade - Kameras/fotos_dir pruefen (rc 0 allein beweist nichts; 16.11.2026 lief die Kette so leer durch)")
            env_alt = dict(os.environ); os.environ.update(HF_HOME="/media/oem/scan/hf_cache", HF_HUB_OFFLINE="1")
            if lauf(B, "fenster_parsing", [PY, "-W", "ignore", "-I", "tools/fassade_parsing.py", "--ortho", fo, "--gpu"], log)[0] == 0 and (lauf(B, "fenster_ortho_fein", [PY, "-W", "ignore", "-I", "tools/fassade_ortho.py", ZR, "--messflaeche", "eben", "--aus", fo + "_fein", "--einzeln", "--min-flaeche", "6", "--zelle", "0.01", "--max-mpp", "0.02", "--beste", "3"], log, ok=(0, 1))[0] in (0, 1)) and (lauf(B, "fenster_fein", [PY, "-I", "tools/fassade_fein.py", fo + "_fein"], log, ok=(0, 1))[0] in (0, 1)) and lauf(B, "fenster_bauen_liste", [PY, "-I", "tools/fenster_aus_parsing.py", fo, "--aus", fa, "--fein", fo + "_fein"], log)[0] == 0:   # feines, ausgerichtetes 1-cm-Bild fuer Sprossen/Muster (Nutzer 15.11.: "immer alle Details mitnehmen"); wo kein Foto <= 2 cm/px hat, bleibt das grobe
                # 17.11.2026 (Schwabentor stand als geschlossener Klotz da): Bogenoeffnungen/Tordurchfahrten. Das Parsing fand den Torbogen (8 von 8 Stimmen), aber nur die Klasse 'fenster' ging in den Generator.
                # oeffnungen_bogen.py: Bogenkasten = Suchfenster -> Ebenen-Sweep (Durchblick belegt?) -> Formfamilie -> audit/oeffnungen_auto.json -> bauteile.oeffnungen_aus_json (Vorlage objekt_anlegen.py). Scheitert es, bleibt die Wand zu (rc != 0 nur im Bericht).
                if lauf(B, "oeffnungen_bogen", [PY, "-W", "ignore", "-I", "tools/oeffnungen_bogen.py", fo, "--objekt", ZR, "--aus", os.path.join(Z, "audit", "oeffnungen_auto.json")], log, ok=(0,))[0] == 0 and os.path.exists(gp_) and "oeffnungen_aus_json" not in open(gp_).read():
                    lauf(B, "generator_erneuern_oeffnungen", ["python3", "tools/objekt_anlegen.py", a.ziel, "--generator-erneuern"], log, ok=(0, 3))
                    if "oeffnungen_aus_json" not in open(gp_).read(): notiz(B, "generator_vorlage_oeffnungen", False, fehler=f"{os.path.basename(gp_)} ruft bauteile.oeffnungen_aus_json nicht auf - erkannte Tore/Bogenoeffnungen kommen NICHT ins Modell (Zeilen aus der Vorlage in tools/objekt_anlegen.py uebernehmen)")
                # 21.11.2026 (Schwabentor: Tor f00 gebaut, aber nur Nische 0,6 m - Gegenseite f01 hat 4 Fotos und keinen Bogenkandidaten): Durchfahrt ueber die durchgehende Laibung im
                # Torweg (dichte Wolke = Lage, keine Rueckwand) -> durchfahrt/tiefe_m in oeffnungen_auto.json (tools/durchfahrt_pruefen.py; Form bleibt aus Wandbild/Sweep).
                if os.path.exists(W) and os.path.exists(os.path.join(Z, "audit", "oeffnungen_auto.json")): lauf(B, "oeffnungen_durchfahrt", [PY, "-W", "ignore", "-I", "tools/durchfahrt_pruefen.py", os.path.join(fo, "fassaden.json"), os.path.join(Z, "audit", "oeffnungen_auto.json"), "--wolke", W], log, ok=(0, 3))
                bauen(B, "bauen_mit_fenstern", a.ziel, log)
            os.environ.clear(); os.environ.update(env_alt)
        # 23.11.2026 AUDIT STILLE ERFOLGE: scheiterte eine Stufe der Fensterkette (oder endete sie ohne zu schreiben), lasen bauplan/seiten das Wandbild und der Generator die
        # Fenster/Oeffnungen eines FRUEHEREN Laufs (anderer Rahmen, andere Fassadennummern). Ausgaben muessen aus diesem Lauf stammen, sonst beiseite (.veraltet_<zeit>) + rot.
        beleg(B, "fenster", [os.path.join(fo, "fassaden.json"), os.path.join(fo, "elemente.json"), fa, os.path.join(Z, "audit", "oeffnungen_auto.json")], t_fen, altstand_beiseite=True,
              folge="Altstand beiseite - Bauplan, Seiten und Generator verwenden in diesem Lauf KEIN Wandbild/Fenster/Tor eines frueheren Laufs")
    if dran("fenster") and os.path.exists(os.path.join(Z, "messprotokoll")):
        if not json.load(open(ZJ)).get("neben_fotos"): lauf(B, "neben_fotos_waehlen", [PY, "-W", "ignore", "-I", "tools/neben_fotos_waehlen.py", ZR, "--eintragen"], log, ok=(0, 3))      # 16.11.2026: ohne neben_fotos liefen Umriss-Tor und 'Modell neben Foto' leer durch
        lauf(B, "umriss_tor", [PY, "-W", "ignore", "-I", "tools/umriss_tor.py", ZR, "--eintragen"], log, ok=(0, 3))  # rc 2 (nichts geprueft) = Fehler im Bericht      # 16.11.2026: Dachlinie Modell gegen Himmelskante; Befunde -> beobachtungen_offen
    # --- 18.11.2026 Stufe 'bauplan' (Ziel H0 von null, modelle/ZIEL_PIPELINE_H0.md L2; Grundsatz WANDBILD = BAUPLAN): was ein Agent am Kaufhaus von Hand in objekt.json eintrug,
    # schreibt jetzt die Kette selbst - NUR objekt.json-Eintraege + Belege/Bilder, der Generator (Vorlage tools/objekt_anlegen.py) liest sie:
    #   (c) "rueckwand" (Leibungstiefe fuer bauteile.rueckwaende): oeffnungen_wandbild.py auf den Aussenwaenden -> rueckwand_tiefe.py (Median der Fenstertiefen, sonst ANNAHME mit Beleg)
    #   (a) "innenwaende": innenwaende_finden.py (Ebenen-Sweep durch grosse Erkennerzonen; Kriterium im Kopf des Werkzeugs; Tiefe nur LAGE)
    #   (b) "innenwand_oeffnungen": je Innenwand Sicht-Modell (Zonen davor offen) -> fassade_ortho 5 cm + 1 cm -> fassade_fein --fein_ausrichten 1 -> fassade_parsing -> oeffnungen_wandbild.py
    # Von Hand eingetragene Werte (ohne "auto") bleiben unberuehrt (die Werkzeuge melden rc 3).
    # 15.12.2026 (P-D, klick-bau-1215 / klick-anker-1215): Nutzer-Peilpunkte als LAGE-ANKER - Ecke aus Fotokanten LAENGS DES KLICK-SEHSTRAHLS (peil_anker.peilen_strahl),
    # Abgleich mit dem Klick (> Toleranz = verworfen/warnung mit Grund). VOR dem Bauplan-Neubau, damit bauteile.vorbau_lage_anker (Vorbauten) den Anker im SELBEN Lauf liest
    # (vorher danach: Anker wirkte erst im naechsten Lauf). STL = Stand der Stufe 'bauen' (nur Modell-Abgleich + Sichtwahl). rc 3 = keine Wahl.
    if dran("bauplan") and not TEILLAUF:
        lauf(B, "bauplan_peil_anker", [PY, "-u", "-W", "ignore", "-I", "tools/peil_anker.py", ZJ, "--aus", os.path.join(Z, "audit", "peil_anker.json")], log, ok=(0, 3))
        # 16.12.2026 (P-N): Nutzer-Klassen je Finder-Fleck (tools/abweichung_klickseite.py -> wahlen/abweichung_wahl.json) als ARBEITSLISTE lesen - nur Lesestufe,
        # aendert kein Modell; rc 3 = keine Wahl. Foto fehlt/anderer Hash = rc 1 (laut, nutzer_wahl.fotobezug_pruefen).
        # 16.12.2026 (F0, KET184): WIRKUNG - 'gespiegelt' -> Orientierungsmessung am STL der Stufe 'bauen' (Bild Foto|Modell|Lage nach <daten>/abweichung_wahl),
        # 'ok' -> finder_fehlalarme mit Ursache (Eingabe F1). Baut nichts.
        lauf(B, "bauplan_abweichung_wahl", [PY, "-u", "-W", "ignore", "-I", "tools/abweichung_wahl.py", "stufe", ZJ, "--aus", os.path.join(Z, "audit", "abweichung_wahl.json"),
                                            "--bilder", os.path.join(D, "abweichung_wahl")], log, ok=(0, 3))
    if dran("bauplan") and os.path.exists(AU):
        fo = os.path.join(D, "fassade"); ffn = fo + "_fein"; bp_ = os.path.join(D, "bauplan"); os.makedirs(bp_, exist_ok=True); stl_ = os.path.join(ROOT, "modelle", "stl", f"{a.ziel}_1-87.stl"); erg_ = {}
        if os.path.exists(gp_) and not all(w_ in open(gp_).read() for w_ in ("rueckwaende", "laube_aus_wandbild", "vorbauten_aus_json", "uhren_aus_json", "korrekturen_aus_json", "wolkenrest_koerper", "dach_aus_profil", "umgang_aus_json", "loch_gewaende_spaet", "bogen_gewaende_spaet", "hoehen_aus_json", "linien_aus_json")): lauf(B, "generator_erneuern_bauplan", ["python3", "tools/objekt_anlegen.py", a.ziel, "--generator-erneuern"], log, ok=(0, 3))
        if not all(os.path.exists(os.path.join(fo, f_)) for f_ in ("fassaden.json", "elemente.json")): notiz(B, "bauplan", False, fehler=f"{fo}/fassaden.json oder elemente.json fehlt (Stufe fenster: fassade_ortho + fassade_parsing)")
        else:
            oa_ = os.path.join(Z, "audit", "oeffnungen_aussen.json")
            # 18.11.2026: Innenwandsuche ZUERST - ihre Tiefenkarten (bauplan/tiefe/tiefe_fNN.npz, Sweep bis Gebaeudetiefe) entscheiden, ob ein Bogen offen ist (Laube; Kaufhaus: 3 von 4 Boegen fielen weg)
            erg_["innenwaende_rc"] = lauf(B, "bauplan_innenwaende", [PY, "-W", "ignore", "-I", "tools/innenwaende_finden.py", ZR, fo, "--arbeit", os.path.join(bp_, "tiefe"), "--schreiben"], log, ok=(0, 3))[0]
            t_oa = time.time()
            if os.path.isdir(ffn): lauf(B, "bauplan_oeffnungen_aussen", [PY, "-W", "ignore", "-I", "tools/oeffnungen_wandbild.py", ZR, ffn, "--grob", fo, "--aus", oa_, "--tiefe_ordner", os.path.join(bp_, "tiefe")], log)
            # 23.11.2026 AUDIT: rc wurde hier verworfen ('== 0: pass') - nach Absturz oder ohne feines Wandbild lasen rueckwand_tiefe und loch_gewaende die Aussenoeffnungen eines frueheren Laufs
            beleg(B, "bauplan_oeffnungen_aussen", [oa_], t_oa, altstand_beiseite=True, folge="Altstand beiseite - Rueckwandtiefe (dann ANNAHME) und Tueren in loch_gewaende ohne Aussenoeffnungen dieses Laufs"
                  + ("" if os.path.isdir(ffn) else f" (kein feines Wandbild {ffn})"))
            erg_["rueckwand_rc"] = lauf(B, "bauplan_rueckwand", [PY, "-I", "tools/rueckwand_tiefe.py", ZR, oa_, "--schreiben"], log, ok=(0, 3))[0]
            oz_ = json.load(open(ZJ)); IW_ = [x_["name"] for x_ in oz_.get("innenwaende", []) if x_.get("auto")]; IO_ = oz_.get("innenwand_oeffnungen")
            if IW_ and not (IO_ and not IO_.get("auto")):
                nur_ = ",".join(IW_); si_ = os.path.join(bp_, "sicht.stl"); io_ = os.path.join(bp_, "innen"); iof_ = io_ + "_fein"; oi_ = os.path.join(Z, "audit", "oeffnungen_innen.json")
                env_alt = dict(os.environ); os.environ.update(HF_HOME="/media/oem/scan/hf_cache", HF_HUB_OFFLINE="1")
                ok_ = (lauf(B, "bauplan_sicht_stl", [PY, "-W", "ignore", "-I", "tools/innenwaende_finden.py", ZR, "--sicht_stl", stl_, si_], log)[0] == 0
                       and lauf(B, "bauplan_innen_ortho", [PY, "-W", "ignore", "-I", "tools/fassade_ortho.py", ZR, "--stl", si_, "--aus", io_, "--einzeln", "--nur", nur_], log)[0] == 0
                       and lauf(B, "bauplan_innen_ortho_fein", [PY, "-W", "ignore", "-I", "tools/fassade_ortho.py", ZR, "--stl", si_, "--aus", iof_, "--einzeln", "--nur", nur_, "--zelle", "0.01", "--max-mpp", "0.02", "--beste", "3"], log, ok=(0, 1))[0] in (0, 1)
                       and lauf(B, "bauplan_innen_fein", [PY, "-I", "tools/fassade_fein.py", iof_, "--fein_ausrichten", "1"], log, ok=(0, 1))[0] in (0, 1)
                       and lauf(B, "bauplan_innen_parsing", [PY, "-W", "ignore", "-I", "tools/fassade_parsing.py", "--ortho", io_, "--gpu", "--mind-px", "64"], log)[0] == 0
                       and lauf(B, "bauplan_innen_oeffnungen", [PY, "-W", "ignore", "-I", "tools/oeffnungen_wandbild.py", ZR, iof_, "--grob", io_, "--nur", nur_, "--aus", oi_], log)[0] in (0, 3))      # 24.11.2026: rc 3 = Bogen ohne Tiefenurteil (rot im Bericht), die Datei ist trotzdem geschrieben
                os.environ.clear(); os.environ.update(env_alt); oz_ = json.load(open(ZJ))
                if ok_ and os.path.exists(oi_):
                    oz_["innenwand_oeffnungen"] = dict(datei=os.path.relpath(oi_, Z), ncc_min=0.2, auto="bauplan " + time.strftime("%Y-%m-%d"), quelle=f"Kettenstufe bauplan: Sicht-Modell (innenwaende_finden --sicht_stl) -> fassade_ortho {nur_} 5 cm + 1 cm einzeln -> fassade_fein --fein_ausrichten 1 -> fassade_parsing (OWLv2) -> tools/oeffnungen_wandbild.py; Bilder {io_}/elemente_*.jpg, {oi_[:-5]}.jpg")
                    erg_["innenwand_oeffnungen"] = sum(len(F_.get("oeffnungen", [])) for F_ in json.load(open(oi_)).values())
                elif IO_ and IO_.get("auto"): oz_.pop("innenwand_oeffnungen", None)
                __import__("json_sicher").schreiben(ZJ, oz_)
            elif not IW_ and IO_ and IO_.get("auto"): oz_.pop("innenwand_oeffnungen", None); __import__("json_sicher").schreiben(ZJ, oz_)
            oz_ = json.load(open(ZJ)); erg_.update(innenwaende=[(x_["name"], x_.get("versatz"), x_.get("u"), x_.get("z")) for x_ in oz_.get("innenwaende", [])], rueckwand=(oz_.get("rueckwand") or {}).get("tiefe"))
            # 20.11.2026 (Nutzer: "Wir haben hier manuell alles gebastelt ... und jetzt haben wir diese Faehigkeit verloren"): Vorbauten aus dem Ebenen-Sweep BAUEN statt nur vorschlagen.
            # Der Sweep lief bisher erst in Stufe 'seiten' (nach dem Bau) und endete als Vorschlagsliste - hier vor dem Bau, Ergebnis audit/vorbauten_auto.json -> bauteile.vorbauten_aus_json
            vb_ = {}
            for i_ in range(len(json.load(open(os.path.join(fo, "fassaden.json")))["fassaden"])):
                t_sw = time.time(); vb_[f"f{i_:02d}"] = lauf(B, f"bauplan_sweep_f{i_:02d}", [PY, "-W", "ignore", "-I", "tools/fassade_tiefe.py", ZR, fo, str(i_)], log, ok=(0, 2, 4))[0]
                sweep_altstand(B, f"bauplan_sweep_f{i_:02d}", fo, i_, t_sw)
            # 22.11.2026 (1122n, Bilderker fehlte): Wand im Kamerarahmen geneigt (Lotfehler ~2,6 Grad) -> fassade_tiefe schaetzt die geneigte Wandebene; Neigung je Fassade in den Bericht
            erg_["wand_neigung"] = {i_: json.load(open(p_))["wand_ebene"].get("neigung_grad") for i_ in vb_ for p_ in [os.path.join(fo, f"vorbauten_{i_}.json")] if os.path.exists(p_) and json.load(open(p_)).get("wand_ebene")}
            if erg_["wand_neigung"]: print(f"WARNUNG Wandebene geneigt gegen LoD2 (Grad je Fassade) {erg_['wand_neigung']} - Lot der Ausrichtung pruefen (gegenueberliegende Waende gleichsinnig = Lotfehler, gegensinnig = Anzug)", flush=True)
            t_vb = time.time(); erg_["vorbauten_rc"] = lauf(B, "bauplan_vorbauten", [PY, "-I", "tools/vorbauten_bauplan.py", ZR, fo] + (["--fein", ffn] if os.path.isdir(ffn) else []), log, ok=(0, 3))[0]
            beleg(B, "bauplan_vorbauten", [os.path.join(Z, "audit", "vorbauten_auto.json")], t_vb, altstand_beiseite=True, folge="Altstand beiseite - Generator baut KEINE Vorbauten eines frueheren Laufs (vorbauten_bauplan abgestuerzt?)")   # 24.11.2026 AUDIT
            fa_ = os.path.join(Z, "audit", "fenster_auto.json")      # 21.11.2026: Fensterliste am Sweep pruefen (Konsolenfelder als 'Fenster' verworfen, Nischen unter der Stimmenschwelle ergaenzt)
            # 21.11.2026 SCHLEIFE Schritt 1+2 (Leitbild Nutzer: Bauplaene auf mehreren Ebenen, Masse aus Kanten): dichte triangulierte Fotokanten je Wand-/Sweep-Ebene, daraus die Masse der Vorbauten
            eb_ = os.path.join(D, "ebenen"); t_eb = time.time()
            if not os.path.exists(os.path.join(KD, "kam_wahl.json")): notiz(B, "bauplan_ebenen", False, fehler=f"{KD}/kam_wahl.json fehlt (Kantenstufe ohne Kameraauswahl in diesem Lauf) - Ebenen-Bauplan, Vorbau-Masse aus Kanten und Vordachprofil NICHT gerechnet")   # 23.11.2026 AUDIT: vorher still uebersprungen
            elif lauf(B, "bauplan_ebenen", [PY, "-W", "ignore", "-I", "tools/ebenen_bauplan.py", ZR, fo, KD, eb_] + (["--wolke", W] if os.path.exists(W) else []), log, ok=(0, 3))[0] == 0:
                B["sicht_zeile"] = __import__("ebene_sicht").zeile_aus_ebenen(os.path.join(eb_, "ebenen.json"))      # 25.11.2026 SICHT JE BILDSTELLE: Tor-Wert je Ebene (Anteil < N sehende Kameras) in die Ergebniszeile
                erg_["ebenen_masse_rc"] = lauf(B, "bauplan_ebenen_masse", [PY, "-W", "ignore", "-I", "tools/ebenen_masse.py", ZR, eb_], log, ok=(0, 3))[0]
                # 21.11.2026 (Nutzer: Vordach im Foto geschweiftes Walmdach, Modell ebene Platte): Profil/Walm aus Foto-Silhouetten (SfM-Kameras) -> audit/vordach_profil.json -> bauteile.vordach_walm
                if os.path.exists(os.path.join(KD, "kam.json")): erg_["vordach_profil_rc"] = lauf(B, "bauplan_vordach_profil", [PY, "-W", "ignore", "-I", "tools/vordach_profil.py", ZR, KD], log, ok=(0, 3))[0]
                # 29.11.2026 V3-REZEPT Galerie: Strebenzahl/-lage/-fuss als Punkte aus guten Fotos (frontal, nah, scharf, Stoermaske frei; Mehrheit + MAD) -> audit/galerie_punkte.json
                # -> bauteile.vorbauten_aus_json baut die Galerie mit dem Baustein Wand.galerie (rc 3 = keine Galerie/keine Einigkeit, Bau wie bisher)
                if os.path.exists(os.path.join(KD, "kam.json")): erg_["galerie_punkte_rc"] = lauf(B, "bauplan_galerie_punkte", [PY, "-W", "ignore", "-I", "tools/galerie_punkte.py", ZR, KD], log, ok=(0, 3))[0]
                # 23.11.2026 (1122t: Phantom-Vorbau f03 - Ebene ohne Kantenpunkt, Sweep-Tiefen am Rand des Suchraums, Fototor trotzdem BELEGT): BELEG-TOR vor dem Bau -
                # verworfene Gruppen bekommen 'verworfen' in vorbauten_auto.json, bauteile.vorbauten_aus_json baut sie nicht (rc 2 = verworfen, kein Fehler)
                if os.path.exists(os.path.join(Z, "audit", "vorbauten_auto.json")):
                    erg_["vorbau_beleg_rc"] = lauf(B, "bauplan_vorbau_beleg", [PY, "-W", "ignore", "-I", "tools/vorbau_fototor.py", "--beleg", os.path.join(Z, "audit", "vorbauten_auto.json"), fo, os.path.join(eb_, "ebenen.json")], log, ok=(0, 2, 3))[0]
            beleg(B, "bauplan_ebenen", [os.path.join(eb_, "ebenen.json")], t_eb, altstand_beiseite=True, folge="Altstand beiseite - Oeffnungen aus Kanten und Abweichung je Ebene rechnen NICHT mit den Ebenen eines frueheren Laufs")   # 23.11.2026 AUDIT
            # 24.11.2026 (Befund 1122x f00: Koerperwand 0,32-0,40 m VOR Fotokanten und Wolke, weil der Koerper auf der LoD2-Ebene stand): KOERPERWAND AUF DIE FOTOKANTEN-EBENE
            # (tools/wandlage_fotokanten.py, Guard: Fotokanten belastbar + Wolke gleiche Seite) -> 'wandversatz' in audit/schleife_korrekturen.json -> Generator setzt die Wand
            # am Grundkoerper zurueck (bauteile.korrekturen_aus_json), Relief/Fenster/Uhr folgen. Kettenlog: je Fassade eine Zeile 'WANDLAGE fNN: alt w, neu w, Beleg, uebernommen'.
            erg_["wandlage_rc"] = lauf(B, "bauplan_wandlage", [PY, "-W", "ignore", "-I", "tools/wandlage_fotokanten.py", ZR, eb_, "--fassade", fo] + (["--wolke", W] if os.path.exists(W) else []), log, ok=(0, 3))[0]
            # 29.11.2026 (Spec H0 R3, Quellen-Waechter 'Grundriss Teil 0 - Gestalt aus LoD2'): GRUNDKOERPER AUS FOTOKANTEN - je Wand Lage + Richtung + Lotrechte aus dem
            # Kanten-Sweep, Ecken = Schnitt der Foto-Wandebenen, LoD2 nur Veto (Ecke > hergeleitete Veto-Grenze = rc 5 konflikt_foto_lod2, Wand nicht aus Fotos) ->
            # audit/grundkoerper_fotokanten.json -> dach_bauen.gebaeude_aus_lod2 (Prisma des Hauptteils). rc 2 = Wand nicht belegt (LoD2-Rueckhalt, Waechter rot), 3 = nicht anwendbar.
            erg_["grundkoerper_rc"] = lauf(B, "bauplan_grundkoerper", [PY, "-W", "ignore", "-I", "tools/grundkoerper_fotokanten.py", ZR, eb_, "--fassade", fo] + (["--wolke", W] if os.path.exists(W) else []), log, ok=(0, 2, 3, 5))[0]
            if os.path.exists(fa_): erg_["fenster_tor_rc"] = lauf(B, "bauplan_fenster_tiefe", [PY, "-I", "tools/fenster_tiefe_tor.py", fa_, fo], log)[0]
            if os.path.exists(fa_) and os.path.isdir(ffn): erg_["nischen_fenster_rc"] = lauf(B, "bauplan_nischen_fenster", [PY, "-I", "tools/nischen_fenster.py", fa_, fo, ffn], log, ok=(0, 3))[0]   # 21.11.2026: Fenster in Nischen = zwei Ebenen, Umriss aus Bildkanten (Schwabentor: 1 statt 2 Rundbogenfenster, Nische 0,59 statt ~2 m)
            # 24.11.2026 (1122w West: Schlitz und Luke ueber 28 m fehlten - OWLv2 ohne Kasten, feines Wandbild dort leer wegen --max-mpp 0,02): kleine dunkle Oeffnungen
            # ohne Erkennerkasten aus dem Wandbild (fein, sonst grob 5 cm) + Mehrfoto-Kanten, Formfamilie >= 3 Fotos und Mehrheit der sehenden -> Fensterliste (mit 'loch')
            if os.path.exists(fa_) and os.path.isdir(ffn): erg_["schlitze_rc"] = lauf(B, "bauplan_schlitze", [PY, "-W", "ignore", "-I", "tools/schlitze_wandbild.py", fa_, fo, ffn], log, ok=(0, 3))[0]
            # 23.11.2026 (1122o neben_detail fenster_f03/_2, oeffnung f04): Erkennerkasten = Loch + Gewaende -> Loch (dunkle Komponente) und Gewaende (Nicht-Wand-Farbe am Loch)
            # aus dem feinen Wandbild; geschlossene Tueren (oeffnungen_aussen 'tuer', flach) kommen als Eintrag dazu. Paare aus nischen_fenster bleiben unberuehrt.
            if os.path.exists(fa_) and os.path.isdir(ffn): erg_["loch_gewaende_rc"] = lauf(B, "bauplan_loch_gewaende", [PY, "-W", "ignore", "-I", "tools/loch_gewaende.py", fa_, fo, ffn, "--oeffnungen", os.path.join(Z, "audit", "oeffnungen_aussen.json"), "--oeffnungen_auto", os.path.join(Z, "audit", "oeffnungen_auto.json"), "--objekt", ZJ], log, ok=(0, 3))[0]   # 25.11.2026 --objekt: angeschnittene Lochseiten aus Mehrfotokanten
            # 01.12.2026 (dreiervergleich 1130d: V3 gewinnt fenster_f03_2/_3 ueber das STEINGEWAENDE; tools/oeffnung_bauart.py war seit 30.11. Baustein, aber KEINE
            # Kettenstufe): Loch + Formfamilie + Gewaendesteine/Fugen je Zelle als Mehrheit der Einzelfoto-Orthos (>= 5 Fotos, sonst Eintrag unveraendert + Fotoauftrag);
            # bauteile.fenster_aus_json baut die Steine als Vektor-Prismen. Idempotent (bei Wiederholung nur die EIGENEN Eintraege auf ihren Vor-Stand, 16.12.: nie die ganze Vorlage *_vor_bauart.json). Beleg audit/oeffnung_bauart.json.
            if os.path.exists(fa_) and os.path.isdir(ffn): erg_["oeffnung_bauart_rc"] = lauf(B, "bauplan_oeffnung_bauart", [PY, "-W", "ignore", "-I", "tools/oeffnung_bauart.py", fa_, ffn, "--bilder"], log, ok=(0, 3))[0]
            if os.path.exists(fa_) and os.path.isdir(ffn): erg_["laibung_rc"] =lauf(B, "bauplan_laibung", [PY, "-W", "ignore", "-I", "tools/laibung_aus_fotos.py", fa_, ffn, ZJ], log, ok=(0, 3))[0]   # 21.11.2026 spaet: Laibungstiefe aus der seitlich sichtbaren Laibung in >= 3 Schraegfotos (Sweep sieht den Laden nicht)
            if os.path.exists(fa_) and os.path.isdir(ffn): erg_["sohlbank_rc"] = lauf(B, "bauplan_sohlbank", [PY, "-W", "ignore", "-I", "tools/sohlbank_aus_fotos.py", fa_, ffn, ZJ], log, ok=(0, 3))[0]   # 21.11.2026 spaet: Sohlbank unter Fenster/Nische (dunkles Band, Auskragung aus Bandhoehe/Laenge gegen die Blickschraege, >= 3 Fotos; bauteile.sohlbank)
            if os.path.exists(fa_) and os.path.isdir(ffn): erg_["gewaende_vorderseite_rc"] = lauf(B, "bauplan_gewaende_vorderseite", [PY, "-W", "ignore", "-I", "tools/gewaende_vorderseite.py", fa_, ffn, ZJ], log, ok=(0, 3))[0]   # 04.12.2026 KET55: Gewaende-Vorderseite (Tiefe) aus triangulierten Aussenkanten (>= 3 Fotos, beide Seiten einig) statt Koerperscheitel; bauteile.loch_gewaende_spaet baut dort
            # 04.12.2026 TOR55 (Tuer f04 Bestand 0,756 -> 0,59): PORTAL MIT PROFIL - Fase + lichte Oeffnung + Sturz aus triangulierten Gewaende-/Sturzkanten (foto_suche-Sweep,
            # jeder Kandidat in (u, w), >= 3 Fotos/Standpunkte) -> gewaende.profil (bauteile.loch_gewaende_spaet baut es eben, vor der Zylinder-Abwicklung); dazu Oeffnungs-Vorderkanten
            # -> audit/fotokanten_punkte.json (tools/rund_aus_umriss.lage_aus_fotokanten: Lage des Rundkoerpers aus Fotokanten). rc 3 = nichts gemessen.
            if os.path.exists(fa_): erg_["portal_profil_rc"] = lauf(B, "bauplan_portal_profil", [PY, "-W", "ignore", "-I", "tools/portal_profil.py", fa_, ZJ, "--daten", D], log, ok=(0, 3))[0]
            if os.path.exists(fa_) and os.path.isdir(ffn): erg_["fenster_form_tor_rc"] = lauf(B, "bauplan_fenster_form_tor", [PY, "-I", "tools/fenster_form_tor.py", fa_, ffn], log, ok=(0, 2, 3))[0]   # 21.11.2026 spaet: FORM der gebauten Fenster/Nischen an >= 3 Einzelfotos (rc 2 = FALSCH, hand_vergleich liest audit/fenster_form_tor.json)
            if os.path.isdir(ffn): erg_["umgang_rc"] = lauf(B, "bauplan_umgang", [PY, "-I", "tools/umgang_aus_fotos.py", ZR, ffn], log, ok=(0, 3))[0]   # 21.11.2026: offener Umgang unter der Traufe aus den Einzelfotos (Wandbild endet unter dem Dachueberstand)
            if os.path.isdir(ffn): erg_["uhren_rc"] = lauf(B, "bauplan_uhren", [PY, "-I", "tools/uhren_wandbild.py", ZR, ffn, "--elemente", os.path.join(fo, "elemente.json")], log, ok=(0, 3))[0]     # 21.11.2026 Kettenluecke 9: Uhr aus Erkennerzone + Kreis im 1-cm-Wandbild
            # 24.11.2026 (Befund 1122w: Ortsteine als duenne gleich lange Streifen, Uhrzone/Kante oben leer): ORTSTEINE als eigene Stufe - Wandbild + ausgerichtete Einzelfotos,
            # Lagen/Verzahnung/Stossfugen, TOR je Kante (IoU gegen die Steinflaeche + Deckung der Ortsteinzeilen; rc 2 = Kante verworfen und nicht gebaut). Beleg audit/ortsteine_auto.json
            # + audit/ortsteine_auto.jpg (ansehen!); der Generator (fassaden_kette.anbauen -> ortsteine.ortsteine_anbauen) liest das JSON.
            if os.path.isdir(ffn) and os.environ.get("OHNE_ORTSTEINE") != "1":
                t_os = time.time(); os_j = os.path.join(Z, "audit", "ortsteine_auto.json")
                erg_["ortsteine_rc"] = lauf(B, "bauplan_ortsteine", [PY, "-W", "ignore", "-I", "tools/ortsteine.py", ZR, "--fein", ffn, "--aus", os_j, "--bild", os.path.join(Z, "audit", "ortsteine_auto.jpg")], log, ok=(0, 2, 3))[0]
                beleg(B, "bauplan_ortsteine", [os_j], t_os, altstand_beiseite=True, folge="Altstand beiseite - Generator rechnet die Ortsteine ohne Beleg-JSON selbst (ortsteine_anbauen)")
            try: erg_["vorbauten"] = [(F_["id"], g_["u0"], g_["u1"], g_["z0"], g_["z1"], g_["koerper"]["w_median"]) for F_ in json.load(open(os.path.join(Z, "audit", "vorbauten_auto.json")))["fassaden"] for g_ in F_["gruppen"]]
            except Exception as e_: erg_["vorbauten"] = f"nicht lesbar: {e_}"
            # 21.11.2026 (Schwabentor: Wolke/Sweep gaben Tor 4,86-5,37 m, Rundbogen; das Wandbild zeigt Spitzbogen, lichte Weite 4,50 = Hand 4,49): Oeffnungen aus Wolke + Kanten + FEINEM
            # WANDBILD (tools/oeffnungen_aus_kanten.py) -> gebaute Oeffnungen in audit/oeffnungen_auto.json bekommen Form/lichte Masse aus den Bildkanten (--uebernehmen; Beifang baut nichts).
            oa_ = os.path.join(Z, "audit", "oeffnungen_auto.json")
            if os.path.exists(os.path.join(eb_, "ebenen.json")) and os.path.exists(oa_):
                erg_["oeffnungen_wandbild_rc"] = lauf(B, "bauplan_oeffnungen_wandbild", [PY, "-u", "-W", "ignore", "-I", "tools/oeffnungen_aus_kanten.py", ZR, eb_, "--uebernehmen", oa_]
                                                      + (["--wolke", W] if os.path.exists(W) else []), log, ok=(0, 3))[0]
                # 23.11.2026 (1122q: Stadttor fehlte - Sweep-Form verworfen, erst die Wandbild-Stufe baut es): Durchfahrt-Pruefung NACH der Uebernahme wiederholen (prueft nur gebaute ohne Durchfahrt)
                if erg_["oeffnungen_wandbild_rc"] == 0 and os.path.exists(W) and os.path.exists(os.path.join(fo, "fassaden.json")):
                    erg_["durchfahrt_nach_wandbild_rc"] = lauf(B, "bauplan_oeffnungen_durchfahrt", [PY, "-W", "ignore", "-I", "tools/durchfahrt_pruefen.py", os.path.join(fo, "fassaden.json"), oa_, "--wolke", W], log, ok=(0, 3))[0]
            # 06.12.2026 (Paket D, Befund BL15: Decke der Durchfahrt flach mit Balken, gebaut als Bogen-Prisma durch die ganze Tiefe): tools/durchfahrt_innen_fotos.py (30.11.)
            # war nie verdrahtet -> Innenform blieb ANNAHME (ROT 'durchfahrt_innen_fotos nicht gelaufen'). Waagrechter Ebenen-Sweep der Fotos, die hineinsehen -> x['innen'] (Decke,
            # Stirn) bzw. innen_foto ok False + Fotoauftrag; bauteile.oeffnungen_aus_json baut daraus Kasten bis Decke, Bogen nur an den Stirnen.
            if os.path.exists(oa_) and any(x_.get("durchfahrt") for F_ in json.load(open(oa_)).values() if isinstance(F_, dict) for x_ in F_.get("oeffnungen", [])):
                erg_["durchfahrt_innen_rc"] = lauf(B, "bauplan_durchfahrt_innen", [PY, "-W", "ignore", "-I", "tools/durchfahrt_innen_fotos.py", Z, oa_, "--fotos_dir", json.load(open(ZR))["fotos_dir"],
                                                   "--aus", os.path.join(Z, "audit")], log, ok=(0, 3))[0]
            # 24.11.2026 (1122w: Torboegen f00/f01 nur glattes Loch, Foto zeigt Sandstein-Gewaende aus Bogensteinen): Gewaende-Band je gebauter Oeffnung aus dem feinen
            # Wandbild (radiale Fugen-Kohaerenz, tools/bogen_gewaende.py) -> 'gewaende_band' in oeffnungen_auto.json -> bauteile.bogen_gewaende_spaet (echte Oberflaeche)
            if os.path.exists(oa_) and os.path.isdir(ffn): erg_["bogen_gewaende_rc"] = lauf(B, "bauplan_bogen_gewaende", [PY, "-W", "ignore", "-I", "tools/bogen_gewaende.py", oa_, ffn, "--fassade", fo, "--aus", os.path.join(Z, "audit")], log, ok=(0, 3))[0]
            # 24.11.2026 (WEG_HAND_ZU_KETTE Punkt 5: Gesims Sued/West, Verdachung, Balkenkoepfe fehlten; kantenstufe 'fehlende_kanten_haufen' ohne Leser): LINIEN-BAUTEILE -
            # waagerechte Fotokanten je Wandebene (ebenen/<wand>/sweep.npz), Ausladung aus Sweep-Tiefe bzw. Blickschraege der Einzelorthos, Profil aus den Kanten,
            # Balkenkopf-Reihen aus kompakten vorstehenden Haufen (tools/linien_bauteile.py -> audit/linien_auto.json + linien_auto.jpg ANSEHEN; bauteile.linien_aus_json).
            # Guard: rc 0 = gebaut, 3 = nichts belegt (nur Bericht); Absturz/Altstand -> beiseite, der Generator baut dann keine Linien-Bauteile (Fallback = Stand ohne Gesims).
            if os.path.exists(os.path.join(eb_, "ebenen.json")) and os.environ.get("OHNE_LINIEN") != "1":
                t_li = time.time(); li_j = os.path.join(Z, "audit", "linien_auto.json")
                erg_["linien_rc"] = lauf(B, "bauplan_linien", [PY, "-W", "ignore", "-I", "tools/linien_bauteile.py", ZR, eb_, fo] + (["--fein", ffn] if os.path.isdir(ffn) else [])
                                         + (["--kanten", os.path.join(KD, "kanten_bericht.json")] if os.path.exists(os.path.join(KD, "kanten_bericht.json")) else [])
                                         + ["--bild", os.path.join(Z, "audit", "linien_auto.jpg")], log, ok=(0, 3))[0]
                beleg(B, "bauplan_linien", [li_j], t_li, altstand_beiseite=True, folge="Altstand beiseite - Generator baut KEINE Gesimse/Baender/Balkenkoepfe eines frueheren Laufs")
            bb_ = bauen(B, "bauen_mit_bauplan", a.ziel, log) if os.path.exists(gp_) else None
            # 30.11.2026 (Befund LZ1): frischer Bau direkt vor der Uhr-Stufe (nicht eingefroren, rc 0/1) -> uhr_variante nimmt ihn als Raster-Messbau (1 Generatorlauf weniger)
            sr_ = bool(bb_ and bb_[0] in (0, 1) and B["schritte"] and B["schritte"][-1].get("stufe") == "bauen_mit_bauplan" and not B["schritte"][-1].get("eingefroren"))
            # 29.11.2026 (Nutzerentscheid 17:10: Baukasten erlaubt, wenn die Rueckprojektion ins Kantenmodell gut passt): Uhr RASTER (Zeichenmaske) gegen VEKTOR-Baukasten
            # (bauteile.zifferblatt_vektor_flaeche, Masse uhren_wandbild.vektor_mass) - Messbauten beider Varianten, Foto-F1 der Uhr-Zonen (dreiervergleich, gleicher
            # Fotosatz) + Druckbar-Pruefung; Vektor nur bei F1 >= Raster - 0,01 UND druckbar, sonst Raster (tools/uhr_variante.py, 'variante' in audit/uhren_auto.json).
            uj_ = os.path.join(Z, "audit", "uhren_auto.json")
            if os.path.exists(gp_) and os.path.exists(uj_) and os.environ.get("OHNE_UHR_VARIANTE") != "1":
                erg_["uhr_variante_rc"] = lauf(B, "bauplan_uhren_variante", [PY, "-W", "ignore", "-I", "tools/uhr_variante.py", uj_, "--messen", ZJ, "--daten", D] + (["--stand_ist_raster"] if sr_ else []), log, ok=(0, 3, 4, 5), timeout=5400)[0]
            # 22.11.2026 (1122n: Bilderker fehlte ohne Meldung): Foto-F1 je gebautem Vorbau (teil_fotoform) - rc 2 = NICHT BELEGT (Praezision < 0,5), rc 3 = nichts zu pruefen
            vba_ = os.path.join(Z, "audit", "vorbauten_auto.json")
            if os.path.exists(gp_) and os.path.exists(vba_) and json.load(open(vba_)).get("fassaden"):
                erg_["vorbau_fototor_rc"] = lauf(B, "bauplan_vorbau_fototor", [PY, "-W", "ignore", "-I", "tools/vorbau_fototor.py", a.ziel, os.path.join(fo, "fassaden.json")], log, ok=(0, 2, 3, 4))[0]
                if erg_["vorbau_fototor_rc"] == 4: bauen(B, "bauen_nach_vorbau_tor", a.ziel, log)      # 23.11.2026: Regel (c) hat eine Gruppe verworfen -> ohne sie neu bauen
            # 21.11.2026 (ANALYSE_SACKGASSEN: Koerper, die auf keiner Wandebene liegen - Treppenturm, Dachueberstand, Laterne - kamen im Handlauf aus der dichten Wolke): Rest der Wolke am
            # gebauten Modell -> Dach-Schichtprofil (audit/dach_profil.json, nur einmal gegen das LoD2-Dach) und KOERPER-SCHLEIFE (tools/koerper_schleife.py: Haufen benennen, Nachbarn/Hohlraeume
            # abtrennen, Kandidaten bauen, JE KANDIDAT nachmessen, annehmen/verwerfen -> audit/koerper_auto.json) -> volle Abnahme, wenn die Schleife gebaut hat.
            if os.path.exists(W) and os.path.exists(gp_):
                dp_, ks_ = (os.path.join(Z, "audit", n_) for n_ in ("dach_profil.json", "koerper_schleife.json")); dach_neu_ = False
                # 28.11.2026 (Schwabentor-1122: Dachprofil nur EINMAL aus einer alten Kettenwolke gerechnet, 21 Scheibenseiten aus dem Vormodell): neu messen, sobald die Wolke
                # neuer ist als die Profilmessung (dach_profil_wolke.profil_veraltet, Stempel wolke_mtime) - Rahmen dann aus dem alten Profil (--neu_messen, nicht gegen das umgebaute STL)
                if os.path.join(ROOT, "tools") not in sys.path: sys.path.insert(0, os.path.join(ROOT, "tools"))
                try: from dach_profil_wolke import profil_veraltet as _dp_veraltet
                except Exception as ex_: _dp_veraltet = lambda p_, w_, ex_=ex_: (not os.path.exists(p_), f"profil_veraltet nicht ladbar ({ex_}) - nur fehlendes Profil")
                dp_alt_, dp_grund_ = _dp_veraltet(dp_, W); erg_["dachprofil_neu_grund"] = dp_grund_
                if dp_alt_ and os.path.exists(os.path.join(fo, "fassaden.json")):
                    lauf(B, "bauplan_dachprofil", [PY, "-W", "ignore", "-I", "tools/dach_profil_wolke.py", ZR, W, os.path.join(fo, "fassaden.json")] + (["--neu_messen"] if os.path.exists(dp_) else []), log, ok=(0, 3))
                    dach_neu_ = os.path.exists(dp_) and not _dp_veraltet(dp_, W)[0]; print(f"    DACHPROFIL neu gemessen ({dp_grund_}): {'ok' if dach_neu_ else 'NICHT erneuert'}", flush=True)
                # 21.11.2026 (Schwabentor-1120: Hoehen-Tor +1,62 m / k 0,9605 war kein Massstab - Traufe/Grundriss/Lot/Boden passten -, sondern ein zu breites Wolken-Dachprofil auf 56 Grad):
                # aeltere Profile ohne DOM1-Veto nachziehen (nur die Scheiben, kein Neumessen gegen das schon umgebaute STL), dann neu bauen.
                # Version 2 (21.11.2026, 1121q: Ueberstand 0,9 -> 0,12 m): Veto 1 interpolierte ueber die Traufkante - aeltere Vetos von 'scheiben_vorher' neu ziehen (VETO_VERSION in dach_profil_wolke.py)
                elif os.path.exists(dp_) and (json.load(open(dp_)).get("dom1_veto") or {}).get("version", 1) < 2:
                    dach_neu_ = lauf(B, "bauplan_dachprofil_veto", [PY, "-W", "ignore", "-I", "tools/dach_profil_wolke.py", ZR, W, os.path.join(fo, "fassaden.json"), "--nur_veto"], log, ok=(0, 3))[0] == 0
                # 21.11.2026 (KERNMETHODE; Schwabentor: Wolke endet 3,5 m unter dem Knauf, Laternenhals im duennen Wolkenbereich): Laterne/Spitze aus der HIMMELSKANTE der kalibrierten
                # Fotos an der Dachachse (tools/spitze_aus_umriss.py -> Block 'spitze_foto' in dach_profil.json; bauteile.dach_aus_profil baut damit ueber dem Laternenhals). Masken aus dem Cache der Stufe 'dachfoto'.
                sp_rc_ = lauf(B, "bauplan_spitze_umriss", [PY, "-u", "-W", "ignore", "-I", "tools/spitze_aus_umriss.py", ZR], log, ok=(0, 3, 4))[0] if os.path.exists(dp_) else 3; erg_["spitze_umriss_rc"] = sp_rc_
                # 22.11.2026 (Foto IMG_113231/113056: offene Laterne mit Pfosten/Krempe/Haube/Knauf, Modell runde Zwiebel): Eckenzahl + Pfosten + Zonen aus den Kanten IM INNEREN der
                # Silhouette in voller Fotoaufloesung (tools/laterne_aus_fotos.py -> Block 'laterne_foto'; bauteile.dach_aus_profil baut dann bauteile.laterne statt der Drehringe).
                la_rc_ = lauf(B, "bauplan_laterne_foto", [PY, "-u", "-W", "ignore", "-I", "tools/laterne_aus_fotos.py", ZR, "--bild", os.path.join(Z, "audit", "laterne_foto.jpg")], log, ok=(0, 3, 4))[0] if sp_rc_ == 0 else 3; erg_["laterne_foto_rc"] = la_rc_
                # 21.11.2026 (Nutzer "noch nicht gut": dicke dunkle Traufe im Foto, 2-cm-Scheibe im Modell; Ueberstand nur "aus der Wolke"): TRAUFE aus Fotokanten
                # (tools/traufe_aus_fotos.py: Kanten-Sweep waagrechter Traufkanten mit den SfM-Kameras -> Block 'traufe_foto' in dach_profil.json; bauteile.traufe_einbauen baut
                # je gemessener Seite einen Traufkasten, ungesehene Seiten bleiben Wolke/DOM1). Bild audit/traufe_foto.jpg.
                tr_rc_ = lauf(B, "bauplan_traufe_foto", [PY, "-u", "-W", "ignore", "-I", "tools/traufe_aus_fotos.py", ZR], log, ok=(0, 3, 4))[0] if os.path.exists(dp_) else 3; erg_["traufe_foto_rc"] = tr_rc_
                # 22.11.2026: Dachflaechen-Form (gerade/geschweift/gewoelbt) + Fuss des Aufsatzes aus Foto-Silhouetten (Analyse durch Synthese), ersetzt die Wolkenscheiben ueber der Traufe
                # 25.11.2026 nachts (Lauf 1122zh: DOM1-Knotenveto formte 33/67 Grad statt Foto 43/59): ueber tools/dach_veto_fototor.py = dachflaeche_aus_umriss + FOTO-TOR des Veto-Zugs
                fl_rc_ = lauf(B, "bauplan_dachflaeche_foto", [PY, "-u", "-W", "ignore", "-I", "tools/dach_veto_fototor.py", ZR], log, ok=(0, 3, 4))[0] if os.path.exists(dp_) else 3; erg_["dachflaeche_foto_rc"] = fl_rc_
                # 29.11.2026 (BEWEIS PLAN_HANDMODELL_IN_KETTE, Rezept V3): ZELTDACH AUS TRIANGULIERTEN PUNKTEN (tools/dach_punkte.py: 4 Traufecken aus Konturenden vieler Fotos,
                # Gratprofil Strahl x Gratebene, Ueberstand aus Wandkanten -> Block 'punkte_foto' in dach_profil.json). bauteile.dach_aus_profil baut es nur, wenn die Stufe es
                # gewaehlt hat (Rueckprojektion <= Fotoflaeche UND Laser-Hoehenveto gruen); rc 0 gewaehlt, 3 gemessen/nicht gewaehlt, 2 nicht messbar.
                pk_rc_ = lauf(B, "bauplan_dach_punkte", [PY, "-u", "-W", "ignore", "-I", "tools/dach_punkte.py", ZR, "--schreiben", "--bild", os.path.join(Z, "audit", "dach_punkte.jpg")], log, ok=(0, 2, 3))[0] if os.path.exists(dp_) else 2
                erg_["dach_punkte_rc"] = pk_rc_
                if pk_rc_ == 0: fl_rc_ = 0
                # 30.11.2026 (Nutzer "ich dachte das machen wir seit gestern"): TURMKOERPER NACH DEM V3-REZEPT (tools/turm_vektor.py): Massliste aus den Messungen dieser Stufen
                # (Wandebenen wandlage_fotokanten, Umgang z1, Traufecken/Ringe dach_punkte) -> audit/turm_massliste.json. Gueltig = der Generator baut Wand + Traufkasten + Zeltdach
                # als Vektor (dach_bauen.gebaeude_aus_lod2 / bauteile.dach_aus_profil delegieren), LoD2-Grundkoerper wird nicht aufgerufen. rc 3 = Mass fehlt (Fotoauftrag in der
                # Datei, alter Weg bleibt und ist im Quellen-Waechter rot). Vergleich: RCPARK_TURM_ALT=1. Laser/Wolke nur Veto (rot), formen nicht.
                erg_["turm_massliste_rc"] = lauf(B, "bauplan_turm_massliste", [PY, "-u", "-I", "tools/turm_vektor.py", "massliste", ZR, "--ebenen", os.path.join(eb_, "ebenen.json")], log, ok=(0, 2, 3))[0]
                # 06.12.2026 Paket A2: TRAUFBAND IN EINZELKANTEN (tools/traufband_kanten.py, alle registrierten Kameras je Wand, Konsens + Triangulation) -> audit/traufband_kanten.json;
                # bauteile.umgang_aus_json liest daraus Schwellen- und Raehmhoehe je Wand (statt ANNAHME 0,25; ohne Fotokante in der oberen Zonenhaelfte kein Raehm).
                if erg_["turm_massliste_rc"] in (0, 2) and os.path.exists(os.path.join(Z, "audit", "turm_massliste.json")) and os.path.exists(os.path.join(KD, "kam.json")):
                    erg_["traufband_kanten_rc"] = lauf(B, "bauplan_traufband_kanten", [PY, "-u", "-W", "ignore", "-I", "tools/traufband_kanten.py", ZR, "--kam", os.path.join(KD, "kam.json")], log, ok=(0,))[0]
                    # Stirnhoehe/Untersicht der Massliste aus DIESEN Kanten (turm_vektor.stirn_aus_kanten) - Massliste neu, sonst gaelte die Stirn des Vorlaufs
                    if erg_["traufband_kanten_rc"] == 0:
                        erg_["turm_massliste_rc"] = lauf(B, "bauplan_turm_massliste_stirn", [PY, "-u", "-I", "tools/turm_vektor.py", "massliste", ZR, "--ebenen", os.path.join(eb_, "ebenen.json")], log, ok=(0, 2, 3))[0]
                # 10.12.2026 TOR132 Fortsetzung (Kurzkette kurz_20261210_004631: Umgang-Ecken offen, Fotos zeigen vorne Eckquader, niemand erzeugte eck_beleg):
                # FOTOBELEG JE UMGANG-ECKE (tools/umgang_eckbeleg.py): Eckpfeiler-Prisma je Ecke im Vorlauf-STL (objekt.json 'stl', vor dem Bau dieses Laufs) mit dem
                # Erfindungs-Tor abstimmen -> audit/umgang_eckbeleg.json (eck_beleg; bauteile.umgang_aus_json baut den Pfeiler nur bei >= 3 Fotos). rc 3 = kein Urteil (alle offen).
                if os.path.exists(os.path.join(Z, "audit", "umgang_auto.json")):
                    erg_["umgang_eckbeleg_rc"] = lauf(B, "bauplan_umgang_eckbeleg", [PY, "-u", "-W", "ignore", "-I", "tools/umgang_eckbeleg.py", ZR], log, ok=(0, 3), timeout=3600)[0]
                # 28.11.2026 (Nutzer "Das Dach soll so aussehen wie in echt"): DACH ALS WANDBILD je Dachseite (tools/dach_wandbild.py: Abwicklung ueber das gemessene
                # Profil, Median vieler Fotos, Tiefe je Zelle per Sweep -> audit/dach_wandbild/dach_wandbild.json = Bauplan Relief/Ziegelreihen). Nur Messung, baut noch nichts.
                erg_["dach_wandbild_rc"] = lauf(B, "bauplan_dach_wandbild", [PY, "-u", "-W", "ignore", "-I", "tools/dach_wandbild.py", ZR], log, ok=(0, 3))[0] if fl_rc_ in (0, 4) else 3
                t_ks = time.time(); rc_ = lauf(B, "bauplan_koerper_schleife", [PY, "-W", "ignore", "-I", "tools/koerper_schleife.py", ZR, W, "--bild", os.path.join(Z, "audit", "wolke_rest.jpg")] + (["--erst_bauen"] if dach_neu_ else []), log, ok=(0, 3))[0]
                try: k_ = json.load(open(ks_)) if rc_ in (0, 3) and beleg(B, "bauplan_koerper_schleife", [ks_], t_ks, folge="Wolkenkoerper/Abgleich eines frueheren Laufs NICHT verwendet") else {}      # 23.11.2026 AUDIT: Altstand stoesst sonst Bau/Abgleich an
                except Exception: k_ = {}
                erg_.update({n_: k_.get(n_) for n_ in ("wolke_am_modell_vorher", "wolke_am_modell_nachher")}, wolkenkoerper=dict(angenommen=[x_["id"] for x_ in k_.get("angenommen", [])], verworfen=[x_["id"] for x_ in k_.get("verworfen", [])], gemeldet=[f"{x_['id']} {x_['form']}" for x_ in k_.get("gemeldet", [])]))
                # 21.11.2026 (KERNMETHODE, Nutzer: "Form aus Fotos, Wolke nur Lage"): runde Koerper aus den FOTO-UMRISSEN nachmessen (tools/rund_aus_umriss.py, Bildpyramide,
                # Beruehrlinien je Blickrichtung gewichtet) - ersetzt Wolkenradius/-profil (Schwabentor Treppenturm: Wolke r 1,73, Foto 1,585, Handstand 1,555; Traufe 11,25 / 11,57).
                # 24.11.2026: Kranz-/Traufhoehe aus den triangulierten Fotokanten (KD/sweep.npz) bzw. der Wolken-Flaechenmitte statt Silhouette (Auskragungs-Falle L31, 1122 Rundturm)
                rr_ = lauf(B, "bauplan_rund_umriss", [PY, "-u", "-W", "ignore", "-I", "tools/rund_aus_umriss.py", ZR, "--uebernehmen"] + (["--kanten", os.path.join(KD, "sweep.npz")] if os.path.exists(os.path.join(KD, "sweep.npz")) else [])
                           + (["--wolke", W] if os.path.exists(W) else []), log, ok=(0, 3, 4))[0]
                erg_["rund_umriss_rc"] = rr_
                # 23.11.2026 (Kette 1122s: Treppentuermchen hoher Zylinder ohne Dach - Umriss-Stuetze lief bis zum Suchende 13,75, Traufe/Dach nie gefunden): Schaft und DACH
                # als Drehkoerper aus EINSEITIGEN Silhouetten gegen Himmel (tools/rund_aus_huelle.py, Bausteine tools/drehkoerper_aus_fotos.py wie die Laternenhaube)
                rh_ = lauf(B, "bauplan_rund_huelle", [PY, "-u", "-W", "ignore", "-I", "tools/rund_aus_huelle.py", ZR, "--uebernehmen", "--bild", os.path.join(Z, "audit", "rund_huelle.jpg")], log, ok=(0, 3, 4))[0] if rr_ in (0, 4) else 3
                erg_["rund_huelle_rc"] = rh_
                # 17.12.2026 P-W (Treppenturm-Fuss glatt, Klasse "Fuss unter dem Messfenster": rund_aus_umriss misst erst ab kasten[2], schaft_aus_profil zieht den
                # ersten Radius bis z 0): FUSS/ANLAUF/SOCKEL aus den Foto-Silhouetten ab dem Boden (tools/fuss_aus_silhouette.py). Standard MELDEN (Zeile FUSS_FEHLT /
                # FUSS_NICHT_MESSBAR / FUSS_EINSEITIG, audit/fuss_silhouette.json); bauen nur mit RCPARK_FUSS_BAUEN=1 (Echtlauf 004231: Stufe 0,085 m statt des
                # sichtbaren Anlaufs, gepaart nur knapp besser - Fotos zu uneinig, s. Doku/projekt/kanten-messen/fuss_silhouette_1217.md).
                # Runde 2 (17.12.): stetiges Profil + Formfamilie per Kreuzpruefung, Stoermasken, Achs-/Ansichtsversatz; Echtlauf 004231: Zylinder nicht geschlagen,
                # Kandidat gepaart 0,278 -> 0,280 (24 % besser / 27 % schlechter) -> Standard bleibt MELDEN. Auch mit =1 baut die Stufe nur bei bestandenem Bau-Tor.
                fb_ = os.environ.get("RCPARK_FUSS_BAUEN") == "1"
                fs_ = lauf(B, "bauplan_fuss_silhouette", [PY, "-u", "-W", "ignore", "-I", "tools/fuss_aus_silhouette.py", ZR, "--aus", os.path.join(Z, "audit", "fuss_silhouette.json"),
                           "--bild", os.path.join(Z, "audit", "fuss_silhouette.jpg")] + (["--uebernehmen"] if fb_ else []), log, ok=(0, 3, 4, 5))[0] if rr_ in (0, 4) else 3
                erg_["fuss_silhouette_rc"] = fs_
                if fb_ and fs_ == 0: rh_ = 0                                                   # Profil geaendert -> neu bauen (wie rund_huelle)
                # 17.12.2026 P-W (Klasse "Modellboden = eine Ebene": z 0 = rahmen.gelaende fuer das ganze Objekt, Treppenturm-Fuss 0,25-0,3 m ueber dem Boden):
                # tools/gelaende_fuss.py - Fusshoehe je Rundkoerper aus DGM1 + Rahmenversatz (Lage), Fotokante der Kontaktlinie (Beleg), gepaart alt/neu (Bau-Tor);
                # schreibt z_fuss in koerper_auto.json (RCPARK_GELAENDE_FUSS=0: nur melden). rc 0 = Fuss geaendert -> neu bauen, 3 = unveraendert, 4 = ROT zu tief.
                gf_ = lauf(B, "bauplan_gelaende_fuss", [PY, "-u", "-W", "ignore", "-I", "tools/gelaende_fuss.py", ZR, "--aus", os.path.join(Z, "audit", "gelaende_fuss.json"),
                           "--bild", os.path.join(Z, "audit", "gelaende_fuss.jpg"), "--uebernehmen"], log, ok=(0, 2, 3, 4))[0] if rr_ in (0, 4) else 3
                erg_["gelaende_fuss_rc"] = gf_
                if gf_ == 0: rh_ = 0                                                           # Fusshoehe geaendert -> neu bauen
                if k_.get("baulaeufe") or rr_ == 0 or rh_ == 0 or sp_rc_ == 0 or tr_rc_ == 0 or fl_rc_ == 0: bauen(B, "bauen_mit_wolkenkoerpern", a.ziel, log)
                if isinstance(erg_.get("wolke_am_modell_vorher"), int) and isinstance(erg_.get("wolke_am_modell_nachher"), int) and erg_["wolke_am_modell_nachher"] < erg_["wolke_am_modell_vorher"]:
                    notiz(B, "bauplan_wolkenkoerper", False, fehler=f"Wolkenkoerper/Dachprofil verschlechtern den Abgleich ({erg_['wolke_am_modell_vorher']} -> {erg_['wolke_am_modell_nachher']} Wolkenpunkte am Modell) - audit/koerper_auto.json / dach_profil.json pruefen ('angenommen': false setzt sie ausser Kraft)")
            # 02.12.2026 KET51 (Tuer f04 1201e zackig: ebener Wandbild-Umriss als Portal auf dem RUNDEN Treppenturm; V3 baut sie als Vektor im Zylinder): TUEREN AUF
            # RUNDKOERPERN nach dem V3-Rezept (tools/zylinder_oeffnung_mass.py --auto: je Foto Zylinder-Abwicklung, Kanten trianguliert, Mehrheit >= 3 Fotos; Sektor aus
            # Fensterliste + Foto-Kreis, nicht von Hand) -> audit/zylinder_oeffnungen.json; bauteile.zylinder_tuer_spaet baut sie, der ebene Eintrag ('ersetzt') entfaellt.
            # War seit 30.11. Baustein (Teilbau F1 0,25 -> 0,46, V3 0,47), aber KEINE Kettenstufe. rc 3 = keine Tuer auf einem Rundkoerper / keine gueltig (Bericht).
            kz_, fz_ = os.path.join(Z, "audit", "koerper_auto.json"), os.path.join(Z, "audit", "fenster_auto.json"); stl_z_ = os.path.join(ROOT, (json.load(open(ZJ)).get("stl") or "")) if os.path.exists(ZJ) else ""
            zy_ = lauf(B, "bauplan_zylinder_oeffnungen", [PY, "-u", "-W", "ignore", "-I", "tools/zylinder_oeffnung_mass.py", ZJ, "--koerper", kz_, "--auto", fz_, "--stl", stl_z_,
                       "--aus", os.path.join(Z, "audit")], log, ok=(0, 3))[0] if os.path.exists(kz_) and os.path.exists(fz_) and os.path.isfile(stl_z_) else 3
            erg_["zylinder_oeffnungen_rc"] = zy_   # 02.12. Teilbau: stand im Wolken-Block (if W) und lief ohne dichte Wolke nie - braucht keine Wolke
            # 09.12.2026 TOR72 (Treppenturm rund_x2y23z1: Schlitzfenster fehlten im Kettenmodell, Klasse "Baustein ohne Kettenstufe" wie KET51): SCHLITZFENSTER IM
            # RUNDKOERPER - zylinder_oeffnung_mass --art schlitz ohne --az (ganzer Mantel, Schaft aus dem Foto-Profil; je Foto Abwicklung, Ort ab 3 Fotos + 60 % einig)
            # -> audit/zylinder_schlitze.json; bauteile.zylinder_schlitze_spaet baut sie im selben spaeten Schritt wie die Tuer. rc 3 = kein Rundkoerper / kein Schlitz gueltig.
            zs_ = lauf(B, "bauplan_zylinder_schlitze", [PY, "-u", "-W", "ignore", "-I", "tools/zylinder_oeffnung_mass.py", ZJ, "--koerper", kz_, "--art", "schlitz", "--stl", stl_z_,
                       "--aus", os.path.join(Z, "audit")], log, ok=(0, 3))[0] if os.path.exists(kz_) and os.path.isfile(stl_z_) else 3
            erg_["zylinder_schlitze_rc"] = zs_
            # 13.12.2026 KET185/KET184 (Finder stein1212 Fleck 4 fehlt_kante am Treppenturm; seit 28.11. fehlte das Anschlussdach Kegel -> Wand): ANSCHLUSSDACH
            # zwischen Rundkoerper-Dach und Wand aus Fotokanten (tools/anschlussdach_mass.py: Wandanschluss/Traufe/First als Hypothesenkanten gegen Bildgradienten,
            # Kamerawahl automatisch, >= 3 Fotos je Seite, Rueckprojektions-Tor) -> audit/anschlussdach.json; bauteile.anschlussdach_spaet baut es im spaeten Schritt.
            # rc 3 = kein Rundkoerper/keine Wand/Guard, rc 4 = zu wenig Fotos (beides: nichts gebaut, Grund im JSON).
            ad_ = lauf(B, "bauplan_anschlussdach", [PY, "-u", "-W", "ignore", "-I", "tools/anschlussdach_mass.py", ZJ, "--koerper", kz_, "--stl", stl_z_,
                       "--aus", os.path.join(Z, "audit"), "--bild"], log, ok=(0, 3, 4))[0] if os.path.exists(kz_) and os.path.isfile(stl_z_) else 3
            erg_["anschlussdach_rc"] = ad_
            if zy_ == 0 or zs_ == 0 or ad_ == 0: bauen(B, "bauen_mit_zylinder_oeffnungen", a.ziel, log)
            # 27.11.2026 K7 hinter RCPARK_EBENEN_SCHLEIFE=1 (Standard aus): Schichtstapel als Ebenenfinder + Abweichungsschleife, VOR der Schluss-Abweichung (misst dann den Endstand)
            k7_ = ebenen_schleife_stufe(B, ZR, Z, D, fo, KD, eb_, W, a.ziel, log, gp_)
            if k7_ is not None: erg_.update(k7_)
            if os.path.exists(os.path.join(eb_, "ebenen.json")): lauf(B, "bauplan_abweichung", [PY, "-W", "ignore", "-I", "tools/ebenen_abweichung.py", ZR, eb_] + (["--wolke", W] if os.path.exists(W) else []), log)      # Schritt 3: Abweichung Modell gegen Bauplan je Ebene (audit/ebenen_abweichung.json, abweichung_<ebene>.jpg)
            # 24.11.2026 (Hoehensitz-Befund 1122): HOEHEN-ANGLEICH waagerechter Bauteile - jede waagerechte Strukturlinie des GEBAUTEN Modells gegen Wolken-Linien UND
            # triangulierte Fotokanten (Kantenstufe sweep.npz); angeglichen nur, wenn beide Quellen einig sind (tools/hoehen_angleich.py -> audit/hoehen_angleich.json,
            # Generator bauteile.hoehen_aus_json als letzter Bauschritt). rc 0 = Korrektur angenommen -> Neubau; 2 = keine; 3 = keine Kantenpunkte (nur Bericht).
            if os.path.exists(os.path.join(KD, "sweep.npz")):
                rc_ha = lauf(B, "bauplan_hoehen", [PY, "-W", "ignore", "-I", "tools/hoehen_angleich.py", ZR, "--kanten", os.path.join(KD, "sweep.npz"), "--bild", os.path.join(Z, "audit", "hoehen_angleich.jpg")], log, ok=(0, 2, 3))[0]
                erg_["hoehen_angleich_rc"] = rc_ha
                if rc_ha == 0: bauen(B, "bauen_mit_hoehen", a.ziel, log)
            notiz(B, "bauplan", True, **erg_, hinweis="ANSEHEN: audit/innenwaende_auto.jpg (Tiefe je Fassade), audit/oeffnungen_innen.jpg, audit/rueckwand_auto.json; Generator-Belege 'Rueckwand' / 'Innenwand'")
    # --- Ende Stufe 'bauplan' ---
    if _TB and (_TB["seit_bau"] or not _TB["gebaut"]) and os.path.exists(gp_): bauen(B, "bauen_teilbau", a.ziel, log)      # Teilbau: mindestens ein Bau, und nach der letzten gerechneten Stufe
    # 25.11.2026 FOTO-KORREKTOR JE BAUTEIL (tools/bauteil_korrektur.py; PLAN_HANDMODELL_IN_KETTE: die Hand korrigierte das gebaute Bauteil am Foto, die Kette nie):
    # je Massliste-Wert Start = Messwert, Fenster aus der Mess-Unsicherheit, Probe-Bau in Schattenkopie, foto_diff auf Zonenfotos OHNE Tor-Fotos, Annahme nur bei Gewinn
    # auf zurueckgehaltenen Fotos + Tauschtest gruen + Nullkontrolle (vertauschte Posen) ohne Gewinn. rc 0 = angenommen + eingetragen -> Neubau; 2 = keine; 3 = nichts korrigierbar.
    # Default AUS (MIT_BAUTEIL_KORREKTUR=1), bis ein echter Lauf am Bild belegt, dass es nicht schlechter wird (Bestand-Tor + neben_*.jpg).
    if os.environ.get("MIT_BAUTEIL_KORREKTUR") == "1" and dran("bauplan") and os.path.exists(os.path.join(KD, "kam.json")) and not TEILLAUF:
        rc_bk = lauf(B, "bauteil_korrektur", [PY, "-u", "-W", "ignore", "-I", "tools/bauteil_korrektur.py", ZR, "--kam", os.path.join(KD, "kam.json"), "--uebernehmen",
                                              "--aus", os.path.join(D, "bauteil_korrektur")], log, ok=(0, 2, 3), timeout=6 * 3600)[0]
        if rc_bk == 0: bauen(B, "bauen_mit_korrektur", a.ziel, log)
    # 03.12.2026 RUECKRECHNUNG BAUT MASS (tools/rueckrechnung.py, Interview 03.12. abends): je Massliste-Mass (Regex RCPARK_RUECKRECHNUNG_NUR) Wirkprobe p / p + delta
    # am Foto (signierte Kantenmessung im dreiervergleich, Nullniveau je Foto aus Bestand-Zonen), Schritt, erneut messen bis |Korrektur| < 2 SE mit SE <= 8,5 mm;
    # nur KONVERGIERTE Masse in die Massliste (Sicherung *.vor_rueckrechnung), dann Neubau. Nur Zahlen - nie Teile loeschen/hinzufuegen (KET52-Lehre).
    # Default AUS (MIT_RUECKRECHNUNG=1), bis ein echter Lauf am Bild neben Bestand belegt ist (Synthetik R1: tests/synth_3d_befund.py R1).
    if os.environ.get("MIT_RUECKRECHNUNG") == "1" and dran("bauplan") and os.path.exists(os.path.join(KD, "kam.json")) and not TEILLAUF:
        rc_rr = lauf(B, "rueckrechnung", [PY, "-u", "-W", "ignore", "-I", "tools/rueckrechnung.py", "kette", ZR, "--nur", os.environ.get("RCPARK_RUECKRECHNUNG_NUR", r"/(ausladung|tiefe|d_aussen|breite)$"),
                                          "--aus", os.path.join(D, "rueckrechnung"), "--daten", D, "--uebernehmen", "--max-param", os.environ.get("RCPARK_RUECKRECHNUNG_MAX", "5")],
                     log, ok=(0, 2, 3), timeout=6 * 3600)[0]
        if rc_rr == 0: bauen(B, "bauen_mit_rueckrechnung", a.ziel, log)
    # 03.12.2026 Methodenwechsel (PLAN_HANDMODELL_IN_KETTE 'Stand 03.12. 22:00'): FOTOWAHL je Bauteil + SUCHE VOM FOTO AUS (tools/foto_suche.py) - Zone grob,
    # Bauteilkanten in der ganzen Zone in guten Fotos, Triangulation >= 3 Fotos. NUR MESSEN (audit foto_suche/foto_suche.json + Bilder), Massliste unveraendert.
    # Default AUS (MIT_FOTO_SUCHE=1), bis Uebernahme/Tor ueber Rueckrechnung bzw. Bild neben Bestand belegt ist.
    # 04.12.2026 UEBERNAHME (MIT_FOTO_SUCHE_UEBERNAHME=1, Standard AUS bis ein Kettenlauf es abnimmt): foto_suche --uebernehmen schreibt gepruefte Masse
    # (gemessen, >= 3 Fotos, SE <= rueckrechnung.SE_MAX_M, Formklasse) + gestalt_quelle in die Massliste, danach Neubau 'bauen_mit_foto_suche'.
    if os.environ.get("MIT_FOTO_SUCHE") == "1" and dran("bauplan") and os.path.exists(os.path.join(KD, "kam.json")) and not TEILLAUF:
        ueb_fs = os.environ.get("MIT_FOTO_SUCHE_UEBERNAHME") == "1"
        rc_fs = lauf(B, "foto_suche", [PY, "-u", "-W", "ignore", "-I", "tools/foto_suche.py", "kette", ZR, "--nur", os.environ.get("RCPARK_FOTO_SUCHE_NUR", r"/(nische/u[01]|breite|d_aussen|ausladung)$"),
                                "--aus", os.path.join(D, "foto_suche"), "--daten", D, "--bilder", "--max-param", os.environ.get("RCPARK_FOTO_SUCHE_MAX", "8")] + (["--uebernehmen"] if ueb_fs else []),
             log, ok=(0, 2, 3), timeout=2 * 3600)[0]
        if ueb_fs and rc_fs == 0:
            try: n_fs = int(json.load(open(os.path.join(D, "foto_suche", "foto_suche.json"))).get("uebernommen") or 0)
            except Exception as e_: n_fs = 0; print(f"  WARNUNG foto_suche.json unlesbar ({e_}) - kein Neubau", flush=True)
            if n_fs: bauen(B, "bauen_mit_foto_suche", a.ziel, log)
    abnahme_nachholen(B, a.ziel, log)                                   # 21.11.2026: volle Abnahme auf dem Endstand der Zwischenbauten (bauen)
    # 18.11.2026: die Kantenstufe bewertet den LoD2-Klotz VOR den Fassaden (Kaufhaus gk2 F1 0,01 - Fotokanten im Fensterband, der Klotz hat dort keine). Zweite Bewertung am
    # FERTIGEN Modell mit demselben Sweep -> kanten_bericht_fertig.json, audit/kanten3d_fertig.png (Kernmethode: misst, ob Fassaden/Bauplan die Fotokanten treffen).
    if (dran("bauplan") or dran("fassaden")) and os.path.exists(os.path.join(KD, "sweep.npz")) and os.path.exists(AU):
        lauf(B, "kanten_fertig", [PY, "-u", "-I", "tools/kantenstufe.py", ZR, "--ausrichtung", AU_K, "--bilder", FV_K, "--aus", KD, "--nur_bewerten", "--name", "_fertig"], log, ok=(0, 4))
    # 11.12.2026 generisches Fotomass-Tor: alle Punkt-Maesse der V3-Quellen je Foto
    # gegen den tatsaechlichen Bauparameter pruefen; Fotoquellen fehlen => keine Freigabe.
    if dran("bauplan") and not TEILLAUF:
        ml_u = os.path.join(Z, "audit", "uhren_auto.json"); ml_d = os.path.join(Z, "audit", "dach_punkte.json")
        if os.path.exists(ml_u) or os.path.exists(ml_d):
            ml_rc = lauf(B, "bauplan_massliste_tor", [PY, "-u", "-W", "ignore", "-I", "tools/massliste_tor.py", ZJ,
                         "--uhr-json", ml_u, "--dach-json", ml_d, "--aus", os.path.join(Z, "audit", "massliste.json")], log, ok=(0,))[0]
            erg_["massliste_tor_rc"] = ml_rc
        else:
            notiz(B, "bauplan_massliste_tor", True, nicht_anwendbar="keine Punkt-Massquelle Uhr/Dach im ersten Umfang")
    # 15.12.2026 (P-D, klick-sammlung-1215): Nutzer-Peilpunkte der Sammel-Klickseite (versioniert modelle/<obj>/wahlen/klick_peilpunkte.json, Standard AN,
    # tools/nutzer_wahl.py) als dauerhafte Foto-Pruefpunkte: Abstand Modell -> Punkt > tor_meter.METER_TOR = Zeile 'KLICK-PEILPUNKT ... ROT'. rc 3 = keine Wahl.
    if dran("bauplan") and not TEILLAUF:
        lauf(B, "bauplan_klick_peilpunkte", [PY, "-u", "-W", "ignore", "-I", "tools/klick_peilpunkte.py", "pruefen", ZJ, "--aus", os.path.join(Z, "audit", "klick_peilpunkte.json")], log, ok=(0, 3))
    if dran("seiten") and os.path.exists(AU):                           # 16.11.2026 Nutzer (Schwabentor Ostseite): "Er muss doch wissen, dass dort Bilder fehlen und die sich dann holen, notfalls downloaden. Alles muss in die Pipeline."
        # 18.11.2026: dicht/sparse (ENTZERRT, PINHOLE) ans Ende - Nachregistrieren braucht das Modell der Originalbilder zur Datenbank (Kaufhaus gk2i: Absturz nach 90 min)
        fo = os.path.join(D, "fassade"); sp = next((q_ for q_ in (os.path.join(P, "sparse_ba"), os.path.join(P, "sparse", "0"), os.path.join(P, "sfm", "sparse", "0"), os.path.join(P, "sfm", "sparse_dicht"), os.path.join(P, "sfm", "sparse"), os.path.join(P, "dicht", "sparse")) if os.path.exists(os.path.join(q_, "images.bin"))), None); db = next((q_ for q_ in (os.path.join(P, "db.db"), os.path.join(P, "sfm", "db.db")) if os.path.exists(q_)), os.path.join(P, "db.db"))
        try: nfo_s = sum(len(f_.get("fotos") or {}) for f_ in json.load(open(os.path.join(fo, "fassaden.json")))["fassaden"])
        except Exception: nfo_s = -1
        if nfo_s == 0: notiz(B, "seiten", False, fehler="kein Foto auf IRGENDEINER Fassade = Einrichtungsfehler (Kameras/fotos_dir), keine Fotoluecke - Download uebersprungen (16.11.2026: 32 min und 1,8 GB umsonst)")
        elif os.path.exists(os.path.join(fo, "fassaden.json")) and sp and os.path.exists(db):
            nf = len(json.load(open(os.path.join(fo, "fassaden.json")))["fassaden"]); vb = {}
            for i_ in range(nf):                                              # 16.11.2026: Vorbauten/Nischen automatisch (Ebenen-Sweep je Fassade); rc 2 = zu wenige Fotos, rc 4 = nicht belastbar
                t_sw = time.time(); rc_sw = lauf(B, f"vorbauten_f{i_:02d}", [PY, "-W", "ignore", "-I", "tools/fassade_tiefe.py", ZR, fo, str(i_)], log, ok=(0, 2, 4))[0]
                sweep_altstand(B, f"vorbauten_f{i_:02d}", fo, i_, t_sw)
                if rc_sw == 0:
                    vj = os.path.join(fo, f"vorbauten_f{i_:02d}.json"); vb[f"f{i_:02d}"] = len(json.load(open(vj))["kandidaten"]) if os.path.exists(vj) else 0
            notiz(B, "vorbauten", True, kandidaten=vb, hinweis="Vorschlaege mit eigener Messebene (vorbauten_fNN.json, Bild tiefe_fNN.jpg ansehen); noch kein automatischer Bau")
            # 25.11.2026 STAND seiten_luecken (tools/seiten_luecken_stand.py): 1122zb/zd/ze/zf je 68-162 min, immer rc 3, 0-1 neue Kamera, 'kein messbarer Gewinn' bei gleicher
            # Fotoliste/gleichem Buendel. Eingaben + Code-Stand unveraendert und letzter Lauf ohne Gewinn -> Ergebnis des Vorlaufs weiterverwenden (nicht im Teillauf: dort nur Bericht).
            import seiten_luecken_stand as SLS
            sl = os.path.join(Z, "audit", "seiten_luecken.json"); sls_ = os.path.join(D, "seiten_luecken_stand.json"); E_sl = None if TEILLAUF else SLS.eingaben(ZJ, fo, sp, root=ROOT)
            ueb_, grund_sl, S_alt = SLS.entscheiden(sls_, E_sl) if E_sl else (False, "Teillauf", None)
            if not TEILLAUF: print(f"    seiten_luecken: {grund_sl}", flush=True)
            if ueb_:
                with open(log, "a") as L_: L_.write(f"\n=== seiten_luecken  [{time.strftime('%Y-%m-%d %H:%M:%S')}]\n{grund_sl}\n")
                t_sl = time.time(); rc = S_alt.get("_rc", 3); os.makedirs(os.path.dirname(sl), exist_ok=True); __import__("json_sicher").schreiben(sl, dict(S_alt, uebernommen=grund_sl))
                notiz(B, "seiten_luecken", True, uebersprungen=grund_sl, rc_vorlauf=rc)
            else:
                t_sl = time.time(); rc, out = lauf(B, "seiten_luecken", [PY, "-I", "tools/seiten_luecken.py", ZR, fo, "--sparse", sp, "--ref-db", db] + ([] if TEILLAUF else ["--download", "--holen"]), log, ok=(0, 3))   # rc 3 = Wand ohne Foto: freie Quellen laden (Commons, Hochblicke, Openverse), Kandidaten nachregistrieren; im Teillauf nur der Bericht
            S_sl = json.load(open(sl)) if frisch(sl, t_sl) else None; ung = S_sl.get("ungesehen", []) if S_sl else ["?"]
            teil = (S_sl or {}).get("teilweise") or []      # 24.11.2026 (1122x: Ostwand f02 239 m2 ohne Bilddaten, 'keine Wand ganz ungesehen' -> nichts geschah): teilweise ungesehen ueber der Schwelle speist das Nachholen/Wiederholen mit      # 17.11.2026: nach einem Absturz von seiten_luecken galt der Bericht eines frueheren Laufs (oder 'keine Luecke', wenn es keinen gab)
            if ung == ["?"]: notiz(B, "seiten_bericht", False, fehler=f"{sl} wurde nicht neu geschrieben (seiten_luecken rc {rc}) - Luecken UNBEKANNT")
            # 23.11.2026 KETTENLUECKE (Lauf 1122q: 327 nachgeholte Kameras, aber Wandbild/Bau liefen VORHER - nichts davon kam ins Modell): neue BELEGTE Kameras auf einer
            # ungesehenen Wand + messbar mehr Abdeckung -> EINMAL Wandbild/Bauplan/Bau/Tore/seiten-Bericht im selben Lauf wiederholen (tools/seiten_wiederholung.py)
            n_sw = len(B["schritte"])
            wiederholt = bool(((ung and ung != ["?"]) or teil) and not ueb_ and not TEILLAUF and seiten_wiederholen(B, a, ZR, Z, D, fo, sl, t_sl, log, bp))      # True: der Teillauf schrieb Fotoauftrag + 'seiten' mit dem neuen Stand
            if E_sl and not ueb_ and S_sl is not None:                       # Stand fuer den naechsten Lauf: 'kein messbarer Gewinn' = Gewinn-Probe lief ohne Wiederholung und ohne Fehler
                sw_ = [e_ for e_ in B["schritte"][n_sw:] if e_.get("stufe") == "seiten_wiederholung"]
                kg_ = rc in (0, 3) and not wiederholt and bool(sw_) and sw_[-1].get("ok") is True and sw_[-1].get("wiederholt") is False
                SLS.merken(sls_, E_sl, SLS.eingaben(ZJ, fo, sp, root=ROOT), rc, dict(S_sl, _rc=rc), kg_)
            wj = os.path.join(Z, "fotowuensche.json")
            if not wiederholt: lauf(B, "foto_auftrag", [PY, "-W", "ignore", "-I", "tools/foto_auftrag.py", ZR, fo, os.path.join(D, f"fotoauftrag_{a.ziel}.html")] + (["--wunsch", wj] if os.path.exists(wj) else []) + (["--seiten-modelle", os.path.join(P, "sfm", "seiten_modelle.json")] if os.path.isfile(os.path.join(P, "sfm", "seiten_modelle.json")) else []), log)   # 16.11.2026: dem Nutzer zeigen, welche Fotos fehlen (Lageplan, Standorte, markierte Ziele)
            if not wiederholt: notiz(B, "seiten", not ung, ungesehen=ung, teilweise=teil, hinweis=("" if not teil else f"teilweise ungesehen {teil}: Nachholen je Kandidat nur einmal (seiten_nachholen/versucht_kandidaten.json); ohne Gewinn bleibt der Fotoauftrag. ") if not ung else "Nachholen brachte keine belegte Kamera / keinen messbaren Abdeckungsgewinn (Schritt 'seiten_wiederholung'), oder Teillauf-Bericht; bleibt die Wand leer: Kontaktbogen audit/seiten_luecken_kandidaten.jpg ansehen, Kamera aus Modellpunkten + tools/fassade_ein_foto.py (PIPELINE_FASSADEN.md 'Ungesehene Seite')")
        else: notiz(B, "seiten", False, fehler="kein fassaden.json (Stufe fenster) oder kein SfM-Netz/Datenbank")
    if dran("seiten") and not TEILLAUF:                                  # 26.11.2026 Spec Vollautomatik 1b-1d: Abdeckung nach der Registrierung von Zusatzfotos (nur Meldung)
        abdeckung_zusatz(B, ZR, Z, AU, log, json.load(open(ZJ)))
    # 21.11.2026 SACKGASSEN-TOR (Nutzer: "Warum wurde das nicht bemerkt? ... die fliessen nicht in die Kette ein"): der Ebenen-Sweep schrieb vier Tage lang Vorbau-'Vorschlaege',
    # die kein Generator las, und die Stufe stand als 'in Ordnung' im Bericht. Hier je Kettenergebnis: liegt die Datei vor und hat Inhalt, MUSS der Generator (oder das von ihm
    # gerufene Werkzeug) sie verbauen - sonst 'ok: False' mit Namen. Liste der bekannten offenen Uebergaenge: modelle/KETTE_LUECKEN_2026-11-20.md.
    if os.path.exists(gp_) and (dran("bauplan") or dran("fassaden") or dran("seiten")) and not TEILLAUF:      # Teillauf: der aeussere Lauf prueft auf dem Endstand
        gtxt = open(gp_).read(); fk_txt = open(os.path.join(ROOT, "tools", "fassaden_kette.py")).read(); sg_ = []
        def hat(f_, schl_=None):
            if not os.path.exists(f_): return False
            try: j_ = json.load(open(f_)); return bool(j_.get(schl_)) if schl_ else bool(j_)
            except Exception: return os.path.getsize(f_) > 0
        if hat(os.path.join(Z, "audit", "vorbauten_auto.json"), "fassaden") and "vorbauten_aus_json" not in gtxt: sg_.append("audit/vorbauten_auto.json (Vorbauten) - Generator ruft bauteile.vorbauten_aus_json nicht")
        if glob.glob(os.path.join(Z, "relief", "*_mono.npz")) and not ("anbauen" in gtxt and "_mono.npz" in fk_txt): sg_.append("relief/*_mono.npz (Feinrelief) - fassaden_kette.anbauen baut es nicht ein")
        if hat(os.path.join(Z, "audit", "oeffnungen_auto.json")) and "oeffnungen_aus_json" not in gtxt: sg_.append("audit/oeffnungen_auto.json (Boegen/Durchfahrten) - Generator ruft oeffnungen_aus_json nicht")
        if hat(os.path.join(Z, "audit", "uhren_auto.json")) and any(v.get("uhren") for v in json.load(open(os.path.join(Z, "audit", "uhren_auto.json"))).values()) and "uhren_aus_json" not in gtxt: sg_.append("audit/uhren_auto.json (Uhren) - Generator ruft bauteile.uhren_aus_json nicht")
        if hat(os.path.join(Z, "audit", "umgang_auto.json")) and json.load(open(os.path.join(Z, "audit", "umgang_auto.json"))).get("gefunden") and "umgang_aus_json" not in gtxt: sg_.append("audit/umgang_auto.json (Umgang) - Generator ruft bauteile.umgang_aus_json nicht")
        if hat(os.path.join(Z, "audit", "linien_auto.json"), "n_bauteile") and "linien_aus_json" not in gtxt: sg_.append("audit/linien_auto.json (Gesimse/Baender/Balkenkoepfe) - Generator ruft bauteile.linien_aus_json nicht")
        if hat(os.path.join(Z, "audit", "fenster_auto.json")) and "fenster_aus_json" not in gtxt: sg_.append("audit/fenster_auto.json (Fenster) - Generator ruft fenster_aus_json nicht")
        fv_ = glob.glob(os.path.join(D, "fassade", "vorbauten_f*.json"))
        if any(json.load(open(f_)).get("kandidaten") for f_ in fv_) and not os.path.exists(os.path.join(Z, "audit", "vorbauten_auto.json")): sg_.append("fassade/vorbauten_fNN.json mit Kandidaten, aber keine Bauliste (tools/vorbauten_bauplan.py lief nicht)")
        if os.path.exists(W):     # 25.11.2026 Z-NULL-TOR (tools/boden_dgm1.py): Strassenboden der Wolke gegen DGM1; rc 3 = z-Null daneben (1120 lag -0,56 m, Handrahmen v3 -0,32 m, kein Tor sah es)
            lauf(B, "tor_boden_dgm1", [PY, "-I", "tools/boden_dgm1.py", ZR, "--wolke", W], log)     # Bericht audit/boden_dgm1.json -> hand_vergleich (belegter Hoehenbezug)
        ref_hv, fehlt_hv = handstand_referenz(ROOT, a.ziel, ZJ)
        if fehlt_hv: notiz(B, "handstand", False, fehler="HANDSTAND NICHT GEMESSEN: " + fehlt_hv)      # 24.11.2026: 21 Laeufe 1122 ohne Handvergleich, still uebersprungen
        if ref_hv:
            t_hv = time.time(); lauf(B, "hand_vergleich", ["python3", "tools/hand_vergleich.py", ZR], log)
            try:
                hv_ = json.load(open(os.path.join(Z, "audit", "hand_vergleich.json")))
                if os.path.getmtime(os.path.join(Z, "audit", "hand_vergleich.json")) >= t_hv - 1:
                    _HAND[:] = [dict(passt=hv_.get("passt"), gesamt=hv_.get("gesamt"), bauteile={e_["bauteil"]: e_["urteil"] for e_ in hv_.get("bauteile") or []})]
            except Exception: pass
            beleg(B, "hand_vergleich", [os.path.join(Z, "audit", "hand_vergleich.json")], t_hv, altstand_beiseite=True, folge="Altstand beiseite - befundliste/Agenten-Schleife vergleichen NICHT mit dem Handstand-Vergleich eines frueheren Laufs")   # 24.11.2026 AUDIT      # 21.11.2026: Kettenergebnis gegen den frueheren Handstand (audit/hand_vergleich.json)
        notiz(B, "sackgassen", not sg_, offen=sg_, hinweis="Kettenergebnisse ohne Verbraucher im Generator; bekannte, noch nicht verbaute Uebergaenge: modelle/KETTE_LUECKEN_2026-11-20.md")
    W_ANZ = os.path.join(D, "wolke_anzeige", os.path.basename(W))                         # 24.11.2026: Anzeige-Kopie ohne Draehte/Fahnen (tools/wolke_draehte.py)
    if dran("draehte") and os.path.exists(W):
        t_dr = time.time(); wf_ = farbdatei(W); os.makedirs(os.path.join(Z, "audit"), exist_ok=True); os.makedirs(os.path.dirname(W_ANZ), exist_ok=True)
        sp_ = os.path.join(P, "sfm", "sparse", "0"); si_ = os.path.join(os.path.dirname(W_ANZ), "sicht.npz")      # Freiraum-Test: SfM-Beobachtungen durchleuchten Fahnen vor der Wand
        if os.path.exists(si_): os.remove(si_)
        if os.path.isdir(sp_) and os.path.exists(AU): lauf(B, "draehte_sicht", [PYC, "-I", "tools/wolke_draehte.py", si_, "--sicht_export", sp_, AU], log, ok=(0, 5))   # 5 = anderes SfM-Modell
        c_dr = [PY, "-I", "tools/wolke_draehte.py", W, "--aus", os.path.dirname(W_ANZ), "--bericht", os.path.join(Z, "audit", "wolke_draehte.json"),
                "--bild", os.path.join(Z, "audit", "wolke_draehte.jpg")] + (["--farben", wf_] if os.path.exists(wf_) else []) + (["--sicht", si_] if os.path.exists(si_) else [])
        if os.environ.get("RCPARK_DRAEHTE_CACHE") == "1":                    # 29.11.2026 (1129a: 367 s, nur Anzeige): gleiche Wolke/Farben/Sicht + Code-Stand -> Ausgaben zurueck (tools/stufen_cache.py)
            c_dr = __import__("stufen_cache").befehl("draehte_" + a.ziel, c_dr, [W] + ([wf_] if os.path.exists(wf_) else []) + ([si_] if os.path.exists(si_) else []), ["wolke_draehte.py"],
                                                     [W_ANZ] + ([os.path.join(os.path.dirname(W_ANZ), os.path.basename(wf_))] if os.path.exists(wf_) else []) + [os.path.join(Z, "audit", "wolke_draehte.json"), os.path.join(Z, "audit", "wolke_draehte.jpg")], py="python3")
        lauf(B, "draehte", c_dr, log)
        beleg(B, "draehte", [os.path.join(Z, "audit", "wolke_draehte.json"), W_ANZ], t_dr, folge="html zeigt die ungefilterte Wolke (Draehte/Oberleitung sichtbar)")
    if not (os.path.exists(W_ANZ) and os.path.exists(W) and os.path.getmtime(W_ANZ) >= os.path.getmtime(W)): W_ANZ = W   # Kopie fehlt/veraltet -> Original zeigen
    if dran("html"):
        args = [PY, "-I", "tools/modell_3d_html.py", ZR, os.path.join(D, f"{a.ziel}_3d.html")]
        if os.path.exists(W_ANZ): args += ["--wolke", W_ANZ] + (["--farben", farbdatei(W_ANZ)] if os.path.exists(farbdatei(W_ANZ)) else [])
        lauf(B, "html", args, log)
    if dran("vergleich") and a.referenz_wolke and os.path.exists(W):       # 15.11.: in venv-seg (torch/gpu_knn); die Kette selbst laeuft mit System-Python
        code = ("import sys, json, numpy as np; sys.path.insert(0, 'tools'); from gpu_knn import min_abstand; rng = np.random.default_rng(0); "
                "N = np.load(sys.argv[1], mmap_mode='r'); R_ = np.load(sys.argv[2], mmap_mode='r'); "
                "n = np.asarray(N[rng.choice(len(N), min(200000, len(N)), replace=False)], float); r_ = np.asarray(R_[rng.choice(len(R_), min(400000, len(R_)), replace=False)], float); "
                "mr = np.median(r_[:, :2], 0); n = n[np.hypot(*(n[:, :2] - mr).T) < 30]; d = min_abstand(n, r_); "
                "print('VERGLEICH ' + json.dumps(dict(punkte=int(len(d)), median_m=round(float(np.median(d)), 3), anteil_unter_0_5m=round(float((d < 0.5).mean()), 3), p90_m=round(float(np.percentile(d, 90)), 3))))")
        rc, out = lauf(B, "vergleich", [PY, "-I", "-c", code, W, a.referenz_wolke], log)
        try:
            v = json.loads([l for l in out.splitlines() if l.startswith("VERGLEICH ")][-1][10:]); notiz(B, "vergleich_ergebnis", bool(v["median_m"] < 0.5), referenz=a.referenz_wolke, **v)
        except Exception as e: notiz(B, "vergleich_ergebnis", False, fehler=str(e)[:200])
    if dran("druck"):                                                    # 18.11.2026 (Ziel H0-druckbar von null, modelle/ZIEL_PIPELINE_H0.md L1): Bausatz fuer MK4S (Koerper) + Bambu (Platten)
        mk_ = sorted(os.path.relpath(q_, Z) for q_ in glob.glob(os.path.join(Z, "relief", "*_putz.npz")))
        if not mk_: notiz(B, "druck", False, fehler="keine Putzmasken relief/*_putz.npz (Stufe fassaden) - Bausatz braucht sie fuer die Steinplatten; ohne Masken kein Bausatz")
        else:
            rc_, out_ = lauf(B, "druck", ["bash", "tools/bausatz.sh", a.ziel, ",".join(mk_)], log, ok=(0, 3))
            notiz(B, "druck_ergebnis", rc_ == 0, masken=len(mk_), hinweis="rc 3 = Luftinsel/Abbruch (Meldungen im Log); Teile: modelle/stl/<ziel>_teile, Platten: modelle/stl/<ziel>_farbteile")
    abnahme_nachholen(B, a.ziel, log)
    # 04.12.2026 TOR77: FOTO-TOR auf dem END-STL (vorher in der Stufe fototor auf dem Zwischen-STL nach dem ersten 'bauen'); hier ist der letzte Bau + Abnahme fertig,
    # vor neben_details/endmodell_tor/konvergenz (konvergenz_bericht liest audit/foto_diff_<foto>.json). Gleiche Fotos und Dauer wie vorher, nur andere Stelle.
    fototor_endstand(B, ZR, Z, KD, FV, list(_FOTOTOR_WAHL), log)
    # 01.12.2026 FLIESSBAND (RCPARK_FLIESSBAND=1): ENDMODELL-TOR ab hier nebenher (letzter Bau + Abnahme fertig; Spur spurA: liest nichts von neben_details ..
    # quellen_waechter), eingesammelt an der alten Stelle in endmodell_tore. Bedingung == Bedingung von endmodell_tore unten.
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB and os.path.exists(gp_) and os.environ.get("OHNE_ENDMODELL_TOR") != "1":
        fliessband_start(B, "endmodell_tor", ZR, Z, D, log, endmodell_befehl(ZR, D), ok=(0, 2, 5), timeout=3600)
    # 22.11.2026 DETAILANSICHT JE BAUTEIL (0_DURCHBRUCH_AGENTEN_SCHLEIFE.md "Ein Nebenbild reicht nicht"): am festen Nebenbild (Steilblick 113231) wirkten Vordach und
    # Laterne flach/fehlend, das STL hatte beides. Je Bauteil (audit/*_auto.json, vordach_profil, dach_profil laterne/spitze) beste SfM-Kamera -> audit/neben_detail_<bauteil>.jpg
    # + Raster audit/neben_details.jpg. Bericht, kein Tor (rc 3 = kein Bauteil/keine Kamera). CPU-Render, kein GPU-Bedarf.
    if os.path.isdir(os.path.join(Z, "audit")) and os.path.exists(os.path.join(ROOT, json.load(open(ZJ)).get("stl") or "-")) and not TEILLAUF and not (_TB and not _TB["zonen"]):
        t_nd = time.time(); rc_d, _ = lauf(B, "neben_details", [PY, "-W", "ignore", "-I", "tools/neben_details.py", ZR, "--daten", D] + (["--nur", ",".join(_TB["zonen"])] if _TB else []), log, ok=(0, 3))
        try:
            if not KB_frisch(os.path.join(Z, "audit", "neben_details.json"), t_nd): raise FileNotFoundError("nicht in diesem Lauf geschrieben (Stand eines frueheren Laufs)")      # 23.11.2026 AUDIT
            nd_ = json.load(open(os.path.join(Z, "audit", "neben_details.json")))
            notiz(B, "neben_details_ergebnis", rc_d == 0, bauteile=len(nd_.get("bauteile") or []), bilder=sum(1 for b_ in nd_.get("bauteile") or [] if b_.get("bild")),
                  ohne_kamera=[b_["name"] for b_ in nd_.get("bauteile") or [] if not b_.get("bild")],
                  schwach=[b_["name"] for b_ in nd_.get("bauteile") or [] if any(v_.get("schwach") for v_ in b_.get("ansichten") or [])], hinweis="ANSEHEN: audit/neben_details.jpg - Befund je Bauteil erst an der Detailansicht bestaetigen")
        except Exception as e: notiz(B, "neben_details_ergebnis", False, fehler=f"audit/neben_details.json nicht lesbar (rc {rc_d}): {type(e).__name__} {e}"[:240])
    # 24.11.2026 MALPLAN (Nutzer 23.11.: "das Malen ist fuer mich das Kritischste", Doku/projekt/bahn-anlage.md Gestaltung/Malen): Farbzonen je Wand aus dem
    # 1-cm-Wandbild (fassade_fein, sonst fassade) -> audit/malplan.json + malplan_<wand>.jpg + malplan.md. NUR Ausgabe/Bericht, kein Tor, aendert nichts am Modell. CPU, Sekunden.
    _mp_ein = next((q_ for q_ in (os.path.join(D, "fassade_fein"), os.path.join(D, "fassade")) if glob.glob(os.path.join(q_, "ortho_f*.png"))), None)
    if os.environ.get("RCPARK_MIT_AUSGABE") != "1": _mp_ein = None   # 02.12.2026 Nutzer "nur das Noetige, ich will schnelle Loops": malplan (Farbplan/Mischrezepte) ist reine Ausgabe fuer Bemalen/Druck, kein Tor, nichts am Modell -> nur mit RCPARK_MIT_AUSGABE=1
    # 28.11.2026 PARALLELGRUPPE 'ende' (tools/stufen_parallel.py, Schalter RCPARK_STUFEN_PARALLEL=1, Standard AUS): malplan + bestand_tor + konvergenz lesen nur
    # (neben_details.json, STL, objekt.json, Fotos) und schreiben disjunkte Dateien (Graph mit Zeilenbelegen in stufen_parallel.GRAPH) -> nebeneinander. Die Gruppe
    # startet HIER (Stelle von malplan); eine Gruppenstufe, die eine Zwischenstufe des alten Wegs (ende_zwischen: stufigkeit_tor, bestand_diff, freiraum_tor, tauschtest,
    # schwellen_beleg) ueberholen und dabei deren Dateien beruehren wuerde, bleibt an ihrer alten Stelle. _vorab leer (Schalter aus, Kollision, Budget, < 2 Stufen)
    # = alter sequentieller Weg: _st() ruft ende_auftraege() an der ALTEN Stelle auf (gleiche Bedingung, gleicher Befehl, gleiche Startzeit wie vorher).
    # 28.11.2026 (Nachtrag) GRUPPE 'tor' (SP_.ende_gruppen): darf bestand_tor hier nicht mit (ueberholt stufigkeit_tor/bestand_diff), wartet konvergenz und laeuft an der
    # Stelle von bestand_tor NEBEN ihm (ueberholt nur freiraum_tor/tauschtest/schwellen_beleg, Beleg stufen_parallel.GRAPH); ihre Ausgabe wird an ihrer alten Stelle nachgereicht.
    import stufen_parallel as SP_
    _vorab, _ende, _tor_plan = {}, {}, []
    if SP_.an():
        _ende = {A_["name"]: A_ for A_ in ende_auftraege(Z, D, ZJ, ZR, a.ziel, gp_, _mp_ein, os.environ.get("RCPARK_JOB") or time.strftime("lauf_%Y%m%d_%H%M"), TEILLAUF)}
        _gr, _tor, _uh = SP_.ende_gruppen(list(_ende.values()), ende_zwischen(Z, D, ZJ, a.ziel, TEILLAUF)); _tor_plan = [x_["name"] for x_ in _tor]
        if _uh: notiz(B, "parallel_ende_ueberholt", True, hinweis="Gruppenstufe bleibt an alter Stelle (wuerde eine Zwischenstufe ueberholen) bzw. wartet auf Gruppe 'tor'", gruende=_uh[:8])
        _vorab = SP_.ausfuehren(B, "ende", _gr, log, lauf, notiz, _ABSCHLUSS)
    _fb_kv = {}                                                           # 01.12.2026 FLIESSBAND: Auftrag der nebenher laufenden konvergenz
    def _st(name):                                                        # -> (Start, (rc, Ausgabe), Auftrag) aus der Parallelgruppe, (alter Weg) jetzt nacheinander, oder None
        if name in _fb_kv:
            r_ = _FB.einsammeln(B, log, name, notiz)
            if r_: return r_[0], r_[1], _fb_kv[name]
        if name in _vorab:
            if len(_vorab[name]) > 3: SP_.nachreichen(B, log, _vorab[name][3])     # Gruppe 'tor': Ausgabe an der alten Stelle
            return _vorab[name][2], _vorab[name][:2], _ende[name]
        A_ = {x_["name"]: x_ for x_ in ende_auftraege(Z, D, ZJ, ZR, a.ziel, gp_, _mp_ein, os.environ.get("RCPARK_JOB") or time.strftime("lauf_%Y%m%d_%H%M"), TEILLAUF)}.get(name)
        if A_ is None: return None
        t_ = time.time(); return t_, lauf(B, name, A_["cmd"], log, ok=A_["ok"], timeout=A_.get("timeout")), A_
    _r = _st("malplan")
    if _r:
        t_mp, (rc_mp, _), _ = _r
        try:
            if not KB_frisch(os.path.join(Z, "audit", "malplan.json"), t_mp): raise FileNotFoundError("nicht in diesem Lauf geschrieben (Stand eines frueheren Laufs)")
            mp_ = json.load(open(os.path.join(Z, "audit", "malplan.json")))
            notiz(B, "malplan_ergebnis", rc_mp == 0, waende=len(mp_.get("waende") or []), zonen={w_["wand"]: [f"{z_['material']} {z_['hex']} {round(100 * z_['anteil'])}%" for z_ in w_["zonen"]] for w_ in mp_.get("waende") or []},
                  gebaeude={m_: f"{g_['hex']} -> {g_['mischung']['text']}" for m_, g_ in (mp_.get("gebaeude") or {}).items()}, hinweis="ANSEHEN: audit/malplan_<wand>.jpg; Anleitung audit/malplan.md (Material = Farbregel-ANNAHME)")
        except Exception as e: notiz(B, "malplan_ergebnis", False, fehler=f"audit/malplan.json nicht lesbar (rc {rc_mp}): {type(e).__name__} {e}"[:240])
    # 24.11.2026 BESTAND-TOR (HART, Nutzer: "wir hatten mal so einen geilen Stand und du machst KI-Muell" / "sichere das hart ab!"; Rueckfall 1122z-zc Galerie als
    # Treppenkloetze lief an allen Toren vorbei): Foto-F1 je erkannter Bauteilzone des End-STL gegen den BESTEN bisherigen Stand (modelle/<objekt>/bestand/bestand.json,
    # tools/bestand_tor.py; Schwelle = Rauschen der gepaarten Fotodifferenz). Rueckschritt: Zeile "BESTAND RUECKSCHRITT: <zone> F1 alt->neu" im Log und in der
    # Ergebniszeile, die Kette laeuft weiter und endet mit rc 6; tools/merge_sperre.sh (ketten_probelauf, Skill kette-schleife Schritt 5) sperrt dann den Merge.
    # 25.11.2026 STUFIGKEITS-TOR (Nutzer HART: "Lerne generell - IN DER KETTE - nichts manuell"; ERKENNTNISSE 25.11. Hoehenfeld als Gestalt zum DRITTEN Mal - Uhr
    # verpixelt, Galerie/Vordach Treppenkloetze): je Bauteilzone Dreiecke, schraege Zellflanken, Ecken/m, Zelle gegen Fototoleranz (tools/stufigkeit_tor.py, CPU);
    # ROT = stufiger als der Bestand (gepaart ueber Kacheln, Schwelle aus Rauschen) oder stufiger als die Fototoleranz -> Zeile "STUFIGKEIT ROT: <zone> ...", rc 6,
    # tools/merge_sperre.sh sperrt. VOR dem Bestand-Tor; kein Abschalter, fehlt der Bericht = NICHT GEMESSEN = rot.
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:
        t_st = time.time(); rc_st, _ = lauf(B, "stufigkeit_tor", [PY, "-W", "ignore", "-I", "tools/stufigkeit_tor.py", ZR, "--daten", D], log, ok=(0, 7), timeout=1800)
        stufigkeit_urteil(B, rc_st, os.path.join(Z, "audit", "stufigkeit_tor.json"), t_st, _STUFIG_RS)
    # 25.11.2026 GUT-GEGEN-SCHLECHT-DIFF (modelle/ERKENNTNISSE.md 'Dokumentierte Ursache war falsch': Galerie 1122 schlechter als 1120, die echte Ursache - 52 statt 30
    # Kameras hinter der Vorbau-Ebene, Frontpunkte 14 044 statt 40 902, Konsolen 5 statt 6 - zeigte erst der Vergleich derselben Messgroessen): je Ebene/Vorbau Eingang +
    # Masse gegen den Bestand (tools/bestand_tor.py --nur_eingang, CPU, Sekunden) -> audit/bestand_diff.json + Zeile 'schlechter als Bestand: ...'. Fehlt eine Groesse mit
    # Bestwert = NICHT GEMESSEN = rot. Das volle Bestand-Tor (unten) nimmt dieselben Zeilen in 'rueckschritt' auf (merge_sperre); laeuft es nicht, zaehlen sie hier.
    _bt_laeuft = os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and os.path.exists(gp_) and os.environ.get("OHNE_BESTAND_TOR") != "1" and not (_TB and not _TB["zonen"])
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:
        t_bd = time.time(); rc_bd, _ = lauf(B, "bestand_diff", [PY, "-W", "ignore", "-I", "tools/bestand_tor.py", ZR, "--daten", D, "--nur_eingang"], log, ok=(0, 2, 5), timeout=600)
        try:
            if not KB_frisch(os.path.join(Z, "audit", "bestand_diff.json"), t_bd): raise FileNotFoundError("audit/bestand_diff.json nicht in diesem Lauf geschrieben")
            bd_ = json.load(open(os.path.join(Z, "audit", "bestand_diff.json"))); rot_bd = bd_.get("rot") or []
            if rot_bd and not _bt_laeuft: _BESTAND_RS.extend(r_ for r_ in rot_bd if r_ not in _BESTAND_RS)
            notiz(B, "bestand_diff_ergebnis", not rot_bd or _bt_laeuft, zeile=bd_.get("zeile"), rot=rot_bd, hinweis="ANSEHEN: audit/bestand_diff.json - Ursache steht in der Zeile 'schlechter als Bestand'",
                  **({"fehler": bd_.get("zeile") or "; ".join(rot_bd)} if rot_bd and not _bt_laeuft else {}))
        except Exception as e: notiz(B, "bestand_diff_ergebnis", False, fehler=f"BESTAND-DIFF NICHT GEMESSEN: {type(e).__name__} {e} (bestand_tor --nur_eingang rc {rc_bd})"[:300])
    if _tor_plan and not (set(_tor_plan) & set(_vorab)):               # Gruppe 'tor' an der alten Stelle von bestand_tor (Bedingungen/Befehle frisch wie im alten Weg)
        _f = {A_["name"]: A_ for A_ in ende_auftraege(Z, D, ZJ, ZR, a.ziel, gp_, _mp_ein, os.environ.get("RCPARK_JOB") or time.strftime("lauf_%Y%m%d_%H%M"), TEILLAUF) if A_["name"] in _tor_plan}
        if all(n_ in _f for n_ in _tor_plan):
            _ende.update(_f); _vorab.update(SP_.ausfuehren(B, "tor", [_ende[n_] for n_ in _tor_plan], log, lauf, notiz, _ABSCHLUSS, zurueck=("konvergenz",)))
    _r = _st("bestand_tor") if (_bt_laeuft or "bestand_tor" in _vorab) else None      # _bt_laeuft == Bedingung in ende_auftraege (Test I)
    if _r:
        t_bt, (rc_bt, _), _ = _r
        bestand_rueckschritt(B, rc_bt, os.path.join(Z, "audit", "bestand_tor.json"), t_bt, _BESTAND_RS)
    # 01.12.2026 FLIESSBAND (RCPARK_FLIESSBAND=1): KONVERGENZ ab hier nebenher (nach neben_details [bedingt gelesen, konvergenz.py:673] und nach bestand_tor
    # [VRAM 5055 + 4439 > 6500]); Ausgaben in den Schnappschuss, eingesammelt an der alten Stelle (_st). Bedingung == Bedingung der konvergenz unten.
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB and not _vorab and _FB.endtor_vorziehen():
        A_fb = {x_["name"]: x_ for x_ in ende_auftraege(Z, D, ZJ, ZR, a.ziel, gp_, _mp_ein, os.environ.get("RCPARK_JOB") or time.strftime("lauf_%Y%m%d_%H%M"), TEILLAUF)}.get("konvergenz")
        if A_fb and fliessband_start(B, "konvergenz", ZR, Z, D, log, A_fb["cmd"], ok=A_fb["ok"], timeout=A_fb.get("timeout")): _fb_kv["konvergenz"] = A_fb
    # 25.11.2026 FREIRAUM-TOR je Bauteil (Befund 1122zd: Fremdquader am Vorbau, glatt = kaum Kanten, kein F1-Tor sieht ihn; tools/freiraum_tor.py, CPU): Flaechenproben je
    # Bauteilzone gegen die Tiefenkarten (dicht/stereo/depth_maps) - durchschauen >= 3 unabhaengige Kameragruppen das Bauteil (Marge aus der Kartenstreuung), Zeile
    # "FREIRAUM ROT: <bauteil> ..." + Bild audit/freiraum_<bauteil>.jpg, merge_sperre sperrt; fehlendes Volumen nur Meldung. KEIN URTEIL (rc 2) = rote Notiz, nie still.
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:
        t_fr = time.time(); rc_fr, _ = lauf(B, "freiraum_tor", [PY, "-W", "ignore", "-I", "tools/freiraum_tor.py", ZR, "--daten", D], log, ok=(0, 2, 7), timeout=3600)
        try:
            if not KB_frisch(os.path.join(Z, "audit", "freiraum_tor.json"), t_fr): raise FileNotFoundError("audit/freiraum_tor.json nicht in diesem Lauf geschrieben")
            fr_ = json.load(open(os.path.join(Z, "audit", "freiraum_tor.json"))); rot_fr = fr_.get("rot") or []
            for r_ in rot_fr: print("FREIRAUM ROT: " + r_, flush=True)
            notiz(B, "freiraum_tor_ergebnis", fr_.get("urteil") == "gruen", urteil=fr_.get("urteil"), bilder=fr_.get("bilder"), fehlvolumen=[(e_.get("mitte"), (e_.get("naechste_zone") or {}).get("zone")) for e_ in (fr_.get("fehlvolumen") or [])[:8]],
                  hinweis="ANSEHEN: audit/freiraum_<bauteil>.jpg (rot = Kameras sehen hindurch); fehlvolumen = nur Meldung", **(rot_voll("FREIRAUM ROT", rot_fr) if rot_fr else
                  dict(rot=[], fehler="FREIRAUM KEIN URTEIL: " + str(fr_.get("kein_urteil"))) if fr_.get("urteil") != "gruen" else dict(rot=[])))
        except Exception as e: notiz(B, "freiraum_tor_ergebnis", False, fehler=f"FREIRAUM NICHT GEMESSEN: {type(e).__name__} {e} (rc {rc_fr})"[:300])
    # 25.11.2026 TAUSCHTEST-TOR (modelle/ERKENNTNISSE.md 'Zirkulaere Messung dreimal an einem Tag'; Nutzer: "Lerne generell - IN DER KETTE - nichts manuell"): jede
    # registrierte Messstufe, die ein Vormodell/Zwischenmodell derselben Kette oder ihre eigene Schwelle liest (tools/tauschtest.py MESS_STUFEN, Beleg Datei:Zeile), muss eine
    # Gegenprobe tragen (Eingabe getauscht/weggelassen, Fotohaelften). Abweichung > Fototoleranz oder fehlende Gegenprobe ('NICHT GEMESSEN') = ROT (Lauf rc 4, merge_sperre);
    # Stufen ohne Tauschtest stehen IMMER in audit/tauschtest.json 'ohne_tauschtest' und im Bericht.
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:
        t_tt = time.time(); rc_tt, _ = lauf(B, "tauschtest", [PY, "-W", "ignore", "-I", "tools/tauschtest.py", ZR, "--bericht", bp, "--ab-schritt", str(n_start)], log, ok=(0, 5), timeout=300)
        try:
            if not KB_frisch(os.path.join(Z, "audit", "tauschtest.json"), t_tt): raise FileNotFoundError("audit/tauschtest.json nicht in diesem Lauf geschrieben")
            tt_ = json.load(open(os.path.join(Z, "audit", "tauschtest.json")))
            notiz(B, "tauschtest_ergebnis", not tt_.get("rot"), **rot_voll("TAUSCHTEST ROT", tt_.get("rot")), warnung=(tt_.get("warnung") or [])[:12], ohne_tauschtest=[o_["stufe"] for o_ in tt_.get("ohne_tauschtest") or []],
                  hinweis="audit/tauschtest.json: rot = Messung haengt an Vormodell/Schwelle (oder Gegenprobe fehlt); ohne_tauschtest = Stufen, die eine Gegenprobe brauchen")
        except Exception as e: notiz(B, "tauschtest_ergebnis", False, fehler=f"TAUSCHTEST NICHT GEMESSEN: {type(e).__name__} {e} (rc {rc_tt})"[:300])
    # 25.11.2026 SCHWELLEN-TOR (Nutzer HART: "Beweise, dass alles automatisch." "Alle Masse aus Fotos."; tools/schwellen_beleg.py): jede NEUE feste Zahl im Modulkopf
    # von tools/*.py braucht Klasse A/B/C + Beleg (tools/schwellen_register.json); neue C-Schwelle (Wirkung auf die Gestalt) ohne Herleitung = ROT (Lauf rc 4).
    # Die Stufen melden je Herleitung einen Block 'schwellen_herleitung' (Fallback auf die feste Zahl = ANNAHME) -> audit/schwellen_beleg.json + Zeile im Ergebnis.
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:
        t_sb = time.time(); rc_sb, _ = lauf(B, "schwellen_beleg", [sys.executable, "-I", "tools/schwellen_beleg.py", ZR, "--seit", str(t_lauf)], log, ok=(0, 5), timeout=300)
        try:
            if not KB_frisch(os.path.join(Z, "audit", "schwellen_beleg.json"), t_sb): raise FileNotFoundError("audit/schwellen_beleg.json nicht in diesem Lauf geschrieben")
            sb_ = json.load(open(os.path.join(Z, "audit", "schwellen_beleg.json"))); B["schwellen_zeile"] = sb_.get("zeile")
            notiz(B, "schwellen_beleg_ergebnis", not sb_.get("rot"), zeile=sb_.get("zeile"), **rot_voll("SCHWELLEN ROT", sb_.get("rot")),
                  annahme=[f"{e_.get('datei')}: {e_.get('name')} {e_.get('quelle')}"[:160] for e_ in ((sb_.get("lauf") or {}).get("annahme") or [])[:12]],
                  hinweis="audit/schwellen_beleg.json: neue feste Schwellen mit Klasse/Beleg; 'annahme' = Stufe nahm die feste Zahl statt der Herleitung")
        except Exception as e: B["schwellen_zeile"] = None; notiz(B, "schwellen_beleg_ergebnis", False, fehler=f"SCHWELLEN-BELEG NICHT GEMESSEN: {type(e).__name__} {e} (rc {rc_sb})"[:300])
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB and os.path.exists(gp_) and os.environ.get("OHNE_ENDMODELL_TOR") != "1":
        endmodell_tore(B, ZR, Z, D, log)                                 # 28.11.2026: Quellen-Waechter + Foto-F1 je Modellzone am FERTIGEN Modell (nach dem letzten Bau)
    # 24.11.2026 KONVERGENZ (Nutzer: "Augenmass ist doof"): FESTER Fotosatz je Seite (audit/konvergenz_fotosatz.json, einmal gewaehlt) + feste Bauteil-Kameras
    # aus neben_details -> grobes F1 (foto_diff_batch auf das End-STL, Ausgabe <daten>/konvergenz/<lauf>) und feines F1 je Bauteil (teil_fotoform f1_fein) ->
    # Zeile audit/konvergenz.jsonl + audit/konvergenz.png; Status je Seite steigt / PLATEAU (Methode erschoepft, mit Restfehler-Ort) / kein Beleg. Bericht, kein Tor.
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:     # == Bedingung von konvergenz in ende_auftraege (Test I)
        try:
            # 25.11.2026 (tools/wiederholstreuung.py): Urteil je Bauteil nur ueber k x Streuung; grobes F1 nur, wenn es gegen seine Nullkontrolle traegt
            # (Schalter KONVERGENZ_GROB=auto|an|aus, Standard auto). EINE Zeile 'KONVERGENZ: ...' + grob-Ergebnis in der Ergebniszeile des Laufs.
            B["konvergenz_zeile"] = dict(ab=n_start, zeile="KONVERGENZ NICHT GEMESSEN")
            t_kv, (rc_kv, _), A_kv = _st("konvergenz"); lid_ = A_kv["lid"]
            zl_ = open(os.path.join(Z, "audit", "konvergenz.jsonl")).read().splitlines()[-1] if KB_frisch(os.path.join(Z, "audit", "konvergenz.jsonl"), t_kv) else None
            if zl_ is None: raise FileNotFoundError("audit/konvergenz.jsonl nicht in diesem Lauf geschrieben")
            kv_ = json.loads(zl_)
            B["konvergenz_zeile"] = dict(ab=n_start, zeile=(kv_.get("konvergenz_zeile") or "KONVERGENZ: keine Bauteilzeile (konvergenz.py zu alt?)")
                                         + (f" (gegen {kv_['konvergenz_vorlauf']})" if kv_.get("konvergenz_vorlauf") else "") + (f"; {kv_['grob_zeile']}" if kv_.get("grob_zeile") else ""))
            notiz(B, "konvergenz_ergebnis", True, lauf=lid_, seiten={e_["name"]: f"grob {e_.get('f1')} fein {e_.get('f1_fein')} -> {e_.get('status')}"
                                                                     + (f"; Wolke {e_.get('f1_wolke')} vs Modell {e_.get('f1_modell_gleich')} verlust {e_.get('verlust')} -> {e_['status_wolke']}" if e_.get("status_wolke") else "")
                                                                     for e_ in kv_["seiten"].values()},
                  konvergenz_zeile=B["konvergenz_zeile"]["zeile"],
                  hinweis="ANSEHEN: audit/konvergenz.png; PLATEAU = Methode erschoepft -> restfehler in audit/konvergenz.jsonl zeigt, wo neu ansetzen; "
                          "status_wolke: 'Modellierung verliert' = Wolke traegt mehr als das Modell (Modellstufe verbessern), 'Daten fehlen' = Fotos/SfM nachholen")
        except Exception as e:
            B["konvergenz_zeile"] = dict(ab=n_start, zeile=f"KONVERGENZ NICHT GEMESSEN ({type(e).__name__})")
            notiz(B, "konvergenz_ergebnis", True, hinweis=f"Konvergenzmessung ohne Ergebnis (kein Kettenfehler): {type(e).__name__} {e}"[:240])
    # 24.11.2026 LAUFZEIT-BERICHT (modelle/ERKENNTNISSE.md 24.11.: Doppel-Fusion 470 + 450 s, 6 volle Bauten 38 min blieben unbemerkt): Laufzeit je Stufenfamilie
    # aus gesamtkette.log ab diesem Lauf, Vorlauf = frueherer Abschnitt derselben Datei, Fusionen der SfM-Stufe aus pipe/pipeline.log -> audit/laufzeit.json. Bericht, kein Tor.
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:
        try:
            _lz = [PY, "-I", "tools/laufzeit_bericht.py", log, "--aus", os.path.join(Z, "audit", "laufzeit.json"), "--ab-zeile", str(log_ab)]
            if os.environ.get("RCPARK_JOB"): _lz += ["--unterlog", os.path.join(D, "pipe", "pipeline.log"), "--job", os.environ["RCPARK_JOB"]]
            _lz += ["--bericht", bp, "--ab-schritt", str(n_start)] + (["--auslastung", AUSL] if os.path.exists(AUSL) else [])      # 28.11.2026: Wandzeit/Parallelgruppen, Auslastung, Kosten, Regression
            lauf(B, "laufzeit", _lz, log, ok=(0,), timeout=300)
            _lzj = json.load(open(os.path.join(Z, "audit", "laufzeit.json")))
            notiz(B, "laufzeit_ergebnis", True, summe_min=_lzj.get("summe_min"), wand_min=_lzj.get("wand_min"), hinweise=(_lzj.get("hinweise") or [])[:8],
                  auslastung={k_: (_lzj.get("auslastung") or {}).get(k_) for k_ in ("kerne_mittel", "gpu_mittel", "leerlauf_anteil", "kern_stunden", "gpu_stunden")},
                  top5=[f"{s_['stufe']} {round(s_['sekunden'] / 60, 1)} min - parallel: {s_['parallelisierbar'][:80]}" for s_ in _lzj.get("top5") or []],
                  parallel_schaetzung=_lzj.get("parallel_schaetzung"), parallel_gemessen=_lzj.get("parallel_gemessen"),
                  hinweis="DOPPELARBEIT/WIEDERHOLUNG/GEWACHSEN/REGRESSION = Beschleunigungs-Befund fuer die Agenten-Schleife (nur Hinweis, kein Abbruch)")
        except Exception as e: notiz(B, "laufzeit_ergebnis", True, hinweis=f"Laufzeit-Bericht ohne Ergebnis (kein Kettenfehler): {type(e).__name__} {e}"[:240])
    # 22.11.2026 BEFUNDLISTE (Agenten-Schleife automatisch, 0_DURCHBRUCH_AGENTEN_SCHLEIFE.md): nach allen Toren und der letzten Abnahme (neben_*.jpg sind frisch) die
    # sichtbaren Fehler maschinenlesbar -> audit/befunde.json + Ausschnitte audit/befunde/bNN.jpg (Foto | Modell). Bericht, kein Tor (ok auch mit Befunden).
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:
        t_bf = time.time(); rc_b, _ = lauf(B, "befundliste", [PY, "-W", "ignore", "-I", "tools/befundliste.py", ZR, "--daten", D, "--bericht", bp, "--ab-schritt", str(n_start), "--log", log, "--ab-zeile", str(log_ab)], log, ok=(0, 3))
        try:
            if not KB_frisch(os.path.join(Z, "audit", "befunde.json"), t_bf): raise FileNotFoundError("nicht in diesem Lauf geschrieben - die Agenten-Schleife wuerde Befunde eines frueheren Laufs abarbeiten")      # 23.11.2026 AUDIT
            bf_ = json.load(open(os.path.join(Z, "audit", "befunde.json"))); top_ = [b_ for b_ in bf_["befunde"] if b_["stufe"] == "FEHLER"][:5]
            notiz(B, "befundliste_ergebnis", True, zusammenfassung=bf_.get("zusammenfassung"), ohne_fotos=bf_.get("ohne_fotos"),
                  oben=[f"{b_['id']} {b_['art']} {(b_.get('ort') or {}).get('fassade') or ''} {(b_.get('ort') or {}).get('bauteil') or ''} -> {(b_.get('vorschlag') or {}).get('werkzeug', '')[:60]}" for b_ in top_],
                  hinweis="ANSEHEN: audit/befunde/bNN.jpg; je Befund ein Agent (Skill kette-schleife)")
        except Exception as e: notiz(B, "befundliste_ergebnis", False, fehler=f"audit/befunde.json nicht lesbar (befundliste rc {rc_b}): {type(e).__name__} {e}"[:240])
    # 10.12.2026 M1d (Nutzer-JA 10.12.): KAMERA-BEWERTUNG ALS KETTENSTUFE. tools/kamera_kanten_guete.py rendert das FERTIGE Modell in jede Kamera und misst die Pose
    # gegen die Fotokanten -> audit/kamera_kanten_guete.json (Pose-Kennung je Kamera, stl_sha1). Leser: fotokanten_tor.kameras_waehlen (Klasse fehlt/'grob' +
    # kanten_gut -> zugelassen) im Finder und im Bestenliste-Tor unten. Lage: nach der letzten Baustufe (braucht das STL), vor den Verbrauchern. Teilbau/Kurzkette
    # ruft sie selbst (kurzkette.kanten_guete_kurz). Fehlgeschlagen/anderes STL -> Datei wird zu *.veraltet umbenannt (Verbraucher: Auswahl wie vor M1, laut).
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB and os.environ.get("RCPARK_KANTEN_GUETE", "1") != "0":
        import kamera_kanten_guete as KKG_
        _kgj = os.path.join(Z, "audit", "kamera_kanten_guete.json"); _stl_kg = os.path.join(ROOT, json.load(open(ZJ)).get("stl") or os.path.join("modelle", "stl", f"{a.ziel}_1-87.stl"))
        _kga, _kgz = KKG_.geraet_args(os.environ); print(f"    {_kgz}", flush=True); t_kg = time.time()
        rc_kg, _ = lauf(B, "kamera_kanten_guete", [PY, "-W", "ignore", "-I", "tools/kamera_kanten_guete.py", ZJ, "--stl", _stl_kg, "--aus", _kgj] + _kga, log, ok=(0,), timeout=3600)
        _kgok, _kggrund = KKG_.frisch(_kgj, _stl_kg, t_kg)
        if rc_kg == 0 and _kgok:
            _kgd = json.load(open(_kgj)); notiz(B, "kamera_kanten_guete_ergebnis", True, n=_kgd.get("n"), zaehlung=_kgd.get("zaehlung"), geraet=_kgz)
        else:
            if os.path.exists(_kgj): os.replace(_kgj, _kgj + ".veraltet")
            notiz(B, "kamera_kanten_guete_ergebnis", False, fehler=f"KANTENBELEG NICHT GELAUFEN (rc {rc_kg}, {_kggrund}) - Finder/Bestenliste waehlen Kameras wie vor M1 (nur SfM-gut)")
    # 30.11.2026 ABWEICHUNGSFINDER (Nutzer: "automatisch erkennen, die Methode aendern"): OHNE Zonen und OHNE Bezugsmodell je SfM-Foto das fertige Modell rendern,
    # Abweichungsflecken (Kante fehlt/zu viel, Umriss am Himmel fehlt/zu viel, Farb-/Materialgrenzen) in 3D verorten, ueber >= 3 Fotos buendeln, nach Schwere
    # sortieren -> <daten>/abweichungen/kette/{abweichungen.json, bilder/bNNN.jpg, uebersicht*.jpg} + Kopie audit/abweichungen.json. Hinweis, kein Tor.
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB and os.environ.get("RCPARK_ABWEICHUNGSFINDER", "an") != "aus":
        t_af = time.time(); _afd = os.path.join(D, "abweichungen"); _stl_af = os.path.join(ROOT, json.load(open(ZJ)).get("stl") or os.path.join("modelle", "stl", f"{a.ziel}_1-87.stl"))
        rc_af, _ = lauf(B, "abweichungsfinder", [PY, "-W", "ignore", "-I", "tools/abweichungsfinder.py", ZJ, "--stl", _stl_af, "--name", "kette",
                                                 "--aus", _afd, "--kameras", "0"], log, ok=(0, 2), timeout=5400)
        try:
            _afj = os.path.join(_afd, "kette", "abweichungen.json")
            if not KB_frisch(_afj, t_af): raise FileNotFoundError("nicht in diesem Lauf geschrieben")
            if rc_af != 0: raise ValueError(f"Finder rc {rc_af}")
            with open(_afj, "rb") as f_:
                _afinhalt = f_.read()
            af_ = json.loads(_afinhalt)
            notiz(B, "abweichungsfinder_ergebnis", True, anzahl=af_.get("anzahl"), fotos=af_.get("fotos_gemessen"),
                  oben=[f"#{b_['id']} {b_['art']} {b_['seite']} z{b_['mitte'][2]} S {b_['schwere']} ({b_['n_fotos']}/{b_['n_sichtbar']} Fotos)" for b_ in af_["befunde"][:8]],
                  hinweis=f"ANSEHEN: {_afd}/kette/uebersicht.jpg und bilder/bNNN.jpg; je echter Befund ein Agent (Skill kette-schleife)")
            with open(os.path.join(Z, "audit", "abweichungen.json"), "wb") as f_:
                f_.write(_afinhalt)
            print(f"ABWEICHUNGSFINDER AUDIT SHA256 {__import__('hashlib').sha256(_afinhalt).hexdigest()}", flush=True)
        except Exception as e: notiz(B, "abweichungsfinder_ergebnis", False, fehler=f"abweichungen.json fehlt (abweichungsfinder rc {rc_af}): {type(e).__name__} {e}"[:240])
        # 11.12.2026 MM79 (P-J): TIEFENPROBE JE KANTENFLECK nach dem Finder (tools/tiefenprobe_flecken.py nachprobe, Nahkameras, Rauschband). NUR Arbeitsliste:
        # Eingabe audit/abweichungen.json (dieses Laufs, frisch) + STL; Ausgabe <daten>/tiefenprobe und die KOPIE audit/tiefenprobe/abweichungen_tiefenprobe.json
        # (abweichung_bilanz.tiefenprobe_pfad; Frische per liste_sha1). Finder-Liste, Schwere, finder_version unveraendert. RCPARK_TIEFENPROBE_FLECKEN=aus schaltet ab.
        _afa = os.path.join(Z, "audit", "abweichungen.json")
        if os.environ.get("RCPARK_TIEFENPROBE_FLECKEN", "an") != "aus" and rc_af == 0 and KB_frisch(_afa, t_af):
            import abweichung_bilanz as AB_
            _tpd = os.path.join(D, "tiefenprobe"); _tpk = os.path.join(_tpd, "abweichungen_tiefenprobe.json"); _tpz = AB_.tiefenprobe_pfad(_afa)
            rc_tp, _ = lauf(B, "tiefenprobe_flecken", [PY, "-W", "ignore", "-I", "tools/tiefenprobe_flecken.py", "nachprobe", ZJ, "--liste", _afa, "--stl", _stl_af,
                                                       "--aus", _tpd, "--aus_liste", _tpk], log, ok=(0,), timeout=3600)
            try:
                _tpj = json.load(open(_tpk)); _tpkopf = _tpj.get("tiefenprobe_nachprobe") or {}
                if rc_tp != 0 or _tpkopf.get("liste_sha1") != AB_.liste_sha1(_afa):
                    raise ValueError(f"rc {rc_tp}, liste_sha1 {str(_tpkopf.get('liste_sha1'))[:12]} passt nicht zur Finder-Liste")
                os.makedirs(os.path.dirname(_tpz), exist_ok=True); shutil.copyfile(_tpk, _tpz)
                _tpzl = _tpkopf.get("zaehlung") or {}
                notiz(B, "tiefenprobe_flecken_ergebnis", True, urteile=_tpzl.get("urteile"), nicht_messbar=_tpzl.get("nicht_messbar"),
                      nicht_messbar_gruende=_tpzl.get("nicht_messbar_gruende"), kopie=_tpz,
                      hinweis="Flecken mit tiefenprobe.urteil 'abweichung' stehen in der Arbeitsliste (abweichung_bilanz.pakete) vor der Schwere-Ordnung")
            except Exception as e: notiz(B, "tiefenprobe_flecken_ergebnis", False, fehler=f"TIEFENPROBE NICHT GELAUFEN: {type(e).__name__} {e}"[:240])
        else: print(f"    TIEFENPROBE UEBERSPRUNGEN: Schalter RCPARK_TIEFENPROBE_FLECKEN={os.environ.get('RCPARK_TIEFENPROBE_FLECKEN', 'an')}, Finder rc {rc_af}"
                    f" / Liste frisch {bool(KB_frisch(_afa, t_af))}", flush=True)
        # 07.12.2026 AENDERUNGS-TOR (Befund TOR124) -> BESTENLISTEN-TOR (TOR125/TOR126, Klasse "Rueckschritt gegen den BESTEN Stand bleibt still"): das
        # Aenderungs-Tor lief hier nur gegen den neuesten eingefrorenen Stand (= Vorlauf, der den Fehler schon haben kann) und nur als HINWEIS. Jetzt
        # tools/bestenliste_tor.py: neues STL gegen modelle/<ziel>/bestand/bestenliste.json (beste Staende je Region) UND den neuesten Stand, alle
        # Fotokameras, Finder-Lineal; SCHLECHTER-Region ohne Entscheidung = audit/bestenliste_tor.json 'rot' -> rot_inventar + merge_sperre.sh sperrt.
        # Zeilen 'BESTENLISTE RUECKSCHRITT ...' (lauf-auswerten greppt RUECKSCHRITT). Skill fehlersucher-luecke.
        if os.environ.get("RCPARK_BESTENLISTE_TOR", "an") != "aus":
            import glob as _gl
            _sw = os.environ.get("RCPARK_STAND_WURZEL", os.path.join("/media/oem/rcdaten/rc-park_teilbau", a.ziel))
            _bez = sorted(_gl.glob(os.path.join(_sw, "stand_*", "repo", "modelle", "stl", f"{a.ziel}_1-87.stl")), key=os.path.getmtime)
            _bez = [p_ for p_ in _bez if os.path.getmtime(p_) < t_af]
            _atd = os.path.join(D, "bestenliste_tor", "kette")
            rc_at, _ = lauf(B, "bestenliste_tor", [PY, "-W", "ignore", "-I", "tools/bestenliste_tor.py", "pruefen", ZJ, "--neu", _stl_af, "--aus", _atd,
                                                    "--audit", os.path.join(Z, "audit")] + (["--vorlauf", _bez[-1]] if _bez else []), log, ok=(0, 5), timeout=3600)
            try:
                _atj = os.path.join(_atd, "bestenliste_tor.json")
                if not KB_frisch(_atj, t_af): raise FileNotFoundError("nicht in diesem Lauf geschrieben")
                at_ = json.load(open(_atj))
                notiz(B, "bestenliste_tor_ergebnis", not at_.get("rot"), rot=[e_["text"][:300] for e_ in at_.get("rot") or []][:8],
                      gedeckt=len(at_.get("gedeckt") or []), unter_schwelle=len(at_.get("unter_schwelle") or []), referenzen=[r_["name"] for r_ in at_.get("referenzen") or []],
                      hinweis=f"ANSEHEN: {_atd}/bilder/bNN.jpg (FOTO | REFERENZ | NEU, rot = nur im neuen Modell falsch); echter Rueckschritt -> Befund + Agent, sonst "
                              f"Referenz-Kasten ausnehmen mit Beleg (tools/bestenliste_tor.py ausnehmen)")
            except Exception as e: notiz(B, "bestenliste_tor_ergebnis", False, fehler=f"bestenliste_tor rc {rc_at}: {type(e).__name__} {e}"[:240])
    if not TEILLAUF and not _TB: foto_auftrag_skizze(B, "ende", ZR, Z, P, W, AU, FV, log)               # 22.11.2026: Fotoauftrag mit dem Stand am Laufende
    return abschluss()


if __name__ == "__main__":
    sys.exit(main())
