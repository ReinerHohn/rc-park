#!/usr/bin/env python3
"""oeffnungen_wandbild.py - OEFFNUNGEN einer Wand aus ihrem Wandbild: Zone (Erkenner), TIEFE (Parallaxe der Einzelfoto-Orthos), UMRISS (Bildsegmentierung).
18.11.2026 (Agent Rueckwand/Laube, Kaufhaus-Laubenrueckwand). Grundsatz "Wandbild = Bauplan": Erkennen bestimmt nur die Zone; ob dort ein Loch ist, wie tief
es ist und welche Gestalt es hat, kommt aus den Bildern. Gedacht fuer jede Wand mit Fassadenbild (Aussenwand oder Innenwand aus fassade_ortho innenwaende).

  1. ZONEN aus fassade_parsing.py (elemente.json): 'fenster'-Kaesten nebeneinander (Luecke < --luecke) = ein Fenster (Lichter), 'tuer'-Kaesten ebenso;
     ein 'bogen'-Kasten, der eine Tuer enthaelt, erweitert deren Zone (Spitz-/Rundbogen-Tor). Andere Klassen (gaube, figur ...) werden nicht benutzt.
  2. TIEFE je Zone (Ebenen-Sweep ohne Wolke): ein Punkt L hinter der Wandebene erscheint im Ortho von Foto i um L * (C_i - P).d / (C_i - P).n (waagerecht) und
     L * (C_i - P).z / (C_i - P).n (senkrecht) verschoben. Fuer L = -0,2 .. 1,2 m werden die Einzelorthos (fassade_ortho --einzeln, 1 cm) zurueckgeschoben und die
     paarweise NCC im Zoneninneren gemittelt; Tiefe = bestes L innen MINUS bestes L im Wandring um die Zone (Kamerarest, gleiche Rechnung). Unter --loch_stufe = flaches
     Feld (Tafel, Bild, Schild), KEINE Oeffnung (Kaufhaus: OWLv2 hielt die Bronzetafel fuer ein Fenster).
  3. UMRISS aus dem feinen Wandbild (fassade_fein.py; wo es leer ist, aus dem groben Ortho): Wandfarbe = Median des Rings um die Zone, Lab-Abstand je Zelle, Schwelle Otsu,
     Schliessen/Oeffnen 3 cm, groesste Region(en) im Zoneninneren -> Aussenumriss (Polygon, 1 cm). Innerhalb des Umrisses: Zellen in Wandfarbe (Pfosten, Kaempfer, Rahmen)
     als 'stege' (Polygone) - der Generator setzt sie als Stege vor die Rueckwand.
Ausgabe JSON {fid: {o, d, n, oeffnungen: [{klasse, zone, tiefe, tiefe_innen, tiefe_ring, ncc, umriss [[u, z]..], stege [[[u, z]..]..], flach, quelle}]}} + Kontrollbild <aus>.jpg
(Wandbild | Segmentierung mit Umriss | Tiefenkurven). u entlang d der Fassade (fassaden.json), z absolut.
Generator: bauteile.oeffnungen_aus_wandbild(koerper, json, ...) (Niche bis zur gemessenen Tiefe, Stege, Eintrag in DURCH fuer aushoehlen + rueckwaende).
  /media/oem/scan/venv-seg/bin/python -I tools/oeffnungen_wandbild.py <objekt.json> <ortho_fein_ordner> --grob <ortho_ordner> --nur i00 --aus <x.json>
Grenzen: Tiefe braucht >= 2 Fotos mit verschiedenen Blickwinkeln auf die Zone (sonst 'tiefe': null -> Zone wird nicht gebaut); Umriss nur, wo sich die Oeffnung farblich
von der Wand abhebt (Glas, Torblatt); Profile der Gewaende (Stufen, Kehlen) macht dieses Werkzeug nicht (tools/form_aus_wandbild.py).
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 03.12.2026 (Befund LZ1/KET37/KET38): OpenBLAS startet sonst 28 Faeden, die nach jedem
#   kleinen BLAS-Aufruf spinnen (freiraum_tor: CPU 731 -> 57 s, Wand 82 -> 72 s, JSON bitgleich) - die GPU-Wache sah "viele Kerne ohne GPU". Vor numpy setzen.
import os, sys, json, glob, argparse, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oeffnungen_bogen import wand_anteil, WAND_ANTEIL_MIN


def zone_ganze_wandbreite(F, zone, tol=0.05):
    """18.12.2026 (Kurzkette 171934, f07 'bogen' dauerrot): True = die Zone [u0,u1,z0,z1] fuellt die GANZE Breite des Wandstuecks F['u'] (beide Raender innerhalb tol, Raster 5 cm).
    Eine Oeffnung in dieser Wand braucht Wand links UND rechts (Pfeiler/Laibung); ohne beides ist die Silhouette ein Koerper vor/hinter dem Streifen, kein Loch darin.
    Ohne F['u'] kein Urteil (False)."""
    u = F.get("u")
    if not u or len(u) < 2: return False
    return bool(zone[0] <= float(u[0]) + tol and zone[1] >= float(u[1]) - tol)


def zonen(elemente, luecke=0.35, rand_z=0.3):
    """Erkenner-Kaesten -> Zonen [(klasse, u0, u1, z0, z1)]."""
    def gruppe(kl):
        K = sorted([e for e in elemente if e["klasse"] == kl], key=lambda e: e["u0"]); G = []
        for e in K:
            if G and e["u0"] - G[-1][1] < luecke and min(e["z1"], G[-1][3]) - max(e["z0"], G[-1][2]) > 0.5 * min(e["z1"] - e["z0"], G[-1][3] - G[-1][2]):
                g = G[-1]; G[-1] = [min(g[0], e["u0"]), max(g[1], e["u1"]), min(g[2], e["z0"]), max(g[3], e["z1"])]
            else: G.append([e["u0"], e["u1"], e["z0"], e["z1"]])
        return G
    Z = [("fenster", *g) for g in gruppe("fenster")]
    benutzt = set()
    for g in gruppe("tuer"):
        for k_, b in enumerate([e for e in elemente if e["klasse"] == "bogen"]):
            if b["u0"] - 0.2 <= g[0] and g[1] <= b["u1"] + 0.2 and b["z0"] - rand_z <= g[2]: g = [min(g[0], b["u0"]), max(g[1], b["u1"]), g[2], max(g[3], b["z1"])]; benutzt.add(k_)
        Z.append(("tuer", *g))
    # 18.11.2026 (Kaufhaus gk2 f02: Erkenner fand 4 Laubenboegen, nur der mit erkannter Tuer kam an - die 3 anderen fielen still weg): Bogen ohne Tuer = eigene Zone
    for k_, b in enumerate([e for e in elemente if e["klasse"] == "bogen"]):
        if k_ not in benutzt: Z.append(("bogen", b["u0"], b["u1"], b["z0"], b["z1"]))
    return Z


def kameras(objekt_json):
    od = os.path.dirname(os.path.abspath(objekt_json)); K = {}
    for f in glob.glob(os.path.join(od, "messprotokoll", "K-*.json")):
        c = json.load(open(f)).get("kamera")
        if isinstance(c, dict) and "rvec" in c: R = cv2.Rodrigues(np.array(c["rvec"], float))[0]; K[os.path.basename(f)[2:-5]] = -R.T @ np.array(c["t"], float)
    return K


_BILDER = {}                                                             # Einzelortho-Cache (Pfad -> (grau, maske)) je Ordner: jede Zone las alle Fotos neu (510 imread, 18 s)


def _einzelbild(p):
    """(grau float32, maske float32) eines Einzelorthos; Cache nur fuer den zuletzt benutzten Ordner (eine Fassade, ~40 Bilder)."""
    if p not in _BILDER:
        if _BILDER and os.path.dirname(next(iter(_BILDER))) != os.path.dirname(p): _BILDER.clear()
        im = cv2.imread(p)
        _BILDER[p] = None if im is None else (cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32), (im.sum(2) > 0).astype(np.float32))
    return _BILDER[p]


# 03.12.2026 GPU-PORT (Befund LZ1, Nutzer "alles, was auf die GPU kann"): kurve() = 146 von 187 s der Stufe (Profil, cProfile), CPU-Bool-Indexing je Fotopaar.
# GPU: cv2.remap EXAKT nachgebildet (OpenCV 5: Linear = lerp mit FMA in float32 und Null-Rand, Nearest = Runden half-to-even; bitgleich geprueft in
# tools/test_oeffnungen_gpu.py), NCC je Paar ueber Summen in float64 (Matrixprodukt statt Bool-Index); die CPU rechnet die Summen in float32 -> Kurven
# weichen um ~1e-6 ab (float32-Rundung der CPU), Urteile (bestes L) gleich. Abschalten: RCPARK_OEFFNUNGEN_GPU=0; ohne torch/CUDA -> CPU.
KURVE_GPU_MB = 600       # Arbeitsspeicher der Pixelbloecke (MiB); Gesamtspitze inkl. Fotos + CUDA-Kontext siehe tools/gpu_budget.txt


def _gpu_geraet():
    if os.environ.get("RCPARK_OEFFNUNGEN_GPU", "1") == "0": return None
    try:
        import torch
        return torch.device("cuda") if torch.cuda.is_available() else None
    except Exception:
        return None


def _fma(a, b, c):
    """float32 a*b + c mit EINER Rundung wie FMA (cv2.remap lerp): Produkt zweier float32 ist in float64 exakt. torch.addcmul auf CUDA rundet je nach
    Kernel zweimal (synthetisch 10-14 % der Pixel ungleich)."""
    return (a.double() * b.double() + c.double()).float()


def kurve_gpu(B, U, Z, r, zl, masken, Ls, dev):
    """NCC-Kurven fuer mehrere Masken (wie kurve() in tiefe_sweep) auf der GPU. B = [(nr, grau, maske, ru, rz)]. -> [np.array(len(Ls))] je Maske."""
    import torch
    P = len(B); H0, W0 = B[0][1].shape
    sx = [(((U + L * ru) - r["u0"]) / zl - 0.5) for L in (Ls[0], Ls[-1]) for _, _, _, ru, _ in B]      # Abtastbereich (linear in L -> Enden genuegen)
    sy = [((r["z1"] - (Z + L * rz)) / zl - 0.5) for L in (Ls[0], Ls[-1]) for _, _, _, _, rz in B]
    xlo, xhi = int(np.floor(min(float(np.min(s)) for s in sx))), int(np.floor(max(float(np.max(s)) for s in sx)))
    ylo, yhi = int(np.floor(min(float(np.min(s)) for s in sy))), int(np.floor(max(float(np.max(s)) for s in sy)))
    xlo, ylo = xlo - 1, ylo - 1; hc, wc = yhi - ylo + 3, xhi - xlo + 3                # Leinwand deckt [lo-1, hi+1] je Achse, ausserhalb des Bilds Null (= BORDER_CONSTANT 0)
    G = np.zeros((P, hc, wc), np.float32); M = np.zeros((P, hc, wc), np.float32)
    ya, yb, xa, xb = max(ylo, 0), min(ylo + hc, H0), max(xlo, 0), min(xlo + wc, W0)
    if ya < yb and xa < xb:
        for p, (_, g, m, _, _) in enumerate(B): G[p, ya - ylo:yb - ylo, xa - xlo:xb - xlo] = g[ya:yb, xa:xb]; M[p, ya - ylo:yb - ylo, xa - xlo:xb - xlo] = m[ya:yb, xa:xb]
    G = torch.from_numpy(G).to(dev).reshape(P, -1); M = torch.from_numpy(M).to(dev).reshape(P, -1)
    ru_ = [b[3] for b in B]; rz_ = [b[4] for b in B]; aus = [[] for _ in masken]; ar = torch.arange(P, device=dev)[:, None]
    # 04.12.2026 float32-Summen (RCPARK_GPU_F32_OEFFNUNGEN_WANDBILD=0 = alter Weg): Grauwerte um 128 verschoben (NCC ist verschiebungsfrei; weniger
    # Ausloeschung in Saa - Sa^2/N), Matrixprodukte je Block in float32 (ohne TF32), Summe ueber die Bloecke in float64. Abtastung (cv2-remap-Nachbau) unveraendert.
    import gpu_f32 as G32
    f32 = G32.an("oeffnungen_wandbild"); tf32_vorher = torch.backends.cuda.matmul.allow_tf32
    if f32: torch.backends.cuda.matmul.allow_tf32 = False
    oben = torch.triu(torch.ones(P, P, dtype=torch.bool, device=dev), 1)
    ch = max(4096, int(KURVE_GPU_MB * 2 ** 20 / (P * 8 * 14)))                 # Pixel je Block: ~14 Felder (P x Block) a 8 B im Speicher
    teile = []                                                                   # je Maske nur ihre Pixel (innen/Ring ueberlappen nicht) -> Bloecke (U, Z) auf der GPU
    for mk in masken:
        ix = np.flatnonzero(np.asarray(mk).ravel())
        teile.append([(torch.from_numpy(np.ascontiguousarray(U.ravel()[ix[s:s + ch]], np.float64)).to(dev), torch.from_numpy(np.ascontiguousarray(Z.ravel()[ix[s:s + ch]], np.float64)).to(dev))
                      for s in range(0, len(ix), ch)])
    for L in Ls:
        for k_, bl in enumerate(teile):
            N = Sa = Sab = Saa = 0
            for Ut, Zt in bl:
                X = torch.stack([(((Ut + float(L * ru_[p])) - r["u0"]) / zl - 0.5).float() for p in range(P)])     # Karte wie numpy (float64) -> float32 wie .astype
                Y = torch.stack([((r["z1"] - (Zt + float(L * rz_[p]))) / zl - 0.5).float() for p in range(P)])
                x0 = torch.floor(X); y0 = torch.floor(Y); ax = X - x0; ay = Y - y0; xl, yl = x0.long() - xlo, y0.long() - ylo; del x0, y0
                xi, yi, xi1, yi1 = xl.clamp(0, wc - 1), yl.clamp(0, hc - 1), (xl + 1).clamp(0, wc - 1), (yl + 1).clamp(0, hc - 1); del xl, yl
                p00, p01, p10, p11 = G[ar, yi * wc + xi], G[ar, yi * wc + xi1], G[ar, yi1 * wc + xi], G[ar, yi1 * wc + xi1]; del xi, yi, xi1, yi1
                a_ = _fma(ax, p01 - p00, p00); b_ = _fma(ax, p11 - p10, p10); del p00, p01, p10, p11
                gd = _fma(ay, b_ - a_, a_); del a_, b_, ax, ay                     # = cv2.remap INTER_LINEAR (bitgleich)
                gd = (gd - 128.0) if f32 else gd.double()
                xn = (torch.round(X).long() - xlo).clamp(0, wc - 1); yn = (torch.round(Y).long() - ylo).clamp(0, hc - 1); del X, Y
                mb = (M[ar, yn * wc + xn] > 0).to(gd.dtype); del xn, yn          # = cv2.remap INTER_NEAREST > 0
                gm = gd * mb                                                     # Summen ueber k = Maske & m_a & m_b (Maske = Pixelauswahl):
                if f32:
                    N = N + (mb @ mb.T).double(); Sa = Sa + (gm @ mb.T).double(); Sab = Sab + (gm @ gm.T).double(); Saa = Saa + ((gm * gd) @ mb.T).double()
                else:
                    N = N + mb @ mb.T; Sa = Sa + gm @ mb.T; Sab = Sab + gm @ gm.T; Saa = Saa + (gm * gd) @ mb.T
                del gd, mb, gm
            if not bl: aus[k_].append(np.nan); continue
            Sb, Sbb = Sa.T, Saa.T; Nn = N.clamp(min=1)                         # Zeile a, Spalte b: Sa = Sum g_a, Sb = Sum g_b ueber die gemeinsamen Pixel
            sxy = Sab - Sa * Sb / Nn; sxx = Saa - Sa * Sa / Nn; syy = Sbb - Sb * Sb / Nn
            nc = sxy / (torch.sqrt((sxx * syy).clamp(min=0)) + 1e-6); ok = oben & (N >= 200)
            aus[k_].append(float(nc[ok].mean()) if bool(ok.any()) else np.nan)
    torch.backends.cuda.matmul.allow_tf32 = tf32_vorher
    return [np.array(a) for a in aus]


def tiefe_sweep(F, edir, C, zone, Ls, rand=0.25, min_fotos=2):
    """Parallaxen-Sweep (siehe Kopf). Liefert (L_innen, L_ring, ncc_innen_kurve, ncc_ring_kurve, n_fotos) oder None."""
    r = F["raster"]; zl = r["zelle"]; o, d, n = np.array(F["o"]), np.array(F["d"]), np.array(F["n"])
    u0, u1, z0, z1 = zone; ua, ub, za, zb = u0 - rand, u1 + rand, z0 - rand, z1 + rand
    j0, j1 = int((ua - r["u0"]) / zl), int(np.ceil((ub - r["u0"]) / zl)); i0, i1 = int((r["z1"] - zb) / zl), int(np.ceil((r["z1"] - za) / zl))
    j0, i0 = max(j0, 0), max(i0, 0); j1, i1 = min(j1, r["nu"]), min(i1, r["nz"])
    uu = r["u0"] + (np.arange(j0, j1) + 0.5) * zl; zz = r["z1"] - (np.arange(i0, i1) + 0.5) * zl; U, Z = np.meshgrid(uu, zz)
    innen = (U > u0 + 0.05) & (U < u1 - 0.05) & (Z > z0 + 0.05) & (Z < z1 - 0.05); ring = ~((U > u0 - 0.05) & (U < u1 + 0.05) & (Z > z0 - 0.05) & (Z < z1 + 0.05))
    Pm = np.array([*(o + 0.5 * (u0 + u1) * d), 0.5 * (z0 + z1)]); B = []
    for p in sorted(glob.glob(os.path.join(edir, "*.png"))):
        nr = os.path.basename(p)[:-4]
        if nr not in C: continue
        gm_ = _einzelbild(p)
        if gm_ is None: continue
        g, m = gm_
        if m[i0:i1, j0:j1][innen].mean() < 0.8: continue
        v = C[nr] - Pm; vn = v[:2] @ n
        if vn <= 0.5: continue
        B.append((nr, g, m, (v[:2] @ d) / vn, v[2] / vn))
    if len(B) < min_fotos: return None
    spread = np.ptp([b[3] for b in B]) + np.ptp([b[4] for b in B])
    if spread < 0.3: return None                                                 # zu aehnliche Blickrichtungen: Tiefe nicht messbar
    def kurve(maske):
        out = []
        for L in Ls:
            S = []
            for nr, g, m, ru, rz in B:                                          # Punkt bei w = -L sieht Foto i bei u + L*ru, z + L*rz
                mx = ((U + L * ru) - r["u0"]) / zl - 0.5; my = (r["z1"] - (Z + L * rz)) / zl - 0.5
                S.append((cv2.remap(g, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR), cv2.remap(m, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_NEAREST)))
            nc = []
            for a in range(len(S)):
                for b in range(a + 1, len(S)):
                    k = maske & (S[a][1] > 0) & (S[b][1] > 0)
                    if k.sum() < 200: continue
                    x = S[a][0][k] - S[a][0][k].mean(); y = S[b][0][k] - S[b][0][k].mean(); nc.append(float((x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-6)))
            out.append(np.mean(nc) if nc else np.nan)
        return np.array(out)
    dev = _gpu_geraet(); ki = kr = None
    if dev is not None:
        try: ki, kr = kurve_gpu(B, U, Z, r, zl, [innen, ring], Ls, dev)
        except Exception as ex_: print(f"  GPU-Sweep gescheitert ({type(ex_).__name__}: {str(ex_)[:120]}) - CPU"); ki = kr = None
    if ki is None: ki, kr = kurve(innen), kurve(ring)
    if np.isnan(ki).all() or np.isnan(kr).all(): return None
    return float(Ls[np.nanargmax(ki)]), float(Ls[np.nanargmax(kr)]), ki, kr, len(B)


def umriss(bild, F, zone, rand=0.15, oeffnen=0.03, min_m2=0.05):
    """Segmentierung (siehe Kopf). Liefert (umriss [[u, z]], stege [[[u, z]]], maske, ausschnitt) oder None."""
    r = F["raster"]; zl = r["zelle"]; u0, u1, z0, z1 = zone
    j0, j1 = max(int((u0 - rand - r["u0"]) / zl), 0), min(int(np.ceil((u1 + rand - r["u0"]) / zl)), r["nu"]); i0, i1 = max(int((r["z1"] - z1 - rand) / zl), 0), min(int(np.ceil((r["z1"] - z0 + rand) / zl)), r["nz"])
    A = bild[i0:i1, j0:j1]; gueltig = A.sum(2) > 0
    if gueltig.mean() < 0.7: return None
    lab = cv2.cvtColor(A, cv2.COLOR_BGR2LAB).astype(np.float32); H, W = gueltig.shape
    ri = int(rand / zl); innen = np.zeros((H, W), bool); innen[ri:H - ri, ri:W - ri] = True; ring = ~innen & gueltig
    # Oeffnung = DUNKLER als die Wand (Glas, Torblatt, Schatten der Leibung): Helligkeit L unter der Mitte zwischen Wand (Median des Rings) und dem dunklen Inneren (P10).
    # (Erste Fassung: Otsu auf dem Lab-Abstand zur Wandfarbe - Holzrahmen und halbe Lichter fielen heraus, Kaufhaus-Fenster 2 bekam einen zerrissenen Umriss.)
    Lw = float(np.median(lab[ring][:, 0])); Lp = float(np.percentile(lab[innen & gueltig][:, 0], 10)); t = 0.5 * (Lw + Lp)
    # ... UND farblich weg von der Wand: verschattete Wand (Gewoelbe ueber dem Tor) ist dunkel, behaelt aber ihren Farbton -> Abstand in a*/b* zur Wandfarbe mehr als halb so gross
    # wie der Abstand der Wandfarbe zum Unbunten (128, 128). Bei unbunter Wand (grauer Stein) greift nur die Helligkeit.
    ab_w = np.median(lab[ring][:, 1:], axis=0); bunt = np.linalg.norm(ab_w - 128.0); fremd = np.linalg.norm(lab[:, :, 1:] - ab_w, axis=2) > 0.5 * bunt if bunt > 8 else np.ones(gueltig.shape, bool)
    m = ((lab[:, :, 0] < t) & fremd & innen & gueltig).astype(np.uint8); k = max(int(oeffnen / zl), 1) * 2 + 1; K = np.ones((k, k), np.uint8)
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, K), cv2.MORPH_OPEN, K)
    n_, lb, st, _ = cv2.connectedComponentsWithStats(m)
    keep = [i for i in range(1, n_) if st[i, cv2.CC_STAT_AREA] * zl * zl >= min_m2]
    if not keep: return None
    mk = np.isin(lb, keep).astype(np.uint8)
    huelle = cv2.morphologyEx(mk, cv2.MORPH_CLOSE, np.ones((int(0.25 / zl) | 1,) * 2, np.uint8))          # Lichter + Pfosten zu einer Oeffnung (Pfosten < 25 cm)
    cs, _ = cv2.findContours(huelle, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); c = max(cs, key=cv2.contourArea); c = cv2.approxPolyDP(c, 2.0, True)[:, 0, :]
    zu = lambda P: [[round(float(r["u0"] + (j0 + x + 0.5) * zl), 3), round(float(r["z1"] - (i0 + y + 0.5) * zl), 3)] for x, y in P]
    hm = np.zeros_like(mk); cv2.drawContours(hm, [c.reshape(-1, 1, 2)], -1, 1, -1)
    steg = ((hm > 0) & (mk == 0)).astype(np.uint8); steg = cv2.morphologyEx(steg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    ss, _ = cv2.findContours(steg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    stege = [zu(cv2.approxPolyDP(s, 1.0, True)[:, 0, :]) for s in ss if cv2.contourArea(s) * zl * zl >= 0.004 and len(s) >= 3]
    return zu(c), stege, (mk, hm, i0, j0), A


def tiefe_karte(npz, zone, unten=0.6, wand_band=1.0):
    """Offen/tief aus der Tiefenkarte von fassade_tiefe.py (Ebenen-Sweep bis -15 m, Zellen ~6 cm): Median der sicheren Zellen im unteren Teil der Zone gegen den Median
    im Wandband UEBER der Zone. Rueckgabe (tiefe_m, anteil_tief, n_zellen) oder None. Fuer Laubenboegen: 4 m Tiefe liegen ausserhalb des Parallaxen-Sweeps (-0,2..1,2 m)."""
    Z = np.load(npz); w, g, c, u0, z1 = Z["w"], Z["gut"], float(Z["zelle"]), float(Z["u0"]), float(Z["z1"]); H, W = w.shape
    ix = lambda u: int(np.clip((u - u0) / c, 0, W)); iz = lambda z: int(np.clip((z1 - z) / c, 0, H))
    zu0, zu1, zz0, zz1 = zone; zm = zz0 + unten * (zz1 - zz0)
    A = w[iz(zm):iz(zz0), ix(zu0):ix(zu1)]; GA = g[iz(zm):iz(zz0), ix(zu0):ix(zu1)]; B = w[iz(zz1 + wand_band):iz(zz1), ix(zu0):ix(zu1)]; GB = g[iz(zz1 + wand_band):iz(zz1), ix(zu0):ix(zu1)]
    if GA.sum() < 20 or GB.sum() < 20: return None
    ww = float(np.median(B[GB])); t = ww - A[GA]
    return float(np.median(t)), float((t > 1.0).mean()), int(GA.sum())


def bogen_umriss(bild, F, zone, rand=0.3, min_punkte=12):
    """Bogenoeffnung aus den BILDKANTEN des Wandbilds (Gestalt aus dem Foto, kein Musterteil): Pfeilerflanken = staerkste senkrechte Kante im aeusseren Drittel links/rechts
    (untere Haelfte der Zone), Bogenlinie = je Spalte zwischen den Flanken die staerkste waagerechte Kante in der oberen Haelfte, Kreis per RANSAC durch diese Punkte.
    Umriss: Boden der Zone - Flanke - Kreisbogen - Flanke. Liefert (umriss [[u, z]], info) oder None."""
    r = F["raster"]; zl = r["zelle"]; u0, u1, z0, z1 = zone
    j0, j1 = max(int((u0 - rand - r["u0"]) / zl), 0), min(int(np.ceil((u1 + rand - r["u0"]) / zl)), r["nu"]); i0, i1 = max(int((r["z1"] - z1 - rand) / zl), 0), min(int(np.ceil((r["z1"] - z0) / zl)), r["nz"])
    A = cv2.cvtColor(bild[i0:i1, j0:j1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    if A.size == 0 or (A > 0).mean() < 0.6: return None
    s_ = max(1.0, 0.03 / zl); A = cv2.GaussianBlur(A, (0, 0), s_); gx = np.abs(cv2.Sobel(A, cv2.CV_32F, 1, 0, ksize=3)); gy = np.abs(cv2.Sobel(A, cv2.CV_32F, 0, 1, ksize=3))
    H, W = A.shape; U = lambda j: r["u0"] + (j0 + j + 0.5) * zl; Zz = lambda i: r["z1"] - (i0 + i + 0.5) * zl
    # 18.11.2026: Flanken NICHT aus den Pfeilerkanten der unteren Haelfte (Personen, Staende davor - Kaufhaus Bogen 1 Flanke an einer Hallenkante, Bogen 2 ohne Umriss),
    # sondern aus dem Kreis: Bogenkanten ueber die ganze Breite (ohne Rand 8 %), Flanken = Kreismitte -+ Radius (Rundbogen, Kaempfer auf Hoehe der Mitte).
    jl, jr = int(0.08 * W), int(0.92 * W); pts = []
    for j in range(jl, jr, max(1, (jr - jl) // 160)):
        col = gy[: int(0.6 * H), j]
        if col.max() <= 0: continue
        med_ = 2.0 * np.median(col) + 1e-3; sep_ = max(2, int(0.05 / zl)); c2_ = col.copy()
        for _k in range(3):      # bis zu 3 Kantenspitzen je Spalte: Archivolte (aussen) UND Laibung (innen) - die staerkste ist oft die aeussere Profilkante
            i = int(np.argmax(c2_))
            if c2_[i] <= med_: break
            pts.append((U(j), Zz(i))); c2_[max(0, i - sep_):i + sep_ + 1] = 0
    if len(pts) < min_punkte: return None
    P = np.array(pts); rng = np.random.default_rng(0); best = None; tol = 0.045; kreise = []
    spalten = lambda inl_: len(np.unique(np.round(P[inl_, 0], 3)))      # Stuetzung je SPALTE: eine Profillinie hat zwei Kanten und zaehlte sonst doppelt (Laibung verlor gegen die Archivolte)
    for _ in range(1500):
        a_, b_, c_ = P[rng.choice(len(P), 3, replace=False)]
        M = np.array([[2 * (b_[0] - a_[0]), 2 * (b_[1] - a_[1])], [2 * (c_[0] - a_[0]), 2 * (c_[1] - a_[1])]]); v = np.array([b_ @ b_ - a_ @ a_, c_ @ c_ - a_ @ a_])
        if abs(np.linalg.det(M)) < 1e-6: continue
        m = np.linalg.solve(M, v); R = np.linalg.norm(a_ - m); inl = np.abs(np.linalg.norm(P - m, axis=1) - R) < tol
        bz_ = u1 - u0
        if not (0.25 * bz_ < R < 0.62 * bz_) or abs(m[0] - 0.5 * (u0 + u1)) > 0.2 * bz_ or not (z0 < m[1] < z1): continue
        kreise.append((m, R, inl, spalten(inl)))
        if best is None or kreise[-1][3] > best[3]: best = kreise[-1]
    if best is None or best[2].sum() < 0.1 * len(P): return None
    # innerster gut gestuetzter Kreis mit (fast) gleicher Mitte = Laibung (Kaufhaus: bester Kreis lag auf der Archivolte, Pfeiler blieben 0,2 statt ~0,8 m)
    inn_ = [k_ for k_ in kreise if k_[3] >= 0.6 * best[3] and np.linalg.norm(k_[0] - best[0]) < 0.2 and k_[1] < best[1] - 0.05]
    if inn_: best = min(inn_, key=lambda k_: (k_[1], -k_[3]))
    m, R, inl = best[:3]
    for _it in range(3):      # Ausgleich (algebraischer Kreis) ueber die Inlier, dann Inlier neu
        Q = P[inl]; Am = np.c_[2 * Q, np.ones(len(Q))]; sol = np.linalg.lstsq(Am, (Q ** 2).sum(1), rcond=None)[0]; m = sol[:2]; R = float(np.sqrt(sol[2] + m @ m)); inl = np.abs(np.linalg.norm(P - m, axis=1) - R) < tol
    ul, ur = float(m[0] - R + 1e-3), float(m[0] + R - 1e-3); zb = z0
    def zk(u): q = R * R - (u - m[0]) ** 2; return m[1] + np.sqrt(q) if q > 0 else None
    zl_, zr_ = zk(ul), zk(ur)
    if zl_ is None or zr_ is None: return None
    bog = [[round(float(u), 3), round(float(zk(u)), 3)] for u in np.linspace(ul, ur, 33)]
    um = [[round(ul, 3), round(zb, 3)]] + bog + [[round(ur, 3), round(zb, 3)]]
    return um, dict(flanke_links=round(ul, 3), flanke_rechts=round(ur, 3), kreis_mitte=[round(float(m[0]), 3), round(float(m[1]), 3)], radius=round(float(R), 3),
                    scheitel=round(float(m[1] + R), 3), kaempfer=[round(float(zl_), 3), round(float(zr_), 3)], bogenpunkte=int(len(P)), auf_kreis=round(float(inl.mean()), 2))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("fein", help="Ordner mit fassaden.json, ortho_<id>_fein.png, ortho_<id>_einzeln/ (1 cm)")
    ap.add_argument("--grob", help="Ordner mit elemente.json (fassade_parsing) und ortho_<id>.png (Ersatzbild, wo das feine leer ist)"); ap.add_argument("--nur"); ap.add_argument("--aus", required=True)
    ap.add_argument("--loch_stufe", type=float, default=0.06, help="Tiefe (m) ab der eine Zone als Oeffnung gilt (darunter flaches Feld)")
    ap.add_argument("--tiefe_ordner", help="Ordner mit tiefe_fNN.npz (fassade_tiefe.py, Sweep bis -15 m): Boegen offen/tief aus dieser Karte"); ap.add_argument("--bogen_tief", type=float, default=1.0, help="Bogen gilt als offen, wenn der Median so viel (m) hinter der Wand liegt")
    ap.add_argument("--l_min", type=float, default=-0.2); ap.add_argument("--l_max", type=float, default=1.2); ap.add_argument("--l_schritt", type=float, default=0.02)
    a = ap.parse_args(); C = kameras(a.objekt); Ls = np.arange(a.l_min, a.l_max + 1e-9, a.l_schritt)
    FA = {F["id"]: F for F in json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]}
    EL = json.load(open(os.path.join(a.grob or a.fein, "elemente.json")))["fassaden"]; GR = {F["id"]: F for F in json.load(open(os.path.join(a.grob, "fassaden.json")))["fassaden"]} if a.grob else {}
    aus = {}; bilder = []; FEIN = {}; unentschieden = []
    for fid, F in FA.items():
        if (a.nur and fid not in a.nur.split(",")) or fid not in EL: continue
        fein = cv2.imread(os.path.join(a.fein, f"ortho_{fid}_fein.png")); grob = cv2.imread(os.path.join(a.grob, f"ortho_{fid}.png")) if a.grob else None
        if grob is not None and fein is not None:      # Ersatz: grobes Ortho auf das feine Raster ziehen, wo das feine leer ist (gleiche Ebene, gleicher Rahmen)
            g2 = cv2.resize(grob, (fein.shape[1], fein.shape[0]), interpolation=cv2.INTER_CUBIC); leer = fein.sum(2) == 0; fein[leer] = g2[leer]
        oe = []; FEIN[fid] = fein
        for kl, u0, u1, z0, z1 in zonen(EL[fid]["elemente"]):
            e = dict(klasse=kl, zone=[round(u0, 3), round(u1, 3), round(z0, 3), round(z1, 3)])
            wa = wand_anteil(F, e["zone"])       # 23.11.2026 (1122o: Treppenturm vor f03 als 'bogen'): Zone ausserhalb der Wandflaeche = Koerper davor, keine Oeffnung
            if wa is not None and wa < WAND_ANTEIL_MIN:
                e.update(tiefe=None, flach=True, koerper_vor_wand=True, wand_anteil=round(wa, 2), hinweis=f"Zone nur zu {wa * 100:.0f} % in der Wandflaeche - Koerper vor der Wand (Rundbau/Turm/Vorbau), keine Oeffnung, nicht gebaut")
                oe.append(e); print(f"{fid} {kl:7s} u {u0:6.2f}..{u1:6.2f} z {z0:4.2f}..{z1:4.2f}: KOERPER VOR DER WAND ({wa * 100:.0f} % in der Wandflaeche)"); continue
            if kl == "bogen" and zone_ganze_wandbreite(F, e["zone"]):      # 18.12.2026 (nur Bogen: Tuer/Fenster haben eigenen Messweg): Zone ohne Wandstreifen beidseits = Koerper vor/hinter dem Streifen, keine Oeffnung (entschieden, nicht 'UNENTSCHIEDEN')
                e.update(tiefe=None, flach=True, koerper_vor_wand=True, hinweis=f"Zone fuellt die ganze Wandbreite ({F['u'][0]:.2f}..{F['u'][1]:.2f}) - keine Wand links/rechts, keine Oeffnung in dieser Wand, nicht gebaut")
                oe.append(e); print(f"{fid} {kl:7s} u {u0:6.2f}..{u1:6.2f} z {z0:4.2f}..{z1:4.2f}: KEINE OEFFNUNG (Zone fuellt die ganze Wandbreite {F['u'][0]:.2f}..{F['u'][1]:.2f})"); continue
            npz_ =os.path.join(a.tiefe_ordner, f"tiefe_{fid}.npz") if a.tiefe_ordner else ""
            if kl == "bogen" or (kl == "tuer" and npz_ and os.path.exists(npz_)):      # 18.11.2026: Bogen (Laube) - Tiefe aus der Sweep-Karte, Gestalt aus Bildkanten
                tk = tiefe_karte(npz_, (u0, u1, z0, z1)) if npz_ and os.path.exists(npz_) else None
                if tk and tk[0] >= a.bogen_tief and tk[1] >= 0.5:
                    bu = bogen_umriss(fein, F, (u0, u1, z0, z1))
                    e.update(klasse="bogen", tiefe=round(tk[0], 2), anteil_tief=round(tk[1], 2), zellen=tk[2], flach=False)
                    if bu: e.update(umriss=bu[0], stege=[], bogen=bu[1], quelle=f"Zone OWLv2 ({kl}); offen/Tiefe aus Ebenen-Sweep-Karte {os.path.basename(npz_)} (Median {tk[0]:.2f} m hinter der Wand, {tk[1] * 100:.0f} % der Zellen > {a.bogen_tief} m); Umriss aus Bildkanten (Pfeilerflanken + Kreis-RANSAC durch {bu[1]['bogenpunkte']} Bogenkantenpunkte, {bu[1]['auf_kreis'] * 100:.0f} % auf dem Kreis)")
                    else: e.update(hinweis="offen (Tiefe), aber Bogenlinie in den Bildkanten nicht gefunden - kein Umriss, nicht gebaut")
                    oe.append(e); print(f"{fid} bogen   u {u0:6.2f}..{u1:6.2f} z {z0:4.2f}..{z1:4.2f}: OFFEN, {tk[0]:.2f} m tief ({tk[1] * 100:.0f} % tief, {tk[2]} Zellen)" + (f", Flanken {bu[1]['flanke_links']:.2f}..{bu[1]['flanke_rechts']:.2f}, Kaempfer {bu[1]['kaempfer']}, Scheitel {bu[1]['scheitel']:.2f}, {bu[1]['auf_kreis'] * 100:.0f} % auf Kreis" if bu else " - KEIN Umriss aus Kanten")); continue
                if kl == "bogen" and not tk:      # 24.11.2026 AUDIT STILLE ERFOLGE: fehlende Karte (oder zu wenige sichere Zellen) ist KEIN Urteil 'geschlossen'
                    gr_ = (f"keine Tiefenkarte {os.path.basename(npz_)}" if npz_ else "keine Tiefenkarte (--tiefe_ordner fehlt)") if not (npz_ and os.path.exists(npz_)) else f"Tiefenkarte {os.path.basename(npz_)} mit zu wenigen sicheren Zellen"
                    e.update(tiefe=None, flach=None, unentschieden=True, grund=gr_, hinweis=f"Bogen NICHT ENTSCHIEDEN ({gr_}) - weder Durchgang noch Blendbogen belegt; nicht gebaut, Stufe rc 3"); oe.append(e); unentschieden.append(f"{fid} u {u0:.2f}..{u1:.2f}")
                    print(f"{fid} bogen   u {u0:6.2f}..{u1:6.2f} z {z0:4.2f}..{z1:4.2f}: NICHT ENTSCHIEDEN ({gr_})"); continue
                if kl == "bogen":
                    e.update(tiefe=None if not tk else round(tk[0], 2), flach=True, hinweis="Bogen nicht offen (Tiefenkarte) - Blendbogen/Nische, nicht gebaut"); oe.append(e)
                    print(f"{fid} bogen   u {u0:6.2f}..{u1:6.2f} z {z0:4.2f}..{z1:4.2f}: nicht offen ({'keine Tiefenkarte' if not tk else f'{tk[0]:.2f} m, {tk[1] * 100:.0f} % tief'})"); continue
            ts = tiefe_sweep(F, os.path.join(a.fein, f"ortho_{fid}_einzeln"), C, (u0, u1, z0, z1), Ls)
            if ts is None: e.update(tiefe=None, hinweis="Tiefe nicht messbar (zu wenige/zu aehnliche Fotos)"); oe.append(e); continue
            li, lr, ki, kr, nf = ts; e.update(tiefe=round(li - lr, 3), tiefe_innen=round(li, 3), tiefe_ring=round(lr, 3), ncc_innen=round(float(np.nanmax(ki)), 3), ncc_ring=round(float(np.nanmax(kr)), 3), fotos=nf)
            e["flach"] = bool(e["tiefe"] < a.loch_stufe)
            um = umriss(fein, F, (u0, u1, z0, z1)) if not e["flach"] else None
            if um: e.update(umriss=um[0], stege=um[1])
            e["quelle"] = f"Zone OWLv2 (fassade_parsing); Tiefe Parallaxen-Sweep ueber {nf} Einzelfoto-Orthos (innen {li:+.2f} minus Ring {lr:+.2f}); Umriss Lab-Abstand zur Wandfarbe (Otsu) im feinen Wandbild"
            oe.append(e); bilder.append((fid, e, um, ki, kr))
            print(f"{fid} {kl:7s} u {u0:6.2f}..{u1:6.2f} z {z0:4.2f}..{z1:4.2f}: Tiefe {e['tiefe']:+.2f} (innen {li:+.2f}, Ring {lr:+.2f}, NCC {e['ncc_innen']:.2f}/{e['ncc_ring']:.2f}, {nf} Fotos)"
                  + (" FLACH (keine Oeffnung)" if e["flach"] else f", Umriss {len(e.get('umriss', []))} Ecken, {len(e.get('stege', []))} Stege"))
        aus[fid] = dict(o=F["o"], d=F["d"], n=F["n"], innen=F.get("innen", False), oeffnungen=oe)
    json.dump(aus, open(a.aus, "w"), indent=1, ensure_ascii=False)
    tafeln = []                                                                  # Kontrollbild je Zone: Ausschnitt | Maske+Umriss | Tiefenkurven
    for fid, e, um, ki, kr in bilder:
        F = FA[fid]; r = F["raster"]; zl = r["zelle"]; u0, u1, z0, z1 = e["zone"]; fein = FEIN.get(fid)      # 18.11.2026: vorher das Bild der LETZTEN Fassade fuer alle Tafeln
        if fein is None and um is None: continue
        A = fein[max(int((r["z1"] - z1 - 0.15) / zl), 0):int((r["z1"] - z0 + 0.15) / zl), max(int((u0 - 0.15 - r["u0"]) / zl), 0):int((u1 + 0.15 - r["u0"]) / zl)].copy() if um is None else um[3].copy()
        B_ = A.copy()
        if um is not None:
            mk, hm, i0, j0 = um[2]; B_[mk > 0] = (0.5 * B_[mk > 0] + (0, 0, 127)).astype(np.uint8)
            P = np.array([[(u_ - r["u0"]) / zl - 0.5 - j0, (r["z1"] - z_) / zl - 0.5 - i0] for u_, z_ in e["umriss"]], np.int32); cv2.polylines(B_, [P], True, (0, 255, 255), 2)
            for s in e["stege"]: cv2.polylines(B_, [np.array([[(u_ - r["u0"]) / zl - 0.5 - j0, (r["z1"] - z_) / zl - 0.5 - i0] for u_, z_ in s], np.int32)], True, (255, 255, 0), 1)
        if A.size == 0 or A.shape[0] < 2 or A.shape[1] < 2: continue          # 18.11.2026: Zone am Rand des Rasters (Schwabentor) -> leerer Ausschnitt, cv2.resize stuerzte ab (JSON war schon geschrieben)
        h = 300; s_ = h / A.shape[0]; A = cv2.resize(A, None, fx=s_, fy=s_); B_ = cv2.resize(B_, None, fx=s_, fy=s_)
        G = np.full((h, 260, 3), 255, np.uint8)
        for k_, col in ((ki, (0, 0, 255)), (kr, (0, 160, 0))):
            q = np.nan_to_num(k_, nan=np.nanmin(k_)); q = (q - q.min()) / (np.ptp(q) + 1e-6)
            cv2.polylines(G, [np.array([[int(10 + 240 * i / (len(q) - 1)), int(h - 40 - 200 * v)] for i, v in enumerate(q)], np.int32)], False, col, 2)
        cv2.putText(G, f"{e['klasse']} Tiefe {e['tiefe']:+.2f} m", (5, 20), 0, 0.5, (0, 0, 0), 1); cv2.putText(G, "rot innen, gruen Ring", (5, h - 10), 0, 0.45, (0, 0, 0), 1)
        cv2.putText(G, f"L {Ls[0]:.1f} .. {Ls[-1]:.1f} m", (5, h - 25), 0, 0.45, (0, 0, 0), 1)
        tafeln.append(np.hstack([A, B_, G]))
    if tafeln:
        Wm = max(t.shape[1] for t in tafeln); cv2.imwrite(a.aus[:-5] + ".jpg", np.vstack([np.pad(t, ((0, 6), (0, Wm - t.shape[1]), (0, 0)), constant_values=255) for t in tafeln]))
    print("->", a.aus)
    if unentschieden:      # 24.11.2026: vorher 'nicht offen (keine Tiefenkarte)' mit rc 0 - eine fehlende Eingabe entschied still 'geschlossen'
        print(f"UNENTSCHIEDEN: {len(unentschieden)} Bogen ohne Tiefenurteil ({'; '.join(unentschieden)}) - Tiefenkarten (fassade_tiefe / innenwaende_finden) pruefen"); return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
