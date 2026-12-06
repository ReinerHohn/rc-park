#!/usr/bin/env python3
"""test_fliessband.py - tools/fliessband.py (01.12.2026): Tor nebenher auf Schnappschuss, eingesammelt an der alten Stelle. Synthetisch (Dummy-Tor, strace), < 10 s.
ROTE PROBEN: Tor-Urteil rot bleibt rot (nicht verloren, nicht gruen); Eingabe nach dem Start geaendert -> verworfen (Aufrufer rechnet neu);
STL im Schnappschuss-Quellpfad geaendert -> verworfen; Absturz -> verworfen; Kette endet vorher -> verworfen, echte Dateien unberuehrt;
VRAM-Summe ueber Budget / Stufe ungemessen -> Hauptstufe wartet; ohne Buchung / Spur-Lauf / Schalter aus -> nicht gestartet.
rc 0 = alles gruen."""
import os, sys, json, time, shutil, tempfile, subprocess

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import fliessband as FB

FEHLER = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLT") + " " + text)
    if not ok: FEHLER.append(text)

TOR = r'''
import sys, os, json, time
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
stl = open(a["--stl"]).read(); ein = open(a["--ein"]).read()
time.sleep(float(a.get("--schlaf", "0")))
if a.get("--absturz") == "1": raise RuntimeError("Absturz im Tor")
if a.get("--eigen"):                                   # eigener Ausgabeordner ausserhalb des Schnappschusses (wie <daten>/konvergenz/<lauf>): listen + schreiben
    os.makedirs(a["--eigen"], exist_ok=True); os.listdir(a["--eigen"]); open(os.path.join(a["--eigen"], "m.json"), "w").write("{}")
if a.get("--stat"): os.path.isdir(a["--stat"])        # nur stat (exists/isdir) eines Ordners, Inhalt nie gelesen (wie endmodell_tor audit/)
if a.get("--ersetzen"):                                # eigene Ausgabe ueber Symlink-Pfad, tmp + os.replace, danach gelesen (wie konvergenz formsitz.json)
    os.makedirs(a["--ersetzen"], exist_ok=True); q = os.path.join(a["--ersetzen"], "f.json")
    open(q + ".tmp", "w").write("{}"); os.replace(q + ".tmp", q); open(q).read()
aus = a["--aus"]; os.makedirs(aus, exist_ok=True)
with open(os.path.join(aus, "verlauf.jsonl"), "a") as f: f.write(json.dumps(dict(stl=stl)) + "\n")
rot = ["zone_a"] if "ROT" in stl else []
json.dump(dict(stl=a["--stl"], rot=rot, ein=ein), open(os.path.join(aus, "tor.json"), "w"))
print("TOR fertig ->", os.path.join(aus, "tor.json"))
sys.exit(5 if rot else 0)
'''


