"""Test freier Punkt der Klickseite (14.12.2026, Plan G1, Zweig freier-punkt-1214; synthetisch, CPU, < 10 s; braucht cv2/numpy -> tools/py).
Taste "Kein Kandidat passt - eigenen Punkt setzen": Nutzer tippt in >= 2 Fotos (verschiedene Posen), Strahlen-Triangulation mit den vorhandenen Kameras.
F1 bekannter Punkt, verrauschte Klicks (1,5 px) in 2/3/4 Fotos -> Punkt <= 0,08 m, Tor ok, Restfehler je Foto (Strahlabstand m, Reprojektion px/m) vorhanden.
F2 zu wenig Fotos (1 Foto; zwei Klicks im selben Foto) -> unklar, nie ein Punkt.
F3 paralleler/fast paralleler Strahl (< FREI_MIN_WINKEL_GRAD) -> unklar.
F4 widerspruechliche Klicks (ein Klick 300 px daneben) -> Reprojektion in m > METER_TOR -> unklar.
F5 Punkt hinter der Kamera -> unklar.
F6 Export freier_punkt: ecken_wahl_lesen nimmt ihn (kandidat None, verfahren freier_punkt), lehnt manipulierten Punkt/< 2 Fotos/ohne Kamera ab (rc 2).
F7 ecken_wahl_zusammen: freier Punkt gegen freien Punkt/Kandidat nahe = bestaetigt, weit = Konflikt (ValueError).
F8 Stufe (anschlussdach_ecken._wahl_ecke): Protokoll quelle klickwahl + verfahren freier_punkt; Kandidatenwahl ohne Feld verfahren (Stufendatei byte-identisch).
F9 Seite: Taste, Kameradaten, Tor-Schwelle in den Seitendaten; bisherige Tasten bleiben.
Verwandt: tools/ecken_klickseite.py, tools/ecken_wahl_lesen.py, tools/ecken_wahl_zusammen.py, tools/anschlussdach_ecken.py"""
import sys, os, json, math, tempfile, shutil
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pfade, ecken_klickseite as KS, ecken_wahl_lesen as WL, ecken_wahl_zusammen as WZ, anschlussdach_ecken as AE, tor_meter as TM

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

def kamera(C, ziel, f=1500.0, W=2000, H=1500, k1=-0.05):
    z = np.array(ziel, float) - C; z /= np.linalg.norm(z); x = np.cross([0, 0, 1.0], z); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2, k1=k1, bild=[W, H])

X0 = np.array([1.0, 2.0, 10.0])
Cs = [np.array(c, float) for c in ([20, 0, 10], [14, 14, 10], [0, 20, 11], [-12, 12, 10])]
Ks = [kamera(C, X0) for C in Cs]
rng = np.random.RandomState(1214)

# F1
for n in (2, 3, 4):
    pxs = [KS.projiziere(K, X0)[0] + rng.normal(0, 1.5, 2) for K in Ks[:n]]
    r = KS.triangulieren(Ks[:n], pxs)
    fehl = float(np.linalg.norm(np.array(r["punkt"]) - X0)) if r.get("punkt") else 9
    pruefe(r["ok"] and fehl <= 0.08, f"F1 {n} Fotos, Klickrauschen 1,5 px: ok, Punktfehler {fehl:.3f} m <= 0,08")
    pruefe(len(r["strahlabstand_m"]) == n and len(r["reproj_px"]) == n and len(r["reproj_m"]) == n and max(r["reproj_m"]) <= TM.METER_TOR, f"F1 {n} Fotos: Restfehler je Foto (Strahlabstand, px, m) <= METER_TOR")
r = KS.triangulieren(Ks, [KS.projiziere(K, X0)[0] for K in Ks])
pruefe(np.linalg.norm(np.array(r["punkt"]) - X0) < 1e-6 and max(r["reproj_px"]) < 1e-4, "F1 ohne Rauschen exakt (verzeichnete Pixel, k1)")

# F2
r = KS.triangulieren(Ks[:1], [KS.projiziere(Ks[0], X0)[0]]); pruefe(not r["ok"] and r["punkt"] is None and "Fotos" in r["grund"], f"F2 ein Foto -> unklar ({r['grund']})")
r = KS.triangulieren([Ks[0], Ks[0]], [KS.projiziere(Ks[0], X0)[0]] * 2); pruefe(not r["ok"] and r["punkt"] is None, "F2 zwei Klicks im selben Foto zaehlen nicht als zwei Fotos")
r = KS.triangulieren([], []); pruefe(not r["ok"] and r["punkt"] is None, "F2 kein Klick -> unklar")

