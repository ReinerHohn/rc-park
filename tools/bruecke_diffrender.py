#!/usr/bin/env python3
"""bruecke_diffrender.py - K4 (27.11.2026): FEINABGLEICH des Brueckenbausteins (bauteile.ueberdachter_gang) per DIFFERENZIERBAREM Kantenrendern,
als zusaetzliche Stufe NACH der Suche in bruecke_render.py (Schalter RCPARK_BRUECKE_DIFFRENDER=1, Standard aus).

Warum: die Suche (bruecke_render.suchen) tastet Parameter einzeln in festen Schritten ab (Hoehen 3 cm, Neigung 1 Grad, Pfostenbreite 2 cm) und bleibt
zwischen gekoppelten Parametern (Traufe/Neigung/Ueberstand, Holm/Riegel) auf dem Raster haengen. Hier werden WENIGE Parameter gemeinsam stetig nachgezogen:
  PARAM = Holm (zh), Riegel (zr), Traufe (zt), Neigung, Ueberstand, Pfostenbreite. Alles andere (Waende, Enden, Pfostenzahl, Dicken) bleibt aus der Suche.

Wie (Analyse durch Synthese mit Gradient):
  - Der Baustein selbst ist NICHT differenzierbar (manifold3d). Seine Eckpunkte V(theta) werden je Aussenrunde per zentraler Differenz linearisiert
    (V ~ V0 + J (theta - theta0)); der Baustein behaelt dabei seine Eckpunkt-Reihenfolge (geprueft: gleiche Eckenzahl, Verschiebung < 1 m, sonst Parameter
    in dieser Runde eingefroren). Scharfe Kanten (> 25 Grad, wie bruecke_render.kanten_modell) werden abgetastet, Sichtbarkeit je Foto mit Verdeckung
    (eigener CPU-Tiefenrasterer tiefe_cpu oder render_kern auf der GPU) am Linearisierungspunkt fest.
  - Weicher Kantenrenderer (torch, CPU, autograd): Abtastpunkte -> Kamera (mit k1 wie bruecke_messen.projizieren) -> stetige Pixellage. Fuer jedes
    Fotokantenpixel (LSD/Stabilitaetskarte, gleiche Richtungsklasse +-1 wie bruecke_render) zaehlt die naechste sichtbare Modellkante mit dem
    TUKEY-Gewicht (1 - (d/tau)^2)^3 (d < tau, sonst 0): jedes Fotopixel EINMAL, Ausreisser (Laub, Strasse) tragen weder Wert noch Gradient bei.
  - Robuste Bewertung OHNE Praezisionsstrafe (K3-Befund: echte Fotos belegen nur ~25 % der Modellkanten): Guete je Foto = belegt - Nullmodell, Nullmodell =
    Median derselben Rechnung mit senkrecht um 2..6 tau verschobenen Modellkanten (wie bruecke_render 'kontrast'). Gesamt = Mittel ueber die FIT-Fotos.
  - tau grob -> fein (TAU_PLAN), Adam in Einheiten EINHEIT je Parameter, Vertrauensbereich je Aussenrunde, Reihenfolge Unterkante<Laufebene<Holm<Riegel<Traufe
    mit Druck-Mindestmass erzwungen, Grenzen = bruecke_render.suchraum.

Guard + Fallback (nie Ersatzwert):
  - HOLDOUT: jede 3. Kamera (Index % 3 == 0, also >= 1/3) geht NIE in den Fit. Angenommen wird nur, wenn die EXAKTE Guete (bruecke_render.kanten_guete
    'kontrast', TAU 3, nicht der weiche Ersatz) auf den Holdout-Fotos UND auf den Fit-Fotos nicht schlechter ist als mit den Werten der Suche.
    (Lehre BS114 netz_verfeinern: Ersatzziel sank, echtes Ziel stieg -> Pruefung immer am echten Mass.)
  - STARTWERT-STOERUNG: der Fit laeuft zusaetzlich ab +-30 % gestoerten Startwerten (Bruestung, Riegelhoehe, Gangshoehe, Neigung, Ueberstand,
    Pfostenbreite je x 0,7 / x 1,3). Ein Parameter, dessen Endwerte weiter als TOL auseinander liegen (oder am Rand des Suchraums), ist 'instabil'
    und behaelt den Wert der Suche.
  - Divergenz (Baustein baut nicht, nicht endlich, keine Fotokante): Werte der Suche bleiben, Bericht status 'fehlt' mit Grund.

Aufruf: nur als Stufe aus bruecke_render.abgleich (RCPARK_BRUECKE_DIFFRENDER=1). Test: tests/test_bruecke_diffrender.py (CPU, Synthetik, --fehler ...).
Lizenz: nur numpy/scipy/torch/trimesh/manifold3d (BSD/MIT/Apache); nvdiffrast (NVIDIA, nicht kommerziell) bewusst NICHT verwendet.
"""
import os, sys, math, time
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bauteile as BT
import bruecke_render as BR

