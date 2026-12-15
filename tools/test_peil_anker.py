#!/usr/bin/env python3
"""Test tools/peil_anker.py (15.12.2026, P-D, Zweig klick-bau-1215): Nutzer-Peilpunkte als LAGE-ANKER beim Bauteil-Bau.
Die Ecke kommt aus Fotokanten (ecken_peilung.peilen im Fenster um den Klick), der Klick ist nur der Anker, gegen den sie abgeglichen wird.
A1 Foto-Ecke nah am Klick -> angenommen, Anker = Foto-Ecke (nicht der Klick).
A2 Foto-Ecke weit neben dem Klick -> verworfen mit Grund (Abstand + Toleranz).
A3 Peilung ungueltig -> warnung, kein Anker, Grund der Peilung genannt.
A4 Toleranz = max(METER_TOR, Klickunsicherheit abstand_px in Metern) - aus Daten, keine freie Zahl.
A5 Stufe auf Kunstobjekt (Kasten-STL, versionierte Wahl): rc 0, je Bauteil Verschiebung Modell -> Anker, anker_fuer() liefert nur angenommene.
A6 keine Wahl -> rc 3; Kette ruft die Stufe (Quelltext gesamtkette.py).
A7 Versionierter Stand: schwabentor-1122/wahlen/klick_peilpunkte.json traegt die 4 Klickwahlen 15.12. im Format klick_peilpunkte_v1 (sonst liest sie keine Stufe, still)."""
import json, os, sys, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
FEHL = []


def ok(b, t):
    print(("OK   " if b else "FEHL ") + t)
    if not b: FEHL.append(t)


