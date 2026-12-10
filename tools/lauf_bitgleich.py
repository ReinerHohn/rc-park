#!/usr/bin/env python3
"""lauf_bitgleich.py - Sind zwei Kettenlaeufe BITGLEICH? (28.11.2026, Laufzeit der Kette: Parallelgruppen / Bau-Cache duerfen das Ergebnis nicht aendern)
Vergleicht (1) je Ordnerpaar alle Dateien per sha1 (ohne Zeit-/Log-Dateien, AUSNAHMEN), (2) den letzten Lauf zweier Kettenberichte: Stufenfolge mit rc
(ohne Notizen parallel_*, Zeitfelder, Spur-Zaehler). rc 0 = gleich, 1 = Unterschiede (Liste), 2 = Aufruffehler.
Verwandt/Vorlaeufer: tools/ketten_probe.py (auswerten, sichern), tools/stufen_parallel.py, tools/bau_cache.py, tools/test_stufen_parallel.py (Dummy-Bitgleichheit).
CLI: lauf_bitgleich.py --ordner A1 B1 [--ordner A2 B2 ...] [--bericht BA BB] [--ohne MUSTER ...] [--inhalt] [--json AUS]
--inhalt (29.11.2026): .npz und .json nach Inhalt (inhalt_sha) - sonst meldet jeder Lauf alle npz/json als 'anders' (Zip-Uhrzeit, Zeitfelder)."""
import os, re, sys, json, fnmatch, hashlib, argparse

# Zeit-/Log-/Mess-Dateien (Inhalt haengt von Uhrzeit oder Parallelitaet ab, nicht vom Modell) - per --ohne erweiterbar
AUSNAHMEN = ["*.log", "*.teil", "*.lock", "*/__pycache__/*", "*gesamtkette_bericht.json", "*laufzeit.json", "*auslastung/*", "*stufen_spur.jsonl", "*bau_wirkung.json",
             "*job_logs/*", "*.alt_*", "*.veraltet_*", "*stufen_befehle.jsonl"]
ZEITFELDER = {"sekunden", "start", "ende", "zeit", "parallel", "spur", "spur_fehler", "speicher_wiederholung", "code_stand_fein", "code_stand_teile", "werkzeuge_lauf", "ram_max_prozess_mb"}


def _sha(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def _ohne_zeit(x):
    if isinstance(x, dict): return {k: _ohne_zeit(v) for k, v in x.items() if k not in ZEITFELDER}
    if isinstance(x, list): return [_ohne_zeit(v) for v in x]
    return x


def inhalt_sha(p):
    """29.11.2026 (--inhalt): Inhalt statt Bytes, wo Bytes legitim streuen: .npz = Name + Groesse + CRC32 je Mitglied (np.savez schreibt die Uhrzeit in den
    Zip-Kopf), .json = ohne ZEITFELDER (rekursiv; z. B. ebenen.json 'sekunden', Berichte 'zeit'). Sonst sha1 der Bytes."""
    import zipfile
    try:
        if p.endswith(".npz"):
            with zipfile.ZipFile(p) as z: return "npz:" + hashlib.sha1(json.dumps(sorted((i.filename, i.file_size, i.CRC) for i in z.infolist())).encode()).hexdigest()
        if p.endswith(".json"): return "json:" + hashlib.sha1(json.dumps(_ohne_zeit(json.load(open(p))), sort_keys=True).encode()).hexdigest()
    except Exception: pass
    return _sha(p)


def baum(d, ohne, inhalt=False):
    out = {}
    for w, _, fs in os.walk(d):
        for f in fs:
            p = os.path.join(w, f); r = os.path.relpath(p, d)
            if any(fnmatch.fnmatch(p, m) or fnmatch.fnmatch(r, m) for m in ohne) or not os.path.isfile(p): continue
            out[r] = inhalt_sha(p) if inhalt else _sha(p)
    return out


def ordner_vergleich(a, b, ohne=AUSNAHMEN, inhalt=False):
    A, B = baum(a, ohne, inhalt), baum(b, ohne, inhalt)
    return dict(nur_a=sorted(set(A) - set(B)), nur_b=sorted(set(B) - set(A)), anders=sorted(k for k in set(A) & set(B) if A[k] != B[k]), gleich=sum(1 for k in set(A) & set(B) if A[k] == B[k]))


def letzter_lauf(bericht):
    S = json.load(open(bericht)).get("schritte", [])
    i = max((k for k, e in enumerate(S) if e.get("stufe") == "LAUF_START"), default=-1)
    return [{k: v for k, v in e.items() if k not in ZEITFELDER} for e in S[i + 1:] if not str(e.get("stufe", "")).startswith("parallel_")]


def bericht_vergleich(ba, bb):
    A, B = letzter_lauf(ba), letzter_lauf(bb)
    fa, fb = [(e.get("stufe"), e.get("rc")) for e in A], [(e.get("stufe"), e.get("rc")) for e in B]
    return dict(folge_gleich=fa == fb, n_a=len(fa), n_b=len(fb), erste_abweichung=next(({"a": x, "b": y, "nr": i} for i, (x, y) in enumerate(zip(fa, fb)) if x != y), None))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ordner", nargs=2, action="append", default=[]); ap.add_argument("--bericht", nargs=2)
    ap.add_argument("--ohne", nargs="*", default=[]); ap.add_argument("--json", default="")
    ap.add_argument("--inhalt", action="store_true", help="npz ueber Mitglieds-CRC, json ohne Zeitfelder (inhalt_sha)"); a = ap.parse_args()
    if not a.ordner and not a.bericht: ap.print_help(); return 2
    R = dict(ordner=[], bericht=None); diff = False
    for x, y in a.ordner:
        v = ordner_vergleich(x, y, AUSNAHMEN + a.ohne, a.inhalt); R["ordner"].append(dict(a=x, b=y, **v)); diff |= bool(v["nur_a"] or v["nur_b"] or v["anders"])
        print(f"{x} <-> {y}: {v['gleich']} gleich, {len(v['anders'])} anders, {len(v['nur_a'])} nur links, {len(v['nur_b'])} nur rechts")
        for k in (v["anders"] + v["nur_a"] + v["nur_b"])[:15]: print("   ", k)
    if a.bericht:
        v = bericht_vergleich(*a.bericht); R["bericht"] = v; diff |= not v["folge_gleich"]
        print(f"Bericht: Stufenfolge {'GLEICH' if v['folge_gleich'] else 'ANDERS'} ({v['n_a']} / {v['n_b']} Stufen){'' if v['folge_gleich'] else ', erste Abweichung ' + json.dumps(v['erste_abweichung'])}")
    if a.json: json.dump(R, open(a.json, "w"), indent=1, ensure_ascii=False)
    print("BITGLEICH" if not diff else "NICHT BITGLEICH"); return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
