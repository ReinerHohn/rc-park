#!/usr/bin/env python3
"""wolke_tiefen_freiraum.py - Phantomflaechen der dichten Wolke ueber die TIEFENKARTEN finden: Punkte, durch die die Fotos hindurchsehen.

Anlass 28.11.2026 (Nutzer, Handyscreenshots schwabentor_3d_v2, Nordseite): "altes Fake-Wolkenhaus-Dach" - eine schraege Flaeche ~3,5 x 5 m
1,5-5 m vor dem Bildfeld mit Vordach (u 4,8-9, v 13,5-21,5, z 12,5-19,5; Modellrahmen +u = Nord, +v = West), in wolken_vereint 47 000 Punkte
(Stichprobe je 15.), zu 90 % aus der Kachelfusion (kf_ergebnis fused_kachel.ply), zu 75 % von 24 Frames EINES YouTube-Videos (LMS3Va6psfY, 2018,
eingeblendeter Text) getragen. Die vorhandenen Filter sahen sie nicht: wolke_draehte.py (Fahnen <= 1,5 m breit; Freiraum nur ueber SfM-Sparse-Strahlen),
Grundriss-Tor (nur Wandband z 1,5-9 m ausserhalb LoD2), Vereinigen (Blocktor nahm den Block 'eigene Schicht', Verschiebung 0,84 m).

PRINZIP (Sichtbarkeitskonsistenz, kein Modell, keine Handmaske): jede PatchMatch-Tiefenkarte sagt je Pixel, wie weit die erste Flaeche entfernt ist.
Fuer jeden Wolken-Voxel (Kante --voxel) und jede Tiefenkarte, in die er faellt:
   TRAEGT      |d_karte - d_punkt| <= --tol * d_punkt                 (das Bild sieht dort genau diese Flaeche)
   SIEHT DURCH d_karte > (1 + --durch) * d_punkt                       (das Bild sieht WEITER - dort ist freier Raum, der Punkt schwebt)
   (verdeckt  d_karte < (1 - --durch) * d_punkt zaehlt nicht: Verdeckung ist normal)
Zaehlung im Umkreis (Nachbarvoxel bis --nachbar m, Summe) -> stabil gegen einzelne Fehltiefen. Ein Voxel faellt, wenn
   DURCH >= max(--min_durch, --faktor * TRAEGT)  und  TRAEGT + DURCH >= --min_sicht,
danach nur zusammenhaengende Gebiete >= --min_flaeche m2 (Voxelzahl * voxel^2) - einzelne Ausreisser bleiben (die sind Sache von Rauschfiltern).
GEMESSEN 28.11. (Schwabentor, Stichprobe 3000 Fake- / 3000 Nordwand-Punkte, 645 Tiefenkarten pipe/dicht): Fake traegt Median 29, sieht durch 54;
echte Nordwand (<= 0,1 m am STL) traegt 132, sieht durch 13; Anteil DURCH > TRAEGT: Fake 70,7 %, Wand 0,1 %.
GUARD: faellt mehr als --max_anteil der Punkte, wird NICHTS geschrieben (rc 3) - dann stimmen Rahmen/Tiefenkarten nicht (falsche Ausrichtung = alles 'schwebt').
Rahmenprobe: Anteil Voxel mit TRAEGT > 0 muss >= 5 % sein, sonst passt --ausrichtung nicht zu --dicht (rc 4, nichts geschrieben).
GRENZEN: Punkte ohne Tiefenkarten-Sicht (andere Netze, z. B. Handy-Teilnetz) werden nie entfernt (Evidenz fehlt). Fenster/Glas koennen als
'durchsehbar' gelten (Spiegelung/Innenraum). Duenne Echtteile (Draht, Stange) traegt kaum eine Tiefenkarte - min_flaeche schuetzt Linien nur bedingt.
ORIGINAL BLEIBT: geschrieben wird eine gefilterte KOPIE (gleiche Dateinamen in --aus, Farben mit), Maske (behalten.npy), Bericht-JSON.
07.12.2026 (Wolken-Tor): IN DER KETTE fuer die Anzeige-/Veto-Kopie (tools/gesamtkette.py vor 'draehte', Original bleibt, aus mit RCPARK_WOLKE_FREIRAUM=0),
  als Messgroesse 'schwebend' im Wolken-Tor (tools/wolke_streu_tor.py) und als Sichtpruefung je Quelle beim Vereinen (tools/wolke_vereinigen.sicht_pruefen, Kern pruefen()/
  sicht_weg()). GPU (torch, venv-seg): Projektion elementweise, CPU und GPU bitgleich (Test); 645 Tiefenkarten / 1,4 Mio Voxel ~25 s statt CPU-Minuten.
  Ohne pycolmap liest bilder_laden den COLMAP-Ordner selbst (freiraum_tor.colmap_kameras). --gruppen_mehrheit: je unabhaengiger Bildquelle EINE Stimme (pruefen()).
Verwandt: tools/wolke_freiraum_pruefen.py (misst Stoerpunkte gegen das STL, entfernt nichts), tools/wolke_draehte.py (Fahnen, Freiraum ueber SfM-Sparse-Strahlen),
  tools/quellfilter.py, tools/freiraum_pruefen.py (Modell gegen gesehenen Freiraum). Hier: Freiraum je Wolkenpunkt aus den PatchMatch-TIEFENKARTEN.

  /media/oem/scan/venv-seg/bin/python -I tools/wolke_tiefen_freiraum.py WOLKE.npy --dicht <pipe/dicht> --ausrichtung SFM-AUSRICHTUNG.json \
      --aus ORDNER [--farben F.npy] [--voxel 0.1] [--bericht B.json] [--nur_messen] [--gruppen_mehrheit] [--quellen Q.npy --pruefen 0,1]
Rueckgabe: 0 ok, 3 Guard (zu viel), 4 Rahmenprobe rot.  Test: tools/test_wolke_tiefen_freiraum.py (synthetisch, rot ohne Durchsicht-Zaehlung).
"""
import argparse, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

