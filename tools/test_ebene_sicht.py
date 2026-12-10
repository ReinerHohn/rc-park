#!/usr/bin/env python3
"""test_ebene_sicht.py [--alt] - synthetischer Test SICHT JE BILDSTELLE (25.11.2026, Befund Galerie 1122ze f00_vb0: rechtes Drittel des Wandbilds vom Nachbarhaus
ueberlagert, rechter Pfosten fehlte im Modell). Verwandt/Vorlaeufer: tools/test_zonen_kameras.py (Sicht je FOTO, Szene/Kamera-Helfer), tools/ebene_sicht.py.

Szene (Testgeometrie, keine Objektwerte): Ebene y = -1 (Zone u -3..3, z 4..8) mit Farbbloecken, drei Pfosten (u -2,0 / -0,2 / 2,2) und Balken;
FREMDVERDECKER = Tafel 4 m VOR der Ebene (y = -5, x 2,4..3,5, z 3..9), nicht im Modell. Kameras 640 x 480:
  V  'Strasse' rechts vorn (x 3..5,5, y -12), f 1000, frontal -> sehen die Tafel vor dem rechten Pfosten
  F  'frei' von links (x -4..-0,5, y -9), f 500 -> sehen die ganze Ebene
S1 Konsistenz (3 V + 6 F, ohne Wolke): altes Wandbild (Median der 5 besten nach cos*f/Abstand, wie form_aus_wandbild.wandbild_fotos) zeigt am rechten Pfosten
   die Tafel; neu (ebene_sicht.wandbild) zeigt die Ebene, V-Kameras dort als Ausreisser.
S2 Wolken-Veto (8 V + 8 F, Wolke = Tafelpunkte): Mehrheit verdeckt; neu zeigt die Ebene. Sweep (kanten_tiefe_sweep_flaeche, CPU): alt legt SCHEINKANTEN an den
   rechten Pfosten aus V-Referenzen, die dort nur die Tafel sehen (Strahl durch eine Tafelkante trifft die Pfostenkante der Nachbarn); neu mit --sicht: keine,
   freie Referenzen belegen den Pfosten wie vorher. BEFUND: alt VERLIERT den Pfosten hier nicht (Hypothese 'Nachbarn stimmen keine Kante' nicht nachgestellt);
   --sicht_nachbarn (Nachbarstimmen nur wo sehend) machte die Doppelkante des Pfostens mehrdeutig (26 statt ~100 Punkte) -> nicht Standard, Zahl wird nur gemeldet.
S3 nicht gesehen (8 V + 2 F, Wolke): am rechten Pfosten < 3 sehende Kameras -> Maske 'nicht gesehen', Wandbild dort leer (nie Tafel, nie gefuellt).
CPU, < 1 min. Exit 0 = bestanden, 1 = Fehler (mit --alt: altes Verfahren in S1/S2 als 'neu' gewertet -> erwartet 1)."""
import os, sys, json, subprocess, warnings
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
os.environ.setdefault("OMP_NUM_THREADS", "4")
from pfade import temp_ordner; import testgeraet as TG   # 10.12.2026 (WER170): Geraet = GPU wenn sichtbar, Faeden <= 2
import numpy as np, cv2
import ebene_sicht as ES
ALT = "--alt" in sys.argv; fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)


def kam(C, ziel, f, W=640, H=480):
    C = np.array(C, float); z = np.array(ziel, float) - C; z /= np.linalg.norm(z); up = np.array([0, 0, 1.0])
    x = np.cross(z, up); x /= np.linalg.norm(x); y = np.cross(z, x); R = np.stack([x, y, z])
    return dict(Rn=R.tolist(), tn=(-R @ C).tolist(), C=C.tolist(), f=f, cx=W / 2, cy=H / 2, W=W, H=H, modell="SIMPLE_RADIAL", params=[f, W / 2, H / 2, 0.0])


