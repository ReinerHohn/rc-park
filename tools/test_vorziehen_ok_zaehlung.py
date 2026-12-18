#!/usr/bin/env python3
"""test_vorziehen_ok_zaehlung.py - zwei offene Hebel aus der P-O-Laufzeitmessung 16.12.2026 (Doku/projekt/pipeline/planer.md, Verlauf 16.12.):
(a) KETTENBLOCK bricht bei rc 3 ab: koerper_schleife endet regulaer mit rc 3 (seriell ok=(0, 3)), der Block-Faden verlangte rc 0 -> rund_umriss + rund_huelle
    ~130 s in allen 3 Kurzlaeufen (161602/150641/142148) linear nachgerechnet. Fix: Glied-ok aus stufen_befehle.jsonl (gesamtkette._befehl_merken schreibt ok)
    bzw. aus dem lauf()-Aufruf in gesamtkette.py; Schalter RCPARK_VORZIEHEN_BLOCK_OK=0 = alt (nur rc 0).
(b) GEMEINSAME eingabe_zaehlung.json: durchfahrt_innen vorgezogen und VERWORFEN, weil der Hauptfaden <audit>/eingabe_zaehlung.json(.sperre) waehrenddessen
    auch schrieb (150641/142148: 224-253 s + 178 s Warten). Fix: vorgezogene Stufe zaehlt in eine eigene JSON (RCPARK_EINGABE_ZAEHLUNG_NEBEN im Overlay-
    Ordner, jeder Eintrag merkt sein Ziel), beim Uebernehmen an der alten Stelle eingespielt. Schalter RCPARK_VORZIEHEN_EZ_EIGEN=0 = alt.
DUMMY-KURZKETTE (wie tools/test_vorziehen_block.py): s1 (a.txt -> x.json) -> s2 (langsam, zaehlt 's2', -> y.json) -> v (x.json -> v.json, zaehlt 'v')
-> m (y.json -> m.json: trennt v vom Block) -> b1 (x.json -> b.json, rc 3, ok=(0, 3)) -> b2 (b.json -> c.json) -> s4 (c.json + m.json + v.json -> z.json).
GRUEN: v und Block [b1, b2] laufen neben s2 und werden UEBERNOMMEN; Ausgabeordner gleich linear (ohne eingabe_zaehlung.json: zeit/pid), Zaehlung enthaelt
dieselben Stellen wie linear; Schalter alt -> v bzw. b2 verworfen (rote Probe). rc 0 = gruen. Synthetisch, < 60 s, ohne GPU."""
import os, sys, json, time, shutil, tempfile

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
FEHLER = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLT") + " " + text)
    if not ok: FEHLER.append(text)


PY = sys.executable
EZ_ = f"import sys; sys.path.insert(0, {T!r}); import eingabe_zaehlung as EZ; "
S1 = "import sys,json; r=sys.argv[1]; json.dump({'a': open(r+'/a.txt').read()}, open(r+'/x.json','w'))"
S2 = EZ_ + "import time,json; r=sys.argv[1]; time.sleep(3.5); EZ.lade(3, 3, 's2', audit=r+'/audit'); json.dump({'y':1}, open(r+'/y.json','w'))"
V = EZ_ + "import time,json; r=sys.argv[1]; time.sleep(1.2); EZ.lade(4, 4, 'v', audit=r+'/audit'); json.dump({'v': json.load(open(r+'/x.json'))}, open(r+'/v.json','w'))"
B1 = "import sys,time,json; r=sys.argv[1]; time.sleep(0.5); json.dump({'x': json.load(open(r+'/x.json'))}, open(r+'/b.json','w')); sys.exit(3)"
B2 = "import sys,time,json; r=sys.argv[1]; time.sleep(0.5); json.dump({'b': json.load(open(r+'/b.json'))}, open(r+'/c.json','w'))"
M = "import sys,json; r=sys.argv[1]; json.dump({'m': json.load(open(r+'/y.json'))}, open(r+'/m.json','w'))"
S4 = "import sys,json; r=sys.argv[1]; json.dump({k: json.load(open(r+'/'+k+'.json')) for k in ('c','m','v')}, open(r+'/z.json','w'))"
STUFEN = (("s1", S1, (0,)), ("s2", S2, (0,)), ("v", V, (0,)), ("m", M, (0,)), ("b1", B1, (0, 3)), ("b2", B2, (0,)), ("s4", S4, (0,)))
SPUR = (("s1", ["a.txt"], ["x.json"]), ("s2", [], ["y.json"]), ("v", ["x.json"], ["v.json"]), ("m", ["y.json"], ["m.json"]), ("b1", ["x.json"], ["b.json"]), ("b2", ["b.json"], ["c.json"]),
        ("s4", ["c.json", "m.json", "v.json"], ["z.json"]))


