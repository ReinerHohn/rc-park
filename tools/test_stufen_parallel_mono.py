#!/usr/bin/env python3
"""Mini-Test (< 30 s, ohne GPU, Dummy-Stufen) 28.11.2026 Laufzeit der Kette: stufen_parallel BREITE (Gruppe 'mono'), gesamtkette.mono_waende (gleiches Ergebnis
mit/ohne RCPARK_STUFEN_PARALLEL), Stufen-Spur (RCPARK_STUFEN_SPUR=1 -> stufen_spur.jsonl) und tools/stufen_graph.py.
  A breite_nach_budget: groesste Breite, deren k groesste Bedarfe passen; < 2 -> sequentiell.
  B ausfuehren(breite=2) mit 4 Stufen je 1 s: hoechstens 2 gleichzeitig, Wandzeit ~2 s, Dateien bitgleich + Bericht in alter Reihenfolge wie sequentiell.
  C mono_waende: Schalter aus / an (Buchung 7000 MiB) / an mit 6500 MiB (seit 05.12.2026 Deckel 2200 + Kontext = 2300 je Wand: 2 passen) / an mit 4000 MiB (Budget -> sequentiell):
    gleiche FK-Eintraege, gleiche Dateien, gleiche Stufenfolge; an ist kuerzer; Befehl traegt --gpu_mb 2200 (= stufen_parallel.MONO_GPU_MB).
  D Stufen-Spur: eine Dummy-Stufe liest a.txt, schreibt b.txt -> jsonl-Zeile mit Eingabe/Ausgabe.
  E stufen_graph: RAW/WAW/WAR/BERICHT, Gruppe aufeinanderfolgender unabhaengiger Stufen, Ideal-Wandzeit."""
import os, sys, io, json, time, shutil, hashlib, tempfile, threading, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"; os.environ["RCPARK_SPEICHER_WIEDERHOL"] = "0"
import gesamtkette as GK, stufen_parallel as SP, stufen_graph as SG, datei_spur as DS

F = 0
def pruef(b, t):
    global F
    print(("    ok    " if b else "    FEHLER ") + t); F += (not b)

