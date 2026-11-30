#!/usr/bin/env python3
"""test_sweep_aufloesung.py - synthetisch, < 2 s, nur numpy (30.11.2026, Blindpruefung wand1 Befunde 5 und 11).

Proben: (a) Stufe 0,05 aus quantisierten Werten erkannt; (b) Lochtiefe = 1 Stufe gilt NICHT als Mass (Fenster Sued 0,050), 3 Stufen schon;
(c) Ortstein-Vorsprung 0,03 m unter der Stufe: Median-Differenz 0 oder 0,05 (Scheinwert), Teilstufen-Mittel trifft 0,03 +- 0,01;
ROT: (d) Seiten ohne Streuung ueber 2 Stufen (kein Dither) -> keine Teilstufen-Aussage; (e) gleiche Verteilung -> keine Differenz;
(f) schlitze_wandbild.eintrag: 1-Stufen-Lochtiefe -> ANNAHME-Fallback mit Grund; (g) ortsteine.vorsprung_messen nutzt das Teilstufen-Mittel;
(h) ortsteine_bauen: ungemessene Kante erbt die Formfamilie (>= 3 gemessene Kanten), sonst Druckmass.
"""
import os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import sweep_aufloesung as SA
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def quant(x, s=0.05, off=0.004):
    return np.round((x - off) / s) * s + off


