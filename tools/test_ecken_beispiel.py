#!/usr/bin/env python3
"""Test Beispiel/Schema/Taste "nicht erkennbar"/Kantenpruefung der Klickseite (14.12.2026, Plan G1; synthetisch, < 15 s; braucht cv2 -> tools/py).
B1 jede Ecken-Art hat ein SVG-Schema (Daten tools/ecken_beschreibung.json, Feld schema), Schrift >= 16, Breite <= 340; jede Ecke nennt Art und Beispiel (Beispielbild < 400 px breit ODER Hinweis "noch kein Beispiel").
B2 Seite zeigt Schema (VOR dem Foto-Beispiel) und Beispiel direkt unter der Beschreibung; Taste "Ecke nicht erkennbar" und Export keine_wahl + Grund nicht_erkennbar stehen in der Seite.
B3 ecken_wahl_lesen / ecken_wahl_zusammen nehmen keine_wahl (Grund nicht_erkennbar) an: Ecke bleibt ungewaehlt, kein Fehler, im Protokoll sichtbar.
B4 Kantenpruefung (tools/ecken_kantenpruefung.py) trennt eine synthetische Dachkante von einer Wandflaeche (Staerke + Richtungskohaerenz im 25-px-Fenster).
Verwandt: tools/ecken_klickseite.py, tools/ecken_beschreibung.json, tools/ecken_kantenpruefung.py, tools/ecken_wahl_lesen.py, tools/ecken_wahl_zusammen.py, Doku/projekt/pipeline/ecken_klickseite_1214/regel_beispiel.md"""
import sys, os, re, json, io, contextlib
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import pfade, ecken_klickseite as KS, ecken_wahl_lesen as WL, ecken_wahl_zusammen as WZ

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

# B1
B = json.load(open(KS.BESCHREIBUNG)); arten = {e.get("art") for e in B["ecken"].values()}; sch = B.get("schemata") or {}
pruefe(arten >= {"traufe", "first"} and all(a in sch for a in arten), f"B1 jede Ecken-Art {sorted(arten)} hat ein Schema in 'schemata'")
for a, s in sch.items():
    gr = [float(x) for x in re.findall(r"font-size[:=]\"?\s*([0-9.]+)", s)]
    pruefe(s.lstrip().startswith("<svg") and gr and min(gr) >= 16, f"B1 Schema {a}: SVG, Schrift >= 16 (min {min(gr) if gr else None})")
    pruefe("antippen" in s and "#d00" in s.lower(), f"B1 Schema {a}: roter Punkt + Beschriftung 'antippen'")
    pruefe("nicht:" in s, f"B1 Schema {a}: Verwechslung(en) grau markiert ('nicht: ...')")
    m = re.search(r"max-width:\s*(\d+)", s); pruefe(bool(m) and int(m.group(1)) <= 340, f"B1 Schema {a}: Breite <= 340 px (einspaltig < 360)")
for n, e in B["ecken"].items():
    pruefe(e.get("schema") == e.get("art") and e.get("schema") in sch, f"B1 Ecke {n}: Feld schema = Ecken-Art {e.get('art')}")
    bs = e.get("beispiel") or {}
    if bs.get("bild"):
        im = cv2.imread(os.path.join(HIER, bs["bild"]))
        pruefe(im is not None and im.shape[1] < 400 and bs.get("art") == e["art"] and bool(bs.get("ecke")), f"B1 Ecke {n}: Beispielbild {bs['bild']} < 400 px breit, Art + Beispieleckenname")
    else:
        pruefe(bs.get("hinweis") == "noch kein Beispiel" and bs.get("art") == e["art"], f"B1 Ecke {n}: 'noch kein Beispiel' (kein belegtes Beispiel)")

# B2
bl, bb = KS.beschreibung_lesen("L"), KS.beschreibung_lesen("B")
pruefe("<svg" in bl.get("schema_svg", "") and bool(bl.get("beispiel", {}).get("b64")), "B2 beschreibung_lesen liefert Schema + eingebettetes Beispiel (L, Traufe)")
pruefe("<svg" in bb.get("schema_svg", "") and not bb.get("beispiel", {}).get("b64") and bb["beispiel"]["hinweis"] == "noch kein Beispiel", "B2 First B: Schema, kein Bild, Hinweis")
src = open(os.path.join(HIER, "ecken_klickseite.py"), encoding="utf-8").read()
pruefe("Ecke nicht erkennbar" in src and "nicht_erkennbar" in src and "keine_wahl_gruende" in src, "B2 Taste 'Ecke nicht erkennbar' + Export keine_wahl_gruende nicht_erkennbar im Seitenquelltext")
ab = src.find("function aufbau"); i1, i2, i3 = src.find("schema_svg", ab), src.find("beispiel", ab), src.find("e.uebersicht", ab)
pruefe(0 < i1 < i2 < i3, "B2 Reihenfolge in der Seite: Beschreibung, Schema, Beispiel, Uebersicht")
tmp = pfade.temp_ordner("beispiel_test_")
K = dict(rvec=[0, 0, 0], t=[0, 0, 5], f_px=1500.0, cx=1000, cy=750, k1=0.0, bild=[2000, 1500])
fotos = []
for n in range(2):
    p = os.path.join(tmp, f"f{n}.jpg"); cv2.imwrite(p, (np.random.RandomState(n).rand(1500, 2000, 3) * 255).astype(np.uint8)); fotos.append(dict(name=f"f{n}", K=K, pfad=p, kamera_sha256="k" * 64))
