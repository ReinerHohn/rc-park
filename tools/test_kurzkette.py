#!/usr/bin/env python3
"""Test tools/kurzkette.py (Sperre) + Einbau in tools/job_start.sh (30.11.2026, Irrfahrt-Bericht 2 B; < 10 s, startet keinen Dienst, rechnet nichts).
  A ROT-Probe: kein Kurzketten-Ergebnis zum HEAD -> Sperre rc 8; ROTES Ergebnis -> 8; Ergebnis zu einem ANDEREN Commit -> 8; uncommittete Aenderung unter tools/ -> 8.
  B gruenes Ergebnis zum HEAD -> rc 0; Notausstieg RCPARK_KURZKETTE_NOTAUS -> rc 0 + Zeile in notaus.log.
  C job_start.sh: volle Kette (gesamtkette.py) ohne Ergebnis -> Exit 7 'LANGLAUF GESPERRT' vor jeder Buchung; Teilbau (--teilbau) wird nicht gesperrt
    (endet hier an der Warteschlange, Exit 6).
  D Kurzkette prueft im Lauf: Commit sauber, referenz_hand, STL neuer als Start, Bauweise >= Stand, Bestand-Tor, Handvergleich, Dauer (Quelltext-Pruefung);
    bestand_tor --max_fotos nur mit --teilbau; gesamtkette reicht RCPARK_BESTAND_MAX_FOTOS nur im Teilbau weiter.
  H (04.12.2026, KET54) gepaarter Stand-Bezug: F1-Rueckschritt, den das Stand-STL mit denselben Fotos schon hat, ist GEERBT (Warnung, nicht rot); echter neuer
    bleibt rot; kaputte Gegenmessung -> rot + Warnung (kein stiller Freispruch). Rot am alten Code (auswerten ohne stand_fn).
  I (04.12.2026, M5 Sperre ohne Fehlanreiz) Befundstatus 'geduldet' bis + Zitat: ECHTER FALL TOR63/71/72 14:02 sperrt, 14:05 geduldet bis 2026-12-06 frei,
    07.12. abgelaufen sperrt wieder; ohne Zitat / Zitat ohne Datum / ohne bis sperrt; quelle 'rot' sperrt wie 'tor'; in_arbeit sperrt weiter."""
import os, sys, json, subprocess
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from pfade import temp_ordner

F = 0
OHNE_BL = lambda c: ([], {})     # Bestenliste-Tor (rendert alle Kameras) hier gespielt; eigener Test tools/test_bestenliste_tor.py


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def git(r, *a):
    return subprocess.run(["git", "-C", r, *a], capture_output=True, text=True, env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                                                                                      GIT_COMMITTER_EMAIL="t@t"))


