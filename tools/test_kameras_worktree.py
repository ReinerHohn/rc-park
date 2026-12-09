#!/usr/bin/env python3
"""test_kameras_worktree.py - flaeche_ortho.kameras_laden verlor in einem git-Worktree STILL 2/3 der Kameras (08.12.2026, TOR78 Kranz Treppenturm). Ohne echte Daten, < 5 s.

Anlass: Agent tor78-fotokanten-1208 startete rund_aus_umriss aus seinem Worktree. Dort fehlt das unversionierte daten/<obj>/fotos -> jede Kamera, deren Bild nur im
fotos_dir liegt (eigen, commons, Videos: 893 von 1319), fiel ohne Meldung weg; uebrig blieben 426 Handy-Zusatzfotos (bild_datei absolut). Die Kranzstufe sah darum nur
Hoehenwinkel 11..78 Grad aus der Naehe statt -13..78 Grad (Schlossberg/Fernsicht) und meldete 'Hoehenwinkel fehlen, neue Fotos noetig' - falscher Fotoauftrag.
A) Worktree-Wurzel ohne fotos_dir, Hauptordner per RCPARK_HAUPTORDNER: Kamera wird aus dem Hauptordner geladen.
B) Worktree-Wurzel mit .git-Datei (gitdir: <haupt>/.git/worktrees/x), OHNE Umgebungsvariable: Hauptordner selbst erkannt, Kamera geladen.
C) Bild fehlt wirklich: kameras_laden meldet es laut (WARNUNG mit Anzahl), nicht still."""
import sys, os, json, tempfile, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flaeche_ortho as FO, pfade

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

K = dict(kamera=dict(rvec=[0, 0, 0], t=[0, 0, 5], cx=100, cy=75, f_px=150))

def baue(basis, mit_fotos):
    od = os.path.join(basis, "modelle", "obj"); os.makedirs(os.path.join(od, "messprotokoll"), exist_ok=True)
    json.dump(dict(fotos_dir="daten/obj/fotos", stl="modelle/stl/x.stl"), open(os.path.join(od, "objekt.json"), "w"))
    for nr in ("eigen__a", "eigen__b"): json.dump(K, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
    if mit_fotos:
        fd = os.path.join(basis, "daten", "obj", "fotos"); os.makedirs(fd, exist_ok=True)
        for nr in ("eigen__a", "eigen__b"): open(os.path.join(fd, nr + ".jpg"), "wb").write(b"x")
    return os.path.join(od, "objekt.json")

def laden(root, objekt, env=None):
    alt_root, alt_env = FO.ROOT, os.environ.pop("RCPARK_HAUPTORDNER", None)
    if env: os.environ["RCPARK_HAUPTORDNER"] = env
    FO.ROOT = root; err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err): _, cams = FO.kameras_laden(objekt)
    finally:
        FO.ROOT = alt_root; os.environ.pop("RCPARK_HAUPTORDNER", None)
        if alt_env is not None: os.environ["RCPARK_HAUPTORDNER"] = alt_env
    return cams, err.getvalue()

os.environ.pop("RCPARK_HAUPTORDNER", None)   # 09.12.2026: schnelltest.sh exportiert sie im Agenten-Worktree -> Probe B mass die Variable statt der .git-Datei (rot nur dort)
with tempfile.TemporaryDirectory() as T:
    haupt = os.path.join(T, "haupt"); wt = os.path.join(T, "haupt", ".claude", "worktrees", "w")
    baue(haupt, True); obj_wt = baue(wt, False); os.makedirs(os.path.join(haupt, ".git", "worktrees", "w"), exist_ok=True)
    print("A) RCPARK_HAUPTORDNER")
    cams, _ = laden(wt, obj_wt, env=haupt)
    pruef(len(cams) == 2, f"2 Kameras aus dem Hauptordner geladen (ist {len(cams)})")
    print("B) .git-Datei des Worktrees, ohne Umgebungsvariable")
    open(os.path.join(wt, ".git"), "w").write(f"gitdir: {os.path.join(haupt, '.git', 'worktrees', 'w')}\n")
    pruef(pfade.hauptordner(wt) == haupt, f"pfade.hauptordner erkennt den Hauptordner ({pfade.hauptordner(wt)})")
    cams, _ = laden(wt, obj_wt)
    pruef(len(cams) == 2, f"2 Kameras ohne Umgebungsvariable geladen (ist {len(cams)})")
    print("C) Bild fehlt wirklich -> laut")
    T2 = os.path.join(T, "allein"); obj2 = baue(T2, False)
    cams, err = laden(T2, obj2)
    pruef(len(cams) == 0 and "WARNUNG" in err and "2 von 2" in err, f"Warnung mit Anzahl auf stderr ({err.strip()[:120]!r})")

print("ERGEBNIS:", "alle Pruefungen bestanden" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
