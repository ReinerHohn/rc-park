#!/usr/bin/env python3
"""Test KET144 (09.12.2026): Lotfehler des Modellrahmens vor der Messflaeche herausdrehen.

Befund: lot_wandneigung nannte eine Kippung von 0,6 cm/m (0,34 Grad, 0,22 m ueber 36 m Wandhoehe) 'lotrecht', weil KIPP_GRENZE 2,0 cm/m nur die Lage-Grenze war
(1120 gut / 1122n Lotfehler). Der wandweise 'Anzug' der Messflaeche (tools/wandlage_fotokanten.py -> tools/fassade_ortho.py) war ueberwiegend diese Kippung -> jede Wahl
bevorzugte eine Lesergruppe. Fix: Druckgrenze aus halbem Druckmindestmass / Wandhoehe; Kippung aus den EIGENEN Fotokanten (Hoehenband-Modi je Wand), Wolken-Waende
nur Lage-Veto; Rahmen (Ausrichtung + Wolke) starr drehen und die Messflaechen-Korrekturen in den neuen Rahmen umrechnen.
Echte Eingaben: tools/testdaten/lot_ket144_laeufe.json (vier Kurzketten 011134 / 021114 / 024352 / 032416). Netzfrei, nur CPU."""
import os, sys, json, math, re, inspect, copy
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import lot_wandneigung as LW

FEHLER = []
def pruef(b, txt):
    print(("ok   " if b else "FEHLER ") + txt, flush=True)
    if not b: FEHLER.append(txt)


DATEN = json.load(open(os.path.join(T, "testdaten", "lot_ket144_laeufe.json")))["laeufe"]
pruef(len(DATEN) == 4, f"vier echte Laeufe als Eingabe: {sorted(DATEN)}")

# 1) Druckgrenze hergeleitet (halbes Druckmindestmass 0,8 mm x 87 = 0,0348 m ueber die gemessene Wandhoehe), nicht fest
g36 = LW.kipp_grenze_druck(36.0); g18 = LW.kipp_grenze_druck(18.0)
pruef(abs(g36 - 100 * 0.0348 / 36.0) < 1e-3 and abs(g18 - 2 * g36) < 1e-6, f"Druckgrenze aus Wandhoehe: 36 m -> {g36:.3f} cm/m, 18 m -> {g18:.3f} cm/m")

