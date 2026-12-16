#!/usr/bin/env python3
"""test_abweichung_wahl.py - Klickseite 'Was ist hier falsch?' + Rueckweg + Lesestufe (16.12.2026, P-N). Ohne Lauf-Dateien, ohne GPU, < 20 s.
  A Seite: Titel + meta claude:search, alle 6 Klassen + 'kann ich nicht erkennen', exportJson, Format abweichung_wahl_v1
  B Fotowahl: Fleck hinter der Kamera / halb aus dem Bild = verworfen mit Grund; groesste Abbildung zuerst
  C Rueckweg: pruefen lehnt unbekannte Klasse, fehlenden Tipp, Tipp ausserhalb, fremde seite_id ab; Sehstrahl trifft die Fleckmitte
  D Versioniert (MM83): schreiben -> stufe liest OHNE Umgebungsvariable, Arbeitsliste je Klasse; Foto mit anderem Hash -> SystemExit (laut)
  E erfunden_veto; F orientierung_pruefen erkennt Spiegelung (synthetisch), direkt = ok; G klick_buendel liest abweichung_wahl_v1; H Kettenstufe eingetragen"""
import json, os, sys, tempfile
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import abweichung_klickseite as AK, abweichung_wahl as AW, klick_buendel as KB, ecken_klickseite as KS

FEHL = []
def pruef(ok, text):
    print(("OK   " if ok else "ROT  ") + text)
    if not ok: FEHL.append(text)

K = dict(rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 10.0], f_px=1000.0, cx=500.0, cy=400.0, k1=0.0, bild=[1000, 800])
B = dict(id=7, art="fehlt_kante", seite="Nord", bauteil="wand_x", schwere=1.0, klasse="modell", mitte=[0.0, 0.0, 0.0], kasten=[[-0.5, -0.4, -0.1], [0.5, 0.4, 0.1]], fotos=["a"])

# A Seite
with tempfile.TemporaryDirectory() as td:
    paar = dict(foto="a", foto_sha256="f" * 64, kamera_sha256="k" * 64, w=40, h=30, x0=400.0, y0=330.0, skala=0.2, foto_b64="", modell_b64="")
    r = AK.seite_bauen([dict(id=7, kopf="Stelle 7", satz="x.", technik="t", paare=[paar])], os.path.join(td, "s.html"), "lauf_x")
    h = open(os.path.join(td, "s.html")).read()
    pruef("<title>" in h and 'name="claude:search"' in h, "A Seite hat <title> und meta claude:search")
    pruef(all(v[0] in h for v in AK.KLASSEN.values()) and "Kann ich nicht erkennen" in h and len(AK.KLASSEN) == 6, "A alle 6 Klassen + 'Kann ich nicht erkennen' als Tasten")
    pruef("window.exportJson" in h and AK.FORMAT in h and r["seite_id"] in h, "A Export abweichung_wahl_v1 + seite_id + exportJson (klick_buendel)")
    pruef(set(AK.KLASSEN) | {AK.UNKLAR} == set(AW.KLASSEN) and set(AK.KLICK_NOETIG) == set(AW.KLICK_NOETIG), "A Seite und Leser nutzen dieselben Klassen")

# B Fotowahl
hinten = dict(K, t=[0.0, 0.0, -5.0]); rand = dict(K, cx=-300.0)
g, weg = AK.fotos_waehlen(B, [dict(name="hinten", K=hinten), dict(name="rand", K=rand), dict(name="fern", K=dict(K, t=[0, 0, 20.0])), dict(name="nah", K=K)], 1)
pruef([x["name"] for x in g] == ["nah"], f"B groesste Abbildung zuerst ({[x['name'] for x in g]})")
pruef({w[0] for w in weg} == {"hinten", "rand"}, f"B verworfen mit Grund: {weg}")
g2, _ = AK.fotos_waehlen(B, [dict(name="fern", K=dict(K, t=[0, 0, 20.0])), dict(name="nah", K=K)], 2)
pruef(len(g2) == 2, "B --n_fotos 2 liefert zwei Fotos")

# C Rueckweg
M = dict(seiten=[dict(seite_id="s1")], stl_sha1="x", flecken={"7": dict(art="fehlt_kante", seite="Nord", bauteil="wand_x", mitte=[0, 0, 0], kasten=B["kasten"],
         fotos=[dict(name="a", K=K, foto_sha256="f" * 64, kamera_sha256=None, x0=400.0, y0=330.0, skala=0.2, w=40, h=30)])})
E = dict(format=AW.FORMAT, seite_id="s1", lauf="l", zeit="z", wahlen=[dict(fleck=7, klasse="erfunden", foto="a", pixel=[500.0, 400.0], foto_sha256="f" * 64)], offen=[])
pruef(AW.pruefen(E, M) == [], "C gueltiger Export ohne Fehler")
for name, aend in (("Klasse unbekannt", dict(klasse="kaputt")), ("ohne Tipp", dict(pixel=None)), ("Tipp ausserhalb", dict(pixel=[10.0, 10.0])), ("Foto-Hash anders", dict(foto_sha256="0" * 64))):
    E2 = dict(E, wahlen=[dict(E["wahlen"][0], **aend)]); pruef(len(AW.pruefen(E2, M)) == 1, f"C abgelehnt: {name}")
