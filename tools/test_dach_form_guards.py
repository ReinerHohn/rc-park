#!/usr/bin/env python3
"""test_dach_form_guards.py - zwei Dachfehler der Kette schwabentor 1128e (Nutzer 28.11.2026 "Dach Schrott", Bild 3D-Viewer Zwischenbau 1128e).
Verwandt: tools/bauteile.py (drehkoerper_aus_wolkenrest, lod2_teil_durch_rund, dach_aus_profil, dachflaeche_monoton), tools/dach_bauen.py (gebaeude_aus_lod2,
          Teil ohne Dachmessung = ANNAHME Flachdach), tools/test_dach_profil_duenn.py, tools/test_kette_vordach_laterne.py.
Vorlaeufer: keiner fuer diese zwei Pruefungen (Bestand-Zonen hatten nur 'laterne'/'spitze', foto_diff-Sektor 'Dach' sagte 'gleich').
Pruefungen OHNE Vorwissen ueber das Objekt (synthetische Koerper, keine Schwabentor-Zahlen):
  T1 Anbau: Hauptquader + kleines LoD2-Nebenteil (Flachdach-Prisma 13,7 m, Ecken ausserhalb des Kreises) + gemessener Rundkoerper mit Kegeldach bis 14,3 m.
     Nach drehkoerper-Logik darf im Grundriss des Nebenteils nichts AUSSERHALB des Drehkoerpers stehen (Schnitt z 13,0 und z 5,0); Hauptquader unveraendert.
     Rot-Probe: ohne lod2_teil_durch_rund steht der Kasten (alter Stand).
  T2 Dachflaeche: Wolken-Scheibenprofil mit Scheibe, die ueber der Traufe wieder breiter wird (Absatz) -> nach dachflaeche_monoton waechst keine Seite nach oben;
     Traufe/Ueberstand darunter unveraendert. Rot-Probe: Eingangsprofil verletzt die Regel.
  T3 Ende-zu-Ende dach_aus_profil (Wolkenpfad, spitze_foto gueltig): seit 29.11.2026 (Quelle als Feld) baut der Wolkenpfad kein Dach -> NICHT gebaut, nichts waechst."""
import os, sys, json, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from manifold3d import Manifold as M, CrossSection, OpType
import bauteile as B

F = []
def chk(b, txt):
    print(("    ok   " if b else "FEHLER   ") + txt); F.append(not b)

def flaeche_ausserhalb(k, z, x, y, r, box):
    """Schnittflaeche des Koerpers bei Hoehe z innerhalb box (x0,y0,x1,y1), aber ausserhalb Kreis (x,y,r)."""
    cs = k.slice(z); q = CrossSection([[[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]]])
    return (cs ^ q - CrossSection.circle(r, 96).translate((x, y))).area()

# ---------- T1 Anbau ----------
haupt = np.array([[-6.0, -6.0], [6.0, -6.0], [6.0, 6.0], [-6.0, 6.0]])
neben = np.array([[0.0, 5.9], [3.0, 5.9], [3.0, 8.55], [0.0, 8.55]])            # 3,0 x 2,65 m, ueberlappt den Hauptgrundriss um 0,1 m
xr, yr, rs, rt, zt, zs = 1.5, 7.35, 1.6, 1.75, 12.0, 14.3
def lod2_koerper():
    return M.extrude(CrossSection([haupt.tolist()]), 36.0) + M.extrude(CrossSection([neben.tolist()]), 13.7)
H = dict(form="rund", mass_quelle="foto_umriss", angenommen=True, punkte=1000, kreis=dict(x=xr, y=yr, r=rs, rest=0.05), profil=[[z, rs, 50] for z in np.arange(0.25, 11.9, 0.5)],
         dach=dict(gueltig=True, z_traufe=zt, r_traufe=rt, z_spitze=zs, profil=[[zt, rt], [12.6, 1.1], [13.5, 0.45], [zs, 0.0]], familie="geschweift"))
