#!/usr/bin/env python3
"""test_uhr_nabe_ziffern.py - fester synthetischer Test (16.12.2026, Planschritt P-N Teil 2), CPU, < 60 s.
Befund Uhr f00/f01: (1) Nabenstern nicht gebaut - Zackenzahl je Foto 5,7,11,11,11,0,12,5,11,11,0 (f00). Ursache (Klasse PARALLAXE, nicht Raster): der Stern
sitzt vor dem Zifferblatt auf der Zeigerachse; im Einzelfoto-Ortho (Ebene = Zifferblatt) liegt er 0,1..0,25 m neben der Scheibenmitte (alle Fotos von unten),
das Polarprofil lief aber um die Scheibenmitte. (2) Ziffern unregelmaessig: Strich/Abstand aus kleinsten Quadraten der Gesamtbreiten (f01 b 0,066 / s 0,100,
Foto 0,09 / 0,05), und der Baukasten weitete Luecken < d_min auf d_min (jede Ziffer breiter, Striche neben den Fotostrichen).
  1 Stern 8 Zacken, um (+0,05, +0,12) m versetzt, Zeiger darueber -> vektor_mass misst 8 Zacken (alt: falsche Zahl / 0).
  2 stern_entscheiden: >= 3 Fotos genau gleich UND Mehrheit; sonst kein Stern (ANNAHME); Phase 'fest' nur bei einiger Phase.
  3 Strich/Abstand aus Strichlaeufen: gebaute Uhr (b 0,09, s 0,08) + Querstrich vor 'I' -> b, s je +- 1 cm (alt: Ausgleich kippt).
  4 Baukasten: Abstand < d_min -> Teilung (b + s) bleibt, Luecke = d_min (alt: Teilung + 1,7 cm).
  5 Baukasten: Zacke mit gemessener Spitzenbreite ist nach der Druck-Oeffnung laenger als die spitze Zacke.
Rote Probe: --alt <ordner> laedt uhren_wandbild_alt.py / bauteile_alt.py aus <ordner> (git show <alt>:tools/... dorthin) - muss ROT sein.
"""
import os, sys, numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
if "--alt" in sys.argv:
    sys.path.insert(0, sys.argv[sys.argv.index("--alt") + 1]); import uhren_wandbild_alt as UW, bauteile_alt as BT
else:
    import uhren_wandbild as UW, bauteile as BT
import test_uhr_variante as TV
TV.UW, TV.BT = UW, BT                                                    # maske_von baut mit dem geprueften Baukasten (auch bei --alt)
from pfade import temp_ordner

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text); F += not ok


def gitter(N, px):
    g = (np.arange(N) + 0.5) * px - 0.5 * N * px; X, Y = np.meshgrid(g, -g); return X, Y, np.hypot(X, Y)


def strich_lokal(G, px, r0, r1):
    """Teilung/Luecke der Ziffern II/III/IIII auf der Querlinie in Bandmitte (eigene Messung, unabhaengig vom geprueften Modul)."""
    N = G.shape[0]; T_, L_ = [], []
    for n, k in ((2, 2), (3, 3), (4, 4)):
        psi = np.radians(30.0 * n); rh = np.array([np.sin(psi), np.cos(psi)]); th = np.array([np.cos(psi), -np.sin(psi)]); t = np.arange(-0.45, 0.45, 0.25 * px)
        P = 0.5 * (r0 + r1) * rh[None] + t[:, None] * th[None]
        qx = np.clip(np.round((P[:, 0] + 0.5 * N * px) / px - 0.5).astype(int), 0, N - 1); qy = np.clip(np.round((0.5 * N * px - P[:, 1]) / px - 0.5).astype(int), 0, N - 1)
        v = np.diff(np.r_[0, G[qy, qx].astype(np.int8), 0]); a = t[np.flatnonzero(v == 1)]; b = t[np.flatnonzero(v == -1) - 1]
        if len(a) != k: continue
        T_ += list(np.diff(0.5 * (a + b))); L_ += list(a[1:] - b[:-1])
    return dict(teilung=float(np.median(T_)), s=float(np.median(L_))) if T_ else None


