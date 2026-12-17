#!/usr/bin/env python3
"""kamera_sfm_guete.py - Kamera-Guete JE FOTO aus einer COLMAP-SfM (sparse/0): Reprojektionsfehler und Zahl der Beobachtungen.

Anlass (teile_sichtpruefung Runde 2, 2026-11-09): Nahfotos mit Kamerafehler lassen Bauteile ROT erscheinen, obwohl das Bauteil passt. Wer die Pose nicht belegen kann, darf nicht urteilen.
Je Foto (Name wie in images.bin): n_beob (2D-Punkte mit 3D-Punkt), rms_px (Reprojektion der Punkte mit der gespeicherten Pose/Intrinsik, in Pixeln der Originalaufloesung), rms_proz (% der langen Bildseite),
n_inlier (Punkte mit Fehler < 4 px), spur_med (mediane Spurlaenge der gesehenen Punkte). Klassen: gut | grob | schlecht (Schwellen = Argumente).
GRENZE (Memo 7.11.): Reprojektionsfehler ist BLIND fuer einen gemeinsamen Lagefehler des ganzen SfM-Netzes; er sagt nur, ob die Pose zu ihren eigenen Merkmalen passt.
WINKELKLASSE (17.12.2026, Fund kleinfehler auswahl2/kamera2): die Pixelgrenze rms_gut 1,0 px bestraft hochaufgeloeste Fotos (Bildseite >= 2000 px nur 35 % 'gut',
  1000-2000 px 72 %), obwohl ihr Winkelfehler rms/f kleiner ist. Zusatzfelder winkel_mrad, klasse_px (= alte Klasse), klasse_winkel (gut <= WINKEL_GUT_MRAD,
  'schlecht' unveraendert nach n_beob/rms_schlecht). 'klasse' bleibt die Pixelklasse (rueckwaertskompatibel). Leser nehmen klasse(kamera): Schalter
  RCPARK_KAMERA_KLASSE_WINKEL=1 -> Winkelklasse, Standard AUS bis zur gepaarten Messung (MESSGERAETE-WECHSEL, Sammelzweig messgeraete-sammel-1217).
UNGEPRUEFT (17.12.2026): Kameras aus kamera_verfeinern.py (PnP auf Wandpunkten, die aus dem MODELL gehoben sind) stehen nicht im Buendel und hatten kein sfm_guete
  (86 von 1351 schwabentor-1122 'ohne Klasse', stiller Eingabeverlust). Sie bekommen eintrag_wandpunkte(): rms_px/n_beob/winkel_mrad der Wandpunkt-Reprojektion,
  aber Klasse 'ungeprueft' - der Fehler misst Passung an das Modell (Eigenbezug, Lehre L-KG1), keine modellfreie Posenguete. Bestand ohne Eintrag liest klasse()
  aus rest_px_median/inlier_je_wand genauso. Test: tools/test_kamera_klasse_winkel.py.
  /media/oem/scan/venv-seg/bin/python -I tools/kamera_sfm_guete.py SPARSE_DIR AUS.json [--min-beob 150] [--rms-schlecht-px 2.0]"""
import sys, os, re, json, struct, argparse, numpy as np
WINKEL_GUT_MRAD = 0.58          # Register tools/schwellen_register.json: P90 des Winkelfehlers der Pixel-'gut' (452 Buendelkameras schwabentor-1122, 17.12.2026)
SCHALTER_WINKEL = "RCPARK_KAMERA_KLASSE_WINKEL"
_NP = {0: 3, 1: 4, 2: 4, 3: 5, 4: 8, 5: 8, 6: 12, 7: 5, 8: 4, 9: 5, 10: 12}      # COLMAP Kamera-Modell -> Zahl Parameter

