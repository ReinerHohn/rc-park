#!/usr/bin/env python3
"""test_teil_beleg.py - Teil-Beleg-Pruefer (tools/teil_beleg.py, MM93, 17.12.2026) ohne echte Fotos/GPU.

Anlass: Kurzkette kurz_20261217_102929 Sued: Verdachung f01 z 18,8 (0,18 m) und z 9,7 (KET103-Phantom zurueck) standen als Platten auf der Wand -
Finder/Bestenliste/Bauteil-Tore meldeten nichts (Finder-Toleranz 0,2 m, Bauteil-Tore fragen nur 'hat das Teil eine Messzone').
  A  teile_aus_elementen: generisch aus elemente.json (u0/u1, u-Liste je Kopf, masse-Liste, Fassade aus Name/gestalt_quelle); ohne Lage -> nicht_geprueft.
  B  teil_gestalt/schwebend auf einem Attrappen-Netz: Leiste an der Wand (a 0,18, angeschlossen) gegen schwebende Leiste (Luecke 5 cm).
  C  foto_messen_teil + urteil_teil mit Attrappen-Fotos (Kantenbild aus der Projektion): Fotokante liegt in der Wandebene (gemalte Linie) ->
     'ausladung_widerlegt' (Phantom-Kandidat); Fotokante an der gebauten Vorderkante -> belegt; keine Kante -> 'keine_fotokante'.
  D  Urteil-Regeln: unmessbar (zu wenig trennbare Fotos) und unter Druckmass sind KEINE Kandidaten (Fehlalarm-Messung 17.12.).
  E  Kurzkette: Stufe teil_beleg in PRUEFSTUFEN und in auswerten nach finder_liste aufgerufen (MM73: neue Stufe laeuft).
ROT vor dem Fix: teil_beleg.py und die Stufe gab es nicht (A-E ImportError / fehlt in PRUEFSTUFEN)."""
import os, sys, json
import numpy as np, cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FEHLER = []


def pruef(ok, text):
    print(("OK   " if ok else "ROT  ") + text, flush=True)
    if not ok: FEHLER.append(text)


def teil_a(TB):
    E = [dict(element="Wand f01 (Ebene)", seite="wand"),
         dict(element="Verdachung f01 z 18.79-19.25 m", z0=18.79, z1=19.25, u0=-1.8, u1=3.7, ausladung=0.185, gestalt_quelle=dict(werkzeug="linien_bauteile", fassade="f01", typ="verdachung")),
         dict(element="Balkenkopf-Reihe f00: 2 von 2", u=[-2.7, 3.1], gestalt_quelle=dict(werkzeug="linien_bauteile", fassade="f00", typ="balkenkopf_reihe", z0=34.3, z1=34.7)),
         dict(element="2 Sohlbank Fassade f03", masse=[dict(u0=0.8, u1=1.3, z0=11.0, z1=11.1, auskragung=0.09), dict(u0=0.8, u1=1.0, z0=17.7, z1=17.8, auskragung=0.03)],
              gestalt_quelle=dict(werkzeug="sohlbank_aus_fotos", fassade="f03")),
         dict(element="Band ohne Lage", z0=3.0, z1=3.2, ausladung=0.1, gestalt_quelle=dict(fassade="f00"))]
    T, N = TB.teile_aus_elementen(E)
    namen = [t["name"] for t in T]
    pruef(len(T) == 4, f"A 4 Vorsprung-Teile erkannt (Verdachung, Kopfreihe, 2 Sohlbank-Eintraege): {len(T)} {namen}")
    v = next((t for t in T if t["name"].startswith("Verdachung")), None)
    pruef(v is not None and v["fassade"] == "f01" and v["fenster"] == [(-1.8, 3.7)], f"A Verdachung Fassade/Lage generisch gelesen: {v and (v['fassade'], v['fenster'])}")
    k = next((t for t in T if t["name"].startswith("Balkenkopf")), None)
    pruef(k is not None and len(k["fenster"]) == 2 and abs(k["z0"] - 34.3) < 1e-9, "A Kopfreihe: je Kopf ein Suchfenster, z aus gestalt_quelle")
    pruef(len(N) == 1 and "Lage" in N[0]["grund"], f"A Teil ohne Lage u -> nicht_geprueft mit Grund: {N}")
    pruef(not any(t["name"].startswith("Wand") for t in T), "A Wand (kein Vorsprung) wird nicht geprueft")