def main():
    d = temp_ordner("test_uhr_nabe_ziffern_"); px = 0.01; dm = TV.D_MIN
    print("1 Nabenstern neben der Scheibenmitte (Parallaxe) + Zeiger")
    V = TV.soll_v(1, 340, 60); V["zeiger"].update(nabe_r=0.124, nabe_strahlen=8, nabe_r_strahl=0.28, nabe_phase=10.0, nabe_spitze_b=0.02)
    M, _ = TV.maske_von(V, px); N = M.shape[0]; X, Y, rr = gitter(N, px)
    ver = np.float32([[1, 0, 0.05 / px], [0, 1, -0.12 / px]]); innen = rr < 0.45                       # Stern (+ Zeigerstueck) um +0,05 / +0,12 m verschoben
    Ms = cv2.warpAffine((M & innen).astype(np.uint8), ver, (N, N), flags=cv2.INTER_NEAREST).astype(bool)
    Mp = (M & ~innen) | Ms | (M & innen & (rr > 0.3)); p = os.path.join(d, "stern.npz"); TV.npz_aus_maske(Mp, px, V["ra"], V["ri"], p, polys=[np.zeros((3, 2))])
    z = (UW.vektor_mass(p) or {}).get("zeiger") or {}
    pruef(z.get("nabe_strahlen") == 8, f"Zacken {z.get('nabe_strahlen')} (Soll 8), Sternmitte {z.get('nabe_mitte')} (Soll ~[0.05, 0.12])")
    print("2 stern_entscheiden")
    if not hasattr(UW, "stern_entscheiden"): pruef(False, "stern_entscheiden fehlt")
    else:
        S = lambda *ns: [dict(foto=i, n=n, r_spitze=0.27, phase=(5.0 + i) if n else None) for i, n in enumerate(ns)]
        k = UW.stern_entscheiden(S(8, 8, 8, 7, 5, 0), 0.124); pruef(k["wert"] == 8 and "fest" in k["phase_quelle"], f"8,8,8,7,5 -> {k['wert']} ({k.get('phase_quelle')})")
        k = UW.stern_entscheiden(S(8, 8, 7, 7, 5), 0.124); pruef(k["wert"] == 0 and "ANNAHME" in k["grund"], f"8,8,7,7,5 -> {k['wert']} (kein Stern)")
        k = UW.stern_entscheiden(S(6, 6, 6, 8, 8, 8, 5), 0.124); pruef(k["wert"] == 0, f"6,6,6,8,8,8,5 (Gleichstand, keine Mehrheit) -> {k['wert']}")
        k = UW.stern_entscheiden(S(8, 8), 0.124); pruef(k["wert"] == 0, f"nur 2 Fotos -> {k['wert']}")
        k = UW.stern_entscheiden([dict(foto=i, n=8, r_spitze=0.27, phase=ph) for i, ph in enumerate((1.0, 20.0, 40.0))], 0.124)
        pruef(k["wert"] == 8 and "ANNAHME" in k["phase_quelle"], f"Phase streut 1/20/40 Grad -> {k.get('phase_quelle')}")
    print("3 Strich und Abstand aus den Strichlaeufen")
    V = TV.soll_v(1, 340, 60); V["ziffer"].update(b=0.09, s=0.08, wv=0.26); M, _ = TV.maske_von(V, px); N = M.shape[0]; X, Y, rr = gitter(N, px)
    th = np.degrees(np.arctan2(X, Y)) % 360; ab = lambda a, b: np.abs((a - b + 180) % 360 - 180)
    Mk = M | ((ab(th, 30) < 9) & (rr > 2.05) & (rr < 2.15)); p = os.path.join(d, "ziff.npz"); TV.npz_aus_maske(Mk, px, V["ra"], V["ri"], p, polys=[np.zeros((3, 2))])
    zf = (UW.vektor_mass(p) or {}).get("ziffer") or {}
    pruef(abs(zf.get("b", 9) - 0.09) <= 0.01 and abs(zf.get("s", 9) - 0.08) <= 0.01, f"b {zf.get('b')} (Soll 0,09), s {zf.get('s')} (Soll 0,08) +- 0,01; {zf.get('strich_quelle')}")
    print("4 Baukasten: Teilung bleibt bei Abstand < d_min")
    V = TV.soll_v(1, 340, 60); V["ziffer"].update(b=0.10, s=0.05, wv=0.27); M, _ = TV.maske_von(V, px)
    sm = strich_lokal(M, px, V["ziffer"]["r0"], V["ziffer"]["r1"])
    pruef(sm is not None and abs(sm["teilung"] - 0.15) <= 0.01 and sm["s"] >= dm - 0.012, f"Teilung {sm and round(sm['teilung'], 3)} (Soll 0,15), Luecke {sm and round(sm['s'], 3)} (>= d_min {dm:.3f})")
    print("5 Baukasten: Zacke mit Spitzenbreite")
    A = []
    for sb in (0.0, 0.025):
        V = TV.soll_v(1, 340, 60); V["zeiger"].update(nabe_r=0.124, nabe_strahlen=8, nabe_r_strahl=0.27, nabe_phase=0.0, nabe_spitze_b=sb)
        M, _ = TV.maske_von(V, px); N = M.shape[0]; X, Y, rr = gitter(N, px); th = np.degrees(np.arctan2(X, Y)) % 360
        A.append(float(rr[M & (rr < 0.5) & (ab(th, 45 * 3) < 4)].max()))   # Zacke bei 135 Grad (kein Zeiger dort)
    pruef(A[1] > A[0] + 0.02, f"Spitzenradius nach Druck-Oeffnung: spitz {A[0]:.3f}, Spitzenbreite 0,025 -> {A[1]:.3f} m (gemessen 0,27)")
    print(f"{'ROT' if F else 'GRUEN'}: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
