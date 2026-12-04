#!/usr/bin/env python3
"""test_auto_schleife.py - Merge-Tor, Klassenwahl, Auftrag, Worktree-Pfad, STOP und Trockenlauf von tools/auto_schleife.py (04.12.2026).
Keine echte Kette/Kurzkette, kein echtes claude: Attrappen. < 5 s. Python: Standardbibliothek."""
import os, sys, json, tempfile, importlib
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
F = 0
def pruef(ok, t):
    global F
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F += 1

sys.path.insert(0, T); import pfade
tmp = pfade.temp_ordner("test_auto_schleife") if hasattr(pfade, "temp_ordner") else tempfile.mkdtemp(dir="/media/oem/scan/rc-park_tmp")
os.environ["AUTO_SCHLEIFE_AUS"] = os.path.join(tmp, "aus"); os.environ["AUTO_SCHLEIFE_WT"] = os.path.join(tmp, "wt"); os.makedirs(os.environ["AUTO_SCHLEIFE_WT"])
try: import auto_schleife as A
except ImportError as e: print(f"FEHLER auto_schleife fehlt: {e}"); print("test_auto_schleife: 1 Fehler"); sys.exit(1)
importlib.reload(A)

# Merge-Tor (Nutzerentscheidung: nur wenn ALLES gruen)
st_ok = "  ok    x\n  FEHLER Befund-Status: maschinelle Befunde ohne Entscheidung\nSCHNELLTEST: 1 Fehler, 638 s\n"
st_rot = st_ok + "  FEHLER Fliessband: Plan langsamer\n"
kk_ok = "KURZKETTE GRUEN: Commit abc, 3.0 min (Kopie 25 s, Kette 150 s), Bauweise 60/72 -> 62/73\n"
kk_schlechter = "KURZKETTE GRUEN: Commit abc, 3.0 min (Kopie 25 s, Kette 150 s), Bauweise 62/73 -> 60/73\n"
kk_rot = "KURZKETTE ROT: Commit abc, 3.0 min, Bauweise 60/72 -> 60/72\n"
pruef(A.merge_tor(A.schnelltest_urteil(st_ok), A.kurzkette_urteil(kk_ok))[0], "Merge-Tor gruen: nur vorbestehende Befund-Status-Zeile + Kurzkette GRUEN, Bauweise besser")
pruef(not A.merge_tor(A.schnelltest_urteil(st_rot), A.kurzkette_urteil(kk_ok))[0], "Merge-Tor lehnt neuen Schnelltest-Fehler ab")
pruef(not A.merge_tor(A.schnelltest_urteil(st_ok), A.kurzkette_urteil(kk_rot))[0], "Merge-Tor lehnt Kurzkette ROT ab")
pruef(not A.merge_tor(A.schnelltest_urteil(st_ok), A.kurzkette_urteil(kk_schlechter))[0], "Merge-Tor lehnt BAUWEISE schlechter ab")
pruef(not A.merge_tor(A.schnelltest_urteil("abgebrochen"), A.kurzkette_urteil(""))[0], "Merge-Tor lehnt fehlende Ergebnisse ab (nie still gruen)")

# Klassenwahl: nur Skeptiker haelt + Bau/Tor; nie duldung/unklar; max 2
V = [dict(klasse="a", pruefung=dict(vorschlag="echter_mangel_bauen"), skeptiker=dict(haelt=True)),
     dict(klasse="b", pruefung=dict(vorschlag="duldung_vorschlagen"), skeptiker=dict(haelt=True)),
     dict(klasse="c", pruefung=dict(vorschlag="widerlegt_tor_reparieren"), skeptiker=dict(haelt=False)),
     dict(klasse="d", pruefung=dict(vorschlag="widerlegt_tor_reparieren"), skeptiker=dict(haelt=True)),
     dict(klasse="e", pruefung=dict(vorschlag="echter_mangel_bauen"), skeptiker=dict(haelt=True))]
w, r = A.klassen_waehlen(V)
pruef([x["klasse"] for x in w] == ["a", "d"] and [x["klasse"] for x in r] == ["e"], f"Klassenwahl: haelt + Bau/Tor, max 2 ({[x['klasse'] for x in w]}, Rest {[x['klasse'] for x in r]})")

