#!/usr/bin/env python3
"""test_uhr_sonne.py - fester synthetischer Test (16.12.2026, Planschritt P-N Teil 3, Befund KET195 uhr_f00/f01), CPU, < 60 s.
Befund: im Foto traegt der Stundenzeiger eine SONNE (Scheibe mit Strahlenkranz), im Modell ein schwarzer unregelmaessiger Stern bzw. eine glatte Scheibe.
Ursachen: (a) Strahlenzahl auf EINEM Kreis um die dickste Stelle der 2,3-cm-Maske, Zeigerschaft im Profil -> je Foto 6..14 (uneinig), (b) die dickste
Stelle liegt neben der Mitte, wenn die Scheibe einseitig dunkel ist -> Zacken ungleich schnell (Spektrum/Abstand 11..15), (c) Sonne sitzt vor dem Blatt:
auf der Blattebene von unten gegen den Innenring verschoben und abgeschnitten (Parallaxe), (d) Baukasten: Strahlbreite nicht gemessen (0,6 pi r / n).
  1 sonne_stimme: Sonne 13 Strahlen, Scheibe einseitig dunkel, Zeigerschaft, Nabe -> 13 Strahlen, Scheibe/Spitze/Abstand +- 3 cm (alt: Funktion fehlt).
  2 sonne_entscheiden: >= 3 Fotos gleich UND Mehrheit; sonst KEINE Strahlen (ANNAHME) + Abstand Median.
  3 zeigerebene_aus_parallaxe: Nabenversatz je Kamera aus h = 0,25 m -> h zurueck.
  4 Baukasten: gemessene Sonne (Fuss-/Spitzenbreite) -> 13 Strahlen im Druckbild, Strahlen an der Scheibe, Sonne haengt am Zeiger (keine Insel).
    17.12.2026: Strahl behaelt die gemessene Laenge (Spitze r 0,45 +- 0,5 d_min, alt druckbedingt gekuerzt auf 0,355), Breite >= d_min; IoU gegen die ROHE
    Fotoform >= 0,86 (alt 0,84; vorher Bezug = druckbar geoeffnete, also gekuerzte Form).
Rote Probe: --alt <ordner> laedt uhren_wandbild_alt.py / bauteile_alt.py aus <ordner> (git show <alt>:tools/... dorthin) - muss ROT sein.
"""
import os, sys, types, numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
if "--alt" in sys.argv:
    sys.path.insert(0, sys.argv[sys.argv.index("--alt") + 1]); import uhren_wandbild_alt as UW, bauteile_alt as BT
else:
    import uhren_wandbild as UW, bauteile as BT
import test_uhr_variante as TV
TV.UW, TV.BT = UW, BT

F = 0
D_MIN = 0.8 * 87 / 1000.0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text); F += not ok


def sonne_bild(px, ri, n=13, rs=0.24, rt=0.45, fb=0.11, sb=0.012, ab=1.10, w=340.0, ph=5.0, dunkel=True, rand=-0.02):
    """Synthetisches Einzelfoto-Ortho (Zeigerebene): Nabe r 0,12 bei (0,02, -0,03), Schaft zur Sonne, Sonne mit n Trapez-Strahlen, Scheibe einseitig dunkel."""
    halb = ri + 2 * D_MIN; N = int(round(2 * halb / px)); g = (np.arange(N) + 0.5) * px - halb; X, Y = np.meshgrid(g, -g)
    nb = np.array([0.02, -0.03]); u = np.array([np.sin(np.radians(w)), np.cos(np.radians(w))]); sc = nb + ab * u
    G = np.hypot(X - nb[0], Y - nb[1]) <= 0.12
    t = (X - nb[0]) * u[0] + (Y - nb[1]) * u[1]; q = np.abs((X - nb[0]) * u[1] - (Y - nb[1]) * u[0]); G |= (t > 0) & (t < ab) & (q < 0.02)
    dx, dy = X - sc[0], Y - sc[1]; r = np.hypot(dx, dy); a = np.degrees(np.arctan2(dx, dy)) % 360
    S = r <= rs
    per = 360.0 / n
    for k in range(n):
        ak = (w + ph + k * per) % 360; d = (a - ak + 180) % 360 - 180; tang = r * np.sin(np.radians(d)); rad = r * np.cos(np.radians(d))
        f = np.clip((rad - 0.9 * rs) / (rt - 0.9 * rs), 0, 1); S |= (rad >= 0.9 * rs) & (rad <= rt) & (np.abs(tang) <= 0.5 * (fb + (sb - fb) * f)) & (np.abs(d) < 90)
    if dunkel: S &= ~((np.hypot(dx - 0.14 * u[1], dy + 0.14 * u[0]) < 0.08) & (r < rs + rand))    # dunkler Fleck (Schatten/Gesicht) auf einer Scheibenseite
    G |= S; inn = np.hypot(X, Y) < ri - 0.5 * D_MIN
    return G & inn, inn, sc, nb


