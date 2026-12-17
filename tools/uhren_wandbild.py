#!/usr/bin/env python3
"""uhren_wandbild.py - Turmuhren aus dem Wandbild finden und vermessen (21.11.2026, Kettenstufe 'bauplan').

Anlass (Kettenluecke 9, modelle/KETTE_LUECKEN_2026-11-20.md): die Uhr gab es nur im Hand-Generator (schwab_v3_gen Z.141-146, martinstor_v4), der Erkenner kannte keine Klasse dafuer.
Ablauf je Fassade:
  1. ZONE = Erkennerkasten der Klasse 'uhr' (tools/fassade_parsing.py, OWLv2 "a clock"/"a clock face") mit >= --stimmen Stimmen und >= 40 % der Fotos, die die Stelle sehen.
     Der Kasten ist nur Suchfenster (KERNMETHODE: Erkennen = Zone, Gestalt aus dem Wandbild).
  2. MASS = Kreis im feinen Wandbild (fassade_fein, 1 cm): Kantenbild, Kreis-Hough in der Zone (Radius 0,35-0,65 x Kastengroesse); Aussenkreis = Kreis mit der
     staerksten Kantenstuetze; Innenkreis (Ziffernring innen) = staerkster konzentrischer Kreis mit 0,45-0,85 x Aussenradius (Mitte < 6 % R daneben), sonst keiner.
     Stuetze = Anteil der Kreispunkte mit Kante in 2 cm; Tor >= --min_stuetze, sonst verworfen (Name der Ursache im JSON).
  3. BELEG (23.11.2026, 1122p: Heiligenschein im Wandgemaelde als Uhr gebaut) = 12er-Teilung (Ziffern/Striche) im Ring 0,55-0,97 R, zifferblatt_beleg();
     ohne Beleg verworfen. 24.11.2026 (1122x: Uhr f01 fehlte, Mosaik-Naht quer durch den Ziffernring, 1,14 < 1,2; in 1122w kam sie nur durch den Teillauf mit
     anders zusammengesetztem Mosaik): faellt das Mosaik durch, entscheidet die Mehrheit der Einzelfotos mit ganzer Scheibe (beleg_aus_einzelfotos, gleiches Tor je Foto,
     >= 3 Fotos) - das Urteil haengt so nicht mehr davon ab, welche Fotos das Mosaik gerade zusammensetzt. Konzentrische Kreise derselben Stelle (Aussenrand + Ziffernring) -> eine Uhr (dubletten_zusammenfassen).
  4. GESTALT (zifferblatt_aus_fotos, 24.11.2026 neu: Kette baute nur Kleckse) = zeichen_maske je Zone + schaerfstes Foto, bestaetigt durch die Mehrheit; druckbar per Skelett.
  5. VEKTORKONTUR (25.11.2026, Nutzer: Uhr "verrauscht, verpixelt") = die druckbare Maske geglaettet innerhalb der FOTOTOLERANZ (foto_toleranz: Streuung der Raender
     zwischen den Fotos bzw. Kantenunschaerfe des Gestalt-Fotos), subpixel konturiert, vereinfacht (konturen_aus_maske); Guard gegen die Maske (konturen_guard), sonst
     keine Kontur und der Bau nimmt das Hoehenfeld wie bisher. Bau: tools/relief_einsatz.koerper_uhr (senkrecht extrudiert) ueber bauteile.uhren_aus_json.
  6. VEKTOR-BAUKASTEN (29.11.2026, Nutzerentscheid 17:10: Baukasten erlaubt mit Rueckprojektion; Raster-Uhr 1129 zerrissen) = vektor_mass misst aus der Zeichenmaske
     Drehsinn, Ringbaender, Ziffernband, Zifferbreiten/Strichbreite, Zeigerwinkel, Sonne/Mond/Pfeil -> U['vektor']; druck_pruefung (Inseln < 1 mm^2, Stege < 0,8 mm,
     Zeiger in Stuecken) beider Varianten -> U['druck_raster'/'druck_vektor']. Wahl per Foto-F1: tools/uhr_variante.py (Kettenstufe bauplan_uhren_variante).
Verwandt: tools/bauteile.py uhren_aus_json (Bau), tools/relief_einsatz.py (npz -> Koerper), tools/neben_details.py (Detailbild). Vorlaeufer: Hand-Generator schwab_v3
(Wand.zifferblatt, Katalog-Ziffern - nicht in der Kette), gold_maske + Aufweiten um d_min/2 (21.-24.11.). Tests: tests/test_zifferblatt_gestalt.py, tests/test_zifferblatt_vektor.py, tests/test_uhr_einzelfotos.py, tools/test_putz_uhr.py.
Aufruf:  uhren_wandbild.py <objekt.json> <fassade_fein-ordner> --elemente <fassade/elemente.json> [--aus audit/uhren_auto.json]
Ausgabe: {fid: {o, d, n, uhren: [{u, z, d_aussen, d_innen, stuetze_aussen, stuetze_innen, kasten, quelle}], verworfen: [...]}} + Bild <aus>.jpg
rc 0 = mindestens eine Uhr, rc 3 = keine.
"""
import sys, os, json, argparse, numpy as np, cv2
if os.path.dirname(os.path.abspath(__file__)) not in sys.path: sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # python -I: Nachbarmodule (foto_suche, wandbild_daten)


def stuetze(kanten, cx, cy, r, tol=2):
    t = np.linspace(0, 2 * np.pi, max(60, int(2 * np.pi * r / 2)), endpoint=False); x = np.round(cx + r * np.cos(t)).astype(int); y = np.round(cy + r * np.sin(t)).astype(int)
    H, W = kanten.shape; ok = (x >= tol) & (x < W - tol) & (y >= tol) & (y < H - tol)
    if ok.mean() < 0.8: return 0.0
    k = cv2.dilate(kanten, np.ones((2 * tol + 1, 2 * tol + 1), np.uint8)); return float((k[y[ok], x[ok]] > 0).mean())


def zifferblatt_beleg(g, cx, cy, r, f0=0.55, f1=0.97, min_r=25, min_verh=1.2):
    """ZIFFERBLATT-BELEG (23.11.2026, 1122p: goldener Heiligenschein im Wandgemaelde f01 als Uhr gebaut). Ein beliebiger Kreis ist keine Uhr:
    Ziffern/Stundenstriche sitzen in 12er-Teilung im Ring f0..f1 x r. Winkelprofil (mittlere Helligkeit je Winkel im Ring, 720 Winkel) ohne langsamen
    Verlauf (gleitendes Mittel ueber 45 Grad weg: Schlagschatten ueber der halben Scheibe), Fourier-Betrag je Periodenzahl k = 6..60.
    Beleg = staerkste Periode ist ein Vielfaches von 12 (12 Stunden, 60 Minutenstriche) und >= min_verh x staerkste Nicht-12er-Periode.
    Schwabentor 1122p (feines Wandbild): Uhr f00 2,87, Uhr f01 (halb im Schatten) 1,63; Heiligenschein 0,64 (staerkste k=2-11), Innenring-Dublette 0,25.
    g = Grauwertbild, cx/cy/r in Pixeln. Rueckgabe dict(ok, k, verh, grund)."""
    if r < min_r: return dict(ok=False, k=None, verh=0.0, grund=f"Scheibe nur {r:.0f} px Radius im Wandbild (< {min_r}), 12er-Teilung nicht pruefbar")
    na, nr = 720, 24; t = np.linspace(0, 2 * np.pi, na, endpoint=False); rr = np.linspace(f0, f1, nr) * r
    X = (cx + np.outer(rr, np.cos(t))).astype(np.float32); Y = (cy - np.outer(rr, np.sin(t))).astype(np.float32)
    q = cv2.remap(g.astype(np.float32), X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).mean(0)
    w = na // 8; q = q - np.convolve(np.r_[q[-w:], q, q[:w]], np.ones(w) / w, "same")[w:-w]
    A = np.abs(np.fft.rfft(q)); ks = np.arange(6, 61); a_ = A[ks]; zw = ks % 12 == 0
    k_max = int(ks[np.argmax(a_)]); verh = float(a_[zw].max() / max(a_[~zw].max(), 1e-9))
    ok = k_max % 12 == 0 and verh >= min_verh
    return dict(ok=bool(ok), k=k_max, verh=round(verh, 2), grund="" if ok else f"kein Zifferblatt: 12er-Teilung im Ring nur {verh:.2f} x staerkste Fremdperiode (staerkste Periode k={k_max}, Tor >= {min_verh} und k=12/24/../60)")


def dubletten_zusammenfassen(uhren, tol=0.25):
    """Konzentrische Kreise derselben Uhr (Aussenrand + Ziffernring als zwei Erkennerkaesten, 1122p f01: d 5,05 und 3,33 m, Mitten 3 cm auseinander) -> eine Uhr.
    Gleiche Stelle = Mittenabstand < tol x Radius der groesseren. Die groessere bleibt; passt die kleinere als Innenring (0,45-0,85 x) und fehlt d_innen, wird sie das.
    Rueckgabe (bleibt, weg) - weg mit Grund."""
    bleibt, weg = [], []
    for U in sorted(uhren, key=lambda U: -U["d_aussen"]):
        gross = next((V for V in bleibt if np.hypot(U["u"] - V["u"], U["z"] - V["z"]) < tol * 0.5 * V["d_aussen"]), None)
        if gross is None: bleibt.append(U); continue
        f_ = U["d_aussen"] / gross["d_aussen"]
        if not gross.get("d_innen") and 0.45 <= f_ <= 0.85: gross["d_innen"] = U["d_aussen"]; gross["d_innen_quelle"] = "konzentrische Dublette (zweiter Erkennerkasten)"
        weg.append(dict(kasten=U.get("kasten"), grund=f"Dublette: konzentrisch zur Uhr u {gross['u']:.2f} z {gross['z']:.2f} (Abstand {np.hypot(U['u'] - gross['u'], U['z'] - gross['z']):.2f} m, d {U['d_aussen']:.2f} von {gross['d_aussen']:.2f} m)"))
    return [U for U in uhren if any(U is V for V in bleibt)], weg                  # Reihenfolge wie Eingabe


def gold_maske(bgr):
    """Vergoldete Teile (Ziffern, Randwulst, Zeiger): Farbton gelb/ocker, gesaettigt, hell (HSV, OpenCV-Skala). Schwabentor f00: 8-13 % der Scheibe."""
    h, s, v = [x.astype(int) for x in cv2.split(cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV))]
    return (h >= 12) & (h <= 35) & (s >= 70) & (v >= 90)


def zeichen_maske(bgr, rr, ri, ra, rand=0.03, gueltig=None):
    """ZEICHEN des Zifferblatts (Ziffern, Striche, Raender, Zeiger) je Zone (Ziffernring ri..ra, Innenfeld < ri) als MINDERHEIT gegen den Zonengrund (24.11.2026).
    Anlass (Kette: Uhr nur verwaschene Kleckse): gold_maske (Farbton gelb, Saettigung >= 70) traf an der Schwabentor-Uhr nur die SAEUME der Ziffern (Schaerfungssaum
    im Foto); das Innere der Striche ist blass-hell (Saettigung < 40) und die Zeigerschaefte fehlten ganz - druckbar machte aus den Doppelsaeumen Kleckse.
    Jetzt Helligkeit (V) je Zone: Grund = Median; Zeichen = weiter als die halbe Ausreisserspanne (p99,5 bzw. p0,5) vom Grund weg, mindestens 25 Grauwerte;
    Polaritaet = die Seite mit mehr solchen Pixeln (helle Ziffern auf dunklem Grund wie Schwabentor, oder dunkle auf hellem). Keine Farbannahme.
    gueltig: vom Foto belegte Pixel (Teilfotos: schwarzer Rand zaehlt nicht zum Grund). Rueckgabe bool-Maske (nur in der Scheibe)."""
    v = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[..., 2].astype(np.float32); m = np.zeros(v.shape, bool); g_ok = np.ones(v.shape, bool) if gueltig is None else gueltig
    # Zonen ohne 3-cm-Saum an den Kreisen (rand): dort liegt der Uebergang Ring/Feld im Foto - im Feld zaehlten die dunklen Saumpixel mehr als ein duenner heller
    # Zeiger und kehrten die Polaritaet um (Test: Zeiger fehlte). Die Kreise selbst baut der Wulst an den gemessenen Kreisen.
    for zone in ((rr >= ri + rand) & (rr <= ra - rand), rr <= ri - rand):
        zone = zone & g_ok
        if zone.sum() < 50: continue
        w = v[zone]; med = float(np.median(w)); hi = float(np.percentile(w, 99.5)) - med; lo = med - float(np.percentile(w, 0.5))
        hell = zone & (v > med + max(25.0, 0.5 * hi)); dunkel = zone & (v < med - max(25.0, 0.5 * lo))
        m |= hell if hell.sum() >= dunkel.sum() else dunkel                 # Polaritaet = die Seite mit mehr Zeichen (ein duenner Zeiger allein ist < 1 % des Feldes)
    return m


def skelett(maske):
    """Morphologische Mittellinie (Lantuejoul: Vereinigung von erode^k(M) - open(erode^k(M))), nur numpy/cv2. Fuer druckbar: duenne Striche auf ihre Mittellinie."""
    E = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3)); m = maske.astype(np.uint8); s = np.zeros_like(m)
    while m.any():
        e = cv2.erode(m, E); s |= m & ~cv2.dilate(e, E) & 1; m = e
    return s.astype(bool)


def druckbar(maske, px, d_min=0.8 * 87 / 1000.0):
    """Mindestmass im Druck: Striche duenner als d_min (m, Standard 0,8 mm bei 1:87 = 7 cm) auf d_min verbreitern (Oeffnung mit d_min trennt duenn/dick,
    duenne Teile um d_min/2 je Seite aufgeweitet), Flecken < d_min^2 weg. Keine Form erfunden: nur vorhandene Striche werden dicker."""
    n0, lab0, st0, _ = cv2.connectedComponentsWithStats(maske.astype(np.uint8), connectivity=8)      # Einzelflecken (Glanzpunkte) vor dem Aufweiten weg
    maske = maske & ~np.isin(lab0, np.flatnonzero(st0[1:, cv2.CC_STAT_AREA] * px * px < 0.25 * d_min * d_min) + 1)
    k = max(3, int(np.ceil(d_min / px)) | 1); E = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)); m8 = maske.astype(np.uint8)
    dick = cv2.morphologyEx(m8, cv2.MORPH_OPEN, E).astype(bool); duenn = maske & ~dick
    # 24.11.2026 (Nutzer: "wir hatten schon mal einen viel besseren Stand", Uhr in der Kette nur verwaschene Kleckse): bisher wurde jeder duenne Strich um d_min/2 JE SEITE
    # aufgeweitet (5-cm-Ziffernstrich -> 12 cm), die Luecken zwischen den Strichen der Ziffern (5-8 cm) liefen zu, VIII/XII wurden ein Klecks. Jetzt: Mittellinie
    # (Skelett) der duennen Teile auf genau d_min Breite aufweiten (Abstand zur Mittellinie <= d_min/2) und mit dem Original vereinen - der Strich wird so breit
    # wie noetig, nicht breiter; die Luecken bleiben offen.
    sk = skelett(duenn); dt = cv2.distanceTransform((~sk).astype(np.uint8), cv2.DIST_L2, 5) if sk.any() else None
    rk = int(np.ceil(0.5 * (d_min / px - 1.0) - 1e-9))                     # (2 rk + 1) Zellen >= d_min
    m = dick | duenn | ((dt <= rk + 1e-6) if dt is not None else False)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    weg = np.flatnonzero(st[1:, cv2.CC_STAT_AREA] * px * px < d_min * d_min) + 1
    return m & ~np.isin(lab, weg)


def kanten_unschaerfe(bild, maske, zone):
    """KANTENUNSCHAERFE eines Fotos in Pixeln (sigma der Kantenverwaschung, 25.11.2026): an den Randpixeln der Zeichenmaske in der Zone ist der hoechste
    Helligkeitsgradient eines gauss-verwaschenen Sprungs der Hoehe C gleich C / (sigma sqrt(2 pi)); C = Median Zeichen - Median Grund in der Zone.
    Median ueber alle Randpixel. Rueckgabe sigma (px) oder None (zu wenig Rand/Kontrast)."""
    v = cv2.cvtColor(bild, cv2.COLOR_BGR2HSV)[..., 2].astype(np.float32); m8 = (maske & zone).astype(np.uint8)
    e = (m8 - cv2.erode(m8, np.ones((3, 3), np.uint8))).astype(bool) & zone
    if e.sum() < 50 or (zone & ~maske).sum() < 50: return None
    C = abs(float(np.median(v[maske & zone])) - float(np.median(v[zone & ~maske])))
    if C < 25: return None
    G = cv2.dilate(np.hypot(cv2.Sobel(v, cv2.CV_32F, 1, 0) / 8, cv2.Sobel(v, cv2.CV_32F, 0, 1) / 8), np.ones((3, 3), np.uint8))
    return float(np.median(C / (np.sqrt(2 * np.pi) * np.maximum(G[e], 1e-3))))


def foto_toleranz(K, rr, ri, inn, px, d_min=0.8 * 87 / 1000.0):
    """FOTOTOLERANZ der Zeichenraender (25.11.2026, Vektorkontur) = was die Fotos am Rand NICHT mehr belegen, das groessere von
    (a) STREUUNG: je Foto k (ohne das Gestalt-Foto K[0]) mittlerer Abstand (je Pixel hoechstens d_min) seiner Randpixel zum naechsten Randpixel von K[0], nur im FESTEN
        Ziffernring (r >= ri: Zeiger wandern zwischen den Fotos) und nur wo beide Fotos die Stelle zeigen; Median ueber die Fotos;
    (b) AUFLOESUNG: Halbwertsbreite (2,35 sigma) der Kantenverwaschung im Gestalt-Foto (kanten_unschaerfe) - Zacken kleiner als die Verwaschung sind nicht belegt.
    Untergrenze Rasterzelle px, Obergrenze d_min/2 (sonst wuerde die Glaettung druckbare Striche verschlucken). Rueckgabe (tol m, dict mit Einzelwerten)."""
    E3 = np.ones((3, 3), np.uint8)
    def rand(m): m8 = m.astype(np.uint8); return (m8 - cv2.erode(m8, E3)).astype(bool)
    r0 = K[0]["gold"] & (rr >= ri) & inn; e0 = rand(r0); d = []
    if e0.sum() >= 50:
        dt0 = cv2.distanceTransform((~e0).astype(np.uint8), cv2.DIST_L2, 5)
        for k in K[1:]:
            mk = k["gold"] & k["deckung"] & K[0]["deckung"] & (rr >= ri) & inn; ek = rand(mk) & cv2.erode(K[0]["deckung"].astype(np.uint8), E3).astype(bool)
            if ek.sum() >= 50: d.append(float(np.mean(np.minimum(dt0[ek], d_min / px))) * px)      # mittlerer Randabstand; Raender ohne Gegenstueck zaehlen hoechstens d_min
    st = float(np.median(d)) if d else 0.0
    sg = kanten_unschaerfe(K[0]["bild"], K[0]["gold"], (rr >= ri) & inn & K[0]["deckung"]); fw = float(2.35 * sg * px) if sg else 0.0
    tol = float(np.clip(max(st, fw, px), px, 0.5 * d_min))
    return tol, dict(streuung_m=round(st, 4), streuung_je_foto_m=[round(float(x), 4) for x in d], unschaerfe_fwhm_m=round(fw, 4))


def konturen_aus_maske(maske, px, tol, f=4, min_flaeche=None):
    """VEKTORKONTUR statt Pixelstufen (25.11.2026, Nutzer: Uhr "verrauscht, ein bisschen verpixelt"). maske = Zeichen im Raster px (Mitte der Scheibe = Rastermitte).
    1. Glaetten: Gauss mit sigma = tol/2 auf der 0/1-Maske (Randrauschen kleiner als die Fototoleranz verschwindet, Striche >= 1,4 sigma bleiben in voller Breite).
    2. Subpixel: Feld f-fach (linear) vergroessert, Isolinie 0,5 (Konturen auf px/f genau statt Zellstufen).
    3. Vereinfachen (Douglas-Peucker) mit eps = tol/4 - die Kontur weicht hoechstens um einen Bruchteil der Fototoleranz von der geglaetteten ab.
    Rueckgabe: Liste von Polygonen (n x 2, m; x nach +u, y nach +z, Ursprung Scheibenmitte); Loecher sind eigene Polygone (Fuellregel gerade/ungerade)."""
    N = maske.shape[0]; S = 0.5 * N * px; sig = max(0.5 * tol / px, 0.5)
    g = cv2.GaussianBlur(maske.astype(np.float32), (0, 0), sig)
    G = cv2.resize(g, (N * f, N * f), interpolation=cv2.INTER_LINEAR)
    cs, _ = cv2.findContours((G >= 0.5).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    eps = max(0.25 * tol / px * f, 0.5); min_fl = (min_flaeche if min_flaeche is not None else (0.25 * tol) ** 2) / (px / f) ** 2; P = []
    for c in cs:
        if abs(cv2.contourArea(c)) < min_fl: continue
        a = cv2.approxPolyDP(c, eps, True).reshape(-1, 2).astype(np.float64)
        if len(a) < 3: continue
        x = (a[:, 0] + 0.5) * px / f - S; y = S - (a[:, 1] + 0.5) * px / f; P.append(np.c_[x, y])
    return P


def konturen_raster(P, N, px, f=4):
    """Polygone (wie konturen_aus_maske) zurueck ins Raster N x N der Zellgroesse px (gerade/ungerade Fuellung, f-fach ueberabgetastet, Flaechenmittel >= 0,5)."""
    S = 0.5 * N * px; B = np.zeros((N * f, N * f), np.uint8)
    if P:
        pts = [np.round(np.c_[(p[:, 0] + S) / px * f - 0.5, (S - p[:, 1]) / px * f - 0.5] * 16).astype(np.int32) for p in P]
        B = np.zeros((N * f, N * f), np.int32)
        for q in pts:                                                      # gerade/ungerade: jede Flaeche XOR (Loch in Ziffer = zweimal gefuellt)
            T = np.zeros((N * f, N * f), np.uint8); cv2.fillPoly(T, [q], 1, lineType=cv2.LINE_8, shift=4); B ^= T
        B = B.astype(np.uint8)
    return cv2.resize(B.astype(np.float32), (N, N), interpolation=cv2.INTER_AREA) >= 0.5


def konturen_guard(P, maske, px, d_min=0.8 * 87 / 1000.0, min_iou=0.85):
    """GUARD der Vektorkontur gegen die Rastermaske (Fallback: bisheriger Rasterweg). Verletzt, wenn
    (a) Flaechendeckung IoU < min_iou (Kontur hat die Gestalt veraendert), (b) ein Zeichen der Maske (Teil >= d_min^2) zu < 50 % gedeckt ist (verschluckt),
    (c) die Kontur NEUE Teile (>= d_min^2) ausserhalb der Maske hat (erfunden), (d) sie weniger druckbar ist als die Maske: Anteil der Flaeche, die eine Oeffnung
    mit 0,9 d_min uebersteht, mehr als 5 Prozentpunkte unter dem der Maske. Rueckgabe dict(ok, iou, druck_vektor, druck_raster, grund)."""
    N = maske.shape[0]; V = konturen_raster(P, N, px); M_ = maske.astype(bool)
    iou = float((V & M_).sum() / max((V | M_).sum(), 1)); gr = []
    if iou < min_iou: gr.append(f"Deckung IoU {iou:.2f} < {min_iou}")
    n, lab, st, _ = cv2.connectedComponentsWithStats(M_.astype(np.uint8), connectivity=8)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] * px * px >= d_min * d_min and V[lab == i].mean() < 0.5: gr.append(f"Zeichen bei Zelle {st[i, :2].tolist()} verschluckt"); break
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(V.astype(np.uint8), connectivity=8)
    for i in range(1, n2):
        if st2[i, cv2.CC_STAT_AREA] * px * px >= d_min * d_min and M_[lab2 == i].mean() < 0.5: gr.append(f"neues Teil bei Zelle {st2[i, :2].tolist()}"); break
    k = max(3, int(round(0.9 * d_min / px)) | 1); E = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    dr = lambda m: float(cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, E).sum() / max(m.sum(), 1))
    dv, dm = dr(V), dr(M_)
    if dv < dm - 0.05: gr.append(f"weniger druckbar ({dv * 100:.0f} % statt {dm * 100:.0f} % uebersteht 0,9 d_min)")
    return dict(ok=not gr, iou=round(iou, 3), druck_vektor=round(dv, 3), druck_raster=round(dm, 3), grund="; ".join(gr))


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# VEKTOR-BAUKASTEN (29.11.2026, Nutzerentscheid 17:10: "Baukasten ist erlaubt ... wenn wir das 3D-Modell ins Kantenmodell rueckprojizieren und es gut passt").
# Anlass: das Zifferblatt aus der Zeichenmaske (zifferblatt_aus_fotos -> relief_einsatz.koerper_uhr) ist zerrissen (Stand 1129 032940, neben_detail_uhr_f00.jpg):
# Haarstriche, Kruemel, Zeiger in Stuecken. Gemessen aus den Fotos bleiben Lage, Kreise, Ringbaender, Ziffernband, Zifferbreiten, Strichbreite, Zeigerwinkel,
# Sonne/Mond/Pfeil; nur die Glyphenform (I/V/X als Striche) ist Baukasten. Die Kette waehlt Raster oder Vektor per Rueckprojektion (tools/uhr_variante.py).
UHR_INSEL_MM2 = 1.0          # Druck: erhabenes Teil kleiner als 1 mm^2 (im Massstab) = Insel = ROT (Nutzerauftrag 29.11.)
UHR_STEG_ANTEIL = 0.02       # Druck: Flaechenanteil, der eine Oeffnung mit 0,9 d_min nicht uebersteht (Stege < 0,8 mm), ab dem die Uhr ROT ist


def gold_aus_npz(Z):
    """Zeichenmaske (bool, Raster px, Mitte = Rastermitte) aus einem Zifferblatt-npz von zifferblatt_aus_fotos: Relief hoeher als Grund + hoch/2.
    Rueckgabe (G, px, X, Y, rr, ra, ri) mit X nach +u, Y nach +z (m, um die Scheibenmitte)."""
    rel = Z["rel"]; px = float(Z["px"]); N = rel.shape[0]; S = 0.5 * N * px; ra, ri = 0.5 * float(Z["d_aussen"]), 0.5 * float(Z["d_innen"])
    g = (np.arange(N) + 0.5) * px - S; X, Y = np.meshgrid(g, -g); rr = np.hypot(X, Y)
    wr = float(Z["w_ring"]) if "w_ring" in Z.files else 0.10; wf = float(Z["w_feld"]) if "w_feld" in Z.files else 0.06; ho = float(Z["hoch"]) if "hoch" in Z.files else 0.07
    G = (rel > np.where(rr > ri, wr, wf) + 0.5 * ho) & (rr <= ra)
    return G, px, X, Y, rr, ra, ri


