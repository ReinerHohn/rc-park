#!/usr/bin/env python3
"""ansicht_pflicht.py HTML --stl a.stl[,b.stl] [--aus ORDNER] - Pflicht vor jeder Veroeffentlichung der 3D-Seite (Nutzer 09.12.2026, Umgang-Ecken uebersehen).
Rendert je Stand 6 Ansichten (Sued, Nord, West, Ost, Laufgang schraeg SW und NO bei z 37) nach ORDNER und schreibt das Pruefzeichen
<ablage>/<sha256(HTML)[:16]>.json. Der Hook .claude/hooks/ansicht_waechter.py laesst publish nur mit Pruefzeichen fuer GENAU diese Datei zu.
Rueckschritt-Stellen: tools/rueckschritt_bilder.py (Bild BEZUG | NEU je Stelle) - auch diese Bilder ansehen.
Danach MUESSEN die Bilder mit Read angesehen werden (Hook kann das nicht pruefen; Bericht nennt je Ansicht einen Befund).
Verwandt: tools/modell_ansicht.py, .claude/hooks/ansicht_waechter.py, Skill handy-3d. Vorlaeufer: keiner.
Modellrahmen: Sued-Wand x ca. -7,7 (Blick +x), Nord x ca. 3,3, Ost y ca. 9, West y ca. 25; Mitte (-2,17,22)."""
import sys, os, json, hashlib, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__)); ABLAGE = "/media/oem/rcdaten/tmp/ansicht_pflicht"
ANSICHTEN = {  # name: (von, nach, f)
    "sued": ((-45, 17, 22), (0, 17, 22), 700), "nord": ((45, 17, 22), (-2, 17, 22), 700),
    "west": ((-2, 65, 22), (-2, 17, 22), 700), "ost": ((-2, -35, 22), (-2, 17, 22), 700),
    "laufgang_sw": ((-25, 32, 45), (-6, 22, 36.5), 1400), "laufgang_no": ((12, -2, 45), (0, 10, 36.5), 1400)}
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
def main(a):
    if len(a) < 3 or "--stl" not in a: sys.exit(__doc__)
    html = a[0]; stls = a[a.index("--stl") + 1].split(",")
    rs = None   # Rueckschritt-Stellen (10.12.2026): ohne --rueckschritt NEU --vorlauf BEZUG oder --ohne_rueckschritt "Grund" kein Pruefzeichen
    if "--rueckschritt" in a and "--vorlauf" in a:
        r = subprocess.run(["python3", os.path.join(HERE, "rueckschritt_bilder.py"), a[a.index("--rueckschritt") + 1], "--vorlauf", a[a.index("--vorlauf") + 1]], capture_output=True, text=True)
        if r.returncode: sys.exit("RUECKSCHRITT-BILDER FEHLT: " + (r.stdout + r.stderr)[-300:])
        rs = dict(neu=a[a.index("--rueckschritt") + 1], bezug=a[a.index("--vorlauf") + 1], ausgabe=r.stdout)
    elif "--ohne_rueckschritt" in a: rs = dict(ohne=a[a.index("--ohne_rueckschritt") + 1])
    else: sys.exit("ANSICHT-PFLICHT: --rueckschritt <Kurzkette-neu> --vorlauf <Kurzkette-Bezug> angeben (Bilder der Stellen, die der Stand verschlechtert) oder --ohne_rueckschritt \"Grund\"")
    aus = a[a.index("--aus") + 1] if "--aus" in a else os.path.join(ABLAGE, "bilder_" + sha(html))
    os.makedirs(aus, exist_ok=True); bilder = []
    for s in stls:
        n = os.path.splitext(os.path.basename(s))[0]
        for k, (v, z, f) in ANSICHTEN.items():
            o = os.path.join(aus, f"{n}_{k}.jpg")
            r = subprocess.run(["/media/oem/scan/venv-seg/bin/python", "-I", os.path.join(HERE, "modell_ansicht.py"), o, "--stl", s,
                                "--von", *map(str, v), "--nach", *map(str, z), "--f", str(f), "--groesse", "900", "1200"], capture_output=True, text=True)
            if r.returncode or not os.path.exists(o): sys.exit(f"ANSICHT FEHLT {n} {k}: {r.stderr[-200:]}")
            bilder.append(o)
    os.makedirs(ABLAGE, exist_ok=True)
    json.dump({"html": os.path.abspath(html), "sha": sha(html), "stl": stls, "bilder": bilder, "rueckschritt": rs, "zeit": time.strftime("%F %T")},
              open(os.path.join(ABLAGE, sha(html) + ".json"), "w"), indent=1)
    print("PRUEFZEICHEN", sha(html)); print((rs or {}).get("ausgabe", "")); print("\n".join(bilder)); print("JETZT jedes Bild mit Read ansehen; je Ansicht einen Befund im Bericht nennen.")
if __name__ == "__main__": main(sys.argv[1:])
