#!/usr/bin/env python3
"""test_finder_trennschaerfe.py - ROTE PROBE (Vorschlag, S04b 10.12.2026, NICHT im Schnelltest): der Koerper-Sweep (abweichungsfinder.kantentiefe
modus 'vorn', Ortsprobe) meldet einen Ort, an dem er NICHTS messen kann, still als 'verworfen fotos' (0 Beleg-Fotos) - wie am echten Brunnen (Ort 8,
Lauf neu2). Gemessen (Doku/projekt/kanten-messen/finder_fuss_koerper_1210.md, Abschnitt S04b): am Brunnen liegt der beste Gipfel-Anteil (Treffer an EINER
Tiefe / sehende Partner) VOR der Wand bei 0,33, an physikalisch unmoeglichen Tiefen 1-2,5 m HINTER der Wand (reiner Zufall) bei 0,30-0,33 - auch fuer
die Wandpunkte selbst (0,36 gegen 0,33). Kontrolle Ort 4 (fehlt_koerper belegt): 0,60 gegen 0,17-0,21. Der Sweep hat dort keine Trennschaerfe; KT_HIT
zu senken (0,3) laege UNTER der Zufallsquote.
Vorschlag: je Ort TRENNSCHAERFE = Anteil der Punkte (>= MIN_FOTOS sehende Partner), deren bester Gipfel an zulaessiger Tiefe (vor der Flaeche bis
+KT_MIN_M) den Zufalls-Gipfel (Tiefen +1 .. +2,5 m hinter der Flaeche) um >= MARGE uebertrifft. Ort mit Trennschaerfe < ANTEIL_MIN -> Urteil
'nicht_messbar' (laut, mit Zahlen; Fotoauftrag/anderer Abgleich), nie still 'fotos'. MARGE 0,25 / ANTEIL_MIN 0,5 = VORSCHLAG Klasse C (gemessen an
alle Punkte mit >= 3 Sehenden: Ort 8 0,31 (Gipfel 0,42, Zufall 0,30), Ort 4 0,76 (0,67 / 0,20); nur Wand: 0,28 / 0,68, nur Koerperkasten 0,09 / 0,65) - erst nach Eintrag in tools/schwellen_register.json in den Finder.
Szene ohne Rendern/GPU: Wandebene x = 0 (Modell), Kameras davor, Fotos = gezeichnete Bilder, Kanten per abweichungsfinder.kt_quelle (LSD wie echt).
  T1 SAETTIGUNG: dichte, je Foto ZUFAELLIGE Textur (nicht weltfest) + schwache echte Fugen (Kontrast 10 Grauwerte; echt: Wandpunkte Ort 8 Gipfel 0,36 ~ Zufall 0,33) -> Trennschaerfe der Messgroesse < ANTEIL_MIN (gruen = Messgroesse taugt)
  T2 KOERPER: Brunnenstock 0,5 m vor der Wand, ruhige Wand mit Fugen -> Trennschaerfe >= ANTEIL_MIN, Koerper wird verortet (gruen = Messgroesse taugt)
  T1b Saettigung ohne Koerper -> keine Meldung. STAND 10.12.: ROT (1 'ebenenversatz' aus Zufallsgipfeln; echt neu2 Verdacht West z 11,5 / z 19,6).
  T3 FINDER: kantentiefe(modus='vorn') legt KV_PROBE['trennschaerfe'] ab und urteilt bei T1 'nicht_messbar' -> STAND 10.12.: ROT (gibt es nicht).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_finder_trennschaerfe.py   (CPU, ~20 s)
"""
import sys, os, math
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF

MARGE = 0.25       # VORSCHLAG C (s. Kopf) - nicht im Finder
ANTEIL_MIN = 0.5   # VORSCHLAG C (s. Kopf) - nicht im Finder
W, H, FOK = 800, 600, 700.0
F = []


