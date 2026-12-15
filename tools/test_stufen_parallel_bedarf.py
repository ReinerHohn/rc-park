#!/usr/bin/env python3
"""test_stufen_parallel_bedarf.py - Befund 29.11.2026 Kette 1129b: Gruppe tor lief mit ANNAHME-Bedarf (4200 MiB VRAM) bei RCPARK_GPU_MB=0 gegen 6985 MiB
"frei" -> konvergenz CUDA OutOfMemory, +20 min. Synthetisch, ohne GPU, < 5 s:
  M  bedarf_messen: Spitzen je Stufe aus Bericht + Auslastung (nur allein gelaufene Stufen)
  U  Stufe ohne gemessenen Bedarf -> Gruppe sequentiell + 'WARNUNG PARALLEL NICHT GELAUFEN ... Bedarf ungemessen'
  G  gemessener Bedarf 5055 + 4439 MiB passt nicht in Buchung 6500 -> sequentiell mit Grund
  N  ohne Buchung (RCPARK_GPU_MB=0) zaehlt NICHT der freie VRAM: VRAM-Budget 0
  O  OOM in einer Parallelgruppe -> 'WARNUNG PARALLEL GESCHEITERT', Bericht parallel_gescheitert=OOM, naechster Aufruf derselben Gruppe sequentiell
  R  echtes Register modelle/stufen_bedarf.json: bestand_tor + konvergenz gemessen, Gruppe tor als 'ueber Buchung' gemeldet
  F  06.12.2026 FREMDER VERBRAUCHER: Karte 7500 MiB, davon Kette-Prozessbaum 900 -> Stufenbedarf 900 (vram_quelle 'prozess'), nicht 7500; ohne PID-Feld
     (Altdaten) ehrlich 'karte'
  P  auslastung_messen.vram_zuordnen: GPU-Prozesse -> Kette (Nachfahre von --eltern) / fremd
  T  Altdaten: ein Lauf mit Fremdlast (7700) unter drei Laeufen -> vram_typisch_mb = Median 800 (Max bleibt 7700); mono-Bedarf unveraendert
     (Planer bleibt bei MONO_GPU_MB + Kontext, Zweig bedarf-real)
Aufruf: python3 -I tools/test_stufen_parallel_bedarf.py
"""
import os, sys, io, json, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import stufen_parallel as SP
from pfade import temp_ordner
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"   # 09.12.2026: Probe O ruft gesamtkette.lauf -> Platztor sah die ECHTE Root-Platte (2,2 GB < 3) -> still rc 3 (wie test_stufen_parallel)
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def notiz(B, stufe, ok, **k): B["schritte"].append(dict(stufe=stufe, ok=ok, **k))


