#!/usr/bin/env python3
"""test_merge_blocker.py (~2 s) - MERGE-BLOCKER der Auto-Schleife (tools/merge_blocker.py, tools/kurzkette.py codestand_vergleich/sperre) an einem Attrappen-Repo.
Anlass: Nacht 04./05.12.2026 0 Merges in 2 Runden - (a) auto-1204j-1 KURZKETTE GRUEN, Merge nach main brach ab an lokalen Aenderungen in modelle/INDEX.md +
modelle/inhalt/LOGBUCH_*; (b) Kurzkette main ROT nur wegen Doku-Commit ebf0fb017 (CLAUDE.md). Vorlaeufer: tools/test_kette_codestand.py (Codestand-Preflight).
  1. Doku-Commit (CLAUDE.md, .claude/, Doku/) waehrend des Laufs -> gleicher Codestand, Hinweis nennt die Dateien (ROTE PROBE: alter Code -> ROT).
  2. tools-Commit -> geaendert (ROT); uncommittete tools-Aenderung -> ROT; json unter modelle/<obj>/ -> relevant.
  3. sperre: Ergebnis zum Vorfahren + nur Doku danach -> frei, mit Zeile; tools-Commit danach -> gesperrt.
  4. Zweig mit INDEX.md-/inhalt-/Logbuch-Aenderung + lokale Aenderung an INDEX.md in main: blankes git merge bricht ab (ROTE PROBE alter Weg),
     merge_blocker.mergen merged, Logbuch hat beide Zeilen (union), Index neu erzeugt; lokale Aenderung an Datei des Merges -> nicht gemergt mit Liste;
     echter Code-Konflikt -> nicht gemergt, Abbruch sauber."""
import os, sys, json, shutil, subprocess
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import kurzkette as KK, merge_blocker as MB, pfade

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

for k, v in dict(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL="/dev/null").items(): os.environ[k] = v
B = "/media/oem/scan/rc-park_tmp"
T = __import__("tempfile").mkdtemp(prefix="mergeblocker_", dir=B) if os.path.isdir(B) and os.access(B, os.W_OK) else pfade.temp_ordner("mergeblocker_")
R = os.path.join(T, "repo"); W = os.path.join(T, "wurzel")
def g(*a, cwd=None): return subprocess.run(["git", *a], cwd=cwd or R, capture_output=True, text=True)
def datei(p, txt, mode="w", wo=None):
    q = os.path.join(wo or R, p); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, mode).write(txt)
def commit(dateien, msg, wo=None):
    for p, txt in dateien.items(): datei(p, txt, wo=wo)
    g("add", "-A", cwd=wo); g("commit", "-q", "-m", msg, cwd=wo); return g("rev-parse", "HEAD", cwd=wo).stdout.strip()
def cs(): return KK.codestand(R)

