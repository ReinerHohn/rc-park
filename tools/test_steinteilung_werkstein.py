#!/usr/bin/env python3
"""test_steinteilung_werkstein.py - TOR44 (Kette 1201c gegen Bestand 24.11.: fenster_f03_2 STUFIGER ALS BESTAND, Ecken/m 1,0 -> 6,3, Bild "ausgefranste Polygone um
Fenster f01/f03"). Verwandt/Vorlaeufer: tools/test_oeffnung_bauart.py (Bauart-Baustein, saubere Fugen), tools/stufigkeit_tor.py (das Tor, das es fand).
KLASSE: tools/oeffnung_bauart.py teilt das Gewaende in Steine, auch wenn die "Fugen" nur Textur/Rauschen sind (Schwelle = 80-%-Perzentil im Gewaende -> jedes Foto hat
per Definition 20 % Fugen); die Reste werden als gezackte Steinpolygone (33-73 Ecken) gebaut. bauteile.fenster_aus_json baute jede gelieferte Steinliste ungeprueft.
Prueft:
 A  steinteilung_pruefen: Quader, Keilstein, Bogenstein (Viertelring), Hakenstein = Werkstein; der echte Kettenstein f03 #1 (1201c, 35 Ecken) = kein Werkstein.
 B  messen() an synthetischen Einzelfotos eines Sandsteingewaendes OHNE Fugen, aber mit fleckiger Patina (5 Fotos): keine Steine mit Fransen (entweder keine Steine
    oder alle Werksteine) - vorher lieferte die Stufe Fransen-Steine.
 C  Bau: fenster_aus_json mit der Fransen-Steinliste aus 1201c baut das Gewaende wie ohne Steine (ein Umriss-Prisma), und das Stufigkeitsmass des Tors
    (stufigkeit_tor.messen, Ecken/m) ist nicht hoeher als beim Umriss-Prisma.
 D  TOR62 (Kette 1204a): vergittertes Fenster f03 #0 - gekerbtes Loch (Gitterstaebe) hebt die hergeleitete Werkstein-Grenze nicht (echter Fall, tools/testdaten/tor62_f03_gitterfenster.json).
"""
import os, sys, json
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from pfade import temp_ordner
FEHLER = []; ORDNER = []