def lauf(B, name, cmd, log, ok=(0,), timeout=None):
    t0 = time.time(); print(f"[{time.strftime('%H:%M:%S')}] {name}: {' '.join(cmd)[:120]}", flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    with open(log, "a") as L: L.write(f"\n=== {name}\n" + r.stdout + r.stderr)
    if r.returncode not in ok and "Traceback" in r.stderr: raise RuntimeError("Absturz: " + r.stderr.strip().splitlines()[-1])
    B["schritte"].append(dict(stufe=name, rc=r.returncode, ok=r.returncode in ok, ende=r.stdout.strip().splitlines()[-3:]))
    print(f"    rc {r.returncode}", flush=True); return r.returncode, r.stdout


def notiz(B, name, ok, **k): B["schritte"].append(dict(stufe=name, ok=ok, **k))


def aufbau(w):
    os.makedirs(os.path.join(w, "audit"), exist_ok=True)
    open(os.path.join(w, "modell.stl"), "w").write("solid gut")
    open(os.path.join(w, "audit", "eingabe.json"), "w").write('{"x": 1}')
    open(os.path.join(w, "audit", "verlauf.jsonl"), "w").write('{"stl": "alt"}\n')
    open(os.path.join(w, "tor.py"), "w").write(TOR)
    return dict(stl=os.path.join(w, "modell.stl"), au=os.path.join(w, "audit"), ein=os.path.join(w, "audit", "eingabe.json"), py=os.path.join(w, "tor.py"))


def start(w, F, B, name="tor_x", extra=(), ok=(0, 5)):
    sd = FB.ordner(name); s_stl = os.path.join(sd, "ein", "modell.stl"); s_au = os.path.join(sd, "aus")
    cmd = [sys.executable, "-I", F["py"], "--stl", s_stl, "--ein", F["ein"], "--aus", s_au] + list(extra)
    return FB.starten(B, name, cmd, os.path.join(w, "kette.log"), lauf, notiz, sd, ein=[(F["stl"], s_stl)],
                      aus=[(os.path.join(F["au"], "verlauf.jsonl"), os.path.join(s_au, "verlauf.jsonl")), (F["au"], s_au)], ok=ok, env=ENV)


ENV = dict(os.environ, RCPARK_FLIESSBAND="1", RCPARK_GPU_MB="6500", RCPARK_RAM_MB="64000",
           RCPARK_PARALLEL_BEDARF=json.dumps(dict(tor_x=[100, 3617], klein=[100, 100], gross=[100, 5055])))
for k in ("RCPARK_STUFEN_SPUR", "RCPARK_STUFEN_PARALLEL"): ENV.pop(k, None)


def main():
    if not shutil.which("strace"): print("strace fehlt - Test uebersprungen (Fliessband waere aus)"); return 0
    import pfade
    basis = pfade.temp_ordner("test_fliessband_")                    # Datenplatte (nicht /tmp auf Root), raeumt sich selbst auf
    FB._fluechtig = lambda: ("/proc", "/sys", "/dev", "/usr", "/lib", "/etc", "/run")     # Testdateien liegen in /tmp: nur Systempfade fluechtig
    FB.ordner = lambda name: tempfile.mkdtemp(prefix=f"snap_{name}_", dir=basis)
    FB.ABDRUCK_WURZEL = os.path.join(basis, "abdruck")                     # gelernte Lesemengen nur im Testordner (nie die echte ueberschreiben)
    os.environ.update({k: v for k, v in ENV.items() if k.startswith("RCPARK_")})
    try:
        # 1 GRUEN: Ausgaben an der alten Stelle, Pfade zurueckgebildet, Bericht-Reihenfolge wie linear
        w = os.path.join(basis, "g"); F = aufbau(w); B = dict(schritte=[])
        pruef(start(w, F, B, extra=("--schlaf", "1")) is True, "gestartet")
        pruef(FB.laeuft("tor_x") == ["tor_x"], "laeuft nebenher")
        lauf(B, "zwischen", [sys.executable, "-c", "print(1)"], os.path.join(w, "kette.log"))
        pruef(not os.path.exists(os.path.join(F["au"], "tor.json")), "echte Ausgabe erst an der alten Stelle (nicht vorher)")
        r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        pruef(r is not None and r[1][0] == 0, f"eingesammelt rc 0 ({r and r[1][0]})")
        J = json.load(open(os.path.join(F["au"], "tor.json")))
        pruef(J["stl"] == F["stl"] and "snap_" not in open(os.path.join(F["au"], "tor.json")).read(), "Schnappschuss-Pfad in der Ausgabe auf den echten zurueckgebildet")
        pruef(open(os.path.join(F["au"], "verlauf.jsonl")).read().count("\n") == 2, "Lesen-vor-Schreiben: Verlauf fortgesetzt (alte Zeile + neue)")
        st = [e["stufe"] for e in B["schritte"]]
        pruef(st == ["zwischen", "tor_x", "parallel_fliessband_tor_x"], f"Bericht-Reihenfolge wie linear: {st}")
        pruef(all("snap_" not in json.dumps(e) for e in B["schritte"] if e["stufe"] == "tor_x"), "Bericht-Eintrag ohne Schnappschuss-Pfad")
        # 1b eigener Ausgabeordner (gelistet + selbst beschrieben) gilt nicht als veraltet
        w = os.path.join(basis, "o"); F = aufbau(w); B = dict(schritte=[])
        start(w, F, B, extra=("--eigen", os.path.join(w, "eigen"))); r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        pruef(r is not None, "eigener Ausgabeordner (gelistet, selbst beschrieben) -> nicht verworfen")
        # 2 ROTE PROBE: Tor rot -> rc 5 + rot in der echten Datei (nicht verloren, nicht gruen)
        w = os.path.join(basis, "r"); F = aufbau(w); open(F["stl"], "w").write("solid ROT"); B = dict(schritte=[])
        start(w, F, B); r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        pruef(r is not None and r[1][0] == 5 and json.load(open(os.path.join(F["au"], "tor.json")))["rot"] == ["zone_a"], "ROT bleibt rot (rc 5, rot in audit)")
        pruef([e for e in B["schritte"] if e["stufe"] == "tor_x"][0]["rc"] == 5, "Bericht traegt rc 5")
        # 3 ROTE PROBE: Eingabe nach dem Start geaendert -> verworfen, echte Ausgaben unberuehrt
        w = os.path.join(basis, "v"); F = aufbau(w); B = dict(schritte=[])
        start(w, F, B); time.sleep(0.05); open(F["ein"], "w").write('{"x": 2}')
        r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        nz = [e for e in B["schritte"] if e["stufe"] == "parallel_fliessband_tor_x"]
        pruef(r is None and nz and nz[0].get("verworfen") and "eingabe.json" in nz[0]["grund"], "veraltete Eingabe -> verworfen (Grund nennt die Datei)")
        pruef(not os.path.exists(os.path.join(F["au"], "tor.json")) and open(os.path.join(F["au"], "verlauf.jsonl")).read().count("\n") == 1,
              "verworfen: echte Ausgaben unberuehrt")
        pruef(not any(e["stufe"] == "tor_x" for e in B["schritte"]), "verworfen: kein Bericht-Eintrag des Nebenprozesses")
        # 4 ROTE PROBE: Quelle des Schnappschusses (STL) nach dem Start geaendert -> verworfen (frische_schluessel)
        w = os.path.join(basis, "s"); F = aufbau(w); B = dict(schritte=[])
        start(w, F, B); open(F["stl"], "w").write("solid neu"); os.utime(F["stl"], (time.time() - 3600,) * 2)
        r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        nz = [e for e in B["schritte"] if e["stufe"] == "parallel_fliessband_tor_x"]
        pruef(r is None and nz and "frische_schluessel" in nz[0]["grund"], "STL geaendert (alte mtime) -> verworfen ueber frische_schluessel")
        # 5 Absturz -> verworfen
        w = os.path.join(basis, "a"); F = aufbau(w); B = dict(schritte=[])
        start(w, F, B, extra=("--absturz", "1")); r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        pruef(r is None, "Absturz im Nebenprozess -> verworfen (Aufrufer rechnet neu)")
        # 6 VRAM: grosse Stufe (5055 + 3617 > 6500) und ungemessene Stufe warten; kleine nicht
        w = os.path.join(basis, "b"); F = aufbau(w); B = dict(schritte=[])
        start(w, F, B, extra=("--schlaf", "1.5"))
        FB.vor_stufe("klein", ENV); pruef(FB.laeuft("tor_x") == ["tor_x"], "kleine gemessene Stufe startet sofort daneben")
        FB.vor_stufe("gross", ENV); pruef(FB.laeuft("tor_x") == [], "VRAM-Summe ueber 6500 -> Hauptstufe wartet auf das Tor")
        FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        start(w, F, B, extra=("--schlaf", "1"))
        FB.vor_stufe("ungemessen_xyz", ENV); pruef(FB.laeuft("tor_x") == [], "ungemessene Stufe -> wartet")
        FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        # 7 Kette endet vor der alten Stelle -> verworfen, nichts kopiert
        w = os.path.join(basis, "e"); F = aufbau(w); B = dict(schritte=[])
        start(w, F, B); FB.beenden(B, notiz)
        pruef(not os.path.exists(os.path.join(F["au"], "tor.json")) and not FB._LAUFEND, "beenden: verworfen, nichts kopiert, nichts offen")
        # 8 nicht starten: ohne Buchung / Spur-Lauf / Schalter aus
        w = os.path.join(basis, "n"); F = aufbau(w)
        for k, v, was in (("RCPARK_GPU_MB", "0", "ohne VRAM-Buchung"), ("RCPARK_STUFEN_SPUR", "1", "Spur-Lauf"), ("RCPARK_FLIESSBAND", "0", "Schalter aus")):
            alt = dict(ENV); ENV[k] = v; B = dict(schritte=[])
            pruef(start(w, F, B) is False and not FB._LAUFEND, f"nicht gestartet: {was}")
            ENV.clear(); ENV.update(alt)
        # 10 HARMLOS (Befund 05.12. endmodell_tor 'nur_stat .../audit'): Ordner nur per stat geprueft, Hauptfaden legt danach eine Datei darin an -> nicht verwerfen
        w = os.path.join(basis, "d"); F = aufbau(w); B = dict(schritte=[]); X = os.path.join(w, "statordner"); os.makedirs(X)
        start(w, F, B, extra=("--stat", X, "--schlaf", "0.5")); time.sleep(0.2); open(os.path.join(X, "neu_vom_hauptfaden.json"), "w").write("{}")
        r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        nz = [e for e in B["schritte"] if e["stufe"] == "parallel_fliessband_tor_x"]
        pruef(r is not None, f"Ordner nur gestatet + Hauptfaden schreibt hinein -> NICHT verworfen ({nz and nz[0].get('grund')})")
        # 11 HARMLOS (Befund 05.12. konvergenz 'eingaben .../formsitz.json'): eigene Ausgabe ueber Symlink-Pfad (strace -y loest openat auf, rename bleibt woertlich)
        w = os.path.join(basis, "l"); F = aufbau(w); B = dict(schritte=[]); os.makedirs(os.path.join(w, "echt")); os.symlink(os.path.join(w, "echt"), os.path.join(w, "link"))
        start(w, F, B, extra=("--ersetzen", os.path.join(w, "link", "lauf"))); r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        nz = [e for e in B["schritte"] if e["stufe"] == "parallel_fliessband_tor_x"]
        pruef(r is not None, f"eigene Ausgabe ueber Symlink-Pfad (tmp+replace, dann gelesen) -> NICHT verworfen ({nz and nz[0].get('grund')})")
        # 12 HARMLOS: gelesene Eingabe nach dem Start mit GLEICHEM Inhalt neu geschrieben (Lesemenge aus dem Vorlauf gelernt) -> nicht verwerfen
        w = os.path.join(basis, "h"); F = aufbau(w); B = dict(schritte=[])
        start(w, F, B); FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)                      # Vorlauf: Lesemenge lernen
        B = dict(schritte=[]); start(w, F, B, extra=("--schlaf", "0.5")); time.sleep(0.2); open(F["ein"], "w").write('{"x": 1}')
        r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        nz = [e for e in B["schritte"] if e["stufe"] == "parallel_fliessband_tor_x"]
        pruef(r is not None, f"Eingabe mit gleichem Inhalt neu geschrieben -> NICHT verworfen ({nz and nz[0].get('grund')})")
        # 13 ROTE PROBE: gelernte Eingabe mit ANDEREM Inhalt -> weiterhin verworfen
        B = dict(schritte=[]); start(w, F, B, extra=("--schlaf", "0.5")); time.sleep(0.2); open(F["ein"], "w").write('{"x": 3}')
        r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        nz = [e for e in B["schritte"] if e["stufe"] == "parallel_fliessband_tor_x"]
        pruef(r is None and nz and "eingabe.json" in nz[0].get("grund", ""), "Eingabe mit anderem Inhalt (Abdruck vorhanden) -> verworfen")
        # 14 ROTE PROBE: gestateter Ordner nach dem Start durch eine Datei ersetzt -> verworfen
        w = os.path.join(basis, "dd"); F = aufbau(w); B = dict(schritte=[]); X = os.path.join(w, "statordner"); os.makedirs(X)
        start(w, F, B, extra=("--stat", X, "--schlaf", "0.5")); time.sleep(0.2); os.rmdir(X); open(X, "w").write("x")
        r = FB.einsammeln(B, os.path.join(w, "kette.log"), "tor_x", notiz)
        pruef(r is None, "gestateter Ordner durch Datei ersetzt -> verworfen")
        # 9 Anschluss gesamtkette.fliessband_start: Schnappschuss-Pfade in den Befehlen, Ausgaben in den Schnappschuss, Werkzeuge kennen die Schalter
        import gesamtkette as GK
        w = os.path.join(basis, "k"); F = aufbau(w); zj = os.path.join(w, "objekt.json"); json.dump(dict(stl=F["stl"]), open(zj, "w"))
        fang = {}; alt_st = GK._FB.starten
        GK._FB.starten = lambda B, name, cmd, log, lauf, notiz, sd, ein=(), aus=(), ok=(0,), timeout=None, env=None: fang.update({name: dict(cmd=cmd, sd=sd, ein=ein, aus=aus)}) or True
        from unittest.mock import patch
        try:
            with patch.dict(os.environ, RCPARK_ENDTORE_VORZIEHEN="", RCPARK_FLIESSBAND="1"):
                for name in ("endmodell_tor", "konvergenz"):
                    pruef(not GK.fliessband_start({}, name, zj, w, w, "", []) and not fang,
                          f"{name}: Standard wartet auf regulaeren Aufruf")
            with patch.dict(os.environ, RCPARK_ENDTORE_VORZIEHEN="1", RCPARK_FLIESSBAND="1"):
                for n_, c_ in (("endmodell_tor", GK.endmodell_befehl(zj, w)), ("konvergenz", ["x", "tools/konvergenz.py", zj])):
                    pruef(GK.fliessband_start(dict(schritte=[]), n_, zj, w, w, os.path.join(w, "kette.log"), c_) is True, f"gesamtkette.fliessband_start {n_} ruft fliessband.starten")
        finally: GK._FB.starten = alt_st
        e, k_ = fang["endmodell_tor"], fang["konvergenz"]
        pruef(e["cmd"][e["cmd"].index("--stl") + 1].startswith(e["sd"]) and e["cmd"][e["cmd"].index("--aus") + 1].startswith(e["sd"])
              and e["cmd"][e["cmd"].index("--bestand") + 1].startswith(e["sd"]), "endmodell_tor: --stl/--aus/--bestand im Schnappschuss")
        pruef(k_["cmd"][k_["cmd"].index("--stl") + 1].startswith(k_["sd"]) and k_["cmd"][k_["cmd"].index("--aus") + 1].startswith(k_["sd"]), "konvergenz: --stl/--aus im Schnappschuss")
        pruef(all(not k.startswith(F["au"]) for x in (e, k_) for _, k in x["aus"]) and (F["au"], os.path.join(k_["sd"], "aus")) in k_["aus"], "Ausgaben -> Schnappschuss, Rueckweg nach audit/")
        q_e = open(os.path.join(T, "endmodell_tor.py")).read(); q_k = open(os.path.join(T, "konvergenz.py")).read()
        pruef(all(f'add_argument("{f}"' in q_e for f in ("--stl", "--aus", "--bestand")) and all(f'add_argument("{f}"' in q_k for f in ("--stl", "--aus")),
              "endmodell_tor.py/konvergenz.py kennen --stl/--aus(/--bestand)")
        for x in (e, k_): shutil.rmtree(x["sd"], ignore_errors=True)
    finally:
        shutil.rmtree(basis, ignore_errors=True)
    print(f"test_fliessband: {len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
