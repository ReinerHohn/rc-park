#!/usr/bin/env python3
"""Test M5 'Sperre ohne Fehlanreiz' (04.12.2026, Plan .claude/auftraege/rote_meldungen_plan.md U8/M5): Befundstatus 'geduldet' in tools/befund_status.py und
dieselbe Entscheidung in tools/merge_sperre.sh. Synthetisch, < 5 s, nur Kopien (RCPARK_BEFUNDE, RCPARK_MERGE_SPERRE_WURZEL), echtes befunde_status.json bleibt unberuehrt.
  A ROT-Proben setzen: geduldet ohne --zitat / ohne --bis / Zitat ohne Datum / bis in der Vergangenheit / eine von drei IDs unbekannt -> rc 2, Datei unveraendert.
  B setzen TOR63 TOR71 TOR72 --status geduldet --bis <+2 Tage> --zitat '04.12.2026 14:05 "Dulden, Lauf A starten"' -> alle drei mit bis/zitat/verlauf.
  C --pruefen: gueltig geduldet (Befund 3 Tage alt) = entschieden (rc 0, Zeile 'geduldet'); abgelaufen = ueberfaellig (rc 1 'ABGELAUFEN');
    geduldet ohne Zitat in der Datei = rc 2; quelle 'rot' (Rot-Sammler M1) ist erlaubt.
  D merge_sperre.sh (Kopie mit Stub-Schwellen-Tor): FREIRAUM rot ohne Befund sperrt (wie heute); Befund mit Kennung geduldet -> frei + Zeile nennt Befund;
    in_arbeit innerhalb Frist frei, ueber Frist / offen / gebaut / abgelaufen sperrt; nur Kennung deckt (Praefix 'vorbau' nicht, zweite Stelle bleibt rot);
    dict-Eintrag mit 'kennung' (M1) deckt; TEILBAU sperrt trotz Duldung; Endmodell-Tor 'verschlechtert' gleichermassen."""