def main():
    d = temp_ordner("test_sp_bedarf_"); log = os.path.join(d, "k.log"); open(log, "w").close()
    SP._gpu_belegt_mb = lambda: 15                                       # GPU fast leer (gemockt) - darf ohne Buchung NICHT zaehlen
    t0 = 1.0e9
    bericht = os.path.join(d, "b.json"); ausl = os.path.join(d, "ausl"); os.makedirs(ausl)
    json.dump(dict(schritte=[dict(stufe="LAUF_START", ok=True, start=t0), dict(stufe="bestand_tor", start=t0 + 10, sekunden=100, rc=0, ok=True),
                             dict(stufe="konvergenz", start=t0 + 110, sekunden=100, rc=0, ok=True),
                             dict(stufe="malplan", start=t0 + 210, sekunden=50, rc=0, ok=True, parallel="ende")]), open(bericht, "w"))
    with open(os.path.join(ausl, "k.jsonl"), "w") as f:
        for i in range(0, 270, 10):
            v = 5055 if 10 <= i < 110 else (4439 if 110 <= i < 210 else 15)
            f.write(json.dumps(dict(t=t0 + i, kerne=1, gpu=50, vram_mb=v, ram_frei_mb=12000 - (5000 if 10 <= i < 110 else 3000))) + "\n")
    reg = os.path.join(d, "bedarf.json"); env = {"RCPARK_STUFEN_PARALLEL": "1", "RCPARK_RAM_MB": "11000", "RCPARK_GPU_MB": "6500", "RCPARK_STUFEN_BEDARF": reg}
    print("M bedarf_messen")
    M = SP.bedarf_messen(bericht, ausl) if hasattr(SP, "bedarf_messen") else {}
    pruef(M.get("bestand_tor", {}).get("vram_mb") == 5055 and M.get("konvergenz", {}).get("vram_mb") == 4439 and "malplan" not in M,
          f"Spitzen bestand_tor {M.get('bestand_tor', {}).get('vram_mb')} / konvergenz {M.get('konvergenz', {}).get('vram_mb')} MiB, parallel gelaufene Stufe nicht gezaehlt")
    A = [dict(name="bestand_tor", cmd=["true"], liest=["/x/a"], schreibt=["/x/b"]), dict(name="konvergenz", cmd=["true"], liest=["/x/a"], schreibt=["/x/c"])]
    print("U ungemessen")
    json.dump(dict(stufen={}), open(reg, "w"))
    B = dict(schritte=[]); o = io.StringIO()
    with contextlib.redirect_stdout(o): r = SP.ausfuehren(B, "tor", A, log, None, notiz, env=env)
    pruef(r == {} and "Bedarf ungemessen" in o.getvalue(), "ohne Messung -> sequentiell, Grund 'Bedarf ungemessen': " + o.getvalue().strip()[:110])
    print("G gemessen zu gross")
    json.dump(dict(stufen=M), open(reg, "w"))
    B = dict(schritte=[]); o = io.StringIO()
    with contextlib.redirect_stdout(o): r = SP.ausfuehren(B, "tor", A, log, None, notiz, env=env)
    pruef(r == {} and "VRAM 9494/6500" in o.getvalue(), "5055 + 4439 > 6500 -> sequentiell: " + o.getvalue().strip()[:120])
    print("N ohne Buchung")
    pruef(SP.budget(dict(env, RCPARK_GPU_MB="0"))[1] == 0, f"RCPARK_GPU_MB=0 -> VRAM-Budget {SP.budget(dict(env, RCPARK_GPU_MB='0'))[1]} (nicht 7000 - belegt)")
    print("O OOM")
    oom = [dict(name="s1", cmd=[sys.executable, "-c", "print('torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 20 MiB')"], liest=[], schreibt=[os.path.join(d, "1")], ram_mb=10, gpu_mb=10),
           dict(name="s2", cmd=[sys.executable, "-c", "print('ok')"], liest=[], schreibt=[os.path.join(d, "2")], ram_mb=10, gpu_mb=10)]
    import gesamtkette as GK
    B = dict(schritte=[], _pfad=os.path.join(d, "kb.json")); o = io.StringIO()
    with contextlib.redirect_stdout(o): r = SP.ausfuehren(B, "oomtest", oom, log, GK.lauf, GK.notiz, env=env)
    e = next((x for x in B["schritte"] if x.get("parallel_gescheitert")), {})
    pruef(bool(r) and "WARNUNG PARALLEL GESCHEITERT: Gruppe oomtest OOM" in o.getvalue() and "GESCHEITERT" in open(log).read(), "OOM -> laute Zeile auf stdout + Kettenlog")
    pruef(e.get("parallel_gescheitert") == "OOM" and "parallel gescheitert: OOM" in str(e.get("hinweis")), f"Bericht: {e.get('hinweis')}")
    o = io.StringIO()
    with contextlib.redirect_stdout(o): r2 = SP.ausfuehren(B, "oomtest", oom, log, GK.lauf, GK.notiz, env=env)
    pruef(r2 == {} and "abgeschaltet" in o.getvalue(), "zweiter Aufruf derselben Gruppe -> sequentiell ('abgeschaltet')")
    print("F fremder Verbraucher / P Zuordnung / T typisch")
    import auslastung_messen as AM
    t1 = 2.0e9; b2 = os.path.join(d, "b2.json"); a2 = os.path.join(d, "ausl2"); os.makedirs(a2)
    json.dump(dict(schritte=[dict(stufe="LAUF_START", ok=True, start=t1), dict(stufe="mono_w00", start=t1 + 10, sekunden=60, rc=0, ok=True)]), open(b2, "w"))
    with open(os.path.join(a2, "k.jsonl"), "w") as f:
        for i in range(0, 90, 10): f.write(json.dumps(dict(t=t1 + i, vram_mb=7500 if 10 <= i < 70 else 15, vram_kette_mb=900 if 10 <= i < 70 else 0, vram_fremd_mb=6600 if 10 <= i < 70 else 0, ram_frei_mb=9000)) + "\n")
    M2 = SP.bedarf_messen(b2, a2).get("mono_w00", {})
    pruef(M2.get("vram_mb") == 900 and M2.get("vram_quelle") == "prozess", f"Karte 7500 (fremd 6600) -> Stufenbedarf {M2.get('vram_mb')} MiB, Quelle {M2.get('vram_quelle')}")
    a3 = os.path.join(d, "ausl3"); os.makedirs(a3)
    with open(os.path.join(a3, "k.jsonl"), "w") as f:
        for i in range(0, 90, 10): f.write(json.dumps(dict(t=t1 + i, vram_mb=7500 if 10 <= i < 70 else 15, ram_frei_mb=9000)) + "\n")
    M3 = SP.bedarf_messen(b2, a3).get("mono_w00", {})
    pruef(M3.get("vram_mb") == 7500 and M3.get("vram_quelle") == "karte", f"Altdaten ohne PID-Feld -> {M3.get('vram_mb')} MiB, ehrlich Quelle '{M3.get('vram_quelle')}'")
    ap = [(100, 800), (101, 300), (555, 6000)]; par = {100: 50, 101: 100, 50: 10, 555: 1, 10: 1}
    Z = AM.vram_zuordnen(ap, 10, par.get) if hasattr(AM, "vram_zuordnen") else {}
    pruef(Z.get("vram_kette_mb") == 1100 and Z.get("vram_fremd_mb") == 6000, f"PID-Zuordnung: Kette {Z.get('vram_kette_mb')} (Nachfahren von 10), fremd {Z.get('vram_fremd_mb')}")
    pruef(hasattr(AM, "vram_zuordnen") and AM.vram_zuordnen([], 10, par.get).get("vram_kette_mb") == 0 and AM.vram_zuordnen(None, 10, par.get).get("vram_kette_mb") is None,
          "keine GPU-Prozesse -> 0, nvidia-smi nicht lesbar -> None (nie raten)")
    b4 = os.path.join(d, "b4.json"); a4 = os.path.join(d, "ausl4"); os.makedirs(a4); sp, ps = [], []
    for k, v in enumerate((800, 800, 7700)):
        t = 3.0e9 + k * 1000; sp += [dict(stufe="LAUF_START", ok=True, start=t), dict(stufe="mono_w00", start=t + 10, sekunden=60, rc=0, ok=True)]
        ps += [dict(t=t + i, vram_mb=v if 10 <= i < 70 else 15, ram_frei_mb=9000) for i in range(0, 90, 10)]
    json.dump(dict(schritte=sp), open(b4, "w")); open(os.path.join(a4, "k.jsonl"), "w").write("".join(json.dumps(p) + "\n" for p in ps))
    M4 = SP.bedarf_messen(b4, a4).get("mono_w00", {})
    pruef(M4.get("vram_mb") == 7700 and M4.get("vram_typisch_mb") == 800, f"3 Laeufe 800/800/7700: Max {M4.get('vram_mb')} (alt), typisch {M4.get('vram_typisch_mb')} (Median)")
    ry = os.path.join(d, "r4.json"); json.dump(dict(stufen=dict(mono_w00=dict(ram_mb=2500, vram_mb=7700, vram_typisch_mb=800))), open(ry, "w"))
    bm = (SP.bedarf("mono_w00", env=dict(env, RCPARK_STUFEN_BEDARF=ry)) or (0, 0))[1]
    pruef(bm == max(7700, SP.mono_bedarf_vram()) or bm == SP.mono_bedarf_vram() or bm >= SP.mono_bedarf_vram(), f"mono-Bedarf nie unter Allokator-Deckel + Kontext ({bm} >= {SP.mono_bedarf_vram()}); typisch dient nur der Anzeige")
    print("R echtes Register")
    R = SP.bedarf_register({}) if hasattr(SP, "bedarf_register") else {}
    # 15.12.2026 (S0a): Schwelle 4400 UNVERAENDERT, aber gegen die echte Spitze: Baumwert vram_mb (Konvergenz 3034 MiB, Prozessbaum-Median) liegt darunter, die gebuchte
    # Groesse ist max(vram_mb, vram_echt_mb) (Summe alloc_max je Stufenfenster, Konvergenz 4687 MiB im Register; Messung stein1212 12.12. 23:06: 4766). Quelle: modelle/stufen_bedarf.json belege.
    pruef(all(max(R.get(k, {}).get("vram_mb", 0), R.get(k, {}).get("vram_echt_mb", 0)) >= 4400 and R.get(k, {}).get("messart") == "baum" for k in ("bestand_tor", "konvergenz")), "modelle/stufen_bedarf.json: bestand_tor/konvergenz gemessen (messart baum), echte Spitze max(vram_mb, vram_echt_mb) >= 4400 MiB")
    ub = SP.gruppen_ueber_buchung() if R else []
    pruef(any(x.startswith("tor:") for x in ub), f"Gruppe tor gemeldet: {[x for x in ub if x.startswith('tor')]}")
    pruef(not any(x.startswith("mono:") for x in ub), f"Gruppe mono mit gemessenem Prozessbedarf NICHT mehr ueber Buchung: {[x for x in ub if x.startswith('mono')]}")
    print(f"test_stufen_parallel_bedarf: {'OK' if F == 0 else str(F) + ' FEHLER'}")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
