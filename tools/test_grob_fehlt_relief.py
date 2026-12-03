#!/usr/bin/env python3
"""test_grob_fehlt_relief.py - 'fehlt' nur, wo das Modell eine messbare GROBKANTE erzeugen kann (03.12.2026, Kombi-Pod-Befund).
Befund: Pruefsatz Kombi-Pod (Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md "Uhr fehlt am richtigen Modell"): V3 = Ziel bekam
'fehlt' an uhr_f01 / uhr_f01_3 (Kombi), uhr_f00 (Runde 12) und ortsteine_f03 (beide). Ursache-Klasse: die grobe Modellkantenkarte
(foto_diff.normalenkanten: Knick > 25 Grad ueber 2 Arbeitspixel oder Tiefensprung > 0,25 m, Glaettung wie die Fotokanten) zeichnet FLACHES
RELIEF (Ziffern, Zeiger, Ortsteine, wenige cm) nicht - recall grob ist dort auch am richtigen Modell ~0, das Ausreisser-'fehlt' urteilt ueber
die Kantenschwelle, nicht ueber das Modell (Uhr f01_3 Foto commons_orig2__190: mk_px 59 gegen fk_px 6628, Feinkanten des Modells 6050 px).
Fix (tools/rueckprojektion.py grob_faehigkeit/ausreisser): grobes 'fehlt' nur bei Median mk_px/mkf_px >= GROB_FEIN_MIN, sonst urteilt die
Feinmessung (1 - recall_f, Ausreisser unter den Feinwerten) oder 'kein Urteil' mit Grund.
SYNTHETIK (CPU, < 5 s, ohne Foto): Wand 20 m frontal, 2 cm/px. Zonen: 7 Kaesten 0,6 m vor der Wand (sichtbare Seitenflaeche) + eine Uhr
(Scheibe 2 cm, 12 Ziffern + Zeiger 4 cm vor der Scheibe, Seitenstreifen 1 px). Modellkanten mit den ECHTEN Funktionen (normalenkanten,
teil_fotoform.feinkanten_modell), Fotokanten = Umrisse der WAHREN Geometrie (+-1 px Versatz je Foto), Bewertung wie teil_fotoform.
  P  Physik: Uhr grob_fein < GROB_FEIN_MIN <= alle Kaesten (die Grobkarte sieht Kaesten, nicht das Relief).
  A  richtiges Modell: KEIN 'fehlt' an der Uhr (vorher ROT: grobes recall ~0 = Ausreisser).
  B  Gegenprobe Modell ohne Ziffern (Foto mit Ziffern): Uhr bleibt 'fehlt' (Feinmessung sieht die fehlenden Ziffern).
  C  alter Bericht ohne Feinfelder: Verhalten wie bisher (grob_faehig None, grobes 'fehlt').
Python: tools/py tools/test_grob_fehlt_relief.py   (rc 0 = gruen)"""
import os, sys, math
import numpy as np, cv2
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import rueckprojektion as RP, foto_diff as FD, teil_fotoform as TF

N = 240; Z = 20.0; M_PX = 0.02            # Bild N x N, Wand in 20 m, 2 cm je Pixel
TOL_G = 0.14 / M_PX                        # Grob-Toleranz 0,14 m (test_feinmass Grob-Analog)
R_ = min(1.0, 2.0 / (0.18 / M_PX))         # Arbeitsaufloesung wie foto_diff: glaett_px 2 / (Glaettung 0,18 m in px)
F = []
GFM = getattr(RP, "GROB_FEIN_MIN", 1.0)   # Rotprobe mit altem rueckprojektion.py: Bezugswert 1,0


def pruef(bed, text):
    print(("    ok " if bed else "    FEHLER ") + text)
    if not bed: F.append(text)


