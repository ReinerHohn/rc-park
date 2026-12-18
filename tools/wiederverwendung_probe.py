#!/usr/bin/env python3
"""wiederverwendung_probe.py - NULLPAAR + TREFFER einer Stufe an einem VORHANDENEN Kurzlauf-Ordner, ohne ihn zu veraendern (10.12.2026, Plan B1).
Verwandt: tools/ergebnis_wiederverwendung.py (Mechanismus), tools/vorziehen.py (Overlay-Namensraum unshare -rm, gleiche Technik).
Je Durchgang ein eigener Namensraum: overlay ueber den Laufordner (lower = Lauf, upper = frischer Ordner unter --arbeit) -> die Stufe schreibt NIE in den
fremden Lauf (Klasse 10 klassen-absicherung). Durchgaenge: 1 rechnen+ablegen, 2 gleiche Eingaben -> Treffer erwartet, 3 Schalter 0 -> frisch.
Vergleich: Ausgaben 2 (uebernommen) gegen 3 (frisch) und 1 gegen 3 (Nullpaar), normalisiert (Zeitstempel JJJJ-MM-TT HH:MM:SS, Zeitfelder *_s/sekunden, Prozessnummer pid).
Die Eingabe-Zaehlung der Stufe geht wie in der Kurzkette nach <aus>/eingabe_zaehlung.json (RCPARK_EINGABE_ZAEHLUNG).
Aufruf (als Job, GPU-Stufe): tools/job_start.sh NAME LOG python3 -I tools/wiederverwendung_probe.py --lauf <kurz_...> --stufe <name> --aus <unterordner>
     --arbeit <ordner> [--freigabe <probe_freigabe.json>] -- <befehl der stufe wie im kurzkette.log>
Ergebnis: <arbeit>/probe.json + Zeilen 'PROBE ...'; rc 0 = Treffer in 2 UND Ausgaben 2 == 3 UND 1 == 3, sonst 1.
"""
import os, re, sys, json, time, shutil, hashlib, argparse, subprocess

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
_ZEIT = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")
_ZFELD = re.compile(r'"(sekunden|zeit|pid|dauer\w*|\w+_s)": [0-9.]+')


_ZNAME = re.compile(r"^(sekunden|zeit|pid|dauer\w*|\w+_s)$")


def _json_norm(o):
    """15.12.2026 H2: Zeitfelder auch VERSCHACHTELT (bestenliste_tor.json zonen_tor.zone.sekunden = {belegung, gesamt}: Wanduhr, kein Ergebnis) -> 0;
    Zeitstempel -> <Z>. Nur Felder, deren NAME eine Zeit ist (gleiche Namensregel wie _ZFELD)."""
    if isinstance(o, dict): return {k: (_zeit_null(v) if _ZNAME.match(k) else _json_norm(v)) for k, v in o.items()}
    if isinstance(o, list): return [_json_norm(v) for v in o]
    if isinstance(o, str): return _ZEIT.sub("<Z>", o)
    return o


def _zeit_null(v):
    if isinstance(v, dict): return {k: _zeit_null(x) for k, x in v.items()}
    if isinstance(v, (int, float)) and not isinstance(v, bool): return 0
    return _json_norm(v)


def abdruck(d):
    """{rel: sha1 normalisiert} aller Dateien eines Ordners (Text: Zeitstempel + Zeitfelder normalisiert)."""
    r = {}
    for w, _, fs in os.walk(d):
        for f in fs:
            if f == ".wiederverwendet.json": continue
            p = os.path.join(w, f); b = open(p, "rb").read()
            if f.endswith(".json") and b"\0" not in b[:8192]:
                try: r[os.path.relpath(p, d)] = hashlib.sha1(json.dumps(_json_norm(json.loads(b)), sort_keys=True).encode()).hexdigest(); continue
                except ValueError: pass
            if b"\0" not in b[:8192]:
                try: b = _ZFELD.sub(lambda m: f'"{m.group(1)}": 0', _ZEIT.sub("<Z>", b.decode("utf-8"))).encode()
                except UnicodeDecodeError: pass
            r[os.path.relpath(p, d)] = hashlib.sha1(b).hexdigest()
    return r


def vergleich(a, b):
    A, B = abdruck(a), abdruck(b)
    return sorted(k for k in set(A) | set(B) if A.get(k) != B.get(k)), len(A)


