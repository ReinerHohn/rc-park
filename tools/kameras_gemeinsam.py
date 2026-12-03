#!/usr/bin/env python3
"""kameras_gemeinsam.py - GEMEINSAME KAMERA (Intrinsik) je Geraet + Format + Zoomstufe statt je Bild eine eigene (02.12.2026, Nutzer: "In Kette, wenn nicht schlechter").
Synonyme: Kameragruppen, gemeinsame Intrinsik, Brennweite je Geraet, Zoomstufe, Digitalzoom, Einzelkameras, single camera, shared intrinsics.
Verwandt: tools/sfm_netz.py (kamera_gruppen vor dem Mapper, nutzt geraet_schluessel/hf_anteil), tools/handy_kalibrieren.py (f/k1 je Formatgruppe unabhaengig),
tools/handy_zoom_verdacht.py (Zoom ueber f-Profil je Bild), tools/sfm_db_variante.py (--kamera-je-clip), tools/brennweite_schaerfe.py (wandernde Brennweiten).
Vorlaeufer: /media/oem/rcdaten/tmp/kalib_0212/gemeinsam.py (Versuch 02.12.: Zusammenlegen ueber das Textformat, feste 1,5 %-Luecke).

ANLASS (Schwabentor-1122, sfm/sparse_dicht, 595 Bilder): 374 eigene Fotos (nubia Z2462N) hatten 325 Einzelkameras (f 2669..2971 px bei 1x, 27 Fotos 7474..8391 px =
digitaler Zoom 2,7-3x). Zusammengelegt + Buendelausgleich: Rueckprojektion eigene Fotos Median 1,205 -> 1,194 px, gemeinsam f 2790 px, k1 0,021
(Versuch /media/oem/rcdaten/tmp/kalib_0212/gemeinsam.py). FALLEN: (1) das Handy schreibt IMMER FocalLength 5,25 mm - Zoom ist im EXIF NICHT erkennbar;
(2) Zoomfotos/entartete Kameras in der 1x-Gruppe -> Rueckprojektion 1,2 -> 5,3 px. Darum:
  ZOOM AUS DEM BILDINHALT (hf_anteil): digitaler Zoom = Ausschnitt hochskaliert -> oberhalb Nyquist/Zoomfaktor (0,5/2,7 = 0,19 cyc/px) fehlt fast alle Energie.
    Mass = Spektralenergie im Band 0,2..0,5 cyc/px / Energie 0,02..0,5 cyc/px (Graubild der ORIGINALdatei, 5 Ausschnitte 512 x 512, Hanning, Median).
    Gemessen an 444 eigenen Fotos: Zoom 0,0011..0,0051 (27), 1x 0,029..0,25 (293, typ. 0,09) -> ZOOM_HF_SCHWELLE = geometr. Mittel der Grenzen.
    GRENZE: erkennt Zoom >= ~2,5x sicher (Bandgrenze 0,2); 2x-Digitalzoom fuellt das Band teilweise. Unscharfe 1x-Fotos koennen als Zoom gelten -> bleiben
    einzeln (sichere Richtung). Optischer Tele-Wechsel aendert die EXIF-Brennweite -> eigener Schluessel.
  GERAET (geraet_schluessel): Make, Model, EXIF-FocalLength, Seriennummer/Objektiv (falls im EXIF), GESPEICHERTE Bildgroesse (enthaelt die Ausrichtung: Hochformat
    3000x4000 und Querformat 4000x3000 haben vertauschte Intrinsik; das Orientation-Tag allein aendert die Pixel nicht, COLMAP liest die gespeicherten Pixel).
    Videobilder '<quelle>video_frames_<clip>__vf_NNN' ohne EXIF: Geraet = Quellordner-Praefix (nur wenn nicht leer, z. B. 'eigen__'; ANNAHME: eine Sammlung = ein
    Geraet) + Bildgroesse; Fremdvideos ohne Praefix bleiben je Clip (wie bisher, sfm_db_variante --kamera-je-clip). Fotos ohne EXIF-Modell: einzeln.
  STUFEN (stufen): OHNE SfM (sfm_netz.py vor dem Mapper) -> 1x-Fotos je Geraet eine Kamera, Zoomfotos EINZELN (Zoomfaktor unbekannt, sicher).
    MIT SfM (Einzelbrennweiten liegen vor) -> 1x = +-ENTARTET_REL um den Median, Zoomfotos nach Brennweite sortiert und an LUECKEN getrennt:
    Luecke > max(LUECKE_FAKTOR x robuste rel. Streuung der 1x-Einzelbrennweiten x f/f_1x, LUECKE_MIN). Begruendung: die Einzelbrennweiten derselben Stufe
    streuen mit dem Schaetzfehler, und der waechst mit dem Zoom (Schwabentor robuste MAD 1x 0,45 %, 2,95x 0,93 %); eine echte Stufe liegt mehr als 3 Sigma
    daneben. Schwabentor: 8022 vs 8196 px (2,2 %, Grenze dort 4,0 %) = EINE Stufe (im Versuch mit fester 1,5 %-Luecke getrennt; die 6-Foto-Gruppe wanderte
    im Ausgleich mit eigener gemeinsamer Kamera von 8012 auf 8365 px, also zur 17-Foto-Gruppe 8279 px); 7523 vs 7985 (6,1 %, Grenze 3,7 %) = zwei Stufen.
    Entartet (f <= 0 oder > ENTARTET_REL neben dem Stufenmedian) und widerspruechlich (Zoom-Inhalt mit 1x-Brennweite) -> einzeln. Stufen mit 1 Bild -> einzeln.

AUFRUFE
  A) Nachtraeglich fuer eine BESTEHENDE Rekonstruktion (nie ueberschreiben, Ausgabe nur in --aus):
     tools/py col tools/kameras_gemeinsam.py <sparse> --bilder <fotoordner> --aus <neuer_ordner> [--trocken] [--kontrolle] [--iter 1000]
     Zusammenlegen ueber das Textformat (pycolmap 4.2 laesst camera_id eines Bildes nicht aendern), Start = Median der Einzelparameter, Buendelausgleich
     (f + k frei, Hauptpunkt fest, CAUCHY), Rueckprojektion je Bild vorher/nachher (Median der Residuen je Bild) -> <aus>/vergleich.json.
     TOR "nicht schlechter": Median der zusammengelegten Bilder <= vorher + TOR_MEDIAN_PX UND hoechstens TOR_SCHLECHTER_ANTEIL der zusammengelegten Bilder
     > TOR_SCHLECHTER_PX schlechter. Bestanden -> Modell in <aus>, rc 0. Nicht bestanden -> Modell nur in <aus>/verworfen/, rc 3 (alte Kameras behalten).
     --kontrolle: derselbe Ausgleich OHNE Zusammenlegen (trennt Gewinn durch Zusammenlegen von Gewinn durch blosses Nachrechnen).
     --trocken: nur Plan (Gruppen, Stufen, einzeln + Grund) -> <aus>/plan.json, rc 0.
  B) TOR "Kameras je Geraet" (SfM-Tor, gesamtkette Stufe tore):
     tools/py col tools/kameras_gemeinsam.py <sparse> --bilder <fotoordner> --pruefen [--json <datei>]
     je (Geraet, Format): Zahl der Kameras gegen Zahl der Brennweitenstufen (Luecken wie oben). Mehr als Stufen + max(TOR_EINZEL_MIN, TOR_EINZEL_ANTEIL x Bilder)
     -> GELB 'Einzelkameras statt gemeinsamer Kamera', rc 3; sonst rc 0. Begruendung: nach dem Zusammenlegen bleiben nur Entartete einzeln (Schwabentor 0..6 %
     der Bilder), 10 % ist Puffer; 325 Kameras bei 3 Stufen und 320 Bildern sind klar daneben.
Exit: 0 = ok/gruen, 3 = Tor nicht bestanden / GELB, 1 = Fehler. Test: tools/test_kameras_gemeinsam.py. Umgebung: venv-colmap (pycolmap) fuer A und B;
die reinen Funktionen (hf_anteil, geraet_schluessel, stufen, tor_kameras_je_geraet) brauchen nur numpy + PIL (sfm_netz.kamera_gruppen nutzt sie).
"""
import os, sys, re, json, glob, shutil, argparse, collections
import numpy as np

