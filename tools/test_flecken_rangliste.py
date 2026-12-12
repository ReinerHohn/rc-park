#!/usr/bin/env python3
"""test_flecken_rangliste.py - synthetischer Test fuer tools/flecken_rangliste.py + Einhaengung in tools/kurzkette.py (12.12.2026). < 5 s, nur Standardbibliothek.
Aufruf: python3 -I tools/test_flecken_rangliste.py   -> rc 0 = alle Pruefungen bestanden, sonst Zeilen 'FEHLER ...'.
Prueft: Rangfolge nach K = Summe Schwere; Scheinflecken getrennt (nicht in K); Ursache ueber Wand + z (Befund ohne Bauteil) mit Logurteil;
Dateiurteil (Feld + Pfad); 'URSACHE UNBEKANNT' laut; 'kein Bauteil - Formauftrag'; Baender aus Zonenkanten; rc 2 bei Liste ohne befunde;
Kurzkette: Stufe in PRUEFSTUFEN + in auswerten aufgerufen, Fehler laut ohne Abbruch, Frische per Inhalt (liste_sha1) in ausgaben_pruefen."""
import hashlib, inspect, io, json, os, sys, tempfile, contextlib

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import flecken_rangliste as FR

F = []


def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F.append(text)


def schreiben(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(d if isinstance(d, str) else json.dumps(d))


def aufbau(w):
    lauf = os.path.join(w, "lauf"); od = os.path.join(lauf, "repo", "modelle", "obj")
    schreiben(os.path.join(od, "objekt.json"), {"seiten_konvention": {"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}})
    schreiben(os.path.join(od, "elemente.json"), [
        {"element": "Gesims f00 z 11.50-12.50 m", "quelle": "tools/linien_bauteile.py: waagerechte Fotokanten", "bauweise": "vektor"},
        {"element": "Ortsteine Fassade f01 z 0.0..6.0", "quelle": "tools/ortsteine.py: Stein/Putz", "hinweis": "ANNAHME Vorsprung"},
        {"element": "Wand f02 (Ebene aus Fotokanten)", "quelle": "tools/wandlage_fotokanten.py: lotrechter Median"},
        {"element": "Rueckwand hinter Oeffnungen", "quelle": "tools/rueckwand_tiefe.py"}])
    zonen = [dict(element="gesims_f00_z115-125", herkunft="elemente.json#0", z=[11.5, 12.5], mitte=[5.0, 0.0, 12.0], urteil="BEFUND"),
             dict(element="ortsteine_f01_z0-60", herkunft="elemente.json#1", z=[0.0, 6.0], mitte=[-5.0, 0.5, 3.0], urteil="BEFUND"),
             dict(element="wand_f02", herkunft="elemente.json#2", z=[0.0, 20.0], mitte=[0.3, 5.0, 10.0], urteil="gemessen, ohne Befund"),
             dict(element="Rueckwand", herkunft="elemente.json#3", z=[0.0, 20.0], mitte=[0.0, 0.0, 10.0], urteil="UNGEPRUEFT ROT", lage_unbekannt=True)]
    bef = [dict(id=1, art="fehlt_kante", seite="Nord", mitte=[5.0, 0.2, 12.0], schwere=2.0, flaeche_m2=0.3, klasse="modell", bauteil=None),
           dict(id=2, art="versetzt", seite="Nord", mitte=[5.0, -0.2, 12.2], schwere=1.0, flaeche_m2=0.2, klasse="modell", bauteil="gesims_f00_z115-125",
                bauteile=["gesims_f00_z115-125"]),
           dict(id=3, art="ungeprueft", seite="Nord", mitte=[5.0, 0.0, 12.0], schwere=5.0, flaeche_m2=1.0, klasse="ungeprueft"),
           dict(id=4, art="fehlt_kante", seite="Sued", mitte=[-5.0, 0.0, 3.0], schwere=1.5, flaeche_m2=0.4, klasse="modell", bauteil="ortsteine_f01_z0-60",
                bauteile=["ortsteine_f01_z0-60"]),
           dict(id=5, art="zuviel_kante", seite="West", mitte=[0.0, 5.0, 10.0], schwere=0.5, flaeche_m2=0.1, klasse="modell"),
           dict(id=6, art="fehlt_kante", seite="Ost", mitte=[0.0, -5.0, 4.0], schwere=0.8, flaeche_m2=0.5, klasse="modell"),
           dict(id=7, art="fehlt_kante", seite="Innen", seite_aussen="Ost", mitte=[0.0, -4.5, 4.2], schwere=0.1, flaeche_m2=0.05, klasse="modell")]
    schreiben(os.path.join(od, "audit", "abweichungen_liste.json"), dict(stl_sha1="abc123", finder_version="v1", befunde=bef, abdeckung=zonen))
    schreiben(os.path.join(od, "audit", "wandlage_fotokanten.json"),
              {"quelle": "tools/wandlage_fotokanten.py", "waende": [{"id": "f02_wand", "fassade": "f02", "grund": "Fotokanten belastbar, Wolke vereinbar"}]})
    schreiben(os.path.join(lauf, "daten", "stufen_befehle.jsonl"), json.dumps({"schluessel": "bauplan_linien#0", "argv": ["py", "-I", "tools/linien_bauteile.py", "o.json"]}) + "\n")
    schreiben(os.path.join(lauf, "daten", "gesamtkette.log"), "=== bauplan_linien  [2026-12-12 10:00:00]\nf01: Kante z 3.0 belegt\n"
              "f00: Kante z 12.0 u -1..1: Form belegt, Ausladung an DIESER Wand nicht gemessen - nicht gebaut\n=== andere_stufe  [2026-12-12 10:01:00]\nf01: egal\n")
    schreiben(os.path.join(lauf, "kurzkette.log"), "[10:00:00] bauplan_linien: py -I tools/linien_bauteile.py o.json\n    rc 0 (3 s) f00: Kante z 12.0\n")
    return lauf, od


def main():
    with tempfile.TemporaryDirectory(dir="/media/oem/rcdaten/tmp" if os.path.isdir("/media/oem/rcdaten/tmp") else None) as w:
        lauf, od = aufbau(w)
        aus = os.path.join(w, "out.json")
        o = io.StringIO()
        with contextlib.redirect_stdout(o): rc = FR.main([od, "--lauf", lauf, "--json", aus])
        R = json.load(open(aus)); G = R["gruppen"]; txt = o.getvalue()
        pruef(rc == 0 and len(txt.strip().splitlines()) <= 15, f"rc 0, hoechstens 15 Zeilen ({len(txt.strip().splitlines())})")
        pruef([g["seite"] for g in G] == ["Nord", "Sued", "Ost", "West"], f"Rangfolge nach K: {[(g['seite'], g['K']) for g in G]}")
        n = G[0]
        pruef(abs(n["K"] - 3.0) < 1e-6 and n["n"] == 2 and n["n_schein"] == 1 and n["schein_klassen"] == {"ungeprueft": 1},
              f"Scheinfleck getrennt, nicht in K (K {n['K']}, n {n['n']}, schein {n['n_schein']})")
        pruef(R["baender"] == [[0.0, 6.0], [6.0, 11.5], [11.5, 20.0]], f"Baender aus Zonenkanten >= 3 m: {R['baender']}")
        pruef(R["wand_seiten"].get("f00") == "Nord" and R["wand_seiten"].get("f02") == "West", f"Wand->Seite gelernt: {R['wand_seiten']}")
        u = n.get("urteil") or {}
        pruef(n["kandidaten"][0]["bauteil"] == "gesims_f00_z115-125" and n["kandidaten"][0]["werkzeug"] == "linien_bauteile"
              and u.get("art") == "log" and "nicht gebaut" in u.get("text", "") and u.get("wand") == "f00",
              f"Ursache Nord ueber Bauteil + Wand: {n['kandidaten'][0]['bauteil']} / {u}")
        s = next(g for g in G if g["seite"] == "Sued")
        pruef(str(s["ursache"]).startswith("URSACHE UNBEKANNT") and "ortsteine" in s["ursache"] and s["urteil"] is None and "URSACHE UNBEKANNT" in txt,
              f"URSACHE UNBEKANNT laut: {s['ursache']}")
        we = next(g for g in G if g["seite"] == "West")
        uw = we.get("urteil") or {}
        pruef(we["kandidaten"] and we["kandidaten"][0]["bauteil"] == "wand_f02" and uw.get("art") == "datei"
              and uw.get("pfad") == os.path.join("audit", "wandlage_fotokanten.json") and "grund" in uw.get("feld", "") and "belastbar" in uw.get("text", ""),
              f"Befund ohne Bauteil -> Element ueber Seite + z, Dateiurteil mit Feld: {we['kandidaten'][:1]} / {uw}")
        pruef(not any(g["seite"] == "Innen" for g in G) and abs(next(g for g in G if g["seite"] == "Ost")["K"] - 0.9) < 1e-6,
              "Seite Innen -> Aussenseite des Finders (seite_aussen), keine Gruppe 'Innen'")
        os_ = next(g for g in G if g["seite"] == "Ost")
        pruef(os_["ursache"] == "kein Bauteil - Formauftrag", f"Ost ohne Bauteil -> Formauftrag ({os_['ursache']})")
        pruef(R["stl_sha1"] == "abc123" and R["liste_sha1"] == hashlib.sha1(open(os.path.join(od, "audit", "abweichungen_liste.json"), "rb").read()).hexdigest()[:16]
              and R["elemente_sha1"] and R["werkzeug_sha1"], "Kopf: stl_sha1 + Inhalts-sha der Eingaben")
        # Liste ohne befunde -> rc 2, laut
        schreiben(os.path.join(w, "kaputt", "audit", "abweichungen_liste.json"), {"abdeckung": []}); schreiben(os.path.join(w, "kaputt", "elemente.json"), [])
        o2 = io.StringIO()
        with contextlib.redirect_stdout(o2): rc2 = FR.main([os.path.join(w, "kaputt"), "--lauf", lauf, "--json", os.path.join(w, "k.json")])
        pruef(rc2 == 2 and "FEHLER" in o2.getvalue() and not os.path.exists(os.path.join(w, "k.json")), f"Liste ohne befunde -> rc 2 laut ({o2.getvalue().strip()})")

        # ---- Kurzkette
        import kurzkette as KK
        pruef(any(n_ == "flecken_rangliste" and f_ == "flecken_rangliste_kurz" for n_, f_, _ in KK.PRUEFSTUFEN), "flecken_rangliste in PRUEFSTUFEN")
        src = inspect.getsource(KK.auswerten)
        pruef("flecken_rangliste_kurz(ctx, FL" in src and src.index("flecken_rangliste_kurz(ctx, FL") > src.index("finder_liste(ctx)"),
              "auswerten ruft flecken_rangliste_kurz nach finder_liste auf")
        lj = os.path.join(od, "audit", "abweichungen_liste.json"); kaus = os.path.join(w, "kaus"); os.makedirs(kaus)
        ctx = dict(R=os.path.dirname(T), repo=os.path.dirname(T), aus=kaus, t0=0, finder_liste=True, tiefenprobe=False)
        I = KK.flecken_rangliste_kurz(ctx, dict(json=lj))
        log = open(os.path.join(kaus, "kurzkette.log")).read()
        pruef(I.get("rc") == 0 and not I.get("fehler") and I.get("gruppen") == 4 and "flecken_rangliste:" in log and "FLECKEN-RANGLISTE:" in log,
              f"Stufe laeuft echt, Log-Zeilen im kurzkette.log ({I.get('zeile')})")
        E = dict(finder_liste=dict(json=lj), flecken_rangliste=I, eingabeverlust=dict(rc=0))
        fe = [x for x in KK.ausgaben_pruefen(ctx, E) if x.startswith("flecken_rangliste")]
        pruef(not fe, f"frisch per Inhalt -> nicht als fehlend ({fe})")
        J = json.load(open(lj)); J["befunde"][0]["schwere"] = 2.5; schreiben(lj, J)              # Finder-Liste geaendert -> Ausgabe veraltet
        fe = [x for x in KK.ausgaben_pruefen(ctx, E) if x.startswith("flecken_rangliste")]
        pruef(fe and "veraltet" in fe[0], f"Finder-Liste geaendert, Rangliste alt -> veraltet laut ({fe})")
        I2 = KK.flecken_rangliste_kurz(ctx, dict(json=lj), lauf_fn=lambda cmd, aus: 1)
        pruef(I2.get("fehler") and "FLECKEN-RANGLISTE FEHLER" in I2["zeile"] and "FLECKEN-RANGLISTE FEHLER" in open(os.path.join(kaus, "kurzkette.log")).read(),
              f"Werkzeugfehler -> laut im Log, kein Abbruch ({I2.get('zeile', '')[:120]})")
        def boom(cmd, aus): raise RuntimeError("absturz")
        I3 = KK.flecken_rangliste_kurz(ctx, dict(json=lj), lauf_fn=boom)
        pruef(I3.get("fehler") and "RuntimeError" in str(I3.get("rc")), f"Ausnahme im Werkzeug -> kein Abbruch, laut (rc {I3.get('rc')})")
        I4 = KK.flecken_rangliste_kurz(ctx, None)
        pruef("NICHT GELAUFEN" in I4["zeile"], f"ohne Finder-Liste -> laut NICHT GELAUFEN ({I4['zeile'][:80]})")
        fe = [x for x in KK.ausgaben_pruefen(ctx, dict(finder_liste=dict(json=lj), eingabeverlust=dict(rc=0))) if x.startswith("flecken_rangliste")]
        pruef(fe and "lief nie" in fe[0], f"Stufe nie aufgerufen -> ausgaben_fehlen ({fe})")
    print(f"test_flecken_rangliste: {len(F)} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
