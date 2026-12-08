#!/usr/bin/env python3
"""manifest.py - DATEILISTE fuer eine Kurzkette auf dem Pod (tools/pod_kurzkette.sh, 07.12.2026). Nur Standardbibliothek, laeuft lokal.
WARUM: Der Pod soll eine Kurzkette mit DENSELBEN absoluten Pfaden rechnen wie lokal (Stand, Repo, venvs, Fotos, SfM - Pfade stehen in den JSONs und
Fingerabdruecken des Standes, stand_huelle prueft Groesse + mtime_ns). Das Network-Volume wird auf dem Pod unter /media/oem eingehaengt (Volume-Wurzel =
/media/oem), alles andere (/home/oem/..., /usr/lib/python3/dist-packages) liegt auf dem Volume unter _pod_wurzel/<abs> und wird beim Herrichten an Ort kopiert.
S3 (rclone) kennt weder Verknuepfungen noch mtime_ns -> diese Liste traegt sie, tools/pod_kk/herrichten.py setzt sie auf dem Pod.

EINTRAG je Pfad (JSON-Zeile): p = absoluter Pfad, t = f (echte Datei, wird hochgeladen) | l (Verknuepfung, z = Ziel) | a (ATTRAPPE: nur Groesse + mtime,
dünn angelegt - fuer Fingerabdruecke/Verzeichnislisten; jeder LESENDE Zugriff darauf ist auf dem Pod ein ROTER Fund, tools/pod_kk/spur_pruefen.py),
s = Groesse, m = mtime_ns, x = 1 wenn ein Fingerabdruck des Standes Groesse+mtime prueft, v = Pfad auf dem Volume (relativ zur Volume-Wurzel).
QUELLEN: (1) GANZ echt: Stand, Repo (--repo), venvs (venv-seg, venv-colmap, ~/.venvs/rcpark, torch_geteilt), System-dist-packages, .git des Haupt-Repos;
(2) BEDARF = 'eingaben' der Stufen-Spur (stufen_spur.jsonl des Datenordners) des Laufs, aus dem der Stand eingefroren wurde, fuer die Stufen der Kurzkette
(--stufen_log <kurzkette.log> = Stufennamen daraus, sonst ALLE Stufen jenes Laufs) -> echt, Geschwister im selben Ordner: klein (<= KLEIN) echt, sonst Attrappe;
(3) Fingerabdruck-Pfade des Standes (stand_huelle 'fest'): Datei/Ordner wie (2); (4) Haupt-Arbeitsbaum (stand.json 'repo', die Kurzkette verknuepft darauf):
klein echt, gross Attrappe (ausser Bedarf). Nie: ~/.runpod, ~/.ssh, ~/.config, ~/.gnupg (Geheimnisse) -> rc 3.
Aufruf: manifest.py --stand S --repo R [--stufen_log L] [--aus DIR]  -> DIR/manifest.jsonl, DIR/manifest_kopf.json (Zahlen), rc 0; 3 = Geheimnis/Aufruf.
Test: tools/test_pod_kurzkette.sh (synthetisch).
"""
import os, glob, sys, json, re, time, argparse, stat as ST

KLEIN = 1 << 20                     # ANNAHME 07.12.: Dateien <= 1 MiB immer echt hochladen (Verzeichnislisten/kleine JSONs lesen viele Stufen nebenbei)
VOL_WURZEL = "/media/oem"           # Mountpunkt des Network-Volumes auf dem Pod
ANDERS = "_pod_wurzel"              # Volume-Ordner fuer Pfade ausserhalb /media/oem
GEHEIM = ("/.runpod", "/.ssh", "/.config", "/.gnupg", "/.aws", "/.netrc", "/.git-credentials")
SYS_ERSETZEN = ("/usr/lib/python3/dist-packages", "/usr/local/lib/python3.12/dist-packages", "/usr/lib/python3.12/dist-packages")   # sys.path der venvs mit System-Paketen
VERKNUEPFT = ("pipe", "fotos", "video_frames")   # = bauteil_schleife.DATEN_VERKNUEPFT (Nur-Lese-Verknuepfungen des Standes)
# .git/worktrees: fremde Agenten-Worktrees verschwinden waehrend des Hochladens (07.12. 23:51 tar rc 2); der Pod braucht nur den EIGENEN gitdir,
# der als Wurzel von L.baum(g) eigens gelaufen wird (Wurzel wird nicht gefiltert, nur Unterordner namens worktrees).
AUSLASSEN = re.compile(r"/\.claude/worktrees(/|$)|/__pycache__(/|$)|/\.git/worktrees$")


