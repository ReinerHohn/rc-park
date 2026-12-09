#!/usr/bin/env python3
"""fassade_ortho.py - Fassaden-Orthobilder (Meterraster) aus ALLEN kalibrierten Fotos, vollautomatisch (Qualitaetsstufe 3, 2026-11-04).

Je Fassade (koplanare LoD2-WallSurface-Stuecke, gleiche Normale/Ebene) ein (u, z)-Raster mit `--zelle` m: jede Zelle = Punkt auf der Wandebene,
in jedes Foto mit K-Datei (buendel_tor ok) projiziert (Lochkamera + k1 wie COLMAP SIMPLE_RADIAL), sichtbar nur wenn der erste Strahltreffer
gegen das aktuelle Modell (STL der Stufe) innerhalb `--tol` vor/hinter der Zelle liegt (Strahlen: Embree auf der CPU; Zellrechnung ab --gpu-ab Zellen auf der GPU,
hoechstens --gpu-mb MiB, bei Speicherfehler mit Meldung auf der CPU weiter - 17.11.2026).
Guete je Foto und Zelle = cos(Blickwinkel) / (Meter je Pixel); Zellen mit Bodenaufloesung > `--max-mpp` oder Blickwinkel > 70 Grad fallen weg.
Fusion: gewichteter Median je Kanal ueber die Fotos (Verdecker wie Baeume/Menschen sind nicht im Modell -> der Median ueberstimmt sie, wenn
genug Fotos die Zelle sehen); dazu Anzahl Fotos je Zelle (Abdeckung) als eigenes Bild.

Ausgabe in --aus: ortho_<id>.png (fusioniert), abdeckung_<id>.png, ortho_<id>_einzeln/<foto>.png (nur mit --einzeln), fassaden.json
(je Fassade: Wandlinie a,b (Modell-xy), Normale nach aussen, u/z-Bereich, Zelle, Fotos mit Zellenzahl/Guete).

  /media/oem/scan/venv-seg/bin/python -I tools/fassade_ortho.py modelle/kaufhaus_null4/objekt.json --stl <modell.stl> --aus DIR [--zelle 0.05]
Weitere Argumente: --tol 0.10, --max-winkel 70, --fotos <a,b,..>, --max-fotos 40, --waende-stl, --ohne-gpu, --gpu-mb 2600, --einzeln.
06.12.2026 ABW106 (Ost f02/Nord f03 obere Baender fast ohne Einzelorthos, Gesims je Foto z 27,0-27,6, Nachbardach auf der Wand): (1) Kamerawahl je Hoehenband
(tools/kamera_baender.py, Obermenge der globalen --max-fotos-Wahl; RCPARK_KAMERA_BAENDER=aus), (2) Messflaeche eben mit ANZUG w(z) aus den Hoehenbaendern der eigenen
Fotokanten (Korrektur 'messflaeche_anzug' von tools/wandlage_fotokanten.py; RCPARK_MESSFLAECHE_ANZUG=aus), (3) Verdecker-Saum ueber LoD2-Nachbardaechern
(verdecker_saum, Kamine) - gemessen schaedlich, STANDARD AUS, nur RCPARK_VERDECKER_SAUM=an|<m>; (4) Aufloesungsgrenze je Hoehenband (kamera_baender.band_grenzen). Test tools/test_kamera_baender.py.
Umgebung: cv2/trimesh/torch -> venv-seg (s.o.) oder `tools/py tools/fassade_ortho.py ...`. Exit 0 = fertig; Abbruch mit Text (z. B. zentrierung huelle).

--messflaeche eben (22.11.2026, KREISFALL: Einzelfoto-Orthos auf dem STL des VORIGEN Kettenlaufs - dessen Oeffnungen/Relief waren Naehte, an denen Kanten in jedem
Foto klebten; das Tor-Mass wechselte je Lauf zwischen 4,3 und 5,2 m): Projektionsflaeche UND Verdecker = modellfreier Messkoerper (messkoerper(): LoD2-Fassaden flach in
der Wandebene aus Fotokanten, wandversatz(), sonst LoD2; Dach/Boden aus LoD2), kein --stl noetig (Lauf von null). Fuer alle MESSUNGEN Pflicht (Kette: fenster_ortho,
fenster_ortho_fein); --messflaeche modell (Standard) = alter Weg fuer Anzeige-/Sichtbilder (z. B. Innenwaende durch gebaute Oeffnungen, Stufe bauplan_innen_ortho).
--nur-messkoerper DATEI.stl schreibt nur den Messkoerper (STL in mm wie das Objekt-STL) fuer andere Stufen (Kette: mono).
"""
import os, sys, json, glob, math, argparse, time
import numpy as np, cv2, trimesh
from concurrent.futures import ThreadPoolExecutor
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); sys.path.insert(0, TOOLS)
import fehlteile_finden as FF
import wandbild_daten as WD


def lod2_eigen(obj):
    """Alle LoD2-Flaechen des eigenen Gebaeudes im Modellrahmen: [(typ, P (k, 3))], Ring ohne Schlusspunkt (Wall/Roof/GroundSurface ...)."""
    import lod2_gebaeude as LG
    R = obj["rahmen"]; C0 = np.array(R["mitte_utm"]); XH = np.array(R["xhat_utm"]); YH = np.array(R["yhat_utm"]); Z0 = float(R["gelaende"])
    lok = lambda P: np.c_[(P[:, :2] - C0) @ XH, (P[:, :2] - C0) @ YH, P[:, 2] - Z0]
    picked = LG.extract(obj["lod2"]["gml"], center=tuple(C0), radius=60.0)
    eig = [(m, p) for m, p in picked if m.get("id") == obj["lod2"]["id"]]
    _, polys = eig[0]; out = []
    for t, P in polys:
        P = np.asarray(P, float); P = P[:-1] if np.allclose(P[0], P[-1]) else P
        out.append((t, lok(P)))
    return out


def lod2_waende(obj):
    """LoD2-WallSurface-Polygone des eigenen Gebaeudes im Modellrahmen (wie baukasten_gen.lod2_flaechen/lokal, ohne manifold3d)."""
    import lod2_gebaeude as LG
    R = obj["rahmen"]; C0 = np.array(R["mitte_utm"]); XH = np.array(R["xhat_utm"]); YH = np.array(R["yhat_utm"]); Z0 = float(R["gelaende"])
    lok = lambda P: np.c_[(P[:, :2] - C0) @ XH, (P[:, :2] - C0) @ YH, P[:, 2] - Z0]
    picked = LG.extract(obj["lod2"]["gml"], center=tuple(C0), radius=60.0)
    eig = [(m, p) for m, p in picked if m.get("id") == obj["lod2"]["id"]]
    _, polys = eig[0]; out = []
    for t, P in polys:
        P = np.asarray(P, float); P = P[:-1] if np.allclose(P[0], P[-1]) else P
        if t == "WallSurface": out.append(lok(P))
    gr = np.vstack([lok(np.asarray(P, float)) for t, P in polys if t == "GroundSurface"])[:, :2].mean(0)
    return out, gr


def wandversatz(objekt, F, winkel=5.0, abstand=0.3):
    """Gemessene Lage der Wandebene einer Fassade gegen die LoD2-Ebene (m, + = nach aussen) - MODELLFREI (22.11.2026, Kreisfall Einzelorthos).
    Quelle: audit/schleife_korrekturen.json (tools/ebenen_schleife.py, Wandebene aus triangulierten FOTOKANTEN), Eintraege art 'wandversatz' mit angenommen != false,
    zugeordnet ueber Normale (< winkel Grad) und Ebenenabstand der Bezugspunkte (< abstand m) - nie ueber die Fassadennummer allein.
    Ohne Eintrag: 0 (LoD2-Ebene). Liest NICHT das gebaute Modell. Rueckgabe (versatz, quelle)."""
    p = os.path.join(os.path.dirname(os.path.abspath(objekt)), "audit", "schleife_korrekturen.json")
    if not os.path.exists(p): return 0.0, "LoD2-Ebene (keine audit/schleife_korrekturen.json)"
    try: KK = json.load(open(p)).get("korrekturen", [])
    except Exception as e_: return 0.0, f"LoD2-Ebene (schleife_korrekturen.json unlesbar: {e_})"
    n = np.asarray(F["n"], float)[:2]; o = np.asarray(F["o"], float)[:2]; ws = []
    for K in KK:
        if K.get("art") != "wandversatz" or K.get("angenommen") is False or "w_soll" not in K: continue
        try: nk = np.asarray(K["n"], float)[:2]; ok_ = np.asarray(K["o"], float)[:2]
        except Exception: continue
        if nk @ n > math.cos(math.radians(winkel)) and abs((ok_ - o) @ n) < abstand: ws.append((float(K["w_soll"]) + float((ok_ - o) @ n), K.get("id", "?")))
    if not ws: return 0.0, "LoD2-Ebene (kein Wandversatz fuer diese Fassade)"
    w_ = float(np.median([w for w, _ in ws])); return round(w_, 3), "Wandversatz aus Fotokanten (schleife_korrekturen " + ",".join(str(i) for _, i in ws) + ")"


def messflaeche_anzug(objekt, F, versatz, winkel=5.0, abstand=0.3, tol=0.15):
    """06.12.2026 ABW106: Anzug der Messflaeche w(z) = a + c_z (z - z_ref) aus audit/schleife_korrekturen.json (art 'messflaeche_anzug', tools/wandlage_fotokanten.py:
    Gerade durch die Hoehenband-Modi der EIGENEN triangulierten Fotokanten der Wand). Zuordnung wie wandversatz (Normale + Ebenenabstand, nie Fassadennummer allein).
    Gueltig nur, wenn die Gerade bei z_ref hoechstens tol neben dem lotrechten Wandversatz liegt (sonst widersprechen sich zwei Messungen derselben Kanten -> lotrecht,
    laut). -> (dict(a, c_z, z_ref, quelle) | None, Hinweis)."""
    p = os.path.join(os.path.dirname(os.path.abspath(objekt)), "audit", "schleife_korrekturen.json")
    if os.environ.get("RCPARK_MESSFLAECHE_ANZUG", "an") == "aus": return None, "aus (RCPARK_MESSFLAECHE_ANZUG=aus)"
    if not os.path.exists(p): return None, "kein Anzug (keine schleife_korrekturen.json)"
    try: KK = json.load(open(p)).get("korrekturen", [])
    except Exception as e_: return None, f"kein Anzug (unlesbar: {e_})"
    n = np.asarray(F["n"], float)[:2]; o = np.asarray(F["o"], float)[:2]
    for K in KK:
        if K.get("art") != "messflaeche_anzug" or K.get("angenommen") is False or "c_z" not in K: continue
        try: nk = np.asarray(K["n"], float)[:2]; ok_ = np.asarray(K["o"], float)[:2]
        except Exception: continue
        if nk @ n > math.cos(math.radians(winkel)) and abs((ok_ - o) @ n) < abstand:
            a_ = float(K["w_a"]) + float((ok_ - o) @ n)
            if abs(a_ - versatz) > tol: return None, f"Anzug {K.get('id')} verworfen: Gerade bei z_ref {a_:+.3f} liegt {abs(a_ - versatz):.3f} m neben dem Wandversatz {versatz:+.3f} (> {tol})"
            zm_ = [float(m_[0]) for m_ in ((K.get("beleg") or {}).get("modi") or []) if len(m_) >= 2]      # 09.12.2026 G5/KET144: wo der Anzug gemessen ist (Guard strahl_auf_koerper)
            return dict(a=round(a_, 3), c_z=float(K["c_z"]), z_ref=float(K["z_ref"]), quelle=f"Anzug aus Fotokanten-Hoehenbaendern ({K.get('id')})",
                        **({"z_gemessen": [round(min(zm_), 2), round(max(zm_), 2)]} if zm_ else {})), ""
    return None, "kein Anzug fuer diese Fassade (lotrecht)"


# 09.12.2026 G5 / KET144 / TOR102 / TOR123 (West f03: Fenster z 11/18/23 samt Gewaende in 3/3 Fotos nach OBEN versetzt, F1 z 18 0,148 -> 0,000).
# KLASSE: Das Wandbild wird auf der Messflaeche mit Anzug w_m(z) = a + c_z (z - z_ref) gemessen (scharf, alle Kameras treffen dort dieselbe Wandstelle), die
# Leser (Fenster, Schlitze, Nischen, Gewaende, Ortsteine, Linien ...) setzen die gemessenen (u, z) aber unveraendert auf den LOTRECHTEN Koerper (Wandversatz w_k).
# Liegt w_m um dw hinter/vor w_k, steht jedes Merkmal im Foto um ~dw x tan(Blickhoehe) zu hoch/tief (f03 z 18: dw -0,10 m, ~0,12 m). Der reine Verzicht auf
# den Anzug (897debfce, revertiert) machte das Wandbild unscharf (Rueckschritt f00/f01). FIX: Zelle (u, z) bezeichnet den Koerperpunkt P_k = (u, w_k, z);
# abgetastet wird der Punkt, in dem der BEZUGSSTRAHL durch P_k die Messflaeche trifft. Bezugsstrahl = mittlere Blickrichtung der --beste Kameras mit der
# besten Guete (cos/mpp, dieselbe Guete wie die Verschmelzung) je Stuetzpunkt (Raster STRAHL_RASTER_M, dazwischen bilinear). So zeigt die Zelle, was die
# messenden Fotos am Koerperpunkt sehen; das Bauteil am Koerper (u, z) deckt sich im Foto mit dem Fotomerkmal. Die Messflaeche bleibt (Schaerfe, Verdecker).
# Guard: nur wo der Anzug ueber die ganze Wandhoehe gemessen ist (Hoehenband-Modi decken >= STRAHL_DECKUNG_MIN der Wandhoehe), sonst alter Weg, laut.
# Fassaden.json: 'anzug' -> 'anzug_messflaeche' + 'strahl' (Zellen sind Koerperkoordinaten; messflaeche_w der Leser liefert dann w_k).
# Quelle der Gestalt: unveraendert Fotokanten/Wandbild; der Fix aendert nur, WO die gemessene Gestalt am Koerper sitzt (Kamerastrahlen der SfM-Kameras).
STRAHL_RASTER_M = 0.5
STRAHL_DECKUNG_MIN = 0.9
STRAHL_COS_MIN = 0.2
# 09.12.2026 Variante B (Teilbau 195446: du haengt von der Kamerauswahl ab - beste 3/5/10 aendern du um ~2 cm, Lichtschlitz z18 stand in 114050 eine
# Schlitzbreite seitlich): der Hoehenanteil dz ist robust (Streuung <= 2 cm), der Seitenanteil du nur, wo die Bezugsstrahlen mehrerer Kameraauswahlen
# (beste STRAHL_DU_AUSWAHLEN Kameras je Punkt) ihn auf <= STRAHL_DU_EINIG_M einig bestimmen; sonst du = 0 (nur Hoehe korrigiert), gezaehlt.
STRAHL_DU_EINIG_M = 0.01
STRAHL_DU_AUSWAHLEN = (3, 5, 10)