POSTEN = (-2.0, -0.2, 2.2); TAFEL = (2.4, 3.5, 3.0, 9.0, -5.0)
def tex_ebene(u, z):
    from scipy.spatial import cKDTree                                           # unregelmaessige Farbzellen (Voronoi), kein Raster - sonst mehrdeutige Kantensuche
    rg = np.random.default_rng(5); S = np.c_[rg.uniform(-4.5, 4.5, 900), rg.uniform(1.5, 10.5, 900)]; pal = rg.integers(140, 200, (900, 3))   # schwacher Kontrast: Farbe fuer die Konsistenz, Kanten vor allem an Pfosten/Balken
    _, bi = cKDTree(S).query(np.c_[np.ravel(u), np.ravel(z)]); c = pal[bi].reshape(np.shape(u) + (3,)).astype(np.float32)
    for p in POSTEN: c[np.abs(u - p) < 0.06] = (30, 40, 70)
    c[np.abs(z - 7.6) < 0.05] = (30, 40, 70); return c
HINTEN_Y = 5.0                                                                   # Hinterhaus 6 m HINTER der Ebene (Fall 1: Blick neben der Ebene vorbei)
def tex_hinten(x, z):
    from scipy.spatial import cKDTree
    rg = np.random.default_rng(9); S = np.c_[rg.uniform(-30, 30, 4000), rg.uniform(-1, 30, 4000)]; pal = rg.integers(20, 250, (4000, 3))
    _, bi = cKDTree(S).query(np.c_[np.ravel(x), np.ravel(z)]); return pal[bi].reshape(np.shape(x) + (3,)).astype(np.float32)
def tex_tafel(x, z):
    c = np.empty(x.shape + (3,), np.float32); c[:] = (40, 200, 235); c[(np.mod(x + z, 0.5) < 0.06) | (np.mod(x, 0.4) < 0.05)] = (20, 20, 20); return c


def render(k):
    W, H = k["W"], k["H"]; vv, uu = np.mgrid[0:H, 0:W] + 0.5; d = np.stack([(uu - k["cx"]) / k["f"], (vv - k["cy"]) / k["f"], np.ones_like(uu)], -1) @ np.array(k["Rn"])
    C = np.array(k["C"]); img = np.full((H, W, 3), (210, 200, 200), np.float32); tbest = np.full((H, W), np.inf)
    for y0, art in ((-1.0, "ebene"), (TAFEL[4], "tafel"), (HINTEN_Y, "hinten")):
        t = (y0 - C[1]) / np.where(np.abs(d[..., 1]) < 1e-9, 1e-9, d[..., 1]); P = C + t[..., None] * d
        ok = (t > 0) & (t < tbest) & ((P[..., 0] > TAFEL[0]) & (P[..., 0] < TAFEL[1]) & (P[..., 2] > TAFEL[2]) & (P[..., 2] < TAFEL[3]) if art == "tafel"
                                      else (np.abs(P[..., 0]) < 4) & (P[..., 2] > 2) & (P[..., 2] < 10) if art == "ebene" else (np.abs(P[..., 0]) < 30) & (P[..., 2] > -1) & (P[..., 2] < 30))
        img[ok] = {"tafel": tex_tafel, "ebene": tex_ebene, "hinten": tex_hinten}[art](P[..., 0][ok], P[..., 2][ok]); tbest[ok] = t[ok]
    return np.clip(img, 0, 255).astype(np.uint8)


def kanten(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32); m = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    return ((m > 120) * 255).astype(np.uint8)


def szene(nv, nf, tmp):
    K = {}
    for i, x in enumerate(np.linspace(3.0, 5.5, nv)): K[f"v_{i:02d}.jpg"] = kam([x, -12 - 0.2 * (i % 3), 1.6 + 0.3 * (i % 2)], [x * 0.25, -1, 6], 1000.0)
    for i, x in enumerate(np.linspace(-6.0, 0.0, nf) if nf > 1 else [-2.0]): K[f"f_{i:02d}.jpg"] = kam([x, -6 - 3.0 * (i % 3), 1.6 + 0.4 * (i % 2)], [0.6, -1, 6], 500.0)
    BD = os.path.join(tmp, "bilder"); SD = os.path.join(tmp, "stabil"); os.makedirs(BD, exist_ok=True); os.makedirs(SD, exist_ok=True)
    for f, k in K.items():
        im = render(k); cv2.imwrite(os.path.join(BD, f), im, [cv2.IMWRITE_JPEG_QUALITY, 95]); cv2.imwrite(os.path.join(SD, f[:-4] + ".png"), kanten(im))
    return K, BD, SD