class Szene:
    """Hoehe (m vor der Wand) + Flaechennummer + Flaechennormalen; Seitenstreifen rechts/unten = schraeg gesehene Seitenflaeche."""
    def __init__(self):
        self.h = np.zeros((N, N), np.float32); self.fid = np.zeros((N, N), np.int64); self.fn = [np.array([0, 0, -1.0])]

    def kasten(self, y0, y1, x0, x1, hoehe, seite_px):
        k = len(self.fn); self.fn += [np.array([0, 0, -1.0]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0])]
        self.h[y0:y1, x0:x1] = hoehe; self.fid[y0:y1, x0:x1] = k
        self.h[y0:y1, x1:x1 + seite_px] = hoehe / 2; self.fid[y0:y1, x1:x1 + seite_px] = k + 1    # Seitenflaeche (rechts)
        self.h[y1:y1 + seite_px, x0:x1 + seite_px] = hoehe / 2; self.fid[y1:y1 + seite_px, x0:x1 + seite_px] = k + 2

    def karten(self):
        d = (Z - self.h).astype(np.float32); fn = np.asarray(self.fn, np.float32)
        return d, self.fid, fn, fn[self.fid]


def uhr(ziffern=True):
    S = Szene(); c = N // 2; yy, xx = np.mgrid[:N, :N]; r = np.hypot(yy - c, xx - c)
    S.fn += [np.array([0, 0, -1.0]), np.array([0.7, 0.7, 0.14])]
    S.h[r <= 60] = 0.12; S.fid[r <= 60] = 1                                                            # Scheibe r 1,2 m, 12 cm vor der Wand
    rand = (r > 60) & (r <= 64) & (yy + xx > 2 * c); S.h[rand] = 0.06; S.fid[rand] = 2                   # schraeg gesehener Scheibenrand (unten rechts)
    if ziffern:
        for i in range(12):
            a = 2 * math.pi * i / 12; y, x = int(c + 47 * math.sin(a)), int(c + 47 * math.cos(a))
            S.kasten(y - 6, y + 6, x - 3, x + 3, 0.06, 1)                                              # Ziffer 0,12 x 0,24 m, 4 cm vor der Scheibe
        S.kasten(c - 40, c, c - 2, c + 2, 0.06, 1); S.kasten(c - 2, c + 2, c, c + 30, 0.06, 1)          # Zeiger
    return S


