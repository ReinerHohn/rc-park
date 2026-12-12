#!/usr/bin/env python3
"""test_stand_fortschreiben.py - STAND FORTSCHREIBEN aus einer Kurzkette (12.12.2026, Nutzer: "lange Zyklen eine Katastrophe"; Kurzkette kurz_20261212_102242
rechnete 50 min auf stand_20261207_103053, weil nur ein VOLLER Lauf einfrierbar war und jede Kurzkette alle seit dem 07.12. geaenderten Werkzeuge erneut ableitete).
Verwandt/Vorlaeufer: tools/test_bauteil_schleife.py (einfrieren/planen), tools/test_stand_huelle.py (Huelle), tools/test_kurzkette_ableiten.py.
Synthetisches Mini-Repo (git) + Basis-Stand (einfrieren) + nachgebaute Kurzkette (ueberlagerung + Bericht), keine Rechenlaeufe, < 10 s.
  1. Kurzkette nicht beendet (kein kurzkette_ergebnis.json) bzw. Kette laeuft -> VERWEIGERT (Klasse: Stand aus halbem Lauf).
  2. fortschreiben: gerechnete Stufe -> Code-Stand des Kurzketten-COMMITS (git archive, nie Arbeitsbaum/mtime: Klasse Frische per Code-mtime);
     Werkzeug danach im Arbeitsbaum geaendert -> Code-Stand bleibt der des Commits.
  3. fehlgeschlagene Stufe (ok False) -> 'fehlgeschlagen' im Stand, Ausgabe zaehlt sie; Guard (planen) zieht sie nach, obwohl der Code gleich ist.
  4. nicht gerechnete Stufe, Code im Commit != Basis -> code_stand None + Grund (nie veraltet als frisch); Gruppe fassaden -> plan VERWEIGERT.
  5. kein stiller Eingabeverlust: alle Basis-Stufen + neue Stufe im Stand, Daten aus der Kurzkette, Huelle geschlossen, kein Verweis in den Kurzketten-Ordner.
  6. startortunabhaengig: zweimal aus verschiedenem cwd -> gleiche Stufen-Eintraege.
  7. Kurzkette mit uncommittetem Code -> gerechnete Stufen code_stand None (Ergebnis gehoerte zu keinem Commit).
  8. kurzkette.stufen_ableiten: fehlgeschlagene Stufe gemeldet + 'veraltet' (nie still frisch), neu gerechnet nur mit RCPARK_KURZKETTE_FEHLGESCHLAGEN=1.
  9. 'fest'-Aussenziel der Basis inzwischen geloescht (echter Fall 12.12.) -> Verweis tot unter aussen/, gezaehlt, Stand geschlossen."""
import os, sys, json, time, shutil, subprocess, io, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"; os.environ["RCPARK_TEILBAU_RESERVE_GB"] = "0"
import bauteil_schleife as BS
from code_stand import stand_und_teile
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

GK_TEXT = '''
def main():
    if dran("fassaden"):
        lauf(B, "fassaden_kette", [PY, "-I", "tools/fassaden_kette.py", ZR], log)
    if dran("fenster"):
        lauf(B, "fenster_ortho", [PY, "-I", "tools/fassade_ortho.py", ZR], log)
    if dran("bauplan"):
        lauf(B, "bauplan_uhren", [PY, "-I", "tools/uhren_wandbild.py", ZR], log)
        lauf(B, "bauplan_ortsteine", [PY, "-I", "tools/ortsteine.py", ZR], log)
        lauf(B, "bauplan_neu", [PY, "-I", "tools/neu_stufe.py", ZR], log)
        lauf(B, "bauplan_uhren_variante", [PY, "-I", "tools/uhr_variante.py", ZR], log)
        bauen(B, "bauen_mit_bauplan", z, log)
        lauf(B, "bauplan_hoehen", [PY, "-I", "tools/hoehen_angleich.py", ZR], log)
'''
zeit = lambda dt: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + dt))
git = lambda r, *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True, check=True).stdout.strip()
def _still(f, *a, **k):
    b = io.StringIO()
    with contextlib.redirect_stdout(b): r = f(*a, **k)
    return r, b.getvalue()

