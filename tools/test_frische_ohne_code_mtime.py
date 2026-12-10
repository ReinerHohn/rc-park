#!/usr/bin/env python3
"""test_frische_ohne_code_mtime.py - KLASSE 'Frische per mtime der Code-Datei' (10.12.2026, Planschritt M1, Befund 'gleicher Code, anderes STL je Startort').

BEFUND (gemessen): Kurzketten mit identischem tools/ lieferten je Startort ein anderes STL - Haupt-Checkout 805c53b7 (kurz_20261210_104314/_113528),
Worktree c69d44d1 (kurz_20261210_095354/_132128); je Startort byteidentisch. Alle Nicht-Code-Eingaben der Repo-Kopie zeigten in BEIDEN Faellen auf denselben
Haupt-Checkout (bauteil_schleife.ueberlagerung verknuepft alles ausser tools/ und modelle/<ziel> auf das Stand-Repo) - Vermutung 'uncommittete Eingabe' widerlegt.
Erste Abweichung: erster Bau (bauen_mit_fenstern, 416010 vs 417570 Dreiecke), quader_raster w01/w02/w07_mono 124/84/109 vs 127/77/110 Steine.
URSACHE: quader_raster.quader_datei nahm <relief>_q.npz wieder, wenn mtime(_q) >= mtime(quader_raster.py). mtime der Code-Datei = CHECKOUT-Zeit:
Haupt-Checkout 04.12. < Stand-Kopie (copy2, 07.12.) -> alter Zwischenstand still uebernommen; Worktree 10.12. -> neu gerechnet. Parameter (Boegen, Uhren) fehlten im Schluessel.
PRUEFT: (A) Quelltext: kein Werkzeug unter tools/ (ohne test_*) und kein modelle/*_gen.py vergleicht die mtime einer Code-Datei (__file__, *.py, tools/...)
          - Frische geht ueber tools/stufen_cache.frische_schluessel (Inhalt + code_stand). Rot vorher: quader_raster.py, lod2_gebaeude.py, teile_sichtpruefung.py.
        (B) Laufzeit quader_datei (quader_auf_relief per Attrappe): zwei Kopien von quader_raster.py mit mtime 2001 und jetzt (= alter Haupt-Checkout / frischer
          Worktree) entscheiden GLEICH; kopierter Zwischenstand ohne Frische-Marke (neuer als der Code) wird neu gerechnet; gleiche Eingaben -> wiederverwendet;
          geaenderter Parameter (boegen) / geaenderter Relief-Inhalt -> neu. Gegenprobe: unveraenderter Lauf rechnet NICHT neu.
        (C) Quelltext-Beweis: quader_datei enthaelt kein getmtime.
Netzfrei, ohne GPU, < 10 s. Aufruf: tools/py tools/test_frische_ohne_code_mtime.py   (Schnelltest)"""
import os, re, sys, glob, json, shutil, tempfile, importlib.util, io, tokenize
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T)
F = []
def pruef(ok, text):
    print(("ok     " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)

AUFRUF = re.compile(r"(getmtime|\bstat)\s*\(")
NADEL = re.compile(r"__file__|\.py[\"']|[\"']tools[\"']")


def code_mtime_aufrufe(z):
    """Argumente jedes getmtime(...)/stat(...) (geklammert ausbalanciert) -> True, wenn eines eine Code-Datei nennt (__file__, '*.py', 'tools')."""
    for m in AUFRUF.finditer(z):
        i = m.end(); tiefe = 1; j = i
        while j < len(z) and tiefe:
            tiefe += {"(": 1, ")": -1}.get(z[j], 0); j += 1
        if NADEL.search(z[i:j]): return True
    return False


def ohne_kommentare(src):
    """Quelltext ohne Kommentare und Zeichenketten-Inhalte bleiben (Pfadliterale zaehlen), Doku-Strings stoeren nicht, weil MUSTER einen Aufruf verlangt."""
    out = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.COMMENT: continue
            out.append(tok.string if tok.type != tokenize.NL and tok.type != tokenize.NEWLINE else "\n")
    except (tokenize.TokenError, IndentationError, SyntaxError): return src
    return " ".join(out)


def funde(dateien):
    R = []
    for p in dateien:
        try: src = open(p, encoding="utf-8", errors="replace").read()
        except OSError: continue
        if "mtime" not in src and "stat(" not in src: continue
        for z in ohne_kommentare(src).split("\n"):
            if code_mtime_aufrufe(z) and "frische_schluessel" not in z: R.append(f"{os.path.relpath(p, ROOT)}: {z.strip()[:140]}")
    return R


# (A) Quelltext ueber alle Werkzeuge + Generatoren
dateien = [p for p in glob.glob(os.path.join(T, "*.py")) if not os.path.basename(p).startswith("test_")] + glob.glob(os.path.join(ROOT, "modelle", "*_gen.py"))
fu = funde(dateien)
pruef(not fu, f"(A) {len(dateien)} Werkzeuge/Generatoren ohne Frische per Code-mtime" + (f" - {len(fu)} Funde: " + " | ".join(fu[:6]) if fu else ""))
# Gegenprobe des Detektors: er muss die alte Form finden und eine Daten-mtime (Relief gegen Relief) unangetastet lassen
alt = 'if os.path.getmtime(f_out) >= max(os.path.getmtime(f_in), os.path.getmtime(__file__)): pass\n'
daten = 'if os.path.getmtime(f_out) >= os.path.getmtime(f_in): pass\n'
tool = 'ref = os.path.getmtime(os.path.join(root, "tools", "baukasten_gen.py"))\n'
with tempfile.TemporaryDirectory() as td:
    for n, s in (("alt.py", alt), ("daten.py", daten), ("tool.py", tool)): open(os.path.join(td, n), "w").write(s)
    g = funde([os.path.join(td, n) for n in ("alt.py", "daten.py", "tool.py")])
    pruef(len(g) == 2 and any("alt.py" in x for x in g) and any("tool.py" in x for x in g) and not any("daten.py" in x for x in g),
          f"(A') Detektor findet __file__-mtime und tools/*.py-mtime, laesst Daten-mtime in Ruhe ({len(g)} Funde)")

# (B) Laufzeit: zwei Kopien des Moduls mit verschiedener Code-mtime (alter Haupt-Checkout / frischer Worktree)
ZAEHL = []
def attrappe(Z, ffn, **kw):
    ZAEHL.append(sorted(kw)); return np.asarray(Z["rel"], float) + 1.0, dict(relief_steine=7, relief_rille_mm=[0.8, 0.4], lab=np.zeros(np.asarray(Z["rel"]).shape, np.int32))


def lade(kopie_dir, name):
    for n in ("quader_raster.py", "stufen_cache.py", "code_stand.py"):
        shutil.copy(os.path.join(T, n), os.path.join(kopie_dir, n))
    for n in glob.glob(os.path.join(T, "*.py")):                         # tools-Importe fuer code_stand (Inhalt) - gleiche Dateien in beiden Kopien
        b = os.path.basename(n)
        if not os.path.exists(os.path.join(kopie_dir, b)) and not b.startswith("test_"): os.symlink(n, os.path.join(kopie_dir, b))
    sys.path.insert(0, kopie_dir)
    for m in ("stufen_cache", "code_stand"): sys.modules.pop(m, None)
    spec = importlib.util.spec_from_file_location(name, os.path.join(kopie_dir, "quader_raster.py")); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
    sys.path.remove(kopie_dir); M.quader_auf_relief = attrappe; return M


with tempfile.TemporaryDirectory() as td:
    alt_d, neu_d, ffn = (os.path.join(td, x) for x in ("haupt_alt", "worktree_neu", "fein"))
    for d in (alt_d, neu_d, ffn, os.path.join(ffn, "ortho_f01_einzeln")): os.makedirs(d)
    json.dump(dict(fassaden=[dict(id="f01")]), open(os.path.join(ffn, "fassaden.json"), "w"))
    open(os.path.join(ffn, "ortho_f01_einzeln", "a.png"), "wb").write(b"x")
    for q_ in (os.path.join(ffn, "fassaden.json"), os.path.join(ffn, "ortho_f01_einzeln", "a.png")): os.utime(q_, (1.5e9, 1.5e9))     # Wandbild des Stands (alt)
    MA = lade(alt_d, "qr_alt"); MN = lade(neu_d, "qr_neu")
    os.utime(os.path.join(alt_d, "quader_raster.py"), (978300000, 978300000))     # Code-Datei 2001 = alter Checkout
    def stand_kopie(tag):
        """Relief + ALTER Zwischenstand _q.npz wie aus einem eingefrorenen Stand (copy2: mtime neuer als der alte Code, KEINE Frische-Marke)."""
        d = os.path.join(td, tag); os.makedirs(d); f = os.path.join(d, "w01_mono.npz")
        np.savez_compressed(f, rel=np.zeros((4, 5)), px=0.05); os.utime(f, (1.6e9, 1.6e9))
        np.savez_compressed(f[:-4] + "_q.npz", rel=np.full((4, 5), 9.0), quader_raster=json.dumps(dict(relief_steine=124))); os.utime(f[:-4] + "_q.npz", (1.7e9, 1.7e9))
        return f
    ent = {}
    for tag, M in (("alt", MA), ("neu", MN)):
        f = stand_kopie(tag); n0 = len(ZAEHL)
        p, info = M.quader_datei(f, ffn, boegen={"f01": [dict(u=1.0)]})
        ent[tag] = (len(ZAEHL) - n0, info.get("relief_steine"), float(np.load(p)["rel"][0, 0]))
    pruef(ent["alt"] == ent["neu"], f"(B1) Code-mtime 2001 und jetzt entscheiden gleich: {ent['alt']} / {ent['neu']} (frueher: alter Checkout nahm den Stand-Zwischenstand 124 Steine)")
    pruef(ent["neu"][0] == 1 and ent["neu"][1] == 7, f"(B2) kopierter Zwischenstand ohne Frische-Marke wird neu gerechnet (Aufrufe {ent['neu'][0]}, Steine {ent['neu'][1]})")
    f = os.path.join(td, "neu", "w01_mono.npz"); n0 = len(ZAEHL)
    p, info = MN.quader_datei(f, ffn, boegen={"f01": [dict(u=1.0)]})
    pruef(len(ZAEHL) == n0 and info.get("zwischenstand"), f"(B3) Gegenprobe: gleiche Eingaben + Parameter -> wiederverwendet (Aufrufe +{len(ZAEHL) - n0})")
    n0 = len(ZAEHL); MN.quader_datei(f, ffn, boegen={"f01": [dict(u=2.0)]})
    pruef(len(ZAEHL) == n0 + 1, f"(B4) anderer Parameter boegen -> neu gerechnet (Aufrufe +{len(ZAEHL) - n0}; frueher fehlte kw im Schluessel)")
    np.savez_compressed(f, rel=np.ones((4, 5)), px=0.05); os.utime(f, (1.6e9, 1.6e9))       # Inhalt neu, mtime ALT (wie copy2)
    n0 = len(ZAEHL); MN.quader_datei(f, ffn, boegen={"f01": [dict(u=2.0)]})
    pruef(len(ZAEHL) == n0 + 1, f"(B5) Relief-Inhalt geaendert bei alter mtime -> neu gerechnet (Aufrufe +{len(ZAEHL) - n0})")
    n0 = len(ZAEHL); MN.quader_datei(f, ffn, boegen={"f01": [dict(u=2.0)]}, frei=[(1.0, 2.0, np.float64(0.5))], nur_in=np.ones((4, 5), bool))
    MN.quader_datei(f, ffn, boegen={"f01": [dict(u=2.0)]}, frei=[(1.0, 2.0, np.float64(0.5))], nur_in=np.ones((4, 5), bool))
    pruef(len(ZAEHL) == n0 + 1, f"(B6) Felder/Numpy-Zahlen im Schluessel stabil: 2 gleiche Aufrufe -> 1 Rechnung ({len(ZAEHL) - n0})")

# (C) Quelltext-Beweis
src = open(os.path.join(T, "quader_raster.py"), encoding="utf-8").read()
m = re.search(r"\ndef quader_datei\(.*?(?=\ndef )", src, re.S)
koerper = "\n".join(z.split("#")[0] for z in (m.group(0) if m else "").splitlines())
pruef(m and "getmtime" not in koerper and "_frische(" in koerper, "(C) quader_datei ohne getmtime, mit Inhalts-Schluessel _frische")

print(f"{'GRUEN' if not F else 'ROT'}: {len(F)} Fehler")
sys.exit(1 if F else 0)
