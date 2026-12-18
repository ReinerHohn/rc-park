#!/usr/bin/env python3
"""klick_sammelseite.py - SAMMEL-KLICKSEITE(N) fuer alle klickbaren Finder-Flecken der Klassen a (Ecke/Anschlusskante) und c (Lage/Zaehlung)
(15.12.2026, Planschritt P-D, Zweig klick-sammlung-1215). KEINE neue Seitenmethode: baut mit dem BESTEHENDEN Baustein tools/ecken_klickseite.py
(sichtfotos_je_ecke = Sicht/Pose/Relevanz/Aufloesung/Lagebeleg, seite_bauen = Handy-Seite mit grossen Tasten, nummerierten Kandidaten, 'Ecke nicht erkennbar',
'Foto taugt nicht', 'Kein Kandidat passt - eigenen Punkt setzen' (Triangulation aus >= 2 Fotos), Text-kopieren, Export ecken_wahl_v1 mit foto_sha256/kamera_sha256).
Je Fleck (Gruppe naher Flecken derselben Klasse, CLUSTER_M) ist eine 'Ecke' mit Namen = Fleck-id (b001, r019 ...).
Kandidaten NIE erfunden, nur Finder-Daten: Fleckmitte (Fotokante laut Finder), Gegenstueck (Modellkante laut Finder, nur bei 'versetzt'), Enden des Fleck-Kastens
laengs seiner laengsten Achse; fuer Bestand-Zeilen (Klasse c ohne Kasten) nur die Mitte -> dann ist 'eigenen Punkt setzen' der Weg (seite_bauen verlangt >= 2 Kandidaten:
die Mitte wird dann mit dem Fassadenpunkt 'Mitte +/- halbe Breite' laengs der Wand ergaenzt, aus der Bestand-Zeile).
Rueckweg: tools/ecken_wahl_lesen.py (unveraendert) -> tools/klick_peilpunkte.py lesen -> modelle/<obj>/wahlen/klick_peilpunkte.json (versioniert, tools/nutzer_wahl.py).
Seiten mit Fotos NIE ins Repo (rcdaten/tmp). Gestalt kommt nicht aus dieser Seite: Klickpunkte sind Foto-Peilpunkte (SPEC_GESTALT_AUS_FOTOKANTEN).

Aufruf: tools/py tools/klick_sammelseite.py --arbeitsliste A.json --objekt <kurzkette repo>/modelle/<obj>/objekt.json [--stl modell.stl] [--max 24] [--je_seite 8] [--n 4] --aus_ordner DIR
Test: tools/test_klick_sammlung.py
Verwandt: tools/klick_buendel.py, tools/ecken_klickseite.py, tools/abweichung_klickseite.py"""
import argparse, json, math, os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

CLUSTER_M = 1.5     # m: Flecken derselben Klasse naeher als das = EIN Klickpunkt (Fleck-Kaesten des Finders sind 0,4-8 m; Arbeitswert, Register klick_sammelseite.CLUSTER_M)
KAND_SPANNE_M = 1.0 # m: Kandidaten laengs des Fleck-Kastens hoechstens so weit von der Mitte (b001: Kastenenden 6 m auseinander -> nur 1 Foto mit Lagebeleg; Arbeitswert, Register)
KAND_MIN_M = 0.15   # m: Kandidaten naeher als das werden zusammengelegt (unterscheidbar am Foto ~ tor_meter.METER_TOR 0,12 m; Arbeitswert, Register)
SCHEMA_SVG = ('<svg viewBox="0 0 340 120" xmlns="http://www.w3.org/2000/svg" style="max-width:340px;width:100%"><rect x="20" y="20" width="140" height="90" fill="#ddd" stroke="#555"/>'
              '<rect x="160" y="40" width="60" height="70" fill="#bbb" stroke="#555"/><circle cx="160" cy="40" r="9" fill="none" stroke="#d00" stroke-width="4"/>'
              '<text x="180" y="28" font-size="16" fill="#d00">Kante/Ecke im Foto</text><text x="20" y="16" font-size="14" fill="#333">Nummer passt? antippen. Sonst: eigenen Punkt in 2 Fotos</text></svg>')
