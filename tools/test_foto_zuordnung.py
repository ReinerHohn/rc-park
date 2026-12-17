#!/usr/bin/env python3
"""test_foto_zuordnung.py - Kamera/Foto-Zuordnung EXAKT (17.12.2026, Kleinfehler-Fund kamera1, Klasse UNSCHARFER FOTO-GLOB).
Befund: glob(nr + "_*") wurde VOR glob(nr + ".*") probiert. Gibt es zur Kamera 'nr' das Foto nr.jpg UND ein anderes Foto nr_2.jpg
(Videobild vf_020 / vf_020_2, eigen__IMG_..._113459 / ..._2), bekam die Kamera nr das FREMDE Bild nr_2.jpg (schwabentor-1122: 45 von 1351
K-Dateien, 40 von 965 Pool-Kameras; Finder, foto_diff, foto_mass, Kantenbeleg massen gegen das falsche Foto).
Erwartet (pfade.foto_zu_nr):
  A) exakter Basisname gewinnt: nr.jpg, auch wenn nr_2.jpg existiert
  B) Altbenennung '<nr>_<Originalname>' (martinstor 030_Freiburg_...jpg) bleibt erreichbar, wenn es kein nr.<endung> gibt
  C) Mehrdeutigkeit = hart rot (FotoMehrdeutig) statt stilles Waehlen: nr.jpg + nr.png; zwei Altbenennungs-Kandidaten;
     nur 'nr_<Ziffern>' (= Kopie/anderes Bild, nicht Altbenennung)
  D) Endungsliste: nr.json / nr_silhouette.json zaehlen nicht als Foto; glob-Sonderzeichen im Namen werden maskiert
  E) Quelltext-Waechter: kein Werkzeug unter tools/ probiert glob(<name> + "_*") VOR bzw. VEREINT mit glob(<name> + ".*")
Ohne echte Daten, < 1 s. Aufruf: python3 -I tools/test_foto_zuordnung.py"""
import os, sys, re, glob, tempfile
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import pfade

fehler = []


def pruef(bed, text):
    if not bed: fehler.append(text); print("FEHLER", text)


def leg(d, *namen):
    for n in namen: open(os.path.join(d, n), "w").close()


with tempfile.TemporaryDirectory(prefix="test_fotozuordnung_") as d:
    fz = getattr(pfade, "foto_zu_nr", None)
    pruef(fz is not None, "pfade.foto_zu_nr fehlt (exakte Zuordnung Kamera -> Foto)")
    if fz:
        Fm = pfade.FotoMehrdeutig
        leg(d, "vf_020.jpg", "vf_020_2.jpg", "030_Freiburg_Martinstor.jpg", "g2.jpg", "g2_silhouette.json", "x.json",
            "dup.jpg", "dup.png", "alt_A.jpg", "alt_B.jpg", "nurkopie_2.jpg", "a[1].jpg")
        r = fz(d, "vf_020"); pruef([os.path.basename(p) for p in r] == ["vf_020.jpg"], f"A: vf_020 -> {r} statt vf_020.jpg")
        r = fz(d, "vf_020_2"); pruef([os.path.basename(p) for p in r] == ["vf_020_2.jpg"], f"A2: vf_020_2 -> {r}")
        r = fz(d, "030"); pruef([os.path.basename(p) for p in r] == ["030_Freiburg_Martinstor.jpg"], f"B: Altbenennung 030 -> {r}")
        r = fz(d, "g2"); pruef([os.path.basename(p) for p in r] == ["g2.jpg"], f"D: g2 -> {r}")
        pruef(fz(d, "x") == [], "D: x.json darf kein Foto sein")
        pruef(fz(d, "gibtsnicht") == [], "kein Foto -> []")
        r = fz(d, "a[1]"); pruef([os.path.basename(p) for p in r] == ["a[1].jpg"], f"D: glob-Sonderzeichen -> {r}")
        for nm, was in (("dup", "nr.jpg+nr.png"), ("alt", "zwei Altbenennungen"), ("nurkopie", "nur nr_<Ziffern>")):
            try: r = fz(d, nm); pruef(False, f"C: {was} still gewaehlt: {r}")
            except Fm as e: pruef(nm in str(e), f"C: Meldung ohne Name: {e}")

# E) Quelltext-Waechter gegen die Klasse (Praefix-Glob vor/neben exaktem Glob)
MUSTER = re.compile(r'\+\s*"_\*"\s*\)\s*\)?\s*(or|\+)\s*[\w.]*glob\([^)]*\+\s*"\.\*"')
treffer = []
for p in sorted(glob.glob(os.path.join(HIER, "*.py"))):
    if os.path.basename(p) == os.path.basename(__file__): continue
    for i, z in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        if MUSTER.search(z) and "test_" not in os.path.basename(p): treffer.append(f"{os.path.basename(p)}:{i}")
pruef(not treffer, f"E: Praefix-Glob '_*' vor/neben exaktem '.*' (fremdes Foto bei nr/nr_2): {len(treffer)} Stellen {treffer[:12]}")

print("OK test_foto_zuordnung" if not fehler else f"ROT {len(fehler)}")
sys.exit(1 if fehler else 0)
