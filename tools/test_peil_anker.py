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


def strahl_tests():
    """S1-S4 (15.12., klick-anker-1215) Peilung LAENGS DER KLICKLINIE, synthetisch (Szene wie test_ecken_peilung: Ecke zweier Kanten, 6 verzeichnete Kameras).
    Der Kandidat (Modellecke) liegt 1,4 m zu tief auf dem Klick-Sehstrahl - ausserhalb der 0,8-m-Kugel der alten Peilung."""
    import math, cv2, ecken_peilung as EP, anschlussdach_mass as AM, anschlussdach_ecken as AE, peil_anker as PA
    P = np.array([2.0, -1.0, 10.0]); A = np.array([1.0, 0.3, -0.6]); B = np.array([-0.2, 1.0, -0.4]); A /= np.linalg.norm(A); B /= np.linalg.norm(B)
    def kam(az, el=10.0, dist=20.0):
        C = P + dist * np.array([math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))])
        f = (P - C) / np.linalg.norm(P - C); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(f, r); R = np.stack([r, d, f])
        return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=(-R @ C).tolist(), f_px=1500.0, cx=1000.0, cy=750.0, k1=-0.05, bild=[2000, 1500])
    def bild(K, kanten, seed):
        rng = np.random.RandomState(seed); yy, xx = np.mgrid[0:1500, 0:2000]; im = (110 + 25 * xx / 2000.0 + rng.randn(1500, 2000) * 2).astype(np.float32); pr = AM.projektion(K)[2]
        for a, b in kanten:
            s = np.linspace(0, 1, 60)[:, None]; u, v, _ = pr(a * (1 - s) + b * s)
            cv2.polylines(im, [np.stack([u, v], 1).astype(np.float32).round().astype(np.int32)], False, 235.0, 3, cv2.LINE_AA)
        return cv2.GaussianBlur(np.clip(im, 0, 255), (0, 0), 1.0).astype(np.uint8)
    ks = [kam(az) for az in (0, 55, 110, 170, 230, 290)]; ecke = [(P, P + 5.0 * A), (P, P + 5.0 * B)]
    fo = [dict(name=f"s{i}", K=K, gray=bild(K, ecke, i)) for i, K in enumerate(ks)]
    u, v, _ = AM.projektion(ks[0])[2](P[None]); px = [float(u[0]) + 3.0, float(v[0]) - 2.0]          # Klick 3,6 px neben der Ecke
    C0, d0 = EP.strahl(ks[0], np.array([px[0]]), np.array([px[1]])); d0 = d0.reshape(3); kand = P + 1.4 * d0  # Kandidat 1,4 m zu tief auf dem Sehstrahl
    alt = EP.peilen(fo, kand, AE.WAHL_RADIUS_M, radius_z=AE.WAHL_RADIUS_M)
    ok(not (alt.get("gueltig") and np.linalg.norm(np.subtract(alt["punkt"], P)) <= 0.15), f"S0 Ausgangslage: Kugelpeilung um den 1,4 m zu tiefen Kandidaten findet die Ecke NICHT ({alt.get('grund')})")
    o = PA.peilen_strahl(fo, "s0", px, 4.0, kand) if hasattr(PA, "peilen_strahl") else {}
    d = float(np.linalg.norm(np.subtract(o["punkt"], P))) if o.get("punkt") else None
    ok(bool(o.get("gueltig")) and d is not None and d <= 0.15 and o.get("n_fotos", 0) >= 5, f"S1 Strahl-Peilung findet die Ecke ({o.get('grund')}, {d}, n {o.get('n_fotos')})")
    w = dict(punkt=kand.tolist(), gewaehlt=True, klicks=[dict(foto="s0", pixel_orig=px, abstand_px=4.0)])
    r = PA.anker_bestimmen("s", w, lambda p, ww: PA.peilen_strahl(fo, "s0", ww["klicks"][0]["pixel_orig"], 4.0, p), lambda f: ks[0] if f == "s0" else None)
    ok(r["status"] == "angenommen" and np.linalg.norm(np.subtract(r["anker"], P)) <= 0.15, f"S2 anker_bestimmen nimmt die Strahl-Ecke an ({r['status']}: {r['grund'][:90]})")
    ug = [dict(name=f"g{i}", K=K, gray=bild(K, [(P + [6, 0, -1], P + [6, 0, -1] + 5 * A)], i)) for i, K in enumerate(ks)]   # keine Ecke auf dem Strahl
    o = PA.peilen_strahl(ug, "g0", px, 4.0, kand); ok(not o.get("gueltig"), f"S3 Nullkontrolle glatte Wand am Klick: ungueltig ({o.get('grund')})")
    P2 = P + 3.0 * (P - np.asarray(C0).ravel()) / np.linalg.norm(P - np.asarray(C0).ravel())   # S4: zweite Ecke 3 m tiefer auf dem Strahl -> ausserhalb der Strecke +-2 m um P? Kandidat nahe P
    zw = [dict(name=f"z{i}", K=K, gray=bild(K, ecke + [(P2, P2 + 5.0 * B), (P2, P2 - 5.0 * A)], i)) for i, K in enumerate(ks)]
    o = PA.peilen_strahl(zw, "z0", px, 4.0, P + 1.5 * d0, tiefe_m=3.0)
    ok(not o.get("gueltig") or np.linalg.norm(np.subtract(o["punkt"], P)) <= 0.15 or np.linalg.norm(np.subtract(o["punkt"], P2)) <= 0.15,
       f"S4 zwei Ecken auf demselben Strahl: mehrdeutig oder eine der echten, nie dazwischen ({o.get('grund')}, {o.get('punkt')})")


