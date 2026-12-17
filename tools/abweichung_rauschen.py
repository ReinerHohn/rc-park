#!/usr/bin/env python3
"""abweichung_rauschen.py - NULLKONTROLLE des Abweichungsfinders: Rauschband der Konvergenz-Messgroesse (05.12.2026, Methoden-Review Punkt 2,
Skeptiker: haelt). Dasselbe STL mehrfach durch tools/abweichungsfinder.py; jeder Unterschied zwischen diesen Laeufen ist Messrauschen, kein Fortschritt.
Verwandt: tools/abweichung_bilanz.py (liest das Band: Urteil besser/schlechter/gleich nur ausserhalb), tools/abweichungsfinder.py (--kameras_wie fuer
den Fotosatz), tools/wiederholstreuung.py (Wiederholstreuung der Foto-F1, anderes Mass), tools/konvergenz.py:6 (Lehre "nur gemeinsame Fotos").

Laeufe (alle mit DEMSELBEN STL, Seg-/Himmel-Cache der Kette):
  A   normale Kameraauswahl (wie in der Kette)                     W   A wiederholt (Determinismus)
  R   Fotosatz von A in umgekehrter Reihenfolge (Reihenfolge-Effekt)
  Dk  Fotosatz A ohne 5 zufaellige Fotos (Seed k)                  Tk  5 Fotos von A gegen 5 nicht gewaehlte getauscht (Seed k)
      -> 5 = beobachtete Schwankung zwischen Laeufen (Kamera-Tor verwarf 5/64, methoden_review_20261205.md Schwaeche 3).
Band (Ausgabe tools/abweichung_rauschen.json, Datum + finder_version + stl_sha1):
  summe_schwere / je_art[...] / n_flecken: max |Delta| ueber alle Paare (A, X) - die Schwere-Summe ist UNGEPAART, also traegt sie das Fotosatz-Rauschen.
  summe_bewertet: gleiches Verfahren inkl. der Abdeckungsstrafe aus abweichung_bilanz.
  rest_mittel_m: max |Delta Mittel| des stetigen Restwerts ueber die GEMEINSAMEN Fotos (gepaart) - Fotosatz-unabhaengig, misst nur Wiederhol-/Reihenfolge-Rauschen.
  rest_foto_m: max |Delta| je Foto (gepaart).
Aufruf:  tools/py tools/abweichung_rauschen.py messen  --objekt schwabentor-1122 [--objekt_json J] --stl KOPIE.stl --aus DIR [--seeds 2] [--weg 5] [--kameras 64]
         tools/py tools/abweichung_rauschen.py auswerten --aus DIR [--json tools/abweichung_rauschen.json]
         (messen ruft am Ende auswerten; GPU-Job: JOB_GPU_MB=1800 JOB_RAM_MB=6000 bash tools/job_start.sh ...)
rc 0 = Band geschrieben, 2 = zu wenige Laeufe, 1 = Absturz.
Test: tools/test_abweichung_rauschen.py (Attrappen, < 1 s)."""
import os, sys, json, time, random, argparse, subprocess

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import pfade
import abweichung_bilanz as AB
JSON = os.path.join(T, "abweichung_rauschen.json")


def _lade(d):
    return json.load(open(os.path.join(d, "abweichungen.json")))


def kennzahlen(e, bezug=None):
    """Kennzahlen eines Finder-Laufs mit derselben Bewertungsregel wie die Auto-Schleife."""
    B = AB.bilanz(e, bezug)
    rest = {k: v.get("rest_m") for k, v in (e.get("rest_je_foto") or {}).items()}
    return dict(summe_schwere=B["summe_schwere"], summe_bewertet=B["summe_bewertet"], n_flecken=B["n_flecken"],
                je_art={k: v["schwere"] for k, v in B["je_art"].items()},
                ungeprueft=B["ungeprueft"], fotos=e.get("fotos_gemessen"), rest=rest)


def paar(a, b):
    """Delta zweier Laeufe desselben STL. Rest nur gepaart (Fotos mit Restwert in beiden)."""
    arten = sorted(set(a["je_art"]) | set(b["je_art"]))
    gem = [k for k in a["rest"] if a["rest"][k] is not None and b["rest"].get(k) is not None]
    dr = [b["rest"][k] - a["rest"][k] for k in gem]
    return dict(d_summe=round(b["summe_schwere"] - a["summe_schwere"], 3), d_n=b["n_flecken"] - a["n_flecken"],
                d_bewertet=round(b["summe_bewertet"] - a["summe_bewertet"], 3),
                d_art={x: round(b["je_art"].get(x, 0.0) - a["je_art"].get(x, 0.0), 3) for x in arten},
                n_gemeinsam=len(gem), d_rest_mittel=round(sum(dr) / len(dr), 5) if dr else None, d_rest_foto_max=round(max(map(abs, dr)), 5) if dr else None)


