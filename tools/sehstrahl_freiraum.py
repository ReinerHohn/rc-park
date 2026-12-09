#!/usr/bin/env python3
"""sehstrahl_freiraum.py - FREIRAUMPRUEFUNG AUS SEHSTRAHLEN fuer jeden aus Fotokanten gebauten Koerper/Flaeche (08.12.2026, Zweig freiraum-tor-1208).
Verwandt: tools/freiraum_schnitzen.py (Space Carving gegen das ganze Modell, Prototyp), tools/freiraum_tor.py (Tiefenkarten-Freiraum je Bauteilzone), tools/luecken_aus_kanten.py (Aufrufer).
Synonyme: Freiraum, Sehstrahl frei, Durchsicht, Schein-Koerper, Phantom-Koerper, Strahl durchstoesst Koerper, Space Carving je Teil.
Name: tools/freiraum_tor.py ist seit 25.11. das TIEFENKARTEN-Freiraumtor der Kette (dichte Wolke, je Bauteilzone) - dieses Werkzeug ist davon unabhaengig
(nur Fotokanten + Kameras, keine Wolke) und heisst deshalb anders.

Befund (flaechen-orakel-1208, Nullkontrolle N3 Dachfuss Nord): aus Galerie-Texturlinien entstand ein SCHEIN-Koerper aus 1 Ebene, der das Rueckprojektions-
Tor (Kanten-F1 0,4689 -> 0,4762, 13 von 22 Fotos besser) BESTAND. Kanten-F1 allein trennt Schein-Koerper nicht von echten: ein paar zusaetzliche Modell-
kanten, die zufaellig auf Mauerwerk-/Texturlinien fallen, heben den F1. Was der F1 nicht fragt: SIEHT die Kamera HINTER den Koerper?

PRINZIP: Sieht Kamera k einen Punkt P (P liegt auf einer Fotokante in k), ist die Strecke C_k -> P FREI. Ein Koerper, den solche Sehstrahlen durchstossen
(erster Treffer am Koerper > tol VOR P, und P > tol vom Koerper entfernt), steht dort, wo die Kamera hindurchsieht = Schein.
PUNKTE (punkte_aus_ansicht): Kantenpixel des Modells OHNE den geprueften Koerper (Hintergrund: Wand, Dach, Fenster dahinter) mit Tiefe aus dem Render;
  'bestaetigt', wenn im Foto eine richtungstreue Fotokante <= TOL_PX daneben liegt (verbindung_kanten-Messung, abweichungsfinder.richtungs_dt).
ZUFALL (Textur): Kantenpixel treffen auch zufaellig eine Fotokante (Mauerwerk, Laub, der echte Koerper selbst). Je Punkt die Gegenprobe wie die
  Textur-Gegenprobe in verbindung_kanten: dieselbe Abfrage um +-VERSATZ_PX quer zur Kante versetzt -> Zufallsrate. Ueberschuss = bestaetigt - Zufall.
MASS je Kamera: q_hinter = Ueberschuss je Strahl HINTER dem Koerper, q_frei = Ueberschuss je Strahl, der den Koerper nicht trifft (gleiche Kamera, gleiche
  Kiste: misst, wie gut diese Kamera ueberhaupt bestaetigt - Lage, Schaerfe, Textur). durchsicht_k = q_hinter / q_frei: echter Koerper ~0 (hinter ihm
  sieht die Kamera nur den Koerper, Treffer nur zufaellig), Schein ~1 (Kamera sieht den Hintergrund wie ueberall). Zeugen-Kamera = >= STRAHLEN_KAM
  Strahlen hinter dem Koerper UND q_frei signifikant (> K_SE Standardfehler). Ergebnis: Median durchsicht ueber die Zeugen >= SCHEIN -> 'schein',
  sonst 'ok'; < ZEUGEN_MIN Zeugen-Kameras oder < GRUPPEN_MIN Blickwinkelgruppen oder < STRAHLEN_MIN Strahlen -> 'ungesehen' (NIE als ok gewertet).
ZEUGENFILTER VORHER: verbindung_kanten.zeugen_filtern (Lage-Guete aus der Rueckprojektion, px/m) - eine versetzte Kamera zieht falsche Strahlen.
TOLERANZ aus den Daten (toleranz_aus_ansichten): Lagerauschen der bestaetigten Kantenpunkte quer zum Strahl = Pixelabstand zur Fotokante x Tiefe / f,
  sigma = 1,4826 MAD (robust, alle Kameras), tol = K_TOL x sigma (wie dicht 3 sigma), mindestens TOL_MIN_M.
GRENZEN: Rueckseiten ohne Kamera dahinter = keine Strahlen = 'ungesehen'; Hintergrund ohne Kanten (Himmel, glatte Wand) = keine Strahlen; Koerper, die
  direkt auf einer echten Flaeche liegen (< tol) sind nicht pruefbar; Kameralagefehler unter der Lage-Guete-Schwelle bleiben als Rauschen.
OBERSTE REGEL: prueft nur, baut nichts; Gestalt bleibt aus Fotokanten. Keine Wolke/LoD2.
Schnittstelle fuer Bausteine (Rueckprojektions-Tor UND Freiraum): und_tor(tor_rueckprojektion, teil_tm, mesh, V) -> (tor, beleg_freiraum).
Rechnen: strahl_treffer vektorisiert (torch, GPU wenn gebucht/sichtbar, sonst CPU). Test tools/test_sehstrahl_freiraum.py; Echtlauf
tools/versuche/freiraum_1208.py (Daten /media/oem/rcdaten/tmp/freiraum_1208/).
"""
import sys, os, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ---- Konstanten (Register tools/schwellen_register.json, Klasse B = Messverfahren, keine Gestalt)
TOL_PX = 2.0          # Fotokante richtungstreu so nah = Punkt bestaetigt (= verbindung_kanten.TOL_PX, gleiche Messung)
VERSATZ_PX = 6.0      # Zufalls-Gegenprobe quer zur Kante (= verbindung_kanten.VERSATZ_PX)
K_TOL = 3.0           # tol = K_TOL x robuste Streuung der Kantenlage quer zum Strahl
TOL_MIN_M = 0.03      # Untergrenze tol (Rasterung der Arbeitsaufloesung; Linienstreuung 3-5 cm laut verbindung_kanten-Bootstrap)
STRAHLEN_KAM = 30     # Zeugen-Kamera: so viele Strahlen hinter dem Koerper
STRAHLEN_MIN = 200    # zusammen so viele Strahlen hinter dem Koerper ueber alle Zeugen
ZEUGEN_MIN = 3        # Mehrfoto (= verbindung_kanten.FOTOS_MIN)
GRUPPEN_MIN = 2       # Blickwinkelgruppen (= verbindung_kanten.GRUPPEN_MIN)
K_SE = 3.0            # q_frei muss so viele Standardfehler ueber 0 liegen (Kamera bestaetigt ueberhaupt etwas)
SCHEIN = 0.5          # Median durchsicht >= so viel = Schein (echt ~0, Schein ~1; Mitte, Beleg Gegenproben)
MAX_PUNKTE = 6000     # Kantenpunkte je Ansicht (Zufallsauswahl, Speicher/Zeit)
RAND_M = 1.0          # Kiste = Koerper-Huelle + so viel (Hintergrund und freie Umgebung im Ausschnitt)
MB_GRAD = 3.0         # Mehrblick: andere Ansicht zaehlt nur mit >= so viel Grad Blickunterschied (Parallaxe)
MB_MIN = 2            # Mehrblick: so viele andere Ansichten sehen X frei (und die Mehrheit davon hat dort eine Fotokante)
MB_QUOTE = 0.5        # Mehrblick: Mehrheit der sehenden anderen Ansichten (wie verbindung_kanten.QUOTE_MIN)
MB_VERSATZ_M = 0.3    # Mehrblick-Zufall: X so weit entlang des Sehstrahls verschoben (falsche Tiefe); ANNAHME: Groessenordnung Anker-Raster/Luecke
UNGESEHEN_SPERRT = True  # UND-Tor: 'ungesehen' (zu wenige Sehstrahlen) sperrt den Bau wie 'schein' (Auftrag 08.12.: nie als ok werten)
VIS_REL = 0.01        # Mehrblick: X frei sichtbar in b, wenn Modelltiefe dort = Tiefe von X +- 1 % (30 m -> 0,3 m)


