#!/usr/bin/env python3
"""test_gegenbogen.py - P-D 16.12.2026 (Befund ERFINDUNG OHNE FOTOBELEG Tordurchfahrt f00/f01, Lauf kurz_20261216_092156; Foto
eigen__eigen__IMG_20261123_153636_usb0: am Ende des Torwegs zeigt das Foto die Gegenoeffnung als Rundbogen, das Modell einen Kasten mit gerader Oberkante).
Klasse: Gestalt der Stirn-INNENSEITE nie gemessen - die Stirn bekam nur den lichten Querschnitt der Aussenoeffnung, der Kasten endete rechteckig davor.
Fix: durchfahrt_innen_fotos.gegenbogen_messen (Kanten-Tiefen-Sweep der Bogenlinie aus Fotos, die durch den Torweg sehen; >= 3 einige Fotos, Spreizung
>= 20 Grad, Tiefe aus der Triangulation), eintragen -> innen.stirn_vorn_bogen, bauteile.stirn_innenbogen (gleicher Bogen-Baustein wie die Aussenoeffnung).
 A Synthetische Fotos (bekannter Rundbogen in bekannter Tiefe, 4 Kameras ueber 30 Grad): Messung trifft Form, Masse, Tiefe; Rueckprojektion <= GB_RUECK_PX.
 B Zwei Kameras / enge Spreizung: kein Urteil (nichts erfinden).
 C eintragen: Messung der Gegenseite -> stirn_vorn_bogen im eigenen Rahmen + Stirntiefen-Quelle; ohne Messung ANNAHME + Fotoauftrag.
 D Generator: Stirn-Innenseite ist BOGEN (Zwickel bleibt Mauer), nicht Rechteck und nicht nur die lichte Oeffnung (rot am alten Stand).
Aufruf: tools/py tools/test_gegenbogen.py   rc 0 = gruen (CPU, ~1 min)."""
import sys, os, json, copy, tempfile
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import durchfahrt_innen_fotos as DI, bauteile as BT
from durchfahrt_pruefen import _bogen_z
from manifold3d import Manifold as M

