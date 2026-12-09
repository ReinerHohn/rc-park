#!/usr/bin/env python3
"""test_messflaeche_koerper.py - Messflaeche (Wandbild) und Koerper (Bau) muessen dieselbe Tiefe haben (TOR123/TOR102-Rest, 08.12.2026).

Befund TOR123 (Lauf main1207c, West f03): Fenster z 17,8 F1 0,358 -> 0,208, oberes Fenster u +0,95 z 34,31 'fehlt' gegenueber Bestand; ALLE f03-Fenster
lagen hoeher als in main1206d (+0,04 bei z 11, +0,09 bei z 18, +0,15 bei z 23, +0,27/+0,34 bei z 34-35). Ursache-KLASSE: die Messflaeche des Wandbilds
bekam seit ABW106 einen ANZUG w(z) = -0,096 - 0,00592 (z - 17,65) (Korrektur 'messflaeche_anzug', von main1206d um 22:28 geschrieben, erst ab main1207c
gelesen), der Koerper bleibt lotrecht bei w ~ 0 (bauteile.NUR_MESSFLAECHE). Wandbild-Leser (nischen_fenster, schlitze_wandbild, ortsteine, loch_gewaende,
oeffnung_bauart ...) setzen (u, z) des Wandbilds unveraendert auf den Koerper -> Hoehenversatz dz = dw * tan(Blickhoehe) des Bezugsfotos. Beleg: die
1207c-Hoehen ueber den Bezugsstrahl (IMG_20261123_153436, tan 0,5-1,8) auf w = 0 zurueckgerechnet ergeben die 1206d-Hoehen auf 0,6-7 cm.
Regel: der Anzug gilt fuer die Messflaeche nur, wenn er ueber die GANZE Wandhoehe hoechstens ANZUG_KOERPER_MAX_M neben der Koerperwand (Wandversatz)
liegt - vorher nur bei z_ref gegen 0,15 m geprueft.

  A ROTE PROBE echter f03-Anzug (main1207c) gegen lotrechten Koerper w 0: wird verworfen, laut, mit Abweichung oben.
  B Physik: Bezugsstrahl mit tan 1,8 -> der abgelehnte Anzug verschiebt z 34 um > Druckmass; ein angenommener Anzug (<= Grenze) um <= halbes Druckmass.
  C kleiner Anzug (f02-artig, Hub 2 cm, auf dem Wandversatz) bleibt angenommen; RCPARK_MESSFLAECHE_ANZUG=aus wie bisher.
  D KET144 (09.12.): ANDERE Waende mit echten Modi (tools/testdaten/messflaeche_anzug_1209.json): f00/f01 Gerade -> Anzug bleibt; f03 Stufe -> verworfen.
  E Generalisierung: 12 Geraden + 12 Stufen (Vorzeichen, Hub, Stufenlage, Rauschen) - F ohne Modi bisherige Regel, laut - G keine Fassaden-Literale.
CPU, < 10 s. Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_messflaeche_koerper.py"""
import os, sys, json, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import fassade_ortho as FO
fehler = []


def pruef(ok, text):
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: fehler.append(text)


O = [-1.5459415024223213, 21.216985409295155]; D = [-0.9991775400966542, -0.04054927084916809]; N = [-0.04054927084916809, 0.9991775400966542]
F03 = dict(id="f03", o=O, d=D, n=N, u=[-5.095, 6.672], z=[-0.028, 36.421])
MA_F03 = dict(id="ma_f03", ebene="f03_wand", art="messflaeche_anzug", fassade="f03", o=O, d=D, n=N, w_a=-0.096, c_z=-0.00592, z_ref=17.65, angenommen=True)


def objekt_mit(korr, d):
    od = os.path.join(d, "obj"); os.makedirs(os.path.join(od, "audit"), exist_ok=True); ob = os.path.join(od, "objekt.json"); json.dump({}, open(ob, "w"))
    json.dump(dict(korrekturen=korr), open(os.path.join(od, "audit", "schleife_korrekturen.json"), "w")); return ob


grenze = getattr(FO, "ANZUG_KOERPER_MAX_M", None)
pruef(grenze is not None and 0 < grenze <= 0.05, f"Grenze ANZUG_KOERPER_MAX_M vorhanden ({grenze})")
grenze = grenze or 0.02