def netz(ledge_x0):
    import trimesh
    wand = trimesh.creation.box(extents=[1.0, 10.0, 30.0]); wand.apply_translation([-0.5, 0.0, 15.0])
    l_ = trimesh.creation.box(extents=[0.18, 3.0, 0.4]); l_.apply_translation([ledge_x0 + 0.09, 0.5, 19.0])
    return trimesh.util.concatenate([wand, l_])


def rahmen():
    return np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.zeros(3)


def teil_b(TB):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    t = dict(name="Leiste", fassade="f01", z0=18.8, z1=19.2, fenster=[(-1.0, 2.0)])
    for x0, schweb_soll in ((0.0, False), (0.05, True)):
        m = netz(x0); ray = RayMeshIntersector(m)
        st = TB.teil_gestalt(ray, rahmen(), t, TB.druck_min())
        ok = len(st) == 1
        pruef(ok and abs(st[0]["a_max"] - (0.18 + x0)) < 0.02 and abs(st[0]["w_wand"]) < 0.01,
              f"B Gestalt aus dem Netz (Leiste x0 {x0}): Ausladung {st[0]['a_max'] if ok else None} Wand {st[0]['w_wand'] if ok else None}")
        if ok:
            an, ng = TB.schwebend(ray, rahmen(), st[0])
            pruef((an >= TB.SCHWEB_ANTEIL) == schweb_soll, f"B schwebend {'erkannt' if schweb_soll else 'nicht gemeldet'} (x0 {x0}): Anteil {an:.2f} aus {ng} Strahlen")
    return


def kamera(C, ziel):
    f = ziel - C; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(f, r)
    R = np.stack([r, d, f]); return dict(nr=f"k{C[1]:+.0f}", R=R, k=dict(t=list(-R @ C), bild=[1280, 960], f_px=1100.0))


def foto_attrappe(AF, TB, proj, H, W, P_list):
    fe = np.zeros((H, W), np.uint8)
    for P in P_list:
        p, _ = proj(P)
        for a, b in zip(p[:-1], p[1:]): cv2.line(fe, tuple(int(round(x)) for x in a), tuple(int(round(x)) for x in b), 1, 1)
    fe = fe > 0; dts, _ = AF.richtungs_dt(fe, AF.richtung(fe))
    return dict(P0=dict(W=W, H=H, f=1100.0, cx=W / 2, cy=H / 2), dts=dts, rand=np.zeros((H, W), bool), tol=TB.TOL_PX)


