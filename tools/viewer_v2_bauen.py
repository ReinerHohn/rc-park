"""viewer_v2_bauen.py - 3D-Seite 'Version 2' (three.js) je Objekt, Nachfolger von tools/modell_3d_html.py (28.11.2026, Schwabentor inkl. Bruecke).
Alle Ebenen im Rahmen von objekt.json (u, v, z ueber rahmen.gelaende = Modellsystem der Pruefwerkzeuge); nichts von Hand ausgerichtet.
Verwandt: tools/viewer_staende.py (nur Modellstaende mit fester Standliste, ruft dieses Werkzeug), tools/viewer_stl_wolke.py, tools/kh_dicht_viewer.py.
Vorlaeufer: tools/modell_3d_html.py.

Ebenen (jede schaltbar): Modell (STL 1:87 -> m, fuer die Anzeige per Quadrik-Vereinfachung ausgeduennt), dichte Wolke mit Fotofarben (Voxel-Ausduennung,
optional nur Punkte der gefilterten Anzeige-Wolke), Handykameras als Pyramiden (COLMAP-Modell + SFM-AUSRICHTUNG -> Modellrahmen; Steg-Kameras farbig),
Hauptnetz-Kameras, LIMAP-3D-Linien (lot/waagrecht/schraeg), Brueckenstreifen aus BRUECKE-LAGE.json (Quader, 'Lage, nicht gebaut'), DOM1-Laser, LoD2-Waende.
Dazu Kompass, Sichten Nord/Ost/Sued/West/Draufsicht, Messen (zwei Punkte -> m), Hell/Dunkel, Rahmenprobe und Herkunft (gemessen/ANNAHME) im Seitenteil.

Aufruf (venv-seg: trimesh + fast_simplification; pycolmap NICHT noetig, eigener COLMAP-Binaerleser):
  /media/oem/scan/venv-seg/bin/python -I tools/viewer_v2_bauen.py modelle/schwabentor-1122/objekt.json <aus.html> \
     --wolke <punkte_modell.npy> --farben <punkte_farben.npy> [--wolke_filter <anzeige.npy>] --sparse <sparse/0> --registrierung <registrierung.json> \
     --ausrichtung <SFM-AUSRICHTUNG.json> --linien <k2_linien.json> --bruecke <BRUECKE-LAGE.json> [--max_mb 14] [--dreiecke 150000] [--bilder <ordner>]
Modellstaende (28.11., Nutzer wusste nicht, welcher STL gezeigt wird): --stand "NAME|STL|HERKUNFT" mehrfach -> je Stand eine schaltbare Ebene (Umschalter
'Modellstand', Standard nur --stand_start sichtbar, 'Vergleich' legt mehrere uebereinander), Name im Bild, Herkunft + eigene Rahmenprobe (Linien, Wolke, Rahmen-Versatz) im Seitenteil.
Speicher: je Stand Probe + Vereinfachung in einem Kindprozess (sonst 2,7 GB Rest), Binaer-STL direkt gelesen; Bau mit zwei 3,5-Mio-Staenden < 2,6 GB.
Rahmenprobe (immer): Kamerahoehe ueber DGM1 (Median), Abstand der LIMAP-Linienpunkte (Zone turm/treppenturm) zur Modelloberflaeche (exakt, volles STL),
Abstand Wolke -> Modell (Stichprobe in der Modellbox). --bilder: Kontrollbilder (matplotlib, orthografisch) Nord + Draufsicht aus denselben Daten.
Exit 0 = geschrieben und Seite <= max_mb; 3 = groesser (Warnung).
"""
import sys, os, json, base64, argparse, struct, time
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
TPL = os.path.join(T, "viewer_v2.tpl.html")
KAM_TIEFE_M = 0.8          # Anzeige: Pyramidentiefe der Kameras (m), keine Messgroesse
STEG_RAND_M = 1.0          # ANNAHME: Kamera 'auf dem Steg' = im Streifen +1 m und hoeher als Laufebene - 1,5 m; 'Blick auf Steg' = optische Achse trifft Streifen +1 m bis 60 m
BLICK_MAX_M = 60.0


def ram(was):
    """RAM-Protokoll (28.11.: Bau unter 3-GB-Grenze): anonymer Speicher des Prozesses in MB."""
    try: print(f"  RAM {was}: {int(open('/proc/self/status').read().split('RssAnon:')[1].split()[0]) // 1024} MB", flush=True)
    except Exception: pass


def vereinfachen(V, F, n):
    """29.11.2026 (Nutzer 16:25, Viewer 1129b: Laterne schwebt, Dach gekappt): Quadrik-Vereinfachung auf <= n Dreiecke OHNE neues Schweben. fast_simplification
    loescht duenne Traeger (Laternenpfosten 0,18 m) und kappt Spitzen -> Aufsatz schwebt nur in der Anzeige. Guard: schweben_pruefen.vergleichen(voll, vereinfacht);
    neues Schweben -> Dreieckszahl verdoppeln bis zum vollen Netz. Liefert (V, F, info)."""
    import fast_simplification, schweben_pruefen as SP_
    V = np.asarray(V, np.float32); F = np.asarray(F, np.int32); nf = int(n); info = ""
    while nf < len(F):
        Vs, Fs = fast_simplification.simplify(V, F, target_reduction=max(0.0, 1 - nf / len(F)))
        benutzt = np.unique(Fs); neu = np.full(len(Vs), -1, np.int64); neu[benutzt] = np.arange(len(benutzt)); Vs, Fs = Vs[benutzt], neu[Fs].astype(np.int32)
        sw = SP_.vergleichen(V, F, Vs, Fs)
        if not sw: return Vs, Fs, info + f"vereinfacht auf {len(Fs)} Dreiecke, kein neues Schweben"
        if os.environ.get("RCPARK_VIEWER_SCHWEBEN") == "warnen":   # 29.11. 20:50 Nutzer wartet 2 h auf Seite: Guard-Verdopplung + Groessen-Schrumpfung liefen im Kreis
            print(f"  WARNUNG Schweben nur in der Anzeige ({nf} Dreiecke): {sw[:2]}", flush=True)
            return Vs, Fs, info + f"vereinfacht auf {len(Fs)} Dreiecke, WARNUNG {len(sw)} Teil(e) schweben nur in der Anzeige"
        info += f"{nf} Dreiecke: {len(sw)} Teil(e) schweben (z {sw[0]['z0']}..{sw[0]['z1']}) -> mehr Dreiecke; "
        print(f"  SCHWEBEN in der Vereinfachung ({nf} Dreiecke): {sw[:2]} -> {2 * nf}", flush=True); nf *= 2
    return V, F, info + f"volles Netz {len(F)} Dreiecke (jede Vereinfachung liess Teile schweben)"


