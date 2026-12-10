#!/usr/bin/env python3
"""test_kurzkette_ableiten.py - Kurzkette leitet ihre Stufenliste SELBST ab (07.12.2026, Befund TOR124 / Kurzkette kurz_20261207_152114 auf int-integration-1207e:
rc 0 GRUEN, obwohl bauplan_vordach_profil nicht neu lief - bauplan_vorbauten schrieb vorbauten_auto.json neu (z_anschluss 20,25), vordach_profil.json blieb 17,03
aus dem Stand, STL-Vordach flach). Klasse: nachgelagerte LESER einer neu gerechneten Stufe blieben still eingefroren; Stufenliste von Hand.
  1. synthetischer Stand: Werkzeug von A geaendert, keine Hand-Liste -> A (Werkzeug geaendert), B (liest a.json von A), D (liest b.json von B, transitiv) laufen;
     unabhaengige C bleibt draussen; nicht teilbarer Leser (Gruppe fassaden) -> NICHT geprueft (laut).
  2. Hand-Liste nur A, Code unveraendert -> B und D werden ERGAENZT, C nicht; Hand-Liste bleibt drin.
  3. CLI 'ableiten' (Trockenlauf) druckt 'KURZKETTE ERGAENZT: bauplan_b (liest .../a.json von bauplan_a)' und startet nichts.
  4. lauf() nutzt die Ableitung (Quelltext), Teilbau ohne lesend bleibt wie bisher (TOR103-Test unberuehrt).
  5. echter Fall (wenn Stand + Spur auf dem Rechner): Liste aus kurz-int1207e.log -> bauplan_vordach_profil ERGAENZT, Ableitung < 10 s.
< 5 s synthetisch, rechnet nichts."""
import os, sys, json, time, shutil, subprocess, contextlib, io
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from pfade import temp_ordner
import bauteil_schleife as BS

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


GK = '''
def main():
    if dran("fassaden"):
        lauf(B, "fassaden_kette", [PY, "-I", "tools/fass_werk.py", ZR], log)
    if dran("bauplan"):
        lauf(B, "bauplan_a", [PY, "-I", "tools/a_werk.py", ZR], log)
        lauf(B, "bauplan_b", [PY, "-I", "tools/b_werk.py", ZR], log)
        lauf(B, "bauplan_c", [PY, "-I", "tools/c_werk.py", ZR], log)
        lauf(B, "bauplan_d", [PY, "-I", "tools/d_werk.py", ZR], log)
        bauen(B, "bauen_mit_bauplan", z, log)
        lauf(B, "bauplan_hoehen", [PY, "-I", "tools/hoehen_werk.py", ZR], log)
    if dran("fassaden"):
        lauf(B, "fassaden_spaet", [PY, "-I", "tools/spaet_werk.py", ZR], log)
'''
STUFEN = [("fassaden_kette", "fassaden", "fass_werk.py"), ("bauplan_a", "bauplan", "a_werk.py"), ("bauplan_b", "bauplan", "b_werk.py"),
          ("bauplan_c", "bauplan", "c_werk.py"), ("bauplan_d", "bauplan", "d_werk.py"), ("bauen_mit_bauplan", "bauplan", "bauen_abnehmen.sh"),
          ("bauplan_hoehen", "bauplan", "hoehen_werk.py"),
          ("fassaden_spaet", "fassaden", "spaet_werk.py")]


