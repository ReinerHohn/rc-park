#!/usr/bin/env python3
"""test_durchgang_vorlaeufig.py - DURCHBLICK = DURCHGANG (Paket D, 06.12.2026). Ohne Dateien, < 30 s.

Anlass: Flaechenpruefung des Abweichungsfinders (--flaeche, 05.12.) fand die Torbogen-Durchfahrt des Schwabentors im STL auf Sued UND Nord durch eine
0,104-m-Schale geschlossen (Strahltest), die Fotos zeigen sie offen. Ursache (gemessen, /media/oem/rcdaten/tmp/abw_flaeche/modell.stl = Zwischen-STL der
Kettenstufe 'bauen' 05.12. 16:37): tools/oeffnungen_bogen.py verwarf f00 (Durchblick 99 %) und f01 (93 %) NUR wegen der Sweep-Form (form_offen); erst die
spaetere Stufe bauplan_oeffnungen_wandbild rettete sie. Bis dahin: keine Oeffnung -> z_massiv None -> bauteile.aushoehlen hoehlt bis zum Boden ->
Aussenschale WAND_MM 1,2 mm x 87 = 0,104 m ueber dem Bogen. Fix: oeffnungen_bogen.durchgang_vorlaeufig baut belegten Durchblick sofort (Sweep-Form,
form_vorlaeufig, ROT), paaren() macht daraus die Durchfahrt; oeffnungen_aus_kanten.uebernehmen ersetzt die Form nur durch eine SICHERE Fotokanten-Form.

Vorgespielt mit den ECHTEN Kandidaten des Schwabentors (oeffnungen_auto.json vor der Rettung, 05.12.: Lage, Form, Durchblick, Gruende):
 1. durchgang_vorlaeufig: beide gebaut + form_vorlaeufig; NICHT: kein Durchblick, Wand daneben nicht deckungsgleich, schon gebaut.
 2. paaren: f00 und f01 werden gegenseitig Durchfahrt (Fall a), Annahme 'Form vorlaeufig' vermerkt.
 3. Generator: Strahl durch den Torweg (z 2 m) trifft nichts (vorher: Schale 0,104 m an beiden Stirnen); ueber dem Scheitel Mauer; Veto form_vorlaeufig ROT.
 4. uebernehmen: sichere Wandbild-Form ersetzt die vorlaeufige (form_vorlaeufig False, Annahme weg, Durchfahrt bleibt); unsichere ersetzt sie nicht.
 5. TOR82 Fase: bauteile.gewaende_fase oeffnet den Rand zwischen Aussenkante (aussenmass, in der Wandebene) und lichter Oeffnung bis zur Parallaxentiefe.
 6. BL15: gesamtkette ruft tools/durchfahrt_innen_fotos.py als Stufe bauplan_durchfahrt_innen auf (war seit 30.11. nicht verdrahtet).
Verwandt: tools/test_durchfahrt_wandbild.py (Rettung aus Fotokanten), tools/oeffnungen_bogen.py, tools/oeffnungen_aus_kanten.py, bauteile.oeffnungen_aus_json / gewaende_fase, tools/durchfahrt_innen_fotos.py."""
import sys, os, json, copy, tempfile, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oeffnungen_bogen as OB, oeffnungen_aus_kanten as OK, bauteile as BT, gestalt_quelle as GQ, pfade
from manifold3d import Manifold as M

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

# echte Kandidaten Schwabentor (gpu_port_b audit/oeffnungen_auto.json 05.12.2026 14:03, gekuerzt)
F00 = dict(o=[3.7363, 15.2852], d=[-0.029656, 0.99956], n=[0.99956, 0.029656], fotos=["a", "b", "c"], oeffnungen=[dict(
    art="bogen", kasten=[-2.37, 1.98, -0.02, 7.26], stimmen=8, gesehen=8, unten=-0.028, wand_tiefe_m=-0.35, gebaut=False, form="stich", u=-0.111, breite=4.58, kaempfer=4.877, scheitel=6.258,
    rest=dict(wand_innen=0.017, rand_wand=0.309), durchblick=dict(offen_innen=0.988, offen_flaeche_innen=0.763, bekannt_innen=0.773, offen_wand=0.163),
    grund="Bogenrand nur zu 31 % von Wand begrenzt - Form nicht belegt", form_offen=True, _p=[-0.111, 4.58, 4.877, 1.381])])
