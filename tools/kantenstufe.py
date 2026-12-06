#!/usr/bin/env python3
"""kantenstufe.py - KANTENSTUFE der Gesamtkette (KERNMETHODE, Nutzer 15.11.2026): Fotokanten + SfM-Kameras -> 3D-Kanten um die Modellflaeche -> Bewertung.
Allgemein fuer jedes Objekt (keine Kaufhaus-Pfade). Die dichte Wolke wird NICHT benutzt.

  /media/oem/scan/venv-seg/bin/python -I tools/kantenstufe.py modelle/<obj>/objekt.json --ausrichtung <SFM-AUSRICHTUNG.json> --bilder <ORDNER> --aus <DIR>
        [--max_fotos 80] [--zusatz_anteil 0] [--refs 30] [--band 0.5] [--vorn 2.0] [--tol 0.15] [--nur_bewerten] [--suchraum messkoerper|modell] [--messkoerper STL] [--wolke W.npy] [--geraet cuda]
Schritte:
  1. Kameras aus der Ausrichtung (X_sfm = ..., je Kamera R, t im Modellrahmen = STL-Meter) -> DIR/kam.json (kam_lot2-Format: Rn, tn, C, f, cx, cy, W, H, modell, params).
     Auswahl: Kameras, die den Messkoerper sehen (Anteil projizierter Modellpunkte im Bild, Abstand < 80 m), gleichmaessig ueber 12 Blickrichtungen -> DIR/kam_wahl.json.
  2. tools/stabil_alle.py (GPU) -> DIR/stabil/<foto>.png
  3. tools/kanten_tiefe_sweep_flaeche.py --flaeche MESSKOERPER --flaeche_skala --band --vorn --huelle --ziel_auto (Blickziel je Referenz aus der Flaeche) -> DIR/sweep.npz
  4. Bewertung in 3D (gpu_knn): Modellkanten (Knick > 30 Grad + Rand, alle 5 cm) gegen Sweep-Kantenpunkte:
       Praezision = Anteil Modellkanten-Proben (im von Kanten belegten Bereich) mit Fotokante < tol  (rot = erfundene Kante)
       Recall     = Anteil Sweep-Punkte mit Modellkante < tol                                        (gelb = Fotokante ohne Modell = fehlendes Feature)
     Fehlende Kanten als Haufen (Raster 0,5 m, >= 30 Punkte) mit Seite/Hoehe -> Arbeitsliste fuer Generator-Features (kanten_features.py --sweep).
Ausgabe: DIR/kanten_bericht.json, modelle/<obj>/audit/kanten3d.png (Seitenansichten). Exit 0; rc 4 = zu wenig Kantenpunkte (Kameras/Stabilkarten pruefen).
22.11.2026 KREISFALL (0_DURCHBRUCH_AGENTEN_SCHLEIFE.md "Zirkulaere Messung"): bisher suchte der Sweep nur +-0,5 m um das STL des VORMODELLS und die Kameras wurden gegen
das Vormodell gewaehlt - Kanten > 0,5 m vor dem Vormodell (Vordach, Erker, Traufe) fand die Kette nie, Strahlen durch gebaute Oeffnungen suchten an der Rueckwand,
und ohne Vorlauf gab es keinen Suchraum. Jetzt (--suchraum messkoerper, Standard): Suchraum, Blickziel, Kameraauswahl und Box nur aus dem MODELLFREIEN Messkoerper
(tools/fassade_ortho.py --nur-messkoerper: LoD2 flach + Wandversatz aus Fotokanten, geschlossen), Band asymmetrisch --vorn 2,0 m vor bis --band 0,5 m hinter der Flaeche
(senkrecht, je Strahl umgerechnet), Strahlen am Messkoerper vorbei ueber die Huelle (--huelle); Tiefe = Triangulation ueber die Nachbarfotos (unveraendert);
dichte Wolke nur als Lage-Veto (--wolke, Punkte weiter als --veto_m von jeder Wolkenstelle fallen weg). Das gebaute Modell wird NUR noch bewertet (Schritt 4).
Waechter: tools/test_kantenstufe_kreis.py (zwei Vormodelle -> bitgleiche Kanten, Vordachkante 1,2 m vor der Wand gefunden). --suchraum modell = alter Weg (nur Vergleich).
Grenze: Teile weiter als --vorn vor der Messflaeche fehlen weiterhin (dafuer Foto-Tor teil_fotoform/foto_diff).
24.11.2026 TRAUFZONE (Befund Hoehen-Angleich 1122, modelle/FEATURE_FORMSITZ.md): ueber der LoD2-Wandoberkante fand der Sweep keine Kanten (Traufstrahlen treffen den
Messkoerper erst auf dem Dach dahinter -> Fenster verfehlt die Traufe). Jetzt zweiter Sweep um eine senkrechte Traufschuerze je Wandoberkante (traufzone():
Hoehe = Wolken-Dachfuss bzw. LoD2-Traufe + --traufzone_rand, kein Objektwert), Punkte nur in der Zone an sweep.npz angehaengt; --traufzone_rand 0 = alter Weg.
Waechter: tools/test_kantenstufe_traufzone.py (Traufkasten 1 m vor der Wand ueber der Oberkante: alt nicht gefunden, neu gefunden).
28.11.2026 ZUSATZANTEIL (Messung Schwabentor: 72 Handyfotos 28.11. -> 0 gewaehlt, weiter weg, Nahaufnahmen ohne Rang): --zusatz_anteil A (oder KANTEN_ZUSATZ_ANTEIL)
reserviert round(A x max_fotos) Plaetze fuer Kameras mit quelle 'zusatz:*' (waehlen_zusatz: je Sektor, Rang f/Abstand x Wurzel(Sicht)); 0 = alter Weg bitgleich.
kanten_bericht: kameras_je_quelle, gewaehlt_je_quelle. Waechter: tools/test_kantenstufe_zusatzanteil.py.
29.11.2026 BEDARFSWAHL JE WAND/ZONE (Kette 1129b: 1338 Kameras, 80 gewaehlt, 36 eigens fuer die Ostwand-Luecke aufgenommene Fotos -> 1, 72 vom 28.11. -> 0):
die globale Wahl (waehlen, Deckel --max_fotos) bleibt unveraendert; DAZU kommen je Wand und je Luecken-Zone (audit/seiten_luecken.json) die besten
--bedarf_je_zone (3) frei sehenden Kameras (tools/bedarf_kamerawahl.py, Wolke nur Verdeckungs-Veto) -> DIR/kam_bedarf.json (Sicht je Kamera/Zone, Grund der
globalen Wahl; Leser: foto_nutzung_bilanz LUECKEN-TOR). Sweep-Referenzen: die alten bitgleich (alte_refs) + Bedarfskameras (--ref_namen); ferne Bedarfskameras
(> 90 m) heben --dmax und setzen --nb_rel 1,3. --bedarf_je_zone 0 = alter Weg. Test: tools/test_bedarf_kamerawahl.py.
29.11.2026 RANG WAND (--rang wand / KANTEN_RANG): Sichtanteil zaehlte Rueckwaende mit; neu Wandabdeckung (Flaechenstichprobe mit Normalen, zugewandt cos > 0,15,
grober Tiefenpuffer gegen Verdeckung) x px/m, kombinierbar mit --zusatz_anteil. Waechter: tools/test_kantenstufe_rang_wand.py.
06.12.2026 SCHARFWAHL (Paket A2, bedarf_kamerawahl scharf=True): je Wand und Hoehendrittel die schaerfsten Kameras (<= 6 cm/px) je Blickhoehen-Klasse dazu (nur Nachbarn,
keine Sweep-Referenzen) - Ost-Traufe hatte 4 von 53 scharfen Kameras. Test: tools/test_bedarf_kamerawahl.py 7.
Offener Messkoerper: normalen_aussen (Strahlen je Dreieck, Seite mit mehr freier Sicht = aussen, Guard 90 % Flaeche sonst zweiseitig); Waechter test_kantenstufe_normalen.py.
Verwandt: tools/ausrichtung_zusatz.py (setzt quelle), tools/kameras_zusatz.py (K-Dateien der Zusatzfotos), tools/teile_sichtpruefung.py (eigene Fotowahl je Teil).
Vorlaeufer: kanten_tiefe_sweep_flaeche.py-Aufrufe von Hand (kam_lot2-Kameras, Kaufhaus).
"""
import sys, os, json, glob, argparse, subprocess, time, numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PY = "/media/oem/scan/venv-seg/bin/python"
sys.path.insert(0, os.path.join(ROOT, "tools"))


