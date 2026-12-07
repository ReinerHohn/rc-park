#!/usr/bin/env python3
"""wandbild_daten.py - Kodierung "keine Daten" in Wandbildern (ortho_<fid>.png, ortho_<fid>_einzeln/*.png, ortho_<fid>_fein.png).

Die Wandbilder haben keinen Alphakanal: eine Zelle ohne Foto ist schwarz (0,0,0). Die Leser trennen Daten von Leere ueber die Pixelsumme
(ortsteine.py, schlitze_wandbild.py: Summe > DATEN_SCHWELLE = 30, Rand-/Abtastreste unter der Schwelle). Bis 06.12.2026 schrieben die
Erzeuger (fassade_ortho.py, fassade_fein.py) echte Fotopixel unveraendert - ein sehr dunkles Loch (Schlitz, Fensterhoehle, Schattenfuge)
mit Summe <= 30 galt damit als "kein Foto". ANLASS ABW105 (Kette main1206b, Ost f02): der Lichtschlitz z 29-31,4 war im Mosaik zu 115
Zellen "ohne Foto" (-> 'angeschnitten', Fuellung 0,44) und in den besten Einzelfotos (online2_orig__od_04: 90 von 384 Zellen) unsichtbar
('sieht die Zone nicht') - der Schlitz fiel als Bauteil weg. Auf f02 lagen 1,43 Mio. echte Pixel des feinen Einzelbildordners unter der Schwelle.

Regel: jeder Erzeuger hebt gueltige Pixel je Kanal auf mindestens PIXEL_MIN (Helligkeit L* ~3 statt 0..3 - optisch gleich schwarz),
damit gilt: Summe > DATEN_SCHWELLE <=> Zelle hat ein Foto. Test: tools/test_wandbild_dunkel_ist_daten.py.

Verwandt: tools/fassade_ortho.py, tools/fassade_fein.py (Erzeuger), tools/schlitze_wandbild.py, tools/ortsteine.py (Leser)."""
import numpy as np

DATEN_SCHWELLE = 30          # Leser: Summe der drei Kanaele > DATEN_SCHWELLE = Daten (ortsteine.py, schlitze_wandbild.py)
PIXEL_MIN = DATEN_SCHWELLE // 3 + 1   # 11: drei Kanaele >= 11 -> Summe >= 33 > 30


def heben(werte, gueltig=None):
    """Gueltige Pixel (uint8, ... x 3) je Kanal auf >= PIXEL_MIN heben. gueltig = bool-Maske (Standard: alle). Gibt ein neues Feld zurueck."""
    w = np.asarray(werte)
    if gueltig is None: return np.maximum(w, PIXEL_MIN).astype(w.dtype)
    out = w.copy(); out[gueltig] = np.maximum(w[gueltig], PIXEL_MIN); return out


def verkleinern(rgb, stufe):
    """06.12.2026 TOR104: Wandbild um 'stufe' verkleinern (Blockmittel, Form wie PIL Image.reduce = aufgerundet) NUR ueber Zellen mit Daten - PIL reduce mischte
    'kein Foto'-Schwarz in Randbloecke (Datenrand an ungerader Zeile -> Linie halb so hell; main1206d West f03 z 29,9 verband den Lichtschlitz mit einer
    Querlinie). Block ohne Daten bleibt (0,0,0), Block mit Daten wird gehoben (Summe > DATEN_SCHWELLE). Test tools/test_fassade_fein_mischrand.py."""
    a = np.asarray(rgb)
    if stufe <= 1: return a.copy()
    H, W = a.shape[:2]; h, w = -(-H // stufe), -(-W // stufe)
    P = np.zeros((h * stufe, w * stufe, 3), np.float64); P[:H, :W] = a[..., :3]
    M = np.zeros((h * stufe, w * stufe), np.float64); M[:H, :W] = hat_daten(a)
    s = (P * M[..., None]).reshape(h, stufe, w, stufe, 3).sum((1, 3)); n = M.reshape(h, stufe, w, stufe).sum((1, 3))
    out = np.zeros((h, w, 3), np.uint8); ok = n > 0
    out[ok] = np.clip(np.round(s[ok] / n[ok, None]), 0, 255).astype(np.uint8)
    return heben(out, ok)


def hat_daten(rgb):
    """Lesersicht: True, wo das Wandbild ein Foto hat."""
    return np.asarray(rgb).astype(np.int32).sum(-1) > DATEN_SCHWELLE


def messflaeche_w(F, z):
    """06.12.2026 ABW106: Lage der Messflaeche eines Wandbilds (m, + = aussen, gegen die Fassadenebene o/n) je Hoehe z - Fassade F aus fassaden.json
    (fassade_ortho --messflaeche eben): Anzug-Gerade F['messflaeche']['anzug'] (a + c_z (z - z_ref), tools/wandlage_fotokanten.anzug_aus_sweep), sonst lotrechter
    F['messflaeche']['versatz'] (0 ohne Eintrag). Leser, die Ortho-Zellen in die Welt zurueckrechnen, nehmen diese Lage statt des einen Versatzes."""
    M = F.get("messflaeche") or {}; A = M.get("anzug")
    if A: return float(A["a"]) + float(A["c_z"]) * (np.asarray(z, float) - float(A["z_ref"]))
    return np.full(np.shape(z), float(M.get("versatz", 0.0) or 0.0))
