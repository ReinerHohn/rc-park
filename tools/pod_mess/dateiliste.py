#!/usr/bin/env python3
"""dateiliste.py <objekt.json> <aus> <tools> <stl-pfad>... -> Liste (eine je Zeile, absolut) aller Dateien/Ordner, die dreiervergleich.py auf dem Pod braucht.
Nur lesen, nichts rechnen. Fotos = Fotosatz ALLER Zonen aus <aus>/zonen.json (wie --fotos_alle_zonen), Suche wie teil_fotoform (fotos_dir/<nr>.* | <nr>_* | K.bild_datei).
Fehlt etwas (K-Datei, Foto, Wolke): Meldung auf stderr und rc=3 - nie still weglassen."""
import sys, os, json, glob

objp, aus, tools = [os.path.abspath(p) for p in sys.argv[1:4]]; stls = [os.path.abspath(p) for p in sys.argv[4:]]
od = os.path.dirname(objp); r_orig = os.path.dirname(os.path.dirname(od)); obj = json.load(open(objp))
L = []; fehl = []
AUSLASSEN = ("sfm", "relief")                                   # gross, vom Messweg nicht gelesen (Eichprobe 29.11. ohne sie bestanden)
for e in sorted(os.listdir(od)):
    p = os.path.join(od, e)
    if e in AUSLASSEN or e.startswith("audit_"): continue
    if e == "audit": L += sorted(glob.glob(os.path.join(p, "*.json"))); continue      # Bilder des Audits nicht (111 MB)
    L.append(p)
fd = obj["fotos_dir"] if os.path.isabs(obj["fotos_dir"]) else os.path.join(r_orig, obj["fotos_dir"])
Z = json.load(open(os.path.join(aus, "zonen.json")))["zonen"]; alle = []
for z in Z: alle += [f for f in Z[z]["fotos"] if f not in alle]
for nr in alle:
    kp = os.path.join(od, "messprotokoll", f"K-{nr}.json")
    if not os.path.exists(kp): fehl.append("K-Datei " + nr); continue
    kk = json.load(open(kp)).get("kamera") or {}
    b = glob.glob(os.path.join(fd, nr + ".*")) or glob.glob(os.path.join(fd, nr + "_*"))
    if not b and kk.get("bild_datei") and os.path.isfile(kk["bild_datei"]): b = [kk["bild_datei"]]
    if not b: fehl.append("Foto " + nr); continue
    L.append(b[0])
# 03.12.2026 (Kaufhaus-Pod zonen_fremd_0312: 12 von 12 Fotos 'kein Foto in fotos_dir', still '0 Teile beurteilt'): <daten>/fassade/fassaden.json steht im
# Frische-Schluessel von zonen.json (dreiervergleich, daten = /media/oem/scan/rc-park_daten/<objekt>) - fehlt sie auf dem Pod, bestimmt er Zonen + Fotosatz NEU
# (Rueckfall 'gleich verteilt') und misst Fotos, die nie hochgeladen wurden. Darum mit hoch (klein); pod_lauf.sh verlangt zusaetzlich 'zonen.json: wiederverwendet'.
fa = os.path.join(os.environ.get("RCPARK_DATEN_WURZEL", "/media/oem/scan/rc-park_daten"), os.path.basename(od), "fassade", "fassaden.json")
if os.path.isfile(fa): L.append(fa)
# 03.12.2026 (Befund lage_fremd): Verdeckungswolke nur OBJEKTEIGEN (tools/wolke_wahl.py, Lagepruefung auf dem Pod in teil_fotoform) - frueher still die
# Kaufhaus-Wolke lot2 fuer jedes Objekt. Keine eigene Wolke = nichts hochladen (teil_fotoform misst dann ohne Wolken-Verdeckung, mit HINWEIS im Log).
sys.path[:0] = [tools, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]   # Werkzeugstand des Laufs (dateiliste liegt als Kopie in <aus>/_platz)
import wolke_wahl as WW
if os.environ.get("RCPARK_WOLKE_VERDECKUNG", "an") != "aus":
    for wp, herkunft in WW.kandidaten(obj, objp, r_orig):   # nur Verdeckung (Lage-Veto), nie Gestalt
        if os.path.exists(wp): L.append(wp)
        else: fehl.append(f"Wolke {wp} ({herkunft})")
for s in stls:
    if os.path.isfile(s): L.append(s)
    else: fehl.append("STL " + s)
L += [tools, aus]
print("\n".join(L))
sys.stderr.write(f"dateiliste: {len(alle)} Fotos, {len(L)} Eintraege\n")
if fehl: sys.stderr.write("FEHLT: " + "; ".join(fehl) + "\n"); sys.exit(3)
