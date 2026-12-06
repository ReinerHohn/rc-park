#!/usr/bin/env python3
"""teil_fotoform.py - FORMPRUEFUNG JE BAUTEIL GEGEN DIE EINZELFOTOS (Regel 9d b, L-KR24).

Warum (Nutzer-Sichtfunde 10.11.): Gauben (Dachueberstand, fehlende Wangenfenster) und Balkon (laeuft bis an Erker 2, in echt Ende + Ruecksprung)
waren falsch, ohne dass der Kreis es merkte: das Kantengitter hat an den Gauben 0 Punkte -> Guete = nur Wolkenbeleg; die Wolke sieht steile
Wangen nicht; Fehlteile kommen nur aus dem Gitter. Hier dagegen direkt am Foto, je Teil:

  1. foto_diff.py (Raster, GPU) je kalibriertem Foto mit Bewertungsmaske = ganzes Bild -> Kostenkarte: Modellkanten mkp, Fotokanten fkp und je Pixel
     der Abstand zur jeweils anderen Kantenart (dF, dM; Einheit = Kappe tol 0,35 m).
  2. Jedes Teil allein EXAKT gerastert (render_kern, GPU) und mit der Tiefe des ganzen Modells verglichen -> sichtbare Pixel des Teils (verdeckt = nicht).
  3. Im sichtbaren Teilbereich: Praezision = Anteil Modellkantenpixel mit Fotokante naeher als --schwelle x Kappe (rot = erfundene Form),
     Recall = Anteil Fotokantenpixel mit Modellkante naeher als --schwelle x Kappe (gelb = fehlende Form, z. B. Fenster in einer Wange).
  4. Brennpunkte: zusammenhaengende rote/gelbe Flecken im Teilbereich, mit Weltpunkt (Rasterposition) -> wo genau.

Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/teil_fotoform.py <objekt> [--teile_dir D] [--fotos 6120,6161] [--aus bericht.json] [--bilder]
Ohne --teile_dir werden die Teile mit dem Generator (BAUTEILE_AUS) in einen Zeitordner exportiert.
Oder `tools/py tools/teil_fotoform.py ...` (torch/cv2/trimesh -> venv-seg). Weitere Optionen: --nur <teile>, --stl, --schwelle 0.4, --bilder_dir, --wolke.
Ausgaben: --aus <bericht.json> (Praezision/Recall/F1 je Teil und Foto), mit --bilder Ausschnitte nach modelle/<objekt>/audit/teil_fotoform/.
Belegt die gemeinsame GPU-Schlange (gpu_slot). Exit 0 = gelaufen (Bericht, kein Urteil; das Tor ist der Vergleich vorher/nachher).
GPU-BUDGET (gemessen 03.12.2026, Schwabentor v3, 124 Zonen, Fotos bis 4000 x 3000, ein Prozess): torch-Spitze 2,9 GB, nvidia-smi 3286 MiB je Prozess (vor und nach dem Umbau gleich)
-> Buchung JOB_GPU_MB >= 3300 je Arbeiter (Kinder: ARB_VRAM_MB). Laufzeitschalter (alle bitgleich, Abnahme im Logbuch): TFF_ALT_DURCHLAUF2=1,
RCPARK_TEILRASTER_GPU=aus (Teilraster mit trimesh-Kopie statt Dreiecken auf der GPU), RCPARK_STREIFEN_SCHLEIFE=1 (kante_signiert alte Schleife).
"""
import sys, os, json, glob, argparse, tempfile, subprocess, time, numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import foto_diff as FD, fehlteile_finden as FF, render_kern as RK, stoer_sicht as SS, kante_signiert as KS

R0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# METRIK-VERSION (Cache-Schluessel!): bei JEDER Aenderung der Bewertung hochzaehlen. bauteil_kreis.py liest die Zeile per Regex (^METRIK = "...").
# v2 = Verdeckung zusaetzlich gegen die Fotowolke (wolke_verdeckung.py); "festbereich" = --bereich_von (ROI vorher/nachher gleich) moeglich.
METRIK = "v2_wolkenverdeckung_festbereich"
# v3 (11.11., fertig gebaut, noch NICHT eingeschaltet): dmed/sigma/Kappe je Foto aus einem FESTEN Referenz-STL (foto_diff._dmed_fest) - vorher aenderte ein Umbau am Westhelm die Fotokanten
# und damit fk_px/praez UNVERAENDERTER Teile (Baldachine 0,614 -> 0,499). EINSCHALTEN (Kreis-Umstellung, durch main): Standard --sigma_fest/RCPARK_SIGMA_FEST auf "an" und METRIK = METRIK_V3 setzen.
METRIK_V3 = "v3_sigma_fest_wolkenverdeckung_festbereich"


_RAHMEN = {}
# 03.12.2026 BAUART-KANTEN (Methodenwechsel Schritt 2, tools/bauart_kanten.py): RCPARK_BAUART_KANTEN = audit-Ordner mit den Masslisten (fenster_auto.json ...)
# -> erwartete Kanten je Teil und Foto an kante_signiert.messen (Nachbarregel, Streifenregel, Feld je_kante). Leer = wie bisher.
BAUART_KANTEN = os.environ.get("RCPARK_BAUART_KANTEN", "")
_BK = {}


def bauart_ordner(stl, objekt, obj=None):
    """Masslisten-Ordner fuer die erwarteten Kanten: RCPARK_BAUART_KANTEN = Ordner (fest) | 'an' (je STL <stl>.audit/ des Probe-Baus, sonst audit/ des
    Objekts; Spiegel-Objekt des dreiervergleich: Ordner seiner Masstabelle = Original) | leer/'aus' (None)."""
    v = BAUART_KANTEN
    if not v or v == "aus": return None
    if v != "an": return v
    q = str(stl) + ".audit"
    if os.path.isdir(q): return q
    mt = (obj or {}).get("masstabelle")
    od = os.path.dirname(mt) if isinstance(mt, str) and os.path.isabs(mt) else os.path.dirname(os.path.abspath(objekt))
    return os.path.join(od, "audit")


def bauart_erwartet(ordner, name, teil, kam, md, versatz):
    """Kantenkarte der erwarteten Kanten (bauart_kanten.kantenkarte) fuer Teil name im Ausschnitt (md = Modelltiefe dort, versatz = (y0, x0)) oder None
    (Schalter aus, keine Masslisten, kein Teilnetz). teil = Teilnetz in Weltmetern OHNE Rahmenverschiebung (TM[name]); kam = dict(R, t, f, cx, cy, tr)."""
    if not ordner or teil is None: return None
    import bauart_kanten as BK
    if ordner not in _BK: _BK[ordner] = (BK.kanten_objekt(ordner), {})
    K, eig = _BK[ordner]
    if not K: return None
    if name not in eig: eig[name] = BK.kanten_zone(K, np.asarray(teil.vertices))[0]
    return BK.kantenkarte(K, kam, md.shape, versatz, eigen=eig[name], md=md)


_FD_MAIN_ECHT = FD.main
_RASTER_ECHT = RK.dreiecke_rastern   # durchlauf1_gpu: nur der echte Rasterer liefert Tensoren direkt (Tests ersetzen ihn)


def rahmen(stl, obj, kk):
    """Gleiche Verschiebung wie foto_diff._netz_raster (aus dem GANZEN Modell), damit Teile im Kamerarahmen liegen.
    25.11.2026 (bestand_tor 42 min): Huelle je STL einmal (Schluessel Pfad+Groesse+Zeit+Massstab+Zentrierung) statt das 127-MB-STL je Foto neu zu laden - gleiche Zahlen."""
    if "rahmen_verschiebung" in kk: return np.asarray(kk["rahmen_verschiebung"], float)
    st = os.stat(stl); k = (os.path.abspath(stl), st.st_size, st.st_mtime_ns, obj.get("stl_massstab", 87), obj.get("zentrierung", "huelle"))
    if k not in _RAHMEN:
        m = trimesh.load(stl, force="mesh"); m.apply_scale(obj.get("stl_massstab", 87) / 1000.0)
        c = m.bounds.mean(0) if obj.get("zentrierung", "huelle") == "huelle" else np.zeros(3)
        _RAHMEN.clear(); _RAHMEN[k] = np.asarray([-c[0], -c[1], -m.bounds[0, 2]], float)
    return _RAHMEN[k].copy()


