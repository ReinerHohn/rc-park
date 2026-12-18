#!/usr/bin/env python3
"""test_abweichung_wahl.py - Klickseite 'Was ist hier falsch?' + Rueckweg + Lesestufe (16.12.2026, P-N). Ohne Lauf-Dateien, ohne GPU, < 20 s.
  A Seite: Titel + meta claude:search, alle 6 Klassen + 'kann ich nicht erkennen', exportJson, Format abweichung_wahl_v1
  B Fotowahl: Fleck hinter der Kamera / halb aus dem Bild = verworfen mit Grund; groesste Abbildung zuerst
  C Rueckweg: pruefen lehnt unbekannte Klasse, fehlenden Tipp, Tipp ausserhalb, fremde seite_id ab; Sehstrahl trifft die Fleckmitte
  D Versioniert (MM83): schreiben -> stufe liest OHNE Umgebungsvariable, Arbeitsliste je Klasse; Foto mit anderem Hash -> SystemExit (laut)
  E erfunden_veto; F orientierung_pruefen erkennt Spiegelung (synthetisch), direkt = ok; G klick_buendel liest abweichung_wahl_v1; H Kettenstufe eingetragen
  I v1-Probeexport (kurz_20261216_004625, tools/testdaten) bleibt lesbar, Hashes = Manifest, versionierte Schwabentor-Wahl = genau die v1-Daten
  J v2: mehrere Klassen je Stelle (je Klasse eigener Tipp), ausschliessende Klassen, 'paar_passt_nicht' = Finder-Befund ohne Modellauftrag, Notiz = Beilage
  K export_0748 (16.12.): Stelle ohne Tipp -> nur diese Stelle 'abgelehnt' (laut, offen, Notiz bleibt), Rest uebernommen, rc RC_TEILWEISE; Seite meldet ohne_tipp"""
import json, math, os, sys, tempfile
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
    pruef(all(v[0] in h for v in AK.KLASSEN.values()) and "Kann ich nicht erkennen" in h and len(AK.KLASSEN) == 7 and "Bildpaar passt nicht" in h, "A alle 7 Klassen (mit 'Bildpaar passt nicht') + 'Kann ich nicht erkennen' als Tasten")
    pruef("mehrere fehler: einfach mehrmals tippen" in h.lower() and 'class="notiz"' in h and "notizen" in h, "A Anleitung 'mehrere Fehler: mehrmals tippen', Notizfeld, Export mit notizen")
    pruef(set(AK.EXKLUSIV) == set(AW.EXKLUSIV) and set(AK.FARBE) == set(AK.KLICK_NOETIG) and len(set(AK.FARBE.values())) == len(AK.FARBE), "A je Fehlerklasse eigene Kreuzfarbe, gleiche ausschliessende Klassen in Seite und Leser")
    pruef("window.exportJson" in h and AK.FORMAT in h and r["seite_id"] in h, "A Export abweichung_wahl_v1 + seite_id + exportJson (klick_buendel)")
    pruef(set(AK.KLASSEN) | {AK.UNKLAR} == set(AW.KLASSEN) and set(AK.KLICK_NOETIG) == set(AW.KLICK_NOETIG), "A Seite und Leser nutzen dieselben Klassen")

# B Fotowahl
hinten = dict(K, t=[0.0, 0.0, -5.0]); rand = dict(K, cx=-300.0)
g, weg = AK.anzeige_fotos(B, [dict(name="hinten", K=hinten), dict(name="rand", K=rand), dict(name="fern", K=dict(K, t=[0, 0, 20.0])), dict(name="nah", K=K)], 1)
pruef([x["name"] for x in g] == ["nah"], f"B groesste Abbildung zuerst ({[x['name'] for x in g]})")
pruef({w[0] for w in weg} == {"hinten", "rand"}, f"B verworfen mit Grund: {weg}")
g2, _ = AK.anzeige_fotos(B, [dict(name="fern", K=dict(K, t=[0, 0, 20.0])), dict(name="nah", K=K)], 2)
pruef(len(g2) == 2, "B --n_fotos 2 liefert zwei Fotos")

# C Rueckweg
M = dict(seiten=[dict(seite_id="s1")], stl_sha1="x", flecken={"7": dict(art="fehlt_kante", seite="Nord", bauteil="wand_x", mitte=[0, 0, 0], kasten=B["kasten"],
         fotos=[dict(name="a", K=K, foto_sha256="f" * 64, kamera_sha256=None, x0=400.0, y0=330.0, skala=0.2, w=40, h=30)])})
E = dict(format=AW.FORMAT, seite_id="s1", lauf="l", zeit="z", wahlen=[dict(fleck=7, klasse="erfunden", foto="a", pixel=[500.0, 400.0], foto_sha256="f" * 64)], offen=[])
pruef(AW.pruefen(E, M) == [], "C gueltiger Export ohne Fehler")
for name, aend in (("Klasse unbekannt", dict(klasse="kaputt")), ("Tipp ausserhalb", dict(pixel=[10.0, 10.0])), ("Foto-Hash anders", dict(foto_sha256="0" * 64))):
    E2 = dict(E, wahlen=[dict(E["wahlen"][0], **aend)]); pruef(len(AW.pruefen(E2, M)) == 1, f"C abgelehnt: {name}")
# F0 (16.12., Stelle 6): Fehlerklasse OHNE Tipp wird nicht mehr zurueckgewiesen, sondern an die Fleckmitte gebunden (ANNAHME, nur Ort, nie Gestalt)
Eo = dict(E, wahlen=[dict(fleck=7, klasse="fehlt", foto=None, pixel=None, foto_sha256=None)])
pruef(AW.pruefen(Eo, M) == [], f"C Klasse ohne Tipp ist kein Ablehnungsgrund mehr ({AW.pruefen(Eo, M)})")
Do, fo_ = AW.aus_export(Eo, M, log=lambda *a: None)
wo = (Do or {}).get("wahlen") or [{}]
pruef(not fo_ and not (Do or {}).get("abgelehnt") and wo[0].get("klasse") == "fehlt" and wo[0].get("ort") == "fleckmitte" and wo[0].get("mitte") == [0, 0, 0]
      and "ANNAHME" in str(wo[0].get("ort_annahme")) and not wo[0].get("pixel") and not wo[0].get("strahl") and (Do or {}).get("offen") == [],
      f"C ohne Tipp -> Wahl behalten mit ort=fleckmitte (ANNAHME), ohne Pixel/Strahl, Stelle nicht offen ({wo[0]})")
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

