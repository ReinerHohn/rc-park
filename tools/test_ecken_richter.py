#!/usr/bin/env python3
"""test_ecken_richter.py - Attrappen-Test des Ecken-Richters (14.12.2026, Zweig richter-sim-1214): synthetisch, ohne GPU/Server/Fotos, < 10 s. rc 0 alles gruen.
Verwandt: tools/ecken_richter.py, tools/ecken_richter_kalibrierung.py, Doku/projekt/pipeline/ecken_richter_1214/README.md"""
import sys, os, json, tempfile
import numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
if os.environ.get("RICHTER_MODUL"): sys.path.insert(0, os.environ["RICHTER_MODUL"])   # nur fuer Rot-Beweis mit Mutant
import ecken_richter as ER
FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)

def kand(kante=1.0, zweit=6.0, st=10.0, n=4, stimmen=None):
    return ER.merkmale([dict(staerke=st, zweit=zweit, kante=i < round(kante * n), brauchbar=True) for i in range(n)], stimmen=stimmen, stimmen_max=15 if stimmen else None)

# 1 eindeutiger Sieger -> auto, richtiger Index
r = ER.richte([kand(0.0, 0.5, 1.5), kand(1.0, 6.0, 10.0), kand(0.25, 1.0, 3.0)])
pruefe(r["entscheid"] == "auto" and r["gewaehlt"] == 1 and r["konfidenz"] > 0.5, f"1 klarer Sieger Index 1 -> auto ({r['entscheid']}, {r['gewaehlt']}, Konfidenz {r['konfidenz']})")
# 2 zwei gleich gute -> unsicher (Abstand), Grund genannt
r = ER.richte([kand(1.0, 6.0, 10.0), kand(1.0, 6.0, 10.0), kand(0.0, 0.5, 1.5)])
pruefe(r["entscheid"] == "unsicher" and "nicht trennbar" in r["grund"] and r["gewaehlt"] is None, f"2 Gleichstand -> unsicher mit Grund ({r['grund']})")
# 3 alle abseits der Kante -> unsicher (auch wenn einer relativ besser ist)
r = ER.richte([kand(0.0, 2.0, 3.0), kand(0.0, 0.3, 0.5)])
pruefe(r["entscheid"] == "unsicher" and "nicht an Kante" in r["grund"], f"3 keiner an Kante -> unsicher ({r['grund']})")
# 4 kein Kandidat / zu wenig Fotos
pruefe(ER.richte([])["entscheid"] == "unsicher", "4a leere Liste -> unsicher")
r = ER.richte([kand(1.0, 6.0, 10.0, n=1), kand(0.0, 0.5, 1.5, n=1)])
pruefe(r["entscheid"] == "unsicher" and "zu wenig" in r["grund"], f"4b nur 1 brauchbares Foto -> unsicher ({r['grund']})")
# 5 unbrauchbare Fotos zaehlen nicht (dunkel/einfarbig)
m = ER.merkmale([dict(staerke=10, zweit=6, kante=True, brauchbar=True), dict(staerke=0, zweit=0, kante=False, brauchbar=False), dict(staerke=0, zweit=0, kante=False, brauchbar=False)])
pruefe(m["n_brauchbar"] == 1 and m["kante_anteil"] == 1.0, "5 unbrauchbare Fotos zaehlen nicht in den Anteil")
# 6 Vision nur Zusatz: ein 'ja' macht aus dem schwachen Kandidaten keinen Sieger, ohne Server -> None
pruefe(ER.vision_merkmal("/nicht/da.jpg") is None, "6a Vision ohne Datei/Server -> None, kein Fehler")
a = kand(1.0, 6.0, 10.0); a["vision"] = 0.0; b = kand(0.0, 0.5, 1.5); b["vision"] = 1.0
r = ER.richte([a, b]); pruefe(r["bester"] == 0, "6b Vision-Ja allein kippt keinen Kandidaten ohne Fotobeleg")
# 7 Score monoton
pruefe(ER.score(kand(1.0, 6.0, 10.0)) > ER.score(kand(0.5, 6.0, 10.0)) > ER.score(kand(0.0, 6.0, 10.0)), "7 Score steigt mit Kantenanteil")
# 8 Statistik: AUC, Schwelle, Leave-one-out, Wilson
pos, neg = [0.9, 0.95, 0.8], [0.1, 0.2, 0.15, 0.5]
pruefe(ER.auc(pos, neg) == 1.0 and ER.auc([0.5], [0.5]) == 0.5 and ER.auc([], neg) is None, "8a AUC")
l = ER.leave_one_out(pos, neg); pruefe(l["treffer_pos"] == 3 and l["treffer_neg"] == 4 and not l["fehler"], f"8b LOO sauber trennbar ({l['treffer_pos']}/3, {l['treffer_neg']}/4)")
l = ER.leave_one_out([0.9, 0.8, 0.3], [0.1, 0.2, 0.15, 0.5]); pruefe(l["fehler"], "8c LOO meldet Fehlstelle bei ueberlappenden Werten")
lo, hi = ER.wilson(3, 3); pruefe(lo < 0.5 and hi == 1.0 or hi > 0.99, f"8d Wilson bei 3/3 ist weit ({lo:.2f}-{hi:.2f}), keine Scheinsicherheit")
# 9 echte Bildmasse: Attrappe Ecke (zwei Kanten) vs glatt vs Rauschen
g = np.full((400, 400), 60, np.uint8); g[:200, :] = 200; g[:, 200:][:200] = 120   # Hell/Dunkel-Stufen: Eckpunkt bei (200,200)
glatt = np.full((400, 400), 128, np.uint8); rng = np.random.RandomState(1); rausch = rng.randint(0, 255, (400, 400)).astype(np.uint8)
mi = ER.foto_mass_an_punkt(g, 200, 200); mg = ER.foto_mass_an_punkt(glatt, 200, 200)
pruefe(mi["kante"] and mi["brauchbar"] and not mg["kante"] and not mg["brauchbar"], f"9a Attrappe: Ecke Kante ja, glatt nein ({mi['kante_skalen']} Skalen / {mg['grund'][:30]})")
pruefe(ER.merkmale([mi, mi])["kante_anteil"] == 1.0 and ER.merkmale([mg, mg])["n_brauchbar"] == 0, "9b Merkmale aus Bildmassen")
# 10 Pruefsatz aus Beispielen + Anhaengen (Export -> JSONL)
bsp = [ER.wahl_beispiel([kand(0.0, 0.5, 1.5), kand(1.0, 6.0, 10.0)], 1, ecke="R"), ER.wahl_beispiel([kand(1.0, 6.0, 10.0), kand(1.0, 6.0, 10.0)], 0, ecke="L"),
       ER.wahl_beispiel([kand(1.0, 6.0, 10.0), kand(0.0, 0.5, 1.5)], 1, ecke="B")]   # letzter: Richter waehlt falsch (Mensch anders)
