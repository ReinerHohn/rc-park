#!/usr/bin/env python3
"""test_linien_bestandsschutz.py - Rot-Probe Befund Kette 1130b (30.11.2026, Bestand-Tor): Linien-Bauteile des besten Stands 1129a fehlten seit 1129d
(BESTAND RUECKSCHRITT: BAUTEIL linie_band f00 Nord u +3,98 z 2,73 / u +4,94 z 9,26, linie_band f01 Sued u -3,11 z 16,12 ...).
Tauschtest (Kettenstufe bauplan_linien, tools/linien_bauteile.py): Code de136bb24 (Lauf 1129a) und 99b04e600 auf Eingabe 1129a gleich (14 Bauteile, alle
Baender da), beide Codes auf Eingabe 1130b gleich (Baender weg). Einzeltausch: nur ebenen/*/sweep.npz (Kanten-Sweep mit Stoermaske, ~9 % weniger Punkte)
kippt. Die Fotokanten sind in 1130b noch da, verworfen aber von WEICHEN Regeln: Rangfolge 'nicht unter den 30 staerksten' (f00 z 2,33, f01 z 15,82) und
'>= 50 % in der Vorbau-Zone' (f00 z 9,30 u 2,23..6,15, Vorbau u -3,82..4,58; 1129a lag die Kante bei u 3,73..6,15 nur zu 35 % darin).
Methode (tools/bestandsschutz.py, gleiche Mechanik wie schlitze_wandbild): weiche Regel verwirft kein Bestands-Linienbauteil; Verwurf nur bei Rueckprojektion
'erfunden'; Mass/Form aus den Fotokanten DIESES Laufs (Bestand nie Mass).
  1. Rangfolge: Kante f01 z 15,82 (Werte 1130b) hinter 30 staerkeren -> ohne Bestand verworfen (so 1130b); mit Bestand Kandidat, Sweep 'vor', Band gebaut,
     Waechter (bauteil_bestand_waechter.vergleichen) ordnet es dem Bestand zu.
  2. Vorbau-Zone: synthetische Punkte der Kante f00 z 9,30 u 2,23..6,15 -> Teil ausserhalb u 4,58..6,15 als eigene Kante (Punkte dieses Laufs).
  3. Gegenprobe: dieselbe Kante OHNE Bestandsbauteil bleibt verworfen; Bestandsbauteil mit Rueckprojektion ERFUNDEN/NICHT BELEGT bleibt verworfen
     (auch aelteres endmodell_tor-Format nur mit Zonennamen 'band_f01_z158-164'); harte Regel 'nur 2 Fotos' bleibt hart.
  4. schlitze_wandbild nutzt dieselbe Mechanik (bestand_schutz = bestandsschutz.schutz).
Aufruf: python3 tests/test_linien_bestandsschutz.py (numpy). LINIEN_PFAD=<alte linien_bauteile.py> prueft eine andere Fassung (Rot-Probe: Funktion fehlt / verworfen).
"""
import os, sys, json, importlib.util, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(os.path.dirname(HIER), "tools"); sys.path.insert(0, T)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(T, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_t", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
import bestandsschutz as BS, bauteil_bestand_waechter as BW
fehler = []; n_ok = 0


def ok(b, t):
    global n_ok
    if b: n_ok += 1; print("    ok", t)
    else: fehler.append(t); print("FEHLER", t)


DMIN = 0.0696
# Bestand 1129a (modelle/schwabentor-1122/bestand/bauteile.json, Auszug)
BEST = [dict(familie="linie_band", fassade="f01", seite="Sued", u0=-4.3, u1=-1.925, z0=15.812, z1=16.427, ausladung=0.144, hoehe=0.615),
        dict(familie="linie_band", fassade="f00", seite="Nord", u0=3.73, u1=6.15, z0=9.173, z1=9.345, ausladung=0.102, hoehe=0.172)]
R_VB = [(-3.82, 4.58, 9.78 - 1.5, 20.46 + 0.5, "Vorbau mit Konsolen darunter (vorbauten_auto)")]     # vorbauten_auto.json 1130b f00 (wie ausschluss())


def starke(n=30):
    return [dict(z=30.0 + i, u0=-4.0, u1=4.0, punkte=5000, fotos=20, w_med=0.0, w_q25=-0.01, w_q75=0.01) for i in range(n)]


if not hasattr(L, "kanten_auswahl"):
    print("FEHLER kein Bestandsschutz in", pfad, "(kanten_auswahl fehlt: Rangfolge/Ausschluss verwerfen Bestands-Linienbauteile still - so Kette 1130b)"); sys.exit(1)

# 1. Rangfolge (Werte audit/linien_auto.json 1130b f01 z 15,82)
def k1(): return dict(z=15.82, u0=-4.3, u1=-2.05, punkte=180, fotos=26, w_med=0.1, w_q25=0.054, w_q75=0.17)
roh = starke() + [k1()]; kand, gs = L.kanten_auswahl(roh, [], "f01")
ok(roh[-1]["aus"] and roh[-1]["aus"].startswith("nicht unter den"), "ohne Bestand: f01 z 15,82 hinter 30 staerkeren verworfen (so 1130b)")
roh = starke() + [k1()]; kand, gs = L.kanten_auswahl(roh, [], "f01", BEST, [])
K = roh[-1]; ok(K in kand and not K.get("aus") and K.get("bestand_schutz"), f"mit Bestand: Kandidat, Grund im Audit ({(K.get('bestand_schutz') or {}).get('uebergangen')})")
ok("kein Urteil" in str((K.get("bestand_schutz") or {}).get("rueckprojektion")), "ohne Rueckprojektionszone: 'kein Urteil (nicht gemessen)' - Schutz greift")
L.ausladung_entscheiden(K, DMIN)
ok(K["zustand"] == "vor" and abs(K["ausladung"] - 0.1) < 1e-9, f"Ausladung aus DIESEM Lauf (Sweep-Median 0,10, nicht Bestand 0,144): {K.get('ausladung')} {K['ausladung_aus']}")
PR = L.profile_bilden([K], DMIN); B = L.bauteil_aus_profil(PR[0], 11.25, [], DMIN)
neu = [dict(familie="linie_" + B["typ"], fassade="f01", seite="Sued", u0=B["u0"], u1=B["u1"], z0=B["z0"], z1=B["z1"], ausladung=B["ausladung"], hoehe=B["z1"] - B["z0"])]
V = BW.vergleichen([BEST[0]], neu)
ok(not V["fehlt"] and len(V["passt"]) == 1, f"Waechter ordnet das gebaute {B['typ']} z {B['z0']:.2f}-{B['z1']:.2f} dem Bestandsband zu (fehlt {len(V['fehlt'])})")

# 2. Vorbau-Zone: Kante f00 z 9,30 u 2,23..6,15 (57 Fotos), Punkte synthetisch
rng = np.random.default_rng(1); n = 4000
u = rng.uniform(2.23, 6.15, n); z = 9.30 + rng.normal(0, 0.01, n); w = 0.13 + rng.normal(0, 0.03, n); ref = rng.integers(0, 57, n)
zone = (-6.02, 6.15, 0.0, 38.0)
def k2(): return dict(z=9.30, u0=2.23, u1=6.15, punkte=n, fotos=57, w_med=0.129, w_q25=0.039, w_q75=0.2, idx=np.arange(n), aus=R_VB[0][4])
roh = [k2()]; kand, gs = L.kanten_auswahl(roh, R_VB, "f00", [], [], u, z, w, ref, zone)
ok(not kand and roh[0]["aus"] == R_VB[0][4], "ohne Bestand: Kante zu 60 % in der Vorbau-Zone verworfen (so 1130b)")
roh = [k2()]; kand, gs = L.kanten_auswahl(roh, R_VB, "f00", BEST, [], u, z, w, ref, zone)
ok(len(kand) == 1 and kand[0]["u0"] >= 4.5 and kand[0]["u1"] <= 6.15 and kand[0]["u1"] - kand[0]["u0"] >= 1.0 and kand[0].get("bestand_schutz"),
   f"mit Bestand: Teil ausserhalb der Vorbau-Zone als eigene Kante u {kand[0]['u0'] if kand else '-'}..{kand[0]['u1'] if kand else '-'}")
ok(len(kand) == 1 and kand[0]["punkte"] < n and np.all(u[kand[0]["idx"]] > 4.58), "Kante nur aus den Punkten DIESES Laufs ausserhalb der Zone (Bestand ist kein Mass)")
ok("ausserhalb als eigene Kante" in roh[0]["aus"], "urspruengliche Kante: Grund nennt den Bestandsschutz")

# 3. Gegenproben
roh = starke() + [k1()]; L.kanten_auswahl(roh, [], "f01", [dict(BEST[0], z0=20.0, z1=20.6)], [])
ok(roh[-1]["aus"].startswith("nicht unter den"), "Kante ohne passendes Bestandsbauteil (anderer Ort) bleibt verworfen - keine erfundene Linie")
from pfade import temp_ordner; d = temp_ordner("bestandsschutz_")
for name, zonen in (("neu", {"band_f01_u-31_z158-164": dict(urteil="BELEGT", befunde=["erfunden"], fassade="f01", geo=dict(u0=-4.3, u1=-1.9, z0=15.8, z1=16.4))}),
                    ("alt", {"band_f01_z158-164": dict(urteil="NICHT BELEGT", n=8)})):
    p = os.path.join(d, name + ".json"); json.dump(dict(zonen=zonen), open(p, "w")); rp = BS.rueckprojektion_laden(p)
    roh = starke() + [k1()]; kand, gs = L.kanten_auswahl(roh, [], "f01", BEST, rp)
    ok(roh[-1] not in kand and "greift nicht" in roh[-1]["aus"], f"Rueckprojektion am Bestand meldet erfunden ({name}es Format) -> bleibt verworfen: {roh[-1]['aus'][:90]}")
rp = BS.rueckprojektion_laden(p); roh = starke() + [k1()]; L.kanten_auswahl(roh, [], "f01", [dict(BEST[0], familie="linie_gesims")], rp)
ok(roh[-1].get("bestand_schutz"), "Zone nur mit Namen zaehlt nur bei gleicher Art (band-Zone urteilt nicht ueber ein Gesims)")
roh = starke() + [dict(k1(), aus="nur 2 Fotos")]; kand, gs = L.kanten_auswahl(roh, [], "f01", BEST, [])
ok(roh[-1]["aus"] == "nur 2 Fotos" and roh[-1] not in kand, "harte Regel (Fotos < 3) bleibt hart")
roh = starke() + [k1()]; kand, gs = L.kanten_auswahl(roh, [], "f01", [dict(BEST[0], annahme="Ausladung uebertragen von f00")], [])
ok(roh[-1] not in kand, "Bestandsbauteil nur als ANNAHME (uebertragen) schuetzt nicht - es war hier nie Fotokante")
# Nullkontrolle (Echtlauf 1129a-Eingabe: geschuetzte Zusatzkanten formten vorhandene Profile um): Bestandsbauteil schon aus anderen Kanten gebaut -> Kante bleibt draussen
da = dict(z=16.357, u0=-4.3, u1=-1.8, punkte=9000, fotos=41, w_med=0.085, w_q25=0.021, w_q75=0.15)
roh = starke(29) + [da, k1()]; kand, gs = L.kanten_auswahl(roh, [], "f01", BEST, [])
for K_ in kand: L.ausladung_entscheiden(K_, DMIN)
k_ = roh[-1]; kand2 = L.bestand_nachwahl(kand, BEST, "f01", 11.25, [], DMIN)
ok(k_ in kand and k_ not in kand2 and "nicht noetig" in k_["aus"], f"Nullkontrolle: Bestandsband schon aus z 16,36 gebaut -> geschuetzte Kante formt nicht um ({k_.get('aus')})")
roh = starke() + [k1()]; kand, gs = L.kanten_auswahl(roh, [], "f01", BEST, [])
for K_ in kand: L.ausladung_entscheiden(K_, DMIN)
ok(roh[-1] in L.bestand_nachwahl(kand, BEST, "f01", 11.25, [], DMIN), "ohne andere Kante waere das Bestandsband verloren -> geschuetzte Kante zaehlt")

# 4. dieselbe Mechanik in schlitze_wandbild
try:
    import schlitze_wandbild as SW
    ok(SW.bestand_schutz.__doc__ and "bestandsschutz.schutz" in SW.bestand_schutz.__doc__ and SW._iou(BEST[0], BEST[0]) == BS.iou(BEST[0], BEST[0]),
       "schlitze_wandbild.bestand_schutz delegiert an tools/bestandsschutz.py (keine Kopie)")
except ImportError as e: ok(False, f"schlitze_wandbild nicht importierbar: {e}")
print(f"{n_ok} ok, {len(fehler)} Fehler" if fehler else f"ALLE {n_ok} PROBEN BESTANDEN"); sys.exit(1 if fehler else 0)