VOXEL = 0.10; TOL = 0.02; DURCH = 0.10; NACHBAR = 0.25; MIN_DURCH = 5; FAKTOR = 1.0; MIN_SICHT = 8; MIN_FLAECHE = 0.5; KOMP_FAKTOR = 1.5; MAX_ANTEIL = 0.03; FENSTER = 5
MIN_GRUPPEN_DURCH = 2   # A: Mehrheitsregel braucht mindestens 2 hindurchsehende Bildquellen (eine allein ist nie Mehrheit gegen eine andere)


def tiefenkarte(p):
    """COLMAP .bin (w&h&c&float32 spaltenweise) -> (h, w) erste Ebene."""
    with open(p, "rb") as f:
        kopf = b""
        while kopf.count(b"&") < 3: kopf += f.read(1)
        w, h, c = (int(x) for x in kopf.split(b"&")[:3]); d = np.fromfile(f, np.float32)
    return d.reshape((w, h, c), order="F").transpose(1, 0, 2)[:, :, 0]


def voxelisieren(P, voxel, block=3_000_000):
    """P (N,3) (auch memmap) -> Schluessel je Punkt (int64), eindeutige Schluessel, inverse, Voxelmitten (Mittel der Punkte)."""
    N = P.shape[0]; k = np.empty(N, np.int64); lo = None
    for a in range(0, N, block):
        x = np.asarray(P[a:a + block], np.float64); m = np.floor(x.min(0) / voxel).astype(np.int64)
        lo = m if lo is None else np.minimum(lo, m)
    hi = None
    for a in range(0, N, block):
        x = np.asarray(P[a:a + block], np.float64); m = np.floor(x.max(0) / voxel).astype(np.int64)
        hi = m if hi is None else np.maximum(hi, m)
    dim = hi - lo + 1
    for a in range(0, N, block):
        g = np.floor(np.asarray(P[a:a + block], np.float64) / voxel).astype(np.int64) - lo
        k[a:a + block] = (g[:, 0] * dim[1] + g[:, 1]) * dim[2] + g[:, 2]
    u, inv = np.unique(k, return_inverse=True); del k
    n = np.bincount(inv, minlength=len(u)).astype(np.float64); V = np.zeros((len(u), 3))
    for a in range(0, N, block):
        x = np.asarray(P[a:a + block], np.float64); i = inv[a:a + block]
        for j in range(3): V[:, j] += np.bincount(i, weights=x[:, j], minlength=len(u))
    return V / n[:, None], inv, u, lo, dim


def _gpu():
    """torch-CUDA-Geraet oder None (RCPARK_FREIRAUM_GPU=0 schaltet ab; ohne torch/CUDA -> CPU)."""
    if os.environ.get("RCPARK_FREIRAUM_GPU", "1") == "0": return None
    try:
        import torch
        return torch.device("cuda") if torch.cuda.is_available() else None
    except Exception:
        return None


def gruppe(name):
    """Unabhaengige Bildquelle eines Tiefenkartennamens: Videoframes/Netzordner 'quelle__...' -> 'quelle', eigene Fotos -> 'eigen'."""
    return name.split("__vf_")[0] if "__vf_" in name else (name.split("__")[0] if "__" in name else "eigen")


