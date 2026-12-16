#!/usr/bin/env python3
"""test_kamera_klasse_nachtrag.py - KET195 (16.12.2026, Kurzkette kurz_20261216_004625): fotokanten_tor.kameras_waehlen verwarf 512 von 964 Kameras
ohne sfm_guete.klasse, darunter ALLE Handyfotos 26./28./29.11. (Uhrfoto IMG_20261128_113957). Ursache als Klasse: SCHREIBER-FIX OHNE DATEN-NACHZUG -
kameras_zusatz speichert die Klasse erst seit 08.12. (f5990ae83), die K-Dateien der Zusatzordner sind aelter und tragen nur n_beob; ihr SfM-Netz
(<ordner>/sparse_handy/0, in kamera.quelle 'zusatz:<ordner> (...)') liegt noch da. Fix: Klasse beim Lesen aus DERSELBEN Reprojektionsguete
nachtragen (kamera_sfm_guete.guete, gleiche Schwellen wie kameras_zusatz seit 08.12.), nur wenn n_beob des Netzes = n_beob der K-Datei (gleiches Netz).
Erwartet (synthetisch, kamera_sfm_guete.guete ersetzt, ohne GPU/echte Daten, < 5 s):
  A  alter Zusatz-Eintrag (nur n_beob), Netz sagt 'gut', n_beob gleich      -> gewaehlt; Zaehlung nennt 'Klasse nachgetragen 1'
  B  Netz sagt 'grob'                                                        -> nicht gewaehlt (Klassenfilter), nicht mehr 'ohne Klasse'
  C  n_beob verschieden (anderes Netz als beim Schreiben)                    -> bleibt unbewertet (keine fremde Klasse)
  D  Netz fehlt                                                               -> bleibt unbewertet, laut gezaehlt
  E  ohne quelle 'zusatz:' (kamera_verfeinern)                                -> unveraendert unbewertet (Nullkontrolle)
  F  Nullkontrolle alter Code: ohne Nachtrag (RCPARK_KLASSE_NACHTRAG=0) wird A NICHT gewaehlt (= Verhalten vor KET195)
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_kamera_klasse_nachtrag.py"""
import os, sys, json, tempfile, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fotokanten_tor as FK, eingabe_zaehlung as EZ, kamera_sfm_guete as KG

fehler = []
def pruef(ok, t):
    print(("    ok   " if ok else "FEHLER  ") + t)
    if not ok: fehler.append(t)

with tempfile.TemporaryDirectory() as T:
    os.environ.pop("RCPARK_EINGABE_ZAEHLUNG", None); os.environ["RCPARK_KANTEN_GUETE"] = "0"
    od = os.path.join(T, "modelle", "obj"); mp = os.path.join(od, "messprotokoll"); fd = os.path.join(T, "daten", "obj", "fotos"); hd = os.path.join(T, "handy")
    zus = os.path.join(T, "zusatz_a", "lg"); sp = os.path.join(zus, "sparse_handy", "0")
    for d in (mp, fd, hd, sp, os.path.join(od, "audit")): os.makedirs(d)
    open(os.path.join(sp, "images.bin"), "wb").write(b"x")
    obj = dict(fotos_dir="daten/obj/fotos"); objp = os.path.join(od, "objekt.json"); json.dump(obj, open(objp, "w"))
    NETZ = {"IMG_a.jpg": dict(n_beob=300, rms_px=0.8, klasse="gut"), "IMG_b.jpg": dict(n_beob=300, rms_px=1.5, klasse="grob"),
            "IMG_c.jpg": dict(n_beob=280, rms_px=0.7, klasse="gut")}
    aufrufe = []
    def guete_attrappe(p, *a, **k):
        aufrufe.append(p); return NETZ if os.path.abspath(p) == os.path.abspath(sp) else {}
    KG.guete = guete_attrappe
    def k(nm, quelle=None, ordner=zus):
        bp = os.path.join(hd, nm + ".jpg"); open(bp, "wb").write(b"x")
        kk = dict(rvec=[0, 0, 0], t=[-10, 0, 0], f_px=1000, cx=500, cy=400, sfm_guete=dict(n_beob=300), bild_datei=bp, brennweite_quelle="zusatz")
        if quelle is None: kk["quelle"] = f"zusatz:{ordner} (kameras_zusatz.py: sparse_handy im SfM-Rahmen der Ausrichtung); Bildpixel x 1.0000"
        elif quelle: kk["quelle"] = quelle
        json.dump(dict(kamera=kk), open(os.path.join(mp, f"K-{nm}.json"), "w"))
    k("IMG_a"); k("IMG_b"); k("IMG_c"); k("IMG_d", ordner=os.path.join(T, "weg"))
    k("dl_verfeinert", quelle="kamera_verfeinern.py: 900 Inlier auf 3 Waenden")
    for nm in ("eigen__g1", "eigen__g2"):
        json.dump(dict(kamera=dict(rvec=[0, 0, 0], t=[-12, 0, 0], f_px=1000, cx=500, cy=400, sfm_guete=dict(klasse="gut", n_beob=400))), open(os.path.join(mp, f"K-{nm}.json"), "w"))
        open(os.path.join(fd, nm + ".jpg"), "wb").write(b"x")
    FK._ZUSATZ_GUETE.clear()
    with contextlib.redirect_stderr(io.StringIO()): L, n = FK.kameras_waehlen(objp, obj, T, 1000)
    nr = sorted(c["nr"] for c in L)
    pruef("IMG_a" in nr, f"A Zusatzkamera mit nachgetragener Klasse 'gut' gewaehlt ({nr})")
    pruef("IMG_b" not in nr, "B nachgetragen 'grob' -> Klassenfilter (nicht gewaehlt)")
    pruef("IMG_c" not in nr and "IMG_d" not in nr and "dl_verfeinert" not in nr, "C/D/E bleiben unbewertet (n_beob verschieden / Netz fehlt / keine Zusatzquelle)")
    pruef(next((c.get("klasse_quelle") for c in L if c["nr"] == "IMG_a"), None) == "nachtrag", "A Messgeraet-Kennung klasse_quelle='nachtrag' an der Kamera")
    jz = os.path.join(od, "audit", EZ.DATEI); st = json.load(open(jz))["stellen"]; v = st["fotokanten_tor.kameras_waehlen"]
    pruef("ohne Klasse 3" in v["grund"] and "Klasse nachgetragen 2" in v["grund"], f"Zaehlung: 3 ohne Klasse (C, D, E), 2 nachgetragen (A, B): {v['grund'][:160]}")
    pruef(len(aufrufe) == 1, f"Netz je Ordner nur einmal gelesen (Zwischenspeicher), Aufrufe {len(aufrufe)}")
    # F Nullkontrolle: Schalter aus = Verhalten vor KET195
    os.environ["RCPARK_KLASSE_NACHTRAG"] = "0"; FK._ZUSATZ_GUETE.clear()
    with contextlib.redirect_stderr(io.StringIO()): L0, _ = FK.kameras_waehlen(objp, obj, T, 1000)
    os.environ.pop("RCPARK_KLASSE_NACHTRAG")
    pruef(sorted(c["nr"] for c in L0) == ["eigen__g1", "eigen__g2"], f"F ohne Nachtrag nur die SfM-'gut'-Kameras (alter Stand: {sorted(c['nr'] for c in L0)})")

print("ERGEBNIS:", "alle Pruefungen bestanden" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