for lauf, D in sorted(DATEN.items()):
    kf = LW.kipp_aus_fotokanten(D["anzug"])
    kw = D["lot_wandneigung"]
    # 2) Kippung aus den Fotokanten, getrennt vom gemeinsamen Anzug
    pruef(kf.get("t_cm_m") is not None and -0.75 < kf["t_cm_m"][0] < -0.45 and -0.45 < kf["t_cm_m"][1] < -0.15 and kf.get("anzug_cm_m") is not None,
          f"{lauf}: Fotokanten-Kippung {kf.get('t_cm_m')} +-{kf.get('sigma_cm_m')} cm/m, Anzug {kf.get('anzug_cm_m')} (Wolke {kw['t_cm_m']})")
    # 3) Urteil: 0,6 cm/m ueber 36 m ist NICHT lotrecht (bisher 'lotrecht' wegen Lage-Grenze 2,0)
    gr = LW.kipp_grenze_druck(LW.wandhoehe(kf.get("messungen", [])))
    pruef(kf.get("druck_grenze_cm_m") and kf["betrag_cm_m"] > kf["druck_grenze_cm_m"] and "lotrecht" not in kf["urteil"],
          f"{lauf}: Urteil '{kf.get('urteil')}' bei {kf.get('betrag_cm_m')} cm/m > Druckgrenze {kf.get('druck_grenze_cm_m')}")
    kwn = LW.kippvektor(kw["messungen"], druck_grenze=gr)
    pruef(kwn["rc"] == 0 and "lotrecht" not in kwn["urteil"] and kwn.get("lotkorrektur_noetig"),
          f"{lauf}: Wolken-Lot-Tor bleibt Lage-gruen (rc {kwn['rc']}), nennt aber '{kwn['urteil']}'")
    # 4) Entscheidung: korrigieren, Wolke bestaetigt (Lage-Veto ohne Widerspruch)
    E = LW.lot_korrektur(kf, kwn, D["anzug"])
    up = np.array(E.get("up_welt") or [0, 0, 1.0])
    pruef(E["korrigieren"] and E["veto"] is None and abs(up[0] * 100 / up[2] - kf["t_cm_m"][0]) < 1e-3 and len(E["drehpunkt"]) == 3,
          f"{lauf}: Lotkorrektur {E['korrigieren']} t {E.get('t_cm_m')} Drehpunkt {E.get('drehpunkt')} ({E['grund'][:90]})")
    # 5) NULLKONTROLLE nach der Drehung: Korrekturen + Wolkenwaende im neuen Rahmen -> keine weitere Korrektur, Reste unter Druckgrenze-Groessenordnung
    KK = LW.korrekturen_drehen(copy.deepcopy(D["anzug"]), E)
    kf2 = LW.kipp_aus_fotokanten(KK)
    mw2 = [dict(m, neigung_cm_m=m["neigung_cm_m"] - 100 * (np.array(up[:2]) / up[2]) @ np.array(m["n"])) if m.get("messbar") else m for m in kw["messungen"]]
    kw2 = LW.kippvektor(mw2, druck_grenze=gr); r_akt = (np.array(up[:2]) / up[2] * 100).tolist()
    E2 = LW.lot_korrektur(kf2, kw2, KK, rahmen_aktuell=r_akt)
    KKo = [{k_: v_ for k_, v_ in K.items() if k_ != "lotkorrigiert"} for K in KK]                   # ohne Marker: nur der Rahmen-Stempel traegt die Nullkontrolle
    E2b = LW.lot_korrektur(LW.kipp_aus_fotokanten(KKo), kw2, KKo, rahmen_aktuell=r_akt)
    pruef(kf2["betrag_cm_m"] < 0.05 and not E2["korrigieren"] and not E2b["korrigieren"] and kw2["betrag_cm_m"] < 0.15,
          f"{lauf}: Nullkontrolle nach Drehung: Fotokanten {kf2['betrag_cm_m']} cm/m, Wolke {kw2['betrag_cm_m']} cm/m, erneut korrigieren {E2['korrigieren']}/{E2b['korrigieren']} ({E2b['grund'][:70]})")
    # 5b) PENDEL-SCHUTZ: (i) Fotokanten des gedrehten Laufs (Stempel t, Neigung ~0) treffen eine NEU entstandene, ungedrehte Ausrichtung -> wieder drehen (Wolke kippt dort ja);
    #     (ii) alte, ungestempelte Fotokanten (Kippung t) treffen die schon gedrehte Ausrichtung -> nicht noch einmal
    Ei = LW.lot_korrektur(LW.kipp_aus_fotokanten(KKo), kwn, KKo, rahmen_aktuell=[0.0, 0.0])
    Eii = LW.lot_korrektur(kf, kw2, D["anzug"], rahmen_aktuell=r_akt)
    pruef(Ei["korrigieren"] and abs(Ei["t_cm_m"][0] - kf["t_cm_m"][0]) < 0.05 and not Eii["korrigieren"],
          f"{lauf}: Pendel-Schutz ungedrehte neue Ausrichtung -> drehen {Ei['korrigieren']} t {Ei.get('t_cm_m')}; gedrehte + alte Messung -> {Eii['korrigieren']} ({Eii['grund'][:50]})")
    hub = max(abs(K["c_z"]) * K["beleg"]["spanne"] for K in KK)
    pruef(hub < 0.15 and all(K.get("lotkorrigiert") for K in KK), f"{lauf}: Messflaechen-Hub nach Drehung hoechstens {hub:.3f} m (vorher bis {max(abs(K['c_z']) * K['beleg']['spanne'] for K in D['anzug']):.3f} m)")
    # 6) Idempotenz: alte Fotokanten (alter Rahmen) + schon gedrehte Wolke -> KEINE zweite Drehung (Veto oder 'bereits angewandt')
    E3 = LW.lot_korrektur(kf, kw2, D["anzug"], angewandt=dict(foto_signatur=E["foto_signatur"]))
    E4 = LW.lot_korrektur(kf, kw2, D["anzug"])
    pruef(not E3["korrigieren"] and not E4["korrigieren"] and E4["veto"], f"{lauf}: keine Doppeldrehung ({E3['grund'][:50]} | Veto {str(E4['veto'])[:60]})")

# 7) GEGENPROBEN
def eintrag(i, n, cz, spanne=34.0):
    zs = np.linspace(1.0, 1.0 + spanne, 30); ws = -0.4 + cz * (zs - zs.mean())
    return dict(id=f"ma_x{i}", fassade=f"x{i}", art="messflaeche_anzug", n=list(n), o=[0.0, 0.0], d=[-n[1], n[0]], w_a=-0.4, c_z=cz, z_ref=float(zs.mean()), zeit="2026-12-09 00:00",
                angenommen=True, beleg=dict(c_z=cz, z_ref=float(zs.mean()), spanne=spanne, resid=0.02, baender=30, modi=[[float(z), float(w)] for z, w in zip(zs, ws)]))