def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def kamera(C, ziel):
    fwd = np.asarray(ziel, float) - C; fwd /= np.linalg.norm(fwd); x = np.cross(fwd, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(fwd, x)
    R = np.stack([x, y, fwd]); return R, -R @ C


def proj(X, R, t):
    Xc = np.asarray(X, float) @ R.T + t; return np.stack([FOK * Xc[:, 0] / Xc[:, 2] + W / 2, FOK * Xc[:, 1] / Xc[:, 2] + H / 2], 1), Xc[:, 2]


def wand_punkte(R, t):
    """Je Pixel Schnitt des Sehstrahls mit der Modellwand x = 0 (y -6..6, z 0..10) -> P3 (H, W, 3) und Kameratiefe (inf = kein Modell)."""
    C = -R.T @ t; u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5); dc = np.stack([(u - W / 2) / FOK, (v - H / 2) / FOK, np.ones_like(u)], -1)
    dw = dc @ R; s = np.where(dw[..., 0] > 1e-6, -C[0] / np.maximum(dw[..., 0], 1e-6), np.inf); P = C + s[..., None] * dw
    ok = np.isfinite(s) & (np.abs(P[..., 1]) <= 6) & (P[..., 2] >= 0) & (P[..., 2] <= 10)
    P3 = np.where(ok[..., None], P, np.nan).astype(np.float32); return P3, np.where(ok, s, np.inf)


def fugen():
    """Weltfeste Wandkanten (Quaderfugen) auf x = 0: Lagen 0,35-0,5 m, Stossfugen 0,5-0,9 m (Seed fest)."""
    rng = np.random.default_rng(3); S = []; z = 0.3
    while z < 6:
        S.append(((0, -6, z), (0, 6, z))); y = -6 + rng.uniform(0, 0.5); h = rng.uniform(0.35, 0.5)
        while y < 6: S.append(((0, y, z), (0, y, min(z + h, 6)))); y += rng.uniform(0.5, 0.9)
        z += h
    return S


STOCK = (np.array([-0.9, -0.25, 0.0]), np.array([-0.4, 0.25, 3.0]))   # 0,4-0,9 m vor der Wand (echt: Gruppen -0,8 m)


def foto(R, t, nr, koerper, saettigung):
    im = np.full((H, W), 170, np.uint8); C = -R.T @ t
    for a, b in fugen():
        uv, z = proj([a, b], R, t)
        if (z > 0.5).all(): cv2.line(im, tuple(np.round(uv[0]).astype(int)), tuple(np.round(uv[1]).astype(int)), 160 if saettigung else 70, 1 if saettigung else 2)
    if saettigung:   # NICHT weltfest: je Foto andere Zufallsstriche (wie Ornament/Bossenquader, die zwischen Fotos nicht gleich segmentiert werden)
        import zlib; rng = np.random.default_rng(zlib.crc32(nr.encode()))
        for _ in range(5000):
            p = rng.uniform([0, 0], [W, H]); a = rng.uniform(0, math.pi); L_ = rng.uniform(8, 25)
            q = p + L_ * np.array([math.cos(a), math.sin(a)]); cv2.line(im, tuple(p.astype(int)), tuple(q.astype(int)), int(rng.choice([40, 230])), 1)
    if koerper:
        lo, hi = STOCK; ec = lambda x, y, z: [lo[0] if x else hi[0], lo[1] if y else hi[1], lo[2] if z else hi[2]]
        seite = [ec(1, 0, 1), ec(0, 0, 1), ec(0, 0, 0), ec(1, 0, 0)] if C[1] < lo[1] else [ec(1, 1, 1), ec(0, 1, 1), ec(0, 1, 0), ec(1, 1, 0)]
        vorn = [ec(1, 1, 1), ec(1, 0, 1), ec(1, 0, 0), ec(1, 1, 0)]
        for quad, g in ((seite, 110), (vorn, 135)):
            uv, z = proj(quad, R, t)
            if (z > 0.5).all(): cv2.fillConvexPoly(im, np.round(uv).astype(np.int32), int(g))
    return im


