#!/usr/bin/env python3
"""galerie_punkte.py - GALERIE-MASSE ALS PUNKTE AUS GUTEN FOTOS (V3-Rezept Schritt 1, 29.11.2026, Nutzer: "nutzen wir das jetzt endlich auch mal?").

Warum: Die Kette baute die Holzgalerie Nord des Schwabentors als geschlossenen Kasten ohne Streben (Stand 032940, neben_detail_vorbau_f00.jpg), obwohl das
Foto 113130 sechs Kopfstreben unter dem Boden und drei Pfosten zeigt. Die Streben-Zahl stand nur als Nebenbefund im Ebenen-Sweep (vorbauten_bauplan.galerie_messen,
'5 starke dunkle Linien', ein Wandbild aus ALLEN Fotos gemittelt) und ging nicht in den Bau. Der Handstand schwab_v3 zaehlte am guten Foto und baute
bauteile.Wand.galerie. Dieses Werkzeug macht den Zaehl- und Messschritt automatisch, je Foto, mit Mehrheit.
Verwandt: tools/ebenen_masse.py (Kasten/Ausladung/Pfosten aus triangulierten Fotokanten - bleibt Quelle der Hoehen), tools/vorbauten_bauplan.py (galerie_messen:
Streben im gemittelten Wandbild), tools/holz_tiefe.py (Pfosten-Silhouette je Foto), tools/vordach_profil.py (Fotowahl/Kamera-Projektion), tools/foto_zaehlung.py (Handzaehlung).
Schritte:
  1. GUTE FOTOS (Schwellen unten, Register tools/schwellen_register.json): Kamera vor der Fassade, Galerie ganz im Bild, frontal (Blick-Kosinus >= BLICK_MIN),
     nah (Bodenpixel <= GSD_MAX m), scharf (Laplace-Streuung im entzerrten Streifen >= SCHAERFE_REL x Median der Kandidaten), frei laut Stoermaske
     (tools/foto_stoermaske.py Rohmaske, Anteil frei im Streifen >= FREI_MIN; ohne Maske zaehlt das Foto, Beleg 'ohne Maske'); je Standort (STANDORT_M) ein Foto.
  2. Je Foto ein ENTZERRTER STREIFEN unter dem Galerieboden (Ebene in halber Ausladung, 2 cm/Pixel, SfM-Kamera aus kanten/kam.json mit k1): Spaltenprofil der
     Helligkeit gegen den hellen Hintergrund (laufendes Quantil) -> dunkle Senken = Streben (Breite 0,05-0,5 m, Abstand >= ABSTAND_MIN) -> Zahl + u je Strebe.
     Gleiches Verfahren im Band zwischen Holm und Traufe -> Pfostenzahl (nur Bericht + Abgleich; Pfostenlage kommt aus Kanten/Silhouette).
     Strebenfuss: auf der WANDEBENE je gefundener Strebe die unterste dunkle Zeile -> z_fuss.
  3. MEHRHEIT: Anzahl = haeufigste Zahl (>= MIN_FOTOS Fotos UND >= Haelfte der guten Fotos einig), u je Strebe = Median der einigen Fotos, Streuung = MAD.
Ausgabe audit/galerie_punkte.json {fassaden: [{id, gruppe, streben: {anzahl, u, mad, z_fuss, fotos, einig}, pfosten: {...}, je_foto: [...]}]} und
audit/galerie_punkte.jpg (Streifen je Foto mit Marken). Gelesen von bauteile.vorbauten_aus_json (Baustein Wand.galerie, Kasten-Zweig).
  python3 -I tools/galerie_punkte.py modelle/<obj>/objekt.json <kanten-ordner> [--fotos DIR] [--stoermaske DIR] [--aus JSON] [--min_fotos 3]
Exit 0 = mindestens eine Galerie mit einiger Strebenzahl, 3 = keine Galerie / keine Einigkeit (kein Fehler, Bau ohne Streben wie bisher), 2 = Eingabe fehlt.
Kettenstufe 'bauplan_galerie_punkte' (gesamtkette.py nach bauplan_vordach_profil). Test: tools/test_galerie_punkte.py (synthetisch, Sekunden)."""
import os, sys, json, argparse
import numpy as np

T = os.path.dirname(os.path.abspath(__file__))
# Schwellen (Register tools/schwellen_register.json, Klasse B = Bild-/Auswahlschwellen, keine Gestalt)
BLICK_MIN = 0.80        # cos(Blick zur Wandnormale): >= 37 Grad Schraege fallen weg (Streben verdecken sich gegenseitig)
GSD_MAX = 0.03          # m je Originalpixel an der Galerie: groeber = Strebe (0,15-0,25 m) < 6 px
SCHAERFE_REL = 0.5      # Laplace-Streuung >= 0,5 x Median der Kandidaten (Bewegungsunschaerfe/Fokus aussortieren)
FREI_MIN = 0.85         # Anteil Pixel im Streifen, die die Stoermaske freigibt
STANDORT_M = 1.0        # je Kamerastandort ein Foto (Serienbilder zaehlen nicht doppelt)
ABSTAND_MIN = 0.6       # m, kleinster Abstand zweier Streben/Pfosten (halber Gefachabstand 1,2-1,6 m am Schwabentor; Doppelkanten einer Strebe < 0,3 m)
SENKE_MIN = 0.12        # relative Abdunklung gegen den Hintergrund, ab der eine Spalte 'dunkel' ist
PX = 0.02               # m je Streifenpixel
PFOSTEN_ORT_ANTEIL = 0.6     # Anteil der guten Fotos, in denen ein Pfosten-Ort dunkel sein muss (Mehrheit je Ort; 0,5 = Gleichstand zaehlt nicht)
HOLM_BAND_M = 0.6       # m, Band unter dem oberen Holm (Raehm) fuer die Pfostenzaehlung je Ort (Kopfbaender darin; Bestaetigung im Pfostenband darunter)
KONSOLE_MAD_MAX = 0.08  # m, Streuung (MAD) von Hoehe/Breite der Balkenkoepfe ueber die Fotos, ab der sie als 'nicht gemessen' gelten (nicht gebaut)
ORT_TOL = 0.25          # m, Senkenmitten verschiedener Fotos bis zu diesem Abstand = derselbe Strebenort (gemessen 30.11.: Streuung je Strebe 0,02-0,07 m)
VERDECKT_ABW = 0.35     # mittlere Abweichung (0,6-m-Fenster) des normierten Spaltenprofils vom Median aller Fotos, ab der ein Foto dort als verdeckt gilt
DRUCK_MIN_M_GP = 0.8 * 87 / 1000.0   # m, kleinstes druckbares Mass bei 1:87 (0,8 mm); flachere Koepfe werden nicht gebaut
FUSS_MAD_MAX = 0.15     # m, Streuung (MAD) des Strebenfusses ueber die einigen Fotos, ab der der Fuss als 'nicht gemessen' gilt
KNAGGE_WERT_MIN = 0.10  # |Richtungswert| (Anteil gerichteter Schraegkanten, -1..1), ab dem ein Foto die Knaggenrichtung an einem Pfosten ENTSCHEIDET
KNAGGE_ANTEIL = 0.66    # Anteil der entscheidenden Fotos, die dieselbe Richtung zeigen muessen (je Pfosten; Mehrheit klar ueber Gleichstand)
KNAGGE_FENSTER_M = 0.8  # m beidseits der Pfostenmitte: Suchfenster fuer die schraegen Hoelzer (Knaggen/Kopfbaender 0,3-0,6 m Ausladung)
KNAGGE_RAND_M = 0.12    # m beidseits der Pfostenmitte ausgenommen (halber Pfostenquerschnitt: seine senkrechten Kanten tragen nichts bei)
BAND_SUCH_M = 0.8       # m, Suchband fuer Holmunterkante (ab Kastenoberkante abwaerts) und Schwellenoberkante (ab Kastenunterkante aufwaerts), je inkl. 0,1-0,15 m Rand
BAND_SPITZE_MIN = 2.5   # Fugenspitze (Median |dI/dz| der Zeile) / Median im Feld, ab der die Schwellenoberkante als gesehen gilt (synthetisch: Knaggenkanten auf 30 % der Breite 2,4)
BAND_MAD_MAX = 0.08     # m, Streuung (MAD) von Holmunterkante/Schwellenoberkante ueber die Fotos, ab der die Baender als 'nicht gemessen' gelten (Bau: Baukasten)


