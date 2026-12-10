#!/usr/bin/env python3
"""test_gitter_ursprung.py - Regionen-Abstimmung der gepaarten Foto-Tore (aenderung_foto_tor.regionen, genutzt von bestenliste_tor) darf nicht am
willkuerlichen URSPRUNG des Voxelgitters haengen (10.12.2026, Planschritt M1, Klasse "Urteil kippt ohne echte Aenderung").

Gemessen (Nullpaar, dieselben Finder-Masken aus dem Cache, nur Gitter-Ursprung verschoben, /media/oem/rcdaten/tmp/m1_null/nullpaar_bestenliste.py):
  kurz_20261210_065409: Bestenliste-Rot 23/21/25/24 Regionen, 809/953/883/889 m Kante (Versatz 0, 1/2, 1/4 Voxel, 1/2 nur x)
  kurz_20261210_040357: 23/21/25/24 Regionen, 818/955/892/898 m   (Versatz 0 = Lauf exakt nachgerechnet: 23 Regionen 817,9 m)
Fix: gemittelte verschobene Gitter (ASH, regionen_ash): Abstimmung auf ASH_TEILUNG^3 (27) Gittern, Feinzelle in der Mehrheit -> Region.
  Nullbeweis echt (schiefe Urspruenge 1/4, 1/2, x-1/2, (0,3;0,7;0,1) Voxel): rote Kante Spanne 065409 144 -> 38 m, 040357 137 -> 27 m, 004631 189 -> 44 m.
  1 Zufallsszenen (Kantenzuege, je 3-9 Fotos mit Rauschen), Gitter-Ursprung in 8 Schritten verschoben: Spanne der roten Gesamtlaenge und der
    Regionszahl ueber die Verschiebungen. ROT, wenn die neue Spanne nicht <= ASH_SOLL x alte ist (alt: Gitter 0) oder ein Ursprung die Zahl kippt
    haeufiger als alt.
  2 Gegenprobe: gleiche Masken alt/neu -> keine Region; klare Aenderung (Zug 4 m, 10 Fotos) -> genau 1 Region schlechter, Laenge im Rahmen der alten (+-30 %).
  3 Feinzellen fehlen (alte Masken ohne voxel_fein) -> altes Gitter, kein Absturz (sichtbar: Feld 'gitter' fehlt).
  4 Quelltext: regionen_ash ohne Orts-/Lauf-Literale.
Netzfrei, ohne GPU, < 30 s. Aufruf: python3 -I tools/test_gitter_ursprung.py"""
import os, sys, re, inspect
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []
ASH_SOLL = 0.5


def pruef(b, t):
    print(("ok   " if b else "FEHLER ") + t)
    if not b: F.append(t)


def fotos_aus_punkten(AT, faelle, versatz, T):
    """faelle: je Foto [(P (n,3), l (n,), s 0/1)] -> fotos mit voxel (Gitter) und voxel_fein, Ursprung um versatz verschoben."""
    out = []
    for nr, teile in faelle:
        vox, fein = {}, {}
        for P, L, s in teile:
            for ziel, kante in ((vox, AT.BUENDEL_M), (fein, AT.BUENDEL_M / T)):
                kk = np.floor((P + versatz) / kante).astype(np.int64)
                for key, l in zip(map(tuple, kk.tolist()), L):
                    e = ziel.setdefault(key, [0.0, 0.0]); e[s] += float(l)
        out.append(dict(nr=nr, voxel=vox, voxel_fein=fein))
    return out


def zug(rng, a, b, n=200, rausch=0.03):
    t = np.linspace(0, 1, n)[:, None]; P = a + (b - a) * t + rng.normal(0, rausch, (n, 3))
    return P, np.full(n, np.linalg.norm(b - a) / n * 1.0)


def szene(rng):
    """3-5 Kantenzuege (0,5-4 m), je Zug zufaellig 3-9 Fotos schlechter, 0-2 besser; Laenge je Pixel so, dass einzelne Voxel nahe STIMME_M liegen."""
    nfotos = 12; faelle = {f"f{i}": [] for i in range(nfotos)}
    for _ in range(rng.integers(3, 6)):
        a = rng.uniform(-5, 5, 3); d = rng.normal(0, 1, 3); d /= np.linalg.norm(d); b = a + d * rng.uniform(0.5, 4.0)
        fs = rng.choice(nfotos, rng.integers(3, 10), replace=False); fb = rng.choice([i for i in range(nfotos) if i not in fs], rng.integers(0, 3), replace=False)
        for i in fs: P, L = zug(rng, a, b); faelle[f"f{i}"].append((P, L * rng.uniform(0.6, 1.6), 0))
        for i in fb: P, L = zug(rng, a, b); faelle[f"f{i}"].append((P, L * rng.uniform(0.6, 1.6), 1))
    return list(faelle.items())


def reg(AT, f, ash=None):
    try: return AT.regionen(f) if ash is None else AT.regionen(f, ash=ash)
    except TypeError: return AT.regionen(f)                                   # alte Fassung ohne Schalter


def kennzahlen(R):
    S = [r for r in R if r["urteil"] == "schlechter"]
    return len(S), sum(r["laenge_m"] for r in S)