E = dict(id="t_vb0", art="vorbau", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], w=1.0, zone=[-3.0, 3.0, 4.0, 8.0], band=0.5)
def wolke_tafel():
    x, z = np.meshgrid(np.arange(TAFEL[0], TAFEL[1], 0.02), np.arange(TAFEL[2], TAFEL[3], 0.02)); x = x.ravel(); z = z.ravel()
    Pt = np.c_[x, np.full_like(x, TAFEL[4]), z]; u, zz = np.meshgrid(np.arange(-4, 4, 0.03), np.arange(2, 10, 0.03)); Pe = np.c_[u.ravel(), np.full(u.size, -1.0), zz.ravel()]
    return np.vstack([Pt, Pe])


def alt_wandbild(K, BD, px=0.01):
    """altes Verfahren wie form_aus_wandbild.wandbild_fotos: Kameras mit allen Ecken im Bild und cos >= 0,45, Rang cos*f/Abstand, Median der 5 besten, keine Sichtpruefung."""
    X, U, Z, n3 = ES.raster(E, px); Hh, Ww = U.shape; ecken = X[[0, 0, -1, -1], [0, -1, 0, -1]]; mitte = X.reshape(-1, 3).mean(0); wert = []
    for nm, k in K.items():
        C = np.array(k["C"]); v = C - mitte; cs = (v @ n3) / np.linalg.norm(v)
        if cs < 0.45: continue
        u, vv_, zc = ES.projektion(k, ecken)
        if (zc <= 0).any() or (u < 0).any() or (u > k["W"]).any() or (vv_ < 0).any() or (vv_ > k["H"]).any(): continue
        wert.append((cs * k["f"] / np.linalg.norm(v), nm))
    st = []
    for _, nm in sorted(wert, reverse=True)[:5]:
        k = K[nm]; u, vv_, _ = ES.projektion(k, X); im = cv2.imread(os.path.join(BD, nm)); st.append(ES.entzerren(im, 1.0, 1.0, u, vv_).astype(np.float32))
    S = np.stack(st); S[S.sum(-1) == 0] = np.nan
    with warnings.catch_warnings(): warnings.simplefilter("ignore"); return np.nan_to_num(np.nanmedian(S, 0)).astype(np.uint8), [nm for _, nm in sorted(wert, reverse=True)[:5]]


def fehler_am_pfosten(img, px=0.01):
    """mittlere Farbabweichung zur wahren Ebene im Pruefbereich (rechter Pfosten, u 1,9..2,5, z 4,5..7,5); leere Zellen zaehlen nicht."""
    X, U, Z, _ = ES.raster(E, px); m = (U > 1.9) & (U < 2.5) & (Z > 4.5) & (Z < 7.5); g = tex_ebene(U, Z); voll = img.sum(-1) > 0
    return float(np.abs(img[m & voll].astype(np.float32) - g[m & voll]).mean()) if (m & voll).sum() > 50 else None, float((m & voll).sum() / max(m.sum(), 1))


TMP = temp_ordner("test_ebene_sicht_")
fp = lambda BD: (lambda nm: os.path.join(BD, nm))

