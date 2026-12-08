#!/usr/bin/env python3
"""test_vorziehen_block.py - KETTENBLOCK im Vorziehen (08.12.2026, Echtlauf kurz_20261207_211625: Graph-Schranke 34,4 min, Vorziehen-Plan nur 40,5 von
42,8 min, echt netto 98 s; Kurzlauf kurz_20261208_105634: linear 22,9, Schranke 17,4, Einzel-Vorziehen 22,1, mit Block 19,8 min (Simulation)).
Ursache: eine Stufe, deren Abhaengigkeit direkt vor ihr liegt, war einzeln nie vorziehbar ('keine Vorziehung moeglich') - ganze Seitenaeste blieben seriell.
DUMMY-KURZKETTE: s1 (a.txt -> x.json) -> s2 (langsam, unabhaengig, -> y.json) -> b1 (x.json -> b.json) -> b2 (b.json -> c.json, ueberschreibt b.json)
-> s4 (c.json + y.json -> z.json). b2 haengt direkt an b1: einzeln nicht vorziehbar, als Block [b1, b2] vor s2.
GRUEN: (1) Plan: Block [b1, b2] startet vor s2; mit RCPARK_VORZIEHEN_BLOCK=0 kein Block, (2) Block laeuft neben s2, beide Glieder an ihrer Stelle
uebernommen (b2 las b.json aus der Schicht von b1; b.json danach real = Schicht von b1 -> kein 'veraltet'), Lauf kuerzer als linear,
(3) Ausgabeordner BITGLEICH (lauf_bitgleich --inhalt) + Stufenfolge/rc gleich linear.
ROT-PROBE: s2 schreibt a.txt neu (b1 liest a.txt) -> b1 VERWORFEN, b2 deshalb auch VERWORFEN (las Ausgaben von b1), beide linear -> trotzdem BITGLEICH.
rc 0 = gruen. Synthetisch, < 30 s, ohne GPU."""
import os, sys, json, time, shutil, tempfile

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
FEHLER = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLT") + " " + text)
    if not ok: FEHLER.append(text)


PY = sys.executable
S1 = "import sys,json; r=sys.argv[1]; json.dump({'a': open(r+'/a.txt').read()}, open(r+'/x.json','w'))"
S2 = ("import sys,os,time,json; r=sys.argv[1]; time.sleep(2.0); json.dump({'y':1}, open(r+'/y.json','w'))\n"
      "if os.path.exists(r+'/s2_touch'): open(r+'/a.txt','w').write('A')")
B1 = "import sys,time,json; r=sys.argv[1]; time.sleep(0.7); x=json.load(open(r+'/x.json')); json.dump({'x': x, 'a': open(r+'/a.txt').read()}, open(r+'/b.json','w'))"
B2 = ("import sys,time,json; r=sys.argv[1]; time.sleep(0.7); b=json.load(open(r+'/b.json')); json.dump({'b': b}, open(r+'/c.json','w')); "
      "b['n']=2; json.dump(b, open(r+'/b.json','w'))")
S4 = "import sys,json; r=sys.argv[1]; json.dump({'c': json.load(open(r+'/c.json')), 'y': json.load(open(r+'/y.json'))}, open(r+'/z.json','w'))"
STUFEN = (("s1", S1), ("s2", S2), ("b1", B1), ("b2", B2), ("s4", S4))
SPUR = (("s1", ["a.txt"], ["x.json"]), ("s2", [], ["y.json"]), ("b1", ["x.json", "a.txt"], ["b.json"]), ("b2", ["b.json"], ["c.json", "b.json"]),
        ("s4", ["c.json", "y.json"], ["z.json"]))


def aus_anlegen(wurzel, name, stand, touch=False):
    aus = os.path.join(wurzel, "test", name)
    if os.path.exists(aus): shutil.rmtree(aus)
    for d in ("repo", "daten"): os.makedirs(os.path.join(aus, d))
    open(os.path.join(aus, "repo", "a.txt"), "w").write("A")
    if touch: open(os.path.join(aus, "repo", "s2_touch"), "w").write("1")
    json.dump(dict(stand=stand), open(os.path.join(aus, "plan.json"), "w"))
    return aus


