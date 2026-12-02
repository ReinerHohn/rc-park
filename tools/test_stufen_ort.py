#!/usr/bin/env python3
"""test_stufen_ort.py - Merker tools/stufen_ort.py (welche Stufe wo, Faktor Pod/lokal, Kosten, Urteil). Synthetisch, CPU, < 1 s:
  E  einlesen: laufzeit.json + Messplatz-Ordner (LIESMICH, _pod/zeiten.txt, pod_messen.log) + lokale Messung -> Register; zweites Einlesen verdoppelt nichts
  U  Urteil: lokal 500 s je Messung, Pod 4 nebeneinander -> Faktor ohne/mit Uebertragung, Kosten = (Rechnen + hoch + runter) * Preis, 'Pod lohnt'
  R  ROTE PROBE: Uebertragung so lang, dass der Pod langsamer ist -> 'lohnt nicht', kippt 'nie'; nur eine Seite gemessen -> 'ungemessen' (nie Urteil aus 0 Messungen)
  K  Kipp-Rate: bei genau upload_min_mb_s ist Faktor mit Uebertragung = Schwelle
  S  Schwelle hergeleitet (Median der Spanne gleichzeitiger Pod-Zeiten), gleiche Werte (gemeinsamer Endstempel) zaehlen nicht
  W  ort_waehlen: 'pod:<gpu>' nur bei 'Pod lohnt', sonst 'lokal'
  B  bericht: Pod-lohnt-Zeile zuerst, GPU-Kandidat mit SCHAETZUNG + 'Probe noetig', kurze Stufe 'SICHER NICHT'
Aufruf: python3 -I tools/test_stufen_ort.py
"""
import os, sys, json, shutil
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import stufen_ort as SO
from pfade import temp_ordner
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def schreib(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(t)


def main():
    d = temp_ordner("test_stufen_ort_")
    try:
        lz = os.path.join(d, "laufzeit.json")
        json.dump(dict(stufen=[dict(stufe="gpu_lang", sekunden=1000, kerne=2, gpu=60), dict(stufe="kurz", sekunden=10, kerne=1, gpu=0),
                               dict(stufe="cpu_lang", sekunden=800, kerne=4, gpu=1)]), open(lz, "w"))
        pm = os.path.join(d, "pm"); schreib(os.path.join(pm, "LIESMICH.md"), "Pod (RTX 4090 Secure, 0,89 USD/h). Hochladen ueber WLAN ~1,2 MB/s.\n")
        schreib(os.path.join(pm, "eich", "mess", "_pod", "zeiten.txt"), "vorstufe 10 s\na 270 s rc=0 par=4\nb 280 s rc=0 par=4\nc 290 s rc=0 par=4\nd 300 s rc=0 par=4\n")
        schreib(os.path.join(pm, "eich", "mess", "pod_messen.log"), "2026-11-29 12:01:14 pod_messen START\n2026-11-29 12:03:33 hochgeladen (120 s)\n... gespiegelt: 4 Messungen, gesamt 630 s\n")
        schreib(os.path.join(pm, "x", "_pod", "zeiten.txt"), "vorstufe 5 s\nvk0 380 s rc=0 par=4\nvk1 361 s rc=0 par=4\n")
        schreib(os.path.join(pm, "y", "_pod", "zeiten.txt"), "vorstufe 5 s\nvk0 176 s rc=0 par=2\nvk1 176 s rc=0 par=2\n")
        lm = os.path.join(d, "lokal"); os.makedirs(os.path.join(lm, "teile"))
        for i, n in enumerate("abcd"):
            p = os.path.join(lm, f"mess_{n}.json"); open(p, "w").write("{}"); os.utime(p, (0, 10 ** 9 + 500 * (i + 1)))
        os.utime(os.path.join(lm, "teile"), (0, 10 ** 9))
        reg = os.path.join(d, "reg.json")
        print("E einlesen")
        R = SO.einlesen(lz, pm, None, lm, reg); SO.speichern(R, reg); n1 = len(R["laeufe"])
        R = SO.einlesen(lz, pm, None, lm, reg); SO.speichern(R, reg); n2 = len(R["laeufe"])
        pruef(n1 == n2 == 3 + 3 + 1, f"Register {n1} -> {n2} Laeufe (3 lokal laufzeit + 3 Pod + 1 lokal Messung, keine Dubletten)")
        e = [x for x in R["laeufe"] if x["stufe"] == "dreiervergleich_dach_traufe_4stl" and x["ort"] != "lokal"][0]
        pruef(e["ort"] == "pod:rtx4090" and e["preis_h"] == 0.89 and e["rechen_s"] == 310 and e["hoch_s"] == 120 and e["runter_s"] == 200,
              f"Pod-Lauf aus Quellen gelesen: {e['ort']} {e['preis_h']} USD/h, Wand {e['rechen_s']} s, hoch {e['hoch_s']} s, runter {e['runter_s']} s")
        pruef("hoch_mb" in e["schaetzung"] and abs(e["hoch_mb"] - 144) < 0.5, f"hoch_mb = 120 s x 1,2 MB/s = {e['hoch_mb']} MB, als SCHAETZUNG markiert")
        print("S Schwelle")
        s, herl = SO.pod_streuung(R)
        pruef(abs(s - (19 / 370.5 + 30 / 285) / 2) < 1e-3 and "hergeleitet" in herl, f"Streuung {s:.4f} = Median der 2 Laeufe mit verschiedenen Zeiten (176/176 zaehlt nicht): {herl}")
        print("U Urteil")
        u = SO.stufe_urteil(R, "dreiervergleich_dach_traufe_4stl")
        pruef(u["lokal_s"] == 500 and u["pod_s"] == round(310 / 4) and abs(u["faktor_ohne"] - 500 / 77.5) < 0.01, f"lokal {u['lokal_s']} s, Pod {u['pod_s']} s je Messung, x{u['faktor_ohne']}")
        pruef(abs(u["faktor_mit"] - 500 / (630 / 4)) < 0.01 and abs(u["kosten_usd_lauf"] - 630 / 3600 * 0.89) < 1e-3, f"mit Uebertragung x{u['faktor_mit']}, {u['kosten_usd_lauf']} USD je Lauf")
        pruef(u["urteil"] == "Pod lohnt", f"Urteil {u['urteil']} (Schwelle x{u['faktor_min']})")
        print("K Kipp-Rate")
        R2 = json.loads(json.dumps(R)); e2 = [x for x in R2["laeufe"] if x is not None and x["stufe"] == e["stufe"] and x["ort"] != "lokal"][0]
        e2["hoch_s"] = e2["hoch_mb"] / u["upload_min_mb_s"]; u2 = SO.stufe_urteil(R2, e["stufe"])
        pruef(abs(u2["faktor_mit"] - u["faktor_min"]) < 0.02, f"bei {u['upload_min_mb_s']} MB/s: Faktor mit Uebertragung x{u2['faktor_mit']} = Schwelle x{u['faktor_min']}")
        print("R rote Probe")
        e2["hoch_s"] = 5000; u3 = SO.stufe_urteil(R2, e["stufe"])
        pruef(u3["urteil"] == "lohnt nicht", f"Upload 5000 s -> {u3['urteil']} (x{u3['faktor_mit']})")
        e2["rechen_s"] = 4000; e2["hoch_s"] = 1; u4 = SO.stufe_urteil(R2, e["stufe"])
        pruef(u4["urteil"] == "lohnt nicht" and str(u4.get("kippt", "")).startswith("nie"), f"Pod schon ohne Upload langsamer -> kippt '{u4.get('kippt')}'")
        print("P Pod-Start (01.12.: Pod je Lauf neu -> Start bis SSH + Loeschen zaehlt zur Zeit und zu den Kosten)")
        R6 = json.loads(json.dumps(R)); e6 = [x for x in R6["laeufe"] if x["stufe"] == e["stufe"] and x["ort"] != "lokal"][0]
        e6["start_s"] = 400; u6 = SO.stufe_urteil(R6, e["stufe"])
        pruef(abs(u6["faktor_mit"] - 500 / (1030 / 4)) < 0.01 and abs(u6["kosten_usd_lauf"] - 1030 / 3600 * 0.89) < 1e-3,
              f"start_s 400 -> mit Uebertragung+Start x{u6['faktor_mit']} (soll {500 / (1030 / 4):.2f}), {u6['kosten_usd_lauf']} USD")
        u5 = SO.stufe_urteil(R, "dreiervergleich_x")
        pruef(u5["urteil"] == "ungemessen" and "Probe" in u5["grund"], f"nur Pod gemessen -> {u5['urteil']}: {u5['grund']}")
        print("W ort_waehlen")
        pruef(SO.ort_waehlen(e["stufe"], R) == "pod:rtx4090" and SO.ort_waehlen("dreiervergleich_x", R) == "lokal" and SO.ort_waehlen("gpu_lang", R) == "lokal",
              "Pod nur bei 'Pod lohnt'; ungemessen/Schaetzung -> lokal")
        print("B bericht")
        z = SO.bericht(R)
        pruef(z and z[0].startswith("POD LOHNT dreiervergleich_dach_traufe_4stl"), "erste Zeile = gemessener Gewinn: " + (z[0][:90] if z else "-"))
        k = [x for x in z if " gpu_lang:" in x]
        pruef(k and k[0].startswith("KANDIDAT") and "SCHAETZUNG" in k[0] and "Probe noetig" in k[0], "GPU-lange Stufe: " + (k[0][:110] if k else "fehlt"))
        pruef(any(x.startswith("SICHER NICHT kurz") for x in z), "kurze Stufe 'SICHER NICHT'")
        pruef(any("CPU-lastige" in x and "cpu_lang" in x for x in z), "CPU-Stufe ungemessen (Pod-CPU nicht gemessen), nie Kandidat")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"test_stufen_ort: {'OK' if F == 0 else str(F) + ' FEHLER'}")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
