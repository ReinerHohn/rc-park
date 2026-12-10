#!/usr/bin/env python3
"""test_traufband_phasen.py - TOR132 (09.12.2026): Kanten-Tiefe darf nicht an der RASTERPHASE haengen (tools/traufband_kanten.phasen_vereinen + main).
Befund: Lauf kurz_20261209_121041, Sued (-x) Laufgang: Rueckwand w -0,66 / Decke 37,39 statt main1206d ~0,96 / 38,0 (Bestenliste 109,5 m schlechter).
Ursache-Klasse: traufband_kanten trianguliert auf EINEM z-Raster (Ursprung = Wandkopf der Massliste). 1,2 cm anderer Wandkopf (37,633 statt 37,621)
verschiebt das Raster -> andere Konsensspitzen -> dieselbe Kante (37,39/-0,66) ist einmal eindeutig, einmal 'tiefe_mehrdeutig' (Nebenspitze -1,08),
eine zweite Rueckwandkante (37,80/-1,12) erscheint nur in den anderen Phasen. Wer nach n_kam waehlt (bauteile.umgang_ruecksprung_aus_kanten), kippt.
Fix: Konsens auf PHASEN Rasterphasen, Kanten ueber die Phasen zusammenfassen (phasen_vereinen): Tiefenspanne ueber alle Phasen (> W_SPANNE = mehrdeutig),
Kante nur in der Minderheit der Phasen = phasen_instabil (Tiefe unbewiesen).
  A ECHT (rot vorher): Phasen-Listen aller 4 Waende des Laufs -> -x Rueckwand nicht mehr 0,66/37,39, sondern die in 2 von 3 Phasen stabile Kante (~1,1 / ~37,8), eigene Kante
  B Gegenprobe ECHT: +x (1,20/38,07) und -y (1,40/38,07) bleiben (< 0,1 m), +y < 0,15 m
  C Phasen-Invarianz ECHT: jede der 3 Phasen als Bezug -> -x-Ergebnis gleich (< 0,1 m); vorher (nur eine Phase) 0,66 vs 1,10
  D Gegenprobe synthetisch: saubere Kanten (Strasse + Berg) -> in allen Phasen stabil, nichts markiert, Werte = Phase 0
  E Minderheitskante synthetisch -> phasen_instabil + tiefe_mehrdeutig, sichtbarer Grund; Zaehler im Ergebnis
  F Quelltext: phasen_vereinen ohne Zahlliterale ausser 0/1/2 (Schwellen nur als Parameter/Register)
  G Laufzeit: main() mit gemockten Kameras/Karten rechnet PHASEN Raster und schreibt 'phasen' + Markierung in die JSON
Werte sind Mess-/Testgeometrie, kein Sollwert. < 10 s."""
import os, sys, json, re, inspect, tempfile, copy
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import traufband_kanten as TK
import bauteile as BT

fehler = []
PV = getattr(TK, "phasen_vereinen", None)
if PV is None: fehler.append("phasen_vereinen fehlt in traufband_kanten (Kanten haengen an EINER Rasterphase)")

D = json.load(open(os.path.join(H, "testdaten", "tor132_traufband_phasen.json")))
KAMS = {"-y": 52, "+x": 43, "+y": 29, "-x": 61}                                  # Kameras je Wand im Lauf (traufband_kanten.json)
ECKEN = [[-7.68, 8.931], [3.915, 9.262], [3.554, 21.424], [-8.206, 20.947]]      # umgang_auto.json des Laufs
Z_LO, Z_HI = 36.0 + BT.UMGANG_KANTE_DZ, 37.62 + 0.6                                # Band wie bauteile.umgang_aus_json im Lauf (z0 36,00, Oberkante 37,62 + STIRN_MAX)


def ruecksprung(tbk):
    tl, dl, nz, gem = BT.umgang_ruecksprung_aus_kanten(tbk, ECKEN, Z_LO, Z_HI)
    return gem, nz