PARAM = ("zh", "zr", "zt", "neigung", "ueberstand", "pfosten_breite")
EINHEIT = dict(zh=0.05, zr=0.05, zt=0.05, neigung=1.0, ueberstand=0.05, pfosten_breite=0.02)       # Optimierer-Einheit (Groessenordnung FEIN-Schritt)
TOL = dict(zh=0.06, zr=0.06, zt=0.06, neigung=2.0, ueberstand=0.1, pfosten_breite=0.04)             # Stoerungs-Spreizung: 2 x FEIN-Schritt der Suche
TAU_PLAN = (36.0, 18.0, 9.0, 4.5, 3.0)   # Tukey-Kappe in Rasterpixeln, grob -> fein (breites Einzugsgebiet zuerst). 27.11.: (12, 6, 3) blieb ab +-30 % Start haengen
                                         # (Traufe 9,38 statt 8,6 bei Start 9,38: 0,8 m ~ 28 px liegen ausserhalb tau 12); 72 vorn: -30 % Start kippte (Holm 6,17)
NULL_STUFEN = BR.NULL_STUFEN     # Verschiebungen des Nullmodells in tau (wie 'kontrast')
STOERUNG = (0.3, -0.3)           # Startwert-Stoerung +-30 %
SCHRITT = 0.04                   # Abtastschritt der Modellkanten im Fit (m)
K_NACHBARN = 4


def an():
    return os.environ.get("RCPARK_BRUECKE_DIFFRENDER", "") == "1"


# ---------------------------------------------------------------- CPU-Tiefenrasterer (eigener Rasterer, gleiche Signatur wie render_kern.dreiecke_rastern)

