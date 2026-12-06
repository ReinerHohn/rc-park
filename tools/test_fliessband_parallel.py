#!/usr/bin/env python3
"""test_fliessband_parallel.py - FLIESSBAND/VORZIEHEN und PARALLELGRUPPEN (RCPARK_STUFEN_PARALLEL=1) gleichzeitig (04.12.2026, Laufzeit-Messung Lauf A:
6,0 von 28 Threads, GPU 18 %; Lauf 1204f "PLANER: an, FLIESSBAND NICHT MOEGLICH (RCPARK_STUFEN_PARALLEL=1 ...)" + "VORZIEHEN: nicht moeglich").
Regel: eine Stufe, die laut Stufengraph der Parallelgruppen (stufen_parallel.GRAPH / graph_eintrag) in einer Gruppe laeuft, nimmt das Fliessband bzw. das
Vorziehen aus (sonst liefe sie doppelt); alle anderen duerfen nebenher/vorgezogen laufen. Eine Gruppe, die startet, waehrend Nebenprozesse laufen, wartet,
bis die Summe ins Budget passt (OOM 1129b darf nie wieder passieren). Synthetisch (Dummy-Tor aus test_fliessband, strace), < 15 s.
A Startzeile/Grund: beide Schalter an -> NICHT 'FLIESSBAND NICHT MOEGLICH', Zeile nennt die ausgenommenen Gruppenstufen.
B parallelgruppe(): aus dem Graphen (auch ein eingeschobener Test-Eintrag -> kein Name hart), Schalter aus -> None; Gruppe schon entschieden und Stufe lief
  dort NICHT (Rueckfall, z. B. 'tor' gemessen 5055+4439 > 6500) -> None (Fliessband darf); lief sie parallel -> bleibt ausgenommen.
C fliessband.starten: Gruppenmitglied -> nicht gestartet (Grund Parallelgruppe); Nicht-Mitglied -> nebenher trotz Schalter.
D BITGLEICH: Kurzkette (test_planer_schalter) mit beiden Schaltern gegen linear (lauf_bitgleich --inhalt + Stufenfolge) gleich, Tor lief nebenher.
E vorziehen: laden mit beiden Schaltern -> an; starten ueberspringt Gruppenmitglied (Grund Parallelgruppe).
F Budget: Gruppe startet neben laufendem Nebenprozess nur, wenn die Summe passt; sonst wartet sie (rote Probe: zu gross -> gewartet).
Aufruf: python3 -I tools/test_fliessband_parallel.py ; rc 0 = gruen."""
import os, sys, json, time, shutil, tempfile, threading

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import fliessband as FB
import stufen_parallel as SPa

FEHLER = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLT") + " " + text)
    if not ok: FEHLER.append(text)


BASIS = {k: v for k, v in os.environ.items() if not k.startswith("RCPARK_")}
BUCHUNG = dict(RCPARK_GPU_MB="6500", RCPARK_RAM_MB="64000", RCPARK_PARALLEL_BEDARF=json.dumps(dict(tor_x=[100, 3617], konvergenz=[100, 4439])))
BEIDE = dict(BASIS, RCPARK_STUFEN_PARALLEL="1", **BUCHUNG)


