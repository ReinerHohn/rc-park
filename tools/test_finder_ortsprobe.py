#!/usr/bin/env python3
"""test_finder_ortsprobe.py - ORTSPROBE MIT ALLEN ZUGELASSENEN KAMERAS (10.12.2026, Planschritt S04, stiller Eingabeverlust, MM72).

Befund (Maschine, /media/oem/rcdaten/tmp/s04_brunnen/trichter.json): am Wandbrunnen der Suedwand gibt es 105 taugliche Kameras (frei sehend, SfM gut oder
kanten_gut, 44 unabhaengige Standpunkte) - der Finder nutzte 20 (11 Standpunkte). 65 verlor fotokanten_tor.kameras_waehlen (nur Klasse 'gut'), 20 der
Kasten-Test von abweichungsfinder.kameras_mit_modell (ganzer Modellkasten >= 60 % im Bild und >= MIN_BILDANTEIL), und der feste Fotosatz
(bestand/finder_fotosatz.json, --kameras_wie) fror beides ein. Die ORTSPROBEN (Koerper-Sweep fehlt_koerper, kv_sicht_probe) sahen deshalb 16-21 Fotos
statt ~100 -> 0-2 Belege, Brunnen nie belegt. Klasse: eine Ortsprobe waehlt ihre Kameras aus dem Satz einer GANZ-MODELL-Messung statt nach Sicht auf den Ort.
Fix: abweichungsfinder.ortsprobe - je Kandidatenort (Gruppen des ersten Koerper-Sweeps) Kameras aus ALLEN zugelassenen (kameras_waehlen ohne Obergrenze:
SfM gut + kanten_gut) per erfindung_tor.kameras_fuer_raum (Sicht gegen das gebaute Modell), Rundlauf ueber Standpunkte; Trichter je Ort im Ergebnis.
Der feste Fotosatz bleibt fuer die Flecken-Konvergenz (kamera_liste und alle anderen Flecken bitgleich).
  O1 Fester Fotosatz ohne die Nahkameras: alter Stand (--ohne_ortsprobe) findet den Koerper nicht (Luecke reproduziert, sichtbar).
  O2 Mit Ortsprobe: fehlt_koerper am Koerper, >= 3 getrennte Fotos, Fotos ausserhalb des festen Satzes; Trichter je Ort mit Zaehlern (nie still).
  O3 Messgeraet-Nullbeweis: kamera_liste, rest_je_foto, restkarte und alle Befunde ausser fehlt_koerper/ebenenversatz bitgleich zu --ohne_ortsprobe.
  O4 Gegenprobe Modell = Wahrheit (Koerper modelliert) mit Ortsprobe: kein fehlt_koerper > 0,3.
  O5 Zulassung: Kameras mit SfM-Klasse 'grob' nur mit kanten_gut (gleiche Pose-Kennung) in der Ortsprobe; 'grob' ohne Kantenbeleg gezaehlt, nie gewaehlt.
  Q  ortsprobe/ort_kameras ohne Einzelfall-Literale.
Aufruf: tools/py tools/test_finder_ortsprobe.py [--nur O1]   (CPU, ~2 min)
"""
import sys, os, json, math, inspect, re
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichung_fuss_koerper as TF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def lauf(sz, m, name, extra=()):
    p = os.path.join(sz["tmp"], "modelle", "stl", name + ".stl"); m.export(p)
    rc = AF.main([sz["op"], "--stl", p, "--root", sz["tmp"], "--aus", os.path.join(sz["tmp"], "aus"), "--name", name, "--kameras", "0", "--breite", "800",
                  "--seg_dir", sz["sd"], "--wolke", "aus", "--elemente", "aus", "--bilder", "0", *extra])
    return rc, json.load(open(os.path.join(sz["tmp"], "aus", name, "abweichungen.json")))


def ohne_kv(e):
    # laufende Nummer 'id' zaehlt die Koerper-Befunde mit (Umnummerierung, kein Messwert) - alles andere muss bitgleich sein
    return [json.dumps({k: v for k, v in b.items() if k != "id"}, sort_keys=True) for b in e["befunde"] if b["art"] not in ("fehlt_koerper", "ebenenversatz")]


