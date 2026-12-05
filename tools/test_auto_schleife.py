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
A.AB.RAUSCHEN = os.path.join(tmp, "kein_rauschband.json")   # Attrappen-Schweren (5 -> 6): Band 0, unabhaengig von der echten Nullkontrolle (tools/abweichung_rauschen.json)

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

# 05.12. Lauf 1205a: vorhandener Zweig darf nicht wiederverwendet werden (sonst 0 Agenten)
import subprocess as _sp
_vorh = _sp.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=A.R0, capture_output=True, text=True).stdout.strip()
_fz = A.freier_zweig(_vorh)
pruef(_fz != _vorh and _fz.startswith(_vorh + "-r"), f"freier_zweig: vorhandener Zweig {_vorh} -> neuer Name {_fz}")
pruef(A.freier_zweig("auto-gibtsnicht-zz9") == "auto-gibtsnicht-zz9", "freier_zweig: freier Name bleibt unveraendert")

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
E = A.runde(log, "schwabentor-1122", A.Prot("t"), trocken=True, abw_json=os.path.join(tmp, "fehlt.json"))
pruef(E.get("ende") == "pruefen" and not E["gemergt"], f"Trockenlauf ohne Vorschlaege und ohne abweichungen.json: Runde endet laut bei 'pruefen', nichts gemergt ({E.get('ende')})")

# 05.12. Methode "Abweichungsfinder ist der Motor": Flecken-Pakete ZUERST, Tor-Klassen nur nachrangig, max 2
def _fl(i, art, m, s_, seite="Ost"):
    return dict(id=i, art=art, mitte=list(m), kasten=[[x - 0.2 for x in m], [x + 0.2 for x in m]], schwere=s_, seite=seite, fotos=["fa", "fb", "fc"], n_fotos=3, quote=0.9)
aj = os.path.join(tmp, "abweichungen.json")
json.dump(dict(konstanten={"BUENDEL_M": 0.8}, fotos_gemessen=9, befunde=[_fl(1, "fehlt_umriss", (0, 0, 30), 4.0), _fl(2, "zuviel_kante", (5, 5, 5), 1.0, "Nord")],
               abdeckung=[]), open(aj, "w"))
PK = [dict(id="P1", leit_spur="x#1", erschoepft=False, schwere=4), dict(id="P2", leit_spur="x#2", erschoepft=True, schwere=9)]
w, r = A.arbeit_waehlen(PK, V)
pruef([x["quelle"] for x in w] == ["fleck", "klasse"] and w[0]["paket"]["id"] == "P1" and w[1]["v"]["klasse"] == "a" and len(r) == 2,
      f"Auswahl: Flecken-Paket vor Tor-Klasse, erschoepftes Paket nie, max 2 ({[x['quelle'] for x in w]}, Rest {len(r)})")
w, r = A.arbeit_waehlen(PK + [dict(id="P3", leit_spur="x#3", erschoepft=False, schwere=1)], V)
pruef([x["quelle"] for x in w] == ["fleck", "fleck"], "Auswahl: zwei aktive Pakete fuellen beide Plaetze, Klassen warten")
log2 = os.path.join(tmp, "kette-schwabentor-1205a.log"); open(log2, "w").write("JOB_ENDE rc=0\n")
E2 = A.runde(log2, "testobj", A.Prot("t2"), trocken=True, abw_json=aj)
pruef(not E2.get("ende") and [a_["quelle"] for a_ in E2["agenten"]] == ["fleck", "fleck"] and E2["konvergenz"]["schwere"] == 5.0,
      f"Trockenlauf ohne Vorschlagsdatei: Arbeit aus Flecken-Paketen ({[a_['klasse'] for a_ in E2['agenten']]}, Schwere {E2['konvergenz']['schwere']})")
af = E2["agenten"][0]["auftrag"]
pruef(af.startswith("Quelle: abweichungsfinder Fleck 1205a#1") and "maschinell" in af.split("\n")[0] and "Nutzer" not in af.split("\n")[0],
      "Flecken-Auftrag: Quelle = abweichungsfinder Fleck <spur> (maschinell)")
pruef("GESTALT NUR AUS FOTOKANTEN" in af and "Bauen NUR aus Fotokanten" in af and "KEIN Spezialtor" in af and "verdeckte" not in af and A.VERDECKT not in af,
      "Flecken-Auftrag: OBERSTE REGEL, nur Fotokanten, generisch, nie die verdeckte Abnahmeliste")
pruef("fehlt_umriss" in af and "z 30.00" in af and "fa, fb, fc" in af and "FEHLENDE GEOMETRIE" in af and "BAUWEISE vorher:" in af,
      "Flecken-Auftrag: Art, Lage, Fotoliste, 'ohne Bauteil = fehlende Geometrie', BAUWEISE vorher")
pruef(not A.merge_tor(A.schnelltest_urteil(st_ok), A.kurzkette_urteil(kk_ok), konv=(False, "KONVERGENZ SCHLECHTER: Schwere 3 -> 4"))[0]
      and A.merge_tor(A.schnelltest_urteil(st_ok), A.kurzkette_urteil(kk_ok), konv=(None, "nicht gemessen"))[0],
      "Merge-Tor: Konvergenz schlechter lehnt ab; nicht gemessen (Kurzkette ohne Finder) sperrt nicht")
json.dump(dict(konstanten={"BUENDEL_M": 0.8}, fotos_gemessen=9, befunde=[_fl(1, "fehlt_umriss", (0, 0, 30), 6.0)], abdeckung=[]), open(aj, "w"))
log3 = os.path.join(tmp, "kette-schwabentor-1205b.log"); open(log3, "w").write("JOB_ENDE rc=0\n")
E3 = A.runde(log3, "testobj", A.Prot("t3"), trocken=True, abw_json=aj)
E2["gemergt"] = [dict(zweig="auto-1205a-0", klasse="fleck P1205a#1", gruende=[])]
bt = open(A.bericht("t3", [E2, E3], "testobj")).read()
pruef("KONVERGENZ SCHLECHTER" in bt and "auto-1205a-0" in bt and "## Konvergenzverlauf" in bt and "1205a:" in bt and "1205b:" in bt,
      "Bericht: Konvergenzverlauf je Lauf + schlechter nennt die gemergten Zweige der Vorrunde")
A.main(["stop"]); pruef(A.gestoppt(), "STOP-Datei gesetzt")
pruef(A.warten(log + ".fehlt", deckel=5, schritt=1) is None, "STOP/fehlendes Log: warten endet ohne rc")
import argparse as _ap
pruef("default=0" in src and "while True" in src, "kein Nachtdeckel: --max_laeufe Standard 0 = unbegrenzt (Nutzer 04.12.)")
print(f"test_auto_schleife: {F} Fehler"); sys.exit(1 if F else 0)
