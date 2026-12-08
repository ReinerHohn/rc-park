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
NF_TEST = os.path.join(tmp, "nachtfragen.md")
if hasattr(A, "VT"): A.VT.NACHTFRAGEN = NF_TEST              # 08.12.: Tests schreiben nie in die echte nachtfragen.md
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
log_abbruch = os.path.join(tmp, "kette-testobj-abbruch.log")
with open(log_abbruch, "w") as f:
    f.write("JOB_ENDE rc=3\n")
E_abbruch = A.runde(log_abbruch, "testobj", A.Prot("abbruch"), trocken=True, abw_json=aj)
pruef(E_abbruch.get("ende") == "kettenabbruch" and "konvergenz" not in E_abbruch,
      "Kettenabbruch mit liegengebliebener Finder-Datei liefert keinen Vergleich")
E_ohne_stempel = A.runde(log3, "testobj", A.Prot("ohne-stempel"), trocken=True)
pruef("Pruefabdruck" in E_ohne_stempel["konvergenz"]["text"] and not E_ohne_stempel["agenten"],
      "Ohne Finder-Pruefabdruck liefert der Lauf keine Flecken-Auftraege")
E2["gemergt"] = [dict(zweig="auto-1205a-0", klasse="fleck P1205a#1", gruende=[])]
bt = open(A.bericht("t3", [E2, E3], "testobj")).read()
pruef("KONVERGENZ SCHLECHTER" in bt and "auto-1205a-0" in bt and "## Konvergenzverlauf" in bt and "1205a:" in bt and "1205b:" in bt,
      "Bericht: Konvergenzverlauf je Lauf + schlechter nennt die gemergten Zweige der Vorrunde")

# ===== 05.12.2026 UEBERLAPPUNG (Nutzer, Interview: "Versatz ist OK, die GPU soll nicht mehr auf Agenten warten") =====
# Kette N+1 startet SOFORT nach Auswertung N; Agenten aus N und Merge-Probe laufen WAEHREND N+1; gemergt wird ERST NACH Ende N+1 (R0 bleibt waehrend der Kette unberuehrt).
# Alles mit Attrappen: keine Kette, kein claude, kein git in /home.
A.subprocess = _sp
_ORIG = {n_: getattr(A, n_, None) for n_ in ("job_ende", "kette_starten", "kurzkette_gruen", "kurzkette_job", "job", "sh", "agent_prozess", "konvergenz_schritt", "claude",
                                             "worktree_entfernen", "POLL_S", "ZWEIGE_ENTSCHIEDEN")}
_ORIG_MB = (A.MB.mergen, A.MB.relevanz); _ORIG_AB = A.AB.versuch_eintragen

class FProc:
    def __init__(s, name, n, H): s.name, s.n, s.H = name, n, H; s.fertig = False; H["live"] += 1; H["max_live"] = max(H["max_live"], H["live"])
    def poll(s):
        if s.fertig: return 0
        s.n -= 1
        if s.n > 0: return None
        s.fertig = True; s.H["live"] -= 1; s.H["EV"].append(("agent_ende", s.name)); return 0
    def terminate(s):
        if not s.fertig: s.fertig = True; s.H["live"] -= 1
        s.H["EV"].append(("agent_terminate", s.name))
    def wait(s, timeout=None): return s.poll()