def band(K):
    """K: {name: kennzahlen}, 'A' = Bezug. -> Band (max |Delta| ueber alle Paare A-X)."""
    if "A" not in K or len(K) < 2: raise ValueError("Nullkontrolle braucht Lauf A und mindestens einen Vergleichslauf")
    P = {n: paar(K["A"], k) for n, k in K.items() if n != "A"}
    arten = sorted({x for p in P.values() for x in p["d_art"]})
    rm = [abs(p["d_rest_mittel"]) for p in P.values() if p["d_rest_mittel"] is not None]
    rf = [p["d_rest_foto_max"] for p in P.values() if p["d_rest_foto_max"] is not None]
    return dict(summe_schwere=max(abs(p["d_summe"]) for p in P.values()), n_flecken=max(abs(p["d_n"]) for p in P.values()),
                summe_bewertet=max(abs(p["d_bewertet"]) for p in P.values()),
                je_art={x: max(abs(p["d_art"].get(x, 0.0)) for p in P.values()) for x in arten},
                rest_mittel_m=max(rm) if rm else None, rest_foto_m=max(rf) if rf else None), P


def auswerten(aus, ziel=JSON):
    laeufe = sorted(n for n in os.listdir(aus) if os.path.isfile(os.path.join(aus, n, "abweichungen.json")))
    E = {n: _lade(os.path.join(aus, n)) for n in laeufe}
    if "A" not in E or len(E) < 2: print(f"zu wenige Laeufe in {aus}: {laeufe}"); return 2
    vers = {e.get("finder_version") for e in E.values()}; stl = {e.get("stl_sha1") for e in E.values()}
    if len(vers) != 1 or len(stl) != 1: raise ValueError(f"Nullkontrolle ungueltig: Finder-Versionen {vers}, STL {stl} - muss je genau eins sein")
    bezug = AB.element_schwere(E["A"])[0]
    K = {n: kennzahlen(e, None if n == "A" else bezug) for n, e in E.items()}
    B, P = band(K)
    out = dict(datum=time.strftime("%Y-%m-%d %H:%M"), werkzeug="tools/abweichung_rauschen.py", finder_version=vers.pop(), stl_sha1=stl.pop(),
               objekt=E["A"].get("objekt"), konstanten=E["A"].get("konstanten"), band=B,
               herleitung=("Band = max |Delta| ueber alle Paare (A, X) desselben STL: W Wiederholung, R umgekehrte Fotoreihenfolge, D* 5 Fotos weg, "
                           "T* 5 Fotos getauscht (Schwankung des Kamera-Tors zwischen Laeufen). Schwere-Summe ungepaart -> traegt Fotosatz-Rauschen; "
                           "Restwert gepaart (gemeinsame Fotos) -> traegt nur Wiederhol-/Reihenfolge-Rauschen."),
               laeufe={n: dict(summe_schwere=k["summe_schwere"], summe_bewertet=k["summe_bewertet"], n_flecken=k["n_flecken"], je_art=k["je_art"], fotos=k["fotos"], ungeprueft=k["ungeprueft"],
                               rest_mittel_m=(round(sum(v for v in k["rest"].values() if v is not None) / max(1, sum(v is not None for v in k["rest"].values())), 5))) for n, k in K.items()},
               paare=P)
    json.dump(out, open(ziel, "w"), indent=1, ensure_ascii=False); open(ziel, "a").write("\n")
    print(f"RAUSCHBAND ({len(K)} Laeufe, Finder {out['finder_version']}): Summe Schwere +-{B['summe_schwere']}, Flecken +-{B['n_flecken']}, "
          f"bewertete Schwere +-{B['summe_bewertet']}, Rest-Mittel +-{B['rest_mittel_m']} m, je Art {B['je_art']} -> {ziel}")
    for n, p in sorted(P.items()): print(f"  A->{n}: dSumme {p['d_summe']:+.3f}, dN {p['d_n']:+d}, dRest {p['d_rest_mittel']} ({p['n_gemeinsam']} gem.), {p['d_art']}")
    return 0


