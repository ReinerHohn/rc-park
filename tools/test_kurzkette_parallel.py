#!/usr/bin/env python3
"""test_kurzkette_parallel.py - AUSWERTUNG NEBENEINANDER in tools/kurzkette.py (12.12.2026, Nutzer: "Investiere alles in Beschleunigung der Methode").
Ohne GPU, < 10 s. Echte Stufenfunktionen (bestenliste_pruefung, erfindung_pruefung, finder_liste, tiefenprobe_kurz, stufe_laufen), nur der Rechner
ergebnis_wiederverwendung.lauf ist eine Attrappe (schreibt die Ausgaben, Konsole stueckweise ins Log, Eingabe-Zaehlung; Dauern so, dass die Tiefenprobe
VOR der Bestenliste fertig wird = Fertigstellungsreihenfolge != alte Reihenfolge).
  A GLEICH      seriell (RCPARK_KURZKETTE_PARALLEL=0) und nebeneinander: Ergebnis (ohne Zeit-/Pfadfelder) gleich, rot-Zeilen in alter Reihenfolge,
                KURZKETTE-Zeilen der Ausgabe in alter Reihenfolge, Log-Bloecke je Stufe zusammen und in alter Reihenfolge, Eingabe-Zaehlung in alter Reihenfolge,
                keine Teil-Logs uebrig; nebeneinander wirklich ueberlappend (Tiefenprobe startet vor Ende der Bestenliste) und kuerzer.
  B AUSFALL     Finder rc 1 ohne Liste -> ROT 'FINDER-LISTE NICHT GELAUFEN' wie seriell (Tiefenprobe = Folge, kein stiller Verlust).
  C ABBRUCH     Bestenliste wirft -> auswerten wirft DIESELBE Ausnahme, Erfindung startet nicht, kein Faden laeuft weiter, Finder-Log nachgereicht.
  D TOR         ohne Job-Buchung / Bedarf ungemessen / ueber VRAM-Budget / Attrappe -> seriell mit Grund.
Rot mit altem Stand: vorab_plan/AuswertungVorab fehlen (alles seriell, A 'ueberlappend' und D scheitern).
Aufruf: python3 -I tools/test_kurzkette_parallel.py  (rc 0 gruen, 1 rot)"""
import os, sys, json, time, shutil, hashlib, io, contextlib, threading, copy

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []
def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def sha(p): return hashlib.sha1(open(p, "rb").read()).hexdigest()


DAUER = dict(abweichungsfinder_liste=0.3, bestenliste_tor=0.6, erfindung_tor=0.2, tiefenprobe_flecken=0.35)


def attrappe(spur, kaputt=(), werfen=(), dauer=DAUER):
    """Spielt ergebnis_wiederverwendung.lauf(name, cmd, aus, log=, env=, ...) -> (rc, info)."""
    def lauf(name, cmd, aus, log=None, env=None, **k):
        t0 = time.time(); spur.append((name, "start", t0))
        if name in werfen: raise RuntimeError(f"kaputt {name}")
        g = lambda a: cmd[cmd.index(a) + 1]
        for i in range(3):                                                    # Konsole stueckweise: gemeinsames Log wuerde sich mischen
            with open(log, "a") as L: L.write(f"KONSOLE {name} {i}\n")
            time.sleep(dauer[name] / 3)
        json.dump(dict(stellen={f"{name}.filter": dict(n_ein=10, n_aus=9, zeit=time.strftime("%Y-%m-%d %H:%M:%S"))}), open(env["RCPARK_EINGABE_ZAEHLUNG"], "w"))
        rc = 0
        if name == "bestenliste_tor":
            json.dump(dict(rot=[dict(text="Region b1 schlechter"), dict(text="Region b2 schlechter")], referenzen=[dict(name="ref")]), open(os.path.join(aus, "bestenliste_tor.json"), "w")); rc = 5
        elif name == "erfindung_tor":
            json.dump(dict(rot=[dict(text="Eckmauer ohne Fotobeleg")], n_mit_ort=1, n_ohne_ort=0), open(os.path.join(aus, "erfindung_tor.json"), "w")); rc = 5
        elif name == "abweichungsfinder_liste":
            if name in kaputt: rc = 1
            else:
                os.makedirs(os.path.join(aus, "liste"), exist_ok=True)
                json.dump(dict(finder_version="fv1", stl_sha1=sha(g("--stl"))[:16], anzahl=1, kamera_liste=["k1"],
                               befunde=[dict(art="zuviel_kante", schwere=0.4, mitte=[0, 0, 1], kasten=[[0, 0, 0], [1, 1, 1]])]),
                          open(os.path.join(aus, "liste", "abweichungen.json"), "w"), indent=1)
        elif name == "tiefenprobe_flecken":
            lj, kop = g("--liste"), g("--aus_liste"); L_ = json.load(open(lj))
            for b in L_["befunde"]: b["tiefenprobe"] = dict(urteil="abweichung", versatz_m=0.2)
            L_["tiefenprobe_nachprobe"] = dict(stl_sha1=sha(g("--stl")), liste_sha1=sha(lj), zaehlung=dict(kantenflecken=1, gemessen=1, nicht_messbar=0, urteile={"abweichung": 1}))
            json.dump(L_, open(kop, "w"), indent=1)
        spur.append((name, "ende", time.time()))
        return rc, dict(zeile=f"WIEDERVERWENDUNG {name}: RECHNEN - Attrappe", wiederverwendet=False)
    return lauf