def main():
    d = temp_ordner("test_kurzkette_"); repo = os.path.join(d, "repo"); W = os.path.join(d, "wurzel"); os.makedirs(os.path.join(repo, "tools"))
    open(os.path.join(repo, "tools", "x.py"), "w").write("A = 1\n"); git(repo, "init", "-q"); git(repo, "add", "-A"); git(repo, "commit", "-q", "-m", "a")
    os.environ["RCPARK_KURZKETTE_WURZEL"] = W; os.environ.pop("RCPARK_KURZKETTE_NOTAUS", None)
    import kurzkette as KK
    head = KK.codestand(repo)["head"]
    rc, t = KK.sperre(repo, W); pruef(rc == KK.RC_SPERRE and "kein Kurzketten-Ergebnis" in t, f"A ROT-Probe ohne Ergebnis: rc {rc}")
    os.makedirs(os.path.join(W, "ergebnisse"))
    json.dump(dict(gruen=False, rot=["BESTAND RUECKSCHRITT: uhr_f00"]), open(KK.ergebnis_pfad(head, W), "w"))
    rc, t = KK.sperre(repo, W); pruef(rc == KK.RC_SPERRE and "ROT" in t, f"A ROT-Probe rotes Ergebnis: rc {rc}")
    json.dump(dict(gruen=True, rot=[]), open(KK.ergebnis_pfad("0" * 40, W), "w"))
    os.remove(KK.ergebnis_pfad(head, W)); rc, _ = KK.sperre(repo, W); pruef(rc == KK.RC_SPERRE, f"A ROT-Probe Ergebnis nur zu anderem Commit: rc {rc}")
    json.dump(dict(gruen=True, rot=[], zeit="x", dauer_min=6.1), open(KK.ergebnis_pfad(head, W), "w"))
    rc, t = KK.sperre(repo, W); pruef(rc == 0 and "gruen" in t, f"B gruenes Ergebnis zum HEAD: rc {rc}")
    # Rueckschritt-Sperre (Nutzer 01.12.: "Alle Rueckschritte muessen bearbeitet werden. Erst dann darf ein neuer Loop laufen.")
    bf = os.path.join(d, "befunde.json"); lang = "RUECKSCHRITT 1201a: BAUTEIL linie_band f00 (Nord, u +3.98, z 2.73) fehlt gegenueber Bestand " + "x" * 300
    def befunde(st): json.dump(dict(befunde=[dict(id="TOR1", quelle="tor", status=st, text=lang), dict(id="B1", quelle="blindpruefer", status="offen", text="y")]), open(bf, "w"))
    os.environ["RCPARK_BEFUNDE"] = bf
    for st in ("offen", "in_arbeit"):
        befunde(st); rc, t = KK.sperre(repo, W)
        pruef(rc == KK.RC_SPERRE and "RUECKSCHRITT-SPERRE" in t and lang in t, f"A ROT-Probe Tor-Befund '{st}' sperrt, Zeile ungekuerzt: rc {rc}")
    os.environ["RCPARK_KURZKETTE_NOTAUS"] = "Test"; rc, t = KK.sperre(repo, W); os.environ.pop("RCPARK_KURZKETTE_NOTAUS")
    pruef(rc == KK.RC_SPERRE and "RUECKSCHRITT-SPERRE" in t, f"A ROT-Probe Notausstieg umgeht Rueckschritt-Sperre nicht: rc {rc}")
    # Nutzer-Ausnahme je ID (04.12.): nur benannte ID + Zitat, andere IDs / ohne Zitat sperren weiter
    befunde("offen")
    for wert, frei, txt in (("TOR1|Nutzer 04.12.: Lauf starten", True, "benannte ID + Zitat gibt frei"),
                            ("TOR1|", False, "ROT-Probe ohne Zitat sperrt"),
                            ("TOR9|Nutzer 04.12.: Lauf starten", False, "ROT-Probe andere ID sperrt")):
        os.environ["RCPARK_RUECKSCHRITT_GEDULDET"] = wert; rc, t = KK.sperre(repo, W); os.environ.pop("RCPARK_RUECKSCHRITT_GEDULDET")
        pruef((rc == 0) == frei, f"{'B' if frei else 'A'} Geduldet {txt}: rc {rc}")
    pruef("RUECKSCHRITT GEDULDET" in open(os.path.join(W, "notaus.log")).read(), "B Duldung steht in notaus.log")
    for st in ("gebaut", "widerlegt"):
        befunde(st); rc, t = KK.sperre(repo, W); pruef(rc == 0, f"B Tor-Befund '{st}' (Nicht-Tor-Befund offen) gibt frei: rc {rc}")
    # I M5 (04.12.2026, Plan .claude/auftraege/rote_meldungen_plan.md U8 Fehlanreiz): Befundstatus 'geduldet' mit bis + Nutzerzitat statt Variable je Lauf;
    #   quelle 'rot' (Rot-Sammler M1) sperrt wie 'tor'. ECHTER FALL: 14:02 sperrten TOR63/TOR71/TOR72, 14:05 Nutzer "Dulden, Lauf A starten".
    import datetime as _dt
    zt = lambda *a: _dt.datetime(*a).astimezone()
    zitat = '04.12.2026 14:05 "Dulden, Lauf A starten"'

    def sp(liste, zeit):
        json.dump(dict(befunde=liste), open(bf, "w"))
        try: return KK.sperre(repo, W, zeit=zeit)
        except TypeError: return KK.sperre(repo, W)          # alter Code ohne zeit: Uhrzeit jetzt (rote Probe am alten Stand bleibt aussagekraeftig)

    def echt(st, **kw):
        return [dict(id=i, quelle="tor", status=st, text=f"RUECKSCHRITT {i} (Lauf 1204a)", erstellt="2026-12-04T13:33+01:00", **kw) for i in ("TOR63", "TOR71", "TOR72")]
    rc, t = sp(echt("offen"), zt(2026, 12, 4, 14, 2))
    pruef(rc == KK.RC_SPERRE and all(i in t for i in ("TOR63", "TOR71", "TOR72")) and "--status geduldet" in t,
          f"I ECHTER FALL 14:02 ohne Duldung: TOR63/71/72 sperren wie heute, Zeile nennt den Duldungsbefehl: rc {rc}")
    rc, t = sp(echt("geduldet", bis="2026-12-06", zitat=zitat), zt(2026, 12, 4, 14, 5))
    pruef(rc == 0, f"I ECHTER FALL 14:05 TOR63/71/72 geduldet bis 2026-12-06 mit Nutzerzitat -> Langlauf frei: rc {rc} {t[:120]}")
    rc, t = sp(echt("geduldet", bis="2026-12-06", zitat=zitat), zt(2026, 12, 6, 23, 59))
    pruef(rc == 0, f"I geduldet gilt einschliesslich des bis-Tages (06.12. 23:59): rc {rc}")
    rc, t = sp(echt("geduldet", bis="2026-12-06", zitat=zitat), zt(2026, 12, 7, 0, 1))
    pruef(rc == KK.RC_SPERRE and t.count("GEDULDET ABGELAUFEN") == 3 and "bis 2026-12-06" in t, f"I ROT-Probe abgelaufene Duldung (07.12.) sperrt wieder mit klarer Zeile: rc {rc}")
    rc, t = sp(echt("geduldet", bis="2026-12-06"), zt(2026, 12, 4, 14, 5))
    pruef(rc == KK.RC_SPERRE, f"I ROT-Probe geduldet ohne Zitat sperrt: rc {rc}")
    rc, t = sp(echt("geduldet", bis="2026-12-06", zitat="Dulden, Lauf A starten"), zt(2026, 12, 4, 14, 5))
    pruef(rc == KK.RC_SPERRE, f"I ROT-Probe geduldet mit Zitat ohne Datum sperrt: rc {rc}")
    rc, t = sp(echt("geduldet", zitat=zitat), zt(2026, 12, 4, 14, 5))
    pruef(rc == KK.RC_SPERRE, f"I ROT-Probe geduldet ohne bis sperrt: rc {rc}")
    rot_b = dict(id="ROT1", quelle="rot", status="offen", text="FREIRAUM vorbau_f00 dauerrot seit 1130d", erstellt="2026-12-04T13:47+01:00", kennungen=["vorbau_f00"])
    rc, t = sp([rot_b], zt(2026, 12, 4, 14, 5))
    pruef(rc == KK.RC_SPERRE and "ROT1" in t, f"I ROT-Probe quelle 'rot' (Rot-Sammler M1) ohne Entscheidung sperrt: rc {rc}")
    rc, t = sp([dict(rot_b, status="geduldet", bis="2026-12-06", zitat=zitat)], zt(2026, 12, 4, 14, 5))
    pruef(rc == 0, f"I quelle 'rot' geduldet -> frei: rc {rc}")
    rc, t = sp([dict(rot_b, status="geduldet", bis="2026-12-06", zitat=zitat)] + echt("in_arbeit"), zt(2026, 12, 4, 14, 5))
    pruef(rc == KK.RC_SPERRE and "ROT1" not in t and "TOR71" in t, f"I in_arbeit sperrt den Langlauf weiter (nur die Duldung ist eine Entscheidung): rc {rc}")
    os.environ.pop("RCPARK_BEFUNDE")
    open(os.path.join(repo, "tools", "x.py"), "a").write("B = 2\n")
    rc, t = KK.sperre(repo, W); pruef(rc == KK.RC_SPERRE and "uncommittete" in t, f"A ROT-Probe uncommittete Aenderung unter tools/: rc {rc}")
    pruef(KK.codestand(repo)["geaendert"] == ["tools/x.py"], f"A Dateiname vollstaendig (Porcelain nicht gestrippt): {KK.codestand(repo)['geaendert']}")
    os.environ["RCPARK_KURZKETTE_NOTAUS"] = "Test"; rc, t = KK.sperre(repo, W); os.environ.pop("RCPARK_KURZKETTE_NOTAUS")
    pruef(rc == 0 and "NOTAUSSTIEG" in t and "Test" in open(os.path.join(W, "notaus.log")).read(), "B Notausstieg nur mit Variable, Zeile in notaus.log")
    git(repo, "checkout", "-q", "--", "tools")
    open(os.path.join(repo, "tools", "INDEX.md"), "w").write("erzeugt\n")
    pruef(KK.codestand(repo)["sauber"], "B erzeugte Doku (*.md) unter tools/ macht den Codestand nicht schmutzig")
    env = dict(os.environ, JOB_OHNE_GPU_SPERRE="1", RCPARK_DATEN_MIN_GB="0", RCPARK_PLATZ_TOR="test_ersetzt", JOB_RAM_MB="9000", JOB_WARTESCHLANGE="ablehnen", RCPARK_WS_AKTIV="a=schwer,b=schwer,k=kette")
    os.remove(KK.ergebnis_pfad(head, W))
    r = subprocess.run(["bash", os.path.join(T, "job_start.sh"), "_test_kk", "/dev/null", "python3", os.path.join(repo, "tools", "gesamtkette.py"), "q"], cwd=d,
                       capture_output=True, text=True, env=env, timeout=60)
    pruef(r.returncode == 7 and "LANGLAUF GESPERRT" in r.stdout, f"C job_start.sh volle Kette ohne Ergebnis: Exit {r.returncode} {r.stdout.strip()[-100:]}")
    r = subprocess.run(["bash", os.path.join(T, "job_start.sh"), "_test_kk", "/dev/null", "python3", os.path.join(repo, "tools", "gesamtkette.py"), "q", "--teilbau", "p.json"], cwd=d,
                       capture_output=True, text=True, env=env, timeout=60)
    pruef(r.returncode == 6 and "LANGLAUF GESPERRT" not in r.stdout, f"C Teilbau nicht gesperrt (Exit {r.returncode} = Warteschlange)")
    src = open(os.path.join(T, "kurzkette.py")).read()
    pruef(all(t_ in src for t_ in ("referenz_hand.json fehlt", "STL nicht neu gebaut", "BAUWEISE gesunken", "BESTAND RUECKSCHRITT NEU", "Handvergleich nicht gelaufen",
                                    "Codestand waehrend des Laufs geaendert", "zu langsam", "Codestand nicht committet")), "D Kurzkette prueft Commit, referenz_hand, STL, Bauweise, Bestand, Hand, Dauer")
    st_ = ["fenster_tuer_f04 F1 0.727->0.282", "BAUTEIL fenster f01 (Sued, u -3.05, z 34.33, 0.38 x 0.95 m) fehlt gegenueber Bestand", "EINGANG f02_wand:kantenpunkte 50153->23937"]
    gleich = ["fenster_tuer_f04 F1 0.792->0.269", "BAUTEIL fenster f01 (Sued, u -3.05, z 34.33, 0.38 x 0.95 m) fehlt gegenueber Bestand", "EINGANG f02_wand:kantenpunkte 50153->20000"]
    pruef(KK.neue_rueckschritte(gleich, st_) == [], "E geerbte Rueckschritte des Standes (Lauf 1130b) sperren nicht")
    nr = KK.neue_rueckschritte(gleich + ["uhr_f00 F1 0.80->0.40", "BAUTEIL fenster f03 (West, u +4.32) fehlt gegenueber Bestand"], st_)
    nr2 = KK.neue_rueckschritte(["fenster_tuer_f04 F1 0.792->0.150"], st_)
    pruef(len(nr) == 2 and len(nr2) == 1, f"E ROT-Probe: neuer Rueckschritt / tieferer F1 als im Stand -> rot ({len(nr)}, {len(nr2)})")
    bt = open(os.path.join(T, "bestand_tor.py")).read(); gk = open(os.path.join(T, "gesamtkette.py")).read()
    pruef("if a.max_fotos and TB_:" in bt and 'if tb and env.get("RCPARK_BESTAND_MAX_FOTOS")' in gk, "D wenige Fotos nur im Teilbau (bestand_tor --max_fotos, gesamtkette)")
    # F SAMMEL: Zweige auf dem Mini-Repo, gespielter Lauf (Zonenmass aus dem Code-Stand) - schlechter Zweig faellt raus, guter bleibt, nicht anwendbarer faellt raus,
    #   Commit@pfad nimmt nur diese Datei (b.txt ohne die schlechte f1.json)
    open(os.path.join(repo, "tools", "f1.json"), "w").write('{"z1": 0.60, "z2": 0.50}'); git(repo, "add", "-A"); git(repo, "commit", "-q", "-m", "basis")
    git(repo, "checkout", "-q", "-b", "zweige")
    open(os.path.join(repo, "tools", "f1.json"), "w").write('{"z1": 0.75, "z2": 0.50}'); git(repo, "commit", "-qam", "gut"); gut = git(repo, "rev-parse", "HEAD").stdout.strip()
    git(repo, "checkout", "-q", "HEAD~1"); git(repo, "checkout", "-q", "-b", "zweige2")
    open(os.path.join(repo, "tools", "f1.json"), "w").write('{"z1": 0.60, "z2": 0.20}'); open(os.path.join(repo, "tools", "b.txt"), "w").write("x\n")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "schlecht"); schlecht = git(repo, "rev-parse", "HEAD").stdout.strip()
    git(repo, "checkout", "-q", "HEAD~1")
    n_ = [0]

    def lauf_fn(ziel, stand, r, fotos, stufen, wurzel, ziel_min):
        n_[0] += 1; aus = os.path.join(d, f"aus{n_[0]}"); A = os.path.join(aus, "repo", "modelle", ziel, "audit"); os.makedirs(A)
        f = json.load(open(os.path.join(r, "tools", "f1.json")))
        json.dump(dict(zonen={z: dict(neu=v, se=0.02, n=3) for z, v in f.items()}), open(os.path.join(A, "bestand_tor.json"), "w"))
        return dict(aus=aus, ziel=ziel, rot=[], bauweise=dict(neu=10), stand=stand, fotos_je_zone=fotos)
    S = KK.sammel(stufen_pruefen=False, ziel="obj", zweige=[("gut", [gut]), ("schlecht", [schlecht]), ("kaputt", ["0" * 40]), ("nur_b", [schlecht + "@tools/b.txt"])], stand=d, basis=repo, wurzel=W, lauf_fn=lauf_fn)
    Rz = {r["name"]: r for r in S["zweige"]}
    pruef(S["bleiben"] == ["gut", "nur_b"] and sorted(S["raus"]) == ["kaputt", "schlecht"] and Rz["gut"]["zonen"]["z1"]["urteil"] == "besser"
          and Rz["schlecht"]["zonen"]["z2"]["urteil"] == "schlechter", f"F SAMMEL ROT-Probe: bleiben {S['bleiben']}, raus {S['raus']} {[r['gruende'][:1] for r in S['zweige']]}")
    pruef("wt_" not in git(repo, "worktree", "list").stdout, "F temporaere Worktrees entfernt")
    # G FLIESSBAND: Messung von Zweig N laeuft, waehrend Zweig N+1 baut (gespielter Bau 0,4 s / Messung 0,4 s); gleiche Urteile wie nacheinander, schneller
    import time as _t
    spur = []

    def bau_fn(ziel, stand, r, fotos, stufen, wurzel, ziel_min):
        a = _t.time(); _t.sleep(0.4); E_ = lauf_fn(ziel, stand, r, fotos, stufen, wurzel, ziel_min); spur.append(("bau", a, _t.time())); return E_

    def mess_fn(ctx):
        a = _t.time(); _t.sleep(0.4); spur.append(("mess", a, _t.time())); return ctx
    zw_ = [("gut", [gut]), ("schlecht", [schlecht]), ("gut2", [gut])]
    t_ = _t.time(); S2 = KK.sammel(stufen_pruefen=False, ziel="obj", zweige=zw_, stand=d, basis=repo, wurzel=W, bau_fn=bau_fn, mess_fn=mess_fn, basis_commit="HEAD"); dt_band = _t.time() - t_
    spur_b = list(spur); spur.clear()
    t_ = _t.time(); S3 = KK.sammel(stufen_pruefen=False, ziel="obj", zweige=zw_, stand=d, basis=repo, wurzel=W, bau_fn=bau_fn, mess_fn=mess_fn, basis_commit="HEAD", fliessband=False,
                                   lauf_fn=lambda *a: mess_fn(bau_fn(*a))); dt_seq = _t.time() - t_
    ueber = any(m[0] == "mess" and b[0] == "bau" and m[1] < b[2] and b[1] < m[2] for m in spur_b for b in spur_b)
    pruef(ueber and S2["bleiben"] == S3["bleiben"] == ["gut", "gut2"] and S2["raus"] == S3["raus"] == ["schlecht"] and dt_band < dt_seq - 0.5 and S2["fliessband"],
          f"G FLIESSBAND: Messung ueberlappt den naechsten Bau ({ueber}), Urteile gleich ({S2['bleiben']} / {S3['bleiben']}), {dt_band:.1f} s statt {dt_seq:.1f} s")
    ks = open(os.path.join(T, "kurzkette.py")).read()
    pruef('"OHNE_BESTAND_TOR": "1"} if getrennt' in ks and 'env.get("OHNE_BESTAND_TOR") != "1"' in gk and "--max_fotos" in ks,
          "G getrennt: Kette baut ohne Bestand-Tor (gesamtkette kennt OHNE_BESTAND_TOR), auswerten() misst mit denselben Argumenten")
    # H GEPAARTER STAND-BEZUG (04.12.2026, KET54): Stand stand_20261201_221443 hatte fenster_tuer_f04 im vollen Lauf (8 Fotos) als MESSARTEFAKT -> nicht in seiner
    #   Rueckschritt-Liste; Kurzkette (3 Fotos) 0,756 -> 0,579 galt als NEU, obwohl das Stand-STL mit denselben 3 Fotos 0,608 misst (geerbt, kein Commit-Rueckschritt).
    try:
        ok_h = (KK.neue_rueckschritte(["fenster_tuer_f04 F1 0.756->0.579"], [], gepaart={"fenster_tuer_f04": 0.6076}) == []
                and KK.neue_rueckschritte(["fenster_tuer_f04 F1 0.756->0.579"], [], gepaart={"fenster_tuer_f04": 0.70}) == ["fenster_tuer_f04 F1 0.756->0.579"]
                and KK.neue_rueckschritte(["fenster_tuer_f04 F1 0.756->0.579"], ["fenster_tuer_f04 F1 0.727->0.65"], gepaart={"fenster_tuer_f04": 0.70}) != [])
    except TypeError as ex: ok_h = False; print("  (alter Code: neue_rueckschritte ohne gepaart:", ex, ")")
    pruef(ok_h, "H neue_rueckschritte: gepaarte Stand-Messung entscheidet (0,608 -> geerbt; 0,70 -> NEU, auch gegen eine mildere 8-Foto-Liste)")

    def ctx_h(name):
        H = os.path.join(d, name); A = os.path.join(H, "repo", "modelle", "obj", "audit"); os.makedirs(A); t0 = __import__("time").time() - 5
        open(os.path.join(H, "kurzkette.log"), "w").write("ERGEBNIS DES TEILBAUS: test\n")
        stl = os.path.join(H, "repo", "modelle", "stl", "obj_1-87.stl"); os.makedirs(os.path.dirname(stl)); open(stl, "wb").write(b"x")
        json.dump(dict(x=61, N=75), open(os.path.join(A, "bauweise_bilanz.json"), "w")); json.dump(dict(x=61, N=75), open(os.path.join(H, "bz.json"), "w"))
        json.dump(dict(rueckschritt=["fenster_tuer_f04 F1 0.756->0.579"], zonen={"fenster_tuer_f04": dict(urteil="RUECKSCHRITT", alt=0.756, neu=0.579)}),
                  open(os.path.join(A, "bestand_tor.json"), "w"))
        json.dump({}, open(os.path.join(A, "hand_vergleich.json"), "w"))
        return dict(ziel="obj", stand=d, repo=repo, fotos=3, wurzel=os.path.join(d, "w_" + name), ziel_min=60, t0=t0, rot=[], C0=KK.codestand(repo),
                    P=dict(laufen=[], veraltet=[], zonen=["fenster_tuer_f04"], daten=H, bauteil="kurzkette"), BT_stand=[], aus=H, bz=os.path.join(H, "bz.json"),
                    R=os.path.join(H, "repo"), stl=stl, rk=6, t_k=1, t_kopie=1, getrennt=False, env=dict(os.environ))
    erg_h = {}
    for nm_, fn_ in (("geerbt", lambda c, z: ({"fenster_tuer_f04": 0.6076}, None)), ("neu", lambda c, z: ({"fenster_tuer_f04": 0.70}, None)),
                     ("kaputt", lambda c, z: ({}, "Stand-Gegenmessung rc 1 ohne Bericht"))):
        try: erg_h[nm_] = KK.auswerten(ctx_h("h_" + nm_), stand_fn=fn_, besten_fn=OHNE_BL)
        except TypeError as ex: erg_h[nm_] = dict(gruen=None, rot=[f"TypeError {ex}"], warnung=[])
    g_, n_h, k_ = erg_h["geerbt"], erg_h["neu"], erg_h["kaputt"]
    pruef(g_["gruen"] is True and any(w.startswith("GEERBT") and "0.608" in w for w in g_["warnung"]),
          f"H ROT-Probe Fall KET54: geerbter Tuer-Rueckschritt (Stand-STL gleiche Fotos 0,608) sperrt nicht, bleibt als WARNUNG sichtbar ({g_['rot'][:1]}, {g_['warnung'][:1]})")
    pruef(n_h["gruen"] is False and any("RUECKSCHRITT NEU" in r for r in n_h["rot"]), f"H echter neuer Rueckschritt (Stand-STL 0,70) bleibt ROT ({n_h['rot'][:1]})")
    pruef(k_["gruen"] is False and any("STAND-GEGENMESSUNG fehlgeschlagen" in w for w in k_["warnung"]), f"H Gegenmessung kaputt -> kein stiller Freispruch ({k_['rot'][:1]})")
    # I STUFEN-ABSTURZ (07.12.2026, KET107): Lauf kurz2 (kurz_20261207_024858) meldete GRUEN, obwohl bauen_mit_wolkenkoerpern und bauen_mit_hoehen mit rc 1
    #   abstuerzten (KeyError 'd' in bauteile.korrekturen_aus_json). gesamtkette faengt den Absturz ab (Bericht ok=False, Log 'FEHLER: Python-Absturz', kein
    #   Wort 'Traceback'), endet mit rc 4 (= 'rote Stufe', zaehlt als gut), und das STL stammte von der FRUEHEREN Baustufe bauen_mit_fenstern (nach dem Start
    #   geschrieben -> 'STL neuer als Start' bestand). Erwartet: ROT mit Stufennamen + 'STL Altstand'; Gegenprobe ohne Absturz bleibt GRUEN.
    import time as _ti

    def ctx_i(name, absturz):
        c = ctx_h(name); t0 = c["t0"]; c["rk"] = 4
        c["BT_stand"] = ["fenster_tuer_f04 F1 0.756->0.579"]                      # Rueckschritt geerbt -> ohne Absturz waere der Lauf gruen
        s_alt = t0 + 1; os.utime(c["stl"], (s_alt + 1, s_alt + 1))                   # STL von bauen_mit_fenstern (nach dem Start)
        S = [dict(stufe="LAUF_START", zeit=_ti.strftime("%Y-%m-%d %H:%M:%S", _ti.localtime(int(t0) + 1))),
             dict(stufe="bauen_mit_fenstern", rc=0, ok=True, sekunden=60, start=round(s_alt, 1)),
             dict(stufe="bauen_mit_zylinder_oeffnungen", ok=True, eingefroren=True, rc_voll=0)]
        if absturz:
            S += [dict(stufe="bauen_mit_wolkenkoerpern", rc=1, ok=False, sekunden=53, start=round(s_alt + 3, 1),
                       fehler="Bau/Abnahme lief nicht bis zur Ergebniszeile (Generator abgestuerzt oder vom System beendet?) - rc 1 heisst hier NICHT 'nur Pruefstand rot'"),
                  dict(stufe="bauen_mit_hoehen", rc=1, ok=False, sekunden=44, start=round(s_alt + 3.5, 1), fehler="Python-Absturz: KeyError: 'd'")]
            open(c["aus"] + "/kurzkette.log", "w").write("[03:14:29] bauen_mit_wolkenkoerpern: bash tools/bauen_abnehmen.sh obj\n    FEHLER: Python-Absturz: KeyError: 'd'\n"
                                                         "ERGEBNIS DES TEILBAUS: 3 NICHT in Ordnung: bauen_mit_wolkenkoerpern, bauen_mit_hoehen\n")
        json.dump(dict(schritte=S), open(os.path.join(c["P"]["daten"], "gesamtkette_bericht.json"), "w"))
        return c
    try: e_a = KK.auswerten(ctx_i("i_absturz", True), besten_fn=OHNE_BL); e_g = KK.auswerten(ctx_i("i_gut", False), besten_fn=OHNE_BL)
    except Exception as ex: e_a = e_g = dict(gruen=None, rot=[f"{type(ex).__name__} {ex}"], warnung=[])
    ra = " | ".join(e_a["rot"])
    pruef(e_a["gruen"] is False and "bauen_mit_wolkenkoerpern" in ra and "bauen_mit_hoehen" in ra and "STUFE ABGESTUERZT" in ra,
          f"I ROT-Probe Fall KET107: abgestuerzte Baustufen (rc 1, gesamtkette rc 4) -> ROT mit Stufennamen ({ra[:300]})")
    pruef(e_a["gruen"] is False and "STL ALTSTAND" in ra and "bauen_mit_hoehen" in ra.split("STL ALTSTAND")[-1][:200],
          "I STL von frueherer Baustufe (nach dem Start, aber vor der letzten Baustufe) -> 'STL ALTSTAND' mit Name der letzten Baustufe")
    pruef(e_g["gruen"] is True, f"I Gegenprobe ohne Absturz (STL nach der letzten Baustufe geschrieben) bleibt GRUEN ({e_g['rot'][:2]})")
    # J STILLER EINGABEVERLUST (08.12.2026, Kurzlauf kurz_20261208_120747: dach_punkte 608/1286 ohne Himmelsmaske): Tor stille-eingabe-verlust liest
    #   <R>/modelle/<ziel>/audit/eingabe_zaehlung.json und erscheint in kurzkette_ergebnis.json als WARNUNG-Liste (noch kein Rot-Kriterium).
    #   Eintraege von vor dem Start (kopierter Stand) zaehlen nicht; fehlende Zaehl-JSON = WARNUNG 'KEIN URTEIL', nie still.
    c_j = ctx_h("j_verlust"); A_j = os.path.join(c_j["R"], "modelle", "obj", "audit")
    jetzt = _ti.strftime("%Y-%m-%d %H:%M:%S")
    json.dump(dict(stellen={"dach_punkte.kameras_laden": dict(name="dach_punkte.kameras_laden", was="Kameras", erwartet=1286, gefunden=678, verlust=608,
                                                              anteil=0.4728, schwelle=0.05, rot=True, grund="ohne Himmelsmaske", zeit=jetzt),
                            "alt.stelle": dict(name="alt.stelle", erwartet=10, gefunden=1, verlust=9, anteil=0.9, schwelle=0.05, rot=True, zeit="2026-01-01 00:00:00")}),
              open(os.path.join(A_j, "eingabe_zaehlung.json"), "w"))
    try: e_j = KK.auswerten(c_j, stand_fn=lambda c, z: ({"fenster_tuer_f04": 0.6076}, None), besten_fn=OHNE_BL); e_k = KK.auswerten(ctx_h("j_ohne"), stand_fn=lambda c, z: ({"fenster_tuer_f04": 0.6076}, None), besten_fn=OHNE_BL)
    except Exception as ex: e_j = e_k = dict(gruen=None, rot=[f"{type(ex).__name__} {ex}"], warnung=[])
    wj = " | ".join(e_j.get("warnung") or []); ev = e_j.get("eingabeverlust") or {}
    pruef(e_j["gruen"] is True and "EINGABEVERLUST" in wj and "dach_punkte.kameras_laden" in wj and "alt.stelle" not in wj,
          f"J Eingabeverlust erscheint als WARNUNG (nicht ROT), alter Eintrag ignoriert ({e_j['rot'][:1]}, {wj[:200]})")
    pruef(ev.get("rc") == 1 and ev.get("rot_namen") == ["dach_punkte.kameras_laden"] and ev.get("alt") == 1,
          f"J kurzkette_ergebnis.json hat Feld eingabeverlust (rc 1, rot_namen, alt 1): {ev}")
    wk = " | ".join(e_k.get("warnung") or [])
    pruef(e_k["gruen"] is True and "stille-eingabe-verlust" in wk and "KEIN URTEIL" in wk and (e_k.get("eingabeverlust") or {}).get("rc") == 2,
          f"J ohne Zaehl-JSON: WARNUNG KEIN URTEIL, nie still ({wk[:200]})")
    print(f"test_kurzkette: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
