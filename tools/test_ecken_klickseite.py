"""Test Klickseite Ecken (14.12.2026, synthetisch, ohne Fotos aus dem Archiv, < 10 s, CPU; braucht cv2/numpy -> tools/py).
K1 Kandidatenprojektion stimmt mit dem Kameramodell (cv2.projectPoints, k1-Verzeichnung, unabhaengig gerechnet).
K2 naechster Kandidat zum Klick; ferner Klick (> SCHWELLE_PX) -> kein Kandidat; Mehrdeutigkeit -> unklar.
K3 Zwei-Klick: zweites Foto = groesste Auseinanderlage der zwei Projektionen relativ zur Bilddiagonale; Paarwahl waehlt den richtigen Kandidaten.
K4 Seite bauen: HTML mit eingebetteten JPG (< 600 px, < 2 MB), Kandidaten, Fotopruefsumme; Ausschnitt-Abbildung Originalpixel <-> Ausschnitt.
K5 Export-JSON-Format (pruefen) und Rueck-Werkzeug ecken_wahl_lesen: gueltig -> Ecken-Datei gewaehlt=true; kaputt -> rc 2.
K6 Kandidatendatei (Peilungsformat n_*.json und Listenformat) lesen: Reihenfolge Hauptpunkt, Alternativen.
Verwandt: tools/ecken_klickseite.py, tools/ecken_wahl_lesen.py, tools/ecken_peilung.py"""
import sys, os, json, math, tempfile, shutil, hashlib
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ecken_klickseite as KS
import ecken_wahl_lesen as WL

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

def kamera(C, ziel, f=1500.0, W=2000, H=1500, k1=-0.05):
    z = np.array(ziel, float) - C; z /= np.linalg.norm(z); x = np.cross([0, 0, 1.0], z); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2, k1=k1, bild=[W, H])

X0 = np.array([0.0, 0.0, 10.0])
KAND = np.array([[0, 0, 10.0], [0.4, 0.4, 10.0], [-0.4, 0, 10.4], [0.3, -0.5, 9.7]])
Cs = [np.array(c, float) for c in ([20, 0, 10], [14, 14, 10], [0, 20, 11], [-12, 12, 10])]
Ks = [kamera(C, X0) for C in Cs]

# K1
for K in Ks[:2]:
    uv = KS.projiziere(K, KAND)
    R = cv2.Rodrigues(np.array(K["rvec"]))[0]; p = KAND @ R.T + np.array(K["t"])
    x, y = p[:, 0] / p[:, 2], p[:, 1] / p[:, 2]; r2 = x * x + y * y
    ref = np.stack([K["f_px"] * x * (1 + K["k1"] * r2) + K["cx"], K["f_px"] * y * (1 + K["k1"] * r2) + K["cy"]], 1)
    cvp, _ = cv2.projectPoints(KAND, np.array(K["rvec"]), np.array(K["t"]), np.array([[K["f_px"], 0, K["cx"]], [0, K["f_px"], K["cy"]], [0, 0, 1.0]]), np.array([K["k1"], 0, 0, 0.0]))
    pruefe(np.abs(uv - ref).max() < 1e-6, f"K1 Projektion = Formel k1 (max {np.abs(uv - ref).max():.2e})")
    pruefe(np.abs(uv - cvp[:, 0]).max() < 1e-3, f"K1 Projektion = cv2.projectPoints (max {np.abs(uv - cvp[:, 0]).max():.2e} px)")
UV = np.array([KS.projiziere(K, KAND) for K in Ks])            # (Fotos, Kandidaten, 2)
pruefe(np.abs(UV[0][1] - UV[0][0]).max() > 5, "K1 Kandidaten liegen im Bild getrennt")