def pruef(ok, txt):
    print(("ok    " if ok else "FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


# echter Kettenstein (modelle/schwabentor-1122/audit/fenster_auto.json, Lauf 1201c, f03 #1 Stein 2) und Gewaendeumriss derselben Oeffnung
STEIN_1201C = [[0.905, 12.141], [0.865, 12.061], [0.885, 11.991], [0.975, 11.991], [0.985, 12.051], [1.115, 12.041], [1.125, 12.061], [1.165, 12.061], [1.175, 12.031],
               [1.225, 12.031], [1.275, 11.991], [1.275, 11.951], [1.205, 11.921], [1.025, 11.931], [1.025, 11.691], [1.085, 11.681], [1.095, 11.591], [1.305, 11.591],
               [1.355, 11.621], [1.505, 11.641], [1.475, 11.681], [1.495, 11.771], [1.445, 11.771], [1.415, 11.801], [1.435, 11.911], [1.405, 11.951], [1.325, 11.941],
               [1.325, 11.971], [1.375, 11.981], [1.425, 12.081], [1.415, 12.141], [1.195, 12.091], [1.115, 12.141], [1.005, 12.141], [0.995, 12.161]]
UMRISS_1201C = [[0.435, 12.211], [0.425, 11.961], [0.295, 11.751], [0.295, 11.641], [0.365, 11.501], [0.405, 11.481], [0.395, 11.061], [0.445, 11.001], [0.455, 10.851],
                [0.515, 10.821], [1.435, 10.811], [1.445, 10.941], [1.365, 11.131], [1.365, 11.521], [1.595, 11.571], [1.575, 11.951], [1.485, 11.991], [1.485, 12.221]]


GRENZE = 1.12   # = oeffnung_bauart.WERKSTEIN_UMFANG_MAX (Herleitung dort); hier unabhaengig nachgemessen (cv2.convexHull), damit B/C auch ohne die neue Funktion messen


def umfang_huelle(s):
    import cv2
    P = np.asarray(s, np.float32); return float(cv2.arcLength(P, True) / cv2.arcLength(cv2.convexHull(P), True))


def teil_a(OB):
    if not hasattr(OB, "steinteilung_pruefen"): pruef(False, "A: oeffnung_bauart.steinteilung_pruefen fehlt (keine Werkstein-Pruefung)"); return
    pruef(abs(OB.WERKSTEIN_UMFANG_MAX - GRENZE) < 1e-9, f"A: Grenze im Werkzeug {OB.WERKSTEIN_UMFANG_MAX} = Test {GRENZE}")
    quader = [[0, 0], [0.5, 0], [0.5, 0.3], [0, 0.3]]
    keil = [[0, 0], [0.3, 0], [0.25, 0.4], [0.05, 0.4]]
    w = np.linspace(0, np.pi / 2, 12)
    bogen = [[0.65 * np.cos(a), 0.65 * np.sin(a)] for a in w] + [[0.40 * np.cos(a), 0.40 * np.sin(a)] for a in w[::-1]]
    haken = [[0, 0], [0.6, 0], [0.6, 0.3], [0.3, 0.3], [0.3, 0.5], [0, 0.5]]           # L, Ohr = halbe Steinbreite
    for nm, s in (("Quader", quader), ("Keilstein", keil), ("Bogenstein", bogen), ("Hakenstein", haken)):
        ok, gr = OB.steinteilung_pruefen([s]); pruef(ok, f"A: {nm} ist Werkstein (Umfang/Huelle {OB.werkstein_umfang(s):.3f})")
    ok, gr = OB.steinteilung_pruefen([quader, STEIN_1201C])
    pruef(not ok and "verworfen" in gr, f"A: Fransen-Stein 1201c (35 Ecken, Umfang/Huelle {OB.werkstein_umfang(STEIN_1201C):.2f}) verworfen ({gr[:60]})")


C = 0.01; U0, U1, Z0, Z1 = -1.5, 1.5, -1.0, 2.5


def bild(seed, dx=0, dz=0):
    """Weisser Putz, Schlitz 0,14 x 0,90 m, Sandsteingewaende 0,5 x 1,14 m OHNE Fugen, aber mit Patina-Flecken (gleich in allen Fotos = echte Farbe) + Rauschen."""
    import cv2
    rng = np.random.default_rng(seed); W_, H_ = int((U1 - U0) / C), int((Z1 - Z0) / C)
    jj, ii = np.meshgrid(np.arange(W_), np.arange(H_)); U = U0 + (jj + 0.5 + dx) * C; Z = Z1 - (ii + 0.5 + dz) * C
    im = np.zeros((H_, W_, 3), np.float32) + np.array([228, 230, 232], np.float32)
    gew = (np.abs(U) <= 0.25) & (Z >= -0.12) & (Z <= 1.02); loch = (np.abs(U) <= 0.07) & (Z >= 0.0) & (Z <= 0.9)
    pat = np.random.default_rng(7).normal(0, 1, (int(1.4 / 0.04), int(1.0 / 0.04))).astype(np.float32)      # Patina 4-cm-Flecken, fest (Steinfarbe, nicht Foto)
    pat = cv2.resize(cv2.GaussianBlur(pat, (0, 0), 0.8), (int(1.0 / C), int(1.4 / C)), interpolation=cv2.INTER_LINEAR)
    P = np.zeros((H_, W_), np.float32); i0 = int((Z1 - 1.25) / C); j0 = int((-0.5 - U0) / C); P[i0:i0 + pat.shape[0], j0:j0 + pat.shape[1]] = pat
    st = np.array([120, 130, 190], np.float32); im[gew] = st + 25.0 * P[gew][:, None]
    im[loch] = [35, 35, 40]; im += rng.normal(0, 4, im.shape)
    return np.clip(im, 0, 255).astype(np.uint8)


def ordner(n):
    import cv2
    d = temp_ordner("stw_"); ORDNER.append(d); os.makedirs(os.path.join(d, "ortho_f09_einzeln"))
    H_, W_ = int((Z1 - Z0) / C), int((U1 - U0) / C)
    json.dump(dict(fassaden=[dict(id="f09", o=[0, 0], d=[1, 0], n=[0, -1], raster=dict(u0=U0, z1=Z1, nu=W_, nz=H_, zelle=C))]), open(os.path.join(d, "fassaden.json"), "w"))
    for k in range(n): cv2.imwrite(os.path.join(d, "ortho_f09_einzeln", f"foto{k}.png"), bild(k, dx=(k % 3) - 1, dz=((k + 1) % 3) - 1))
    cv2.imwrite(os.path.join(d, "ortho_f09_fein.png"), bild(99))
    return d


def teil_b(OB, LG):
    d = ordner(5); R = LG.Raster(U0, Z1, C, int((Z1 - Z0) / C), int((U1 - U0) / C))
    erg = OB.messen(d, "f09", R, [-0.10, 0.10, 0.0, 0.9])
    pruef(erg["ok"] and erg.get("gewaende"), f"B: Oeffnung mit Gewaende gemessen ({erg.get('grund', '')})")
    if not (erg["ok"] and erg.get("gewaende")): return
    G = erg["gewaende"]; st = G.get("steine") or []; w = [round(umfang_huelle(s), 2) for s in st]
    pruef(all(x <= GRENZE for x in w), f"B: Gewaende ohne Fugen -> keine Fransen-Steine (Steine {len(st)}, Umfang/Huelle {w}, Fugenanteil {G.get('fugen_anteil')}, "
          f"{G.get('steine_grund', '')[:50]})")


def teil_c(OB):
    from manifold3d import Manifold as M
    import trimesh, bauteile as B, stufigkeit_tor as ST, gestalt_quelle as GQ
    d = temp_ordner("stw_bau_"); ORDNER.append(d); p = os.path.join(d, "fenster.json")
    e = dict(u0=0.87, u1=1.01, z0=11.036, z1=11.966, stimmen_min=5, tiefe=0.12, loch=dict(u0=0.87, u1=1.01, z0=11.036, z1=11.966),
             bogen=dict(form="gerade", kaempfer=11.966, scheitel=11.966),
             gewaende=dict(umriss=UMRISS_1201C, steine=[STEIN_1201C], hoehe=0.07, hoehe_quelle="ANNAHME Druckmindestmass",
                           gestalt_quelle=GQ.messung("oeffnung_bauart", fotos=[f"foto{i}" for i in range(12)], steine=1)))   # wie 1201c: erhaben (bauteile.gewaende_bauart_fuer)
    wand = M.cube((4.0, 1.0, 4.0)).translate((-1.0, 0.0, 9.5))               # Wand hinter der Ebene y = 0, aussen = -y
    erg = {}
    QUADER = [[[0.45, 10.85], [0.85, 10.85], [0.85, 11.5], [0.45, 11.5]], [[1.03, 10.85], [1.4, 10.85], [1.4, 11.5], [1.03, 11.5]]]
    for nm, steine in (("steine", [STEIN_1201C]), ("umriss", None), ("quader", QUADER)):
        e_ = json.loads(json.dumps(e))
        if steine is None: e_["gewaende"].pop("steine")
        else: e_["gewaende"]["steine"] = steine
        json.dump(dict(f09=dict(o=[0, 0], d=[1, 0], n=[0, -1], fenster=[e_])), open(p, "w"))
        k, bel = B.fenster_aus_json(wand, p); me = k.to_mesh()
        tm = trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts), process=True)
        zone = tm.slice_plane([0.2, 0, 0], [1, 0, 0]).slice_plane([1.7, 0, 0], [-1, 0, 0]).slice_plane([0, 0, 10.7], [0, 0, 1]).slice_plane([0, 0, 12.3], [0, 0, -1]).slice_plane([0, 0.05, 0], [0, -1, 0])
        m_ = ST.messen(zone, 0.0078, geo=dict(art="fassade", o=[0, 0], d=[1, 0], n=[0, -1]))
        erg[nm] = dict(vol=k.volume(), ecken=m_["ecken_je_m"], bel=bel)
    pruef(abs(erg["steine"]["vol"] - erg["umriss"]["vol"]) < 1e-6, f"C: Fransen-Steinliste gebaut wie Umriss-Prisma (Volumen {erg['steine']['vol']:.5f} / {erg['umriss']['vol']:.5f})")
    pruef(erg["steine"]["ecken"] <= erg["umriss"]["ecken"] + 1e-9, f"C: Stufigkeitstor Ecken/m mit Fransen-Steinliste {erg['steine']['ecken']:.2f} <= Umriss {erg['umriss']['ecken']:.2f}")
    pruef(any("Steinteilung verworfen" in str(b.get("annahmen", "")) for b in erg["steine"]["bel"]), "C: Beleg nennt 'Steinteilung verworfen'")
    pruef(erg["quader"]["vol"] < erg["umriss"]["vol"] - 1e-4, f"C: echte Quader-Steine weiter einzeln gebaut (Volumen {erg['quader']['vol']:.5f} < Umriss {erg['umriss']['vol']:.5f})")


