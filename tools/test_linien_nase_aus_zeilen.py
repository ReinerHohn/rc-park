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
  4. (17.12., Rueckschritt kurz_20261217_004231) echte West-Zeilen, alle Kameras UNTER dem Gesims: Zeilen, die weiter vorstehen als die Zeile darueber
     (nach oben gewandte Flaeche, von unten unsichtbar) = Sichtstrahl-Schmiere -> keine Nase, Stirn als Kasten bis z ~27,40; ROT mit OHNE_NASE_SICHT=1.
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

# Faelle 1-3 pruefen die Nasen-Logik; die Nase UNTER der flacheren Platte ist eine nach oben gewandte Flaeche und gilt nur, wenn Kameras von oben sehen
# (17.12.: von unten = Sichtstrahl-Schmiere, Fall 4). Darum hier Kameras ueber dem Gesims.
KAM_OBEN = np.full(64, 40.0)
def lauf(alt=False, kanten=(), B=B_f03, **kw):
    a0 = os.environ.get("OHNE_NASE_AUS_ZEILEN")
    if alt: os.environ["OHNE_NASE_AUS_ZEILEN"] = "1"
    else: os.environ.pop("OHNE_NASE_AUS_ZEILEN", None)
    try:
        b = copy.deepcopy(B); u, z, w, ref = sweep(**kw); t = L.nase_aus_zeilen(b, u, z, w, ref, list(kanten), DMIN, kam_z=KAM_OBEN); return b, t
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

# 4. P-W 17.12. (Kurzkette kurz_20261217_004231, Finder 'bestenliste@x3.2y21.6z27.4 gewachsen x5.80'): ECHTE Zeilen West f03 (u-Mitte, 5 cm):
#    27,20 +0,17 / 27,25 +0,23 / 27,30 +0,20 / 27,35 +0,15 / 27,40-27,65 +0,10..0,11, alle 100 Kameras UNTER z 27,4 (Hoehe 1-2,5 m).
#    Eine Zeile, die weiter vorsteht als die Zeile DARUEBER, ergibt eine nach OBEN gewandte Flaeche (Profil faellt nach oben) - keine Kamera von unten sieht
#    sie, keine Fotokante kann sie belegen: die tiefen Zeilen sind die entlang der Sichtstrahlen verschmierte Kante darueber (waagerechte Kante: Hoehe und
#    Tiefe gekoppelt; Foto 153436/153500/192 gegen 153231/114003: dieselbe Bildkante liegt auf (27,27|0,21), (27,40|0,105) und (27,68|0,10)).
#    Der Bau machte daraus eine breite helle Schraege (Bild stelle_02.jpg). Erwartet: keine Nase aus Zeilen unter einer flacheren Zeile, Stirn darf bis
#    zur untersten nicht steigenden Zeile herunter (Kasten mit Unterseite), Ausladung bleibt ~0,10.
def sweep_echt(kam_ueber=False):
    r = np.random.default_rng(11); U = []; Z = []; W = []; R = []
    for zc, wm, n, nf in ((27.125, 0.0, 300, 28), (27.175, -0.05, 300, 25), (27.225, 0.17, 233, 28), (27.275, 0.225, 349, 28), (27.325, 0.20, 336, 32),
                          (27.375, 0.15, 444, 35), (27.425, 0.105, 462, 35), (27.475, 0.106, 649, 36), (27.525, 0.104, 794, 37), (27.575, 0.103, 930, 40),
                          (27.625, 0.103, 777, 40), (27.675, 0.101, 621, 34), (27.725, 0.099, 455, 36), (27.775, 0.058, 239, 30)):
        U.extend(r.uniform(-4.0, 5.0, n)); Z.extend(r.uniform(zc - 0.024, zc + 0.024, n)); W.extend(r.normal(wm, 0.02, n)); R.extend(r.integers(0, nf, n))
    kz = np.full(100, 1.6) if not kam_ueber else np.full(100, 40.0)     # Kamerahoehen je Foto (Index = ref)
    return np.array(U), np.array(Z), np.array(W), np.array(R), kz
u, z, w, ref, kz = sweep_echt()
b = copy.deepcopy(B_f03); t = L.nase_aus_zeilen(b, u, z, w, ref, [], DMIN, kam_z=kz); pr = sorted(b["profil"])
pruef(b["ausladung"] <= 0.12, f"4. echte West-Zeilen, Kameras unten: keine Nase aus verschmierten Zeilen (Ausladung {b['ausladung']}, z0 {b['z0']})")
pruef(all(pr[i + 1][1] >= pr[i][1] - 0.005 for i in range(len(pr) - 1) if pr[i][1] > 0),
      f"4. keine nach oben gewandte Flaeche (Profil steigt nach oben nicht ab): {pr}")
pruef(27.38 <= b["z0"] <= 27.45 and L._profil_a(b["profil"], 27.42) >= 0.09, f"4. Stirn bis z0 {b['z0']} (Kasten mit Unterseite), a(27,42) {L._profil_a(b['profil'], 27.42):.3f}")
pruef(pr[-1][0] - pr[0][0] >= DMIN and b["ausladung"] >= DMIN, f"4. druckbar: Hoehe {pr[-1][0] - pr[0][0]:.3f}, Ausladung {b['ausladung']} >= {DMIN}")
u, z, w, ref, kz = sweep_echt(kam_ueber=True)
b = copy.deepcopy(B_f03); t = L.nase_aus_zeilen(b, u, z, w, ref, [], DMIN, kam_z=kz)
pruef(b["ausladung"] >= 0.18, f"4. Gegenprobe Kameras UEBER dem Gesims: Oberseite sichtbar -> Nase darf bleiben ({b['ausladung']})")
b = copy.deepcopy(B_f03); u, z, w, ref, kz = sweep_echt(); t = L.nase_aus_zeilen(b, u, z, w, ref, [], DMIN)
pruef(b["ausladung"] <= 0.12, f"4. ohne Kamerahoehen (unbekannt) -> Sichtbarkeit nicht belegt -> keine Nase unter flacherer Zeile ({b['ausladung']})")
print(f"test_linien_nase_aus_zeilen: {len(F)} Fehler"); sys.exit(1 if F else 0)