def stand_bauen(td, ziel="kk_probe"):
    code = os.path.join(td, "code"); os.makedirs(code)
    open(os.path.join(code, "gesamtkette.py"), "w").write(GK)
    for _, _, w in STUFEN:
        open(os.path.join(code, w), "w").write(f"# {w}\nprint(1)\n")
    sd = os.path.join(td, "stand_x"); R = os.path.join(sd, "repo"); Z = os.path.join(R, "modelle", ziel); D = os.path.join(sd, "daten")
    os.makedirs(os.path.join(Z, "audit")); os.makedirs(os.path.join(R, "modelle", "stl")); os.makedirs(os.path.join(D, "fassade"))
    json.dump(dict(stl=f"modelle/stl/{ziel}_1-87.stl"), open(os.path.join(Z, "objekt.json"), "w"))
    open(os.path.join(R, "modelle", "stl", f"{ziel}_1-87.stl"), "w").write("solid x\nendsolid x\n")
    open(os.path.join(R, "modelle", f"{ziel}_gen.py"), "w").write("# gen\n")
    json.dump(dict(fassaden=[]), open(os.path.join(D, "fassade", "fassaden.json"), "w"))
    json.dump(dict(schritte=[]), open(os.path.join(D, "gesamtkette_bericht.json"), "w"))
    st = {}
    for n, g, w in STUFEN:
        cs, teile = BS.stand_und_teile(w, wurzel=code) if w.endswith(".py") else ("", {})
        st[n] = dict(rc=0, sekunden=7, gruppe=g, werkzeuge=[w], code_stand=cs, code_stand_teile=teile)
    json.dump(dict(ziel=ziel, quelle="q", lauf_start="x", stl=f"modelle/stl/{ziel}_1-87.stl", repo="/r", stufen=st), open(os.path.join(sd, "stand.json"), "w"))
    a = "/r/modelle/kk_probe/audit/"
    spur = [dict(stufe="fassaden_kette", eingaben=[], ausgaben=["/d/fassade/fassaden.json"]),
            dict(stufe="bauplan_a", eingaben=["/d/fassade/fassaden.json"], ausgaben=[a + "a.json"]),
            dict(stufe="bauplan_b", eingaben=[a + "a.json"], ausgaben=[a + "b.json"]),
            dict(stufe="bauplan_c", eingaben=["/d/fassade/fassaden.json"], ausgaben=[a + "c.json"]),
            dict(stufe="bauplan_d", eingaben=[a + "b.json", a + "c.json"], ausgaben=[a + "d.json"]),
            dict(stufe="bauen_mit_bauplan", eingaben=[a + "a.json", a + "d.json"], ausgaben=["/r/modelle/stl/kk_probe_1-87.stl"]),
            dict(stufe="bauplan_hoehen", eingaben=["/r/modelle/stl/kk_probe_1-87.stl"], ausgaben=[a + "hoehen.json"]),
            dict(stufe="fassaden_spaet", eingaben=[a + "a.json"], ausgaben=["/d/fassade/spaet.json"])]
    with open(os.path.join(D, BS.SPUR_NAME), "w") as f:
        for e in spur: f.write(json.dumps(e) + "\n")
    return sd, code


