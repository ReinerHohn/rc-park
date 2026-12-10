#!/usr/bin/env python3
"""Test tools/umgang_eckbeleg.py + Register in Bausteinen (10.12.2026, TOR132 Fortsetzung). Ohne GPU, ohne Kette.
(A) ecke_auswerten auf ECHTEN Stimmen (tools/testdaten/tor132_eckbeleg_messung.json, offene Eckfelder, art leer): Ecke 1 (4 Fotos fuer zu) und Ecke 3 (3) -> belegt,
    Ecke 0 (2) und Ecke 2 (2 zu / 1 offen) -> 0; art voll spiegelt; Zweidrittel-Regel.
(B) bauteile.eck_beleg_lesen: passende Messdatei -> Liste; Ecken > ECKBELEG_LAGE_M verschoben -> None + 'VERALTET'; Messung ohne Urteil -> None; ohne Datei -> umgang_auto.json.
(C) umgang_eck_messorte: je Ecke Pfeiler (L-Schicht UMGANG_PFEILER_W) und Eckfeld im Hoehenband; Pfeiler liegt im Eckfeld-Quadrat.
(D) erfindung_tor.dicke / art_bestimmen: Ortstein-Vorsprung 0,035 m < Finder-TOL_M (nicht pruefbar), Pfeiler 0,3 m >= TOL_M; gefuellter Raum -> voll, leerer -> leer.
(E) Wand.ort == Raum von Wand.kasten; ortsteine/oeffnungen registrieren Raeume (Quelltext-Pruefung der Aufrufe).
(F) gesamtkette: Stufe bauplan_umgang_eckbeleg ruft tools/umgang_eckbeleg.py (stufen_karte), Reihenfolge nach bauplan_umgang."""
import os, sys, json, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
FEHLER = []


def pruef(ok, text):
    print(("OK   " if ok else "FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)


def teil_a():
    import umgang_eckbeleg as UE, erfindung_tor as ET
    D = json.load(open(os.path.join(HIER, "testdaten", "tor132_eckbeleg_messung.json")))
    E = {int(e["element"].split("Ecke ")[1][0]): UE.ecke_auswerten(e) for e in D["eintraege"]}
    pruef(E[1]["beleg"] == 4 and E[1]["zu"] == 4, f"A Ecke 1 (offen gebaut, 4 Fotos zeigen zu) -> eck_beleg 4: {E[1]}")
    pruef(E[3]["beleg"] == 3, f"A Ecke 3 -> eck_beleg 3: {E[3]['zu']}/{E[3]['offen']}")
    pruef(E[0]["beleg"] == 0 and E[0]["zu"] == 2, f"A Ecke 0 (2 Fotos zu < {ET.MIN_FOTOS}) -> 0")
    pruef(E[2]["beleg"] == 0, f"A Ecke 2 (2 zu / 1 offen) -> 0: {E[2]['zu']}/{E[2]['offen']}")
    f = lambda fu, ge: dict(nr="x", fuer_m=fu, gegen_m=ge)
    pruef(UE.ecke_auswerten(dict(art="voll", fotos=[f(1, 0)] * 3))["beleg"] == 3, "A art voll: 3 Fotos 'fuer' = zu -> 3")
    pruef(UE.ecke_auswerten(dict(art="voll", fotos=[f(1, 0)] * 3 + [f(0, 1)] * 2))["beleg"] == 0, "A Zweidrittel: 3 zu / 2 offen -> 0")
    pruef(UE.ecke_auswerten(dict(art="leer", fotos=[f(1, 0)] * 5))["beleg"] == 0, "A art leer: 'fuer' = offen -> 0")


def teil_b():
    import bauteile as BT
    ecken = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]]
    with tempfile.TemporaryDirectory() as T:
        u = os.path.join(T, "umgang_auto.json"); json.dump(dict(gefunden=True, ecken=ecken, eck_beleg=[3, 0, 0, 0]), open(u, "w"))
        eb, z = BT.eck_beleg_lesen(u, ecken); pruef(eb == [3, 0, 0, 0], f"B ohne Messdatei: eck_beleg aus umgang_auto.json ({eb})")
        m = os.path.join(T, BT.ECKBELEG_DATEI)
        json.dump(dict(ecken=ecken, eck_beleg=[0, 4, 0, 3], stl="x.stl"), open(m, "w"))
        eb, z = BT.eck_beleg_lesen(u, ecken); pruef(eb == [0, 4, 0, 3] and "gemessen" in z, f"B Messdatei passt -> {eb} ({z})")
        json.dump(dict(ecken=[[e[0] + 0.2, e[1]] for e in ecken], eck_beleg=[0, 4, 0, 3]), open(m, "w"))
        eb, z = BT.eck_beleg_lesen(u, ecken); pruef(eb is None and "VERALTET" in z, f"B Ecken 0,2 m verschoben -> ignoriert ({z})")
        json.dump(dict(ecken=ecken, eck_beleg=None, grund="Vorlauf-STL fehlt"), open(m, "w"))
        eb, z = BT.eck_beleg_lesen(u, ecken); pruef(eb is None and "ohne Urteil" in z, f"B Messung ohne Urteil -> offen ({z})")