# ---- S1 Konsistenz ohne Wolke
t1 = os.path.join(TMP, "s1"); K1, BD1, _ = szene(3, 6, t1)
alt1, alt_fotos = alt_wandbild(K1, BD1); fa, _ = fehler_am_pfosten(alt1)
R1 = ES.sicht_ebene(K1, list(K1), fp(BD1), E, wolke=None)
neu1, voll1, ben1 = ES.wandbild(K1, R1, fp(BD1), E); fn, an = fehler_am_pfosten(alt1 if ALT else neu1)
print(f"S1: altes Wandbild aus {alt_fotos}: Abweichung am rechten Pfosten {fa:.1f}; neu {fn:.1f} (gefuellt {an:.2f}), Fotos {ben1[:4]}, info {R1['info']}")
pruef(fa > 30, f"rote Probe S1: altes Wandbild zeigt am rechten Pfosten den Fremdverdecker (Abweichung {fa:.1f} > 30)")
pruef(fn is not None and fn < 0.5 * fa and fn < 30, f"S1 neu: Wandbild zeigt am rechten Pfosten die Ebene (Abweichung {fn} < 0,5 x alt und < 30)")
X1, U1, Z1, _ = ES.raster(E, ES.ZELLE_M); mP = (U1 > 2.0) & (U1 < 2.4) & (Z1 > 5) & (Z1 < 7); iv = [i for i, nm in enumerate(R1["kameras"]) if nm.startswith("v_")]
vs = float(np.mean([R1["sicht"][i][mP & R1["gueltig_geo"][i]].mean() for i in iv if (mP & R1["gueltig_geo"][i]).any()]))
pruef(vs < 0.2, f"S1: Strassenkameras am rechten Pfosten als Ausreisser (sehend-Anteil {vs:.2f} < 0,2)")

# ---- S4 Fall 1 (Hintergrund neben der Ebene) und Fall 3 (Fehlpose)
E4 = dict(E, id="t_vb0_breit", zone=[-3.0, 5.6, 4.0, 8.0])                       # Zone reicht 1,6 m ueber das Ebenenende (x 4) hinaus: dort sieht man das Hinterhaus
K4 = dict(K1); kf = dict(K1["f_02.jpg"]); R_ = np.array(kf["Rn"]); g = np.radians(2.0)    # Fehlpose: Bild von f_02, Pose um 2 Grad gedreht (falsch registriert)
Rz = np.array([[np.cos(g), -np.sin(g), 0], [np.sin(g), np.cos(g), 0], [0, 0, 1.0]]); Rf = R_ @ Rz; kf.update(Rn=Rf.tolist(), tn=(-Rf @ np.array(kf["C"])).tolist()); K4["p_00.jpg"] = kf
import shutil; shutil.copyfile(os.path.join(BD1, "f_02.jpg"), os.path.join(BD1, "p_00.jpg"))
R4 = ES.sicht_ebene(K4, list(K4), fp(BD1), E4, wolke=None); X4, U4, Z4, _ = ES.raster(E4, ES.ZELLE_M); mH = (U4 > 4.3) & (Z4 > 4.5) & (Z4 < 7.5)
print(f"S4: ausgeschlossen {R4['info']['kameras_ausgeschlossen']}, ohne Konsens {R4['info']['anteil_ohne_konsens']}, Hintergrundstreifen gesehen {float((R4['n_sehend'][mH] >= ES.N_MIN_SEHEND).mean()):.2f}, p_00 {R4['faelle'].get('p_00.jpg')}")
pruef(R4["info"]["kameras_ausgeschlossen"] == ["p_00.jpg"], f"S4 Fall 3: falsch registrierte Kamera ganz ausgeschlossen, keine andere ({R4['info']['kameras_ausgeschlossen']})")
pruef(float((R4["n_sehend"][mH] >= ES.N_MIN_SEHEND).mean()) < 0.2, "S4 Fall 1: Streifen neben dem Ebenenende (Hinterhaus, Parallaxe) gilt nicht als gesehen")