# I v1-Probeexport
TD = os.path.join(HIER, "testdaten"); E1 = json.load(open(os.path.join(TD, "abweichung_wahl_v1_export_0734.json"))); M1 = json.load(open(os.path.join(TD, "abweichung_manifest_kurz1216_s1.json")))
pruef(E1["format"] == "abweichung_wahl_v1" and AW.pruefen(E1, M1) == [], f"I v1-Probeexport ohne Fehler gelesen ({AW.pruefen(E1, M1)})")
D1, f1 = AW.aus_export(E1, M1)
pruef(not f1 and len(D1["wahlen"]) == 6 and D1["offen"] == [1, 4] and D1["format"] == AW.FORMAT and D1["quelle"]["export_format"] == "abweichung_wahl_v1", "I v1 -> 6 Wahlen, offen [1, 4], als v2 geschrieben mit export_format v1")
pruef(all(w["foto_sha256"] == next(x["foto_sha256"] for x in M1["flecken"][str(w["fleck"])]["fotos"] if x["name"] == w["foto"]) for w in D1["wahlen"] if w.get("foto")), "I Foto-Hashes = Manifest")
E1b = json.loads(json.dumps(E1)); E1b["wahlen"][0]["foto_sha256"] = "0" * 64
pruef(any("Hash" in x for x in AW.pruefen(E1b, M1)), "I v1 mit falschem Foto-Hash abgelehnt")
pruef(not D1["notizen"] and all(w["befund_fuer"] == ("finder" if w["klasse"] == "ok" else "modell") for w in D1["wahlen"]), "I v1 erfindet nichts dazu (keine Notizen, Klassen unveraendert)")
SW = os.path.join(os.path.dirname(HIER), "modelle", "schwabentor-1122", "wahlen", "abweichung_wahl.json")
if os.path.exists(SW):
    # 18.12. (P0-C Zusammenfuehrung): seit 16.12. stehen auch Zonen-Stellen (fleck 'zone:...', str) und spaetere Exporte in der Datei -> Schluessel als str
    # sortieren (TypeError str < int), Vergleich nur ueber die Fleck-Stellen von 0748+0805; 'offen' gilt fuer den Leser-Stand R5n, nicht die fortgeschriebene Datei.
    S = json.load(open(SW)); kern = lambda W: sorted((str(w["fleck"]), w["klasse"], w.get("foto"), tuple(w.get("pixel") or ()), w.get("foto_sha256")) for w in W)
    S_fleck = [w for w in S["wahlen"] if w.get("stelle_art", "fleck") != "zone"]
    E8s = json.load(open(os.path.join(TD, "abweichung_wahl_v2_export_0748.json"))); E5s = json.load(open(os.path.join(TD, "abweichung_wahl_v2_export_0805.json")))
    A5s = json.load(open(os.path.join(TD, "abweichung_wahl_stand_vor_0805.json"))); gut8 = [w for w in E8s["wahlen"] if w["fleck"] not in (6, 8)]
    pruef(kern(A5s["wahlen"]) == kern(gut8), "I Stand vor 0805 = genau die gueltigen Wahlen aus export_0748")
    R5, _ = AW.aus_export(E5s, M1, alt=A5s, log=lambda *a: None)
    R8n, _ = AW.aus_export(E8s, M1, log=lambda *a: None); R5n, _ = AW.aus_export(E5s, M1, alt=R8n, log=lambda *a: None)
    pruef(kern(S_fleck) == kern(R5n["wahlen"]) and R5n["offen"] == [] and not S.get("abgelehnt") and sorted(S.get("notizen") or {}) == ["1", "2", "5", "6", "7", "8"]
          and sorted(w["klasse"] for w in S["wahlen"] if w["fleck"] == 6) == ["fehlt", "form"] and any(w.get("ort") == "fleckmitte" for w in S["wahlen"] if w["fleck"] == 6),
          "I versionierte Schwabentor-Wahl = 0748 + 0805 durch den heutigen Leser (F0: offen [], nichts abgelehnt, Stelle 6 fehlt@fleckmitte + form, 6 Notizen)")
else: pruef(False, f"I {SW} fehlt (Probe-Export nicht uebernommen)")

# J v2 Mehrfachwahl / Bildpaar / Notiz
w_f = dict(fleck=7, klasse="fehlt", foto="a", pixel=[495.0, 398.0], foto_sha256="f" * 64); w_g = dict(fleck=7, klasse="gespiegelt", foto="a", pixel=[505.0, 402.0], foto_sha256="f" * 64)
E2 = dict(format=AW.FORMAT, seite_id="s1", lauf="l", zeit="z", wahlen=[w_f, w_g], offen=[], notizen={"7": "Aufsatz steht verkehrt, Zinne links fehlt"})
pruef(AW.pruefen(E2, M) == [], f"J zwei Fehlerklassen an einer Stelle erlaubt ({AW.pruefen(E2, M)})")
D2v, _ = AW.aus_export(E2, M)
pruef(sorted(w["klasse"] for w in D2v["wahlen"]) == ["fehlt", "gespiegelt"] and D2v["wahlen"][0]["pixel"] != D2v["wahlen"][1]["pixel"] and all(w.get("strahl") for w in D2v["wahlen"]), "J je Klasse eigene Wahl mit eigenem Tipp und Sehstrahl")
A2 = AW.arbeitsliste(D2v)
pruef(sorted(x["auftrag"] for x in A2) == ["bauen_aus_fotokanten", "orientierung_pruefen"] and all(x.get("notiz") == E2["notizen"]["7"] and x["notiz_ist"].startswith("Beilage") for x in A2), "J Arbeitsliste: zwei Auftraege, Notiz beigelegt (nie Gestalt)")
pruef(not any(k in json.dumps(A2) for k in ("vertices", "faces", "masse")), "J Notiz erzeugt keine Geometrie-Felder")
for name, W_ in (("ok + fehlt", [w_f, dict(fleck=7, klasse="ok")]), ("paar_passt_nicht + fehlt", [w_f, dict(fleck=7, klasse="paar_passt_nicht")]), ("Klasse doppelt", [w_f, w_f])):
    pruef(AW.pruefen(dict(E2, wahlen=W_), M) != [], f"J abgelehnt: {name}")