# K2
i, ab = KS.naechster(UV[0][2] + [3, -2], UV[0]); pruefe(i == 2 and ab[2] < 4, f"K2 naechster Kandidat zum Klick = 2 (Abstand {ab[2]:.1f})")
i, ab = KS.naechster(UV[0][1] + [400, 400], UV[0]); pruefe(i is None, "K2 ferner Klick -> kein Kandidat")
i, ab = KS.naechster(np.array([100.0, 100 + KS.SCHWELLE_PX - 1]), np.array([[100.0, 100], [400, 400]])); pruefe(i is not None, "K2 Klick knapp innerhalb der Schwelle waehlt")
i, ab = KS.naechster(np.array([100.0, 100 + KS.SCHWELLE_PX + 1]), np.array([[100.0, 100], [400, 400]])); pruefe(i is None, "K2 Klick knapp ausserhalb der Schwelle waehlt nicht")
mid = (UV[0][0] + UV[0][1]) / 2; i, ab = KS.naechster(mid, UV[0]); pruefe(KS.ist_unklar(ab), "K2 Klick genau zwischen zwei Kandidaten = unklar")
i, ab = KS.naechster(UV[0][0] + [2, 2], UV[0]); pruefe(not KS.ist_unklar(ab), "K2 Klick dicht an einem Kandidaten = klar")

# K3
diag = [math.hypot(2000, 1500)] * 4
j = KS.zweites_foto(UV, diag, 0, 0, 1)
tr = [np.linalg.norm(UV[f][0] - UV[f][1]) / diag[f] if f != 0 else -1 for f in range(4)]
pruefe(j == int(np.argmax(tr)) and j != 0, f"K3 zweites Foto = groesste relative Trennung ({j}, Trennung {tr[j]*100:.2f} %)")
w = KS.paarwahl(UV, diag, [(0, UV[0][1] + [4, 1]), (j, UV[j][1] + [-3, 2])])
pruefe(w == 1, f"K3 Paarwahl waehlt Kandidat 1 (0-basiert), ist {w}")
# Paarwahl entscheidet das, was der Einzelklick nicht trennt: erster Klick genau in der Mitte, zweiter am Kandidaten 0
w = KS.paarwahl(UV, diag, [(0, (UV[0][0] + UV[0][1]) / 2), (j, UV[j][0] + [1, 1])])
pruefe(w == 0, f"K3 Zweiklick loest die Mehrdeutigkeit (Kandidat 0), ist {w}")

