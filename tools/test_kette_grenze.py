#!/usr/bin/env python3
"""test_kette_grenze.py - Beweis-Werkzeug tools/kette_grenze.py (kritischer Pfad, Schranken, Urteil "maximal"). Synthetisch (Bericht + Spur + Auslastung), CPU, < 2 s:
  R  ROTE PROBE: zwei unabhaengige Aeste A->B und C->D (je 100 s) STRENG NACHEINANDER gelaufen (400 s) -> "NICHT maximal", fehlen ~3,3 min, kritischer Pfad 200 s
  G1 echte Kette A->B->C->D nacheinander (400 s) -> MAXIMAL (Pfad = gemessen)
  G2 die Aeste aus R nebeneinander gelaufen (200 s) -> MAXIMAL
  N  ohne Spur -> "NICHT BEWIESEN" (nie "maximal" ohne belegten Graphen), Schranke = laengste Stufe
  K  Betriebsmittel: zwei unabhaengige Stufen mit je 16 P-Kernen nacheinander -> P-Kern-Schranke 200 s bindend -> MAXIMAL (nebeneinander waere nicht schneller)
  B  BERICHT-Leser (liest gesamtkette_bericht.json) haengt von allen frueheren ab
  T  Toleranz: Vergleichslauf mit 2 % Streuung -> Anteil ~0,02 'hergeleitet'; ohne Vergleich -> TOLERANZ_ANTEIL mit 'ANNAHME'
  Q  Quelltext ohne Objekt-/Stufennamen-Literale in der Logik
Aufruf: python3 -I tools/test_kette_grenze.py
"""
import os, sys, io, re, json, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import kette_grenze as KG
from pfade import temp_ordner
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def fall(d, name, stufen, spur=True, kerne_p=1.0, vergleich=None):
    """stufen: [(name, start, sekunden, liest, schreibt)] -> Dateien schreiben, kette_grenze laufen lassen, Bericht-JSON zurueck."""
    b = os.path.join(d, name + "_bericht.json"); sp = os.path.join(d, name + "_spur.jsonl"); au = os.path.join(d, name + "_ausl.jsonl"); aus = os.path.join(d, name + "_g.json")
    S = [dict(stufe="LAUF_START", ok=True)] + [dict(stufe=n, start=1000.0 + s, sekunden=t, rc=0, ok=True) for n, s, t, _, _ in stufen]
    json.dump(dict(schritte=S), open(b, "w"))
    if spur:
        with open(sp, "w") as f:
            for n, s, t, li, sc in stufen: f.write(json.dumps(dict(stufe=n, start=1000.0 + s, sekunden=t, rc=0, eingaben=li, nur_stat=[], fehlend=[], gelistet=[], ausgaben=sc, geloescht=[])) + "\n")
    with open(au, "w") as f:
        ende = max(s + t for _, s, t, _, _ in stufen)
        for k in range(0, int(ende) + 1, 10):
            aktiv = sum(1 for _, s, t, _, _ in stufen if s <= k < s + t)
            kp = kerne_p * aktiv
            f.write(json.dumps(dict(t=1000.0 + k, kerne=kp, kerne_p=kp, kerne_e=0.0, gpu=0.0, vram_mb=0.0, ram_frei_mb=12000 - 500 * aktiv)) + "\n")
    arg = ["--bericht", b, "--auslastung", au, "--aus", aus] + (["--spur", sp] if spur else []) + (["--vergleich", vergleich] if vergleich else [])
    o = io.StringIO()
    with contextlib.redirect_stdout(o): rc = KG.main(arg)
    R = json.load(open(aus)); R["_rc"] = rc; R["_text"] = o.getvalue(); R["_bericht"] = b
    return R