# ---- S2 Wolken-Veto, Mehrheit verdeckt; Sweep alt/neu
t2 = os.path.join(TMP, "s2"); K2, BD2, SD2 = szene(8, 8, t2); WT = wolke_tafel()
R2 = ES.sicht_ebene(K2, list(K2), fp(BD2), E, wolke=WT); neu2, _, _ = ES.wandbild(K2, R2, fp(BD2), E); fn2, an2 = fehler_am_pfosten(neu2)
R2o = ES.sicht_ebene(K2, list(K2), fp(BD2), E, wolke=None); neu2o, _, _ = ES.wandbild(K2, R2o, fp(BD2), E); fn2o, _ = fehler_am_pfosten(neu2o)
print(f"S2: mit Wolken-Veto Abweichung {fn2} (gefuellt {an2:.2f}); OHNE Wolke {fn2o} (GRENZE: Mehrheit verdeckt, gleiche Tafel) info {R2['info']}")
pruef(fn2 is not None and fn2 < 30, f"S2 neu mit Wolken-Veto: Ebene am rechten Pfosten trotz verdeckter Mehrheit (Abweichung {fn2} < 30)")
import trimesh
V_ = np.array([[-3, -1, 4], [3, -1, 4], [3, -1, 8], [-3, -1, 8]], float); stl = os.path.join(t2, "ebene.stl"); trimesh.Trimesh(V_, [[0, 1, 2], [0, 2, 3]]).export(stl)
kj = os.path.join(t2, "kam.json"); json.dump(K2, open(kj, "w")); sp = os.path.join(t2, "sicht.npz"); ES.speichern(sp, E, R2)
box = ",".join(f"{x:.2f}" for x in np.r_[V_.min(0) - 1.5, V_.max(0) + 1.5])
def sweep(modus, tag=""):
    sw = os.path.join(t2, f"sw_{modus}{tag}.npz")
    r = subprocess.run([sys.executable, "-I", os.path.join(H_, "kanten_tiefe_sweep_flaeche.py"), kj, SD2, sw, "--flaeche", stl, "--flaeche_skala", "1.0", "--box3", box, "--band", "0.5",
                        "--ziel_auto", "--nbdist", "80", "--refs", str(len(K2)), "--nb_rel", "1.3", "--nb", "12", "--maxpx", "6000", "--geraet", TG.geraet(), "--nb_seite", "0.26", "--nb_geo", "15"]
                       + (["--sicht", sp] if modus != "alt" else []) + (["--sicht_nachbarn"] if modus == "nachbarn" else []), capture_output=True, text=True, env=TG.env_cpu())
    if r.returncode != 0: print(r.stderr[-800:])
    if not os.path.exists(sw): return np.zeros((0, 3)), np.array([], str)
    Z = np.load(sw); return Z["P"].astype(float), np.array([str(Z["fotos"][a]) for a in Z["ref"]])
def pfosten(P, R, gruppe): return int(((np.abs(P[:, 0] - POSTEN[2]) < 0.1) & (np.abs(P[:, 1] + 1) < 0.06) & (P[:, 2] > 4.3) & (P[:, 2] < 7.4) & np.char.startswith(R, gruppe)).sum()) if len(P) else 0
(Pa, Ra) = sweep("alt"); (Pn, Rn) = (Pa, Ra) if ALT else sweep("sicht"); (Pb, Rb) = sweep("nachbarn")
va, vn, fa_, fn_, fb_ = pfosten(Pa, Ra, "v_"), pfosten(Pn, Rn, "v_"), pfosten(Pa, Ra, "f_"), pfosten(Pn, Rn, "f_"), pfosten(Pb, Rb, "f_")
print(f"S2 Sweep: Punkte am rechten Pfosten aus Referenzen, die ihn NICHT sehen (Tafel davor): alt {va}, neu {vn}; aus freien Referenzen: alt {fa_}, neu {fn_}, "
      f"mit --sicht_nachbarn {fb_} (gesamt alt {len(Pa)}, neu {len(Pn)}, nachbarn {len(Pb)})")