ev = ER.beispiele_auswerten(bsp)
pruefe(ev["n"] == 3 and ev["auto"] == 2 and ev["auto_richtig"] == 1 and ev["unsicher"] == 1 and len(ev["falsch_auto"]) == 1, f"10a Auswertung zaehlt auto/richtig/unsicher/falsch ({ev['auto']}/{ev['auto_richtig']}/{ev['unsicher']}/{len(ev['falsch_auto'])})")
kp = dict(ecken=dict(R=dict(kandidaten=[dict(punkt=[0, 0, 0], stimmen=10, je_foto=[dict(staerke=1.0, kohaerenz=0.2, kante=False, am_rand=False)] * 3),
                                       dict(punkt=[1, 2, 3], stimmen=14, je_foto=[dict(staerke=10.0, kohaerenz=0.4, kante=True, am_rand=False)] * 3)])))
ex = dict(kamera_bezug="k", seite_id="s", wahlen=[dict(ecke="R", kandidat=2, punkt_m=[1, 2, 3], klicks=[]), dict(ecke="R", kandidat=None, punkt_m=[1, 2, 3], klicks=[]), dict(ecke="R", kandidat=1, punkt_m=[9, 9, 9], klicks=[]), dict(ecke="R", kandidat=1, punkt_m=[1.001, 2, 3], klicks=[])])   # [9,9,9] = kein Kandidat; letzte: Nummer 1 aber Punkt = Kandidat 2 (andere Seite) -> Punkt zaehlt
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "b.jsonl"); n = ER.beispiele_anhaengen(ex, kp, p, "skript"); z = [json.loads(x) for x in open(p)]
    pruefe(n == 2 and z[1]["gewaehlt"] == 1 and z[0]["gewaehlt"] == 1 and z[0]["quelle_art"] == "skript" and z[0]["richter"]["gewaehlt"] == 1, "10b Export -> Beispiel mit Merkmalen/Herkunft; freier Punkt und Punkt ohne Kandidat uebersprungen, Zuordnung ueber Punkt statt Nummer")
sys.exit(1 if FEHLER else 0)