def szenario(rot_schnell=(), kk_rot_mit=(), kg_nach_merge=True, stop_in_kette=None, max_laeufe=3, kette_polls=14, tag="u", stop_mitten=False, main_rot=False):
    """Spielt die Schleife mit Attrappen. -> dict(EV=Ereignisse, Z=Protokollzeilen, runden, H)."""
    H = dict(EV=[], live=0, max_live=0, kette=None, ende={}, polls={}, int_set=[], kg=True, Z=[])
    EV = H["EV"]; A.ZWEIGE_ENTSCHIEDEN = os.path.join(tmp, f"entschieden_{tag}.json")
    stop = A.stop_pfad()
    if os.path.exists(stop): os.remove(stop)
    A.POLL_S = 0
    def lauf_laeuft(): return H["kette"] is not None
    def job_ende(l):
        if l in H["ende"]: return 0
        H["polls"][l] = H["polls"].get(l, 1) - 1
        if stop_mitten and "auto1" in l and H["polls"][l] == 8: open(stop, "w").write("x")     # STOP mitten in der laufenden Kette (Agenten laufen/geprobt)
        if H["polls"][l] > 0: return None
        with open(l, "w") as f:
            f.write(f"ABWEICHUNGSFINDER AUDIT SHA256 {'0' * 64}\nJOB_ENDE rc=0\n")
        H["ende"][l] = 1; H["kette"] = None; EV.append(("kette_ende", A.laufname(l))); return 0
    def kette_starten(objekt, n, P):
        if lauf_laeuft(): EV.append(("ZWEI_KETTEN",))
        l = os.path.join(tmp, f"kette-testobj-auto{n + 1}{tag}.log"); H["kette"] = l; H["polls"][l] = kette_polls
        EV.append(("kette_start", A.laufname(l)))
        if stop_in_kette and stop_in_kette == n + 1: open(stop, "w").write("x")
        return l
    def kurzkette_gruen(repo): return H["kg"], "attrappe"
    def kurzkette_job(name, repo, objekt, P, cwd=None):
        kind = "main" if repo == A.R0 else "int"; EV.append(("kurzkette", kind, lauf_laeuft(), tuple(H["int_set"])))
        if kind == "int" and any(z in H["int_set"] for z in kk_rot_mit): return 0, "KURZKETTE ROT: Commit x, 3.0 min, Bauweise 60/72 -> 60/72\n"
        if kind == "main" and main_rot: return 0, "  ROT: BAUWEISE gesunken: 60/64 < Stand 62/66\nKURZKETTE ROT: Commit x, 39.7 min, Bauweise 62/66 -> 60/64\n"
        if kind == "main": H["kg"] = True
        return 0, "KURZKETTE GRUEN: Commit x, 3.0 min (Kopie 25 s, Kette 150 s), Bauweise 60/72 -> 62/73\n"
    def job(name, cmd, ram, gpu=0, cwd=A.R0, deckel=3600):
        EV.append(("schnelltest", name, tuple(cmd), lauf_laeuft(), cwd != A.R0))
        rot = any(z in name for z in rot_schnell)
        return 0, ("  FEHLER Fliessband: Plan langsamer\nSCHNELLTEST: 1 Fehler\n" if rot else "  ok x\nSCHNELLTEST: 0 Fehler, 600 s\n")
    def mergen(repo, zweig, neu_erzeugen=True, log=print):
        ziel = "R0" if repo == A.R0 else "int"; EV.append(("mergen", ziel, zweig, lauf_laeuft()))
        if ziel == "int": H["int_set"].append(zweig)
        else: H["kg"] = bool(kg_nach_merge)
        return True, "ok"
    def sh(cmd, cwd=None, deckel=600, env=None):
        c = " ".join(map(str, cmd))
        if cwd == A.R0 and any(w in cmd for w in ("merge", "commit", "push", "checkout")): EV.append(("R0_SCHREIBT", c, lauf_laeuft()))
        if "reset" in cmd: H["int_set"].clear()
        if "rev-parse" in cmd and "--verify" in cmd: return 1, ""
        if "rev-parse" in cmd: return 0, "abc123\n"
        if "status" in cmd: return 0, ""
        if "worktree" in cmd and "add" in cmd: EV.append(("worktree_add", cmd[cmd.index("-b") + 1], lauf_laeuft()))
        if "commit" in cmd: EV.append(("commit", lauf_laeuft()))
        if "push" in cmd: EV.append(("push", lauf_laeuft()))
        return 0, ""
    def agent_prozess(cmd, cwd, logpfad):
        name = os.path.basename(cwd); EV.append(("agent_start", name, lauf_laeuft())); return FProc(name, 3, H)
    def konv(objekt, lauf, P, abw_json=None, erwarteter_hash=None, ketten_rc=None):
        def pk(i, spur, schwere):
            return dict(id=f"{lauf}#{i}", leit_spur=spur, erschoepft=False, schwere=schwere, flecken=[dict(id=1, art="fehlt_umriss", mitte=[0, 0, 3], schwere=1, quote=1, abweichung_m=0.1)],
                        familie="fehlt", arten=["fehlt_umriss"], seite="Ost", mitte=[0, 0, 3], kasten=[[0, 0, 0], [1, 1, 1]], laeufe_gesehen=1, n_fotos=3, fotos=["fa", "fb", "fc"], element=None, bilder=[])
        return [pk(1, "stehend", 9), pk(2, f"neu_{lauf}", 3)], dict(konvergenz_ok=True, konvergenz="ok", bilanz=dict(summe_schwere=1.0))
    def claude(prompt, cwd, deckel, log_pfad, modell="opus"): EV.append(("pruefen", lauf_laeuft())); return 0
    def entfernen(wt, P, repo=None): EV.append(("wt_entfernt", os.path.basename(wt), lauf_laeuft())); return "entfernt"
    (A.job_ende, A.kette_starten, A.kurzkette_gruen, A.kurzkette_job, A.job, A.MB.mergen, A.sh, A.agent_prozess, A.konvergenz_schritt, A.claude, A.worktree_entfernen) = \
        (job_ende, kette_starten, kurzkette_gruen, kurzkette_job, job, mergen, sh, agent_prozess, konv, claude, entfernen)
    A.MB.relevanz = lambda *a, **k: dict(relevant=[], ignoriert=[])
    A.AB.versuch_eintragen = lambda *a, **k: None
    l0 = os.path.join(tmp, f"kette-testobj-auto0{tag}.log"); H["kette"] = l0; H["polls"][l0] = 1
    runden = []
    def P(z): H["Z"].append(z)
    A.schleife(l0, "testobj", P, max_laeufe=max_laeufe, trocken=False, runden=runden)
    if os.path.exists(stop): os.remove(stop)
    return dict(EV=EV, Z=H["Z"], runden=runden, H=H)