def aus_anlegen(wurzel, name, stand):
    aus = os.path.join(wurzel, "test", name)
    if os.path.exists(aus): shutil.rmtree(aus)
    for d in ("repo/audit", "daten"): os.makedirs(os.path.join(aus, d))
    open(os.path.join(aus, "repo", "a.txt"), "w").write("A")
    json.dump(dict(stand=stand), open(os.path.join(aus, "plan.json"), "w"))
    return aus


def kette(GK, aus, log):
    B = dict(schritte=[dict(stufe="LAUF_START", ok=True, zeit=time.strftime("%Y-%m-%d %H:%M:%S"))], _pfad=os.path.join(aus, "daten", "gesamtkette_bericht.json"))
    GK._TB.clear(); GK._TB.update(aus=aus, laufen={n for n, _, _ in STUFEN}, muster=[], gelaufen=[], seit_bau=False, gebaut=False)
    GK.vorziehen_laden("test", os.path.join(aus, "daten"))
    R = os.path.join(aus, "repo"); t0 = time.time(); alt = os.getcwd(); os.chdir(R)
    try:
        for n, c, ok in STUFEN: GK.lauf(B, n, [PY, "-c", c, R], log, ok=ok)
        GK._FB.beenden(B, GK.notiz, log)
    finally: os.chdir(alt); GK._TB.clear()
    json.dump({k: v for k, v in B.items() if k != "_pfad"}, open(B["_pfad"], "w"))
    return B, time.time() - t0


def notizen(B, name):
    return [e for e in B["schritte"] if e["stufe"] in (f"parallel_vorziehen_{name}", f"parallel_fliessband_vz:{name}#0")]


def stellen(aus):
    try: return sorted((json.load(open(os.path.join(aus, "repo", "audit", "eingabe_zaehlung.json"))).get("stellen") or {}))
    except (OSError, ValueError): return None


