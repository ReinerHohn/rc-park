#!/usr/bin/env python3
"""test_restkarte_vergleich.py - Finder-Luecke KET147 (09.12.2026): Rueckschritt, den die Schwellen-Flecken-Summe nicht sieht, wird ueber die stetige
Restkarte (tools/abweichungsfinder.py 'restkarte') gepaart je Zelle verortet (tools/restkarte_vergleich.py). Attrappen, ohne GPU/Finderlauf, < 2 s.
Prueft: (1) Klasse: gleiche Flecken-Summe, Restkarte an einer Stelle schlechter -> Fleck dort; (2) verteilte Zunahme unter jeder Einzelzelle -> Kastensumme
findet sie; (3) mehrere Orte in EINEM Lauf (Dach, Wand, Fuss) -> je ein Fleck an der richtigen Stelle; (4) Nullkontrolle gleich -> 0 Flecken; (5) Rauschen
unter dem Band -> 0 Flecken; (6) Besserung -> kein Rueckschritt, 'besser'; (7) Fotosatz ungepaart / Restkarte fehlt -> KEIN URTEIL laut; (8) Band aus
Nullpaar; (9) Finder: restkarte_beitrag summiert je Zelle, n_fotos je Foto einmal, Rahmenversatz abgezogen; (10) Quelltext ohne Objektwerte."""
import os, sys, json, re, inspect
for _k in ("RCPARK_JOB", "RCPARK_RAM_MB", "RCPARK_GPU_MB", "JOB_RAM_MB", "JOB_GPU_MB"): os.environ.pop(_k, None)   # hermetisch: Buchung des umgebenden Jobs gehoert nicht zum Test (16.12.)
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import restkarte_vergleich as RV
F = 0


def pruef(ok, t):
    global F
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F += 1


VOX = 0.8
rng = np.random.default_rng(7)


def lauf(zellen, fotos=("a", "b", "c", "d"), befunde=None, hash_="h"):
    """zellen: {(i,j,k): gesamt_m2} -> abweichungen.json-dict mit Restkarte (Anteile fehlt/zuviel/umriss 50/30/20)."""
    Z = [[i, j, k, round(0.5 * v, 6), 10.0, round(0.3 * v, 6), 10.0, round(0.2 * v, 6), 20] for (i, j, k), v in sorted(zellen.items())]
    return dict(restkarte=dict(vox_m=VOX, spalten=["i", "j", "k", "fehlt_m2", "fehlt_len_m", "zuviel_m2", "zuviel_len_m", "umriss_m2", "n_fotos"], zellen=Z),
                rest_je_foto={f: dict(rest_m=0.3, kam_hash=hash_) for f in fotos}, befunde=befunde or [])


# Grundkoerper: Turm 10 x 10 Zellen Grundriss, 40 Zellen hoch, nur Huelle traegt Beitraege (wie Kanten auf der Oberflaeche)
basis = {}
for i in range(10):
    for j in range(10):
        for k in range(40):
            if i in (0, 9) or j in (0, 9) or k == 39: basis[(i, j, k)] = float(rng.uniform(0.5, 1.5))
band = dict(zelle_m2=2.0, fleck_m2=2.0, summe_m2=5.0)


def mit(delta):
    z = dict(basis)
    for k, v in delta.items(): z[k] = z.get(k, 0.0) + v
    return z


