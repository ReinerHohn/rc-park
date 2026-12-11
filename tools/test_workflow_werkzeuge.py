#!/usr/bin/env python3
"""Test gepaart_messen.py / vorab_check.py / bild_klein.py ohne GPU und ohne Finder-Lauf (Attrappen). Lehre 11.12.: Cache nur bei gleichem stl_sha1; kein Urteil -> 'unvergleichbar'; Platz-Tor."""
import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gepaart_messen as G, vorab_check as V, bild_klein as B
F = 0
def pruefe(name, ok):
    global F
    print(("  ok    " if ok else "  FEHLER ") + name); F += 0 if ok else 1
with tempfile.TemporaryDirectory() as t:
    stl = os.path.join(t, "a.stl"); open(stl, "wb").write(b"solid x\nendsolid x\n"); j = os.path.join(t, "abw.json")
    json.dump({"stl_sha1": G.sha12(stl)}, open(j, "w")); pruefe("Cache gilt bei gleichem stl_sha1", G.ergebnis_ok(j, stl))
    json.dump({"stl_sha1": "000000000000"}, open(j, "w")); pruefe("veraltete Finder-Ausgabe (anderes STL) gilt NICHT (Lehre 11.12.)", not G.ergebnis_ok(j, stl))
    pruefe("fehlende Datei gilt nicht", not G.ergebnis_ok(os.path.join(t, "nix.json"), stl))
    try:
        from PIL import Image
        Image.new("RGB", (3200, 800), (200, 10, 10)).save(os.path.join(t, "gross.png")); z = B.verkleinere(os.path.join(t, "gross.png"), os.path.join(t, "k"))
        im = Image.open(z); pruefe("bild_klein: 3200 -> 1600 px Breite, Original bleibt", im.width == 1600 and im.height == 400 and os.path.exists(os.path.join(t, "gross.png")))
        Image.new("RGB", (800, 200)).save(os.path.join(t, "klein.png")); pruefe("bild_klein: kleineres Bild nicht vergroessert", Image.open(B.verkleinere(os.path.join(t, "klein.png"), os.path.join(t, "k"))).width == 800)
    except ImportError: print("  UEBERSPRUNGEN (PIL fehlt): bild_klein")
z = G.zusammenfassung({"urteil": None, "text": "KEIN URTEIL", "flecken": [], "besser": [], "fotosatz": {}}); pruefe("kein Urteil -> unvergleichbar", z["urteil"] == "unvergleichbar")
z = G.zusammenfassung({"urteil": "schlechter", "text": "x", "flecken": [1, 2], "besser": [1], "foto": {"delta_summe_m": 0.065, "schlechter": 71, "besser": 45}})
pruefe("Zusammenfassung: schlechter, 2 Rueckschritt-Flecken, Zahlen uebernommen", z["urteil"] == "schlechter" and z["rueckschritt_flecken"] == 2 and z["fotos_schlechter"] == 71 and z["restwert_je_foto_m"] == 0.065)
c = G.finder_befehl("/r", "obj", "/x.stl", "/aus", "/daten", "/r/modelle/obj/bestand")
pruefe("Finder-Befehl: gleicher Fotosatz + Bezug + --kameras 0", "--kameras_wie" in c and "--bezug" in c and c[c.index("--kameras") + 1] == "0" and c[c.index("--aus") + 1] == "/aus")
pruefe("Platz-Tor: 2,3 GB -> nicht ok, 5,9 GB -> ok", not V.pruefe(2.3, 13.0, 4.0)[0] and V.pruefe(5.9, 13.0, 4.0)[0])
pruefe("Platz-Tor: Root unlesbar -> nicht ok (nie still)", not V.pruefe(None, None, 4.0)[0])
print("test_workflow_werkzeuge: " + ("alle bestanden" if not F else f"{F} FEHLER")); sys.exit(1 if F else 0)