with tempfile.TemporaryDirectory() as d:
    # ---------- A echter f03-Anzug gegen den lotrechten Koerper (Wandversatz 0,0 = LoD2-Ebene, wie fassaden.json main1207c)
    ob = objekt_mit([MA_F03], d)
    az, h = FO.messflaeche_anzug(ob, dict(F03), 0.0)
    pruef(az is None, f"ROTE PROBE f03 main1207c: Anzug -5,9 mm/m (w oben -0,21 m) neben lotrechtem Koerper verworfen (war: angenommen {az})")
    pruef(h.startswith("Anzug") and "verworfen" in h and "Koerper" in h, f"laut, Grund nennt Koerper: '{h[:150]}'")

    # ---------- B Physik des Hoehenversatzes (Bezugsfoto f03: Kamera 18,6 m vor der Wand, Augenhoehe 1,66 m -> tan 1,8 bei z 35)
    def dz_bezug(w_mess, z_true, wC=18.61, zC=1.66):
        """Merkmal liegt auf dem Koerper (w 0, z_true); das Wandbild bildet es auf der Messflaeche w_mess(z) ab -> z im Wandbild (Fixpunkt) minus z_true."""
        z = z_true
        for _ in range(30): z = zC + (z_true - zC) * (wC - w_mess(z)) / wC
        return z - z_true
    druck = 0.8e-3 * 87
    w_echt = lambda z: MA_F03["w_a"] + MA_F03["c_z"] * (z - MA_F03["z_ref"])
    dz_alt = dz_bezug(w_echt, 34.0)
    pruef(dz_alt > druck, f"Anzug f03 verschiebt z 34 im Wandbild um {dz_alt:+.3f} m (> Druckmass {druck:.3f}; gemessen 1207c +0,27..+0,34)")
    dz_neu = dz_bezug(lambda z: -grenze, 34.0)
    pruef(abs(dz_neu) <= druck / 2 + 1e-9, f"an der Grenze ({grenze} m) hoechstens halbes Druckmass: {dz_neu:+.3f} m")

    # ---------- C kleiner Anzug auf dem Wandversatz bleibt; Schalter aus wie bisher
    klein = dict(MA_F03, id="ma_fk", w_a=-0.446, c_z=-0.0006, z_ref=16.64)
    ob2 = objekt_mit([klein], os.path.join(d, "k"))
    az2, h2 = FO.messflaeche_anzug(ob2, dict(F03), -0.446)
    pruef(az2 is not None and abs(az2["c_z"] + 0.0006) < 1e-9, f"kleiner Anzug (Hub 2 cm) auf dem Wandversatz bleibt angenommen ({h2 or az2['quelle']})")
    os.environ["RCPARK_MESSFLAECHE_ANZUG"] = "aus"
    az3, h3 = FO.messflaeche_anzug(ob2, dict(F03), -0.446); os.environ.pop("RCPARK_MESSFLAECHE_ANZUG")
    pruef(az3 is None and "aus" in h3, "RCPARK_MESSFLAECHE_ANZUG=aus wie bisher")

    # ---------- D KET144 (09.12.2026): ANDERE Waende. Die TOR123-Grenze schaltete auch f00 (Ost/Nord, x 3,7) und f01 (x -7,9) lotrecht, deren Hoehenband-Modi
    # eine GERADE beschreiben (gleichmaessige Neigung, kein Ruecksprung). Dort registrieren sich die Einzelfotos nur auf der geneigten Flaeche: Parallaxe-/kappa-Leser
    # verloren Fenstertiefe f00 (Rueckwand 0,22 -> ANNAHME 0,15 fuer ALLE Oeffnungen) und Gesims f00 -> Bestenliste A/B/C/Sued-Dach rot (Bisektion kurz_20261209_011134).
    # Echte Modi aus dem Lauf: f00/f01 Gerade passt (Anzug bleibt), f03 Stufe bei z ~20-28 erklaert die Modi signifikant besser (Anzug weg wie TOR123).
    echt = json.load(open(os.path.join(HIER, "testdaten", "messflaeche_anzug_1209.json")))["korrekturen"]
    K_ = {K["fassade"]: K for K in echt}
    versatz_lauf = dict(f00=-0.405, f01=-0.243, f02=-0.447, f03=0.0)        # fassaden.json messflaeche.versatz desselben Laufs
    zlauf = dict(f00=[-0.0, 36.86], f01=[-0.0, 37.0], f02=[-0.0, 37.0], f03=[-0.028, 36.421])
    obe = objekt_mit(echt, os.path.join(d, "echt"))
    for fid, soll in (("f00", True), ("f01", True), ("f03", False)):
        Fx = dict(id=fid, o=K_[fid]["o"], n=K_[fid]["n"], d=K_[fid]["d"], z=zlauf[fid])
        az_, h_ = FO.messflaeche_anzug(obe, Fx, versatz_lauf[fid])
        dev_ = max(abs(K_[fid]["w_a"] + K_[fid]["c_z"] * (z_ - K_[fid]["z_ref"]) - versatz_lauf[fid]) for z_ in zlauf[fid])
        if soll: pruef(az_ is not None, f"KET144 {fid}: Modi liegen auf einer Geraden (Neigung, dev {dev_:.2f} m > Grenze) -> Anzug bleibt ({h_[:140] or 'angenommen'})")
        else: pruef(az_ is None and "Stufe" in h_, f"KET144 {fid}: Modi zeigen einen Ruecksprung -> Anzug verworfen wie TOR123, laut mit 'Stufe' ('{h_[:160]}')")

    # ---------- E Generalisierung (synthetisch, viele Varianten): Gerade + Rauschen bleibt, Stufe + Rauschen faellt; Vorzeichen/Hub/Lage der Stufe variiert
    rng = np.random.default_rng(7); n_ok = n_st = 0; varianten = 0
    for c_z in (-0.008, -0.005, 0.005, 0.008):
        for seed in range(3):
            r_ = np.random.default_rng(100 + seed); zb = np.sort(r_.uniform(0.5, 36.5, 70))
            for art in ("gerade", "stufe"):
                if art == "gerade": wb = -0.3 + c_z * (zb - 18) + r_.normal(0, 0.03, zb.size)
                else: zs = r_.uniform(14, 26); wb = np.where(zb < zs, -0.05, -0.05 + c_z * 30) + r_.normal(0, 0.03, zb.size)
                c = np.polyfit(zb, wb, 1)
                Ks = dict(MA_F03, id=f"ma_syn_{art}", w_a=float(np.polyval(c, 18.0)), c_z=float(c[0]), z_ref=18.0, beleg=dict(modi=[[float(a), float(b)] for a, b in zip(zb, wb)]))
                ob_s = objekt_mit([Ks], os.path.join(d, f"s{varianten}")); varianten += 1
                az_s, h_s = FO.messflaeche_anzug(ob_s, dict(F03, z=[0.0, 37.0]), float(np.polyval(c, 18.0)) + 0.01)   # Koerper bei z_ref (+1 cm), oben/unten > Grenze daneben
                if art == "gerade": n_ok += az_s is not None
                else: n_st += az_s is None
    pruef(n_ok == 12, f"Generalisierung: Gerade + Rauschen (4 Neigungen x 3 Zufallssaetze) bleibt: {n_ok}/12")
    pruef(n_st == 12, f"Generalisierung: Stufe + Rauschen (Hub 0,15-0,24 m, Lage z 14-26) faellt: {n_st}/12")

    # ---------- F Gegenprobe: ohne Hoehenband-Modi kein Urteil ueber die Form -> bisherige TOR123-Regel (lotrecht, laut 'nicht pruefbar')
    pruef(az is None and "Modi" in h, f"ohne Modi (A, f03 ohne beleg): bisherige Regel, Grund nennt fehlende Modi ('{h[:160]}')")
    # ---------- G Quelltext: keine Fassaden-IDs/Hoehen-Literale in der Entscheidung
    import inspect, re
    src = re.sub(r"#.*", "", inspect.getsource(FO.anzug_ist_stufe)) if hasattr(FO, "anzug_ist_stufe") else ""
    pruef(bool(src) and not re.search(r"['\"]f0\d['\"]|ma_f0", src), "anzug_ist_stufe vorhanden, ohne Fassaden-Literale")

print("FEHLER: " + str(len(fehler)) if fehler else "ALLE OK")
sys.exit(1 if fehler else 0)