pruef(AW.pruefen(dict(E2, format="abweichung_wahl_v1", notizen={}), M) != [], "J v1 mit zwei Klassen an einer Stelle abgelehnt")
pruef(AW.pruefen(dict(E2, notizen={"99": "x"}), M) != [], "J Notiz zu unbekanntem Fleck abgelehnt")
Ep = dict(E2, wahlen=[dict(fleck=7, klasse="paar_passt_nicht")], notizen={})
Dp, fp_ = AW.aus_export(Ep, M); Ap = AW.arbeitsliste(Dp)
pruef(not fp_ and Ap[0]["auftrag"] == "finder_paar_pruefen" and Ap[0]["befund_fuer"] == "finder" and "KEIN Modellfehler" in Ap[0]["weg"], "J 'Bildpaar passt nicht' ohne Tipp -> Finder-Befund (Paarung pruefen), kein Modellauftrag")
with tempfile.TemporaryDirectory() as td:
    od = os.path.join(td, "modelle", "obj"); os.makedirs(od); json.dump(dict(fotos_dir="fotos"), open(os.path.join(od, "objekt.json"), "w"))
    AW.schreiben(dict(Dp, wahlen=Dp["wahlen"] + [dict(D2v["wahlen"][0], fleck=8, mitte=[5, 0, 0], foto=None)]), od, log=lambda *a: None)
    aus = os.path.join(od, "audit", "a.json"); AW.stufe(os.path.join(od, "objekt.json"), aus, log=lambda *a: None); S2 = json.load(open(aus))
    pruef([x["auftrag"] for x in S2["finder_befunde"]] == ["finder_paar_pruefen"] and [x["auftrag"] for x in S2["arbeitsliste"]] == ["bauen_aus_fotokanten"], "J Stufe trennt Finder-Befunde von der Modell-Arbeitsliste")
D3v, _ = AW.aus_export(dict(E2, wahlen=[dict(fleck=7, klasse="ok")], notizen={"7": "doch alles gut"}), M, alt=D2v)
pruef([w["klasse"] for w in D3v["wahlen"]] == ["ok"] and D3v["notizen"]["7"]["text"] == "doch alles gut", "J neue Wahl am selben Ort ersetzt beide alten Klassen und die Notiz")

# K export_0748 (16.12.): ein Fehler darf NICHT alle Wahlen verwerfen; F0 (16.12.): Fehlerklasse ohne Tipp -> Wahl an der Fleckmitte (ANNAHME, nur Ort)
E8 = json.load(open(os.path.join(TD, "abweichung_wahl_v2_export_0748.json"))); still = lambda *a: None; LOG = []
D8, f8 = AW.aus_export(E8, M1, log=LOG.append)
pruef(D8 is not None and not f8, f"K export_0748: gueltige Wahlen werden uebernommen statt Totalabbruch ({f8[:2]})")
if D8:
    kk = lambda W: sorted((w["fleck"], w["klasse"]) for w in W)
    pruef(kk(D8["wahlen"]) == [(1, "ok"), (2, "gespiegelt"), (3, "fehlt"), (3, "gespiegelt"), (4, "lage"), (5, "ok"), (6, "fehlt"), (7, "fehlt"), (8, "fehlt")], f"K 9 Wahlen uebernommen (1,2,3x2,4,5,6,7,8): {kk(D8['wahlen'])}")
    fm = {w["fleck"]: w for w in D8["wahlen"] if w.get("ort") == "fleckmitte"}
    pruef(sorted(fm) == [6, 8] and all(w["mitte"] == M1["flecken"][str(k)]["mitte"] and "ANNAHME" in w["ort_annahme"] and not w.get("pixel") and not w.get("strahl") for k, w in fm.items()),
          f"K Stellen 6, 8 ohne Tipp -> ort=fleckmitte (Mitte aus dem Fleck, ANNAHME, keine Pixel) ({sorted(fm)})")
    pruef(not D8.get("abgelehnt") and not ({6, 8} & set(D8["offen"])), "K nichts abgelehnt, 6 und 8 nicht offen")
    pruef(sorted(D8["notizen"]) == ["1", "2", "5", "6", "7", "8"] and D8["notizen"]["8"]["text"] == E8["notizen"]["8"], "K alle 6 Notizen behalten (auch 6, 8)")
    pruef(any("ORT=FLECKMITTE Fleck 6" in z for z in LOG) and any("9 Wahlen uebernommen, 0 Stellen zurueckgewiesen" in z for z in LOG), f"K laute Meldung ort=fleckmitte ({[z for z in LOG if 'uebernommen' in z]})")
    with tempfile.TemporaryDirectory() as td:
        od = os.path.join(td, "modelle", "obj"); os.makedirs(od); json.dump(dict(fotos_dir="fotos"), open(os.path.join(od, "objekt.json"), "w"))
        AW.schreiben(dict(D8, wahlen=[dict(w, foto=None) for w in D8["wahlen"]]), od, log=still); aus = os.path.join(od, "audit", "a.json"); L2 = []
        AW.stufe(os.path.join(od, "objekt.json"), aus, log=L2.append); S8 = json.load(open(aus))
        pruef(not S8["notizen_ohne_klasse"] and not S8["abgelehnt"] and any(x["fleck"] == 6 and x.get("ort") == "fleckmitte" for x in S8["arbeitsliste"]), "K Stufe: 6 und 8 in der Arbeitsliste mit ort=fleckmitte, nichts abgelehnt")
        ex = os.path.join(td, "e.json"); mf = os.path.join(td, "m.json"); json.dump(E8, open(ex, "w")); json.dump(M1, open(mf, "w")); od2 = os.path.join(td, "o2")
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()): rc8 = AW.main(["lesen", ex, "--manifest", mf, "--od", od2])
        pruef(rc8 == 0 and os.path.exists(os.path.join(od2, "wahlen", "abweichung_wahl.json")), f"K lesen: geschrieben, rc {rc8} = 0 (ohne Tipp ist keine Ablehnung mehr)")
        E8x = json.loads(json.dumps(E8)); w0 = next(w for w in E8x["wahlen"] if w.get("pixel")); w0["pixel"] = [1.0, 1.0]
        json.dump(E8x, open(ex, "w"))
        with contextlib.redirect_stdout(io.StringIO()): rcx = AW.main(["lesen", ex, "--manifest", mf, "--od", os.path.join(td, "o4")])
        pruef(rcx == AW.RC_TEILWEISE, f"K Tipp ausserhalb weiter einzeln zurueckgewiesen (rc {rcx} = RC_TEILWEISE)")
        json.dump(dict(E8, seite_id="fremd"), open(ex, "w"))
        with contextlib.redirect_stdout(io.StringIO()): rcf = AW.main(["lesen", ex, "--manifest", mf, "--od", os.path.join(td, "o3")])
        pruef(rcf == 2 and not os.path.exists(os.path.join(td, "o3", "wahlen")), "K globaler Fehler (fremde seite_id) -> rc 2, nichts geschrieben")
    fo6 = M1["flecken"]["6"]["fotos"][0]; px6 = [fo6["x0"] + fo6["w"] / fo6["skala"] / 2, fo6["y0"] + fo6["h"] / fo6["skala"] / 2]
    E9 = dict(E8, zeit="spaeter", wahlen=[dict(fleck=6, klasse="fehlt", foto=fo6["name"], pixel=px6, foto_sha256=fo6["foto_sha256"])], notizen={}, offen=[])
    D9, _ = AW.aus_export(E9, M1, alt=D8, log=still)
    w6 = [w for w in D9["wahlen"] if w["fleck"] == 6]
    pruef(len(w6) == 1 and w6[0].get("pixel") and w6[0].get("ort") != "fleckmitte", "K spaeter nachgetippte Stelle 6 ersetzt die Fleckmitte-Wahl durch den Tipp")
    D10, _ = AW.aus_export(E8, M1, alt=D1, log=still)
    pruef(all(w.get("ort") == "fleckmitte" and not w.get("pixel") for w in D10["wahlen"] if w["fleck"] in (6, 8)) and len([w for w in D10["wahlen"] if w["fleck"] in (6, 8)]) == 2,
          "K ueber v1-Stand gelegt: alte v1-Pixel an 6, 8 werden NICHT weiterverwendet (neue Wahl an der Fleckmitte ersetzt sie)")