def strahl_du_einig(F, kams, beste=5, max_winkel=70.0, raster=None):
    """strahl_auf_koerper mit Einigkeits-Guard fuer den Seitenanteil: du bleibt nur, wo die Auswahlen STRAHL_DU_AUSWAHLEN (beste k je Punkt) ihn auf
    <= STRAHL_DU_EINIG_M einig bestimmen (sonst du = 0); dz immer aus der --beste-Auswahl. -> S wie strahl_auf_koerper + du_einig (bool), du_streuung (m)."""
    S = strahl_auf_koerper(F, kams, beste=beste, max_winkel=max_winkel, raster=raster)
    bs = list(STRAHL_DU_AUSWAHLEN)
    D = np.stack([strahl_auf_koerper(F, kams, beste=b_, max_winkel=max_winkel, raster=raster)["du"] for b_ in bs])
    spr = D.max(0) - D.min(0); ein = S["gueltig"] & (spr <= STRAHL_DU_EINIG_M)
    S["du"] = np.where(ein, S["du"], 0.0); S["du_einig"] = ein; S["du_streuung"] = spr; S["du_auswahlen"] = bs
    return S


def strahl_guard(F):
    """-> (anzug dict | None, Grund). Anzug gilt fuer die Strahlverschiebung nur, wenn seine Hoehenband-Modi die Wandhoehe F['z'] zu >= STRAHL_DECKUNG_MIN decken."""
    if os.environ.get("RCPARK_ANZUG_STRAHL", "an") == "aus": return None, "aus (RCPARK_ANZUG_STRAHL=aus)"
    A = ((F.get("messflaeche") or {}).get("anzug"))
    if not A: return None, "kein Anzug"
    zg = A.get("z_gemessen"); z0, z1 = float(F["z"][0]), float(F["z"][1])
    if not zg: return None, "Anzug ohne gemessene Hoehenspanne (z_gemessen fehlt) - alter Weg"
    d_ = (min(z1, float(zg[1])) - max(z0, float(zg[0]))) / max(z1 - z0, 1e-6)
    if d_ < STRAHL_DECKUNG_MIN: return None, f"Anzug nur ueber {d_:.0%} der Wandhoehe gemessen (z {zg[0]:.1f}-{zg[1]:.1f} von {z0:.1f}-{z1:.1f}, < {STRAHL_DECKUNG_MIN:.0%}) - alter Weg"
    return A, f"Anzug ueber {d_:.0%} der Wandhoehe gemessen"


def strahl_auf_koerper(F, kams, beste=5, max_winkel=70.0, raster=None):
    """Bezugsstrahl-Verschiebung je Stuetzpunkt. F: Fassade (n, d, o, u, z, messflaeche.versatz + .anzug); kams: Liste dict(C (3,), R (3,3), t (3,), tr (3,), f, cx, cy).
    -> dict(us, zs, du (nz, nu), dz (nz, nu), gueltig (nz, nu) bool, dw (nz, nu)) - Verschiebung vom Koerperpunkt (u, w_k, z) entlang des Bezugsstrahls bis zur Messflaeche:
    Messpunkt = (u + du, w_m(z + dz), z + dz). Ungueltig (keine Kamera / streifender Strahl) -> du = dz = 0 (alter Weg) und gezaehlt."""
    raster = STRAHL_RASTER_M if raster is None else raster
    A = F["messflaeche"]["anzug"]; wk = float(F["messflaeche"].get("versatz", 0.0) or 0.0); a_, c_, zr_ = float(A["a"]), float(A["c_z"]), float(A["z_ref"])
    n = np.array(list(F["n"]) + [0.0]); d = np.array(list(F["d"]) + [0.0]); o = np.array(list(F["o"]) + [0.0]); ez = np.array([0.0, 0.0, 1.0])
    us = np.arange(F["u"][0], F["u"][1] + raster, raster); zs = np.arange(F["z"][0], F["z"][1] + raster, raster)
    U, Z = np.meshgrid(us, zs); P = o[None] + U.ravel()[:, None] * d[None] + wk * n[None] + Z.ravel()[:, None] * ez[None]
    G = np.zeros((len(P), len(kams))); V = np.zeros((len(kams), len(P), 3)); cgr = math.cos(math.radians(max_winkel))
    for j, k in enumerate(kams):
        v = k["C"][None] - P; dist = np.linalg.norm(v, axis=1); cw = (v @ n) / np.maximum(dist, 1e-9)
        pc = (P + k["tr"][None]) @ k["R"].T + k["t"][None]; zc = np.maximum(pc[:, 2], 1e-6); pu = k["f"] * pc[:, 0] / zc + k["cx"]; pv = k["f"] * pc[:, 1] / zc + k["cy"]
        ok = (cw > cgr) & (pc[:, 2] > 1) & (pu > 0) & (pu < 2 * k["cx"]) & (pv > 0) & (pv < 2 * k["cy"]) & (dist > 0.5) & (dist < 2000)
        G[:, j] = np.where(ok, k["f"] * cw * cw / np.maximum(dist, 1e-9), 0.0); V[j] = v / np.maximum(dist, 1e-9)[:, None]      # Guete cos/mpp = f cos^2 / dist
    if len(kams) > beste:                                                                          # nur die --beste je Punkt (wie die Verschmelzung)
        thr = -np.partition(-G, beste - 1, axis=1)[:, beste - 1:beste]; G = np.where(G >= np.maximum(thr, 1e-12), G, 0.0)
    r = np.einsum("pj,jpk->pk", G, V); rn = np.linalg.norm(r, axis=1); r = r / np.maximum(rn, 1e-12)[:, None]
    r_n = r @ n; r_z = r[:, 2]; r_d = r @ d; den = r_n - c_ * r_z
    gut = (G.sum(1) > 0) & (r_n > STRAHL_COS_MIN) & (np.abs(den) > 1e-3)
    s = np.where(gut, (a_ + c_ * (Z.ravel() - zr_) - wk) / np.where(gut, den, 1.0), 0.0)     # w_k + s r_n = w_m(z + s r_z)
    sh = (len(zs), len(us))
    return dict(us=us, zs=zs, du=(s * r_d).reshape(sh), dz=(s * r_z).reshape(sh), dw=(s * r_n).reshape(sh), gueltig=gut.reshape(sh))


def strahl_zellen(S, u, z):
    """Verschiebung (du, dz) an beliebigen Zellen (u, z) bilinear aus dem Stuetzraster von strahl_auf_koerper (Rand: naechster Stuetzpunkt)."""
    us, zs = S["us"], S["zs"]
    fu = np.clip((np.asarray(u, float) - us[0]) / max(us[1] - us[0], 1e-9) if len(us) > 1 else np.zeros_like(u), 0, len(us) - 1)
    fz = np.clip((np.asarray(z, float) - zs[0]) / max(zs[1] - zs[0], 1e-9) if len(zs) > 1 else np.zeros_like(z), 0, len(zs) - 1)
    i0 = np.minimum(np.floor(fu).astype(int), len(us) - 1); j0 = np.minimum(np.floor(fz).astype(int), len(zs) - 1)
    i1 = np.minimum(i0 + 1, len(us) - 1); j1 = np.minimum(j0 + 1, len(zs) - 1); a_ = fu - i0; b_ = fz - j0
    def bl(M): return M[j0, i0] * (1 - a_) * (1 - b_) + M[j0, i1] * a_ * (1 - b_) + M[j1, i0] * (1 - a_) * b_ + M[j1, i1] * a_ * b_
    return bl(S["du"]), bl(S["dz"])


from wandbild_daten import messflaeche_w      # 06.12.2026 ABW106: Lage der Messflaeche je Hoehe (Anzug), gemeinsam mit den Lesern (linien_bauteile)


def _netz(polys):
    """Ebene Polygone (Liste (k, 3)) -> trimesh (Ohrenschnitt in der eigenen Ebene)."""
    import mapbox_earcut as EC
    V, Fc = [], []; nv = 0
    for P in polys:
        P = np.asarray(P, float)
        if len(P) < 3: continue
        c = P.mean(0); _, _, Vt = np.linalg.svd(P - c); q = (P - c) @ Vt[:2].T
        tri = np.asarray(EC.triangulate_float64(q, np.array([len(q)], np.uint32))).reshape(-1, 3)
        if not len(tri): continue
        V.append(P); Fc.append(tri + nv); nv += len(P)
    return trimesh.Trimesh(np.vstack(V), np.vstack(Fc), process=False) if V else None


def messkoerper(eigen, fas, winkel=5.0, abstand=0.3):
    """MODELLFREIER Messkoerper (22.11.2026, Kreisfall Einzelorthos): Projektionsflaeche und Verdecker fuer Messorthos, OHNE Oeffnungen und Relief des gebauten Modells.
    Je Fassade F (LoD2-Gruppe aus fassaden_gruppieren) ihre Wandstuecke polys_uz flach in der Fassadenebene + F['messflaeche']['versatz'] (Fotokanten, sonst 0);
    dazu die uebrigen LoD2-Flaechen des eigenen Gebaeudes (Dach, Boden, kleine Wandstuecke ohne Fassade) unveraendert. Eingabe nur LoD2 + Kantenmessung -> das
    Ergebnis jeder Messung auf diesem Koerper ist vom vorigen Kettenlauf unabhaengig (Wächter tools/test_messflaeche_kreis.py)."""
    polys = []
    for F in fas:
        n = np.array(list(F["n"]) + [0.0]); d = np.array(list(F["d"]) + [0.0]); o = np.array(list(F["o"]) + [0.0])
        for poly in F["polys_uz"]:                                                                  # 06.12.2026 ABW106: Lage je Hoehe (Anzug, linear in z -> Polygon bleibt eben)
            q = np.asarray(poly, float); polys.append(o[None] + q[:, :1] * d[None] + messflaeche_w(F, q[:, 1])[:, None] * n[None] + q[:, 1:2] * np.array([[0, 0, 1.0]]))
    for t, P in eigen:
        if t == "WallSurface":
            c = P.mean(0); _, _, Vt = np.linalg.svd(P - c); nw = Vt[2].copy(); nw[2] = 0
            if np.linalg.norm(nw) > 0.9:
                nw /= np.linalg.norm(nw)
                if any(abs(float(nw[:2] @ np.asarray(F["n"], float))) > math.cos(math.radians(winkel)) and abs(float((c[:2] - np.asarray(F["o"], float)) @ np.asarray(F["n"], float))) < abstand for F in fas): continue   # Stueck einer Fassade: schon flach drin
        polys.append(P)
    return _netz(polys)


VERDECKER_SAUM_M = 1.5    # LoD2 (Ausbaustufe Dach) fuehrt keine Dachaufbauten: Kamine muenden >= 0,4 m ueber First / >= 1 m ueber der Dachflaeche (FeuVO), ueblich bis ~1,5 m


def verdecker_saum(nb, saum=None):
    """06.12.2026 ABW106 (Schwabentor-1122 Ost f02, Bild ortho_f02_einzeln IMG_20261128_1143xx/1157xx: Nachbardach mit Kaminen 1-2 m UEBER dem schwarzen LoD2-Dreieck
    auf der Wand, Gesimshoehe z 27,5 je Foto Dach statt Wand): die LoD2-Nachbarn verdecken nur bis zu ihrer Dachflaeche; Kamine/Gauben fehlen dort. Verdecker = Nachbarnetz
    + dieselbe Kopie um 'saum' nach oben (zusammen ~ Nachbar um saum nach oben gezogen) - Strahlen, die knapp ueber ein Nachbardach streifen, liefern keine Wandfarbe
    (die Zelle fuellen Fotos mit freiem Blick). Nimmt nur Fotopixel weg, erfindet nichts.
    STANDARD AUS (Messung 06.12.2026, Probe fein Schwabentor-1122): Saum 1,5 m nahm auf f02 z 27-30 die Einzelorthos 15 -> 8, vor allem gute FERNE Blicke
    (online od_04/od_16: echtes Gesims sichtbar), waehrend in den nahen 1128-Fotos Dachziegel/Kamine teils blieben - ein fester Saum skaliert auf der Wand mit
    dem Abstandsverhaeltnis und trifft die Falschen. Nur zum Vergleich: RCPARK_VERDECKER_SAUM=an (VERDECKER_SAUM_M) | <m>. -> (netz, saum oder 0)."""
    if nb is None: return nb, 0.0
    e_ = os.environ.get("RCPARK_VERDECKER_SAUM", "aus") if saum is None else str(saum)
    if e_ in ("aus", "", "0"): return nb, 0.0
    s_ = VERDECKER_SAUM_M if e_ == "an" else float(e_)
    if s_ <= 0: return nb, 0.0
    ob_ = nb.copy(); ob_.apply_translation([0.0, 0.0, s_]); return trimesh.util.concatenate([nb, ob_]), s_


def nachbarn_netz(obj, radius=120.0):
    """Nachbargebaeude (alle anderen LoD2-Gebaeude im Umkreis) als Dreiecksnetz im Modellrahmen: Verdecker, die das Stufenmodell nicht kennt
    (2026-11-04: ohne sie malte fassade_ortho die Nachbarhaeuser auf die Brandwaende f00/f01)."""
    import lod2_gebaeude as LG, mapbox_earcut as EC
    R = obj["rahmen"]; C0 = np.array(R["mitte_utm"]); XH = np.array(R["xhat_utm"]); YH = np.array(R["yhat_utm"]); Z0 = float(R["gelaende"])
    lok = lambda P: np.c_[(P[:, :2] - C0) @ XH, (P[:, :2] - C0) @ YH, P[:, 2] - Z0]
    V, Fc = [], []; nv = 0; ng = 0
    for meta, polys in LG.extract(obj["lod2"]["gml"], center=tuple(C0), radius=radius):
        if meta.get("id") == obj["lod2"]["id"]: continue
        ng += 1
        for t, P in polys:
            P = np.asarray(P, float); P = P[:-1] if np.allclose(P[0], P[-1]) else P
            if len(P) < 3: continue
            P = lok(P); c = P.mean(0); _, _, Vt = np.linalg.svd(P - c); q = (P - c) @ Vt[:2].T
            tri = np.asarray(EC.triangulate_float64(q, np.array([len(q)], np.uint32))).reshape(-1, 3)
            if not len(tri): continue
            V.append(P); Fc.append(tri + nv); nv += len(P)
    if not V: return None, 0
    return trimesh.Trimesh(np.vstack(V), np.vstack(Fc), process=False), ng


