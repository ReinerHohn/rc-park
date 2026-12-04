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
 1. Fotowahl JE ZIELKANTE (04.12.2026, fotowahl.fotowahl_je_kante; --fotowahl zone = alt eine Wahl je Zone): je erwarteter Linie/Bogen dieselben Regeln
    (scharf relativ zum Satz, frontal genug, fein genug, frei, Kamera-Lage) auf einem Streifen um die Kante, bevorzugter Blick bauart_kanten.blick_aussen
    (Tiefen-/Seitenkante: von aussen auf die Ecke). Kante ohne Tiefenstufe: Wahl der Zone. Kreise: Wahl der Zone. Sweep/Messung je Kante nur mit ihren Fotos.
 2. TIEFEN-SWEEP auf der GPU (torch): je Tiefe w (Schritt DW_M ueber w0..w1) jedes Foto auf die Ebene w entzerren (Raster PX_M, Zeile 0 = oben),
    Kantenpixel = |Gradient| >= K_SIGMA x Rauschen (1,4826 x Median|G| des Fotos) UND lokales Maximum quer zur Kante, Lage-Toleranz +-TOL_M.
    BOGEN (04.12.2026): Scheitelbereich (Steigung <= bauart_kanten.BOGEN_NEIGUNG_GRAD) entlang der Modellkurve, waagerechte Verschiebung su (BOGEN_SU_*).
    Senkrechte Kante bei u: Anteil der Zeilen ihres Hoehenbereichs mit Kantenpixel (je Foto) -> Konsens = Median ueber die Fotos (1-2 schlechte Fotos
    aendern ihn nicht). Fugen im Mauerwerk sind kurz und versetzt -> kleiner Anteil; Bauteilkanten laufen durch. Kandidat = lokales Maximum in (u, w) mit
    Konsens >= LAENGE_MIN (Mehrheit der Kantenlaenge). Waagerechte Kanten genauso mit z. Kreise: Hough je Foto (Gradientenrichtung, Mittelpunkt + Radius
    in der ganzen Zone), Konsens = Median-Anteil des Umfangs.
 3. ZUORDNUNG zum Muster ALLER Kanten des Bausteins (04.12.2026: aus tools/bauart_kanten.py, z. B. Tor = lichte Weite 'rahmen' + Gewaende-Aussenkante
    'umriss' als Doppelkante, Uhr = Umriss + Ringe): Hypothese = gemeinsame Verschiebung s; jede erwartete Kante nimmt nur Kandidaten in ihrem Suchfenster
    (bis zur Mitte zur Nachbarkante), ein Kandidat gehoert einer Kante; fehlt eine Kante, bleibt sie leer (Grund) statt die naechste fremde zu nehmen.
    SCHEINKANTEN (geister): ein schwaecherer Kandidat auf anderer Tiefe im Parallaxenkegel eines staerkeren ist dessen Schmier-/Scheinbild (zwei parallele
    Kanten 0,2 m bilden vor der Wand ein Scheinmuster) - nicht zulaessig. FUGEN sind keine erwartete Kante: ein Kandidat mit gegenlaeufigem Sprung im GLEICHEN Abstand in allen Fotos (Streifen in einer Ebene, streifen())
    ist fuer keine Kante zulaessig; eine Stufenkante hat den Gegensprung nur mit wechselndem Abstand (Parallaxe).
 4. TRIANGULATION je gewaehlter Kante: je Foto Unterpixel-Lage auf der Ebene w* (Median ueber die Zeilen) -> Peilstrahl in der Ebene (u, w) bzw. (z, w)
    von der Kamera -> kleinste Quadrate ueber >= MIN_FOTOS Fotos, Ausreisser > 3 x 1,4826 MAD (mind. TOL_M) raus; ist die Tiefe schlechter bestimmt als der
    Sweep (SE_w > DW_M), gilt w* und die Lage = Median der Fotos. Kreis: Kreisfit je Foto auf w*, Radius = Median, Streuung MAD; Mitte je Foto entlang
    des Sehstrahls auf w* (mitte_u/mitte_z). 04.12.2026: Strahlspanne < TRI_SPANNE_MIN_GRAD = nicht trianguliert; nicht trianguliert -> einmal auf der
    Grat-Tiefe mit den meisten Fotos (w_mittel, Schraegsichten) messen; trianguliert neben w* -> einmal auf der triangulierten Tiefe nachmessen.
    Bogen: Scheitel je Foto per Kreisfit der Kurvenpunkte (BOGEN_FIT_MIN); GERADE Punkte = Fuge/Gesims -> Kandidat unzulaessig, Zuordnung neu (BOGEN_RUNDEN).
 5. MASS je Parameter + Protokoll {wert, quelle 'auto', methode, fotos, streuung_m, se_m, kanten, ausgeschlossen}.

ERWARTETE KANTEN nur aus tools/bauart_kanten.py (Regel 'Eine Entscheidung = eine Funktion'): erwartete_kanten(J, datei, pfad, familie, audit_dir) ->
  [dict(name, art 'senkrecht'|'waagerecht'|'kreis'|'bogen', lage u | z | [u, z, r], bereich [a, b], w, w_alt [Tiefen gleicher Lage], kantenart, teil,
   seite, blick, ziel bool, doppel [[partner, abstand]], Bogen: profil, scheitel_u)], Teilkasten, rechner. Welches Feld welche Kante misst:
   bauart_kanten.MASS_ZIEL (vollstaendig, Ausnahmen mit Grund MASS_AUSNAHMEN; Waechter tools/test_mass_ziel_vollstaendig.py).