Dot, _ = AW.aus_export(dict(E, wahlen=[], ohne_tipp=[dict(fleck=7, klassen=["fehlt"])]), M, log=lambda *a: None)
pruef([(w["klasse"], w.get("ort")) for w in Dot["wahlen"]] == [("fehlt", "fleckmitte")], f"K Export-Feld ohne_tipp der Seite -> Wahl an der Fleckmitte statt Ablehnung ({[(w['klasse'], w.get('ort')) for w in Dot['wahlen']]})")
with tempfile.TemporaryDirectory() as td:
    AK.seite_bauen([dict(id=7, kopf="Stelle 7", satz="x.", technik="t", paare=[paar])], os.path.join(td, "s.html"), "lauf_x"); h = open(os.path.join(td, "s.html")).read()
    pruef("ohne_tipp:[]" in h and "if(!w.marken.length){offen.push(f.id);return}" in h, "K Seite v3: jede Markierung hat einen Punkt (ohne_tipp leer), Stelle ohne Markierung/Wahl = offen")

# L export_0805 (16.12.): Seite ohne Gedaechtnis exportierte offen=[1..7] und notizen={} -> Leser uebernahm 'offen' und verlor Notizen 6, 8
E5 = json.load(open(os.path.join(TD, "abweichung_wahl_v2_export_0805.json"))); A5 = json.load(open(os.path.join(TD, "abweichung_wahl_stand_vor_0805.json")))
D5, f5 = AW.aus_export(E5, M1, alt=A5, log=lambda *a: None)
pruef(not f5 and D5["offen"] == [], f"L offen aus Wahlen vs. Manifest neu berechnet, nicht aus dem Export uebernommen (F0: erwartet []: {D5 and D5['offen']})")
pruef(sorted(D5["notizen"]) == ["1", "2", "5", "6", "7", "8"] and D5["notizen"]["6"]["text"] == A5["notizen"]["6"]["text"], f"L Notizen 1,2,5,6,7,8 erhalten, auch an neu beurteilter Stelle ({sorted(D5['notizen'])})")
pruef((8, "fehlt") in [(w["fleck"], w["klasse"]) for w in D5["wahlen"]] and not D5.get("abgelehnt") and sorted((w["klasse"], w.get("ort")) for w in D5["wahlen"] if w["fleck"] == 6) == [("fehlt", "fleckmitte"), ("form", None)],
      "L Stelle 8 'fehlt' uebernommen, Stelle 6 = fehlt@fleckmitte + form mit Tipp, nichts abgelehnt")
with tempfile.TemporaryDirectory() as td:
    od = os.path.join(td, "modelle", "obj"); os.makedirs(od); json.dump(dict(fotos_dir="fotos"), open(os.path.join(od, "objekt.json"), "w"))
    AW.schreiben(dict(D5, wahlen=[dict(w, foto=None) for w in D5["wahlen"]]), od, log=lambda *a: None); aus = os.path.join(od, "audit", "a.json")
    AW.stufe(os.path.join(od, "objekt.json"), aus, log=lambda *a: None); S5 = json.load(open(aus))
    pruef(not S5["notizen_ohne_klasse"] and any(x.get("notiz") == A5["notizen"]["8"]["text"] for x in S5["arbeitsliste"] if x["fleck"] == 8)
          and any(x.get("notiz") == A5["notizen"]["6"]["text"] for x in S5["arbeitsliste"] if x["fleck"] == 6), "L Stufe: Notizen 6 und 8 an ihren Wahlen")
D5n, _ = AW.aus_export(dict(E5, notizen={"6": "neu"}), M1, alt=A5, log=lambda *a: None)
pruef(D5n["notizen"]["6"]["text"] == "neu" and D5n["notizen"]["8"]["text"] == A5["notizen"]["8"]["text"], "L neue Notiz ersetzt nur die Notiz derselben Stelle")

