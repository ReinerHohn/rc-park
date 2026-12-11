#!/usr/bin/env python3
"""test_bogen_gewaende_parallel.py - Planschritt P-J 11.12.2026 (Abweichungsliste Rang 1): Sued-Torbogen f01 in der Kette fast RUND (Kaempfer 4,00, Scheitel 6,28),
im Foto ein Spitzbogen mit Scheitel 6,84 (foto_mass M-commons_orig2__218-001, 7 Fotos, LOO-Spanne 0,006 m).
Verwandt: tools/test_tor_gewaende_abschluss.py (TOR41, gleiche Stelle, Abschluss-Beleg), tools/test_kette_1122c.py Teil B (echte Fase Nord).

Ursache (Klasse): oeffnungen_aus_kanten.gewaende_waehlen nahm eine 'zweite parallele Kante' 0,18 m innen als Gewaende an und baute DEREN EIGENEN Ausgleich
als lichte Oeffnung - der war am Scheitel 0,37 m unter dem parallel versetzten Umriss (seitlich 0,19, Scheitel 0,56 m Abstand zur Aussenkante): keine Fase,
sondern die Hinterkante der Stirnlaibung (Parallaxe, Fotos von unten). Die eigentliche Bogenkante (99 % belegt, Rest 0,02 m) lief nur als 'aussenmass'.
Regel: Gewaende = rundum gleiche Breite -> eigener Ausgleich am Scheitel <= GEWAENDE_PARALLEL_M neben dem versetzten Umriss.
Dazu: Fotobeleg JE EINZELFOTO (einzelfoto_beleg) -> gestalt_quelle der Oeffnung (vorher keine: Bauweise 'katalog').
Proben (echte Zahlen Lauf kurz_20261210_230349, Diagnose /media/oem/rcdaten/tmp/sued_bogen_1211):
  1 f01 Sued: Kandidat g -0,18 (Beleg 0,36 / Abschluss 0,26, Ruecksprung links) verworfen -> lichte Oeffnung = Bogenkante 4,748 / Scheitel 6,841 (ROT alter Code: 4,367 / 6,284)
  2 f00 Nord (Abweichung 0,059 m): die Parallel-Regel allein laesst sie durch -> 4,398 (am 11.12. widerlegt als Fase, s. 7)
  3 parallel_abweichung f01 0,371 / f00 0,059 m (Massliste-Schreibweise kaempfer/scheitel geht auch)
  4 einzelfoto_beleg synthetisch: 3 Orthos zeigen den Spitzbogen, 1 einen Rundbogen, 1 sieht ihn nicht -> 3 belegt von 4 sehenden
  5 gestalt_aus_einzelfotos -> gueltige gestalt_quelle (oeffnungen_bogen); ohne Beleg None
  7 (11.12. Nord-Torbogen f00) zweite Kante braucht ihre Formfamilie je Einzelfoto (>= FOTOS_MIN, >= FOTOS_MIN_ANTEIL der sehenden): f00 1 von 29 -> kein Gewaende,
    lichte Oeffnung = Stirnbogen 5,206 / 7,131 (ROT alter Code 4,398 / 6,652); 9 von 29 -> bleibt; ohne Einzelfotos -> keins. Teil 2 prueft nur noch die Parallel-Regel.
Aufruf: python3 -I tools/test_bogen_gewaende_parallel.py (numpy/scipy/cv2 -> /media/oem/scan/venv-seg/bin/python; < 10 s). OEFFNUNGEN_MODUL=<pfad.py> = Rot-Probe alter Code.
"""
import sys, os, importlib.util
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
_m = os.environ.get("OEFFNUNGEN_MODUL")
if _m:
    _s = importlib.util.spec_from_file_location("oeffnungen_aus_kanten", _m); O = importlib.util.module_from_spec(_s); _s.loader.exec_module(O)
else:
    import oeffnungen_aus_kanten as O
F_ = 0


def pruef(ok, t):
    global F_
    print(("  ok     " if ok else "  FEHLER ") + t); F_ += not ok


def kante(u, t): return dict(quelle="einzelfotos", u=u, tiefe=t, tiefe_tol=0.05, fotos=6, rest=0.01)


# echte Zahlen (oeffnungen_kanten.json + Diagnose diag_zweit.py, 11.12.2026)
S01 = dict(form="spitzbogen", uL=-2.562, uR=2.186, zk=3.800, h=3.041)
I01 = dict(form="spitzbogen", uL=-2.364, uR=2.003, zk=3.997, h=2.287)
S00 = dict(form="spitzbogen", uL=-2.359, uR=2.847, zk=3.912, h=3.219)
I00 = dict(form="spitzbogen", uL=-1.961, uR=2.437, zk=3.813, h=2.839)


def waehle(s, innen, g, beleg, abschluss, untergrund, streuung):
    q = {"links": [[kante(s["uL"], 0.0), kante(innen["uL"], 0.4)]], "rechts": [[]]}           # Ruecksprung links belegt (wie im Lauf)
    try: zw, gg, gp = O.gewaende_waehlen(dict(s), [(g, beleg, (dict(innen), beleg, abschluss))], untergrund, q, streuung)
    except TypeError: zw, gg, gp = O.gewaende_waehlen(dict(s), [(g, beleg, (dict(innen), beleg, abschluss))], untergrund, q)
    si = zw[0] if (zw and gg < 0) else s
    return round(si["uR"] - si["uL"], 3), round(si["zk"] + si["h"], 3), gp