wurzel = tempfile.mkdtemp(prefix="test_stufen_parallel_mono_", dir="/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else None)
still = lambda: contextlib.redirect_stdout(io.StringIO())
# Budget ohne Blick auf den echten Rechner (dort laeuft evtl. ein Kettenlauf, MemAvailable schwankt): nur die Buchung aus der Umgebung
SP.budget = lambda env=None: (int((os.environ if env is None else env).get("RCPARK_RAM_MB", "9000")) - SP.KETTE_SELBST_MB, min(int((os.environ if env is None else env).get("RCPARK_GPU_MB", "0")), SP.GPU_GRENZE_MB))
try:
    # A
    pruef(SP.breite_nach_budget([(3000, 3500)] * 4, 9000, 7000, 2)[0] == 2, "A 2 x (3000 MiB, 3500 MiB VRAM) passen in 9000/7000")
    pruef(SP.breite_nach_budget([(3000, 3500)] * 4, 9000, 6500, 2)[0] < 2, "A VRAM 6500 -> < 2 (sequentiell)")
    pruef(SP.breite_nach_budget([(1000, 0)] * 5, 9000, 0, 3)[0] == 3, "A Breite durch Wunsch begrenzt (3)")
    pruef((SP.bedarf("mono_w03") or (0, 0))[1] == SP.mono_bedarf_vram() == 2300 and SP.MONO_GPU_MB == 2200 and (SP.bedarf("mono_w03") or (0, 0))[0] > 0 and SP.graph_eintrag("mono_w03")["gruppe"] == "mono" and SP.graph_eintrag("mono_messkoerper") is None, "A Bedarf/Graph fuer mono_<wand>, mono_messkoerper nicht")

    # B
    PYX = sys.executable
    def stufe(name, aus, s=1.0):
        code = f"import time, hashlib; time.sleep({s}); open({aus!r}, 'wb').write(hashlib.sha256(b'{name}').digest() * 100); print('fertig {name}')"
        return dict(name=name, cmd=[PYX, "-c", code], ok=(0,), schreibt=[aus], liest=[], ram_mb=1000, gpu_mb=3000)
    def lauf_folge(d, par):
        os.makedirs(d, exist_ok=True); B = dict(schritte=[], _pfad=os.path.join(d, "b.json")); log = os.path.join(d, "k.log")
        A = [stufe(f"s{i}", os.path.join(d, f"s{i}.bin")) for i in range(4)]; t = time.time()
        with still():
            if par: r = SP.ausfuehren(B, "mono", A, log, GK.lauf, GK.notiz, None, env=dict(os.environ, RCPARK_STUFEN_PARALLEL="1", RCPARK_RAM_MB="9000", RCPARK_GPU_MB="7000"), breite=2)
            else:
                r = None
                for a_ in A: GK.lauf(B, a_["name"], a_["cmd"], log, ok=a_["ok"])
        return B, time.time() - t, r, {f: hashlib.sha256(open(os.path.join(d, f), "rb").read()).hexdigest() for f in sorted(os.listdir(d)) if f.endswith(".bin")}
    Bs, ts, _, fs = lauf_folge(os.path.join(wurzel, "bs"), False); Bp, tp, rp, fp = lauf_folge(os.path.join(wurzel, "bp"), True)
    S_ = [e for e in Bp["schritte"] if "start" in e]
    st_ = sorted(e["start"] for e in S_); gleichzeitig = 4 if st_[3] - st_[0] < 0.5 else 2      # Breite 2: die 3. Stufe startet erst nach dem Ende der 1. (~1 s)
    pruef(bool(rp) and fs == fp and [e["stufe"] for e in Bs["schritte"]] == [e["stufe"] for e in S_], f"B Dateien bitgleich, Stufenfolge gleich ({[e['stufe'] for e in S_]})")
    pruef(tp < ts * 0.75 and tp > 1.8 and gleichzeitig <= 2, f"B Breite 2: Wand {tp:.1f} s statt {ts:.1f} s, hoechstens {gleichzeitig} gleichzeitig")
    pn = [e for e in Bp["schritte"] if e.get("stufe") == "parallel_mono"]
    pruef(bool(pn) and pn[0].get("breite") == 2, "B Notiz parallel_mono mit Breite 2")

    # C mono_waende mit Dummy-lauf (ersetzt nur den Prozessstart; Auswahl, Reihenfolge, Auswertung = echter Code)
    lauf_echt = GK.lauf; sperre = threading.Lock(); aktiv = [0, 0]; gpu_arg = []
    def lauf_dummy(B, name, cmd, log, ok=(0,), timeout=None, platz=()):
        with sperre: aktiv[0] += 1; aktiv[1] = max(aktiv[1], aktiv[0])
        gpu_arg.append(cmd[cmd.index("--gpu_mb") + 1]); t0 = time.time(); time.sleep(0.8); mo = cmd[5]; w = os.path.basename(mo)[:-9]; rc = 4 if w == "w02" else 0
        if rc == 0: open(mo, "wb").write(hashlib.sha256(w.encode()).digest())
        json.dump(dict(fotos=[dict(korrelation_band_scan=0.3 + int(w[1:]) / 100)], fugenabgleich=dict(feld=0.5)), open(mo[:-4] + ".json", "w"))
        B["schritte"].append(dict(stufe=name, rc=rc, ok=rc in ok, sekunden=round(time.time() - t0), start=t0))
        with sperre: aktiv[0] -= 1
        return rc, ""
    def mono_lauf(d, env):
        Z = os.path.join(d, "m"); os.makedirs(os.path.join(Z, "relief"), exist_ok=True); stl = os.path.join(d, "messkoerper.stl"); open(stl, "w").write("x")
        FK = dict(waende=[dict(name=f"w{i:02d}", laenge=6.0, z1=8.0) for i in range(5)])
        FK["waende"][3]["aus"] = True
        for w in FK["waende"]: open(os.path.join(Z, "relief", w["name"] + "_misch.npz"), "w").write("m")
        open(os.path.join(Z, "relief", "w01_mono.jpg"), "w").write("alt")       # Altstand muss weg
        alt = {k: os.environ.get(k) for k in env}; os.environ.update(env); B = dict(schritte=[], _pfad=os.path.join(d, "b.json")); aktiv[1] = 0; t = time.time()
        try:
            with still(): r = GK.mono_waende(B, FK, Z, "modelle/x/objekt.json", stl, os.path.join(d, "k.log"))
        finally:
            for k, v in alt.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v
        dat = {f: hashlib.sha256(open(os.path.join(Z, "relief", f), "rb").read()).hexdigest() for f in sorted(os.listdir(os.path.join(Z, "relief")))}
        return r, FK, dat, [e["stufe"] for e in B["schritte"] if "rc" in e], time.time() - t, aktiv[1], [e for e in B["schritte"] if e.get("stufe") == "parallel_mono"]
    GK.lauf = lauf_dummy
    try:
        r0 = mono_lauf(os.path.join(wurzel, "c0"), dict(RCPARK_STUFEN_PARALLEL="0"))
        r1 = mono_lauf(os.path.join(wurzel, "c1"), dict(RCPARK_STUFEN_PARALLEL="1", RCPARK_GPU_MB="7000", RCPARK_RAM_MB="9000"))
        r2 = mono_lauf(os.path.join(wurzel, "c2"), dict(RCPARK_STUFEN_PARALLEL="1", RCPARK_GPU_MB="4000", RCPARK_RAM_MB="9000"))
        r3 = mono_lauf(os.path.join(wurzel, "c3"), dict(RCPARK_STUFEN_PARALLEL="1", RCPARK_GPU_MB="6500", RCPARK_RAM_MB="9000"))
    finally: GK.lauf = lauf_echt
    pruef(r0[0] == r1[0] == r2[0] and r0[0][2] == ["w03"] and r0[0][0] == ["w00", "w01", "w04"], f"C mono_w/mono_v/mono_u gleich ({r0[0]})")
    pruef(r0[1] == r1[1] == r2[1], "C FK-Eintraege (w['mono']) gleich")
    pruef(r0[2] == r1[2] == r2[2] and "w01_mono.jpg" not in r1[2], "C relief/ bitgleich, Altstand w01_mono.jpg entfernt")
    pruef(r0[3] == r1[3] == r2[3] == r3[3] == ["mono_w00", "mono_w01", "mono_w02", "mono_w04"], f"C Stufenfolge im Bericht gleich ({r1[3]})")
    pruef(r1[5] == 2 and r0[5] == 1 and r1[4] < r0[4] * 0.75, f"C an: 2 gleichzeitig, {r1[4]:.1f} s statt {r0[4]:.1f} s")
    pruef(r2[5] == 1 and r2[6] and "Budget" in r2[6][0].get("hinweis", ""), "C Buchung 4000 MiB -> sequentiell mit Budget-Notiz")
    pruef(r3[0] == r0[0] and r3[1] == r0[1] and r3[2] == r0[2] and r3[3] == r0[3] and r3[5] == 2 and r3[4] < r0[4] * 0.75, f"C Buchung 6500 MiB (2 x 2300): 2 gleichzeitig, gleiche Ergebnisse, {r3[4]:.1f} s statt {r0[4]:.1f} s")
    pruef(gpu_arg and set(gpu_arg) == {str(SP.MONO_GPU_MB)}, f"C Befehl je Wand mit --gpu_mb {SP.MONO_GPU_MB}: {sorted(set(gpu_arg))}")

    # D Stufen-Spur
    if DS.verfuegbar():
        d = os.path.join(wurzel, "d"); os.makedirs(d); open(os.path.join(d, "a.txt"), "w").write("a"); B = dict(schritte=[], _pfad=os.path.join(d, "b.json"))
        os.environ["RCPARK_STUFEN_SPUR"] = "1"; os.environ["RCPARK_STUFEN_SPUR_AUS"] = os.path.join(d, "spur.jsonl"); os.environ.pop(DS.SPUR_AKTIV, None)
        try:
            with still(): GK.lauf(B, "probe", [sys.executable, "-I", "-c", f"open({os.path.join(d, 'b.txt')!r}, 'w').write(open({os.path.join(d, 'a.txt')!r}).read())"], os.path.join(d, "k.log"))
        finally: os.environ.pop("RCPARK_STUFEN_SPUR"); os.environ.pop("RCPARK_STUFEN_SPUR_AUS")
        z = [json.loads(x) for x in open(os.path.join(d, "spur.jsonl"))] if os.path.exists(os.path.join(d, "spur.jsonl")) else []
        pruef(len(z) == 1 and os.path.join(d, "a.txt") in z[0]["eingaben"] and os.path.join(d, "b.txt") in z[0]["ausgaben"] and open(os.path.join(d, "b.txt")).read() == "a"
              and B["schritte"][-1].get("spur"), "D Stufen-Spur: a.txt Eingabe, b.txt Ausgabe, Stufe lief normal")
    else: print("    SKIP D (strace fehlt)")

    # E stufen_graph
    S = [dict(stufe="a", sekunden=10, ausgaben=["/x/a.json"]), dict(stufe="b", sekunden=20, eingaben=["/x/a.json"], ausgaben=["/x/b.json"]),
         dict(stufe="c", sekunden=30, eingaben=["/x/f.jpg"], ausgaben=["/x/c.json"]), dict(stufe="d", sekunden=40, eingaben=["/x/f.jpg"], ausgaben=["/x/d.json"]),
         dict(stufe="e", sekunden=5, ausgaben=["/x/f.jpg"]), dict(stufe="f", sekunden=1, eingaben=["/y/gesamtkette_bericht.json"])]
    pruef(SG.gruende(S[0], S[1])[0].startswith("RAW") and not SG.gruende(S[2], S[3]) and SG.gruende(S[2], S[4])[0].startswith("WAR") and "BERICHT" in SG.gruende(S[0], S[5]),
          "E RAW / unabhaengig / WAR / BERICHT")
    R = SG.bericht(S, min_s=10)
    pruef(any(g["stufen"][:2] == ["b", "c"] or g["stufen"] == ["c", "d"] or "d" in g["stufen"] for g in R["gruppen"]) and R["ideal_wand_s"] < R["summe_s"],
          f"E Gruppen {[g['stufen'] for g in R['gruppen']]}, ideal {R['ideal_wand_s']} s < Summe {R['summe_s']} s")
    # F lauf_bitgleich: relief/ aus C (aus/an) gleich, Log ausgenommen; geaenderte Datei erkannt; Bericht-Folge ohne parallel_*
    import lauf_bitgleich as LBG
    v = LBG.ordner_vergleich(os.path.join(wurzel, "c0", "m"), os.path.join(wurzel, "c1", "m"))
    open(os.path.join(wurzel, "c2", "m", "relief", "w00_mono.npz"), "wb").write(b"anders"); w_ = LBG.ordner_vergleich(os.path.join(wurzel, "c0", "m"), os.path.join(wurzel, "c2", "m"))
    for n_, B_ in (("ba", Bs), ("bb", dict(Bp, schritte=[dict(stufe="LAUF_START")] + Bp["schritte"]))): json.dump(B_, open(os.path.join(wurzel, n_ + ".json"), "w"))
    vb = LBG.bericht_vergleich(os.path.join(wurzel, "ba.json"), os.path.join(wurzel, "bb.json"))
    pruef(not v["anders"] and not v["nur_a"] and v["gleich"] >= 3 and w_["anders"] == ["relief/w00_mono.npz"] and vb["folge_gleich"], "F lauf_bitgleich: gleich / Abweichung erkannt / Bericht ohne parallel_* gleich")
finally:
    shutil.rmtree(wurzel, ignore_errors=True)
print("ALLE TESTS BESTANDEN" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