def vol(p):
    return p[len(VOL_WURZEL) + 1:] if p.startswith(VOL_WURZEL + "/") else ANDERS + p


class Liste:
    def __init__(s): s.E = {}; s.geheim = []

    def _neu(s, p, t, st, z=None):
        if any(g in p for g in GEHEIM): s.geheim.append(p); return
        alt = s.E.get(p)
        if alt and (alt["t"] == "f" or (alt["t"] == t)): return       # echt schlaegt Attrappe
        e = dict(p=p, t=t, s=st.st_size if t != "l" else 0, m=st.st_mtime_ns, v=vol(p))
        if t == "f": e["o"] = st.st_mode & 0o7777       # Modus: rclone/S3 verliert ihn (08.12.: tools/*.sh ohne x -> git 'nicht committet')
        if z is not None: e["z"] = z
        s.E[p] = e

    def pfad(s, p, echt, fa=False):
        """Datei/Verknuepfung p: echt=True -> f, False -> klein echt sonst Attrappe. Verknuepfung: als l, Ziel NICHT verfolgt (eigener Eintrag noetig)."""
        try: st = os.lstat(p)
        except OSError: return
        if ST.S_ISLNK(st.st_mode): s._neu(p, "l", st, os.readlink(p)); return
        if not ST.S_ISREG(st.st_mode): return
        s._neu(p, "f" if (echt or st.st_size <= KLEIN) else "a", st)
        if fa and p in s.E: s.E[p]["x"] = 1                               # Fingerabdruck: Groesse + mtime muessen exakt stimmen

    def baum(s, d, echt, fa=False):
        """Ordner rekursiv (Verknuepfungen nicht verfolgt)."""
        if not os.path.isdir(d) or os.path.islink(d): s.pfad(d, echt, fa); return
        for w, dn, fn in os.walk(d):
            dn[:] = [x for x in dn if not AUSLASSEN.search(os.path.join(w, x))]
            for x in dn:
                if os.path.islink(os.path.join(w, x)): s.pfad(os.path.join(w, x), echt, fa)
            for x in fn: s.pfad(os.path.join(w, x), echt, fa)

    def geschwister(s, p):
        d = os.path.dirname(p)
        try: N = os.listdir(d)
        except OSError: return
        for x in N:
            q = os.path.join(d, x)
            if not os.path.isdir(q) or os.path.islink(q): s.pfad(q, False)

    def kette(s, p):
        """Verknuepfungen auf dem Weg zu p (z. B. stand/daten/fotos -> rc-park_daten/.../fotos) mitnehmen."""
        teile = p.split("/"); q = ""
        for t in teile[1:]:
            q += "/" + t
            if os.path.islink(q): s.pfad(q, True)


def bedarf(stand, stufen_log=None):
    """-> Menge absoluter Pfade, die die Stufen beim Lauf des Standes lasen (stufen_spur.jsonl des Datenordners, Zeitfenster lauf_start..lauf_ende)."""
    S = json.load(open(os.path.join(stand, "stand.json")))
    spur = os.path.join(S["daten"], "stufen_spur.jsonl")
    t0 = time.mktime(time.strptime(S["lauf_start"], "%Y-%m-%d %H:%M:%S")) - 60
    t1 = time.mktime(time.strptime(S["lauf_ende"], "%Y-%m-%d %H:%M:%S")) + 60
    nur = None
    if stufen_log:
        nur = set(re.findall(r"^\[\d\d:\d\d:\d\d\] (\w+):", open(stufen_log, errors="replace").read(), re.M))
        nur |= {"bestand_tor", "bestenliste_tor", "hand_vergleich", "bauweise_bilanz", "rot_inventar"}
    B, st = set(), set()
    if not os.path.exists(spur): return B, st, spur
    for z in open(spur, errors="replace"):
        try: d = json.loads(z)
        except ValueError: continue
        if not (t0 <= (d.get("start") or 0) <= t1): continue
        if nur is not None and d.get("stufe") not in nur: continue
        st.add(d.get("stufe"))
        B.update(p for p in d.get("eingaben") or [] if p.startswith("/"))
    return B, st, spur


def fest_pfade(stand):
    try: return json.load(open(os.path.join(stand, "aussen.json"))).get("fest") or {}
    except (OSError, ValueError): return {}