def main():
    import kurzkette as KK
    d = __import__("pfade").temp_ordner("kk_parallel_")
    repo = os.path.join(d, "repo"); os.makedirs(os.path.join(repo, "tools")); B_ = os.path.join(repo, "modelle", "obj", "bestand"); os.makedirs(B_)
    json.dump(dict(kamera_liste=["k1"]), open(os.path.join(B_, "finder_fotosatz.json"), "w"))
    leer = os.path.join(d, "bedarf_leer.json"); json.dump(dict(stufen={}), open(leer, "w"))
    BEDARF = json.dumps({"kurz_bestenliste_tor": [10, 300], "kurz_erfindung_tor": [10, 300], "kurz_tiefenprobe_flecken": [10, 700]})

    def ctx_p(name, **env_):
        H = os.path.join(d, name); A = os.path.join(H, "repo", "modelle", "obj", "audit"); os.makedirs(A); t0 = time.time() - 5
        open(os.path.join(H, "kurzkette.log"), "w").write("ERGEBNIS DES TEILBAUS: test\n")
        stl = os.path.join(H, "repo", "modelle", "stl", "obj_1-87.stl"); os.makedirs(os.path.dirname(stl)); open(stl, "wb").write(b"solid x")
        for f, v in (("bauweise_bilanz.json", dict(x=61, N=75)), ("bestand_tor.json", dict(rueckschritt=[], zonen={})), ("hand_vergleich.json", {}),
                     ("annahme_register.json", dict(eintraege=[]))): json.dump(v, open(os.path.join(A, f), "w"))
        json.dump(dict(x=61, N=75), open(os.path.join(H, "bz.json"), "w"))
        env = dict(os.environ, RCPARK_JOB="test", RCPARK_RAM_MB="9000", RCPARK_GPU_MB="2500", RCPARK_STUFEN_BEDARF=leer, RCPARK_PARALLEL_BEDARF=BEDARF)
        env.pop(KK.PARALLEL_SCHALTER, None); env.update(env_); env = {k: v for k, v in env.items() if v is not None}
        return dict(ziel="obj", stand=d, repo=repo, fotos=3, wurzel=os.path.join(d, "w_" + name), ziel_min=60, t0=t0, rot=[], C0=dict(head="", sauber=True, geaendert=[]),
                    P=dict(laufen=[], veraltet=[], zonen=["z"], daten=H, bauteil="kurzkette"), BT_stand=[], aus=H, bz=os.path.join(H, "bz.json"),
                    R=os.path.join(H, "repo"), stl=stl, rk=0, t_k=1, t_kopie=1, getrennt=False, env=env, finder_liste=True, tiefenprobe=True,
                    vorlauf_gepaart="", vorab_messen=False, kanten_guete_fn=lambda c_: ([], dict(zeile="KANTENBELEG AUS (Test)")))

    def pr_attr(cmd, aus):
        j = cmd[cmd.index("--json") + 1]; json.dump(dict(befunde=[], zaehl={}), open(j, "w")); return 0

    def laufen(name, kaputt=(), werfen=(), **env_):
        c = ctx_p(name, **env_); spur = []; alt = KK.EW.lauf; KK.EW.lauf = attrappe(spur, kaputt, werfen); out = io.StringIO(); E = fehler = None; t = time.time()
        try:
            with contextlib.redirect_stdout(out): E = KK.auswerten(c, pruefer_fn=pr_attr)
        except Exception as e: fehler = e
        finally: KK.EW.lauf = alt
        return dict(c=c, E=E, spur=spur, out=out.getvalue(), fehler=fehler, wand=time.time() - t)

    def norm(E, aus):
        x = json.loads(json.dumps(E).replace(aus, "<AUS>"))
        def weg(o):
            if isinstance(o, dict): return {k: weg(v) for k, v in o.items() if k not in ("zeit", "dauer_min", "sekunden", "messpruefer", "schalter")}
            if isinstance(o, list): return [weg(v) for v in o]
            return o
        return weg(x)

    def zeilen(r): return [z.replace(r["c"]["aus"], "<AUS>") for z in r["out"].splitlines() if z.startswith("KURZKETTE ") and not z.startswith("KURZKETTE AUSWERTUNG")]
    def log_reihe(r):
        L = open(os.path.join(r["c"]["aus"], "kurzkette.log")).read().splitlines()
        return [z.split()[1] for z in L if z.startswith("KONSOLE ")] + ["|"] + [z.split("] ")[1].split(":")[0] for z in L if z.startswith("[") and "] " in z]
    def zaehl_reihe(r):
        import eingabe_zaehlung as EZ
        return list((json.load(open(EZ.pfad(os.path.join(r["c"]["R"], "modelle", "obj", "audit")))) or {}).get("stellen", {}).keys())

    # ---------------- A gleich
    print("A seriell == nebeneinander")
    S = laufen("a_seriell", **{KK.PARALLEL_SCHALTER: "0"}); N = laufen("a_neben")
    pruef(S["fehler"] is None and N["fehler"] is None, f"beide Laeufe ohne Ausnahme ({S['fehler']!r}, {N['fehler']!r})")
    if S["E"] and N["E"]:
        pruef(S["E"]["rot"] and [r.replace(S["c"]["aus"], "<AUS>") for r in S["E"]["rot"]] == [r.replace(N["c"]["aus"], "<AUS>") for r in N["E"]["rot"]],
              f"rot-Zeilen gleich, alte Reihenfolge ({len(S['E']['rot'])}: {[r[:30] for r in N['E']['rot']]})")
        a_, b_ = norm(S["E"], S["c"]["aus"]), norm(N["E"], N["c"]["aus"])
        pruef(a_ == b_, "Ergebnis ohne Zeit-/Pfadfelder gleich" + ("" if a_ == b_ else f" (Schluessel verschieden: {[k for k in a_ if a_.get(k) != b_.get(k)]})"))
        pruef(zeilen(S) == zeilen(N), f"KURZKETTE-Zeilen der Ausgabe in alter Reihenfolge ({len(zeilen(N))})")
        ls, ln = log_reihe(S), log_reihe(N)
        pruef(ls == ln, f"Log-Bloecke je Stufe zusammen, alte Reihenfolge ({' '.join(ln)[:200]})")
        pruef(zaehl_reihe(S) == zaehl_reihe(N) and len(zaehl_reihe(N)) == 4, f"Eingabe-Zaehlung im Audit in alter Reihenfolge ({zaehl_reihe(N)})")
        pruef(not [f for f in os.listdir(N["c"]["aus"]) if f.endswith(".teil")], "keine Teil-Logs uebrig")
        t = {(n, a): z for n, a, z in N["spur"]}
        pruef(("tiefenprobe_flecken", "start") in t and t[("tiefenprobe_flecken", "start")] < t.get(("bestenliste_tor", "ende"), 0)
              and t[("bestenliste_tor", "start")] >= t[("abweichungsfinder_liste", "ende")] - 0.01,
              "nebeneinander: Finder allein, danach Tiefenprobe || Bestenliste (Tiefenprobe startet vor Ende der Bestenliste)")
        AP = json.load(open(os.path.join(N["c"]["aus"], "auswertung_parallel.json")))
        stufen_s = sum(DAUER.values())
        pruef(AP.get("modus") == "nebeneinander" and AP["wand_s"] < stufen_s - 0.3 and "KURZKETTE AUSWERTUNG NEBENEINANDER" in N["out"],
              f"auswertung_parallel.json nebeneinander, Wand {AP.get('wand_s')} s < Summe {stufen_s:.2f} s; seriell: "
              f"{json.load(open(os.path.join(S['c']['aus'], 'auswertung_parallel.json'))).get('modus')}")

    # ---------------- B Ausfall einer Stufe
    print("B Finder faellt aus")
    S = laufen("b_seriell", kaputt=("abweichungsfinder_liste",), **{KK.PARALLEL_SCHALTER: "0"}); N = laufen("b_neben", kaputt=("abweichungsfinder_liste",))
    ok = S["E"] and N["E"] and any(r.startswith("FINDER-LISTE NICHT GELAUFEN") for r in N["E"]["rot"])
    pruef(bool(ok) and [r.replace(S["c"]["aus"], "<AUS>") for r in S["E"]["rot"]] == [r.replace(N["c"]["aus"], "<AUS>") for r in N["E"]["rot"]]
          and (N["E"].get("tiefenprobe") or {}).get("folge"), f"ROT 'FINDER-LISTE NICHT GELAUFEN' wie seriell, Tiefenprobe = Folge ({(N['E'] or {}).get('rot')})")

    # ---------------- C Abbruch
    print("C Bestenliste wirft")
    N = laufen("c_neben", werfen=("bestenliste_tor",))
    gestartet = [n for n, a, _ in N["spur"] if a == "start"]
    pruef(isinstance(N["fehler"], RuntimeError) and "kaputt bestenliste_tor" in str(N["fehler"]), f"auswerten wirft dieselbe Ausnahme ({N['fehler']!r})")
    pruef("erfindung_tor" not in gestartet, f"Erfindung startet nach dem Abbruch nicht ({gestartet})")
    time.sleep(0.05)
    pruef(not [t for t in threading.enumerate() if t.name.startswith("kurz-vorab")], f"kein Vorab-Faden laeuft weiter ({[t.name for t in threading.enumerate()]})")
    L = open(os.path.join(N["c"]["aus"], "kurzkette.log")).read()
    pruef("KONSOLE abweichungsfinder_liste" in L and "auswertung_parallel.json" in os.listdir(N["c"]["aus"])
          and "kaputt" in (json.load(open(os.path.join(N["c"]["aus"], "auswertung_parallel.json"))).get("fehler") or ""), "Finder-Log nachgereicht, Fehler in auswertung_parallel.json")

    # ---------------- D Tor
    print("D vorab_plan")
    for name, env_, wort in (("d_ohne_job", dict(RCPARK_JOB=None), "keine Job-Buchung"), ("d_ungemessen", dict(RCPARK_PARALLEL_BEDARF=None), "ungemessen"),
                             ("d_budget", dict(RCPARK_GPU_MB="900"), "ueber Budget"), ("d_schalter", {KK.PARALLEL_SCHALTER: "0"}, "Schalter")):
        ok_, z, _ = KK.vorab_plan(ctx_p(name, **env_))
        pruef(not ok_ and wort in z, f"{name}: seriell, Grund '{wort}' ({z[:120]})")
    ok_, z, _ = KK.vorab_plan(ctx_p("d_attrappe"), besten_fn=lambda c: ([], {}))
    pruef(not ok_ and "Attrappe" in z, f"Attrappe -> seriell ({z})")
    ok_, z, _ = KK.vorab_plan(ctx_p("d_gut"))
    pruef(ok_ and "VRAM 1000" in z, f"gemessen + Budget reicht -> nebeneinander ({z[:120]})")

    shutil.rmtree(d, ignore_errors=True)
    print(f"test_kurzkette_parallel: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
