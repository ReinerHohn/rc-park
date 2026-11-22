#!/usr/bin/env python3
"""test_video_bruecke.py - synthetische Tests (Sekunden, ohne Netz/GPU) fuer tools/video_bruecke.py (Durchfahrt-Abschnitte, Bilddichte aus dem Fluss, Suchanfragen,
Kandidatenwahl, Referenz je Seiten-Teil) und die Brueckenregel in tools/seiten_erkennen.py. Ausgabe '    ok ...' je Test, rc 1 bei Fehler."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_bruecke as V
import seiten_erkennen as SE

F = 0


def pruef(name, bed, info=""):
    global F
    if bed: print(f"    ok  {name}")
    else: F += 1; print(f"    FEHLER {name} {info}")


def raster(spuren, bis=120.0, schritt=2.0):
    """spuren = [(t0, t1, {teil: inlier})] -> Rasterliste."""
    out = []; t = 0.0
    while t <= bis:
        d = {}
        for a, b, tr in spuren:
            if a <= t <= b: d.update(tr)
        out.append(dict(t=t, treffer=d)); t += schritt
    return out


def hell(dips=(), schnitte=(), schwarz=(), bis=120.0):
    out = []; t = 0.0
    while t <= bis:
        h = 120.0
        if any(a <= t <= b for a, b in dips): h = 40.0
        if any(a <= t <= b for a, b in schwarz): h = 3.0
        out.append((t, h, int(any(abs(t - s) < 0.25 for s in schnitte)))); t += 0.5
    return out


# 1. zwei Seiten nacheinander (Teil 0 bis 30 s, Teil 1 ab 40 s) -> ein Abschnitt um den Uebergang mit beiden Teilen
d = V.durchfahrten(raster([(10, 30, {"0": 200, "1": 20}), (40, 60, {"1": 250, "0": 15})]), hell(), 40)
pruef("zwei_seiten: ein Abschnitt, Teile 0+1, Uebergang 35 s", len(d) == 1 and d[0]["art"] == "zwei_seiten" and d[0]["teile"] == ["0", "1"] and abs(d[0]["uebergang"] - 35) < 0.1, d)
pruef("zwei_seiten: Abschnitt umfasst Ende A und Anfang B", d and d[0]["t0"] <= 28 and d[0]["t1"] >= 42 and d[0]["t1"] - d[0]["t0"] <= 2 * 30 + 15, d)
# 2. Luecke zu gross -> nichts
d = V.durchfahrten(raster([(10, 20, {"0": 200}), (70, 90, {"1": 200})]), hell(), 40, max_luecke=30)
pruef("zwei_seiten: Luecke 50 s > 30 s -> keine Durchfahrt", d == [], d)
# 3. Teile gleich stark (gemischt, kein dominanter Teil) -> keine zwei_seiten
d = V.durchfahrten(raster([(10, 60, {"0": 150, "1": 140})]), hell(), 40)
pruef("gemischte Bilder (kein Teil dominant) -> keine Durchfahrt", d == [], d)
# 4. Einzeltreffer (Rauschen) zaehlt nicht
d = V.durchfahrten(raster([(10, 30, {"0": 200}), (36, 36, {"1": 300})]), hell(), 40)
pruef("Einzeltreffer auf Teil 1 -> keine zwei_seiten", d == [], d)
# 5. Bogen: Anfahrt (Teil 0, 10-30 s) -> dunkel 34-36 s -> Abschnitt symmetrisch um den Bogen
d = V.durchfahrten(raster([(10, 30, {"0": 200})]), hell(dips=[(34, 36)]), 40)
pruef("bogen: Anfahrt -> Bogen -> Ausfahrt", len(d) == 1 and d[0]["art"] == "bogen" and d[0]["bogen"][0] == 34.0 and d[0]["t1"] >= 36 + 20 and d[0]["t0"] <= 12, d)
# 6. Bildschnitt zwischen Treffern und Dunkelheit -> kein Bogen; schwarze Blende -> kein Bogen; Tunnel (zu lang) -> kein Bogen
pruef("bogen: Schnitt dazwischen -> nichts", V.durchfahrten(raster([(10, 30, {"0": 200})]), hell(dips=[(34, 36)], schnitte=[32]), 40) == [])
pruef("bogen: schwarze Blende/Titelkarte -> nichts", V.durchfahrten(raster([(10, 30, {"0": 200})]), hell(schwarz=[(34, 36)]), 40) == [])
pruef("bogen: 20 s dunkel (Tunnel) -> nichts", V.durchfahrten(raster([(10, 30, {"0": 200})]), hell(dips=[(34, 54)]), 40) == [])
# 7. zu langer Abschnitt wird um den Uebergang gekuerzt
d = V.durchfahrten(raster([(0, 100, {"0": 200}), (110, 300, {"1": 200})], bis=300), hell(bis=300), 40, nach_max=200, max_abschnitt=60)
pruef("Abschnitt <= max_abschnitt, Uebergang drin", len(d) == 1 and d[0]["t1"] - d[0]["t0"] <= 60.01 and d[0]["t0"] < 105 < d[0]["t1"] and d[0].get("gekuerzt"), d)
# 8. Schnitte im Abschnitt werden gezaehlt (Einstellungen statt lueckenloser Folge)
d = V.durchfahrten(raster([(10, 30, {"0": 200}), (40, 60, {"1": 250})]), hell(schnitte=[36]), 40)
pruef("Schnitte im Abschnitt gezaehlt", d and d[0]["schnitte"] == 1, d)
# 9. Bilddichte aus dem Fluss: 10 px/Bild, Breite 320, Ueberlappung 0,7 -> Weg zwischen gewaehlten Bildern <= 96 px, aber nicht jedes Bild
fl = [0.0] + [10.0] * 199; sch = [100.0] * 200
w, u = V.bilder_waehlen(fl, sch, 320, 0.7)
wege = [sum(fl[a + 1:b + 1]) for a, b in zip(w, w[1:])]
pruef("Dichte: Nachbarn ueberlappen >= 70 %", max(wege) <= 96 + 1e-6, wege[:5])
pruef("Dichte: nicht jedes Bild (Abstand >= 5)", min(wege[:-1]) >= 48 and 15 <= len(w) <= 45, (len(w), wege[:5]))
# 10. schnelle Fahrt doppelt so dicht wie langsame (nicht fest verdrahtet)
w2, _ = V.bilder_waehlen([0.0] + [20.0] * 199, sch, 320, 0.7)
pruef("Dichte folgt der Geschwindigkeit", 1.7 <= len(w2) / len(w) <= 2.3, (len(w), len(w2)))
# 11. Stillstand -> erstes + letztes Bild
w3, _ = V.bilder_waehlen([0.0] * 100, [100.0] * 100, 320, 0.7)
pruef("Stillstand -> 2 Bilder", w3 == [0, 99], w3)
# 12. Schaerfe: im Fenster das schaerfste; unscharfes nur, wenn nichts anderes da
sch2 = [100.0] * 200; sch2[8] = 5000.0
w4, _ = V.bilder_waehlen(fl, sch2, 320, 0.7)
pruef("Schaerfstes Bild im Fenster gewaehlt", 8 in w4, w4[:4])
sch3 = [100.0] * 200
for i in range(1, 12): sch3[i] = 1.0
w5, u5 = V.bilder_waehlen(fl, sch3, 320, 0.7)
pruef("unscharfes Fenster: trotzdem ein Bild, als unscharf markiert", w5[1] <= 9 and w5[1] in u5, (w5[:3], u5))
# 13. Suchanfragen generisch aus name/ort
q = V.anfragen("Schwabentor (Freiburg)", "Freiburg im Breisgau, Altstadt")
pruef("Anfragen aus name/ort", "Schwabentor Durchfahrt" in q and "Freiburg im Breisgau Straßenbahn Führerstandsmitfahrt" in q and not any("(" in x or "Altstadt," in x for x in q), q)
pruef("ohne Namen keine Namensvorlagen", all("{" not in x for x in V.anfragen("", "Basel")) and V.anfragen("", "Basel") and not any(x.startswith(" ") for x in V.anfragen("", "Basel")))
# 14. Kandidaten: Fuehrerstandsfahrten nicht hinter Namens-Clips verdraengt; zu lange raus
K = [dict(id=f"n{i}", dauer=30, titel=f"Schwabentor drone {i}", rang=0, platz=i) for i in range(20)] + [dict(id="cab", dauer=1800, titel="Führerstandsmitfahrt Linie 1", rang=3, platz=0),
     dict(id="lang", dauer=9000, titel="Schwabentor 3h", rang=0, platz=0)]
k = [c["id"] for c in V.kandidaten_ordnen(K, "Schwabentor", 8, 2400)]
pruef("Kandidaten: Fuehrerstand dabei, ueberlang raus, Namens-Clips <= Haelfte", "cab" in k and "lang" not in k and sum(x.startswith("n") for x in k) <= 7 and len(k) == 8, k)
# 15. Referenz je Teil aus seiten_modelle.json: nur Nicht-Videobilder, nur Teile >= min_bilder
with tempfile.TemporaryDirectory() as td:
    fo = os.path.join(td, "fotos"); os.makedirs(fo)
    for n in ["eigen__a.jpg", "eigen__b.jpg", "video_frames_X__vf_001.jpg", "eigen__c.jpg"]: open(os.path.join(fo, n), "w").write("x")
    open(os.path.join(td, "t0.txt"), "w").write("eigen__a.jpg\nvideo_frames_X__vf_001.jpg\nfehlt.jpg\n"); open(os.path.join(td, "t1.txt"), "w").write("eigen__b.jpg\neigen__c.jpg\n")
    json.dump(dict(teile=[dict(teil=0, bilder=40, liste=os.path.join(td, "t0.txt")), dict(teil=1, bilder=35, liste=os.path.join(td, "t1.txt")), dict(teil=2, bilder=5)]), open(os.path.join(td, "sm.json"), "w"))
    r = V.referenz_teile(os.path.join(td, "sm.json"), fo, 30)
    pruef("Referenz je Teil: Videobild/fehlende raus, beide Teile", sorted(r) == [0, 1] and [os.path.basename(x) for x in r[0]] == ["eigen__a.jpg"] and len(r[1]) == 2, r)
# 16. seiten_erkennen: Brueckengruppe behaelt ihre unklaren Verbindungen, 'verwechselt' bleibt weg, Nicht-Brueckengruppen unveraendert
G = {0: ["eigen__n1.jpg"] * 5, 1: ["eigen__s1.jpg"] * 5, 2: [f"video_bruecke_bruecke_X_00010__vf_{i:04d}.jpg" for i in range(8)] + ["eigen__z.jpg"], 3: ["video_frames_Y__vf_0001.jpg"] * 4}
bru = SE.bruecke_gruppen(G)
pruef("Brueckengruppe erkannt (nur Gruppe 2)", bru == {2}, bru)
verb = [dict(a=0, b=2, urteil="unklar", paare=40), dict(a=1, b=2, urteil="unklar", paare=25), dict(a=0, b=1, urteil="verwechselt", paare=90), dict(a=0, b=3, urteil="unklar", paare=30), dict(a=1, b=2, urteil="verwechselt", paare=1)]
beh = SE.bruecke_behalten(verb, bru)
pruef("Bruecke behaelt 0-2 und 1-2, nicht 0-1 (verwechselt) und nicht 0-3", beh == {(0, 2), (1, 2)}, beh)
# 17. Modell/Rendering auf einfarbigem Grund (wyzOTzUZXyU, 22.11.): Treffer auf beide Teile, aber kein Ortsvideo -> keine Durchfahrt
import numpy as np
r = raster([(10, 30, {"0": 200}), (40, 60, {"1": 250})])
for x in r: x["flach"] = 0.7
pruef("einfarbiger Grund (flach 0,7) -> keine Durchfahrt", V.durchfahrten(r, hell(), 40) == [])
for x in r: x["flach"] = 0.1
pruef("Ortsvideo (flach 0,1) -> Durchfahrt bleibt", len(V.durchfahrten(r, hell(), 40)) == 1)
weiss = np.full((360, 640), 250, np.uint8); weiss[100:260, 280:360] = np.random.default_rng(0).integers(0, 255, (160, 80))
strasse = np.random.default_rng(1).integers(0, 255, (360, 640)).astype(np.uint8)
pruef("flach_anteil: Modell auf Weiss hoch, Strassenbild niedrig", V.flach_anteil(weiss) > 0.8 and V.flach_anteil(strasse) < 0.05, (V.flach_anteil(weiss), V.flach_anteil(strasse)))
# 18. Grob -> fein: nur um Treffer, Abstand 1 s, ohne doppelte Zeiten
g = [dict(t=float(t), treffer=({"0": 30} if t == 50 else {})) for t in range(0, 100, 5)]
fz = V.feinzeiten(g, 40, 1.0)
pruef("feinzeiten: 45..55 s ohne 45/50/55", fz == [46.0, 47.0, 48.0, 49.0, 51.0, 52.0, 53.0, 54.0], fz)
pruef("feinzeiten: keine Treffer -> nichts", V.feinzeiten([dict(t=float(t), treffer={}) for t in range(0, 50, 5)], 40) == [])
# 19. Kandidaten: von mehreren Anfragen gefunden -> vor Einzelfund
K = [dict(id="einzel", dauer=300, titel="x", rang=0, platz=0), dict(id="mehrfach", dauer=1875, titel="Linie 1", rang=3, platz=3, n_anfragen=4)]
pruef("Kandidaten: Mehrfachfund zuerst", [c["id"] for c in V.kandidaten_ordnen(K, "Schwabentor", 1, 6000)] == ["mehrfach"])
# 20. kaputter Download (Datei ohne Videokopf) wird erkannt - video_frames UND video_bruecke (schwabentor-1122: hBlkpdGf6LY still verloren)
import video_frames as VF
with tempfile.TemporaryDirectory() as td:
    kaputt = os.path.join(td, "video.mp4"); open(kaputt, "wb").write(os.urandom(20000))
    pruef("kaputtes video.mp4 erkannt (video_frames, video_bruecke)", VF.video_lesbar(kaputt)[0] is False and V.video_ok(kaputt)[0] is False)
# 21. Fuehrerstand: nur EINE Seite, Inlier wachsen bis zum Bogen und reissen ab, kein dunkler Bogen -> 'anfahrt'; abnehmend (Wegfahren) -> nichts
hell_ = [(t / 2, 130.0, 0) for t in range(0, 400)]
auf = [dict(t=float(t), treffer=({"1": 40 + 6 * (t - 100)} if 100 <= t <= 130 else {})) for t in range(0, 200)]
D = V.durchfahrten(auf, hell_, 40)
pruef("anfahrt: Teil 1, Abschnitt 98..160", len(D) == 1 and D[0]["art"] == "anfahrt" and D[0]["teile"] == ["1"] and D[0]["t0"] == 98 and D[0]["t1"] == 160, D)
ab = [dict(t=float(t), treffer=({"1": 220 - 6 * (t - 100)} if 100 <= t <= 130 else {})) for t in range(0, 200)]
pruef("anfahrt: abnehmende Inlier -> keine", V.durchfahrten(ab, hell_, 40) == [])
# 22. Fluss unterschaetzt (dunkler Bogen, Umdrehen): max_schritt begrenzt die Luecke trotzdem
w, _ = V.bilder_waehlen([0.0] * 100, [100.0] * 100, 320, max_schritt=30)
pruef("max_schritt: Luecken <= 30 Bilder", max(np.diff(w)) <= 30 and w[-1] == 99, w)
# 23. Bot-Sperre der Quelle ist kein 'kein Treffer' (22.11. ab 19:10 jeder Abruf gesperrt)
pruef("gesperrt: Bot-Pruefung erkannt", V.gesperrt("ERROR: [youtube] ppoP-G31RcE: Sign in to confirm you’re not a bot. This helps protect our community."))
pruef("gesperrt: HTTP 429 erkannt", V.gesperrt("ERROR: unable to download video data: HTTP Error 429: Too Many Requests"))
pruef("gesperrt: fehlendes Video ist keine Sperre", not V.gesperrt("ERROR: [youtube] abc: Video unavailable. This video has been removed by the uploader"))
print(f"test_video_bruecke: {'alle Tests bestanden' if F == 0 else f'{F} FEHLER'}")
sys.exit(1 if F else 0)
