#!/usr/bin/env python3
"""entscheidungen.py - ENTSCHEIDUNGS-REGISTER lesen und durchsetzen (30.11.2026, Irrfahrt-Bericht 2 C, Nutzerentscheidung 30.11.).
WARUM: die Massstabsfrage war 5-mal offen (15.11. Laser 0,933; 24.11. "geschlossen"; 29.11. zurueckgenommen, falsches Beweisbild; 30.11. entschieden),
49 Massstab-Commits. Eine Entscheidung steht jetzt EINMAL in tools/entscheidungen.json (Wert, Quelle, Datum); Code, der einen anderen Wert setzt, bricht ab.
Verwandt: tools/normteil_massstab.py (misst k), tools/turm_vektor.massstab_probe + tools/massstab_schild_tor.py (lesen k, pruefen hier), .claude/hooks/massstab_waechter.py.
  wert(name, feld)                       -> Wert aus dem Register
  massstab_pruefen(k, wer)               -> k, wenn |k - k_register| <= k_unsicherheit; sonst EntscheidungVerletzt (Abbruch)
  massstab_datei_pruefen(pfad, wer)      -> dict der Normteil-Datei, geprueft (k-Datei mit altem k bricht ab)
  python3 -I tools/entscheidungen.py [--pruefen <normteil.json>]   zeigt das Register; rc 0 ok, 7 Entscheidung verletzt
"""
import os, sys, json

REGISTER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entscheidungen.json")
RC_VERLETZT = 7


class EntscheidungVerletzt(RuntimeError):
    pass


def laden(pfad=None):
    return json.load(open(pfad or os.environ.get("RCPARK_ENTSCHEIDUNGEN") or REGISTER))["entscheidungen"]


def wert(name, feld, pfad=None):
    return laden(pfad)[name][feld]


def massstab_pruefen(k, wer="?", pfad=None):
    """k gegen das Register. Abweichung > k_unsicherheit = EntscheidungVerletzt (nie still einen anderen Massstab verwenden)."""
    M = laden(pfad)["massstab"]; k = float(k)
    if abs(k - float(M["k"])) > float(M["k_unsicherheit"]):
        raise EntscheidungVerletzt(f"ENTSCHEIDUNG VERLETZT ({wer}): Massstab k {k} weicht vom Register ab (k {M['k']} +- {M['k_unsicherheit']}, {M['datum']}, "
                                   f"{M['entschieden_von']}: {M['quelle'][:120]}) - Aenderung nur mit neuer Nutzerentscheidung in tools/entscheidungen.json")
    return k


def massstab_datei_pruefen(pfad, wer="?"):
    N = json.load(open(pfad))
    if N.get("k") is not None: massstab_pruefen(N["k"], f"{wer}: {pfad}")
    return N


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("--pruefen", help="Normteil-/Massstabsdatei mit Feld k gegen das Register pruefen"); a = ap.parse_args(argv)
    E = laden()
    for n, e in E.items(): print(f"{n}: " + ", ".join(f"{k}={v}" for k, v in e.items() if k in ("k", "k_unsicherheit", "laser_k", "max_ketten", "max_schwere_jobs", "datum", "entschieden_von")))
    if a.pruefen:
        try: massstab_datei_pruefen(a.pruefen, "entscheidungen.py --pruefen"); print(f"OK: {a.pruefen} passt zum Register")
        except EntscheidungVerletzt as e: print(e); return RC_VERLETZT
    return 0


if __name__ == "__main__":
    sys.exit(main())