# (1) KLASSE: Flecken-Summe gleich (Befundliste identisch), Restkarte am Dach schlechter
fl_befunde = [dict(art="versetzt", schwere=0.95, mitte=[-7.5, 10.0, 35.7])]
dach = {(i, j, 39): 1.2 for i in range(2, 5) for j in range(3, 6)}          # 9 Zellen x 1,2 m2
A = lauf(basis, befunde=fl_befunde); N = lauf(mit(dach), befunde=fl_befunde)
r = RV.vergleich(A, N, band)
s_alt = sum(b["schwere"] for b in A["befunde"]); s_neu = sum(b["schwere"] for b in N["befunde"])
pruef(s_alt == s_neu, f"Attrappe der Klasse: Flecken-Summe unveraendert ({s_alt} -> {s_neu}) - der alte Finder saehe nichts")
pruef(len(r["flecken"]) == 1 and r["urteil"] == "schlechter", f"Restkarte meldet den Dach-Rueckschritt als EINEN Fleck ({len(r['flecken'])}, {r['urteil']})")
if r["flecken"]:
    f0 = r["flecken"][0]; erw = np.array([3.5, 4.5, 39.5]) * VOX
    pruef(np.linalg.norm(np.array(f0["mitte"]) - erw) < VOX and abs(f0["delta_m2"] - 10.8) < 1e-6 and f0["schwere"] > 0,
          f"Fleck am Ort (mitte {f0['mitte']} ~ {erw.round(2).tolist()}), Delta {f0['delta_m2']} = 10,8 m2, Schwere {f0['schwere']}")

# (2) VERTEILT: jede Zelle nur +0,3 m2 (< Zellband 2,0), aber 5 x 5 Feld zusammenhaengend -> Kastensumme 2,7 > 2,0
verteilt = {(0, j, k): 0.3 for j in range(2, 7) for k in range(10, 15)}
r2 = RV.vergleich(lauf(basis), lauf(mit(verteilt)), band)
pruef(len(r2["flecken"]) == 1 and abs(r2["flecken"][0]["delta_m2"] - 7.5) < 1e-6,
      f"verteilte Verschlechterung unter jeder Einzelzelle wird als Fleck gefunden ({[f['delta_m2'] for f in r2['flecken']]}, erwartet 7,5)")

