#!/usr/bin/env python3
"""quader_raster.py - Quaderwerk als BAUPLAN aus dem Wandbild: Lagen + Fugen aus mehreren entzerrten Einzelfotos, je Stein eine ebene Stirnflaeche
mit GEMESSENEM Vorsprung (Median der Tiefe im Stein), Fugen als druckbare Rillen (21.11.2026, Schwabentor-1120 Stadtseite).

ANLASS (Nutzer 21.11.: "Das ist noch nicht gut", Bild audit/neben_eigen__IMG_20261106_113231.jpg, Lauf 1121s): unterer Turm im Foto klares Quadermauerwerk,
im Modell klumpige 'geschmolzene' Flaeche; Eckquader oben unruhiges Rauschen statt klarer Bloecke. URSACHE (gemessen an relief/w01_*, w03_*):
  (1) gebaut wird jedes Relief 1:1 als Hoehenfeld (relief_einsatz.koerper). In den Feinreliefs (mono/misch, z < 10 m) liegt die Fugenstruktur bei
      +-2 cm (Hochpass 5 cm) = 0,2 mm H0, die Steingrossen Beulen aus Scan-Tiefpass / Mono-Hochpass bei +-9..11 cm (Tiefpass 20 cm) = 1 mm H0.
      Gedruckt/gerendert sieht man die Beulen, nicht die Fugen. Rillen gemessen p90 0,4-0,6 cm, p99 1,2-3,6 cm = 0,1-0,4 mm H0 < Mindestmass 0,8 mm.
  (2) steine_aus_foto (z >= 10 m, Eckquader): Fuge 3 cm breit/3 cm tief (0,34 mm H0, nach 3-cm-Abtastung flacher), dazu ERFUNDENE Bosse 4 cm je Stein
      (Zufallskissen 0,6-1,2) + Zufallsrauhigkeit, Steinniveau = 30-cm-geglaettetes Scan-Relief -> Steinflaechen rauschen staerker als die Fugen tief sind.
  (3) Quader-Tor je GANZER Wand: w02 (Mittelfeld Stadtseite, oben Putz/Uhr, unten Quader um den Torbogen) fiel durch (8 % < 12 %) -> unten rohes Netz-Relief.
GENERISCH (WANDBILD = BAUPLAN, keine Musterteile, keine Handwerte):
  fugen_antwort(bilder)          Mehrfoto-Antwort: je Foto oertlich normierter Hochpass (Fuge = schmale Abweichung), auf +-3 gekappt, Mittel ueber die Fotos,
                                 die die Zelle sehen (>= min_fotos) - ein Kabel/Schild in EINEM Foto kann die Mehrheit nicht ueberstimmen.
  raster_segmentieren(...)       Schichtmodell je Steinfeld (wie steine_aus_foto: Lagerfugen = Spitzen im Zeilenprofil, Stossfugen = Spitzen im Spaltenprofil je Lage,
                                 Polaritaet hell/dunkel nicht vorgegeben). Tor je Steinfeld: >= 3 Lagen 25-70 cm hoch, sonst keine Steine (kein Ziegelraster erfinden).
                                 _lagen_plausibel (16.12.): Lage 0,70..0,91 m (verschluckte Sockelfuge, w05 hochkant) an der staerksten Profilspitze teilen.
  quader_relief(tiefe, lab, ...) Stirnflaeche je Stein = Median der gueltigen Tiefe im Stein (Stein ohne Messung: naechster gemessener Stein), Fuge = Rille mit
                                 Breite >= MINMM x SCALE (0,8 mm H0 = 7 cm) und Tiefe >= max(gemessen, 0,5 x MINMM x SCALE) unter dem niedrigeren Nachbarstein, flacher Grund.
  eckquader_bloecke(lab, ...)    Steine am Wandende = Eckquader mit GEMESSENER Hoehe/Laenge (lang/kurz aus dem Median der Laengen, Zahnung = Wechselanteil).
  quader_auf_relief(npz, ffn)    alles zusammen fuer ein Relief der Fassaden-Kette (Einzelbilder fassade_fein/ortho_<fid>_einzeln, Steinflaeche = glatt_karte 'quader');
                                 schreibt <relief>_q.npz/.jpg. fassaden_kette.anbauen nutzt es fuer jedes gebaute Relief (OHNE_QUADER_RASTER=1 = alter Stand).
ANNAHMEN: Rillenbreite/-tiefe sind DRUCKMASS (echte Fugen 1-3 cm). Bossen (16.12.2026, P-S): Woelbung + Umriss aus FOTOS (stein_oberflaeche.py: Mehrfoto-Parallaxe, Fotofugenkamm), sonst eben; Netz-Woelbung (bossen_kissen, 30.11.) nur BOSSEN_NETZ=1, alles alt: STEIN_OBERFLAECHE_ALT=1. Nur numpy/scipy/PIL (Generator-Umgebung, kein cv2).
Probe: quader_raster.py <relief.npz> <fassade_fein-ordner> [--aus x_q.npz]
"""
import sys, os, json, glob, argparse, numpy as np
from scipy import ndimage as ndi
try: from gpu_gauss import gaussian_filter as _gauss          # 03.12.2026 (Befund KET37): scipy gaussian_filter bitgleich auf der GPU (_nf 38 s + fugen_antwort 7 s von 251 s Generator)
except ImportError: _gauss = ndi.gaussian_filter

SCALE = float(os.environ.get("SCALE", "87")); MINMM = float(os.environ.get("MINMM", "0.8"))


def druckmass(massstab=None, min_mm=None):
    """(Rillenbreite, Rillenmindesttiefe) in m am Bauwerk: Breite = min_mm x Massstab, Tiefe = halbe Breite (ANNAHME Druckmass)."""
    s = float(massstab or SCALE); m = float(min_mm or MINMM); return m * s / 1000.0, 0.5 * m * s / 1000.0


def _nf(x, w, s):
    """normierte Gauss-Faltung nur ueber gueltige Pixel (w = 0/1-Gewicht): schwarze Verdeckungsflecken der Einzelbilder zaehlen nicht."""
    return _gauss(x * w, s, truncate=3.0) / np.maximum(_gauss(w, s, truncate=3.0), 1e-3)


def fugen_antwort(bilder, c, ort=0.10, streu=0.15, kappe=3.0, min_fotos=2, gruppen=None):
    """bilder: Liste von Grauwertbildern (H x W, 0 = nicht gesehen) auf DEMSELBEN Wandraster (Zelle c m). Je Foto: (1-cm-geglaettet - Ortsmittel ort m) /
    oertliche Streuung (streu m) -> +-kappe gekappt; Mittel ueber die Fotos, die die Zelle sehen. Liefert (antwort, anzahl); antwort = 0 bei < min_fotos.
    gruppen (16.12.2026, stein_oberflaeche Split-Half): Liste von Index-Mengen -> zusaetzlich je Gruppe die Antwort aus nur diesen Fotos (gleicher Durchlauf):
    Rueckgabe dann (antwort, anzahl, [antwort_gruppe ...])."""
    summe = None; n = None; gs_ = [[None, None] for _ in (gruppen or [])]
    for gi, g in enumerate(bilder):
        g = np.asarray(g, np.float32); da = (g > 0).astype(np.float32)
        if da.sum() < 100: continue
        gs = _nf(g, da, 1.0); m = _nf(g, da, ort / c); sd = np.sqrt(np.maximum(_nf((g - m) ** 2, da, streu / c), 0.0))
        ok = (da > 0) & (_gauss(da, ort / c, truncate=3.0) > 0.5)
        # Streuung nach unten begrenzt (halber Median des Fotos): sonst blaest die oertliche Normierung das Bildrauschen auf glatten Flaechen (Putz, Wandgemaelde)
        # auf volle Fugenstaerke auf und das Stein-Tor (Randstuetze) sieht dort 'Fugen' (synthetischer Test, Gemaelde zu 96 % Steine).
        boden = max(2.0, 0.5 * float(np.median(sd[ok]))) if ok.any() else 2.0
        r = np.where(ok, np.clip((gs - m) / np.maximum(sd, boden), -kappe, kappe), 0.0)
        summe = r if summe is None else summe + r; n = ok.astype(np.int32) if n is None else n + ok
        for q, gr in zip(gs_, gruppen or []):
            if gi in gr: q[0] = r if q[0] is None else q[0] + r; q[1] = ok.astype(np.int32) if q[1] is None else q[1] + ok
    if summe is None: return (None, None, [None] * len(gs_)) if gruppen is not None else (None, None)
    ant = np.where(n >= min_fotos, summe / np.maximum(n, 1), 0.0).astype(np.float32)
    if gruppen is None: return ant, n
    return ant, n, [None if q[0] is None else np.where(q[1] >= min_fotos, q[0] / np.maximum(q[1], 1), 0.0).astype(np.float32) for q in gs_]


def raster_segmentieren(antwort, stein, c, lager_min=0.16, stoss_min=0.20, schwelle=2.4, schicht=(0.25, 0.70), min_lagen=3, min_feld_m2=0.3, min_stein_m2=0.01,
                        rechteckig=0.6, max_laenge=2.5, stuetze=0.08):
    """Schichtmodell je zusammenhaengendem Steinfeld. antwort: Fugenantwort (fugen_antwort, + = heller als Umgebung), stein: Steinflaeche (bool).
    Liefert (lab, fuge, info): lab = Steinnummer je Zelle (0 = keine/Fuge), fuge = Fugenlinien (1 Zelle), info = dict(polaritaet, lagen_m, felder, felder_verworfen)."""
    from scipy.signal import find_peaks
    stein = np.asarray(stein, bool); a = np.asarray(antwort, np.float32)
    o_ = max(3, int(round(0.09 / c)) | 1); komp, nk = ndi.label(ndi.binary_opening(stein, np.ones((o_, o_))))
    best = None
    for name, vz in (("hell", 1.0), ("dunkel", -1.0)):
        r = vz * a; fuge = np.zeros(stein.shape, bool); guete = 0.0; lagen_m = []; ok_f = 0; weg_f = 0
        for ki in range(1, nk + 1):
            m = komp == ki
            if m.sum() * c * c < min_feld_m2: continue
            ys, xs = np.nonzero(m); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; mm = m[y0:y1, x0:x1]; rr = np.where(mm, r[y0:y1, x0:x1], 0.0)
            nrow = mm.sum(1); p = ndi.gaussian_filter1d(rr.sum(1) / np.maximum(nrow, 1), 1.0); p[nrow < max(3, int(0.15 / c))] = 0
            if p.std() <= 1e-6: weg_f += 1; continue
            lager, pr = find_peaks(p, distance=max(1, int(lager_min / c)), prominence=schwelle * 0.5 * float(p.std()))
            sch = [d_ * c for d_ in np.diff(lager) if schicht[0] <= d_ * c <= schicht[1]]
            if len(sch) < min_lagen: weg_f += 1; continue                # Tor je Feld: kein regelmaessiges Lagenraster -> keine Steine erfinden
            ok_f += 1; guete += float(pr["prominences"].sum())
            lager = _lagen_plausibel(p, lager, pr["prominences"], c, schicht, schwelle * 0.5 * float(p.std()))   # 16.12.2026 P-S w05: Lagenhoehe in schicht
            lagen_m += [d_ * c for d_ in np.diff(lager) if schicht[0] <= d_ * c <= schicht[1]]
            for l_ in lager: fuge[y0 + l_, x0:x1] |= mm[l_]
            grenzen = [0] + list(lager) + [y1 - y0]
            for b0, b1 in zip(grenzen[:-1], grenzen[1:]):
                if (b1 - b0) * c < 0.08: continue
                band = mm[b0 + 1:b1 - 1]; ncol = band.sum(0); q = ndi.gaussian_filter1d(rr[b0 + 1:b1 - 1].sum(0) / np.maximum(ncol, 1), 1.0); q[ncol < 0.6 * max(b1 - b0 - 2, 1)] = 0
                if q.std() <= 1e-6: continue
                stoss, _ = find_peaks(q, distance=max(1, int(stoss_min / c)), prominence=schwelle * 0.6 * float(q.std()))
                for s_ in stoss: fuge[y0 + b0:y0 + b1, x0 + s_] |= mm[b0:b1, s_]
        if best is None or guete > best[1]: best = (name, guete, fuge, lagen_m, ok_f, weg_f)
    name, guete, fuge, lagen_m, ok_f, weg_f = best
    lab, n = ndi.label(stein & ~fuge & _felder_mit_raster(stein, fuge, o_))      # 4er-Nachbarschaft: eine 1-Zellen-Fugenlinie trennt
    weg = dict(klein=0, form=0, stuetze=0)
    if n:
        # STEIN-TOR je Stein (Probe f00 Stadtseite 21.11.: Wandgemaelde, Vordach, Dachziegel und die Torleibung lagen im selben Steinfeld wie das Mauerwerk und
        # bekamen ein erfundenes Raster). Quader = (a) nicht winzig, (b) rechteckig (Flaeche/Huellrechteck >= rechteckig), Hoehe 0,5 x kleinste bis 1,3 x groesste Lage (Dachziegel-/Gemaelde-'Steine' sind
        # niedriger als jede Quaderlage),
        # (c) Rand gestuetzt: >= stuetze des Randrings zeigt im Mehrfoto-Wandbild eine deutliche Fuge (Antwort ueber der robusten Streuung) - Bildinhalt ohne
        # Fugen (Gemaelde, Putzflecken) hat nur die Raster-Linien, keine Fugen darunter.
        idx = np.arange(1, n + 1); fl = ndi.sum(np.ones(lab.shape), lab, idx) * c * c; sl = ndi.find_objects(lab)
        hb = np.array([(s[0].stop - s[0].start) * c for s in sl]); wb = np.array([(s[1].stop - s[1].start) * c for s in sl]); voll = fl / np.maximum(hb * wb, 1e-9)
        vz = 1.0 if name == "hell" else -1.0; rs = ndi.gaussian_filter(vz * a, 1.0); sm = rs[stein]; th = 1.48 * float(np.median(np.abs(sm - np.median(sm)))) if sm.size else 0.0
        ring = stein & (lab == 0); rl = np.where(ring, ndi.grey_dilation(lab, size=(5, 5)), 0); sup = np.nan_to_num(np.asarray(ndi.mean((rs > th).astype(np.float64), rl, idx)))
        k_klein = fl < min_stein_m2; k_form = ~k_klein & ((voll < rechteckig) | (hb > 1.3 * schicht[1]) | (hb < 0.5 * schicht[0]) | (wb > max_laenge)); k_st = ~k_klein & ~k_form & (sup < stuetze)
        weg = dict(klein=int(k_klein.sum()), form=int(k_form.sum()), stuetze=int(k_st.sum()))
        raus = idx[k_klein | k_form | k_st]
        if len(raus): lab[np.isin(lab, raus)] = 0
        lab, n = ndi.label(lab > 0)
    return lab.astype(np.int32), fuge & stein, dict(polaritaet=name, guete=round(guete, 2), lagen_m=[round(x, 3) for x in lagen_m], felder=ok_f, felder_verworfen=weg_f, steine=int(n), verworfen=weg)