def kiste(koerper, rand=RAND_M):
    b = np.asarray(koerper.bounds, float); return np.array([b[0] - rand, b[1] + rand])


def _geraet(geraet=None):
    if geraet: return geraet
    try:
        import torch
        if torch.cuda.is_available() and os.environ.get("CUDA_VISIBLE_DEVICES", "x") != "": return "cuda"
    except Exception: pass
    return "cpu"


def strahl_treffer(O, P, tris, geraet=None, paare=2_000_000):
    """Erster Schnitt der Strecken O[i] -> P[i] mit den Dreiecken tris (M,3,3) (Moeller-Trumbore, beidseitig). -> s je Strecke (Anteil 0..1 der Strecke
    bis zum ersten Treffer, inf = kein Treffer). Vektorisiert in torch (float64), Blockweise <= paare Paare; Strahlen ausserhalb der Huelle fallen vorab."""
    import torch
    O = np.asarray(O, float); P = np.asarray(P, float); T = np.asarray(tris, float); n = len(O); out = np.full(n, np.inf)
    if n == 0 or len(T) == 0: return out
    lo, hi = T.reshape(-1, 3).min(0) - 1e-6, T.reshape(-1, 3).max(0) + 1e-6; D = P - O
    with np.errstate(divide="ignore", invalid="ignore"):                  # Huellen-Vortest (Slab)
        inv = 1.0 / D; t1 = (lo - O) * inv; t2 = (hi - O) * inv
    tn = np.nanmax(np.minimum(t1, t2), 1); tf = np.nanmin(np.maximum(t1, t2), 1); kand = np.nonzero((tn <= tf) & (tf >= 0) & (tn <= 1))[0]
    if not len(kand): return out
    dev = torch.device(_geraet(geraet)); dt = torch.float64
    if dev.type == "cpu": torch.set_num_threads(min(torch.get_num_threads(), int(os.environ.get("FREIRAUM_KERNE", "4"))))   # neben Kette/Agenten
    v0 = torch.as_tensor(T[:, 0], dtype=dt, device=dev); e1 = torch.as_tensor(T[:, 1] - T[:, 0], dtype=dt, device=dev); e2 = torch.as_tensor(T[:, 2] - T[:, 0], dtype=dt, device=dev)
    blk = max(1, paare // len(T))
    for i0 in range(0, len(kand), blk):
        idx = kand[i0:i0 + blk]; o = torch.as_tensor(O[idx], dtype=dt, device=dev)[:, None]; d = torch.as_tensor(D[idx], dtype=dt, device=dev)[:, None]
        p = torch.cross(d.expand(-1, len(T), -1), e2[None].expand(len(idx), -1, -1), dim=2); det = (e1[None] * p).sum(2)
        ok = det.abs() > 1e-12; inv_ = torch.where(ok, 1.0 / torch.where(ok, det, torch.ones_like(det)), torch.zeros_like(det))
        s = o - v0[None]; u = (s * p).sum(2) * inv_; q = torch.cross(s, e1[None].expand(len(idx), -1, -1), dim=2)
        v = (d * q).sum(2) * inv_; t = (e2[None] * q).sum(2) * inv_
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-9) & (t <= 1)
        t = torch.where(hit, t, torch.full_like(t, float("inf"))).min(1).values
        out[idx] = t.cpu().numpy(); del p, s, q, u, v, t, hit
    return out