def _min_fenster_np(d, fenster):
    from scipy.ndimage import minimum_filter
    return minimum_filter(np.where(d > 0, d, np.inf), fenster)


def _min_fenster_gpu(d, fenster, dev):
    """Gleich scipy minimum_filter(mode='reflect') - Rand wie scipy gespiegelt (np.pad 'symmetric'), Minimum exakt -> bitgleich."""
    import torch
    r = fenster // 2; h, w = d.shape
    p = torch.from_numpy(np.pad(np.where(d > 0, d, np.inf).astype(np.float32), r, mode="symmetric")).to(dev); m = p[r:r + h, r:r + w].clone()
    for dy in range(-r, fenster - r):
        for dx in range(-r, fenster - r): torch.minimum(m, p[r + dy:r + dy + h, r + dx:r + dx + w], out=m)
    return m


def _projektion(V, R, t, K):
    """Elementweise mit Python-Floats (keine BLAS-Summenreihenfolge) -> numpy (CPU) und torch (GPU) bitgleich; V (m,3) float64."""
    R = np.asarray(R, np.float64).tolist(); t = np.asarray(t, np.float64).tolist(); K = np.asarray(K, np.float64).tolist()
    x = V[:, 0] * R[0][0] + V[:, 1] * R[0][1] + V[:, 2] * R[0][2] + t[0]
    y = V[:, 0] * R[1][0] + V[:, 1] * R[1][1] + V[:, 2] * R[1][2] + t[1]
    z = V[:, 0] * R[2][0] + V[:, 1] * R[2][1] + V[:, 2] * R[2][2] + t[2]
    w_ = K[2][0] * x + K[2][1] * y + K[2][2] * z
    u = (K[0][0] * x + K[0][1] * y + K[0][2] * z) / w_; v = (K[1][0] * x + K[1][1] * y + K[1][2] * z) / w_
    return u, v, z


