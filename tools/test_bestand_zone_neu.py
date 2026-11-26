#!/usr/bin/env python3
"""Test bestand_zone_neu.py (26.11.2026, Bestand-Tor f04: eingefrorener Kasten mass nur die linke Tuerhaelfte; Verwandt: test_bestand_tor.py).
Ohne GPU (Messungen als teil_fotoform-Berichte aus Dateien), kleines Kunst-STL, Kunst-Erkennung (neben_details.json + fassaden.json-Rahmen).
  1. Neu einfrieren: Kasten = Erkennung, F1 = neue Messung, Fotosatz gleich, ANDERE Zonen bytegleich, Sicherung = alter Bestand, historie mit Freigabe/Grund/alt/neu,
     Zonen-STL der Ablage ersetzt + altes gesichert.
  2. 'zone=erkennung' und automatische Wahl (Erkennung derselben Fassade mit groesstem Anteil am alten Kasten).
  3. GUARD: Erkennung enthaelt < 80 % des alten Kastens -> rc 3, Bestand unveraendert (sha).
  4. ohne --freigabe -> Abbruch, Bestand unveraendert.  5. Bestand-STL mit falschem sha -> rc 4.  6. Bau-Sperre belegt -> rc 5.
  7. Rahmen der Erkennung verschoben -> Kasten in den Bestandsrahmen umgerechnet."""
import os, sys, json, shutil, io, contextlib, fcntl
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bestand_tor as BT
import bestand_zone_neu as BZ
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

