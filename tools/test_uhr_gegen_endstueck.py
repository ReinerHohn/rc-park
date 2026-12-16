#!/usr/bin/env python3
"""test_uhr_gegen_endstueck.py - UMRISS DES MINUTEN-GEGENARMS (Endstueck) aus Rohfoto-Orthos (17.12.2026 P-N, eigener Vergleich Foto/Modell Nord-Uhr f00,
Bild /media/oem/rcdaten/tmp/p_n_zwei_zeiger/uhr_f00_foto_alt_neu.jpg: im Foto traegt der Minutenzeiger am Gegenende ein Endstueck (verbreitert sich zum Ende,
Schwalbenschwanz), das Modell baute einen Stab konstanter Breite bis gegen_r). Klasse: Armbreite nur als EIN Median je Arm gemessen, Umriss entlang des Arms nie.
Synthetisch, CPU, < 60 s, generisch (keine Uhr-Kennung). Szene aus test_uhr_zwei_zeiger (8 Rohfoto-Orthos der Nabenebene), dazu Endstueck + Innenring, der
im Ortho der Nabenebene um +h_nabe g verschoben liegt.
  M1 arm_profil/arm_ende/arm_umriss_entscheiden: Stab 0,065 m, ab s 1,15 linear bis 0,18 m bei s 1,55 (Ende, Kerbe 0,03 m) -> Breite bei s 0,8 0,065 +- 0,015,
     bei s 1,45 0,151 +- 0,03, Verbreiterung ab 1,15..1,35, Ende 1,55 +- 0,03 (>= 3 Fotos gesehen), Kerbe < d_min.
  M2 Foto mit falsch herum gelegtem Arm (Stab so breit wie der Pfeilarm) wird verworfen; Ende hinter Maske ('?') zaehlt nicht; < 3 Fotos -> kein Profil.
  B1 Bau zifferblatt_vektor_flaeche(teil='minute'): Punkt s 1,45 / quer 0,06 m liegt IM Gegenarm (alt: Stab d_min -> ausserhalb); s 0,8 / quer 0,045 m
     ausserhalb (Stab bleibt d_min, Basis-Zweig nicht verschlechtert); Kerbe < d_min nicht gebaut (Druck); Minutenplatte EIN Stueck; jede Breite >= d_min.
  B2 Finder-Kapsel ueber dem Endstueck (Radius >= halbe gemessene Endbreite).
Rote Probe: --alt <ordner> (uhren_wandbild_alt.py / bauteile_alt.py / relief_einsatz_alt.py aus git show <basis>) muss ROT sein.
Aufruf: tools/py tools/test_uhr_gegen_endstueck.py. rc 0 = gruen.
"""
import os, sys
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.setdefault("SCALE", "87"); os.environ.setdefault("MINMM", "0.8")
import test_uhr_zwei_zeiger as TZ
UW, BT = TZ.UW, TZ.BT
from manifold3d import CrossSection