HF_BAND = (0.2, 0.5)            # Klasse A: oberhalb 0,5/Zoomfaktor (2,5x -> 0,2 cyc/px) ist ein hochskalierter Ausschnitt leer; 0,5 = Nyquist
HF_BASIS = (0.02, 0.5)          # Klasse A: Bezugsenergie ohne Gleichanteil/Beleuchtungsverlauf (unter 0,02 cyc/px = Perioden > 50 px)
AUSSCHNITT = 512                # Kantenlaenge der Ausschnitte (Rechenraster)
ZOOM_HF_SCHWELLE = 0.012        # Klasse B, aus Daten: geometr. Mittel aus max Zoom 0,0051 und min 1x 0,027 (444 Fotos Schwabentor, zoom_hf.json 02.12.)
ENTARTET_REL = 0.15             # Klasse B: > 15 % neben dem Stufenmedian = entartete Einzelkamera (wie sfm_netz PRIOR_TOL; 1x-Streuung p10..p90 nur 3 %)
LUECKE_FAKTOR = 3.0             # Klasse A: 3 Sigma der Einzelbrennweiten-Streuung trennt Stufen
LUECKE_MIN = 0.022              # Klasse B: Untergrenze der Luecke = 2 x Kalibrierstreuung 1,1 % (2790 +- 30 px, Doku/projekt/foto-sfm/kameras.md 06.11.)
TOR_MEDIAN_PX = 0.1             # Klasse B: Nutzer/Auftrag 02.12.: Median darf hoechstens 0,1 px schlechter werden (Versuch: 1,205 -> 1,194)
TOR_SCHLECHTER_PX = 0.5         # Klasse B: ein Bild gilt als schlechter ab +0,5 px Median-Residuum (halbes Pixel, Auftrag 02.12.)
TOR_SCHLECHTER_ANTEIL = 0.05    # Klasse B: hoechstens 5 % der zusammengelegten Bilder schlechter (Auftrag 02.12.)
TOR_EINZEL_ANTEIL = 0.10        # Klasse B: erlaubte Einzelkameras je Geraet/Format (entartete Schwabentor 0..6 %, Puffer)
TOR_EINZEL_MIN = 2              # mindestens 2 erlaubte Einzelkameras (kleine Gruppen)
VIDEO_RE = re.compile(r"^(.*?)video_frames_(.+?)__vf_\d+\.[A-Za-z]+$")


