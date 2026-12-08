#!/usr/bin/env python3
"""test_fotokanten_kamerawahl.py - Finder-Kameraquelle fotokanten_tor.kameras_waehlen (08.12.2026, Klasse STILLER EINGABEVERLUST).
Messung Kurzkette 1208: nur sfm_guete.klasse == 'gut', 512 Kameras ohne Klasse fielen STILL weg (426 Handy-Zusatzkameras: kamera_sfm_guete rechnete die
Klasse, kameras_zusatz speicherte nur n_beob; 86 von kamera_verfeinern abgeleitete ohne SfM-Beobachtungen). Zusatzkameras liegen nicht im fotos_dir
(kamera.bild_datei). Erwartet:
  A) Kamera 'gut' nur mit bild_datei wird gewaehlt (Rueckfall pfade.foto_aus_k wie flaeche_ortho/neben_details).
  B) Kamera ohne Klasse bleibt draussen (Regel: unbewertet = keine belegte Pose), aber LAUT gezaehlt: audit/eingabe_zaehlung.json
     'fotokanten_tor.kameras_waehlen' (verlust: unbewertet + ohne Foto) und '...klasse' (vorfilter: Klasse nicht zugelassen).
  C) Auswahl sonst bitgleich (gleiche Reihenfolge der 'gut'-Kameras mit Foto im fotos_dir).
Ohne echte Daten, < 5 s. Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_fotokanten_kamerawahl.py"""
import os, sys, json, tempfile, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fotokanten_tor as FK, eingabe_zaehlung as EZ

fehler = []