# M v3 (16.12., Bedienbefunde export_0805): Tipp zuerst -> Menue, Zeichnen (Strich/Rahmen), Zustand gemerkt, Export = alle Stellen
with tempfile.TemporaryDirectory() as td:
    AK.seite_bauen([dict(id=7, kopf="Stelle 7", satz="x.", technik="t", paare=[paar])], os.path.join(td, "s.html"), "lauf_x"); h = open(os.path.join(td, "s.html")).read()
    pruef(AK.FORMAT == AW.FORMAT == "abweichung_wahl_v3" and AW.FORMATE == KB.ABW_FORMATE, "M Seite, Leser und klick_buendel kennen dasselbe Format v3")
    pruef("Was ist das?" in h and "menuAuf(f,{paar:i,px:koord(c,p,ev)" in h and "D.klick_noetig.map(k=>'<button data-k=" in h, "M Tipp ins Bild oeffnet sofort das Menue 'Was ist das?' mit den Fehlerklassen")
    pruef('data-x="' in h and "D.exklusiv.map" in h and 'class="haken"' not in h and 'class="tasten"' not in h, "M ausschliessende Wahl (ok / Bildpaar / unklar) ohne Tipp als eigene Tasten, keine Haken-Klassentasten mehr")
    pruef("'abweichung_wahl:'+D.seite_id" in h and "localStorage.setItem" in h and "gemerkt '+uhr(gemerkt)" in h and "NICHT gemerkt" in h, "M Zustand in localStorage je seite_id, Stand-Zeile 'gemerkt HH:MM', laut wenn gesperrt")
    pruef("alle_stellen:true" in h and "D.flecken.forEach(f=>{const w=st(f)" in h, "M Export enthaelt immer alle Stellen der Seite")
    pruef("pointerdown" in h and "e.strich=" in h and "e.rahmen=" in h and "duenn(z.pts,64)" in h, "M Zeichnen: Strich (<= 64 Punkte) / Rahmen im Export")
Es = dict(format=AW.FORMAT, seite_id="s1", lauf="l", zeit="z", notizen={}, offen=[], wahlen=[
    dict(fleck=7, klasse="fehlt", foto="a", pixel=[0, 0], strich=[[480.0, 400.0], [520.0, 400.0]], foto_sha256="f" * 64),
    dict(fleck=7, klasse="fehlt", foto="a", rahmen=[490.0, 390.0, 510.0, 410.0], foto_sha256="f" * 64),
    dict(fleck=7, klasse="form", foto="a", pixel=[505.0, 402.0], foto_sha256="f" * 64)])
pruef(AW.pruefen(Es, M) == [], f"M v3: Strich, Rahmen und zweimal dieselbe Klasse an verschiedenen Orten gueltig ({AW.pruefen(Es, M)})")
Ds, _ = AW.aus_export(Es, M, log=lambda *a: None)
pruef(Ds["wahlen"][0]["pixel"] == [500.0, 400.0] and Ds["wahlen"][1]["pixel"] == [500.0, 400.0] and Ds["wahlen"][0]["strich"] and Ds["wahlen"][1]["rahmen"] and all("Beilage" in w["form_ist"] for w in Ds["wahlen"][:2]),
      "M Leser: Schwerpunkt (nicht das Seiten-'pixel') = Peilpunkt, Form als Beilage")
pruef(np.linalg.norm(np.array(Ds["wahlen"][0]["punkt_fleck_tiefe"])) < 1e-3, "M Sehstrahl aus dem Schwerpunkt trifft die Fleckmitte")
pruef(AW.marke_punkt(dict(strich=[[0, 0], [10, 0], [10, 30]])) == [8.8, 11.2], f"M Strich-Schwerpunkt laengengewichtet ({AW.marke_punkt(dict(strich=[[0, 0], [10, 0], [10, 30]]))})")
for name, aend in (("Strich ausserhalb", dict(strich=[[480.0, 400.0], [10.0, 10.0]])), ("Strich kaputt", dict(strich=[[1, 2, 3]])), ("Strich+Rahmen", dict(rahmen=[490.0, 390.0, 510.0, 410.0])),
                   ("Strich zu lang", dict(strich=[[500.0, 400.0]] * (AW.STRICH_MAX + 1)))):
    pruef(len(AW.pruefen(dict(Es, wahlen=[dict(Es["wahlen"][0], **aend)]), M)) == 1, f"M abgelehnt: {name}")
pruef(AW.pruefen(dict(Es, format="abweichung_wahl_v2", wahlen=Es["wahlen"][:1]), M) != [], "M v2-Export mit Strich abgelehnt (gibt es erst ab v3)")
pruef(AW.pruefen(dict(Es, wahlen=[Es["wahlen"][2], Es["wahlen"][2]]), M) != [], "M identische Marke doppelt abgelehnt")

# N F0 (16.12., KET184): Klasse 'gespiegelt' hat eine WIRKUNG - Orientierungsmessung per Foto-Rueckprojektion ueber >= 3 Fotos (gepaart je Foto, Rauschband)
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
def _f_form(sx=1.0):
    """Asymmetrisches 'F' in der x-y-Ebene (Kamera blickt entlang +z), sx=-1 = links-rechts gespiegelt."""
    teile = []
    for x0, x1, y0, y1 in ((-0.6, -0.4, -1.0, 1.0), (-0.6, 0.6, -1.0, -0.8), (-0.6, 0.2, -0.1, 0.1)):
        b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, 0.3]); b.apply_translation([sx * (x0 + x1) / 2, (y0 + y1) / 2, 0.0]); teile.append(b)
    return trimesh.util.concatenate(teile)
def _kam(a):
    return dict(rvec=[0.0, float(a), 0.0], t=[0.0, 0.0, 6.0], f_px=400.0, cx=200.0, cy=150.0, k1=0.0, bild=[400, 300])