def tbk_aus(phasen_folge):
    w_ = []
    for s, P in D["waende"].items():
        listen = [copy.deepcopy(P[p]) for p in phasen_folge]
        w_.append(dict(seite=s, kameras=KAMS[s], kanten=PV(listen) if PV else listen[0]))
    return dict(waende=w_)


# vorher: nur Phase 0 (= audit/traufband_kanten.json des Laufs)
alt = dict(waende=[dict(seite=s, kameras=KAMS[s], kanten=P["0.0"]) for s, P in D["waende"].items()])
g_alt, _ = ruecksprung(alt)
# Ausgangslage im Lauf (alte Wahl 'meiste Kameras' auf Phase 0): -x 0,66/37,39 (n 34) - hier nachgerechnet, ohne die Wahl im Code zu benutzen
c_ = [k for w in alt["waende"] if w["seite"] == "-x" for k in w["kanten"] if k.get("belegt") and not k.get("tiefe_mehrdeutig") and float(k["w"]) <= -BT.UMGANG_RUECK_W_MIN and Z_LO <= k["z"] <= Z_HI]
k_alt = max(c_, key=lambda q: q["n_kam"])
if not (abs(k_alt["w"] + 0.656) < 0.01 and abs(k_alt["z"] - 37.39) < 0.01): fehler.append(f"Ausgangslage nicht nachgestellt: -x {k_alt}")
g_alt2, _ = ruecksprung(dict(waende=[dict(seite=s, kameras=KAMS[s], kanten=P["-0.012"]) for s, P in D["waende"].items()]))
# KLASSE belegt: eine einzelne Rasterphase liefert je nach Phase eine andere -x-Rueckwand (Phase 0 vs -0,012) - ohne Vereinen nicht phasenfest
if abs(g_alt["-x"]["tiefe"] - g_alt2["-x"]["tiefe"]) <= 0.1 and abs(g_alt["-x"]["decke"] - g_alt2["-x"]["decke"]) <= 0.1:
    fehler.append(f"Ausgangslage: Einzelphasen geben dieselbe -x-Rueckwand ({g_alt['-x']} / {g_alt2['-x']}) - Klasse nicht nachgestellt")