def alt_waehlen(objp, obj, root, n, gute=("gut",)):
    """Kopie von fotokanten_tor.kameras_waehlen vor dem 08.12.2026 (ohne teil) - Bezug fuer Bitgleichheit."""
    import glob, math, numpy as np, cv2
    od = os.path.dirname(os.path.abspath(objp)); L = []
    for kp in sorted(glob.glob(os.path.join(od, "messprotokoll", "K-*.json"))):
        k = json.load(open(kp)).get("kamera")
        if not k or "rvec" not in k or ((k.get("sfm_guete") or {}).get("klasse") not in gute): continue
        nr = os.path.basename(kp)[2:-5]; fd = os.path.join(root, obj["fotos_dir"]); fp = (glob.glob(os.path.join(fd, nr + "_*")) or glob.glob(os.path.join(fd, nr + ".*")))
        if not fp: continue
        R, _ = cv2.Rodrigues(np.array(k["rvec"], float)); C = -R.T @ np.array(k["t"], float); L.append(dict(nr=nr, az=math.degrees(math.atan2(C[1], C[0])) % 360))
    sek = {}
    for c in L: sek.setdefault(int(c["az"] // 30), []).append(c)
    for s_ in sek: sek[s_].sort(key=lambda c: c["nr"])
    aus = []; i = 0
    while len(aus) < n and any(sek.values()):
        for s_ in sorted(sek):
            if sek[s_] and len(aus) < n: j = (i * 7919) % len(sek[s_]); aus.append(sek[s_].pop(j))
        i += 1
    return aus, len(L)
def pruef(ok, t):
    print(("    ok   " if ok else "FEHLER  ") + t)
    if not ok: fehler.append(t)

with tempfile.TemporaryDirectory() as T:
    os.environ.pop("RCPARK_EINGABE_ZAEHLUNG", None)
    od = os.path.join(T, "modelle", "obj"); mp = os.path.join(od, "messprotokoll"); fd = os.path.join(T, "daten", "obj", "fotos"); hd = os.path.join(T, "handy")
    for d in (mp, fd, hd, os.path.join(od, "audit")): os.makedirs(d)
    obj = dict(fotos_dir="daten/obj/fotos"); objp = os.path.join(od, "objekt.json"); json.dump(obj, open(objp, "w"))
    def k(nm, klasse=None, bild_datei=None, x=10.0):
        kk = dict(rvec=[0, 0, 0], t=[-x, 0, 0], f_px=1000, cx=500, cy=400)
        if klasse: kk["sfm_guete"] = dict(klasse=klasse, n_beob=300)
        elif klasse is None and bild_datei: kk["sfm_guete"] = dict(n_beob=300)            # alter kameras_zusatz-Eintrag: nur n_beob
        if bild_datei: kk["bild_datei"] = bild_datei
        json.dump(dict(kamera=kk), open(os.path.join(mp, f"K-{nm}.json"), "w"))
    for nm in ("eigen__a", "eigen__b", "eigen__c"): k(nm, "gut"); open(os.path.join(fd, nm + ".jpg"), "wb").write(b"x")
    k("eigen__grob", "grob"); open(os.path.join(fd, "eigen__grob.jpg"), "wb").write(b"x")
    open(os.path.join(hd, "IMG_gut.jpg"), "wb").write(b"x"); k("IMG_gut", "gut", os.path.join(hd, "IMG_gut.jpg"))
    open(os.path.join(hd, "IMG_alt.jpg"), "wb").write(b"x"); k("IMG_alt", None, os.path.join(hd, "IMG_alt.jpg"))
    k("dl_abgeleitet", ""); open(os.path.join(fd, "dl_abgeleitet.jpg"), "wb").write(b"x")             # kamera_verfeinern: keine sfm_guete
    k("eigen__ohnefoto", "gut")
    err = io.StringIO()
    with contextlib.redirect_stderr(err): L, n = FK.kameras_waehlen(objp, obj, T, 1000)
    nr = sorted(c["nr"] for c in L)
    pruef(nr == ["IMG_gut", "eigen__a", "eigen__b", "eigen__c"] and n == 4, f"A/B Auswahl: gut mit Foto + gut mit bild_datei, ohne Klasse/grob/ohne Foto draussen ({nr}, n={n})")
    pruef(next(c["foto"] for c in L if c["nr"] == "IMG_gut") == os.path.join(hd, "IMG_gut.jpg"), "A Foto der Zusatzkamera = bild_datei")
    jz = os.path.join(od, "audit", EZ.DATEI); st = (json.load(open(jz)) if os.path.exists(jz) else {}).get("stellen", {})
    v = st.get("fotokanten_tor.kameras_waehlen") or {}; vf = st.get("fotokanten_tor.kameras_waehlen.klasse") or {}
    pruef(v.get("erwartet") == 7 and v.get("gefunden") == 4 and "ohne Klasse 2" in v.get("grund", "") and "ohne Foto 1" in v.get("grund", ""),
          f"B Verlust gezaehlt: 7 erwartet (gut + unbewertet), 4 gefunden ({ {x: v.get(x) for x in ('erwartet', 'gefunden', 'grund')} })")
    pruef(vf.get("art") == "vorfilter" and vf.get("erwartet") == 8 and vf.get("gefunden") == 7 and not vf.get("rot"),
          f"B Klassenfilter als Vorfilter gezaehlt, nicht rot ({ {x: vf.get(x) for x in ('erwartet', 'gefunden', 'rot')} })")
    pruef("WARNUNG EINGABEVERLUST fotokanten_tor.kameras_waehlen" in err.getvalue(), "B laut auf stderr")
    # C bitgleich: Stand ohne Zusatz-/unbewertete Kameras -> gleiche Liste und Reihenfolge wie der Code vor dem 08.12. (Vergleichsfunktion unten)
    for nm in ("IMG_gut", "IMG_alt", "dl_abgeleitet", "eigen__ohnefoto"): os.remove(os.path.join(mp, f"K-{nm}.json"))
    for i in range(20): k(f"eigen__z{i:02d}", "gut", x=5.0 + i); open(os.path.join(fd, f"eigen__z{i:02d}.jpg"), "wb").write(b"x")
    with contextlib.redirect_stderr(io.StringIO()): L2, n2 = FK.kameras_waehlen(objp, obj, T, 7)
    A2, na = alt_waehlen(objp, obj, T, 7)
    pruef([c["nr"] for c in L2] == [c["nr"] for c in A2] and n2 == na == 23, f"C bitgleich zum alten Code ({[c['nr'] for c in L2]})")

print("ERGEBNIS:", "alle Pruefungen bestanden" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
