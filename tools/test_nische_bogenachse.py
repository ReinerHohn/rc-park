#!/usr/bin/env python3
"""test_nische_bogenachse.py - fester synthetischer Test (16.12.2026, Planschritt P-N), < 30 s, nur CPU.
Befund (Wahl-Datei modelle/schwabentor-1122/wahlen/abweichung_wahl.json, zone:fenster_f00_u22_z235-254 'lage'; Lauf kurz_20261216_092156): das rechte
Rundbogenfenster Nord f00 sass seitlich versetzt im Blendbogen. Zwei Klassen (Werkzeug tools/nischen_fenster.py):
  A RAHMEN OHNE BOGENACHSE: die Nischenlaibung rastete auf die starke Aussenkante der Fenster-Gewaendestufe statt auf die weiche Nischenkante (Licht von
    einer Seite). Synthetisch: Nische -1..1 (rund), Gewaende -0,35..0,35 hell mit harten Kanten, rechte Nischenkante schwach. Soll: Nische 1,0 +- 0,05 rechts,
    Bogenachse 0 +- 0,03, Anbauversatz gemessen.
  B ANBAUTEIL OHNE PARALLAXE: das Fenster (0,3 m hinter der Messebene) lag im Mittel-Wandbild um Tiefe x tan(Blick) verschoben. Synthetisch: 8 Einzelfotos
    -30..0 Grad, je Foto Registrierfehler +-4 cm, Fenster um 0,3 x tan(w) verschoben; Mittel-Wandbild-Fenster bei +0,10. Soll: Fenstermitte 0 +- 0,02.
  C GUARD: Blickspreizung nur 8 Grad -> keine Verschiebung, 'lage_rahmen.fehler' nennt die Spreizung (nichts ohne Beleg verschieben).
  D Kein innerer Teil (innen=None): Verhalten wie vorher (keine Achse, kein 'achse'-Feld).
Rote Probe: --alt schaltet bogen_achse/lage_am_rahmen auf den Stand vor dem Fix (keine Achse, keine Lagekorrektur) und muss A und B ROT zeigen.
"""
import sys, os, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import nischen_fenster as NF

U0, U1, Z0, Z1, C = -2.0, 2.0, 0.0, 4.0, 0.01
F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text); F += not ok


def drin(UU, ZZ, uL, uR, zs, zk):
    a = (uR - uL) / 2; m = (uL + uR) / 2
    return ((UU >= uL) & (UU <= uR) & (ZZ >= zs) & (ZZ <= zk)) | ((ZZ > zk) & ((UU - m) ** 2 + (ZZ - zk) ** 2 <= a * a))


def szene(du_fenster=0.0, du_alles=0.0, du_nische=0.0, rausch=2.0, seed=0):
    """Wandbild (grau, uint8) mit Rundbogennische -1..1 (Schatten nur links/oben links), Gewaende -0,35..0,35 hell, Fenster -0,25..0,25 dunkel, Sohlbank dunkel."""
    u = U0 + C * (np.arange(int((U1 - U0) / C)) + 0.5); z = Z1 - C * (np.arange(int((Z1 - Z0) / C)) + 0.5); UU, ZZ = np.meshgrid(u, z)
    UU = UU - du_alles; g = np.full(UU.shape, 180.0)
    Un = UU - du_nische; ni = drin(Un, ZZ, -1.0, 1.0, 0.5, 2.5); g[ni] = 168.0
    schatten = ni & ~drin(Un, ZZ, -0.97, 1.0, 0.5, 2.5) & (Un < 0.0); g[schatten] = 110.0          # Licht von rechts oben: Schatten an der linken Laibung/Bogenhaelfte
    Uf = UU - du_fenster
    g[drin(Uf, ZZ, -0.35, 0.35, 0.5, 2.2)] = 215.0; g[drin(Uf, ZZ, -0.25, 0.25, 0.5, 2.2)] = 60.0
    g[(ZZ >= 0.46) & (ZZ < 0.5) & (np.abs(UU) <= 1.1)] = 90.0
    g += np.random.default_rng(seed).normal(0, rausch, g.shape)
    return np.clip(g, 1, 255).astype(np.uint8)


def bild(g): return NF.Bild(g, U0, Z1, C)


ZONE = (-1.0, 0.75, 0.5, 3.4)          # Erkennerkasten der Nische: rechts zu kurz (trifft die Kante nur ungefaehr, SUCH 25 %)
ZONE_F = (-0.27, 0.3, 0.5, 2.5)