LAGE_NACHSUCHE = 0.5     # Anteil der Feld-Prominenzschwelle, ab dem eine Spitze IN einer ueberhohen Lage (> schicht max) als Lagerfuge gilt (16.12. w05 z 0,62: 0,32 bei Schwelle 0,32)


def _lagen_plausibel(p, lager, prom, c, schicht, schwelle_prom, nachsuche=None):
    """16.12.2026 P-S (w05 Suedpfeiler z 0-1 m: Kette hohe schmale Steine, Foto liegende Quader). Die Lagerfugen-Schwelle gilt fuer das ganze Feld (12 m Wand);
    am kontrastarmen Sockel faellt eine echte Lagerfuge (z 0,62, Prominenz 0,32 bei Schwelle 0,32) knapp darunter -> zwei Lagen verschmelzen (0,74 m > schicht max),
    die Stossfugen-Suche findet in der ueberhohen Lage Textur -> hochkant-schmale Steine.
    Regel (nur Spitzen, die das Mehrfoto-Zeilenprofil p zeigt, nichts erfunden): Lage hoeher als schicht max -> staerkste Spitze von p IN der Lage mit beiden Teilen
    >= schicht min und Prominenz >= nachsuche x Feldschwelle wird Lagerfuge (wiederholt). Ohne solche Spitze bleibt die Lage hoch (Stein-Tor entscheidet wie bisher).
    NUR Lagen bis 1,3 x schicht max (= Hoehen-Toleranz des Stein-Tors k_form): dort baute der alte Stand schon (hochkant-)Steine, der Fix aendert nur deren Teilung.
    Hoehere Lagen baut das Stein-Tor nicht - eine Nachsuche dort ERFAND Steine (w07 z 0-1,1 m: Quader auf dem Brunnen vor der Wand, Bild vergleich_w07_z0-2.jpg).
    NICHT umgekehrt (zu duenne Lage verschmelzen): w05 z 11,37-11,57 ist eine ECHTE 0,20-m-Lage (Foto), die Bossenschatten-Linie z 1,70 ist geometrisch gleich -
    verworfen (Test test_quader_lagen_plausibel Teil 'duenne Lage bleibt')."""
    from scipy.signal import find_peaks
    nachsuche = LAGE_NACHSUCHE if nachsuche is None else nachsuche
    lo, hi = schicht[0] / c, schicht[1] / c; n = len(p); L = {int(k): float(q) for k, q in zip(lager, prom)}
    for _ in range(50):                                                   # ueberhohe Lagen: Nachsuche mit halber Schwelle
        ks = [0] + sorted(L) + [n - 1]; neu = None
        for a_, b_ in zip(ks[:-1], ks[1:]):
            if b_ - a_ <= hi or b_ - a_ > 1.3 * hi: continue           # > 1,3 x schicht max: Stein-Tor (k_form) baut dort ohnehin nichts - Nachsuche wuerde Steine
            sp, pr_ = find_peaks(p[a_:b_ + 1], prominence=nachsuche * schwelle_prom)
            ok = [(q, a_ + int(s)) for s, q in zip(sp, pr_["prominences"]) if s >= lo and (b_ - a_ - s) >= lo]
            if ok: neu = max(ok); break
        if neu is None: break
        L[neu[1]] = float(neu[0])
    return np.array(sorted(L), int)


def _felder_mit_raster(stein, fuge, o_):
    """nur Steinfelder, in denen das Schichtmodell Fugen gefunden hat (Felder ohne Lagenraster bleiben ohne Steine)."""
    komp, nk = ndi.label(ndi.binary_opening(stein, np.ones((o_, o_))))
    if not nk: return np.zeros(stein.shape, bool)
    hat = ndi.maximum(fuge.astype(np.int32), komp, np.arange(1, nk + 1)) > 0
    return np.r_[False, hat][komp]


BOSSEN_MEHRHEIT = 0.75   # Anteil der Steine eines Feldes mit Mitte hoeher als Rand, ab dem das Feld Bossen (Kissen) traegt (30.11.: Sockel w00 0,93, w03 0,88; Rauschen ~0,5)
BOSSEN_MIN_STEINE = 10   # so viele messbare Steine braucht die Mehrheit (Formfamilie)
BOSSEN_MIN_M = 0.01      # Feld-Median der Woelbung mindestens 1 cm (unter 1 cm = Rauschen der Feinrechnung, 1-cm-Raster)
BOSSEN_RAND = 1.0        # Kissen steigt ueber diesen Anteil des Steinradius (1,0 = Kuppe ueber den ganzen Stein); Hoehe so, dass Mitte-Rand wie gemessen


def bossen_kissen(t, lab, px, gueltig=None):
    """30.11.2026 (Blindpruefung wand1 Befund 4: Sockel-Buckelquader im Modell 'duenne gleichfoermige Rechteckplatten, wie Ziegel'; quader_relief setzte jeden
    Stein auf den MEDIAN seiner Tiefe = flach). Gemessen im ungeglaetteten Feinrelief je Stein: Mitte (innere Haelfte des Steinradius) minus Rand -> Woelbung.
    Sockelfelder Schwabentor: Median +2,2..+3,4 cm, 88-93 % der Steine gewoelbt; glatte Fotorelief-Felder 0,0 cm, 41-50 %.
    Gate (Formfamilie): >= BOSSEN_MIN_STEINE Steine, >= BOSSEN_MEHRHEIT gewoelbt, Feld-Median >= BOSSEN_MIN_M -> Kissen je Stein mit SEINER gemessenen Woelbung
    (geklemmt auf 0..p90 des Feldes; ungemessene/negative Steine: Feld-Median). Form: Kuppe x(2-x) ueber BOSSEN_RAND des Radius, so skaliert, dass Mitte minus Rand (gleiche Zonen wie die Messung) = gemessene Woelbung.
    Liefert (kissen-Hoehenbild oder None, info)."""
    lab = np.asarray(lab, np.int32); n = int(lab.max()); g = np.ones(t.shape, bool) if gueltig is None else np.asarray(gueltig, bool)
    if n == 0: return None, dict(grund="keine Steine")
    dts = np.zeros(t.shape); rmax = np.zeros(n + 1); wb = np.full(n + 1, np.nan)
    sl = ndi.find_objects(lab)
    for k, s_ in enumerate(sl, start=1):
        if s_ is None: continue
        m = lab[s_] == k; dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1] * px; dts[s_][m] = dt[m]; rmax[k] = dt.max()
        if m.sum() < 30: continue
        gg = g[s_] & m; kern = gg & (dt >= 0.5 * rmax[k]); rand = gg & (dt <= max(1.5 * px, 0.25 * rmax[k]))
        if kern.sum() >= 5 and rand.sum() >= 5: wb[k] = float(np.median(t[s_][kern]) - np.median(t[s_][rand]))
    w_ = wb[np.isfinite(wb)]
    info = dict(steine_gemessen=int(len(w_)), quelle="quader_raster.bossen_kissen: Woelbung Mitte-Rand je Stein im Feinrelief")
    if len(w_) < BOSSEN_MIN_STEINE: info["grund"] = f"nur {len(w_)} Steine messbar (< {BOSSEN_MIN_STEINE})"; return None, info
    med = float(np.median(w_)); ant = float(np.mean(w_ > 0)); p90 = float(np.percentile(w_, 90))
    info.update(woelbung_median_m=round(med, 3), anteil_gewoelbt=round(ant, 2), woelbung_p90_m=round(p90, 3))
    if ant < BOSSEN_MEHRHEIT or med < BOSSEN_MIN_M:
        info["grund"] = f"keine Bossen-Familie (gewoelbt {ant:.2f} < {BOSSEN_MEHRHEIT} oder Median {med:+.3f} < {BOSSEN_MIN_M} m) - Steine bleiben eben"; return None, info
    a = np.where(np.isfinite(wb) & (wb > 0), np.clip(wb, 0.0, p90), med); a[0] = 0.0
    rr = np.maximum(rmax[lab], px); rampe = np.clip(dts / (BOSSEN_RAND * rr), 0.0, 1.0); form = np.where(lab > 0, rampe * (2 - rampe), 0.0)   # weiche Rampe (Kissen)
    idx = np.arange(1, n + 1); x_ = np.where(lab > 0, dts / rr, 0.0)
    fk = np.r_[0.0, np.nan_to_num(np.asarray(ndi.mean(form, np.where(x_ >= 0.5, lab, 0), idx), float))]; fr = np.r_[0.0, np.nan_to_num(np.asarray(ndi.mean(form, np.where(x_ <= 0.25, lab, 0), idx), float))]
    a = a / np.maximum(fk - fr, 0.2)                                     # Kuppenhoehe, die die gemessene Differenz Mitte - Rand wiedergibt
    fm = np.r_[0.0, np.asarray(ndi.mean(form, lab, idx), float)]
    kis = np.where(lab > 0, a[lab] * (form - fm[lab]), 0.0)              # mittelwerttreu: Stein-Median bleibt die Lage, Rand tiefer, Mitte hoeher (gemessene Woelbung)
    info.update(gebaut=True, kissen_m_p50_p90=[round(float(np.median(a[1:])), 3), round(float(np.percentile(a[1:], 90)), 3)])
    return kis, info


STEIN_NETZ_KLEMME = (-0.10, 0.15)   # m um den Stein-Median: dieselbe Klemme wie V3 (schwab_v3_gen Beleg 'geklemmt -0,10..+0,15 m') und fassaden_kette -> relief_einsatz --klemme
STEIN_NETZ_MIN_ANTEIL = 0.6         # Anteil gueltiger Netzzellen im Stein, ab dem der Stein Netz-Relief traegt; darunter eben bzw. Foto-Kissen (gezaehlt, kein stiller Rueckfall)
STEIN_NETZ_HOEHE_MM = 0.1           # Hoehe in mm am Modell, ab der eine Struktur schmaler als das Mindestmass als 'unter Mindestmass' zaehlt (ANNAHME ~ eine Druckschicht)


def _schalter(name, pfad):
    """Schalter je Wand: '' / '0' aus, '1' alle Waende, 'w00,w05' nur diese Waende (Wand = Relief-Dateiname bis zum ersten '_')."""
    v = os.environ.get(name, "").strip()
    if v in ("", "0"): return False
    if v == "1": return True
    return os.path.basename(pfad).split("_")[0].split(".")[0] in {x.strip() for x in v.split(",") if x.strip()}


def stein_netz_an(pfad):
    """Schalter RCPARK_STEIN_NETZ (16.12.2026, Spec-Ausnahme 'OpenMVS-Netz': je Einsatz, Standard AUS)."""
    return _schalter("RCPARK_STEIN_NETZ", pfad)


def stein_rauh_an(pfad):
    """Schalter RCPARK_STEIN_RAUH (16.12.2026, Nutzerentscheid P-S: Feinrechnung darf die Rauheit der Steinflaechen liefern; je Wand, Standard AUS)."""
    return _schalter("RCPARK_STEIN_RAUH", pfad)


def stein_v3weg_an(pfad):
    """Schalter RCPARK_STEIN_V3WEG (18.12.2026, Nutzerentscheid 'Steinoberflaeche nach dem V3-Weg', Spec-Ausnahme in modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md):
    Steinflaechen-Relief je Stein aus dem Scan-/Feinrelief derselben Wand (wie schwab_v3_gen: relief_einsatz/mono/misch 1:1, geklemmt -0,10..+0,15 m),
    Umriss/Lage/Rillen bleiben Fotokanten. STANDARD AN; '0' = alter Stand (Stirnflaeche eben), 'w00,w05' = nur diese Waende."""
    v = os.environ.get("RCPARK_STEIN_V3WEG", "1").strip()
    if v in ("", "0"): return False
    if v == "1": return True
    return os.path.basename(pfad).split("_")[0].split(".")[0] in {x.strip() for x in v.split(",") if x.strip()}


def stein_flaeche_raster(pfad):
    """Schalter RCPARK_STEIN_FLAECHE (18.12.2026, Flanke): Reliefplatte einer V3-Weg-Steindatei als Hoehenfeld (Zellraster, relief_einsatz.koerper kontur=False) wie V3
    statt Hoehenschichten aus Konturen (dz 1 cm -> Treppen; Strahlprobe Sued w06 z 7,5: Plateaus 17-53 cm, Stufen 1,0 cm, Flanke median 0 Grad). Regel 'Raster nur
    Steinoberflaeche' (V3-Rezept). 'raster' (Standard) | 'kontur' = alter Stand. Nur wenn der V3-Weg fuer die Datei an ist und sie Steine hat."""
    if os.environ.get("RCPARK_STEIN_FLAECHE", "raster").strip() == "kontur": return False
    return bool(stein_v3weg_an(str(pfad)) and hat_steine(str(pfad)))


def fuge_modus(pfad):
    """Schalter RCPARK_STEIN_FUGE (18.12.2026, nur V3-Weg): 'rampe' (Standard seit Nutzerwahl 18.12. Wahlbild sued15/sued16) = keine Rille, Stirnkuppen laufen
    als Rampe ins Tal (V3-Profil Sued w06: Kuppen 3-6 cm, Rampen 10-30 cm, Fugen 1-2 cm); 'rille' = Fuge als Rille mit Druck-Mindesttiefe 0,4 mm H0; 'w00,w05' = rampe nur fuer diese Waende."""
    v = os.environ.get("RCPARK_STEIN_FUGE", "rampe").strip()
    if v == "rille": return "rille"
    if v in ("", "rampe"): return "rampe"
    return "rampe" if os.path.basename(pfad).split("_")[0].split(".")[0] in {x.strip() for x in v.split(",") if x.strip()} else "rille"


def hat_steine(pfad):
    """Reliefdatei mit Steinen (stein_id > 0, quader_raster)?"""
    try:
        Z = np.load(pfad); return "stein_id" in Z.files and bool((np.asarray(Z["stein_id"]) > 0).any())
    except Exception: return False


def v3weg_quelle(pfad):
    """Quelle des V3-Steinreliefs fuer eine Reliefdatei: die Datei SELBST, wenn sie Feinrechnung/Mono-Tiefe traegt ('fein' irgendwo wahr - wie V3 nord_mono/
    west_misch), sonst das Netz-Hoehenbild der Wand (relief/<wand>.npz, wie V3 nord_eben). None = keine Quelle (gemeldet vom Aufrufer)."""
    try:
        Z = np.load(pfad)
        if "fein" in Z.files and np.asarray(Z["fein"]).any(): return pfad
    except Exception: return None
    nd = netz_datei(pfad); nv = nd[:-4] + "_voll.npz"                    # _voll = Netz + generierte Quader in den Netzloechern (steine_generieren, ANNAHME 'generiert') wie V3 nord_voll
    for q_ in (nd, nv):                                                  # 18.12.2026: gemessenes Netz ZUERST - Sued w06 _voll war in der Steinzone eben (14/15 cm, Netz 2-8 cm) -> Steine Platten
        if os.path.exists(q_) and os.path.abspath(q_) != os.path.abspath(pfad): return q_
    return None


