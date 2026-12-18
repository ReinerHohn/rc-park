#!/usr/bin/env python3
"""steine_aus_foto.py <relief.npz> <aus.npz> <fassaden.json> <nr> <ortho_fein.png> --feld u0 u1 z0 z1 [--px 0.02] [--fuge 0.03] [--massstab k x y z]

Quader mit ECHTEN Fugen aus dem feinen Fassadenbild (Nutzer 16.11.2026: "die Steine sind nach oben noch nicht korrekt").
Weiter oben am Turm ist das Scan-Relief nur noch Brei (Fotos von unten, flacher Winkel) - im 1-cm-Fassadenbild (tools/fassade_fein.py) steht aber jede Fuge
scharf. KERNMETHODE: Form aus Fotokanten. Ablauf:
  1. Feld (Wandkoordinaten des Reliefs) im 1-cm-Raster aus dem Fassadenbild lesen (Lage ueber fassaden.json: o, d, raster).
  2. FUGEN = schmale Linien, die von ihrer Umgebung abweichen: Helligkeit minus oertlicher Median (15 cm). Polaritaet (helle Moertelfuge / dunkle
     Schattenfuge) wird NICHT vorgegeben: beide Masken, es gewinnt die mit mehr langen duennen Linien. Keine Farbregel (gruenes/gelbes Haus geht genauso).
  2b. QUADER-TOR (--tor, 17.11.2026): nur wenn das Bild wirklich ein Fugenraster zeigt (durchlaufende Lagerfugen in regelmaessigem Abstand), sonst rc 5 und keine Datei.
  3. Steine = Flaechen zwischen den Fugen, nur wo das Relief Stein ist (Maske 'putz' von relief_putz.py = Putz; Kontur damit aus der Fotofarbe wie bisher).
  4. Hoehe (seit 21.11.2026): je Stein EBENE Stirnflaeche = Median des Scan-Reliefs im Stein, Fugen als druckbare Rillen (quader_raster.quader_relief, >= 0,8 mm H0).
     Alt (STEINE_ALT=1 oder --bosse > 0): 30-cm-geglaettetes Scan-Relief, Fuge --fuge tiefer, Kante ueber 3 cm gefast, Bosse erfunden.
     Putz = Putzniveau. Stellen ohne Fotodaten (verdeckt) = Scan-Relief.
aus.npz hat das Format der Relief-Einsaetze (px 2 cm, Maske 'fein' = alles) und wird wie ein Feineinsatz vor das grobe Relief gesetzt
(Generator: relief_koerper(aus, rand_auslauf=False), grobes Relief dort tief_felder). aus.jpg ANSEHEN. Fugentiefe und Bosse sind ANNAHME, die Fugenlage ist echt.
Weitere Optionen: --ohne u0 u1 z0 z1 (mehrfach), --tor 0.12, --schwelle 2.4, --foto/--objekt/--stl/--streng/--gegenfoto (Feld direkt aus Fotos),
--paar 0.3 (21.11.2026 Paar-Probe: Haupt- und Gegenfoto, die fast nirgends uebereinstimmen, haben eine falsche Kamera - naechstes Foto statt die Wand als "Verdecker" zu loeschen).
Ausgaben: <aus.npz> + <aus>.jpg (Fassadenbild | Steinbild). Umgebung: cv2 -> /media/oem/scan/venv-seg/bin/python -I tools/steine_aus_foto.py ... (oder `tools/py seg ...`; ohne 'seg' waehlt tools/py ~/.venvs/rcpark, dort fehlt cv2).
MEHRFOTO-EINIGKEIT (12.12.2026, BL4 Buckelquader Schwabentor w06/w02; --einig_max 6, 0 = aus): je Standort das schaerfste Foto (schaerfe), auf der Wandebene fein
ausgerichtet (wand_feinausrichtung), Oeffnung des Reliefs und oertlich widerspruechliche Struktur (Blick durch die Durchfahrt, Verdecker) ausgespart; Kanten (Top-Hat,
beide Polaritaeten) gelten, wenn >= 3 Fotos sie an derselben Stelle (+-2 cm) zeigen; Steine = Becken zwischen einigen Fugen mit gestuetztem Rand (steine_aus_kanten).
Stein, wenn kappa (Einigkeit gegen Zufallsnull) und Deckung (gegen Deckung der Null) reichen (mehrfoto_urteil). Ein Ja des Schichttors bleibt; ein Nein wird von einer
einigen Mehrfoto-Probe ueberstimmt - dann Fugen/Steine NUR aus der Einigkeit. Fotos uneinig -> rc 5/3 mit Meldung, nichts gebaut. Ausgabe traegt 'gestalt_quelle'
(steinurteil, fotos, kappa, deckung, steine_mehrfoto). Test: tools/test_stein_einigkeit.py. Diagnose: STEINE_BILDER_NPZ=<x.npz> [STEINE_BILDER_ALLE=1] schreibt die Wandbilder.
Exit: 0 = geschrieben, 2 = kaum Stein mit Fotodaten, 3 = kein vertrauenswuerdiges Foto / --streng ohne Ergebnis, 5 = Quader-Tor: kein Fugenraster.
"""
import sys, os, json, argparse, numpy as np, cv2
from scipy import ndimage as ndi


BESTAETIGT_STRENG = 2    # --streng: so viele Gegenfotos ANDERER Standorte muessen dem Hauptfoto zustimmen (Hauptfoto + 2 = 3 Fotos, Mehrheit der geprueften)


def paar_mehrheit(einig_liste, paar, bestaetigt):
    """29.11.2026 (Schwabentor Nord w02, Kette 1129a -> 1129b): die Materialzone (Stein/Putz) hing an EINEM Fotopaar - 113432+113435 einig 42 %
    (knapp ueber --paar 0,3), die beiden besten Hauptfotos stimmten mit KEINEM Gegenfoto ueberein (0-3 %). Nach neuer SfM rutschte 113431 (82 %) vor
    113432 auf Rang 3 -> kein Paar -> Steinzonen-Tor rc 3 statt rc 0. Jetzt: ein Hauptfoto gilt nur, wenn mindestens `bestaetigt` Gegenfotos anderer
    Standorte zustimmen (Hauptfoto + 2 = 3 Fotos zeigen dasselbe). Nicht zustimmende Gegenfotos zaehlen NICHT dagegen - sie haben laut Paar-Probe
    (21.11.) eher eine falsche Kamera. einig_liste = Anteile je geprueftem Gegenfoto. -> (gilt, n_einig, n_geprueft)."""
    n = sum(1 for e in einig_liste if e >= paar); m = len(einig_liste)
    return n >= bestaetigt, n, m


def tor_mehrheit(stimmen):
    """29.11.2026 (Nord w00: Quader-Tor des EINEN Hauptfotos 10 % mit Verdecker-STL 1128i, 25 % mit 1129a, Schwelle 12 % -> Material kippte mit dem Vorlauf-Modell):
    Quader ja/nein = strenge Mehrheit ueber Hauptfoto + einige Gegenfotos (>= 3 Fotos). stimmen = [bool je Foto]. -> (quader, n_ja)."""
    ja = sum(1 for s in stimmen if s); return (len(stimmen) >= 3 and 2 * ja > len(stimmen)), ja


# 12.12.2026 MEHRFOTO-EINIGKEIT (BL4 Buckelquader Sockel, Schwabentor Sued w06 / Nord w02): Steinurteil und Fugen aus Kanten, die >= 3 Fotos verschiedener
# Standorte auf der Wandebene an DERSELBEN Stelle zeigen - statt der Formannahme "durchlaufende waagerechte Lagerfugen 25-70 cm" eines Einzelfotos.
FUGE_BREITE_M = 0.05     # A: 'duenne' Struktur = schmaler als 5 cm (echte Fugen 1-3 cm, quader_raster ANNAHMEN; Top-Hat-Element)
EINIG_TOL_M = 0.02       # A: Lagetoleranz zweier Fotokanten = Restversatz nach wand_feinausrichtung (<= 1 cm) + halbe Fugenbreite
EINIG_NULL_M = 0.09      # A: Verschiebung der Zufallsnull je Foto (> 2 x (Toleranz + 3 cm Fuge), damit dieselbe Fuge nicht mehr trifft)
FUGE_MIN_LAENGE_M = 0.12  # A: Fugenstueck zaehlt ab 12 cm Ausdehnung (kleinste Steinflaeche wie --duenn 0,12; kuerzere einige Flecken = Steinkorn/Bosse)
STEIN_STUETZE = 0.5      # C: Steinrand zu >= 50 % auf einigen Fugen (Mehrheit des Randes belegt)
EINIG_KAPPA_MIN = 0.30   # C: Fotos zeigen Kanten deutlich oefter an derselben Stelle als die Zufallsnull (gemessen 12.12.: uneinige Fotosaetze 0,17-0,28, einige 0,44-0,83)
EINIG_DECKUNG_MIN = 0.20 # C: Steine aus einigen Fugen decken >= 20 Punkte mehr als bei der Zufallsnull (gemessen 12.12.: Quader +27..+43, Uhr +14, Wandgemaelde +3, Putz 0)
KANTEN_SIGMA = 1.0       # B: Kante = Duenn-Antwort ueber dem Feinrauschen des Fotos (Korn+Sensor); gemessen 12.12.: Top-Hat-q90 echter Fotos 1,7-3,9 x Rauschen, glatte Wolken im Putz (synthetisch) 0,8 x
KANTEN_ANTEIL = 0.10     # B: die staerksten 10 % der Duenn-Antwort eines Fotos gelten als Kante (selbstnormierend: glatter Putz -> Rauschen -> keine Einigkeit)


