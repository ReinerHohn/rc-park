#!/usr/bin/env python3
"""test_galerie_knaggen_pfosten.py - fester Test (26.11.2026) fuer ebenen_masse.knaggen_pfosten (Galerie-Pfosten aus Kanten + Knaggen).
Verwandt/Vorlaeufer: tools/test_vorbau_pfosten.py, tools/test_vorbau_keine_treppe.py.
Befund: Fotozaehlung Schwabentor 1122 (Fotos 113312, 113231, 113337: 3 Pfosten auf dem Holm unter dem Vordach, 6 Streben), Kette 1122zj zaehlte 4:
Kanten-Pfosten -3,57 / 0,33 / 4,24 + Phantom -2,87 aus der Eckknagge u -3,42..-2,32 (Mitte 0,7 m neben dem Eckpfosten, alte Regel 'Mitte < 0,6 m').
  1. ROTE PROBE: alte Regel (Abstand zur Knaggenmitte < 0,6) auf den Lauf-Werten -> 4 Pfosten.
  2. knaggen_pfosten auf denselben Werten -> 3 Pfosten (-3,57 / 0,33 / 4,24), keine 'Knagge im Bruestungsfeld'.
  3. Mittelpfosten ohne Kantenpunkte (1122w): Knagge in der Feldmitte, Pfosten nur an den Enden -> Pfosten aus der Knagge ergaenzt.
  4.-7. (26.11.2026 Schwellen-Tor) knaggen_toleranz: tol_p = b_p/2 + delta aus Pfostenbreite (Silhouette/Kantenhaufen) und Achsabweichung zweier Messungen;
     Laufwerte 1122zl -> 0,195/0,156/0,19 und 3 Pfosten; ROTE PROBEN feste 0,3: 0,7-m-Pfeiler (Phantom) und 0,1-m-Pfosten (Mittelpfosten verschluckt);
     ohne Breite Fallback 0,3 als ANNAHME, Deckel halber Pfostenabstand.
Werte = Testgeometrie aus dem Laufprotokoll (vorbauten_auto.json 1122zj), kein Sollmass im Code. < 1 s."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ebenen_masse as EM

F = []
PF = [dict(u=-3.57, breite=None, punkte=826), dict(u=0.33, breite=None, punkte=879), dict(u=4.24, breite=0.22, punkte=1301)]
KN = [dict(u0=-3.42, u1=-2.32, punkte=386), dict(art="kopfband", u0=-0.12, u1=0.33, punkte=769), dict(art="kopfband", u0=0.33, u1=0.83, punkte=769),
      dict(u0=3.78, u1=4.28, punkte=202)]


def alt(pf, kn):                                   # Regel bis 26.11.2026 (ebenen_masse.main, Knaggenmitte < 0,6 m)
    out = [dict(p) for p in pf]
    for k in kn:
        um = 0.5 * (k["u0"] + k["u1"])
        if not any(abs(p["u"] - um) < 0.6 for p in out): out.append(dict(u=round(um, 2), quelle="Knagge im Bruestungsfeld"))
    return sorted(out, key=lambda p: p["u"])


a = alt(PF, KN)
if len(a) != 4: F.append(f"1. rote Probe: alte Regel sollte den Phantompfosten erzeugen (4), gibt {len(a)}")
if not hasattr(EM, "knaggen_pfosten"): F.append("2. ebenen_masse.knaggen_pfosten fehlt (alte Regel inline: 4 statt 3 Pfosten)")
else:
    n = EM.knaggen_pfosten(PF, KN)
    if [p["u"] for p in n] != [-3.57, 0.33, 4.24]: F.append(f"2. Pfosten {[p['u'] for p in n]} statt [-3.57, 0.33, 4.24] (Eckknagge am Eckpfosten ist kein Pfosten)")
    m = EM.knaggen_pfosten([dict(u=-3.5, breite=None, punkte=50), dict(u=4.2, breite=None, punkte=60)], [dict(u0=0.1, u1=0.6, punkte=40)])
    if len(m) != 3 or m[1].get("quelle") != "Knagge im Bruestungsfeld" or abs(m[1]["u"] - 0.35) > 1e-6: F.append(f"3. Mittelpfosten aus Knagge fehlt: {m}")

# --- 26.11.2026 Schwellen-Tor: KNAGGE_PFOSTEN_TOL aus den Daten (knaggen_toleranz: tol_p = b_p/2 + delta), feste 0,3 nur Fallback
if not hasattr(EM, "knaggen_toleranz"): F.append("4. ebenen_masse.knaggen_toleranz fehlt (feste Toleranz 0,3 nur an 1122 gemessen)")
else:
    # 4. Laufwerte 1122zl (audit/ebenen_masse.json f00_vb0: Pfosten mit Kanten-Achse, holz_tiefe-Silhouette) -> Toleranzen und weiter 3 Pfosten
    PFL = [dict(u=-3.57, u_kanten=-3.55, breite=None, punkte=826), dict(u=0.33, u_kanten=0.25, breite=None, punkte=879), dict(u=4.24, breite=0.22, punkte=1301)]
    HL = dict(pfosten=[dict(qc=-3.573, b=0.229, n_frontal=11, rest_median=0.0079), dict(qc=0.334, b=0.152, n_frontal=29, rest_median=0.0105),
                       dict(qc=4.226, b=0.159, n_frontal=0, rest_median=0.0044)])
    t, q, ann = EM.knaggen_toleranz(PFL, HL)
    if ann is not None or len(t) != 3: F.append(f"4. Herleitung fiel auf ANNAHME: {ann} {t}")
    else:
        soll = [0.5 * 0.229 + 0.08, 0.5 * 0.152 + 0.08, 0.5 * 0.22 + 0.08]          # Silhouette, Silhouette, Kantenhaufen (3. Pfosten 0 frontale Fotos); delta = |0,33 - 0,25|
        if any(abs(a - b) > 2e-3 for a, b in zip(t, soll)): F.append(f"4. Toleranzen {t} statt {[round(x, 3) for x in soll]}")
        n4 = EM.knaggen_pfosten(PFL, KN, tol=t)
        if [p["u"] for p in n4] != [-3.57, 0.33, 4.24]: F.append(f"4. hergeleitet: Pfosten {[p['u'] for p in n4]} statt 3")
    # 5. ROTE PROBE breite Steinpfeiler (b 0,70 m, Silhouette): Knagge setzt an der Seitenflaeche an (0,35 + 3 cm neben der Achse).
    #    Feste 0,3 -> Phantompfosten; hergeleitet b/2 + delta -> kein Phantom.
    PW = [dict(u=0.0, u_kanten=0.03, breite=None), dict(u=4.0, u_kanten=3.99, breite=None)]
    HW = dict(pfosten=[dict(qc=0.0, b=0.70, n_frontal=6, rest_median=0.01), dict(qc=4.0, b=0.70, n_frontal=6, rest_median=0.01)])
    KW = [dict(u0=0.38, u1=1.2), dict(u0=2.8, u1=3.62)]
    if len(EM.knaggen_pfosten(PW, KW, tol=0.3)) != 4: F.append("5. rote Probe: feste 0,3 sollte bei 0,7-m-Pfeilern Phantompfosten bauen")
    tw, _, aw = EM.knaggen_toleranz(PW, HW)
    if aw is not None or len(EM.knaggen_pfosten(PW, KW, tol=tw)) != 2: F.append(f"5. hergeleitet {tw}: breite Pfeiler bekommen Phantompfosten")
    # 6. ROTE PROBE duenne Pfosten (b 0,10, Kantenhaufen): Knagge eines UNSICHTBAREN Mittelpfostens endet 0,28 m neben einem duennen Pfosten.
    #    Feste 0,3 -> Mittelpfosten fehlt; hergeleitet 0,05 + 0,02 -> ergaenzt.
    PD = [dict(u=0.0, breite=0.10), dict(u=3.0, breite=0.10)]; KD = [dict(u0=0.28, u1=0.98)]
    if len(EM.knaggen_pfosten(PD, KD, tol=0.3)) != 2: F.append("6. rote Probe: feste 0,3 sollte den Mittelpfosten verschlucken")
    td, qd, ad = EM.knaggen_toleranz(PD, None)
    if ad is not None or len(EM.knaggen_pfosten(PD, KD, tol=td)) != 3: F.append(f"6. hergeleitet {td} ({qd}): Mittelpfosten fehlt")
    # 7. GUARD/FALLBACK: keine Breite gemessen -> feste Zahl als ANNAHME; Toleranz nie ueber dem halben Pfostenabstand
    t7, _, a7 = EM.knaggen_toleranz([dict(u=0.0), dict(u=2.0)], None)
    if a7 is None or t7 != [EM.KNAGGE_PFOSTEN_TOL] * 2: F.append(f"7. ohne Breite kein Fallback: {t7} {a7}")
    t8, _, _ = EM.knaggen_toleranz([dict(u=0.0, breite=0.9), dict(u=0.6, breite=0.9)], None)
    if max(t8) > 0.3 + 1e-9: F.append(f"7. Guard halber Pfostenabstand verletzt: {t8}")
if F: print("FEHLER test_galerie_knaggen_pfosten:", "; ".join(F)); sys.exit(1)
print("OK test_galerie_knaggen_pfosten: Eckknagge am Eckpfosten kein Phantompfosten (3 statt 4), Mittelpfosten aus Knagge bleibt")
