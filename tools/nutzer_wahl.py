#!/usr/bin/env python3
"""nutzer_wahl.py - vom Nutzer entschiedene Wahlen (Klickseiten: Ecken ecken_wahl_v1, Formvarianten form_wahl_v1, Uhr-Ziffern) DAUERHAFT am Stand (15.12.2026, P-D).
Anlass: kurz_20261215_124004 (D5) und 115946 verloren die Ecken-Wahl des Treppenturm-Anschlussdachs still (Schalter ANSCHLUSSDACH_ECKEN_WAHL nur als Umgebungsvariable,
Standard AUS; Lauf ohne Variable = rc 3, Dach fehlt). Klasse: Nutzerentscheidung haengt an einer Umgebungsvariable statt am versionierten Stand.
Regel: die Wahl liegt als kleine JSON im Repo unter modelle/<objekt>/wahlen/<art>.json und wird STANDARDMAESSIG gelesen, wenn sie existiert.
  Reihenfolge: expliziter Pfad (CLI) > Umgebungsvariable (Pfad; Wert 0/aus/off = abgeschaltet) > versionierte Datei > keine.
  Fotobezug: jeder Klick traegt foto_sha256 (+ kamera_sha256). Foto fehlt oder Hash anders -> SystemExit (laut ablehnen, nie still verlieren oder still falsch bauen).
  kamera_sha256 anders (SfM neu gerechnet) -> laute WARNUNG; die Stufe prueft den Punkt danach selbst geometrisch (Stuetzung >= 3 Fotos, tools/anschlussdach_ecken.py).
Gestalt bleibt aus Fotos: der Klick ist ein Foto-Peilpunkt (SPEC_GESTALT_AUS_FOTOKANTEN), keine Zahl wird hier erzeugt.
Test: tools/test_nutzer_wahl_dauerhaft.py.
Verwandt: tools/ecken_wahl_lesen.py, tools/form_wahl_lesen.py, tools/test_nutzer_wahl_dauerhaft.py"""
import glob, hashlib, json, os

WAHL_ORDNER = "wahlen"
AUS = ("0", "aus", "off", "nein")


def standard_pfad(od, art):
    """<objektordner>/wahlen/<art>.json (art z. B. 'anschlussdach_ecken', 'form_wahl', 'uhr_ziffern')."""
    return os.path.join(od, WAHL_ORDNER, f"{art}.json") if od else None


def pfad_waehlen(schalter, od=None, art=None, explizit=None):
    """-> (pfad oder None, herkunft) mit herkunft in explizit | umgebung | versioniert | abgeschaltet | keine."""
    if explizit: return explizit, "explizit"
    env = os.environ.get(schalter)
    if env is not None and env.strip().lower() in AUS: return None, "abgeschaltet"
    if env: return env, "umgebung"
    p = standard_pfad(od, art) if art else None
    if p and os.path.exists(p): return p, "versioniert"
    return None, "keine"


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def foto_datei(od, fd, name):
    """Foto zum Kameranamen wie tools/ecken_klickseite.fotos_aus_namen: K-json bild_datei, sonst <fotos_dir>/<name>.*; None wenn nicht da."""
    kf = os.path.join(od, "messprotokoll", f"K-{name}.json")
    if os.path.exists(kf):
        try: b = json.load(open(kf)).get("kamera", {}).get("bild_datei")
        except (OSError, ValueError): b = None
        if b and os.path.exists(b): return b
    g = sorted(glob.glob(os.path.join(fd, glob.escape(name) + ".*"))) if fd else []
    return g[0] if g else None


def fotobezug_pruefen(klicks, od, fd, schalter, pfad, log=print):
    """klicks: [{foto, foto_sha256, kamera_sha256?}]. Foto fehlt / Foto-Hash anders -> SystemExit. Kamera-Hash anders -> WARNUNG (Liste zurueck)."""
    warn = []
    for k in klicks:
        n = k.get("foto"); p = foto_datei(od, fd, n)
        if not p: raise SystemExit(f"{schalter} ABGELEHNT ({pfad}): Klick-Foto {n} nicht gefunden - Wahl nicht anwendbar (abschalten: {schalter}=0)")
        if k.get("foto_sha256") and _sha(p) != k["foto_sha256"]:
            raise SystemExit(f"{schalter} ABGELEHNT ({pfad}): Foto {n} hat einen anderen Hash als beim Klick ({k['foto_sha256'][:12]} -> {_sha(p)[:12]}) - Wahl neu klicken (abschalten: {schalter}=0)")
        kf = os.path.join(od, "messprotokoll", f"K-{n}.json")
        if k.get("kamera_sha256") and os.path.exists(kf) and _sha(kf) != k["kamera_sha256"]: warn.append(n)
    if warn: log(f"WARNUNG {schalter} ({pfad}): Kamera von {len(warn)} Klick-Foto(s) seit dem Klick neu gerechnet ({', '.join(w[:32] for w in warn[:4])}) - Punkt wird von der Stufe geometrisch neu geprueft")
    return warn
