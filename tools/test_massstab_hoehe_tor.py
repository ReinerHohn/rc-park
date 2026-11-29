#!/usr/bin/env python3
"""test_massstab_hoehe_tor.py - fester synthetischer Test fuer tools/massstab_hoehe_tor.py (MASSSTAB-TOR HOEHE + TRENNREGEL, 25.11.2026).
Synthetischer Turm 12 x 12 m, Traufe 36,9 m, Zeltdach Neigung 1,3 mit 1 m Ueberstand, DOM1 = wahres Dach, DGM1 = 100 m. Faelle:
 1  wahre Wolke -> 'belegt' rc 0.
 2  ROTE PROBE Massstab: Wolke x1,03 (isotrop, um Boden/Achse) -> 'massstab_rot' rc 3, e_traufe ~ +3 %, s_belegt = s x 1,03 (Zahl aus der Traufe, kein Mittel).
 3  ROTE PROBE Trennung: nur das Wolkendach 1 m zu breit (Waende wahr) -> 'dachform' (KEIN Massstab), rc 0.
 4  waagerechter Lageversatz 0,6 m der ganzen Wolke: Dachflaechen +-0,8 m je Seite -> dach_versatz loest t ~ (0,6, 0), e_dach ~ 0, 'belegt'.
 5  trennung() am gebauten Modell: Modelldach +1,4 m bei Wolke 'belegt' -> 'bau_dach'; bei 'massstab_rot' -> 'massstab'; ohne Wolkenbericht -> 'offen';
    5e-h (1128i): Dachstufen-Wolkenurteil 'foto' gegen Massstabprobe 'belegt' -> 'konflikt_foto_laser' (kein Bauauftrag 'Dach an den Laser').
 6  ergebnis_zeile(): Massstab rot und Hoehen-Tor rot erscheinen in der Kettenzeile; alte Berichte (vor 'seit') nicht.
 7  GPS: Traufe/Dach +3 % bei GPS-Grundriss 0 +-1 % -> 'anisotrop' im Text.
< 30 s, numpy/scipy."""
import os, sys, json, time, tempfile
import numpy as np

H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import massstab_hoehe_tor as MH

fehler = []
def pruef(b, txt):
    if not b: fehler.append(txt); print("FEHLER:", txt)

OBJ = dict(rahmen=dict(mitte_utm=[1000.0, 2000.0], xhat_utm=[1.0, 0.0], yhat_utm=[0.0, 1.0], gelaende=100.0), rahmen_wand=dict(u0=-6, u1=6, v0=-6, v1=6))
ZT, HALB, UEB, NG = 36.9, 6.0, 1.0, 1.3
WAENDE = [dict(id="w00", o=[HALB, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], u=[-HALB, HALB], z_oben=ZT, laenge=12.0),
          dict(id="w01", o=[-HALB, 0.0], d=[0.0, -1.0], n=[-1.0, 0.0], u=[-HALB, HALB], z_oben=ZT, laenge=12.0),
          dict(id="w02", o=[0.0, HALB], d=[-1.0, 0.0], n=[0.0, 1.0], u=[-HALB, HALB], z_oben=ZT, laenge=12.0),
          dict(id="w03", o=[0.0, -HALB], d=[1.0, 0.0], n=[0.0, -1.0], u=[-HALB, HALB], z_oben=ZT, laenge=12.0)]


def dach_z(x, y, breiter=0.0):
    r = np.maximum(np.abs(x), np.abs(y)); return ZT + NG * (HALB + UEB + breiter - r)


def hoehe(E, N, art):
    E, N = np.asarray(E, float), np.asarray(N, float); x, y = E - 1000.0, N - 2000.0
    if art == "dgm1": return np.full(E.shape, 100.0)
    r = np.maximum(np.abs(x), np.abs(y)); z = np.minimum(dach_z(x, y), 46.0)
    return 100.0 + np.where(r < HALB + UEB, z, 0.0)


def wolke(massstab=1.0, breiter=0.0, versatz=(0.0, 0.0), rng=None):
    rng = rng or np.random.default_rng(3); P = []
    g = rng.uniform(-30, 30, (90000, 2)); g = g[(np.hypot(*g.T) > 6) & (np.maximum(np.abs(g[:, 0]), np.abs(g[:, 1])) > HALB + UEB + 0.5)]
    P.append(np.c_[g, rng.normal(0, 0.02, len(g))])
    for w in WAENDE:                                                                              # Waende bis zur Traufe
        u = rng.uniform(-HALB, HALB, 60000); z = rng.uniform(0.2, ZT, 60000); o, d = np.array(w["o"]), np.array(w["d"])
        P.append(np.c_[o + u[:, None] * d + rng.normal(0, 0.03, (len(u), 1)) * np.array(w["n"]), z])
    q = rng.uniform(-(HALB + UEB + breiter), HALB + UEB + breiter, (120000, 2)); r = np.maximum(np.abs(q[:, 0]), np.abs(q[:, 1])); q = q[r > 2.0]
    P.append(np.c_[q, np.minimum(dach_z(q[:, 0], q[:, 1], breiter), 46.0) + rng.normal(0, 0.03, len(q))])
    s = rng.uniform(-(HALB + UEB), HALB + UEB, (40000, 2)); s = s[np.maximum(np.abs(s[:, 0]), np.abs(s[:, 1])) > HALB]   # Untersicht des Ueberstands
    P.append(np.c_[s, np.full(len(s), ZT)])
    X = np.vstack(P); X[:, :2] += np.asarray(versatz); return X * massstab