def tiefe_cpu(mm, R, t, f, cx, cy, W, H, block=None, als_torch=False, nur_tiefe=True):
    """Z-Puffer (perspektivisch korrekte Tiefe, Pixelmitte als Pruefpunkt) auf der CPU. Dreiecke mit einer Ecke <= 1 m vor der Kamera fallen weg
    (wie render_kern). Rueckgabe (depth (H,W) float32 inf=leer, None, None)."""
    R = np.asarray(R, float); t = np.asarray(t, float).ravel()
    T = np.asarray(mm.vertices, float)[np.asarray(mm.faces)] @ R.T + t; z = T[..., 2]
    T = T[(z > 1).all(1)]; z = T[..., 2]
    u = f * T[..., 0] / z + cx; v = f * T[..., 1] / z + cy
    x0 = np.maximum(np.ceil(u.min(1) - 0.5), 0).astype(np.int64); x1 = np.minimum(np.floor(u.max(1) + 0.5), W - 1).astype(np.int64)
    y0 = np.maximum(np.ceil(v.min(1) - 0.5), 0).astype(np.int64); y1 = np.minimum(np.floor(v.max(1) + 0.5), H - 1).astype(np.int64)
    A = (u[:, 1] - u[:, 0]) * (v[:, 2] - v[:, 0]) - (u[:, 2] - u[:, 0]) * (v[:, 1] - v[:, 0])
    ids = np.nonzero((x1 >= x0) & (y1 >= y0) & (np.abs(A) > 1e-12))[0]; nx = x1[ids] - x0[ids] + 1; cnt = nx * (y1[ids] - y0[ids] + 1)
    import torch      # torch auf der CPU (mehrere Kerne); numpy allein brauchte 0,5-1 s je Foto
    tt = lambda a_: torch.as_tensor(a_)
    u, v, z, A, x0, y0, ids, nx, cnt = (tt(q) for q in (u, v, z, A, x0, y0, ids, nx, cnt))
    flat = torch.full((H * W,), float("inf"), dtype=torch.float64); cs = torch.cumsum(cnt, 0); start = 0; BLOCK = 1 << 22
    while start < len(ids):          # Bloecke von Dreiecken mit zusammen ~4 Mio. Pixelpaaren, alles vektoriell
        stop = max(start + 1, int(torch.searchsorted(cs, int(cs[start - 1]) + BLOCK if start else BLOCK, right=True))); sl = slice(start, stop); start = stop
        ii = ids[sl]; c_ = cnt[sl]; k = torch.repeat_interleave(torch.arange(len(ii)), c_); lok = torch.arange(int(c_.sum())) - torch.repeat_interleave(torch.cumsum(c_, 0) - c_, c_)
        f_ = ii[k]; nk = nx[sl][k]; px = x0[f_] + lok % nk; py = y0[f_] + lok // nk; U, V, Z, Af = u[f_], v[f_], z[f_], A[f_]
        w1 = ((px - U[:, 0]) * (V[:, 2] - V[:, 0]) - (U[:, 2] - U[:, 0]) * (py - V[:, 0])) / Af
        w2 = ((U[:, 1] - U[:, 0]) * (py - V[:, 0]) - (px - U[:, 0]) * (V[:, 1] - V[:, 0])) / Af; w0 = 1 - w1 - w2
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        zz = 1.0 / (w0[m] / Z[m, 0] + w1[m] / Z[m, 1] + w2[m] / Z[m, 2]); flat.scatter_reduce_(0, py[m] * W + px[m], zz, reduce="amin")
    flat = flat.numpy()
    depth = flat.reshape(H, W)
    return depth.astype(np.float32), None, None


def raster_waehlen():
    """render_kern (GPU) nur, wenn CUDA da ist und RCPARK_DIFFRENDER_CPU nicht gesetzt; sonst eigener CPU-Rasterer."""
    if not os.environ.get("RCPARK_DIFFRENDER_CPU"):
        try:
            import torch
            if torch.cuda.is_available():
                import render_kern as RK; return RK.dreiecke_rastern
        except Exception: pass
    return tiefe_cpu


# ---------------------------------------------------------------- Baustein, Kanten, Linearisierung

def bauen(x, zone, dmin):
    """Suchvektor -> trimesh oder None (gleiche Ungueltigkeitsregel wie bruecke_render.Abgleich.guete)."""
    try: g, _, ms = BT.ueberdachter_gang(BR.baustein_param(x, zone, dmin))
    except Exception: return None
    if g is None or ms.get("art") in ("nicht gebaut", "massiver Steg") or any(r["bauteil"] in ("dach", "seiten", "gang") for r in ms.get("rot", [])): return None
    return BT.als_trimesh(g)


def kanten_index(t, winkel=25.0, schritt=SCHRITT):
    """Scharfe Kanten (Regel wie bruecke_render.kanten_modell) als Eckpunkt-Indexpaare + Abtastung: e (E,2), eid (N,), s (N,) Anteil entlang der Kante."""
    e = t.face_adjacency_edges[t.face_adjacency_angles > math.radians(winkel)]
    L = np.linalg.norm(t.vertices[e[:, 1]] - t.vertices[e[:, 0]], axis=1); n = np.maximum(2, np.ceil(L / schritt).astype(int) + 1)
    eid = np.repeat(np.arange(len(e)), n); off = np.cumsum(n) - n; k = np.arange(n.sum()) - np.repeat(off, n); s = k / (np.repeat(n, n) - 1.0)
    return e, eid, s


