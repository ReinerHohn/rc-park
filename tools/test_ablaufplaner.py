#!/usr/bin/env python3
"""test_ablaufplaner.py - Ablaufplaner tools/ablaufplaner.py (Listenplanung, kritischer Restpfad, Betriebsmittel). Synthetisch, CPU, < 1 s:
  R  ROTE PROBEN: pruefen() erkennt gefaelschte Plaene (Abhaengigkeit verletzt, gleiche Zwischendatei gleichzeitig, VRAM ueber Budget) - so faellt ein kaputter
     Planer auf; der echte Planer erzeugt fuer dieselben Pakete 0 Verletzungen
  A  Abhaengigkeit wird nie verletzt (Zufallsgraphen, 200 Faelle: Abhaengigkeit, Budget, Zwischendatei)
  Z  gleiche Zwischendatei ohne Abhaengigkeitskante -> nie gleichzeitig
  G  zwei unabhaengige GPU-Pakete je 4000 MiB -> nacheinander (Budget 6500); CPU-Paket laeuft neben dem GPU-Paket
  K  kritischer Pfad: A10->B20->D5, A->C50->D -> 65 s ueber A,C,D (restpfad == kette_grenze.kritischer_pfad); Prioritaet: bei 1 Platz startet der kritische Ast zuerst
  L  ohne Spur/Gruppen = linear (Plan = Summe, alte Reihenfolge); Gruppenregel ueberspringt nur DIREKTE Geschwister
  S  simulieren(): Zeile 'PLANER: linear .. Plan .. Schranke ..', sicher (Code-Gruppe) vs ANNAHME (Kandidat) getrennt, Schranke <= Plan <= linear
  Q  Quelltext ohne Objekt-/Stufennamen-Literale in der Logik
Aufruf: python3 -I tools/test_ablaufplaner.py
"""
import os, sys, re, random
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ablaufplaner as AP
import kette_grenze as KG
F = 0
B = dict(kerne=28, gpu_mb=6500, ram_mb=13000)


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def pk(i, dauer, an=(), kerne=1, gpu=0, ram=100, liest=(), schreibt=()):
    return dict(id=f"p{i}", stufe=f"p{i}", befehl=None, liest=list(liest), schreibt=list(schreibt), dauer_s=float(dauer), kerne=kerne, gpu_mb=gpu, ram_mb=ram,
                steuert_bau=None, wichtig_fuer_ergebnis=None, haengt_an=[f"p{j}" for j in an], abh="test", quelle={}, gekappt=None, spur=True)


