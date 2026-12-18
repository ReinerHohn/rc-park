#!/usr/bin/env python3
"""gelaende_fuss.py <objekt.json> [--koerper audit/koerper_auto.json] [--wolke sfm/punkte_modell_*.npy] [--stl ...] [--aus audit/gelaende_fuss.json] [--uebernehmen] [--bild x.jpg]
KLASSE "MODELLBODEN = EINE EBENE" (P-W, 17.12.2026; Befund Zweig p-w-fuss-profil-1217: Treppenturm-Fuss 0,25-0,3 m ueber dem Boden, Turm im Foto unter z 0 sichtbar).
Synonyme: Fusshoehe, Gelaendehoehe am Fuss, Modellboden, Standflaeche, Sockel unter z 0, Hang, Gefaelle, schwebender Fuss.

URSACHE: die Kette setzt z 0 = rahmen.gelaende (EINE absolute Hoehe fuer das ganze Objekt, aus dem Feinfit LoD2 + DGM1). Jeder Grundkoerper (dach_bauen M.extrude ab 0,
turm_vektor), jeder Drehkoerper (bauteile.schaft_aus_profil z_unten=0.0) beginnt bei z 0. Das Gelaende faellt aber ueber das Objekt (Schwabentor: DGM1 Sued +0,9, Nord -0,25 m
gegen z 0) und der Rahmen liegt 0,14 m tiefer als DGM1 (boden_dgm1 versatz) -> am tiefen Rand endet der Koerper UEBER dem Boden; der Fuss fehlt im Modell.

VERFAHREN (generisch je Bauteil mit Grundriss, hier: Drehkoerper aus koerper_auto.json):
 1 LAGE (Hoehe, erlaubte Rolle): Gelaende im Modellrahmen = DGM1(E, N) - rahmen.gelaende + Rahmenversatz (Strassenboden Wolke - DGM1, boden_dgm1.zellen, Median) je Sektor
   im Band RING_LAGE ausserhalb des Grundrisses; Fuss-Lage = tiefster Sektor (der Koerper muss ueberall den Boden erreichen).
 2 GEGENPROBE Wolke: Bodenspitze der dichten Wolke je Sektor (boden_dgm1.boden_modus) - nur gemeldet (uneinige Sektoren), nie Quelle.
 3 FOTOBELEG der Standflaeche (Fotokante): die Kontaktlinie Koerper/Boden ist eine waagrechte Fotokante. Je Foto die sichtbaren Grundrisspunkte (zur Kamera gewandt,
   nicht verdeckt) auf jeder Hoehe z projizieren, Helligkeitssprung ueber/unter der Linie (+-KANTE_PX quer) normiert je Punkt -> Kurve E(z); Fuss im Foto = argmax.
   Konsens >= 3 Fotos aus >= 3 Sektoren (Median). GEPAART alt/neu auf denselben Fotos: E(z 0) gegen E(z_fuss).
 4 BAU-TOR (wie fuss_aus_silhouette): gepaart Gewinn >= GEPAART_GEWINN_MIN und Anteil besser > schlechter + GEPAART_VORSPRUNG; Fuss >= FUSS_MIN (Druckmass) unter z 0;
   Guard: nicht tiefer als TIEF_MAX (sonst z-Null verdaechtig -> rot, nicht gebaut); Foto-Konsens nicht hoeher als z_fuss + TOL_FOTO. Fallback wie bisher: z 0.
 --uebernehmen: H['gelaende_fuss'] (Messung) und, nur bei Bau-Tor ja und RCPARK_GELAENDE_FUSS != 0, H['z_fuss'] -> bauteile.drehkoerper_aus_wolkenrest baut den Schaft
   bis z_fuss (schaft_aus_profil z_unten). Gestalt bleibt das Drehprofil aus den Fotokanten (unterster Radius nach unten verlaengert).
Test tools/test_gelaende_fuss.py. Doku Doku/projekt/kanten-messen/gelaende_fuss_1217.md.
"""
import os, sys, json, math, argparse
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)