def main():
    px = 0.005; ri = 1.64
    print("1 sonne_stimme: 13 Strahlen, einseitig dunkle Scheibe, Zeigerschaft")
    if not hasattr(UW, "sonne_stimme"): pruef(False, "sonne_stimme fehlt (alte Messung: ein Kreis 1,4 r um die dickste Stelle der Maske)")
    else:
        for w, ph, rand in ((340.0, 5.0, -0.02), (95.0, 12.0, -0.02), (200.0, 8.0, 0.0)):     # Fleck im Innern (Loch) / am Rand (Sichel offen)
            G, inn, sc, nb = sonne_bild(px, ri, w=w, ph=ph, rand=rand)
            S = UW.sonne_stimme(G, inn, px, 1, ri, D_MIN, 0.24)
            pruef(S.get("n") == 13, f"Zeiger {w:.0f} Grad: Strahlen {S.get('n')} {S.get('grund', '')} (Soll 13; Spektrum/Abstand {S.get('n_abstand')}, Gegenprobe Umlauf {S.get('n_umlauf')})")
            pruef(abs((S.get("r_nabe") or 0) - 0.24) <= 0.03 and abs((S.get("r_spitze") or 0) - 0.45) <= 0.03 and abs((S.get("abstand") or 0) - 1.10) <= 0.03,
                  f"Scheibe {S.get('r_nabe')} (0,24), Spitze {S.get('r_spitze')} (0,45), Abstand Nabe->Sonne {S.get('abstand')} (1,10) +- 3 cm")
            per = 360.0 / 13; d = abs(((S.get("phase") if S.get("phase") is not None else ph + 0.5 * per) - ph + 0.5 * per) % per - 0.5 * per)
            pruef(d <= 3.0, f"Phase relativ zum Zeiger {S.get('phase')} (Soll {ph}, +- 3 Grad)")
    print("2 sonne_entscheiden")
    if not hasattr(UW, "sonne_entscheiden"): pruef(False, "sonne_entscheiden fehlt")
    else:
        St = lambda *ns: [dict(foto=i, n=n, r_spitze=0.45, r_nabe=0.24, abstand=1.1 + 0.01 * i, phase=5.0 if n else None, fuss_b=0.11, spitze_b=0.01) for i, n in enumerate(ns)]
        k = UW.sonne_entscheiden(St(13, 13, 13, 13, 12, 11)); pruef(k["wert"] == 13 and k.get("sonne_r") == 0.24 and abs(k["abstand"] - 1.125) < 0.01, f"13,13,13,13,12,11 -> {k['wert']}, Abstand {k['abstand']}")
        k = UW.sonne_entscheiden(St(13, 13, 12, 12, 11)); pruef(k["wert"] == 0 and "ANNAHME" in k["grund"], f"13,13,12,12,11 -> {k['wert']} (keine Strahlen, ANNAHME)")
        k = UW.sonne_entscheiden(St(13, 13)); pruef(k["wert"] == 0 and k["abstand"] is None, f"nur 2 Fotos -> {k['wert']}, Abstand {k['abstand']}")
    print("3 zeigerebene_aus_parallaxe")
    if not hasattr(UW, "zeigerebene_aus_parallaxe"): pruef(False, "zeigerebene_aus_parallaxe fehlt")
    else:
        Fz = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0]); U = dict(u=0.0, z=30.0, mitte_fotos=dict(w=0.0), vektor=dict(richtung=1)); h = 0.25; kams = {}; mit = {}
        for i, C in enumerate(([3.0, 15.0, 2.0], [-4.0, 12.0, 1.5], [1.0, 20.0, 3.0], [-2.0, 18.0, 5.0])):
            C = np.array(C); M = np.array([0.0, 0.0, 30.0]); P = M + h * np.array([0.0, 1.0, 0.0]); s_ = (C[1] - M[1]) / (C[1] - P[1]); Q = C + s_ * (P - C)
            kams[f"k{i}"] = types.SimpleNamespace(C=C); mit[f"k{i}"] = (Q[0] - M[0], Q[2] - M[2])
        z = UW.zeigerebene_aus_parallaxe(Fz, U, kams, mit); pruef(z is not None and abs(z["h"] - h) <= 0.01, f"h {z and z['h']} (Soll {h})")
    print("4 Baukasten: gemessene Sonne")
    V = TV.soll_v(1, 340, 60); V["zeiger"].update(sonne_r=0.24, sonne_abstand=1.10, sonne_strahlen=13, sonne_r_strahl=0.45, sonne_phase=5.0, sonne_fuss_b=0.11, sonne_spitze_b=0.012)
    M, _ = TV.maske_von(V, 0.01); N = M.shape[0]; g = (np.arange(N) + 0.5) * 0.01 - 0.5 * N * 0.01; X, Y = np.meshgrid(g, -g)
    hw = float(V["zeiger"]["stunde_w"]); sc = 1.10 * np.array([np.sin(np.radians(hw)), np.cos(np.radians(hw))]); r = np.hypot(X - sc[0], Y - sc[1])
    a = np.degrees(np.arctan2(X - sc[0], Y - sc[1])); ph = np.radians(np.arange(720) / 2.0); zl = []
    for rho in (0.29, 0.31, 0.33):
        qx = np.round((sc[0] + rho * np.sin(ph) + 0.5 * N * 0.01) / 0.01 - 0.5).astype(int); qy = np.round((0.5 * N * 0.01 - (sc[1] + rho * np.cos(ph))) / 0.01 - 0.5).astype(int)
        v = M[qy, qx]; i0 = int(np.argmin(v)); v = np.roll(v, -i0); zl.append(int((np.diff(np.r_[0, v.astype(int)]) == 1).sum()))
    pruef(max(zl) - 1 <= 13 <= max(zl) and min(zl) >= 12, f"Strahlen im Druckbild auf r 0,29/0,31/0,33: {zl} (Soll 13 + 1 Zeigerschaft)")
    lab = cv2.connectedComponents((M & (np.hypot(X, Y) < V["ri"] - 2 * D_MIN)).astype(np.uint8), connectivity=8)[1]
    js = lab[int(round((0.5 * N * 0.01 - sc[1]) / 0.01 - 0.5)), int(round((sc[0] + 0.5 * N * 0.01) / 0.01 - 0.5))]; jn = lab[N // 2, N // 2]
    pruef(js > 0 and js == jn, f"Sonne haengt am Zeiger/Nabe (Komponente {js} = {jn}), keine Insel")
    # Gestalt: gebaute Sonne gegen die FOTOFORM (dieselbe Trapez-Sonne, roh) im Umkreis 0,5 m - IoU. 17.12.2026: vorher gegen die druckbar GEOEFFNETE
    # Fotoform (Strahl um 0,065 m gekuerzt = Modell halb so lange Strahlen, eigener Vergleich Foto/Modell Nord-Uhr); jetzt behaelt der Strahl die Laenge
    # und wird auf d_min verbreitert - Bezug ist das Foto selbst, nicht die gekuerzte Form.
    Gs, _, _, _ = sonne_bild(0.01, 1.64, w=hw, ph=5.0, dunkel=False); Ns = Gs.shape[0]
    gs = (np.arange(Ns) + 0.5) * 0.01 - 0.5 * Ns * 0.01; Xs, Ys = np.meshgrid(gs, -gs); nb = np.array([0.02, -0.03]); sc2 = nb + 1.10 * np.array([np.sin(np.radians(hw)), np.cos(np.radians(hw))])
    # Strahllaenge: gebaute Strahlspitzen (Druckbild) reichen bis zur gemessenen Spitze 0,45 m (+- 0,5 d_min); alt: druckbedingt gekuerzt
    rr_ = r[M & (r < 0.6) & (np.hypot(X, Y) < V["ri"] - 2 * D_MIN) & (np.abs(((a - hw) % 360) - 180) > 20)]          # ohne Zeigerschaft (Richtung Nabe) und Innenring
    r_sp = float(rr_.max()) if rr_.size else 0.0
    pruef(abs(r_sp - 0.45) <= 0.5 * D_MIN, f"Strahlspitze gebaut r {r_sp:.3f} (Soll 0,45 +- {0.5 * D_MIN:.3f}; alt druckbedingt gekuerzt)")
    zs = (np.hypot(Xs - sc2[0], Ys - sc2[1]) < 0.5) & (np.hypot(Xs - nb[0], Ys - nb[1]) > 0.75); zm = (r < 0.5) & (np.hypot(X, Y) > 0.75)
    A_ = np.zeros((101, 101), bool); B_ = np.zeros((101, 101), bool)
    for Mx, Xx, Yx, cc, zz, T in ((Gs, Xs, Ys, sc2, zs, A_), (M, X, Y, sc, zm, B_)):
        ii = np.flatnonzero((Mx & zz).ravel()); dx = np.round((Xx.ravel()[ii] - cc[0]) / 0.01).astype(int) + 50; dy = np.round((Yx.ravel()[ii] - cc[1]) / 0.01).astype(int) + 50
        ok = (dx >= 0) & (dx < 101) & (dy >= 0) & (dy < 101); T[dy[ok], dx[ok]] = True
    iou = (A_ & B_).sum() / max((A_ | B_).sum(), 1)
    pruef(iou >= 0.86, f"Sonne gebaut vs. Fotoform (roh): IoU {iou:.2f} (>= 0,86; alt gekuerzt 0,84)")
    print(f"{'ROT' if F else 'GRUEN'}: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
