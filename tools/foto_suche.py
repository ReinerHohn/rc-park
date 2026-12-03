#!/usr/bin/env python3
"""foto_suche.py - SUCHE VOM FOTO AUS (03.12.2026, Methodenwechsel Nutzer 22:00, PLAN_HANDMODELL_IN_KETTE 'Stand'): Zone grob -> in GUTEN Fotos
(tools/fotowahl.py) die Bauteilkanten in der GANZEN Zone suchen (nicht +-R_M um die Modellkante) -> Tiefen-Sweep + Mehrfoto-Triangulation (>= 3 Fotos)
-> Massliste im Format der Hand-Protokolle (quelle 'auto', Fotos, Streuung). Kein gutes Startmodell noetig: das Startmodell liefert nur das MUSTER
der erwarteten Kanten (Abstaende, Reihenfolge), seine Lage darf um eine gemeinsame Verschiebung daneben liegen.
Synonyme: Kantensuche im Wandbild, Suche ab Foto, grob-dann-fein ohne Startfenster, Fotokanten-Triangulation je Bauteil, Mass vom Foto aus, foto_suche.
Verwandt: (wiederverwendet, nichts doppelt) tools/fotowahl.py (Fotowahl je Bauteil, Kamera Kam, Zone), tools/kanten_tiefe_sweep.py (Idee Tiefen-Sweep der
Kanten), tools/foto_mass.py --tri2d (Peilung senkrechter Kanten aus >= 2 Kameras: hier dieselbe Geometrie in der Ebene u/w), tools/galerie_punkte.py
(entzerrter Streifen je Foto), tools/fassade_fein.py (Wandbild), tools/rueckrechnung.py (Feinschliff/Pruefung danach), tools/bauteil_korrektur.py
(parameter_kandidaten: Masslisten-Parameter + Zone).
OBERSTE REGEL: Gestalt/Mass nur aus Fotokanten - hier ausschliesslich Fotogradienten + SfM-Kameras; keine Wolke/LoD2/DOM1.

ABLAUF suche(zone, kameras, bild_laden, erwartet):
 1. Fotowahl (fotowahl.fotowahl): scharf relativ zum Satz, frontal genug, fein genug, frei, Kamera-Lage -> geordnete Liste + Grund je ausgeschlossenem Foto.
 2. TIEFEN-SWEEP auf der GPU (torch): je Tiefe w (Schritt DW_M ueber w0..w1) jedes Foto auf die Ebene w entzerren (Raster PX_M, Zeile 0 = oben),
    Kantenpixel = |Gradient| >= K_SIGMA x Rauschen (1,4826 x Median|G| des Fotos) UND lokales Maximum quer zur Kante, Lage-Toleranz +-TOL_M.
    Senkrechte Kante bei u: Anteil der Zeilen ihres Hoehenbereichs mit Kantenpixel (je Foto) -> Konsens = Median ueber die Fotos (1-2 schlechte Fotos
    aendern ihn nicht). Fugen im Mauerwerk sind kurz und versetzt -> kleiner Anteil; Bauteilkanten laufen durch. Kandidat = lokales Maximum in (u, w) mit
    Konsens >= LAENGE_MIN (Mehrheit der Kantenlaenge). Waagerechte Kanten genauso mit z. Kreise: Hough je Foto (Gradientenrichtung, Mittelpunkt + Radius
    in der ganzen Zone), Konsens = Median-Anteil des Umfangs.
 3. ZUORDNUNG zum Muster der erwarteten Kanten (Schnittstelle fuer die Bauart, s. u.): Hypothese = gemeinsame Verschiebung s (u bzw. z, je Kreis Mittelpunkt);
    je erwartete Kante der Kandidat naechst p + s; Kosten = RMS der Rest-Abweichungen + VERSCHIEBUNG_GEWICHT x |s| (Gleichstand: kleinere Verschiebung).
    'rolle' aussen/innen: liegt im Abstand <= DOPPEL_M weiter aussen/innen ein weiterer Kandidat (Rahmen + Laibung, Ring), wird der aeussere/innere genommen.
 4. TRIANGULATION je gewaehlter Kante: je Foto Unterpixel-Lage auf der Ebene w* (Median ueber die Zeilen) -> Peilstrahl in der Ebene (u, w) bzw. (z, w)
    von der Kamera -> kleinste Quadrate ueber >= MIN_FOTOS Fotos, Ausreisser > 3 x 1,4826 MAD (mind. TOL_M) raus; ist die Tiefe schlechter bestimmt als der
    Sweep (SE_w > DW_M), gilt w* und die Lage = Median der Fotos. Kreis: Kreisfit je Foto auf w*, Radius = Median, Streuung MAD.
 5. MASS je Parameter + Protokoll {wert, quelle 'auto', methode, fotos, streuung_m, se_m, kanten, ausgeschlossen}.

SCHNITTSTELLE ERWARTETE KANTEN (fuer Punkt (2) 'Kantenwahl aus der Bauart', spaeterer Agent): Liste von dicts, Lage relativ zur Zone (Meter im Zonenrahmen):
  {name, art: 'senkrecht'|'waagerecht'|'kreis', lage: u (senkrecht) | z (waagerecht) | [u, z, r] (kreis), bereich: [a, b] Hoehe bzw. Breite entlang der Kante,
   w: erwartete Tiefe oder None, rolle: 'aussen'|'innen'|None, seite: 'links'|'rechts'|'unten'|'oben' (fuer rolle)}
  Ein Baustein liefert sie ueber ERWARTET_JE_BAUART[bauart](teil) (heute: Kasten/Oeffnung/Kreis/Vorbau aus der Massliste, erwartete_kanten_aus_teil);
  ein Rundbogenfenster koennte Nische + Rahmen + Laibung als getrennte Kanten nennen - dann trennt die Zuordnung Doppelkanten statt 'rolle'.

Aufruf: tools/py tools/foto_suche.py kette modelle/<obj>/objekt.json --nur REGEX --aus DIR [--daten D] [--fotos 12] [--bilder]
        (Masslisten audit/*_auto.json, Parameter wie rueckrechnung; schreibt DIR/foto_suche.json + DIR/<id>.jpg; aendert KEINE Massliste)
Kettenstufe 'foto_suche' (gesamtkette.py, Schalter MIT_FOTO_SUCHE=1, Standard AUS). Test: tools/test_foto_suche.py; Synthetik: tests/synth_foto_suche.py.
rc 0 = mindestens ein Parameter gemessen, 2 = keiner gemessen, 3 = kein Parameter, 1 = Absturz.
"""
import os, sys, json, math, time, re
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)
if HIER not in sys.path: sys.path.insert(0, HIER)
import fotowahl as FW

PX_M = 0.01                 # Rechenraster der entzerrten Zonenbilder [m] (Register: Klasse A)
DW_M = 0.05                 # Tiefenschritt des Sweeps [m] (Register: Klasse A)
K_SIGMA = 3.0               # Kantenpixel ab 3 x Rauschen (Register: Klasse A, 3 Sigma)
TOL_M = 0.02                # Lage-Toleranz einer Kante je Foto (Register: Klasse B)
LAENGE_MIN = 0.5            # Mehrheit der Kantenlaenge (Konsens-Median) (Register: Klasse A)
DOPPEL_M = 0.15             # Doppelkante (Rahmen/Laibung, Ring) bis zu diesem Abstand -> rolle aussen/innen waehlt (Register: Klasse B)
VERSCHIEBUNG_GEWICHT = 0.1  # Gleichstand-Gewicht der gemeinsamen Verschiebung in der Zuordnung (Register: Klasse B)
RAND_M = 1.0                # Zone = Teilkasten + 1 m je Seite (Startmodell bis 1 m daneben) (Register: Klasse B)
MIN_FOTOS = FW.MIN_FOTOS
KREIS_ANTEIL_MAX = 0.98     # Kreis-Hough: Radius hoechstens 0,98 x halbe Zonenbreite (Register: Klasse A, Rechenbereich)
KREIS_KLASSE_REL = 0.03     # Kreis-Hough: Klassenbreite = 3 % des erwarteten Radius (~2 Grad Richtungsfehler) (Register: Klasse B)
KREIS_R_FAKTOR = 2.0        # Kreis-Hough: Radius im Bereich r_erwartet / 2 .. 2 x r_erwartet (Register: Klasse B)