TEXT_ART = {"fehlt_kante": "im Foto ist eine Kante, das Modell hat dort keine", "zuviel_kante": "das Modell hat eine Kante, das Foto nicht",
            "versetzt": "Kante im Modell liegt neben der Fotokante", "fehlt_umriss": "Umriss im Foto, Modell fehlt dort", "zuviel_umriss": "Modell ragt ueber den Fotoumriss",
            "umriss_innen": "Innenumriss weicht ab", "rest_rueckschritt": "schlechter als der Vorlauf", "kantentiefe": "Kante in falscher Tiefe"}
# --- Gesuchte Stelle zeigen (15.12.2026, Zweig klick-ui-1215; Anlass b002: gelber Kreis = Kandidatenmitte lag auf einem Balken, keine Ecke)
KNICK_GRAD = 30.0      # Flaechenknick (Grad), ab dem eine Modellkante als sichtbare Kante zaehlt (Kachel-/Rundturm-Facetten < 10 Grad); Arbeitswert (Register)
RICHTUNG_GRAD = 25.0   # zwei scharfe Kanten an einem Punkt = Ecke, wenn ihr Winkel zwischen RICHTUNG_GRAD und 180-RICHTUNG_GRAD liegt (= ecken_linienschnitt.MIN_WINKEL_GRAD); Arbeitswert
ECKE_SUCH_M = 1.0      # Modellecke/-kante hoechstens so weit von Fleckmitte/Gegenstueck (= KAND_SPANNE_M, Kandidaten bleiben kompakt); Arbeitswert (Register)
KANTE_ZEIGE_M = 0.8    # gezeigtes Kantenstueck je Richtung ab der Ecke (m); nur Anzeige
BEISPIEL_HALB_M = 1.6  # Beispielbild: Halbbreite der Umgebung um die Ecke (m), mind. ecken_klickseite.HALB_MIN_PX; nur Anzeige
BEISPIEL_BREITE = 560  # px Beispielbild (< 600 wie Ausschnitte)
RICHT_VERH_MIN = 1.8   # Richtungsabgleich: Gradient QUER zur Modellkante / Gradient LAENGS (Fotokante parallel zur Modellkante); Arbeitswert (Register), kalibriert 15.12. an 16 Punkten
RICHT_STAERKE_MIN = 2.5  # ... und Querstaerke (Grauwert/Pixel, Sobel/8 wie ecken_kantenpruefung.KANTE_MIN); Arbeitswert (Register)
ZUERST = 5             # so viele Ecken (nach Schwere) je Seite offen, Rest eingeklappt (Auftrag 15.12.)
WORTE = {"vorbau": "des kleinen Vordachs am Turm", "eckquader": "des grossen Ecksteins (Eckquader)", "ortsteine": "der Eckstein-Kette (Ortsteine)",
         "feinrelief": "des Steinreliefs", "rund": "des runden Turmteils", "gesims": "des Gesimses (waagrechte Steinleiste)", "wand": "der Wand",
         "laterne": "der Laterne (Turmaufsatz oben)", "umgang": "des Umgangs", "traufe": "der Dachtraufe", "dach": "des Dachs", "fenster": "des Fensters"}   # Bauteilfamilie -> Alltagswort (Genitiv); unbekannt -> 'des Bauteils <name>'


def teilmesh(m, X, r):
    """Dreiecke, deren Huellquader die Kugel (X, r) beruehrt -> Teilnetz (verschmolzen). Grosse Wanddreiecke bleiben drin (Huellquader statt Eckpunkt-Abstand)."""
    import trimesh
    T = m.vertices[m.faces]; X = np.asarray(X, float); sel = np.where(((T.min(1) <= X + r) & (T.max(1) >= X - r)).all(1))[0]
    if not len(sel): return None
    t = trimesh.Trimesh(m.vertices, m.faces[sel], process=False); t.remove_unreferenced_vertices(); t.merge_vertices(); return t


def _scharf(m):
    if m is None or len(m.faces) < 2: return np.zeros((0, 2), int)
    return m.face_adjacency_edges[m.face_adjacency_angles > math.radians(KNICK_GRAD)]