def bauen(stand, repo, stufen_log=None, venvs=None, sys_dirs=SYS_ERSETZEN):
    stand, repo = os.path.abspath(stand), os.path.abspath(repo)
    L = Liste(); S = json.load(open(os.path.join(stand, "stand.json"))); haupt = S.get("repo")
    for p in (stand, repo): L.kette(p); L.baum(p, True)
    gd = os.path.join(repo, ".git")
    if os.path.isfile(gd):                                    # Arbeitsbaum: .git-Datei -> gitdir + commondir ganz
        g = open(gd).read().split("gitdir:", 1)[-1].strip(); L.baum(g, True)
        try: c = os.path.normpath(os.path.join(g, open(os.path.join(g, "commondir")).read().strip())); L.baum(c, True)
        except OSError: pass
    if venvs is None and "RCPARK_POD_VENVS" in os.environ: venvs = [x for x in os.environ["RCPARK_POD_VENVS"].split(":") if x]   # Test: eigene Liste
    if "RCPARK_POD_SYS" in os.environ: sys_dirs = [x for x in os.environ["RCPARK_POD_SYS"].split(":") if x]
    for v in venvs if venvs is not None else ("/media/oem/scan/venv-seg", "/media/oem/scan/venv-colmap", os.path.expanduser("~/.venvs/rcpark"),
                                               "/media/oem/scan/torch_geteilt", os.path.expanduser("~/.local/lib/python3.12")):
        L.kette(v); L.baum(v, True)
    for d in sys_dirs: L.baum(d, True)
    if haupt and os.path.isdir(haupt):
        L.kette(haupt); L.baum(haupt, False)
        if os.path.isdir(os.path.join(haupt, ".git")): L.baum(os.path.join(haupt, ".git"), True)
    B, stufen, spur = bedarf(stand, stufen_log)
    for p in sorted(B):
        if os.path.isdir(p): continue
        L.kette(p); L.pfad(p, True); L.geschwister(p)
    vk = [os.path.realpath(os.path.join(stand, "daten", n)) for n in VERKNUEPFT if os.path.islink(os.path.join(stand, "daten", n))]
    for p, fa in fest_pfade(stand).items():
        if any(p == w or p.startswith(w + "/") for w in vk): continue   # stand_huelle: unter erklaerten Verknuepfungen kein Fingerabdruck
        L.kette(p)
        if (fa or {}).get("ordner"): L.baum(p, False, True)
        else: L.pfad(p, p in B, True)
    # 08.12. A100-Lauf 3: PREFLIGHT ROT 'fotos_dir ... tote Verknuepfung' - der Fotoordner (Nur-Lese-Verknuepfung) fehlte ganz. Er ist klein
    # (Verknuepfungen) und die Kurzkette liest Fotos je Zone (--fotos): Ordner + ALLE Linkziele echt (Schwabentor 1189 Fotos = 2,4 GB).
    def tief(p):
        """Verknuepfungsketten ganz mitnehmen (Lauf 6: schwab_auto/fotos -> schwabentor/fotos_v2 -> auslagern_...: Zwischenglied fehlte)."""
        for _ in range(40):
            L.kette(p)
            if not os.path.islink(p): return p
            L.pfad(p, True); p = os.path.normpath(os.path.join(os.path.dirname(p), os.readlink(p)))
        return p

    def fotoordner(fd):
        if not os.path.isdir(fd): return
        r = os.path.realpath(tief(fd)); L.kette(r); L.baum(r, True)
        for w, _, fn in os.walk(r):
            for x in fn:
                q = os.path.join(w, x)
                if os.path.islink(q): z = os.path.realpath(tief(q)); L.kette(z); L.pfad(z, True)
    fotoordner(os.path.join(stand, "daten", "fotos"))
    # A100/4090-Lauf 5: Stufe basis 'keine Bilder in fotos_dir .../repo/daten/schwab_auto/fotos' - objekt.json nennt weitere Fotoordner
    # (fotos_dir_quelle); relativ = unter dem Haupt-Arbeitsbaum (die Kurzkette verknuepft repo/daten dorthin).
    for oj in glob.glob(os.path.join(stand, "repo", "modelle", "*", "objekt.json")):
        try: O = json.load(open(oj))
        except (OSError, ValueError): continue
        for k, v in O.items():
            if k.startswith("fotos_dir") and isinstance(v, str) and v:
                for b in ([v] if os.path.isabs(v) else ([os.path.join(haupt, v)] if haupt else []) + [os.path.join(stand, "repo", v)]): fotoordner(b)
    return L, dict(stufen=sorted(x for x in stufen if x), n_bedarf=len(B), spur=spur, haupt=haupt, sys_ersetzen=list(sys_dirs))