RING_LAGE = (0.3, 1.5)     # B: Gelaende 0,3-1,5 m vor dem Grundriss (DGM1 1-m-Raster: naechste Zelle neben der Wand; weiter weg misst schon das Gefaelle daneben)
SEKTOREN = 8               # B: 45-Grad-Sektoren (wie fuss_aus_silhouette / Wolke-Gegenprobe des Befunds)
Z_SUCHE = (-1.0, 0.4)      # B: Fotokante gesucht 1 m unter bis 0,4 m ueber z 0 (Befund: Wolke bis -1,1, Fuss im Foto ~-0,3)
DZ = 0.025                 # B: Hoehenschritt der Fotokante (2,5 cm << Druckmass 7 cm)
KANTE_PX = 3.0             # B: Abtastung +-3 px quer zur Kontaktlinie (Blur 1 px wie fuss_aus_silhouette.bild_vorbereiten)
KONTRAST_MIN = 8.0         # B: Punkt zaehlt nur mit Helligkeitssprung >= 8 Grauwerte irgendwo im Fenster (Rauschen synthetisch 2-3, Foto ~3-5)
PUNKTE_MIN = 6             # B: Foto zaehlt mit >= 6 sichtbaren Grundrisspunkten (5-Grad-Raster: >= 30 Grad Bogen)
FOTOS_MIN, SEKTOREN_MIN = 3, 3   # A: Formfamilie/Mass aus >= 3 Fotos (KERNMETHODE), aus >= 3 Blickrichtungen
FUSS_MIN = 0.8 * 87 / 1000.0   # A: Druckmindestmass 0,8 mm x 87 = 7 cm: flacherer Versatz ist im Druck nicht sichtbar
TIEF_MAX = 1.0             # B: Fuss mehr als 1 m unter z 0 = Rahmen/z-Null verdaechtig (boden_dgm1 Toleranz 0,23-0,3 m, Hangfall am Objekt <= 1,2 m) -> nicht bauen
TOL_FOTO = 0.10            # B: Foto-Konsens darf hoechstens 10 cm ueber der Fuss-Lage liegen (DGM1 +-0,15-0,2 absolut faellt im Rahmenversatz heraus; Restfehler ~ 1 Rasterzelle Gefaelle)
TOL_WOLKE = 0.25           # B: Wolken-Gegenprobe je Sektor: |Wolke - Lage| <= 0,25 m (boden_dgm1 tol 0,227) = einig
GEPAART_GEWINN_MIN = 0.05  # A: wie fuss_aus_silhouette (Auftrag 17.12. Bau-Tor)
GEPAART_VORSPRUNG = 0.20   # A: wie fuss_aus_silhouette
SCHALTER = "RCPARK_GELAENDE_FUSS"   # 0 = nur messen/melden, nie bauen


