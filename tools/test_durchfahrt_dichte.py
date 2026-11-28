#!/usr/bin/env python3
"""test_durchfahrt_dichte.py - Rueckwand-Pruefung in tools/durchfahrt_pruefen.py DICHTEUNABHAENGIG (28.11.2026). Synthetisch < 10 s, Realfall ~1 min (liest nur).

Anlass (Analyse 28.11., Schwabentor-1122): der Torweg fehlte im Modell ganz (0,0 m2, nur Nische 0,6 m ANNAHME), obwohl die Wolke ihn 5,1 m breit zeigt (Seitenwaende
y 12,75 / 17,95, Decke z 7,25; 98 % der 718 000 Wolkenpunkte im Torweg ohne Modell). Ursache: pruefen() zaehlte 25-cm-Zellen mit >= 1 Punkt als 'Rueckwand' (Grenze 0,6).
Kettenwolke allein <= 0,39 (bestanden), VEREINTE Wolke 0,76 / 0,75 (verworfen, Log 27.11. 18:43) - je dichter die Wolke, desto sicherer verschwand der Torweg.
Fix: Zelle zaehlt erst ab Laibungsdichte derselben Tiefenscheibe x Zellflaeche / KONTRAST; lage-unsichere Bloecke der vereinten Wolke (eigene Schicht) nur separat.
 A  synthetischer Torweg mit Streupunkten, Dichtefaktor x1 / x3 / x10 -> jeweils Durchfahrt (alte Regel >= 1 Punkt: x10 verworfen = ROT vorher);
    derselbe Torweg mit Quermauer (Wand so dicht wie die Seitenwand) -> jeweils Rueckwand.
 B  Schwabentor-Realfall, vereinte Wolke (nur LESEN): f00 und f01 -> Durchfahrt (vorher False, Deckung 0,76/0,75), Beleg Quellen (handy_teil-Bloecke 'eigene Schicht' separat).
 C  Tauschtest Realfall: Wolke ausduennen (jeder 3.) / verdichten (x3 mit 1 cm Rauschen) -> gleiches Ergebnis.
 D  Folgestufe: innen_querschnitt am Realfall -> Decke ~7,2, Wandabstand ~5,1 m; bauteile.oeffnungen_aus_json baut den Torweg in dieser Breite offen (Test, kein Lauf).
Ohne die Realdaten (andere Platte) laufen nur A (Meldung UEBERSPRUNGEN, rc 0)."""
import sys, os, json, tempfile, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import durchfahrt_pruefen as DP

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

# ---------------- A: synthetisch ----------------
o = np.array([0.0, 0.0]); d = np.array([0.0, 1.0]); n = np.array([1.0, 0.0]); DICKE = 11.7          # w = -x, u = y
X = dict(u=0.0, breite=4.4, kaempfer=3.8, scheitel=6.7, unten=0.0)
def P(w, u, z): return np.c_[-np.asarray(w, float), np.asarray(u, float), np.asarray(z, float)]

def torweg(f, rng, quermauer=None):
    """Seitenwaende u +-2,55 (5,1 m Torweg hinter 4,4-m-Bogen), Decke 7,2, Streupunkte im Freiraum, Mauerwerk daneben dunn gestreut. f = Dichtefaktor (alles x f)."""
    T = []; nw = int(3000 * f)                                                       # je Seitenwand ~ 3000 Pkt auf 11,7 x 7,2 m (Torwegmitte des Realfalls: 500-1000 je Scheibe)
    for s in (-1, 1): T.append(P(rng.uniform(0, DICKE, nw), s * 2.55 + rng.normal(0, 0.03, nw), rng.uniform(0, 7.2, nw)))
    ns = int(9000 * f); T.append(P(rng.uniform(0, DICKE, ns), rng.uniform(-2.5, 2.5, ns), rng.uniform(0, 7.2, ns)))      # Streupunkte im Torweg (Freiraum)
    nm = int(1500 * f); T.append(P(rng.uniform(0, DICKE, nm), rng.choice([-1, 1], nm) * rng.uniform(2.7, 6.0, nm), rng.uniform(0, 10, nm)))   # Streu im Mauerwerk
    if quermauer is not None:                                                         # echte Wand quer im Torweg, Flaechendichte wie die Seitenwand
        nq = int(nw * (5.1 * 7.2) / (DICKE * 7.2)); T.append(P(quermauer + rng.normal(0, 0.03, nq), rng.uniform(-2.55, 2.55, nq), rng.uniform(0, 7.2, nq)))
    return np.vstack(T)