def duenn_antwort(bild, gueltig, c):
    """Duenne helle/dunkle Struktur eines Wandbilds (Top-Hat, Element FUGE_BREITE_M): (hell, dunkel, gueltig_innen). Keine Farbregel, keine Richtung."""
    k = max(3, int(round(FUGE_BREITE_M / c)) | 1); se = np.ones((k, k), np.uint8)
    g0 = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY).astype(np.float32); g = cv2.GaussianBlur(g0, (0, 0), 1.0)
    da = cv2.erode(np.asarray(gueltig, np.uint8), np.ones((2 * k - 1,) * 2, np.uint8)).astype(bool)
    rausch = 1.4826 * float(np.median(np.abs(g0 - g)[da])) if da.sum() >= 100 else 0.0      # Bildrauschen + Korn (robust) - eine Fuge hebt sich deutlich davon ab
    return g - cv2.morphologyEx(g, cv2.MORPH_OPEN, se), cv2.morphologyEx(g, cv2.MORPH_CLOSE, se) - g, da, rausch


def schaerfe(bild, gueltig):
    """Schaerfe eines Wandbilds: feines Band (DoG 0,5-1,5 Zellen) relativ zum groben (1,5-4 Zellen) - verwackelt/unscharf -> klein, unabhaengig von Helligkeit/Kontrast."""
    m = np.asarray(gueltig, bool)
    if m.sum() < 100: return 0.0
    g = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY).astype(np.float32); b0, b1, b2 = (cv2.GaussianBlur(g, (0, 0), s) for s in (0.5, 1.5, 4.0))
    m = cv2.erode(m.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    return float(np.abs(b0 - b1)[m].mean() / max(np.abs(b1 - b2)[m].mean(), 1e-6)) if m.any() else 0.0


def kanten_einigkeit(bilder, masken, c, min_fotos=3, versatz_m=0.0):
    """Kanten-Einigkeit: je Foto die staerksten KANTEN_ANTEIL der Duenn-Antwort; eine Kante gilt, wenn >= min_fotos - 1 ANDERE Fotos innerhalb EINIG_TOL_M
    ebenfalls eine Kante zeigen. versatz_m > 0 = Zufallsnull (Foto i um i x versatz verschoben). -> dict(gesehen, hell/dunkel: (anteil_einig, A)) oder None."""
    T = [duenn_antwort(b, m, c) for b, m in zip(bilder, masken)]; gesehen = sum(t[2].astype(np.int32) for t in T) >= min_fotos
    if len(T) < min_fotos or gesehen.sum() < 2000: return None
    tol = max(1, int(round(EINIG_TOL_M / c))); se = np.ones((2 * tol + 1,) * 2, np.uint8); s = int(round(versatz_m / c)); aus = dict(gesehen=gesehen)
    for pol, name in ((0, "hell"), (1, "dunkel")):
        E = []
        for i, t in enumerate(T):
            m = t[2] & gesehen; e = m & (t[pol] > max(np.quantile(t[pol][m], 1 - KANTEN_ANTEIL), KANTEN_SIGMA * t[3])) if m.sum() >= 100 else np.zeros(m.shape, bool)
            E.append(np.roll(e, (s * i, (s * i) // 2), (0, 1)) if s else e)
        D = [cv2.dilate(e.astype(np.uint8), se) for e in E]; n = sum(D); A = np.zeros(gesehen.shape, bool); ok_n = 0; e_n = 0
        for i, e in enumerate(E): ok = e & ((n - D[i]) >= min_fotos - 1); A |= ok; ok_n += int(ok.sum()); e_n += int(e.sum())
        aus[name] = (ok_n / max(e_n, 1), A)
    return aus


def steine_aus_kanten(A, gesehen, c, stuetze=None):
    """Steine = Becken zwischen den einigen Fugen (Wasserscheide auf dem Abstand zur Fuge), die am Rand zu >= stuetze auf einigen Fugen liegen,
    steingross (quader_raster: >= 0,01 m2, Hoehe <= 1,3 x 0,70 m, Laenge <= 2,5 m) und kompakt (Flaeche/Huellrechteck >= 0,6 wie raster_segmentieren).
    -> (lab, fuge, info). Keine Schichtannahme: unregelmaessige Lagen (Buckelquader, Bogensteine) gehen genauso."""
    stuetze = STEIN_STUETZE if stuetze is None else stuetze
    lab_l, n_l = ndi.label(A, np.ones((3, 3)))
    if n_l:
        sl = ndi.find_objects(lab_l); lang = np.array([max(q[0].stop - q[0].start, q[1].stop - q[1].start) * c for q in sl]) >= FUGE_MIN_LAENGE_M
        A = np.r_[False, lang][lab_l]
    tol = max(1, int(round(EINIG_TOL_M / c))); Ad = cv2.dilate(A.astype(np.uint8), np.ones((2 * tol + 1,) * 2, np.uint8)).astype(bool)
    dist = ndi.distance_transform_edt(~A) * c; r_min = 0.5 * FUGE_MIN_LAENGE_M; w = max(3, int(round(2 * r_min / c)) | 1)
    mk = gesehen & ~Ad & (dist >= r_min) & (dist >= ndi.maximum_filter(dist, size=w) - 1e-6); mlab, nm = ndi.label(mk)
    info = dict(fugen_zellen=int(A.sum()), becken=0, steine=0)
    if not nm: return np.zeros(A.shape, np.int32), np.zeros(A.shape, bool), info
    from skimage.segmentation import watershed                           # (ndi.watershed_ift legte die Linien nicht auf die Fugen: Rand nur 1 % auf Fugen, gemessen w06)
    lab = watershed(-dist, mlab, mask=gesehen).astype(np.int32)
    idx = np.arange(1, nm + 1); fl = ndi.sum(np.ones(lab.shape), lab, idx) * c * c; sl = ndi.find_objects(lab, nm)
    rand = (lab > 0) & ((ndi.grey_dilation(lab, size=(3, 3)) != lab) | (ndi.grey_erosion(lab, size=(3, 3)) != lab))      # Randring je Becken (Nachbar anders oder ungesehen)
    sup = np.nan_to_num(np.asarray(ndi.mean(Ad[rand].astype(np.float64), lab[rand], idx))) if rand.any() else np.zeros(nm)
    hb = np.array([(q[0].stop - q[0].start) * c if q else 0.0 for q in sl]); wb = np.array([(q[1].stop - q[1].start) * c if q else 0.0 for q in sl]); voll = fl / np.maximum(hb * wb, 1e-9)
    gut = (fl >= 0.01) & (hb <= 1.3 * 0.70) & (wb <= 2.5) & (voll >= 0.6) & (sup >= stuetze)
    ok = np.isin(lab, idx[gut]); fuge = ok & rand                                  # Fuge = Randring der gestuetzten Steine (Wasserscheidenlinie)
    lab, n = ndi.label(ok & ~fuge)
    info.update(becken=int(nm), steine=int(n), stuetze_median=round(float(np.median(sup)) if nm else 0.0, 2))
    return lab.astype(np.int32), fuge, info


def mehrfoto_urteil(bilder, masken, c, min_fotos=3, ausrichten=True, uneinig=0.25, textur=8.0):
    """Steinurteil aus Mehrfoto-Einigkeit: Fotos (verschiedene Standorte) auf der Wandebene fein ausrichten (wand_feinausrichtung, starr <= 15 cm + Feld <= 5 cm),
    Kanten-Einigkeit gegen die Zufallsnull (kappa = (einig - null) / (1 - null)), Steine aus den einigen Fugen, Deckung gegen die Deckung der Null.
    Stein, wenn kappa >= EINIG_KAPPA_MIN UND Deckung - Deckung(Null) >= EINIG_DECKUNG_MIN. -> dict (stein: True/False/None = nicht entscheidbar, Gruende)."""
    paar_ = [(b, np.asarray(m, bool)) for b, m in zip(bilder, masken) if np.asarray(m).sum() >= 2000]      # Foto sieht das Feld kaum (< 0,2 m2) -> nicht mitzaehlen
    # Reihenfolge der Fotos darf das Urteil nicht aendern (Zufallsnull verschiebt Foto i um i x Schritt): feste Ordnung nach dem Bildinhalt (Nullpaar-Klasse 'reihenfolge')
    paar_.sort(key=lambda q_: (int(q_[1].sum()), float(np.asarray(q_[0], np.float64)[q_[1]].mean())))
    bilder = [np.where(m[..., None], b, 0).astype(np.uint8) for b, m in paar_]; masken = [m for _, m in paar_]
    if len(bilder) < min_fotos: return dict(stein=None, grund=f"nur {len(bilder)} Foto(s) verschiedener Standorte (noetig {min_fotos})", fotos=len(bilder))
    if ausrichten:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import wand_feinausrichtung as WF
        bilder, masken, _, ber = WF.fein_ausrichten(bilder, masken, c, global_m=0.15, gpu_mb=1500, bericht_dis=False, log=lambda *x, **k: None)
    # NICHT AUF DER WANDEBENE (Blick durch die Durchfahrt, Laibung, Verdecker): Struktur, auf der die Fotos sich oertlich widersprechen (gleiche Regel wie die
    # Verdecker-Gegenprobe: oertliche Korrelation < uneinig auf Struktur > textur, Fenster 81 cm-Zellen wie dort). Glatte Flaeche bleibt Wand (Putz zaehlt mit).
    k_ = max(5, int(round(0.81 / c)) | 1); gn = []
    for b, m in zip(bilder, masken):
        g_ = cv2.GaussianBlur(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 3.0); mu = cv2.blur(g_, (61, 61)); sd = np.sqrt(np.maximum(cv2.blur(g_ * g_, (61, 61)) - mu * mu, 0))
        gn.append(((g_ - mu) / (sd + 2.0), sd, m))
    kor = []; tex = np.zeros(masken[0].shape, bool)
    for i in range(len(gn)):
        for j in range(i + 1, len(gn)):
            bd = gn[i][2] & gn[j][2]; kj = cv2.blur(gn[i][0] * gn[j][0], (k_, k_)); kor.append(np.where(bd, kj, np.nan)); tex |= bd & ((gn[i][1] > textur) | (gn[j][1] > textur))
    import warnings
    with warnings.catch_warnings(): warnings.simplefilter("ignore"); km = np.nanmedian(np.stack(kor), 0)
    uneben = tex & np.isfinite(km) & (km < uneinig); masken = [m & ~uneben for m in masken]
    E0 = kanten_einigkeit(bilder, masken, c, min_fotos); E1 = kanten_einigkeit(bilder, masken, c, min_fotos, EINIG_NULL_M)
    if E0 is None or E1 is None: return dict(stein=None, grund=f"weniger als 0,2 m2 von >= {min_fotos} Fotos gesehen", fotos=len(bilder))
    best = None
    for name in ("hell", "dunkel"):
        e0, A = E0[name]; e1, A1 = E1[name]; kap = (e0 - e1) / max(1.0 - e1, 1e-6)
        lab, fuge, inf = steine_aus_kanten(A, E0["gesehen"], c); lab1, _, _ = steine_aus_kanten(A1, E1["gesehen"], c)
        g = E0["gesehen"]; dk = float((lab > 0)[g].mean() + fuge[g].mean()); dk1 = float((lab1 > 0)[E1["gesehen"]].mean())
        r = dict(polaritaet=name, einig=round(e0, 3), null=round(e1, 3), kappa=round(kap, 3), deckung=round(dk, 3), deckung_null=round(dk1, 3), steine=inf["steine"], lab=lab, fuge=fuge, gesehen=g)
        if best is None or kap > best["kappa"]: best = r
    best["stein"] = bool(best["kappa"] >= EINIG_KAPPA_MIN and best["deckung"] - best["deckung_null"] >= EINIG_DECKUNG_MIN); best["fotos"] = len(bilder); best["uneben"] = round(float(uneben.mean()), 3)
    best["grund"] = (f"{best['uneben'] * 100:.0f} % nicht auf der Wandebene (Fotos widersprechen sich oertlich) ausgespart; Kanten von {len(bilder)} Fotos einig {best['einig'] * 100:.0f} % (Zufall {best['null'] * 100:.0f} %, kappa {best['kappa']:.2f} / noetig {EINIG_KAPPA_MIN}), "
                     f"Steine aus einigen Fugen decken {best['deckung'] * 100:.0f} % (Zufall {best['deckung_null'] * 100:.0f} %, Abstand noetig {EINIG_DECKUNG_MIN * 100:.0f} Punkte), {best['steine']} Steine, Fugen {best['polaritaet']}")
    return best


def linien(m, min_len):
    lab, n = ndi.label(m, np.ones((3, 3)))
    if not n: return m & False, 0.0
    sl = ndi.find_objects(lab); gut = np.zeros(n + 1, bool); summe = 0.0
    fl = ndi.sum(m, lab, np.arange(1, n + 1))
    for i, s in enumerate(sl, 1):
        L = max(s[0].stop - s[0].start, s[1].stop - s[1].start)
        if L >= min_len and fl[i - 1] <= 6.0 * L * 4: gut[i] = True; summe += L          # lang und duenn (mittlere Breite <= ~24 Zellen ueber verzweigte Netze)
    return gut[lab], summe


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("relief"); ap.add_argument("aus"); ap.add_argument("fassaden"); ap.add_argument("nr"); ap.add_argument("ortho")
    ap.add_argument("--feld", nargs=4, type=float, required=True); ap.add_argument("--px", type=float, default=0.02); ap.add_argument("--fuge", type=float, default=0.03); ap.add_argument("--massstab", nargs=4, type=float)
    ap.add_argument("--ohne", nargs=4, type=float, action="append", default=[], help="Feld u0 u1 z0 z1 ohne Steine (Vordach, Wandbild: Generator baut dort selbst)"); ap.add_argument("--bosse", type=float, default=0.0, help="Buckel der Steinflaeche (m, ERFUNDEN), 0 = ebene Stirnflaeche je Stein mit gemessenem Vorsprung + druckbare Rillen (Standard seit 21.11.2026, vorher 0,04)"); ap.add_argument("--putz_s", type=float, default=0.22); ap.add_argument("--foto", help="statt des Orthos: Bild direkt aus diesem kalibrierten Foto auf der Reliefebene lesen (fassaden/nr/ortho dann als - - 0 - angeben)"); ap.add_argument("--objekt"); ap.add_argument("--stl", help="Modell-STL(s) fuer die Verdeckungspruefung"); ap.add_argument("--rand", type=float, default=0.3); ap.add_argument("--streng", action="store_true", help="nur mit Gegenfoto und <= 2 cm/px (fuer die automatische Kette)"); ap.add_argument("--gegenfoto", help="Foto fuer die Verdecker-Gegenprobe (sonst das naechstbeste von anderem Standort bei --foto auto)"); ap.add_argument("--uneinig", type=float, default=0.25, help="oertliche Korrelation mit dem Gegenfoto unter diesem Wert = Verdecker"); ap.add_argument("--textur", type=float, default=8.0, help="nur Stellen mit Struktur pruefen (Grauwert-Streuung); glatter Putz hat keine Korrelation"); ap.add_argument("--nah", type=float, default=0.25, help="Stein nur so nah (m) an der groben Steinmaske; 0 = aus (Wand ohne Wandbilder: sonst gehen Steinbaender verloren, die die grobe Maske nicht kennt)"); ap.add_argument("--duenn", type=float, default=0.12, help="Steinflaechen duenner als dies (m) verwerfen; 0 = aus"); ap.add_argument("--putz_v", type=float, default=0.45)
    ap.add_argument("--tor", type=float, default=0.12, help="Quader-Tor: Mindestanteil der Feldhoehe mit regelmaessigen, durchlaufenden Lagerfugen (0 = aus). Gemessen 17.11.2026: Gemessen 17.11.2026: echtes Quaderwerk (Schwabentor Sued/West/Nord, beide Polaritaeten) 18-40 %% mit 7-25 Schichten; kein Quaderwerk (kaufhaus_gk Hauptfassade roter Putz mit Fenstern/Gesimsen, Seitenstreifen) 0-3 %% mit 0-1 Schichten. Schwelle dazwischen; ausserdem >= 4 Schichten. Schwelle dazwischen; rc 5 bei Ablehnung")
    ap.add_argument("--paar", type=float, default=0.3, help="Paar-Probe: Haupt- und Gegenfoto muessen auf mindestens diesem Anteil der gemeinsam gesehenen Struktur uebereinstimmen, sonst ist eine Kamera falsch (kein Verdecker) und das naechste Foto wird versucht")
    ap.add_argument("--haupt_max", type=int, default=3, help="so viele Hauptfotos (Rangfolge) hoechstens versuchen"); ap.add_argument("--gegen_max", type=int, default=4, help="so viele Gegenfotos je Hauptfoto hoechstens versuchen")
    ap.add_argument("--bestaetigt", type=int, default=None, help="so viele Gegenfotos anderer Standorte muessen dem Hauptfoto zustimmen (Standard: 1, mit --streng BESTAETIGT_STRENG=2, d. h. Materialzone aus >= 3 Fotos)"); ap.add_argument("--je_standort", type=int, default=4, help="--foto auto: hoechstens so viele Fotos eines Standorts (Serie) unter den 12 Kandidaten, damit Gegenfotos anderer Standorte nicht verdraengt werden (4: verwackelte Serienbilder haben noch scharfe Nachbarn)")
    ap.add_argument("--einig_max", type=int, default=6, help="Mehrfoto-Einigkeit: hoechstens so viele Standorte (je das schaerfste Foto); 0 = aus (nur Schichttor)")
    ap.add_argument("--schwelle", type=float, default=2.4, help="Fuge ab so vielen Standardabweichungen der Abweichung vom oertlichen Median"); a = ap.parse_args()
    Z = dict(np.load(a.relief)); rel = Z["rel"].astype(np.float32); H, W = rel.shape; rp = float(Z["px"]); u0 = float(Z["u0"]); z0 = float(Z["z0"]); A = Z["a"]; t = Z["t"]; niv = float(Z.get("putz_niveau_m", 0.0))
    if not a.foto: F = json.load(open(a.fassaden))["fassaden"][int(a.nr)]; R = F["raster"]; o = np.array(F["o"]); d = np.array(F["d"]); im = cv2.imread(a.ortho)
    mehr_fotos = []; streng_fehlt = None
    f0, f1, g0, g1 = a.feld; c = 0.01; nu = int(round((f1 - f0) / c)); nz = int(round((g1 - g0) / c)); jj, ii = np.meshgrid(np.arange(nu), np.arange(nz)); U = f0 + (jj + 0.5) * c; ZZ = g1 - (ii + 0.5) * c
    # 12.12.2026 (w06/w02 Torbogen): die OEFFNUNG des Reliefs (Durchfahrt, Tor) ist keine Wand - Blick hindurch ging bisher in Fotoprobe, Fugen und Steine ein
    oeff_ = (cv2.remap(Z["oeffnung"].astype(np.float32), ((U - u0) / rp - 0.5).astype(np.float32), (H - (ZZ - z0) / rp - 0.5).astype(np.float32), cv2.INTER_NEAREST, borderMode=cv2.BORDER_REPLICATE) > 0.5) if "oeffnung" in Z else np.zeros(U.shape, bool)
    if a.foto:
        # 16.11.2026: DIREKT aus dem Foto auf der WANDEBENE DES RELIEFS lesen (nicht ueber ein Ortho auf der LoD2-Fassadenebene): die LoD2-Ebene liegt bis 0,75 m neben der Wand,
        # bei schraegem Blick verschiebt das den Bildinhalt seitlich um Dezimeter (West Schwabentor: Nordwestecke erschien 1 m zu frueh, dahinter "Steine" aus Himmel).
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import glob, fassade_ein_foto as FE
        nv_ = Z["n"]; tu_, tz_ = [float(v) for v in Z["trend_je_m"]]; dpl = float(Z["ebene_abstand_m"]) + float(os.environ.get("STEINE_EBENE_D", "0")) + tu_ * (U - u0) - tz_ * ((z0 + H * rp) - ZZ)
        X = A[0] + U * t[0] + dpl * nv_[0]; Y = A[1] + U * t[1] + dpl * nv_[1]; Zw = ZZ
        if a.massstab: k = a.massstab[0]; Mp = a.massstab[1:]; X = Mp[0] + k * (X - Mp[0]); Y = Mp[1] + k * (Y - Mp[1]); Zw = Mp[2] + k * (ZZ - Mp[2])
        od_ = os.path.dirname(os.path.abspath(a.objekt)); root_ = os.path.dirname(os.path.dirname(od_)); obj_ = json.load(open(a.objekt)); mm_ = None; rk_ = None; mp_ = os.path.join(od_, "messprotokoll")
        if a.stl:
            import trimesh, render_kern as rk_
            ms_ = [trimesh.load(q_) for q_ in a.stl.split(",")]
            # 05.12.2026 (TOR88, Wand w00 Lauf auto12050603: 4 statt 5 Fotos, 186 statt 151 Steine): das Objekt-STL ist das des VORLAUFS und enthaelt das Relief genau dieser
            # Wand - bei streifendem Blick verdeckt sie sich selbst, Sichtmaske/Fotowahl/Quader-Mehrheit hingen am letzten Lauf. Eigenwand-Platte raus (Test test_verdecker_eigenwand.py);
            # echte Verdecker (Dachueberstand, Vorbau, Nachbarwand, LoD2-Nachbarn) bleiben. Zaehler wird gemeldet, nie still.
            import verdecker_eigenwand as VE
            eig_pf_ = os.path.realpath(os.path.join(root_, obj_.get("stl") or "")); neig_ = 0; gef_ = False
            for i_, q_ in enumerate(a.stl.split(",")):
                if os.path.realpath(q_) == eig_pf_:
                    gef_ = True; m1_ = ms_[i_].copy(); m1_.apply_scale(float(obj_.get("stl_massstab", 87)) / 1000.0)
                    ms_[i_], k_ = VE.ohne_eigenwand(m1_, Z["a"][:2], Z["t"][:2], Z["n"][:2], float(Z["ebene_abstand_m"]), u0, u0 + W * rp, z0, z0 + H * rp)
                    ms_[i_].apply_scale(1000.0 / float(obj_.get("stl_massstab", 87))); neig_ += k_
            print(f"Eigenwand aus dem Verdecker-Netz: {neig_} Dreiecke entfernt (Objekt-STL des Vorlaufs, Relief dieser Wand)" if gef_ else "Eigenwand: Objekt-STL nicht unter --stl - Verdecker-Netz unveraendert (Fotowahl haengt dann am Vorlauf)", flush=True)
            mm_ = trimesh.util.concatenate(ms_) if len(ms_) > 1 else ms_[0]; mm_.apply_scale(float(obj_.get("stl_massstab", 87)) / 1000.0)
        P_ = np.stack([X, Y, Zw], -1).reshape(-1, 3); rang = []
        if a.foto == "auto":                                              # bestes vertrauenswuerdiges Foto fuer DIESES Feld: sichtbare Flaeche / Meter je Pixel (Verdeckung gegen das Modell)
            G_ = P_.reshape(U.shape + (3,))[::25, ::25].reshape(-1, 3); Pm_ = G_.mean(0); kand = []
            # 04.12.2026 LAUFZEIT (Profil fassaden_kette 03.12.: glob je K-Datei ueber den ganzen Fotoordner = 20 M Verzeichniseintraege, ~20 s je Lauf):
            # Ordner EINMAL lesen; "gibt es <foto>.*" = Praefixmenge (gleiche Antwort wie glob ohne Musterzeichen im Namen, sonst glob wie bisher).
            fd_ = os.path.join(root_, obj_["fotos_dir"]); pf_ = set()
            for f_ in (os.listdir(fd_) if os.path.isdir(fd_) else []):
                if not f_.startswith("."): pf_.update(f_[:i_] for i_ in range(1, len(f_)) if f_[i_] == ".")
            foto_da = lambda n_: (n_ in pf_) if not glob.has_magic(n_) else bool(glob.glob(os.path.join(fd_, n_ + ".*")))
            for kf in glob.glob(os.path.join(mp_, "K-*.json")):
                n_ = os.path.basename(kf)[2:-5]; K_ = FE.kamera(kf)
                if K_ is None or not __import__("kamera_rahmen").kamera_ok(kf, K_, mp_) or n_.startswith("video") or (n_.startswith(("dl_", "neu__")) and not K_.get("vertrauen")) or not foto_da(n_): continue
                R_ = cv2.Rodrigues(np.array(K_["rvec"]))[0]; C_ = -R_.T @ np.array(K_["t"]); v_ = C_ - Pm_; di_ = np.linalg.norm(v_); cw_ = float(v_[:2] @ nv_[:2] / di_)
                if cw_ >= 0.3 and di_ <= 250: kand.append((di_ / (K_["f_px"] * cw_), n_, K_, C_))
            # 23.11.2026 (Schwabentor Sued w05/w07 "STRENG: kein Gegenfoto"): die 12 feinsten Fotos waren 8 Aufnahmen EINER Serie (ein Standort) + 4 mit falscher
            # Kamera; die richtigen Gegenfotos von anderen Standorten (5,7 m daneben, einig 48-85 %) lagen auf Rang 13+ und wurden nie geprueft. Je Standort
            # (gleiche Grenze wie die Gegenfoto-Bedingung unten: Abstand <= 0,08 x Entfernung zur Wand) hoechstens --je_standort Fotos in die Rangliste.
            wahl = []; st_ = []
            for q_ in sorted(kand, key=lambda q_: q_[0]):
                j_ = next((i_ for i_, (C1_, _) in enumerate(st_) if np.linalg.norm(q_[3] - C1_) <= 0.08 * np.linalg.norm(C1_ - Pm_)), None)
                if j_ is None: st_.append((q_[3], 1))
                elif st_[j_][1] >= a.je_standort: continue
                else: st_[j_] = (st_[j_][0], st_[j_][1] + 1)
                wahl.append(q_[:3])
                if len(wahl) >= 12: break
            for mpp_, n_, K_ in wahl:
                ok0 = FE.sichtbar(mm_, K_, G_, rk_, tol=0.6)[0]; rang.append((float(ok0.mean()) ** 2 / max(mpp_, 0.005), n_, float(ok0.mean()), mpp_))      # Abdeckung zaehlt quadratisch, Aufloesung nur bis 0,5 cm/px: sonst gewinnt eine Nahaufnahme, die 15 % der Wand zeigt (Haertetest ober_tvdr)
            rang.sort(key=lambda q_: -q_[0])
            if not rang or rang[0][2] < 0.3: print("kein vertrauenswuerdiges Foto sieht mindestens 30 % dieses Feldes"); return 3
            a.foto = rang[0][1]; print("Fotowahl:", [(q_[1][-22:], f"{q_[2] * 100:.0f} %", f"{q_[3] * 100:.1f} cm/px") for q_ in rang[:4]])
        def lesen(n_):                                                    # Foto n_ auf der Wandebene des Reliefs: (sichtbar, Bild, Tiefe, Kamera)
            K_ = FE.kamera(os.path.join(mp_, "K-" + n_ + ".json")); ok_, mx_, my_, zc_ = FE.sichtbar(mm_, K_, P_, rk_, tol=0.6)
            if a.stl and a.rand > 0: ok_ = cv2.erode(ok_.reshape(U.shape).astype(np.uint8), np.ones((2 * int(a.rand / c) + 1,) * 2, np.uint8)).astype(bool).ravel()
            ok_ = ok_ & ~oeff_.ravel()                                    # Oeffnung = nicht gesehen (keine Wand)
            im_ = cv2.imread(glob.glob(os.path.join(root_, obj_["fotos_dir"], n_ + ".*"))[0]); b_ = cv2.remap(im_, mx_.astype(np.float32).reshape(U.shape), my_.astype(np.float32).reshape(U.shape), cv2.INTER_LINEAR, borderValue=(0, 0, 0)); b_[~ok_.reshape(U.shape)] = 0
            return ok_, b_, zc_, K_
        def nrm_(b_, s_=3.0): g_ = cv2.GaussianBlur(cv2.cvtColor(b_, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), s_); m_ = cv2.blur(g_, (61, 61)); sd_ = np.sqrt(np.maximum(cv2.blur(g_ * g_, (61, 61)) - m_ * m_, 0)); return (g_ - m_) / (sd_ + 2.0), sd_
        def standort(K_): return -cv2.Rodrigues(np.array(K_["rvec"]))[0].T @ np.array(K_["t"])
        # VERDECKER, die nicht im Modell stehen (Baum, Geruest, Fahrzeug): Gegenprobe mit einem Foto von einem ANDEREN Standort - auf der Wandebene muessen beide
        # dasselbe zeigen (oertlich normierte Helligkeit); wo sie sich grossflaechig widersprechen, gilt die Stelle als "keine Daten" (16.11.2026: Baum wurde auf der Suedseite zu Steinen).
        # 21.11.2026 PAAR-PROBE (Schwabentor West w00: Gegenfoto eigen__192 hatte eine falsche Kamera - Gesims 4 m zu tief auf der Wand -, auf 99 % der Struktur
        # widerspruechlich; ausgeblendet wurden genau die Eckquader, das Quader-Tor sah 0 % Schichten, die Wand blieb glatt): ein Verdecker widerspricht OERTLICH,
        # ein Foto mit falscher Kamera UEBERALL. Stimmt ein Paar auf weniger als --paar der gemeinsam gesehenen Struktur ueberein, ist das kein Verdecker, sondern
        # ein unpassendes Paar -> naechstes Gegenfoto. Unter den --haupt_max besten Hauptfotos gewinnt das, das am besten von einem Foto eines anderen Standorts BESTAETIGT wird
        # (Schwabentor West: Rang 1 eigen__..114052 ist verwackelt - einig 47 %, Quader-Tor 3 % -, die Nachbaraufnahmen ..114037/39/50 vom selben Standort sind scharf - einig 69-72 %, Quader-Tor 16-20 %).
        haupt = [q_[1] for q_ in rang[:a.haupt_max] if q_[2] >= 0.3] if rang else [a.foto]; gew = None; erst = None; abgelehnt = []; je_haupt = []; einige_je = {}
        for hf in haupt:
            ok_, bild, zc_, Kc = lesen(hf); erst = erst or (hf, ok_, bild, zc_, Kc); na_, sa_ = nrm_(bild); C0_ = standort(Kc)
            kand2 = [a.gegenfoto] if a.gegenfoto else [q_[1] for q_ in rang if q_[1] != hf and q_[2] > 0.3 and np.linalg.norm(standort(FE.kamera(os.path.join(mp_, "K-" + q_[1] + ".json"))) - C0_) > 0.08 * np.linalg.norm(C0_ - P_.mean(0))]
            bst_ = a.bestaetigt if a.bestaetigt is not None else (BESTAETIGT_STRENG if a.streng and not a.gegenfoto else 1); ein_ = []; best_ = None; einige_je[hf] = []
            for n2 in kand2[:a.gegen_max]:
                ok2, b2, _, _ = lesen(n2); nb_, sb_ = nrm_(b2); beide = ok_.reshape(U.shape) & ok2.reshape(U.shape); korr = cv2.blur(na_ * nb_, (81, 81))      # oertliche Korrelation: gleiche Wand = hoch, Laub gegen Wand oder Laub gegen Laub = ~0
                tex = beide & (sa_ > a.textur); te_ = beide & ((sa_ > a.textur) | (sb_ > a.textur))      # Einigkeit auf der Struktur BEIDER Fotos: ein verwackeltes Hauptfoto hat kaum eigene Struktur und waere sonst immer 'einig'
                einig = float((korr[te_] >= a.uneinig).mean()) if te_.sum() >= 2000 else 1.0      # zu wenig Struktur zum Vergleichen (glatter Putz) = wie bisher annehmen
                ein_.append(einig)
                if einig >= a.paar or a.gegenfoto:
                    kf_ = cv2.blur(nrm_(bild, 1.0)[0] * nrm_(b2, 1.0)[0], (81, 81)); km_ = float(np.clip(kf_[te_], 0, 1).mean()) if te_.sum() >= 2000 else 1.0
                    # Rang: mittlere FEINE Korrelation (1 cm statt 3 cm vorgeglaettet, stetig) - der Anteil 'einig' saettigt, ein verwackeltes Foto ist oft noch zu 100 % 'einig'
                    wert = km_ * float(ok_.mean()); je_haupt.append(f"{hf[-12:]}+{n2[-12:]}: einig {einig * 100:.0f} %, Korrelation {km_:.2f} x sichtbar {ok_.mean() * 100:.0f} %")      # bestaetigte Flaeche: Abdeckung zaehlt mit
                    einige_je[hf].append(n2); best_ = best_ or (wert, hf, ok_, bild, zc_, Kc, n2, beide, korr, tex, einig)      # erstes zustimmendes Gegenfoto wie bisher (Ausblendmaske)
                    if bst_ <= 1: break
                    continue
                abgelehnt.append(f"{hf[-12:]}+{n2[-12:]}: einig {einig * 100:.0f} %")
            gilt_, n_e, n_g = paar_mehrheit(ein_, a.paar, bst_) if not a.gegenfoto else (best_ is not None, len(ein_), len(ein_))
            if best_ and gilt_:
                if gew is None or best_[0] > gew[0]: gew = best_
            elif best_: abgelehnt.append(f"{hf[-12:]}: nur {n_e} von {n_g} Gegenfotos einig (noetig {bst_}: Materialzone aus >= {bst_ + 1} Fotos)")
        if abgelehnt: print(f"Fotopaare verworfen (stimmen auf der Wandebene auf < {a.paar * 100:.0f} % der Struktur ueberein = Kamera eines Fotos falsch, kein Verdecker):", abgelehnt)
        if len(je_haupt) > 1: print("Paar-Probe je Hauptfoto (Anteil der Struktur, auf dem das Gegenfoto dasselbe zeigt):", je_haupt)
        zweit = None
        if gew:
            _, a.foto, ok_, bild, zc_, Kc, zweit, beide, korr, tex, einig = gew
            mehr_fotos = list(einige_je.get(a.foto, []))
            uneinig = tex & (korr < a.uneinig); uneinig = cv2.dilate(cv2.morphologyEx(uneinig.astype(np.uint8), cv2.MORPH_OPEN, np.ones((25, 25), np.uint8)), np.ones((31, 31), np.uint8)).astype(bool)
            bild[uneinig] = 0; print(f"Gegenfoto {zweit[-30:]}: {beide.mean() * 100:.0f} % des Feldes von beiden gesehen, Paar einig auf {einig * 100:.0f} % der Struktur, {uneinig.mean() * 100:.0f} % widerspruechlich (Verdecker?) -> ausgeblendet")
        else:
            a.foto, ok_, bild, zc_, Kc = erst; print("kein passendes Gegenfoto von anderem Standort - Verdecker ausserhalb des Modells NICHT geprueft")
        mpp_ist = float(np.median(zc_[ok_]) / Kc["f_px"]) if ok_.any() else 9.0
        if a.streng and (zweit is None or mpp_ist > 0.02):               # Kette: lieber nichts als Steine aus einem groben oder ungeprueften Einzelfoto (Haertetest: Holzgeruest in 6 cm/px wurde zu "Quadern")
            streng_fehlt = f"STRENG: kein Ergebnis ({'kein Gegenfoto' if zweit is None else f'Foto zu grob: {mpp_ist * 100:.1f} cm/px > 2'})"
            if not (a.tor > 0 and a.einig_max > 0 and rang): print(streng_fehlt); return 3
            print(streng_fehlt + " fuer das Einzelfoto - Mehrfoto-Einigkeit entscheidet allein (nur Fotos <= 2 cm/px)")
        print(f"Foto {a.foto[-40:]}: {np.median(zc_[ok_]) / Kc['f_px'] * 100:.1f} cm/px an der Wand, {ok_.mean() * 100:.0f} % des Feldes sichtbar")
    else:
        X = A[0] + U * t[0]; Y = A[1] + U * t[1]; Zw = ZZ
        if a.massstab: k = a.massstab[0]; Mp = a.massstab[1:]; X = Mp[0] + k * (X - Mp[0]); Y = Mp[1] + k * (Y - Mp[1]); Zw = Mp[2] + k * (ZZ - Mp[2])
        uo = (X - o[0]) * d[0] + (Y - o[1]) * d[1]; bild = cv2.remap(im, ((uo - R["u0"]) / R["zelle"] - 0.5).astype(np.float32), ((R["z1"] - Zw) / R["zelle"] - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderValue=(0, 0, 0))
    def material(bild, laut=True):                                     # 29.11.2026: Material (Putz/Stein) + Quader-Tor EINES Fotos - fuer die Mehrheit ueber >= 3 Fotos je Foto aufgerufen
        _p = print if laut else (lambda *x, **k: None)
        daten = bild.max(2) > 8; grau = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY).astype(np.float32)
        def gross(x, interp=cv2.INTER_LINEAR): return cv2.remap(x, ((U - u0) / rp - 0.5).astype(np.float32), (H - (ZZ - z0) / rp - 0.5).astype(np.float32), interp, borderMode=cv2.BORDER_REPLICATE)
        putz = gross((Z["putz"] if "putz" in Z else np.zeros(rel.shape, bool)).astype(np.float32)) > 0.5; grob = gross(rel)      # 17.11.2026: ohne Putzmaske (farbiger Putzbau, relief_putz fand nichts) gilt alles als moeglicher Stein - das Quader-Tor entscheidet
        if "wand" in Z: daten &= gross(Z["wand"].astype(np.float32)) > 0.5
        daten &= ~oeff_                                                   # 12.12.2026: Oeffnung (Durchfahrt) ist keine Wand - auch im Ortho-Weg      # 17.11.2026: Wandflaeche laut LoD2 (fassaden_kette.wand_flaeche): Dach ueber der Traufe, Himmel und angebaute Nachbarn sind keine Wand (Dachziegel haben auch 'Lagerfugen')
        hsv = cv2.cvtColor(cv2.GaussianBlur(bild, (0, 0), 2.0), cv2.COLOR_BGR2HSV).astype(np.float32); pf = (hsv[..., 1] / 255 < a.putz_s) & (hsv[..., 2] / 255 > a.putz_v)   # Kontur Putz/Stein im 1-cm-Bild neu (gleiche Regel wie relief_putz.py, dort nur 5 cm): Verzahnung scharf statt ausgefranst
        if (putz & daten).sum() > 500: pf &= hsv[..., 2] > 0.82 * float(np.median(hsv[..., 2][putz & daten]))      # Putz ist so hell wie der sichere Putz daneben - graue (wenig gesaettigte) Steine sind dunkler
        pf = ndi.binary_closing(ndi.binary_opening(pf, np.ones((7, 7))), np.ones((7, 7))); nah = ndi.binary_dilation(~putz, np.ones((2 * int(a.nah / c) + 1,) * 2)) if a.nah > 0 else np.ones(putz.shape, bool)          # Stein nur in der Naehe (25 cm) der groben Steinmaske: Wandbilder/Fenster im Putz bleiben Putz
        putz = np.where(daten, pf | ~nah, putz)
        if a.duenn > 0: st_ = ndi.binary_opening(~putz & daten, np.ones((int(a.duenn / c) | 1,) * 2)); putz = np.where(daten, ~st_, putz)      # duenne 'Stein'-Linien (Ortgangkante, Draht, Rand einer Verdeckung) sind keine Quader
        for wert, min_zellen in ((True, 3000), (False, 1000)):               # Inseln weg: helle Steine mitten im Quaderfeld sind kein Putz (< 0,3 m2), Farbflecken im Putz kein Stein (< 0,1 m2)
            lab_, n_ = ndi.label(putz == wert)
            if n_: gr_ = ndi.sum(np.ones(putz.shape), lab_, np.arange(1, n_ + 1)); putz[np.isin(lab_, 1 + np.flatnonzero(gr_ < min_zellen))] = not wert
        for q0, q1, r0, r1 in a.ohne: putz |= (U >= q0) & (U <= q1) & (ZZ >= r0) & (ZZ <= r1)
        stein = ~putz & daten
        if stein.sum() < 2000: _p("kaum Stein mit Fotodaten im Feld"); return None
        from scipy.signal import find_peaks
        g = cv2.GaussianBlur(grau, (0, 0), 1.0); ab = g - cv2.medianBlur(np.clip(g, 0, 255).astype(np.uint8), 21).astype(np.float32); best = None
        komp, nk = ndi.label(ndi.binary_opening(stein, np.ones((9, 9))))
        for name, vz in (("hell", 1.0), ("dunkel", -1.0)):                    # Polaritaet nicht vorgegeben: beide rechnen, die mit den deutlicheren Lagerfugen gewinnt
            r = vz * ab; fuge = np.zeros(stein.shape, bool); guete = 0.0; summe = 0.0; tor_h = 0.0; tor_deck = 0.0; tor_n = 0
            for ki in range(1, nk + 1):                                       # je zusammenhaengendem Steinfeld (Eckstreifen): Schichten = Zeilenprofil, Stossfugen = Spaltenprofil je Schicht
                m = komp == ki
                if m.sum() < 3000: continue
                ys, xs = np.nonzero(m); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; mm = m[y0:y1, x0:x1]; rr = np.where(mm, r[y0:y1, x0:x1], 0.0)
                nrow = mm.sum(1); p = ndi.gaussian_filter1d(rr.sum(1) / np.maximum(nrow, 1), 1.0); p[nrow < 15] = 0
                lager, pr = find_peaks(p, distance=16, prominence=a.schwelle * 0.5 * float(p.std())); guete += float(pr["prominences"].sum()) if len(lager) else 0.0
                grenzen = [0] + list(lager) + [y1 - y0]
                # QUADER-TOR (17.11.2026, kaufhaus_gk: roter Putz und ein blaues Nachbarhaus mit Fensterlaeden wurden zu "Quadern"): find_peaks hat eine RELATIVE Schwelle und findet in jedem Bild Spitzen.
                # Echtes Quaderwerk hat DURCHLAUFENDE Lagerfugen in regelmaessigem Abstand. Je Lagerfuge: Anteil der Feldbreite, auf dem die Zeile (15 cm laengs gemittelt) wirklich ein Grat ist
                # (ueber der Rauschschwelle UND hoeher als 5 cm darueber/darunter) = 'tragend' ab 50 %. Deckung = Anteil der Feldhoehe zwischen benachbarten tragenden Fugen mit Schichthoehe 25-70 cm
                # (erste Fassung 16-70 cm: Gesimsprofile und Fenstersprossen der Kaufhaus-Hauptfassade, Abstaende 17-29 cm, kamen auf 15 %; echte Schichten am Schwabentor liegen bei 30-65 cm).
                rs_ = cv2.blur(rr, (15, 1)); sg_ = 1.48 * float(np.median(np.abs(rr[mm] - np.median(rr[mm])))); th_ = max(1.5, sg_); hk_ = y1 - y0; trag = []
                for l_ in lager:
                    zl_ = rs_[max(l_ - 1, 0):l_ + 2].max(0); gr_ = (zl_ > th_) & (zl_ > rs_[max(l_ - 5, 0)] + 0.5 * th_) & (zl_ > rs_[min(l_ + 5, hk_ - 1)] + 0.5 * th_)
                    if mm[l_].sum() >= 15 and gr_[mm[l_]].mean() >= 0.5: trag.append(l_)
                if os.environ.get("TOR_DEBUG"): print("   TOR", ki, "Feld", x1 - x0, "x", y1 - y0, "cm, Breite Median", int(np.median(nrow[nrow > 0])), "Abstaende", np.diff(trag).tolist())
                tor_h += float((nrow >= 15).sum()); sch_ = [d_ for d_ in np.diff(trag) if 25 <= d_ <= 70]; tor_n += len(sch_); tor_deck += float(sum(sch_))
                for l_ in lager: fuge[y0 + l_ - 1:y0 + l_ + 2, x0:x1] |= mm[l_ - 1:l_ + 2] if l_ >= 1 else False; summe += mm[l_].sum()
                for b0, b1 in zip(grenzen[:-1], grenzen[1:]):
                    if b1 - b0 < 8: continue
                    band = mm[b0 + 2:b1 - 2]; ncol = band.sum(0); q = ndi.gaussian_filter1d(rr[b0 + 2:b1 - 2].sum(0) / np.maximum(ncol, 1), 1.0); q[ncol < 0.6 * max(b1 - b0 - 4, 1)] = 0
                    stoss, _ = find_peaks(q, distance=20, prominence=a.schwelle * 0.6 * float(q.std()) + 1e-6)
                    for s_ in stoss: fuge[y0 + b0:y0 + b1, x0 + max(s_ - 1, 0):x0 + s_ + 2] |= mm[b0:b1, max(s_ - 1, 0):s_ + 2]; summe += b1 - b0
            fuge |= stein & ~ndi.binary_erosion(stein, np.ones((3, 3)), border_value=1) & False
            deck = tor_deck / max(tor_h, 1.0); _p(f"Fugen {name}: {summe / 100:.0f} m, Deutlichkeit der Lagerfugen {guete:.1f}; Quader-Tor: {tor_n} Schichten (25-70 cm) zwischen durchlaufenden Lagerfugen, auf {deck * 100:.0f} % der Feldhoehe")
            if best is None or guete > best[3]: best = (name, fuge, summe, guete, deck, tor_n)
        return daten, grob, putz, stein, best
    if os.environ.get("STEINE_BILDER_NPZ") and a.foto:                    # Diagnose: Wandbilder der einigen Fotos (Hauptfoto + Gegenfotos) fuer Testdaten/Messung
        nd_ = [q_[1] for q_ in rang[:8]] if os.environ.get("STEINE_BILDER_ALLE") and rang else [a.foto] + mehr_fotos
        np.savez_compressed(os.environ["STEINE_BILDER_NPZ"], namen=np.array(nd_), bilder=np.stack([bild if n_ == a.foto and not os.environ.get("STEINE_BILDER_ALLE") else lesen(n_)[1] for n_ in nd_]), c=c, feld=np.array(a.feld),
                            oeffnung=oeff_)
    T = material(bild)
    if T is None: return 2
    daten, grob, putz, stein, best = T
    tor_ok = best[4] >= a.tor and best[5] >= 4 and not streng_fehlt          # ohne bestaetigtes Gegenfoto zaehlt das Einzelfoto-Schichttor nicht (STRENG)
    if a.foto and a.tor > 0 and len(mehr_fotos) >= 2:                  # MEHRHEIT ueber Hauptfoto + einige Gegenfotos (>= 3 Fotos): Quader ja/nein haengt nicht an EINEM Foto
        st_ = [(a.foto[-14:], tor_ok, best[4])]
        for n2 in mehr_fotos:
            T2 = material(lesen(n2)[1], laut=False); ok2 = T2 is not None and T2[4][4] >= a.tor and T2[4][5] >= 4; st_.append((n2[-14:], ok2, T2[4][4] if T2 else 0.0))
        tor_ok, ja = tor_mehrheit([s[1] for s in st_])
        print(f"QUADER-TOR MEHRHEIT ({len(st_)} Fotos): {ja} ja -> {'Quader' if tor_ok else 'kein Quader'};", [f'{n}: {d * 100:.0f} %' for n, _, d in st_])
    elif a.foto and a.tor > 0 and a.streng: print(f'QUADER-TOR: nur {1 + len(mehr_fotos)} Foto(s) mit Urteil - Mehrheit nicht moeglich'); tor_ok = False
    name, fuge, summe = best[:3]
    # 12.12.2026 MEHRFOTO-EINIGKEIT (BL4, Schwabentor Sued w06: Buckelquader ueber dem Torbogen im Foto klar, Schichttor 0 tragende Lagerfugen - ihre Lagerfugen
    # springen +-5..8 cm und die rauhen Stirnflaechen heben die Rauschschwelle; Fotos zweier Standorte lagen 3-4 cm gegeneinander). Je Standort das schaerfste Foto,
    # fein ausgerichtet; Stein, wo >= 3 Fotos dieselben Fugen an derselben Stelle zeigen (gegen die Zufallsnull). Zweiter, unabhaengiger Beleg neben dem Schichttor:
    # ein Ja des Schichttors bleibt (kein Rueckschritt der Waende, die es schon findet), ein Nein wird ueberstimmt, wenn die Fotos einig sind.
    mf = None
    if a.foto and a.tor > 0 and rang and a.einig_max > 0:
        Pm_ = P_.mean(0); gr_ = []
        for q_ in rang:
            if q_[2] < 0.3 or (a.streng and q_[3] > 0.02): continue        # STRENG: nur Fotos <= 2 cm/px an der Wand (wie das Einzelfoto)
            C_ = standort(FE.kamera(os.path.join(mp_, "K-" + q_[1] + ".json"))); j_ = next((i_ for i_, (C1_, _) in enumerate(gr_) if np.linalg.norm(C_ - C1_) <= 0.08 * np.linalg.norm(C1_ - Pm_)), None)
            if j_ is None: gr_.append((C_, [q_[1]]))
            else: gr_[j_][1].append(q_[1])
        bi_ = []; ma_ = []; na_ = []
        for _, ns_ in gr_[:a.einig_max]:
            bs_ = None
            for n_ in ns_[:3]:                                           # schaerfstes Foto des Standorts (verwackelte Serienbilder verwischen die Fugen)
                ok_, b_, _, _ = lesen(n_); m_ = ok_.reshape(U.shape); sv_ = schaerfe(b_, m_)
                if bs_ is None or sv_ > bs_[0]: bs_ = (sv_, n_, b_, m_)
            if bs_ and bs_[3].sum() >= 2000: bi_.append(bs_[2]); ma_.append(bs_[3]); na_.append(bs_[1])
        mf = mehrfoto_urteil(bi_, ma_, c, uneinig=a.uneinig, textur=a.textur); mf["namen"] = na_
        print(f"MEHRFOTO-EINIGKEIT ({len(gr_)} Standorte, {len(na_)} Fotos: {[n_[-14:] for n_ in na_]}): {'Stein' if mf['stein'] else ('nicht entscheidbar' if mf['stein'] is None else 'kein Stein')} - {mf['grund']}")
        if mf["stein"] and not tor_ok: print("QUADER-TOR: Schichttor sagt nein, Mehrfoto-Einigkeit sagt Stein -> Stein (Fugen aus den einigen Fotos)")
        if mf["stein"] is False and tor_ok: print("WARNUNG: Schichttor sagt Quader, Fotos aber nicht einig genug - Schichttor gilt weiter (Altbestand), Mehrfoto-Beleg fehlt")
    if streng_fehlt and not (mf and mf["stein"]): print(streng_fehlt + (f"; Mehrfoto-Einigkeit: {'nicht entscheidbar' if mf['stein'] is None else 'kein Stein'}" if mf else "")); return 3
    if a.tor > 0 and not tor_ok and not (mf and mf["stein"]):     # kein Fugenraster im Bild = kein Quaderwerk (Putz, Holz, Nachbarhaus, Laub): lieber nichts als erfundene Steine
        print(f"QUADER-TOR: kein Fugenraster (Schichten zwischen durchlaufenden Lagerfugen auf {best[4] * 100:.0f} % der Feldhoehe < {a.tor * 100:.0f} % oder nur {best[5]} Schichten < 4)"
              + (f"; Mehrfoto-Einigkeit: {'nicht entscheidbar' if mf['stein'] is None else 'kein Stein'}" if mf else "") + " - keine Steine. Von Hand uebersteuern: --tor 0"); return 5
    quelle_ = dict(steinurteil="schichttor" if tor_ok else ("mehrfoto_einigkeit" if mf and mf["stein"] else "aus (--tor 0)"), fotos=(1 + len(mehr_fotos)) if a.foto else 0)
    if mf and mf["stein"]:                                                # Fugen/Steine im von >= 3 Fotos gesehenen Wandteil aus der Einigkeit; ausserhalb nur, wenn das Schichttor ja sagt
        g_ = mf["gesehen"]; st_mf = (mf["lab"] > 0) | mf["fuge"]
        aussen_ = (stein & ~g_) if tor_ok else np.zeros(stein.shape, bool)
        stein = (aussen_ | (st_mf & daten)); fuge = (fuge & aussen_) | (mf["fuge"] & daten); putz = putz & ~stein
        name = mf["polaritaet"]; summe = float(fuge.sum())
        quelle_.update(steinurteil="mehrfoto_einigkeit", fotos=mf["fotos"], fotonamen=mf["namen"], kappa=mf["kappa"], einig=mf["einig"], zufall=mf["null"], deckung=mf["deckung"],
                       deckung_zufall=mf["deckung_null"], steine_mehrfoto=mf["steine"], schichttor=bool(tor_ok), anteil_einzelfoto=round(float(aussen_.sum() / max(stein.sum(), 1)), 3))
    elif mf: quelle_.update(mehrfoto=dict(stein=mf["stein"], grund=mf["grund"]))
    lab, n = ndi.label(stein & ~fuge); fl = ndi.sum(stein, lab, np.arange(1, n + 1)); klein = np.isin(lab, 1 + np.flatnonzero(fl < 60)); fuge |= klein & stein          # Kruemel < 60 cm2 zur Fuge
    fl = fl[fl >= 60]; dt = ndi.distance_transform_edt(~fuge) * c
    niveau = cv2.GaussianBlur(np.where(stein, grob, 0).astype(np.float32), (0, 0), 30) / np.maximum(cv2.GaussianBlur(stein.astype(np.float32), (0, 0), 30), 1e-3)
    niveau = np.maximum(niveau, niv + 0.02); h = niveau - a.fuge * (1.0 - np.clip(dt / 0.03, 0, 1))
    qinfo = None
    if a.bosse <= 0 and os.environ.get("STEINE_ALT") != "1":
        # 21.11.2026 (Nutzer: Eckquader oben "unruhiges Rauschen an den Kanten, keine klaren Bloecke"; Lauf 1121s): Fuge 3 cm breit/tief = 0,34 mm H0 (nach der 3-cm-Abtastung
        # flacher), dazu ERFUNDENE Bosse 4 cm + Zufallsrauhigkeit und 30-cm-geglaettetes Scan-Niveau -> die Steinflaechen rauschten staerker als die Fugen tief waren.
        # Jetzt WANDBILD = BAUPLAN: je Stein eine ebene Stirnflaeche = Median des Scan-Reliefs im Stein (mindestens Putzniveau + 2 cm), Fugen als druckbare Rillen
        # (quader_raster.quader_relief: Breite >= MINMM x SCALE = 7 cm, Tiefe >= halbe Breite, flacher Grund). STEINE_ALT=1 oder --bosse > 0 = alter Stand.
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from quader_raster import quader_relief
        lab_q, _ = ndi.label(stein & ~fuge); fq = ndi.sum(np.ones(lab_q.shape), lab_q, np.arange(1, lab_q.max() + 1)); lab_q[np.isin(lab_q, 1 + np.flatnonzero(fq < 60))] = 0
        # 16.12.2026 P-S: quader_relief baut Netz-Woelbung nur noch auf ausdruecklichen Wunsch. Hier (Fotostein-Feld z >= 10 m, Eckquader oben) gibt es noch KEINE
        # Fotomessung der Woelbung -> alter Stand bleibt (Netz-Kissen, gegen die OBERSTE REGEL, offen), bis stein_oberflaeche hier misst. =0 -> eben.
        hq, qinfo = quader_relief(np.maximum(grob, niv + 0.02), lab_q, c, gueltig=stein & daten, bossen=os.environ.get("BOSSEN_NETZ_FOTOSTEIN", "1") == "1"); h = np.where(stein, hq, h).astype(np.float32)
    if a.bosse > 0:                                                       # Buckelquader: Kissen je Stein + rauhe Bruchflaeche. ERFUNDEN (Form der einzelnen Bosse ist nicht gemessen), nur Fugenlage und Kontur sind echt
        rng = np.random.default_rng(1); lab2, n2 = ndi.label(stein & ~fuge); je = np.r_[0.0, rng.uniform(0.6, 1.2, n2)][lab2]
        rauh = ndi.gaussian_filter(rng.standard_normal(stein.shape), 3.0); rauh = rauh / (rauh.std() + 1e-9) * 0.008 + ndi.gaussian_filter(rng.standard_normal(stein.shape), 9.0) * 0.12
        h = h + (a.bosse * je * np.sqrt(np.clip(dt / 0.10, 0, 1)) + rauh * np.clip(dt / 0.04, 0, 1)).astype(np.float32)
    aus = np.where(stein, h, np.where(putz, niv if abs(niv) > 1e-6 else 1e-4, grob)).astype(np.float32)
    kq = int(round(a.px / c)); aus2 = cv2.resize(aus, (nu // kq, nz // kq), interpolation=cv2.INTER_AREA)
    Zo = {k_: Z[k_] for k_ in ("a", "t", "n", "ebene_abstand_m") if k_ in Z}; tu, tz = [float(v) for v in Z["trend_je_m"]]
    Zo["ebene_abstand_m"] = float(Z["ebene_abstand_m"]) + tu * (f0 - u0) + tz * (g1 - (z0 + H * rp))      # Ebene des Trends am neuen Ursprung (links oben)
    Zo.update(rel=aus2, u0=f0, z0=g0, px=a.px, trend_je_m=Z["trend_je_m"], putz_niveau_m=niv, fein=np.ones(aus2.shape, bool), fugen_polaritaet=name, fugen_m=summe / 100, steine=len(fl), stein_median_m2=float(np.median(fl)) * c * c if len(fl) else 0.0)
    if qinfo: Zo["quader_relief"] = json.dumps(qinfo)                     # Rillenmass/Stirnflaechen (quader_raster.quader_relief)
    Zo["gestalt_quelle"] = json.dumps(quelle_, ensure_ascii=False)         # 12.12.2026: woher Steinurteil und Fugen kommen (Fotozahl, Einigkeit) wie bei den uebrigen Bauteilen
    Zo["fotos_einig"] = quelle_["fotos"] if quelle_["steinurteil"] == "mehrfoto_einigkeit" else ((1 + len(mehr_fotos)) if a.foto else 0)            # 29.11.2026: aus wie vielen einigen Fotos die Materialzone stammt (Waechter: Bestand aus EINEM Paar = schwacher Beleg)
    np.savez_compressed(a.aus, **Zo)
    lx = np.gradient(aus, c, axis=1); lz = np.gradient(aus, c, axis=0); sh = (np.clip(0.7 - 0.5 * lx + 0.7 * lz, 0, 1) * 255).astype(np.uint8)
    cv2.imwrite(os.path.splitext(a.aus)[0] + ".jpg", np.hstack([bild, cv2.cvtColor(sh, cv2.COLOR_GRAY2BGR)]))
    print(f"{os.path.basename(a.aus)}: Fugen {name}, {summe / 100:.0f} m, {len(fl)} Steine, Median {Zo['stein_median_m2']:.3f} m2, Stein mit Fotodaten {stein.sum() * c * c:.1f} m2, ohne Daten {(~daten & ~putz).sum() * c * c:.1f} m2")


if __name__ == "__main__":
    sys.exit(main())