try:
    os.makedirs(R); g("init", "-q", "-b", "main")
    shutil.copy(os.path.join(os.path.dirname(HIER), ".gitattributes"), os.path.join(R, ".gitattributes"))   # echte Attribute
    BAUM = ("import os\nR=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n"
            "open(os.path.join(R,'modelle','INDEX.md'),'w').write('# erzeugt\\n'+''.join('- '+f+'\\n' for f in sorted(os.listdir(os.path.join(R,'tools')))))\n")
    C0 = commit({"tools/a.py": "x=1\n", "tools/baum_erzeugen.py": BAUM, "CLAUDE.md": "regeln\n", "modelle/INDEX.md": "# alt\n",
                 "modelle/inhalt/LOGBUCH_A.md": "# Inhalt alt\n", "modelle/LOGBUCH_A.md": "# Logbuch\n", "modelle/obj/objekt.json": "{}\n"}, "start")
    print("1. Doku-Commit waehrend des Laufs")
    A = cs(); C1 = commit({"CLAUDE.md": "regeln\nneu\n", ".claude/settings.json": "{}\n", "Doku/projekt/x.md": "d\n", "Doku/projekt/.fragen/f": "?\n"}, "doku")
    rot, hin = KK.codestand_vergleich(R, A, cs())
    pruef(rot is None, f"Doku-Commit -> gleicher Codestand (rot={rot})")
    pruef(bool(hin) and "CLAUDE.md" in hin and ".claude/settings.json" in hin and "Doku/projekt/.fragen/f" in hin, f"Hinweis nennt ignorierte Dateien: {hin}")
    alt = A["head"] != cs()["head"]          # so urteilte der alte Code (kurzkette.py ~Z.278): jeder HEAD-Wechsel = ROT
    pruef(alt, "ROTE PROBE: alter Vergleich (HEAD ungleich) haette ROT gemeldet")
    print("2. kettenrelevante Aenderungen")
    A = cs(); C2 = commit({"tools/a.py": "x=2\n"}, "tools")
    rot, hin = KK.codestand_vergleich(R, A, cs()); pruef(bool(rot) and "tools/a.py" in rot, f"tools-Commit -> ROT: {rot}")
    A = cs(); commit({"modelle/obj/objekt.json": "{\"a\": 1}\n"}, "objekt")
    rot, _ = KK.codestand_vergleich(R, A, cs()); pruef(bool(rot) and "modelle/obj/objekt.json" in rot, "modelle/<obj>/objekt.json -> ROT")
    A = cs(); datei("tools/a.py", "x=3\n")
    rot, _ = KK.codestand_vergleich(R, A, cs()); pruef(bool(rot) and "uncommittet" in rot, "uncommittete tools-Aenderung -> ROT"); g("checkout", "--", "tools/a.py")
    pruef(MB.relevanz(R, "", "abc")["relevant"] != [] and MB.relevanz(R, "deadbeef", A["head"])["relevant"] != [], "fehlender/unbekannter Commit -> relevant (nie still gleich)")
    print("3. sperre ueber Doku-Commits hinweg")
    H = cs()["head"]; os.makedirs(os.path.join(W, "ergebnisse"))
    json.dump(dict(gruen=True, rot=[], zeit="t", dauer_min=3), open(KK.ergebnis_pfad(H, W), "w"))
    commit({"README.md": "r\n", "Doku/y.md": "y\n"}, "doku 2")
    rc, t = KK.sperre(R, W); pruef(rc == 0 and H[:12] in t and "README.md" in t, f"Ergebnis Vorfahr + nur Doku -> frei: {t[:160]}")
    commit({"tools/c.py": "c=1\n"}, "tools 2")
    rc, t = KK.sperre(R, W); pruef(rc == KK.RC_SPERRE and "tools/c.py" in t, f"tools-Commit nach Ergebnis -> gesperrt: {t[:160]}")
    json.dump(dict(gruen=False, rot=["x"]), open(KK.ergebnis_pfad(cs()["head"], W), "w")); commit({"z.md": "z\n"}, "doku 3")
    rc, t = KK.sperre(R, W); pruef(rc == KK.RC_SPERRE and "ROT" in t, "rotes Ergebnis + Doku danach -> bleibt gesperrt")
    print("4. Merge mit erzeugten Dateien und Logbuch")
    g("checkout", "-q", "-b", "zweig")
    commit({"modelle/INDEX.md": "# zweig\n", "modelle/inhalt/LOGBUCH_A.md": "# Inhalt zweig\n", "tools/b.py": "b=1\n"}, "zweig index")
    datei("modelle/LOGBUCH_A.md", "zweig-zeile\n", "a"); commit({}, "zweig logbuch")
    g("checkout", "-q", "main"); commit({"modelle/INDEX.md": "# main\n", "modelle/inhalt/LOGBUCH_A.md": "# Inhalt main\n"}, "main index")
    datei("modelle/LOGBUCH_A.md", "main-zeile\n", "a"); commit({}, "main logbuch")
    datei("modelle/INDEX.md", "# lokal\n"); datei("modelle/inhalt/LOGBUCH_A.md", "# lokal\n")      # wie main-Checkout 04.12.
    K = os.path.join(T, "klon"); g("clone", "-q", R, K, cwd=T); g("fetch", "-q", "origin", "zweig:zweig", cwd=K)
    datei("modelle/INDEX.md", "# lokal\n", wo=K)
    alt = g("merge", "--no-edit", "zweig", cwd=K)
    pruef(alt.returncode != 0, "ROTE PROBE alter Weg: blankes git merge bricht ab (lokale/erzeugte Aenderung)")
    log = []; ok, t = MB.mergen(R, "zweig", log=log.append)
    pruef(ok, f"merge_blocker.mergen -> gemergt: {t}")
    pruef(os.path.exists(os.path.join(R, "tools/b.py")), "Code des Zweigs angekommen")
    lb = open(os.path.join(R, "modelle/LOGBUCH_A.md")).read(); pruef("main-zeile" in lb and "zweig-zeile" in lb, "Logbuch union: beide Zeilen")
    ix = open(os.path.join(R, "modelle/INDEX.md")).read(); pruef(ix.startswith("# erzeugt") and "b.py" in ix, "INDEX.md nach Merge neu erzeugt (enthaelt b.py)")
    pruef(any("verworfen" in z and "modelle/INDEX.md" in z for z in log), f"Logzeile nennt verworfene erzeugte Dateien: {log[:1]}")
    pruef(not g("status", "--porcelain", "--untracked-files=no").stdout.strip(), "Arbeitsbaum sauber nach Merge")
    g("checkout", "-q", "-b", "zweig2")
    commit({"modelle/INDEX.md": "# zweig2\n"}, "z2"); g("checkout", "-q", "main"); commit({"modelle/INDEX.md": "# main2\n"}, "m2")
    datei(".git/info/attributes", "modelle/INDEX.md merge\n")          # Attribut ohne Treiber (wie Rechner ohne .gitattributes-Stand) -> Textkonflikt
    ok, t = MB.mergen(R, "zweig2", log=log.append); os.remove(os.path.join(R, ".git/info/attributes"))
    pruef(ok and any("Konflikt nur in erzeugten" in z for z in log), f"Konflikt nur in erzeugter Datei -> eigene Seite + neu erzeugt: {t}")
    g("checkout", "-q", "-b", "zweig3", "HEAD~1"); commit({"tools/a.py": "x=zweig\n"}, "z3"); g("checkout", "-q", "main"); commit({"tools/a.py": "x=main\n"}, "m3")
    g("checkout", "-q", "-b", "zweig4", "main"); commit({"tools/d.py": "d=1\n"}, "z4"); g("checkout", "-q", "main"); datei("tools/d.py", "lokal\n")
    ok, t = MB.mergen(R, "zweig4", log=log.append)
    pruef(not ok and "tools/d.py" in t and "lokale" in t, f"lokale uncommittete Aenderung an Datei des Merges -> nicht gemergt, Liste: {t[:120]}")
    os.remove(os.path.join(R, "tools/d.py"))
    ok, t = MB.mergen(R, "zweig3", log=log.append)
    pruef(not ok and "tools/a.py" in t and not os.path.exists(os.path.join(R, ".git", "MERGE_HEAD")), f"Code-Konflikt -> nicht gemergt, Abbruch sauber: {t[:120]}")
finally:
    shutil.rmtree(T, ignore_errors=True)
print(f"test_merge_blocker: {len(FEHLER)} Fehler")
sys.exit(1 if FEHLER else 0)