def quader_maske(Z, ffn):
    """Wandbild-Quaderkarte (putz_wandbild.glatt_karte 'quader', Mehrfoto) im Raster der Reliefdatei Z -> bool H x W oder None (keine Fassade/Karte).
    18.12.2026 RCPARK_STEIN_V3WEG: 'quader' schlaegt die Wandbild-Putzmaske in der Steinzone (Sued w06 ueber dem Torbogen: Putz 42 % auf Quadermauerwerk)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import putz_wandbild as PW
    F = _fassade(Z, ffn)
    if F is None: return None
    K = PW.glatt_karte(ffn, F["id"])
    if K is None or "quader" not in K: return None
    kq = np.asarray(K["quader"], bool); kc = float(K["zelle"]); R = F["raster"]
    rel = np.asarray(Z["rel"]); H, W = rel.shape; px = float(Z["px"]); u0, z0 = float(Z["u0"]), float(Z["z0"])
    a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]; o = np.asarray(F["o"], float); d = np.asarray(F["d"], float)
    uu = u0 + (np.arange(W) + 0.5) * px; zz = z0 + (H - 1 - np.arange(H) + 0.5) * px; uf = (a[None, :] + uu[:, None] * t[None, :] - o) @ d
    j = np.floor((uf - float(R["u0"])) / kc).astype(int); i = np.floor((float(R["z1"]) - zz) / kc).astype(int)
    ok = (i[:, None] >= 0) & (i[:, None] < kq.shape[0]) & (j[None, :] >= 0) & (j[None, :] < kq.shape[1])
    return ok & kq[np.clip(i, 0, kq.shape[0] - 1)[:, None], np.clip(j, 0, kq.shape[1] - 1)[None, :]]


STEIN_V3_MIN_ANTEIL = 0.2      # V3-Weg: Stein traegt Scan-Relief ab 20 % gemessener Zellen (sonst eben auf eigener Stirn = leeres Rechteck mit Rahmen, Sued-Pfeiler 18.12.)
STEIN_V3_FORM_RESERVE = (0.03, 0.05)  # m: Steinlage hoechstens bis Klemme minus Reserve, die Stirnform (Woelbung) behaelt Platz
STEIN_V3_KONTUR_TOL = 0.02     # m: Konturtoleranz der Reliefschichten im V3-Weg (dz = 1 cm wie das 2-cm-Feinrelief), relief_einsatz.koerper(kontur_tol)
STEIN_V3_KLEMME = (-0.10, 0.15)  # m um den Stein-Median bzw. die Kappungsmitte: Klemme von V3 (schwab_v3_gen Beleg 'geklemmt -0,10..+0,15 m', relief_einsatz --klemme)


STEIN_RAUH_KLEMME = 0.03       # m: Rauheit je Zelle hoechstens +-3 cm (Auftrag P-S 16.12.; gemessen Feinrechnung RMS 6-8 mm, V3 4-7 mm)
STEIN_RAUH_SIGMA = 0.035        # m: Hochpass (Gauss) = Strukturen < 7 cm (V3-Vergleich rauheit.py)


def stein_rauheit(t, maske, lab, px, klemme=None, sigma=None):
    """Rauheit der Steinflaechen aus der lokalen Feinrechnung (w*_misch 'fein', COLMAP PatchMatch): Hochpass von t je Stein (normierte Faltung nur ueber
    gemessene Zellen DESSELBEN Steins, damit Fugen/Nachbarn nicht einbluten), geklemmt, mittelwertfrei je Stein. Zellen ohne Messung: 0 (kein Erfinden).
    Liefert (r, info)."""
    kl = STEIN_RAUH_KLEMME if klemme is None else klemme; sg = (STEIN_RAUH_SIGMA if sigma is None else sigma) / px
    lab = np.asarray(lab, np.int32); m = np.asarray(maske, bool) & (lab > 0) & np.isfinite(t); r = np.zeros(t.shape)
    for k, s_ in enumerate(ndi.find_objects(lab), start=1):
        if s_ is None: continue
        s2 = tuple(slice(max(a.start - 6, 0), a.stop + 6) for a in s_); mk = m[s2] & (lab[s2] == k)
        if mk.sum() < 5: continue
        tt = np.where(mk, t[s2], 0.0); w_ = mk.astype(np.float64)
        tp = ndi.gaussian_filter(tt, sg) / np.maximum(ndi.gaussian_filter(w_, sg), 1e-6)
        d = np.clip(np.where(mk, t[s2] - tp, 0.0), -kl, kl); d[mk] -= d[mk].mean(); r[s2][mk] = np.clip(d[mk], -kl, kl)
    st = lab > 0; rms_roh = float(np.sqrt(np.mean(r[m] ** 2))) if m.any() else 0.0
    # Rauschabzug (16.12.2026, Auftrag 'auf V3-Niveau daempfen, Faktor aus Messung'): Zellrauschen der Feinrechnung ist von Zelle zu Zelle unkorreliert,
    # echte Steinkoernung ueber 2 cm korreliert -> Signalanteil = Korrelation benachbarter Zellen (gleicher Stein, beide gemessen), Faktor = Wurzel daraus.
    rho = []
    for ax in (0, 1):
        a_ = r[1:, :] if ax == 0 else r[:, 1:]; b_ = r[:-1, :] if ax == 0 else r[:, :-1]
        la_ = lab[1:, :] if ax == 0 else lab[:, 1:]; lb_ = lab[:-1, :] if ax == 0 else lab[:, :-1]; ma_ = m[1:, :] if ax == 0 else m[:, 1:]; mb_ = m[:-1, :] if ax == 0 else m[:, :-1]
        q = ma_ & mb_ & (la_ == lb_)
        if q.sum() > 50: rho.append(float(np.mean(a_[q] * b_[q]) / max(np.mean(np.r_[a_[q], b_[q]] ** 2), 1e-12)))
    faktor = float(np.sqrt(np.clip(np.mean(rho), 0.0, 1.0))) if rho else 1.0
    r = r * faktor
    info = dict(quelle="lokale Feinrechnung (Relief 'fein', COLMAP PatchMatch) - RCPARK_STEIN_RAUH", klemme_m=kl, sigma_m=round(sg * px, 4),
                nachbar_korrelation=round(float(np.mean(rho)), 3) if rho else None, faktor=round(faktor, 3), rms_roh_mm=round(rms_roh * 1000, 1),
                anteil_steinflaeche=round(float(m.sum() / max(st.sum(), 1)), 3), rms_mm=round(float(np.sqrt(np.mean(r[m] ** 2))) * 1000, 1) if m.any() else None,
                druck="Rauheit seitlich < 7 cm (< 0,8 mm H0) und Hoehe meist < 0,1 mm H0: nur mit feiner Duese/Harz sichtbar")
    return r, info


def netz_datei(pfad):
    """Netz-Hoehenbild derselben Wand (relief_einsatz.py, 5 cm, fassaden_kette Schritt 3): relief/<wand>.npz neben relief/<wand>_*.npz."""
    return os.path.join(os.path.dirname(pfad), os.path.basename(pfad).split("_")[0].split(".")[0] + ".npz")


def netz_ins_raster(Z, N):
    """Netz-Hoehenbild N (dict/npz: rel, a, t, u0, z0, px; rel 0 = Loch; optional oeffnung) bilinear ins Raster von Z (gleiche Wand, Zeile 0 = oben).
    Liefert (hn, ok) - ok nur, wo alle vier Netznachbarn gemessen sind - oder (None, None) bei anderer Wandebene."""
    if not (np.allclose(np.asarray(Z["a"], float)[:2], np.asarray(N["a"], float)[:2], atol=1e-6) and np.allclose(np.asarray(Z["t"], float)[:2], np.asarray(N["t"], float)[:2], atol=1e-6)):
        return None, None
    H, W = np.asarray(Z["rel"]).shape; px = float(Z["px"]); rn = np.asarray(N["rel"], np.float64); Hn, Wn = rn.shape; pn = float(N["px"])
    uu = float(Z["u0"]) + (np.arange(W) + 0.5) * px; zz = float(Z["z0"]) + (H - 1 - np.arange(H) + 0.5) * px
    jn = (uu - float(N["u0"])) / pn - 0.5; i_n = (float(N["z0"]) + Hn * pn - zz) / pn - 0.5
    I, J = np.meshgrid(i_n, jn, indexing="ij")
    v = np.isfinite(rn) & (rn != 0.0)
    if "oeffnung" in N and np.asarray(N["oeffnung"]).shape == rn.shape: v &= ~np.asarray(N["oeffnung"], bool)
    hn = ndi.map_coordinates(np.where(v, rn, 0.0), [I, J], order=1, mode="nearest")
    ok = ndi.map_coordinates(v.astype(np.float64), [I, J], order=1, mode="constant", cval=0.0) > 0.999
    return hn, ok


def stein_netz_kissen(netz, netz_ok, lab, px, breite, massstab=None, klemme=None, min_anteil=None, absolut=False):
    """V3-Mauerwerk-Verfahren je Stein (16.12.2026): Relief der Stirnflaeche aus dem Netz-Hoehenbild (Woelbung, Kissen, Unruhe), Umriss/Steinlage = lab (Fotos).
    d = Netz minus Netz-Median des Steins, geklemmt (STEIN_NETZ_KLEMME), Druck: Gauss sigma = Mindestmass/4 (keine Struktur schmaler als MINMM x SCALE),
    mittelwerttreu je Stein (Lage bleibt die gemessene Stirn). Stein mit < STEIN_NETZ_MIN_ANTEIL Netz: d = 0 (gezaehlt).
    Liefert (d, traegt[n+1] bool, info)."""
    kl = klemme or STEIN_NETZ_KLEMME; ma = STEIN_NETZ_MIN_ANTEIL if min_anteil is None else min_anteil
    lab = np.asarray(lab, np.int32); n = int(lab.max()); idx = np.arange(1, n + 1); nz = np.asarray(netz, np.float64)
    okm = np.asarray(netz_ok, bool) & np.isfinite(nz) & (lab > 0)
    with np.errstate(invalid="ignore", divide="ignore"): ant = np.nan_to_num(np.asarray(ndi.mean(okm.astype(np.float64), lab, idx), float))
    med = np.asarray(ndi.median(np.where(okm, nz, 0.0), np.where(okm, lab, 0), idx), float) if okm.any() else np.full(n, np.nan)
    traegt = np.r_[False, (ant >= ma) & np.isfinite(med)]
    tz = traegt[lab] & (lab > 0)
    # absolut (18.12.2026, RCPARK_STEIN_V3WEG, Sued w06 ueber dem Torbogen: Steine mittelwertfrei je Stein = +-1,8 cm, 68 % der Steinzellen > 1 cm hinter der
    # Koerperflaeche, nur Inseln sichtbar): wie V3 das Relief relativ zum Median ALLER Steinzellen (Stein-zu-Stein-Hoehen bleiben), nicht je Stein
    d = np.where(okm & tz, np.clip(nz - np.r_[0.0, np.nan_to_num(med)][lab], kl[0], kl[1]), 0.0)
    if absolut:                                                          # Steinlage (Stein-Median gegen alle Steine) dazu, enger geklemmt, damit die Stirnform nicht an der Klemme flach wird
        m_all = float(np.median(nz[okm & tz])) if (okm & tz).any() else 0.0  # (Sued-Pfeiler 18.12.: Sockelsteine +15 cm -> volle Klemme = leere Rechtecke)
        lage = np.r_[0.0, np.clip(np.nan_to_num(med) - m_all, kl[0] + STEIN_V3_FORM_RESERVE[0], kl[1] - STEIN_V3_FORM_RESERVE[1])]
        d = np.where(okm & tz, d + lage[lab], 0.0)
    s_ = max(0.25 * breite / px, 0.5); w_ = tz.astype(np.float64)
    roh = d.copy()
    d = np.where(tz, ndi.gaussian_filter(d * w_, s_) / np.maximum(ndi.gaussian_filter(w_, s_), 1e-6), 0.0)
    with np.errstate(invalid="ignore", divide="ignore"): mw = np.r_[0.0, np.nan_to_num(np.asarray(ndi.mean(d, np.where(tz, lab, 0), idx), float))]
    d = np.where(tz, np.clip(d if absolut else d - mw[lab], kl[0], kl[1]), 0.0)
    schwelle = STEIN_NETZ_HOEHE_MM * float(massstab or SCALE) / 1000.0; sb = max(0.5 * breite / px, 0.5)
    def unter(x): hp = x - ndi.gaussian_filter(x, sb); return round(float(np.mean(np.abs(hp[tz]) > schwelle)), 3) if tz.any() else 0.0
    info = dict(quelle="Netz-Hoehenbild (relief_einsatz, OpenMVS) je Stein, RCPARK_STEIN_NETZ", steine=n, traegt=int(traegt.sum()), ohne_netz=int(n - traegt.sum()),
                klemme_m=list(kl), glaettung_sigma_m=round(s_ * px, 4), d_p5_p95_m=[round(float(x), 3) for x in np.percentile(d[tz], [5, 95])] if tz.any() else None,
                unter_mindestmass_vorher=unter(roh), unter_mindestmass_nachher=unter(d), mindestmass_m=round(breite, 3), hoehe_schwelle_m=round(schwelle, 4))
    return d, traegt, info


STEIN_V3_UNTER_PERZENTIL = 5   # % der Steinzellen, die im V3-Weg unter der Stirn-/Putzflaeche (= Grundkoerper) liegen duerfen (Rest steht davor, sichtbar)
STEIN_V3_FORM_MIN = 0.01      # m: Stein mit Stirnform-Spanne (P5-P95) unter 1 cm gilt als 'ohne Stirnform' (Platte) -> Bossen-Annahme (Rauschband Feinrechnung ~1 cm, BOSSEN_MIN_M)
STEIN_V3_BOSSEN_MIN_STEINE = 10  # so viele gemessene Steine mit Stirnform braucht die Wand, um die Bossen-Verteilung abzuleiten (wie BOSSEN_MIN_STEINE)
STEIN_V3_BOSSEN_NACHBARN = 15    # Verteilung je Annahme-Stein: die 15 gemessenen Steine mit der aehnlichsten Flaeche


def _spanne(v):
    return float(np.percentile(v, 95) - np.percentile(v, 5)) if v.size >= 6 else 0.0


def bossen_annahme(lab, px, dn, traegt, breite, ids_annahme=None):
    """V3-Weg (18.12.2026, Koordinator Fassung 5): Stirnform fuer Steine OHNE gemessene Form (kein Netz/Mono oder Spanne < STEIN_V3_FORM_MIN) als ANNAHME.
    Kissen/Bossen je Stein (Randschlag zur Fuge, Mitte vor) + Rauheit; Amplitude und Rauheit NICHT frei: je Stein gezogen aus den gemessenen Steinen derselben Wand
    (Spanne P5-P95 und Rauheit der STEIN_V3_BOSSEN_NACHBARN Steine aehnlichster Flaeche), deterministisch per Stein-ID. Mittelwertfrei je Stein (Lage bleibt).
    Druck: Profil und Rauheit mit Gauss sigma >= Druckbreite/2 geglaettet. Liefert (add HxW, annahme_ids, info)."""
    lab = np.asarray(lab, np.int32); n = int(lab.max()); add = np.zeros(lab.shape, np.float64)
    if n == 0: return add, [], dict(gebaut=False, grund="keine Steine")
    tr = np.asarray(traegt, bool); spann = np.zeros(n + 1); rauh = np.zeros(n + 1); fl = np.bincount(lab.ravel(), minlength=n + 1).astype(float)
    glatt = ndi.gaussian_filter(dn, max(1.0, 0.05 / px))
    for k in range(1, n + 1):
        if not tr[k]: continue
        m = lab == k; spann[k] = _spanne(dn[m]); rauh[k] = float(np.std((dn - glatt)[m])) if m.sum() >= 6 else 0.0
    mess = np.flatnonzero(tr & (spann >= STEIN_V3_FORM_MIN)); mess = mess[mess > 0]
    ohne = [k for k in range(1, n + 1) if (not tr[k]) or spann[k] < STEIN_V3_FORM_MIN] if ids_annahme is None else list(ids_annahme)
    info = dict(gemessen_mit_form=int(len(mess)), ohne_form=len(ohne), gemessen_m2=round(float(fl[mess].sum()) * px * px, 2))
    if len(mess) < STEIN_V3_BOSSEN_MIN_STEINE:
        return add, [], dict(info, gebaut=False, grund=f"nur {len(mess)} gemessene Steine mit Stirnform (< {STEIN_V3_BOSSEN_MIN_STEINE}) - keine Verteilung, Steine bleiben eben")
    sl = ndi.find_objects(lab); sig = max(1.0, 0.5 * breite / px); amps = []
    for k in ohne:
        if k > n or sl[k - 1] is None: continue
        near = mess[np.argsort(np.abs(np.log(fl[mess] + 1) - np.log(fl[k] + 1)))[:STEIN_V3_BOSSEN_NACHBARN]]
        j = near[(k * 2654435761) % len(near)]                           # deterministisch je Stein-ID
        s0, r0 = spann[j], rauh[j]
        y0, x0 = sl[k - 1][0].start, sl[k - 1][1].start; m = lab[sl[k - 1]] == k
        dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1] * px
        rb = max(breite, BOSSEN_RAND * float(dt.max()))                  # Kuppe ueber den ganzen Steinradius (BOSSEN_RAND; 30 % gab ebene Plateaus = 'Platten', Profilschnitt Sued w06 18.12.)
        x_ = np.clip(dt / rb, 0, 1); prof = ndi.gaussian_filter(1.0 - (1.0 - x_) ** 2, sig)   # gewoelbt: steil am Rand, flach gerundet in der Mitte (keine Plateauflaeche)
        rng = np.random.default_rng(int(k)); rr = ndi.gaussian_filter(rng.standard_normal(m.shape), sig); rr = rr / max(float(np.std(rr[m])), 1e-9) * r0
        f = prof / max(_spanne(prof[m]), 1e-6) * s0 + rr                 # Kissen auf die gezogene Spanne, dazu die gezogene Rauheit
        f = f - float(f[m].mean())
        sub = add[sl[k - 1]]; sub[m] = f[m]; amps.append(s0)
    am = [k for k in ohne if k <= n]
    return add, am, dict(info, gebaut=True, annahme_m2=round(float(fl[am].sum()) * px * px, 2), spanne_annahme_median_m=round(float(np.median(amps)), 3) if amps else None,
                         quelle="ANNAHME annahme_stirn: Bossen-Kuppe ueber den Steinradius (BOSSEN_RAND) + Rauheit, Amplitude/Rauheit je Stein aus gemessenen Steinen derselben Wand (aehnliche Flaeche, deterministisch per ID)")


STEIN_V3_RAU_PERZENTIL = 75      # Scan-Rauheit: Zelle der Quaderkarte traegt Stein-Beleg, wenn ihre Netz-Rauheit (Hochpass 15 cm, RMS 0,5 m) ueber diesem Perzentil
                                 # der Putzzellen derselben Wand liegt (Sued w06 18.12.: Mauerwerk z 5-10 Median 0,80 cm, Putz 0,35-0,45, Malerei z 13-19 0,42)
STEIN_V3_ZONE_MIN_M2 = 1.0       # m2: kleinste zusammenhaengende Steinzone (~8 Steine der Wand); kleinere Inseln (Uhrring, Gesimsband) bleiben glatt
STEIN_V3_GRENZ_ABSTAND = 0.15    # m: generierte Quader halten diesen Abstand zur Grenze der belegten Steinzone (Stein/Putz-Grenze nicht mit Annahme-Steinen ueberbauen)


def steinzone_beleg(Z, ffn, fid, hn, ok_n):
    """V3-Weg (18.12.2026, Koordinator: Sued f01 Wandmalerei las die Quaderkarte als Stein): Steinzone = Wandbild-Quaderkarte (Feinstruktur) UND keine Putzfarbe
    (putz_wandbild.material_karte, Mehrheit >= 3 Fotos) UND, wo Netz vorhanden, Scan-Rauheit ueber dem Putzbezug der Wand (STEIN_V3_RAU_PERZENTIL). Farbe uneinig = kein Beleg.
    -> (bool HxW oder None, info)."""
    qm = quader_maske(Z, ffn)
    if qm is None: return None, dict(grund="keine Quaderkarte")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import putz_wandbild as PW
    rel = np.asarray(Z["rel"]); H, W = rel.shape; px = float(Z["px"]); zb = qm.copy(); info = dict(quaderkarte_m2=round(float(qm.sum()) * px * px, 2))
    M = PW.material_karte(ffn, fid); pw = None
    if M is not None:
        F = _fassade(Z, ffn); a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]; o = np.asarray(F["o"], float); d = np.asarray(F["d"], float)
        uu = float(Z["u0"]) + (np.arange(W) + 0.5) * px; zz = float(Z["z0"]) + (H - 1 - np.arange(H) + 0.5) * px; uf = (a[None, :] + uu[:, None] * t[None, :] - o) @ d
        kc = float(M["zelle"]); j = np.floor((uf - float(M["u0"])) / kc).astype(int); i = np.floor((float(M["z1"]) - zz) / kc).astype(int)
        def auf(K):
            ok = (i[:, None] >= 0) & (i[:, None] < K.shape[0]) & (j[None, :] >= 0) & (j[None, :] < K.shape[1])
            return ok & K[np.clip(i, 0, K.shape[0] - 1)[:, None], np.clip(j, 0, K.shape[1] - 1)[None, :]]
        pf, un = auf(M["putz_farbe"]), auf(M["uneinig"]); zb &= ~pf & ~un
        Kp = PW.glatt_karte(ffn, fid); pw = auf(np.asarray(Kp["putz"], bool)) if Kp is not None and "putz" in Kp else None
        info.update(putzfarbe_m2=round(float((qm & pf).sum()) * px * px, 2), farbe_uneinig_m2=round(float((qm & un).sum()) * px * px, 2))
    else: info["farbe"] = "kein Farbbeleg (Einzelbilder fehlen)"
    if hn is not None and ok_n is not None and np.asarray(ok_n).any():
        ok = np.asarray(ok_n, bool); h = np.where(ok, hn, 0.0); g = ndi.gaussian_filter(ok.astype(float), 0.15 / px)
        hp = np.where(ok, hn - ndi.gaussian_filter(h, 0.15 / px) / np.maximum(g, 1e-6), 0.0); k = int(0.5 / px) | 1
        rms = np.sqrt(np.maximum(ndi.uniform_filter(hp ** 2, k), 0.0) / np.maximum(ndi.uniform_filter(ok.astype(float), k), 1e-6))
        pz = ok & ~qm & (pw if pw is not None else True)                  # Putzbezug = Wandbild-Putzkarte (glatt in >= 3 Fotos) ausserhalb der Quaderkarte
        if pz.sum() * px * px >= 2.0:
            thr = float(np.percentile(rms[pz], STEIN_V3_RAU_PERZENTIL)); glatt_ = ok & (rms < thr)
            info.update(putz_rauheit_schwelle_cm=round(thr * 100, 2), scan_glatt_m2=round(float((zb & glatt_).sum()) * px * px, 2)); zb &= ~glatt_
        else: info["rauheit"] = "zu wenig Putzbezug (< 2 m2) - kein Rauheitsbeleg"
    k2 = max(1, int(round(0.25 / px))) | 1; zb = ndi.binary_opening(zb, np.ones((k2, k2))) if zb.any() else zb   # Flecken < 25 cm sind keine Steinzone
    if zb.any():                                                          # Inseln unter STEIN_V3_ZONE_MIN_M2 (Uhrring, Gesimsband: Sued w06 18.12.) sind keine Mauerwerksflaeche
        lz, nz_ = ndi.label(zb); fl_ = np.bincount(lz.ravel()) * px * px; klein = np.flatnonzero(fl_ < STEIN_V3_ZONE_MIN_M2); klein = klein[klein > 0]
        info["inseln_weg"] = int(len(klein)); info["inseln_weg_m2"] = round(float(fl_[klein].sum()), 2); zb &= ~np.isin(lz, klein)
    info["steinzone_m2"] = round(float(zb.sum()) * px * px, 2)
    return zb, info


STEIN_V3_GEN_MIN_STEINE = 10   # so viele gelabelte Steine braucht die Wand, um Lagenhoehe/Steinlaenge fuer generierte Quader abzuleiten


def quader_generieren(lab, frei, px, z0):
    """V3-Weg: Zellen der Wandbild-Quaderkarte ohne Stein-Label mit Quadern im Laeuferverband fuellen (ANNAHME 'generiert', wie steine_generieren in V3 _voll).
    Lagenhoehe und Steinlaenge = Median der gelabelten Steine derselben Wand (Hoehe/Breite der Umrisskaesten), Lagen ab z = 0 der Wand gezaehlt, jede zweite
    Lage um eine halbe Laenge versetzt; Reststuecke unter 1/4 der Steinflaeche fallen weg (bleiben glatt). Fugen entstehen in quader_relief an den Labelgrenzen.
    Liefert (lab_neu, info)."""
    lab = np.asarray(lab, np.int32).copy(); n = int(lab.max())
    if not np.asarray(frei, bool).any(): return lab, dict(steine=0, m2=0.0)
    sl = [s for s in ndi.find_objects(lab) if s is not None]
    if len(sl) < STEIN_V3_GEN_MIN_STEINE: return lab, dict(steine=0, m2=0.0, grund=f"nur {len(sl)} gelabelte Steine (< {STEIN_V3_GEN_MIN_STEINE}) - keine Lagenhoehe")
    hL = float(np.median([s[0].stop - s[0].start for s in sl])); LL = float(np.median([s[1].stop - s[1].start for s in sl]))
    H, W = lab.shape; ii, jj = np.mgrid[0:H, 0:W]; zc = (float(z0) / px + (H - 1 - ii)) if z0 is not None else (H - 1 - ii).astype(float)
    reihe = np.floor(zc / hL).astype(np.int64); spalte = np.floor((jj + (reihe % 2) * 0.5 * LL) / LL).astype(np.int64)
    key = np.where(frei, reihe * 100000 + spalte, -1); u_, inv_ = np.unique(key, return_inverse=True); inv_ = inv_.reshape(H, W)
    neu = np.zeros_like(lab); cnt = np.bincount(inv_.ravel(), minlength=len(u_)); m_min = 0.25 * hL * LL; k = n
    for q, kv in enumerate(u_):
        if kv < 0 or cnt[q] < m_min: continue
        k += 1; neu[inv_ == q] = k
    lab = np.where(neu > 0, neu, lab).astype(np.int32)
    return lab, dict(steine=int(k - n), m2=round(float((neu > 0).sum()) * px * px, 2), lagenhoehe_m=round(hL * px, 3), steinlaenge_m=round(LL * px, 3),
                     quelle="ANNAHME 'generiert': Laeuferverband, Lagenhoehe/Laenge = Median der gelabelten Steine der Wand")


def quader_relief(tiefe, lab, px, gueltig=None, massstab=None, min_mm=None, min_mess=0.2, bossen=None, kissen=None, netz=None, netz_ok=None, rauh=None, v3weg=False, fuge_modus_aktiv="rille", putz_flaeche=None):
    """Hoehenbild mit ebenen Steinen und druckbaren Rillen. tiefe: Relief (m, + = vor der Wand), lab: Steinnummern im selben Raster (0 = kein Stein),
    gueltig: Zellen mit gemessener Tiefe (sonst alle). Zellen ausserhalb der Steinflaeche bleiben unveraendert.
    Stirnflaeche = Median der gueltigen Tiefe im Stein (>= min_mess Anteil und >= 3 Zellen gemessen), sonst naechster gemessener Stein.
    Rille: Zellen der Steinflaeche naeher als Breite/2 an einer Fuge (Zelle zwischen zwei Steinen); Grund = niedrigerer Nachbarstein - Rillentiefe.
    bossen (16.12.2026, P-S): Woelbung aus dem FEINRELIEF (bossen_kissen) = Gestalt aus Netz/Mono-Tiefe -> nur noch mit bossen=True oder BOSSEN_NETZ=1 (alter Stand).
    kissen: fertiges Kissen-Hoehenbild aus FOTOS (stein_oberflaeche.kissen_glatt, Mehrfoto-Parallaxe) - wird auf die Stirnflaechen gelegt.
    Liefert (h, info)."""
    if bossen is None: bossen = os.environ.get("BOSSEN_NETZ") == "1"
    t = np.asarray(tiefe, np.float64); lab = np.asarray(lab, np.int32); n = int(lab.max()); info = dict(steine=n)
    if n == 0: return t.astype(np.float32), info
    g = np.ones(t.shape, bool) if gueltig is None else np.asarray(gueltig, bool)
    g = g & np.isfinite(t); idx = np.arange(1, n + 1)
    fl = ndi.sum(np.ones(t.shape), lab, idx); gm = ndi.sum(g.astype(np.float64), lab, idx)
    lg = np.where(g, lab, 0); fr = np.asarray(ndi.median(np.where(g, t, 0.0), lg, idx), np.float64) if (lg > 0).any() else np.full(n, np.nan)
    gem = (gm >= np.maximum(min_mess * fl, 3)); fr = np.where(gem, fr, np.nan)
    if not gem.any(): fr[:] = float(np.median(t[g])) if g.any() else 0.0; gem[:] = False
    elif not gem.all():                                                  # Stein ohne Messung: Front des naechsten gemessenen Steins (Abstand im Bild)
        F = np.r_[np.nan, fr][lab]; ok = np.isfinite(F) & (lab > 0)
        _, (ii, jj) = ndi.distance_transform_edt(~ok, return_indices=True); nah = F[ii, jj]
        for k in np.flatnonzero(~gem): fr[k] = float(np.median(nah[lab == k + 1]))
    stein = lab > 0; F = np.r_[np.nan, fr][lab]
    # Fugenzellen: zwischen Steinen (nicht am Rand zur Putzflaeche - dort ist schon die Stufe Stein/Putz)
    hull = ndi.binary_closing(stein, np.ones((5, 5))) | stein; fuge = hull & ~stein
    mx = ndi.maximum_filter(lab, size=5); mn = ndi.minimum_filter(np.where(stein, lab, n + 1), size=5)
    zwischen = fuge & (mn <= n) & (mx != mn)                             # Fugenzelle mit zwei verschiedenen Steinen im 5x5-Fenster
    for ax in (0, 1):                                                    # Steine, die im groeberen Raster direkt aneinanderstossen (Fugenlinie beim Abtasten verloren): Grenze = Fuge
        A_ = lab[:-1, :] if ax == 0 else lab[:, :-1]; B_ = lab[1:, :] if ax == 0 else lab[:, 1:]; m_ = (A_ > 0) & (B_ > 0) & (A_ != B_)
        if ax == 0: zwischen[:-1, :] |= m_; zwischen[1:, :] |= m_
        else: zwischen[:, :-1] |= m_; zwischen[:, 1:] |= m_
    breite, tief_min = druckmass(massstab, min_mm)
    tg = t[fuge & g]; nb = ndi.minimum_filter(np.where(stein, F, np.inf), size=5)
    tief_gem = float(np.median(np.clip(nb[fuge & g & np.isfinite(nb)] - t[fuge & g & np.isfinite(nb)], 0, None))) if (fuge & g & np.isfinite(nb)).sum() >= 10 else 0.0
    tief = max(tief_min, tief_gem)
    dt = ndi.distance_transform_edt(~zwischen) * px; rille = (hull & (dt <= 0.5 * breite)) & (ndi.binary_dilation(zwischen, np.ones((3, 3))) | stein)
    Ffill = F.copy(); okF = np.isfinite(Ffill)
    if okF.any():
        _, (ii, jj) = ndi.distance_transform_edt(~okF, return_indices=True); Ffill = Ffill[ii, jj]
    k_ = max(3, int(np.ceil(breite / px)) + 2) | 1; boden = ndi.minimum_filter(Ffill, size=k_) - tief
    h = t.copy(); h[stein] = F[stein]
    if netz is not None:                                                 # 16.12.2026 RCPARK_STEIN_NETZ: Steinflaechen-Relief aus dem Netz (V3-Verfahren), Umriss/Rillen aus Fotos
        ok_n = np.ones(t.shape, bool) if netz_ok is None else np.asarray(netz_ok, bool); nz = np.asarray(netz, np.float64)
        dn, traegt, ninfo = stein_netz_kissen(nz, ok_n, lab, px, breite, massstab, absolut=v3weg, min_anteil=STEIN_V3_MIN_ANTEIL if v3weg else None)
        tz = traegt[lab] & stein
        if v3weg and tz.any():                                             # V3-Weg: Steinlage = Scan-Relief um die mittlere Stirn (nicht je Stein eben); 18.12.2026: Zone so gelegt,
            v_ = float(np.percentile(dn[tz], STEIN_V3_UNTER_PERZENTIL))   # dass nur STEIN_V3_UNTER_PERZENTIL % der Steinzellen unter der Stirn-/Putzflaeche liegen - darunter verschwindet
            ref_ = float(putz_flaeche) if putz_flaeche is not None and np.isfinite(putz_flaeche) else float(np.median(F[tz]))   # 18.12.2026: Bezug = PUTZflaeche der Datei (kommt
            ninfo["bezug"] = "putz" if putz_flaeche is not None and np.isfinite(putz_flaeche) else "steinmedian"; ninfo["bezug_m"] = round(ref_, 3)   # auf den Koerper), sonst Steinmedian
            h[tz] = ref_ + dn[tz] - v_; ninfo["absolut"] = True; ninfo["zone_vor_m"] = round(-v_, 3)   # das Relief im Grundkoerper (Sued w06: nur Kuppen sichtbar = Platten)
        else: h[tz] = h[tz] + dn[tz]
        if v3weg:                                                        # Steine ohne gemessene Stirnform (Platten, generierte Quader): Bossen-Annahme aus der Verteilung der Wand
            dform = dn - np.r_[0.0, np.asarray(ndi.mean(dn, lab, idx))][lab] * (lab > 0)   # Form je Stein ohne die Steinlage
            ba, ba_ids, binf = bossen_annahme(lab, px, np.where(stein, dform, 0.0), traegt, breite)
            if ba_ids: m_ba = np.isin(lab, ba_ids); h[m_ba] = h[m_ba] + ba[m_ba]
            info["annahme_stirn"] = dict(binf, ids=[int(x) for x in ba_ids])
        if kissen is not None: rest = stein & ~tz; h[rest] = h[rest] + np.asarray(kissen, np.float64)[rest]; ninfo["foto_kissen_steine"] = int(ninfo["ohne_netz"])
        # Fugentiefe aus dem Netz: Netz in der Fugenzelle unter der Netz-Steinkante daneben (niedrigste Steinzelle im 5x5-Fenster)
        kante = ndi.minimum_filter(np.where(stein & ok_n, nz, np.inf), size=5); fz = zwischen & ~stein & ok_n & np.isfinite(kante)
        tn = float(np.median(np.clip(kante[fz] - nz[fz], 0, None))) if fz.sum() >= 10 else None
        ninfo["fugentiefe_netz_m"] = round(tn, 3) if tn is not None else None; ninfo["fugen_zellen_netz"] = int(fz.sum())
        if tn is not None: tief = max(tief_min, tn)                     # Fugentiefe = Netz (sonst wie bisher: Druckmindesttiefe / Feinrelief)
        kb = ndi.minimum_filter(np.where(stein, h, np.inf), size=k_)    # Rillengrund unter der GEBAUTEN Steinkante (Kissenrand liegt unter der Stirn)
        boden = np.where(np.isfinite(kb), kb, ndi.minimum_filter(Ffill, size=k_)) - tief
        ninfo["gebaut"] = bool(traegt.any()); info["stein_netz"] = ninfo; info["bossen"] = dict(quelle="Netz (RCPARK_STEIN_NETZ)", gebaut=bool(traegt.any()))
    elif bossen:                                                         # 30.11.2026 Befund 4: Buckelquader als gemessene Kissen statt ebener 'Ziegel'
        kis, binfo = bossen_kissen(t, lab, px, g); info["bossen"] = binfo
        if kis is not None: h[stein] = h[stein] + kis[stein]
    elif kissen is not None:                                             # 16.12.2026 P-S: Bossen aus Fotos (stein_oberflaeche), Kuppe ohne Grate
        h[stein] = h[stein] + np.asarray(kissen, np.float64)[stein]; info["bossen"] = dict(quelle="stein_oberflaeche (Mehrfoto-Parallaxe)", gebaut=True)
    else: info["bossen"] = dict(gebaut=False, grund="keine Fotomessung der Woelbung - Stirnflaeche eben (Netz-Woelbung nur mit BOSSEN_NETZ=1)")
    if rauh is not None:                                                 # 16.12.2026 RCPARK_STEIN_RAUH: Feinrechnungs-Rauheit auf die Stirnflaechen (Umriss/Rillen bleiben Fotos)
        rr, rinfo = stein_rauheit(t, np.asarray(rauh, bool) & g, lab, px); h[stein] = h[stein] + rr[stein]; info["stein_rauh"] = rinfo
    if v3weg and fuge_modus_aktiv == "rampe":                           # 18.12.2026 Variante 'rampe' (RCPARK_STEIN_FUGE): keine Rille mit Mindesttiefe - Fugenzellen = geglaettetes Mittel der
        w_ = stein & ~rille; sg_ = max(1.0, breite / px)                 # angrenzenden Stirnflaechen (Talsohle aus der Kuppe/dem Netz, keine erzwungene Tiefe), Flanke = Kuppenrampe
        s_ = ndi.gaussian_filter(np.where(w_, h, 0.0), sg_) / np.maximum(ndi.gaussian_filter(w_.astype(np.float64), sg_), 1e-6)
        ok_ = rille & (ndi.gaussian_filter(w_.astype(np.float64), sg_) > 1e-3); h[ok_] = s_[ok_]; h[rille & ~ok_] = boden[rille & ~ok_]
        info["fuge_modus"] = "rampe"
    else:
        h[rille] = boden[rille]; info["fuge_modus"] = "rille"
    info.update(gemessen=int(gem.sum()), front_p5_p95_m=[round(float(x), 3) for x in np.percentile(fr, [5, 95])], rille_breite_m=round(breite, 3), rille_tiefe_m=round(tief, 3),
                rille_tiefe_gemessen_m=round(tief_gem, 3), rille_mm=[round(breite * 1000 / float(massstab or SCALE), 2), round(tief * 1000 / float(massstab or SCALE), 2)],
                rillen_anteil=round(float(rille.mean()), 3), fuge_tiefe_median_m=round(float(np.median(tg)), 3) if len(tg) else None)
    return h.astype(np.float32), info


def eckquader_bloecke(lab, px, z0, ecke_links=True, ecke_rechts=True, rand=0.10):
    """Eckquader = Steine, die bis an das Wandende reichen (<= rand m). lab: Steinnummern (Zeile 0 = oben, Spalte 0 = Wandanfang), z0 = Unterkante des Rasters.
    Je Ende: Liste dict(z0, z1, hoehe, laenge) von unten nach oben + lang/kurz (Schwelle = Mitte zwischen den Laengen-Quartilen) + Zahnung (Anteil der Lagenwechsel lang<->kurz)."""
    lab = np.asarray(lab, np.int32); H, W = lab.shape; r_ = max(1, int(round(rand / px))); erg = {}
    for ende, ok in (("anfang", ecke_links), ("ende", ecke_rechts)):
        if not ok: continue
        L = lab if ende == "anfang" else lab[:, ::-1]; ids = np.unique(L[:, :r_]); ids = ids[ids > 0]; bl = []
        for i in ids:
            ys, xs = np.nonzero(L == i)
            if xs.min() >= r_: continue
            bl.append(dict(z0=round(z0 + (H - ys.max() - 1) * px, 3), z1=round(z0 + (H - ys.min()) * px, 3), hoehe=round((ys.max() - ys.min() + 1) * px, 3), laenge=round((xs.max() + 1) * px, 3)))
        bl.sort(key=lambda b: b["z0"])
        if len(bl) >= 2:
            ls = np.array([b["laenge"] for b in bl]); q1, q3 = np.percentile(ls, [25, 75]); sw = 0.5 * (q1 + q3)
            art = ["lang" if x > sw else "kurz" for x in ls]; wechsel = float(np.mean([a_ != b_ for a_, b_ in zip(art[:-1], art[1:])]))
            for b, a_ in zip(bl, art): b["art"] = a_
            erg[ende] = dict(bloecke=bl, lang_m=round(float(np.median(ls[ls > sw])) if (ls > sw).any() else 0.0, 3), kurz_m=round(float(np.median(ls[ls <= sw])), 3), zahnung=round(wechsel, 2),
                             hoehe_median_m=round(float(np.median([b["hoehe"] for b in bl])), 3))
        elif bl: erg[ende] = dict(bloecke=bl, zahnung=0.0)
    return erg


def _bogen_linie(bogen, c):
    """Bogenlinie (nur oberhalb des Kaempfers) aus tools/nischen_fenster.umriss: Punkte (u, z), Tangente, Normale NACH AUSSEN (weg von der Oeffnung), Bogenlaenge s."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from nischen_fenster import umriss
    m, b, zk, zt = float(bogen["u"]), float(bogen["breite"]), float(bogen["kaempfer"]), float(bogen["scheitel"])
    P = umriss(bogen["form"], m - b / 2, m + b / 2, zk, zk, zt, schritt=c / 2); P = P[P[:, 1] > zk + c / 4]      # ohne die Kaempferlinie (Sohle des Umrisses)
    if len(P) < 10: return None
    pts = P[:, :2]; nrm = -P[:, 2:4]; tg = np.gradient(pts, axis=0); tg /= np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-9)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    return pts, tg, nrm, s


