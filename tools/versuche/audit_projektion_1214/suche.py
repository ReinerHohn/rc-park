#!/usr/bin/env python3
"""Audit 14.12.2026: Muster 'Messung wird auf Modell projiziert/gerastet/geklemmt'. Nur lesen. Aufruf: python3 -I suche.py [--zaehlen|--hash]
Durchsucht tools/*.py (ohne tools/versuche, test_*) und modelle/*.py. Ausgabe sortiert, deterministisch: datei:zeile:muster:text"""
import re, sys, glob, os, hashlib
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MUSTER = {
    "P_ebene_dot": r"(?:-\s*(?:np\.)?dot\([^)]*\)\s*\*\s*\w+|(?:np\.)?dot\([^)]*\b(?:nrm|normal\w*|nw|n_wand|d_|wnormal)\b[^)]*\))",
    "P_auf_wand": r"(?i)auf\s+(?:die\s+)?(?:modell)?(?:wand|ebene|achse|fl[aä]che)\b(?:\w*\s)?(?:proj|leg|zwing|schieb|setz)|proj\w*\s+(?:auf|onto)|(?:auf|in)\s+die\s+(?:modell)?wand\w*\s+projiz",
    "P_proj_fn": r"\bdef\s+\w*proj\w*\(|\bproj\w*\s*=\s*lambda|\bproject_\w+|\bproj_\w+\(",
    "P_snap": r"(?i)\bsnap\w*",
    "P_clip_modell": r"(?i)np\.clip\([^)]*(?:wand|dach|first|traufe|hoehe|breite|bbox|modell|gitter|raster|z_?(?:min|max)|lo\b|hi\b)",
    "P_naechste": r"(?i)naechste\w*\s+(?:wand|flaeche|ebene|achse|raster|kante)|nearest_(?:plane|wall|face)|closest_(?:plane|point)",
    "P_raster_round": r"(?i)(?:np\.)?round\([^)]*/\s*\(?\s*\w*(?:raster|gitter|step|schritt|pitch|zelle)\w*|\bfloor\([^)]*/\s*\w*(?:raster|gitter|zelle)\w*",
    "P_wand_suchen": r"wand_suchen|wand_waehlen|naechste_wand",
    "P_matmul_normale": r"\)\s*@\s*(?:n|d|nrm|normal\w*|nw)\b",
    "P_dot_basis": r"np\.dot\(.*\)\s*-\s*W0|np\.dot\(.*-\s*W0\s*,\s*(?:e|d|n|d_)\)",
    "P_klemm_einrast": r"(?i)klemm(?:e|ung|t)\b|geklemmt|einrast\w*|kanten_einrasten",
    "P_pt_tz": r"\bpt\s*=\s*lambda\s+t\s*,\s*z|W0\s*\+\s*t\s*\*\s*e",
}
RE = {k: re.compile(v) for k, v in MUSTER.items()}

def dateien():
    d = sorted(glob.glob(os.path.join(R, "tools", "*.py")) + glob.glob(os.path.join(R, "modelle", "*.py")))
    return [f for f in d if not os.path.basename(f).startswith("test_")]