def main():
    d = temp_ordner("test_kette_grenze_")
    zwei_aeste = lambda st: [("A", st[0], 100, [], ["/x/a"]), ("B", st[1], 100, ["/x/a"], ["/x/b"]), ("C", st[2], 100, [], ["/x/c"]), ("D", st[3], 100, ["/x/c"], ["/x/d"])]
    R = fall(d, "rot", zwei_aeste((0, 100, 200, 300)))
    pruef(R["urteil"].startswith("NICHT maximal") and R["_rc"] != 0, f"R  zwei unabhaengige Aeste seriell -> NICHT maximal ({R['urteil'][:70]})")
    pruef(R["kritischer_pfad_s"] == 200 and R["gemessen_s"] == 400 and "es fehlen" in R["urteil"], f"R  kritischer Pfad 200 s, gemessen 400 s, 'es fehlen' (Pfad {R['kritischer_pfad']})")
    pruef(any(g["minuten"] >= 3.0 for g in R["was_noch_ginge"]), f"R  'was noch ginge' nennt >= 3 min ({R['was_noch_ginge'][:1]})")
    G1 = fall(d, "kette", [("A", 0, 100, [], ["/k/a"]), ("B", 100, 100, ["/k/a"], ["/k/b"]), ("C", 200, 100, ["/k/b"], ["/k/c"]), ("D", 300, 100, ["/k/c"], ["/k/d"])])
    pruef(G1["urteil"].startswith("MAXIMAL") and G1["_rc"] == 0 and G1["kritischer_pfad_s"] == 400, f"G1 echte Kette nacheinander -> MAXIMAL ({G1['urteil'][:60]})")
    G2 = fall(d, "parallel", zwei_aeste((0, 100, 0, 100)))
    pruef(G2["urteil"].startswith("MAXIMAL") and G2["gemessen_s"] == 200, f"G2 Aeste nebeneinander -> MAXIMAL ({G2['urteil'][:60]})")
    N = fall(d, "ohne", zwei_aeste((0, 100, 200, 300)), spur=False)
    pruef(N["urteil"].startswith("NICHT BEWIESEN") and N["schranken_s"]["laengste_stufe"] == 100 and len(N["unbelegt"]) == 4, f"N  ohne Spur -> NICHT BEWIESEN ({N['urteil'][:60]})")
    K = fall(d, "kerne", [("A", 0, 100, [], ["/r/a"]), ("B", 100, 100, [], ["/r/b"])], kerne_p=16.0)
    pruef(K["urteil"].startswith("MAXIMAL") and K["schranke_bindend"] == "p_kerne" and K["schranke_s"] >= 190, f"K  16 P-Kerne je Stufe: Schranke {K['schranke_s']} s ({K['schranke_bindend']}) -> {K['urteil'][:40]}")
    Bb = fall(d, "bericht", [("A", 0, 100, [], ["/b/a"]), ("befund", 100, 50, ["/b/gesamtkette_bericht.json"], ["/b/f"])])
    pruef(Bb["graph"][1]["wartet_auf"] == ["A"], f"B  Bericht-Leser wartet auf alle frueheren ({Bb['graph'][1]})")
    V = fall(d, "vgl0", [("A", 0, 100, [], ["/v/a"]), ("B", 100, 200, ["/v/a"], ["/v/b"]), ("C", 300, 300, ["/v/b"], ["/v/c"])])
    V2 = fall(d, "vgl", [("A", 0, 102, [], ["/v/a"]), ("B", 102, 204, ["/v/a"], ["/v/b"]), ("C", 306, 306, ["/v/b"], ["/v/c"])], vergleich=V["_bericht"])
    t2 = V2["schwellen_herleitung"]["toleranz_anteil"]
    pruef(abs(t2["wert"] - 0.0196) < 0.002 and not t2["annahme"] and t2["quelle"].startswith("hergeleitet"), f"T  Vergleichslauf 2 % -> Anteil {t2['wert']} hergeleitet")
    pruef(V["schwellen_herleitung"]["toleranz_anteil"]["annahme"] and V["toleranz_anteil"] == KG.TOLERANZ_ANTEIL, "T  ohne Vergleich -> TOLERANZ_ANTEIL als ANNAHME")
    q = open(os.path.join(HIER, "kette_grenze.py")).read(); logik = "\n".join(z.split("#")[0] for z in q.split('"""')[2].splitlines())
    pruef(not re.search(r"schwab|martinstor|kaufhaus|fassaden_kette|bauen_mit|draehte", logik, re.I), "Q  keine Objekt-/Stufennamen in der Logik")
    print(f"{F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
