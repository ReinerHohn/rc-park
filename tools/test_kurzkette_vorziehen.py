#!/usr/bin/env python3
"""test_kurzkette_vorziehen.py - KURZKETTE lief seriell (07.12.2026, kurz_20261207_181903: 44,4 min, Last 4/28 Threads, GPU 0 %, kein 'PLANER'/'VORZIEHEN'
im Kettenlog: gesamtkette lud Planer + Vorziehen nur 'if not TEILLAUF and not _TB' - im Teilbau nie). Synthetisch, < 20 s, ohne GPU.
DUMMY-KURZKETTE (Teilbau, eigener Ausgabeordner je Lauf): s1 (schreibt x.json) -> s2 (langsam, unabhaengig) -> s3 (liest x.json + a.txt, schreibt z.json).
Vorlauf = frueherer Kurzlauf (stufen_befehle.jsonl + Kettenbericht), Spur = voller Lauf in ANDEREM Pfadraum (stand.json repo/daten) - wie in echt.
GRUEN: (1) kurzkette.vorzieh_plan baut aus Vorlauf + Spur einen Plan 's3 vor s2' mit Pfaden des NEUEN Ausgabeordners (kein Stufenname im Code),
       (2) gesamtkette.vorziehen_laden laedt ihn im Teilbau (Overlay-Wurzel = Ausgabeordner, Arbeitsordner = <aus>/repo),
       (3) s3 laeuft neben s2 und wird uebernommen, Lauf kuerzer als linear, (4) Ordner BITGLEICH (lauf_bitgleich --inhalt) + Stufenfolge/rc gleich linear.
ROT-PROBEN: kein Vorlauf -> kein Plan (Zeile nennt den Grund); Vorlauf auf ANDEREM Stand -> nicht genommen; Plan-Stufe schreibt ausserhalb der Spur-Wurzeln
       -> nicht im Plan; Teilbau ohne RCPARK_VORZIEHEN_PLAN -> linear mit Grund.
rc 0 = gruen."""
import os, sys, json, time, shutil, tempfile

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
FEHLER = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLT") + " " + text)
    if not ok: FEHLER.append(text)


PY = sys.executable
S1 = "import sys,json; r=sys.argv[1]; json.dump({'a': open(r+'/a.txt').read()}, open(r+'/x.json','w'))"
S2 = "import sys,time,json; r=sys.argv[1]; time.sleep(1.5); json.dump({'y':1}, open(r+'/y.json','w'))"
S3 = "import sys,time,json; r=sys.argv[1]; time.sleep(1.2); x=json.load(open(r+'/x.json')); json.dump({'x': x, 'a': open(r+'/a.txt').read()}, open(r+'/z.json','w'))"
STUFEN = (("s1", S1), ("s2", S2), ("s3", S3))


def aus_anlegen(wurzel, name, stand):
    """Kurzlauf-Ausgabeordner wie kurzkette.lauf: <aus>/repo (Arbeitsordner), <aus>/daten (Bericht, stufen_befehle), plan.json mit Stand."""
    aus = os.path.join(wurzel, "test", name)
    if os.path.exists(aus): shutil.rmtree(aus)
    for d in ("repo", "daten"): os.makedirs(os.path.join(aus, d))
    open(os.path.join(aus, "repo", "a.txt"), "w").write("A")
    json.dump(dict(stand=stand), open(os.path.join(aus, "plan.json"), "w"))
    return aus


def kette(GK, aus, log, lade=True):
    """Dummy-Teilbau ueber gesamtkette.lauf (echter Code, Hauptfaden). -> (B, sekunden, Ladezeile)"""
    B = dict(schritte=[dict(stufe="LAUF_START", ok=True, zeit=time.strftime("%Y-%m-%d %H:%M:%S"))], _pfad=os.path.join(aus, "daten", "gesamtkette_bericht.json"))
    GK._TB.clear(); GK._TB.update(aus=aus, laufen={n for n, _ in STUFEN}, muster=[], gelaufen=[], seit_bau=False, gebaut=False)   # wie bauteil_schleife.plan_laden
    f = getattr(GK, "vorziehen_laden", None)
    zeile = f("test", os.path.join(aus, "daten")) if (f and lade) else "gesamtkette.vorziehen_laden FEHLT (alter Stand: Teilbau laedt keinen Plan)"
    if not f: GK._VZ._PLAN.clear(); GK._VZ._START.clear()
    R = os.path.join(aus, "repo"); t0 = time.time(); alt = os.getcwd(); os.chdir(R)
    try:
        for n, c in STUFEN: GK.lauf(B, n, [PY, "-c", c, R], log)
        GK._FB.beenden(B, GK.notiz, log)
    finally: os.chdir(alt); GK._TB.clear()
    json.dump({k: v for k, v in B.items() if k != "_pfad"}, open(B["_pfad"], "w"))
    return B, time.time() - t0, zeile