def _kette(V, nb, a, b, L):
    """Von a ueber b gerade weiter (scharfe Kanten, Richtungsabweichung < 15 Grad) bis Laenge L -> Endpunkt (auf L gekuerzt)."""
    d0 = V[b] - V[a]; d0 /= np.linalg.norm(d0) + 1e-12; cur, prev = b, a
    while np.linalg.norm(V[cur] - V[a]) < L:
        nxt = [n for n in nb.get(cur, ()) if n != prev and np.dot((V[n] - V[cur]) / (np.linalg.norm(V[n] - V[cur]) + 1e-12), d0) > math.cos(math.radians(15))]
        if not nxt: break
        prev, cur = cur, nxt[0]
    q = V[cur]; l = np.linalg.norm(q - V[a])
    return V[a] + (q - V[a]) * (L / l) if l > L else q


def modell_ziel(m, punkte, such_m=ECKE_SUCH_M):
    """Gesuchte Stelle AUS DEM MODELL (Teilnetz m, Weltmeter) am Fleck: naechste Ecke (>= 2 scharfe Kanten, nicht gerade durchlaufend) zu einem der Finder-Punkte;
    ohne Ecke im Umkreis such_m der naechste Punkt auf einer scharfen Kante. -> dict(art 'Ecke'|'Kante', punkt, kanten [[a, b]...], abstand_m) oder None (nie erfunden)."""
    E = _scharf(m)
    if not len(E): return None
    V = np.asarray(m.vertices, float); P = np.atleast_2d(np.asarray(punkte, float)); nb = {}
    for a, b in E: nb.setdefault(int(a), set()).add(int(b)); nb.setdefault(int(b), set()).add(int(a))
    best = None
    for v, ns in nb.items():
        if len(ns) < 2: continue
        dist = float(np.linalg.norm(P - V[v], axis=1).min())
        if dist > such_m or (best and dist >= best[0]): continue
        D = [(V[n] - V[v]) / (np.linalg.norm(V[n] - V[v]) + 1e-12) for n in ns]
        if any(RICHTUNG_GRAD <= math.degrees(math.acos(float(np.clip(D[i] @ D[j], -1, 1)))) <= 180 - RICHTUNG_GRAD for i in range(len(D)) for j in range(i + 1, len(D))): best = (dist, v)
    if best:
        v = best[1]; return dict(art="Ecke", punkt=V[v].tolist(), kanten=[[V[v].tolist(), _kette(V, nb, v, n, KANTE_ZEIGE_M).tolist()] for n in sorted(nb[v])], abstand_m=round(best[0], 3))
    A, B = V[E[:, 0]], V[E[:, 1]]; best = None
    for p in P:
        AB = B - A; t = np.clip(((p - A) * AB).sum(1) / np.maximum((AB * AB).sum(1), 1e-12), 0, 1); Q = A + AB * t[:, None]; d = np.linalg.norm(Q - p, axis=1); i = int(d.argmin())
        if d[i] <= such_m and (best is None or d[i] < best[0]): best = (float(d[i]), Q[i], i)
    if best is None: return None
    d, q, i = best; u = (B[i] - A[i]) / (np.linalg.norm(B[i] - A[i]) + 1e-12); h = KANTE_ZEIGE_M / 2
    return dict(art="Kante", punkt=q.tolist(), kanten=[[(q - u * h).tolist(), (q + u * h).tolist()]], abstand_m=round(d, 3))


def _familie(bauteil):
    b = (bauteil or "").lower(); k = b.split("_")[0].split(" ")[0]
    return WORTE.get(k) or next((w for f, w in WORTE.items() if b.startswith(f)), None) or f"des Bauteils {bauteil[:24]}"