Aufruf: tools/py tools/foto_suche.py kette modelle/<obj>/objekt.json --nur REGEX --aus DIR [--daten D] [--fotos 12] [--bilder] [--uebernehmen]
        (Masslisten audit/*_auto.json, Parameter wie rueckrechnung; schreibt DIR/foto_suche.json + DIR/<id>.jpg; ohne --uebernehmen aendert sie KEINE Massliste)
UEBERNAHME (04.12.2026, --uebernehmen; Kette MIT_FOTO_SUCHE_UEBERNAHME=1, Standard AUS): uebernahme_pruefen (gemessen, >= 3 Fotos, SE <= rueckrechnung.SE_MAX_M,
  Standpunkte >= 3 je Zielkante, formklasse) -> uebernehmen: Wert in die Massliste, Sicherung <datei>.vor_foto_suche, foto_korrektur am Element, gestalt_quelle 'foto_suche' am Element nur wenn
  ALLE Kantenmasse seiner Bauart (bauart_kanten.MASS_ZIEL) gemessen sind -> bauweise_bilanz zaehlt es als vektor_fotomass. Test: tools/test_foto_suche_uebernahme.py.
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
VERSCHIEBUNG_GEWICHT = 0.1  # Gleichstand-Gewicht der gemeinsamen Verschiebung in der Zuordnung (Register: Klasse B)
KREIS_ALLE = ("durchmesser", "radius", "mitte_u", "mitte_z")   # Groessen, die ein Kreis misst (bauart_kanten.MASS_ZIEL)
RAND_M = 1.0                # Zone = Teilkasten + 1 m je Seite (Startmodell bis 1 m daneben) (Register: Klasse B)
MIN_FOTOS = FW.MIN_FOTOS
KREIS_ANTEIL_MAX = 0.98     # Kreis-Hough: Radius hoechstens 0,98 x halbe Zonenbreite (Register: Klasse A, Rechenbereich)
KREIS_KLASSE_REL = 0.03     # Kreis-Hough: Klassenbreite = 3 % des erwarteten Radius (~2 Grad Richtungsfehler) (Register: Klasse B)
KREIS_R_FAKTOR = 2.0        # Kreis-Hough: Radius im Bereich r_erwartet / 2 .. 2 x r_erwartet (Register: Klasse B)
BOGEN_SU_M = 0.02           # Bogen: Raster der waagerechten Verschiebung des Scheitelbereichs (Steigung <= 30 Grad -> <= 1,2 cm am Rand) (Register: Klasse B)
BOGEN_SU_MAX_M = 0.5        # Bogen: waagerechte Verschiebung bis +-0,5 m (Startmodell seitlich daneben; echt Nische f00/1 Mitte +0,28 m) (Register: Klasse B)
BOGEN_RUNDEN = 4            # Bogengruppe: hoechstens 4 Zuordnungen, wenn ein gewaehlter Kandidat sich als gerade Linie erweist (Register: Klasse B)
BOGEN_FIT_MIN = 8           # Bogenscheitel-Kreisfit je Foto: mindestens 8 Kurvenpunkte, sonst Median der Zeilen (Register: Klasse B)
TRI_SPANNE_MIN_GRAD = 1.0   # Triangulation: Peilstrahlen muessen mindestens 1 Grad auseinander liegen (sonst Tiefe nicht bestimmt) (Register: Klasse B)
FUGE_MAX_M = 0.06           # Fuge/Streifen: gegenlaeufiger Sprung bis 6 cm neben der Kante (Mauerfuge 2-4 cm, wie synth_szene STEIN fuge_m + 2 x TOL_M) (Register: Klasse B)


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
        # 04.12.2026 Projektion ohne float64-GEMM. Standard 'f64e' (float64 elementweise: echt Schwabentor 9607 Zahlen BITGLEICH zum alten Weg); 'f32' (=1)
        # verschob Kandidaten-Zwischenurteile (Fuge ja/nein, 30 statt 31 Kandidaten; Endmasse +-0,1 mm) -> nicht Standard. RCPARK_GPU_F32_FOTO_SUCHE=0 = alter Weg.
        import gpu_f32 as G32
        self.f32 = G32.modus("foto_suche", standard="f64e"); self.R32, self.C64 = G32.zeilen(k.R, k.t, self.dev, torch) if self.f32 == "f32" else (None, None)

    def entzerre(self, P):
        """P torch (..., 3) Weltpunkte (float64) -> (R float32 (...), ok bool (...)) im Foto (bilinear)."""
        import torch
        import torch.nn.functional as Fn
        if self.f32 != "f64":   # GEMM-frei (float64-GEMM P @ R.T ist auf GeForce der teure Kern); f32 = relativ zur Kamera in float32 (Abnahme Logbuch 04.12.)
            import gpu_f32 as G32
            Xc = G32.kamera_xyz(P, self.R32, self.C64) if self.f32 == "f32" else G32.kamera_xyz64(P, self.R, self.t)
        else:
            Xc = P @ self.R.T + self.t
        z = Xc[..., 2]; zs = torch.where(z.abs() < 1e-6, torch.full_like(z, 1e-6), z)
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
    T = lambda a: torch.as_tensor(np.ascontiguousarray(np.asarray(a, float)), dtype=torch.float64, device=dev)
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


def _bogen_index(e, uu, px, dev, su_m=None):
    """Bogen-Grundform e (profil [(du, dz)], scheitel_u) -> (sus, Spalten (n_su, n_k) long, Zeilenversatz (n_k,) long) im Zonenraster: Kurvenpunkt k liegt bei
    Spalte (scheitel_u + su + du_k) und dz_k unter dem Scheitel (Zeile + round(-dz_k / px)). su = gemeinsame waagerechte Verschiebung (BOGEN_SU_M-Raster
    bis +-BOGEN_SU_MAX_M): das Startmodell darf auch seitlich daneben liegen; der Scheitelbereich ist fast waagerecht, ein Rest in su kostet wenig."""
    import torch
    pr = np.asarray(e["profil"], float); su_m = BOGEN_SU_M if su_m is None else su_m
    sus = np.arange(-BOGEN_SU_MAX_M, BOGEN_SU_MAX_M + 1e-9, su_m)
    cols = np.round((float(e.get("scheitel_u", 0.0)) + sus[:, None] + pr[None, :, 0] - uu[0]) / px).astype(np.int64)
    roff = np.round(-pr[:, 1] / px).astype(np.int64)
    return sus, torch.as_tensor(cols, device=dev), torch.as_tensor(roff, device=dev)


def bogen_anteil(D, O, cols, roff):
    """Anteil der Kurvenpunkte mit Kantenpixel je (su, Scheitelzeile): D (nz, nu) Kantenpixel (+-tol senkrecht geweitet), O gueltig. -> (n_su, nz); Zellen mit
    < Haelfte gueltiger Kurvenpunkte -> nan (wie linien_anteil)."""
    import torch
    nz, nu = D.shape; nk = roff.shape[0]
    r = torch.arange(nz, device=D.device)[None, :, None] + roff[None, None, :]
    c = cols[:, None, :]
    ins = (r < nz) & (c >= 0) & (c < nu)
    rc, cc = r.clamp(max=nz - 1), c.clamp(0, nu - 1)
    o = O[rc, cc].float() * ins; d = D[rc, cc] * o
    n = o.sum(-1); s_ = d.sum(-1)
    return torch.where(n >= 0.5 * nk, s_ / n.clamp(min=1), torch.full_like(s_, float("nan")))


def sweep(zone, fotos, erwartet, px=PX_M, dw=DW_M, tol_m=TOL_M, mit_kreis=None, je_kante=None):
    """fotos [FotoGPU]; erwartet [dict]; je_kante {name: Foto-Indizes} (Fotowahl je Zielkante, 04.12.2026; None = alle Fotos fuer jede Kante).
    -> dict(ws, uu, zz, F {name: np (n_w, n_fotos, n)} (nan = Foto nicht fuer diese Kante), B {name: dict(C (n_w, n_su, nz) Konsens, n, sus)} fuer Boegen,
    kreis {name: kandidaten})."""
    import torch
    dev = fotos[0].dev; uu, zz = raster(zone, px); ws = np.arange(zone["w0"], zone["w1"] + 1e-9, dw)
    tol_px = max(1, int(round(tol_m / px)))
    nutzt = lambda e, i: je_kante is None or e["name"] not in je_kante or i in je_kante[e["name"]]
    F = {e["name"]: np.full((len(ws), len(fotos), len(uu) if e["art"] == "senkrecht" else len(zz)), np.nan, np.float32) for e in erwartet if e["art"] in ("senkrecht", "waagerecht")}
    KR = {e["name"]: [] for e in erwartet if e["art"] == "kreis"}
    BI = {e["name"]: _bogen_index(e, uu, px, dev) for e in erwartet if e["art"] == "bogen"}
    B = {n: dict(C=np.full((len(ws), len(v[0]), len(zz)), np.nan, np.float32), M=np.full((len(ws), len(v[0]), len(zz)), np.nan, np.float32),
                 n=np.zeros((len(ws), len(v[0]), len(zz)), np.int16), sus=v[0]) for n, v in BI.items()}
    kreis_i = [i for i in range(len(fotos)) if any(nutzt(e, i) for e in erwartet if e["art"] == "kreis")]
    for j, w in enumerate(ws):
        P = _ebene(zone, uu, zz, w, dev); acc = {}; bo = {n: [] for n in BI}
        for i, fo in enumerate(fotos):
            if not any(nutzt(e, i) for e in erwartet): continue
            R, ok = fo.entzerre(P); K = kanten(R, ok)
            for e in erwartet:
                if not nutzt(e, i): continue
                if e["art"] == "senkrecht":
                    F[e["name"]][j, i] = linien_anteil(K["ev"], K["okx"], _idx(zz, *e["bereich"]), 1, tol_px).cpu().numpy()
                elif e["art"] == "waagerecht":
                    F[e["name"]][j, i] = linien_anteil(K["eh"], K["okz"], _idx(uu, *e["bereich"]), 0, tol_px).cpu().numpy()
                elif e["art"] == "bogen":
                    _, cols, roff = BI[e["name"]]; bo[e["name"]].append(bogen_anteil(_dilat(K["eh"], tol_px, 0), K["okz"], cols, roff))
            if KR and i in kreis_i: acc[i] = kreis_hough(K, uu, zz, px, tol_px, r_erw=next(float(e["lage"][2]) for e in erwartet if e["art"] == "kreis"))
        for n, L in bo.items():                                             # Konsens je Tiefe gleich hier (Median ueber die Fotos der Kante), spart den Speicher je Foto
            if len(L) < MIN_FOTOS: continue
            A = torch.stack(L); cnt = torch.isfinite(A).sum(0)
            C = torch.nanmedian(A, 0).values; C = torch.where(cnt >= MIN_FOTOS, C, torch.full_like(C, float("nan")))
            Mm = torch.nanmean(A, 0); Mm = torch.where(cnt >= MIN_FOTOS, Mm, torch.full_like(Mm, float("nan")))
            B[n]["C"][j] = C.cpu().numpy(); B[n]["M"][j] = Mm.cpu().numpy(); B[n]["n"][j] = cnt.cpu().numpy().astype(np.int16)
        if KR and acc:
            kk = kreis_kandidaten(acc, w, uu, zz, px)                       # einmal je Tiefe; dieselben Kandidaten fuer alle erwarteten Kreise (Ringe)
            for e in erwartet:
                if e["art"] == "kreis": KR[e["name"]] += kk
        del P
    return dict(ws=ws, uu=uu, zz=zz, F=F, B=B, kreis=KR, tol_px=tol_px)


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
        M = np.where(n >= min_fotos, np.nanmean(np.where(np.isfinite(F), F, np.nan), 1), np.nan)
    return konsens_kandidaten(C, n, ws, achse, M), C


def bogen_kandidaten(Bk, ws, zz):
    """Bogen: Konsens C (n_w, n_su, nz) -> je (w, Scheitelzeile) die beste waagerechte Verschiebung su -> lokale Maxima wie bei Linien; Kandidat traegt su."""
    C = Bk["C"]
    with np.errstate(all="ignore"):
        Cz = np.nan_to_num(C, nan=-1.0); a = Cz.argmax(1); Cm = np.take_along_axis(Cz, a[:, None, :], 1)[:, 0]
        n = np.take_along_axis(Bk["n"], a[:, None, :], 1)[:, 0]
    Cm = np.where(Cm < 0, np.nan, Cm); M = np.take_along_axis(np.nan_to_num(Bk["M"], nan=-1.0), a[:, None, :], 1)[:, 0]
    out = konsens_kandidaten(Cm, n, ws, zz, np.where(M < 0, np.nan, M))
    for d in out:
        j = int(np.argmin(np.abs(ws - d["w"]))); i = int(np.argmin(np.abs(np.asarray(zz) - d["lage"]))); d["su"] = round(float(Bk["sus"][a[j, i]]), 4)
    return out, Cm


def konsens_kandidaten(C, n, ws, achse, M=None):
    """Konsens C (n_w, n) + Fotozahl n -> lokale Maxima in (w, Lage) mit C >= LAENGE_MIN -> [dict(lage, w, c, n_fotos)] (Lage/Tiefe per Parabel verfeinert).
    M (n_w, n) = MITTEL des Kantenanteils ueber die Fotos (04.12.2026): auf dem Grat eines Kandidaten (Konsens >= LAENGE_MIN ueber mehrere Tiefen - frontale
    Fotos sehen die Tiefe kaum, der Median folgt ihnen) die Tiefe, wo die MEISTEN Fotos die Kante sehen (Mittel maximal) -> d['w_mittel']: nur an der wahren
    Tiefe stimmen auch die Schraegsichten (Synthetik Vorbau: Median-Grat 0,83..1,0 m, Aussensichten erst bei 1,0). d['w'] bleibt die Median-Tiefe (Zuordnung,
    Fugen-/Geisterpruefung unveraendert: mit w = w_mittel waehlte die Nische (c) eine Fuge, +68 cm); w_mittel nutzt nur die Messung, wenn die Tiefe auf
    w nicht trianguliert."""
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
    if M is not None:
        Mz = np.nan_to_num(M, nan=-1.0); A = np.asarray(achse)
        for d in fin:
            i = int(np.argmin(np.abs(A - d["lage"]))); j = int(np.argmin(np.abs(ws - d["w"]))); ii = slice(max(0, i - 1), i + 2)
            j0 = j
            while j0 > 0 and Cz[j0 - 1, ii].max() >= LAENGE_MIN: j0 -= 1
            j1 = j
            while j1 < len(ws) - 1 and Cz[j1 + 1, ii].max() >= LAENGE_MIN: j1 += 1
            prof = Mz[j0:j1 + 1, ii].max(1); jb = j0 + int(np.argmax(prof))
            if jb == j: d["c_mittel"] = round(float(Mz[j, ii].max()), 3); continue
            dj = 0.0
            if j0 < jb < j1:
                a_, c_, b_ = prof[jb - j0 - 1], prof[jb - j0], prof[jb - j0 + 1]; den = a_ - 2 * c_ + b_
                dj = float(np.clip(0.5 * (a_ - b_) / den, -0.5, 0.5)) if den < 0 else 0.0
            d["w_mittel"] = float(np.interp(jb + dj, np.arange(len(ws)), ws)); d["c_mittel"] = round(float(prof.max()), 3)
    return sorted(fin, key=lambda d: d["lage"])


# ================================================================================================ Zuordnung zum Muster
def _schluessel(e):
    """Lage einer erwarteten Kante fuer das Suchfenster: Linie = lage, Kreis = Radius."""
    return float(e["lage"][2]) if e["art"] == "kreis" else float(e["lage"])


def _gleich(c, d):
    if "u" in c or "u" in d: return c is d or ("u" in c and "u" in d and math.hypot(c["u"] - d["u"], c["z"] - d["z"]) <= TOL_M and abs(c["r"] - d["r"]) <= TOL_M and abs(c["w"] - d["w"]) <= DW_M)
    return abs(c["lage"] - d["lage"]) <= TOL_M and abs(c["w"] - d["w"]) <= DW_M


def suchfenster(E, rand=RAND_M):
    """Suchfenster je erwarteter Kante (04.12.2026, Kantenwahl aus der Bauart): von der Musterlage bis zur MITTE zur naechsten erwarteten Kante derselben
    Art (Linien: Lage, Kreise: Radius) - eine Kandidatenkante gehoert der naechsten erwarteten Kante (wie kante_signiert 'Suchfenster bis zur naechsten
    erwarteten Kante'); ohne Nachbar RAND_M (Zone = Teilkasten + RAND_M). -> {name: (lo, hi)} relativ zur Musterlage."""
    out = {}
    for e in E:
        x = _schluessel(e); andere = sorted(_schluessel(q) for q in E if q is not e and abs(_schluessel(q) - x) > 1e-3)
        lo = [x - y for y in andere if y < x]; hi = [y - x for y in andere if y > x]
        out[e["name"]] = (-min(rand, 0.5 * min(lo)) if lo else -rand, min(rand, 0.5 * min(hi)) if hi else rand)
    return out


def zuordnen(erwartet, kand):
    """erwartet [dict] (gleiche Art), kand {name: [kandidaten]} -> (wahl {name: kandidat | None}, info).
    Hypothese = gemeinsame Verschiebung s (Lage bzw. Kreismitte) + gemeinsame Tiefenverschiebung sw aus einem (Kante, Kandidat)-Paar. Je Hypothese: jede
    erwartete Kante nimmt nur Kandidaten in IHREM Suchfenster (suchfenster), die fuer sie zulaessig sind (c['zulaessig'][name] != False: keine Fuge), Zuteilung global nach kleinstem Rest (ein Kandidat gehoert hoechstens einer Kante; Rahmen und Gewaende-Aussenkante = Doppelkante, beide
    erwartet -> die Gewaende-Aussenkante kann nicht als Laibung gewaehlt werden). Reihenfolge der Linien bleibt erhalten. Bewertung: zuerst Zahl der
    zugeordneten Ziel-Kanten, dann Zahl fehlender Musterkanten, dann RMS der Reste + VERSCHIEBUNG_GEWICHT x (|s| + |sw|). Eine Kante ohne Kandidat im Fenster fehlt (Grund), statt die naechste
    fremde Kante zu nehmen (echt 03.12.: Laibung links fehlte -> Gewaende-Aussenkante 0,38 m daneben genommen)."""
    E = list(erwartet)
    if not E: return None, dict(grund="keine erwarteten Kanten")
    FE = suchfenster(E)
    pos = lambda e: (np.asarray(e["lage"], float)[:2] if e["art"] == "kreis" else np.array([float(e["lage"])]))
    cpos = lambda c: (np.array([c["u"], c["z"]]) if "u" in c else np.array([c["lage"]]))
    wopt = lambda e: [x for x in (e.get("w_alt") or [e.get("w")]) if x is not None]
    zul = lambda e, c: (c.get("zulaessig") or {}).get(e["name"]) is not False
    hyp = set()
    for e in E:
        for c in kand.get(e["name"]) or []:
            if not zul(e, c): continue
            s = cpos(c) - pos(e); ws = wopt(e)
            sw = (c["w"] - min(ws, key=lambda x: abs(c["w"] - x))) if ws else 0.0
            hyp.add((tuple(np.round(s, 4)), round(float(sw), 4)))
    if not hyp: return None, dict(grund="keine Kandidaten fuer " + ", ".join(e["name"] for e in E))
    best = None
    for s, sw in sorted(hyp):
        s = np.asarray(s); paare = []
        # 04.12.2026 echt (seitenkante lauf, Fenster f00): Sohle Nische + Oeffnung = zwei Kanten GLEICHER Lage -> das Muster legt die Verschiebung nicht
        # fest, ein Kantenpaar 2,35 m hoeher gewann (mehr Zielkanten zugeordnet). Startmodell darf nur bis RAND_M daneben liegen (Zone = Kasten + RAND_M).
        if float(np.linalg.norm(s)) > RAND_M + TOL_M: continue
        for e in E:
            lo, hi = FE[e["name"]]
            for c in kand.get(e["name"]) or []:
                if not zul(e, c): continue
                r = cpos(c) - pos(e) - s
                if e["art"] == "kreis":
                    off = c["r"] - float(e["lage"][2]); q = float(r @ r) + off * off
                    if float(np.sqrt(r @ r)) > RAND_M: continue
                else:
                    off = float(r[0]); q = off * off
                if not (lo <= off <= hi): continue
                ws = wopt(e)
                if ws: q += min((c["w"] - x - sw) ** 2 for x in ws)
                paare.append((q, e["name"], id(c), c))
        paare.sort(key=lambda t: t[0]); wahl, res, belegt = {}, {}, []
        for q, n, ic, c in paare:                          # ein Kandidat (gleiche Lage +-TOL_M, Tiefe +-DW_M; Listen je Kante sind eigene Objekte) gehoert einer Kante
            if n in wahl or any(_gleich(c, b_) for b_ in belegt): continue
            wahl[n] = c; res[n] = q; belegt.append(c)
        lin = sorted([e for e in E if e["art"] != "kreis" and e["name"] in wahl], key=lambda e: float(e["lage"]))
        if any(float(b_["lage"]) - float(a_["lage"]) > 1e-3 and wahl[b_["name"]]["lage"] <= wahl[a_["name"]]["lage"] for a_, b_ in zip(lin[:-1], lin[1:])): continue
        if not wahl: continue
        # Rang: zuerst Zahl der zugeordneten ZIEL-Kanten (die den Parameter messen), dann Zahl fehlender Musterkanten, dann Rest + Verschiebung
        kosten = (-sum(1 for e in E if e.get("ziel", True) and e["name"] in wahl), len(E) - len(wahl),
                  math.sqrt(float(np.mean(list(res.values())))) + VERSCHIEBUNG_GEWICHT * (float(np.linalg.norm(s)) + abs(sw)))
        if best is None or kosten < best[0]: best = (kosten, wahl, s, sw)
    if best is None: return None, dict(grund="keine Zuordnung erhaelt die Reihenfolge der erwarteten Kanten")
    (n_ziel, n_fehlt, kosten), wahl, s, sw = best
    fehlt = {}
    for e in E:
        if e["name"] in wahl: continue
        lo, hi = FE[e["name"]]; x0 = _schluessel(e) + (0.0 if e["art"] == "kreis" else float(s[0]))
        imf = [c for c in kand.get(e["name"]) or [] if lo <= (c["r"] - float(e["lage"][2]) if e["art"] == "kreis" else c["lage"] - x0) <= hi]
        fehlt[e["name"]] = (f"kein Kandidat (Konsens >= {LAENGE_MIN}) im Suchfenster {x0 + lo:+.3f}..{x0 + hi:+.3f}" if not imf else
                            f"{len(imf)} Kandidaten im Suchfenster {x0 + lo:+.3f}..{x0 + hi:+.3f}, keiner zulaessig/frei ("
                            + "; ".join(f"{c.get('lage', c.get('r')):+.3f}: {(c.get('grund_unzulaessig') or {}).get(e['name'], 'vergeben')}" for c in imf[:4]) + ")")
    return {e["name"]: wahl.get(e["name"]) for e in E}, dict(kosten=round(kosten, 4), fehlend=n_fehlt, verschiebung=[round(float(x), 3) for x in np.atleast_1d(s)],
                                                              verschiebung_w=round(float(sw), 3), fenster={k: [round(v[0], 3), round(v[1], 3)] for k, v in FE.items()}, fehlt=fehlt)


# ================================================================================================ Scheinkanten (Parallaxe des Sweeps)
def blickkegel(fotos, zone, achse="eu"):
    """Blickrichtungen der Fotos zur Zonenmitte als Steigung d(Lage)/d(Tiefe) in der Ebene (Lage, w) -> (Median, halbe Spannweite der MITTLEREN HAELFTE).
    Mittlere Haelfte: ein Schmierbild braucht die Mehrheit der Fotos (Konsens >= LAENGE_MIN 0,5) am selben Ort - die schraegsten Fotos allein bilden keins."""
    M = np.asarray(zone["O"], float) + 0.5 * (zone["u0"] + zone["u1"]) * np.asarray(zone["eu"], float) + 0.5 * (zone["z0"] + zone["z1"]) * np.asarray(zone["ez"], float)
    t = []
    for fo in fotos:
        d = np.asarray(fo.k.C, float) - M; dw = float(d @ np.asarray(zone["en"], float))
        if dw > 1e-6: t.append(float(d @ np.asarray(zone[achse], float)) / dw)
    if not t: return 0.0, 0.0
    t = np.array(t); q1, q3 = np.percentile(t, [25, 75]); return float(np.median(t)), float(0.5 * (q3 - q1))


def geister(kand, fotos, zone, erwartet):
    """Nicht-Maximum-Unterdrueckung im Parallaxenkegel: ein Kandidat X auf anderer Tiefe (|dw| >= DW_M) als ein staerkerer Y (Konsens hoeher) ist dessen
    Schmier-/Scheinbild, wenn |du - dw x t_med| <= |dw| x t_halb + TOL_M (t = Blickrichtungen der Fotos d(Lage)/d(w)). Markiert zulaessig False (Grund)."""
    for e in erwartet:
        if e["art"] == "kreis": continue
        tm, th = blickkegel(fotos, zone, "eu" if e["art"] == "senkrecht" else "ez")
        L = sorted(kand[e["name"]], key=lambda c: -c["c"])
        for i, x in enumerate(L):
            for y in L[:i]:
                if y["c"] <= x["c"]: continue
                dw = x["w"] - y["w"]; du = x["lage"] - y["lage"]
                if abs(dw) >= DW_M and abs(du - dw * tm) <= abs(dw) * th + TOL_M:
                    x.setdefault("zulaessig", {})[e["name"]] = False
                    x.setdefault("grund_unzulaessig", {})[e["name"]] = f"Scheinkante (Parallaxe) von {y['lage']:+.3f}/w {y['w']:+.2f} (c {y['c']})"
                    break


# ================================================================================================ Fuge = Streifen (keine erwartete Kante)
def streifen(zone, fotos, e, c, px=PX_M, tol_m=TOL_M):
    """Ist die Kandidatenkante eine Seite einer FUGE (Streifen) statt einer Bauteilkante? (04.12.2026, 'Fugen = keine erwartete Kante'; Regel wie
    kante_signiert.streifen_verdacht: eine Stufen-/Bauteilkante hat EINEN Helligkeitssprung, eine Fuge ZWEI gegenlaeufige.)
    Je Foto auf der Kandidatentiefe: je Zeile des Bereichs die Kantenpixel nahe der Lage (+-tol) und ein gegenlaeufiger Sprung im Abstand 2 px..FUGE_MAX_M.
    Fuge = in >= 2/3 der Fotos in der Mehrheit der Zeilen ein Gegensprung im SELBEN Abstand (+-tol, gleiche Seite; beide Kanten in EINER Ebene). Eine Stufenkante (Nische, Laibung) hat einen zweiten Sprung nur in Fotos, die die Seitenflaeche sehen, mit Abstand je Blickwinkel (Parallaxe)
    -> keine Fuge. -> dict(fuge bool, abstand_m, fotos_mit, n, grund)."""
    if e["art"] == "bogen": return dict(fuge=False, grund="Bogen: Fugenpruefung nur fuer gerade Kanten (Fugen im Bogen laufen radial)", n=0)
    sen = e["art"] == "senkrecht"; L = float(c["lage"]); w = float(c["w"]); a, b = sorted(e["bereich"]); dev = fotos[0].dev
    rq = FUGE_MAX_M + tol_m + 2 * px; quer = np.arange(L - rq, L + rq + 1e-9, px); laengs = np.arange(a, b + 1e-9, px)
    P = _ebene(zone, quer, laengs[::-1], w, dev) if sen else _ebene(zone, laengs, quer[::-1], w, dev)
    i0 = int(np.argmin(np.abs(quer - L))); tp = max(1, int(round(tol_m / px))); fmax = int(round(FUGE_MAX_M / px))
    abst, mit, n = [], 0, 0
    for fo in fotos:
        R, ok = fo.entzerre(P); K = kanten(R, ok)
        G = K["gx"] if sen else K["gz"]; E_ = K["ev"] if sen else K["eh"]
        if not sen: G, E_ = G.T, E_.T                                        # Zeilen = entlang der Kante, Spalten = quer (aufsteigende Lage)
        G, E_ = G.cpu().numpy(), E_.cpu().numpy()
        if not sen: G = -G[:, ::-1]; E_ = E_[:, ::-1]                       # waagerecht: quer war absteigend (Zeile 0 = oben) -> aufsteigend wie u
        zeilen, d = 0, []
        for r in range(E_.shape[0]):
            ii = np.where(E_[r])[0]
            if not len(ii): continue
            j = ii[np.argmin(np.abs(ii - i0))]
            if abs(j - i0) > tp: continue
            zeilen += 1; sg = np.sign(G[r, j]); jj = ii[(np.abs(ii - j) >= 2) & (np.abs(ii - j) <= fmax) & (np.sign(G[r, ii]) == -sg)]
            if len(jj): k_ = jj[np.argmin(np.abs(jj - j))]; d.append(float(k_ - j) * px)
        if zeilen < 3: continue
        n += 1
        if len(d) >= 0.5 * zeilen: mit += 1; abst.append(float(np.median(d)))
    if n < MIN_FOTOS: return dict(fuge=False, grund=f"nur {n} Fotos mit Kante", n=n)
    if mit < (2.0 / 3.0) * n: return dict(fuge=False, fotos_mit=mit, n=n, grund="Gegensprung nicht in 2/3 der Fotos")
    x = np.array(abst); md = float(np.median(x)); mad = float(1.4826 * np.median(np.abs(x - md)))
    gleich = int((np.abs(x - md) <= tol_m).sum()) >= (2.0 / 3.0) * n and mad <= tol_m        # derselbe Abstand (gleiche Seite) in 2/3 aller Fotos
    return dict(fuge=gleich, abstand_m=round(float(np.median(x)), 4), streuung_m=round(mad, 4), fotos_mit=mit, n=n,
                grund="Fuge: gegenlaeufiger Sprung im gleichen Abstand in allen Fotos" if gleich else "Gegensprung mit wechselndem Abstand (Parallaxe = Stufe, keine Fuge)")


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


def _bogen_scheitel_fit(u, z, profil):
    """Bogenscheitel je Foto (04.12.2026): Kantenpunkte (u, z) entlang der Kurve -> Kreisfit (Kasa) -> (Scheitel = Mitte_z + r, None) bzw. (None, Grund).
    Grund 'gerade' = Radius > 3 x Modellradius bzw. Punkte ohne Kruemmung: der Kandidat ist eine Fuge/ein Gesims, kein Bogen. Der Median der Zeilen
    setzt die MODELL-Kurve voraus; ist der Bogen im Startmodell zu breit/schmal oder seitlich verschoben, liegen die Randspalten daneben (Synthetik Bogen
    Breite +0,2 m: -1,5 cm). None (-> Median), wenn der Fit entartet: < BOGEN_FIT_MIN Punkte, Spanne < halbe Profilbreite, Radius ausserhalb 1/3..3 x
    Modellradius (Profilkruemmung) oder Scheitel ausserhalb der Punktspanne; ein gekruemmter Bogen liefert immer einen Fit."""
    u = np.asarray(u, float); z = np.asarray(z, float); pr = np.asarray(profil, float)
    if len(u) < BOGEN_FIT_MIN or np.ptp(u) < 0.5 * np.ptp(pr[:, 0]): return None, "zu wenig Kurvenpunkte"
    A = np.c_[u, z, np.ones_like(u)]; b = -(u ** 2 + z ** 2)
    try: D, E_, F = np.linalg.lstsq(A, b, rcond=None)[0]
    except np.linalg.LinAlgError: return None, "gerade"
    cu, cz = -D / 2, -E_ / 2; r2 = cu ** 2 + cz ** 2 - F
    i = int(np.argmax(np.abs(pr[:, 0]))); du, dz = abs(pr[i, 0]), -pr[i, 1]
    r_mod = (du ** 2 + dz ** 2) / (2 * dz) if dz > 1e-6 else float("inf")                 # Kreis durch Scheitel und Profilende
    if r2 <= 0 or math.sqrt(r2) > 3 * r_mod or cz > z.max(): return None, "gerade"            # ohne Kruemmung nach oben (Mitte ueber den Punkten = Kehle)
    r = math.sqrt(r2)
    if r < r_mod / 3 or not (u.min() <= cu <= u.max()): return None, "Fit entartet"
    return float(cz + r), None


def linie_messen(zone, fotos, e, cand, px=PX_M, tol_m=TOL_M, dw=DW_M):
    """Gewaehlte Linie (Kandidat lage/w) je Foto unterpixelgenau auf w* messen (Median ueber die Zeilen) -> Triangulation. -> dict"""
    import torch
    dev = fotos[0].dev; sen = e["art"] == "senkrecht"; w = cand["w"]; tol_px = max(1, int(round(tol_m / px)))
    a, b = e["bereich"]; L = cand["lage"]; halb = tol_m + 3 * px
    if sen:
        uu = np.arange(L - halb, L + halb + 1e-9, px); zz = np.arange(max(a, b), min(a, b) - 1e-9, -px)
    else:
        uu = np.arange(min(a, b), max(a, b) + 1e-9, px); zz = np.arange(L + halb, L - halb - 1e-9, -px)
    if e["art"] == "bogen":
        # 04.12.2026 Bogenscheitel = Kurvenkante: entzerrtes Band ENTLANG der erwarteten Kurve (Spalte k = Kurvenpunkt u_k + su, Zeile = Scheitelhoehe + dz_k);
        # die Kurve wird dort waagerecht -> dieselbe Messung wie eine waagerechte Kante, Lage = Scheitelhoehe
        import torch
        pr = np.asarray(e["profil"], float); uk = float(e.get("scheitel_u", 0.0)) + float(cand.get("su") or 0.0) + pr[:, 0]
        T = lambda v: torch.as_tensor(np.asarray(v, float), dtype=torch.float64, device=dev)
        P = (T(zone["O"]) + T(uk)[None, :, None] * T(zone["eu"]) + (T(zz)[:, None, None] + T(pr[:, 1])[None, :, None]) * T(zone["ez"]) + float(w) * T(zone["en"]))
    else:
        P = _ebene(zone, uu, zz, w, dev)
    achse = uu if sen else zz
    cams, obs, je = [], [], {}
    for fo in fotos:
        R, ok = fo.entzerre(P); K = kanten(R, ok)
        G = (K["gx"] if sen else K["gz"]).abs(); E = K["ev"] if sen else K["eh"]
        if not sen: G, E = G.T, E.T                                           # Zeilen = entlang der Kante
        Gn, En = G.cpu().numpy(), E.cpu().numpy(); lagen = []; reihen = []
        for r in range(Gn.shape[0]):
            ii = np.where(En[r])[0]
            if not len(ii): continue
            i = ii[np.argmin(np.abs(achse[ii] - L))]
            if abs(achse[i] - L) > tol_m + 0.5 * px or i == 0 or i == len(achse) - 1: continue
            g0, g1, g2 = Gn[r, i - 1], Gn[r, i], Gn[r, i + 1]; den = g0 - 2 * g1 + g2
            di = float(np.clip(0.5 * (g0 - g2) / den, -0.5, 0.5)) if den < 0 else 0.0
            lagen.append(float(np.interp(i + di, np.arange(len(achse)), achse))); reihen.append(r)
        if len(lagen) < max(3, 0.5 * LAENGE_MIN * Gn.shape[0]): je[fo.name] = dict(grund=f"Kante nur in {len(lagen)} von {Gn.shape[0]} Zeilen"); continue
        x = float(np.median(lagen))
        fit = None
        if e["art"] == "bogen":
            xs, fit = _bogen_scheitel_fit(uk[reihen], np.asarray(lagen) + pr[reihen, 1], pr)
            if xs is not None: x = xs
        C = fo.k.C - zone["O"]; ca = float(C @ (zone["eu"] if sen else zone["ez"])); cb = float(C @ zone["en"])
        cams.append((ca, cb)); obs.append((x, w)); je[fo.name] = dict(lage_w=round(x, 4), zeilen=len(lagen), **({"bogen_fit": fit} if fit else {}))
    namen = [n for n in je if "lage_w" in je[n]]
    ger = sum(1 for n in namen if je[n].get("bogen_fit") == "gerade")
    if e["art"] == "bogen" and ger > 0.5 * len(namen):
        return dict(urteil="kein Mass", gerade=True, grund=f"Kandidat ist in {ger}/{len(namen)} Fotos eine GERADE Linie (Fuge/Gesims), kein Bogen", je_foto=je)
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
    # 04.12.2026 (Synthetik Bogen: alle Kameras auf gleicher Hoehe/Entfernung -> alle Peilstrahlen in (z, w) aus EINEM Punkt, Loesung = Kamera, Rest 0,
    # SE 0 = 'trianguliert'): Strahlwinkel-Spanne < TRI_SPANNE_MIN_GRAD oder Loesung ausserhalb des Sweep-Bereichs -> keine Triangulation
    wink = [math.degrees(math.atan2(o[1] - c[1], o[0] - c[0])) for c, o, k in zip(cams, obs, keep) if k]
    spanne = (max(wink) - min(wink)) if wink else 0.0
    if spanne < TRI_SPANNE_MIN_GRAD or not (zone["w0"] - dw <= X[1] <= zone["w1"] + dw): se = np.array([se[0], np.inf])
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
    # 04.12.2026 KREISMITTE als eigenes Mass (Uhr u/z, MASS_ZIEL mitte_u/mitte_z): Mittelpunkt je Foto auf der Ebene w_sweep, entlang des Sehstrahls auf die
    # (triangulierte) Tiefe w gebracht -> Median + MAD je Achse (vorher nur Median ohne Streuung, nicht auf w umgerechnet)
    O_, eu_, ez_, en_ = (np.asarray(zone[k_], float) for k_ in ("O", "eu", "ez", "en")); w_s = cand["w"]; mu, mz = [], []
    for nm in namen:
        C_ = kam[nm].C; P_ = O_ + je[nm]["u"] * eu_ + je[nm]["z"] * ez_ + w_s * en_; den = float((P_ - C_) @ en_)
        t_ = (w - float((C_ - O_) @ en_)) / den if abs(den) > 1e-9 else 1.0; X_ = C_ + t_ * (P_ - C_) - O_
        mu.append(float(X_ @ eu_)); mz.append(float(X_ @ ez_)); je[nm]["u_auf_w"] = round(mu[-1], 4); je[nm]["z_auf_w"] = round(mz[-1], 4)
    mu, mz = np.array(mu)[keep], np.array(mz)[keep]; cu, cz = float(np.median(mu)), float(np.median(mz))
    su_, sz_ = float(1.4826 * np.median(np.abs(mu - cu))), float(1.4826 * np.median(np.abs(mz - cz)))
    for nm, k in zip(namen, keep): je[nm]["genutzt"] = bool(k)
    return dict(urteil="gemessen", r=round(r, 4), u=round(cu, 4), z=round(cz, 4), w=round(w, 4), se_w=round(se_w, 4) if np.isfinite(se_w) else None,
                streuung_m=round(mad, 4), se_m=round(mad / math.sqrt(n), 4), streuung_u=round(su_, 4), se_u=round(su_ / math.sqrt(n), 4),
                streuung_z=round(sz_, 4), se_z=round(sz_ / math.sqrt(n), 4), n_fotos=n, modus=modus, fotos=[nm for nm, k in zip(namen, keep) if k], je_foto=je)


# ================================================================================================ Gesamte Suche
def suche(zone, kameras, bild_laden, erwartet, maske_laden=None, n_fotos=None, px=PX_M, dw=DW_M, fotowahl_an=True, protokoll=None, je_kante=True):
    """Hauptfunktion. kameras {name: FW.Kam}; erwartet [dict] (Schnittstelle s. Modulkopf). -> dict(fotowahl, kanten {name: Messung}, kandidaten, zuordnung).
    je_kante (04.12.2026, Standard an): FOTOWAHL JE ZIELKANTE (fotowahl.fotowahl_je_kante: Streifen um die Kante auf ihrer Tiefe, bevorzugter Blick von
    aussen auf genau diese Kante, bauart_kanten.blick_aussen) fuer Linien/Boegen; Kreise nehmen die Fotowahl der ganzen Zone. Echt 04.12.: die Wahl fuer die
    ganze Zone gab der rechten Vorbau-Ecke nur Fotos von innen (-20..-57 Grad) -> Tiefe nicht trianguliert. je_kante=False = alter Weg (eine Wahl je Zone)."""
    t0 = time.time(); nv = max(3 * n_fotos, 24) if n_fotos else None
    lin = [e for e in erwartet if e["art"] != "kreis"]; mit_kreis = any(e["art"] == "kreis" for e in erwartet)
    JK = {}
    if fotowahl_an:
        FWR = FW.fotowahl(FW.vorauswahl(kameras, zone, nv), zone, bild_laden, maske_laden, n_max=n_fotos) if (mit_kreis or not je_kante or not lin) else None
        if je_kante and lin: JK = FW.fotowahl_je_kante(kameras, zone, lin, bild_laden, maske_laden, n_max=n_fotos, n_vorauswahl=nv)
    else:
        gw = list(kameras)[:n_fotos] if n_fotos else list(kameras)
        FWR = dict(gewaehlt=gw, ausgeschlossen={}, je_foto={}, genug=len(gw) >= MIN_FOTOS)
    if FWR is None:                                                       # nur Linien: Zusammenfassung der Wahlen je Kante
        gw = sorted({n for r in JK.values() for n in r["gewaehlt"]})
        aus = {}                                                          # ausgeschlossen = fuer KEINE Kante gewaehlt (Grund der ersten Kante)
        for k_, r in JK.items():
            for n, g in r["ausgeschlossen"].items():
                if n not in gw and n not in aus: aus[n] = f"{g} [Kante {k_}]"
        FWR = dict(gewaehlt=gw, ausgeschlossen=aus, je_foto={n: v for r in JK.values() for n, v in r["je_foto"].items() if n in gw}, genug=len(gw) >= MIN_FOTOS,
                   konstanten=next(iter(JK.values()))["konstanten"] if JK else None)
    out = dict(fotowahl=dict(gewaehlt=FWR["gewaehlt"], ausgeschlossen=FWR["ausgeschlossen"], je_foto=FWR.get("je_foto"), konstanten=FWR.get("konstanten"),
                             je_kante={k: dict(gewaehlt=r["gewaehlt"], blick=r.get("blick"), vorauswahl=r.get("vorauswahl"), n_aus=len(r["ausgeschlossen"]),
                                               aus_gruende=_gruende(r["ausgeschlossen"])) for k, r in JK.items()}))
    satz = {e["name"]: (JK[e["name"]]["gewaehlt"] if e["name"] in JK else FWR["gewaehlt"]) for e in erwartet}
    if all(len(v) < MIN_FOTOS for v in satz.values()):
        out.update(urteil="kein Mass", grund=f"{max(len(v) for v in satz.values())} gute Fotos < {MIN_FOTOS}" + (" (Fotowahl je Kante)" if JK else "")); return out
    fotos, idx = [], {}
    for nm in [n for n in FWR["gewaehlt"]] + sorted({n for v in satz.values() for n in v} - set(FWR["gewaehlt"])):
        b = bild_laden(nm)
        if b is None: continue
        try: fotos.append(FotoGPU(kameras[nm], b, zone, px, maske_laden(nm) if maske_laden else None)); idx[nm] = len(fotos) - 1
        except ValueError as ex: out["fotowahl"]["ausgeschlossen"][nm] = str(ex)
    if not fotos:
        out.update(urteil="kein Mass", grund="kein Foto ladbar"); return out
    jk = {k: {idx[n] for n in v if n in idx} for k, v in satz.items()}
    fo_e = lambda e: [fotos[i] for i in sorted(jk[e["name"]])]
    S = sweep(zone, fotos, erwartet, px, dw, je_kante=jk)
    kand = {}
    for e in erwartet:
        if e["art"] == "kreis": kand[e["name"]] = S["kreis"][e["name"]]
        elif e["art"] == "bogen": kand[e["name"]], _ = bogen_kandidaten(S["B"][e["name"]], S["ws"], S["zz"])
        else: kand[e["name"]], _ = linien_kandidaten(S["F"][e["name"]], S["ws"], S["uu"] if e["art"] == "senkrecht" else S["zz"])
    # Schein-/Schmierkanten: der Sweep zeigt eine echte Kante auch auf anderen Tiefen, verschoben entlang der Blickrichtungen (Parallaxe); zwei parallele
    # Kanten (Laibung + Fuge 0,2 m) bilden fuer verschiedene Fotos ein Scheinmuster vor der Wand (Synthetik Tor 04.12.: w +0,2, c 0,93-0,98)
    for e in erwartet:
        if e["art"] != "kreis" and fo_e(e): geister({e["name"]: kand[e["name"]]}, fo_e(e), zone, [e])
    # Fugen = keine erwartete Kante: Kandidaten, die eine Seite einer Fuge (Streifen) sind, sind fuer keine erwartete Kante zulaessig
    for e in erwartet:
        if e["art"] == "kreis" or not fo_e(e): continue
        for c in kand[e["name"]]:
            st = streifen(zone, fo_e(e), e, c, px); c.setdefault("streifen", {})[e["name"]] = st
        fugen = [c for c in kand[e["name"]] if c["streifen"][e["name"]].get("fuge")]
        for c in kand[e["name"]]:
            st = c["streifen"][e["name"]]
            # Gegenseite derselben Fuge (der Sweep liefert sie oft als eigenen Kandidaten auf etwas anderer Tiefe): Lage = Fugenkante + Abstand (+-TOL_M)
            par = next((f for f in fugen if f is not c and abs(f["lage"] + f["streifen"][e["name"]]["abstand_m"] - c["lage"]) <= TOL_M and abs(f["w"] - c["w"]) <= 2 * DW_M), None)
            if st.get("fuge") or par is not None:
                c.setdefault("zulaessig", {})[e["name"]] = False
                c.setdefault("grund_unzulaessig", {})[e["name"]] = (f"Fuge (Gegensprung {st['abstand_m']:+.3f} m in {st['fotos_mit']}/{st['n']} Fotos)" if st.get("fuge")
                                                                    else f"Gegenseite der Fuge bei {par['lage']:+.3f}")
    out["kandidaten"] = {k: v[:80] for k, v in kand.items()}
    erg = {}; zu = {}
    # je Formfamilie eine Zuordnung mit gemeinsamer Verschiebung; Boegen eigene Gruppe (04.12.2026, Synthetik Bogen: Scheitel daneben, Sohle nicht -
    # in EINER Gruppe mit den Sohlen Scheitel +40 cm / -3,4 cm). Die Verschiebung jeder Gruppe ist auf RAND_M begrenzt (zuordnen, s. dort).
    for gruppe in (("senkrecht",), ("waagerecht",), ("bogen",), ("kreis",)):
        E = [e for e in erwartet if e["art"] in gruppe]
        if not E: continue
        art = gruppe[0]
        for _runde in range(BOGEN_RUNDEN if "bogen" in gruppe else 1):
            wahl, info = zuordnen(E, kand); zu[art] = info
            if wahl is None:
                for e in E: erg[e["name"]] = dict(urteil="kein Mass", grund=info.get("grund"))
                break
            for e in E:
                c = wahl[e["name"]]
                if c is None:
                    g = (info.get("fehlt") or {}).get(e["name"], "nicht zugeordnet")
                    if len(jk[e["name"]]) < MIN_FOTOS: g = f"nur {len(jk[e['name']])} gute Fotos fuer diese Kante (Fotowahl je Kante, < {MIN_FOTOS}); " + g
                    erg[e["name"]] = dict(urteil="kein Mass", grund=g); continue
                if not e.get("ziel", True):                                                                     # Musterkante, kein Mass
                    erg[e["name"]] = dict(urteil="zugeordnet", w=c.get("w"), kandidat=c, **({k: c[k] for k in ("u", "z", "r")} if art == "kreis" else dict(lage=c.get("lage"), su=c.get("su")))); continue
                if art == "kreis": erg[e["name"]] = dict(kreis_messen(zone, fo_e(e), e, c, px), kandidat=c); continue
                m = linie_messen(zone, fo_e(e), e, c, px, dw=dw)
                if c.get("w_mittel") is not None and abs(c["w_mittel"] - c["w"]) > TOL_M and (m.get("urteil") != "gemessen" or m.get("se_w") is None):
                    # Tiefe auf w nicht trianguliert: auf der Grat-Tiefe mit den meisten Fotos (Schraegsichten) messen (Synthetik Vorbau rechts: w* 0,83 ->
                    # 'Tiefe aus dem Sweep', Aussensichten fanden die Kante dort nicht)
                    m3 = linie_messen(zone, fo_e(e), e, dict(c, w=c["w_mittel"]), px, dw=dw)
                    if m3.get("urteil") == "gemessen" and m3.get("se_w") is not None: m3["tiefe_start"] = f"w_mittel {c['w_mittel']:.3f} statt w {c['w']:.3f}"; m = m3
                if m.get("urteil") == "gemessen" and m.get("se_w") is not None and abs(m["w"] - c["w"]) > TOL_M:
                    # 04.12.2026: einmal auf der triangulierten Tiefe nachmessen - Fotos, deren Kante auf der Sweep-Tiefe ausserhalb +-TOL lag (Schraegsichten,
                    # grosse Parallaxe), werden dort gefunden; gilt nur, wenn dann mindestens so viele Fotos messen
                    m2 = linie_messen(zone, fo_e(e), e, dict(c, w=m["w"]), px, dw=dw)
                    if m2.get("urteil") == "gemessen" and m2.get("n_fotos", 0) >= m.get("n_fotos", 0): m2["nachgemessen_von_w"] = round(float(c["w"]), 4); m = m2
                erg[e["name"]] = dict(m, kandidat=c)
            # 04.12.2026 (Synthetik Bogen Start +0,25/+0,2 m): eine waagerechte Mauerwerksfuge nahe dem Scheitel gewann die Zuordnung; der Kreisfit je Foto
            # erkennt sie als GERADE -> fuer diese Kante unzulaessig, Zuordnung der Bogengruppe neu (hoechstens BOGEN_RUNDEN)
            ger = [e for e in E if erg.get(e["name"], {}).get("gerade")]
            if not ger: break
            for e in ger:
                c = wahl[e["name"]]; c.setdefault("zulaessig", {})[e["name"]] = False
                c.setdefault("grund_unzulaessig", {})[e["name"]] = "gerade Linie (Fuge/Gesims), kein Bogen (Kreisfit je Foto)"
    out.update(kanten=erg, zuordnung=zu, sekunden=round(time.time() - t0, 1), urteil="gemessen" if any(v.get("urteil") == "gemessen" for v in erg.values()) else "kein Mass")
    out["_fotos"] = fotos; out["_sweep"] = S; out["_satz"] = {k: sorted(v) for k, v in jk.items()}
    return out


def _gruende(aus):
    """Ausschlussgruende einer Fotowahl zaehlen (Bericht je Kante): {'zu schraeg': 12, ...}"""
    z = {}
    for g in aus.values():
        k = str(g).split(" (")[0]; z[k] = z.get(k, 0) + 1
    return z


# ================================================================================================ Erwartete Kanten (nur aus tools/bauart_kanten.py)
_BAUART = {}


def bauart_liste(audit_dir):
    """Alle erwarteten Kanten des Objekts (bauart_kanten.kanten_objekt), je Masslisten-Stand zwischengespeichert."""
    import bauart_kanten as BA
    d = os.path.abspath(audit_dir)
    key = (d, tuple(sorted((f, os.path.getmtime(os.path.join(d, f))) for f in os.listdir(d) if f.endswith("_auto.json")))) if os.path.isdir(d) else (d,)
    if key not in _BAUART: _BAUART.clear(); _BAUART[key] = BA.kanten_objekt(d)
    return _BAUART[key]


def erwartete_kanten(J, datei, pfad, familie=None, audit_dir=None, kanten=None):
    """Massliste-Parameter -> (erwartete Kanten, Teilkasten [u0, u1, z0, z1], rechner(kanten) -> wert/se/streuung/fotos) oder (None, None, None).
    EINE Quelle (Regel 'Eine Entscheidung = eine Funktion', 04.12.2026): tools/bauart_kanten.py - der Baustein des Parameters (mass_ziel) nennt ALLE seine
    Kanten (Rahmen + Gewaende-Aussenkante, Rahmen + Laibung, Uhr-Umriss + Ringe, Nische + Fensterrahmen); hier nur in Grundformen der Suche umgesetzt
    (bauart_kanten.grundformen) und um die Felder der Suche ergaenzt: name, art senkrecht/waagerecht/kreis, lage, bereich, w (+ w_alt: gleiche Lage, andere
    Tiefe = Doppelkante in der Tiefe, z. B. Rahmen/Laibung), kantenart, teil, seite,
    ziel (misst den Parameter). Kantenart 'fuge' des Bausteins (Ziffernband der Uhr, Profilknick) ist Musterkante, nie Ziel
    (echt 04.12.: ohne sie nahm der Uhr-Umriss den Ziffernring r 2,41); Mauerfugen sind keine erwartete Kante (streifen()). J/familie bleiben fuer die Aufrufer-Schnittstelle (nicht benutzt)."""
    import bauart_kanten as BA
    K = kanten if kanten is not None else bauart_liste(audit_dir)
    z = BA.mass_ziel(K, datei, pfad)
    if z is None: return None, None, None
    gr = z["groesse"]
    P = np.vstack([k["uzw"][:, :2] for k in z["kanten"]]); mu, mz = 0.5 * (P.min(0) + P.max(0))
    def liste(formen):
        E = []
        for k in z["kanten"]:                                              # 'fuge' des Bausteins (Ziffernband, Profilknick): erwartet, nie Ziel - faengt ihre Kandidaten
            for g in BA.grundformen(k):
                if g["form"] not in formen: continue
                f_ = g["form"]
                if f_ == "kreis":
                    seite = None; nm = f"{k['art']}:r{g['lage'][2]:.3f}"
                else:
                    mitte = mu if f_ == "senkrecht" else mz; klein = g["lage"] < mitte
                    seite = ("links" if klein else "rechts") if f_ == "senkrecht" else ("unten" if klein else "oben")
                    rest = k["teil"][len(k["baustein"]):].strip("/") or k["bauart"]; nm = f"{rest}:{k['art']}:{seite}" + (":bogen" if f_ == "bogen" else "")
                ziel = k["teil"] == z["ziel_teil"] and k["art"] == z["ziel_art"] and (f_ == "kreis" or gr not in ("links", "rechts", "unten", "oben") or seite == gr)
                gleich = next((e for e in E if e["art"] == f_ and (abs(e["lage"][2] - g["lage"][2]) < 1e-3 and np.hypot(e["lage"][0] - g["lage"][0], e["lage"][1] - g["lage"][1]) < 1e-3
                                                                    if f_ == "kreis" else abs(e["lage"] - g["lage"]) < 1e-3)), None)
                if gleich is not None:                                 # gleiche Lage, andere Tiefe (Rahmen/Laibung frontal) -> eine Zuordnung, Tiefe aus w_alt
                    gleich["w_alt"].append(g["w"]); gleich["kantenart"] += "+" + k["art"]; gleich["ziel"] |= ziel
                    continue
                e = dict(name=nm, art=f_, lage=g["lage"], bereich=g.get("bereich"), w=g["w"], w_alt=[g["w"]], kantenart=k["art"], teil=k["teil"], seite=seite,
                         ziel=ziel, doppel=[], blick=list(BA.blick_aussen(k["art"], g["w"], seite)))
                if f_ == "bogen": e.update(profil=g["profil"], scheitel_u=g["scheitel_u"])
                E.append(e)
        return E
    # Formfamilie der Groesse: Kreis (Radius/Durchmesser/Mitte), waagerecht (unten/oben; ein Bogenscheitel ist 'oben' als Kurvenkante), sonst senkrecht;
    # Tiefe: senkrechte Kanten des Ziels, sonst waagerechte (Band/Gesims: Ober-/Unterkante trianguliert in (z, w))
    if gr in KREIS_ALLE: E = liste(("kreis",))
    elif gr in ("unten", "oben"): E = liste(("waagerecht", "bogen"))
    else:
        E = liste(("senkrecht",))
        if gr == "tiefe" and not any(e["ziel"] for e in E): E = liste(("waagerecht", "bogen"))
    if not any(e["ziel"] for e in E): return None, None, None
    form = "kreis" if E[0]["art"] == "kreis" else ("senkrecht" if E[0]["art"] == "senkrecht" else "waagerecht")
    for e in E:                                                        # Doppelkanten derselben Bausteins (Bericht): Partner + Abstand
        e["doppel"] = [[q["name"], round(abs(_schluessel(q) - _schluessel(e)), 4)] for q in E if q is not e and q["teil"].split("/")[:3] == e["teil"].split("/")[:3]]
    zn = [e["name"] for e in E if e["ziel"]]
    if form == "kreis":
        ex = [(e["lage"][0] - e["lage"][2], e["lage"][0] + e["lage"][2], e["lage"][1] - e["lage"][2], e["lage"][1] + e["lage"][2]) for e in E]
        if gr in ("mitte_u", "mitte_z"): rechner = lambda K_, n=zn[0], a=gr[-1]: _wert_kreis_mitte(K_, n, a)
        else: f = 2.0 if gr == "durchmesser" else 1.0; rechner = lambda K_, n=zn[0], f=f: _wert_kreis(K_, n, f)
    else:
        ex = [((e["lage"], e["lage"], *e["bereich"]) if form == "senkrecht" else
               (*e["bereich"], e["lage"] + min([0.0] + [p[1] for p in e.get("profil") or []]), e["lage"])) for e in E]
        zl = sorted([e for e in E if e["ziel"]], key=lambda e: e["lage"])
        if gr == "tiefe": rechner = lambda K_, ns=[e["name"] for e in zl]: _wert_tiefe(K_, 0.0, ns)
        elif gr == "abstand" and len(zl) == 2: rechner = lambda K_, a=zl[0]["name"], b=zl[1]["name"]: _wert_abstand(K_, a, b)
        elif gr == "mitte" and len(zl) == 2: rechner = lambda K_, a=zl[0]["name"], b=zl[1]["name"]: _wert_mitte(K_, a, b)
        elif len(zl) == 1: rechner = lambda K_, n=zl[0]["name"]: _wert_lage(K_, n)
        else: return None, None, None
    ex = np.array(ex, float); kasten = [float(ex[:, 0].min()), float(ex[:, 1].max()), float(ex[:, 2].min()), float(ex[:, 3].max())]
    return E, kasten, rechner


def _wert_lage(K, n):
    m = K.get(n) or {}
    if m.get("urteil") != "gemessen": return None
    return dict(wert=m["lage"], se_m=m["se_m"], streuung_m=m["streuung_m"], fotos=m["fotos"], n_fotos=m["n_fotos"])


def _wert_abstand(K, a, b):
    ma, mb = K.get(a) or {}, K.get(b) or {}
    if ma.get("urteil") != "gemessen" or mb.get("urteil") != "gemessen": return None
    return dict(wert=round(mb["lage"] - ma["lage"], 4), se_m=round(math.hypot(ma["se_m"], mb["se_m"]), 4), streuung_m=round(math.hypot(ma["streuung_m"], mb["streuung_m"]), 4),
                fotos=sorted(set(ma["fotos"]) | set(mb["fotos"])), n_fotos=min(ma["n_fotos"], mb["n_fotos"]))


def _wert_mitte(K, a, b):
    r = _wert_abstand(K, a, b)
    if r is None: return None
    return dict(r, wert=round(0.5 * (K[a]["lage"] + K[b]["lage"]), 4), se_m=round(0.5 * r["se_m"], 4), streuung_m=round(0.5 * r["streuung_m"], 4))


def _wert_kreis(K, n="kreis", f=2.0):
    m = K.get(n) or {}
    if m.get("urteil") != "gemessen": return None
    return dict(wert=round(f * m["r"], 4), se_m=round(f * m["se_m"], 4), streuung_m=round(f * m["streuung_m"], 4), fotos=m["fotos"], n_fotos=m["n_fotos"])


def _wert_kreis_mitte(K, n, achse):
    """Kreismitte u bzw. z (04.12.2026, Uhr u/z): Median der Mittelpunkte je Foto auf der Kreistiefe, SE = MAD / sqrt(n)."""
    m = K.get(n) or {}
    if m.get("urteil") != "gemessen" or m.get("se_" + achse) is None: return None
    return dict(wert=m[achse], se_m=m["se_" + achse], streuung_m=m["streuung_" + achse], fotos=m["fotos"], n_fotos=m["n_fotos"])


def _wert_tiefe(K, w_bezug, namen=("links", "rechts")):
    # Tiefe ist nur gemessen, wenn BEIDE Kanten trianguliert sind (Peilstrahlen schneiden sich); Sweep-Tiefe frontaler Fotos ist kein Mass
    # (echt 03.12. Vorbau f00: eine Seite nur Sweep, die andere aus 4 Fotos -> 1,86 statt 1,30; 'Ausladung braucht Schraegsichten').
    ms = [m for m in (K.get(n) or {} for n in namen) if m.get("urteil") == "gemessen" and m.get("se_w") is not None]
    if len(ms) < 2: return None
    ws = np.array([m["w"] for m in ms]); se = np.array([m["se_w"] for m in ms])
    wgt = 1 / np.maximum(se, 1e-4) ** 2; w = float((ws * wgt).sum() / wgt.sum())
    return dict(wert=round(w - w_bezug, 4), se_m=round(float(1 / math.sqrt(wgt.sum())), 4), streuung_m=round(float(np.std(ws)) if len(ws) > 1 else float(se[0]), 4),
                fotos=sorted(set().union(*[m["fotos"] for m in ms])))


# ================================================================================================ Bild
def bild(out, e_liste, zone, ziel, start=None, n=6, px=PX_M):
    """Kontrollbild: je Foto (bis n) das entzerrte Zonenbild auf der Tiefe der gemessenen Kante(n), gruen = gemessene Kante (Parameter), gelb = zugeordnete
    Musterkante (z. B. Gewaende-Aussenkante), rot = Startmodell (alle erwarteten Kanten des Bausteins)."""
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
            for farbe, q in (((0, 0, 255), e), ((0, 255, 0), m if m.get("urteil") == "gemessen" else None), ((0, 220, 255), m if m.get("urteil") == "zugeordnet" else None)):
                if q is None: continue
                if e["art"] == "senkrecht":
                    x = ui(q["lage"]); a, b = e["bereich"]; cv2.line(im, (x, zi(max(a, b))), (x, zi(min(a, b))), farbe, 1)
                elif e["art"] == "waagerecht":
                    y = zi(q["lage"]); a, b = e["bereich"]; cv2.line(im, (ui(min(a, b)), y), (ui(max(a, b)), y), farbe, 1)
                elif e["art"] == "bogen":
                    su = float((q.get("kandidat") or q).get("su") or 0.0) if q is not e else 0.0; u_s = float(e.get("scheitel_u", 0.0)) + su
                    pts = np.array([[ui(u_s + du), zi(q["lage"] + dz)] for du, dz in e["profil"]], np.int32); cv2.polylines(im, [pts], False, farbe, 1)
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
        if len(cache) > 48: cache.pop(next(iter(cache)))             # 04.12.: Fotowahl je Kante liest dieselben Fotos fuer mehrere Kanten
        cache[n] = b; return b
    sm = os.path.join(PF.cache_ordner("stoermaske"), nm_obj, "roh")
    def maske_laden(n):
        m = cv2.imread(os.path.join(sm, n + ".png"), cv2.IMREAD_GRAYSCALE)
        if m is None: return None
        if (m.shape[1], m.shape[0]) != (kams[n].W, kams[n].H): m = cv2.resize(m, (kams[n].W, kams[n].H), interpolation=cv2.INTER_NEAREST)
        return m == 0
    return kams, bild_laden, maske_laden


def parameter_messen(p, J, kams, bild_laden, maske_laden, n_fotos=12, aus=None, bilder=True, audit_dir=None, je_kante=True):
    """Ein Massliste-Parameter (bauteil_korrektur.parameter_kandidaten) -> Protokoll im Format der Hand-Protokolle (quelle auto)."""
    import bauteil_korrektur as BK
    E, kasten, rechner = erwartete_kanten(J, p["datei"], p["pfad"], p["familie"], audit_dir=audit_dir)
    pid = "fs_" + __import__("hashlib").md5((p["datei"] + ":" + p["pfad"]).encode()).hexdigest()[:8]
    prot = dict(id=pid, datei=p["datei"], pfad=p["pfad"], name=f"{p['pfad']} ({p['familie']})", wert_vorher=p["wert"], quelle="auto",
                methode="foto_suche: Fotowahl + Suche vom Foto aus (Sweep, Triangulation)", zeit=time.strftime("%Y-%m-%d %H:%M:%S"))
    if E is None:
        import bauart_kanten as BA
        mz0 = BA.mass_ziel(bauart_liste(audit_dir), p["datei"], p["pfad"]) if audit_dir else None
        aus_ = next((g for (sl, r), g in BA.MASS_AUSNAHMEN.items() if mz0 is None and p["pfad"].endswith("/" + r)), None)
        prot.update(urteil="kein Mass", grund=("keine erwarteten Kanten fuer diesen Parameter (bauart_kanten.mass_ziel kennt das Feld nicht)" + (f"; MASS_AUSNAHMEN: {aus_}" if aus_ else ""))
                    if mz0 is None else f"Zielkante {mz0['ziel_teil']} ({mz0['ziel_art']}, {mz0['groesse']}) hat keine Grundform der Suche (bauart_kanten.grundformen: "
                    "Seite kuerzer als GRUNDFORM_MIN_M, Spitzbogen-Scheitel = Ecke oder Bogen ohne flachen Scheitelbereich)"); return prot
    import bauart_kanten as BA
    mz = BA.mass_ziel(bauart_liste(audit_dir), p["datei"], p["pfad"]) if audit_dir else None   # Element der Massliste + Groesse (fuer uebernehmen)
    if mz: prot.update(element=mz["element"], mass_schluessel=mz.get("schluessel"), groesse=mz["groesse"], ziel_art=mz["ziel_art"])
    z = p["zone"]; u0, u1, z0, z1 = kasten
    ws = [x for e in E for x in (e.get("w_alt") or [e.get("w")]) if x is not None]; w0 = min([-RAND_M] + [w - RAND_M for w in ws]); w1 = max([RAND_M] + [w + RAND_M for w in ws])   # Tiefe ebenso grob
    zone = FW.zone_fassade(z["o"], z["d"], z["n"], min(u0, u1) - RAND_M, max(u0, u1) + RAND_M, min(z0, z1) - RAND_M, max(z0, z1) + RAND_M, w0, w1, 0.0)
    # Kandidaten: geometrische Vorauswahl (fotowahl.vorauswahl, je Zone bzw. je Zielkante in suche), dann Fotowahl mit Bild
    out = suche(zone, kams, bild_laden, E, maske_laden, n_fotos=n_fotos, je_kante=je_kante)
    prot["zone"] = {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in zone.items()}; prot["erwartet"] = E
    prot["fotowahl"] = dict(gewaehlt=out["fotowahl"]["gewaehlt"], ausgeschlossen=out["fotowahl"]["ausgeschlossen"],
                            je_foto={n: out["fotowahl"]["je_foto"][n] for n in out["fotowahl"]["gewaehlt"] if n in (out["fotowahl"].get("je_foto") or {})} if out["fotowahl"].get("je_foto") else None,
                            je_kante=out["fotowahl"].get("je_kante"), kandidaten_geprueft=max(3 * n_fotos, 24))
    prot["kanten"] = {k: {kk: vv for kk, vv in v.items() if kk != "je_foto"} for k, v in (out.get("kanten") or {}).items()}
    prot["kanten_je_foto"] = {k: v.get("je_foto") for k, v in (out.get("kanten") or {}).items()}
    prot["zuordnung"] = out.get("zuordnung"); prot["kandidaten"] = out.get("kandidaten"); prot["sekunden"] = out.get("sekunden")
    w_ = rechner(out.get("kanten") or {}) if out.get("kanten") else None
    if w_ is None:
        gr = out.get("grund") or "; ".join(f"{k}: {v.get('modus') or v.get('grund')}" for k, v in (out.get("kanten") or {}).items())
        prot.update(urteil="kein Mass", grund=gr or "erwartete Kanten nicht in >= 3 Fotos gemessen")
    else: prot.update(urteil="gemessen", wert=w_["wert"], se_m=w_["se_m"], streuung_m=w_["streuung_m"], fotos=w_["fotos"], n_fotos=w_.get("n_fotos", len(w_["fotos"])),
                      abweichung_zum_start_m=round(w_["wert"] - float(p["wert"]), 4))
    fz = sorted({f for m in (out.get("kanten") or {}).values() for f in (m.get("fotos") or [])})   # Kamerazentren der messenden Fotos (Standpunkt-Pruefung der Uebernahme)
    prot["kamera_C"] = {f: [round(float(x), 3) for x in kams[f].C] for f in fz if f in kams}
    if bilder and aus and out.get("_fotos"):
        prot["bild"] = bild(out, E, zone, os.path.join(aus, pid + ".jpg"))
    return prot


# ================================================================================================ Uebernahme (04.12.2026)
# Die Stufe misst; mit --uebernehmen (Kette: MIT_FOTO_SUCHE_UEBERNAHME=1, Standard AUS bis ein Kettenlauf es am Bild neben Bestand abnimmt) schreibt sie ein
# Mass in die Massliste - nur mit Urteil 'gemessen', >= MIN_FOTOS Fotos, SE <= rueckrechnung.SE_MAX_M (dieselbe Genauigkeitsschwelle wie die Rueckrechnung,
# kein eigener Wert) und passender Formklasse. Ein Element bekommt die gestalt_quelle (Werkzeug 'foto_suche') erst, wenn ALLE Kantenmasse seiner Bauart
# (bauart_kanten.MASS_ZIEL, soweit in der Massliste vorhanden) aus der Foto-Suche stammen - ein halb gemessenes Fenster zaehlt nicht als Vektor aus Fotomass.
FORM_JE_GROESSE = {"durchmesser": "kreis", "radius": "kreis", "mitte_u": "kreis", "mitte_z": "kreis", "unten": "waagerecht", "oben": "waagerecht"}   # sonst senkrecht (wie erwartete_kanten)
FAMILIE = {"waagerecht": ("waagerecht", "bogen"), "bogen": ("waagerecht", "bogen")}                 # Bogenscheitel = Lage z wie eine waagerechte Kante
KREIS_GROESSEN = ("durchmesser", "radius")
STANDPUNKT_M = 1.0          # Fotos mit Kamerazentren < 1 m auseinander = EIN Standpunkt (Handy-Serie ohne Ortswechsel) (Register: Klasse B)


def standpunkte(C, d=STANDPUNKT_M):
    """Kamerazentren [(x, y, z)] -> Zahl unabhaengiger Standpunkte (gierige Ueberdeckung: neuer Standpunkt erst > d von allen bisherigen).
    Echt 04.12.: Durchfahrt f01 'gemessen' aus 3 Fotos derselben Sekunden-Serie (153556/153557/153600, ein Standpunkt) - Linien im Bild nicht auf der Laibung;
    V3-Rezept B1 verlangt >= 3 Fotos aus VERSCHIEDENEN Richtungen."""
    R = []
    for c in C:
        c = np.asarray(c, float)
        if all(np.linalg.norm(c - r) > d for r in R): R.append(c)
    return len(R)


def _soll_ist(e, m):
    """Erwartete Kante e, Messung m -> (Sollwert, Istwert) der Lage (Kreis: Radius, sonst u bzw. z)."""
    return (e["lage"][2], m.get("r")) if e.get("art") == "kreis" else (e["lage"], m.get("lage"))


def formklasse(prot):
    """Passt die gemessene Kante zur Formklasse der Bauart? -> (ok, grund). Jede Zielkante: Form (kreis/senkrecht/waagerecht) wie die Groesse verlangt, keine
    Musterkante 'fuge', Urteil 'gemessen', und unter allen erwarteten Kanten derselben Form des Bausteins liegt die Messung (nach der gemeinsamen Verschiebung der
    Zuordnung) der ZIELKANTE am naechsten - sonst hat die Suche die Nachbarkante (Ring, Ziffernband, Laibung) gemessen."""
    gr = prot.get("groesse"); E = prot.get("erwartet") or []; K = prot.get("kanten") or {}
    if not gr: return False, "Protokoll ohne Groesse (bauart_kanten.mass_ziel)"
    form = FORM_JE_GROESSE.get(gr, "senkrecht"); ziel = [e for e in E if e.get("ziel")]
    if not ziel: return False, "keine Zielkante im Protokoll"
    fam = FAMILIE.get(form, (form,))
    for e in ziel:
        Z = prot.get("zuordnung") or {}
        vs = (next((Z[k] for k in (e.get("art"), form, "waagerecht") if k in fam + (form,) and Z.get(k)), {}) or {}).get("verschiebung") or []
        s = float(vs[0]) if (form != "kreis" and vs) else 0.0                              # Kreis: Verschiebung betrifft die Mitte, nicht den Radius
        if e.get("art") not in fam: return False, f"Zielkante {e['name']} ist {e.get('art')}, Groesse {gr} verlangt {form}"
        if "fuge" in str(e.get("kantenart") or "").split("+"): return False, f"Zielkante {e['name']} ist Musterkante 'fuge' (nie Ziel)"
        m = K.get(e["name"]) or {}
        if m.get("urteil") != "gemessen": return False, f"Zielkante {e['name']} nicht gemessen ({m.get('urteil')})"
        _, x = _soll_ist(e, m)
        if x is None: return False, f"Zielkante {e['name']} ohne Lage"
        we, wm = e.get("w"), m.get("w")                                                    # TIEFE (04.12. echt Vorbau rechts: Kante der Loggia-
        if isinstance(we, (int, float)) and isinstance(wm, (int, float)) and abs(wm - we) > RAND_M + TOL_M:   # Rueckwand w -0,69 statt Front 1,3 gemessen)
            return False, f"Tiefe verlassen: Zielkante {e['name']} bei w {wm:+.3f} statt {we:+.3f} (> RAND_M + TOL_M daneben, andere Kante)"
        nb = min((q for q in E if q.get("art") in fam), key=lambda q: abs(_soll_ist(q, {})[0] - (x - s)))
        if nb["name"] != e["name"]:
            return False, (f"Formklasse passt nicht: gemessene Kante {x:.3f} (Verschiebung {s:+.3f}) liegt naeher an {nb['name']} ({_soll_ist(nb, {})[0]:.3f}) "
                           f"als an der Zielkante {e['name']} ({_soll_ist(e, {})[0]:.3f})")
        # MUSTER (04.12.2026, echt seitenkante: Schlitzfenster f01/3 0,14 m breit, Partnerkante +0,93 m auf der Schrift 'St. Georg'; f01/2 Fenster 0,36 m
        # breit gemessen 0,84 m, u1 < u0): nach der gemeinsamen Verschiebung bleibt JEDE zugeordnete Kante des Bausteins (Ziel UND Partner) in ihrer
        # eigenen Haelfte zur naechsten erwarteten Kante anderer Lage - auf BEIDEN Seiten (die Naechste-Kante-Regel oben begrenzt nur die Seite zum
        # Nachbarn; zur offenen Seite lief das Suchfenster bis RAND_M). Sonst ist das Muster (Breite/Hoehe des Bausteins) nicht wiedergefunden.
        for q in ([e] if form == "kreis" else [q for q in E if q.get("art") == e.get("art")]):   # Partner derselben Zuordnungsgruppe (gleiche Verschiebung s)
            xq = _soll_ist(q, K.get(q["name"]) or {})[1] if q is not e else x
            if xq is None: continue
            so = _soll_ist(q, {})[0]
            gaps = [abs(_soll_ist(p, {})[0] - so) for p in E if p.get("art") in fam and p is not q and abs(_soll_ist(p, {})[0] - so) > 1e-3]
            if gaps and abs(xq - s - so) > 0.5 * min(gaps):
                return False, (f"Muster verlassen: {'Zielkante' if q is e else 'Partnerkante'} {q['name']} nach Verschiebung {s:+.3f} um "
                               f"{xq - s - so:+.3f} m daneben > halber Abstand {0.5 * min(gaps):.3f} m zur naechsten erwarteten Kante")
    return True, f"Formklasse {form}: " + ", ".join(e["name"] for e in ziel)


def uebernahme_pruefen(prot, se_max=None):
    """Protokoll eines Parameters -> (ok, grund). Kriterien (Auftrag 04.12.2026, nicht lockern): Urteil 'gemessen', n_fotos >= MIN_FOTOS,
    SE <= rueckrechnung.SE_MAX_M, Element der Massliste bekannt, je Zielkante >= MIN_FOTOS Standpunkte (STANDPUNKT_M), Formklasse passt."""
    import rueckrechnung as RR
    se_max = RR.SE_MAX_M if se_max is None else se_max
    if prot.get("urteil") != "gemessen": return False, f"Urteil '{prot.get('urteil')}' (nur 'gemessen' wird uebernommen)"
    n = prot.get("n_fotos")
    if not isinstance(n, int) or n < MIN_FOTOS: return False, f"nur {n} Fotos (< {MIN_FOTOS})"
    se = prot.get("se_m")
    if not isinstance(se, (int, float)) or not math.isfinite(se) or se > se_max: return False, f"SE {se} m > SE_MAX_M {se_max} m (rueckrechnung)"
    if not isinstance(prot.get("wert"), (int, float)): return False, "kein Wert"
    if not prot.get("element") or not prot.get("mass_schluessel"): return False, "Element der Massliste unbekannt (bauart_kanten.mass_ziel)"
    KC = prot.get("kamera_C") or {}
    for e in [e for e in prot.get("erwartet") or [] if e.get("ziel")]:                    # >= 3 Fotos aus >= 3 STANDPUNKTEN je Zielkante (V3-Rezept B1)
        fo = ((prot.get("kanten") or {}).get(e["name"]) or {}).get("fotos") or []
        ns = standpunkte([KC[f] for f in fo if f in KC])
        if ns < MIN_FOTOS: return False, f"Zielkante {e['name']}: {len(fo)} Fotos aus nur {ns} Standpunkt(en) (> {STANDPUNKT_M} m auseinander; < {MIN_FOTOS})"
    return formklasse(prot)


def _gruppe(schluessel, rest):
    """Kantenmass-Gruppe eines MASS_ZIEL-Felds: Felder mit GLEICHEM Ziel (Teil, Kantenart, Groesse) sind ein Mass - Durchmesser und Radius DERSELBEN Kreiskante
    (Uhr d_aussen = 2 x vektor/ra), Fenster z1 und bogen/scheitel (Bogenscheitel, 04.12.2026), Vorbau ausladung und kanten_mass/ausladung; sonst das Feld selbst."""
    import bauart_kanten as BA
    z = BA.MASS_ZIEL.get((schluessel, rest))
    return (z[0], z[1], "kreis" if z[2] in KREIS_GROESSEN else z[2]) if z else rest


def _faktor(von, nach):
    """Umrechnung zwischen zwei Feldern derselben Gruppe (Radius <-> Durchmesser), sonst 1."""
    if von == nach: return 1.0
    return {("durchmesser", "radius"): 0.5, ("radius", "durchmesser"): 2.0}.get((von, nach), 1.0)


def _hat(el, rest):
    import bauteil_korrektur as BK
    try: return isinstance(BK.pfad_holen(el, rest), (int, float))
    except (KeyError, IndexError, TypeError, ValueError): return False


def uebernehmen(od, erg, zeit=None):
    """Gepruefte Masse in die Masslisten (Objektordner od). Sicherung <datei>.vor_foto_suche (vom Messstand, nicht von einer schon korrigierten Datei),
    Eintrag 'foto_korrektur' AM ELEMENT (quelle foto_suche, Fotos, SE, Zeit; abgeleitete Kreisfelder mit abgeleitet_aus), gestalt_quelle am Element nur bei
    vollstaendigem Kantenmass-Satz. Nur die Zahl aendert sich (kein Teil geloescht/hinzugefuegt, KET52-Lehre). -> Bericht dict(n_werte, n_elemente, parameter, elemente)."""
    import bauteil_korrektur as BK, bauart_kanten as BA, gestalt_quelle as GQ, shutil
    zeit = zeit or time.strftime("%Y-%m-%d %H:%M:%S")
    B = dict(n_werte=0, n_elemente=0, parameter=[], elemente=[], regel="Urteil gemessen, >= %d Fotos aus >= 3 Standpunkten, SE <= rueckrechnung.SE_MAX_M, Formklasse passt; gestalt_quelle nur "
             "bei allen Kantenmassen der Bauart (bauart_kanten.MASS_ZIEL)" % MIN_FOTOS)
    ok_ = {}
    for pr in erg:
        ok, g = uebernahme_pruefen(pr); pr["uebernahme"] = dict(ok=ok, grund=g)
        B["parameter"].append(dict(datei=pr.get("datei"), pfad=pr.get("pfad"), wert_vorher=pr.get("wert_vorher"), wert=pr.get("wert"), se_m=pr.get("se_m"),
                                   n_fotos=pr.get("n_fotos"), uebernommen=ok, grund=g))
        if ok: ok_.setdefault(pr["datei"], []).append(pr)
    for datei, L in sorted(ok_.items()):
        p = os.path.join(od, datei); txt = open(p).read(); J = json.loads(txt)
        if not os.path.exists(p + ".vor_foto_suche") or '"quelle": "foto_suche"' not in txt: shutil.copy2(p, p + ".vor_foto_suche")
        eigen = {pr["pfad"] for pr in L}; els = {}
        for pr in L:
            el = BK.pfad_holen(J, pr["element"]); rest = pr["pfad"][len(pr["element"]) + 1:]
            BK.pfad_setzen(J, pr["pfad"], pr["wert"]); B["n_werte"] += 1
            k = dict(id=pr.get("id"), pfad=pr["pfad"], wert_vorher=pr.get("wert_vorher"), wert_nachher=pr["wert"], quelle="foto_suche", se_m=pr.get("se_m"),
                     streuung_m=pr.get("streuung_m"), n_fotos=pr.get("n_fotos"), fotos=list(pr.get("fotos") or [])[:60], bild=pr.get("bild"), zeit=zeit)
            el.setdefault("foto_korrektur", []).append(k); els.setdefault(pr["element"], (el, pr["mass_schluessel"]))
            for (sl, r2), z in BA.MASS_ZIEL.items():                                     # abgeleitete Felder derselben Kante (EIN Mass: Kreis r/d, Fenster z1/bogen/scheitel)
                p2 = pr["element"] + "/" + r2
                if sl != pr["mass_schluessel"] or r2 == rest or p2 in eigen or _gruppe(sl, r2) != _gruppe(sl, rest) or not _hat(el, r2): continue
                f = _faktor(pr["groesse"], z[2])
                w2 = round(pr["wert"] * f, 4); alt = BK.pfad_holen(el, r2); BK.pfad_setzen(el, r2, w2); B["n_werte"] += 1
                el["foto_korrektur"].append(dict(k, pfad=p2, wert_vorher=alt, wert_nachher=w2, abgeleitet_aus=pr["pfad"], se_m=round(float(pr["se_m"]) * f, 4)))
        for ep, (el, sl) in els.items():
            fk = [k for k in el.get("foto_korrektur") or [] if k.get("quelle") == "foto_suche"]
            felder = [r for (s2, r) in BA.MASS_ZIEL if s2 == sl and _hat(el, r)]
            hat_g = {_gruppe(sl, k["pfad"][len(ep) + 1:]) for k in fk}
            fehlt = [r for r in felder if _gruppe(sl, r) not in hat_g]
            if fehlt:
                B["elemente"].append(dict(datei=datei, element=ep, gestalt_quelle=False, grund=f"nicht alle Kantenmasse der Bauart gemessen - fehlt: {', '.join(fehlt)}"))
                continue
            letzte = {}
            for k in fk:
                if not k.get("abgeleitet_aus"): letzte[k["pfad"]] = k
            fotos = sorted(set().union(*[set(k.get("fotos") or []) for k in letzte.values()]))
            gq = GQ.messung("foto_suche", fotos=fotos, n_fotos=min(int(k.get("n_fotos") or 0) for k in letzte.values()), datei=datei, element=ep,
                            parameter=sorted(letzte), se_m=max(float(k.get("se_m") or 0) for k in letzte.values()), zeit=zeit)
            if el.get("gestalt_quelle") and (el["gestalt_quelle"] or {}).get("werkzeug") != "foto_suche": el["gestalt_quelle_vor_foto_suche"] = el["gestalt_quelle"]
            el["gestalt_quelle"] = gq; B["n_elemente"] += 1
            B["elemente"].append(dict(datei=datei, element=ep, gestalt_quelle=True, grund=GQ.gueltig(gq)[1], parameter=sorted(letzte)))
        json.dump(J, open(p, "w"), indent=1, ensure_ascii=False)
    return B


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
        try: pr = parameter_messen(p, J, kams, bl, ml if a.stoermaske == "an" else None, a.fotos, a.aus, a.bilder, audit_dir=os.path.join(od, "audit"),
                                   je_kante=(a.fotowahl == "je_kante"))
        except Exception as ex:
            import traceback; traceback.print_exc(); pr = dict(datei=p["datei"], pfad=p["pfad"], urteil="Absturz", grund=str(ex)[:300])
        erg.append(pr)
        print(f"  {p['datei']}:{p['pfad']} = {p['wert']} -> {pr.get('urteil')} {pr.get('wert')} (SE {pr.get('se_m')}, Streuung {pr.get('streuung_m')}, "
              f"{pr.get('n_fotos')} Fotos) {pr.get('grund', '')} [{pr.get('sekunden')} s]", flush=True)
        json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stufe="foto_suche", messungen=erg), open(os.path.join(a.aus, "foto_suche.json"), "w"), indent=1, ensure_ascii=False)
    n = sum(1 for e in erg if e.get("urteil") == "gemessen")
    UB = None
    if getattr(a, "uebernehmen", False):
        UB = uebernehmen(od, erg)
        for q in UB["parameter"]: print(f"  UEBERNAHME {q['datei']}:{q['pfad']}: {'JA ' + str(q['wert_vorher']) + ' -> ' + str(q['wert']) if q['uebernommen'] else 'nein'} ({q['grund']})", flush=True)
        for q in UB["elemente"]: print(f"  GESTALT_QUELLE {q['datei']}:{q['element']}: {'gesetzt' if q['gestalt_quelle'] else 'NICHT gesetzt'} ({q['grund']})", flush=True)
        print(f"UEBERNOMMEN: {UB['n_werte']} Werte, gestalt_quelle an {UB['n_elemente']} Elementen (Sicherung *.vor_foto_suche)", flush=True)
    import rueckrechnung as RR
    R = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stufe="foto_suche", sekunden=round(time.time() - t0), messungen=erg, gemessen=n,
             konstanten=dict(PX_M=PX_M, DW_M=DW_M, K_SIGMA=K_SIGMA, TOL_M=TOL_M, LAENGE_MIN=LAENGE_MIN, FUGE_MAX_M=FUGE_MAX_M, VERSCHIEBUNG_GEWICHT=VERSCHIEBUNG_GEWICHT,
                             RAND_M=RAND_M, MIN_FOTOS=MIN_FOTOS, SE_MAX_M=RR.SE_MAX_M),
             regel=("messen + uebernehmen (--uebernehmen): " + UB["regel"]) if UB else "nur messen: Massliste unveraendert (Uebernahme mit --uebernehmen bzw. MIT_FOTO_SUCHE_UEBERNAHME=1)",
             uebernahme=UB, uebernommen=(UB or {}).get("n_werte", 0),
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
    k.add_argument("--fotowahl", choices=["je_kante", "zone"], default="je_kante", help="Fotowahl je Zielkante (04.12.2026, Standard) oder alt eine je Zone")
    k.add_argument("--uebernehmen", action="store_true", help="gepruefte Masse in die Massliste (Sicherung *.vor_foto_suche, foto_korrektur, gestalt_quelle) - Standard AUS")
    a = ap.parse_args(argv)
    return kette(a)


if __name__ == "__main__":
    sys.exit(main())