def kette(GK, aus, log):
    B = dict(schritte=[dict(stufe="LAUF_START", ok=True, zeit=time.strftime("%Y-%m-%d %H:%M:%S"))], _pfad=os.path.join(aus, "daten", "gesamtkette_bericht.json"))
    GK._TB.clear(); GK._TB.update(aus=aus, laufen={n for n, _ in STUFEN}, muster=[], gelaufen=[], seit_bau=False, gebaut=False)
    zeile = GK.vorziehen_laden("test", os.path.join(aus, "daten"))
    R = os.path.join(aus, "repo"); t0 = time.time(); alt = os.getcwd(); os.chdir(R)
    try:
        for n, c in STUFEN: GK.lauf(B, n, [PY, "-c", c, R], log)
        GK._FB.beenden(B, GK.notiz, log)
    finally: os.chdir(alt); GK._TB.clear()
    json.dump({k: v for k, v in B.items() if k != "_pfad"}, open(B["_pfad"], "w"))
    return B, time.time() - t0, zeile


def notizen(B, name):
    return [e for e in B["schritte"] if e["stufe"] in (f"parallel_vorziehen_{name}", f"parallel_fliessband_vz:{name}#0")]


def main():
    if not (shutil.which("strace") and shutil.which("unshare")): print("strace/unshare fehlt - uebersprungen"); return 0
    import pfade, fliessband as FB, lauf_bitgleich as LB, kurzkette as K
    os.environ.update(RCPARK_GPU_MB="6500", RCPARK_RAM_MB="64000", RCPARK_PLATZ_TOR="test_ersetzt", RCPARK_SPEICHER_WIEDERHOL="0",
                      RCPARK_PARALLEL_BEDARF=json.dumps({n: [50, 0] for n, _ in STUFEN}))
    for k in ("RCPARK_STUFEN_SPUR", "RCPARK_STUFEN_PARALLEL", "RCPARK_PLANER", "RCPARK_FLIESSBAND", "RCPARK_VORZIEHEN", "RCPARK_JOB", "RCPARK_VORZIEHEN_PLAN",
              "RCPARK_VORZIEHEN_BLOCK"):
        os.environ.pop(k, None)
    import gesamtkette as GK
    basis = pfade.temp_ordner("test_vz_block_"); snaps = os.path.join(basis, "snaps"); os.makedirs(snaps)
    FB._fluechtig = lambda: ("/proc", "/sys", "/dev", "/usr", "/lib", "/etc", "/run", os.path.expanduser("~/.cache"))
    FB.ordner = lambda name: tempfile.mkdtemp(prefix=f"snap_{name}_", dir=snaps)
    wurzel = os.path.join(basis, "kurz"); log = os.path.join(basis, "kette.log")
    stand = os.path.join(basis, "stand"); voll = os.path.join(basis, "voll"); os.makedirs(stand); os.makedirs(os.path.join(voll, "daten"))
    json.dump(dict(repo=os.path.join(voll, "repo"), daten=os.path.join(voll, "daten")), open(os.path.join(stand, "stand.json"), "w"))
    vr = os.path.join(voll, "repo"); spur = os.path.join(voll, "daten", "stufen_spur.jsonl")
    with open(spur, "w") as f:
        for i, (n, ein, aus_) in enumerate(SPUR):
            f.write(json.dumps(dict(stufe=n, start=1000.0 + i, sekunden=1, rc=0, eingaben=[os.path.join(vr, x) for x in ein], ausgaben=[os.path.join(vr, x) for x in aus_])) + "\n")
    try:
        a0 = aus_anlegen(wurzel, "kurz_0_vorlauf", stand)
        os.environ["RCPARK_VORZIEHEN"] = "0"; kette(GK, a0, log); os.environ.pop("RCPARK_VORZIEHEN")
        a1 = aus_anlegen(wurzel, "kurz_1_linear", stand); a2 = aus_anlegen(wurzel, "kurz_2_block", stand)
        # ROT-PROBE Plan: Schalter aus -> kein Block
        os.environ["RCPARK_VORZIEHEN_BLOCK"] = "0"; p_0, z_0 = K.vorzieh_plan("test", stand, a2, wurzel=wurzel, spur=spur, min_s=0); os.environ.pop("RCPARK_VORZIEHEN_BLOCK")
        P0 = json.load(open(p_0)) if p_0 else {}
        pruef(not any(e.get("block") for e in P0.get("pakete") or []), f"RCPARK_VORZIEHEN_BLOCK=0: kein Block im Plan ({z_0[:200]})")
        p2, z2 = K.vorzieh_plan("test", stand, a2, wurzel=wurzel, spur=spur, min_s=0); print("    " + z2[:300])
        P = json.load(open(p2)) if p2 else {}
        bl = [e for e in P.get("pakete") or [] if e.get("block")]
        pruef(bool(bl) and [g["stufe"] for g in bl[0]["block"]] == ["b1", "b2"] and bl[0]["start_vor"] == "s2#0",
              f"Plan: Block [b1, b2] startet vor s2 ({[(e['stufe'], e['start_vor'], [g['stufe'] for g in e.get('block') or []]) for e in P.get('pakete') or []]})")
        pruef(bool(bl) and all(os.path.join(a2, "repo") in g["argv"] for g in bl[0]["block"]), "argv aller Glieder auf den neuen Ausgabeordner umgeschrieben")
        # LINEAR vs BLOCK
        os.environ["RCPARK_VORZIEHEN"] = "0"; B1, t1, _ = kette(GK, a1, log); os.environ.pop("RCPARK_VORZIEHEN")
        os.environ["RCPARK_VORZIEHEN_PLAN"] = p2 or ""
        B2, t2, zeile = kette(GK, a2, log); os.environ.pop("RCPARK_VORZIEHEN_PLAN", None)
        u = {n: [e for e in notizen(B2, n) if e.get("uebernommen")] for n in ("b1", "b2")}
        pruef(bool(u["b1"]) and bool(u["b2"]), f"beide Glieder uebernommen: b1 {notizen(B2, 'b1')} | b2 {notizen(B2, 'b2')}")
        pruef(t2 < t1 - 0.8, f"Dummy-Kurzkette kuerzer: linear {t1:.1f} s, mit Block {t2:.1f} s")
        V = LB.ordner_vergleich(os.path.join(a1, "repo"), os.path.join(a2, "repo"), inhalt=True)
        pruef(not (V["nur_a"] or V["nur_b"] or V["anders"]) and V["gleich"] >= 6, f"Ausgabeordner BITGLEICH linear vs Block: {V}")
        Bv = LB.bericht_vergleich(os.path.join(a1, "daten", "gesamtkette_bericht.json"), os.path.join(a2, "daten", "gesamtkette_bericht.json"))
        pruef(Bv["folge_gleich"], f"Stufenfolge + rc gleich: {Bv.get('erste_abweichung')}")
        # ROT-PROBE Laufzeit: s2 schreibt a.txt neu -> b1 verworfen -> b2 verworfen -> linear, BITGLEICH
        a3 = aus_anlegen(wurzel, "kurz_3_linear_touch", stand, touch=True); a4 = aus_anlegen(wurzel, "kurz_4_block_touch", stand, touch=True)
        p4, _ = K.vorzieh_plan("test", stand, a4, wurzel=wurzel, spur=spur, min_s=0)
        os.environ["RCPARK_VORZIEHEN"] = "0"; kette(GK, a3, log); os.environ.pop("RCPARK_VORZIEHEN")
        os.environ["RCPARK_VORZIEHEN_PLAN"] = p4 or ""; B4, _, _ = kette(GK, a4, log); os.environ.pop("RCPARK_VORZIEHEN_PLAN", None)
        v1 = [e for e in notizen(B4, "b1") if e.get("verworfen")]; v2 = [e for e in notizen(B4, "b2") if e.get("verworfen")]
        pruef(bool(v1) and "a.txt" in str(v1[0].get("grund")), f"b1 verworfen (a.txt nach dem Start geaendert): {v1[:1]}")
        pruef(bool(v2) and "Vorglied" in str(v2[0].get("grund")), f"b2 verworfen, weil Vorglied verworfen: {v2[:1]}")
        V4 = LB.ordner_vergleich(os.path.join(a3, "repo"), os.path.join(a4, "repo"), inhalt=True)
        pruef(not (V4["nur_a"] or V4["nur_b"] or V4["anders"]), f"nach Verwerfen trotzdem BITGLEICH: {V4}")
        rest = [d for d in os.listdir(snaps)]
        pruef(not rest, f"keine Overlay-Reste: {rest}")
    finally:
        os.environ.pop("RCPARK_VORZIEHEN_PLAN", None); FB.ordner_weg(basis)
    print(f"test_vorziehen_block: {len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