from pfade import temp_ordner
tmp = temp_ordner("dachform_"); os.makedirs(os.path.join(tmp, "audit")); KA = os.path.join(tmp, "audit", "koerper_auto.json"); json.dump(dict(haufen=[H]), open(KA, "w"))
teile = ([haupt, neben], 0, [36.0, 13.7])
orig = B.lod2_teile_aus_objekt
box = (-0.5, 6.05, 3.5, 9.0)                                                     # Grundriss des Nebenteils ausserhalb des Hauptkoerpers
try:
    B.lod2_teile_aus_objekt = lambda d: None                                      # Rot-Probe: alter Stand (kein Ersetzen)
    k_alt, _ = B.drehkoerper_aus_wolkenrest(lod2_koerper(), KA)
    B.lod2_teile_aus_objekt = lambda d: teile
    k_neu, bel = B.drehkoerper_aus_wolkenrest(lod2_koerper(), KA)
finally:
    B.lod2_teile_aus_objekt = orig
r13 = float(np.interp(13.0, [12.6, 13.5], [1.1, 0.45])) + 0.03                  # Dachradius bei z 13,0 laut Profil + Facettenrand
a_alt13 = flaeche_ausserhalb(k_alt, 13.0, xr, yr, r13, box); a_neu13 = flaeche_ausserhalb(k_neu, 13.0, xr, yr, r13, box)
a_alt5 = flaeche_ausserhalb(k_alt, 5.0, xr, yr, rs + 0.02, box); a_neu5 = flaeche_ausserhalb(k_neu, 5.0, xr, yr, rs + 0.02, box)
chk(a_alt13 > 1.0, f"T1a Rot-Probe: alter Stand hat bei z 13,0 einen Kasten um das Kegeldach ({a_alt13:.2f} m2 ausserhalb des Dachradius)")
chk(a_neu13 < 0.05, f"T1b neu: bei z 13,0 nichts ausserhalb des Daches ({a_neu13:.3f} m2)")
chk(a_alt5 > 0.2 and a_neu5 < 0.05, f"T1c Schaft z 5,0: LoD2-Ecken ausserhalb des Kreises alt {a_alt5:.2f} -> neu {a_neu5:.3f} m2")
hq = CrossSection([[[-6.0, -6.0], [6.0, -6.0], [6.0, 5.85], [-6.0, 5.85]]])
chk(abs((k_neu.slice(20.0) ^ hq).area() - hq.area()) < 0.01 and abs((k_neu.slice(5.0) ^ hq).area() - hq.area()) < 0.01, "T1d Hauptkoerper unveraendert (z 5 und z 20)")
chk(any("ersetzt" in b.get("element", "") for b in bel), "T1e Beleg nennt das Ersetzen")
chk(len(k_neu.decompose()) == 1, f"T1f ein Koerper ({len(k_neu.decompose())})")
# Gegenprobe: Nebenteil, das der Kreis NICHT deckt (weit weg), bleibt
k_g, bel_g = B.lod2_teil_durch_rund(lod2_koerper(), ([haupt, neben + [8.0, 0.0]], 0, [36.0, 13.7]), xr, yr, rt, zs)
chk(not bel_g and abs(k_g.volume() - lod2_koerper().volume()) < 1e-3, "T1g ungedecktes Nebenteil bleibt unberuehrt")

# ---------- T2 dachflaeche_monoton ----------
P = [[36.96, -6.6, 6.1, -6.8, 5.2, 900], [37.46, -6.8, 6.8, -6.7, 5.2, 1500], [37.96, -5.8, 6.5, -6.4, 5.1, 1200], [38.46, -5.3, 4.8, -4.8, 4.7, 300],
     [40.46, -4.0, 3.3, -3.4, 3.3, 100], [41.96, -3.1, 2.5, -2.8, 2.3, 90], [42.46, -2.7, 2.5, -2.9, 2.1, 80], [42.96, -2.45, 2.76, -2.7, 1.9, 70], [43.46, -2.1, 2.5, -2.3, 1.7, 60]]
def waechst(Q, i0):
    return [(Q[i][0], s) for i in range(i0 + 1, len(Q)) for s, (a, b) in enumerate(((Q[i][1], Q[i - 1][1]), (Q[i][3], Q[i - 1][3]))) if a < b - 1e-6] + \
           [(Q[i][0], s) for i in range(i0 + 1, len(Q)) for s, (a, b) in enumerate(((Q[i][2], Q[i - 1][2]), (Q[i][4], Q[i - 1][4]))) if a > b + 1e-6]
