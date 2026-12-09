#!/usr/bin/env python3
"""Test tools/warteschlange.py + Einbau in tools/job_start.sh (30.11.2026, Irrfahrt-Bericht 2 G; < 5 s, startet keinen Dienst).
  A Klasse: gesamtkette.py = kette (Teilbau nicht), RAM >= schwer_ab oder GPU > 0 = schwer, sonst leicht.
  B ROT-Probe: 1 Kette laeuft -> zweite Kette voll; 2 schwere laufen -> dritter schwerer voll; leichte zaehlen nicht; Kette neben 2 schweren frei.
  C job_start.sh mit JOB_WARTESCHLANGE=ablehnen bei laufender Kette (RCPARK_WS_AKTIV) -> Exit 6 vor jeder Buchung, Zeile 'WARTESCHLANGE voll'.
  D Zahlen aus dem Register (max_ketten 1, max_schwere_jobs 2, Klasse B, Beleg Nutzer 30.11.) und im Schwellen-Register eingetragen."""
import os, sys, json, subprocess
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import warteschlange as WS, entscheidungen as EN
from pfade import temp_ordner

F = 0


def _leere_befunde():
    import json
    p = os.path.join(temp_ordner("test_ws_bf_"), "befunde.json"); json.dump({"befunde": {}}, open(p, "w")); return p

def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def main():
    mk, ms, sa = WS.grenzen()
    pruef(WS.klasse(2000, 0, "python3 tools/gesamtkette.py schwab_auto") == "kette" and WS.klasse(11000, 0, "x tools/gesamtkette.py q --teilbau p.json") == "schwer"
          and WS.klasse(sa, 0, "foo") == "schwer" and WS.klasse(1000, 2500, "foo") == "schwer" and WS.klasse(1000, 0, "foo") == "leicht", "A Klassen kette/schwer/leicht")
    pruef(not WS.pruefen("neu", "kette", {"k1": "kette"})[0], "B ROT-Probe: zweite Kette neben laufender Kette -> voll")
    pruef(not WS.pruefen("neu", "schwer", {"a": "schwer", "b": "schwer", "k": "kette"})[0], "B ROT-Probe: dritter schwerer Job -> voll")
    pruef(WS.pruefen("neu", "schwer", {"a": "schwer", "l1": "leicht", "l2": "leicht", "k": "kette"})[0], "B zweiter schwerer neben Kette + leichten -> frei")
    pruef(WS.pruefen("neu", "kette", {"a": "schwer", "b": "schwer"})[0] and WS.pruefen("neu", "leicht", {"k": "kette", "a": "schwer", "b": "schwer"})[0], "B Kette neben 2 schweren frei; leichter Job immer frei")
    env = dict(os.environ, RCPARK_WS_AKTIV="k1=kette", JOB_WARTESCHLANGE="ablehnen", JOB_RAM_MB="9000", JOB_OHNE_GPU_SPERRE="1", RCPARK_DATEN_MIN_GB="0", RCPARK_PLATZ_TOR="test_ersetzt",
               RCPARK_KURZKETTE_NOTAUS="test: Warteschlangen-Test, Sperre nicht Gegenstand", RCPARK_KURZKETTE_WURZEL=temp_ordner("test_ws_kk_"),
               # 04.12.: eigene leere Befund-Datei - offene Tor-Befunde der ECHTEN Datei (z. B. TOR55) sperrten sonst vor dem Notausstieg (Test nicht Gegenstand)
               RCPARK_BEFUNDE=_leere_befunde())
    r = subprocess.run(["bash", os.path.join(T, "job_start.sh"), "_test_ws_kette", "/dev/null", "python3", "tools/gesamtkette.py", "x"], capture_output=True, text=True, env=env, timeout=60)
    pruef(r.returncode == 6 and "WARTESCHLANGE voll" in r.stdout, f"C job_start.sh lehnt zweite Kette ab: rc {r.returncode} {r.stdout.strip()[-120:]} {r.stderr.strip()[-120:]}")
    W = EN.laden()["warteschlange"]; SR = json.load(open(os.path.join(T, "schwellen_register.json")))["eintraege"]
    pruef(mk == 1 and ms == 2 and W["klasse"] == "B" and "Nutzer 30.11." in W["beleg"] and all(f"tools/warteschlange.py:{k}" in SR for k in ("MAX_KETTEN", "MAX_SCHWERE_JOBS", "SCHWER_AB_RAM_MB")),
          "D Register: 1 Kette + 2 schwere, Klasse B, Beleg Nutzer 30.11., im Schwellen-Register")
    print(f"test_warteschlange: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
