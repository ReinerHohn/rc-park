#!/usr/bin/env python3
"""test_linien_unterkante_stirn.py - fester Test (06.12.2026, KET105) fuer linien_bauteile.profile_bilden/stufe_statt_band: die UNTERKANTE der Stirn eines
Gesimses ist eine eigene, an DIESER Wand gemessene Fotokante direkt unter der Oberkante - sie darf nicht als 'unbestimmt' herausfallen und die 45-Grad-ANNAHME
plus die Wandstufen-Probe darf nicht im eigenen Gesimskoerper messen.

Anlass Kurzkette kurz_20261206_171751 (Zweig ost-leer, schwabentor-1122), Bestand-Tor: 'BAUTEIL linie_gesims f00 (Nord, u +0.07, z 27.57, 12.17 x 0.18 m) fehlt'.
Laufwerte f00 (repo/modelle/schwabentor-1122/audit/linien_auto.json dieses Laufs):
  z 27.505  u -5.77..4.48  14 Fotos  Sweep Median +0.144, q25 -0.006, q75 +0.349   kappa d_wand +0.053 +- 0.024 (16 Fotos)  -> 'unbestimmt'
  z 27.749  u -6.02..5.98  42 Fotos  Sweep Median +0.053                           kappa d_wand +0.081 +- 0.034 (17 Fotos)  -> 'vor' 0.081
Kette: Gesims nur aus z 27.749 (Unterseite 45-Grad-ANNAHME 27.668) -> stufe_statt_band misst den Streifen 0.2-0.6 m darunter = 27.07..27.47; der glatte Putz
darunter hat KEINE Sweep-Punkte (0 in u -2..+2 bei z 26.5-27.2), der Streifen enthaelt nur die eigenen Stirnpunkte des Gesimses (+0.25..+0.41) und die Eckquader
-> Median +0.133 >= Ausladung -> 'Wandstufe statt Band' -> Gesims VERWORFEN. Foto (bestand/beweis_gesims_f00_hoehe_1201.jpg, 15 Einzelfotos): dunkles Band 27,48..27,66.
Klasse: eine Kante, deren eigener Sweep-Median VOR der Wand liegt (>= Druckmass), die aber wegen Streuung (Stirn + Untersicht im selben 5-cm-Band) nicht 'vor'
wird, ist die Unterkante der Stirn der vorstehenden Kante darueber (<= PAAR_MAX_M, gleich lang). Lage aus der Fotokante; Ausladung der Stirn = gemessene der
Kante darueber (ANNAHME senkrechte Stirn, im Bauteil); die Wandstufen-Probe misst dann UNTER der Unterkante.
  1. ROT alter Weg (OHNE_UNTERKANTE_STIRN=1): Gesims verworfen ('Wandstufe').
  2. neu: Gesims z0 = 27.505, Oberkante >= 27.749, Ausladung 0.081 (gemessen), zwei Kanten, ANNAHME im Bauteil, Wandstufen-Probe passt (Putz/Eckquader darunter).
  3. Gegenproben: (a) Bossenfeld - unter der Unterkante steht die Wand genauso vor -> weiterhin verworfen; (b) glatte Wand, nur die unbestimmte Kante ohne
     vorstehende Kante darueber -> kein Bauteil; (c) kappa HINTER der Wand (d_wand + 2 Streuung < 0, Residuen zu gross fuer 'sicher flach') -> keine Unterkante; (d) < MIN_FOTOS -> keine;
     (e) Median an der Wand (TOR97-Fall) bleibt Wandanschluss (Ausladung 0), nicht Stirn.
  4. unbestimmte_melden zaehlt Fotos je Kante: genug Zonenkameras mit Blickspanne -> 'messluecke' (Kette), kein Fotoauftrag; zu wenige -> Fotoauftrag.
< 1 s, CPU. Verwandt: tools/test_linien_anschluss_wandnah.py (TOR97), tools/test_linien_keine_uebertragung.py (KET104)."""
import os, sys, importlib.util
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_uk", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
DMIN = 0.0696; F = []
def pruef(ok, t):
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F.append(t)

def kante(z, u0, u1, n, med, q25, q75, kp=None):
    return dict(z=z, u0=u0, u1=u1, fotos=n, punkte=2000, w_med=med, w_q25=q25, w_q75=q75, kappa=kp or {})