pruef(va >= 20, f"rote Probe S2 Sweep: alter Weg legt Scheinkanten an den Pfosten aus Referenzen, die nur die Tafel sehen ({va} >= 20)")
pruef(vn == 0, f"S2 Sweep mit --sicht: keine Punkte aus Referenzen, die die Stelle nicht sehen ({vn} == 0)")
pruef(fn_ >= 0.8 * fa_, f"S2 Sweep mit --sicht: freie Referenzen belegen den Pfosten wie vorher ({fn_} >= 0,8 x {fa_})")
# 03.12.2026 Befund TOR50 (S2 rot/gruen im Wechsel, 'gesamt alt' 4828/4757/4794): Pixel-Stichprobe ueber --maxpx zog torch.randperm OHNE Seed -> jeder Lauf andere Punkte.
# Klasse: Zufall ohne Seed im Rechenwerkzeug. Pruefung: gleicher Aufruf zweimal = bitgleiche Punkte (alt und --sicht).
(Pa2, Ra2) = sweep("alt", "_w"); (Pn2, Rn2) = sweep("sicht", "_w")
pruef(Pa.shape == Pa2.shape and np.array_equal(Pa, Pa2) and np.array_equal(Ra, Ra2), f"S2 Sweep reproduzierbar: zweiter Lauf alt bitgleich ({len(Pa)} / {len(Pa2)} Punkte)")
pruef(Pn.shape == Pn2.shape and np.array_equal(Pn, Pn2) and np.array_equal(Rn, Rn2), f"S2 Sweep reproduzierbar: zweiter Lauf --sicht bitgleich ({len(Pn)} / {len(Pn2)} Punkte)")

# ---- S3 nicht gesehen
t3 = os.path.join(TMP, "s3"); K3, BD3, _ = szene(8, 2, t3)
R3 = ES.sicht_ebene(K3, list(K3), fp(BD3), E, wolke=WT); neu3, voll3, _ = ES.wandbild(K3, R3, fp(BD3), E)
X3, U3, Z3, _ = ES.raster(E, ES.ZELLE_M); mP3 = (U3 > 2.0) & (U3 < 2.4) & (Z3 > 5) & (Z3 < 7); mL3 = (U3 < -1) & (Z3 > 5) & (Z3 < 7)
ng = float((R3["n_sehend"][mP3] < ES.N_MIN_SEHEND).mean()); gl = float((R3["n_sehend"][mL3] >= ES.N_MIN_SEHEND).mean()); fn3, an3 = fehler_am_pfosten(neu3)
print(f"S3: rechter Pfosten nicht gesehen {ng:.2f}, links gesehen {gl:.2f}, Wandbild am Pfosten gefuellt {an3:.2f} (Abw. {fn3}), Kaesten {ES.nicht_gesehen_stellen(R3, E)[:3]}")
pruef(ng > 0.9, f"S3: rechter Pfosten als 'nicht gesehen' markiert ({ng:.2f} > 0,9; nur 2 freie Kameras)")
pruef(gl > 0.9, f"S3: linker Teil gesehen ({gl:.2f} > 0,9)")
pruef(an3 < 0.1, f"S3: Wandbild an der nicht gesehenen Stelle leer, nicht gefuellt (Anteil {an3:.2f} < 0,1)")
pb = os.path.join(TMP, "s3_sicht.jpg"); ES.pruefbild(pb, neu3, R3, "test S3"); pruef(os.path.exists(pb), "Pruefbild geschrieben")
json.dumps(dict(R3["info"], nicht_gesehen=ES.nicht_gesehen_stellen(R3, E), faelle=R3["faelle"])); pruef(True, "Sicht-Info als JSON schreibbar (ebenen.json)")
pruef(not R2["info"]["kameras_ausgeschlossen"], f"S2: keine richtig orientierte Kamera als Fehlpose ausgeschlossen ({R2['info']['kameras_ausgeschlossen']})")
pruef(ES.zeile_aus_ebenen("/nicht/da.json") is None, "Tor-Zeile ohne ebenen.json = None (kein Absturz)")
print("BESTANDEN" if not fehler else f"{len(fehler)} FEHLER"); sys.exit(1 if fehler else 0)