F01 = dict(o=[-7.9413, 14.9032], d=[0.043685, -0.999045], n=[-0.999045, -0.043685], fotos=["d", "e", "f"], oeffnungen=[dict(
    art="bogen", kasten=[-2.6, 2.28, 0.06, 6.89], stimmen=8, gesehen=9, unten=-0.028, wand_tiefe_m=-0.25, gebaut=False, form="stich", u=-0.24, breite=5.055, kaempfer=4.32, scheitel=5.811,
    rest=dict(wand_innen=0.063, rand_wand=0.514), durchblick=dict(offen_innen=0.931, offen_flaeche_innen=0.653, bekannt_innen=0.701, offen_wand=0.053),
    grund="Wand im Inneren der Form (6 %)", form_offen=True, _p=[-0.24, 5.055, 4.32, 1.491])])
ROH = {"f00": F00, "f01": F01}
class A_: nische, offen, offen_flaeche = OB.NISCHE_M, 0.6, 0.3

def kette_vor_wandbild(roh):
    erg = copy.deepcopy(roh)
    for F in erg.values(): OB.durchgang_vorlaeufig(F["oeffnungen"])
    OB.paaren(erg, {}, A_)
    for F in erg.values():
        for x in F["oeffnungen"]:
            x.pop("_p", None); x.pop("_nur_form", None)
    return erg

# ---- 1: durchgang_vorlaeufig ----
E = kette_vor_wandbild(ROH); x0, x1 = E["f00"]["oeffnungen"][0], E["f01"]["oeffnungen"][0]
pruef(x0["gebaut"] and x1["gebaut"] and x0.get("form_vorlaeufig") and x1.get("form_vorlaeufig") and x0["grund"] == "" and "Bogenrand" in x0.get("grund_sweep", ""),
      f"Durchblick 99 %/93 %, nur Sweep-Form offen -> vorlaeufig gebaut (f00 {x0['gebaut']}, f01 {x1['gebaut']})")
pruef(OB.form_offen(x0) and OB.form_offen(x1), "form_offen bleibt True (Fotokanten duerfen die Form noch liefern)")
for nm, g_ in (("kein Durchblick", "; kein Durchblick im Inneren (offen 0.2, Flaeche 0.1)"), ("Wand daneben", "; Wand daneben nicht deckungsgleich (offen 0.6) - Sweep hier nicht belastbar")):
    k_ = copy.deepcopy(F00); k_["oeffnungen"][0].update(grund=k_["oeffnungen"][0]["grund"] + g_, form_offen=False)
    n_ = OB.durchgang_vorlaeufig(k_["oeffnungen"]); pruef(n_ == 0 and not k_["oeffnungen"][0]["gebaut"], f"NICHT gebaut: {nm}")
k_ = [dict(art="bogen", kasten=[0, 1, 0, 3], gebaut=False, grund="kein Durchblick im Kasten (offen 0.1 m2)")]; pruef(OB.durchgang_vorlaeufig(k_) == 0 and not k_[0]["gebaut"], "NICHT gebaut: Kasten ohne Durchblick")

# ---- 2: paaren -> Durchfahrt ----
pruef(x0.get("durchfahrt") and x1.get("durchfahrt") and x0.get("gegen") == "f01" and x1.get("gegen") == "f00", f"Durchfahrt beidseitig (f00 gegen {x0.get('gegen')}, f01 gegen {x1.get('gegen')}, Tiefe {x0.get('tiefe_m')}/{x1.get('tiefe_m')})")

