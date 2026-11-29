#!/usr/bin/env python3
"""test_normteil_massstab.py - Test fuer tools/normteil_massstab.py (29.11.2026). Synthetisch, keine Werte eines echten Objekts.
Ein rundes Zeichen (weisse Platte, rote Scheibe, weisser Querbalken) haengt an einer Wand und wird in 7 Kameras gerendert.
 A  Rahmen richtig: Platte 0,600 m -> Klasse 600, k = 1 innerhalb 1 %, Urteil 'vereinbar'.
 B  ROTE PROBE: derselbe Aufbau im um 4 % zu grossen Rahmen (alles x 1,04) -> k ~ 0,96, Urteil 'modell_zu_gross' (nicht 'vereinbar').
 C  Verhaeltnis Platte/Rot am Nahfoto gemessen (Soll 600/576) auf 0,5 %.
 D  Zu wenige Kameras (3) -> kein Urteil (gueltig False), nie ein Massstab aus zu wenig Blickrichtungen.
 E  Ohne Nahfoto: Lichtkante als ANNAHME im Beleg benannt.
 F  ROTE PROBE Halb-Ellipse: der Balken teilt das Rot in zwei Haelften -> trotzdem k = 1 auf 1 % (Fehlmeldung 29.11.: nur eine Haelfte gemessen).
 G  Nur 1 Aufnahmeserie -> kein Urteil.
Aufruf: tools/py tools/test_normteil_massstab.py  (cv2, scipy). Exit 0 = alles gruen."""
import sys, os, math, tempfile, shutil
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import normteil_massstab as NM

FEHLER = 0
def pruef(ok, text):
    global FEHLER
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: FEHLER += 1


def kamera(C, ziel, f=3000.0, w=4000, h=3000):
    z = (ziel - C) / np.linalg.norm(ziel - C); x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); t = -R @ C
    return dict(foto="", R=R, t=t, C=np.array(C, float), f=f, cx=w / 2.0, cy=h / 2.0, k1=0.0, w=w, h=h)


def rendern(K, M, n, d_platte, d_rot, pfad, rng, balken=0.40):
    w, h = K["w"], K["h"]; img = np.full((h, w, 3), (70, 80, 110), np.uint8); img += rng.integers(0, 25, img.shape, dtype=np.uint8)   # Sandstein-Ton mit Rauschen
    a = np.cross(n, [0, 0, 1.0]); a /= np.linalg.norm(a); b = np.cross(n, a); th = np.linspace(0, 2 * math.pi, 720)
    def poly(P): uv, _ = NM.projiziere(K, P); return np.round(uv * 16).astype(np.int32)
    kreis = lambda r: M + r * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
    cv2.fillPoly(img, [poly(kreis(d_platte / 2))], (235, 235, 235), cv2.LINE_AA, 4)
    cv2.fillPoly(img, [poly(kreis(d_rot / 2))], (60, 50, 200), cv2.LINE_AA, 4)
    bw, bh = balken * d_rot, 0.075 * d_rot   # balken > 0,5: der Balken teilt das Rot in zwei Haelften (ausgeblichene Folie am echten Schild)
    cv2.fillPoly(img, [poly(np.array([M + sx * bw * a + sy * bh * b for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]))], (240, 240, 240), cv2.LINE_AA, 4)
    cv2.imwrite(pfad, cv2.GaussianBlur(img, (0, 0), 1.0))


def aufbau(td, s, n_kam, balken=0.40, serien=2):
    """Wand y = 0 (Normale -y), Zeichen bei (2, -0.08, 2.6); Rahmenfaktor s skaliert ALLES (Kameras und Geometrie) - das Zeichen bleibt real 0,600 m."""
    rng = np.random.default_rng(3); M = np.array([2.0, -0.08, 2.6]) * s; n = np.array([0.0, -1.0, 0.0]); KS = []
    orte = [(-1.0, -5.0, 1.6), (0.5, -6.0, 1.6), (2.0, -7.0, 1.7), (3.5, -6.0, 1.5), (5.5, -5.0, 1.6), (2.2, -3.0, 1.5), (6.5, -9.0, 4.0)][:n_kam]
    for i, C in enumerate(orte):
        K = kamera(np.array(C, float) * s, M); K["foto"] = f"IMG_2026010{1 + i % serien}_syn{i}"; rendern(K, M, n, 0.600 * s, 0.576 * s, os.path.join(td, K["foto"] + ".jpg"), rng, balken); KS.append(K)
    Kn = kamera(np.array([2.1, -1.6, 2.2]) * s, M); Kn["foto"] = "nah"; rendern(Kn, M, n, 0.600 * s, 0.576 * s, os.path.join(td, "nah.jpg"), rng, balken)
    return KS, os.path.join(td, "nah.jpg")