def lesen(sp):
    cams = {}; b = open(os.path.join(sp, "cameras.bin"), "rb").read(); o = 8
    for _ in range(struct.unpack_from("<Q", b, 0)[0]):
        cid, mod, w, h = struct.unpack_from("<iiQQ", b, o); o += 24; n = _NP[mod]; p = struct.unpack_from("<" + "d" * n, b, o); o += 8 * n; cams[cid] = (mod, w, h, p)
    pts = {}; b = open(os.path.join(sp, "points3D.bin"), "rb").read(); o = 8; n = struct.unpack_from("<Q", b, 0)[0]; sp_len = {}
    for _ in range(n):
        pid, x, y, z = struct.unpack_from("<Qddd", b, o); o += 32 + 3; err, tl = struct.unpack_from("<dQ", b, o); o += 16 + 8 * tl; pts[pid] = (x, y, z); sp_len[pid] = tl
    im = {}; b = open(os.path.join(sp, "images.bin"), "rb").read(); o = 8
    for _ in range(struct.unpack_from("<Q", b, 0)[0]):
        iid = struct.unpack_from("<i", b, o)[0]; q = struct.unpack_from("<4d", b, o + 4); t = struct.unpack_from("<3d", b, o + 36); cid = struct.unpack_from("<i", b, o + 60)[0]; o += 64
        e = b.index(b"\0", o); name = b[o:e].decode(); o = e + 1; npt = struct.unpack_from("<Q", b, o)[0]; o += 8
        a = np.frombuffer(b, dtype=np.dtype([("x", "<f8"), ("y", "<f8"), ("p", "<i8")]), count=npt, offset=o); o += 24 * npt; im[name] = (q, t, cid, a)
    return cams, pts, sp_len, im

def quat_R(q):
    w, x, y, z = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])

def guete(sp, min_beob=150, rms_schlecht=2.0, rms_gut=1.0):
    cams, pts, spur, im = lesen(sp); out = {}
    for name, (q, t, cid, a) in im.items():
        mod, w, h, p = cams[cid]; g = a["p"] >= 0; ids = a["p"][g]; xy = np.stack([a["x"][g], a["y"][g]], 1); ok = np.array([i in pts for i in ids], bool) if len(ids) else np.zeros(0, bool)
        if ok.sum() < 5: out[name] = dict(n_beob=int(ok.sum()), klasse="schlecht", grund="zu wenige Beobachtungen"); continue
        X = np.array([pts[i] for i in ids[ok]]); Xc = X @ quat_R(q).T + np.array(t); u = Xc[:, :2] / Xc[:, 2:3]
        f = p[0]; cx, cy = (p[1], p[2]) if mod in (0, 2, 3, 4) else (p[2], p[3]); k1 = p[3] if mod == 2 else 0.0
        if mod == 1: fx, fy = p[0], p[1]
        else: fx = fy = f
        r2 = (u ** 2).sum(1); d = u * (1 + k1 * r2)[:, None]; pr = np.stack([fx * d[:, 0] + cx, fy * d[:, 1] + cy], 1); e = np.linalg.norm(pr - xy[ok], axis=1); e = e[Xc[:, 2] > 0]
        rms = float(np.sqrt(np.median(e ** 2))) if len(e) else None; L = float(max(w, h))
        kl = klassen(len(e), rms, fx, min_beob, rms_schlecht, rms_gut)
        out[name] = dict(n_beob=int(len(e)), rms_px=round(rms, 3) if rms is not None else None, rms_proz=round(100 * rms / L, 4) if rms is not None else None, n_inlier=int((e < 4).sum()),
                         spur_med=float(np.median([spur[i] for i in ids[ok]])), klasse=kl["klasse_px"], **kl)
    return out


def klassen(n_beob, rms, f_px, min_beob=150, rms_schlecht=2.0, rms_gut=1.0, winkel_gut=None):
    """-> dict(winkel_mrad, klasse_px, klasse_winkel). 'schlecht' fuer beide gleich (n_beob < min_beob, kein rms, rms > rms_schlecht px); sonst Pixel: gut <= rms_gut px,
    Winkel: gut <= winkel_gut mrad (Standard WINKEL_GUT_MRAD). Ohne Brennweite keine Winkelklasse (None)."""
    wg = WINKEL_GUT_MRAD if winkel_gut is None else winkel_gut
    schlecht = n_beob < min_beob or rms is None or rms > rms_schlecht
    w = round(1000.0 * rms / f_px, 4) if (rms is not None and f_px) else None
    return dict(winkel_mrad=w, klasse_px="schlecht" if schlecht else ("gut" if rms <= rms_gut else "grob"),
                klasse_winkel="schlecht" if schlecht else (None if w is None else ("gut" if w <= wg else "grob")))


