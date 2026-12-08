#!/usr/bin/env python3
"""test_hoehen_seiten_gegenprobe.py - SEITEN-GEGENPROBE in tools/hoehen_angleich.py (08.12.2026, Kurzkette 220518 = int1208j + West-Fix:
Region bestenliste@x-5.9y10.2z37.9 NEU, rote Kante 45 -> 467 m, Dachplatte schief).

Ursache (audit/hoehen_angleich.json 220518 gegen Vorlauf 194055): die Dach-Unterkante z 37,577 an der Seite -x (Sued, t 8..21) wurde EINZELN gemessen
(+0,28 m, 63 Fotos) und angeglichen. Im Vorlauf hatte sie eine Partnerkante (z 38,11, Paar 'nicht beide im Foto' -> behalten); im West-Fix-Modell fehlt
diese Partnerkante, also griff die Paar-Gegenprobe nicht. Dieselbe Linie DESSELBEN Bauteils ('Dach ab Wandkopf ...') misst an den anderen Seiten:
+y -0,11 (72 Fotos), -y +0,03 (sitzt), +x -1,26 (zu weit) -> nur eine Seite wurde gehoben, die Dachplatte kippte (Schnitt y 15: 37,52 -> 37,78/37,72).
Regel (seiten_gegenprobe): eine Korrektur gilt nur, wenn keine ANDERE Seite dieselbe Linie desselben Bauteils (naechstes Bauteil gleich, gleiches
Vorzeichen, |z - z_andere| <= EINIG_M) mit einer Messung widerspricht (|dz - dz_andere| > EINIG_M). Keine neue Schwelle (EINIG_M wie Paar-Gegenprobe/Veto).

  R  Fall 220518 (Zahlen aus der JSON): -x +0,28 angleichen, +y -0,11 gemessen, -y +0,03 sitzt -> -x VERWORFEN, Grund nennt Seite und Bauteil, Anker.
  G  Gegenprobe: alle Seiten messen gleich (+0,28/+0,25/+0,30) -> alle bleiben angenommen (Bauteil wandert als Ganzes).
  N  Andere Seiten ohne Messung (behalten, kein Fotomass) -> unberuehrt (keine Aussage = kein Widerspruch, wie Paar-Gegenprobe ohne Partner).
  B  Anderes Bauteil auf gleicher Hoehe (Gesims statt Dach) oder andere Hoehe (> EINIG_M) -> unberuehrt.
  Q  Quelltext: keine Ortsliterale (Achsen-/Hoehenzahlen) in der Funktion.
  J  Laufzeit auf den echten Laufdaten (wenn vorhanden): 220518 -> genau die -x-37,58-Korrektur faellt; 194055 (Vorlauf) -> keine Aenderung.
Nur numpy/json, < 2 s. Aufruf: python3 -I tools/test_hoehen_seiten_gegenprobe.py  (HA_PFAD=<alte hoehen_angleich.py> = rote Probe).
"""
import sys, os, re, json, inspect, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("HA_PFAD") or os.path.join(HIER, "hoehen_angleich.py")
spec = importlib.util.spec_from_file_location("hoehen_angleich_probe", pfad); HA = importlib.util.module_from_spec(spec); spec.loader.exec_module(HA)

F = 0
DACH = "Dach ab Wandkopf z 37.62 m neu: Traufkasten + Zeltdach-Ringe (Traufe z 37.89) + Aufsatz au"
TRAUF = "Traufkasten + Zeltdach (Vektor, V3-Rezept): 4 Traufecken z 37.97, 37.91, 37.89, 37.95, Gra"
GESIMS = "Gesims f01 z 37.50-37.70 m"


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def zug(z, vz, erg, d, bauteile, k=None):
    e = dict(z=z, vorzeichen=vz, t0=0.0, t1=10.0, ergebnis=erg, grund=f"Fotokanten {d:+.2f} m" if d is not None else "kein Fotomass", bauteile=list(bauteile), _d=d)
    if erg == "angleichen": e["dz"] = d; e["_k"] = k
    return e


def fall(spec_):
    """spec_: {achse: [(z, vz, ergebnis, d, bauteile)]} -> (seiten, korr, anker) nach seiten_gegenprobe."""
    seiten, korr, anker = {}, [], []
    for ax, zs in spec_.items():
        zl = []
        for z, vz, erg, d, bt in zs:
            k = None
            if erg == "angleichen": k = len(korr); korr.append(dict(achse=ax, z=z, dz=d, t0=0.0, t1=10.0, angenommen=True, grund=f"Fotokanten {d:+.2f} m", bauteile=list(bt)))
            zl.append(zug(z, vz, erg, d, bt, k))
        seiten[ax] = dict(zuege=zl)
    weg = HA.seiten_gegenprobe(seiten, korr, anker)
    return seiten, korr, anker, weg