def alltag_satz(ziel, m, e, K):
    """Alltagssatz zur gesuchten Stelle (statt 'Nord z 11.3 m, vorbau_f00_z106-120'): Hoehe im Bauteil (z-Bereich aus dem Namen '_z<dm>-<dm>', sonst Modell-Umgebung),
    aussen/innen (waagrechter Abstand zur Mitte des ganzen Modells m gegen Mitte der Umgebung), links/rechts im Beispielfoto (Kamera K), Seite, Hoehe in m."""
    import re
    p = np.asarray(ziel["punkt"], float); V = np.asarray(m.vertices, float); nah = V[np.linalg.norm(V - p, axis=1) < 1.5]
    if len(nah) < 2: nah = np.vstack([p, p])
    mm = re.search(r"_z(\d+)-(\d+)", e.get("bauteil") or ""); z0, z1 = (int(mm.group(1)) / 10.0, int(mm.group(2)) / 10.0) if mm else (nah[:, 2].min(), nah[:, 2].max())
    w = []
    if z1 - z0 > 0.05: q = (p[2] - z0) / (z1 - z0); w.append("obere" if q > 0.6 else "untere" if q < 0.4 else "")
    zm = V[:, :2].mean(0); dn, dp = np.linalg.norm(nah[:, :2].mean(0) - zm), np.linalg.norm(p[:2] - zm)
    if abs(dp - dn) > 0.1: w.append("aeussere" if dp > dn else "innere")
    if K is not None:
        import ecken_klickseite as KS
        du = KS.projiziere(K, [p])[0][0] - KS.projiziere(K, [nah.mean(0)])[0][0]
        if abs(du) > 3: w.append("linke" if du < 0 else "rechte")
    w = [x for x in w if x]; kopf = (" ".join(w) + " " if w else "") + ziel["art"]
    seite = f"{e['seite']}seite, " if e.get("seite") else ""
    return f"{kopf[0].upper() + kopf[1:]} {_familie(e.get('bauteil'))} ({seite}ca. {p[2]:.0f} m hoch)"


def richtung_beleg(g, K, ziel, sf):
    """Richtungsabgleich (15.12.2026, Klasse 'Kantenpruefung von Kabel/Bemalung/Uhr-Ziffern getaeuscht'): liegt laengs JEDER gezeigten Modellkante (Ecke: >= 2, Kante: 1)
    im Foto (Graubild g, sf Bildpixel je Kamerapixel) eine Fotokante GLEICHER Richtung? Je Modellkante: Abtastpunkte 15-85 % der projizierten Kante, parallel verschoben
    um bis zu tol = f_px * METER_TOR / Tiefe (Pose-Toleranz); bester Versatz: mittlerer |Gradient quer| / |Gradient laengs| >= RICHT_VERH_MIN und quer >= RICHT_STAERKE_MIN.
    -> (ok, grund, werte [(verh, quer)])."""
    import cv2, ecken_klickseite as KS, tor_meter as TM
    p = np.asarray(ziel["punkt"], float); z = KS._tiefe(K, p); tol = max(2.0, K["f_px"] * TM.METER_TOR / max(z, 0.5)) * sf
    uv0 = KS.projiziere(K, [p])[0] * sf; h = int(max(40, 2 * tol + K["f_px"] * KANTE_ZEIGE_M / max(z, 0.5) * sf + 10)); H, W = g.shape[:2]
    x0, y0 = int(max(0, uv0[0] - h)), int(max(0, uv0[1] - h)); c = cv2.GaussianBlur(g[y0:int(uv0[1] + h), x0:int(uv0[0] + h)].astype(np.float32), (0, 0), max(1.0, 1.5 * sf))
    if c.size == 0 or min(c.shape) < 8: return False, "Stelle am Bildrand", []
    gx = cv2.Sobel(c, cv2.CV_32F, 1, 0, ksize=3) / 8.0; gy = cv2.Sobel(c, cv2.CV_32F, 0, 1, ksize=3) / 8.0; werte = []
    for a, b in ziel.get("kanten") or []:
        A = KS.projiziere(K, [a])[0] * sf - [x0, y0]; B = KS.projiziere(K, [b])[0] * sf - [x0, y0]; d = B - A; L = np.linalg.norm(d)
        if L < 4: werte.append((0.0, 0.0)); continue
        t_ = d / L; n_ = np.array([-t_[1], t_[0]]); best = (0.0, 0.0)
        for o in np.arange(-tol, tol + 0.01, 1.0):
            P = A + np.outer(np.linspace(0.15, 0.85, 16), d) + n_ * o; ix, iy = P[:, 0].round().astype(int), P[:, 1].round().astype(int)
            m = (ix >= 0) & (iy >= 0) & (ix < c.shape[1]) & (iy < c.shape[0])
            if m.sum() < 6: continue
            G = np.stack([gx[iy[m], ix[m]], gy[iy[m], ix[m]]], 1); q, l = float(np.abs(G @ n_).mean()), float(np.abs(G @ t_).mean())
            v = q / max(l, 0.3)
            if q >= RICHT_STAERKE_MIN and v > best[0]: best = (v, q)
        werte.append((round(best[0], 2), round(best[1], 2)))
    n_soll = 2 if ziel["art"] == "Ecke" else 1; n_ok = sum(1 for v, q in werte if v >= RICHT_VERH_MIN)
    ok = n_ok >= min(n_soll, len(werte)) and len(werte) > 0
    return ok, "" if ok else f"Fotokante nicht in Richtung der Modellkante ({n_ok} von {len(werte)} Kanten belegt, noetig {n_soll}; quer/laengs {[v for v, _ in werte]})", werte