def main():
    # R rote Proben
    P = [pk(0, 10, schreibt=["/z/a"]), pk(1, 10, an=[0], liest=["/z/a"]), pk(2, 10, gpu=4000), pk(3, 10, gpu=4000), pk(4, 10, schreibt=["/z/x"]), pk(5, 10, liest=["/z/x"])]
    falsch = [dict(id=p["id"], start=0.0, ende=p["dauer_s"]) for p in P]          # "Planer" ohne Regeln: alles bei t=0
    V = AP.pruefen(P, falsch, B)
    pruef(any(v.startswith("ABHAENGIGKEIT p1") for v in V), "R  gefaelschter Plan: Abhaengigkeit verletzt erkannt")
    pruef(any(v.startswith("ZWISCHENDATEI") and "p4" in v and "p5" in v for v in V), "R  gefaelschter Plan: gleiche Zwischendatei gleichzeitig erkannt")
    pruef(any(v.startswith("BUDGET gpu_mb 8000") for v in V), "R  gefaelschter Plan: VRAM 8000 > 6500 erkannt")
    pl = AP.planen(P, B)
    pruef(AP.pruefen(P, pl, B) == [], f"R  echter Planer fuer dieselben Pakete: 0 Verletzungen ({AP.pruefen(P, pl, B)[:2]})")

    # A Zufallsgraphen
    rnd = random.Random(7); fehl = 0
    for _ in range(200):
        n = rnd.randint(3, 14); Q = []
        for i in range(n):
            an = [j for j in range(i) if rnd.random() < 0.25]
            Q.append(pk(i, rnd.randint(1, 60), an=an, kerne=rnd.choice([1, 4, 16, 28, 40]), gpu=rnd.choice([0, 0, 1500, 3500, 6500, 9000]),
                        ram=rnd.choice([100, 3000, 8000, 14000]), liest=[f"/f/{rnd.randint(0, 5)}"], schreibt=[f"/f/{rnd.randint(0, 5)}"] if rnd.random() < 0.5 else []))
            for f in ("kerne", "gpu_mb", "ram_mb"): Q[-1][f] = min(Q[-1][f], B[f])
        if AP.pruefen(Q, AP.planen(Q, B), B): fehl += 1
    pruef(fehl == 0, f"A  200 Zufallsgraphen: Abhaengigkeit/Budget/Zwischendatei nie verletzt ({fehl} Faelle mit Verletzung)")

    # Z gleiche Zwischendatei ohne Kante
    P = [pk(0, 30, schreibt=["/z/m.json"]), pk(1, 30, liest=["/z/m.json"]), pk(2, 30, schreibt=["/z/m.json"])]
    pl = {e["id"]: e for e in AP.planen(P, B)}
    pruef(all(not (pl[a]["start"] < pl[b]["ende"] and pl[b]["start"] < pl[a]["ende"]) for a, b in (("p0", "p1"), ("p0", "p2"), ("p1", "p2"))),
          f"Z  gleiche Zwischendatei nie gleichzeitig ({[(k, v['start']) for k, v in pl.items()]})")

    # G GPU-Budget + CPU neben GPU
    P = [pk(0, 100, gpu=4000), pk(1, 100, gpu=4000), pk(2, 100)]
    pl = {e["id"]: e for e in AP.planen(P, B)}
    pruef(not (pl["p0"]["start"] < pl["p1"]["ende"] and pl["p1"]["start"] < pl["p0"]["ende"]), "G  2 x 4000 MiB VRAM nie gleichzeitig (Budget 6500)")
    pruef(pl["p2"]["start"] == 0.0 and AP.wandzeit(list(pl.values())) == 200.0, f"G  CPU-Paket neben GPU-Paket, Wandzeit {AP.wandzeit(list(pl.values()))} s")

    # K kritischer Pfad + Prioritaet
    P = [pk(0, 10), pk(1, 20, an=[0]), pk(2, 50, an=[0]), pk(3, 5, an=[1, 2])]
    R = AP.restpfad(P); St = [dict(stufe=p["id"], sekunden=p["dauer_s"]) for p in P]
    cp, pfad = KG.kritischer_pfad(St, [[int(d[1:]) for d in p["haengt_an"]] for p in P])
    pruef(R[0] == 65 and cp == 65 and pfad == [0, 2, 3], f"K  kritischer Pfad 65 s ueber p0,p2,p3 (restpfad {R[0]}, kette_grenze {cp} {pfad})")
    eng = dict(B, kerne=1); pl = {e["id"]: e for e in AP.planen(P, eng)}
    pruef(pl["p2"]["start"] == 10 and pl["p1"]["start"] == 60 and AP.wandzeit(list(pl.values())) == 85, f"K  1 Kern: kritischer Ast p2 zuerst ({[(k, v['start']) for k, v in pl.items()]})")

    # L linear + Gruppenregel
    St = [dict(stufe=f"s{i}", sekunden=float(10 * (i + 1))) for i in range(5)]
    D, art = AP.abhaengigkeiten(St)
    pruef(D == [[], [0], [1], [2], [3]] and set(art) == {"ANNAHME linear"}, f"L  ohne Spur/Gruppen linear ({D})")
    D = AP.abh_gruppen([None, "g", "g", None, "g"])
    pruef(D == [[], [0], [0], [0, 1, 2], [3]], f"L  Gruppenregel: Geschwister nur in direkter Folge unabhaengig ({D})")
    P = AP.pakete_bilden(St, AP.abhaengigkeiten(St)[0], ["ANNAHME linear"] * 5, bedarf=lambda n: (100, 0))
    pl = AP.planen(P, B)
    pruef(AP.wandzeit(pl) == 150 and [e["id"] for e in pl] == [p["id"] for p in P], "L  linearer Plan = Summe, alte Reihenfolge")

    # S simulieren
    St = [dict(stufe=n, sekunden=s, kerne=1.0, gpu=0.0) for n, s in (("a", 60), ("b", 120), ("c", 120), ("d", 60), ("e", 60), ("f", 60))]
    ka = {"d": "k0", "e": "k0"}
    import ablaufplaner
    alt = ablaufplaner.gruppen_code
    ablaufplaner.gruppen_code = lambda S: [("x" if s["stufe"] in ("b", "c") else None) for s in S]
    try: Rs = AP.simulieren(St, kandidaten=ka, bedarf=lambda n: (100, 0))
    finally: ablaufplaner.gruppen_code = alt
    m = re.match(r"PLANER: linear ([\d.]+) min, Plan ([\d.]+) min, Schranke ([\d.]+) min, Gewinn ([\d.]+) min \(davon sicher belegt: ([\d.]+) min, ANNAHME: ([\d.]+) min\)", Rs["zeile"])
    pruef(bool(m) and Rs["linear_s"] == 480 and Rs["plan_sicher_s"] == 360 and Rs["plan_annahme_s"] == 300 and not Rs["verletzungen"],
          f"S  {Rs['zeile']}")
    pruef(Rs["schranke_s"] <= Rs["plan_annahme_s"] <= Rs["plan_sicher_s"] <= Rs["linear_s"], f"S  Schranke {Rs['schranke_s']} <= Plan <= linear")

    # B steuert_bau aus der Spur (01.12.2026): RAW transitiv bis zu einer Stufe, die das Modell-STL schreibt
    SPb = [dict(stufe="m1", eingaben=[], ausgaben=["/r/audit/m1.json"]), dict(stufe="m2", eingaben=["/r/audit/m1.json"], ausgaben=["/r/audit/m2.json"]),
           dict(stufe="bau", eingaben=["/r/audit/m2.json"], ausgaben=["/r/modelle/stl/x_1-87.stl"]), dict(stufe="tor", eingaben=["/r/modelle/stl/x_1-87.stl"], ausgaben=["/r/audit/tor.json"]),
           dict(stufe="leser", eingaben=["/r/audit/tor.json"], ausgaben=["/r/audit/l.json"]), None]
    SB = AP.steuert_bau(SPb)
    pruef([x[0] for x in SB] == [True, True, False, False, False, None], f"B  steuert_bau m1 (transitiv) JA, m2 JA, bau/tor/leser NEIN, ohne Spur None ({[x[0] for x in SB]})")
    pruef(SB[0][1] and "m2 <- m1" in SB[0][1][0] and "bau <- m2" in SB[0][1][1], f"B  Beleg-Kette ({SB[0][1]})")
    SPw = [dict(stufe="m1", eingaben=["/r/audit/m1.json"], ausgaben=[]), dict(stufe="bau", eingaben=[], ausgaben=["/r/audit/m1.json", "/r/modelle/stl/x.stl"])]
    pruef(AP.steuert_bau(SPw)[0][0] is False, "B  nur WAR (Bau ueberschreibt, was m1 las) steuert den Bau nicht")
    # C bedingte Lesezugriffe aus stufen_graph.json
    import json as _j, tempfile as _t
    gj = _t.NamedTemporaryFile("w", suffix=".json", delete=False); _j.dump(dict(bedingt_liest=dict(tor=dict(liest=["audit/m1.json"]))), gj); gj.close()
    SPc = AP.bedingt_ergaenzen([dict(stufe="m1", eingaben=[], ausgaben=["/r/audit/m1.json"]), dict(stufe="tor", eingaben=[], ausgaben=[])], gj.name); os.remove(gj.name)
    pruef(SPc[1]["eingaben"] == ["/r/audit/m1.json"] and KG.SG.gruende(SPc[0], SPc[1]), "C  bedingter Lesezugriff wird RAW-Kante")
    # E sicher = nur gemessener Bedarf: ANNAHME-Paket laeuft im sicheren Plan allein
    St = [dict(stufe=n, sekunden=100.0, kerne=1.0, gpu=0.0) for n in ("a", "b")]
    SPe = [dict(stufe="a", eingaben=[], ausgaben=["/r/a"]), dict(stufe="b", eingaben=[], ausgaben=["/r/b"])]
    Re = AP.simulieren(St, SPe, bedarf=lambda n: None)
    pruef(Re["plan_sicher_s"] == 200 and Re["plan_annahme_s"] == 100, f"E  ANNAHME-Bedarf: sicher nacheinander 200 s, ANNAHME-Plan 100 s ({Re['plan_sicher_s']}, {Re['plan_annahme_s']})")
    # F Fliessband-Simulation = Regel tools/fliessband.py
    bd = dict(vor=(100, 15), t=(100, 3617), g=(100, 5055), k=(100, 15), n=None)
    Pf = [pk(i, d) for i, d in enumerate((50, 100, 200, 300, 400, 20))]
    for p_, n_ in zip(Pf, ("bau", "vor", "k", "g", "t", "n")): p_["stufe"] = n_
    Rf = AP.fliessband_simulieren(Pf, [dict(tor="t", start_vor="vor")], bedarf=lambda n: bd.get(n), ram=9500, gpu=6500)
    pruef(Rf["linear_s"] == 1070 and Rf["wand_s"] == 770, f"F  Tor ab 'vor' nebenher, g (5055+3617 > 6500) wartet 100 s, linear 1070 -> 770 s ({Rf['wand_s']})")
    pruef(any(w[0] == "g" and w[3] == "VRAM" for w in Rf["wartet"]) and Rf["tore"]["t"]["ende_s"] == 450, f"F  VRAM-Wartezeile ({Rf['wartet']})")
    Rf2 = AP.fliessband_simulieren(Pf, [dict(tor="t", start_vor="vor")], bedarf=lambda n: None if n == "t" else bd.get(n))
    pruef(Rf2["wand_s"] == 1070 and not Rf2["tore"], "F  Tor ungemessen -> nicht nebenher (linear)")

    q = open(os.path.join(HIER, "ablaufplaner.py")).read(); logik = "\n".join(z.split("#")[0] for z in q.split('"""')[2].splitlines())
    pruef(not re.search(r"schwab|martinstor|kaufhaus|fassaden_kette|bauen_mit|draehte|konvergenz|bestand_tor", logik, re.I), "Q  keine Objekt-/Stufennamen in der Logik")
    print(f"{F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