def vorbau_tests():
    """V1-V5 (15.12., klick-anker-1215) Lage-Anker an die Bauteilfamilie Vorbauten: nur innerhalb Toleranz verschieben, sonst Warnung; absolut; Schalter OHNE_PEIL_ANKER."""
    import peil_anker as PA, bauteile as BT
    from manifold3d import Manifold
    V = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float); an = lambda P, t=0.12: [dict(id="b", bauteil="vorbau_f00_z0-10", anker=P, toleranz_m=t)]
    r = PA.anker_angleichen({"g": V}, an([1.05, 1.0, 1.0]))["g"]; ok(r["status"] == "verschoben" and np.allclose(r["verschiebung"], [0.05, 0, 0]), f"V1 innerhalb Toleranz verschoben ({r['grund']})")
    r = PA.anker_angleichen({"g": V}, an([1.5, 1.0, 1.0]))["g"]; ok(r["status"] == "warnung" and r["verschiebung"] is None, f"V2 ausserhalb Toleranz: Warnung, keine Verschiebung ({r['grund'][:70]})")
    r = PA.anker_angleichen({"g": V}, an([1.1, 1.0, 1.0], 0.2), normale=[1, 0, 0], max_aussen_m=0.05)["g"]; ok(r["status"] == "warnung", f"V3 aus der Wand heraus > Einbindung: Warnung ({r['grund'][:70]})")
    r = PA.anker_angleichen({"a": V, "b": V + [5, 0, 0]}, an([6.03, 1.0, 1.0])); ok(list(r) == ["b"] and r["b"]["status"] == "verschoben", f"V4 Anker gehoert zur naechsten Gruppe ({list(r)})")
    with tempfile.TemporaryDirectory() as T:
        au = os.path.join(T, "modelle", "obj", "audit"); os.makedirs(au); dj = os.path.join(au, "vorbauten_auto.json")
        json.dump(dict(anker=[dict(an([1.04, 1.0, 1.0])[0], status="angenommen")]), open(os.path.join(au, PA.AUDIT), "w"))
        n = np.array([1.0, 0, 0]); g = [("f00", None, 0, n, 0), ("f00", 0, 0, n, 0)]
        t = BT.vorbau_lage_anker([Manifold.cube([1, 1, 1])], g, dj, 0.10, b := [dict(seite="wand", element="Vorbau f00 aus Fotokanten")])
        mx = np.asarray(t[0].to_mesh().vert_properties)[:, 0].max()
        ok(abs(mx - 1.04) < 1e-6 and len(b) == 1 and (b[0].get("lage_anker") or {}).get("status") == "verschoben", f"V5a Vorbau-Gruppe um 0,04 m an den Anker geschoben, Feld am Gruppenbeleg, KEIN neuer Beleg (x max {mx:.3f}, {len(b)} Belege)")
        t2 = BT.vorbau_lage_anker(t, g, dj, 0.10, []); mx2 = np.asarray(t2[0].to_mesh().vert_properties)[:, 0].max(); ok(abs(mx2 - 1.04) < 1e-6, f"V5b absolut: zweiter Lauf schiebt nicht weiter ({mx2:.3f})")
        os.environ["OHNE_PEIL_ANKER"] = "1"; t3 = BT.vorbau_lage_anker([Manifold.cube([1, 1, 1])], g, dj, 0.10, []); os.environ.pop("OHNE_PEIL_ANKER")
        ok(abs(np.asarray(t3[0].to_mesh().vert_properties)[:, 0].max() - 1.0) < 1e-6, "V5c OHNE_PEIL_ANKER=1: unveraendert")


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

    strahl_tests(); vorbau_tests()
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