if PV:
    # A
    g, nz = ruecksprung(tbk_aus(["0.0", "0.0125", "-0.012"]))
    mx = g.get("-x")
    if not mx: fehler.append(f"A -x ohne eigene Rueckwandkante: {nz}")
    elif not (mx["tiefe"] >= 0.9 and mx["decke"] >= 37.7): fehler.append(f"A -x weiter Phantom 0,66/37,39: {mx}")
    # B
    for s, (t0, d0, tol) in {"+x": (1.204, 38.07, 0.1), "-y": (1.403, 38.07, 0.1)}.items():
        v = g.get(s)
        if not v or abs(v["tiefe"] - t0) > tol or abs(v["decke"] - d0) > tol: fehler.append(f"B Gegenprobe {s}: {v} statt {t0}/{d0}")
    # B2 +y (29 Kameras, nur Strasse): Phase 0 37,65/-0,552 lag 2 mm hinter UMGANG_RUECK_W_MIN 0,55; ueber 3 Phasen Medoid 37,55/-0,51 -> KEINE eigene
    # Rueckwand (ehrlich, sichtbarer Grund in den Notizen), keine erfundene Tiefe
    if g.get("+y") is not None and abs(g["+y"]["tiefe"] - 0.552) > 0.15: fehler.append(f"B2 +y mit fremder Tiefe {g['+y']}")
    if g.get("+y") is None and not any(n_.startswith("+y: keine eindeutige Rueckwand") for n_ in nz): fehler.append(f"B2 +y ohne Grund: {nz}")
    # A2 Raehm (Oeffnungs-Oberkante) Sued: Kante 37,16-37,24 trianguliert je Phase -0,09 / -0,33 / -1,08 -> kein Raehm aus unbewiesener Tiefe (Lauf: 0,46 = Oberkante 37,16);
    #    Gegenprobe Schwelle +x/-y unveraendert gegen Phase 0
    ru0, ro0, _ = BT.umgang_riegel_aus_kanten(alt, ECKEN, 36.0, 37.62, 0.25)
    for folge in (["0.0", "0.0125", "-0.012"], ["-0.012", "0.0", "0.0125"]):
        ru, ro, nzr = BT.umgang_riegel_aus_kanten(tbk_aus(folge), ECKEN, 36.0, 37.62, 0.25)
        if ro[3] > 0: fehler.append(f"A2 Sued-Raehm {ro[3]} aus phasen-uneiniger Kante ({folge[0]}): {nzr[3]}")
        for i_, s_ in ((0, "-y"), (1, "+x")):
            if abs(ru[i_] - ru0[i_]) > 0.05: fehler.append(f"A2 Gegenprobe Schwelle {s_} {ru0[i_]} -> {ru[i_]} ({folge[0]})")
    if ro0[3] < 0.4: fehler.append(f"A2 Ausgangslage Sued-Raehm {ro0[3]} nicht nachgestellt (Lauf 0,46)")
    # C
    res = []
    for folge in (["0.0", "0.0125", "-0.012"], ["0.0125", "-0.012", "0.0"], ["-0.012", "0.0", "0.0125"]):
        gx, _ = ruecksprung(tbk_aus(folge)); res.append(gx.get("-x"))
    if any(r is None for r in res) or max(r["tiefe"] for r in res) - min(r["tiefe"] for r in res) > 0.1 or max(r["decke"] for r in res) - min(r["decke"] for r in res) > 0.1:
        fehler.append(f"C Phasen-Invarianz verletzt: {res} (vorher eine Phase: {g_alt['-x']['tiefe']} vs {g_alt2['-x']['tiefe']})")

    # D synthetisch sauber (Generator wie test_traufband_kanten)
    ws = np.arange(-1.2, 1.6001, 0.05)
    KANTEN = [(0.97, 37.71, -1), (-1.0, 37.0, 1), (0.05, 36.01, 1)]
    kams = [(D_, h) for D_ in (15.0, 25.0, 40.0, 60.0) for h in (3.0, 5.0, 33.0, 38.0)]

    def karten(zs, seed=0):
        rng = np.random.default_rng(seed); A = np.zeros((len(kams), len(ws), len(zs))); info = []
        for c, (D_, hz) in enumerate(kams):
            A[c] = rng.normal(0, 1, (len(ws), len(zs)))
            for wt, zt, vz in KANTEN:
                t = (zt - hz) / (D_ - wt)
                for i, w in enumerate(ws): A[c, i] += vz * 10 * np.exp(-0.5 * ((zs - (zt - t * (w - wt))) / 0.03) ** 2)
            info.append((f"k{c}", D_, 0.02, 1.0, hz))
        return A, info
    listen = []
    for p in range(3):
        zs = np.arange(35.0, 39.0001, 0.025) + p * 0.025 / 3; A, info = karten(zs, seed=p); listen.append(TK.kanten_aus_konsens(A, ws, zs, info))
    V = PV(copy.deepcopy(listen))
    for wt, zt, vz in KANTEN:
        b = [k for k in V if k.get("belegt") and k["vorzeichen"] == vz and abs(k["z"] - zt) < 0.04 and abs(k["w"] - wt) < 0.2]
        if not b: fehler.append(f"D saubere Kante {zt}/{wt} fehlt nach Vereinen")
        elif b[0].get("phasen_instabil"): fehler.append(f"D saubere Kante {zt}/{wt} als phasen_instabil markiert: {b[0].get('grund_phasen')}")
        elif b[0].get("n_phasen") != 3: fehler.append(f"D saubere Kante {zt}/{wt} nicht in allen 3 Phasen: {b[0].get('n_phasen')}")
        else:
            b0 = [k for k in listen[0] if k.get("belegt") and k["vorzeichen"] == vz and abs(k["z"] - zt) < 0.04 and abs(k["w"] - wt) < 0.2][0]
            if abs(b[0]["z"] - b0["z"]) > 0.03 or abs(b[0]["w"] - b0["w"]) > 0.1: fehler.append(f"D Werte gegen Phase 0 verschoben: {b0['z']}/{b0['w']} -> {b[0]['z']}/{b[0]['w']}")
            if bool(b[0].get("tiefe_mehrdeutig")) != bool(b0.get("tiefe_mehrdeutig")): fehler.append(f"D Mehrdeutigkeit gegen Phase 0 gekippt bei {zt}/{wt}")
    # D2 Generator-Phantome (6 Kameras, nur in einer Phase, z. B. Phase 0 z 37,12 w +1,63) werden markiert
    ph0 = [k for k in listen[0] if k.get("belegt") and not any(abs(k["z"] - zt) < 0.04 for _, zt, _ in KANTEN)]
    for k in ph0:
        v = [q for q in V if abs(q.get("z", 0) - k["z"]) < 1e-9 and q["vorzeichen"] == k["vorzeichen"]]
        if v and v[0].get("n_phasen", 0) * 2 <= 3 and not v[0].get("phasen_instabil"): fehler.append(f"D2 Phantom {k['z']}/{k['w']} nicht markiert")
    if not any(q.get("phasen_instabil") for q in V): fehler.append("D2 kein Generator-Phantom markiert (Phase 0 hat 37,12/+1,63 nur einmal)")

    # E Minderheitskante
    e0 = dict(z=37.5, w=-0.7, z_raster=37.5, w_raster=-0.7, vorzeichen=1, n_kam=30, belegt=True, w_bereich=[-0.7, -0.7])
    f0 = dict(z=36.0, w=0.0, z_raster=36.0, w_raster=0.0, vorzeichen=1, n_kam=40, belegt=True, w_bereich=[0.0, 0.0])
    V = PV([[dict(e0), dict(f0)], [dict(f0, z=36.01)], [dict(f0, z=35.99)]])
    ke = [k for k in V if abs(k.get("z", 0) - 37.5) < 1e-6]; kf = [k for k in V if abs(k.get("z", 0) - 36.0) < 0.02]
    if not ke or not ke[0].get("phasen_instabil") or not ke[0].get("tiefe_mehrdeutig") or "Rasterphase" not in str(ke[0].get("grund_phasen", "")):
        fehler.append(f"E Minderheitskante nicht markiert: {ke}")
    if not kf or kf[0].get("phasen_instabil") or kf[0].get("n_phasen") != 3: fehler.append(f"E stabile Kante falsch: {kf}")

    # F Quelltext
    src = re.sub(r"#.*", "", inspect.getsource(PV)); src = re.sub(r'"""[\s\S]*?"""', "", src)
    src = src.split("\n", 1)[1]                                   # Signatur: Schwellen als Parameter (Register) erlaubt
    src = re.sub(r"round\(([^()]|\([^()]*\))*,\s*\d\)", "round()", src)   # Rundung der Ausgabe ist kein Schwellwert
    lit = [x for x in re.findall(r"(?<![\w.])(\d+\.\d+|\d+)(?![\w.])", src) if x not in ("0", "1", "2")]
    if lit: fehler.append(f"F Zahlliterale in phasen_vereinen: {lit}")

    # G Laufzeit: main mit Mock-Kameras
    with tempfile.TemporaryDirectory() as td:
        od = os.path.join(td, "obj"); os.makedirs(os.path.join(od, "audit"))
        json.dump({}, open(os.path.join(od, "objekt.json"), "w"))
        json.dump(dict(zeit="t", ecken=[[0, 0], [10, 0], [10, 10], [0, 10]], wandkopf=dict(z=37.6), dach=dict(traufecken=[[0, 0, 37.9]])), open(os.path.join(od, "audit", "turm_massliste.json"), "w"))
        aufrufe = []; orig = (TK.lade_kam, TK.kamera_wahl, TK.bild_pfad, TK.gradient_bild, TK.karte)
        TK.lade_kam = lambda p: {f"k{c}": None for c in range(len(kams))}
        TK.kamera_wahl = lambda K, W, zm, **kw: [(f"k{c}", D_, 0.02 + c * 1e-4, 1.0, h) for c, (D_, h) in enumerate(kams)]
        TK.bild_pfad = lambda bd, n: n; TK.gradient_bild = lambda p, m: p

        def karte_mock(k, G, W, ws_, zs_, nu=48, u_ber=None, dev=None):
            aufrufe.append(round(float(zs_[0]), 4)); c = int(G[1:]); D_, hz = kams[c]; S = np.random.default_rng(c).normal(0, 1, (len(ws_), len(zs_)))
            for wt, zt, vz in KANTEN:
                t = (zt - hz) / (D_ - wt)
                for i, w in enumerate(ws_): S[i] += vz * 10 * np.exp(-0.5 * ((zs_ - (zt - t * (w - wt))) / 0.03) ** 2)
            return S
        TK.karte = karte_mock
        try:
            aus = os.path.join(td, "tb.json"); TK.main([os.path.join(od, "objekt.json"), "--kam", "x", "--bilder", td, "--seite=-y", "--aus", aus])
            J = json.load(open(aus))
        except Exception as e:
            J = None; fehler.append(f"G main mit Mock abgestuerzt: {e!r}")
        finally:
            TK.lade_kam, TK.kamera_wahl, TK.bild_pfad, TK.gradient_bild, TK.karte = orig
        if J is not None:
            if len(set(aufrufe)) != TK.PHASEN: fehler.append(f"G main rechnet {len(set(aufrufe))} Rasterphasen statt {TK.PHASEN}")
            if J.get("phasen") != TK.PHASEN: fehler.append(f"G JSON ohne 'phasen' ({J.get('phasen')})")
            kk = J["waende"][0]["kanten"] if J.get("waende") else []
            if not any(k.get("n_phasen") == TK.PHASEN for k in kk): fehler.append("G keine Kante mit n_phasen in der JSON")
            if not all("waagrecht" in k and "stuetze" in k for k in kk if "z" in k): fehler.append("G Kanten ohne Rueckprojektions-Stuetze/waagrecht in der JSON")