def messen(a):
    py = pfade.PY["seg"]; obj = os.path.abspath(a.objekt_json or pfade.objekt_json(a.objekt)); dd = os.path.join(pfade.GROSS, "rc-park_daten", a.objekt, "abweichungen")
    cache = ["--seg_dir", os.path.join(dd, "seg")] + (["--himmel_dir", os.path.join(dd, "himmel")] if os.path.isdir(os.path.join(dd, "himmel")) else [])
    def finder(name, extra=()):
        if os.path.isfile(os.path.join(a.aus, name, "abweichungen.json")): print(f"  {name}: schon gemessen", flush=True); return
        cmd = [py, "-W", "ignore", "-I", os.path.join(T, "abweichungsfinder.py"), obj, "--stl", a.stl, "--name", name, "--aus", a.aus,
               "--kameras", "0" if a.fotosatz else str(a.kameras), "--bilder", "0"] + cache \
            + (["--kameras_wie", a.fotosatz] if (a.fotosatz and not extra) else []) + list(extra)
        t0 = time.time(); r = subprocess.run(cmd, capture_output=True, text=True, env=env)
        print(f"  {name}: rc {r.returncode}, {time.time() - t0:.0f} s | {(r.stdout.strip().splitlines() or ['-'])[-1][:200]}", flush=True)
        if r.returncode != 0: raise RuntimeError(f"Finder {name} rc {r.returncode}: {(r.stderr or r.stdout)[-600:]}")
    # 17.12.2026 P0-C: --fotosatz = Messgeraet der KURZKETTE (fester Fotosatz bestand/finder_fotosatz.json, kurzkette.finder_cmd: --kameras 0 --kameras_wie)
    # und deren Kantenbeleg-Umgebung (kurzkette.finder_env: eingefrorener Beleg oder '0', nie der des Laufs) - sonst misst die Nullkontrolle ein anderes Geraet.
    env = dict(os.environ)
    if a.kanten_guete is not None: env["RCPARK_KANTEN_GUETE"] = a.kanten_guete
    os.makedirs(a.aus, exist_ok=True)
    json.dump(dict(fotosatz=a.fotosatz, kanten_guete=env.get("RCPARK_KANTEN_GUETE"), stl=os.path.abspath(a.stl), weg=a.weg, seeds=a.seeds, tausch=a.tausch),
              open(os.path.join(a.aus, "geraet.json"), "w"), indent=1)
    finder("A"); finder("W")
    A = _lade(os.path.join(a.aus, "A")); satz = A["kamera_liste"]
    def liste(name, L):
        p = os.path.join(a.aus, f"satz_{name}.json"); json.dump(L, open(p, "w")); finder(name, ["--kameras_wie", p])
    liste("R", satz[::-1])
    pool = []
    if a.seeds and a.tausch:
        import numpy as np, abweichungsfinder as AF, fotokanten_tor as FK
        o = json.load(open(obj)); m = FK.stl_laden(a.stl, o.get("stl_massstab", 87) / 1000.0)
        if o.get("zentrierung", "huelle") == "huelle":
            c = m.bounds.mean(0); m.apply_translation(-np.array([c[0], c[1], m.bounds[0, 2]]))
        gut = AF.kameras_mit_modell(obj, o, os.path.dirname(os.path.dirname(os.path.dirname(obj))), 100000, None, m.bounds.T.copy(), mesh=m)[0]
        pool = sorted(c["nr"] for c in gut if c["nr"] not in satz)
    for k in range(1, a.seeds + 1):
        rnd = random.Random(k); weg = set(rnd.sample(satz, a.weg))
        liste(f"D{k}", [x for x in satz if x not in weg])
        if not a.tausch: continue
        if len(pool) >= a.weg: liste(f"T{k}", [x for x in satz if x not in weg] + rnd.sample(pool, a.weg))
        else: print(f"  T{k}: nur {len(pool)} ungewaehlte Fotos im Pool - Tausch entfaellt", flush=True)
    return auswerten(a.aus, a.json)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["messen", "auswerten"]); ap.add_argument("--objekt", default="schwabentor-1122")
    ap.add_argument("--objekt_json", help="Standard: modelle/<objekt>/objekt.json dieses Repos (im Worktree: die der Haupt-Arbeitskopie angeben)")
    ap.add_argument("--stl"); ap.add_argument("--aus", required=True); ap.add_argument("--json", default=JSON); ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--weg", type=int, default=5); ap.add_argument("--kameras", type=int, default=64)
    ap.add_argument("--fotosatz", help="17.12.2026 P0-C: fester Fotosatz wie die Kurzkette (bestand/finder_fotosatz.json) statt Auswahl --kameras")
    ap.add_argument("--kanten_guete", default=None, help="RCPARK_KANTEN_GUETE fuer den Finder ('0' oder eingefrorene Datei, wie kurzkette.finder_env)")
    ap.add_argument("--tausch", type=int, default=1, help="0 = ohne T-Laeufe (Tausch gegen ungewaehlte Fotos; beim festen Fotosatz nicht das Kurzketten-Geraet)")
    a = ap.parse_args(argv)
    if a.modus == "auswerten": return auswerten(a.aus, a.json)
    if not a.stl: print("--stl fehlt (vorher kopieren: das STL darf sich waehrend der Nullkontrolle nicht aendern)"); return 2
    return messen(a)


if __name__ == "__main__":
    sys.exit(main())