# F3
Ka = kamera(np.array([20, 0, 10.0]), [0, 0, 10.0]); Kb = kamera(np.array([20, 3, 10.0]), [0, 3, 10.0])    # beide blicken nach -x, parallel
r = KS.triangulieren([Ka, Kb], [(1000.0, 750.0), (1000.0, 750.0)]); pruefe(not r["ok"] and "winkel" in r["grund"].lower(), f"F3 paralleler Strahl -> unklar ({r['grund']})")
Kc = kamera(np.array([20, 0, 10.0]), X0); Kd = kamera(np.array([20, 0.3, 10.0]), X0)
r = KS.triangulieren([Kc, Kd], [KS.projiziere(Kc, X0)[0], KS.projiziere(Kd, X0)[0]]); pruefe(not r["ok"] and "winkel" in r["grund"].lower(), f"F3 Strahlwinkel < {KS.FREI_MIN_WINKEL_GRAD} Grad -> unklar ({r['grund']})")

# F4
pxs = [KS.projiziere(K, X0)[0] for K in Ks[:3]]; pxs[1] = pxs[1] + [300, -250]
r = KS.triangulieren(Ks[:3], pxs); pruefe(not r["ok"] and r["punkt"] is not None and max(r["reproj_m"]) > TM.METER_TOR, f"F4 widerspruechlicher Klick: unklar, Reprojektion {max(r['reproj_m']):.2f} m > {TM.METER_TOR}")
pxs = [KS.projiziere(K, X0)[0] for K in Ks[:2]]; pxs[1] = pxs[1] + [300, -250]
r = KS.triangulieren(Ks[:2], pxs); pruefe(not r["ok"], "F4 zwei Fotos, schiefe Strahlen -> unklar")

# F5: zwei Kameras blicken voneinander weg, Strahlen schneiden sich nur hinter ihnen
Kw1 = kamera(np.array([5, 3, 10.0]), [10, 0, 10.0]); Kw2 = kamera(np.array([-5, 3.0, 10.0]), [-10, 0, 10.0])
r = KS.triangulieren([Kw1, Kw2], [(1000.0, 750.0), (1000.0, 750.0)]); pruefe(not r["ok"], f"F5 Punkt hinter der Kamera -> unklar ({r['grund']})")

# F6
tmp = pfade.temp_ordner("freipunkt_test_")
try:
    def export(klicks_n=3, mod=None):
        pxs = [KS.projiziere(K, X0)[0] + rng.normal(0, 1.0, 2) for K in Ks[:klicks_n]]; r = KS.triangulieren(Ks[:klicks_n], pxs)
        kl = [dict(foto=f"foto{i}", pixel_orig=[float(p[0]), float(p[1])], foto_sha256="a" * 64, kamera_sha256="b" * 64, kamera=Ks[i], strahlabstand_m=r["strahlabstand_m"][i], reproj_px=r["reproj_px"][i], reproj_m=r["reproj_m"][i]) for i, p in enumerate(pxs)]
        w = dict(ecke="T", kandidat=None, punkt_m=r["punkt"], verfahren="freier_punkt", zeit="2026-12-14T10:00:00.000Z", klicks=kl, winkel_grad=r["winkel_grad"])
        if mod: mod(w)
        return dict(format=KS.EXPORT_FORMAT, kamera_bezug="synthetisch", seite_id="x", wahlen=[w], keine_wahl=[], keine_wahl_gruende={}, verworfen_fotos=[])
    ep = os.path.join(tmp, "e.json"); aus = os.path.join(tmp, "a.json")
    d = export(); json.dump(d, open(ep, "w")); rc = WL.main([ep, "--aus", aus]); J = json.load(open(aus)) if os.path.exists(aus) else {}
    E = J.get("ecken", {}).get("T", {})
    pruefe(rc == 0 and E.get("gewaehlt") is True and E.get("kandidat") is None and E.get("verfahren") == "freier_punkt" and len(E.get("klicks", [])) == 3, "F6 gueltiger freier Punkt wird gelesen (kandidat None, verfahren freier_punkt, 3 Klicks)")
    for name, mod in (("Punkt manipuliert (0,5 m daneben)", lambda w: w.update(punkt_m=[w["punkt_m"][0] + 0.5, w["punkt_m"][1], w["punkt_m"][2]])),
                      ("ein Klick", lambda w: w.update(klicks=w["klicks"][:1])),
                      ("zwei Klicks gleiches Foto", lambda w: w["klicks"][1].update(foto=w["klicks"][0]["foto"])),
                      ("ohne Kamera im Klick", lambda w: w["klicks"][0].pop("kamera"))):
        d = export(mod=mod); json.dump(d, open(ep, "w")); a2 = aus + "x"
        if os.path.exists(a2): os.remove(a2)
        pruefe(WL.main([ep, "--aus", a2]) == 2 and not os.path.exists(a2), f"F6 {name} -> rc 2, nichts geschrieben")
    d = export(); d["wahlen"][0]["kandidat"] = 2; json.dump(d, open(ep, "w")); pruefe(WL.main([ep, "--aus", aus + "y"]) == 2, "F6 freier Punkt MIT Kandidatennummer -> rc 2 (widerspruechlich)")

    # F7
    def ein(punkt, kandidat=None, verf="freier_punkt"):
        kl = [dict(foto="f", pixel_orig=[1.0, 2.0], foto_sha256="a" * 64)] if kandidat is not None else [dict(foto=f"f{i}", pixel_orig=KS.projiziere(Ks[i], punkt)[0].tolist(), foto_sha256="a" * 64, kamera=Ks[i]) for i in (0, 1)]
        w = dict(ecke="T", kandidat=kandidat, punkt_m=list(punkt), verfahren=verf, zeit="z", klicks=kl)
        return dict(format=KS.EXPORT_FORMAT, seite_id="s", wahlen=[w], keine_wahl=[], keine_wahl_gruende={}, verworfen_fotos=[])
    p = X0.tolist(); nah = [p[0] + 0.1, p[1], p[2]]; weit = [p[0] + 2, p[1], p[2]]
    d_, m = WZ.zusammen([ein(p), ein(nah)]); pruefe("bestaetigt" in d_["ecken"]["T"], "F7 freier Punkt zweimal nahe -> bestaetigt")
    d_, m = WZ.zusammen([ein(p), ein(nah, 2, "einzelklick")]); pruefe("bestaetigt" in d_["ecken"]["T"], "F7 freier Punkt gegen nahen Kandidaten -> bestaetigt")
    for a_, b_ in ((ein(p), ein(weit)), (ein(p), ein(weit, 2, "einzelklick"))):
        try: WZ.zusammen([a_, b_]); pruefe(False, "F7 weit auseinander muss Konflikt sein")
        except ValueError: pruefe(True, "F7 freier Punkt weit weg -> Konflikt (ValueError, nicht still)")
    pruefe(WZ.zusammen([ein(p, 2, "einzelklick"), ein(p, 2, "einzelklick")])[0]["ecken"]["T"]["bestaetigt"]["abstand_m"] == 0.0, "F7 alter Fall (gleiche Kandidatennummer) unveraendert")
    try: WZ.zusammen([ein(p, 2, "einzelklick"), ein(p, 3, "einzelklick")]); pruefe(False, "F7 verschiedene Kandidaten muessen Konflikt sein")
    except ValueError: pruefe(True, "F7 verschiedene Kandidaten -> Konflikt wie bisher")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# F8