def teil_c(TB):
    import abweichungsfinder as AF
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    m = netz(0.0); ray = RayMeshIntersector(m); rh = rahmen()
    st = TB.teil_gestalt(ray, rh, dict(name="Leiste", fassade="f01", z0=18.8, z1=19.2, fenster=[(-1.0, 2.0)]), TB.druck_min())[0]
    V, F_, R_, L = TB.modellkanten_proben(rh, st)
    n = rh[0]; urt = {}
    for fall in ("flach", "vor", "keine", "beide"):
        je = {}
        for y in (-8.0, -3.0, 4.0, 9.0):
            cam = kamera(np.array([16.0, y, 3.0]), np.array([0.0, 0.5, 19.0]))
            proj, C = TB.kamera_projektion(cam, dict(f=1100.0, cx=640.0, cy=480.0), np.zeros(3))
            # Fotokanten: Linien der jeweiligen Hypothese (Profilknoten-Linien + Stirnkanten) und Wand-Quaderfugen alle 0,6 m als Grundrauschen
            # MM94: keine Fuge naeher als 0,25 m an den Teilkanten - eine Wandfuge direkt neben einer gemalten Linie traegt auch eine Vorderlage (Grenze des
            # Sweeps, dokumentiert; dann entscheidet 'keine_fotokante' bzw. der Pruefer meldet nichts)
            fugen = [np.array([[0, u, z] for u in np.linspace(-4, 5, 60)]) for z in np.arange(12.1, 26, 0.6) if not 18.55 < z < 19.45]
            lin = []
            if fall != "keine":
                for Q in ((V,) if fall == "vor" else (F_,) if fall == "flach" else (V, F_)):
                    for l_ in np.unique(L): lin.append(Q[L == l_])
            fk = foto_attrappe(AF, TB, proj, 960, 1280, lin + fugen)
            r = TB.foto_messen_teil(ray, fk, proj, C, n, V, F_, R_, L)
            if "vor" in r: je[cam["nr"]] = r
        urt[fall] = TB.urteil_teil(je, 0.0, st["a_max"], TB.druck_min(), None)
    u = urt["flach"]
    pruef(u["kandidat"] and any(g.startswith(("ausladung_widerlegt", "ausladung_ohne_vorderkante")) for g in u["gruende"]),
          f"C Fotokante in der Wandebene (gemalte Linie) -> ausladung_ohne_vorderkante: {u['gruende']} {u['hinweise']} {u.get("sweep")} trennbar {u['n_trennbar']} bt {u['bau_tor']['n_besser']}/{u['bau_tor']['n_schlechter']}")
    u = urt["vor"]
    pruef(not u["kandidat"] and u["bau_tor"]["bauen"], f"C Fotokante an der gebauten Vorderkante -> belegt: {u['gruende']} bt {u['bau_tor']['n_besser']}/{u['bau_tor']['n_schlechter']}")
    u = urt["beide"]
    # MM94: echte Leiste zeigt Vorderkante UND Wandanschluss (Schatten) - frueher 'flach besser/gleich' -> Fehlalarm Gesims f00/f03 k102929
    pruef(not u["kandidat"] and (u.get("sweep") or {}).get("gegen_zufall", {}).get("bauen"),
          f"C Vorderkante + Wandanschluss (echte Leiste mit Schatten) -> belegt per Ausladungs-Sweep: {u['gruende']} sweep {(u.get('sweep') or {}).get('beleg_ueber_zufall')}")
    u = urt["keine"]
    pruef(u["kandidat"] and any(g.startswith("keine_fotokante") for g in u["gruende"]), f"C keine Fotokante -> keine_fotokante: {u['gruende']}")


def teil_d(TB):
    dmin = TB.druck_min()
    je = {f"k{i}": dict(vor=0.6, flach=0.6, zufall=0.3, trennung_tol=0.3, paar_vor=0.0, paar_flach=0.0, linien={"0": [0.3, 20]}) for i in range(6)}
    u = TB.urteil_teil(je, 0.0, 0.12, dmin)
    pruef(not u["kandidat"] and any(h.startswith("ausladung_unmessbar") for h in u["hinweise"]), f"D unmessbare Ausladung ist Hinweis, kein Kandidat: {u['gruende']} {u['hinweise']}")
    je2 = {f"k{i}": dict(vor=0.1, flach=0.1, zufall=0.3, trennung_tol=0.3, paar_vor=0.0, paar_flach=0.0, linien={"0": [-0.2, 20]}) for i in range(6)}
    u = TB.urteil_teil(je2, 0.0, 0.03, dmin)
    pruef(not u["kandidat"] and any(h.startswith("unter Druckmass") for h in u["hinweise"]), f"D Stueck unter Druckmass ({0.03} < {dmin:.3f}) ist kein Kandidat: {u['hinweise']}")
    u = TB.urteil_teil(je2, 0.0, 0.12, dmin, ausnahme="Beleg: Foto X zeigt Leiste")
    pruef(not u["kandidat"] and u["gruende"], "D Ausnahme aus dem Register unterdrueckt den Kandidaten, Gruende bleiben sichtbar")
    pruef(TB.urteil_teil({}, 0.0, 0.12, dmin)["kandidat"], "D ungesehenes Teil (0 Fotos) ist Kandidat")


