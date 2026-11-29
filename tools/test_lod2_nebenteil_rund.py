#!/usr/bin/env python3
"""test_lod2_nebenteil_rund.py - LoD2-Nebenteil nie ZUSAETZLICH zu einem Foto-Rundkoerper (Audit Schwabentor 28.11.2026: LoD2-Teil 1, Prisma 2,99 x 2,65 m mit
ANNAHME-Flachdach 13,69 m, stand neben/um rund0 und verdeckte dessen Kegeldach). Synthetisch, keine Objektzahlen.
  N1 dach_bauen.nebenteile_durch_rund: Nebenteil mit Deckung >= 0,8 entfaellt, ungedecktes bleibt, Hauptteil nie.
  N2 dach_bauen.rund_aus_fotos: nur mass_quelle 'foto_umriss' + angenommen; Wolken-Rundkoerper ersetzt kein LoD2-Teil (KERNMETHODE).
  N3 Warum an der Quelle (Rot-Probe 243d6d2f3-Weg): hohler Koerper (Haupt + Nebenteil) -> Nebenteil nachtraeglich abgetragen -> Hohlraum an der alten Fuge OFFEN;
     Quellweg (Nebenteil nie gebaut) -> Hohlraum geschlossen.
  N4 bauteile.rund_anschluss: Schaftkreis beruehrt die Wand nur (Luecke 0,02 m) -> ein Koerper; Rot-Probe ohne Anschluss zwei Koerper; Luecke 0,5 m > Toleranz -> kein Anschluss, Beleg.
  N5 drehkoerper_aus_wolkenrest: Foto-Rundkoerper mit Anschluss. OFFEN: Wolken-Rundkoerper ohne Fotomass wird weiter gebaut (Ausschluss bricht
     test_koerper_schleife/test_rund_putz_glatt, deren Annahmeregel auf Wolkenpunkten beruht - SPEC Inv. 1/3, eigener Auftrag).
Verwandt: tools/test_dach_form_guards.py (T1 nachtraegliches Ersetzen), tools/dach_bauen.py, tools/bauteile.py (drehkoerper_aus_wolkenrest). Vorlaeufer: bauteile.lod2_teil_durch_rund. < 10 s.
"""
import os, sys, json, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from manifold3d import Manifold as M, CrossSection
import dach_bauen as DB
import bauteile as B
from pfade import temp_ordner

F = []
def chk(b, t):
    print(("ok     " if b else "FEHLER ") + t, flush=True); F.append(not b)

haupt = np.array([[-6.0, -6.0], [6.0, -6.0], [6.0, 6.0], [-6.0, 6.0]])
neben = np.array([[0.0, 6.0], [3.0, 6.0], [3.0, 8.6], [0.0, 8.6]])
fern = neben + [-8.0, 0.0]
xr, yr, rs = 1.5, 7.6, 1.58                                                      # Kreis beruehrt y 6,02 (Luecke 0,02 zur Hauptwand y 6,0)

# N1
weg, bel = DB.nebenteile_durch_rund([haupt, neben, fern], [144.0, 7.8, 7.8], 0, [("rundX", xr, yr, rs)])
chk(weg == {1} and bel and "nicht gebaut" in bel[0]["element"], f"N1 gedecktes Nebenteil entfaellt, fernes bleibt, Hauptteil nie: {sorted(weg)}")
chk(DB.nebenteile_durch_rund([haupt, neben], [144.0, 7.8], 0, [("klein", xr, yr, 0.8)])[0] == set(), "N1b kleiner Kreis (Deckung < 0,8) ersetzt nichts")

# N2
T = temp_ordner("test_nebenteil_rund_"); KA = os.path.join(T, "koerper_auto.json")
prof = [[z, rs, 50] for z in np.arange(0.25, 10.0, 0.5)]
json.dump(dict(haufen=[dict(id="foto", form="rund", mass_quelle="foto_umriss", angenommen=True, kreis=dict(x=xr, y=yr, r=rs), profil=prof),
                       dict(id="wolke", form="rund", angenommen=True, punkte=500, kreis=dict(x=-6.5, y=7.6, r=1.5, rest=0.1), profil=prof),
                       dict(id="abgelehnt", form="rund", mass_quelle="foto_umriss", angenommen=False, kreis=dict(x=9.0, y=0.0, r=1.0), profil=prof)]), open(KA, "w"))
R = DB.rund_aus_fotos(KA)
chk([r[0] for r in R] == ["foto"] and abs(R[0][3] - rs) < 1e-6, f"N2 nur Foto-Rundkoerper zaehlen: {[r[0] for r in R]}")

