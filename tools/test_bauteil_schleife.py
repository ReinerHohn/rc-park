#!/usr/bin/env python3
"""test_bauteil_schleife.py - fester Test ohne GPU fuer die TEILBAU-Schleife (tools/bauteil_schleife.py, gesamtkette --teilbau, bestand_tor --nur_zonen/--teilbau,
merge_sperre). Synthetisches Mini-Repo + Datenordner, keine Rechenlaeufe (25.11.2026).
  1. Stufenkarte aus dem ECHTEN tools/gesamtkette.py: jede Familienstufe existiert und liegt in einer teilbaren Gruppe (fenster/bauplan).
  2. einfrieren: Stand mit Code-Stand je Stufe; ROTE PROBE letzter Lauf ohne Ergebnis -> verweigert; Werkzeug nach Laufstart geaendert -> Code-Stand 'unbekannt'.
  3. plan: gleicher Code -> nur die Familienstufe laeuft, ab bauplan; ROTE PROBE geaendertes Werkzeug einer bauplan-Stufe -> nachgezogen;
     ROTE PROBE geaendertes Werkzeug der Gruppe fassaden -> VERWEIGERT; ROTE PROBE fehlende eingefrorene Eingabe -> VERWEIGERT.
  4. entscheid: eingefrorene Stufe gibt rc des vollen Laufs zurueck, Bau nur nach einer gerechneten Stufe.
  5. plan_laden: Datenordner des vollen Laufs / fremdes Repo -> verweigert (nie den vollen Lauf ueberschreiben).
  6. gesamtkette im Teilbau: lauf() startet eingefrorene Stufen NICHT (rc aus dem Stand), beleg() legt eingefrorene Ausgaben NICHT beiseite.
  7. bestand_tor --nur_zonen --teilbau: nur die Zone geurteilt, Bestand bleibt bitgleich (auch wenn besser), Bericht traegt 'teilbau'; ROTE PROBE Zone schlechter -> rc 5.
  8. merge_sperre: Teilbau-Bericht ohne Rueckschritt -> GESPERRT (nie gruener voller Lauf); gleicher Bericht ohne Marke -> frei.
  2c/3b/3c (Folgeauftrag 25.11.): Code-Stand beim Stufenstart; Bausteinmodul: unbenutzter Baustein geaendert -> Stand gilt, benutzter/indirekt benutzter/Konstante ->
     nachgezogen bzw. VERWEIGERT; nicht beweisbare Nutzung (getattr, *, Weitergabe, globals) -> ganze Datei."""
import os, sys, json, time, shutil, subprocess, io, contextlib
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"
import bauteil_schleife as BS
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

# 1. Karte aus dem echten Kettencode
K = BS.stufen_karte(open(os.path.join(HIER, "gesamtkette.py")).read())
for b, F in BS.FAMILIEN.items():
    for m in F["stufen"] + BS.FOLGE_STUFEN:
        k = K.get(m) or BS.karte_eintrag(K, m.rstrip("*"))
        pruef(bool(k) and k["gruppe"] in BS.TEIL_GRUPPEN, f"1. {b}: Stufe {m} in gesamtkette.py, Gruppe {(k or {}).get('gruppe')}")
pruef(K["fassaden_kette"]["gruppe"] == "fassaden" and K["bauplan_uhren"]["werkzeuge"] == ["uhren_wandbild.py"] and K["bauen_mit_bauplan"]["werkzeuge"] == ["bauen_abnehmen.sh"],
      "1. Gruppen/Werkzeuge aus dem Syntaxbaum (fassaden_kette/fassaden, bauplan_uhren/uhren_wandbild.py, Bau)")