# K4
import pfade; tmp = pfade.temp_ordner("klick_test_")
try:
    fotos = []
    for n, K in enumerate(Ks):
        pfad = os.path.join(tmp, f"foto{n}.jpg"); rng = np.random.RandomState(n)
        cv2.imwrite(pfad, (rng.rand(1500, 2000, 3) * 255).astype(np.uint8)); fotos.append(dict(name=f"foto{n}", K=K, pfad=pfad, kamera_sha256=f"k{n}" * 16))
    ecke = dict(name="T", beschreibung=dict(kurz="Testecke", satz="Testecke: nur im Test"), kandidaten=[dict(punkt=p.tolist(), stimmen=s) for p, s in zip(KAND, (17, 14, 10, 9))], fotos=fotos)
    seite = os.path.join(tmp, "seite.html")
    info = KS.seite_bauen([ecke], seite, kamera_bezug="synthetisch")
    gr = os.path.getsize(seite); html = open(seite, encoding="utf-8").read()
    pruefe(gr < 2_000_000, f"K4 Seite {gr/1024:.0f} kB < 2 MB")
    D = info["daten"]; E = D["ecken"][0]
    pruefe(len(E["fotos"]) == 4 and all(max(f["w_aus"], f["h_aus"]) < 600 for f in E["fotos"]), "K4 4 Ausschnitte, je < 600 px")
    pruefe(all(len(f["uv"]) == 4 for f in E["fotos"]) and np.allclose(E["fotos"][1]["uv"], UV[1], atol=1e-6), "K4 uv je Foto = Projektion (Originalpixel)")
    pruefe(E["fotos"][0]["foto_sha256"] == hashlib.sha256(open(fotos[0]["pfad"], "rb").read()).hexdigest(), "K4 Foto-Pruefsumme eingetragen")
    pruefe(html.count("data:image/jpeg;base64,") + html.count('"b64"') >= 4 and "<html" in html and 'lang="de"' in html, "K4 HTML deutsch mit eingebetteten Bildern")
    f = E["fotos"][0]; u = f["x0"] + 0.5 * f["w"]; pruefe(abs(KS.orig_aus_ausschnitt(f, *KS.ausschnitt_aus_orig(f, u, f["y0"] + 7))[0] - u) < 1e-6, "K4 Abbildung Original <-> Ausschnitt umkehrbar")
    # K5
    exp = dict(format=KS.EXPORT_FORMAT, kamera_bezug="synthetisch", seite_id=info["seite_id"], wahlen=[dict(
        ecke="T", kandidat=2, punkt_m=KAND[1].tolist(), verfahren="einzelklick", zeit="2026-12-14T10:00:00.000Z",
        klicks=[dict(foto="foto0", pixel_orig=[UV[0][1][0], UV[0][1][1]], foto_sha256="a" * 64, kamera_sha256="b" * 64, abstand_px=1.5)])], keine_wahl=[])
    ep = os.path.join(tmp, "export.json"); json.dump(exp, open(ep, "w"))
    aus = os.path.join(tmp, "ecken.json"); rc = WL.main([ep, "--aus", aus]); J = json.load(open(aus))
    pruefe(rc == 0 and J["ecken"]["T"]["gewaehlt"] is True and J["ecken"]["T"]["punkt"] == KAND[1].tolist() and J["ecken"]["T"]["kandidat"] == 2, "K5 Rueck-Werkzeug schreibt Ecke T gewaehlt=true mit 3D-Punkt")
    bad = dict(exp); bad["wahlen"] = [dict(exp["wahlen"][0], punkt_m=[1, "x", 3])]; json.dump(bad, open(ep, "w"))
    pruefe(WL.main([ep, "--aus", aus + "2"]) == 2 and not os.path.exists(aus + "2"), "K5 kaputter Export (Punkt) -> rc 2, keine Ausgabe")
    bad = dict(exp, format="irgendwas"); json.dump(bad, open(ep, "w")); pruefe(WL.main([ep, "--aus", aus + "3"]) == 2, "K5 falsches Format -> rc 2")
    bad = dict(exp); bad["wahlen"] = [dict(exp["wahlen"][0], klicks=[])]; json.dump(bad, open(ep, "w")); pruefe(WL.main([ep, "--aus", aus + "4"]) == 2, "K5 Wahl ohne Klick -> rc 2")
    # K6
    peil = dict(punkt=[1, 2, 3], n_fotos=17, alternativen=[dict(n=14, punkt=[4, 5, 6]), dict(n=10, punkt=[7, 8, 9])], fotos=[dict(foto="a"), dict(foto="b")])
    pp = os.path.join(tmp, "n_X.json"); json.dump(peil, open(pp, "w"))
    c = KS.kandidaten_lesen(pp, "X")
    pruefe(list(c) == ["X"] and [k["punkt"] for k in c["X"]["kandidaten"]] == [[1, 2, 3], [4, 5, 6], [7, 8, 9]] and [k["stimmen"] for k in c["X"]["kandidaten"]] == [17, 14, 10], "K6 Peilungsformat: Hauptpunkt zuerst, dann Alternativen, Stimmen")
    lp = os.path.join(tmp, "l.json"); json.dump(dict(ecken={"A": dict(kandidaten=[dict(punkt=[0, 0, 1], stimmen=3), dict(punkt=[0, 1, 1], stimmen=2)])}), open(lp, "w"))
    pruefe(len(KS.kandidaten_lesen(lp)["A"]["kandidaten"]) == 2, "K6 Listenformat")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("FEHLER:", len(FEHLER)); sys.exit(1 if FEHLER else 0)