def vektor_mass(npz, d_min=0.8 * 87 / 1000.0):
    """MASSE FUER DEN VEKTOR-BAUKASTEN aus der Zeichenmaske des Zifferblatts (Fotos: schaerfstes Foto + Mehrheit, zifferblatt_aus_fotos). Alles gemessen, je Wert Quelle:
    richtung  +1/-1: laufen die Ziffern im Uhrzeigersinn, wenn +u nach rechts zeigt? Korrelation der Zeichenmasse je 30-Grad-Sektor mit der Strichzahl I..XII (IIII, VIII
              dicht, I, X duenn) fuer beide Drehsinne - die Wand kann im Wandbild gespiegelt liegen.
    band      Ziffernband r_g0..r_g1 = wo das radiale Zeichenprofil unter (Plateau + 1)/2 faellt (innen/aussen davon: Randwulst); rand_aussen = ra - r_g1, rand_innen = r_g0 - ri.
    ziffer    Zifferhoehe = Median der radialen Ausdehnung (p2..p98) je Sektor; Zifferbreiten je Sektor (tangential, p2..p98) -> kleinste Quadrate fuer
              Strichbreite b, V/X-Breite wv, Abstand s (Breite = nI b + nVX wv + (k-1) s).
    zeiger    Sonne = dickste Stelle im Innenfeld (Abstandstransformation, r > 0,4 ri) -> Stundenzeigerwinkel + Sonnenradius; Strahlen = staerkste Periode 6..16 des
              Zeichenprofils auf dem Kreis 1,4 r_sonne um die Sonne; Minutenzeiger = staerkster Winkel ausserhalb der Stundenachse, Pfeilende = Ende mit mehr Masse
              (0,55..0,98 ri); Reichweiten = p98-Radius je Ende; Mond = Masse um die Gegenrichtung der Sonne nach Oeffnung (Zeigerschaft weg), Hoehlung = Seite mit weniger Masse;
              Nabe = dickste Stelle r < 0,3 ri; Schaftbreite = Median 2 x Abstandstransformation auf dem Minutenzeiger 0,35..0,6 ri.
    Winkel = Uhrwinkel im Uhrzeigersinn ab 12 IM ANSICHTSRAHMEN (x = richtung * u). Rueckgabe dict (JSON-faehig) oder None (keine Zeichen).
    29.11.2026 abends (Nutzer am V3-Druck: "Zeiger viel kleiner, ueberlappen das Blatt nicht mehr; roemische Zahlen viel zu klein"): Ziffernenden laufen bis an den
    Randwulst, wenn die Ziffer ihn beruehrt (vorher schnitt der Kreisausschluss die Enden ab); Pfeilspitze wird ueber den Innenring in den Ziffernring verfolgt
    (vorher Suche nur r < 0,98 ri); Sonnenkoerper = groesster Radius mit >= 75 % Umfangsdeckung (vorher Inkreis der ausgefransten Maske). Laengen/Groessen dann als
    PUNKTE je gutem Foto (punkte_mass, Median/MAD), Winkel aus dem Gestaltfoto (Zeiger bewegen sich zwischen den Fotos, ihre Laengen nicht)."""
    Z = np.load(npz) if isinstance(npz, str) else npz; G, px, X, Y, rr, ra, ri = gold_aus_npz(Z)
    V = _mass_maske(G, px, X, Y, rr, ra, ri, d_min)
    if V is not None and "fotos_gold" in Z.files:
        V["punkte"] = punkte_mass(Z, V, d_min)
    return V


UHR_STERN_MIN_SNR = 3.0        # Nabenstern: staerkste Periode muss > so viel x Median-Spektrum sein (sonst keine Zackenzahl)
UHR_STERN_SPERR_MAX = 0.5      # Nabenstern: hoechstens dieser Anteil des Umfangs darf durch Zeiger/Strahlen gesperrt sein
UHR_STERN_ROH_PX = 0.005       # Nabenstern aus Rohfotos: Raster der Einzelfoto-Orthos der Uhrenmitte (m); Fotos liefern 0,55..1,5 cm/px (Schwabentor 16.12.)
UHR_STERN_ROH_FOTOPX_MAX = 0.015   # Nabenstern aus Rohfotos: nur Fotos mit hoechstens so viel m je Fotopixel an der Uhrenmitte (8 Zacken bei r 0,18 m = >= 9 px je Zacke)
UHR_STERN_ABSTAND_MIN = 6      # Zaehlung per Zackenabstand: mindestens so viele Abstaende benachbarter Zacken (nach Trimmen)
UHR_STERN_ABSTAND_MAD = 0.12   # ... und deren MAD hoechstens dieser Anteil des Abstands (sonst keine Zackenzahl; 12 Strahlen: 3,6 Grad)
UHR_STERN_ROH_FOTOS_MAX = 40   # Nabenstern aus Rohfotos: hoechstens so viele Fotos (feinste zuerst; Rechenzeit)


def stern_polar(G, px, sg, c0=(0.0, 0.0), such_r=0.3, d_min=0.8 * 87 / 1000.0, sperr_w=(), r_nabe_min=None, k_max=16, gueltig=None, mitte_fein=False, zaehlung="spektrum"):
    """NABENSTERN AUS EINER ZEICHENMASKE (16.12.2026 P-N Teil 2). G bool (N x N, Raster px, Mitte = Rastermitte, Spalte = (sg * x + N px / 2) / px - 0,5,
    x im Ansichtsrahmen = sg * u). KLASSE der Uneinigkeit 5..12 Zacken (Uhr f00, 11 Fotos): das Polarprofil lief um die SCHEIBENMITTE, der Stern sitzt aber vor
    dem Zifferblatt auf der Zeigerachse und liegt in jedem Einzelfoto-Ortho (Ebene = Zifferblatt) per Parallaxe 0,1..0,25 m daneben (alle Fotos von unten: f00
    im Mittel +0,04 / +0,12 m) - der Kreis um die falsche Mitte schneidet Zacken schraeg und Zeiger mit. Jetzt: Mitte = dickste Stelle (Abstandstransformation)
    innerhalb such_r um c0, Polarprofil um DIESE Mitte. Gesperrt: Winkel, unter denen ausserhalb der Zacken (2,6..3,4 x Nabenradius) Masse liegt (Zeiger,
    Kabel) +- 6 Grad, und sperr_w (+- 10 Grad). Spitzenradius = erster Radius mit Deckung < 3 % (frei); Zackenzahl/Phase = staerkste Periode 4..16 der
    gemittelten Spektren in der Zackenzone, nur wenn > UHR_STERN_MIN_SNR x Median. Rueckgabe dict(n, r_spitze, r_nabe, phase, snr, mitte, sperr) oder None.
    k_max: groesste gepruefte Zackenzahl (Nabe 16; Sonne am Stundenzeiger UHR_SONNE_K_MAX). fuss_b = Zackenbreite am Koerper (r_nabe), spitze_b an der Spitze.
    gueltig (bool wie G, optional): ausserhalb ungemessen (z. B. Innenring der Scheibe weggeschnitten) - Winkel, deren Strahl bis 3,4 x Nabenradius dort hinein
    laeuft, sind gesperrt (statt das ganze Profil zu verwerfen).
    mitte_fein: Mitte per Kamm-Suche nachfuehren (Gitter +-0,12 x Nabenradius, zwei Stufen): die Mitte mit dem hoechsten R2 einer Zackenperiode; die dickste
    Stelle liegt neben der Mitte, wenn die Scheibe einseitig dunkel ist (Schattenseite, Gesicht) - dann laufen die Zacken ungleich schnell durchs Profil (Sonne).
    zaehlung 'abstand' (Sonne): Zackenzahl = 360 / Zackenabstand (getrimmter Median benachbarter Maxima auf freien Boegen, um die per Kamm-Suche gefundene
    Mitte), nur wenn >= UHR_STERN_ABSTAND_MIN Abstaende mit MAD <= UHR_STERN_ABSTAND_MAD x Abstand UND die Umlauf-Zaehlung (Zacken auf geschlossenen Kreisen)
    dieselbe Zahl gibt; 'spektrum' (Nabe, bisher): staerkste Periode - sie loest auf einem halb gesperrten Umfang nur +-1..2 Zacken auf (Sonne f00: 4..14)."""
    N = G.shape[0]; dt = cv2.distanceTransform(G.astype(np.uint8), cv2.DIST_L2, 5) * px
    g = (np.arange(N) + 0.5) * px - 0.5 * N * px; Xa, Ya = np.meshgrid(sg * g, -g)                 # Ansichtsrahmen
    such = np.hypot(Xa - c0[0], Ya - c0[1]) <= such_r; d_ = np.where(such, dt, 0); j = np.unravel_index(np.argmax(d_), d_.shape); rn = float(d_[j])
    if rn < max(d_min, r_nabe_min or 0.0): return None
    cx, cy = float(Xa[j]), float(Ya[j]); ph = np.linspace(0, 2 * np.pi, 720, endpoint=False); t_ = np.degrees(ph)
    def kreis(rho, c=None):
        cx_, cy_ = (cx, cy) if c is None else c
        qx = np.round((sg * (cx_ + rho * np.sin(ph)) + 0.5 * N * px) / px - 0.5).astype(int); qy = np.round((0.5 * N * px - (cy_ + rho * np.cos(ph))) / px - 0.5).astype(int)
        ok = (qx >= 0) & (qx < N) & (qy >= 0) & (qy < N); v = np.full(len(ph), np.nan); v[ok] = G[qy[ok], qx[ok]]
        if gueltig is not None: v[ok] = np.where(gueltig[qy[ok], qx[ok]], v[ok], np.nan)
        return v
    aussen = np.array([kreis(r_) for r_ in np.linspace(2.6 * rn, 3.4 * rn, 5)])
    if gueltig is None and np.isnan(aussen).any(): return None                  # Stern + Sperrzone nicht ganz im Raster
    n_a = np.isfinite(aussen).sum(0); sperr0 = (n_a > 0) & (np.nan_to_num(aussen).sum(0) >= 0.5 * np.maximum(n_a, 1))   # Masse ausserhalb der Zacken (Zeiger)
    for w_ in sperr_w: sperr0 |= np.abs((t_ - w_ + 180) % 360 - 180) < 10.0
    k6 = int(round(6.0 / (360.0 / len(ph))))
    def breit(m): return np.convolve(np.r_[m[-k6:], m, m[:k6]].astype(float), np.ones(2 * k6 + 1), "valid") > 0
    def spitze(frei):
        rt = rn
        for rho in np.arange(rn + px, 2.6 * rn, 0.5 * px):
            if not (np.nanmean(kreis(rho)[frei]) >= 0.03): break
            rt = float(rho)
        return rt
    sperr = breit(sperr0)
    if gueltig is not None:                                                    # Zackenzone ungemessen: nur bis zu den Spitzen (nicht bis 2,6 x Nabe)
        rt0 = spitze(~sperr); sperr = breit(sperr0 | np.isnan(np.array([kreis(r_) for r_ in np.arange(rn, rt0 + 2 * px, px)])).any(0))
    if sperr.mean() > UHR_STERN_SPERR_MAX: return None
    frei = ~sperr; rt = spitze(frei)
    if mitte_fein and frei.sum() >= 0.3 * len(ph) and rt > rn + d_min:
        # Kamm-Suche der Mitte: die Mitte, um die die Zacken am GLEICHMAESSIGSTEN laufen (hoechster erklaerter Anteil R2 einer Periode k auf den freien
        # Winkeln der Zackenzone). Eine um 2..5 cm falsche Mitte (dickste Stelle neben der Mitte: Schattenseite, Gesicht) staucht die Zacken auf der einen
        # und dehnt sie auf der anderen Seite - bei halb gesperrtem Umfang las die Sonne f00 so 11..15 statt einer Zahl.
        rz0 = np.linspace(rn + 0.3 * (rt - rn), rt - 0.2 * (rt - rn), 4); pf0 = ph[frei]; kk = np.arange(4, int(k_max) + 1)
        Ak = [np.c_[np.cos(k * pf0), np.sin(k * pf0)] for k in kk]; Pk = [np.linalg.pinv(A) for A in Ak]
        def guete(c):
            r2 = np.zeros(len(kk))
            for rho in rz0:
                y = kreis(rho, c)[frei]; y = np.where(np.isfinite(y), y, np.nan); y = np.nan_to_num(y - np.nanmean(y)) if np.isfinite(y).any() else np.zeros_like(y); v0 = float(y @ y)
                if v0 <= 0: continue
                r2 += np.array([1.0 - float(((y - A @ (P @ y)) ** 2).sum()) / v0 for A, P in zip(Ak, Pk)])
            return float(r2.max())
        best = (guete((cx, cy)), cx, cy); st_ = max(px, 0.04 * rn)
        for st in (st_, 0.33 * st_):
            bx, by = best[1], best[2]
            for dx in np.arange(-3, 4) * st:
                for dy in np.arange(-3, 4) * st:
                    if dx == 0 and dy == 0: continue
                    q = guete((bx + dx, by + dy))
                    if q > best[0]: best = (q, bx + dx, by + dy)
        cx, cy = best[1], best[2]; rt = spitze(frei)
    erg = dict(n=0, r_spitze=round(rt, 4), r_nabe=round(rn, 4), phase=None, snr=0.0, mitte=[round(cx, 3), round(cy, 3)], sperr=round(float(sperr.mean()), 3))
    if rt <= rn + d_min: return erg
    # Periode per Ausgleich NUR auf den freien Winkeln (a + B cos k phi + C sin k phi je Kreis, erklaerter Anteil R2): die FFT mit Mittelwert in den gesperrten
    # Boegen verschmierte das Spektrum (Fenster) - f00 Fotos 9/12 lasen 9 statt 8 Zacken, sobald die Zeigerkegel gesperrt waren.
    # Kreise in der ZACKENZONE nach Deckung (0,2..0,7 der freien Winkel), nicht relativ zum Nabenradius: liegt ein Zeiger auf dem Sternkoerper, ist die dickste
    # Stelle kleiner (f00 Foto 2: 0,08 statt 0,12 m) und die relativen Kreise lagen im vollen Koerper.
    rz = np.arange(rn, rt + 0.5 * px, 0.5 * px); dz = np.array([np.nanmean(kreis(r_)[frei]) for r_ in rz]); rz = rz[(dz >= 0.2) & (dz <= 0.7)]
    rz = rz[np.linspace(0, len(rz) - 1, 5).round().astype(int)] if len(rz) >= 2 else np.linspace(rn + 0.25 * (rt - rn), rt - 0.15 * (rt - rn), 5)
    k_ = np.arange(4, int(k_max) + 1); R2 = np.zeros(len(k_)); BC = np.zeros((len(k_), 2)); pf = ph[frei]
    for rho in rz:
        p_ = kreis(rho)[frei]; ok = np.isfinite(p_); y = p_[ok] - p_[ok].mean(); v0 = float(y @ y)
        if v0 <= 0: continue
        for i_, k in enumerate(k_):
            A_ = np.c_[np.cos(k * pf[ok]), np.sin(k * pf[ok])]; x_, *_ = np.linalg.lstsq(A_, y, rcond=None); R2[i_] += 1.0 - float(((y - A_ @ x_) ** 2).sum()) / v0; BC[i_] += x_
    R2 /= len(rz); i_ = int(np.argmax(R2)); jn = int(k_[i_]); snr = float(R2[i_] / max(np.median(R2), 1e-9))
    # Zaehlung per Zackenabstand (16.12.2026 P-N Teil 3, Sonne): je Kreis der Zackenzone Maxima des Profils (Laeufe ueber dem Kreismittel) NUR innerhalb
    # zusammenhaengender freier Boegen; Abstand benachbarter Laufmitten -> Median -> 360 / Median. Unempfindlich gegen grosse Sperranteile und gegen
    # niederfrequente Hell/Dunkel-Aenderung (Schattenseite der Scheibe), an denen das Spektrum auf k = 4 kippte.
    abst = []
    for rho in rz:
        p_ = kreis(rho); fr_ = frei & np.isfinite(p_); m_ = float(np.nanmean(p_[fr_])) if fr_.any() else 0.0; ob = fr_ & (np.nan_to_num(p_) > m_)
        if fr_.all(): i0 = int(np.argmin(ob)); ob_r, fr_r = np.roll(ob, -i0), np.roll(fr_, -i0); off = i0
        else: i0 = int(np.argmin(fr_)); ob_r, fr_r = np.roll(ob, -i0), np.roll(fr_, -i0); off = i0
        d_ = np.diff(np.r_[0, ob_r.astype(int), 0]); a0_, a1_ = np.flatnonzero(d_ == 1), np.flatnonzero(d_ == -1)
        mi = 0.5 * (a0_ + a1_ - 1)
        for u_, v_ in zip(mi[:-1], mi[1:]):
            if fr_r[int(u_):int(v_) + 1].all(): abst.append((v_ - u_) * 360.0 / len(ph))
    ab_a = np.array(abst, float); ab_m = float(np.median(ab_a)) if len(ab_a) else 0.0
    for _ in range(3):                                                         # getrimmt: Abstaende ueber Luecken (Strahl im Schatten) und Doppelspitzen raus
        if not len(ab_a) or ab_m <= 0: break
        k_ok = np.abs(ab_a - ab_m) <= 0.35 * ab_m
        if k_ok.sum() < 3: break
        ab_m = float(np.median(ab_a[k_ok]))
    k_ok = np.abs(ab_a - ab_m) <= 0.35 * ab_m if len(ab_a) and ab_m > 0 else np.zeros(0, bool)
    ab_mad = float(np.median(np.abs(ab_a[k_ok] - ab_m))) if k_ok.sum() else 99.0
    n_ab = int(round(360.0 / ab_m)) if ab_m > 0 and k_ok.sum() >= UHR_STERN_ABSTAND_MIN and ab_mad <= UHR_STERN_ABSTAND_MAD * ab_m else 0
    erg_ab = dict(n_abstand=n_ab, abstand_grad=round(ab_m, 2), abstand_mad=round(ab_mad, 2), abstand_n=int(k_ok.sum()), abstand_alle=len(abst))
    # Zaehlung per UMLAUF (16.12.2026 P-N Teil 3, Sonne): auf einem GESCHLOSSENEN Kreis der Zackenzone die Zacken abzaehlen - die Summe aller Abstaende ist
    # 360 Grad, die Zahl daher unabhaengig von einer falschen Mitte (die nur die einzelnen Abstaende staucht/dehnt; Abstand und Spektrum lasen so 11..15).
    # Zacken = Laeufe p > 0,5 mit Mitte auf freien Winkeln; in jeder Luecke mit Sperrbogen (Zeiger) round(Luecke / Nachbarabstand) - 1 verdeckte Zacken.
    # Nur Kreise ohne ungemessene Winkel; Zahl = haeufigster Wert der Kreise (>= 3 Kreise einig). Allein nicht verlaesslich (je Kreis 4..20: ein Kreis nahe
    # den Spitzen trifft bei falscher Mitte nicht jede Spitze) - zaehlt nur, wenn der Zackenabstand dieselbe Zahl gibt (Sonne f00: 8 Fotos einig 12).
    n_uml, uml = 0, []
    for rho in np.linspace(rn + 0.25 * (rt - rn), rt - 0.15 * (rt - rn), 7):
        p_ = kreis(rho)
        if np.isnan(p_).any(): continue
        ob = p_ > 0.5
        if ob.all() or not ob.any(): continue
        i0 = int(np.argmin(ob)); ob_r = np.roll(ob, -i0); fr_r = np.roll(frei, -i0)
        d_ = np.diff(np.r_[0, ob_r.astype(int), 0]); a0_, a1_ = np.flatnonzero(d_ == 1), np.flatnonzero(d_ == -1)
        mi = [int(0.5 * (u + v - 1)) for u, v in zip(a0_, a1_) if fr_r[int(0.5 * (u + v - 1))]]
        if len(mi) < 3: continue
        gaps = [((mi[(i + 1) % len(mi)] - mi[i]) % len(ph), fr_r[np.arange(mi[i], mi[i] + (mi[(i + 1) % len(mi)] - mi[i]) % len(ph)) % len(ph)].all()) for i in range(len(mi))]
        sg_ = [g for g, f in gaps if f]
        if not sg_: continue
        sp = float(np.median(sg_)); uml.append(len(mi) + sum(max(0, int(round(g / sp)) - 1) for g, f in gaps if not f))
    if len(uml) >= 3:
        w_u, c_u = np.unique(uml, return_counts=True)
        if c_u.max() >= 3 and (c_u == c_u.max()).sum() == 1: n_uml = int(w_u[np.argmax(c_u)])
    erg_ab.update(n_umlauf=n_uml, umlauf_je_kreis=[int(u) for u in uml])
    if zaehlung == "abstand":                                                  # Stimme nur, wenn Abstand UND Umlauf dieselbe Zahl geben (zwei Zaehlweisen einig)
        if n_ab in set(k_.tolist()) and n_uml == n_ab: i_ = int(np.flatnonzero(k_ == n_ab)[0]); jn = n_ab; snr = float(R2[i_] / max(np.median(R2), 1e-9))
        else: snr = 0.0; erg_ab["grund"] = f"Zaehlweisen uneinig: Abstand {n_ab}, Umlauf {n_uml}"
    if snr > UHR_STERN_MIN_SNR or (zaehlung == "abstand" and snr > 1.0):          # Abstand zaehlt, das Spektrum darf nur nicht widersprechen (R2 bei n > Median)
        erg.update(n=jn, phase=round(float(np.degrees(np.arctan2(BC[i_, 1], BC[i_, 0])) / jn) % (360.0 / jn), 1))
        # Zackenbreite: je Kreis der Zackenzone Breite einer Zacke = Deckung x Umfang / n; Gerade ueber den Radius, an der Spitze ausgewertet (>= 0).
        # Der Baukasten baut die Zacke als Trapez mit dieser Spitzenbreite (Bild 16.12.: reine Dreiecke kuerzte die Druck-Oeffnung zu Stummeln).
        wz = np.array([np.nanmean(kreis(r_)[frei]) * 2 * np.pi * r_ / jn for r_ in rz])
        if len(rz) >= 2 and np.ptp(rz) > 0:
            a1, a0 = np.polyfit(rz, wz, 1); erg["spitze_b"] = round(max(0.0, float(a0 + a1 * rt)), 4)
            erg["fuss_b"] = round(min(max(0.0, float(a0 + a1 * rn)), 2 * np.pi * rn / jn), 4)
    erg.update(snr=round(snr, 1), r2=round(float(R2[i_]), 3), **erg_ab); return erg


def mitte_orthos(F, U, kams, px, halb, fotopx_max=None, w_vor=0.0):
    """Einzelfoto-Orthos um die Uhrenmitte (Zifferblattebene: Mitte U u/z, Tiefe U['mitte_fotos'].w, +- halb m, Raster px): je SfM-Kamera mit Blick
    <= UHR_MITTE_BLICK_GRAD auf die Wand, Fenster ganz im Bild und <= fotopx_max (UHR_STERN_ROH_FOTOPX_MAX) m je Fotopixel. Rueckgabe Liste
    (m_je_fotopx, name, mapx, mapy) feinste zuerst (cv2.remap-Karten N x N, Zeile 0 = oben). w_vor: Ebene so viele m VOR dem Blatt (Zeigerebene,
    zeigerebene_aus_parallaxe); Blickfilter und Fenster bleiben an der Uhrenmitte."""
    fotopx_max = UHR_STERN_ROH_FOTOPX_MAX if fotopx_max is None else fotopx_max
    o, d, n = (np.asarray(F[k], float) for k in ("o", "d", "n")); w = float((U.get("mitte_fotos") or {}).get("w") or 0.0); u0, z0 = float(U["u"]), float(U["z"])
    N = int(round(2 * halb / px)); g = (np.arange(N) + 0.5) * px - halb; UU, ZZ = np.meshgrid(g, -g); wv = w + float(w_vor)
    P = np.stack([o[0] + (u0 + UU) * d[0] + wv * n[0], o[1] + (u0 + UU) * d[1] + wv * n[1], z0 + ZZ], -1).reshape(-1, 3)
    M = np.array([o[0] + u0 * d[0] + w * n[0], o[1] + u0 * d[1] + w * n[1], z0]); cos_min = np.cos(np.radians(UHR_MITTE_BLICK_GRAD)); K = []
    for nm, k in kams.items():
        v = M - np.asarray(k.C, float); h = np.linalg.norm(v[:2])
        if h < 1e-6 or float(-(v[:2] @ n[:2]) / h) < cos_min: continue
        x, y, zc = k.proj(P)
        if (zc <= 0).any() or x.min() < 0 or y.min() < 0 or x.max() >= k.W or y.max() >= k.H: continue
        m_px = 2 * halb / max(float(x.max() - x.min()), 1e-6)                      # m je Fotopixel (waagerecht)
        if m_px <= fotopx_max: K.append((m_px, nm, x.reshape(N, N).astype(np.float32), y.reshape(N, N).astype(np.float32)))
    K.sort(key=lambda t: t[0]); return K


def zeigerebene_aus_parallaxe(F, U, kams, mitten):
    """ZEIGEREBENE VOR DEM BLATT aus der Parallaxe der Nabe (16.12.2026 P-N Teil 3). Ein Punkt h m vor der Zifferblattebene (Normale n zur Kamera) liegt im
    Einzelfoto-Ortho der Ebene um -h T / D neben seinem Fusspunkt (C - M = D n + T, Kamera C, Uhrenmitte M). mitten: {foto: (x, y)} Nabenmitte im
    Ansichtsrahmen (x = richtung * u). Mit g = T / D (u, z) ist o = -h g, also h je Foto = -(o . g) / (g . g) (nur |g| >= 0,1, sonst kaum Parallaxe);
    Rueckgabe dict(h (Median), mad, n, je_foto) oder None (< UHR_PUNKTE_MIN_FOTOS Fotos)."""
    o, d, n = (np.asarray(F[k], float) for k in ("o", "d", "n")); w = float((U.get("mitte_fotos") or {}).get("w") or 0.0); sg = int((U.get("vektor") or {}).get("richtung", 1) or 1)
    M = np.array([o[0] + float(U["u"]) * d[0] + w * n[0], o[1] + float(U["u"]) * d[1] + w * n[1], float(U["z"])]); hs = []
    for nm, (x, y) in mitten.items():
        k = kams.get(nm)
        if k is None: continue
        v = np.asarray(k.C, float) - M; nn = np.array([n[0], n[1], 0.0]); D = float(v @ nn)
        if D <= 0: continue
        T = v - D * nn; gv = np.array([float(T @ np.array([d[0], d[1], 0.0])), float(T[2])]) / D   # (u, z)
        if np.hypot(*gv) < 0.1: continue
        ov = np.array([sg * x, y], float); hs.append((nm, float(-(ov @ gv) / (gv @ gv))))
    if len(hs) < UHR_PUNKTE_MIN_FOTOS: return None
    h_ = np.array([h for _, h in hs]); m_ = float(np.median(h_))
    return dict(h=round(m_, 3), mad=round(float(np.median(np.abs(h_ - m_))), 3), n=len(hs), je_foto={nm: round(h, 3) for nm, h in hs})