def idx(EV, pred):
    for i, e in enumerate(EV):
        if pred(e): return i
    return None

S = szenario(tag="s1")
EV = S["EV"]; Z = S["Z"]
k1 = idx(EV, lambda e: e[0] == "kette_start" and e[1].startswith("auto1")); ae = idx(EV, lambda e: e[0] == "agent_ende"); ast = idx(EV, lambda e: e[0] == "agent_start")
pruef(k1 is not None and ae is not None and k1 < ae, f"Ueberlappung: Kette N+1 startet BEVOR der erste Agent aus N fertig ist (Kette {k1}, Agent fertig {ae})")
pruef(ast is not None and k1 < ast and all(e[2] for e in EV if e[0] == "agent_start" and e[1].startswith("auto_auto0")), "Agenten aus N starten NACH dem Start von N+1 und waehrend sie laeuft")
pruef(not any(e[0] == "ZWEI_KETTEN" for e in EV), "nie zwei Ketten gleichzeitig")
pruef(not any(e[0] == "R0_SCHREIBT" and e[2] for e in EV) and not any(e[0] == "mergen" and e[1] == "R0" and e[3] for e in EV)
      and not any(e[0] in ("push", "commit") and e[-1] for e in EV), "KEINE Aenderung in R0 (merge/commit/push) waehrend eine Kette laeuft")
m1 = idx(EV, lambda e: e[0] == "mergen" and e[1] == "R0"); ke1 = idx(EV, lambda e: e[0] == "kette_ende" and e[1].startswith("auto1"))
pruef(m1 is not None and ke1 is not None and ke1 < m1, f"Merge nach main erst NACH Ende von Kette N+1 (Ende {ke1}, Merge {m1})")
sn = [e for e in EV if e[0] == "schnelltest"]
pruef(len(sn) >= 2 and all(e[3] and e[4] and "nice" in e[2] and "15" in e[2] for e in sn[:2]), f"Merge-Probe: Schnelltest in der Integrationskopie, nice 15, WAEHREND der Kette ({len(sn)} Laeufe)")
kg = [e for e in EV if e[0] == "kurzkette"]
pruef(kg and not any(e[2] for e in kg), "Kurzkette (Gate) nie waehrend einer Kette (GPU/VRAM)")
pruef(not any(e[0] == "kurzkette" and e[1] == "main" for e in EV), "Kurzkette zum main-Commit nur wenn keine gruene existiert: gruenes Gate + Merge = wiederverwendet")
pruef(any("wiederverwendet" in z for z in Z), "Protokoll nennt die Wiederverwendung der gruenen Kurzkette")
starts = [e[1] for e in EV if e[0] == "agent_start"]
pruef(len(starts) == len(set(starts)) and S["H"]["max_live"] <= A.MAX_AGENTEN, f"hoechstens {A.MAX_AGENTEN} Agenten gleichzeitig ({S['H']['max_live']}), keiner doppelt")
gm0 = [g["zweig"] for g in S["runden"][1]["gemergt"]]
pruef(len(gm0) == 2 and all(g["aus_lauf"] == "auto0s1" and g["vor_kette"].startswith("kette-testobj-auto2") for g in S["runden"][1]["gemergt"]),
      f"MERGE-BUCH: Zweige aus Lauf auto0s1 gemergt VOR Kette auto2 ({gm0})")
