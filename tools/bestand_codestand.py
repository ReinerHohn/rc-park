#!/usr/bin/env python3
"""bestand_codestand.py [--ziel NAME] [--repo DIR] [--ref origin/main] [--json] - SCHUTZ: Bestand/Kurzketten-Bezug aus einem Codestand, der kein
Vorfahr von main ist (18.12.2026, Plan P0-C; Klasse 'Bestand aus Stand, der kein Vorfahr von main ist').
Anlass: der Bestand-STL f456c650 (Kurzkette kurz_20261217_164222, Rauschband/Messgeraet 6d876e) wurde im Integrations-Worktree int1217x aus der
1217x/y-Linie gebaut (Commit 96aa5df04); der eingefrorene Finder und alle Agentenzweige des 18.12. stammen aus main. int-integration-1217y hatte
388 Commits, die main fehlten - niemand sah, dass Bezug und Werkzeug aus verschiedenen Linien kamen.

Bezuege (je einer Zeile, Commit soweit vermerkt):
  stand       neuester eingefrorener Teilbau-Stand (bauteil_schleife.neuester_stand) -> stand.json 'fortgeschrieben.commit' (Kurzkette, die ihn schrieb)
              oder 'commit'; ohne Vermerk -> unbekannt.
  rauschband  tools/abweichung_rauschen.json 'objekt' -> Kurzkettenlauf kurz_* -> kurzkette_ergebnis.json 'commit' (STL des Messgeraet-Bezugs = Bestand).
  finder_bezug modelle/<ziel>/bestand/finder_bezug.json 'lauf' -> kurzkette_ergebnis.json 'commit' (Bezug der Restkarte).
ROT, wenn ein Bezug 'unbekannt' ist (Codestand nicht vermerkt oder Lauf nicht lesbar) oder sein Commit kein Vorfahr von --ref ist (Standard origin/main).
Jede rote Zeile nennt die Integrationszweige (origin/int-*, integ-*, merge-*), die den Commit enthalten, und ob einer davon in tools/integrationszweige.txt steht
(fehlt der Eintrag, sperrt kette_codestand die Kette nicht, obwohl der Bezug von dort stammt).
Exit: 0 = alle Bezuege Vorfahren von --ref, 1 = rot. Test: tools/test_bestand_codestand.py."""
import os, sys, json, glob, argparse, subprocess

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER)
sys.path.insert(0, HIER)


def _git(repo, *a):
    try:
        r = subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout.strip()
    except Exception as e:
        return 99, repr(e)


def _lade(p):
    try: return json.load(open(p))
    except Exception: return None


def _kurz_commit(lauf_dir):
    E = _lade(os.path.join(lauf_dir, "kurzkette_ergebnis.json")) if lauf_dir else None
    return (E or {}).get("commit"), os.path.join(lauf_dir or "?", "kurzkette_ergebnis.json")


def _kurz_dir(pfad, wurzel):
    """Pfad irgendwo in einem Kurzkettenlauf (…/kurz_JJJJMMTT_hhmmss/…) oder nur der Laufname -> Laufordner."""
    if not pfad: return None
    teile = str(pfad).split(os.sep)
    for i, t in enumerate(teile):
        if t.startswith("kurz_"): return os.sep.join(teile[:i + 1]) if i else os.path.join(wurzel, t)
    return None


