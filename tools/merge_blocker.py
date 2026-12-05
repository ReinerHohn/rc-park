#!/usr/bin/env python3
"""merge_blocker.py - MERGE-BLOCKER der Auto-Schleife beheben (05.12.2026, Methoden-Review Punkt 3 + W2; Nacht 04./05.12.: 0 Merges in 2 Runden).
WARUM: (a) Zweig auto-1204j-1 war KURZKETTE GRUEN, der Merge nach main brach ab an lokalen Aenderungen der ERZEUGTEN Dateien modelle/INDEX.md und
modelle/inhalt/LOGBUCH_KETTE_LAUFZEIT_2026-11-29.md (auto_schleife.py prueft vorher nur tools/). (b) Kurzkette auf main ROT nur wegen eines reinen
Doku-Commits (CLAUDE.md, ebf0fb017): kurzkette.py wertete jeden HEAD-Wechsel als 'Codestand geaendert'.
Verwandt: tools/kurzkette.py (codestand, lauf, sperre nutzen relevanz()), tools/auto_schleife.py (merge_versuch nutzt mergen()), tools/baum_erzeugen.py (erzeugt die Indexdateien neu), tools/json_merge.py (Treiber jsontabelle),
.gitattributes (merge=erzeugt / merge=union), tools/rechner_einrichten.sh. Test: tools/test_merge_blocker.py.

KETTENRELEVANZ (relevanz): ein Pfad ist NICHT kettenrelevant, wenn er (1) auf .md endet (Doku, erzeugte Indexe, Logbuecher - die Kette liest kein Markdown
als Eingabe; kurzkette.codestand ignoriert *.md schon seit 30.11. bei uncommitteten Aenderungen), (2) unter .claude/ liegt (Hooks/Skills/Einstellungen der
Agenten, nicht der Kette) oder (3) unter Doku/ liegt (Wissensbaum). ALLES andere gilt als relevant (im Zweifel relevant): tools/**, modelle/<obj>/*.json,
*.py, daten/, tests/, .gitattributes, .gitignore ... Fehlt ein Commit oder scheitert git diff -> relevant (nie still gruen).
  python3 -I tools/merge_blocker.py relevanz <repo> <c0> <c1>  -> JSON {relevant:[...], ignoriert:[...]}, rc 0 gleich / 1 geaendert
  python3 -I tools/merge_blocker.py mergen <repo> <zweig>     -> Merge ohne Abbruch an erzeugten Dateien, danach baum_erzeugen; rc 0 ok / 1 nicht gemergt
MERGE (mergen): lokale uncommittete Aenderungen an Dateien, die der Merge anfasst (ausser erzeugten) -> nicht gemergt, Liste im Text. Erzeugte Dateien (ERZEUGT) werden vor dem Merge lokal verworfen (sie entstehen danach ohnehin neu - Logzeile nennt sie), Konflikte NUR in
erzeugten Dateien -> 'ours' + Neuerzeugung; jeder andere Konflikt -> merge --abort, rc 1 mit Dateiliste. Treiber 'erzeugt' (= true, behaelt ours) wird
im Repo eingerichtet. Logbuecher laufen ueber .gitattributes merge=union (beide Seiten bleiben).
"""
import os, sys, json, fnmatch, subprocess

ERZEUGT = ["modelle/INDEX.md", "modelle/archiv/INDEX.md", "tools/INDEX.md", "tools/index/*", "modelle/inhalt/*"]   # tools/baum_erzeugen.py schreibt sie
IGNORIERT_PRAEFIX = (".claude/", "Doku/")


def _git(repo, *a, timeout=120):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, timeout=timeout)


def ist_kettenrelevant(pfad):
    p = pfad.strip().strip('"')
    return not (p.endswith(".md") or p.startswith(IGNORIERT_PRAEFIX))


def relevanz(repo, c0, c1):
    """-> dict(relevant=[...], ignoriert=[...]) der Pfade, die sich zwischen c0 und c1 aendern. Gleiche Commits -> beide leer.
    Fehlender Commit / git-Fehler -> relevant=['<grund>'] (nie still gleich)."""
    if c0 == c1 and c0: return dict(relevant=[], ignoriert=[])
    if not (c0 and c1): return dict(relevant=[f"<Commit fehlt: {c0!r} -> {c1!r}>"], ignoriert=[])
    r = _git(repo, "diff", "--name-only", "--no-renames", f"{c0}..{c1}")
    if r.returncode: return dict(relevant=[f"<git diff {c0[:12]}..{c1[:12]} scheiterte: {r.stderr.strip()[:120]}>"], ignoriert=[])
    fl = [z for z in r.stdout.splitlines() if z.strip()]
    return dict(relevant=[f for f in fl if ist_kettenrelevant(f)], ignoriert=[f for f in fl if not ist_kettenrelevant(f)])


def ist_erzeugt(pfad):
    return any(fnmatch.fnmatch(pfad, m) for m in ERZEUGT)


def treiber_einrichten(repo):
    """Merge-Treiber 'erzeugt' (behaelt die eigene Seite, Exit 0) - .gitattributes verweist darauf; ohne Einrichtung faellt git auf Textmerge zurueck."""
    if _git(repo, "config", "--get", "merge.erzeugt.driver").stdout.strip() != "true":
        _git(repo, "config", "merge.erzeugt.name", "erzeugte Indexdatei: eigene Seite behalten, danach baum_erzeugen")
        _git(repo, "config", "merge.erzeugt.driver", "true")


