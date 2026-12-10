#!/usr/bin/env python3
"""ebenen_bauplan.py - BAUPLAN JE EBENE: dichte triangulierte Fotokanten (+ feines Bild) fuer jede Wand und jede Sweep-Ebene (21.11.2026, Kettenstufe 'bauplan').

Leitbild Nutzer 21.11.: "die Tiefen sweepen und mehrere Bauplaene auf mehrere Ebenen machen und dort die Abweichungen mit diesen Bauplaenen abgleichen."
Schritt 1 der Schleife (LOGBUCH_SCHWABENTOR_KETTE_2026-11-21.md, METHODE): je Ebene
  - WAND   : jede Fassade aus fassaden.json mit >= --min_m2 Flaeche und >= 6 Fotos; Ebene = Fassadenebene + gemessener Wandversatz (vorbauten_fNN.json), Band +-0,5 m.
  - VORBAU : jede Gruppe aus audit/vorbauten_auto.json; Ebene = Wandversatz + Frontausladung, Zone + 0,6 m Rand, Band +-0,8 m (schraege Streben laufen zur Wand zurueck).
  Kanten: tools/kanten_tiefe_sweep_flaeche.py auf ein Rechteck der Ebene (--flaeche, --band), Kameras + Stabilitaetskarten der Kantenstufe (kanten/kam_wahl.json, kanten/stabil).
  Probe Erker Schwabentor: 54 463 Punkte statt 13 041 aus dem Gesamtlauf; Bruestungskanten auf wenige cm am Handstand, 6 Konsolen gezaehlt.
  Bild (nur VORBAU, --bild 1): form_aus_wandbild.wandbild_fotos auf der Ebene (1 cm); fuer WAND gilt das feine Fassadenbild der Stufe 'fenster'.
SICHT JE BILDSTELLE (25.11.2026, tools/ebene_sicht.py, Arten --sicht_arten vorbau,seite): je Kamera des Satzes und Zelle 'sieht die Ebene' (Geometrie, --wolke nur Veto,
  Mehrbild-Konsistenz) -> Maske an den Hauptlauf-Sweep (--sicht), Wandbild aus dem besten SEHENDEN Einzelfoto (statt Median von 5 Teleaufnahmen ohne Sichtpruefung),
  Pruefbild <aus>/<id>/sicht.jpg + audit/ebene_sicht_<id>.jpg, e['sicht'] (anteil_unter_n_min = Tor-Wert, nicht_gesehen = Kaesten fuer den Fotoauftrag). OHNE_EBENEN_SICHT=1 = alter Weg.
KAMERAS JE ZONE (25.11.2026, zonen_satz): Kandidaten nach Geometrie (vor der Ebene, im Bild, Koerper-Verdeckung, Aufloesung) -> Vorlauf-Sweep -> Sicht am Foto
  (foto_uebereinstimmung) -> Hauptlauf nur mit sehenden Kameras; Sweep-Nachbarn vor der Ebene (--nb_seite) und nach Blickgeometrie (--nb_geo). OHNE_ZONEN_KAM=1 / --zonen_max 0 = alter Weg.
Ausgabe: <daten>/ebenen/ebenen.json (je Ebene id, fassade, o, d, n, w, zone, band, sweep.npz, punkte, bild) - Eingang fuer tools/ebenen_abweichung.py.
Aufruf: ebenen_bauplan.py <objekt.json> <fassade-ordner> <kanten-ordner> <aus-ordner> [--nur f00_wand,f00_vb0] [--maxpx 150000]
rc 0 = mindestens eine Ebene mit Punkten, rc 3 = keine.
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 03.12.2026 (Befund LZ1/KET37/KET38): OpenBLAS startet sonst 28 Faeden, die nach jedem
#   kleinen BLAS-Aufruf spinnen (freiraum_tor: CPU 731 -> 57 s, Wand 82 -> 72 s, JSON bitgleich) - die GPU-Wache sah "viele Kerne ohne GPU". Vor numpy setzen.
import sys, os, json, argparse, subprocess, time, numpy as np
EBENEN_VRAM_MB = 1000          # je Zone gleichzeitig: VRAM-Spitze bauplan_ebenen 1129a 861 MiB (Auslastungsproben) aufgerundet
EBENEN_RAM_MB = 3500           # je Zone: RAM-Spitze bauplan_ebenen 1129a 3426 MiB ueber Leerlauf (Auslastungsproben)

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)


def kipp(ne, u, z):
    """22.11.2026: Neigung der Wandebene im Kamerarahmen (fassade_tiefe 'wand_ebene', ohne Fusswert a) an (u, z); ohne Neigung 0."""
    if not ne: return 0.0 * np.asarray(u, float)
    return ne["b_u"] * (np.asarray(u, float) - ne["u_ref"]) + ne["c_z"] * (np.asarray(z, float) - ne["z_ref"])


def nur_passt(i, nur):
    """--nur: Komma-Liste aus Ids, jedes Glied darf auf '*' enden (27.11.2026, Stapel aller Waende in einem Lauf: 'f00_s*,f01_s*'; vorher nur EIN Muster fuer die ganze Liste)."""
    return any(i == p or (p.endswith("*") and i.startswith(p[:-1])) for p in nur.split(",") if p)


def wand_mitte(vj):
    """26.11.2026 (Schwabentor-1122 f02, Freiraum-Tor: Flanke 0,36 m zu weit aussen; Ursache: fassade_tiefe fand die Wand bei -0,40, aber 'nicht belastbar' (Wandanteil
    0,32 < 0,35) -> hier hart w = 0 -> das Fotokanten-Suchband (+-band ENTLANG DES STRAHLS, bei schraegem Blick nach oben senkrecht nur +-0,1..0,3 m) erreichte die Wand
    oberhalb z 9 nicht mehr: Sweep-Modus dort 0..+0,1, Wolke -0,34..-0,38).
    vorbauten_fNN.json (tools/fassade_tiefe.py) -> (w, neigung, w_such, w_quelle):
      belastbar                        -> w = wand_versatz_m, neigung = wand_ebene, w_such = w, w_quelle 'fassade_tiefe' (wie bisher)
      nicht belastbar, Wandtiefe echtes Minimum (wand_im_suchbereich, ungeneigt)
                                       -> w = 0 (KEINE uebernommene Wand), w_such = wand_versatz_m = nur MITTE des Fotokanten-Suchbands, w_quelle 'fassade_tiefe_schwach'
      sonst                            -> w = 0, w_such = 0, w_quelle 'lod2' (wie bisher)
    Ob die Wand verschoben wird, entscheidet erst tools/wandlage_fotokanten.py aus den Sweep-Punkten selbst (Hoehenbaender, Wolken-Veto)."""
    if vj.get("belastbar"):
        w = float(vj.get("wand_versatz_m", 0.0)); return w, vj.get("wand_ebene"), w, "fassade_tiefe"
    if vj.get("wand_im_suchbereich") is True and vj.get("wand_versatz_m") is not None and not vj.get("wand_ebene"):
        return 0.0, None, float(vj["wand_versatz_m"]), "fassade_tiefe_schwach"
    return 0.0, None, 0.0, "lod2"


def frontal_kameras(K, e, wahl, n_max=24, winkel=45.0, min_sicht=0.5, max_gsd=0.03, n_proben=600):
    """24.11.2026 (Befund 1122z f02/Ost: 1316 Fotokantenpunkte statt 13 501 an f00): die Kantenstufe waehlt 80 Kameras GLOBAL (12 Azimut-Sektoren um die Modellmitte,
    Abstand <= 80 m, Rang Sicht/sqrt(Abstand)). Fuer f02 lagen 49 SfM-Kameras frontal (< winkel Grad), sehen >= 50 % der Wand und hatten 1,2-6,6 cm/px - KEINE davon in
    kam_wahl; dort sahen die 17 'frontalen' die Wand nur schraeg/nah (je Ref 0-265 Punkte). Jetzt je WAND: Kameras aus kam.json (alle SfM-Kameras) vor der Wand, Blick auf die
    Wand (Winkel zur Normale < winkel), >= min_sicht der Wandflaeche im Bildfeld, Bodenaufloesung Abstand/f <= max_gsd m/px; die besten n_max (Aufloesung) zusaetzlich zu kam_wahl.
    Reine Kameraauswahl - Sweep, Tore und Guards bleiben unveraendert. Der Sweep zieht seine Referenzen ZUFAELLIG (--refs aus dem Kamerasatz): --refs waechst um die
    Zahl der ergaenzten Kameras, sonst fielen alte Referenzen heraus (Probe f02: 80 aus 90 -> 816 statt 1316 Punkte). -> Liste Dateinamen (ohne die schon gewaehlten)."""
    o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float); u0, u1, z0, z1 = e["zone"]; z0 = max(z0, 0.0)
    rg = np.random.default_rng(0); uu = rg.uniform(u0, u1, n_proben); zz = rg.uniform(z0, z1, n_proben); ww = float(e.get("w", 0.0))
    VF = np.c_[o[0] + uu * d[0] + ww * n[0], o[1] + uu * d[1] + ww * n[1], zz]; c = np.cos(np.radians(winkel)); out = []
    for f, k in K.items():
        if f in wahl or "C" not in k or "Rn" not in k: continue
        C = np.array(k["C"], float); R = np.array(k["Rn"], float); ab = float((C[:2] - o) @ n)
        bl = R[2, :2]; nb_ = float(np.linalg.norm(bl))
        if ab <= 1.0 or nb_ < 1e-6 or -(bl @ n) / nb_ < c: continue
        X = VF @ R.T + np.array(k["tn"], float); z = X[:, 2]; ok = z > 0.5
        if ok.sum() < min_sicht * n_proben: continue
        uc = k["f"] * X[ok, 0] / z[ok] + k["cx"]; vc = k["f"] * X[ok, 1] / z[ok] + k["cy"]
        sicht = float(((uc >= 0) & (uc < k["W"]) & (vc >= 0) & (vc < k["H"])).sum()) / n_proben; gsd = float(np.median(z[ok])) / float(k["f"])
        if sicht >= min_sicht and gsd <= max_gsd: out.append((gsd, f))
    out.sort(); return [f for _, f in out[:n_max]]


def zonen_kameras(K, e, n_max=60, n_min=8, winkel=85.0, min_sicht=0.1, min_px=300, n_proben=400, koerper=None, tol_verdeckt=0.3, vorrang=()):
    """25.11.2026 KAMERAWAHL JE ZONE (Befund Galerie 1122zd: Pfosten kurz, Vordach schief; f00_vb0 13 681 Kantenpunkte auf der Ebene statt ~27 000 in 1120).
    Ursache: die Ebene erbte die GLOBALE Wahl der Kantenstufe (80 Kameras, 12 Azimut-Sektoren, Rang Sicht des ganzen Messkoerpers / sqrt(Abstand)) plus bis zu 24
    'frontale' (Rang nur Bodenaufloesung -> ferne Teleaufnahmen zuerst). In der Wahl standen 1122 rund 40 Kameras HINTER der Ebene (Gegenseite des Turms, Durchfahrt):
    sie projizieren die Zone ins Bild (Turm dazwischen), stimmten im Sweep als Nachbarn 'keine Kante' (Uebereinstimmung mit den Frontkanten 0-2 %) und fuellten Plaetze.
    Jetzt je Zone aus ALLEN SfM-Kameras (kam.json): je Probepunkt der Zone (Ebene w) sichtbar = im Bild, Kamera VOR der Ebene mit Einfallswinkel zur Normale < winkel,
    nicht durch den Koerper verdeckt (optional Netz, Strahl trifft frueher als tol_verdeckt); Sicht = Anteil sichtbarer Proben; Aufloesung = Pixel ueber der
    Zonenbreite (>= min_px). Rang = Sicht * cos(Einfall) * Aufloesung (gekappt) / sqrt(Abstand); Kameras aus 'vorrang' (globale Wahl, Karten liegen schon vor),
    die die Zone sehen, stehen vorn - die uebrigen globalen fallen fuer diese Zone heraus. Die besten n_max; reichen die strengen Kriterien nicht fuer n_min, wird
    gelockert (Winkel 89 Grad, Sicht 0,03) und 'duenn' gemeldet. Der Einfallswinkel ist bewusst weit (85 Grad): nahe Steilblicke auf
    ein raeumliches Bauteil (Galerie: Pfosten, Streben, Holme) liefern die meisten Kanten; ob ein Foto die Zone WIRKLICH sieht, entscheidet danach foto_uebereinstimmung. Keine Fotonamen, nur Geometrie. -> (Liste Dateinamen, Info)"""
    o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float); u0, u1, z0, z1 = e["zone"]; z0 = max(z0, 0.0)
    rg = np.random.default_rng(0); uu = rg.uniform(u0, u1, n_proben); zz = rg.uniform(z0, z1, n_proben); ww = float(e.get("w", 0.0)) + kipp(e.get("neigung"), uu, zz)
    VF = np.c_[o[0] + uu * d[0] + ww * n[0], o[1] + uu * d[1] + ww * n[1], zz]; n3 = np.array([n[0], n[1], 0.0]) / max(float(np.linalg.norm(n[:2])), 1e-9)
    breite = max(u1 - u0, 0.1); stufen = ((winkel, min_sicht), (89.0, 0.03)); bew = []
    for f, k in K.items():
        if "C" not in k or "Rn" not in k: continue
        C = np.array(k["C"], float); R = np.array(k["Rn"], float); v = C[None] - VF; dist = np.linalg.norm(v, axis=1); cosi = (v @ n3) / np.maximum(dist, 1e-9)
        X = VF @ R.T + np.array(k["tn"], float); zc = X[:, 2]; ok = (zc > 0.5) & (dist > 1.0)
        uc = np.where(ok, k["f"] * X[:, 0] / np.maximum(zc, 0.5) + k["cx"], -1); vc = np.where(ok, k["f"] * X[:, 1] / np.maximum(zc, 0.5) + k["cy"], -1)
        im = ok & (uc >= 0) & (uc < k["W"]) & (vc >= 0) & (vc < k["H"])
        if not im.any() or cosi[im].max() < np.cos(np.radians(stufen[-1][0])): continue
        bew.append([f, C, im, cosi, zc, float(k["f"])])
    if koerper is not None and bew:                                              # Verdeckung durch den Koerper (Turm, Anbau): Strahl Kamera -> Probe trifft das Netz deutlich vor der Probe
        for b in bew:
            f, C, im, cosi, zc, fp = b; ix = np.flatnonzero(im & (cosi >= np.cos(np.radians(stufen[-1][0]))))
            if not len(ix): continue
            r = VF[ix] - C[None]; L = np.linalg.norm(r, axis=1); r = r / L[:, None]
            try: loc, ir, _ = koerper.ray.intersects_location(np.repeat(C[None], len(ix), 0), r, multiple_hits=False)
            except Exception: continue
            if len(ir): vd = np.linalg.norm(loc - C[None], axis=1) < L[ir] - tol_verdeckt; im[ix[ir[vd]]] = False
    out, info = [], dict(stufe="streng", kandidaten=len(bew))
    for si, (wk, ms) in enumerate(stufen):
        c_ = np.cos(np.radians(wk)); rang = []
        for f, C, im, cosi, zc, fp in bew:
            if f in out: continue
            s_ = im & (cosi >= c_); sicht = float(s_.mean())
            if sicht < ms: continue
            px = fp * breite / float(np.median(zc[s_]))                               # Pixel ueber der Zonenbreite
            if px < min_px * (0.5 if si else 1.0): continue
            rang.append((-sicht * float(np.median(cosi[s_])) * min(px, 4 * min_px) / max(float(np.median(zc[s_])), 3.0) ** 0.5, f))   # nah vor fern (Lagefehler, Fremdverdeckung wachsen mit dem Abstand)
        rang.sort(key=lambda x: (x[1] not in vorrang, x[0])); out += [f for _, f in rang[:n_max - len(out)]]
        if si == 0: info["streng"] = len(out)
        if len(out) >= n_min: break
        info["stufe"] = "gelockert"
    info["gewaehlt"] = len(out); info["duenn"] = len(out) < n_min; return out, info


def foto_uebereinstimmung(K, P, SD, hit=0.4, max_p=20000, dichte=None, herkunft=None):
    """25.11.2026 SICHT AM FOTO (Lehre L11: erst Sichtbarkeit pruefen, dann Plaetze vergeben): Anteil der Kantenpunkte P (Welt, aus einem Vorlauf-Sweep), die in Foto f
    auf einer stabilen Kante (Stabilkarte >= hit, 1 px Toleranz) liegen - nur Punkte im Bildfeld vor der Kamera. Verdeckte Fotos (Baum, Bahn, Nachbarhaus, Turm dazwischen),
    Gemaelde/abweichende Zustaende und schlecht orientierte Kameras zeigen ~Zufall (Kantendichte 0,05-0,07), sehende 0,5-0,95; nahe Steilblicke auf raeumliche Teile
    liegen tiefer (0,15-0,4: Silhouetten wandern mit dem Blick). -> {foto: Anteil} (-1 = < 200 Punkte im Bild); dichte (dict) bekommt je Foto die Zufallsrate (Kantenanteil der Karte).
    28.11.2026 herkunft (je Punkt der Name des Referenzfotos, aus dem Vorlauf-Sweep): ein Foto wird NUR an den Punkten der ANDEREN Referenzen gemessen - seine eigenen
    Referenzpunkte liegen per Bau auf seinen Kanten (Selbstbestaetigung, Tauschtest: Ergebnis darf nicht von der eigenen Vorlauf-Teilnahme abhaengen)."""
    import cv2, karten_cache as KC
    P = np.asarray(P, float); HK = None if herkunft is None else np.asarray(herkunft)
    if len(P) > max_p:
        ix = np.random.default_rng(0).choice(len(P), max_p, replace=False); P = P[ix]; HK = None if HK is None else HK[ix]
    out = {}
    for f, k in K.items():
        im = KC.lesen(os.path.join(SD, os.path.splitext(f)[0] + ".png"), 0)      # 10.12.2026 M2: dieselben Karten wie Vorlauf-/Hauptlauf-Sweep (Cache an im Prozess)
        if im is None: continue
        hm = cv2.dilate((im >= 255 * hit).astype(np.uint8), np.ones((3, 3), np.uint8)); sj = im.shape[1] / float(k["W"]); Pf = P if HK is None else P[HK != f]
        X = Pf @ np.array(k["Rn"], float).T + np.array(k["tn"], float); zc = X[:, 2]; ok = zc > 1.0
        x = X[ok, 0] / zc[ok]; y = X[ok, 1] / zc[ok]; k1 = float((k.get("params") or [0, 0, 0, 0.0])[3]) if len(k.get("params") or []) > 3 else 0.0; fq = 1 + k1 * (x * x + y * y)
        u = (k["f"] * x * fq + k["cx"]) * sj; v = (k["f"] * y * fq + k["cy"]) * sj; ii = (u >= 0) & (u < im.shape[1]) & (v >= 0) & (v < im.shape[0])
        out[f] = float(hm[v[ii].astype(int), u[ii].astype(int)].mean()) if ii.sum() >= 200 else -1.0
        if dichte is not None: dichte[f] = float(hm.mean())
    return out


def zonen_satz(K, e, vorrang, SD, vorlauf, karten=lambda z: z, n_max=100, n_min=8, treffer=0.12, koerper=None, nachfuellen=4):
    """25.11.2026 Kamerasatz einer Zone in vier Schritten (Lehre L11: Sichtbarkeit pruefen, BEVOR Plaetze vergeben werden):
    (1) zonen_kameras: Kandidaten nach Geometrie; (2) karten(): Stabilkarten (fehlende rechnen); (3) vorlauf(namen) -> Kantenpunkte (Sweep mit den Kandidaten);
    (4) foto_uebereinstimmung: nur Fotos, deren Kanten die Vorlaufpunkte zeigen (>= treffer und >= 2 x Zufallsrate), bleiben. -> (Liste | [] = globale Wahl, Info).
    28.11.2026 NACHFUELLEN (Befund Kette 1128g, f02_wand 50153 -> 22234 Kantenpunkte): Schritt (4) verwarf 55 der 100 Vorlauf-Kameras (ueberwiegend die nahen,
    geometrisch vorn stehenden Handyfotos vom 26.11., deren Kanten an f02 die Vorlaufpunkte nicht zeigen), die freien Plaetze blieben LEER -> Hauptlauf mit 45 Kameras.
    Jetzt werden freie Plaetze aus den naechsten Kandidaten der Geometrie-Rangfolge (bis nachfuellen x n_max) aufgefuellt; jede nachgerueckte Kamera muss dieselbe
    Sicht am Foto gegen die Vorlaufpunkte bestehen (je Kamera gemessen, kein Typ-Ausschluss, Schwelle unveraendert). nachfuellen <= 1 = alter Weg."""
    zl, zi = zonen_kameras(K, e, n_max=n_max * max(int(nachfuellen), 1), n_min=n_min, koerper=koerper, vorrang=vorrang)
    rest = zl[n_max:]; zk = karten(zl[:n_max]); zi["kandidaten_rang"] = len(zl); zi["gewaehlt"] = min(len(zl), n_max); zi["streng"] = min(zi.get("streng", 0), n_max)
    if len(zk) < 6: zi["hinweis"] = f"nur {len(zk)} Zonenkameras - globale Wahl"; return [], zi
    P0 = vorlauf(zk); HK0 = None
    if isinstance(P0, tuple): P0, HK0 = P0                                         # (Punkte, Referenzfoto je Punkt) -> Messung ohne Selbstbestaetigung
    zi["vorlauf_punkte"] = int(len(P0))
    if len(P0) < 200: zi["hinweis"] = "Vorlauf ohne Punkte - Satz nur nach Geometrie"; return zk, zi
    dz = {}; ue = foto_uebereinstimmung({f: K[f] for f in zk}, P0, SD, dichte=dz, herkunft=HK0); sw = {f: max(treffer, 2.0 * dz.get(f, 0.0)) for f in zk}
    zi["treffer"] = {f: round(ue.get(f, -1.0), 3) for f in zk}; gut = [f for f in zk if ue.get(f, 0.0) >= sw[f]]
    zi["sehend"] = len(gut); zi["verworfen_verdeckt"] = sum(0 <= ue.get(f, -1.0) < sw[f] for f in zk)
    n_dazu = n_gepr = 0
    while len(gut) < n_max and rest:                                             # freie Plaetze: naechste Kandidaten (Rangfolge), gleiche Pruefung gegen P0
        b = rest[:max(n_max - len(gut), 10)]; rest = rest[len(b):]; b = karten(b); n_gepr += len(b)
        dzb = {}; ueb = foto_uebereinstimmung({f: K[f] for f in b}, P0, SD, dichte=dzb, herkunft=HK0)
        for f in b:
            zi["treffer"][f] = round(ueb.get(f, -1.0), 3)
            if len(gut) < n_max and ueb.get(f, 0.0) >= max(treffer, 2.0 * dzb.get(f, 0.0)): gut.append(f); n_dazu += 1
    if n_gepr: zi["nachgeprueft"] = n_gepr; zi["nachgefuellt"] = n_dazu; zi["sehend"] = len(gut)
    if len(gut) >= 6: return gut, zi
    zi["hinweis"] = f"nur {len(gut)} Kameras mit Fotobeleg - Satz nur nach Geometrie"; return zk, zi



_SD_SPERRE = __import__("threading").Lock()


def breite_aus_umgebung(n, env=None):
    """29.11.2026 (Lauf 1129a: bauplan_ebenen 613 s, 7 Zonen nacheinander 26+21+183+23+93+99+159 s, im Mittel 7,1 Kerne, VRAM-Spitze 861 MiB, RAM-Spitze 3,4 GB):
    Schalter RCPARK_EBENEN_BREITE=k (Standard 1 = alter Weg, nacheinander in Reihenfolge). k > 1: hoechstens k Zonen gleichzeitig, begrenzt durch die Buchung:
    VRAM RCPARK_GPU_MB // EBENEN_VRAM_MB, RAM (RCPARK_RAM_MB - 1500) // EBENEN_RAM_MB (Spitzen aus 1129a, ANNAHME bis ein Lauf je Zone misst)."""
    env = os.environ if env is None else env
    try: k = int(env.get("RCPARK_EBENEN_BREITE") or 1)
    except ValueError: k = 1
    if k <= 1: return 1
    g = int(env.get("RCPARK_GPU_MB") or 0); r = int(env.get("RCPARK_RAM_MB") or 0)
    gr = g // EBENEN_VRAM_MB if g > 0 else 1; rr = (r - 1500) // EBENEN_RAM_MB if r > 0 else 1
    b = max(1, min(k, n, gr, rr))
    if b < k: print(f"WARNUNG EBENEN-BREITE: {k} gewuenscht, {b} moeglich (Buchung RCPARK_GPU_MB={g}, RCPARK_RAM_MB={r}; je Zone {EBENEN_VRAM_MB} MiB VRAM / {EBENEN_RAM_MB} MiB RAM)", flush=True)
    return b