# (3) VIELE ORTE in einem Lauf: Dach, Ostwand mittig, Fuss Westwand
orte = {"Dach": {(i, 5, 39): 3.0 for i in range(3, 6)}, "Ost": {(9, j, 20): 3.0 for j in range(4, 7)}, "Fuss": {(0, j, 1): 3.0 for j in range(1, 4)}}
alle = {}
for d in orte.values(): alle.update(d)
r3 = RV.vergleich(lauf(basis), lauf(mit(alle)), band)
gef = sorted(int(f["mitte"][2] // VOX) for f in r3["flecken"])
pruef(len(r3["flecken"]) == 3 and gef == [1, 20, 39], f"drei Orte -> drei Flecken an Dach/Wand/Fuss (z-Zellen {gef})")

# (4) NULLKONTROLLE: gleiche Restkarte -> 0 Flecken, Urteil gleich
r4 = RV.vergleich(lauf(basis), lauf(basis), band)
pruef(r4["flecken"] == [] and r4["urteil"] == "gleich", f"Nullkontrolle: 0 Flecken, Urteil {r4['urteil']}")

# (5) RAUSCHEN unter dem Band (je Zelle +-0,05, Kastensumme <= 27 x 0,05 = 1,35 < 2,0)
rausch = {k: float(rng.uniform(-0.05, 0.05)) for k in basis}
r5 = RV.vergleich(lauf(basis), lauf(mit(rausch)), band)
pruef(r5["flecken"] == [], f"Rauschen unter dem Band: 0 Flecken ({len(r5['flecken'])}), Urteil {r5['urteil']}")

# (6) BESSERUNG: Dach weniger Abweichung -> kein Rueckschritt, besser-Fleck
r6 = RV.vergleich(lauf(mit(dach)), lauf(basis), band)
pruef(r6["flecken"] == [] and len(r6["besser"]) == 1 and r6["urteil"] == "besser", f"Besserung: 0 Rueckschritt, {len(r6['besser'])} besser, Urteil {r6['urteil']}")

# (7) KEIN URTEIL laut: Fotosatz ungepaart (Foto weg = Restkarte kleiner = Scheinfortschritt), Restkarte fehlt
r7 = RV.vergleich(lauf(basis), lauf(basis, fotos=("a", "b")), band)
pruef(r7["urteil"] is None and "Fotosatz" in r7["text"], f"ungepaarter Fotosatz -> KEIN URTEIL ({r7['text'][:70]})")
r7b = RV.vergleich(dict(rest_je_foto=lauf(basis)["rest_je_foto"]), lauf(basis), band)
pruef(r7b["flecken"] == [] and "NICHT VERORTET" in r7b["text"] and "Restkarte fehlt" in r7b["text"] and r7b["urteil"] == "gleich",
      f"Bezug ohne Restkarte (alter Finder) -> nur Foto-Urteil, laut NICHT VERORTET ({r7b['text'][:90]})")
r7c = RV.vergleich(dict(rest_je_foto={}), lauf(basis), band)
pruef(r7c["urteil"] is None, f"Bezug ohne Fotos -> KEIN URTEIL ({r7c['text'][:60]})")
# (7d) VERTEILTER Rueckschritt ohne oertliche Haeufung (Lot-Klasse): 40 Fotos je +0,01 m Restwert, Restkarte gleich -> Foto-Vergleich 'schlechter';
#      Gegenprobe: 40 Fotos +-0,01 abwechselnd (Rauschen) -> gleich
fo = tuple(f"f{i:02d}" for i in range(40))
la = lauf(basis, fotos=fo); lb = lauf(basis, fotos=fo); lc = lauf(basis, fotos=fo)
for i, f in enumerate(fo): lb["rest_je_foto"][f]["rest_m"] = 0.31; lc["rest_je_foto"][f]["rest_m"] = 0.3 + (0.01 if i % 2 else -0.01)
r7d = RV.vergleich(la, lb, dict(band, rest_m=0.05)); r7e = RV.vergleich(la, lc, dict(band, rest_m=0.05))
pruef(r7d["urteil"] == "schlechter" and r7d["foto"]["schlechter"] == 40 and r7d["flecken"] == [] and r7e["urteil"] == "gleich",
      f"verteilter Rueckschritt je Foto -> schlechter ({r7d['foto']['text']}); Rauschen +-0,01 -> {r7e['urteil']}")
r7c = RV.vergleich(lauf(basis), lauf(mit(dach), hash_="anders"), band)
pruef(r7c["flecken"] and any("KAMERAS GEWECHSELT" in h for h in r7c["hinweis"]), "Kamerawechsel (Lot/Rahmen) wird laut vermerkt, Urteil bleibt (jeder Lauf gegen eigene Kameras)")
r7d = RV.vergleich(lauf(basis), lauf(mit(dach)), {})
pruef(any("OHNE RAUSCHBAND" in h for h in r7d["hinweis"]) or r7d["flecken"], "ohne Rauschband: laut vermerkt, nie still")

# (8) BAND aus Nullpaar: max |Kastensumme| x Faktor; danach ist das Nullpaar selbst ruhig, der Dach-Rueckschritt nicht
bd = RV.band_messen([(lauf(basis), lauf(mit(rausch)))])
r8a = RV.vergleich(lauf(basis), lauf(mit(rausch)), bd); r8b = RV.vergleich(lauf(basis), lauf(mit(dach)), bd)
pruef(bd["zelle_m2"] > 0 and r8a["flecken"] == [] and len(r8b["flecken"]) == 1, f"Band aus Nullpaar ({bd['zelle_m2']} m2): Nullpaar ruhig, Dach rot")

# (9) FINDER: restkarte_beitrag (Laufzeit-Test der echten Funktion)
try:
    import abweichungsfinder as AF
    AF.RESTKARTE.clear(); AF.REST_VERSATZ[:] = (10.0, 0.0, 0.0)
    ber = set()
    P = np.array([[10.1, 0.1, 0.1], [10.2, 0.2, 0.2], [11.0, 0.1, 0.1], [np.nan, 0, 0]], np.float32)
    AF.restkarte_beitrag(P, np.array([1.0, 2.0, 4.0, 9.0]), 0, laenge_m=np.array([0.1, 0.1, 0.1, 0.1]), beruehrt=ber)
    AF.restkarte_beitrag(P[:1], np.array([0.5]), 4, beruehrt=ber)
    for key in ber: AF.RESTKARTE[key][5] += 1
    z0 = AF.RESTKARTE.get((0, 0, 0)); z1 = AF.RESTKARTE.get((1, 0, 0))
    pruef(z0 is not None and abs(z0[0] - 3.0) < 1e-9 and abs(z0[1] - 0.2) < 1e-9 and abs(z0[4] - 0.5) < 1e-9 and z0[5] == 1 and z1 is not None and abs(z1[0] - 4.0) < 1e-9
          and len(AF.RESTKARTE) == 2, f"Finder restkarte_beitrag: Rahmenversatz abgezogen, je Zelle summiert (Laenge in Folgespalte), NaN verworfen, n_fotos 1 je Foto ({AF.RESTKARTE})")
    out = AF.restkarte_ausgabe(); va, Z, _ = RV.lade(dict(restkarte=out))
    pruef(va == AF.REST_VOX_M and abs(out["summe"]["fehlt_m2"] - 7.0) < 1e-9 and abs(out["mittel_m"]["fehlt"] - 7.0 / 0.3) < 1e-3 and (0, 0, 0) in Z,
          f"Finder-Ausgabe (Summen, mittlere Abweichung) liest restkarte_vergleich ({out['summe']}, {out['mittel_m']})")
    # INTENSIV: gleiche mittlere Abweichung, nur mehr Kantenpixel -> kein Rueckschritt; gleiche Pixel, groessere Abweichung -> Rueckschritt
    a_ = np.array([3.0, 1.0, 10.0, 2.0, 10.0, 0.0, 5]); n1 = np.array([6.0, 2.0, 20.0, 4.0, 20.0, 0.0, 5]); n2 = np.array([4.5, 2.5, 10.0, 2.0, 10.0, 0.0, 5])
    pruef(abs(RV.zell_delta(a_, n1)) < 1e-9 and abs(RV.zell_delta(a_, n2) - 1.5) < 1e-9, "zell_delta intensiv: doppelte Kantenlaenge bei gleicher Abweichung = 0, groessere Abweichung = +1,5")
    AF.RESTKARTE.clear(); AF.REST_VERSATZ[:] = 0
except (ImportError, AttributeError) as ex:
    pruef(False, f"abweichungsfinder ohne Restkarte ({ex!r})")

# (9b) KETTE: kurzkette gibt dem Finder den Bezug (bestand/finder_bezug.json), sonst laute Zeile 'RESTKARTE OHNE BEZUG'
import tempfile, hashlib
import kurzkette as KK
import pfade; d_ = pfade.temp_ordner(prefix="rk_kk_"); zi = "obj-x"; repo = os.path.join(d_, "repo"); aus_ = os.path.join(d_, "aus"); os.makedirs(aus_)
os.makedirs(os.path.join(repo, "modelle", zi, "bestand")); stl = os.path.join(d_, "x.stl"); open(stl, "wb").write(b"s"); sha = hashlib.sha1(b"s").hexdigest()[:16]
json.dump(dict(kamera_liste=["a"]), open(os.path.join(repo, "modelle", zi, KK.FINDER_FOTOSATZ), "w"))
cx = dict(ziel=zi, repo=repo, R=repo, aus=aus_, stl=stl, P={}, env={})
def _lauf(rk_v):
    def f(cmd, a):
        os.makedirs(os.path.join(a, "liste"), exist_ok=True)
        json.dump(dict(stl_sha1=sha, befunde=[], restkarte=dict(zellen=[[0, 0, 0, 1, 0, 0, 1, 1]]), restkarte_vergleich=rk_v), open(os.path.join(a, "liste", "abweichungen.json"), "w")); return 0
    return f
_, i0 = KK.finder_liste(cx, trocken=True)
r1, i1 = KK.finder_liste(cx, lauf_fn=_lauf(None))
bz = os.path.join(repo, "modelle", zi, KK.FINDER_BEZUG); json.dump(lauf(basis), open(bz, "w"))
_, i2 = KK.finder_liste(cx, trocken=True)
r3, i3 = KK.finder_liste(cx, lauf_fn=_lauf(dict(urteil="schlechter", text="Restkarte 1 -> 2 m2; 1 Rueckschritt-Flecken; Urteil schlechter")))
r4, i4 = KK.finder_liste(cx, lauf_fn=_lauf(dict(urteil="gleich", text="Urteil gleich")))
pruef("--bezug" not in i0["cmd"] and "RESTKARTE OHNE BEZUG" in i1["zeile"] and i2["cmd"][i2["cmd"].index("--bezug") + 1] == bz and "Urteil schlechter" in i3["zeile"]
      and "RUECKSCHRITT" in i3["zeile"] and "RUECKSCHRITT" not in i4["zeile"],
      "Kurzkette: ohne Bezugsdatei laute Zeile 'RESTKARTE OHNE BEZUG', mit Bezug --bezug im Finderaufruf, Urteil schlechter -> greppbare Zeile RUECKSCHRITT, gleich -> keine")
import shutil; shutil.rmtree(d_, ignore_errors=True)

# (11) WER177 (11.12.2026, Nord-Torbogen-Fix +2,72): Zelle mit 1 Foto (bzw. 1 Standpunkt) wird nie Befund, sondern laut 'rest_unbelegt' (Schwere 0)
def lauf_n(zellen, n_fotos, n_sp=None, **kw):
    """wie lauf(), aber n_fotos/n_standpunkte je Zelle ({(i,j,k): n}, Rest 20)."""
    L = lauf(zellen, **kw); rk = L["restkarte"]
    if n_sp is not None: rk["spalten"] = rk["spalten"] + ["n_standpunkte"]
    for z in rk["zellen"]:
        k_ = tuple(z[:3]); z[8] = n_fotos.get(k_, 20)
        if n_sp is not None: z.append(n_sp.get(k_, z[8]))
    return L
ein = (5, 5, 20)                                                                       # neue Zelle (im Bezug leer), 1 Foto, grosses Delta
A11 = lauf_n(basis, {}); N11 = lauf_n(mit({ein: 7.4}), {ein: 1})
r11 = RV.vergleich(A11, N11, band)
pruef(r11["flecken"] == [] and len(r11["unbelegt_flecken"]) == 1 and r11["unbelegt_flecken"][0]["schwere"] == 0.0
      and r11["unbelegt_flecken"][0]["schwere_roh"] > 2 and r11["unbelegt"]["zellen"] >= 1 and "unbelegt" in r11["text"],
      f"Zelle mit 1 Foto: kein rest_rueckschritt ({len(r11['flecken'])}), laut rest_unbelegt Schwere 0 (roh {r11['unbelegt_flecken'][0]['schwere_roh'] if r11.get('unbelegt_flecken') else None}); {r11.get('unbelegt', {}).get('text')}")
# Saatzelle mit 1 Foto, Delta aus belegten Nachbarn je unter dem Zellband: die Nachbarn tragen ohne die Saat keinen Fleck (WER177 genau so: Saat 0,13 m2, Nachbarn 1,9-3,5)
nach = {(5, 5, 20): 0.13, (4, 5, 20): 1.0, (6, 5, 20): 1.0}   # Kastensumme nur an der Saat > Band (2,13)
N11b = lauf_n(mit(nach), {(5, 5, 20): 1}); r11b = RV.vergleich(A11, N11b, band)
pruef(r11b["flecken"] == [], f"Saatzelle 1 Foto + Nachbarn unter dem Band: kein Rueckschritt-Fleck ({[(f['mitte'], f['n_fotos'], f['schwere']) for f in r11b['flecken']]})")
# STANDPUNKTE: 5 Fotos, aber alle von EINEM Standpunkt (Serienbild) = unbelegt; 5 Fotos von 3 Standpunkten = Befund
N11c = lauf_n(mit({ein: 7.4}), {ein: 5}, {ein: 1}); N11d = lauf_n(mit({ein: 7.4}), {ein: 5}, {ein: 3})
r11c = RV.vergleich(A11, N11c, band); r11d = RV.vergleich(A11, N11d, band)
pruef(r11c["flecken"] == [] and len(r11c["unbelegt_flecken"]) == 1 and len(r11d["flecken"]) == 1 and r11d["flecken"][0]["n_standpunkte"] == 3,
      f"Serienbild (5 Fotos, 1 Standpunkt) unbelegt; 3 Standpunkte -> Befund ({len(r11c['flecken'])}/{len(r11d['flecken'])})")
# echter Fleck (Dach, 20 Fotos) bleibt unveraendert gemeldet, auch neben einer unbelegten Zelle
r11e = RV.vergleich(A11, lauf_n(mit({**dach, ein: 7.4}), {ein: 1}), band)
pruef(len(r11e["flecken"]) == 1 and abs(r11e["flecken"][0]["delta_m2"] - 10.8) < 1e-6, f"Dach-Rueckschritt (20 Fotos) bleibt ({[f['delta_m2'] for f in r11e['flecken']]})")
try:
    import abweichungsfinder as AF
    AF.RK_C.clear(); AF.RK_C.update({1: np.array([0.0, 0, 0]), 2: np.array([1.0, 0, 0]), 3: np.array([5.0, 0, 0]), 4: np.array([5.5, 0.5, 0])})
    n_sp = AF.restkarte_standpunkte({1, 2, 3, 4}); n_sp2 = AF.restkarte_standpunkte({1, 9})
    pruef(n_sp == 2 and n_sp2 == 2, f"Finder: Standpunkte je Zelle (Zentren < {AF.ORT_STANDPUNKT_M} m = einer): {n_sp} (erw. 2), Foto ohne Zentrum eigener {n_sp2}")
    AF.RESTKARTE.clear(); AF.RK_FOTOS.clear(); AF.RESTKARTE[(0, 0, 0)] = [1.0, 1.0, 0, 0, 0, 4]; AF.RK_FOTOS[(0, 0, 0)] = {1, 2, 3, 4}
    o_ = AF.restkarte_ausgabe(); _, Z_, _ = RV.lade(dict(restkarte=o_))
    pruef(o_["spalten"][-1] == "n_standpunkte" and Z_[(0, 0, 0)][7] == 2 and Z_[(0, 0, 0)][6] == 4, f"Restkarte-Spalte n_standpunkte gelesen ({o_['zellen']})")
    AF.RESTKARTE.clear(); AF.RK_FOTOS.clear(); AF.RK_C.clear()
except (ImportError, AttributeError) as ex:
    pruef(False, f"abweichungsfinder ohne Standpunkte je Restkarten-Zelle ({ex!r})")

# (10) QUELLTEXT: keine Objektwerte (Koordinaten, Lauf-/Objektnamen) in den Urteilsfunktionen
src = "".join(inspect.getsource(f) for f in (RV.vergleich, RV.flecken, RV.delta_karte, RV.band_messen, RV.zell_delta, RV.foto_vergleich))
src = "\n".join(l.split("#")[0] for l in src.splitlines())
src = re.sub(r'"""[\s\S]*?"""', "", src)
pruef(not re.search(r"schwabentor|kurz_2026|\b\d+\.\d{2,}\b", src, re.I), "Urteilsfunktionen ohne Objekt-/Laufliterale oder Messwerte")

print("FEHLER gesamt:", F)
sys.exit(1 if F else 0)
