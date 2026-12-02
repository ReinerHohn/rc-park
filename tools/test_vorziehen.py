#!/usr/bin/env python3
"""test_vorziehen.py - tools/vorziehen.py (01.12.2026): Ablaufplaner AUSFUEHRUNG ausser der Reihe (Overlay-Namensraum) ueber gesamtkette.lauf. Synthetisch, < 20 s.
KURZKETTE s1 (schreibt x.json) -> s2 (langsam, unabhaengig) -> s3 (liest x.json + a.txt, schreibt z.json, haengt an log.jsonl an, loescht alt.tmp, legt Ordner an).
Plan: s3 startet VOR s2. BITGLEICH: Ordner (lauf_bitgleich --inhalt) und Stufenfolge+rc gleich linear (RCPARK_VORZIEHEN=0), Plan-Lauf kuerzer.
ROTE PROBEN (alle muessen VERWERFEN und trotzdem bitgleich zum jeweiligen linearen Lauf enden):
  R1 s2 aendert x.json (Eingabe von s3) -> verworfen ("nach dem Start geaendert")
  R2 Befehl an der Stelle anders als im Plan -> verworfen
  R3 s2 schreibt auch z.json (Ausgabe von s3) -> verworfen ("auch real geaendert")
  R4 Kette endet vor der Stelle -> verworfen, echte Dateien unberuehrt
  R5 vor dem Uebernehmen sieht die Kette NICHTS von s3 (Overlay haelt die Schreibzugriffe zurueck)
rc 0 = gruen."""
import os, sys, json, time, shutil, tempfile

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
FEHLER = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLT") + " " + text)
    if not ok: FEHLER.append(text)


PY = sys.executable
S1 = "import sys,json; r=sys.argv[1]; json.dump({'a': open(r+'/a.txt').read()}, open(r+'/x.json','w'))"
S2 = "import sys,time,json; r=sys.argv[1]; m=sys.argv[2]; time.sleep(1.2); json.dump({'y':1}, open(r+'/y.json','w'))\n" \
     "if m=='x': open(r+'/x.json','w').write('{\"a\": \"anders\"}')\n" \
     "if m=='z': open(r+'/z.json','w').write('{\"s2\": 1}')"
S3 = "import sys,os,time,json; r=sys.argv[1]; time.sleep(1.0); x=json.load(open(r+'/x.json')); a=open(r+'/a.txt').read()\n" \
     "json.dump({'x': x, 'a': a}, open(r+'/z.json','w'))\n" \
     "open(r+'/log.jsonl','a').write(json.dumps({'z': 1})+'\\n'); os.remove(r+'/alt.tmp'); os.makedirs(r+'/neu/tief', exist_ok=True)\n" \
     "open(r+'/neu/tief/d.txt','w').write('d'); print('S3 fertig', x)"


def aufbau(R):
    if os.path.exists(R): shutil.rmtree(R)
    os.makedirs(R); open(os.path.join(R, "a.txt"), "w").write("A"); open(os.path.join(R, "log.jsonl"), "w").write('{"alt": 1}\n'); open(os.path.join(R, "alt.tmp"), "w").write("weg")


def kette(GK, VZ, R, log, plan, modus="", s3_arg="", bis=3):
    """Kurzkette ueber gesamtkette.lauf (echter Code). -> (B, sekunden)"""
    B = dict(schritte=[dict(stufe="LAUF_START", ok=True)], _pfad=os.path.join(os.path.dirname(log), "bericht.json"))
    VZ.laden("test", [R], pfad=plan)
    t0 = time.time()
    GK.lauf(B, "s1", [PY, "-c", S1, R], log)
    GK.lauf(B, "s2", [PY, "-c", S2, R, modus or "-"], log)
    if bis >= 3: GK.lauf(B, "s3", [PY, "-c", S3, R] + ([s3_arg] if s3_arg else []), log)
    GK._FB.beenden(B, GK.notiz, log)
    return B, time.time() - t0