BILD_ENDUNGEN = (".jpg", ".jpeg", ".png")


def bild_finden(bd, name):
    """Bilddatei zur Kamera `name` (Kennung ohne Endung, wie in der Ausrichtung). 17.11.2026 (Durchsicht): der Ersatzweg `glob(name + "*")` nahm die erste Datei mit diesem ANFANG -
    fuer IMG_1 ohne eigene Datei (oder mit .JPEG, das nicht in der Liste stand) war das IMG_10.jpg: Kamera von Bild 1 mit dem Inhalt von Bild 10, die Kantenstufe rechnete still damit.
    Jetzt: (1) genau diese Datei, (2) Datei mit genau diesem Namen vor der Endung (Endung in beliebiger Schreibweise), (3) `name_<zusatz>` (Kaufhaus: 122 -> 122_<quelle>.jpg) NUR wenn eindeutig."""
    if os.path.isfile(os.path.join(bd, name)): return name
    try: alle = sorted(f for f in os.listdir(bd) if f.lower().endswith(BILD_ENDUNGEN))
    except OSError: return None
    g = [f for f in alle if os.path.splitext(f)[0] == name]
    if not g: g = [f for f in alle if f.startswith(name + "_")]; g = g if len(g) == 1 else []
    return g[0] if g else None


def kameras(A, bd, Q=None):
    """-> {bild: Kamera}. Q (dict, optional) bekommt je Bild die Quelle aus der Ausrichtung (`quelle`, z. B. 'zusatz:<ordner>' aus
    tools/ausrichtung_zusatz.py; ohne Eintrag 'sfm'). Die Quelle steht bewusst NICHT in K, damit kam.json/kam_wahl.json unveraendert bleiben."""
    K = {}
    for nm, k in A["kameras"].items():
        f = bild_finden(bd, nm)
        if not f or "R" not in k: continue
        if Q is not None: Q[f] = str(k.get("quelle") or "sfm")
        R = np.array(k["R"], float); t = np.array(k["t"], float); fp = float(k["f_px_original"]); k1 = float((k.get("k") or [0.0])[0])
        K[f] = dict(Rn=R.tolist(), tn=t.tolist(), C=(-R.T @ t).tolist(), f=fp, cx=float(k["cx"]), cy=float(k["cy"]), W=int(float(k.get("bild_b", 2 * float(k["cx"])))),
                    H=int(float(k.get("bild_h", 2 * float(k["cy"])))), modell="SIMPLE_RADIAL", params=[fp, float(k["cx"]), float(k["cy"]), k1])
    return K


ZUSATZ_PRAEFIX = "zusatz"          # Quelle registrierter Zusatzfotos (tools/ausrichtung_zusatz.py: quelle='zusatz:<ordner>')


def ist_zusatz(q):
    return str(q or "").startswith(ZUSATZ_PRAEFIX)