def szene(koerper, saettigung, n=10):
    infos = {}
    for i, y in enumerate(np.linspace(-7, 7, n)):
        C = np.array([-9.0, y, 1.6]); R, t = kamera(C, [0, 0, 1.5]); nr = f"k{i:02d}"
        P3, z = wand_punkte(R, t); im = foto(R, t, nr, koerper, saettigung); ok = np.isfinite(P3).all(-1)
        P0 = dict(f=FOK, cx=W / 2, cy=H / 2)
        kt = AF.kt_quelle(im, np.ones((H, W), bool), ok, P3, R, t, P0, nr, vorn_ok=ok)
        infos[nr] = dict(nr=nr, W=W, H=H, f=FOK, cx=W / 2, cy=H / 2, R=R, t=t, C=C, tiefe=z.astype(np.float16), stoer=np.zeros((H, W), bool), sky=None,
                         kt=kt, kt_tol=2.0, tol_med_px=2.0)
    return infos


def trennschaerfe(score, nvis, D):
    """VORSCHLAG: Anteil der Punkte mit >= MIN_FOTOS sehenden Partnern, deren bester Gipfel an zulaessiger Tiefe (D <= +KT_MIN_M) den Zufalls-Gipfel
    (D +1 .. +2,5 m, Partnertreffer ohne moeglichen Ort) um >= MARGE uebertrifft."""
    k = nvis >= AF.MIN_FOTOS; r = score[k] / nvis[k][:, None]
    gut = r[:, D <= AF.KT_MIN_M + 1e-9].max(1); zuf = r[:, (D >= 1.0) & (D <= 2.5)].max(1)
    return dict(punkte=int(k.sum()), anteil=round(float((gut >= zuf + MARGE).mean()), 3) if k.any() else 0.0,
                gipfel=round(float(np.median(gut)), 3) if k.any() else None, zufall=round(float(np.median(zuf)), 3) if k.any() else None)


def lauf(koerper, saettigung):
    infos = szene(koerper, saettigung); b = np.array([[0.0, -6, 0], [8, 6, 10]])
    AF.kantentiefe(infos, b)                                                  # Modus flaeche: KT_LETZTE (Gipfel je Punkt, gleiche Sweep-Mathematik)
    L = AF.KT_LETZTE; ts = trennschaerfe(L["score"], L["nvis"], L["Dgitter"])
    kv = AF.kantentiefe(infos, b, modus="vorn"); return ts, kv, dict(AF.KV_PROBE)


def main():
    ts1, kv1, pr1 = lauf(koerper=False, saettigung=True)
    print("  T1", ts1, {k: v for k, v in pr1.items() if k not in ("verworfen_gruppen",)}, flush=True)
    pruef(ts1["anteil"] < ANTEIL_MIN, f"T1 Saettigung: Trennschaerfe {ts1['anteil']} < {ANTEIL_MIN} (Gipfel {ts1['gipfel']} ~ Zufall {ts1['zufall']})")
    pruef(not kv1, f"T1b Saettigung ohne Koerper: keine Meldung (STAND 10.12.: ROT, {[(b['art'], b['n_fotos'], b['tiefe_m']) for b in kv1]} - Zufallsgipfel buendeln sich)")
    ts2, kv2, pr2 = lauf(koerper=True, saettigung=False)
    print("  T2", ts2, {k: v for k, v in pr2.items() if k not in ("verworfen_gruppen",)}, flush=True)
    pruef(ts2["anteil"] >= ANTEIL_MIN, f"T2 Koerper vor ruhiger Wand: Trennschaerfe {ts2['anteil']} >= {ANTEIL_MIN} (Gipfel {ts2['gipfel']} gg. Zufall {ts2['zufall']})")
    pruef(pr2.get("abweichend", 0) > 0, f"T2 Koerperkanten vor der Wand verortet (abweichend {pr2.get('abweichend')})")
    # T3 ROT (Vorschlag): der Finder selbst legt die Trennschaerfe ab und sagt bei T1 laut 'nicht_messbar'
    pruef("trennschaerfe" in pr1 and pr1.get("urteil") == "nicht_messbar",
          "T3 Finder: KV_PROBE['trennschaerfe'] + urteil 'nicht_messbar' bei Saettigung (STAND 10.12.: fehlt -> Ort still 'fotos')")
    print("ALLE OK" if not F else f"{len(F)} FEHLER", flush=True)
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
