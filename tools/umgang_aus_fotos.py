#!/usr/bin/env python3
"""umgang_aus_fotos.py <objekt.json> <fassade_fein-Ordner> [--aus audit/umgang_auto.json] [--bilder DIR] - OFFENER UMGANG unter der Traufe aus den Fotos (Kettenstufe 'bauplan').

Warum (21.11.2026, Schwabentor-Kette: hand_vergleich 'umgang FEHLT'): das 1-cm-Wandbild (fassade_ortho/fassade_fein) endet unter dem Dachueberstand - das Stufenmodell
verdeckt dort jede Kamera, der Laufgang unter der Traufe kommt im Wandbild nie vor. Darum hier direkt aus den kalibrierten Einzelfotos (K-*.json, Vertrauensregel wie fassade_ortho):
  1. je Hauptwand (Wandoberkante innerhalb 2 m der hoechsten, >= 3 m breit) das Band z_top - BAND .. z_top + 0,6 m jeder Frontkamera auf die Wandebene entzerren (2 cm Zellen);
  2. ZONE = KANTEN: Zeilenprofil des senkrechten Helligkeitsgradienten im Wandmittelteil (Eckquader-Raender aussen vor), je Foto; Median ueber die Fotos.
     Unterkante z0 = staerkste Hell->Dunkel-Kante (von unten gesehen) im Band (Schwelle des Umgangs vor dem Schatten des Ruecksprungs),
     Oberkante z1 = die Wandoberkante, an der das Dach ansetzt (staerkste Kante darueber, hoechstens 3 m ueber z0).
     DURCHBLICK-Probe: zwischen z0 und z1 muss das Bild dunkler sein als die Wand darunter (Schatten der zurueckgesetzten Wand) UND senkrechte Kanten (Pfosten) tragen,
     sonst kein Umgang (Fries/Gesims ohne Ruecksprung).
  3. PFOSTEN ZAEHLEN am entzerrten Band (wie foto_zaehlung, aber automatisch): Spaltenprofil des waagrechten Gradienten in der Zone, Paare (Pfostenkante links/rechts) mit
     Breite 0,1-0,6 m; Zahl je Foto, Ergebnis = Mehrheit ueber >= 2 Fotos je Wand. 24.11.2026: JE WAND gebaut (pfosten_kanten, Zaehlen nur am Foto); die Mehrheit
     ueber die Waende nur fuer Waende ohne eigene Zaehlung (ANNAHME im JSON). 26.11.2026: Zahl je Wand aus der REGELMAESSIGKEIT der Senken, je Foto auf die
     eigenen Eckpfosten normiert (pfosten_regelmaessig) statt Konsens fester 0,25-m-Haeufungen (Kalibrierstreuung bis 0,9 m, Rueckwand-Fenster, Eckpfosten im Rand).
24.11.2026 (Befund Hoehen-Angleich 1122): Entzerrung auf der GESETZTEN Wandlage (audit/schleife_korrekturen.json 'wandversatz', wie der Generator; ohne Eintrag
LoD2-Ebene wie bisher) statt immer auf der LoD2-Ebene (Wand 0,29-0,36 m dahinter -> Zeilen um Versatz x tan(Blickhoehe) zu tief). Der Deckel der Oberkante auf die
LoD2-Wandoberkante faellt nur, wenn triangulierte Fotokanten (Kantenstufe sweep.npz mit Traufzone) die Kante z1 auf der gesetzten Wand belegen (oberkante_belegt).
26.11.2026 (Schwellen-Tor): DURCHBLICK je Objekt aus den eigenen Fotos (durchblick_schwelle, zwei Durchgaenge; Fallback 0,3 als ANNAHME, Block
'schwellen_herleitung' im JSON); PFOSTEN_ANTEIL aus den Fotos (anteil_widerspruchsfrei, Fallback 0,6), Eckzone je Unterteilung (ecke_zone), Zaehlfenster bis z1.
Ausgabe: audit/umgang_auto.json (z0, z1, pfosten_je_seite, ecken der Wand-Hauptflucht, je Wand/Foto die Einzelwerte) + audit/umgang_auto.jpg (Kontrollbild mit Zone und Pfosten).
Exit 0 = Umgang gefunden, 3 = keiner belegt (JSON mit gefunden=false, Generator baut nichts).
ANNAHMEN (im JSON): Ruecksprungtiefe (kein Foto misst sie; bauteile.umgang Standard 0,9 m), Querschnitte.
"""
import sys, os, json, glob, argparse, numpy as np, cv2

ZELLE = 0.02


def kamera_ok(n, c, mit_tor):
    if n.startswith(("dl_", "neu__")): return bool(c.get("vertrauen"))
    if c.get("buendel_tor", {}).get("ok"): return True
    return (not mit_tor) and not n.startswith("video")


def projizieren(K, X):
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; p = X @ R.T + np.array(K["t"], float); z = p[:, 2]
    x = p[:, 0] / z; y = p[:, 1] / z; f_ = 1 + float(K.get("k1") or 0) * (x * x + y * y)
    return K["f_px"] * x * f_ + K["cx"], K["f_px"] * y * f_ + K["cy"], z


def hauptwaende(F_all):
    zt = max(F["z"][1] for F in F_all)
    return [F for F in F_all if F["z"][1] >= zt - 2.0 and F["u"][1] - F["u"][0] >= 3.0]


def band_entzerren(F, K, im, z_lo, z_hi, versatz=0.0):
    """Band der Wand auf die Ebene o + versatz * n entzerren (versatz = gesetzte Wandlage, + = aussen; 0 = LoD2-Ebene wie vor dem 24.11.2026)."""
    o = np.array(F["o"], float) + float(versatz) * np.array(F["n"], float)[:2]; d = np.array(F["d"], float)
    uu = np.arange(F["u"][0], F["u"][1], ZELLE); zz = np.arange(z_hi, z_lo, -ZELLE)
    U, Zg = np.meshgrid(uu, zz); X = np.stack([o[0] + U * d[0], o[1] + U * d[1], Zg], -1).reshape(-1, 3)
    mx, my, zc = projizieren(K, X); H, W = im.shape[:2]
    ok = (zc > 0.5) & (mx >= 0) & (mx < W - 1) & (my >= 0) & (my < H - 1)
    b = cv2.remap(im, mx.reshape(U.shape).astype(np.float32), my.reshape(U.shape).astype(np.float32), cv2.INTER_AREA if False else cv2.INTER_LINEAR, borderValue=(0, 0, 0))
    return b, ok.reshape(U.shape), uu, zz