unten_f00 = lambda **k: kante(27.505, -5.77, 4.48, k.get("n", 14), k.get("med", 0.144), k.get("q25", -0.006), k.get("q75", 0.349),
                              k.get("kp", dict(d=-0.082, d_wand=0.053, streuung=0.024, z=27.519, fotos=16, spanne=0.774, resid_mad=0.01)))
oben_f00 = lambda: kante(27.749, -6.02, 5.98, 42, 0.053, -0.026, 0.121, dict(d=-0.046, d_wand=0.081, streuung=0.034, z=27.705, fotos=17, spanne=0.778, resid_mad=0.018))

def sweep(unter_w):
    """Sweep-Punkte wie im Lauf: glatter Putz unter dem Gesims ohne Punkte, Eckquader an den Raendern (w -0.3), eigene Stirnpunkte z 27.31-27.5 (+0.3; Lauf: Streifen unter 27,668 Median +0.133, unter 27,505 -0.013);
    unter_w: zusaetzlich Punkte im Feld z 26.9..27.3 mit diesem w (Bossenfeld-Gegenprobe), None = keine."""
    r = np.random.default_rng(5); U = []; Z = []; W = []; R = []
    for u0, u1, z0, z1, w, n, nf in ((-6.0, -4.3, 26.6, 27.5, -0.30, 400, 20), (4.5, 6.0, 26.6, 27.5, -0.10, 300, 15), (-4.0, 4.0, 27.31, 27.5, 0.30, 900, 10)):
        U += list(r.uniform(u0, u1, n)); Z += list(r.uniform(z0, z1, n)); W += list(r.normal(w, 0.03, n)); R += list(r.integers(0, nf, n))
    if unter_w is not None:
        U += list(r.uniform(-4.0, 4.0, 600)); Z += list(r.uniform(26.9, 27.3, 600)); W += list(r.normal(unter_w, 0.03, 600)); R += list(r.integers(0, 20, 600))
    return np.array(U), np.array(Z), np.array(W), np.array(R)

def bauen(K, alt=False, unter_w=None):
    a0 = os.environ.get("OHNE_UNTERKANTE_STIRN")
    if alt: os.environ["OHNE_UNTERKANTE_STIRN"] = "1"; os.environ["OHNE_STUFE_SCHICHTEN"] = "1"   # 08.12.: alter Weg auch ohne Schichtregel (test_stufe_mischstreifen.py)
    else: os.environ.pop("OHNE_UNTERKANTE_STIRN", None)
    try:
        for k in K: L.ausladung_entscheiden(k, DMIN)
        u, z, w, ref = sweep(unter_w); gebaut = []; verw = []
        for P in L.profile_bilden(K, DMIN):
            B = L.bauteil_aus_profil(P, 12.17, [], DMIN); g = L.stufe_statt_band(B, u, z, w, ref)
            (verw if g else gebaut).append((B, g))
        return K, gebaut, verw
    finally:
        os.environ.pop("OHNE_STUFE_SCHICHTEN", None)
        if a0 is None: os.environ.pop("OHNE_UNTERKANTE_STIRN", None)
        else: os.environ["OHNE_UNTERKANTE_STIRN"] = a0

K, G, V = bauen([unten_f00(), oben_f00()], alt=True)
pruef(K[0]["zustand"] == "unbestimmt" and K[1]["zustand"] == "vor", f"Eingang: Unterkante 'unbestimmt' ({K[0]['zustand']}), Oberkante 'vor' {K[1].get('ausladung')}")
pruef(not G and V and "Wandstufe" in V[0][1], f"1. rote Probe alter Weg: Gesims verworfen ({[g for _, g in V]})")

K, G, V = bauen([unten_f00(), oben_f00()])
B = G[0][0] if len(G) == 1 else {}
pruef(len(G) == 1 and not V, f"2. neu: ein Gesims gebaut, keins verworfen ({[(b['z0'], b['z1']) for b, _ in G]}, verworfen {[g for _, g in V]})")
pruef(abs(B.get("z0", 0) - 27.505) < 1e-6 and B.get("z1", 0) >= 27.749, f"2. Lage aus den eigenen Fotokanten z {B.get('z0')}..{B.get('z1')}")
pruef(abs(B.get("ausladung", 0) - 0.081) < 1e-6, f"2. Ausladung = gemessene der Oberkante (kappa 17 Fotos) {B.get('ausladung')}")
pruef(B.get("typ") == "gesims" and len(B.get("kanten", [])) == 2, f"2. Typ {B.get('typ')}, Kanten {len(B.get('kanten', []))}")
pruef(any("Unterkante" in a and "ANNAHME" in a for a in B.get("annahmen", [])), f"2. Herleitung im Bauteil: {B.get('annahmen')}")
pruef(not any(a.startswith("Hoehe nicht als Kantenpaar") for a in B.get("annahmen", [])), "2. keine 45-Grad-ANNAHME mehr (Unterseite gemessen)")

