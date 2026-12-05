#!/usr/bin/env python3
"""freiraum_tor.py - FREIRAUM-/DURCHSCHAU-TOR JE BAUTEIL (25.11.2026; Befund Kette 1122zd: grobe Quader am Vorbau, die es am Bauwerk nicht gibt, und kein Tor
meldet sie - Bestand-Tor/Konvergenz messen Kanten-F1, ein glatter Fremdquader hat kaum Kanten).
Synonyme: Freiraum, Durchschau, Sichtstrahl frei, Space Carving, Fremdkoerper, Fremdquader, Modellvolumen im Freien, fehlendes Bauteil, Tiefenkarte, Veto.
Verwandt/Vorlaeufer: tools/freiraum_pruefen.py (Sichtstrahlen aus fused.ply.vis gegen das GANZE Modell, Voxel, feste Raender 0,4 m, nur in bauen_abnehmen mit
objekt.json 'freiraum' - in der Kette nie gesetzt; braucht fused.ply.vis, das die Kette nicht mehr schreibt), tools/quellfilter.py (gleiches Prinzip je Wolkenpunkt:
QUELLE/FREIRAUM/Verdeckung aus den Tiefenkarten; hier wiederverwendet: tiefe_lesen, min_karte), tools/wolke_freiraum_pruefen.py (Wolke gegen Koerper, umgekehrt),
tools/freiraum_schnitzen.py (Prototyp: schneidet statt meldet), tools/bestand_tor.py zonen_einfrieren + tools/neben_details.py auswahl (Bauteilzonen, hier genutzt),
tools/stufigkeit_tor.py (Aufbau Tor/Bericht/Kette/merge_sperre), modelle/archiv/UEBERGABE_2026-11-04.md:236 (Idee 'Strahl frei bis Tiefe d').

PRINZIP (Sichtbarkeitskonsistenz, die Wolke ist nur VETO - Kernmethode): jede Tiefenkarte der dichten Rekonstruktion (dicht/stereo/depth_maps, geometric vor
photometric) sagt je Pixel "der Strahl ist frei bis Tiefe d". Fuer jeden Flaechenpunkt X des gebauten Modells (Proben, flaechengewichtet) und jede gute Kamera k:
  QUELLE     |d - z| <= m_k z              die Kamera sieht dort eine Flaeche (Modell bestaetigt)
  DURCHSCHAU min_3x3(d) > (1 + m_k) z      sie sieht HINDURCH auf Ferneres -> an X ist Luft (Silhouettenschutz wie quellfilter RAND 1)
  d < (1 - m_k) z                          Verdeckung (Baum, anderes Bauteil davor) - sagt nichts
  z = Tiefe von X in Kamera k. Marge m_k AUS DEN DATEN: K_SIG x robuste Streuung (1,4826 MAD) der relativen Abweichung d/z - 1 dieser Kamera im Band |.| < BAND,
  mindestens MARGE_MIN (COLMAP-Fusionstoleranz) plus |Versatz| (Median, Massstabsfehler der Karte).
KAMERAWAHL (schlechte Tiefe/Pose aus): Uebereinstimmung a_k (Anteil |d/z - 1| < BAND) gegen ZUFALL b_k (dieselben Tiefen auf vertauschte Proben) - gut, wenn
  a_k - b_k > K_SE x Standardfehler und kappa_k = (a_k - b_k) / (1 - b_k) >= MEHRHEIT x Median aller Kameras; Median < MEHRHEIT = Modell/Ausrichtung
  passt nirgends (KEIN URTEIL). ACHTUNG: eine Kamera, die fast nur ein grob falsches Bauteil sieht, faellt so mit heraus (andere Kameras tragen das Urteil); verglichen wird nur die VORDERSTE Modellflaeche (Proben-Tiefenpuffer). Unabhaengigkeit: Kameras, deren Zentren naeher als
  tan(BASIS_GRAD) x Median-Abstand liegen, bilden EINE Gruppe (Videobilder); gezaehlt werden Gruppen. Zu wenige gute Gruppen = KEIN URTEIL (vertauschte Posen,
  falsche Ausrichtung, fehlende Karten) - nie still gruen und nie rot.
URTEIL je Bauteil (Zonen aus neben_details/bestand wie bestand_tor/stufigkeit_tor; Probe gehoert zur kleinsten Zone, deren Auswahl ihr Dreieck enthaelt):
  Probe DURCHSCHAUT, wenn >= MIN_GRUPPEN Gruppen durchsehen und >= VERH x so viele wie QUELLE sagen (quellfilter-Regel).
  Grundrate p0 = Anteil durchschauter Proben am ganzen Modell (Rauschen + Restfehler). Zone ROT, wenn ihr Anteil > p0 + K_SE x sqrt(p0 (1-p0) / n) und > 2 p0
  ODER ein Block (Kantenlaenge L = Median der kleineren Zonenseite, aus den Zonen) in ihr dasselbe erfuellt. Bloecke ausserhalb jeder Zone -> 'ohne_zone@x..y..z..'
  (zusammenhaengende rote Bloecke vereint) - so faellt auch ein Fremdquader auf, der in keiner Zone liegt (Zonen sind flache Kaesten um die Fassadenebene).
FEHLENDES VOLUMEN (nur Meldung, nie Bau): Tiefenpixel guter Kameras, die vor JEDER Modellflaeche liegen (d < (1 - m_k) z_modell, z_modell aus einem Proben-
  Tiefenpuffer), im Modellumfeld, gerastert; Voxel mit >= MIN_GRUPPEN Gruppen, zusammenhaengend -> Liste mit Lage, Groesse, naechster Zone, Bild.
UNABHAENGIGKEIT (keine stille Zirkularitaet): die Tiefenkarten stammen aus denselben Fotos (PatchMatch). Bauteile, deren Mass aus der dichten Wolke kommt (Wolkenrest,
  Hoehenfeld, Netzrelief), werden gegen nahe verwandte Daten geprueft - GRUEN ist dort schwaches Zeugnis, ROT bleibt gueltig. Bauteile aus Fotokanten/Sweep sind
  unabhaengig. Die Marge liest das Modell (Abweichung Karte - Modell): Gegenprobe im Bericht 'tauschtest' (Marge verdoppelt / nur Fusionstoleranz) je Zone.
NICHT FINDBAR: Volumen ohne Kamera dahinter (Rueckseiten, Innenhoefe, Dach von oben ohne Drohne), Volumen vor Flaechen ohne gueltige Tiefe (Himmel, Glas, glatte
  Putzflaechen ohne Textur - PatchMatch leer), Fremdkoerper, die direkt auf einer echten Flaeche liegen (Abstand < Marge), Fehler kleiner als die Marge.
Bericht: modelle/<objekt>/audit/freiraum_tor.json ('rot': Liste "<bauteil>: ..."), Bilder audit/freiraum_<bauteil>.jpg / freiraum_fehl_<n>.jpg; tools/merge_sperre.sh
liest 'rot'. Aufruf (CPU, numpy+cv2, venv-seg; Schaetzung 2-6 min bei ~650 Karten und 0,4 Mio. Proben, < 2 GB):
  freiraum_tor.py modelle/<objekt>/objekt.json [--daten D] [--stl S] [--dicht D/pipe/dicht] [--ausrichtung messprotokoll/SFM-AUSRICHTUNG-<name>.json] [--aus A]
rc: 0 = gruen, 7 = ROT, 2 = KEIN URTEIL, 1 = Absturz. Test: tests/test_freiraum_tor.py (synthetische Tiefenkarten, ohne GPU).
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 03.12.2026 (Befund LZ1/KET37/KET38): OpenBLAS startet sonst 28 Faeden, die nach jedem
#   kleinen BLAS-Aufruf spinnen (freiraum_tor: CPU 731 -> 57 s, Wand 82 -> 72 s, JSON bitgleich) - die GPU-Wache sah "viele Kerne ohne GPU". Vor numpy setzen.
import os, sys, json, time, math, struct, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER)
sys.path.insert(0, HIER)

K_SIG = 3.0          # Marge = 3 x robuste Streuung (A: 3-Sigma)
BAND = 0.05          # Fenster |d/z - 1| fuer Uebereinstimmung/Streuung (B: = quellfilter TOL_V Freiraum-Toleranz)
MARGE_MIN = 0.01     # kleinste Marge (B: COLMAP-Fusion max_depth_error 0,01, quellfilter TOL_Q)
VERH = 2.0           # durchschaut, wenn Durchschau-Gruppen >= 2 x Quelle-Gruppen (B: quellfilter VERH, Messung 24.11.)
BASIS_GRAD = 2.0     # Kameras mit < 2 Grad Basis zum Objekt = eine Gruppe (B: Videobilder/Serienbilder nicht unabhaengig)
K_SE = 3.0           # Signifikanz in Standardfehlern (A)
MEHRHEIT = 0.5       # Median-kappa >= 0,5 (Mehrheit der sichtbaren Modellflaeche passt ueber Zufall), Kamera >= 0,5 x Median (A: Mehrheit)
COS_MIN = 0.17       # streifender Blick > 80 Grad zaehlt nicht (B: Tiefe dort unsicher)
UMFELD = 0.1         # Fehlvolumen nur im Modellkasten + 10 % der Diagonale (B: Personen/Autos/Baeume vor der Kamera fernhalten)
BLOCK_M = 1.0        # Blockkante, wenn keine Zone da ist (B; sonst aus den Zonen: blockkante)
MIN_GRUPPEN = 3      # unabhaengige Kameragruppen je Aussage (wie freiraum_pruefen --min-kameras 3)
N_MAX = 400000       # Proben am Modell (Rechenbudget)
N_MIN_PROBEN = 50    # Proben je Kamera fuer die Kameraguete
RC_ROT, RC_KEIN = 7, 2


# ---------------------------------------------------------------- Lesen
def colmap_kameras(sparse):
    """cameras.bin + images.bin (COLMAP, entzerrt) -> {bildname: dict(K=(fx,fy,cx,cy), R, t, W, H)} (Welt->Kamera). Nur PINHOLE/SIMPLE_PINHOLE."""
    cb = open(os.path.join(sparse, "cameras.bin"), "rb").read(); n = struct.unpack_from("<Q", cb, 0)[0]; o = 8; cams = {}
    NP = {0: 3, 1: 4, 2: 4, 3: 5, 4: 8, 5: 12, 6: 12, 7: 5, 8: 4, 9: 5, 10: 12}
    for _ in range(n):
        cid, mid = struct.unpack_from("<iI", cb, o); o += 8; w, h = struct.unpack_from("<QQ", cb, o); o += 16
        p = struct.unpack_from("<%dd" % NP[mid], cb, o); o += 8 * NP[mid]
        if mid == 0: cams[cid] = ((p[0], p[0], p[1], p[2]), int(w), int(h))
        elif mid == 1: cams[cid] = ((p[0], p[1], p[2], p[3]), int(w), int(h))
    ib = open(os.path.join(sparse, "images.bin"), "rb").read(); n = struct.unpack_from("<Q", ib, 0)[0]; o = 8; out = {}
    for _ in range(n):
        _iid = struct.unpack_from("<I", ib, o)[0]; o += 4; q = struct.unpack_from("<4d", ib, o); o += 32; t = struct.unpack_from("<3d", ib, o); o += 24
        cid = struct.unpack_from("<I", ib, o)[0]; o += 4; e = ib.index(b"\0", o); nm = ib[o:e].decode(errors="replace"); o = e + 1
        npt = struct.unpack_from("<Q", ib, o)[0]; o += 8 + 24 * npt
        if cid not in cams: continue
        K, w, h = cams[cid]; out[nm] = dict(K=K, R=quat_zu_R(q), t=np.array(t, float), W=w, H=h)
    return out


def quat_zu_R(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def rodrigues(r):
    r = np.asarray(r, float); th = np.linalg.norm(r)
    if th < 1e-12: return np.eye(3)
    k = r / th; Kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * Kx + (1 - math.cos(th)) * Kx @ Kx


def ausrichtung_lesen(p):
    """SFM-AUSRICHTUNG -> (s, R, t) mit X_modell = R^T (X_colmap - t) / s (wie freiraum_pruefen/netz_aus_dicht)."""
    tr = json.load(open(p))["transformation"]; return float(tr["s"]), rodrigues(tr["rvec"]), np.array(tr["t"], float)


def kameras_aus_dicht(dicht):
    """Kameras mit Tiefenkarte (geometric vor photometric) -> Liste dict(name, K, R, t, W, H, laden, bild)."""
    import quellfilter as QF
    dm = os.path.join(dicht, "stereo", "depth_maps"); out = []
    for nm, c in sorted(colmap_kameras(os.path.join(dicht, "sparse")).items()):
        f = next((os.path.join(dm, nm + e) for e in (".geometric.bin", ".photometric.bin") if os.path.exists(os.path.join(dm, nm + e))), None)
        if f is None: continue
        out.append(dict(name=nm, laden=(lambda f=f: QF.tiefe_lesen(f)), bild=os.path.join(dicht, "images", nm), art=f.rsplit(".", 2)[-2], **c))
    return out


# ---------------------------------------------------------------- Proben am Modell
def flaechen_proben(T, abstand, rng, n_max=N_MAX):
    """Flaechengewichtete Zufallsproben auf den Dreiecken T (n,3,3): ~ Flaeche / abstand^2 (hoechstens n_max). -> X (m,3), Dreiecksindex (m,), Normale (m,3)."""
    e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]; cr = np.cross(e1, e2); A = 0.5 * np.linalg.norm(cr, axis=1)
    lam = A / abstand ** 2; ges = lam.sum()
    if ges > n_max: lam *= n_max / ges
    n = np.floor(lam + rng.random(len(lam))).astype(np.int64); idx = np.repeat(np.arange(len(T)), n)
    a = rng.random(len(idx)); b = rng.random(len(idx)); s = a + b > 1; a[s], b[s] = 1 - a[s], 1 - b[s]
    X = T[idx, 0] + a[:, None] * e1[idx] + b[:, None] * e2[idx]
    N = cr[idx] / np.maximum(np.linalg.norm(cr[idx], axis=1), 1e-12)[:, None]
    return X, idx, N


def zonen_der_dreiecke(T, zonen):
    """Dreieck -> Zonenindex (kleinste Zone, deren neben_details-Auswahl es enthaelt; -1 = ohne Zone)."""
    import neben_details as ND
    zid = np.full(len(T), -1, np.int32); best = np.full(len(T), np.inf)
    for i, (nm, g) in enumerate(zonen):
        g = dict(g); g.setdefault("name", nm); sel = ND.auswahl(T, g)
        v = ((g["u1"] - g["u0"]) * (g["z1"] - g["z0"]) * (g["w1"] - g["w0"])) if g.get("art") != "rund" else (math.pi * g["r"] ** 2 * (g["z1"] - g["z0"]))
        m = sel & (v < best); zid[m] = i; best[m] = v
    return zid


def blockkante(zonen, abstand):
    """Blockkante L aus den Zonen: Median der kleineren Zonenseite (Bauteilmassstab), mindestens 4 Probenabstaende. -> (L, herleitung)."""
    import schwellen_beleg as SB
    s = [min(g["u1"] - g["u0"], g["z1"] - g["z0"]) if g.get("art") != "rund" else min(2 * g["r"], g["z1"] - g["z0"]) for _, g in zonen]
    if not s: return max(BLOCK_M, 4 * abstand), SB.herleitung_eintrag("BLOCK_M", max(BLOCK_M, 4 * abstand), None, BLOCK_M, annahme_grund="keine Zonen")
    L = max(float(np.median(s)), 4 * abstand)
    return L, SB.herleitung_eintrag("BLOCK_M", L, "Median der kleineren Zonenseite (%d Zonen)" % len(s), BLOCK_M)


# ---------------------------------------------------------------- Kameras
def projizieren(Xc, kam, dm):
    """Proben (COLMAP-Rahmen) in Kamera + Tiefenkarte -> (idx, z, ui, vi) der Proben vor der Kamera im Bild (Pixel der Karte)."""
    Q = Xc @ kam["R"].T + kam["t"]; z = Q[:, 2]; ok = z > 1e-6; idx = np.where(ok)[0]; z = z[ok]
    fx, fy, cx, cy = kam["K"]; u = fx * Q[idx, 0] / z + cx; v = fy * Q[idx, 1] / z + cy
    im = (u >= 0) & (u < kam["W"] - 1) & (v >= 0) & (v < kam["H"] - 1); idx, z, u, v = idx[im], z[im], u[im], v[im]
    sx = dm.shape[1] / kam["W"]; sy = dm.shape[0] / kam["H"]
    ui = np.clip(np.round(u * sx).astype(np.int64), 0, dm.shape[1] - 1); vi = np.clip(np.round(v * sy).astype(np.int64), 0, dm.shape[0] - 1)
    return idx, z, ui, vi


# 01.12.2026 Befund LZ1 (GPU 0 % in Kette 1201b; Profil Schwabentor-1122: 361 s, davon projizieren 145 s in 1184 Aufrufen, min_karte 32 s): je Kamera
# Projektion (ab der Kamerarahmen-Drehung) + 3x3-Minimumkarte auf der GPU. BITGLEICH zur CPU: die Drehung Xc @ R.T + t bleibt numpy (BLAS-Matmul; elementweise
# oder cuBLAS weicht um 1 ulp ab, gemessen), danach nur elementweise IEEE-Operationen in float64 (*, /, +, Vergleiche, round half-even, Minimum) in derselben
# Reihenfolge wie numpy. Abschalten: RCPARK_FREIRAUM_GPU=0; ohne torch/CUDA oder bei Fehler -> CPU (Logzeile). Test tools/test_freiraum_gpu.py.
def _gpu_geraet():
    if os.environ.get("RCPARK_FREIRAUM_GPU", "1") == "0": return None
    try:
        import torch
        return torch.device("cuda") if torch.cuda.is_available() else None
    except Exception:
        return None


def projizieren_gpu(Xc, kam, dm, dev):
    """Wie projizieren(), Rest nach der Drehung auf der GPU (dev). -> numpy (idx, z, ui, vi), bitgleich zu projizieren()."""
    import torch
    Q = torch.from_numpy(np.ascontiguousarray(Xc @ kam["R"].T + kam["t"])).to(dev); z = Q[:, 2]; idx = torch.nonzero(z > 1e-6).squeeze(1); z = z[idx]
    fx, fy, cx, cy = (float(v) for v in kam["K"]); u = fx * Q[idx, 0] / z + cx; v = fy * Q[idx, 1] / z + cy
    im = (u >= 0) & (u < kam["W"] - 1) & (v >= 0) & (v < kam["H"] - 1); idx, z, u, v = idx[im], z[im], u[im], v[im]
    sx = dm.shape[1] / kam["W"]; sy = dm.shape[0] / kam["H"]
    ui = torch.clamp(torch.round(u * sx).to(torch.int64), 0, dm.shape[1] - 1); vi = torch.clamp(torch.round(v * sy).to(torch.int64), 0, dm.shape[0] - 1)
    return idx.cpu().numpy(), z.cpu().numpy(), ui.cpu().numpy(), vi.cpu().numpy()


def min_karte_gpu(tiefe, r, dev):
    """Wie quellfilter.min_karte (kleinste gueltige Tiefe im (2r+1)^2-Fenster) auf der GPU; Minimum ist exakt -> bitgleich."""
    import torch
    if r <= 0: return tiefe
    t = torch.from_numpy(np.ascontiguousarray(tiefe, np.float32)).to(dev); inf = torch.tensor(float("inf"), device=dev, dtype=torch.float32)
    t = torch.where(t > 0, t, inf); h, w = t.shape; p = torch.nn.functional.pad(t[None, None], (r, r, r, r), value=float("inf"))[0, 0]; m = t.clone()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1): torch.minimum(m, p[r + dy:r + dy + h, r + dx:r + dx + w], out=m)
    m[~torch.isfinite(m)] = 0; return m.cpu().numpy()


def kamera_guete(d, z, rng):
    """Kartentiefe d und Modelltiefe z der gueltigen Proben einer Kamera -> dict(n, a, b, kappa, sig, versatz, marge) (Marge aus den Daten).
    a = Anteil |d/z - 1| < BAND, b = derselbe Anteil mit ZUFAELLIG vertauschten Kartentiefen (Zufallsniveau dieser Szene/Tiefenverteilung)."""
    # 26.11.2026 (Ursache 0/645 gute Kameras Schwabentor 1122zh..zl): Kartentiefe VOR der Modellflaeche (d < (1 - BAND) z) ist Verdeckung (Baum, Draht,
    # Nachbarhaus) oder Kartenrauschen - sie sagt ueber X nichts (wie quellfilter: nur QUELLE oder FREIRAUM sind Aussagen). Gemessen 1122zl: 40 % der Sichten
    # verdeckt (Median d/z-1 = -0,39), kappa ~ Verdeckungsanteil r = -0,74, Median-kappa 0,40 < MEHRHEIT -> alle Kameras aus. Uebereinstimmung a und
    # Zufall b daher nur auf den AUSSAGEFAEHIGEN Proben (nicht verdeckt), Zufall mit derselben Bedingung auf vertauschten Tiefen. Test 9 in tests/test_freiraum_tor.py.
    r_alle = d / z - 1.0; aus_ = r_alle > -BAND; n = int(aus_.sum()); verd = round(float(np.mean(~aus_)), 4) if len(d) else None
    if n < N_MIN_PROBEN: return dict(n=n, a=None, b=None, kappa=None, sig=None, versatz=None, marge=None, verdeckt=verd)
    r = r_alle[aus_]; a = float(np.mean(np.abs(r) < BAND))
    rp = rng.permutation(d) / z - 1.0; rp = rp[rp > -BAND]
    b = float(np.mean(np.abs(rp) < BAND)) if len(rp) else 0.0
    band = r[np.abs(r) < BAND]
    if len(band) >= 10:
        ver = float(np.median(band)); sig = float(1.4826 * np.median(np.abs(band - ver)))
    else: ver, sig = 0.0, BAND
    kap = (a - b) / max(1e-9, 1.0 - b)
    return dict(n=n, a=round(a, 4), b=round(b, 4), kappa=round(kap, 4), sig=round(sig, 5), versatz=round(ver, 5), marge=round(max(MARGE_MIN, K_SIG * sig) + abs(ver), 5),
                verdeckt=verd)


def kameras_gruppieren(C, radius):
    """Greedy: Kamera k gehoert zur ersten Gruppe, deren Zentrum naeher als radius liegt. -> Gruppen-ID je Kamera."""
    g = np.full(len(C), -1, np.int64); zentren = []
    for k in range(len(C)):
        for j, c in enumerate(zentren):
            if np.linalg.norm(C[k] - c) < radius: g[k] = j; break
        else: zentren.append(C[k]); g[k] = len(zentren) - 1
    return g


# ---------------------------------------------------------------- Messung
def messen(T, zonen, kameras, ausr=None, abstand=None, seed=1, faktoren=(1.0, 2.0), log=print):
    """Kern (ohne Dateien): T Modell-Dreiecke (Modellrahmen, m), zonen [(name, geo)], kameras (COLMAP-Rahmen, s. kameras_aus_dicht), ausr (s, R, t) oder None
    (= gleicher Rahmen). faktoren: Marge x f (1 = Hauptmessung, 2 = Gegenprobe 'marge_doppelt'); zusaetzlich immer 'marge_fusion' (= MARGE_MIN).
    -> dict mit Proben, Zaehlungen je Variante, Kameraguete, Fehlvolumen-Punkten."""
    import quellfilter as QF
    rng = np.random.default_rng(seed); s, Ra, ta = ausr if ausr is not None else (1.0, np.eye(3), np.zeros(3))
    zu_c = lambda X: s * (X @ Ra.T) + ta; zu_m = lambda X: ((X - ta) @ Ra) / s
    C_m = np.array([zu_m(-k["R"].T @ k["t"]) for k in kameras]) if kameras else np.zeros((0, 3))
    mitte = T.reshape(-1, 3).mean(0) if len(T) else np.zeros(3)
    d_med = float(np.median(np.linalg.norm(C_m - mitte, axis=1))) if len(C_m) else 1.0
    if abstand is None:                                                          # Probenabstand: 2 x Pixelfussabdruck der Karte bei Median-Abstand, Budget N_MAX
        f_med = float(np.median([k["K"][0] for k in kameras])) if kameras else 1000.0
        e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]; A = float(0.5 * np.linalg.norm(np.cross(e1, e2), axis=1).sum())
        abstand = max(2.0 * d_med / f_med, math.sqrt(A / N_MAX))
    X, tri, N = flaechen_proben(T, abstand, rng); Xc = zu_c(X); zid = zonen_der_dreiecke(T, zonen)[tri] if zonen else np.full(len(X), -1, np.int32)
    log(f"freiraum_tor: {len(T)} Dreiecke, {len(X)} Proben (Abstand {abstand:.3f} m), {len(zonen)} Zonen, {len(kameras)} Kameras mit Tiefenkarte")
    grp = kameras_gruppieren(C_m, math.tan(math.radians(BASIS_GRAD)) * d_med) if len(C_m) else np.zeros(0, np.int64)
    dev = _gpu_geraet()
    if dev is not None and len(Xc):
        try:
            import torch; torch.zeros(1, device=dev)
        except Exception as e: log(f"freiraum_tor: GPU nicht nutzbar ({str(e)[:80]}) -> CPU"); dev = None
    log(f"freiraum_tor: Projektion/Minimumkarte auf {'GPU ' + str(dev) if dev is not None else 'CPU'}")
    proj = (lambda k_, dm_: projizieren_gpu(Xc, k_, dm_, dev)) if dev is not None else (lambda k_, dm_: projizieren(Xc, k_, dm_))
    mink = (lambda dm_: min_karte_gpu(dm_, 1, dev)) if dev is not None else (lambda dm_: QF.min_karte(dm_, 1))
    # Durchgang 1: Kameraguete (Marge, Uebereinstimmung gegen Zufall)
    G = []
    for k in kameras:
        dm = k["laden"]()
        if dm is None: G.append(dict(n=0)); continue
        idx, z, ui, vi = proj(k, dm); d = dm[vi, ui]; ok = d > 0
        if len(idx) >= N_MIN_PROBEN:                                             # nur die VORDERSTE Modellflaeche vergleichen (Rueckseiten/verdeckte Proben raus)
            _s, zb, zel, _z3 = zpuffer(ui, vi, z, dm.shape); ok &= z <= zb.ravel()[zel] * (1 + BAND)
        cosw = np.abs(np.einsum("ij,ij->i", N[idx], (C_m[len(G)] - X[idx]) / np.maximum(np.linalg.norm(C_m[len(G)] - X[idx], axis=1), 1e-9)[:, None]))
        ok &= cosw >= COS_MIN; G.append(kamera_guete(d[ok], z[ok], rng))
    kap = np.array([g["kappa"] for g in G if g.get("kappa") is not None])
    kap_med = float(np.median(kap)) if len(kap) else 0.0
    gut = np.zeros(len(kameras), bool)
    for i, g in enumerate(G):
        if g.get("kappa") is None: g["grund"] = "zu wenig Proben im Bild/mit Tiefe"; continue
        se = math.sqrt(max(g["b"] * (1 - g["b"]), 1.0 / g["n"]) / g["n"])
        if g["a"] - g["b"] <= K_SE * se: g["grund"] = "Tiefe passt nicht besser als Zufall (Pose/Karte falsch)"
        elif kap_med < MEHRHEIT: g["grund"] = f"Median-kappa aller Kameras {kap_med:.3f} < {MEHRHEIT}: Modell/Ausrichtung passt nicht zu den Karten"
        elif g["kappa"] < MEHRHEIT * kap_med: g["grund"] = f"Uebereinstimmung ueber Zufall kappa {g['kappa']} < {MEHRHEIT} x Median {kap_med:.3f}"
        else: gut[i] = True
    n_gr = len(set(grp[gut].tolist()))
    # Durchgang 2: Zaehlung je Probe (Gruppen) fuer jede Marge-Variante + Fehlvolumen-Punkte
    V = {f"x{f:g}": f for f in faktoren}; V["marge_fusion"] = None
    nF = {v: np.zeros(len(X), np.int32) for v in V}; nQ = {v: np.zeros(len(X), np.int32) for v in V}
    fF = {v: np.zeros(len(X), bool) for v in V}; fQ = {v: np.zeros(len(X), bool) for v in V}
    proK = {}                                                                   # Kamera -> Proben, durch die sie hindurchsieht (Bildwahl; duenn)
    fehl_P, fehl_g, fehl_i = [], [], []
    bb0, bb1 = X.min(0) if len(X) else np.zeros(3), X.max(0) if len(X) else np.zeros(3); rand_u = UMFELD * float(np.linalg.norm(bb1 - bb0))
    order = [i for i in np.argsort(grp, kind="stable") if gut[i]]; g_alt = None
    def gruppe_fertig():
        for v in V: nF[v] += fF[v]; nQ[v] += fQ[v]; fF[v][:] = False; fQ[v][:] = False
    for i in order:
        k = kameras[i]
        if g_alt is not None and grp[i] != g_alt: gruppe_fertig()
        g_alt = grp[i]; dm = k["laden"]()
        if dm is None: continue
        tmin = mink(dm); idx, z, ui, vi = proj(k, dm); d = dm[vi, ui]; dn = tmin[vi, ui]
        vorne = vorderste(ui, vi, z, dm.shape)
        for v, f in V.items():
            m = G[i]["marge"] * f if f is not None else MARGE_MIN
            q = vorne & (d > 0) & (np.abs(d - z) <= m * z); fr = vorne & (d > 0) & (dn > (1 + m) * z)
            fQ[v][idx[q]] = True; fF[v][idx[fr]] = True
            if f == 1.0 and fr.any(): proK[i] = idx[fr].astype(np.int32)
        fehl_P_, _ = fehlpunkte(k, dm, idx, z, ui, vi, G[i]["marge"])
        if len(fehl_P_):
            Pm = zu_m(fehl_P_); inn = np.all((Pm > bb0 - rand_u) & (Pm < bb1 + rand_u), axis=1)
            fehl_P.append(Pm[inn]); fehl_g.append(np.full(int(inn.sum()), grp[i])); fehl_i.append(np.full(int(inn.sum()), i))
    if g_alt is not None: gruppe_fertig()
    cat = lambda L_, leer: np.concatenate(L_) if L_ else leer
    return dict(X=X, N=N, zid=zid, abstand=abstand, nF=nF, nQ=nQ, G=G, gut=gut, grp=grp, n_gruppen=n_gr, kap_med=kap_med, proK=proK, d_med=d_med, C_m=C_m,
                fehl_P=cat(fehl_P, np.zeros((0, 3))), fehl_g=cat(fehl_g, np.zeros(0, np.int64)), fehl_i=cat(fehl_i, np.zeros(0, np.int64)))


def vorderste(ui, vi, z, form):
    """Zaehlt nur die VORDERSTE Modellflaeche je Kamera (gleicher Proben-Tiefenpuffer wie die Kameraguete in Durchgang 1). 26.11.2026, Befund Schwabentor
    1122zl (25 rote Meldungen am Foto geprueft, /media/oem/rcdaten/tmp/freiraum_rot/): verdeckte Innen-/Rueckseiten (Innendecke des hohlen Turms z 36,5 nur 7 %
    vorderste Sichten, Innenwand der Flanke, Unterseite der Bodenplatte) wurden 'durchschaut', weil die Karte dort die Vorderflaeche oder Rauschen zeigt - sie sagen
    ueber ihren eigenen Ort nichts. Wenige Proben im Bild (< N_MIN_PROBEN): kein Puffer, alle zaehlen (wie Durchgang 1). Test 10 in tests/test_freiraum_tor.py.
    VERWORFEN am selben Tag (gemessen, s. Doku/projekt): Marge / |cos| (streifender Blick) und Modellkanten-Ausschluss je Zelle - beide loeschten ECHTE Fehler
    (Flanke f02 0,36 m zu weit aussen, Durchfahrt-Gewoelbe) bzw. die rote Probe des Tests (Erker 0,5 m)."""
    if len(z) < N_MIN_PROBEN: return np.ones(len(z), bool)
    _s, zb, zel, _zb3 = zpuffer(ui, vi, z, form); return z <= zb.ravel()[zel] * (1 + BAND)


def zpuffer(ui, vi, z, form, n_ziel=4):
    """Proben-Tiefenpuffer: Zellen so gross, dass im Mittel >= n_ziel Proben hineinfallen (aus der Probendichte dieser Kamera). -> (Zellkante px, zb (gh, gw) min z,
    Zelle je Probe, zb3 = Minimum im 3x3-Zellfenster (Kantenschutz: am Bauteilrand liegt die Modellflaeche oft in der Nachbarzelle))."""
    h, w = form; dichte = len(z) / float(h * w)
    sch = int(max(2, math.ceil(math.sqrt(n_ziel / max(dichte, 1e-9))))); gh, gw = h // sch + 1, w // sch + 1
    zel = (vi // sch) * gw + (ui // sch); zb = np.full(gh * gw, np.inf); np.minimum.at(zb, zel, z); zb = zb.reshape(gh, gw)
    p = np.pad(zb, 1, constant_values=np.inf); zb3 = zb.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): np.minimum(zb3, p[1 + dy:1 + dy + gh, 1 + dx:1 + dx + gw], out=zb3)
    return sch, zb, zel, zb3


def fehlpunkte(k, dm, idx, z, ui, vi, marge):
    """Tiefenpixel VOR jeder Modellflaeche (d < (1 - marge) x naechste Modelltiefe im 3x3-Zellfenster des Proben-Tiefenpuffers), Pixelraster halbe Zellkante.
    -> Punkte im COLMAP-Rahmen."""
    if len(idx) < N_MIN_PROBEN: return np.zeros((0, 3)), None
    h, w = dm.shape; sch, _zb, _zel, zb3 = zpuffer(ui, vi, z, dm.shape); st = max(1, sch // 2)
    py, px = np.mgrid[0:h:st, 0:w:st]; d = dm[py, px]; zm = zb3[py // sch, px // sch]
    vor = np.isfinite(zm) & (d > 0) & (d < (1 - marge) * zm)
    if not vor.any(): return np.zeros((0, 3)), None
    fx, fy, cx, cy = k["K"]; sx = w / k["W"]; sy = h / k["H"]; u = px[vor] / sx; v = py[vor] / sy; dd = d[vor]
    Pc = np.stack([(u - cx) / fx * dd, (v - cy) / fy * dd, dd], 1); return (Pc - k["t"]) @ k["R"], vor       # Kamera -> Welt: R^T (P - t)


def _labels(keys):
    """Zusammenhang (26er-Nachbarschaft) ganzzahliger Gitterschluessel -> Komponenten-ID je Schluessel."""
    from scipy import ndimage
    if not len(keys): return np.zeros(0, np.int64)
    lo = keys.min(0); sh = keys.max(0) - lo + 1; g = np.zeros(tuple(sh), bool); g[tuple((keys - lo).T)] = True
    lab, _ = ndimage.label(g, structure=np.ones((3, 3, 3))); return lab[tuple((keys - lo).T)]


def urteilen(M, zonen, L):
    """Zaehlung -> Urteil je Zone + ohne_zone-Bloecke. Grenzen aus den Daten (Grundrate p0, Standardfehler). -> dict."""
    out = {}
    for v in M["nF"]:
        nF, nQ = M["nF"][v], M["nQ"][v]; beob = (nF + nQ) > 0; dur = beob & (nF >= MIN_GRUPPEN) & (nF >= VERH * nQ)
        nb = int(beob.sum()); p0 = float(dur.sum()) / nb if nb else 0.0
        def rot_wenn(k, n, ks=K_SE):
            if n == 0: return False, None
            se = math.sqrt(max(p0, 1.0 / n) * (1 - p0) / n); gr = max(p0 + ks * se, 2 * p0); return k / n > gr, gr
        # Bloecke je Zone getrennt (Schluessel = Zone + Raumblock): ein Block gehoert genau einer Zone oder keiner (-1)
        bk = np.c_[M["zid"].astype(np.int64), np.floor(M["X"] / L).astype(np.int64)]; ub, inv = np.unique(bk, axis=0, return_inverse=True); inv = inv.ravel()
        b_n = np.bincount(inv, weights=beob, minlength=len(ub)); b_k = np.bincount(inv, weights=dur, minlength=len(ub))
        # 05.12.2026 FAMILIENKORREKTUR (Befund TOR89, Lauf auto12050603: an der unveraenderten Wand y~9,5 wechselten 1-Block-Meldungen mit 6-9 %
        # Durchschau bei Grundrate 2,2 % von Lauf zu Lauf; Beleg tools/versuche/tor89_freiraum_seeds.py, Test tests/test_freiraum_bloecke_familie.py):
        # jeder beobachtete Block ist ein eigener Test - ~1000 Bloecke x K_SE 3 einzeln = mehrere Zufallstreffer je Lauf an wechselnden Stellen.
        # Blocktest daher mit Familienkorrektur (gleiche Fehlerrate je LAUF wie K_SE fuer einen Test; Bonferroni wie rueckprojektion.k_familie 30.11.)
        # und EXAKTEM Binomialschwanz statt Normalnaeherung (bei ~100 Proben und p0 2 % ist der Schwanz schwerer: Normal + Bonferroni liess in der
        # Synthetik noch in 5 von 20 Nullwaenden einen Zufallsblock 10/107 durch). Zonentest (eine Zahl je Zone) unveraendert K_SE.
        # GRENZE (gemessen 05.12., Beleg Doku/projekt/kanten-messen/beleg_tor88_tor89_1205.json): auf echten Daten 13 -> 6-9 Meldungen, das Flackern selbst
        # bleibt (schwaches flaechiges Signal Wand y~9,5, 6-11 % je Block kippt an jeder Schwelle) - naechster Schritt Flaechentest je Wand ohne Zone.
        from statistics import NormalDist
        m_b = max(1, int((b_n > 0).sum())); a_b = (1.0 - NormalDist().cdf(K_SE)) / m_b   # einseitig: Block ROT nur bei ZU VIEL Durchschau
        try:
            from scipy.stats import binom as _bi
            b_rot = np.array([b_n[j] > 0 and b_k[j] / b_n[j] > 2 * p0 and _bi.sf(int(b_k[j]) - 1, int(b_n[j]), max(p0, 1e-9)) < a_b for j in range(len(ub))], bool)
        except ImportError:   # ohne scipy: Normalnaeherung mit Bonferroni-k (weniger streng, s. oben)
            print("  HINWEIS freiraum_tor: scipy fehlt - Blocktest mit Normalnaeherung statt exaktem Binomialschwanz", file=sys.stderr, flush=True)
            k_b = NormalDist().inv_cdf(1.0 - a_b); b_rot = np.array([rot_wenn(b_k[j], b_n[j], k_b)[0] for j in range(len(ub))], bool)
        zb = ub[:, 0]
        Z = {}
        for i, (nm, _g) in enumerate(zonen):
            s = M["zid"] == i; n = int((beob & s).sum()); k = int((dur & s).sum()); r_, gr = rot_wenn(k, n)
            rb = [j for j in np.where(b_rot)[0] if zb[j] == i]
            gmax = int(nF[dur & s].max()) if k else 0
            Z[nm] = dict(proben=int(s.sum()), beobachtet=n, durchschaut=k, anteil=round(k / n, 4) if n else None, grenze=None if gr is None else round(gr, 4),
                         flaeche_durchschaut_m2=round(k * M["abstand"] ** 2, 3), gruppen_max=gmax, rote_bloecke=len(rb),
                         urteil="KEIN BLICK" if n == 0 else "ROT" if (r_ or rb) else "gruen")
        # ohne Zone: rote Bloecke, zusammenhaengend vereint
        oz = np.where(b_rot & (zb == -1))[0]; ohne = []
        if len(oz):
            lab = _labels(ub[oz, 1:])
            for c in np.unique(lab):
                jj = oz[lab == c]; s = np.isin(inv, jj); n = int((beob & s).sum()); k = int((dur & s).sum())
                ctr = M["X"][dur & s].mean(0) if k else (ub[jj, 1:].mean(0) + 0.5) * L
                ohne.append(dict(name="ohne_zone@x%.1fy%.1fz%.1f" % tuple(ctr), bloecke=len(jj), beobachtet=n, durchschaut=k, anteil=round(k / n, 4) if n else None,
                                 flaeche_durchschaut_m2=round(k * M["abstand"] ** 2, 3), gruppen_max=int(nF[dur & s].max()) if k else 0, mitte=[round(float(x), 2) for x in ctr],
                                 naechste_zone=naechste_zone(ctr, zonen), urteil="ROT", _sel=s))
        out[v] = dict(p0=round(p0, 5), beobachtet=nb, durchschaut=int(dur.sum()), zonen=Z, ohne_zone=ohne, _dur=dur)
    return out


def naechste_zone(p, zonen):
    best, bn = None, np.inf
    for nm, g in zonen:
        if g.get("art") == "rund": c = np.array([g["achse"][0], g["achse"][1], 0.5 * (g["z0"] + g["z1"])])
        else:
            o, d, n = (np.asarray(g[k], float) for k in ("o", "d", "n")); uc = 0.5 * (g["u0"] + g["u1"]); wc = 0.5 * (g["w0"] + g["w1"])
            c = np.r_[o + uc * d + wc * n, 0.5 * (g["z0"] + g["z1"])]
        dd = float(np.linalg.norm(np.asarray(p) - c))
        if dd < bn: best, bn = nm, dd
    return None if best is None else dict(zone=best, abstand_m=round(bn, 2))


def fehlvolumen(M, zonen):
    """Fehlpunkte -> Voxel (Kante 4 x Probenabstand) mit >= MIN_GRUPPEN Gruppen -> zusammenhaengende Komponenten (Meldung)."""
    P, g = M["fehl_P"], M["fehl_g"]; vx = 4 * M["abstand"]
    if len(P):                                                                   # Boden (Pflaster) unter dem Modellfuss zaehlt nicht: erste Voxelschicht ueber dem Modellfuss weg
        k_ = P[:, 2] > M["X"][:, 2].min() + vx; P, g = P[k_], g[k_]; M = dict(M, fehl_i=M["fehl_i"][k_])
    if not len(P): return []
    key = np.floor(P / vx).astype(np.int64); uk, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
    paar = np.unique(np.c_[inv, g], axis=0); ng = np.bincount(paar[:, 0], minlength=len(uk)); ok = np.where(ng >= MIN_GRUPPEN)[0]
    if not len(ok): return []
    lab = _labels(uk[ok]); out = []
    for c in np.unique(lab):
        jj = ok[lab == c]
        if len(jj) < 2: continue
        s = np.isin(inv, jj); Q = P[s]; lo, hi = Q.min(0), Q.max(0); ctr = Q.mean(0)
        ki = M["fehl_i"][s]; kam_ = int(np.bincount(ki).argmax()) if len(ki) else None
        out.append(dict(mitte=[round(float(x), 2) for x in ctr], kasten=[[round(float(x), 2) for x in lo], [round(float(x), 2) for x in hi]], voxel=int(len(jj)),
                        voxel_m=round(vx, 3), gruppen=int(ng[jj].max()), punkte=int(s.sum()), naechste_zone=naechste_zone(ctr, zonen), _P=Q, _kam=kam_))
    out.sort(key=lambda e: -e["voxel"]); return out


# ---------------------------------------------------------------- Bild
def bild(kam, ausr, Xm, farbe, pfad, titel):
    """Proben Xm (Modellrahmen) im Foto der Kamera markieren (Farben BGR je Probe); ohne Foto auf der Tiefenkarte. -> Pfad oder None."""
    import cv2
    s, Ra, ta = ausr if ausr is not None else (1.0, np.eye(3), np.zeros(3)); Xc = s * (Xm @ Ra.T) + ta
    im = cv2.imread(kam.get("bild") or "") if kam.get("bild") else None
    if im is None:
        dm = kam["laden"](); dm = dm if dm is not None else np.zeros((kam["H"], kam["W"]), np.float32); v = dm[dm > 0]
        g = np.clip(255 * (dm - (v.min() if len(v) else 0)) / max(1e-9, (np.ptp(v) if len(v) else 1)), 0, 255).astype(np.uint8)
        im = cv2.cvtColor(cv2.resize(g, (kam["W"], kam["H"]), interpolation=cv2.INTER_NEAREST), cv2.COLOR_GRAY2BGR)
    sk = im.shape[1] / kam["W"]; Q = Xc @ kam["R"].T + kam["t"]; ok = Q[:, 2] > 1e-6; fx, fy, cx, cy = kam["K"]
    u = (fx * Q[ok, 0] / Q[ok, 2] + cx) * sk; v = (fy * Q[ok, 1] / Q[ok, 2] + cy) * sk; F = np.asarray(farbe)[ok]; r = max(1, int(round(im.shape[1] / 400)))
    for uu, vv, ff in zip(u.astype(int), v.astype(int), F):
        if 0 <= uu < im.shape[1] and 0 <= vv < im.shape[0]: cv2.circle(im, (int(uu), int(vv)), r, tuple(int(c) for c in ff), -1)
    if len(u):
        m = (u >= 0) & (u < im.shape[1]) & (v >= 0) & (v < im.shape[0])
        if m.any(): cv2.rectangle(im, (int(u[m].min()) - 4, int(v[m].min()) - 4), (int(u[m].max()) + 4, int(v[m].max()) + 4), (0, 255, 255), max(1, r))
    sc = min(1.0, 1400.0 / im.shape[1]); im = cv2.resize(im, None, fx=sc, fy=sc) if sc < 1 else im
    cv2.putText(im, titel[:110], (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4); cv2.putText(im, titel[:110], (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 1)
    cv2.imwrite(pfad, im, [cv2.IMWRITE_JPEG_QUALITY, 85]); return pfad


def beste_kamera(M, sel, kameras):
    """Kamera, die die meisten durchschauten Proben der Auswahl sieht (sonst die gute Kamera mit den meisten Proben ueberhaupt)."""
    if M["proK"] and sel.any():
        c = {i: int(sel[ix].sum()) for i, ix in M["proK"].items()}; i = max(c, key=c.get)
        if c[i] > 0: return int(i)
    gi = [i for i in range(len(kameras)) if M["gut"][i]]
    return max(gi, key=lambda i: M["G"][i].get("n", 0)) if gi else None


# ---------------------------------------------------------------- Bericht
UNABH = ("Tiefenkarten der dichten Rekonstruktion (PatchMatch) aus DENSELBEN Fotos. Bauteile, deren Mass aus der dichten Wolke stammt (Wolkenrest, Hoehenfeld, "
         "Netzrelief), werden gegen nahe verwandte Daten geprueft: gruen ist dort schwaches Zeugnis, rot bleibt gueltig. Bauteile aus Fotokanten/Sweep: unabhaengig. "
         "Die Marge liest das Modell (Abweichung Karte - Modell) -> Gegenprobe 'tauschtest' (Marge x2, nur Fusionstoleranz).")


def bewerten(M, zonen, kameras, ausr=None, aus_dir=None, L=None, herl=None, bilder=True, log=print):
    """Messung -> Bericht (dict) + Bilder. Hauptvariante 'x1', Gegenproben 'x2' und 'marge_fusion' (Tauschtest-Block)."""
    import tauschtest as TT
    L = L if L is not None else max(BLOCK_M, 4 * M["abstand"])
    gut_n = int(M["gut"].sum()); aus = [dict(kamera=kameras[i]["name"], **{k: v for k, v in M["G"][i].items() if k in ("n", "a", "b", "kappa", "verdeckt", "grund")})
                                        for i in range(len(kameras)) if not M["gut"][i]]
    marg = [M["G"][i]["marge"] for i in range(len(kameras)) if M["gut"][i]]
    B = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), quelle="tools/freiraum_tor.py", kameras=len(kameras), kameras_gut=gut_n, gruppen_gut=M["n_gruppen"],
             kappa_median=round(M["kap_med"], 4), verdeckt_median=(lambda v_: round(float(np.median(v_)), 4) if v_ else None)([g["verdeckt"] for g in M["G"] if g.get("verdeckt") is not None]),
             probenabstand_m=round(M["abstand"], 4), blockkante_m=round(L, 3), proben=int(len(M["X"])),
             marge_median=round(float(np.median(marg)), 5) if marg else None, marge_p90=round(float(np.percentile(marg, 90)), 5) if marg else None,
             ausgeschlossen=aus[:40], ausgeschlossen_n=len(aus), unabhaengigkeit=UNABH, schwellen_herleitung=[h for h in [herl] if h] + [
                 dict(name="marge_k", wert=None if not marg else round(float(np.median(marg)), 5), fallback=MARGE_MIN, annahme=not marg,
                      quelle="K_SIG x 1,4826 MAD von d/z-1 je Kamera (+|Versatz|), min. MARGE_MIN" if marg else f"ANNAHME: feste Zahl {MARGE_MIN} (keine gute Kamera)")],
             rot=[], zonen={}, ohne_zone=[], fehlvolumen=[], bilder={}, tauschtest={})
    if M["n_gruppen"] < MIN_GRUPPEN:
        B.update(urteil="KEIN URTEIL", kein_urteil=f"nur {M['n_gruppen']} gute Kameragruppen (< {MIN_GRUPPEN}) von {len(kameras)} Kameras - Posen/Ausrichtung/Tiefenkarten passen nicht zum Modell")
        return B
    U = urteilen(M, zonen, L); H = U["x1"]; B.update(p0=H["p0"], beobachtet=H["beobachtet"], durchschaut=H["durchschaut"])
    for nm, e in H["zonen"].items():
        B["zonen"][nm] = e
        if e["urteil"] == "ROT":
            B["rot"].append(f"{nm}: {e['anteil']:.0%} der gesehenen Flaeche durchschaut ({e['flaeche_durchschaut_m2']} m2, bis {e['gruppen_max']} Kameragruppen, "
                            f"Grenze {e['grenze']:.0%}, rote Bloecke {e['rote_bloecke']})")
    for e in H["ohne_zone"]:
        B["ohne_zone"].append({k: v for k, v in e.items() if not k.startswith("_")})
        B["rot"].append(f"{e['name']}: Modellvolumen ohne Bauteilzone im Freiraum ({e['anteil']:.0%} durchschaut, {e['flaeche_durchschaut_m2']} m2, bis {e['gruppen_max']} "
                        f"Kameragruppen, naechste Zone {(e['naechste_zone'] or {}).get('zone')})")
    # Tauschtest: Anteil je Zone unter getauschter Marge (prueft_primaer: die Marge liest das Modell)
    for nm, e in H["zonen"].items():
        if e["anteil"] is None: continue
        alt = {v: U[v]["zonen"][nm] for v in U if v != "x1"}
        if e["urteil"] != "ROT" and not any(a["urteil"] == "ROT" for a in alt.values()): continue
        se = math.sqrt(max(H["p0"], 1.0 / e["beobachtet"]) * (1 - H["p0"]) / e["beobachtet"]); tol = max(K_SE * se, 0.5 * abs(e["anteil"] - H["p0"]))
        B["tauschtest"][f"{nm}:anteil"] = TT.gegenprobe("freiraum_tor", f"{nm}:anteil", e["anteil"], {
            ("marge_doppelt" if v == "x2" else v): dict(wert=a["anteil"], prueft_primaer=True, art="schwelle") for v, a in alt.items()}, tol_min=tol, k=0.0, einheit="",
            quelle_tol=f"max({K_SE:g} x Standardfehler bei p0, halber Abstand zu p0)")
    FV = fehlvolumen(M, zonen); B["fehlvolumen"] = [{k: v for k, v in e.items() if not k.startswith("_")} for e in FV]
    B["urteil"] = "ROT" if B["rot"] else "gruen"
    if bilder and aus_dir:
        dur = H["_dur"]
        ziele = [(nm, M["zid"] == i) for i, (nm, _) in enumerate(zonen) if H["zonen"][nm]["urteil"] == "ROT"] + [(e["name"], e["_sel"]) for e in H["ohne_zone"]]
        for nm, sel in ziele[:16]:
            try:
                i = beste_kamera(M, sel & dur, kameras)
                if i is None: continue
                Xs = M["X"][sel]; fb = np.where(dur[sel][:, None], [[0, 0, 255]], [[0, 200, 0]])
                p = bild(kameras[i], ausr, Xs, fb, os.path.join(aus_dir, f"freiraum_{_datei(nm)}.jpg"), f"{nm}: rot = Kamera sieht hindurch, gruen = bestaetigt ({kameras[i]['name'][-28:]})")
                if p: B["bilder"][nm] = p
            except Exception as ex: log(f"  Bild {nm} nicht erstellt: {type(ex).__name__} {ex}")
        for j, e in enumerate(FV[:6]):
            try:
                i = e["_kam"] if e.get("_kam") is not None else beste_kamera(M, np.zeros(len(M["X"]), bool), kameras)
                if i is None: continue
                p = bild(kameras[i], ausr, e["_P"], np.tile([[255, 128, 0]], (len(e["_P"]), 1)), os.path.join(aus_dir, f"freiraum_fehl_{j}.jpg"),
                         f"fehlendes Volumen {j} bei {e['mitte']} (blau), naechste Zone {(e['naechste_zone'] or {}).get('zone')} - nur Meldung")
                if p: B["bilder"][f"fehl_{j}"] = p; B["fehlvolumen"][j]["bild"] = p
            except Exception as ex: log(f"  Bild fehl_{j} nicht erstellt: {type(ex).__name__} {ex}")
    return B


def _datei(nm):
    return "".join(c if c.isalnum() or c in "_-." else "_" for c in nm)


def zonen_laden(od, daten):
    """Zonen wie stufigkeit_tor: neben_details (bestand_tor.zonen_einfrieren), Geometrie aus bestand.json hat Vorrang (eingefroren)."""
    import bestand_tor as BT
    Z = BT.zonen_einfrieren(od, daten, 8) if os.path.exists(os.path.join(od, "audit", "neben_details.json")) else {}
    try:
        for z, e in (json.load(open(os.path.join(od, "bestand", "bestand.json"))).get("zonen") or {}).items():
            if e.get("geo"): Z.setdefault(z, {})["geo"] = e["geo"]
    except Exception: pass
    return [(z, e["geo"]) for z, e in Z.items() if e.get("geo")]


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--daten"); ap.add_argument("--stl"); ap.add_argument("--dicht"); ap.add_argument("--ausrichtung")
    ap.add_argument("--aus"); ap.add_argument("--ohne_bilder", action="store_true"); a = ap.parse_args(argv); t0 = time.time()
    op = os.path.abspath(a.objekt); od = os.path.dirname(op); obj = json.load(open(op)); name = os.path.basename(od)
    daten = a.daten or os.path.join("/media/oem/scan/rc-park_daten", name); dicht = a.dicht or os.path.join(daten, "pipe", "dicht")
    ausr_p = a.ausrichtung or os.path.join(od, "messprotokoll", f"SFM-AUSRICHTUNG-{name}.json"); aus = a.aus or os.path.join(od, "audit", "freiraum_tor.json")
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True)
    stl = a.stl or os.path.join(R0, obj.get("stl") or f"modelle/stl/{name}_1-87.stl")
    fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0
    fehlt = [p for p in (stl, ausr_p, os.path.join(dicht, "sparse", "images.bin")) if not os.path.exists(p)]
    if fehlt:
        B = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), quelle="tools/freiraum_tor.py", urteil="KEIN URTEIL", kein_urteil=f"fehlt: {fehlt}", rot=[], tauschtest={})
        json.dump(B, open(aus, "w"), indent=1, ensure_ascii=False); print(f"FREIRAUM KEIN URTEIL: fehlt {fehlt}"); return RC_KEIN
    import neben_details as ND
    T = ND.stl_laden(stl, fk); ausr = ausrichtung_lesen(ausr_p); zonen = zonen_laden(od, daten); kam = kameras_aus_dicht(dicht)
    M = messen(T, zonen, kam, ausr=ausr); L, herl = blockkante(zonen, M["abstand"])
    B = bewerten(M, zonen, kam, ausr=ausr, aus_dir=os.path.dirname(os.path.abspath(aus)), L=L, herl=herl, bilder=not a.ohne_bilder)
    B.update(stl=stl, dicht=dicht, ausrichtung=ausr_p, sekunden=round(time.time() - t0))
    json.dump(B, open(aus, "w"), indent=1, ensure_ascii=False)
    print(f"FREIRAUM je Bauteil: {B.get('kameras_gut')}/{B.get('kameras')} Kameras gut ({B.get('gruppen_gut')} Gruppen), Marge Median {B.get('marge_median')}, p0 {B.get('p0')}, "
          f"{len(B.get('zonen') or {})} Zonen, fehlendes Volumen {len(B.get('fehlvolumen') or [])} Stellen ({B['sekunden']} s)")
    for nm, e in (B.get("zonen") or {}).items(): print(f"  {nm:28s} {e['urteil']:10s} Anteil {e['anteil']} (Grenze {e['grenze']}), {e['beobachtet']} Proben gesehen")
    for e in B.get("fehlvolumen") or []: print(f"  FEHLENDES VOLUMEN (Meldung): bei {e['mitte']}, {e['voxel']} Voxel, {e['gruppen']} Gruppen, naechste Zone {(e['naechste_zone'] or {}).get('zone')}")
    if B["urteil"] == "KEIN URTEIL": print("FREIRAUM KEIN URTEIL: " + B["kein_urteil"]); print("->", aus); return RC_KEIN
    for r in B["rot"]: print("FREIRAUM ROT: " + r, flush=True)
    print("->", aus); return RC_ROT if B["rot"] else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
