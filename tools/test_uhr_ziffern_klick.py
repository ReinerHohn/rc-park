#!/usr/bin/env python3
"""test_uhr_ziffern_klick.py - KLICKABFRAGE ZIFFERNLAGE (15.12.2026, Planschritt P-N): Rueckleser + Bau-Schalter mit Attrappen aus den ECHTEN Zahlen der Sued-Uhr f01
(Kurzkette/Messlauf /media/oem/rcdaten/tmp/uhr1215/run: Wand o/d/n, gepeilte Ebene wandebenen f01, V3 u -0,121 z 32,01 d 4,998/3,325, Zeichenmasken-Ziffern).
Synthetische SfM-Kamera vor der Wand (k1 wie Handy), Tipps = Projektion der Ziffermitte. CPU, ohne rcdaten.
  A Tipp -> Strahl -> Ebene: Ziffermitte auf < 1 mm zurueck (1 Foto), 2 Fotos: Triangulation liegt auf der Ebene (|dw| < 1 cm)
  B 0 Tipps + "Alle passen": 12 Ziffern aus der Zeichenmaske, quelle foto_maske_bestaetigt
  C laut (LeseFehler): Foto-Pruefsumme, Kamera-Pruefsumme, uhren_auto geaendert, falsches Schema, Tipp ausserhalb des Rings, Tipp bei falscher Ziffer (VI bei III),
    'passt nicht' ohne Tipp, zwei Fotos uneinig; keine Antwort -> Meldung, nichts geschrieben (CLI rc 3)
  D wahl_fuer: Datei fehlt / falsches Schema / unvollstaendig -> RuntimeError; Eintrag fehlt -> None
  E Wand.zifferblatt (E3: h_min_wulst=0 hebt nur Ziffern/Zeiger): ziffern = V3-Kaesten -> gleiches Volumen wie ohne (Verdrahtung), ziffern = Maske Sued -> Ziffer VI sitzt an der gemessenen Stelle
  G versionierte Wahl <od>/wahlen/uhr_ziffern.json ohne Umgebung (G2 =0 aus, G3 uhren_auto neu -> WARNUNG, G4 Foto anders -> laut, G5 Kettenbau reicht od)
  H Kastengroesse: H1 Glyphe fuellt den Kasten bis an die aeusseren Strichkanten, H2 V3-Kasten = sichtbare V3-Glyphe, H3 Maskenbreite + Pixelfussabdruck
  F uhr_v3_bauen: RCPARK_UHR_ZIFFERN_WAHL unlesbar -> RuntimeError; gesetzt -> Hinweis 'Ziffern gemessen'; ohne Schalter -> Baukasten (unveraendert)
Aufruf: tools/py tools/test_uhr_ziffern_klick.py"""
import os, sys, json, math, tempfile, hashlib
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import uhr_ziffern_klick as Z
MASKE_ECHT = Z.ziffern_aus_maske          # vor der Attrappe (H3 misst die echte Maskenregel)
import wandebenen as WE

F_ = 0
def pruef(ok, t):
    global F_
    print(("OK   " if ok else "ROT  ") + t)
    if not ok: F_ += 1

WAND = dict(o=[-7.9413026159985, 14.903203890713131], d=[0.04368482726755523, -0.999045362266701], n=[-0.999045362266701, -0.04368482726755523])
EBENE = {"a": -0.2657, "b_u": -0.01662, "c_z": 0.00192, "z_ref": 14.82, "u_m": 0.62, "rms_m": 0.0242}
MITTE = (-0.132, 31.933)
# Zeichenmasken-Ziffern Sued (u, z, breite), I = Ausreisser -> Raster (uhr_ziffern_klick.ziffern_aus_maske auf uhr_f01_0.npz, 15.12.)
MASKE = [[0.8959, 33.7134, 0.0662], [1.6403, 32.9749, 0.2367], [1.9328, 31.9794, 0.348], [1.6856, 30.9733, 0.4883], [0.96, 30.1847, 0.2669], [-0.0285, 29.8682, 0.4195],
         [-1.1532, 30.1483, 0.6211], [-1.9239, 30.9317, 0.7085], [-2.1852, 32.0258, 0.3944], [-1.8808, 33.0167, 0.2178], [-1.1412, 33.7236, 0.4048], [-0.0516, 33.9862, 0.648]]
