#!/usr/bin/env python3
"""test_loch_tuer_bestandsschutz.py - KEIN STILLER VERLUST einer Tuer in loch_gewaende.tueren (Zweig worktree-agent-a0573651 vom 01.12., 02.12.2026 in KET51 auf
main neu aufgesetzt). Anlass: Tuer f04 (Schwabentor) verschwand still, weil loch_gewaende nicht flache Tueren uebersprang; main hat inzwischen NICHT_FLACHE_TUEREN
(nicht flache Tueren werden gemessen, ausser auf Innenwand-Fassaden) - der Bestandsschutz des alten Zweigs ist damit ersetzt. Was blieb: jede uebergangene Tuer
muss mit Grund im Bericht stehen ('NICHT GEMESSEN: ...'), statt nur zu fehlen.
  1. flache Tuer -> gemessen (wie bisher).
  2. nicht flache Tuer auf normaler Fassade -> gemessen (NICHT_FLACHE_TUEREN, main).
  3. nicht flache Tuer auf Innenwand-Fassade -> nicht gemessen UND Bericht 'NICHT GEMESSEN' mit Grund (ROT am main-Code: tueren() kennt kein nicht=).
  4. Tuer unter einem vorhandenen Fenster-Eintrag -> nicht doppelt, Bericht mit Grund.
"""
import os, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HIER), "tools"))
import loch_gewaende as LG

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


def main():
    oeff = {"f04": dict(oeffnungen=[dict(klasse="tuer", zone=[0.1, 1.0, 0.3, 2.4], flach=True)]),
            "f05": dict(oeffnungen=[dict(klasse="tuer", zone=[0.1, 1.0, 0.3, 2.4], flach=False, tiefe=0.3)]),
            "f06": dict(oeffnungen=[dict(klasse="tuer", zone=[0.1, 1.0, 0.3, 2.4], flach=False, tiefe=0.4)]),
            "f07": dict(oeffnungen=[dict(klasse="tuer", zone=[0.1, 1.0, 0.3, 2.4], flach=True)])}
    fenster = {"f07": dict(fenster=[dict(u0=0.2, u1=0.9, z0=0.5, z1=2.0)])}
    NT = {}
    try: T = LG.tueren(oeff, {}, fenster, innenwand_fassaden=("f06",), nicht=NT)
    except TypeError as ex:
        pruef(False, f"tueren(..., nicht=) fehlt (alter Code): {ex}"); print("test_loch_tuer_bestandsschutz: FEHLER"); return 1
    pruef(len(T.get("f04", [])) == 1, "1. flache Tuer gemessen")
    pruef(len(T.get("f05", [])) == 1 or not LG.NICHT_FLACHE_TUEREN, "2. nicht flache Tuer auf normaler Fassade gemessen (NICHT_FLACHE_TUEREN)")
    r6 = NT.get("f06") or []
    pruef("f06" not in T and len(r6) == 1 and r6[0]["urteil"].startswith("NICHT GEMESSEN") and "Innenwand" in r6[0]["urteil"],
          f"3. Innenwand-Tuer nicht gemessen, aber laut im Bericht: {r6}")
    r7 = NT.get("f07") or []
    pruef("f07" not in T and len(r7) == 1 and "Fensterliste" in r7[0]["urteil"], f"4. Tuer unter Fenster-Eintrag nicht doppelt, Grund im Bericht: {r7}")
    pruef(not any(k in NT for k in ("f04", "f05")), "gemessene Tueren stehen nicht in der NICHT-GEMESSEN-Liste")
    print(f"test_loch_tuer_bestandsschutz: {'FEHLER ' + str(len(FEHLER)) if FEHLER else 'alle ok'}")
    return 1 if FEHLER else 0


if __name__ == "__main__": sys.exit(main())
