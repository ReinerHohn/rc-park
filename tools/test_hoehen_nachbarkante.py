#!/usr/bin/env python3
"""test_hoehen_nachbarkante.py - NACHBARKANTEN-SPERRE in tools/hoehen_angleich.py (08.12.2026, Befund Bestenliste RUECKSCHRITT Kurzkette kurz_20261208_220518:
Sued-Traufe/Dachkante z 37-38 'gewachsen x10', 49 Fotos schlechter / 30 besser).

Ursache (audit/hoehen_angleich.json der Kurzketten 1207 12:55 .. 1208 22:05, Seite -x): die Wandkopf-/Traufkasten-Unterkante z 37,58 misst als EINZELKANTE
+0,28 m -> Ziel 37,86 = die Traufkante z 37,89, die das Modell als eigenes Bauteil schon hat (Traufkasten Stirn 0,31 m wuerde auf 0,03 m zusammengedrueckt,
Traufe + Dachfuss 0,1..0,28 m gehoben). Ob die Korrektur griff, hing an einer RAUSCH-Partnerlinie z 38,1 (3 Streifen = MIN_STREIFEN, Staerke 0,1..0,2
gegen 0,8 der Wandkopflinie): vorhanden -> Paar 'nicht beide im Foto' -> behalten (9 von 12 Laeufen), fehlt -> angeglichen (3 von 12: 1207 12:55,
1208 12:07, 1208 22:05). Die Messung landet auf der Nachbarkante, sie misst nicht die eigene Linie.
Regel (nachbarkante): eine Korrektur, deren Zielhoehe z + dz <= KANT_FENSTER bei einer ANDEREN Modellkante liegt (Bauteilhoehe aus elemente.json, > EINIG_M von
der eigenen Linie entfernt), wird nicht angewendet (behalten, Anker 'verworfen', sichtbar in korrekturen mit Grund) - keine neue Schwelle.

  N  Fall 1208 Sued: Wandkopf 37,577 misst +0,28 auf die Traufe 37,89 -> nicht angenommen, Grund nennt die Nachbarkante. ROT mit dem alten Code.
  V  Varianten (andere Hoehe/Bauteil/Richtung): Gesims 27,0 -> +0,4 auf Band 27,42; Linie 11,669 -> +0,14 auf Kegeldach-Traufe 11,90; Linie 20,0 -> -0,5 auf 19,52.
  G  Gegenproben: dieselbe Einzelkante ohne Bauteilhoehe am Ziel -> angenommen; Bauteilhoehe nur an der EIGENEN Linie -> angenommen; 'nichts gefunden'
     (Kante sitzt) -> keine Korrektur, sichtbar 'sitzt'.
  Q  Quelltext: nachbarkante() ohne Zahlen-Literale (nur KANT_FENSTER/EINIG_M).
Nur numpy, < 2 s. Aufruf: python3 -I tools/test_hoehen_nachbarkante.py   (HA_PFAD=<alte hoehen_angleich.py> = rote Probe).
"""
import sys, os, re, inspect, importlib.util
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("HA_PFAD") or os.path.join(HIER, "hoehen_angleich.py")
spec = importlib.util.spec_from_file_location("hoehen_angleich_probe", pfad); HA = importlib.util.module_from_spec(spec); spec.loader.exec_module(HA)
import hoehensitz as HS

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


Z0 = 0.0; DZ = HS.DZ_M


