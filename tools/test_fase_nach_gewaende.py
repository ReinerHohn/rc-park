#!/usr/bin/env python3
"""test_fase_nach_gewaende.py - FASE BLEIBT OFFEN NACH GEWAENDE-BAND UND BOGENSTEINEN (Befund TOR100, 06.12.2026). Ohne Dateien, < 30 s.

Anlass: Nordbogen f00 der Kette liegt mit dem Scheitel unter der Fotokante (Bestand trifft sie). Gemessen (Agent ursache-tor100):
- Die Wandlage ist NICHT die Ursache: SIFT-Triangulation aus 8 Fotos (226 Punkte je >= 3 Fotos, Schnittwinkel Median 17 Grad) legt Mauer und Bogensteine bei
  w -0,42 (Kette -0,41, Bestand +0,03 = alte LoD2-Ebene vor Commit 0d38f99ff).
- Die Oeffnung der Kette in der Wandebene hat den Scheitel 6,69 (= LICHTE Oeffnung), die Fotos zeigen die Kante in der Wandebene bei ~7,0 (6 Fotos, Bild
  /media/oem/rcdaten/tmp/tor100/scheitel.jpg); gewaende_fase (Paket D, TOR82) schneidet die Fase bis zur Aussenkante (aussenmass s 7,14) richtig - aber
  bogen_gewaende_spaet baut DANACH das Gewaende-Band (und bogensteine_bauen den Rahmen) vom LICHTEN Umriss aus wieder auf: die Fase ist zu.
Klasse: spaete Anbauten an eine Oeffnung (Band, Rahmen, Bogensteine) fuellen einen frueher gemessenen Freiraum (Fase in der Wandebene) wieder. Fix: derselbe
Fasen-Schnitt (bauteile.fase_huelle) nach den spaeten Anbauten noch einmal, ab derselben gesetzten Wand.
Pruefungen:
 1. nach oeffnungen_aus_json + bogen_gewaende_spaet ist der Rand zwischen Aussenkante und lichter Oeffnung in der Wandebene offen (Scheitel, beide Pfosten).
 2. das Band ausserhalb der Aussenkante steht noch (Vorsprung vor der Wand), die lichte Oeffnung ist offen, hinter der Fasentiefe ist Mauer.
 3. ohne aussenmass (keine Fase) baut bogen_gewaende_spaet das Band wie bisher bis an den lichten Umriss.
 4. liegt die Innenkante nicht tiefer als das Band (Sued f01: Parallaxe 0,07 / -0,14), bleibt das Band (Kurzkette 06.12.: Nachschnitt dort F1 0,569 -> 0,377).
Verwandt: tools/test_durchgang_vorlaeufig.py (Teil 5 Fase), bauteile.gewaende_fase / fase_huelle / bogen_gewaende_spaet / bogensteine_bauen."""
import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauteile as BT, gestalt_quelle as GQ, pfade
from manifold3d import Manifold as M

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

GQ_ = dict(id="fm:test", werkzeug="bogen_gewaende", art="foto", n_fotos=12, fotos=[])
OE = dict(art="bogen", gebaut=True, durchfahrt=False, form="spitz", u=0.0, breite=4.4, kaempfer=4.0, scheitel=6.2, unten=0.0, tiefe_m=0.6, annahmen=[],
          aussenmass=dict(breite=4.8, kaempfer=3.8, scheitel=6.8), gewaende=dict(breite=0.2, scheitel=0.6, tiefe_innenkante_links=0.3, tiefe_innenkante_rechts=None),
          gewaende_band=dict(aussen=0.69, vorsprung=0.07, innen=0.0, gestalt_quelle=GQ_),
          bogensteine=dict(innen=0.5, aussen=0.9, stufe=0.07, vorsprung=0.07, fugen=[], gestalt_quelle=GQ_))

def bauen(x):
    GQ.zuruecksetzen(); k0 = M.cube((3.0, 12.0, 12.0)).translate((-3.0, -6.0, 0.0))
    with tempfile.TemporaryDirectory(dir=pfade.temp_ordner()) as td:
        a_ = os.path.join(td, "audit"); os.makedirs(a_); oj = os.path.join(a_, "oeffnungen_auto.json")
        json.dump({"f00": dict(o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], oeffnungen=[x])}, open(oj, "w"))
        k, bel, _ = BT.oeffnungen_aus_json(k0, oj)
        k, bel2 = BT.bogen_gewaende_spaet(k, oj)
    return k, bel + bel2

def voll(k, px, py, pz, a=0.02): return (k ^ M.cube((a, a, a)).translate((px - a / 2, py - a / 2, pz - a / 2))).volume() > 1e-9

k, bel = bauen(OE)
pruef(any("Gewaende-Band" in str(b.get("element", "")) for b in bel), "Gewaende-Band wurde gebaut (Beleg)")
# Fase-Bereich in der Wandebene: Scheitel zwischen lichter (6,2) und Aussenkante (6,8), Pfosten zwischen 2,2 und 2,4
# Fasenflaeche: Scheitel von (z 6,8, w 0) nach (z 6,2, w -0,3), Pfosten von (y 2,4, w 0) nach (y 2,2, w -0,3); Proben VOR der Fasenflaeche, aber hinter der
# Rahmenstufe (0,07), die bogensteine_bauen ohnehin zuruecksetzt - dort fuellen Band/Rahmen (w_lo = Oberflaeche - 0,15) die Fase wieder
for nm, (pw, py, pz) in (("Scheitel z 6,45 w -0,12", (-0.12, 0.0, 6.45)), ("Scheitel z 6,60 w -0,08", (-0.08, 0.0, 6.6)),
                         ("Pfosten links y 2,30 w -0,12", (-0.12, 2.30, 2.0)), ("Pfosten rechts y -2,30 w -0,12", (-0.12, -2.30, 2.0))):
    pruef(not voll(k, pw, py, pz, 0.01), f"1. Fase offen nach Gewaende/Bogensteinen: {nm}")