# Auftrag: OBERSTE REGEL, maschinelle Quelle, BAUWEISE vorher, nie verdeckte Liste
a = A.auftrag("quellen|x", V[0], "schwabentor-1122", "1204g", "62/73", "/media/x", "auto-1")
pruef("GESTALT NUR AUS FOTOKANTEN" in a and a.startswith("Quelle: rote Klasse") and "BAUWEISE vorher: 62/73" in a and "verdeckte" not in a,
      "Auftrag: Quelle maschinell, BAUWEISE vorher, OBERSTE REGEL, keine verdeckte Liste")
pruef("Nutzer" not in a.split("\n")[0], "Auftrag-Quelle ist nicht der Nutzer (Agenten-Waechter)")
try: A.claude("x " + A.VERDECKT + "/s.json", tmp, 1, os.path.join(tmp, "c.log")); pruef(False, "verdeckte Liste im Auftrag wird abgelehnt")
except ValueError: pruef(True, "verdeckte Liste im Auftrag wird abgelehnt")

# Worktree nie unter /home
pruef(A.wt_pfad("auto_1").startswith(os.path.realpath(os.environ["AUTO_SCHLEIFE_WT"])), "Worktree-Pfad unter WT_WURZEL")
alt = A.WT_WURZEL; A.WT_WURZEL = "/home/oem/git/rc-park/.claude/worktrees"
try: A.wt_pfad("auto_1"); pruef(False, "Worktree unter /home abgelehnt (Root-Platz)")
except ValueError: pruef(True, "Worktree unter /home abgelehnt (Root-Platz)")
A.WT_WURZEL = alt
src = open(os.path.join(T, "auto_schleife.py")).read(); code = src.split('"""', 2)[2]
pruef('"--force"' not in code and '"-f"' not in code and '"pkill"' not in code and "dangerously" not in code,
      "kein --force / pkill / --dangerously-skip-permissions im Code")
import re as _re
pruef(not _re.search(r"--status\W+geduldet|setzen.{0,80}geduldet", code) and "RUECKSCHRITT_GEDULDET" not in code, "Code setzt nie 'geduldet' (keine Duldung ohne Nutzerzitat)")

# STOP + Trockenlauf mit Attrappen-Log und Vorschlagsdatei
log = os.path.join(tmp, "kette-schwabentor-1204z.log"); open(log, "w").write("...\nJOB_ENDE rc=0\n")
pruef(A.laufname(log) == "1204z" and A.job_ende(log) == 0, f"Laufname/JOB_ENDE ({A.laufname(log)})")
# 04.12. Lauf 1204i: claude -p brach den Workflow nach 10 min ab -> Ceiling 0 muss beim Modell-Schritt ankommen
fake = os.path.join(tmp, "claude_attrappe.sh"); open(fake, "w").write('#!/bin/sh\necho "CEILING=$CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"\n'); os.chmod(fake, 0o755)
alt_c = A.CLAUDE; A.CLAUDE = fake; cl = os.path.join(tmp, "ceiling.log"); A.claude("hallo", tmp, 10, cl); A.CLAUDE = alt_c
pruef("CEILING=0" in open(cl).read(), "claude -p laeuft mit CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 (Workflow wird nicht nach 10 min abgebrochen)")
A.subprocess = type("S", (), {})  # Trockenlauf darf nichts ausfuehren
vj = f"/media/oem/scan/rc-park_daten/rot_inventar/schwabentor-1122/laeufe/1204z/vorschlaege_nach_dem_lauf.json"
pruef(not os.path.exists(vj), "Testlauf 1204z hat keine echte Vorschlagsdatei (Trockenlauf endet ehrlich bei 'pruefen')")
E = A.runde(log, "schwabentor-1122", A.Prot("t"), trocken=True)
pruef(E.get("ende") == "pruefen" and not E["gemergt"], f"Trockenlauf ohne Vorschlaege: Runde endet laut bei 'pruefen', nichts gemergt ({E.get('ende')})")
A.main(["stop"]); pruef(A.gestoppt(), "STOP-Datei gesetzt")
pruef(A.warten(log + ".fehlt", deckel=5, schritt=1) is None, "STOP/fehlendes Log: warten endet ohne rc")
import argparse as _ap
pruef("default=0" in src and "while True" in src, "kein Nachtdeckel: --max_laeufe Standard 0 = unbegrenzt (Nutzer 04.12.)")
print(f"test_auto_schleife: {F} Fehler"); sys.exit(1 if F else 0)