GK_TEXT = '''
def main():
    if dran("fassaden"):
        lauf(B, "fassaden_kette", [PY, "-I", "tools/fassaden_kette.py", ZR], log)
    if dran("fenster"):
        lauf(B, "fenster_ortho", [PY, "-I", "tools/fassade_ortho.py", ZR], log)
    if dran("bauplan"):
        lauf(B, "bauplan_uhren", [PY, "-I", "tools/uhren_wandbild.py", ZR], log)
        lauf(B, "bauplan_ortsteine", [PY, "-I", "tools/ortsteine.py", ZR], log)
        bauen(B, "bauen_mit_bauplan", z, log)
        if os.path.exists(uj_):
            lauf(B, "bauplan_uhren_variante", [PY, "-I", "tools/uhr_variante.py", uj_], log)
        lauf(B, "bauplan_hoehen", [PY, "-I", "tools/hoehen_angleich.py", ZR], log)
'''
# 30.11.: jede Familienstufe muss in der ECHTEN gesamtkette.py als lauf()/bauen() stehen (Probekette oben bildet sie nach; Familie uhr +bauplan_uhren_variante)
_K_echt = BS.stufen_karte(open(os.path.join(HIER, "gesamtkette.py")).read())
_fehlt = [f"{f}:{m}" for f, F_ in BS.FAMILIEN.items() for m in F_["stufen"] if not (_K_echt.get(m) or BS.karte_eintrag(_K_echt, m.rstrip("*")))]
pruef(not _fehlt, f"1b. alle Familienstufen in tools/gesamtkette.py gefunden (fehlend: {_fehlt})")
td = temp_ordner("test_bauteil_schleife_")
try:
    ziel = "tb_probe"; repo = os.path.join(td, "repo"); tl = os.path.join(repo, "tools"); os.makedirs(tl)
    open(os.path.join(tl, "gesamtkette.py"), "w").write(GK_TEXT)
    for w in ("fassaden_kette", "fassade_ortho", "uhren_wandbild", "uhr_variante", "ortsteine", "hilfe", "hoehen_angleich"): open(os.path.join(tl, w + ".py"), "w").write(f"# {w}\n" + ("import hilfe\n" if w == "ortsteine" else ""))
    open(os.path.join(tl, "fassaden_kette.py"), "a").write("def anbauen():\n    from bausteine import Wand\n    return Wand()\n"          # wie fassaden_kette.py:562 (from bauteile import Wand, ..)
                                                          "def nur_bau():\n    from bausteine import uhr_bauen\n    return uhr_bauen(1)\n"   # 26.11.: nur der Generator ruft das (Programm nicht)
                                                          "if __name__ == '__main__':\n    import subprocess\n    anbauen()\n    subprocess.run(['python3', 'tools/stein_prog.py'])\n")
    open(os.path.join(tl, "stein_prog.py"), "w").write("def main():\n    return 1\n\nif __name__ == '__main__':\n    main()\n")      # Unterprozess der Stufe (wie relief_einsatz.py)
    open(os.path.join(tl, "ortsteine.py"), "a").write("import bausteine as BT\nBT.ecke()\n")
    BAUSTEINE = ("import math\nMASS = 0.8\nUHR_MASS = 0.3\n\ndef _hilf(x):\n    return x * MASS\n\nclass Wand:\n    def __init__(self):\n        self.d = _hilf(2)  # Wanddicke\n\n"
                 "def ecke():\n    return math.pi\n\ndef uhr_bauen(r):\n    # Zifferblatt\n    return r * 2 * UHR_MASS\n\nif __name__ == '__main__':\n    print(uhr_bauen(3))\n")
    open(os.path.join(tl, "bausteine.py"), "w").write(BAUSTEINE)
    Z = os.path.join(repo, "modelle", ziel); os.makedirs(os.path.join(Z, "audit")); os.makedirs(os.path.join(Z, "bestand")); os.makedirs(os.path.join(repo, "modelle", "stl"))
    json.dump(dict(stl=f"modelle/stl/{ziel}_1-87.stl", generator="true"), open(os.path.join(Z, "objekt.json"), "w"))
    open(os.path.join(repo, "modelle", "stl", f"{ziel}_1-87.stl"), "wb").write(b"solid x\nendsolid x\n"); open(os.path.join(repo, "modelle", f"{ziel}_gen.py"), "w").write("# gen\n")
    D = os.path.join(td, "daten", ziel); os.makedirs(os.path.join(D, "fassade")); json.dump(dict(fassaden=[]), open(os.path.join(D, "fassade", "fassaden.json"), "w"))
    t_s = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 60)); t_e = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 120))
    schritte = [dict(stufe="LAUF_START", ok=True, zeit=t_s, ab="bauen", bis="vergleich")] + [dict(stufe=n, ok=True, rc=rc, sekunden=s) for n, rc, s in
               (("fassaden_kette", 0, 2400), ("fenster_ortho", 0, 25), ("bauplan_uhren", 3, 6), ("bauplan_ortsteine", 0, 39), ("bauen_mit_bauplan", 0, 150), ("neben_details", 0, 365), ("bestand_tor", 5, 2500))]
    bp = os.path.join(D, "gesamtkette_bericht.json"); W = os.path.join(td, "w")
    json.dump(dict(quelle="q", schritte=schritte), open(bp, "w"))
    try: BS.einfrieren(ziel, repo, W, daten=D); pruef(False, "2. ROTE PROBE Lauf ohne Ergebnis eingefroren")
    except BS.Verweigert as e: pruef("ohne Ergebnis" in str(e), f"2. ROTE PROBE letzter Lauf ohne Ergebnis -> verweigert ({str(e)[:70]})")
    json.dump(dict(quelle="q", schritte=schritte, lauf_ergebnis=dict(zeit=t_e, rc=6, abbruch="")), open(bp, "w"))
    with contextlib.redirect_stdout(io.StringIO()): sd = BS.einfrieren(ziel, repo, W, daten=D)
    S = json.load(open(os.path.join(sd, "stand.json")))
    pruef(S["stufen"]["bauplan_uhren"]["code_stand"] and S["stufen"]["fassaden_kette"]["gruppe"] == "fassaden" and os.path.exists(os.path.join(sd, "repo", "modelle", ziel, "objekt.json"))
          and os.path.exists(os.path.join(sd, "daten", "fassade", "fassaden.json")), "2. Stand: Code-Stand je Stufe, Objektordner + Daten kopiert")

    # 3. Plan / Guard
    code = os.path.join(td, "code"); shutil.copytree(tl, code)
    P = BS.planen(sd, "uhr", code)
    pruef(P["laufen"] == ["bauplan_uhren"] and "bauplan_hoehen" in P["muster"] and P["ab"] == "bauplan" and not P["nachgezogen"] and P["rc"]["bauplan_ortsteine"] == 0, f"3. gleicher Code: laufen {P['laufen']}, ab {P['ab']}")
    pruef(0 < P["dauer"]["summe_min"] < 10, f"3. Dauer-Schaetzung {P['dauer']}")
    open(os.path.join(code, "hilfe.py"), "a").write("X = 1\nprint(X)\n")              # Hilfsmodul von ortsteine.py geaendert (Aufruf auf Modulebene laeuft beim Import)
    P2 = BS.planen(sd, "uhr", code)
    pruef("bauplan_ortsteine" in P2["nachgezogen"] and "bauplan_ortsteine" in P2["laufen"], f"3. ROTE PROBE veralteter Erzeuger (bauplan) -> nachgezogen {list(P2['nachgezogen'])}")
    open(os.path.join(code, "fassaden_kette.py"), "a").write("Y = 2\nprint(Y)\n")
    try: BS.planen(sd, "uhr", code); pruef(False, "3. ROTE PROBE fassaden veraltet nicht verweigert")
    except BS.Verweigert as e: pruef("fassaden_kette" in str(e) and "voller Lauf" in str(e), f"3. ROTE PROBE veraltete Gruppe fassaden -> VERWEIGERT ({str(e)[:90]})")
    os.rename(os.path.join(sd, "daten", "fassade", "fassaden.json"), os.path.join(sd, "daten", "fassade", "x.json"))
    try: BS.planen(sd, "uhr", tl); pruef(False, "3. ROTE PROBE fehlende Eingabe nicht verweigert")
    except BS.Verweigert as e: pruef("fehlt" in str(e), f"3. ROTE PROBE eingefrorene Eingabe fehlt -> VERWEIGERT")
    os.rename(os.path.join(sd, "daten", "fassade", "x.json"), os.path.join(sd, "daten", "fassade", "fassaden.json"))
    # 3b. Bausteinmodul (wie bauteile.py): nur der BENUTZTE Teil zaehlt (code_stand fein) - nie aufweichen
    def mit_baustein(alt, neu):
        c = os.path.join(td, "code_b%d" % len(os.listdir(td))); shutil.copytree(tl, c)
        q = open(os.path.join(c, "bausteine.py")).read(); assert q.count(alt) == 1; open(os.path.join(c, "bausteine.py"), "w").write(q.replace(alt, neu)); return c
    try: P3 = BS.planen(sd, "uhr", mit_baustein("return r * 2", "return r * 3")); ok3 = not P3["nachgezogen"]
    except BS.Verweigert as e: ok3 = False; P3 = dict(nachgezogen=str(e))
    pruef(ok3, f"3b. unbenutzter Baustein (uhr_bauen) geaendert -> Fassaden-Stand GILT, nichts nachgezogen ({P3['nachgezogen']})")
    P3 = BS.planen(sd, "uhr", mit_baustein("\ndef uhr_bauen", "\ndef neu_baustein():\n    return 1\n\ndef uhr_bauen"))
    pruef(not P3["nachgezogen"], "3b. neuer Baustein hinzugefuegt -> Stand gilt")
    # 3d. ERREICHBARKEIT (26.11.2026, Teilbau stand_20261126_013724 VERALTET): nur was die Stufe ALS PROGRAMM ausfuehrt, zaehlt
    for alt, neu, was in (("print(uhr_bauen(3))", "print(uhr_bauen(4))", "__main__-Block des Hilfsmoduls"), ("UHR_MASS = 0.3", "UHR_MASS = 0.4", "Konstante nur des Bau-Bausteins"),
                          ("# Wanddicke", "# Wanddicke in m", "Kommentar im erreichten Code"), ("def uhr_bauen(r):\n    # Zifferblatt\n", "import json\n\ndef uhr_bauen(r):\n    # Zifferblatt\n    json.dumps(r)\n", "Fremd-Import nur fuer den Bau-Baustein")):
        try: P3 = BS.planen(sd, "uhr", mit_baustein(alt, neu)); ok3 = not P3["nachgezogen"]
        except BS.Verweigert as e: ok3 = False; P3 = dict(nachgezogen=str(e)[:160])
        pruef(ok3, f"3d. {was} geaendert -> Fassaden-Stand GILT ({P3['nachgezogen']})")
    c_ = os.path.join(td, "code_p%d" % len(os.listdir(td))); shutil.copytree(tl, c_)
    open(os.path.join(c_, "stein_prog.py"), "w").write("def main():\n    return 2\n\nif __name__ == '__main__':\n    main()\n")
    try: BS.planen(sd, "uhr", c_); pruef(False, "3d. ROTE PROBE per Unterprozess gestartetes Werkzeug geaendert -> NICHT verweigert")
    except BS.Verweigert as e: pruef("fassaden_kette" in str(e) and "stein_prog.py" in str(e) and "WARUM fassaden nicht teilbar" in str(e),
                                    f"3d. ROTE PROBE Unterprozess-Werkzeug geaendert -> VERWEIGERT, Grund nennt die Datei und warum nicht teilbar ({str(e)[-160:]})")
    P3 = BS.planen(sd, "uhr", mit_baustein("return math.pi", "return math.e"))
    pruef(list(P3["nachgezogen"]) == ["bauplan_ortsteine"], f"3b. ROTE PROBE benutzter Baustein (ecke, nur ortsteine) geaendert -> nur bauplan_ortsteine nachgezogen {list(P3['nachgezogen'])}")
    for alt, neu, was in (("return x * MASS", "return x * MASS * 2", "indirekt benutzte Hilfsfunktion _hilf (Wand -> _hilf)"), ("MASS = 0.8", "MASS = 0.9", "Konstante auf Modulebene"),
                          ("self.d = _hilf(2)", "self.d = _hilf(3)", "Methode der benutzten Klasse Wand")):
        try: BS.planen(sd, "uhr", mit_baustein(alt, neu)); pruef(False, f"3b. ROTE PROBE {was} geaendert -> NICHT verweigert")
        except BS.Verweigert as e: pruef("fassaden_kette" in str(e), f"3b. ROTE PROBE {was} geaendert -> VERWEIGERT (Gruppe fassaden)")
    # 2b. Werkzeug nach dem Laufstart geaendert -> Code-Stand unbekannt -> nachgezogen
    t_alt = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 3600)); schritte[0]["zeit"] = t_alt
    json.dump(dict(quelle="q", schritte=schritte, lauf_ergebnis=dict(zeit=t_e, rc=0, abbruch="")), open(bp, "w"))
    with contextlib.redirect_stdout(io.StringIO()): sd2 = BS.einfrieren(ziel, repo, W, daten=D)
    S2 = json.load(open(os.path.join(sd2, "stand.json")))
    pruef(S2["stufen"]["bauplan_ortsteine"]["code_stand"] is None and "nach dem Laufstart" in S2["stufen"]["bauplan_ortsteine"]["grund"], "2. Werkzeug nach Laufstart geaendert -> Code-Stand unbekannt")
    try: BS.planen(sd2, "uhr", tl); pruef(False, "2. unbekannter Stand fassaden nicht verweigert")
    except BS.Verweigert: pruef(True, "2. unbekannter Code-Stand (Gruppe fassaden) -> VERWEIGERT")

    # 2c. Code-Stand BEIM STUFENSTART (gesamtkette) schlaegt die mtime-Pruefung: nachtraegliche Aenderung im Arbeitsbaum stoert nicht
    import code_stand as CS
    schritte_c = json.loads(json.dumps(schritte))
    for e in schritte_c:
        if e["stufe"] in ("bauplan_ortsteine", "fassaden_kette"):
            w_ = ["ortsteine.py"] if e["stufe"] == "bauplan_ortsteine" else ["fassaden_kette.py"]; e.update(werkzeuge_lauf=w_, code_stand_fein=CS.code_stand(*w_, wurzel=tl, fein=True))
    schritte_c[0]["zeit"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 1800))
    json.dump(dict(quelle="q", schritte=schritte_c, lauf_ergebnis=dict(zeit=t_e, rc=0, abbruch="")), open(bp, "w"))
    with contextlib.redirect_stdout(io.StringIO()): sd3 = BS.einfrieren(ziel, repo, W, daten=D)
    S3 = json.load(open(os.path.join(sd3, "stand.json")))["stufen"]
    pruef(S3["bauplan_ortsteine"]["code_stand"] and "Stufenstart" in S3["bauplan_ortsteine"]["code_stand_quelle"] and S3["fassaden_kette"]["code_stand"]
          and S3["uhren_wandbild" if "uhren_wandbild" in S3 else "bauplan_uhren"]["code_stand"] is None, "2c. Stand aus dem Stufenstart uebernommen; Stufe ohne Aufzeichnung + spaetere Datei -> unbekannt")
    try: BS.planen(sd3, "uhr", tl)
    except BS.Verweigert as e: pruef(False, f"2c. Stand aus Stufenstart verweigert: {str(e)[:120]}")
    else: pruef(True, "2c. Stand aus Stufenstart planbar (Fassaden gueltig)")
    import gesamtkette as G0
    r_ = G0._code_stand_stufe("bauplan_x", ["python3", "-I", "tools/bauteil_schleife.py", "a"])
    pruef(r_.get("werkzeuge_lauf") == ["bauteil_schleife.py"] and r_.get("code_stand_fein") == CS.code_stand("bauteil_schleife.py", wurzel=HIER, fein=True)
          and G0._code_stand_stufe("bauen_mit_x", ["bash", "tools/bauen_abnehmen.sh"]) == {}, "2c. gesamtkette zeichnet den feinen Code-Stand je Stufe beim Start auf (nicht fuer Bauten)")

    # 3c. code_stand fein: nicht beweisbare Nutzung -> GANZE Datei (rote Proben gegen Aufweichen)
    cs_d = os.path.join(td, "cs"); os.makedirs(cs_d)
    def cs_paar(werkzeug_q, modul_q, alt, neu):
        open(os.path.join(cs_d, "w.py"), "w").write(werkzeug_q); open(os.path.join(cs_d, "m.py"), "w").write(modul_q); _a = CS.code_stand("w.py", wurzel=cs_d, fein=True)
        open(os.path.join(cs_d, "m.py"), "w").write(modul_q.replace(alt, neu)); CS._BAUM.clear(); return _a != CS.code_stand("w.py", wurzel=cs_d, fein=True)
    M_ = "def f():\n    return 1\n\ndef g():\n    return 2\n"
    pruef(not cs_paar("import m\nm.f()\n", M_, "return 2", "return 5"), "3c. Kontrolle: unbenutztes g geaendert -> gleicher Stand")
    for wq, mq, was in (("import m\ngetattr(m, 'f')()\n", M_, "getattr(Modul, ..)"), ("from m import *\nf()\n", M_, "from m import *"), ("import m\nh = m\nh.f()\n", M_, "Modul weitergereicht"),
                        ("import m\nm.f()\n", "def f():\n    return globals()['g']()\n\ndef g():\n    return 2\n", "globals() im erreichten Code"),
                        ("import m\nm.k()\n", M_ + "globals()['k'] = f\n", "Name im Modul nicht definiert"),
                        ("import importlib\nx = importlib.import_module('m')\nx.f()\n", M_, "import_module-Objekt gespeichert")):
        pruef(cs_paar(wq, mq, "return 2", "return 5"), f"3c. ROTE PROBE {was} -> ganze Datei zaehlt (g-Aenderung aendert den Stand)")

    # 9. liste: Staende mit Groesse/Alter, loescht nichts
    alt_ = os.path.join(W, ziel, "teil_uhr_alt"); os.makedirs(alt_); open(os.path.join(alt_, "x.bin"), "wb").write(b"0" * 4096); os.utime(alt_, (time.time() - 72 * 3600,) * 2)
    vor_ = sorted(os.listdir(os.path.join(W, ziel))); Z9 = BS.staende_hinweis(W)
    pruef(any("teil_uhr_alt" in z and "teilbau" in z for z in Z9) and any(z.startswith("HINWEIS: 1 aelter") for z in Z9) and sum("stand " in z for z in Z9) >= 3
          and sorted(os.listdir(os.path.join(W, ziel))) == vor_, f"9. liste: Staende + Teilbau mit Groesse/Alter, Hinweis auf alte, nichts geloescht ({len(Z9)} Zeilen)")

    # 4. entscheid
    TB = dict(P, laufen=set(P["laufen"]), gelaufen=[], seit_bau=False, gebaut=False)
    r1 = BS.entscheid(TB, "bauen_mit_fenstern"); r2 = BS.entscheid(TB, "bauplan_ortsteine"); r3 = BS.entscheid(TB, "bauplan_uhren"); r4 = BS.entscheid(TB, "bauen_mit_bauplan"); r5 = BS.entscheid(TB, "bauen_mit_hoehen")
    pruef(r1 == (0, "") and r2 == (0, "") and r3 is None and r4 is None and r5 == (0, "") and TB["gebaut"] and TB["gelaufen"] == ["bauplan_uhren", "bauen_mit_bauplan"],
          f"4. entscheid: Bau vor/nach Stufe {r1}/{r4}/{r5}, eingefroren {r2}, Familie {r3}")
    pruef(BS.entscheid(TB, "hand_vergleich") is None and BS.entscheid(TB, "konvergenz") == (None, ""), "4. hand_vergleich laeuft immer, Stufe ohne Stand -> rc None")

    # 5. plan_laden
    aus = os.path.join(td, "aus"); os.makedirs(os.path.join(aus, "daten")); pj = os.path.join(td, "plan.json")
    json.dump(dict(P, repo=repo, daten=os.path.join(aus, "daten"), aus=aus), open(pj, "w"))
    pruef(BS.plan_laden(pj, repo, ziel)["ab"] == "bauplan", "5. plan_laden im eigenen Ausgabeordner")
    for falsch, was in ((dict(repo=repo, daten=os.path.join(BS.DATEN, ziel), aus=aus), "Datenordner des vollen Laufs"), (dict(repo=os.path.join(td, "anders"), daten=os.path.join(aus, "daten"), aus=aus), "fremdes Repo")):
        json.dump(dict(P, **falsch), open(pj, "w"))
        try: BS.plan_laden(pj, repo, ziel); pruef(False, f"5. ROTE PROBE {was} nicht verweigert")
        except SystemExit: pruef(True, f"5. ROTE PROBE {was} -> verweigert")

    # 6. gesamtkette im Teilbau
    import gesamtkette as G
    G._TB.clear(); G._TB.update(dict(P, laufen=set(P["laufen"]), gelaufen=[], seit_bau=False, gebaut=False))
    Bk = dict(schritte=[], _pfad=os.path.join(td, "b.json")); lg = os.path.join(td, "k.log")
    with contextlib.redirect_stdout(io.StringIO()):
        rc_e = G.lauf(Bk, "bauplan_ortsteine", ["python3", "-c", "open(%r, 'w').write('x')" % os.path.join(td, "lief")], lg)
        rc_l = G.lauf(Bk, "bauplan_uhren", ["python3", "-c", "print('uhr')"], lg)
    pruef(rc_e == (0, "") and not os.path.exists(os.path.join(td, "lief")) and Bk["schritte"][0].get("eingefroren"), f"6. eingefrorene Stufe nicht gestartet, rc aus dem Stand {rc_e}")
    pruef(rc_l[0] == 0 and "uhr" in rc_l[1] and "bauplan_uhren" in G._TB["gelaufen"], "6. Familienstufe gerechnet")
    alt = os.path.join(td, "vorbauten_auto.json"); open(alt, "w").write("{}"); os.utime(alt, (time.time() - 999, time.time() - 999))
    G.notiz = lambda B_, name, ok, **k: B_["schritte"].append(dict(stufe=name, ok=ok, **k))
    ok_b = G.beleg(Bk, "bauplan_vorbauten", [alt], time.time(), altstand_beiseite=True)
    pruef(ok_b and os.path.exists(alt), "6. beleg: eingefrorene Ausgabe gilt (Existenz), NICHT beiseite")
    ok_b2 = G.beleg(Bk, "bauplan_uhren", [alt], time.time(), altstand_beiseite=True)
    pruef(not ok_b2 and not os.path.exists(alt), "6. ROTE PROBE beleg: gerechnete Stufe ohne frische Ausgabe bleibt rot + beiseite")
    G._TB.clear()

    # 7. bestand_tor --nur_zonen --teilbau (ohne GPU: --messung)
    import bestand_tor as BT
    BT.DATEN_WURZEL = os.path.join(td, "bestand_daten")
    od = os.path.join(td, "modelle", "obj_tb"); os.makedirs(os.path.join(od, "audit")); stl = os.path.join(td, "m.stl"); open(stl, "wb").write(b"solid x\nendsolid x\n")
    op = os.path.join(od, "objekt.json"); json.dump(dict(generator="true", stl=stl), open(op, "w")); bpb = os.path.join(od, "bestand", "bestand.json"); apb = os.path.join(od, "audit", "bestand_tor.json")
    FOTOS = [f"foto{i}" for i in range(8)]; rng = np.random.default_rng(5)
    mk = lambda w: dict(teile={z: {f: dict(praez=round(float(x), 4), recall=round(float(x), 4)) for f, x in zip(FOTOS, np.clip(m + rng.normal(0, 0.02, 8), 0.01, 0.99))} for z, m in w.items()})
    def bt(werte, *zus):
        mj = os.path.join(td, "m%d.json" % len(os.listdir(td))); json.dump(mk(werte), open(mj, "w"))
        with contextlib.redirect_stdout(io.StringIO()): return BT.main([op, "--stl", stl, "--messung", mj] + list(zus))
    bt({"uhr_f00": 0.5, "vorbau_f00": 0.6}); bt({"uhr_f00": 0.5, "vorbau_f00": 0.6})           # Bestand anlegen (voller Lauf)
    roh = open(bpb, "rb").read()
    rc = bt({"uhr_f00": 0.8, "vorbau_f00": 0.2}, "--nur_zonen", "uhr_", "--teilbau", "uhr"); J = json.load(open(apb))
    pruef(rc == 0 and set(J["zonen"]) == {"uhr_f00"} and J.get("teilbau", {}).get("bauteil") == "uhr" and open(bpb, "rb").read() == roh,
          f"7. Teilbau: nur Zone uhr_f00 geurteilt (vorbau schlechter, aber nicht Teil), Bestand bitgleich, Marke (rc {rc})")
    rc = bt({"uhr_f00": 0.3, "vorbau_f00": 0.6}, "--nur_zonen", "uhr_", "--teilbau", "uhr"); J = json.load(open(apb))
    pruef(rc == BT.RC_RUECKSCHRITT and any(r.startswith("uhr_f00") for r in J["rueckschritt"]) and open(bpb, "rb").read() == roh, f"7. ROTE PROBE Uhr schlechter -> rc {rc}, Bestand bitgleich")

    # 8. merge_sperre
    env = dict(os.environ, RCPARK_MERGE_SPERRE_WURZEL=os.path.join(td, "modelle"))
    json.dump(dict(zeit="x", rueckschritt=[], teilbau=dict(bauteil="uhr")), open(apb, "w"))
    r = subprocess.run(["bash", os.path.join(HIER, "merge_sperre.sh"), "obj_tb"], capture_output=True, text=True, env=env)
    pruef(r.returncode == 1 and "TEILBAU" in r.stdout, f"8. merge_sperre: Teilbau-Bericht ohne Rueckschritt -> GESPERRT (Exit {r.returncode})")
    json.dump(dict(zeit="x", rueckschritt=[]), open(apb, "w"))
    dj = os.path.join(od, "audit", "bestand_diff.json"); J_ = json.load(open(dj)); pruef(bool(J_.get("teilbau")), "8. auch bestand_diff.json des Teilbaus traegt die Marke")
    J_.pop("teilbau"); json.dump(J_, open(dj, "w"))
    r = subprocess.run(["bash", os.path.join(HIER, "merge_sperre.sh"), "obj_tb"], capture_output=True, text=True, env=env)
    pruef("TEILBAU" not in r.stdout and "ohne Rueckschritt" in r.stdout, f"8. Gegenprobe: voller Lauf ohne Rueckschritt -> frei fuer diesen Bericht (Exit {r.returncode})")
finally:
    shutil.rmtree(td, ignore_errors=True)
print("FEHLER:", len(FEHLER)) if FEHLER else print("test_bauteil_schleife: alle Pruefungen bestanden")
sys.exit(1 if FEHLER else 0)