def main():
    import aenderung_foto_tor as AT
    hat = hasattr(AT, "regionen_ash")
    T = getattr(AT, "ASH_TEILUNG", 2); B = AT.BUENDEL_M
    vers = [np.array(v) * B for v in ([0, 0, 0], [.25, .25, .25], [.5, .5, .5], [.75, .75, .75], [.5, 0, 0], [0, .5, 0], [.3, .7, .1], [.9, .2, .6])]
    sp_alt, sp_neu, nk_alt, nk_neu = [], [], 0, 0
    for seed in range(12):
        rng = np.random.default_rng(seed); fa = szene(rng)
        A = [kennzahlen(reg(AT, fotos_aus_punkten(AT, fa, v, T), False)) for v in vers]
        N = [kennzahlen(reg(AT, fotos_aus_punkten(AT, fa, v, T))) for v in vers] if hat else A
        sp_alt.append(max(x[1] for x in A) - min(x[1] for x in A)); sp_neu.append(max(x[1] for x in N) - min(x[1] for x in N))
        nk_alt += len({x[0] for x in A}) > 1; nk_neu += len({x[0] for x in N}) > 1
    sa, sn = float(np.sum(sp_alt)), float(np.sum(sp_neu))
    print(f"     Spanne rote Laenge ueber 8 Urspruenge, Summe 12 Szenen: alt {sa:.1f} m, neu {sn:.1f} m; Szenen mit kippender Regionszahl alt {nk_alt}, neu {nk_neu}")
    pruef(hat, "1 aenderung_foto_tor.regionen_ash vorhanden (alt: ein Gitter, Ursprung 0)")
    pruef(hat and sn <= ASH_SOLL * sa, f"1 Gitter-Ursprung: Spanne neu {sn:.1f} <= {ASH_SOLL} x alt {sa:.1f} m")
    pruef(hat and nk_neu <= nk_alt, f"1 Regionszahl kippt nicht haeufiger ({nk_neu} <= {nk_alt} Szenen)")
    # 2 Gegenprobe
    pruef(AT.regionen([dict(nr="a", voxel={}, voxel_fein={}), dict(nr="b", voxel={}, voxel_fein={})]) == [], "2 keine Aenderung -> keine Region")
    rng = np.random.default_rng(99); a = np.array([1.0, 2.0, 3.0]); b = a + np.array([4.0, 0, 0])
    fa = [(f"g{i}", [(lambda P_L: (P_L[0], P_L[1] * 2.0, 0))(zug(rng, a, b))]) for i in range(10)]
    # Laenge der klaren Aenderung haengt im ALTEN Messgeraet selbst am Ursprung (gemessen: 224 oder 447 m je Ursprung, Faktor 2) -> Bezug = Mittel der alten
    # Laengen ueber die Urspruenge (ASH schaetzt genau dieses Mittel); die Meldeschwelle MELDE_M bleibt so auf derselben Skala.
    La = [kennzahlen(reg(AT, fotos_aus_punkten(AT, fa, v, T), False))[1] for v in vers]; Lm = float(np.mean(La))
    Rn = reg(AT, fotos_aus_punkten(AT, fa, np.zeros(3), T)); sn_ = [r for r in Rn if r["urteil"] == "schlechter"]
    pruef(len(sn_) == 1 and abs(sn_[0]["laenge_m"] - Lm) <= 0.3 * Lm and sn_[0]["n_schlechter"] == 10,
          f"2 klare Aenderung: 1 Region, Laenge neu {sn_[0]['laenge_m'] if sn_ else '-'} m gegen Mittel alt {Lm:.0f} m (alt je Ursprung {sorted(round(x) for x in La)}), Fotos {sn_[0]['n_schlechter'] if sn_ else '-'}")
    # 2c Foto ohne Aenderung (frueher Ausstieg in masken_vergleich, MIN_AENDER_PX) darf das ASH-Messgeraet nicht abschalten
    gem = fotos_aus_punkten(AT, fa, np.zeros(3), T) + [dict(nr="leer", aender_px=3, voxel={})]
    Rg = reg(AT, gem)
    pruef(hat and any(r.get("gitter") for r in Rg), "2c Foto ohne Aenderungspixel dazwischen -> weiter gemittelte Gitter (Feld 'gitter')")
    # 3 alte Masken ohne Feinzellen
    alt_f = [dict(nr=x["nr"], voxel=x["voxel"]) for x in fotos_aus_punkten(AT, fa, np.zeros(3), T)]
    R3 = AT.regionen(alt_f)
    pruef(len([r for r in R3 if r["urteil"] == "schlechter"]) == 1 and all("gitter" not in r for r in R3), "3 ohne voxel_fein: ein Gitter wie bisher (Feld 'gitter' fehlt)")
    if hat:
        src = re.sub(r'""".*?"""', "", inspect.getsource(AT.regionen_ash), flags=re.S)
        pruef(not re.search(r"kurz_2026|schwabentor|\b0\.\d{3,}\b", src), "4 regionen_ash ohne Lauf-/Orts-Literale")
    print(f"test_gitter_ursprung: {len(F)} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