def alt(Pr): return Pr["max_deckung_1pkt"] <= DP.RUECKWAND_DECKUNG and max(Pr["gesehen_anteil"].values()) >= DP.ANTEIL_SCHEIBEN    # Urteil der alten Regel (>= 1 Punkt)
alt_x10 = None
for f in (1, 3, 10):
    rng = np.random.default_rng(7 + f)
    Pt = DP.pruefen(torweg(f, rng), o, d, n, X, DICKE); Pq = DP.pruefen(torweg(f, rng, quermauer=5.5), o, d, n, X, DICKE)
    mp = [e["min_pkt"] for e in Pt["rueckwand_je_scheibe"]]
    pruef(Pt["ok"], f"x{f:<2} Torweg -> Durchfahrt (Deckung {Pt['max_deckung']}, alt >= 1 Pkt {Pt['max_deckung_1pkt']}, Zelle ab {min(mp)}-{max(mp)} Pkt, Laibung {Pt['gesehen_anteil']})")
    pruef(not Pq["ok"] and "Rueckwand" in (Pq["grund"] or ""), f"x{f:<2} Torweg mit Quermauer 5,5 m -> Wand ({Pq['grund']})")
    if f == 10: alt_x10 = alt(Pt)
pruef(alt_x10 is False, f"Gegenprobe ROT vorher: alte Regel (>= 1 Punkt je Zelle) verwirft den x10-Torweg ({alt_x10 is False})")
# Guard: Laibung ungesehen -> Rueckfall 1 Punkt, im Beleg als ANNAHME
rng = np.random.default_rng(1); Wg = torweg(1, rng); Wg = Wg[~((-Wg[:, 0] > 6.0) & (-Wg[:, 0] < 7.0))]          # Scheibe 6-7 m ganz ungesehen
Pg = DP.pruefen(Wg, o, d, n, X, DICKE); rf = [e for e in Pg["rueckwand_je_scheibe"] if e["rueckfall"]]
pruef(len(rf) == 1 and rf[0]["min_pkt"] == 1.0 and Pg["schwellen_herleitung"][0]["annahme"] and "ANNAHME" in Pg["schwellen_herleitung"][0]["quelle"],
      f"Guard: Scheibe ohne Laibung -> 1 Punkt je Zelle, ANNAHME im Beleg ({len(rf)} Scheibe(n), {Pg['schwellen_herleitung'][0]['quelle']})")

# ---------------- B-D: Realfall Schwabentor ----------------
WV = "/media/oem/rcdaten/rc-park_daten/schwabentor-1122/wolken_vereint"; WOLKE = os.path.join(WV, "punkte_modell.npy")
# Rahmen + Oeffnungen aus modelle/schwabentor-1122/audit/oeffnungen_auto.json (27.11. 19:06, Kette mit vereinter Wolke; beleg_durchfahrt dort: ok False, Deckung 0,76 / 0,75)
F00 = dict(o=[3.736338765143183, 15.285188595694338], d=[-0.029655713502864632, 0.999560172604249], n=[0.999560172604249, 0.029655713502864632])
F01 = dict(o=[-7.9413026159985, 14.903203890713131], d=[0.04368482726755523, -0.999045362266701], n=[-0.999045362266701, -0.04368482726755523])
X00 = dict(form="spitz", u=0.236, breite=4.405, kaempfer=3.796, scheitel=6.679, unten=-0.028, gebaut=True, durchfahrt=False, gegen=None, tiefe_m=0.6, annahmen=[])
X01 = dict(form="spitz", u=-0.213, breite=4.647, kaempfer=3.89, scheitel=6.85, unten=-0.028, gebaut=True, durchfahrt=False, gegen=None, tiefe_m=0.6, annahmen=[])
if not (os.path.isfile(WOLKE) and os.path.isfile(os.path.join(WV, "vereint.json"))):
    print(f"    UEBERSPRUNGEN Realfall B-D: {WOLKE} fehlt (Platte rcdaten nicht eingehaengt)")
