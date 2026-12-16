#!/usr/bin/env python3
"""test_linien_nase_aus_zeilen.py - fester Test (17.12.2026, Planschritt P-W) fuer linien_bauteile.nase_aus_zeilen: eine schraeg/gestuft zuruecklaufende
Gesimsfront darf nicht zu EINER Kante mit der hinteren Tiefe gemittelt werden - die Nase wird aus den Sweep-Zeilen (Fotokanten) nachgemessen.

Anlass Kurzkette kurz_20261216_224400 (schwabentor-1122), West f03: Sweep-Zeilen (u-Mitte, 5 cm) z 27,20 +0,19 / 27,25 +0,23 / 27,30 +0,20 / 27,35 +0,15 /
27,40-27,70 +0,10..+0,11 aus 28-42 Fotos; kanten_finden vereint Nachbarzeilen mit Schritt <= Druckmass -> eine Kante z 27,613 Median +0,102 -> Gesims
27,51-27,68 a 0,10 (0,17 m hoch, Unterseite 45-Grad-ANNAHME). Foto (Schraegsicht IMG_20261123_153243): kraeftiges dunkles Gesimsband. Gleiche Klasse: Nord f00
(Gesims a 0,099, Zeilen +0,28..+0,39) und Handmodell V3 (Ausladung 'ANNAHME 10 cm').
  1. ROT alter Weg (OHNE_NASE_AUS_ZEILEN=1): Ausladung bleibt 0,102, z0 27,511.
  2. neu: Ausladung >= 0,18 (Nase), z0 <= 27,25, Vermerk im Bauteil, Profil druckbar (Hoehe >= Druckmass).
  3. Gegenproben: (a) sichere kappa-Kante an der Nase widerspricht (flach) -> keine Nase; (b) Nase nur aus 2 Fotos -> keine; (c) vorstehender Streifen 0,6 m
     unter dem Gesims, dazwischen glatte Wand -> nicht angehaengt; (d) Stirn + Wand im selben Band (q25 an der Wand) -> keine; (e) Zeilen hinter dem Profil
     (Sued f01: Profil 0,30 schon gemessen) -> unveraendert.
< 1 s, CPU."""
import os, sys, copy, importlib.util
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_nase", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
DMIN = 0.0696; F = []
def pruef(ok, t):
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F.append(t)

B_f03 = dict(typ="gesims", u0=-4.85, u1=5.65, z0=27.511, z1=27.683, profil=[[27.511, 0.0], [27.613, 0.102], [27.683, 0.102]], ausladung=0.102,
             annahmen=["Hoehe nicht als Kantenpaar gemessen: Unterseite als 45-Grad-Schraege = gemessene Ausladung 0.10 m (Herleitung: einzige Kante z 27.61)"])

def sweep(nase_w=0.22, nase_fotos=30, extra=None, gemischt=False):
    """Zeilen wie im Lauf: Wand darunter/darueber flach (w ~0), Nase z 27,20-27,35, Platte z 27,35-27,70 +0,10."""
    r = np.random.default_rng(7); U = []; Z = []; W = []; R = []
    def feld(z0, z1, w, n, nf, sd=0.02):
        U.extend(r.uniform(-4.0, 5.0, n)); Z.extend(r.uniform(z0, z1, n)); W.extend(r.normal(w, sd, n)); R.extend(r.integers(0, nf, n))
    feld(26.4, 27.2, 0.0, 1600, 40); feld(27.35, 27.70, 0.10, 2800, 40); feld(27.75, 28.5, -0.05, 1200, 30)
    if gemischt: feld(27.20, 27.35, 0.25, 300, nase_fotos); feld(27.20, 27.35, -0.02, 300, nase_fotos)
    else: feld(27.20, 27.35, nase_w, 600, nase_fotos)
    if extra: feld(*extra)
    return np.array(U), np.array(Z), np.array(W), np.array(R)

