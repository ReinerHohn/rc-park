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
    pruef(all(v[0] in h for v in AK.KLASSEN.values()) and "Kann ich nicht erkennen" in h and len(AK.KLASSEN) == 7 and "Bildpaar passt nicht" in h, "A alle 7 Klassen (mit 'Bildpaar passt nicht') + 'Kann ich nicht erkennen' als Tasten")
    pruef("mehrere fehler: einfach mehrmals tippen" in h.lower() and 'class="notiz"' in h and "notizen" in h, "A Anleitung 'mehrere Fehler: mehrmals tippen', Notizfeld, Export mit notizen")
    pruef(set(AK.EXKLUSIV) == set(AW.EXKLUSIV) and set(AK.FARBE) == set(AK.KLICK_NOETIG) and len(set(AK.FARBE.values())) == len(AK.FARBE), "A je Fehlerklasse eigene Kreuzfarbe, gleiche ausschliessende Klassen in Seite und Leser")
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
    S = json.load(open(SW)); kern = lambda W: sorted((w["fleck"], w["klasse"], w.get("foto"), tuple(w.get("pixel") or ()), w.get("foto_sha256")) for w in W)
    E8s = json.load(open(os.path.join(TD, "abweichung_wahl_v2_export_0748.json"))); E5s = json.load(open(os.path.join(TD, "abweichung_wahl_v2_export_0805.json")))
    A5s = json.load(open(os.path.join(TD, "abweichung_wahl_stand_vor_0805.json"))); gut8 = [w for w in E8s["wahlen"] if w["fleck"] not in (6, 8)]
    pruef(kern(A5s["wahlen"]) == kern(gut8), "I Stand vor 0805 = genau die gueltigen Wahlen aus export_0748")
    R5, _ = AW.aus_export(E5s, M1, alt=A5s, log=lambda *a: None)
    pruef(kern(S["wahlen"]) == kern(R5["wahlen"]) and S["offen"] == [6] and sorted(a["fleck"] for a in S.get("abgelehnt") or []) == [6] and sorted(S.get("notizen") or {}) == ["1", "2", "5", "6", "7", "8"],
          "I versionierte Schwabentor-Wahl = 0748 + 0805 durch den heutigen Leser (offen [6], nur 6 abgelehnt, 6 Notizen)")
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

# K export_0748 (16.12.): ein Fehler (Fehlerklasse ohne Tipp) darf NICHT alle Wahlen verwerfen; Seite meldet fehlende Tipps im Export
E8 = json.load(open(os.path.join(TD, "abweichung_wahl_v2_export_0748.json"))); still = lambda *a: None; LOG = []
D8, f8 = AW.aus_export(E8, M1, log=LOG.append)
pruef(D8 is not None and not f8, f"K export_0748: gueltige Wahlen werden uebernommen statt Totalabbruch ({f8[:2]})")
if D8:
    kk = lambda W: sorted((w["fleck"], w["klasse"]) for w in W)
    pruef(kk(D8["wahlen"]) == [(1, "ok"), (2, "gespiegelt"), (3, "fehlt"), (3, "gespiegelt"), (4, "lage"), (5, "ok"), (7, "fehlt")], f"K 7 Wahlen uebernommen (1,2,3x2,4,5,7): {kk(D8['wahlen'])}")
    ab = {a["fleck"]: a for a in D8.get("abgelehnt") or []}
    pruef(sorted(ab) == [6, 8] and all(a["klassen"] == ["fehlt"] and any("ohne Tipp" in g for g in a["gruende"]) for a in ab.values()), f"K Stellen 6, 8 namentlich abgelehnt mit Grund ({ab and {k: v['gruende'] for k, v in ab.items()}})")
    pruef({6, 8} <= set(D8["offen"]) and not any(w["fleck"] in (6, 8) for w in D8["wahlen"]), "K abgelehnte Stellen bleiben offen, keine erfundene Wahl/Pixel")
    pruef(sorted(D8["notizen"]) == ["1", "2", "5", "6", "7", "8"] and D8["notizen"]["8"]["text"] == E8["notizen"]["8"], "K alle 6 Notizen behalten (auch 6, 8)")
    pruef(any("ABGELEHNT Fleck 6" in z for z in LOG) and any("7 Wahlen uebernommen, 2 Stellen zurueckgewiesen" in z for z in LOG), f"K laute Meldung N uebernommen / M zurueckgewiesen ({[z for z in LOG if 'uebernommen' in z]})")
    with tempfile.TemporaryDirectory() as td:
        od = os.path.join(td, "modelle", "obj"); os.makedirs(od); json.dump(dict(fotos_dir="fotos"), open(os.path.join(od, "objekt.json"), "w"))
        AW.schreiben(dict(D8, wahlen=[dict(w, foto=None) for w in D8["wahlen"]]), od, log=still); aus = os.path.join(od, "audit", "a.json"); L2 = []
        AW.stufe(os.path.join(od, "objekt.json"), aus, log=L2.append); S8 = json.load(open(aus))
        pruef(sorted(S8["notizen_ohne_klasse"]) == ["6", "8"] and [a["fleck"] for a in S8["abgelehnt"]] == [6, 8] and any("ABGELEHNT Fleck 8" in z for z in L2), "K Stufe: Notizen 6, 8 als notizen_ohne_klasse, abgelehnt laut gelistet")
        ex = os.path.join(td, "e.json"); mf = os.path.join(td, "m.json"); json.dump(E8, open(ex, "w")); json.dump(M1, open(mf, "w")); od2 = os.path.join(td, "o2")
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()): rc8 = AW.main(["lesen", ex, "--manifest", mf, "--od", od2])
        pruef(rc8 == AW.RC_TEILWEISE and os.path.exists(os.path.join(od2, "wahlen", "abweichung_wahl.json")), f"K lesen: geschrieben, rc {rc8} = RC_TEILWEISE (nicht 0, nicht 2)")
        json.dump(dict(E8, seite_id="fremd"), open(ex, "w"))
        with contextlib.redirect_stdout(io.StringIO()): rcf = AW.main(["lesen", ex, "--manifest", mf, "--od", os.path.join(td, "o3")])
        pruef(rcf == 2 and not os.path.exists(os.path.join(td, "o3", "wahlen")), "K globaler Fehler (fremde seite_id) -> rc 2, nichts geschrieben")
    fo6 = M1["flecken"]["6"]["fotos"][0]; px6 = [fo6["x0"] + fo6["w"] / fo6["skala"] / 2, fo6["y0"] + fo6["h"] / fo6["skala"] / 2]
    E9 = dict(E8, zeit="spaeter", wahlen=[dict(fleck=6, klasse="fehlt", foto=fo6["name"], pixel=px6, foto_sha256=fo6["foto_sha256"])], notizen={}, offen=[])
    D9, _ = AW.aus_export(E9, M1, alt=D8, log=still)
    pruef([a["fleck"] for a in D9.get("abgelehnt") or []] == [8] and 6 not in D9["offen"] and (6, "fehlt") in kk(D9["wahlen"]), "K spaeter nachgetippte Stelle 6 ersetzt ihre Ablehnung, 8 bleibt abgelehnt")
    D10, _ = AW.aus_export(E8, M1, alt=D1, log=still)
    a10 = {a["fleck"]: a for a in D10.get("abgelehnt") or []}
    pruef(not any(w["fleck"] in (6, 8) for w in D10["wahlen"]) and [x["klasse"] for x in a10[6]["alte_wahl_entfernt"]] == ["fehlt"] and "pixel" not in json.dumps(a10),
          "K ueber v1-Stand gelegt: alte v1-Pixel an 6, 8 werden NICHT weiterverwendet (alte_wahl_entfernt ohne Pixel)")