m_dir = _f_form(1.0); m_sp = _f_form(-1.0); r_dir = RayMeshIntersector(m_dir); r_sp = RayMeshIntersector(m_sp)
wN = dict(fleck=2, klasse="gespiegelt", mitte=[0.0, 0.0, 0.0], kasten=[[-0.75, -1.1, -0.2], [0.75, 1.1, 0.2]], bauteil_finder="vorbau_f00_z106-120", seite="Nord")
with tempfile.TemporaryDirectory() as td:
    def fotos(mesh, ray, praefix):
        out = []
        for i, a in enumerate((-0.15, -0.05, 0.05, 0.15)):
            Kc = _kam(a); p = os.path.join(td, f"{praefix}{i}.png"); cv2.imwrite(p, AK.modell_bild(ray, mesh, Kc, (0.0, 0.0, 400.0, 300.0), 400, 300)); out.append(dict(name=f"{praefix}{i}", K=Kc, pfad=p))
        return out
    F_sp = fotos(m_sp, r_sp, "sp"); F_ok = fotos(m_dir, r_dir, "ok")
    O1 = AW.orientierung_messen(wN, m_dir, r_dir, F_sp, band_m=0.05, bilder=os.path.join(td, "bild"))
    pruef(O1["urteil"] == "gespiegelt" and O1["beste"] == "links_rechts" and O1["n_gemessen"] >= AW.ORIENT_N_MIN and O1["stuetzt_nutzerwahl"] is True,
          f"N Modell 'F' gegen gespiegelte Fotos: Messung = gespiegelt (links_rechts) ueber >= 3 Fotos ({O1['urteil']}, {O1.get('beste')}, n {O1['n_gemessen']}, {O1.get('grund')})")
    pruef(O1.get("befund") and O1["befund"]["baustein"] == "vorbau" and O1["befund"]["fotos"] and O1["befund"]["variante"] == "links_rechts", f"N Befund fuer den zustaendigen Baustein mit Foto-Beleg ({O1.get('befund')})")
    pruef(all(set(x["treffer"]) == {"direkt", "links_rechts", "oben_unten", "180_grad"} and x["tol_px"] >= AW.ORIENT_TOL_PX for x in O1["je_foto"]), "N je Foto 4 Lagen gepaart gemessen, Toleranz aus dem Rauschband (>= ORIENT_TOL_PX)")
    pruef(O1.get("bild") and os.path.exists(O1["bild"]), f"N Bild Foto | Modell | gespiegelt-Variante geschrieben ({O1.get('bild')})")
    O2 = AW.orientierung_messen(wN, m_dir, r_dir, F_ok, band_m=0.05)
    pruef(O2["urteil"] == "ok" and O2["stuetzt_nutzerwahl"] is False and not O2.get("befund"), f"N richtige Lage: Messung = ok, stuetzt die Wahl nicht, kein Befund ({O2['urteil']}, {O2.get('grund')})")
    m_sym = trimesh.creation.box(extents=[1.2, 2.0, 0.3]); r_sym = RayMeshIntersector(m_sym); F_sym = fotos(m_sym, r_sym, "sym")
    O4 = AW.orientierung_messen(wN, m_sym, r_sym, F_sym, band_m=0.05)
    pruef(O4["urteil"] == "unempfindlich" and O4["stuetzt_nutzerwahl"] is None and not O4.get("befund") and not any(e["empfindlich"] for e in O4["gewinn_je_lage"].values()),
          f"N symmetrisches Teil: Gegenprobe (Foto gespiegelt) nicht erkennbar -> 'unempfindlich', nie 'ok' ({O4['urteil']}: {O4.get('grund')})")
    pruef(all(e["empfindlich"] for e in O2["gewinn_je_lage"].values()), "N 'ok' nur mit bestandener Gegenprobe in allen 3 Lagen")
    O3 = AW.orientierung_messen(wN, m_dir, r_dir, F_sp[:2], band_m=0.05)
    pruef(O3["urteil"] == "unbestimmt" and O3["stuetzt_nutzerwahl"] is None and not O3.get("befund"), f"N nur 2 Fotos -> unbestimmt (nie Befund aus < 3 Fotos) ({O3['urteil']})")

# O F0: Klasse 'ok' -> Finder-Fehlalarm-Liste mit Ursache je Fehlalarm (Eingabe Planschritt F1)
Do_ = dict(wahlen=[dict(fleck=1, klasse="ok", mitte=[0, 0, 0]), dict(fleck=5, klasse="ok", mitte=[1, 0, 0]), dict(fleck=9, klasse="ok", mitte=[2, 0, 0]),
                   dict(fleck=11, klasse="ok", mitte=[3, 0, 0]), dict(fleck=2, klasse="gespiegelt", mitte=[4, 0, 0])],
           notizen={"5": dict(text="Der Baum stoert")}, quelle=dict(lauf="l", stl_sha1="s"))
Fb = dict(stl_sha1="s", befunde=[dict(id=1, klasse="modell", farbkante_probe=dict(anteil_eben=0.74, fotos_eben=15), foto_klassen={"building": 1.0}),
                                 dict(id=5, klasse="modell", farbkante_probe=dict(anteil_eben=0.54, fotos_eben=40), foto_klassen={"building": 0.99}),
                                 dict(id=9, klasse="modell", farbkante_probe=dict(anteil_eben=0.1, fotos_eben=1), foto_klassen={"building": 0.6, "tree": 0.4}),
                                 dict(id=11, klasse="modell", farbkante_probe=dict(anteil_eben=0.1, fotos_eben=1), foto_klassen={"building": 1.0})])
FA = {x["fleck"]: x for x in AW.fehlalarm_liste(Do_, Fb)}
pruef(sorted(FA) == [1, 5, 9, 11], f"O nur 'ok'-Stellen in der Fehlalarm-Liste ({sorted(FA)})")
pruef(FA[1]["ursache"] == "malerei" and FA[1]["quelle"] == "finder_verdacht", f"O Stelle 1: Kanten eben in der Wand -> malerei (Verdacht, Finder-Schwelle verfehlt) ({FA[1]})")
pruef(FA[5]["ursache"] == "vegetation" and FA[5]["quelle"] == "nutzer_notiz", f"O Stelle 5: Notiz 'Baum' -> vegetation (Nutzerhinweis) ({FA[5]})")
pruef(FA[9]["ursache"] == "vegetation" and FA[9]["quelle"] == "finder_beleg", f"O Stelle 9: foto_klassen tree -> vegetation aus Finder-Beleg ({FA[9]})")
pruef(FA[11]["ursache"] == "unbekannt" and all(x["auftrag"] == "finder_fehlalarm" for x in FA.values()), f"O ohne Beleg -> unbekannt (nie geraten) ({FA[11]})")
FA2 = AW.fehlalarm_liste(Do_, dict(Fb, stl_sha1="anders"))
pruef(all(x["quelle"] in ("nutzer_notiz", "kein_finder_beleg") for x in FA2) and any("stl_sha1" in str(x.get("finder_vermerk")) for x in FA2), "O Finder eines anderen STL wird nicht als Beleg benutzt (laut vermerkt)")