def main():
    tmp = __import__("pfade").temp_ordner(prefix="abw_ort_")
    nur = sys.argv[sys.argv.index("--nur") + 1] if "--nur" in sys.argv else None
    # gleiche Szene wie test_abweichung_fuss_koerper (Brunnenstock + Trog vor der Reliefwand), Kameras rundum fern + vorn nah
    kams = [(np.array([40 * math.cos(a), 40 * math.sin(a), 3.0 + 20 * (i % 2)]), (0, 0, 12.0), f"k{i}") for i, a in enumerate(np.radians(np.arange(75, 290, 42)))]
    kams += [(np.array([14.0, y, z]), (4.0, 0.25 * y, 1.8), f"vorn{i}") for i, (y, z) in enumerate((y, z) for y in (-9.0, -4.5, 0.0, 4.5, 9.0) for z in (1.6, 4.0))]
    def am_koerper(b): return b["mitte"][0] >= 3.5 and abs(b["mitte"][1]) <= 1.5 and b["mitte"][2] <= 3.8
    ohne = trimesh.util.concatenate(TF.relief_wand())
    sz = TF.szene(tmp, "K", TF.relief_wand() + TF.koerper(), kams)
    # FESTER FOTOSATZ wie bestand/finder_fotosatz.json: Ganz-Modell-Satz (fern) + zwei Nahkameras vom selben Standpunkt (Serienbild)
    fest = [f"k{i}" for i in range(6)] + ["vorn4", "vorn5"]
    fp = os.path.join(sz["tmp"], "fotosatz.json"); json.dump(fest, open(fp, "w"))
    if nur in (None, "O1", "O2", "O3"):
        rc0, e0 = lauf(sz, ohne, "alt", ("--koerper_vorn", "--kameras_wie", fp, "--ohne_ortsprobe"))
        k0 = [b for b in e0["befunde"] if b["art"] == "fehlt_koerper" and am_koerper(b) and b["schwere"] > 0.3]
        print(f"  alt Probe {({k: v for k, v in (e0.get('koerper_vorn') or {}).items() if k != 'verworfen_gruppen'})}", flush=True)
        pruef(rc0 == 0 and not k0, f"O1 Luecke reproduziert: fester Fotosatz ohne Nahkameras -> kein fehlt_koerper am Koerper: {TF.kurz(k0)}")
        rc1, e1 = lauf(sz, ohne, "neu", ("--koerper_vorn", "--kameras_wie", fp))
        kv = e1.get("koerper_vorn") or {}; orte = kv.get("ortsproben") or []
        k1 = [b for b in e1["befunde"] if b["art"] == "fehlt_koerper" and am_koerper(b)]
        for o in orte: print(f"  Ort {o.get('kasten')} Trichter {o.get('trichter')} -> {o.get('befunde')}", flush=True)
        if nur in (None, "O2"):
            pruef(rc1 == 0 and any(b["schwere"] > 0.3 and b["kantentiefe"]["getrennte_fotos"] >= 3 and set(b["fotos"]) - set(fest) for b in k1),
                  f"O2 Ortsprobe: fehlt_koerper am Koerper mit >= 3 getrennten Fotos, darunter Fotos ausserhalb des festen Satzes: {TF.kurz(k1)} "
                  f"{[(b['fotos'], b['kantentiefe']['getrennte_fotos']) for b in k1][:2]}")
            tr = [o.get("trichter") or {} for o in orte]
            pruef(bool(orte) and all(all(k in t for k in ("zugelassen", "im_bild", "frei", "verdeckt", "gewaehlt", "gemessen", "standpunkte")) for t in tr),
                  f"O2b Trichter je Ort mit Zaehlern zugelassen/im_bild/frei/verdeckt/gewaehlt/gemessen/standpunkte: {tr[:2]}")
        if nur in (None, "O3"):
            a_, b_ = ohne_kv(e0), ohne_kv(e1)
            for x, y in zip(a_, b_):
                if x != y: X, Y = json.loads(x), json.loads(y); print(f"  Unterschied: {[(k, X.get(k), Y.get(k)) for k in set(X) | set(Y) if X.get(k) != Y.get(k)]}", flush=True)
            gleich = (e0["kamera_liste"] == e1["kamera_liste"] == fest and a_ == b_ and json.dumps(e0["rest_je_foto"], sort_keys=True) == json.dumps(e1["rest_je_foto"], sort_keys=True)
                      and json.dumps(e0["restkarte"], sort_keys=True) == json.dumps(e1["restkarte"], sort_keys=True))
            pruef(gleich, f"O3 Nullbeweis Messgeraet: kamera_liste {e1['kamera_liste'] == fest}, Befunde ohne Koerper gleich {a_ == b_} ({len(a_)}/{len(b_)}), "
                          f"rest_je_foto/restkarte gleich")
    if nur in (None, "O4"):
        fp4 = os.path.join(sz["tmp"], "fotosatz.json")
        rc, e = lauf(sz, trimesh.util.concatenate(TF.relief_wand() + TF.koerper()), "wahr", ("--koerper_vorn", "--kameras_wie", fp4))
        k4 = [b for b in e["befunde"] if b["art"] == "fehlt_koerper" and b["schwere"] > 0.3]
        pruef(rc == 0 and not k4, f"O4 Gegenprobe Modell = Wahrheit mit Ortsprobe -> kein fehlt_koerper > 0,3: {TF.kurz(k4)} | Orte {len((e.get('koerper_vorn') or {}).get('ortsproben') or [])}")
    if nur in (None, "O5"):
        # Zulassung: vorn0..vorn3 'grob'; vorn0/vorn1 mit kanten_gut (Pose-Kennung passend), vorn2 kanten_gut mit FALSCHER Kennung, vorn3 ohne Beleg
        import kamera_kanten_guete as KKG, fotokanten_tor as FK
        od = os.path.dirname(sz["op"]); kg = {}
        for nr in ("vorn0", "vorn1", "vorn2", "vorn3"):
            p = os.path.join(od, "messprotokoll", f"K-{nr}.json"); K = json.load(open(p)); K["kamera"]["sfm_guete"] = {"klasse": "grob"}; json.dump(K, open(p, "w"))
            if nr != "vorn3": kg[nr] = dict(nr=nr, klasse="kanten_gut", pose=KKG.pose_kennung(K["kamera"]) if nr != "vorn2" else "falsch")
        os.makedirs(os.path.join(od, "audit"), exist_ok=True); json.dump(dict(kameras=kg), open(os.path.join(od, "audit", "kamera_kanten_guete.json"), "w"))
        obj = json.load(open(sz["op"]))
        Z = AF.ort_zugelassen(sz["op"], obj, sz["tmp"])
        nrs = {c["nr"] for c in Z[0]}
        pruef({"vorn0", "vorn1"} <= nrs and not ({"vorn2", "vorn3"} & nrs) and Z[1].get("nicht_zugelassen", 0) >= 2,
              f"O5 Zulassung: grob+kanten_gut (passende Pose) zugelassen, grob ohne/mit falschem Beleg nicht, gezaehlt: {sorted(nrs)} | {Z[1]}")
    if nur in (None, "O6"):
        # KETTEN-VEREINEN (echt 10.12. kurz_20261210_113528: 127 Kandidaten wuchsen per Ueberlappungs-Kette zu EINEM Ort ueber den ganzen Turm)
        gr = [dict(grund="fotos", punkte=50 - i, fotos=1, mitte=[0.0, 1.5 * i, 2.0], kasten=[[-1.0, 1.5 * i - 1.0, 0.0], [1.0, 1.5 * i + 1.0, 4.0]]) for i in range(20)]
        gr.append(dict(grund="sicht", punkte=5, fotos=2, mitte=[0.0, 0.3, 2.0], kasten=[[-0.5, -0.2, 1.0], [0.5, 0.8, 3.0]]))
        gr.append(dict(grund="modellumriss", punkte=500, fotos=9, mitte=[0.0, 40.0, 2.0], kasten=[[-1.0, 39.0, 0.0], [1.0, 41.0, 4.0]]))
        L = AF.ort_kandidaten(gr)
        gross = max(float(np.prod(np.asarray(o["kasten"][1]) - np.asarray(o["kasten"][0]))) for o in L)
        pruef(gross <= 2 * 2 * 4 + 1e-9 and len(L) >= 10 and sum(len(o["gruppen"]) for o in L) == 21,
              f"O6 Kandidatenorte ohne Ketten-Vereinen: {len(L)} Orte, groesster Kasten {gross:.1f} m3 (Gruppenkasten 16 m3), 21 Gruppen zugeordnet, modellumriss ausgelassen")
    if nur in (None, "Q"):
        for name in ("ortsprobe", "ort_kameras", "ort_kandidaten", "ort_zugelassen"):
            fn = getattr(AF, name, None)
            if fn is None: pruef(False, f"Q {name}() fehlt"); continue
            src = "\n".join(l.split("#")[0] for l in inspect.getsource(fn).split("\n")); src = re.sub(r'"""[\s\S]*?"""', "", src)
            lit = re.findall(r"brunnen|sockel|pfeiler|schwabentor|sued|nord|\.jpg|\.png|finder_fotosatz", src, re.I)
            pruef(not lit, f"Q {name}() ohne Einzelfall-Literale: {lit}")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