i0 = int(np.argmax([(p[2] - p[1]) + (p[4] - p[3]) for p in P]))
chk(len(waechst(P, i0)) > 0, f"T2a Rot-Probe: Eingang waechst ueber der Traufe nach aussen {waechst(P, i0)}")
Q, bel = B.dachflaeche_monoton(P)
chk(not waechst(Q, i0), "T2b nach dem Guard waechst keine Seite nach oben")
chk(Q[:i0 + 1] == [list(p) for p in P[:i0 + 1]], "T2c Traufe/Ueberstand bis zur breitesten Scheibe unveraendert")
chk(bel and "monoton" in bel[0]["element"], "T2d Beleg vorhanden")
chk(all(len(q) == len(p) for q, p in zip(Q, P)), "T2e Zusatzfelder bleiben erhalten")

# ---------- T3 Ende-zu-Ende dach_aus_profil ----------
D = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], z0=36.96, schritt=0.5, wand_halb=[6.0, 6.0], neigung_grad=50,
         scheiben=[list(p[:5]) + [p[5], []] for p in P] + [[43.96, -1.8, 2.1, -2.0, 1.7, 50, []], [44.46, -1.5, 1.8, -1.8, 1.5, 40, []], [44.96, -1.2, 1.4, -1.3, 1.2, 30, []],
                                                       [45.46, -0.9, 1.1, -1.1, 0.9, 20, []], [45.96, -0.85, 0.85, -0.85, 0.85, 20, []]],
         spitze_foto=dict(gueltig=True, achse=[0.0, 0.0], hals_halb=0.8, spitze_z=50.0, profil=[[45.96, 0.85, 9, 0.1, "rund", 0.0, 0.85], [47.0, 0.8, 9, 0.1, "rund", 0.0, 0.8],
                                                                                              [48.5, 1.2, 9, 0.1, "rund", 0.0, 1.2], [49.5, 0.3, 9, 0.1, "rund", 0.0, 0.3]]))
DP = os.path.join(tmp, "dach_profil.json"); json.dump(D, open(DP, "w"))
def zuwachs(k):
    prof = []
    for z in np.arange(38.6, 45.5, 0.1):
        bb = k.slice(float(z)).bounds(); prof.append([z, bb[0], bb[2], bb[1], bb[3]])
    return [round(float(prof[i][0]), 2) for i in range(1, len(prof)) if prof[i][1] < prof[i - 1][1] - 0.02 or prof[i][2] > prof[i - 1][2] + 0.02 or prof[i][3] < prof[i - 1][3] - 0.02 or prof[i][4] > prof[i - 1][4] + 0.02]
rumpf = lambda: M.cube((12.0, 12.0, 37.0)).translate((-6.0, -6.0, 0.0))
# 29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoss 1): der Wolkenpfad baut KEIN Dach mehr (frueher Schichtprofil der Wolke, Guard gegen Zuwachs). Ohne Foto-Dachflaeche:
# Koerper unveraendert + 'NICHT GEBAUT'-Beleg. Rot-Probe = alter Zustand: jedes Dachvolumen ueber z0 aus den Wolkenscheiben.
k3, b3 = B.dach_aus_profil(rumpf(), DP)
chk(abs(k3.volume() - rumpf().volume()) < 1e-6 and any(b_.get("rolle") == "nicht_gebaut" and "Dach ab z" in b_["element"] for b_ in b3),
    f"T3a Wolkenpfad ohne Foto-Dachflaeche: Dach NICHT gebaut (Volumen {k3.volume():.1f} = Rumpf {rumpf().volume():.1f}), Beleg {[b_['element'][:30] for b_ in b3][:3]}")
s_neu = zuwachs(k3)
chk(not s_neu, f"T3b gebautes Dach waechst zwischen Traufe und Laternenfuss nirgends nach aussen (Hoehen mit Zuwachs: {s_neu[:8]})")
print("ERGEBNIS:", "alle Pruefungen bestanden" if not any(F) else f"{sum(F)} FEHLER")
sys.exit(1 if any(F) else 0)
