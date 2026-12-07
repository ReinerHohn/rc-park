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
In der Kette NICHT standardmaessig (Schalter: erst nach Nutzerabnahme einbinden).
Verwandt: tools/wolke_freiraum_pruefen.py (misst Stoerpunkte gegen das STL, entfernt nichts), tools/wolke_draehte.py (Fahnen, Freiraum ueber SfM-Sparse-Strahlen),
  tools/quellfilter.py, tools/freiraum_pruefen.py (Modell gegen gesehenen Freiraum). Hier: Freiraum je Wolkenpunkt aus den PatchMatch-TIEFENKARTEN.

  /media/oem/scan/venv-colmap/bin/python -I tools/wolke_tiefen_freiraum.py WOLKE.npy --dicht <pipe/dicht> --ausrichtung SFM-AUSRICHTUNG.json \
      --aus ORDNER [--farben F.npy] [--voxel 0.1] [--bericht B.json] [--nur_messen]
Rueckgabe: 0 ok, 3 Guard (zu viel), 4 Rahmenprobe rot.  Test: tools/test_wolke_tiefen_freiraum.py (synthetisch, rot ohne Durchsicht-Zaehlung).
"""
import argparse, json, os, sys, time
import numpy as np

VOXEL = 0.10; TOL = 0.02; DURCH = 0.10; NACHBAR = 0.25; MIN_DURCH = 5; FAKTOR = 1.0; MIN_SICHT = 8; MIN_FLAECHE = 0.5; KOMP_FAKTOR = 1.5; MAX_ANTEIL = 0.03; FENSTER = 5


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


def stimmen(V, bilder, tol=TOL, durch=DURCH, je_bild=False, fenster=1):
    """V (m,3) im SfM-Rahmen; bilder = Liste (name, R(3x3), t(3), K(3x3), w, h, karte_pfad).
    Rueckgabe traegt, sieht_durch (int32 je Voxel) und optional je Bild die Indizes der tragenden Voxel."""
    m = len(V); tr = np.zeros(m, np.int32); du = np.zeros(m, np.int32); hits = {}
    for name, R, t, K, w, h, pfad in bilder:
        Pc = V @ R.T + t; z = Pc[:, 2]; ok = z > 0.05
        if not ok.any(): continue
        i = np.nonzero(ok)[0]; uvw = Pc[i] @ K.T; u = uvw[:, 0] / uvw[:, 2]; v = uvw[:, 1] / uvw[:, 2]
        im = (u >= 0) & (v >= 0) & (u < w) & (v < h)
        if im.sum() == 0: continue
        i = i[im]; u = u[im]; v = v[im]
        d = tiefenkarte(pfad); sx = d.shape[1] / w; sy = d.shape[0] / h
        r_ = np.clip((v * sy).astype(np.int64), 0, d.shape[0] - 1); c_ = np.clip((u * sx).astype(np.int64), 0, d.shape[1] - 1)
        zp = z[i]; dk = d[r_, c_]; g = dk > 0
        t_ = g & (np.abs(dk - zp) <= tol * zp)
        if fenster > 1:      # Streifschuss/Kante (28.11.: Strassenboden in der Durchfahrt fiel): Durchsicht nur, wenn JEDE gueltige Tiefe im Fenster weiter weg ist
            from scipy.ndimage import minimum_filter
            dk = minimum_filter(np.where(d > 0, d, np.inf), fenster)[r_, c_]
        d_ = g & (dk > (1 + durch) * zp)
        tr[i[t_]] += 1; du[i[d_]] += 1
        if je_bild: hits[name] = i[t_]
    return tr, du, hits


def nachbar_summe(V, werte, r, nur, workers=4):
    """Summe je Wert ueber alle Voxel im Umkreis r - nur fuer die Voxel 'nur' (Maske; uebrige 0): wer selbst nie durchsehen wurde, faellt nie."""
    from scipy.spatial import cKDTree
    T = cKDTree(V); out = [np.zeros(len(V), np.int64) for _ in werte]; idx = np.nonzero(nur)[0]
    for a in range(0, len(idx), 200000):
        j0 = idx[a:a + 200000]; nb = T.query_ball_point(V[j0], r, workers=workers)
        for j, w in enumerate(werte): out[j][j0] = [w[n].sum() for n in nb]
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
    import cv2, pycolmap
    T = json.load(open(ausrichtung))["transformation"]; s = float(T["s"]); R0 = cv2.Rodrigues(np.array(T["rvec"], float))[0]; t0 = np.array(T["t"], float)
    rec = pycolmap.Reconstruction(os.path.join(dicht, "sparse")); out = []
    for im in rec.images.values():
        p = os.path.join(dicht, "stereo", "depth_maps", im.name + ".photometric.bin")
        if not os.path.exists(p): continue
        cam = rec.cameras[im.camera_id]
        if cam.model.name not in ("PINHOLE", "SIMPLE_PINHOLE"): sys.exit(f"Kamera {cam.model.name} - erwartet unverzerrt (dicht/sparse)")
        M = im.cam_from_world().matrix(); out.append((im.name, M[:, :3], M[:, 3], cam.calibration_matrix(), cam.width, cam.height, p))
    return out, s, R0, t0


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("wolke"); ap.add_argument("--dicht", required=True); ap.add_argument("--ausrichtung", required=True)
    ap.add_argument("--aus", default=""); ap.add_argument("--farben", default=""); ap.add_argument("--bericht", default="")
    ap.add_argument("--voxel", type=float, default=VOXEL); ap.add_argument("--tol", type=float, default=TOL); ap.add_argument("--durch", type=float, default=DURCH)
    ap.add_argument("--nachbar", type=float, default=NACHBAR); ap.add_argument("--min_durch", type=int, default=MIN_DURCH); ap.add_argument("--faktor", type=float, default=FAKTOR)
    ap.add_argument("--min_sicht", type=int, default=MIN_SICHT); ap.add_argument("--min_flaeche", type=float, default=MIN_FLAECHE)
    ap.add_argument("--max_anteil", type=float, default=MAX_ANTEIL); ap.add_argument("--nur_messen", action="store_true", help="nur Bericht + Maske, keine Kopie")
    ap.add_argument("--maske_aus", default="", help="Maske je Voxel/Punkt zusaetzlich hier ablegen (npz: V, traegt, durch, frei, inv)")
    ap.add_argument("--komp_faktor", type=float, default=KOMP_FAKTOR); ap.add_argument("--fenster", type=int, default=FENSTER, help="Pixelfenster der Tiefenkarte fuer DURCH (Streifschuss-Schutz)")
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
    V, inv, _, _, _ = voxelisieren(P, a.voxel); print(f"{P.shape[0]} von {N_alle} Punkten beurteilt -> {len(V)} Voxel ({a.voxel} m), {time.time() - t_start:.0f} s", flush=True)
    bilder, s, R0, t0 = bilder_laden(a.dicht, a.ausrichtung); print(f"{len(bilder)} Tiefenkarten", flush=True)
    Vs = s * V @ R0.T + t0                                                       # Modell -> SfM-Rahmen der Tiefenkarten
    tr, du, _ = stimmen(Vs, bilder, a.tol, a.durch, fenster=a.fenster); print(f"Stimmen {time.time() - t_start:.0f} s", flush=True)
    rahmen_ok = float((tr > 0).mean())
    T_, D_ = nachbar_summe(V, [tr, du], a.nachbar, du > 0)
    roh = (D_ >= np.maximum(a.min_durch, a.faktor * T_)) & (T_ + D_ >= a.min_sicht)
    frei, gebiete = komponenten(V, roh, a.voxel, a.min_flaeche, tr, du, a.komp_faktor)
    w = np.bincount(inv, minlength=len(V)); n_weg = int(w[frei].sum()); anteil = n_weg / N_alle
    # Herkunft: welche Bilder tragen die gefundenen Gebiete (2. Durchgang nur ueber die markierten Voxel)
    idx = np.nonzero(frei)[0]; herkunft = {}
    if len(idx):
        _, _, hits = stimmen(Vs[idx], bilder, a.tol, a.durch, je_bild=True, fenster=a.fenster)
        quelle = lambda n: n.split("__vf_")[0] if "__vf_" in n else (n.split("__")[0] if "__" in n else "eigen")
        for n, h in hits.items(): herkunft[quelle(n)] = herkunft.get(quelle(n), 0) + int(len(h))
        ges = max(1, sum(herkunft.values())); herkunft = {k: round(v / ges, 3) for k, v in sorted(herkunft.items(), key=lambda kv: -kv[1])[:10]}
    rc = 0; grund = "ok"
    if rahmen_ok < 0.05: rc, grund = 4, f"Rahmenprobe rot: nur {rahmen_ok:.1%} der Voxel von einer Tiefenkarte getragen - --ausrichtung passt nicht zu --dicht"
    elif anteil > a.max_anteil: rc, grund = 3, f"Guard: {anteil:.2%} der Punkte wuerden fallen (> {a.max_anteil:.0%}) - nichts geschrieben"
    B = dict(werkzeug="wolke_tiefen_freiraum.py", wolke=os.path.abspath(a.wolke), dicht=a.dicht, ausrichtung=a.ausrichtung, tiefenkarten=len(bilder),
             parameter=dict(voxel=a.voxel, tol=a.tol, durch=a.durch, nachbar=a.nachbar, min_durch=a.min_durch, faktor=a.faktor, min_sicht=a.min_sicht,
                            min_flaeche=a.min_flaeche, komp_faktor=a.komp_faktor, fenster=a.fenster, max_anteil=a.max_anteil, pruefen=a.pruefen),
             punkte=int(N_alle), punkte_beurteilt=int(P.shape[0]), voxel_n=int(len(V)), voxel_mit_sicht=int(((tr + du) > 0).sum()), rahmen_getragen_anteil=round(rahmen_ok, 4),
             voxel_roh=int(roh.sum()), voxel_frei=int(frei.sum()), punkte_weg=n_weg, anteil_weg=round(anteil, 5), gebiete=gebiete,
             herkunft_traeger=herkunft, rc=rc, grund=grund, sekunden=round(time.time() - t_start))
    if a.maske_aus: np.savez_compressed(a.maske_aus, V=V.astype(np.float32), traegt=tr, durch=du, T=T_, D=D_, frei=frei, inv=inv.astype(np.int32),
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
    print(json.dumps({k: B[k] for k in ("voxel_n", "voxel_mit_sicht", "rahmen_getragen_anteil", "voxel_roh", "voxel_frei", "punkte_weg", "anteil_weg", "herkunft_traeger", "rc", "grund")}, ensure_ascii=False))
    for g in gebiete[:10]: print("  Gebiet", g)
    return rc


if __name__ == "__main__":
    sys.exit(main())