def _dev():
    import torch
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


# ================================================================================================ Fotos auf die GPU
class FotoGPU:
    """Ein Foto (Graubild + optionale Stoermaske) als Ausschnitt um die Zone auf der GPU, mit Kamera k (FW.Kam). Feinere Fotos werden flaechentreu auf ~PX_M
    verkleinert (kein Aliasing). entzerre(zone, U, Z, w) -> (R, ok) torch (nz, nu)."""

    def __init__(self, k, bild, zone, px=PX_M, maske=None, dev=None):
        import torch, cv2
        self.k = k; self.dev = dev or _dev(); self.name = k.name
        ec = []
        for w in (zone["w0"], zone["w1"]):
            for uu in (zone["u0"], zone["u1"]):
                for zz in (zone["z0"], zone["z1"]): ec.append(FW.zone_punkte(zone, uu, zz, w))
        x, y, zc = k.proj(np.array(ec)); ok = zc > 0.3
        if not ok.any(): raise ValueError("Zone hinter der Kamera")
        x0, y0 = int(max(0, np.floor(x[ok].min()) - 4)), int(max(0, np.floor(y[ok].min()) - 4))
        x1, y1 = int(min(bild.shape[1], np.ceil(x[ok].max()) + 5)), int(min(bild.shape[0], np.ceil(y[ok].max()) + 5))
        if x1 - x0 < 8 or y1 - y0 < 8: raise ValueError("Zone ausserhalb des Fotos")
        c = bild[y0:y1, x0:x1].astype(np.float32); m = None if maske is None else maske[y0:y1, x0:x1]
        mpx = FW.geometrie(k, zone)["m_je_px"]; s = mpx / px
        if s < 0.7:
            c = cv2.resize(c, (max(2, int(round(c.shape[1] * s))), max(2, int(round(c.shape[0] * s)))), interpolation=cv2.INTER_AREA)
            if m is not None: m = cv2.resize(m.astype(np.uint8), (c.shape[1], c.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        else: s = 1.0
        self.x0, self.y0, self.s = x0, y0, s
        self.B = torch.from_numpy(c).to(self.dev)[None, None]
        self.M = None if m is None else torch.from_numpy(m.astype(np.float32)).to(self.dev)[None, None]
        T = lambda a: torch.as_tensor(np.asarray(a, float), dtype=torch.float64, device=self.dev)
        self.R, self.t = T(k.R), T(k.t)

    def entzerre(self, P):
        """P torch (..., 3) Weltpunkte (float64) -> (R float32 (...), ok bool (...)) im Foto (bilinear)."""
        import torch
        import torch.nn.functional as Fn
        Xc = P @ self.R.T + self.t; z = Xc[..., 2]; zs = torch.where(z.abs() < 1e-6, torch.full_like(z, 1e-6), z)
        x = Xc[..., 0] / zs; y = Xc[..., 1] / zs; g = 1.0 + self.k.k1 * (x * x + y * y)
        xp = self.k.f * x * g + self.k.cx; yp = self.k.f * y * g + self.k.cy
        xc = (xp - self.x0 + 0.5) * self.s - 0.5; yc = (yp - self.y0 + 0.5) * self.s - 0.5
        h, w = self.B.shape[-2:]
        ok = (z > 0.3) & (xc >= 0) & (xc <= w - 1) & (yc >= 0) & (yc <= h - 1)
        gr = torch.stack([2 * xc / max(w - 1, 1) - 1, 2 * yc / max(h - 1, 1) - 1], -1).float().reshape(1, -1, 1, 2)
        R = Fn.grid_sample(self.B, gr, mode="bilinear", align_corners=True).reshape(P.shape[:-1])
        if self.M is not None:
            st = Fn.grid_sample(self.M, gr, mode="nearest", align_corners=True).reshape(P.shape[:-1]) > 0.5
            ok = ok & ~st
        return R, ok


def raster(zone, px=PX_M):
    uu = np.arange(zone["u0"], zone["u1"] + 1e-9, px); zz = np.arange(zone["z1"], zone["z0"] - 1e-9, -px)
    return uu, zz


def _ebene(zone, uu, zz, w, dev):
    import torch
    T = lambda a: torch.as_tensor(np.asarray(a, float), dtype=torch.float64, device=dev)
    U = T(uu)[None, :, None]; Z = T(zz)[:, None, None]
    return T(zone["O"]) + U * T(zone["eu"]) + Z * T(zone["ez"]) + float(w) * T(zone["en"])


# ================================================================================================ Kantenpixel
def kanten(R, ok, k_sigma=K_SIGMA):
    """Entzerrtes Bild R (nz, nu) -> dict(ev, eh, gx, gz, gm, sig): ev = Kantenpixel einer SENKRECHTEN Kante (|dR/du| lokal maximal in u, >= k sigma),
    eh = waagerecht (|dR/dz| lokal maximal in z), em = Kantenpixel beliebiger Richtung (Kreise). Rauschen sigma = 1,4826 x Median|G| ueber gueltige Pixel."""
    import torch
    gx = torch.zeros_like(R); gz = torch.zeros_like(R)
    gx[:, 1:-1] = 0.5 * (R[:, 2:] - R[:, :-2]); gz[1:-1, :] = 0.5 * (R[:-2, :] - R[2:, :])      # gz positiv = heller nach oben (z waechst nach oben)
    okx = torch.zeros_like(ok); okx[:, 1:-1] = ok[:, 2:] & ok[:, :-2] & ok[:, 1:-1]
    okz = torch.zeros_like(ok); okz[1:-1, :] = ok[2:, :] & ok[:-2, :] & ok[1:-1, :]
    ax, az = gx.abs(), gz.abs()
    def sig(a, m):
        v = a[m]
        return float(1.4826 * v.median()) if v.numel() > 50 else float("inf")
    sx, sz = sig(ax, okx), sig(az, okz); s = max(min(sx, sz), 1e-3)
    lx = torch.zeros_like(ok); lx[:, 1:-1] = (ax[:, 1:-1] >= ax[:, :-2]) & (ax[:, 1:-1] > ax[:, 2:])
    lz = torch.zeros_like(ok); lz[1:-1, :] = (az[1:-1, :] >= az[:-2, :]) & (az[1:-1, :] > az[2:, :])
    ev = okx & lx & (ax >= k_sigma * s); eh = okz & lz & (az >= k_sigma * s)
    gm = torch.sqrt(gx * gx + gz * gz); okm = okx & okz
    # beliebige Richtung: lokales Maximum entlang der staerkeren Achse
    em = okm & (gm >= k_sigma * s) & torch.where(ax >= az, lx, lz)
    return dict(ev=ev, eh=eh, em=em, gx=gx, gz=gz, gm=gm, okx=okx, okz=okz, sig=s)


def _dilat(E, tol_px, dim):
    import torch.nn.functional as Fn
    if tol_px <= 0: return E.float()
    x = E.float()[None, None]
    k = (1, 2 * tol_px + 1) if dim == 1 else (2 * tol_px + 1, 1); p = (0, tol_px) if dim == 1 else (tol_px, 0)
    return Fn.max_pool2d(x, k, stride=1, padding=p)[0, 0]


def _dilat2(E, tol_px):
    import torch.nn.functional as Fn
    return Fn.max_pool2d(E.float()[None, None], 2 * tol_px + 1, stride=1, padding=tol_px)[0, 0] > 0


def linien_anteil(E, ok, bereich_idx, dim, tol_px):
    """Anteil je Spalte (dim=1: senkrechte Kante, Zeilen bereich_idx) bzw. je Zeile (dim=0: waagerecht, Spalten bereich_idx) mit Kantenpixel (+-tol).
    Zellen mit < Haelfte gueltiger Proben -> nan."""
    import torch
    a, b = bereich_idx; D = _dilat(E, tol_px, dim)
    if dim == 1:
        d, o = D[a:b], ok[a:b].float(); n = o.sum(0); s = (d * o).sum(0)
    else:
        d, o = D[:, a:b], ok[:, a:b].float(); n = o.sum(1); s = (d * o).sum(1)
    tot = max(b - a, 1)
    return torch.where(n >= 0.5 * tot, s / n.clamp(min=1), torch.full_like(s, float("nan")))


# ================================================================================================ Sweep + Kandidaten
def _idx(werte, a, b):
    """Indizes [i0, i1) eines aufsteigenden oder absteigenden Rasters fuer den Bereich [a, b]."""
    werte = np.asarray(werte); lo, hi = min(a, b), max(a, b)
    m = np.where((werte >= lo - 1e-9) & (werte <= hi + 1e-9))[0]
    return (int(m.min()), int(m.max()) + 1) if len(m) else (0, 0)


def sweep(zone, fotos, erwartet, px=PX_M, dw=DW_M, tol_m=TOL_M, mit_kreis=None):
    """fotos [FotoGPU]; erwartet [dict]. -> dict(ws, uu, zz, F {name: np (n_w, n_fotos, n)}, kreis {name: kandidaten})."""
    import torch
    dev = fotos[0].dev; uu, zz = raster(zone, px); ws = np.arange(zone["w0"], zone["w1"] + 1e-9, dw)
    tol_px = max(1, int(round(tol_m / px)))
    F = {e["name"]: np.full((len(ws), len(fotos), len(uu) if e["art"] == "senkrecht" else len(zz)), np.nan, np.float32) for e in erwartet if e["art"] != "kreis"}
    KR = {e["name"]: [] for e in erwartet if e["art"] == "kreis"}
    for j, w in enumerate(ws):
        P = _ebene(zone, uu, zz, w, dev); acc = {}
        for i, fo in enumerate(fotos):
            R, ok = fo.entzerre(P); K = kanten(R, ok)
            for e in erwartet:
                if e["art"] == "senkrecht":
                    F[e["name"]][j, i] = linien_anteil(K["ev"], K["okx"], _idx(zz, *e["bereich"]), 1, tol_px).cpu().numpy()
                elif e["art"] == "waagerecht":
                    F[e["name"]][j, i] = linien_anteil(K["eh"], K["okz"], _idx(uu, *e["bereich"]), 0, tol_px).cpu().numpy()
            if KR: acc[i] = kreis_hough(K, uu, zz, px, tol_px, r_erw=next(float(e["lage"][2]) for e in erwartet if e["art"] == "kreis"))
        if KR and acc:
            for e in erwartet:
                if e["art"] == "kreis": KR[e["name"]] += kreis_kandidaten(acc, w, uu, zz, px)
        del P
    return dict(ws=ws, uu=uu, zz=zz, F=F, kreis=KR, tol_px=tol_px)


def kreis_hough(K, uu, zz, px, tol_px, bin_px=2, r_erw=None):
    """Hough je Foto: jeder Kantenpixel (em) stimmt mit seiner Gradientenrichtung fuer Mittelpunkte p +- r g (beide Seiten); Mittelpunkt in der GANZEN Zone,
    Radius r_erw / KREIS_R_FAKTOR .. KREIS_R_FAKTOR x r_erw (hoechstens KREIS_ANTEIL_MAX x halbe Zonenbreite). Echt 03.12. (Uhr f00): ohne Untergrenze
    gewannen 4-cm-'Kreise' der Putz-/Ziffern-Textur (Anteil des kleinen Umfangs 0,5) - der Zufallsanteil waechst mit 1/r.
    -> dict(acc (n_cu, n_cz, n_r) Anteil des Umfangs, radien, bin)."""
    import torch
    import torch.nn.functional as Fn
    em = K["em"]; ys, xs = torch.nonzero(em, as_tuple=True); dev = em.device
    nz, nu = em.shape
    # Klassenbreite mit dem Radius: Richtungsfehler des Gradienten (einige Grad) versetzt den Mittelpunkt um r sin(d) - echt 03.12. (Uhr f00, r 2,5 m = 250 px):
    # mit 2-px-Klassen fielen die Stimmen eines echten Rings auf viele Klassen (Anteil 0,03). Grob suchen, fein misst kreis_messen (Kreisfit je Foto).
    b = max(bin_px, int(round(KREIS_KLASSE_REL * r_erw / px))) if r_erw else bin_px
    ncu, ncz = (nu + b - 1) // b, (nz + b - 1) // b
    rmax = KREIS_ANTEIL_MAX * 0.5 * min(nu, nz); rmin = 2 * b
    if r_erw: rmin, rmax = max(rmin, r_erw / px / KREIS_R_FAKTOR), min(rmax, r_erw / px * KREIS_R_FAKTOR)
    radien = torch.arange(rmin, rmax, b, device=dev, dtype=torch.float32)
    nr = len(radien)
    acc = torch.zeros(ncu * ncz * nr, device=dev, dtype=torch.float32)
    if len(ys) and nr:
        gx5 = Fn.avg_pool2d(K["gx"][None, None], 5, 1, 2)[0, 0]; gz5 = Fn.avg_pool2d(K["gz"][None, None], 5, 1, 2)[0, 0]   # ruhigere Richtung
        g = torch.stack([gx5[ys, xs], -gz5[ys, xs]], -1)          # Bildrichtung (Spalte, Zeile): gz positiv = heller nach OBEN = Zeile kleiner
        g = g / g.norm(dim=-1, keepdim=True).clamp(min=1e-6)
        X = torch.stack([xs.float(), ys.float()], -1)
        for chunk in range(0, nr, 16):
            rr = radien[chunk:chunk + 16]
            for sgn in (1.0, -1.0):
                C = X[:, None, :] + sgn * rr[None, :, None] * g[:, None, :]          # (N, R, 2)
                cu = (C[..., 0] / b).round().long(); cz = (C[..., 1] / b).round().long()
                ri = torch.arange(chunk, chunk + len(rr), device=dev)[None, :].expand_as(cu)
                m = (cu >= 0) & (cu < ncu) & (cz >= 0) & (cz < ncz)
                idx = (cu[m] * ncz + cz[m]) * nr + ri[m]
                acc.index_add_(0, idx, torch.ones_like(idx, dtype=torch.float32))
    A = acc.reshape(ncu, ncz, nr)
    A = 27 * Fn.avg_pool3d(A[None, None], 3, stride=1, padding=1)[0, 0]     # Summe +-1 Klasse in Mittelpunkt und Radius (Stimmen eines Rings zusammen)
    umfang = 2 * math.pi * radien / 1.0                                      # Kantenpixel je Umlauf ~ Umfang in Rasterpixeln (lokales Maximum je Achse)
    return dict(acc=A / umfang.clamp(min=1)[None, None, :], radien=radien, bin=b, E=_dilat2(em, tol_px), ok=K["okx"] & K["okz"])


def kreis_kandidaten(acc, w, uu, zz, px, n_max=8, n_winkel=180):
    """Grob: Konsens (Median ueber die Fotos) der Hough-Stimmen je Umfang -> bis n_max lokale Maxima (nur Suchhilfe, keine Schwelle).
    Fein + Urteil: je Grob-Kreis alle Hypothesen +-1 Klasse in Mittelpunkt und Radius (1-px-Schritt); je Foto UMFANGSANTEIL = Anteil von n_winkel
    Richtungen mit Kantenpixel (+-TOL) auf dem Kreis; Konsens = Median ueber die Fotos; Kandidat, wenn >= LAENGE_MIN (Mehrheit des Umfangs, wie bei Linien).
    -> [dict(u, z, r, w, c)]"""
    import torch
    import torch.nn.functional as Fn
    if len(acc) < MIN_FOTOS: return []
    S = torch.stack([a["acc"] for a in acc.values()]); C = S.median(0).values
    mx = Fn.max_pool3d(C[None, None], 5, stride=1, padding=2)[0, 0]
    pk = torch.nonzero((C >= mx) & (C > 0))
    if not len(pk): return []
    v = C[pk[:, 0], pk[:, 1], pk[:, 2]]; o = torch.argsort(v, descending=True)[:n_max]
    a0 = next(iter(acc.values())); b = a0["bin"]; dev = C.device
    E = torch.stack([a["E"] for a in acc.values()]).float(); OK = torch.stack([a["ok"] for a in acc.values()]).float()   # (n, nz, nu)
    nz, nu = E.shape[-2:]
    d = torch.arange(-b, b + 1, device=dev, dtype=torch.float32)
    DU, DZ, DR = torch.meshgrid(d, d, d, indexing="ij"); DU, DZ, DR = DU.reshape(-1), DZ.reshape(-1), DR.reshape(-1)
    t = torch.linspace(0, 2 * math.pi, n_winkel + 1, device=dev)[:-1]; ct, st = torch.cos(t), torch.sin(t)
    out = []
    for q in o.tolist():
        iu, iz, ir = pk[q].tolist()
        cx = iu * b + DU; cy = iz * b + DZ; r = float(a0["radien"][ir]) + DR                      # Rasterpixel (Spalte, Zeile)
        X = (cx[:, None] + r[:, None] * ct[None]).round().long(); Y = (cy[:, None] + r[:, None] * st[None]).round().long()
        innen = (X >= 0) & (X < nu) & (Y >= 0) & (Y < nz); Xc, Yc = X.clamp(0, nu - 1), Y.clamp(0, nz - 1)
        e = E[:, Yc, Xc] * innen; g = OK[:, Yc, Xc] * innen                                      # (n, H, W)
        gn = g.sum(-1); ant = torch.where(gn >= 0.5 * n_winkel, e.sum(-1) / gn.clamp(min=1), torch.full_like(gn, float("nan")))
        med = ant.nanmedian(0).values; med = torch.nan_to_num(med, nan=-1.0); h = int(med.argmax()); c = float(med[h])
        if c < LAENGE_MIN: continue
        out.append(dict(u=float(uu[0] + float(cx[h]) * px), z=float(zz[0] - float(cy[h]) * px), r=float(r[h]) * px, w=float(w), c=round(c, 3)))
    return out


def linien_kandidaten(F, ws, achse, min_fotos=MIN_FOTOS):
    """F (n_w, n_fotos, n) -> Konsens C = Median ueber Fotos (mind. min_fotos gueltig) -> lokale Maxima in (w, Lage) mit C >= LAENGE_MIN.
    -> [dict(lage, w, c, n_fotos)] (Lage/Tiefe per Parabel verfeinert), dazu C."""
    with np.errstate(all="ignore"):
        n = np.sum(np.isfinite(F), 1); C = np.where(n >= min_fotos, np.nanmedian(np.where(np.isfinite(F), F, np.nan), 1), np.nan)
    Cz = np.nan_to_num(C, nan=-1.0); out = []
    for j in range(C.shape[0]):
        for i in range(C.shape[1]):
            c = Cz[j, i]
            if c < LAENGE_MIN: continue
            nb = Cz[max(0, j - 1):j + 2, max(0, i - 2):i + 3]
            if c < nb.max(): continue
            di = 0.0
            if 0 < i < C.shape[1] - 1:
                a, b_ = Cz[j, i - 1], Cz[j, i + 1]; den = a - 2 * c + b_
                di = float(np.clip(0.5 * (a - b_) / den, -0.5, 0.5)) if den < 0 else 0.0
            dj = 0.0
            if 0 < j < C.shape[0] - 1:
                a, b_ = Cz[j - 1, i], Cz[j + 1, i]; den = a - 2 * c + b_
                dj = float(np.clip(0.5 * (a - b_) / den, -0.5, 0.5)) if den < 0 else 0.0
            lage = float(np.interp(i + di, np.arange(len(achse)), achse)); w = float(np.interp(j + dj, np.arange(len(ws)), ws))
            out.append(dict(lage=lage, w=w, c=round(float(c), 3), n_fotos=int(n[j, i])))
    # gleiche Kante bei mehreren Tiefen zusammenfassen: gleiche Lage (+-2 TOL) und dazwischen durchgehend Konsens >= LAENGE_MIN (ein Grat in w = frontale
    # Fotos sehen die Tiefe kaum) -> nur der beste Punkt; getrennte Tiefen derselben Lage (Vorbau-Ecke vorn / Wandanschluss) bleiben zwei Kandidaten
    out.sort(key=lambda d: -d["c"]); fin = []
    def grat(d, e):
        i = int(np.argmin(np.abs(np.asarray(achse) - 0.5 * (d["lage"] + e["lage"])))); j0, j1 = sorted(int(np.argmin(np.abs(ws - x))) for x in (d["w"], e["w"]))
        return bool((Cz[j0:j1 + 1, max(0, i - 1):i + 2].max(1) >= LAENGE_MIN).all())
    for d in out:
        if any(abs(d["lage"] - e["lage"]) < 2 * TOL_M and (abs(d["w"] - e["w"]) < 3 * DW_M or grat(d, e)) for e in fin): continue
        fin.append(d)
    return sorted(fin, key=lambda d: d["lage"]), C


# ================================================================================================ Zuordnung zum Muster
def zuordnen(erwartet, kand):
    """erwartet [dict] (gleiche Art), kand {name: [kandidaten]} -> (wahl {name: kandidat}, info). Hypothesen = gemeinsame Verschiebung s aus jedem Kandidaten;
    je Kante der naechste Kandidat zu p + s (Tiefe: w-Rest gegen erwartete Tiefe mit gemeinsamer Tiefenverschiebung); Kosten RMS + Gewicht x |s|."""
    E = [e for e in erwartet if kand.get(e["name"])]
    if len(E) < len(erwartet): return None, dict(grund="keine Kandidaten fuer " + ", ".join(e["name"] for e in erwartet if not kand.get(e["name"])))
    pos = lambda e: (np.asarray(e["lage"], float)[:2] if e["art"] == "kreis" else np.array([float(e["lage"])]))
    cpos = lambda c: (np.array([c["u"], c["z"]]) if "u" in c else np.array([c["lage"]]))
    hyp = []
    for e in E:
        for c in kand[e["name"]]:
            s = cpos(c) - pos(e); sw = (c["w"] - e["w"]) if e.get("w") is not None else 0.0
            hyp.append((s, sw))
    best = None
    for s, sw in hyp:
        wahl, res = {}, []
        for e in E:
            def d(c):
                r = cpos(c) - pos(e) - s; q = float(r @ r)
                if e["art"] == "kreis": q += (c["r"] - float(e["lage"][2])) ** 2
                if e.get("w") is not None: q += (c["w"] - e["w"] - sw) ** 2
                return q
            c = min(kand[e["name"]], key=d); wahl[e["name"]] = c; res.append(d(c))
        kosten = math.sqrt(float(np.mean(res))) + VERSCHIEBUNG_GEWICHT * (float(np.linalg.norm(s)) + abs(sw))
        # Reihenfolge erhalten (senkrecht/waagerecht): erwartete Ordnung = gefundene Ordnung
        lin = [e for e in E if e["art"] != "kreis"]
        if len(lin) > 1:
            o1 = [e["name"] for e in sorted(lin, key=lambda e: float(e["lage"]))]; o2 = [e["name"] for e in sorted(lin, key=lambda e: wahl[e["name"]]["lage"])]
            if o1 != o2 or len({id(wahl[e["name"]]) for e in lin}) < len(lin): continue
        if best is None or kosten < best[0]: best = (kosten, wahl, s, sw)
    if best is None: return None, dict(grund="keine Zuordnung erhaelt die Reihenfolge der erwarteten Kanten")
    kosten, wahl, s, sw = best
    # rolle aussen/innen: Doppelkante bis DOPPEL_M
    for e in E:
        if not e.get("rolle"): continue
        c = wahl[e["name"]]
        if e["art"] == "kreis":
            nah = [k for k in kand[e["name"]] if math.hypot(k["u"] - c["u"], k["z"] - c["z"]) < DOPPEL_M and abs(k["r"] - c["r"]) <= DOPPEL_M and abs(k["w"] - c["w"]) <= DOPPEL_M]
            wahl[e["name"]] = (max if e["rolle"] == "aussen" else min)(nah, key=lambda k: k["r"])
        else:
            aussen_klein = e.get("seite") in ("links", "unten")
            nah = [k for k in kand[e["name"]] if abs(k["lage"] - c["lage"]) <= DOPPEL_M and abs(k["w"] - c["w"]) <= DOPPEL_M]   # Doppelkante = gleiche Schicht (Rahmen/Laibung vorn)
            klein = (e["rolle"] == "aussen") == aussen_klein
            wahl[e["name"]] = (min if klein else max)(nah, key=lambda k: k["lage"])
    return wahl, dict(kosten=round(kosten, 4), verschiebung=[round(float(x), 3) for x in np.atleast_1d(s)], verschiebung_w=round(float(sw), 3))


# ================================================================================================ Triangulation
def _strahl_ls(cams, obs, w_fest=None):
    """Peilstrahlen in einer Ebene (Lage, Tiefe): Kamera (a_i, b_i), Punkt (x_i, w*) -> kleinste Quadrate (x, w) + Reste je Strahl [m]."""
    A, y = [], []
    for (ca, cb), (x, wst) in zip(cams, obs):
        d = np.array([x - ca, wst - cb]); d /= max(np.linalg.norm(d), 1e-9); n = np.array([-d[1], d[0]])
        A.append(n); y.append(n @ np.array([ca, cb]))
    A = np.array(A); y = np.array(y)
    if w_fest is not None:
        x = np.array([(yy - a[1] * w_fest) / a[0] if abs(a[0]) > 1e-9 else np.nan for a, yy in zip(A, y)])
        return np.array([np.nanmedian(x), w_fest]), A @ np.array([np.nanmedian(x), w_fest]) - y, None
    X, *_ = np.linalg.lstsq(A, y, rcond=None); r = A @ X - y
    try: cov = np.linalg.inv(A.T @ A)
    except np.linalg.LinAlgError: cov = None
    return X, r, cov


def linie_messen(zone, fotos, e, cand, px=PX_M, tol_m=TOL_M, dw=DW_M):
    """Gewaehlte Linie (Kandidat lage/w) je Foto unterpixelgenau auf w* messen (Median ueber die Zeilen) -> Triangulation. -> dict"""
    import torch
    dev = fotos[0].dev; sen = e["art"] == "senkrecht"; w = cand["w"]; tol_px = max(1, int(round(tol_m / px)))
    a, b = e["bereich"]; L = cand["lage"]; halb = tol_m + 3 * px
    if sen:
        uu = np.arange(L - halb, L + halb + 1e-9, px); zz = np.arange(max(a, b), min(a, b) - 1e-9, -px)
    else:
        uu = np.arange(min(a, b), max(a, b) + 1e-9, px); zz = np.arange(L + halb, L - halb - 1e-9, -px)
    P = _ebene(zone, uu, zz, w, dev); achse = uu if sen else zz
    cams, obs, je = [], [], {}
    for fo in fotos:
        R, ok = fo.entzerre(P); K = kanten(R, ok)
        G = (K["gx"] if sen else K["gz"]).abs(); E = K["ev"] if sen else K["eh"]
        if not sen: G, E = G.T, E.T                                           # Zeilen = entlang der Kante
        Gn, En = G.cpu().numpy(), E.cpu().numpy(); lagen = []
        for r in range(Gn.shape[0]):
            ii = np.where(En[r])[0]
            if not len(ii): continue
            i = ii[np.argmin(np.abs(achse[ii] - L))]
            if abs(achse[i] - L) > tol_m + 0.5 * px or i == 0 or i == len(achse) - 1: continue
            g0, g1, g2 = Gn[r, i - 1], Gn[r, i], Gn[r, i + 1]; den = g0 - 2 * g1 + g2
            di = float(np.clip(0.5 * (g0 - g2) / den, -0.5, 0.5)) if den < 0 else 0.0
            lagen.append(float(np.interp(i + di, np.arange(len(achse)), achse)))
        if len(lagen) < max(3, 0.5 * LAENGE_MIN * Gn.shape[0]): je[fo.name] = dict(grund=f"Kante nur in {len(lagen)} von {Gn.shape[0]} Zeilen"); continue
        x = float(np.median(lagen))
        C = fo.k.C - zone["O"]; ca = float(C @ (zone["eu"] if sen else zone["ez"])); cb = float(C @ zone["en"])
        cams.append((ca, cb)); obs.append((x, w)); je[fo.name] = dict(lage_w=round(x, 4), zeilen=len(lagen))
    namen = [n for n in je if "lage_w" in je[n]]
    if len(namen) < MIN_FOTOS: return dict(urteil="kein Mass", grund=f"nur {len(namen)} Fotos mit Kante < {MIN_FOTOS}", je_foto=je)
    keep = np.ones(len(namen), bool)
    for _ in range(3):
        X, _, cov = _strahl_ls([c for c, k in zip(cams, keep) if k], [o for o, k in zip(obs, keep) if k])
        A = []
        for (ca, cb), (x, wst) in zip(cams, obs):
            d = np.array([x - ca, wst - cb]); d /= max(np.linalg.norm(d), 1e-9); A.append((np.array([-d[1], d[0]]), np.array([ca, cb])))
        res = np.array([n @ (X - c) for n, c in A]); med = np.median(np.abs(res[keep]))
        grenze = max(3 * 1.4826 * med, tol_m); neu = np.abs(res) <= grenze
        if neu.sum() < MIN_FOTOS or (neu == keep).all(): break
        keep = neu
    n = int(keep.sum()); sig = float(np.sqrt(np.sum(res[keep] ** 2) / max(n - 2, 1)))
    se = np.sqrt(np.diag(cov)) * sig if cov is not None else np.array([np.inf, np.inf])
    modus = "trianguliert"
    if not np.isfinite(se[1]) or se[1] > dw or n < 4:
        X, r_, _ = _strahl_ls([c for c, k in zip(cams, keep) if k], [o for o, k in zip(obs, keep) if k], w_fest=w)
        xs = np.array([o[0] for o, k in zip(obs, keep) if k]); sig = float(1.4826 * np.median(np.abs(xs - X[0]))) if n > 1 else 0.0
        se = np.array([sig / math.sqrt(n), float("nan")]); modus = f"Tiefe aus dem Sweep (w* {w:.2f}; Triangulation SE_w > {dw} m)"
    for nm, k in zip(namen, keep):
        je[nm]["rest_m"] = round(float(res[namen.index(nm)]), 4); je[nm]["genutzt"] = bool(k)
    return dict(urteil="gemessen", lage=round(float(X[0]), 4), w=round(float(X[1]), 4), se_m=round(float(se[0]), 4),
                se_w=None if not np.isfinite(se[1]) else round(float(se[1]), 4), streuung_m=round(sig, 4), n_fotos=n, modus=modus,
                fotos=[nm for nm, k in zip(namen, keep) if k], je_foto=je)


def kreis_messen(zone, fotos, e, cand, px=PX_M, tol_m=TOL_M):
    """Kreis (u, z, r, w*) je Foto: Kantenpixel im Ring +-tol (+1 px) -> algebraischer Kreisfit (Kasa) -> Radius/Mittelpunkt je Foto, Median + MAD."""
    import torch
    dev = fotos[0].dev; w = cand["w"]; r0 = cand["r"]; ra = r0 + tol_m + 3 * px
    zl = dict(zone, u0=cand["u"] - ra, u1=cand["u"] + ra, z0=cand["z"] - ra, z1=cand["z"] + ra)
    uu, zz = raster(zl, px); P = _ebene(zone, uu, zz, w, dev); U, Z = np.meshgrid(uu, zz)
    je = {}; rr = []; cc = []
    for fo in fotos:
        R, ok = fo.entzerre(P); K = kanten(R, ok); em = K["em"].cpu().numpy()
        d = np.hypot(U - cand["u"], Z - cand["z"]); m = em & (np.abs(d - r0) <= tol_m + px)
        frei = ok.cpu().numpy() & (np.abs(d - r0) <= px)
        if m.sum() < 20: je[fo.name] = dict(grund=f"nur {int(m.sum())} Kantenpixel am Kreis"); continue
        x, y = U[m], Z[m]; A = np.c_[2 * x, 2 * y, np.ones_like(x)]; b = x * x + y * y
        (cu, cz, c0), *_ = np.linalg.lstsq(A, b, rcond=None); r = math.sqrt(max(c0 + cu * cu + cz * cz, 0.0))
        anteil = float(m.sum()) / max(2 * math.pi * r0 / px, 1)
        if anteil < 0.5 * LAENGE_MIN: je[fo.name] = dict(grund=f"Kreis nur zu {anteil:.2f} belegt"); continue
        je[fo.name] = dict(r=round(r, 4), u=round(cu, 4), z=round(cz, 4), anteil=round(anteil, 3)); rr.append(r); cc.append((cu, cz))
    namen = [n for n in je if "r" in je[n]]
    if len(namen) < MIN_FOTOS: return dict(urteil="kein Mass", grund=f"nur {len(namen)} Fotos mit Kreis < {MIN_FOTOS}", je_foto=je)
    # Tiefe des Kreises: Mittelpunkt je Foto auf der Ebene w = Peilpunkt -> Peilstrahlen in (u, w) triangulieren (wie linie_messen); bei guter Tiefe
    # (SE_w <= DW_M) Radius je Foto auf w* umrechnen (Zentralprojektion: r* = r (c_w - w*) / (c_w - w)), sonst bleibt w aus dem Sweep (Modus nennt es).
    kam = {fo.name: fo.k for fo in fotos}; CW = {}
    for nm in namen:
        C = kam[nm].C - zone["O"]; CW[nm] = (float(C @ zone["eu"]), float(C @ zone["en"]))
    Xs, rest, cov = _strahl_ls([CW[nm] for nm in namen], [(je[nm]["u"], w) for nm in namen])
    sig = float(np.sqrt(np.sum(rest ** 2) / max(len(namen) - 2, 1))); se_w = float(np.sqrt(cov[1, 1]) * sig) if cov is not None else float("inf")
    modus = "Kreisfit je Foto auf w* (Tiefe aus dem Sweep)"
    if np.isfinite(se_w) and se_w <= DW_M and len(namen) >= 4:
        w_neu = float(Xs[1]); rr = [je[nm]["r"] * (CW[nm][1] - w_neu) / (CW[nm][1] - w) for nm in namen]
        for nm, x in zip(namen, rr): je[nm]["r_auf_w"] = round(x, 4)
        modus = f"Kreisfit je Foto, Tiefe trianguliert (w {w:.2f} -> {w_neu:.3f}, SE_w {se_w:.3f})"; w = w_neu
    rr = np.array(rr); med = float(np.median(rr)); mad = float(1.4826 * np.median(np.abs(rr - med)))
    keep = np.abs(rr - med) <= max(3 * mad, tol_m); n = int(keep.sum()); r = float(np.median(rr[keep])); mad = float(1.4826 * np.median(np.abs(rr[keep] - r)))
    cu, cz = np.median(np.array(cc)[keep], 0)
    for nm, k in zip(namen, keep): je[nm]["genutzt"] = bool(k)
    return dict(urteil="gemessen", r=round(r, 4), u=round(float(cu), 4), z=round(float(cz), 4), w=round(w, 4), se_w=round(se_w, 4) if np.isfinite(se_w) else None,
                streuung_m=round(mad, 4), se_m=round(mad / math.sqrt(n), 4), n_fotos=n, modus=modus, fotos=[nm for nm, k in zip(namen, keep) if k], je_foto=je)


# ================================================================================================ Gesamte Suche
def suche(zone, kameras, bild_laden, erwartet, maske_laden=None, n_fotos=None, px=PX_M, dw=DW_M, fotowahl_an=True, protokoll=None):
    """Hauptfunktion. kameras {name: FW.Kam}; erwartet [dict] (Schnittstelle s. Modulkopf). -> dict(fotowahl, kanten {name: Messung}, kandidaten, zuordnung)."""
    t0 = time.time()
    if fotowahl_an:
        FWR = FW.fotowahl(kameras, zone, bild_laden, maske_laden, n_max=n_fotos)
    else:
        FWR = dict(gewaehlt=list(kameras)[:n_fotos] if n_fotos else list(kameras), ausgeschlossen={}, je_foto={}, genug=len(kameras) >= MIN_FOTOS)
    out = dict(fotowahl=dict(gewaehlt=FWR["gewaehlt"], ausgeschlossen=FWR["ausgeschlossen"], je_foto=FWR.get("je_foto"), konstanten=FWR.get("konstanten")))
    if len(FWR["gewaehlt"]) < MIN_FOTOS:
        out.update(urteil="kein Mass", grund=f"{len(FWR['gewaehlt'])} gute Fotos < {MIN_FOTOS}"); return out
    fotos = []
    for nm in FWR["gewaehlt"]:
        b = bild_laden(nm)
        if b is None: continue
        try: fotos.append(FotoGPU(kameras[nm], b, zone, px, maske_laden(nm) if maske_laden else None))
        except ValueError as ex: out["fotowahl"]["ausgeschlossen"][nm] = str(ex)
    S = sweep(zone, fotos, erwartet, px, dw)
    kand = {}
    for e in erwartet:
        if e["art"] == "kreis": kand[e["name"]] = S["kreis"][e["name"]]
        else: kand[e["name"]], _ = linien_kandidaten(S["F"][e["name"]], S["ws"], S["uu"] if e["art"] == "senkrecht" else S["zz"])
    out["kandidaten"] = {k: v[:40] for k, v in kand.items()}
    erg = {}; zu = {}
    for art in ("senkrecht", "waagerecht", "kreis"):
        E = [e for e in erwartet if e["art"] == art]
        if not E: continue
        wahl, info = zuordnen(E, kand); zu[art] = info
        if wahl is None:
            for e in E: erg[e["name"]] = dict(urteil="kein Mass", grund=info.get("grund"))
            continue
        for e in E:
            c = wahl[e["name"]]
            erg[e["name"]] = dict(kreis_messen(zone, fotos, e, c, px) if art == "kreis" else linie_messen(zone, fotos, e, c, px, dw=dw), kandidat=c)
    out.update(kanten=erg, zuordnung=zu, sekunden=round(time.time() - t0, 1), urteil="gemessen" if any(v.get("urteil") == "gemessen" for v in erg.values()) else "kein Mass")
    out["_fotos"] = fotos; out["_sweep"] = S
    return out


# ================================================================================================ Erwartete Kanten aus der Massliste (Kette)
def erwartete_kanten_aus_teil(teil, pfad, familie, w_bezug=0.0):
    """Massliste-Teil (dict) + Parameterpfad -> (erwartete Kanten, Teilkasten [u0, u1, z0, z1], rechner(kanten) -> (wert, se, streuung, fotos)).
    Generisch nach Feldern, nicht nach Namen: Kreis (d_aussen/d_innen + u/z), Oeffnung (breite + u + kasten), Kasten (u0/u1/z0/z1), Vorbau (ausladung)."""
    k = str(pfad).split("/")[-1]
    def lin(n, art, lage, bereich, w=None, rolle=None, seite=None):
        return dict(name=n, art=art, lage=float(lage), bereich=[float(bereich[0]), float(bereich[1])], w=w, rolle=rolle, seite=seite)
    def senk_paar(u0, u1, z0, z1, w=None, rolle=None):
        return [lin("links", "senkrecht", u0, (z0, z1), w, rolle, "links"), lin("rechts", "senkrecht", u1, (z0, z1), w, rolle, "rechts")]
    if k in ("d_aussen", "d_innen") and all(isinstance(teil.get(x), (int, float)) for x in ("u", "z")):
        r = 0.5 * float(teil[k]); E = [dict(name="kreis", art="kreis", lage=[float(teil["u"]), float(teil["z"]), r], w=None, rolle="aussen" if k == "d_aussen" else "innen")]
        return E, [teil["u"] - r, teil["u"] + r, teil["z"] - r, teil["z"] + r], lambda K: _wert_kreis(K)
    if k == "ausladung" and all(isinstance(teil.get(x), (int, float)) for x in ("u0", "u1", "z0", "z1")):
        u0, u1, z0, z1 = (float(teil[x]) for x in ("u0", "u1", "z0", "z1")); v = float(teil.get("kanten_mass", {}).get("ausladung", teil.get("ausladung", 0.0)))
        E = senk_paar(u0, u1, z0, z1, w=w_bezug + v)
        return E, [u0, u1, z0, z1], lambda K: _wert_tiefe(K, w_bezug)
    if k == "breite" and isinstance(teil.get("u"), (int, float)) and isinstance(teil.get("kasten"), list):
        b = float(teil["breite"]); u = float(teil["u"]); ka = teil["kasten"]; zo = float(teil.get("kaempfer") or ka[3])
        E = senk_paar(u - b / 2, u + b / 2, ka[2], zo, w=0.0, rolle="innen")   # Oeffnung beginnt in der Wandflaeche (beide Kanten gleiche Tiefe; gemeinsame Tiefenverschiebung erlaubt)
        return E, [u - b / 2, u + b / 2, ka[2], ka[3]], lambda K: _wert_abstand(K, "links", "rechts")
    if all(isinstance(teil.get(x), (int, float)) for x in ("u0", "u1", "z0", "z1")):
        u0, u1, z0, z1 = (float(teil[x]) for x in ("u0", "u1", "z0", "z1")); zo = float((teil.get("bogen") or {}).get("kaempfer") or z1)
        E = senk_paar(u0, u1, z0, zo, rolle="aussen")
        if k in ("u0", "u1"): return E, [u0, u1, z0, z1], (lambda K, s=("links" if k == "u0" else "rechts"): _wert_lage(K, s))
        if k in ("breite", "b"): return E, [u0, u1, z0, z1], lambda K: _wert_abstand(K, "links", "rechts")
    return None, None, None


def _wert_lage(K, n):
    m = K.get(n) or {}
    if m.get("urteil") != "gemessen": return None
    return dict(wert=m["lage"], se_m=m["se_m"], streuung_m=m["streuung_m"], fotos=m["fotos"], n_fotos=m["n_fotos"])


def _wert_abstand(K, a, b):
    ma, mb = K.get(a) or {}, K.get(b) or {}
    if ma.get("urteil") != "gemessen" or mb.get("urteil") != "gemessen": return None
    return dict(wert=round(mb["lage"] - ma["lage"], 4), se_m=round(math.hypot(ma["se_m"], mb["se_m"]), 4), streuung_m=round(math.hypot(ma["streuung_m"], mb["streuung_m"]), 4),
                fotos=sorted(set(ma["fotos"]) | set(mb["fotos"])), n_fotos=min(ma["n_fotos"], mb["n_fotos"]))


def _wert_kreis(K):
    m = K.get("kreis") or {}
    if m.get("urteil") != "gemessen": return None
    return dict(wert=round(2 * m["r"], 4), se_m=round(2 * m["se_m"], 4), streuung_m=round(2 * m["streuung_m"], 4), fotos=m["fotos"])


def _wert_tiefe(K, w_bezug):
    # Tiefe ist nur gemessen, wenn BEIDE Kanten trianguliert sind (Peilstrahlen schneiden sich); Sweep-Tiefe frontaler Fotos ist kein Mass
    # (echt 03.12. Vorbau f00: eine Seite nur Sweep, die andere aus 4 Fotos -> 1,86 statt 1,30; 'Ausladung braucht Schraegsichten').
    ms = [m for m in (K.get("links") or {}, K.get("rechts") or {}) if m.get("urteil") == "gemessen" and m.get("se_w") is not None]
    if len(ms) < 2: return None
    ws = np.array([m["w"] for m in ms]); se = np.array([m["se_w"] for m in ms])
    wgt = 1 / np.maximum(se, 1e-4) ** 2; w = float((ws * wgt).sum() / wgt.sum())
    return dict(wert=round(w - w_bezug, 4), se_m=round(float(1 / math.sqrt(wgt.sum())), 4), streuung_m=round(float(np.std(ws)) if len(ws) > 1 else float(se[0]), 4),
                fotos=sorted(set().union(*[m["fotos"] for m in ms])))


ERWARTET_JE_BAUART = {"teil": erwartete_kanten_aus_teil}   # Punkt (2): Bausteine tragen hier ihre Kantenliste ein (Bauart -> Funktion(teil, pfad, familie))


# ================================================================================================ Bild
def bild(out, e_liste, zone, ziel, start=None, n=6, px=PX_M):
    """Kontrollbild: je Foto (bis n) das entzerrte Zonenbild auf der Tiefe der gewaehlten Kante(n), gruen = gefundene Kante, rot = Startmodell (erwartet)."""
    import cv2
    fotos = out.get("_fotos") or []; K = out.get("kanten") or {}
    ws = [m.get("w") for m in K.values() if m.get("urteil") == "gemessen"]; w = float(np.median(ws)) if ws else zone["w_ref"]
    uu, zz = raster(zone, px); P = _ebene(zone, uu, zz, w, fotos[0].dev) if fotos else None; tafeln = []
    ui = lambda u: int(round((u - uu[0]) / px)); zi = lambda z: int(round((zz[0] - z) / px))
    for fo in fotos[:n]:
        R, ok = fo.entzerre(P); g = R.cpu().numpy(); okn = ok.cpu().numpy()
        lo, hi = np.percentile(g[okn], [1, 99]) if okn.any() else (0, 255)
        im = cv2.cvtColor(np.clip((g - lo) / max(hi - lo, 1) * 255, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR); im[~okn] //= 3
        for e in e_liste:
            m = K.get(e["name"]) or {}
            for farbe, q in (((0, 0, 255), e), ((0, 255, 0), m if m.get("urteil") == "gemessen" else None)):
                if q is None: continue
                if e["art"] == "senkrecht":
                    x = ui(q["lage"]); a, b = e["bereich"]; cv2.line(im, (x, zi(max(a, b))), (x, zi(min(a, b))), farbe, 1)
                elif e["art"] == "waagerecht":
                    y = zi(q["lage"]); a, b = e["bereich"]; cv2.line(im, (ui(min(a, b)), y), (ui(max(a, b)), y), farbe, 1)
                else:
                    c = (q["lage"] if q is e else [q["u"], q["z"], q["r"]]); cv2.circle(im, (ui(c[0]), zi(c[1])), int(round(c[2] / px)), farbe, 1)
        cv2.putText(im, fo.name[-22:], (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
        tafeln.append(im)
    if not tafeln: return None
    h = max(t.shape[0] for t in tafeln); tafeln = [cv2.copyMakeBorder(t, 0, h - t.shape[0], 0, 4, cv2.BORDER_CONSTANT) for t in tafeln]
    B = np.hstack(tafeln)
    if B.shape[1] > 3000: B = cv2.resize(B, (3000, int(B.shape[0] * 3000 / B.shape[1])), interpolation=cv2.INTER_AREA)
    cv2.imwrite(ziel, B, [cv2.IMWRITE_JPEG_QUALITY, 88]); return ziel


# ================================================================================================ Kette (echte Fotos)
def kameras_objekt(objp, daten=None):
    """kanten/kam.json der Kette + K-Dateien (rms_px, bild_datei) -> ({name: Kam}, bild_laden, maske_laden)."""
    import cv2, pfade as PF
    od = os.path.dirname(os.path.abspath(objp)); obj = json.load(open(objp)); nm_obj = os.path.basename(od)
    daten = daten or os.path.join("/media/oem/scan/rc-park_daten", nm_obj)
    K = json.load(open(os.path.join(daten, "kanten", "kam.json")))
    root = os.path.dirname(os.path.dirname(od)); fd = os.path.join(root, obj.get("fotos_dir", ""))
    kk = {}
    def kdat(n):
        if n not in kk:
            p = os.path.join(od, "messprotokoll", f"K-{n}.json")
            try: kk[n] = json.load(open(p)).get("kamera") or {}
            except Exception: kk[n] = {}
        return kk[n]
    kams = {}
    for f, k in K.items():
        n = os.path.splitext(f)[0]; q = kdat(n)
        kams[n] = FW.Kam.aus_kamjson(n, k, rms_px=q.get("rms_px"), guete=(q.get("sfm_guete") or {}).get("klasse"))
    cache = {}
    def bild_laden(n):
        if n in cache: return cache[n]
        p = os.path.join(fd, n + ".jpg")
        if not os.path.exists(p): p = (PF.foto_aus_k(kdat(n)) or [None])[0]
        b = cv2.imread(p, cv2.IMREAD_GRAYSCALE) if p else None
        if b is not None and (b.shape[1], b.shape[0]) != (kams[n].W, kams[n].H): b = cv2.resize(b, (kams[n].W, kams[n].H), interpolation=cv2.INTER_AREA)
        if len(cache) > 24: cache.pop(next(iter(cache)))
        cache[n] = b; return b
    sm = os.path.join(PF.cache_ordner("stoermaske"), nm_obj, "roh")
    def maske_laden(n):
        m = cv2.imread(os.path.join(sm, n + ".png"), cv2.IMREAD_GRAYSCALE)
        if m is None: return None
        if (m.shape[1], m.shape[0]) != (kams[n].W, kams[n].H): m = cv2.resize(m, (kams[n].W, kams[n].H), interpolation=cv2.INTER_NEAREST)
        return m == 0
    return kams, bild_laden, maske_laden


def parameter_messen(p, J, kams, bild_laden, maske_laden, n_fotos=12, aus=None, bilder=True):
    """Ein Massliste-Parameter (bauteil_korrektur.parameter_kandidaten) -> Protokoll im Format der Hand-Protokolle (quelle auto)."""
    import bauteil_korrektur as BK
    teile = p["pfad"].split("/")[:-1]; E = None
    while teile and E is None:                                            # vom Parameter aufwaerts bis zum Teil mit Lagefeldern (z. B. kanten_mass -> Vorbau-Gruppe)
        teil = BK.pfad_holen(J, "/".join(teile)); teile = teile[:-1]
        if isinstance(teil, dict): E, kasten, rechner = erwartete_kanten_aus_teil(teil, p["pfad"], p["familie"])
    pid = "fs_" + __import__("hashlib").md5((p["datei"] + ":" + p["pfad"]).encode()).hexdigest()[:8]
    prot = dict(id=pid, datei=p["datei"], pfad=p["pfad"], name=f"{p['pfad']} ({p['familie']})", wert_vorher=p["wert"], quelle="auto",
                methode="foto_suche: Fotowahl + Suche vom Foto aus (Sweep, Triangulation)", zeit=time.strftime("%Y-%m-%d %H:%M:%S"))
    if E is None: prot.update(urteil="kein Mass", grund="keine erwarteten Kanten fuer diesen Parameter (Bauart unbekannt)"); return prot
    z = p["zone"]; u0, u1, z0, z1 = kasten
    ws = [e["w"] for e in E if e.get("w") is not None]; w0 = min([-RAND_M] + [w - RAND_M for w in ws]); w1 = max([RAND_M] + [w + RAND_M for w in ws])   # Tiefe ebenso grob
    zone = FW.zone_fassade(z["o"], z["d"], z["n"], min(u0, u1) - RAND_M, max(u0, u1) + RAND_M, min(z0, z1) - RAND_M, max(z0, z1) + RAND_M, w0, w1, 0.0)
    # Kandidaten: Kameras vor der Zone (Geometrie), dann Fotowahl mit Bild
    gk = {n: k for n, k in kams.items() if FW.geometrie(k, zone)["sicht"] >= FW.SICHT_MIN}
    vor = sorted(gk, key=lambda n: (FW.geometrie(gk[n], zone)["m_je_px"], n))[:max(3 * n_fotos, 24)]
    out = suche(zone, {n: gk[n] for n in vor}, bild_laden, E, maske_laden, n_fotos=n_fotos)
    prot["zone"] = {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in zone.items()}; prot["erwartet"] = E
    prot["fotowahl"] = dict(gewaehlt=out["fotowahl"]["gewaehlt"], ausgeschlossen=out["fotowahl"]["ausgeschlossen"],
                            je_foto={n: out["fotowahl"]["je_foto"][n] for n in out["fotowahl"]["gewaehlt"]} if out["fotowahl"].get("je_foto") else None,
                            kandidaten_geprueft=len(vor))
    prot["kanten"] = {k: {kk: vv for kk, vv in v.items() if kk != "je_foto"} for k, v in (out.get("kanten") or {}).items()}
    prot["kanten_je_foto"] = {k: v.get("je_foto") for k, v in (out.get("kanten") or {}).items()}
    prot["zuordnung"] = out.get("zuordnung"); prot["kandidaten"] = out.get("kandidaten"); prot["sekunden"] = out.get("sekunden")
    w_ = rechner(out.get("kanten") or {}) if out.get("kanten") else None
    if w_ is None:
        gr = out.get("grund") or "; ".join(f"{k}: {v.get('modus') or v.get('grund')}" for k, v in (out.get("kanten") or {}).items())
        prot.update(urteil="kein Mass", grund=gr or "erwartete Kanten nicht in >= 3 Fotos gemessen")
    else: prot.update(urteil="gemessen", wert=w_["wert"], se_m=w_["se_m"], streuung_m=w_["streuung_m"], fotos=w_["fotos"], n_fotos=w_.get("n_fotos", len(w_["fotos"])),
                      abweichung_zum_start_m=round(w_["wert"] - float(p["wert"]), 4))
    if bilder and aus and out.get("_fotos"):
        prot["bild"] = bild(out, E, zone, os.path.join(aus, pid + ".jpg"))
    return prot


def kette(a):
    import bauteil_korrektur as BK, glob
    objp = os.path.abspath(a.objekt); od = os.path.dirname(objp); t0 = time.time()
    kams, bl, ml = kameras_objekt(objp, a.daten)
    P = []
    for d in sorted(os.path.relpath(q, od) for q in glob.glob(os.path.join(od, "audit", "*_auto.json"))):
        try: J = json.load(open(os.path.join(od, d)))
        except Exception: continue
        P += [(p, J) for p in BK.parameter_kandidaten(J, d)[0] if re.search(a.nur, f"{p['datei']}:{p['pfad']}")]
    P = P[:a.max_param]; os.makedirs(a.aus, exist_ok=True)
    print(f"foto_suche kette: {len(P)} Parameter ({a.nur}), {len(kams)} Kameras", flush=True)
    if not P: return 3
    erg = []
    for p, J in P:
        try: pr = parameter_messen(p, J, kams, bl, ml if a.stoermaske == "an" else None, a.fotos, a.aus, a.bilder)
        except Exception as ex:
            import traceback; traceback.print_exc(); pr = dict(datei=p["datei"], pfad=p["pfad"], urteil="Absturz", grund=str(ex)[:300])
        erg.append(pr)
        print(f"  {p['datei']}:{p['pfad']} = {p['wert']} -> {pr.get('urteil')} {pr.get('wert')} (SE {pr.get('se_m')}, Streuung {pr.get('streuung_m')}, "
              f"{pr.get('n_fotos')} Fotos) {pr.get('grund', '')} [{pr.get('sekunden')} s]", flush=True)
        json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stufe="foto_suche", messungen=erg), open(os.path.join(a.aus, "foto_suche.json"), "w"), indent=1, ensure_ascii=False)
    n = sum(1 for e in erg if e.get("urteil") == "gemessen")
    R = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stufe="foto_suche", sekunden=round(time.time() - t0), messungen=erg, gemessen=n,
             konstanten=dict(PX_M=PX_M, DW_M=DW_M, K_SIGMA=K_SIGMA, TOL_M=TOL_M, LAENGE_MIN=LAENGE_MIN, DOPPEL_M=DOPPEL_M, VERSCHIEBUNG_GEWICHT=VERSCHIEBUNG_GEWICHT,
                             RAND_M=RAND_M, MIN_FOTOS=MIN_FOTOS), regel="nur messen: Massliste unveraendert (Uebernahme spaeter ueber Rueckrechnung/Tor)",
             quelle_gestalt="Fotokanten (entzerrte Fotos, SfM-Kameras), keine Wolke/LoD2/DOM1")
    json.dump(R, open(os.path.join(a.aus, "foto_suche.json"), "w"), indent=1, ensure_ascii=False)
    print(f"ERGEBNIS foto_suche: {n} von {len(erg)} gemessen ({round(time.time() - t0)} s)", flush=True)
    return 0 if n else 2


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("kette", help="Massliste-Parameter am echten Objekt vom Foto aus messen (GPU; nur messen)")
    k.add_argument("objekt"); k.add_argument("--nur", required=True, help="Regex auf <datei>:<pfad> (bauteil_korrektur.parameter_kandidaten)")
    k.add_argument("--aus", required=True); k.add_argument("--daten"); k.add_argument("--fotos", type=int, default=12)
    k.add_argument("--max-param", dest="max_param", type=int, default=8); k.add_argument("--bilder", action="store_true")
    k.add_argument("--stoermaske", choices=["an", "aus"], default="an")
    a = ap.parse_args(argv)
    return kette(a)


if __name__ == "__main__":
    sys.exit(main())