def suche():
    out, n = [], 0
    for f in dateien():
        n += 1
        try:
            zeilen = open(f, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        for i, z in enumerate(zeilen, 1):
            for k, rx in RE.items():
                if rx.search(z):
                    out.append(f"{os.path.relpath(f, R)}:{i}:{k}:{z.strip()[:140]}")
    return n, sorted(out)

# Handklassifikation (Datei, von, bis, Id, Gestalt, Kurz). Alles andere = Standard "H: harmlos nach Muster (Kamera-3D->Bild, Bildraster, Render, Test) - NICHT einzeln gelesen".
KLASSE = [
 ("tools/anschlussdach_ecken.py", 71, 120, "G1", True, "Traufecken auf Modellwand projiziert (Tiefe d verloren)"),
 ("tools/anschlussdach_mass.py", 109, 130, "G2", True, "wand_suchen: Wand = naechste senkrechte MODELLflaeche (Zielebene fuer G1)"),
 ("tools/wandlage_fotokanten.py", 40, 90, "G3", True, "Koerperwand = lotrechter Median der Fotokanten, Neigung der RANSAC-Ebene entfaellt"),
 ("tools/relief_einsatz.py", 276, 285, "G4", True, "Relief: Ebenentrend abgezogen, Median 0, Klemme -0,08/+0,15 m"),
 ("tools/fassaden_kette.py", 226, 232, "G5", True, "relief_roh: Vorstand auf +1 cm hinter Klemme, Ebenentrend weg, Lage = LoD2-Grundkoerper"),
 ("tools/form_aus_wandbild.py", 543, 543, "G6", True, "Vorsprungtiefe clip(0..D)"),
 ("tools/quader_raster.py", 126, 134, "G7", True, "Bossen-Woelbung je Stein auf 0..p90 des Feldes geklemmt"),
 ("tools/bauteile.py", 2764, 2782, "G8", True, "anschlussdach_spaet: Querschnitt seitlich auf Rundkoerperradius geklemmt (Einbindung)"),
 ("tools/wolke_carving.py", 219, 228, "G9", True, "einrasten: Netzknoten <0,12 m auf Wolken-Lotebene (Wolke bestimmt Gestalt; nicht in gesamtkette)"),
 ("tools/ebenen_einrasten.py", 1, 40, "G9", True, "Netzknoten <0,15 m auf RANSAC-Wolkenebene (nicht in gesamtkette)"),
 ("tools/editor_modell.py", 651, 651, "G10", True, "Editor: Linien auf waagerecht/senkrecht einrasten <=2 Grad"),
 ("tools/form_aus_wandbild.py", 194, 260, "G11", True, "kanten_einrasten: Lochumrisse an FOTOkanten <=2,5 cm (Messung->Messung, erlaubt)"),
 ("tools/durchfahrt_pruefen.py", 255, 270, "G12", True, "Tiefe Durchfahrt = Modell-Fassadenabstand + 0,6 (Stichprobenfund)"),
 ("tools/hoehen_angleich.py", 225, 236, "H1", False, "Richtung Modell->Messung (Modell wird korrigiert), Messung bleibt"),
 ("tools/anschluss_bild_r.py", 1, 40, "N1", False, "NEGATIVKONTROLLE: reine Bildausgabe ALT/NEU, nur Titeltext"),
]
def klassifiziere(zeile):
    f, ln = zeile.split(":")[0], int(zeile.split(":")[1])
    for d, a, b, i, g, k in KLASSE:
        if f == d and a <= ln <= b: return i, g, k
    return "H", False, "harmlos nach Muster (nicht einzeln gelesen)"

if __name__ == "__main__":
    n, out = suche()
    h = hashlib.sha1("\n".join(out).encode()).hexdigest()[:12]
    if "--hash" in sys.argv: print(h); sys.exit(0)
    if "--klassen" in sys.argv:
        import collections
        c = collections.Counter(); 
        for l in out:
            i, g, k = klassifiziere(l); c[(i, g)] += 1
            if g or i[0] == "N": print(l.split(":", 3)[0] + ":" + l.split(":")[1], i, k)
        print("# Klassen:", dict((f"{a}{'*' if g else ''}", v) for (a, g), v in sorted(c.items())), f"gestalt_treffer={sum(v for (a, g), v in c.items() if g)} von {len(out)}")
        sys.exit(0)
    if "--zaehlen" in sys.argv:
        import collections
        c = collections.Counter(l.split(":", 3)[2] for l in out); fz = len({l.split(":")[0] for l in out})
        print(f"dateien={n} treffer={len(out)} dateien_mit_treffer={fz} hash={h}"); [print(k, v) for k, v in sorted(c.items())]
        sys.exit(0)
    print("\n".join(out)); print(f"# dateien={n} treffer={len(out)} hash={h}", file=sys.stderr)