def main():
    import shutil as _sh
    if not (_sh.which("strace") and _sh.which("unshare")): print("strace/unshare fehlt - uebersprungen"); return 0
    import pfade, fliessband as FB, lauf_bitgleich as LB, kurzkette as K
    os.environ.update(RCPARK_GPU_MB="6500", RCPARK_RAM_MB="64000", RCPARK_PLATZ_TOR="test_ersetzt", RCPARK_SPEICHER_WIEDERHOL="0",
                      RCPARK_PARALLEL_BEDARF=json.dumps(dict(s1=[50, 0], s2=[50, 0], s3=[50, 0])))
    for k in ("RCPARK_STUFEN_SPUR", "RCPARK_STUFEN_PARALLEL", "RCPARK_PLANER", "RCPARK_FLIESSBAND", "RCPARK_VORZIEHEN", "RCPARK_JOB", "RCPARK_VORZIEHEN_PLAN"):
        os.environ.pop(k, None)
    import gesamtkette as GK
    basis = pfade.temp_ordner("test_kurz_vz_"); snaps = os.path.join(basis, "snaps"); os.makedirs(snaps)
    FB._fluechtig = lambda: ("/proc", "/sys", "/dev", "/usr", "/lib", "/etc", "/run", os.path.expanduser("~/.cache"))
    FB.ordner = lambda name: tempfile.mkdtemp(prefix=f"snap_{name}_", dir=snaps)
    wurzel = os.path.join(basis, "kurz"); log = os.path.join(basis, "kette.log")
    # STAND + SPUR des vollen Laufs (anderer Pfadraum)
    stand = os.path.join(basis, "stand"); voll = os.path.join(basis, "voll"); os.makedirs(stand); os.makedirs(os.path.join(voll, "daten"))
    json.dump(dict(repo=os.path.join(voll, "repo"), daten=os.path.join(voll, "daten")), open(os.path.join(stand, "stand.json"), "w"))
    vr = os.path.join(voll, "repo"); spur = os.path.join(voll, "daten", "stufen_spur.jsonl")
    with open(spur, "w") as f:
        for i, (n, ein, aus_) in enumerate((("s1", ["a.txt"], ["x.json"]), ("s2", [], ["y.json"]), ("s3", ["x.json", "a.txt"], ["z.json"]))):
            f.write(json.dumps(dict(stufe=n, start=1000.0 + i, sekunden=1, rc=0, eingaben=[os.path.join(vr, x) for x in ein], ausgaben=[os.path.join(vr, x) for x in aus_])) + "\n")
    try:
        pruef(callable(getattr(K, "vorzieh_plan", None)), "kurzkette.vorzieh_plan vorhanden (Plan fuer den Teilbau aus Vorlauf + Spur)")
        vp = getattr(K, "vorzieh_plan", None) or (lambda *a, **k: (None, "kurzkette.vorzieh_plan FEHLT"))
        # ROT-PROBE: kein Vorlauf -> kein Plan, Grund in der Zeile
        a0 = aus_anlegen(wurzel, "kurz_0_erster", stand)
        p0, z0 = vp("test", stand, a0, wurzel=wurzel, spur=spur, min_s=0)
        pruef(p0 is None and "Vorlauf" in z0, f"ohne Vorlauf kein Plan, Grund genannt: {z0}")
        # VORLAUF: linear (wie jede Kurzkette bisher), schreibt stufen_befehle.jsonl + Bericht
        os.environ["RCPARK_VORZIEHEN"] = "0"; kette(GK, a0, log); os.environ.pop("RCPARK_VORZIEHEN")
        # ROT-PROBE: Vorlauf auf anderem Stand zaehlt nicht
        a_x = aus_anlegen(wurzel, "kurz_9_neu", os.path.join(basis, "anderer_stand"))
        px, zx = vp("test", os.path.join(basis, "anderer_stand"), a_x, wurzel=wurzel, spur=spur, min_s=0)
        pruef(px is None, f"Vorlauf auf anderem Stand nicht genommen: {zx}")
        shutil.rmtree(a_x)
        # NEUER KURZLAUF: Plan aus dem Vorlauf
        a1 = aus_anlegen(wurzel, "kurz_1_linear", stand); a2 = aus_anlegen(wurzel, "kurz_2_plan", stand)
        p2, z2 = vp("test", stand, a2, wurzel=wurzel, spur=spur, min_s=0)
        print("    " + z2)
        P = json.load(open(p2)) if p2 else {}
        e3 = [e for e in P.get("pakete") or [] if e.get("stufe") == "s3"]
        pruef(bool(e3) and e3[0]["start_vor"] == "s2#0", f"Plan: s3 startet vor s2 ({e3})")
        pruef(bool(e3) and os.path.join(a2, "repo") in e3[0]["argv"] and not any(a0 in x for x in e3[0]["argv"]), "argv auf den NEUEN Ausgabeordner umgeschrieben")
        pruef(bool(e3) and e3[0]["wurzeln"] == [os.path.realpath(a2)], f"Overlay-Wurzel = Ausgabeordner ({e3[0]['wurzeln'] if e3 else '-'})")
        # ROT-PROBE: Spur-Wurzeln falsch (Stufe schreibt 'ausserhalb') -> Stufe nicht im Plan
        json.dump(dict(repo="/gibt/es/nicht", daten="/auch/nicht"), open(os.path.join(stand, "stand.json"), "w"))
        p_a, z_a = vp("test", stand, a2, wurzel=wurzel, spur=spur, min_s=0)
        pa = json.load(open(p_a)).get("pakete") if p_a else []
        pruef(not any(e.get("stufe") == "s3" for e in pa or []), f"Stufe mit Schreiben ausserhalb der Spur-Wurzeln nicht im Plan ({z_a})")
        json.dump(dict(repo=os.path.join(voll, "repo"), daten=os.path.join(voll, "daten")), open(os.path.join(stand, "stand.json"), "w"))
        p2, z2 = vp("test", stand, a2, wurzel=wurzel, spur=spur, min_s=0)
        # ROT-PROBE: Teilbau ohne Plan-Variable -> linear, Grund in der Zeile
        f = getattr(GK, "vorziehen_laden", None)
        GK._TB.update(aus=a1); zl = f("test", os.path.join(a1, "daten")) if f else "FEHLT"; GK._TB.clear()
        pruef(f is not None and "RCPARK_VORZIEHEN_PLAN" in zl, f"Teilbau ohne Plan: Zeile nennt den Grund ({zl})")
        # LINEAR vs PLAN
        os.environ["RCPARK_VORZIEHEN"] = "0"; B1, t1, _ = kette(GK, a1, log); os.environ.pop("RCPARK_VORZIEHEN")
        if p2: os.environ["RCPARK_VORZIEHEN_PLAN"] = p2
        B2, t2, zeile = kette(GK, a2, log); os.environ.pop("RCPARK_VORZIEHEN_PLAN", None)
        print("    " + zeile)
        pruef(zeile.startswith("VORZIEHEN: an"), f"gesamtkette laedt den Plan im Teilbau: {zeile}")
        nz = [e for e in B2["schritte"] if e["stufe"] in ("parallel_vorziehen_s3", "parallel_fliessband_vz:s3#0")]
        pruef(any(e.get("uebernommen") for e in nz), f"s3 neben s2 gerechnet und uebernommen (nicht seriell): {nz}")
        u3 = [e for e in nz if e.get("uebernommen")]
        pruef(bool(u3) and u3[0].get("andere_warteten_s") == 0 and u3[0].get("gespart_s") is not None,
              f"Notiz nennt Netto-Ersparnis (Wartezeiten anderer Stufen abgezogen): {u3[:1]}")
        pruef(t2 < t1 - 0.5, f"Dummy-Kurzkette kuerzer: linear {t1:.1f} s, mit Plan {t2:.1f} s")
        V = LB.ordner_vergleich(os.path.join(a1, "repo"), os.path.join(a2, "repo"), inhalt=True)
        pruef(not (V["nur_a"] or V["nur_b"] or V["anders"]) and V["gleich"] >= 4, f"Ausgabeordner BITGLEICH linear vs Plan: {V}")
        Bv = LB.bericht_vergleich(os.path.join(a1, "daten", "gesamtkette_bericht.json"), os.path.join(a2, "daten", "gesamtkette_bericht.json"))
        pruef(Bv["folge_gleich"], f"Stufenfolge + rc gleich: {Bv.get('erste_abweichung')}")
    finally:
        os.environ.pop("RCPARK_VORZIEHEN_PLAN", None); FB.ordner_weg(basis)
    print(f"test_kurzkette_vorziehen: {len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