def bezuege(repo, ziel, kurz_wurzel=None, teilbau_wurzel=None):
    """-> Liste dict(name, commit|None, quelle, hinweis)."""
    kurz_wurzel = kurz_wurzel or os.path.join(os.environ.get("RCPARK_KURZKETTE_WURZEL", "/media/oem/rcdaten/rc-park_kurzkette"), ziel)
    teilbau_wurzel = teilbau_wurzel or os.environ.get("RCPARK_TEILBAU_WURZEL", "/media/oem/rcdaten/rc-park_teilbau")
    out = []
    st = sorted(glob.glob(os.path.join(teilbau_wurzel, ziel, "stand_*", "stand.json")))
    if st:
        S = _lade(st[-1]) or {}; fg = S.get("fortgeschrieben") or {}
        c = fg.get("commit") or S.get("commit")
        out.append(dict(name="stand", commit=c, quelle=st[-1],
                        hinweis=None if c else "stand.json ohne 'commit'/'fortgeschrieben.commit' (voller Lauf vermerkt nur den Repo-Pfad)"))
    else:
        out.append(dict(name="stand", commit=None, quelle=os.path.join(teilbau_wurzel, ziel), hinweis="kein eingefrorener Stand gefunden"))
    rb = _lade(os.path.join(repo, "tools", "abweichung_rauschen.json")) or {}
    kd = _kurz_dir(rb.get("objekt"), kurz_wurzel); c, q = _kurz_commit(kd)
    out.append(dict(name="rauschband", commit=c, quelle=q, stl=rb.get("stl_sha1"), finder=rb.get("finder_version"),
                    hinweis=None if c else f"Rauschband-Objekt {rb.get('objekt')!r} ohne lesbaren Kurzkettenlauf"))
    fb = _lade(os.path.join(repo, "modelle", ziel, "bestand", "finder_bezug.json")) or {}
    kd = _kurz_dir(fb.get("lauf") or fb.get("stl"), kurz_wurzel); c, q = _kurz_commit(kd)
    out.append(dict(name="finder_bezug", commit=c, quelle=q, stl=fb.get("stl_sha1"), finder=fb.get("finder_version"),
                    hinweis=None if c else f"finder_bezug.json Lauf {fb.get('lauf')!r} ohne lesbaren Kurzkettenlauf"))
    return out


def integrationszweige(repo):
    import kette_codestand as KC
    return KC.integrationszweige(os.path.join(repo, "tools", "integrationszweige.txt"))


def pruefen(repo, ziel, ref="origin/main", B=None, liste=None):
    """-> (rot: list[str], zeilen: list[str])."""
    B = bezuege(repo, ziel) if B is None else B
    iz = integrationszweige(repo) if liste is None else liste
    rot, zeilen = [], []
    for b in B:
        c = b.get("commit")
        if not c:
            m = f"BESTAND-CODESTAND {b['name']}: unbekannt - {b.get('hinweis')} ({b['quelle']}); Codestand im Lauf vermerken"
            rot.append(m); zeilen.append(m); continue
        rc_e, _ = _git(repo, "cat-file", "-e", c + "^{commit}")
        if rc_e != 0:
            m = f"BESTAND-CODESTAND {b['name']}: Commit {c[:9]} nicht im Repo (git fetch?) ({b['quelle']})"
            rot.append(m); zeilen.append(m); continue
        rc_a, _ = _git(repo, "merge-base", "--is-ancestor", c, ref)
        if rc_a == 0:
            zeilen.append(f"BESTAND-CODESTAND {b['name']}: Commit {c[:9]} ist Vorfahr von {ref} - ok"); continue
        _, enth = _git(repo, "branch", "-a", "--contains", c, "--format=%(refname:short)")
        enth = [z.strip() for z in enth.splitlines() if z.strip()]
        integ = [z for z in enth if any(k in z.split("/")[-1] for k in ("int-", "integ", "merge-", "int1"))]
        gelistet = [z for z in integ if z.split("/", 1)[-1] in iz or z in iz]
        m = (f"BESTAND-CODESTAND {b['name']}: Commit {c[:9]} ist KEIN Vorfahr von {ref} ({b['quelle']}); enthalten in "
             f"{', '.join(integ[:6]) or 'keinem Integrationszweig'}; in tools/integrationszweige.txt: {', '.join(gelistet) or 'NEIN'}"
             f" -> Bezug stammt aus einer anderen Codelinie als {ref}: Linie nach {ref} bringen (Probe-Merge) oder Bezug neu aus {ref} bauen")
        rot.append(m); zeilen.append(m)
    return rot, zeilen


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ziel", default="schwabentor-1122"); ap.add_argument("--repo", default=R0); ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rot, zeilen = pruefen(a.repo, a.ziel, a.ref)
    if a.json: print(json.dumps(dict(rot=rot, zeilen=zeilen, ref=a.ref), ensure_ascii=False, indent=1))
    else:
        for z in zeilen: print(z)
        print(f"BESTAND-CODESTAND {'ROT' if rot else 'GRUEN'}: {len(rot)} von {len(zeilen)} Bezuegen nicht aus {a.ref}")
    return 1 if rot else 0


if __name__ == "__main__":
    sys.exit(main())