_, G, V = bauen([unten_f00(), oben_f00()], unter_w=0.12)
pruef(not G and V and "Wandstufe" in V[0][1], f"3a. Bossenfeld unter der Unterkante (+0.12) bleibt verworfen ({[g for _, g in V]})")
_, G, V = bauen([unten_f00()])
pruef(not G and not V, f"3b. glatte Wand, nur die unbestimmte Kante -> kein Bauteil ({[(b['z0'], b['z1']) for b, _ in G]})")
_, G, V = bauen([unten_f00(kp=dict(d=-0.3, d_wand=-0.2, streuung=0.03, z=27.5, fotos=12, spanne=0.5, resid_mad=0.15)), oben_f00()])
pruef(all(b["z0"] > 27.6 for b, _ in G + V), f"3c. kappa sicher hinter der Wand -> keine Unterkante ({[(b['z0'], b['z1']) for b, _ in G + V]})")
_, G, V = bauen([unten_f00(n=2), oben_f00()])
pruef(all(b["z0"] > 27.6 for b, _ in G + V), f"3d. Unterkante aus 2 Fotos -> keine ({[(b['z0'], b['z1']) for b, _ in G + V]})")
_, G, V = bauen([unten_f00(med=-0.006, q25=-0.083, q75=0.092, kp={}), oben_f00()])
BB = (G + V)[0][0] if G + V else {}
# 3e: Median an der Wand = Wandanschluss (keine Unterkante der Stirn). Seit TOR102 (Keil-Regel, Integration 1206d): Anschluss tiefer als 45 Grad
# unter der Kante -> Profil beginnt an der 45-Grad-Unterseite, die Lage (z0) bleibt die Anschlusskante 27,505 aus den Fotokanten.
pruef(BB and BB["z0"] == 27.505 and not any("Unterkante der Stirn" in a for a in BB.get("annahmen", []))
      and any("Wandanschluss" in a for a in BB.get("annahmen", [])), f"3e. Median an der Wand bleibt Wandanschluss (z0 {BB.get('z0')}, Profil {BB.get('profil')})")
# 4. Fotos ZAEHLEN vor dem Fotoauftrag (f02 Ost z 27,59: 76 von 100 Zonenkameras sehen die Kante, tan-Spanne > 1, nur 8 von 28 Einzelorthos, Sweep 5 Fotos)
K_f02 = dict(z=27.591, u0=-3.79, u1=-0.54, fotos=5, zustand="unbestimmt", ausladung_aus="weder Sweep noch kappa eindeutig",
             foto_zaehlung=dict(kameras_zone=100, kameras_im_bild=76, spanne_tan=3.1, einzelorthos=8, einzelorthos_gesamt=28))
W = {"f02": dict(bauteile=[], unbestimmt=[K_f02]), "f09": dict(bauteile=[], unbestimmt=[dict(K_f02, foto_zaehlung=dict(kameras_zone=40, kameras_im_bild=2, spanne_tan=0.02))])}
L.unbestimmte_melden(W, DMIN)
pruef(not W["f02"]["foto_auftrag"] and len(W["f02"].get("messluecke", [])) == 1 and "MESSLUECKE" in W["f02"]["messluecke"][0],
      f"4. genug Kameras -> Messluecke statt Fotoauftrag ({W['f02'].get('messluecke')}, Fotoauftrag {W['f02']['foto_auftrag']})")
pruef(len(W["f09"]["foto_auftrag"]) == 1 and not W["f09"].get("messluecke"), f"4. 2 Kameras -> echter Fotoauftrag ({W['f09']['foto_auftrag']})")
pruef(all(not B for B in (W["f02"]["bauteile"], W["f09"]["bauteile"])), "4. in beiden Faellen nichts gebaut (keine fremde Ausladung)")
print(f"test_linien_unterkante_stirn: {len(F)} Fehler"); sys.exit(1 if F else 0)