F = 0
D_MIN = 0.8 * 87 / 1000.0
S_B, S_E, B_E, KERBE, B_G = 1.15, 1.55, 0.18, 0.03, 0.065
_bild_alt = TZ.bild


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def bild(g, th, tm):
    """Szene aus test_uhr_zwei_zeiger + Endstueck am Gegenende (Minutenebene, -DH_M g) + Innenring (Blatt, um +H_N g verschoben, Ziffernzone dahinter hell/dunkel)."""
    B = _bild_alt(g, th, tm).astype(np.float32); PX, RI = TZ.PX, TZ.RI; halb = RI + 2 * D_MIN; N = B.shape[0]
    c = (np.arange(N) + 0.5) * PX - halb; X, Y = np.meshgrid(c, -c); g = np.asarray(g, float)
    em = np.array([np.cos(np.radians(tm)), np.sin(np.radians(tm))]); q = np.array([-em[1], em[0]]); om = -TZ.DH_M * g
    s = -((X - om[0]) * em[0] + (Y - om[1]) * em[1]); t = (X - om[0]) * q[0] + (Y - om[1]) * q[1]
    b = np.where(s <= S_B, B_G, B_G + (B_E - B_G) * (s - S_B) / (S_E - S_B))
    end = S_E - KERBE * (1 - np.abs(t) / (0.5 * B_E))                            # Schwalbenschwanz: Kerbe in der Mitte
    G = (s >= 0) & (s <= end) & (np.abs(t) <= 0.5 * b)
    cr = TZ.H_N * g; rr = np.hypot(X - cr[0], Y - cr[1])
    B = np.where(rr > RI, np.where(((np.degrees(np.arctan2(Y - cr[1], X - cr[0])) // 6) % 2 == 0) & (rr > RI + 0.1), 190, 70), B)   # Ziffernzone gestreift
    B = np.where((rr > RI) & (rr <= RI + 0.06), 210, B)
    B = np.where(G & (s > 0.3), 200, B)
    return cv2.GaussianBlur(B, (0, 0), 1.0).clip(0, 255).astype(np.uint8)


GS = [((-0.10, -0.41), 100, 20), ((-0.26, -0.76), 101, 330), ((-0.57, -1.45), 102, 200), ((-0.82, -3.0), 103, 45), ((0.30, -0.80), 104, 160),
      ((0.20, -2.50), 105, 250), ((-0.10, -1.60), 106, 10), ((0.45, -0.78), 107, 300),
      ((-0.30, -0.90), 108, 60), ((0.15, -1.20), 109, 80), ((-0.05, -0.60), 110, 100)]          # Gegenende nach unten: dort liegt der Ring weiter aussen (sichtbares Ende)


def messen():
    print("M1 Gegenarm-Umriss aus synthetischen Rohfotos")
    if not hasattr(UW, "arm_umriss_entscheiden"):
        pruef(False, "arm_profil/arm_umriss_entscheiden fehlen (alt: Gegenarm nur EIN Breiten-Median, kein Umriss, kein Endstueck)"); return None
    TZ.bild = bild; Fz, U, kams, bl = TZ.szene(GS); TZ.bild = _bild_alt
    V = TZ.V_syn(); roh = UW.zeiger_ebenen_aus_rohfotos(Fz, U, kams, bl, V, TZ.H_N); K = UW.zeiger_ebenen_entscheiden(roh, TZ.H_N)
    GU = K.get("gegen_umriss") or {}; P = {round(s, 2): b for s, b, _ in GU.get("profil") or []}
    def bei(s0): return min(P.items(), key=lambda kv: abs(kv[0] - s0))[1] if P else None
    b08, b145 = bei(0.8), bei(1.45)
    pruef(b08 is not None and abs(b08 - B_G) <= 0.015, f"Stab s 0,8: {b08} (Soll {B_G})")
    soll145 = B_G + (B_E - B_G) * (1.45 - S_B) / (S_E - S_B)
    pruef(b145 is not None and abs(b145 - soll145) <= 0.03, f"Endstueck s 1,45: {b145} (Soll {soll145:.3f})")
    pruef(GU.get("s_breit") is not None and 1.15 <= GU["s_breit"] <= 1.35, f"Verbreiterung ab s {GU.get('s_breit')} (Soll 1,15..1,35; b_stab {GU.get('b_stab')}, b_max {GU.get('b_max')})")
    pruef(GU.get("ende") is not None and abs(GU["ende"] - S_E) <= 0.03, f"Ende {GU.get('ende')} aus {GU.get('n_ende')} Fotos (Soll {S_E}; gesehen {GU.get('enden_gesehen')})")
    pruef(GU.get("kerbe") is None or GU["kerbe"] < D_MIN, f"Kerbe {GU.get('kerbe')} < d_min (nicht druckbar)")
    print("M2 Ausschluesse")
    gut = dict(profil=[dict(s=0.3 + 0.025 * i, art="arm", breite=0.06, mitte=True, kontrast=50.0) for i in range(30)] + [dict(s=1.05 + 0.025 * i, art="leer", breite=None, mitte=None, kontrast=3.0) for i in range(3)], ende=1.0625, ende_mitte=1.0625)
    falsch = dict(profil=[dict(e, breite=0.13) for e in gut["profil"]], ende=None, ende_mitte=None)
    E = UW.arm_umriss_entscheiden([("a", gut), ("b", gut), ("c", gut), ("d", falsch)], 0.06)
    pruef(E["verworfen"] == ["d"] and E["n_fotos"] == 3 and abs(E["profil"][5][1] - 0.06) < 1e-6, f"falsch herum (Stab 0,13 statt 0,06) verworfen: {E['verworfen']}")
    verdeckt = [dict(s=0.3 + 0.025 * i, art="arm", breite=0.06, mitte=True, kontrast=50.0) for i in range(5)] + [dict(s=0.425, art=None, breite=None, mitte=None, kontrast=None)] * 2
    pruef(UW.arm_ende(verdeckt) == (None, None), "Ende hinter Maske zaehlt nicht als gesehen")
    E2 = UW.arm_umriss_entscheiden([("a", gut), ("b", gut)], 0.06)
    pruef(not E2["profil"], f"nur 2 Fotos -> kein Profil ({len(E2['profil'])} Abschnitte)")
    return GU


def bauen(GU):
    print("B1 Bau: Gegenarm mit Endstueck (Minutenplatte)")
    V = TZ.V_syn(); Zg = V["zeiger"]
    V.update(band=dict(rand_aussen=0.08, rand_innen=0.06), ziffer=dict(b=0.08, s=0.08, wv=0.25, r0=1.75, r1=2.3))
    Zg.update(minute_b=0.13, minute_b_gegen=B_G, stunde_b=0.06)
    if GU and GU.get("profil"): Zg.update(gegen_profil=[[s, b] for s, b, _ in GU["profil"]], gegen_ende=GU.get("ende"), gegen_kerbe=GU.get("kerbe"))
    else: Zg.update(gegen_profil=[[0.3 + 0.025 * i, B_G if 0.3 + 0.025 * i <= S_B else B_G + (B_E - B_G) * (0.3 + 0.025 * i - S_B) / (S_E - S_B)] for i in range(50)], gegen_ende=S_E, gegen_kerbe=KERBE)
    Zg["gegen_r"] = 1.50
    G = BT.zifferblatt_vektor_flaeche(V, D_MIN, teil="minute"); mw = float(Zg["minute_w"])
    def pkt(s, t):
        a = np.radians(mw + 180); u = np.array([np.sin(a), np.cos(a)]); q = np.array([np.cos(a), -np.sin(a)]); p = s * u + t * q
        return CrossSection.square((0.004, 0.004)).translate((float(p[0]) - 0.002, float(p[1]) - 0.002))
    def drin(s, t): return (G ^ pkt(s, t)).area() > 1e-6
    pruef(drin(1.45, 0.06) and drin(1.45, -0.06), "Punkt s 1,45 / quer +-0,06 im Gegenarm (Endstueck gebaut; alt Stab d_min)")
    pruef(not drin(0.8, 0.045), "s 0,8 / quer 0,045 ausserhalb (Stab bleibt d_min = 0,07)")
    pruef(drin(0.8, 0.03), "s 0,8 / quer 0,03 im Stab (>= d_min)")
    pruef(drin(S_E - 0.01, 0.0), f"Kerbe {KERBE} < d_min nicht gebaut (Mitte am Ende gefuellt)")
    pruef(len(G.decompose()) == 1, f"Minutenplatte ein Stueck ({len(G.decompose())})")
    print("B2 Finder-Kapsel ueber dem Endstueck")
    K = BT.uhr_zeiger_kapseln(V, lambda x, y: (x, 0.0, y))
    a = np.radians(mw + 180); pe = 1.45 * np.array([np.sin(a), np.cos(a)])
    def abst(k):
        A_, B_ = np.array([k["a"][0], k["a"][2]]), np.array([k["b"][0], k["b"][2]]); d = B_ - A_; L = float(d @ d)
        tt = 0.0 if L < 1e-12 else float(np.clip((pe - A_) @ d / L, 0, 1)); return float(np.linalg.norm(A_ + tt * d - pe))
    ug = np.array([np.sin(a), np.cos(a)]); nur_gegen = lambda k: min(np.array([k["a"][0], k["a"][2]]) @ ug, np.array([k["b"][0], k["b"][2]]) @ ug) > 0.5
    pruef(any(abst(k) <= 1e-3 and k["r"] >= 0.07 and nur_gegen(k) for k in K),
          f"eigene Kapsel ueber dem Endstueck (Achse durch s 1,45, r >= 0,07, nur Gegenseite): {[k['r'] for k in K if abst(k) <= 1e-3 and nur_gegen(k)]}")


def main():
    GU = messen(); bauen(GU)
    print(f"{'ROTE PROBE (--alt): ' if '--alt' in sys.argv else ''}{F} Fehler"); sys.exit(1 if F else 0)


if __name__ == "__main__":
    main()
