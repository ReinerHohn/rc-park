#!/usr/bin/env python3
"""test_kanten_abgleich_richtung.py - Probe fuer tools/kanten_abgleich_richtung.py (S04f 11.12.2026, Brunnen Ort 8, Trennschaerfe < 0,5).
Synthetisch, ohne GPU/Rendern (torch auf CPU), ~2 s.
  R1 ORIENTIERUNG STATT BETRAG: gleicher Fleck mit anderem Kontrast/Helligkeit/Gamma -> Orientierungskorrelation (OC) >= 0,8
  R2 ZUFALL NAHE 0: zwei unabhaengige Zufallstexturen (dichte, nicht wiederholbare Textur) -> |OC| < 0,2 (Zufallsniveau haengt NICHT an der Kantendichte)
  R3 STRUKTUR UEBER TEXTUR: gemeinsame (unscharfe) Kante + je Foto neue dichte Textur -> OC >= OC(zwei Texturen ohne Kante) + 0,2
  R4 FLACHER FLECK: Rauschen ohne Gradient ueber der Rauschschwelle -> OC = nan (nicht messbar, kein stiller Wert 0)
  K1 LANGE KONTUREN: lange Linie + dichte kurze Sprenkel -> Linie bleibt (>= 90 % ihrer Pixel), Sprenkel fallen (<= 10 % ihrer Pixel)
  U1 URTEIL LAUT: Trennschaerfe < ANTEIL_MIN -> urteil 'nicht_messbar' mit Zahlen; >= -> 'messbar'; ohne Punkte -> 'nicht_messbar' (grund punkte)
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_kanten_abgleich_richtung.py
"""
import sys, os, math
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
F = []


def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def main():
    import kanten_abgleich_richtung as KR
    import torch
    rng = np.random.default_rng(3); S = 17

    def textur(seed, n=60):
        r = np.random.default_rng(seed); g = np.full((S + 2, S + 2), 120.0)
        for _ in range(n):
            x, y = r.integers(0, S + 2, 2); g[y, x] += r.normal(0, 60)
        return cv2.GaussianBlur(g, (0, 0), 0.8)

    def oc(a, b):
        return float(KR.orientierungs_korrelation(torch.tensor(a[None], dtype=torch.float32), torch.tensor(b[None], dtype=torch.float32))[0])

    a = textur(1); b = 255.0 * ((0.6 * a + 30.0) / 255.0) ** 1.4
    pruef(oc(a, b) >= 0.8, f"R1 gleicher Fleck, anderer Kontrast/Gamma: OC {oc(a, b):.2f} >= 0,8")
    z = [abs(oc(textur(10 + i), textur(100 + i))) for i in range(30)]
    pruef(float(np.median(z)) < 0.2, f"R2 zwei Zufallstexturen: |OC| Median {np.median(z):.3f} < 0,2")
    kante = np.zeros((S + 2, S + 2)); kante[:, (S + 2) // 2:] = 80.0; kante = cv2.GaussianBlur(kante, (0, 0), 1.5)
    mit = [oc(textur(200 + i) + kante, textur(300 + i) + kante) for i in range(30)]
    ohne = [oc(textur(200 + i), textur(300 + i)) for i in range(30)]
    pruef(np.nanmedian(mit) >= np.nanmedian(ohne) + 0.2, f"R3 gemeinsame Kante + je Foto neue Textur: OC Median {np.nanmedian(mit):.2f} >= ohne Kante {np.nanmedian(ohne):.2f} + 0,2")
    flach = 120.0 + rng.normal(0, 0.3, (S + 2, S + 2))
    v = oc(flach, textur(5))
    pruef(math.isnan(v), f"R4 flacher Fleck -> nan (nicht messbar), ist {v}")

    g = np.full((200, 200), 120, np.uint8)
    cv2.line(g, (20, 100), (180, 100), 30, 2)
    r = np.random.default_rng(7); spr = np.zeros((200, 200), bool)
    for _ in range(400):
        x, y = r.integers(5, 195, 2)
        if abs(y - 100) < 8: continue
        cv2.circle(g, (int(x), int(y)), 1, int(r.integers(180, 255)), -1); spr[max(0, y - 3):y + 4, max(0, x - 3):x + 4] = True
    lk = KR.lange_konturen(g, 24)
    linie = np.zeros_like(spr); linie[96:105, 22:178] = True
    kan = cv2.Canny(cv2.GaussianBlur(g, (0, 0), 1.0), 40, 120) > 0
    anteil_l = (lk & linie).sum() / max(1, (kan & linie).sum()); anteil_s = (lk & spr).sum() / max(1, (kan & spr).sum())
    pruef(anteil_l >= 0.9 and anteil_s <= 0.1, f"K1 lange Kontur bleibt {anteil_l:.2f} >= 0,9, Sprenkel {anteil_s:.2f} <= 0,1")

    D = np.round(np.arange(-30, 31) * 0.1, 3)
    r_ = np.zeros((10, len(D))); r_[:, D == -0.5] = 0.8; r_[:, D == 1.5] = 0.2
    u = KR.trennschaerfe(r_, D)
    pruef(u["urteil"] == "messbar" and u["trennschaerfe"] == 1.0, f"U1a klarer Gipfel -> messbar 1,0: {u}")
    r_[:, D == 1.5] = 0.7
    u = KR.trennschaerfe(r_, D)
    pruef(u["urteil"] == "nicht_messbar" and u["trennschaerfe"] == 0.0 and u.get("zufall") is not None, f"U1b Gipfel = Zufall -> nicht_messbar mit Zahlen: {u}")
    u = KR.trennschaerfe(np.zeros((0, len(D))), D)
    pruef(u["urteil"] == "nicht_messbar" and u.get("grund") == "punkte", f"U1c ohne Punkte -> nicht_messbar grund punkte: {u}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback; traceback.print_exc(); F.append(f"Ausnahme {type(e).__name__}: {e}")
    print("ERGEBNIS: " + ("gruen" if not F else f"ROT ({len(F)})"))
    sys.exit(1 if F else 0)