AU = dict(transformation=dict(s=0.1, gps_anker=dict(s=0.1), gps_ehrlich=dict(mass_sd_rel=0.02)))
# 1 wahr
e1 = MH.pruefen(wolke(), OBJ, AU, hoehe=hoehe, waende=WAENDE); print("1", e1["meldung"])
pruef(e1["urteil"] == "belegt" and e1["rc"] == 0, f"1 wahre Wolke: {e1['urteil']} ({e1['meldung']})")
pruef(abs(e1["e_traufe"]) < 0.006 and abs(e1["e_dach"]) < 0.006, f"1 Abweichungen ~0: Traufe {e1['e_traufe']}, Dach {e1['e_dach']}")
# 2 Massstab +3 %
e2 = MH.pruefen(wolke(massstab=1.03), OBJ, AU, hoehe=hoehe, waende=WAENDE); print("2", e2["meldung"])
pruef(e2["urteil"] == "massstab_rot" and e2["rc"] == 3, f"2 ROTE PROBE Massstab x1,03: {e2['urteil']} ({e2['meldung']})")
pruef(e2["e_traufe"] is not None and 0.022 < e2["e_traufe"] < 0.036, f"2 Traufe ~+3 %: {e2['e_traufe']}")
pruef(abs(e2.get("s_belegt", 0) / 0.1 - (1 + e2["e_traufe"])) < 1e-4, f"2 s_belegt = s x (1 + e_traufe): {e2.get('s_belegt')}")
pruef("ANISOTROP" not in e2["meldung"], "2 GPS-Band +-3,3 % deckt +3 % - kein Anisotropie-Text")
# 3 nur Dach zu breit
e3 = MH.pruefen(wolke(breiter=1.0), OBJ, AU, hoehe=hoehe, waende=WAENDE); print("3", e3["meldung"])
pruef(e3["urteil"] == "dachform" and e3["rc"] == 0, f"3 ROTE PROBE Trennung (Dach 1 m zu breit, Waende wahr): {e3['urteil']} ({e3['meldung']}) - darf KEIN Massstab sein")
# 4 Lageversatz
e4 = MH.pruefen(wolke(versatz=(0.6, 0.0)), OBJ, AU, hoehe=hoehe, waende=WAENDE); print("4", e4["meldung"], e4["dach"].get("lageversatz_m"))
lv = e4["dach"].get("lageversatz_m") or [9, 9]
pruef(abs(lv[0] - 0.6) < 0.2 and abs(lv[1]) < 0.2, f"4 Lageversatz geloest ~(0,6, 0): {lv}")
pruef(e4["urteil"] == "belegt" and abs(e4["e_dach"]) < 0.006, f"4 Versatz ist kein Massstab: {e4['urteil']} Dach {e4['e_dach']}")
# 5 Trennung am gebauten Modell
t5a = MH.trennung(1.4, 0.5, e1); t5b = MH.trennung(1.4, 0.5, e2); t5c = MH.trennung(1.4, 0.5, None); t5d = MH.trennung(0.1, 0.5, e2)
pruef(t5a["art"] == "bau_dach", f"5a Modelldach +1,4 bei Wolke 'belegt' -> bau_dach: {t5a}")
pruef(t5b["art"] == "massstab", f"5b bei Wolke 'massstab_rot' -> massstab: {t5b}")
pruef(t5c["art"] == "offen" and "KEIN Massstab" in t5c["text"], f"5c ohne Wolkenbericht -> offen: {t5c}")
pruef(t5d["art"] == "bestanden", f"5d Modelldach im Band -> bestanden: {t5d}")
# 5e ROTE PROBE (Kette 1128i, 28.11.2026): Massstabprobe 'belegt' (Wolke am Laser NACH 0,73 m Lageversatz), aber die Dachstufe selbst hat die Fotoflaeche gegen
# das DOM1-Veto gehalten, weil IHR Wolkenurteil 'foto' war (Wolke naeher an der Fotoflaeche) - die Trennung darf dann NICHT 'Dachstufe weicht ab, Wolke am Laser
# (belegt)' melden: zwei Wolkenurteile widersprechen sich -> 'konflikt_foto_laser' (Ursache klaeren, Dach nicht an den Laser schieben). Ohne Dachveto-Block wie 5a.
DV = dict(knoten=dict(angewandt=True, wolke=dict(urteil="foto", text="Wolke 22257 Punkte ... -> Wolke stuetzt das Foto", med_alt=-0.245, med_neu=0.506),
                      rahmen_versatz=dict(dz_m=1.42, rms_m=0.171, rms_ohne_m=0.98)))
