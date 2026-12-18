#!/usr/bin/env python3
"""test_stein_oberflaeche.py - synthetisch, < 60 s, nur CPU (Planschritt P-S 16.12.2026, Formfamilie Steinoberflaeche 'Bosse').

Befund (Variantenprobe 16.12. vergleich_w00.jpg): Foto zeigt Bossen mit unregelmaessigen Kanten, Kette gleichmaessige abgeschraegte Rechteckquader.
Ursache: quader_raster.quader_relief nahm die Woelbung aus dem Feinrelief (Netz/Mono = Wolke als Gestalt), Kissen = Abstandstransformation (Grate),
Umriss = Rechteck des Schichtmodells.
ROT auf dem alten Stand (TEST_TOOLS=<Ordner mit altem quader_raster.py>):
  (a) Gestalt nicht aus der Wolke: quader_relief ohne Foto-Kissen auf einem gewoelbten FEINRELIEF baut keine Woelbung (alt: Netz-Woelbung 3 cm).
  (b) Woelbung aus Fotos: Mehrfoto-Parallaxe (8 synthetische entzerrte Fotos, Blickspreizung > 60 Grad) findet die Kissenhoehe 3 cm wieder (+-1 cm);
      flache Steine -> Familie 'eben'.
  (c) Kissen ohne Grate (Walmdach der Abstandstransformation): Kruemmungsspitzen im Steininneren < 1/2 des alten Kissens; Kern - Rand = gemessene Woelbung.
  (d) Randlinie: wellige Fotofuge (Amplitude 1,5 cm) -> Umriss naeher an der wahren Fuge als das Rechteck, gleiche Steinzahl; reines Rauschen in den
      Fotohaelften -> Rechteck bleibt (Split-Half-Tor).
"""
import os, sys, numpy as np
from scipy import ndimage as ndi
H = os.environ.get("TEST_TOOLS") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(1, os.path.dirname(os.path.abspath(__file__)))
import quader_raster as Q
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t, flush=True); F += not ok


def mauer(nx=6, ny=8, c=0.01, sw=0.5, sh=0.3):
    """Laeuferverband, Fugen = 1-Zellen-Linien (wie raster_segmentieren)."""
    W, Hh = int(nx * sw / c), int(ny * sh / c); fuge = np.zeros((Hh, W), bool)
    for j in range(ny + 1): fuge[min(int(j * sh / c), Hh - 1), :] = True
    for j in range(ny):
        off = sw / 2 if j % 2 else 0.0
        for i in range(nx + 1):
            x = int((i * sw + off) / c)
            if 0 <= x < W: fuge[int(j * sh / c):int((j + 1) * sh / c), x] = True
    lab, n = ndi.label(~fuge); lab[[0, -1], :] = 0; lab[:, [0, -1]] = 0
    lab = np.unique(lab, return_inverse=True)[1].reshape(lab.shape).astype(np.int32)
    return lab, c


def mitte_rand(h, lab):
    d = []
    for k, s_ in enumerate(ndi.find_objects(lab), start=1):
        if s_ is None: continue
        m = lab[s_] == k; dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]; r = dt.max()
        if r < 4: continue
        d.append(np.median(h[s_][dt >= 0.5 * r]) - np.median(h[s_][m & (dt <= max(2.0, 0.3 * r))]))
    return float(np.median(d))


