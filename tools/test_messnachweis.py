#!/usr/bin/env python3
"""test_messnachweis.py - Attrappen-Test fuer tools/messnachweis.py (Positivkontrolle + Rauschband), ohne Finder/GPU, < 2 s.
Prueft: (1) Wandebene = aeusserste dominante Ebene; Wand-Versatz bewegt nur die Wandschicht um genau d nach AUSSEN; (2) Teil entfernen drueckt nur den
Vorsprung auf die Ebene; (3) Lot kippen: Fuss fest, Kopf wandert h*tan(w) zur gewaehlten Seite; (4) Teilsatz 80 %, fester Seed, Reihenfolge erhalten;
(5) gepaarte Kennzahlen: Restwert nur auf gemeinsamen Fotos, je Seite, Schwere je Seite, Vorzeichen + = schlechter; (6) Band = Quantil, nicht max x 1,5;
(7) Nachweis-Urteil (im_band / nachweisbar / falsches_vorzeichen) und kleinste Dosis; (8) gemischtes Messgeraet (finder_version) -> ValueError.
ROTER GEGENTEST: dieselben Pruefungen gegen sabotierte Fassungen (Versatz nach innen, Band = max x 1,5, Restwert ungepaart, Vorzeichen egal)
muessen jeweils FEHLER finden - sonst sind die Pruefungen blind.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_messnachweis.py"""
import os, sys, types, contextlib, io
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import messnachweis as MN