HOEHE = 0.7531
U0 = dict(u=-0.132, z=31.933, d_aussen=4.978, d_innen=3.285, zifferblatt="uhr_f01_0.npz",
          vektor=dict(richtung=1, ra=2.489, ri=1.6425, ziffer=dict(r0=1.683, r1=2.4361, hoehe=HOEHE, b=0.0662, wv=0.2344, s=0.1001, ausreisser=["I"])),
          v3=dict(u=-0.121, z=32.01, d_aussen=4.998, d_innen=3.325, w_ebene=-0.22, n_fotos=18, ring_m=None))


def kamera(eb, u, z, abstand, seit=0.0):
    """Lochkamera (SIMPLE_RADIAL, k1) blickt aus 'abstand' m vor der Wand auf (u, z), seitlich um 'seit' m versetzt."""
    Xz = eb.X(u, z); C = Xz + abstand * np.array([eb.n[0], eb.n[1], 0.0]) + seit * np.array([eb.d[0], eb.d[1], 0.0]) - np.array([0, 0, 8.0])
    f = Xz - C; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(f, r)
    R = np.vstack([r, d, f]); t = -R @ C; W, H = 4000, 3000; fp = 3200.0
    return dict(Rn=R.tolist(), tn=t.tolist(), C=C.tolist(), f=fp, cx=W / 2, cy=H / 2, W=W, H=H, modell="SIMPLE_RADIAL", params=[fp, W / 2, H / 2, 0.02])


def aufbau(tmp):
    audit = os.path.join(tmp, "audit"); daten = os.path.join(tmp, "daten"); os.makedirs(audit); os.makedirs(os.path.join(daten, "fotos")); os.makedirs(os.path.join(daten, "kanten"))
    json.dump({"f01": dict(WAND, uhren=[U0])}, open(os.path.join(audit, "uhren_auto.json"), "w"))
    json.dump({"seiten": {"f01": {"ebene": EBENE}}}, open(os.path.join(audit, "wandebenen.json"), "w"))
    from uhr_auf_ebene import Ebene
    eb = Ebene(WAND, EBENE); K = {"a.jpg": kamera(eb, *MITTE, 30.0, -6.0), "b.jpg": kamera(eb, *MITTE, 28.0, 7.0)}
    json.dump(K, open(os.path.join(daten, "kanten", "kam.json"), "w"))
    for k in K: open(os.path.join(daten, "fotos", k), "wb").write(("foto " + k).encode())
    return audit, daten, eb, WE.kameras_laden(daten)


def maske_attrappe(npz, U):
    return [dict(name=Z.ROEM[j], u=m[0], z=m[1], hoehe=HOEHE, breite=m[2], r=math.hypot(m[0] - MITTE[0], m[1] - MITTE[1])) for j, m in enumerate(MASKE)], MITTE


def export(audit, daten, K, klicks=(), bestaetigt=False, passt_nicht=(), schema=Z.SCHEMA_WAHL):
    fotos = [dict(foto=k, foto_sha256=Z.sha_datei(os.path.join(daten, "fotos", k)), kamera_sha256=Z.sha_kamera(K[k]), verworfen=False) for k in ("a.jpg", "b.jpg")]
    return dict(schema=schema, objekt="test", uhren_sha256=Z.sha_datei(os.path.join(audit, "uhren_auto.json")),
                uhren=[dict(fid="f01", idx=0, bestaetigt=bestaetigt, passt_nicht=list(passt_nicht), fotos=fotos, klicks=list(klicks))])


def tipp(eb, K, foto, name, u, z, dw=0.0):
    uv, _ = WE.projizieren(K[foto], eb.X(np.array([u]), np.array([z]), dw))
    return dict(ziffer=name, foto=foto, pixel_orig=[float(uv[0, 0]), float(uv[0, 1])], foto_sha256=None, kamera_sha256=Z.sha_kamera(K[foto]))


def fehler(f, *a):
    try: f(*a); return None
    except Z.LeseFehler as e: return str(e)