pruef(any(z.startswith("MERGE-BUCH") and "auto2s1" in z for z in Z), "Protokoll-Zeile MERGE-BUCH nennt Zweige und Kette")
stehend_agenten = [a_ for E_ in S["runden"] for a_ in E_["agenten"] if a_["schluessel"] == "stehend" and a_.get("gestartet", True)]
pruef(len(stehend_agenten) == 1 and [a_["schluessel"] for a_ in S["runden"][1]["agenten"]] == ["neu_auto1s1"],
      f"Fleck, an dem ein Agent/Probe haengt, bekommt im Folgelauf keinen zweiten Agenten ({len(stehend_agenten)} Auftrag in 3 Laeufen; Lauf 1 plant nur {[a_['schluessel'] for a_ in S['runden'][1]['agenten']]})")
bt = open(A.bericht("u1", S["runden"], "testobj")).read()
pruef("Merge-Buch" in bt and "vor Kette" in bt and "auto0s1" in bt, "Bericht: Merge-Buch mit Herkunftslauf und Kette")

# Zweig mit rotem Test wird nicht gemergt
S = szenario(rot_schnell=("auto-auto0s2-1",), tag="s2")
EV = S["EV"]; E1 = S["runden"][1]
pruef(any(l_["zweig"] == "auto-auto0s2-1" and "Schnelltest rot" in "; ".join(l_["gruende"]) for l_ in E1["liegen"]), "Zweig mit rotem Schnelltest liegt (Grund Schnelltest rot)")
pruef([g["zweig"] for g in E1["gemergt"]] == ["auto-auto0s2-0"], f"nur der gruene Zweig wird gemergt ({[g['zweig'] for g in E1['gemergt']]})")
ke = idx(EV, lambda e: e[0] == "kette_ende" and e[1].startswith("auto1"))
pruef(not any(e[0] == "mergen" and e[1] == "int" and e[2] == "auto-auto0s2-1" for e in EV[ke:]), "roter Zweig kommt nach Kettenende nicht in die Integration (kein halber Merge)")
pruef("auto-auto0s2-1" in open(A.ZWEIGE_ENTSCHIEDEN).read(), "roter Zweig mit Grund in zweige_entschieden (nie still)")

# Kurzkette rot fuer die Kombination -> Praefix (erster Zweig) gemergt, der zweite zurueckgestellt und in der naechsten Kette neu geprobt
S = szenario(kk_rot_mit=("auto-auto0s3-1",), tag="s3")
EV = S["EV"]; E1 = S["runden"][1]
pruef([g["zweig"] for g in E1["gemergt"]] == ["auto-auto0s3-0"], f"Kurzkette rot fuer Kombination: Praefix gemergt, zweiter Zweig nicht ({[g['zweig'] for g in E1['gemergt']]})")
pr = [e for e in EV if e[0] == "schnelltest" and "auto-auto0s3-1" in e[1]]
pruef(len(pr) == 2, f"zurueckgestellter Zweig wird in der naechsten Kette neu geprobt ({len(pr)} Schnelltest-Laeufe)")
pruef(any(l_["zweig"] == "auto-auto0s3-1" for l_ in S["runden"][2]["liegen"]), "nach 2 Versuchen: Zweig liegt mit Grund (Bericht)")

# main ohne gruene Kurzkette zum neuen Commit (z. B. Merge-Commit): Kurzkette auf main VOR der naechsten Kette
S = szenario(kg_nach_merge=False, tag="s4")
EV = S["EV"]; km = idx(EV, lambda e: e[0] == "kurzkette" and e[1] == "main"); ks = idx(EV, lambda e: e[0] == "kette_start" and e[1].startswith("auto2"))
pruef(km is not None and ks is not None and km < ks, "ohne gruene Kurzkette zum neuen main-Commit: Kurzkette (bleibt Pflicht) VOR der naechsten Kette")