import os, sys, json, shutil, subprocess, datetime as dt
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from pfade import temp_ordner
import befund_status as BS

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def main():
    d = temp_ordner("test_befund_duldung_"); bf = os.path.join(d, "befunde.json")
    os.environ["RCPARK_BEFUNDE"] = bf
    heute = dt.date.today(); jetzt = dt.datetime.now().astimezone()
    iso = lambda t: t.isoformat(timespec="minutes")
    bis2 = (heute + dt.timedelta(days=2)).isoformat(); gestern = (heute - dt.timedelta(days=1)).isoformat()
    zitat = '04.12.2026 14:05 "Dulden, Lauf A starten"'

    def schreib(liste): json.dump(dict(frist_h=24, befunde=liste), open(bf, "w"))

    def tor(i, st="offen", alter_h=1, **kw):
        return dict(id=i, quelle="tor", objekt="o", text=f"RUECKSCHRITT {i}", erstellt=iso(jetzt - dt.timedelta(hours=alter_h)), status=st, beleg="", verlauf=[], **kw)
    basis = [tor("TOR63", alter_h=72), tor("TOR71", alter_h=72), tor("TOR72", alter_h=72)]
    # A
    for args, txt in ((["--bis", bis2], "ohne --zitat"), (["--zitat", zitat], "ohne --bis"), (["--bis", bis2, "--zitat", "Dulden, Lauf A starten"], "Zitat ohne Datum"),
                      (["--bis", bis2, "--zitat", "04.12. ok"], "Zitat zu kurz"), (["--bis", gestern, "--zitat", zitat], "bis in der Vergangenheit")):
        schreib(basis); vor = open(bf).read()
        try: rc = BS.main(["setzen", "TOR63", "TOR71", "--status", "geduldet"] + args)
        except SystemExit as ex: rc = ex.code
        pruef(rc == 2 and open(bf).read() == vor, f"A ROT-Probe geduldet {txt} abgelehnt, Datei unveraendert: rc {rc}")
    schreib(basis); vor = open(bf).read()
    try: rc = BS.main(["setzen", "TOR63", "TOR99", "TOR72", "--status", "geduldet", "--bis", bis2, "--zitat", zitat])
    except SystemExit as ex: rc = ex.code
    pruef(rc == 2 and open(bf).read() == vor, f"A ROT-Probe gebuendelt mit unbekannter ID: keiner gesetzt: rc {rc}")
    # B
    schreib(basis)
    try: rc = BS.main(["setzen", "TOR63", "TOR71", "TOR72", "--status", "geduldet", "--bis", bis2, "--zitat", zitat])
    except SystemExit as ex: rc = ex.code
    B = {b["id"]: b for b in BS.laden()["befunde"]}
    pruef(rc == 0 and all(B[i]["status"] == "geduldet" and B[i].get("bis") == bis2 and B[i].get("zitat") == zitat and zitat in B[i]["verlauf"][-1]
                          for i in ("TOR63", "TOR71", "TOR72")), f"B gebuendelt TOR63/71/72 geduldet bis {bis2} mit Zitat + Verlauf: rc {rc}")
    try: rc = BS.main(["setzen", "TOR71", "--status", "geduldet", "--bis", bis2, "--zitat", zitat, "--kennung", "vorbau_f00", "--kennung", "vorbau_f00"])
    except SystemExit as ex: rc = ex.code
    pruef(rc == 0 and {b["id"]: b for b in BS.laden()["befunde"]}["TOR71"].get("kennungen") == ["vorbau_f00"], f"B --kennung ergaenzt kennungen[] (ohne Doppel): rc {rc}")
    # C
    def pruefen():
        import io, contextlib
        o = io.StringIO()
        with contextlib.redirect_stdout(o): rc = BS.main(["--pruefen"])
        return rc, o.getvalue()
    rc, o = pruefen()
    pruef(rc == 0 and "3 geduldet" in o, f"C --pruefen: gueltig geduldet (72 h alt) zaehlt als entschieden: rc {rc} {o.strip()[:100]}")
    schreib([tor("TOR63", "geduldet", 72, bis=gestern, zitat=zitat), tor("TOR71", "in_arbeit", 2)])
    rc, o = pruefen()
    pruef(rc == 1 and "TOR63" in o and "ABGELAUFEN" in o and "TOR71" not in o, f"C ROT-Probe abgelaufene Duldung = ueberfaellig: rc {rc}")
    schreib([tor("TOR63", "geduldet", 1, bis=bis2)])
    rc, o = pruefen()
    pruef(rc == 2 and "Zitat" in o, f"C ROT-Probe geduldet ohne Zitat in der Datei = fehlerhaft: rc {rc}")
    schreib([dict(tor("ROT1", alter_h=1), quelle="rot", kennungen=["vorbau_f00"])])
    rc, o = pruefen()
    pruef(rc == 0, f"C quelle 'rot' mit kennungen[] erlaubt: rc {rc} {o.strip()[:80]}")
    # D merge_sperre.sh auf einer Kopie (Stub fuer das Schwellen-Tor, damit rc nur von den Tor-Berichten abhaengt)
    K = os.path.join(d, "kopie"); os.makedirs(os.path.join(K, "tools"))
    for n in ("merge_sperre.sh", "befund_status.py"): shutil.copy(os.path.join(T, n), os.path.join(K, "tools", n))
    open(os.path.join(K, "tools", "schwellen_beleg.py"), "w").write("print('feste Schwellen: Stub (test_befund_duldung)')\n")
    W = os.path.join(d, "modelle"); A = os.path.join(W, "o", "audit"); os.makedirs(A)
    env = dict(os.environ, RCPARK_MERGE_SPERRE_WURZEL=W, RCPARK_BEFUNDE=bf)
    frei_rot = ["vorbau_f00: 3% der gesehenen Flaeche durchschaut (0.5 m2, bis 9 Kameragruppen)"]
    fremd = ["ohne_zone@x-0.7y9.6z15.7: Modellvolumen ohne Bauteilzone im Freiraum (naechste Zone vorbau_f00)"]

    def ms(rot, befunde, datei="freiraum_tor.json", feld="rot", **extra):
        for n in os.listdir(A): os.remove(os.path.join(A, n))
        json.dump(dict(zeit="2026-12-04 10:42:50", **{feld: rot}, **extra), open(os.path.join(A, datei), "w")); schreib(befunde)
        r = subprocess.run(["bash", os.path.join(K, "tools", "merge_sperre.sh"), "o"], capture_output=True, text=True, env=env, timeout=60)
        return r.returncode, r.stdout
    gd = lambda i="TOR71", **kw: tor(i, "geduldet", 72, bis=bis2, zitat=zitat, kennungen=["vorbau_f00"], **kw)
    rc, o = ms(frei_rot, [])
    pruef(rc == 1 and "MERGE GESPERRT" in o and "FREIRAUM ROT" in o, f"D FREIRAUM rot ohne Befund sperrt wie bisher: rc {rc}")
    rc, o = ms(frei_rot, [gd()])
    pruef(rc == 0 and "MERGE GESPERRT" not in o and "TOR71" in o and "geduldet bis" in o and zitat in o, f"D FREIRAUM rot, Befund TOR71 (Kennung) geduldet -> frei, Zeile nennt TOR71 + Zitat: rc {rc}")
    rc, o = ms(frei_rot + fremd, [gd()])
    zl = [z for z in o.splitlines() if z.startswith("MERGE GESPERRT")]
    pruef(rc == 1 and len(zl) == 1 and "ohne_zone@x-0.7y9.6z15.7" in zl[0] and "vorbau_f00: 3%" not in zl[0],
          f"D ROT-Probe Gegenprobe 04.12.: fremde Stelle (Text nennt vorbau_f00) bleibt rot, nur eigene Kennung gedeckt: rc {rc}")
    rc, o = ms(frei_rot, [dict(gd(), kennungen=["vorbau"])])
    pruef(rc == 1, f"D ROT-Probe Praefix 'vorbau' deckt 'vorbau_f00' nicht (kein Textabgleich): rc {rc}")
    rc, o = ms(frei_rot, [tor("TOR71", "in_arbeit", 2, kennungen=["vorbau_f00"])])
    pruef(rc == 0 and "in_arbeit" in o, f"D in_arbeit innerhalb der Frist deckt: rc {rc}")
    for b, txt in ((tor("TOR71", "in_arbeit", 30, kennungen=["vorbau_f00"]), "in_arbeit ueber Frist"), (tor("TOR71", "offen", 1, kennungen=["vorbau_f00"]), "offen"),
                   (dict(tor("TOR71", "gebaut", 1, kennungen=["vorbau_f00"]), beleg="commit x"), "gebaut (Tor noch rot)"),
                   (tor("TOR71", "geduldet", 72, bis=gestern, zitat=zitat, kennungen=["vorbau_f00"]), "Duldung abgelaufen"),
                   (tor("TOR71", "geduldet", 72, bis=bis2, kennungen=["vorbau_f00"]), "geduldet ohne Zitat")):
        rc, o = ms(frei_rot, [b])
        pruef(rc == 1 and "FREIRAUM ROT" in o, f"D ROT-Probe {txt} deckt nicht -> gesperrt: rc {rc}")
    rc, o = ms([dict(kennung="freiraum/vorbau_f00", text="FREIRAUM vorbau_f00 3%")], [dict(gd(), kennungen=["freiraum/vorbau_f00"])])
    pruef(rc == 0, f"D dict-Eintrag mit 'kennung' (Rot-Sammler M1) wird ueber die Kennung gedeckt: rc {rc}")
    rc, o = ms(frei_rot, [gd()], teilbau="dach")
    pruef(rc == 1 and "TEILBAU" in o, f"D ROT-Probe TEILBAU-Bericht sperrt trotz Duldung: rc {rc}")
    rc, o = ms(["rund_x2y23z1 F1 0.61->0.42"], [], datei="endmodell_tor.json", feld="verschlechtert")
    rc2, o2 = ms(["rund_x2y23z1 F1 0.61->0.42"], [dict(gd("TOR72"), kennungen=["rund_x2y23z1"])], datei="endmodell_tor.json", feld="verschlechtert")
    pruef(rc == 1 and "GEPAART SCHLECHTER" in o and rc2 == 0 and "TOR72" in o2, f"D Endmodell-Tor: ohne Befund gesperrt ({rc}), geduldet frei ({rc2})")
    rc, o = ms(["fenster_tuer_f04 F1 0.727->0.282"], [dict(gd(), kennungen=["fenster_tuer_f04"])], datei="bestand_tor.json", feld="rueckschritt")
    pruef(rc == 0 and "ohne Rueckschritt" in o and "entschieden" in o, f"D Bestand-Tor-Rueckschritt geduldet: frei, Zeile sagt 'entschieden': rc {rc}")
    print(f"test_befund_duldung: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
