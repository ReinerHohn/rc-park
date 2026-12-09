#!/usr/bin/env python3
"""test_traufe_aus_fotos.py - Traufe des Hauptdachs aus Fotokanten (tools/traufe_aus_fotos.py, bauteile.traufkasten/traufe_einbauen, hand_vergleich), 21.11.2026.
Anlass Schwabentor-1120 (Nutzer "noch nicht gut"): Foto dicke dunkle Traufe, Modell duenne 2-cm-Scheibe; Ueberstand nur "aus der Wolke (vorlaeufig)".
Synthetisch: Turmseite +n (Wandebene 0,3 m hinter wand_halb), dunkle Untersicht vom Wandanschluss (z 29,5) zur Stirn (a 0,7, z 30,4..31,0), Dach 52 Grad, Himmel;
Kameras 1,6 m hoch in 8..80 m Abstand (Hoehenwinkel ~19..74 Grad), Bilder per Strahlschnitt gerendert, Rauschen.
  T1 Wandanschluss / Aussenkante auf +-0,1 m, Ueberstand 1,0 +-0,12; Stirn heller als Untersicht -> Unterkante gemessen (+-0,12)
  T2 Stirn so dunkel wie die Untersicht -> Unterkante NICHT erfunden (None), Seite trotzdem gueltig, Bau mit Druckmindestmass
  T3 alle Kameras gleicher Hoehenwinkel -> ungueltig (keine Triangulation); T4 5 Fotos -> ungueltig (Formfamilie)
  T5 Generator: Koerper steht in Stirnhoehe bis zur gemessenen Aussenkante; seit 29.11.2026 (Quelle als Feld) mit nur EINER gemessenen Seite KEIN Dach (frueher Wolkenscheibe = Rueckfall)
  T6 hand_vergleich wertet zeltdach_ueberstand "aus Fotos" (Quelle foto), ohne gueltigen Block weiter "wolke".
  T8 (24.11.2026) Stirn-Unterkante aus den 3D-Kanten der Kantenstufe (Traufzone): gefunden, ersetzt die ANNAHME; Guards Formfamilie/Linie/Rauschen/ohne Datei.
  T9 (29.11.2026) helle waagrechte Linie AUF der Dachflaeche ueber/innerhalb der Traufe: Aussenkante = aeusserste Kante, nicht die hoechste (Dreiervergleich 1128i).
  T11 (29.11.2026) Traufkaesten enden auf dem Traufring (waagrechte Traufe), nicht auf z_oben der einzelnen Seite.
  T10 (29.11.2026) Ueberstand 1,0 m, dunkle Wand: Wandanschluss = echte Spitze, nicht die Flanke der Traufspitze am Rand des Suchfensters (Schwabentor +d)."""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 09.12.2026: sonst 350 CPU-Kernsekunden fuer 17 s Test (spinnende OpenBLAS-Faeden in projektion)
import sys, json, math, tempfile, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, flaeche_ortho as FO, traufe_aus_fotos as T

fehler = []
def pruef(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: fehler.append(text)

H, A_W, Z_W, A_O, Z_U, Z_O, NEIG = 5.0, -0.3, 29.5, 0.7, 30.4, 31.0, math.radians(52)
D = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], wand_halb=[H, H], z0=30.0, schritt=0.5)
YW, YO = H + A_W, H + A_O
POLY = [(YW, 0.0), (YW, Z_W), (YO, Z_U), (YO, Z_O), (0.0, Z_O + YO * math.tan(NEIG)), (-20.0, Z_O + YO * math.tan(NEIG))]   # Querschnitt (y, z), in x unendlich


def kamera(dist, x, hoehe=1.6, W=640, Hb=480):
    C = np.array([x, H + dist, hoehe]); ziel = np.array([0.0, H, 30.2]); zv = ziel - C; zv /= np.linalg.norm(zv)
    xv = np.cross(zv, [0, 0, 1.0]); xv /= np.linalg.norm(xv); yv = np.cross(zv, xv); Rm = np.stack([xv, yv, zv]); f = 420.0 * np.linalg.norm(ziel - C) / 30.0
    return dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=(-Rm @ C).tolist(), f_px=f, cx=W / 2, cy=Hb / 2, k1=0.0, bild=[W, Hb]), C, Rm