# H ECHT Lauf kurz_20261209_151426 (int1209i mit Stufe 1 des Fixes): Nord-Region x-7,2 y19,9 z36,8 10,2 -> 51,0 m schlechter.
#   Nord (+y, 29 Kameras nur Strasse) hatte keine eindeutige Rueckwand -> Median der anderen Waende 1,17/37,95 (Nordfotos stuetzen diese Linie nicht:
#   Kantenanteil 0,10 gegen 0,32 auf der eigenen Geraden). Soll: eigene Sichtgerade, Mindesttiefe W_MIN, Decke auf der Geraden; Ost/Sued unveraendert.
H5 = json.load(open(os.path.join(H, "testdaten", "tor132_lauf151426_traufband.json")))
tl, dl, nzh, gemh = BT.umgang_ruecksprung_aus_kanten(copy.deepcopy(H5), ECKEN, Z_LO, Z_HI)
if tl is None: fehler.append(f"H kein Ruecksprung: {nzh}")
else:
    if abs(tl[2] - BT.UMGANG_RUECK_W_MIN) > 1e-6 or not (37.4 <= dl[2] <= 37.8) or not any("+y: ANNAHME Mindesttiefe" in n_ and "Sichtgeraden" in n_ for n_ in nzh):
        fehler.append(f"H Nord nicht aus eigener Sichtgerade: {tl[2]}/{dl[2]} ({[n_ for n_ in nzh if n_.startswith('+y')]})")
    for i_, s_, t0, d0 in ((1, "+x", 1.204, 38.071), (3, "-x", 1.137, 37.823)):
        if abs(tl[i_] - t0) > 0.01 or abs(dl[i_] - d0) > 0.01: fehler.append(f"H Nullkontrolle {s_}: {tl[i_]}/{dl[i_]} statt {t0}/{d0}")
