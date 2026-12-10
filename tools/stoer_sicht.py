#!/usr/bin/env python3
"""stoer_sicht.py - STOERMASKE IN MESSUNG UND FORMSTUFE (29.11.2026, Nutzerbefund fenster_f01 Schwabentor: Laub-/Geaestfotos wurden gewertet,
ein reines Laubfoto war "Bestfoto" mit F1 0,94 - Laub hat ueberall Kanten, jede Modellkante gilt als bestaetigt).
FEHLERKLASSE: Verdeckung durch Dinge, die das Modell nie hat (Baeume, Menschen, Fahrzeuge, Schilder ...), wurde in Messung UND Formstufe nicht ausgeschlossen.
Synonyme: Stoermaske, Verdeckung, Fremdverdeckung, Baumfoto, Laub, Geaest, Vordergrund, Sicht nach Maske.
Verwandt: tools/foto_stoermaske.py (erzeugt die Masken), tools/teil_fotoform.py (--stoermaske), tools/ebene_sicht.py (Fremdverdeckung durch Nachbarhaeuser). Vorlaeufer: Drahtmaske der Stabilkarten.

Nur numpy/cv2 (keine GPU). Die Masken selbst macht tools/foto_stoermaske.py (SegFormer/OWLv2, 255 = benutzen, 0 = Stoerer; Gebaeudeteile/Statuen
werden dort NIE maskiert). Hier nur, WIE sie wirken:
  MESSUNG (teil_fotoform.teil_kern, damit Foto-Tor, bestand_tor, Dreiervergleich): Pixel in der Maske zaehlen nicht; ein Foto zaehlt fuer eine Zone nur,
    wenn nach der Maske mindestens SICHT_MIN des sichtbaren Zonenbereichs frei bleibt (sonst 'wegen Maske ausgeschlossen', erscheint nie als Bestfoto).
  FORMSTUFE (kanten_tiefe_sweep_flaeche: Kantenstufe, Traufzone, Ebenen-Bauplan): Stabilkarte in der Maske = 0 -> dort keine Referenzkante und keine
    Nachbarstimme (kein Kantenbeleg aus Laub). Formfamilie >= 3 Fotos zaehlt damit nur Fotos, die die Stelle NACH der Maske sehen.
SCHALTER: RCPARK_STOERMASKE=an|aus (Standard an; aus = alter Weg, A/B). Ohne Maskendatei: Zahlen bitgleich zum alten Weg, aber Warnzeile mit Zahl.
Rohmasken (Rahmen = Originalfoto, nicht entzerrt) fuer die Formstufe: RCPARK_STOERMASKE_ROH=<ordner> mit <foto ohne Endung>.png
(Kettenstufe 'stoermaske' in gesamtkette.py, tools/foto_stoermaske.py --roh). Test: tools/test_stoer_sicht.py.
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2

# Mehrheitsdefinition (wie ebene_sicht POSE_MEHRHEIT, rund_aus_umriss PROBE_OEFFNUNG_ANTEIL): ein Foto urteilt ueber eine Zone nur, wenn es die
# Mehrheit ihres sichtbaren Bereichs nach der Maske noch sieht - sonst bestimmt die Maske mehr als das Foto. Register tools/schwellen_register.json.
SICHT_MIN = 0.5
CACHE = __import__("pfade").cache_ordner("stoermaske")   # wie tools/foto_stoermaske.CACHE (dort ohne torch-Import nicht ladbar ist hier nichts noetig)


def modus():
    """'an' (Standard) oder 'aus' (RCPARK_STOERMASKE=aus: alter Weg fuer A/B)."""
    m = os.environ.get("RCPARK_STOERMASKE", "an").strip().lower()
    return "aus" if m in ("aus", "0", "off", "nein") else "an"


def zone_maskieren(region, stoer, sicht_min=SICHT_MIN):
    """region: bool-Karte des Zonenbereichs (vor der Maske), stoer: bool-Karte True = Stoerer (oder None).
    -> (region nach Maske, Anteil frei, gewertet). Ohne Maske: (region unveraendert, None, True)."""
    if stoer is None: return region, None, True
    n0 = int(region.sum()); r2 = region & ~stoer
    anteil = float(r2.sum()) / n0 if n0 else 0.0
    return r2, anteil, (sicht_min is None or anteil >= sicht_min)


def roh_ordner():
    """Ordner der Rohmasken fuer die Formstufe oder None (Schalter aus oder nicht gesetzt)."""
    if modus() == "aus": return None
    d = os.environ.get("RCPARK_STOERMASKE_ROH")
    return d or None


def _lesen(p):
    try: import karten_cache as KC_
    except ImportError: return cv2.imread(p, 0)
    return KC_.lesen(p, 0)


def roh_maske(ordner, foto, shape):
    """bool (H,W) True = Stoerer, auf die Kartengroesse gebracht; None = keine Maskendatei fuer dieses Foto."""
    if not ordner: return None
    p = os.path.join(ordner, os.path.splitext(os.path.basename(foto))[0] + ".png")
    if not os.path.exists(p): return None
    m = _lesen(p)                                                                 # 10.12.2026 M2: Lese-Cache (aus = cv2.imread; an nur im Prozess von ebenen_bauplan)
    if m is None: return None
    if m.shape != tuple(shape[:2]): m = cv2.resize(m, (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST)
    return m == 0


def karten_maskieren(karten, fotos, ordner):
    """Formstufe: Stabilkarten (Liste uint8-Felder, gleiche Reihenfolge wie fotos) in der Maske auf 0. Gibt Bericht zurueck
    {modus, ordner, maskiert, fehlt: [fotos], anteil: {foto: maskierter Bildanteil}}. ordner None -> nichts geaendert (alter Weg)."""
    B = dict(modus=modus(), ordner=ordner, maskiert=0, fehlt=[], anteil={})
    if not ordner: return B
    for i, f in enumerate(fotos):
        k = karten[i]; m = roh_maske(ordner, f, k.shape)
        if m is None: B["fehlt"].append(f); continue
        if m.any():
            k[m] = 0; B["maskiert"] += 1
        B["anteil"][f] = round(float(m.mean()), 4)
    return B


def maske_entzerren(stoer_roh, kk):
    """Rohmaske (Rahmen Originalfoto) -> entzerrter Rahmen wie foto_diff/teil_fotoform (k1, fehlteile_finden.foto_entzerren). kk = K['kamera']."""
    import fehlteile_finden as FF
    m = np.where(stoer_roh, 0, 255).astype(np.uint8)
    if EINKANAL:                                                                   # 07.12.2026 LAUFZEIT: einkanalig entzerren (vorher 3 gleiche Kanaele, Kanal 0 genutzt) =
        e, _ = FF.foto_entzerren(m, kk); return e <= 127                           # gleiche Interpolation je Kanal -> BITGLEICH, ~2x schneller (test_stoer_sicht_einkanal.py)
    e, _ = FF.foto_entzerren(cv2.cvtColor(m, cv2.COLOR_GRAY2BGR), kk)
    return e[..., 0] <= 127


EINKANAL = os.environ.get("RCPARK_STOERMASKE_EINKANAL", "1") != "0"


def bericht_schreiben(pfad, B):
    try: __import__("pfade").json_wenn_anders(pfad, B)   # 01.12.2026: nur bei Inhaltsaenderung
    except OSError as e: print(f"WARNUNG: Stoermasken-Bericht {pfad} nicht geschrieben ({e})", flush=True)


def roh_maske_fuer(objekt, nr, W, H, kk, ordner=None):
    """Wandbild (fassade_ortho): Stoermaske im Rahmen des ORIGINALFOTOS (Pixel aus der Projektion mit k1), bool (H,W) True = Stoerer; None = keine Datei.
    Zuerst die Rohmaske der Kettenstufe (<ordner>/<objekt>/roh/<nr>.png), sonst die entzerrte Maske (<ordner>/<objekt>/<nr>.png) mit k1 zurueckverzerrt."""
    d = ordner or CACHE
    p = os.path.join(d, objekt, "roh", nr + ".png")
    if os.path.exists(p):
        m = cv2.imread(p, 0)
        if m is not None:
            if m.shape != (H, W): m = cv2.resize(m, (W, H), interpolation=cv2.INTER_NEAREST)
            return m == 0
    p = os.path.join(d, objekt, nr + ".png")
    if not os.path.exists(p): return None
    m = cv2.imread(p, 0)
    if m is None: return None
    if m.shape != (H, W): m = cv2.resize(m, (W, H), interpolation=cv2.INTER_NEAREST)
    import fehlteile_finden as FF
    v = FF.foto_verzerren(cv2.cvtColor(m, cv2.COLOR_GRAY2BGR), kk or {})
    return v[..., 0] <= 127
