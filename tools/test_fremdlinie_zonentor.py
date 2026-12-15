#!/usr/bin/env python3
"""test_fremdlinie_zonentor.py - FREMDE LINEARE KANTE im Zonen-/Aenderungs-Tor (15.12.2026, Plan P-D).

Anlass (gemessen): Zonen-Tor Durchfahrt-Decke z 7,33 meldete D4/D5 'schlechter' (3/0 und 4/0 Fotos). Die Fotokanten dort waren die Strassenbahn-Fahrleitung
VOR DEM GEPUTZTEN TORWEG (IMG_20261126_164029/164030_1, IMG_20261128_120813/120823); die alte Modelllinie lag zufaellig darauf. drahtmaske kannte Draehte nur
mit Himmel im Bild (Probe b) -> Klasse: fremde lineare Kante vor glatter Wand stimmt im Tor mit.
Synthetisches Foto 1200 x 1600: oben Balkenlage (dunkel, Saegezahn = Stufenkante), darunter Putzwand (glatt, Verlauf), links Quaderwand mit Fugen; zwei
Draehte (gerade + durchhaengend) NUR vor Putz und Quader, kein Himmel.
  1. drahtmaske(hintergrund='glatt'): Draehte vor Putz >= 60 % maskiert; Rot-Probe Saegezahn-Kante, Fugen < 0,5 %; Standard ('himmel') unveraendert 0 %.
  2. masken_vergleich: alte Modellkante = Draht vor Putz (a.bad ohne Draht, n.bad mit Draht) -> schlechter_m 0 mit FREMDLINIE, > 0 ohne; fremd_px gezaehlt.
  3. Echter Rueckschritt (Saegezahn-Kante) bleibt schlechter.
Ausgabe 'OK ...' oder 'FEHLER ...' (rc 1)."""
import os, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drahtmaske as DM
import aenderung_foto_tor as AT

W, H = 1200, 1600; rng = np.random.default_rng(3)


def szene():
    b = np.zeros((H, W, 3), np.uint8)
    putz = (np.linspace(205, 175, H)[:, None] * np.ones((1, W)))                           # Putz mit Lichtverlauf
    b[:] = np.clip(putz[..., None] + rng.normal(0, 2.5, (H, W, 1)), 0, 255).astype(np.uint8)
    saeg = np.zeros((H, W), bool)                                                         # Balkenlage oben: Balkenkoepfe (Saegezahn)
    b[:300] = (40, 45, 55)
    for x in range(0, W, 120):
        b[300:360, x:x + 60] = (40, 45, 55)
    g = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY); e = cv2.Canny(g, 50, 150) > 0; saeg[250:420] = e[250:420]
    fugen = np.zeros((H, W), bool)                                                         # Quaderwand links unten mit Fugen
    b[900:, :350] = (110, 120, 140)
    for y in range(900, H, 45):
        x = int(rng.integers(-40, 0))
        while x < 350:
            L = int(rng.integers(60, 110)); b[y:y + 45, max(x, 0):min(x + L, 350)] = rng.integers(95, 150, 3); x += L
            if x < 348: cv2.line(b, (x, y), (x, y + 44), (60, 60, 70), 2)
        cv2.line(b, (0, y), (349, y), (60, 60, 70), 2)
    g = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY); fugen[902:, 2:340] = g[902:, 2:340] < 80
    dr = np.zeros((H, W), np.uint8)                                                        # zwei Draehte, nur vor Putz/Quader
    cv2.line(b, (0, 700), (W - 1, 520), (35, 35, 40), 3); cv2.line(dr, (0, 700), (W - 1, 520), 1, 3)
    xs = np.arange(0, W); ys = (820 + 0.25 * xs + 0.0002 * (xs - 600.0) ** 2).astype(int)
    pts = np.stack([xs, ys], 1).reshape(-1, 1, 2).astype(np.int32); cv2.polylines(b, [pts], False, (35, 35, 40), 2); cv2.polylines(dr, [pts], False, 1, 2)
    return b, dr > 0, saeg, fugen