# H2 Sued-Raehm per waagrechten Blicken (echte Kartenausschnitte Lauf 121041 Phase 0): Raehm 37,16 nicht gesehen, Schwelle 36,26 gesehen
SK = json.load(open(os.path.join(H, "testdaten", "tor132_sued_karten.json"))); info_s = [tuple(x) for x in SK["info"]]
gesehen = {}
for name, (w0, z0, vz) in {"raehm": (-0.087, 37.156, 1), "schwelle": (-0.10, 36.26, -1), "decke": (-1.137, 37.823, 1)}.items():
    a_ = SK["ausschnitte"][name]; Aa = np.array(a_["A"], float); Aa[Aa > 1e8] = np.nan
    kk_ = TK.stuetze_eintragen([dict(z=z0, w=w0, vorzeichen=vz)], Aa, np.array(a_["ws"]), np.array(a_["zs"]), info_s); gesehen[name] = kk_[0]["waagrecht"]
if gesehen["raehm"]["gesehen"] or not gesehen["schwelle"]["gesehen"] or gesehen["raehm"]["n"] < TK.MIN_KAM:
    fehler.append(f"H2 waagrechte Blicke: Raehm {gesehen['raehm']} Schwelle {gesehen['schwelle']}")
H5b = copy.deepcopy(H5)
for w in H5b["waende"]:
    if w["seite"] != "-x": continue
    for k in w["kanten"]:
        if "z" in k and abs(k["z"] - 37.156) < 0.01 and k["vorzeichen"] == 1: k["waagrecht"] = gesehen["raehm"]
        if "z" in k and abs(k["z"] - 36.26) < 0.02 and k["vorzeichen"] == -1: k["waagrecht"] = gesehen["schwelle"]