def kreis_punkte(A, r, n=72):
    """Grundriss eines Drehkoerpers: Punkte + Aussennormalen (xy)."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); N = np.c_[np.cos(a), np.sin(a)]
    return np.asarray(A, float)[None, :2] + r * N, N


def sektor(az_grad): return int((az_grad % 360.0) // (360.0 / SEKTOREN))


def lage_sektoren(obj, pts, nrm, versatz=0.0, hoehe=None):
    """Gelaende im Modellrahmen je Sektor (Azimut der Aussennormale) im Band RING_LAGE vor dem Grundriss: DGM1 - rahmen.gelaende + versatz.
    hoehe(E, N, art) -> absolute Hoehe (Standard dom1_kachel.dom1_bilinear; im Test ersetzbar). -> {sektor: z} (nan = keine Kachel)."""
    if hoehe is None:
        import dom1_kachel as DK; hoehe = DK.dom1_bilinear
    R = obj["rahmen"]; c0 = np.array(R["mitte_utm"], float); xh, yh = np.array(R["xhat_utm"], float), np.array(R["yhat_utm"], float); g0 = float(R["gelaende"])
    out = {}
    for d in np.linspace(RING_LAGE[0], RING_LAGE[1], 4):
        Q = pts + d * nrm; E = c0[0] + Q[:, 0] * xh[0] + Q[:, 1] * yh[0]; N_ = c0[1] + Q[:, 0] * xh[1] + Q[:, 1] * yh[1]
        g = np.asarray(hoehe(E, N_, "dgm1"), float) - g0 + versatz
        for k, (n_, z) in enumerate(zip(nrm, g)):
            if np.isfinite(z): out.setdefault(sektor(math.degrees(math.atan2(n_[1], n_[0]))), []).append(float(z))
    return {s: round(float(np.min(v)), 3) for s, v in sorted(out.items())}


def wolke_sektoren(P, pts, nrm, band=(0.1, 1.5)):
    """Gegenprobe: Bodenspitze der dichten Wolke je Sektor im Band vor dem Grundriss (boden_dgm1.boden_modus = unterste kraeftige Spitze). -> {sektor: (z, n)}."""
    import boden_dgm1 as BD
    if P is None or not len(P): return {}
    A = pts.mean(0); r = float(np.median(np.hypot(*(pts - A).T)))
    m = (np.abs(P[:, 0] - A[0]) < r + band[1] + 0.5) & (np.abs(P[:, 1] - A[1]) < r + band[1] + 0.5) & (np.abs(P[:, 2]) < 3.0); Q = np.asarray(P[m], float)
    d = np.hypot(Q[:, 0] - A[0], Q[:, 1] - A[1]) - r; az = np.degrees(np.arctan2(Q[:, 1] - A[1], Q[:, 0] - A[0])) % 360
    out = {}
    for s in range(SEKTOREN):
        mm = (d >= band[0]) & (d < band[1]) & ((az // (360.0 / SEKTOREN)).astype(int) == s) & (Q[:, 2] < 1.0)
        if mm.sum() >= 20: out[s] = (round(float(BD.boden_modus(Q[mm, 2])), 3), int(mm.sum()))
    return out


def rahmenversatz(P, obj, hoehe=None):
    """Strassenboden der Wolke minus DGM1 (boden_dgm1.zellen + kennzahl, Ring 6-30 m) - der Modellrahmen IST der Wolkenrahmen. -> (versatz, quelle)."""
    import boden_dgm1 as BD
    if P is None: return 0.0, "ANNAHME: Rahmenversatz 0 (keine Wolke)"
    k = BD.kennzahl([z for _, _, z in BD.zellen(P, obj, hoehe=hoehe)])
    if not k: return 0.0, "ANNAHME: Rahmenversatz 0 (zu wenig offene Bodenzellen)"
    return float(k["versatz_m"]), f"boden_dgm1: Wolke - DGM1 {k['versatz_m']:+.3f} +- {k['unsicherheit_m']} m ({k['n']} Zellen)"


def _bilinear(I, p):
    H, W = I.shape; x = np.clip(p[:, 0], 0, W - 1.001); y = np.clip(p[:, 1], 0, H - 1.001); x0 = x.astype(int); y0 = y.astype(int); fx = x - x0; fy = y - y0
    return (I[y0, x0] * (1 - fx) * (1 - fy) + I[y0, x0 + 1] * fx * (1 - fy) + I[y0 + 1, x0] * (1 - fx) * fy + I[y0 + 1, x0 + 1] * fx * fy)


def kontakt_kurve(I, c, sk, pts, nrm, zs, proj, verdeckt=None, maske=None):
    """Fotokante der Kontaktlinie: je sichtbarem Grundrisspunkt und Hoehe z |I(ueber) - I(unter)| quer zur projizierten Linie, normiert je Punkt (max = 1).
    -> dict(E (len zs, Mittel ueber Punkte), n Punkte, az Blickrichtung) oder None."""
    C = proj(np.array([[pts[0, 0], pts[0, 1], 0.0]]), c)[2]; H, W = I.shape
    v = C[None, :2] - pts; L = np.linalg.norm(v, axis=1); vis = (v * nrm).sum(1) > 0.35 * L         # zur Kamera gewandt (Blickwinkel < ~70 Grad zur Normalen)
    if verdeckt is not None and vis.any():
        idx = np.where(vis)[0]; X0 = np.c_[pts[idx], np.full(len(idx), float(np.median(zs)))]; vis[idx[verdeckt(C, X0)]] = False
    idx = np.where(vis)[0]
    if len(idx) < PUNKTE_MIN: return None
    G = np.full((len(idx), len(zs)), np.nan)
    for j, z in enumerate(zs):
        X = np.c_[pts[idx], np.full(len(idx), z)]; X2 = X.copy(); X2[:, 2] += 0.1
        p, zc, _ = proj(X, c); p2, _, _ = proj(X2, c); p = p * sk; p2 = p2 * sk
        u = p2 - p; nu = np.linalg.norm(u, axis=1); ok = (zc > 1) & (nu > 1e-6); u = u / np.maximum(nu, 1e-9)[:, None]
        a, b = p + KANTE_PX * u, p - KANTE_PX * u
        ok &= (a[:, 0] >= 1) & (a[:, 0] < W - 2) & (a[:, 1] >= 1) & (a[:, 1] < H - 2) & (b[:, 0] >= 1) & (b[:, 0] < W - 2) & (b[:, 1] >= 1) & (b[:, 1] < H - 2)
        if maske is not None and ok.any():
            q = np.clip(np.round(p).astype(int), 0, [W - 1, H - 1]); ok &= ~maske[q[:, 1], q[:, 0]]
        G[ok, j] = np.abs(_bilinear(I, a[ok]) - _bilinear(I, b[ok]))
    mx = np.nanmax(np.where(np.isfinite(G), G, -1), axis=1); gut = mx >= KONTRAST_MIN
    if gut.sum() < PUNKTE_MIN: return None
    Gn = G[gut] / mx[gut, None]
    E = np.nanmean(Gn, axis=0)
    return dict(E=np.where(np.isfinite(E), E, 0.0), n=int(gut.sum()), az=float(math.degrees(math.atan2(C[1] - pts[:, 1].mean(), C[0] - pts[:, 0].mean())) % 360))


def _E_bei(k, zs, z): return float(np.interp(z, zs, k["E"]))


def foto_konsens(kurven, zs):
    """Fuss im Foto je Foto = argmax E(z); Konsens = Median, gilt nur mit >= FOTOS_MIN Fotos aus >= SEKTOREN_MIN Sektoren. -> dict."""
    z_ = [(nr, float(zs[int(np.argmax(k["E"]))]), sektor(k["az"])) for nr, k in kurven.items()]
    sek = {s for _, _, s in z_}
    if len(z_) < FOTOS_MIN or len(sek) < SEKTOREN_MIN:
        return dict(gilt=False, grund=f"{len(z_)} Fotos aus {len(sek)} Sektoren (< {FOTOS_MIN}/{SEKTOREN_MIN})", je_foto=z_)
    zz = np.array([z for _, z, _ in z_]); med = float(np.median(zz))
    return dict(gilt=True, z=round(med, 3), mad=round(float(np.median(np.abs(zz - med))), 3), fotos=len(z_), sektoren=sorted(sek), je_foto=[[n, round(z, 3), s] for n, z, s in z_])


def gepaart(kurven, zs, z_alt, z_neu):
    """GEPAART alt/neu auf denselben Fotos: normierte Kontaktkante bei z_alt (bisheriger Modellboden) gegen z_neu."""
    a = np.array([_E_bei(k, zs, z_alt) for k in kurven.values()]); n = np.array([_E_bei(k, zs, z_neu) for k in kurven.values()])
    if not len(a): return dict(n=0)
    return dict(n=int(len(a)), kante_alt=round(float(a.mean()), 3), kante_neu=round(float(n.mean()), 3),
                anteil_neu_besser=round(float((n > a + 0.05).mean()), 3), anteil_neu_schlechter=round(float((n < a - 0.05).mean()), 3))


def entscheiden(lage, wolke, konsens, gp, z_alt=0.0):
    """-> dict(urteil, z_fuss, bauen, grund, ...). urteil: eben | fuss | nicht_gebaut | keine_lage | zu_tief."""
    if not lage: return dict(urteil="keine_lage", bauen=False, z_fuss=z_alt, grund="keine DGM1-Lage (Kachel fehlt) - Fallback z 0")
    z_l = float(min(lage.values())); s_l = min(lage, key=lage.get)
    uneinig = {s: [w, lage[s]] for s, (w, _) in wolke.items() if s in lage and abs(w - lage[s]) > TOL_WOLKE}
    D = dict(z_lage=round(z_l, 3), sektor_tiefst=s_l, wolke_uneinig=uneinig)
    if z_l > z_alt - FUSS_MIN: return dict(D, urteil="eben", bauen=False, z_fuss=z_alt, grund=f"Gelaende am Fuss {z_l:+.2f} >= z {z_alt:.2f} - {FUSS_MIN} (Druckmass): nichts zu tun")
    if z_l < z_alt - TIEF_MAX: return dict(D, urteil="zu_tief", bauen=False, z_fuss=z_alt, grund=f"ROT Gelaende {z_l:+.2f} mehr als {TIEF_MAX} m unter z 0 - z-Null/Rahmen pruefen, nicht gebaut")
    if not konsens.get("gilt"): return dict(D, urteil="nicht_gebaut", bauen=False, z_fuss=z_alt, grund="kein Fotobeleg der Standflaeche: " + str(konsens.get("grund")))
    if konsens["z"] > z_l + TOL_FOTO and konsens["z"] > z_alt - FUSS_MIN:
        return dict(D, urteil="nicht_gebaut", bauen=False, z_fuss=z_alt, grund=f"Fotos sehen den Fuss bei z {konsens['z']:+.2f}, nicht unter dem Modellboden (Lage {z_l:+.2f})")
    if not gp.get("n") or gp["kante_neu"] - gp["kante_alt"] < GEPAART_GEWINN_MIN or gp["anteil_neu_besser"] <= gp["anteil_neu_schlechter"] + GEPAART_VORSPRUNG:
        return dict(D, urteil="nicht_gebaut", bauen=False, z_fuss=z_alt, grund=f"gepaart nicht klar besser: {gp}")
    return dict(D, urteil="fuss", bauen=True, z_fuss=round(z_l, 3), grund=f"Fuss bis Gelaende {z_l:+.2f} (Sektor {s_l}); Fotos {konsens['z']:+.2f} ({konsens['fotos']} Fotos, Sektoren {konsens['sektoren']}); gepaart {gp}")


def messen(bilder, pts, nrm, proj, verdeckt=None, z_alt=0.0):
    """bilder = [(I, c, sk, nr[, maske])] -> (kurven {nr: kurve}, zs)."""
    zs = np.round(np.arange(z_alt + Z_SUCHE[0], z_alt + Z_SUCHE[1] + 1e-9, DZ), 3); kurven = {}
    for b in bilder:
        I, c, sk, nr = b[:4]; mk = b[4] if len(b) > 4 else None
        k = kontakt_kurve(I, c, sk, pts, nrm, zs, proj, verdeckt, mk)
        if k is not None: kurven[nr] = k
    return kurven, zs


def bild(bilder, kurven, zs, pts, nrm, proj, z_alt, z_neu, aus, n=4):
    """Foto | alt (rot, Boden z_alt) | neu (gruen, z_neu), Kontaktlinie auf dem sichtbaren Bogen; gelb = Fotokante je Foto (argmax)."""
    import cv2
    wahl = sorted([b for b in bilder if b[3] in kurven], key=lambda b: -kurven[b[3]]["n"])
    wahl = sorted({sektor(kurven[b[3]]["az"]): b for b in wahl}.values(), key=lambda b: kurven[b[3]]["az"])[:n]
    zeilen = []
    for I, c, sk, nr, *_ in wahl:
        C = proj(np.array([[pts[0, 0], pts[0, 1], 0.0]]), c)[2]; v = C[None, :2] - pts; vis = (v * nrm).sum(1) > 0.35 * np.linalg.norm(v, axis=1)
        def linie(im, z, farbe):
            p = proj(np.c_[pts[vis], np.full(vis.sum(), z)], c)[0] * sk
            for a_, b_ in zip(p[:-1], p[1:]):
                if np.linalg.norm(a_ - b_) < 40: cv2.line(im, tuple(int(x) for x in a_), tuple(int(x) for x in b_), farbe, 2)
        g = cv2.cvtColor(np.clip(I, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR); p0 = proj(np.c_[pts[vis], np.zeros(vis.sum())], c)[0] * sk
        x0, y0 = np.maximum(p0.min(0) - 60, 0).astype(int); x1, y1 = (p0.max(0) + 60).astype(int); y0 = max(int(y0 - 180), 0)
        fa, fb, fc = g.copy(), g.copy(), g.copy(); linie(fb, z_alt, (0, 0, 255)); linie(fc, z_neu, (0, 200, 0))
        zf = float(zs[int(np.argmax(kurven[nr]["E"]))]); linie(fc, zf, (0, 255, 255))
        t = [f"Foto {nr}", f"alt z {z_alt:+.2f}", f"neu z {z_neu:+.2f} (gelb Foto {zf:+.2f})"]
        k = [im[y0:y1, x0:x1].copy() for im in (fa, fb, fc)]
        for im, tx in zip(k, t): cv2.putText(im, tx, (5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        hz = max(im.shape[0] for im in k); zeilen.append(np.hstack([cv2.copyMakeBorder(im, 0, hz - im.shape[0], 0, 4, cv2.BORDER_CONSTANT) for im in k]))
    if zeilen:
        w = max(z.shape[1] for z in zeilen); cv2.imwrite(aus, np.vstack([cv2.copyMakeBorder(z, 0, 4, 0, w - z.shape[1], cv2.BORDER_CONSTANT) for z in zeilen]))


def main(argv=None):
    import cv2, flaeche_ortho as FO, fuss_aus_silhouette as FS
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--koerper"); ap.add_argument("--wolke"); ap.add_argument("--stl"); ap.add_argument("--aus")
    ap.add_argument("--uebernehmen", action="store_true"); ap.add_argument("--bild"); ap.add_argument("--max-fotos", type=int, default=80); ap.add_argument("--root")
    a = ap.parse_args(argv)
    if a.root: FO.ROOT = a.root
    od = os.path.dirname(os.path.abspath(a.objekt)); kp = a.koerper or os.path.join(od, "audit", "koerper_auto.json"); obj = json.load(open(a.objekt))
    if not os.path.exists(kp) or not obj.get("rahmen"): print("GELAENDE-FUSS: nicht pruefbar (koerper_auto/rahmen fehlt)"); return 2
    KA = json.load(open(kp)); rund = [h for h in KA.get("haufen", []) if h.get("form") == "rund" and h.get("kreis") and h.get("angenommen") is not False and h.get("profil")]
    if not rund: print("GELAENDE-FUSS: kein Rundkoerper in", kp); return 3
    w = a.wolke
    if not w:
        import glob; L = sorted(glob.glob(os.path.join(od, "sfm", "punkte_modell_*.npy")), key=lambda p: (os.path.basename(p) != f"punkte_modell_{os.path.basename(od)}.npy", p)); w = L[0] if L else None
    P = np.load(w, mmap_mode="r") if w and os.path.exists(w) else None
    versatz, vq = rahmenversatz(P, obj); print(f"GELAENDE-FUSS: Rahmenversatz {versatz:+.3f} ({vq})", flush=True)
    _, cams = FO.kameras_laden(a.objekt)
    stlp = a.stl or (os.path.join(FO.ROOT, obj["stl"]) if obj.get("stl") else None); m = None
    if stlp and os.path.exists(stlp):
        import trimesh; m = trimesh.load(stlp); m.apply_scale(obj.get("stl_massstab", 87) / 1000.0)
    bauen_erlaubt = os.environ.get(SCHALTER, "1") != "0"; alle, zeilen, rc, geaendert = {}, [], 3, False
    for H in rund:
        A = np.array([H["kreis"]["x"], H["kreis"]["y"]], float); r_f = float(H["profil"][0][1]); pts, nrm = kreis_punkte(A, r_f)
        lage = lage_sektoren(obj, pts, nrm, versatz); wolke = wolke_sektoren(P, pts, nrm) if P is not None else {}
        verdeckt = None
        if m is not None:
            fz = m.triangles_center; weg = np.hypot(fz[:, 0] - A[0], fz[:, 1] - A[1]) < r_f * 1.6 + 0.05
            sub = m.submesh([np.where(~weg)[0]], append=True)
            def verdeckt(C, X, sub=sub):
                d = np.asarray(C, float)[None, :] - X; L = np.linalg.norm(d, axis=1); d = d / L[:, None]
                loc, ir, _ = sub.ray.intersects_location(X + 0.02 * d, d, multiple_hits=False); hit = np.zeros(len(X), bool)
                for p_, i_ in zip(loc, ir): hit[i_] |= np.linalg.norm(p_ - X[i_]) < L[i_] - 0.1
                return hit
        Xa = np.array([[A[0], A[1], -0.3], [A[0], A[1], 0.5]]); kand = []
        for nr, (c, pf) in cams.items():
            px, zc, C = FO.projektion(Xa, c); W_, H_ = c["cx"] * 2, c["cy"] * 2; D = float(np.hypot(C[0] - A[0], C[1] - A[1]))
            if D < 1.5 * r_f or (zc <= 1).any() or (px[:, 0] < 0).any() or (px[:, 0] > W_).any() or (px[:, 1] < 0).any() or (px[:, 1] > H_).any(): continue
            rpx = r_f * c["f_px"] / D
            if rpx >= FS.MIN_R_PX: kand.append((rpx, math.degrees(math.atan2(C[1] - A[1], C[0] - A[0])), nr, c, pf))
        import drehkoerper_aus_fotos as DK
        wahl = DK.fotos_streuen(kand, je=max(4, a.max_fotos // 8), gesamt=a.max_fotos); md = FS.stoermasken_ordner(od); bilder = []
        for rpx, az, nr, c, pf in wahl:
            im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
            if im is None: continue
            I, sk = FS.bild_vorbereiten(im, c, rpx); bilder.append((I, c, sk, nr, FS.stoermaske(md, nr, I.shape)))
        kurven, zs = messen(bilder, pts, nrm, FO.projektion, verdeckt)
        print(f"  Trichter {H.get('id', '')}: Kameras {len(cams)} -> im Bild/nah genug {len(kand)} -> gewaehlt {len(wahl)} -> Bild gelesen {len(bilder)} "
              f"-> Kontaktlinie sichtbar (>= {PUNKTE_MIN} freie Punkte, Kontrast) {len(kurven)}", flush=True)
        ko = foto_konsens(kurven, zs); z_l = min(lage.values()) if lage else 0.0; gp = gepaart(kurven, zs, 0.0, z_l)
        E = entscheiden(lage, wolke, ko, gp); E.update(lage=lage, wolke={s: list(v) for s, v in wolke.items()}, foto=ko, gepaart=gp, rahmenversatz=versatz, rahmenversatz_quelle=vq,
                                                      fotos=len(bilder), fotos_kurve=len(kurven), r_fuss=round(r_f, 3), schalter=bauen_erlaubt)
        z = (f"GELAENDE_FUSS {H.get('id', '')} {E['urteil']}: Lage {E.get('z_lage')} je Sektor {lage}; Wolke {E['wolke']}; Fotos {ko.get('z')} "
             f"({ko.get('fotos', len(kurven))} Fotos); gepaart {gp}; {E['grund']}")
        print(z, flush=True); zeilen.append(z); alle[H.get("id")] = E
        if E["urteil"] == "zu_tief": rc = 4
        H["gelaende_fuss"] = {k: v for k, v in E.items() if k != "foto"} | dict(foto={k: v for k, v in ko.items() if k != "je_foto"})
        if a.uebernehmen:
            vorher = H.get("z_fuss")
            if E["bauen"] and bauen_erlaubt: H["z_fuss"] = E["z_fuss"]; print(f"  -> Schaft bis z {E['z_fuss']:+.2f} (Gelaende)")
            else: H.pop("z_fuss", None)
            geaendert |= H.get("z_fuss") != vorher
        if a.bild and kurven:
            try: bild(bilder, kurven, zs, pts, nrm, FO.projektion, 0.0, E.get("z_lage", 0.0), a.bild)
            except Exception as e_: print("  Bild fehlgeschlagen:", e_)
        if a.aus:
            E["je_foto"] = ko.get("je_foto"); E["kurven"] = {nr: [round(float(x), 3) for x in k["E"]] for nr, k in kurven.items()}; E["zs"] = zs.tolist()
    if a.aus: os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(dict(fuss=alle, meldungen=zeilen), open(a.aus, "w"), indent=1, ensure_ascii=False)
    if a.uebernehmen: json.dump(KA, open(kp, "w"), indent=1, ensure_ascii=False)
    return 0 if geaendert and rc != 4 else rc          # 0 = Fusshoehe geaendert (neu bauen), 3 = nur gemessen/unveraendert, 4 = ROT zu tief, 2 = nicht pruefbar


if __name__ == "__main__": sys.exit(main())
