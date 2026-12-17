#!/usr/bin/env python3
"""test_kurzkette_finder_rot.py - Kurzkette: NICHT GELAUFENE Finder-Stufe ist ROT (09.12.2026, Methoden-Review Rangliste 1).
WARUM: Laeufe 011134/021114/024352/032416 meldeten 'FINDER-LISTE NICHT GELAUFEN' (Buchung RAM 6000 < Bedarf 7500) nur als Zeile, gaben aber GRUEN/ROT
ohne diesen Mangel; die Flecken-Liste stammte vom 07.12. (getrackte audit/abweichungen.json).
Synthetisch, ohne GPU, < 2 s. Je Fehlerart (Fotosatz fehlt / Buchung zu klein / Finder rc!=0 / keine Liste) ROT mit Text; Gegenprobe: Finder lief mit
passendem STL -> kein Rot; stale audit/abweichungen.json zaehlt nie; Schalter aus (ctx finder_liste False) -> kein Rot, kein Aufruf.
Ende-zu-Ende: auswerten-Quelltext uebernimmt die Rot-Liste der Stufe (rot += FL_rot). rc 0 gruen, 1 FEHLER."""
import os, sys, json, hashlib, tempfile, shutil
for _k in ("RCPARK_JOB", "RCPARK_RAM_MB", "RCPARK_GPU_MB"): os.environ.pop(_k, None)   # hermetisch: Buchung des umgebenden Jobs (Schnelltest als Job mit 6000 MB) gehoert nicht zum Test (16.12.)
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []


def pruef(b, t):
    print(("ok   " if b else "FEHLER ") + t)
    if not b: F.append(t)


def main():
    import kurzkette as KK
    import pfade; d = pfade.temp_ordner("kk_finderrot_"); ziel = "obj-x"
    repo = os.path.join(d, "repo"); aus = os.path.join(d, "aus"); os.makedirs(aus)
    os.makedirs(os.path.join(repo, "modelle", ziel, "bestand")); os.makedirs(os.path.join(repo, "modelle", ziel, "audit"))
    stl = os.path.join(d, "x.stl"); open(stl, "wb").write(b"stl-inhalt"); sha = hashlib.sha1(b"stl-inhalt").hexdigest()[:16]
    alt = os.path.join(repo, "modelle", ziel, "audit", "abweichungen.json")        # getrackte Altliste (07.12.)
    json.dump(dict(stl_sha1=sha, befunde=[dict(schwere=1)]), open(alt, "w"))
    fs = os.path.join(repo, "modelle", ziel, KK.FINDER_FOTOSATZ)

    def ctx(**env):
        return dict(ziel=ziel, repo=repo, R=repo, aus=aus, stl=stl, P={}, env=dict(env))
    def lauf_ok(cmd, a):
        os.makedirs(os.path.join(a, "liste"), exist_ok=True); json.dump(dict(stl_sha1=sha, befunde=[dict(schwere=2.0)]), open(os.path.join(a, "liste", "abweichungen.json"), "w")); return 0
    def lauf_rc(cmd, a): return 3
    def lauf_leer(cmd, a): return 0

    r, i = KK.finder_liste(ctx())
    pruef(len(r) == 1 and r[0].startswith("FINDER-LISTE NICHT GELAUFEN") and "Fotosatz fehlt" in r[0], f"1 Fotosatz fehlt -> ROT trotz Altliste im Repo ({r})")
    open(fs, "w").write(json.dumps(dict(kamera_liste=[1])))
    r, i = KK.finder_liste(ctx(RCPARK_JOB="1", RCPARK_RAM_MB="6000", RCPARK_GPU_MB="1800"))
    pruef(len(r) == 1 and r[0].startswith("FINDER-LISTE NICHT GELAUFEN") and "6000" in r[0], f"2 Buchung RAM 6000 < 7500 (Fall 032416) -> ROT ({r})")
    r, i = KK.finder_liste(ctx(RCPARK_JOB="1", RCPARK_RAM_MB="7500", RCPARK_GPU_MB="1000"))
    pruef(len(r) == 1 and "NICHT GELAUFEN" in r[0], f"3 Buchung GPU zu klein -> ROT ({r})")
    r, i = KK.finder_liste(ctx(), lauf_fn=lauf_rc)
    pruef(len(r) == 1 and "NICHT GELAUFEN" in r[0] and "rc 3" in r[0], f"4 Finder rc 3 -> ROT ({r})")
    r, i = KK.finder_liste(ctx(), lauf_fn=lauf_leer)
    pruef(len(r) == 1 and "NICHT GELAUFEN" in r[0] and not os.path.exists(os.path.join(repo, "modelle", ziel, "audit", "abweichungen_liste.json")),
          f"5 rc 0 aber keine neue Liste (Altliste im Repo zaehlt nicht) -> ROT ({r})")
    r, i = KK.finder_liste(ctx(RCPARK_JOB="1", RCPARK_RAM_MB="8300", RCPARK_GPU_MB="1800"), lauf_fn=lauf_ok)
    pruef(r == [] and i.get("n") == 1 and i["zeile"].startswith("FINDER-ARBEITSLISTE"), f"6 Gegenprobe Buchung 8300, Finder lief, STL passt -> kein Rot ({r}; {i.get('zeile')})")
    r, i = KK.finder_liste(ctx(), trocken=True)
    pruef(r == [] and i["zeile"].startswith("FINDER-LISTE PLAN"), "7 Trockenlauf (finder_plan) bleibt ohne Rot, kein Rechnen")
    # Schalter: auswerten ruft finder_liste nur bei ctx['finder_liste']; Rot-Liste wird in rot uebernommen
    src = open(os.path.join(HIER, "kurzkette.py")).read()
    pruef('if ctx.get("finder_liste"):' in src and "FL_rot, FL = finder_liste(ctx); rot += FL_rot" in src, "8 auswerten uebernimmt Rot der Stufe, nur bei eingeschaltetem Schalter (RCPARK_KURZKETTE_FINDER=0 / getrennt = aus)")
    pruef('os.environ.get("RCPARK_KURZKETTE_FINDER", "1") != "0"' in src and "not getrennt" in src, "9 Abschalten nur per RCPARK_KURZKETTE_FINDER=0 oder getrennt (Sammel/Fliessband)")
    pruef(KK.RC_ROT == 5, "10 ROT = rc 5")
    shutil.rmtree(d, ignore_errors=True)
    print(f"test_kurzkette_finder_rot: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
