#!/usr/bin/env python3
"""fassaden_kette.py <objekt.json> --netz <mesh.npz> [--wand NAME ax ay bx by aussen_x aussen_y z1 ...] [--min_laenge 3] [--px 0.05] - Fassaden-Kette AUTOMATISCH je Wand.

Was am 15.11.2026 am Schwabentor von Hand lief, in einem Lauf (Nutzer: "Baue alles automatisch in die Pipeline, was irgendwie geht"):
  1. Waende: --wand (gemessene Wandgerade) oder alle Aussenkanten des LoD2-Grundrisses aus dach.json (>= --min_laenge), Hoehe bis hoechster Dachpunkt des Teils.
  2. Fotos je Wand automatisch waehlen (fotos_fuer_wand): Abdeckung der Wandflaeche x Aufloesung x Frontalitaet aus den K-Dateien, beste 3.
  3. relief_einsatz.py (Hoehenbild aus dem Netz, ab z 0, mit Oeffnungsmaske) -> relief/<wand>.npz
  4. relief_putz.py (Putz eben ueber die Fotofarbe) -> <wand>_putz.npz        (faellt weg, wenn kein Putz gefunden)
  5. steine_generieren.py (Loecher ausserhalb von Putz und Oeffnungen) -> <wand>_voll.npz
  5c. mit --fotosteine: steine_aus_foto.py --foto auto oberhalb --foto_ab -> <wand>_foto.npz (anbauen() setzt es vor das grobe Relief)
  5b. mit --fein SPARSE BILDER: tiefe_lokal.py fuer die Steinzone der Wand (1 cm, GPU) + relief_mischen.py -> <wand>_misch.npz (2 cm), wird von anbauen() vor das grobe Relief gesetzt.
  6. Bericht audit/fassaden_kette.json (Wand, Fotos, Loch-/Putz-/Generiert-Anteile) + je Wand das Bild relief/<wand>_voll.jpg zum ANSEHEN.
Im Generator: `from fassaden_kette import anbauen; koerper = anbauen(koerper, OBJ)` vereinigt alle *_voll.npz (nur innerhalb der nach aussen verschobenen Koerperhuelle).
17.11.2026 (kaufhaus_gk, Putzbau): (a) Wandflaeche je Kante aus den LoD2-Wandpolygonen (wand_flaeche): Hoehe = Wandoberkante statt First, Lochanteil nur in der freien Wand ohne Oeffnungen,
  angebaute Flaechen (Nachbar-LoD2 < 1 m davor) sind keine Fassade (Wand 'aus: Brandwand'); (b) LoD2-Nachbarn als Verdecker der Fotostufe (relief/nachbarn_lod2.stl);
  (c) QUADER-TOR (steine_aus_foto.py --tor, rc 5) vor Putzglaetten/Steine-Generieren: zeigt das beste Foto kein Fugenraster, bleibt das Netz-Relief roh (kleine Loecher glatt gefuellt), nichts wird generiert.
Grenzen: Auskragungen/Erker (Band 0,6 m) und regelmaessige Bauteile (Fenster, Boegen, Uhr) bleiben Sache von bauteile.py; generierte Steine sind ANNAHME.
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 03.12.2026 (Befund LZ1/KET37/KET38): OpenBLAS startet sonst 28 Faeden, die nach jedem
#   kleinen BLAS-Aufruf spinnen (freiraum_tor: CPU 731 -> 57 s, Wand 82 -> 72 s, JSON bitgleich) - die GPU-Wache sah "viele Kerne ohne GPU". Vor numpy setzen.
import sys, os, json, glob, argparse, subprocess, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); PY = "/media/oem/scan/venv-seg/bin/python"
# 08.12.2026 TOR78 (OBERSTE REGEL): Reliefplatten, deren Steinhoehe/Massstab aus dem Scan-Relief (Netz der dichten Wolke) kommt, tragen hoehe_quelle 'wolke'
# (bauweise_bilanz weist sie aus). Ersatz waere je Stein eine Fotomessung der Stirn-/Fugentiefe - bis dahin ehrlich: nicht gemessen -> Fotoauftrag.
HOEHE_FOTOAUFTRAG = ("Steinhoehe/Fugentiefe nicht fotogemessen (Scan-Relief): >= 3 scharfe Streiflicht-/Schraegfotos der Wand, dann Tiefe je Stein per "
                     "tools/foto_mass.py --tri (Stirn gegen Fuge) statt Scan")


def _gq_feld(werkzeug, fotos, **mass):
    """TOR78 (04.12.2026): {'gestalt_quelle': Foto-Messung} fuer einen Beleg, nur wenn >= gestalt_quelle.MIN_FOTOS Fotos das Urteil tragen; sonst {} (ehrlich ungemessen)."""
    if HIER not in sys.path: sys.path.insert(0, HIER)
    import gestalt_quelle as GQ
    g = GQ.messung(werkzeug, fotos=list(fotos or []), **mass)
    return {"gestalt_quelle": g} if GQ.gueltig(g)[0] else {}


def fotos_fuer_wand(od, a, b, n, z0, z1, k=3, max_winkel=65.0):
    """Beste Fotos fuer eine Wandflaeche: Anteil der 5 x 7 Rasterpunkte im Bild x Pixel je Meter x cos(Blickwinkel). Keine Verdeckungspruefung."""
    import cv2
    if HIER not in sys.path: sys.path.insert(0, HIER)                    # kamera_rahmen (Aufruf als Skript mit -I)
    a = np.array(a, float); b = np.array(b, float); G = np.array([[*(a + s * (b - a)), z] for s in np.linspace(0.08, 0.92, 5) for z in np.linspace(z0 + 0.08 * (z1 - z0), z1 - 0.08 * (z1 - z0), 7)]); c = G.mean(0); erg = []
    for f in glob.glob(os.path.join(od, "messprotokoll", "K-*.json")):
        K = json.load(open(f)).get("kamera")
        if not K or "rvec" not in K or not __import__("kamera_rahmen").kamera_ok(f, K, os.path.dirname(f)): continue      # 23.11.2026: alter Rahmen (kamera_rahmen.py)
        T_ = np.asarray(K.get("rahmen_verschiebung") or [0, 0, 0], float)        # 29.11.2026: Wandpunkte (Modellrahmen) in den Werkzeugrahmen der Kamera
        R = cv2.Rodrigues(np.array(K["rvec"]))[0]; t = np.array(K["t"]) + R @ T_; S = -R.T @ t; d = S - c; L = float(np.linalg.norm(d)); w = np.degrees(np.arccos(np.clip(d[:2] @ n / max(np.linalg.norm(d[:2]), 1e-9), -1, 1)))
        if w > max_winkel or L > 400: continue
        p = G @ R.T + t; ok = (p[:, 2] > 0); x = K["f_px"] * p[:, 0] / np.where(ok, p[:, 2], 1) + K["cx"]; y = K["f_px"] * p[:, 1] / np.where(ok, p[:, 2], 1) + K["cy"]
        ab = float((ok & (x > 0) & (x < 2 * K["cx"]) & (y > 0) & (y < 2 * K["cy"])).mean())
        if ab >= 0.4: erg.append((ab * min(K["f_px"] / L, 250.0) * np.cos(np.radians(w)), ab, os.path.basename(f)[2:-5]))
    erg.sort(reverse=True); return [e[2] for e in erg[:k]], erg[:k]


def waende_aus_lod2(od, min_laenge):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    D = json.load(open(os.path.join(od, "dach.json"))); teile = [Polygon(t["grundriss_uv"]).buffer(0) for t in D["teile"]]; U = unary_union(teile).buffer(0.05).buffer(-0.05)
    U = max(U.geoms, key=lambda g: g.area) if U.geom_type == "MultiPolygon" else U; zmax = max(float(t.get("beste", {}).get("first") or t.get("dom1_p95") or 10.0) for t in D["teile"])
    P = np.array(U.exterior.coords)[:-1]; m = np.array(U.centroid.coords[0]); W = []
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]; L = float(np.linalg.norm(b - a))
        if L < min_laenge: continue
        t = (b - a) / L; n = np.array([t[1], -t[0]]); n = n if (0.5 * (a + b) - m) @ n > 0 else -n
        W.append(dict(name="w%02d" % len(W), a=a.tolist(), b=b.tolist(), aussen=(0.5 * (a + b) + 10 * n).tolist(), z1=zmax))
    return W


_LOD2 = {}


def lod2_netze(objekt_json):
    """LoD2-Wandpolygone des eigenen Gebaeudes + Netz der Nachbargebaeude (Modellrahmen), je Objekt einmal. (None, None) ohne LoD2 oder wenn die Werkzeuge fehlen."""
    if objekt_json not in _LOD2:
        try:
            sys.path.insert(0, HIER); import fassade_ortho as FO; obj = json.load(open(objekt_json))
            _LOD2[objekt_json] = (FO.lod2_waende(obj)[0], FO.nachbarn_netz(obj)[0]) if obj.get("lod2", {}).get("id") else (None, None)
        except Exception as e: print(f"    LoD2-Wandflaechen nicht lesbar ({type(e).__name__}: {str(e)[:120]}) - Wandhoehe = Firsthoehe wie frueher", flush=True); _LOD2[objekt_json] = (None, None)
    return _LOD2[objekt_json]


def wand_flaeche(objekt_json, A, B, n, px, angebaut=1.0):
    """ECHTE Wandflaeche einer Grundrisskante (17.11.2026, kaufhaus_gk). Vorher galt fuer JEDE Wand 'z bis zum hoechsten Dachpunkt': an der Traufseite ist ueber der Traufe aber Dach.
    Folge am Kaufhaus: die Hauptfassade (Traufe 11,6 m, Feld bis 21 m) hatte '65 % Loecher' > 60 % -> das gute Netz-Relief (Arkaden, Fenster, Figuren) wurde als 'Netz deckt die Wand nicht' VERWORFEN
    und durch Foto-'Quader' ersetzt. Hier: LoD2-WallSurface-Polygone in der Wandebene (Normale < 8 Grad, Abstand < 0,4 m) als Maske im Reliefraster; z1 = ihre Oberkante.
    Dazu 'frei': Zellen, vor denen kein Nachbargebaeude (LoD2) naeher als `angebaut` m steht - angebaute Flaechen (Brandwand) sieht kein Foto, dort zeigte die Fotostufe das NACHBARHAUS.
    Rueckgabe (wand HxW bool, frei HxW bool, z1) im Raster von relief_einsatz (u 0.1..L-0.1, z 0..z1, Zeile 0 oben) oder None (kein LoD2 / keine passende Flaeche)."""
    import cv2
    W_, nb = lod2_netze(objekt_json)
    if not W_: return None
    A = np.asarray(A, float); B = np.asarray(B, float); L = float(np.linalg.norm(B - A)); t = (B - A) / L; pol = []
    for P in W_:
        c = P.mean(0); _, _, V = np.linalg.svd(P - c); pn = V[2][:2]
        if np.linalg.norm(pn) < 0.9 or abs(pn @ n) / np.linalg.norm(pn) < np.cos(np.radians(8.0)) or abs((c[:2] - A) @ n) > 0.4: continue
        u = (P[:, :2] - A) @ t
        if min(u.max(), L) - max(u.min(), 0.0) < 0.2: continue
        pol.append(np.c_[u, P[:, 2]])
    if not pol: return None
    z1 = float(max(q[:, 1].max() for q in pol)); u0 = 0.1; Wn = int(round((L - 0.2) / px)); Hn = int(round(z1 / px)); wand = np.zeros((Hn, Wn), np.uint8)
    if Wn < 2 or Hn < 2: return None
    for q in pol: cv2.fillPoly(wand, [np.c_[(q[:, 0] - u0) / px, Hn - q[:, 1] / px].round().astype(np.int32)], 1)
    wand = wand.astype(bool); frei = wand.copy()
    if nb is not None and wand.any():
        try:
            import trimesh, fassade_ortho as FO
            k = max(1, int(round(0.25 / px))); ii, jj = np.mgrid[0:Hn:k, 0:Wn:k]; uu = u0 + (jj + 0.5) * px; zz = (Hn - ii - 0.5) * px; n3 = np.array([n[0], n[1], 0.0])
            S0 = np.c_[(A[0] + uu * t[0]).ravel(), (A[1] + uu * t[1]).ravel(), zz.ravel()] - n3 * 0.3      # Start 0,3 m hinter der Ebene: die Nachbarwand liegt oft genau in der eigenen Wandebene
            RI = trimesh.ray.ray_pyembree.RayMeshIntersector if hasattr(trimesh.ray, "ray_pyembree") else trimesh.ray.ray_triangle.RayMeshIntersector
            ti, ri = FO.erster_treffer(RI(nb), S0, n3); zu = np.zeros(len(S0), bool)
            if len(ri): nn = np.asarray(nb.face_normals)[ti]; nen = nn @ n3; d_ = np.einsum("ij,ij->i", np.asarray(nb.triangles[:, 0])[ti] - S0[ri], nn) / np.where(np.abs(nen) < 1e-12, 1e-12, nen); zu[ri[(d_ >= 0) & (d_ < angebaut + 0.3)]] = True
            frei &= ~cv2.resize(zu.reshape(ii.shape).astype(np.uint8), (Wn, Hn), interpolation=cv2.INTER_NEAREST).astype(bool)
        except Exception as e: print(f"    Nachbarpruefung ausgefallen ({type(e).__name__}: {str(e)[:120]})", flush=True)
    return wand, frei, z1


def nachbarn_stl(objekt_json, rd):
    """LoD2-Nachbarn als STL im Massstab des Objekt-STL (fuer die Verdeckungspruefung von steine_aus_foto.py --stl). '' ohne LoD2."""
    nb = lod2_netze(objekt_json)[1]
    if nb is None: return ""
    f = os.path.join(rd, "nachbarn_lod2.stl"); m = nb.copy(); m.apply_scale(1000.0 / float(json.load(open(objekt_json)).get("stl_massstab", 87))); m.export(f); return f


def loecher_glatt(rel, zu, max_m2, px):
    """Kleine Loecher (rel == 0, nicht Oeffnung, in der Wand) aus der Umgebung auffuellen (gewichtetes Mittel, 15 cm) - fuer Waende OHNE Quaderwerk statt generierter Steine."""
    import cv2
    from scipy import ndimage as ndi
    lab, m = ndi.label(zu)
    if not m: return rel, 0.0
    gr = ndi.sum(zu, lab, np.arange(1, m + 1)) * px * px; klein = np.isin(lab, 1 + np.flatnonzero(gr < max_m2)); da = (rel != 0.0).astype(np.float32); neu = rel.copy()
    for _ in range(8):                                                    # von den Raendern nach innen
        offen = klein & (da == 0)
        if not offen.any(): break
        g = cv2.GaussianBlur(neu * da, (0, 0), 3.0); wg = cv2.GaussianBlur(da, (0, 0), 3.0); ok = offen & (wg > 0.05); neu[ok] = (g[ok] / wg[ok]); neu[ok & (neu == 0.0)] = 1e-4; da[ok] = 1.0
    return neu.astype(np.float32), float(klein.mean())


def putz_eben(rel, m, px, band=0.05, kachel=1.0):
    """Glatte Wandflaeche (Putz ohne Quaderwerk) aus dem Netz-Relief: Wandniveau = Median je 1-m-Kachel (3x3-Umgebung, nur Wandzellen m), bilinear;
    Zellen naeher als 'band' am Niveau = Wand -> genau auf das Niveau; Rest (Gewaende, Gesimse, Figuren, Pfosten) bleibt, Median 3x3 + Gauss 0,6 Zellen gegen Einzelspitzen.
    GRUND (kaufhaus_gk 17.11.2026, drei Bilder Foto | grob3 Hand | gk Kette): das rohe Netz (Rausch-Sigma 6,6 cm) machte die glatt verputzte Hauptfassade zu 'Brei',
    grob3 hatte glatte Wand + Teile. 5 cm = 0,6 mm bei 1:87 (ANNAHME: Putzunebenheit unter 5 cm ist Netzrauschen, kein Bauteil)."""
    import cv2
    from scipy import ndimage as ndi
    H_, W_ = rel.shape; k = max(2, int(round(kachel / px))); gy = np.arange(0, H_, k); gx = np.arange(0, W_, k); G = np.full((len(gy), len(gx)), np.nan)
    for i, y in enumerate(gy):
        for j, x in enumerate(gx):
            sl = (slice(max(0, y - k), y + 2 * k), slice(max(0, x - k), x + 2 * k)); v = rel[sl][m[sl]]
            if v.size > 20: G[i, j] = np.median(v)
    if np.isnan(G).all(): return rel, 0.0
    G = np.where(np.isnan(G), np.nanmedian(G), G); L = cv2.resize(G.astype(np.float32), (W_, H_), interpolation=cv2.INTER_LINEAR)
    flach = m & (np.abs(rel - L) < band); x = np.where(flach, L, rel); x = cv2.GaussianBlur(ndi.median_filter(x, 3).astype(np.float32), (0, 0), 0.6)
    return np.where(m, x, rel).astype(np.float32), float(flach.sum() / max(m.sum(), 1))


def wandniveau(rel, m, px, kachel=1.0):
    """Wandniveau je Zelle = Median je kachel-m-Kachel (3x3-Umgebung, nur Zellen m), bilinear (wie putz_eben; ohne cv2, laeuft auch in der Generator-Umgebung)."""
    from scipy.interpolate import RegularGridInterpolator
    H_, W_ = rel.shape; k = max(2, int(round(kachel / px))); gy = np.arange(0, H_, k); gx = np.arange(0, W_, k); G = np.full((len(gy), len(gx)), np.nan)
    for i, y in enumerate(gy):
        for j, x in enumerate(gx):
            sl = (slice(max(0, y - k), y + 2 * k), slice(max(0, x - k), x + 2 * k)); v = rel[sl][m[sl]]
            if v.size > 20: G[i, j] = np.median(v)
    if np.isnan(G).all(): return None
    G = np.where(np.isnan(G), np.nanmedian(G), G)
    if len(gy) < 2 or len(gx) < 2: return np.full((H_, W_), float(np.median(G)), np.float32)
    f = RegularGridInterpolator((gy + k / 2.0, gx + k / 2.0), G, bounds_error=False, fill_value=None)
    yy, xx = np.meshgrid(np.arange(H_), np.arange(W_), indexing="ij"); return f(np.c_[np.clip(yy.ravel(), gy[0] + k / 2.0, gy[-1] + k / 2.0), np.clip(xx.ravel(), gx[0] + k / 2.0, gx[-1] + k / 2.0)]).reshape(H_, W_).astype(np.float32)


def relief_bereinigen(f_in, f_out, ersetzt=(), band=0.05, lang=1.5, dick=0.45, erhalten=(), fuell=0.5):
    """RESTBREI WEG (17.11.2026 Runde 3, kaufhaus_gk: zwischen den Fenstern der Hauptfassade blieben nach putz_eben wellige Netzklumpen 5-30 cm stehen, Foto zeigt glatten Putz).
    Auf einem fertigen Relief (<wand>_voll.npz, Wand ohne Quaderwerk) jede Abweichung >= band vom Wandniveau (wandniveau) als zusammenhaengendes Stueck pruefen:
      BLEIBT, wenn linienhaft: waagerecht (Breite >= lang, Hoehe <= dick: Gesims, Band) oder senkrecht (Hoehe >= lang, Breite <= dick: Gewaende, Lisene)
              UND gerade (fuellt >= fuell seines Rahmens; wellige Breistreifen fuellen weniger),
              oder im Rechteck 'erhalten' (u0, u1, z0, z1 in Reliefkoordinaten).
      FAELLT (auf das Wandniveau), wenn klumpig (Netzrauschen, Figurenbrei) oder in einem Rechteck 'ersetzt' (dort baut der Generator das Bauteil aus Fotomassen:
              Fenster mit Gewaende, Balkon, Figuren, Laube - das Netz-Relief davor waere doppelt).
    ersetzt/erhalten = Liste (u0, u1, z0, z1) in Reliefkoordinaten (u entlang Z['t'] ab Z['a'], z absolut). Schreibt f_out (+ .jpg Schummerung), Rueckgabe dict Anteile.
    ANNAHME: linienhafte Formen im Netz sind echte Bauteile (Gesimse/Gewaende), Klumpen ohne Bauteil-Beleg sind Rauschen; Figuren kommen als eigene Bauteile (Klipsteile)."""
    from scipy import ndimage as ndi
    Z = dict(np.load(f_in)); rel = Z["rel"].astype(np.float32); px = float(Z["px"]); u0 = float(Z["u0"]); z0 = float(Z["z0"]); H_, W_ = rel.shape
    wand = Z["wand"] if "wand" in Z else np.ones_like(rel, bool); m = wand & ~Z["oeffnung"] & (rel > 0.0)
    L = wandniveau(rel, m & (rel > 0.011), px)
    if L is None: return dict(unveraendert=True)
    def recht(u_a, u_b, z_a, z_b):
        r = np.zeros_like(m); j0, j1 = int(max(0, (u_a - u0) / px)), int(min(W_, np.ceil((u_b - u0) / px))); i0, i1 = int(max(0, H_ - (z_b - z0) / px)), int(min(H_, np.ceil(H_ - (z_a - z0) / px)))
        if j1 > j0 and i1 > i0: r[i0:i1, j0:j1] = True
        return r
    ers = np.zeros_like(m); erh = np.zeros_like(m)
    for q in ersetzt: ers |= recht(*q)
    for q in erhalten: erh |= recht(*q)
    D = m & ~ers & (np.abs(rel - L) >= band); lab, n = ndi.label(D, np.ones((3, 3)))     # Stuecke OHNE die Bauteilflaechen beurteilen (sonst bleiben angeschnittene Reste eines 'senkrechten' Klumpens stehen)
    weg = np.zeros_like(m); n_lin = 0
    for k, sl in enumerate(ndi.find_objects(lab), 1):
        if sl is None: continue
        h = (sl[0].stop - sl[0].start) * px; b = (sl[1].stop - sl[1].start) * px; c = lab[sl] == k
        linie = ((b >= lang and h <= dick) or (h >= lang and b <= dick)) and c.mean() >= fuell     # gerade Leiste fuellt ihren Rahmen; welliger Brei-Streifen nicht
        if (erh[sl] & c).any() or linie: n_lin += 1; continue
        weg[sl] |= c
    weg = (weg | (ers & m)) & ~erh; weg = ndi.binary_dilation(weg, np.ones((3, 3), bool)) & m & ~erh   # Rand der Klumpen mit
    neu = np.where(weg, L, rel).astype(np.float32); neu[ers & m] = L[ers & m]; Z["rel"] = neu; np.savez_compressed(f_out, **Z)
    from PIL import Image
    lx = np.gradient(neu, px, axis=1); lz = np.gradient(neu, px, axis=0); g_ = (np.clip(0.7 - 0.5 * lx + 0.7 * lz, 0, 1) * 255).astype(np.uint8); im_ = np.stack([g_] * 3, -1)
    im_[~wand] = (90, 90, 90); im_[Z["oeffnung"] & wand] = (0, 60, 120); im_[weg & ~ers] = (im_[weg & ~ers] * 0.6 + np.array([120, 0, 0])).astype(np.uint8); im_[ers & m] = (im_[ers & m] * 0.6 + np.array([0, 0, 110])).astype(np.uint8)
    Image.fromarray(np.repeat(np.repeat(im_, 3, 0), 3, 1)).save(f_out[:-4] + ".jpg", quality=88)     # rotstichig = Brei entfernt, blaustichig = durch Fotobauteil ersetzt (beides auf Wandniveau)
    return dict(brei_weg=round(float((weg & ~ers).sum() / max(m.sum(), 1)), 3), ersetzt=round(float((ers & m).sum() / max(m.sum(), 1)), 3), linienhaft_behalten=n_lin)


def putz_glatt_anwenden(w, Z):
    """30.11.2026 (Blindpruefung wand1 Befund 14, Westwand w00: 'Kritzel'/Wasserflecken im Putz ueber dem Quadersockel): Putz glaetten nicht nur auf reinen
    Putzwaenden (quader False), sondern auch auf GEMISCHTEN Waenden (Quaderzone + Putz, relief_roh-Maske 'putz' = Wand ausserhalb der Steinzone). Das Netz-/Rasterrelief
    darf im Putz keine Gestalt erzeugen - nur Stein darf das (OBERSTE REGEL: Gestalt aus Fotokanten, nicht aus der Wolke). OHNE_PUTZ_GEMISCHT=1 = alter Stand.
    05.12.2026 (Fleck auto12050603#1, Sued w07): auch UNENTSCHIEDENES Quader-Tor (quader None) mit Putzmaske = gemischt. Vorher fiel w07 durch: kein Putzniveau,
    Relief ueber flaeche_relief auf den Fugengrund gesetzt -> Kachel 9 cm vor der Nachbarkachel, senkrechte Nahtstufe z 21-37 im glatten Putz (test_putz_gemischt d)."""
    if w.get("quader") is False: return True
    return w.get("quader") is not False and os.environ.get("OHNE_PUTZ_GEMISCHT") != "1" and "putz" in getattr(Z, "files", Z) and bool(np.asarray(Z["putz"]).any())


def putz_maske_glatt(M_, Z, w):
    """Putzmaske fuer relief_putz_glatt: auf gemischten Waenden (quader True oder unentschieden None) nur Zellen, die das Wandbild als Putz sieht UND die ausserhalb
    der Steinzone liegen (Stein bleibt Gestalt)."""
    if M_ is None or w.get("quader") is False or "putz" not in getattr(Z, "files", Z): return M_
    return np.asarray(M_, bool) & np.asarray(Z["putz"], bool)


def relief_roh(r0, r2, px, putz_band=0.05, steinzone=None):
    """Wand OHNE Quaderwerk: Netz-Relief unveraendert als <wand>_voll.npz. Kleine Loecher glatt, Oeffnungen (Loch mit Netz dahinter: Arkade, Tor) auf das tiefste Niveau (Ruecksprung statt Wandflaeche),
    'vorstand' = das ganze Relief so weit vor die Wandebene, dass sein tiefster Ruecksprung 1 cm davor liegt (hoechstens Klemme + 1 cm = 11 cm = 1,3 mm bei 1:87), OHNE den Ebenentrend des Netzes.
    GRUND (kaufhaus_gk 17.11.2026, Bild Modell neben Foto): die Netzflaeche lag im Mittel 1,5 cm HINTER der LoD2-Ebene - alles unter der Ebene verschwand im Grundkoerper, von Fenstern/Arkaden blieben nur
    ein paar Grate. Mit Trend waeren es 25-81 cm Vorstand geworden (LoD2-Ebene der Seitenstreifen 23-34 cm neben dem Netz, Neigung bis 10 cm/m) - die LAGE bleibt deshalb die des Grundkoerpers (LoD2),
    das Netz liefert nur die Form. Der Vorstand ist Darstellung, kein Mass (ANNAHME).
    steinzone = (zu, zo) m (steinzone_wandbild, 24.11.2026): Quaderzone einer sonst putzigen Wand - dort KEIN putz_eben (Buckel < 5 cm sind dort Stein, kein Rauschen;
    vorher war das Scan-Band der Sued-/Nordwand flach -> Mono-Relief fand keine Korrelation, rc 4), Maske 'putz' = Wand ausserhalb der Zone (Mono/Steine rechnen nur in der Zone)."""
    import cv2
    Zr = dict(np.load(r0)); H_, W_ = Zr["rel"].shape; wand = Zr["wand"] if "wand" in Zr else np.ones((H_, W_), bool); zu = (Zr["rel"] == 0.0) & ~Zr["oeffnung"] & wand
    Zr["rel"], gef = loecher_glatt(Zr["rel"], zu, 1.5, px); da = wand & (Zr["rel"] != 0.0); eben = 0.0
    zone = np.zeros((H_, W_), bool)
    if steinzone:
        zz_ = float(Zr["z0"]) + (H_ - 1 - np.arange(H_) + 0.5) * px; zone[(zz_ >= steinzone[0]) & (zz_ <= steinzone[1])] = True
        Zr["putz"] = wand & ~zone & ~Zr["oeffnung"]; Zr["steinzone"] = np.array(steinzone, float)
    if putz_band:                                                         # 17.11.2026 glatter Putz statt Netzrauschen (putz_eben); Steinzone bleibt roh
        if (da & ~Zr["oeffnung"] & ~zone).any(): Zr["rel"], eben = putz_eben(Zr["rel"], da & ~Zr["oeffnung"] & ~zone, px, band=putz_band)
        Zr["rel"][~da] = 0.0
    tief = float(Zr["rel"][da].min()) if da.any() else 0.0; vor = round(0.01 - tief, 3)
    loch = (Zr["rel"] == 0.0) & wand & ~Zr["oeffnung"]; neu = np.where(wand, Zr["rel"] + vor, 0.0); neu[Zr["oeffnung"] & wand] = 0.01      # Oeffnung = tiefster Ruecksprung; grosse Loecher = mittlere Wandflaeche; ausserhalb der Wand nichts
    Zr["rel"] = neu.astype(np.float32); Zr["loch"] = loch; Zr["generiert_anteil"] = 0.0; np.savez_compressed(r2, **Zr)
    try:                                                                  # 14.12.2026 nur Protokoll (Klassen-Audit): Trend/Lage, die dieses Relief schon verloren hat (aus r0) + Vorstand
        sys.path.insert(0, HIER); import projektion_verlust as _pv; tr_ = np.asarray(Zr["trend_je_m"], float) * 100 if "trend_je_m" in Zr else np.zeros(2)
        _pv.schreiben(r2, "relief_roh", dict(trend_cm_je_m=[round(float(tr_[0]), 2), round(float(tr_[1]), 2)], trend_hub_m=round(float(abs(tr_[0]) / 100 * W_ * px + abs(tr_[1]) / 100 * H_ * px), 4),
                      offset_m=round(float(Zr["ebene_abstand_m"]) if "ebene_abstand_m" in Zr else 0.0, 4), vorstand_m=vor))
    except Exception as e_: print(f"PROJEKTIONSVERLUST relief_roh Protokollfehler {e_!r}")
    lx = np.gradient(neu, px, axis=1); lz = np.gradient(neu, px, axis=0); im_ = cv2.cvtColor((np.clip(0.7 - 0.5 * lx + 0.7 * lz, 0, 1) * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR); im_[loch] = (0, 0, 255); im_[Zr["oeffnung"] & wand] = (120, 60, 0); im_[~wand] = (90, 90, 90)
    cv2.imwrite(r2[:-4] + ".jpg", cv2.resize(im_, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST))      # rot = Loch in der Wand (bleibt glatt), blau = Oeffnung (Ruecksprung), dunkelgrau = keine Wand (Dach, Himmel, Nachbar)
    return dict(gefuellt=round(gef, 3), generiert=0.0, vorstand=vor, ohne_trend=True, putz_eben=round(eben, 3), putz_band=putz_band)


_NETZ = {}


def netz_vorn(netz, r0, band=0.6, weit=2.0):
    """Maske 'vorn' ins Relief r0: Zellen, in denen das Netz VOR dem Suchband der Wand steht (band .. band + weit m vor der Ebene) = dort steht etwas vor der Wand (Erker, Balkon, Vordach;
    unten auch Marktstand/Baum). relief_einsatz.py kennt nur 'Netz dahinter' (Oeffnung). Fuer fenster_fuer_bau: ein erkanntes Fenster hinter einem Vorbau wird nicht in die Wand geschnitten."""
    import cv2
    if netz not in _NETZ: Zn = np.load(netz); _NETZ[netz] = Zn["V"].astype(np.float64)[Zn["F"]].mean(1)
    c = _NETZ[netz]; Z = dict(np.load(r0)); H, W = Z["rel"].shape; px = float(Z["px"]); u0 = float(Z["u0"]); z0 = float(Z["z0"]); uu = (c[:, :2] - Z["a"][:2]) @ Z["t"][:2]; dd = (c[:, :2] - Z["a"][:2]) @ Z["n"][:2]
    g = (uu > u0) & (uu < u0 + W * px) & (dd > band) & (dd < band + weit) & (c[:, 2] > z0) & (c[:, 2] < z0 + H * px); v = np.zeros((H, W), np.uint8)
    v[np.clip((H - 1 - (c[g, 2] - z0) / px).astype(int), 0, H - 1), np.clip(((uu[g] - u0) / px).astype(int), 0, W - 1)] = 1
    Z["vorn"] = cv2.morphologyEx(v, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)).astype(bool); np.savez_compressed(r0, **Z); return float(Z["vorn"].mean())


def fenster_widerlegt_anwenden(D, linien_json, iou_min=0.5):
    """Fenster, die linien_bauteile per Balkenkopf-PARALLAXE widerlegt hat (linien_auto.json fassaden.<fid>.fenster_widerlegt: Loch mit nur angenommener Tiefe,
    an dessen Stelle ein Mehrfoto-belegter Vorsprung steht), aus D[fid]['fenster'] nach D[fid]['fenster_widerlegt'] verschieben. 05.12.2026 (Fleck auto12051442#1:
    dunkle vorstehende Konsolen ueber der Uhr als Loch geschnitten). Zuordnung per IoU der Kaesten (Fotos-Mass, kein Objektwert). -> Anzahl verschoben."""
    try: LJ = json.load(open(linien_json)) if os.path.exists(linien_json) else {}
    except Exception as e: print(f"fenster_widerlegt_anwenden: {linien_json} nicht lesbar ({e}) - keine Widerlegung angewandt"); return 0
    def iou(a, b):
        iu = max(0.0, min(a["u1"], b["u1"]) - max(a["u0"], b["u0"])); iz = max(0.0, min(a["z1"], b["z1"]) - max(a["z0"], b["z0"]))
        s = iu * iz; v = (a["u1"] - a["u0"]) * (a["z1"] - a["z0"]) + (b["u1"] - b["u0"]) * (b["z1"] - b["z0"]) - s
        return s / v if v > 0 else 0.0
    n = 0
    for fid, W in ((LJ or {}).get("fassaden") or {}).items():
        wid = (W or {}).get("fenster_widerlegt") or []; F = D.get(fid) if isinstance(D, dict) else None
        if not wid or not isinstance(F, dict): continue
        bleib = []
        for fe in F.get("fenster", []):
            treff = [w for w in wid if iou(fe, w) >= iou_min]
            if treff: F.setdefault("fenster_widerlegt", []).append(dict(fe, widerlegt=treff[0].get("grund", "Balkenkopf-Parallaxe"))); n += 1
            else: bleib.append(fe)
        F["fenster"] = bleib
    return n


def fenster_gestrichen_anwenden(D, bestand_json):
    """Fenster auf einem vom Nutzer GESTRICHENEN Bauteil (bestand/bauteile.json 'gestrichen': Phantom mit Grund, Beleg-Bild, Freigabe) aus D[fid]['fenster']
    nach D[fid]['fenster_gestrichen'] verschieben (sichtbar, mit Grund). 17.12.2026 P-W (kurz_20261216_224400 und schon 205319): Stein im Putz f03 z 19,8,
    am 01.12. gestrichen, kam jeden Lauf aus schlitze_wandbild zurueck - die Streichung las nur der Waechter. Zuordnung = bauteil_bestand_waechter.gestrichen_deckt
    (dieselbe wie das ROT-Urteil, keine Sonderregel je Bauteil). -> Anzahl verschoben."""
    try: G = (json.load(open(bestand_json)).get("gestrichen") or []) if os.path.exists(bestand_json) else []
    except Exception as e: print(f"fenster_gestrichen_anwenden: {bestand_json} nicht lesbar ({e}) - Streichungen NICHT angewandt"); return 0
    G = [g for g in G if isinstance(g, dict) and isinstance(g.get("bauteil"), dict) and g["bauteil"].get("familie") == "fenster"]
    if not G or not isinstance(D, dict): return 0
    from bauteil_bestand_waechter import gestrichen_deckt
    n = 0
    for fid, F in D.items():
        if not isinstance(F, dict): continue
        bleib = []
        for fe in F.get("fenster", []):
            g = next((g for g in G if gestrichen_deckt(g["bauteil"], dict(fe, familie="fenster", fassade=fid))), None)
            if g: F.setdefault("fenster_gestrichen", []).append(dict(fe, gestrichen=f"{g.get('grund', '')}; {g.get('freigabe', '')}; Beleg {g.get('beleg', '')}")); n += 1
            else: bleib.append(fe)
        F["fenster"] = bleib
    return n


def fenster_fuer_bau(objekt_json, fenster_json, vorbau=0.3):
    """Erkannte Fenster (audit/fenster_auto.json) gegen das Netz-Relief der Wand pruefen -> audit/fenster_bau.json (Pfad zurueck; ohne Kette/Relief der unveraenderte Pfad).
    Ein 'Fenster', in dessen Rechteck auf > `vorbau` der Flaeche Netz VOR der Wand steht (Maske 'vorn' von netz_vorn: 0,6-2,6 m vor der Ebene), liegt hinter einem Vorbau (Erker, Balkon):
    es wird NICHT als Loch in die Wand geschnitten (kaufhaus_gk 17.11.2026: die zwei Eckerker der Hauptfassade standen als 2,3 m breite 'Fenster' in der Liste). Netz = Lage-Veto, kein Mass."""
    od = os.path.dirname(os.path.abspath(objekt_json)); B = os.path.join(od, "audit", "fassaden_kette.json")
    if not os.path.exists(fenster_json): return fenster_json
    D = json.load(open(fenster_json))
    n_wid = fenster_widerlegt_anwenden(D, os.path.join(od, "audit", "linien_auto.json"))
    n_gestr = fenster_gestrichen_anwenden(D, os.path.join(od, "bestand", "bauteile.json"))
    if n_gestr: print(f"fenster_fuer_bau: {n_gestr} Fenster auf vom Nutzer gestrichenem Bauteil NICHT gebaut (bestand/bauteile.json gestrichen -> audit/fenster_bau.json fenster_gestrichen)")
    n_wid += n_gestr   # beide verschieben Eintraege -> fenster_bau.json muss geschrieben werden
    if not os.path.exists(B):
        if not n_wid: return fenster_json
        aus = os.path.join(od, "audit", "fenster_bau.json"); json.dump(D, open(aus, "w"), indent=1, ensure_ascii=False)
        print(f"fenster_fuer_bau: {sum(len(F.get('fenster', [])) for F in D.values() if isinstance(F, dict))} Fenster zum Bauen, {n_wid} durch Balkenkopf-Parallaxe widerlegt (linien_auto.json)")
        return aus
    R = []
    for w in json.load(open(B))["waende"]:
        f = os.path.join(od, "relief", w["name"] + ".npz")
        if w.get("aus") or w.get("nur_foto") or not os.path.exists(f): continue
        Z = np.load(f); R.append((Z["a"], Z["t"], Z["n"], float(Z["u0"]), float(Z["z0"]), float(Z["px"]), Z["vorn"] if "vorn" in Z.files else np.zeros(Z["rel"].shape, bool), w["name"]))
    if not R: return fenster_json
    n_weg = 0
    for fid, F in D.items():
        o = np.array(F["o"], float); d = np.array(F["d"], float); n = np.array(F["n"], float)
        for fe in F.get("fenster", []):
            for A, t, nw, u0, z0, px, loch, name in R:
                if n @ nw[:2] < 0.95 or abs((o + 0.5 * (fe["u0"] + fe["u1"]) * d - A[:2]) @ nw[:2]) > 0.6: continue
                ua, ub = sorted(((o + fe["u0"] * d - A[:2]) @ t[:2], (o + fe["u1"] * d - A[:2]) @ t[:2])); H, W = loch.shape
                j0, j1 = int(max((ua - u0) / px, 0)), int(min((ub - u0) / px, W)); i0, i1 = int(max(H - (fe["z1"] - z0) / px, 0)), int(min(H - (fe["z0"] - z0) / px, H))
                if j1 - j0 < 2 or i1 - i0 < 2: continue
                fe["netz_davor"] = round(float(loch[i0:i1, j0:j1].mean()), 2); fe["wand"] = name
                if fe["netz_davor"] > vorbau: fe["vorbau"] = True; n_weg += 1
                break
        F["fenster_vorbau"] = [fe for fe in F.get("fenster", []) if fe.get("vorbau")]; F["fenster"] = [fe for fe in F.get("fenster", []) if not fe.get("vorbau")]
    aus = os.path.join(od, "audit", "fenster_bau.json"); json.dump(D, open(aus, "w"), indent=1, ensure_ascii=False); print(f"fenster_fuer_bau: {sum(len(F['fenster']) for F in D.values())} Fenster zum Bauen, {n_weg} hinter einem Vorbau (Netz vor der Wand) zurueckgestellt, {n_wid} durch Balkenkopf-Parallaxe widerlegt (linien_auto.json) -> {aus}")
    return aus


def koerper_flaeche(basis, a, t, n, felder, w_aussen=1.0, w_innen=-1.5, schritt=0.01):
    """Lage der Koerperflaeche vor einer Wandebene (a, t, n) messen: je Probe (u, z) die aeusserste Tiefe w, bei der ein 10-cm-Stab von w bis w_aussen den Koerper trifft
    (Halbierung). Liefert den Median der getroffenen Proben (Fensterloecher/Vorbauten fallen als Ausreisser heraus) oder None."""
    from manifold3d import Manifold as M_
    a = np.asarray(a, float); t = np.asarray(t, float); n = np.asarray(n, float); ws = []
    for u, z in felder:
        def trifft(w):
            k = M_.hull_points([[*(a + uu * t + ww * n), zz] for uu in (u - 0.05, u + 0.05) for ww in (w, w_aussen) for zz in (z - 0.05, z + 0.05)])
            return (basis ^ k).volume() > 1e-7
        if not trifft(w_innen): continue
        lo, hi = w_innen, w_aussen                       # trifft(lo) = True, trifft(hi) = False
        while hi - lo > schritt:
            m_ = 0.5 * (lo + hi)
            if trifft(m_): lo = m_
            else: hi = m_
        ws.append(lo)
    return float(np.median(ws)) if ws else None


def koerper_flaeche_neigung(basis, npz, anteile_u=(0.1, 0.3, 0.5, 0.7, 0.9), anteile_z=(0.3, 0.6, 0.9), z_band=None):
    """Steht die gebaute Koerperflaeche im Feld eines Reliefbilds SCHRAEG zur Wandebene? (29.11.2026, Grundkoerper aus Fotokanten R3: Westwand schwabentor-1122
    ~1 Grad gedreht, Relief/Gesims mit EINER Sondentiefe = am einen Ende versenkt.) Je u-Stelle Median der Stab-Sonden (koerper_flaeche), Gerade + Guard wie
    bauteile.wand_gerade_aus_sonden. -> ((m, u_ref), vermerk) fuer relief_einsatz.koerper(flaeche_neigung=...), sonst (None, vermerk). u_ref = Mitte der Sonden
    (dort gilt der Median von koerper_flaeche). RELIEF_PARALLEL=1 = alter Stand (immer parallel).
    z_band = (za, zb) (07.12.2026 ABW108): Sonden nur in diesem Hoehenband (relief_platte je Band der gestuften Wand), sonst ueber die ganze Bildhoehe."""
    if os.environ.get("RELIEF_PARALLEL") == "1" or not npz or not os.path.exists(npz): return None, ""
    from bauteile import wand_gerade_aus_sonden
    Z = np.load(npz); hh, ww = Z["rel"].shape; px = float(Z["px"]); u0, z0 = float(Z["u0"]), float(Z["z0"]); P_ = []
    zb0, zbh = (z0, hh * px) if z_band is None else (float(z_band[0]), float(z_band[1]) - float(z_band[0]))
    for fu in anteile_u:
        u_ = u0 + fu * ww * px; w_ = koerper_flaeche(basis, Z["a"], Z["t"], Z["n"], [(u_, zb0 + fz * zbh) for fz in anteile_z], schritt=0.002)   # fein: 1-cm-Raster gab 0,1 Grad Steigungsfehler
        if w_ is not None: P_.append((u_, w_))
    G_ = wand_gerade_aus_sonden(P_, (anteile_u[-1] - anteile_u[0]) * ww * px)
    if G_ is None or not G_["gedreht"]: return None, ("" if G_ is None else G_["vermerk"])
    return (G_["m"], u0 + 0.5 * ww * px), G_["vermerk"] + " - Relief folgt der gebauten Wand"


LAGE_RESERVE_M = 0.05   # m: so weit reicht die Platte mindestens HINTER die gebaute Flaeche (relief_einsatz klemmt bei -tiefe + 0,015; 5 cm > Sonden-Schritt 1 cm + Klemme)


def _lage_tiefe(fl_b, ng_b, Z, tiefe):
    """Zusatztiefe der Platte, damit sie hinter die GEBAUTE Flaeche reicht (18.12.2026 P0-C, test_relief_lage): relief_einsatz.koerper misst tiefe ab der
    npz-Wandebene a und klemmt die Oberflaeche auf >= -tiefe. Liegt die Wand (fl_b, mit Neigung am tiefsten Feldrand) tiefer, schwebte die Platte bei -tiefe
    vor ihr (Schwabentor f00 nach Eck-Silhouetten: a 0,53-0,57 m vor dem Koerper, tiefe 0,4 -> 0,13-0,19 m vor der Wand). tiefe None = Aufrufer ohne Angabe: 0."""
    if fl_b is None or tiefe is None: return 0.0
    f_min = float(fl_b)
    if ng_b:
        m_n, u_ref = (float(v) for v in ng_b); u0 = float(Z["u0"]); u1 = u0 + Z["rel"].shape[1] * float(Z["px"])
        f_min += min(m_n * (u0 - u_ref), m_n * (u1 - u_ref))
    return max(0.0, -f_min + LAGE_RESERVE_M - float(tiefe))


def relief_lage_tor(basis, platte, npz, korrekturen_json=None, sockel=0.005, rand=0.02):
    """BAU-TOR Relief-Lage (18.12.2026 P0-C): je Hoehenband der gebauten Wand Median(Plattenvorderkante - Koerperflaeche) aus Stab-Sonden (koerper_flaeche) an
    denselben Stellen. Grenze = P95 der Reliefhoehe ueber dem Putz (rel - putz_niveau, Wandzellen) + Sockel + rand. Ueber der Grenze = Platte haengt an einer
    anderen Lage als die gebaute Wand (Klasse: Oberflaechenplatte an alter/absoluter Lage). -> dict(ok, grenze_m, baender [{z0, z1, wand_m, platte_m, d_m}])."""
    Z = np.load(npz); rel = Z["rel"].astype(float); hh, ww = rel.shape; px = float(Z["px"]); u0, z0 = float(Z["u0"]), float(Z["z0"])
    niv = float(Z["putz_niveau_m"]) if "putz_niveau_m" in Z.files else 0.0
    mw = (Z["wand"] if "wand" in Z.files else np.ones(rel.shape, bool)) & ~(Z["oeffnung"] if "oeffnung" in Z.files else np.zeros(rel.shape, bool)) & np.isfinite(rel) & (rel != 0)
    grenze = round((float(np.percentile(rel[mw] - niv, 95)) if mw.any() else 0.0) + sockel + rand, 3)
    BD = [(z0, z0 + hh * px)]
    if korrekturen_json:
        from bauteile import wand_hoehenbaender
        BD = wand_hoehenbaender(korrekturen_json, Z["a"], Z["n"], z0, z0 + hh * px) or BD
    U_ = [u0 + fu * ww * px for fu in (0.3, 0.5, 0.7)]; erg = []
    for za, zb in BD:
        if zb - za < 0.3: continue
        F_ = [(u_, za + fz * (zb - za)) for u_ in U_ for fz in (0.3, 0.7)]
        w_ = koerper_flaeche(basis, Z["a"], Z["t"], Z["n"], F_); p_ = koerper_flaeche(platte, Z["a"], Z["t"], Z["n"], F_) if platte is not None else None
        erg.append(dict(z0=round(za, 2), z1=round(zb, 2), wand_m=None if w_ is None else round(w_, 3), platte_m=None if p_ is None else round(p_, 3),
                        d_m=None if w_ is None or p_ is None else round(p_ - w_, 3)))
    return dict(ok=all(b["d_m"] is None or b["d_m"] <= grenze for b in erg), grenze_m=grenze, baender=erg)


def relief_platte(basis, npz, fl, neig, bauen, korrekturen_json, sonden_npz=None, mit_neigung=True, tiefe=None):
    """Reliefplatte JE HOEHENBAND der gebauten Wand (07.12.2026, Befund ABW108 Schwabentor-1122: Turmkoerper ueber z 28,5 gestuft, die Platte stand mit EINER
    Flaeche je Wand (Median der Sonden, 2 von 3 Hoehen unten) oben 0,40 m vor der zurueckgesetzten Wand, die Ortsteine (Strahl auf die Platte) mit ihr - senkrechte
    Streifen + Leiste z 36 im Finder). bauen(flaeche, flaeche_neigung, tiefe_plus) -> Manifold (relief_einsatz.koerper mit allen uebrigen Argumenten des Aufrufers; tiefe_plus = so viel tiefer muss
    die Platte reichen, weil das Band hinter fl liegt).
    Baender = bauteile.wand_hoehenbaender (Bruchstellen der 'wandversatz_abschnitt', dieselbe Quelle wie turm_vektor.wand_teil); je Band wird die Koerperflaeche
    mit denselben Stab-Sonden wie fl gemessen (sonden_npz = Bild, auf dem fl gemessen wurde, sonst npz) und fl um den Unterschied verschoben (Putzniveau-/
    Fugengrund-Bezug des Aufrufers bleibt). Sprung < bauteile.WANDBAND_MIN_M in allen Baendern oder ohne Abschnitt: bauen(fl, neig) wie bisher.
    tiefe (18.12.2026 P0-C): Plattentiefe des Aufrufers (ab der npz-Ebene) - dann reicht jede Platte bis hinter die gebaute Flaeche (_lage_tiefe).
    -> (Manifold, Vermerk oder None)."""
    Z = np.load(npz) if npz and os.path.exists(npz) else None
    def _ein(fl_, ng_):
        dt_ = _lage_tiefe(fl_, ng_, Z, tiefe) if Z is not None else 0.0
        return bauen(fl_, ng_, dt_) if dt_ > 0 else bauen(fl_, ng_)
    if fl is None or not korrekturen_json or Z is None: return _ein(fl, neig), None
    from bauteile import wand_hoehenbaender, WANDBAND_MIN_M
    from manifold3d import Manifold as M_
    hh, ww = Z["rel"].shape; px = float(Z["px"]); z0 = float(Z["z0"])
    BD = wand_hoehenbaender(korrekturen_json, Z["a"], Z["n"], z0, z0 + hh * px)
    if len(BD) < 2: return _ein(fl, neig), None
    S = np.load(sonden_npz) if sonden_npz and os.path.exists(sonden_npz) else Z; sh, sw = S["rel"].shape; sp = float(S["px"]); su0, sz0 = float(S["u0"]), float(S["z0"])
    U_ = [su0 + fu * sw * sp for fu in (0.3, 0.5, 0.7)]
    roh = koerper_flaeche(basis, S["a"], S["t"], S["n"], [(u_, sz0 + fz * sh * sp) for u_ in U_ for fz in (0.3, 0.6, 0.9)])
    if roh is None: return _ein(fl, neig), None
    je = []
    for za, zb in BD:
        lo, hi = max(za, sz0), min(zb, sz0 + sh * sp)
        r_ = koerper_flaeche(basis, S["a"], S["t"], S["n"], [(u_, lo + fz * (hi - lo)) for u_ in U_ for fz in (0.25, 0.5, 0.75)]) if hi - lo > 0.1 else None
        je.append((za, zb, None if r_ is None else r_ - roh))
    if all(d is None or abs(d) < WANDBAND_MIN_M for *_, d in je): return _ein(fl, neig), None
    a = np.asarray(Z["a"], float); teile = None; txt = []
    for k, (za, zb, d) in enumerate(je):
        fl_b = fl + (d or 0.0)
        ng_b = koerper_flaeche_neigung(basis, npz, z_band=(za, zb))[0] if mit_neigung else None
        lo = -1000.0 if k == 0 else za; hi = 1000.0 if k == len(je) - 1 else zb
        # Platte reicht hinter die Band-Flaeche: relief_einsatz.koerper klemmt die Oberflaeche auf >= -tiefe (Lauf abw108-kurz1: f00 oben -0,807 klebte an -0,39)
        # 18.12.2026 P0-C: ausserdem bis hinter die GEBAUTE Flaeche (_lage_tiefe; f00 nach Eck-Silhouetten oben -0,816 bei tiefe 0,4 + 0,273 -> 0,15 m davor)
        p = bauen(fl_b, ng_b, max(0.0, fl - fl_b, _lage_tiefe(fl_b, ng_b, Z, tiefe))) ^ M_.cube([2000.0, 2000.0, hi - lo]).translate([a[0] - 1000.0, a[1] - 1000.0, lo])
        teile = p if teile is None else teile + p
        txt.append(f"z {za:.2f}-{zb:.2f}: {fl_b:+.3f} m" + ("" if d is not None else " (keine Sonde im Band, Wandflaeche)"))
    return teile, "Reliefplatte je Hoehenband der gestuften Wand (bauteile.wand_hoehenbaender, Koerperflaeche je Band gemessen): " + "; ".join(txt)


def flaeche_relief(basis, npz, grund=10):
    """Gemessene Koerperflaeche (m zur Wandebene) fuer EIN Reliefbild, so dass relief_einsatz.koerper(npz, flaeche=...) dessen Wandniveau genau auf den Grundkoerper legt.
    Proben im eigenen Feld des Reliefs (Mono z 0-10 m misst dort, wo es gebaut wird). Relief ohne Putzniveau: Niveau = Median der Wandzellen (relief_roh 'vorstand').
    24.11.2026 (Kette 1122u, Schwabentor Sued w05): Mono-/Misch-/Netzrelief der Quaderwaende wurden mit trend (Ausgleichsebene des Netzes) gebaut - die lag 0,23-0,26 m
    HINTER dem Grundkoerper (Wandversatz der Abweichungsschleife) -> 165 berechnete Steine im Koerper versenkt, Quaderzone glatt. RELIEF_NETZEBENE=1 = alter Stand (None)."""
    if os.environ.get("RELIEF_NETZEBENE") == "1" or not npz or not os.path.exists(npz): return None
    Z = np.load(npz); hh, ww = Z["rel"].shape; px = float(Z["px"]); u0, z0 = float(Z["u0"]), float(Z["z0"])
    fl = koerper_flaeche(basis, Z["a"], Z["t"], Z["n"], [(u0 + fu * ww * px, z0 + fz * hh * px) for fu in (0.3, 0.5, 0.7) for fz in (0.3, 0.6, 0.9)])
    if fl is not None:
        # Bezug = FUGENGRUND (Perzentil 'grund' der Wandzellen), nicht Putzniveau/Median: das Relief wird mit dem Koerper VEREINIGT, kann also keine Fugen in ihn schneiden.
        # Steht der Median (= Steinstirn einer Quaderzone) auf der Flaeche, liegen die Fugen im Koerper und die Wand ist glatt; Putzniveau war in w01_mono (1122u)
        # +0,14 m ueber dem Steinmedian -> Steine 14 cm im Koerper. relief_einsatz rechnet rel - niv + flaeche -> flaeche = fl + niv - Grund.
        rel = Z["rel"]; mw = (Z["wand"] if "wand" in Z.files else np.ones(rel.shape, bool)) & ~(Z["oeffnung"] if "oeffnung" in Z.files else np.zeros(rel.shape, bool)) & (rel != 0)
        bezug = float(np.percentile(rel[mw], grund)) if mw.any() else 0.0
        b3_ = flaeche_bezug_v3(Z, mw, npz)                                    # 18.12.2026 V3-Weg: Putzflaeche auf den Koerper, Steine davor (Turmecke f00: P10 = Rillengrund -> Putz +0,12 m vor der Wand)
        if b3_ is not None: bezug = b3_
        fl += (float(Z["putz_niveau_m"]) if "putz_niveau_m" in Z.files else 0.0) - bezug
    return fl


def flaeche_bezug_v3(Z, mw, pfad=None, min_putz=0.02):
    """Bezugshoehe (rel-Wert, der auf den Grundkoerper kommt) fuer eine Reliefdatei, deren Steinzone im V3-Weg VOR die Stirn-/Putzflaeche gelegt wurde
    (quader_raster: relief_stein_netz.zone_vor_m) - und allgemein fuer JEDE Datei mit stein_id und Putzzellen (Koordinator 18.12.: w01_mono_q_kb_kg f00
    putz_niveau_m 0,118 bei Wandmedian 0,004, P10 -0,046 -> Platte vor der Wand). Der Fugengrund (P10) liegt UNTER der Putzflaeche - als Bezug haengt er die
    Putzflaeche vor die Wand. Bezug = Median der Putz-/Nichtsteinzellen (>= min_putz der Wandzellen); V3-verschobene Datei fast nur Steine -> P5 der Steinzellen.
    Sonst / Schalter RCPARK_STEIN_V3WEG=0 -> None (alter P10-Weg, Nullkontrolle bytegleich)."""
    import json as _j
    if "stein_id" not in Z.files: return None
    if pfad is not None:
        import quader_raster as QR_
        if not QR_.stein_v3weg_an(pfad): return None
    rel = Z["rel"]; st = np.asarray(Z["stein_id"]) > 0
    if st.shape != rel.shape: return None
    if "putz" in Z.files and np.asarray(Z["putz"]).shape == rel.shape:   # 18.12.2026 Putzstufe z 9-10: Fugen-/Rampenzellen sind keine Putzflaeche (w01_mono_q_kb_kg:
        pm = mw & ~st & np.asarray(Z["putz"], bool)                        # Nichtstein-Median 0,8 cm, Putzmaske 11,9 cm -> Putz 10 cm vor dem Putz darueber)
        if pm.sum() >= min_putz * max(int(mw.sum()), 1): return float(np.median(rel[pm]))
    pz = mw & ~st
    if pz.sum() >= min_putz * max(int(mw.sum()), 1): return float(np.median(rel[pz]))
    try: q = _j.loads(str(Z["quader_raster"])) if "quader_raster" in Z.files else {}
    except Exception: q = {}
    v3_ = isinstance(q.get("relief_stein_netz"), dict) and q["relief_stein_netz"].get("zone_vor_m") is not None
    return float(np.percentile(rel[mw & st], 5)) if v3_ and (mw & st).any() else None


def kantenbeleg(f, objekt_json, art="Relief"):
    """Kettenstufe 'Kruemel ohne Kante weg' (24.11.2026, Lauf 1122w: Knochen-Blob Nord, Beulen im bemalten Putz Sued, Brunnen-Wulst): Relief f nur mit Tiefenbeleg in den
    triangulierten Fotokanten der Wandebene (putz_wandbild.relief_kanten_beleg). Quadersteine ('stein_id' des Quaderrasters) bleiben dem Wandbild ueberlassen.
    Rueckgabe (Pfad, Beleg-dict oder None). Ohne ebenen.json/passende Wandebene unveraendert (kein Urteil ohne Kantenstufe)."""
    from putz_wandbild import kanten_wand, relief_kanten_beleg, kanten_fotos
    ffn = fein_ordner(objekt_json); ej = os.path.join(os.path.dirname(ffn), "ebenen", "ebenen.json") if ffn else ""
    if not ej or not os.path.exists(ej) or not f or not os.path.exists(f): return f, None
    Z = np.load(f); K = kanten_wand(ej, Z)
    if K is None: return f, None
    am = (Z["stein_id"] > 0) if "stein_id" in Z.files else None
    dm = 0.0008 * float(json.load(open(objekt_json)).get("stl_massstab", 87))          # 0,8 mm Druckmass im Massstab
    fo = f[:-4] + "_kb.npz"
    try: inf = relief_kanten_beleg(f, fo, K, druck_min=dm, aus_maske=am)
    except Exception as e:
        print(f"    kantenbeleg {os.path.basename(f)}: FEHLER {type(e).__name__}: {str(e)[:160]} - Relief unveraendert", flush=True)
        if isinstance(e, (NameError, TypeError, AttributeError, IndexError, KeyError, ValueError)): _CODEFEHLER.append(f"kantenbeleg {os.path.basename(f)}: {type(e).__name__}: {str(e)[:120]}")
        return f, None
    if inf.get("unveraendert") or not inf.get("flach_m2"): return f, None
    print(f"    kantenbeleg {os.path.basename(f)}: {inf['flach_m2']} m2 ohne Kantenbeleg flach, {inf['belegt_m2']} m2 belegt, Koerper {inf['koerper']}", flush=True)
    return fo, dict(seite="wand", element=f"{art} {os.path.basename(f)}: {inf['flach_m2']} m2 Relief ohne Fotokanten-Beleg auf Wandniveau, {inf['belegt_m2']} m2 Tiefensprung belegt",
                    quelle="putz_wandbild.relief_kanten_beleg (triangulierte Fotokanten der Wandebene, ebenen.json)", koerper=inf["koerper"],
                    **_gq_feld("putz_wandbild", kanten_fotos(ej, Z), urteil="relief_kanten_beleg", flach_m2=inf["flach_m2"]),     # TOR78: Fotos der Kanten im Feld
                    hinweis=f"ANNAHME: Abweichung >= 5 cm ohne gleichsinnige Kantentiefe = Netz-/Mono-Kruemel (Gemaelde, Brunnen davor); schmaler als {dm * 100:.0f} cm nicht druckbar; Bild relief/{os.path.basename(fo)[:-4]}.jpg")


def kantenglatt(f, objekt_json, art="Relief"):
    """Kettenstufe 'Feinrauschen ohne Fotokante glaetten' (24.11.2026, Befund 1122x f00_wand erfunden 0,984): Struktur feiner als 0,8 mm H0 nur mit triangulierter
    Fotokante in tol oder Quaderraster-Beleg (tools/relief_kantenglatt.py). Laeuft auch auf Quaderwaenden (_voll ueber der Feinzone), die kantenbeleg nicht sieht.
    Rueckgabe (Pfad, Beleg-dict oder None); ohne Kantenstufe/bei sinkendem Fotokanten-Recall unveraendert. OHNE_KANTENGLATT=1 = alter Stand."""
    if os.environ.get("OHNE_KANTENGLATT") == "1" or not f or not os.path.exists(f): return f, None
    from putz_wandbild import kanten_wand, kanten_fotos
    from relief_kantenglatt import relief_kantenglatt
    ffn = fein_ordner(objekt_json); ej = os.path.join(os.path.dirname(ffn), "ebenen", "ebenen.json") if ffn else ""
    if not ej or not os.path.exists(ej): return f, None
    Zk_ = np.load(f); K = kanten_wand(ej, Zk_)
    if K is None: return f, None
    dm = 0.0008 * float(json.load(open(objekt_json)).get("stl_massstab", 87)); fo = f[:-4] + "_kg.npz"
    try: inf = relief_kantenglatt(f, fo, K, dm)
    except Exception as e:
        print(f"    kantenglatt {os.path.basename(f)}: FEHLER {type(e).__name__}: {str(e)[:160]} - Relief unveraendert", flush=True)
        if isinstance(e, (NameError, TypeError, AttributeError, IndexError, KeyError, ValueError)): _CODEFEHLER.append(f"kantenglatt {os.path.basename(f)}: {type(e).__name__}: {str(e)[:120]}")
        return f, None
    v, n_ = inf.get("vorher") or {}, inf.get("nachher") or {}
    if inf.get("unveraendert"):
        print(f"    kantenglatt {os.path.basename(f)}: unveraendert ({inf.get('grund')})", flush=True); return f, None
    print(f"    kantenglatt {os.path.basename(f)}: Modellkanten {v.get('modellkanten')} -> {n_.get('modellkanten')}, erfunden {v.get('erfunden')} -> {n_.get('erfunden')}, Recall {v.get('recall')} -> {n_.get('recall')}", flush=True)
    return fo, dict(seite="wand", element=f"{art} {os.path.basename(f)}: Feinrauschen ohne Fotokante geglaettet ({inf['geaendert_anteil'] * 100:.0f} % der Zellen, Fenster {inf['fenster_m'] * 100:.0f} cm)",
                    quelle="tools/relief_kantenglatt.py (triangulierte Fotokanten der Wandebene, ebenen.json; Quaderraster bleibt)", vorher=v, nachher=n_, rolle="vorgang",   # Bericht eines Glaett-Schritts auf vorhandener Platte, kein Bauteil (TOR84: nicht in BAUWEISE x/N)
                    **_gq_feld("putz_wandbild", kanten_fotos(ej, Zk_), urteil="relief_kantenglatt", geaendert_anteil=inf["geaendert_anteil"]),     # TOR78
                    hinweis=f"ANNAHME: Struktur feiner als {dm * 100:.0f} cm (0,8 mm H0) ohne Fotokante in 0,15 m = Netz-/Mono-Rauschen; Bild relief/{os.path.basename(fo)[:-4]}.jpg")


_FEIN_GEWARNT = set()


def teilbau_fremd_fein(o, q, daten):
    """28.11.2026 GUARD (Kette 1127b/1128a lasen das Wandbild des Teilbaus teil_tor_durchfahrt_20261126_203742 vom 26.11. statt des eigenen <daten>/fassade_fein):
    ausserhalb eines Teilbaus (RCPARK_TEILBAU != 1) gilt objekt.json 'fassade_fein' nur, wenn objekt.json KEINEN 'teilbau'-Marker traegt und der Pfad nicht unter
    rc-park_teilbau liegt. Sonst WARNUNG + None (fein_ordner nimmt dann <daten>/fassade_fein). -> q oder None."""
    if not q or os.environ.get("RCPARK_TEILBAU") == "1": return q
    if o.get("teilbau") or "rc-park_teilbau" in str(q).split(os.sep):
        if q in _FEIN_GEWARNT: return None
        _FEIN_GEWARNT.add(q); print(f"WARNUNG fein_ordner: objekt.json 'fassade_fein' = {q} stammt aus einem TEILBAU (Marker 'teilbau' {'ja' if o.get('teilbau') else 'nein'}) - im vollen Lauf "
              f"NICHT gelesen, Wandbild aus {daten}/fassade_fein. objekt.json bereinigen (Schluessel 'fassade_fein' und 'teilbau' entfernen)", flush=True)
        return None
    return q


def fein_ordner(objekt_json):
    """Ordner des feinen Wandbilds (Kettenstufe fenster: fassade_ortho --zelle 0.01 --einzeln -> <daten>/fassade_fein). objekt.json 'fassade_fein' (relativ zum Repo oder absolut)
    geht vor, sonst /media/oem/scan/rc-park_daten/<objektordner>/fassade_fein wie tools/gesamtkette.py. '' wenn nicht da."""
    od = os.path.dirname(os.path.abspath(objekt_json)); o_ = json.load(open(objekt_json)); q = o_.get("fassade_fein")
    q = teilbau_fremd_fein(o_, q, os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(od)))
    for p in ([q if os.path.isabs(q) else os.path.join(os.path.dirname(os.path.dirname(od)), q)] if q else []) + [os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(od), "fassade_fein")]:
        if os.path.exists(os.path.join(p, "fassaden.json")): return p
    return ""


def uhren_frei(od, Z, parallel=0.95, abstand=1.0):
    """Uhrscheiben aus audit/uhren_auto.json (tools/uhren_wandbild.py) als Kreise (u, z, r) im Relief-Raster Z, wenn ihre Fassade zu dieser Wand passt.
    Dort baut bauteile.uhren_aus_json das Zifferblatt - Netz-Relief davor waere doppelt (Nutzerbild 21.11.: Uhr nur flacher Kreis im Relief)."""
    f = os.path.join(od, "audit", "uhren_auto.json")
    if not os.path.exists(f): return []
    a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]; nw = np.asarray(Z["n"], float)[:2]; r = []
    for F in json.load(open(f)).values():
        o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float)
        if n @ nw < parallel: continue
        for U in F.get("uhren", []):
            p = o + float(U["u"]) * d
            if abs((p - a) @ nw) <= abstand: r.append((float((p - a) @ t), float(U["z"]), 0.5 * float(U["d_aussen"]) + 0.05))
    return r


def steinzone_oben(rel, putz, px, anteil=0.3, sockel=1.5, max_z=12.0):
    """Oberkante (m ueber z0) der Steinzone fuer die lokale Feinrechnung: Zeilen mit >= anteil echtem Nicht-Putz-Relief, zusammenhaengender Block von unten, hoechstens max_z.
    Unterste 'sockel' m zaehlen immer mit (Strassenrand, Sockel). 23.11.2026 (Kette 1122t, Schwabentor West w00): unten fehlte das Netz 1,55 m (Leerstreifen,
    darueber 2-4 Zeilen Uebergang mit 20-30 % Relief), die alte Schleife brach an der ersten Zeile nach 1,5 m ab -> 1,5 m < 2 m -> KEINE Feinrechnung,
    obwohl die Quaderzone 2-8,5 m zu 98 % Relief hat. Jetzt: es zaehlt der hoechste Steinblock, der im Sockel ODER hoechstens 'sockel' m darueber beginnt
    (Leerstreifen = fehlendes Netz, keine Putzgrenze); Putzzeilen (Putzmaske) beenden den Block wie bisher. Steine erst weiter oben -> wie bisher nur der Sockel."""
    rel = np.asarray(rel); H_ = rel.shape[0]
    pz = np.zeros_like(rel, bool) if putz is None else np.asarray(putz, bool)
    if pz.shape[0] < H_: pz = np.vstack([pz, np.zeros((H_ - pz.shape[0], pz.shape[1]), bool)])
    stein = (((rel != 0) & ~pz[:H_]).mean(1) >= anteil)[::-1]                  # Index 0 = unterste Zeile
    ns = int(round(sockel / px)); stein[:min(ns, H_)] = True                   # Sockel zaehlt immer mit (wie bisher)
    oben = min(ns, H_); i = 0                                                    # hoechstes Ende eines Steinblocks, der spaetestens 'sockel' m ueber dem Sockel beginnt
    while i < min(2 * ns, H_):                                                   # (einzelne Zufallszeilen im Uebergang sind kurze Bloecke - der hoechste zaehlt)
        if stein[i]:
            j = i
            while j < H_ and stein[j]: j += 1
            oben = max(oben, j); i = j
        else: i += 1
    return round(min(oben * px, max_z), 2)


def steinzone_wandbild(Z, objekt_json, min_hoehe=2.0):
    """QUADER-ENTSCHEIDUNG JE ZONE (24.11.2026): Hoehenband (zu, zo) m der Quaderzone von unten aus dem WANDBILD oder None.
    Stein = putz_wandbild.glatt_karte 'quader' (Mehrfoto-Feinstruktur der entzerrten Einzelfotos) im Reliefraster, Zone = quader_raster.steinzone_band
    (>= 30 % Steinzeilen an der Wand ohne Oeffnungen, Luecken < 1,5 m ueberbrueckt, Putzzeilen >= 30 % beenden sie). Anlass Schwabentor 1122u: Sued w06/w07 und Nord w02 unten Buckelquader bis zur
    Putzkante, darueber Putz mit Wandgemaelde - das Quader-Tor (steine_aus_foto, ganze Wand) sagte 'kein Fugenraster' -> ganze Wand glatt, Mono rc 4."""
    ffn = fein_ordner(objekt_json)
    if not ffn: return None
    sys.path.insert(0, HIER); from putz_wandbild import putz_auf_relief; from quader_raster import steinzone_band
    q = putz_auf_relief(Z, ffn, art="quader")
    if q is None: return None
    H_, W_ = np.asarray(Z["rel"]).shape; wz = np.ones((H_, W_), bool)
    if "wand" in Z and np.asarray(Z["wand"]).shape == (H_, W_): wz &= np.asarray(Z["wand"], bool)
    if "oeffnung" in Z and np.asarray(Z["oeffnung"]).shape == (H_, W_): wz &= ~np.asarray(Z["oeffnung"], bool)
    pz = putz_auf_relief(Z, ffn)                                           # glatter Putz laut Wandbild beendet die Zone (Wandgemaelde liest sich teils 'rau')
    b = steinzone_band(np.asarray(q, bool), wz, float(Z["px"]), float(Z["z0"]), putz=pz)
    return b if b and b[1] - b[0] >= min_hoehe else None


def wandende_ist_ecke(waende, w, ende, abstand=0.8, parallel=0.95):
    """Gebaeudeecke = Wandende ('a'/'b'), an dem KEINE gleichgerichtete Nachbarwand weiterlaeuft (Ende an Anfang innerhalb 'abstand' m, |cos| >= parallel).
    Wandabschnitte derselben Flucht (eine Fassade in mehrere LoD2-Stuecke zerlegt) sind so keine Ecke (21.11.2026, Eckquader-Erkennung)."""
    p = np.asarray(w[ende], float); d = np.asarray(w["b"], float) - np.asarray(w["a"], float); d /= np.linalg.norm(d) + 1e-9
    for v in waende:
        if v is w or v.get("name") == w.get("name"): continue
        e_ = np.asarray(v["b"], float) - np.asarray(v["a"], float); e_ /= np.linalg.norm(e_) + 1e-9
        if abs(float(e_ @ d)) < parallel: continue
        if min(np.linalg.norm(np.asarray(v["a"], float) - p), np.linalg.norm(np.asarray(v["b"], float) - p)) <= abstand: return False
    return True


def element_lage_an():
    """Schalter RCPARK_ELEMENT_LAGE (18.12.2026 Sammelblock messgeraete-sammel-1218): Standard AN - Eckquader/Feinrelief-Elemente tragen fNN + u0/u1;
    "0" = altes Format ohne Lage (Grundriss-Scheibe im Finder, gepaarte Gegenprobe)."""
    return os.environ.get("RCPARK_ELEMENT_LAGE", "1") not in ("", "0")


def eck_lage_fassade(Z, ende, breite, fassaden, parallel=0.95, abstand=1.0):
    """LAGE eines Eckquader-Streifens im Rahmen der Fassade aus fassaden.json (17.12.2026, Plan P-W Eckquader, Finder a76d78c6053d): das Element hiess nur
    'Eckquader Fassade w00' (Reliefwand, kein fNN) ohne u -> endmodell_tor.zonen_ableiten legte eine GRUNDRISS-SCHEIBE (ganzer Grundriss im z-Band) an und
    der Finder beschriftete jeden Fleck im Band als 'eckquader_z100-267' (Georgsbild-Malerei Nord, Nachbarhaus Ost, Wandbild Sued - alle 'Bauteil unsicher').
    Gleiche Klasse wie G5 09.12. (Ortsteine). Z = Relief-npz (a, t, n, u0, px, rel), ende 'anfang'/'ende', breite = Steinbreite ab der Ecke (m),
    fassaden = Liste aus fassaden.json. Fassade = parallel (n.n >= parallel) und Wandlinie im Median <= abstand m entfernt (wie quader_raster._fassade).
    -> dict(fassade, u0, u1) im u-Rahmen der Fassade (u = (xy - o) . d) oder None (keine passende Fassade: Aufrufer behaelt den alten Beleg)."""
    W = np.asarray(Z["rel"]).shape[1]; px = float(Z["px"]); u0 = float(Z["u0"]); u1 = u0 + W * px
    if not (breite > 0): return None
    return wand_lage_fassade(Z, *((u0, u0 + breite) if ende == "anfang" else (u1 - breite, u1)), fassaden, parallel=parallel, abstand=abstand)


def wand_lage_fassade(Z, ua, ub, fassaden, parallel=0.95, abstand=1.0):
    """LAGE eines Reliefwand-Bereichs (Wand-u ua..ub im Rahmen des Relief-npz Z: a, t, n, u0, px, rel) im Rahmen der Fassade aus fassaden.json.
    17.12.2026 (Plan P-W Feinrelief, Finder a76d78c6053d, STL kurz_20261217_164222): allgemeine Form von eck_lage_fassade - jedes Element, das nur die
    Reliefwand 'wNN' nennt (kein fNN, kein u im Fassadenrahmen), bekam in endmodell_tor.zonen_ableiten eine GRUNDRISS-SCHEIBE; 'Feinrelief Fassade w00 aus
    Einzelfotos (z 0..10)' stahl so 22 Flecken der ganzen Turmbasis (Durchfahrt innen, Nord-Galerie, Nachbarhaus West) als 'feinrelief_z0-100', die
    Feinreliefs w01..w07 blieben ungemessen ('Zonenname schon vergeben'). Fassade = parallel (n.n >= parallel) und Wandlinie im Median <= abstand m entfernt.
    -> dict(fassade, u0, u1) oder None (keine passende Fassade / leerer Bereich: Aufrufer meldet 'ohne Lage')."""
    a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]; nw = np.asarray(Z["n"], float)[:2]
    W = np.asarray(Z["rel"]).shape[1]; px = float(Z["px"]); u0 = float(Z["u0"])
    if not (ub > ua): return None
    xy = a[None, :] + (u0 + (np.arange(W) + 0.5) * px)[:, None] * t[None, :]; best = None
    for F in fassaden or []:
        if not all(k in F for k in ("o", "d", "n", "id")): continue
        n = np.asarray(F["n"], float)[:2]
        if float(n @ nw) < parallel: continue
        ab = float(np.median(np.abs((xy - np.asarray(F["o"], float)[:2]) @ n)))
        if ab <= abstand and (best is None or ab < best[0]): best = (ab, F)
    if best is None: return None
    F = best[1]
    uf = [float((a + u_ * t - np.asarray(F["o"], float)[:2]) @ np.asarray(F["d"], float)[:2]) for u_ in (ua, ub)]
    return dict(fassade=str(F["id"]), u0=round(min(uf), 3), u1=round(max(uf), 3))


_CODEFEHLER = []   # Programmierfehler in abgefangenen Teilschritten -> Stufe rot (wie Teilwerkzeug-Absturz)


def QR_v3_an(f):
    import quader_raster as Q_
    return Q_.stein_v3weg_an(f)


def quadern(f, objekt_json, Z_basis, art, ecken=(False, False), zone=None):
    """Quaderraster aus dem Wandbild auf ein gebautes Relief (tools/quader_raster.py, 21.11.2026): je Stein ebene Stirnflaeche (Median der Tiefe), druckbare Rillen.
    art: 'fein' (mono/misch, Steinzone unten), 'foto' (Fotorelief: nur wo es Stein ist), 'wand' (Wand ohne Quader-Tor: nur Steinzone von unten).
    Liefert (pfad, info) - pfad = f, wenn nichts zu tun ist (kein Wandbild, kein Raster) oder OHNE_QUADER_RASTER=1."""
    if os.environ.get("OHNE_QUADER_RASTER") == "1" or not f or not os.path.exists(f): return f, None
    ffn = fein_ordner(objekt_json)
    if not ffn: return f, None
    sys.path.insert(0, HIER); from quader_raster import quader_datei
    od = os.path.dirname(os.path.abspath(objekt_json)); Zf = np.load(f)
    kw = dict(vorn_quelle=dict(Z_basis) if Z_basis is not None and "vorn" in Z_basis.files else None, frei=uhren_frei(od, Zf))
    if art == "foto": kw["nur_in"] = np.asarray(Zf["rel"]) > (float(Zf["putz_niveau_m"]) if "putz_niveau_m" in Zf.files else 0.0) + 0.01
    if art == "wand": kw["zone_unten"] = tuple(zone) if zone else True       # zone = (zu, zo) aus dem Quader-Tor je Zone (fassaden_kette.json 'steinzone'), sonst Zaehlung der Steine
    if art == "wand" and QR_v3_an(f): kw["zone_unten"] = False             # 18.12.2026 V3-Weg: Steinzone = Wandbild-Quaderkarte, kein Band von unten (Sued w06: 94 Steine 'weg_zone')
    if any(ecken): kw["rand_ecke"] = tuple(ecken)                         # Eckquader am Gebaeudeende: Bloecke mit gemessener Hoehe/Laenge
    oa_ = os.path.join(od, "audit", "oeffnungen_auto.json")                # 21.11.2026 spaet: Boegen (Form/Lage aus Wandbild-Kanten) -> Keilsteine mit radialen Fugen
    if os.path.exists(oa_) and os.environ.get("OHNE_KEILSTEINE") != "1":
        try: kw["boegen"] = {fid: [x for x in F_.get("oeffnungen", []) if x.get("form", "gerade") != "gerade" and all(k in x for k in ("u", "breite", "kaempfer", "scheitel"))]
                             for fid, F_ in json.load(open(oa_)).items() if isinstance(F_, dict)}
        except Exception as e: print(f"    quader_raster: oeffnungen_auto.json nicht lesbar ({type(e).__name__}) - ohne Keilsteine", flush=True)
    try: p, info = quader_datei(f, ffn, **kw)
    except Exception as e:
        print(f"    quader_raster {os.path.basename(f)}: FEHLER {type(e).__name__}: {str(e)[:160]} - Relief unveraendert", flush=True)
        if isinstance(e, (NameError, TypeError, AttributeError, IndexError, KeyError, ValueError)): _CODEFEHLER.append(f"quader_raster {os.path.basename(f)}: {type(e).__name__}: {str(e)[:120]}")   # 22.11.2026: Lauf 1122a - UnboundLocalError fiel als Warnung durch, Stufe 'in Ordnung', Quader weg
        return f, None
    if p != f: print(f"    quader_raster {os.path.basename(f)}: {info.get('relief_steine')} Steine, Rillen {info.get('relief_rille_mm')} mm, Bild {os.path.basename(p)[:-4]}.jpg", flush=True)
    return p, (info if p != f else None)


def fotofeld_aus_wandbild(quelle, rfo, fab, objekt_json):
    """Fotostein-Feld z >= fab aus dem WANDBILD, wenn die Fotostufe 5c keine Fotodaten hatte (16.12.2026, Planschritt P-S Klasse C, Test tools/test_fotostein_ausfall.py).
    Anlass Kette 161602: w07 'STRENG: kein Ergebnis (kein Gegenfoto)' (die Einzelfoto-Paare stimmen auf 10-26 % ueberein) -> z 10-37 m nur Netz, obwohl das
    Wandbild (fassade_fein, 34 entzerrte Fotos) dort ein Lagenraster zeigt. Gestalt bleibt aus Fotos: Steinlage/Fugen = quader_raster auf dem Wandbild (beim Bau,
    fassaden_kette.quadern art 'foto'); hier nur der Traeger im Format von steine_aus_foto: Putzzellen (relief_putz) auf Putzniveau, Steinzellen auf
    max(Netz, Putzniveau + 2 cm) (ANNAHME wie steine_aus_foto: Steinstirn >= Putz + 2 cm). Gate: quader_raster muss im Feld ein Lagenraster finden, sonst nichts.
    -> dict(steine, fotos) und rfo geschrieben, oder dict(grund)."""
    ffn = fein_ordner(objekt_json)
    if not ffn: return dict(grund="kein Wandbild (fassade_fein)")
    Z = dict(np.load(quelle))
    if "putz" not in Z or "putz_niveau_m" not in Z: return dict(grund="Relief ohne Putzmaske")
    rel = np.asarray(Z["rel"], np.float64); H, W = rel.shape; px = float(Z["px"]); z0 = float(Z["z0"])
    zeilen = z0 + (H - 1 - np.arange(H) + 0.5) * px >= fab; k = int(zeilen.sum())
    if k * px < 2.0: return dict(grund=f"Feld ab z {fab:.1f} m niedriger als 2 m")
    for q_, v_ in list(Z.items()):
        if np.ndim(v_) == 2 and np.shape(v_) == (H, W): Z[q_] = np.asarray(v_)[zeilen]
    Z["z0"] = np.float64(z0 + (H - k) * px)                               # unten abgeschnitten, Oberkante (Bezug des Trends) bleibt
    niv = float(Z["putz_niveau_m"]); pz = np.asarray(Z["putz"], bool); r_ = np.asarray(Z["rel"], np.float64)
    Z["rel"] = np.where(pz, niv if abs(niv) > 1e-6 else 1e-4, np.where(r_ != 0, np.maximum(r_, niv + 0.02), 0.0)).astype(np.float32)
    sys.path.insert(0, HIER); from quader_raster import quader_auf_relief
    h_, info = quader_auf_relief(Z, ffn, nur_in=np.asarray(Z["rel"]) > niv + 0.01)
    if h_ is None: return dict(grund="Wandbild: " + str(info.get("grund")))
    Z.update(steine=np.int64(info.get("steine", 0)), fotos_einig=np.int64(info.get("fotos", 0)), fotofeld_quelle="wandbild", fein=np.ones(Z["rel"].shape, bool))
    np.savez_compressed(rfo, **Z)
    return dict(steine=int(info.get("steine", 0)), fotos=int(info.get("fotos", 0)))


def fotostufe(w, quelle, rfo, fab, lauf_, cmd, objekt_json, leer):
    """Stufe 5c einer Wand (fassaden_kette._wand) mit Buchfuehrung (16.12.2026, Planschritt P-S Klasse C): steine_aus_foto --streng im Feld z fab..z1.
    rc 0 + Datei -> foto_feld (quelle 'foto'). Sonst IMMER foto_feld_aus {rc, grund = letzte Meldung des Werkzeugs} - frueher stand der Ausfall nur im Log
    (161602: w05 rc 5, w07 rc 3, JSON ohne Grund). Fehlende Fotodaten (rc 2 'kaum Stein mit Fotodaten', rc 3 'kein Gegenfoto/zu grob/kein Foto') an einer
    Steinwand (quader nicht False, Netz da) -> Ersatz aus dem Wandbild (fotofeld_aus_wandbild). rc 5 (Foto-Mehrheit: kein Fugenraster) = Fotobefund, KEIN Ersatz:
    Fotos und Wandbild waeren uneinig -> fotostein_rot meldet die Wand mit Grund (Ursache klaeren, nicht bauen). lauf_(cmd, zeilen) -> rc; cmd None = Objekt-STL fehlt."""
    zl = []; rc = lauf_(cmd, zl) if cmd else None
    if rc == 0 and os.path.exists(rfo):
        Zr = np.load(rfo); w["foto_feld"] = [0.0, round(float(w["laenge"]), 2), fab, round(float(w["z1"]), 2)]; w["foto_steine"] = int(Zr["steine"])
        w["foto_feld_fotos"] = int(Zr["fotos_einig"]) if "fotos_einig" in Zr.files else 0; w["foto_feld_quelle"] = "foto"; return
    grund = (zl[-1].strip() if zl and zl[-1].strip() else (f"rc {rc} ohne Meldung" if cmd else "Objekt-STL fehlt (Verdeckung) - Stufe 5c nicht gelaufen"))
    w["foto_feld_aus"] = dict(rc=rc, grund=grund[:300])
    if rc in (2, 3) and w.get("quader") is not False and not leer:
        e_ = fotofeld_aus_wandbild(quelle, rfo, fab, objekt_json)
        if e_.get("steine"):
            w["foto_feld"] = [0.0, round(float(w["laenge"]), 2), fab, round(float(w["z1"]), 2)]; w["foto_steine"] = e_["steine"]; w["foto_feld_fotos"] = e_["fotos"]; w["foto_feld_quelle"] = "wandbild"
            w["foto_feld_aus"]["ersatz"] = f"Wandbild: {e_['steine']} Steine aus {e_['fotos']} entzerrten Fotos (quader_raster)"
        else: w["foto_feld_aus"]["wandbild"] = e_.get("grund")
    print(f"    FOTOSTEIN-FELD {w['name']} z {fab:.0f}-{float(w['z1']):.0f} m: Fotostufe rc {rc} ({grund[:120]})" + (f" -> {w['foto_feld_aus']['ersatz']}" if w["foto_feld_aus"].get("ersatz") else f" - Wandbild: {w['foto_feld_aus'].get('wandbild') or 'nicht versucht'}"), flush=True)


def fotostein_rot(W, foto_ab=10.0):
    """ROT-Zeilen (16.12.2026, Planschritt P-S Klasse C): Steinwand (Quader-Tor True oder ohne Urteil None, nicht 'aus') mit Feld ueber foto_ab + 2 m OHNE Fotostein-Feld.
    Grund aus foto_feld_aus (fotostufe); fehlt er (alte JSON, Stufe nie gelaufen), heisst die Zeile 'OHNE GRUND (stiller Eingabeverlust)'."""
    rot = []
    for w in W:
        if w.get("aus") or w.get("quader") is False or w.get("foto_feld"): continue
        fab = float(w.get("foto_ab", foto_ab))
        if float(w.get("z1") or 0.0) <= fab + 2.0: continue
        fa = w.get("foto_feld_aus")
        g_ = (f"Fotostufe 5c rc {fa.get('rc')}: {fa.get('grund')}" + (f"; Wandbild: {fa['wandbild']}" if fa.get("wandbild") else "")) if fa else "OHNE GRUND (stiller Eingabeverlust)"
        rot.append(f"FOTOSTEIN {w.get('name')}: {'Quader-Tor Stein' if w.get('quader') else 'Quader-Tor ohne Urteil'}, Fotostein-Feld z {fab:.0f}-{float(w['z1']):.0f} m fehlt - {g_}")
    return rot


def wand_vorbereiten(w, objekt_json, bereinigen=None):
    """Dateiteil von anbauen() fuer EINE Wand (24.11.2026, tools/bau_parallel.py): alle Relief-Umformungen, die nur Dateien lesen/schreiben (relief_bereinigen, Putz aus dem
    Wandbild, Vorbau flach, Kantenbeleg, Quaderraster) - kein Koerper. Jede Wand schreibt nur relief/<wand>_*.npz/.jpg, daher je Wand ein eigener Prozess moeglich.
    Die Stab-Sonde koerper_flaeche (braucht den Grundkoerper) bleibt im Generator: f_fl = Reliefdatei, an der sie messen soll (Stand nach dem Putz, vor Vorbau/Kantenbeleg,
    wie im alten Ablauf), None = keine Messung. Liefert dict(f, ff, fmo, fm, tf, feld_mo, hat_foto, mono_, f_fl, bel_a (vor der Sonde), bel_b (danach), codefehler)."""
    od = os.path.dirname(os.path.abspath(objekt_json)); B = os.path.join(od, "audit", "fassaden_kette.json"); n_cf = len(_CODEFEHLER)
    f = os.path.join(od, "relief", w["name"] + "_voll.npz")
    Z = np.load(f); n = Z["n"]; bel_a = []; bel_b = []; feld_mo = None
    fm = os.path.join(od, "relief", w["name"] + "_misch.npz"); tf = [tuple(w["fein_feld"])] if w.get("fein_feld") and os.path.exists(fm) else []
    ff = os.path.join(od, "relief", w["name"] + "_foto.npz"); hat_foto = bool(w.get("foto_feld")) and os.path.exists(ff)
    # 21.11.2026 (Kettenluecke 2, Nutzer: "was wir damals manuell gemacht haben, muss jetzt automatisch laufen"): Stufe 'mono' rechnet <wand>_mono.npz, gebaut wurde es nur von
    # Hand (schwab_v3_gen Z.85-95). Wie dort: Feld der Mono-Datei = tief_feld des groben Reliefs, Mono-Relief mit trend=True, rand_auslauf=False; die Feinrechnung (_misch)
    # steckt im Tiefpass der Mono-Datei und entfaellt dann. OHNE_MONO=1 schaltet ab.
    fmo = os.path.join(od, "relief", w["name"] + "_mono.npz"); mono_ = (w.get("mono") or {}).get("datei") and os.path.exists(fmo) and os.environ.get("OHNE_MONO") != "1"
    if mono_:
        zm_ = np.load(fmo); hm_, wm_ = zm_["rel"].shape; pm_ = float(zm_["px"]); feld_mo = (float(zm_["u0"]), float(zm_["u0"]) + wm_ * pm_, float(zm_["z0"]), float(zm_["z0"]) + hm_ * pm_); tf = [feld_mo]
    if bereinigen is not None and w.get("quader") is not True and not w.get("nur_foto"):
        def um(lst):
            r = []
            for W_, a_, b_, za, zb in lst:
                if isinstance(W_, str):                                      # ("rund", Mitte xy, Radius, z0, z1): senkrechter Zylinder (Erker) - auf JEDE nahe Wand projiziert
                    c_ = np.asarray(a_, float) - Z["a"][:2]
                    if abs(c_ @ n[:2]) <= b_ + 0.5: uc = c_ @ Z["t"][:2]; r.append((uc - b_, uc + b_, za, zb))
                    continue
                if W_.n @ n[:2] < 0.9 or abs((W_.a + 0.5 * (a_ + b_) * W_.t - Z["a"][:2]) @ n[:2]) > 1.5: continue
                ua, ub = sorted(((W_.a + a_ * W_.t - Z["a"][:2]) @ Z["t"][:2], (W_.a + b_ * W_.t - Z["a"][:2]) @ Z["t"][:2])); r.append((ua, ub, za, zb))
            return r
        f2 = os.path.join(od, "relief", w["name"] + "_rein.npz")
        info = relief_bereinigen(f, f2, um(bereinigen.get("ersetzt", [])), band=bereinigen.get("band", 0.05), lang=bereinigen.get("lang", 1.5), dick=bereinigen.get("dick", 0.45), erhalten=um(bereinigen.get("erhalten", [])))
        if not info.get("unveraendert"):
            f = f2; bel_a.append(dict(seite="wand", element=f"Relief Fassade {w['name']}: Restbrei auf Wandniveau, Bauteilflaechen ersetzt", quelle="fassaden_kette.relief_bereinigen (Netz-Relief, linienhafte Formen bleiben)",
                                      hinweis=f"ANNAHME: Klumpen ohne Bauteil = Netzrauschen; Brei weg {info['brei_weg'] * 100:.0f} %, durch Fotobauteile ersetzt {info['ersetzt'] * 100:.0f} %, {info['linienhaft_behalten']} linienhafte Stuecke behalten; Bild relief/{w['name']}_rein.jpg"))
    f_fl = None; v3qm_ = None
    import quader_raster as QR_
    if putz_glatt_anwenden(w, Z) and not w.get("nur_foto") and os.environ.get("OHNE_PUTZ_WANDBILD") != "1":
        # 21.11.2026 (Nutzerbild umgang_bau_ansicht, w02 Stadtseite): Putzwand ohne Quaderwerk. (a) 'Kruemel' auf dem glatten Putz = Netzrauschen auf texturarmem Putz
        # (39 % Netzloecher, Einzelzellen 5-15 cm daneben; putz_eben liess > 5 cm stehen). Putz jetzt aus dem WANDBILD (tools/putz_wandbild.py: mehrere entzerrte Einzelfotos
        # einig glatt) -> dort ein Niveau; die Uhrscheiben (audit/uhren_auto.json) baut bauteile.uhren_aus_json, dort ebenfalls Niveau.
        # (b) das Relief stand ohne Trend auf der LoD2-Ebene (+0,11 m Vorstand), die gemessene Koerperflaeche lag nach der Abweichungsschleife bei -0,15 m (Platte 0,26 m davor);
        # jetzt Putzniveau genau auf die gemessene Koerperflaeche (koerper_flaeche, im Generator). RELIEF_LOD2_EBENE=1 = alter Stand.
        ffn = fein_ordner(objekt_json)
        if ffn:
            from putz_wandbild import putz_auf_relief, relief_putz_glatt, wandbild_fotos
            Zp_ = np.load(f); M_ = putz_maske_glatt(putz_auf_relief(Zp_, ffn), Z, w)
            if M_ is not None and v3qm_ is None and QR_.stein_v3weg_an(f):   # 18.12.2026 V3-Weg: Wandbild-'quader' schlaegt Wandbild-'Putz' (Sued w06: Putz 42 % auf Quadermauerwerk)
                v3qm_ = QR_.quader_maske(Zp_, ffn)
            if M_ is not None and v3qm_ is not None and np.shape(v3qm_) == np.shape(M_):
                wid_ = int((np.asarray(M_, bool) & v3qm_).sum())
                if wid_: print(f"    V3-Weg {w['name']}: Putzmaske gegen Quaderkarte uneinig in {wid_ * float(Zp_['px']) ** 2:.1f} m2 - Quader gilt (kein Glaetten)", flush=True)
                bel_a.append(dict(seite="wand", rolle="bericht", element=f"V3-Weg {w['name']}: Putz/Quader uneinig {wid_ * float(Zp_['px']) ** 2:.1f} m2 -> Quader (Scan-Relief bleibt)", quelle="quader_raster.quader_maske (glatt_karte 'quader') gegen putz_wandbild"))
                M_ = np.asarray(M_, bool) & ~v3qm_
            if M_ is not None:
                f3 = os.path.join(od, "relief", w["name"] + "_glatt.npz"); info = relief_putz_glatt(f, f3, M_, frei=uhren_frei(od, Z))
                if not info.get("unveraendert"):
                    f = f3; bel_a.append(dict(seite="wand", element=f"Putz Fassade {w['name']} glatt aus dem Wandbild ({info['putz_anteil'] * 100:.0f} % der Wand, {info['frei']} Uhrfeld(er) frei)",
                                              quelle="tools/putz_wandbild.py: entzerrte Einzelfotos (fassade_fein/ortho_<fid>_einzeln), Putz = >= 3 Fotos sehen die Zelle und >= 60 % davon ohne Feinstruktur",
                                              **_gq_feld("putz_wandbild", wandbild_fotos(Zp_, ffn), urteil="putz_glatt", putz_anteil=info["putz_anteil"]),     # TOR78: Einzelfotos der Putzkarte
                                              putz_anteil=info["putz_anteil"], rausch_vorher_cm=info["rausch_vorher_cm"], hinweis=f"Netzrauschen auf dem Putz vorher {info['rausch_vorher_cm']} cm (Streuung); relief/{w['name']}_glatt.jpg ansehen"))
        if os.environ.get("RELIEF_LOD2_EBENE") != "1": f_fl = f
    if os.environ.get("OHNE_VORBAU_FLACH") != "1":
        # 21.11.2026 (Nutzerbild neben_eigen__IMG_20261106_113231: Wandgemaelde unter dem Vordach als Klumpen): hinter/unter Vorbauten Relief nur mit Tiefensprung in den
        # triangulierten Fotokanten der Wandebene (putz_wandbild.relief_vorbau_flach); gilt fuer das Netzrelief und das Fotorelief. OHNE_VORBAU_FLACH=1 = alter Stand.
        # 25.11.2026 (Kette 1122zf, Vordach "flach/kastig, unruhige Oberseite"): unter einem gebauten Walm-Vordach (putz_wandbild.vordach_abdeckung) zaehlt der
        # Kanten-Tiefensprung nicht - er belegt das Dach selbst, das vordach_walm baut; sonst Raster-Dach doppelt und sticht aus dem geschweiften Dach.
        # 25.11.2026 (1122zf Brocken hinter der Galerie): + Vorbau-Abbild (kanten_vorbau), Mehrbild-Konsistenz (ref), Dichte je Umriss, Vorbauraum = Wandebene.
        from putz_wandbild import vorbau_zonen, kanten_wand, kanten_vorbau, relief_vorbau_flach, vordach_abdeckung, kanten_fotos
        ffn_ = fein_ordner(objekt_json); ej_ = os.path.join(os.path.dirname(ffn_), "ebenen", "ebenen.json") if ffn_ else ""
        for art_ in (("f", f), ("ff", ff if hat_foto else None)):
            if not art_[1]: continue
            Zv_ = np.load(art_[1]); zon_ = vorbau_zonen(od, Zv_); da_ = vordach_abdeckung(od, Zv_)
            if not zon_ and da_ is None: continue
            fo_ = art_[1][:-4] + "_vorbau.npz"; inf_ = relief_vorbau_flach(art_[1], fo_, zon_, kanten_wand(ej_, Zv_, mit_ref=True) if ej_ else None,
                                                                         kanten_vb=kanten_vorbau(ej_, Zv_) if ej_ else None, dach=da_)
            if inf_.get("unveraendert") or not (inf_.get("flach_m2") or inf_.get("eben_m2")): continue
            if art_[0] == "f": f = fo_
            else: ff = fo_
            bel_b.append(dict(seite="wand", element=f"Relief {os.path.basename(art_[1])} hinter Vorbau: {inf_['flach_m2']} m2 ohne Kantenbeleg auf Wandniveau, {inf_['belegt_m2']} m2 Tiefensprung belegt (frueher {inf_.get('frueher_belegt_m2')} m2; Vorbau-Abbild/unter Vordach {inf_.get('vorbau_abbild_m2')} m2; Wandebene {'ja' if inf_.get('ebene') else 'nein'}, p90 {inf_.get('ebene_p90_cm')} cm)"
                                      + (f", davon {inf_['vordach_m2']} m2 unter dem gebauten Vordach (Dach doppelt als Raster) auf Wandniveau" if inf_.get("vordach_m2") else ""),
                              quelle="putz_wandbild.relief_vorbau_flach (Fotokanten der Wandebene, ebenen.json)",
                              **(_gq_feld("putz_wandbild", kanten_fotos(ej_, Zv_), urteil="relief_vorbau_flach", flach_m2=inf_["flach_m2"]) if ej_ else {}), hinweis=f"Bild relief/{os.path.basename(fo_)[:-4]}.jpg; Zone {inf_['zone_m2']} m2"))
    if os.environ.get("OHNE_KANTENBELEG") != "1" and w.get("quader") is False and not w.get("nur_foto"):
        f_vor_kb = f; f, b_ = kantenbeleg(f, objekt_json, "Netzrelief")
        if b_: bel_b.append(b_)
        if v3qm_ is not None and f != f_vor_kb:                         # V3-Weg: Kantenbeleg-Glaettung nicht auf Quaderflaechen (Steinoberflaeche = Scan-Relief, Spec-Ausnahme)
            Zk_ = dict(np.load(f)); Zv_ = np.load(f_vor_kb)
            if np.shape(Zk_["rel"]) == np.shape(v3qm_):
                Zk_["rel"] = np.where(v3qm_, Zv_["rel"], Zk_["rel"]).astype(np.asarray(Zk_["rel"]).dtype); f = f[:-4] + "_v3.npz"; np.savez_compressed(f, **Zk_)
    # 21.11.2026 QUADERRASTER aus dem Wandbild (Nutzer: unterer Turm "geschmolzen", Eckquader "Rauschen"): Reliefs wurden 1:1 gebaut - Fugen 0,1-0,4 mm H0,
    # Beulen bis 1 mm H0. Jetzt je Stein ebene Stirnflaeche + druckbare Rillen; Wand ohne Quader-Tor (w02: unten Quader, oben Putz) nur in der Steinzone von unten.
    qbel = []
    if w.get("quader") is False and not w.get("nur_foto"):
        f, qi_ = quadern(f, objekt_json, Z, "wand", zone=w.get("steinzone")); qbel.append(("Wand", qi_))
    if hat_foto:
        WLq_ = json.load(open(B))["waende"]; ff, qi_ = quadern(ff, objekt_json, Z, "foto", (wandende_ist_ecke(WLq_, w, "a"), wandende_ist_ecke(WLq_, w, "b"))); qbel.append(("Fotorelief", qi_))
    if mono_: fmo, qi_ = quadern(fmo, objekt_json, Z, "fein"); qbel.append(("Feinrelief mono", qi_))
    elif tf and os.path.exists(fm): fm, qi_ = quadern(fm, objekt_json, Z, "fein"); qbel.append(("Feinrelief misch", qi_))
    if os.environ.get("OHNE_KANTENBELEG") != "1":                    # 24.11.2026: Mono/Misch ausserhalb der Quadersteine nur mit Kantenbeleg (Brunnen-Wulst 1122w Sued)
        if mono_: fmo, b_ = kantenbeleg(fmo, objekt_json, "Feinrelief mono")
        elif tf and os.path.exists(fm): fm, b_ = kantenbeleg(fm, objekt_json, "Feinrelief misch")
        else: b_ = None
        if b_: bel_b.append(b_)
    # 24.11.2026 (Befund 1122x f00_wand: 392 544 Modellkanten gegen 18 975 Fotokanten): Feinrauschen unter dem Druckmass nur mit Fotokante, auf JEDER gebauten Reliefschicht
    if not w.get("nur_foto"):
        f, b_ = kantenglatt(f, objekt_json, "Relief")
        if b_: bel_b.append(b_)
    if hat_foto:
        ff, b_ = kantenglatt(ff, objekt_json, "Fotorelief")
        if b_: bel_b.append(b_)
    if mono_: fmo, b_ = kantenglatt(fmo, objekt_json, "Feinrelief mono")
    elif tf and os.path.exists(fm): fm, b_ = kantenglatt(fm, objekt_json, "Feinrelief misch")
    else: b_ = None
    if b_: bel_b.append(b_)
    for nm_, qi_ in qbel:
        if qi_: bel_b.append(dict(seite="wand", element=f"Quaderraster {nm_} Fassade {w['name']}: {qi_.get('relief_steine')} Steine eben, Rillen {qi_.get('relief_rille_mm')} mm (Breite, Tiefe H0)",
                                  quelle=f"tools/quader_raster.py: Lagen/Fugen aus {qi_.get('fotos')} entzerrten Einzelfotos (Mehrfoto-Mittel, Fassade {qi_.get('fassade')}), Stirnflaeche = Median der Tiefe je Stein",
                                  lagen_m=qi_.get("lagen_m", [])[:40], keilsteine=[{k_: v_ for k_, v_ in x_.items() if k_ not in ("ruecken_je_stein", "bogenbreite_je_stein_m")} for x_ in (qi_.get("keilsteine") or [])], eckquader={k_: {kk: v_ for kk, v_ in e_.items() if kk != "bloecke"} | dict(n=len(e_.get("bloecke", []))) for k_, e_ in (qi_.get("eckquader") or {}).items()}, front_p5_p95_m=qi_.get("relief_front_p5_p95_m"), verworfen=qi_.get("verworfen"),
                                  hoehe_quelle="wolke", hoehe_fotoauftrag=HOEHE_FOTOAUFTRAG,       # 08.12.2026 TOR78: Stirnhoehe = Tiefe des Scan-/Mono-Reliefs
                                  hinweis="ANNAHME: Rillenbreite/-tiefe = Druckmass (MINMM x SCALE), echte Fugen 1-3 cm; Stirnflaeche eben (Bossen nicht gemessen); Bild relief/<datei>_q.jpg ansehen"))
    cf = _CODEFEHLER[n_cf:]; del _CODEFEHLER[n_cf:]                     # der Aufrufer (anbauen) traegt sie ein - gleich, ob diese Funktion im eigenen oder einem Kindprozess lief
    return dict(f=f, ff=ff, fmo=fmo, fm=fm, tf=tf, feld_mo=feld_mo, hat_foto=hat_foto, mono_=mono_, f_fl=f_fl, bel_a=bel_a, bel_b=bel_b, codefehler=cf)


def freiraeume(fenster, tiefe=0.4):
    """Schnittkoerper, die die Reliefplatte ueber geschnittenen Fenstern OFFEN halten: [(n der Fassade, Manifold)] aus der Fensterliste (fenster_fuer_bau).
    25.11.2026 (Kette 1122zd f00, Befund 'Rundbogenfenster eckig mit L-/Kreuzformen'): bisher nur das Fenster-RECHTECK (u0..z1) - die Blendnische (Eintrag 'nische',
    tools/nischen_fenster.py, 2,1 m) blieb unter der Reliefplatte (w -0,40..-0,36 vor dem Nischengrund -0,51), sichtbar nur deren Kanten-Relief. Jetzt der UMRISS
    (bauteile._umriss_prisma: Bogenform wie im Schnitt) von Nische und Fenster; ohne Bogen wie bisher das Rechteck."""
    frei = []
    if not fenster or not os.path.exists(fenster): return frei
    from bauteile import Wand, _umriss_prisma
    for F_ in json.load(open(fenster)).values():
        if not isinstance(F_, dict) or F_.get("o") is None: continue
        o_ = np.array(F_["o"], float); W_ = Wand(o_, o_ + np.array(F_["d"], float), aussen=o_ + np.array(F_["n"], float)); n_ = np.array(F_["n"], float)
        for q_ in F_.get("fenster", []):
            N_ = q_.get("nische")
            if N_ and N_.get("bogen"): frei.append((n_, _umriss_prisma(W_, N_, N_["z0"], -tiefe - 0.2, 1.0)))
            elif N_: frei.append((n_, W_.kasten(N_["u0"], N_["u1"], N_["z0"], N_["z1"], -tiefe - 0.2, 1.0)))
            if q_.get("bogen") and (q_["bogen"].get("form") or "gerade") != "gerade": frei.append((n_, _umriss_prisma(W_, q_, q_["z0"], -tiefe - 0.2, 1.0)))
            else: frei.append((n_, W_.kasten(q_["u0"], q_["u1"], q_["z0"], q_["z1"], -tiefe - 0.2, 1.0)))
    return frei


def anbauen(koerper, objekt_json, tiefe=0.4, fenster=None, bereinigen=None):
    """Fuer Generatoren: alle relief/*_voll.npz der Fassaden-Kette als Platten anfuegen, begrenzt auf die nach aussen verschobene Koerperhuelle.
    fenster = Pfad der Fensterliste (fenster_fuer_bau), wenn die Fenster VOR dem Relief geschnitten wurden: die Reliefplatte bleibt dann in den Fensterrechtecken offen.
    GRUND (kaufhaus_gk 17.11.2026): bauteile.fenster_aus_json laesst Fenster aus, vor denen im Modell etwas steht - nach dem Relief gebaut fielen 5 von 9 erkannten Fenstern weg (Platte davor),
    mit dem Netz-Relief der Hauptfassade alle. Reihenfolge im Generator daher: fenster_aus_json(koerper, FJ) -> anbauen(koerper, OBJ, fenster=FJ) -> aushoehlen.
    bereinigen (17.11.2026 Runde 3) = dict(ersetzt=[(Wand, u0, u1, z0, z1) oder ("rund", (x, y), r, z0, z1)], erhalten=[...], band, lang, dick) oder {}: Waende ohne Quaderwerk (quader False/None) vorher
    durch relief_bereinigen (Restbrei weg, Bauteil-Rechtecke auf Wandniveau) -> relief/<wand>_rein.npz/.jpg; Wand = bauteile.Wand der Bauteile (Rechtecke werden auf
    die Reliefwand umgerechnet, nur gleiche Richtung n.n > 0,9 und Abstand < 1,5 m)."""
    sys.path.insert(0, HIER); from relief_einsatz import koerper as relief_koerper
    od = os.path.dirname(os.path.abspath(objekt_json)); B = os.path.join(od, "audit", "fassaden_kette.json")
    if not os.path.exists(B): return koerper, []
    frei = freiraeume(fenster, tiefe)
    kp_ab = os.path.join(od, "audit", "schleife_korrekturen.json")     # 07.12.2026 ABW108: Wandlage je Hoehenband (relief_platte)
    import turm_vektor as TV_                                            # 30.11.2026: Turmkoerper als Vektor -> Relief nur Steinoberflaeche (+- STEIN_MAX_M um den Putz)
    sm_ = TV_.stein_max() if TV_.aktiv(od) is not None else None
    from relief_einsatz import koerper as _rk
    import quader_raster as QR_                                          # 18.12.2026 RCPARK_STEIN_V3WEG (Spec-Ausnahme Steinoberflaeche): Kappung = V3-Klemme statt +- Druckmass
    def relief_koerper(*a_, **k_):
        if sm_ is None: return _rk(*a_, **k_)
        v3_ = QR_.stein_v3weg_an(str(a_[0]))
        if v3_ and QR_.stein_flaeche_raster(str(a_[0])): k_ = dict(k_, kontur=False)   # 18.12.2026 Flanke: Steinoberflaeche als Hoehenfeld wie V3 (keine 1-cm-Treppen)
        elif v3_: k_ = dict(k_, kontur_tol=QR_.STEIN_V3_KONTUR_TOL)          # Schichten dz 1 cm statt px/2 (5-cm-Netz: 2,5 cm -> Steinstirn eben)
        if v3_ and "rand_auslauf" not in k_ and QR_.hat_steine(str(a_[0])): k_["rand_auslauf"] = "nicht_stein"    # kein 10-cm-Auslauf auf Steinzellen am Kachelrand einer Steindatei; Putzzellen laufen aus (Putz-Probe w05/w07 z 9-10: Stufe 1,7 cm am Monofeldrand) (Sued w05/w06: glatter Streifen Pfeiler/Bogenfeld, 18.12.); Putzdateien behalten ihn (Putz-Probe w05/w07: Randzellen 1-10 cm verschoben)
        return _rk(*a_, stein_max=(min(-sm_, QR_.STEIN_V3_KLEMME[0]), max(sm_, QR_.STEIN_V3_KLEMME[1]), sm_) if v3_ else sm_, **k_)   # V3-Klemme nur auf Steinzellen; Putz/Netzrest wie bisher
    belege = [] if sm_ is None else [dict(seite="wand", rolle="bericht", element=f"Relief nur Steinoberflaeche: Hoehenbild auf Putzniveau +- {sm_:.3f} m begrenzt (Turmkoerper = Vektor aus Fotoebenen)", quelle="tools/turm_vektor.stein_max + relief_einsatz.koerper(stein_max)")]; basis = koerper      # 16.11.2026: Huelle je Wand aus dem GRUNDKOERPER, nicht aus dem wachsenden Koerper (sonst wird jede weitere Wand gegen alle frueheren Reliefs geschnitten: schwab_auto, 8 Waende, 13,6 GB -> vom System beendet)
    WL = [w for w in json.load(open(B))["waende"] if os.path.exists(os.path.join(od, "relief", w["name"] + "_voll.npz")) and not w.get("aus")]
    # 24.11.2026 (Profil Schwabentor-1122: 2/3 der Bauzeit = Relief-Dateien je Wand, einfaedig): Dateiteil je Wand in eigenen Prozessen (tools/bau_parallel.py),
    # Koerperteil (Sonde, Platten, Vereinigung) danach hier in Wandreihenfolge wie bisher. RCPARK_BAU_SERIELL=1 = alter Weg (nacheinander, im Prozess).
    from bau_parallel import prozess_map
    gew = [sum(os.path.getsize(p_) for p_ in glob.glob(os.path.join(od, "relief", w["name"] + "_*.npz"))) for w in WL]      # Last je Wand ~ Groesse ihrer Reliefdateien
    import tempfile, shutil
    gd_ = None if os.environ.get("RCPARK_BAU_SERIELL") == "1" or os.environ.get("RCPARK_GLATT_CACHE") else tempfile.mkdtemp(prefix="glatt_karte_")
    if gd_: os.environ["RCPARK_GLATT_CACHE"] = gd_                        # Putzkarte je Fassade nur einmal rechnen, auch ueber Kindprozesse (putz_wandbild.glatt_karte)
    try: VB = prozess_map("fassaden_kette", "wand_vorbereiten", [((w, objekt_json), dict(bereinigen=bereinigen)) for w in WL], name="Relief-Vorbereitung je Wand", gewichte=gew)
    finally:
        if gd_: os.environ.pop("RCPARK_GLATT_CACHE", None); shutil.rmtree(gd_, ignore_errors=True)
    for w, vb in zip(WL, VB):
        f = os.path.join(od, "relief", w["name"] + "_voll.npz")
        Z = np.load(f); n = Z["n"]; hu = basis + basis.translate((0.8 * n[0], 0.8 * n[1], 0.0)); koerper.num_tri();      # num_tri: Zwischenergebnis ausrechnen, damit der Rechenbaum nicht ueber alle Waende waechst
        f, ff, fmo, fm, tf, feld_mo, hat_foto, mono_ = (vb[k] for k in ("f", "ff", "fmo", "fm", "tf", "feld_mo", "hat_foto", "mono_")); _CODEFEHLER.extend(vb["codefehler"])
        def offen(pl):                                                   # Fensterrechtecke dieser Wandrichtung aus der Platte nehmen
            for nf_, k_ in frei:
                if nf_ @ n[:2] > 0.9: pl = pl - k_
            return pl
        belege += vb["bel_a"]
        fl_w = None; sonde_w = None
        if vb["f_fl"]:                                                   # Stab-Sonde gegen den Grundkoerper an der Putz-Reliefdatei (wand_vorbereiten: Stand nach dem Putz)
            Zf_ = np.load(vb["f_fl"]); hh_, ww_ = Zf_["rel"].shape; px_ = float(Zf_["px"]); u0_, z0_ = float(Zf_["u0"]), float(Zf_["z0"])
            fl_w = koerper_flaeche(basis, Zf_["a"], Zf_["t"], Zf_["n"], [(u0_ + fu * ww_ * px_, z0_ + fz * hh_ * px_) for fu in (0.3, 0.5, 0.7) for fz in (0.3, 0.6, 0.9)]); sonde_w = vb["f_fl"]
            if fl_w is not None and "putz_niveau_m" not in Zf_.files:          # Relief ohne Putzniveau (kein Wandbild): Niveau = Median der Wandzellen (relief_roh: 'vorstand')
                mw_ = (Zf_["wand"] if "wand" in Zf_.files else np.ones(Zf_["rel"].shape, bool)) & ~Zf_["oeffnung"] & (Zf_["rel"] > 0); fl_w -= float(np.median(Zf_["rel"][mw_])) if mw_.any() else 0.0
            # TOR78: 'auf der Koerperflaeche' = Lage der Platte (Sonde am Grundkoerper), keine eigene Geometrie -> rolle bericht; die Platte selbst hat ihren eigenen Beleg
            if fl_w is not None: belege.append(dict(seite="wand", element=f"Relief Fassade {w['name']} auf der gemessenen Koerperflaeche ({fl_w:+.2f} m zur Wandebene)", quelle="fassaden_kette.koerper_flaeche (Stab-Sonde gegen den Grundkoerper nach Wandversatz)", relief_auf_flaeche_m=round(fl_w, 3), rolle="bericht"))
        belege += vb["bel_b"]
        if fl_w is None and w.get("quader") is not False and not w.get("nur_foto"):      # 24.11.2026: auch Quaderwaende auf die gemessene Koerperflaeche (flaeche_relief)
            fl_w = flaeche_relief(basis, f)
            if fl_w is not None: belege.append(dict(seite="wand", element=f"Relief Fassade {w['name']} auf der gemessenen Koerperflaeche ({fl_w:+.2f} m zur Wandebene)", quelle="fassaden_kette.flaeche_relief (Stab-Sonde gegen den Grundkoerper)", relief_auf_flaeche_m=round(fl_w, 3), rolle="bericht"))
        neig_w, vm_w = koerper_flaeche_neigung(basis, f) if fl_w is not None and not w.get("nur_foto") else (None, "")
        if vm_w: belege.append(dict(seite="wand", element=f"Relief Fassade {w['name']}: {vm_w}", quelle="fassaden_kette.koerper_flaeche_neigung (Stab-Sonden gegen den Grundkoerper)", relief_neigung=None if neig_w is None else round(neig_w[0], 5)))
        # 07.12.2026 ABW108: jede Platte JE HOEHENBAND der gebauten Wand (relief_platte; gestufter Turmkoerper turm_vektor) statt EINER Flaeche je Wand
        def _platte(npz_, fl_x, ng_x, sonde_=None, mit_ng=True, **kw_):
            t_ = kw_.pop("tiefe")
            pl_, vm_ = relief_platte(basis, npz_, fl_x, ng_x, lambda f_, n_, dt_=0.0: relief_koerper(npz_, flaeche=f_, flaeche_neigung=n_, tiefe=t_ + dt_, **kw_), kp_ab, sonden_npz=sonde_, mit_neigung=mit_ng, tiefe=t_)
            if vm_: belege.append(dict(seite="wand", element=f"Relief {os.path.basename(npz_)}: {vm_}", quelle="fassaden_kette.relief_platte (bauteile.wand_hoehenbaender + Stab-Sonden je Band)", rolle="bericht"))
            if fl_x is not None and os.environ.get("RCPARK_RELIEF_LAGE_TOR", "1") != "0":   # 18.12.2026 P0-C BAU-TOR: Platte auf der gebauten Wand (test_relief_lage)
                tr_ = relief_lage_tor(basis, pl_, npz_, kp_ab)
                if not tr_["ok"]:
                    sch_ = "; ".join(f"z {b_['z0']:.1f}-{b_['z1']:.1f}: {b_['d_m']:+.3f} m" for b_ in tr_["baender"] if b_["d_m"] is not None and b_["d_m"] > tr_["grenze_m"])
                    print(f"    RELIEF-LAGE-TOR ROT {os.path.basename(npz_)}: Platte steht vor der gebauten Wand ({sch_}; Grenze {tr_['grenze_m']:.3f} m)", flush=True)
                    belege.append(dict(seite="wand", element=f"RELIEF-LAGE-TOR ROT {os.path.basename(npz_)}: Platte vor der gebauten Wand ({sch_})", quelle="fassaden_kette.relief_lage_tor (Stab-Sonden Platte gegen Grundkoerper je Hoehenband)",
                                       rolle="bericht", relief_lage_tor=tr_))
            return pl_
        if not w.get("nur_foto"): koerper = koerper + offen(_platte(f, fl_w, neig_w, sonde_w, tiefe=tiefe, trend=not w.get("ohne_trend"), tief_felder=tf + ([tuple(w["foto_feld"])] if hat_foto else [])) ^ hu)
        fl_ = None
        if hat_foto and os.environ.get("FOTOSTEINE_NETZEBENE") != "1":   # 21.11.2026: Fotosteine auf die gemessene Koerperflaeche (Netzebene lag 0,24-0,5 m hinter der korrigierten Wand -> Steine unsichtbar)
            zf0_ = np.load(ff); hh_, ww_ = zf0_["rel"].shape; px_ = float(zf0_["px"]); u0_, z0_ = float(zf0_["u0"]), float(zf0_["z0"])
            fl_ = koerper_flaeche(basis, zf0_["a"], zf0_["t"], zf0_["n"], [(u0_ + fu * ww_ * px_, z0_ + fz * hh_ * px_) for fu in (0.3, 0.5, 0.7) for fz in (0.3, 0.6, 0.9)])
        neig_f, vm_f = koerper_flaeche_neigung(basis, ff) if hat_foto and fl_ is not None else (None, "")
        if vm_f: belege.append(dict(seite="wand", element=f"Fotoquader Fassade {w['name']}: {vm_f}", quelle="fassaden_kette.koerper_flaeche_neigung", relief_neigung=None if neig_f is None else round(neig_f[0], 5)))
        if hat_foto: koerper = koerper + offen(_platte(ff, fl_, neig_f, tiefe=tiefe, trend=True, rand_auslauf=False) ^ hu); belege.append(dict(seite="wand", element=f"Quader mit Fugen aus dem Foto, Fassade {w['name']} ab z {w['foto_feld'][2]:.0f} m", quelle="tools/steine_aus_foto.py --foto auto (bestes Foto, Verdeckung, Gegenfoto)", steine=w.get("foto_steine"), hoehe_quelle="wolke", hoehe_fotoauftrag=HOEHE_FOTOAUFTRAG, hinweis="Fugenlage aus dem Foto, Fugentiefe/Bosse ANNAHME; relief/<wand>_foto.jpg ansehen"))
        if hat_foto and os.environ.get("OHNE_ECKQUADER_BELEG") != "1":     # 21.11.2026: Eckquader sind Teil des Fotoreliefs - hier benennen, was davon an einer Gebaeudeecke steht (nur gebaute Steine)
            from bauteile import eckquader_aus_relief
            zf_ = np.load(ff); WL_ = json.load(open(B))["waende"]
            ffn_ = fein_ordner(objekt_json)                                 # 17.12.2026: Lage der Ecke im Fassadenrahmen (sonst Grundriss-Scheibe im Finder)
            try: FF_ = json.load(open(os.path.join(ffn_, "fassaden.json"))).get("fassaden") or [] if ffn_ else []
            except (OSError, ValueError) as e_: FF_ = []; print(f"    Eckquader-Lage: fassaden.json nicht lesbar ({type(e_).__name__}) - Element ohne Lage", flush=True)
            for q_ in eckquader_aus_relief(zf_["rel"], float(zf_["px"]), float(zf_["z0"]), float(zf_["putz_niveau_m"]) if "putz_niveau_m" in zf_.files else 0.0, wandende_ist_ecke(WL_, w, "a"), wandende_ist_ecke(WL_, w, "b")):
                lg_ = eck_lage_fassade(zf_, q_["ende"], float(q_["breite_lang"] or 0.0), FF_) if element_lage_an() else None
                if lg_ is None: print(f"    Eckquader {w['name']} am Wand{q_['ende']}: keine passende Fassade - Element ohne Lage (Finder: Grundriss-Scheibe)", flush=True)
                belege.append(dict(seite="wand", element=f"Eckquader Fassade {w['name']}{' = ' + lg_['fassade'] if lg_ else ''} am Wand{q_['ende']} (z {q_['z0']:.1f}..{q_['z1']:.1f}, {q_['lagen']} Lagen verzahnt)",
                                   **({"u0": lg_["u0"], "u1": lg_["u1"]} if lg_ else {}),
                                   quelle="bauteile.eckquader_aus_relief auf dem gebauten Fotorelief relief/" + os.path.basename(ff) + " (tools/steine_aus_foto.py): Randstreifen Stein, Wandinneres Putz",
                                   eck_z0=q_["z0"], eck_z1=q_["z1"], eck_lagen=q_["lagen"], breite_lang=q_["breite_lang"], breite_kurz=q_["breite_kurz"],
                                   relief_auf_flaeche_m=None if fl_ is None else round(fl_, 3), hoehe_quelle="wolke", hoehe_fotoauftrag=HOEHE_FOTOAUFTRAG,
                                   hinweis="Quader = Fotorelief (Fugenlage aus dem Foto, Bosse ANNAHME); Ecke = Wandende ohne gleichgerichtete Nachbarwand; Relief auf der gemessenen Koerperflaeche (fassaden_kette.koerper_flaeche)"))
        if mono_:
            fl_mo = flaeche_relief(basis, fmo)                              # 24.11.2026: Mono-Steine auf die Koerperflaeche (Netzebene lag 0,23 m dahinter -> Steine versenkt)
            neig_mo, vm_mo = koerper_flaeche_neigung(basis, fmo) if fl_mo is not None else (None, "")
            if vm_mo: belege.append(dict(seite="wand", element=f"Feinrelief Fassade {w['name']}: {vm_mo}", quelle="fassaden_kette.koerper_flaeche_neigung", relief_neigung=None if neig_mo is None else round(neig_mo[0], 5)))
            koerper = koerper + offen(_platte(fmo, fl_mo, neig_mo, tiefe=tiefe, trend=True, rand_auslauf=False) ^ hu)
            lg_mo = None                                                    # 17.12.2026 P-W Feinrelief: Lage im Fassadenrahmen (sonst Grundriss-Scheibe im Finder, test_relief_lage.py)
            try:
                ffn_ = fein_ordner(objekt_json)
                FF_ = (json.load(open(os.path.join(ffn_, "fassaden.json"))).get("fassaden") or []) if ffn_ else []
                lg_mo = wand_lage_fassade(np.load(fmo), feld_mo[0], feld_mo[1], FF_) if element_lage_an() else None
            except (OSError, ValueError, KeyError) as e_: print(f"    Feinrelief-Lage {w['name']}: {type(e_).__name__} - Element ohne Lage", flush=True)
            if lg_mo is None: print(f"    Feinrelief {w['name']}: keine passende Fassade - Element ohne Lage (Finder: Grundriss-Scheibe)", flush=True)
            belege.append(dict(seite="wand", element=f"Feinrelief Fassade {w['name']}{' = ' + lg_mo['fassade'] if lg_mo else ''} aus Einzelfotos (Feld u {feld_mo[0]:.1f}..{feld_mo[1]:.1f}, z {feld_mo[2]:.1f}..{feld_mo[3]:.1f})",
                               **({"u0": lg_mo["u0"], "u1": lg_mo["u1"]} if lg_mo else {}), quelle="Kettenstufe mono: tools/relief_aus_fotos_mono.py (Tiefpass Scan/Feinrechnung + Hochpass Depth Anything V2 Small, Apache-2.0), Tor Korrelation >= 0,2",
                               korrelation=(w.get("mono") or {}).get("korrelation"), hoehe_quelle="wolke", hoehe_fotoauftrag=HOEHE_FOTOAUFTRAG, hinweis="relief/<wand>_mono.jpg ansehen"))
        elif tf: koerper = koerper + (_platte(fm, flaeche_relief(basis, fm), None, mit_ng=False, tiefe=tiefe, trend=True) ^ hu)                # lokale Feinrechnung (tools/tiefe_lokal.py + relief_mischen.py) vor dem groben Relief
        belege.append(dict(seite="wand", element=f"Relief Fassade {w['name']} (Fassaden-Kette)", quelle=("Netz der dichten Wolke (Hoehenbild 5 cm), roh: das Foto zeigt kein Quaderwerk (Quader-Tor), kleine Loecher glatt gefuellt" if w.get("quader") is False else "Netz der dichten Wolke (Hoehenbild 5 cm); Putz ueber Fotofarbe (" + ", ".join(w.get("fotos", [])[:3]) + "); Loecher generiert"),
                           generiert_anteil=w.get("generiert"), hoehe_quelle="wolke", hoehe_fotoauftrag=HOEHE_FOTOAUFTRAG, hinweis="Scan-Relief, kein Mass" + (f"; ANNAHME: Relief {w.get('vorstand', 0) * 100:.0f} cm vor die LoD2-Wandebene gesetzt (Ruecksprunge sichtbar), Oeffnungen nur als Ruecksprung" + (f"; ANNAHME: {w['putz_eben'] * 100:.0f} % der Wand naeher als {w.get('putz_band', 0.05) * 100:.0f} cm am Wandniveau = glatter Putz (Netzrauschen weg)" if w.get("putz_eben") else "") if w.get("quader") is False else "; generierte Steine = ANNAHME")))
    for b_ in belege:      # 30.11.2026 BAUWEISE (tools/bauweise_bilanz.py): alle Reliefplatten dieser Funktion sind Raster; mit stein_max (Turmkoerper = Vektor) nur Steinoberflaeche
        if isinstance(b_, dict) and b_.get("rolle") != "bericht": b_.setdefault("bauweise", "raster_oberflaeche" if sm_ is not None else "raster")
    if os.environ.get("OHNE_ORTSTEINE") != "1":                         # 24.11.2026 (Befund 1122u/v: Turmkanten glatt, Foto zeigt verzahnte Sandstein-Eckquader): Ortsteine aus dem Wandbild, vor die gebaute Flaeche
        from ortsteine import ortsteine_anbauen
        koerper, bel_o = ortsteine_anbauen(koerper, objekt_json); belege += bel_o
    return koerper, belege


class _Weiche:
    """stdout je Thread puffern: jede Wand schreibt in ihren eigenen Puffer, ausgegeben wird Wand fuer Wand in der Reihenfolge von W (Log wie beim seriellen Lauf)."""
    def __init__(s, echt): s.echt = echt; s.lokal = __import__("threading").local()
    def write(s, x):
        b = getattr(s.lokal, "buf", None)
        if b is None: return s.echt.write(x)
        b.append(x); return len(x)
    def flush(s):
        if getattr(s.lokal, "buf", None) is None: s.echt.flush()
    def __getattr__(s, k): return getattr(s.echt, k)


_GPU_SEM = [None]                                                       # Feinplaetze: hoechstens so viele tiefe_lokal gleichzeitig (RAM 5,3 GB je Lauf, parallel_plaetze)
_VRAM = [None]                                                          # VRAM-Konto aller GPU-Teilwerkzeuge (MiB, _VramKonto)
FEIN_AUS = [""]                                                         # Meldung des tiefe_lokal-Guards (rc 2) -> keine weitere Wand versucht die Feinrechnung


GPU_TEILE = {"steine_aus_foto.py", "tiefe_lokal.py"}      # Teilwerkzeuge mit GPU: steine_aus_foto (render_kern/torch, 0,8-2 GB), tiefe_lokal (PatchMatch ~2,2 GB); 21.11.: 6 steine_aus_foto gleichzeitig = CUDA OOM
GPU_BEDARF_MB = {"tiefe_lokal.py": 2300, "steine_aus_foto.py": 2000}   # VRAM je Lauf (gemessen: PatchMatch 3200 px ~2,2 GB, steine_aus_foto 0,8-2 GB -> Obergrenze); unbekannt = ein ganzer Platz (2300)
RAM_WAND_MB, RAM_FEIN_MB = 2600, 5300                                   # RAM-Spitze je Wand: Teilprozesse 2,5 GB (gemessen 21.11.), tiefe_lokal 5,2 GB (gemessen 21.11., 1121p)


class _VramKonto:
    """24.11.2026 (Nutzer: 'Das dauert alles so extrem lang', Kette 1122x: fassaden_kette 3689 s, Waende SERIELL): GPU-Teilwerkzeuge buchen ihren VRAM-Bedarf
    (GPU_BEDARF_MB) gegen das Konto = GPU-Buchung des Jobs (RCPARK_GPU_MB). Frueher teilten sich tiefe_lokal und steine_aus_foto EINEN Zaehler: lief tiefe_lokal
    (~10 min) einer Wand, wartete steine_aus_foto der Nachbarwand - die CPU-Arbeit anderer Waende konnte den GPU-Teil nie ueberlappen. Ein Lauf groesser als das Konto
    bekommt das ganze Konto (laeuft allein, wie seriell). Summe der Bedarfe gleichzeitig nie > Konto."""
    def __init__(s, mb):
        import threading
        s.mb = int(mb); s.belegt = 0; s.spitze = 0; s.cv = threading.Condition()
    def buchen(s, mb):
        import contextlib
        mb = max(1, min(int(mb), s.mb))
        @contextlib.contextmanager
        def _k():
            with s.cv:
                while s.belegt + mb > s.mb: s.cv.wait()
                s.belegt += mb; s.spitze = max(s.spitze, s.belegt)
            try: yield
            finally:
                with s.cv: s.belegt -= mb; s.cv.notify_all()
        return _k()


def _werkzeug(cmd):
    return next((os.path.basename(str(c)) for c in cmd if str(c).endswith(".py")), os.path.basename(str(cmd[0])) if cmd else "")


def _gpu_run(cmd, **k):
    """subprocess.run fuer GPU-Teilwerkzeuge (GPU_TEILE). tiefe_lokal: Feinplatz (RAM, _GPU_SEM) UND VRAM-Konto; steine_aus_foto: nur VRAM-Konto.
    Ohne Konto (serieller Ablauf) direkt. Mit einem Feinplatz und Konto = ein Platz (keine Buchung) nie mehr VRAM als der serielle Lauf."""
    wz = _werkzeug(cmd); kt = _VRAM[0]; s = _GPU_SEM[0] if wz == "tiefe_lokal.py" else None
    if kt is None and s is None: return subprocess.run(cmd, **k)
    import contextlib
    with (s if s is not None else contextlib.nullcontext()):
        with (kt.buchen(GPU_BEDARF_MB.get(wz, GPU_BEDARF_MB["tiefe_lokal.py"])) if kt is not None else contextlib.nullcontext()):
            return subprocess.run(cmd, **k)


_WIEDERHOL = __import__("threading").Lock()   # Wiederholungen nach Systemabbruch laufen nacheinander

def vram_konto_mb(g, env=None):
    """VRAM-Konto (MiB) der GPU-Teilwerkzeuge: Job-Buchung RCPARK_GPU_MB; FASSADEN_GPU_PARALLEL (von Hand) oder keine Buchung -> g ganze Plaetze a 2300 MiB (alter Zaehler)."""
    env = os.environ if env is None else env
    b = int(env.get("RCPARK_GPU_MB") or 0)
    return b if (b > 0 and not env.get("FASSADEN_GPU_PARALLEL")) else g * GPU_BEDARF_MB["tiefe_lokal.py"]


def ram_plan(n_max, g, frei_mb, fein):
    """(Waende, Feinplaetze) fuer frei_mb. 24.11.2026 (Kette 1122x, Buchung 11000 MiB, GPU 6000): alt wurde 5300 MiB JE GPU-Platz (2 Plaetze = 10,6 GB) vorab abgezogen
    und der Rest durch 2600 geteilt -> 1 Wand, obwohl dann nie zwei Feinrechnungen gleichzeitig liefen. Jetzt Spitze ehrlich: eine Wand in der Feinrechnung
    (tiefe_lokal) rechnet nichts anderes -> gf * 5300 + (n - gf) * 2600 <= frei, gf = Feinplaetze <= min(n, g). Groesstes n zuerst (PatchMatch nutzt die GPU
    schon voll, ein zweiter Feinlauf bringt wenig - die CPU-Teile der anderen Waende ueberlappen ihn), dann groesstes gf. Mindestens (1, 1) wie bisher."""
    if not fein: return max(1, min(n_max, frei_mb // RAM_WAND_MB)), max(1, g)
    for n in range(n_max, 0, -1):
        for gf in range(min(n, g), 0, -1):
            if gf * RAM_FEIN_MB + (n - gf) * RAM_WAND_MB <= frei_mb: return n, gf
    return 1, 1


def parallel_plaetze(n_waende, env=None, fein=None):
    """(Waende gleichzeitig, Feinplaetze). 21.11.2026 (Tempo, Kettenlauf 1121o: fassaden_kette 1356 s, Waende nacheinander, 28 Kerne):
    CPU: FASSADEN_PARALLEL oder min(Waende, Kerne/4, RAM-Plan ram_plan) - verfuegbarer RAM, hoechstens Job-Buchung RCPARK_RAM_MB minus 1,5 GB Kette selbst; 1 = alter serieller Ablauf.
    GPU: FASSADEN_GPU_PARALLEL oder aus der Job-Buchung RCPARK_GPU_MB (tools/job_start.sh): je PatchMatch-Lauf (3200 px) ~2,2 GB -> Buchung // 2300, hoechstens 2, mindestens 1
    (PatchMatch laeuft mit 100 % GPU - ein zweiter Lauf bringt nur die Ueberlappung von Entzerren/Fusion, kostet aber VRAM); mit Feinrechnung zusaetzlich RAM-begrenzt.
    steine_aus_foto rechnet daneben ueber das VRAM-Konto (vram_konto_mb), nicht ueber diese Plaetze."""
    env = os.environ if env is None else env
    fein = ("--fein" in sys.argv) if fein is None else fein
    g = int(env["FASSADEN_GPU_PARALLEL"]) if env.get("FASSADEN_GPU_PARALLEL") else max(1, min(2, int(env.get("RCPARK_GPU_MB") or 0) // 2300))
    if env.get("FASSADEN_PARALLEL"): n = int(env["FASSADEN_PARALLEL"])
    else:
        try: frei_mb = int([z.split()[1] for z in open("/proc/meminfo") if z.startswith("MemAvailable")][0]) // 1024
        except Exception: frei_mb = 3000
        # 21.11.2026 (1121p: w03 Signal 6 nach Kernel-OOM): Feinrechnung tiefe_lokal braucht gemessen 5,2 GB je GPU-Platz; Obergrenze = Job-Buchung (RCPARK_RAM_MB, job_start) minus 1,5 GB Kette selbst
        if env.get("RCPARK_RAM_MB"): frei_mb = min(frei_mb, int(env["RCPARK_RAM_MB"]) - 1500)
        n, g = ram_plan(min(n_waende, max(1, (os.cpu_count() or 4) // 4)), g, frei_mb, fein)
    return max(1, min(n, n_waende)), max(1, g)


def _waende_parallel(W, f, objekt=None):
    """f(w) fuer jede Wand. Die Waende sind unabhaengig (eigene Dateien relief/<wand>*, eigener Arbeitsordner tiefe_lokal/<wand>_fein; Objekt-STL und LoD2-Nachbarn
    werden nur gelesen) -> Threads (die Arbeit steckt in den Teilprozessen), Ausgabe in Wandreihenfolge, GPU-Teil begrenzt (_gpu_run)."""
    import threading, traceback
    from concurrent.futures import ThreadPoolExecutor
    n, g = parallel_plaetze(len(W)); _GPU_SEM[0] = threading.Semaphore(g); _VRAM[0] = _VramKonto(vram_konto_mb(g))
    if n <= 1:
        _VRAM[0] = None                                                   # seriell: nie zwei GPU-Laeufe gleichzeitig, wie bisher
        for w in W: f(w)
        return
    print(f"Waende parallel: {n} gleichzeitig, Feinplaetze {g}, VRAM-Konto {_VRAM[0].mb} MiB (FASSADEN_PARALLEL=1 = seriell)", flush=True)
    if objekt:                                                            # gemeinsame Zwischenspeicher VOR den Threads fuellen (trimesh rechnet Eigenschaften sonst je Thread nach)
        nb = lod2_netze(objekt)[1]
        if nb is not None: nb.face_normals; nb.triangles
    echt = sys.stdout; we = _Weiche(echt); sys.stdout = we
    def eins(w):
        we.lokal.buf = []; fe = None
        try: f(w)
        except BaseException as e: fe = e; we.lokal.buf.append(traceback.format_exc())
        t = "".join(we.lokal.buf); we.lokal.buf = None; return t, fe
    try:
        with ThreadPoolExecutor(n) as ex:
            for fu in [ex.submit(eins, w) for w in W]:
                t, fe = fu.result(); echt.write(t); echt.flush()
                if fe is not None: raise fe
    finally: sys.stdout = echt


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--netz", required=True); ap.add_argument("--wand", nargs=8, action="append", default=[]); ap.add_argument("--min_laenge", type=float, default=3.0)
    ap.add_argument("--px", type=float, default=0.05); ap.add_argument("--massstab", nargs=4, help="wie relief_putz.py (Relief im Rohrahmen)")
    ap.add_argument("--fotosteine", action="store_true", help="Stufe 5c: Quader mit Fugen aus dem besten Foto oberhalb --foto_ab (tools/steine_aus_foto.py --foto auto)"); ap.add_argument("--foto_ab", type=float, default=10.0); ap.add_argument("--nachbar_stl", default="", help="STL der Nachbarobjekte fuer die Verdeckung"); ap.add_argument("--fein", nargs=2, metavar=("SPARSE", "BILDER"), help="je Wand zusaetzlich die lokale Feinrechnung der Tiefe fuer die Steinzone (tools/tiefe_lokal.py, GPU, ~11 min je Wand) und relief_mischen.py"); ap.add_argument("--fein_max_size", default="3200"); a = ap.parse_args()
    od = os.path.dirname(os.path.abspath(a.objekt)); rd = os.path.join(od, "relief"); os.makedirs(rd, exist_ok=True)
    W = [dict(name=w[0], a=[float(w[1]), float(w[2])], b=[float(w[3]), float(w[4])], aussen=[float(w[5]), float(w[6])], z1=float(w[7])) for w in a.wand] or waende_aus_lod2(od, a.min_laenge)
    abstuerze = []                                                        # 17.11.2026 (Durchsicht, nur Rueckgabecode/Meldung): Abstuerze der Teilwerkzeuge wurden wie 'kein Putz'/'kein Ergebnis' behandelt und verschwanden
    def absturz_merken(r, cmd):                                           # Absturz = Python-Traceback oder vom System beendet; rc 1-4 mit eigener Meldung ('kein Putz gefunden', 'ABBRUCH: ...') bleibt ein regulaeres 'geht nicht'
        if r.returncode < 0 or (r.returncode != 0 and "Traceback (most recent call last)" in (r.stderr or "")):
            t_ = f"{os.path.basename([c_ for c_ in cmd if str(c_).endswith('.py')][0])}: " + (f"vom System beendet (Signal {-r.returncode})" if r.returncode < 0 else (r.stderr.strip().splitlines() or ["?"])[-1][:200])
            abstuerze.append(t_); print("    FEHLER (Werkzeug abgestuerzt, NICHT 'kein Ergebnis'):", t_, flush=True)
    def lauf(cmd, zeilen=None):                                       # zeilen: Liste, bekommt die letzte Meldung des Werkzeugs (Grund bei Ausfall, 16.12.2026)
        lf_ = _gpu_run if os.path.basename(cmd[0]) in GPU_TEILE else subprocess.run
        r = lf_([PY, "-W", "ignore", "-I"] + cmd, capture_output=True, text=True)
        if r.returncode < 0:                                              # 21.11.2026 (Nutzer: "wiederholst du Sachen, wo du wegen Arbeitsspeicher gescheitert bist?" - nein, w03 blieb in 1121p weg): vom System beendet -> EINMAL wiederholen, Wiederholungen nacheinander
            print(f"    WIEDERHOLUNG: {os.path.basename(cmd[0])} vom System beendet (Signal {-r.returncode}) - einmal neu, nacheinander", flush=True)
            with _WIEDERHOL: __import__("time").sleep(20); r = lf_([PY, "-W", "ignore", "-I"] + cmd, capture_output=True, text=True)
        z = (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:]])[-1]; print("   ", z[:200], flush=True); absturz_merken(r, cmd)
        if zeilen is not None: zeilen.append(z)
        return r.returncode
    nb_stl = nachbarn_stl(a.objekt, rd) if not a.wand else ""            # 17.11.2026: LoD2-Nachbarn als Verdecker der Fotostufe (am Kaufhaus zeigte das "beste Foto" der Ostwand das Nachbarhaus davor)
    def _wand(w):                                                     # 21.11.2026 (Tempo): Rumpf einer Wand; die Waende laufen parallel (_waende_parallel), Ablauf je Wand unveraendert
        A = np.array(w["a"]); Bp = np.array(w["b"]); L = float(np.linalg.norm(Bp - A)); t = (Bp - A) / L; n = np.array([t[1], -t[0]]); n = n if (np.array(w["aussen"]) - A) @ n > 0 else -n
        for q_ in ("_putz", "_voll", "_foto", "_tor"):                   # 17.11.2026: eigene Ergebnisse eines FRUEHEREN Laufs dieser Wand weg, bevor neu gerechnet wird - sonst liegen neben einer Wand, die jetzt 'aus' ist,
            for e_ in (".npz", ".jpg"):                                  # noch alte Bilder (kaufhaus_gk: w07_foto.jpg mit dem Nachbarhaus als "Quader"). _misch (lokale Feinrechnung, teuer) bleibt.
                if os.path.exists(os.path.join(rd, w["name"] + q_ + e_)): os.remove(os.path.join(rd, w["name"] + q_ + e_))
        wf = wand_flaeche(a.objekt, A, Bp, n, a.px) if not a.wand else None      # nur fuer LoD2-Kanten; --wand = gemessene Wandgerade mit eigener Hoehe
        if wf is not None:
            w["z1_first"] = w["z1"]; w["z1"] = round(wf[2], 2); w["wand_m2"] = round(float(wf[0].sum()) * a.px ** 2, 1); w["frei_m2"] = round(float(wf[1].sum()) * a.px ** 2, 1)
            if wf[1].sum() < max(0.1 * wf[0].sum(), 2.0 / a.px ** 2):
                w["aus"] = f"Brandwand: von {w['wand_m2']} m2 Wandflaeche (LoD2) nur {w['frei_m2']} m2 frei, davor steht ein Nachbargebaeude (LoD2 < 1 m)"; w["fotos"] = []; w["laenge"] = round(L, 2); print(f"WAND {w['name']}: {L:.1f} m - AUS: {w['aus']}", flush=True); return
        fotos, bew = fotos_fuer_wand(od, A, Bp, n, 0.0, w["z1"]); w["fotos"] = fotos; w["laenge"] = round(L, 2); print(f"WAND {w['name']}: {L:.1f} m, z bis {w['z1']:.1f}, Fotos {[(f[-12:], round(s_)) for s_, _, f in bew]}", flush=True)
        r0 = os.path.join(rd, w["name"] + ".npz"); r1 = os.path.join(rd, w["name"] + "_putz.npz"); r2 = os.path.join(rd, w["name"] + "_voll.npz")
        rc = lauf([os.path.join(HIER, "relief_einsatz.py"), a.netz, r0, "--ecke_a", *map(str, w["a"]), "--ecke_b", *map(str, w["b"]), "--aussen", *map(str, w["aussen"]), "--feld", "0.1", str(round(L - 0.1, 2)), "0", str(w["z1"]), "--px", str(a.px), "--klemme", "-0.10", "0.15"])
        leer = bool(rc) or not os.path.exists(r0) or float(np.load(r0)["lochanteil"]) > 0.6
        def wand_eintragen(f_):                                           # Wandmaske ins Relief: ausserhalb (Dach, Himmel, angebauter Nachbar) kein Relief; steine_aus_foto.py liest 'wand'
            Z_ = dict(np.load(f_)); H_, W_ = Z_["rel"].shape; m_ = np.zeros((H_, W_), bool); h_ = min(H_, wf[1].shape[0]); b_ = min(W_, wf[1].shape[1]); m_[H_ - h_:, :b_] = wf[1][wf[1].shape[0] - h_:, :b_]
            Z_["rel"] = np.where(m_, Z_["rel"], 0.0).astype(np.float32); Z_["wand"] = m_; Z_["oeffnung"] = Z_["oeffnung"] & m_; np.savez_compressed(f_, **Z_); return Z_, m_
        if wf is not None and not rc and os.path.exists(r0):              # 17.11.2026: Lochanteil nur INNERHALB der freien Wandflaeche und ohne Oeffnungen (Arkaden, Tore sind kein fehlendes Netz)
            netz_vorn(a.netz, r0); Z_, m_ = wand_eintragen(r0); zaehl = m_ & ~Z_["oeffnung"]; w["loch_wand"] = round(float(((Z_["rel"] == 0.0) & zaehl).sum() / max(zaehl.sum(), 1)), 3); leer = w["loch_wand"] > 0.6
            print(f"    Wandflaeche (LoD2) {w['wand_m2']} m2 bis z {w['z1']:.1f}, frei {w['frei_m2']} m2; Loecher in der freien Wand ohne Oeffnungen {w['loch_wand'] * 100:.0f} %", flush=True)
        if leer:                                                          # 16.11.2026 (Haertetest ober_tvdr): Netz deckt die Wand nicht -> frueher AUS. Jetzt: leeres Relief als Traeger, Putz und Steine NUR aus Fotos (Stufe 5c ab Boden)
            w["netz"] = "deckt die Wand nicht"; print("    Netz deckt die Wand nicht - nur Fotostufe", flush=True)
            if not a.fotosteine or not fotos or lauf([os.path.join(HIER, "relief_einsatz.py"), "-", r0, "--ecke_a", *map(str, w["a"]), "--ecke_b", *map(str, w["b"]), "--aussen", *map(str, w["aussen"]), "--feld", "0.1", str(round(L - 0.1, 2)), "0", str(w["z1"]), "--px", str(a.px)]) != 0: w["aus"] = "kein Netz, keine Fotostufe"; return
            if wf is not None: wand_eintragen(r0)
        Z = np.load(r0); w["loch"] = round(float(Z["lochanteil"]), 3); w["oeffnung"] = round(float(Z["oeffnung"].mean()), 3)
        quelle = r0
        def fein_zone(z1f):                                           # lokale Feinrechnung der Steinzone z 0..z1f (GPU); Quaderwand UND Steinzone einer Putzwand (24.11.2026)
            w["steinzone_z1"] = z1f
            if z1f >= 2.0:
                feld = ["0.1", str(round(L - 0.1, 2)), "0", str(z1f)]; rf_ = _gpu_run(["/media/oem/scan/venv-colmap/bin/python", "-I", os.path.join(HIER, "tiefe_lokal.py"), a.objekt, a.fein[0], a.fein[1], "--name", w["name"] + "_fein", "--a", *map(str, w["a"]), "--b", *map(str, w["b"]),
                                                                                                           "--aussen", *map(str, w["aussen"]), "--feld", *feld, "--max_size", a.fein_max_size] + (["--massstab", *a.massstab] if a.massstab else []), capture_output=True, text=True)
                print("   ", (rf_.stdout.strip().splitlines() or [rf_.stderr.strip()[-200:]])[-1][:200], flush=True); absturz_merken(rf_, [os.path.join(HIER, "tiefe_lokal.py")]); rfe = os.path.join(rd, w["name"] + "_fein.npz")
                if rf_.returncode == 2:                                   # Guard: Buendel und Bildordner passen nicht (z. B. entzerrtes Buendel + Originalfotos) -> Feinrechnung fuer ALLE Waende aus, laut
                    FEIN_AUS[0] = (rf_.stdout.strip().splitlines() or ["?"])[-1][:400]; w["fein_aus"] = FEIN_AUS[0]; print("    FEIN UEBERSPRUNGEN (alle Waende):", FEIN_AUS[0], flush=True)
                elif rf_.returncode == 3: w["fein_aus"] = (rf_.stdout.strip().splitlines() or ["?"])[-1][:300]; print("    FEIN OHNE ABDECKUNG:", w["fein_aus"], flush=True)
                if rf_.returncode == 0 and os.path.exists(rfe) and lauf([os.path.join(HIER, "relief_mischen.py"), rfe, r2, os.path.join(rd, w["name"] + "_misch.npz")]) == 0:
                    w["fein_feld"] = [0.0, round(L, 2), 0.0, round(z1f - 0.1, 2)]; w["fein_anteil"] = round(float(np.load(os.path.join(rd, w["name"] + "_misch.npz"))["fein"].mean()), 3)
        # 17.11.2026 QUADER-TOR VOR Putzglaetten und Steine-Generieren: beide Stufen setzen einen Putzbau mit Werkstein voraus (Schwabentor). Am Kaufhaus (roter Putz) erklaerte relief_putz 90 % der Wand zu "Stein"
        # und steine_generieren ueberschrieb Fenster und Figuren des echten Netz-Reliefs mit erfundenen Kissen (30 % der Flaeche). Probe: steine_aus_foto.py auf der ganzen Wand (bestes Foto, Verdeckung gegen
        # Modell + LoD2-Nachbarn); rc 5 = das Foto zeigt KEIN Fugenraster -> Netz-Relief bleibt roh (nur kleine Loecher glatt gefuellt), keine Fotosteine. rc 0 = Quaderwerk -> Ablauf wie bisher.
        # Anderer Ausgang (kein Foto, kein Gegenfoto, zu grob) = unbekannt -> Ablauf wie bisher.
        stl_ = os.path.join(os.path.dirname(os.path.dirname(od)), json.load(open(a.objekt))["stl"]); verd = ",".join(q_ for q_ in (stl_, nb_stl, a.nachbar_stl) if q_); rpr = os.path.join(rd, w["name"] + "_tor.npz")
        if a.fotosteine and os.path.exists(stl_):
            rc_t = lauf([os.path.join(HIER, "steine_aus_foto.py"), r0, rpr, "-", "0", "-", "--foto", "auto", "--objekt", a.objekt, "--stl", verd, "--feld", "0.1", str(round(L - 0.1, 2)), "0", str(w["z1"]), "--px", "0.03", "--nah", "0", "--streng"] + (["--massstab", *a.massstab] if a.massstab else []))
            w["quader"] = True if rc_t == 0 else (False if rc_t == 5 else None)
            if rc_t == 0 and os.path.exists(rpr) and "gestalt_quelle" in np.load(rpr).files: w["quader_quelle"] = json.loads(str(np.load(rpr)["gestalt_quelle"]))      # 12.12.2026: woher das Ja kommt
            # 24.11.2026 QUADER-TOR JE ZONE: 'kein Fugenraster' auf der ganzen Wand heisst nicht 'nirgends Stein' (Schwabentor Sued/Nord: unten Quader bis zur Putzkante,
            # oben Putz mit Wandgemaelde). Steinzone aus dem Wandbild (steinzone_wandbild), dort das Tor noch einmal - Fugenraster in der Zone -> Zone = Stein, Rest = Putz.
            if rc_t == 5 and not leer and os.environ.get("OHNE_STEINZONE") != "1":
                sz_ = steinzone_wandbild(Z, a.objekt)
                if sz_:
                    rc_z = lauf([os.path.join(HIER, "steine_aus_foto.py"), r0, rpr, "-", "0", "-", "--foto", "auto", "--objekt", a.objekt, "--stl", verd, "--feld", "0.1", str(round(L - 0.1, 2)), str(sz_[0]), str(sz_[1]), "--px", "0.03", "--nah", "0", "--streng"] + (["--massstab", *a.massstab] if a.massstab else []))
                    w["steinzone_tor"] = dict(zone=list(sz_), rc=rc_z)
                    if rc_z == 0 and os.path.exists(rpr) and "gestalt_quelle" in np.load(rpr).files: w["steinzone_quelle"] = json.loads(str(np.load(rpr)["gestalt_quelle"]))      # 12.12.2026: Steinurteil (Schichttor/Mehrfoto-Einigkeit), Fotozahl
                    if rc_z == 0: w["steinzone"] = list(sz_); w["steinzone_fotos"] = int(np.load(rpr).get("fotos_einig", 0)) if os.path.exists(rpr) else 0; print(f"    Quader-Tor je Zone: Steinzone z {sz_[0]:.1f}..{sz_[1]:.1f} m hat Fugenraster (Wandbild + Foto) - dort Stein, darueber Putz", flush=True)
                    else: print(f"    Quader-Tor je Zone: Wandbild-Steinzone z {sz_[0]:.1f}..{sz_[1]:.1f} m, Foto ohne Fugenraster (rc {rc_z}) - ganze Wand Putz", flush=True)
            for q_ in (rpr, rpr[:-4] + ".jpg"):
                if os.path.exists(q_) and rc_t != 0: os.remove(q_)
        if w.get("quader") is False:
            if leer: w["aus"] = "kein Netz in der Wand und kein Quaderwerk im Foto (Quader-Tor) - nichts zu tun"; print("    AUS:", w["aus"], flush=True); return
            w.update(relief_roh(r0, r2, a.px, steinzone=w.get("steinzone"))); print(f"    kein Quaderwerk im Foto" + (f" ausser der Steinzone z {w['steinzone'][0]:.1f}..{w['steinzone'][1]:.1f} m (dort Netz-Relief roh, ohne Putzglaettung)" if w.get("steinzone") else "") + f": Netz-Relief roh, kleine Loecher glatt gefuellt ({w['gefuellt'] * 100:.1f} % der Flaeche), Oeffnungen als Ruecksprung, Relief {w['vorstand'] * 100:.0f} cm vor die Wandebene, keine generierten Steine", flush=True)
            for q_ in (r1, r1[:-4] + ".jpg", os.path.join(rd, w["name"] + "_foto.npz"), os.path.join(rd, w["name"] + "_foto.jpg")):      # Reste eines frueheren Laufs (Putzmaske/Fotosteine) gelten nicht mehr
                if os.path.exists(q_): os.remove(q_)
            if w.get("steinzone") and a.fein and not FEIN_AUS[0]: fein_zone(round(min(w["steinzone"][1], 12.0), 2))      # Steinzone: lokale Feinrechnung wie an Quaderwaenden (hoechstens 12 m wie steinzone_oben)
            elif w.get("steinzone") and FEIN_AUS[0]: w["fein_aus"] = FEIN_AUS[0]
            return
        if fotos and lauf([os.path.join(HIER, "relief_putz.py"), r0, r1, a.objekt, *fotos, "--feld", "0", str(L), "0", str(w["z1"])] + (["--massstab", *a.massstab] if a.massstab else [])) == 0:
            quelle = r1; w["putz"] = round(float(np.load(r1)["putz"].mean()), 3)
        if leer:
            if quelle != r1: w["aus"] = "kein Netz und kein Putz erkannt (Fotofarbe) - nichts zu tun"; print("    AUS:", w["aus"]); return
            import shutil; shutil.copy(r1, r2); w["generiert"] = 0.0
        elif lauf([os.path.join(HIER, "steine_generieren.py"), quelle, r2, "--max_loch_m2", "1.5"]) == 0: w["generiert"] = round(float(np.load(r2)["generiert_anteil"]), 3)
        else: w["aus"] = "steine_generieren fehlgeschlagen"; return
        fab = 0.0 if leer else a.foto_ab
        w["foto_ab"] = fab
        if a.fotosteine and "putz" in np.load(quelle).files and w["z1"] > fab + 2.0:      # 16.11.2026 Stufe 5c: oberhalb --foto_ab (Strassenfotos zu flach fuer brauchbares Scan-Relief) Quader/Gewaende/Baender
            rfo = os.path.join(rd, w["name"] + "_foto.npz")                                 # mit Fugen aus dem BESTEN Foto, direkt auf der Wandebene, Verdeckung gegen das Modell + Gegenfoto (Baeume)
            cmd5 = [os.path.join(HIER, "steine_aus_foto.py"), quelle, rfo, "-", "0", "-", "--foto", "auto", "--objekt", a.objekt, "--stl", verd,
                    "--feld", "0.1", str(round(L - 0.1, 2)), str(fab), str(w["z1"]), "--px", "0.03", "--nah", "0", "--streng"] + (["--massstab", *a.massstab] if a.massstab else [])
            fotostufe(w, quelle, rfo, fab, lauf, cmd5 if os.path.exists(stl_) else None, a.objekt, leer)      # 16.12.2026 P-S Klasse C: nie still (foto_feld_aus), Wandbild bei fehlenden Fotodaten
        elif a.fotosteine and w.get("quader") is not False and w["z1"] > fab + 2.0:
            w["foto_feld_aus"] = dict(rc=None, grund="Stufe 5c nicht gelaufen: Relief ohne Putzmaske (relief_putz ohne Ergebnis)"); print("    FOTOSTEIN-FELD FEHLT:", w["foto_feld_aus"]["grund"], flush=True)
        if leer:
            if not w.get("foto_feld"): w["aus"] = "kein Netz und kein brauchbares Foto fuer Steine"; print("    AUS:", w["aus"]); return
            w["nur_foto"] = True                                          # anbauen(): nur die Fotoplatte, keine leere Grundplatte (gab 193 Splitterkoerper am Haertetest)
        if a.fein and not leer and FEIN_AUS[0]:                           # 21.11.2026: Guard von tiefe_lokal (Buendel/Bilder unpassend) gilt fuer alle Waende - nicht je Wand 10 min neu versuchen
            w["fein_aus"] = FEIN_AUS[0]
        if a.fein and not leer and not FEIN_AUS[0]:                       # Steinzone = Zeilen mit >= 30 % echtem Nicht-Putz-Relief; zusammenhaengender Block von unten, hoechstens 12 m
            Zv = np.load(r2); fein_zone(steinzone_oben(Zv["rel"], Zv["putz"] if "putz" in Zv.files else None, a.px))
    _waende_parallel(W, _wand, a.objekt if not a.wand else None)
    rot = fotostein_rot(W, a.foto_ab) if a.fotosteine else []           # 16.12.2026 P-S Klasse C: Steinwand ohne Fotostein-Feld = ROT (tools/rot_inventar.py liest 'rot' der JSON)
    for z_ in rot: print("FOTOSTEIN ROT:", z_, flush=True)
    os.makedirs(os.path.join(od, "audit"), exist_ok=True); json.dump(dict(netz=a.netz, waende=W, rot=rot), open(os.path.join(od, "audit", "fassaden_kette.json"), "w"), indent=1, ensure_ascii=False)
    print("->", os.path.join(od, "audit", "fassaden_kette.json"), "| ANSEHEN: relief/<wand>_voll.jpg")
    n_rel = sum(1 for w in W if not w.get("aus"))                         # 17.11.2026 (Durchsicht): die Stufe endete IMMER mit rc 0 - auch ohne ein einziges Relief und nach Abstuerzen der Teilwerkzeuge
    abstuerze += _CODEFEHLER
    if abstuerze: print(f"FEHLER: {len(abstuerze)} Teilwerkzeug-Absturz/Abstuerze (Ergebnis der betroffenen Waende unvollstaendig): " + " | ".join(abstuerze[:4]), flush=True); return 3
    if n_rel == 0: print(f"FEHLER: KEIN Relief fuer irgendeine der {len(W)} Waende (alle 'aus': " + "; ".join(sorted({str(w.get('aus')) for w in W}))[:300] + ") - die Stufe hat nichts geliefert", flush=True); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