def fassaden_gruppieren(waende, mitte, min_flaeche=4.0, winkel=5.0, abstand=0.3):
    """Koplanare Wandstuecke zu Fassaden: Normale (horizontal, nach aussen) innerhalb `winkel`, Ebenenabstand < `abstand` m."""
    st = []
    for P in waende:
        c = P.mean(0); _, s, V = np.linalg.svd(P - c); n = V[2].copy(); n[2] = 0
        if np.linalg.norm(n) < 0.9: continue                                                      # nicht senkrecht
        n /= np.linalg.norm(n)
        if (c[:2] - mitte) @ n[:2] < 0: n = -n
        d = np.array([-n[1], n[0], 0.0]); u = (P - c) @ d; z = P[:, 2]
        fl = 0.5 * abs(np.sum(u * np.roll(z, -1) - np.roll(u, -1) * z))
        st.append(dict(P=P, n=n, off=float(c @ n), fl=fl))
    gruppen = []
    for s_ in sorted(st, key=lambda s_: -s_["fl"]):
        for g in gruppen:
            if g["n"] @ s_["n"] > math.cos(math.radians(winkel)) and abs(s_["off"] - g["off"]) < abstand: g["teile"].append(s_); g["fl"] += s_["fl"]; break
        else: gruppen.append(dict(n=s_["n"], off=s_["off"], teile=[s_], fl=s_["fl"]))
    out = []
    for g in gruppen:
        if g["fl"] < min_flaeche: continue
        n = g["n"]; d = np.array([-n[1], n[0], 0.0]); A = np.vstack([t["P"] for t in g["teile"]])
        o = A[:, :2].mean(0) - n[:2] * ((A[:, :2].mean(0) @ n[:2]) - g["off"])                   # Punkt auf der Ebene
        u = (A[:, :2] - o) @ d[:2]
        out.append(dict(n=n[:2].tolist(), d=d[:2].tolist(), o=o.tolist(), u=[float(u.min()), float(u.max())], z=[float(A[:, 2].min()), float(A[:, 2].max())],
                        flaeche_m2=round(g["fl"], 1), teile=len(g["teile"]),
                        polys_uz=[np.c_[(t["P"][:, :2] - o) @ d[:2], t["P"][:, 2]].round(3).tolist() for t in g["teile"]]))
    return sorted(out, key=lambda f: -f["flaeche_m2"])


def innenwaende(obj):
    """ZURUECKGESETZTE / INNERE WAENDE als eigene Fassaden (18.11.2026, Agent Rueckwand/Laube). Ursache der kahlen Laubenrueckwand am Kaufhaus: die Wandliste kam
    nur aus den LoD2-Aussenwaenden; die Rueckwand der Laube (4,25 m hinter der Bogenwand) war im Bild der Bogenwand nur durch die Boegen zu sehen - parallaxverschoben auf die
    falsche Ebene gezogen, verdeckt von Pfeilern und Bogenzwickeln, und erkannte Oeffnungen wurden in der Ebene der Bogenwand (Luft) geschnitten.
    objekt.json "innenwaende": [{"name": "i00", "a": [x, y], "b": [x, y], "aussen": [x, y], "versatz": -4.25, "u": [u0, u1], "z": [z0, z1], "relief_vorn": 0.5, "quelle": ...}]
    a/b/aussen wie bauteile.Wand (Bezugswand, u ab a), versatz < 0 = hinter der Bezugswand; u/z = Wandfeld im u-Mass der Bezugswand. Sichtbarkeit wie jede Fassade gegen das
    Stufenmodell (die Fotos sehen die Innenwand nur durch die Oeffnungen davor); relief_vorn = wie weit vor der Ebene die vorderste Modellflaeche gesucht wird (kleiner als der
    Abstand zur Wand davor). Ergebnis: Fassade mit id = name, 'innen': true - fassade_fein/fassade_parsing/fenster_aus_parsing laufen darauf wie auf jeder Fassade."""
    out = []
    for i_, w_ in enumerate(obj.get("innenwaende", [])):
        A = np.asarray(w_["a"], float); B = np.asarray(w_["b"], float); t = (B - A) / np.linalg.norm(B - A); n = np.array([t[1], -t[0]])
        if (np.asarray(w_["aussen"], float) - A) @ n < 0: n = -n
        d = np.array([-n[1], n[0]]); o = A + float(w_["versatz"]) * n                                      # gleiche Richtungskonvention wie fassaden_gruppieren (d = n um 90 Grad)
        us = sorted(float((A + u_ * t - A) @ d) for u_ in w_["u"]); z0, z1 = map(float, w_["z"])
        out.append(dict(n=n.tolist(), d=d.tolist(), o=o.tolist(), u=us, z=[z0, z1], flaeche_m2=round((us[1] - us[0]) * (z1 - z0), 1), teile=1,
                        polys_uz=[[[us[0], z0], [us[1], z0], [us[1], z1], [us[0], z1]]], innen=True, versatz=float(w_["versatz"]), relief_vorn=float(w_.get("relief_vorn", 0.5)),
                        quelle_innen=w_.get("quelle", ""), _id=w_.get("name", f"i{i_:02d}")))
    return out


def projizieren(X, R, t, f, cx, cy, k1):
    Xc = X @ R.T + t; z = Xc[:, 2]; xn = Xc[:, 0] / z; yn = Xc[:, 1] / z; r2 = xn * xn + yn * yn; s = 1 + k1 * r2
    return np.c_[f * xn * s + cx, f * yn * s + cy], z


def bilinear(im, x, y):
    x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]; I = im      # 17.11.2026: nur die 4 abgegriffenen Werte wandeln, nicht das ganze Foto (Profil: 20 von 126 s gingen in astype des Vollbilds, je Fassade und Foto neu)
    g = lambda yy, xx: I[yy, xx].astype(np.float32)
    c = g(y0, x0) * (1 - fx) * (1 - fy) + g(y0, x0 + 1) * fx * (1 - fy) + g(y0 + 1, x0) * (1 - fx) * fy + g(y0 + 1, x0 + 1) * fx * fy
    return np.clip(c + 0.5, 0, 255).astype(np.uint8)


_STRAHL_POOL = None