t5e = MH.trennung(1.67, 0.5, e1, dach_veto=DV); t5f = MH.trennung(1.67, 0.5, e1, dach_veto=dict(knoten=dict(angewandt=True, wolke=dict(urteil="laser"))))
# 29.11.2026 (Koordinator, Stand 032940/1129b: Modell - Laser +1,25 m lief als 'konflikt_foto_laser' durch, Fotozug = Laserform + 1,14 m): ein Dach UEBER dem Laser
# (> Toleranz des Hoehen-Tors) ist ROT 'dach_ueber_laser' (Laser fuer die Hoehe erlaubt, OBERSTE REGEL), der Wolkenkonflikt steht nur noch im Text. Unter dem Laser bleibt 'konflikt'.
pruef(t5e["art"] == "dach_ueber_laser" and t5e["text"].startswith("ROT") and "1.42" in t5e["text"] and "foto" in t5e["text"], f"5e ROTE PROBE Dach +1,67 ueber dem Laser trotz Wolkenkonflikt -> dach_ueber_laser ROT: {t5e}")
pruef(MH.trennung(-1.67, 0.5, e1, dach_veto=DV)["art"] == "konflikt_foto_laser", "5i Dach UNTER dem Laser mit Wolkenkonflikt bleibt konflikt_foto_laser")
pruef(t5f["art"] == "bau_dach", f"5f Dachstufen-Wolkenurteil 'laser' (Veto haette greifen sollen) -> bau_dach wie bisher: {t5f}")
pruef(MH.trennung(1.67, 0.5, None, dach_veto=DV)["art"] == "offen", "5g ohne Massstabprobe bleibt 'offen' (Dachveto allein trennt nicht)")
with tempfile.TemporaryDirectory() as d:
    pruef(MH.dach_veto_laden(d) is None, "5h dach_veto_laden ohne audit/dach_profil.json -> None")
    json.dump(dict(flaeche_foto=dict(dom1_veto=DV)), open(os.path.join(d, "dach_profil.json"), "w"))
    pruef((MH.dach_veto_laden(d) or {}).get("knoten", {}).get("wolke", {}).get("urteil") == "foto", "5h dach_veto_laden liest flaeche_foto.dom1_veto")
# 6 Ergebniszeile
with tempfile.TemporaryDirectory() as d:
    t0 = time.time() - 5
    json.dump(e2, open(os.path.join(d, "massstab_hoehe.json"), "w")); json.dump(dict(bestanden=False, median_modell_minus_laser_m=1.43, trennung=t5b), open(os.path.join(d, "hoehe_gegen_dom1.json"), "w"))
    z = MH.ergebnis_zeile(d, seit=t0); print("6", z)
    pruef("MASSSTAB ROT" in z and "HOEHEN-TOR ROT (massstab)" in z, f"6 Kettenzeile zeigt Massstab- und Hoehen-Tor rot: {z}")
    pruef(MH.ergebnis_zeile(d, seit=time.time() + 60) == "", "6 Berichte vor 'seit' (anderer Lauf) erscheinen nicht")
    json.dump(e1, open(os.path.join(d, "massstab_hoehe.json"), "w")); json.dump(dict(bestanden=True), open(os.path.join(d, "hoehe_gegen_dom1.json"), "w"))
    pruef(MH.ergebnis_zeile(d, seit=t0) == "", "6 alles gruen -> keine Zeile")
# 7 Anisotropie gegen GPS
t_ = [dict(id=f"w{i}", z_lod2=36.9, z_ende=36.9 * 1.03) for i in range(4)]; d_ = [dict(laser=40.0, dz=1.2, neigung=1.3, gx=gx, gy=gy) for gx, gy in ((1, 0), (-1, 0), (0, 1), (0, -1)) * 3]
e7 = MH.urteil(t_, d_, 0.0, 0.0, 0.1, dict(s=0.1, sd_rel=0.006)); print("7", e7["meldung"])
pruef(e7["urteil"] == "massstab_rot" and e7.get("anisotrop") is True and "ANISOTROP" in e7["meldung"], f"7 Hoehe +3 % gegen GPS 0 +-1 % -> anisotrop: {e7['meldung']}")
print("FEHLER:" if fehler else "OK", len(fehler) or "alle Faelle bestanden")
sys.exit(1 if fehler else 0)