ru_a, ro_a, _ = BT.umgang_riegel_aus_kanten(copy.deepcopy(H5), ECKEN, 36.0, 37.62, 0.25)
ru_b, ro_b, nz_b = BT.umgang_riegel_aus_kanten(H5b, ECKEN, 36.0, 37.62, 0.25)
if ro_a[3] < 0.4: fehler.append(f"H2 Ausgangslage Sued-Raehm {ro_a[3]} (Lauf 151426: 0,46)")
if ro_b[3] > 0: fehler.append(f"H2 Sued-Raehm trotz waagrecht ungesehener Kante: {ro_b[3]} ({nz_b[3]})")
if ru_b != ru_a or ro_b[:3] != ro_a[:3]: fehler.append(f"H2 Nullkontrolle Schwellen/Raehm anderer Waende: {ru_a}/{ro_a} -> {ru_b}/{ro_b}")

# I ECHT Lauf kurz_20261209_163803 (Nord-Ecke x-7,8 y20,3 z37,1 49 m; Varianten-Neubau mit bestenliste_tor: Eckfeld Mauer 717,7 m statt 794,7 m, Region weg):
#   die tiefe Suedwand (eigene Kante 1,14) schnitt quer durch die Ecke in die Nordwand (Tiefe nur ANNAHME 0,55). Soll: Eckfeld nur offen, wenn BEIDE Waende messen.
from manifold3d import Manifold as _M
tg_ = [s_ in gemh for s_ in BT.umgang_kanten_seiten(ECKEN)]
if tg_ != [False, True, False, True]: fehler.append(f"I gemessen je Kante {tg_} (Soll -y/+y nein, +x/-x ja)")
E_ = np.asarray(ECKEN, float); lo_, hi_ = E_.min(0) - 0.5, E_.max(0) + 0.5
roh = _M.cube((hi_[0] - lo_[0], hi_[1] - lo_[1], 4.0)).translate((lo_[0], lo_[1], 35.0))
def voll(K_, p):
    c = _M.cube((0.06, 0.06, 0.06)).translate((p[0] - 0.03, p[1] - 0.03, p[2] - 0.03)); return (K_ ^ c).volume() > 1e-6