def grenzen_anwenden(x, zone, dmin):
    """Suchraum-Grenzen + Reihenfolge Unterkante < Laufebene < Holm < Riegel < Traufe (Abstand Druck-Mindestmass), wie Abgleich.grenzen."""
    S = BR.suchraum(zone); d = dmin + 0.01; x = dict(x)
    for k in PARAM: x[k] = float(np.clip(x[k], *S[k]))
    x["zh"] = float(np.clip(x["zh"], x["zb"] + d, x["zr"] - d)); x["zr"] = float(np.clip(x["zr"], x["zh"] + d, x["zt"] - d)); x["zt"] = max(x["zt"], x["zr"] + d)
    return x


# Innere Parameter des Optimierers: Dach als Hoehen von Traufe (zt), FIRST (zf) und Traufkante/Ueberstand-Spitze (zk) statt (zt, Neigung, Ueberstand).
# 27.11. Synthetik: in (zt, Neigung, Ueberstand) sind die Dachkanten gekoppelt (First = zt + tan(n) b/2, Spitze = zt - tan(n) u); ab +30 % Start endete der Fit
# bei Neigung 26,5 / Ueberstand 1,2 (Rand) / Traufe 9,27 statt 40 / 0,3 / 8,6. Je Dachkante EIN innerer Parameter. Abbildung umkehrbar, Ergebnis wieder in x.
INTERN = ("zh", "zr", "zt", "zf", "zk", "pfosten_breite")
EINHEIT_I = dict(zh=0.05, zr=0.05, zt=0.05, zf=0.05, zk=0.05, pfosten_breite=0.02)


def nach_innen(x):
    hb = 0.5 * (x["qr"] - x["ql"]); tn = math.tan(math.radians(x["neigung"]))
    return dict(zh=x["zh"], zr=x["zr"], zt=x["zt"], zf=x["zt"] + tn * hb, zk=x["zt"] - tn * x["ueberstand"], pfosten_breite=x["pfosten_breite"])


def nach_aussen(y, x):
    """Innere Parameter -> Suchvektor (Waende/Enden aus x). Nicht darstellbar (First nicht ueber Traufe) -> Neigung/Ueberstand aus x."""
    hb = 0.5 * (x["qr"] - x["ql"]); z = dict(x, zh=y["zh"], zr=y["zr"], zt=y["zt"], pfosten_breite=y["pfosten_breite"]); tn = (y["zf"] - y["zt"]) / hb
    if tn > 1e-6: z["neigung"] = math.degrees(math.atan(tn)); z["ueberstand"] = (y["zt"] - y["zk"]) / tn
    return z


def jacobi(x, t0, zone, dmin):
    """dV/dy je INNEREM Parameter per zentraler Differenz (h = 1/4 Einheit). None = Eckpunkte nicht zuordenbar (Zahl anders / Sprung > 1 m) -> eingefroren."""
    J = {}; V0 = np.asarray(t0.vertices); y = nach_innen(x)
    for k in INTERN:
        h = 0.25 * EINHEIT_I[k]; tp = bauen(nach_aussen(dict(y, **{k: y[k] + h}), x), zone, dmin); tm = bauen(nach_aussen(dict(y, **{k: y[k] - h}), x), zone, dmin)
        def gut(q): return q is not None and len(q.vertices) == len(V0) and np.abs(np.asarray(q.vertices) - V0).max() < 1.0
        p_ok, m_ok = gut(tp), gut(tm)
        if p_ok and m_ok: J[k] = (np.asarray(tp.vertices) - np.asarray(tm.vertices)) / (2 * h)
        elif p_ok: J[k] = (np.asarray(tp.vertices) - V0) / h
        elif m_ok: J[k] = (V0 - np.asarray(tm.vertices)) / h
        else: J[k] = None
    return J


def _verschiebungen(tau):
    return [0.0] + [sg * s * tau for s in NULL_STUFEN for sg in (1.0, -1.0)]