def keilsteine(antwort, lab, c, uu, zz, bogen, vz=1.0, frei=None, gueltig=None, r_max=1.8, band=(0.2, 1.2), stoss_min=0.15, schwelle=2.4, min_fugen=3, min_stein_m2=0.01,
               kohaerenz_min=0.5, amp_min=0.25, radial_tol=0.06):
    """KEILSTEINE UM EINEN BOGEN aus dem Wandbild (21.11.2026 spaet, Schwabentor Stadtseite: das Quaderraster baute die Bogensteine als Rechtecke quer ueber die
    radialen Fugen). Koordinaten je Zelle: s = Bogenlaenge des Fusspunkts auf der Bogenlinie (bogen: form, u, breite, kaempfer, scheitel - oeffnungen_auto.json),
    r = Abstand nach aussen. Linien gleicher s stehen SENKRECHT auf der Bogenlinie = radiale Fugen.
      Ring    = r-Bereich, in dem radiale Fugen stehen: KOHAERENZ = Korrelation der (hochpassgefilterten) s-Profile zweier 10-cm-Scheiben im Abstand 10 cm - radiale
                Fugen liegen in beiden an derselben Stelle s, Lagerfugen/Stossfugen eines Rechteckverbands nicht (Probe Schwabentor: Ring 0,73-0,80, Quader 0,0-0,3).
                Ring = zusammenhaengend um das Maximum mit >= max(50 %, kohaerenz_min). Die Bogenlinie ist oft die lichte Innenkante (Gewaende ohne Fugen davor).
                Kohaerenz < kohaerenz_min oder Profil ohne Fugenhub (< amp_min) -> KEINE Keilsteine (Putzbogen, nichts erfinden).
      Fugen   = Spitzen im s-Profil (Median im Ring 15..85 %), Abstand >= stoss_min, und RADIAL: in innerer und aeusserer Ringhaelfte an derselben Stelle (+- radial_tol);
                >= min_fugen sonst keine Keilsteine.
      je Stein eigener Ruecken: Spitze im r-Profil des Steins zwischen 60 und 150 % der Steinhoehe, sonst der gemeinsame.
    Zellen im Ring bekommen neue Steinnummern (Grenzen = radiale Fugen und Ruecken -> Rillen in quader_relief); Reste alter Rechtecksteine < min_stein_m2 gehen an den
    naechsten Keilstein. Liefert (lab_neu, keil_ids, info). antwort, lab, frei, gueltig: H x W im Wandraster (Zeile 0 = oben), uu: u je Spalte, zz: z je Zeile."""
    from scipy.signal import find_peaks
    from scipy.spatial import cKDTree
    L_ = _bogen_linie(bogen, c); lab = np.asarray(lab, np.int32).copy(); leer = (lab, np.zeros(0, np.int32))
    if L_ is None: return (*leer, dict(grund="Bogenlinie zu kurz"))
    pts, tg, nrm, s = L_; H, W = lab.shape
    uL, uR = pts[:, 0].min() - r_max, pts[:, 0].max() + r_max; zlo, zhi = float(bogen["kaempfer"]), pts[:, 1].max() + r_max
    jj = np.flatnonzero((uu >= uL) & (uu <= uR)); ii = np.flatnonzero((zz >= zlo) & (zz <= zhi))
    if len(jj) < 5 or len(ii) < 5: return (*leer, dict(grund="Bogen ausserhalb des Ausschnitts"))
    I, J = np.meshgrid(ii, jj, indexing="ij"); X = np.stack([uu[J].ravel(), zz[I].ravel()], 1)
    _, k = cKDTree(pts).query(X); v_ = X - pts[k]; r = np.einsum("ij,ij->i", v_, nrm[k]); a_ = np.abs(np.einsum("ij,ij->i", v_, tg[k]))
    ok = (r > 0) & (r <= r_max) & (k >= 2) & (k <= len(pts) - 3) & (a_ <= np.maximum(c, 0.6 * r))      # Fusspunkt innen (Spitzbogen-Scheitel: zwei Tangenten -> grosszuegig)
    # IN DER OEFFNUNG (lichte Bogenlinie, darunter die Pfeilerflucht) ist kein Mauerwerk der Wand: alte Rechtecksteine, die zu >= 50 % dort liegen, entfallen
    # (Probe Schwabentor: Gewoelbe/Torweg hinter dem Bogen bekam 'Steine', die Oeffnungsmaske des Reliefs ist dort lueckig)
    m0, b0, zk0 = float(bogen["u"]), float(bogen["breite"]), float(bogen["kaempfer"]); Iv, Jv = I.ravel(), J.ravel()
    drin = ((r < 0) & (k >= 2) & (k <= len(pts) - 3)) | ((X[:, 1] <= zk0) & (np.abs(X[:, 0] - m0) < b0 / 2))
    ids_ = lab[Iv, Jv]; weg_innen = 0
    if (ids_ > 0).any():
        n_all = np.bincount(lab.ravel(), minlength=lab.max() + 1); n_in = np.bincount(ids_[drin & (ids_ > 0)], minlength=lab.max() + 1)
        raus = np.flatnonzero((n_in >= 0.5 * np.maximum(n_all, 1)) & (np.arange(len(n_all)) > 0)); weg_innen = int(len(raus))
        if weg_innen: lab[np.isin(lab, raus)] = 0
    I, J, r, sz = Iv[ok], Jv[ok], r[ok], s[k[ok]]
    A = vz * np.asarray(antwort, np.float32)[I, J]; g = np.ones(len(I), bool) if gueltig is None else np.asarray(gueltig, bool)[I, J]
    fr = np.zeros(len(I), bool) if frei is None else np.asarray(frei, bool)[I, J]
    if (g & ~fr).sum() * c * c < 0.3: return (*leer, dict(grund="kein Wandbild um den Bogen"))
    w_ = g & ~fr; rb = np.round(r / c).astype(int)
    def profil(sel, achse):
        idx = rb[sel] if achse == "r" else np.round(sz[sel] / c).astype(int); val = A[sel]
        if not len(idx): return np.zeros(0), 0
        lo = int(idx.min()); n = int(idx.max()) - lo + 1; p = np.zeros(n); cnt = np.bincount(idx - lo, minlength=n)
        order = np.argsort(idx); grenzen = np.r_[0, np.cumsum(cnt)]; vs = val[order]
        for b_ in range(n):
            if cnt[b_] >= 3: p[b_] = float(np.median(vs[grenzen[b_]:grenzen[b_ + 1]]))
        return ndi.gaussian_filter1d(p, 1.0), lo
    # RING = wo radiale Fugen stehen (Probe Schwabentor 21.11.: die Bogenlinie aus oeffnungen_auto ist die LICHTE Innenkante, davor liegen 0,4-0,5 m dunkles
    # Gewaende ohne Fugen, erst dann die Keilsteine; ein r-Profil 'erste Fuge = Ruecken' traf die Gewaendekante). Je r-Scheibe (scheibe m, Schritt scheibe/2):
    # Staerke = Summe der Spitzen-Prominenz im s-Profil je m Bogenlaenge. Ring = zusammenhaengender Bereich um das Maximum mit >= 50 % davon.
    dr_ = band[0] / 2; r0s = np.arange(0.0, r_max - dr_ + 1e-9, dr_ / 2); nS = int(np.ceil(s[-1] / c)) + 1; PS = []
    for r0 in r0s:                                                         # s-Profil je r-Scheibe auf gemeinsamem s-Raster
        p_, l_ = profil(w_ & (r >= r0) & (r < r0 + dr_), "s"); q_ = np.full(nS, np.nan)
        if len(p_): q_[max(l_, 0):min(l_ + len(p_), nS)] = p_[max(-l_, 0):max(-l_, 0) + min(l_ + len(p_), nS) - max(l_, 0)]
        PS.append(q_)
    st = []
    for i_ in range(len(r0s)):                                             # KOHAERENZ: Korrelation mit der Scheibe dr_ weiter aussen (radiale Fuge = gleiche s-Lage)
        j_ = i_ + 2
        if j_ >= len(r0s): st.append(0.0); continue
        a_, b_ = PS[i_], PS[j_]; m_ = np.isfinite(a_) & np.isfinite(b_) & (a_ != 0) & (b_ != 0)
        if m_.sum() < max(20, int(0.5 / c)): st.append(0.0); continue
        # Hochpass (Fugenabstand < 2 x 0,25 m): langsamer Verlauf entlang des Bogens (Naehe zur Oeffnungskante, Licht) korreliert sonst auch auf glattem Putz (synth. 0,5-0,8)
        ha = a_[m_] - ndi.gaussian_filter1d(a_[m_], 0.25 / c); hb = b_[m_] - ndi.gaussian_filter1d(b_[m_], 0.25 / c)
        st.append(float(np.corrcoef(ha, hb)[0, 1]) if min(ha.std(), hb.std()) >= amp_min else 0.0)
    st = np.nan_to_num(np.asarray(st))
    if not len(st) or st.max() < kohaerenz_min: return (*leer, dict(grund=f"keine radialen Fugen um den Bogen (Kohaerenz {st.max() if len(st) else 0:.2f} < {kohaerenz_min})", kohaerenz=[round(float(x), 2) for x in st]))
    im = int(np.argmax(st)); a_i, b_i = im, im
    while a_i > 0 and st[a_i - 1] >= max(0.5 * st[im], kohaerenz_min): a_i -= 1
    while b_i < len(st) - 1 and st[b_i + 1] >= max(0.5 * st[im], kohaerenz_min): b_i += 1
    r_in = float(r0s[a_i]); R = float(r0s[b_i] + dr_); dR = R - r_in
    if not (band[0] <= dR <= band[1]): return (*leer, dict(grund=f"Ring {r_in:.2f}..{R:.2f} m unplausibel (Steinhoehe {dR:.2f} ausserhalb {band})", kohaerenz=[round(float(x), 2) for x in st]))
    sel = w_ & (r >= r_in + 0.15 * dR) & (r <= r_in + 0.85 * dR); ps, slo = profil(sel, "s")
    if len(ps) < 5 or ps.std() <= 1e-6: return (*leer, dict(grund="kein s-Profil", r_in=round(r_in, 3), ruecken=round(R, 3)))
    fk, _ = find_peaks(ps, distance=max(1, int(stoss_min / c)), prominence=schwelle * 0.6 * float(ps.std())); fugen = (fk + slo) * c
    # RADIAL-PROBE: eine Keilsteinfuge steht in der inneren UND der aeusseren Ringhaelfte an derselben Stelle s (eine senkrechte Stossfuge eines Rechtecksteins wandert in s)
    halb = []
    for h0, h1 in ((0.1, 0.5), (0.5, 0.9)):
        p_, l_ = profil(w_ & (r >= r_in + h0 * dR) & (r <= r_in + h1 * dR), "s"); pk_, _ = find_peaks(p_, prominence=0.3 * schwelle * float(p_.std()) if len(p_) and p_.std() > 0 else 1.0); halb.append((pk_ + l_) * c)
    radial = np.array([all(len(h) and np.abs(h - f_).min() <= radial_tol for h in halb) for f_ in fugen], bool); n_schraeg = int((~radial).sum()); fugen = fugen[radial]
    if len(fugen) < min_fugen: return (*leer, dict(grund=f"nur {len(fugen)} radiale Fugen (< {min_fugen}; {n_schraeg} nicht radial)", r_in=round(r_in, 3), ruecken=round(R, 3)))
    grenzen = np.r_[0.0, fugen, s[-1]]; seg = np.searchsorted(grenzen, sz, side="right") - 1; seg = np.clip(seg, 0, len(grenzen) - 2)
    Rk = np.full(len(grenzen) - 1, R)
    for q in range(len(grenzen) - 1):                                     # je Stein eigener Ruecken
        sq = w_ & (seg == q) & (sz > grenzen[q] + c) & (sz < grenzen[q + 1] - c)
        if sq.sum() < 20: continue
        p_, l_ = profil(sq, "r")
        if len(p_) < 5 or p_.std() <= 1e-6: continue
        pk_, pp_ = find_peaks(p_, prominence=schwelle * 0.5 * float(p_.std())); r_ = (pk_ + l_) * c; mm = (r_ >= r_in + 0.6 * dR) & (r_ <= r_in + 1.5 * dR)
        if mm.any(): Rk[q] = float(r_[mm][np.argmax(pp_["prominences"][mm])])
    # Kaempfersteine: Abschnitte > 2,5 x Medianbreite (dort fand das s-Profil keine Fugen - am Kaempfer gehen die Keilsteine in die Lagen ueber) bleiben beim Quaderraster
    br_ = np.diff(grenzen); gross = br_ > 2.5 * float(np.median(br_)) if len(br_) >= 3 else np.zeros(len(br_), bool)
    rein = ~fr & (r <= Rk[seg]) & ~gross[seg]; base = int(lab.max()) + 1; alt = np.unique(lab[I[rein], J[rein]]); alt = alt[alt > 0]
    lab[I[rein], J[rein]] = base + seg[rein]
    for o_ in alt:                                                         # Reste der Rechtecksteine: zu klein -> an den naechsten Keilstein
        komp, nk = ndi.label(lab == o_)
        for kk in range(1, nk + 1):
            if (komp == kk).sum() * c * c < min_stein_m2: lab[komp == kk] = -1
    if (lab == -1).any():
        kz = lab >= base; _, (ai, aj) = ndi.distance_transform_edt(~kz, return_indices=True); m1 = lab == -1; lab[m1] = lab[ai[m1], aj[m1]]
    keil = np.arange(base, base + len(grenzen) - 1, dtype=np.int32); keil = keil[np.isin(keil, lab)]
    breite = np.diff(grenzen)
    return lab, keil, dict(keilsteine=int(len(keil)), fugen=int(len(fugen)), fugen_nicht_radial=n_schraeg, alte_steine_in_oeffnung=weg_innen, kaempferabschnitte_beim_raster=int(gross.sum()), r_in=round(r_in, 3), ruecken=round(R, 3), steinhoehe_m=round(dR, 3), kohaerenz=[round(float(x), 2) for x in st],
                           ruecken_je_stein=[round(x, 3) for x in Rk], bogenbreite_je_stein_m=[round(float(x), 3) for x in breite], form=bogen["form"])