# STOP waehrend Kette N+1: kein Merge, keine neue Kette, Agenten beendet, Bericht schreibbar
S = szenario(stop_in_kette=1, tag="s5")
EV = S["EV"]
pruef(not any(e[0] == "kette_start" and e[1].startswith("auto2") for e in EV) and not any(e[0] == "mergen" and e[1] == "R0" for e in EV), "STOP-Datei wirkt: keine weitere Kette, kein Merge nach main")
pruef(not any(e[0] == "R0_SCHREIBT" for e in EV) and S["H"]["live"] == 0, f"STOP: R0 unberuehrt, keine Agenten mehr aktiv (live {S['H']['live']})")
pruef(any("STOP" in z for z in S["Z"]) and os.path.exists(A.bericht("u5", S["runden"], "testobj")), "STOP wird laut protokolliert, Bericht entsteht")
S = szenario(stop_mitten=True, tag="s6")
EV = S["EV"]
pruef(any("STOP/Zeitdeckel beim Warten" in z for z in S["Z"]) and not any(e[0] == "kette_start" and e[1].startswith("auto2") for e in EV)
      and not any(e[0] in ("mergen", "R0_SCHREIBT") and (e[0] == "R0_SCHREIBT" or e[1] == "R0") for e in EV) and S["H"]["live"] == 0 and S["runden"][-1].get("ende") == "warten",
      "STOP mitten in der Kette: kein Merge, keine neue Kette, Agenten beendet, Runde endet laut")
pruef(len([l_ for l_ in S["runden"][-1]["liegen"] if "vor dem Merge" in "; ".join(l_["gruende"]) and not l_["entscheiden"]]) == 2 and any("nicht gemergt (Schleife endet)" in z for z in S["Z"]),
      "STOP mitten: die zwei bereits gruen geprobten Zweige werden als 'vor dem Merge liegen geblieben' gemeldet (nicht abgelehnt, nicht gemergt)")
# 08.12.2026 LEERLAUF (Nacht 07./08.12.: Kurzkette ROT -> Schleife endete, Agenten beendet, Rechner stand): naechster Lauf startet nicht ->
# Nachtfrage notiert, Agenten fuer die Befunde des letzten Laufs laufen trotzdem und werden geprobt (nichts nach main, keine neue Kette)
S = szenario(kg_nach_merge=False, main_rot=True, tag="s7")
EV = S["EV"]; Z = S["Z"]
km = idx(EV, lambda e: e[0] == "kurzkette" and e[1] == "main")
pruef(km is not None and any("wartet auf Nutzer" in z for z in Z) and not any(e[0] == "kette_start" and e[1].startswith("auto2") for e in EV),
      "Kurzkette main ROT: keine neue Kette, Protokoll 'wartet auf Nutzer'")
nf_txt = open(NF_TEST).read() if os.path.exists(NF_TEST) else ""
pruef("Auto-Schleife: Kurzkette main nicht gruen" in nf_txt and "BAUWEISE gesunken" in nf_txt, "Kurzkette main ROT: Nachtfrage mit ROT-Grund notiert (nicht still, nachts nicht fragen)")
nach = [e for e in EV[km:] if e[0] == "agent_start"]
pruef(len(nach) >= 1 and all(e[1].startswith("auto_auto1") for e in nach), f"AUSLAUFEN: Agenten fuer die Befunde des letzten Laufs starten trotzdem ({[e[1] for e in nach]})")
pruef(not any(e[0] == "agent_terminate" for e in EV[km:]) and any(e[0] == "agent_ende" for e in EV[km:]) and S["H"]["live"] == 0,
      "AUSLAUFEN: Agenten arbeiten fertig (nicht abgebrochen)")
pruef(any(e[0] == "schnelltest" and "auto-auto1" in e[1] for e in EV[km:]), "AUSLAUFEN: fertige Zweige werden geprobt (Integrationskopie)")
pruef(not any(e[0] == "mergen" and e[1] == "R0" for e in EV[km:]) and not any(e[0] == "R0_SCHREIBT" for e in EV[km:]), "AUSLAUFEN: nichts nach main")
pruef(any("AUSLAUFEN fertig" in z for z in Z) and "wartet auf Nutzer" in str(S["runden"][-1].get("ende")), "AUSLAUFEN endet laut, Runde traegt den Grund")
for n_, v_ in _ORIG.items(): setattr(A, n_, v_)
_sh0 = A.sh
A.sh = lambda cmd, cwd=None, deckel=600, env=None: (0, "KURZKETTE gruen zum Commit abc123 (2026-12-05, 5.1 min)\n")
okg = A.kurzkette_gruen(A.R0)[0]
A.sh = lambda cmd, cwd=None, deckel=600, env=None: (8, "KURZKETTE SPERRE: kein Kurzketten-Ergebnis zum Commit abc123\n")
okr = A.kurzkette_gruen(A.R0)[0]
A.sh = lambda cmd, cwd=None, deckel=600, env=None: (8, "RUECKSCHRITT-SPERRE: 1 Tor-Befund(e) ohne Entscheidung\n")
okr2 = A.kurzkette_gruen(A.R0)[0]
A.sh = _sh0
pruef(okg is True and okr is False and okr2 is False, "kurzkette_gruen: nur 'KURZKETTE gruen' (rc 0) zaehlt; Sperre/Rueckschritt-Sperre = nicht gruen -> Kurzkette laeuft")
A.MB.mergen, A.MB.relevanz = _ORIG_MB; A.AB.versuch_eintragen = _ORIG_AB