pruef(AW.pruefen_je_stelle(dict(E, ohne_tipp=[dict(fleck=7, klassen=["fehlt"])]), M)[1].get("7"), "K Export-Feld ohne_tipp der Seite -> Stelle zurueckgewiesen")
with tempfile.TemporaryDirectory() as td:
    AK.seite_bauen([dict(id=7, kopf="Stelle 7", satz="x.", technik="t", paare=[paar])], os.path.join(td, "s.html"), "lauf_x"); h = open(os.path.join(td, "s.html")).read()
    pruef("ohne_tipp:[]" in h and "if(!w.marken.length){offen.push(f.id);return}" in h, "K Seite v3: jede Markierung hat einen Punkt (ohne_tipp leer), Stelle ohne Markierung/Wahl = offen")

# L export_0805 (16.12.): Seite ohne Gedaechtnis exportierte offen=[1..7] und notizen={} -> Leser uebernahm 'offen' und verlor Notizen 6, 8
E5 = json.load(open(os.path.join(TD, "abweichung_wahl_v2_export_0805.json"))); A5 = json.load(open(os.path.join(TD, "abweichung_wahl_stand_vor_0805.json")))
D5, f5 = AW.aus_export(E5, M1, alt=A5, log=lambda *a: None)
pruef(not f5 and D5["offen"] == [6], f"L offen aus Wahlen vs. Manifest neu berechnet, nicht aus dem Export uebernommen (erwartet [6]: {D5 and D5['offen']})")
pruef(sorted(D5["notizen"]) == ["1", "2", "5", "6", "7", "8"] and D5["notizen"]["6"]["text"] == A5["notizen"]["6"]["text"], f"L Notizen 1,2,5,6,7,8 erhalten, auch an abgelehnter/neu beurteilter Stelle ({sorted(D5['notizen'])})")
pruef((8, "fehlt") in [(w["fleck"], w["klasse"]) for w in D5["wahlen"]] and [a["fleck"] for a in D5.get("abgelehnt") or []] == [6], "L Stelle 8 'fehlt' uebernommen, nur 6 abgelehnt")
with tempfile.TemporaryDirectory() as td:
    od = os.path.join(td, "modelle", "obj"); os.makedirs(od); json.dump(dict(fotos_dir="fotos"), open(os.path.join(od, "objekt.json"), "w"))
    AW.schreiben(dict(D5, wahlen=[dict(w, foto=None) for w in D5["wahlen"]]), od, log=lambda *a: None); aus = os.path.join(od, "audit", "a.json")
    AW.stufe(os.path.join(od, "objekt.json"), aus, log=lambda *a: None); S5 = json.load(open(aus))
    pruef(sorted(S5["notizen_ohne_klasse"]) == ["6"] and any(x.get("notiz") == A5["notizen"]["8"]["text"] for x in S5["arbeitsliste"] if x["fleck"] == 8), "L Stufe: Notiz 6 in notizen_ohne_klasse, Notiz 8 an der Wahl")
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

# H Kette
pruef("bauplan_abweichung_wahl" in open(os.path.join(HIER, "gesamtkette.py")).read(), "H Lesestufe bauplan_abweichung_wahl in tools/gesamtkette.py")

print(f"TEST ABWEICHUNG-WAHL: {len(FEHL)} rot")
sys.exit(1 if FEHL else 0)