def erster_treffer(ray, ursprung, richtung, roh=False):
    """Erster Treffer je Strahl: (Dreiecksnummern, Strahlnummern) wie trimesh `intersects_id(multiple_hits=False)`, aber direkt am Embree-Kern.
    17.11.2026 (Profil ober_tvdr 1 cm, 1 Arbeiter): von 52 s in intersects_id rechnete Embree selbst nur ~5 s - der Rest war trimesh-Verpackung
    (Kopien nach float64, erneutes Normieren schon normierter Richtungen, Ursprung je Strahl wiederholt). Der Kern gibt die Python-Sperre frei (gemessen: 4 Faeden = 3,3 x).
    `ursprung` (3,) = ein Punkt fuer alle Strahlen oder (n, 3); `richtung` (3,) oder (n, 3), Einheitsvektoren. Ohne Embree (anderer Strahlkern): der alte Weg ueber trimesh.
    roh=True: statt des Paars ein Feld (n,) mit der Dreiecksnummer je Strahl, -1 = kein Treffer."""
    n = len(richtung) if np.ndim(richtung) == 2 else len(ursprung)
    w = getattr(ray, "_scene", None)
    if w is None or not hasattr(w, "scene"):
        ti, ri = ray.intersects_id(np.broadcast_to(ursprung, (n, 3)), np.broadcast_to(richtung, (n, 3)), multiple_hits=False, return_locations=False)
        if not roh: return ti, ri
        q = np.full(n, -1, np.int32); q[ri] = ti; return q
    o32 = np.ascontiguousarray(np.broadcast_to(((np.asarray(ursprung, np.float64) - w.origin) * w.scale).astype(np.float32), (n, 3)))      # dieselbe Skalierung wie trimesh._EmbreeWrap.run
    d32 = np.ascontiguousarray(np.broadcast_to(richtung if getattr(richtung, "dtype", None) == np.float32 else np.asarray(richtung, np.float64).astype(np.float32), (n, 3)))
    if n >= 400000:                                                                                 # grosse Strahlmengen in Stuecken auf mehreren Kernen (Kern gibt die Python-Sperre frei; Reihenfolge bleibt -> gleiches Ergebnis)
        global _STRAHL_POOL
        if _STRAHL_POOL is None: _STRAHL_POOL = ThreadPoolExecutor(max(2, min(12, (os.cpu_count() or 4) // 2)))
        k = min(8, n // 200000); gr = [(j * n // k, (j + 1) * n // k) for j in range(k)]
        q = np.concatenate(list(_STRAHL_POOL.map(lambda g_: w.scene.run(o32[g_[0]:g_[1]], d32[g_[0]:g_[1]]), gr)))
    else: q = w.scene.run(o32, d32)
    if roh: return q
    ri = np.where(q != -1)[0]
    return q[ri], ri



PNG_FAEDEN = int(os.environ.get("RCPARK_ORTHO_PNG_FAEDEN", "6") or 6)                  # Einzelbilder gleichzeitig kodieren (je ~15 MB Zwischenpuffer)
GPU_BLOCK_START = int(os.environ.get("RCPARK_ORTHO_BLOCK", "1500000") or 1500000); GPU_BLOCK_MIN = 4096     # RCPARK_ORTHO_BLOCK nur fuer Tests mit kleiner Buchung


def gpu_budget_mb(env):
    """--gpu-mb-Standard (24.11.2026): Job-Buchung RCPARK_GPU_MB (job_start.sh) minus ~300 MiB Treiber-Grundlast, mindestens 1000; ohne Buchung 2600 (Wert bis 24.11.)."""
    b = int(env.get("RCPARK_GPU_MB") or 0)
    return float(max(1000, b - 300)) if b > 0 else 2600.0


def ist_oom(e_):
    """CUDA-Speichermangel (torch.OutOfMemoryError oder RuntimeError 'out of memory') - nur der wird per Blockhalbierung abgefangen, andere Fehler nicht."""
    return type(e_).__name__ == "OutOfMemoryError" or "out of memory" in str(e_).lower()


def mit_blockhalbierung(fn, zustand, aufraeumen, block_min=GPU_BLOCK_MIN, melde=print):
    """fn(block) rechnen; bei Speichermangel aufraeumen(), Block halbieren (zustand["block"], bleibt fuer spaetere Aufrufe klein) und erneut versuchen.
    Das Ergebnis haengt nicht vom Block ab (alle Formeln je Zelle, Teile in fester Reihenfolge aneinandergehaengt) - Test tools/test_ortho_oom.py.
    Unter block_min: Fehler weiterreichen (dann Rest auf der CPU). 24.11.2026 (1122x: OOM nach 294 Paaren -> bisher sofort alles Weitere auf der CPU)."""
    while True:
        grund = None
        try: return fn(zustand["block"])
        except Exception as e_:
            if not ist_oom(e_) or zustand["block"] // 2 < block_min: raise
            grund = f"{type(e_).__name__}: {str(e_)[:100]}"
        aufraeumen(); zustand["block"] //= 2; zustand["halbiert"] = zustand.get("halbiert", 0) + 1                  # ausserhalb des except: Rueckverfolgung (haelt die Tensoren) ist frei
        melde(f"  GPU-Speicher knapp ({grund}) - Block halbiert auf {zustand['block']} Zellen, weiter auf der GPU", flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl", help="Stufenmodell (Pflicht ausser --messflaeche eben / --nur-messkoerper)"); ap.add_argument("--aus")
    ap.add_argument("--messflaeche", choices=("modell", "eben"), default="modell", help="eben = modellfreier Messkoerper (LoD2 flach + Wandversatz aus Fotokanten) als Projektionsflaeche und Verdecker - Pflicht fuer Messungen (Kreisfall 22.11.2026)"); ap.add_argument("--nur-messkoerper", help="nur den Messkoerper als STL (mm, Objekt-Massstab) schreiben und enden")
    ap.add_argument("--zelle", type=float, default=0.05); ap.add_argument("--tol", type=float, default=0.10); ap.add_argument("--relief-vorn", type=float, default=3.0); ap.add_argument("--relief-hinten", type=float, default=6.0); ap.add_argument("--max-mpp", type=float, default=0.06)
    ap.add_argument("--max-winkel", type=float, default=70.0); ap.add_argument("--fotos", help="Komma-Liste (Standard: alle mit K-Datei und buendel_tor ok)")
    ap.add_argument("--waende-stl", action="store_true", help="Fassaden aus senkrechten Modelldreiecken, die keine LoD2-Ebene sind (Erker/Vorbauten)"); ap.add_argument("--min-flaeche", type=float, default=1.0); ap.add_argument("--ohne-innenwaende", action="store_true", help="objekt.json innenwaende (Laube/Arkade-Rueckwand) nicht als Fassaden i00.. mitrechnen"); ap.add_argument("--einzeln", action="store_true"); ap.add_argument("--ohne-nachbarn", action="store_true"); ap.add_argument("--beste", type=int, default=5, help="je Zelle nur die k Fotos mit der besten Guete (cos/mpp) mitteln: 61 Fotos im Median verschmierten Kanten (Kamerareste 1-4 px)"); ap.add_argument("--arbeiter", type=int, default=6, help="parallele Fotos (RAM: Vollbilder bis 0,3 GB je Foto)"); ap.add_argument("--rand", type=float, default=0.5, help="Rand um die Wand (m) fuer Vorsprung/Traufe")
    ap.add_argument("--mit-selbstbau", action="store_true", help="selbst gebaute Vorbauten (audit/vorbauten_auto.json) als Verdecker/Flaeche behalten (vor dem 21.11.2026; zirkulaer fuer Messungen)")
    ap.add_argument("--max-fotos", type=int, default=40, help="je Fassade nur die besten N Kameras (0 = alle)"); ap.add_argument("--gpu-sicht", action="store_true", help="Sichtbarkeit ueber ein GPU-Tiefenbild je Foto statt CPU-Strahlen. Messung 16.11.2026 (ober_tvdr, 700 Kameras): LANGSAMER (61 s gegen 41 s) und weniger streng - Standard bleibt CPU (embree)"); ap.add_argument("--nur", help="Komma-Liste Flaechen-IDs (f02,e05 ...): nur diese rastern (Tests/Vergleiche; IDs bleiben die des vollen Laufs)")
    ap.add_argument("--ohne-gpu", action="store_true", help="Zellrechnung (Projektion, Blickwinkel, Aufloesung, Bildrand-Maske) auf der CPU statt auf der GPU; die CPU rechnet exakt wie vor dem 17.11.2026 (Vergleichsweg)")
    ap.add_argument("--gpu-mb", type=float, default=None, help="Obergrenze fuer den GPU-Speicher dieses Laufs in MiB (torch-Zuteilung; dazu kommen ~0,3 GB Grundlast des Treibers). Standard: Job-Buchung RCPARK_GPU_MB (tools/job_start.sh) minus 300 MiB Grundlast, mindestens 1000; ohne Buchung 2600. Wird sie ueberschritten: Block halbieren und auf der GPU weiter (24.11.2026), erst unter 4096 Zellen Block Rest auf der CPU")
    ap.add_argument("--gpu-ab", type=int, default=500000, help="GPU erst ab so vielen Rasterzellen (alle Fassaden zusammen; 0 = immer). Darunter kostet der Start von torch/CUDA (~1-2 s) mehr, als die Karte spart (gemessen 17.11.2026 ober_tvdr 5 cm: nur f02 = 42 000 Zellen 1,6 s CPU gegen 2,7 s GPU; alle 13 Fassaden = 1,8 Mio. Zellen 8 s CPU gegen 6 s GPU)")
    ap.add_argument("--px-ziel", type=int, default=256, help="Flaechen unter --klein-m2: Zelle = min(--zelle, kleinere Ausdehnung / px-ziel), damit kleine Flaechen (Vorbauseiten, Erkerstreifen) genug Pixel fuer den Erkenner haben (S4: die feste 5-cm-Zelle gab einem 2-m-Streifen nur 40 px; Aufloesung statt Handschwelle ist die physikalische Grenze)")
    ap.add_argument("--klein-m2", type=float, default=20.0, help="Flaechen kleiner als dies bekommen die feinere Zelle (Begruendung: grosse Fassaden brauchen 5 cm, Speicher/Rechenzeit wachsen mit 1/Zelle^2)")
    ap.add_argument("--zelle-min", type=float, default=0.005, help="feinste Zelle (m): Untergrenze, damit eine sehr schmale Flaeche keine Riesenraster erzeugt; 5 mm ~ Bodenaufloesung der besten Fotos (ANNAHME; 1 cm schloss in T1 0,5-m-Erkerfacetten mit < 96 px aus, die Spec verlangt 256 px je 2 m = 7,8 mm)")
    a = ap.parse_args(argv); t0 = time.time(); ZT = {}; _tz = [t0]
    if a.gpu_mb is None: a.gpu_mb = gpu_budget_mb(os.environ)
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")                # 24.11.2026: gegen Zerstueckelung (1122x: OOM bei 70 MiB, Reserve 2604 MiB = Grenze); muss vor dem ersten CUDA-Zugriff stehen
    def zeit(name): ZT[name] = round(ZT.get(name, 0.0) + time.time() - _tz[0], 1); _tz[0] = time.time()
    import threading
    def _gpu_vor():                                                                                  # torch + CUDA brauchen ~2 s zum Start: im Hintergrund, waehrend Modell/Raster/Relief auf der CPU laufen
        try: import torch; torch.cuda.is_available() and torch.zeros(1, device="cuda")
        except Exception: pass                                                                       # der Fehler wird unten beim eigentlichen Einschalten gemeldet
    gpu_vor = threading.Thread(target=_gpu_vor, daemon=True)
    EBEN = a.messflaeche == "eben" or bool(a.nur_messkoerper)
    if EBEN and a.waende_stl: sys.exit("--messflaeche eben / --nur-messkoerper und --waende-stl schliessen sich aus (Vorbau-Fassaden kommen aus dem Modell)")
    if not EBEN and not a.stl: sys.exit("--stl fehlt (ohne Modell nur --messflaeche eben)")
    if not a.nur_messkoerper and not a.aus: sys.exit("--aus fehlt")
    obj = json.load(open(a.objekt)); od = os.path.dirname(os.path.abspath(a.objekt))
    if a.aus: os.makedirs(a.aus, exist_ok=True)
    waende, mitte = lod2_waende(obj)
    if a.waende_stl:                                                                                # 2026-11-05: Vorbauten (Erker) haben keine LoD2-Wand -> Fassaden aus den senkrechten Modelldreiecken;
        ms_ = trimesh.load(a.stl); ms_.apply_scale(obj.get("stl_massstab", 87) / 1000.0)            # nur Flaechen, die KEINE LoD2-Fassade sind (Ebenenabstand > 0,3 m), mit eigener Kennung e00..
        lod = fassaden_gruppieren(waende, mitte); senk = np.abs(ms_.face_normals[:, 2]) < 0.2
        fs = []                                                                                    # zusammenhaengende koplanare Flaechenstuecke (trimesh facets) statt "gleiche Ebene irgendwo im Modell"
        in_fc_ = np.zeros(len(ms_.faces), bool)                                                      # 15.11.2026: vorher `any(i in f for f in facets)` je Dreieck = 550 Mio Python-Schritte, 476 von 484 s (Profil); Ergebnis gleich
        if len(ms_.facets): in_fc_[np.concatenate([np.asarray(f__) for f__ in ms_.facets])] = True
        for fc_ in list(ms_.facets) + [[i_] for i_ in np.where(senk & ~in_fc_ & (ms_.area_faces >= a.min_flaeche))[0]]:
            fc_ = np.asarray(fc_)
            if not senk[fc_].all() or ms_.area_faces[fc_].sum() < a.min_flaeche: continue
            fs += fassaden_gruppieren([ms_.vertices[f_] for f_ in ms_.faces[fc_]], mitte, min_flaeche=a.min_flaeche)
        def lod2_ebene(F_):
            n_ = np.array(F_["n"]); return any(np.dot(n_, L_["n"]) > math.cos(math.radians(5)) and abs(np.dot(F_["o"], n_) - np.dot(L_["o"], n_)) < 0.3 for L_ in lod)
        fas = [F_ for F_ in fs if not lod2_ebene(F_)]
        for i_, F_ in enumerate(fas): F_["id_vorbau"] = f"e{i_:02d}"
        print(f"  Vorbau-Fassaden aus STL: {len(fas)} (von {len(fs)} senkrechten Ebenen >= {a.min_flaeche} m2; Rest = LoD2-Ebenen)")
    else: fas = fassaden_gruppieren(waende, mitte)
    for i_, F_ in enumerate(fas): F_["_id"] = F_.get("id_vorbau") or f"f{i_:02d}"
    if EBEN:                                                                                         # 22.11.2026 KREISFALL: Messflaeche ohne das gebaute Modell (siehe Kopf, messkoerper())
        for F_ in fas:
            w_, q_ = wandversatz(a.objekt, F_); F_["messflaeche"] = dict(art="eben", versatz=w_, quelle=q_)
            az_, azh_ = messflaeche_anzug(a.objekt, F_, w_)
            if az_: F_["messflaeche"]["anzug"] = az_
            elif azh_.startswith("Anzug"): print(f"  {F_['_id']}: {azh_}", flush=True)
        MK = messkoerper(lod2_eigen(obj), fas)
        print("Messflaeche eben (modellfrei): " + ", ".join(f"{F_['_id']} {F_['messflaeche']['versatz']:+.2f} m" + (f" (Anzug {F_['messflaeche']['anzug']['c_z'] * 1000:+.1f} mm/m)" if F_["messflaeche"].get("anzug") else "") for F_ in fas) + f"; Messkoerper {len(MK.faces) if MK is not None else 0} Dreiecke", flush=True)
        if a.nur_messkoerper:
            if MK is None: sys.exit("Messkoerper leer (keine LoD2-Flaechen)")
            mk_ = MK.copy(); mk_.apply_scale(1000.0 / float(obj.get("stl_massstab", 87))); os.makedirs(os.path.dirname(os.path.abspath(a.nur_messkoerper)), exist_ok=True); mk_.export(a.nur_messkoerper)
            print(f"Messkoerper -> {a.nur_messkoerper}"); return 0
        if not a.ohne_innenwaende and obj.get("innenwaende"): print(f"  Innenwaende ({len(obj['innenwaende'])}) entfallen: der Messkoerper ist geschlossen (Sicht durch Oeffnungen nur mit --messflaeche modell)", flush=True)
    elif not a.ohne_innenwaende: fas += innenwaende(obj)                                            # 18.11.2026 (Rueckwand/Laube): zurueckgesetzte Waende (Laube/Arkade) als eigene Fassaden i00..
    if a.nur: fas = [F_ for F_ in fas if F_["_id"] in set(a.nur.split(","))]
    _st = __import__("kamera_rahmen").aktuell(os.path.join(od, "messprotokoll"))       # 23.11.2026: Kameras eines frueheren Rahmens nicht benutzen (kamera_rahmen.py)
    def _kam(k_): c_ = json.load(open(k_)).get("kamera"); return c_ if isinstance(c_, dict) and "rvec" in c_ and "cx" in c_ and __import__("kamera_rahmen").kamera_ok(k_, c_, os.path.dirname(k_), _st) else None
    alle_k = {os.path.basename(k)[2:-5]: _kam(k) for k in glob.glob(os.path.join(od, "messprotokoll", "K-*.json"))}; alle_k = {n_: c_ for n_, c_ in alle_k.items() if c_}
    mit_tor = any("buendel_tor" in c_ for c_ in alle_k.values())          # 16.11.2026: gibt es das Pruefsiegel im Objekt gar nicht (uebernommene/neu ausgerichtete Kameras), zaehlen alle eigenen/Commons/online-Kameras;
    def _ok(n_, c_):                                                     # Fremdfotos (dl_, neu__) und NACHREGISTRIERTE nur mit 'vertrauen' (kamera_verfeinern.py), Videobilder nur mit Siegel oder 'vertrauen'
        return __import__("kamera_plausibel").messkamera(n_, c_, mit_tor)      # 23.11.2026: Regel nach kamera_plausibel.messkamera (gleiche Regel fuer die Abdeckungsschaetzung der Stufe seiten)
    fotos = a.fotos.split(",") if a.fotos else sorted(n_ for n_, c_ in alle_k.items() if _ok(n_, c_))
    print(f"{len(fotos)} Messkameras" + ("" if mit_tor else " (kein buendel_tor im Objekt: alle eigenen/Commons/online + nachgezogene Fremdfotos)"), flush=True)
    KAMS_STRAHL = []                                                                                 # 09.12.2026 G5/KET144: Messkameras fuer den Bezugsstrahl (strahl_auf_koerper), nur aus den K-Dateien
    for nr_ in fotos:
        c_ = alle_k.get(nr_)
        if not c_: continue
        try:
            Rs_ = cv2.Rodrigues(np.asarray(c_["rvec"], float))[0]; ts_ = np.asarray(c_["t"], float); trs_ = np.asarray(c_.get("rahmen_verschiebung", [0, 0, 0]), float)
            KAMS_STRAHL.append((nr_, dict(C=-Rs_.T @ ts_ - trs_, R=Rs_, t=ts_, tr=trs_, f=float(c_["f_px"]), cx=float(c_["cx"]), cy=float(c_["cy"]))))
        except Exception: continue
    if EBEN:
        if MK is None: sys.exit("Messkoerper leer (keine LoD2-Flaechen)")
        m = MK; VSB = dict(zustand="messkoerper", gruppen=0, dreiecke=0)
    else: m = trimesh.load(a.stl); m.apply_scale(obj.get("stl_massstab", 87) / 1000.0)
    # 21.11.2026 MESSFEHLER (zirkulaer): das gebaute Vordach verdeckte genau die Fotostellen, aus denen vorbauten_bauplan seinen Wandanschluss misst (uneinig_f00: 19,39 -> ANNAHME 16,74).
    # Selbst gebaute Vorbauten (audit/vorbauten_auto.json) sind weder Verdecker noch Messflaeche; --mit-selbstbau = alter Weg. Bei --waende-stl sind sie die Fassaden selbst -> bleiben.
    from selbstbau_verdecker import selbstbau_boxen, ohne_selbstbau
    _sb = [] if EBEN else selbstbau_boxen(a.objekt)
    if not EBEN: VSB = dict(zustand="keiner", gruppen=len(_sb), dreiecke=0)
    if _sb and (a.mit_selbstbau or a.waende_stl): VSB["zustand"] = "im_modell"
    elif _sb:
        m, VSB["dreiecke"] = ohne_selbstbau(m, _sb); VSB["zustand"] = "entfernt" if VSB["dreiecke"] else "keiner"
        print(f"Verdecker ohne Selbstbau: {VSB['dreiecke']} Dreiecke aus {len(_sb)} Vorbau-Gruppen entfernt (audit/vorbauten_auto.json)", flush=True)
    if obj.get("zentrierung", "huelle") == "huelle": sys.exit("zentrierung huelle nicht unterstuetzt (Rahmen der Buendelkameras = Modellrahmen)")
    # Zellraster je Fassade (Modellrahmen)
    for F in fas:
        n, d, o = np.array(F["n"]), np.array(F["d"]), np.array(F["o"]); u0, u1 = F["u"][0] - a.rand, F["u"][1] + a.rand; z0, z1 = F["z"][0] - a.rand, F["z"][1] + a.rand
        zl = a.zelle
        if a.px_ziel > 0 and F["flaeche_m2"] < a.klein_m2: zl = min(a.zelle, max(a.zelle_min, min(F["u"][1] - F["u"][0], F["z"][1] - F["z"][0]) / a.px_ziel))   # S4: Pixelgroesse je Flaeche
        nu, nz = int(math.ceil((u1 - u0) / zl)), int(math.ceil((z1 - z0) / zl))
        uu = u0 + (np.arange(nu) + 0.5) * zl; zz = z1 - (np.arange(nz) + 0.5) * zl        # Zeile 0 = oben
        U, Z = np.meshgrid(uu, zz); F.update(raster=dict(u0=u0, z1=z1, nu=nu, nz=nz, zelle=zl))
        F["_X"] = np.c_[o[0] + U.ravel() * d[0], o[1] + U.ravel() * d[1], Z.ravel()]
    n_zellen = sum(len(F_["_X"]) for F_ in fas); gpu_klein = n_zellen < a.gpu_ab
    if not a.ohne_gpu and not a.gpu_sicht and not gpu_klein: gpu_vor.start()
    zeit("laden_raster")
    RI = trimesh.ray.ray_pyembree.RayMeshIntersector if hasattr(trimesh.ray, "ray_pyembree") else trimesh.ray.ray_triangle.RayMeshIntersector
    ray = RI(m); nb, n_nb = nachbarn_netz(obj) if not a.ohne_nachbarn else (None, 0)
    nb, SAUM = verdecker_saum(nb)                                                                 # 06.12.2026 ABW106: Dachaufbauten der Nachbarn (Kamine), die LoD2 nicht kennt
    if SAUM: print(f"Verdecker: LoD2-Nachbarn + Saum {SAUM:.1f} m nach oben (Kamine/Dachaufbauten; Vergleichsweg RCPARK_VERDECKER_SAUM, Standard aus)", flush=True)
    _ma = trimesh.util.concatenate([m, nb]) if nb is not None else m; FN_ALLE = np.asarray(_ma.face_normals, float); P0_ALLE = np.asarray(_ma.triangles[:, 0], float)
    ray_alle = RI(_ma) if nb is not None else ray                     # Sicht: Modell + Nachbarn; Relief (Ortho-Flaeche): nur Modell
    FN_M = np.asarray(m.face_normals, float); P0_M = np.asarray(m.triangles[:, 0], float)
    def relief_eben(F):                                                                             # 22.11.2026: Messflaeche = Fassadenebene + Wandversatz, nur innerhalb der LoD2-Wandstuecke; keine Oeffnung, kein Relief
        X = F["_X"]; n3 = np.array(F["n"] + [0.0]); r_ = F["raster"]; mp_ = np.zeros((r_["nz"], r_["nu"]), np.uint8)
        for poly in F["polys_uz"]: cv2.fillPoly(mp_, [np.array([[(u_ - r_["u0"]) / r_["zelle"], (r_["z1"] - z_) / r_["zelle"]] for u_, z_ in poly], np.int32)], 1)
        rel = np.where(mp_.ravel() > 0, messflaeche_w(F, X[:, 2]), np.nan)                          # 06.12.2026 ABW106: je Hoehe (Anzug), sonst lotrecht wie bisher
        F["_loch"] = np.zeros(len(rel), bool); F["_S"] = X + n3 * np.nan_to_num(rel, nan=0.0)[:, None]; F["_rel"] = rel
    def strahl_anwenden(F):                                                                         # 09.12.2026 G5/KET144: Zelle = Koerperpunkt, Abtastung am Bezugsstrahl (siehe strahl_auf_koerper)
        A_, gr_ = strahl_guard(F)                                                                   # nach der Kamerawahl: Bezug = die Kameras, die die Wand wirklich malen
        if A_ is None:
            if F["messflaeche"].get("anzug"): F["messflaeche"]["strahl"] = dict(angewandt=False, grund=gr_); print(f"  {F['_id']}: Anzug-Strahl NICHT angewandt ({gr_})", flush=True)
            return
        ks_ = [k_ for nr_, k_ in KAMS_STRAHL if F.get("_wahl") is None or nr_ in F["_wahl"]]
        X = F["_X"]; rel = F["_rel"]; n3 = np.array(F["n"] + [0.0]); d3 = np.array(F["d"] + [0.0]); o3 = np.array(F["o"] + [0.0])
        S_ = strahl_du_einig(F, ks_, beste=a.beste, max_winkel=a.max_winkel)                     # Variante B: du nur wo Kameraauswahlen einig
        u_ = (X[:, :2] - o3[None, :2]) @ d3[:2]; du_, dz_ = strahl_zellen(S_, u_, X[:, 2])
        zm_ = X[:, 2] + dz_; wm_ = messflaeche_w(F, zm_)
        Sm_ = o3[None] + (u_ + du_)[:, None] * d3[None] + wm_[:, None] * n3[None] + zm_[:, None] * np.array([[0, 0, 1.0]])
        F["_S"] = np.where(np.isfinite(rel)[:, None], Sm_, F["_S"])
        g_ = S_["gueltig"]; dzv = S_["dz"][g_]; duv = S_["du"][g_]
        F["messflaeche"]["anzug_messflaeche"] = F["messflaeche"].pop("anzug")                     # Zellen sind jetzt Koerperkoordinaten: Leser (messflaeche_w) setzen auf w_k = versatz
        F["messflaeche"]["strahl"] = dict(angewandt=True, grund=gr_, raster_m=STRAHL_RASTER_M, beste=a.beste, kameras=len(ks_), stuetzpunkte=int(g_.size), ohne_kamera=int((~g_).sum()),
                                          dz_m=[round(float(dzv.min()), 3), round(float(np.median(dzv)), 3), round(float(dzv.max()), 3)] if g_.any() else None,
                                          du_m=[round(float(duv.min()), 3), round(float(np.median(duv)), 3), round(float(duv.max()), 3)] if g_.any() else None,
                                          du_einig=int((S_['du_einig'] & g_).sum()), du_auswahlen=S_['du_auswahlen'], du_einig_m=STRAHL_DU_EINIG_M)
        print(f"  {F['_id']}: Anzug-Strahl angewandt - Zelle = Koerperpunkt (w {F['messflaeche']['versatz']:+.3f}), Abtastung auf der Messflaeche am Bezugsstrahl ({len(ks_)} Kameras); dz min/med/max "
              f"{F['messflaeche']['strahl']['dz_m']} m, du {F['messflaeche']['strahl']['du_m']} m, {F['messflaeche']['strahl']['ohne_kamera']}/{g_.size} Stuetzpunkte ohne Kamera (dort alter Weg), du nur an {F['messflaeche']['strahl']['du_einig']}/{g_.size} (Auswahlen {S_['du_auswahlen']} einig <= {STRAHL_DU_EINIG_M} m, sonst nur Hoehe)", flush=True)
    def relief(F):                                                                                  # echtes Orthobild: je Zelle die VORDERSTE Modellflaeche entlang -Normale (Erker, Galerie, Arkadenrueckwand)
        if EBEN: return relief_eben(F)
        X = F["_X"]; n3 = np.array(F["n"] + [0.0]); vorn = F.get("relief_vorn", a.relief_vorn)          # Innenwand: nur kurz davor suchen, sonst traefe der Strahl die Bogenwand davor
        ur_ = X + n3 * vorn; dn_ = trimesh.util.unitize(-n3[None])[0]                               # 17.11.2026 (2): Strahlkern direkt, Trefferort mit derselben trimesh-Formel (planes_lines) -> bitgleich zu intersects_location
        ti, ri = erster_treffer(ray, ur_, dn_)
        loc, gut_ = trimesh.intersections.planes_lines(plane_origins=P0_M[ti], plane_normals=FN_M[ti], line_origins=ur_[ri], line_directions=np.broadcast_to(dn_, (len(ri), 3))); ri = ri[gut_]
        rel = np.full(len(X), np.nan); rel[ri] = vorn - np.linalg.norm(loc - ur_[ri], axis=1)   # Relief s (+ = vor der Wandebene)
        rel[rel < -a.relief_hinten] = np.nan
        # 16.11.2026: OEFFNUNGEN. Seit die Fenster echte Loecher sind (aushoehlen), trifft der Strahl dort keine Flaeche -> das Fassadenbild war an jedem Fenster schwarz und die Fenstererkennung fand
        # an der eigenen, schon gebauten Fassade nichts mehr (ober_tvdr: 6 -> 0). Zellen INNERHALB des Fassadenpolygons ohne Flaeche = Oeffnung: Farbe von der Wandebene, sichtbar, wenn nichts DAVOR steht.
        r_ = F["raster"]; mp_ = np.zeros((r_["nz"], r_["nu"]), np.uint8)
        for poly in F["polys_uz"]: cv2.fillPoly(mp_, [np.array([[(u_ - r_["u0"]) / r_["zelle"], (r_["z1"] - z_) / r_["zelle"]] for u_, z_ in poly], np.int32)], 1)
        F["_loch"] = np.isnan(rel) & (mp_.ravel() > 0) if mp_.size == len(rel) else np.zeros(len(rel), bool)
        F["_S"] = X + n3 * np.nan_to_num(rel, nan=0.0)[:, None]; F["_rel"] = rel
    with ThreadPoolExecutor(max(1, min(len(fas), a.arbeiter))) as ex: list(ex.map(relief, fas))      # 17.11.2026 (2): Fassaden nebeneinander (unabhaengig; Embree und numpy geben die Python-Sperre frei)
    zeit("relief")
    # 16.11.2026 KAMERA-VORAUSWAHL je Fassade (Turm: 700 Kameras x 4 Waende rechneten > 2 h, die Verschmelzung sortierte Hunderte Proben je Zelle): je Fassade nur die --max-fotos besten
    # nach (gesehener Anteil der Stichprobe) / (Meter je Pixel), rein aus den K-Dateien (kein Bild laden). 0 = alle wie frueher.
    # 06.12.2026 ABW106 KAMERAWAHL JE HOEHENBAND (tools/kamera_baender.py): die globale Zahl allein liess obere Baender verhungern (Schwabentor f03 z >= 27: 0-1 von 37
    # Einzelorthos, f02 Gesims z 27,5: 8 von 28); jetzt reihum je Band die besten sehenden Kameras, Rest wie bisher global. RCPARK_KAMERA_BAENDER=aus = alter Weg.
    BAENDER = os.environ.get("RCPARK_KAMERA_BAENDER", "an") != "aus"
    if a.max_fotos > 0:
        import kamera_baender as KB
        def wahl(F):
            Xg_ = F["_S"][::61]; fin_ = np.isfinite(Xg_).all(1); Xg = Xg_[fin_]; n_ = np.array(F["n"] + [0.0]); wert = []
            innen_ = np.isfinite(F["_rel"][::61][fin_]) | F["_loch"][::61][fin_]; SI, MP = {}, {}
            GEO, MPA = {}, {}
            for nr_ in fotos:
                c_ = alle_k.get(nr_)
                if not c_: continue
                R0 = cv2.Rodrigues(np.asarray(c_["rvec"], float))[0]; tk_ = np.asarray(c_["t"], float); C0_ = -R0.T @ tk_; v_ = C0_ - Xg; d_ = np.linalg.norm(v_, axis=1); cw_ = (v_ @ n_) / d_; pc_ = Xg @ R0.T + tk_; z_ = np.maximum(pc_[:, 2], 1e-6)
                u_ = c_["f_px"] * pc_[:, 0] / z_ + c_["cx"]; w_ = c_["f_px"] * pc_[:, 1] / z_ + c_["cy"]; mpp_ = d_ / (c_["f_px"] * np.maximum(cw_, 1e-3))
                geo_ = (cw_ > math.cos(math.radians(a.max_winkel))) & (pc_[:, 2] > 1) & (u_ > 0) & (u_ < 2 * c_["cx"]) & (w_ > 0) & (w_ < 2 * c_["cy"]); ok_ = geo_ & (mpp_ < a.max_mpp)
                if not np.isfinite(d_).all() or d_.max() > 2000 or d_.min() < 0.5: continue      # unplausibler Standort (16.11.: eine 'gepruefte' Kamera stand 350 000 km entfernt und gewann wegen ihrer Schaerfe einen Platz)
                if geo_.sum() >= 3: GEO[nr_] = geo_; MPA[nr_] = mpp_
                if ok_.sum() >= 3: wert.append((float(ok_.mean()) / float(np.median(mpp_[ok_])), nr_)); SI[nr_] = ok_; MP[nr_] = mpp_
            glob_ = [n for _, n in sorted(wert, reverse=True)]
            if not BAENDER: F["_wahl"] = set(glob_[:a.max_fotos]); return
            # 06.12.2026 ABW106 AUFLOESUNG JE HOEHENBAND: zu wenige Kameras unter --max-mpp in einem Band (fein 0,02: Schwabentor f03 z >= 27 nur 2-4 von ~20 sehenden) ->
            # Grenze dieses Bandes so weit lockern, dass MIN_JE_BAND Kameras es sehen, hoechstens MPP_LOCKER x --max-mpp; je Zelle bleibt die Guete (cos/mpp) das Gewicht.
            F["_lim"] = KB.band_grenzen(GEO, MPA, Xg[:, 2], a.max_mpp, innen=innen_)
            if F["_lim"][1] is not None:
                lz_ = KB.grenze_bei(F["_lim"], Xg[:, 2]); SI = {k_: GEO[k_] & (MPA[k_] < lz_) for k_ in GEO}; SI = {k_: v_ for k_, v_ in SI.items() if v_.sum() >= 3}; MP = {k_: MPA[k_] for k_ in SI}
            F["_wahl"], ber_ = KB.band_wahl(SI, MP, Xg[:, 2], a.max_fotos, glob_, innen=innen_); F["kamerawahl_baender"] = ber_
            ber_["mpp_grenze_je_band"] = KB.grenzen_bericht(F["_lim"])
            print(f"  Kamerawahl je Hoehenband {F['_id']} - {ber_['global_n']} global + {ber_['zusatz']} fuer duenne Baender (Grenze {ber_['zusatz_grenze']}); je Band (z0:gewaehlt/Kandidaten, vorher) "
                  + " ".join(f"{x['z0']:.0f}:{x['gewaehlt']}/{x['kandidaten']},{x['global_allein']}" for x in ber_["baender"])
                  + (f"; KNAPP (weniger als {ber_['min_je_band']} trotz Kandidaten): z0 {ber_['knapp']}" if ber_["knapp"] else "")
                  + (f"; Aufloesung gelockert (z0: m/px) {ber_['mpp_grenze_je_band']}" if ber_["mpp_grenze_je_band"] else ""), flush=True)
        with ThreadPoolExecutor(max(1, min(len(fas), a.arbeiter))) as ex: list(ex.map(wahl, fas))
    else:
        for F in fas: F["_wahl"] = None
    # 23.11.2026 (Lauf 1122t, Sued-Wand verschmiert): Fotos mit schlechtester Deckungsgleichheit je Wand sperren (tools/wandbild_einigkeit.py ausschluss_vorschlag,
    # gesetzt von gesamtkette.seiten_wiederholen). Datei {"waende": [{"id", "n", "ohne": [nr]}]}; gilt nur fuer Wand mit gleicher Kennung UND gleicher Normale
    # (Innenwand-/Sicht-Orthos vergeben eigene f-Kennungen), sonst keine Wirkung.
    _sp = os.environ.get("RCPARK_ORTHO_SPERRE")
    if _sp and os.path.exists(_sp):
        for w_ in json.load(open(_sp)).get("waende") or []:
            for F in fas:
                if F["_id"] == w_.get("id") and float(np.dot(F["n"][:2], (w_.get("n") or [0, 0])[:2])) > 0.98:
                    F["_wahl"] = (set(fotos) if F["_wahl"] is None else F["_wahl"]) - set(w_.get("ohne") or []); F["fotos_gesperrt"] = sorted(set(w_.get("ohne") or []) & set(fotos))
                    print(f"  {F['_id']}: {len(F['fotos_gesperrt'])} Fotos gesperrt (uneinig, {os.path.basename(_sp)})", flush=True)
    if EBEN:
        for F in fas: strahl_anwenden(F)                                                            # 09.12.2026 G5/KET144 (siehe strahl_auf_koerper)
    import threading, render_kern as rk; GPU_SPERRE = threading.Lock(); m_alle = trimesh.util.concatenate([m, nb]) if nb is not None else m
    # 17.11.2026 (2) ZELLRECHNUNG AUF DER GPU (Nutzer: "warum so viel CPU, so wenig GPU"). Profil 1 cm: nach dem Strahlkern war der groesste Posten die Rechnung ueber ALLE Zellen je Foto und Fassade
    # (Blickvektor, Entfernung, Projektion, Bildrand, Aufloesung: ~35 s auf einem Kern), obwohl meist nur ein Teil der Zellen im Bild liegt. Die GPU rechnet dieselben Formeln in float64 und gibt nur die
    # Zellen im Bild zurueck; Strahlen (Embree), Glaetten (cv2) und Abtasten bleiben auf der CPU und rechnen wie bisher. Gleichheit: die GPU summiert Skalarprodukte in fester Reihenfolge, numpy ueber BLAS -
    # Unterschiede nur in der letzten Stelle (1e-16), wirksam nur genau an einer Schwelle. Gemessen 17.11.2026 mit tools/test_ortho_vergleich.py (ober_tvdr, 1 cm, 13 Fassaden, 111 Bilder mit
    # Einzelbildern/Abdeckung/Relief, 378 Mio. Werte): GPU-Weg und CPU-Weg beide BITGLEICH zur Referenz; 52 s -> 11-15 s (GPU) bzw. 27-29 s (--ohne-gpu). Das ist gemessen, nicht garantiert: nach Aenderungen
    # hier den Vergleich wiederholen (Grenze: groesste Abweichung <= 1 Graustufe, < 0,1 % der Werte). --ohne-gpu = alter Rechenweg. Kleine Aufgaben (< --gpu-ab Zellen, z. B. 5-cm-Laeufe) bleiben auf der CPU.
    GPU = dict(an=False, grund="--ohne-gpu" if a.ohne_gpu else ("--gpu-sicht" if a.gpu_sicht else (f"kleine Aufgabe ({n_zellen} Zellen < --gpu-ab {a.gpu_ab})" if gpu_klein else "")), zellen=n_zellen, paare=0, cpu_paare=0, cache=0, gpu_s=0.0, strahlen=0, block=GPU_BLOCK_START, halbiert=0)
    TEST_OOM_AB = int(os.environ.get("RCPARK_TEST_OOM_AB", "0") or 0)                               # nur Test (tools/test_ortho_oom.py): Speichermangel vortaeuschen, solange der Block groesser ist als dies
    if not a.ohne_gpu and not a.gpu_sicht and not gpu_klein:
        try:
            gpu_vor.join(); import torch
            if not torch.cuda.is_available(): raise RuntimeError("keine CUDA-Karte sichtbar")
            DEV = torch.device("cuda"); torch.cuda.set_per_process_memory_fraction(min(1.0, a.gpu_mb * 2 ** 20 / torch.cuda.get_device_properties(0).total_memory))
            FNg = torch.from_numpy(FN_ALLE).to(DEV); P0g = torch.from_numpy(P0_ALLE).to(DEV); float(FNg.sum()); GPU["an"] = True
        except Exception as e_:
            GPU["grund"] = f"{type(e_).__name__}: {str(e_)[:160]}"; print(f"ACHTUNG GPU nicht nutzbar ({GPU['grund']}) - Zellrechnung laeuft auf der CPU (langsamer, Ergebnis gleich)", flush=True)

    def gpu_aus(e_):                                                                                # nie still: Speicherfehler/Kartenfehler melden, Rest auf der CPU
        with GPU_SPERRE:
            if not GPU["an"]: return
            GPU["an"] = False; GPU["grund"] = f"{type(e_).__name__}: {str(e_)[:160]}"
            for F_ in fas: F_.pop("_Sg", None)
            GPU["cache"] = 0
            try: torch.cuda.empty_cache()
            except Exception: pass
        print(f"ACHTUNG GPU-Fehler nach {GPU['paare']} Foto-Fassaden-Paaren ({GPU['grund']}) - Rest der Zellrechnung auf der CPU (langsamer, Ergebnis gleich)", flush=True)

    def gpu_platz():
        """Bei Speichermangel (unter GPU_SPERRE): zwischengespeicherte Fassaden von der Karte, Cache-Grenze halbieren, Zuteiler leeren."""
        for F_ in fas: F_.pop("_Sg", None)
        GPU["cache"] = 0; GPU["cache_anteil"] = GPU.get("cache_anteil", 0.4) / 2
        torch.cuda.empty_cache()

    def oom_test(B):
        if TEST_OOM_AB and B > TEST_OOM_AB: raise torch.OutOfMemoryError(f"CUDA out of memory (Test RCPARK_TEST_OOM_AB={TEST_OOM_AB}, Block {B})")

    def fass_gpu(F):
        """Zellpunkte + Masken der Fassade auf der Karte (bleiben dort, solange alle zusammen hoechstens 40 % der Grenze belegen; sonst je Aufruf neu hochgeladen). Nur unter GPU_SPERRE rufen."""
        g = F.get("_Sg")
        if g is None:
            g = (torch.from_numpy(F["_S"]).to(DEV), torch.from_numpy(F["_loch"]).to(DEV), torch.from_numpy(np.isfinite(F["_rel"]) | F["_loch"]).to(DEV)); nb_ = g[0].numel() * 8 + 2 * len(g[1])
            if GPU["cache"] + nb_ <= GPU.get("cache_anteil", 0.4) * a.gpu_mb * 2 ** 20: F["_Sg"] = g; GPU["cache"] += nb_
        return g

    def lim_gpu(F, zt):
        """Aufloesungsgrenze je Zelle auf der Karte (Hoehenband, kamera_baender.band_grenzen); ohne Lockerung der Skalar --max-mpp."""
        L_ = F.get("_lim")
        if not L_ or L_[1] is None: return a.max_mpp
        if "_limg" not in F: F["_limg"] = torch.tensor(L_[1], dtype=zt.dtype, device=zt.device)
        b_ = torch.clamp(torch.floor(zt / L_[2]).long() - int(L_[0]), 0, len(L_[1]) - 1); return F["_limg"][b_]

    def zellen_gpu(F, Cw, tr, R, t, f, cx, cy, k1, W, H):
        """Stufe 1 auf der GPU: Zellen der Fassade, die im Foto liegen. Rueckgabe None (< 200 Zellen), "standort" (Kamera unplausibel), False (GPU inzwischen aus) oder
        ein Zustand (Tensoren idx, v, dist, cosw, mpp, px auf der Karte; `dirs32` = Strahlrichtungen float32 als numpy fuer Embree). Formeln wie paar_cpu, Skalarprodukte ausgeschrieben."""
        T = torch; n = F["n"] + [0.0]; cgr = math.cos(math.radians(a.max_winkel)); Rl = np.asarray(R, float).tolist(); tl = np.asarray(t, float).tolist(); Cl = np.asarray(Cw, float).tolist(); trl = np.asarray(tr, float).tolist(); teile = []
        with GPU_SPERRE:                                                                             # eine Rechnung zur Zeit: die Karte ist geteilt, der Speicher bleibt klein (ein Block von 1,5 Mio. Zellen ~ 0,35 GB)
            if not GPU["an"]: return False
            tg_ = time.time()

            def rechnen(B):                                                                          # B = Zellen je Block (bei Speichermangel halbiert, Ergebnis gleich: Formeln je Zelle, Teile in Reihenfolge)
                Sg = fass_gpu(F)[0]; teile = []
                for s0 in range(0, len(Sg), B):
                    oom_test(B); X = Sg[s0:s0 + B]; x0, x1, x2 = X[:, 0], X[:, 1], X[:, 2]
                    v0, v1, v2 = Cl[0] - x0, Cl[1] - x1, Cl[2] - x2; dist = T.sqrt(v0 * v0 + v1 * v1 + v2 * v2); cosw = (v0 * n[0] + v1 * n[1] + v2 * n[2]) / dist
                    q0, q1, q2 = x0 + trl[0], x1 + trl[1], x2 + trl[2]; c_ = [q0 * Rl[k_][0] + q1 * Rl[k_][1] + q2 * Rl[k_][2] + tl[k_] for k_ in range(3)]
                    z = c_[2]; xn = c_[0] / z; yn = c_[1] / z; s_ = 1 + k1 * (xn * xn + yn * yn); pu = f * xn * s_ + cx; pv = f * yn * s_ + cy
                    mpp = dist / (f * T.clamp(cosw, min=1e-3))
                    ok = (cosw > cgr) & (z > 1) & (pu >= 0) & (pu < W - 1) & (pv >= 0) & (pv < H - 1) & (mpp < lim_gpu(F, x2)); j = T.nonzero(ok)[:, 0]
                    if len(j): teile.append((j + s0, T.stack([v0[j], v1[j], v2[j]], 1), dist[j], cosw[j], mpp[j], T.stack([pu[j], pv[j]], 1)))
                    del X, x0, x1, x2, v0, v1, v2, dist, cosw, q0, q1, q2, c_, z, xn, yn, s_, pu, pv, mpp, ok, j
                if sum(len(q_[0]) for q_ in teile) < 200: return None
                st = dict(zip(("idx", "v", "dist", "cosw", "mpp", "px"), (T.cat([q_[k_] for q_ in teile]) for k_ in range(6)))); del teile
                if not (np.isfinite(Cw).all() and bool(T.isfinite(st["dist"]).all()) and float(st["dist"].min()) > 0.5 and float(st["dist"].max()) < 2000): return "standort"
                st["dirs"] = -st.pop("v") / st["dist"][:, None]; st["d32"] = st["dirs"].to(T.float32); return st      # 05.12.2026: float32-Richtungen bleiben auf der Karte (Strahlen auf der GPU); numpy-Kopie nur fuer den Embree-Rueckfall (strahlen)
            st = mit_blockhalbierung(rechnen, GPU, gpu_platz); GPU["paare"] += 1
            if isinstance(st, dict): GPU["gpu_s"] += time.time() - tg_; GPU["strahlen"] += len(st["d32"])
            return st

    STRAHL = dict(gpu=os.environ.get("RCPARK_ORTHO_STRAHLEN_GPU", "0") == "1", tri=None, gpu_s=0.0, cpu_s=0.0, n_gpu=0, n_cpu=0, grund="" if os.environ.get("RCPARK_ORTHO_STRAHLEN_GPU", "0") == "1" else "Standard AUS (nicht bitgleich zu Embree; opt-in RCPARK_ORTHO_STRAHLEN_GPU=1, bis zur BAUWEISE-Gegenprobe)")

    def strahlen(st, Cw):
        """Erster Treffer je Sichtstrahl der Zellen im Foto: GPU (tools/strahl_gpu.py, Triton: Kachelliste + Moeller-Trumbore, ~15 ms je Million Strahlen) statt Embree auf der CPU
        (05.12.2026 LZ1: fenster_ortho_fein 'fotos' 77 s, GPU 0 %). Rueckgabe: Tensor auf der Karte (Dreiecksnummer, -1 = kein Treffer) oder, nach LAUTEM Fehler/Schalter 0, numpy vom Embree-Kern.
        Speichermangel -> Block halbiert (wie die Zellrechnung), anderer Fehler -> Rest dieses Laufs mit Embree."""
        t0_ = time.time(); n_ = len(st["d32"])
        if STRAHL["gpu"] and GPU["an"]:
            try:
                import strahl_gpu as SG
                with GPU_SPERRE:
                    if STRAHL["tri"] is None: STRAHL["tri"] = np.asarray(m_alle.triangles, np.float64)
                    qg = torch.full((n_,), -1, dtype=torch.int32, device=DEV)

                    def rechnen(B):
                        for s0 in range(0, n_, B):
                            oom_test(B); qg[s0:s0 + B] = SG.erster_treffer(Cw, st["d32"][s0:s0 + B], STRAHL["tri"], geraet=DEV)
                    mit_blockhalbierung(rechnen, GPU, gpu_platz)
                STRAHL["gpu_s"] += time.time() - t0_; STRAHL["n_gpu"] += n_; return qg
            except Exception as e_:
                if not (ist_oom(e_) or isinstance(e_, (RuntimeError, ImportError)) or type(e_).__module__.startswith("triton")): raise
                STRAHL["gpu"] = False; STRAHL["grund"] = f"{type(e_).__name__}: {str(e_)[:160]}"
                print(f"ACHTUNG Strahlen auf der GPU gescheitert ({STRAHL['grund']}) - Rest dieses Laufs mit Embree auf der CPU (langsamer, Ergebnis gleich)", flush=True)
        d32 = st["d32"].cpu().numpy(); q = erster_treffer(ray_alle, Cw, d32, roh=True); STRAHL["cpu_s"] += time.time() - t0_; STRAHL["n_cpu"] += n_; return q

    def sicht_gpu(F, st, q, Cw):
        """Stufe 2 auf der GPU: aus den Dreiecksnummern des Strahlkerns (q, -1 = kein Treffer) die sichtbaren Zellen. Rueckgabe None (< 200), False (GPU aus) oder (idx, px, mpp, guete) als numpy."""
        T = torch; Cl = np.asarray(Cw, float).tolist()
        with GPU_SPERRE:
            if not GPU["an"]: return False
            tg_ = time.time()

            def rechnen(B):                                                                          # in Bloecken ueber die Zellen im Bild (Formeln je Zelle: Ergebnis vom Block unabhaengig)
                _, lochg, relokg = fass_gpu(F); js = []; m_ = len(st["idx"])
                for s0 in range(0, m_, B):
                    oom_test(B); qg = (q[s0:s0 + B] if T.is_tensor(q) else T.from_numpy(q[s0:s0 + B]).to(DEV)).long(); tr_ = qg >= 0; qg = T.clamp(qg, min=0); nn = FNg[qg]; p0 = P0g[qg]; d = st["dirs"][s0:s0 + B]; dist = st["dist"][s0:s0 + B]
                    nen = d[:, 0] * nn[:, 0] + d[:, 1] * nn[:, 1] + d[:, 2] * nn[:, 2]; zae = (p0[:, 0] - Cl[0]) * nn[:, 0] + (p0[:, 1] - Cl[1]) * nn[:, 1] + (p0[:, 2] - Cl[2]) * nn[:, 2]
                    erster = T.where(tr_, zae / T.where(T.abs(nen) < 1e-12, T.full_like(nen, 1e-12), nen), T.full_like(nen, float("inf")))
                    ix = st["idx"][s0:s0 + B]; loch = lochg[ix]; sicht = (T.abs(erster - dist) < a.tol + 0.002 * dist) | (loch & (erster > dist - a.tol)); sicht &= relokg[ix]
                    js.append(T.nonzero(sicht)[:, 0] + s0); del qg, tr_, nn, p0, d, dist, nen, zae, erster, ix, loch, sicht
                j = T.cat(js) if js else T.zeros(0, dtype=T.long, device=DEV)
                if len(j) < 200: return None
                mpp = st["mpp"][j]; return st["idx"][j].to(T.int32).cpu().numpy(), st["px"][j].cpu().numpy(), mpp.cpu().numpy(), (st["cosw"][j] / mpp).to(T.float32).cpu().numpy()
            erg_ = mit_blockhalbierung(rechnen, GPU, gpu_platz); GPU["gpu_s"] += time.time() - tg_; return erg_

    def paar_cpu(F, nr, tief, Cw, tr, R, t, f, cx, cy, k1, W, H):
        """Rechenweg bis 17.11.2026 (numpy ueber alle Zellen, Formeln unveraendert). Rueckgabe None oder (idx, px, mpp, guete) wie sicht_gpu."""
        X = F["_S"]; n = np.array(F["n"] + [0.0]); v = Cw - X; dist = np.linalg.norm(v, axis=1); cosw = (v @ n) / dist
        px, z = projizieren(X + tr, R, np.asarray(t, float), f, cx, cy, k1)
        ok = (cosw > math.cos(math.radians(a.max_winkel))) & (z > 1) & (px[:, 0] >= 0) & (px[:, 0] < W - 1) & (px[:, 1] >= 0) & (px[:, 1] < H - 1)
        mpp = dist / (f * np.maximum(cosw, 1e-3)); ok &= mpp < (KB.grenze_bei(F["_lim"], X[:, 2]) if F.get("_lim") else a.max_mpp)
        if ok.sum() < 200: return None
        idx = np.where(ok)[0]
        if not (np.isfinite(Cw).all() and np.isfinite(dist[idx]).all() and dist[idx].min() > 0.5 and dist[idx].max() < 2000): print(f"  Kamera {nr} uebersprungen (Standort unplausibel: {Cw})", flush=True); return None
        if not a.gpu_sicht:
            dirs = -v[idx] / dist[idx, None]      # 17.11.2026: nur Dreiecksnummer vom Strahlkern holen und die Entfernung selbst rechnen (Profil: von 66 s Strahlzeit waren 44 s trimesh-Nacharbeit fuer die Trefferorte)
            ti, ri = erster_treffer(ray_alle, Cw, dirs)                                             # 17.11.2026 (2): Strahlkern direkt (siehe erster_treffer)
            erster = np.full(len(idx), np.inf); nn_ = FN_ALLE[ti]; nen = np.einsum("ij,ij->i", dirs[ri], nn_); erster[ri] = np.einsum("ij,ij->i", P0_ALLE[ti] - Cw, nn_) / np.where(np.abs(nen) < 1e-12, 1e-12, nen)
            sicht = np.abs(erster - dist[idx]) < a.tol + 0.002 * dist[idx]                           # erster Kamerastrahl-Treffer = die vorderste Flaeche der Zelle (sonst verdeckt)
        else:                                                                                         # 16.11.2026 (Aufgabenliste 1a): Sichtbarkeit ueber EIN Tiefenbild des Modells je Foto auf der GPU statt eines CPU-Strahls je Zelle
            if tief[0] is None:
                sk = min(1.0, 2400.0 / max(W, H)); Wr, Hr = int(W * sk), int(H * sk); te = np.asarray(t, float) + R @ tr
                with GPU_SPERRE: tief[0] = (np.asarray(rk.dreiecke_rastern(m_alle, R, te, f * sk, cx * sk, cy * sk, Wr, Hr)[0]), sk, Wr, Hr)
            T_, sk, Wr, Hr = tief[0]; pc = (X[idx] + tr) @ R.T + np.asarray(t, float); zc = pc[:, 2]; ui = np.clip((f * pc[:, 0] / zc + cx) * sk, 0, Wr - 1).astype(int); vi = np.clip((f * pc[:, 1] / zc + cy) * sk, 0, Hr - 1).astype(int)
            dmin = np.full(len(idx), np.inf)
            for du, dv in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):                                 # Nachbarpixel mitnehmen: an Kanten trifft der Pixelmittelpunkt sonst die Flaeche daneben
                d_ = T_[np.clip(vi + dv, 0, Hr - 1), np.clip(ui + du, 0, Wr - 1)]; d_ = np.where(d_ > 0, d_, np.inf); dmin = np.where(np.abs(d_ - zc) < np.abs(dmin - zc), d_, dmin)
            sicht = np.abs(dmin - zc) < a.tol + 0.002 * dist[idx]
        if not a.gpu_sicht: sicht |= F["_loch"][idx] & (erster > dist[idx] - a.tol)                   # Oeffnung: sichtbar, wenn der erste Treffer nicht VOR der Wandebene liegt
        sicht &= np.isfinite(F["_rel"][idx]) | F["_loch"][idx]                                        # ohne Modellflaeche ausserhalb der Fassade (Himmel/Nachbar) keine Farbe
        idx = idx[sicht]
        if len(idx) < 200: return None
        return idx.astype(np.int32), px[idx], mpp[idx], (cosw[idx] / mpp[idx]).astype(np.float32)

    def ein_foto(nr):
        K = json.load(open(FF.k_datei(a.objekt, obj, ROOT, nr))); kk = K["kamera"]; fd_ = __import__("pfade").repo_pfad(obj["fotos_dir"], ROOT); pf = glob.glob(os.path.join(fd_, nr + ".*")) or glob.glob(os.path.join(fd_, nr + "_*")) or __import__("pfade").foto_aus_k(kk)   # 28.11.2026: Zusatzfotos (kameras_zusatz.py: bild_datei, nicht im fotos_dir)   # 22.11.2026: repo_pfad = im Worktree-Schnelltest fehlende Fotos lesend aus dem Hauptordner   # 15.11.2026: Fotos heissen bei neuen Objekten <nr>.jpg (ohne das fand der Lauf 0 Fotos, 8 min umsonst)
        if not pf: return nr, None
        if "cx" in kk and "rvec" in kk:                                   # 16.11.2026 (Aufgabenliste 1a, Messung: nicht die Strahlen, das LADEN aller Fotos kostet): erst grob pruefen, ob das Foto irgendeine Fassade sieht
            R0 = cv2.Rodrigues(np.asarray(kk["rvec"], float))[0]; t0 = np.asarray(kk["t"], float); C0_ = -R0.T @ t0; sieht = False
            for F in fas:
                Xg = F["_S"][::97]; n_ = np.array(F["n"] + [0.0]); v_ = C0_ - Xg; d_ = np.linalg.norm(v_, axis=1); cw_ = (v_ @ n_) / d_; pc_ = Xg @ R0.T + t0; z_ = np.maximum(pc_[:, 2], 1e-6)
                u_ = kk["f_px"] * pc_[:, 0] / z_ + kk["cx"]; w_ = kk["f_px"] * pc_[:, 1] / z_ + kk["cy"]
                if ((cw_ > math.cos(math.radians(a.max_winkel))) & (pc_[:, 2] > 1) & (u_ > -50) & (u_ < 2 * kk["cx"] + 50) & (w_ > -50) & (w_ < 2 * kk["cy"] + 50) & (d_ / (kk["f_px"] * np.maximum(cw_, 1e-3)) < (KB.grenze_bei(F["_lim"], Xg[:, 2]) if F.get("_lim") else a.max_mpp))).sum() >= 3: sieht = True; break
            if not sieht or not any(F["_wahl"] is None or nr in F["_wahl"] for F in fas): return nr, None
        im = cv2.imread(pf[0]); H, W = im.shape[:2]; R, t, f, _, _ = FF.kamera_laden(K, obj, nr, ROOT, W, H)
        tr = np.asarray(kk.get("rahmen_verschiebung", [0, 0, 0]), float); cx, cy = float(kk.get("cx", W / 2)), float(kk.get("cy", H / 2)); k1 = float(kk.get("k1") or 0.0)
        Cw = -R.T @ np.asarray(t, float) - tr                                                        # Kamerazentrum im Modellrahmen
        erg = {}; weich = {}; tief = [None]
        # 24.11.2026 DRAHTMASKE (tools/drahtmasken.py; OHNE_DRAHTMASKE=1 aus): Oberleitung/Spanndraehte vor der Wand tragen nicht bei - die Zelle fuellen andere Fotos;
        # in den Einzelbildern (--einzeln, fassade_fein) bleibt sie schwarz = ungueltig. Rand 3 px gegen Weichzeichnen/Abtastung.
        dmask = __import__("drahtmasken").maske_fuer(pf[0], im, rand_px=3) if os.environ.get("OHNE_DRAHTMASKE", "0") != "1" else None
        # 29.11.2026 STOERMASKE (Laub/Menschen/Fahrzeuge vor der Wand, Befund fenster_f01): wie die Drahtmaske - diese Fotopixel fliessen nicht ins Wandbild (die Zelle
        # fuellen andere Fotos; Einzelbilder --einzeln: schwarz). RCPARK_STOERMASKE=aus = alter Weg; keine Maskendatei = wie bisher + Zaehler in fassade_ortho-Ausgabe.
        if SM_AN:
            sm_ = SS.roh_maske_fuer(SM_OBJ, nr, W, H, kk, os.environ.get("RCPARK_STOERMASKE_DIR"))
            if sm_ is None: SM_Z["fehlt"].append(nr)
            else:
                SM_Z["maskiert"] += 1
                if sm_.any(): dmask = sm_.astype(np.uint8) if dmask is None else ((dmask > 0) | sm_).astype(np.uint8)
        if dmask is not None and not dmask.any(): dmask = None
        for i, F in enumerate(fas):
            if F["_wahl"] is not None and nr not in F["_wahl"]: continue
            zl = False
            if GPU["an"]:
                try:
                    zl = zellen_gpu(F, Cw, tr, R, t, f, cx, cy, k1, W, H)
                    if isinstance(zl, str): print(f"  Kamera {nr} uebersprungen (Standort unplausibel: {Cw})", flush=True); zl = None
                    elif isinstance(zl, dict): zl = sicht_gpu(F, zl, strahlen(zl, Cw), Cw)
                except Exception as e_:                                                               # torch.OutOfMemoryError / CUDA-Fehler (geteilte Karte): melden, dieses Paar und den Rest auf der CPU
                    if not (isinstance(e_, RuntimeError) or "CUDA" in str(e_) or "memory" in str(e_).lower()): raise
                    gpu_aus(e_); zl = False
            if zl is False: zl = paar_cpu(F, nr, tief, Cw, tr, R, t, f, cx, cy, k1, W, H); GPU["cpu_paare"] += 1
            if zl is None: continue
            idx, px, mpp, guete = zl                                                                 # nur die sichtbaren Zellen (Felder laufen parallel zu idx)
            if dmask is not None:
                frei_ = dmask[np.clip(np.round(px[:, 1]).astype(int), 0, H - 1), np.clip(np.round(px[:, 0]).astype(int), 0, W - 1)] == 0
                if not frei_.all(): idx, px, mpp, guete = idx[frei_], px[frei_], mpp[frei_], guete[frei_]
                if len(idx) == 0: continue
            # 15.11.2026: Zelle groesser als der Fotopixel -> Foto vor dem Abtasten auf die Zellgroesse glaetten (sonst Aliasing: das 5-cm-Ortho des Kaufhauses war fleckig/koernig)
            sig_ = 0.4 * (F["raster"]["zelle"] / float(np.median(mpp))); sig_ = min(round(sig_ * 2) / 2.0, 6.0)      # 16.11.2026: gedeckelt - ein Foto mit sehr feiner Aufloesung (Tele/Nahaufnahme, f > 10 000 px) gab Sigma in den Hunderten: der Weichzeichner lief minutenlang auf EINEM Kern (Suedwand Turm > 240 s statt 25 s)
            if sig_ >= 1.0:
                if sig_ not in weich: weich[sig_] = cv2.GaussianBlur(im, (0, 0), sig_)
                col = bilinear(weich[sig_], px[:, 0], px[:, 1])
            else: col = bilinear(im, px[:, 0], px[:, 1])
            erg[i] = (idx, col, guete)
        return nr, erg

    zeit("kamerawahl")
    import stoer_sicht as SS; SM_AN = SS.modus() == "an"; SM_OBJ = os.path.basename(os.path.dirname(os.path.abspath(a.objekt))) if str(a.objekt).endswith(".json") else str(a.objekt); SM_Z = dict(maskiert=0, fehlt=[])
    with ThreadPoolExecutor(min(len(fotos), a.arbeiter)) as ex: alle = list(ex.map(ein_foto, fotos))
    if SM_AN: print(f"STOERMASKE Wandbild: {SM_Z['maskiert']} Fotos mit Maske, {len(SM_Z['fehlt'])} OHNE Maske" + (f" (z. B. {', '.join(SM_Z['fehlt'][:3])})" if SM_Z["fehlt"] else ""), flush=True)
    zeit("fotos")
    VG = dict(an=os.environ.get("RCPARK_ORTHO_VERSCHMELZEN_GPU", "1") != "0", erzwingen=os.environ.get("RCPARK_ORTHO_VERSCHMELZEN_GPU") == "erzwingen", block=8_000_000, halbiert=0, s=0.0, n=0)   # erzwingen: nur Tests (auch bei CPU-Zellrechnung)

    def beste_gpu(beitr, N, K):
        """Je Zelle die besten K Proben auf der GPU (tools/strahl_gpu.beste_je_zelle, gleiche Reihenfolge wie np.lexsort((-G, I))); Speichermangel -> Block halbiert.
        Rueckgabe (sel, cnt) oder None (Fehler -> LAUT, Rest dieses Laufs auf der CPU)."""
        t0_ = time.time()
        try:
            import strahl_gpu as SG; xs = [x[0] for _, x in beitr]; gs = [x[2] for _, x in beitr]
            with GPU_SPERRE:
                if not (GPU["an"] or VG["erzwingen"]): return None
                erg = mit_blockhalbierung(lambda B: SG.beste_je_zelle(xs, gs, N, K, B, vor=(oom_test if GPU["an"] else None)), VG, gpu_platz if GPU["an"] else (lambda: None))
            VG["s"] += time.time() - t0_; VG["n"] += sum(len(q) for q in xs); return erg
        except Exception as e_:
            if not (ist_oom(e_) or isinstance(e_, (RuntimeError, ValueError))): raise
            VG["an"] = False; VG["grund"] = f"{type(e_).__name__}: {str(e_)[:160]}"
            print(f"ACHTUNG Sortierung der Proben auf der GPU gescheitert ({VG['grund']}) - Rest dieses Laufs auf der CPU (langsamer, Ergebnis gleich)", flush=True); return None

    VZ = {}
    def vz(k, t_): VZ[k] = VZ.get(k, 0.0) + time.time() - t_      # Teilzeiten von verschmelzen (Summe ueber alle Faeden/Fassaden, nicht Wanduhr) -> Zeile 'Verschmelzen Teilzeiten'

    def verschmelzen(iF):
        i, F = iF
        r = F["raster"]; N = r["nu"] * r["nz"]; beitr = [(nr, e[i]) for nr, e in alle if e and i in e]
        F["fotos"] = {nr: dict(zellen=int(len(x[0])), guete_median=round(float(np.median(x[2])), 1)) for nr, x in beitr}
        img = np.zeros((N, 3), np.uint8); cnt = np.zeros(N, np.int32)
        if beitr:
            I = np.concatenate([x[0] for _, x in beitr]); Cc = np.concatenate([x[1] for _, x in beitr]); G = np.concatenate([x[2] for _, x in beitr])   # 20.11.2026 Speicher: Farben bleiben im Quelltyp bis NACH der Auswahl der besten k (1 cm, Turm: > 11,7 GB)
            med_ = [float(np.median(x[1].mean(1))) for _, x in beitr]; Mz = float(np.median(med_)) if med_ else 1.0      # 16.11.2026: Belichtung je Foto angleichen (Nachtaufnahme, Sonne/Schatten, s/w), sonst ist die
            _t = time.time(); gb_ = beste_gpu(beitr, N, a.beste) if (GPU["an"] or VG["erzwingen"]) and VG["an"] else None        # 05.12.2026 LZ1: Sortierung + beste k je Zelle auf der GPU (lexsort war 10 von 24 s je grosser Fassade)
            if gb_ is not None: sel, cnt[:] = gb_
            else:
                o_ = np.lexsort((-G, I)); Is = I[o_]; st = np.r_[0, np.where(np.diff(Is))[0] + 1, len(Is)]      # nur die Reihenfolge merken, keine sortierten Kopien aller Proben
                cnt[Is[st[:-1]]] = np.diff(st); rang = np.arange(len(Is), dtype=np.int32) - np.repeat(st[:-1].astype(np.int32), np.diff(st)); sel = o_[rang < a.beste]; del o_, rang, Is, st
            vz('lexsort', _t)
            # UNEINIGKEIT (16.11.2026, zweite Fassung): Streuung ueber die Fotos auf GROBEN Bloecken (~0,3 m), Belichtung je Foto angeglichen. Erste Fassung (je Zelle) schlug am Turm ueberall an
            # (25-31 Fotos je Zelle, cm-Versatz an Steinkanten = hohe Streuung) und war bei < 3 Fotos per Definition 0. Grob = "zeigen die Fotos dort dasselbe Ding" (Wand gegen Baum/Nachbarhaus).
            _t = time.time(); kb = max(1, int(round(0.3 / r["zelle"]))); nbz, nbu = -(-r["nz"] // kb), -(-r["nu"] // kb); Mb = np.full((len(beitr), nbz * nbu), np.nan, np.float32)
            for q_, ((_, x), m_) in enumerate(zip(beitr, med_)):
                bi = (x[0] // r["nu"] // kb) * nbu + (x[0] % r["nu"]) // kb; gg = x[1].mean(1) * float(np.clip(Mz / max(m_, 1.0), 0.4, 2.5)); c_ = np.bincount(bi, minlength=nbz * nbu)
                Mb[q_] = np.where(c_ >= 0.3 * kb * kb, np.bincount(bi, weights=gg, minlength=nbz * nbu) / np.maximum(c_, 1), np.nan)
            with np.errstate(all="ignore"): mdn = np.nanmedian(Mb, 0); mad = np.nanmedian(np.abs(Mb - mdn), 0) * 1.48      # MAD statt Streuung: eine Minderheit abweichender Fotos (Nacht, s/w, Gegenlicht) zaehlt nicht,
            ub = np.where(np.isfinite(Mb).sum(0) >= 2, np.nan_to_num(mad), 0).reshape(nbz, nbu)                               # ein Mosaik ohne Mehrheit schon (dritte Fassung; die Streuung schlug am Turm auf hellem Putz an)
            # STRUKTUR-UNEINIGKEIT (16.11.2026 spaet, vierte Fassung, eigene Karte struktur_<id>.png): die Helligkeitskarte trennt saubere Wand und Mosaik nicht (Turm Sued 30, Zeile 18).
            # Hier je Foto ein 0,1-m-Bild, LOKAL normiert (Mittel/Streuung im 0,9-m-Fenster weg: Belichtung, Schatten, Nacht, s/w fallen heraus; glatter Putz wird ~0), dann MAD ueber die Fotos.
            # Wert x 100 als uint8: ~0-25 = Fotos zeigen dieselbe Struktur (oder alle nichts), > ~45 = verschiedene Dinge (Baum, Nachbarhaus, falsche Kamera).
            ks = max(1, int(round(0.1 / r["zelle"]))); sz, su = -(-r["nz"] // ks), -(-r["nu"] // ks); Ns = np.full((len(beitr), sz, su), np.nan, np.float32)
            for q_, (_, x) in enumerate(beitr):
                bi = (x[0] // r["nu"] // ks) * su + (x[0] % r["nu"]) // ks; c_ = np.bincount(bi, minlength=sz * su); da = (c_ >= 0.3 * ks * ks).reshape(sz, su)
                L_ = (np.bincount(bi, weights=x[1].mean(1), minlength=sz * su) / np.maximum(c_, 1)).reshape(sz, su).astype(np.float32); w_ = da.astype(np.float32); kk = (9, 9)
                n_ = np.maximum(cv2.blur(w_, kk), 1e-6); mu = cv2.blur(L_ * w_, kk) / n_; sd = np.sqrt(np.maximum(cv2.blur(L_ * L_ * w_, kk) / n_ - mu * mu, 0))
                Ns[q_] = np.where(da & (cv2.blur(w_, kk) > 0.5), (L_ - mu) / (sd + 6.0), np.nan)
            with np.errstate(all="ignore"): md_ = np.nanmedian(Ns, 0); st_ = np.nanmedian(np.abs(Ns - md_), 0) * 1.48
            st_ = np.where(np.isfinite(Ns).sum(0) >= 3, np.nan_to_num(st_), 0); st_ = cv2.blur(st_.astype(np.float32), (3, 3)); del Ns
            cv2.imwrite(os.path.join(a.aus, f"struktur_{F['_id']}.png"), cv2.resize(np.clip(st_ * 100, 0, 255).astype(np.uint8), (r["nu"], r["nz"]), interpolation=cv2.INTER_NEAREST))
            cv2.imwrite(os.path.join(a.aus, f"uneinig_{F['_id']}.png"), cv2.resize(np.clip(ub, 0, 255).astype(np.uint8), (r["nu"], r["nz"]), interpolation=cv2.INTER_NEAREST))
            vz('uneinigkeit', _t); I, Cc, G = I[sel], Cc[sel].astype(np.float32), G[sel]; del sel   # je Zelle die besten k (gleiche Reihenfolge wie vorher)
            # gewichteter Median je Kanal und Zelle, vektorisiert: Proben je Zelle nach Wert sortieren, kumulierte Gewichte, erster Wert >= halbes Gewicht
            def kanal(k_):
                key = I.astype(np.float64) * 512 + Cc[:, k_]; o2 = np.argsort(key, kind="stable"); Ik, Vk, Gk = I[o2], Cc[o2, k_], G[o2]
                Gk = Gk.astype(np.float64); cs = np.cumsum(Gk); start = np.r_[0, np.where(np.diff(Ik))[0] + 1]; tot = np.add.reduceat(Gk, start);   # 20.11.2026: float64 - die float32-Summe ueber das ganze Raster verlor ab ~1,7e7 Gewichte (falscher Median, Zellen ohne Treffer nahmen die letzte Probe)
                base = np.r_[0, cs[start[1:] - 1]] if len(start) > 1 else np.array([0.0])
                half = base + tot / 2; grp = np.repeat(np.arange(len(start)), np.diff(np.r_[start, len(Ik)])); ueber = cs >= half[grp]
                erst = np.full(len(start), -1); pos_ = np.where(ueber)[0]; g_ = grp[pos_]; first = np.r_[True, g_[1:] != g_[:-1]]; erst[g_[first]] = pos_[first]
                img[Ik[start], k_] = np.clip(Vk[erst], 0, 255).astype(np.uint8)
            _t = time.time()
            with ThreadPoolExecutor(3) as ex3: list(ex3.map(kanal, range(3)))
            vz('median_kanaele', _t)      # 17.11.2026 (2): die drei Farbkanaele nebeneinander (Sortieren gibt die Python-Sperre frei; jeder Kanal schreibt nur seine Spalte)
        img = WD.heben(img, cnt > 0)                                     # 06.12.2026 ABW105: dunkles Loch != 'kein Foto' (tools/wandbild_daten.py)
        tag = F["_id"]; cv2.imwrite(os.path.join(a.aus, f"ortho_{tag}.png"), img.reshape(r["nz"], r["nu"], 3))
        cv2.imwrite(os.path.join(a.aus, f"abdeckung_{tag}.png"), np.clip(cnt * 20, 0, 255).astype(np.uint8).reshape(r["nz"], r["nu"]))
        if a.einzeln:
            ed = os.path.join(a.aus, f"ortho_{tag}_einzeln"); os.makedirs(ed, exist_ok=True)
            for alt_ in glob.glob(os.path.join(ed, "*.png")): os.remove(alt_)     # 23.11.2026: Einzelbilder frueherer Laeufe weg (1122t f01: 69 Dateien, 31 gueltig; fassade_parsing/oeffnungen_aus_kanten lesen per glob ALLE)
            _t = time.time()
            def einzelbild(nx_):                                              # 05.12.2026 LZ1: PNG-Kodierung (cv2 gibt die Sperre frei) nebeneinander statt nacheinander; Pixel unveraendert
                nr, x = nx_; b_ = np.zeros((N, 3), np.uint8); b_[x[0]] = WD.heben(x[1]); cv2.imwrite(os.path.join(ed, f"{nr}.png"), b_.reshape(r["nz"], r["nu"], 3))
            with ThreadPoolExecutor(max(1, min(PNG_FAEDEN, len(beitr)))) as exp_: list(exp_.map(einzelbild, beitr))
            vz('einzelbilder_png', _t)
        F["id"] = tag; F["abdeckung_anteil"] = round(float((cnt > 0).mean()), 3); F["fotos_median_je_zelle"] = float(np.median(cnt[cnt > 0])) if (cnt > 0).any() else 0
        rl = F["_rel"].reshape(r["nz"], r["nu"]); cv2.imwrite(os.path.join(a.aus, f"relief_{tag}.png"), np.where(np.isfinite(rl), np.clip((rl + 10) * 1000, 1, 65535), 0).astype(np.uint16))   # mm + 10 m, 0 = kein Modell
        F["relief_png"] = f"relief_{tag}.png (uint16: (s + 10 m) in mm, 0 = keine Modellflaeche)"
        for _, e_ in alle:                                                     # 20.11.2026 Speicher: Proben dieser Fassade freigeben, sobald sie verschmolzen ist
            if e_: e_.pop(i, None)
        del F["_X"], F["_S"], F["_rel"], F["_loch"]; F.pop("_Sg", None); F.pop("_wahl", None); F.pop("_lim", None); F.pop("_limg", None); F.pop("_id", None); return (f"  {tag}: {F['flaeche_m2']:6.1f} m2, n=({F['n'][0]:+.2f},{F['n'][1]:+.2f}), {len(beitr):2d} Fotos, Abdeckung {F['abdeckung_anteil']:.0%}, Median {F['fotos_median_je_zelle']:.0f} Fotos/Zelle")
    _proben = [sum(len(e[i][0]) for _, e in alle if e and i in e) for i in range(len(fas))]; _neben = 3 if max(_proben, default=0) * 60 < 3e9 else 1   # ~60 Byte je Probe in der Spitze: ueber ~3 GB je Fassade nacheinander statt 3 nebeneinander
    if _neben == 1: print(f"Verschmelzen nacheinander (groesste Fassade {max(_proben) / 1e6:.0f} Mio. Proben)", flush=True)
    with ThreadPoolExecutor(max(1, min(len(fas), _neben))) as ex: bericht = list(ex.map(verschmelzen, enumerate(fas)))      # 17.11.2026 (2): bis zu 3 Fassaden nebeneinander (mehr = Arbeitsspeicher: je Fassade alle Proben aller Fotos)
    zeit("verschmelzen_schreiben"); GPU["weg"] = ("GPU" if GPU["an"] else "CPU") if not GPU["cpu_paare"] or not GPU["paare"] else "GPU, dann CPU"
    if GPU["paare"]: GPU["gpu_mb_spitze"] = round(torch.cuda.max_memory_reserved() / 2 ** 20)
    print(f"Zellrechnung: {GPU['weg']} ({GPU['paare']} Foto-Fassaden-Paare GPU, {GPU['cpu_paare']} CPU" + (f", {GPU['strahlen'] / 1e6:.0f} Mio. Sichtstrahlen, GPU-Rechenzeit {GPU['gpu_s']:.1f} s, GPU-Speicher Spitze {GPU['gpu_mb_spitze']} MiB" if GPU["paare"] else "") + (f", Block {GPU['halbiert']}x halbiert auf {GPU['block']} Zellen" if GPU["halbiert"] else "") + (f"; Grund CPU: {GPU['grund']}" if GPU["grund"] else "") + ")", flush=True)
    print(f"Sichtstrahlen: {STRAHL['n_gpu'] / 1e6:.1f} Mio. auf der GPU in {STRAHL['gpu_s']:.1f} s, {STRAHL['n_cpu'] / 1e6:.1f} Mio. Embree (CPU) in {STRAHL['cpu_s']:.1f} s" + (f"; Grund CPU: {STRAHL['grund']}" if STRAHL["grund"] else ""), flush=True)
    print(f"Verschmelzen Sortierung: {VG['n'] / 1e6:.0f} Mio. Proben auf der GPU in {VG['s']:.1f} s" + (f", Block {VG['halbiert']}x halbiert auf {VG['block']}" if VG['halbiert'] else "") + (f"; Grund CPU: {VG['grund']}" if VG.get('grund') else ""), flush=True)
    print("Verschmelzen Teilzeiten (s, Summe ueber Faeden): " + ", ".join(f"{k_} {v_:.1f}" for k_, v_ in VZ.items()), flush=True)
    print("Zeiten (s): " + ", ".join(f"{k_} {v_}" for k_, v_ in ZT.items()), flush=True)
    json.dump(dict(objekt=a.objekt, stl=None if EBEN else os.path.abspath(a.stl), zelle_m=a.zelle, tol_m=a.tol, max_mpp=a.max_mpp, fotos=fotos, fassaden=fas,
                   beste_k=a.beste, nachbarn_lod2=n_nb, verdecker_saum_m=SAUM, verdecker_selbstbau=VSB, messflaeche=a.messflaeche if not EBEN else "eben",
                   quelle="fassade_ortho.py: LoD2-Waende + K-Dateien (buendel_tor) + " + ("modellfreier Messkoerper (LoD2 flach + Wandversatz aus Fotokanten, unabhaengig vom vorigen Lauf)" if EBEN else "Sichtbarkeit gegen Stufenmodell") + " + LoD2-Nachbarn", sekunden=round(time.time() - t0, 1), zeiten_s=ZT, zellrechnung={k_: (round(v_, 1) if isinstance(v_, float) else v_) for k_, v_ in GPU.items() if k_ not in ("an", "cache", "cache_anteil")}),
              open(os.path.join(a.aus, "fassaden.json"), "w"), indent=1)
    print(f"{len(fas)} Fassaden, {len(fotos)} Fotos, {time.time() - t0:.0f} s"); print("\n".join(bericht))


if __name__ == "__main__":
    main()