def stimmen_voll(V, bilder, tol=TOL, durch=DURCH, je_bild=False, fenster=1, gruppen=False, geraet="auto", log=None):
    """V (m,3) im SfM-Rahmen; bilder = Liste (name, R(3x3), t(3), K(3x3), w, h, karte_pfad).
    -> dict(tr, du: int32 je Voxel TRAEGT / SIEHT DURCH; hits: je Bild Indizes der tragenden Voxel (je_bild); ngr: Zahl UNABHAENGIGER Bildquellen (gruppe()),
    von denen mindestens ein Bild den Voxel traegt (gruppen=True); gtr/gdu: Zahl der Bildquellen, deren Bilder MEHRHEITLICH tragen / hindurchsehen
    (eine Quelle = eine Stimme, 24 Frames eines Videos zaehlen wie ein Foto), geraet: 'cpu'|'cuda'). GPU (torch) und CPU rechnen bitgleich (Test test_wolke_tiefen_freiraum)."""
    from concurrent.futures import ThreadPoolExecutor
    dev = _gpu() if geraet == "auto" else (None if geraet in (None, "cpu") else geraet)
    m = len(V); bilder = sorted(bilder, key=lambda b: (gruppe(b[0]), b[0])) if gruppen else list(bilder)
    hits = {}
    if dev is not None:
        import torch
        Vg = torch.from_numpy(np.ascontiguousarray(V, np.float64)).to(dev); tr = torch.zeros(m, dtype=torch.int32, device=dev); du = torch.zeros_like(tr)
    else:
        Vg = np.asarray(V, np.float64); tr = np.zeros(m, np.int32); du = np.zeros(m, np.int32)
    z0 = (lambda: tr.clone()) if dev is not None else (lambda: tr.copy())
    ngr = z0() * 0 if gruppen else None; gtr = z0() * 0 if gruppen else None; gdu = z0() * 0 if gruppen else None; tr0 = du0 = None
    i32 = (lambda b: b.to(torch.int32)) if dev is not None else (lambda b: b.astype(np.int32))

    def gruppe_zu():                                                             # Stimmen EINER Bildquelle: traegt sie (ngr), Mehrheit traegt (gtr) / sieht durch (gdu)
        gt = tr - tr0; gd = du - du0; ngr.add_(i32(gt > 0)) if dev is not None else np.add(ngr, i32(gt > 0), out=ngr)
        if dev is not None: gtr.add_(i32(gt > gd)); gdu.add_(i32(gd > gt))
        else: np.add(gtr, i32(gt > gd), out=gtr); np.add(gdu, i32(gd > gt), out=gdu)
    g_alt = None
    with ThreadPoolExecutor(2) as ex:                                            # Tiefenkarte des naechsten Bilds lesen, waehrend das aktuelle rechnet
        fut = [ex.submit(tiefenkarte, b[6]) for b in bilder[:2]]
        for k, (name, R, t, K, w, h, pfad) in enumerate(bilder):
            d = fut[k].result(); fut[k] = None
            if k + 2 < len(bilder): fut.append(ex.submit(tiefenkarte, bilder[k + 2][6]))
            if gruppen and gruppe(name) != g_alt:
                if g_alt is not None: gruppe_zu()
                g_alt = gruppe(name); tr0 = z0(); du0 = (du.clone() if dev is not None else du.copy())
            sx = d.shape[1] / w; sy = d.shape[0] / h
            if dev is not None:
                u, v, z = _projektion(Vg, R, t, K)
                ok = (z > 0.05) & (u >= 0) & (v >= 0) & (u < w) & (v < h); i = torch.nonzero(ok).squeeze(1)
                if len(i) == 0: continue
                u = u[i]; v = v[i]; zp = z[i]; dt = torch.from_numpy(d).to(dev)
                r_ = torch.clamp((v * sy).to(torch.int64), 0, d.shape[0] - 1); c_ = torch.clamp((u * sx).to(torch.int64), 0, d.shape[1] - 1)
                dk = dt[r_, c_]; g = dk > 0; t_ = g & (torch.abs(dk - zp) <= tol * zp)
                if fenster > 1: dk = _min_fenster_gpu(d, fenster, dev)[r_, c_]
                d_ = g & (dk > (1 + durch) * zp)
                tr[i[t_]] += 1; du[i[d_]] += 1
                if je_bild: hits[name] = i[t_].cpu().numpy()
            else:
                u, v, z = _projektion(Vg, R, t, K)
                ok = (z > 0.05) & (u >= 0) & (v >= 0) & (u < w) & (v < h); i = np.nonzero(ok)[0]
                if len(i) == 0: continue
                u = u[i]; v = v[i]; zp = z[i]
                r_ = np.clip((v * sy).astype(np.int64), 0, d.shape[0] - 1); c_ = np.clip((u * sx).astype(np.int64), 0, d.shape[1] - 1)
                dk = d[r_, c_]; g = dk > 0; t_ = g & (np.abs(dk - zp) <= tol * zp)
                if fenster > 1: dk = _min_fenster_np(d, fenster)[r_, c_]       # Streifschuss/Kante (28.11.: Strassenboden in der Durchfahrt fiel): Durchsicht nur, wenn JEDE gueltige Tiefe im Fenster weiter weg ist
                d_ = g & (dk > (1 + durch) * zp)
                tr[i[t_]] += 1; du[i[d_]] += 1
                if je_bild: hits[name] = i[t_]
            if log and k % 100 == 99: log(f"  Tiefenkarten {k + 1}/{len(bilder)}")
    if gruppen and g_alt is not None: gruppe_zu()
    out = lambda a: (a.cpu().numpy() if dev is not None else a) if a is not None else None
    return dict(tr=out(tr), du=out(du), hits=hits, ngr=out(ngr), gtr=out(gtr), gdu=out(gdu), geraet=("cuda" if dev is not None else "cpu"))


def stimmen(V, bilder, tol=TOL, durch=DURCH, je_bild=False, fenster=1, geraet="auto"):
    """Rueckgabe traegt, sieht_durch (int32 je Voxel) und optional je Bild die Indizes der tragenden Voxel (wie bis 07.12.; Kern: stimmen_voll)."""
    r = stimmen_voll(V, bilder, tol, durch, je_bild, fenster, geraet=geraet); return r["tr"], r["du"], r["hits"]


def nachbar_summe(V, werte, r, nur, workers=4, maxima=()):
    """Summe je Wert ueber alle Voxel im Umkreis r - nur fuer die Voxel 'nur' (Maske; uebrige 0): wer selbst nie durchsehen wurde, faellt nie.
    maxima: weitere Werte, von denen das MAXIMUM im Umkreis kommt (z. B. Zahl unabhaengiger Traegerquellen)."""
    from scipy.spatial import cKDTree
    T = cKDTree(V); out = [np.zeros(len(V), np.int64) for _ in list(werte) + list(maxima)]; idx = np.nonzero(nur)[0]; nw = len(werte)
    for a in range(0, len(idx), 200000):
        j0 = idx[a:a + 200000]; nb = T.query_ball_point(V[j0], r, workers=workers)
        for j, w in enumerate(werte): out[j][j0] = [w[n].sum() for n in nb]
        for j, w in enumerate(maxima): out[nw + j][j0] = [w[n].max() for n in nb]
    return out