def masken(bad):
    hit = np.ones((H, W), bool); dep = np.full((H, W), 10.0, np.float32)
    return dict(hit=hit, dep=dep, bad=bad, me=np.zeros((H, W), bool), R=np.eye(3), t=np.zeros(3), P0=dict(W=W, H=H, f=1000.0, cx=W / 2, cy=H / 2))


def main():
    fehler = []; b, dr, saeg, fugen = szene()
    m0 = DM.drahtmaske(b) > 0
    try: m = DM.drahtmaske(b, hintergrund="glatt") > 0
    except TypeError as e: print(f"FEHLER drahtmaske kennt hintergrund='glatt' nicht ({e})"); return 1
    weg = cv2.dilate(dr.astype(np.uint8), np.ones((31, 31), np.uint8)) > 0
    vd = m[dr].mean(); print(f"Draehte vor Putz/Quader: glatt {vd:.0%}, Standard {m0[dr].mean():.0%}")
    if vd < 0.60: fehler.append(f"Draehte nur {vd:.0%} maskiert (>= 60 %)")
    if m0[dr].mean() > 0.05: fehler.append("Standard-Drahtmaske (Himmel) hat sich geaendert")
    for n, r in (("saegezahn", saeg), ("fugen", fugen)):
        a = m[r & ~weg].mean(); print(f"Rot-Probe {n}: {a:.2%}")
        if a > 0.005: fehler.append(f"Rot-Probe {n}: {a:.2%} maskiert (> 0,5 %)")
    # 2. Tor: alte Modellkante lag auf dem Draht (alt erklaert ihn), neue nicht -> Draht-Pixel 'schlechter' ohne Fremdlinie
    putz = np.ones((H, W), bool); putz[:430] = False; putz[880:, :370] = False                   # vor Quadern bleibt ein Draht bewusst unerkannt (Rot-Probe Fugen)
    a = masken(np.zeros((H, W), bool)); n = masken(dr & putz)
    n["dep"][450:1000] = 12.0                                                              # Modell dort geaendert (Decke/Wand verschoben)
    AT._FREMD_CACHE.clear(); AT.FREMDLINIE = False
    r_alt, _ = AT.masken_vergleich("t1", a, n, np.zeros(3), mit_bild=False, foto=b)
    AT._FREMD_CACHE.clear(); AT.FREMDLINIE = True
    r_neu, _ = AT.masken_vergleich("t1", a, n, np.zeros(3), mit_bild=False, foto=b)
    print(f"Tor Draht: schlechter_m ohne {r_alt.get('schlechter_m')} / mit Fremdlinie {r_neu.get('schlechter_m')}, fremd_px {r_neu.get('fremd_px')}")
    if not r_alt.get("schlechter_m"): fehler.append("Attrappe falsch: ohne Fremdlinie kein 'schlechter'")
    if (r_neu.get("schlechter_m") or 0) > 0.1 * (r_alt.get("schlechter_m") or 1): fehler.append(f"Draht zaehlt noch schlechter ({r_neu.get('schlechter_m')} m)")
    if not r_neu.get("fremd_px"): fehler.append("fremd_px nicht gezaehlt")
    # 3. echter Rueckschritt an der Saegezahn-Stufenkante bleibt
    n2 = masken(saeg.copy()); n2["dep"][200:450] = 12.0; AT._FREMD_CACHE.clear()
    r3, _ = AT.masken_vergleich("t2", masken(np.zeros((H, W), bool)), n2, np.zeros(3), mit_bild=False, foto=b)
    print(f"Tor Saegezahn: schlechter_m {r3.get('schlechter_m')}")
    if not r3.get("schlechter_m"): fehler.append("echte Stufenkante (Saegezahn) zaehlt nicht mehr schlechter")
    if fehler: print("FEHLER " + " | ".join(fehler)); return 1
    print("OK Fremdlinie: Draht vor glatter Wand maskiert und im Tor neutral, Saegezahn/Fugen frei, echter Rueckschritt bleibt"); return 0


if __name__ == "__main__":
    sys.exit(main())