def main():
    if not (shutil.which("strace") and shutil.which("unshare")): print("strace/unshare fehlt - uebersprungen"); return 0
    import pfade, fliessband as FB, lauf_bitgleich as LB, kurzkette as K
    os.environ.update(RCPARK_GPU_MB="6500", RCPARK_RAM_MB="64000", RCPARK_PLATZ_TOR="test_ersetzt", RCPARK_SPEICHER_WIEDERHOL="0",
                      RCPARK_PARALLEL_BEDARF=json.dumps({n: [50, 0] for n, _, _ in STUFEN}))
    for k in ("RCPARK_STUFEN_SPUR", "RCPARK_STUFEN_PARALLEL", "RCPARK_PLANER", "RCPARK_FLIESSBAND", "RCPARK_VORZIEHEN", "RCPARK_JOB", "RCPARK_VORZIEHEN_PLAN",
              "RCPARK_VORZIEHEN_BLOCK", "RCPARK_VORZIEHEN_BLOCK_OK", "RCPARK_VORZIEHEN_EZ_EIGEN", "RCPARK_EINGABE_ZAEHLUNG", "RCPARK_EINGABE_ZAEHLUNG_NEBEN"):
        os.environ.pop(k, None)
    import gesamtkette as GK
    basis = pfade.temp_ordner("test_vz_okez_"); snaps = os.path.join(basis, "snaps"); os.makedirs(snaps)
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
        bf = [json.loads(z) for z in open(os.path.join(a0, "daten", "stufen_befehle.jsonl"))]
        pruef([e.get("ok") for e in bf if e["schluessel"] == "b1#0"] == [[0, 3]], f"stufen_befehle.jsonl merkt ok je Stufe: {[(e['schluessel'], e.get('ok')) for e in bf]}")
        import vorziehen as VZ
        oc = VZ.ok_aus_code()
        pruef(oc.get("bauplan_koerper_schleife") == [0, 3] and VZ._glied_ok(dict(stufe="bauplan_koerper_schleife")) == (0, 3) and VZ._glied_ok(dict(stufe="b2")) == (0,),
              f"Rueckfall ohne 'ok' im Plan: ok aus den lauf()-Aufrufen in gesamtkette.py (koerper_schleife {oc.get('bauplan_koerper_schleife')}, {len(oc)} Stufen)")
        a1 = aus_anlegen(wurzel, "kurz_1_linear", stand); a2 = aus_anlegen(wurzel, "kurz_2_neu", stand); a3 = aus_anlegen(wurzel, "kurz_3_alt", stand)
        p2, z2 = K.vorzieh_plan("test", stand, a2, wurzel=wurzel, spur=spur, min_s=0); print("    " + z2[:300])
        P = json.load(open(p2)) if p2 else {}
        pk = [(e["stufe"], e["start_vor"], [g["stufe"] for g in e.get("block") or []]) for e in P.get("pakete") or []]
        bl = [e for e in P.get("pakete") or [] if e.get("block")]
        pruef(any(s == "v" and v == "s2#0" for s, v, _ in pk) and bl and [g["stufe"] for g in bl[0]["block"]] == ["b1", "b2"], f"Plan: v einzeln und Block [b1, b2] vor s2 ({pk})")
        pruef(bool(bl) and bl[0]["block"][0].get("ok") == [0, 3], f"Plan: Glied b1 traegt ok [0, 3] ({[(g['stufe'], g.get('ok')) for g in bl[0]['block']] if bl else None})")
        os.environ["RCPARK_VORZIEHEN"] = "0"; B1, t1 = kette(GK, a1, log); os.environ.pop("RCPARK_VORZIEHEN")
        os.environ["RCPARK_VORZIEHEN_PLAN"] = p2 or ""; B2, t2 = kette(GK, a2, log)
        u = {n: [e for e in notizen(B2, n) if e.get("uebernommen")] for n in ("v", "b1", "b2")}
        pruef(bool(u["b1"]) and bool(u["b2"]), f"(a) Block mit rc 3 im ersten Glied: b1 und b2 uebernommen (b1 {notizen(B2, 'b1')} | b2 {notizen(B2, 'b2')})")
        pruef(bool(u["v"]), f"(b) v trotz Zaehlung des Hauptfadens uebernommen ({notizen(B2, 'v')})")
        pruef(stellen(a2) == stellen(a1) == ["s2", "v"], f"(b) Zaehlung wie linear: linear {stellen(a1)}, vorgezogen {stellen(a2)}")
        z_ = json.load(open(os.path.join(a2, "repo", "audit", "eingabe_zaehlung.json")))["stellen"].get("v") or {}
        pruef("ziel" not in z_ and z_.get("erwartet") == 4, f"(b) eingespielte Stelle ohne Hilfsfeld 'ziel', Werte der Stufe ({z_})")
        V_ = LB.ordner_vergleich(os.path.join(a1, "repo"), os.path.join(a2, "repo"), inhalt=True)
        anders = [x for x in V_["nur_a"] + V_["nur_b"] + V_["anders"] if "eingabe_zaehlung" not in x]
        pruef(not anders and V_["gleich"] >= 8, f"Ausgabeordner gleich linear (ausser Zaehlung: zeit/pid): {V_}")
        Bv = LB.bericht_vergleich(os.path.join(a1, "daten", "gesamtkette_bericht.json"), os.path.join(a2, "daten", "gesamtkette_bericht.json"))
        pruef(Bv["folge_gleich"], f"Stufenfolge + rc gleich: {Bv.get('erste_abweichung')}")
        pruef(t2 < t1 - 0.8, f"Dummy-Kurzkette kuerzer: linear {t1:.1f} s, vorgezogen {t2:.1f} s")
        # ROTE PROBE: Schalter alt -> b2 und v verworfen, Ergebnis trotzdem gleich linear
        os.environ.update(RCPARK_VORZIEHEN_BLOCK_OK="0", RCPARK_VORZIEHEN_EZ_EIGEN="0")
        p3, _ = K.vorzieh_plan("test", stand, a3, wurzel=wurzel, spur=spur, min_s=0); os.environ["RCPARK_VORZIEHEN_PLAN"] = p3 or ""
        B3, _ = kette(GK, a3, log)
        v2 = [e for e in notizen(B3, "b2") if e.get("verworfen")]; vv = [e for e in notizen(B3, "v") if e.get("verworfen")]
        pruef(bool(v2) and "Vorglied" in str(v2[0].get("grund")), f"Schalter RCPARK_VORZIEHEN_BLOCK_OK=0: b2 verworfen wie bisher ({v2[:1]})")
        pruef(bool(vv) and "eingabe_zaehlung" in str(vv[0].get("grund")), f"Schalter RCPARK_VORZIEHEN_EZ_EIGEN=0: v verworfen wie bisher ({vv[:1]})")
        pruef(stellen(a3) == ["s2", "v"], f"alt: Zaehlung trotzdem vollstaendig {stellen(a3)}")
        pruef(not os.listdir(snaps), f"keine Overlay-Reste: {os.listdir(snaps)}")
    finally:
        for k in ("RCPARK_VORZIEHEN_PLAN", "RCPARK_VORZIEHEN_BLOCK_OK", "RCPARK_VORZIEHEN_EZ_EIGEN"): os.environ.pop(k, None)
        FB.ordner_weg(basis)
    print(f"test_vorziehen_ok_zaehlung: {len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