FEHLER = []
def pruef(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: FEHLER.append(text)

# Rahmen wie Schwabentor f01 (Kameraseite) vereinfacht: Fassade bei x = 0, Normale -x (aussen), Torweg Richtung +x; Gegenfassade bei x = DICKE
DICKE = 11.7; o = np.array([0.0, 0.0]); d = np.array([0.0, -1.0]); n = np.array([-1.0, 0.0])
X = dict(form="rund", u=0.0, breite=7.0, kaempfer=5.0, scheitel=9.0, unten=0.0, durchfahrt=True, gebaut=True)     # eigene Oeffnung weit: verdeckt nicht
SOLL = dict(form="korb", u=-0.2, breite=5.1, kaempfer=4.0, scheitel=7.05, w=11.25)
GB0 = dict(u=0.0, breite=4.4, kaempfer=3.8, scheitel=6.65, form="spitz")                                           # Startwert = Aussenoeffnung Gegenseite


def kamera(C, ziel, f=700.0, W=800, H=1000):
    z = ziel - C; z /= np.linalg.norm(z); xa = np.cross(z, [0, 0, 1.0]); xa /= np.linalg.norm(xa); ya = np.cross(z, xa)
    R = np.vstack([xa, ya, z]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2, bild=[W, H])


def foto(K, pfad, rng):
    """Strahl je Pixel auf die Stirnebene w = SOLL.w: in der Bogenoeffnung hell (Strasse), sonst Stein (dunkel, Fugenraster)."""
    W, H = K["bild"]; R = cv2.Rodrigues(np.array(K["rvec"]))[0]; t = np.array(K["t"]); C = -R.T @ t
    v, u = np.mgrid[0:H, 0:W].astype(float); r = np.stack([(u - K["cx"]) / K["f_px"], (v - K["cy"]) / K["f_px"], np.ones_like(u)], -1) @ R
    lam = (SOLL["w"] - C[0]) / np.where(np.abs(r[..., 0]) > 1e-9, r[..., 0], 1e-9); P = C + lam[..., None] * r
    uu = (P[..., :2] - o) @ d - SOLL["u"]; zz = P[..., 2]; hb = SOLL["breite"] / 2
    innen = (np.abs(uu) < hb) & (zz > 0) & (zz < _bogen_z(SOLL["form"], hb, SOLL["kaempfer"], SOLL["scheitel"], uu))
    stein = 70 + 25 * ((np.floor(zz / 0.3) + np.floor((P[..., 1] + 0.3 * (np.floor(zz / 0.3) % 2)) / 0.6)) % 2)
    g = np.where(innen, 190 + 20 * np.sin(P[..., 1] * 3), stein) + rng.normal(0, 4, (H, W))
    cv2.imwrite(pfad, np.clip(np.repeat(g[..., None], 3, -1), 0, 255).astype(np.uint8))


def kams_bauen(td, standorte):
    rng = np.random.default_rng(5); k = {}
    for i, C in enumerate(standorte):
        K = kamera(np.array(C, float), np.array([DICKE, 0.2, 4.5])); pf = os.path.join(td, f"k{i}.jpg"); foto(K, pf, rng); k[f"k{i}"] = (K, pf)
    return k


alt = not hasattr(DI, "gegenbogen_messen")
if alt:
    pruef(False, "durchfahrt_innen_fotos.gegenbogen_messen fehlt (alter Stand: Stirn-Innenseite nie gemessen)")
else:
    DI.STIRN_MAX = 1.5                                   # Suchtiefe nur fuer die Testlaufzeit verkuerzt (Soll liegt 0,45 m vor der Gegenfassade)
    print("A Synthetischer Rundbogen in Tiefe 11,25, 4 Kameras ueber ~30 Grad")
    with tempfile.TemporaryDirectory() as td:
        kams = kams_bauen(td, [(-9.0, 4.0, 1.7), (-10.0, -4.5, 1.6), (-7.0, 0.5, 1.8), (-12.0, 1.5, 1.6)])
        R = DI.gegenbogen_messen(kams, o, d, n, X, 0.0, DICKE, GB0)
        print("   ", {k: R.get(k) for k in ("ok", "grund", "form", "u", "breite", "kaempfer", "scheitel", "w", "n_fotos", "spreizung_grad", "rueck_px_median")})
        pruef(R.get("ok"), f"Messung ok ({R.get('grund')})")
        pruef(abs(R.get("w", 0) - SOLL["w"]) <= 0.2, f"Tiefe trianguliert {R.get('w')} (Soll {SOLL['w']} +- 0,2)")
        for k_ in ("u", "breite", "kaempfer", "scheitel"):
            pruef(abs(R.get(k_, 0) - SOLL[k_]) <= 0.15, f"{k_} {R.get(k_)} (Soll {SOLL[k_]} +- 0,15)")
        pruef(R.get("form") == "korb" or (R.get("form_abstand_m") or 9) <= DI.TOL_M, f"Form {R.get('form')} (Abstand der Familien {R.get('form_abstand_m')} m)")
        pruef((R.get("rueck_px_median") or 99) <= DI.GB_RUECK_PX, f"Rueckprojektion Kante-zu-Kante {R.get('rueck_px_median')} px <= {DI.GB_RUECK_PX}")
        pruef(R.get("spreizung_grad", 0) >= DI.GB_SPREIZUNG_MIN and R.get("n_fotos", 0) >= 3, f"{R.get('n_fotos')} Fotos einig, Spreizung {R.get('spreizung_grad')} Grad")
    print("B Zwei Kameras / gleiche Richtung -> kein Urteil")
    with tempfile.TemporaryDirectory() as td:
        kams = kams_bauen(td, [(-9.0, 0.5, 1.7), (-10.0, 0.8, 1.6)])
        R2 = DI.gegenbogen_messen(kams, o, d, n, X, 0.0, DICKE, GB0)
        pruef(not R2.get("ok"), f"2 Fotos -> nicht ok ({R2.get('grund')})")

print("C eintragen: Gegenseite misst den Bogen dieser Stirn")
GQ_ = dict(id="fm:durchfahrt_innen_fotos:t", werkzeug="durchfahrt_innen_fotos", art="foto", n_fotos=26, fotos=[f"k{i}" for i in range(26)])
OE = {"f00": dict(o=[DICKE, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], oeffnungen=[]), "f01": dict(o=[0.0, 0.0], d=[0.0, -1.0], n=[-1.0, 0.0], oeffnungen=[])}
X00 = dict(form="spitz", u=0.0, breite=4.4, kaempfer=3.8, scheitel=6.65, unten=0.0, durchfahrt=True, gebaut=True, gegen="f01", dicke_m=DICKE, tiefe_m=5.9)
B00 = dict(ok=True, art="flach", decke=7.3, decke_mad=0.3, stirn_vorn=0.75, gestalt_quelle=GQ_)
GBM = dict(ok=True, form="korb", u=-0.2, breite=5.1, kaempfer=4.0, scheitel=7.05, w=11.25, stirn_hinten=0.45, w_bereich=[11.1, 11.4], n_fotos=4, spreizung_grad=28.8,
           rueck_px_median=0.8, form_abstand_m=0.16, gestalt_quelle=dict(GQ_, n_fotos=4))
x0 = copy.deepcopy(X00); DI.eintragen(x0, copy.deepcopy(B00), dict(ok=False, grund="keine Decke", gegen_bogen=GBM), oe=OE, fid="f00", w={})
sb = (x0.get("innen") or {}).get("stirn_vorn_bogen")
pruef(sb is not None, "innen.stirn_vorn_bogen gesetzt")
if sb:
    pruef(abs(sb["u"] - 0.2) < 1e-6 and abs(sb["tiefe"] - 0.45) < 1e-6, f"im Rahmen f00: u {sb['u']} (Soll +0,2, Achse gespiegelt), Tiefe {sb['tiefe']} (Soll 0,45)")
    pruef(sb["form"] == "korb" and sb["breite"] == 5.1, "Form/Masse uebernommen")
pruef(any("Bogenkante Durchblick von f01" in str(b) for b in (x0.get("innen") or {}).get("stirn_beleg", {}).get("vorn", [])), "Bogenkante zaehlt als Stirntiefen-Quelle")
x1 = copy.deepcopy(X00); DI.eintragen(x1, copy.deepcopy(B00), dict(ok=False, grund="keine Decke", gegen_bogen=dict(ok=False, grund="nur 2 Fotos")), oe=OE, fid="f00", w={})
an1 = " | ".join(x1["innen"]["annahmen"])
pruef("stirn_vorn_bogen" not in x1["innen"] and "Bogen der Stirn-Innenseite NICHT gemessen" in an1 and "Fotoauftrag" in an1, "ohne Messung: kein Bogen, ANNAHME + Fotoauftrag")

print("D Generator: Stirn-Innenseite ist Bogen (rot am alten Stand)")
def bauen(innen):
    x = dict(X00, innen=innen, wand_tiefe_m=0.0, annahmen=[])
    A = {"f00": dict(o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], oeffnungen=[x]),
         "f01": dict(o=[-DICKE, 0.0], d=[0.0, -1.0], n=[-1.0, 0.0], oeffnungen=[dict(X00, gegen="f00", tiefe_m=5.9)])}
    with tempfile.TemporaryDirectory() as td:
        oj = os.path.join(td, "oa.json"); json.dump(A, open(oj, "w"))
        return BT.oeffnungen_aus_json(M.cube((DICKE, 14.0, 14.0)).translate((-DICKE, -7.0, 0.0)), oj)[0]