b, zs, gp = waehle(S01, I01, -0.18, 0.36, 0.26, 0.099, 0.03)
pruef(abs(b - 4.748) < 0.005 and abs(zs - 6.841) < 0.005, f"1 f01 Sued: lichte Oeffnung {b} / Scheitel {zs} (soll 4,748 / 6,841 = Bogenkante; alt 4,367 / 6,284), geprueft {gp}")
b, zs, gp = waehle(S00, I00, -0.41, 0.32, 0.16, 0.111, 0.03)
pruef(abs(b - 4.398) < 0.005, f"2 f00 Nord: parallel (0,059) allein laesst die zweite Kante durch: lichte Weite {b} / Scheitel {zs} (soll 4,398 / 6,652; ob sie ein Gewaende ist, entscheidet Teil 7), geprueft {gp}")


def waehle_einzel(s, innen, g, beleg, abschluss, untergrund, streuung, eb):
    """wie waehle, dazu Fotobeleg der zweiten Kante je Einzelfoto (einzel = Funktion Umriss -> einzelfoto_beleg). Alter Code kennt 'einzel' nicht -> ohne (Rot-Probe)."""
    q = {"links": [[kante(s["uL"], 0.0), kante(innen["uL"], 0.4)]], "rechts": [[]]}
    k = [(g, beleg, (dict(innen), beleg, abschluss))]
    try: zw, gg, gp = O.gewaende_waehlen(dict(s), k, untergrund, q, streuung, einzel=lambda u_: eb)
    except TypeError: zw, gg, gp = O.gewaende_waehlen(dict(s), k, untergrund, q, streuung)
    si = zw[0] if (zw and gg < 0) else s
    return round(si["uR"] - si["uL"], 3), round(si["zk"] + si["h"], 3), gp


# 7 (P-J 11.12.2026 Nord-Torbogen f00, Nachprobe Fleck 39 'abweichung 0,405', Ring 0,48 m unter dem Stirnbogen): echte Zahlen des Laufs kurz_20261211_022704 -
#   zweite Kante je Einzelfoto 1 von 29 sehenden belegt (Mosaik/Mittelbild 0,32/0,16) -> kein Gewaende, lichte Oeffnung = Stirnbogenkante 5,206 / 7,131 (ROT alter Code 4,398 / 6,652);
#   Gegenprobe: zweite Kante in 9 von 29 Einzelfotos (>= 3 und >= 1/4) -> Gewaende bleibt 4,398.
b, zs, gp = waehle_einzel(S00, I00, -0.41, 0.32, 0.16, 0.111, 0.03, dict(fotos=["eigen__IMG_20261106_113142"], gesehen=29))
pruef(abs(b - 5.206) < 0.005 and abs(zs - 7.131) < 0.005, f"7a f00 Nord zweite Kante 1 von 29 Einzelfotos: lichte Oeffnung {b} / Scheitel {zs} (soll 5,206 / 7,131 = Stirnbogenkante; alt 4,398 / 6,652), geprueft {gp}")
b, zs, gp = waehle_einzel(S00, I00, -0.41, 0.32, 0.16, 0.111, 0.03, dict(fotos=[f"f{i}" for i in range(9)], gesehen=29))
pruef(abs(b - 4.398) < 0.005, f"7b Gegenprobe zweite Kante 9 von 29 Einzelfotos: Gewaende bleibt, lichte Weite {b} (soll 4,398)")
b, zs, gp = waehle_einzel(S00, I00, -0.41, 0.32, 0.16, 0.111, 0.03, None)
pruef(abs(b - 5.206) < 0.005, f"7c ohne Einzelfotos (einzelfoto_beleg None) kein Gewaende: lichte Weite {b} (soll 5,206)")
if hasattr(O, "parallel_abweichung"):
    p1, p0 = O.parallel_abweichung(S01, I01, -0.18), O.parallel_abweichung(S00, I00, -0.41)
    p2 = O.parallel_abweichung(dict(uL=-2.562, uR=2.186, kaempfer=3.800, scheitel=6.841), dict(uL=-2.364, uR=2.003, kaempfer=3.997, scheitel=6.284), -0.18)
    pruef(abs(p1 - 0.371) < 0.01 and abs(p0 - 0.059) < 0.01 and abs(p2 - p1) < 1e-6 and p1 > O.GEWAENDE_PARALLEL_M > p0,
          f"3 parallel_abweichung f01 {p1:.3f} > Grenze {O.GEWAENDE_PARALLEL_M:.3f} > f00 {p0:.3f} (Massliste {p2:.3f})")
else:
    pruef(False, "3 parallel_abweichung fehlt")