def sicht_abstand(k, V, mid):
    """-> (Sichtanteil der Messkoerper-Punkte im Bild, Abstand Kamera-Modellmitte m, Sektor 0..11 (30 Grad))."""
    R = np.array(k["Rn"]); t = np.array(k["tn"]); X = V @ R.T + t; z = X[:, 2]; ok = z > 0.5
    u = k["f"] * X[ok, 0] / z[ok] + k["cx"]; v = k["f"] * X[ok, 1] / z[ok] + k["cy"]
    sicht = float(((u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"])).sum()) / len(V); d = float(np.linalg.norm(np.array(k["C"]) - mid))
    az = int((np.degrees(np.arctan2(*(np.array(k["C"])[:2] - mid[:2])[::-1])) % 360) // 30)
    return sicht, d, az


def rundlauf(sek, n, out=None, schon=()):
    """Je Sektor der Reihe nach den naechstbesten (Liste sortiert nach Rang), bis n Plaetze voll; `schon` wird uebersprungen."""
    out = [] if out is None else out; i = {a: 0 for a in sek}; schon = set(schon)
    while len(out) < n:
        neu = False
        for a, s in sek.items():
            while i[a] < len(s) and s[i[a]][1] in schon: i[a] += 1
            if i[a] < len(s) and len(out) < n: out.append(s[i[a]][1]); schon.add(s[i[a]][1]); i[a] += 1; neu = True
        if not neu: break
    return out


def waehlen_zusatz(K, V, n, Q, anteil, sicht_min=0.05, d_max=80.0):
    """28.11.2026 (Messung Schwabentor: 57 zugelassene Handyfotos vom 28.11., 0 gewaehlt - weiter weg, Nahaufnahmen sehen nur einen Teil des Messkoerpers).
    round(anteil * n) Plaetze fuer Kameras mit Quelle 'zusatz*' reserviert, gleichmaessig ueber die 30-Grad-Sektoren (Rundlauf). Rang im Zusatzanteil =
    Aufloesung am Objekt (f / Abstand, px je m) x Wurzel(Sichtanteil): eine Nahaufnahme/Zoom (kleiner Sichtanteil, hohe px/m) wird nicht bestraft;
    Mindest-Sichtanteil sicht_min statt 0,2. Restplaetze (und fehlende Zusatzplaetze) wie bisher (Sichtanteil/Wurzel(Abstand)) ueber ALLE Kameras.
    -> (wahl, sektoren_alle, info{sektoren_zusatz, zusatz_plaetze, zusatz_kandidaten})."""
    mid = V.mean(0); sek, sekz = {}, {}
    for f, k in K.items():
        sicht, d, az = sicht_abstand(k, V, mid)
        if ist_zusatz(Q.get(f)) and sicht >= sicht_min and d <= d_max:
            sekz.setdefault(az, []).append((-(k["f"] / max(d, 1.0)) * sicht ** 0.5, f))
        if sicht < 0.2 or d > 80: continue
        sek.setdefault(az, []).append((-sicht / max(d, 3) ** 0.5, f))
    return quote_wahl(sek, sekz, n, anteil)


def quote_wahl(sek, sekz, n, anteil):
    """Gemeinsamer Teil: sek/sekz = {sektor: [(-rang, bild)]} (alle / nur Zusatz) -> (wahl, sektoren_alle, info)."""
    for s in list(sek.values()) + list(sekz.values()): s.sort()
    sek = dict(sorted(sek.items())); sekz = dict(sorted(sekz.items(), key=lambda x: x[1][0][0]))   # Zusatz: Sektor mit dem besten Foto zuerst (Quote < 12 Sektoren)
    nz = int(round(max(0.0, min(1.0, anteil)) * n))
    wz = rundlauf(sekz, nz)
    out = rundlauf(sek, n, out=list(wz), schon=wz)
    zs = {}
    for f in wz:
        a = [a for a, s in sekz.items() if any(x[1] == f for x in s)][0]; zs[str(a * 30)] = zs.get(str(a * 30), 0) + 1
    return out, {str(a * 30): len(s) for a, s in sek.items()}, dict(zusatz_plaetze=nz, zusatz_reserviert_gewaehlt=len(wz),
                                                                   zusatz_kandidaten=sum(len(s) for s in sekz.values()), sektoren_zusatz_gewaehlt=zs)


def wand_kennwerte(k, V, N, cos_min=0.15, raster=(48, 36), ztol=0.03, zabs=0.3, zweiseitig=False, maske=False):
    """29.11.2026 (Variante F, Befund: Sichtanteil zaehlt alle Punkte im Bildausschnitt, auch Rueckwaende -> Uebersichtsfotos ~1, Nahaufnahmen hinten).
    V/N = flaechengleiche Stichprobe des Messkoerpers mit Normalen. Gezaehlt wird ein Punkt nur, wenn (a) im Bild, (b) der Kamera zugewandt
    (cos(Normale, Richtung zur Kamera) > cos_min, Gewicht cos), (c) nicht verdeckt: grober Tiefenpuffer aus den zugewandten Punkten selbst
    (raster Zellen ueber das Bild, Punkt sichtbar wenn Tiefe <= Zellminimum x (1 + ztol) + zabs; rein numpy).
    -> (Wandabdeckung = Summe cos / Anzahl Stichprobe, Pixel je Meter = f / Median-Tiefe der sichtbaren Punkte, Anzahl sichtbar)."""
    R = np.array(k["Rn"]); t = np.array(k["tn"]); C = np.array(k["C"]); X = V @ R.T + t; z = X[:, 2]; vorn = z > 0.5
    zs = np.where(vorn, z, 1.0); u = k["f"] * X[:, 0] / zs + k["cx"]; v = k["f"] * X[:, 1] / zs + k["cy"]
    w = C - V; cos = (N * w).sum(1) / np.maximum(np.linalg.norm(w, axis=1), 1e-9)
    if np.ndim(zweiseitig): cos = np.where(zweiseitig, np.abs(cos), cos)        # je Punkt: Aussenrichtung nicht eindeutig (normalen_aussen) -> |cos|
    elif zweiseitig: cos = np.abs(cos)                                        # Normalenrichtung unbekannt (Koerper nicht geschlossen): Verdeckung macht dann nur der Tiefenpuffer
    m = vorn & (u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"]) & (cos > cos_min)
    if not m.any(): return (0.0, 0.0, 0, np.zeros(len(V), bool)) if maske else (0.0, 0.0, 0)
    gx, gy = raster; zel = (np.clip((v[m] / k["H"] * gy).astype(int), 0, gy - 1) * gx + np.clip((u[m] / k["W"] * gx).astype(int), 0, gx - 1))
    zmin = np.full(gx * gy, np.inf); np.minimum.at(zmin, zel, z[m]); sicht = z[m] <= zmin[zel] * (1 + ztol) + zabs
    if not sicht.any(): return (0.0, 0.0, 0, np.zeros(len(V), bool)) if maske else (0.0, 0.0, 0)
    erg = (float(cos[m][sicht].sum()) / len(V), float(k["f"] / max(np.median(z[m][sicht]), 1.0)), int(sicht.sum()))
    if maske: M = np.zeros(len(V), bool); M[np.flatnonzero(m)[sicht]] = True; return erg + (M,)      # maske: welche Stichprobenpunkte gezaehlt wurden (Test)
    return erg


def messkoerper_stichprobe(S, anzahl=4000, seed=0):
    """Flaechengleiche Stichprobe + Normalen (nach aussen; nicht geschlossener Koerper -> zweiseitig, |cos|)."""
    import trimesh
    P, fi = trimesh.sample.sample_surface(S, anzahl, seed=seed); N = np.asarray(S.face_normals[fi], float)
    geschlossen = bool(S.is_watertight)
    if geschlossen and S.volume < 0: N = -N
    return np.asarray(P, float), N, geschlossen


def fibonacci_richtungen(n):
    i = np.arange(n) + 0.5; phi = np.arccos(1 - 2 * i / n); th = np.pi * (1 + 5 ** 0.5) * i
    return np.c_[np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)]


def normalen_aussen(S, strahlen=64, min_diff=0.15, boden_m=0.5, min_anteil=0.9):
    """29.11.2026: Aussenrichtung je Dreieck eines OFFENEN Messkoerpers (LoD2 flach: Teilstuecke, Boden fehlt, Windung uneinheitlich).
    Je Seite s = +-Normale: Strahlen aus der Dreiecksmitte in die Halbkugel um s*n (Fibonacci-Richtungen); ein Strahl ENTKOMMT, wenn er kein Dreieck trifft
    und nicht nach unten geht (Boden schliesst den Koerper; abwaerts = blockiert). Aussen = Seite mit mehr entkommenen Strahlen; eindeutig, wenn die
    Differenz der Anteile >= min_diff. Waagrechte Flaechen in Bodennaehe (< boden_m ueber min z) = Boden, aussen nach unten (Regel).
    Guard: eindeutiger Flaechenanteil < min_anteil -> alles zweiseitig (Meldung). -> (N_aussen je Dreieck, eindeutig je Dreieck, info)."""
    Vt = np.asarray(S.vertices, float); Fc = np.asarray(S.faces); N = np.asarray(S.face_normals, float).copy(); A = np.asarray(S.area_faces, float)
    M = Vt[Fc].mean(1); z0 = float(Vt[:, 2].min()); D = fibonacci_richtungen(strahlen); eps = 1e-3 * max(float(np.ptp(Vt, axis=0).max()), 1.0)
    ein = np.zeros(len(Fc), bool); boden = (np.abs(N[:, 2]) > 0.9) & (M[:, 2] < z0 + boden_m)
    N[boden] = [0.0, 0.0, -1.0]; ein[boden] = True
    for f in np.flatnonzero(~boden):
        anteil = []
        for s in (1.0, -1.0):
            d = D[(D @ (s * N[f])) > 0.05]; ab = d[:, 2] < -0.05; o = np.repeat((M[f] + s * eps * N[f])[None], len(d), 0)
            try: tr = S.ray.intersects_any(o, d)
            except Exception: tr = np.zeros(len(d), bool)
            anteil.append(float((~tr & ~ab).mean()) if len(d) else 0.0)
        if anteil[1] > anteil[0]: N[f] = -N[f]
        ein[f] = abs(anteil[0] - anteil[1]) >= min_diff
    fl = float(A[ein].sum() / max(A.sum(), 1e-12)); ok = fl >= min_anteil
    info = dict(normalen_eindeutig_flaeche=round(fl, 3), normalen_dreiecke=int(len(Fc)), normalen_einseitig=bool(ok),
                normalen_text=f"Aussenrichtung eindeutig fuer {fl:.0%} der Flaeche" + ("" if ok else f" < {min_anteil:.0%} -> zweiseitig (|cos|)"))
    return N, (ein if ok else np.zeros(len(Fc), bool)), info


def stichprobe_ausgerichtet(S, anzahl=4000, seed=0):
    """Wie messkoerper_stichprobe; Normalen eines geschlossenen Koerpers ueber das Volumen, eines offenen ueber normalen_aussen.
    -> (P, N, zweiseitig je Punkt (bool-Array), info)."""
    import trimesh
    P, fi = trimesh.sample.sample_surface(S, anzahl, seed=seed)
    if S.is_watertight and S.is_winding_consistent:
        N = np.asarray(S.face_normals[fi], float) * (-1.0 if S.volume < 0 else 1.0)
        return np.asarray(P, float), N, np.zeros(len(fi), bool), dict(normalen_eindeutig_flaeche=1.0, normalen_einseitig=True, normalen_text="geschlossener Koerper")
    Nf, ein, info = normalen_aussen(S)
    return np.asarray(P, float), Nf[fi], ~ein[fi], info


def waehlen_wand(K, V, N, n, Q=None, anteil=0.0, zweiseitig=False, abdeckung_min=0.01, d_max=80.0, cos_min=0.15):
    """Variante F (--rang wand): Rang = Wandabdeckung x Pixel je Meter (wand_kennwerte), Sektor-Rundlauf wie bisher; mit anteil > 0 dieselbe Quote fuer
    Zusatzfotos wie waehlen_zusatz (gleicher Rang, Nahaufnahmen hier ohnehin nicht bestraft). zweiseitig: Normalen unbekannter Richtung -> |cos|."""
    Q = Q or {}; mid = V.mean(0); sek, sekz = {}, {}; kenn = {}
    for f, k in K.items():
        a_ = wand_kennwerte(k, V, N, cos_min, zweiseitig=zweiseitig)
        d = float(np.linalg.norm(np.array(k["C"]) - mid)); az = int((np.degrees(np.arctan2(*(np.array(k["C"])[:2] - mid[:2])[::-1])) % 360) // 30)
        kenn[f] = dict(abdeckung=round(a_[0], 4), px_m=round(a_[1], 1), sichtbar=a_[2])
        if a_[0] < abdeckung_min or d > d_max: continue
        e = (-a_[0] * a_[1], f); sek.setdefault(az, []).append(e)
        if ist_zusatz(Q.get(f)): sekz.setdefault(az, []).append(e)
    out, sk, info = quote_wahl(sek, sekz, n, anteil)
    return out, sk, dict(info, rang="wand", zweiseitig=zweiseitig), kenn


def je_quelle(namen, Q):
    z = {}
    for f in namen: q = Q.get(f, "sfm"); z[q] = z.get(q, 0) + 1
    return dict(sorted(z.items()))


def waehlen(K, V, n, info=None):
    """Kameras, die das Modell sehen; je 30-Grad-Sektor (Blick um die Modellmitte) die besten zuerst (Rundlauf).
    info (dict, optional): je Kamera der Ausschlussgrund der GLOBALEN Wahl ('sicht < 0.2', 'abstand > 80 m', 'Sektor-Rang r von m (Deckel n)') -
    29.11.2026 fuer tools/foto_nutzung_bilanz.py (Grund je nicht gewaehltem Zusatzfoto).
    Standard (bitgleich bis 28.11.2026). Zusatzfoto-Anteil: waehlen_zusatz(); Rang nach Wandabdeckung: waehlen_wand() (beide ohne info-Gruende)."""
    mid = V.mean(0); sek = {}
    for f, k in K.items():
        R = np.array(k["Rn"]); t = np.array(k["tn"]); X = V @ R.T + t; z = X[:, 2]; ok = z > 0.5
        u = k["f"] * X[ok, 0] / z[ok] + k["cx"]; v = k["f"] * X[ok, 1] / z[ok] + k["cy"]
        sicht = float(((u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"])).sum()) / len(V); d = float(np.linalg.norm(np.array(k["C"]) - mid))
        if info is not None and (sicht < 0.2 or d > 80): info[f] = f"global: Sicht ganzer Messkoerper {sicht:.2f} < 0.2" if sicht < 0.2 else f"global: Abstand {d:.0f} m > 80 m"
        if sicht < 0.2 or d > 80: continue
        az = int((np.degrees(np.arctan2(*(np.array(k["C"])[:2] - mid[:2])[::-1])) % 360) // 30); sek.setdefault(az, []).append((-sicht / max(d, 3) ** 0.5, f))
    for s in sek.values(): s.sort()
    out = []; i = 0
    while len(out) < n and any(i < len(s) for s in sek.values()):
        for s in sek.values():
            if i < len(s) and len(out) < n: out.append(s[i][1])
        i += 1
    if info is not None:
        gs = set(out)
        for a_, s in sek.items():
            for r, (_, f) in enumerate(s):
                if f not in gs: info[f] = f"global: Sektor {a_ * 30} Grad Rang {r + 1} von {len(s)} (Deckel {n} gesamt, je Sektor ~{-(-n // max(len(sek), 1))})"
    return out, {str(a * 30): len(s) for a, s in sorted(sek.items())}


def alte_refs(wahl, SD, n):
    """Referenzen, die kanten_tiefe_sweep_flaeche fuer den Kamerasatz `wahl` ZUFAELLIG gezogen haette (sortiert, nur mit Stabilkarte, rng(0)) -
    29.11.2026: mit Bedarfskameras im Satz bleiben die alten Referenzen dadurch bitgleich, die Bedarfskameras kommen als Referenzen dazu."""
    fs = [f for f in sorted(wahl) if os.path.exists(os.path.join(SD, os.path.splitext(f)[0] + ".png"))]
    if not fs: return []
    idx = np.random.default_rng(0).choice(np.arange(len(fs)), min(n, len(fs)), replace=False)
    return [fs[i] for i in idx]


def messkoerper_laden(a, obj, objp, skala):
    """Suchraum der Kantenstufe (22.11.2026 Kreisfall): (Netz in Meter/Modellrahmen oder None, STL-Pfad, Quelle). Nie das gebaute Modell (ausser --suchraum modell)."""
    import trimesh
    if a.suchraum == "modell":
        p = os.path.join(ROOT, obj["stl"]); m = trimesh.load(p); m.apply_scale(skala); return m, p, "modell (ALTER WEG, zirkulaer: Suchraum = Vormodell)"
    mk = os.path.abspath(a.messkoerper) if a.messkoerper else os.path.join(os.path.abspath(a.aus), "messkoerper.stl")
    if not a.messkoerper:
        r = subprocess.run([PY, "-W", "ignore", "-I", os.path.join(ROOT, "tools/fassade_ortho.py"), objp, "--nur-messkoerper", mk], capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(mk):
            return None, mk, "kein Messkoerper: " + ((r.stdout + r.stderr).strip().splitlines() or ["?"])[-1][:200]
    m = trimesh.load(mk); m.apply_scale(skala)
    return (m, mk, "messkoerper (modellfrei: LoD2 flach + Wandversatz aus Fotokanten)") if len(m.faces) else (None, mk, "Messkoerper leer")


def traufkanten(S, winkel_lot=0.1, min_l=0.3, neigung=0.1):
    """Waagrechte WANDOBERKANTEN des Messkoerpers (Traufe/Dachfuss im LoD2): je senkrechter Flaeche die waagrechte Oberkante, wenn darueber keine senkrechte
    Flaeche derselben Ebene weitergeht (gestapelte Wandstuecke). Aussenrichtung per Strahlzaehlung (gerade Trefferzahl = aussen), sonst weg von der Mitte.
    Oberkante = die zwei hoechsten Ecken eines Dreiecks, Steigung <= neigung (LoD2-Wandoberkanten sind nicht genau waagrecht, 1122: 36,47/36,70 auf 5 m).
    Liefert Liste dict(a, b (Endpunkte), z (hoeher), z_lo (tiefer), n (aussen, waagrecht), L)."""
    V = np.asarray(S.vertices, float); Fc = np.asarray(S.faces); N = np.asarray(S.face_normals, float); A = np.asarray(S.area_faces, float)
    vert = np.flatnonzero((np.abs(N[:, 2]) < winkel_lot) & (A > 0.02)); mitte = V.mean(0); out = []
    def bedeckt(p, nh, f0):                                                        # liegt p in einer anderen senkrechten Flaeche derselben Ebene?
        for f in vert:
            if f == f0 or abs(float(N[f, :2] @ nh)) < 0.98: continue
            T = V[Fc[f]]
            if abs(float((p - T[0]) @ N[f])) > 0.05: continue
            v0, v1, v2 = T[1] - T[0], T[2] - T[0], p - T[0]; d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1; den = d00 * d11 - d01 * d01
            if abs(den) < 1e-12: continue
            b1 = (d11 * d20 - d01 * d21) / den; b2 = (d00 * d21 - d01 * d20) / den
            if b1 >= -1e-3 and b2 >= -1e-3 and b1 + b2 <= 1 + 1e-3: return True
        return False
    for f in vert:
        P = V[Fc[f]]; o_ = np.argsort(-P[:, 2]); a_, b_ = P[o_[0]].copy(), P[o_[1]].copy(); L = float(np.linalg.norm((b_ - a_)[:2]))
        if L < min_l or abs(a_[2] - b_[2]) > neigung * L or float(P[o_[2], 2]) > min(a_[2], b_[2]) - 0.3: continue   # waagrecht (LoD2-Rauschen bis neigung) + Wand darunter
        zmax = float(max(a_[2], b_[2])); zmin_ = float(min(a_[2], b_[2]))
        nh = N[f, :2] / max(np.linalg.norm(N[f, :2]), 1e-9); m = 0.5 * (a_ + b_)
        if bedeckt(m + np.array([0, 0, 0.2]), nh, f): continue                     # Wand geht darueber weiter: keine Oberkante
        zahl = []
        for s in (1.0, -1.0):
            o_ = m + np.array([0, 0, -0.3]) + np.r_[0.02 * s * nh, 0.0]
            try: loc, _, _ = S.ray.intersects_location(o_[None], np.r_[s * nh, 0.0][None], multiple_hits=True)
            except Exception: loc = np.zeros((0, 3))
            zahl.append(len(np.unique(np.round(np.linalg.norm(loc - o_, axis=1), 3))) if len(loc) else 0)
        if zahl[0] % 2 == 0 and zahl[1] % 2 == 1: s_ = 1.0
        elif zahl[1] % 2 == 0 and zahl[0] % 2 == 1: s_ = -1.0
        else: s_ = 1.0 if float((m[:2] - mitte[:2]) @ nh) >= 0 else -1.0
        out.append(dict(a=a_, b=b_, z=zmax, z_lo=zmin_, n=s_ * nh, L=L))
    return out


def traufzone(S, vorn, band, rand, wolke=None, z_max=None):
    """SUCHRAUM UEBER DER WANDOBERKANTE (24.11.2026, Befund Hoehen-Angleich 1122: ueber 36,5 m keine triangulierten Fotokanten, Traufkasten/Galerie/Dachfuss ohne
    zweite Quelle). Ursache: Strahlen zur Traufe (vor der Wand, ueber der Oberkante) treffen den Messkoerper erst auf dem DACH weit dahinter oder auf der
    Gegenseite - das Fenster -vorn..+band um diesen Treffer (je Strahl hoechstens 2 x vorn) erreicht die Traufe nicht (1122: 0-4 % der Traufstrahlen im Fenster).
    Genauer (1122, Kameras vor der Seite): 95 % der Traufstrahlen verfehlen den Messkoerper; ueber die Huelle beginnt das Fenster an der Huellbox-Wand, entlang
    des Strahls 2,7-25 m vor der Traufe (steile Nahaufnahmen aus der Gasse/dem Tor).
    Fix: je Wandoberkante (traufkanten) eine senkrechte SCHUERZE in der Wandebene von der Oberkante z_e bis z_oben + vorn (flachere Strahlen treffen sie hoeher)
    und eine waagrechte DECKE in z_oben von der Wand bis vorn davor (steile Strahlen von unten), seitlich um min(vorn, L/2) verlaengert (Eckueberstand). Hoehe aus Daten: z_oben = z_e + rand + max(0, Wolken-Dachfuss - z_e), Wolken-Dachfuss = 95. Perzentil
    der Wolkenpunkte VOR der Wand (0,05..vorn) ueber z_e (>= 30 Punkte, nur die zusammenhaengende Belegung ab z_e), gedeckelt auf die oertliche Dachhoehe des Messkoerpers ueber der Kante und auf die Unterkante ANDERER
    Messkoerper-WAENDE in diesem Quader (Guard: Anbau vor dem Hauptturm); ohne Wolke LoD2-Traufe + rand.
    Liefert (Schuerze trimesh oder None, Zonen-Liste fuer den Punktfilter, Text)."""
    import trimesh
    K = traufkanten(S)
    if not K: return None, [], "keine waagrechte Wandoberkante im Messkoerper"
    zmx = float(S.bounds[1][2]) if z_max is None else float(z_max); W = None
    if wolke is not None and len(wolke): W = np.asarray(wolke, float)
    import trimesh as _tm
    lot = np.flatnonzero(np.abs(np.asarray(S.face_normals)[:, 2]) < 0.1)            # nur WAENDE als fremde Flaechen (das eigene LoD2-Dach steht oft 0,2-0,3 m ueber)
    MP = np.asarray(_tm.Trimesh(S.vertices, np.asarray(S.faces)[lot], process=False).sample(40000, seed=0), float) if len(lot) else np.zeros((0, 3))
    schr = np.setdiff1d(np.arange(len(S.faces)), lot)                               # Dach/Boden: oertliche Dachhoehe ueber der Kante (Rundturm 13,7 statt Hauptdach 45,9)
    RP = np.asarray(_tm.Trimesh(S.vertices, np.asarray(S.faces)[schr], process=False).sample(40000, seed=0), float) if len(schr) else np.zeros((0, 3))
    V, F, Z = [], [], []
    for k in K:
        a_, b_, n, z_e, z_lo, L = k["a"], k["b"], k["n"], k["z"], k["z_lo"], k["L"]; t = (b_ - a_)[:2] / L; hd = max(zmx - z_e, 0.0); dw = None
        q = RP[:, :2] - a_[:2]; tt = q @ t; ww = q @ n; s = (tt >= 0) & (tt <= L) & (ww <= 0.5)
        if s.any(): hd = min(hd, max(float(RP[s, 2].max()) - z_e, 0.0))
        q = MP[:, :2] - a_[:2]; tt = q @ t; ww = q @ n                           # Guard: steht vor der Wand ueber z_e ANDERER Messkoerper (Nachbarwand, Hauptturm
        s = (tt >= 0) & (tt <= L) & (ww >= 0.15) & (ww <= vorn) & (MP[:, 2] > z_e + 0.05)   # hinter einem Anbau), gehoert die Wolke dort nicht zur Traufe -> Deckel
        if s.any(): hd = min(hd, max(float(MP[s, 2].min()) - z_e, 0.0))
        if W is not None:
            q = W[:, :2] - a_[:2]; tt = q @ t; ww = q @ n; zz = W[:, 2]
            s = (tt >= 0) & (tt <= L) & (ww >= 0.05) & (ww <= vorn) & (zz > z_e) & (zz <= z_e + hd)
            if s.sum() >= 30:                                                    # zusammenhaengende Belegung ab z_e (0,1-m-Scheiben; eine Luecke >= vorn beendet sie -
                zs = np.sort(zz[s]); h_, _ = np.histogram(zs, bins=np.arange(z_e, z_e + hd + 0.1, 0.1))   # unter einer Untersicht ist Luft, eine fremde Traufe/Baum weit darueber zaehlt nicht)
                ng = max(1, int(round(vorn / 0.1))); leer = np.flatnonzero(np.convolve((h_ < 3).astype(int), np.ones(ng, int), "valid") == ng) if len(h_) >= ng else np.zeros(0, int)
                ende = z_e + 0.1 * (int(leer[0]) if len(leer) else len(h_))
                zs = zs[zs <= ende]
                if len(zs) >= 30: dw = float(np.percentile(zs, 95)) - z_e
        zo = z_e + rand + max(0.0, min(dw or 0.0, hd)); ext = min(vorn, 0.5 * L)
        p0 = np.r_[a_[:2] - ext * t, z_lo]; p1 = np.r_[b_[:2] + ext * t, z_lo]; h_ = zo + vorn
        i = len(V); V += [p0, p1, np.r_[p1[:2], h_], np.r_[p0[:2], h_]]; F += [[i, i + 1, i + 2], [i, i + 2, i + 3]]
        i = len(V); V += [np.r_[p0[:2], zo], np.r_[p1[:2], zo], np.r_[p1[:2] + vorn * n, zo], np.r_[p0[:2] + vorn * n, zo]]; F += [[i, i + 1, i + 2], [i, i + 2, i + 3]]   # DECKE
        Z.append(dict(a=a_[:2].tolist(), t=t.tolist(), n=n.tolist(), L=L, ext=ext, z_e=round(z_lo, 3), z_oben=round(zo, 3), wolke_dachfuss=None if dw is None else round(z_e + dw, 3)))
    m = trimesh.Trimesh(np.array(V), np.array(F), process=False)
    nw = sum(z["wolke_dachfuss"] is not None for z in Z)
    return m, Z, f"{len(Z)} Wandoberkanten z {min(z['z_e'] for z in Z):.2f}..{max(z['z_e'] for z in Z):.2f}, Zone bis z {max(z['z_oben'] for z in Z):.2f} (Rand {rand} m, Wolken-Dachfuss an {nw})"


def suchfenster_trifft(netz, C, Q, vorn, band, huelle=True):
    """Liegt der Punkt Q (N x 3) im Suchfenster des Kanten-Sweeps (kanten_tiefe_sweep_flaeche.py --flaeche netz --vorn --band [--huelle]) fuer Strahlen von C aus?
    Gleiche Rechnung wie der Sweep: erster Treffer t0, Fenster t0 - vorn*sk .. t0 + band*sk mit sk = 1/max(|cos|, 0,5); ohne Treffer (huelle) Eintritt in die um vorn
    vergroesserte Huellbox, Fenster tin .. tin + vorn + band. Fuer Diagnose und den Waechter (1122: 0-4 % der Traufpunkte im alten Fenster)."""
    C = np.asarray(C, float); d = np.asarray(Q, float) - C; L = np.linalg.norm(d, axis=1); d = d / L[:, None]
    loc, ir, it = netz.ray.intersects_location(np.repeat(C[None], len(d), 0), d, multiple_hits=False)
    tz = np.full(len(d), np.nan); tz[ir] = np.linalg.norm(loc - C, axis=1); sk = np.ones(len(d)); sk[ir] = 1.0 / np.maximum(np.abs(np.einsum("ij,ij->i", d[ir], np.asarray(netz.face_normals)[it])), 0.5)
    h = ~np.isnan(tz); ok = h & (L >= tz - vorn * sk) & (L <= tz + band * sk)
    if huelle and (~h).any():
        lo3, hi3 = netz.bounds[0] - vorn, netz.bounds[1] + vorn; dd = np.where(np.abs(d) < 1e-9, 1e-9, d); t1 = (lo3 - C) / dd; t2 = (hi3 - C) / dd
        tin = np.minimum(t1, t2).max(1); tout = np.maximum(t1, t2).min(1); ok |= (~h) & (tout > tin) & (tin > 0.5) & (L >= tin) & (L <= tin + vorn + band)
    return ok


def in_traufzone(P, Z, vorn, band):
    """Punkte P (N x 3) im Quader einer Traufzone: entlang -ext..L+ext, vor der Wand -band..vorn, z_e - 0,05 .. z_oben."""
    ok = np.zeros(len(P), bool)
    for z in Z:
        q = P[:, :2] - np.asarray(z["a"]); tt = q @ np.asarray(z["t"]); ww = q @ np.asarray(z["n"])
        ok |= (tt >= -z["ext"]) & (tt <= z["L"] + z["ext"]) & (ww >= -band - 0.05) & (ww <= vorn + 0.05) & (P[:, 2] >= z["z_e"] - 0.05) & (P[:, 2] <= z["z_oben"])
    return ok


def traufzone_lauf(a, S, sq, skala, vorn, KW, SD, SW):
    """Zweiter Sweep um die Traufschuerze (gleiche Kameras/Stabilkarten, Blickziel aus dem Messkoerper), Punkte nur in der Traufzone -> an sweep.npz
    angehaengt (Rohlauf DIR/sweep_traufe.npz). ALLE gewaehlten Fotos als Referenz (nur Pixel auf der Schuerze, 1122 CPU 8 s fuer 80): mit 30 sah an 1122 +n nur
    1-2 Referenzen die Stirn-Unterkante (Formfamilie verlangt 3). Jeder Ausfall laesst sweep.npz unveraendert (Fallback = alter Suchraum)."""
    import trimesh
    W = None
    if a.wolke and os.path.exists(a.wolke):
        try:
            lo, hi = S.bounds; W = np.load(a.wolke, mmap_mode="r"); st = max(1, len(W) // 2_000_000); W = np.asarray(W[::st, :3], np.float32)
            W = W[np.all((W >= lo - vorn - 1.0) & (W <= hi + vorn + 1.0), 1)]
        except Exception: W = None
    m, Z, txt = traufzone(S, vorn, a.band, a.traufzone_rand, W)
    info = dict(text=txt, rand_m=a.traufzone_rand, zonen=Z[:60], zonen_anzahl=len(Z))
    if m is None: return info
    v2 = min(max([vorn] + [z["z_oben"] - z["z_e"] for z in Z]), 2.0 * vorn); info["vorn_m"] = round(v2, 2)   # Fenster vor Schuerze/Decke deckt die Zonenhoehe (Decke: steile
    # Strahlen), hoechstens 2 x vorn (= Strahlkappung des Sweeps; 1122: eine Rundturm-Zone 8,5 m hoch haette das Fenster fuer alle auf 8,5 m gezogen)
    sp = os.path.join(a.aus, "traufschuerze.stl"); m.export(sp); ST = os.path.join(a.aus, "sweep_traufe.npz"); lo, hi = m.bounds
    box = ",".join(f"{x:.2f}" for x in np.r_[lo - 1.0, hi + 1.0])
    r = subprocess.run([PY, "-I", os.path.join(ROOT, "tools/kanten_tiefe_sweep_flaeche.py"), KW, SD, ST, "--flaeche", sp, "--flaeche_skala", "1.0", "--box3", box,
                        "--band", str(a.band), "--ziel_auto", "--ziel_flaeche", sq, "--ziel_skala", str(skala), "--nbdist", "80", "--refs", str(max(a.refs, a.max_fotos, len(json.load(open(KW))))), "--nb", "12",      # 29.11.: + Bedarfskameras (alle Kameras des Satzes bleiben Referenz)
                        "--maxpx", "40000", "--geraet", a.geraet, "--vorn", f"{v2:.2f}"], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(ST):
        info["text"] += f"; Sweep ausgefallen (rc {r.returncode}: {((r.stdout + r.stderr).strip().splitlines() or ['?'])[-1][:160]}) - sweep.npz ohne Traufzone"; return info
    try:
        Z1 = dict(np.load(SW)); Z2 = dict(np.load(ST)); ok = in_traufzone(Z2["P"].astype(float), Z, vorn, a.band)
        f1 = [str(x) for x in Z1["fotos"]]; f2 = [str(x) for x in Z2["fotos"]]; ref2 = np.array([f1.index(f2[i]) if f2[i] in f1 else -1 for i in Z2["ref"]], int) if len(Z2["ref"]) else np.zeros(0, int)
        ok &= ref2 >= 0
        Z1.update(P=np.vstack([Z1["P"], Z2["P"][ok].astype(Z1["P"].dtype)]), s=np.concatenate([Z1["s"], Z2["s"][ok].astype(Z1["s"].dtype)]), ref=np.concatenate([Z1["ref"], ref2[ok].astype(Z1["ref"].dtype)]))
        np.savez(SW, **Z1); info.update(punkte=int(ok.sum()), roh=int(len(ok)))
        info["text"] += f"; {int(ok.sum())} Kantenpunkte in der Traufzone angehaengt (von {len(ok)})"
    except Exception as e_: info["text"] += f"; Zusammenfuehren ausgefallen ({type(e_).__name__}: {str(e_)[:120]}) - sweep.npz ohne Traufzone"
    return info


def abstand(A, B, geraet):
    """Abstand jedes Punkts aus A zum naechsten aus B (GPU gpu_knn; cpu = cKDTree fuer den Waechter-Test)."""
    if geraet == "cpu":
        from scipy.spatial import cKDTree
        return cKDTree(np.asarray(B, float)).query(np.asarray(A, float))[0]
    from gpu_knn import min_abstand
    return np.asarray(min_abstand(A, B))


def wolke_veto(P, wolke, veto_m, lo, hi, geraet):
    """Lage-Veto aus der dichten Wolke (nur grobe Ausreisser weg, nie Form): Kantenpunkte weiter als veto_m von jeder Wolkenstelle (Raster 0,1 m in der Box) fallen weg."""
    W = np.load(wolke, mmap_mode="r"); st = max(1, len(W) // 2_000_000); W = np.asarray(W[::st, :3], np.float32)
    W = W[np.all((W >= lo) & (W <= hi), 1)]
    if len(W) < 1000: return np.ones(len(P), bool), f"zu wenig Wolkenpunkte in der Box ({len(W)}) - kein Veto"
    W = np.unique(np.floor(W / 0.1).astype(np.int32), axis=0).astype(np.float32) * 0.1 + 0.05
    ok = abstand(P, W, geraet) <= veto_m
    return ok, f"{int((~ok).sum())} von {len(P)} Kantenpunkten weiter als {veto_m} m von der Wolke (verworfen)"


def wolke_veto_anwenden(SW, wolke, veto_m, lo, hi, geraet):
    """Lage-Veto auf die Sweep-Datei SW anwenden (25.11.2026 aus main herausgeloest fuer die Wirkprobe tools/test_tor_wirkung.py, Verhalten unveraendert):
    verworfene Kantenpunkte fallen aus P/s/ref, alle anderen Felder bleiben. -> Berichtstext."""
    Z = dict(np.load(SW)); ok, txt = wolke_veto(Z["P"].astype(float), wolke, veto_m, lo, hi, geraet)
    if not ok.all(): np.savez(SW, **{k: (v[ok] if k in ("P", "s", "ref") else v) for k, v in Z.items()})
    return txt


def modellkanten(m, winkel=30.0, schritt=0.05):
    import trimesh
    adj = m.face_adjacency; ang = m.face_adjacency_angles; E = m.face_adjacency_edges[ang > np.radians(winkel)]
    rand = trimesh.grouping.group_rows(m.edges_sorted, require_count=1); E = np.vstack([E, m.edges_sorted[rand]]) if len(rand) else E
    if not len(E): return np.zeros((0, 3))
    # 21.11.2026 (Tempo: ebenen_abweichung 150 s, davon 79 s hier - Python-Schleife mit 1,26 Mio. linspace): vektorisiert, gleiche Rechenschritte wie
    # A + (B - A) * np.linspace(0, 1, k) je Kante (t_i = i * (1/(k-1)), letzter Punkt genau 1) -> bitgleich (tools/test_kette_tempo.py)
    E = np.asarray(E); V = np.asarray(m.vertices, float); A = V[E[:, 0]]; D = V[E[:, 1]] - A
    L = np.sqrt(np.einsum("ij,ij->i", D, D)); k = np.maximum(2, (L / schritt).astype(int) + 1); kante = np.repeat(np.arange(len(E)), k)
    i = np.arange(int(k.sum())) - np.repeat(np.cumsum(k) - k, k); t = i * (1.0 / (k[kante] - 1)); t[np.cumsum(k) - 1] = 1.0
    return A[kante] + D[kante] * t[:, None]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--ausrichtung", required=True); ap.add_argument("--bilder", required=True)
    ap.add_argument("--aus", required=True); ap.add_argument("--max_fotos", type=int, default=80); ap.add_argument("--refs", type=int, default=30)
    ap.add_argument("--suchraum", choices=("messkoerper", "modell"), default="messkoerper", help="messkoerper = modellfrei (Standard, Kreisfall 22.11.2026); modell = alter, zirkulaerer Weg um das Vormodell")
    ap.add_argument("--messkoerper", default="", help="fertiger Messkoerper-STL (mm wie das Objekt-STL); Standard: tools/fassade_ortho.py --nur-messkoerper DIR/messkoerper.stl")
    ap.add_argument("--vorn", type=float, default=2.0, help="Suchraum vor der Messflaeche (m, senkrecht): Vordach/Erker/Traufe; nur --suchraum messkoerper")
    ap.add_argument("--traufzone_rand", type=float, default=1.0, help="Suchraum ueber der Wandoberkante bis Dachfuss (Wolke) bzw. LoD2-Traufe + RAND m (zweiter Sweep um die Traufschuerze); 0 = aus (alter Suchraum)")
    ap.add_argument("--wolke", default="", help="dichte Wolke (npy N x 3, Modellrahmen) nur als LAGE-VETO und fuer die Hoehe der Traufzone"); ap.add_argument("--veto_m", type=float, default=1.5)
    ap.add_argument("--bedarf_je_zone", type=int, default=3, help="29.11.2026: je Wand/Luecken-Zone die besten N frei sehenden Kameras ZUSAETZLICH zur globalen Wahl (tools/bedarf_kamerawahl.py); 0 = alter Weg (nur global, Deckel --max_fotos)")
    ap.add_argument("--geraet", default="cuda", help="cpu nur fuer den Waechter-Test"); ap.add_argument("--stabil_vorhanden", action="store_true", help="Stabilkarten liegen schon in DIR/stabil (Test)")
    ap.add_argument("--zusatz_anteil", type=float, default=float(os.environ.get("KANTEN_ZUSATZ_ANTEIL", "0") or 0),
                    help="28.11.2026: Anteil der --max_fotos Plaetze fuer Zusatzfotos (Quelle 'zusatz:<ordner>' in der Ausrichtung), je Sektor, Rang ohne Nahaufnahme-Strafe; 0 = alter Weg bitgleich (Standard; Umgebung KANTEN_ZUSATZ_ANTEIL)")
    ap.add_argument("--rang", choices=("sicht", "wand"), default=os.environ.get("KANTEN_RANG", "sicht") or "sicht",
                    help="sicht = bisheriger Rang Sichtanteil/Wurzel(Abstand) (Standard, bitgleich); wand = Wandabdeckung (zugewandt, unverdeckt, cos-gewichtet) x px/m (29.11.2026)")
    ap.add_argument("--zusatz_sicht_min", type=float, default=0.05, help="Mindest-Sichtanteil des Messkoerpers fuer Zusatzfotos im reservierten Anteil (Standardweg: 0,2)")
    ap.add_argument("--band", type=float, default=0.5); ap.add_argument("--tol", type=float, default=0.15); ap.add_argument("--nur_bewerten", action="store_true"); ap.add_argument("--name", default="", help="Zusatz fuer Bericht/Bild (z.B. _fertig: Bewertung des fertigen Modells nach Fassaden/Bauplan mit dem Sweep der Kantenstufe)")
    a = ap.parse_args(); import trimesh
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); od = os.path.dirname(objp); os.makedirs(a.aus, exist_ok=True)
    A = json.load(open(a.ausrichtung if os.path.isabs(a.ausrichtung) else os.path.join(ROOT, a.ausrichtung)))
    skala = float(obj.get("stl_massstab", 87)) / 1000.0; stl = os.path.join(ROOT, obj["stl"])   # Modellrahmen = STL-Meter (kameras_aus_buendel)
    bericht = dict(objekt=os.path.relpath(objp, ROOT), stl=obj["stl"], ausrichtung=a.ausrichtung, start=time.strftime("%Y-%m-%d %H:%M"))
    KJ, KW, SD, SW = (os.path.join(a.aus, n) for n in ("kam.json", "kam_wahl.json", "stabil", "sweep.npz"))
    def ende(fehler):
        bericht["fehler"] = fehler; json.dump(bericht, open(os.path.join(a.aus, f"kanten_bericht{a.name}.json"), "w"), indent=1, ensure_ascii=False); print(fehler, flush=True); return 4
    if not a.nur_bewerten:
        S, sq, squelle = messkoerper_laden(a, obj, objp, skala); bericht.update(suchraum=a.suchraum, suchraum_quelle=squelle, suchraum_stl=os.path.relpath(sq, ROOT))
        print(f"Suchraum: {squelle}", flush=True)
        if S is None: return ende(f"KEIN modellfreier Suchraum ({squelle}) - LoD2/rahmen im Objekt pruefen; --suchraum modell waere der zirkulaere alte Weg")
        vorn = a.vorn if a.suchraum == "messkoerper" else 0.0; slo, shi = S.bounds; box = ",".join(f"{x:.2f}" for x in np.r_[slo - vorn - 1.0, shi + vorn + 1.0])
        Q = {}; K = kameras(A, a.bilder, Q); json.dump(K, open(KJ, "w"))
        V = S.sample(4000, seed=0) if len(S.faces) else S.vertices; grund = {}  # Kameraauswahl gegen den Messkoerper (nicht das Vormodell)
        if a.rang == "wand":                                                    # Variante F: Wandabdeckung (zugewandt, unverdeckt) x px/m
            Vw, Nw, zw, ninfo = stichprobe_ausgerichtet(S); t0_ = time.time(); bericht.update(**ninfo); print("Normalen:", ninfo["normalen_text"], flush=True)
            wahl, sek, zinfo, _ = waehlen_wand(K, Vw, Nw, a.max_fotos, Q, a.zusatz_anteil, zweiseitig=zw); zinfo["zweiseitig"] = round(float(np.mean(zw)), 3)
            bericht.update(zusatz_anteil=a.zusatz_anteil, wahl_s=round(time.time() - t0_, 1), **zinfo)
        elif a.zusatz_anteil > 0:
            wahl, sek, zinfo = waehlen_zusatz(K, np.asarray(V), a.max_fotos, Q, a.zusatz_anteil, a.zusatz_sicht_min); bericht.update(zusatz_anteil=a.zusatz_anteil, **zinfo)
        else: wahl, sek = waehlen(K, np.asarray(V), a.max_fotos, grund)      # Standard: bitgleich wie bisher (Gruende fuer foto_nutzung_bilanz)
        wahl_global = list(wahl); bed = None; sweep_extra = []
        if a.bedarf_je_zone > 0:                                                 # 29.11.2026 BEDARF JE WAND/ZONE (Befund 1129b: 36 Ost-Fotos -> 1 gewaehlt; tools/bedarf_kamerawahl.py)
            import bedarf_kamerawahl as BK
            lk, lk_p = BK.luecken_laden(od); blo = slo - vorn - BK.DMAX_SWEEP; bhi = shi + vorn + BK.DMAX_SWEEP      # Verdeckungsbox = Suchtiefe des Sweeps um den Messkoerper
            try: belegt = BK.wolke_belegt(a.wolke, blo, bhi) if a.wolke else None
            except Exception as e_: belegt = None; print(f"Bedarfswahl: Wolke fuer das Verdeckungs-Veto nicht lesbar ({type(e_).__name__}) - ohne Veto", flush=True)
            bed = BK.waehlen(K, S, wahl, lk, belegt, rest=vorn + BK.WOLKE_VOXEL, je_zone=a.bedarf_je_zone, quellen=BK.quellen_laden(obj))
            wahl = wahl + [f for f in bed["neu"] if f not in wahl]
            bed.update(luecken_quelle=(os.path.relpath(lk_p, ROOT) if lk else f"keine ({os.path.relpath(lk_p, ROOT)} fehlt) - nur Wand-Zonen"), global_gewaehlt=len(wahl_global),
                       gesamt=len(wahl), grund_global={f: g for f, g in grund.items()}, wahl_global=wahl_global)
            json.dump(bed, open(os.path.join(a.aus, "kam_bedarf.json"), "w"), ensure_ascii=False)
            bericht["bedarf"] = dict(neu=len(bed["neu"]), refs=len(bed["refs"]), fern_m=bed["fern_m"], verdeckung=bed["verdeckung"], luecken=bed["luecken_quelle"],
                                     zonen=[{k_: z_[k_] for k_ in ("zone", "kandidaten", "global_gewaehlt_sehend", "neu", "grund")} for z_ in bed["zonen"]])
            print(f"Bedarfswahl je Zone: +{len(bed['neu'])} Kameras (global {len(wahl_global)} -> {len(wahl)}; {bed['verdeckung']}; Luecken {bed['luecken_quelle']}): "
                  + "; ".join(f"{z_['zone']} {z_['kandidaten']} frei sehend, global {z_['global_gewaehlt_sehend']}, +{len(z_['neu'])}" for z_ in bed["zonen"]), flush=True)
        json.dump({f: K[f] for f in wahl}, open(KW, "w")); bericht.update(kameras=len(K), gewaehlt=len(wahl), gewaehlt_global=len(wahl_global), sektoren=sek, vorn_m=vorn)
        bericht.update(kameras_je_quelle=je_quelle(K, Q), gewaehlt_je_quelle=je_quelle(wahl, Q))   # 28.11.2026: Meldung, wie viele je Quelle (sfm / zusatz:<ordner>) gewaehlt
        print(f"gewaehlt je Quelle {bericht['gewaehlt_je_quelle']} (von {bericht['kameras_je_quelle']})", flush=True)
        print(f"Kameras {len(K)}, gewaehlt {len(wahl)} (Sektoren {sek})", flush=True)
        if len(wahl) < 6: return ende("weniger als 6 Kameras sehen den Messkoerper")
        if not a.stabil_vorhanden: subprocess.run([PY, "-I", os.path.join(ROOT, "tools/stabil_alle.py"), KW, a.bilder, SD], check=True)
        if bed and bed["neu"]:                                                   # alte Referenzen bitgleich + Bedarfskameras als Referenzen; ferne Bedarfskameras -> Suchtiefe/Nachbarabstand
            rn = alte_refs(wahl_global, SD, a.refs); rn += [f for f in bed["refs"] if f not in rn and os.path.exists(os.path.join(SD, os.path.splitext(f)[0] + ".png"))]
            if any("," in f for f in rn): print("Bedarfswahl: Referenzen mit Komma im Namen nicht uebergebbar (--ref_namen):", [f for f in rn if "," in f][:3], flush=True); rn = [f for f in rn if "," not in f]
            sweep_extra = ["--ref_namen", ",".join(rn)]
            if bed["fern_m"] > 0: sweep_extra += ["--dmax", str(round(bed["fern_m"] + vorn + a.band, 1)), "--nb_rel", "1.3"]      # 1,3 wie ebenen_bauplan (ferne Referenz, 24.11.)
            bericht["bedarf"].update(sweep_refs=len(rn), sweep_extra=sweep_extra[2:])
        subprocess.run([PY, "-I", os.path.join(ROOT, "tools/kanten_tiefe_sweep_flaeche.py"), KW, SD, SW, "--flaeche", sq, "--flaeche_skala", str(skala), "--box3", box,
                        "--band", str(a.band), "--ziel_auto", "--nbdist", "80", "--refs", str(a.refs), "--nb", "12", "--maxpx", "40000", "--geraet", a.geraet]
                       + (["--vorn", str(vorn), "--huelle"] if vorn > 0 else []) + sweep_extra, check=True)
        if a.traufzone_rand > 0 and vorn > 0:                                   # 24.11.2026: zweiter Lauf um die Traufschuerze (Traufe/Dachfuss ueber der Wandoberkante)
            bericht["traufzone"] = traufzone_lauf(a, S, sq, skala, vorn, KW, SD, SW)
            print("Traufzone:", bericht["traufzone"].get("text"), flush=True)
        if a.wolke and os.path.exists(a.wolke):                                 # Lage-Veto (KERNMETHODE: Wolke nie Form, nur Lage)
            try:
                bericht["wolke_veto"] = wolke_veto_anwenden(SW, a.wolke, a.veto_m, slo - vorn - 1.0, shi + vorn + 1.0, a.geraet)
            except Exception as e_: bericht["wolke_veto"] = f"ausgefallen ({type(e_).__name__}: {str(e_)[:150]}) - Kanten ohne Veto"; bericht["wolke_veto_ausgefallen"] = True   # 25.11.: Kette -> rote Notiz
            print("Wolke-Veto:", bericht["wolke_veto"], flush=True)
    try: _smb = json.load(open(SW + ".stoermaske.json"))      # 29.11.2026 Stoermaske der Formstufe (kanten_tiefe_sweep_flaeche): maskiert / fehlt je Lauf in den Bericht
    except Exception: _smb = None
    if _smb is not None: bericht["stoermaske"] = dict(modus=_smb.get("modus"), ordner=_smb.get("ordner"), maskiert=_smb.get("maskiert"), fehlt=_smb.get("fehlt"))
    Z = np.load(SW); P = Z["P"].astype(float); bericht["sweep_punkte"] = int(len(P))
    if len(P) < 2000: return ende(f"nur {len(P)} Kantenpunkte")
    if not os.path.exists(stl): return ende(f"Kanten gefunden ({len(P)} Punkte), aber kein Modell {obj['stl']} zum Bewerten")
    m = trimesh.load(stl); m.apply_scale(skala); lo, hi = m.bounds                # das gebaute Modell wird nur BEWERTET, es bestimmt keine Kante
    E = modellkanten(m); dP = abstand(P, E, a.geraet); dE = abstand(E, P, a.geraet)
    belegt = dE < 1.0                                                          # nur Modellkanten, in deren Naehe ueberhaupt Fotokanten gefunden wurden (sonst ungesehen)
    prae = float((dE[belegt] < a.tol).mean()) if belegt.any() else 0.0; rec = float((dP < a.tol).mean()); f1 = 2 * prae * rec / max(prae + rec, 1e-9)
    from dach_bauen import seiten_aus_rahmen
    try: sn = seiten_aus_rahmen(obj)
    except Exception: sn = {"+x": "+x", "-x": "-x", "+y": "+y", "-y": "-y"}
    F = P[dP >= a.tol]; mid = (lo + hi) / 2; hauf = []
    if len(F):
        z = np.floor(F / 0.5).astype(int); u, inv, cnt = np.unique(z, axis=0, return_inverse=True, return_counts=True)
        for i in np.argsort(-cnt)[:40]:
            if cnt[i] < 30: break
            c = F[inv.ravel() == i].mean(0); d = c[:2] - mid[:2]; s = ("+x" if d[0] > 0 else "-x") if abs(d[0]) / max(hi[0] - lo[0], 1) > abs(d[1]) / max(hi[1] - lo[1], 1) else ("+y" if d[1] > 0 else "-y")
            hauf.append(dict(mitte=[round(float(x), 2) for x in c], punkte=int(cnt[i]), seite=sn.get(s, s), hoehe_m=round(float(c[2] - lo[2]), 2)))
    bericht.update(modellkanten_proben=int(len(E)), modellkanten_belegt=round(float(belegt.mean()), 3), praezision=round(prae, 3), recall=round(rec, 3), f1=round(f1, 3), tol_m=a.tol,
                   band_m=a.band, fehlende_kanten_haufen=hauf[:20], hinweis="Recall niedrig = Fotokanten ohne Modellkante (fehlende Features: Fenster, Gesimse, Lisenen ...); Praezision niedrig = Modellkanten ohne Fotokante (erfundene/falsch liegende Form)")
    json.dump(bericht, open(os.path.join(a.aus, f"kanten_bericht{a.name}.json"), "w"), indent=1, ensure_ascii=False)
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(18, 7)); ok = dP < a.tol; rng = np.random.default_rng(0); sel = rng.choice(len(P), min(len(P), 120000), replace=False)
    for k, (i, j, t) in enumerate([(0, 2, f"Ansicht entlang y ({sn.get('-y', '-y')})"), (1, 2, f"Ansicht entlang x ({sn.get('-x', '-x')})"), (0, 1, "Draufsicht")]):
        x = ax[k]; s = sel[~ok[sel]]; x.scatter(P[s, i], P[s, j], s=0.3, c="orange", label="Fotokante ohne Modellkante"); s = sel[ok[sel]]; x.scatter(P[s, i], P[s, j], s=0.3, c="green", label="Fotokante = Modellkante")
        r = dE >= a.tol; x.scatter(E[r & belegt, i], E[r & belegt, j], s=0.5, c="red", label="Modellkante ohne Fotokante"); x.scatter(E[~belegt, i], E[~belegt, j], s=0.3, c="lightgray", label="Modellkante ungesehen")
        x.set_aspect("equal"); x.set_title(t)
    ax[0].legend(loc="upper left", markerscale=12, fontsize=8)
    fig.suptitle(f"{obj.get('name', '')} Kantenstufe: Praezision {prae:.2f}  Recall {rec:.2f}  F1 {f1:.2f}  (tol {a.tol} m, {len(P)} Sweep-Punkte)"); fig.tight_layout()
    os.makedirs(os.path.join(od, "audit"), exist_ok=True); fig.savefig(os.path.join(od, "audit", f"kanten3d{a.name}.png"), dpi=90)
    print(f"KANTEN: Praezision {prae:.3f} Recall {rec:.3f} F1 {f1:.3f}; fehlende Haufen {len(hauf)}; Bild {os.path.join(od, 'audit', f'kanten3d{a.name}.png')}", flush=True); return 0


if __name__ == "__main__":
    sys.exit(main())