def main():
    # A Startzeile
    z = FB.planer_zeile(BEIDE); g = FB.grund_aus(BEIDE)
    pruef("NICHT MOEGLICH" not in z and g in (None, "strace fehlt (ohne Lesemenge keine Frische-Pruefung)"), f"beide Schalter: Fliessband moeglich ({z[:140]})")
    pruef("konvergenz" in z and "Parallelgruppe" in z, "Startzeile nennt die ausgenommenen Gruppenstufen")
    # B parallelgruppe aus dem Graphen
    pg = getattr(FB, "parallelgruppe", None)
    pruef(pg is not None, "fliessband.parallelgruppe() vorhanden")
    if pg:
        pruef(pg("konvergenz", BEIDE) == SPa.graph_eintrag("konvergenz")["gruppe"], "konvergenz -> Gruppe aus stufen_parallel.GRAPH")
        pruef(pg("endmodell_tor", BEIDE) is None, "endmodell_tor in keiner Gruppe -> darf aufs Fliessband")
        pruef(pg("mono_w03", BEIDE) == "mono", "mono_<wand> ueber graph_eintrag")
        SPa.GRAPH["xyz_testtor"] = dict(gruppe="testgruppe", liest="", schreibt="")
        try: pruef(pg("xyz_testtor", BEIDE) == "testgruppe", "eingeschobener Graph-Eintrag wirkt (kein Stufenname hart)")
        finally: SPa.GRAPH.pop("xyz_testtor", None)
        pruef(pg("konvergenz", dict(BASIS, **BUCHUNG)) is None, "Schalter RCPARK_STUFEN_PARALLEL aus -> keine Ausnahme")
        alt_e, alt_p = set(SPa._ENTSCHIEDEN), set(SPa._PARALLEL_STUFEN)
        try:
            SPa._ENTSCHIEDEN.add(SPa.graph_eintrag("konvergenz")["gruppe"])
            pruef(pg("konvergenz", BEIDE) is None, "Gruppe entschieden, Stufe lief dort NICHT (Rueckfall Budget) -> Fliessband darf sie nehmen")
            SPa._PARALLEL_STUFEN.add("konvergenz")
            pruef(pg("konvergenz", BEIDE) is not None, "Stufe lief in einer Gruppe -> bleibt ausgenommen")
        finally:
            SPa._ENTSCHIEDEN.clear(); SPa._ENTSCHIEDEN.update(alt_e); SPa._PARALLEL_STUFEN.clear(); SPa._PARALLEL_STUFEN.update(alt_p)
    import shutil as _sh
    if not _sh.which("strace"): print("strace fehlt - Teile C-F uebersprungen"); return 1 if FEHLER else 0
    import pfade, test_fliessband as TF, test_planer_schalter as TPS, lauf_bitgleich as LB
    basis = pfade.temp_ordner("test_fliessband_parallel_"); snaps = os.path.join(basis, "snaps"); os.makedirs(snaps); FB.ABDRUCK_WURZEL = os.path.join(basis, "abdruck")   # gelernte Lesemengen nur im Testordner
    FB._fluechtig = lambda: ("/proc", "/sys", "/dev", "/usr", "/lib", "/etc", "/run")
    FB.ordner = lambda name: tempfile.mkdtemp(prefix=f"snap_{name}_", dir=snaps)
    alt_env = dict(os.environ)
    try:
        os.environ.clear(); os.environ.update(BEIDE)
        # C starten: Mitglied nein, Nicht-Mitglied ja
        w = os.path.join(basis, "c"); F = TF.aufbau(w); B = dict(schritte=[]); log = os.path.join(w, "kette.log")
        sd = FB.ordner("konvergenz")
        r = FB.starten(B, "konvergenz", [sys.executable, "-c", "print(1)"], log, TF.lauf, TF.notiz, sd, env=BEIDE)
        nz = [e for e in B["schritte"] if e["stufe"] == "parallel_fliessband_konvergenz"]
        pruef(r is False and not FB._LAUFEND and nz and "Parallelgruppe" in nz[0].get("grund", ""), f"Gruppenmitglied konvergenz nicht aufs Fliessband ({nz and nz[0].get('grund')})")
        TF.ENV.clear(); TF.ENV.update(BEIDE)
        r = TF.start(w, F, B); pruef(r is True, "Nicht-Mitglied tor_x laeuft nebenher trotz RCPARK_STUFEN_PARALLEL=1")
        if r: FB.einsammeln(B, log, "tor_x", TF.notiz)
        # D BITGLEICH linear vs beide Schalter
        w = os.path.join(basis, "w")
        env_lin = dict(BASIS, RCPARK_PLANER="0", **BUCHUNG); os.environ.clear(); os.environ.update(env_lin)
        _, B_lin, g_lin = TPS.kurzkette(w, env_lin); p_lin = TPS.sichern(w, os.path.join(basis, "linear"), B_lin); shutil.rmtree(w)
        os.environ.clear(); os.environ.update(BEIDE)
        _, B_b, g_b = TPS.kurzkette(w, BEIDE); p_b = TPS.sichern(w, os.path.join(basis, "beide"), B_b); shutil.rmtree(w)
        pruef(not g_lin and g_b, f"linear ohne, beide Schalter MIT Fliessband (gestartet {g_b})")
        V = LB.ordner_vergleich(os.path.join(basis, "linear"), os.path.join(basis, "beide"), inhalt=True)
        pruef(not (V["nur_a"] or V["nur_b"] or V["anders"]) and V["gleich"] >= 4, f"BITGLEICH Ordner (lauf_bitgleich --inhalt): gleich {V['gleich']}, anders {V['anders']}")
        pruef(LB.bericht_vergleich(p_lin, p_b)["folge_gleich"], "BITGLEICH Stufenfolge + rc")
        # E vorziehen
        import vorziehen as VZ
        plan = os.path.join(basis, "plan.json")
        json.dump(dict(quelle="test", pakete=[dict(stufe="konvergenz", k=0, start_vor="vor#0", argv=["true"], wurzeln=[basis]),
                                              dict(stufe="xyz_ungemessen", k=0, start_vor="vor#0", argv=["true"], wurzeln=[basis])]), open(plan, "w"))
        zl = VZ.laden("test", [basis], env=BEIDE, pfad=plan)
        pruef(zl.startswith("VORZIEHEN: an"), f"vorziehen mit beiden Schaltern an ({zl[:100]})")
        B = dict(schritte=[]); VZ.starten(B, "vor#0", os.path.join(basis, "vz.log"), TF.lauf, TF.notiz, env=BEIDE)
        gz = {e["stufe"]: e.get("grund", "") for e in B["schritte"]}
        pruef("Parallelgruppe" in gz.get("parallel_vorziehen_konvergenz", "") and not FB._LAUFEND, f"vorziehen ueberspringt Gruppenmitglied ({gz.get('parallel_vorziehen_konvergenz')})")
        pruef("ungemessen" in gz.get("parallel_vorziehen_xyz_ungemessen", ""), "Nicht-Mitglied: normale Pruefung (hier Bedarf ungemessen)")
        VZ._PLAN.clear(); VZ._START.clear()
        # F Budget Gruppe neben Nebenprozess
        def fake(name, bedarf, s):
            P = FB.Paket(name); P.bedarf = bedarf; P.budget = (64000, 6500); P.faden = threading.Thread(target=time.sleep, args=(s,)); P.faden.start()
            FB._LAUFEND[name] = P; return P
        seen = {}
        def lauf_g(B_, name, cmd, log_, ok=(0,), timeout=None):
            seen[name] = FB.laeuft(); B_["schritte"].append(dict(stufe=name, rc=0, ok=True)); return 0, ""
        A = [dict(name="ga", cmd=["true"], ram_mb=100, gpu_mb=1500, liest=[], schreibt=["/x/a"]), dict(name="gb", cmd=["true"], ram_mb=100, gpu_mb=1500, liest=[], schreibt=["/x/b"])]
        lg = os.path.join(basis, "g.log")
        for grenze, soll_warten in ((3000, False), (3617, True)):
            seen.clear(); P = fake("neben", (100, grenze), 1.0)
            SPa.ausfuehren(dict(schritte=[]), "testgruppe", A, lg, lauf_g, TF.notiz, None, env=BEIDE)
            gewartet = not seen.get("ga")
            pruef(gewartet == soll_warten, f"Gruppe 2x1500 MiB neben Nebenprozess {grenze} MiB (Budget 6500): {'wartet' if soll_warten else 'startet daneben'} (gesehen {seen})")
            P.faden.join(); FB._LAUFEND.pop("neben", None)
        pruef("testgruppe" in SPa._ENTSCHIEDEN and {"ga", "gb"} <= SPa._PARALLEL_STUFEN, "ausfuehren merkt entschiedene Gruppe + parallel gelaufene Stufen")
    finally:
        os.environ.clear(); os.environ.update(alt_env); FB._LAUFEND.clear(); shutil.rmtree(basis, ignore_errors=True)
    print(f"test_fliessband_parallel: {len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
