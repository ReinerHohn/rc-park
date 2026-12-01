#!/usr/bin/env python3
"""viewer_staende.py - MODELLSTAENDE eines Objekts (nur STL, keine dichte Wolke) in EINER selbstenthaltenen 3D-HTML zum Drehen und Vergleichen:
Umschalter je Stand, 'Vergleich' (mehrere uebereinander), Ueberblenden A -> B (Regler), halbtransparent, H0-Figur 1,75 m + 10-m-Massstab, Messen.

Anlass 28.11.2026 (Nutzer): "das MODELL (nicht die dichte Wolke) drehen und Staende vergleichen" - Bestand 24.11. gegen Kette 1127b/1128x.
Die Standliste liegt neben der Seite (<aus>.staende.json); jeder Aufruf mit --stand ERGAENZT bzw. ersetzt (gleicher Name) und baut die Seite neu.
Laufende Ausgaben (modelle/stl/..., Kettenkopien) werden beim Eintragen nach /media/oem/rcdaten/tmp/stl_staende/<obj>_<name>_<mtime>.stl kopiert
(28.11.: kette_integ/modelle/stl ist ein Symlink auf modelle/stl - der STL von 1128d war beim Ansehen schon von 1128e ueberschrieben).

Aufruf (beliebiges python3; gebaut wird mit venv-seg, nice; 01.12.: Staende parallel (volle Kette aktiv -> nur E-Kerne 16-27, nice 19) und je Stand
aus dem Netz-Cache /media/oem/rcdaten/tmp/viewer_staende/cache - ein neuer Stand rechnet nur sich selbst + ggf. die kleinere Seitenstufe; --ohne_cache = Vergleich):
  python3 tools/viewer_staende.py --stand "Bestand 24.11.=/media/oem/rcdaten/rc-park_bestand/schwabentor-1122/2026-11-25_0227/schwabentor-1122_1-87.stl=Bestbild 24.11."
  python3 tools/viewer_staende.py --stand "Kette 1129a=modelle/stl/schwabentor-1122_1-87.stl"       # spaeter: einen Stand ergaenzen, Seite neu
  python3 tools/viewer_staende.py --weg "Kette 1127b"      |  --liste (nur zeigen)  |  --neu (Liste leeren)  |  --start NAME (beim Oeffnen gezeigt)
  python3 tools/viewer_staende.py --abnahme "Kette 1129a=bester Kettenstand" --abnahme "Kette 1129b=nicht abgenommen: Traufe schief"
  Optionen: --objekt modelle/schwabentor-1122/objekt.json --aus /media/oem/rcdaten/tmp/viewer_staende/schwabentor_staende.html --dreiecke 900000 --max_mb 14
            --kanten_winkel 40 --liste_von <andere .staende.json> (Staende von dort uebernehmen, z. B. fuer eine neue Seitendatei) --archiv <ordner>
ABNAHME (29.11., Nutzer am Handy: "Mir so einen Muell zu zeigen" - Seite oeffnete mit dem neuesten, NICHT abgenommenen Stand 1129b):
  je Stand Feld 'abnahme' (Etikett im Knopf, in der Standmarke und im Standblock). Startstand: --start NAME, sonst der LETZTE Stand mit
  'bester ...' (abgenommen), sonst der letzte Stand, der nicht 'nicht ...' heisst, sonst der letzte. Klassen: tools/viewer_v2_bauen.abnahme_klasse.
ANZEIGE (29.11.): Kanten standardmaessig an (Feature-Kanten ab --kanten_winkel, Regler in der Seite), Streiflicht an der Kamera, Sandstein statt Rosa,
  Netz gepackt (viewer_v2_bauen.netz_z, ~2,8x kleiner -> ~2,5x mehr Dreiecke je Stand), 'A | B nebeneinander' mit gleicher Kamera.
  Nach dem Bau prueft seite_pruefen() die Seite (Kanten an, Startstand = bester abgenommener, Etiketten, Groesse < 16 MB, nur erlaubte Quellen) -> Exit 4.
Adresse: #stand=0,2 (Staende), #ueber=0,2,0.5 (A, B, Anteil B), #sicht=nord, #halb=1, #aus=f (Figur aus).
Exit 0 = Seite geschrieben und <= max_mb; sonst Exit von viewer_v2_bauen (3 = zu gross); 4 = seite_pruefen rot.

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


SEITE_GRENZE_MB = 16          # Artifact-Grenze je Seite (Artifact-Vertrag, nicht aenderbar)
ERLAUBT = ("https://cdnjs.cloudflare.com/", "https://cdn.jsdelivr.net/npm/", "https://unpkg.com/", "https://fonts.googleapis.com/")


def abnahme_klasse(t):
    """Abnahme-Etikett eines Modellstands -> Klasse fuer Farbe/Startstand (29.11.: Seite oeffnete mit dem neuesten, NICHT abgenommenen Stand).
    'nicht ...' = rot, 'bester ...' = gut (Startstand), '... Ziel/Vergleich ...' = ziel, sonst info (z. B. 'Bestbild alt')."""
    t = (t or "").strip().lower()
    return "" if not t else "rot" if t.startswith("nicht") else "gut" if t.startswith("bester") else "ziel" if ("ziel" in t or "vergleich" in t) else "info"


def startstand(L, start=""):
    """Index des beim Oeffnen gezeigten Stands: --start NAME, sonst der letzte 'bester ...' (abgenommen), sonst der letzte nicht rote, sonst der letzte."""
    if start: return next((i for i, s in enumerate(L) if s["name"] == start), len(L) - 1)
    kl = [abnahme_klasse(s.get("abnahme", "")) for s in L]
    gut = [i for i, k in enumerate(kl) if k == "gut"]; nicht_rot = [i for i, k in enumerate(kl) if k != "rot"]
    return gut[-1] if gut else nicht_rot[-1] if nicht_rot else len(L) - 1


def seite_pruefen(pfad, max_mb=SEITE_GRENZE_MB, start=""):
    """Pruefung der gebauten Seite ohne Browser (29.11., Fehlerklasse 'Anzeige verfaelscht das Urteil'): Kanten standardmaessig an, Startstand = bester
    abgenommener, jeder Stand mit Abnahme-Etikett, Groesse unter der Grenze, externe Quellen nur von erlaubten Hosts. -> Liste der Fehler (leer = gruen)."""
    import re
    f = []; html = open(pfad, encoding="utf-8").read(); mb = len(html.encode()) / 1e6
    if mb > min(max_mb, SEITE_GRENZE_MB): f.append(f"Seite {mb:.2f} MB > {min(max_mb, SEITE_GRENZE_MB)} MB")
    for u in re.findall(r'(?:src|href)="(https?://[^"]+)"', html):
        if not u.startswith(ERLAUBT): f.append(f"externe Quelle nicht erlaubt: {u}")
    m = re.search(r"const DATA = (\{.*?\});\n", html, re.S)
    if not m: return f + ["DATA-Block fehlt"]
    D = json.loads(m.group(1)); S = D.get("staende", [])
    if not D.get("kanten_an"): f.append("Kanten nicht standardmaessig an (DATA.kanten_an fehlt)")
    if 'id="c-k" checked' not in html or '$("c-k").checked = false' in html: f.append("Schalter Modell-Kanten startet aus")
    if not S: return f + ["keine Modellstaende"]
    leer = [s["name"] for s in S if not s.get("abnahme")]
    if leer: f.append(f"Staende ohne Abnahme-Etikett: {leer}")
    soll = startstand(S, start)
    if D.get("stand_start") != soll: f.append(f"Startstand {D.get('stand_start')} ({S[min(D.get('stand_start') or 0, len(S) - 1)]['name']}) statt bester abgenommener {soll} ({S[soll]['name']})")
    if any("mvz" not in s for s in S): f.append("Netz nicht gepackt (mvz fehlt) - Dreiecksbudget verschenkt")
    return f


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--objekt", default="modelle/schwabentor-1122/objekt.json")
    ap.add_argument("--aus", default="/media/oem/rcdaten/tmp/viewer_staende/schwabentor_staende.html")
    ap.add_argument("--stand", action="append", default=[], help="NAME=PFAD.stl[=HERKUNFT] (mehrfach; gleicher Name ersetzt)")
    ap.add_argument("--weg", action="append", default=[]); ap.add_argument("--neu", action="store_true"); ap.add_argument("--liste", action="store_true")
    ap.add_argument("--start", default=""); ap.add_argument("--hinweis", default="")
    ap.add_argument("--abnahme", action="append", default=[], help="NAME=TEXT (mehrfach): Abnahme-Etikett, z. B. 'bester Kettenstand', 'nicht abgenommen: ...', 'Vergleich/Ziel'")
    ap.add_argument("--kanten_winkel", type=int, default=40); ap.add_argument("--archiv", default=ARCHIV); ap.add_argument("--liste_von", default="", help="Standliste aus dieser .staende.json uebernehmen")
    ap.add_argument("--dreiecke", type=int, default=900000); ap.add_argument("--max_mb", type=float, default=14.0); ap.add_argument("--ohne_dom1", action="store_true")
    ap.add_argument("--cache", default="", help="Netz-Cache-Ordner fuer viewer_v2_bauen (leer = dessen Standard /media/oem/rcdaten/tmp/viewer_staende/cache)")
    ap.add_argument("--ohne_cache", action="store_true", help="Vergleichslauf ohne Netz-Cache (Seite muss bitgleich sein)")
    a = ap.parse_args(); globals()["ARCHIV"] = a.archiv
    objekt = a.objekt if os.path.isabs(a.objekt) else os.path.join(ROOT, a.objekt)
    if not os.path.exists(objekt) and not os.path.isabs(a.objekt):         # Worktree ohne objekt.json (nicht eingecheckt): Hauptarbeitskopie lesen
        haupt = os.path.dirname(os.path.abspath(subprocess.run(["git", "-C", ROOT, "rev-parse", "--git-common-dir"], capture_output=True, text=True).stdout.strip() or ROOT))
        if os.path.exists(os.path.join(haupt, a.objekt)): objekt = os.path.join(haupt, a.objekt); print(f"  objekt.json aus der Hauptarbeitskopie: {objekt}")
    if not os.path.exists(objekt): sys.exit(f"FEHLER: {objekt} fehlt")
    obj = os.path.basename(os.path.dirname(objekt)); repo = os.path.dirname(os.path.dirname(os.path.dirname(objekt)))
    lj = a.aus + ".staende.json"
    L = [] if a.neu or not os.path.exists(lj) else json.load(open(lj))["staende"]
    if a.liste_von: L = json.load(open(a.liste_von))["staende"]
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
    for t in a.abnahme:
        nm, _, txt = t.partition("=")
        if not any(s["name"] == nm.strip() for s in L): sys.exit(f"FEHLER: --abnahme '{nm}': Stand nicht in der Liste ({[s['name'] for s in L]})")
        for s in L:
            if s["name"] == nm.strip(): s["abnahme"] = txt.strip()
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
    json.dump(dict(objekt=objekt, staende=L), open(lj, "w"), ensure_ascii=False, indent=1)
    for i, s in enumerate(L): print(f"  {i}: {s['name']} [{s.get('abnahme') or 'OHNE Abnahme-Etikett'}]: {s['dreiecke']} Dreiecke, {s['pfad']} (hash {s['hash']})")
    if a.liste or not L: return 0 if L else print("keine Staende eingetragen") or 1
    for s in L:                                                           # Kennung pruefen (Datei unter dem Stand darf sich nicht still aendern, L52)
        if kurz_hash(s["pfad"]) != s["hash"]: sys.exit(f"FEHLER: {s['pfad']} hat sich seit dem Eintragen geaendert - Stand '{s['name']}' neu eintragen")
    start = startstand(L, a.start); print(f"  Startstand: {start} {L[start]['name']} ({'--start' if a.start else 'bester abgenommener'})")
    cmd = ["nice", "-n", "15", PY_SEG, "-I", os.path.join(T, "viewer_v2_bauen.py"), objekt, a.aus, "--dreiecke", str(a.dreiecke), "--max_mb", str(a.max_mb),
           "--stand_start", str(start), "--kanten_winkel", str(a.kanten_winkel), "--stand_abnahme", json.dumps([s.get("abnahme", "") for s in L], ensure_ascii=False), "--stand_hinweis", a.hinweis or f"{len(L)} Modellstände, Liste {lj}; Ergänzen: python3 tools/viewer_staende.py --stand NAME=PFAD.stl"]
    cmd += ["--ohne_dom1"] if a.ohne_dom1 else []
    cmd += (["--cache", a.cache] if a.cache else []) + (["--ohne_cache"] if a.ohne_cache else [])
    for s in L: cmd += ["--stand", f"{s['name']}|{s['pfad']}|{s['herkunft']} (hash {s['hash']})"]
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    rc = subprocess.call(cmd, cwd=repo, env=env)            # cwd = Arbeitskopie des Objekts (relative Pfade in objekt.json, z. B. LoD2)
    if rc in (0, 3):
        print(f"-> {a.aus} ({os.path.getsize(a.aus) / 1e6:.2f} MB), {len(L)} Staende")
        f = seite_pruefen(a.aus, a.max_mb if rc == 0 else SEITE_GRENZE_MB, a.start)
        print("  SEITENPRUEFUNG " + ("gruen: Kanten an, Startstand = bester abgenommener, Etiketten, Groesse, Quellen" if not f else "ROT: " + " | ".join(f)))
        if f and rc == 0: rc = 4
    return rc


if __name__ == "__main__":
    sys.exit(main())
