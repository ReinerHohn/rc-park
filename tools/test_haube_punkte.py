#!/usr/bin/env python3
"""test_haube_punkte.py - synthetischer Test (< 5 s) fuer drehprofil_punkte.punkte_haube (29.11.2026, Tuermchenhaube aus einseitigen Silhouetten).
Wahre Haube (geschweift, 12-Eck, Kugel) -> je Kamera die Silhouette (drehkoerper_aus_fotos.silhouette_vorhersage), je Foto nur EINE Seite messbar (andere +-inf,
wie vor der Turmwand). Erwartet: Profil nahe der Wahrheit (Fussradius, Hals, Schweifung geschweift b > 1), Kugel gefunden, Kegel-Gegenprobe bleibt 'kegel'.
4./5. (12.12.2026, FLECK_ZU_GESTALT Punkt 7) DREHKOERPER AN DER WAND: Halbkegel an einer Wand durch die Achse - die Wandseite hat nie eine Silhouette gegen
Himmel -> Block 'seiten' meldet die ungemessenen Sektoren laut ("DREHKOERPER SEITE UNGEMESSEN"), statt sie stumm rund zu ergaenzen; rundum gesehene
Haube -> 'rund gemessen'.
Aufruf: python3 tools/test_haube_punkte.py   rc 0 = ok."""
import sys, os, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drehprofil_punkte as DP
from drehkoerper_aus_fotos import silhouette_vorhersage, querschnitt_einheit

F = []
def pruef(b, t):
    print(("    ok " if b else "    FEHLER ") + t)
    if not b: F.append(t)


def fotos(A, zs_w, rs_w, n=None, ph=0.0, kugel=None, seed=0):
    rng = np.random.default_rng(seed); out = []; zg = np.round(np.arange(10.5, 16.0, 0.05), 3)
    for k, az in enumerate(np.arange(-150, 160, 45.0)):
        d = rng.uniform(12, 25); h = rng.uniform(1.5, 6.0); C = np.array([A[0] + d * math.cos(math.radians(az)), A[1] + d * math.sin(math.radians(az)), h])
        B = dict(nr=f"f{k}", C=C.tolist(), az=float(az), A0=np.asarray(A, float), zg=zg, ppm=100.0)
        l, r = silhouette_vorhersage(B, A, zs_w, rs_w, querschnitt_einheit(n, ph, m=48))
        if kugel:
            kz = np.arange(kugel[0] - kugel[1], kugel[0] + kugel[1] + 1e-9, 0.01); kr = np.sqrt(np.maximum(0, kugel[1] ** 2 - (kz - kugel[0]) ** 2))
            lk, rk = silhouette_vorhersage(B, A, kz, kr, querschnitt_einheit(None, 0.0, m=48)); l = np.fmin(l, lk); r = np.fmax(r, rk)
        if k % 2: l = np.where(np.isfinite(l), -np.inf, l)                    # vor der Turmwand: nur eine Seite gegen Himmel
        else: r = np.where(np.isfinite(r), np.inf, r)
        B["l"], B["r"] = l, r; out.append(B)
    return out