def main():
    alt = "--alt" in sys.argv
    if alt:                                                                   # Stand vor dem 16.12.2026: keine Bogenachse, keine Lage am Rahmen
        NF.bogen_achse = lambda *a, **k: dict(fehler="alt")
        NF.lage_am_rahmen = lambda f, *a, **k: f
    print("A Nischenlaibung auf die Bogenachse" + (" (--alt)" if alt else ""))
    B = bild(szene())
    f = NF.form_aus_kanten(B, ZONE_F)
    pruef("fehler" not in f and abs((f["u0"] + f["u1"]) / 2) <= 0.03, f"Fenster aus Kanten {f.get('u0')}..{f.get('u1')} (soll -0,25..0,25)")
    fi = (f["u0"], f["u1"], f["z0"], f["z1"]) if "fehler" not in f else (-0.25, 0.25, 0.5, 2.45)
    n = NF.form_aus_kanten(B, ZONE, innen=fi)
    pruef("fehler" not in n and abs(n["u1"] - 1.0) <= 0.05 and abs(n["u0"] + 1.0) <= 0.05, f"Nische {n.get('u0')}..{n.get('u1')} (soll -1,0..1,0; alt rastet auf Gewaende 0,35)")
    ax = n.get("achse") or {}
    pruef("fehler" not in ax and abs(ax.get("achse", 9)) <= 0.03, f"Bogenachse {ax} (soll 0 +- 0,03)")
    pruef(abs(n.get("anbau_versatz", 9)) <= 0.03, f"Anbauversatz gemessen {n.get('anbau_versatz')} (soll ~0)")

    print("B Fensterlage am Rahmen, Parallaxe ausgeglichen")
    rng = np.random.default_rng(7); W = np.linspace(-30, 0, 8); T = {}; bil = []
    for i, w in enumerate(W):
        t = float(np.tan(np.radians(w))); reg = float(rng.uniform(-0.04, 0.04)); T[f"foto{i}"] = t
        bil.append((f"foto{i}", bild(szene(du_fenster=0.3 * t, du_alles=reg, du_nische=0.05 * t, seed=10 + i))))
    blick = lambda foto, u: T.get(foto)
    fm = dict(u0=-0.15, u1=0.35, z0=0.5, z1=2.45)                        # Mittel-Wandbild: Fenster +0,10 daneben
    NF.lage_am_rahmen(fm, bil, ZONE_F, ZONE, dict(achse=0.0, korrelation=0.9), blick)
    lr = fm.get("lage_rahmen") or {}
    pruef(abs((fm["u0"] + fm["u1"]) / 2) <= 0.02, f"Fenstermitte {round((fm['u0'] + fm['u1']) / 2, 3)} (soll 0 +- 0,02; Mittel-Wandbild +0,10), lage_rahmen {dict((k, lr.get(k)) for k in ('n_fotos', 'spreizung_grad', 'versatz_senkrecht', 'tiefe_steigung', 'verschoben', 'fehler'))}")
    pruef(abs(fm["u1"] - fm["u0"] - 0.5) <= 1e-6, "Breite bleibt (nur Lage verschoben)")

    print("C Guard: Spreizung zu klein -> nichts verschieben")
    if not alt:
        T2 = {f"foto{i}": float(np.tan(np.radians(w))) for i, w in enumerate(np.linspace(-8, 0, 8))}
        bil2 = [(n_, bild(szene(du_fenster=0.3 * t, seed=30 + i))) for i, (n_, t) in enumerate(T2.items())]
        fg = dict(u0=-0.15, u1=0.35, z0=0.5, z1=2.45)
        NF.lage_am_rahmen(fg, bil2, ZONE_F, ZONE, dict(achse=0.0, korrelation=0.9), lambda foto, u: T2.get(foto))
        pruef(fg["u0"] == -0.15 and "Spreizung" in str((fg.get("lage_rahmen") or {}).get("fehler")), f"unveraendert, Grund: {(fg.get('lage_rahmen') or {}).get('fehler')}")
        fk = dict(u0=-0.15, u1=0.35, z0=0.5, z1=2.45); NF.lage_am_rahmen(fk, bil2, ZONE_F, ZONE, dict(achse=0.0, korrelation=0.9), None)
        pruef(fk["u0"] == -0.15 and "fehler" in fk.get("lage_rahmen", {}), "ohne Kameras: unveraendert + Fehlervermerk")

    print("D ohne inneres Anbauteil: keine Achse")
    n2 = NF.form_aus_kanten(B, ZONE_F)
    pruef("achse" not in n2, "innen=None -> kein 'achse'-Feld (alter Weg)")
    print(f"{'ROT' if F else 'GRUEN'}: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