def rendern(c, C, Rm, stirn=120.0, rng=None, poly=None, farben=None):
    POLY_ = POLY if poly is None else poly
    W, Hb = c["bild"]; u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(Hb) + 0.5); r = np.stack([(u - c["cx"]) / c["f_px"], (v - c["cy"]) / c["f_px"], np.ones_like(u)], -1) @ Rm
    ry, rz = r[..., 1], r[..., 2]; best = np.full(u.shape, np.inf); wer = np.full(u.shape, -1)
    for k, ((y0, z0), (y1, z1)) in enumerate(zip(POLY_[:-1], POLY_[1:])):        # Strahl (C_y + l ry, C_z + l rz) gegen Strecke
        ey, ez = y1 - y0, z1 - z0; den = ry * (-ez) - rz * (-ey)
        with np.errstate(divide="ignore", invalid="ignore"):
            l = ((y0 - C[1]) * (-ez) - (z0 - C[2]) * (-ey)) / den; s = (ry * (z0 - C[2]) - rz * (y0 - C[1])) / den
        hit = (np.abs(den) > 1e-12) & (l > 0) & (s >= 0) & (s <= 1) & (l < best); best[hit] = l[hit]; wer[hit] = k
    farbe = np.array([190.0, 45.0, stirn, 80.0, 80.0] if farben is None else farben, float); im = np.where(wer >= 0, farbe[np.clip(wer, 0, len(farbe) - 1)], np.where(rz > 0, 235.0, 110.0))
    if rng is not None: im = im + rng.normal(0, 4, im.shape)
    return cv2.GaussianBlur(np.clip(im, 0, 255).astype(np.uint8), (0, 0), 0.8)


def messen(kams, stirn=120.0, min_fotos=10, poly=None, farben=None):          # synthetisch rauschfrei genug fuer 10 Fotos; die echte Schwelle (MIN_FOTOS) prueft T4b
    rng = np.random.default_rng(1); o = np.array(D["o"]); e, t, h, hl = T.rahmen(D, "+n"); A, Z = T.gitter(D["z0"]); Ms, SGs, EL = [], [], []
    for dist, x in kams:
        c, C, Rm = kamera(dist, x); im = rendern(c, C, Rm, stirn, rng, poly, farben)
        r = T.foto_karte(im, lambda X, c=c: FO.projektion(X, c)[:2], o, e, t, h, hl, A, Z)
        if r is None: continue
        Ms.append(r[0]); SGs.append(r[1]); EL.append(math.degrees(math.atan2(D["z0"] - C[2], dist)))
    if os.environ.get("TRAUFE_DUMP") and Ms: np.savez(os.environ["TRAUFE_DUMP"] + f"_{len(Ms)}_{int(stirn)}.npz", A=A, Z=Z, M=np.array(Ms), SG=np.array(SGs), EL=np.array(EL), S=T._summe(np.array(Ms, float), np.ones(len(Ms), bool)))   # Diagnose
    return T.auswerten(A, Z, np.array(Ms), np.array(SGs), np.array(EL), min_fotos=min_fotos) if Ms else dict(gueltig=False, grund="keine Deckung")


KAMS = [(dd, x) for dd, x in zip((8, 10, 12, 15, 18, 22, 27, 33, 40, 50, 62, 80), (-2, 1, 3, -1, 2, -3, 0, 2, -2, 1, -1, 3))]
E = messen(KAMS)
print("  T1:", {k: E.get(k) for k in ("gueltig", "a_wand", "z_wand", "a_aussen", "z_oben", "z_unten", "ueberstand", "untersicht_grad", "grund", "kandidaten", "stirn_suche")})
pruef(E.get("gueltig") is True, f"T1 Seite gueltig ({E.get('grund')})")
pruef(E.get("a_wand") is not None and abs(E["a_wand"] - A_W) <= 0.1 and abs(E["z_wand"] - Z_W) <= 0.1, f"T1 Wandanschluss a {E.get('a_wand')} z {E.get('z_wand')} (Soll {A_W} / {Z_W} +- 0,1)")
pruef(E.get("a_aussen") is not None and abs(E["a_aussen"] - A_O) <= 0.1 and abs(E["z_oben"] - Z_O) <= 0.1, f"T1 Aussenkante a {E.get('a_aussen')} z {E.get('z_oben')} (Soll {A_O} / {Z_O} +- 0,1)")
pruef(E.get("ueberstand") is not None and abs(E["ueberstand"] - (A_O - A_W)) <= 0.12, f"T1 Ueberstand {E.get('ueberstand')} (Soll {A_O - A_W:.2f} +- 0,12)")
pruef(E.get("z_unten") is not None and abs(E["z_unten"] - Z_U) <= 0.12, f"T1 Stirn-Unterkante {E.get('z_unten')} (Soll {Z_U} +- 0,12, Stirn heller als Untersicht)")
E2 = messen(KAMS, stirn=45.0)
pruef(E2.get("gueltig") is True and E2.get("z_unten") is None and abs(E2.get("z_unten_bau", 0) - (E2.get("z_oben", 0) - T.STIRN_MIN_M)) < 1e-6,
      f"T2 Stirn wie Untersicht: Unterkante nicht erfunden (z_unten {E2.get('z_unten')}, Bau {E2.get('z_unten_bau')}), gueltig {E2.get('gueltig')}")