def zeigen_urteil(kb, min_fotos=None):
    """Punkt zeigen? Mindestens min_fotos (Standard ecken_klickseite.FREI_MIN_FOTOS = 2: so viele braucht auch der eigene Punkt) Seitenfotos mit Kanten- UND
    Richtungsbeleg; ein einzelnes Foto kann Zufall sein (b031: Kante nur in 1 von 4 Fotos). -> (ok, grund)."""
    import ecken_klickseite as KS
    n = KS.FREI_MIN_FOTOS if min_fotos is None else min_fotos; k = sum(1 for b in kb if b["ok"])
    if k >= n: return True, ""
    return False, f"Modellstelle nur in {k} von {len(kb)} Fotos an einer passend gerichteten Fotokante (noetig {n}): " + "; ".join(b["grund"][:50] for b in kb if not b["ok"])


def kanten_beleg(fotos, punkt, ziel=None):
    """Kantenpruefung (tools/ecken_kantenpruefung.relevanz_mass/-urteil) der gesuchten Stelle je Foto: liegt die Projektion an einer erkennbaren Fotokante?
    ziel (modell_ziel): zusaetzlich Richtungsabgleich (richtung_beleg) - erst beide zusammen = ok.
    -> [{name, ok, grund, rang, uv, richtung}] (Reihenfolge = fotos). Nie still: Foto nicht lesbar -> ok False mit Grund."""
    import cv2, ecken_klickseite as KS, ecken_kantenpruefung as KP
    out = []
    for f in fotos:
        K = f["K"]; uv = KS.projiziere(K, [punkt])[0]; g = cv2.imread(f["pfad"], cv2.IMREAD_GRAYSCALE)
        if g is None: out.append(dict(name=f["name"], ok=False, grund="Foto nicht lesbar", rang=0.0, uv=uv.tolist())); continue
        WK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[0]; sf = g.shape[1] / float(WK)
        if KS._tiefe(K, punkt) < 0.5 or not (0 <= uv[0] * sf < g.shape[1] and 0 <= uv[1] * sf < g.shape[0]):
            out.append(dict(name=f["name"], ok=False, grund="Stelle nicht im Foto", rang=0.0, uv=uv.tolist())); continue
        h = int(KS.HALB_MIN_PX * sf); cx, cy = int(uv[0] * sf), int(uv[1] * sf); x0, y0 = max(0, cx - h), max(0, cy - h)   # Ausschnitt wie in der Fotowahl (Helligkeit/Spreizung lokal)
        rm = KP.relevanz_mass(g[y0:cy + h, x0:cx + h], [(cx - x0, cy - y0)], sf); ok, grund = KP.relevanz_urteil(rm)
        rw = None
        if ok and ziel:
            ok, grund, rw = richtung_beleg(g, K, ziel, sf)
        out.append(dict(name=f["name"], ok=bool(ok), grund=grund, rang=round(rm["rang"], 2), uv=uv.tolist(), richtung=rw))
    return out