# P Stufe: Wirkung in der Kette (orientierung + finder_fehlalarme im Audit), ohne STL laut 'nicht gemessen'
with tempfile.TemporaryDirectory() as td:
    od = os.path.join(td, "modelle", "obj"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(td, "fotos")); os.makedirs(os.path.join(td, "modelle", "stl")); os.makedirs(os.path.join(od, "bestand"))
    json.dump(dict(fotos_dir="fotos"), open(os.path.join(od, "objekt.json"), "w"))
    namen = []
    for i, a in enumerate((-0.15, -0.05, 0.05, 0.15)):
        Kc = _kam(a); p = os.path.join(td, "fotos", f"q{i}.png"); cv2.imwrite(p, AK.modell_bild(r_sp, m_sp, Kc, (0.0, 0.0, 400.0, 300.0), 400, 300))
        json.dump(dict(kamera=dict(Kc, bild_datei=p)), open(os.path.join(od, "messprotokoll", f"K-q{i}.json"), "w")); namen.append(f"q{i}")
    json.dump(dict(kamera_liste=namen), open(os.path.join(od, "bestand", "finder_fotosatz.json"), "w"))
    AW.schreiben(dict(format=AW.FORMAT, quelle=dict(lauf="l", stl_sha1="s"), wahlen=[dict(wN), dict(fleck=1, klasse="ok", mitte=[5, 0, 0])], notizen={}, offen=[]), od, log=lambda *a: None)
    aus = os.path.join(od, "audit", "a.json"); LP = []
    AW.stufe(os.path.join(od, "objekt.json"), aus, log=LP.append); SP = json.load(open(aus))
    pruef(SP["orientierung"] and SP["orientierung"][0]["urteil"] == "nicht_gemessen" and any("NICHT GEMESSEN" in z for z in LP), "P ohne STL: Orientierung laut 'nicht_gemessen' (nie still)")
    sm = m_dir.copy(); sm.apply_scale(1000.0 / 87.0); sm.export(os.path.join(td, "modelle", "stl", "obj_1-87.stl"))
    AW.stufe(os.path.join(od, "objekt.json"), aus, log=LP.append, rauschband_m=0.05); SP = json.load(open(aus))
    o = SP["orientierung"][0]
    pruef(o["urteil"] == "gespiegelt" and SP["befunde_baustein"] and SP["befunde_baustein"][0]["baustein"] == "vorbau", f"P Stufe misst mit dem Lauf-STL und dem festen Fotosatz: gespiegelt -> Befund fuer Baustein vorbau ({o.get('urteil')}, {o.get('grund')})")
    pruef([x["fleck"] for x in SP["finder_fehlalarme"]] == [1] and SP["finder_fehlalarme"][0]["ursache"] == "unbekannt", "P Stufe schreibt finder_fehlalarme (Eingabe F1)")
# Z ZONEN-STELLEN (16.12., KET195/196): jede Messzone mit Befund (abdeckung urteil BEFUND, verortet) = eigene Stelle der Klickseite, stelle_art zone|fleck
import hashlib
Fz = dict(befunde=[dict(id=33, art="zuviel_kante", klasse="modell", seite="Sued", schwere=0.5, mitte=[-7.89, 15.74, 29.77], kasten=[[-7.89, 14.94, 29.37], [-7.89, 16.94, 30.57]], fotos=["a", "b"]),
                   dict(id=34, art="versetzt", klasse="modell", seite="Sued", schwere=0.2, mitte=[-7.89, 15.0, 33.0], kasten=[[-7.9, 14.5, 32.5], [-7.88, 15.5, 33.5]], fotos=["b", "c"]),
                   dict(id=40, art="fehlt_kante", klasse="modell", schwere=0.1, mitte=[0, 0, 1], fotos=["d"])],
          abdeckung=[dict(element="uhr_f01_z294-344", herkunft="elemente.json#133", z=[29.44, 34.42], mitte=[-7.95, 15.03, 31.93], fotos_messen=73, messflaeche_m2=7.6, befunde=[33, 34], urteil="BEFUND"),
                     dict(element="eckquader_z100-267", z=[10, 26.7], mitte=[-1.9, 16.5, 18.4], befunde=[40], urteil="BEFUND", lage="grundriss_scheibe"),
                     dict(element="gesims_x", z=[1, 2], mitte=[0, 0, 1.5], befunde=[], urteil="gemessen, ohne Befund"),
                     dict(element="neu mit kasten", z=[0, 2], mitte=[0, 0, 1], befunde=[40], urteil="BEFUND", kasten=[[-1, -0.1, 0], [1, 0.1, 2]], normale=[0, 1, 0])])
ZS, Zweg = AK.zonen_stellen(Fz)
zid = {z["id"]: z for z in ZS}
pruef(set(zid) == {"zone:uhr_f01_z294-344", "zone:neu_mit_kasten"} and all(z["stelle_art"] == "zone" for z in ZS), f"Z nur verortete Zonen mit Befund werden Stellen, id 'zone:<element>' ({sorted(zid)})")
pruef(any("grundriss_scheibe" in g for _, g in Zweg), f"Z Grundriss-Scheibe ohne Lage laut ohne Stelle ({Zweg})")
zu = zid.get("zone:uhr_f01_z294-344") or {}; kz = np.asarray(zu.get("kasten") or [[0, 0, 0], [0, 0, 0]], float)
pruef(kz[0, 2] <= 29.44 + 1e-6 and kz[1, 2] >= 34.42 - 1e-6 and np.all(kz[0] <= [-7.95, 14.5, 29.37]) and np.all(kz[1] >= [-7.88, 16.94, 30.57]) and "ANNAHME" in str(zu.get("kasten_quelle")),
      f"Z Zone ohne Kasten: Ersatzkasten umfasst Zonenhoehe, Zonenmitte und alle Befund-Kaesten, als ANNAHME markiert ({kz.tolist()}, {zu.get('kasten_quelle')})")