E3 = messen([(20, x) for x in (-3, -2, -1, 0, 1, 2, 3, -2.5, 2.5, 0.5)])
pruef(E3.get("gueltig") is False, f"T3 gleicher Hoehenwinkel -> ungueltig ({E3.get('grund')})")
E4 = messen(KAMS[::3][:5] if len(KAMS[::3]) >= 5 else KAMS[:5])
pruef(E4.get("gueltig") is False, f"T4 nur 5 Fotos -> ungueltig ({E4.get('grund')})")
E4b = messen(KAMS, min_fotos=T.MIN_FOTOS)
pruef(E4b.get("gueltig") is False and T.MIN_FOTOS >= 20, f"T4b 12 Fotos unter der echten Schwelle MIN_FOTOS {T.MIN_FOTOS} -> ungueltig ({E4b.get('grund')})")

# ---- T12 (09.12.2026) GPU-Weg foto_karte_gpu = CPU-Weg foto_karte (GPU-Wache: 1715 CPU-Kernsekunden je Lauf). Ohne CUDA laeuft derselbe torch-Code auf dem
# torch-CPU-Geraet (Logik pruefbar); Bildskala sx/sy und Verzerrung k1 != 0 mitgeprueft. Echt (kurz_20261208_220518): 23/24 Fotos bitgleich, 1 Foto 1 ulp
# (float32) in 0,008 % der Zellen (BLAS-Matmul vs. drei Produkte), JSON + Bild der ganzen Stufe bytegleich.
import torch
from scipy.ndimage import map_coordinates
dev_ = torch.device("cuda") if torch.cuda.is_available() else torch.device("cpu")
rng_ = np.random.default_rng(7); B_ = rng_.normal(0, 30, (97, 131)).astype(np.float32); rr_, ss_ = rng_.uniform(2.1, 94.4, 5000), rng_.uniform(2.1, 128.3, 5000)
bl_ = T._bilinear_gpu(torch, torch.as_tensor(B_, device=dev_), torch.as_tensor(rr_, device=dev_), torch.as_tensor(ss_, device=dev_)).cpu().numpy()
pruef(np.array_equal(bl_, map_coordinates(B_, [rr_, ss_], order=1, mode="nearest")), f"T12a bilineare Abtastung ({dev_.type}) bitgleich zu scipy map_coordinates(order=1)")
o_ = np.array(D["o"]); e_, t_, h_, hl_ = T.rahmen(D, "+n"); A_, Z_ = T.gitter(D["z0"]); n_gl = n_ = 0; dmax_ = 0.0; rng = np.random.default_rng(1)
for k1_, sk_ in ((0.0, 1.0), (-0.03, 0.5)):
    for dist, x in KAMS[::3]:
        c, C, Rm = kamera(dist, x); c["k1"] = k1_; im = rendern(c, C, Rm, 120.0, rng)
        if sk_ != 1.0: im = cv2.resize(im, None, fx=sk_, fy=sk_, interpolation=cv2.INTER_AREA)
        a_ = T.foto_karte(im, lambda X, c=c, s=sk_: (FO.projektion(X, c)[0] * [s, s], FO.projektion(X, c)[1]), o_, e_, t_, h_, hl_, A_, Z_)
        b_ = T.foto_karte_gpu(im, c, sk_, sk_, o_, e_, t_, h_, hl_, A_, Z_, dev=dev_); n_ += 1
        if (a_ is None) != (b_ is None): dmax_ = np.inf; continue
        if a_ is None: n_gl += 1; continue
        n_gl += int(np.array_equal(a_[0], b_[0]) and np.array_equal(a_[1], b_[1])); dmax_ = max(dmax_, float(np.abs(a_[1] - b_[1]).max()))