def beispiel_bild(foto, ziel, halb_m=BEISPIEL_HALB_M, breite=BEISPIEL_BREITE):
    """Beispielbild: Fotoausschnitt um die gesuchte Stelle mit Modellkante (Magenta) + Pfeil (ecken_klickseite.zeichne_ziel).
    -> dict(b64, w, h, foto, spitze_px (Bildpixel), spitze_orig (Kamerapixel), x0y0, skala) oder None (Foto nicht lesbar)."""
    import cv2, base64, ecken_klickseite as KS
    K = foto["K"]; im = cv2.imread(foto["pfad"])
    if im is None: return None
    WK, HK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]; sf = im.shape[1] / float(WK); p = np.asarray(ziel["punkt"], float); uv = KS.projiziere(K, [p])[0]
    halb = min(max(K["f_px"] * halb_m / max(KS._tiefe(K, p), 0.5), KS.HALB_MIN_PX), WK / 2.0, HK / 2.0)
    x0 = min(max(0.0, uv[0] - halb), WK - 2 * halb); y0 = min(max(0.0, uv[1] - halb), HK - 2 * halb)
    crop = im[int(y0 * sf):int(math.ceil((y0 + 2 * halb) * sf)), int(x0 * sf):int(math.ceil((x0 + 2 * halb) * sf))]
    s = breite / float(max(crop.shape[:2])); k = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR); skala = sf * s
    sp = KS.zeichne_ziel(k, K, ziel, x0, y0, skala)
    ok, buf = cv2.imencode(".jpg", k, [cv2.IMWRITE_JPEG_QUALITY, 72])
    return dict(b64=base64.b64encode(buf.tobytes()).decode(), w=k.shape[1], h=k.shape[0], foto=foto["name"], spitze_px=sp, spitze_orig=uv.tolist(), x0y0=[x0, y0], skala=skala)


def modell_laden(stl):
    import fotokanten_tor as FK, trimesh
    m = FK.stl_laden(stl, 87 / 1000.0); return trimesh.Trimesh(m.vertices, m.faces, process=False)


def gruppen(eintraege, klassen=("a", "c"), cluster_m=CLUSTER_M):
    """Klickbare Eintraege mit 3D-Mitte, gierig nach Schwere: naeher als cluster_m an einer Gruppe derselben Klasse = Mitglied. -> Liste dict(kopf, mitglieder, schwere)."""
    E = sorted([e for e in eintraege if e.get("klickbar") and e["klasse"] in klassen and e.get("mitte")], key=lambda e: -e["schwere"])
    G = []
    for e in E:
        for g in G:
            if g["kopf"]["klasse"] == e["klasse"] and np.linalg.norm(np.array(g["kopf"]["mitte"]) - np.array(e["mitte"])) < cluster_m:
                g["mitglieder"].append(e["id"]); g["schwere"] += e["schwere"]; break
        else: G.append(dict(kopf=e, mitglieder=[e["id"]], schwere=e["schwere"]))
    for g in G: g["schwere"] = round(g["schwere"], 3)
    return sorted(G, key=lambda g: -g["schwere"])


def kandidaten(e, breite_m=0.5, ziel=None):
    """Finder-Daten -> [{punkt, stimmen, herkunft}] (>= 2, sonst ValueError). stimmen = Rang fuer die Anzeige, keine Messung.
    ziel (modell_ziel): die Modellecke/-kante steht als Kandidat 1 vorn (sie zeigt das Beispielbild)."""
    P = ([(list(map(float, ziel["punkt"])), f"Modell-{ziel['art']} am Fleck (gezeigt im Beispielbild)")] if ziel else []) + [(list(map(float, e["mitte"])), "Fleckmitte (Fotokante laut Finder)")]
    if e.get("gegenstueck"): P.append((list(map(float, e["gegenstueck"])), "Gegenstueck (Modellkante laut Finder)"))
    k = e.get("kasten")
    if k:
        a, b = np.array(k[0], float), np.array(k[1], float); ax = int(np.argmax(np.abs(b - a))); m = (a + b) / 2
        h = min(abs(b[ax] - a[ax]) / 2, KAND_SPANNE_M)                    # lange Flecken: nicht die fernen Enden (Fotowahl braucht ein kompaktes Fenster), sondern +/- KAND_SPANNE_M
        for s, t in ((-h, "Kasten -"), (h, "Kasten +")):
            p = np.array(e["mitte"], float); p[ax] += s; P.append((p.tolist(), f"{t}{h:.1f} m laengs (Finder-Kasten)"))
    elif e.get("quelle") == "rot":
        import re
        mm = re.search(r", ([\d.]+) x ([\d.]+) m\)", e.get("text") or "")
        h = float(mm.group(2)) / 2 if mm else breite_m
        for s, t in ((-h, "Unterkante"), (h, "Oberkante")):
            p = list(map(float, e["mitte"])); p[2] += s; P.append((p, t + " laut Bestand-Zeile"))
    out = []
    for p, t in P:
        if all(np.linalg.norm(np.array(p) - np.array(q["punkt"])) >= KAND_MIN_M for q in out): out.append(dict(punkt=[round(x, 3) for x in p], stimmen=len(P) - len(out), herkunft=t))
    if len(out) < 2: raise ValueError(f"{e['id']}: weniger als 2 unterscheidbare Kandidaten aus Finder-Daten")
    return out