class FotoLin:
    """Ein Foto am Linearisierungspunkt: sichtbare Abtastpunkte (Lage + Ableitung), Fotokantenpixel mit Kandidaten je Richtungsklasse und Verschiebung."""
    def __init__(self, fk, Xv, dX, kl, tau, rand):
        from scipy.spatial import cKDTree
        import torch
        c = fk.c; self.T = fk.T
        self.R = torch.tensor(np.asarray(c["Rn"], float)); self.t = torch.tensor(np.asarray(c["tn"], float))
        self.f = float(c["f"]); self.cx = float(c["cx"]); self.cy = float(c["cy"])
        self.k1 = float(c["params"][3]) if c.get("modell", "SIMPLE_RADIAL") in ("SIMPLE_RADIAL", "RADIAL") and len(c.get("params", [])) > 3 else 0.0
        self.X0 = torch.tensor(Xv); self.dX = torch.tensor(dX)                     # (N,3), (N,P,3)
        uv0 = self.proj(self.X0).numpy(); self.tau = tau; sh = _verschiebungen(tau); self.n_sh = len(sh)
        self.gruppen = []     # je (Klasse, Verschiebung): Pixel (n,2), Kandidaten (n,K), gueltig (n,K), Versatz (2,)
        for b in range(BR.NB):
            sel = np.nonzero(np.isin(kl, [(b - 1) % BR.NB, b, (b + 1) % BR.NB]))[0]
            py, px = fk.pix[b]
            if not len(sel) or not len(py): continue
            P = np.stack([px, py], 1).astype(float); th = b * np.pi / BR.NB; nrm = np.array([-math.sin(th), math.cos(th)])
            for j, s in enumerate(sh):
                Q = uv0[sel] + s * nrm; lo = Q.min(0) - rand; hi = Q.max(0) + rand
                m = (P[:, 0] >= lo[0]) & (P[:, 0] <= hi[0]) & (P[:, 1] >= lo[1]) & (P[:, 1] <= hi[1])
                if not m.any(): continue
                kk = min(K_NACHBARN, len(sel)); d, ii = cKDTree(Q).query(P[m], k=kk, distance_upper_bound=rand)
                d = d.reshape(len(d), -1); ii = ii.reshape(len(ii), -1); g = np.isfinite(d); keep = g.any(1)
                if not keep.any(): continue
                ii = np.where(g, ii, 0); n = int(keep.sum())
                self.gruppen.append((np.full(n, j), P[m][keep], sel[ii[keep]], g[keep], np.repeat((s * nrm)[None], n, 0)))
        if self.gruppen:     # alle Gruppen in EINEN Satz Tensoren (Geschwindigkeit): Verschiebungsnummer, Pixel, Kandidaten, gueltig, Versatz je Fotopixel
            self.j, self.P, self.cand, self.g, self.off = (torch.tensor(np.concatenate([q[i] for q in self.gruppen])) for i in range(5))

    def proj(self, X):
        """Weltpunkte -> stetige Rasterpixel (wie bruecke_messen.projizieren + Teiler wie bruecke_render.foto_guete)."""
        Xc = X @ self.R.T + self.t; z = Xc[:, 2].clamp(min=1e-3); x = Xc[:, 0] / z; y = Xc[:, 1] / z; d = 1 + self.k1 * (x * x + y * y)
        u = self.f * x * d + self.cx; v = self.f * y * d + self.cy
        return __import__("torch").stack([(u + 0.5) / self.T - 0.5, (v + 0.5) / self.T - 0.5], 1)

    def guete(self, du, kern="tukey"):
        """Weiche Guete (belegt - Median Nullmodell) fuer Parameteraenderung du (P,) in Metern/Grad (torch, differenzierbar)."""
        import torch
        uv = self.proj(self.X0 + (self.dX * du[None, :, None]).sum(1))
        q = uv[self.cand] + self.off[:, None, :]; d = torch.sqrt(((q - self.P[:, None, :]) ** 2).sum(-1) + 1e-6)
        d = torch.where(self.g, d, torch.full_like(d, 1e6)).min(1).values
        if kern == "l2": w = 1.0 - (d / self.tau) ** 2                                   # nur Gegenprobe: nicht robust (unbeschraenkt fallend)
        else: w = torch.clamp(1.0 - (d / self.tau) ** 2, min=0.0) ** 3
        S = uv.new_zeros(self.n_sh).index_add(0, self.j, w)
        return S[0] - torch.median(S[1:])