def main():
    import shutil as _sh
    if not (_sh.which("strace") and _sh.which("unshare")): print("strace/unshare fehlt - uebersprungen"); return 0
    import pfade, fliessband as FB, vorziehen as VZ, lauf_bitgleich as LB
    os.environ.update(RCPARK_GPU_MB="6500", RCPARK_RAM_MB="64000", RCPARK_PLATZ_TOR="test_ersetzt", RCPARK_SPEICHER_WIEDERHOL="0",
                      RCPARK_PARALLEL_BEDARF=json.dumps(dict(s1=[50, 0], s2=[50, 0], s3=[50, 0])))
    for k in ("RCPARK_STUFEN_SPUR", "RCPARK_STUFEN_PARALLEL", "RCPARK_PLANER", "RCPARK_FLIESSBAND", "RCPARK_VORZIEHEN", "RCPARK_JOB"): os.environ.pop(k, None)
    import gesamtkette as GK
    basis = pfade.temp_ordner("test_vorziehen_"); snaps = os.path.join(basis, "snaps"); os.makedirs(snaps)
    FB._fluechtig = lambda: ("/proc", "/sys", "/dev", "/usr", "/lib", "/etc", "/run", os.path.expanduser("~/.cache"))
    FB.ordner = lambda name: tempfile.mkdtemp(prefix=f"snap_{name}_", dir=snaps)
    R = os.path.join(basis, "R"); log = os.path.join(basis, "kette.log")
    plan = os.path.join(basis, "plan.json")
    json.dump(dict(quelle="test", pakete=[dict(stufe="s3", k=0, start_vor="s2#0", argv=[PY, "-c", S3, R], wurzeln=[os.path.realpath(R)])]), open(plan, "w"))

    def lauf_paar(name, modus="", s3_arg="", bis=3):
        aufbau(R); os.environ["RCPARK_VORZIEHEN"] = "0"; B1, t1 = kette(GK, VZ, R, log, plan, modus, s3_arg, bis)
        a = os.path.join(basis, name + "_linear"); shutil.copytree(R, a); json.dump(B1, open(a + ".json", "w"))
        aufbau(R); os.environ.pop("RCPARK_VORZIEHEN"); B2, t2 = kette(GK, VZ, R, log, plan, modus, s3_arg, bis)
        b = os.path.join(basis, name + "_plan"); shutil.copytree(R, b); json.dump(B2, open(b + ".json", "w"))
        V = LB.ordner_vergleich(a, b, inhalt=True); Bv = LB.bericht_vergleich(a + ".json", b + ".json")
        nz = [e for e in B2["schritte"] if e["stufe"] == "parallel_vorziehen_s3" or e["stufe"] == "parallel_fliessband_vz:s3#0"]
        return V, Bv, nz, t1, t2, B2

    try:
        pruef(VZ.an() is True, "Vorziehen ohne Variable AN (Standard)")
        pruef(VZ.an(dict(RCPARK_VORZIEHEN="0")) is False and VZ.an(dict(RCPARK_PLANER="0")) is False, "RCPARK_VORZIEHEN=0 / RCPARK_PLANER=0 -> aus")
        # GRUEN: bitgleich + schneller
        V, Bv, nz, t1, t2, B2 = lauf_paar("gruen")
        ueb = [e for e in nz if e.get("uebernommen")]
        pruef(bool(ueb), f"s3 vorgezogen und uebernommen ({nz})")
        pruef(not (V["nur_a"] or V["nur_b"] or V["anders"]) and V["gleich"] >= 6, f"Ordner BITGLEICH linear vs Plan: {V}")
        pruef(Bv["folge_gleich"], f"Stufenfolge + rc gleich: {Bv}")
        pruef(not os.path.exists(os.path.join(basis, "gruen_plan", "alt.tmp")) and open(os.path.join(basis, "gruen_plan", "log.jsonl")).read().count("\n") == 2,
              "Loeschung (Whiteout) uebernommen, Anhaengen (Lesen-vor-Schreiben) fortgesetzt")
        pruef(t2 < t1 - 0.5, f"Plan schneller: linear {t1:.1f} s, Plan {t2:.1f} s")
        # R5: waehrend s2 sieht die Kette nichts von s3
        aufbau(R); VZ.laden("test", [R], pfad=plan); B = dict(schritte=[dict(stufe="LAUF_START", ok=True)], _pfad=os.path.join(basis, "b5.json"))
        GK.lauf(B, "s1", [PY, "-c", S1, R], log); GK.lauf(B, "s2", [PY, "-c", S2, R, "-"], log)
        pruef(not os.path.exists(os.path.join(R, "z.json")) and os.path.exists(os.path.join(R, "alt.tmp")), "R5 vor der alten Stelle: z.json fehlt, alt.tmp noch da (Overlay haelt zurueck)")
        GK._FB.beenden(B, GK.notiz, log)
        pruef(not os.path.exists(os.path.join(R, "z.json")), "R4 Kette endet vor der Stelle -> verworfen, nichts uebernommen")
        # R1 / R2 / R3
        for nm, modus, s3a, wort in (("r1", "x", "", "nach dem Start geaendert"), ("r2", "", "--anders", "Befehl an der Stelle anders"), ("r3", "z", "", "auch real geaendert")):
            V, Bv, nz, t1, t2, _ = lauf_paar(nm, modus, s3a)
            vw = [e for e in nz if e.get("verworfen")]
            pruef(vw and wort in vw[0].get("grund", ""), f"{nm.upper()} verworfen ({(vw[0].get('grund') if vw else nz)!s:.140})")
            pruef(not (V["nur_a"] or V["nur_b"] or V["anders"]) and Bv["folge_gleich"], f"{nm.upper()} trotzdem bitgleich zum linearen Lauf: {V} {Bv['erste_abweichung']}")
    finally:
        FB.ordner_weg(basis)
    print(f"test_vorziehen: {len(FEHLER)} Fehler")
    # R6 (01.12.2026, Kette 1201d starb mit TypeError): unterschiedliche RCPARK_-Umgebung muss als Text gemeldet werden, nicht abstuerzen
    import vorziehen as _V
    try: t = _V.env_unterschied({"RCPARK_A": "1", "RCPARK_B": "2"}, {"RCPARK_A": "1", "RCPARK_B": "3"})
    except Exception as e: t = f"AUSNAHME {e!r}"
    pruef(isinstance(t, str) and "RCPARK_B=2" in t and "RCPARK_B=3" in t and "RCPARK_A" not in t, "R6 env_unterschied liefert Text: " + str(t))
    # R7 (02.12.2026): reine Ausgabestufe malplan wird im Standard NICHT vorgezogen, mit RCPARK_MIT_AUSGABE=1 schon
    import tempfile as _tf
    with _tf.TemporaryDirectory() as _d:
        _p = os.path.join(_d, "plan.json"); json.dump(dict(quelle="t", pakete=[dict(stufe="malplan", k=0, start_vor="bauen#0"), dict(stufe="bestand_tor", k=0, start_vor="bauen#0")]), open(_p, "w"))
        _V.laden("t", [_d], env={"RCPARK_VORZIEHEN": "1"}, pfad=_p); _aus = sorted(_V._PLAN)
        _V.laden("t", [_d], env={"RCPARK_VORZIEHEN": "1", "RCPARK_MIT_AUSGABE": "1"}, pfad=_p); _mit = sorted(_V._PLAN)
    pruef("malplan#0" not in _aus and "bestand_tor#0" in _aus and "malplan#0" in _mit, f"R7 malplan nur mit RCPARK_MIT_AUSGABE=1 im Plan: aus {_aus} mit {_mit}")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