def projizieren(K, X, k1=True):
    """Weltpunkte (N,3) -> Pixel (x, y) im ORIGINALFOTO (Rahmen K['W'] x K['H']) und Tiefe; k1 radial wie tools/vordach_profil.Foto.proj_roh."""
    R = np.array(K["Rn"], float); t = np.array(K["tn"], float); Xc = X @ R.T + t; d = Xc[:, 2]
    x = Xc[:, 0] / np.maximum(d, 0.3); y = Xc[:, 1] / np.maximum(d, 0.3)
    f = 1 + (float(K["params"][3]) if k1 and len(K.get("params", [])) > 3 else 0.0) * (x * x + y * y)
    return K["f"] * x * f + K["cx"], K["f"] * y * f + K["cy"], d


def streifen(bild, K, welt, u0, u1, z0, z1, w, px=PX):
    """Entzerrter Streifen auf der Ebene w = const (u0..u1, z0..z1, Zeile 0 = oben) aus einem Graubild beliebiger Aufloesung. -> (S, xs, ys) oder None."""
    import cv2
    uu = np.arange(u0, u1, px); zz = np.arange(z1, z0, -px)
    if len(uu) < 10 or len(zz) < 5: return None
    U, Z = np.meshgrid(uu, zz); P = np.stack([U.ravel(), Z.ravel(), np.full(U.size, w)], 1)
    x, y, d = projizieren(K, welt(P))
    if (d <= 1.0).any(): return None
    sj = bild.shape[1] / float(K["W"]); xs = (x * sj).reshape(U.shape).astype(np.float32); ys = (y * sj).reshape(U.shape).astype(np.float32)
    if xs.min() < 0 or ys.min() < 0 or xs.max() > bild.shape[1] - 1 or ys.max() > bild.shape[0] - 1: return None
    return cv2.remap(bild, xs, ys, cv2.INTER_LINEAR), xs, ys


def senken(S, px=PX, b_min=0.05, b_max=0.5, abstand=ABSTAND_MIN, senke=SENKE_MIN, fenster=1.6):
    """Dunkle senkrechte Stuecke (Streben/Pfosten) im Streifen S (Zeilen = z, Spalten = u): Spaltenmedian der Helligkeit, Hintergrund = laufendes 85-%-Quantil
    ueber 'fenster' m, Senke = 1 - Spalte/Hintergrund. Zusammenhaengende Laeufe ueber 'senke' mit Breite b_min..b_max, nach Tiefe sortiert, Abstand >= 'abstand'.
    -> Liste dict(i, breite, tiefe) mit i = Spaltenindex der Mitte (gewichtet)."""
    S = np.asarray(S, np.float32); col = np.median(S, axis=0); n = len(col); h = max(3, int(fenster / px / 2))
    bg = np.array([np.quantile(col[max(0, i - h):i + h + 1], 0.85) for i in range(n)]); r = 1.0 - col / np.maximum(bg, 1.0)
    an = r > senke; L = []; i = 0
    while i < n:
        if not an[i]: i += 1; continue
        e = i
        while e + 1 < n and an[e + 1]: e += 1
        b = (e - i + 1) * px
        if b_min <= b <= b_max:
            w_ = r[i:e + 1]; L.append(dict(i=float((np.arange(i, e + 1) * w_).sum() / w_.sum()), breite=round(b, 3), tiefe=float(w_.max())))
        i = e + 1
    L.sort(key=lambda s: -s["tiefe"]); gew = []
    for s in L:
        if all(abs(s["i"] - g["i"]) * px >= abstand for g in gew): gew.append(s)
    return sorted(gew, key=lambda s: s["i"])


def je_ort(profile, px=PX, anteil_min=None, b_max=0.5):
    """PFOSTEN JE ORT (30.11.2026, Koordinator: im Pfostenband keine Mehrheit der ZAHL je Foto - Draehte, Figuren des Wandgemaeldes, Steinpfeiler verschieben die Zahl
    in jedem Foto anders): alle Streifen liegen im selben u-Raster -> Spaltenprofil je Foto (Spaltenmedian / 85-%-Quantil), Kandidaten = Senken im Median-Profil
    (tools/galerie_punkte.senken), ein Ort gilt, wenn er in >= anteil_min der Fotos dunkel (< 0,8 x Hellniveau) ist (Mehrheit JE ORT, nicht Mittel der Bilder).
    profile = Liste 1-D-Arrays gleicher Laenge. -> Liste dict(i, anteil)."""
    anteil_min = PFOSTEN_ORT_ANTEIL if anteil_min is None else anteil_min
    P = np.array(profile, np.float32)
    if len(P) == 0: return []
    med = np.median(P, 0); L = []
    for s_ in senken(np.repeat(med[None, :] * 200.0, 5, 0), b_max=b_max):
        c = int(round(s_["i"])); a = float((P[:, max(0, c - 2):c + 3].mean(1) < 0.8).mean())
        if a >= anteil_min: L.append(dict(i=float(s_["i"]), anteil=round(a, 3)))
    return sorted(L, key=lambda e: e["i"])