def beschreibung(g, satz_alltag=None, bsp=None):
    """Beschreibung je Punkt. Mit satz_alltag/bsp (Modellstelle gefunden): Alltagssatz oben, Beispielbild mit Pfeil, Kennung nur noch klein; sonst Finder-Satz (alt)."""
    e = g["kopf"]; art = TEXT_ART.get(e.get("art"), e.get("art") or "Abweichung")
    if satz_alltag:
        satz = f"{satz_alltag}. Tippe in einem Foto genau auf diese Stelle (Pfeil im Beispielbild) - passt keine Nummer: eigener Punkt in 2 Fotos."
        bs = dict(art=e["klasse"], ecke=e["id"], b64=bsp["b64"], hinweis="", titel=f"So sieht die gesuchte Stelle aus (Foto {bsp['foto']}): der gelbe Pfeil zeigt darauf, die lila Linie ist die Kante im Modell.") if bsp else dict(art=e["klasse"], ecke=None, b64="", hinweis="kein Beispielbild")
        return dict(kurz=satz_alltag, satz=satz, art=e["klasse"], schema_svg="" if bsp else SCHEMA_SVG, beispiel=bs, technik=f"{e['id']} {e['bauteil'][:40]}: {art}")
    ziel = "Mitte des Bauteils antippen" if e["klasse"] == "c" else "echte Kante/Ecke im Foto antippen"
    satz = f"{e.get('seite') or ''} z {e['mitte'][2]:.1f} m, {e['bauteil'][:28]}: {art}. {ziel} (Nummer oder eigener Punkt in 2 Fotos)."
    if len(g["mitglieder"]) > 1: satz += f" [{len(g['mitglieder'])} Flecken]"
    return dict(kurz=f"{e['id']} {e['bauteil'][:30]}", satz=satz, art=e["klasse"], schema_svg=SCHEMA_SVG, beispiel=dict(art=e["klasse"], ecke=None, b64="", hinweis="Kandidaten = Finder-Daten, kein Beispielbild"))