SWEEP = os.path.join(HIER, "kanten_tiefe_sweep_flaeche.py")
KARTEN_CACHE_MB = int(os.environ.get("RCPARK_KARTEN_CACHE_MB", "1000"))   # 10.12.2026 M2: Stabilkarte 3,3 MB + Rohmaske 2 MB je Foto -> ~190 Fotos = Kamerasatz einer Zone mit Nachfuellen; 0 = aus


def sweep_starten(args, breite=1):
    """10.12.2026 (M2 Laufzeit, Kurzkette 10.12.: bauplan_ebenen 141 s auf dem kritischen Pfad, 14 Sweep-Unterprozesse mit je Python-Start + torch/cv2/trimesh-Import +
    CUDA-Kontext): Kanten-Sweep IM PROZESS (tools/skript_im_prozess.py, Skript unveraendert, Ergebnis bitgleich - Test tools/test_skript_im_prozess.py).
    Nur bei breite 1 (Zonen nacheinander); mit Faeden (RCPARK_EBENEN_BREITE > 1) Unterprozess wie bisher, weil sys.argv/stdout prozessweit sind.
    RCPARK_SKRIPT_IM_PROZESS=0 = alter Weg. Rueckgabe CompletedProcess (returncode, stdout, stderr)."""
    import skript_im_prozess as SIP
    return SIP.lauf(SWEEP, args, im_prozess=(breite <= 1 and SIP.im_prozess_an()))