def nabenstern_aus_rohfotos(F, U, kams, bild_laden, V, d_min=0.8 * 87 / 1000.0, px=None, such_r=0.3, halb=0.75, bilder_aus=None):
    """NABENSTERN AUS EINZELFOTO-ORTHOS DER UHRENMITTE (16.12.2026 P-N Teil 2). Die Zeichenmasken je Foto (zifferblatt_aus_fotos) gibt es nur fuer Fotos, die
    >= 60 % der GANZEN Scheibe zeigen (Uhr f01: 5 Fotos, 2 mit Stern) - fuer die Nabe reicht die Uhrenmitte. Je SfM-Kamera (Blick <= UHR_MITTE_BLICK_GRAD auf die
    Wand, Fenster ganz im Bild, <= UHR_STERN_ROH_FOTOPX_MAX m je Fotopixel) das Rohfoto auf die Zifferblattebene (Mitte U u/z, Tiefe U['mitte_fotos'].w)
    im Raster UHR_STERN_ROH_PX entzerren (+- halb m), Zeichen = heller als die Mitte zwischen Median und 98. Perzentil des Fensters (Gold/Weiss vor Blatt oder
    Wand; Schlagschatten dunkel), dann stern_polar (Mitte im Umkreis such_r, Parallaxe). Stimme nur, wenn der Nabenradius zur Zeichenmaske passt
    (|r - V nabe_r| <= 0,5 V nabe_r). Rueckgabe Liste dict(foto, quelle='rohfoto', n, r_spitze, phase, snr, ...) je gemessenem Foto."""
    px = UHR_STERN_ROH_PX if px is None else px; sg = int(V.get("richtung", 1)); rn_ref = float(V["zeiger"]["nabe_r"])
    K = mitte_orthos(F, U, kams, px, halb); erg = []; vis = []
    for m_px, nm, x, y in K[:UHR_STERN_ROH_FOTOS_MAX]:
        b = bild_laden(nm)
        if b is None: continue
        B = cv2.remap(b, x, y, cv2.INTER_LINEAR).astype(np.float32); med, p98 = np.percentile(B, [50, 98])
        if p98 - med < 20: erg.append(dict(foto=nm, quelle="rohfoto", n=0, grund=f"kein Kontrast ({p98 - med:.0f})")); continue
        Gm = cv2.morphologyEx((B > 0.5 * (med + p98)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool)
        S = stern_polar(Gm, px, sg, (0.0, 0.0), such_r, d_min)
        if not S: erg.append(dict(foto=nm, quelle="rohfoto", n=0, grund="kein Sternkoerper/Sperrzone voll")); continue
        if abs(S["r_nabe"] - rn_ref) > 0.5 * rn_ref:
            erg.append(dict(foto=nm, quelle="rohfoto", n=0, grund=f"Nabe {S['r_nabe']:.3f} passt nicht zur Zeichenmaske {rn_ref:.3f}", r_nabe=S["r_nabe"])); continue
        erg.append(dict(S, foto=nm, quelle="rohfoto", m_je_fotopx=round(m_px, 4)))
        if bilder_aus is not None and len(vis) < 28:
            a_ = cv2.cvtColor(cv2.resize(B.clip(0, 255).astype(np.uint8), (220, 220)), cv2.COLOR_GRAY2BGR); a_[cv2.resize(Gm.astype(np.uint8), (220, 220)) > 0, 2] = 255
            cv2.putText(a_, f"{nm[-12:]} n{S['n']}", (3, 14), 0, 0.42, (0, 255, 0), 1); vis.append(a_)
    if bilder_aus is not None and vis:
        while len(vis) % 7: vis.append(np.zeros_like(vis[0]))
        cv2.imwrite(bilder_aus, np.vstack([np.hstack(vis[i:i + 7]) for i in range(0, len(vis), 7)]))
    return erg


def nabenstern_ergaenzen(V, U, F, kams, bild_laden, fotos, d_min=0.8 * 87 / 1000.0, bilder_aus=None):
    """Kettenschritt (zifferblaetter): Stimmen der Zeichenmasken (punkte_mass, Foto-Index -> Name ueber fotos) + Stimmen der Rohfoto-Orthos der Uhrenmitte
    (nabenstern_aus_rohfotos; dasselbe Foto: das Rohfoto ersetzt die Maske, wenn es eine Zackenzahl misst) -> stern_entscheiden -> V['zeiger'] und
    V['punkte']['klassen']['nabe.stern'] (mit 'quellen' und ohne Stern einem Fotoauftrag). Rueckgabe der Entscheid."""
    P = V.setdefault("punkte", {}); kl = P.setdefault("klassen", {}); st = {}
    for s in (kl.get("nabe.stern") or {}).get("je_foto") or []:
        nm = fotos[s["foto"]] if isinstance(s.get("foto"), int) and s["foto"] < len(fotos) else s.get("foto")
        st[nm] = dict(foto=nm, quelle="maske", n=int(s.get("n") or 0), r_spitze=s.get("r"), phase=s.get("phase"), spitze_b=s.get("spitze_b"))
    roh = nabenstern_aus_rohfotos(F, U, kams, bild_laden, V, d_min, bilder_aus=bilder_aus)
    for e in roh:
        if e.get("n") or e["foto"] not in st: st[e["foto"]] = e
    K = stern_entscheiden(list(st.values()), float(V["zeiger"]["nabe_r"]), d_min)
    K["quellen"] = dict(maske=sum(1 for s in st.values() if s.get("quelle") == "maske"), rohfoto=sum(1 for s in st.values() if s.get("quelle") == "rohfoto"),
                        rohfoto_gemessen=sum(1 for e in roh if e.get("n")), rohfoto_versucht=len(roh))
    if K.get("wert"):
        rs = [float(s["r_spitze"]) for s in st.values() if int(s.get("n") or 0) == K["wert"] and s.get("r_spitze")]
        P.setdefault("werte", {})["zeiger.nabe_r_strahl"] = dict(wert=K["r_spitze"], n=len(rs), mad=round(float(np.median(np.abs(np.array(rs) - np.median(rs)))), 4),
                                                                 je_foto=[round(r, 4) for r in rs], typ="mass_m", art="exakt", quelle="stern_entscheiden (Masken + Rohfoto-Orthos)")
    else:
        K["fotoauftrag"] = (f"Nabenstern {F.get('id', '')}: mind. {UHR_PUNKTE_MIN_FOTOS} scharfe, frontale Fotos der Uhrenmitte bei DIFFUSEM Licht (bedeckt/Schatten: "
                            "im Streiflicht ist eine Seite jeder Zacke dunkel, der Schlagschatten liegt daneben) und mit den Zeigern nicht ueber dem Stern")
    kl["nabe.stern"] = stern_setzen(V, K); return K


UHR_SONNE_K_MAX = 24    # Sonne am Stundenzeiger: groesste gepruefte Strahlenzahl (Foto Uhr f00 113205: grob 12..16 Strahlen; 24 laesst Raum nach oben)
UHR_SONNE_RAND = 0.5    # Sonne aus Rohfotos: Innenfeld r < ri - so viele d_min (Innenring weg); dahinter ungemessen, stern_polar sperrt diese Winkel


def sonne_stimme(Gm, inn, px, sg, ri, d_min, rs_ref):
    """Sonne in EINER Zeichenmaske Gm (Einzelfoto-Ortho der Zeigerebene, Raster px, Mitte = Uhrenmitte, x = sg * u; inn = gemessenes Innenfeld):
    Nabenmitte = stern_polar um die Scheibenmitte; Sonne = dickste Stelle > 0,4 ri von der Nabenmitte; stern_polar um sie (Kamm-Mitte, Zaehlung per
    Zackenabstand, k <= UHR_SONNE_K_MAX). Stimme nur, wenn der Koerperradius zu rs_ref passt (0,5..1,5). Rueckgabe dict(n, r_nabe (= Scheibenradius),
    r_spitze, fuss_b, spitze_b, phase (relativ zum Zeiger Nabe->Sonne), phase_bild, zeiger_w, abstand (Nabe->Sonne), nabe_mitte, ...) oder dict(n=0, grund)."""
    N = Gm.shape[0]; g = (np.arange(N) + 0.5) * px - 0.5 * N * px; Xa, Ya = np.meshgrid(sg * g, -g)
    # Loecher in der Scheibe fuellen (dunkler Fleck: Gesicht, Glanz, Schatten; nur Loecher < Scheibenflaeche): sonst liegt die dickste Stelle neben der Mitte
    # und der Inkreis ist zu klein (synthetisch: 0,15 statt 0,24 m, 11 statt 13 Strahlen)
    n_l, lab_l, st_l, _ = cv2.connectedComponentsWithStats((~Gm).astype(np.uint8), connectivity=4); Gm = Gm.copy()
    for i in range(1, n_l):
        x0, y0, bw, bh, fl = st_l[i]
        if fl * px * px < np.pi * rs_ref ** 2 and x0 > 0 and y0 > 0 and x0 + bw < N and y0 + bh < N and inn[lab_l == i].all(): Gm[lab_l == i] = True
    Nb = stern_polar(Gm, px, sg, (0.0, 0.0), 0.3 * ri, d_min, gueltig=inn); cn = np.array(Nb["mitte"] if Nb else [0.0, 0.0], float)
    dt = cv2.distanceTransform(Gm.astype(np.uint8), cv2.DIST_L2, 5) * px; d1 = np.where(np.hypot(Xa - cn[0], Ya - cn[1]) > 0.4 * ri, dt, 0)
    j = np.unravel_index(np.argmax(d1), d1.shape)
    S = stern_polar(Gm, px, sg, (float(Xa[j]), float(Ya[j])), 2 * px, d_min, k_max=UHR_SONNE_K_MAX, gueltig=inn, mitte_fein=True, zaehlung="abstand")
    if not S: return dict(n=0, grund="kein Sonnenkoerper/Sperrzone voll")
    if not 0.5 * rs_ref <= S["r_nabe"] <= 1.5 * rs_ref: return dict(n=0, grund=f"Sonnenkoerper {S['r_nabe']:.3f} passt nicht zur Zeichenmaske {rs_ref:.3f}", r_nabe=S["r_nabe"])
    dv = np.asarray(S["mitte"], float) - cn; zw = float(np.degrees(np.arctan2(dv[0], dv[1])) % 360.0)
    ph_rel = round(float((S["phase"] - zw) % (360.0 / S["n"])), 1) if S.get("n") else None
    return dict(S, phase=ph_rel, phase_bild=S.get("phase"), zeiger_w=round(zw, 1), abstand=round(float(np.hypot(*dv)), 4), nabe_mitte=[round(float(c), 3) for c in cn], nabe_gefunden=bool(Nb))


def sonne_aus_rohfotos(F, U, kams, bild_laden, V, d_min=0.8 * 87 / 1000.0, px=None, bilder_aus=None):
    """SONNE AM STUNDENZEIGER AUS EINZELFOTO-ORTHOS (16.12.2026 P-N Teil 3, Befund KET195 uhr_f00/f01: im Foto Scheibe mit Strahlenkranz, im Modell schwarzer
    unregelmaessiger Stern). Alte Messung (vektor_mass): EIN Kreis 1,4 x Sonnenradius um die dickste Stelle der 2,3-cm-Zeichenmaske, FFT 6..16 samt
    Zeigerschaft im Profil -> je Foto 6..14 Strahlen (uneinig). Jetzt wie der Nabenstern: je SfM-Kamera das Rohfoto auf die Zifferblattebene (ganzes Innenfeld,
    Raster UHR_STERN_ROH_PX), Zeichen = heller als die Mitte zwischen Median und 98. Perzentil des Innenfelds; Nabenmitte = stern_polar um die Scheibenmitte;
    Sonne = dickste Stelle > 0,4 ri von der NABENMITTE; stern_polar um die SONNENMITTE (k bis UHR_SONNE_K_MAX, Innenring = ungemessen/gesperrt).
    Zeitabhaengig ist nur der Zeigerwinkel: Abstand Nabe->Sonne und Strahlphase RELATIV ZUM ZEIGER sind Gestalt. Nabe und Sonne sitzen beide vor dem Blatt
    (Zeigerebene) -> ihre Parallaxe ist im selben Ortho fast gleich, der Abstand beider Mitten ist parallaxefrei (der Abstand zur Scheibenmitte nicht).
    Stimme nur, wenn der Koerperradius zur Zeichenmaske passt (0,5..1,5 x V sonne_r). Rueckgabe Liste dict(foto, quelle='rohfoto', n, r_spitze, r_nabe,
    phase (relativ zum Zeiger), abstand, zeiger_w, fuss_b, spitze_b, ...)."""
    px = UHR_STERN_ROH_PX if px is None else px; sg = int(V.get("richtung", 1)); ri = float(V["ri"]); rs_ref = float(V["zeiger"]["sonne_r"])
    halb = ri + 2 * d_min; K = mitte_orthos(F, U, kams, px, halb); erg = []; vis = []
    if not K: return erg
    N = K[0][2].shape[0]; g = (np.arange(N) + 0.5) * px - 0.5 * N * px; Xa, Ya = np.meshgrid(sg * g, -g)
    def maske(b, x, y, inn):
        B = cv2.remap(b, x, y, cv2.INTER_LINEAR).astype(np.float32); med, p98 = np.percentile(B[inn], [50, 98])
        if p98 - med < 20: return B, None, f"kein Kontrast ({p98 - med:.0f})"
        return B, cv2.morphologyEx((B > 0.5 * (med + p98)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool) & inn, ""
    # Runde 1: Nabenmitte je Foto auf der Blattebene -> Zeigerebene (Parallaxe); Runde 2: Orthos auf der Zeigerebene (Sonne unverschoben, nicht am Innenring)
    inn = np.hypot(Xa, Ya) < ri - UHR_SONNE_RAND * d_min; mitten = {}
    for m_px, nm, x, y in K[:UHR_STERN_ROH_FOTOS_MAX]:
        b = bild_laden(nm)
        if b is None: continue
        _, Gm, _ = maske(b, x, y, inn); Nb = stern_polar(Gm, px, sg, (0.0, 0.0), 0.3 * ri, d_min, gueltig=inn) if Gm is not None else None
        if Nb: mitten[nm] = tuple(Nb["mitte"])
    ZE = zeigerebene_aus_parallaxe(F, U, kams, mitten); h_vor = float(ZE["h"]) if ZE and ZE["h"] > 0 else 0.0
    sonne_aus_rohfotos.zeigerebene = dict(ZE or {}, benutzt=h_vor)
    if h_vor > 0: K = mitte_orthos(F, U, kams, px, halb, w_vor=h_vor)
    for m_px, nm, x, y in K[:UHR_STERN_ROH_FOTOS_MAX]:
        b = bild_laden(nm)
        if b is None: continue
        B, Gm, gr = maske(b, x, y, inn)
        if Gm is None: erg.append(dict(foto=nm, quelle="rohfoto", n=0, grund=gr)); continue
        S = sonne_stimme(Gm, inn, px, sg, ri, d_min, rs_ref)
        erg.append(dict(S, foto=nm, quelle="rohfoto", m_je_fotopx=round(m_px, 4)))
        if not S.get("mitte"): continue
        if bilder_aus is not None and len(vis) < 28:
            c_ = np.round([(0.5 * N * px + sg * S["mitte"][0]) / px, (0.5 * N * px - S["mitte"][1]) / px]).astype(int); h_ = int(round(0.5 / px))
            a_ = cv2.cvtColor(B.clip(0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR); a_[Gm, 2] = 255
            a_ = cv2.copyMakeBorder(a_, h_, h_, h_, h_, cv2.BORDER_CONSTANT)[c_[1]:c_[1] + 2 * h_, c_[0]:c_[0] + 2 * h_]
            a_ = cv2.resize(a_, (220, 220)); cv2.putText(a_, f"{nm[-12:]} n{S['n']}", (3, 14), 0, 0.42, (0, 255, 0), 1); vis.append(a_)
    if bilder_aus is not None and vis:
        while len(vis) % 7: vis.append(np.zeros_like(vis[0]))
        cv2.imwrite(bilder_aus, np.vstack([np.hstack(vis[i:i + 7]) for i in range(0, len(vis), 7)]))
    return erg


def sonne_entscheiden(stimmen, d_min=0.8 * 87 / 1000.0, k_min=None):
    """Sonne aus den Stimmen je Foto (sonne_aus_rohfotos): Strahlenzahl/Spitzenradius/Phase wie stern_entscheiden (>= k_min Fotos GENAU gleich + Mehrheit,
    sonst KEINE Strahlen = ANNAHME + Fotoauftrag); Koerperradius, Fuss-/Spitzenbreite = Median der einigen Fotos; Abstand Nabe->Sonne = Median aller
    Fotos mit Sonnenkoerper (>= k_min, sonst None). -> dict(wert, r_spitze, phase, sonne_r, fuss_b, spitze_b, abstand, abstand_mad, n_abstand, ...)."""
    k_min = UHR_PUNKTE_MIN_FOTOS if k_min is None else k_min
    mit = [s for s in stimmen if s and s.get("r_nabe") and s.get("abstand") is not None]
    rk = float(np.median([s["r_nabe"] for s in mit])) if mit else 0.0
    K = stern_entscheiden(stimmen, rk, d_min, k_min)
    ab_ = [float(s["abstand"]) for s in mit]
    K.update(abstand=round(float(np.median(ab_)), 4) if len(ab_) >= k_min else None, n_abstand=len(ab_),
             abstand_mad=round(float(np.median(np.abs(np.array(ab_) - np.median(ab_)))), 4) if ab_ else None)
    if K.get("wert"):
        sel = [s for s in mit if int(s.get("n") or 0) == K["wert"]]
        K["sonne_r"] = round(float(np.median([s["r_nabe"] for s in sel])), 4)
        fb = [float(s["fuss_b"]) for s in sel if s.get("fuss_b") is not None]; K["fuss_b"] = round(float(np.median(fb)), 4) if fb else None
    elif len(mit) >= k_min: K["sonne_r"] = round(rk, 4)                       # ohne Strahlenzahl: Scheibe (Inkreis) aller Fotos mit Sonnenkoerper
    return K


def sonne_ergaenzen(V, U, F, kams, bild_laden, d_min=0.8 * 87 / 1000.0, bilder_aus=None):
    """Kettenschritt (zifferblaetter): sonne_aus_rohfotos -> sonne_entscheiden -> V['zeiger'] (sonne_strahlen/_r_strahl/_phase/_fuss_b/_spitze_b, sonne_r,
    sonne_abstand) und V['punkte']['klassen']['sonne.strahlen'] (ohne Entscheid Fotoauftrag und KEINE Strahlen). Rueckgabe der Entscheid."""
    P = V.setdefault("punkte", {}); kl = P.setdefault("klassen", {}); Zg = V["zeiger"]
    roh = sonne_aus_rohfotos(F, U, kams, bild_laden, V, d_min, bilder_aus=bilder_aus); K = sonne_entscheiden(roh, d_min)
    K["quellen"] = dict(rohfoto_gemessen=sum(1 for e in roh if e.get("n")), rohfoto_koerper=K["n_abstand"], rohfoto_versucht=len(roh))
    if K.get("abstand") is not None:
        Zg["sonne_abstand"] = float(K["abstand"])
        P.setdefault("werte", {})["zeiger.sonne_abstand"] = dict(wert=K["abstand"], n=K["n_abstand"], mad=K["abstand_mad"], typ="mass_m", art="exakt",
                                                                 quelle="sonne_entscheiden: Abstand Nabenmitte->Sonnenmitte im selben Rohfoto-Ortho (parallaxefrei)")
    if K.get("wert"):
        Zg.update(sonne_strahlen=int(K["wert"]), sonne_r_strahl=float(K["r_spitze"]), sonne_r=float(K["sonne_r"]), sonne_phase=float(K.get("phase") or 0.0),
                  sonne_fuss_b=K.get("fuss_b"), sonne_spitze_b=float(K.get("spitze_b") or 0.0))
        fb_, sb_, r0_, r1_ = float(K.get("fuss_b") or 0.0), float(K.get("spitze_b") or 0.0), 0.9 * float(K["sonne_r"]), float(K["r_spitze"])
        if fb_ > sb_ and r1_ > r0_ and sb_ < d_min:                          # Druck (17.12.2026): Strahl behaelt die gemessene Laenge, schmaler als d_min -> auf d_min verbreitert
            r_d = r0_ + (r1_ - r0_) * min(1.0, max(0.0, (fb_ - d_min) / (fb_ - sb_)))
            K["druck"] = dict(r_ab_verbreitert=round(r_d, 4), spitze_b_druck=round(d_min, 4), fehler_quer_m=round(0.5 * (d_min - sb_), 4), gekuerzt_m=0.0,
                              strahl_laenge_m=round(r1_ - float(K["sonne_r"]), 4),
                              grund=f"Strahlbreite < d_min ({d_min:.3f} m) ab r {r_d:.3f} m: Strahl auf d_min verbreitert (Kantenfehler quer <= {0.5 * (d_min - sb_):.3f} m), "
                                    f"Laenge wie gemessen (vorher druckbedingt um bis zu {r1_ - r_d:.3f} m gekuerzt)")
        rs = [float(s["r_spitze"]) for s in roh if int(s.get("n") or 0) == K["wert"]]
        P.setdefault("werte", {})["zeiger.sonne_r_strahl"] = dict(wert=K["r_spitze"], n=len(rs), mad=round(float(np.median(np.abs(np.array(rs) - np.median(rs)))), 4),
                                                                  je_foto=[round(r, 4) for r in rs], typ="mass_m", art="exakt", quelle="sonne_entscheiden (Rohfoto-Orthos)")
        P["werte"]["zeiger.sonne_r"] = dict(wert=K["sonne_r"], n=K["n_einig"], typ="mass_m", art="exakt", quelle="sonne_entscheiden: Scheibenradius (Inkreis) der einigen Rohfoto-Orthos")
    else:
        Zg.update(sonne_strahlen=0, sonne_r_strahl=None, sonne_phase=None, sonne_fuss_b=None, sonne_spitze_b=None)
        if K.get("sonne_r"):                                                   # Scheibe ohne Strahlen: Inkreis der Rohfotos statt Maskenradius (der Strahlfuesse enthaelt)
            Zg["sonne_r"] = float(K["sonne_r"])
            P.setdefault("werte", {})["zeiger.sonne_r"] = dict(wert=K["sonne_r"], n=K["n_abstand"], typ="mass_m", art="exakt", quelle="sonne_entscheiden: Scheibenradius (Inkreis) aller Rohfoto-Orthos mit Sonnenkoerper")
        K["fotoauftrag"] = (f"Sonne am Stundenzeiger {F.get('id', '')}: mind. {UHR_PUNKTE_MIN_FOTOS} scharfe, frontale Fotos der Sonne (nah, diffuses Licht), "
                            "Strahlen einzeln erkennbar")
        ws_ = (P.get("werte") or {}).get("zeiger.sonne_strahlen")              # 17.12.2026: Massliste-Tor nennt die Ursache (Modell 0 Stueck = Rohfotos uneinig), statt nur Zahl gegen Zahl
        if ws_ is not None:
            ws_.update(verdeckung=dict(grund=f"sonne_entscheiden: keine einige Strahlenzahl in den Rohfoto-Orthos ({K.get('grund') or 'zu wenig Stimmen'}) -> Modell ohne Strahlen (0 Stueck)"),
                       fotoauftrag=K["fotoauftrag"])
    kl["sonne.strahlen"] = K; return K


UHR_ZEIGER_TRENN_SIGMA = 2.0    # zwei Zeigerebenen gelten als getrennt, wenn |h_minute - h_stunde| > so viele Standardfehler (Bootstrap) - sonst Fleck + Fotoauftrag
UHR_ZEIGER_KONTRAST_MIN = 15.0  # Zeigerarm im Rohfoto-Ortho: Querprofil muss so viele Grauwerte ueber dem Hintergrund liegen (sonst keine Linie/Breite)
UHR_ZEIGER_HEBEL_MIN = 0.5      # Parallaxe-Ausgleich: Kamerahebel (g quer bzw. g laengs) muss ueber die Fotos mindestens so weit streuen


UHR_ARM_PROFIL_DS = 0.025      # Umrissprofil eines Zeigerarms: Abschnittslaenge entlang des Arms (m); 1/3 d_min, Fotos 0,5..1,2 cm je Pixel
UHR_ARM_PROFIL_T = 0.15        # ... halbe Fensterbreite quer zum Arm (m): Endstueck Gegenarm Schwabentor bis ~0,1 m halbe Breite (Bild gegen_f00 17.12.)


def arm_profil(B, s, t, frei, s0, s1, ds=None, t_max=None, px=UHR_STERN_ROH_PX):
    """UMRISS EINES ZEIGERARMS ENTLANG SEINER ACHSE (17.12.2026 P-N, Befund eigener Vergleich Foto/Modell Nord-Uhr: der Minutenzeiger traegt am Gegenende ein
    Endstueck (sich verbreiternder Schwalbenschwanz), das Modell baute den Gegenarm als Stab konstanter Breite bis gegen_r; die Breite war nur als EIN Median
    je Arm gemessen). B Grauwert-Ortho, s/t Laengs-/Querkoordinate zur Armachse (t = 0 auf der gefitteten Linie), frei = gemessene Pixel (Sonne, Mond, Nabe,
    andere Zeigerachse, Ring/Ziffern im Ortho maskiert). Je Abschnitt [s, s + ds): Querprofil (0,5 px Faecher) minus Hintergrund (Median 0,2..0,3 m neben der
    Achse, frei); Spitze pk = Maximum |t| <= t_max. Breite = Aussenkante zu Aussenkante der Faecher >= 0,5 pk, nur wenn BEIDE Aussenkanten von gemessenen
    Faechern unter 0,5 pk begrenzt sind (sonst Rand verdeckt -> None); mitte = Profil an der Achse (|t| <= 1 cm) >= 0,5 pk (Kerbe am Ende: dunkel).
    Rueckgabe Liste dict(s (Abschnittsmitte), art 'arm'|'leer'|None, breite, mitte, kontrast)."""
    ds = UHR_ARM_PROFIL_DS if ds is None else ds; t_max = UHR_ARM_PROFIL_T if t_max is None else t_max; erg = []; h = 0.5 * px
    win = frei & (np.abs(t) <= t_max + 0.15) & (s >= s0) & (s < s1)
    ss, tt, bb = s[win], t[win], B[win]
    for s_ in np.arange(s0, s1 - 0.5 * ds, ds):
        m = (ss >= s_) & (ss < s_ + ds); e = dict(s=round(float(s_ + 0.5 * ds), 4), art=None, breite=None, mitte=None, kontrast=None)
        rand = m & (np.abs(tt) > t_max + 0.05)
        if rand.sum() < 10 or (m & (np.abs(tt) <= t_max)).sum() < 20: erg.append(e); continue
        bg = float(np.median(bb[rand])); q = np.round(tt[m] / h).astype(int); v = bb[m] - bg; k_ = int(np.ceil((t_max + 0.03) / h))
        cnt = np.bincount(q[np.abs(q) <= k_] + k_, minlength=2 * k_ + 1); sm = np.bincount(q[np.abs(q) <= k_] + k_, weights=v[np.abs(q) <= k_], minlength=2 * k_ + 1)
        prof = np.where(cnt > 0, sm / np.maximum(cnt, 1), np.nan); tq = (np.arange(2 * k_ + 1) - k_) * h; innen = np.abs(tq) <= t_max
        if not np.isfinite(prof[innen]).any(): erg.append(e); continue
        pk = float(np.nanmax(prof[innen])); e["kontrast"] = round(pk, 1)
        if pk < UHR_ZEIGER_KONTRAST_MIN: e["art"] = "leer" if np.isfinite(prof[innen]).mean() > 0.8 else None; erg.append(e); continue
        ob = innen & (np.nan_to_num(prof, nan=-1e9) >= 0.5 * pk); ii = np.flatnonzero(ob); i0, i1 = int(ii[0]), int(ii[-1])
        def zu(j, schritt):                                                    # Aussenkante begrenzt: die naechsten 2 Faecher gemessen und unter 0,5 pk
            nb = [j + schritt, j + 2 * schritt]
            return all(0 <= x_ < len(prof) and np.isfinite(prof[x_]) and prof[x_] < 0.5 * pk for x_ in nb)
        e["art"] = "arm"
        if zu(i0, -1) and zu(i1, 1): e["breite"] = round(float((i1 - i0 + 1) * h), 4)
        mi = np.abs(tq) <= 0.01; e["mitte"] = bool(np.isfinite(prof[mi]).any() and np.nanmax(prof[mi]) >= 0.5 * pk)
        erg.append(e)
    return erg


def arm_ende(prof, n_leer=2):
    """Ende eines Arms in EINEM Foto aus arm_profil: letzter 'arm'-Abschnitt, auf den n_leer gemessene 'leer'-Abschnitte folgen (Ende gesehen, nicht verdeckt).
    -> (s_ende (Aussenkante des Abschnitts), s_mitte_ende (letzter Abschnitt mit heller Achse, fuer die Kerbe)) oder (None, None)."""
    arm = [i for i, e in enumerate(prof) if e["art"] == "arm"]
    if not arm: return None, None
    j = arm[-1]; nach = prof[j + 1:j + 1 + n_leer]
    if len(nach) < n_leer or any(e["art"] != "leer" for e in nach): return None, None
    ds = prof[1]["s"] - prof[0]["s"] if len(prof) > 1 else UHR_ARM_PROFIL_DS
    mm = [prof[i]["s"] for i in range(j + 1) if prof[i]["art"] == "arm" and prof[i]["mitte"]]
    return round(prof[j]["s"] + 0.5 * ds, 4), (round(mm[-1] + 0.5 * ds, 4) if mm else None)


def arm_umriss_entscheiden(profile, b_ref, d_min=0.8 * 87 / 1000.0, k_min=None, glatt=3):
    """Umriss eines Arms aus den Profilen je Foto (arm_profil + arm_ende, dict(profil, ende, ende_mitte)). Foto zaehlt nur, wenn seine Stabbreite (Median der
    Abschnitte in der inneren Haelfte) zur gemessenen Armbreite b_ref passt (|d| <= max(0,5 b_ref, 0,5 d_min)): sonst lag die Pfeilseite falsch herum
    (Schwabentor f01 11-28-Fotos: 'Gegenarm' 0,12 m = Pfeilarm). Je Abschnitt Median der Breiten (>= k_min Fotos), laufender Median ueber glatt Abschnitte;
    Ende = Median der gesehenen Enden (>= k_min Fotos, sonst None), Kerbe = Median (Ende - Ende der hellen Achse).
    -> dict(profil [[s, b, n], ...] (nur Abschnitte mit >= k_min), ende, n_ende, kerbe, n_fotos, verworfen [foto], b_stab, b_max, s_breit (Beginn Verbreiterung:
    erster Abschnitt ab dem die Breite dauerhaft > b_stab + 0,5 d_min))."""
    k_min = UHR_PUNKTE_MIN_FOTOS if k_min is None else k_min; ok, verw = [], []
    for nm, P in profile:
        pr = (P or {}).get("profil") or []
        if not pr: continue
        s_all = np.array([e["s"] for e in pr]); s_mid = 0.5 * (s_all.min() + s_all.max())
        bb = [e["breite"] for e in pr if e["breite"] and e["s"] <= s_mid]
        if len(bb) < 3: continue
        if abs(float(np.median(bb)) - b_ref) > max(0.5 * b_ref, 0.5 * d_min): verw.append(nm); continue
        ok.append((nm, P))
    erg = dict(n_fotos=len(ok), verworfen=verw, profil=[], ende=None, n_ende=0, kerbe=None, b_stab=None, b_max=None, s_breit=None)
    if len(ok) < k_min: return erg
    tab = {}
    for nm, P in ok:
        for e in P["profil"]:
            if e["breite"]: tab.setdefault(e["s"], []).append(e["breite"])
    ss = sorted(s for s, v in tab.items() if len(v) >= k_min)
    if len(ss) < 3: return erg
    bm = np.array([float(np.median(tab[s])) for s in ss]); h = glatt // 2
    bg = np.array([float(np.median(bm[max(0, i - h):i + h + 1])) for i in range(len(bm))])
    erg["profil"] = [[round(s, 4), round(float(b), 4), len(tab[s])] for s, b in zip(ss, bg)]
    # Ende: nur Enden, die zum Median passen (+- 2 Abschnitte; Schwabentor f01 Foto 113836: 'Ende' 0,55 m = Arm im Schatten), >= k_min davon
    en_ = [(P["ende"], P.get("ende_mitte")) for _, P in ok if P.get("ende")]; tol = 2 * UHR_ARM_PROFIL_DS
    m_ = float(np.median([e for e, _ in en_])) if en_ else 0.0; en = [(e, m) for e, m in en_ if abs(e - m_) <= tol]
    erg["enden_gesehen"] = [e for e, _ in en_]; erg["n_ende"] = len(en)
    if len(en) >= k_min:
        erg["ende"] = round(float(np.median([e for e, _ in en])), 4)
        km = [e - m for e, m in en if m]
        erg["kerbe"] = round(float(np.median(km)), 4) if len(km) >= k_min else None
    b_st = float(np.median(bg[: max(1, len(bg) // 2)])); erg["b_stab"] = round(b_st, 4); erg["b_max"] = round(float(bg.max()), 4)
    br = bg > b_st + 0.5 * d_min
    if br.any() and br[-1]:
        i0 = len(br) - int(np.argmin(br[::-1])) if not br.all() else 0; erg["s_breit"] = round(float(ss[i0]), 4)
    return erg


def _theil_sen(x, y):
    """Robuste Gerade y = a0 + b x (Median der Paarsteigungen, Paare mit |dx| >= 0,2). -> (a0, b) oder (None, None)."""
    x, y = np.asarray(x, float), np.asarray(y, float); sl = [(y[j] - y[i]) / (x[j] - x[i]) for i in range(len(x)) for j in range(i + 1, len(x)) if abs(x[j] - x[i]) >= 0.2]
    if not sl: return None, None
    b = float(np.median(sl)); return float(np.median(y - b * x)), b


def zeiger_ebenen_aus_rohfotos(F, U, kams, bild_laden, V, h_nabe, d_min=0.8 * 87 / 1000.0, px=None, bilder_aus=None):
    """STUNDEN- UND MINUTENZEIGER JE EIGENE EBENE (17.12.2026 P-N, ANNAHME 4/5 des Zeigerabstand-Fixes: nur die Nabe war gemessen, beide Zeiger in EINER Ebene,
    Zeigerbreite = Druckminimum). Je SfM-Kamera das Rohfoto-Ortho auf der NABENEBENE (mitte_orthos w_vor = h_nabe); die Nabe liegt dort unverschoben, ein Zeiger
    Delta h vor/hinter ihr um -Delta h g (g = seitlicher Kameraversatz / Abstand, (u, z)). Nabe + Sonne je Foto aus sonne_stimme, Stundenachse = Nabe -> Sonne,
    Minutenachse = staerkste Maskenrichtung ausserhalb der Stundenachse (+- 12 Grad; decken sich die Zeiger: Foto ohne Stimme).
    (a) QUER: je Arm Linie (gewichtete Kleinste Quadrate der Helligkeit im Korridor) -> Versatz a an der Nabe = -Delta h (g . e_quer) (+ fester Formversatz).
    (b) LAENGS (Punkt auf dem Zeiger, hier die Sonne): Nabe->Sonne im Ortho = A e - Delta h g -> |y + Delta h g| = A (Laenge A, ohne Uhrzeit).
    (c) Breite je Arm = Aussenbreite des Querprofils auf halber Hoehe (Doppelstaebe zaehlen als EIN Zeiger, Spalt nicht druckbar).
    Rueckgabe Liste dict je Foto (g, sonne_rel, Arme stunde/minute + je Seite, grund)."""
    px = UHR_STERN_ROH_PX if px is None else px; sg = int(V.get("richtung", 1)); ri = float(V["ri"]); Zg = V["zeiger"]
    rs_ref = float(Zg["sonne_r"]); h_n = float(h_nabe or 0.0); halb = ri + 2 * d_min
    K = mitte_orthos(F, U, kams, px, halb, w_vor=h_n); erg = []; vis = []
    if not K: return erg
    o, d, n = (np.asarray(F[k], float) for k in ("o", "d", "n")); w = float((U.get("mitte_fotos") or {}).get("w") or 0.0)
    M = np.array([o[0] + float(U["u"]) * d[0] + (w + h_n) * n[0], o[1] + float(U["u"]) * d[1] + (w + h_n) * n[1], float(U["z"])])
    nn3 = np.array([n[0], n[1], 0.0]); dd3 = np.array([d[0], d[1], 0.0])
    N = K[0][2].shape[0]; g_ = (np.arange(N) + 0.5) * px - 0.5 * N * px; Uu, Zz = np.meshgrid(g_, -g_)
    inn = np.hypot(Uu, Zz) < ri - UHR_SONNE_RAND * d_min
    rn_sp = max(float(Zg.get("nabe_r_strahl") or 0.0), float(Zg["nabe_r"])); M_ = Zg.get("mond") or {}
    s_ab = float(Zg["sonne_abstand"]); rs_sp = max(float(Zg.get("sonne_r_strahl") or 0.0), rs_ref)
    m_ab = float(M_.get("abstand") or 0.0); m_r = float(M_.get("r") or 0.0)
    pb, pl, gr_ = float(Zg.get("pfeil_basis") or Zg["minute_r"]), float(Zg.get("pfeil_l") or 0.0), float(Zg.get("gegen_r") or 0.0)
    pbr = 0.5 * max(float(Zg.get("pfeil_b") or 0.2), 0.1); s_in = rn_sp + 0.05
    for m_px, nm, x, y in K[:UHR_STERN_ROH_FOTOS_MAX]:
        b = bild_laden(nm)
        if b is None: continue
        B = cv2.remap(b, x, y, cv2.INTER_LINEAR).astype(np.float32); med, p98 = np.percentile(B[inn], [50, 98]); e0 = dict(foto=nm, m_je_fotopx=round(m_px, 4))
        if p98 - med < 20: erg.append(dict(e0, grund=f"kein Kontrast ({p98 - med:.0f})")); continue
        Gm = cv2.morphologyEx((B > 0.5 * (med + p98)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool) & inn
        S = sonne_stimme(Gm, inn, px, sg, ri, d_min, rs_ref)
        if not S.get("mitte") or not S.get("nabe_gefunden"): erg.append(dict(e0, grund="Nabe/Sonne nicht gefunden: " + str(S.get("grund", "")))); continue
        cn = np.array([sg * S["nabe_mitte"][0], S["nabe_mitte"][1]]); cs = np.array([sg * S["mitte"][0], S["mitte"][1]])
        eh = (cs - cn) / max(np.linalg.norm(cs - cn), 1e-9)
        k = kams.get(nm); v = np.asarray(k.C, float) - M; D = float(v @ nn3)
        if D <= 0: erg.append(dict(e0, grund="Kamera hinter der Wand")); continue
        T = v - D * nn3; gv = np.array([float(T @ dd3), float(T[2])]) / D
        Pu, Pz = Uu - cn[0], Zz - cn[1]; R = np.hypot(Pu, Pz)
        frei = inn & (R > s_in) & (np.hypot(Uu - cs[0], Zz - cs[1]) > rs_sp + 0.03)
        cm = cn - eh * m_ab
        if m_ab > 0: frei &= np.hypot(Uu - cm[0], Zz - cm[1]) > m_r + 0.05
        A = np.degrees(np.arctan2(Pz, Pu)) % 360.0; ah = float(np.degrees(np.arctan2(eh[1], eh[0])) % 360.0)
        hst = np.bincount((A[Gm & frei & (R < 0.9 * ri)] // 1).astype(int) % 360, minlength=360).astype(float)
        hst = np.convolve(np.r_[hst[-3:], hst, hst[:3]], np.ones(5) / 5, "same")[3:-3]
        da = np.abs((np.arange(360) + 0.5 - ah + 180) % 360 - 180); da = np.minimum(da, 180 - da); hst = np.where(da > 12, hst, 0)
        j = int(np.argmax(hst)); hm = hst[j] + hst[(j + 180) % 360]
        e1 = dict(e0, g=[round(float(q), 4) for q in gv], sonne_rel=[round(float(q), 4) for q in cs - cn], g_laengs_sonne=round(float(gv @ eh), 4), winkel_stunde=round(ah, 1))
        if hm * px < 0.15: erg.append(dict(e1, minute_grund=f"Minutenzeiger deckt sich mit der Stundenachse (bester Winkel {j} Grad, {hm * px:.2f} m Maske)")); continue
        em = np.array([np.cos(np.radians(j + 0.5)), np.sin(np.radians(j + 0.5))])

        def masse(c_): return float((Gm & (np.hypot(Uu - c_[0], Zz - c_[1]) < pbr)).sum())
        if masse(cn - em * (pb + pl / 3)) > masse(cn + em * (pb + pl / 3)): em = -em       # Pfeilseite = mehr Masse am Pfeilansatz

        def linie(e, segs, andere):
            ep = np.array([-e[1], e[0]]); s = Pu * e[0] + Pz * e[1]; t = Pu * ep[0] + Pz * ep[1]; to = -Pu * andere[1] + Pz * andere[0]
            ins = np.zeros_like(frei)
            for s0, s1 in segs: ins |= (s >= s0) & (s <= s1)
            ins &= frei & (np.abs(to) > 0.08); a_, b_ = 0.0, 0.0
            for c_ in (0.10, 0.06):
                tt = t - (a_ + b_ * s); m_ = ins & (np.abs(tt) <= c_ + 0.04); kern = m_ & (np.abs(tt) <= c_); rand = m_ & (np.abs(tt) > c_)
                if kern.sum() < 20 or rand.sum() < 20: return None
                wgt = np.clip(B[kern] - float(np.median(B[rand])), 0, None); sx, tx = s[kern], t[kern]
                if wgt.sum() <= 0 or np.ptp(sx) < 0.25: return None
                Aw = np.c_[np.ones_like(sx), sx] * np.sqrt(wgt)[:, None]; a_, b_ = np.linalg.lstsq(Aw, tx * np.sqrt(wgt), rcond=None)[0]
            tt = t - (a_ + b_ * s); kern = ins & (np.abs(tt) <= 0.08); rand = ins & (np.abs(tt) > 0.08) & (np.abs(tt) <= 0.12)
            bg = float(np.median(B[rand])) if rand.sum() > 10 else float(np.median(B[kern]))
            bins = np.round(tt[kern] / (0.5 * px)).astype(int); vv = B[kern] - bg; ub = np.arange(bins.min(), bins.max() + 1)
            prof = np.array([vv[bins == q].mean() if (bins == q).any() else 0.0 for q in ub]); pk = float(prof.max()); br = None
            if pk >= UHR_ZEIGER_KONTRAST_MIN:
                # Breite je 0,1-m-Abschnitt entlang des Arms, Median: Nabenstern-Zacken/Strahlen am Armende verbreitern nur einzelne Abschnitte (f01: 0,11 statt 0,06)
                sk = s[kern]; ab_ = np.floor((sk - sk.min()) / 0.1).astype(int); bw_ = []
                for j_ in np.unique(ab_):
                    mj = ab_ == j_
                    if mj.sum() < 30: continue
                    pj = np.array([vv[mj & (bins == q)].mean() if (mj & (bins == q)).any() else 0.0 for q in ub]); pkj = float(pj.max())
                    if pkj >= UHR_ZEIGER_KONTRAST_MIN: ii = np.flatnonzero(pj >= 0.5 * pkj); bw_.append((ub[ii[-1]] - ub[ii[0]] + 1) * 0.5 * px)
                if bw_: br = round(float(np.median(bw_)), 4)
            return dict(a=round(float(a_), 4), b=round(float(b_), 4), g_quer=round(float(gv @ ep), 4), breite=br, kontrast=round(pk, 1), laenge=round(float(np.ptp(s[kern])), 3))

        segS = [(s_in, s_ab - rs_sp - 0.03)] + ([(-(m_ab - m_r - 0.05), -s_in)] if m_ab > m_r + 0.05 + s_in else [])
        segM = [(s_in, pb - 0.05)] + ([(-(gr_ - 0.15), -s_in)] if gr_ > s_in + 0.2 else [])
        L = dict(stunde=linie(eh, segS, em), minute=linie(em, segM, eh), stunde_sonne=linie(eh, segS[:1], em), minute_pfeil=linie(em, segM[:1], eh),
                 stunde_mond=linie(eh, segS[1:], em) if len(segS) > 1 else None, minute_gegen=linie(em, segM[1:], eh) if len(segM) > 1 else None)
        # 17.12.2026 P-N: UMRISS DES GEGENARMS bis ueber den Innenring (Endstueck). Gemessen nur innerhalb des Innenfelds, wie es in DIESEM Ortho liegt: das Blatt
        # sitzt h_n hinter der Nabenebene und erscheint um +h_n g verschoben (Ring und Ziffern sonst als Arm gelesen); Sonne, Mond, Nabe, Stundenachse maskiert.
        Lg = L.get("minute_gegen") or L.get("minute"); pg = None
        if Lg:
            ep_ = np.array([-em[1], em[0]]); s_em = Pu * em[0] + Pz * em[1]; t_em = Pu * ep_[0] + Pz * ep_[1]; to_ = -Pu * eh[1] + Pz * eh[0]
            fr2 = (np.hypot(Uu - h_n * gv[0], Zz - h_n * gv[1]) < ri - 0.5 * d_min - 0.02) & (R > s_in) & (np.hypot(Uu - cs[0], Zz - cs[1]) > rs_sp + 0.03) & (np.abs(to_) > 0.08)
            if m_ab > 0: fr2 &= np.hypot(Uu - cm[0], Zz - cm[1]) > m_r + 0.05
            pg = arm_profil(B, -s_em, t_em - (Lg["a"] + Lg["b"] * s_em), fr2, s_in, ri + 0.15, px=px)
            se_, sm_ = arm_ende(pg); pg = dict(profil=pg, ende=se_, ende_mitte=sm_)
        erg.append(dict(e1, winkel_minute=round(float(np.degrees(np.arctan2(em[1], em[0])) % 360), 1), gegen_profil=pg, **L))
        if bilder_aus is not None and len(vis) < 24:
            a_ = cv2.cvtColor(B.clip(0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR); q = lambda p: (int(round((sg * p[0] + 0.5 * N * px) / px)), int(round((0.5 * N * px - p[1]) / px)))
            for e_, L_, col in ((eh, L["stunde"], (0, 200, 255)), (em, L["minute"], (255, 120, 0))):
                if L_: ep = np.array([-e_[1], e_[0]]); cv2.line(a_, q(cn - 1.8 * e_ + ep * (L_["a"] - 1.8 * L_["b"])), q(cn + 1.8 * e_ + ep * (L_["a"] + 1.8 * L_["b"])), col, 1)
            cv2.circle(a_, q(cn), 3, (0, 0, 255), -1); a_ = cv2.resize(a_, (300, 300)); cv2.putText(a_, nm[-12:], (3, 14), 0, 0.42, (0, 255, 0), 1); vis.append(a_)
    if bilder_aus is not None and vis:
        while len(vis) % 6: vis.append(np.zeros_like(vis[0]))
        cv2.imwrite(bilder_aus, np.vstack([np.hstack(vis[i:i + 6]) for i in range(0, len(vis), 6)]))
    return erg


def zeiger_ebenen_entscheiden(roh, h_nabe, d_min=0.8 * 87 / 1000.0, k_min=None, n_boot=200):
    """Ebenen und Breiten je Zeiger aus den Fotostimmen (zeiger_ebenen_aus_rohfotos). Minutenzeiger: QUER-Parallaxe der ganzen Linie, a_i = a0 - Delta h g_quer,i
    (Theil-Sen; a0 = fester Formversatz). Stundenzeiger: LAENGS-Parallaxe der Sonne, |y_i| = A - Delta h (g_i . e_i) (Theil-Sen; A = Laenge Nabe->Sonne).
    Standardfehler per Bootstrap (fester Keim, gleiche Fotos -> gleiche Zahl). Je >= k_min Fotos und Hebelstreuung >= UHR_ZEIGER_HEBEL_MIN, sonst None.
    getrennt = beide gemessen und |Differenz| > UHR_ZEIGER_TRENN_SIGMA x SE. Breiten je Arm = Median der Fotos mit Kontrast (>= k_min).
    -> dict(nabe, minute{h, dh, se, n, methode}, stunde{h, dh, se, n, laenge, methode}, getrennt, grund, breiten{arm: {wert, n, mad}})."""
    k_min = UHR_PUNKTE_MIN_FOTOS if k_min is None else k_min; rng = np.random.default_rng(1217); h_n = float(h_nabe or 0.0)
    erg = dict(nabe=round(h_n, 3), n_fotos=len(roh), n_stimmen=sum(1 for e in roh if e.get("sonne_rel")))
    mi = [(e["minute"]["g_quer"], e["minute"]["a"]) for e in roh if e.get("minute") and e["minute"]["kontrast"] >= UHR_ZEIGER_KONTRAST_MIN]

    def dh_min(P):
        g, a = np.array(P).T
        if len(P) < k_min or np.ptp(g) < UHR_ZEIGER_HEBEL_MIN: return None
        a0, b = _theil_sen(g, a); return None if b is None else -b
    st = [(np.array(e["sonne_rel"]), np.array(e["g"])) for e in roh if e.get("sonne_rel")]

    def dh_std(P):
        x = np.array([g @ (y / np.linalg.norm(y)) for y, g in P]); r = np.array([np.linalg.norm(y) for y, g in P])
        if len(P) < k_min or np.ptp(x) < UHR_ZEIGER_HEBEL_MIN: return None
        A_, b = _theil_sen(x, r)                                            # |y| = A - dh (g . e) (erste Ordnung von |y + dh g| = A)
        if b is None: return None
        rr = np.array([np.linalg.norm(y - b * g) for y, g in P]); return (float(np.median(np.abs(rr - np.median(rr)))), -b, float(np.median(rr)))
    for nm, P, f in (("minute", mi, dh_min), ("stunde", st, dh_std)):
        v0 = f(P)
        if v0 is None: erg[nm] = None; continue
        dh = v0 if nm == "minute" else v0[1]; bs = []
        for _ in range(n_boot):
            Q = [P[i] for i in rng.integers(0, len(P), len(P))]; vb = f(Q)
            if vb is not None: bs.append(vb if nm == "minute" else vb[1])
        se = float(np.std(bs)) if len(bs) >= 20 else float("inf")
        erg[nm] = dict(dh=round(dh, 3), h=round(h_n + dh, 3), se=round(se, 4), n=len(P),
                       methode=("Quer-Parallaxe der Zeigerlinie (Theil-Sen a = a0 - dh g_quer)" if nm == "minute" else "Laengs-Parallaxe der Sonne (Theil-Sen |y| = Laenge - dh g_laengs)"))
        if nm == "stunde": erg[nm].update(laenge=round(v0[2], 4), mad_laenge=round(v0[0], 4))
    Mi, St = erg.get("minute"), erg.get("stunde")
    if Mi and St:
        df = Mi["h"] - St["h"]; se = float(np.hypot(Mi["se"], St["se"]))
        erg["getrennt"] = bool(abs(df) > UHR_ZEIGER_TRENN_SIGMA * se); erg["abstand"] = round(df, 3)
        erg["grund"] = (f"Minutenzeiger {'vor' if df > 0 else 'hinter'} dem Stundenzeiger um {abs(df):.3f} m ({abs(df) / max(se, 1e-9):.1f} SE)" if erg["getrennt"]
                        else f"Ebenen nicht getrennt: Abstand {df:+.3f} m <= {UHR_ZEIGER_TRENN_SIGMA} x SE {se:.3f}")
    else:
        erg["getrennt"] = False; erg["grund"] = "zu wenige Fotos mit Hebel fuer " + ", ".join(k for k in ("minute", "stunde") if not erg.get(k))
    br = {}
    for arm in ("stunde_sonne", "stunde_mond", "minute_pfeil", "minute_gegen"):
        b_ = [e[arm]["breite"] for e in roh if e.get(arm) and e[arm].get("breite")]
        if len(b_) >= k_min: m_ = float(np.median(b_)); br[arm] = dict(wert=round(m_, 4), n=len(b_), mad=round(float(np.median(np.abs(np.array(b_) - m_))), 4))
    erg["breiten"] = br
    if "minute_gegen" in br:                                                   # 17.12.2026 P-N: Umriss des Gegenarms (Endstueck) je Abschnitt
        erg["gegen_umriss"] = arm_umriss_entscheiden([(e.get("foto"), e.get("gegen_profil")) for e in roh], br["minute_gegen"]["wert"], d_min, k_min)
    return erg


def zeiger_ebenen_ergaenzen(V, U, F, kams, bild_laden, d_min=0.8 * 87 / 1000.0, bilder_aus=None):
    """Kettenschritt (zifferblaetter, nach sonne_ergaenzen): zeiger_ebenen_aus_rohfotos -> zeiger_ebenen_entscheiden -> U['zeigerebenen'], V['zeiger']
    (stunde_b/_b_mond, minute_b/_b_gegen = gemessene Armbreiten; sonne_abstand = Laenge aus der Laengs-Parallaxe) und V['punkte']['klassen']['zeiger.ebenen']
    (nicht getrennt -> Fotoauftrag, der Bau bleibt bei EINER Zeigerplatte). Rueckgabe der Entscheid."""
    P = V.setdefault("punkte", {}); kl = P.setdefault("klassen", {}); Zg = V["zeiger"]; ZE = U.get("zeigerebene") or {}
    h_n = ZE.get("benutzt", ZE.get("h"))
    if h_n is None or int(ZE.get("n") or 0) < UHR_PUNKTE_MIN_FOTOS:
        K = dict(getrennt=False, grund="keine Nabenebene (zeigerebene_aus_parallaxe < 3 Fotos)"); kl["zeiger.ebenen"] = K; U["zeigerebenen"] = K; return K
    roh = zeiger_ebenen_aus_rohfotos(F, U, kams, bild_laden, V, float(h_n), d_min, bilder_aus=bilder_aus); K = zeiger_ebenen_entscheiden(roh, float(h_n), d_min)
    W = P.setdefault("werte", {})
    for arm, key in (("stunde_sonne", "stunde_b"), ("stunde_mond", "stunde_b_mond"), ("minute_pfeil", "minute_b"), ("minute_gegen", "minute_b_gegen")):
        if arm in K["breiten"]:
            Zg[key] = float(K["breiten"][arm]["wert"])
            W["zeiger." + key] = dict(K["breiten"][arm], typ="mass_m", art="exakt", quelle="zeiger_ebenen_entscheiden: Aussenbreite des Querprofils (halbe Hoehe) in Rohfoto-Orthos der Nabenebene")
    GU = K.get("gegen_umriss") or {}
    if GU.get("profil"):
        # 17.12.2026 P-N: Gegenarm-Umriss (Endstueck) fuer bauteile.zifferblatt_vektor_flaeche; Ende = gesehene Enden (>= 3 Fotos), sonst gegen_r der Zeichenmasken
        Zg["gegen_profil"] = [[s, b] for s, b, _ in GU["profil"]]; Zg["gegen_ende"] = GU.get("ende"); Zg["gegen_kerbe"] = GU.get("kerbe")
        GU["quelle"] = "arm_profil: Querprofil je 2,5-cm-Abschnitt in Rohfoto-Orthos der Nabenebene (Aussenkanten bei halber Hoehe), Median je Abschnitt >= 3 Fotos"
        s_letzt = GU["profil"][-1][0]; s_end = GU.get("ende") or float(Zg.get("gegen_r") or 0.0)
        if s_end > s_letzt + UHR_ARM_PROFIL_DS:
            GU["annahme"] = (f"ANNAHME: zwischen s {s_letzt:.3f} (letzter Abschnitt mit >= {UHR_PUNKTE_MIN_FOTOS} Fotos) und dem Ende {s_end:.3f} m "
                             f"({'gesehene Enden' if GU.get('ende') else 'gegen_r der Zeichenmasken'}) bleibt die letzte gemessene Breite {GU['profil'][-1][1]:.3f} m")
            GU["fotoauftrag"] = (f"Gegenende Minutenzeiger {F.get('id', '')}: mind. {UHR_PUNKTE_MIN_FOTOS} Fotos, in denen das Gegenende NICHT ueber Innenring/Ziffern "
                                 "liegt (Minutenzeiger zwischen 2 und 4 bzw. 8 und 10 Uhr, frontal) - Ende und Kerbe sind sonst verdeckt")
        W["zeiger.gegen_profil"] = dict(wert=Zg["gegen_profil"], n=GU["n_fotos"], typ="profil_m", art="exakt", quelle=GU["quelle"])   # Liste [s, b] in m, kein Einzelmass
    else:
        Zg.pop("gegen_profil", None); Zg.pop("gegen_ende", None); Zg.pop("gegen_kerbe", None)
    kl["zeiger.gegen_umriss"] = GU
    if (K.get("stunde") or {}).get("laenge"):
        St = K["stunde"]; Zg["sonne_abstand"] = float(St["laenge"])
        W["zeiger.sonne_abstand"] = dict(wert=St["laenge"], n=St["n"], mad=St["mad_laenge"], typ="mass_m", art="exakt",
                                         quelle="zeiger_ebenen_entscheiden: Nabe->Sonne mit Laengs-Parallaxe der Stundenebene (vorher Nabenebene angenommen)")
    if not K.get("getrennt"):
        K["fotoauftrag"] = (f"Zeigerebenen {F.get('id', '')}: mind. {UHR_PUNKTE_MIN_FOTOS} Fotos der Uhr von deutlich verschiedenen Standpunkten (links/rechts UND "
                            "steil von unten), beide Zeiger getrennt sichtbar (nicht uebereinander)")
    K["je_foto"] = [{k_: e.get(k_) for k_ in ("foto", "grund", "minute_grund", "g", "g_laengs_sonne", "sonne_rel")} | {a_: ({k2: e[a_][k2] for k2 in ("a", "g_quer", "breite", "kontrast")} if e.get(a_) else None)
                    for a_ in ("stunde", "minute")} for e in roh]
    kl["zeiger.ebenen"] = K; U["zeigerebenen"] = {k_: v_ for k_, v_ in K.items() if k_ != "je_foto"}; return K


def stern_setzen(V0, K):
    """Entscheid K (stern_entscheiden) in die Vektor-Masse V0['zeiger'] schreiben (nabe_strahlen/_r_strahl/_phase; ohne Stern 0/None). Rueckgabe K."""
    if K.get("wert"): V0["zeiger"].update(nabe_strahlen=int(K["wert"]), nabe_r_strahl=float(K["r_spitze"]), nabe_phase=float(K.get("phase") or 0.0),
                                       nabe_spitze_b=float(K.get("spitze_b") or 0.0))
    else: V0["zeiger"].update(nabe_strahlen=0, nabe_r_strahl=None, nabe_phase=None, nabe_spitze_b=None)
    return K


def stern_entscheiden(stimmen, nabe_r, d_min=0.8 * 87 / 1000.0, k_min=None):
    """Nabenstern aus den Stimmen je Foto (stern_polar, Masken und/oder Rohfoto-Orthos): Zackenzahl nur, wenn >= k_min (UHR_PUNKTE_MIN_FOTOS) Fotos GENAU
    dieselbe Zahl messen und das mehr als die Haelfte der Fotos mit Zackenzahl ist; Spitzenradius = Median dieser Fotos (muss > Nabe + d_min sein); Phase =
    Kreismedian dieser Fotos, 'fest' nur wenn alle innerhalb einer Viertel-Zackenteilung liegen (Stern dreht nicht mit den Zeigern), sonst ANNAHME.
    -> dict(wert, r_spitze, phase, phase_quelle, n, je_foto, grund)."""
    k_min = UHR_PUNKTE_MIN_FOTOS if k_min is None else k_min
    st = [s for s in stimmen if s and s.get("n")]; nn = [int(s["n"]) for s in st]
    je = [dict(foto=s.get("foto"), n=int(s.get("n") or 0), r=s.get("r_spitze"), phase=s.get("phase"), spitze_b=s.get("spitze_b"), quelle=s.get("quelle")) for s in stimmen if s]
    if not nn: return dict(wert=0, n=len(je), je_foto=je, grund=f"ANNAHME/ungemessen: in keinem Foto eine Zackenperiode (> {UHR_STERN_MIN_SNR} x Rauschen)")
    w_, c_ = np.unique(nn, return_counts=True); i = int(np.argmax(c_)); nw, cw = int(w_[i]), int(c_[i])
    if cw < k_min or cw * 2 <= len(nn) or (c_ == cw).sum() > 1:
        return dict(wert=0, n=len(je), je_foto=je, grund=f"ANNAHME/ungemessen: Zackenzahl nicht in >= {k_min} Fotos gleich und in der Mehrheit ({dict(zip(w_.tolist(), c_.tolist()))})")
    sel = [s for s in st if int(s["n"]) == nw]; rs = float(np.median([s["r_spitze"] for s in sel]))
    if rs <= nabe_r + d_min: return dict(wert=0, n=len(je), je_foto=je, grund=f"Spitzenradius {rs:.3f} nicht > Nabe {nabe_r:.3f} + d_min")
    per = 360.0 / nw; a_ = np.radians(np.array([s["phase"] for s in sel if s.get("phase") is not None]) * 360.0 / per)
    m_ = float(np.degrees(np.angle(np.mean(np.exp(1j * a_)))) % 360.0) * per / 360.0 if len(a_) else 0.0
    abw = np.abs((np.array([s["phase"] for s in sel if s.get("phase") is not None]) - m_ + 0.5 * per) % per - 0.5 * per) if len(a_) else np.array([per])
    fest = len(a_) >= k_min and float(abw.max()) <= 0.25 * per
    sb_ = [float(s["spitze_b"]) for s in sel if s.get("spitze_b") is not None]
    return dict(wert=nw, r_spitze=round(rs, 4), phase=round(m_, 1), spitze_b=round(float(np.median(sb_)), 4) if sb_ else 0.0, n=len(je), n_einig=cw, je_foto=je,
                phase_quelle=(f"fest: {len(a_)} Fotos innerhalb {abw.max():.1f} Grad" if fest else f"ANNAHME: Phase streut bis {float(abw.max()):.1f} Grad (> 1/4 Zackenteilung) - Kreismedian"))


def ziffer_laeufe(G, px, sg, n, rm, halb=0.45, min_b=0.02):
    """Strichlaeufe der Ziffer n (1..12, Achse 30 n Grad im Ansichtsrahmen) auf der Querlinie im Radius rm: [(t0, t1)] tangential (m), Laeufe < min_b weg."""
    psi = np.radians(30.0 * n); rh = np.array([np.sin(psi), np.cos(psi)]); th = np.array([np.cos(psi), -np.sin(psi)]); N = G.shape[0]
    t = np.arange(-halb, halb, 0.25 * px); P = rm * rh[None] + t[:, None] * th[None]
    qx = np.clip(np.round((sg * P[:, 0] + 0.5 * N * px) / px - 0.5).astype(int), 0, N - 1); qy = np.clip(np.round((0.5 * N * px - P[:, 1]) / px - 0.5).astype(int), 0, N - 1)
    v = np.r_[False, G[qy, qx], False].astype(np.int8); dv = np.diff(v); a = np.flatnonzero(dv == 1); b = np.flatnonzero(dv == -1)
    return [(float(t[i]), float(t[j - 1] + 0.25 * px)) for i, j in zip(a, b) if t[j - 1] + 0.25 * px - t[i] >= min_b]


def strich_mass(G, px, sg, r0, r1, roem):
    """STRICHBREITE UND ABSTAND DIREKT AUS DEN STRICHEN (16.12.2026 P-N Teil 2). KLASSE: Uhr f01 hatte Strich b 0,066 / Abstand s 0,100 (Ziffern duenn, weit
    auseinander), die Striche im Foto sind 0,09 / 0,05 m. Ursache: b und s kamen aus kleinsten Quadraten ueber die GESAMTBREITE je Ziffer (nI b + nVX wv + (k-1) s);
    b und s sind dort nur ueber den Achsenabschnitt getrennt (I..IIII: n (b+s) - s), ein Ausreisser (f01: 'I' weg) oder der Unschaerfesaum (+2 Saum je Ziffer,
    unabhaengig von der Strichzahl) kippt die Aufteilung. Jetzt: auf Querlinien im mittleren Band (r0 + 0,25..0,75 h) die Strichlaeufe der reinen I-Ziffern
    (I, II, III, IIII) - nur Querlinien mit genau so vielen Laeufen wie Strichen (Zeiger/Kabel davor = andere Zahl) -> b = Median der Laufbreiten,
    Teilung = Median der Mittenabstaende, s = Teilung - b. Rueckgabe dict(b, s, teilung, n_striche, n_luecken) oder None (< 6 Striche / < 3 Luecken)."""
    h = r1 - r0; B, T_ = [], []
    for n, t in enumerate(roem, 1):
        if set(t) != {"I"}: continue
        for rm in np.linspace(r0 + 0.25 * h, r1 - 0.25 * h, 5):
            L = ziffer_laeufe(G, px, sg, n, rm)
            if len(L) != len(t): continue
            B += [l1 - l0 for l0, l1 in L]; T_ += [0.5 * (L[k + 1][0] + L[k + 1][1] - L[k][0] - L[k][1]) for k in range(len(L) - 1)]
    if len(B) < 6 or len(T_) < 3: return None
    b = float(np.median(B)); tl = float(np.median(T_))
    return dict(b=b, s=tl - b, teilung=tl, n_striche=len(B), n_luecken=len(T_))


def ziffern_kantenfehler(G_foto, G_modell, px, sg, r0, r1, roem):
    """KANTE-ZU-KANTE je Ziffer (16.12.2026 P-N Teil 2, Rueckprojektions-Pruefung der Ziffernmasse): auf 5 Querlinien im mittleren Band je Ziffer die
    Strichkanten im Foto (Zeichenmaske) und im Modell (gerasterte Vektorflaeche); je Modellkante Abstand zur naechsten Fotokante, Mittel je Ziffer (m).
    Querlinien, deren Fotolaufzahl nicht zur Modelllaufzahl passt, zaehlen nicht (Zeiger/Kabel davor).
    -> liste (12, je Ziffer Fehler oder None)."""
    h = r1 - r0; erg = []
    for n, t in enumerate(roem, 1):
        e_ = []
        for rm in np.linspace(r0 + 0.25 * h, r1 - 0.25 * h, 5):
            Lf = ziffer_laeufe(G_foto, px, sg, n, rm); Lm = ziffer_laeufe(G_modell, px, sg, n, rm)
            if not Lm or len(Lf) != len(Lm): continue
            kf = np.array([k for l in Lf for k in l]); km = np.array([k for l in Lm for k in l])
            e_.append(float(np.mean(np.min(np.abs(km[:, None] - kf[None, :]), 1))))
        erg.append(round(float(np.median(e_)), 4) if e_ else None)
    return erg


def _mass_maske(G, px, X, Y, rr, ra, ri, d_min=0.8 * 87 / 1000.0, richtung=None):
    """Kern von vektor_mass auf EINER Zeichenmaske G (Raster px, X/Y/rr um die Scheibenmitte). richtung fest vorgeben (Einzelfotos) oder None = messen."""
    if G.sum() < 50: return None
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bauteile import ROEMISCH     # I..XII (IIII statt IV), Glyphen = bauteile.zifferblatt_vektor_flaeche
    th_u = np.degrees(np.arctan2(X, Y)) % 360                                # Uhrwinkel, wenn +u = rechts
    st_soll = np.array([sum(2 if c in "VX" else 1 for c in t) for t in ROEMISCH], float)
    band_roh = G & (rr > ri + 0.25 * (ra - ri) - 0.2) & (rr < ra - 0.1 * (ra - ri))
    kor = {}
    for sg in (1, -1):
        m = [band_roh[np.abs((th_u - sg * 30 * n + 180) % 360 - 180) < 13].sum() for n in range(1, 13)]
        kor[sg] = float(np.corrcoef(m, st_soll)[0, 1]) if np.std(m) > 0 else 0.0
    ri_ = (1 if kor[1] >= kor[-1] else -1) if richtung is None else int(richtung); Xv = ri_ * X; th = np.degrees(np.arctan2(Xv, Y)) % 360     # Ansichtsrahmen: Ziffern im Uhrzeigersinn
    # radiales Profil im Ring
    rb = np.arange(ri, ra, px); ib_ = np.floor((rr - ri) / px).astype(int); ok_b = (rr >= ri) & (ib_ < len(rb)) & (rr < ra + px)   # Profil per bincount (schnell, gleich)
    nb_ = np.bincount(ib_[ok_b], minlength=len(rb))[:len(rb)]; gb_ = np.bincount(ib_[ok_b & G], minlength=len(rb))[:len(rb)]; prof = np.where(nb_ > 0, gb_ / np.maximum(nb_, 1), 0.0)
    mid = (rb > ri + 0.25 * (ra - ri)) & (rb < ra - 0.25 * (ra - ri)); p_m = float(np.median(prof[mid])); thr = 0.5 * (p_m + 1.0)
    unter = np.flatnonzero(prof < thr); r_g0 = float(rb[unter[0]]) if len(unter) else ri; r_g1 = float(rb[unter[-1]] + px) if len(unter) else ra
    # Kreise (Randwulst, Kreislinien) = Radien, deren VOLLER Umfang mehr als 1,6 x Plateau gedeckt ist (Ziffern decken jeden Radius hoechstens ~ Plateau), +- 1 Zelle
    kreis_r = np.zeros(len(rb) + 2, bool); kreis_r[1:-1] = prof > 1.6 * p_m; kreis_r = kreis_r[:-2] | kreis_r[1:-1] | kreis_r[2:]
    ib = np.clip(((rr - ri) / px).astype(int), 0, len(rb) - 1); band = G & (rr > ri) & (rr < ra) & ~kreis_r[ib]
    ziff = []; bth, brr = th[band], rr[band]                                # nur Bandpixel (1-D): schneller, gleiche Werte
    for n in range(1, 13):
        d_ = (bth - 30 * n + 180) % 360 - 180; s_ = np.abs(d_) < 14
        if s_.sum() < 10: ziff.append(None); continue
        tq = brr[s_] * np.sin(np.radians(d_[s_])); rq = brr[s_] * np.cos(np.radians(d_[s_]))
        ziff.append(dict(breite=float(np.percentile(tq, 99) - np.percentile(tq, 1)), r0=float(np.percentile(rq, 1)), r1=float(np.percentile(rq, 99))))
    ok_ = [(t, z) for t, z in zip(ROEMISCH, ziff) if z]
    if len(ok_) < 6: return None
    A_ = np.array([[t.count("I"), sum(c in "VX" for c in t), len(t) - 1] for t, _ in ok_], float); w_ = np.array([z["breite"] for _, z in ok_])
    aus_ = []                                                             # robust: bis zu 3 Ausreisser (Kabel, Spiegelung vor einer Ziffer) mit Restfehler > 2 d_min weg
    for _ in range(4):
        x_ = np.linalg.lstsq(A_, w_, rcond=None)[0]; res = np.abs(A_ @ x_ - w_); j = int(np.argmax(res))
        if res[j] <= 2 * d_min or len(w_) <= 6: break
        aus_.append(ok_[j][0]); A_ = np.delete(A_, j, 0); w_ = np.delete(w_, j); ok_ = ok_[:j] + ok_[j + 1:]
    b_m, wv_m, s_m = [float(x) for x in x_]
    z_r0 = float(np.median([z["r0"] for _, z in ok_])); z_r1 = float(np.median([z["r1"] for _, z in ok_]))
    # 16.12.2026 P-N Teil 2: Strich/Abstand direkt aus den Strichlaeufen der I-Ziffern (strich_mass), V/X-Breite dann mit festem b, s je V/X-Ziffer (Median);
    # die Ausgleichsrechnung bleibt nur als Rueckfall (zu wenige saubere Querlinien).
    sm_ = strich_mass(G, px, ri_, z_r0, z_r1, ROEMISCH); strich_quelle = "ausgleich_gesamtbreiten"
    if sm_ and sm_["b"] >= 0.5 * d_min and sm_["s"] > 0:
        b_m, s_m = sm_["b"], sm_["s"]; strich_quelle = f"strichlaeufe ({sm_['n_striche']} Striche, {sm_['n_luecken']} Luecken)"
        wvs = [(z["breite"] - t.count("I") * b_m - (len(t) - 1) * s_m) / sum(c in "VX" for c in t) for t, z in ok_ if any(c in "VX" for c in t)]
        if wvs: wv_m = float(np.median(wvs))
    # Ziffernenden bis an den Wulst (29.11. abends): je Ziffer radiales Deckungsprofil im Fussabdruck (|tangential| < Breite/2) gegen das Profil der Luecken zwischen
    # den Ziffern (30 n + 15 Grad: dort nur Wulst/Kreislinien). Von der Bandmitte nach aussen/innen: Ende, wo die Ziffer abreisst (< 0,35 Kernwert) oder der Wulst
    # beginnt (Luecke > 0,5) - im zweiten Fall beruehrt die Ziffer den Wulst, ihr Ende ist dessen Kante.
    rb2 = np.arange(ri - d_min, ra, px); ib2 = np.clip(((rr - rb2[0]) / px).astype(int), 0, len(rb2) - 1); inr = (rr >= rb2[0]) & (rr < ra)
    ib2r, Gr, thr_, rrr = ib2[inr], G[inr], th[inr], rr[inr]                 # Ring als 1-D-Felder
    def _prof(m):
        m = m[inr] if m.shape == G.shape else m
        n_ = np.bincount(ib2r[m], minlength=len(rb2)); g_ = np.bincount(ib2r[m & Gr], minlength=len(rb2)); return np.where(n_ > 0, g_ / np.maximum(n_, 1), np.nan)
    lk = np.zeros_like(G)
    for n in range(12): lk |= np.abs((th - 30 * n - 15 + 180) % 360 - 180) < 2.5
    p_g = _prof(lk); e0, e1 = [], []
    for (t_, z) in ok_:
        n = ROEMISCH.index(t_) + 1; d_ = (thr_ - 30 * n + 180) % 360 - 180; tq_ = rrr * np.sin(np.radians(d_))
        p_d = _prof((np.abs(d_) < 14) & (np.abs(tq_) < 0.5 * z["breite"])); mid_ = (rb2 >= z["r0"]) & (rb2 <= z["r1"])
        if not np.isfinite(p_d[mid_]).any(): continue
        c_ = float(np.nanmedian(p_d[mid_])); jm = int(np.argmin(np.abs(rb2 - 0.5 * (z["r0"] + z["r1"])))); w_ = []
        for sch in (1, -1):
            j = jm
            while 0 < j < len(rb2) - 1:
                j2 = j + sch
                if not (p_d[j2] >= 0.35 * c_) or p_g[j2] > 0.5: break
                j = j2
            w_.append(rb2[j] + (px if sch > 0 else 0.0))
        e1.append(w_[0]); e0.append(w_[1])
    if len(e0) >= 6: z_r0, z_r1 = float(np.median(e0)), float(np.median(e1))
    # Zeiger (Innenfeld ohne Innenwulst)
    I = G & (rr < ri - d_min); dt = cv2.distanceTransform(I.astype(np.uint8), cv2.DIST_L2, 5) * px
    d1 = np.where(rr > 0.4 * ri, dt, 0); i1 = np.unravel_index(np.argmax(d1), d1.shape); r_sonne = float(d1[i1])
    h_w = float(th[i1]); h_r = float(rr[i1]); sx, sy = Xv[i1], Y[i1]
    # Sonnenkoerper (29.11. abends): groesster Radius um die Mitte mit >= 75 % Umfangsdeckung (der Inkreis der ausgefransten Maske war zu klein)
    ph_ = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    for rho in np.arange(r_sonne, 3 * r_sonne + px, 0.5 * px):
        qx_ = np.round((ri_ * (sx + rho * np.sin(ph_)) + 0.5 * G.shape[1] * px) / px - 0.5).astype(int); qy_ = np.round((0.5 * G.shape[0] * px - (sy + rho * np.cos(ph_))) / px - 0.5).astype(int)
        ok_q = (qx_ >= 0) & (qx_ < G.shape[1]) & (qy_ >= 0) & (qy_ < G.shape[0])
        if not ok_q.all() or G[qy_, qx_].mean() < 0.75: break
        r_sonne = float(rho)
    c0 = np.where(rr < 0.3 * ri, dt, 0); r_nabe = float(c0.max())
    ab = lambda a, b: np.abs((a - b + 180) % 360 - 180)
    # 29.11. abends: Minutenzeiger nahe der Mondachse (Fotos 11:30) wurde mit +-12 Grad um die Gegenachse ausgeblendet -> falscher Winkel. Jetzt nur der aeussere
    # Bereich 0,8..0,98 ri (der Mond endet weiter innen) ohne den Sonnenkegel; reicht das nicht, wie bisher.
    k_s = max(12.0, np.degrees(2.0 * r_sonne / max(h_r, 1e-6)))
    m_ = I & (rr > 0.8 * ri) & (rr < 0.98 * ri) & (ab(th, h_w) > k_s)
    if m_.sum() < 10: m_ = I & (rr > 0.3 * ri) & (rr < 0.98 * ri) & (ab(th, h_w) > 12) & (ab(th, h_w + 180) > 12)
    hh = np.bincount(th[m_].astype(int) % 360, minlength=360).astype(float); hs = np.convolve(np.r_[hh[-2:], hh, hh[:2]], np.ones(5) / 5, "valid")
    a0 = int(np.argmax(hs)); ende = []
    for b in (a0, (a0 + 180) % 360):
        e_ = I & (ab(th, b) < 8) & (rr > 0.55 * ri) & (rr < 0.98 * ri) & (ab(th, h_w) > k_s); ende.append((int(e_.sum()), float(np.percentile(rr[e_], 98)) if e_.sum() > 3 else 0.0, b))
    (m_pf, r_pf, m_w), (m_sw, r_sw, _) = sorted(ende, reverse=True)
    sch = I & (ab(th, m_w) < 6) & (rr > 0.35 * ri) & (rr < 0.6 * ri); b_schaft = float(np.median(2 * dt[sch])) if sch.sum() > 3 else d_min
    # Pfeilspitze: tangentiale Breite nahe der Spitze, Laenge = Strecke mit Breite > 1,8 Schaft
    d_ = (th - m_w + 180) % 360 - 180; s_ = I & (np.abs(d_) < 15) & (rr > 0.5 * ri); tq = rr * np.sin(np.radians(d_)); pf_b, pf_l = 0.0, 0.0
    gesperrt = False
    if s_.sum() > 5:
        rs_ = np.arange(0.5 * ri, min(r_pf, ri - 2.5 * d_min), px); rv_, tv_ = rr[s_], tq[s_]
        br_ = np.array([np.ptp(np.percentile(tv_[np.abs(rv_ - r) < px], [2, 98])) if (np.abs(rv_ - r) < px).sum() > 1 else 0.0 for r in rs_])
        jj = np.flatnonzero(br_ > 1.8 * max(b_schaft, d_min)); lauf_ = [l_ for l_ in np.split(jj, np.flatnonzero(np.diff(jj) > 2) + 1) if len(l_) >= 2] if len(jj) else []
        if lauf_: l_ = lauf_[-1]; pf_b = float(br_[l_].max()); pf_l = float(r_pf - rs_[l_[0]])      # aeusserster breiter Lauf = Pfeilspitze (Basis bis Spitze)
        # Spitze ueber den Innenring hinaus verfolgen (29.11. abends): Querschnitt quer zur Zeigerachse; der Lauf um die Achse darf nur schmaler werden
        # (Pfeilspitze); breiter = Ziffer/Kreis erreicht -> Ende. Kreisradien (Wulst) werden ueberbrueckt, Luecken bis 2 Zellen.
        W_ = max(pf_b, 4 * d_min)
        ax_m = np.array([np.sin(np.radians(m_w)), np.cos(np.radians(m_w))]); pq_ = np.array([ax_m[1], -ax_m[0]]); tt_ = np.arange(-W_, W_ + 1e-9, 0.5 * px)
        wu0, wu1 = ri - d_min, max(r_g0, ri + 0.5 * d_min) + 0.5 * d_min      # Innenwulst (gemessenes Band): Boegen kreuzen die Spitze schraeg -> ueberbruecken
        def _laeufe(r_):
            P_ = r_ * ax_m[None, :] + tt_[:, None] * pq_[None, :]
            qx_ = np.clip(np.round((ri_ * P_[:, 0] + 0.5 * G.shape[1] * px) / px - 0.5).astype(int), 0, G.shape[1] - 1); qy_ = np.clip(np.round((0.5 * G.shape[0] * px - P_[:, 1]) / px - 0.5).astype(int), 0, G.shape[0] - 1)
            v_ = np.r_[False, G[qy_, qx_], False].astype(np.int8); dv_ = np.diff(v_); return list(zip(np.flatnonzero(dv_ == 1), np.flatnonzero(dv_ == -1) - 1))
        # Start = breitester Querschnitt um die Achse zwischen 0,6 ri und dem Innenwulst (Pfeilbasis); von dort darf die Spitze nur schmaler werden
        r_a, w_a, c_a = None, 0.0, 0.0
        for r_ in np.arange(0.6 * ri, wu0, 2 * px):
            for a_, b_ in _laeufe(r_):
                c_ = 0.5 * (tt_[a_] + tt_[b_]); wd = (b_ - a_ + 1) * 0.5 * px
                if abs(c_) <= 0.25 * W_ and a_ > 0 and b_ < len(tt_) - 1 and wd > w_a: r_a, w_a, c_a = float(r_), wd, c_
        if r_a is None: r_a, w_a = max(0.5 * ri, r_pf - 2 * d_min), W_
        w_prev, c_prev, luecke, kreuz, r_tip = w_a, c_a, 0, 0, r_pf; gleich, r_gl, gesperrt = 0, None, False; schritte = 0
        for r_ in np.arange(r_a + px, ra - d_min, px):
            if wu0 <= r_ <= wu1: continue
            lauf = [(a_, b_) for a_, b_ in _laeufe(r_) if abs(0.5 * (tt_[a_] + tt_[b_]) - c_prev) <= 0.5 * w_prev + 2 * px]
            if lauf and any(a_ == 0 or b_ == len(tt_) - 1 for a_, b_ in lauf):    # quer durchgehend = Kreislinie/Wulst: ueberbruecken (hoechstens 3 d_min)
                kreuz += 1
                if kreuz * px > 3 * d_min: break
                continue
            if not lauf:
                luecke += 1
                if luecke * px > d_min: break
                continue
            a_, b_ = min(lauf, key=lambda l: abs(0.5 * (tt_[l[0]] + tt_[l[1]]) - c_prev)); wd = (b_ - a_ + 1) * 0.5 * px
            if wd > w_prev + 3 * px:                                           # breiter als bisher = Ziffer erreicht
                gesperrt = True; break                                         # Spitze laeuft in eine Ziffer: in diesem Foto verdeckt (nur Untergrenze)
            if wd >= w_prev - 0.25 * px:                                       # nicht schmaler: Spitze laeuft nicht weiter zu (radialer Ziffernstrich?)
                r_gl = r_tip if gleich == 0 else r_gl; gleich += 1
                if gleich * px > 0.75 * d_min: r_tip = r_gl; gesperrt = True; break   # verschmilzt mit einem Ziffernstrich: verdeckt
            else: gleich = 0
            w_prev, c_prev, luecke, kreuz, r_tip = min(w_prev, wd), 0.5 * (tt_[a_] + tt_[b_]), 0, 0, max(r_tip, float(r_)); schritte += 1
        gesperrt = gesperrt or schritte == 0                                   # kein einziger Schritt: Spitze ab dem Start nicht verfolgbar (verdeckt)
        if lauf_ and r_tip > r_pf: pf_l = float(r_tip - rs_[l_[0]])            # Pfeil: Basis bis zur verfolgten Spitze
        r_pf = r_tip
    # Sonnenstrahlen
    phi = np.linspace(0, 2 * np.pi, 360, endpoint=False); n_str = 0; r_str = r_sonne
    qx = np.round((sx * ri_ + 1.4 * r_sonne * np.sin(phi) * ri_ + 0.5 * G.shape[0] * px) / px - 0.5).astype(int)
    qy = np.round((0.5 * G.shape[0] * px - (sy + 1.4 * r_sonne * np.cos(phi))) / px - 0.5).astype(int); okq = (qx >= 0) & (qx < G.shape[1]) & (qy >= 0) & (qy < G.shape[0])
    if okq.all():
        prof_s = G[qy, qx].astype(float); fr = float(prof_s.mean())
        if 0.15 < fr < 0.85:
            F_ = np.abs(np.fft.rfft(prof_s - fr)); k_ = np.arange(6, 17); n_str = int(k_[np.argmax(F_[k_])]) if F_[k_].max() > 3 * np.median(F_[1:60]) else 0
            dd = np.hypot(Xv - sx, Y - sy); ring_ = G & (rr < ri - 2.5 * d_min) & (dd > r_sonne) & (dd < 2.2 * r_sonne) & (ab(np.degrees(np.arctan2(-sx, -sy)) % 360, np.degrees(np.arctan2(Xv - sx, Y - sy)) % 360) > 30)
            r_str = float(np.percentile(dd[ring_], 95)) if ring_.sum() > 5 else r_sonne
    # 16.12.2026 P-N (Bildbefund Lauf kurz_20261216_092156: im Foto sitzt auf dem Zeigerdrehpunkt ein STERN (Uhr f00 113205: 8 Zacken), das Modell hatte nur die runde
    # Nabe - die Zeichenmaske trug ihn, der Baukasten las nur den Inkreis 'nabe_r'). Stern = Deckung je Kreis um die Mitte AUSSERHALB der Zeigerkegel (+-10 Grad um
    # Stunden-/Minutenachse und Gegenrichtungen): Zackenspitzen = groesster Radius mit Deckung >= 2 %; Zackenzahl/Phase = staerkste Periode 5..16 auf dem Kreis in
    # halber Zackenhoehe (Kegelwerte = Mittel), nur wenn > 3 x Rauschen. Kein Stern (0): keine Periode oder Zacken < d_min ueber der Nabe.
    # 16.12.2026 P-N Teil 2: Polarprofil um die STERNMITTE (dickste Stelle nahe der Scheibenmitte) statt um die Scheibenmitte - stern_polar (Klasse Parallaxe).
    # Zeiger sperrt stern_polar selbst (Masse ausserhalb der Zacken); feste Kegel um die an der SCHEIBENmitte gemessenen Zeigerwinkel trafen Zacken (f00 Foto 9: 9 statt 8).
    St_ = stern_polar(I, px, ri_, (0.0, 0.0), 0.3 * ri, d_min) or {}
    n_nst, r_nst, ph_nst = int(St_.get('n') or 0), float(St_.get('r_spitze') or r_nabe), float(St_.get('phase') or 0.0)
    # Mond: auf der Gegenachse der Sonne (+- 35 Grad), Minutenzeiger samt Pfeil (senkrechter Abstand <= Pfeilbreite/2 + px) weg; entlang der Achse q, quer p:
    # wo die Querbreite > 2,5 x Schaft (mind. d_min) wird, beginnt der Mond; Radius = halbe groesste Querbreite, Mitte = aeusserer Rand - Radius
    gw = np.radians(h_w + 180); ax_ = np.array([np.sin(gw), np.cos(gw)]); mw_ = np.radians(m_w); amw = np.array([np.sin(mw_), np.cos(mw_)])
    perp_m = np.abs(Xv * amw[1] - Y * amw[0]); auf_m = Xv * amw[0] + Y * amw[1] > 0.3 * ri
    mo = I & (ab(th, h_w + 180) < 35) & (rr > 0.3 * ri) & (rr < 0.98 * ri) & ~(auf_m & (perp_m <= 0.5 * max(pf_b, b_schaft) + px)); mond = None
    q = Xv * ax_[0] + Y * ax_[1]; p = Xv * ax_[1] - Y * ax_[0]; schw = 2.5 * max(b_schaft, d_min)
    if mo.sum() > 10:
        qs = np.arange(0.3 * ri, 0.98 * ri, px); qv_, pv_ = q[mo], p[mo]
        wid = np.array([(np.percentile(pv_[np.abs(qv_ - a) < px], 98) - np.percentile(pv_[np.abs(qv_ - a) < px], 2)) if (np.abs(qv_ - a) < px).sum() > 2 else 0.0 for a in qs])
        dick = np.flatnonzero(wid > schw)
        if len(dick):                                                    # erster zusammenhaengender Lauf von der Mitte aus (der Mond haengt am Zeiger; Boegen der Kreislinie weiter aussen zaehlen nicht)
            lauf_ = [l_ for l_ in np.split(dick, np.flatnonzero(np.diff(dick) > 2) + 1) if len(l_) >= 3]; dick = lauf_[0] if lauf_ else dick[:0]
        if len(dick) >= 3:
            q0, q1 = float(qs[dick[0]]), float(qs[dick[-1]] + px); Rm = 0.5 * float(wid[dick].max()); ms = mo & (q >= q0) & (q <= q1)
            pc = float(np.median(p[ms]))
            # 16.12.2026 P-N (Bildbefund Lauf kurz_20261216_092156: Mond Uhr f00 'falsch orientiert' - Foto 113205: Sichel mit dem RUECKEN zur Mitte, Hoehlung zum
            # Rand, Schaft am Ruecken; Modell: Hoehlung zur Mitte, Schaft quer durch die Hoehlung). Ursache: Mitte = aeusserer Rand - Radius setzt voraus, dass der
            # volle Kreisbogen AUSSEN liegt (Hoehlung innen); bei Hoehlung aussen enden dort nur die Hornspitzen (~0,5 R) -> Mitte ~0,5 R zu weit innen -> die
            # meiste Masse lag 'aussen' der falschen Mitte -> Urteil 'innen'. Jetzt: der RUECKEN ist das Ende der Mittellinie (|p - pc| < 0,25 R), an dem die
            # Sichel Masse hat (die Hoehlung ist auf der Mittellinie leer); Mitte = Ruecken -/+ Radius. Test: tools/test_mond_hoehlung.py.
            mit_ = ms & (np.abs(p - pc) < 0.25 * Rm)
            if mit_.sum() > 2: hoehl = "aussen" if float(np.median(q[mit_])) < 0.5 * (q0 + q1) else "innen"
            else: hoehl = "innen" if (ms & (q > q1 - Rm)).sum() > (ms & (q < q1 - Rm)).sum() else "aussen"     # alter Weg (Mittellinie leer)
            qc = q0 + Rm if hoehl == "aussen" else q1 - Rm; mx, my = qc * ax_[0] + pc * ax_[1], qc * ax_[1] - pc * ax_[0]
            if ms.sum() * px * px >= 4 * d_min * d_min:
                mond = dict(x=float(mx), y=float(my), r=Rm, w=float(np.degrees(np.arctan2(mx, my)) % 360), abstand=float(np.hypot(mx, my)), q0=q0, q1=q1,
                            hoehlung=hoehl)
    r4 = lambda x: round(float(x), 4)
    return dict(richtung=ri_, richtung_korrelation={"+1": round(kor[1], 3), "-1": round(kor[-1], 3)}, ra=r4(ra), ri=r4(ri),
                band=dict(r_g0=r4(r_g0), r_g1=r4(r_g1), rand_aussen=r4(ra - r_g1), rand_innen=r4(r_g0 - ri), plateau=r4(p_m)),
                ziffer=dict(r0=r4(z_r0), r1=r4(z_r1), hoehe=r4(z_r1 - z_r0), b=r4(b_m), wv=r4(wv_m), s=r4(s_m), strich_quelle=strich_quelle, ausreisser=aus_, breiten=[r4(z["breite"]) if z else None for z in ziff]),
                zeiger=dict(stunde_w=r4(h_w), sonne_r=r4(r_sonne), sonne_abstand=r4(h_r), sonne_strahlen=n_str, sonne_r_strahl=r4(r_str),
                            minute_w=float(m_w), minute_r=r4(r_pf), minute_verdeckt=bool(gesperrt), pfeil_basis=r4(r_pf - pf_l) if pf_l > 0 else None, gegen_r=r4(r_sw), pfeil_b=r4(pf_b), pfeil_l=r4(pf_l), schaft_b=r4(b_schaft), nabe_r=r4(r_nabe), nabe_strahlen=int(n_nst), nabe_r_strahl=r4(r_nst) if n_nst else None, nabe_phase=round(ph_nst, 1) if n_nst else None, nabe_stern_snr=St_.get('snr'), nabe_spitze_b=St_.get('spitze_b'), nabe_mitte=St_.get('mitte'),
                            mond=dict({k: (r4(v) if isinstance(v, float) else v) for k, v in mond.items()}, frei=bool(ab(mond["w"], m_w) > 25)) if mond else None),
                quelle="tools/uhren_wandbild.py vektor_mass (Zeichenmaske des Zifferblatts aus den Fotos: schaerfstes Foto + Mehrheit)")


def mond_zeitfenster(frei_grad=25.0, von_h=8, bis_h=18):
    """Uhrzeiten (Minutenraster), zu denen der Minutenzeiger UEBER dem Mond liegt (Mond gegenueber dem Stundenzeiger: Stunde*30 + Minute/2 + 180 Grad;
    Minutenzeiger Minute*6 Grad; 'frei' wie oben: Abstand > frei_grad) -> Liste 'hh:mm-hh:mm' der zu meidenden Fenster zwischen von_h und bis_h Uhr."""
    sperr = []
    for t in range(von_h * 60, bis_h * 60):
        h, m = divmod(t, 60); a = abs(((m * 6.0) - ((h % 12) * 30.0 + m * 0.5 + 180.0) + 180.0) % 360.0 - 180.0)
        sperr.append(a <= frei_grad)
    out = []; i = 0
    while i < len(sperr):
        if sperr[i]:
            j = i
            while j + 1 < len(sperr) and sperr[j + 1]: j += 1
            t0, t1 = von_h * 60 + i, von_h * 60 + j; out.append(f"{t0 // 60:02d}:{t0 % 60:02d}-{t1 // 60:02d}:{t1 % 60:02d}"); i = j + 1
        else: i += 1
    return out


def mond_fotoauftrag(n_frei, n_da, n_fotos):
    return (f"Mond nur in {n_frei} von {n_fotos} guten Fotos frei (in {n_da} erkannt, sonst Minutenzeiger darueber) - mind. {UHR_PUNKTE_MIN_FOTOS} scharfe, "
            "frontale Fotos des Zifferblatts zu einer Uhrzeit, zu der der Minutenzeiger NICHT ueber dem Mond liegt; meiden: " + ", ".join(mond_zeitfenster()))


LAENGEN_UNTERGRENZE = ("zeiger.minute_r", "zeiger.gegen_r")   # zeitunabhaengige Laengen: Verdeckung kuerzt nur -> Untergrenze (12.12.2026)
UHR_PUNKTE_MIN_FOTOS = 3       # Masse als Punkte: mindestens so viele gute Fotos je Mass (Rezept v3, Nutzer 29.11.), sonst bleibt das Gestaltfoto-Mass (Beleg 'zu_wenig')
UHR_PUNKTE_PX = 0.01          # Messraster der Punkte je Foto (m); 2 cm verlor die Pfeilspitze (Flaechenmittel) - Test 8 rot
UHR_FOTO_IOU_MIN = 0.5         # gutes Foto: Ziffernring stimmt mit der Mehrheit der uebrigen Fotos ueberein (IoU)
UHR_MEHRHEIT_REL = 0.1         # Fotos einig: MAD <= max(d_min/2, Wert x 0,1) (07.12.2026, Sued-Sonne 0,27/0,19/0,11 m)
UHR_FOTO_DECKUNG_MIN = 0.9     # gutes Foto: Scheibe zu >= 90 % gedeckt (Randsaum der Entzerrung ist abgetragen, 5x5-Erosion)


def haeufigster(xs, k_min=None):
    """Ganzzahl-Mehrheit (Strahlenzahl) aus >= k_min (UHR_PUNKTE_MIN_FOTOS) Fotos: haeufigster Wert, wenn er in >= k_min Fotos steht UND eindeutig ist;
    sonst gerundeter Median (wie die Laengen: Median, nie der kleinste Wert eines Gleichstands); < k_min Werte -> None (Gestaltfoto bleibt)."""
    # 17.12.2026: EINE Zaehlregel fuer Messung und Masslisten-Tor (massliste_tor.zaehl_mehrheit), damit das Tor Anzahlen nach derselben Regel urteilt
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from massliste_tor import zaehl_mehrheit
    return zaehl_mehrheit(xs, UHR_PUNKTE_MIN_FOTOS if k_min is None else k_min)


UHR_GQ_KERN = ("ziffer.r0", "ziffer.r1")   # Formfamilie der Uhr = Ziffernband; diese Masse muessen aus >= UHR_PUNKTE_MIN_FOTOS guten Fotos stammen


def gestalt_quelle_vektor(V, fotos):
    """GESTALT_QUELLE DES VEKTOR-ZIFFERBLATTS (07.12.2026, Auftrag UHR-VEKTOR; BAUWEISE main1206d zaehlte beide Uhren als 'katalog': die Masse kamen aus
    punkte_mass (Zeichenmaske JE FOTO, Median/MAD), aber niemand schrieb das Feld gestalt_quelle - nur der optionale foto_suche-Umriss (MIT_FOTO_SUCHE_UEBERNAHME,
    Standard aus) haette es gesetzt). Gueltig nur, wenn >= UHR_PUNKTE_MIN_FOTOS gute Fotos (punkte_mass fotos_gut) die Masse tragen, die Kernmasse UHR_GQ_KERN
    (Ziffernband) aus >= so vielen Fotos stammen und die guten Fotos die Mehrheit der Fotos sind, die die Scheibe zeigen (fotos_gesehen, gestalt_quelle.gueltig).
    Masse ohne Mehrheit (Gestaltfoto, zeitveraenderliche Zeiger) stehen offen in 'masse_gestaltfoto'. fotos: Fotonamen in der Reihenfolge des npz (zifferblatt_fotos).
    -> (gestalt_quelle dict oder None, grund)."""
    import gestalt_quelle as GQ
    P = (V or {}).get("punkte") or {}; W = P.get("werte") or {}; gut = P.get("fotos_gut") or []
    fotos = list(fotos or []); namen = [fotos[g["foto"]] if isinstance(g.get("foto"), int) and g["foto"] < len(fotos) else f"foto_{g.get('foto')}" for g in gut]
    if len(gut) < UHR_PUNKTE_MIN_FOTOS:
        return None, f"nur {len(gut)} gute Fotos (punkte_mass, < {UHR_PUNKTE_MIN_FOTOS}); verworfen: {[(f.get('foto'), f.get('iou'), f.get('deckung')) for f in P.get('fotos_verworfen') or []]}"
    kern_fehlt = [k for k in UHR_GQ_KERN if not ((W.get(k) or {}).get("wert") is not None and int((W.get(k) or {}).get("n") or 0) >= UHR_PUNKTE_MIN_FOTOS)]
    if kern_fehlt: return None, f"Kernmasse ohne Mehrheit aus >= {UHR_PUNKTE_MIN_FOTOS} Fotos: {kern_fehlt}"
    ist_foto = lambda v: v.get("wert") is not None and int(v.get("n") or 0) >= UHR_PUNKTE_MIN_FOTOS and "Gestaltfoto" not in str(v.get("grund") or "")
    gq = GQ.messung("uhr_punkte", fotos=namen, n_fotos=len(gut), fotos_gesehen=len(fotos) or None,
                    masse_fotos=sorted(k for k, v in W.items() if ist_foto(v)), masse_gestaltfoto=sorted(k for k, v in W.items() if not ist_foto(v)),
                    quelle="uhren_wandbild.punkte_mass -> vektor_mass -> bauteile.zifferblatt_vektor_flaeche")
    ok, grund = GQ.gueltig(gq)
    return (gq, grund) if ok else (None, grund)


def punkte_mass(Z, V0, d_min=0.8 * 87 / 1000.0):
    """MASSE ALS PUNKTE AUS GUTEN FOTOS (29.11.2026 abends, Rezept v3-rezept B1): Zeichenmaske JE FOTO (npz fotos_gold, zifferblatt_aus_fotos) -> _mass_maske je
    gutem Foto (Scheibe >= UHR_FOTO_DECKUNG_MIN gedeckt, Ziffernring-IoU gegen die Mehrheit der anderen >= UHR_FOTO_IOU_MIN) -> je Mass Median der Fotos nach MAD-Ausreisserschnitt
    (|x - Median| > max(3 x 1,4826 MAD, d_min/2)). Laengen/Groessen gelten fuer alle Fotos (Zeiger drehen sich, Laengen bleiben); Winkel bleiben aus dem Gestaltfoto.
    Schreibt die Mehrheitswerte in V0 (ziffer r0/r1/hoehe/b/wv/s, zeiger sonne_r/sonne_abstand/sonne_r_strahl/minute_r/gegen_r/pfeil_b/pfeil_l/schaft_b/nabe_r, mond r/abstand)
    und gibt den Beleg dict(fotos_gut, fotos_verworfen, werte={mass: dict(wert, n, mad, je_foto)}) zurueck."""
    n = int(Z["fotos_n"]); N = int(Z["fotos_N"]); px = float(Z["fotos_px"]); ra, ri = float(V0["ra"]), float(V0["ri"])
    GG = np.unpackbits(Z["fotos_gold"])[: n * N * N].reshape(n, N, N).astype(bool); DD = np.unpackbits(Z["fotos_deckung"])[: n * N * N].reshape(n, N, N).astype(bool)
    k_ = max(1, int(round(UHR_PUNKTE_PX / px)))                                    # Messraster ~2 cm (Flaechenmittel >= 0,5): 4x schneller, Mindestmass 7 cm = 3,5 Zellen
    if k_ > 1:
        N2 = N // k_; GG = np.array([cv2.resize(g_[:N2 * k_, :N2 * k_].astype(np.float32), (N2, N2), interpolation=cv2.INTER_AREA) >= 0.5 for g_ in GG])
        DD = np.array([cv2.resize(g_[:N2 * k_, :N2 * k_].astype(np.float32), (N2, N2), interpolation=cv2.INTER_AREA) >= 0.999 for g_ in DD]); N, px = N2, px * k_
    g = (np.arange(N) + 0.5) * px - 0.5 * N * px; X, Y = np.meshgrid(g, -g); rr = np.hypot(X, Y); inn = rr <= ra; ring = (rr > ri + d_min) & (rr < ra - d_min)
    t_ = max(1, int(round(0.5 * d_min / px))); E_tol = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * t_ + 1, 2 * t_ + 1))
    gut, verw, M = [], [], []; Sg = np.sum(GG & DD, 0, dtype=np.int16); Sd = np.sum(DD, 0, dtype=np.int16)
    for i in range(n):
        dk = DD[i][inn].mean()
        st = (Sg - (GG[i] & DD[i])) / np.maximum(Sd - DD[i], 1) >= 0.5             # Mehrheit der uebrigen Fotos
        # 07.12.2026 (UHR-VEKTOR, Uhr Sued f01): IoU MIT LAGETOLERANZ d_min/2 (wie stimme_tol in zifferblatt_aus_fotos: "Versatz zaehlt nicht als Widerspruch").
        # Das Tor soll falsche/zerfallene Masken verwerfen (anderes Bild, Schatten statt Ziffern: IoU < 0,2), nicht 2-3 cm Restversatz nach ECC - die Masse je Foto
        # (radiale Profile, Breiten je Sektor) haengen davon nicht ab. Ohne Toleranz fiel das scharfe Sued-Foto od_08 bei IoU 0,497 heraus (mit Toleranz 0,63); Zerfall (falsches Bild) bleibt < 0,45.
        a_ = cv2.dilate((GG[i] & ring).astype(np.uint8), E_tol).astype(bool) & ring; b_ = cv2.dilate((st & ring).astype(np.uint8), E_tol).astype(bool) & ring
        iou = float((a_ & b_).sum() / max((a_ | b_).sum(), 1))
        if dk < UHR_FOTO_DECKUNG_MIN or iou < UHR_FOTO_IOU_MIN: verw.append(dict(foto=i, deckung=round(float(dk), 3), iou=round(iou, 3))); continue
        try: Vi = _mass_maske(GG[i] & DD[i] & inn, px, X, Y, rr, ra, ri, d_min, richtung=V0["richtung"])
        except Exception as e_: verw.append(dict(foto=i, fehler=f"{type(e_).__name__}: {e_}")); continue
        if Vi is None: verw.append(dict(foto=i, grund="keine Zeichen")); continue
        gut.append(dict(foto=i, deckung=round(float(dk), 3), iou=round(iou, 3))); M.append(Vi)
    werte = {}; klassen = {}          # klassen: nicht-numerische Mehrheiten (Mond-Hoehlung, Stern ja/nein), nicht im Massliste-Tor
    g0 = next((Vi for g_, Vi in zip(gut, M) if g_["foto"] == 0), None)          # Foto 0 = Gestaltfoto (schaerfstes ganzes, liefert die Zeiger)
    def mehrheit(name, xs, x0=None):
        m = _mehrheit(name, xs)
        if m is None and x0 is not None and np.isfinite(x0) and x0 > 0:          # keine Mehrheit (Zeiger: andere Uhrzeit, Spitze ueber einer Ziffer) -> Gestaltfoto
            werte[name].update(wert=round(float(x0), 4), grund=werte[name].get("grund", "") + "; Gestaltfoto"); return float(x0)
        return m
    def _mehrheit(name, xs):
        xs = np.array([x for x in xs if x is not None and np.isfinite(x) and x > 0], float)
        if len(xs) < UHR_PUNKTE_MIN_FOTOS: werte[name] = dict(wert=None, n=int(len(xs)), je_foto=[round(float(x), 4) for x in xs], grund="zu_wenig"); return None
        m = float(np.median(xs)); mad = float(np.median(np.abs(xs - m))); k = np.abs(xs - m) <= max(3 * 1.4826 * mad, 0.5 * d_min)
        # 07.12.2026 (UHR-VEKTOR, Sued f01 mit 3 guten Fotos: Sonne 0,27 / 0,19 / 0,11 m - ein Foto mit Zeigerschatten statt Zeigern): bei wenigen Fotos schneidet
        # der MAD-Schnitt nie (MAD = mittlerer Abstand); streuen die Fotos weiter als max(d_min/2, UHR_MEHRHEIT_REL x Wert), sind sie UNEINIG -> keine Mehrheit
        # (Gestaltfoto). Stand f00 (10 Fotos) bleibt unveraendert (groesste MAD/Grenze 0,87 bei pfeil_l). Test tools/test_uhr_gestalt_quelle.py Teil G.
        if mad > max(0.5 * d_min, UHR_MEHRHEIT_REL * abs(m)):
            werte[name] = dict(wert=None, n=int(len(xs)), mad=round(mad, 4), je_foto=[round(float(x), 4) for x in xs], grund="uneinig"); return None
        if k.sum() < UHR_PUNKTE_MIN_FOTOS: werte[name] = dict(wert=None, n=int(k.sum()), mad=round(mad, 4), je_foto=[round(float(x), 4) for x in xs], grund="keine_mehrheit"); return None
        m = float(np.median(xs[k]))
        werte[name] = dict(wert=round(m, 4), n=int(k.sum()), mad=round(mad, 4), je_foto=[round(float(x), 4) for x in xs]); return m
    for k_ in ("r0", "r1", "b", "wv", "s"):
        m = mehrheit("ziffer." + k_, [Vi["ziffer"][k_] for Vi in M])
        if m is not None: V0["ziffer"][k_] = round(m, 4)
    V0["ziffer"]["hoehe"] = round(V0["ziffer"]["r1"] - V0["ziffer"]["r0"], 4)
    for k_ in ("sonne_r", "sonne_abstand", "sonne_r_strahl", "minute_r", "gegen_r", "pfeil_b", "pfeil_l", "schaft_b", "nabe_r"):
        x0 = None if g0 is None or (k_ == "minute_r" and g0["zeiger"].get("minute_verdeckt")) else g0["zeiger"][k_]
        m = mehrheit("zeiger." + k_, [Vi["zeiger"][k_] for Vi in M if not (k_ == "minute_r" and Vi["zeiger"].get("minute_verdeckt"))], x0)   # verdeckte Spitze zaehlt nicht
        if m is None and k_ == "minute_r":                                     # Spitze im Gestaltfoto verdeckt, < 3 freie Fotos: Median der freien, wenn >= jede Untergrenze
            frei = [Vi["zeiger"]["minute_r"] for Vi in M if not Vi["zeiger"].get("minute_verdeckt")]; unten = [Vi["zeiger"]["minute_r"] for Vi in M if Vi["zeiger"].get("minute_verdeckt")]
            if len(frei) >= 2 and float(np.median(frei)) >= max(unten or [0.0]) - 0.5 * d_min:
                m = float(np.median(frei)); werte["zeiger.minute_r"].update(wert=round(m, 4), grund=f"nur {len(frei)} freie Fotos (unter {UHR_PUNKTE_MIN_FOTOS}), >= Untergrenzen {[round(u, 3) for u in unten]}")
        if k_ in ("minute_r", "gegen_r"):                                      # 12.12.2026: auch Gegenzeiger (Massliste-Tor: Sued gegen_r 0,0 bei Fotos bis 1,57 m); 11.12.2026 Nutzerbefund (Zeiger viel zu klein): Zeigerlaenge ist ZEITUNABHAENGIG, Verdeckung/Abschneiden kuerzt sie nur
            alle_ = [Vi["zeiger"][k_] for Vi in M if Vi["zeiger"].get(k_)]      # -> der LAENGSTE Wert aller guten Fotos ist die beste Schaetzung (Untergrenzen zaehlen mit), nie die Mehrheit der gekappten
            if alle_ and (m is None or m < max(alle_) - 0.5 * d_min) and max(alle_) <= ra - d_min:
                m = float(max(alle_)); werte.setdefault("zeiger." + k_, {}).update(wert=round(m, 4), grund=f"laengster Wert aller {len(alle_)} guten Fotos (Zeigerlaenge zeitunabhaengig; Mehrheit/Gestaltfoto war kuerzer)")
        if m is not None: V0["zeiger"][k_] = round(m, 4)
    ns_ = [Vi["zeiger"]["sonne_strahlen"] for Vi in M if Vi["zeiger"].get("sonne_strahlen")]           # Strahlenzahl: haeufigster Wert (>= 3 Fotos)
    # 07.12.2026 (UHR-VEKTOR, Sued f01 mit 3 guten Fotos: Strahlen 13/9/6 -> np.argmax nahm bei Gleichstand den KLEINSTEN Wert 6): haeufigster eindeutiger
    # Wert aus >= UHR_PUNKTE_MIN_FOTOS Fotos, sonst gerundeter Median; < 3 Werte -> Gestaltfoto (haeufigster()).
    ns_w = haeufigster(ns_)
    if ns_w is not None: V0["zeiger"]["sonne_strahlen"] = ns_w
    werte["zeiger.sonne_strahlen"] = dict(wert=V0["zeiger"]["sonne_strahlen"], n=len(ns_), je_foto=[int(x) for x in ns_], typ="anzahl",   # Zaehlgroesse (Stueck), nie Meter
                                          **({} if ns_w is not None else {"grund": "zu_wenig; Gestaltfoto"}))
    # 16.12.2026 P-N: Nabenstern nur mit Beleg aus >= UHR_PUNKTE_MIN_FOTOS Fotos (Zackenzahl haeufigster Wert, Spitzenradius Mehrheit); sonst KEIN Stern gebaut
    # (nichts aus einem Foto erfinden) und klassen['nabe.stern'] sagt warum. Die Phase dreht sich nicht mit den Zeigern (Stern fest auf der Achse? ANNAHME,
    # nur Gestaltfoto) - der Bau nimmt die Phase des Gestaltfotos.
    # 16.12.2026 P-N Teil 2: Stimmen je Foto (stern_polar um die Sternmitte) -> stern_entscheiden (>= 3 Fotos genau gleiche Zackenzahl + Mehrheit); die Kette
    # ergaenzt danach Stimmen aus Rohfoto-Orthos der Uhrenmitte (nabenstern_aus_rohfotos in zifferblaetter) und entscheidet neu.
    st_ = [dict(foto=int(g_["foto"]), quelle="maske", n=int(Vi["zeiger"].get("nabe_strahlen") or 0), r_spitze=Vi["zeiger"].get("nabe_r_strahl"), phase=Vi["zeiger"].get("nabe_phase"), spitze_b=Vi["zeiger"].get("nabe_spitze_b"))
           for g_, Vi in zip(gut, M)]
    klassen["nabe.stern"] = stern_setzen(V0, stern_entscheiden(st_, float(V0["zeiger"]["nabe_r"]), d_min))
    if klassen["nabe.stern"].get("wert"):
        mehrheit("zeiger.nabe_r_strahl", [s["r_spitze"] for s in st_ if s["n"] == klassen["nabe.stern"]["wert"]])   # Beleg fuers Massliste-Tor (Wert setzt stern_setzen)
    mb = mehrheit("zeiger.pfeil_basis", [Vi["zeiger"].get("pfeil_basis") for Vi in M], (g0 or {}).get("zeiger", {}).get("pfeil_basis"))   # Basis im Innenfeld: in jedem Foto sichtbar
    if mb is not None and V0["zeiger"]["minute_r"] - mb > d_min: V0["zeiger"]["pfeil_l"] = round(V0["zeiger"]["minute_r"] - mb, 4); V0["zeiger"]["pfeil_basis"] = round(mb, 4)
    mo = V0["zeiger"].get("mond")
    if mo:
        m0 = (g0 or {}).get("zeiger", {}).get("mond") or {}
        Mf = [Vi["zeiger"]["mond"] for Vi in M if (Vi["zeiger"].get("mond") or {}).get("frei")]       # Mond frei = > 25 Grad vom Minutenzeiger (sonst schneidet dessen Streifen ihn an)
        m0 = m0 if m0.get("frei") else {}
        # 16.12.2026 P-N: Hoehlung (Sichel-Orientierung) aus ALLEN Fotos mit erkanntem Mond (die Seite ist auch bei angeschnittener Sichel lesbar), Mehrheit >= UHR_PUNKTE_MIN_FOTOS;
        # sonst bleibt das Gestaltfoto und der Wert heisst ANNAHME (eine Orientierung aus einem Foto ist nicht belegt).
        hl_ = [Vi["zeiger"]["mond"].get("hoehlung") for Vi in M if (Vi["zeiger"].get("mond") or {}).get("hoehlung")]
        hz_ = {h_: hl_.count(h_) for h_ in set(hl_)}; hb_ = max(hz_, key=hz_.get) if hz_ else None
        if hb_ is not None and hz_[hb_] >= UHR_PUNKTE_MIN_FOTOS and hz_[hb_] > len(hl_) / 2:
            mo["hoehlung"] = hb_; klassen["mond.hoehlung"] = dict(wert=hb_, n=len(hl_), je_foto=hl_)
        else: klassen["mond.hoehlung"] = dict(wert=mo.get("hoehlung"), n=len(hl_), je_foto=hl_, grund="ANNAHME: zu_wenig/uneinig; Gestaltfoto")
        mr = mehrheit("mond.r", [m_["r"] for m_ in Mf], m0.get("r")); ma = mehrheit("mond.abstand", [m_["abstand"] for m_ in Mf], m0.get("abstand"))
        if mr is not None: mo["r"] = round(mr, 4)
        if ma is not None: w_ = np.radians(mo["w"]); mo["abstand"] = round(ma, 4); mo["x"], mo["y"] = round(ma * np.sin(w_), 4), round(ma * np.cos(w_), 4)
        # P-D 16.12.2026 (Kurzkette kurz_20261216_092156, MASSLISTE TOR ROT 2/48 = mond.r + mond.abstand Uhr f00 aus 1 Foto): KEIN Messfehler des Tors -
        # der Minutenzeiger lag in 9 von 11 guten Fotos (alle gegen 11:30 aufgenommen) ueber dem Mond (der Mond steht gegenueber dem Stundenzeiger). Klasse
        # 'zeitveraenderliche Verdeckung': das Mass bleibt ROT, aber mit Ursache und Fotoauftrag (Uhrzeiten, zu denen der Mond frei ist) statt nur '1 Foto'.
        if len(Mf) < UHR_PUNKTE_MIN_FOTOS:
            n_da = sum(1 for Vi in M if (Vi["zeiger"].get("mond") or {}))
            fa = mond_fotoauftrag(len(Mf), n_da, len(M))
            for k_ in ("mond.r", "mond.abstand"):
                if k_ in werte: werte[k_].update(verdeckung=dict(frei=len(Mf), mond_gesehen=n_da, fotos=len(M), grund="Minutenzeiger ueber dem Mond (< 25 Grad)"), fotoauftrag=fa)
    # 06.12.2026 (Fleck auto12051636#2): Zeigerstellung je gutem Foto als BELEG der Klasse 'zeitveraenderlich' (Stellung aus EINEM Foto, andere Fotos andere
    # Uhrzeit) - nur Beleg, die Winkel bleiben aus dem Gestaltfoto (bauteile.uhr_zeiger_kapseln -> elemente.json 'zeitveraenderlich' -> abweichungsfinder)
    stellung = {k_: [round(float(Vi["zeiger"][k_]), 1) for Vi in M if Vi["zeiger"].get(k_) is not None] for k_ in ("stunde_w", "minute_w")}
    # 11.12.2026 Masslisten-Tor: Rohwerte bekommen Foto-IDs und Semantik, damit ein
    # generisches Tor nicht aus verkürzten Wertlisten oder Eigennamen raten muss.
    def foto_wert(Vi, name):
        if name == "ziffer.hoehe": return Vi["ziffer"].get("r1", 0.0) - Vi["ziffer"].get("r0", 0.0)
        p_, k_ = name.split(".", 1)
        v_ = Vi.get(p_, {})
        if p_ == "mond":                                                      # 12.12.2026: der Mond haengt unter zeiger.mond und zaehlt nur 'frei' (wie die Mehrheit oben) -
            v_ = (Vi.get("zeiger") or {}).get("mond") or {}                    # vorher Vi['mond'] = nichts -> je_foto_daten leer -> Massliste-Tor '0 Werte aus 0 Fotos'
            if not v_.get("frei"): return None
        for t_ in k_.split("."): v_ = v_.get(t_) if isinstance(v_, dict) else None
        return v_
    luecken = []                                                              # KLASSE stiller Eingabeverlust Messung -> Tor: Mass mit Mehrheitswerten, aber ohne Fotowerte am Tor
    for name, dat in werte.items():
        samples = []
        for g_, Vi in zip(gut, M):
            x_ = foto_wert(Vi, name)
            if x_ is not None and np.isfinite(x_):
                s_ = dict(foto=int(g_["foto"]), wert=float(x_))
                if name in LAENGEN_UNTERGRENZE: s_["glaubwuerdig"] = bool(x_ <= float(V0["ra"]) - d_min)
                samples.append(s_)
        dat["je_foto_daten"] = samples
        if int(dat.get("n") or 0) > len(samples): luecken.append(f"{name}: n {dat.get('n')} > {len(samples)} Fotowerte mit Foto-ID")
        dat["art"] = "untergrenze" if name in LAENGEN_UNTERGRENZE else "exakt"
        # 17.12.2026 Typfeld (massliste_tor): alle uebrigen Eintraege entstehen in mehrheit() bzw. den Laengen-Zweigen oben = Laengen in m;
        # Zaehlgroessen setzen typ='anzahl' an ihrer Entstehungsstelle (sonne_strahlen). Kein Raten aus dem Namen.
        dat.setdefault("typ", "mass_m")
        if name in LAENGEN_UNTERGRENZE: dat["obergrenze"] = round(float(V0["ra"]) - d_min, 4)
    for l_ in luecken: print(f"FEHLER MESSPFAD-LUECKE (punkte_mass): {l_} - das Massliste-Tor saehe weniger Fotos als die Messung")
    return dict(fotos_gut=gut, fotos_verworfen=verw, werte=werte, klassen=klassen, stellung_je_foto=stellung, **({"messpfad_luecken": luecken} if luecken else {}), quelle="uhren_wandbild.punkte_mass (Zeichenmaske je Foto, Median nach MAD-Schnitt)")


def maske_aus_flaeche(polys, ra, px=0.01):
    """Polygone (Liste n x 2 in m um die Scheibenmitte, Loecher gerade/ungerade bzw. manifold3d to_polygons) -> bool-Raster der Scheibe (Zelle px, Mitte = Rastermitte)."""
    N = int(np.ceil(2 * (ra + 0.05) / px)); return konturen_raster([np.asarray(p, float) for p in polys if len(p) >= 3], N, px)


def druck_pruefung(maske, px, d_min=0.8 * 87 / 1000.0, massstab=87.0, insel_mm2=UHR_INSEL_MM2, steg_anteil=UHR_STEG_ANTEIL, ri=None):
    """DRUCKBAR-PRUEFUNG der erhabenen Zeichenflaeche einer Uhr (29.11.2026): Inseln = zusammenhaengende Teile < insel_mm2 im Druck; Stege = Flaeche, die eine
    Oeffnung mit 0,9 d_min nicht uebersteht (Teile schmaler als ~0,8 mm), Anteil an der Zeichenflaeche. ROT wenn eine Insel oder Steganteil > steg_anteil.
    ri (Innenradius, m; Maske = Scheibe um die Rastermitte): Zeiger-Teile = Teile im Innenfeld (r < ri - d_min) - Zeiger, Sonne, Mond haengen an der Nabe, also
    genau EIN Teil; mehr = Zeiger zerrissen (Raster 1129 032940: Minutenzeiger in Stuecken) = ROT.
    Rueckgabe dict(ok, inseln, steg_anteil, steg_teile, zeiger_teile, flaeche_m2, grund)."""
    M_ = maske.astype(np.uint8); A_min = insel_mm2 * 1e-6 * massstab * massstab
    n, lab, st, _ = cv2.connectedComponentsWithStats(M_, connectivity=8); fl = st[1:, cv2.CC_STAT_AREA] * px * px; inseln = int((fl < A_min).sum())
    k = max(3, int(round(0.9 * d_min / px)) | 1); E = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    weg = maske & ~cv2.morphologyEx(M_, cv2.MORPH_OPEN, E).astype(bool); sa = float(weg.sum() / max(maske.sum(), 1))
    n2, _, st2, _ = cv2.connectedComponentsWithStats(weg.astype(np.uint8), connectivity=8); steg_teile = int((st2[1:, cv2.CC_STAT_AREA] * px * px >= 0.25 * d_min * d_min).sum())
    gr = ([f"{inseln} Inseln < {insel_mm2:g} mm2"] if inseln else []) + ([f"Stege < 0,8 mm: {sa * 100:.1f} % der Zeichenflaeche (> {steg_anteil * 100:.0f} %)"] if sa > steg_anteil else [])
    zt = None
    if ri is not None:
        N_ = maske.shape[0]; g_ = (np.arange(N_) + 0.5) * px - 0.5 * N_ * px; rr_ = np.hypot(*np.meshgrid(g_, g_))
        n3, _, st3, _ = cv2.connectedComponentsWithStats((maske & (rr_ < ri - d_min)).astype(np.uint8), connectivity=8)
        zt = int((st3[1:, cv2.CC_STAT_AREA] * px * px >= A_min).sum())
        if zt > 1: gr.append(f"Zeiger zerrissen: {zt} Teile im Innenfeld (Soll 1, alles an der Nabe)")
    return dict(ok=not gr, inseln=inseln, steg_anteil=round(sa, 4), steg_teile=steg_teile, zeiger_teile=zt, flaeche_m2=round(float(maske.sum() * px * px), 4), grund="; ".join(gr))


def scheiben_in_einzelfotos(fein, fid, raster, u, z, ra, rand=1.0, min_st=0.7):
    """Je entzerrtem Einzelfoto (fein/ortho_<fid>_einzeln/*.png, Raster wie das Wandbild) die Scheibe um (u, z) mit Radius ra (m) +- 12 % suchen (Kreis-Hough im
    Suchfenster +- rand m: die Einzelbilder liegen bis 0,85 m gegeneinander versetzt), Kantenstuetze >= min_st. Liefert je Foto dict(foto, im, cx, cy, r, stuetze) in Pixeln."""
    import glob
    c = float(raster["zelle"]); cx0 = (float(u) - float(raster["u0"])) / c; cy0 = (float(raster["z1"]) - float(z)) / c; R0 = ra / c; m_ = int((ra + rand) / c)
    for f in sorted(glob.glob(os.path.join(fein, f"ortho_{fid}_einzeln", "*.png"))):
        im = cv2.imread(f)
        if im is None: continue
        x0, y0 = max(0, int(cx0) - m_), max(0, int(cy0) - m_); A = im[y0:int(cy0) + m_, x0:int(cx0) + m_]
        if A.size == 0: continue
        g = cv2.cvtColor(A, cv2.COLOR_BGR2GRAY); s = min(1.0, 500.0 / max(A.shape[:2])); gs = cv2.GaussianBlur(cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), (5, 5), 1.2)
        C = cv2.HoughCircles(gs, cv2.HOUGH_GRADIENT, dp=1, minDist=3, param1=110, param2=15, minRadius=int(0.88 * R0 * s), maxRadius=int(1.12 * R0 * s) + 1)
        if C is None: continue
        kan = cv2.Canny(gs, 40, 110); st, cx, cy, r = max(((stuetze(kan, a_, b_, r_), a_, b_, r_) for a_, b_, r_ in C[0][:40]), key=lambda t: t[0])
        if st < min_st: continue
        yield dict(foto=os.path.basename(f)[:-4], im=im, cx=x0 + cx / s, cy=y0 + cy / s, r=r / s, stuetze=float(st))


UHR_MITTE_BLICK_GRAD = 60.0     # Uhr-Mitte aus Fotos: nur Fotos, deren Blick hoechstens so schraeg auf die Wand faellt (Ellipse noch >= halb so breit wie hoch)
UHR_MITTE_FOTOS_MAX = 40        # Uhr-Mitte aus Fotos: hoechstens so viele Fotos (groesste Scheibe zuerst; Rechenzeit)
UHR_MITTE_SCHRITT_M = 0.01      # Uhr-Mitte aus Fotos: Feinraster der Suche (u, z) in m; grob 5 x, Tiefe w grob 10 x / fein 2,5 x


def _kreis_welt(F, u, z, w, r, n_t=120):
    """Aussenkreis (Radius r) mit Mitte (u, z) auf der Tiefe w vor der Fassadenebene F (o, d, n aus fassaden.json) -> Weltpunkte (K, n_t, 3); u, z, w Arrays (K,)."""
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); t = np.linspace(0, 2 * np.pi, n_t, endpoint=False)
    uu = np.asarray(u, float)[:, None] + r * np.cos(t)[None]; zz = np.asarray(z, float)[:, None] + r * np.sin(t)[None]; ww = np.asarray(w, float)[:, None] + 0 * uu
    return np.stack([o[0] + uu * d[0] + ww * n[0], o[1] + uu * d[1] + ww * n[1], zz], -1)


def mitte_aus_fotos(F, U, kams, bild_laden, w0=0.0, tol_px=2.0):
    """UHR-MITTE AUS FOTOKANTEN (09.12.2026, Planschritt G3). KLASSE: Lage eines Bauteils aus EINEM Bild. Das feine Wandbild ist auf EIN Bezugsfoto gezogen
    (fassade_fein: 'Massstab und Lage = Bezugsfoto auf der Modellebene ... Masse ueber foto_mass'); main() nahm Mitte u/z daraus (Kreis-Hough, 2 cm Raster).
    Einzelfoto-Rauschen der Mitte ist ~0,12 m (MAD je Foto, Schwabentor 09.12.), dazu Parallaxe, wenn der Ring nicht in der Messflaeche liegt, und welches Foto
    Bezug ist, wechselt von Lauf zu Lauf -> Nord-Uhr z 31,83..32,37 in den Laeufen 21.11.-09.12., Sued-Uhr 18 cm unter der Fotomitte (Fleck #4 Sued).
    JETZT: der Aussenkreis (Radius aus dem Wandbild) wird mit jeder SfM-Kamera in die ROHFOTOS projiziert (keine Entzerrung), Kantenstuetze = Anteil der
    Kreispunkte mit Canny-Kante in tol_px; gesucht wird die EINE Mitte (u, z) und Tiefe w, deren Summe der Stuetzen ueber alle Fotos am groessten ist
    (Gitter grob -> fein, Fenster +- foto_suche.RAND_M um Wandbild-Mitte und Messflaeche w0) = Triangulation ueber alle Blickrichtungen zugleich.
    Gueltig nur: >= foto_suche.MIN_FOTOS Fotos mit Stuetze >= foto_suche.LAENGE_MIN aus >= MIN_FOTOS Standpunkten, Tiefe nicht am Fensterrand, und die
    Summe ist hoeher als am Wandbild-Kreis (sonst bleibt das Wandbild, Grund im Ergebnis). Rueckgabe dict(ok, grund, u, z, w, n_fotos, n_gut, standpunkte,
    stuetze_neu, stuetze_alt, z_streuung, z_se, je_foto)."""
    import foto_suche as FS
    r = 0.5 * float(U["d_aussen"]); n = np.asarray(F["n"], float); u0, z0 = float(U["u"]), float(U["z"])
    P0 = _kreis_welt(F, [u0], [z0], [w0], r)[0]; M0 = P0.mean(0); cos_min = np.cos(np.radians(UHR_MITTE_BLICK_GRAD)); K = []
    for nm, k in kams.items():
        v = M0 - np.asarray(k.C, float); h = np.linalg.norm(v[:2])
        if h < 1e-6 or float(-(v[:2] @ n) / h) < cos_min: continue
        x, y, zc = k.proj(P0)
        if (zc <= 0).any() or x.min() < 0 or y.min() < 0 or x.max() >= k.W or y.max() >= k.H: continue
        rpx = 0.5 * float(x.max() - x.min())
        if rpx >= 25: K.append((rpx, nm))                                  # 25 px = zifferblatt_beleg min_r (12er-Teilung pruefbar)
    K.sort(reverse=True); D = []
    for rpx, nm in K[:UHR_MITTE_FOTOS_MAX]:
        b = bild_laden(nm)
        if b is None: continue
        kan = cv2.Canny(cv2.GaussianBlur(b, (5, 5), 1.2), 40, 110)              # wie main() (Canny 40/110 nach Gauss 5x5)
        D.append((nm, kams[nm], cv2.distanceTransform((kan == 0).astype(np.uint8), cv2.DIST_L2, 3)))
    erg = dict(ok=False, n_fotos=len(D), wandbild=dict(u=u0, z=z0, w=round(float(w0), 3)))
    if len(D) < FS.MIN_FOTOS: return dict(erg, grund=f"nur {len(D)} Fotos sehen die ganze Scheibe (< {FS.MIN_FOTOS})")

    def stuetzen(g, weich=True):                                           # g (K, 3) = u, z, w -> (Fotos, K); weich: Gauss der Kantendistanz (sigma tol_px,
        S = np.zeros((len(D), len(g)))                                     # eindeutiges Maximum auch auf dem Plateau 'Kante innerhalb tol_px'), sonst Anteil <= tol_px
        for a in range(0, len(g), 4000):
            P = _kreis_welt(F, g[a:a + 4000, 0], g[a:a + 4000, 1], g[a:a + 4000, 2], r)
            for i, (_, k, dt) in enumerate(D):
                x, y, zc = k.proj(P); xi = np.clip(np.round(x).astype(int), 0, dt.shape[1] - 1); yi = np.clip(np.round(y).astype(int), 0, dt.shape[0] - 1)
                dd = dt[yi, xi]; S[i, a:a + 4000] = ((np.exp(-0.5 * (dd / tol_px) ** 2) if weich else (dd <= tol_px)) * (zc > 0)).mean(1)
        return S

    def gitter(m, schritt, halb):
        ax = [m[j] + schritt[j] * np.arange(-halb[j], halb[j] + 1) for j in range(3)]
        return np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    s = UHR_MITTE_SCHRITT_M; R = FS.RAND_M
    gs = (5 * s, 5 * s, 10 * s); hg = tuple(int(round(R / q)) for q in gs)
    g = gitter((u0, z0, w0), gs, hg); S = g[np.argmax(stuetzen(g).sum(0))]
    gf = (s, s, 2.5 * s); g = gitter(S, gf, (5, 5, 4)); SS = stuetzen(g); i = int(np.argmax(SS.sum(0))); b = g[i]
    sw = SS[:, i]; alt_w = stuetzen(np.array([[u0, z0, w0]]))[:, 0]                  # weich: Wahl + Vergleich alt/neu
    sb = stuetzen(b[None], weich=False)[:, 0]; alt = stuetzen(np.array([[u0, z0, w0]]), weich=False)[:, 0]   # Anteil: Bericht + 'gut'
    gz = gitter(b, (2 * s, s, 0.0), (int(round(0.1 / s)), int(round(0.4 / s)), 0)); Sz = stuetzen(gz)  # je Foto beste z bei der gemeinsamen Tiefe (Streuung)
    bz = gz[np.argmax(Sz, 1), 1]; gut = sb >= FS.LAENGE_MIN
    ns = FS.standpunkte([D[j][1].C for j in range(len(D)) if gut[j]])
    zs = bz[gut]; mad = float(1.4826 * np.median(np.abs(zs - np.median(zs)))) if len(zs) else float("nan")
    # FOTOHAELFTEN (Tiefe und Hoehe haengen ueber den Blickwinkel zusammen; die Streuung je Foto bei fester Tiefe sieht das nicht): gemeinsamer Fit getrennt
    # fuer jedes zweite Foto (A) und den Rest (B), mittleres Gitter um die Loesung (u +-10 s, z +-30 s, w +-30 s in 2 s / 2 s / 5 s); SE >= |zA - zB| / 2.
    gh = gitter(b, (2 * s, 2 * s, 5 * s), (5, 15, 6)); Sh = stuetzen(gh); ia = np.arange(len(D)) % 2 == 0
    hA, hB = gh[np.argmax(Sh[ia].sum(0))], gh[np.argmax(Sh[~ia].sum(0))]; se_h = 0.5 * float(np.max(np.abs(hA[:2] - hB[:2])))
    erg.update(u=round(float(b[0]), 3), z=round(float(b[1]), 3), w=round(float(b[2]), 3), n_gut=int(gut.sum()), standpunkte=int(ns),
               stuetze_neu=round(float(sb.mean()), 3), stuetze_alt=round(float(alt.mean()), 3), z_streuung=round(mad, 3),
               z_se=round(max(mad / np.sqrt(max(1, len(zs))), se_h), 3), haelften=dict(A=[round(float(q), 3) for q in hA], B=[round(float(q), 3) for q in hB]),
               je_foto=[dict(foto=D[j][0], stuetze_neu=round(float(sb[j]), 3), stuetze_alt=round(float(alt[j]), 3), z_bestes=round(float(bz[j]), 3)) for j in range(len(D))])
    if gut.sum() < FS.MIN_FOTOS or ns < FS.MIN_FOTOS:
        return dict(erg, grund=f"nur {int(gut.sum())} Fotos mit Kantenstuetze >= {FS.LAENGE_MIN} aus {ns} Standpunkten (< {FS.MIN_FOTOS})")
    if abs(float(b[2]) - w0) >= R - 1e-9: return dict(erg, grund=f"Tiefe w {b[2]:+.2f} am Rand des Suchfensters (+-{R} m um die Messflaeche) - nicht bestimmt")
    if sw.sum() <= alt_w.sum(): return dict(erg, grund=f"Fotokreis stuetzt nicht besser als der Wandbild-Kreis ({sb.mean():.3f} <= {alt.mean():.3f})")
    return dict(erg, ok=True, grund=(f"Aussenkreis in {len(D)} Rohfotos ({int(gut.sum())} gut, {ns} Standpunkte): Kantenstuetze {alt.mean():.2f} -> {sb.mean():.2f}, "
                                     f"Mitte u {u0:.3f} -> {b[0]:.3f}, z {z0:.3f} -> {b[1]:.3f} (Streuung je Foto {mad:.3f} m, Fotohaelften z {hA[1]:.3f}/{hB[1]:.3f}), Tiefe w {b[2]:+.3f}"))


def mitte_setzen(U, F, objekt, fein, kam_):
    """Kettenschritt: Uhr-Mitte u/z aus den Fotos (mitte_aus_fotos) statt aus dem Wandbild; Wandbild-Werte bleiben als U['mitte_wandbild'], Messung in
    U['mitte_fotos']. Fehlt der Beleg (zu wenige Fotos, Tiefe offen, Absturz), bleibt das Wandbild und die Zeile 'ROT UHR-MITTE' nennt den Grund (nicht still)."""
    from wandbild_daten import messflaeche_w
    try:
        if "kams" not in kam_:
            import foto_suche as FS
            kam_["kams"], kam_["bild"], _ = FS.kameras_objekt(objekt, os.path.dirname(os.path.abspath(fein)))
        M = mitte_aus_fotos(F, U, kam_["kams"], kam_["bild"], w0=float(messflaeche_w(F, U["z"])))
    except Exception as e_:
        M = dict(ok=False, grund=f"Absturz {type(e_).__name__}: {e_}")
    U["mitte_fotos"] = {k: v for k, v in M.items()}
    if M.get("ok"):
        U["mitte_wandbild"] = dict(u=U["u"], z=U["z"]); U["u"], U["z"] = M["u"], M["z"]
        U["quelle"] = U.get("quelle", "") + "; Mitte u/z aus dem Aussenkreis in den Rohfotos (mitte_aus_fotos)"
        print(f"{F.get('id')}: UHR-MITTE aus Fotos: {M['grund']}")
    else:
        print(f"{F.get('id')}: ROT UHR-MITTE nicht aus Fotos belegt - bleibt Wandbild (Bezugsfoto) u {U['u']:.3f} z {U['z']:.3f}: {M.get('grund')}")
    return M


def beleg_aus_einzelfotos(fein, fid, raster, u, z, ra, f0=0.55, f1=0.97, min_fotos=3, mehrheit=0.5, rand=None):
    """ZIFFERBLATT-BELEG AUS EINZELFOTOS (24.11.2026, Lauf 1122x: Uhr f01 im Mosaik verworfen, 12er-Teilung 1,14 < 1,2 - das feine Wandbild setzt die Scheibe aus
    mehreren Fotos zusammen, unteres Drittel aus einem Foto mit ausgewaschenem/versetztem Ring (Naht quer durch die Ziffern), dazu Zeiger mit Sonne/Mond im Ring 0,55-0,66 R).
    Je Einzelfoto, das die GANZE Scheibe zeigt (>= 97 % der Scheibe belegt), zifferblatt_beleg mit demselben Tor (keine Schwelle gesenkt); Uhr belegt, wenn
    >= min_fotos Fotos die Scheibe zeigen und mehr als mehrheit davon die 12er-Teilung belegen. Zeiger stehen in jedem Foto anders, Nahtfehler gibt es im Einzelfoto nicht.
    Rueckgabe dict(ok, n, n_ok, verh_median, fotos=[(foto, verh, ok)], grund)."""
    c = float(raster["zelle"]); E = []
    for D in scheiben_in_einzelfotos(fein, fid, raster, u, z, ra, rand=ra * 0.4 if rand is None else rand):
        g = cv2.cvtColor(D["im"], cv2.COLOR_BGR2GRAY); cx, cy, r = D["cx"], D["cy"], D["r"]
        t = np.linspace(0, 2 * np.pi, 180, endpoint=False); rr_ = np.linspace(0.1, 1.0, 10) * r
        X = np.round(cx + np.outer(rr_, np.cos(t))).astype(int); Y = np.round(cy - np.outer(rr_, np.sin(t))).astype(int); H, W = g.shape
        ok_ = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
        if ok_.mean() < 0.97 or (g[Y[ok_], X[ok_]] > 0).sum() < 0.97 * X.size: continue        # Scheibe nicht ganz im Foto (Rand/Leere des Einzelbilds)
        b = zifferblatt_beleg(g, cx, cy, r, f0, f1); E.append((D["foto"], b["verh"], b["ok"]))
    n, n_ok = len(E), sum(e[2] for e in E); vm = float(np.median([e[1] for e in E])) if E else 0.0
    ok = n >= min_fotos and n_ok > mehrheit * n
    grund = "" if ok else (f"nur {n} Einzelfotos zeigen die ganze Scheibe (< {min_fotos})" if n < min_fotos else f"12er-Teilung nur in {n_ok} von {n} Einzelfotos (Mehrheit noetig)")
    return dict(ok=bool(ok), n=n, n_ok=int(n_ok), verh_median=round(vm, 2), fotos=E, grund=grund)


def zifferblatt_aus_fotos(fein, fid, raster, U, aus, px=0.8 * 87 / 1000.0 / 3, rand=1.0, min_fotos=3, mehrheit=0.5, w_ring=0.10, w_feld=0.06, hoch=0.07, zeiger=True, min_deckung=0.6):
    """ZIFFERBLATT-RELIEF AUS DEM WANDBILD (21.11.2026, Nutzerbild: Uhr nur flacher Kreis; Katalog-Ziffern sind verboten - kein Baukasten).
    Je entzerrtem Einzelfoto (fein/ortho_<fid>_einzeln) die Scheibe suchen (Kreis-Hough, Radius = gemessener Aussenradius +- 12 %, Suchfenster +- rand m: die Einzelbilder
    liegen bis 0,85 m gegeneinander versetzt), auf die Scheibe normieren (Mitte, Radius) und die Zeichen ausschneiden (zeichen_maske: Minderheit gegen den Zonengrund, seit 24.11.2026 statt Goldfarbe).
    Feste Teile (Ziffernring, Randwulst: r >= Innenradius) = Mehrheit von >= min_fotos Fotos (Kabel/Spiegelung fallen heraus).
    Zeiger (r < Innenradius) bewegen sich zwischen den Fotos -> aus dem SCHAERFSTEN Foto (zeiger=True; Uhrzeit dieses Fotos).
    Hoehen ueber der Wandflaeche: Innenfeld w_feld, Ziffernring w_ring, Gold + hoch (ANNAHME 6 / 10 / +7 cm = 0,7 / 1,15 / +0,8 mm im Druck).
    Schreibt aus (.npz wie relief_einsatz: rel, a, t, n, u0, z0, px + scheibe d_aussen) und aus.jpg; Rueckgabe dict oder None."""
    c = float(raster["zelle"]); ra = 0.5 * float(U["d_aussen"]); ri = 0.5 * float(U["d_innen"]) if U.get("d_innen") else 0.66 * ra
    # 24.11.2026 (Kette: Ziffern nur Kleckse): Gestalt im Raster des Wandbilds (c, 1 cm) bestimmen - bei px = 2 cm war ein 5-cm-Ziffernstrich nur 2-3 Zellen breit und die
    # ECC-Ausrichtung/Mehrheit verschmierte ihn; erst am Ende auf px fuer das Relief verkleinern (Flaechenmittel >= 0,5).
    px_aus = float(px); S = np.ceil((ra + 0.06) / px_aus) * px_aus; N = int(np.floor(2 * S / min(px_aus, c))); px = 2 * S / N     # feines Raster deckt genau dieselbe Flaeche
    # (floor: px >= 1 cm, sonst d_min/px = 7,02 -> druckbar rundet auf 9 statt 7 Zellen und schliesst die Luecken)
    g_ = (np.arange(N) + 0.5) * px - S; X, Y = np.meshgrid(g_, -g_); rr = np.hypot(X, Y); inn = rr <= ra
    K = []
    for D in scheiben_in_einzelfotos(fein, fid, raster, U["u"], U["z"], ra, rand=rand):
        im, cx, cy, r = D["im"], D["cx"], D["cy"], D["r"]; k_ = r / (ra / c)                     # Scheibe dieses Fotos -> Normraster (Mitte, Radius gleich)
        B = cv2.remap(im, (cx + X / c * k_).astype(np.float32), (cy - Y / c * k_).astype(np.float32), cv2.INTER_LINEAR, borderValue=(0, 0, 0))
        # 24.11.2026 (Uhr Sued f01: nur 2 Fotos zeigten die GANZE Scheibe -> kein Zifferblatt, nur Ring): Teilfotos (>= min_deckung der Scheibe) zaehlen mit, die
        # Stimme je Pixel nur unter den Fotos, die ihn zeigen (deckung); Gestalt-Foto bleibt ein ganzes (falls vorhanden).
        dk = cv2.erode(((B.sum(2) > 0) & inn).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)        # Randsaum der Entzerrung weg
        if dk[inn].mean() < min_deckung: continue
        sch = float(cv2.Laplacian(cv2.cvtColor(B, cv2.COLOR_BGR2GRAY).astype(np.float32), cv2.CV_32F)[dk].var())
        K.append(dict(foto=D["foto"], schaerfe=sch, stuetze=D["stuetze"], gold=zeichen_maske(B, rr, ri, ra, gueltig=dk), bild=B, deckung=dk, ganz=bool(dk[inn].mean() >= 0.97)))
    if len(K) < min_fotos: return None
    K.sort(key=lambda k: (not k["ganz"], -k["schaerfe"])); ref = cv2.GaussianBlur(cv2.cvtColor(K[0]["bild"], cv2.COLOR_BGR2GRAY), (0, 0), 1.0).astype(np.float32)
    grad = lambda g: cv2.GaussianBlur(cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), 2.0)
    for k in K[1:]:                                                       # Feinausrichtung auf das schaerfste Foto (ECC affin): die Einzelbilder sind leicht verschert/verdreht entzerrt
        gk = cv2.GaussianBlur(cv2.cvtColor(k["bild"], cv2.COLOR_BGR2GRAY), (0, 0), 1.0).astype(np.float32); k["ecc"] = False
        # 24.11.2026 (1122x f01): Grauwert-ECC scheitert zwischen Fotos verschiedener Anstriche (altes Foto: schwarzer Ring, neu: grau/blau) -> zweiter Versuch auf dem
        # Kantenbetrag (Ziffern-/Randkanten sind farbunabhaengig)
        for a_, b_ in ((ref, gk), (grad(ref), grad(gk))):
            try:
                mk = (inn & K[0]["deckung"] & k["deckung"]).astype(np.uint8)
                M = np.eye(2, 3, dtype=np.float32); _, M = cv2.findTransformECC(a_, b_, M, cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5), mk, 5)
                k["bild"] = cv2.warpAffine(k["bild"], M, (N, N), flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP)
                k["deckung"] = cv2.warpAffine(k["deckung"].astype(np.uint8), M, (N, N), flags=cv2.INTER_NEAREST + cv2.WARP_INVERSE_MAP).astype(bool) & inn
                k["gold"] = zeichen_maske(k["bild"], rr, ri, ra, gueltig=k["deckung"]) & k["deckung"]; k["ecc"] = True; break
            except cv2.error: pass
    K = [K[0]] + [k for k in K[1:] if k.get("ecc")]
    if len(K) < min_fotos: return None
    n_dk = np.sum([k["deckung"] for k in K], 0); stimme = np.sum([k["gold"] & k["deckung"] for k in K], 0) / np.maximum(n_dk, 1)
    # 24.11.2026 (Kette: Ziffern verwaschen): die reine Mehrheit der ausgerichteten Fotos verschmiert die Striche (Restversatz 1-3 cm nach ECC, unschaerfere Fotos
    # mit breiteren Goldsaeumen) - die Stimmkarte zeigte Doppelkonturen. Jetzt: GESTALT aus dem schaerfsten Foto, BESTAETIGT durch die Mehrheit mit Toleranz
    # (Goldmaske je Foto um tol aufgeweitet: Versatz zaehlt nicht als Widerspruch); wo das schaerfste Foto verdeckt ist (Kabel, Spiegelung), traegt eine klare
    # Mehrheit (>= 0,6) der anderen. Kabel/Spiegelungen eines Fotos fallen weiter heraus (keine Mehrheit).
    tk = max(1, int(round(0.02 / px))); Et = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * tk + 1, 2 * tk + 1))
    stimme_tol = np.sum([cv2.dilate(k["gold"].astype(np.uint8), Et).astype(bool) & k["deckung"] for k in K], 0) / np.maximum(n_dk, 1)
    fest = (K[0]["gold"] | (stimme >= max(0.6, mehrheit))) & (stimme_tol >= mehrheit) & (n_dk >= 2) & (rr >= ri - 2 * px) & inn      # >= 2 Fotos je Pixel
    zg = (K[0]["gold"] & (rr < ri - 2 * px)) if zeiger else np.zeros_like(fest)
    fest = cv2.morphologyEx(fest.astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))).astype(bool)   # 1-px-Loecher (Rauschen) schliessen
    # Randwulst an den GEMESSENEN Kreisen (Aussen- und Innenkreis mit Kantenstuetze, uhren_wandbild main): Breite = Mindestmass, nach innen bzw. mittig; keine Formannahme
    # ueber die gemessenen Kreise hinaus. Ohne gemessenen Innenkreis kein Innenwulst.
    d_min = 0.8 * 87 / 1000.0; wulst = (rr <= ra) & (rr >= ra - d_min)
    if U.get("d_innen"): wulst |= np.abs(rr - ri) <= 0.5 * d_min
    gz = druckbar(fest | zg, px) & inn; gold_f = (gz | wulst) & inn
    # 25.11.2026 (Nutzer: Uhr der Kette 1122zd "verrauscht, ein bisschen verpixelt"; der gedruckte Stand 17.11. war glatt): bisher baute bauteile.uhren_aus_json
    # das Zifferblatt als HOEHENFELD im Relief-Raster (2,32 cm = 0,27 mm H0) - jeder Zeichenrand eine Treppe aus Zellstufen mit schraegen Dreiecken dazwischen,
    # dazu das Randrauschen der Einzelpixel. Jetzt zusaetzlich VEKTORKONTUREN (geglaettet innerhalb der Fototoleranz, subpixel, vereinfacht) -> relief_einsatz.koerper_uhr
    # extrudiert sie senkrecht (glatte Kanten, gerade Flanken). Guard verletzt -> keine Konturen, der Bau nimmt das Hoehenfeld wie bisher.
    tol, tol_einzeln = foto_toleranz(K, rr, ri, inn, px); P = konturen_aus_maske(gz, px, tol); kg = konturen_guard(P, gz, px)
    if px_aus > px + 1e-9:                                                 # Relief-Raster px_aus: Flaechenmittel >= 0,5 (kein zweites druckbar: s. u.)
        Nn = int(round(2 * S / px_aus)); gn_ = (np.arange(Nn) + 0.5) * px_aus - S; Xn, Yn = np.meshgrid(gn_, -gn_); rrn = np.hypot(Xn, Yn); innn = rrn <= ra
        grob = cv2.resize(gold_f.astype(np.float32), (Nn, Nn), interpolation=cv2.INTER_AREA) >= 0.5
        wn = (rrn <= ra) & (rrn >= ra - d_min); wn |= (np.abs(rrn - ri) <= 0.5 * d_min) if U.get("d_innen") else False
        # Kein druckbar im groben Raster: es wirkt in ungeraden Zellenzahlen um die Mittellinie - ein 2-Zellen-Lauf eines 7-cm-Strichs wurde auf 3 Zellen neben der Mitte
        # verbreitert und schloss die 4-cm-Luecke (Test Teil 1: 57 % offen). Ein Strich >= d_min (fein) bedeckt im Raster d_min/3 stets >= 3 Zellenmitten (Teil 2 prueft).
        gold = (grob | wn) & innn; px_r, rr_r, inn_r = px_aus, rrn, innn
    else: gold, px_r, rr_r, inn_r = gold_f, px, rr, inn
    rel = np.where(rr_r > ri, w_ring, w_feld) + hoch * gold; rel[~inn_r] = 0.0
    erg = dict(rel=rel.astype(np.float32), px=px_r, d_aussen=2 * ra, d_innen=2 * ri, gold_anteil=float(gold[inn_r].mean()), fotos=[k["foto"] for k in K], zeiger_foto=K[0]["foto"] if zeiger else "",
               w_ring=float(w_ring), w_feld=float(w_feld), hoch=float(hoch), wulst_innen=bool(U.get("d_innen")), d_min=float(d_min),
               toleranz=float(tol), toleranz_einzeln=tol_einzeln, kontur_guard=kg)
    if kg["ok"] and P: erg.update(kontur_xy=np.vstack(P).astype(np.float32), kontur_n=np.array([len(p) for p in P], np.int32))
    # 29.11.2026 (Nutzer: Vektor-Ziffern/Zeiger zu klein gegen V3-Druck): Zeichenmaske JE FOTO mitgeben (fein, ausgerichtet, ganze Scheibe inkl. Ring) -> punkte_mass
    # misst Ziffern, Zeigerlaengen bis zur Spitze (auch im Ring), Sonne/Mond je Foto und nimmt die Mehrheit (Median/MAD) - Zeiger bewegen sich, ihre Laengen nicht.
    erg.update(fotos_gold=np.packbits(np.array([k["gold"] for k in K], bool)), fotos_deckung=np.packbits(np.array([k["deckung"] for k in K], bool)),
               fotos_n=len(K), fotos_N=N, fotos_px=float(px), fotos_schaerfe=np.array([k["schaerfe"] for k in K], np.float32))
    vis = K[0]["bild"].copy(); vis[gold_f] = (0, 215, 255); vis[~inn] = (60, 60, 60)
    bl = [K[0]["bild"], vis, cv2.cvtColor((np.clip(stimme, 0, 1) * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)]
    if kg["ok"] and P:                                                     # 4. Bild: Vektorkontur (glatt gezeichnet) ueber dem Gestalt-Foto
        vk = (0.45 * K[0]["bild"]).astype(np.uint8); f_ = 4; S_ = 0.5 * N * px
        for p in P: cv2.polylines(vk, [np.round(np.c_[(p[:, 0] + S_) / px - 0.5, (S_ - p[:, 1]) / px - 0.5] * 2 ** f_).astype(np.int32)], True, (0, 230, 255), 1, cv2.LINE_AA, shift=f_)
        bl.append(vk)
    cv2.imwrite(aus[:-4] + ".jpg", np.hstack(bl))
    return erg


def zifferblaetter(od, fein, uhren, px=0.8 * 87 / 1000.0 / 3, kam_=None, objekt=None):
    """Fuer jede Uhr in uhren (dict wie audit/uhren_auto.json) das Zifferblatt-Relief rechnen -> audit/uhr_<fid>_<k>.npz, Eintrag U['zifferblatt'] (relativ zu audit/).
    px (24.11.2026) = Mindestmass / 3 (2,32 cm = 0,27 mm H0): ein Strich mit genau Mindestbreite sind 3 Zellen. Bei 2 cm wurde ein 7-cm-Strich auf 5 Zellen = 10 cm
    gerundet (druckbar wirkt in ungeraden Zellenzahlen um die Mittellinie) und schloss die Luecken zwischen den Ziffernstrichen."""
    FF = {f["id"]: f for f in json.load(open(os.path.join(fein, "fassaden.json")))["fassaden"]}; n = 0; F_fass = FF
    for fid, F in uhren.items():
        R_ = (FF.get(fid) or {}).get("raster")
        for k, U in enumerate(F.get("uhren", [])):
            if not R_: continue
            aus = os.path.join(od, "audit", f"uhr_{fid}_{k}.npz"); E = zifferblatt_aus_fotos(fein, fid, R_, U, aus, px=px)
            if E is None: U["zifferblatt_fehlt"] = "weniger als 3 Einzelfotos zeigen die ganze Scheibe"; print(f"{fid}: Uhr {k}: kein Zifferblatt ({U['zifferblatt_fehlt']})"); continue
            pe = float(E["px"]); S = 0.5 * E["rel"].shape[0] * pe
            np.savez_compressed(aus, rel=E["rel"], a=np.asarray(F["o"], float), t=np.asarray(F["d"], float), n=np.asarray(F["n"], float), u0=float(U["u"]) - S, z0=float(U["z"]) - S, px=pe,
                                d_aussen=E["d_aussen"], d_innen=E["d_innen"], gold_anteil=E["gold_anteil"],
                                **{k_: E[k_] for k_ in ("w_ring", "w_feld", "hoch", "wulst_innen", "d_min", "toleranz", "kontur_xy", "kontur_n",
                                                         "fotos_gold", "fotos_deckung", "fotos_n", "fotos_N", "fotos_px", "fotos_schaerfe") if k_ in E})   # 25.11.2026: Vektorkontur (relief_einsatz.koerper_uhr)
            U["kontur"] = dict(toleranz_m=round(E["toleranz"], 4), **E["toleranz_einzeln"], **E["kontur_guard"], polygone=int(len(E.get("kontur_n", []))))
            U["zifferblatt"] = os.path.basename(aus); U["zifferblatt_fotos"] = E["fotos"]; U["zeiger_foto"] = E["zeiger_foto"]; U["gold_anteil"] = round(E["gold_anteil"], 3); n += 1
            try:                                                           # 29.11.2026: Masse fuer den Vektor-Baukasten + Druckbar-Pruefung beider Varianten (Wahl: tools/uhr_variante.py)
                U["vektor"] = vektor_mass(aus)
                if objekt is not None and U["vektor"] is not None:      # 16.12.2026 P-N Teil 2: Nabenstern auch aus Rohfoto-Orthos der Uhrenmitte (Masken: nur ganze Scheiben)
                    try:
                        kam_ = {} if kam_ is None else kam_
                        if "kams" not in kam_:
                            import foto_suche as FS
                            kam_["kams"], kam_["bild"], _ = FS.kameras_objekt(objekt, os.path.dirname(os.path.abspath(fein)))
                        K_ = nabenstern_ergaenzen(U["vektor"], U, F_fass[fid], kam_["kams"], kam_["bild"], E["fotos"], bilder_aus=aus[:-4] + "_nabe.jpg")
                        print(f"{fid}: Uhr {k}: Nabenstern " + (f"{K_['wert']} Zacken, Spitze {K_['r_spitze']:.3f} m ({K_['n_einig']} Fotos einig, Phase {K_['phase_quelle']})" if K_.get("wert")
                                                               else f"NICHT gebaut: {K_.get('grund')}") + f" - Quellen {K_['quellen']}")
                    except Exception as e_:
                        print(f"{fid}: Uhr {k}: ROT Nabenstern aus Rohfotos Absturz {type(e_).__name__}: {e_} - es bleibt der Entscheid der Masken")
                    try:                                                   # 16.12.2026 P-N Teil 3: Sonne am Stundenzeiger aus Rohfoto-Orthos der Zeigerebene
                        if "kams" in (kam_ or {}):
                            S_ = sonne_ergaenzen(U["vektor"], U, F_fass[fid], kam_["kams"], kam_["bild"], bilder_aus=aus[:-4] + "_sonne.jpg")
                            U["zeigerebene"] = getattr(sonne_aus_rohfotos, "zeigerebene", None)
                            print(f"{fid}: Uhr {k}: Sonne " + (f"{S_['wert']} Strahlen, Scheibe {S_['sonne_r']:.3f} m, Spitze {S_['r_spitze']:.3f} m ({S_['n_einig']} Fotos einig)" if S_.get("wert")
                                                              else f"OHNE Strahlen: {S_.get('grund')}") + f", Abstand Nabe->Sonne {S_.get('abstand')} m ({S_.get('n_abstand')} Fotos), Zeigerebene {U['zeigerebene']}")
                    except Exception as e_:
                        print(f"{fid}: Uhr {k}: ROT Sonne aus Rohfotos Absturz {type(e_).__name__}: {e_} - es bleibt die Masken-Messung")
                    try:                                                   # 17.12.2026 P-N: Stunden- und Minutenzeiger je eigene Ebene + Breite je Arm (Parallaxe)
                        if "kams" in (kam_ or {}) and U.get("zeigerebene"):
                            Z_ = zeiger_ebenen_ergaenzen(U["vektor"], U, F_fass[fid], kam_["kams"], kam_["bild"], bilder_aus=aus[:-4] + "_zeigerebenen.jpg")
                            print(f"{fid}: Uhr {k}: Zeigerebenen " + ("GETRENNT" if Z_.get("getrennt") else "NICHT getrennt (Fotoauftrag)") +
                                  f" - {Z_.get('grund')}; Minute {Z_.get('minute')}, Stunde {Z_.get('stunde')}, Breiten {Z_.get('breiten')}")
                            GU_ = Z_.get("gegen_umriss") or {}
                            print(f"{fid}: Uhr {k}: Gegenarm-Umriss " + (f"{len(GU_['profil'])} Abschnitte bis s {GU_['profil'][-1][0]:.3f} ({GU_['n_fotos']} Fotos), Stab {GU_.get('b_stab')}, "
                                                                        f"max {GU_.get('b_max')} ab s {GU_.get('s_breit')}, Ende {GU_.get('ende')} ({GU_.get('n_ende')} Fotos gesehen)"
                                                                        + (f"; {GU_['annahme']}" if GU_.get("annahme") else "") if GU_.get("profil")
                                                                        else f"NICHT gemessen ({GU_.get('n_fotos', 0)} Fotos) - Gegenarm als Stab"))
                    except Exception as e_:
                        print(f"{fid}: Uhr {k}: ROT Zeigerebenen Absturz {type(e_).__name__}: {e_} - Zeiger bleiben in EINER Ebene")
                gqv_, gqg_ = gestalt_quelle_vektor(U["vektor"], E["fotos"])          # 07.12.2026 UHR-VEKTOR: Feld gestalt_quelle der Vektor-Masse (BAUWEISE)
                U.pop("gestalt_quelle_vektor", None); U.pop("gestalt_quelle_vektor_fehlt", None)
                if gqv_: U["gestalt_quelle_vektor"] = gqv_
                else: U["gestalt_quelle_vektor_fehlt"] = gqg_
                print(f"{fid}: Uhr {k}: gestalt_quelle Vektor " + (f"gueltig ({gqg_})" if gqv_ else f"FEHLT ({gqg_})"))
                import uhr_variante as UV_; D_ = UV_.druck_beide(aus, U["vektor"]); U["druck_raster"], U["druck_vektor"] = D_.get("raster"), D_.get("vektor")
                print(f"{fid}: Uhr {k}: Vektor-Masse (Ziffern {U['vektor']['ziffer']['hoehe']:.2f} m hoch, Strich {U['vektor']['ziffer']['b']:.3f} m, Stunde {U['vektor']['zeiger']['stunde_w']:.0f} Grad, "
                      f"Minute {U['vektor']['zeiger']['minute_w']:.0f} Grad); druckbar Raster {U['druck_raster'].get('ok')} ({U['druck_raster'].get('grund')}), Vektor {(U['druck_vektor'] or {}).get('ok')}")
            except Exception as e_:
                U["vektor_fehler"] = f"{type(e_).__name__}: {e_}"; print(f"{fid}: Uhr {k}: Vektor-Masse FEHLER {U['vektor_fehler']} - es bleibt das Raster")
            print(f"{fid}: Uhr {k}: Zifferblatt aus {len(E['fotos'])} Einzelfotos (Gold {E['gold_anteil'] * 100:.0f} % der Scheibe, Zeiger aus {E['zeiger_foto']}) -> {aus}; "
                  + (f"Vektorkontur {len(E['kontur_n'])} Polygone, Fototoleranz {E['toleranz'] * 100:.1f} cm, IoU {E['kontur_guard']['iou']:.2f}" if "kontur_n" in E else f"KEINE Vektorkontur (Guard: {E['kontur_guard']['grund']}) -> Hoehenfeld"))
    return n


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--nur_zifferblatt":          # vorhandene audit/uhren_auto.json um die Zifferblaetter ergaenzen (ohne neue Erkennung)
        ap = argparse.ArgumentParser(); ap.add_argument("uhren_json"); ap.add_argument("fein"); a = ap.parse_args(sys.argv[2:])
        J = json.load(open(a.uhren_json)); n = zifferblaetter(os.path.dirname(os.path.dirname(os.path.abspath(a.uhren_json))), a.fein, J); json.dump(J, open(a.uhren_json, "w"), indent=1); return 0 if n else 3
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("fein"); ap.add_argument("--elemente", required=True); ap.add_argument("--aus")
    ap.add_argument("--stimmen", type=int, default=3); ap.add_argument("--min_stuetze", type=float, default=0.85, help="21.11.: echte Uhr 98-100 %%, Scheinkreis im Erkerbild 77 %%"); a = ap.parse_args()
    od = os.path.dirname(os.path.abspath(a.objekt)); aus = a.aus or os.path.join(od, "audit", "uhren_auto.json")
    E = json.load(open(a.elemente))["fassaden"]; FF = {f["id"]: f for f in json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]}; erg = {}; bilder = []; n_uhr = 0; kam_ = {}
    for fid, F in E.items():
        kand = [e for e in F.get("elemente", []) if e.get("klasse") == "uhr" and e.get("stimmen", 0) >= a.stimmen and e.get("stimmen", 0) >= 0.4 * max(1, e.get("gesehen", 1))]
        if not kand or fid not in FF: continue
        im = cv2.imread(os.path.join(a.fein, f"ortho_{fid}_fein.png"), cv2.IMREAD_GRAYSCALE); R_ = FF[fid].get("raster")
        if im is None or not R_: continue
        gr = cv2.imread(os.path.join(a.fein, f"ortho_{fid}.png"), cv2.IMREAD_GRAYSCALE)      # wie oeffnungen_wandbild: wo das feine Bild leer ist, das grobe auf demselben Raster einsetzen
        if gr is not None: gr = cv2.resize(gr, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC); im = np.where(im > 0, im, gr)
        c = float(R_["zelle"]); u0r, z1r = float(R_["u0"]), float(R_["z1"]); px = lambda u, z: ((u - u0r) / c, (z1r - z) / c)
        e_ = dict(o=F["o"], d=F["d"], n=F["n"], uhren=[], verworfen=[]); vis_ = {}
        for k in kand:
            g = max(k["u1"] - k["u0"], k["z1"] - k["z0"]); x0, y0 = px(k["u0"] - 0.3 * g, k["z1"] + 0.3 * g); x1, y1 = px(k["u1"] + 0.3 * g, k["z0"] - 0.3 * g)
            x0, y0 = max(0, int(x0)), max(0, int(y0)); x1, y1 = min(im.shape[1], int(x1)), min(im.shape[0], int(y1)); A = im[y0:y1, x0:x1]
            ka, kb = px(k["u0"], k["z1"]), px(k["u1"], k["z0"]); Kz = im[max(0, int(ka[1])):int(kb[1]), max(0, int(ka[0])):int(kb[0])]      # Fuellgrad nur im Kasten selbst (Rand darf ueber die Fassade hinausragen)
            if A.size == 0 or Kz.size == 0 or (Kz > 0).mean() < 0.6: e_["verworfen"].append(dict(kasten=[k["u0"], k["u1"], k["z0"], k["z1"]], grund="Wandbild in der Zone leer")); continue
            s = min(1.0, 400.0 / max(A.shape)); As = cv2.resize(A, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); As = cv2.GaussianBlur(As, (5, 5), 1.2)
            kan = cv2.Canny(As, 40, 110); rg = 0.5 * g / c * s
            C = cv2.HoughCircles(As, cv2.HOUGH_GRADIENT, dp=1, minDist=3, param1=110, param2=15, minRadius=int(0.7 * rg), maxRadius=int(1.3 * rg) + 1)
            if C is None: e_["verworfen"].append(dict(kasten=[k["u0"], k["u1"], k["z0"], k["z1"]], grund="kein Kreis im Wandbild")); continue
            best = max(((stuetze(kan, cx, cy, r), cx, cy, r) for cx, cy, r in C[0][:40]), key=lambda t: t[0])
            if best[0] < a.min_stuetze: e_["verworfen"].append(dict(kasten=[k["u0"], k["u1"], k["z0"], k["z1"]], grund=f"Kreis nur zu {best[0] * 100:.0f} % von Kanten gestuetzt")); continue
            sa, cx, cy, r = best
            zb_ = zifferblatt_beleg(im, x0 + cx / s, cy / s + y0, r / s)        # 23.11.2026: Kreis allein ist keine Uhr (Heiligenschein) - 12er-Teilung im Ring
            be_ = None
            if not zb_["ok"] and zb_["k"] is not None:                          # 24.11.2026 (1122x f01): Mosaik-Naht/Zeiger verschmieren die Teilung -> Mehrheit der Einzelfotos, gleiches Tor
                be_ = beleg_aus_einzelfotos(a.fein, fid, R_, u0r + (x0 + cx / s) * c, z1r - (y0 + cy / s) * c, r / s * c)
                print(f"{fid}: Mosaik ohne 12er-Teilung ({zb_['verh']:.2f}) -> Einzelfotos: {be_['n_ok']} von {be_['n']} belegt " + str([(f_, v_) for f_, v_, _ in be_["fotos"]]))
            if not zb_["ok"] and not (be_ and be_["ok"]):
                e_["verworfen"].append(dict(kasten=[k["u0"], k["u1"], k["z0"], k["z1"]], grund=zb_["grund"] + (f"; Einzelfotos: {be_['grund']}" if be_ else ""), beleg_12=zb_["verh"],
                                            **(dict(beleg_einzelfotos=dict(n=be_["n"], n_ok=be_["n_ok"], verh_median=be_["verh_median"])) if be_ else {}))); continue
            innen = None
            for f_ in np.arange(0.45, 0.86, 0.01):
                for dx in (-0.04, 0, 0.04):
                    for dy in (-0.04, 0, 0.04):
                        si = stuetze(kan, cx + dx * r, cy + dy * r, f_ * r)
                        if innen is None or si > innen[0]: innen = (si, f_ * r)
            cx, cy, r = float(cx), float(cy), float(r); uc = u0r + (x0 + cx / s) * c; zc = z1r - (y0 + cy / s) * c; da = 2 * r / s * c; di = 2 * innen[1] / s * c if innen and innen[0] >= a.min_stuetze else None
            e_["uhren"].append(dict(u=round(uc, 3), z=round(zc, 3), d_aussen=round(da, 3), d_innen=round(di, 3) if di else None, stuetze_aussen=round(sa, 2), stuetze_innen=round(innen[0], 2) if innen else None,
                                    kasten=[round(k["u0"], 2), round(k["u1"], 2), round(k["z0"], 2), round(k["z1"], 2)], stimmen=k.get("stimmen"), beleg_12=zb_["verh"],
                                    **(dict(beleg_einzelfotos=dict(n=be_["n"], n_ok=be_["n_ok"], verh_median=be_["verh_median"], fotos=[f_ for f_, _, o_ in be_["fotos"] if o_])) if be_ else {}),
                                    quelle="Zone OWLv2 'uhr' (fassade_parsing) -> Kreis-Hough + Kantenstuetze + 12er-Teilung im feinen Wandbild (1 cm)"
                                           + (f" bzw. Mehrheit der Einzelfotos ({be_['n_ok']} von {be_['n']})" if be_ else "")))
            print(f"{fid}: UHR Mitte u {uc:.2f} z {zc:.2f}, Durchmesser {da:.2f} m" + (f", innen {di:.2f} m" if di else ", Innenkreis nicht belegt") + f" (Kantenstuetze {sa * 100:.0f} %, 12er-Teilung {zb_['verh']:.2f}"
                  + (f", Einzelfotos {be_['n_ok']}/{be_['n']}" if be_ else "") + ")")
            vis = cv2.cvtColor(As, cv2.COLOR_GRAY2BGR); cv2.circle(vis, (int(cx), int(cy)), int(r), (0, 255, 0), 2)
            if di: cv2.circle(vis, (int(cx), int(cy)), int(innen[1]), (0, 200, 255), 2)
            vis_[id(e_["uhren"][-1])] = vis
        e_["uhren"], weg_ = dubletten_zusammenfassen(e_["uhren"]); e_["verworfen"] += weg_; n_uhr += len(e_["uhren"]); bilder += [vis_[id(U)] for U in e_["uhren"]]
        for U in e_["uhren"]: mitte_setzen(U, FF[fid], a.objekt, a.fein, kam_)
        for v in e_["verworfen"]: print(f"{fid}: verworfen {v['kasten']}: {v['grund']}")
        erg[fid] = e_
    os.makedirs(os.path.dirname(aus), exist_ok=True)
    if n_uhr and os.environ.get("OHNE_ZIFFERBLATT") != "1": zifferblaetter(os.path.dirname(os.path.dirname(os.path.abspath(aus))), a.fein, erg, kam_=kam_, objekt=a.objekt)   # 21.11.2026: Zifferblatt-Relief aus den Einzelfotos
    json.dump(erg, open(aus, "w"), indent=1)
    if bilder:
        h = max(b.shape[0] for b in bilder); cv2.imwrite(aus[:-5] + ".jpg", np.hstack([np.pad(b, ((0, h - b.shape[0]), (0, 6), (0, 0))) for b in bilder]))
    print(f"-> {aus}: {n_uhr} Uhren"); return 0 if n_uhr else 3


if __name__ == "__main__": sys.exit(main())