def b64(a): return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
def cm16(X): return b64(np.round(np.asarray(X, float) * 100).clip(-32767, 32767).astype(np.int16))


def netz_z(V, F):
    """Anzeige-Netz gepackt (29.11., Nutzer am Handy: 'keine Konturen' - 165k Dreiecke reichten nicht fuer Fenster/Gesimse): Ecken in Reihenfolge des ersten
    Auftretens, cm-int16 als Differenz zur Vorgaenger-Ecke, Dreiecksindizes als int32-Differenz, beides zlib -> base64. ~2,8x kleiner als mv/mf
    (1129a voll: 17,9 -> 6,2 MB) - bei gleicher Seitengroesse also ~2,5x mehr Dreiecke. Entpacken in der Vorlage per pako (cdnjs) + laufende Summe;
    int16-Ueberlauf der Differenz ist gewollt (Rueckweg rechnet ebenfalls modulo 2^16)."""
    import zlib
    fl = np.asarray(F, np.int64).ravel(); _, erst = np.unique(fl, return_index=True); folge = fl[np.sort(erst)]
    neu = np.full(len(V), -1, np.int64); neu[folge] = np.arange(len(folge))
    q = np.round(np.asarray(V, float)[folge] * 100).clip(-32767, 32767).astype(np.int32)
    dq = np.diff(q, axis=0, prepend=np.zeros((1, 3), np.int32)).astype(np.int16)                   # bewusst modulo 2^16
    df = np.diff(neu[fl], prepend=0).astype(np.int32)
    z = lambda a: base64.b64encode(zlib.compress(np.ascontiguousarray(a).tobytes(), 9)).decode()
    return z(dq), z(df), len(folge)


# ------------------------------------------------------------------ COLMAP binaer (cameras.bin / images.bin), ohne pycolmap
CAM_NPAR = {0: 3, 1: 4, 2: 4, 3: 5, 4: 8, 5: 8, 6: 12, 7: 5, 8: 4, 9: 5, 10: 12}


from viewer_staende import abnahme_klasse      # 29.11.: eine Stelle (viewer_staende laeuft mit nacktem python3)


def colmap_kameras(sp):
    K = {}
    with open(os.path.join(sp, "cameras.bin"), "rb") as f:
        for _ in range(struct.unpack("<Q", f.read(8))[0]):
            cid, mod = struct.unpack("<ii", f.read(8)); w, h = struct.unpack("<QQ", f.read(16)); p = struct.unpack(f"<{CAM_NPAR[mod]}d", f.read(8 * CAM_NPAR[mod]))
            fx = p[0]; fy = p[1] if mod in (1, 4, 5, 6, 10) else p[0]; K[cid] = (w, h, fx, fy)
    return K