def main():
    import kurzkette as KK
    td = temp_ordner("test_kurzkette_ableiten_")
    try:
        sd, code = stand_bauen(td)
        print("1. Werkzeug von A geaendert, keine Hand-Liste")
        open(os.path.join(code, "a_werk.py"), "a").write("print(2)\n")
        if not hasattr(KK, "stufen_ableiten"):
            pruef(False, "kurzkette.stufen_ableiten fehlt (Kurzkette rechnet nur --stufen, Leser bleiben eingefroren)")
            return 1
        with contextlib.redirect_stdout(io.StringIO()): A = KK.stufen_ableiten(sd, code, ())
        L = set(A["laufen"])
        pruef("bauplan_a" in L and "a_werk.py" in A["ergaenzt"].get("bauplan_a", ""), f"A laeuft (Werkzeug geaendert): {A['ergaenzt'].get('bauplan_a')}")
        g = A["ergaenzt"].get("bauplan_b", "")
        pruef("bauplan_b" in L and "liest" in g and "a.json" in g and "bauplan_a" in g, f"B ergaenzt (liest a.json von A): {g!r}")
        pruef("bauplan_d" in L and "b.json" in A["ergaenzt"].get("bauplan_d", ""), f"D transitiv ergaenzt: {A['ergaenzt'].get('bauplan_d')!r}")
        pruef("bauplan_c" not in L, f"GEGENPROBE unabhaengige C bleibt draussen (laufen {sorted(L)})")
        pruef(not any(n.startswith("bauen") for n in A["ergaenzt"]), "Baustufe nicht als ergaenzt gefuehrt (laeuft ohnehin)")
        pruef(any("fassaden_spaet" in x for x in A["nicht_geprueft"]), f"nicht teilbarer Leser laut NICHT geprueft: {A['nicht_geprueft']}")
        print("2. Hand-Liste nur bauplan_a, Code wie Stand")
        open(os.path.join(code, "a_werk.py"), "w").write("# a_werk.py\nprint(1)\n")
        with contextlib.redirect_stdout(io.StringIO()): A2 = KK.stufen_ableiten(sd, code, ["bauplan_a"])
        L2 = set(A2["laufen"])
        pruef({"bauplan_a", "bauplan_b", "bauplan_d"} <= L2 and "bauplan_c" not in L2, f"Hand-Liste ergaenzt um B, D; C draussen ({sorted(L2)})")
        pruef("bauplan_a" not in A2["ergaenzt"] and "bauplan_b" in A2["ergaenzt"], "Hand-Stufe nicht als ergaenzt gemeldet, Leser schon")
        print("3. CLI ableiten (Trockenlauf)")
        r = subprocess.run([sys.executable, "-I", os.path.join(T, "kurzkette.py"), "ableiten", "--stand", sd, "--tools", code, "--stufen", "bauplan_a"],
                           capture_output=True, text=True, timeout=60)
        z = [x for x in r.stdout.splitlines() if x.startswith("KURZKETTE ERGAENZT: bauplan_b")]
        pruef(r.returncode == 0 and z and "liest" in z[0] and "von bauplan_a" in z[0], f"rc {r.returncode}, Zeile {z[:1]} {r.stderr[-300:]}")
        print("4. Einbau")
        q = open(os.path.join(T, "kurzkette.py")).read()
        pruef("stufen_ableiten(" in q.split("def lauf(")[1].split("def bestand_cmd")[0], "lauf() ruft stufen_ableiten")
        P0 = BS.planen(sd, "kurzkette", code, kurz=["bauplan_a"])
        pruef("bauplan_b" not in P0["laufen"], "planen ohne lesend: Teilbau-Verhalten unveraendert (keine Leser)")
        print("6. NEUE Stufe seit dem Stand (M1 10.12.: bauplan_umgang_eckbeleg lief in kurz_20261210_113528 nie, rc None)")
        # neue Stufen: e (neues Werkzeug, teilbar), f (Werkzeug a_werk.py, das der Stand kennt: lief im vollen Lauf nur wegen der Bedingung nicht),
        # g (neues Werkzeug, Gruppe fassaden = nicht teilbar), h (neues Werkzeug, Hand-Liste)
        gk6 = GK.replace('        bauen(B, "bauen_mit_bauplan", z, log)\n',
                         '        lauf(B, "bauplan_e", [PY, "-I", "tools/e_werk.py", ZR], log)\n        lauf(B, "bauplan_f", [PY, "-I", "tools/a_werk.py", ZR, "--x"], log)\n'
                         '        bauen(B, "bauen_mit_bauplan", z, log)\n') + '''    if dran("fassaden"):\n        lauf(B, "fassaden_neu", [PY, "-I", "tools/g_werk.py", ZR], log)\n'''
        open(os.path.join(code, "gesamtkette.py"), "w").write(gk6)
        for w in ("e_werk.py", "g_werk.py"): open(os.path.join(code, w), "w").write(f"# {w}\nprint(1)\n")
        with contextlib.redirect_stdout(io.StringIO()): A6 = KK.stufen_ableiten(sd, code, ())
        g6 = A6["ergaenzt"].get("bauplan_e", "")
        pruef("bauplan_e" in A6["kurz"] and "NEU" in g6 and "e_werk.py" in g6, f"neue Stufe bauplan_e ERGAENZT mit Grund: {g6!r}")
        pruef("bauplan_e" in A6["laufen"], f"neue Stufe in 'laufen' sichtbar ({sorted(A6['laufen'])})")
        pruef("bauplan_f" not in A6["kurz"] and "bauplan_f" not in A6["laufen"], "GEGENPROBE bauplan_f (Werkzeug im Stand bekannt) bleibt draussen")
        pruef(any("fassaden_neu" in x and "NEU" in x for x in A6["nicht_geprueft"]), f"neue nicht teilbare Stufe laut NICHT geprueft: {A6['nicht_geprueft']}")
        pruef(not any(n.startswith("bauen") for n in A6["ergaenzt"]), "keine Baustufe als neu ergaenzt")
        with contextlib.redirect_stdout(io.StringIO()): A6h = KK.stufen_ableiten(sd, code, ["bauplan_e"])
        pruef("bauplan_e" in A6h["kurz"] and "bauplan_e" not in A6h["ergaenzt"], "Hand-Liste: neue Stufe nicht doppelt, nicht als ergaenzt")
        open(os.path.join(code, "gesamtkette.py"), "w").write(GK)
        with contextlib.redirect_stdout(io.StringIO()): A6n = KK.stufen_ableiten(sd, code, ())
        pruef(not any("NEU" in g for g in A6n["ergaenzt"].values()) and not any("NEU" in x for x in A6n["nicht_geprueft"]), "NULLPROBE: Karte = Stand -> keine neue Stufe")
    finally:
        shutil.rmtree(td, ignore_errors=True)

    print("5. echter Fall int-integration-1207e (Stand stand_20261207_103053, Liste aus kurz-int1207e.log)")
    st = "/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261207_103053"
    log = "/media/oem/scan/rc-park_daten/job_logs/kurz-int1207e.log"
    if not (os.path.exists(os.path.join(st, "stand.json")) and os.path.exists(log) and BS.spur_pfad(st, "schwabentor-1122")):
        print("    (uebersprungen: Stand, Log oder Spur fehlt auf diesem Rechner)")
    else:
        import ast
        z = next(x for x in open(log, errors="replace") if x.startswith("KURZKETTE schwabentor-1122: Commit"))
        hand = ast.literal_eval(z.split("Stufen ", 1)[1].split("]", 1)[0] + "]")
        # 09.12.2026: Code-Stand des echten Falls = int-integration-1207e (488573cf3), nicht der heutige Arbeitsbaum. Seit dbbb03f6a (07.12. 18:27) ist
        # vordach_profil.py selbst gegen den Stand geaendert -> Grund 'Werkzeug geaendert' verdeckte den transitiven Leser (Schnelltest rot seit 07.12.).
        alt = temp_ordner("test_kurzkette_ableiten_alt_")
        r = subprocess.run(f"git -C {os.path.dirname(T)!r} archive 488573cf3 tools | tar -x -C {alt!r}", shell=True, capture_output=True, text=True)
        T_alt = os.path.join(alt, "tools") if r.returncode == 0 and os.path.isfile(os.path.join(alt, "tools", "gesamtkette.py")) else None
        pruef(T_alt is not None, f"Code-Stand 488573cf3 (int-integration-1207e) aus git geholt ({r.stderr.strip()[:120]})")
        t0 = time.time(); c0 = time.process_time()
        with contextlib.redirect_stdout(io.StringIO()): E = KK.stufen_ableiten(st, T_alt or T, hand)
        dt = time.time() - t0; dc = time.process_time() - c0    # Rechenzeit: Wandzeit streut im parallelen Schnelltest (nice 15, 6 Arbeiter: 10,7 s gemessen)
        pruef("bauplan_vordach_profil" in E["ergaenzt"] and "vorbauten_auto.json" in E["ergaenzt"]["bauplan_vordach_profil"],
              f"bauplan_vordach_profil ergaenzt: {E['ergaenzt'].get('bauplan_vordach_profil')!r}")
        pruef(dc < 10, f"Ableitung Rechenzeit {dc:.1f} s < 10 s (Wandzeit {dt:.1f} s)")
        print("7. echter Fall M1: heutiger Code gegen Stand 07.12. -> bauplan_umgang_eckbeleg (Werkzeug umgang_eckbeleg.py seit 10.12.) laeuft")
        if os.path.isfile(os.path.join(T, "umgang_eckbeleg.py")):
            with contextlib.redirect_stdout(io.StringIO()): E7 = KK.stufen_ableiten(st, T, [])
            pruef("bauplan_umgang_eckbeleg" in E7["kurz"] and "NEU" in E7["ergaenzt"].get("bauplan_umgang_eckbeleg", ""),
                  f"bauplan_umgang_eckbeleg ergaenzt: {E7['ergaenzt'].get('bauplan_umgang_eckbeleg')!r}")
            neu7 = sorted(n for n, g in E7["ergaenzt"].items() if g.startswith("NEUE"))
            pruef(len(neu7) <= 12, f"nur wirklich neue Stufen ({len(neu7)}): {neu7}")
    print("FEHLER: " + "; ".join(FEHLER) if FEHLER else "alle Pruefungen bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
