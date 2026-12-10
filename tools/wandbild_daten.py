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


ZAEHLER = {}                 # 10.12.2026 M2: welcher Weg rechnete (gpu / cpu / oom_halbiert) - fuer Test und Messung
GPU_MIN_PX = 200_000         # ANNAHME: darunter lohnt Transfer + Kernelstart nicht (Test-Kleinstbilder laufen trotzdem ueber RCPARK_VERKLEINERN_GPU=gpu)
BLOCK_MB = 64                # je Block-Tensor (int32, Zeilenbloecke); OOM halbiert


def _summen_cpu(a, stufe, h, w):
    """Blocksummen ganzzahlig (int64): s[h, w, 3] = Summe der Datenpixel je Kanal, n[h, w] = Zahl der Datenpixel."""
    H, W = a.shape[:2]
    M = np.zeros((h * stufe, w * stufe), np.int64); M[:H, :W] = hat_daten(a)
    P = np.zeros((h * stufe, w * stufe, 3), np.int64); P[:H, :W] = a[..., :3]; P *= M[..., None]
    return P.reshape(h, stufe, w, stufe, 3).sum((1, 3)), M.reshape(h, stufe, w, stufe).sum((1, 3))


def _verkleinern_gpu(a, stufe, h, w, dev):
    """Ganzes verkleinern auf der GPU (Summen ganzzahlig, Division/Rundung/Heben wie der CPU-Weg), in Zeilenbloecken (Vielfache von stufe); CUDA-OOM -> Block LAUT halbiert (RCPARK_TEST_OOM_AB=<Zeilen> erzwingt das im Test)."""
    import os, warnings, torch
    H, W = a.shape[:2]; C = a.shape[2]; out = np.empty((h, w, 3), np.uint8)
    zb = max(1, int(BLOCK_MB * 2 ** 20 / (4 * 4 * stufe * w * stufe)))          # Blockzeilen (Ausgabe) je Block: int32 x (3 Kanaele + Maske)
    test = int(os.environ.get("RCPARK_TEST_OOM_AB", "0") or 0); i0 = 0
    while i0 < h:
        try:
            if test and zb > test: raise torch.OutOfMemoryError(f"CUDA out of memory (Test RCPARK_TEST_OOM_AB={test}, Block {zb})")
            i1 = min(h, i0 + zb); r0, r1 = i0 * stufe, min(H, i1 * stufe)
            with warnings.catch_warnings():                                                     # PIL-Felder sind schreibgeschuetzt; nur gelesen + kopiert
                warnings.simplefilter("ignore", UserWarning); X = torch.from_numpy(np.ascontiguousarray(a[r0:r1])).to(dev)
            P = torch.zeros(((i1 - i0) * stufe, w * stufe, C), dtype=torch.int32, device=dev); P[:r1 - r0, :W] = X; del X
            M = (P.sum(-1) > DATEN_SCHWELLE).to(torch.int32)                                    # = hat_daten (Summe ALLER Kanaele, int32 exakt)
            P = P[..., :3] * M[..., None]
            s = P.reshape(i1 - i0, stufe, w, stufe, 3).sum((1, 3)).double()                    # Ganzzahl-Summen: Reihenfolge egal, exakt
            n = M.reshape(i1 - i0, stufe, w, stufe).sum((1, 3)).double(); del P, M
            q = torch.round(s / n.clamp(min=1)[..., None]).clamp(0, 255).to(torch.uint8)          # float64-Division IEEE (= numpy), round = halbe gerade (= np.round)
            q = torch.where((n > 0)[..., None], torch.clamp(q, min=PIXEL_MIN), torch.zeros_like(q))   # = heben(out, ok); kein Block mit Daten -> (0,0,0)
            out[i0:i1] = q.cpu().numpy(); del s, n, q
            i0 = i1
        except (RuntimeError, torch.OutOfMemoryError) as ex:
            if "out of memory" not in str(ex).lower() or zb <= 1: raise
            zb //= 2; torch.cuda.empty_cache(); ZAEHLER["oom_halbiert"] = ZAEHLER.get("oom_halbiert", 0) + 1
            print(f"WARNUNG wandbild_daten.verkleinern: GPU-Speicher knapp - Block halbiert auf {zb} Zeilen (weiter auf der GPU)", flush=True)
    return out


def _geraet(npx):
    """WEICHE (Doku/projekt/betrieb/laufzeit-gpu.md): RCPARK_VERKLEINERN_GPU=gpu|cpu|auto (Standard auto = kante_gpu.geraet_flexibel, ab GPU_MIN_PX)."""
    import os
    m = (os.environ.get("RCPARK_VERKLEINERN_GPU") or "auto").strip().lower()
    if m in ("cpu", "aus", "0") or (m not in ("gpu", "an", "1") and npx < GPU_MIN_PX): return None
    try:
        import kante_gpu
        return kante_gpu.geraet_flexibel("wandbild_verkleinern", "RCPARK_VERKLEINERN_GPU")
    except Exception as ex:
        print(f"WARNUNG wandbild_daten.verkleinern: GPU-Weiche nicht nutzbar ({type(ex).__name__}: {str(ex)[:100]}) - CPU (gleiches Ergebnis)", flush=True); return None


def verkleinern(rgb, stufe):
    """06.12.2026 TOR104: Wandbild um 'stufe' verkleinern (Blockmittel, Form wie PIL Image.reduce = aufgerundet) NUR ueber Zellen mit Daten - PIL reduce mischte
    'kein Foto'-Schwarz in Randbloecke (Datenrand an ungerader Zeile -> Linie halb so hell; main1206d West f03 z 29,9 verband den Lichtschlitz mit einer
    Querlinie). Block ohne Daten bleibt (0,0,0), Block mit Daten wird gehoben (Summe > DATEN_SCHWELLE). Test tools/test_fassade_fein_mischrand.py.
    10.12.2026 M2 (Laufzeit): Blocksummen ganzzahlig auf der GPU (Weiche, CPU-Rueckfall ganzzahlig) - bisher float64-Kopie des ganzen Bildes = 47 von 80 s in
    bauplan_schlitze. Summen ganzer Zahlen sind exakt -> s/n, Rundung, Ergebnis BITGLEICH zum float64-Weg (Test tools/test_verkleinern_gpu.py)."""
    a = np.asarray(rgb)
    if stufe <= 1: return a.copy()
    H, W = a.shape[:2]; h, w = -(-H // stufe), -(-W // stufe)
    dev = _geraet(H * W)
    if dev is not None:
        try: r = _verkleinern_gpu(a, stufe, h, w, dev); ZAEHLER["gpu"] = ZAEHLER.get("gpu", 0) + 1; return r
        except Exception as ex: print(f"WARNUNG wandbild_daten.verkleinern: GPU gescheitert ({type(ex).__name__}: {str(ex)[:120]}) - CPU (gleiches Ergebnis)", flush=True)
    sn = _summen_cpu(a, stufe, h, w); ZAEHLER["cpu"] = ZAEHLER.get("cpu", 0) + 1
    s, n = sn[0].astype(np.float64), sn[1].astype(np.float64)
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
