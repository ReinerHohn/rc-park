#!/usr/bin/env python3
"""test_schwellen_beleg.py - rote Proben fuer das SCHWELLEN-TOR tools/schwellen_beleg.py und die Herleitungen vom 25.11.2026 (synthetisch, CPU, < 10 s).

Tor (temporaerer Baum tools/*.py + Register):
  1 neue Modulkopf-Dezimalkonstante ohne Registereintrag                  -> ROT 'ohne Registereintrag'
  2 Klasse C ohne Herleitung, nicht geduldet                              -> ROT
  3 Herleitung genannt, Funktion fehlt                                    -> ROT
  4 Wert weicht vom Register ab (Schwelle gelockert)                      -> ROT
  5 Altbestand gleicher Wert / Ganzzahl / klein geschrieben / in Funktion / test_*.py -> nicht gezaehlt
  6 Klasse B ohne Herleitung                                              -> Warnung, rc 0; Zeile 'feste Schwellen: A n, B n (davon hergeleitet m), C n ...'
  7 Altbestand mit GEAENDERTEM Wert                                       -> gilt als neu (ROT ohne Eintrag)
  8 Laufbericht: verschachtelter Block 'schwellen_herleitung' mit annahme -> unter lauf.annahme
  9 Arbeitsbaum selbst: Register vollstaendig (rc 0)
Herleitungen (je Gegenprobe/rote Probe):
  D dachflaeche kantenrauschen: Gerade + Rauschen 2 cm -> ~2 cm; Knick zaehlt nicht; < 8 Tripel -> None (Fallback ANNAHME); segmente_waehlen mit gewinn_m
  V ebenen_masse vorn_schwelle: Wandschicht bis 0,45 -> Schwelle 0,45 (nicht 0,4); ohne Band/Wand -> VORN_SCHWELLE mit ANNAHME
  N linien_bauteile ncc_nullschwelle: 95-%-Quantil der Null-Maxima; < 3 Werte -> None
  B boden_dgm1 tol_aus_daten: grosse Streuung -> groessere Toleranz; Bericht traegt schwellen_herleitung; vorgegebene --tol bleibt
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_schwellen_beleg.py
"""
import os, sys, json, tempfile, shutil, io, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import schwellen_beleg as SB
from pfade import temp_ordner

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def baum(dateien):
    d = temp_ordner("test_schwellen_"); os.makedirs(os.path.join(d, "tools"))
    for n, t in dateien.items(): open(os.path.join(d, "tools", n), "w").write(t)
    return d


