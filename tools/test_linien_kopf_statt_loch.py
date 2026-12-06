#!/usr/bin/env python3
"""test_linien_kopf_statt_loch.py - Vorsprung schlaegt Loch: dunkler VORSTEHENDER Balkenkopf als 'Fenster' erkannt (Fleck auto12051442#1, 05.12.2026), < 5 s, nur CPU.

Aufruf: tools/py tools/test_linien_kopf_statt_loch.py   (rc 0 = alle Proben gruen, rc 1 = Fehler)
Befund: Abweichungsfinder Lauf auto12051442 #1 'versetzt' Sued z 35,1 (S 4,08, 39 Fotos), Element balkenkopf_f01_z354-358. Foto: zwei dunkle, VORSTEHENDE
Konsolen (Schlagschatten darunter) links/rechts ueber der Uhr bei z ~34,3-34,8. Kette: schlitze_wandbild/oeffnung_bauart hielten die dunklen Bloecke fuer kleine
Loecher (fenster_auto f01 u -3,14..-2,81 / 2,51..2,87 z 33,9-34,7, tiefe 'ANNAHME 0.12 m (Sweep im Loch nicht messbar)', ebenso f00). Deren Ausschlussrechteck
(ausschluss: Fenster mit Sohlbank/Sturz) loeschte in linien_bauteile die ECHTEN Koepfe; uebrig blieb ein Randhaufen darueber (z 35,4-35,8, 3 Fotos) ->
Modell: Loch an der Kopfstelle + Kopf 1 m zu hoch = 'versetzt'.
KLASSE: eine Ausschlusszone, deren Bauteil selbst nur ANGENOMMENE Tiefe hat (Loch ohne Tiefenmessung), darf die Tiefenmessung eines anderen Bauteils nicht
unterdruecken. Regel (generisch): Fensterrechteck mit tiefe_quelle 'ANNAHME...' sperrt die Balkenkopf-Suche NICHT; ein Kopf darin zaehlt nur mit eigener
Mehrfoto-Parallaxe (einzel_belegt) und WIDERLEGT dann das Loch (linien_auto.json fassaden.<fid>.fenster_widerlegt -> fassaden_kette.fenster_fuer_bau baut
es nicht); ohne Parallaxe-Beleg wird der Haufen verworfen (kein Loch-und-Kopf-Doppel).
Gegenproben: Fenster mit GEMESSENER Tiefe sperrt weiter; unbelegter Haufen im Annahme-Fenster widerlegt nichts; Fenster ausserhalb bleibt gebaut.
"""
import sys, os, json, tempfile, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import linien_bauteile as L
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def wuerfel(rng, P, Rf, u0, u1, z0, z1, w=0.22, n=60):
    P.append(np.c_[rng.uniform(u0, u1, n), rng.uniform(z0, z1, n), rng.normal(w, 0.02, n)]); Rf.append(rng.integers(0, 8, n))


ANN = "ANNAHME 0.12 m (Sweep im Loch nicht messbar); Bau mindestens Druckmindestmass"