KONV = {"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}


def kasten():
    """Wuerfel 0..10 (x, y), 0..20 (z) mit Vorsprung am +x (Nord) bei z 5..8: 8 Punkte des Wuerfels + 8 Punkte Vorsprung (getrennte Netze reichen)."""
    import trimesh
    a = trimesh.creation.box(extents=(10, 10, 20)); a.apply_translation((5, 5, 10))
    b = trimesh.creation.box(extents=(2, 4, 3)); b.apply_translation((11, 5, 6.5))
    m = trimesh.util.concatenate([a, b]); return np.asarray(m.vertices, float), np.asarray(m.faces)


def abw(rest, flecken, ver="v1"):
    return dict(finder_version=ver, rest_je_foto={k: dict(rest_m=v) for k, v in rest.items()},
                befunde=[dict(art="fehlt_kante", mitte=[0, 0, 0], schwere=s, seite=si, id=i) for i, (si, s) in enumerate(flecken)])


def pruefungen(M):
    """-> Liste der Fehltexte (leer = alles richtig)."""
    F = []
    def p(ok, t):
        if not ok: F.append(t)
    V, Fa = kasten()
    ax, vz = M.achse_von("West", KONV); p((ax, vz) == (1, 1), "achse_von West != (+y)")
    e = M.wandebene(V, Fa, ax, vz); p(abs(e - 10) < 1e-6, f"Wandebene West {e} != 10")
    W, n = M.wand_versetzen(V, ax, vz, e, 0.5, schnitt=1)
    mv = W[:, 1] - V[:, 1]; p(np.allclose(mv[V[:, 1] > 9], 0.5) and np.allclose(mv[V[:, 1] <= 9], 0), "Wand-Versatz nicht genau +0,5 nach aussen nur Wandschicht")
    ax, vz = M.achse_von("Nord", KONV); e = M.wandebene(V, Fa, ax, vz); p(abs(e - 10) < 1e-6, f"Wandebene Nord {e} != 10 (Vorsprung zu klein fuer dominant)")
    W, n = M.teil_entfernen(V, ax, vz, e, z_max=15, vorsprung=0.5)
    p(n == 4 and np.allclose(W[V[:, 0] > 10.5, 0], 10) and np.allclose(W[V[:, 0] <= 10.5], V[V[:, 0] <= 10.5]), f"Teil entfernen falsch ({n} Punkte)")
    W, _ = M.lot_kippen(V, 0.5, 0, 1); top = V[:, 2] == V[:, 2].max(); fuss = V[:, 2] == V[:, 2].min()
    dx = (W[top, 0] - V[top, 0]).mean(); p(abs(dx - 20 * np.tan(np.radians(0.5))) < 1e-3, f"Lot: Kopf {dx:.4f} statt h*tan(w) nach Nord")
    p(np.allclose(W[fuss, 2], V[fuss, 2], atol=0.1) and abs((W[fuss, 0] - V[fuss, 0]).mean()) < 1e-3, "Lot: Fuss nicht fest")
    L = [f"f{i:03d}" for i in range(100)]; s1 = M.teilsatz(L, 1); s1b = M.teilsatz(L, 1); s2 = M.teilsatz(L, 2)
    p(len(s1) == 80 and s1 == s1b and s1 != s2 and s1 == [x for x in L if x in set(s1)], "Teilsatz nicht 80 %/Seed-fest/Reihenfolge")
    sf = {"a": "Nord", "b": "West", "c": "West", "d": "Ost"}
    alt = abw({"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0}, [("West", 2.0), ("Nord", 1.0)])
    neu = abw({"a": 1.0, "b": 1.5, "c": 1.2, "x": 9.0}, [("West", 3.5), ("Nord", 1.0), ("West", 0.5)])
    k = M.kennzahlen_paar(alt, neu, sf)
    p(k["n_gemeinsam"] == 3 and abs(k["rest_summe_m"] - 0.7) < 1e-9, f"Restwert nicht gepaart: {k['rest_summe_m']} ({k['n_gemeinsam']} gem.)")
    p(abs(k["rest_je_seite_m"]["West"] - 0.7) < 1e-9 and k["rest_je_seite_m"]["Nord"] == 0, "Restwert je Seite falsch")
    p(abs(k["schwere"] - 2.0) < 1e-9 and abs(k["schwere_je_seite"]["West"] - 2.0) < 1e-9 and k["d_flecken"] == 1, "Schwere/Flecken je Seite falsch")
    P = [dict(rest_summe_m=x, rest_mittel_m=0.0, schwere=x, d_flecken=0, rest_je_seite_m={s: x for s in MN.SEITEN}, schwere_je_seite={s: x for s in MN.SEITEN})
         for x in [0.1] * 19 + [5.0]]
    B = M.band_aus_paaren(P); p(B["schwere"]["p95"] < 1.0 and B["schwere"]["max"] == 5.0, f"Band nicht Quantil: p95 {B['schwere']['p95']}")
    p(M.nachweis(0.05, 0.1) == "im_band" and M.nachweis(0.5, 0.1) == "nachweisbar" and M.nachweis(-0.5, 0.1) == "falsches_vorzeichen", "Nachweis-Urteil falsch")
    d, s = M.kleinste_dosis([0.05, 0.15, 0.30], [1.0, 3.0, 6.0], 2.0); p(d is not None and abs(d - 0.1) < 1e-6, f"kleinste Dosis {d} != 0,1")
    d, s = M.kleinste_dosis([0.05, 0.15, 0.30], [0.265, 1.555, 4.007], 0.0312)    # echte Wand-Dosen 17.12. (konvex): zwischen 0 und 5 cm interpolieren
    p(d is not None and abs(d - 0.05 * 0.0312 / 0.265) < 1e-4, f"kleinste Dosis konvex {d} != {0.05 * 0.0312 / 0.265:.4f} (Gerade durch 0 ueberschaetzt)")
    p(M.kleinste_dosis([0.05], [0.01], 0.0312) == (None, None), "kleinste Dosis ohne Nachweis nicht None")
    try: M.kennzahlen_paar(alt, abw({"a": 1.0}, [], ver="v2"), sf); p(False, "gemischtes Messgeraet nicht erkannt")
    except ValueError: pass
    return F


def sabotage(**ers):
    m = types.ModuleType("mn_sabotiert"); m.__dict__.update({k: v for k, v in MN.__dict__.items() if not k.startswith("__")}); m.__dict__.update(ers); return m


def main():
    F = pruefungen(MN)
    for f in F: print("FEHLER " + f)
    if not F: print("ok    messnachweis: Varianten, Teilsatz, gepaarte Kennzahlen, Band-Quantil, Nachweis, Messgeraet-Mischung")
    orig_band = MN.band_aus_paaren
    def band_max15(P):
        B = orig_band(P)
        for g in ("schwere", "rest_summe_m"): B[g]["p95"] = B[g]["max"] * 1.5
        return B
    def kz_ungepaart(alt, neu, sf):
        k = MN.kennzahlen_paar(alt, neu, sf); r = lambda e: sum(v["rest_m"] for v in e["rest_je_foto"].values()); k["rest_summe_m"] = round(r(neu) - r(alt), 4); return k
    S = dict(versatz_innen=dict(wand_versetzen=lambda V, ax, vz, e, d, schnitt=6: MN.wand_versetzen(V, ax, -vz, e, d, schnitt)),
             band_max_mal_1_5=dict(band_aus_paaren=band_max15), restwert_ungepaart=dict(kennzahlen_paar=kz_ungepaart),
             gerade_durch_null=dict(kleinste_dosis=lambda ds, ws, b: ((lambda st: (round(b / st, 4), st) if st > 0 else (None, None))(sum(d * w for d, w in zip(ds, ws)) / sum(d * d for d in ds)))),
             vorzeichen_egal=dict(nachweis=lambda w, b, erwartet=1: "nachweisbar" if w is not None and abs(w) > b else "im_band"))
    for n, ers in S.items():
        with contextlib.redirect_stdout(io.StringIO()): G = pruefungen(sabotage(**ers))
        if G: print(f"ok    roter Gegentest {n}: {len(G)} Fehler gefunden ({G[0][:60]})")
        else: print(f"FEHLER roter Gegentest {n}: Pruefungen blind"); F.append(n)
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