def main():
    td = tempfile.mkdtemp(prefix="test_normteil_", dir="/media/oem/rcdaten/tmp" if os.path.isdir("/media/oem/rcdaten/tmp") else None)
    try:
        still = lambda *a, **k: None
        da = os.path.join(td, "a"); os.makedirs(da); KS, nah = aufbau(da, 1.0, 7); E, _ = NM.messen(KS, da, [nah], log=still)
        pruef(E.get("gueltig") and E["norm_mm"] == 600.0 and abs(E["k"] - 1) < 0.01 and E["urteil"] == "vereinbar" and E["klasse_eindeutig"],
              f"A Rahmen richtig: {E.get('kameras')} Kameras, Rot {E.get('d_rot_m')} m, Klasse {E.get('norm_mm')}, k {E.get('k')} +- {E.get('k_unsicherheit')}, {E.get('urteil')}")
        v = (E.get("nahfotos") or [{}])[0].get("verhaeltnis", 0)
        pruef(abs(v / (600 / 576.0) - 1) < 0.005, f"C Platte/Rot am Nahfoto {v:.4f} (Soll {600 / 576.0:.4f})")
        db = os.path.join(td, "b"); os.makedirs(db); KS, nah = aufbau(db, 1.04, 7); E2, _ = NM.messen(KS, db, [nah], log=still)
        pruef(E2.get("gueltig") and E2["norm_mm"] == 600.0 and abs(E2["k"] - 1 / 1.04) < 0.01 and E2["urteil"] == "modell_zu_gross",
              f"B ROTE PROBE Rahmen 4 % zu gross: k {E2.get('k')} +- {E2.get('k_unsicherheit')} (Soll {1 / 1.04:.4f}), {E2.get('urteil')}")
        dd = os.path.join(td, "d"); os.makedirs(dd); KS, nah = aufbau(dd, 1.0, 3); E3, _ = NM.messen(KS, dd, [nah], log=still)
        pruef(not E3.get("gueltig"), f"D nur 3 Kameras -> kein Urteil ({E3.get('grund')})")
        E4, _ = NM.messen(aufbau(da, 1.0, 7)[0], da, [], log=still)
        pruef(E4.get("gueltig") and "ANNAHME" in str(E4.get("verhaeltnis_quelle")), f"E ohne Nahfoto: {E4.get('verhaeltnis_quelle')}, k {E4.get('k')}")
        df = os.path.join(td, "f"); os.makedirs(df); KS, nah = aufbau(df, 1.0, 7, balken=0.52); E5, _ = NM.messen(KS, df, [nah], log=still)
        pruef(E5.get("gueltig") and abs(E5["k"] - 1) < 0.01 and E5["urteil"] == "vereinbar",
              f"F ROTE PROBE Halb-Ellipse (Balken teilt das Rot): k {E5.get('k')} +- {E5.get('k_unsicherheit')}, {E5.get('urteil')} {E5.get('grund', '')}")
        dg = os.path.join(td, "g"); os.makedirs(dg); KS, nah = aufbau(dg, 1.0, 7, serien=1); E6, _ = NM.messen(KS, dg, [nah], log=still)
        pruef(not E6.get("gueltig") and "Aufnahmeserie" in str(E6.get("grund")), f"G nur 1 Aufnahmeserie -> kein Urteil ({E6.get('grund')})")
    finally:
        shutil.rmtree(td, ignore_errors=True)
    print(f"test_normteil_massstab: {FEHLER} Fehler"); return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