def teil_c():
    import bauteile as BT, erfindung_tor as ET
    P = dict(ecken=[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)], z0=36.0, z1=37.6, ri=0.25, ro=0.0, dk=[37.9] * 4, tiefe=[1.1, 1.2, 0.6, 1.1])
    O = BT.umgang_eck_messorte(P)
    pruef(len(O) == 4 and all(o["pfeiler"]["z"] == o["eckfeld"]["z"] for o in O), f"C 4 Messorte, gleiches Hoehenband ({O[0]['pfeiler']['z'] if O else None})")
    o = O[0]; zl, zh = o["pfeiler"]["z"]
    pruef(abs(zl - 36.30) < 1e-6 and abs(zh - 37.85) < 1e-6, f"C Band Schwelle+0,05 .. max(Raehm-Unterkante, Decke)-0,05: {zl}/{zh}")
    pruef(ET.dicke([o["pfeiler"]]) >= BT.UMGANG_PFEILER_W - 1e-6, f"C Pfeiler-Schicht >= {BT.UMGANG_PFEILER_W} m")
    pq = np.asarray(o["pfeiler"]["xy"]); eq = np.asarray(o["eckfeld"]["xy"])
    pruef(pq.min(0)[0] >= eq.min(0)[0] - 1e-6 and pq.max(0)[0] <= eq.max(0)[0] + 1e-6 and pq.max(0)[1] <= eq.max(0)[1] + 1e-6, "C Pfeiler liegt im Eckfeld-Quadrat")


def teil_d():
    import erfindung_tor as ET, abweichungsfinder as AF, trimesh
    W_ = lambda x0, x1, y0, y1, z0, z1: dict(xy=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]], z=[z0, z1])
    pruef(ET.dicke([W_(0, 0.035, 0, 1.2, 10, 10.4)]) < AF.TOL_M, "D Ortstein-Vorsprung 0,035 m unter Finder-TOL_M -> nicht pruefbar")
    pruef(ET.dicke([W_(0, 0.3, 0, 1.2, 36, 37)]) >= AF.TOL_M, "D Eckpfeiler 0,3 m pruefbar")
    box = trimesh.creation.box(extents=(2, 2, 2)); box.apply_translation((1, 1, 1))
    a, q = ET.art_bestimmen(box, [W_(0.2, 0.8, 0.2, 0.8, 0.2, 0.8)]); pruef(a == "voll" and q > 0.9, f"D Raum im Koerper -> voll ({q})")
    a, q = ET.art_bestimmen(box, [W_(3, 4, 3, 4, 0.2, 0.8)]); pruef(a == "leer" and q < 0.1, f"D Raum ausserhalb -> leer ({q})")