def main():
    import peil_anker as PA, tor_meter as TM
    K = dict(f_px=1000.0, R=np.eye(3).tolist(), t=[0, 0, 0])
    km = lambda foto: None   # ohne Kamera: Toleranz = METER_TOR
    w = dict(punkt=[1.0, 2.0, 3.0], gewaehlt=True, klicks=[dict(foto="a", abstand_px=10.0)], bauteil="vorbau_f00_z106-120")
    g = lambda P: dict(gueltig=True, grund="ok", punkt=list(P), n_fotos=5, spreizung_grad=40.0, fehler_px_median=2.0)
    r = PA.anker_bestimmen("b1", w, lambda p: g([1.05, 2.0, 3.0]), km)
    ok(r["status"] == "angenommen" and np.allclose(r["anker"], [1.05, 2.0, 3.0]), f"A1 angenommen, Anker = Foto-Ecke ({r['status']}, {r.get('anker')})")
    r = PA.anker_bestimmen("b1", w, lambda p: g([1.5, 2.0, 3.0]), km)
    ok(r["status"] == "verworfen" and r["anker"] is None and "neben" in r["grund"], f"A2 verworfen mit Grund ({r['grund'][:80]})")
    r = PA.anker_bestimmen("b1", w, lambda p: dict(gueltig=False, grund="nur 2 Fotos", punkt=None, n_fotos=2), km)
    ok(r["status"] == "warnung" and r["anker"] is None and "nur 2 Fotos" in r["grund"], f"A3 warnung ({r['grund'][:80]})")
    ok(abs(PA.toleranz_m(w, km) - TM.METER_TOR) < 1e-9, "A4a ohne Kamera Toleranz = METER_TOR")
    Kf = lambda foto: dict(K, C=[1.0, 2.0, 3.0 - 40.0])
    tol = PA.toleranz_m(w, Kf, zentrum_fn=lambda K_: np.array(K_["C"]))
    ok(abs(tol - max(TM.METER_TOR, 10.0 * 40.0 / 1000.0)) < 1e-6, f"A4b Toleranz aus Klickunsicherheit 10 px @ 40 m = {tol:.3f} m")
    # A8 Peilung mehrdeutig: der Klick waehlt die eine Foto-Ecke an ihm; keine am Klick -> verworfen; zwei am Klick -> warnung
    md = lambda P0, alt: dict(gueltig=False, grund="mehrdeutig: zweite Hypothese", punkt=P0, n_fotos=6, alternativen=[dict(n=5, punkt=a) for a in alt])
    r = PA.anker_bestimmen("b1", w, lambda p: md([1.0, 2.6, 3.0], [[1.02, 2.0, 3.0]]), km)
    ok(r["status"] == "angenommen" and np.allclose(r["anker"], [1.02, 2.0, 3.0]) and "Klick waehlt" in r["grund"], f"A8a mehrdeutig, Klick waehlt ({r['status']}, {r['anker']})")
    r = PA.anker_bestimmen("b1", w, lambda p: md([1.0, 2.6, 3.0], [[1.0, 1.4, 3.0]]), km); ok(r["status"] == "verworfen", f"A8b keine Foto-Ecke am Klick -> verworfen ({r['grund'][:70]})")
    r = PA.anker_bestimmen("b1", w, lambda p: md([1.0, 2.05, 3.0], [[1.0, 1.95, 3.0]]), km); ok(r["status"] == "warnung", f"A8c zwei am Klick -> warnung ({r['grund'][:70]})")
    r = PA.anker_bestimmen("b1", w, lambda p: dict(gueltig=False, grund="Punkt ausserhalb des Suchfensters", punkt=[1, 2, 3], n_fotos=6), km); ok(r["status"] == "warnung", "A8d sonst ungueltig -> warnung")
    # A9 Klick = SEHSTRAHL: Foto-Ecke 1 m TIEFER auf dem Sehstrahl des Klickpixels ist am Klick (Klick legt keine Tiefe fest); 0,5 m quer daneben nicht
    Kc = dict(f_px=1000.0, cx=500.0, cy=500.0, rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 0.0], k1=0.0)   # Kamera im Ursprung, Blick +z
    ws = dict(punkt=[0.0, 0.0, 10.0], gewaehlt=True, klicks=[dict(foto="a", pixel_orig=[500.0, 500.0], abstand_px=3.0)])
    r = PA.anker_bestimmen("s", ws, lambda p: g([0.0, 0.0, 11.0]), lambda f: Kc)
    ok(r["status"] == "angenommen" and r["abgleich"] == "sehstrahl", f"A9a Tiefe laengs Sehstrahl frei ({r['status']}, {r['abgleich']}, {r['abstand_klick_m']})")
    r = PA.anker_bestimmen("s", ws, lambda p: g([0.5, 0.0, 10.0]), lambda f: Kc); ok(r["status"] == "verworfen", f"A9b quer 0,5 m -> verworfen ({r['abstand_klick_m']})")

    import trimesh
    with tempfile.TemporaryDirectory() as T:
        od = os.path.join(T, "modelle", "obj"); os.makedirs(os.path.join(od, "wahlen"))
        stl = os.path.join(T, "m.stl"); B = trimesh.creation.box(extents=[4, 4, 4]); B.apply_scale(1000.0 / 87); B.export(stl)   # Kasten +-2 m (mm 1:87)
        json.dump(dict(stl=stl), open(os.path.join(od, "objekt.json"), "w"))
        os.environ["RCPARK_KLICK_PEILPUNKTE"] = "0"
        rc, R = PA.stufe(os.path.join(od, "objekt.json"), aus=os.path.join(od, "audit", "peil_anker.json"), log=lambda *a: None, peil_fn=lambda p: g(p), kamera_fn=km)
        ok(rc == 3, f"A6a Wahl abgeschaltet -> rc 3 ({rc})")
        os.environ.pop("RCPARK_KLICK_PEILPUNKTE")
        P = {"b1": dict(punkt=[2.05, 2.05, 2.05], gewaehlt=True, klicks=[], klasse="a", bauteil="vorbau_f00_z106-120"),
             "b2": dict(punkt=[0.0, 0.0, 9.0], gewaehlt=True, klicks=[], klasse="a", bauteil="laterne_z460-479")}
        json.dump(dict(format="klick_peilpunkte_v1", punkte=P, keine_wahl=[]), open(os.path.join(od, "wahlen", "klick_peilpunkte.json"), "w"))
        peil = lambda p: g([2.0, 2.0, 2.0]) if p[2] < 5 else g([0.0, 0.0, 10.0])   # b1: Foto-Ecke = Kastenecke; b2: 1 m neben dem Klick
        rc, R = PA.stufe(os.path.join(od, "objekt.json"), aus=os.path.join(od, "audit", "peil_anker.json"), log=lambda *a: None, peil_fn=peil, kamera_fn=km)
        ok(rc == 0 and R and R["n_angenommen"] == 1 and R["n_verworfen"] == 1, f"A5a rc 0, 1 angenommen, 1 verworfen ({rc}, {R and (R['n_angenommen'], R['n_verworfen'])})")
        b = {x["bauteil"]: x for x in (R or {}).get("bauteile", [])}
        v = (b.get("vorbau_f00_z106-120") or {}).get("verschiebung_m")
        ok(v is not None and np.linalg.norm(v) < 0.02, f"A5b Bauteil trifft Anker: Verschiebung ~0 ({v})")
        ok((b.get("laterne_z460-479") or {}).get("status") == "verworfen", "A5c Bauteil mit verworfenem Anker: status verworfen, keine Verschiebung")
        A = PA.anker_fuer(od, bauteil="vorbau"); ok(len(A) == 1 and A[0]["id"] == "b1", f"A5d anker_fuer liefert nur angenommene ({[a['id'] for a in A]})")
        ok(PA.anker_fuer(od, bauteil="laterne") == [], "A5e verworfener Anker wird nie als Randbedingung geliefert")
        json.dump(dict(format="klick_peilpunkte_v1", punkte={"b3": dict(P["b1"], punkt=[2.05, 2.05, 3.05])}, keine_wahl=[]), open(os.path.join(od, "wahlen", "klick_peilpunkte.json"), "w"))
        rc, R = PA.stufe(os.path.join(od, "objekt.json"), aus=os.path.join(od, "audit", "peil_anker.json"), log=lambda *a: None, peil_fn=lambda p: g([2.0, 2.0, 3.0]), kamera_fn=km)
        v = R["bauteile"][0]["verschiebung_m"]; ok(R["bauteile"][0]["rot"] and np.linalg.norm(v) > 0.9, f"A5f Modell verfehlt Anker um 1 m -> rot + Verschiebung ({v})")

    src = open(os.path.join(HIER, "gesamtkette.py")).read()
    ok("bauplan_peil_anker" in src and "tools/peil_anker.py" in src, "A6b gesamtkette ruft Stufe bauplan_peil_anker")
    vp = os.path.join(os.path.dirname(HIER), "modelle", "schwabentor-1122", "wahlen", "klick_peilpunkte.json")
    d = json.load(open(vp)) if os.path.exists(vp) else {}
    gw = sorted(n for n, x in (d.get("punkte") or {}).items() if x.get("gewaehlt") and x.get("bauteil"))
    ok(d.get("format") == "klick_peilpunkte_v1" and {"b002", "b003", "b009", "b020"} <= set(gw), f"A7 versionierte Wahl im Leseformat mit Bauteil ({gw})")
    print("ERGEBNIS", "OK" if not FEHL else f"{len(FEHL)} FEHL")
    return 1 if FEHL else 0


if __name__ == "__main__":
    sys.exit(main())