def linearisieren(x, zone, dmin, fks, raster, tau, rand):
    """Baustein bei x bauen, Jacobi, Sichtbarkeit je Foto -> Liste FotoLin + aktive Parameter. None = Baustein baut nicht."""
    import trimesh
    t = bauen(x, zone, dmin)
    if t is None: return None
    J = jacobi(x, t, zone, dmin); aktiv = [k for k in INTERN if J[k] is not None]
    e, eid, s = kanten_index(t); V = np.asarray(t.vertices); X = V[e[eid, 0]] * (1 - s)[:, None] + V[e[eid, 1]] * s[:, None]
    v_, f_ = trimesh.remesh.subdivide_to_size(t.vertices, t.faces, max_edge=1.0); tr = trimesh.Trimesh(v_, f_, process=False)
    out = []
    for fk in fks:
        sp = BR.sichtbare_punkte(tr, X, eid, fk, raster)
        if sp is None: continue
        idx, kl = sp[0], sp[1]; ee = e[eid[idx]]; ss = s[idx][:, None]
        dX = np.stack([(J[k][ee[:, 0]] * (1 - ss) + J[k][ee[:, 1]] * ss) if J[k] is not None else np.zeros((len(idx), 3)) for k in INTERN], 1)
        fl = FotoLin(fk, X[idx], dX, kl, tau, rand)
        if fl.gruppen: out.append(fl)
    return out, aktiv


def fit(x0, zone, dmin, fks, raster=None, kern="tukey", inner=15, lr=0.4, vertrauen=4.0, max_aussen=4, log=None):
    """Feinabgleich ab x0 auf den Fotos fks. Rueckgabe (x, info); info['ok'] False = divergiert/kein Beleg."""
    import torch
    raster = raster or raster_waehlen(); x = grenzen_anwenden(x0, zone, dmin); verlauf = []; E = torch.tensor([EINHEIT_I[k] for k in INTERN], dtype=torch.float64)
    for tau in TAU_PLAN:
        for _ in range(max_aussen):
            vt = max(vertrauen, tau / 2.0)       # Vertrauensbereich (Einheiten) waechst mit der Kappe: grob grosse, fein kleine Schritte
            L = linearisieren(x, zone, dmin, fks, raster, tau, rand=2.5 * tau + 4.0)
            if L is None: return x, dict(ok=False, grund="Baustein baut nicht", verlauf=verlauf)
            fl, aktiv = L
            if not fl: return x, dict(ok=False, grund="keine Fotokante an sichtbaren Modellkanten", verlauf=verlauf)
            maske = torch.tensor([k in aktiv for k in INTERN], dtype=torch.float64)
            u = torch.zeros(len(INTERN), dtype=torch.float64, requires_grad=True); opt = torch.optim.Adam([u], lr=lr * vt / vertrauen)
            with torch.no_grad(): g0 = float(sum(f.guete(u * E * maske, kern) for f in fl) / len(fl))
            for _ in range(inner):
                opt.zero_grad(); G = sum(f.guete(u * E * maske, kern) for f in fl) / len(fl); (-G).backward(); opt.step()
                with torch.no_grad(): u.clamp_(-vt, vt)
            with torch.no_grad(): g1 = float(sum(f.guete(u * E * maske, kern) for f in fl) / len(fl)); du = (u * E * maske).numpy()
            if not np.isfinite(g1): return x, dict(ok=False, grund="Guete nicht endlich (Divergenz)", verlauf=verlauf)
            verlauf.append((tau, round(g0, 2), round(g1, 2)))
            if g1 <= g0: break                                                       # linearisiert kein Gewinn mehr -> naechstes tau
            y = nach_innen(x)
            xn = grenzen_anwenden(nach_aussen({k: y[k] + float(du[i]) for i, k in enumerate(INTERN)}, x), zone, dmin)
            if bauen(xn, zone, dmin) is None:
                xn = grenzen_anwenden(nach_aussen({k: y[k] + 0.5 * float(du[i]) for i, k in enumerate(INTERN)}, x), zone, dmin)
                if bauen(xn, zone, dmin) is None: break
            schritt = max(abs(xn[k] - x[k]) / EINHEIT[k] for k in PARAM); x = xn
            if schritt < 0.1: break
    return x, dict(ok=True, verlauf=verlauf)