def komponenten(V, maske, voxel, min_flaeche, tr=None, du=None, komp_faktor=0.0):
    """Zusammenhang der markierten Voxel (Abstand <= 1,8 voxel); behalten nur Gebiete >= min_flaeche m2 und (mit tr/du) Gebiets-Summe
    DURCH >= komp_faktor * TRAEGT (ein Wandstueck mit verstreuten Fehlstimmen faellt nicht, eine schwebende Flaeche als Ganzes schon)."""
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    i = np.nonzero(maske)[0]
    if len(i) == 0: return maske.copy(), []
    T = cKDTree(V[i]); pr = T.query_pairs(1.8 * voxel, output_type="ndarray")
    G = coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(len(i), len(i)))
    nk, lab = connected_components(G, directed=False); groesse = np.bincount(lab, minlength=nk)
    gut = groesse * voxel ** 2 >= min_flaeche
    if tr is not None and komp_faktor > 0:
        st = np.bincount(lab, weights=tr[i], minlength=nk); sd = np.bincount(lab, weights=du[i], minlength=nk); gut &= sd >= komp_faktor * st
    neu = np.zeros_like(maske); neu[i[gut[lab]]] = True
    liste = []
    for k in np.argsort(-np.where(gut, groesse, 0))[:20]:
        if not gut[k]: break
        q = V[i[lab == k]]; e = dict(voxel=int(groesse[k]), flaeche_m2=round(float(groesse[k] * voxel ** 2), 2),
                                     mitte=q.mean(0).round(2).tolist(), min=q.min(0).round(2).tolist(), max=q.max(0).round(2).tolist())
        if tr is not None: e.update(traegt=int(tr[i[lab == k]].sum()), durch=int(du[i[lab == k]].sum()))
        liste.append(e)
    return neu, liste


def bilder_laden(dicht, ausrichtung):
    """-> (bilder, s, R0, t0). pycolmap, sonst eigener COLMAP-Leser (tools/freiraum_tor.colmap_kameras) - damit laeuft das Werkzeug auch in venv-seg (torch/GPU)."""
    T = json.load(open(ausrichtung))["transformation"]; s = float(T["s"]); t0 = np.array(T["t"], float); out = []
    try:
        import pycolmap
    except ImportError:
        pycolmap = None
    if pycolmap is not None:
        import cv2
        R0 = cv2.Rodrigues(np.array(T["rvec"], float))[0]; rec = pycolmap.Reconstruction(os.path.join(dicht, "sparse"))
        for im in rec.images.values():
            p = os.path.join(dicht, "stereo", "depth_maps", im.name + ".photometric.bin")
            if not os.path.exists(p): continue
            cam = rec.cameras[im.camera_id]
            if cam.model.name not in ("PINHOLE", "SIMPLE_PINHOLE"): sys.exit(f"Kamera {cam.model.name} - erwartet unverzerrt (dicht/sparse)")
            M = im.cam_from_world().matrix(); out.append((im.name, M[:, :3], M[:, 3], cam.calibration_matrix(), cam.width, cam.height, p))
        return out, s, R0, t0
    import freiraum_tor as FT
    R0 = FT.rodrigues(T["rvec"])
    for nm, c in sorted(FT.colmap_kameras(os.path.join(dicht, "sparse")).items()):
        p = os.path.join(dicht, "stereo", "depth_maps", nm + ".photometric.bin")
        if not os.path.exists(p): continue
        fx, fy, cx, cy = c["K"]; out.append((nm, c["R"], c["t"], np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]]), c["W"], c["H"], p))
    return out, s, R0, t0


class Transformiert:
    """Blockweise Sicht auf eine Punktwolke (memmap) mit X' = X @ A.T + b - fuer voxelisieren() ohne Kopie im RAM (wolke_vereinigen: Quellen in ihrem Rahmen)."""
    def __init__(self, X, A=None, b=None): self.X = X; self.A = A; self.b = b; self.shape = (len(X), 3)
    def __len__(self): return self.shape[0]
    def __getitem__(self, sl):
        Y = np.asarray(self.X[sl], np.float64)
        return Y if self.A is None else Y @ np.asarray(self.A).T + np.asarray(self.b)