def zonen_laufen(E, zone, breite):
    """Jede Zone e in E mit zone(e) rechnen. breite 1 = nacheinander in Reihenfolge (alter Weg). Sonst Faeden, Start in Reihenfolge; jede Zone schreibt nur in ihr e
    und ihren Ordner <aus>/<id>/ (sweep.npz, kam_*.json, sicht.npz, bild.png), geteilt ist nur der Stabilkarten-Ordner (_SD_SPERRE). Ausnahme einer Zone wird
    nach dem Ende aller weitergereicht (wie vorher: Abbruch)."""
    if breite <= 1:
        for e in E: zone(e)
        return
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=breite) as ex: fu = [ex.submit(zone, e) for e in E]
    for f in fu: f.result()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("fassade"); ap.add_argument("kanten"); ap.add_argument("aus")
    ap.add_argument("--min_m2", type=float, default=40.0); ap.add_argument("--maxpx", type=int, default=150000); ap.add_argument("--refs", type=int, default=80); ap.add_argument("--nur", default="")
    ap.add_argument("--bild", type=int, default=1); ap.add_argument("--stapel", nargs=3, type=float, help="w0 w1 schritt (m gegen die Wandebene): Schichtstapel je Wand"); ap.add_argument("--seiten", type=int, default=1, help="1 = je Vorbau auch die zwei Seitenebenen (senkrecht zur Wand)")
    ap.add_argument("--kam_ergaenzen", type=int, default=24, help="24.11.2026: je WAND bis zu N frontale SfM-Kameras aus kanten/kam.json zu kam_wahl (frontal_kameras); 0 = alter Weg")
    ap.add_argument("--nb_seite", type=float, default=float(os.environ.get("EBENEN_NB_SEITE", "0.26")), help="25.11.2026: Nachbarfotos des Sweeps nur VOR der Ebene (cos Blick-Normale >= Wert, 0.26 = 75 Grad); 0 = alter Weg")
    ap.add_argument("--nb_geo", type=float, default=float(os.environ.get("EBENEN_NB_GEO", "15")), help="25.11.2026: Nachbarwahl des Sweeps nach Blickgeometrie (Schnittwinkel nahe W Grad, Abstand 0,5-2 x); 0 = 'weitester zuerst'")
    ap.add_argument("--zonen_max", type=int, default=100, help="25.11.2026: Kamerasatz JE ZONE (zonen_kameras), hoechstens N; 0 = alter Weg (globale kam_wahl)")
    ap.add_argument("--zonen_treffer", type=float, default=0.12, help="Sicht am Foto: Mindestanteil der Vorlauf-Kantenpunkte auf einer Kante des Fotos (und >= 2 x Zufallsrate der Karte); verdeckt/Gegenseite 0-0,1, sehend 0,15-0,95")
    ap.add_argument("--zonen_min", type=int, default=8, help="Mindestzahl guter Frontkameras je Zone (sonst gelockert + 'duenn')")
    ap.add_argument("--zonen_nachfuellen", type=int, default=1 if os.environ.get("OHNE_ZONEN_NACHFUELLEN") == "1" else 4, help="28.11.2026: von der Sicht am Foto verworfene Plaetze aus den naechsten Kandidaten der Rangfolge (bis N x zonen_max) nachfuellen, gleiche Pruefung; 1 oder OHNE_ZONEN_NACHFUELLEN=1 = alter Weg")
    ap.add_argument("--koerper", default="", help="Verdeckungsnetz (Standard <kanten>/messkoerper.stl in Objekt-STL-Einheit; '-' = ohne)"); ap.add_argument("--koerper_m", action="store_true", help="Verdeckungsnetz schon in Metern")
    ap.add_argument("--bilder", default="", help="Fotoordner der Kantenstufe (Stabilkarten fuer ergaenzte Kameras); Standard <kanten>/../fotos")
    ap.add_argument("--wolke", default="", help="25.11.2026: Wolke (N x 3, .npy, Kamerarahmen) NUR als Veto der Sicht je Bildstelle (tools/ebene_sicht.py); leer = ohne Wolken-Veto")
    ap.add_argument("--sicht_arten", default=os.environ.get("EBENEN_SICHT_ARTEN", "vorbau,seite"), help="25.11.2026: Ebenenarten mit Sicht je Bildstelle (Maske fuer Sweep + Wandbild); leer oder OHNE_EBENEN_SICHT=1 = alter Weg"); a = ap.parse_args()
    import trimesh
    od = os.path.dirname(os.path.abspath(a.objekt)); FA = json.load(open(os.path.join(a.fassade, "fassaden.json")))["fassaden"]; os.makedirs(a.aus, exist_ok=True)
    KW, SD = os.path.join(a.kanten, "kam_wahl.json"), os.path.join(a.kanten, "stabil")
    if not (os.path.exists(KW) and os.path.isdir(SD)): print("Kantenstufe fehlt (kam_wahl.json / stabil) - erst Stufe 'kanten'"); return 3
    KWAHL = json.load(open(KW)); KJ_ = os.path.join(a.kanten, "kam.json"); KALLE = json.load(open(KJ_)) if a.kam_ergaenzen > 0 and os.path.exists(KJ_) else {}
    BILDER = a.bilder or next((q_ for q_ in (os.path.join(a.kanten, "zusatz", "bilder"), os.path.join(os.path.dirname(os.path.abspath(a.kanten)), "fotos")) if os.path.isdir(q_)), "")      # 28.11.2026: kanten/zusatz/bilder = Sammelordner + Zusatzfotos (gesamtkette.kanten_mit_zusatz)
    ZONEN = os.environ.get("OHNE_ZONEN_KAM") != "1" and a.zonen_max > 0; KOERPER = None
    if not os.path.isdir(BILDER) and not ZONEN: KALLE = {}
    if ZONEN and a.koerper != "-":                                               # Verdeckungsnetz: Messkoerper der Kantenstufe (mm wie das Objekt-STL), sonst ohne Verdeckungstest
        mk_ = a.koerper or os.path.join(a.kanten, "messkoerper.stl")
        if os.path.exists(mk_):
            try: KOERPER = trimesh.load(mk_, force="mesh"); KOERPER.apply_scale(float(json.load(open(a.objekt)).get("stl_massstab", 87)) / 1000.0 if not a.koerper_m else 1.0)
            except Exception as x_: print(f"Verdeckungsnetz {mk_} nicht lesbar ({str(x_)[:80]}) - ohne Verdeckungstest", flush=True); KOERPER = None
    E = []
    for i, F in enumerate(FA):
        vj = os.path.join(a.fassade, f"vorbauten_f{i:02d}.json"); vj_ = json.load(open(vj)) if os.path.exists(vj) else {}
        ww, ne, w_such, w_quelle = wand_mitte(vj_)
        if F.get("flaeche_m2", 0) >= a.min_m2 and len(F.get("fotos") or {}) >= 6:
            E.append(dict(id=f"f{i:02d}_wand", art="wand", fassade=F.get("id", f"f{i:02d}"), o=F["o"], d=F["d"], n=F["n"], w=round(ww, 3), neigung=ne, zone=[F["u"][0], F["u"][1], F["z"][0], F["z"][1]], band=0.5,
                          w_such=round(w_such, 3), w_quelle=w_quelle))
    vp = os.path.join(od, "audit", "vorbauten_auto.json")
    if os.path.exists(vp):
        for F in json.load(open(vp)).get("fassaden", []):
            for k, g in enumerate(F["gruppen"]):
                E.append(dict(id=f"f{F['nr']:02d}_vb{k}", art="vorbau", fassade=F["id"], o=F["o"], d=F["d"], n=F["n"], w=round(float(F.get("w_wand", 0.0)) + float(g["koerper"]["w_median"]), 3),
                              w_wand=round(float(F.get("w_wand", 0.0)), 3), neigung=F.get("wand_ebene"), zone=[g["u0"] - 0.6, g["u1"] + 0.6, g["z0"] - 1.6, g["z1"] + 1.0], band=0.8))
    # 21.11.2026 (Nutzer: "Ebenen in alle Richtungen, nicht nur in der Frontansicht, sondern von der Seite auch"): je Vorbau zwei SEITENEBENEN (senkrecht zur Wand, an den Enden des
    # Vorbaus). In-Ebenen-Achse u' = Tiefe ab der Fassadenebene (Richtung n), Normale = -d (links) / +d (rechts). Dort stehen Ausladung, Strebenschraege und Dachprofil als Kanten.
    if os.path.exists(vp) and a.seiten:
        for F in json.load(open(vp)).get("fassaden", []):
            o_ = np.array(F["o"], float); d_ = np.array(F["d"], float); n_ = np.array(F["n"], float); ww_ = float(F.get("w_wand", 0.0))
            for k, g in enumerate(F["gruppen"]):
                Kb = (g.get("kanten_mass") or {}).get("kasten") or g["koerper"]; aus_ = float((g.get("kanten_mass") or {}).get("ausladung") or g["koerper"]["w_median"])
                ww_ = float(F.get("w_wand", 0.0)) + float(kipp(F.get("wand_ebene"), 0.5 * (g["u0"] + g["u1"]), 0.5 * (g["z0"] + g["z1"])))      # oertliche Wand bei geneigter Wandebene
                for nm, ue, vz in (("li", Kb["u0"], -1.0), ("re", Kb["u1"], 1.0)):
                    E.append(dict(id=f"f{F['nr']:02d}_vb{k}_{nm}", art="seite", fassade=F["id"], o=[float(x) for x in (o_ + ue * d_)], d=[float(x) for x in n_], n=[float(x) for x in (vz * d_)], w=0.0, w_wand=round(ww_, 3),
                                  zone=[ww_ - 0.4, ww_ + aus_ + 1.6, g["z0"] - 2.2, g["z1"] + 1.5], band=0.5, u_kante=round(float(ue), 2)))
    # 21.11.2026 (Nutzer: "geht auf der GPU sehr schnell ... auf ganz vielen, aus allen Winkeln machen"): SCHICHTSTAPEL je Wand - parallele duenne Ebenen (--stapel w0 w1 schritt,
    # Band = halber Schritt). Im duennen Band ist die Tiefe je Kantenpixel eindeutig (der breite Sweep verwirft mehrdeutige Pixel) -> mehr Punkte; Gegenprobe der Scheintreffer mit der Wolke.
    if a.stapel:
        w0s, w1s, ds = a.stapel
        for e_ in [e_ for e_ in E if e_["art"] == "wand"]:
            for j, wj in enumerate(np.arange(w0s, w1s + 1e-6, ds)):
                E.append(dict(id=f"{e_['id'][:3]}_s{j:02d}", art="schicht", fassade=e_["fassade"], o=e_["o"], d=e_["d"], n=e_["n"], w=round(e_["w"] + float(wj), 3), w_wand=e_["w"], neigung=e_.get("neigung"), zone=e_["zone"], band=round(ds / 2, 3)))
    if a.nur: E = [e for e in E if nur_passt(e["id"], a.nur)]
    PY = sys.executable; n_ok = 0; BREITE = breite_aus_umgebung(len(E)); import skript_im_prozess as SIP, karten_cache as KC
    if BREITE <= 1 and SIP.im_prozess_an(): KC.groesse_mb(KARTEN_CACHE_MB)      # 10.12.2026 M2: Sweeps im Prozess teilen die Kartenlesungen (Zone: Vorlauf, Sicht am Foto, Hauptlauf)
    SICHT_ARTEN = set() if os.environ.get("OHNE_EBENEN_SICHT") == "1" else {x for x in a.sicht_arten.split(",") if x}; WOLKE = None
    if SICHT_ARTEN and a.wolke and os.path.exists(a.wolke):
        try: WOLKE = np.load(a.wolke, mmap_mode="r")[:, :3].astype(np.float32)
        except Exception as x_: print(f"Wolke {a.wolke} nicht lesbar ({str(x_)[:80]}) - Sicht ohne Wolken-Veto", flush=True)
    def zone(e):                                                         # 29.11.2026: Rumpf der alten Zonenschleife unveraendert (RCPARK_EBENEN_BREITE, s. unten)
        t0 = time.time(); ed = os.path.join(a.aus, e["id"]); os.makedirs(ed, exist_ok=True); o = np.array(e["o"]); d = np.array(e["d"]); n = np.array(e["n"]); u0, u1, z0, z1 = e["zone"]; z0 = max(z0, 0.0)
        ne = e.get("neigung"); ws_ = float(e.get("w_such", e["w"]))      # Suchmitte des Sweeps (= w ausser bei 'fassade_tiefe_schwach', s. wand_mitte)
        P = lambda u, z: [o[0] + u * d[0] + (ws_ + kipp(ne, u, z)) * n[0], o[1] + u * d[1] + (ws_ + kipp(ne, u, z)) * n[1], z]      # geneigte Ebene: 4 Ecken bleiben eben
        V = np.array([P(u0, z0), P(u1, z0), P(u1, z1), P(u0, z1)]); stl = os.path.join(ed, "ebene.stl"); trimesh.Trimesh(V, [[0, 1, 2], [0, 2, 3]]).export(stl)
        box = ",".join(f"{x:.2f}" for x in np.r_[V.min(0) - e["band"] - 1.0, V.max(0) + e["band"] + 1.0]); sw = os.path.join(ed, "sweep.npz")
        kw_e = KW; plus = []
        def sweep_lauf(kw_, n_refs, extra):
            if os.path.exists(sw): os.remove(sw)
            return sweep_starten([kw_, SD, sw, "--flaeche", stl, "--flaeche_skala", "1.0", "--box3", box, "--band", str(e["band"]), "--ziel_auto",
                                  "--nbdist", "80", "--refs", str(n_refs)] + extra + (["--nb_seite", str(a.nb_seite)] if a.nb_seite > 0 else []) + (["--nb_geo", str(a.nb_geo)] if a.nb_geo > 0 else []) + ["--nb", "12", "--maxpx", str(a.maxpx)], BREITE)
        def karten(namen):                                                       # fehlende Stabilkarten (vorhandene bleiben); -> Namen MIT Karte
            fehlt = [f for f in namen if not os.path.exists(os.path.join(SD, os.path.splitext(f)[0] + ".png"))]
            if fehlt and os.path.isdir(BILDER):
                kp = os.path.join(ed, "kam_plus.json"); json.dump({f: KALLE[f] for f in fehlt}, open(kp, "w"))
                rs = _stabil(kp)
                if rs.returncode != 0: e["stabil_fehler"] = (rs.stderr.strip().splitlines() or ["?"])[-1][:200]
            return [f for f in namen if os.path.exists(os.path.join(SD, os.path.splitext(f)[0] + ".png"))]
        # 25.11.2026 KAMERAWAHL JE ZONE: (1) zonen_kameras = Kandidaten aus ALLEN SfM-Kameras nach Geometrie (vor der Ebene, Einfall, Sicht, Aufloesung, Koerper-Verdeckung);
        # (2) Vorlauf-Sweep mit den besten zonen_max; (3) SICHT AM FOTO: jede Kandidatenkamera muss die Vorlauf-Kantenpunkte auf ihren eigenen Kanten zeigen
        # (foto_uebereinstimmung >= --zonen_treffer) - verdeckte (Baum, Bahn, Nachbarhaus, Gemaelde statt Foto) oder schlecht orientierte Fotos fuellen keine Plaetze;
        # (4) Hauptlauf nur mit den sehenden Kameras. OHNE_ZONEN_KAM=1 = Weg vom 24.11. (globale kam_wahl + frontale Ergaenzung).
        if ZONEN and KALLE:
            def vorlauf_(namen):
                kv = os.path.join(ed, "kam_zone_vorlauf.json"); json.dump({f: KALLE[f] for f in namen}, open(kv, "w")); sweep_lauf(kv, len(namen), ["--nb_rel", "1.3"])
                if not os.path.exists(sw): return np.zeros((0, 3))
                S_ = np.load(sw); return (S_["P"].astype(float), np.asarray(S_["fotos"])[S_["ref"]]) if "ref" in S_.files and "fotos" in S_.files else S_["P"].astype(float)
            zk, zi = zonen_satz(KALLE, e, set(KWAHL), SD, vorlauf_, karten=karten, n_max=a.zonen_max, n_min=a.zonen_min, treffer=a.zonen_treffer, koerper=KOERPER, nachfuellen=a.zonen_nachfuellen); e["zonen_kameras"] = zi
            if zk:
                kw_e = os.path.join(ed, "kam_zone.json"); json.dump({f: KALLE[f] for f in zk}, open(kw_e, "w")); e["kameras_zone"] = len(zk); e["kameras_aus_wahl"] = sum(f in KWAHL for f in zk)
        # 24.11.2026 (Rueckfall Treppenkloetze 1122z-zc): auch die VORBAU-Ebene bekommt frontale Zusatzkameras - f00_vb0 hatte 3375 statt 13 116 Kantenpunkte,
        # die Galerie-Fotos (IMG_..._1131xx, frontal, nah) standen nicht in kam_wahl -> Holm/Unterkante luechig, kein Kantenkasten. OHNE_VORBAU_KAM=1 = alter Weg.
        # 27.11.2026 (K7): Schichten des Stapels bekommen dieselben frontalen Kameras wie ihre Wand (sonst f02-Befund 24.11.: Schichten fast leer -> keine Spitze)
        # 28.11.2026 Integration: Bedingung aus integ-1122zm (nur ohne Zonen-Kamerawahl, BILDER vorhanden) + K7-Schicht von main zusammengefuehrt
        if kw_e == KW and (e["art"] in ("wand", "schicht") or (e["art"] == "vorbau" and os.environ.get("OHNE_VORBAU_KAM") != "1")) and a.kam_ergaenzen > 0 and KALLE and os.path.isdir(BILDER):
            plus = frontal_kameras(KALLE, e, KWAHL, n_max=a.kam_ergaenzen)
            if plus:
                kw_e = os.path.join(ed, "kam_wand.json"); json.dump({**KWAHL, **{f: KALLE[f] for f in plus}}, open(kw_e, "w")); kp = os.path.join(ed, "kam_plus.json"); json.dump({f: KALLE[f] for f in plus}, open(kp, "w"))
                rs = _stabil(kp)      # nur fehlende Karten (vorhandene bleiben)
                e["kameras_ergaenzt"] = sum(os.path.exists(os.path.join(SD, os.path.splitext(f)[0] + ".png")) for f in plus)
                if rs.returncode != 0: e["stabil_fehler"] = (rs.stderr.strip().splitlines() or ["?"])[-1][:200]
        # 25.11.2026 SICHT JE BILDSTELLE (tools/ebene_sicht.py; Befund 1122ze f00_vb0: Nachbarhaus im rechten Drittel von Wandbild und Sweep): je Kamera des Satzes und
        # Ebenenzelle 'sieht die Ebene' (Geometrie, Wolke nur als Veto, Mehrbild-Konsistenz) -> Maske an den Hauptlauf (--sicht), Wandbild aus dem besten sehenden Einzelfoto,
        # Pruefbild audit/ebene_sicht_<id>.jpg, Tor-Wert e['sicht']['anteil_unter_n_min'] (Zeile im Kettenergebnis). OHNE_EBENEN_SICHT=1 = alter Weg.
        RS = None; extra_s = []
        if e["art"] in SICHT_ARTEN and os.path.isdir(BILDER):
            try:
                import ebene_sicht as ES; KS_ = json.load(open(kw_e)); fp_ = lambda nm: os.path.join(BILDER, nm)
                RS = ES.sicht_ebene(KS_, list(KS_), fp_, e, wolke=WOLKE, log=lambda t_: print(t_, flush=True))
                if RS is not None:
                    sp_ = os.path.join(ed, "sicht.npz"); ES.speichern(sp_, e, RS); extra_s = ["--sicht", sp_]
                    e["sicht"] = dict(RS["info"], datei=sp_, wolke_veto=WOLKE is not None, nicht_gesehen=ES.nicht_gesehen_stellen(RS, e)[:12],
                                     faelle=dict(sorted(RS["faelle"].items(), key=lambda x: -(x[1]["veto_verdecker"] + x[1]["ausreisser"] + x[1]["kein_konsens"] + x[1]["ausgeschlossen"]))[:15]))
            except Exception as x_: e["sicht_fehler"] = f"{type(x_).__name__}: {str(x_)[:160]}"; RS = None; extra_s = []; print(f"{e['id']}: SICHT JE BILDSTELLE FEHLER {e['sicht_fehler']} - Sweep ohne Maske", flush=True)
        r = sweep_lauf(kw_e, a.refs if kw_e == KW else (len(json.load(open(kw_e))) if e.get("kameras_zone") else a.refs + len(plus)), (["--nb_rel", "1.3"] if kw_e != KW else []) + extra_s)
        e["punkte"] = int(len(np.load(sw)["P"])) if os.path.exists(sw) else 0; e["sweep"] = sw if e["punkte"] else None; e["sekunden"] = round(time.time() - t0)
        if r.returncode != 0 or not e["punkte"]: e["fehler"] = (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or ["?"])[-1][:200]
        if e["punkte"]:
            Pp = np.load(sw)["P"].astype(float); w_ = (Pp[:, :2] - o) @ n - e["w"] - kipp(ne, (Pp[:, :2] - o) @ d, Pp[:, 2]); e["auf_ebene_anteil"] = round(float((np.abs(w_) < 0.15).mean()), 3)
        if RS is not None and a.bild and e["punkte"]:                                   # Wandbild aus dem besten SEHENDEN Einzelfoto je Stelle, nicht gesehen = leer + Pruefbild
            try:
                import cv2
                img, _, ben_ = ES.wandbild(KS_, RS, fp_, e); e["bild"] = os.path.join(ed, "bild.png"); cv2.imwrite(e["bild"], img); e["sicht"]["wandbild_fotos"] = ben_[:12]
                pb_ = os.path.join(ed, "sicht.jpg"); ES.pruefbild(pb_, img, RS, e["id"]); e["sicht"]["pruefbild"] = pb_
                if os.path.isdir(os.path.join(od, "audit")): import shutil; shutil.copyfile(pb_, os.path.join(od, "audit", f"ebene_sicht_{e['id']}.jpg"))
            except Exception as x_: e["bild_fehler"] = str(x_)[:160]
        elif e["art"] == "vorbau" and a.bild and e["punkte"]:
            try:
                import cv2
                from form_aus_wandbild import wandbild_fotos, _ebene
                A_, T_, N_ = _ebene(o, o + d, o + n); img, _, _ = wandbild_fotos(a.objekt, A_, T_, N_, (u0, u1, z0, z1), 0.01, w=e["w"] + float(kipp(ne, 0.5 * (u0 + u1), 0.5 * (z0 + z1))), k=5)
                if img is not None: e["bild"] = os.path.join(ed, "bild.png"); cv2.imwrite(e["bild"], img)
            except Exception as x_: e["bild_fehler"] = str(x_)[:160]
        print(f"{e['id']}: Ebene w {e['w']:+.2f} m" + (f" (Suchmitte {e['w_such']:+.2f} m aus {e['w_quelle']})" if e.get("w_such") is not None and e["w_such"] != e["w"] else "") + f", Zone u {u0:.1f}..{u1:.1f} z {z0:.1f}..{z1:.1f}, Band {e['band']} m -> {e['punkte']} Kantenpunkte"
              + (f", {e.get('auf_ebene_anteil', 0) * 100:.0f} % auf der Ebene (+-15 cm)" if e["punkte"] else f"  FEHLER: {e.get('fehler')}")
              + (f", +{e['kameras_ergaenzt']} frontale Kameras" if e.get("kameras_ergaenzt") else "") + (f", {e['kameras_zone']} Zonenkameras ({e['kameras_aus_wahl']} aus kam_wahl, {e['zonen_kameras']['stufe']})" if e.get("kameras_zone") else "")
              + (f", NICHT GESEHEN {e['sicht']['anteil_unter_n_min'] * 100:.0f} % (< {e['sicht']['n_min']} sehende Kameras)" if e.get("sicht") else "") + f" ({e['sekunden']} s)", flush=True)
    def _stabil(kp):                                                     # Stabilkarten in den GETEILTEN Ordner SD: nie zwei Zonen gleichzeitig (gleiche Karte, nicht atomar)
        with _SD_SPERRE: return subprocess.run([PY, "-I", os.path.join(HIER, "stabil_alle.py"), kp, BILDER, SD], capture_output=True, text=True)
    zonen_laufen(E, zone, BREITE)
    n_ok = sum(1 for e in E if e.get("punkte"))
    json.dump(dict(quelle="tools/ebenen_bauplan.py", ebenen=E), open(os.path.join(a.aus, "ebenen.json"), "w"), indent=1)
    print(f"-> {os.path.join(a.aus, 'ebenen.json')}: {n_ok} von {len(E)} Ebenen mit Kantenpunkten (Sweeps {'im Prozess' if BREITE <= 1 and SIP.im_prozess_an() else 'als Unterprozess'}, Karten-Cache {KC.stand()})")
    return 0 if n_ok else 3


if __name__ == "__main__": sys.exit(main())