pruef(zu.get("fotos") == ["a", "b", "c"] and zu.get("befunde") == [33, 34] and zu.get("seite") == "Sued", f"Z Fotos = Vereinigung der Befund-Fotos, Befunde + Seite der Zone ({zu.get('fotos')}, {zu.get('befunde')})")
pruef(zid.get("zone:neu_mit_kasten", {}).get("kasten") == [[-1, -0.1, 0], [1, 0.1, 2]], "Z Finder-Kasten der Zone hat Vorrang")
ok_, g_ = AK.klickbar(zu); pruef(ok_, f"Z Zonen-Stelle ist klickbar ({g_})")
ZS2, _ = AK.zonen_stellen(Fz, geo={"uhr_f01_z294-344": ([[-8.8, 12.4, 29.4], [-7.1, 17.7, 34.4]], [-1.0, 0.0, 0.0], "zonen_ableiten")})
zu2 = next(z for z in ZS2 if z["element"] == "uhr_f01_z294-344")
pruef(zu2["kasten"][0] == [-8.8, 12.4, 29.4] and zu2["normale"] == [-1.0, 0.0, 0.0] and zu2["kasten_quelle"] == "zonen_ableiten", "Z alte Finder-Liste: Zonen-Kasten aus der Zonen-Ableitung vor ANNAHME-Ersatz")
import abweichungsfinder as AF
kf, nf_ = AF.zone_kasten(dict(art="fassade", o=[0, 0, 0], d=[0, 1, 0], n=[1, 0, 0], u0=-2, u1=2, w0=-0.1, w1=0.1, z0=29, z1=34), np.array([1.0, 0, 0]))
kr, nr_ = AF.zone_kasten(dict(art="rund", achse=[1, 2], r=0.5, z0=0, z1=3))
pruef(kf == [[-1.1, -2.0, 29.0], [-0.9, 2.0, 34.0]] and nf_ == [1.0, 0.0, 0.0] and kr == [[0.5, 1.5, 0.0], [1.5, 2.5, 3.0]] and nr_ is None,
      f"Z Finder schreibt Zonen-Kasten (Rahmen der Befunde) + Wandnormale je Abdeckungszone ({kf}, {nf_}, {kr})")
pruef("kasten=zk" in open(os.path.join(HIER, "abweichungsfinder.py")).read(), "Z abdeckung() fuehrt kasten/normale in der Fleckliste")
# bester Blickwinkel: frontale Kamera vor schraeger bei gleicher Groesse (Zone mit Normale)
Zf = dict(id="zone:w", mitte=[0, 0, 0], kasten=[[-1, -1, -0.02], [1, 1, 0.02]], normale=[0, 0, 1], stelle_art="zone", fotos=["f", "s"])
gz, _ = AK.anzeige_fotos(Zf, [dict(name="s", K=dict(K, rvec=[0.0, 0.9, 0.0], t=[0.0, 0.0, 8.0])), dict(name="f", K=dict(K, t=[0.0, 0.0, 10.0]))], 1)
pruef([x["name"] for x in gz] == ["f"], f"Z Zone: frontale Sicht vor naeherer Schraegsicht (52 Grad) ({[x['name'] for x in gz]})")
# Seite: Fleck-only seite_id unveraendert, Export traegt stelle_art
paar = dict(foto="a", foto_sha256="f" * 64, kamera_sha256="k" * 64, w=40, h=30, x0=400.0, y0=330.0, skala=0.2, foto_b64="", modell_b64="")
with tempfile.TemporaryDirectory() as td:
    r_alt = AK.seite_bauen([dict(id=7, kopf="k", satz="s", technik="t", paare=[paar])], os.path.join(td, "a.html"))
    pruef(r_alt["seite_id"] == hashlib.sha1(json.dumps([[7, ["a"]]]).encode()).hexdigest()[:12], "Z seite_id reiner Fleck-Seiten unveraendert (alte Exporte bleiben gueltig)")
    AK.seite_bauen([dict(id="zone:uhr", stelle_art="zone", kopf="k", satz="s", technik="t", paare=[paar])], os.path.join(td, "z.html"))
    hz = open(os.path.join(td, "z.html")).read()
    pruef("stelle_art" in hz.split("function exportJson")[1][:900], "Z Export-Zeilen tragen stelle_art")
# Leser: zone-Stelle
Mz = dict(seiten=[dict(seite_id="s1")], stl_sha1="x", flecken={"7": M["flecken"]["7"], "zone:uhr": dict(M["flecken"]["7"], stelle_art="zone", art=None, bauteil="uhr_f01", befunde=[33, 34]),
                                                               "zone:tor": dict(M["flecken"]["7"], stelle_art="zone", art=None, bauteil="tor", mitte=[9, 9, 9])})
Ez = dict(E, wahlen=[dict(fleck="zone:uhr", stelle_art="zone", klasse="form", foto="a", pixel=[500.0, 400.0], foto_sha256="f" * 64), dict(fleck=7, stelle_art="fleck", klasse="ok")])
pruef(AW.pruefen(Ez, Mz) == [], f"Z Leser nimmt zone-Stelle an ({AW.pruefen(Ez, Mz)})")
Dz, fz = AW.aus_export(Ez, Mz, log=lambda *a: None)
wz = {str(w["fleck"]): w for w in (Dz or {}).get("wahlen") or []}
pruef(not fz and wz.get("zone:uhr", {}).get("stelle_art") == "zone" and wz.get("7", {}).get("stelle_art") == "fleck" and wz["zone:uhr"].get("zone_befunde") == [33, 34] and wz["zone:uhr"].get("strahl"),
      f"Z Wahl traegt stelle_art zone|fleck, Zone mit Befund-ids und Sehstrahl ({ {k: v.get('stelle_art') for k, v in wz.items()} })")
pruef((Dz or {}).get("offen") == ["zone:tor"], f"Z unbeurteilte zone-Stelle steht in offen ({(Dz or {}).get('offen')})")
pruef(any("stelle_art" in str(x) for x in AW.pruefen(dict(Ez, wahlen=[dict(Ez["wahlen"][0], stelle_art="fleck")]), Mz)), "Z stelle_art im Export widerspricht Manifest -> abgelehnt")
pruef(all(x.get("stelle_art") for x in AW.arbeitsliste(Dz)), "Z Arbeitsliste nennt stelle_art")

# Y Seite ohne Browser-Dialoge (16.12.: Loeschen-Taste tat nichts, weil der Artefakt-Viewer confirm/alert/prompt blockiert -> "Weg machen geht nicht")
import re as _re
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "abweichung_klickseite.py"), encoding="utf-8").read()
pruef(not _re.search(r"\b(confirm|alert|prompt)\s*\(", _src), "Y Klickseite ruft kein confirm/alert/prompt (Viewer blockiert, Taste tat nichts)")
pruef("function nochmal(" in _src and "nochmal('m'" in _src, "Y Loeschen per Zweitipp (nochmal) statt Dialog")

# H Kette
pruef("bauplan_abweichung_wahl" in open(os.path.join(HIER, "gesamtkette.py")).read(), "H Lesestufe bauplan_abweichung_wahl in tools/gesamtkette.py")

print(f"TEST ABWEICHUNG-WAHL: {len(FEHL)} rot")
sys.exit(1 if FEHL else 0)