def pruefen(P, bilder, s, R0, t0, voxel=VOXEL, tol=TOL, durch=DURCH, nachbar=NACHBAR, min_durch=MIN_DURCH, faktor=FAKTOR, min_sicht=MIN_SICHT,
            min_flaeche=MIN_FLAECHE, komp_faktor=KOMP_FAKTOR, fenster=FENSTER, mehrheit=False, log=lambda t: print(t, flush=True)):
    """Kern: P (N,3) Modellrahmen (auch memmap/Transformiert) -> dict(V, inv, frei (je Voxel), tr, du, T, D, gtr, gdu, gebiete, rahmen_ok, geraet, ...).
    mehrheit (Vereinen 'Quellen nur nach Pruefung', 07.12.): zusaetzlich zaehlt jede UNABHAENGIGE Bildquelle (gruppe(): eigene Fotos / je Video / je Netzordner)
    nur EINE Stimme - traegt sie mehrheitlich (gtr) oder sieht sie mehrheitlich hindurch (gdu). Ein Voxel faellt auch, wenn im Umkreis nachbar
    GD >= max(MIN_GRUPPEN_DURCH, GT) und das zusammenhaengende Gebiet (>= min_flaeche) Summe gdu >= komp_faktor * Summe gtr hat (gleiche Regeln wie die
    Bildzaehlung, nur je Quelle). Grund: 24-90 Frames EINES Videos ueberstimmten die Fotos (Phantomdach Nord, 07.12. gemessen: Fake-Punkte > 0,3 m vom STL 40 % -> 61 % weg,
    Wand (<= 0,1 m am STL) 0 -> 0,09 % der Stichprobe weg - darum nur beim Vereinen, nicht fuer die Anzeige-Kopie der Kette)."""
    t_ = time.time(); V, inv, _, _, _ = voxelisieren(P, voxel); log(f"{len(P)} Punkte -> {len(V)} Voxel ({voxel} m), {time.time() - t_:.0f} s")
    Vs = s * V @ R0.T + t0                                                       # Modell -> SfM-Rahmen der Tiefenkarten
    st = stimmen_voll(Vs, bilder, tol, durch, fenster=fenster, gruppen=mehrheit, log=log); tr, du = st["tr"], st["du"]
    log(f"Stimmen {len(bilder)} Tiefenkarten auf {st['geraet']}: {time.time() - t_:.0f} s")
    rahmen_ok = float((tr > 0).mean()) if len(tr) else 0.0
    T_, D_ = nachbar_summe(V, [tr, du], nachbar, du > 0)
    roh = (D_ >= np.maximum(min_durch, faktor * T_)) & (T_ + D_ >= min_sicht)
    frei, gebiete = komponenten(V, roh, voxel, min_flaeche, tr, du, komp_faktor)
    mehr = np.zeros(len(V), bool)
    if mehrheit:
        GT, GD = nachbar_summe(V, [st["gtr"], st["gdu"]], nachbar, st["gdu"] > 0)
        roh2 = (GD >= np.maximum(MIN_GRUPPEN_DURCH, GT)) & ~frei
        mehr, g2 = komponenten(V, roh2, voxel, min_flaeche, st["gtr"], st["gdu"], komp_faktor); frei = frei | mehr
        for g in g2: g["art"] = "Mehrheit der Bildquellen sieht durch"
        gebiete = gebiete + g2[:10]
    log(f"Nachbarn/Gebiete: {time.time() - t_:.0f} s")
    return dict(V=V, inv=inv, Vs=Vs, frei=frei, mehrheit=mehr, tr=tr, du=du, T=T_, D=D_, ngr=st["ngr"], gtr=st["gtr"], gdu=st["gdu"], roh=roh, gebiete=gebiete,
                rahmen_ok=rahmen_ok, geraet=st["geraet"], sekunden=round(time.time() - t_))