def apt_pakete(ordner):
    """Systembibliotheken, die die .so-Dateien der ersetzten System-Python-Ordner brauchen -> Debian-Pakete (lokal per dpkg -S).
    08.12. Pod-Lauf 9: PIL aus /usr/lib/python3/dist-packages -> 'libimagequant.so.0: cannot open shared object file' (Generator lief nicht)."""
    import subprocess
    so = [os.path.join(w, x) for d in ordner if os.path.isdir(d) for w, _, fn in os.walk(d) for x in fn if ".so" in x]
    libs = set()
    for i in range(0, len(so), 200):
        r = subprocess.run(["ldd"] + so[i:i + 200], capture_output=True, text=True)
        for z in r.stdout.splitlines():
            if "=> /" in z:
                q = z.split("=> ", 1)[1].split(" (", 1)[0].strip()
                if not any(q.startswith(d) for d in ordner): libs.add(os.path.realpath(q))
    P = set()
    L = sorted(libs)
    for i in range(0, len(L), 200):
        r = subprocess.run(["dpkg", "-S"] + L[i:i + 200], capture_output=True, text=True)
        for z in r.stdout.splitlines():
            if ": " in z: P.update(x.strip().split(":")[0] for x in z.split(": ", 1)[0].split(","))
    return sorted(P)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--stand", required=True); ap.add_argument("--repo", required=True)
    ap.add_argument("--stufen_log"); ap.add_argument("--aus", required=True)
    ap.add_argument("--zusatz", help="Datei mit weiteren Pfaden (je Zeile), die ECHT mit muessen (pod_kurzkette.sh: Luecken/gelesene Attrappen frueherer Laeufe)")
    a = ap.parse_args(argv)
    L, K = bauen(a.stand, a.repo, a.stufen_log)
    if a.zusatz and os.path.exists(a.zusatz):
        Z = [z.strip() for z in open(a.zusatz) if z.strip()]
        for p in Z:
            if any(g in p for g in GEHEIM): continue
            L.kette(p); L.pfad(p, True)
        K["zusatz"] = len(Z)
    # 08.12. Lauf 9: Zusatz-Datei war ECHT unter rcdaten/..., dieselbe Datei aber als ATTRAPPE unter scan/... (Pfad ueber Verzeichnis-Link)
    # -> herrichten schrieb die Attrappe durch den Link ueber die echte Datei. Gleiches Ziel = echt.
    R = {os.path.realpath(p) for p, e in L.E.items() if e["t"] == "f"}
    for p in [p for p, e in L.E.items() if e["t"] == "a" and os.path.realpath(p) in R]:
        del L.E[p]; L.pfad(p, True)
    if L.geheim:
        print(f"FEHLER: {len(L.geheim)} Pfade mit Geheimnissen in der Liste (z. B. {L.geheim[0]}) - nie hochladen"); return 3
    os.makedirs(a.aus, exist_ok=True)
    with open(os.path.join(a.aus, "manifest.jsonl.tmp"), "w") as f:
        for p in sorted(L.E): f.write(json.dumps(L.E[p], ensure_ascii=False) + "\n")
    os.replace(os.path.join(a.aus, "manifest.jsonl.tmp"), os.path.join(a.aus, "manifest.jsonl"))
    n = {t: sum(1 for e in L.E.values() if e["t"] == t) for t in "fla"}
    gb = {t: round(sum(e["s"] for e in L.E.values() if e["t"] == t) / 1e9, 3) for t in "fa"}
    K.update(eintraege=len(L.E), anzahl=n, gb=gb, stand=os.path.abspath(a.stand), repo=os.path.abspath(a.repo))
    K["apt"] = apt_pakete(K.get("sys_ersetzen") or [])
    json.dump(K, open(os.path.join(a.aus, "manifest_kopf.json"), "w"), indent=1, ensure_ascii=False)
    print(f"MANIFEST: {len(L.E)} Eintraege (echt {n['f']} = {gb['f']} GB, Verknuepfungen {n['l']}, Attrappen {n['a']} = {gb['a']} GB duenn), "
          f"Bedarf {K['n_bedarf']} Pfade aus {len(K['stufen'])} Stufen ({K['spur']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