def synth_wand(formen):
    """Wandbild 1 cm, Wand hell (180) mit Bogenoeffnung dunkel (30) je Einzelfoto; Form 'spitz' = S01-Umriss, 'rund' = Halbkreis gleicher Breite, None = nicht gesehen."""
    import cv2
    zl = 0.01; u0, z1 = -4.0, 9.0; Wp, Hp = 800, 900
    F = dict(id="f99", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], raster=dict(u0=u0, z1=z1, zelle=zl))
    e = dict(id="f99_wand", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], w=0.0)
    def bild(form):
        g = np.full((Hp, Wp), 180, np.uint8)
        if form is None: g[:] = 0; return g
        s_ = dict(S01) if form == "spitz" else dict(S01, form="rundbogen", h=0.5 * (S01["uR"] - S01["uL"]))
        M, teil = O.umriss(s_["uL"], s_["uR"], s_["zk"], s_["h"], 0.0, schritt=0.005)
        top = M[teil == 2]; poly = np.vstack([[s_["uL"], 0.0], top, [s_["uR"], 0.0]])
        px = np.c_[(poly[:, 0] - u0) / zl, (z1 - poly[:, 1]) / zl].astype(np.int32)
        cv2.fillPoly(g, [px], 30); return g
    ein = [(f"foto{i}", bild(f), np.array([0.0, -20.0, 1.6])) for i, f in enumerate(formen)]
    return O.wandbild_aus(F, bild("spitz").astype(np.float32), e, ein)


if hasattr(O, "einzelfoto_beleg"):
    W = synth_wand(["spitz", "spitz", "rund", "spitz", None])
    eb = O.einzelfoto_beleg(W, dict(S01), "spitzbogen", 0.0)
    pruef(eb is not None and sorted(eb["fotos"]) == ["foto0", "foto1", "foto3"] and eb["gesehen"] == 4,
          f"4 einzelfoto_beleg: belegt {None if eb is None else eb['fotos']} von {None if eb is None else eb['gesehen']} sehenden (soll foto0/1/3 von 4), je Foto {None if eb is None else eb['je_foto']}")
    import gestalt_quelle as GQ
    o = dict(id="f99_wand_o0", form="spitzbogen", breite=dict(wert=4.748), kaempfer=dict(wert=3.8), scheitel=dict(wert=6.841), einzelfoto_beleg=dict(innen=eb, aussen=None))
    gq = O.gestalt_aus_einzelfotos(o, "f99"); ok_, grund_ = GQ.gueltig(gq)
    gq0 = O.gestalt_aus_einzelfotos(dict(o, einzelfoto_beleg=dict(innen=None, aussen=None)), "f99")
    pruef(ok_ and gq["werkzeug"] == "oeffnungen_bogen" and gq["n_fotos"] == 3 and gq0 is None, f"5 gestalt_quelle: {grund_}; ohne Beleg {gq0}")
else:
    pruef(False, "4 einzelfoto_beleg fehlt"); pruef(False, "5 gestalt_aus_einzelfotos fehlt")


def ring_probe(n_ring, n_ohne):
    """6 bogen_gewaende.steinring_messen: Nenner der Mehrheit = Einzelfotos, die den Bogen SEHEN (nicht nur die mit Ring). Hilfsfunktionen ersetzt (synthetisch)."""
    _bm = os.environ.get("BOGEN_GEWAENDE_MODUL")
    if _bm:
        _s = importlib.util.spec_from_file_location("bogen_gewaende", _bm); BG = importlib.util.module_from_spec(_s); _s.loader.exec_module(BG)
    else:
        import bogen_gewaende as BG
    nsp = 80; S = np.zeros((20, nsp, 3), np.uint8); Q = np.c_[np.zeros(nsp), np.full(nsp, 6.0)]; teil = np.array(["oben"] * nsp)
    BG.abrollen = lambda *a, **k: (S, np.ones((20, nsp)), Q, None, teil, None)
    BG.ausrichten = lambda *a, **k: (0.0, 0.0, 0.5)
    BG.rahmenstufe_messen = lambda *a, **k: None
    folge = iter([dict(innen=0.81, aussen=0.97)] + [dict(innen=0.81, aussen=0.97)] * n_ring + [dict(fehler="kein Ring")] * n_ohne)
    BG.steinring_streifen = lambda *a, **k: next(folge)
    ref = np.zeros((10, 10, 3), np.uint8); ein = [(f"f{i}", ref.copy()) for i in range(n_ring + n_ohne)]
    return BG.steinring_messen(ref, ein, dict(u0=0.0, z1=9.0, zelle=0.01), dict(unten=3.8), dict(aussen=0.38, innen=0.09))


E5, B5 = ring_probe(5, 24); E9, B9 = ring_probe(9, 3)
pruef(E5 is None and E9 is not None and E9["fotos_gesehen"] == 12,
      f"6 Steinring 5 mit Ring / 24 sehen ohne -> {'nicht gebaut' if E5 is None else 'GEBAUT ' + str(E5['fotos']) + ' von ' + str(E5['fotos_gesehen'])} (soll nicht gebaut; Sued-Tor 11.12.); 9 von 12 -> {None if E9 is None else E9['fotos_gesehen']}")
print(f"test_bogen_gewaende_parallel: {F_} Fehler"); sys.exit(1 if F_ else 0)