def main():
    A = np.array([1.5, 22.8])
    # 1. geschweifte Haube (b 2,0), 12-Eck, Kugel ueber einer Einschnuerung
    P = dict(fuss=(12.0, 1.8), hals=(14.0, 0.06), form=(1.0, 2.0)); zs, rs = DP.haube_profil_punkte(P, dz=0.02)
    zs = np.r_[10.5, zs]; rs = np.r_[1.6, rs]                                   # Schaft darunter
    B = fotos(A, zs, rs, n=12, ph=0.0, kugel=(14.7, 0.16))
    E = DP.punkte_haube(B, A, 12.0, 1.8, r_schaft=1.6)
    pruef(E["gueltig"], f"1a. Haube gueltig ({E.get('grund')})")
    if E["gueltig"]:
        p = E["punkte"]
        pruef(abs(p["fuss_r"]["wert"] - 1.8) < 0.12, f"1b. Fussradius {p['fuss_r']['wert']} ~ 1,8 ({p['fuss_r']['n']} Fotos)")
        zz = np.arange(12.1, 13.9, 0.2); rf_ = np.interp(zz, [q[0] for q in E["profil"]], [q[1] for q in E["profil"]]); rw_ = np.interp(zz, zs, rs)
        pruef(float(np.max(np.abs(rf_ - rw_))) < 0.12, f"1c. Profil r(z) 12,1..13,9 weicht hoechstens {float(np.max(np.abs(rf_ - rw_))):.3f} m ab (< 0,12; Hals z {p['hals_z']['wert']})")
        pruef(E["familie"] == "geschweift", f"1d. geschweift erkannt ({E['familie']}: r halbe Hoehe {E['r_halbe_hoehe']} gegen Gerade {E['r_gerade']}; a {p['form_a']['wert']}, b {p['form_b']['wert']})")
        ku = [a for a in E["aufsatz"] if a["art"] == "kugel"]
        pruef(bool(ku) and abs(ku[0]["z"] - 14.7) < 0.15, f"1e. Kugel gefunden ({ku})")
        pruef(E["querschnitt"]["art"] in ("rund", "n-eck"), f"1f. Querschnitt gewaehlt per t-Test: {E['querschnitt'].get('art')} n {E['querschnitt'].get('n')} t {E['querschnitt'].get('t')}")
        pruef(all(p[k]["n"] >= 3 for k in ("fuss_r", "hals_z", "form_b")), "1g. jeder Punkt aus >= 3 Fotos")
    # 2. Gegenprobe gerader Kegel ohne Kugel -> Schweifung b ~ 1, keine Kugel
    P2 = dict(fuss=(12.0, 1.8), hals=(14.1, 0.0), form=(1.0, 1.0)); zs2, rs2 = DP.haube_profil_punkte(P2, dz=0.02)
    E2 = DP.punkte_haube(fotos(A, np.r_[10.5, zs2], np.r_[1.6, rs2], seed=1), A, 12.0, 1.8, r_schaft=1.6)
    pruef(E2["gueltig"] and E2.get("familie") == "kegel" and not [a for a in E2["aufsatz"] if a["art"] == "kugel"],
          f"2. Kegel bleibt Kegel ohne erfundene Kugel ({E2.get('familie')}, aufsatz {E2.get('aufsatz')})")
    # 3. zu wenig Fotos -> ungueltig mit Grund (nie erfinden)
    E3 = DP.punkte_haube(B[:2], A, 12.0, 1.8)
    pruef(not E3["gueltig"] and E3.get("grund"), f"3. 2 Fotos -> kein Mass ({E3.get('grund')})")
    # 4. Halbkegel an der Wand (Wand = Ebene durch die Achse, Normale +x; Koerper nur auf Azimut -90..90). Kameras nur vor der Wand. Eine Silhouettenseite misst
    #    die Koerperseite az -+ 90 Grad (rechts/links); liegt sie hinter der Wandebene, ist der Umriss die Wandanschlusskante vor der Wand -> +-inf.
    def satz(azs, wand):
        rng = np.random.default_rng(3); out = []; zg = np.round(np.arange(10.5, 16.0, 0.05), 3)
        for k, az in enumerate(azs):
            d = rng.uniform(12, 25); h = rng.uniform(1.5, 6.0); C = np.array([A[0] + d * math.cos(math.radians(az)), A[1] + d * math.sin(math.radians(az)), h])
            Bk = dict(nr=f"w{k}", C=C.tolist(), az=float(az), A0=np.asarray(A, float), zg=zg, ppm=100.0)
            l, r = silhouette_vorhersage(Bk, A, np.r_[10.5, zs2], np.r_[1.6, rs2], querschnitt_einheit(None, 0.0, m=48))
            vorn = lambda phi: abs((phi + 180.0) % 360.0 - 180.0) <= 90.0
            if wand and not vorn(az - 90.0): r = np.where(np.isfinite(r), np.inf, r)
            if wand and not vorn(az + 90.0): l = np.where(np.isfinite(l), -np.inf, l)
            Bk["l"], Bk["r"] = l, r; out.append(Bk)
        return out
    E4 = DP.punkte_haube(satz((-75.0, -50.0, -25.0, 0.0, 25.0, 50.0, 75.0), True), A, 12.0, 1.8, r_schaft=1.6); S4 = E4.get("seiten") or {}
    ung = S4.get("ungemessen") or []
    pruef(S4.get("status") == "DREHKOERPER SEITE UNGEMESSEN" and bool(ung) and all(abs(((s + 22.5) + 180.0) % 360.0 - 180.0) > 90.0 for s in ung),
          f"4. Halbkegel an Wand: Wandseite laut ungemessen ({S4.get('status')}, ungemessen {ung}, gemessen {S4.get('gemessen')})")
    E5 = DP.punkte_haube(satz(np.arange(0.0, 360.0, 45.0) + 10.0, False), A, 12.0, 1.8, r_schaft=1.6); S5 = E5.get("seiten") or {}
    pruef(S5.get("status") == "rund gemessen" and not S5.get("ungemessen") and E5["gueltig"] == E2["gueltig"],
          f"5. frei stehende, rundum gesehene Haube: alle Seiten gemessen ({S5.get('status')}, ungemessen {S5.get('ungemessen')}, gueltig {E5['gueltig']})")
    print("ERGEBNIS:", "OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