def main():
    rng = np.random.default_rng(5)
    w = quant(rng.normal(0.0, 0.08, 5000)); s = SA.stufe(w)
    pruef(s is not None and abs(s - 0.05) < 1e-6, f"(a) Stufe aus den Werten: {s}")
    pruef(not SA.aufgeloest(0.05, s) and SA.aufgeloest(0.15, s) and SA.aufgeloest(0.05, None), "(b) 1 Stufe = nicht aufgeloest, 3 Stufen = Mass, ohne Stufe altes Verhalten")
    stein = quant(rng.normal(0.03, 0.04, 1500)); putz = quant(rng.normal(0.0, 0.04, 3000))
    dm = float(np.median(stein) - np.median(putz)); dt, se, gr = SA.teilstufen_differenz(stein, putz, s)
    pruef(dm in (0.0, 0.05) or abs(dm) < 1e-9 or abs(dm - 0.05) < 1e-9, f"(c) Median-Differenz springt um ganze Stufen: {dm:+.3f}")
    pruef(dt is not None and abs(dt - 0.03) <= 0.01, f"(c) Teilstufen-Mittel trifft 0,03: {dt} +- {se} ({gr})")
    st2 = quant(np.full(500, 0.03) + rng.normal(0, 0.002, 500)); pu2 = quant(np.full(500, 0.0) + rng.normal(0, 0.002, 500))
    d2, _, g2 = SA.teilstufen_differenz(st2, pu2, s)
    pruef(d2 is None and "Dither" in g2, f"ROT (d) ohne Streuung ueber 2 Stufen keine Teilstufen-Aussage: {g2}")
    d3, _, g3 = SA.teilstufen_differenz(quant(rng.normal(0, 0.04, 1000)), quant(rng.normal(0, 0.04, 1000)), s)
    pruef(d3 is None, f"ROT (e) gleiche Verteilung -> keine Differenz: {g3}")
    # (f) schlitze_wandbild.eintrag mit einem Sweep, dessen Loch genau eine Stufe hinter dem Ring liegt
    import schlitze_wandbild as SW
    Hh, Ww, c = 120, 120, 0.02; ww = quant(rng.normal(0.0, 0.03, (Hh, Ww))); ww[50:70, 50:70] = quant(rng.normal(-0.05, 0.005, (20, 20)))
    npz = dict(w=ww, gut=np.ones((Hh, Ww), bool), zelle=c, u0=0.0, z1=2.4)
    k = dict(aufloesung_m=0.01, L=40, hintergrund_L=150, fuellung=0.9)
    e = SW.eintrag(k, 4, 6, [1.0, 1.4, 1.0, 1.4], [0.01] * 4, npz)
    pruef(e["tiefe"] == 0.12 and "unter der Aufloesung" in e["tiefe_quelle"] and e.get("tiefe_unaufgeloest"), f"(f) 1-Stufen-Lochtiefe -> ANNAHME mit Grund: {e['tiefe']} {e['tiefe_quelle'][:110]}")
    ww2 = ww.copy(); ww2[50:70, 50:70] = quant(rng.normal(-0.25, 0.005, (20, 20)))
    e2 = SW.eintrag(k, 4, 6, [1.0, 1.4, 1.0, 1.4], [0.01] * 4, dict(npz, w=ww2))
    pruef(abs(e2["tiefe"] - 0.25) <= 0.03 and "Ebenen-Sweep" in e2["tiefe_quelle"], f"ROT (f) aufgeloeste Lochtiefe 0,25 bleibt Messung: {e2['tiefe']} {e2['tiefe_quelle'][:60]}")
    # (g) ortsteine.vorsprung_messen: Stein 0,03 vor dem Putz, Sweep quantisiert
    import ortsteine as OT
    Hc, Wc, cc = 200, 100, 0.04
    wt = quant(rng.normal(0.0, 0.04, (Hc, Wc))); wt[:, :20] = quant(rng.normal(0.03, 0.04, (Hc, 20)))
    T = dict(w=wt, gut=np.ones((Hc, Wc), bool), zelle=cc, u0=0.0, z1=8.0)
    kl = np.full((Hc, Wc), 2, np.int8); kl[:, :20] = 1
    R = dict(u0=0.0, z1=8.0)
    v, vq = OT.vorsprung_messen(T, None, kl, cc, R, [(0.5, 7.5, 0.0, 0.8, 0.9, 1.7)])
    pruef(v is not None and abs(v - 0.03) <= 0.012 and "Teilstufen" in vq, f"(g) Ortstein-Vorsprung unter der Stufe gemessen: {v} ({vq[:120]})")
    # (h) Formfamilie in ortsteine_bauen (nur die Wahl des Vorsprungs, Bau an einem Quader)
    import bauteile as BT
    Wd = BT.Wand([0.0, 0.0], [1.0, 0.0], aussen=[0.0, -5.0]); kp = Wd.kasten(0.0, 6.0, 0.0, 6.0, -2.0, 0.0)
    stn = [dict(z0=0.5 + 0.5 * i, z1=0.95 + 0.5 * i, b=0.6 if i % 2 else 0.35) for i in range(6)]
    def kante(vm, ende="anfang", r=1, u=0.0):
        return dict(ende=ende, u_kante=u, u_stein=u, richtung=r, z0=0.5, z1=3.5, lagen=6, lang_m=0.6, kurz_m=0.35, zahnung=0.25, vorsprung_m=vm, vorsprung_quelle="x",
                    fotos_bestaetigt=5, tor=dict(bestanden=True, iou=0.9, deckung=1.0), steine=stn)
    J = dict(fassaden=[dict(id="fa", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], kanten=[kante(None), kante(0.06, "ende", -1, 6.0)]),
                       dict(id="fb", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], kanten=[]), dict(id="fc", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], kanten=[])])
    _, b1 = OT.ortsteine_bauen(kp, J)
    v1 = [b.get("vorsprung_m") for b in b1 if "Ortsteine/" in b["element"]]
    pruef(len(v1) == 2 and abs(v1[0] - OT.druck_m(0.5)) < 1e-3, f"ROT (h) nur 1 gemessene Kante -> keine Formfamilie, Druckmass: {v1}")
    J["fassaden"][1]["kanten"] = [kante(0.06, "ende", -1, 6.0)]; J["fassaden"][2]["kanten"] = [kante(0.07, "ende", -1, 6.0)]
    _, b2 = OT.ortsteine_bauen(kp, J)
    v2 = [(b.get("vorsprung_m"), b.get("hinweis", "")) for b in b2 if "Ortsteine/" in b["element"] and "fa am Wandanfang" in b["element"]]
    pruef(len(v2) == 1 and abs(v2[0][0] - 0.06) < 1e-3 and "Formfamilie" in v2[0][1], f"(h) ungemessene Kante erbt die Formfamilie (3 gemessen): {[(x[0], x[1][:70]) for x in v2]}")
    print(f"test_sweep_aufloesung: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
