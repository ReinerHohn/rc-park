#!/usr/bin/env python3
# 22.11.2026 KREISFALL (Kantenstufe suchte nur +-0,5 m um das VORMODELL): --vorn V = Suchraum asymmetrisch -V .. +band (Meter senkrecht zur getroffenen Flaeche, je Pixel
#   mit 1/max(|cos|, 0.5) auf den Strahl umgerechnet; ausserhalb +-band Schritt --schritt_vorn, Standard 0,02) -> Vorbauten/Vordach/Traufe bis V vor der Flaeche;
#   --huelle: Strahlen, die die Flaeche verfehlen, suchen die ersten V+band m in der um V vergroesserten Huellbox (Traufe/Vordach vor dem Himmel);
#   --geraet cpu (Waechter-Test ohne GPU). Ohne --vorn/--huelle: alter Weg bitgleich (ebenen_bauplan).
# 24.11.2026 TRAUFZONE: --ziel_flaeche STL [--ziel_skala k] = Blickziel (--ziel_auto) aus dieser Flaeche statt aus --flaeche (kantenstufe.py: zweiter Lauf um die
#   Traufschuerze ueber der Wandoberkante, Referenzen/Nachbarn wie im ersten Lauf). Ohne die Option bitgleich.
# 25.11.2026 NACHBARWAHL (Galerie 1122zd): --nb_seite c = Nachbar nur VOR der Flaeche am Blickziel (Seite der Referenz, cos Blick-Normale >= c); --nb_geo W = Nachbarn nach
#   Blickgeometrie (Abstand zum Blickziel 0,5-2 x, Schnittwinkel 3-40 Grad, nahe W zuerst) statt "weitester zuerst". Ohne beide Optionen bitgleich.
# 25.11.2026 SICHT JE BILDSTELLE: --sicht NPZ (tools/ebene_sicht.py speichern) = je Kamera und Ebenenzelle 'sieht die Ebene'; Referenzpixel nur dort (keine Scheinkanten durch einen
#   Fremdverdecker). --sicht_nachbarn zusaetzlich: Nachbarstimmen nur wo sehend + Nachbarn ergaenzen bis NB sehende (Test: mehrdeutiger, daher nicht Standard).
#   Ohne die Optionen bitgleich (Befund 1122ze f00_vb0: Nachbarhaus vor dem rechten Drittel; Strassen-Referenzen lieferten dort 0-5 % ihrer Punkte auf der Ebene).
# 03.12.2026 REPRODUZIERBAR (Befund TOR50, test_ebene_sicht S2 rot/gruen im Wechsel): Pixelstichprobe ueber --maxpx mit Seed aus dem Fotonamen statt torch.randperm
#   ohne Seed -> gleicher Aufruf = bitgleiche Punkte (CPU); alt und --sicht ziehen je Referenz dieselbe Stichprobe. Betrifft Kantenstufe/Traufzone (maxpx 40000), Ebenen-Bauplan.
# Variante von kanten_tiefe_sweep.py (12.11.): --ref_namen, --dziel (Tiefenband um Ziel), --flaeche STL --band m (Sweep je Pixel nur +-band um die Modellflaeche = keine Mehrdeutigkeit durch parallele Rippenkanten), --ziel, --nbdist, --eind. Ausgabe wie Original; Weiterverarbeitung: kanten_features.py --farbe stabil --sweep
"""Kanten-Tiefen-Sweep (GPU): fuer jedes starke Kantenpixel eines Referenzfotos (Stabilitaetskarte) die Tiefe entlang des Strahls durchsweepen;
je Tiefe zaehlen, in wie vielen Nachbarfotos an der Projektion wieder eine stabile Kante steht; Peak = 3D-Kantenpunkt. Keine Linienpaare, keine Wolke noetig.
Aufruf: kanten_tiefe_sweep.py KAM.json STABILDIR OUT.npz [--refs 40] [--nb 12] [--vmin 0.6] [--hit 0.4] [--smin 0.7] [--dmin 4] [--dmax 90] [--maxpx 40000] [--box WOLKE.npy] [--exclude ANDERER.npz] [--ref_namen a.jpg,b.jpg --diag OUT.png] [--basis_ziel 6 --basis_max 25 --tolpx 1] [--basis_rel 0.4 | --dz 0.05  --box WOLKENKANTEN.npy]"""
import sys, os, json, time, zlib, numpy as np, cv2, torch, torch.nn.functional as Fn
def opt(n, d, t=float): return t(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d
NREF = opt("--refs", 40, int); NB = opt("--nb", 12, int); VMIN = opt("--vmin", 0.6); HIT = opt("--hit", 0.4); SMIN = opt("--smin", 0.7); DMIN = opt("--dmin", 4.0); DMAX = opt("--dmax", 90.0); BZ = opt("--basis_ziel", 6.0); BMAX = opt("--basis_max", 25.0); TOLPX = opt("--tolpx", 1, int); BREL = opt("--basis_rel", 0.0); DZ = opt("--dz", 0.0); MAXPX = opt("--maxpx", 40000, int)
dev = opt("--geraet", "cuda", str); KAM = json.load(open(sys.argv[1])); sd = sys.argv[2]; fs = [f for f in sorted(KAM) if os.path.exists(os.path.join(sd, os.path.splitext(f)[0] + ".png"))]; J = len(fs); t0 = time.time()
V = []; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import karten_cache as KC_   # 10.12.2026 M2: Lese-Cache, nur wenn der Aufrufer ihn im Prozess einschaltet (sonst = cv2.imread)
for f in fs:
    v = KC_.lesen(os.path.join(sd, os.path.splitext(f)[0] + ".png"), 0); V.append(v)
# 29.11.2026 STOERMASKE (Fehlerklasse Laub/Menschen/Fahrzeuge vor dem Bauteil, Befund fenster_f01): Stabilkarte in der Maske = 0 -> dort weder Referenzkante
# noch Nachbarstimme (kein Kantenbeleg aus Laub). Rohmasken RCPARK_STOERMASKE_ROH (Kettenstufe 'stoermaske'); RCPARK_STOERMASKE=aus oder ohne Ordner = alter Weg bitgleich.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import stoer_sicht as SS_
SMB_ = SS_.karten_maskieren(V, fs, SS_.roh_ordner()); SS_.bericht_schreiben(sys.argv[3] + ".stoermaske.json", SMB_)
if SMB_["ordner"]: print(f"STOERMASKE: {SMB_['maskiert']} von {J} Stabilkarten maskiert, {len(SMB_['fehlt'])} OHNE Maske" + (f" (z. B. {', '.join(SMB_['fehlt'][:3])})" if SMB_["fehlt"] else ""), flush=True)
elif SMB_["modus"] == "an": print("STOERMASKE: kein Maskenordner (RCPARK_STOERMASKE_ROH) - Stabilkarten UNMASKIERT", flush=True)
V = [torch.from_numpy(v).to(dev) for v in V]
HW = [tuple(v.shape) for v in V]; HITM = [Fn.max_pool2d((v >= 255 * HIT).float()[None, None], 2 * TOLPX + 1, 1, TOLPX)[0, 0].to(torch.uint8) for v in V]   # Treffer mit 1 px Toleranz (Hoch-/Querformat gemischt)
print("Fotos", J, "Karten geladen %.0fs" % (time.time() - t0), flush=True)
T = lambda x: torch.tensor(np.array(x), device=dev, dtype=torch.float32)
R = T([KAM[f]["Rn"] for f in fs]); tt = T([KAM[f]["tn"] for f in fs]); C = T([KAM[f]["C"] for f in fs]); FL = T([KAM[f]["f"] for f in fs]); CX = T([KAM[f]["cx"] for f in fs]); CY = T([KAM[f]["cy"] for f in fs]); K1 = T([KAM[f]["params"][3] for f in fs]); SJ = T([HW[i][1] / KAM[f]["W"] for i, f in enumerate(fs)])
def strahl(j, u, v):                                                            # Pixel der Karte -> Weltstrahl (k1 iterativ entzerrt)
    x = (u / SJ[j] - CX[j]) / FL[j]; y = (v / SJ[j] - CY[j]) / FL[j]; xu, yu = x.clone(), y.clone()
    for _ in range(4): f = 1 + K1[j] * (xu * xu + yu * yu); xu = x / f; yu = y / f
    d = torch.stack([xu, yu, torch.ones_like(xu)], 1); d = d / d.norm(dim=1, keepdim=True); return d @ R[j]
def proj(Q, j):
    Xc = Q @ R[j].T + tt[j]; z = Xc[:, 2]; x = Xc[:, 0] / z.clamp(min=0.3); y = Xc[:, 1] / z.clamp(min=0.3); f = 1 + K1[j] * (x * x + y * y); return (FL[j] * x * f + CX[j]) * SJ[j], (FL[j] * y * f + CY[j]) * SJ[j], z
Cn = C.cpu().numpy(); Dn = R[:, 2].cpu().numpy(); rng = np.random.default_rng(0); pool = np.arange(J)
if "--exclude" in sys.argv: pool = np.setdiff1d(pool, np.unique(np.load(opt("--exclude", "", str))["ref"]))   # nur Referenzfotos, die der andere Lauf nicht benutzt hat (unabhaengige Pruefmenge)
refs = rng.choice(pool, min(NREF, len(pool)), replace=False)
if "--ref_prefix" in sys.argv: pool = np.array([i for i in pool if fs[i].startswith(opt("--ref_prefix", "", str))]); refs = rng.choice(pool, min(NREF, len(pool)), replace=False)   # z.B. nur Videoframes als Referenz
if "--ref_namen" in sys.argv: refs = np.array([fs.index(n) for n in opt("--ref_namen", "", str).split(",")])   # gezielte Referenzfotos (Diagnose)
DIAG = opt("--diag", "", str); ds = torch.linspace(DMIN, DMAX, int((DMAX - DMIN) / opt('--schritt', 0.01)), device=dev); out = []
ZENTRUM = np.median(np.load(opt("--box", "", str))[:, :3], 0) if "--box" in sys.argv else None   # Szenenmitte fuer relative Basis
VORN = opt("--vorn", 0.0); NBREL = opt("--nb_rel", 0.0);HUELLE = "--huelle" in sys.argv; NHUELLE = [0]; SK = None
ZAUTO = "--ziel_auto" in sys.argv; MM = None   # 15.11.: allgemein (Gesamtkette): Flaechen-Massstab per --flaeche_skala (Standard 0,087 = Kaufhaus), Blickziel je Referenz aus der Flaeche
if "--flaeche" in sys.argv:
    import trimesh; mm = trimesh.load(opt('--flaeche', '', str)); mm.apply_scale(opt('--flaeche_skala', 0.087)); bxs = np.array([float(v_) for v_ in opt('--box3', '14,3,6,27,12,8.4', str).split(',')]); ct = mm.triangles_center; mm = trimesh.Trimesh(mm.vertices, mm.faces[np.all((ct >= bxs[:3]) & (ct <= bxs[3:]), axis=1)], process=False); MM = mm
MZ = None                                                                       # 24.11.2026 Traufzone (kantenstufe): Blickziel/Nachbarwahl aus einer ANDEREN Flaeche (Messkoerper),
if "--ziel_flaeche" in sys.argv:                                               # gesucht wird um --flaeche (Traufschuerze) - sonst fielen Referenzen weg, deren Bild die schmale Schuerze kaum trifft
    import trimesh; MZ = trimesh.load(opt('--ziel_flaeche', '', str)); MZ.apply_scale(opt('--ziel_skala', 0.087))
SICHT_NB = "--sicht_nachbarn" in sys.argv                                     # 25.11.2026: Nachbarstimmen nur wo sehend - im synthetischen Test (test_ebene_sicht) mehrdeutiger (Pfosten-Doppelkante), daher nur auf Wunsch
SICHT = None                                                                    # 25.11.2026 SICHT JE BILDSTELLE (tools/ebene_sicht.py, Befund 1122ze f00_vb0: Nachbarhaus vor dem rechten Drittel):
if "--sicht" in sys.argv:                                                       # Referenzpixel nur, wo die Referenz die Ebene sieht; Nachbarn zaehlen Treffer UND Sicht nur dort, wo sie sie sehen.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import ebene_sicht as ES_   # Ohne --sicht bitgleich; Kameras ohne Eintrag und Punkte ausserhalb des Rasters = wie bisher.
    M_ = ES_.laden(opt("--sicht", "", str)); kix_ = {n_: i_ for i_, n_ in enumerate(M_["kameras"])}
    SICHT = dict(M=M_, SV=torch.from_numpy(M_["sicht"]).to(dev), k=[kix_.get(f, -1) for f in fs], o=T(M_["o"]), d=T(M_["d"]), u0=M_["u0"], z1=M_["z1"], px=M_["px"])
    print("Sicht je Bildstelle: %d von %d Kameras mit Maske" % (sum(k_ >= 0 for k_ in SICHT["k"]), J), flush=True)
def sicht_t(Q, j):                                                              # bool je Punkt: Kamera j sieht die Ebene an der Zelle von Q (ausserhalb des Rasters / ohne Maske: True)
    kj = SICHT["k"][j]
    if kj < 0: return torch.ones(len(Q), dtype=torch.bool, device=Q.device)
    u_ = (Q[:, :2] - SICHT["o"]) @ SICHT["d"]; c_ = torch.floor((u_ - SICHT["u0"]) / SICHT["px"]).long(); r_ = torch.floor((SICHT["z1"] - Q[:, 2]) / SICHT["px"]).long()
    Hs_, Ws_ = SICHT["SV"].shape[1:]; ein = (r_ >= 0) & (r_ < Hs_) & (c_ >= 0) & (c_ < Ws_)
    return SICHT["SV"][kj][r_.clamp(0, Hs_ - 1), c_.clamp(0, Ws_ - 1)] | ~ein
NBSEITE = opt("--nb_seite", 0.0); NBGEO = opt("--nb_geo", 0.0); ZN = [None]; TREFF = [None]                                 # 25.11.2026 (Galerie 1122zd): Nachbar muss die Flaeche am Blickziel von DERSELBEN Seite sehen wie die Referenz
def blickziel(a, n=24):                                                         # Median der Treffer eines n x n-Strahlengitters mit der Modellflaeche (None = Foto sieht das Modell kaum)
    Hh, Ww = HW[a]; g = torch.stack(torch.meshgrid(torch.linspace(0, Ww - 1, n, device=dev), torch.linspace(0, Hh - 1, n, device=dev), indexing="xy"), -1).reshape(-1, 2)
    mz_ = MZ if MZ is not None else MM; rr = strahl(a, g[:, 0], g[:, 1]).cpu().numpy(); loc, _, it_ = mz_.ray.intersects_location(np.repeat(Cn[a][None], len(rr), 0), rr, multiple_hits=False)
    if len(loc) < 0.05 * n * n: return None
    nf_ = np.asarray(mz_.face_normals)[it_]; nf_ = nf_ * np.sign(np.einsum("ij,ij->i", nf_, Cn[a][None] - loc))[:, None]; nm_ = np.median(nf_, 0)   # Flaechennormale zur Referenz hin
    ZN[0] = nm_ / max(np.linalg.norm(nm_), 1e-9); TREFF[0] = loc; return np.median(loc, 0)
def seite_ok(b, ZP):                                                            # --nb_seite c: Nachbar vor der Flaeche (gleiche Seite wie die Referenz) und Blick zur Normale cos >= c;
    if NBSEITE <= 0 or ZN[0] is None: return True                               # Kameras hinter der Wand (Gegenseite, Durchfahrt) sehen die Front nie - sie stimmten "keine Kante" und druecken den Score
    v_ = Cn[b] - ZP; return float(v_ @ ZN[0]) >= NBSEITE * float(np.linalg.norm(v_))
for a in refs:
    bz, bmax = BZ, BMAX
    if '--dziel' in sys.argv:
        zp_ = np.array([float(v) for v in opt('--ziel', '20,7,7', str).split(',')]); d_ = float(np.linalg.norm(Cn[a] - zp_)); ds = torch.linspace(max(d_ - opt('--dziel', 2.5), 1.0), d_ + opt('--dziel', 2.5), int(2 * opt('--dziel', 2.5) / opt('--schritt', 0.01)), device=dev)
    if BREL > 0 and ZENTRUM is not None: da = float(np.linalg.norm(Cn[a] - ZENTRUM)); bz = BREL * da; bmax = 3 * bz   # Basis ~ Abstand Kamera-Szene (nah: kurz, fern: lang)
    if DZ > 0 and ZENTRUM is not None:                                             # Basis nach Tiefenaufloesung: 1 px Verschiebung = DZ Meter -> b_min = d^2 / (f_px * DZ)
        da = float(np.linalg.norm(Cn[a] - ZENTRUM)); fpx = float(FL[a] * SJ[a]); bmin = da * da / (fpx * DZ); bz = max(1.5, 1.5 * bmin); bmax = min(opt("--basis_max", 25.0), max(6.0, 4 * bmin))
    if ZENTRUM is not None and float(np.linalg.norm(Cn[a] - ZENTRUM)) > opt("--dmax_ref", 1e9): continue        # ferne Referenzfotos liefern nur Rauschen (Test 6254: 10 % < 10 cm)
    ZP = blickziel(a) if ZAUTO else np.array([float(v) for v in opt('--ziel', '20,7,7', str).split(',')])
    if ZP is None: continue
    nbd = opt('--nbdist', 30.0)
    if NBREL > 0:                                                                # 24.11.2026 (1122z f02/Ost): FERNE Referenz (Strassenflucht 70-100 m) fand mit festem --nbdist 80 / --basis_max 25
        dzp = float(np.linalg.norm(ZP - Cn[a])); nbd = max(nbd, NBREL * dzp); bmax = max(bmax, 0.3 * dzp)   # keinen Nachbarn (0 Kandidaten); jetzt mit dem Abstand der Referenz skaliert, nahe Refs unveraendert
    cand = [(-abs(np.linalg.norm(Cn[b] - Cn[a])), b) for b in range(J) if b != a and 1.0 < np.linalg.norm(Cn[b] - Cn[a]) < bmax and float(Dn[b] @ ((ZP - Cn[b]) / np.linalg.norm(ZP - Cn[b]))) > 0.8 and np.linalg.norm(ZP - Cn[b]) < nbd and seite_ok(b, ZP)]; cand.sort(); nb = [b for _, b in cand[::max(1, len(cand) // NB)][:NB]]
    if NBGEO > 0:                                                                # 25.11.2026 --nb_geo W: Nachbarn nach BLICKGEOMETRIE statt "weitester zuerst" - gleicher Massstab
        da_ = float(np.linalg.norm(ZP - Cn[a])); g_ = []                         # (Abstand zum Blickziel 0,5-2 x) und Schnittwinkel am Blickziel 3-40 Grad, nahe W zuerst. In einem grossen,
        for _, b in cand:                                                        # gemischten Satz (Teleaufnahmen 40 m, Steilblicke 4 m) waehlte "weitester zuerst" fuer die Nahaufnahmen
            db_ = float(np.linalg.norm(ZP - Cn[b])); cw_ = float(((Cn[a] - ZP) @ (Cn[b] - ZP)) / max(da_ * db_, 1e-9)); wk_ = float(np.degrees(np.arccos(np.clip(cw_, -1, 1))))
            if 0.5 <= db_ / max(da_, 1e-9) <= 2.0 and 3.0 <= wk_ <= 40.0: g_.append((abs(wk_ - NBGEO), b))   # ferne Nachbarn mit anderem Blick: Silhouetten passen nicht, Score < smin
        g_.sort()
        if len(g_) >= 5: nb = [b for _, b in g_[:NB]]
    if SICHT is not None and SICHT_NB and TREFF[0] is not None and len(TREFF[0]):              # --sicht: NB SEHENDE Nachbarn je Stelle - Nachbarn, die einen Teil des Referenzblicks nicht sehen
        Ht_ = T(TREFF[0])                                                        # (Fremdverdecker), werden um weitere Kandidaten (gleiche Rangfolge) ergaenzt, bis jede Trefferstelle
        def sieht_(b):                                                           # NB sehende hat oder die Kandidaten aus sind (sonst fiele die Stelle unter vis >= 5 weg)
            uu_, vv_, z_ = proj(Ht_, b); Hb_, Wb_ = HW[b]; return (z_ > 1) & (uu_ >= 0) & (uu_ < Wb_) & (vv_ >= 0) & (vv_ < Hb_) & sicht_t(Ht_, b)
        cnt_ = torch.zeros(len(Ht_), device=dev)
        for b in nb: cnt_ += sieht_(b).float()
        for b in [b_ for b_ in dict.fromkeys([b_ for _, b_ in (g_ if NBGEO > 0 else [])] + [b_ for _, b_ in cand]) if b_ not in nb]:   # erst Blickgeometrie-Rang, dann die uebrigen Kandidaten
            if bool((cnt_ >= NB).all()): break
            s_ = sieht_(b)
            if bool((s_ & (cnt_ < NB)).any()): nb.append(b); cnt_ += s_.float()
    if len(nb) < 5: continue
    ys, xs = torch.nonzero(V[a] >= 255 * VMIN, as_tuple=True)
    fw = [float(v) for v in opt('--fenster', '0,0,99999,99999', str).split(',')]; kf = (xs.float() / SJ[a] >= fw[0]) & (xs.float() / SJ[a] < fw[2]) & (ys.float() / SJ[a] >= fw[1]) & (ys.float() / SJ[a] < fw[3]); ys, xs = ys[kf], xs[kf]
    if len(xs) > MAXPX: p = torch.from_numpy(np.random.default_rng(zlib.crc32(fs[a].encode())).permutation(len(xs))[:MAXPX]).to(dev); ys, xs = ys[p], xs[p]   # 03.12.2026 TOR50: Stichprobe mit Seed aus dem Fotonamen (vorher torch.randperm ohne Seed = jeder Lauf andere Punkte)
    u = xs.float() + 0.5; v = ys.float() + 0.5
    if '--flaeche' in sys.argv:
        mm = MM
        rr = strahl(a, u, v).cpu().numpy(); oo = np.repeat(Cn[a][None], len(rr), 0); loc, ir, it = mm.ray.intersects_location(oo, rr, multiple_hits=False); tz0 = np.full(len(rr), np.nan); tz0[ir] = np.linalg.norm(loc - Cn[a], axis=1)
        BAND = opt('--band', 0.25)
        if VORN > 0:                                                             # 22.11.2026: Suchraum vor der Flaeche (modellfreier Messkoerper), je Pixel auf den Strahl umgerechnet
            sk = np.ones(len(rr)); cs = np.abs(np.einsum("ij,ij->i", rr[ir], np.asarray(mm.face_normals)[it])); sk[ir] = 1.0 / np.maximum(cs, 0.5)
            if HUELLE:                                                           # Strahlen ohne Treffer: Eintritt in die um VORN vergroesserte Huellbox, dort die ersten VORN + band m
                lo3, hi3 = mm.bounds[0] - VORN, mm.bounds[1] + VORN; fe = np.isnan(tz0); d_ = rr[fe]; d_ = np.where(np.abs(d_) < 1e-9, 1e-9, d_)
                t1 = (lo3 - Cn[a]) / d_; t2 = (hi3 - Cn[a]) / d_; tin = np.minimum(t1, t2).max(1); tout = np.maximum(t1, t2).min(1); ok_ = (tout > tin) & (tin > 0.5)
                ix_ = np.flatnonzero(fe)[ok_]; tz0[ix_] = tin[ok_] + VORN; sk[ix_] = 1.0; NHUELLE[0] += len(ix_)
            kn = ~np.isnan(tz0); SK = torch.from_numpy(sk[kn]).float().to(dev)
        kk = torch.from_numpy(~np.isnan(tz0)).to(dev); ys, xs, u, v = ys[kk], xs[kk], u[kk], v[kk]; T0 = torch.from_numpy(tz0[~np.isnan(tz0)]).float().to(dev)
        if SICHT is not None and SICHT["k"][a] >= 0:                             # Referenz: nur Pixel, deren Ebenenstelle sie sieht
            sr_ = sicht_t(C[a][None] + strahl(a, u, v) * T0[:, None], a); ys, xs, u, v, T0 = ys[sr_], xs[sr_], u[sr_], v[sr_], T0[sr_]
            if SK is not None: SK = SK[sr_]
        if VORN > 0:
            st, stv = opt('--schritt', 0.01), opt('--schritt_vorn', 0.02); nv_ = int(round((VORN - BAND) / stv)) if VORN > BAND else 0
            ds = torch.cat([torch.linspace(-VORN, -BAND, nv_ + 1, device=dev)[:-1] if nv_ else torch.zeros(0, device=dev), torch.linspace(-BAND, BAND, int(2 * BAND / st) + 1, device=dev)])
        else: ds = torch.linspace(-BAND, BAND, int(2 * BAND / opt('--schritt', 0.01)) + 1, device=dev)
    else: T0 = torch.zeros(len(xs), device=dev)
    if not (VORN > 0 and '--flaeche' in sys.argv): SK = None
    best = torch.zeros(len(xs), device=dev); bd = torch.zeros(len(xs), device=dev); second = torch.zeros(len(xs), device=dev)
    for c0 in range(0, len(xs), 4000):
        sl = slice(c0, c0 + 4000); r = strahl(a, u[sl], v[sl]); N = len(r); dsp = ds[None, :] * SK[sl][:, None] if SK is not None else ds[None, :]; Q = (C[a][None, None] + r[:, None] * (T0[sl][:, None] + dsp)[:, :, None]).reshape(-1, 3); hit = torch.zeros(N * len(ds), device=dev); vis = torch.zeros(N * len(ds), device=dev)
        for b in nb:
            uu, vv, z = proj(Q, b); ui = uu.round().long(); vi = vv.round().long(); Hb, Wb = HW[b]; ok = (z > 1) & (ui >= 0) & (ui < Wb) & (vi >= 0) & (vi < Hb)
            if SICHT is not None and SICHT_NB: ok = ok & sicht_t(Q, b)                         # Nachbar sieht an dieser Stelle nicht die Ebene: weder Treffer noch Gegenstimme
            hit += (HITM[b][vi.clamp(0, Hb - 1), ui.clamp(0, Wb - 1)].float() * ok.float()); vis += ok.float()
        sc = (hit / vis.clamp(min=1)).view(N, len(ds)); sc = sc * (vis.view(N, len(ds)) >= 5).float()
        m, i = sc.max(1); sc2 = sc.clone()
        if VORN > 0: sc2[(ds[None, :] - ds[i][:, None]).abs() <= 0.125] = 0           # Nebengipfel-Sperre in Metern (+-12 Schritte zu 1 cm), auch bei groeberem Schritt vor der Flaeche
        else: lo = (i[:, None] - 12).clamp(min=0); hi = (i[:, None] + 12); ar = torch.arange(len(ds), device=dev)[None]; sc2[(ar >= lo) & (ar <= hi)] = 0
        s2 = sc2.max(1).values
        best[sl] = m; bd[sl] = T0[sl] + (dsp[torch.arange(N, device=dev), i] if SK is not None else ds[i]); second[sl] = s2
    ok = (best >= SMIN) & (second <= opt('--eind', 0.8) * best)
    if DIAG:                                                                     # Diagnosebild: gruen = Peak gefunden, rot = kein eindeutiger Peak, grau = Karte
        im = cv2.cvtColor(V[a].cpu().numpy(), cv2.COLOR_GRAY2BGR); yy = ys.cpu().numpy(); xx = xs.cpu().numpy(); okn = ok.cpu().numpy(); im[yy[~okn], xx[~okn]] = (0, 0, 255); im[yy[okn], xx[okn]] = (0, 255, 0); cv2.imwrite(DIAG.replace(".png", "_%s.png" % os.path.splitext(fs[a])[0]), im)
    r = strahl(a, u[ok], v[ok]); P3 = C[a][None] + r * bd[ok][:, None]; out.append((P3.cpu().numpy(), best[ok].cpu().numpy(), np.full(int(ok.sum()), a)))
    print("Ref %s: Pixel %d, eindeutiger Peak %d (%.0fs)" % (fs[a], len(xs), int(ok.sum()), time.time() - t0), flush=True)
if not out: out = [(np.zeros((0, 3), np.float32), np.zeros(0, np.float32), np.zeros(0, int))]   # 24.11.2026: keine Referenz mit Nachbarn -> leere Datei statt Absturz
P = np.vstack([o[0] for o in out]); S = np.concatenate([o[1] for o in out]); A = np.concatenate([o[2] for o in out]); np.savez(sys.argv[3], P=P, s=S, ref=A, fotos=np.array(fs)); print("fertig", len(P), "Punkte" + (f" (Suchraum {VORN:.2f} m vor bis {opt('--band', 0.25):.2f} m hinter der Flaeche, {NHUELLE[0]} Strahlen ueber die Huelle)" if VORN > 0 else ""))