pruef(dmax_ <= 1e-6 and n_gl >= n_ - 1, f"T12b foto_karte_gpu ({dev_.type}) = foto_karte: {n_gl}/{n_} Fotos bitgleich, max |dSG| {dmax_:.2g} (<= 1e-6, Rest nur Rundung der Projektion)")
T._GPU.clear(); os.environ["RCPARK_TRAUFE_GPU"] = "aus"; pruef(T._gpu() is None, "T12c Schalter RCPARK_TRAUFE_GPU=aus -> CPU-Weg (Rueckfall bleibt)")
T._GPU.clear(); os.environ.pop("RCPARK_TRAUFE_GPU")

# ---- T5 Generator --------------------------------------------------------------------------------------------------------------------------
if not E.get("gueltig"): print(f"FEHLER: {len(fehler)} (T5/T6 ohne gueltige Messung uebersprungen)"); sys.exit(1)
import bauteile as BT
from manifold3d import Manifold as M
sch = [[round(z, 2), -(H + 0.5) + 1.28 ** -1 * 0 - (z - 30.0) / math.tan(NEIG), (H + 0.5) - (z - 30.0) / math.tan(NEIG), -(H + 0.5) + (z - 30.0) / math.tan(NEIG), (H + 0.5) - (z - 30.0) / math.tan(NEIG), 500, []]
       for z in np.arange(30.0, 34.01, 0.5)]
blk = dict(gueltig=True, seiten={"+n": E, "-n": dict(gueltig=False, grund="keine Kamera sieht die Traufe dieser Seite")}, gueltige_seiten=["+n"])
from _test_fotodach import fotodach
def mit_fotodach(Dd, seiten):
    """29.11.2026 Quelle als Feld: Dach nur mit Foto-Dachflaeche + Fototraufe auf ALLEN Seiten (synthetische Dachflaeche wie die Scheiben)."""
    X = fotodach(dict(Dd, scheiben=sch), E["z_oben"], 34.0, (H + 0.5) - 4.0 / math.tan(NEIG))
    X["traufe_foto"] = dict(gueltig=True, seiten=seiten, gueltige_seiten=[s_ for s_, e_ in seiten.items() if e_.get("gueltig")]); return X