def waagerecht(maske, winkel=30.0):
    """Kantenpixel, deren Kantenrichtung im Bild hoechstens `winkel` Grad von waagerecht abweicht (Strukturtensor der geglaetteten Kantenmaske).
    HOEHEN-WERT (Nutzer 10.11. abends, Positivtest Helm O: 0,3 m nach oben -> Foto-F1 nur -0,010, seitlich -0,093): steile Kanten gleiten bei
    Hoehenfehlern an sich selbst entlang und bleiben 'Treffer'; nur waagerechte Kanten verraten die Hoehe - getrennt zaehlen, sonst gehen sie unter.
    ANNAHME: Bild-waagerecht ~ Welt-waagerecht (Fotos kaum gerollt, Rahmen lot2)."""
    m = cv2.GaussianBlur(maske.astype(np.float32), (0, 0), 2)
    gx = cv2.Sobel(m, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(m, cv2.CV_32F, 0, 1, ksize=3)
    jxx = cv2.GaussianBlur(gx * gx, (0, 0), 3); jyy = cv2.GaussianBlur(gy * gy, (0, 0), 3); jxy = cv2.GaussianBlur(gx * gy, (0, 0), 3)
    th = 0.5 * np.arctan2(2 * jxy, jxx - jyy)          # Gradientenrichtung; waagerechte Kante = senkrechter Gradient
    return maske & (np.abs(np.cos(th)) < np.sin(np.radians(winkel)))


def senkrecht(maske, winkel=30.0):
    """Gegenstueck zu waagerecht(): Kantenpixel hoechstens `winkel` Grad von senkrecht. SEITEN-WERT (11.11., Verschiebungskontrolle Laubensockel O /
    Gauben: Seitenversatz 0,3 m aendert F1 um <= 0,002, weil waagerechte Kanten langer Teile an sich selbst entlanggleiten); nur senkrechte Kanten verraten die Seitenlage."""
    m = cv2.GaussianBlur(maske.astype(np.float32), (0, 0), 2)
    gx = cv2.Sobel(m, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(m, cv2.CV_32F, 0, 1, ksize=3)
    jxx = cv2.GaussianBlur(gx * gx, (0, 0), 3); jyy = cv2.GaussianBlur(gy * gy, (0, 0), 3); jxy = cv2.GaussianBlur(gx * gy, (0, 0), 3)
    th = 0.5 * np.arctan2(2 * jxy, jxx - jyy)          # senkrechte Kante = waagerechter Gradient
    return maske & (np.abs(np.sin(th)) < np.sin(np.radians(winkel)))


def richtungen(maske, winkel=30.0):
    """(waagerecht, senkrecht) in EINEM Durchgang: der Strukturtensor th ist fuer beide gleich (vorher zweimal gerechnet) -> Ergebnis bitgleich zu waagerecht()/senkrecht()."""
    m = cv2.GaussianBlur(maske.astype(np.float32), (0, 0), 2)
    gx = cv2.Sobel(m, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(m, cv2.CV_32F, 0, 1, ksize=3)
    jxx = cv2.GaussianBlur(gx * gx, (0, 0), 3); jyy = cv2.GaussianBlur(gy * gy, (0, 0), 3); jxy = cv2.GaussianBlur(gx * gy, (0, 0), 3)
    th = 0.5 * np.arctan2(2 * jxy, jxx - jyy); sw = np.sin(np.radians(winkel))
    return maske & (np.abs(np.cos(th)) < sw), maske & (np.abs(np.sin(th)) < sw)


# FEINMASS (11.11., modelle/archiv/SPEC_ORNAMENT_FEINMASS.md): Nebenzahl f1_fein, Hauptzahl F1 unveraendert (eigenes Etikett METRIK_FEIN, METRIK bleibt -> Kreis-Caches bleiben gueltig).
# Grund: die Hauptzahl glaettet Kanten auf 0,18 m und ist blind fuer Rippen/Sprossen/Masswerk (Erker-Varianten: F1 0,574/0,570/0,574 bei klar verschiedenen Renderbildern).
METRIK_FEIN = "fein_v1"
FENSTER_RAND_PX = 64   # Durchlauf 2 je Zone im Fenster Zonenkasten + Rand (ms +3, Flecken +2, Bilder +40/+20 px liegen darin; Klasse A, Laufzeit)
FEIN_TOL_M = 0.03      # Toleranz in Metern (Kamera -> Pixel ueber die Teiltiefe)
FEIN_TIEFE_M = 0.025   # Modellkante: Tiefensprung zwischen Nachbarpixeln > max(FEIN_TIEFE_M, 1 % der Tiefe)
FEIN_NORMAL_GRAD = 25.0  # Modellkante: Normalensprung > 25 Grad (Rippe/Sprosse auf einer Flaeche)


def feinkanten_modell(d, fid, fnorm):
    """Modellkanten des Teilrasters in voller Aufloesung: Tiefensprung (inkl. Silhouette zum Hintergrund) ODER Normalensprung zwischen 4-Nachbarn.
    d: Tiefe (inf = leer), fid: Dreiecksnummer (-1 leer), fnorm: Flaechennormalen. Gibt bool-Karte (1 px breit) zurueck."""
    fin = np.isfinite(d); dd = np.where(fin, d, 0.0).astype(np.float32); K = np.zeros(d.shape, bool)
    nz = fnorm[np.clip(fid, 0, None)]   # (H,W,3)
    for sl_a, sl_b in (((slice(None), slice(0, -1)), (slice(None), slice(1, None))), ((slice(0, -1), slice(None)), (slice(1, None), slice(None)))):
        fa, fb = fin[sl_a], fin[sl_b]; da, db = dd[sl_a], dd[sl_b]
        sprung = (fa != fb) | (fa & fb & (np.abs(da - db) > np.maximum(FEIN_TIEFE_M, 0.01 * np.maximum(da, db))))
        cosw = (nz[sl_a] * nz[sl_b]).sum(-1); knick = fa & fb & (fid[sl_a] != fid[sl_b]) & (cosw < np.cos(np.radians(FEIN_NORMAL_GRAD)))
        e = sprung | knick; K[sl_a] |= e; K[sl_b] |= e
    return K


def fein_bewerten(mfm, ff, tolpx):
    """(Praezision, Recall): Anteil Modellkantenpixel mit Fotokante und Anteil Fotokantenpixel mit Modellkante innerhalb tolpx (Pixel)."""
    dtf = cv2.distanceTransform((~ff).astype(np.uint8), cv2.DIST_L2, 5); dtm = cv2.distanceTransform((~mfm).astype(np.uint8), cv2.DIST_L2, 5)
    return float((dtf[mfm] <= tolpx).mean()), float((dtm[ff] <= tolpx).mean())


def fein_gelb(mfm, ff, tolpx):
    """FEIN-GELB (SPEC_FEINSUCHE): Fotokantenpixel (voll aufgeloest) ohne Modell-Feinkante innerhalb tolpx. Nur Zusatzfeld, F1/f1_fein unberuehrt."""
    dtm = cv2.distanceTransform((~mfm).astype(np.uint8), cv2.DIST_L2, 5)
    return ff & (dtm > tolpx)


_POS_NAHE = {}


def pos_nahe(pos):
    """Weltpunkt-Karte (H,W,3) mit Luecken (nan) aufgefuellt durch den naechsten Modelltreffer (cv2.distanceTransformWithLabels); je Foto einmal (Cache nach id)."""
    k = id(pos)
    if k in _POS_NAHE: return _POS_NAHE[k][1]
    fin = np.isfinite(pos).all(2) & (np.abs(np.nan_to_num(pos)).sum(2) > 0)  # Raster ohne Treffer steht als 0,0,0
    lab = cv2.distanceTransformWithLabels((~fin).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)[1]
    ys, xs = np.nonzero(fin); lut = np.zeros((lab.max() + 1, 2), np.int64)
    zl = lab[ys, xs]; lut[zl, 0] = ys; lut[zl, 1] = xs; out = pos[lut[lab, 0], lut[lab, 1]]
    _POS_NAHE.clear(); _POS_NAHE[k] = (pos, out); return out


_FEIN_C = {}


def feinkanten_foto(gray, roi, fenster=None):
    """Fotokanten in VOLLER Aufloesung ohne 0,18-m-Glaettung: Canny auf leicht geglaettetem Grau (sigma 1), Schwellen adaptiv im ROI
    (hoch = 80. Perzentil des Gradientenbetrags im ROI, tief = 0,5 x hoch). roi = bool-Karte."""
    k = id(gray)   # 30.11.2026: Glaettung/Sobel/Betrag je Foto einmal (vorher je Teil auf dem ganzen Ausschnitt neu; gleiche Rechnung)
    if _FEIN_C.get("k") != k or _FEIN_C.get("ref") is not gray:
        g = cv2.GaussianBlur(gray, (0, 0), 1.0); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
        _FEIN_C.clear(); _FEIN_C.update(k=k, ref=gray, mag=np.hypot(gx, gy), g8=cv2.convertScaleAbs(g)); del gx, gy
    # fenster (02.12.2026): roi ist auf das Fenster (Ausschnitt von gray) bezogen; Glaettung/Betrag bleiben je Foto einmal auf dem ganzen gray
    mag = (_FEIN_C["mag"][fenster] if fenster is not None else _FEIN_C["mag"])[roi]
    shp = roi.shape if fenster is not None else gray.shape
    if mag.size < 100: return np.zeros(shp, bool)
    hi = float(np.percentile(mag, 80)); hi = max(hi, 8.0)
    # Schwellen in Sobel-3x3-Einheiten (L2), dieselbe Skala wie mag
    g8 = np.ascontiguousarray(_FEIN_C["g8"][fenster]) if fenster is not None else _FEIN_C["g8"]
    return cv2.Canny(g8, 0.5 * hi, hi, L2gradient=True) > 0


def flecken(maske, pos, n=3, min_px=40):
    """Groesste zusammenhaengende Flecken (nach 5-px-Schliessen) mit Pixelzahl und Weltpunkt (Median der Rasterpositionen)."""
    if maske.sum() < min_px: return []
    mm = cv2.dilate(maske.astype(np.uint8), np.ones((5, 5), np.uint8))
    k, lab, st, _ = cv2.connectedComponentsWithStats(mm, 8)
    out = []
    for i in np.argsort(-st[1:, cv2.CC_STAT_AREA])[:n] + 1:
        x_, y_, w_, h_ = (int(v) for v in st[i, :4]); B = (slice(y_, y_ + h_), slice(x_, x_ + w_))   # 30.11.2026: nur im Fleck-Kasten (ausserhalb ist lab != i) -> gleiche Pixel, gleiche Reihenfolge
        sel = (lab[B] == i) & maske[B]
        if sel.sum() < min_px: continue
        p = pos[B][sel]; p = p[np.isfinite(p).all(1)]
        out.append({"px": int(sel.sum()), "xyz": np.round(np.median(p, 0), 2).tolist() if len(p) else None,
                    "bbox_px": [int(st[i, 0]), int(st[i, 1]), int(st[i, 2]), int(st[i, 3])]})
    return out


def teil_kern(vis, SMC, mkp, fkp, dF, dM, schwelle, min_px, festbereich, sicht_min=SS.SICHT_MIN):
    """Kern der Bewertung je Teil und Foto (ausgelagert 29.11.2026 fuer den synthetischen Test tools/test_stoer_sicht.py): Teilbereich ms = sichtbarer Bereich
    + 3 px; Stoermaske SMC (True = Stoerer): Pixel darin zaehlen weder als Foto- noch als Modellkante. None = nicht beurteilbar.
    29.11.2026 (Laubfoto fenster_f01, F1 0,94): bleibt nach der Maske weniger als sicht_min des Teilbereichs frei, ist das Foto fuer dieses Teil
    AUSGESCHLOSSEN -> {'ausgeschlossen': True, 'sicht_maske': Anteil}. Ohne Maske (SMC None) unveraendert."""
    ms = cv2.dilate(vis.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    ms, frei, gewertet = SS.zone_maskieren(ms, SMC, sicht_min)   # Stoermaske: Pixel in der Maske zaehlen weder als Foto- noch als Modellkante
    if not gewertet: return dict(ausgeschlossen=True, sicht_maske=round(frei, 3))
    mk_t, fk_t = mkp & ms, fkp & ms
    # FEHLENDES TEIL IM FESTBEREICH (11.11., Dienste a030758: vorher nur 2 von 9 Fotos beurteilt, weil vor glatter Wand kaum Modellkanten):
    # mit --bereich_von zaehlt ein Foto mit genug FOTOkanten auch ohne Modellkanten - Recall ~0 senkt F1, Praezision traegt mit Gewicht mk_px (0) nichts bei.
    if fk_t.sum() < min_px or (mk_t.sum() < min_px and not festbereich): return None
    return dict(ms=ms, mk_t=mk_t, fk_t=fk_t, ok_m=dF[mk_t] < schwelle, ok_f=dM[fk_t] < schwelle, **({"sicht_maske": round(frei, 3)} if frei is not None else {}))



def durchlauf1_gpu(teile, TM, TV, obj, a, R, t, f, cx, cy, W, H, tr, dv, zc, ZL, VERD, C_kam, FEIN, GROESSE, sichtbar):
    """Durchlauf 1 (sichtbare Pixel je Teil) wie die alte Schleife in main, aber die Vollbildmasken (Teiltiefe, fin, vis, Wolkenverdeckung, Vorher-Teil)
    bleiben auf der GPU; zur CPU gehen nur die Ausschnitte (Rasterausschnitt des Teils, +2 px fuer Groesse). Gleiche float32-Rechnung -> bitgleich
    (30.11.2026: vorher je Teil und Foto 2-3 Vollbild-Downloads 12-24 MP + numpy-Vollbildmasken auf einem Kern = Hauptlaufzeit)."""
    import torch
    dev = "cuda" if torch.cuda.is_available() else "cpu"; echt = RK.dreiecke_rastern is _RASTER_ECHT and dev == "cuda"   # Tests ersetzen den Rasterer (numpy) -> torch-CPU
    def tiefe(mm):
        if echt: return RK.dreiecke_rastern(mm, R, t, f, cx, cy, W, H, nur_tiefe=True, tiefe_torch=True)[0]
        return torch.as_tensor(np.asarray(RK.dreiecke_rastern(mm, R, t, f, cx, cy, W, H, nur_tiefe=True)[0]), device=dev)
    def tiefe_fid(mm):
        if echt: return RK.dreiecke_rastern(mm, R, t, f, cx, cy, W, H, als_torch=True, tiefe_torch=True, ohne_pos=True)[:2]
        r = RK.dreiecke_rastern(mm, R, t, f, cx, cy, W, H); return torch.as_tensor(np.asarray(r[0]), device=dev), torch.as_tensor(np.asarray(r[1]), device=dev)
    dvt = torch.as_tensor(np.asarray(dv), device=dev); ymin = xmin = 1 << 30; ymax = xmax = -1
    sk = obj.get("stl_massstab", 87) / 1000.0
    # 03.12.2026 LAUFZEIT (Nutzer: "mehr auf der GPU rechnen"; gemessen Schwabentor 124 Zonen: je Foto ~13 s CPU fuer trimesh-Kopie + Verschiebung +
    # Cache-Hash + Normalen je Teil, GPU-Raster ~9 s): Teil- und Vorher-Tiefe aus RK.NetzVerschoben (Dreiecke (V + tr)[F] auf der GPU, ohne Normalen;
    # bitgleich, tools/test_teil_fotoform_gpu.py Teil 2b + echter Fall im Logbuch). Feinkanten (fid braucht Normalen): Dreiecke/Normalen mit denselben
    # trimesh-Funktionen ohne Netzkopie und Cache-Hash (mit_normalen); trimesh-Kopie nur noch fuer den Schwerpunkt ('blick'), einmal je Teil und
    # Verschiebung. RCPARK_TEILRASTER_GPU=aus = alter Weg.
    netz_gpu = echt and os.environ.get("RCPARK_RASTER_ALT") != "1" and os.environ.get("RCPARK_TEILRASTER_GPU", "an") != "aus"
    trk = np.asarray(tr, np.float64).tobytes()
    def verschoben(basis):
        mm = basis.copy(); mm.apply_translation(tr); return mm
    for tp in teile:
        name = os.path.basename(tp)[:-4]
        if name not in TM:
            m = trimesh.load(tp, force="mesh")
            if not isinstance(m, trimesh.Trimesh) or len(m.faces) == 0: TM[name] = None; continue
            m.apply_scale(sk); TM[name] = m
        if TM[name] is None: continue
        m = None if netz_gpu else verschoben(TM[name])
        dp = tiefe(RK.NetzVerschoben(TM[name], tr) if netz_gpu else m)
        fin = torch.isfinite(dp); vis = fin & (dp <= dvt * 1.003 + 0.03); vis_eigen = None
        vw = 0; vd = None
        if zc is not None:
            vd = VERD.verdeckt(zc, dp, ZL, a.wolke_abs, a.wolke_rel, a.wolke_schliess) & vis; vw = int(vd.sum()); vis &= ~vd
        finu = fin
        if GROESSE: vis_eigen = vis.clone()
        if a.bereich_von:
            if name not in TV:
                pv = os.path.join(a.bereich_von, name + ".stl"); mv_ = trimesh.load(pv, force="mesh") if os.path.exists(pv) else None
                if isinstance(mv_, trimesh.Trimesh) and len(mv_.faces): mv_.apply_scale(sk)
                else: mv_ = None
                TV[name] = mv_
            if TV[name] is not None:
                dpv = tiefe(RK.NetzVerschoben(TV[name], tr) if netz_gpu else verschoben(TV[name]))
                finv = torch.isfinite(dpv); visv = finv & (dpv <= dvt * 1.003 + 0.03)
                if zc is not None: visv &= ~VERD.verdeckt(zc, dpv, ZL, a.wolke_abs, a.wolke_rel, a.wolke_schliess)
                vis = vis | visv; finu = fin | finv; del dpv, finv, visv
        if int(vis.sum()) < 200: continue
        ry, rx = torch.nonzero(finu.any(1)).flatten(), torch.nonzero(finu.any(0)).flatten()
        by0, by1, bx0, bx1 = int(ry[0]), int(ry[-1]) + 1, int(rx[0]), int(rx[-1]) + 1
        B = (slice(by0, by1), slice(bx0, bx1)); vis_c = vis[B].cpu().numpy()
        mf = None
        if FEIN:
            d2, fid2 = tiefe_fid(RK.NetzVerschoben(TM[name], tr).mit_normalen() if netz_gpu else m)
            fn = np.asarray(TM[name].face_normals, np.float32)
            mf = feinkanten_modell(d2[B].cpu().numpy(), fid2[B].cpu().numpy(), fn); del d2, fid2
            zt = float(np.median(dp[B].cpu().numpy()[vis_c])); mf = (mf, FEIN_TOL_M * f / max(zt, 1e-3))
        gr = None
        if GROESSE and vis_eigen is not None and int(vis_eigen.sum()) >= 200:
            gy0, gy1, gx0, gx1 = max(0, by0 - 2), min(H, by1 + 2), max(0, bx0 - 2), min(W, bx1 + 2); G = (slice(gy0, gy1), slice(gx0, gx1))
            gr = dict(box=(gy0, gy1, gx0, gx1), fin=fin[G].cpu().numpy(), vis=vis_eigen[G].cpu().numpy(),
                      dp=dp[G].cpu().numpy().astype(np.float32), dv=np.asarray(dv[gy0:gy1, gx0:gx1], np.float32))
        zs_ = TM[name].__dict__.setdefault("_rc_schwerpunkt", {})   # Schwerpunkt des VERSCHOBENEN Teils (wie bisher m.centroid), je Verschiebung einmal
        if trk not in zs_: zs_[trk] = (m if m is not None else verschoben(TM[name])).centroid
        _bl = C_kam - zs_[trk]; _bl = (_bl / (np.linalg.norm(_bl) + 1e-12)).round(3).tolist()
        sichtbar[name] = dict(blick=_bl, gr=gr, mf=mf, vis=vis_c, vd=vd[B].cpu().numpy() if (a.bilder and zc is not None) else None, vw=vw, box=(by0, by1, bx0, bx1))
        ymin, ymax, xmin, xmax = min(ymin, by0), max(ymax, by1), min(xmin, bx0), max(xmax, bx1)
        del dp, fin, vis, vd, finu, vis_eigen
    del dvt
    return ymin, ymax, xmin, xmax


ARB_RAM_MB = 2500    # gemessen 30.11.2026 (Kindprozess 24-MP-Fotos, Schwabentor 27 Zonen): RSS-Spitze je Kind, siehe Bericht
ARB_VRAM_MB = 2300   # 02.12.2026 GEMESSEN (Kette 1201g, 4 Kinder: 1378-2158 MiB, Summe 7,7 GB von 8,19 -> 236 OOM-Warteschleifen, 0 Teile beurteilt); vorher 1500 = Kette blockierte sich selbst


def arbeiter_zahl(wunsch):
    """Zahl der Kindprozesse: Zahl oder 'auto' = min(4, P-Kerne/4, freier RAM / ARB_RAM_MB, (freier VRAM - Reserve) / ARB_VRAM_MB), mind. 1."""
    if str(wunsch) != "auto": return max(1, int(wunsch))
    if RK.dreiecke_rastern is not _RASTER_ECHT or FD.main is not _FD_MAIN_ECHT: return 1   # Ersetzungen im Prozess (Tests) sehen Kinder nicht -> ein Prozess
    try:
        ram = int(next(l for l in open("/proc/meminfo") if l.startswith("MemAvailable")).split()[1]) // 1024
        import subprocess as _sp
        vr = float(_sp.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.split()[0])
        gmb = os.environ.get("RCPARK_GPU_MB")   # Kettenbuchung (stufen_parallel): Deckel fuer diesen Prozess
        if gmb: vr = min(vr, float(gmb))
        kerne = len(os.sched_getaffinity(0))
        return max(1, min(4, kerne // 4, (ram - 1500) // ARB_RAM_MB, int((vr - 500) // ARB_VRAM_MB)))
    except Exception: return 1


def _kind_starten(args, env):
    """Kindprozess starten (Test ersetzt das durch einen Aufruf im selben Prozess)."""
    import subprocess as _sp
    return _sp.Popen([sys.executable, "-W", "ignore", "-I", os.path.abspath(__file__)] + args, env=env, cwd=R0)


def kinder_messen(argv_liste, a, offen, n, erg, teil_namen, TEIL):
    """Fotos 'offen' reihum auf n Kindprozesse (teil_fotoform --arbeiter 1, eigene --aus mit Wiederaufnahme) verteilen und die Ergebnisse in
    FOTOREIHENFOLGE einsortieren: erg["fotos"], erg["teile"][teil][foto] (je Foto in Teilreihenfolge wie die Schleife), Stoermasken-Listen -> gleicher Bericht
    wie der Einzelprozess (gleiche Schluesselreihenfolge, gleiche Zahlen)."""
    import tempfile as _tf
    basis = (a.aus + ".kind") if a.aus else os.path.join(_tf.mkdtemp(prefix="tff_kind_", dir="/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else None), "k")
    kerne = sorted(os.sched_getaffinity(0)); p_kerne = [c for c in kerne if c < 16] or kerne   # P-Kerne 0-15 (Rechner-Regel: CPU-Jobs nicht auf E-Kerne)
    faeden = max(1, len(p_kerne) // n)
    env = dict(os.environ, RCPARK_GPU_SLOT=os.environ.get("RCPARK_GPU_SLOT") or "kind", TFF_KIND_FAEDEN=str(faeden), OMP_NUM_THREADS=str(faeden),
               PYTORCH_CUDA_ALLOC_CONF=os.environ.get("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True"))
    if os.environ.get("RCPARK_GPU_MB"): env["RCPARK_GPU_MB"] = str(int(float(os.environ["RCPARK_GPU_MB"]) // n))
    procs = []
    print(f"teil_fotoform: {len(offen)} Fotos auf {n} Kindprozesse ({faeden} Faeden je Kind, Kerne {p_kerne[0]}-{p_kerne[-1]})", flush=True)
    for i in range(n):
        fs = offen[i::n]
        if not fs: continue
        aus_i = f"{basis}{i}.json"
        pr = _kind_starten(argv_liste + ["--fotos", ",".join(fs), "--aus", aus_i, "--arbeiter", "1"], env)
        try:
            if pr.pid: os.sched_setaffinity(pr.pid, p_kerne)
        except OSError: pass
        procs.append((pr, aus_i, fs))
    fehler = []
    for pr, aus_i, fs in procs:
        if pr.wait() != 0: fehler.append(f"Kind {aus_i}: rc {pr.returncode}")
    if fehler: raise RuntimeError("teil_fotoform Kindprozesse fehlgeschlagen: " + "; ".join(fehler))
    K = {}
    for pr, aus_i, fs in procs:
        e_ = json.load(open(aus_i))
        if e_.get("stl_sha") != erg["stl_sha"]: raise RuntimeError(f"Kind {aus_i}: anderes STL")
        for nr in fs: K[nr] = e_
    reihe = list(teil_namen) + [n_ for n_ in (erg.get("phantom") or []) if n_ not in teil_namen]
    for nr in offen:
        e_ = K[nr]
        if nr in e_["fotos"]: erg["fotos"][nr] = e_["fotos"][nr]
        for k_ in ("stoermaske_fehlt", "stoermaske_genutzt"):
            if k_ in erg and nr in (e_.get(k_) or []): erg[k_].append(nr)
        for name in reihe:
            if "stoermaske_ausgeschlossen" in erg and nr in ((e_.get("stoermaske_ausgeschlossen") or {}).get(name) or {}):
                erg["stoermaske_ausgeschlossen"].setdefault(name, {})[nr] = e_["stoermaske_ausgeschlossen"][name][nr]
            v = (e_["teile"].get(name) or {}).get(nr)
            if isinstance(v, dict): erg["teile"].setdefault(name, {})[nr] = v
    if TEIL:
        with open(TEIL + ".neu", "w") as f_: json.dump(erg, f_, ensure_ascii=False)
        os.replace(TEIL + ".neu", TEIL)
    for pr, aus_i, fs in procs:
        for q in (aus_i, aus_i + ".teil"):
            if os.path.exists(q): os.remove(q)

def stoermaske_standard():
    """Standard des Schalters --stoermaske: seit 29.11.2026 'an' (tools/stoer_sicht.modus, RCPARK_STOERMASKE=aus = alter Weg fuer A/B).
    Ohne Maskendatei fuer ein Foto: Zahlen wie ohne Maske, aber Warnzeile + erg['stoermaske_fehlt'] (nie still)."""
    return SS.modus()


def objekt_name(o):
    """Objekt-NAME (Ordner unter modelle/). 24.11.2026 (Kette 1122zb, Stufe konvergenz): konvergenz.py gab den Pfad 'modelle/<obj>/objekt.json' (wie alle
    anderen Werkzeuge dort) -> 'modelle/modelle/<obj>/objekt.json/objekt.json' FileNotFoundError, feines F1 aller Seiten 'kein Beleg (Datendecke)'.
    Pfad auf eine objekt.json -> Name ihres Ordners; sonst unveraendert."""
    if o.endswith(".json"):
        d = os.path.dirname(os.path.abspath(o)); n = os.path.basename(d)
        if os.path.abspath(os.path.join(R0, "modelle", n)) != d: print(f"WARNUNG: {o} liegt nicht unter {R0}/modelle - gelesen wird {R0}/modelle/{n}/objekt.json", file=sys.stderr)
        return n
    return o


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--teile_dir"); ap.add_argument("--fotos")
    ap.add_argument("--stl"); ap.add_argument("--schwelle", type=float, default=0.4, help="Anteil der Kappe (0,35 m): 0,4 = 0,14 m")
    ap.add_argument("--min_px", type=int, default=150, help="Mindestzahl Kantenpixel je Teil und Foto, sonst nicht beurteilbar")
    ap.add_argument("--sigma_fest", choices=["an", "aus"], default=os.environ.get("RCPARK_SIGMA_FEST", "aus"), help="dmed/sigma je Foto aus Referenz-STL (Metrik v3, Standard) statt aus dem aktuellen Modell (v2)")
    ap.add_argument("--sigma_dir", default=os.environ.get("RCPARK_SIGMA_DIR"), help="Ordner mit ref.stl und dmed_*.json (Standard /media/oem/scan/rc-park_tmp/fotoform_cache/sigma_<objekt>)")
    ap.add_argument("--stoermaske", choices=["an", "aus"], default=stoermaske_standard(),
                    help="Stoermaske (tools/foto_stoermaske.py: Menschen/Fahrzeuge/Schilder/Moebel/Pflanzen/Baeume/Fahnen): Foto- UND Modellkantenpixel in der Maske zaehlen nicht; Foto fuer ein Teil ausgeschlossen, wenn < stoer_sicht.SICHT_MIN frei. Standard an seit 29.11.2026 (ohne Maskendatei bitgleich + Warnzeile); RCPARK_STOERMASKE=aus = alter Weg")
    ap.add_argument("--stoermaske_dir", default=os.environ.get("RCPARK_STOERMASKE_DIR"), help="Maskenordner (Standard /media/oem/scan/rc-park_tmp/stoermaske); Dateien <dir>/<objekt>/<foto>.png")
    ap.add_argument("--stoermaske_objekt", help="Objektname der Masken (Standard = objekt; Spiegel-Objekte wie _dv_<obj>_<pid> des Dreiervergleichs lesen die Masken des Originals)")
    ap.add_argument("--fein", choices=["an", "aus"], default=os.environ.get("RCPARK_FEIN", "an"), help="Nebenzahl f1_fein (voll aufgeloeste Kanten, Hauptzahl F1 unveraendert); auch RCPARK_FEIN=aus")
    ap.add_argument("--fein_n", type=int, default=5, help="SPEC_FEINSUCHE: Zahl der groessten Fein-Fehlflecken je Teil und Foto (Standard 5 war an 32/36 Fotos ausgeschoepft: kleinste Fleck ~1000 px)"); ap.add_argument("--fein_min_px", type=int, default=30)
    ap.add_argument("--fein_rand_m", type=float, default=0.0, help="SPEC_FEINSUCHE: > 0 = Zusatzfeld flecken_fein_rand (Feinkanten bis diesen Abstand in METERN ausserhalb der Modellsilhouette, z. B. Drachen vor Himmel; Weltpunkt = naechster Modelltreffer); 0 = aus, Hauptzahlen unberuehrt")
    ap.add_argument("--groesse", choices=["an", "aus"], default=os.environ.get("RCPARK_GROESSE", "an"),
                    help="29.11.2026 (Nutzer: Uhr-Ziffern zu klein, 'gilt fuer alle Formen'): zusaetzlich zur Passung die RICHTUNG - vorzeichenbehafteter Abstand Modellsilhouette -> "
                         "Fotokante (tools/kante_signiert.py; + = Modell zu gross, - = zu klein) als Feld 'groesse' je Teil und Foto. Hauptzahlen unberuehrt; RCPARK_GROESSE=aus = ohne")
    ap.add_argument("--aus"); ap.add_argument("--bilder", action="store_true", help="je Teil+Foto Ausschnitt mit gruen/rot/gelb nach audit/teil_fotoform/")
    ap.add_argument("--teil_fotos", help="02.12.2026 (KET52 Laufzeit): JSON-Datei {teil: [fotos]} - ein Teil wird NUR in seinen Fotos gerastert/gemessen "
                    "(Teile ohne Eintrag: alle Fotos). Spart die Raster aller Zonen in fremden Fotos (gemessen 48 s je Foto bei 89 Zonen, GPU 100 %%)")
    ap.add_argument("--nur", help="nur diese Teile (Komma), z. B. das Kreis-Ziel"); ap.add_argument("--etikett", default="", help="Zusatz im Bildnamen (vorher/nachher)")
    ap.add_argument("--bilder_dir", help="Bilder hierhin statt modelle/<objekt>/audit/teil_fotoform (Kreis: Datenplatte, nicht ins Repo)")
    ap.add_argument("--wolke_verdeckung", choices=["an", "aus"], default=os.environ.get("RCPARK_WOLKE_VERDECKUNG", "an"),
                    help="Fotowolken-Verdeckung (tools/wolke_verdeckung.py, Metrik v2): Teilpixel hinter gestuetzter Wolke gelten als verdeckt. Auch RCPARK_WOLKE_VERDECKUNG=aus")
    ap.add_argument("--wolke", help="Fotowolke (npy, Rahmen = Kamerarahmen); Standard objekt.json kreis.wolke, sonst lot2-Wolke")
    ap.add_argument("--wolke_abs", type=float, default=0.5, help="Verdeckung ab Tiefenunterschied > max(abs, rel x Teiltiefe) [m]"); ap.add_argument("--wolke_rel", type=float, default=0.05)
    ap.add_argument("--wolke_schliess", type=int, default=int(os.environ.get("RCPARK_WOLKE_SCHLIESS", "10")), help="Schliessradius in Zellen (Luecken zwischen verdeckenden Wolkenpunkten fuellen)")
    ap.add_argument("--bereich_von", help="Teile-Verzeichnis VORHER (STLs gleichen Namens): Teilbereich (ROI) = Vereinigung aus vorher- und nachher-Teil, Recall zaehlt Fotokanten in der Vereinigung "
                    "(Schrumpf-Falle: gekuerztes Teil -> weniger Fotokanten im Bereich -> F1 steigt trivial). Verdeckung des Vorher-Teils gegen das NACHHER-Modell (ANNAHME: Verdecker unveraendert)")
    ap.add_argument("--arbeiter", default=os.environ.get("RCPARK_TFF_ARBEITER", "auto"),
                    help="30.11.2026 Laufzeit: Fotos parallel in N Kindprozessen (je Foto unabhaengig, Bericht bitgleich, tools/test_teil_fotoform_gpu.py); "
                         "auto = nach freiem RAM/VRAM und Kernen (max 4), 1 = alter Weg in einem Prozess")
    argv_liste = list(sys.argv[1:] if argv is None else argv)
    a = ap.parse_args(argv)
    if os.environ.get("TFF_KIND_FAEDEN"):   # Kindprozess: Fadenzahl begrenzen (sonst N x alle Kerne fuer OpenCV/torch)
        cv2.setNumThreads(int(os.environ["TFF_KIND_FAEDEN"]))
    a.objekt = objekt_name(a.objekt)
    objp = os.path.join(R0, "modelle", a.objekt, "objekt.json"); obj = json.load(open(objp))
    stl = a.stl or os.path.join(R0, obj["stl"])
    td = a.teile_dir
    if not td:
        from pfade import temp_ordner; td = temp_ordner("tff_")      # 22.11.2026: Teile-STLs lagen nach jedem Foto-F1 in /tmp (Root) und blieben liegen
        subprocess.run(obj["generator"], shell=True, cwd=R0, env=dict(os.environ, BAUTEILE_AUS=td), check=True, capture_output=True)
    teile = sorted(glob.glob(os.path.join(td, "*.stl")))
    if a.nur: teile = [p for p in teile if os.path.basename(p)[:-4] in a.nur.split(",")]   # Kreis-Tor: nur das Ziel-Teil (Verdeckung trotzdem gegen das ganze Modell)
    # PHANTOM (11.11., Foto-Tor fuer NEUE Teile): ein --nur-Teil, das es im Vorher-Stand nicht gibt, aber in --bereich_von (Nachher-Teile), wird im
    # Bildbereich gemessen, den es NACHHER einnaehme (sichtbar vor dem Vorher-Modell); Modellkanten = Vorher-Modell. Bestehende Teile unveraendert.
    phantom = []
    if a.nur and a.bereich_von:
        da = {os.path.basename(p)[:-4] for p in teile}
        for nm in a.nur.split(","):
            pb = os.path.join(a.bereich_von, nm + ".stl")
            if nm not in da and os.path.exists(pb): teile.append(pb); phantom.append(nm)
    fotos = a.fotos.split(",") if a.fotos else sorted(os.path.basename(p)[2:-5] for p in glob.glob(os.path.join(os.path.dirname(objp), "messprotokoll", "K-*.json"))
                                                      if __import__("kamera_rahmen").kamera_ok(p, (json.load(open(p)).get("kamera") or {}), os.path.dirname(p)))      # 23.11.2026: alter Rahmen raus
    bd = a.bilder_dir or os.path.join(os.path.dirname(objp), "audit", "teil_fotoform"); os.makedirs(bd, exist_ok=True)
    import hashlib, time
    erg = {"objekt": a.objekt, "stl_sha": hashlib.sha256(open(stl, "rb").read()).hexdigest()[:16], "bilder_dir": bd, "schwelle_m": round(a.schwelle * 0.35, 3), "fotos": {}, "teile": {}}
    # METRIK-VERSION (Cache-Schluessel!): Formlisten verschiedener Metrik duerfen NIE verglichen werden (bauteil_kreis/fotoform_auffrischen pruefen 'metrik').
    VERD = None
    if a.wolke_verdeckung == "an":
        import wolke_verdeckung as WV
        wp = a.wolke or obj.get("kreis", {}).get("wolke") or "/media/oem/scan/rc-park_null/wolke_gemeinsam/lot2/j_voll_lot2.npy"
        if os.path.exists(wp): VERD = WV.Verdecker(np.load(wp, mmap_mode="r")); erg["wolke"] = wp
        else: print("WARNUNG: Wolke fehlt, Verdeckung aus:", wp, flush=True)
    SIG = None
    if a.sigma_fest == "an":
        if os.environ.get("TFF_LANGSAM") == "1": raise SystemExit("TFF_LANGSAM=1 geht nur mit --sigma_fest aus")
        sd = a.sigma_dir or os.path.join(__import__("pfade").cache_ordner("fotoform_cache") if os.path.isdir("/media/oem/scan") else tempfile.gettempdir(), "sigma_" + a.objekt); os.makedirs(sd, exist_ok=True)
        rp = os.path.join(sd, "ref.stl")
        if not os.path.exists(rp):   # erster Lauf friert das aktuelle Haupt-STL ein (atomar; wer zuerst kommt, gewinnt - danach nie wieder aendern)
            tp_ = rp + f".{os.getpid()}.tmp"; _sh0 = __import__("shutil"); _sh0.copyfile(stl, tp_)
            try: os.link(tp_, rp)
            except FileExistsError: pass
            os.remove(tp_)
        SIG = dict(dir=sd, ref=rp, ref_sha=hashlib.sha256(open(rp, "rb").read()).hexdigest()[:16]); erg["sigma_fest"] = SIG["ref_sha"]
    erg["metrik"] = METRIK_V3 if SIG else METRIK; erg["wolke_verdeckung"] = "an" if VERD is not None else "aus"   # aus = Vergleichslauf, nie mit "an"-Listen mischen
    FEIN = a.fein == "an"; GROESSE = a.groesse == "an"
    if GROESSE: erg["metrik_groesse"] = "kante_signiert_v1"
    if FEIN: erg["metrik_fein"] = METRIK_FEIN
    SM_ON = a.stoermaske == "an"
    if SM_ON:
        import foto_stoermaske as FS
        # 29.11.2026: Etikett '_stoermaske' erst am Ende und nur, wenn mindestens EIN Foto maskiert gemessen wurde (ohne Maskendatei = alte Zahlen, altes Etikett, aber Warnzeile)
        erg["stoermaske"] = a.stoermaske_dir or FS.CACHE; erg["stoermaske_fehlt"] = []; erg["stoermaske_genutzt"] = []; erg["stoermaske_ausgeschlossen"] = {}
        SM_OBJ = a.stoermaske_objekt or a.objekt
    if phantom: erg["phantom"] = phantom   # nur Bereich des Nachher-Teils, Vorher-Modell ohne dieses Teil
    if a.bereich_von: erg["bereich_von"] = a.bereich_von   # F1 in Vereinigungsbereich: NICHT mit Listen ohne dieses Feld vergleichen/mischen (nur vorher/nachher-Paar eines Tors)
    _td = "/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan") else None   # nie Root-Platte (10.11.: 76 Reste = 4,1 GB in /tmp, Root 5 GB)
    if _td: os.makedirs(_td, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="tff_k_", dir=_td)
    import atexit, shutil as _sh; atexit.register(_sh.rmtree, tmp, True)   # auch bei Abbruch per Ausnahme aufraeumen
    TM = {}; TV = {}
    TFO = {k: set(v) for k, v in json.load(open(a.teil_fotos)).items()} if a.teil_fotos else None
    def teile_von(nr):   # --teil_fotos: nur die Teile, zu deren Fotosatz dieses Foto gehoert
        if TFO is None: return teile
        return [tp for tp in teile if os.path.basename(tp)[:-4] not in TFO or nr in TFO[os.path.basename(tp)[:-4]]]
    def foto_bewerten(nr):
            kp = FF.k_datei(objp, obj, R0, nr)
            if not kp: return
            K = json.load(open(kp)); kk = K["kamera"]
            bild = glob.glob(os.path.join(R0, obj["fotos_dir"], nr + ".*")) or glob.glob(os.path.join(R0, obj["fotos_dir"], nr + "_*")) or __import__("pfade").foto_aus_k(kk)   # 28.11.2026: Zusatzfotos (kameras_zusatz.py)   # 22.11.2026: Kettenfotos heissen <nr>.jpg (ohne _-Zusatz) - vorher still "0 Teile beurteilt"; genauer Name zuerst (wie flaeche_ortho), sonst traf <nr>_2.jpg
            if not bild: erg["fotos"][nr] = "kein Foto in fotos_dir"; return
            im0, K = FD.foto_skalieren(cv2.imread(bild[0]), K); kk = K["kamera"]; H, W = im0.shape[:2]; im0_voll = im0   # RCPARK_FOTO_SKALA (Standard 1 = unveraendert)
            voll = os.path.join(tmp, f"voll_{W}x{H}.png"); cv2.imwrite(voll, np.full((H, W), 255, np.uint8)) if not os.path.exists(voll) else None
            npz = os.path.join(tmp, f"k_{nr}.npz")
            # SCHNELLWEG (10.11. abends, bitgleich geprueft - TFF_LANGSAM=1 = alter Weg, TFF_PRUEF=1 = beide Wege vergleichen): foto_diff gibt Raster und
            # Kostenkarte im Speicher zurueck und hoert nach der Kostenkarte auf (Bericht/Bilder/zweites Vollraster/npz entfallen).
            schnell = os.environ.get("TFF_LANGSAM") != "1"
            FD._RUECK = ({"nur_kosten": os.environ.get("TFF_PRUEF") != "1", **({"sigma_fest": SIG} if SIG else {})}) if schnell else None
            FD._STOER = dict(an=SM_ON, dir=a.stoermaske_dir, objekt=(a.stoermaske_objekt or a.objekt))   # 29.11.2026: Stoermaske auch in foto_diff (Kostenkarte), Masken des Originals
            try:
                FD.main([objp, nr, "--stl", stl, "--bewertung-maske", voll, "--kostenkarte", npz, "--aus", tmp])
            except BaseException as ex:
                if 'out of memory' in str(ex).lower(): raise
                erg["fotos"][nr] = f"foto_diff fehlgeschlagen: {str(ex)[:120]}"; return
            finally:
                rueck, FD._RUECK = FD._RUECK, None; FD._STOER = None
            if schnell and rueck and "kosten" in rueck:
                Z = rueck["kosten"]
            elif os.path.exists(npz): Z = np.load(npz)
            else: erg["fotos"][nr] = "keine Kostenkarte (zu wenig Kanten)"; return
            mkp, fkp, dF16, dM16 = Z["mkp"], Z["fkp"], Z["dF"], Z["dM"]
            # Hoehen-Wert: Abstaende nur zwischen WAAGERECHTEN Kanten, gleiche Einheit wie dF (Kappe in Pixeln aus dF zurueckgerechnet; Median ueber das GANZE Bild -> nicht beschneidbar)
            _dtF = Z["dFp"] if (hasattr(Z, "keys") and "dFp" in Z) else cv2.distanceTransform((~fkp).astype(np.uint8), cv2.DIST_L2, 5); _dF = dF16.astype(np.float32); _s = (_dF > 0.05) & (_dF < 0.95) & mkp
            kap = float(np.median(_dtF[_s] / _dF[_s])) if _s.sum() > 20 else None
            del _dtF, _dF, _s
            R, t, f, _, _ = FF.kamera_laden(K, obj, nr, R0, W, H); cx, cy = float(kk.get("cx", W / 2)), float(kk.get("cy", H / 2))
            tr = rahmen(stl, obj, kk)
            C_kam = -np.asarray(R, float).T @ np.asarray(t, float).ravel()   # Kamerazentrum (x_kam = R X + t, render_kern)
            zc = None
            if VERD is not None and "rahmen_verschiebung" in kk:   # Wolke nur im Kamerarahmen (K-Datei traegt ihren Rahmen), sonst wie bisher
                ZL = max(2, int(round(12 * float(os.environ.get("RCPARK_FOTO_SKALA") or 1.0)))); zc = VERD.zkarte(R, t, f, cx, cy, W, H, zelle=ZL)
            if schnell and rueck and "depth" in rueck and os.environ.get("TFF_PRUEF") != "1":
                dv, pos = rueck["depth"], rueck["pos"]   # Vollraster aus foto_diff (gleiches Netz, gleiche Kamera) statt zweitem Raster; pos bleibt auf der GPU, nur der Ausschnitt geht zur CPU
            else:
                mv = trimesh.load(stl, force="mesh"); mv.apply_scale(obj.get("stl_massstab", 87) / 1000.0); mv.apply_translation(tr)
                dv, _, pos = RK.dreiecke_rastern(mv, R, t, f, cx, cy, W, H)
                if schnell and rueck and "depth" in rueck:   # TFF_PRUEF: Schnellweg muss bitgleich sein
                    print(f"PRUEF {nr}: depth gleich {np.array_equal(dv, rueck['depth'], equal_nan=True)}, pos gleich {np.array_equal(pos, rueck['pos'].cpu().numpy(), equal_nan=True)}", flush=True)
            erg["fotos"][nr] = {"mk_px": int(mkp.sum()), "fk_px": int(fkp.sum()), **({k: round(v, 9) for k, v in rueck["dmed_info"].items()} if (rueck and rueck.get("dmed_info")) else {})}
            # ---- Durchlauf 1: sichtbare Pixel je Teil (nur im Rasterausschnitt des Teils gespeichert) ----
            sichtbar = {}; ymin = xmin = 1 << 30; ymax = xmax = -1
            if os.environ.get("TFF_ALT_SCHLEIFE") != "1":   # 30.11.2026 Laufzeit: Teilmasken auf der GPU, nur Ausschnitte zur CPU (bitgleich, tools/test_teil_fotoform_gpu.py)
                ymin, ymax, xmin, xmax = durchlauf1_gpu(teile_von(nr), TM, TV, obj, a, R, t, f, cx, cy, W, H, tr, dv, zc, ZL if zc is not None else None, VERD, C_kam, FEIN, GROESSE, sichtbar)
            for tp in (teile_von(nr) if os.environ.get("TFF_ALT_SCHLEIFE") == "1" else []):
                name = os.path.basename(tp)[:-4]
                if name not in TM:
                    m = trimesh.load(tp, force="mesh")
                    if not isinstance(m, trimesh.Trimesh) or len(m.faces) == 0: TM[name] = None; continue
                    m.apply_scale(obj.get("stl_massstab", 87) / 1000.0); TM[name] = m
                if TM[name] is None: continue
                m = TM[name].copy(); m.apply_translation(tr)
                dp = RK.dreiecke_rastern(m, R, t, f, cx, cy, W, H, nur_tiefe=True)[0]
                fin = np.isfinite(dp); vis = fin & (dp <= dv * 1.003 + 0.03); vis_eigen = None
                vw = 0; vd = None
                if zc is not None:
                    vd = VERD.verdeckt(zc, dp, ZL, a.wolke_abs, a.wolke_rel, a.wolke_schliess) & vis; vw = int(vd.sum()); vis &= ~vd   # Fotowolke vor dem Teil = verdeckt
                finu = fin
                if GROESSE: vis_eigen = vis.copy()   # nur das EIGENE Teil (ohne Vereinigung mit dem Vorher-Teil) bestimmt die Modellsilhouette
                if a.bereich_von:   # Vereinigung mit dem sichtbaren Bereich des Vorher-Teils (gleicher Bildbereich vorher/nachher)
                    if name not in TV:
                        pv = os.path.join(a.bereich_von, name + ".stl"); mv_ = trimesh.load(pv, force="mesh") if os.path.exists(pv) else None
                        if isinstance(mv_, trimesh.Trimesh) and len(mv_.faces): mv_.apply_scale(obj.get("stl_massstab", 87) / 1000.0)
                        else: mv_ = None
                        TV[name] = mv_
                    if TV[name] is not None:
                        mv2 = TV[name].copy(); mv2.apply_translation(tr); dpv = RK.dreiecke_rastern(mv2, R, t, f, cx, cy, W, H, nur_tiefe=True)[0]
                        finv = np.isfinite(dpv); visv = finv & (dpv <= dv * 1.003 + 0.03)
                        if zc is not None: visv &= ~VERD.verdeckt(zc, dpv, ZL, a.wolke_abs, a.wolke_rel, a.wolke_schliess)
                        vis = vis | visv; finu = fin | finv
                if vis.sum() < 200: continue
                ry, rx = np.flatnonzero(finu.any(1)), np.flatnonzero(finu.any(0)); by0, by1, bx0, bx1 = int(ry[0]), int(ry[-1]) + 1, int(rx[0]), int(rx[-1]) + 1   # Rasterausschnitt des Teils (vis liegt darin)
                mf = None
                if FEIN:   # Feinkanten des Teils (eigener Voll-Raster mit Dreiecksnummern; Tiefe bitgleich zum nur_tiefe-Raster)
                    d2, fid2, _ = RK.dreiecke_rastern(m, R, t, f, cx, cy, W, H)
                    fn = np.asarray(TM[name].face_normals, np.float32)
                    mf = feinkanten_modell(d2[by0:by1, bx0:bx1], fid2[by0:by1, bx0:bx1], fn); del d2, fid2
                    zt = float(np.median(dp[by0:by1, bx0:bx1][vis[by0:by1, bx0:bx1]])); mf = (mf, FEIN_TOL_M * f / max(zt, 1e-3))
                gr = None
                if GROESSE and vis_eigen is not None and vis_eigen.sum() >= 200:   # Ausschnitt + 2 px Rand: Aussennachbarn der Silhouette
                    gy0, gy1, gx0, gx1 = max(0, by0 - 2), min(H, by1 + 2), max(0, bx0 - 2), min(W, bx1 + 2)
                    gr = dict(box=(gy0, gy1, gx0, gx1), fin=fin[gy0:gy1, gx0:gx1].copy(), vis=vis_eigen[gy0:gy1, gx0:gx1].copy(),
                              dp=dp[gy0:gy1, gx0:gx1].astype(np.float32), dv=np.asarray(dv[gy0:gy1, gx0:gx1], np.float32))
                _bl = C_kam - m.centroid; _bl = (_bl / (np.linalg.norm(_bl) + 1e-12)).round(3).tolist()   # 29.11.: Blickrichtung Teil->Kamera (rueckprojektion: mind. 3 Richtungen)
                sichtbar[name] = dict(blick=_bl, gr=gr, mf=mf, vis=vis[by0:by1, bx0:bx1].copy(), vd=vd[by0:by1, bx0:bx1].copy() if (a.bilder and zc is not None) else None, vw=vw, box=(by0, by1, bx0, bx1))
                ymin, ymax, xmin, xmax = min(ymin, by0), max(ymax, by1), min(xmin, bx0), max(xmax, bx1)
            if not sichtbar: return
            # ---- gemeinsamer Ausschnitt C: alle Teile + Rand (Dilatation 3, Richtungsfilter ~22, Abstandskappe kap, Bildrand 40) ----
            pad = max(int((kap or 0) * 1.1) + 4, 60) + 30
            cy0, cy1, cx0, cx1 = max(0, ymin - pad), min(H, ymax + pad), max(0, xmin - pad), min(W, xmax + pad)
            C = (slice(cy0, cy1), slice(cx0, cx1))
            SMC = None
            if SM_ON:
                _sm = FS.maske_laden(SM_OBJ, nr, W, H, a.stoermaske_dir or FS.CACHE, kk=kk)
                if _sm is None: erg["stoermaske_fehlt"].append(nr); print(f"WARNUNG: keine Stoermaske fuer {nr} (Foto unmaskiert gemessen)", flush=True)
                else: SMC = _sm[C]; erg["stoermaske_genutzt"].append(nr)
            ent_c = FF.foto_entzerren(im0_voll, kk)[0][C] if (FEIN or GROESSE) else None
            gray_c = cv2.cvtColor(ent_c, cv2.COLOR_BGR2GRAY) if ent_c is not None else None   # Fotokanten wie foto_diff aus dem ENTZERRTEN Foto (Renderer = Lochkamera)
            mkp, fkp = mkp[C], fkp[C]; dF, dM = dF16[C].astype(np.float32), dM16[C].astype(np.float32); im0 = im0[C]
            pos = pos[cy0:cy1, cx0:cx1]; pos = pos.cpu().numpy() if hasattr(pos, "cpu") else np.ascontiguousarray(pos)
            if kap:
                mkh, mkv = richtungen(mkp); fkh, fkv = richtungen(fkp)
                dFh = np.minimum(cv2.distanceTransform((~fkh).astype(np.uint8), cv2.DIST_L2, 5), kap) / kap
                dMh = np.minimum(cv2.distanceTransform((~mkh).astype(np.uint8), cv2.DIST_L2, 5), kap) / kap
                dFv = np.minimum(cv2.distanceTransform((~fkv).astype(np.uint8), cv2.DIST_L2, 5), kap) / kap
                dMv = np.minimum(cv2.distanceTransform((~mkv).astype(np.uint8), cv2.DIST_L2, 5), kap) / kap
            HC, WC = mkp.shape
            # 02.12.2026 LAUFZEIT (KET52, gemessen scratch bench_zone.py, Foto 4000x3000): Durchlauf 2 rechnete JE ZONE auf dem ganzen gemeinsamen
            # Ausschnitt C (Canny, 3-4 Abstandstransformationen, Dilatation, Bildkopien) = 480 ms je Zone, 89 Zonen = 43 s je Foto; im Fenster
            # Zonenkasten + Rand 8 ms. Rand FENSTER_RAND_PX + Feinrand + Toleranz: alle Masken (ms, ms2, Bilder +-40 px) liegen ganz im Fenster ->
            # gleiche Zahlen (Abstandstransformation nur gegen > tolpx geprueft, Canny im Fenster aus dem je Foto einmal geglaetteten Bild: 0 von
            # 308 260 Kantenpixeln verschieden). TFF_ALT_DURCHLAUF2=1 = alter Weg (tools/test_teil_fotoform_gpu.py vergleicht beide).
            fenster_an = os.environ.get("TFF_ALT_DURCHLAUF2") != "1"
            mkp_C, fkp_C, dF_C, dM_C, im0_C, pos_C, SMC_C, gray_C, ent_C = mkp, fkp, dF, dM, im0, pos, SMC, gray_c, ent_c
            if kap: mkh_C, mkv_C, fkh_C, fkv_C, dFh_C, dMh_C, dFv_C, dMv_C = mkh, mkv, fkh, fkv, dFh, dMh, dFv, dMv
            posn_C = None
            for name, sv in sichtbar.items():
                by0, by1, bx0, bx1 = sv["box"]
                if fenster_an:
                    rnd = FENSTER_RAND_PX + ((max(3, int(round(a.fein_rand_m * sv["mf"][1] / FEIN_TOL_M))) if a.fein_rand_m > 0 else 0) + int(np.ceil(sv["mf"][1])) if (FEIN and sv["mf"] is not None) else 0)
                    wy0, wy1, wx0, wx1 = max(0, by0 - cy0 - rnd), min(HC, by1 - cy0 + rnd), max(0, bx0 - cx0 - rnd), min(WC, bx1 - cx0 + rnd)
                else: wy0, wy1, wx0, wx1 = 0, HC, 0, WC
                Wn = (slice(wy0, wy1), slice(wx0, wx1)); oy, ox = cy0 + wy0, cx0 + wx0   # Fensterursprung in Bildkoordinaten
                mkp, fkp, dF, dM, im0, pos = mkp_C[Wn], fkp_C[Wn], dF_C[Wn], dM_C[Wn], im0_C[Wn], pos_C[Wn]
                SMC = SMC_C[Wn] if SMC_C is not None else None
                gray_c = np.ascontiguousarray(gray_C[Wn]) if gray_C is not None else None; ent_c = ent_C[Wn] if ent_C is not None else None
                if kap: mkh, mkv, fkh, fkv, dFh, dMh, dFv, dMv = (x_[Wn] for x_ in (mkh_C, mkv_C, fkh_C, fkv_C, dFh_C, dMh_C, dFv_C, dMv_C))
                Hc, Wc = wy1 - wy0, wx1 - wx0
                vis = np.zeros((Hc, Wc), bool); vis[by0 - oy:by1 - oy, bx0 - ox:bx1 - ox] = sv["vis"]; vw = sv["vw"]
                K_ = teil_kern(vis, SMC, mkp, fkp, dF, dM, a.schwelle, a.min_px, bool(a.bereich_von))
                if K_ is None: continue
                if K_.get("ausgeschlossen"):   # 29.11.2026: Zone hinter Laub/Menschen/... - Foto zaehlt fuer dieses Teil nicht (nie Bestfoto)
                    erg["stoermaske_ausgeschlossen"].setdefault(name, {})[nr] = K_["sicht_maske"]; continue
                ms, mk_t, fk_t, ok_m, ok_f = K_["ms"], K_["mk_t"], K_["fk_t"], K_["ok_m"], K_["ok_f"]
                rot = mk_t & (dF >= a.schwelle); gelb = fk_t & (dM >= a.schwelle)
                if kap:
                    mh_t, fh_t = mkh & ms, fkh & ms
                    hw = {"praez_h": round(float((dFh[mh_t] < a.schwelle).mean()), 3), "recall_h": round(float((dMh[fh_t] < a.schwelle).mean()), 3),
                          "mkh_px": int(mh_t.sum()), "fkh_px": int(fh_t.sum())} if (mh_t.sum() >= 50 and fh_t.sum() >= 50) else {}
                    mv_t, fv_t = mkv & ms, fkv & ms
                    if mv_t.sum() >= 50 and fv_t.sum() >= 50:
                        hw.update({"praez_v": round(float((dFv[mv_t] < a.schwelle).mean()), 3), "recall_v": round(float((dMv[fv_t] < a.schwelle).mean()), 3),
                                   "mkv_px": int(mv_t.sum()), "fkv_px": int(fv_t.sum())})
                else: hw = {}
                fl_r, fl_g = flecken(rot, pos), flecken(gelb, pos)
                for fl_ in fl_r + fl_g: fl_["bbox_px"][0] += ox; fl_["bbox_px"][1] += oy   # zurueck in Bildkoordinaten des ganzen Fotos
                e = {**hw, "praez": round(float(ok_m.mean()), 3) if ok_m.size else 0.0, "recall": round(float(ok_f.mean()), 3), "mk_px": int(mk_t.sum()), "fk_px": int(fk_t.sum()), "sicht_px": int(vis.sum()), "wolke_verd_px": vw, "blick": sv.get("blick"),
                     "rot": fl_r, "gelb": fl_g, **({"sicht_maske": K_["sicht_maske"]} if "sicht_maske" in K_ else {})}
                if FEIN and sv["mf"] is not None:
                    mfb, tolpx = sv["mf"]; mfm = np.zeros((Hc, Wc), bool); mfm[by0 - oy:by1 - oy, bx0 - ox:bx1 - ox] = mfb
                    mfm &= ms; ff = feinkanten_foto(gray_C, ms, fenster=Wn) & ms
                    if SMC is not None: mfm &= ~SMC; ff &= ~SMC
                    if mfm.sum() >= 50 and ff.sum() >= 50:
                        pf, rf = fein_bewerten(mfm, ff, tolpx)
                        e.update({"praez_f": round(pf, 3), "recall_f": round(rf, 3), "f1_f": round(2 * pf * rf / (pf + rf), 3) if pf + rf else 0.0,
                                  "mkf_px": int(mfm.sum()), "fkf_px": int(ff.sum()), "tol_px": round(tolpx, 2)})
                        fl_fg = flecken(fein_gelb(mfm, ff, tolpx), pos, n=a.fein_n, min_px=a.fein_min_px)   # groesste Feinkanten-Fehlstellen mit Weltpunkt auf der Modellflaeche
                        for fl_ in fl_fg: fl_["bbox_px"][0] += ox; fl_["bbox_px"][1] += oy
                        e["flecken_fein"] = fl_fg
                        if a.fein_rand_m > 0:   # Randfleck: Feinkanten auch ausserhalb der 3-px-Silhouettenzone (Metergroesse aus Kamera: Rand = fein_rand_m * f / Teiltiefe)
                            rpx = max(3, int(round(a.fein_rand_m * tolpx / FEIN_TOL_M))); ms2 = cv2.dilate(vis.astype(np.uint8), np.ones((2 * rpx + 1, 2 * rpx + 1), np.uint8)) > 0
                            if SMC is not None: ms2 &= ~SMC
                            ff2 = feinkanten_foto(gray_C, ms2, fenster=Wn) & ms2
                            if SMC is not None: ff2 &= ~SMC
                            g2 = fein_gelb(mfm, ff2, tolpx) & ~ms   # nur der NEUE Randstreifen ausserhalb von ms (innen gilt flecken_fein)
                            if posn_C is None: posn_C = pos_nahe(pos_C)   # Luecken je Foto einmal auf dem ganzen Ausschnitt fuellen (naechster Treffer kann ausserhalb des Fensters liegen)
                            fl2 = flecken(g2, posn_C[Wn], n=max(8, a.fein_n // 2), min_px=a.fein_min_px)
                            for fl_ in fl2: fl_["bbox_px"][0] += ox; fl_["bbox_px"][1] += oy
                            e["flecken_fein_rand"] = fl2
                        if a.bilder:
                            fo = (im0 // 2).copy(); fo[ff] = (255, 160, 0); fo[mfm] = (0, 220, 0); fo[mfm & ff] = (255, 255, 255)
                            ys, xs = np.where(ms); fy0, fy1, fx0, fx1 = max(0, ys.min() - 20), min(Hc, ys.max() + 20), max(0, xs.min() - 20), min(Wc, xs.max() + 20)
                            cv2.imwrite(os.path.join(bd, f"{name}_{nr}{('_' + a.etikett) if a.etikett else ''}_fein.jpg"), fo[fy0:fy1, fx0:fx1], [cv2.IMWRITE_JPEG_QUALITY, 85])
                if GROESSE and sv.get("gr") is not None:   # RICHTUNG der Abweichung (Groesse): nur gewertete Teil-Foto-Paare, gleiche Stoermaske
                    g_ = sv["gr"]; gy0, gy1, gx0, gx1 = g_["box"]; sy0, sy1, sx0, sx1 = max(gy0, oy), min(gy1, oy + Hc), max(gx0, ox), min(gx1, ox + Wc)
                    if sy1 > sy0 + 4 and sx1 > sx0 + 4:
                        bs = (slice(sy0 - gy0, sy1 - gy0), slice(sx0 - gx0, sx1 - gx0)); cs = (slice(sy0 - oy, sy1 - oy), slice(sx0 - ox, sx1 - ox))
                        # 03.12.2026 pp = Hauptpunkt im Ausschnitt (Ursprung sy0/sx0, Pixelmitte i wie render_kern) -> je_richtung d_m_3d (Verkuerzung, T1)
                        erw_ = bauart_erwartet(bauart_ordner(stl, objp, obj), name, TM.get(name), dict(R=R, t=t, f=f, cx=cx, cy=cy, tr=tr), g_["dv"][bs], (sy0, sx0))   # 03.12.: Bauart-Kanten
                        gm = KS.messen(gray_c[cs], g_["fin"][bs], g_["vis"][bs], g_["dp"][bs], g_["dv"][bs], f, stoer=None if SMC is None else SMC[cs], punkte=a.bilder,
                                       pp=(cx - sx0, cy - sy0), erwartet=erw_)
                        if gm is not None:
                            P_ = gm.pop("_punkte", None); e["groesse"] = gm
                            if a.bilder and P_ is not None and len(P_["ys"]):
                                cv2.imwrite(os.path.join(bd, f"{name}_{nr}{('_' + a.etikett) if a.etikett else ''}_groesse.jpg"),
                                            KS.bild(ent_c[cs], P_, gm.get("d_px")), [cv2.IMWRITE_JPEG_QUALITY, 88])
                # 03.12.2026 LAGE KAMERA<->MODELL (Befund Martinstor: Hand-Kameras 0,4-2,5 m daneben, Einpflanzung 0,1-0,3 m unmessbar): Lagefehler der Kamera
                # am Teil = RMS der K-Datei (Anker bzw. Buendel, px der Originalaufloesung) x Meter je Pixel am Teil. rueckprojektion wertet Fotos ueber dem Druckmass nicht.
                _rms, _tm = kk.get("rms_px"), (e.get("groesse") or {}).get("tiefe_m")
                if _rms and _tm: e["kamera_m"] = round(float(_rms) * float(_tm) / (f / float(os.environ.get("RCPARK_FOTO_SKALA") or 1.0)), 4)
                erg["teile"].setdefault(name, {})[nr] = e
                if a.bilder:
                    ys, xs = np.where(ms); y0, y1, x0, x1 = max(0, ys.min() - 40), min(Hc, ys.max() + 40), max(0, xs.min() - 40), min(Wc, xs.max() + 40)
                    ov = (im0 // 2).copy(); ov[ms & ~(mk_t | fk_t)] = (ov[ms & ~(mk_t | fk_t)] * 1.6).clip(0, 255).astype(np.uint8)
                    ov[mk_t & ~rot] = (0, 200, 0); ov[fk_t & ~gelb & ~mk_t] = (200, 120, 0); ov[rot] = (0, 0, 255); ov[gelb] = (0, 255, 255)
                    if zc is not None:
                        vd2 = np.zeros((Hc, Wc), bool); vd2[by0 - oy:by1 - oy, bx0 - ox:bx1 - ox] = sv["vd"]   # violett = durch Fotowolke verdeckt (nicht bewertet); = vd aus Durchlauf 1 (gleiche Formel wie vorher vd2)
                        ov[vd2] = (0.5 * ov[vd2] + 0.5 * np.array((255, 0, 160))).astype(np.uint8)
                        ys, xs = np.where(ms | vd2); y0, y1, x0, x1 = max(0, ys.min() - 40), min(Hc, ys.max() + 40), max(0, xs.min() - 40), min(Wc, xs.max() + 40)
                    cv2.imwrite(os.path.join(bd, f"{name}_{nr}{('_' + a.etikett) if a.etikett else ''}.jpg"), ov[y0:y1, x0:x1], [cv2.IMWRITE_JPEG_QUALITY, 85])
    TEIL = (a.aus + ".teil") if a.aus else None
    if TEIL:    # 30.11.2026 (Befund UH1, Klasse "Zwischenstand nach Existenz"): Wiederaufnahme nur bei gleichen Eingaben - Teile-STL, Kameras je Foto, Fotoliste,
        import stufen_cache as SC   # sigma-Referenz, alle Parameter, Code (vorher nur stl_sha + Metrik: andere Teile/Fotos/Kameras uebernahmen alte Fotowerte)
        kd_ = os.path.join(os.path.dirname(objp), "messprotokoll")
        erg["frische"] = SC.frische_schluessel(ein=sorted(teile) + [os.path.join(kd_, f"K-{f}.json") for f in fotos] + ([SIG["ref"]] if SIG else []), code=("teil_fotoform.py",),
                                              werte=dict(fotos=list(fotos), args={k: v for k, v in sorted(vars(a).items()) if k not in ("aus", "bilder", "bilder_dir")}))
    if TEIL and os.path.exists(TEIL):   # Wiederaufnahme: abgebrochener Lauf zum selben STL
        try:
            alt = json.load(open(TEIL))
            if alt.get("frische") != erg.get("frische"): print("Wiederaufnahme verworfen: Eingaben/Code geaendert (Frische-Schluessel)", flush=True)
            elif alt.get("stl_sha") == erg["stl_sha"] and alt.get("metrik") == erg["metrik"] and alt.get("metrik_fein") == erg.get("metrik_fein"):
                erg["fotos"], erg["teile"] = alt["fotos"], alt["teile"]; print("Wiederaufnahme:", sum(isinstance(v, dict) for v in alt["fotos"].values()), "Fotos fertig", flush=True)
                for k_ in ("stoermaske_fehlt", "stoermaske_genutzt", "stoermaske_ausgeschlossen"):
                    if k_ in erg and k_ in alt: erg[k_] = alt[k_]
        except Exception: pass
    import torch
    offen = [nr for nr in fotos if not isinstance(erg["fotos"].get(nr), dict)]
    n_arb = min(arbeiter_zahl(a.arbeiter), len(offen))
    if n_arb > 1:   # 30.11.2026 Laufzeit: Fotos auf Kindprozesse verteilt (je Foto unabhaengig), Ergebnis in Fotoreihenfolge zusammengefuehrt = gleicher Bericht
        VERD = None; torch.cuda.empty_cache()   # Wolke im Elternprozess nicht mehr noetig (Kinder laden sie selbst)
        kinder_messen(argv_liste, a, offen, n_arb, erg, [os.path.basename(p_)[:-4] for p_ in teile], TEIL)
    for nr in (fotos if n_arb <= 1 else []):
        if isinstance(erg["fotos"].get(nr), dict): continue
        for versuch in range(12):   # 10.11.: GPU-Speicher voll durch 8 Kreis-Spuren -> Abbruch nach 38 min; jetzt warten und Foto wiederholen
            try: foto_bewerten(nr); break
            except (torch.OutOfMemoryError, RuntimeError) as ex:
                if "out of memory" not in str(ex).lower(): raise
                for v in erg["teile"].values(): v.pop(nr, None)
                erg["fotos"].pop(nr, None); torch.cuda.empty_cache(); print(f"Foto {nr}: GPU-Speicher voll, Versuch {versuch + 1}, warte 60 s", flush=True); time.sleep(60)
        else: erg["fotos"][nr] = "GPU-Speicher dauerhaft voll"
        _n = sum(1 for v in erg['teile'].values() if nr in v); _g = erg["fotos"].get(nr)   # 03.12.2026: Grund nennen (Kaufhaus-Pod: 12x 'kein Foto in fotos_dir' stand nur im JSON)
        print(f"Foto {nr}: {_n} Teile beurteilt" + (f" ({_g})" if isinstance(_g, str) else (" (kein Teil sichtbar >= 200 px)" if _n == 0 else "")), flush=True)
        if TEIL:   # Zwischenstand je Foto (11:56 brach ein 38-min-Lauf am Ende ab, alles verloren); 30.11.: atomar, Platte voll hinterliess halbes JSON
            with open(TEIL + ".neu", "w") as f_: json.dump(erg, f_, ensure_ascii=False)
            os.replace(TEIL + ".neu", TEIL)
    for name, je in erg["teile"].items():   # Mittel ueber Fotos, gewichtet mit Pixelzahl
        je = {k: v for k, v in je.items() if isinstance(v, dict) and "mk_px" in v}; erg["teile"][name] = je
        mk = sum(v["mk_px"] for v in je.values()); fk = sum(v["fk_px"] for v in je.values())
        if not mk or not fk: continue
        p = sum(v["praez"] * v["mk_px"] for v in je.values()) / mk; r = sum(v["recall"] * v["fk_px"] for v in je.values()) / fk
        je["_gesamt"] = {"praez": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0, "fotos": len(je)}
        ff_ = [v for v in je.values() if isinstance(v, dict) and "mkf_px" in v]   # Feinmass (Nebenzahl), gleiche Gewichtung
        mfp = sum(v["mkf_px"] for v in ff_); ffp = sum(v["fkf_px"] for v in ff_)
        if mfp and ffp:
            pfe = sum(v["praez_f"] * v["mkf_px"] for v in ff_) / mfp; rfe = sum(v["recall_f"] * v["fkf_px"] for v in ff_) / ffp
            je["_gesamt"].update({"praez_f": round(pfe, 3), "recall_f": round(rfe, 3), "f1_fein": round(2 * pfe * rfe / (pfe + rfe), 3) if pfe + rfe else 0.0, "fotos_fein": len(ff_)})
        hh = [v for v in je.values() if isinstance(v, dict) and "mkh_px" in v]   # Hoehen-Wert (waagerechte Kanten), gleiche Gewichtung
        mh = sum(v["mkh_px"] for v in hh); fh = sum(v["fkh_px"] for v in hh)
        if mh and fh:
            ph = sum(v["praez_h"] * v["mkh_px"] for v in hh) / mh; rh = sum(v["recall_h"] * v["fkh_px"] for v in hh) / fh
            je["_gesamt"].update({"praez_h": round(ph, 3), "recall_h": round(rh, 3), "f1_h": round(2 * ph * rh / (ph + rh), 3) if ph + rh else 0.0, "fotos_h": len(hh)})
        vv = [v for v in je.values() if isinstance(v, dict) and "mkv_px" in v]   # Seiten-Wert (senkrechte Kanten), gleiche Gewichtung
        mv_ = sum(v["mkv_px"] for v in vv); fv_ = sum(v["fkv_px"] for v in vv)
        if mv_ and fv_:
            pv = sum(v["praez_v"] * v["mkv_px"] for v in vv) / mv_; rv = sum(v["recall_v"] * v["fkv_px"] for v in vv) / fv_
            je["_gesamt"].update({"praez_v": round(pv, 3), "recall_v": round(rv, 3), "f1_v": round(2 * pv * rv / (pv + rv), 3) if pv + rv else 0.0, "fotos_v": len(vv)})
    if SM_ON:   # 29.11.2026: Stoermasken-Bilanz immer als Zeile (nie still)
        if erg["stoermaske_genutzt"]: erg["metrik"] += "_stoermaske"   # eigene Metrik-Version: nie mit Listen ohne Maske mischen
        n_v, n_m = len(erg["stoermaske_genutzt"]), len(erg["stoermaske_genutzt"]) + len(erg["stoermaske_fehlt"])
        erg["stoermaske_bilanz"] = dict(vorhanden=n_v, von=n_m, etikett="mit Maske" if n_v else "OHNE Maske")   # 29.11.2026 Pod: leerer Ordner galt als 'an'
        if n_m and not n_v: print(f"STOERMASKE FEHLT GANZ: 0 von {n_m} Fotos haben eine Maske in {erg['stoermaske']}/{SM_OBJ} - Ergebnis gilt als OHNE Maske (Etikett {erg['metrik']})", flush=True)
        n_aus = sum(len(v) for v in erg["stoermaske_ausgeschlossen"].values())
        print(f"STOERMASKE: {len(erg['stoermaske_genutzt'])} Fotos maskiert, {len(erg['stoermaske_fehlt'])} OHNE Maske (unmaskiert gemessen), {n_aus} Teil-Foto-Paare wegen Maske ausgeschlossen "
              f"(frei < {SS.SICHT_MIN:.0%} des Teilbereichs)", flush=True)
    # 01.12.2026 (Schnelltest integ-1201, test_teil_fotoform_gpu Teil 4: Bericht mit --arbeiter != Einzelprozess, Schluessel 'frische' nur mit --aus): der
    # Frische-Schluessel ist Buchfuehrung des Zwischenstands (.teil, Wiederaufnahme) und gehoert nicht in den Bericht - sonst haengt der Berichtsinhalt davon ab,
    # ob --aus gesetzt ist (Klasse: Zwischenstand-Feld leckt in die Ausgabe). Niemand liest 'frische' aus dem Bericht (grep tools/).
    erg.pop("frische", None)
    if a.aus: json.dump(erg, open(a.aus, "w"), ensure_ascii=False, indent=1)
    print(f"{'Teil':30s} {'Fotos':>5s} {'Praez':>6s} {'Recall':>6s} {'F1':>6s}")
    for name, je in sorted(((k, v) for k, v in erg["teile"].items() if "_gesamt" in v), key=lambda kv: kv[1]["_gesamt"]["f1"]):
        g = je["_gesamt"]; print(f"{name:30s} {g['fotos']:5d} {g['praez']:6.3f} {g['recall']:6.3f} {g['f1']:6.3f}")
    return erg


if __name__ == "__main__":
    import gpu_slot; gpu_slot.belegen("teil_fotoform")   # gemeinsame GPU-Schlange (10.11.: >2-3 gleichzeitige GPU-Pruefungen = Einbruch)
    import vram_profil; vram_profil.start("teil_fotoform")   # 05.12.2026: echte Spitze (max_memory_allocated) je Prozess -> RCPARK_VRAM_PROFIL, nie stdout
    main()