def innen(a):
    """Im Namensraum: Stufe per ergebnis_wiederverwendung.lauf, Ausgaben nach --kopie kopieren."""
    import ergebnis_wiederverwendung as EW
    env = dict(os.environ); aus = os.path.join(a.lauf, a.aus)
    if os.path.isdir(aus): shutil.rmtree(aus)                                 # im Overlay: Ausgaben des Originallaufs verdeckt, nicht geloescht
    os.makedirs(aus); env["RCPARK_EINGABE_ZAEHLUNG"] = os.path.join(aus, "eingabe_zaehlung.json")
    log = os.path.join(a.kopie, "konsole.log")
    rc, info = EW.lauf(a.stufe, a.cmd, aus, log=log, paare=[("<LAUF>", a.lauf), ("<REPO>", a.repo)], cwd=os.path.join(a.lauf, "repo"), env=env,
                       ok_rc=tuple(int(x) for x in a.ok_rc.split(",")), lauf_name=os.path.basename(a.lauf), freigabe_datei=a.freigabe)
    shutil.copytree(aus, os.path.join(a.kopie, "aus"))
    json.dump(dict(rc=rc, **{k: v for k, v in info.items() if isinstance(v, (str, int, float, bool, type(None)))}), open(os.path.join(a.kopie, "info.json"), "w"), indent=1)
    return 0


def main(argv):
    i = argv.index("--"); ap = argparse.ArgumentParser()
    for k in ("--lauf", "--stufe", "--aus", "--arbeit", "--kopie"): ap.add_argument(k)
    ap.add_argument("--repo", default=os.path.dirname(T)); ap.add_argument("--ok_rc", default="0,5"); ap.add_argument("--innen", action="store_true")
    ap.add_argument("--freigabe", default=None, help="Freigabe-Register NUR fuer die Probe (15.12.2026): eine noch nicht freigegebene Stufe legt sonst nie ab -> Durchgang 2 ohne Treffer")
    a = ap.parse_args(argv[:i]); a.cmd = argv[i + 1:]
    if a.innen: return innen(a)
    os.makedirs(a.arbeit, exist_ok=True); ab = os.path.join(a.arbeit, "ablage"); E = {}
    for n, schalter in ((1, "1"), (2, "1"), (3, "0")):
        d = os.path.join(a.arbeit, f"d{n}"); shutil.rmtree(d, ignore_errors=True)
        for s in ("upper", "work", "kopie"): os.makedirs(os.path.join(d, s))
        inner = [sys.executable, "-I", os.path.abspath(__file__), "--innen", "--lauf", a.lauf, "--stufe", a.stufe, "--aus", a.aus, "--kopie", os.path.join(d, "kopie"),
                 "--repo", a.repo, "--ok_rc", a.ok_rc] + (["--freigabe", a.freigabe] if a.freigabe else []) + ["--"] + a.cmd
        sh = (f"mount -t overlay overlay -o lowerdir={a.lauf},upperdir={d}/upper,workdir={d}/work {a.lauf} && exec " + " ".join(f"'{x}'" for x in inner))
        env = dict(os.environ, RCPARK_WIEDERVERWENDUNG=schalter, RCPARK_WIEDERVERWENDUNG_DIR=ab)
        t = time.time(); rc = subprocess.run(["unshare", "-rm", "sh", "-c", sh], env=env).returncode
        I = json.load(open(os.path.join(d, "kopie", "info.json"))) if os.path.exists(os.path.join(d, "kopie", "info.json")) else {}
        E[n] = dict(rc=rc, wand_s=round(time.time() - t, 1), info=I)
        print(f"PROBE Durchgang {n} (Schalter {schalter}): rc {rc}, {E[n]['wand_s']} s, {I.get('zeile')} | {I.get('ablage')}", flush=True)
    k = lambda n: os.path.join(a.arbeit, f"d{n}", "kopie", "aus")
    v23, n23 = vergleich(k(2), k(3)); v13, n13 = vergleich(k(1), k(3))
    ok = bool(E[2]["info"].get("wiederverwendet")) and not v23 and not v13 and all(E[n]["rc"] == 0 for n in E)
    R = dict(stufe=a.stufe, lauf=a.lauf, durchgaenge=E, uebernommen_gleich_frisch=dict(abweichend=v23, dateien=n23), nullpaar=dict(abweichend=v13, dateien=n13),
             gespart_s=round(E[3]["wand_s"] - E[2]["wand_s"], 1), urteil="GRUEN" if ok else "ROT")
    json.dump(R, open(os.path.join(a.arbeit, "probe.json"), "w"), indent=1, ensure_ascii=False)
    print(f"PROBE {a.stufe}: {R['urteil']} - Treffer {E[2]['info'].get('wiederverwendet')}, uebernommen==frisch {not v23} ({n23} Dateien, abweichend {v23[:3]}), "
          f"Nullpaar {not v13} (abweichend {v13[:3]}), Wandzeit frisch {E[3]['wand_s']} s / uebernommen {E[2]['wand_s']} s", flush=True)
    return 0 if ok else 1


def nachvergleich(arbeit):
    """Vergleich einer fertigen Probe (<arbeit>/d1..d3/kopie/aus) neu rechnen, ohne die Stufe erneut laufen zu lassen -> (abweichend 2-3, abweichend 1-3)."""
    k = lambda n: os.path.join(arbeit, f"d{n}", "kopie", "aus")
    return vergleich(k(2), k(3))[0], vergleich(k(1), k(3))[0]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