def exakt(x, zone, dmin, fks, raster=None):
    """EXAKTE Guete der Suche (bruecke_render.kanten_guete, 'kontrast', TAU) gemittelt ueber fks - nicht der weiche Ersatz. -1e9 = baut nicht."""
    import trimesh
    raster = raster or raster_waehlen(); t = bauen(x, zone, dmin)
    if t is None or not fks: return -1e9
    X, eid, _, _ = BR.kanten_modell(t)
    v_, f_ = trimesh.remesh.subdivide_to_size(t.vertices, t.faces, max_edge=1.0); tr = trimesh.Trimesh(v_, f_, process=False)
    res = []
    for fk in fks:
        sp = BR.sichtbare_punkte(tr, X, eid, fk, raster)
        res.append((0.0, 0.0, 0.0, 0, None) if sp is None else BR.kanten_guete(fk, sp[1], sp[2], sp[3], sp[4], BR.TAU, null=True))
    return float(BR.guete_je_foto(res, "kontrast")[0].mean())


def stoeren(x, f, zone, dmin):
    """Startwert-Stoerung um den Faktor (1+f) auf die BAUSTEIN-Masse (Bruestung = Holm - Laufebene, Riegelhoehe = Traufe - Riegel,
    Ganghoehe = Traufe - Laufebene, Neigung, Ueberstand, Pfostenbreite) - keine absoluten Hoehen (30 % von 7 m waeren keine Stoerung, sondern ein anderes Bauwerk)."""
    g = 1.0 + f; y = dict(x)
    h = (x["zt"] - x["zb"]) * g; r = (x["zt"] - x["zr"]) * g; b = (x["zh"] - x["zb"]) * g
    y["zt"] = x["zb"] + h; y["zr"] = y["zt"] - r; y["zh"] = x["zb"] + b
    for k in ("neigung", "ueberstand", "pfosten_breite"): y[k] = x[k] * g
    return grenzen_anwenden(y, zone, dmin)


def aufteilen(n, jeder=3):
    """Holdout = Index % jeder == 0 (>= 1/jeder der Kameras), Rest = Fit."""
    hold = [j for j in range(n) if j % jeder == 0]; return [j for j in range(n) if j not in hold], hold


