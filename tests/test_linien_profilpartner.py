#!/usr/bin/env python3
"""test_linien_profilpartner.py - Rot-Probe Befund Kette 1201b (01.12.2026, Bestand-Tor TOR39): RUECKSCHRITT linie_band f01 (Sued, u -3,11, z 16,12):
Hoehe 0,61 -> 0,17 m (unter die Haelfte).
Ursache (Klasse, tools/linien_bauteile.py): das Band ist ein Kantenpaar (Bestand 1129a: Unterkante z 15,81 + Oberkante z 16,36). In 1201b kam nur die
Oberkante z 16,34 (458 Punkte) unter die MAX_KANTEN = 30 staerksten der Wand; die Unterkante z 15,79 (287 Punkte, 22 Fotos, Sweep +0,173 / q25 +0,081 =
eindeutig vorstehend) fiel aus der RANGFOLGE (nur Rechenzeit, keine Formmessung). Ohne Partner baut bauteil_aus_profil die Hoehe als ANNAHME '45-Grad-
Schraege = Ausladung' (0,10 + 0,07 Abdeckplatte = 0,17 m); mit dem Code von integ-1201 verwirft stufe_statt_band das Einzelkanten-Band sogar ganz
('Sweep 0,2-0,6 m unter der Unterseite steht +0,146 vor' - das ist der Bandkoerper selbst, dessen Unterkante abgeschnitten war).
Fix: partner_nachwahl - bevor die Hoehe eines Einzelkanten-Profils angenommen wird, kommen die nur von der Rangfolge verworfenen Kanten <= PAAR_MAX_M
UNTER der Kante (die angenommene Unterseite liegt dort) mit u-Ueberlappung zurueck, werden wie alle Kanten gemessen (kappa/Sweep, ausladung_entscheiden)
und zaehlen nur, wenn sie selbst 'vor' sind. Bestand ist dabei NIE Quelle (anders als bestandsschutz).
  1. Werte audit/linien_auto.json 1201b f01: ohne Nachwahl Einzelkante -> Hoehe 0,17 (ROT gegen Bestand 0,615); mit Nachwahl Profil 15,79..16,41 >= Bestand.
  2. Gegenprobe f01 Verdachung z 9,75 (1201b): Partner darunter nur flach/unbestimmt (9,58 Sweep +0,045 < Druckmass) -> unveraendert (eine Kante, ANNAHME).
  3. Gegenprobe f00 Verdachung z 11,98 (1201b): Partner 11,93 Sweep +0,074 / q25 -0,02 (unbestimmt) -> unveraendert.
  4. Gegenprobe Partner nur DARUEBER (f01 z 10,43 ueber 9,75) -> nicht genommen; harte Regel 'nur 2 Fotos' bleibt hart; Profil mit Paar unveraendert.
Aufruf: python3 tests/test_linien_profilpartner.py (numpy). LINIEN_PFAD=<alte linien_bauteile.py> prueft eine andere Fassung (Rot-Probe).
"""
import os, sys, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(os.path.dirname(HIER), "tools"); sys.path.insert(0, T)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(T, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_p", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
import bauteil_bestand_waechter as BW
fehler = []; n_ok = 0
DMIN = 0.0696; BREITE_F01 = 11.25; KAPPE = "nicht unter den 30 staerksten"


def ok(b, t):
    global n_ok
    if b: n_ok += 1; print("    ok", t)
    else: fehler.append(t); print("FEHLER", t)


def kante(z, u0, u1, punkte, fotos, wm, q25, q75, aus=None):
    return dict(z=z, u0=u0, u1=u1, punkte=punkte, fotos=fotos, w_med=wm, w_q25=q25, w_q75=q75, aus=aus)


def bauen(kand, roh):
    for K in kand: L.ausladung_entscheiden(K, DMIN)
    if hasattr(L, "partner_nachwahl"): kand, _ = L.partner_nachwahl(kand, roh, "f01", DMIN, None)
    return [L.bauteil_aus_profil(P, BREITE_F01, [], DMIN) for P in L.profile_bilden(kand, DMIN)]


BEST = dict(familie="linie_band", fassade="f01", seite="Sued", u0=-4.3, u1=-1.925, z0=15.812, z1=16.427, ausladung=0.144, hoehe=0.615)

# 1. Band f01 z 16,34 (Werte 1201b)
oben = kante(16.339, -4.55, -2.3, 458, 31, 0.1, 0.046, 0.177)
roh = [oben, kante(15.792, -4.3, -2.05, 287, 22, 0.173, 0.081, 0.355, KAPPE), kante(15.981, -4.3, -2.05, 186, 12, 0.229, 0.136, 0.229, KAPPE),
       kante(16.478, -4.3, -2.05, 90, 7, -0.115, -0.345, 0.157, KAPPE), kante(16.578, -4.3, -1.8, 426, 19, -0.196, -0.229, 0.09, KAPPE),
       kante(15.612, -1.05, 0.7, 182, 19, 0.069, -0.014, 0.226, KAPPE)]            # andere u (Fenster daneben) -> kein Partner
B = bauen([oben], roh)
ok(len(B) == 1, f"ein Bauteil gebaut ({len(B)})")
b = B[0] if B else dict(z0=0, z1=0, u0=0, u1=0, ausladung=0, kanten=[], annahmen=[])
h = b["z1"] - b["z0"]
ok(h >= BEST["hoehe"] - 0.02, f"Hoehe aus Fotokanten-Paar {h:.3f} m >= Bestand {BEST['hoehe']} (vorher 0,17 = 45-Grad-ANNAHME)")
ok(not any(str(a).startswith("Hoehe nicht als Kantenpaar") for a in b["annahmen"]), "keine 45-Grad-ANNAHME mehr")
ok(any(abs(k["z"] - 15.792) < 1e-6 for k in b["kanten"]), "Unterkante z 15,79 (22 Fotos) im Profil")
ok(not any(abs(k["z"] - 15.612) < 1e-6 or k["z"] > 16.4 for k in b["kanten"]), "keine Kante anderer u-Lage / keine flach-negative Kante darueber im Profil")
neu = [dict(familie="linie_" + b.get("typ", "band"), fassade="f01", seite="Sued", u0=b["u0"], u1=b["u1"], z0=b["z0"], z1=b["z1"], ausladung=b["ausladung"], hoehe=h)]
V = BW.vergleichen([BEST], neu)
ok(not V["rot"], f"Bauteil-Waechter gegen Bestand gruen ({V['rot']})")
ok(roh[1].get("partner_nachwahl") and not roh[1].get("aus"), f"Audit: Partner traegt Grund ({roh[1].get('partner_nachwahl')})")
ok(str(roh[3].get("aus", "")).startswith(KAPPE), f"nicht vorstehende Nachbarkante bleibt verworfen ({roh[3].get('aus')})")

# 2. Gegenprobe f01 Verdachung z 9,75 (1201b; Ausladung aus kappa, hier als Sweep-Wert eingesetzt)
v = kante(9.747, 0.45, 5.95, 900, 73, 0.154, 0.05, 0.2)
roh2 = [v, kante(9.017, 0.45, 5.95, 432, 25, 0.004, -0.201, 0.1, KAPPE), kante(9.385, 0.45, 5.95, 204, 7, 0.018, 0.005, 0.03, KAPPE),
        kante(9.577, 0.45, 5.95, 71, 8, 0.045, 0.013, 0.07, KAPPE), kante(9.974, 0.45, 5.95, 201, 26, 0.0, -0.018, 0.02, KAPPE),
        kante(10.426, 0.45, 5.95, 56, 9, 0.076, 0.047, 0.1, KAPPE)]
B2 = bauen([v], roh2)
ok(len(B2) == 1 and len(B2[0]["kanten"]) == 1 and abs(B2[0]["z1"] - B2[0]["z0"] - (0.154 + DMIN)) < 2e-3,
   f"Verdachung f01 z 9,75 unveraendert ({[(x['z0'], x['z1'], len(x['kanten'])) for x in B2]}) - Partner darunter nicht vorstehend, z 10,43 liegt DARUEBER")

# 3. Gegenprobe f00 Verdachung z 11,98
v3 = kante(11.978, -6.02, -3.52, 213, 24, 0.257, 0.11, 0.3)
B3 = bauen([v3], [v3, kante(11.932, -6.02, -3.52, 109, 15, 0.074, -0.02, 0.12, KAPPE)])
ok(len(B3) == 1 and len(B3[0]["kanten"]) == 1, "Verdachung f00 z 11,98 unveraendert (Partner unbestimmt)")

# 4. harte Regel + Paar unveraendert
o4 = kante(16.339, -4.55, -2.3, 458, 31, 0.1, 0.046, 0.177)
B4 = bauen([o4], [o4, kante(15.792, -4.3, -2.05, 287, 2, 0.173, 0.081, 0.355, "nur 2 Fotos")])
ok(len(B4) == 1 and len(B4[0]["kanten"]) == 1, "Kante mit 'nur 2 Fotos' (harte Regel) bleibt draussen")
pa = [kante(16.339, -4.55, -2.3, 458, 31, 0.1, 0.046, 0.177), kante(15.792, -4.3, -2.05, 287, 22, 0.173, 0.081, 0.355)]
B5 = bauen(list(pa), pa + [kante(15.5, -4.3, -2.05, 287, 22, 0.173, 0.081, 0.355, KAPPE)])
ok(len(B5) == 1 and len(B5[0]["kanten"]) == 2, "Profil, das schon ein Paar ist, bekommt keine weitere Kante")

# 5. Zusammenspiel mit dem Bestandsschutz (Probe integ-1201 auf Eingabe 1201b): Unterkante schon per Bestandsschutz Kandidat -> bestand_nachwahl hielt das
#    Einzelkanten-Band fuer 'gebaut' und warf sie wieder hinaus. Jetzt: Partner zaehlt als normale Fotokante, Band bleibt Paar.
if hasattr(L, "kanten_auswahl") and hasattr(L, "partner_nachwahl"):
    starke = [kante(30.0 + i, -4.0, 4.0, 5000, 20, 0.0, -0.01, 0.01) for i in range(30)]
    o6 = kante(16.339, -4.55, -2.3, 6000, 31, 0.1, 0.046, 0.177); u6 = kante(15.792, -4.3, -2.05, 287, 22, 0.173, 0.081, 0.355)
    roh6 = starke[:29] + [o6, u6]
    kand6, gs6 = L.kanten_auswahl(roh6, [], "f01", [BEST], [])
    ok(u6 in kand6 and u6.get("bestand_schutz"), "Unterkante per Bestandsschutz Kandidat (Ausgangslage integ-1201)")
    for K in kand6: L.ausladung_entscheiden(K, DMIN)
    kand6, _ = L.partner_nachwahl(kand6, roh6, "f01", DMIN, None)
    kand6 = L.bestand_nachwahl(kand6, [BEST], "f01", BREITE_F01, [], DMIN)
    B6 = [L.bauteil_aus_profil(P, BREITE_F01, [], DMIN) for P in L.profile_bilden(kand6, DMIN)]
    b6 = [x for x in B6 if x["z1"] > 15.5 and x["z0"] < 16.5]
    ok(len(b6) == 1 and b6[0]["z1"] - b6[0]["z0"] >= BEST["hoehe"] - 0.02 and not u6.get("bestand_schutz") and u6.get("partner_nachwahl", {}).get("auch_bestandsschutz"),
       f"Band bleibt Paar nach bestand_nachwahl ({[(x['z0'], x['z1']) for x in b6]}), Partner ohne Bestandsmarke")
else:
    ok(False, "partner_nachwahl fehlt")

print(f"\n{n_ok} ok, {len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