# ---------------------------------------------------------------- reine Funktionen (numpy + PIL)
def hf_anteil(bild):
    """Anteil der Spektralenergie im Band HF_BAND an der Energie in HF_BASIS (cyc/px). bild = Pfad oder 2D-Array (grau).
    Median ueber 5 Ausschnitte (Mitte + 4 Viertelmitten), Hanning-Fenster. Digitaler Zoom (hochskalierter Ausschnitt) -> nahe 0."""
    if isinstance(bild, str):
        from PIL import Image
        g = np.asarray(Image.open(bild).convert("L"), dtype=np.float32)
    else: g = np.asarray(bild, dtype=np.float32)
    H, W = g.shape; a = min(AUSSCHNITT, H, W)
    mitten = [(H // 2, W // 2), (H // 4, W // 4), (H // 4, 3 * W // 4), (3 * H // 4, W // 4), (3 * H // 4, 3 * W // 4)]
    fy = np.fft.fftfreq(a)[:, None]; fx = np.fft.fftfreq(a)[None, :]; r = np.hypot(fx, fy)
    band = (r >= HF_BAND[0]) & (r <= HF_BAND[1]); basis = (r >= HF_BASIS[0]) & (r <= HF_BASIS[1]); win = np.outer(np.hanning(a), np.hanning(a))
    werte = []
    for cy, cx in mitten:
        y0 = min(max(0, cy - a // 2), H - a); x0 = min(max(0, cx - a // 2), W - a); t = g[y0:y0 + a, x0:x0 + a]
        P = np.abs(np.fft.fft2((t - t.mean()) * win)) ** 2; e = float(P[basis].sum())
        if e > 0: werte.append(float(P[band].sum()) / e)
    return float(np.median(werte)) if werte else 0.0


def ist_zoom(hf):
    return hf is not None and hf < ZOOM_HF_SCHWELLE


def video_quelle(name):
    """(praefix, clip) fuer Videobilder '<praefix>video_frames_<clip>__vf_NNN.jpg', sonst None."""
    m = VIDEO_RE.match(os.path.basename(name))
    return (m.group(1).strip("_"), m.group(2)) if m else None


def geraet_schluessel(name, pfad=None):
    """Geraet + Format eines Bildes als Tupel, oder None (einzeln lassen). Fotos: ('foto', Make, Model, EXIF-FocalLength, Seriennr/Objektiv, W, H) aus dem EXIF der Datei.
    Videobilder ohne EXIF: ('video', Quell-Praefix, W, H), nur mit nicht leerem Praefix (Fremdvideos bleiben je Clip). Fotos ohne EXIF-Modell -> None."""
    from PIL import Image
    try: im = Image.open(pfad or name); W, H = im.size; ex = im.getexif(); sub = ex.get_ifd(0x8769)
    except Exception: return None
    model = str(ex.get(0x0110) or "").strip().strip("\x00")
    if model:
        fl = sub.get(0x920A); fl = round(float(fl), 3) if fl else None
        extra = str(sub.get(0xA431) or sub.get(0xA434) or "").strip().strip("\x00")
        return ("foto", str(ex.get(0x010F) or "").strip().strip("\x00"), model, fl, extra, W, H)
    v = video_quelle(name)
    if v and v[0]: return ("video", v[0], W, H)
    return None


def geraet_text(k):
    """Lesbarer Geraetename eines Schluessels (ohne Format)."""
    return " ".join(str(x) for x in list(k)[1:-2] if x not in (None, ""))


def luecke_bei(f, f_ref, sigma):
    """Trennluecke (relativ) zwischen Brennweitenstufen bei Brennweite f: max(LUECKE_FAKTOR x sigma x f/f_ref, LUECKE_MIN). Die relative Streuung der
    Einzelbrennweiten waechst mit dem Zoom (schmaleres Bildfeld = schwaecherer Perspektivhinweis): Schwabentor 1x 0,45 %, 2,95x 0,93 % (robuste MAD)."""
    return max(LUECKE_FAKTOR * sigma * (f / f_ref if f_ref else 1.0), LUECKE_MIN)


def _cluster(items, f_ref, sigma):
    """items = [(name, f)] -> Liste von Listen, nach f sortiert und an relativen Luecken > luecke_bei(f) getrennt."""
    items = sorted(items, key=lambda x: x[1]); out = []; cur = []
    for it in items:
        if cur and it[1] / cur[-1][1] - 1 > luecke_bei(cur[-1][1], f_ref, sigma): out.append(cur); cur = []
        cur.append(it)
    if cur: out.append(cur)
    return out


def stufen(eintraege):
    """eintraege = [(name, f, zoom)] EINES Geraets/Formats; zoom True/False aus hf_anteil, None = unbekannt (Video, Tor ohne Bildinhalt).
    -> (stufen, einzeln, info): stufen = [dict(stufe, bilder, f_median)], einzeln = {name: grund}, info = dict(f_ref, sigma_rel, luecke).
    f = None (noch keine SfM): 1x-Bilder eine Stufe, Zoom/unbekannt einzeln."""
    einzeln = {}; st = []
    if all(f is None for _, f, _ in eintraege):
        eins = [n for n, _, z in eintraege if z is False]
        for n, _, z in eintraege:
            if z is not False: einzeln[n] = "Zoom (Bildinhalt) ohne SfM-Brennweite - Zoomfaktor unbekannt" if z else "Zoom unbekannt"
        if len(eins) >= 2: st.append(dict(stufe="1x", bilder=sorted(eins), f_median=None))
        else: einzeln.update({n: "1x-Gruppe mit nur 1 Bild" for n in eins})
        return st, einzeln, dict(f_ref=None, sigma_rel=None, luecke=None)
    ok = []
    for n, f, z in eintraege:
        if f is None or not np.isfinite(f) or f <= 0: einzeln[n] = "Brennweite <= 0 / fehlt (entartet)"
        else: ok.append((n, float(f), z))
    ref = [x for x in ok if x[2] is False] or [x for x in ok if x[2] is None]
    if not ref:                                                          # nur Zoomfotos: ohne 1x-Bezug Luecke = Untergrenze
        f_ref = None; sigma = 0.0
    else:
        f_ref = float(np.median([f for _, f, _ in ref])); rel = np.array([f / f_ref - 1 for _, f, _ in ref]); rel = rel[np.abs(rel) <= ENTARTET_REL]
        sigma = float(1.4826 * np.median(np.abs(rel - np.median(rel)))) if len(rel) else 0.0
    luecke = luecke_bei(f_ref or 1.0, f_ref, sigma); kand = []
    for n, f, z in ok:
        if z is False:
            if abs(f / f_ref - 1) <= ENTARTET_REL: kand.append((n, f))
            else: einzeln[n] = f"1x-Bildinhalt, f {f:.0f} px > {ENTARTET_REL:.0%} neben 1x-Median {f_ref:.0f} (entartet)"
        elif z is True:
            if f_ref is not None and f <= f_ref * (1 + ENTARTET_REL): einzeln[n] = f"Zoom-Bildinhalt, aber f {f:.0f} px wie 1x ({f_ref:.0f}) - widerspruechlich"
            else: kand.append((n, f))
        else: kand.append((n, f))
    if any(z is False for _, _, z in ok):                               # Fotos mit Inhaltsurteil: 1x eine Stufe, Zoom nach Luecken
        eins = [x for x in kand if next(z for n_, _, z in ok if n_ == x[0]) is False]; zoom = [x for x in kand if x not in eins]
        gruppen = ([eins] if eins else []) + _cluster(zoom, f_ref, sigma)
    else: gruppen = _cluster(kand, f_ref, sigma)
    for g in gruppen:
        med = float(np.median([f for _, f in g])); gut = [(n, f) for n, f in g if abs(f / med - 1) <= ENTARTET_REL]
        for n, f in g:
            if (n, f) not in gut: einzeln[n] = f"f {f:.0f} px > {ENTARTET_REL:.0%} neben Stufenmedian {med:.0f} (entartet)"
        if len(gut) < 2: einzeln.update({n: "Stufe mit nur 1 Bild" for n, _ in gut}); continue
        med = float(np.median([f for _, f in gut]))
        name = "1x" if f_ref is not None and abs(med / f_ref - 1) <= ENTARTET_REL else (f"zoom{med / f_ref:.2f}x" if f_ref else f"f{med:.0f}")
        st.append(dict(stufe=name, bilder=sorted(n for n, _ in gut), f_median=med))
    return st, einzeln, dict(f_ref=f_ref, sigma_rel=round(sigma, 5), luecke=round(luecke, 5))


def tor_kameras_je_geraet(bilder):
    """bilder = [(name, schluessel, camera_id, f)] -> (gelb: bool, zeilen: [dict]). Je Schluessel (Geraet, Format): Kameras gegen Brennweitenstufen (zoom unbekannt)."""
    je = collections.defaultdict(list)
    for n, k, cid, f in bilder:
        if k is not None: je[k].append((n, cid, f))
    zeilen = []; gelb = False
    for k, L in sorted(je.items(), key=lambda kv: -len(kv[1])):
        st, einz, info = stufen([(n, f, None) for n, _, f in L]); n_kam = len({c for _, c, _ in L}); erlaubt = len(st) + max(TOR_EINZEL_MIN, TOR_EINZEL_ANTEIL * len(L))
        z = dict(geraet=geraet_text(k), format=f"{k[-2]}x{k[-1]}", bilder=len(L), kameras=n_kam, stufen=len(st),
                 stufen_f=[round(s["f_median"]) for s in st], entartet=len(einz), erlaubt=round(erlaubt, 1), gelb=n_kam > erlaubt)
        gelb |= z["gelb"]; zeilen.append(z)
    return gelb, zeilen


# ---------------------------------------------------------------- pycolmap-Teil
def rueckprojektion_je_bild(rec):
    """{bildname: Median der Rueckprojektionsfehler (px) seiner beobachteten 3D-Punkte}."""
    e = {}
    for im in rec.images.values():
        if not im.has_pose: continue
        pts = [(p.xy, p.point3D_id) for p in im.points2D if p.has_point3D()]
        if not pts: continue
        xy = np.array([p[0] for p in pts]); X = np.array([rec.points3D[p[1]].xyz for p in pts])
        M = im.cam_from_world().matrix(); Xc = X @ M[:, :3].T + M[:, 3]; vor = Xc[:, 2] > 1e-9
        if not vor.any(): continue
        uv = np.asarray(rec.cameras[im.camera_id].img_from_cam(Xc[vor]), dtype=float); d = np.linalg.norm(uv - xy[vor], axis=1); d = d[np.isfinite(d)]
        if len(d): e[im.name] = float(np.median(d))
    return e


def bild_pfade(ordner):
    return {os.path.basename(p): p for p in glob.glob(os.path.join(ordner, "**", "*"), recursive=True) if os.path.isfile(p)}


def plan_erstellen(rec, bilder_ordner, hf_cache=None):
    """-> (plan, hf): plan = dict(gruppen=[...], einzeln={name: grund}, ohne_geraet=n); je Stufe camera_ids + Startparameter (Median)."""
    pf = bild_pfade(bilder_ordner); hf = dict(hf_cache or {}); je = collections.defaultdict(list); ohne = 0
    for im in rec.images.values():
        if not im.has_pose: continue
        p = pf.get(os.path.basename(im.name)); k = geraet_schluessel(im.name, p) if p else None
        if k is None: ohne += 1; continue
        z = None
        if k[0] == "foto":
            if im.name not in hf: hf[im.name] = hf_anteil(p)
            z = ist_zoom(hf[im.name])
        je[k].append((im.image_id, im.name, float(rec.cameras[im.camera_id].params[0]), z))
    gruppen = []; einzeln = {}
    for k, L in sorted(je.items(), key=lambda kv: -len(kv[1])):
        id_von = {n: i for i, n, _, _ in L}; modelle = {rec.cameras[rec.images[i].camera_id].model for i, _, _, _ in L}
        if len(modelle) > 1: einzeln.update({n: f"Geraet {k[2] if len(k) > 2 else k} mit mehreren Kameramodellen {sorted(map(str, modelle))}" for _, n, _, _ in L}); continue
        st, einz, info = stufen([(n, f, z) for _, n, f, z in L]); einzeln.update(einz)
        for s in st:
            ids = [id_von[n] for n in s["bilder"]]; P = np.array([rec.cameras[rec.images[i].camera_id].params for i in ids])
            gruppen.append(dict(geraet=[str(x) for x in k], stufe=s["stufe"], bilder=s["bilder"], kameras_vorher=len({rec.images[i].camera_id for i in ids}),
                                f_vorher=[float(P[:, 0].min()), float(P[:, 0].max())], start=np.median(P, axis=0).tolist(), ziel_kamera=int(rec.images[ids[0]].camera_id),
                                camera_ids=sorted({int(rec.images[i].camera_id) for i in ids}), luecke=info["luecke"], sigma_rel=info["sigma_rel"]))
    return dict(gruppen=gruppen, einzeln=einzeln, ohne_geraet=ohne), hf


def zusammenlegen(rec, plan, arbeit):
    """Kameras je Stufe ueber das Textformat zusammenlegen (cameras/rigs/frames/images.txt) -> neue Reconstruction. arbeit = leerer Ordner (wird befuellt)."""
    import pycolmap
    zu = {}; start = {}
    for g in plan["gruppen"]:
        for c in g["camera_ids"]: zu[c] = g["ziel_kamera"]
        start[g["ziel_kamera"]] = g["start"]
    os.makedirs(arbeit, exist_ok=True); rec.write_text(arbeit); rig_von = {}
    for l in open(os.path.join(arbeit, "rigs.txt")):
        if l.strip() and not l.startswith("#"): t = l.split(); rig_von[int(t[3])] = int(t[0])
    weg = lambda c: c in zu and zu[c] != c
    def cams(L):
        out = []
        for l in L:
            if l.startswith("#") or not l.strip(): out.append(l); continue
            t = l.split(); c = int(t[0])
            if weg(c): continue
            if c in start: t = t[:4] + [repr(float(x)) for x in start[c]]
            out.append(" ".join(t))
        return out
    def rigs(L): return [l for l in L if l.startswith("#") or not l.strip() or not weg(int(l.split()[3]))]
    def frames(L):
        out = []
        for l in L:
            if l.startswith("#") or not l.strip(): out.append(l); continue
            t = l.split()
            if int(t[9]) != 1: raise SystemExit(f"Frame {t[0]} mit {t[9]} Sensoren - Mehrkamera-Rigs werden nicht zusammengelegt")
            c = int(t[11])
            if c in zu: t[1] = str(rig_von[zu[c]]); t[11] = str(zu[c])
            out.append(" ".join(t))
        return out
    def images(L):
        out = []; kopf = True
        for l in L:
            if l.startswith("#"): out.append(l); continue
            if kopf:
                if not l.strip(): out.append(l); continue
                t = l.split(); c = int(t[8])
                if c in zu: t[8] = str(zu[c])
                out.append(" ".join(t))
            else: out.append(l)
            kopf = not kopf
        return out
    for n, fn in (("cameras.txt", cams), ("rigs.txt", rigs), ("frames.txt", frames), ("images.txt", images)):
        q = os.path.join(arbeit, n); L = open(q).read().split("\n"); open(q, "w").write("\n".join(fn(L)))
    return pycolmap.Reconstruction(arbeit)


def ausgleich(rec, iterationen=1000):
    """Buendelausgleich aller Bilder: f + Zusatzparameter (k) frei, Hauptpunkt fest, CAUCHY (wie Versuch 02.12.)."""
    import pycolmap
    bo = pycolmap.BundleAdjustmentOptions(); bo.refine_focal_length = True; bo.refine_extra_params = True; bo.refine_principal_point = False
    bo.ceres.solver_options.max_num_iterations = int(iterationen)
    if hasattr(pycolmap, "LossFunctionType"): bo.ceres.loss_function_type = pycolmap.LossFunctionType.CAUCHY
    cfg = pycolmap.BundleAdjustmentConfig()
    for iid, im in rec.images.items():
        if im.has_pose: cfg.add_image(iid)
    if hasattr(cfg, "fix_gauge"): cfg.fix_gauge(pycolmap.BundleAdjustmentGauge.THREE_POINTS)
    pycolmap.create_default_bundle_adjuster(bo, cfg, rec).solve()


def tor_nicht_schlechter(vor, nach, namen):
    """-> (bestanden, dict). namen = zusammengelegte Bilder."""
    g = [n for n in namen if n in vor and n in nach]
    if not g: return False, dict(grund="keine zusammengelegten Bilder mit Rueckprojektion")
    mv = float(np.median([vor[n] for n in g])); mn = float(np.median([nach[n] for n in g])); d = np.array([nach[n] - vor[n] for n in g])
    n_s = int((d > TOR_SCHLECHTER_PX).sum()); ant = n_s / len(g)
    ok = mn <= mv + TOR_MEDIAN_PX and ant <= TOR_SCHLECHTER_ANTEIL
    return ok, dict(bilder=len(g), median_vor=round(mv, 4), median_nach=round(mn, 4), schlechter_als_0_5px=n_s, anteil_schlechter=round(ant, 4),
                    grenze=f"Median <= vorher + {TOR_MEDIAN_PX} px UND <= {TOR_SCHLECHTER_ANTEIL:.0%} der Bilder > {TOR_SCHLECHTER_PX} px schlechter")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("sparse"); ap.add_argument("--bilder", required=True, help="Fotoordner (Originaldateien mit EXIF)")
    ap.add_argument("--aus", help="NEUER Ausgabeordner (nie das Eingangsmodell)"); ap.add_argument("--trocken", action="store_true"); ap.add_argument("--kontrolle", action="store_true")
    ap.add_argument("--iter", type=int, default=1000); ap.add_argument("--pruefen", action="store_true", help="nur Tor 'Kameras je Geraet' (rc 3 = GELB)"); ap.add_argument("--json")
    a = ap.parse_args()
    import pycolmap
    rec = pycolmap.Reconstruction(a.sparse)
    if a.pruefen:
        pf = bild_pfade(a.bilder); L = []
        for im in rec.images.values():
            if not im.has_pose: continue
            p = pf.get(os.path.basename(im.name)); L.append((im.name, geraet_schluessel(im.name, p) if p else None, int(im.camera_id), float(rec.cameras[im.camera_id].params[0])))
        gelb, zeilen = tor_kameras_je_geraet(L)
        for z in zeilen:
            if z["bilder"] < 2 and not z["gelb"]: continue                 # Einzelfotos fremder Geraete: nichts zusammenzulegen
            print(("GELB " if z["gelb"] else "ok   ") + f"{z['geraet']} {z['format']}: {z['bilder']} Bilder, {z['kameras']} Kameras, {z['stufen']} Brennweitenstufen {z['stufen_f']}, erlaubt <= {z['erlaubt']}", flush=True)
        txt = ("GELB Kameras je Geraet: Einzelkameras statt gemeinsamer Kamera (" + "; ".join(f"{z['geraet']} {z['format']} {z['kameras']} Kameras / {z['stufen']} Stufen" for z in zeilen if z["gelb"])
               + ") -> tools/kameras_gemeinsam.py --aus <neu>") if gelb else f"ok Kameras je Geraet ({len(zeilen)} Geraet/Format-Gruppen)"
        print(txt, flush=True)
        if a.json: json.dump(dict(gelb=gelb, zeilen=zeilen, meldung=txt, sparse=os.path.abspath(a.sparse)), open(a.json, "w"), indent=1)
        return 3 if gelb else 0
    if not a.aus: raise SystemExit("--aus fehlt")
    aus = os.path.abspath(a.aus)
    if os.path.abspath(a.sparse) in (aus, os.path.dirname(aus)) or aus.startswith(os.path.abspath(a.sparse) + os.sep): raise SystemExit("--aus darf nicht im Eingangsmodell liegen")
    if os.path.exists(os.path.join(aus, "images.bin")): raise SystemExit(f"{aus} enthaelt schon ein Modell - neuen Ordner waehlen")
    os.makedirs(aus, exist_ok=True); hfj = os.path.join(aus, "zoom_hf.json")
    plan, hf = plan_erstellen(rec, a.bilder, json.load(open(hfj)) if os.path.isfile(hfj) else None); json.dump(hf, open(hfj, "w"), indent=0)
    n_vorher = len(rec.cameras); zus = [n for g in plan["gruppen"] for n in g["bilder"]]
    for g in plan["gruppen"]: print(f"  {geraet_text(g['geraet'])} {g['geraet'][-2]}x{g['geraet'][-1]} {g['stufe']}: {len(g['bilder'])} Bilder, {g['kameras_vorher']} Kameras, f {g['f_vorher'][0]:.0f}..{g['f_vorher'][1]:.0f} -> Start {g['start'][0]:.1f} (Luecke {g['luecke']})", flush=True)
    print(f"einzeln: {len(plan['einzeln'])}, ohne Geraet (kein EXIF/Fremdvideo): {plan['ohne_geraet']}", flush=True)
    for grund, n in collections.Counter(v.split(" f ")[0].split(",")[0] for v in plan["einzeln"].values()).most_common(): print(f"    {n} x {grund}", flush=True)
    json.dump(plan, open(os.path.join(aus, "plan.json"), "w"), indent=1)
    if a.trocken: print("TROCKEN: nur plan.json geschrieben"); return 0
    if not plan["gruppen"]: print("keine Gruppe mit >= 2 Bildern - nichts zusammenzulegen"); return 0
    vor = rueckprojektion_je_bild(rec); erg = dict(eingang=os.path.abspath(a.sparse), kameras_vorher=n_vorher, plan=os.path.join(aus, "plan.json"))
    if a.kontrolle:
        k = pycolmap.Reconstruction(a.sparse); ausgleich(k, a.iter); kk = rueckprojektion_je_bild(k)
        erg["kontrolle_ohne_zusammenlegen"] = dict(median_zusammengelegte=round(float(np.median([kk[n] for n in zus if n in kk])), 4), median_alle=round(float(np.median(list(kk.values()))), 4)); del k
        print("Kontrolle (Ausgleich ohne Zusammenlegen):", erg["kontrolle_ohne_zusammenlegen"], flush=True)
    arbeit = os.path.join(aus, "_txt"); r2 = zusammenlegen(rec, plan, arbeit); del rec
    erg["kameras_nachher"] = len(r2.cameras); print(f"Kameras {n_vorher} -> {len(r2.cameras)}; Ausgleich ({a.iter} Iterationen) ...", flush=True)
    ausgleich(r2, a.iter); nach = rueckprojektion_je_bild(r2)
    for g in plan["gruppen"]:
        g["nachher"] = [float(x) for x in r2.cameras[g["ziel_kamera"]].params]; ok_g, g["tor_gruppe"] = tor_nicht_schlechter(vor, nach, g["bilder"]); g["tor_gruppe"]["bestanden"] = ok_g
        if not ok_g: print(f"HINWEIS Gruppe {geraet_text(g['geraet'])} {g['stufe']} fuer sich nicht 'nicht schlechter': {g['tor_gruppe']}", flush=True)
    ok, tor = tor_nicht_schlechter(vor, nach, zus); alle = sorted(set(vor) & set(nach))
    erg.update(tor=dict(tor, bestanden=ok), median_alle_vor=round(float(np.median([vor[n] for n in alle])), 4), median_alle_nach=round(float(np.median([nach[n] for n in alle])), 4),
               gruppen=[{k_: v for k_, v in g.items() if k_ not in ("bilder", "camera_ids")} | dict(bilder=len(g["bilder"])) for g in plan["gruppen"]], einzeln=len(plan["einzeln"]))
    ziel = aus if ok else os.path.join(aus, "verworfen"); os.makedirs(ziel, exist_ok=True); r2.write(ziel); shutil.rmtree(arbeit, ignore_errors=True)
    json.dump(dict(erg, je_bild={n: [round(vor[n], 3), round(nach[n], 3)] for n in alle}), open(os.path.join(aus, "vergleich.json"), "w"), indent=1)
    print(json.dumps({k_: v for k_, v in erg.items() if k_ != "gruppen"}, indent=1), flush=True)
    for g in erg["gruppen"]: print(f"  {g['stufe']} {g['geraet'][-2]}x{g['geraet'][-1]}: {g['bilder']} Bilder, f nachher {g['nachher'][0]:.1f}, k {g['nachher'][3:] if len(g['nachher']) > 3 else '-'}", flush=True)
    print(("TOR BESTANDEN (nicht schlechter): Modell in " if ok else "TOR NICHT BESTANDEN - alte Kameras behalten, verworfenes Modell in ") + ziel, flush=True)
    return 0 if ok else 3


if __name__ == "__main__": sys.exit(main())