def hist(spitzen, zlo, zhi, bg=8.0):
    e = np.arange(zlo, zhi + HA.KANT_BIN, HA.KANT_BIN); zc = 0.5 * (e[1:] + e[:-1]); h = np.full(len(zc), bg)
    for z, a in spitzen.items(): h[int(np.argmin(np.abs(zc - z)))] += a
    hs = np.convolve(np.pad(h, 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid")
    return hs, zc, int(h.sum())


def lauf(z, vz, spitzen, eh):
    """EINE Einzelkante (kein Partner) z mit Fotokanten-Spitzen, Bauteilhoehen eh -> (korr, zug, anker) aus HA.messen (Seite -x, Streifen 0..12)."""
    zi = (z - Z0) / DZ - 0.5
    ZG = [dict(idx=[0], vz=vz, streifen=list(range(13)), zi=[zi] * 13, staerke=10.0)]
    alt = (HA.seite_linien, HA.zuege, HA.wolke_stimme, HA.kanten_hist, HA.kanten_fotos)
    nz = 1200
    HA.seite_linien = lambda PM, PW, ax, geo, rw=None: ([], [], np.zeros((13, nz)), np.zeros((13, nz)))
    HA.zuege = lambda Lm, dz, geo, DZ_: [dict(g) for g in ZG]
    HA.wolke_stimme = lambda zg, Lm, Lw, DZ_: dict(delta=None, stuetze=0.2, stuetze0=0.0, zweite=0.0, mehrdeutig=False)
    HA.kanten_hist = lambda KP, ax, geo, t0, t1, r_aussen, zlo, zhi: hist(spitzen, zlo, zhi)
    HA.kanten_fotos = lambda *a: 63
    try:
        geo = dict(z0=Z0, t0=np.array([8.34, 8.34, 0.0]), lo=np.array([-8.0, 8.0, 0.0]), hi=np.array([5.0, 22.0, 50.0]))
        L = dict(PM=None, PW=None, achsen=["-x"], namen={"-x": "Sued"})
        seiten, korr, anker, sr = HA.messen(L, np.zeros((10, 4), np.float32), geo, eh, np.zeros(3))
    finally:
        HA.seite_linien, HA.zuege, HA.wolke_stimme, HA.kanten_hist, HA.kanten_fotos = alt
    return korr, seiten["-x"]["zuege"][0], anker


TRAUFE = ("Dach ab Wandkopf z 37.62 m neu: Traufkasten + Zeltdach-Ringe (Traufe z 37.89) + Aufsatz aus Fotos", [37.62, 37.89])


def gesperrt(z, vz, sp, eh, z_nb, name):
    korr, e, anker = lauf(z, vz, sp, eh)
    k = [q for q in korr if abs(q["z"] - z) < 1e-3]
    pruef(bool(k) and not k[0].get("angenommen"), f"{name}: Korrektur {[(q['z'], q['dz'], q.get('angenommen')) for q in korr]} NICHT angenommen")
    pruef(f"Nachbarkante z {z_nb:.2f}" in str(e.get("grund")), f"{name}: Grund nennt die Nachbarkante z {z_nb:.2f} ({str(e.get('grund'))[-110:]})")
    pruef(any(a.get("fest") == "verworfen" and abs(a["z"] - z) < 1e-3 for a in anker), f"{name}: Linie ist Anker 'verworfen' (zieht keine Nachbarrampe mit)")


def main():
    print(f"test_hoehen_nachbarkante ({os.path.basename(pfad)}):")
    # N: Fall 1208 Sued - Wandkopf 37,577 einzeln, Fotokanten-Spitze an der Traufe 37,857 (Himmelskante, staerker als der Wandkopf)
    gesperrt(37.577, +1, {37.857: 120, 37.58: 30}, [TRAUFE], 37.89, "N Sued-Traufe 1208")
    # V: Varianten
    gesperrt(27.0, +1, {27.40: 90}, [("Band f01 z 27.42", [27.42]), ("Gesims f01 z 26.98-27.10", [26.98, 27.10])], 27.42, "V1 Gesims->Band")
    gesperrt(11.669, -1, {11.84: 90}, [("Kegeldach (kegel) Rundkoerper: Traufe z 11.90", [11.90, 14.0])], 11.90, "V2 Kegeldach-Traufe")
    gesperrt(20.0, -1, {19.50: 90}, [("Sohlbank f00 z 19.52", [19.52])], 19.52, "V3 nach unten")
    # G1: dieselbe Einzelkante, keine Bauteilhoehe am Ziel -> angenommen
    korr, e, _ = lauf(37.577, +1, {37.857: 120, 37.58: 30}, [("Gesims z 36.27", [36.27])])
    pruef(len(korr) == 1 and korr[0].get("angenommen") and abs(korr[0]["dz"] - 0.28) < 0.06, f"G1: ohne Nachbarkante angenommen ({[(q['z'], q['dz'], q.get('angenommen')) for q in korr]})")
    # G2: Bauteilhoehe nur an der EIGENEN Linie (Wandkopf 37,60) -> keine Sperre
    korr, e, _ = lauf(37.577, +1, {37.857: 120, 37.58: 30}, [("Wandkopf z 37.60", [37.60])])
    pruef(len(korr) == 1 and korr[0].get("angenommen"), f"G2: eigene Bauteilhoehe sperrt nicht ({[(q['z'], q['dz'], q.get('angenommen')) for q in korr]})")
    # G3: nichts gefunden - Kante sitzt an der Modellhoehe -> keine Korrektur, Ergebnis sichtbar
    korr, e, _ = lauf(37.577, +1, {37.58: 120}, [TRAUFE])
    pruef(not any(q.get("angenommen") for q in korr) and e.get("ergebnis") == "sitzt", f"G3: sitzt sichtbar ({e.get('ergebnis')}: {str(e.get('grund'))[:60]})")
    # Q: Quelltext ohne Einzelfall-Literale
    f_ = getattr(HA, "nachbarkante", None)
    if f_ is None: pruef(False, "Q: Funktion nachbarkante fehlt")
    else:
        import ast, textwrap
        fn = ast.parse(textwrap.dedent(inspect.getsource(f_))).body[0]
        if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(getattr(fn.body[0], "value", None), ast.Constant): fn.body = fn.body[1:]   # Docstring weg
        lit = [n.value for n in ast.walk(fn) if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool) and n.value not in (0, 1, 2)]
        pruef(not lit, f"Q: nachbarkante() ohne Zahlen-Literale ({lit[:5]})")
    print("ERGEBNIS:", "GRUEN" if F == 0 else f"ROT ({F} Fehler)")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