def eintrag_wandpunkte(rest_px, n_inlier, f_px):
    """sfm_guete-Eintrag fuer eine Kamera aus kamera_verfeinern.py (keine SfM-Beobachtungen): Zahlen der Wandpunkt-Reprojektion, Klasse 'ungeprueft'."""
    return dict(klasse="ungeprueft", n_beob=int(n_inlier), rms_px=round(float(rest_px), 3), winkel_mrad=round(1000.0 * float(rest_px) / float(f_px), 4) if f_px else None,
                quelle="wandpunkte_kamera_verfeinern (Median-Rest der PnP-Inlier, Pixel des Originalbilds)",
                grund="Wandpunkte aus dem Modell gehoben: Fehler misst Passung ans Modell (Eigenbezug, Lehre L-KG1), keine modellfreie Posenguete -> weder gut noch grob")


def winkel_an():
    return os.environ.get(SCHALTER_WINKEL, "0") not in ("", "0")


def _bildfaktor(kamera):
    m = re.search(r"(?:Bildpixel|SfM-Pixel) x ([0-9.]+)", str(kamera.get("quelle", "")))
    return float(m.group(1)) if m else 1.0


def winkel_mrad(kamera):
    """Winkelfehler rms/f (mrad) einer K-Datei-Kamera: sfm_guete.winkel_mrad, sonst kamera.rms_px (Originalpixel, kameras_aus_buendel) bzw. sfm_guete.rms_px
    (Netzpixel, kameras_zusatz) x Bildfaktor aus 'quelle' (... x s) / f_px. None ohne rms oder f_px."""
    g = kamera.get("sfm_guete") if isinstance(kamera.get("sfm_guete"), dict) else {}
    if g.get("winkel_mrad") is not None: return float(g["winkel_mrad"])
    f = kamera.get("f_px")
    if not f: return None
    if kamera.get("rms_px") is not None: return 1000.0 * float(kamera["rms_px"]) / float(f)
    if g.get("rms_px") is not None: return 1000.0 * float(g["rms_px"]) * _bildfaktor(kamera) / float(f)
    return None


def klasse(kamera):
    """WIRKSAME Kameraklasse fuer alle Leser von K-Dateien (statt (k.get('sfm_guete') or {}).get('klasse')).
    Schalter AUS: gespeicherte Klasse (bitgleich alt); Kamera aus kamera_verfeinern ohne Eintrag -> 'ungeprueft'. Schalter AN: gut/grob nach Winkelfehler
    (schlecht/ungeprueft bleiben). None nur, wenn nichts bewertet ist."""
    if not isinstance(kamera, dict): return None
    g = kamera.get("sfm_guete") if isinstance(kamera.get("sfm_guete"), dict) else {}
    kl = g.get("klasse")
    if not kl:
        return "ungeprueft" if kamera.get("rest_px_median") is not None and kamera.get("inlier_je_wand") else None
    if kl not in ("gut", "grob") or not winkel_an(): return kl
    if g.get("klasse_winkel"): return g["klasse_winkel"]
    w = winkel_mrad(kamera)
    return kl if w is None else ("gut" if w <= WINKEL_GUT_MRAD else "grob")


def winkel_grenze_aus_daten(kameras, q=0.9, n_min=20):
    """HERLEITUNG von WINKEL_GUT_MRAD: Quantil q (P90) des Winkelfehlers der Kameras mit gespeicherter Pixelklasse 'gut' (Bezug = was bisher als gut galt).
    -> mrad oder None (< n_min Werte). Echte Daten 17.12.2026 schwabentor-1122: 452 Kameras -> 0,582."""
    v = [winkel_mrad(k) for k in kameras if isinstance(k, dict) and ((k.get("sfm_guete") or {}).get("klasse_px") or (k.get("sfm_guete") or {}).get("klasse")) == "gut"]
    v = [x for x in v if x is not None]
    return round(float(np.quantile(v, q)), 3) if len(v) >= n_min else None

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("sparse"); ap.add_argument("aus"); ap.add_argument("--min-beob", type=int, default=150); ap.add_argument("--rms-schlecht-px", type=float, default=2.0); ap.add_argument("--rms-gut-px", type=float, default=1.0)
    a = ap.parse_args(); g = guete(a.sparse, a.min_beob, a.rms_schlecht_px, a.rms_gut_px); json.dump(g, open(a.aus, "w"), indent=0)
    import collections; print(len(g), "Fotos", dict(collections.Counter(v["klasse"] for v in g.values())))