def profil(S):
    """Spaltenprofil eines Streifens: Spaltenmedian / 85-%-Quantil (Belichtung je Foto heraus)."""
    pr = np.median(np.asarray(S, np.float32), 0); return pr / max(float(np.percentile(pr, 85)), 1.0)


def pfosten_am_holm(oben, mitte, px=PX, toleranz=0.25):
    """Pfosten = dunkle Spalte UNTER DEM OBEREN HOLM (Raehm, Band ohne Wandbild) UND im Pfostenband darunter (je_ort beider Baender, Lage innerhalb 'toleranz'):
    Kopfbaender/Knaggen sind nur oben dunkel, Gemaeldefiguren nur in der Mitte. -> Liste dict(i, anteil_oben, anteil_mitte)."""
    A = je_ort(oben); B = je_ort(mitte); L = []
    for a in A:
        b = min(B, key=lambda b_: abs(b_["i"] - a["i"]), default=None)
        n_ = len(oben[0]) if len(oben) else 0
        if min(a["i"], n_ - 1 - a["i"]) * px < 0.3: continue      # Streifenende: Kante des Steinpfeilers (Schwabentor-Lauf 30.11.: u -3,92 = Pfeilerkante, kein Pfosten)
        if b is not None and abs(b["i"] - a["i"]) * px <= toleranz: L.append(dict(i=0.5 * (a["i"] + b["i"]), anteil_oben=a["anteil"], anteil_mitte=b["anteil"]))
    return L