def lauf(alt=False, kanten=(), B=B_f03, **kw):
    a0 = os.environ.get("OHNE_NASE_AUS_ZEILEN")
    if alt: os.environ["OHNE_NASE_AUS_ZEILEN"] = "1"
    else: os.environ.pop("OHNE_NASE_AUS_ZEILEN", None)
    try:
        b = copy.deepcopy(B); u, z, w, ref = sweep(**kw); t = L.nase_aus_zeilen(b, u, z, w, ref, list(kanten), DMIN); return b, t
    finally:
        if a0 is None: os.environ.pop("OHNE_NASE_AUS_ZEILEN", None)
        else: os.environ["OHNE_NASE_AUS_ZEILEN"] = a0

b, t = lauf(alt=True)
pruef(b["ausladung"] == 0.102 and b["z0"] == 27.511 and t is None, f"1. rote Probe alter Weg: Ausladung {b['ausladung']}, z0 {b['z0']}")
b, t = lauf()
pr = sorted(b["profil"])
pruef(b["ausladung"] >= 0.18, f"2. Nase gemessen: Ausladung {b['ausladung']} (>= 0,18)")
pruef(b["z0"] <= 27.25 and b["z1"] >= 27.683, f"2. Lage z {b['z0']}..{b['z1']} (Nase unten, Platte oben erhalten)")
pruef(t and "Nase aus Sweep-Zeilen" in t and any("Nase" in a for a in b["annahmen"]), f"2. Vermerk: {t}")
pruef(pr[-1][0] - pr[0][0] >= DMIN and b["ausladung"] >= DMIN, f"2. druckbar: Hoehe {pr[-1][0] - pr[0][0]:.3f}, Ausladung {b['ausladung']} >= {DMIN}")
pruef(L._profil_a(b["profil"], 27.6) >= 0.10, f"2. Platte bleibt: a(27,6) {L._profil_a(b['profil'], 27.6):.3f}")
kp = dict(z=27.28, kappa=dict(d=0.0, d_wand=0.01, streuung=0.02, fotos=15, spanne=0.8, resid_mad=0.01))
b, t = lauf(kanten=[kp])
pruef(b["ausladung"] == 0.102, f"3a. sichere kappa flach an der Nase -> keine Nase ({b['ausladung']}, {t})")
b, t = lauf(nase_fotos=2)
pruef(b["ausladung"] == 0.102, f"3b. Nase aus 2 Fotos -> keine ({b['ausladung']})")
b, t = lauf(nase_w=0.0, extra=(26.75, 26.85, 0.25, 500, 30))
# die Platte selbst (z 27,35-27,51, +0,10) ist gemessene Stirn unter der 45-Grad-ANNAHME und darf z0 nach unten ziehen - der Streifen 26,75-26,85 nicht
pruef(b["ausladung"] == 0.102 and b["z0"] >= 27.3, f"3c. fremder Streifen unter glatter Wand -> nicht angehaengt ({b['ausladung']}, z0 {b['z0']})")
b, t = lauf(gemischt=True)
pruef(b["ausladung"] == 0.102, f"3d. Stirn + Wand gemischt (q25 an der Wand) -> keine Nase ({b['ausladung']})")
B_f01 = dict(typ="gesims", u0=-5.8, u1=5.7, z0=26.85, z1=28.063, profil=[[26.85, 0.102], [27.277, 0.298], [27.526, 0.151], [28.063, 0.0]], ausladung=0.298, annahmen=[])
b, t = lauf(B=B_f01, nase_w=0.22)
pruef(b["ausladung"] == 0.298 and b["z0"] == 26.85, f"3e. Profil 0,30 schon vor den Zeilen -> unveraendert ({b['ausladung']}, z0 {b['z0']}, {t})")
b, t = lauf(B=dict(B_f03, annahmen=[]))
pruef(b["ausladung"] == 0.102 and b["z0"] == 27.511, f"3f. Unterkante GEMESSEN (keine ANNAHME) -> darunter nichts anhaengen ({b['ausladung']}, z0 {b['z0']})")
pruef(all(a > 0 for z_, a in sorted(lauf()[0]["profil"])[1:-1]), "2. keine alte Wandberuehrung mehr im Profilinneren")
print(f"test_linien_nase_aus_zeilen: {len(F)} Fehler"); sys.exit(1 if F else 0)