def main():
    rng = np.random.default_rng(7); dmin = 0.0696; zone = [-6, 6, 0, 40]
    # Fensterliste wie fenster_auto f01 auto12051442: zwei 'Loecher' an den Konsolen (Tiefe ANNAHME), ein drittes Annahme-Loch ueber einem flachen Fleck,
    # ein echtes Fenster mit GEMESSENER Tiefe (Sohlbank-Haufen davor darf weiter kein Kopf werden)
    fen = [dict(u0=-3.14, u1=-2.81, z0=33.89, z1=34.74, tiefe=0.12, tiefe_quelle=ANN),
           dict(u0=2.51, u1=2.87, z0=33.85, z1=34.69, tiefe=0.12, tiefe_quelle=ANN),
           dict(u0=-0.2, u1=0.2, z0=28.0, z1=28.6, tiefe=0.12, tiefe_quelle=ANN),
           dict(u0=-1.0, u1=1.0, z0=17.5, z1=18.8, tiefe=0.31, tiefe_quelle="Sweep im Loch (14 Fotos)")]
    R, zmin, zmax = L.ausschluss("f01", dict(fenster=dict(f01=dict(fenster=fen))), zone)
    P, Rf = [], []
    wuerfel(rng, P, Rf, -3.3, -2.7, 34.2, 34.8); wuerfel(rng, P, Rf, 2.4, 3.0, 34.2, 34.8)        # die zwei Konsolen (stehen vor)
    wuerfel(rng, P, Rf, -0.2, 0.2, 28.0, 28.5)                                                    # Haufen im dritten Annahme-Loch (Parallaxe: flach)
    wuerfel(rng, P, Rf, -0.6, -0.1, 17.3, 17.6)                                                   # Sohlbank-Haufen am echten Fenster
    P = np.vstack(P); Rf = np.concatenate(Rf)

    def messen(h):
        if abs(h["u"]) < 0.5 and h["z"] > 25: return dict(d=0.03, streuung=0.05, fotos=8, d_ortho=0.02)   # flach -> kein Beleg
        return dict(d=0.24, streuung=0.03, fotos=16, d_ortho=0.20)                                    # Konsolen: Mehrfoto-Parallaxe belegt
    rk, Hk = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, zone, R, zmin, zmax, [], dmin, messen)
    lage = [(r["n"], r["u"], r["z0"], r["z1"]) for r in rk]
    pruef(any(r["n"] == 2 and abs(r["u"][0] + 3.0) < 0.2 and abs(r["u"][1] - 2.7) < 0.2 and 33.8 <= r["z0"] <= 34.5 for r in rk),
          f"ROT-FALL Konsolen-Reihe u -3,0/+2,7 z 34,2-34,8 wird gebaut, obwohl dort ein Annahme-Loch liegt: Reihen {lage}")
    # 06.12.2026 (test_kopf_parallaxe_vorlage): Umriss des Kopfes = widerlegter Wandbild-Kasten (dunkle Stirnflaeche), nicht die Sweep-Haufen-Box
    pruef(any(r["n"] == 2 and abs(r["z0"] - 33.87) < 0.03 and abs(r["z1"] - 34.715) < 0.03 and abs(r["b"] - 0.345) < 0.03 for r in rk),
          f"Kopf-Umriss aus dem widerlegten Wandbild-Kasten (z 33,85-34,74, b 0,33/0,36): Reihen {[(r['n'], r['z0'], r['z1'], r['b']) for r in rk]}")
    wid = L.fenster_widerlegt(rk)
    pruef(len(wid) == 2 and {round(x["u0"], 2) for x in wid} == {-3.14, 2.51}, f"beide Annahme-Loecher an den Konsolen widerlegt: {[(x['u0'], x['z0']) for x in wid]}")
    pruef(all("Parallaxe" in x.get("grund", "") for x in wid), f"Grund nennt die Parallaxe: {[x.get('grund', '')[:80] for x in wid]}")
    pruef(not any(abs(r["u"][0]) < 0.5 and r["z0"] > 25 for r in rk) and not any(abs(x["u0"] + 0.2) < 0.01 for x in wid),
          f"Gegenprobe: Haufen im Annahme-Loch OHNE Parallaxe-Beleg wird kein Kopf und widerlegt das Loch nicht: Reihen {lage}")
    pruef(any(h.get("verworfen") and abs(h["u"]) < 0.5 and h["z"] > 25 for h in Hk), "Gegenprobe: dieser Haufen steht mit Grund in der Verwurfsliste")
    pruef(not any(r["z0"] < 20 for r in rk), f"Gegenprobe: Fenster mit GEMESSENER Tiefe sperrt die Kopfsuche weiter (Sohlbank z 17,3): Reihen {lage}")
    pruef(L.in_zone(-3.2, -2.8, 34.4, R) is not None, "Kanten-Ausschluss (Sohlbank/Sturz) bleibt fuer waagerechte Linien unveraendert")

    # Phantomreihe wie f01 auto12051442 z 35,4-35,8: zwei Sweep-Haufen (Ausladung ueber Schwelle), Parallaxe gemessen aber stuetzt keinen Vorsprung
    # (0,16 +- 0,23 aus 3 Fotos bzw. 0,05 +- 0,10 aus 4) -> keine Reihe; Gegenprobe: dieselbe Reihe mit belegter Parallaxe bleibt
    P2, R2 = [], []
    for uc in (-3.05, 1.05): wuerfel(rng, P2, R2, uc - 0.35, uc + 0.35, 35.4, 35.8, w=0.28)
    P2 = np.vstack(P2); R2 = np.concatenate(R2)
    unschl = lambda h: dict(d=0.16, streuung=0.233, fotos=3, d_ortho=0.09) if h["u"] > 0 else dict(d=0.05, streuung=0.10, fotos=4, d_ortho=0.03)
    rk5, Hk5 = L.balkenkoepfe(P2[:, 0], P2[:, 1], P2[:, 2], R2, zone, [], 0.3, 39.0, [], dmin, unschl)
    pruef(not rk5, f"ROT-FALL Sweep-Reihe mit gemessener, aber nicht stuetzender Parallaxe wird nicht gebaut: {[(r['n'], r['u'], r['z0']) for r in rk5]}")
    pruef(sum(1 for h in Hk5 if "keinen Vorsprung" in str(h.get("verworfen"))) == 2, f"beide Haufen mit Grund verworfen: {[str(h.get('verworfen'))[:60] for h in Hk5]}")
    rk6, _ = L.balkenkoepfe(P2[:, 0], P2[:, 1], P2[:, 2], R2, zone, [], 0.3, 39.0, [], dmin, lambda h: dict(d=0.25, streuung=0.04, fotos=9, d_ortho=0.2))
    pruef(len(rk6) == 1 and rk6[0]["n"] == 2, f"Gegenprobe: dieselbe Reihe mit belegter Parallaxe bleibt: {[(r['n'], r['u']) for r in rk6]}")
    rk7, _ = L.balkenkoepfe(P2[:, 0], P2[:, 1], P2[:, 2], R2, zone, [], 0.3, 39.0, [], dmin, lambda h: None)
    pruef(len(rk7) == 1 and rk7[0]["n"] == 2, f"Gegenprobe: ohne Parallaxe-Messung (Fotos decken nicht) bleibt die Sweep-Reihe wie bisher: {[(r['n'], r['u']) for r in rk7]}")

    # Generator-Seite: fassaden_kette.fenster_fuer_bau baut widerlegte Loecher nicht (auch ohne Relief/fassaden_kette.json)
    import fassaden_kette as FK
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(os.path.join(t, "audit")); oj = os.path.join(t, "objekt.json"); json.dump({}, open(oj, "w"))
        fa = os.path.join(t, "audit", "fenster_auto.json")
        json.dump(dict(f01=dict(o=[0, 0], d=[1, 0], n=[0, -1], fenster=[dict(x) for x in fen])), open(fa, "w"))
        json.dump(dict(fassaden=dict(f01=dict(fenster_widerlegt=wid))), open(os.path.join(t, "audit", "linien_auto.json"), "w"))
        aus = FK.fenster_fuer_bau(oj, fa); D = json.load(open(aus))["f01"]
        pruef(len(D["fenster"]) == 2 and not any(abs(x["u0"] + 3.14) < 0.01 or abs(x["u0"] - 2.51) < 0.01 for x in D["fenster"]),
              f"ROT-FALL Generator: widerlegte Loecher nicht gebaut, die anderen 2 bleiben: {[(x['u0'], x['z0']) for x in D['fenster']]}")
        pruef(len(D.get("fenster_widerlegt") or []) == 2, f"widerlegte Loecher im Beleg fenster_bau.json fenster_widerlegt: {len(D.get('fenster_widerlegt') or [])}")
        json.dump(dict(fassaden=dict()), open(os.path.join(t, "audit", "linien_auto.json"), "w"))
        D2 = json.load(open(FK.fenster_fuer_bau(oj, fa)))["f01"]
        pruef(len(D2["fenster"]) == 4, f"Gegenprobe: ohne Widerlegung bleiben alle 4 Fenster: {len(D2['fenster'])}")
    print(f"test_linien_kopf_statt_loch: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