def voll(k, w, u, z, a=0.06): return (k ^ M.cube((a, a, a)).translate((-w - a / 2, u - a / 2, z - a / 2))).volume() > 1e-7
I0 = dict(decke=7.3, u_links=-2.6, u_rechts=2.6, stirn_vorn=0.75, stirn_hinten=0.75, dicke=DICKE, gestalt_quelle=GQ_)
SB = dict(form="korb", u=0.0, breite=5.1, kaempfer=4.0, scheitel=7.05, tiefe=0.45, n_fotos=4, spreizung_grad=28.8, quelle="test")
k_ohne = bauen(dict(I0)); k_mit = bauen(dict(I0, stirn_vorn_bogen=SB))
# Sonden zwischen gemessener Bogentiefe (0,45) und Kastenbeginn (0,75): im Innenbogen, aber ausserhalb der lichten Oeffnung
pruef(voll(k_ohne, 0.6, 2.4, 2.0) and voll(k_ohne, 0.6, 0.0, 6.9), "alter Bau: Stirn-Innenseite = nur lichte Oeffnung (Sonden in Mauer) - Ausgangslage")
pruef(not voll(k_mit, 0.6, 2.4, 2.0), "Kaempferpfosten des Innenbogens offen (u 2,4 z 2,0)")
pruef(not voll(k_mit, 0.6, 0.0, 6.9), "Scheitel des Innenbogens offen (u 0 z 6,9 unter Scheitel 7,05)")
pruef(voll(k_mit, 0.6, 0.0, 7.2), "ueber dem Scheitel Mauer (z 7,2) - keine gerade Oberkante bis zur Decke 7,3")
pruef(voll(k_mit, 0.6, 2.4, 6.5), "Zwickel neben dem Bogen Mauer (u 2,4 z 6,5) - Bogen, kein Rechteck")
pruef(voll(k_mit, 0.6, 2.7, 2.0), "neben dem Bogen (u 2,7) Mauer")
pruef(not voll(k_mit, 1.5, 2.4, 6.5), "im Kasten (Tiefe 1,5) bleibt der Torweg offen bis zur Decke")

print("ERGEBNIS:", "alles gruen" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
