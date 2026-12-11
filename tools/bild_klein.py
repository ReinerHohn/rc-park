#!/usr/bin/env python3
"""bild_klein.py - Bilder fuer die Sicht eines Agenten verkleinern (11.12.2026, Tokens sparen: Bildkosten wachsen mit der Pixelzahl; fuer Foto|V3|alt|neu-Vergleiche reichen 1600 px Breite).
Verwandt: .claude/workflows/v3-bauteil.js (Skeptiker). Aufruf: python3 -I tools/bild_klein.py --aus DIR [--breite 1600] BILD...  -> schreibt DIR/<name>_klein.jpg, druckt die Pfade.
Nie das Original ueberschreiben; kleinere Bilder bleiben unveraendert (als _klein kopiert)."""
import os, sys, argparse
from PIL import Image


def verkleinere(pfad, aus, breite=1600, qualitaet=85):
    im = Image.open(pfad).convert("RGB")
    if im.width > breite: im = im.resize((breite, round(im.height * breite / im.width)), Image.LANCZOS)
    os.makedirs(aus, exist_ok=True); ziel = os.path.join(aus, os.path.splitext(os.path.basename(pfad))[0] + "_klein.jpg")
    im.save(ziel, "JPEG", quality=qualitaet); return ziel


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("bilder", nargs="+"); ap.add_argument("--aus", required=True); ap.add_argument("--breite", type=int, default=1600); a = ap.parse_args(argv)
    for b in a.bilder: print(verkleinere(b, a.aus, a.breite))
    return 0


if __name__ == "__main__": sys.exit(main())