for nm, bes in (("L", bl), ("B", bb)):
    ecke = dict(name=nm, beschreibung=bes, kandidaten=[dict(punkt=[0, 0, 0], stimmen=3), dict(punkt=[0.3, 0, 0], stimmen=2)], fotos=fotos)
    ps = os.path.join(tmp, nm + ".html"); r = KS.seite_bauen([ecke], ps)
    be = r["daten"]["ecken"][0]["beschreibung"]; html = open(ps, encoding="utf-8").read()
    pruefe("<svg" in html and "schema_svg" in html and (nm == "B" or bool(be["beispiel"].get("b64"))) and "Ecke nicht erkennbar" in html, f"B2 gebaute Seite {nm}: Schema {'+ Beispielbild ' if nm == 'L' else ''}+ Taste im HTML")

# B3
exp = dict(format=KS.EXPORT_FORMAT, kamera_bezug="s", seite_id="x", wahlen=[], keine_wahl=["L"], keine_wahl_gruende={"L": "nicht_erkennbar"}, verworfen_fotos=[])
ep = os.path.join(tmp, "e.json"); json.dump(exp, open(ep, "w")); aus = os.path.join(tmp, "g.json"); buf = io.StringIO()
with contextlib.redirect_stdout(buf): rc = WL.main([ep, "--aus", aus])
J = json.load(open(aus)) if os.path.exists(aus) else {}
pruefe(rc == 0 and J.get("ecken") == {} and J.get("keine_wahl") == ["L"] and J.get("keine_wahl_gruende") == {"L": "nicht_erkennbar"} and "nicht_erkennbar" in buf.getvalue(), "B3 Lesen: rc 0, Ecke L ungewaehlt, Grund durchgereicht und im Protokoll")
bad = dict(exp, keine_wahl_gruende={"L": 5}); json.dump(bad, open(ep, "w"))
with contextlib.redirect_stdout(io.StringIO()): rc2 = WL.main([ep, "--aus", aus + "2"])
pruefe(rc2 == 2, "B3 Lesen: kaputter Grund -> rc 2")
d, meld = WZ.zusammen([exp], ["e.json"])
pruefe(d["keine_wahl"] == ["L"] and d.get("keine_wahl_gruende") == {"L": "nicht_erkennbar"} and any("nicht_erkennbar" in m for m in meld), "B3 Zusammenfuehren: Ecke ungewaehlt, Grund + Meldung")

# B4
import ecken_kantenpruefung as KP
rng = np.random.RandomState(1); wand = (140 + rng.randn(400, 400) * 3).astype(np.float32); kante = wand.copy()
yy, xx = np.mgrid[0:400, 0:400]; kante[yy > 0.5 * xx + 120] -= 70            # schraege Dachkante: hell/dunkel
kante = cv2.GaussianBlur(kante, (0, 0), 1.2); wand = cv2.GaussianBlur(wand, (0, 0), 1.2)
mk = KP.kantenmass(kante, 200, 220); mw = KP.kantenmass(wand, 200, 220)
pruefe(KP.ist_kante(mk) and not KP.ist_kante(mw), f"B4 Kante ja (Staerke {mk['staerke']:.1f}, Kohaerenz {mk['kohaerenz']:.2f}), Wandflaeche nein (Staerke {mw['staerke']:.1f}, Kohaerenz {mw['kohaerenz']:.2f})")
tex = cv2.GaussianBlur((rng.rand(400, 400) * 60 + 100).astype(np.float32), (0, 0), 2.5); pw = [KP.ist_kante(KP.kantenmass(tex, int(x), int(y))) for x, y in rng.randint(40, 360, (60, 2))]
pruefe(np.mean(pw) <= 0.10, f"B4 Zufallstextur (Putz) hoechstens 10 % ja ({np.mean(pw)*100:.0f} %)")
print("FEHLER:", len(FEHLER)); sys.exit(1 if FEHLER else 0)