with tempfile.TemporaryDirectory() as td:
    # T5a (29.11.2026, frueher: "ungemessene Seite -n bleibt bei der Wolkenscheibe" = Rueckfall Wolke, jetzt ROT): nur +n gemessen -> Dach NICHT gebaut, -n/-d/+d benannt
    pj = os.path.join(td, "dach_profil.json"); json.dump(mit_fotodach(D, blk["seiten"]), open(pj, "w"))
    R0_ = M.cube((2 * H, 2 * H, 32)).translate((-H, -H, 0)); k, bel = BT.dach_aus_profil(R0_, pj)
    pruef(abs(k.volume() - R0_.volume()) < 1e-6 and all(any(x.get("rolle") == "nicht_gebaut" and f"Traufe {s_}" in x["element"] for x in bel) for s_ in ("-n", "-d", "+d")),
          f"T5a nur +n aus Fotos: Dach NICHT gebaut (kein Wolken-Rueckfall), Belege {[x['element'][:28] for x in bel if x.get('rolle') == 'nicht_gebaut']}")
    # T5b alle Seiten gemessen (dieselbe Messung je Seite, synthetisch): Traufkasten +n bis zur Aussenkante
    pj = os.path.join(td, "dach_profil.json"); json.dump(mit_fotodach(D, {s_: E for s_ in ("+n", "-n", "+d", "-d")}), open(pj, "w"))
    k, bel = BT.dach_aus_profil(R0_, pj)
    STR_ = M.cube((2.0, 40.0, 80.0)).translate((-1.0, -20.0, -10.0))      # Streifen |x| < 1 m: Ausdehnung der +n/-n-Seite ohne die Ecken der d-Seiten-Kaesten (29.11.: alle 4 Seiten gebaut)
    def ausdehnung(z): b = (k ^ STR_).slice(z).bounds(); return b
    b = ausdehnung((E["z_unten_bau"] + E["z_oben"]) / 2)
    pruef(abs(b[3] - (H + E["a_aussen"])) <= 0.03, f"T5 Koerper in Stirnhoehe bis y {b[3]:.2f} (Soll Aussenkante {H + E['a_aussen']:.2f})")
    bz = ausdehnung(E["z_wand"] + 0.05)
    pruef(bz[3] <= H + 0.02, f"T5 knapp ueber dem Wandanschluss keine Platte vor der Wand (y {bz[3]:.2f}, Untersicht steigt nach aussen)")
    pruef(any("Traufkasten +n aus Fotos" in x["element"] and (x.get("gestalt_quelle") or {}).get("werkzeug") == "traufe_aus_fotos" for x in bel), "T5 Belege: Traufkasten +n aus Fotos mit gestalt_quelle")
    pruef(k.genus() >= 0 and k.num_vert() > 0 and k.status().name == "NoError", "T5 Koerper gueltig")
    # ---- T6 hand_vergleich --------------------------------------------------------------------------------------------------------------
    os.makedirs(os.path.join(td, "obj", "audit")); ob = os.path.join(td, "obj", "objekt.json"); json.dump({}, open(ob, "w"))
    json.dump(dict(quelle="test", bauteile=[dict(bauteil="zeltdach_ueberstand", masse=dict(ueberstand=1.0), toleranz_m=0.3)]), open(os.path.join(td, "obj", "referenz_hand.json"), "w"))
    def hv(block):
        json.dump(dict(D, scheiben=sch, **({"traufe_foto": block} if block else {})), open(os.path.join(td, "obj", "audit", "dach_profil.json"), "w"))
        r_ = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_vergleich.py"), ob], capture_output=True, text=True)
        if r_.returncode != 0: print(r_.stdout[-500:], r_.stderr[-1500:])
        return next(b for b in json.load(open(os.path.join(td, "obj", "audit", "hand_vergleich.json")))["bauteile"] if b["bauteil"] == "zeltdach_ueberstand")
    h1 = hv(blk); h0 = hv(dict(blk, gueltig=False))
    pruef(h1.get("quelle") == "foto" and abs(h1["masse"]["ueberstand"]["ist"] - E["ueberstand"]) < 1e-6, f"T6 hand_vergleich: Ueberstand {h1['masse']['ueberstand']['ist']} aus {h1.get('quelle')}")
    pruef(h0.get("quelle") == "wolke", f"T6 ohne gueltigen Fotoblock bleibt die Quelle 'wolke' ({h0.get('quelle')})")

# ---- T7 offener Umgang unter der Traufe (Schwabentor: helle->dunkle Kante z 36,18 = Unterkante des Umgangs 35,92..36,97): Kasten erst ueber dem Raehm ---------------
U = dict(gefunden=True, z0=Z_W - 0.2, z1=30.3)
E7 = T.umgang_anpassen(dict(E2), U)
pruef(E7.get("z_wand_bau") == 30.3 and E7.get("z_unten_bau") == 30.3 and E7.get("untersicht_grad") == 0.0 and "ANNAHME" in E7.get("unterkante_quelle", ""),
      f"T7 Umgang: Kasten ab Raehm z {E7.get('z_wand_bau')}, Untersicht waagrecht ({E7.get('untersicht_grad')} Grad), als ANNAHME markiert")
pruef(T.umgang_anpassen(dict(E2), dict(U, z1=20.0)) == E2 and T.umgang_anpassen(dict(E2), None) == E2 and T.umgang_anpassen(dict(E), U).get("z_unten") == E.get("z_unten"),
      "T7 Umgang weit unter der Traufe / ohne Umgang: unveraendert; gemessene Stirn-Unterkante bleibt")
with tempfile.TemporaryDirectory() as td:
    pj = os.path.join(td, "dach_profil.json"); json.dump(mit_fotodach(D, {"+n": E7, "-n": E, "+d": E, "-d": E}), open(pj, "w"))
    k7, bel7 = BT.dach_aus_profil(M.cube((2 * H, 2 * H, 32)).translate((-H, -H, 0)), pj)
    b_lauf = (k7 ^ STR_).slice((Z_W + 30.3) / 2).bounds(); b_stirn = (k7 ^ STR_).slice((30.3 + E7["z_oben"]) / 2).bounds()
    pruef(b_lauf[3] <= H + 0.02 and abs(b_stirn[3] - (H + E7["a_aussen"])) <= 0.03, f"T7 Generator: im Umgang kein Kasten (y {b_lauf[3]:.2f}), darueber Stirn bis y {b_stirn[3]:.2f}")
    pruef(any("Laufgang bleibt offen" in x.get("hinweis", "") for x in bel7), "T7 Beleg nennt den Umgang")