def steinzone_band(stein, wz, px, z0, anteil=0.3, lauf_m=0.5, luecke_m=1.5, min_wand_m=0.3, putz=None, putz_stop=0.3):
    """Hoehenband (zu, zo) m der Steinzone von unten oder None. stein/wz = bool-Raster (Zeile 0 = oben): Stein bzw. zaehlende Wand (ohne Oeffnungen).
    Zeilen mit >= anteil Stein an der Wand; Zeilen mit < min_wand_m Wand neben der Oeffnung sind neutral (zaehlen als Stein, keine Luecke).
    Die Zone beginnt beim untersten Steinblock (>= lauf_m zusammenhaengend), Luecken < luecke_m werden ueberbrueckt - ausser Putzzeilen (putz = bool-Raster
    glatter Putz laut Wandbild, >= putz_stop der Wand): dort endet die Zone hart (Sued w06: ueber der Putzkante 8,7 m liest das Wandbild das Wandgemaelde
    stellenweise als 'rau' (0,4) - ohne Putzstopp lief die Zone bis 12 m ins Gemaelde).
    24.11.2026: aus quader_auf_relief(zone_unten) herausgeloest - dieselbe Regel entscheidet in fassaden_kette.steinzone_wandbild das Quader-Tor JE ZONE
    (Schwabentor Sued: unten Buckelquader, oben Putz mit Wandgemaelde -> ganze Wand galt als 'kein Quaderwerk')."""
    stein = np.asarray(stein, bool); wz = np.asarray(wz, bool); H = stein.shape[0]
    nw_ = wz.sum(1); fr_ = np.where(nw_ * px >= min_wand_m, (stein & wz).sum(1) / np.maximum(nw_, 1), 1.0); k_ = H; luecke = 0
    lauf_ = max(2, int(round(lauf_m / px)))
    while k_ > 0 and not (k_ - lauf_ >= 0 and (fr_[k_ - lauf_:k_] >= anteil).all()): k_ -= 1
    if k_ == 0: return None                                               # kein Steinblock
    zu_ = z0 + (H - k_) * px                                              # Unterkante des untersten Steinblocks
    pz_ = np.zeros(H, bool) if putz is None else (np.where(nw_ * px >= min_wand_m, (np.asarray(putz, bool) & wz).sum(1) / np.maximum(nw_, 1), 0.0) >= putz_stop)
    while k_ > 0 and not pz_[k_ - 1] and (fr_[k_ - 1] >= anteil or luecke * px < luecke_m): luecke = 0 if fr_[k_ - 1] >= anteil else luecke + 1; k_ -= 1
    k_ += luecke; return (round(float(zu_), 2), round(float(z0 + (H - k_) * px), 2))