def feinabgleich(fks, zone, x_such, dmin, log=print, raster=None, kern="tukey", guard=True, holdout_im_fit=False, stoerung=STOERUNG):
    """Stufe NACH der Suche. Rueckgabe (x, bericht). x = x_such, wenn nicht belegt (Bericht status 'fehlt' + Grund), sonst mit angenommenen Parametern.
    guard/holdout_im_fit nur fuer die Gegenproben im Test (Standard: Guard an, Holdout nie im Fit)."""
    t0 = time.time(); raster = raster or raster_waehlen(); tr_i, ho_i = aufteilen(len(fks))
    B = dict(status="fehlt", parameter=list(PARAM), holdout_kameras=ho_i, fit_kameras=tr_i, angenommen=[], je_parameter={})
    if len(ho_i) < 2 or len(tr_i) < 3:
        B["grund"] = f"zu wenige Fotos fuer Holdout ({len(fks)})"; log(f"  Diffrender: {B['grund']} -> Werte der Suche"); return dict(x_such), B
    ftr = [fks[j] for j in (range(len(fks)) if holdout_im_fit else tr_i)]; fho = [fks[j] for j in ho_i]
    laeufe = []
    for f in (0.0,) + tuple(stoerung):
        xs = x_such if f == 0.0 else stoeren(x_such, f, zone, dmin)
        xf, info = fit(xs, zone, dmin, ftr, raster, kern)
        laeufe.append((f, xs, xf, info)); log(f"  Diffrender Start x{1 + f:.1f}: {'ok' if info['ok'] else info['grund']}; " + ", ".join(f"{k} {xf[k]:.3f}" for k in PARAM))
    B["laeufe"] = [dict(stoerung=f, start={k: round(xs[k], 4) for k in PARAM}, ende={k: round(xf[k], 4) for k in PARAM}, ok=info["ok"], grund=info.get("grund"),
                        verlauf=info.get("verlauf")) for f, xs, xf, info in laeufe]
    if not laeufe[0][3]["ok"]:
        B["grund"] = f"Fit divergiert: {laeufe[0][3]['grund']}"; log(f"  Diffrender: {B['grund']} -> Werte der Suche"); return dict(x_such), B
    S = BR.suchraum(zone); x_neu = dict(x_such); x0 = laeufe[0][2]
    for k in PARAM:
        ende = [xf[k] for _, _, xf, info in laeufe if info["ok"]]; spr = max(ende) - min(ende) if len(ende) == len(laeufe) else None
        am_rand = min(abs(x0[k] - S[k][0]), abs(x0[k] - S[k][1])) < 0.5 * EINHEIT[k]
        st = "stabil" if spr is not None and spr <= TOL[k] and not am_rand else "instabil"
        B["je_parameter"][k] = dict(suche=round(x_such[k], 4), fit=round(x0[k], 4), spreizung=None if spr is None else round(spr, 4), status=st,
                                    grund=None if st == "stabil" else ("Rand des Suchraums" if am_rand else f"Startwert-Stoerung: Spreizung {spr} > {TOL[k]}"))
        if st == "stabil": x_neu[k] = x0[k]
    x_neu = grenzen_anwenden(x_neu, zone, dmin)
    h0 = exakt(x_such, zone, dmin, fho, raster)
    if guard:
        # Guard JE PARAMETER (Holdout, einzeln zurueckgesetzt): 27.11. Synthetik - Fit-Fotos aus falscher Bruecke (Holm +0,4): der Gesamt-Holdout stieg trotzdem
        # (810 -> 994), weil Neigung/Ueberstand/Traufe richtig wurden und den falschen Holm ueberdeckten. Ein Parameter bleibt nur, wenn sein Zuruecksetzen auf
        # den Wert der Suche die exakte Holdout-Guete NICHT verbessert.
        h_akt = exakt(x_neu, zone, dmin, fho, raster)
        for k in PARAM:
            if abs(x_neu[k] - x_such[k]) <= 1e-9: continue
            x_r = grenzen_anwenden(dict(x_neu, **{k: x_such[k]}), zone, dmin); h_r = exakt(x_r, zone, dmin, fho, raster)
            if h_r > h_akt:
                B["je_parameter"][k].update(status="verworfen", grund=f"Holdout besser mit dem Wert der Suche ({h_r:.2f} > {h_akt:.2f})"); x_neu, h_akt = x_r, h_r
    h1 = exakt(x_neu, zone, dmin, fho, raster)
    g0, g1 = exakt(x_such, zone, dmin, ftr, raster), exakt(x_neu, zone, dmin, ftr, raster)
    B.update(holdout=dict(suche=round(h0, 3), fit=round(h1, 3)), fit_fotos=dict(suche=round(g0, 3), fit=round(g1, 3)), dauer_s=round(time.time() - t0, 1))
    geaendert = [k for k in PARAM if abs(x_neu[k] - x_such[k]) > 1e-9]
    if not geaendert:
        B["grund"] = "kein Parameter belegt (instabil bei Startwert-Stoerung oder vom Holdout verworfen)"; log(f"  Diffrender: {B['grund']} -> Werte der Suche"); return dict(x_such), B
    if guard and (h1 < h0 or g1 < g0):
        B["grund"] = f"Guard: exakte Guete schlechter (Holdout {h0:.2f} -> {h1:.2f}, Fit-Fotos {g0:.2f} -> {g1:.2f})"
        log(f"  Diffrender: {B['grund']} -> Werte der Suche"); return dict(x_such), B
    B["status"] = "angenommen"; B["angenommen"] = geaendert
    log(f"  Diffrender angenommen [{B['dauer_s']} s]: Holdout {h0:.2f} -> {h1:.2f}, Fit-Fotos {g0:.2f} -> {g1:.2f}; " + ", ".join(f"{k} {x_such[k]:.3f}->{x_neu[k]:.3f}" for k in geaendert))
    return x_neu, B