def teil_f(TB):
    """MM94 Hoehe: oberste Umrisskante ohne Beleg, naechste belegte 0,86 m tiefer -> hoehe_ohne_beleg; Grenze vom Hoehen-Scan bis zur letzten Kante gehoben."""
    zs = [26.76 + 0.05 * k for k in range(28)]
    sehen = {f"k{i}": dict(vor=0.5, flach=0.5, zufall=0.3, hoehe={k: (0.3 if zs[k] <= 27.71 and (zs[k] < 26.85 or zs[k] > 27.2) else 0.0) for k in range(len(zs))}) for i in range(5)}
    h = TB.hoehe_urteil(sehen, zs, 26.76, 28.14, [(26.76, 0.16), (27.28, 0.22), (28.14, 0.01)])
    pruef(h and h.get("belegt_z") and abs(h["belegt_z"][1] - 27.71) < 0.03 and abs(h["ohne_oben_m"] - 0.43) < 0.03,
          f"F Hoehe aus Umrisskanten + Scan: belegt {h and h.get('belegt_z')} ohne oben {h and h.get('ohne_oben_m')}")
    h2 = TB.hoehe_urteil(sehen, zs, 26.76, 28.14, [(26.76, 0.16), (27.28, 0.22), (28.14, 0.15)])
    pruef(h2 and h2.get("ohne_oben_m") == 0.0, f"F oberste Umrisskante belegt -> nichts ohne Beleg: {h2 and h2.get('ohne_oben_m')}")


def teil_e():
    import kurzkette as KK, inspect
    ps = getattr(KK, "PRUEFSTUFEN", ())
    pruef(any(n == "teil_beleg" and fn == "teil_beleg_kurz" for n, fn, _ in ps), "E PRUEFSTUFEN nennt teil_beleg")
    src = inspect.getsource(KK.auswerten) if hasattr(KK, "auswerten") else ""
    i_f, i_t = src.find("finder_liste(ctx)"), src.find("teil_beleg_kurz(")
    pruef(i_f >= 0 and i_t > i_f, "E auswerten ruft teil_beleg_kurz NACH finder_liste")
    # Laufzeit mit Attrappe: Stufe meldet Kandidaten als Warnung, veraltetes JSON = NICHT GELAUFEN
    import tempfile, hashlib
    with tempfile.TemporaryDirectory() as d:
        stl = os.path.join(d, "m.stl"); open(stl, "wb").write(b"x" * 100); s = hashlib.sha1(b"x" * 100).hexdigest()
        R = os.path.join(d, "R"); os.makedirs(os.path.join(R, "modelle", "obj", "audit"))
        ctx = dict(R=R, ziel="obj", stl=stl, aus=d, repo=d)
        def lauf(sha):
            def f(cmd, aus):
                os.makedirs(aus, exist_ok=True)
                json.dump(dict(stl_sha1=sha, anzahl=dict(teile=3, nicht_geprueft=0),
                               teile=[dict(name="Verdachung f01", stuecke=[dict(urteil=dict(kandidat=True, gruende=["ausladung_widerlegt: x"]))])]), open(os.path.join(aus, "teil_beleg.json"), "w"))
                return 0
            return f
        w, info = KK.teil_beleg_kurz(ctx, dict(fotosatz="fs.json"), lauf_fn=lauf(s))
        pruef(info.get("kandidaten") == 1 and any("Verdachung" in z for z in w), f"E Kandidat erscheint als Kurzketten-Warnung: {w}")
        w, info = KK.teil_beleg_kurz(ctx, dict(fotosatz="fs.json"), lauf_fn=lauf("alt"))
        pruef(info.get("nicht_gelaufen") and "veraltet" in info["zeile"], f"E Frische per Inhalt: fremdes stl_sha1 -> NICHT GELAUFEN ({info['zeile'][:80]})")
        w, info = KK.teil_beleg_kurz(ctx, None)
        pruef(info.get("nicht_gelaufen"), "E ohne Finder-Liste: laut NICHT GELAUFEN")


def main():
    try:
        import teil_beleg as TB
    except Exception as e:
        pruef(False, f"teil_beleg importierbar ({e!r})"); print("ERGEBNIS: ROT"); return 1
    for f in (lambda: teil_a(TB), lambda: teil_b(TB), lambda: teil_c(TB), lambda: teil_d(TB), lambda: teil_f(TB), teil_e):
        try: f()
        except Exception as e:
            import traceback; traceback.print_exc(); pruef(False, f"Ausnahme {e!r}")
    print(f"ERGEBNIS: {'GRUEN' if not FEHLER else 'ROT'} ({len(FEHLER)} rot)")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