# ---- T8 Stirn-Unterkante aus den 3D-Kanten der Kantenstufe (24.11.2026, Befund 1122 Nord: ANNAHME 'Untersicht in Raehmhoehe' statt Messung) -------------------
def linie(z, refs, n_=240, x0=-0.6 * H, x1=0.6 * H, rng=np.random.default_rng(3)):
    x = rng.uniform(x0, x1, n_); return np.c_[x, np.full(n_, H + A_O) + rng.normal(0, 0.03, n_), np.full(n_, z) + rng.normal(0, 0.012, n_)], np.resize(np.asarray(list(refs)), n_)
rng8 = np.random.default_rng(8)
Pu, Ru = linie(Z_U, range(5)); Po, Ro = linie(Z_O, range(5)); Pn = np.c_[rng8.uniform(-3, 3, 150), H + A_O + rng8.uniform(-0.2, 0.2, 150), rng8.uniform(Z_W, Z_O, 150)]
P8 = np.vstack([Pu, Po, Pn]); R8 = np.concatenate([Ru, Ro, rng8.integers(0, 9, 150)])
E8 = dict(E2); z8, b8 = T.stirn_aus_kanten(P8, R8, D, "+n", E8)
pruef(z8 is not None and abs(z8 - Z_U) <= 0.05, f"T8 Stirn-Unterkante aus Kantenpunkten z {z8} (Soll {Z_U} +- 0,05; {b8})")
E8b = T.umgang_anpassen(T.stirn_einsetzen(E8, z8, b8), dict(gefunden=True, z0=Z_W - 0.2, z1=30.3))
pruef(E8b.get("z_unten") is not None and abs(E8b["z_unten"] - Z_U) <= 0.05 and E8b.get("stirn_gemessen") is True, f"T8 eingesetzt: z_unten {E8b.get('z_unten')}, Stirn {E8b.get('stirn_m')} m")
pruef("ANNAHME" not in str(E8b.get("unterkante_quelle")) and "Fotokanten" in str(E8b.get("unterkante_quelle")),
      f"T8 rote Probe: mit Umgang KEINE ANNAHME mehr (alter Weg: umgang_anpassen setzt 'Untersicht in Raehmhoehe') - Quelle {E8b.get('unterkante_quelle')}")
pruef(T.stirn_einsetzen(dict(E), Z_U + 0.2, b8).get("z_unten") == E.get("z_unten"), "T8 gemessene 2D-Unterkante wird nicht ueberschrieben")
z_, b_ = T.stirn_aus_kanten(P8, np.concatenate([np.resize([0, 1], len(Pu)), Ro, rng8.integers(0, 9, 150)]), D, "+n", E8)
pruef(z_ is None and "Referenzfotos" in b_.get("grund", ""), f"T8 Guard Formfamilie: Unterkante aus nur 2 Fotos verworfen ({b_.get('grund')})")
Pk, Rk = linie(Z_U, range(5), x0=0.0, x1=0.4); z_, b_ = T.stirn_aus_kanten(np.vstack([Pk, Po, Pn]), np.concatenate([Rk, Ro, rng8.integers(0, 9, 150)]), D, "+n", E8)
pruef(z_ is None and "Linie" in b_.get("grund", ""), f"T8 Guard Linie: Haufen an einer Stelle verworfen ({b_.get('grund')})")
z_, b_ = T.stirn_aus_kanten(np.vstack([Po, Pn]), np.concatenate([Ro, rng8.integers(0, 9, 150)]), D, "+n", E8)
pruef(z_ is None, f"T8 Guard nur Rauschen + Oberkante: keine Unterkante erfunden ({b_.get('grund')})")
pruef(T.stirn_aus_kanten(None, None, D, "+n", E8)[0] is None, "T8 ohne sweep.npz: Fallback (None)")