def _fassade(Z, ffn, parallel=0.95, abstand=1.0):
    try: FF = json.load(open(os.path.join(ffn, "fassaden.json")))["fassaden"]
    except Exception: return None
    a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]; nw = np.asarray(Z["n"], float)[:2]; H, W = Z["rel"].shape; px = float(Z["px"]); u0 = float(Z["u0"])
    xy = a[None, :] + (u0 + (np.arange(W) + 0.5) * px)[:, None] * t[None, :]; best = None
    for F in FF:
        o = np.asarray(F["o"], float); n = np.asarray(F["n"], float)
        if n @ nw < parallel or not F.get("raster"): continue
        ab = float(np.median(np.abs((xy - o) @ n)))
        if ab <= abstand and (best is None or ab < best[0]): best = (ab, F)
    return None if best is None else best[1]


def _maske_umrechnen(Zq, key, Zz):
    """bool-Maske key aus Relief Zq (gleiche Wandgerade) in das Raster von Zz (ueber u, z). None ohne Maske."""
    if Zq is None or key not in Zq: return None
    M = np.asarray(Zq[key], bool); Hq, Wq = M.shape; pq = float(Zq["px"]); uq, zq = float(Zq["u0"]), float(Zq["z0"])
    H, W = np.asarray(Zz["rel"]).shape; px = float(Zz["px"]); u0, z0 = float(Zz["u0"]), float(Zz["z0"])
    uu = u0 + (np.arange(W) + 0.5) * px; zz = z0 + (H - 1 - np.arange(H) + 0.5) * px
    j = np.floor((uu - uq) / pq).astype(int); i = (Hq - 1 - np.floor((zz - zq) / pq)).astype(int); okj = (j >= 0) & (j < Wq); oki = (i >= 0) & (i < Hq)
    out = np.zeros((H, W), bool); out[np.ix_(oki, okj)] = M[np.ix_(i[oki], j[okj])]; return out