def teil_d(OB, LG):
    """D  TOR62 (Kette 1204a, fenster_f03 Ecken/m 3,4 -> 11,6): VERGITTERTES Fenster - die Gitterstaebe kerben die Loch-Maske (echter Loch-Umriss f03 #0, 50 Ecken,
    Umfang/Huelle 1,495). werkstein_grenze darf daraus keine Grenze 1,615 herleiten (liess die Fransen-Steine 1,20/1,46 durch), sondern faellt auf
    WERKSTEIN_UMFANG_MAX zurueck (ANNAHME im Eintrag); die echten Steine dieses Laufs werden verworfen. Gegenprobe: ein glattes Rechteckloch leitet weiter her."""
    import cv2
    D = json.load(open(os.path.join(T, "testdaten", "tor62_f03_gitterfenster.json"))); c = D["zelle"]
    L_ = np.asarray(D["loch"], float); u0, z1 = L_[:, 0].min() - 0.2, L_[:, 1].max() + 0.2
    R = LG.Raster(u0, z1, c, int((z1 - L_[:, 1].min() + 0.2) / c) + 1, int((L_[:, 0].max() + 0.2 - u0) / c) + 1)
    m = np.zeros((R.H, R.W), np.uint8)
    cv2.fillPoly(m, [np.round([[(u - u0) / c, (z1 - z) / c] for u, z in L_]).astype(np.int32)], 1)
    g, her = OB.werkstein_grenze(m.astype(bool), 0, 0, R)
    pruef(g <= OB.WERKSTEIN_UMFANG_MAX + 1e-9, f"D: gegliedertes Gitterloch (Umfang/Huelle {OB.werkstein_umfang(D['loch']):.3f}) -> Grenze {g:.3f} <= Rueckfall {OB.WERKSTEIN_UMFANG_MAX} "
          f"(vorher {D['steine_grenze_alt']})")
    pruef(bool(her.get("annahme")) and "gegliedert" in str(her.get("quelle")), f"D: Herleitung nennt ANNAHME 'gegliedert' ({str(her.get('quelle'))[:80]})")
    ok, gr = OB.steinteilung_pruefen(D["steine"], g)
    pruef(not ok, f"D: echte Fransen-Steine f03 #0 1204a ({len(D['steine'])} Steine, max Umfang/Huelle {max(OB.werkstein_umfang(s) for s in D['steine']):.2f}) verworfen ({gr[:50]})")
    r = np.zeros_like(m); r[40:140, 30:110] = 1                                   # Gegenprobe: glattes Rechteckloch
    g2, her2 = OB.werkstein_grenze(r.astype(bool), 0, 0, R)
    pruef(not her2.get("annahme") and abs(g2 - OB.WERKSTEIN_FORM_MAX) < 0.02, f"D: Gegenprobe Rechteckloch leitet her (Grenze {g2:.3f}, keine ANNAHME)")


def main():
    import oeffnung_bauart as OB, loch_gewaende as LG
    teil_a(OB); teil_b(OB, LG); teil_c(OB); teil_d(OB, LG)
    print("FEHLER:", len(FEHLER)); return 1 if FEHLER else 0


if __name__ == "__main__":
    try: rc = main()
    finally:
        import shutil
        for d_ in ORDNER: shutil.rmtree(d_, ignore_errors=True)
    sys.exit(rc)