else:
    with tempfile.TemporaryDirectory() as td:
        fj, oj = os.path.join(td, "fassaden.json"), os.path.join(td, "oa.json")
        json.dump(dict(fassaden=[dict(id="f00", **F00), dict(id="f01", **F01)]), open(fj, "w"))
        json.dump({"f00": dict(F00, oeffnungen=[dict(X00)]), "f01": dict(F01, oeffnungen=[dict(X01)])}, open(oj, "w"))
        rc = DP.main([fj, oj, "--wolke", WOLKE]); A = json.load(open(oj))
        for fid in ("f00", "f01"):
            x = A[fid]["oeffnungen"][0]; b = x.get("beleg_durchfahrt") or {}; q = b.get("quellen") or {}
            pruef(x.get("durchfahrt") is True, f"B {fid}: Durchfahrt (Deckung {b.get('max_deckung')}, alt >= 1 Pkt {b.get('max_deckung_1pkt')}, Laibung {b.get('gesehen_anteil')}, Grund {b.get('grund')})")
            pruef((b.get("max_deckung_1pkt") or 0) > DP.RUECKWAND_DECKUNG, f"B {fid}: Gegenprobe alte Regel waere verworfen ({b.get('max_deckung_1pkt')} > {DP.RUECKWAND_DECKUNG})")
            pruef(q.get("unsicher", 0) > 0 and (q.get("mit_unsicheren") or {}).get("ok") is True,
                  f"B {fid}: Quellen separat - {q.get('unsicher')} unsicher von {q.get('punkte_ausschnitt')} ({ {k_: v_['unsicher'] for k_, v_ in (q.get('je_quelle') or {}).items()} }), mit ihnen auch Durchfahrt: {(q.get('mit_unsicheren') or {}).get('ok')}")
        # D: Folgestufe Innenform + Generator. Innenform reicht von EINER Seite (bauteile baut Stirnbogen vorn/hinten + Kasten innen); Sonden in Weltkoordinaten
        #    (Wolke z 1-6: Seitenwaende y 12,58-12,83 / 17,88-18,08 von Sued nach Nord, Decke 7,25)
        I, wer = next(((A[f_]["oeffnungen"][0]["innen"], f_) for f_ in ("f00", "f01") if A[f_]["oeffnungen"][0].get("innen")), ({}, None))
        for f_ in ("f00", "f01"): print(f"    Innenform {f_}: {A[f_]['oeffnungen'][0].get('innen') or (A[f_]['oeffnungen'][0].get('beleg_innen') or {}).get('grund')}")
        br = (I["u_rechts"] - I["u_links"]) if I else 0.0
        pruef(bool(I) and abs(I["decke"] - 7.25) < 0.3 and abs(br - 5.25) < 0.4, f"D innen ({wer}): Decke {I.get('decke')} (Wolke 7,25), Wandabstand {br:.2f} m (Wolke 5,05-5,3)")
        try:
            import bauteile as BT; from manifold3d import Manifold as M
            k, bel, zm = BT.oeffnungen_aus_json(M.cube((11.8, 12.0, 30.0)).translate((-7.95, 9.2, 0.0)), oj)
            def voll(px, py, pz, a=0.1): return (k ^ M.cube((a, a, a)).translate((px - a / 2, py - a / 2, pz - a / 2))).volume() > 1e-6
            frei = [(px, py, pz) for px in (-1.5, -3.0, -5.0) for py in (13.0, 15.3, 17.5) for pz in (2.0, 5.0, 6.9)]
            n_voll = [s_ for s_ in frei if voll(*s_)]
            pruef(not n_voll, f"D Generator: Torweg in Wolkenbreite offen - {len(n_voll)}/{len(frei)} Sonden (x -1,5/-3/-5, y 13,0/15,3/17,5, z 2/5/6,9) im Koerper {n_voll[:4]}")
            pruef(voll(-3.0, 15.3, 7.7) and voll(-3.0, 12.2, 3.0) and voll(-3.0, 18.5, 3.0), "D Generator: ueber der Decke (z 7,7) und hinter den Seitenwaenden (y 12,2 / 18,5) Mauer")
            pruef(not voll(3.4, 15.3, 3.0) and not voll(-7.7, 15.0, 3.0), "D Generator: Stirnen vorn/hinten offen")
        except ImportError as ex:
            print(f"    UEBERSPRUNGEN D Generator: {ex} (tools/py waehlt die Umgebung mit manifold3d)")
        del A
    # C: Tauschtest am Ausschnitt (f00)
    QL, _, _ = DP.quellen_lage(WOLKE); W = np.load(WOLKE, mmap_mode="r"); o0, d0, n0 = (np.array(F00[q_]) for q_ in ("o", "d", "n"))
    Wl, Ul, _ = DP._ausschnitt(W, o0, d0, n0, X00, 11.68, QL); Ws = Wl[~Ul]; rng = np.random.default_rng(5)
    for nm, Wt in (("Original", Ws), ("ausgeduennt jeder 3.", Ws[::3]), ("verdichtet x3 (1 cm Rauschen)", np.vstack([Ws] + [Ws + rng.normal(0, 0.01, Ws.shape) for _ in range(2)]))):
        Pt = DP.pruefen(Wt, o0, d0, n0, X00, 11.68)
        pruef(Pt["ok"], f"C Tauschtest {nm}: Durchfahrt {Pt['ok']} (Deckung {Pt['max_deckung']}, alt {Pt['max_deckung_1pkt']}, Laibung {Pt['gesehen_anteil']})")

print(f"{'FEHLER: ' + str(len(fehler)) if fehler else 'alle Tests bestanden'}")
sys.exit(1 if fehler else 0)