def quader_auf_relief(Z, ffn, min_fotos=2, massstab=None, min_mm=None, rand_ecke=(False, False), vorn_quelle=None, frei=(), nur_in=None, zone_unten=False, boegen=None,
                      kamera_ordner=None, netz=None, rauh=False, v3weg=False, fuge_art="rille"):
    """Relief Z (dict/npz der Fassaden-Kette: rel, a, t, n, u0, z0, px; optional putz, oeffnung, vordergrund, wand) + Wandbild-Ordner (fassade_fein) ->
    (rel_neu, info) oder (None, info) ohne Fassade/Einzelbilder/Raster. Steinflaeche = Wandbild-Quaderflaeche (putz_wandbild.glatt_karte 'quader', Mehrfoto)
    ohne Oeffnungen; gemessene Tiefe = Relief ohne Putzmaske/Vordergrund/Loecher.
    boegen = {fassaden-id: [dict(form, u, breite, kaempfer, scheitel), ...]} (audit/oeffnungen_auto.json): um jeden Bogen Keilsteine mit radialen Fugen (keilsteine).
    netz = Netz-Hoehenbild derselben Wand (Pfad/dict, relief/<wand>.npz) -> Steinflaechen-Relief aus dem Netz (RCPARK_STEIN_NETZ, quader_datei setzt es)."""
    from PIL import Image
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import putz_wandbild as PW
    F = _fassade(Z, ffn)
    if F is None: return None, dict(grund="keine passende Fassade im Wandbild")
    R = F["raster"]; c = float(R["zelle"]); fs = sorted(glob.glob(os.path.join(ffn, f"ortho_{F['id']}_einzeln", "*.png")))
    if len(fs) < min_fotos: return None, dict(grund=f"nur {len(fs)} Einzelbilder")
    rel = np.asarray(Z["rel"], np.float64); H, W = rel.shape; px = float(Z["px"]); u0, z0 = float(Z["u0"]), float(Z["z0"]); a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float)
    uu = u0 + (np.arange(W) + 0.5) * px; zz = z0 + (H - 1 - np.arange(H) + 0.5) * px; uf = (a[None, :] + uu[:, None] * t[None, :] - o) @ d
    j = np.floor((uf - float(R["u0"])) / c).astype(int); i = np.floor((float(R["z1"]) - zz) / c).astype(int)
    j0, j1 = max(int(j.min()) - 5, 0), int(j.max()) + 6; i0, i1 = max(int(i.min()) - 5, 0), int(i.max()) + 6
    bilder = []; namen = []
    for f in fs:
        try: im = Image.open(f).convert("L"); j1_ = min(j1, im.size[0]); i1_ = min(i1, im.size[1]); bilder.append(np.asarray(im.crop((j0, i0, j1_, i1_)), np.float32)); namen.append(os.path.basename(f)[:-4])
        except Exception: continue
    if not bilder: return None, dict(grund="Einzelbilder nicht lesbar")
    hh = min(b.shape[0] for b in bilder); ww = min(b.shape[1] for b in bilder); bilder = [b[:hh, :ww] for b in bilder]
    so_an = os.environ.get("STEIN_OBERFLAECHE_ALT") != "1"              # 16.12.2026 P-S: Steinoberflaeche aus Fotos (Woelbung, Randlinie); =1 alter Stand
    halb = None
    if so_an and len(bilder) >= 6:                                       # Fotohaelften nach Blickseite (Split-Half-Tor der Randlinie), Mittelpunkt des Ausschnitts
        import stein_oberflaeche as SO
        Xm = np.r_[o + (float(R["u0"]) + (j0 + 0.5 * bilder[0].shape[1]) * c) * d, float(R["z1"]) - (i0 + 0.5 * bilder[0].shape[0]) * c]
        halb = SO.fotohaelften(namen, ffn, F, Xm, kamera_ordner)
    if halb is not None: ant, nf, ant_h = fugen_antwort(bilder, c, min_fotos=min_fotos, gruppen=halb)
    else: ant, nf = fugen_antwort(bilder, c, min_fotos=min_fotos); ant_h = [None, None]
    if ant is None: return None, dict(grund="keine Fotodaten")
    K = PW.glatt_karte(ffn, F["id"])
    if K is None: return None, dict(grund="keine Quaderkarte (glatt_karte)")
    kq = K["quader"]; kc = float(K["zelle"]); ii_, jj_ = np.mgrid[i0:i0 + hh, j0:j0 + ww]; qi = np.clip((ii_ * c / kc).astype(int), 0, kq.shape[0] - 1); qj = np.clip((jj_ * c / kc).astype(int), 0, kq.shape[1] - 1)
    stein = kq[qi, qj] & (nf >= min_fotos)
    ri = np.clip(i - i0, 0, hh - 1); rj = np.clip(j - j0, 0, ww - 1); innen = ((i - i0) >= 0) & ((i - i0) < hh); innen_j = ((j - j0) >= 0) & ((j - j0) < ww)
    oe_f = None                                                           # 22.11.2026: ohne 'oeffnung' im Relief (w01_mono/w01_foto_vorbau) warf Zeile 354 UnboundLocalError - Quaderraster fiel in Lauf 1122a still weg
    if "oeffnung" in Z:                                                   # Oeffnungen (Tor, Fenster) sind kein Stein: Reliefmaske ins Wandbildraster
        oe = np.zeros((hh, ww), bool); oe[np.ix_(ri[innen], rj[innen_j])] = np.asarray(Z["oeffnung"], bool)[np.ix_(innen, innen_j)]
        oe_f = ndi.binary_dilation(oe, np.ones((int(0.1 / c) | 1,) * 2)) if "oeffnung" in Z else None
    if oe_f is not None: stein &= ~oe_f
    if stein.sum() * c * c < 0.3: return None, dict(grund="Wandbild zeigt hier kein Quaderwerk")
    lab_f, fuge, si = raster_segmentieren(ant, stein, c)
    # 21.11.2026 spaet (Schwabentor Stadtseite, Quader-Fehlerliste Punkt 4): um Boegen laufen die Fugen RADIAL - Keilsteine statt Rechtecke (nur im Bogenring)
    keil = np.zeros(0, np.int32); ki = []
    for bg in (boegen or {}).get(F["id"], []):
        if bg.get("form", "gerade") == "gerade": continue
        uu_f = float(R["u0"]) + (j0 + np.arange(ww) + 0.5) * c; zz_f = float(R["z1"]) - (i0 + np.arange(hh) + 0.5) * c
        lab_f, k_, i_ = keilsteine(ant, lab_f, c, uu_f, zz_f, bg, vz=1.0 if si["polaritaet"] == "hell" else -1.0, frei=oe_f, gueltig=nf >= min_fotos)
        keil = np.r_[keil, k_]; ki.append(dict(i_, bogen=[bg.get("form"), round(float(bg["u"]), 2), round(float(bg["scheitel"]), 2)]))
    si["keilsteine"] = ki
    if si["steine"] == 0 and not len(keil): return None, dict(grund="kein Lagenraster im Wandbild", **si)
    h_stein_f = {}; so_info = dict(an=False, grund="STEIN_OBERFLAECHE_ALT=1")
    if so_an:
        import stein_oberflaeche as SO
        lab_f, h_stein_f, so_info = SO.wand_messen(bilder, namen, lab_f, (ant, ant_h[0], ant_h[1]), stein, c, F, R, i0, j0, ffn,
                                                   vz=1.0 if si["polaritaet"] == "hell" else -1.0, kamera_ordner=kamera_ordner)
    lab = np.zeros((H, W), np.int32); lab[np.ix_(innen, innen_j)] = lab_f[np.ix_(ri[innen], rj[innen_j])]
    if "wand" in Z: lab[~np.asarray(Z["wand"], bool)] = 0
    # VOR DER WAND (Probe w02 21.11.: Vordach-Dachziegel und Wandgemaelde unter dem Vordach bekamen 'Steine'): Steine, die zu >= 20 % in der um 0,3 m
    # erweiterten Maske 'vorn' (Netz steht 0,6-2,6 m vor der Wand: Vordach, Erker, Balkon; fassaden_kette.netz_vorn) oder in einem Freikreis (Uhr) liegen, entfallen.
    weg_vorn = 0; uu2, zz2 = np.meshgrid(uu, zz)
    vm = _maske_umrechnen(vorn_quelle if vorn_quelle is not None else Z, "vorn", Z)
    sperr = ndi.binary_dilation(vm, np.ones((2 * int(0.3 / px) + 1,) * 2)) if vm is not None and vm.any() else np.zeros((H, W), bool)
    for fu, fz, fr in frei: sperr |= (uu2 - fu) ** 2 + (zz2 - fz) ** 2 <= fr ** 2
    if sperr.any() and lab.max():
        ids = np.arange(1, int(lab.max()) + 1); ant_s = np.nan_to_num(np.asarray(ndi.mean(sperr.astype(np.float64), lab, ids)))
        raus = ids[ant_s >= 0.2]; weg_vorn = int(len(raus))
        if weg_vorn: lab[np.isin(lab, raus)] = 0
    weg_zone = 0; info_zone = None
    if nur_in is not None or zone_unten:                                 # Steine nur, wo der Aufrufer Stein belegt (z. B. Fotorelief von steine_aus_foto) bzw. nur in der Steinzone von unten
        ids = np.arange(1, int(lab.max()) + 1) if lab.max() else np.zeros(0, int); bleib = np.ones(len(ids), bool)
        if nur_in is not None and len(ids): bleib &= np.nan_to_num(np.asarray(ndi.mean(np.asarray(nur_in, bool).astype(np.float64), lab, ids))) >= 0.5
        if zone_unten and len(ids):
            # Steinzone = zusammenhaengender Block von unten mit >= 30 % Steinzeilen (Luecken < 1,5 m ueberbrueckt) - wie die Steinzone der Feinrechnung (fassaden_kette).
            # Grund: auf einer Wand OHNE Quader-Tor (w02: oben Putz/Uhr, Mitte Vordach + Wandgemaelde) liest das Wandbild Dachziegel und Gemaelde als 'rau'.
            # Anteil an der Wand OHNE Oeffnungen (Torbogen: nur die Pfeiler zaehlen); Zeilen mit < 0,3 m Wand neben der Oeffnung sind neutral (keine Luecke).
            wz_ = np.ones((H, W), bool)
            if "oeffnung" in Z and np.asarray(Z["oeffnung"]).shape == (H, W): wz_ &= ~np.asarray(Z["oeffnung"], bool)
            if "wand" in Z and np.asarray(Z["wand"]).shape == (H, W): wz_ &= np.asarray(Z["wand"], bool)
            # Die Zone beginnt beim UNTERSTEN Steinblock (w02: unter 6,5 m nur Torbogen/Leibung, Netz-Gewoelbe statt Oeffnungsmaske) - darunter liegende Zeilen ohne Stein zaehlen nicht als Luecke.
            # zone_unten = (zu, zo): Zone vom Aufrufer (fassaden_kette 'steinzone' aus dem Wandbild + Quader-Tor je Zone, 24.11.2026) - die Zaehlung der segmentierten
            # Steine riss an der Torbogenleibung ab (Sued w06: Zone 0..2,2 m, Steine 6-8 m ueber dem Bogen verworfen)
            info_zone = (float(zone_unten[0]), float(zone_unten[1])) if isinstance(zone_unten, (tuple, list)) else steinzone_band(lab > 0, wz_, px, z0)
            cz = np.asarray(ndi.mean(np.broadcast_to(zz[:, None], (H, W)).astype(np.float64), lab, ids))
            bleib &= ((cz <= info_zone[1]) & (cz >= info_zone[0])) if info_zone else False
        if len(keil) and len(ids): bleib |= np.isin(ids, keil) & (np.nan_to_num(np.asarray(ndi.mean(np.asarray(nur_in, bool).astype(np.float64), lab, ids))) >= 0.5 if nur_in is not None else True)   # Keilsteine: eigenes Tor (Bogenruecken + radiale Fugen), nicht die Steinzone
        raus = ids[~bleib]; weg_zone = int(len(raus))
        if weg_zone: lab[np.isin(lab, raus)] = 0
        if nur_in is not None: lab[~np.asarray(nur_in, bool)] = 0                 # Stein ueber den Rand der belegten Flaeche hinaus: dort abschneiden
    g = np.isfinite(rel) & (rel != 0.0)
    for k_ in ("putz", "vordergrund", "oeffnung"):
        if k_ in Z and np.asarray(Z[k_]).shape == rel.shape: g &= ~np.asarray(Z[k_], bool)
    uq_, inv_ = np.unique(lab, return_inverse=True); lab = inv_.reshape(lab.shape).astype(np.int32)      # Nummern lueckenlos, 0 bleibt 0; NICHT neu verbinden (Fugenlinie kann beim Abtasten fehlen)
    gen_info = None; zone_info = None
    kis = None
    if so_info.get("familie", {}).get("bossen"):                          # Bossen aus Fotos: je Stein gemessene Woelbung (Nummern umgerechnet), sonst Familienwert
        import stein_oberflaeche as SO
        h_neu = {int(k): h_stein_f[int(v)] for k, v in enumerate(uq_) if k > 0 and int(v) in h_stein_f}
        kis = SO.kissen_glatt(lab, px, h_neu, float(so_info["familie"]["woelbung_m"]))
    hn = ok_n = ok_roh_ = None; netz_grund = None
    if netz is not None:                                                  # 16.12.2026 RCPARK_STEIN_NETZ (Spec-Ausnahme OpenMVS-Netz): Steinflaechen-Relief aus dem Netz
        N_ = dict(np.load(netz)) if isinstance(netz, str) else netz; hn, ok_n = netz_ins_raster(Z, N_)
        if hn is None: netz_grund = "Netz-Hoehenbild liegt in einer anderen Wandebene - kein Netz-Relief"
        else:
            ok_roh_ = ok_n.copy()
            for k_ in ("vordergrund", "oeffnung"):
                if k_ in Z and np.asarray(Z[k_]).shape == rel.shape: ok_roh_ &= ~np.asarray(Z[k_], bool)
            for k_ in ("vordergrund", "oeffnung") + (("putz",) if v3weg else ()):   # Schild/Kabel vor der Wand und Oeffnungen sind kein Steinrelief; V3-Weg: Putz bleibt glatt
                if k_ in Z and np.asarray(Z[k_]).shape == rel.shape: ok_n &= ~np.asarray(Z[k_], bool)
    if v3weg:                                                             # 18.12.2026 V3-Weg: Steinzone = Quaderkarte UND Materialbeleg (Farbe, Scan-Rauheit); nur dort Steine/generierte Quader
        hr_, okr_ = hn, (ok_roh_ if hn is not None else None)            # Rauheit nur aus GEMESSENEM Netz: <wand>_voll traegt generierte Quader (ANNAHME) in den Netzloechern -
        if isinstance(netz, str) and netz.endswith("_voll.npz") and os.path.exists(netz[:-9] + ".npz"):   # Sued w06 18.12.: Putzbezug 0,55 -> 1,14 cm, Steinzone 25 -> 6,6 m2
            hr_, okr2_ = netz_ins_raster(Z, dict(np.load(netz[:-9] + ".npz")))
            if hr_ is not None:
                okr_ = okr2_
                for k_ in ("vordergrund", "oeffnung"):
                    if k_ in Z and np.asarray(Z[k_]).shape == rel.shape: okr_ &= ~np.asarray(Z[k_], bool)
        zb_, zone_info = steinzone_beleg(Z, ffn, F["id"], hr_, okr_)
        if zb_ is not None:
            ids_ = np.unique(lab[lab > 0])
            if len(ids_):
                an_ = np.asarray(ndi.mean(zb_.astype(np.float64), lab, ids_)); raus_ = ids_[an_ < 0.5]
                zone_info.update(steine_weg=int(len(raus_)), steine_weg_m2=round(float(np.isin(lab, raus_).sum()) * px * px, 2))
                if len(raus_): lab[np.isin(lab, raus_)] = 0                # Stein ueberwiegend ausserhalb der belegten Steinzone (Malerei/Schrift auf Putz): glatt
            r_ = max(1, int(round(STEIN_V3_GRENZ_ABSTAND / px)))
            frei_ = ndi.binary_erosion(zb_, np.ones((2 * r_ + 1,) * 2)) & (lab == 0) & ~sperr & ~ndi.binary_dilation(lab > 0, np.ones((3, 3)))
            for k_ in ("oeffnung", "vordergrund"):
                if k_ in Z and np.asarray(Z[k_]).shape == lab.shape: frei_ &= ~np.asarray(Z[k_], bool)
            lab, gen_info = quader_generieren(lab, frei_, px, z0)          # neue Nummern > alte (uq_ bleibt fuer die Foto-Kissen gueltig)
    rm = None
    if rauh:                                                              # nur gemessene Feinrechnung (nicht 'generiert'); ohne Feinrechnung keine Rauheit (gemeldet)
        rm = np.asarray(Z["fein"], bool) if "fein" in Z and np.asarray(Z["fein"]).shape == rel.shape else np.zeros(rel.shape, bool)
        if "generiert" in Z and np.asarray(Z["generiert"]).shape == rel.shape: rm = rm & ~np.asarray(Z["generiert"], bool)
    pf_ = None                                                            # 18.12.2026 Putzflaeche der Datei (Maske 'putz', >= 2 % der Zellen) = Bezug der V3-Steinzone; w07: Stein-P50 3,4 cm
    if v3weg and "putz" in Z and np.asarray(Z["putz"]).shape == rel.shape:   # unter Putz 5,1 cm -> Steine im Koerper (Fuge 0,1 cm), Putz z 9-10 stand vor dem Putz darueber
        pm_ = np.asarray(Z["putz"], bool) & np.isfinite(rel) & (lab == 0)
        if pm_.sum() >= 0.02 * np.isfinite(rel).sum(): pf_ = float(np.median(rel[pm_]))
    h, qi_ = quader_relief(rel, lab, px, gueltig=g, massstab=massstab, min_mm=min_mm, kissen=kis, netz=hn, netz_ok=ok_n, rauh=rm, v3weg=bool(v3weg and hn is not None), fuge_modus_aktiv=fuge_art, putz_flaeche=pf_)   # nicht "fuge": Name der Fugenmaske aus raster_segmentieren (14:20 ValueError)
    if netz_grund: qi_["stein_netz"] = dict(gebaut=False, grund=netz_grund)
    if v3weg and isinstance(qi_.get("stein_netz"), dict):                 # 18.12.2026 RCPARK_STEIN_V3WEG: Quelle benennen (Feinrelief der Datei selbst oder Netz der Wand)
        qi_["stein_netz"]["quelle"] = f"V3-Weg (RCPARK_STEIN_V3WEG): Steinflaechen-Relief aus {os.path.basename(netz) if isinstance(netz, str) else 'Hoehenbild'} je Stein, Klemme {list(STEIN_V3_KLEMME)} m, Umriss/Rillen aus Fotos"
    info = dict(fassade=F["id"], fotos=len(bilder), stein_m2=round(float(stein.sum()) * c * c, 1), weg_vorn_frei=weg_vorn, weg_zone=weg_zone, steinzone_z=info_zone, **si, **{("relief_" + k): v for k, v in qi_.items()})
    info["steinoberflaeche"] = so_info
    if gen_info is not None: info["quader_generiert"] = gen_info
    if zone_info is not None: info["steinzone_beleg"] = zone_info
    info["eckquader"] = eckquader_bloecke(lab, px, z0, *rand_ecke) if any(rand_ecke) else {}
    return h, dict(info, lab=lab)