NN = [(1, 0), (-1, 0), (0, 1), (0, -1)]
sym = [eintrag(i, n, -0.004) for i, n in enumerate(NN)]                                          # echter Anzug ringsum, keine Kippung
ks = LW.kipp_aus_fotokanten(sym); Es = LW.lot_korrektur(ks, None, sym)
pruef(ks["betrag_cm_m"] < 0.02 and abs(ks["anzug_cm_m"] + 0.4) < 0.02 and not Es["korrigieren"], f"Gegenprobe Anzug ringsum -0,4 cm/m: Kippung {ks['betrag_cm_m']}, kein Korrigieren ({Es['grund'][:60]})")
par = [eintrag(0, NN[0], -0.006), eintrag(1, NN[1], 0.006)]                                      # nur gegenueberliegende Waende
kp = LW.kipp_aus_fotokanten(par); Ep = LW.lot_korrektur(kp, None, par)
pruef(kp["rc"] == 4 and not Ep["korrigieren"], f"Gegenprobe nur parallele Waende -> kein Urteil, keine Drehung ({Ep['grund'][:60]})")
Ek = LW.lot_korrektur(LW.kipp_aus_fotokanten([]), None, [])
pruef(not Ek["korrigieren"] and "kein" in Ek["grund"], f"Gegenprobe keine Fotokanten -> kein Beleg, sichtbar: {Ek['grund'][:60]}")
kl = [eintrag(i, n, 0.0005 * n[0]) for i, n in enumerate(NN)]                                     # 0,05 cm/m Kippung: unter Druckgrenze
El = LW.lot_korrektur(LW.kipp_aus_fotokanten(kl), None, kl)
pruef(not El["korrigieren"] and "Druckgrenze" in El["grund"], f"Gegenprobe 0,05 cm/m -> unter Druckgrenze, unangetastet ({El['grund'][:60]})")
kv = [eintrag(i, n, 0.006 * n[0]) for i, n in enumerate(NN)]                                      # Fotokanten 0,6 cm/m in x, Wolke sagt 0,6 in -y -> Veto
wv = dict(rc=0, t_cm_m=[0.0, -0.6], sigma_cm_m=0.1, betrag_cm_m=0.6)
Ev = LW.lot_korrektur(LW.kipp_aus_fotokanten(kv), wv, kv)
pruef(not Ev["korrigieren"] and Ev["veto"], f"Gegenprobe Wolke widerspricht -> Lage-Veto, keine Drehung ({str(Ev['veto'])[:70]})")

# 8) Starre Drehung von Ausrichtung + Wolke: Kamera-Projektion unveraendert, Kippung weg
import ausrichtung_lot_korrigieren as AL
rng = np.random.default_rng(3); t = np.array([-0.6, -0.3]); up = np.r_[t / 100, 1.0]; up /= np.linalg.norm(up)
Rt, d = AL.drehung(up, np.array([2.0, 1.0, 18.0]))
pruef(np.allclose(Rt @ up, [0, 0, 1], atol=1e-12), "drehung: Foto-Lot wird z")
X = rng.uniform(-10, 10, (50, 3)); R0 = AL.rodrigues(rng.normal(0, 1, 3)); t0 = rng.normal(0, 5, 3)
A = dict(transformation=dict(s=1.0, rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 0.0]), kameras=dict(k0=dict(R=R0.tolist(), t=t0.tolist(), standort=(-R0.T @ t0).tolist())))
A2 = AL.ausrichtung_drehen(copy.deepcopy(A), Rt, d)
X2 = AL.wolke_drehen(X, Rt, d); k2 = A2["kameras"]["k0"]
pruef(np.allclose((R0 @ X.T).T + t0, (np.array(k2["R"]) @ X2.T).T + np.array(k2["t"]), atol=1e-9), "Kamera sieht gedrehte Wolke wie vorher (Fotos bleiben gueltig)")
pruef(np.allclose(AL.wolke_drehen(np.array([[2.0, 1.0, 18.0]]), Rt, d), [[2.0, 1.0, 18.0]]), "Drehpunkt bleibt liegen")

# 9) Quelltext: keine Fassaden-/Objekt-Literale in der neuen Logik
for f in (LW.kipp_aus_fotokanten, LW.lot_korrektur, LW.korrekturen_drehen, LW.kipp_grenze_druck, LW.wandhoehe):
    src = "\n".join(l.split("#")[0] for l in inspect.getsource(f).splitlines()[1:])
    src = re.sub(r'"""[\s\S]*?"""', "", src)
    pruef(not re.search(r"\bf0\d|schwab|martin|kaufhaus|\b0\.6\d*\b", src, re.I), f"Quelltext {f.__name__} ohne Einzelfall-Literale")

print("\n" + ("ALLE TESTS BESTANDEN" if not FEHLER else f"{len(FEHLER)} FEHLER"))
sys.exit(1 if FEHLER else 0)