# ---- 3: Generator ----
def bauen(auto):
    turm = M.cube((11.68, 12.5, 20.0)).translate((-7.94, 9.0, 0.0)); GQ.zuruecksetzen()
    with tempfile.TemporaryDirectory(dir=pfade.temp_ordner()) as td:
        a_ = os.path.join(td, "audit"); os.makedirs(a_); oj = os.path.join(a_, "oeffnungen_auto.json"); json.dump(auto, open(oj, "w"))
        k, bel, zm = BT.oeffnungen_aus_json(turm, oj); veto = json.load(open(os.path.join(a_, "quellen_veto.json")))
    fenster = M.cube((0.6, 1.0, 1.5)).translate((-8.3, 18.0, 12.0))          # ein Fenster, damit aushoehlen einen Hohlraum laesst (wie im Generator)
    BT.DURCH.clear(); k, n_off, _ = BT.aushoehlen(k, d=1.2 * 87 / 1000.0, schnitte=[fenster], z_min=zm)
    return k, zm, [e for s in veto.get("schritte", {}).values() for e in s]
def voll(k, px, py, pz, a=0.06): return (k ^ M.cube((a, a, a)).translate((px - a / 2, py - a / 2, pz - a / 2))).volume() > 1e-7
def zu(k, z=2.0, y=15.1): return [round(float(px), 2) for px in np.arange(-8.2, 4.0, 0.03) if voll(k, px, y, z)]
alt = copy.deepcopy(ROH)
for F in alt.values():
    for x in F["oeffnungen"]: x.pop("_p")
k_alt, zm_alt, _ = bauen(alt); s_alt = zu(k_alt)
pruef(zm_alt is None and len(s_alt) > 0, f"Nachstellung alt (verworfen): Torweg zu, Material bei x {s_alt[:3]}..{s_alt[-3:]} (Schale), z_massiv {zm_alt}")
k_neu, zm_neu, V = bauen(E); s_neu = zu(k_neu)
pruef(not s_neu, f"neu: Strahl durch den Torweg z 2 m trifft nichts ({len(s_neu)} volle Zellen)")
pruef(zm_neu is not None and voll(k_neu, -2.0, 15.1, zm_neu - 0.2) and voll(k_neu, -2.0, 10.0, 2.0), f"ueber dem Scheitel (z_massiv {zm_neu}) und neben dem Tor bleibt Mauer")
pruef(sum(1 for e in V if e.get("art") == "form_vorlaeufig") == 2, f"ROT: {sum(1 for e in V if e.get('art') == 'form_vorlaeufig')} Veto form_vorlaeufig (soll 2)")

# ---- 4: uebernehmen ----
WB = dict(id="f00_wand_o0", form="spitzbogen", sicher=True, form_quelle="wandbild", zone=[-2.1, 2.4, 1.5, 6.9], mitte_u=0.236, breite=dict(wert=4.422, hinweis="lichte Weite", quelle="Kantenzug"),
          kaempfer=dict(wert=3.801), scheitel=dict(wert=6.701), aussenmass=dict(breite=5.1), gewaende=dict(links=0.3, rechts=0.3, scheitel=0.3))
def lauf(auto, wb, nfo=41):
    with tempfile.TemporaryDirectory(dir=pfade.temp_ordner()) as td:
        p = os.path.join(td, "oa.json"); json.dump(auto, open(p, "w")); n = OK.uebernehmen(dict(ebenen={"f00_wand": dict(oeffnungen=[wb], wandbild=dict(einzelfotos=nfo))}), p, log=lambda *_: None)
        return n, json.load(open(p))