def colmap_bilder(sp):
    """-> Liste (name, R_cw 3x3, t_cw, camera_id); Bildpunkte werden uebersprungen (seek)."""
    out = []
    with open(os.path.join(sp, "images.bin"), "rb") as f:
        for _ in range(struct.unpack("<Q", f.read(8))[0]):
            iid = struct.unpack("<i", f.read(4))[0]; q = np.array(struct.unpack("<4d", f.read(32))); t = np.array(struct.unpack("<3d", f.read(24))); cid = struct.unpack("<i", f.read(4))[0]
            nm = b""
            while (c := f.read(1)) != b"\x00": nm += c
            n2 = struct.unpack("<Q", f.read(8))[0]; f.seek(24 * n2, 1)
            w, x, y, z = q / np.linalg.norm(q)
            R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                          [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
            out.append((nm.decode(), R, t, cid))
    return out


def ausrichtung(pfad):
    """SFM-AUSRICHTUNG: X_sfm = s R X_modell + t -> (Punkte sfm->modell, Richtungen sfm->modell)."""
    from scipy.spatial.transform import Rotation as Ro
    A = json.load(open(pfad))["transformation"]; s = float(A["s"]); R = Ro.from_rotvec(A["rvec"]).as_matrix(); t = np.asarray(A["t"], float)
    return (lambda X: ((np.asarray(X, float) - t) @ R) / s), (lambda D: np.asarray(D, float) @ R)


def pyramiden(bilder, K, P2M, D2M):
    """je Kamera 5 Punkte im Modellrahmen: Zentrum + 4 Bildecken in KAM_TIEFE_M; dazu Zentren und optische Achsen."""
    Z, A, out = [], [], []
    for nm, R, t, cid in bilder:
        w, h, fx, fy = K[cid]; C = P2M(-R.T @ t); ax = D2M(R); xa, ya, za = ax[0], ax[1], ax[2]       # Zeilen von R_cw = Kameraachsen in Weltkoordinaten (28.11.: R.T war falsch, Test)
        ec = [C + KAM_TIEFE_M * (za + sx * w / (2 * fx) * xa + sy * h / (2 * fy) * ya) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        out.append(np.vstack([C] + ec)); Z.append(C); A.append(za)
    return np.array(out).reshape(-1, 3), np.array(Z), np.array(A)


def steg_geometrie(B):
    s = B["steg"]; m = np.array(s["mitte_modell_xy"], float); a = np.array(s["achse_modell_xy"], float); a /= np.linalg.norm(a); q = np.array([-a[1], a[0]])
    L, W = float(s["laenge_dach_m"]), float(s["breite_dach_m"]); z0, z1 = float(s["deck_unterkante_z_m"]), float(s["dach_first_z_m"]); zl = float(s["laufebene_z_m"])
    ecken2 = [m + sa * L / 2 * a + sq * W / 2 * q for sa, sq in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    ecken = [np.r_[e, z0] for e in ecken2] + [np.r_[e, z1] for e in ecken2]
    return dict(m=m, a=a, q=q, L=L, W=W, z0=z0, z1=z1, zl=zl, ecken=np.array(ecken), lauf=np.array([np.r_[e, zl] for e in ecken2]))


def steg_klassen(Z, A, g):
    """0 = Handykamera, 1 = steht auf dem Steg, 2 = blickt auf den Steg (optische Achse durch den Streifen)."""
    rel = Z[:, :2] - g["m"]; la, lq = rel @ g["a"], rel @ g["q"]; L2, W2 = g["L"] / 2 + STEG_RAND_M, g["W"] / 2 + STEG_RAND_M
    auf = (np.abs(la) <= L2) & (np.abs(lq) <= W2) & (Z[:, 2] > g["zl"] - 1.5)
    lo = np.array([-L2, -W2, g["z0"] - STEG_RAND_M]); hi = np.array([L2, W2, g["z1"] + STEG_RAND_M])
    O = np.c_[la, lq, Z[:, 2]]; Dd = np.c_[A[:, :2] @ g["a"], A[:, :2] @ g["q"], A[:, 2]]
    with np.errstate(divide="ignore", invalid="ignore"):
        t1, t2 = (lo - O) / Dd, (hi - O) / Dd
    tn = np.nanmax(np.minimum(t1, t2), 1); tf = np.nanmin(np.maximum(t1, t2), 1); blick = (tf >= np.maximum(tn, 0)) & (tn <= BLICK_MAX_M) & (tf > 0)
    return np.where(auf, 1, np.where(blick, 2, 0)).astype(np.uint8)


def seiten(r):
    nm = lambda v: ["Nord", "Ost", "Sued", "West"][int(((np.degrees(np.arctan2(v[0], v[1])) + 45) % 360) // 90)]       # wie dach_bauen.seiten_aus_rahmen
    xh, yh = np.array(r["xhat_utm"], float), np.array(r["yhat_utm"], float); return {"+x": nm(xh), "-x": nm(-xh), "+y": nm(yh), "-y": nm(-yh)}


def wolke_waehlen(X, ok, voxel, n, rng):
    """Voxel-Ausduennung (ein Punkt je voxel), dann gleichmaessig zufaellig auf n."""
    i = np.flatnonzero(ok); key = np.empty(len(i), np.int64)
    for k in range(0, len(i), 2000000):                                          # 28.11.: in Bloecken (27 Mio Punkte als float64 + Schluessel sprengten 3 GB)
        q = np.floor(np.asarray(X[i[k:k + 2000000]], float) / voxel).astype(np.int64); key[k:k + len(q)] = (q[:, 0] + 20000) * 40000 * 40000 + (q[:, 1] + 20000) * 40000 + (q[:, 2] + 20000)
    _, erst = np.unique(key, return_index=True); i = i[erst]
    if len(i) > n: i = np.sort(rng.choice(i, n, replace=False))
    return i


def kontrollbilder(ordner, V, F, W, WC, KP, KT, LP, LT, BR, nord, ost, name, nordseite=None, tag=""):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.collections import PolyCollection, LineCollection
    os.makedirs(ordner, exist_ok=True); nord = np.r_[nord, 0]; ost = np.r_[ost, 0]; up = np.array([0, 0, 1.0])
    ns = np.r_[nordseite, 0.0] if nordseite is not None else nord; west = np.cross(-ns, up)        # Nordansicht senkrecht auf die Nordseite der Rahmen-Konvention (wie im Viewer)
    kfarbe = np.array([[0.18, 0.37, 0.56], [0.82, 0.40, 0.11], [0.54, 0.25, 0.63]]); lfarbe = np.array([[0.17, 0.42, 0.69], [0.18, 0.56, 0.36], [0.72, 0.47, 0.12]])
    out = []
    for sicht, ex, ey, tief in (("nord", west, up, -ns), ("oben", ost, nord, -up)):
        fig, axs = plt.subplots(1, 2, figsize=(16, 9), dpi=110); fig.suptitle(f"{name} - Kontrolle {'Nordansicht (Blick von Norden)' if sicht == 'nord' else 'Draufsicht (Nord oben)'} - links Modell+Linien+Kameras, rechts Wolke+Kameras; Brueckenquader blau")
        pr = lambda P: np.c_[P @ ex, P @ ey]
        T_ = V[F]; nrm = np.cross(T_[:, 1] - T_[:, 0], T_[:, 2] - T_[:, 0]); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        hell = 0.35 + 0.6 * np.abs(nrm @ (-tief * 0.7 + up * 0.5 + ost * 0.3) / np.linalg.norm(-tief * 0.7 + up * 0.5 + ost * 0.3))
        o = np.argsort(-(T_.mean(1) @ tief)); P2 = pr(T_.reshape(-1, 3)).reshape(-1, 3, 2)
        ax = axs[0]; ax.add_collection(PolyCollection(P2[o], facecolors=np.c_[np.outer(hell[o], [0.79, 0.73, 0.63]), np.ones(len(o))], edgecolors="none"))
        ax.add_collection(LineCollection(pr(LP).reshape(-1, 2, 2), colors=lfarbe[LT], linewidths=0.8))
        for a_ in axs:
            K2 = pr(KP).reshape(-1, 5, 2); seg = [[k[0], k[e]] for k in K2 for e in range(1, 5)] + [[k[e], k[e % 4 + 1]] for k in K2 for e in range(1, 5)]
            a_.add_collection(LineCollection(seg, colors=np.r_[np.repeat(kfarbe[KT], 4, 0), np.repeat(kfarbe[KT], 4, 0)], linewidths=0.7))
            B2 = pr(BR); a_.add_collection(LineCollection([[B2[i], B2[j]] for i, j in ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))], colors="#3d7ea6", linewidths=1.4))
        o2 = np.argsort(-(W @ tief)); W2 = pr(W)[o2]; axs[1].scatter(W2[:, 0], W2[:, 1], s=0.4, c=WC[o2] / 255.0, linewidths=0)
        alle = np.r_[pr(V), pr(BR)]; lo, hi = alle.min(0) - 3, alle.max(0) + 3; pad = 0.02 * (hi - lo)          # Rahmen = Modell + Bruecke; ferne Kameras werden abgeschnitten
        for a_ in axs:
            a_.set_xlim(lo[0] - pad[0], hi[0] + pad[0]); a_.set_ylim(lo[1] - pad[1], hi[1] + pad[1]); a_.set_aspect("equal"); a_.grid(alpha=0.25)
            a_.set_xlabel("Westen <- m -> Osten" if sicht == "oben" else "Ost-Ecke <- m -> West-Ecke (Blick senkrecht auf die Nordseite)"); a_.set_ylabel("Sueden <- m -> Norden" if sicht == "oben" else "Hoehe m")
        p = os.path.join(ordner, f"kontrolle_{sicht}{tag}.jpg"); fig.tight_layout(); fig.savefig(p, dpi=110); plt.close(fig); out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("aus")
    ap.add_argument("--stl", default=""); ap.add_argument("--stand", action="append", default=[], help="Modellstand 'NAME|STL|HERKUNFT' (mehrfach, erster = Bezug)")
    ap.add_argument("--stand_start", type=int, default=0, help="beim Oeffnen sichtbarer Stand"); ap.add_argument("--stand_hinweis", default="", help="Satz unter den Modellstaenden (z. B. laufender Kettenlauf)"); ap.add_argument("--wolke", default=""); ap.add_argument("--farben", default=""); ap.add_argument("--wolke_filter", default="", help="nur Punkte, die auch in dieser npy liegen (z. B. Anzeige-Wolke ohne Draehte)")
    ap.add_argument("--sparse", default=""); ap.add_argument("--registrierung", default=""); ap.add_argument("--ausrichtung", default=""); ap.add_argument("--linien", default=""); ap.add_argument("--bruecke", default="")
    ap.add_argument("--max_mb", type=float, default=14.0); ap.add_argument("--dreiecke", type=int, default=150000); ap.add_argument("--n", type=int, default=900000); ap.add_argument("--voxel", type=float, default=0.04)
    ap.add_argument("--radius", type=float, default=70.0); ap.add_argument("--bilder", default=""); ap.add_argument("--ohne_dom1", action="store_true")
    ap.add_argument("--stand_abnahme", default="[]", help="JSON-Liste: Abnahme-Etikett je Stand (z. B. 'bester Kettenstand', 'nicht abgenommen: ...')")
    ap.add_argument("--kanten_winkel", type=int, default=40, help="Feature-Kanten ab diesem Knickwinkel (Grad), in der Seite per Regler aenderbar")
    a = ap.parse_args(); t0 = time.time(); rng = np.random.default_rng(0); ABN = json.loads(a.stand_abnahme)
    obj = json.load(open(a.objekt)); od = os.path.dirname(os.path.abspath(a.objekt)); r = obj["rahmen"]; root = os.path.dirname(os.path.dirname(od))
    m0, xh, yh, g0 = np.array(r["mitte_utm"], float), np.array(r["xhat_utm"], float), np.array(r["yhat_utm"], float), float(r["gelaende"])
    nord = np.array([xh[1], yh[1]]); ost = np.array([xh[0], yh[0]])                 # Einheitsvektor Nord/Ost in (u, v): N_utm=(0,1) . xhat, . yhat
    import trimesh, fast_simplification
    sk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0

    def stl_laden(p):
        """-> (V float32, F int32) in m; das trimesh-Objekt wird sofort freigegeben (RAM <= 3 GB bei mehreren 3,5-Mio-Netzen, 28.11.)"""
        n_ = (os.path.getsize(p) - 84) // 50
        if os.path.getsize(p) == 84 + 50 * n_ and n_ == np.fromfile(p, np.uint32, 1, offset=80)[0]:         # Binaer-STL direkt lesen: trimesh.load braucht 2 GB je 3,5-Mio-Netz
            T_ = np.fromfile(p, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84)["v"].reshape(-1, 3)
            uq, inv = np.unique(np.ascontiguousarray(T_).view(np.dtype((np.void, 12))).ravel(), return_inverse=True); del T_   # gleiche Ecken verschmelzen (exakt)
            return (uq.view(np.float32).reshape(-1, 3) * np.float32(sk)), inv.reshape(-1, 3).astype(np.int32)
        m_ = trimesh.load(p, process=False); m_.merge_vertices(); m_.apply_scale(sk); V_, F_ = np.asarray(m_.vertices, np.float32), np.asarray(m_.faces, np.int32); del m_; return V_, F_     # STL: je Dreieck eigene Ecken -> ohne Verschmelzen zerfaellt die Vereinfachung in Einzeldreiecke (28.11.)
    # Modellstaende (28.11.: Nutzer wusste nicht, welcher Stand gezeigt wird) - je Stand NAME|STL|HERKUNFT; der erste gibt Rahmenmitte und Sichten vor
    stl = a.stl or os.path.join(root, obj["stl"])
    st_def = [s.split("|", 2) + [""] * (3 - len(s.split("|", 2))) for s in a.stand] or [[os.path.basename(stl), stl, "objekt.json 'stl'"]]
    VF0 = stl_laden(st_def[0][1]); stl = st_def[0][1]; ms_bounds = np.array([VF0[0].min(0), VF0[0].max(0)], float)
    print(f"STL {os.path.basename(stl)}: {len(VF0[1])} Dreiecke, Box {ms_bounds.round(2).tolist()} m ({time.time() - t0:.0f} s)")
    probe, quellen = [], []
    D = dict(name=obj.get("name", os.path.basename(od)), seiten=seiten(r), nord=nord.round(5).tolist(), ost=ost.round(5).tolist())
    ACHSE = {"+x": [1, 0], "-x": [-1, 0], "+y": [0, 1], "-y": [0, -1]}                # Sichten Nord/Ost/... senkrecht auf die Seite, Seitenname aus der Konvention (seiten_aus_rahmen)
    D["sichten"] = {nm.lower(): ACHSE[k] for k, nm in D["seiten"].items()}
    bmin, bmax = ms_bounds; c = (bmin + bmax) / 2; D["mitte"] = c[:2].round(2).tolist(); D["ziel"] = c.round(2).tolist()
    LQ = {}                                                                     # Zone -> Linienpunkte, Abstand je Modellstand (unten)
    # Wolke
    W = WC = np.zeros((0, 3))
    if a.wolke:
        X = np.load(a.wolke, mmap_mode="r"); ok = np.hypot(X[:, 0] - c[0], X[:, 1] - c[1]) < a.radius; txt = f"{len(X) / 1e6:.1f} Mio Punkte ({os.path.basename(os.path.dirname(a.wolke))}/{os.path.basename(a.wolke)})"
        if a.wolke_filter:                                                       # 28.11.: Anzeige-Wolke (Draehte weg) hat keine Farbdatei, ist aber Teilmenge der vereinten Wolke
            def h(f_):
                Y = np.load(f_, mmap_mode="r"); o_ = np.empty(len(Y), np.uint64)
                for i in range(0, len(Y), 4000000):
                    b = np.ascontiguousarray(Y[i:i + 4000000], dtype=np.float64).view(np.uint64); o_[i:i + len(b)] = b[:, 0] * np.uint64(1000003) ^ b[:, 1] * np.uint64(998244353) ^ b[:, 2]
                return o_
            with np.errstate(over="ignore"):                                   # 28.11.: np.isin auf 2 x 27 Mio braucht > 1 GB -> sortieren + searchsorted in Bloecken (RAM-Grenze 3 GB)
                Hf = h(a.wolke_filter); Hf.sort(); Y_ = np.load(a.wolke, mmap_mode="r"); fm = np.zeros(len(Y_), bool)
                for i in range(0, len(Y_), 4000000):
                    b = np.ascontiguousarray(Y_[i:i + 4000000], dtype=np.float64).view(np.uint64); hb = b[:, 0] * np.uint64(1000003) ^ b[:, 1] * np.uint64(998244353) ^ b[:, 2]
                    j = np.searchsorted(Hf, hb).clip(0, len(Hf) - 1); fm[i:i + len(hb)] = Hf[j] == hb
                del Hf
            ok &= fm; txt += f", gefiltert wie {os.path.basename(a.wolke_filter)} ({int((~fm).sum())} Draht-/Fahnenpunkte weg)"
        D["wquelle"] = txt; Xok = ok
    ram("vor Kameras")
    # Kameras
    if a.sparse and a.ausrichtung:
        P2M, D2M = ausrichtung(a.ausrichtung); K = colmap_kameras(a.sparse); alle = colmap_bilder(a.sparse)
        reg = json.load(open(a.registrierung))["bilder"] if a.registrierung else {}
        hand = [b for b in alle if reg.get(os.path.basename(b[0]), {}).get("status") == "registriert"]; haupt = [b for b in alle if os.path.basename(b[0]) not in reg]
        KP, KZ, KA = pyramiden(hand, K, P2M, D2M); HP, HZ, _ = pyramiden(haupt, K, P2M, D2M)
        from dom1_kachel import dom1_bilinear
        EN = m0 + KZ[:, :1] * xh + KZ[:, 1:2] * yh; gz = dom1_bilinear(EN[:, 0], EN[:, 1], "dgm1") - g0; ub = KZ[:, 2] - gz
        probe.append(dict(was=f"Handykameras ({len(hand)}) über DGM1", wert=f"Median {np.nanmedian(ub):.2f} m, Mitte 50 % {np.nanpercentile(ub, 25):.2f} bis {np.nanpercentile(ub, 75):.2f} m".replace(".", ","),
                          urteil="passt zur Handhöhe ~1,6 m" if 1.2 < np.nanmedian(ub) < 2.1 else "<b>passt NICHT zur Handhöhe</b>"))
        probe.append(dict(was="Kamerahöhe z im Rahmen", wert=f"Median {np.median(KZ[:, 2]):.2f} m".replace(".", ",")))
        # Blickachse: trifft die Bildmitte die Wolke/das Modell? (Fehler R statt R.T drehte die Pyramiden, Test 28.11.) -> Winkel Achse zu Richtung Modellmitte
        zm = np.r_[(bmin[:2] + bmax[:2]) / 2, 12.0]; rz = zm - KZ; rz /= np.linalg.norm(rz, axis=1, keepdims=True); wink = np.degrees(np.arccos(np.clip((rz * KA).sum(1), -1, 1)))
        nei = np.degrees(np.arcsin(np.clip(KA[:, 2], -1, 1)))
        probe.append(dict(was="Blickachsen der Handykameras", wert=f"Neigung Median {np.median(nei):+.0f}°, Blick zum Turm (< 45°) {int((wink < 45).sum())} von {len(KA)}",
                          urteil="Kameras schauen zum Objekt" if (wink < 45).mean() > 0.4 else "<b>Blickachsen prüfen</b>"))
        print(f"Kameras: {len(hand)} Handy, {len(haupt)} Hauptnetz; ueber DGM1 Median {np.nanmedian(ub):.2f} m; z Median {np.median(KZ[:, 2]):.2f} m")
    ram("vor Bruecke")
    # Bruecke
    if a.bruecke:
        B = json.load(open(a.bruecke)); g = steg_geometrie(B); s = B["steg"]
        D["bruecke"] = dict(ecken=g["ecken"].round(3).tolist(), lauf=g["lauf"].round(3).tolist(), marke=np.r_[g["m"], g["z1"] + 0.6].round(2).tolist())
        quellen.append(dict(ebene="Brücke (Quader)", text=f"Lage aus {os.path.basename(a.bruecke)} ({B.get('stand', '')}): Mitte u {s['mitte_modell_xy'][0]:.2f} / v {s['mitte_modell_xy'][1]:.2f} m, Länge {s['laenge_dach_m']} m (DOM1-Dachstreifen), Breite {s['breite_dach_m']} m, Dachfirst {s['dach_first_z_m']} m (Wolke p95), Unterkante {s['deck_unterkante_z_m']} m. Unsicherheit Seite {s['unsicherheit']['seite_m']}. Gestrichelt: Laufebene {s['laufebene_z_m']} m. Nicht gebaut, nur Lage.".replace(".", ",").replace(",json", ".json"),
                            annahme="Laufebene = Kamerahöhe auf dem Steg minus 1,6 m; westliches Ende an Treppe/Anbau unscharf"))
        if a.sparse:
            KT = steg_klassen(KZ, KA, g); D["kam"] = dict(k=cm16(KP), n=len(hand), typ=b64(KT), namen=[os.path.basename(b[0]) for b in hand])
            probe.append(dict(was="Steg-Kameras", wert=f"{int((KT == 1).sum())} stehen auf dem Steg, {int((KT == 2).sum())} blicken darauf",
                              urteil=f"Höhe auf dem Steg Median {np.median(KZ[KT == 1, 2]):.2f} m (Laufebene {g['zl']} m + Augenhöhe)".replace(".", ",") if (KT == 1).any() else ""))
    if a.sparse and "kam" not in D: KT = np.zeros(len(hand), np.uint8); D["kam"] = dict(k=cm16(KP), n=len(hand), typ=b64(KT), namen=[os.path.basename(b[0]) for b in hand])
    if a.sparse:
        D["haupt"] = dict(k=cm16(HP), n=len(haupt))
        quellen.append(dict(ebene="Kameras", text=f"{len(hand)} Handyfotos per PnP ins Hauptnetz ({os.path.basename(os.path.dirname(os.path.dirname(a.sparse)))}), dazu {len(haupt)} Hauptnetz-Kameras; Rahmen über {os.path.basename(a.ausrichtung)} (X_sfm = s·R·X + t). Pyramidentiefe {KAM_TIEFE_M} m nur Anzeige.".replace("0.8", "0,8"),
                            annahme=f"‚auf dem Steg‘ = Zentrum im Streifen ±{STEG_RAND_M:.0f} m und höher als Laufebene −1,5 m; ‚Blick auf Steg‘ = Bildmitte trifft den Streifen innerhalb {BLICK_MAX_M:.0f} m"))
    ram("vor Linien")
    # Linien
    if a.linien:
        Lj = json.load(open(a.linien)); LP = np.array([np.r_[l["s"], l["e"]] for l in Lj]).reshape(-1, 3)
        LT = np.array([0 if l.get("lot") else 1 if l.get("waag") else 2 for l in Lj], np.uint8); D["lin"] = dict(p=cm16(LP), typ=b64(LT))
        zone = np.array([l.get("zone", "") for l in Lj]); t1 = time.time()
        for zn in ("turm", "treppenturm"):
            m_ = zone == zn
            if m_.any(): LQ[zn] = (int(m_.sum()), np.concatenate([np.linspace(l["s"], l["e"], 3) for l in np.array(Lj, object)[m_]]))
        quellen.append(dict(ebene="3D-Linien LIMAP", text=f"{len(Lj)} Linien aus {os.path.basename(a.linien)} in Modellmetern; Farbe nach Feld lot/waag (sonst schräg). Zonen: " + ", ".join(f"{z} {int((zone == z).sum())}" for z in sorted(set(zone))) + ". ‚sonst‘ = Nachbarhäuser/Straße, nicht im Modell."))
    ram("vor Wolke")
    # Wolke -> Modell (Stichprobe in der Modellbox, je Stand unten)
    if a.wolke:
        idx = np.flatnonzero(Xok); sp = np.sort(rng.choice(idx, min(400000, len(idx)), replace=False)); S_alle = np.asarray(X[sp], float)

    def stand_probe(m_, nm):
        """Rahmenprobe je Modellstand: LIMAP-Linien (turm/treppenturm) und Wolke in der Modellbox -> Oberflaeche (exakt, volles STL)."""
        m_ = trimesh.Trimesh(m_[0], m_[1], process=False); pq_ = trimesh.proximity.ProximityQuery(m_); pr_ = []; lo_, hi_ = m_.bounds; t1 = time.time()
        abst = lambda Q: np.concatenate([pq_.on_surface(Q[k:k + 250])[1] for k in range(0, len(Q), 250)])     # 28.11.: in Bloecken, sonst > 3 GB (Kandidaten je Punkt)
        for zn, (nl, Q) in LQ.items():
            d_ = abst(Q)
            pr_.append(dict(was=f"LIMAP-Linien Zone {zn} ({nl}) → Modelloberfläche", wert=f"Median {np.median(d_) * 100:.1f} cm, 90 % unter {np.percentile(d_, 90) * 100:.1f} cm".replace(".", ","),
                            urteil="liegen auf dem Modell" if np.median(d_) < 0.10 else "<b>liegen NEBEN dem Modell</b>", wert_cm=round(float(np.median(d_) * 100), 1)))
            print(f"  [{nm}] Linien {zn}: {nl} Linien, {len(Q)} Punkte -> Modell Median {np.median(d_) * 100:.1f} cm, p90 {np.percentile(d_, 90) * 100:.1f} cm ({time.time() - t1:.0f} s)")
        if a.wolke:
            inb = np.all((S_alle > lo_ - 0.3) & (S_alle < hi_ + 0.3), 1); S = S_alle[inb][:4000]; dw = abst(S)
            pr_.append(dict(was="Wolke in der Modellbox → Modell", wert=f"Median {np.median(dw) * 100:.1f} cm (Stichprobe {len(S)})".replace(".", ","),
                            urteil="Modell und Wolke im selben Rahmen" if np.median(dw) < 0.15 else "<b>Versatz?</b>", wert_cm=round(float(np.median(dw) * 100), 1)))
            print(f"  [{nm}] Wolke -> Modell Median {np.median(dw) * 100:.1f} cm (n {len(S)})")
            # Rahmen-Versatz (28.11.: Bestand 25.11. lag 28 cm neben der heutigen Wolke): Turmkoerper ohne Dach/Boden, beste reine Verschiebung (4 Runden, innere 70 %)
            Q = S_alle[np.all((S_alle > lo_ + [0.5, 0.5, 3]) & (S_alle < hi_ - [0.5, 0.5, 8]), 1)][:3000]; t_ = np.zeros(3)
            if len(Q) > 200:
                for _ in range(4):
                    C = np.concatenate([pq_.on_surface(Q[k:k + 250] + t_)[0] for k in range(0, len(Q), 250)]); R = C - (Q + t_); d = np.linalg.norm(R, axis=1)
                    t_ = t_ + np.median(R[d < np.percentile(d, 70)], 0)
                tn = float(np.linalg.norm(t_)) * 100
                pr_.append(dict(was="Rahmen-Versatz Modell gegen Wolke (Turmkörper, beste Verschiebung)", wert=f"u {t_[0] * 100:+.0f} · v {t_[1] * 100:+.0f} · z {t_[2] * 100:+.0f} cm, danach Median {np.median(d) * 100:.1f} cm".replace(".", ","),
                                urteil="gleicher Rahmen" if tn < 10 else f"<b>Modell liegt {tn:.0f} cm versetzt zur heutigen Wolke (anderer Rahmen/Ausrichtung beim Bau)</b>", wert_cm=round(tn, 1)))
                print(f"  [{nm}] Versatz Modell-Wolke (u,v,z) {(t_ * 100).round(1).tolist()} cm, danach Median {np.median(d) * 100:.1f} cm")
        return pr_
    ram("vor DOM1")
    # DOM1 + LoD2
    if not a.ohne_dom1:
        from dom1_kachel import dom1_hoehe
        u0, v0 = bmin[:2] - 10; u1, v1 = bmax[:2] + 10
        if "bruecke" in D: E_ = np.array(D["bruecke"]["ecken"]); u0, v0 = np.minimum([u0, v0], E_[:, :2].min(0) - 5); u1, v1 = np.maximum([u1, v1], E_[:, :2].max(0) + 5)
        uu, vv = np.meshgrid(np.arange(u0, u1, 1.0), np.arange(v0, v1, 1.0)); U = np.c_[uu.ravel(), vv.ravel()]
        EN = np.unique(np.floor(m0 + U[:, :1] * xh + U[:, 1:] * yh) + 0.5, axis=0); z = dom1_hoehe(EN[:, 0], EN[:, 1]) - g0; okd = np.isfinite(z)
        D["d"] = cm16(np.c_[(EN - m0) @ xh, (EN - m0) @ yh, z][okd]); D["dn"] = int(okd.sum())
        quellen.append(dict(ebene="DOM1-Laser", text="amtliche 1-m-Pixel (LGL), Höhe über rahmen.gelaende; nur Gegenprobe."))
    try:
        from lod2_gebaeude import grundflaechen
        _, _, wa = grundflaechen(obj, obj["lod2"]["gml"]); lin = []
        for Wl in wa:
            Q = np.c_[(Wl[:, :2] - m0) @ xh, (Wl[:, :2] - m0) @ yh, Wl[:, 2] - g0]
            for i in range(len(Q)): lin.append(np.r_[Q[i], Q[(i + 1) % len(Q)]])
        if lin: D["l2"] = cm16(np.array(lin).reshape(-1, 3)); quellen.append(dict(ebene="LoD2-Wände", text=f"{obj['lod2'].get('id', '')}, nur Abgleich."))
    except Exception as e: print("LoD2 ausgelassen:", e)
    quellen.insert(0, dict(ebene="Modell", text=f"je Modellstand ein STL ×{obj.get('stl_massstab', 87)}/1000 → m im Rahmen (zentrierung {obj.get('zentrierung')}); Anzeige vereinfacht (Quadrik, Budget je Stand so gross, wie die Seite erlaubt; gepackt), Kanten = Knick über dem eingestellten Winkel; die STL bleiben unverändert. Herkunft, Datum und Rahmenprobe je Stand im Block ‚Modellstand‘."))
    # Sichtfeld 'Alles' (Modell + Bruecke + Kameras)
    pts = [ms_bounds]; pts += [np.array(D["bruecke"]["ecken"])] if "bruecke" in D else []; pts += [np.percentile(KZ, [5, 95], 0)] if a.sparse else []
    P_ = np.vstack(pts); lo, hi = P_[:, :2].min(0), P_[:, :2].max(0); D["alles"] = [float(hi[0] - lo[0]), float(hi[1] - lo[1]), float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2)]
    D["probe"] = probe; tpl = open(TPL).read()
    ram("vor Modellstaenden"); D["stand_start"] = a.stand_start; D["stand_hinweis"] = a.stand_hinweis; D["kanten_an"] = True; D["kanten_winkel"] = a.kanten_winkel
    # Modellstaende nacheinander laden (RAM: immer nur ein volles Netz), proben, Vollnetz als float32/int32 fuer die Vereinfachung behalten
    ST = []; import gc
    def stand_bearbeiten(i, nm, pfad, herk, VF):
        V_, F_ = VF if VF is not None else stl_laden(pfad); lo_, hi_ = V_.min(0).astype(float), V_.max(0).astype(float)
        if i: print(f"STL {os.path.basename(pfad)}: {len(F_)} Dreiecke, Box {np.array([lo_, hi_]).round(2).tolist()} m", flush=True)
        r_ = dict(name=nm, pfad=pfad, herkunft=herk, n0=len(F_), hoehe=float(hi_[2]), box=np.array([lo_, hi_]).round(2).tolist(),
                  boxdiff=float(max(np.abs(lo_ - ms_bounds[0]).max(), np.abs(hi_ - ms_bounds[1]).max())), probe=stand_probe((V_, F_), nm))
        Vs, Fs, info_ = vereinfachen(V_, F_, a.dreiecke); ram(f"Stand {i} vereinfacht"); print(f"  Stand {nm}: {info_}", flush=True)
        r_.update(V=Vs, F=Fs, vereinfachung=info_); return r_

    def im_kind(fn, *args):
        """28.11.: Probe (rtree) + Vereinfachung geben ihren Speicher im selben Prozess nicht zurueck (2,7 GB nach zwei Staenden) -> je Stand ein Kindprozess (fork)."""
        import multiprocessing as mp
        ctx = mp.get_context("fork"); q = ctx.Queue(); pr = ctx.Process(target=lambda: q.put(fn(*args))); pr.start(); r_ = None
        import queue
        while r_ is None:
            try: r_ = q.get(timeout=5)
            except queue.Empty:
                if not pr.is_alive(): raise RuntimeError(f"Kindprozess ohne Ergebnis beendet (Exit {pr.exitcode}, Speicher?)")
        pr.join()
        if pr.exitcode: raise RuntimeError(f"Kindprozess Exit {pr.exitcode}")
        return r_

    for i, (nm, pfad, herk) in enumerate(st_def):
        ST.append(im_kind(stand_bearbeiten, i, nm, pfad, herk, VF0 if i == 0 else None)); VF0 = None; gc.collect(); ram(f"nach Stand {i}")
    netz = {}

    def vereinfacht(i, nf):
        """Anzeige-Netz: einmal auf --dreiecke vereinfacht (oben); nur wenn die Seite trotz Wolke 150k zu gross ist, weiter von dort aus."""
        if (i, nf) not in netz:
            s_ = ST[i]
            if nf >= len(s_["F"]): netz[(i, nf)] = (s_["V"], s_["F"])
            else:
                V, F, _ = vereinfachen(s_["V"], s_["F"], nf); netz[(i, nf)] = (V, F)     # 29.11.: auch die Nachverkleinerung ohne neues Schweben
        return netz[(i, nf)]

    def seite(nf, n):
        print(f"Seite bauen: Wolke {n}, Dreiecke je Stand <= {nf}"); staende = []
        for i, s_ in enumerate(ST):
            V, F = vereinfacht(i, nf)
            mvz, mfz, nv = netz_z(V, F); ab = ABN[i] if i < len(ABN) else ""
            staende.append(dict(name=s_["name"], herkunft=s_["herkunft"], datei=os.path.basename(s_["pfad"]), pfad=s_["pfad"], n0=s_["n0"], n=len(F), nv=nv, hoehe=round(s_["hoehe"], 2),
                                abnahme=ab, abnahme_klasse=abnahme_klasse(ab),
                                probe=[{k: v for k, v in p.items() if k != "wert_cm"} for p in s_["probe"]], mvz=mvz, mfz=mfz))
        D_ = dict(D, staende=staende, quellen=list(quellen))
        if a.wolke:
            iw = wolke_waehlen(X, Xok, a.voxel, n, rng); Wp = np.asarray(X[iw], float); Cw = np.load(a.farben, mmap_mode="r")[iw] if a.farben else np.full((len(iw), 3), 150)
            Cw = np.asarray(Cw if Cw.max() > 1 else Cw * 255, np.uint8); D_.update(w=cm16(Wp), wc=b64(Cw), wn=len(iw))
            D_["quellen"].insert(1, dict(ebene="Dichte Wolke", text=f"{D['wquelle']}; Anzeige {len(iw)} Punkte (je {a.voxel * 100:.0f}-cm-Voxel einer, dann zufällig), Fotofarben.".replace(".", ",").replace(",npy", ".npy")))
        else: Wp, Cw = np.zeros((0, 3)), np.zeros((0, 3), np.uint8)
        html = tpl.replace("/*__DATA__*/null", json.dumps(D_, ensure_ascii=False)).replace("__NAME__", D["name"])
        return html, Wp, Cw

    nf, n = a.dreiecke, a.n; stufen = []
    for _ in range(12):
        html, Wp, Cw = seite(nf, n); mb = len(html.encode()) / 1e6; stufen.append(f"Wolke {len(Wp)}, Dreiecke je Stand <= {nf}: {mb:.1f} MB")
        if mb <= a.max_mb: break
        f_ = a.max_mb / mb * 0.97; n = int(len(Wp) * f_) if len(Wp) > 150000 else n; nf = int(nf * (f_ if len(Wp) <= 150000 else 1.0))
        print(f"Seite {mb:.1f} MB > {a.max_mb} MB -> Wolke {n}, Dreiecke {nf}")
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); open(a.aus, "w").write(html); mb = os.path.getsize(a.aus) / 1e6
    print(f"-> {a.aus} ({mb:.2f} MB): {len(ST)} Modellstaende, Wolke {len(Wp)}, Kameras {D.get('kam', {}).get('n', 0)}, Linien {len(D.get('lin', {}).get('p', '')) and len(LT)}, DOM1 {D.get('dn', 0)} ({time.time() - t0:.0f} s)")
    print("  STUFEN", " | ".join(stufen))
    for p in probe: print("  PROBE", p["was"], "|", p["wert"], "|", p.get("urteil", ""))
    for i, s_ in enumerate(ST):
        print(f"  STAND {i} {s_['name']}: {s_['n0']} -> {len(vereinfacht(i, nf)[1])} Dreiecke, Hoehe {s_['hoehe']:.2f} m, Box-Abweichung zum Bezug {s_['boxdiff']:.2f} m; "
              + "; ".join(f"{p['was']} {p['wert']}" for p in s_["probe"]))
    if a.bilder:
        for i, s_ in enumerate(ST):
            V, F = vereinfacht(i, nf)
            print("Kontrollbilder:", kontrollbilder(a.bilder, V, F, Wp, Cw, KP if a.sparse else np.zeros((0, 3)), KT if a.sparse else np.zeros(0, int),
                                                    LP if a.linien else np.zeros((0, 3)), LT if a.linien else np.zeros(0, int), np.array(D["bruecke"]["ecken"]) if "bruecke" in D else np.zeros((8, 3)), nord, ost,
                                                    f"{D['name']} - Stand {s_['name']}", np.array(D["sichten"].get("nord", nord), float), tag=f"_stand{i}" if len(ST) > 1 else ""))
    return 0 if mb <= a.max_mb else 3


if __name__ == "__main__":
    sys.exit(main())