def tor():
    src = {"alt.py": "ALT = 0.5\nGANZ = 3\nklein = 0.7\ndef f():\n    INNEN = 0.9\n",
           "neu.py": "NEU_C = 0.25\nNEU_B = 0.1\nNEU_A = 3.0\nA1, A2 = 0.2, 0.3\ndef herl(x): return x\n",
           "test_x.py": "TESTWERT = 0.123\n"}
    d = baum(src)
    try:
        R = dict(altbestand={"tools/alt.py:ALT": 0.5}, eintraege={}, weitere=[])
        E = SB.pruefen(d, R); ks = {z["schluessel"] for z in E["neu"]}
        pruef(ks == {"tools/neu.py:NEU_C", "tools/neu.py:NEU_B", "tools/neu.py:NEU_A", "tools/neu.py:A1", "tools/neu.py:A2"}, f"(1/5) gescannt nur neue Modulkopf-Dezimalkonstanten: {sorted(ks)}")
        pruef(len(E["rot"]) == 5 and all("ohne Registereintrag" in r for r in E["rot"]), f"(1) ROT ohne Registereintrag: {len(E['rot'])}")
        ein = {"tools/neu.py:NEU_A": dict(klasse="A", wert=3.0, beleg="Def."), "tools/neu.py:A1": dict(klasse="A", wert=0.2, beleg="x"), "tools/neu.py:A2": dict(klasse="A", wert=0.3, beleg="x"),
               "tools/neu.py:NEU_B": dict(klasse="B", wert=0.1, beleg="sollte aus Daten"), "tools/neu.py:NEU_C": dict(klasse="C", wert=0.25, beleg="baut")}
        R["eintraege"] = json.loads(json.dumps(ein)); E = SB.pruefen(d, R)
        pruef(len(E["rot"]) == 1 and "Klasse C" in E["rot"][0], f"(2) ROT C ohne Herleitung: {E['rot']}")
        R["eintraege"]["tools/neu.py:NEU_C"]["herleitung"] = "tools/neu.py:fehlt"; E = SB.pruefen(d, R)
        pruef(len(E["rot"]) == 1 and "nicht gefunden" in E["rot"][0], f"(3) ROT Herleitung fehlt: {E['rot']}")
        R["eintraege"]["tools/neu.py:NEU_C"]["herleitung"] = "tools/neu.py:herl"; E = SB.pruefen(d, R)
        pruef(not E["rot"] and any("NEU_B" in w for w in E["warnung"]), f"(6) gruen, B ohne Herleitung = Warnung: rot {E['rot']}, Warnungen {len(E['warnung'])}")
        pruef(E["zeile"].startswith("feste Schwellen: A 3, B 1 (davon hergeleitet 0), C 1 (davon hergeleitet 1)"), f"(6) Zeile: {E['zeile']}")
        R["eintraege"]["tools/neu.py:NEU_C"]["wert"] = 0.2; E = SB.pruefen(d, R)
        pruef(len(E["rot"]) == 1 and "weicht vom Register ab" in E["rot"][0], f"(4) ROT Wert geaendert: {E['rot']}")
        R["eintraege"]["tools/neu.py:NEU_C"]["wert"] = 0.25; R["eintraege"]["tools/neu.py:NEU_C"].pop("herleitung"); R["eintraege"]["tools/neu.py:NEU_C"]["geduldet"] = "Bestand"
        E = SB.pruefen(d, R); pruef(not E["rot"] and E["zaehler"]["C"] == 1 and E["zaehler"]["C_hergeleitet"] == 0, f"geduldet: nicht rot, gezaehlt {E['zaehler']}")
        open(os.path.join(d, "tools", "alt.py"), "w").write("ALT = 0.6\nGANZ = 3\n"); E = SB.pruefen(d, R)
        pruef(any("tools/alt.py:ALT" in r and "vorher 0.5" in r for r in E["rot"]), f"(7) Altbestand mit geaendertem Wert = neu: {E['rot'][:1]}")
        # (8) Laufbericht
        au = os.path.join(d, "obj", "audit"); os.makedirs(au); open(os.path.join(d, "obj", "objekt.json"), "w").write("{}")
        json.dump(dict(f00=dict(kanten_mass=dict(schwellen_herleitung=[SB.herleitung_eintrag("X", 0.4, "", 0.4, "nicht messbar")]))), open(os.path.join(au, "a.json"), "w"))
        json.dump(dict(schwellen_herleitung=[SB.herleitung_eintrag("Y", 0.03, "Kantenrauschen", 0.03, None)]), open(os.path.join(au, "b.json"), "w"))
        open(os.path.join(d, "tools", "alt.py"), "w").write("ALT = 0.5\n"); json.dump({k: v for k, v in R.items()}, open(os.path.join(d, "reg.json"), "w"))
        with contextlib.redirect_stdout(io.StringIO()) as o: rc = SB.main([os.path.join(d, "obj", "objekt.json"), "--register", os.path.join(d, "reg.json"), "--wurzel", d])
        J = json.load(open(os.path.join(au, "schwellen_beleg.json")))
        pruef(rc == 0 and [e["name"] for e in J["lauf"]["annahme"]] == ["X"] and [e["name"] for e in J["lauf"]["hergeleitet"]] == ["Y"] and "ANNAHME" in J["lauf"]["annahme"][0]["quelle"],
              f"(8) Laufbericht: annahme {[e['name'] for e in J['lauf']['annahme']]}, hergeleitet {[e['name'] for e in J['lauf']['hergeleitet']]}, rc {rc}")
        pruef("ANNAHME-Fallback 1" in o.getvalue().splitlines()[0], f"(8) Zeile nennt den Fallback: {o.getvalue().splitlines()[0][-60:]}")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    E = SB.pruefen(os.path.dirname(HIER), SB.lade_register(SB.REGISTER))
    pruef(not E["rot"], f"(9) Arbeitsbaum: Register vollstaendig - {E['zeile']}" + (f" ROT {E['rot'][:2]}" if E["rot"] else ""))


