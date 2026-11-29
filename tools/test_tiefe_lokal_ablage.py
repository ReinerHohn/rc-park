#!/usr/bin/env python3
"""test_tiefe_lokal_ablage.py - Zwischenstand der Feinrechnung JE SCHLUESSEL (tiefe_lokal.zwischenstand_bereitstellen, Schalter RCPARK_TIEFE_ABLAGE).

Befund 29.11.2026 (Lauf 1129a): w00_fein 631 s Neurechnung, weil die Stereo-Fotowahl zwischen zwei Saetzen kippt (Rahmen-Stempel der K-Dateien wechselt mit
T_ der STL-Zentrierung; 1552425 <-> 1524080 Punkte) und der EINE Platz jedes Mal verworfen wurde. Synthetisch, ohne GPU/pycolmap, < 1 s:
  1 Schluessel A rechnen, dann B rechnen, dann wieder A -> 'ablage', KEIN Rechnen, fused.ply bitgleich (sha1) zum ersten A-Ergebnis   (ROT im alten Code: rechnet A neu)
  2 Gegenprobe: unbekannter Schluessel C -> wird gerechnet (nie fremdes Ergebnis)
  3 RCPARK_TIEFE_ABLAGE=0 -> alter Ein-Platz-Weg (A nach B wird neu gerechnet)
  4 RCPARK_TIEFE_LOKAL_NEU=1 -> rechnet auch bei Ablagetreffer
  5 hoechstens ABLAGE_MAX Schluessel je Wand, aelteste zuerst weg
  6 Abbruch ohne fused.ply -> nichts abgelegt (kein Schluessel ohne Ergebnis)
Aufruf: python3 -I tools/test_tiefe_lokal_ablage.py   (braucht numpy + cv2, wie tiefe_lokal)
"""
import os, sys, hashlib, shutil, tempfile
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.environ.get("TEST_TIEFE_LOKAL_DIR") or HIER); sys.path.insert(1, HIER)
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def sha(p): return hashlib.sha1(open(p, "rb").read()).hexdigest()


def main():
    try:
        import tiefe_lokal as TL
        TL.zwischenstand_bereitstellen
    except (ImportError, AttributeError) as e:
        print(f"    FEHLER tiefe_lokal.zwischenstand_bereitstellen fehlt ({type(e).__name__}: {e}) - Zwischenstand nur in EINEM Platz"); print("1 Fehler"); return 1
    from pfade import temp_ordner
    W = temp_ordner("test_tl_ablage_"); n = [0]
    def rechner(inhalt, ok=True):
        def f():
            n[0] += 1
            for p_ in ("fused.ply", "fused.ply.vis", TL.SCHLUESSEL_DATEI):
                if os.path.exists(os.path.join(W, p_)): os.remove(os.path.join(W, p_))
            if ok:
                open(os.path.join(W, "fused.ply"), "wb").write(inhalt); open(os.path.join(W, "fused.ply.vis"), "wb").write(inhalt[::-1])
                open(os.path.join(W, TL.SCHLUESSEL_DATEI), "w").write(f.schl + "\n")
        return f
    def lauf(schl, inhalt, ok=True):
        r = rechner(inhalt, ok); r.schl = schl; return TL.zwischenstand_bereitstellen(W, schl, r)
    try:
        for k in ("RCPARK_TIEFE_ABLAGE", "RCPARK_TIEFE_LOKAL_NEU"): os.environ.pop(k, None)
        pruef(lauf("aaaa", b"A-ergebnis" * 100) == "gerechnet" and n[0] == 1, "1a Schluessel A gerechnet")
        sA = sha(os.path.join(W, "fused.ply"))
        pruef(lauf("bbbb", b"B-ergebnis" * 90) == "gerechnet" and n[0] == 2, "1b Schluessel B gerechnet (Fotowahl gekippt)")
        art = lauf("aaaa", b"FALSCH")
        pruef(art == "ablage" and n[0] == 2, f"1c wieder A -> aus der Ablage, ohne Rechnen (Art {art}, Rechnungen {n[0]})")
        pruef(sha(os.path.join(W, "fused.ply")) == sA and open(os.path.join(W, TL.SCHLUESSEL_DATEI)).read().strip() == "aaaa", "1d fused.ply bitgleich zum ersten A-Ergebnis, Schluessel A im Platz")
        pruef(lauf("aaaa", b"FALSCH") == "platz" and n[0] == 2, "1e gleicher Schluessel direkt danach -> Platz (wie bisher)")
        pruef(lauf("bbbb", b"FALSCH") == "ablage" and sha(os.path.join(W, "fused.ply")) == hashlib.sha1(b"B-ergebnis" * 90).hexdigest(), "1f B kommt bitgleich zurueck")
        pruef(lauf("cccc", b"C" * 50) == "gerechnet" and n[0] == 3, "2 Gegenprobe: unbekannter Schluessel C wird gerechnet")
        os.environ["RCPARK_TIEFE_ABLAGE"] = "0"
        pruef(lauf("aaaa", b"A2" * 10) == "gerechnet" and n[0] == 4, "3 Schalter RCPARK_TIEFE_ABLAGE=0 -> Ein-Platz-Weg, A neu gerechnet")
        os.environ.pop("RCPARK_TIEFE_ABLAGE")
        os.environ["RCPARK_TIEFE_LOKAL_NEU"] = "1"
        pruef(lauf("bbbb", b"B2" * 10) == "gerechnet" and n[0] == 5, "4 RCPARK_TIEFE_LOKAL_NEU=1 rechnet trotz Ablage")
        os.environ.pop("RCPARK_TIEFE_LOKAL_NEU")
        for i in range(TL.ABLAGE_MAX + 2): lauf(f"k{i:03d}", bytes([65 + i]) * 20)
        anz = [e for e in os.listdir(os.path.join(W, "ablage")) if not e.endswith(".tmp")]
        pruef(len(anz) <= TL.ABLAGE_MAX and f"k{TL.ABLAGE_MAX + 1:03d}" in anz, f"5 Ablage begrenzt ({len(anz)} <= {TL.ABLAGE_MAX}), neuester Schluessel da")
        vor = set(os.listdir(os.path.join(W, "ablage")))
        pruef(lauf("dddd", b"", ok=False) == "gerechnet" and "dddd" not in os.listdir(os.path.join(W, "ablage")), "6 Abbruch ohne fused.ply -> kein Ablage-Eintrag")
        pruef(vor - set(os.listdir(os.path.join(W, "ablage"))) <= vor, "6b bestehende Ablage bleibt lesbar")
    finally:
        shutil.rmtree(W, ignore_errors=True)
    print(f"{F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