def kasten(i):
    S = Szene(); b, hh = 30 + 6 * i, 24 + 4 * i; S.kasten(N // 2 - hh, N // 2 + hh, N // 2 - b, N // 2 + b, 0.6, 17)   # 0,6 m vor der Wand: Seite tan 30 Grad = 17 px
    return S


def modellkanten(S):
    d, fid, fn, nrm = S.karten()
    mk = FD.normalenkanten(nrm, d, R_, N, N, glatt=1.0)                                                # Grobkarte wie foto_diff (modell_glatt 1)
    mkf = TF.feinkanten_modell(d, fid, fn)
    return mk, mkf, (S.h > 0)


def eintraege(modell, wahr, n=6, saat=0):
    """Teil-Foto-Eintraege wie teil_fotoform: Fotokanten = Umrisse der WAHREN Geometrie, je Foto um (dx, dy) in {-1, 0, 1} px versetzt, + Textur."""
    mk, mkf, teil = modellkanten(modell); _, fw, _ = modellkanten(wahr)
    ms = cv2.dilate(teil.astype(np.uint8) | modellkanten(wahr)[2].astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    out = {}; rng = np.random.default_rng(saat)
    for i in range(n):
        dx, dy = (i % 3) - 1, ((i // 3) % 3) - 1
        tex = np.zeros((N, N), np.uint8)                                                               # Steinfugen/Textur: kurze Striche, Dichte je Foto verschieden
        for _ in range(int(rng.integers(5, 40))):
            y, x = rng.integers(0, N, 2); a = rng.uniform(0, np.pi); L = rng.integers(5, 25)
            cv2.line(tex, (int(x), int(y)), (int(x + L * np.cos(a)), int(y + L * np.sin(a))), 1, 1)
        weg = np.zeros((N, N), bool)                                                                   # Licht: Teile der wahren Kanten fehlen im Foto (0-30 %)
        for _ in range(int(rng.integers(0, 4))):
            y, x = rng.integers(0, N - 40, 2); weg[y:y + 40, x:x + 40] = True
        fk = ((np.roll(np.roll(fw, dy, 0), dx, 1) & ~weg) | (tex > 0)) & ms; mk_t = mk & ms; mf_t = mkf & ms
        dtf = cv2.distanceTransform((~fk).astype(np.uint8), cv2.DIST_L2, 5); dtm = cv2.distanceTransform((~mk_t).astype(np.uint8), cv2.DIST_L2, 5)
        e = dict(praez=round(float((dtf[mk_t] <= TOL_G).mean()), 3) if mk_t.any() else 0.0, recall=round(float((dtm[fk] <= TOL_G).mean()), 3),
                 mk_px=int(mk_t.sum()), fk_px=int(fk.sum()), sicht_px=int(ms.sum()),
                 blick=[round(math.cos(math.radians(60 * i)), 3), round(math.sin(math.radians(60 * i)), 3), 0.2], groesse=dict(px_je_m=50.0, schaerfe=50.0, d_m=None, n=0))
        if mf_t.sum() >= 50 and fk.sum() >= 50:
            pf, rf = TF.fein_bewerten(mf_t, fk, TF.FEIN_TOL_M / M_PX)
            e.update(praez_f=round(pf, 3), recall_f=round(rf, 3), mkf_px=int(mf_t.sum()), fkf_px=int(fk.sum()))
        out[f"f{i}"] = e
    return out


def urteil(teile):
    return RP.bauteile(teile, null=None)


def main():
    K = {f"kasten_{i}": eintraege(kasten(i), kasten(i), saat=i) for i in range(7)}
    richtig = dict(K, uhr=eintraege(uhr(True), uhr(True), saat=99))
    ohne = dict(K, uhr=eintraege(uhr(False), uhr(True), saat=99))
    U = urteil(richtig)
    gk = {z: round(float(np.median([e["mk_px"] / e["mkf_px"] for e in je.values() if e.get("mkf_px")])), 3) for z, je in sorted(richtig.items())}   # Physik, ohne RP
    print("  Median mk_px/mkf_px:", gk, "| Uhr recall grob", [richtig["uhr"][f]["recall"] for f in sorted(richtig["uhr"])])
    kmin = min(gk[z] for z in gk if z.startswith("kasten"))
    pruef(gk["uhr"] < GFM <= kmin, f"P  Uhr mk/mkf {gk['uhr']} < {GFM} <= Kaesten (min {kmin})")
    pruef(U["uhr"].get("grob_fein") == gk["uhr"], f"P2 rueckprojektion rechnet dasselbe Verhaeltnis (grob_fein {U['uhr'].get('grob_fein')})")
    pruef("fehlt" not in U["uhr"]["befunde"], f"A  richtiges Modell, flaches Relief: kein 'fehlt' an der Uhr ({U['uhr']['befunde']}, grob fehlt {U['uhr'].get('fehlt')}, "
          f"fein {U['uhr'].get('fehlt_fein')}, Grund: {U['uhr'].get('fehlt_grob_kein_urteil')})")
    pruef(not any(U[z]["befunde"] for z in U), f"A2 richtiges Modell: keine Befunde ({ {z: U[z]['befunde'] for z in U if U[z]['befunde']} })")
    U2 = urteil(ohne)
    pruef("fehlt" in U2["uhr"]["befunde"], f"B  Modell ohne Ziffern: Uhr 'fehlt' ({U2['uhr']['befunde']}, fein {U2['uhr'].get('fehlt_fein')} Schwelle {U2['uhr'].get('fehlt_fein_schwelle')})")
    alt = {z: {f: {k: v for k, v in e.items() if k not in ("praez_f", "recall_f", "mkf_px", "fkf_px")} for f, e in je.items()} for z, je in richtig.items()}
    U3 = urteil(alt)
    pruef(U3["uhr"].get("grob_faehig") is None and "fehlt" in U3["uhr"]["befunde"],
          f"C  alter Bericht ohne Feinfelder: wie bisher (grob_faehig {U3['uhr'].get('grob_faehig')}, {U3['uhr']['befunde']})")
    print("ERGEBNIS:", "OK" if not F else f"FEHLER {len(F)}: " + "; ".join(F)); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