# ---- T9 (29.11.2026, Dreiervergleich 1128i: Traufe -d z 38,32 statt 37,72 -> Dach 0,3..0,6 m zu hoch/breit): waagrechte Linie AUF der Dachflaeche (Schneefang-
# gitter/Ziegelreihe) oberhalb und innerhalb der Traufkante. Die Traufkante ist die AEUSSERSTE waagrechte Kante vor der Wand; eine hoehere Kante weiter innen liegt auf
# dem Dach (von unten hinter der Traufe verdeckt). Alte Regel 'hoechster bestaetigter Kandidat' nahm die Dachlinie.
L9 = 0.6; Y9a, Y9b = YO - L9, YO - L9 - 0.15
POLY9 = POLY[:4] + [(Y9a, Z_O + L9 * math.tan(NEIG)), (Y9b, Z_O + (L9 + 0.15) * math.tan(NEIG)), (0.0, Z_O + YO * math.tan(NEIG)), (-20.0, Z_O + YO * math.tan(NEIG))]
E9 = messen(KAMS, poly=POLY9, farben=[190.0, 45.0, 120.0, 80.0, 215.0, 80.0, 80.0])
print("  T9:", {k: E9.get(k) for k in ("gueltig", "a_aussen", "z_oben", "kandidaten", "aussen_regel")})
pruef(E9.get("gueltig") is True and abs(E9.get("a_aussen", 9) - A_O) <= 0.1 and abs(E9.get("z_oben", 99) - Z_O) <= 0.1,
      f"T9 Dachlinie {L9} m innerhalb der Traufe: Aussenkante a {E9.get('a_aussen')} z {E9.get('z_oben')} (Soll {A_O} / {Z_O} +- 0,1, nicht die Dachlinie a {YO - L9 - H:.2f} z {Z_O + L9 * math.tan(NEIG):.2f})")
# ---- T11 (29.11.2026) Seiten mit verschiedener gemessener Aussenkante (Streuung 0,56 m am Schwabentor): Kaesten enden alle auf dem Traufring (waagrechte Traufe),
# kein Kasten steht ueber/unter dem Dachrand (alter Weg: Kasten bis z_oben der Seite -> Doppelkante am Foto).
E11a = dict(E, z_oben=E["z_oben"] + 0.3); E11b = dict(E, z_oben=E["z_oben"] - 0.2)
D11 = dict(D, scheiben=sch, traufe_foto=dict(gueltig=True, seiten={"+n": E11a, "-n": E11b, "+d": dict(E)}, gueltige_seiten=["+n", "-n", "+d"]))
P11, K11, _ = BT.traufe_einbauen([list(p) for p in sch], D11)
zr11 = next(p[0] for p in P11 if len(p) > 6 and p[6] == "traufe_foto")
pruef(len(K11) == 3 and all(abs(k.bounding_box()[5] - zr11) <= 1e-6 for k in K11), f"T11 Kasten-Oberkanten {[round(k.bounding_box()[5], 3) for k in K11]} = Traufring z {zr11}")

# ---- T10 (29.11.2026, Schwabentor +d in 1128i ungueltig -> Traufe aus der Wolke): Ueberstand 1,0 m, Wand kaum heller als die Untersicht - die Traufspitze ragt
# ueber den Rand des Wand-Suchfensters (a <= 0,8); alter Weg nahm deren FLANKE bei a 0,80 als Wandanschluss (synthetisch z 31,24, Aussenkante dann 31,76).
A10 = 1.0; Y10 = H + A10
POLY10 = [(YW, 0.0), (YW, Z_W), (Y10, Z_U), (Y10, Z_O), (0.0, Z_O + Y10 * math.tan(NEIG)), (-20.0, Z_O + Y10 * math.tan(NEIG))]
E10 = messen(KAMS, poly=POLY10, farben=[70.0, 45.0, 120.0, 80.0, 80.0])
pruef(E10.get("gueltig") is True and abs(E10.get("a_wand", 9) - A_W) <= 0.1 and abs(E10.get("z_wand", 99) - Z_W) <= 0.1 and abs(E10.get("a_aussen", 9) - A10) <= 0.1
      and abs(E10.get("z_oben", 99) - Z_O) <= 0.1, f"T10 Wandanschluss ist eine echte Spitze, nicht die Flanke der Traufe am Fensterrand: Wand a {E10.get('a_wand')} z {E10.get('z_wand')} "
      f"(Soll {A_W} / {Z_W}), Aussenkante a {E10.get('a_aussen')} z {E10.get('z_oben')} (Soll {A10} / {Z_O})")

print(f"{'FEHLER: ' + str(len(fehler)) if fehler else 'alle Tests bestanden'}")
sys.exit(1 if fehler else 0)