def main(argv=None):
    import ecken_klickseite as KS
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--arbeitsliste", required=True); ap.add_argument("--objekt", required=True); ap.add_argument("--stl"); ap.add_argument("--max", type=int, default=24)
    ap.add_argument("--je_seite", type=int, default=8); ap.add_argument("--n", type=int, default=4); ap.add_argument("--klassen", default="a,c"); ap.add_argument("--aus_ordner", required=True)
    ap.add_argument("--fotos"); ap.add_argument("--kamera_bezug", default=""); ap.add_argument("--praefix", default="klick_kanten"); ap.add_argument("--zuerst", type=int, default=ZUERST)
    a = ap.parse_args(argv); A = json.load(open(a.arbeitsliste)); os.makedirs(a.aus_ordner, exist_ok=True)
    M = modell_laden(a.stl) if a.stl else None
    if M is None: print("KLICK-SAMMEL WARNUNG: kein --stl -> keine Modellecke, Beispielbild fehlt, Kreis auf Kandidatenmitte (alte Anzeige)")
    G = gruppen(A["eintraege"], tuple(a.klassen.split(",")))
    print(f"KLICK-SAMMEL {len(G)} Gruppen klickbar (Klassen {a.klassen}), Schwere {sum(g['schwere'] for g in G):.2f}; Seite fuer die schwersten {min(a.max, len(G))}")
    ecken, ohne = [], []
    for g in G[:a.max]:
        e = g["kopf"]; ziel = None
        if M is not None:
            fp = [e["mitte"]] + ([e["gegenstueck"]] if e.get("gegenstueck") else [])
            ziel = modell_ziel(teilmesh(M, np.mean(fp, 0), ECKE_SUCH_M + KANTE_ZEIGE_M + 0.5), fp)
            if ziel is None: ohne.append(dict(id=e["id"], grund=f"keine Modellecke/-kante (Knick >= {KNICK_GRAD} Grad) <= {ECKE_SUCH_M} m am Fleck -> nichts Eindeutiges zu zeigen")); print(f"KLICK-SAMMEL {e['id']}: keine Modellecke am Fleck -> nicht gezeigt"); continue
        try: kd = kandidaten(e, ziel=ziel)
        except ValueError as x: ohne.append(dict(id=e["id"], grund=str(x))); continue
        fl, info = KS.sichtfotos_je_ecke(a.objekt, [k["punkt"] for k in kd], a.n, a.stl, None, a.fotos, log=lambda *z: None)
        hl = [f for f in fl if not f.get("weitere")]
        if len(hl) < 2: ohne.append(dict(id=e["id"], grund=f"nur {len(hl)} taugliche Fotos -> Fotoauftrag")); print(f"KLICK-SAMMEL {e['id']}: nur {len(hl)} Fotos -> Fotoauftrag"); continue
        satz = bsp = None
        if ziel:
            kb = kanten_beleg(hl, ziel["punkt"], ziel=ziel); gut = [(f, b) for f, b in zip(hl, kb) if b["ok"]]; zo, zg = zeigen_urteil(kb)
            if not zo: ohne.append(dict(id=e["id"], grund="Modell-" + ziel["art"] + ": " + zg)); print(f"KLICK-SAMMEL {e['id']}: {zg[:120]} -> nicht gezeigt"); continue
            lg = info.get("lagen") or {}
            f0 = max(gut, key=lambda fb: (bool((lg.get(fb[0]["name"]) or {}).get("ok")), fb[0]["K"]["f_px"] / max(KS._tiefe(fb[0]["K"], ziel["punkt"]), 0.5)))[0]
            bsp = beispiel_bild(f0, ziel); satz = alltag_satz(ziel, M, e, f0["K"])
        ueb, lagen = KS.uebersicht_fuer_seite(fl, [k["punkt"] for k in kd], info.get("lagen"), zeige=ziel)
        ecken.append(dict(name=e["id"], kandidaten=kd, fotos=fl, uebersicht=ueb, lagen=lagen, beschreibung=beschreibung(g, satz, bsp), verworfen_filter=info.get("verworfen_filter"), filter_zeile=info.get("filter_zeile"),
                          verworfen_pose=info.get("verworfen_pose"), verworfen_relevanz=info.get("verworfen_relevanz"), notfall=info.get("notfall"), hinweis=info.get("hinweis"), lage_zeile=info.get("lage_zeile"),
                          _gruppe=g))
        print(f"KLICK-SAMMEL {e['id']} ({e['klasse']}, S {g['schwere']}, {len(kd)} Kandidaten, {len(hl)} Fotos)" + (f": {satz}" if satz else ""))
    seiten = []
    for i in range(0, len(ecken), a.je_seite):
        teil = ecken[i:i + a.je_seite]; aus = os.path.join(a.aus_ordner, f"{a.praefix}_{i // a.je_seite + 1}.html")
        r = KS.seite_bauen([{k: v for k, v in e.items() if k != "_gruppe"} for e in teil], aus, a.kamera_bezug, zuerst=a.zuerst)
        seiten.append(dict(datei=aus, seite_id=r["seite_id"], bytes=r["bytes"], ecken=[e["name"] for e in teil]))
        print(f"KLICK-SAMMEL Seite {aus} ({r['bytes'] / 1024:.0f} kB): {', '.join(e['name'] for e in teil)}")
    M = dict(format="klick_sammel_v1", werkzeug="tools/klick_sammelseite.py", arbeitsliste=os.path.abspath(a.arbeitsliste), objekt=os.path.abspath(a.objekt), seiten=seiten,
             punkte={e["name"]: dict(klasse=e["_gruppe"]["kopf"]["klasse"], bauteil=e["_gruppe"]["kopf"]["bauteil"], mitglieder=e["_gruppe"]["mitglieder"], schwere=e["_gruppe"]["schwere"],
                                     kandidaten=e["kandidaten"], satz=e["beschreibung"]["kurz"]) for e in ecken}, ohne_seite=ohne)
    json.dump(M, open(os.path.join(a.aus_ordner, f"{a.praefix}_manifest.json"), "w"), indent=1, ensure_ascii=False)
    print(f"KLICK-SAMMEL {len(ecken)} Punkte auf {len(seiten)} Seite(n), {len(ohne)} ohne Seite -> {a.aus_ordner}/{a.praefix}_manifest.json"); return 0


if __name__ == "__main__":
    sys.exit(main())
