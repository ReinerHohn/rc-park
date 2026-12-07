#!/usr/bin/env python3
"""vergleich.py - Pod-Kurzkette gegen eine lokale Kurzkette DESSELBEN Commits/Standes (Nachweis tools/pod_kurzkette.sh, 07.12.2026). Nur Standardbibliothek.
Vergleicht: kurzkette_ergebnis.json ohne Zeit-/Pfadfelder (zeit, dauer_min, sekunden, aus, Pfade kurz_<zeit> normalisiert, 'zu langsam'-Warnung),
BAUWEISE, STL (sha1), und je Datei unter repo/modelle, die BEIDE Laeufe neu schrieben (neuer als plan.json): sha1 gleich / verschieden
(JSON zusaetzlich nach Normalisierung von kurz_<zeit> und Zeitstempel-Feldern).
Aufruf: vergleich.py <kurz_lokal> <kurz_pod> [--aus J]  -> rc 0 gleich (bis auf Zeiten), 1 verschieden (Liste), 3 Aufruf.
"""
import os, re, sys, json, hashlib, argparse

ZEIT_FELD = re.compile(r"^(zeit|dauer\w*|sekunden|\w*_s|start|ende|erstellt|datum|stand_zeit|t0|t1|laufzeit\w*|mtime\w*)$")
KURZ = re.compile(r"kurz_\d{8}_\d{6}")


def sha(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def norm(x):
    if isinstance(x, dict): return {k: norm(v) for k, v in x.items() if not ZEIT_FELD.match(k)}
    if isinstance(x, list): return [norm(v) for v in x]
    if isinstance(x, str):
        s = KURZ.sub("kurz_X", x)
        s = re.sub(r"zu langsam: [\d.]+ min", "zu langsam: X min", s)
        return re.sub(r"\b\d{2}:\d{2}:\d{2}\b", "HH:MM:SS", s)
    return x


def neue(k):
    t = os.path.getmtime(os.path.join(k, "plan.json")); R = {}
    for w, _, fn in os.walk(os.path.join(k, "repo", "modelle")):
        for f in fn:
            p = os.path.join(w, f)
            if not os.path.islink(p) and os.path.getmtime(p) > t: R[os.path.relpath(p, k)] = p
    return R


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("lokal"); ap.add_argument("pod"); ap.add_argument("--aus"); a = ap.parse_args(argv)
    E = [json.load(open(os.path.join(k, "kurzkette_ergebnis.json"))) for k in (a.lokal, a.pod)]
    R = dict(ergebnis_gleich=norm(E[0]) == norm(E[1]), bauweise=[str(e.get("bauweise"))[:200] for e in E], gruen=[e.get("gruen") for e in E],
             commit=[e.get("commit") for e in E], dauer_min=[e.get("dauer_min") for e in E])
    if not R["ergebnis_gleich"]:
        a0, a1 = norm(E[0]), norm(E[1]); R["ergebnis_unterschied"] = {k: [str(a0.get(k))[:300], str(a1.get(k))[:300]] for k in set(a0) | set(a1) if a0.get(k) != a1.get(k)}
    N0, N1 = neue(a.lokal), neue(a.pod); gl, ve, jgl = [], [], []
    for r in sorted(set(N0) & set(N1)):
        if sha(N0[r]) == sha(N1[r]): gl.append(r); continue
        if r.endswith(".json"):
            try:
                if norm(json.load(open(N0[r]))) == norm(json.load(open(N1[r]))): jgl.append(r); continue
            except (OSError, ValueError): pass
        ve.append(r)
    stl = [r for r in set(N0) & set(N1) if r.endswith(".stl")]
    R.update(dateien_beide=len(set(N0) & set(N1)), nur_lokal=sorted(set(N0) - set(N1))[:50], nur_pod=sorted(set(N1) - set(N0))[:50],
             bitgleich=len(gl), json_gleich_bis_auf_zeit=len(jgl), verschieden=ve, stl={r: (r in gl) for r in stl})
    if a.aus: json.dump(R, open(a.aus, "w"), indent=1, ensure_ascii=False)
    print(f"VERGLEICH: Ergebnis gleich {R['ergebnis_gleich']}, gruen {R['gruen']}, BAUWEISE lokal/pod: {R['bauweise'][0][:60]} | {R['bauweise'][1][:60]}")
    print(f"  Dateien beide {R['dateien_beide']}: bitgleich {len(gl)}, JSON gleich bis auf Zeit {len(jgl)}, VERSCHIEDEN {len(ve)}; nur lokal {len(N0) - len(set(N0) & set(N1))}, "
          f"nur Pod {len(N1) - len(set(N0) & set(N1))}; STL bitgleich {R['stl']}")
    for r in ve[:15]: print(f"  VERSCHIEDEN {r}")
    return 0 if (R["ergebnis_gleich"] and not ve and all(R["stl"].values())) else 1


if __name__ == "__main__":
    sys.exit(main())