# N3 Hohlraum an der Fuge
k_alt = M.extrude(CrossSection([haupt.tolist()]), 12.0) + M.extrude(CrossSection([neben.tolist()]), 10.0)
innen = M.extrude((CrossSection([haupt.tolist()]) + CrossSection([neben.tolist()]).offset(0.2, B.JoinType.Miter) ^ CrossSection([[[-5.9, -5.9], [5.9, -5.9], [5.9, 8.5], [-5.9, 8.5]]])).offset(-0.1, B.JoinType.Miter), 9.0).translate((0, 0, 0.5))
k_alt = k_alt - innen                                                               # hohl wie aushoehlen: Hohlraum laeuft ueber die Fuge ins Nebenteil
k_alt, _ = B.lod2_teil_durch_rund(k_alt, ([haupt, neben], 0, [12.0, 10.0]), xr, yr, rs, 10.0)
k_neu = M.extrude(CrossSection([haupt.tolist()]), 12.0) - M.extrude(CrossSection([haupt.tolist()]).offset(-0.1, B.JoinType.Miter), 9.0).translate((0, 0, 0.5))
loecher = lambda k: len(k.slice(5.0).to_polygons())                              # geschlossen: Aussen + Hohlraum = 2 Umrisse; offen: 1 (C-Form)
chk(loecher(k_alt) == 1, f"N3a Rot-Probe: nachtraegliches Abtragen nach dem Aushoehlen oeffnet den Hohlraum ({loecher(k_alt)} Umriss bei z 5)")
chk(loecher(k_neu) == 2, f"N3b Quellweg: Hauptwand geschlossen ({loecher(k_neu)} Umrisse)")

# N4 Anschluss
k0 = M.extrude(CrossSection([haupt.tolist()]), 12.0)
zyl = M.cylinder(10.0, rs, rs, 96).translate((xr, yr, 0.0))
chk(len((k0 + zyl).decompose()) == 2, "N4a Rot-Probe: Schaft beruehrt die Wand nur -> zwei Koerper")
tl, bl = B.rund_anschluss(k0, xr, yr, prof, 10.0, 96)
chk(len(tl) == 1 and len((k0 + zyl + tl[0]).decompose()) == 1 and "ueberbrueckt" in bl[0]["element"], f"N4b Anschluss ueberbrueckt 0,02 m -> ein Koerper ({bl[0]['element'][:90] if bl else '-'})")
v_extra = (tl[0] - zyl).volume() if tl else 99
chk(v_extra < 2 * rs * 0.10 * 10.0, f"N4c Anschluss klein (Zusatzvolumen {v_extra:.2f} m3 <= Schaftbreite x 0,10 m x Hoehe)")
tl2, bl2 = B.rund_anschluss(k0, xr, yr + 0.5, prof, 10.0, 96)
chk(not tl2 and bl2 and "ohne Anschluss" in bl2[0]["element"], "N4d Luecke 0,5 m > Fototoleranz -> nichts gebaut, Beleg")
tl3, _ = B.rund_anschluss(k0, xr, yr - 0.3, prof, 10.0, 96)
chk(not tl3, "N4e Schaft ueberlappt schon -> kein Anschluss")

# N5 Foto-Rundkoerper im Generatorweg angeschlossen (Wolken-Rundkoerper: Ausschluss offen, siehe Kopf)
k5, b5 = B.drehkoerper_aus_wolkenrest(k0, KA)
chk(any("Rundkoerper foto" in b["element"] for b in b5) and any("Anschluss" in b["element"] for b in b5), "N5 Foto-Rundkoerper gebaut und angeschlossen")

# N6 Quellen-Waechter (Kette 1128g #0/#104 rot): Ersetzen durch den FOTO-Rundkoerper = Bericht (rolle 'bericht', die Gestalt traegt der Rundkoerper mit gestalt_quelle);
# ohne Fotomass bleibt es rot (Rot-Probe). 29.11.2026: der Waechter liest das FELD (gestalt_quelle/rolle), nicht mehr den Text.
import quellen_waechter as QW
chk(QW.pruefe_eintrag(bel[0]) is None, f"N6a nebenteile_durch_rund-Beleg traegt Fotomass (foto_umriss={bel[0].get('foto_umriss')})")
_, b6 = B.lod2_teil_durch_rund(M.extrude(CrossSection([haupt.tolist()]), 12.0) + M.extrude(CrossSection([neben.tolist()]), 10.0), ([haupt, neben], 0, [12.0, 10.0]), xr, yr, rs, 10.0, foto_umriss="foto")
_, b7 = B.lod2_teil_durch_rund(M.extrude(CrossSection([haupt.tolist()]), 12.0) + M.extrude(CrossSection([neben.tolist()]), 10.0), ([haupt, neben], 0, [12.0, 10.0]), xr, yr, rs, 10.0)
chk(b6 and QW.pruefe_eintrag(b6[0]) is None and b7 and QW.pruefe_eintrag(b7[0]) is not None, "N6b lod2_teil_durch_rund: mit Foto-Rundkoerper gruen, ohne Fotomass rot")
print("ERGEBNIS:", "alle Pruefungen bestanden" if not any(F) else f"{sum(F)} FEHLER"); sys.exit(1 if any(F) else 0)