def herleitungen():
    import numpy as np
    rng = np.random.default_rng(5)
    import dachflaeche_aus_umriss as DF
    zs = np.round(np.arange(38.0, 46.0, 0.1), 2); h = np.where(zs < 41.0, 3.0 - 0.8 * (zs - 38.0), 3.0 - 2.4 - 0.4 * (zs - 41.0))     # Knick bei 41
    hz = {float(z): float(v + rng.normal(0, 0.02)) for z, v in zip(zs, h)}
    s = DF.kantenrauschen(hz); pruef(s is not None and 0.014 <= s <= 0.028, f"(D) Kantenrauschen Gerade+Knick+2 cm Rauschen: {s}")
    s0 = DF.kantenrauschen({float(z): float(v) for z, v in zip(zs, h)}); pruef(s0 is not None and s0 < 0.002, f"(D) ohne Rauschen ~0 (Knick zaehlt nicht): {s0}")
    pruef(DF.kantenrauschen({float(z): 1.0 for z in zs[:6]}) is None, "ROT (D) < 8 Tripel -> None (Aufrufer nimmt SEG_GEWINN_M als ANNAHME)")
    g, q = DF.gewinn_aus_foto({float(z): 1.0 for z in zs[:6]}); pruef(g is None and "nicht messbar" in q, f"(D) gewinn_aus_foto ohne Rauschen-Messung -> Fallback: {q}")
    erg = {1: ([(0, 0), (1, 1)], 0.20), 2: ([(0, 0), (0.5, 0.5), (1, 1)], 0.15)}; ev = (None,) * 7
    DF.knoten_guard = lambda *a: None
    pruef(DF.segmente_waehlen(erg, ev, None, gewinn_m=0.03) == 2 and DF.segmente_waehlen(erg, ev, None, gewinn_m=0.06) == 1,
          "(D) segmente_waehlen: Gewinn 5 cm reicht bei Rauschen 3 cm, nicht bei 6 cm")
    import ebenen_masse as EM
    w = np.r_[rng.uniform(0.40, 2.0, 3000), rng.uniform(-0.1, 0.45, 3000)]; vb = np.r_[np.ones(3000, bool), np.zeros(3000, bool)]
    v, q, a = EM.vorn_schwelle(dict(w=0.8, w_wand=-0.4, band=0.8), w, vb); pruef(a is None and 0.44 <= v <= 0.451, f"(V) Front-Schwelle aus der Wandschicht {v} ({q})")
    v2, q2, a2 = EM.vorn_schwelle({}, w[:100], vb[:100]); pruef(a2 is not None and v2 == EM.VORN_SCHWELLE, f"ROT (V) ohne Band/Wandschicht -> ANNAHME {v2} ({a2})")
    import linien_bauteile as LB
    t, q = LB.ncc_nullschwelle([0.2, 0.3, 0.4, 0.5, 0.9]); pruef(t is not None and 0.75 <= t <= 0.9, f"(N) Nullkontrolle 95-%-Quantil: {t}")
    pruef(LB.ncc_nullschwelle([0.3, 0.4])[0] is None, "ROT (N) < 3 Null-Fenster -> None (MIN_NCC als ANNAHME)")
    import boden_dgm1 as BD
    Z1 = [(i, 0, 0.1 + 0.01 * ((i % 5) - 2)) for i in range(40)]; Z2 = [(i, 0, 0.1 + 0.3 * ((i % 5) - 2)) for i in range(40)]
    E1, _ = BD.bericht(Z1); E2, _ = BD.bericht(Z2); E3, _ = BD.bericht(Z1, tol=0.5)
    pruef(E1["tol_m"] < E2["tol_m"] and E1["schwellen_herleitung"][0]["annahme"] is False and abs(E1["tol_m"] - 0.225) < 0.01, f"(B) z-Null-Toleranz aus den Daten: ruhig {E1['tol_m']}, streuend {E2['tol_m']}")
    pruef(E3["tol_m"] == 0.5 and "vorgegeben" in E3["schwellen_herleitung"][0]["quelle"], f"(B) --tol vorgegeben bleibt: {E3['tol_m']}")


if __name__ == "__main__":
    tor(); herleitungen()
    print("ERGEBNIS:", "alle Pruefungen bestanden" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