kam = {f"foto{i}": Ks[i] for i in range(3)}
kl = [dict(foto=f"foto{i}", pixel_orig=KS.projiziere(Ks[i], X0)[0].tolist()) for i in range(3)]
je = [dict(foto=f"foto{i}", px=[0, 0], m=0.02) for i in range(5)]
wf = dict(punkt=X0.tolist(), gewaehlt=True, kandidat=None, verfahren="freier_punkt", klicks=kl); wk = dict(punkt=X0.tolist(), gewaehlt=True, kandidat=2, klicks=kl)
rf = AE._wahl_ecke("R", wf, kam.get, je); rk = AE._wahl_ecke("R", wk, kam.get, je)
pruefe(rf["quelle"] == "klickwahl" and rf.get("verfahren") == "freier_punkt" and rf["kandidat"] is None and rf["gueltig"], "F8 Stufe: freier Punkt quelle klickwahl, verfahren freier_punkt, gueltig")
pruefe("verfahren" not in rk and rk["kandidat"] == 2, "F8 Stufe: Kandidatenwahl ohne neues Feld (Ausgabe byte-identisch)")

# F9
tmp = pfade.temp_ordner("freipunkt_seite_")
try:
    fotos = []
    for n, K in enumerate(Ks):
        pfad = os.path.join(tmp, f"foto{n}.jpg"); cv2.imwrite(pfad, (np.random.RandomState(n).rand(1500, 2000, 3) * 255).astype(np.uint8)); fotos.append(dict(name=f"foto{n}", K=K, pfad=pfad, kamera_sha256=f"k{n}" * 16))
    KAND = [X0, X0 + [0.4, 0.4, 0]]
    ecke = dict(name="T", beschreibung=dict(kurz="Testecke", satz="Testecke: nur im Test"), kandidaten=[dict(punkt=list(map(float, p)), stimmen=3) for p in KAND], fotos=fotos)
    seite = os.path.join(tmp, "s.html"); info = KS.seite_bauen([ecke], seite); html = open(seite, encoding="utf-8").read(); D = info["daten"]
    pruefe("Kein Kandidat passt - eigenen Punkt setzen" in html and "Rueckgaengig" in html, "F9 Seite hat Taste 'Kein Kandidat passt - eigenen Punkt setzen' und Rueckgaengig")
    pruefe(all("K" in f and abs(f["K"]["f_px"] - 1500) < 1e-9 for f in D["ecken"][0]["fotos"]) and abs(D["tor_m"] - TM.METER_TOR) < 1e-12 and D["frei_min_winkel"] == KS.FREI_MIN_WINKEL_GRAD, "F9 Seitendaten: Kamera je Foto, tor_m = METER_TOR, Mindestwinkel")
    pruefe("Ecke nicht erkennbar" in html and "Foto taugt nicht" in html and "Neu waehlen" in html, "F9 bisherige Tasten bleiben")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("FEHLER:", len(FEHLER)); sys.exit(1 if FEHLER else 0)