def erzeugte_lokal_verwerfen(repo):
    """Uncommittete Aenderungen an ERZEUGTEN, versionierten Dateien verwerfen (werden nach dem Merge neu erzeugt). -> Liste der Pfade."""
    st = _git(repo, "status", "--porcelain", "--untracked-files=no").stdout.splitlines()
    pf = [z[3:].strip().strip('"') for z in st if len(z) > 3]
    weg = [p for p in pf if ist_erzeugt(p)]
    if weg: _git(repo, "checkout", "HEAD", "--", *weg)
    return weg


def lokale_kollision(repo, zweig):
    """Uncommittete Aenderungen in repo (ausser ERZEUGT - die verwirft mergen) an Dateien, die der Merge von zweig anfasst -> Liste (leer = frei).
    Fall auto-1204j-1 (04.12.): git merge brach an lokalen Aenderungen ab; vorher wurde nur tools/ geprueft. Fehler beim Diff -> ['<grund>'] (nie still frei)."""
    r = _git(repo, "diff", "--name-only", "--no-renames", f"HEAD...{zweig}")
    if r.returncode: return [f"<git diff HEAD...{zweig} scheiterte: {r.stderr.strip()[:120]}>"]
    zw = set(z for z in r.stdout.splitlines() if z.strip())
    st = _git(repo, "status", "--porcelain").stdout.splitlines()
    lokal = [z[3:].strip().strip('"') for z in st if len(z) > 3]
    return [p for p in lokal if p in zw and not ist_erzeugt(p)]


def index_neu(repo, msg):
    """baum_erzeugen im Repo, erzeugte Dateien committen (nur wenn geaendert). -> Textzeile."""
    be = os.path.join(repo, "tools", "baum_erzeugen.py")
    if not os.path.exists(be): return "INDEX NICHT NEU ERZEUGT: tools/baum_erzeugen.py fehlt"
    r = subprocess.run([sys.executable, "-I", be], cwd=repo, capture_output=True, text=True, timeout=600)
    if r.returncode: return f"INDEX NICHT NEU ERZEUGT: baum_erzeugen rc {r.returncode}: {(r.stderr or r.stdout).strip()[-200:]}"
    da = [d for d in (m.rstrip("*").rstrip("/") for m in ERZEUGT) if os.path.exists(os.path.join(repo, d))]
    _git(repo, "add", "--", *da)
    if _git(repo, "diff", "--cached", "--quiet", "--", *da).returncode == 0: return "Index unveraendert"
    c = _git(repo, "commit", "-q", "-m", msg, "--", *da)          # nur die erzeugten Pfade - fremde gestagte Dateien bleiben unberuehrt
    return "Index neu erzeugt + committet" if c.returncode == 0 else f"INDEX-COMMIT SCHEITERTE: {c.stderr.strip()[:200]}"


def mergen(repo, zweig, neu_erzeugen=True, log=print):
    """git merge --no-edit <zweig> in repo ohne Abbruch an erzeugten Dateien. -> (ok, text). Jede Sonderbehandlung wird geloggt."""
    treiber_einrichten(repo)
    koll = lokale_kollision(repo, zweig)
    if koll: return False, f"lokale uncommittete Aenderungen an Dateien des Merges (erst committen/klaeren): {', '.join(koll[:8])}"
    weg = erzeugte_lokal_verwerfen(repo)
    if weg: log(f"merge_blocker: lokale Aenderungen an erzeugten Dateien verworfen (entstehen neu): {', '.join(weg[:8])}")
    r = _git(repo, "merge", "--no-edit", zweig, timeout=600)
    if r.returncode:
        konf = [z for z in _git(repo, "diff", "--name-only", "--diff-filter=U").stdout.splitlines() if z.strip()]
        if konf and all(ist_erzeugt(k) for k in konf):
            _git(repo, "checkout", "--ours", "--", *konf); _git(repo, "add", "--", *konf)
            c = _git(repo, "commit", "--no-edit", "-q")
            if c.returncode: _git(repo, "merge", "--abort"); return False, f"Merge-Commit scheiterte: {c.stderr.strip()[:200]}"
            log(f"merge_blocker: Konflikt nur in erzeugten Dateien -> eigene Seite, danach Neuerzeugung: {', '.join(konf[:8])}")
        else:
            _git(repo, "merge", "--abort")
            return False, f"Merge abgebrochen (Konflikt: {', '.join(konf[:8]) or '-'}): {(r.stdout + r.stderr).strip()[:300]}"
    t = index_neu(repo, f"merge_blocker: Index nach Merge {zweig}") if neu_erzeugen else "Index nicht neu erzeugt (neu_erzeugen=False)"
    log(f"merge_blocker: {zweig} gemergt; {t}")
    return True, t


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    if len(a) == 4 and a[0] == "relevanz":
        R = relevanz(os.path.abspath(a[1]), a[2], a[3]); print(json.dumps(R, ensure_ascii=False)); return 1 if R["relevant"] else 0
    if len(a) == 3 and a[0] == "mergen":
        ok, t = mergen(os.path.abspath(a[1]), a[2]); print(("GEMERGT: " if ok else "NICHT GEMERGT: ") + t); return 0 if ok else 1
    print(__doc__.split("\n\n")[0]); print("Aufruf: relevanz <repo> <c0> <c1> | mergen <repo> <zweig>"); return 2


if __name__ == "__main__":
    sys.exit(main())