pruef(AW.pruefen(dict(E, seite_id="fremd"), M) != [], "C fremde seite_id abgelehnt")
pruef(AW.pruefen(dict(E, wahlen=[dict(fleck=7, klasse="ok")]), M) == [], "C 'Modell ok' ohne Tipp erlaubt")
D, f = AW.aus_export(E, M)
pruef(not f and np.linalg.norm(np.array(D["wahlen"][0]["punkt_fleck_tiefe"])) < 1e-3, f"C Sehstrahl des Tipps trifft die Fleckmitte ({D['wahlen'][0].get('punkt_fleck_tiefe')})")
D2, _ = AW.aus_export(dict(E, wahlen=[dict(fleck=7, klasse="ok")]), M, alt=D)
pruef([w["klasse"] for w in D2["wahlen"]] == ["ok"], "C neue Wahl am selben Ort ersetzt die alte")

# D versioniert + Stufe
with tempfile.TemporaryDirectory() as td:
    od = os.path.join(td, "modelle", "obj"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(td, "fotos"))
    fp = os.path.join(td, "fotos", "a.jpg"); cv2.imwrite(fp, np.zeros((8, 8, 3), np.uint8))
    json.dump(dict(kamera=dict(K, bild_datei=fp)), open(os.path.join(od, "messprotokoll", "K-a.json"), "w"))
    json.dump(dict(fotos_dir="fotos"), open(os.path.join(od, "objekt.json"), "w"))
    E3 = dict(E, wahlen=[dict(E["wahlen"][0], foto_sha256=AK._sha(fp))]); M3 = json.loads(json.dumps(M)); M3["flecken"]["7"]["fotos"][0]["foto_sha256"] = AK._sha(fp)
    D3, f3 = AW.aus_export(E3, M3); p = AW.schreiben(D3, od, log=lambda *a: None)
    pruef(p == os.path.join(od, "wahlen", "abweichung_wahl.json"), "D Datei liegt versioniert unter modelle/<obj>/wahlen/")
    os.environ.pop(AW.SCHALTER, None); aus = os.path.join(od, "audit", "abweichung_wahl.json")
    rc = AW.stufe(os.path.join(od, "objekt.json"), aus, log=lambda *a: None); A = json.load(open(aus))
    pruef(rc == 0 and A["arbeitsliste"][0]["auftrag"] == "nicht_bauen" and A["herkunft"] == "versioniert", f"D Stufe liest ohne Umgebungsvariable, erfunden -> nicht_bauen (rc {rc})")
    cv2.imwrite(fp, np.full((8, 8, 3), 200, np.uint8))
    try: AW.stufe(os.path.join(od, "objekt.json"), aus, log=lambda *a: None); pruef(False, "D anderes Foto muss laut abgelehnt werden")
    except SystemExit as x: pruef("ABGELEHNT" in str(x), "D Foto mit anderem Hash -> SystemExit (nie still)")
    pruef(AW.stufe(os.path.join(td, "fehlt", "objekt.json"), None, log=lambda *a: None) == 3, "D keine Wahl -> rc 3")
    # G klick_buendel
    Bd = dict(format=KB.FORMAT, teile=[dict(titel="Abweichung", export=E3)])
    g_, f_ = KB.lesen(Bd, dict(punkte={}, _abweichung=[M3]), od, neu=True, log=lambda *a: None)
    pruef(not f_ and g_ == [os.path.join(od, "wahlen", "abweichung_wahl.json")], f"G klick_buendel liest abweichung_wahl_v1 ({f_})")
    pruef(AW.pruefen(dict(E3, seite_id="s1"), M3) == [] and len(AW.arbeitsliste(json.load(open(g_[0])))) == 1, "G Buendel-Datei = 1 Wahl")

# E Veto
pruef(len(AW.erfunden_veto(D, [0.1, 0.1, 0.0])) == 1 and not AW.erfunden_veto(D, [3, 0, 0]), "E erfunden_veto im Fleck-Kasten ja, ausserhalb nein")

# F Orientierung
foto = np.zeros((100, 100), np.uint8); cv2.line(foto, (20, 20), (20, 80), 1, 1); cv2.line(foto, (20, 80), (50, 80), 1, 1); cv2.line(foto, (20, 20), (35, 30), 1, 1)
modell_direkt = foto.astype(bool); modell_lr = cv2.flip(foto, 1).astype(bool); maske = np.ones((100, 100), bool)
r1 = AW.orientierung_pruefen(foto.astype(bool), modell_direkt, maske); r2 = AW.orientierung_pruefen(foto.astype(bool), modell_lr, maske)
pruef(r1["urteil"] == "ok", f"F direkt = ok ({r1['treffer']})"); pruef(r2["urteil"] == "gespiegelt" and r2["beste"] == "links_rechts", f"F gespiegeltes Modell erkannt ({r2['treffer']})")
pruef(AW.orientierung_pruefen(foto.astype(bool), np.zeros((100, 100), bool), maske)["urteil"] == "unbestimmt", "F ohne Modellkanten = unbestimmt")

# H Kette
pruef("bauplan_abweichung_wahl" in open(os.path.join(HIER, "gesamtkette.py")).read(), "H Lesestufe bauplan_abweichung_wahl in tools/gesamtkette.py")

print(f"TEST ABWEICHUNG-WAHL: {len(FEHL)} rot")
sys.exit(1 if FEHL else 0)
