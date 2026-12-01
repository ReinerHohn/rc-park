#!/usr/bin/env python3
"""zweige_inventur.py [--wurzel DIR] [--basis origin/main] [--aus PREFIX] [--tage 14] [--allowlist DATEI] - ZWEIG-INVENTUR: was ist NICHT in main? (28.11.2026)
Anlass (Nutzer 28.11.: "Ich will nichts verlieren. Wie konnte das passieren?"): Integrationszweig merge-1128 (171 Commits) lag neben main, Ketten 1128e/f
liefen ohne ihn (~2 h); ~100 Zweige seit 20.11. nicht in main, ~93 davon NUR LOKAL. Niemand hat je gefragt, welche Zweige offen sind.
Verwandt: tools/kette_codestand.py (Kette bricht ab, wenn ein Integrationszweig fehlt), tools/zweige_sichern.sh (nicht gemergte Zweige nach
origin/sicherung-zweige/<name>), tools/kreis_regler.py (raeumt Kreis-Worktrees). Vorlaeufer: keiner (nur `git branch --no-merged main` von Hand).

Listet lokale Zweige mit Commits, die nicht in der Basis (origin/main, sonst main) sind; je Zweig: eigene Commits, Alter (Tage seit letztem Commit),
Betreff, 'in Integrationszweig X enthalten', 'nur lokal (nicht auf origin)' (weder origin/<name> noch origin/sicherung-zweige/<name> enthaelt die Spitze),
Worktree-Pfad. Ausnahmen per Muster (Standard kreis/*, sicherung*). Allowlist Doku/projekt/pipeline/zweige_bewusst.md: Zeilen "- `zweig` - Grund".
Integrationszweige = tools/integrationszweige.txt + lokale Zweige merge-* / integ-* / merge-probe-* / mp<N>-*.
Bericht: <aus>.json + <aus>.md (Standard /media/oem/scan/rc-park_daten/zweige_inventur/zweige_inventur).
rc: 0 = nichts gefaehrdet, 3 = mindestens ein Zweig juenger als --tage mit eigenen Commits weder in main noch in der Allowlist noch auf origin
     (-> `bash tools/zweige_sichern.sh` empfehlen, dann mergen oder mit Grund in die Allowlist), 1 = kein Git.
"""
import os, sys, re, json, time, fnmatch, subprocess, argparse

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER)
ALLOWLIST = os.path.join(R0, "Doku", "projekt", "pipeline", "zweige_bewusst.md")
AUSNAHMEN = ["kreis/*", "sicherung*"]
INTEG_MUSTER = re.compile(r"^(merge|integ|merge-probe|mp\d+)[-_]")


