#!/usr/bin/env python3
"""viewer_staende.py - MODELLSTAENDE eines Objekts (nur STL, keine dichte Wolke) in EINER selbstenthaltenen 3D-HTML zum Drehen und Vergleichen:
Umschalter je Stand, 'Vergleich' (mehrere uebereinander), Ueberblenden A -> B (Regler), halbtransparent, H0-Figur 1,75 m + 10-m-Massstab, Messen.

Anlass 28.11.2026 (Nutzer): "das MODELL (nicht die dichte Wolke) drehen und Staende vergleichen" - Bestand 24.11. gegen Kette 1127b/1128x.
Die Standliste liegt neben der Seite (<aus>.staende.json); jeder Aufruf mit --stand ERGAENZT bzw. ersetzt (gleicher Name) und baut die Seite neu.
Laufende Ausgaben (modelle/stl/..., Kettenkopien) werden beim Eintragen nach /media/oem/rcdaten/tmp/stl_staende/<obj>_<name>_<mtime>.stl kopiert
(28.11.: kette_integ/modelle/stl ist ein Symlink auf modelle/stl - der STL von 1128d war beim Ansehen schon von 1128e ueberschrieben).

Aufruf (beliebiges python3; gebaut wird mit venv-seg, 1 Kern, nice):
  python3 tools/viewer_staende.py --stand "Bestand 24.11.=/media/oem/rcdaten/rc-park_bestand/schwabentor-1122/2026-11-25_0227/schwabentor-1122_1-87.stl=Bestbild 24.11."
  python3 tools/viewer_staende.py --stand "Kette 1129a=modelle/stl/schwabentor-1122_1-87.stl"       # spaeter: einen Stand ergaenzen, Seite neu
  python3 tools/viewer_staende.py --weg "Kette 1127b"      |  --liste (nur zeigen)  |  --neu (Liste leeren)  |  --start NAME (beim Oeffnen gezeigt; sonst der letzte)
  Optionen: --objekt modelle/schwabentor-1122/objekt.json --aus /media/oem/rcdaten/tmp/viewer_staende/schwabentor_staende.html --dreiecke 300000 --max_mb 14
Adresse: #stand=0,2 (Staende), #ueber=0,2,0.5 (A, B, Anteil B), #sicht=nord, #halb=1, #aus=f (Figur aus).
Exit 0 = Seite geschrieben und <= max_mb; sonst Exit von viewer_v2_bauen (3 = zu gross).

Verwandt: tools/viewer_v2_bauen.py (baut die Seite; hier ohne Wolke/Kameras/Linien aufgerufen, Template tools/viewer_v2.tpl.html),
tools/viewer_vergleich.py (aelterer Zwei-Modell-Vergleich), tools/viewer_bauen.py (H0-Modelle als Galerie). Vorlaeufer: viewer_v2_bauen --stand (28.11. 09:21,
Bestand gegen 1127b) - dort muss jeder Stand bei jedem Aufruf neu angegeben werden und die Wolke ist Pflichtteil der Seite.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, time

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T)
PY_SEG = "/media/oem/scan/venv-seg/bin/python"
ARCHIV = "/media/oem/rcdaten/tmp/stl_staende"


def kurz_hash(p, n=1 << 20):
    """sha1 ueber Groesse + erstes und letztes MB (Kennung fuer 'welcher STL'; ganze 185 MB lesen waere zu teuer je Aufruf)."""
    h = hashlib.sha1(str(os.path.getsize(p)).encode())
    with open(p, "rb") as f:
        h.update(f.read(n)); f.seek(max(0, os.path.getsize(p) - n)); h.update(f.read(n))
    return h.hexdigest()[:10]


def dreiecke(p):
    with open(p, "rb") as f:
        f.seek(80); n = int.from_bytes(f.read(4), "little")
    return n if os.path.getsize(p) == 84 + 50 * n else -1         # -1 = ASCII-STL (Zahl unbekannt)


def einfrieren(name, pfad, obj):
    """Laufende Ausgaben (alles ausserhalb ARCHIV / rc-park_bestand) als feste Kopie ablegen; Rueckgabe = Pfad der festen Datei."""
    pfad = os.path.abspath(pfad)
    if pfad.startswith(ARCHIV + "/") or "/rc-park_bestand/" in pfad: return pfad
    zeit = time.strftime("%Y-%m-%d_%H%M", time.localtime(os.path.getmtime(pfad)))
    ziel = os.path.join(ARCHIV, f"{obj}_{''.join(c if c.isalnum() else '_' for c in name).strip('_')}_{zeit}.stl")
    if not (os.path.exists(ziel) and os.path.getsize(ziel) == os.path.getsize(pfad)):
        os.makedirs(ARCHIV, exist_ok=True); g = os.path.getsize(pfad); m = os.path.getmtime(pfad)
        shutil.copy2(pfad, ziel + ".teil"); os.replace(ziel + ".teil", ziel)
        if os.path.getsize(pfad) != g or os.path.getmtime(pfad) != m: sys.exit(f"FEHLER: {pfad} wurde waehrend des Kopierens neu geschrieben - spaeter wiederholen")
    print(f"  fest: {pfad} -> {ziel}")
    return ziel


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--objekt", default="modelle/schwabentor-1122/objekt.json")
    ap.add_argument("--aus", default="/media/oem/rcdaten/tmp/viewer_staende/schwabentor_staende.html")
    ap.add_argument("--stand", action="append", default=[], help="NAME=PFAD.stl[=HERKUNFT] (mehrfach; gleicher Name ersetzt)")
    ap.add_argument("--weg", action="append", default=[]); ap.add_argument("--neu", action="store_true"); ap.add_argument("--liste", action="store_true")
    ap.add_argument("--start", default=""); ap.add_argument("--hinweis", default="")
    ap.add_argument("--dreiecke", type=int, default=300000); ap.add_argument("--max_mb", type=float, default=14.0); ap.add_argument("--ohne_dom1", action="store_true")
    a = ap.parse_args()
    objekt = a.objekt if os.path.isabs(a.objekt) else os.path.join(ROOT, a.objekt)
    if not os.path.exists(objekt) and not os.path.isabs(a.objekt):         # Worktree ohne objekt.json (nicht eingecheckt): Hauptarbeitskopie lesen
        haupt = os.path.dirname(os.path.abspath(subprocess.run(["git", "-C", ROOT, "rev-parse", "--git-common-dir"], capture_output=True, text=True).stdout.strip() or ROOT))
        if os.path.exists(os.path.join(haupt, a.objekt)): objekt = os.path.join(haupt, a.objekt); print(f"  objekt.json aus der Hauptarbeitskopie: {objekt}")
    if not os.path.exists(objekt): sys.exit(f"FEHLER: {objekt} fehlt")
    obj = os.path.basename(os.path.dirname(objekt)); repo = os.path.dirname(os.path.dirname(os.path.dirname(objekt)))
    lj = a.aus + ".staende.json"
    L = [] if a.neu or not os.path.exists(lj) else json.load(open(lj))["staende"]
    for nm in a.weg: L = [s for s in L if s["name"] != nm]
    for s in a.stand:
        teile = s.split("=", 2)
        if len(teile) < 2: sys.exit(f"FEHLER: --stand '{s}' braucht NAME=PFAD.stl")
        nm, pfad = teile[0].strip(), teile[1].strip(); pfad = pfad if os.path.isabs(pfad) else os.path.join(ROOT, pfad)
        if not os.path.isfile(pfad): sys.exit(f"FEHLER: {pfad} fehlt")
        quelle = os.path.abspath(pfad); mt = time.strftime("%d.%m. %H:%M", time.localtime(os.path.getmtime(pfad))); fest = einfrieren(nm, pfad, obj)
        herk = (teile[2].strip() + "; " if len(teile) > 2 and teile[2].strip() else "") + f"STL {quelle} vom {mt}" + (f", fest als {os.path.basename(fest)}" if fest != quelle else "")
        e = dict(name=nm, pfad=fest, quelle=quelle, herkunft=herk, dreiecke=dreiecke(fest), hash=kurz_hash(fest), eingetragen=time.strftime("%Y-%m-%d %H:%M"))
        L = [x for x in L if x["name"] != nm] + [e]
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
    json.dump(dict(objekt=objekt, staende=L), open(lj, "w"), ensure_ascii=False, indent=1)
    for i, s in enumerate(L): print(f"  {i}: {s['name']}: {s['dreiecke']} Dreiecke, {s['pfad']} (hash {s['hash']})")
    if a.liste or not L: return 0 if L else print("keine Staende eingetragen") or 1
    for s in L:                                                           # Kennung pruefen (Datei unter dem Stand darf sich nicht still aendern, L52)
        if kurz_hash(s["pfad"]) != s["hash"]: sys.exit(f"FEHLER: {s['pfad']} hat sich seit dem Eintragen geaendert - Stand '{s['name']}' neu eintragen")
    start = next((i for i, s in enumerate(L) if s["name"] == a.start), len(L) - 1)
    cmd = ["nice", "-n", "15", PY_SEG, "-I", os.path.join(T, "viewer_v2_bauen.py"), objekt, a.aus, "--dreiecke", str(a.dreiecke), "--max_mb", str(a.max_mb),
           "--stand_start", str(start), "--stand_hinweis", a.hinweis or f"{len(L)} Modellstände, Liste {lj}; Ergänzen: python3 tools/viewer_staende.py --stand NAME=PFAD.stl"]
    cmd += ["--ohne_dom1"] if a.ohne_dom1 else []
    for s in L: cmd += ["--stand", f"{s['name']}|{s['pfad']}|{s['herkunft']} (hash {s['hash']})"]
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    rc = subprocess.call(cmd, cwd=repo, env=env)            # cwd = Arbeitskopie des Objekts (relative Pfade in objekt.json, z. B. LoD2)
    if rc in (0, 3): print(f"-> {a.aus} ({os.path.getsize(a.aus) / 1e6:.2f} MB), {len(L)} Staende")
    return rc


if __name__ == "__main__":
    sys.exit(main())