def sicht_weg(P, dicht, ausrichtung, max_anteil=MAX_ANTEIL, log=lambda t: print(t, flush=True), **kw):
    """Fuer tools/wolke_vereinigen.py: -> (weg bool je Punkt | None, bericht). None = nicht anwendbar (Rahmenprobe rot oder Guard: mehr als max_anteil
    wuerde fallen - dann stimmen Rahmen/Tiefenkarten nicht zur Quelle; der Grund steht im Bericht)."""
    bilder, s, R0, t0 = bilder_laden(dicht, ausrichtung)
    r = pruefen(P, bilder, s, R0, t0, log=log, **kw); w = np.bincount(r["inv"], minlength=len(r["V"]))
    n = len(r["inv"]); n_weg = int(w[r["frei"]].sum()); anteil = n_weg / max(1, n)
    B = dict(tiefenkarten=len(bilder), punkte=int(n), voxel_n=int(len(r["V"])), rahmen_getragen_anteil=round(r["rahmen_ok"], 4), punkte_weg=n_weg,
             anteil_weg=round(anteil, 5), punkte_weg_mehrheit=int(w[r["mehrheit"]].sum()), gebiete=r["gebiete"][:10], geraet=r["geraet"], sekunden=r["sekunden"])
    if r["rahmen_ok"] < 0.05: B.update(rc=4, grund=f"Rahmenprobe rot: nur {r['rahmen_ok']:.1%} getragen"); return None, B
    if anteil > max_anteil: B.update(rc=3, grund=f"Guard: {anteil:.2%} wuerden fallen (> {max_anteil:.0%})"); return None, B
    B.update(rc=0, grund="ok"); return r["frei"][r["inv"]], B


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("wolke"); ap.add_argument("--dicht", required=True); ap.add_argument("--ausrichtung", required=True)
    ap.add_argument("--aus", default=""); ap.add_argument("--farben", default=""); ap.add_argument("--bericht", default="")
    ap.add_argument("--voxel", type=float, default=VOXEL); ap.add_argument("--tol", type=float, default=TOL); ap.add_argument("--durch", type=float, default=DURCH)
    ap.add_argument("--nachbar", type=float, default=NACHBAR); ap.add_argument("--min_durch", type=int, default=MIN_DURCH); ap.add_argument("--faktor", type=float, default=FAKTOR)
    ap.add_argument("--min_sicht", type=int, default=MIN_SICHT); ap.add_argument("--min_flaeche", type=float, default=MIN_FLAECHE)
    ap.add_argument("--max_anteil", type=float, default=MAX_ANTEIL); ap.add_argument("--nur_messen", action="store_true", help="nur Bericht + Maske, keine Kopie")
    ap.add_argument("--maske_aus", default="", help="Maske je Voxel/Punkt zusaetzlich hier ablegen (npz: V, traegt, durch, frei, inv, ngr)")
    ap.add_argument("--komp_faktor", type=float, default=KOMP_FAKTOR); ap.add_argument("--fenster", type=int, default=FENSTER, help="Pixelfenster der Tiefenkarte fuer DURCH (Streifschuss-Schutz)")
    ap.add_argument("--gruppen_mehrheit", action="store_true", help="zusaetzlich: je unabhaengiger Bildquelle eine Stimme (Video mit vielen Frames = 1 Stimme), Mehrheit sieht durch -> faellt")
    ap.add_argument("--quellen", default="", help="uint8 je Punkt (z. B. vereint_modell.ply.quellen.npy) - mit --pruefen nur diese Quellen beurteilen")
    ap.add_argument("--pruefen", default="", help="Quellindizes, die aus DEN Tiefenkarten von --dicht stammen (z. B. 0,1). Fremde Netze (Handy-Teilnetz, 0,3-1 m "
                    "nicht starr daneben) werden NICHT beurteilt: dort hiesse 'Durchsicht' nur Lageversatz (28.11.: 94 %% der Fehlmarken = handy_teil)")
    a = ap.parse_args(argv); t_start = time.time()
    P_alle = np.load(a.wolke, mmap_mode="r"); N_alle = P_alle.shape[0]
    if a.quellen and a.pruefen:
        Qn = np.load(a.quellen, mmap_mode="r")
        if len(Qn) != N_alle: sys.exit(f"--quellen hat {len(Qn)} Eintraege, Wolke {N_alle}")
        sel = np.isin(np.asarray(Qn), [int(x) for x in a.pruefen.split(",")]); P = np.asarray(P_alle)[sel]
    else:
        sel = None; P = P_alle
    bilder, s, R0, t0 = bilder_laden(a.dicht, a.ausrichtung); print(f"{P.shape[0]} von {N_alle} Punkten beurteilt, {len(bilder)} Tiefenkarten", flush=True)
    r = pruefen(P, bilder, s, R0, t0, a.voxel, a.tol, a.durch, a.nachbar, a.min_durch, a.faktor, a.min_sicht, a.min_flaeche, a.komp_faktor, a.fenster, a.gruppen_mehrheit)
    V, inv, Vs, frei, tr, du, gebiete, rahmen_ok = r["V"], r["inv"], r["Vs"], r["frei"], r["tr"], r["du"], r["gebiete"], r["rahmen_ok"]
    w = np.bincount(inv, minlength=len(V)); n_weg = int(w[frei].sum()); anteil = n_weg / N_alle
    # Herkunft: welche Bilder tragen die gefundenen Gebiete (2. Durchgang nur ueber die markierten Voxel)
    idx = np.nonzero(frei)[0]; herkunft = {}
    if len(idx):
        _, _, hits = stimmen(Vs[idx], bilder, a.tol, a.durch, je_bild=True, fenster=a.fenster)
        for n, h in hits.items(): herkunft[gruppe(n)] = herkunft.get(gruppe(n), 0) + int(len(h))
        ges = max(1, sum(herkunft.values())); herkunft = {k: round(v / ges, 3) for k, v in sorted(herkunft.items(), key=lambda kv: -kv[1])[:10]}
    rc = 0; grund = "ok"
    if rahmen_ok < 0.05: rc, grund = 4, f"Rahmenprobe rot: nur {rahmen_ok:.1%} der Voxel von einer Tiefenkarte getragen - --ausrichtung passt nicht zu --dicht"
    elif anteil > a.max_anteil: rc, grund = 3, f"Guard: {anteil:.2%} der Punkte wuerden fallen (> {a.max_anteil:.0%}) - nichts geschrieben"
    B = dict(werkzeug="wolke_tiefen_freiraum.py", wolke=os.path.abspath(a.wolke), dicht=a.dicht, ausrichtung=a.ausrichtung, tiefenkarten=len(bilder),
             parameter=dict(voxel=a.voxel, tol=a.tol, durch=a.durch, nachbar=a.nachbar, min_durch=a.min_durch, faktor=a.faktor, min_sicht=a.min_sicht,
                            min_flaeche=a.min_flaeche, komp_faktor=a.komp_faktor, fenster=a.fenster, max_anteil=a.max_anteil, pruefen=a.pruefen, gruppen_mehrheit=a.gruppen_mehrheit),
             punkte=int(N_alle), punkte_beurteilt=int(P.shape[0]), voxel_n=int(len(V)), voxel_mit_sicht=int(((tr + du) > 0).sum()), rahmen_getragen_anteil=round(rahmen_ok, 4),
             voxel_roh=int(r["roh"].sum()), voxel_frei=int(frei.sum()), punkte_weg=n_weg, anteil_weg=round(anteil, 5), punkte_weg_mehrheit=int(w[r["mehrheit"]].sum()),
             gebiete=gebiete, herkunft_traeger=herkunft, rc=rc, grund=grund, geraet=r["geraet"], sekunden=round(time.time() - t_start))
    if a.maske_aus: np.savez_compressed(a.maske_aus, V=V.astype(np.float32), traegt=tr, durch=du, T=r["T"], D=r["D"], frei=frei, mehrheit=r["mehrheit"], inv=inv.astype(np.int32),
                                       ngr=(r["ngr"] if r["ngr"] is not None else np.zeros(0, np.int32)), gtr=(r["gtr"] if r["gtr"] is not None else np.zeros(0, np.int32)), gdu=(r["gdu"] if r["gdu"] is not None else np.zeros(0, np.int32)),
                                       sel=(np.nonzero(sel)[0].astype(np.int32) if sel is not None else np.zeros(0, np.int32)))
    if rc == 0 and a.aus and not a.nur_messen:
        if os.path.abspath(os.path.join(a.aus, os.path.basename(a.wolke))) == os.path.abspath(a.wolke): sys.exit("--aus darf nicht der Ordner der Eingabe sein (Original bleibt)")
        os.makedirs(a.aus, exist_ok=True)
        if sel is None: halt = ~frei[inv]
        else: halt = np.ones(N_alle, bool); halt[np.nonzero(sel)[0][frei[inv]]] = False
        np.save(os.path.join(a.aus, os.path.basename(a.wolke)), np.asarray(P_alle)[halt])
        if a.farben: F = np.load(a.farben, mmap_mode="r"); np.save(os.path.join(a.aus, os.path.basename(a.farben)), np.asarray(F)[halt])
        np.save(os.path.join(a.aus, "behalten.npy"), halt); B["aus"] = a.aus
    if a.bericht:
        os.makedirs(os.path.dirname(os.path.abspath(a.bericht)), exist_ok=True); json.dump(B, open(a.bericht, "w"), indent=1)
    print(json.dumps({k: B[k] for k in ("voxel_n", "voxel_mit_sicht", "rahmen_getragen_anteil", "voxel_roh", "voxel_frei", "punkte_weg", "anteil_weg",
                                        "punkte_weg_mehrheit", "herkunft_traeger", "rc", "grund", "geraet", "sekunden")}, ensure_ascii=False))
    for g in gebiete[:10]: print("  Gebiet", g)
    return rc


if __name__ == "__main__":
    sys.exit(main())