td = temp_ordner("test_stand_fortschreiben_")
try:
    ziel = "fs_probe"; repo = os.path.join(td, "repo"); tl = os.path.join(repo, "tools"); os.makedirs(tl)
    open(os.path.join(tl, "gesamtkette.py"), "w").write(GK_TEXT)
    for w in ("fassaden_kette", "fassade_ortho", "uhren_wandbild", "ortsteine", "hoehen_angleich", "neu_stufe", "uhr_variante"): open(os.path.join(tl, w + ".py"), "w").write(f"# {w}\n")
    open(os.path.join(tl, "fassaden_kette.py"), "a").write("import uhren_wandbild\n")      # veraltete Stufe erreicht das Werkzeug einer frisch gerechneten (echt: vorbauten_bauplan.py)
    Z = os.path.join(repo, "modelle", ziel); os.makedirs(os.path.join(Z, "audit")); os.makedirs(os.path.join(Z, "bestand")); os.makedirs(os.path.join(repo, "modelle", "stl"))
    json.dump(dict(stl=f"modelle/stl/{ziel}_1-87.stl", generator="true"), open(os.path.join(Z, "objekt.json"), "w"))
    open(os.path.join(repo, "modelle", "stl", f"{ziel}_1-87.stl"), "wb").write(b"solid alt\nendsolid alt\n"); open(os.path.join(repo, "modelle", f"{ziel}_gen.py"), "w").write("# gen\n")
    D = os.path.join(td, "daten", ziel); os.makedirs(os.path.join(D, "fassade")); os.makedirs(os.path.join(D, "bauplan"))
    json.dump(dict(fassaden=[]), open(os.path.join(D, "fassade", "fassaden.json"), "w")); json.dump(dict(v=1), open(os.path.join(D, "bauplan", "uhren.json"), "w"))
    EX = os.path.join(td, "extern_ordner"); os.makedirs(EX); open(os.path.join(EX, "a.txt"), "w").write("x")       # Ordner ausserhalb -> 'fest' im Basis-Stand
    json.dump(dict(quelle=EX), open(os.path.join(Z, "bestand", "bauteile.json"), "w"))
    git(repo, "init", "-q"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "add", "tools"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "basis")
    t_s, t_e = zeit(-3600), zeit(-3000)
    voll = [dict(stufe="LAUF_START", ok=True, zeit=t_s, ab="bauen", bis="vergleich")] + [dict(stufe=n, ok=ok, rc=rc, sekunden=s) for n, rc, ok, s in
            (("fassaden_kette", 0, True, 2400), ("fenster_ortho", 0, True, 25), ("bauplan_uhren", 0, True, 6), ("bauplan_ortsteine", 0, True, 39), ("bauen_mit_bauplan", 0, True, 150),
             ("bauplan_hoehen", 0, True, 10))]
    bp = os.path.join(D, "gesamtkette_bericht.json"); W = os.path.join(td, "w")
    json.dump(dict(quelle="q", schritte=voll, lauf_ergebnis=dict(zeit=t_e, rc=0, abbruch="")), open(bp, "w"))
    # Dateien aelter als der Laufstart (einfrieren prueft mtime gegen den Laufstart)
    for d_, _, fs in os.walk(tl):
        for f in fs: os.utime(os.path.join(d_, f), (time.time() - 7200, time.time() - 7200))
    sd, _ = _still(BS.einfrieren, ziel, repo, W, daten=D)
    SB = json.load(open(os.path.join(sd, "stand.json")))

    # Code des Kurzketten-Commits: fassaden_kette geaendert (nicht nachgerechnet), uhren_wandbild geaendert (gerechnet), neue Stufe
    open(os.path.join(tl, "fassaden_kette.py"), "a").write("print('neu')\n"); open(os.path.join(tl, "uhren_wandbild.py"), "a").write("print('neu')\n")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-am", "kurz")
    commit = git(repo, "rev-parse", "HEAD")
    cs_commit, _ = stand_und_teile("uhren_wandbild.py", wurzel=tl)

    def kurz_bauen(name, rot=()):
        K = os.path.join(td, "kurzkette", ziel, name); os.makedirs(K)
        R = BS.ueberlagerung(sd, K, ziel, repo, tl)
        json.dump(dict(v=2), open(os.path.join(K, "daten", "bauplan", "uhren.json"), "w"))              # Kurzkette schrieb neue Daten
        open(os.path.join(R, "modelle", "stl", f"{ziel}_1-87.stl"), "wb").write(b"solid neu\nendsolid neu\n")
        json.dump(dict(pfad=os.path.join(K, "daten", "bauplan", "uhren.json")), open(os.path.join(R, "modelle", ziel, "audit", "verweis.json"), "w"))
        json.dump(dict(wurzel=R), open(os.path.join(R, "modelle", ziel, "audit", "bestand_tor.json"), "w"))      # Buchfuehrung 'wo lief es' (echter Fall)
        B = json.load(open(os.path.join(K, "daten", "gesamtkette_bericht.json")))
        ks = zeit(-600)
        B["schritte"] += [dict(stufe="LAUF_START", ok=True, zeit=ks, ab="bauplan", bis="bauplan", teilbau="kurzkette"), dict(stufe="fenster_ortho", ok=True, eingefroren=True, rc_voll=0)]
        B["schritte"] += [dict(stufe=n, ok=ok, rc=rc, sekunden=s) for n, rc, ok, s in
                          (("bauplan_uhren", 0, True, 7), ("bauplan_ortsteine", 3, False, 40), ("bauplan_neu", 0, True, 5), ("bauen_mit_bauplan", 0, True, 140), ("bauplan_hoehen", 0, True, 9))]
        B["teilbau_ergebnis"] = dict(zeit=zeit(-300), rc=6, fehlgeschlagen=["bauplan_ortsteine"], abbruch="")
        json.dump(B, open(os.path.join(K, "daten", "gesamtkette_bericht.json"), "w"))
        json.dump(dict(stand=sd, nicht_geprueft=[], veraltet={"fassaden_kette": "x"}), open(os.path.join(K, "plan.json"), "w"))
        return K, dict(gruen=False, rot=list(rot), zeit=zeit(-200), commit=commit, repo=repo, ziel=ziel, stand=sd, aus=K)

    KN = "kurz_" + time.strftime("%Y%m%d_%H%M%S"); K, EK = kurz_bauen(KN)
    # 1. nicht beendet / Kette laeuft
    try: _still(BS.fortschreiben, ziel, K, wurzel=W); pruef(False, "1. ROTE PROBE Kurzkette ohne Ergebnis fortgeschrieben")
    except BS.Verweigert as e: pruef("nicht beendet" in str(e), f"1. Kurzkette ohne kurzkette_ergebnis.json -> VERWEIGERT ({str(e)[:80]})")
    json.dump(EK, open(os.path.join(K, "kurzkette_ergebnis.json"), "w"))
    alt_kl = BS.kette_laeuft; BS.kette_laeuft = lambda z: True
    try: _still(BS.fortschreiben, ziel, K, wurzel=W); pruef(False, "1. ROTE PROBE Kette laeuft, trotzdem fortgeschrieben")
    except BS.Verweigert as e: pruef("laeuft" in str(e), f"1. Kette laeuft -> VERWEIGERT ({str(e)[:60]})")
    finally: BS.kette_laeuft = alt_kl

    shutil.rmtree(EX)                                   # 9. 'fest'-Ziel der Basis danach entfernt (echter Fall stand_20261129_032940/audit)
    # Arbeitsbaum NACH der Kurzkette geaendert (uncommittet, neue mtime): darf den Code-Stand nicht beeinflussen (Commit zaehlt)
    open(os.path.join(tl, "uhren_wandbild.py"), "a").write("print('arbeitsbaum')\n")
    cwd0 = os.getcwd(); os.chdir(td)
    try: nsd, aus1 = _still(BS.fortschreiben, ziel, K, wurzel=W)
    finally: os.chdir(cwd0)
    S = json.load(open(os.path.join(nsd, "stand.json"))); st = S["stufen"]
    pruef(os.path.basename(nsd) == "stand_" + KN[5:], f"2. Name des neuen Standes {os.path.basename(nsd)}")
    pruef(st["bauplan_uhren"].get("code_stand") == cs_commit, f"2. gerechnete Stufe: Code-Stand des Commits {cs_commit} (ist {st['bauplan_uhren'].get('code_stand')}), Arbeitsbaum-Aenderung ignoriert")
    pruef(st["bauplan_uhren"]["sekunden"] == 7 and st["bauplan_uhren"].get("quelle") == "kurzkette", "2. gerechnete Stufe: Zeit/Quelle aus der Kurzkette")
    # 3. fehlgeschlagen
    pruef(st["bauplan_ortsteine"].get("fehlgeschlagen") and st["bauplan_ortsteine"]["rc"] == 3, f"3. fehlgeschlagene Stufe markiert ({st['bauplan_ortsteine']})")
    pruef("FEHLGESCHLAGEN: 1" in aus1 or "fehlgeschlagen 1" in aus1, "3. Ausgabe zaehlt fehlgeschlagene Stufen: " + [z for z in aus1.splitlines() if "FORTGESCHRIEBEN" in z][:1].__repr__()[:200])
    # 4. nicht gerechnet, Code geaendert
    fk = st["fassaden_kette"]
    pruef(fk.get("code_stand") is None and fk.get("code_stand_teile") and "nicht nachgerechnet" in (fk.get("grund") or ""), f"4. fassaden_kette: code_stand None + Grund ({fk.get('grund')})")
    pruef(st["fenster_ortho"].get("code_stand") == SB["stufen"]["fenster_ortho"]["code_stand"], "4. unveraenderte, nicht gerechnete Stufe behaelt den Basis-Code-Stand")
    # 5. Eingaben vollstaendig, Huelle geschlossen
    pruef(set(SB["stufen"]) <= set(st) and "bauplan_neu" in st, f"5. alle {len(SB['stufen'])} Basis-Stufen + neue Stufe im Stand ({len(st)})")
    pruef(json.load(open(os.path.join(nsd, "daten", "bauplan", "uhren.json"))) == dict(v=2) and b"neu" in open(os.path.join(nsd, "repo", "modelle", "stl", f"{ziel}_1-87.stl"), "rb").read(),
          "5. Daten + STL aus der Kurzkette")
    ok_h, zh = BS.huelle_pruefen(nsd); pruef(ok_h, f"5. Huelle geschlossen ({zh[0][:100]})")
    vj = json.load(open(os.path.join(nsd, "repo", "modelle", ziel, "audit", "verweis.json")))["pfad"]
    pruef(vj.startswith(nsd + os.sep), f"5. Verweis in den Kurzketten-Ordner auf den Stand umgeschrieben ({vj})")
    wj = json.load(open(os.path.join(nsd, "repo", "modelle", ziel, "audit", "bestand_tor.json")))["wurzel"]
    pruef(wj == os.path.join(nsd, "repo"), f"5. 'wurzel' der Kurzketten-Ueberlagerung auf den Stand abgebildet, kein Fingerabdruck auf die Ueberlagerung ({wj})")
    oj = json.load(open(os.path.join(nsd, "repo", "modelle", ziel, "objekt.json")))
    pruef("teilbau" not in oj, "5. objekt.json ohne Teilbau-Marke der Kurzkette")
    pruef(S.get("fortgeschrieben", {}).get("commit") == commit and S["fortgeschrieben"].get("basis") == sd, "5. Herkunft (Basis, Commit) in stand.json")
    pruef(BS.neuester_stand(ziel, W) == nsd, "5. neuer Stand ist der neueste")
    pruef(S["fortgeschrieben"].get("fest_verschwunden") == [EX], f"9. verschwundenes 'fest'-Ziel der Basis gezaehlt ({S['fortgeschrieben'].get('fest_verschwunden')}), Huelle trotzdem geschlossen")
    # 6. startortunabhaengig
    W2 = os.path.join(td, "w2"); cwd0 = os.getcwd(); os.chdir("/")
    try: nsd2, _ = _still(BS.fortschreiben, ziel, K, wurzel=W2)
    finally: os.chdir(cwd0)
    st2 = json.load(open(os.path.join(nsd2, "stand.json")))["stufen"]
    pruef(json.dumps(st, sort_keys=True) == json.dumps(st2, sort_keys=True), "6. gleiche Stufen-Eintraege aus anderem cwd/Wurzel")
    # Guard
    git(repo, "checkout", "-q", "--", "tools")       # Arbeitsbaum = Commit
    try:
        P = BS.planen(nsd, "uhr", tl); pruef(False, f"4. ROTE PROBE fassaden_kette veraltet, plan nicht verweigert ({P['laufen']})")
    except BS.Verweigert as e: pruef("fassaden_kette" in str(e), f"4. plan VERWEIGERT wegen nicht nachgerechneter fassaden_kette ({str(e)[:90]})")
    import kurzkette as KU
    A0 = KU.stufen_ableiten(nsd, tl)
    pruef("bauplan_uhren" not in A0["ergaenzt"] and "fassaden_kette" in A0["plan"]["veraltet"],
          f"8. frisch gerechnete Stufe nicht erneut abgeleitet, obwohl ihr Werkzeug im Diff der veralteten fassaden_kette steht ({A0['ergaenzt']})")
    S["stufen"]["fassaden_kette"]["code_stand"], _t = stand_und_teile("fassaden_kette.py", wurzel=tl)
    json.dump(S, open(os.path.join(nsd, "stand.json"), "w"))
    P = BS.planen(nsd, "uhr", tl)
    pruef("bauplan_ortsteine" in P["nachgezogen"] and "fehlgeschlagen" in P["nachgezogen"]["bauplan_ortsteine"], f"3. Guard zieht fehlgeschlagene Stufe nach ({P['nachgezogen']})")
    pruef("bauplan_uhren" in P["laufen"] and "fenster_ortho" not in P["laufen"], f"3. sonst nur Familie ({P['laufen']})")
    # 8. Kurzkette leitet fehlgeschlagene Stufe ab
    import kurzkette as KU
    A = KU.stufen_ableiten(nsd, tl)
    pruef("bauplan_ortsteine" not in A["ergaenzt"] and "bauplan_ortsteine" in A["fehlgeschlagen"] and "bauplan_ortsteine" in A["plan"]["veraltet"],
          f"8. stufen_ableiten meldet fehlgeschlagene Stufe (fehlgeschlagen + veraltet, nicht still frisch) ohne Leserkette ({A['fehlgeschlagen']})")
    os.environ["RCPARK_KURZKETTE_FEHLGESCHLAGEN"] = "1"
    try: A = KU.stufen_ableiten(nsd, tl)
    finally: os.environ.pop("RCPARK_KURZKETTE_FEHLGESCHLAGEN")
    pruef("bauplan_ortsteine" in A["ergaenzt"] and "fehlgeschlagen" in A["ergaenzt"]["bauplan_ortsteine"], f"8. mit RCPARK_KURZKETTE_FEHLGESCHLAGEN=1 ergaenzt ({A['ergaenzt']})")
    pruef("bauplan_uhren" not in A["ergaenzt"], f"8. frisch gerechnete Stufe nicht erneut abgeleitet, obwohl ihr Werkzeug im Diff der veralteten fassaden_kette steht ({A['ergaenzt']})")
    # 7. Kurzkette mit uncommittetem Code
    K3, EK3 = kurz_bauen("kurz_" + time.strftime("%Y%m%d_%H%M%S", time.localtime(time.time() + 5)), rot=["Codestand nicht committet (tools/: tools/x.py) - Ergebnis gehoert zu keinem Commit"])
    json.dump(EK3, open(os.path.join(K3, "kurzkette_ergebnis.json"), "w"))
    nsd3, _ = _still(BS.fortschreiben, ziel, K3, stand=sd, wurzel=os.path.join(td, "w3"))
    st3 = json.load(open(os.path.join(nsd3, "stand.json")))["stufen"]
    pruef(st3["bauplan_uhren"].get("code_stand") is None and "Commit" in (st3["bauplan_uhren"].get("grund") or ""), f"7. uncommittet -> code_stand None ({st3['bauplan_uhren'].get('grund')})")
    try: _still(BS.fortschreiben, ziel, K3, stand=nsd, wurzel=os.path.join(td, "w4")); pruef(False, "1. ROTE PROBE andere Basis als die der Kurzkette angenommen")
    except BS.Verweigert as e: pruef("Basis" in str(e), f"1. --stand != Stand der Kurzkette -> VERWEIGERT ({str(e)[:70]})")
finally:
    shutil.rmtree(td, ignore_errors=True)
print("FEHLER:", len(FEHLER)) if FEHLER else print("test_stand_fortschreiben: alle Pruefungen bestanden")
sys.exit(1 if FEHLER else 0)