def _git(w, *a):
    r = subprocess.run(["git", "-C", w, *a], capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout


def allowlist_lesen(p):
    """Zeilen "- `zweig` - Grund"; hat die Datei einen Abschnitt '## Bewusst ...', zaehlt nur dieser (Fliesstext davor nennt auch Werkzeuge in Backticks)."""
    out = {}
    try:
        T = open(p, encoding="utf-8").read().splitlines()
        k = [i for i, z in enumerate(T) if z.startswith("## Bewusst")]
        for z in (T[k[0] + 1:] if k else T):
            if k and z.startswith("## "): break
            m = re.match(r"\s*[-*]\s*`([^`]+)`\s*[-:–]?\s*(.*)", z)
            if m: out[m.group(1).strip()] = m.group(2).strip()
    except OSError: pass
    return out


def _vorfahr(w, a, b): return _git(w, "merge-base", "--is-ancestor", a, b)[0] == 0


def inventur(wurzel=R0, basis=None, tage=14, allowlist=ALLOWLIST, ausnahmen=AUSNAHMEN, integration=None):
    if _git(wurzel, "rev-parse", "--git-dir")[0] != 0: return dict(rc=1, fehler=f"kein Git: {wurzel}", zweige=[])
    if not basis: basis = "origin/main" if _git(wurzel, "rev-parse", "-q", "--verify", "origin/main")[0] == 0 else "main"
    AL = allowlist_lesen(allowlist); jetzt = time.time()
    _, o = _git(wurzel, "for-each-ref", f"--no-merged={basis}", "--format=%(refname:short)\t%(objectname)\t%(committerdate:unix)\t%(subject)", "refs/heads")
    lokal = [z.split("\t", 3) for z in o.splitlines() if z.count("\t") >= 3]
    _, o = _git(wurzel, "for-each-ref", "--format=%(refname:short)\t%(objectname)", "refs/remotes/origin")
    fern = dict(z.split("\t", 1) for z in o.splitlines() if "\t" in z)
    _, o = _git(wurzel, "worktree", "list", "--porcelain"); wt, pfad = {}, None
    for z in o.splitlines():
        if z.startswith("worktree "): pfad = z[9:]
        elif z.startswith("branch refs/heads/"): wt[z[18:]] = pfad
    try: from kette_codestand import integrationszweige as _iz; iz_liste = _iz()
    except Exception: iz_liste = []
    alle_lokal = [z.split("\t")[0] for z in _git(wurzel, "for-each-ref", "--format=%(refname:short)\t", "refs/heads")[1].splitlines()]
    integ = list(dict.fromkeys((integration if integration is not None else iz_liste + [b for b in alle_lokal if INTEG_MUSTER.match(b)])))
    integ = [b for b in integ if b in alle_lokal]
    Z = []
    for name, sha, t, betreff in lokal:
        if any(fnmatch.fnmatch(name, m) for m in ausnahmen): continue
        n = int((_git(wurzel, "rev-list", "--count", f"{basis}..{sha}")[1] or "0").strip() or 0)
        if n == 0: continue
        alter = round((jetzt - int(t)) / 86400.0, 1)
        auf_origin = [r for r in (f"origin/{name}", f"origin/sicherung-zweige/{name}") if r in fern and (fern[r] == sha or _vorfahr(wurzel, sha, r))]
        in_int = [b for b in integ if b != name and _vorfahr(wurzel, sha, b)]
        bewusst = name in AL
        gefahr = alter < tage and not bewusst and not auf_origin
        Z.append(dict(zweig=name, commits=n, alter_tage=alter, betreff=betreff[:120], spitze=sha[:9], in_integration=in_int, auf_origin=auf_origin,
                      nur_lokal=not auf_origin, bewusst=bewusst, grund=AL.get(name, ""), worktree=wt.get(name, ""), gefahr=gefahr))
    Z.sort(key=lambda e: (not e["gefahr"], e["alter_tage"]))
    return dict(rc=3 if any(e["gefahr"] for e in Z) else 0, zeit=time.strftime("%Y-%m-%d %H:%M"), basis=basis, tage=tage, wurzel=os.path.realpath(wurzel),
                allowlist=allowlist, integrationszweige=integ, zweige=Z, n_gefahr=sum(e["gefahr"] for e in Z), n_nur_lokal=sum(e["nur_lokal"] for e in Z),
                n_nicht_bewusst=sum(not e["bewusst"] for e in Z))


def md(J):
    L = [f"# Zweig-Inventur {J['zeit']} (Basis {J['basis']}, tools/zweige_inventur.py)", "",
         f"{len(J['zweige'])} Zweige mit eigenen Commits nicht in {J['basis']}; {J['n_nur_lokal']} nur lokal; {J['n_gefahr']} GEFAEHRDET "
         f"(< {J['tage']} Tage, nicht in Allowlist, nicht auf origin); {J['n_nicht_bewusst']} ohne Eintrag in der Allowlist.", ""]
    for e in J["zweige"]:
        L.append(f"- {'GEFAEHRDET ' if e['gefahr'] else ''}`{e['zweig']}`: {e['commits']} Commits, {e['alter_tage']} Tage, \"{e['betreff']}\""
                 + (f"; in Integrationszweig {', '.join(e['in_integration'])} enthalten" if e["in_integration"] else "")
                 + ("; NUR LOKAL" if e["nur_lokal"] else f"; auf {', '.join(e['auf_origin'])}")
                 + (f"; bewusst: {e['grund']}" if e["bewusst"] else "") + (f"; Worktree {e['worktree']}" if e["worktree"] else ""))
    if J["rc"] == 3: L += ["", "EMPFEHLUNG: `bash tools/zweige_sichern.sh` (nach origin/sicherung-zweige/<name>), dann mergen oder mit Grund in die Allowlist."]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--wurzel", default=R0); ap.add_argument("--basis"); ap.add_argument("--tage", type=float, default=14)
    ap.add_argument("--allowlist", default=ALLOWLIST); ap.add_argument("--aus", default="/media/oem/scan/rc-park_daten/zweige_inventur/zweige_inventur")
    ap.add_argument("--kurz", action="store_true", help="nur Zusammenfassung + gefaehrdete Zweige")
    a = ap.parse_args(argv)
    J = inventur(a.wurzel, a.basis, a.tage, a.allowlist)
    if J["rc"] == 1: print("ABBRUCH:", J["fehler"]); return 1
    try:
        os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
        json.dump(J, open(a.aus + ".json", "w"), indent=1, ensure_ascii=False); open(a.aus + ".md", "w").write(md(J)); bericht = a.aus + ".{json,md}"
    except OSError as e: bericht = f"nicht geschrieben ({e})"
    T = md(J).splitlines()
    print("\n".join([T[0], T[2]] + [z for z in T[3:] if "GEFAEHRDET" in z or not a.kurz][:200 if not a.kurz else 40]))
    print(f"ZWEIG-INVENTUR rc {J['rc']}: {J['n_gefahr']} gefaehrdet, {J['n_nur_lokal']} nur lokal, {len(J['zweige'])} nicht in {J['basis']} -> {bericht}")
    return J["rc"]


if __name__ == "__main__":
    sys.exit(main())