def main():
    rng = np.random.default_rng(16)
    lab, c = mauer()
    # (a) Regel: Feinrelief (Wolke) mit 3-cm-Kissen darf ohne Fotomessung keine Woelbung erzeugen
    t = np.zeros(lab.shape)
    for k, s_ in enumerate(ndi.find_objects(lab), start=1):
        m = lab[s_] == k; dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]; t[s_][m] += 0.03 * np.clip(dt[m] / (0.5 * dt.max()), 0, 1)
    os.environ.pop("BOSSEN_NETZ", None)
    h_a, _ = Q.quader_relief(t, lab, c); h_e, _ = Q.quader_relief(np.full(lab.shape, float(np.median(t[lab > 0]))), lab, c)   # Bezug: ebenes Feinrelief (Rillen gleich)
    pruef(abs(mitte_rand(h_a - h_e, lab)) < 0.005, f"(a) Woelbung nicht aus der Wolke: Kern-Rand ohne Foto-Kissen {mitte_rand(h_a - h_e, lab)*100:+.1f} cm (alt: Netz-Kissen)")
    try: import stein_oberflaeche as SO
    except ImportError as e: pruef(False, f"(b-d) stein_oberflaeche fehlt ({e})"); print(f"test_stein_oberflaeche: {F} Fehler"); return 1
    # (b) Parallaxe: wahre Hoehe = glattes Kissen 3 cm; Fotos = Albedo-Textur, je Foto um h * p verschoben (entzerrt auf die Ebene)
    tex = ndi.gaussian_filter(rng.normal(0, 1, lab.shape), 1.2) * 40 + 120; tex[lab == 0] = 200     # heller Moertel
    hw = SO.kissen_glatt(lab, c, {}, 0.03); hw -= hw.min() * 0
    P = [np.array([pu, 0.3]) for pu in np.linspace(-0.8, 0.7, 8)]
    yy, xx = np.mgrid[0:lab.shape[0], 0:lab.shape[1]].astype(float)
    def fotos(h):
        out = []
        for p in P:
            dy = -h * p[1] / c; dx = h * p[0] / c                              # Inhalt erscheint um +h*p verschoben -> Ruecksprung beim Abtasten
            out.append(ndi.map_coordinates(tex, [yy - dy, xx - dx], order=1, mode="nearest").astype(np.float32) + 1)
        return out
    pj = lambda i, k: P[i]
    bl = lambda i, k: (lambda v: v / np.linalg.norm(v))(np.array([P[i][0], P[i][1], 1.0]))
    erg = SO.woelbung_parallaxe(fotos(hw), lab, c, pj, blick=bl); hg = SO.gueltige_woelbung(erg); fam = SO.familie(hg)
    soll = mitte_rand(hw, lab)
    pruef(fam.get("bossen") and abs(fam["woelbung_m"] - soll) <= 0.01, f"(b) Woelbung aus Fotos {fam.get('woelbung_m')} m, wahr (Kern-Rand) {soll:.3f} m, {len(hg)} Steine, Spreizung {np.median([v['spreiz_grad'] for v in erg.values()]):.0f} Grad")
    erg0 = SO.woelbung_parallaxe(fotos(np.zeros(lab.shape)), lab, c, pj, blick=bl); fam0 = SO.familie(SO.gueltige_woelbung(erg0))
    pruef(not fam0.get("bossen") and abs(fam0.get("woelbung_m", 0)) < 0.005, f"(b) flache Steine -> eben: {fam0.get('woelbung_m')} m, {fam0.get('grund')}")
    # (c) Kissen ohne Grate, Kern - Rand = gemessene Woelbung
    kis = SO.kissen_glatt(lab, c, {}, 0.03); h_c, qi = Q.quader_relief(np.zeros(lab.shape), lab, c, kissen=kis)
    alt_k, _ = Q.bossen_kissen(t, lab, c)
    def grat(k_):
        L = np.abs(ndi.laplace(k_)); dt = ndi.distance_transform_edt(lab > 0); inn = dt > 6
        return float(np.percentile(L[inn], 99.5))
    pruef(alt_k is not None and grat(kis) < 0.5 * grat(alt_k), f"(c) keine Grate: Kruemmung p99,5 neu {grat(kis)*1e3:.2f} gegen alt {grat(alt_k)*1e3 if alt_k is not None else -1:.2f} mm/Zelle2")
    mr = mitte_rand(kis, lab)
    pruef(abs(mr - 0.03) <= 0.004, f"(c) Kissen Kern-Rand {mr*100:.1f} cm = Woelbung 3,0 cm")
    # (d) Randlinie: wahre Lagerfugen wellig (1,5 cm, Wellenlaenge 0,6 m), Schichtmodell = Gerade
    fz = np.zeros(lab.shape); jj = np.arange(lab.shape[1]); wahr = np.zeros(lab.shape, bool)
    rows = sorted(set(np.where(((lab == 0) & (np.roll(lab, 1, 0) > 0) & (np.roll(lab, -1, 0) > 0)).sum(1) > lab.shape[1] * 0.5)[0]))
    for r_ in rows:
        off = np.round(1.5 * np.sin(2 * np.pi * jj * c / 0.6 + r_)).astype(int); wahr[r_ + off, jj] = True
    cols_v = (lab == 0) & ~np.isin(np.arange(lab.shape[0]), rows)[:, None]; wahr |= cols_v
    ant = ndi.gaussian_filter(wahr.astype(float), 0.8) * 6
    a1 = ant + rng.normal(0, 0.3, ant.shape); a2 = ant + rng.normal(0, 0.3, ant.shape)
    L, ri = SO.randlinie((ant, a1, a2), lab, c)
    def abst(l_):
        r = (l_ == 0) & ~cols_v & ndi.binary_dilation(np.isin(np.arange(lab.shape[0]), rows)[:, None] & np.ones(lab.shape, bool), iterations=5)
        d = ndi.distance_transform_edt(~wahr); return float(np.mean(d[r])) if r.any() else 99      # Fugenzellen (Lagerfugen) gegen die wahre Fuge
    pruef(L is not None and abst(L) < 0.6 * abst(lab) and len(np.unique(L)) == len(np.unique(lab)),
          f"(d) Umriss an der Fotofuge: Abstand neu {abst(L) if L is not None else -1:.2f} gegen Rechteck {abst(lab):.2f} Zellen, Steine gleich; {ri}")
    n1 = rng.normal(0, 1, ant.shape); n2 = rng.normal(0, 1, ant.shape)
    L0, ri0 = SO.randlinie((n1 + n2, n1, n2), lab, c)
    pruef(L0 is None, f"(d) Rauschen -> Rechteck bleibt: {ri0.get('grund')}")
    print(f"test_stein_oberflaeche: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