def knagge_richtung_wert(S, px=PX, rand=KNAGGE_RAND_M, fenster=KNAGGE_FENSTER_M):
    """RICHTUNG der schraegen Hoelzer an einem Pfosten aus den FOTOKANTEN eines entzerrten Streifens (16.12.2026, Planschritt F2, Fleck #2 'gespiegelt'):
    S = Streifen im Bruestungsfeld (Zeile 0 = oben, Spalte = u, Pfostenmitte = Streifenmitte). Gradient (Sobel) je Pixel; eine Kante '/' hat gx*gy > 0, '\\' < 0.
    Lambda (Knagge breit unten auf der Schwelle, Spitze oben am Pfosten): links '/', rechts '\\' -> Wert > 0. V (breit oben unter dem Holm): umgekehrt -> < 0.
    Waagrechte (Schwelle/Holm) und senkrechte Kanten (Pfosten, Bildrand) tragen gx*gy ~ 0 bei; spiegelfest in u. -> Wert in -1..1 (Anteil gerichteter Kantenenergie)."""
    import cv2
    S = cv2.GaussianBlur(np.asarray(S, np.float32), (5, 5), 0); gx = cv2.Sobel(S, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(S, cv2.CV_32F, 0, 1, ksize=3); p = gx * gy
    j = (np.arange(S.shape[1]) + 0.5 - S.shape[1] / 2.0) * px; L = (j < -rand) & (j > -fenster); R = (j > rand) & (j < fenster)
    den = float(np.abs(p[:, L]).sum() + np.abs(p[:, R]).sum())
    return 0.0 if den <= 1e-6 else float((p[:, L].sum() - p[:, R].sum()) / den)


def knaggen_richtung(werte_je_pfosten, min_fotos=3, wert_min=None, anteil=None):
    """Mehrheit der Knaggenrichtung: werte_je_pfosten = {u: [Wert je gutem Foto]}. Ein Foto entscheidet an einem Pfosten, wenn |Wert| >= KNAGGE_WERT_MIN;
    Richtung je Pfosten = 'unten' (Lambda) / 'oben' (V), wenn >= min_fotos entscheidende Fotos und >= KNAGGE_ANTEIL davon einig; Gesamtrichtung nur, wenn alle
    entschiedenen Pfosten dieselbe zeigen (sonst None = nicht raten, Bau ohne Knaggen + Beleg). -> dict(richtung, je_pfosten, grund)."""
    wert_min = KNAGGE_WERT_MIN if wert_min is None else wert_min; anteil = KNAGGE_ANTEIL if anteil is None else anteil; je = []
    for u, W in sorted(werte_je_pfosten.items()):
        W = np.asarray([w for w in W if w is not None], float); nu = int((W >= wert_min).sum()); no = int((W <= -wert_min).sum()); ne = nu + no
        r = "unten" if ne >= min_fotos and nu >= anteil * ne else "oben" if ne >= min_fotos and no >= anteil * ne else None
        je.append(dict(u=round(float(u), 3), fotos=int(len(W)), unten=nu, oben=no, median=round(float(np.median(W)), 3) if len(W) else None, richtung=r))
    rs = {e["richtung"] for e in je if e["richtung"]}
    if len(rs) == 1: return dict(richtung=rs.pop(), je_pfosten=je, grund="")
    return dict(richtung=None, je_pfosten=je, grund="Pfosten widersprechen sich" if len(rs) > 1 else "kein Pfosten mit >= %d einig entscheidenden Fotos" % min_fotos)


def streben_je_ort(streifen_je_foto, px=PX, b_min=0.05, b_max=0.5, senke=SENKE_MIN, fenster=1.6, tol=ORT_TOL, abweichung=VERDECKT_ABW, min_fotos=3, anteil=None):
    """STREBEN JE ORT MIT URSACHE (30.11.2026, Befund vorbau_f00: 19 von 39 guten Fotos zaehlen 5, 11 zaehlen 6 -> galerie_punkte baute KEINE Streben).
    Ursachen am Foto (Kontrollbild /media/oem/rcdaten/tmp/turm_tuer_1130/gal_streifen*.jpg): (1) die Endstrebe steht vor dem DUNKLEN Steinpfeiler/Kragstein -
    frontal verschmilzt sie mit ihm zu einem Lauf breiter als eine Strebe (zaehlt 5), schraeg steht sie vor hellem Putz (zaehlt 6); (2) Fotos von weit weg: ein
    NACHBARHAUS im Vordergrund verdeckt einen Teil der Galerie (Fensterkanten/Fallrohr als 'Streben'), die Stoermaske kennt keine Gebaeude; (3) Draehte/Masten
    = einzelne Senken in wenigen Fotos. Die ZAHL je Foto ist darum kein Mass. Hier je Foto und Spalte drei Zustaende:
      dunkel   = Senke der Strebenbreite (b_min..b_max) gegen den hellen Hintergrund (wie senken),
      hell     = Hintergrund sichtbar, keine Senke,
      unbestimmt = in einem dunklen Lauf BREITER als eine Strebe (Strebe vor dunklem Grund, nicht entscheidbar) ODER Profil weicht ueber 'abweichung' vom Median
                   aller Fotos ab (Vordergrund verdeckt; Fenster 0,6 m).
    Ort = Haeufung der Senkenmitten aller Fotos (dichteste zuerst, Abstand <= tol); gilt, wenn >= min_fotos Fotos ihn dunkel sehen UND dunkel >= anteil
    (PFOSTEN_ORT_ANTEIL 0,6) der Fotos, die ihn ENTSCHEIDEN (hell oder dunkel). Lage = Median der Senkenmitten. -> (orte: Liste dict(i, dunkel, hell, unbestimmt, mad), je_foto: Liste dict(dunkel, hell, unbestimmt Anteile))."""
    anteil = PFOSTEN_ORT_ANTEIL if anteil is None else anteil; P = []; Z = []
    for S in streifen_je_foto:
        S = np.asarray(S, np.float32); col = np.median(S, 0); n = len(col); h = max(3, int(fenster / px / 2))
        bg = np.array([np.quantile(col[max(0, i - h):i + h + 1], 0.85) for i in range(n)]); r = 1.0 - col / np.maximum(bg, 1.0)
        zst = np.zeros(n, np.int8); mitten = []; an = r > senke; i = 0          # 0 hell, 1 dunkel (Strebe), 2 unbestimmt
        while i < n:
            if not an[i]: i += 1; continue
            e = i
            while e + 1 < n and an[e + 1]: e += 1
            b = (e - i + 1) * px
            if b_min <= b <= b_max: zst[i:e + 1] = 1; w_ = r[i:e + 1]; mitten.append(float((np.arange(i, e + 1) * w_).sum() / w_.sum()))
            elif b > b_max: zst[i:e + 1] = 2
            i = e + 1
        P.append(col / max(float(np.percentile(col, 85)), 1.0)); Z.append((zst, mitten))
    if not P: return [], []
    nmin = min(len(p) for p in P); P = np.array([p[:nmin] for p in P]); med = np.median(P, 0); k_ = max(3, int(0.6 / px))
    for j, (zst, _) in enumerate(Z):
        d = np.convolve(np.abs(P[j] - med), np.ones(k_) / k_, mode="same"); zst[:nmin][d > abweichung] = 2
    rest = np.array(sorted(m for _, ms in Z for m in ms if m < nmin)); haufen = []
    while len(rest):                                                           # dichteste Stelle zuerst (keine Kette: Draehte dazwischen verbinden sonst alle Orte)
        dicht = np.array([(np.abs(rest - m) * px <= tol).sum() for m in rest]); m0 = rest[int(np.argmax(dicht))]
        sel = np.abs(rest - m0) * px <= tol; haufen.append(list(rest[sel])); rest = rest[~sel]
    orte = []
    for hf in haufen:
        c = int(round(float(np.median(hf)))); t = max(1, int(tol / px)); nd = nh = nu = 0; ms = []; wer = []
        for j, (zst, mitten) in enumerate(Z):
            nah = [m for m in mitten if abs(m - c) <= t]
            if nah and zst[min(int(round(nah[0])), len(zst) - 1)] == 1: nd += 1; ms.append(min(nah, key=lambda m: abs(m - c))); wer.append(j)
            elif (zst[max(0, c - t):c + t + 1] == 2).any(): nu += 1
            else: nh += 1
        if os.environ.get("GALERIE_DEBUG"): print(f"    Ort {c * px:.2f}: Senken {len(hf)}, dunkel {nd} hell {nh} unbestimmt {nu} dunkel in {wer}")
        if nd >= min_fotos and nd >= anteil * (nd + nh):
            mm = float(np.median(ms)); orte.append(dict(i=mm, dunkel=nd, hell=nh, unbestimmt=nu, mad=round(float(np.median(np.abs(np.array(ms) - mm))) * px, 3)))
    orte.sort(key=lambda o: o["i"]); gew = []
    for o in sorted(orte, key=lambda o: -o["dunkel"]):                       # Doppelkanten derselben Strebe: der staerker belegte Ort gewinnt
        if all(abs(o["i"] - g["i"]) * px >= ABSTAND_MIN for g in gew): gew.append(o)
    je = [dict(dunkel=round(float((z == 1).mean()), 3), unbestimmt=round(float((z == 2).mean()), 3)) for z, _ in Z]
    return sorted(gew, key=lambda o: o["i"]), je


def mehrheit(je, min_fotos=3):
    """je = Liste (foto, [u...]) -> dict(anzahl, u, mad, fotos, einig, zahlen) nach Mehrheit; None, wenn keine Zahl >= min_fotos und >= Haelfte der Fotos traegt."""
    if not je: return None
    zahlen = [len(u) for _, u in je]; werte, n_ = np.unique(zahlen, return_counts=True); k = int(np.argmax(n_)); anz = int(werte[k]); ein = int(n_[k])
    if anz < 1 or ein < min_fotos or ein < 0.5 * len(je): return dict(anzahl=None, einig=ein, fotos_gut=len(je), zahlen=zahlen)
    U = np.array([sorted(u) for _, u in je if len(u) == anz], float)
    med = np.median(U, 0); mad = np.median(np.abs(U - med), 0)
    return dict(anzahl=anz, u=[round(float(v), 3) for v in med], mad=[round(float(v), 3) for v in mad], einig=ein, fotos_gut=len(je), zahlen=zahlen,
                fotos=[f for f, u in je if len(u) == anz])


def fuss_z(S_wand, spalten, z_oben, px=PX, senke=SENKE_MIN):
    """Strebenfuss je Strebenspalte im Wandstreifen (Zeile 0 = z_oben): von oben abwaerts, solange die Spalte dunkler als die Zeile (Median) ist; Ende = erste
    helle Strecke >= 3 Zeilen. Reicht der dunkle Lauf bis zum Streifenrand (dunkles Mauerwerk darunter, kein Kontrast), zaehlt die Strebe nicht.
    -> z (Median ueber die Streben, >= 2 Streben) oder None."""
    # Bezug = MEDIAN der Zeile (nicht hohes Quantil): im hellen Putz ist die Strebe viel dunkler als der Median, im Mauerwerk darunter liegt sie im Median ->
    # Lauf endet an der Mauerkante (Kontrollbild 113130 29.11.: mit 85-%-Quantil lief der Lauf ins dunkle Mauerwerk, Fuss 8,60 statt ~9,2)
    S = np.asarray(S_wand, np.float32); bg = np.median(S, axis=1, keepdims=True); r = 1.0 - S / np.maximum(bg, 1.0); zs = []
    for c in spalten:
        c = int(round(c)); sp = r[:, max(0, c - 2):c + 3].mean(1) > senke; j = 0; hell = 0; letzte = None
        while j < len(sp):
            if sp[j]: letzte = j; hell = 0
            else:
                hell += 1
                if hell >= 3 and letzte is not None: break
            j += 1
        if letzte is not None and letzte >= 3 and j < len(sp): zs.append(z_oben - (letzte + 0.5) * px)
    return float(np.median(zs)) if len(zs) >= 2 else None


def konsole_mass(S_front, spalten, z_oben, px=PX, senke=SENKE_MIN):
    """BALKENKOEPFE (Konsolen) oben auf den Streben unter dem Boden (30.11.2026, Koordinator Runde 2; Foto 113130: dunkle Bloecke unter der Schwelle, breiter als die Strebe).
    Frontstreifen (Ebene der Galeriefront, Zeile 0 = z_oben, abwaerts) je Strebe: je Zeile die Breite des breitesten dunklen Laufs (1 - Pixel / 85-%-Quantil der
    Zeile > senke), der das Fenster +-0,2 m um die Strebenlage beruehrt (die Strebe ist schraeg: an der Front liegt sie neben ihrer Lage in Wandmitte).
    Schwelle/Boden oben sind gleichmaessig dunkel (Quantil-Bezug -> kein Lauf), Kopf = erste >= 3 Zeilen mit Lauf breiter als die Strebe + 4 px, darunter die Strebe
    (Breite = Median der Laufbreiten im unteren Drittel). -> dict(h, b, z_oben, n) als Median ueber die Streben (>= 2 Streben) oder None."""
    S = np.asarray(S_front, np.float32); r = 1.0 - S / np.maximum(np.quantile(S, 0.85, axis=1, keepdims=True), 1.0); an = r > senke; H_, W_ = an.shape
    fen = max(2, int(round(0.2 / px)))
    def breite(j, c):
        # Laufgrenze bei halber Tiefe (Halbwertsbreite) - mit fester Schwelle zaehlten Schattensaum und Helligkeitsverlauf der Wand mit (113130: 0,6 statt ~0,33 m)
        best, i = 0, max(0, c - fen); w0, w1 = max(0, c - fen), min(W_, c + fen + 1); a_ = an[j] & (r[j] > 0.5 * float(r[j, w0:w1].max()))
        while i <= min(W_ - 1, c + fen):
            if not a_[i]: i += 1; continue
            a = i
            while a > 0 and a_[a - 1]: a -= 1
            b = i
            while b < W_ - 1 and a_[b + 1]: b += 1
            best = max(best, b - a + 1); i = b + 1
        return best
    hs, bs, zos = [], [], []
    for c in spalten:
        c = int(round(c))
        if not 0 <= c < W_: continue
        bw = np.array([breite(j, c) for j in range(H_)]); st = bw[2 * H_ // 3:]; st = st[st > 0]
        if len(st) < 3: continue
        b_st = float(np.median(st)); kopf = (bw >= b_st + 4) & (bw * px <= 1.0); j = 0
        while j < H_ - 2 and not kopf[j:j + 3].all(): j += 1
        if j >= H_ // 2: continue                                               # Kopf muss in der oberen Haelfte beginnen (direkt unter dem Boden)
        k0 = j
        while j < H_ and (kopf[j] or (j + 1 < H_ and kopf[j + 1])): j += 1      # eine Zeile Luecke erlaubt
        if j - k0 >= 3: hs.append((j - k0) * px); bs.append(float(np.median(bw[k0:j])) * px); zos.append(z_oben - k0 * px)
    if len(hs) < 2: return None
    return dict(h=round(float(np.median(hs)), 3), b=round(float(np.median(bs)), 3), z_oben=round(float(np.median(zos)), 3), n=len(hs))


def bruestung_baender(S_front, z_oben, px=PX, senke=SENKE_MIN, such_m=BAND_SUCH_M):
    """SCHWELLE und HOLM der offenen Bruestung (18.12.2026, Finder-Flecken #7/#8 Nord-Vorbau z 10,5-11,4; Bau nahm Bodenplatte 0,35 / Holm 0,28 m als ANNAHME):
    Frontstreifen (Ebene der Galeriefront, Zeile 0 = z_oben, u0..u1 des Kantenkastens) -> Zeilenprofile ueber die ganze Breite als MEDIAN (Knaggen, Draehte und
    Pfosten decken < 1/2 der Breite, nur durchgehende waagrechte Kanten bleiben):
      Holmunterkante  = staerkster Sprung dunkel -> hell (abwaerts) im oberen Suchband (such_m ab Streifenoberkante),
      Schwellenunterkante = staerkster Sprung hell -> dunkel (abwaerts) im unteren Suchband (Schwelle -> beschattete Bodenunterseite),
      Schwellenoberkante = staerkste durchgehende waagrechte Kante (Median |dI/dz|) zwischen beiden (>= 0,15 m ueber der Unterkante, >= 0,25 m unter dem Holm) -
        Brett und Wandbild sind im Grauwert oft gleich hell, die Oberkante zeigt sich nur als Fuge/Schattenlinie (Kontrollstreifen 113130, 050 am 18.12.).
    Gilt nur bei Dunkel-Hell-Dunkel (Feld heller als Holm und als die Bodenunterseite, relative Abdunklung >= senke) und einer Fugenspitze >= BAND_SPITZE_MIN x Median im Feld;
    sonst None. -> dict(holm_unten, schwelle_oben, schwelle_unten, kontrast, spitze) in m (Modellrahmen)."""
    S = np.asarray(S_front, np.float32)
    if S.ndim != 2 or S.shape[0] < 12: return None
    p = np.median(S, axis=1); H_ = len(p); g = np.diff(p)                                                                             # g[j] = p[j+1] - p[j] (abwaerts)
    e = np.median(np.abs(np.diff(S, axis=0)), axis=1)                                                                                 # e[j]: Kante zwischen Zeile j und j+1
    ns = max(3, int(round(such_m / px)))
    jo0, jo1 = 2, min(H_ // 2, 2 + ns); ju0, ju1 = max(H_ // 2, H_ - 2 - ns), H_ - 3
    if jo1 - jo0 < 3 or ju1 - ju0 < 3: return None
    jh = jo0 + int(np.argmax(g[jo0:jo1])); ju = ju0 + int(np.argmin(g[ju0:ju1]))
    a_, b_ = jh + int(round(0.25 / px)), ju - int(round(0.15 / px))
    if b_ - a_ < 3: return None
    feld = float(np.median(p[jh + 1:ju + 1])); holm = float(np.median(p[max(0, jh - 2):jh + 1])); unter = float(np.median(p[ju + 1:min(H_, ju + 4)]))
    if feld <= 1.0 or 1.0 - holm / feld < senke or 1.0 - unter / feld < senke: return None
    js = a_ + int(np.argmax(e[a_:b_ + 1])); grund = float(np.median(e[a_:b_ + 1]))
    if e[js] < BAND_SPITZE_MIN * max(grund, 1.0): return None
    zk = lambda j: round(z_oben - (j + 1) * px, 3)                                                                                     # Kante zwischen Zeile j und j+1
    return dict(holm_unten=zk(jh), schwelle_oben=zk(js), schwelle_unten=zk(ju), kontrast=round(min(1.0 - holm / feld, 1.0 - unter / feld), 3),
                spitze=round(float(e[js]) / max(grund, 1.0), 2))


def messen(F, g, KA, fdir, maskdir=None, min_fotos=3, log=print, bilder=None):
    """Eine Galerie (Gruppe g der Fassade F aus vorbauten_auto.json) messen. -> dict oder None (keine Galerie)."""
    import cv2
    KM = g.get("kanten_mass") or {}; Kb = KM.get("kasten"); G = g.get("galerie") or {}
    if not (Kb and G): return None
    o = np.array(F["o"], float); d = np.array(F["d"], float); n = np.array(F["n"], float); ww = float(F.get("w_wand", 0.0))
    wf = ww + float(KM.get("ausladung", G.get("w", 0.8))); u0, u1, zu, zo = float(Kb["u0"]), float(Kb["u1"]), float(Kb["z_unten"]), float(Kb["z_oben"])
    welt = lambda P: np.stack([o[0] + P[:, 0] * d[0] + P[:, 2] * n[0], o[1] + P[:, 0] * d[1] + P[:, 2] * n[1], P[:, 1]], 1)
    zf_s = float(G.get("z_fuss") or zu - 1.0); zst0, zst1 = max(zf_s, zu - 1.2), zu - 0.10        # Strebenband unter dem Boden (Sweep-Fuss nur als Suchgrenze)
    zd = float(G.get("z_dach") or zo + 3.0); zpf0, zpf1 = zo + 0.4, zd - 0.4                       # Pfostenband zwischen Holm und Traufe
    zh0, zh1 = zd - HOLM_BAND_M, zd - 0.1; ua_, ub_ = u0 - 0.4, u1 + 0.4                              # Band unter dem oberen Holm (Raehm), seitlich 0,4 m Rand fuer Endpfosten
    wm = 0.5 * (ww + wf); box = np.array([[u, z, w] for u in (u0, u1) for z in (zst0, zd) for w in (ww, wf)])
    # 16.12.2026 (F2, Fleck #2 'gespiegelt'): Knaggenrichtung je Pfosten im Bruestungsfeld (Schwelle oben .. Holm unten aus den Kanten, sonst Kasten +-0,2 m)
    Br = KM.get("bruestung") or {}; kz0 = float(Br.get("schwelle_oben") or zu + 0.2) + 0.03; kz1 = float(Br.get("holm_unten") or zo - 0.2) - 0.03
    kpf = [float(p_["u"]) for p_ in (KM.get("pfosten") or [])] or [float(u_) for u_ in (G.get("pfosten") or [])]
    kand = []
    for nm, K in KA.items():
        p = os.path.join(fdir, nm)
        if not os.path.exists(p): continue
        C = np.array(K["C"], float); wC = float((C[:2] - o) @ n)
        if wC < wf + 2.0: continue
        x, y, dd = projizieren(K, welt(box))
        if (dd <= 1.0).any() or x.min() < 0 or y.min() < 0 or x.max() > K["W"] or y.max() > K["H"]: continue
        M = welt(np.array([[0.5 * (u0 + u1), 0.5 * (zst0 + zd), wf]]))[0]; v = M - C; blick = float(-(v[:2] @ n) / np.linalg.norm(v))
        gsd = float(np.linalg.norm(v) / K["f"])
        if blick < BLICK_MIN or gsd > GSD_MAX: continue
        kand.append(dict(foto=nm, K=K, C=C, blick=round(blick, 3), gsd=round(gsd, 4), pfad=p))
    kand.sort(key=lambda k: k["gsd"])
    for k in kand:
        im = cv2.imread(k["pfad"], cv2.IMREAD_GRAYSCALE)
        if im is None: continue
        r = streifen(im, k["K"], welt, u0, u1, zst0, zst1, wm); rp = streifen(im, k["K"], welt, u0, u1, zpf0, zpf1, wf - 0.1)
        rw = streifen(im, k["K"], welt, u0, u1, zst0 - 1.2, zst1, ww + 0.02)
        ro = streifen(im, k["K"], welt, ua_, ub_, zh0, zh1, wf - 0.1); rm = streifen(im, k["K"], welt, ua_, ub_, zpf0, zpf1, wf - 0.1)
        k["So"] = ro[0] if ro and rm else None; k["Spm"] = rm[0] if ro and rm else None
        rf = streifen(im, k["K"], welt, u0, u1, zu - 0.9, zu + 0.3, wf); k["Sf"] = rf[0] if rf else None     # Frontstreifen unter dem Boden (Balkenkoepfe)
        if kz1 - kz0 >= 0.25:
            k["Kn"] = {}
            for pm_ in kpf:
                rk_ = streifen(im, k["K"], welt, pm_ - KNAGGE_FENSTER_M, pm_ + KNAGGE_FENSTER_M, kz0, kz1, wf - 0.05)
                k["Kn"][pm_] = knagge_richtung_wert(rk_[0]) if rk_ else None
        rb = streifen(im, k["K"], welt, u0, u1, zu - 0.1, zo + 0.15, wf); k["Sb"] = rb[0] if rb else None    # Frontstreifen Bruestung (Schwelle, Feld, Holm)
        if r is None or rp is None: continue
        S, xs, ys = r; k["S"] = S; k["Sp"] = rp[0]; k["Sw"] = rw[0] if rw else None
        k["schaerfe"] = float(cv2.Laplacian(S, cv2.CV_32F).var())
        k["frei"] = None
        mp = os.path.join(maskdir, os.path.splitext(k["foto"])[0] + ".png") if maskdir else None
        if mp and os.path.exists(mp):
            m = cv2.imread(mp, 0)
            if m is not None:
                sj = m.shape[1] / float(im.shape[1]); k["frei"] = float((cv2.remap(m, xs * sj, ys * sj, cv2.INTER_NEAREST) > 127).mean())
    kand = [k for k in kand if "S" in k]
    if not kand: log("  keine Kandidatenfotos (frontal/nah/im Bild)"); return dict(id=F.get("id"), fotos_kandidaten=0)
    sm = float(np.median([k["schaerfe"] for k in kand])); gut = []
    for k in kand:
        grund = ("unscharf" if k["schaerfe"] < SCHAERFE_REL * sm else "verdeckt" if k["frei"] is not None and k["frei"] < FREI_MIN else
                 "Standort doppelt" if any(np.linalg.norm(k["C"] - g_["C"]) < STANDORT_M for g_ in gut) else "")
        k["grund"] = grund or "gut"
        if not grund: gut.append(k)
    je_s, je_p, pr_o, pr_m, zfs, je = [], [], [], [], [], []
    for k in gut:
        ss = senken(k["S"]); sp = senken(k["Sp"]); us = [u0 + s["i"] * PX for s in ss]; up = [u0 + s["i"] * PX for s in sp]
        je_s.append((k["foto"], us)); je_p.append((k["foto"], up))
        if k.get("So") is not None: pr_o.append(profil(k["So"])); pr_m.append(profil(k["Spm"]))
        if k.get("Sw") is not None and ss:
            zf = fuss_z(k["Sw"], [s["i"] for s in ss], zst1)
            if zf is not None: zfs.append((k["foto"], zf))
        je.append(dict(foto=k["foto"], blick=k["blick"], gsd=k["gsd"], schaerfe=round(k["schaerfe"], 1), frei=None if k["frei"] is None else round(k["frei"], 3),
                       streben=len(us), streben_u=[round(v, 2) for v in us], pfosten=len(up), pfosten_u=[round(v, 2) for v in up]))
    st = mehrheit(je_s, min_fotos); pf = mehrheit(je_p, min_fotos)
    if gut and not (st and st.get("anzahl")):
        # 30.11.2026 (Auftrag "uneinig -> Ursache klaeren, nicht raten"): Zahl je Foto uneinig -> Mehrheit JE ORT mit Zustand hell/dunkel/unbestimmt (streben_je_ort)
        orte, zj = streben_je_ort([k["S"] for k in gut], min_fotos=min_fotos)
        for e_, z_ in zip(je, zj): e_["streifen_dunkel"] = z_["dunkel"]; e_["streifen_unbestimmt"] = z_["unbestimmt"]
        zahl = dict(zahlen=(st or {}).get("zahlen"), einig_zahl=(st or {}).get("einig"))
        if orte:
            st = dict(anzahl=len(orte), u=[round(u0 + o["i"] * PX, 3) for o in orte], mad=[o["mad"] for o in orte], einig=min(o["dunkel"] for o in orte),
                      fotos_gut=len(gut), fotos=[k["foto"] for k in gut], methode="je_ort", orte=[{k_: v for k_, v in o.items() if k_ != "i"} for o in orte], **zahl,
                      ursache="Zahl je Foto uneinig: Endstrebe vor dunklem Steinpfeiler (frontal verschmolzen = unbestimmt), Vordergrund-Verdeckung (Profil weicht vom Median ab = unbestimmt), "
                              "Draht/Mast (Ort nur in wenigen Fotos dunkel) - je Ort gezaehlt nur in Fotos, die ihn hell oder dunkel ENTSCHEIDEN")
        else: st = dict(anzahl=None, methode="je_ort", fotos_gut=len(gut), **zahl)
    ph = None
    if not (pf and pf.get("anzahl")) and len(pr_o) >= min_fotos:
        # 30.11.2026 (Koordinator): keine Mehrheit der Zahl im Pfostenband -> Pfosten am OBEREN HOLM zaehlen (unter dem Raehm kein Wandbild dahinter), je Ort Mehrheit
        L = pfosten_am_holm(pr_o, pr_m); ph = dict(anzahl=len(L), u=[round(ua_ + e["i"] * PX, 3) for e in L], anteil_oben=[e["anteil_oben"] for e in L],
                                                   anteil_mitte=[e["anteil_mitte"] for e in L], fotos=len(pr_o), band_oben=[round(zh0, 3), round(zh1, 3)],
                                                   hinweis="Orte an den Streifenenden (Steinpfeiler dunkel wie Holz) sind nicht unterscheidbar; ein Pfosten vor dem Pfeiler fehlt hier")
    if st and st.get("anzahl"):
        zf_ = np.array([z for f, z in zfs if f in st["fotos"]], float)          # nur Fotos, die die Mehrheitszahl gesehen haben
        st["z_fuss_fotos"] = len(zf_); st["z_fuss"] = None
        if len(zf_) >= min_fotos:
            st["z_fuss_median"] = round(float(np.median(zf_)), 3); st["z_fuss_mad"] = round(float(np.median(np.abs(zf_ - np.median(zf_)))), 3)
            st["z_fuss"] = st["z_fuss_median"] if st["z_fuss_mad"] <= FUSS_MAD_MAX else None   # uneinig -> nicht gemessen (Bau nimmt den Sweep-Fuss, Beleg)
        # 30.11.2026 BALKENKOEPFE je Strebe (konsole_mass): je gutem Foto Median ueber die Streben; zaehlt nur, wenn das Foto den Kopf an >= Anzahl-1 Streben sah
        # (Draht/Pfeiler davor -> weniger); Mass = Median ueber diese Fotos, nur wenn >= min_fotos und MAD von Hoehe und Breite <= KONSOLE_MAD_MAX
        KM_ = [(k["foto"], konsole_mass(k["Sf"], [(u_ - u0) / PX for u_ in st["u"]], zu + 0.3)) for k in gut if k.get("Sf") is not None]
        KM_ = [(f, m) for f, m in KM_ if m and m["n"] >= max(2, st["anzahl"] - 1)]
        st["konsole"] = None
        if len(KM_) >= min_fotos:
            H = np.array([m["h"] for _, m in KM_]); Bk = np.array([m["b"] for _, m in KM_]); Zk = np.array([m["z_oben"] for _, m in KM_])
            mad = lambda A: round(float(np.median(np.abs(A - np.median(A)))), 3)
            kn = dict(h=round(float(np.median(H)), 3), b=round(float(np.median(Bk)), 3), z_oben=round(float(np.median(Zk)), 3), h_mad=mad(H), b_mad=mad(Bk), z_mad=mad(Zk),
                      fotos=len(KM_), fotos_liste=[f for f, _ in KM_])
            kn["gemessen"] = bool(kn["h_mad"] <= KONSOLE_MAD_MAX and kn["b_mad"] <= KONSOLE_MAD_MAX and kn["h"] >= DRUCK_MIN_M_GP)
            st["konsole"] = kn
    kn_ = None
    if kpf and kz1 - kz0 >= 0.25:
        kn_ = knaggen_richtung({pm_: [k["Kn"].get(pm_) for k in gut if k.get("Kn")] for pm_ in kpf}, min_fotos)
        kn_.update(fotos=len([k for k in gut if k.get("Kn")]), band=[round(kz0, 3), round(kz1, 3)], w=round(wf - 0.05, 3),
                   quelle="galerie_punkte.knagge_richtung_wert: Richtung der Schraegkanten (Sobel gx*gy) beidseits jedes Pfostens im entzerrten Bruestungsfeld, Mehrheit je Pfosten",
                   hinweis="unten = Lambda (breit auf der Schwelle, Spitze am Pfosten), oben = V (breit unter dem Holm); None = Fotos uneinig -> Knaggen nicht bauen")
    # 18.12.2026 SCHWELLE/HOLM als Punkte aus guten Fotos (bruestung_baender): Median ueber die Fotos mit Dunkel-Hell-Dunkel-Schichtung, gemessen nur bei
    # >= min_fotos und MAD beider Kanten <= BAND_MAD_MAX (sonst Bau mit Baukasten-Annahme wie bisher)
    BB_ = [(k["foto"], bruestung_baender(k["Sb"], zo + 0.15)) for k in gut if k.get("Sb") is not None]; BB_ = [(f, m) for f, m in BB_ if m]
    bb = None
    if BB_:
        Hu = np.array([m["holm_unten"] for _, m in BB_]); So = np.array([m["schwelle_oben"] for _, m in BB_])
        mad = lambda A: round(float(np.median(np.abs(A - np.median(A)))), 3)
        bb = dict(holm_unten=round(float(np.median(Hu)), 3), schwelle_oben=round(float(np.median(So)), 3), holm_mad=mad(Hu), schwelle_mad=mad(So), fotos=len(BB_),
                  fotos_gut=len(gut), je_foto=[dict(foto=f, **m) for f, m in BB_])
        bb["gemessen"] = bool(len(BB_) >= min_fotos and bb["holm_mad"] <= BAND_MAD_MAX and bb["schwelle_mad"] <= BAND_MAD_MAX
                              and bb["holm_unten"] - bb["schwelle_oben"] >= 0.2 and bb["schwelle_oben"] - zu >= DRUCK_MIN_M_GP and zo - bb["holm_unten"] >= DRUCK_MIN_M_GP)
    log(f"  {len(kand)} Kandidaten, {len(gut)} gute Fotos; Streben {st}; Pfosten {pf}; Pfosten am oberen Holm {ph}; Knaggen {kn_ and kn_['richtung']}; "
        f"Bruestung {None if not bb else {k_: v_ for k_, v_ in bb.items() if k_ != 'je_foto'}}")
    if bilder is not None: bilder.extend([(F.get("id"), k, st) for k in gut[:6]])
    return dict(id=F.get("id"), u0=u0, u1=u1, z_band_streben=[round(zst0, 3), round(zst1, 3)], z_band_pfosten=[round(zpf0, 3), round(zpf1, 3)], w_streifen=round(wm, 3),
                fotos_kandidaten=len(kand), fotos_gut=len(gut), streben=st, pfosten=pf, pfosten_holm=ph, knaggen=kn_, bruestung_baender=bb, je_foto=je,
                verworfen=[dict(foto=k["foto"], grund=k["grund"]) for k in kand if k["grund"] != "gut"],
                quelle="tools/galerie_punkte.py: entzerrte Streifen je gutem Foto (SfM-Kameras kanten/kam.json), Mehrheit + MAD")


def kontrollbild(pfad, bilder):
    import cv2
    zeilen = []
    for fid, k, st in bilder:
        S = cv2.cvtColor(np.clip(k["S"], 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        for s in senken(k["S"]): c = int(round(s["i"])); cv2.line(S, (c, 0), (c, S.shape[0] - 1), (0, 0, 255), 2)
        cv2.putText(S, f"{fid} {k['foto'][:34]} {len(senken(k['S']))}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        zeilen.append(S)
    if not zeilen: return
    b = max(z.shape[1] for z in zeilen); zeilen = [cv2.copyMakeBorder(z, 0, 4, 0, b - z.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255)) for z in zeilen]
    cv2.imwrite(pfad, np.vstack(zeilen), [cv2.IMWRITE_JPEG_QUALITY, 85])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("kanten"); ap.add_argument("--fotos"); ap.add_argument("--stoermaske"); ap.add_argument("--aus")
    ap.add_argument("--min_fotos", type=int, default=3); a = ap.parse_args()
    od = os.path.dirname(os.path.abspath(a.objekt)); vj = os.path.join(od, "audit", "vorbauten_auto.json"); kj = os.path.join(a.kanten, "kam.json")
    if not (os.path.exists(vj) and os.path.exists(kj)): print("audit/vorbauten_auto.json oder kam.json fehlt"); return 2
    KA = json.load(open(kj))
    fdir = a.fotos or next((q_ for q_ in (os.path.join(a.kanten, "zusatz", "bilder"), os.path.join(os.path.dirname(os.path.abspath(a.kanten)), "fotos")) if os.path.isdir(q_)), "")
    obj = os.path.basename(od)
    if a.stoermaske: md = a.stoermaske
    else:
        sys.path.insert(0, T)
        try: import foto_stoermaske as FS; md = os.path.join(FS.CACHE, obj, FS.ROH)
        except Exception: md = None
    md = md if md and os.path.isdir(md) else None
    print(f"GALERIE-PUNKTE {obj}: Fotos {fdir}, Stoermaske {md or 'keine'}")
    aus = a.aus or os.path.join(od, "audit", "galerie_punkte.json"); E = []; B = []
    for F in json.load(open(vj)).get("fassaden", []):
        for gi, g in enumerate(F.get("gruppen", [])):
            if g.get("verworfen"): continue
            print(f"Fassade {F.get('id')} Gruppe {gi}:"); r = messen(F, g, KA, fdir, md, a.min_fotos, bilder=B)
            if r is None: print("  keine Galerie (kanten_mass.kasten / galerie fehlt)"); continue
            r["gruppe"] = gi; E.append(r)
    json.dump(dict(quelle="tools/galerie_punkte.py", stoermaske=md, fassaden=E), open(aus, "w"), indent=1, ensure_ascii=False)
    try: kontrollbild(aus[:-5] + ".jpg", B)
    except Exception as e: print("Kontrollbild:", type(e).__name__, e)
    ok = [e for e in E if (e.get("streben") or {}).get("anzahl")]
    for e in E: print(f"ERGEBNIS {e['id']}: Streben {(e.get('streben') or {}).get('anzahl')} aus {(e.get('streben') or {}).get('einig')}/{e.get('fotos_gut')} Fotos, Pfosten {(e.get('pfosten') or {}).get('anzahl')}")
    print("->", aus); return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