def main():
    print(f"test_hoehen_seiten_gegenprobe ({os.path.basename(pfad)}):")
    if not hasattr(HA, "seiten_gegenprobe"):
        pruef(False, "R: hoehen_angleich.seiten_gegenprobe fehlt - eine Seite allein darf ein umlaufendes Bauteil verschieben (Fall 220518 -x z 37,58 +0,28)")
        print(f"ERGEBNIS: {F} Fehler"); return 1
    # R: Fall 220518
    s, korr, anker, weg = fall({"-x": [(37.577, 1, "angleichen", 0.28, [DACH, TRAUF])], "+y": [(37.572, 1, "behalten", -0.11, [DACH, TRAUF])],
                                "-y": [(37.6, 1, "sitzt", 0.03, [DACH, TRAUF])], "+x": [(37.572, 1, "behalten", -1.26, [DACH, TRAUF])]})
    e = s["-x"]["zuege"][0]
    pruef(e["ergebnis"] == "behalten" and not korr[0]["angenommen"], f"R: -x z 37,577 +0,28 verworfen ({e['ergebnis']}, angenommen {korr[0]['angenommen']})")
    pruef("Seite" in e["grund"] and "Dach ab Wandkopf" in e["grund"], f"R: Grund nennt Gegenseite und Bauteil ({e['grund'][-160:]})")
    pruef(any(a.get("fest") == "verworfen" and a.get("achse") == "-x" for a in anker), "R: verworfene Linie wird Anker (wie Paar-Gegenprobe)")
    pruef(len(weg) == 1, f"R: genau eine Korrektur faellt ({len(weg)})")
    # G: alle einig
    s, korr, anker, weg = fall({"-x": [(37.577, 1, "angleichen", 0.28, [DACH])], "+y": [(37.572, 1, "angleichen", 0.25, [DACH])], "-y": [(37.6, 1, "angleichen", 0.30, [DACH])]})
    pruef(all(k["angenommen"] for k in korr) and not weg, f"G: alle Seiten +0,25..+0,30 -> alle angenommen ({[k['angenommen'] for k in korr]})")
    # N: andere Seiten ohne Messung
    s, korr, anker, weg = fall({"-x": [(37.577, 1, "angleichen", 0.28, [DACH])], "+y": [(37.572, 1, "behalten", None, [DACH])]})
    pruef(korr[0]["angenommen"] and not weg, "N: Gegenseite ohne Fotomass widerspricht nicht -> angenommen")
    # B: anderes Bauteil bzw. andere Hoehe
    s, korr, anker, weg = fall({"-x": [(37.577, 1, "angleichen", 0.28, [DACH])], "+y": [(37.572, 1, "sitzt", 0.02, [GESIMS, DACH])], "-y": [(37.95, 1, "sitzt", 0.0, [DACH])]})
    pruef(korr[0]["angenommen"] and not weg, "B: anderes naechstes Bauteil / Hoehe > EINIG_M daneben -> unberuehrt")
    # Q: keine Ortsliterale
    src = re.sub(r"#.*", "", inspect.getsource(HA.seiten_gegenprobe)); src = re.sub(r'"""[\s\S]*?"""', "", src)
    lit = re.findall(r"(?<![\w.])(?:\d+\.\d+)", src) + re.findall(r"[\"'][+-][xy][\"']", src)
    pruef(not lit, f"Q: keine Zahlen-/Achsenliterale in seiten_gegenprobe ({lit})")
    # J: echte Laufdaten
    W = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122"
    for lauf, soll in (("kurz_20261208_220518", 1), ("kurz_20261208_194055", 0)):
        p = os.path.join(W, lauf, "repo/modelle/schwabentor-1122/audit/hoehen_angleich.json")
        if not os.path.exists(p): print(f"    (J {lauf}: Daten fehlen - uebersprungen)"); continue
        d = json.load(open(p)); seiten = d["seiten"]; korr = [dict(k) for k in d["korrekturen"]]
        for ax, S in seiten.items():
            for e in S["zuege"]:
                e["_d"] = (e["z_gemessen"] - e["z"]) if e.get("z_gemessen") is not None else None
                e["_k"] = next((i for i, k in enumerate(korr) if k["achse"] == ax and k["z"] == e["z"] and k["t0"] == e["t0"]), None)
        vor = sum(1 for k in korr if k.get("angenommen"))
        weg = HA.seiten_gegenprobe(seiten, korr, [])
        txt = [(w["z"], w.get("dz")) for w in weg]
        pruef(len(weg) == soll, f"J {lauf}: {len(weg)} Korrektur(en) verworfen (Soll {soll}) {txt}, angenommen vorher {vor} nachher {sum(1 for k in korr if k.get('angenommen'))}")
    print(f"ERGEBNIS: {F} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