def abstand_zum_koerper(X, koerper):
    if not len(X): return np.zeros(0)
    import trimesh
    _, d, _ = trimesh.proximity.closest_point(koerper, np.asarray(X, float)); return np.asarray(d, float)


def punkte_aus_ansicht(a, max_punkte=MAX_PUNKTE, seed=0):
    """Kantenpunkte des MODELLS (ohne den geprueften Koerper) in einer Ansicht (verbindung_kanten.ansicht) -> dict(P Modellrahmen, bestaetigt, zufall,
    resid_m, uv Arbeitspixel). bestaetigt: richtungstreue Fotokante <= TOL_PX; zufall: Mittel der Abfrage +-VERSATZ_PX quer zur Kante."""
    import abweichungsfinder as AF
    Em = a["Em"] & np.isfinite(a["depth"]); ys, xs = np.nonzero(Em)
    if len(ys) > max_punkte:
        k = np.sort(np.random.default_rng(seed).choice(len(ys), max_punkte, replace=False)); ys, xs = ys[k], xs[k]
    NB = a["dF"].shape[0]; w = AF.richtung(a["Em"])[ys, xs]; b = (w // (180.0 / NB)).astype(np.int64) % NB; H, W = a["h"], a["w"]
    def treffer(u, v):
        u = np.round(u).astype(np.int64); v = np.round(v).astype(np.int64); m = (u >= 0) & (v >= 0) & (u < W) & (v < H); r = np.zeros(len(u), bool)
        r[m] = a["dF"][b[m], v[m], u[m]] <= TOL_PX; return r
    d0 = a["dF"][b, ys, xs].astype(float); best = d0 <= TOL_PX
    nu, nv = np.cos(np.radians(w)), np.sin(np.radians(w))                 # Gradientrichtung = quer zur Kante
    zuf = 0.5 * (treffer(xs + VERSATZ_PX * nu, ys + VERSATZ_PX * nv).astype(float) + treffer(xs - VERSATZ_PX * nu, ys - VERSATZ_PX * nv))
    z = a["depth"][ys, xs].astype(float); f = float(a["f"])
    dc = np.stack([(xs + 0.5 - a["cx"]) / f, (ys + 0.5 - a["cy"]) / f, np.ones(len(xs))], 1); Xc = dc * z[:, None]
    P = (Xc - a["t"]) @ a["R"] - a["rv"]                                   # Kamera -> Kamerarahmen (R^T (X - t)) -> Modellrahmen
    return dict(P=P, bestaetigt=best, zufall=zuf, resid_m=d0 * z / f, uv=np.stack([xs, ys], 1))


def _silhouette(a, koerper, rand_px=6):
    """Maske der Koerperprojektion im Ausschnitt der Ansicht a (Dreiecke gefuellt, um rand_px erweitert)."""
    m = np.zeros((a["h"], a["w"]), np.uint8); T = np.asarray(koerper.triangles, float)
    u, v, z = VK_projiz(a, T.reshape(-1, 3)); ok = (z.reshape(-1, 3) > 0.3).all(1); uv = np.stack([u, v], -1).reshape(-1, 3, 2)
    import cv2
    for t in uv[ok & np.isfinite(uv).all((1, 2))]: cv2.fillConvexPoly(m, np.round(t).astype(np.int32), 1)
    return cv2.dilate(m, np.ones((2 * rand_px + 1, 2 * rand_px + 1), np.uint8)).astype(bool)


def VK_projiz(a, X):
    import verbindung_kanten as VK
    return VK._projiz(a["R"], a["t"], a["rv"], a["f"], a["cx"], a["cy"], np.asarray(X, float))


def punkte_mehrblick(V, koerper=None, max_punkte=MAX_PUNKTE, seed=0):
    """FOTOKANTEN AUF DER MODELLFLAECHE, MEHRBLICK-TRIANGULIERT (zweite Punktquelle; Hintergrund ohne Modellkanten, z. B. Galerie-Rueckwand, Mauerwerk):
    je Ansicht a jeder Fotokantenpixel mit Modelltiefe (Render OHNE Koerper) -> 3D-Punkt X auf der Modellflaeche. X gilt als GESEHEN (bestaetigt), wenn
    in den anderen Ansichten b, die X laut Modell frei sehen (Modelltiefe dort = Tiefe von X +- VIS_REL), die Mehrheit (>= MB_MIN) an der Projektion
    ebenfalls eine Fotokante hat (<= TOL_PX, beliebige Richtung): die Kante liegt WIRKLICH in dieser Tiefe (Ebenen-Sweep-Prinzip). ZUFALL = dieselbe
    Pruefung mit X entlang des Sehstrahls um +-MB_VERSATZ_M verschoben (falsche Tiefe: dort stimmt eine Kante nur zufaellig - Textur, Koerper davor).
    Nur Ansichten mit >= MB_GRAD Grad Blickunterschied zaehlen (Parallaxe; Videobilder vom selben Ort trennen Tiefen nicht).
    koerper: Pixel in seiner Projektion (+Rand) werden alle genommen, die uebrigen auf max_punkte ausgeduennt. -> nr -> dict wie punkte_aus_ansicht."""
    rng = np.random.default_rng(seed); out = {}
    anyd = [a["dF"].min(0) for a in V]; Bl = np.array([a["blick"] for a in V]); cosg = math.cos(math.radians(MB_GRAD))
    for ia, a in enumerate(V):
        Ef = a["Ef"] & np.isfinite(a["depth"]); ys, xs = np.nonzero(Ef)
        if not len(ys): out[a["nr"]] = dict(P=np.zeros((0, 3)), bestaetigt=np.zeros(0, bool), zufall=np.zeros(0), resid_m=np.zeros(0), uv=np.zeros((0, 2), int)); continue
        sil = _silhouette(a, koerper)[ys, xs] if koerper is not None else np.zeros(len(ys), bool)
        rest = np.nonzero(~sil)[0]
        if len(rest) > max_punkte: rest = rng.choice(rest, max_punkte, replace=False)
        k = np.sort(np.concatenate([np.nonzero(sil)[0], rest])); ys, xs = ys[k], xs[k]
        z = a["depth"][ys, xs].astype(float); f = float(a["f"])
        dc = np.stack([(xs + 0.5 - a["cx"]) / f, (ys + 0.5 - a["cy"]) / f, np.ones(len(xs))], 1); P = (dc * z[:, None] - a["t"]) @ a["R"] - a["rv"]
        d = P - a["C"]; L = np.linalg.norm(d, axis=1); d /= L[:, None]
        ns = np.zeros(len(P), int); nb = {0: np.zeros(len(P), int), 1: np.zeros(len(P), int), -1: np.zeros(len(P), int)}
        for ib, b in enumerate(V):
            if ib == ia or float(Bl[ia] @ Bl[ib]) > cosg: continue
            u, v, zb = VK_projiz(b, P); ui = np.round(u - 0.5).astype(np.int64); vi = np.round(v - 0.5).astype(np.int64)
            inn = (zb > 0.3) & (ui >= 0) & (vi >= 0) & (ui < b["w"]) & (vi < b["h"]); vis = np.zeros(len(P), bool)
            db = b["depth"][vi[inn], ui[inn]]; vis[inn] = np.isfinite(db) & (np.abs(np.nan_to_num(db, nan=-1e9) - zb[inn]) <= VIS_REL * zb[inn])
            if not vis.any(): continue
            ns += vis
            for s_ in (0, 1, -1):
                Q = P if s_ == 0 else P + s_ * MB_VERSATZ_M * d
                u, v, zq = VK_projiz(b, Q); ui = np.round(u - 0.5).astype(np.int64); vi = np.round(v - 0.5).astype(np.int64)
                m_ = vis & (zq > 0.3) & (ui >= 0) & (vi >= 0) & (ui < b["w"]) & (vi < b["h"]); e = np.zeros(len(P), bool)
                e[m_] = anyd[ib][vi[m_], ui[m_]] <= TOL_PX; nb[s_] += e
        need = np.maximum(MB_MIN, np.ceil(MB_QUOTE * ns)); ok = ns >= MB_MIN
        best = nb[0] >= need; zuf = 0.5 * ((nb[1] >= need).astype(float) + (nb[-1] >= need))          # nur Punkte, die >= MB_MIN andere sehen
        out[a["nr"]] = dict(P=P[ok], bestaetigt=best[ok], zufall=zuf[ok], resid_m=np.zeros(0), uv=np.stack([xs, ys], 1)[ok], n_sicht=ns[ok])
    return out


def toleranz_aus_ansichten(punkte):
    """tol aus dem Lagerauschen der bestaetigten Kantenpunkte (quer zum Strahl, m): K_TOL x 1,4826 MAD, mindestens TOL_MIN_M. -> (tol, sigma, n)."""
    r = np.concatenate([p["resid_m"][p["bestaetigt"]] for p in punkte.values()] or [np.zeros(0)])
    if len(r) < 50: return TOL_MIN_M, None, int(len(r))
    s = float(1.4826 * np.median(np.abs(r - np.median(r)))); s = max(s, float(np.std(r)) / 2)   # MAD 0 bei Pixelrasterung -> halbe Std als Boden
    return max(TOL_MIN_M, K_TOL * s), round(s, 4), int(len(r))


def freiraum(koerper_mesh, kameras, punkte_je_kamera, tol_m, geraet=None):
    """Kern: je Koerper Anteil durchstossener (bestaetigter, zufallsbereinigter) Sehstrahlen.
    kameras: [dict(nr, C (Modellrahmen), blick (Einheitsvektor Kiste->Kamera, fuer Gruppen))]; punkte_je_kamera: nr -> dict(P, bestaetigt, zufall).
    -> dict(ergebnis ok|schein|ungesehen, durchsicht (Median Zeugen), durchsicht_gesamt, zeugen, gruppen, strahlen (hinter dem Koerper), je_kamera ...)."""
    import verbindung_kanten as VK
    T = np.asarray(koerper_mesh.triangles, float); je = []; S = dict(Nh=0, Bh=0.0, Zh=0.0, Nf=0, Bf=0.0, Zf=0.0)
    for c in kameras:
        p = punkte_je_kamera.get(c["nr"])
        if p is None or not len(p["P"]): continue
        P = np.asarray(p["P"], float); C = np.asarray(c["C"], float); L = np.linalg.norm(P - C, axis=1)
        s = strahl_treffer(np.broadcast_to(C, P.shape), P, T, geraet); hit = np.isfinite(s)
        hinter = hit & ((1.0 - np.where(hit, s, 1.0)) * L > tol_m)
        if hinter.any():
            k = np.nonzero(hinter)[0]; hinter[k[abstand_zum_koerper(P[k], koerper_mesh) <= tol_m]] = False
        frei = ~hit; bq = p["bestaetigt"].astype(float); zq = np.asarray(p["zufall"], float)
        Nh, Bh, Zh = int(hinter.sum()), float(bq[hinter].sum()), float(zq[hinter].sum()); Nf, Bf, Zf = int(frei.sum()), float(bq[frei].sum()), float(zq[frei].sum())
        for k_, v_ in (("Nh", Nh), ("Bh", Bh), ("Zh", Zh), ("Nf", Nf), ("Bf", Bf), ("Zf", Zf)): S[k_] += v_
        qf = (Bf - Zf) / Nf if Nf else 0.0; se = math.sqrt(max(Bf + Zf, 1.0)) / Nf if Nf else 1.0; qh = (Bh - Zh) / Nh if Nh else 0.0
        zeuge = bool(Nh >= STRAHLEN_KAM and qf > K_SE * se)
        je.append(dict(nr=c["nr"], strahlen_hinter=Nh, bestaetigt_hinter=int(Bh), zufall_hinter=round(Zh, 1), strahlen_frei=Nf, bestaetigt_frei=int(Bf),
                       zufall_frei=round(Zf, 1), q_hinter=round(qh, 4), q_frei=round(qf, 4), durchsicht=round(qh / qf, 3) if qf > 0 else None, zeuge=zeuge,
                       blick=list(map(float, c.get("blick", [0, 0, 1]))), _hinter=hinter))
    Z = [e for e in je if e["zeuge"]]; g = VK.gruppen(np.array([e["blick"] for e in Z])) if Z else np.zeros(0, int)
    n_str = sum(e["strahlen_hinter"] for e in Z); qf_g = (S["Bf"] - S["Zf"]) / S["Nf"] if S["Nf"] else 0.0; qh_g = (S["Bh"] - S["Zh"]) / S["Nh"] if S["Nh"] else 0.0
    ds = float(np.median([e["durchsicht"] for e in Z])) if Z else None
    r = dict(tol_m=round(float(tol_m), 4), kameras=len(je), zeugen=len(Z), gruppen=int(len(set(g.tolist()))), strahlen=int(n_str),
             durchsicht=None if ds is None else round(ds, 3), durchsicht_gesamt=round(qh_g / qf_g, 3) if qf_g > 0 else None,
             anteil_kameras_durchsicht=round(float(np.mean([e["durchsicht"] >= SCHEIN for e in Z])), 3) if Z else None,
             summen={k: round(v, 1) for k, v in S.items()})
    if len(Z) < ZEUGEN_MIN or r["gruppen"] < GRUPPEN_MIN or n_str < STRAHLEN_MIN:
        r.update(ergebnis="ungesehen", grund=f"zu wenige Sehstrahlen hinter dem Koerper: {len(Z)} Zeugen-Kameras (>= {ZEUGEN_MIN}), {r['gruppen']} Gruppen "
                 f"(>= {GRUPPEN_MIN}), {n_str} Strahlen (>= {STRAHLEN_MIN}) - nicht als ok werten")
    elif ds >= SCHEIN:
        r.update(ergebnis="schein", grund=f"Kameras sehen HINTER den Koerper: Median-Durchsicht {ds:.2f} >= {SCHEIN} ({len(Z)} Zeugen, {n_str} Strahlen)")
    else:
        r.update(ergebnis="ok", grund=f"Hintergrund hinter dem Koerper verdeckt: Median-Durchsicht {ds:.2f} < {SCHEIN} ({len(Z)} Zeugen, {n_str} Strahlen)")
    r["je_kamera"] = je; return r


def zusammen(*quellen):
    """Punktquellen je Kamera vereinen (P, bestaetigt, zufall, uv; quelle = Nummer der Quelle je Punkt)."""
    out = {}
    for qi, Q in enumerate(quellen):
        for nr, p in Q.items():
            o = out.setdefault(nr, dict(P=[], bestaetigt=[], zufall=[], uv=[], quelle=[]))
            for k in ("P", "bestaetigt", "zufall", "uv"): o[k].append(np.asarray(p[k]).reshape(-1, 3 if k == "P" else 2) if k in ("P", "uv") else np.asarray(p[k]))
            o["quelle"].append(np.full(len(p["P"]), qi))
    return {nr: {k: np.concatenate(v) if k not in ("P", "uv") else np.concatenate(v).reshape(-1, 3 if k == "P" else 2) for k, v in o.items()} for nr, o in out.items()}


def pruefe_teil(koerper, V, tol_m=None, geraet=None, max_punkte=MAX_PUNKTE, quelle="kanten"):
    """Bequemer Weg mit Ansichten aus verbindung_kanten.ansicht (Modell OHNE den Koerper gerendert): Zeugenfilter VORHER, Punkte (quelle: 'kanten' =
    Modellkanten mit Fotobestaetigung, 'mehrblick' = Fotokanten auf der Modellflaeche, mehrblick-trianguliert, 'beide'), Toleranz aus den Daten,
    freiraum(). -> Ergebnis wie freiraum + zeugenfilter, tol_herleitung, punkte_je_quelle."""
    import verbindung_kanten as VK
    V, zg = VK.zeugen_filtern(V); pk_k = {a["nr"]: punkte_aus_ansicht(a, max_punkte) for a in V}
    tol, sig, n = toleranz_aus_ansichten(pk_k) if tol_m is None else (tol_m, None, 0)
    pk = pk_k if quelle == "kanten" else (punkte_mehrblick(V, koerper, max_punkte) if quelle == "mehrblick" else zusammen(pk_k, punkte_mehrblick(V, koerper, max_punkte)))
    kam = [dict(nr=a["nr"], C=a["C"], blick=a["blick"]) for a in V]
    r = freiraum(koerper, kam, pk, tol, geraet); r["zeugenfilter"] = zg; r["tol_herleitung"] = dict(sigma_m=sig, n_punkte=n, k_tol=K_TOL, min_m=TOL_MIN_M)
    r["quelle"] = quelle; r["punkte_je_quelle"] = {nm: int(sum(int((p.get("quelle", np.zeros(len(p["P"]))) == qi).sum()) for p in pk.values()))
                                                    for qi, nm in enumerate(("kanten", "mehrblick") if quelle == "beide" else (quelle,))}
    r["_punkte"] = pk; return r


def sauber(r):
    """Ergebnis ohne interne Felder (JSON)."""
    out = {k: v for k, v in r.items() if not k.startswith("_")}
    out["je_kamera"] = [{k: v for k, v in e.items() if not k.startswith("_")} for e in r.get("je_kamera", [])]
    return out


def kurz(r):
    return (f"{r['ergebnis']} durchsicht {r.get('durchsicht')} (gesamt {r.get('durchsicht_gesamt')}) Zeugen {r.get('zeugen')}/{r.get('kameras')} "
            f"Gruppen {r.get('gruppen')} Strahlen {r.get('strahlen')} tol {r.get('tol_m')}")


def und_tor(tor_rueckprojektion, teil_tm, V, geraet=None):
    """SCHNITTSTELLE fuer Bausteine (verbindung_kanten.schliessen, luecken_aus_kanten.kiste_pruefen ...): Rueckprojektions-Tor UND Freiraum.
    V = Ansichten der Kiste mit dem Modell OHNE das neue Teil (wie fuer das Rueckprojektions-Tor). Schein -> Tor zu; 'ungesehen'
    sperrt ebenfalls (UNGESEHEN_SPERRT: ohne Sehstrahlen hinter dem Teil ist sein Freiraum nicht belegt - NIE als ok werten). -> (tor, beleg_freiraum)."""
    if not tor_rueckprojektion or teil_tm is None: return bool(tor_rueckprojektion), dict(ergebnis="nicht_geprueft", grund="Rueckprojektions-Tor zu")
    r = sauber(pruefe_teil(teil_tm, V, geraet=geraet)); r["je_kamera"] = r["je_kamera"][:40]; r["ok"] = r["ergebnis"] == "ok"
    return bool(tor_rueckprojektion and (r["ok"] or (r["ergebnis"] == "ungesehen" and not UNGESEHEN_SPERRT))), r


def audit_eintragen(pfad, name, r):
    """Befund in audit/freiraum.json (je Koerper ein Eintrag; 'rot' = Schein-Liste, 'gelb' = ungesehen)."""
    d = json.load(open(pfad)) if os.path.exists(pfad) else dict(werkzeug="tools/sehstrahl_freiraum.py", koerper={})
    d["koerper"][name] = sauber(r) if "_punkte" in r else r
    d["rot"] = [f"{k}: {v.get('grund')}" for k, v in d["koerper"].items() if v.get("ergebnis") == "schein"]
    d["gelb"] = [f"{k}: {v.get('grund')}" for k, v in d["koerper"].items() if v.get("ergebnis") == "ungesehen"]
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True); json.dump(d, open(pfad, "w"), indent=1, default=float); return d