pruef(voll(k, 0.03, 0.0, 6.88), "2. Band/Steine ausserhalb der Aussenkante stehen (w +0,03, z 6,88)")
pruef(not voll(k, -0.2, 0.0, 6.0), "2. lichte Oeffnung offen (w -0,2, z 6,0)")
pruef(voll(k, -0.45, 0.0, 6.55), "2. hinter der Fasentiefe (0,30) Mauer (w -0,45, z 6,55)")
k2, _ = bauen({kk: v for kk, v in OE.items() if kk != "aussenmass"})
pruef(voll(k2, -0.1, 0.0, 6.3), "3. ohne aussenmass: Band/Rahmen bis an den lichten Umriss (wie bisher, w -0,1 z 6,3)")
# 4. Innenkante in der Wandebene (Sued f01 echt: Parallaxe 0,069 / -0,142 = Rauschen): Innen- und Aussenkante sind die Kanten des Werkstein-Bands -> kein Nachschnitt
k4, bel4 = bauen(dict(OE, gewaende=dict(OE["gewaende"], tiefe_innenkante_links=0.069, tiefe_innenkante_rechts=-0.142)))
pruef(voll(k4, 0.03, 0.0, 6.75) and voll(k4, -0.1, 0.0, 6.3), "4. Innenkante nicht tiefer als das Band (0,07/-0,14): Steinkoepfe innerhalb der Aussenkante bleiben (w +0,03 z 6,75; w -0,1 z 6,3)")
pruef(any("kein Nachschnitt" in str(m_.get("fase_offen", "")) for b_ in bel4 for m_ in (b_.get("masse") if isinstance(b_.get("masse"), list) else [])), "4. Beleg nennt 'kein Nachschnitt' mit Grund")
# 5. (07.12.2026 TOR120, Lauf main1207b Nord f00: Parallaxe Innenkante 0,37 / 0,066 statt 1,318 / 0,493 in main1206d - F1 0,656 -> 0,163) EINE Laibung mit belegt
# tiefer Innenkante reicht (wie oeffnungen_aus_kanten.ruecksprung_belegt): die Parallaxentiefe faellt bei schmaler Blickspanne nur nach der FLACHEN Seite aus
# (Hough-Gleichstand -> flachere Tiefe), eine flache Seite widerlegt die tiefe nicht. Vorher: min() beider Seiten -> eine verrauschte Seite sperrte den Nachschnitt.
k5, bel5 = bauen(dict(OE, gewaende=dict(OE["gewaende"], tiefe_innenkante_links=0.37, tiefe_innenkante_rechts=0.066)))
# Fasentiefe = belegte (tiefste) Seite >= FASE_MIN_M (fase_huelle, seit KET125; vorher Median) -> Pfostenprobe vor der Fasenflaeche
for nm, (pw, py, pz) in (("Scheitel z 6,45 w -0,12", (-0.12, 0.0, 6.45)), ("Pfosten rechts y -2,30 w -0,06", (-0.06, -2.30, 2.0))):
    pruef(not voll(k5, pw, py, pz, 0.01), f"5. eine Seite belegt tief (0,37 / 0,066): Fase nachgeschnitten, {nm} offen")
pruef(any("nachgeschnitten" in str(m_.get("fase_offen", "")) for b_ in bel5 for m_ in (b_.get("masse") if isinstance(b_.get("masse"), list) else [])), "5. Beleg nennt den Nachschnitt")
# 6. (07.12.2026 KET125, Kurzkette int1207d Nord f00) Die FASENTIEFE folgt derselben belegten Seite wie das Gate (5.): vorher Median(0,37, 0,066) = 0,22 -> die
# ausgefallene flache Seite machte die Fase flach und breit (Bild: breites helles Band, Bogenstein-Ring nur noch Striche), F1 Zone 0,25; mit der belegten Tiefe 0,37
# auf denselben Eingaben 0,53 (Stand main1207c 0,19). Pfosten: Fasenflaeche von (y 2,4, w 0) nach (y 2,2, w -0,37) -> bei w -0,25 liegt sie bei y 2,265;
# hinter Band/Rahmen (w_lo -0,15 / -0,22). Mit Tiefe 0,22 waere dort schon die lichte Oeffnung (y 2,2) = Mauer.
pruef(not voll(k5, -0.25, 2.24, 2.0, 0.01), "6. Fasentiefe = belegte (tiefe) Seite 0,37, nicht Median mit der ausgefallenen flachen Seite: Pfosten y 2,24 w -0,25 offen")
pruef(voll(k5, -0.45, 2.24, 2.0, 0.01), "6. hinter der belegten Fasentiefe (0,37) Mauer (y 2,24 w -0,45)")

print(f"{'FEHLER: ' + str(len(fehler)) if fehler else 'alle Tests bestanden'}")
sys.exit(1 if fehler else 0)