def main():
    Z.ziffern_aus_maske = maske_attrappe
    with tempfile.TemporaryDirectory() as tmp:
        audit, daten, eb, K = aufbau(tmp)
        # A: Ziffer VI wirklich 0,10 m links der Maske (Sued-Befund tang -0,10) -> Tipp in einem Foto
        soll = (MASKE[5][0] - 0.10, MASKE[5][1])
        R = Z.lesen(export(audit, daten, K, [tipp(eb, K, "a.jpg", "VI", *soll)], passt_nicht=["VI"]), audit, daten)
        e = R["uhren"]["f01"][0]["ziffern"][5]
        pruef(e["quelle"] == "klick" and math.hypot(e["u"] - soll[0], e["z"] - soll[1]) < 1e-3, f"A1 Tipp -> Ebene: VI {e['u']:.4f}/{e['z']:.4f} soll {soll[0]:.4f}/{soll[1]:.4f}")
        pruef(abs(e["versatz_zur_maske_m"] - 0.10) < 2e-3 and R["uhren"]["f01"][0]["n_klick"] == 1, f"A2 Versatz zur Maske {e['versatz_zur_maske_m']} m (0,10)")
        R = Z.lesen(export(audit, daten, K, [tipp(eb, K, "a.jpg", "VI", *soll), tipp(eb, K, "b.jpg", "VI", *soll)], passt_nicht=["VI"]), audit, daten)
        e = R["uhren"]["f01"][0]["ziffern"][5]
        pruef(e["n_klicks"] == 2 and abs(e["tri"]["dw_zur_ebene"]) < 0.01, f"A3 zwei Fotos: Triangulation dw {e['tri']['dw_zur_ebene']} m zur Ebene")
        # B
        R = Z.lesen(export(audit, daten, K, bestaetigt=True), audit, daten); L = R["uhren"]["f01"][0]["ziffern"]
        pruef(len(L) == 12 and all(z["quelle"] == "foto_maske_bestaetigt" for z in L), "B 0 Tipps + bestaetigt -> 12 Ziffern aus der Zeichenmaske")
        # C laut
        ex = export(audit, daten, K, bestaetigt=True); ex["uhren"][0]["fotos"][0]["foto_sha256"] = "0" * 64
        pruef("geaendert" in (fehler(Z.lesen, ex, audit, daten) or ""), "C1 Foto-Pruefsumme falsch -> laut")
        ex = export(audit, daten, K, bestaetigt=True); ex["uhren"][0]["fotos"][1]["kamera_sha256"] = "0" * 64
        pruef("Kamera" in (fehler(Z.lesen, ex, audit, daten) or ""), "C2 Kamera-Pruefsumme falsch -> laut")
        ex = export(audit, daten, K, bestaetigt=True); ex["uhren_sha256"] = "1" * 64
        pruef("uhren_auto" in (fehler(Z.lesen, ex, audit, daten) or ""), "C3 uhren_auto geaendert -> laut")
        pruef("Schema" in (fehler(Z.lesen, export(audit, daten, K, bestaetigt=True, schema="ecken_wahl_v1"), audit, daten) or ""), "C4 falsches Schema -> laut")
        m = fehler(Z.lesen, export(audit, daten, K, [tipp(eb, K, "a.jpg", "VI", MITTE[0], MITTE[1] - 0.5)], passt_nicht=["VI"]), audit, daten)
        pruef("Ziffernring" in (m or ""), f"C5 Tipp im Innenfeld -> laut ({m})")
        m = fehler(Z.lesen, export(audit, daten, K, [tipp(eb, K, "a.jpg", "III", MASKE[5][0], MASKE[5][1])], passt_nicht=["III"]), audit, daten)
        pruef("falsche Ziffer" in (m or ""), f"C6 Tipp auf VI als III -> laut")
        pruef("ohne Tipp" in (fehler(Z.lesen, export(audit, daten, K, passt_nicht=["IX"]), audit, daten) or ""), "C7 'passt nicht' ohne Tipp -> laut")
        m = fehler(Z.lesen, export(audit, daten, K, [tipp(eb, K, "a.jpg", "VI", *MASKE[5][:2]), tipp(eb, K, "b.jpg", "VI", MASKE[5][0] + 0.6, MASKE[5][1])], passt_nicht=["VI"]), audit, daten)
        pruef("uneinig" in (m or ""), "C8 zwei Fotos 0,6 m uneinig -> laut")
        R = Z.lesen(export(audit, daten, K), audit, daten)
        pruef(not R["uhren"] and R["meldungen"], "C9 keine Antwort -> Meldung, nichts geschrieben")
        pe = os.path.join(tmp, "ex.json"); json.dump(export(audit, daten, K), open(pe, "w"))
        rc = Z.main(["lesen", pe, "--audit", audit, "--daten", daten, "--aus", os.path.join(tmp, "l.json")])
        pruef(rc == 3 and not os.path.exists(os.path.join(tmp, "l.json")), f"C10 CLI ohne Antwort rc {rc} (3)")
        # D wahl_fuer
        pl = os.path.join(tmp, "lage.json"); json.dump(Z.lesen(export(audit, daten, K, bestaetigt=True), audit, daten), open(pl, "w"))
        for name, pfad in (("fehlt", os.path.join(tmp, "gibtsnicht.json")), ("Schema", pe)):
            try: Z.wahl_fuer(pfad, "f01"); pruef(False, f"D {name} -> RuntimeError")
            except RuntimeError: pruef(True, f"D {name} -> RuntimeError")
        L_ = json.load(open(pl)); L_["uhren"]["f01"][0]["ziffern"][3]["breite"] = None; pk = os.path.join(tmp, "kaputt.json"); json.dump(L_, open(pk, "w"))
        try: Z.wahl_fuer(pk, "f01"); pruef(False, "D unvollstaendig -> RuntimeError")
        except RuntimeError: pruef(True, "D unvollstaendig -> RuntimeError")
        pruef(Z.wahl_fuer(pl, "f00") is None and Z.wahl_fuer(pl, "f01")["ziffern"][0]["name"] == "I", "D Eintrag fehlt -> None, vorhanden -> 12 Ziffern")
        # E/F Bau
        import bauteile as BT
        o = np.array(WAND["o"]); W_ = BT.Wand(o, o + np.array(WAND["d"]), aussen=o + np.array(WAND["n"])); V3 = U0["v3"]
        def blatt(zf): return W_.zifferblatt(V3["u"], V3["z"], V3["d_aussen"], V3["d_innen"], w_ring=0.05, w_feld=0.03, b_min=0.0696, ziffern=zf)
        t0 = blatt(None); kv = Z.v3_kaesten(U0, WAND); t1 = blatt([dict(k, b=0.075) for k in kv])
        pruef(abs(t0.volume() - t1.volume()) < 1e-6 * max(1.0, t0.volume()), f"E1 ziffern = V3-Kaesten -> Volumen gleich ({t0.volume():.6f} / {t1.volume():.6f})")
        zl = [dict(z_, b=0.0662) for z_ in Z.wahl_fuer(pl, "f01")["ziffern"]]; zl[5]["u"] -= 0.35          # VI 0,35 m (~10 Grad) neben die V3-Stelle
        t2 = blatt(zl); P = W_.versetzt(0.0); vi = np.array(P.punkt(zl[5]["u"], zl[5]["z"], 0.06))
        d2 = float(np.min(np.linalg.norm(np.asarray(t2.to_mesh().vert_properties)[:, :3] - vi, axis=1))); d3 = float(np.min(np.linalg.norm(np.asarray(t0.to_mesh().vert_properties)[:, :3] - vi, axis=1)))
        pruef(abs(t2.volume() - t0.volume()) > 1e-4 and d2 < 0.5 * zl[5]["breite"] < d3, f"E2 Maskenziffern: Volumen {t0.volume():.4f} -> {t2.volume():.4f}, naechster Koerperpunkt an der verschobenen VI {d2:.3f} m, ohne ziffern {d3:.3f} m")
        va = [W_.zifferblatt(V3["u"], V3["z"], V3["d_aussen"], V3["d_innen"], w_ring=0.05, w_feld=0.03, b_min=0.0696, h_min=hm, h_min_wulst=hw).volume() for hm, hw in ((0.0, None), (0.0696, 0.0), (0.0696, None))]
        pruef(va[0] < va[1] < va[2], f"E3 Messvariante h_min_wulst=0: nur Ziffern/Zeiger erhaben, Volumen {va[0]:.4f} < {va[1]:.4f} < {va[2]:.4f} (alles erhaben)")
        UU = dict(U0, v3=dict(V3, w_ebene=-0.22)); kp = BT.Wand(o, o + np.array(WAND["d"]), aussen=o + np.array(WAND["n"])).scheibe(V3["u"], V3["z"], 6.0, -1.0, 0.0)
        os.environ["RCPARK_UHR_ZIFFERN_WAHL"] = os.path.join(tmp, "gibtsnicht.json")
        try: BT.uhr_v3_bauen(kp, W_, UU, -0.22, fid="f01"); pruef(False, "F1 Schalter unlesbar -> RuntimeError")
        except RuntimeError: pruef(True, "F1 Schalter unlesbar -> RuntimeError")
        os.environ["RCPARK_UHR_ZIFFERN_WAHL"] = pl; _, b = BT.uhr_v3_bauen(kp, W_, UU, -0.22, fid="f01")
        pruef("Ziffern gemessen" in b["hinweis"] and "0 getippt" in b["hinweis"], "F2 Schalter gesetzt -> Hinweis 'Ziffern gemessen'")
        del os.environ["RCPARK_UHR_ZIFFERN_WAHL"]; _, b = BT.uhr_v3_bauen(kp, W_, UU, -0.22, fid="f01")
        pruef("Baukasten (ANNAHME)" in b["hinweis"], "F3 ohne Schalter -> V3-Baukasten wie bisher")
        # G versionierte Wahl (15.12.2026, MM83): <od>/wahlen/uhr_ziffern.json = Export der Klickseite (uhr_ziffern_wahl_v1), OHNE Umgebungsvariable gelesen;
        # die Ziffern kommen bei jedem Bau frisch aus der aktuellen Zeichenmaske (audit), die Wahl ist nur die Nutzerentscheidung (bestaetigt/Tipps) mit Fotobezug.
        od = os.path.join(tmp, "modelle", "obj"); os.makedirs(os.path.join(od, "wahlen")); os.symlink(audit, os.path.join(od, "audit"))
        json.dump({"fotos_dir": "daten/fotos"}, open(os.path.join(od, "objekt.json"), "w"))
        json.dump(export(audit, daten, K, bestaetigt=True), open(os.path.join(od, "wahlen", "uhr_ziffern.json"), "w"))
        def bau_hinweis():
            try: return BT.uhr_v3_bauen(kp, W_, UU, -0.22, fid="f01", od=od)[1]["hinweis"]
            except Exception as e_: return f"FEHLER {e_!r}"
        os.environ.pop("RCPARK_UHR_ZIFFERN_WAHL", None); h_ = bau_hinweis()
        pruef("Ziffern gemessen" in h_ and "versioniert" in h_, f"G1 versionierte Wahl ohne Umgebungsvariable -> Ziffern gemessen ({h_[:100]})")
        os.environ["RCPARK_UHR_ZIFFERN_WAHL"] = "0"; h_ = bau_hinweis(); del os.environ["RCPARK_UHR_ZIFFERN_WAHL"]
        pruef("Baukasten (ANNAHME)" in h_, "G2 RCPARK_UHR_ZIFFERN_WAHL=0 schaltet die versionierte Wahl ab")
        ua = os.path.join(audit, "uhren_auto.json"); alt_ = open(ua).read(); open(ua, "w").write(alt_ + "\n"); h_ = bau_hinweis(); open(ua, "w").write(alt_)
        pruef("Ziffern gemessen" in h_ and "WARNUNG" in h_, f"G3 uhren_auto neu geschrieben (neuer Lauf) -> Wahl gilt weiter, laute WARNUNG ({h_[:100]})")
        fa = os.path.join(daten, "fotos", "a.jpg"); fo_ = open(fa, "rb").read(); open(fa, "wb").write(fo_ + b"x")
        try: BT.uhr_v3_bauen(kp, W_, UU, -0.22, fid="f01", od=od); pruef(False, "G4 Klickfoto geaendert -> laut")
        except RuntimeError as e_: pruef("a.jpg" in str(e_), f"G4 Klickfoto geaendert -> laut ({str(e_)[:80]})")
        open(fa, "wb").write(fo_)
        ua_src = open(os.path.join(HIER, "bauteile.py")).read().split("def uhren_aus_json")[1].split("\ndef ")[0]
        pruef("od=" in ua_src, "G5 uhren_aus_json reicht den Objektordner an uhr_v3_bauen (versionierte Wahl im Kettenbau)")
        # H3 Zeichenmaske: Kastenbreite = Ausdehnung der Pixel + Pixelfussabdruck (wie vektor_mass bei der Hoehe); synthetisches Raster mit bekannten Bloecken
        px = 0.0232; N = 220; S0 = 0.5 * N * px; g = (np.arange(N) + 0.5) * px - S0; X_, Y_ = np.meshgrid(g, -g)
        ra_, ri_ = 2.489, 1.6425; rm_ = 0.5 * (ra_ + ri_); rel = np.zeros((N, N)); Wsoll = 12 * px
        for n in range(1, 13):
            p_ = math.radians(30 * n); t_ = X_ * math.cos(p_) - Y_ * math.sin(p_); r_ = X_ * math.sin(p_) + Y_ * math.cos(p_)
            rel[(np.abs(t_) < 0.5 * Wsoll) & (np.abs(r_ - rm_) < 0.3)] = 0.2
        npz = os.path.join(tmp, "maske.npz"); np.savez(npz, rel=rel, px=px, u0=-S0, z0=-S0, d_aussen=2 * ra_, d_innen=2 * ri_, w_ring=0.10, w_feld=0.06, hoch=0.07)
        gem, _ = MASKE_ECHT(npz, dict(vektor=dict(richtung=1, ra=ra_, ri=ri_, ziffer=dict(hoehe=0.6, b=0.07, wv=0.2, s=0.1, ausreisser=[]))))
        fb = [abs(a["breite"] - Wsoll) for a in gem if a]
        # J Bau laeuft in der GENERATOR-Umgebung (~/.venvs/rcpark, cv2 kaputt): Maskenlesen darf cv2 nicht brauchen (bau_neu 15.12.: ImportError numpy.core.multiarray)
        import subprocess; gp = os.path.expanduser("~/.venvs/rcpark/bin/python")
        if os.path.exists(gp):
            r_ = subprocess.run([gp, "-I", "-c", f"import sys; sys.path.insert(0, {HIER!r}); import uhr_ziffern_klick as Z, json; "
                                 f"g, _ = Z.ziffern_aus_maske({npz!r}, json.loads({json.dumps(json.dumps(dict(vektor=dict(richtung=1, ra=ra_, ri=ri_, ziffer=dict(hoehe=0.6, b=0.07, wv=0.2, s=0.1, ausreisser=[])))))})); print(len(g))"],
                                capture_output=True, text=True, timeout=120)
            pruef(r_.returncode == 0 and r_.stdout.strip().endswith("12"), f"J1 Maskenlesen in der Generator-Umgebung (rc {r_.returncode} {r_.stderr.strip()[-80:]})")
        pruef(len(fb) == 12 and max(fb) <= 0.5 * px + 1e-9, f"H3 Maske: Kastenbreite = Blockbreite {Wsoll:.4f} m +- halbes Pixel (max Abweichung {max(fb) if fb else -1:.4f} m)")
    # H1 Kastengroesse (15.12.: gebaute Ziffern kleiner als der gemessene Kasten): die Glyphe fuellt den Kasten bis an die AEUSSEREN Strichkanten
    import bauteile as BT
    for txt, br_ in (("II", 0.2428), ("VIII", 0.6962), ("XII", 0.5568), ("V", 0.2574), ("IX", 0.3944), ("IIII", 0.5492)):
        xs = [p_[0] for s_ in BT.ziffer_striche(txt, 0.761, 0.0958, 0.6 * 0.0958, breite=br_) for p_ in BT.strich_ecken(*s_)]
        pruef(abs(max(xs) - min(xs) - br_) < 0.005, f"H1 {txt}: aeussere Strichkanten {max(xs) - min(xs):.4f} m = gemessene Kastenbreite {br_:.4f} m")
    # H2 v3_kaesten meldet die sichtbare Breite der gebauten V3-Glyphe (Striche >= UHR_DRUCK_MIN_M wie uhr_v3_bauen), sonst vergleicht die Klickseite ungleiche Kaesten
    kv = Z.v3_kaesten(U0, WAND)
    for j in (1, 7, 11):
        xs = [p_[0] for s_ in BT.ziffer_striche(Z.ROEM[j], kv[j]["hoehe"], max(0.075, BT.UHR_DRUCK_MIN_M), max(0.045, BT.UHR_DRUCK_MIN_M)) for p_ in BT.strich_ecken(*s_)]
        pruef(abs(max(xs) - min(xs) - kv[j]["breite"]) < 1e-6, f"H2 V3-Kasten {Z.ROEM[j]}: Breite {kv[j]['breite']:.4f} = Strichkanten {max(xs) - min(xs):.4f}")
    print(f"test_uhr_ziffern_klick: {'ALLE OK' if F_ == 0 else str(F_) + ' ROT'}")
    return 1 if F_ else 0


if __name__ == "__main__":
    sys.exit(main())