n, U = lauf(E, WB); y = U["f00"]["oeffnungen"][0]
pruef(n == 1 and y["form"] == "spitz" and abs(y["scheitel"] - 6.701) < 1e-6 and not y.get("form_vorlaeufig") and not y.get("form_offen") and y.get("durchfahrt")
      and not any(s.startswith("ANNAHME: Form vorlaeufig") for s in y["annahmen"]), f"sichere Fotokanten-Form ersetzt die vorlaeufige ({y['form']} s {y['scheitel']}, Durchfahrt {y.get('durchfahrt')})")
for nm, wb, nfo in (("Wandbild unsicher", dict(WB, sicher=False), 41), ("unsicher + 2 Fotos", dict(WB, sicher=False), 2)):
    n, U = lauf(E, wb, nfo); y = U["f00"]["oeffnungen"][0]
    pruef(n == 0 and y["gebaut"] and y.get("form_vorlaeufig") and y["form"] == "stich", f"{nm}: vorlaeufige Form bleibt (gebaut, ROT), nicht ueberschrieben")

# ---- 5: Fase aus der Aussenkante (TOR82) ----
OE = dict(art="bogen", gebaut=True, durchfahrt=False, form="spitz", u=0.0, breite=4.4, kaempfer=4.0, scheitel=6.2, unten=0.0, tiefe_m=0.6, annahmen=[],
          aussenmass=dict(breite=4.8, kaempfer=3.8, scheitel=6.8), gewaende=dict(breite=0.2, scheitel=0.6, tiefe_innenkante_links=0.3, tiefe_innenkante_rechts=None))
def wand(x):
    GQ.zuruecksetzen(); k0 = M.cube((3.0, 12.0, 12.0)).translate((-3.0, -6.0, 0.0))
    with tempfile.TemporaryDirectory(dir=pfade.temp_ordner()) as td:
        a_ = os.path.join(td, "audit"); os.makedirs(a_); oj = os.path.join(a_, "oeffnungen_auto.json")
        json.dump({"f00": dict(o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], oeffnungen=[x])}, open(oj, "w")); k, bel, _ = BT.oeffnungen_aus_json(k0, oj)
    return k, bel
k, bel = wand(OE)
pruef(not voll(k, -0.015, 0.0, 6.6, 0.02) and not voll(k, -0.015, 2.33, 2.0, 0.02) and not voll(k, -0.015, -2.33, 2.0, 0.02), "Fase: Rand zwischen Aussen- und Innenkante in der Wandebene offen (Scheitel 6,55, Pfosten)")
pruef(voll(k, -0.45, 0.0, 6.55) and not voll(k, -0.45, 0.0, 6.0) and voll(k, -0.02, 0.0, 7.0), "Fase: hinter der Fasentiefe Mauer, lichte Oeffnung offen, ueber der Aussenkante Mauer")
pruef(any("Fase aus Aussenkante" in h and "0.30" in h for h in [bel[0].get("hinweis", "")]), "Beleg nennt Fase und gemessene Tiefe 0,30 m")
k, bel = wand({kk: v for kk, v in OE.items() if kk != "aussenmass"})
pruef(voll(k, -0.02, 0.0, 6.55), "ohne aussenmass: keine Fase (unveraendert)")

# ---- 6: BL15 Innenform aus Fotos ist eine Kettenstufe (nach der Durchfahrt-Pruefung, vor Gewaende/Bau) ----
GK = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gesamtkette.py")).read()
i_d, i_i, i_g = GK.find('"bauplan_oeffnungen_durchfahrt"'), GK.find('"bauplan_durchfahrt_innen"'), GK.find('"bauplan_bogen_gewaende"')
pruef(0 <= i_d < i_i < i_g and "tools/durchfahrt_innen_fotos.py" in GK[i_i:i_g], "gesamtkette: Stufe bauplan_durchfahrt_innen (durchfahrt_innen_fotos.py) nach bauplan_oeffnungen_durchfahrt, vor bauplan_bogen_gewaende")

print(f"{'FEHLER: ' + str(len(fehler)) if fehler else 'alle Tests bestanden'}")
sys.exit(1 if fehler else 0)