tl_i = [float(x) for x in tl]; dl_i = [float(x) for x in dl]
alt = BT.umgang(roh, ECKEN, 36.0, 37.62, tiefe=tl_i, decke=dl_i, riegel=0.27, riegel_oben=0.0)
neu = BT.umgang(roh, ECKEN, 36.0, 37.62, tiefe=tl_i, decke=dl_i, riegel=0.27, riegel_oben=0.0, tiefe_gemessen=tg_)
a3, a0 = E_[3], E_[0]                                    # Nordwest-Ecke (-x/+y) = ecken[3]; Kante 3 = -x laeuft von ecken[3] nach ecken[0]
d3 = (a0 - a3) / np.linalg.norm(a0 - a3); n3 = np.array([d3[1], -d3[0]]); n3 = n3 if (0.5 * (a3 + a0) - E_.mean(0)) @ n3 > 0 else -n3
eck = a3 + 0.25 * d3 - 0.8 * n3                          # im Eckfeld: 0,8 m hinter der Suedfront (< 1,14), 0,25 m hinter der Nordfront (< 0,55)
mitte = a3 + 5.0 * d3 - 0.8 * n3                         # Laufgang Sued Mitte
p_eck, p_mitte = (*eck, 37.0), (*mitte, 37.0)
if voll(alt, p_eck): fehler.append("I Ausgangslage: alter Weg sollte das Eckfeld ausschneiden")
# I-NEU (TOR132 Nachbesserung, Nutzer 09.12. 23:18 Viewer kurz_20261209_213122: "an den Ecken steht jetzt Wand, es ist aber ein begehbarer Gang"):
#   die Stufe-3-Mauer war selbst erfunden. Soll: Eckfeld OFFEN ohne Fotobeleg (auch wenn eine Nachbarwand ihre Tiefe nicht misst), geschlossen NUR mit
#   eck_beleg >= GQ.MIN_FOTOS; Nullkontrolle: ohne Beleg ist der Koerper volumengleich zum alten Weg (Waende mit belegten Kanten unveraendert).
if voll(neu, p_eck): fehler.append("I Eckfeld Nordwest ohne Fotobeleg geschlossen (erfundene Mauer, TOR132 Nachbesserung)")
if abs(neu.volume() - alt.volume()) > 1e-6: fehler.append(f"I Nullkontrolle: ohne Eckbeleg Volumen {neu.volume():.4f} != alter Weg {alt.volume():.4f}")
if voll(neu, p_mitte) or voll(alt, p_mitte): fehler.append("I Nullkontrolle: Laufgang Sued Mitte muss offen bleiben")
alle = BT.umgang(roh, ECKEN, 36.0, 37.62, tiefe=tl_i, decke=dl_i, riegel=0.27, riegel_oben=0.0, tiefe_gemessen=[True] * 4)
if voll(alle, p_eck): fehler.append("I alle Waende gemessen: Eckfeld muss offen bleiben (alter Weg)")
try:
    zu3 = BT.umgang(roh, ECKEN, 36.0, 37.62, tiefe=tl_i, decke=dl_i, riegel=0.27, riegel_oben=0.0, tiefe_gemessen=tg_, eck_beleg=[0, 0, 0, BT.GQ.MIN_FOTOS])
    zu2 = BT.umgang(roh, ECKEN, 36.0, 37.62, tiefe=tl_i, decke=dl_i, riegel=0.27, riegel_oben=0.0, tiefe_gemessen=tg_, eck_beleg=[0, 0, 0, BT.GQ.MIN_FOTOS - 1])
    pfl = a3 + 0.5 * d3 - 0.15 * n3; p_pf = (*pfl, 37.0)  # Frontschicht der Ecke (0,15 m hinter der Front, neben dem Eckpfosten)
    if not voll(zu3, p_pf): fehler.append("I Eckfeld mit Fotobeleg (>= MIN_FOTOS): Eckpfeiler in der Frontschicht muss stehen")
    p_gang = (*(a3 + 0.45 * d3 - 0.8 * n3), 37.0)          # hinter BEIDEN Pfeilerschichten (0,3), in beiden Laufgaengen (0,55 / 1,14)
    if voll(zu3, p_gang): fehler.append("I Eckfeld mit Fotobeleg: Gang HINTER dem Eckpfeiler muss begehbar bleiben (von aussen ungesehen)")
    if voll(zu2, p_eck) or voll(zu2, p_pf): fehler.append("I Guard: Eckfeld mit < MIN_FOTOS Fotos Beleg geschlossen")
    if voll(neu, p_pf): fehler.append("I ohne Beleg: Frontschicht der Ecke muss offen sein")
    if voll(zu3, p_mitte): fehler.append("I Nullkontrolle: Eckbeleg darf den Laufgang Mitte nicht schliessen")
    # Register: offene Ecken aus ANNAHME-Tiefe und Waende ohne eigene Rueckwand stehen mit Prisma im ANNAHME-Register (Tor tools/erfindung_tor.py)
    reg_ = BT.umgang_annahmen_registrieren(ECKEN, tl_i, 36.0, 37.62, 0.27, 0.0, dl_i, tg_, None, schritt="test_I")
    ecken_r = sorted(e["element"].split()[3] for e in reg_ if "Eckfeld" in e["element"]); waende_r = sorted(e["element"].split()[-1] for e in reg_ if "Laufgang" in e["element"])
    if ecken_r != ["0", "1", "2", "3"] or waende_r != ["+y", "-y"]: fehler.append(f"I Register: Ecken {ecken_r} (Soll 0-3), Waende {waende_r} (Soll +y/-y)")
    if any(not e["kaesten"] or len(e["kaesten"][0]["xy"]) < 4 for e in reg_): fehler.append("I Register: Eintrag ohne Prisma")
    if any(e["art"] != "mass" for e in reg_): fehler.append("I Register: offene Eckfelder/ANNAHME-Tiefen sind Mass-ANNAHMEN (art mass), kein erfundenes Material")
    pr = BT.umgang_eckfelder(ECKEN, tl_i, 36.3, 37.5)[3]
    def _innen(poly, q):                                  # Strahltest (ohne shapely/matplotlib im Generator-venv)
        c_ = False; P_ = np.asarray(poly, float)
        for a_, b_ in zip(P_, np.roll(P_, -1, 0)):
            if (a_[1] > q[1]) != (b_[1] > q[1]) and q[0] < a_[0] + (q[1] - a_[1]) * (b_[0] - a_[0]) / (b_[1] - a_[1]): c_ = not c_
        return c_
    if not _innen(pr["xy"], eck[:2]): fehler.append("I Eckfeld-Prisma Ecke 3 enthaelt den Eckpunkt-Probe nicht")
except TypeError as e_: fehler.append(f"I eck_beleg fehlt in bauteile.umgang ({e_})")

if fehler: print("FEHLER traufband_phasen:", "; ".join(fehler)); sys.exit(1)
print("OK traufband_phasen (TOR132): Kanten ueber %d Rasterphasen vereint; echter Lauf -x Rueckwand %.2f/%.2f statt Phantom 0,66/37,39, phasen-invariant; +x/-y unveraendert; "
      "Lauf 151426: Nord aus eigener Sichtgerade %.2f/%.2f statt Median 1,17/37,95, Sued-Raehm 0 (waagrecht %s Sigma bei %d Kameras, Schwelle %s); main rechnet alle Phasen"
      % (TK.PHASEN, mx["tiefe"], mx["decke"], tl[2], dl[2], gesehen["raehm"]["median"], gesehen["raehm"]["n"], gesehen["schwelle"]["median"]))