td = temp_ordner("test_bestand_zone_neu_")
try:
    O, D, N = [0.0, 0.0], [1.0, 0.0], [0.0, 1.0]
    daten = os.path.join(td, "daten"); os.makedirs(os.path.join(daten, "fassade"))
    json.dump(dict(fassaden=[dict(id="f04", o=O, d=D, n=N)]), open(os.path.join(daten, "fassade", "fassaden.json"), "w"))
    od = os.path.join(td, "lauf", "modelle", "obj_t"); os.makedirs(os.path.join(od, "audit"))
    lp = os.path.join(od, "objekt.json"); json.dump(dict(stl_einheit_mm=False), open(lp, "w"))
    def erkennung(bt): json.dump(dict(bauteile=bt), open(os.path.join(od, "audit", "neben_details.json"), "w"))
    tuer = dict(name="fenster_tuer_f04", art="fassade", fassade="f04", u=[-0.3, 1.2], z=[0.3, 2.9], w=[-0.3, 0.3])
    erkennung([tuer])
    # Kunst-STL (Meter, Rahmen = Weltachsen x=u, y=w): kleine Dreiecke links (u 0,3) und rechts (u 1,0) der Tuer, eines bei einer anderen Zone
    def dreieck(u, z): return [[u, 0.0, z], [u + 0.05, 0.0, z], [u, 0.0, z + 0.05]]
    T = np.array([dreieck(0.3, 1.0), dreieck(1.0, 1.0), dreieck(1.0, 2.6), dreieck(-0.6, 0.3)], "<f4")
    ab = os.path.join(td, "ablage"); os.makedirs(os.path.join(ab, "zonen"))
    stl = os.path.join(ab, "m.stl"); A = np.zeros(len(T), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); A["v"] = T
    open(stl, "wb").write(b"\0" * 80 + np.uint32(len(T)).tobytes() + A.tobytes())
    open(os.path.join(ab, "zonen", "fenster_tuer_f04.stl"), "wb").write(b"alt")
    FOTOS = [f"foto{i}" for i in range(6)]
    def geo(u0, u1, z0, z1): return dict(art="fassade", fassade="f04", o=O, d=D, n=N, u0=u0, u1=u1, z0=z0, z1=z1, w0=-0.3, w1=0.3)
    def f1(x): return {f: x for f in FOTOS}
    B0 = dict(objekt="obj_t", stl_sha=BT.sha(stl), stl_ablage=ab, zeit="t0", zonen={
        "fenster_tuer_f04": dict(f1=f1(0.8), fotos=FOTOS, seit="t0", geo=geo(0.23, 0.8, 0.32, 2.4)),
        "fenster_tuer_f04_3": dict(f1=f1(0.81), fotos=FOTOS, seit="t0", geo=geo(0.24, 0.83, 0.29, 2.39)),
        "fenster_f04": dict(f1=f1(0.7), fotos=FOTOS, seit="t0", geo=geo(-0.66, -0.28, 0.19, 0.46)),
        "uhr_f00": dict(f1=f1(0.9), fotos=FOTOS, seit="t0", geo=dict(art="fassade", fassade="f00", o=O, d=D, n=N, u0=0, u1=1, z0=5, z1=6, w0=-0.3, w1=0.3))})
    bp = os.path.join(td, "bestand", "bestand.json"); os.makedirs(os.path.dirname(bp))
    def bestand_neu(): json.dump(B0, open(bp, "w"), indent=1); [os.remove(os.path.join(os.path.dirname(bp), f)) for f in os.listdir(os.path.dirname(bp)) if f.startswith("bestand.vor_")]
    def mess(name, x, zonen=("fenster_tuer_f04", "fenster_tuer_f04_3", "fenster_f04")):
        p = os.path.join(td, name + ".json"); json.dump(dict(teile={z: {f: dict(praez=x, recall=x) for f in FOTOS} for z in zonen}), open(p, "w")); return p
    MA, MN = mess("alt", 0.8), mess("neu", 0.9)
    def lauf(*extra, freigabe="Ja, du kannst einfrieren", grund="Kasten misst nur linke Tuerhaelfte"):
        arg = ["obj_t", "--bestand", bp, "--lauf", lp, "--daten", daten, "--messung_alt", MA, "--messung_neu", MN, "--sperre_dir", td] + list(extra)
        if freigabe is not None: arg += ["--freigabe", freigabe]
        if grund is not None: arg += ["--grund", grund]
        o = io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
            try: rc = BZ.main(arg)
            except SystemExit as e: rc = e.code
        return rc, o.getvalue()

    print("1. neu einfrieren (gleicher Name)")
    bestand_neu(); h0 = BZ.zonen_hash(B0, ohne={"fenster_tuer_f04"})
    rc, out = lauf("--zone", "fenster_tuer_f04")
    B = json.load(open(bp)); z = B["zonen"]["fenster_tuer_f04"]
    pruef(rc == 0, f"rc 0 (ist {rc}) {out[-300:] if rc else ''}")
    pruef((z["geo"]["u0"], z["geo"]["u1"], z["geo"]["z0"], z["geo"]["z1"]) == (-0.3, 1.2, 0.3, 2.9), f"Kasten = Erkennung ({z['geo']})")
    pruef(z["geo"]["o"] == O and z["geo"]["fassade"] == "f04", "Rahmen des Bestands bleibt")
    pruef(z["f1"] == f1(0.9) and z["fotos"] == FOTOS, "F1 = neue Messung, Fotosatz gleich")
    pruef(BZ.zonen_hash(B, ohne={"fenster_tuer_f04"}) == h0, "andere Zonen bytegleich (auch fenster_tuer_f04_3, nicht genannt)")
    sich = [f for f in os.listdir(os.path.dirname(bp)) if f.startswith("bestand.vor_zone_neu_")]
    pruef(len(sich) == 1 and json.load(open(os.path.join(os.path.dirname(bp), sich[0]))) == B0, "Sicherung = alter Bestand")
    H = (B.get("historie") or [{}])[-1]; hz = (H.get("zonen") or {}).get("fenster_tuer_f04") or {}
    pruef(H.get("freigabe") == "Ja, du kannst einfrieren" and "linke" in H.get("grund", ""), "historie: Freigabe + Grund")
    pruef(hz.get("geo_alt", {}).get("u0") == 0.23 and hz.get("geo_neu", {}).get("u0") == -0.3 and hz.get("mittel", {}).get("gespeichert") == 0.8
          and hz.get("mittel", {}).get("alt_nachgemessen") == 0.8 and hz.get("mittel", {}).get("neu") == 0.9 and hz.get("enthalten") == 1.0, "historie: Kasten + F1 alt/neu, enthalten 100 %")
    pruef(open(os.path.join(ab, "zonen", "fenster_tuer_f04.stl"), "rb").read() != b"alt" and os.path.exists(os.path.join(ab, f"zonen_vor_{H.get('zeit')}", "fenster_tuer_f04.stl")),
          "Zonen-STL der Ablage neu aus dem Bestand-STL, altes gesichert")
    pruef(os.path.getsize(os.path.join(ab, "zonen", "fenster_tuer_f04.stl")) == 84 + 50 * 3, "neuer Ausschnitt = 3 Dreiecke (links+rechts der Tuer, nicht fenster_f04)")

    print("2. 'zone=erkennung' + automatische Wahl")
    bestand_neu(); erkennung([tuer, dict(tuer, name="fenster_f04_x", u=[-0.7, -0.2], z=[0.1, 0.5])])
    rc, out = lauf("--zone", "fenster_tuer_f04_3,fenster_f04=fenster_f04_x")
    B = json.load(open(bp))
    pruef(rc == 0 and B["zonen"]["fenster_tuer_f04_3"]["geo"]["u1"] == 1.2 and "Erkennung fenster_tuer_f04" in out, "f04_3 ohne Namen -> Tuer-Erkennung (groesster Anteil)")
    pruef(B["zonen"]["fenster_f04"]["geo"]["u0"] == -0.7, "fenster_f04=fenster_f04_x explizit")
    pruef(B["zonen"]["uhr_f00"] == B0["zonen"]["uhr_f00"] and B["zonen"]["fenster_tuer_f04"] == B0["zonen"]["fenster_tuer_f04"], "nicht genannte Zonen gleich")

    print("3. GUARD < 80 %")
    bestand_neu(); s0 = BT.sha(bp); erkennung([dict(tuer, u=[0.5, 1.5])])   # enthaelt (0,8-0,5)/(0,8-0,23) = 53 % des alten
    rc, out = lauf("--zone", "fenster_tuer_f04")
    pruef(rc == 3 and "GUARD" in out and BT.sha(bp) == s0, f"rc 3 + GUARD, Bestand unveraendert (rc {rc})")
    erkennung([dict(tuer, u=[0.28, 0.8], z=[0.32, 2.4])])                   # 91 % -> erlaubt
    rc, out = lauf("--zone", "fenster_tuer_f04", "--trocken")
    pruef(rc == 0 and BT.sha(bp) == s0, "91 % enthalten -> erlaubt; --trocken schreibt nichts")

    print("4. ohne Freigabe")
    erkennung([tuer]); rc, out = lauf("--zone", "fenster_tuer_f04", freigabe=None)
    pruef(rc not in (0, None) and BT.sha(bp) == s0, f"ohne --freigabe Abbruch (rc {rc})")
    rc, out = lauf("--zone", "fenster_tuer_f04", freigabe="")
    pruef(rc == 2 and BT.sha(bp) == s0, "leere Freigabe -> rc 2")

    print("5. Bestand-STL falsch")
    B1 = dict(B0, stl_sha="0000"); json.dump(B1, open(bp, "w")); s1 = BT.sha(bp)
    rc, out = lauf("--zone", "fenster_tuer_f04")
    pruef(rc == 4 and BT.sha(bp) == s1, f"sha falsch -> rc 4 (rc {rc})")

    print("6. Bau-Sperre belegt")
    bestand_neu(); s0 = BT.sha(bp); lk = open(os.path.join(td, "rcpark_bau_obj_t.lock"), "w"); fcntl.flock(lk, fcntl.LOCK_EX)
    rc, out = lauf("--zone", "fenster_tuer_f04"); fcntl.flock(lk, fcntl.LOCK_UN); lk.close()
    pruef(rc == 5 and BT.sha(bp) == s0, f"Sperre belegt -> rc 5 (rc {rc})")

    print("7. Rahmen verschoben")
    alt = geo(0.23, 0.8, 0.32, 2.4); erk = dict(geo(0.0, 1.0, 0.3, 2.9), o=[-0.5, 0.0])        # Rahmen um 0,5 m entlang d verschoben -> u im Bestandsrahmen -0,5..0,5
    g = BZ.kasten_neu(alt, erk)
    pruef(abs(g["u0"] + 0.5) < 1e-6 and abs(g["u1"] - 0.5) < 1e-6 and g["o"] == O, f"u in den Bestandsrahmen umgerechnet ({g['u0']}, {g['u1']})")
    pruef(abs(BZ.enthalten(alt, erk) - (0.5 - 0.23) / 0.57) < 1e-6, "Anteil im Bestandsrahmen gerechnet")
finally:
    shutil.rmtree(td, ignore_errors=True)
print("ALLE TESTS BESTANDEN" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