def wandlage(F, korrekturen_json, z):
    """GESETZTE Wandlage der Fassade (m, + = aussen) aus audit/schleife_korrekturen.json (tools/wandlage_fotokanten.py: Fotokanten-Ebene + Wolke bestaetigt),
    gleiche Zuordnung wie der Generator (bauteile.wandversatz_fassade, Hoehenbereich z). Ohne belegten Eintrag 0 = LoD2-Ebene (Fallback wie bisher).
    24.11.2026 (Befund Hoehen-Angleich 1122): entzerrt auf der LoD2-Ebene, die Wand liegt 0,29-0,36 m dahinter -> jede Zeile im Foto um Versatz x tan(Blickhoehe)
    zu tief (bei 60 Grad 0,6 m), die Einzelfotos streuten z1 36,46..37,32."""
    try:
        import bauteile as BT
        return float(BT.wandversatz_fassade(korrekturen_json, np.array(F["o"], float), F["n"], z=z))
    except Exception: return 0.0


KANTE_MIN_PUNKTE, KANTE_DECKUNG, KANTE_REFS, KANTE_TOL = 20, 0.5, 3, 0.15   # wie traufe_aus_fotos.stirn_aus_kanten (Linie ueber die Wand, Formfamilie >= 3 Fotos)


def oberkante_belegt(P, ref, W, versatz, z1, tol=KANTE_TOL, rand=0.2):
    """Belegen triangulierte FOTOKANTEN (Kantenstufe sweep.npz, seit 24.11. mit Traufzone ueber der Wandoberkante) eine waagrechte Kante in z1 auf der
    gesetzten Wand? Je Hauptwand: Punkte |w - versatz| <= tol, Wandmittelteil, |z - z1| <= 0,1 -> >= KANTE_MIN_PUNKTE, >= 2 x mittlere 0,2-m-Scheibe in z1 +-0,6,
    Deckung >= KANTE_DECKUNG der 0,5-m-Abschnitte, >= KANTE_REFS Referenzfotos. Belegt, wenn mindestens die Haelfte der Hauptwaende zustimmt.
    Liefert (belegt, je Wand dict)."""
    if P is None or not len(P) or not W: return False, []
    erg = []
    for F in W:
        o = np.array(F["o"], float); d = np.array(F["d"], float); n = np.array(F["n"], float)[:2]; u0, u1 = F["u"]; b_ = rand * (u1 - u0)
        q = P[:, :2] - o; w = q @ n - versatz.get(F["id"], 0.0); u = q @ d; ins = (np.abs(w) <= tol) & (u >= u0 + b_) & (u <= u1 - b_)
        k = ins & (np.abs(P[:, 2] - z1) <= 0.1); um = ins & (np.abs(P[:, 2] - z1) <= 0.6); c = int(k.sum()); mittel = float(um.sum()) / 6.0
        ab = np.arange(u0 + b_, u1 - b_ + 1e-9, 0.5); deck = (len(np.unique(np.digitize(u[k], ab))) / max(len(ab) - 1, 1)) if c else 0.0; nref = len(np.unique(np.asarray(ref)[k])) if c else 0
        ok = c >= KANTE_MIN_PUNKTE and c >= 2.0 * mittel and deck >= KANTE_DECKUNG and nref >= KANTE_REFS
        erg.append(dict(id=F["id"], punkte=c, mittel=round(mittel, 1), deckung=round(min(deck, 1.0), 2), refs=nref, belegt=bool(ok)))
    return sum(e["belegt"] for e in erg) >= max(1, (len(W) + 1) // 2), erg


def band_verschiebung(wv, C, o_wand, n, zt, band):
    """Hoehenverschiebung des Bands auf der gesetzten Wand: dieselbe Bildzeile, die auf der LoD2-Ebene z zeigte, zeigt auf der um wv (+ = aussen) versetzten Wand
    z - wv * tan(Blickhoehe). Das Band wird um diesen Betrag (an der Wandoberkante zt) mitgeschoben, damit die Zonen-Suchfenster (Anteile des Bands) denselben
    Bildausschnitt sehen wie bisher - 1122 f00: sonst lag die Umgang-Unterkante (36,3) ueber dem Suchfenster und z0 sprang auf 34,1. Guard: |Verschiebung| <= band/2."""
    hd = float((np.asarray(C, float)[:2] - np.asarray(o_wand, float)[:2]) @ np.asarray(n, float)[:2])
    if wv == 0 or hd <= 0.5: return 0.0
    return float(np.clip(-wv * (zt - float(C[2])) / hd, -band / 2, band / 2))


def zone_aus_band(grau, ok, zz, rand=0.2):
    """Zeilenprofil im Wandmittelteil -> (z0, z1, probe) oder None. grau float 0..1, Zeile 0 = oben."""
    n = grau.shape[1]; a, b = int(n * rand), int(n * (1 - rand))
    g = grau[:, a:b]; m = ok[:, a:b]
    if m.mean() < 0.6: return None
    zeile = np.array([np.median(g[i][m[i]]) if m[i].sum() > 10 else np.nan for i in range(g.shape[0])])
    if np.isnan(zeile).mean() > 0.2: return None
    zeile = np.where(np.isnan(zeile), np.nanmedian(zeile), zeile); s = cv2.GaussianBlur(zeile.reshape(-1, 1).astype(np.float32), (1, 5), 0).ravel()
    dz = s[2:] - s[:-2]                                  # Zeile i+1: >0 = nach unten heller (dunkler Streifen darueber hoert auf)
    unten = int(len(s) * 0.85)                           # untere 15 % = Referenzwand
    ref = float(np.median(s[unten:]))
    # Unterkante: Uebergang dunkel (oben) -> hell (unten): groesstes dz in der unteren Bandhaelfte (oberhalb der Referenz)
    lo, hi = int(len(s) * 0.25), unten
    i0 = lo + int(np.argmax(dz[lo:hi])) + 1
    # Oberkante: oberhalb i0 die staerkste Zeilenkante (Raehm/Dachansatz/Traufe - Untersicht dunkler ODER Himmel heller: Betrag) zwischen i0 - 3 m und i0 - 0,6 m
    j_lo = max(1, i0 - int(3.0 / ZELLE)); j_hi = max(j_lo + 1, i0 - int(0.6 / ZELLE))
    i1 = j_lo + int(np.argmax(np.abs(dz[j_lo:j_hi]))) + 1
    zone = s[i1:i0]
    probe = dict(kante_unten=round(float(dz[i0 - 1]), 3), kante_oben=round(float(dz[i1 - 1]), 3), hell_wand=round(ref, 3), hell_zone=round(float(np.median(zone)), 3))
    return float(zz[i0]), float(zz[i1]), probe


SCHWELLE_SUCHE = (0.06, 0.6)     # Oberkante der Schwelle (Bruestungsbalken) wird 0,06..0,6 m ueber z0 gesucht (Detektorfenster, kein Bauteilmass)
SCHWELLE_KANTE = 0.03            # Mindestsprung der Zeilenhelligkeit (hell darueber -> dunkel darunter) fuer eine erkannte Schwellen-Oberkante
PFOSTEN_ANTEIL = 0.6             # FALLBACK (ANNAHME) fuer anteil_widerspruchsfrei: Pfosten = Spalte in >= 60 % der Fensterzeilen schmal-dunkel; auch Klassengrenze in durchblick_schwelle
DURCHBLICK = 0.3                 # Oeffnungen sichtbar: 75-%-Helligkeit im Zaehlfenster >= DURCHBLICK x Wandhelligkeit unter z0, sonst Foto blind (None);
                                 # 1122: blinde Untersichten (Decke dunkel hinter den Pfosten) 0,03-0,27, sehende 0,34-0,99
DURCHBLICK_MIN_FOTOS = 3         # Formfamilie >= 3 Fotos (CLAUDE.md): je Klasse (mit / ohne sichtbaren Pfosten) mindestens so viele Fotos fuer durchblick_schwelle


def durchblick_schwelle(fotos, struktur=PFOSTEN_ANTEIL, n_min=DURCHBLICK_MIN_FOTOS):
    """DURCHBLICK AUS DEN FOTOS DES OBJEKTS (26.11.2026, Schwellen-Tor; vorher fest 0,3 nur an 1122). fotos = [(verhaeltnis, sc_max)] aller ausgewerteten Fotos
    (verhaeltnis = 75-%-Helligkeit im Zaehlfenster / Wandhelligkeit darunter, gleiches Foto). Selbst-Kalibrierung am Objekt: Fotos, deren staerkste Spalte als
    Pfosten zaehlen wuerde (sc_max >= struktur = PFOSTEN_ANTEIL: senkrechte Struktur sichtbar), gegen Fotos ohne solche Spalte, beide nur mit
    beschattetem Zaehlfenster (0 < verhaeltnis < 1). Schwelle = geometrische Mitte der
    beiden Median-Verhaeltnisse (Verhaeltnis = Faktor, darum logarithmische Mitte). GUARD: je Klasse >= n_min Fotos, Median blind < Median sehend, 0 < D < 1
    (D >= 1 hiesse 'Zaehlfenster heller als die Wand' - dann ist es kein beschatteter Umgang, Kaufhaus 26.11.: Mediane 1,42 / 4,07).
    -> (D, quelle, annahme_grund) - annahme_grund != None = FALLBACK DURCHBLICK."""
    # nur beschattete Zaehlfenster (0 < v < 1): der Umgang liegt im Schatten des Dachs; v >= 1 = Fenster heller als die Wand (Himmel, Ueberbelichtung, kein
    # Ruecksprung) gehoert zu keiner der beiden Klassen (1120: 'ohne Struktur' Median 1,005 > 'mit' 0,48 - die hellen Fotos verdrehten die Klassen)
    S = [float(v) for v, m in fotos if v is not None and m is not None and m >= struktur and 0 < v < 1]
    B = [float(v) for v, m in fotos if v is not None and m is not None and m < struktur and 0 < v < 1]
    if len(S) < n_min or len(B) < n_min: return DURCHBLICK, "", f"zu wenige Fotos je Klasse (mit senkrechter Struktur {len(S)}, ohne {len(B)}; mindestens {n_min})"
    ms, mb = float(np.median(S)), float(np.median(B)); d = float(np.sqrt(ms * mb))
    if not (mb < ms and 0.0 < d < 1.0): return DURCHBLICK, "", f"Klassen nicht getrennt oder kein Schatten (Median sehend {ms:.3f}, blind {mb:.3f}, Mitte {d:.3f})"
    return round(d, 4), f"geometrische Mitte der Median-Verhaeltnisse: {len(S)} Fotos mit senkrechter Struktur {ms:.3f}, {len(B)} ohne {mb:.3f}", None


PFOSTEN_MPP_FAKTOR = 2.0         # Zusatzfotos fuer die Pfosten bis 2 x max_mpp (Pfosten 0,24 m breit: bei 6 cm/px noch 4 px; erhoehte Fernsichten)


def schwelle_oben(grau, ok, zz, z0, rand=0.2):
    """Oberkante der Schwelle (dunkler Balken, auf dem die Pfosten stehen) im Zeilenprofil: von z0 aufwaerts der staerkste Uebergang hell (oben, Durchblick
    auf die Rueckwand) -> dunkel (unten, Schwelle) innerhalb SCHWELLE_SUCHE. None, wenn kein Sprung >= SCHWELLE_KANTE (z. B. Zone ganz im Schatten)."""
    n = grau.shape[1]; a, b = int(n * rand), int(n * (1 - rand)); g = grau[:, a:b]; m = ok[:, a:b]
    zeile = np.array([np.median(g[i][m[i]]) if m[i].sum() > 10 else np.nan for i in range(g.shape[0])])
    if np.isnan(zeile).all(): return None
    zeile = np.where(np.isnan(zeile), np.nanmedian(zeile), zeile); s = cv2.GaussianBlur(zeile.reshape(-1, 1).astype(np.float32), (1, 5), 0).ravel()
    dz = np.zeros_like(s); dz[1:-1] = s[2:] - s[:-2]                  # Zeile i: < 0 = nach unten dunkler
    k = np.where((zz >= z0 + SCHWELLE_SUCHE[0]) & (zz <= z0 + SCHWELLE_SUCHE[1]))[0]
    if len(k) < 3: return None
    i = k[int(np.argmin(dz[k]))]
    return float(zz[i]) if dz[i] <= -SCHWELLE_KANTE else None


def pfosten_zaehlen(grau, ok, zz, uu, z0, z1, b_max=0.4, rand=0.08, quer=1.0, durchblick=DURCHBLICK, anteil=PFOSTEN_ANTEIL, diag=None):
    """Pfosten vor dem Ruecksprung: im Zaehlfenster das Spaltenprofil der Helligkeit, SCHMALE dunkle Senken (Black-Hat mit Fensterbreite b_max: breite dunkle
    Flaechen wie Eckquader der Rueckwand fallen heraus), Hoehe > 4 x MAD.
    26.11.2026 (Fotozaehlung 1122: alle 4 Seiten 4 Pfosten mit Ecken, Kette 4/3/2/Mehrheit 2): Zaehlfenster UEBER der Schwellen-Oberkante (schwelle_oben)
    statt z0 + 10..45 % der Zone - bei kurz erkannter Zone (z1 an einer Zwischenkante, 0,6 m) lag das alte Fenster ganz auf dem dunklen Schwellenbalken,
    Pfosten unsichtbar -> '2'. Ohne erkannte Schwelle Fensterbeginn z0 + 10 %. Pfosten = senkrecht durchgehend (Anteil der Zeilen), nicht Spaltenmedian.
    Foto ohne Durchblick (Untersicht: dunkle Umgangsdecke hinter den Pfosten, oder Schatten) liefert None (keine Stimme) statt 2 - vorher ueberstimmten
    blinde Fotos die sehenden im Konsens. quer = cos(Blickwinkel zur Wandnormale) fuer die Schraegsicht-Breite.
    Gezaehlt werden die inneren Pfosten (Mittelteil ohne 'rand' je Seite); die Eckpfosten stehen in der dunklen Ecke vor den Eckquadern und sind dort nicht
    trennbar -> + 2 (ANNAHME Eckpfosten, im JSON vermerkt), wenn die Zone bis an beide Wandenden reicht. Liefert (anzahl_mit_ecken, lagen_u_innen)."""
    h = z1 - z0; zs = schwelle_oben(grau, ok, zz, z0)
    lo = z0 + 0.1 * h if zs is None else zs + 0.04
    # 26.11.2026 Schwellen-Tor: Fenster bis zur gemessenen Zonen-Oberkante z1 DIESES Fotos (Raehm/Dachansatz, zone_aus_band) statt fest 0,8 m ueber der
    # Schwelle (PFOSTEN_FENSTER entfernt: an 1122 reichte das feste Fenster in 6 von 8 f02-Fotos ueber z1 in Raehm/Dach; schwab_v3 f03 eigene Zaehlung damit 5, Foto 4)
    hi = min(z1, float(zz[0])) - 0.04
    if diag is not None: diag["fenster"] = [round(lo, 2), round(hi, 2)]
    r = (zz >= lo) & (zz <= hi)
    if r.sum() < 5: return None, []
    g = grau[r]; m = ok[r]
    if m.mean() < 0.6: return None, []
    a, b = int(g.shape[1] * rand), int(g.shape[1] * (1 - rand))
    wr = (zz >= z0 - 1.0) & (zz <= z0 - 0.2); wm = ok[wr][:, a:b]
    if wm.sum() > 20:                                                    # Durchblick-Probe gegen die Wand unter der Zone (gleiches Foto, gleiche Belichtung)
        hell = float(np.median(grau[wr][:, a:b][wm])); mz = m[:, a:b]
        if mz.sum() > 20:
            vh = float(np.percentile(g[:, a:b][mz], 75)) / max(hell, 1e-3)
            if diag is not None: diag["verhaeltnis"] = round(vh, 4)
            if durchblick is not None and vh < durchblick: return None, []
    # SENKRECHT DURCHGEHEND: je Zeile Black-Hat (schmale dunkle Senke) ueber der Zeilenschwelle; Pfosten = Spalte, die in >= PFOSTEN_ANTEIL der Zeilen
    # dunkel-schmal ist (Fenster/Quader der Rueckwand und Kabelstuecke decken nur einen Teil der Hoehe). Schraegsicht (cw < 1): Pfosten erscheint auf der
    # Wandebene breiter (Seitenflaeche) -> Fensterbreite b_max / cw (hoechstens 1 m).
    bm = min(1.0, b_max / max(float(quer), 0.3)); k = 2 * int(bm / ZELLE / 2) + 1
    gb = cv2.GaussianBlur(np.ascontiguousarray(g, np.float32), (3, 1), 0)
    bh = cv2.morphologyEx(gb, cv2.MORPH_BLACKHAT, np.ones((1, k), np.uint8))
    x = bh[:, a:b]; med = np.median(x, axis=1, keepdims=True); mad = np.median(np.abs(x - med), axis=1, keepdims=True) + 1e-3
    sc = ((x > med + np.maximum(4 * mad, 0.04)) & m[:, a:b]).mean(axis=0)
    if diag is not None: diag["sc_max"] = round(float(sc.max()), 4) if len(sc) else 0.0; diag["_sc"] = (sc, uu[a:a + len(sc)], bm)   # fuer anteil_widerspruchsfrei
    L = senken_lagen(sc, uu[a:a + len(sc)], bm, anteil)
    return len(L) + 2, L


def senken_lagen(sc, uu_a, bm, anteil=PFOSTEN_ANTEIL):
    """Pfostenachsen aus dem Spaltenanteil sc (Anteil der Fensterzeilen, in denen die Spalte schmal-dunkel ist): zusammenhaengende Spalten mit sc >= anteil,
    mindestens 4 cm breit; zwei Spitzen naeher als bm = beide Kanten desselben Pfostens = ein Pfosten. uu_a = u der Spalten von sc."""
    L = []; j = 0
    while j < len(sc):
        if sc[j] >= anteil:
            e = j
            while e < len(sc) and sc[e] >= anteil: e += 1
            u_ = float(uu_a[(j + e - 1) // 2])                                               # Mitte des Abschnitts (Pfostenachse)
            if (e - j) * ZELLE >= 0.04 and not (L and u_ - L[-1] < bm): L.append(u_)         # Doppelspitze (zwei Kanten desselben Pfostens) = ein Pfosten
            j = e
        else: j += 1
    return L


ANTEIL_RASTER = 0.05   # Suchraster fuer anteil_widerspruchsfrei (Aufloesung; Suchbereich 0,5 < a < 1 = Definition 'durchgehend': mehr als die Haelfte der Fensterzeilen)


def anteil_widerspruchsfrei(waende):
    """PFOSTEN_ANTEIL AUS DEN FOTOS DES OBJEKTS (26.11.2026, Schwellen-Tor; vorher fest 0,6). waende = [(u0, u1, [(sc, uu_a, bm) je abstimmendem Foto])],
    sc = Spaltenanteil der Fensterzeilen, in denen die Spalte schmal-dunkel ist (pfosten_zaehlen). Fuer jede Schwelle t des Rasters (0,5 < t < 1:
    'durchgehend' heisst per Definition mehr als die Haelfte der Fensterzeilen; Raster ANTEIL_RASTER) die Wandzahlen aus pfosten_regelmaessig.
    Strengere Schwellen lassen nur durchgehendere Senken zu - sie verlieren Pfosten (Wand ohne eigene Zahl), erfinden aber keine. Gewaehlt wird die
    KLEINSTE Schwelle, deren Wandzahlen keiner strengeren Schwelle WIDERSPRECHEN (gleiche Wand, beide mit Zahl, verschiedene Zahl): so viele eigene
    Wandzahlen wie moeglich, ohne dass eine nur halbhohe Senke (Rueckwandfenster, Kabel) eine Zahl kippt. Messung 26.11.: 1122, 1120, schwab_v3 geben
    ueber 0,55..0,95 nur 4 oder keine Zahl (kein Widerspruch) -> 0,55, 1122 dann 3 eigene Wandzahlen statt 2 bei 0,6.
    GUARD: mindestens eine Wandzahl, sonst FALLBACK PFOSTEN_ANTEIL (ANNAHME). -> (anteil, quelle, annahme_grund, verlauf)."""
    raster = [round(0.5 + k * ANTEIL_RASTER, 4) for k in range(1, int(round(0.5 / ANTEIL_RASTER)))]
    verlauf = []
    for t in raster:
        vec = []
        for u0, u1, S in waende:
            r = pfosten_regelmaessig([senken_lagen(sc, ua, bm, t) for sc, ua, bm in S], u0, u1) if len(S) >= 2 else None
            vec.append(None if r is None else r["anzahl"])
        verlauf.append([t, vec])
    for i, (t, vec) in enumerate(verlauf):
        if all(v is None for v in vec): continue
        if all(a_ is None or b_ is None or a_ == b_ for _, v2 in verlauf[i + 1:] for a_, b_ in zip(vec, v2)):
            return t, f"kleinste widerspruchsfreie Schwelle {t} (Wandzahlen {vec}; strengere Schwellen widersprechen nicht)", None, verlauf
    return PFOSTEN_ANTEIL, "", "keine Schwelle im Raster liefert widerspruchsfreie Wandzahlen", verlauf


def pfosten_konsens(listen, toleranz=0.25, anteil=0.5):
    """Pfostenlagen mehrerer Fotos derselben Wand: Haeufung (Abstand < toleranz) zaehlt, wenn sie in >= anteil der Fotos (mind. 2) vorkommt
    (Kabel, Laternen, Rueckwand-Quader treffen nur einzelne Fotos). Liefert sortierte Mittellagen."""
    n = len(listen)
    if n < 2: return None
    alle = sorted((u, i) for i, L in enumerate(listen) for u in L); hauf = []
    for u, i in alle:
        if hauf and u - hauf[-1][-1][0] < toleranz: hauf[-1].append((u, i))
        else: hauf.append([(u, i)])
    return [round(float(np.mean([u for u, _ in h])), 2) for h in hauf if len({i for _, i in h}) >= max(2, anteil * n)]


REGEL_TOL = 0.2        # Treffer-Toleranz einer Pfostenlage = 20 % des Pfostenabstands (relativ, nicht in m: Kalibrierfehler skalieren mit)
REGEL_MIN_ABSTAND = 1.0  # kleinster Pfostenabstand, der geprueft wird (m; Durchgang zwischen Pfosten, Detektorgrenze)
REGEL_STRAFE_FEHLT, REGEL_STRAFE_EXTRA = 1.0, 0.5   # Bewertung je Unterteilung: Treffer - 1,0 x fehlende Lage - 0,5 x ueberzaehlige Senke (Fenster, Kabel)


def ecke_zone(m):
    """EIGENE ECKZONE DER HYPOTHESE m (26.11.2026 Schwellen-Tor, ersetzt die feste ECKE_ZONE 0,15): bei m gleichen Feldern liegt der erste innere Pfosten
    einen Pfostenabstand ~ Wandlaenge / m hinter dem Eckpfosten. Eine Senke naeher am Wandende als der HALBE Abstand liegt naeher am Eckpfosten als am
    ersten inneren Pfosten -> Eckpfosten. zone = 1 / (2 m) (Anteil der Wandlaenge), keine Zahl vorgegeben; Guard m >= 1 -> 0 < zone <= 0,5.
    Voraussetzung (ANNAHME, je Wand als ecke_zone im JSON): Versatz Eckpfosten <-> LoD2-Wandende < halber Pfostenabstand (1122 f02: 1,3 m bei Abstand 3,4 m)."""
    return 0.5 / max(1, int(m))


def ecken_trennen(L, u0, u1, zone):
    """Senken EINES Fotos (ganze Wandbreite) -> (a, b, innen, a_belegt, b_belegt, n_zone): a/b = aeusserste Senke in der Eckzone je Wandende (Eckpfosten
    DIESES Fotos), sonst das LoD2-Wandende; innen = Senken ausserhalb beider Eckzonen; n_zone = weitere Senken in den Eckzonen (neben dem Eckpfosten,
    zaehlen in pfosten_regelmaessig als ueberzaehlig). zone = Anteil der Wandlaenge (ecke_zone(m)). 26.11.2026 (1122zl f02: Eckpfosten u 4,5 lag 1,3 m
    vor dem LoD2-Wandende 5,8 und galt als innerer Pfosten -> 5)."""
    lw = float(u1 - u0); zl, zr = u0 + zone * lw, u1 - zone * lw
    li = [x for x in L if x <= zl]; re = [x for x in L if x >= zr]
    a = min(li) if li else float(u0); b = max(re) if re else float(u1)
    return a, b, [x for x in L if zl < x < zr], bool(li), bool(re), max(0, len(li) - 1) + max(0, len(re) - 1)


def pfosten_regelmaessig(listen, u0, u1):
    """PFOSTENZAHL AUS DER REGELMAESSIGKEIT (26.11.2026, Lauf 1122zl: Konsens mit fester 0,25-m-Toleranz gab [5,4,3,3] statt der Fotozaehlung 4 an allen
    Waenden). Ursachen: (1) die Pfostenlagen streuen zwischen den Fotos um bis 0,9 m (Kalibrierung der Netzfotos: Versatz UND Massstab), (2) ein Fenster
    der Rueckwand ist eine schmale dunkle Senke in allen Fotos (Konsens bestaetigt es), (3) der Eckpfosten lag innerhalb des festen 8-%-Rands.
    Darum je Foto auf die EIGENEN Eckpfosten normieren (t = (u - a) / (b - a), ecken_trennen) und fuer jede Unterteilung m (m - 1 innere Pfosten,
    gleichmaessiger Abstand wie gebaut) zaehlen: Treffer (|t - k/m| <= REGEL_TOL / m, je Lage und Foto hoechstens einer), fehlende Lagen, ueberzaehlige
    Senken. Gueltig nur, wenn jede Lage in mindestens einem Foto getroffen wird (sonst passt ein halbierter Abstand ueber Fenster); Bestes = hoechste
    Bewertung, bei Gleichstand kleineres m. Keine Zahl vorgegeben: m laeuft 1..Wandlaenge/REGEL_MIN_ABSTAND.
    listen = Senken je Foto (u, ganze Wand). Nur Fotos mit mindestens einer inneren Senke stimmen ab (ohne innere Senke ist die Unterteilung offen).
    Liefert None (weniger als 2 abstimmende Fotos) oder dict(anzahl (mit Ecken), m, lagen_u (innen, in LoD2-u mit Median-Ecken), fotos, bewertung je m)."""
    M = max(1, int((u1 - u0) / REGEL_MIN_ABSTAND)); bew = {}; best = None; fo_m = {}
    for m in range(1, M + 1):
        # Eckzone je Hypothese (ecke_zone): Eckpfosten und innere Senken je Foto haengen an m; weitere Senken in der Eckzone = ueberzaehlig (sonst
        # verschluckte die breite Zone kleiner m Senken ohne Strafe)
        fo = []
        for L in listen:
            a, b, inn, _, _, nz = ecken_trennen(sorted(L), u0, u1, ecke_zone(m))
            if inn and b - a > 1e-6: fo.append((a, b, [(x - a) / (b - a) for x in inn], nz))
        fo_m[m] = fo
        if len(fo) < 2: continue
        zaehne = [k / m for k in range(1, m)]; tol = REGEL_TOL / m; treffer = fehlt = extra = 0; je_zahn = [0] * len(zaehne)
        for _, _, ts, nz in fo:
            extra += nz
            frei = list(ts)
            for k, z in enumerate(zaehne):
                d_ = [abs(t - z) for t in frei]
                if d_ and min(d_) <= tol: frei.pop(int(np.argmin(d_))); treffer += 1; je_zahn[k] += 1
                else: fehlt += 1
            extra += len(frei)
        gueltig = all(n_ >= 1 for n_ in je_zahn)
        s = treffer - REGEL_STRAFE_FEHLT * fehlt - REGEL_STRAFE_EXTRA * extra; bew[m] = dict(punkte=round(s, 2), treffer=treffer, fehlt=fehlt, extra=extra, gueltig=gueltig)
        if gueltig and (best is None or s > bew[best]["punkte"]): best = m
    if best is None: return None
    fo = fo_m[best]; a_m = float(np.median([f[0] for f in fo])); b_m = float(np.median([f[1] for f in fo]))
    return dict(anzahl=best + 1, m=best, lagen_u=[round(a_m + (b_m - a_m) * k / best, 2) for k in range(1, best)], ecken_u=[round(a_m, 2), round(b_m, 2)],
                fotos=len(fo), ecke_zone=round(ecke_zone(best), 4), bewertung=bew)


def waende_umlauf(W):
    """Hauptwaende nach Winkel um den Schwerpunkt sortiert (Reihenfolge der Ecken/Kanten im Umlauf)."""
    mitte = np.mean([np.array(F["o"], float) for F in W], axis=0)
    return sorted(W, key=lambda F: np.arctan2(F["o"][1] - mitte[1], F["o"][0] - mitte[0]))


def pfosten_kanten(W, je_wand_zahl, fallback):
    """PFOSTENZAHL JE KANTE des Umlaufs (24.11.2026, Weg-Analyse WEG_HAND_ZU_KETTE: Mehrheit ueber alle Waende gab 2 je Seite, obwohl f00 allein 4 zaehlt -
    Zaehlen nur am Foto). Kante k (Ecke k -> Ecke k+1, ecken_aus_waenden) liegt auf der Wand waende_umlauf(W)[k+1]; sie bekommt die Zahl aus DEREN Fotos
    (pfosten_konsens), nur ohne eigene Zaehlung die Mehrheit 'fallback' (als ANNAHME genannt). Liefert (liste, annahmen)."""
    U = waende_umlauf(W); n = len(U); out = []; ann = []
    for k in range(n):
        F = U[(k + 1) % n]; z = je_wand_zahl.get(F["id"])
        if z is None: out.append(int(fallback)); ann.append(f"ANNAHME: Wand {F['id']} ohne eigene Pfostenzaehlung -> Mehrheit der Waende ({int(fallback)})")
        else: out.append(int(z))
    return out, ann


def ecken_aus_waenden(W):
    """Schnittpunkte aufeinanderfolgender Wandfluchten (nach Winkel um den Schwerpunkt sortiert) = Umgangs-Ecken im Umlauf."""
    W = waende_umlauf(W); E = []
    for A, B in zip(W, W[1:] + W[:1]):
        pa, da = np.array(A["o"], float), np.array(A["d"], float); pb, db = np.array(B["o"], float), np.array(B["d"], float)
        M_ = np.array([da, -db]).T
        if abs(np.linalg.det(M_)) < 0.3: return None    # zwei fast parallele Fluchten nebeneinander - kein geschlossener Umlauf
        s = np.linalg.solve(M_, pb - pa); E.append((pa + s[0] * da).tolist())
    return E


def mehrheit(werte):
    w = [x for x in werte if x is not None]
    if not w: return None, 0
    v, n = np.unique(w, return_counts=True); return int(v[np.argmax(n)]), int(n.max())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("fein"); ap.add_argument("--aus"); ap.add_argument("--band", type=float, default=5.0)
    ap.add_argument("--max_fotos", type=int, default=6); ap.add_argument("--max_mpp", type=float, default=0.03)
    ap.add_argument("--kanten", help="sweep.npz der Kantenstufe (Standard <daten>/<objekt>/kanten/sweep.npz): Beleg fuer eine Oberkante ueber der LoD2-Wandoberkante")
    ap.add_argument("--korrekturen", help="schleife_korrekturen.json (Standard audit/ des Objekts): gesetzte Wandlage"); a = ap.parse_args()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    od = os.path.dirname(os.path.abspath(a.objekt)); root = os.path.dirname(os.path.dirname(od)); obj = json.load(open(a.objekt))
    aus = a.aus or os.path.join(od, "audit", "umgang_auto.json"); os.makedirs(os.path.dirname(aus), exist_ok=True)
    F_all = json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]; W = hauptwaende(F_all)
    kams = {}
    for kf in glob.glob(os.path.join(od, "messprotokoll", "K-*.json")):
        c = json.load(open(kf)).get("kamera")
        if isinstance(c, dict) and "rvec" in c and "cx" in c: kams[os.path.basename(kf)[2:-5]] = c
    mit_tor = any("buendel_tor" in c for c in kams.values()); kams = {n: c for n, c in kams.items() if kamera_ok(n, c, mit_tor)}
    fd = obj.get("fotos_dir", ""); fd = fd if os.path.isabs(fd) else os.path.join(root, fd)
    erg = dict(quelle="tools/umgang_aus_fotos.py: Band unter der Traufe aus kalibrierten Einzelfotos auf die Wandebene entzerrt, Zone aus Zeilenkanten, Pfosten aus Spaltenprofil",
               fotos_dir=obj.get("fotos_dir", ""), waende=[], gefunden=False); kontroll = []
    kj = a.korrekturen or os.path.join(od, "audit", "schleife_korrekturen.json"); versatz = {}
    # 26.11.2026 (Schwellen-Tor): ZWEI DURCHGAENGE. 1. je Wand die ersten 3 x max_fotos auswertbaren Fotos ohne Durchblick-Probe auswerten (Verhaeltnis + staerkste
    # Spalte je Foto) -> DURCHBLICK aus den Fotos DIESES Objekts (durchblick_schwelle, Fallback feste Zahl als ANNAHME); 2. Fotoauswahl wie bisher mit dieser Schwelle.
    # Die Bilder werden je Foto nur einmal gelesen und entzerrt (Zwischenspeicher).
    ctx = []
    for F in W:
        zt = float(F["z"][1]); z_lo, z_hi = zt - a.band, zt + 0.6; wv = wandlage(F, kj, (z_lo, z_hi)); versatz[F["id"]] = wv
        o = np.array(F["o"], float) + wv * np.array(F["n"], float)[:2]; d = np.array(F["d"], float); nv = np.array([F["n"][0], F["n"][1], 0.0])
        Pm = np.array([o[0] + d[0] * np.mean(F["u"]), o[1] + d[1] * np.mean(F["u"]), zt - 1.0]); kand = []
        for n, K in kams.items():
            R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; C = -R.T @ np.array(K["t"], float); v = C - Pm; dist = float(np.linalg.norm(v)); cw = float(v @ nv / dist)
            if cw < 0.3: continue
            mpp = dist / (K["f_px"] * cw)
            if mpp <= PFOSTEN_MPP_FAKTOR * a.max_mpp: kand.append((mpp, n, K, C, cw))   # Fotos ueber max_mpp nur fuer die Pfosten (Zone bleibt <= max_mpp)
        kand.sort(key=lambda q: q[0]); ctx.append(dict(F=F, zt=zt, z_lo=z_lo, z_hi=z_hi, wv=wv, o=o, nv=nv, kand=kand, memo={}))

    def auswerten(c_, i):
        """Foto i der Kandidatenliste der Wand c_: Band entzerren, Zone, Pfosten ohne Durchblick-Probe -> dict oder None (nicht auswertbar). Zwischengespeichert."""
        if i in c_["memo"]: return c_["memo"][i]
        mpp, n, K, C, cw = c_["kand"][i]; r_ = None
        pf = glob.glob(os.path.join(fd, n + ".*")) or glob.glob(os.path.join(fd, n + "_*"))
        im = cv2.imread(pf[0]) if pf else None
        if im is not None:
            dz_ = band_verschiebung(c_["wv"], C, c_["o"], c_["nv"][:2], c_["zt"], a.band)       # gleicher Bildausschnitt wie auf der LoD2-Ebene (Zonen-Suchfenster unveraendert)
            b, ok, uu, zz = band_entzerren(c_["F"], K, im, c_["z_lo"] + dz_, c_["z_hi"] + dz_, c_["wv"])
            if ok.mean() >= 0.6:
                grau = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
                z_ = zone_aus_band(grau, ok, zz)
                if z_ is not None:
                    dg = {}; npf, lagen = pfosten_zaehlen(grau, ok, zz, uu, z_[0], z_[1], quer=cw, durchblick=None, diag=dg, rand=0.0)
                    # 26.11.2026: Senken ueber die GANZE Wandbreite (rand 0) - Eckpfosten dieses Fotos sind der Bezug fuer pfosten_regelmaessig. Fotozahl hier =
                    # alle Senken (Anzeige); nach pfosten_regelmaessig = innere Senken in der Eckzone der gewaehlten Unterteilung + 2 (keine feste Eckzone)
                    if npf is not None: npf = len(lagen)
                    r_ = dict(mpp=mpp, n=n, b=b, ok=ok, uu=uu, zz=zz, z0=z_[0], z1=z_[1], probe=z_[2], npf=npf, lagen=lagen, diag=dg)
        c_["memo"][i] = r_; return r_

    stich = []                                                                   # Durchgang 1: Stichprobe fuer die Schwelle
    for c_ in ctx:
        k_ = 0
        for i in range(len(c_["kand"])):
            if k_ >= 3 * a.max_fotos: break
            r_ = auswerten(c_, i)
            if r_ is None: continue
            k_ += 1
            if r_["npf"] is not None: stich.append((r_["diag"].get("verhaeltnis"), r_["diag"].get("sc_max")))
    D_, D_q, D_a = durchblick_schwelle(stich)
    import schwellen_beleg as SB
    erg["durchblick"] = dict(schwelle=D_, fotos=len(stich), quelle=D_q if D_a is None else f"ANNAHME: feste Zahl {DURCHBLICK} ({D_a})")
    if D_a: print(f"umgang: ANNAHME Durchblick-Schwelle {DURCHBLICK} ({D_a})")
    for c_ in ctx:                                                               # Durchgang 2: Fotoauswahl wie bisher, Durchblick-Probe mit D_
        F = c_["F"]; je = []
        for i, (mpp, n, K, C, cw) in enumerate(c_["kand"]):
            # 26.11.2026: die ersten max_fotos Fotos wie bisher (Zone + Pfosten); danach weitere NUR fuer die Pfosten, bis max_fotos Fotos die Pfosten SEHEN
            # (Durchblick) - die naechsten Fotos sind oft steile Untersichten (1122 f01: 4 von 6 blind), die sehenden Schraegfotos lagen dahinter.
            if len(je) >= a.max_fotos and (sum(f["pfosten"] is not None for f in je) >= a.max_fotos or len(je) >= 3 * a.max_fotos): break
            r_ = auswerten(c_, i)
            if r_ is None: continue
            vh_ = r_["diag"].get("verhaeltnis"); npf, lagen = r_["npf"], r_["lagen"]
            if npf is not None and vh_ is not None and vh_ < D_: npf, lagen = None, []            # Foto ohne Durchblick: keine Stimme
            nur_p = len(je) >= a.max_fotos or mpp > a.max_mpp
            if nur_p and npf is None: continue                                                 # Zusatzfoto ohne Durchblick: nichts beitragen
            je.append(dict(foto=n, mpp=round(mpp, 4), z0=round(r_["z0"], 2), z1=round(r_["z1"], 2), pfosten=npf, pfosten_u=[round(x, 2) for x in lagen], **r_["probe"],
                           durchblick=vh_, fenster=r_["diag"].get("fenster"), _sc=r_["diag"].get("_sc") if npf is not None else None, **({"nur_pfosten": True} if nur_p else {})))
            kontroll.append((F["id"], n, r_["b"], r_["ok"], r_["uu"], r_["zz"], r_["z0"], r_["z1"], lagen))
        erg["waende"].append(dict(id=F["id"], z_top=c_["zt"], wandlage=round(c_["wv"], 3), fotos=je))
    erg["schwellen_herleitung"] = [SB.herleitung_eintrag("DURCHBLICK", D_, D_q, DURCHBLICK, D_a, fotos=len(stich))]
    del ctx
    # Konsens: Zone = Median ueber alle Fotos mit Durchblick-Probe (Zone dunkler als Wand), Pfosten = Mehrheit je Wand, dann ueber die Waende
    gut_p = [f for w in erg["waende"] for f in w["fotos"] if f["hell_zone"] < f["hell_wand"] - 0.05 and f["kante_unten"] > 0.03]
    gut = [f for f in gut_p if not f.get("nur_pfosten")]                    # Zone nur aus den ersten max_fotos je Wand (wie vor dem 26.11.)
    if len(gut) >= 3:
        z0 = float(np.median([f["z0"] for f in gut])); z1_foto = float(np.median([f["z1"] for f in gut]))
        # Die Traufkante steht 'Ueberstand' vor der Wand; von unten gesehen faellt sie auf der Wandebene HOEHER ab -> Oberkante hoechstens die Wandoberkante (Traufe) des Modells.
        # 24.11.2026: der LoD2-Deckel gilt nur noch, wenn keine triangulierten Fotokanten eine Kante in z1_foto AUF der gesetzten Wand belegen (dann ist es der Raehm,
        # nicht die vorstehende Traufkante; Kantenstufe mit Traufzone). Ohne sweep.npz / ohne Beleg: Deckel wie bisher.
        deckel = max(float(F["z"][1]) for F in W); z1 = min(z1_foto, deckel); erg["z1_foto"] = round(z1_foto, 2)
        if z1_foto > deckel + 0.02:
            kp = a.kanten
            if not kp:
                import pfade; kp = os.path.join(pfade.DATEN, os.path.basename(od), "kanten", "sweep.npz")
            try: Zk = np.load(kp); Pk, Rk = Zk["P"].astype(float), Zk["ref"]
            except Exception: Pk, Rk = None, None
            bel, je_k = oberkante_belegt(Pk, Rk, W, versatz, z1_foto); erg["oberkante_kanten"] = dict(datei=kp, belegt=bel, waende=je_k)
            if bel: z1 = z1_foto; erg["oberkante_quelle"] = "Fotokanten der Kantenstufe auf der gesetzten Wand (ueber der LoD2-Wandoberkante, kein Deckel)"
            else: erg["oberkante_quelle"] = f"LoD2-Deckel {deckel:.2f} (Fotokanten belegen z1_foto {z1_foto:.2f} nicht)"
        je_wand = []
        wf_ = []
        for w in erg["waende"]:
            Fw = next(F for F in W if F["id"] == w["id"])
            wf_.append((Fw["u"][0], Fw["u"][1], [f["_sc"] for f in w["fotos"] if f in gut_p and abs(f["z0"] - z0) < 0.4 and f["pfosten"] is not None and f.get("_sc")]))
        A_, A_q, A_a, A_v = anteil_widerspruchsfrei(wf_)
        erg["anteil"] = dict(schwelle=A_, quelle=A_q if A_a is None else f"ANNAHME: feste Zahl {PFOSTEN_ANTEIL} ({A_a})", verlauf=A_v)
        erg["schwellen_herleitung"].append(SB.herleitung_eintrag("PFOSTEN_ANTEIL", A_, A_q, PFOSTEN_ANTEIL, A_a))
        for w in erg["waende"]:                                              # Senken aller Fotos mit der hergeleiteten Schwelle neu
            for f in w["fotos"]:
                if f.get("_sc") and f["pfosten"] is not None:
                    sc_, ua_, bm_ = f["_sc"]; f["pfosten_u"] = [round(x, 2) for x in senken_lagen(sc_, ua_, bm_, A_)]
        for w in erg["waende"]:
            fz = [f for f in w["fotos"] if f in gut_p and abs(f["z0"] - z0) < 0.4]
            Fw = next(F for F in W if F["id"] == w["id"])
            rg = pfosten_regelmaessig([f["pfosten_u"] for f in fz if f["pfosten"] is not None], Fw["u"][0], Fw["u"][1])   # 26.11.2026 statt pfosten_konsens (feste 0,25 m)
            if rg is None: continue
            for f in fz:
                if f["pfosten"] is not None: f["pfosten"] = len(ecken_trennen(f["pfosten_u"], Fw["u"][0], Fw["u"][1], rg["ecke_zone"])[2]) + 2
            w["ecke_zone"] = rg["ecke_zone"]; w["pfosten_u_konsens"] = rg["lagen_u"]; w["pfosten"] = rg["anzahl"]; w["pfosten_fotos"] = rg["fotos"]; w["pfosten_ecken_u"] = rg["ecken_u"]
            w["pfosten_bewertung"] = rg["bewertung"]; je_wand.append(w["pfosten"])
        p, np_ = mehrheit(je_wand)
        E = ecken_aus_waenden(W)
        if p is not None and p >= 2 and E and z1 - z0 >= 0.6:
            pk, ann_k = pfosten_kanten(W, {w["id"]: w["pfosten"] for w in erg["waende"] if w.get("pfosten") is not None and w["pfosten"] >= 2}, p)
            erg.update(gefunden=True, z0=round(z0, 2), z1=round(z1, 2), pfosten_je_seite=p, pfosten_waende=np_, pfosten_kanten=pk, ecken=[[round(x, 3) for x in e] for e in E], fotos_gut=len(gut),
                       annahmen=["Ruecksprungtiefe 0,9 m (kein Foto misst sie; bauteile.umgang Standard)", "Querschnitte Pfosten 0,24 m, Schwelle/Raehm 0,25 m",
                                 "Pfostenzahl je Kante aus den Fotos DIESER Wand (pfosten_kanten); pfosten_je_seite = Mehrheit nur Anzeige/Fallback"] + ann_k)
        else: erg["grund"] = f"Pfostenzahl ohne Mehrheit (je Wand {je_wand}) oder keine Ecken/Zone zu schmal"
    else: erg["grund"] = f"nur {len(gut)} Fotos mit Durchblick-Probe (Zone dunkler als Wand + Kante an der Schwelle), mindestens 3 noetig"
    for w in erg["waende"]:
        for f in w["fotos"]: f.pop("_sc", None)
    import form_wahl_lesen as FW; erg = FW.umgang_anwenden(erg, FW.wahl_laden(od=od, bauteil="umgang"))     # Formwahl (wahlen/form_wahl.json bzw. RCPARK_FORM_WAHL): Formwahl-Seite (offen/geschlossen, Pfostenzahl)
    json.dump(erg, open(aus, "w"), indent=1, ensure_ascii=False)
    if kontroll:                                         # Kontrollbild: je Foto das entzerrte Band, Zone (gelb), Konsens (gruen), Pfosten (rot)
        zeilen = []
        for fid, n, b, ok, uu, zz, z0_, z1_, lagen in kontroll[:12]:
            c = b.copy(); c[~ok] = 0; H_ = c.shape[0]
            zi = lambda z: int(np.clip(np.searchsorted(-zz, -z), 0, H_ - 1))
            for z_, col in ((z0_, (0, 255, 255)), (z1_, (0, 255, 255))): cv2.line(c, (0, zi(z_)), (c.shape[1], zi(z_)), col, 1)
            if erg["gefunden"]:
                for z_ in (erg["z0"], erg["z1"]): cv2.line(c, (0, zi(z_)), (c.shape[1], zi(z_)), (0, 255, 0), 1)
            for u_ in lagen: j_ = int((u_ - uu[0]) / ZELLE); cv2.line(c, (j_, zi(z1_)), (j_, zi(z0_)), (0, 0, 255), 2)
            c = cv2.resize(c, (600, int(600 * c.shape[0] / c.shape[1])))
            cv2.putText(c, f"{fid} {n[-24:]}", (5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1); zeilen.append(c)
        pad = max(z.shape[0] for z in zeilen)
        zeilen = [cv2.copyMakeBorder(z, 0, pad - z.shape[0], 0, 0, cv2.BORDER_CONSTANT) for z in zeilen]
        if len(zeilen) % 2: zeilen.append(np.zeros_like(zeilen[0]))
        cv2.imwrite(os.path.splitext(aus)[0] + ".jpg", np.vstack([np.hstack(zeilen[i:i + 2]) for i in range(0, len(zeilen), 2)]))
    print(f"umgang: gefunden={erg['gefunden']}" + (f" z {erg['z0']}..{erg['z1']}, {erg['pfosten_je_seite']} Pfosten je Seite ({erg['fotos_gut']} Fotos)" if erg["gefunden"] else f" - {erg.get('grund')}"))
    for w in erg["waende"]: print(" ", w["id"], "z_top", w["z_top"], [(f["foto"][-12:], f["z0"], f["z1"], f["pfosten"], f["hell_zone"], f["hell_wand"]) for f in w["fotos"]])
    return 0 if erg["gefunden"] else 3


if __name__ == "__main__":
    sys.exit(main())