def _wert(v):
    """Parameter fuer den Frische-Schluessel: Felder als sha1 (Form, Typ, Bytes), dict/list rekursiv, Rest als repr."""
    import hashlib
    if isinstance(v, np.ndarray): return "arr:" + hashlib.sha1(repr((v.shape, str(v.dtype))).encode() + np.ascontiguousarray(v).tobytes()).hexdigest()
    if isinstance(v, dict): return {str(a): _wert(b) for a, b in sorted(v.items(), key=lambda x: str(x[0]))}
    if isinstance(v, (list, tuple)): return [_wert(x) for x in v]
    if isinstance(v, (np.floating, np.integer, np.bool_)): return v.item()
    return v if isinstance(v, (str, int, float, bool, type(None))) else repr(v)


def _frische(f_in, ffn, kw):
    """Frische-Schluessel (tools/stufen_cache.frische_schluessel): INHALT von f_in + fassaden.json, Einzelbilder des Wandbilds (Name, Groesse, mtime_ns -
    434 MB Bilder je Wand zu hashen kostet mehr als der Schritt; Daten-mtime haengt nicht am Checkout), Code quader_raster.py samt tools-Importen
    (code_stand: Inhalt, nicht Zeit), Parameter kw + SCALE/MINMM."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import stufen_cache as SC
    bilder = []
    for p in sorted(glob.glob(os.path.join(ffn, "ortho_*_einzeln", "*.png"))):
        try: st = os.stat(p); bilder.append([os.path.relpath(p, ffn), st.st_size, st.st_mtime_ns])
        except OSError: pass
    import stein_oberflaeche as SO                                        # 16.12.2026: Woelbung aus Fotos braucht die Kameras (K-Dateien) -> Eingabe
    kd = sorted({os.path.join(d_, f"K-{os.path.basename(p)[:-4]}.json") for d_ in SO._kamera_ordner_auto(ffn) + list(kw.get("kamera_ordner") or [])
                 for p in glob.glob(os.path.join(ffn, "ortho_*_einzeln", "*.png"))})
    kd = [k_ for k_ in kd if os.path.exists(k_)]
    return SC.frische_schluessel(ein=[f_in, os.path.join(ffn, "fassaden.json")] + kd + ([kw["netz"]] if isinstance(kw.get("netz"), str) else []), code=[os.path.abspath(__file__), os.path.join(os.path.dirname(os.path.abspath(__file__)), "stein_oberflaeche.py")],
                                 werte=dict(kw=_wert(kw), bilder=bilder, scale=SCALE, minmm=MINMM, fuge=fuge_modus(f_in)))


def _marke_weg(f_out):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import stufen_cache as SC
    SC.marke_weg(f_out)


def quader_datei(f_in, ffn, f_out=None, **kw):
    """quader_auf_relief fuer eine Reliefdatei; schreibt <f_in>_q.npz (+ .jpg: links vorher, rechts nachher, schattiert). Liefert (pfad, info) - pfad = f_in ohne Ergebnis."""
    f_out = f_out or f_in[:-4] + "_q.npz"
    # 10.12.2026 (Planschritt M1, Befund 'gleicher Code, anderes STL je Startort'): frueher Frische per mtime (f_out >= mtime von f_in, DIESER Datei, fassaden.json).
    # mtime der Code-Datei = Checkout-Zeitpunkt: im alten Haupt-Checkout (quader_raster.py 04.12.) galten die mit copy2 aus dem Stand kopierten *_q.npz (07.12.)
    # als frisch und wurden still uebernommen, in einem frischen Worktree (10.12.) neu gerechnet -> w01/w02/w07 124/84/109 vs 127/77/110 Steine, STL 805c vs c69d.
    # Jetzt Inhalt: Eingaben + Code (samt tools-Importen) + Parameter kw (Boegen, Uhren-Freiflaechen, Zone, Vorn-Quelle) - Ergebnis ohne Marke wird neu gerechnet.
    if stein_netz_an(f_in) and "netz" not in kw:                         # 16.12.2026 RCPARK_STEIN_NETZ: Netz-Hoehenbild derselben Wand (Pfad -> Frische-Schluessel ueber kw + Inhalt)
        nd_ = netz_datei(f_in)
        if os.path.exists(nd_) and os.path.abspath(nd_) != os.path.abspath(f_in): kw = dict(kw, netz=nd_)
        else: print(f"    quader_raster {os.path.basename(f_in)}: RCPARK_STEIN_NETZ an, aber kein Netz-Hoehenbild {os.path.basename(nd_)} - Steine ohne Netz-Relief", flush=True)
    if stein_v3weg_an(f_in) and "netz" not in kw:                       # 18.12.2026 RCPARK_STEIN_V3WEG (Standard an): Steinrelief nach V3 aus Feinrelief/Netz der Wand
        q_ = v3weg_quelle(f_in)
        if q_: kw = dict(kw, netz=q_, v3weg=True, fuge_art=fuge_modus(f_in))
        else: print(f"    quader_raster {os.path.basename(f_in)}: RCPARK_STEIN_V3WEG an, aber weder Feinrelief noch Netz-Hoehenbild - Stirnflaechen eben", flush=True)
    if stein_rauh_an(f_in) and "rauh" not in kw and not kw.get("v3weg"): kw = dict(kw, rauh=True)   # 16.12.2026 RCPARK_STEIN_RAUH (Frische-Schluessel ueber kw); V3-Weg enthaelt die Rauheit schon
    k = _frische(f_in, ffn, kw)
    if os.path.exists(f_out) and os.environ.get("QUADER_NEU") != "1":
        import stufen_cache as SC
        ok, grund = SC.ist_frisch(f_out, k)
        if ok:
            try: return f_out, dict(json.loads(str(np.load(f_out)["quader_raster"])), zwischenstand=True)      # Generator laeuft je Kette mehrfach: Ergebnis wiederverwenden
            except Exception: pass
        else: print(f"    quader_raster {os.path.basename(f_out)}: neu ({grund})", flush=True)
    Z = dict(np.load(f_in)); h, info = quader_auf_relief(Z, ffn, **kw)
    if h is None:
        if os.path.exists(f_out): os.remove(f_out)                        # altes Ergebnis gilt nicht mehr
        _marke_weg(f_out)
        return f_in, info
    lab = info.pop("lab"); Z["rel"] = h; Z["stein_id"] = lab; Z["quader_raster"] = json.dumps(info, ensure_ascii=False); np.savez_compressed(f_out, **Z)
    import stufen_cache as SC
    SC.merken(f_out, k, info=dict(werkzeug="quader_raster.quader_datei"))
    try:
        from PIL import Image
        def sch(r): px = float(Z["px"]); lx = np.gradient(r, px, axis=1); lz = np.gradient(r, px, axis=0); return (np.clip(0.7 - 0.5 * lx + 0.7 * lz, 0, 1) * 255).astype(np.uint8)
        alt = np.asarray(np.load(f_in)["rel"], np.float64); Image.fromarray(np.hstack([sch(alt), np.full((alt.shape[0], 4), 255, np.uint8), sch(h)])).save(f_out[:-4] + ".jpg", quality=88)
    except Exception: pass
    return f_out, info


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("relief"); ap.add_argument("fein"); ap.add_argument("--aus"); ap.add_argument("--vorn", help="Relief mit Maske 'vorn' (sonst die eigene)")
    ap.add_argument("--zone_unten", action="store_true", help="nur Steinzone von unten (Wand ohne Quader-Tor)"); ap.add_argument("--nur_stein", action="store_true", help="nur wo das Relief Stein ist (> Putzniveau + 1 cm; Fotorelief)")
    a = ap.parse_args(); Z = np.load(a.relief); kw = dict(zone_unten=a.zone_unten, vorn_quelle=dict(np.load(a.vorn)) if a.vorn else None)
    if a.nur_stein: kw["nur_in"] = np.asarray(Z["rel"]) > float(Z["putz_niveau_m"] if "putz_niveau_m" in Z.files else 0.0) + 0.01
    p, info = quader_datei(a.relief, a.fein, a.aus, **kw); info.pop("lab", None); print(p, json.dumps(info, ensure_ascii=False)[:1500]); return 0 if p != a.relief else 2


if __name__ == "__main__":
    sys.exit(main())