A.main(["stop"]); pruef(A.gestoppt(), "STOP-Datei gesetzt")
pruef(A.warten(log + ".fehlt", deckel=5, schritt=1) is None, "STOP/fehlendes Log: warten endet ohne rc")
import argparse as _ap
pruef("default=0" in src and "while True" in src, "kein Nachtdeckel: --max_laeufe Standard 0 = unbegrenzt (Nutzer 04.12.)")
# 07.12. Nutzer "guenstigstes Modell": erster Versuch sonnet, Eskalation opus erst nach gescheitertem Versuch; nirgends fest "opus"
pruef(A.agent_modell(0) == "sonnet" and A.agent_modell(1) == "opus", f"Modellwahl guenstig zuerst ({A.agent_modell(0)}/{A.agent_modell(1)})")
pruef(A.MODELL_PRUEFEN == "sonnet" and '"--model", "opus"' not in src, "Pruefschritt sonnet, kein fest verdrahtetes opus")
# 08.12.2026 bereit: NUR LESEN, nennt Blocker (STOP, Rueckschritt-Sperre, Platz) und EINEN Startbefehl
_sh_b = A.sh
def _sh_bereit(cmd, cwd=None, deckel=600, env=None):
    c = " ".join(map(str, cmd))
    if "sperre" in c: return 8, "RUECKSCHRITT-SPERRE: 2 Tor-Befund(e) ohne Entscheidung\n- TOR1: x\n- TOR2: y\n"
    if "vorab_tor.py" in c: return 6, "VORAB VERWEIGERT Platz: /x frei 15.9 GB < 5.7 GB Bedarf + 15 GB Reserve\n"
    return 0, ""
A.sh = _sh_bereit
open(A.stop_pfad(), "w").write("2026-12-05 19:46:29")
Zb = []; rcb = A.bereit("testobj", Zb.append)
pruef(rcb == 3 and any("STOP-Datei" in z for z in Zb) and any("RUECKSCHRITT-SPERRE" in z and "2 Tor-Befund" in z for z in Zb) and any("Platz" in z for z in Zb),
      f"bereit: nicht bereit (rc 3) mit Blockern STOP, Rueckschritt-Sperre, Platz ({rcb})")
pruef(any("EIN Befehl" in z and "--log auto" in z and "rm -f " + A.stop_pfad() in z for z in Zb), "bereit: nennt den EINEN Startbefehl (STOP weg + job_start + --log auto)")
pruef(os.path.exists(A.stop_pfad()), "bereit aendert nichts (STOP-Datei bleibt)")
A.sh = lambda cmd, cwd=None, deckel=600, env=None: (0, "KURZKETTE gruen zum Commit abc (2026-12-08)\n") if "sperre" in " ".join(map(str, cmd)) else (0, "VORAB frei\n")
os.remove(A.stop_pfad()); _cl = A.CLAUDE; A.CLAUDE = "sh"
_jl = A.JOBLOGS; A.JOBLOGS = tmp; open(os.path.join(tmp, "kette-testobj-x1.log"), "w").write("JOB_ENDE rc=0\n")
Zb = []; rcb = A.bereit("testobj", Zb.append)
pruef(rcb == 0 and any("AUTO-SCHLEIFE BEREIT" in z for z in Zb) and A.letzter_kettenlog("testobj").endswith("kette-testobj-x1.log"), f"bereit: alles frei -> rc 0, --log auto findet das juengste Kettenlog ({rcb})")
A.sh = _sh_b; A.CLAUDE = _cl; A.JOBLOGS = _jl
print(f"test_auto_schleife: {F} Fehler"); sys.exit(1 if F else 0)