def teil_e():
    import bauteile as BT
    W = BT.Wand((2.0, 1.0), (8.0, 1.0), aussen=(5.0, 0.0)); o = W.ort(1.0, 3.0, 4.0, 5.0, -0.5, 0.1)
    k = W.kasten(1.0, 3.0, 4.0, 5.0, -0.5, 0.1).to_mesh(); V = np.asarray(k.vert_properties)[:, :3]
    Q = np.asarray(o["xy"])
    pruef(np.allclose(Q.min(0), V[:, :2].min(0), atol=1e-3) and np.allclose(Q.max(0), V[:, :2].max(0), atol=1e-3) and o["z"] == [4.0, 5.0], f"E Wand.ort = Raum von Wand.kasten ({Q.min(0)}..{Q.max(0)})")
    src_o = open(os.path.join(HIER, "ortsteine.py")).read(); src_b = open(os.path.join(HIER, "bauteile.py")).read()
    pruef("GQ.annahme(" in src_o and "W.ort(ua, ub, z0_, z1_, w_s, w_s + vor)" in src_o and "schreiben(od, REGISTER_SCHRITT)" in src_o, "E ortsteine: ANNAHME-Vorsprung mit Raum registriert + geschrieben")
    pruef('art="leer"' in src_b and 'schritt="oeffnungen_aus_json"' in src_b, "E oeffnungen_aus_json: Oeffnung aus ANNAHME registriert (art leer)")


def teil_f():
    import bauteil_schleife as BS
    src = open(os.path.join(HIER, "gesamtkette.py")).read(); K = BS.stufen_karte(src)
    e = K.get("bauplan_umgang_eckbeleg") or {}
    pruef("umgang_eckbeleg.py" in e.get("werkzeuge", []), f"F Stufe bauplan_umgang_eckbeleg -> {e}")
    pruef(src.find('"bauplan_umgang"') < src.find('"bauplan_umgang_eckbeleg"') and src.find('"bauplan_traufband_kanten"') < src.find('"bauplan_umgang_eckbeleg"'),
          "F Reihenfolge: nach bauplan_umgang und bauplan_traufband_kanten (Tiefen aus Fotokanten)")


def teil_g():
    """(G) LINEAL-KONTROLLE (echte Messung 004631, tools/testdaten/tor132_lineal_kontrolle.json): Tordurchfahrt f01 ist im Foto OFFEN (Strassenbahn im Torweg).
    Volles Finder-Lineal (zuviel_kante zaehlt, dunkler Torweg) stimmte fuer ZU = falsch; positives Lineal belegt die offene Durchfahrt. Eckbeleg 004631 mit
    positivem Lineal: keine Ecke >= 3 Fotos -> alle offen (die 3 Stimmen fuer Ecke 0 im vollen Lineal waren Schatten-Stimmen)."""
    import erfindung_tor as ET, aenderung_foto_tor as AT, umgang_eckbeleg as UE
    D = json.load(open(os.path.join(HIER, "testdaten", "tor132_lineal_kontrolle.json")))
    f01 = {l: next(e for e in D["lineale"][l] if "f01" in e["element"]) for l in ("voll", "positiv")}
    pruef(ET.urteil(f01["voll"]["fotos"])["urteil"] == "rot", f"G Kontrolle: volles Lineal -> Durchfahrt f01 rot ({ET.urteil(f01['voll']['fotos'])['grund'][:60]})")
    pruef(ET.urteil(f01["positiv"]["fotos"])["urteil"] == "belegt", f"G Kontrolle: positives Lineal -> Durchfahrt f01 belegt ({ET.urteil(f01['positiv']['fotos'])['grund'][:60]})")
    pruef(ET.LINEAL == "positiv" and not any(a.startswith("zuviel") for a in AT.POSITIV_ARTEN), f"G Erfindungs-Tor nutzt nur positive Finder-Arten {AT.POSITIV_ARTEN}")
    eb = [UE.ecke_auswerten(e)["beleg"] for e in D["eckbeleg_positiv_004631"] if "pfeiler" in e["element"]]
    pruef(eb == [0, 0, 0, 0], f"G Eckbeleg 004631 positives Lineal: {eb} (alle offen, Fotoauftrag)")


if __name__ == "__main__":
    for t in (teil_a, teil_b, teil_c, teil_d, teil_e, teil_f, teil_g):
        try: t()
        except Exception as x:
            import traceback; traceback.print_exc(); pruef(False, f"{t.__name__}: {type(x).__name__}: {x}")
    print(("FEHLER test_umgang_eckbeleg: %d" % len(FEHLER)) if FEHLER else "OK test_umgang_eckbeleg: Eckbeleg-Stufe, Register Ortsteine/Oeffnungen, Aufloesung", flush=True)
    sys.exit(1 if FEHLER else 0)
