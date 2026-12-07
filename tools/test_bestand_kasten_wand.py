#!/usr/bin/env python3
"""test_bestand_kasten_wand.py - Befund TOR98 (Kette main1206b gegen main1206a, 06.12.2026): Bestand-Tor oeffnung_bogen_f00 F1 0,332 -> 0,092, Vorlauf a 'kein Urteil'.
URSACHE (Messartefakt, Geometrie des Torbogens a/b gleich gut, gemessen mit Kasten in Wandtiefe: a 0,188 / b 0,196 / Bestand 0,190): der eingefrorene Zonenkasten
hat die Tiefe w -0,3..+0,3 m um die Rahmenebene, in der die WAND DES BESTANDS lag (w ~ 0,0). Die Nordwand der Kette liegt 0,40 m dahinter (w -0,40; Lage-Gegenprobe:
naeher an der Wolke) -> Lauf a: Kasten leer -> 'kein Urteil (Zone fehlt)' still; Lauf b: nur der 7-cm-Vorsprung des neuen Bogensteinrings ragt hinein ->
Splitter von 435 Dreiecken gemessen -> F1 0,09 -> RUECKSCHRITT. Klasse: Kastentiefe folgt nicht der Wand des gemessenen Modells.
FIX bestand_tor.kaesten_an_wand: je Fassadenzone die Wandlage beider Modelle neben der Zone (flaechengewichteter Median der Frontflaechen in Streifen links/rechts)
messen und den Kasten des neuen Modells um wand_neu - wand_bestand in w verschieben (nur der Ausschnitt; die Geometrie wird NICHT bewegt, die Lage misst
weiter lage_gegenprobe gegen die Wolke). Ohne Wand-Beleg: kein Versatz + Grund.
  1. ROT VORHER: eingefrorener Kasten schneidet aus dem neuen Modell (Wand 0,45 m zurueck) keine Wandflaeche (Splitter/leer).
  2. Versatz gemessen ~ -0,45 m; mit verschobenem Kasten enthaelt der Ausschnitt die Wandflaeche.
  3. NULLKONTROLLE: gleiches Modell -> Versatz 0, Kasten unveraendert.
  4. Kein Wand-Beleg (keine Frontflaeche neben der Zone) -> kein Versatz, Grund genannt (nie still).
  5. bestand_tor._main nutzt kaesten_an_wand vor dem Ausschneiden und schreibt 'kasten_w_versatz' in den Bericht.
  6. LAUFZEIT 07.12.2026 (wand_basis je Modell und Rahmen statt je Zone): mehrere Zonen in zwei Rahmen -> Ergebnis BITGLEICH zum alten Weg (wand_lage je Zone
     ohne Zwischenspeicher), Reihenfolge der Info wie die Zonen. Echte Daten Stand 20261207_103053 (13 Zonen, 4 Rahmen): 30,5 -> 13,8 s, JSON byte-gleich."""
import os, sys, json, inspect
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import trimesh
import bestand_tor as BT
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


def wand(front_w, mit_ring=False):
    """Wand quer zur x-Achse (Rahmen: o=(0,0), d=(0,1), n=(1,0) -> w = x, u = y), Front bei x=front_w, 1 m dick, u -4..4, z 0..6, Torloch u -1..1, z 0..3
    (Wand aus drei Kloetzen), optional Steinring 7 cm vor der Wand ueber dem Loch. Einheit Meter (stl_massstab 1000 / stl_einheit_mm -> Faktor 1)."""
    teile = []
    for (u0, u1, z0, z1) in ((-4, -1, 0, 6), (1, 4, 0, 6), (-1, 1, 3, 6)):
        b = trimesh.creation.box(extents=(1.0, u1 - u0, z1 - z0)); b.apply_translation((front_w - 0.5, 0.5 * (u0 + u1), 0.5 * (z0 + z1))); teile.append(b)
    if mit_ring:
        r = trimesh.creation.box(extents=(0.07, 2.6, 0.5)); r.apply_translation((front_w + 0.035, 0.0, 3.25)); teile.append(r)
    m = trimesh.util.concatenate(teile)
    m = m.subdivide_to_size(0.25)
    return m


td = temp_ordner("test_kasten_wand_")
try:
    obj = dict(stl_massstab=1000, stl_einheit_mm=True)   # Faktor 1: STL in Metern
    geo = dict(art="fassade", fassade="f00", o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], u0=-1.4, u1=1.4, z0=0.0, z1=4.0, w0=-0.3, w1=0.3)
    Z = {"oeffnung_bogen_f00": dict(geo=dict(geo), fotos=["p1", "p2", "p3"])}
    stl_b = os.path.join(td, "bestand.stl"); wand(0.0).export(stl_b)
    stl_n = os.path.join(td, "neu.stl"); wand(-0.45, mit_ring=True).export(stl_n)

    print("1. ROT VORHER: eingefrorener Kasten verfehlt die Wand des neuen Modells")
    t1 = os.path.join(td, "t1"); BT.teile_ausschneiden(stl_n, obj, Z, t1)
    p1 = os.path.join(t1, "oeffnung_bogen_f00.stl")
    n_wand_1 = 0
    if os.path.exists(p1):
        m1 = trimesh.load(p1, force="mesh"); n_wand_1 = int(((m1.face_normals[:, 0] > 0.8) & (np.abs(m1.triangles_center[:, 0] + 0.45) < 0.02)).sum())
    pruef(n_wand_1 == 0, f"eingefrorener Kasten w -0,3..0,3: {n_wand_1} Wand-Frontdreiecke (w -0,45) im Ausschnitt (Ausgangslage des Befunds: 0)")

    print("2. Kasten folgt der Wand")
    ok_api = hasattr(BT, "kaesten_an_wand")
    pruef(ok_api, "bestand_tor.kaesten_an_wand vorhanden")
    if ok_api:
        Z2, V = BT.kaesten_an_wand(stl_n, stl_b, obj, Z)
        v = (V.get("oeffnung_bogen_f00") or {}).get("versatz")
        pruef(v is not None and abs(v + 0.45) < 0.03, f"Versatz {v} ~ -0,45 m (wand_neu - wand_bestand)")
        g2 = Z2["oeffnung_bogen_f00"]["geo"]
        pruef(abs(g2["w1"] - g2["w0"] - 0.6) < 1e-9, f"Kastentiefe bleibt 0,6 m ({g2['w0']:.3f}..{g2['w1']:.3f})")
        pruef(Z["oeffnung_bogen_f00"]["geo"]["w0"] == -0.3, "Eingabe-Zonen unveraendert (Kopie)")
        t2 = os.path.join(td, "t2"); BT.teile_ausschneiden(stl_n, obj, Z2, t2)
        p2 = os.path.join(t2, "oeffnung_bogen_f00.stl"); n_wand_2 = 0
        if os.path.exists(p2):
            m2 = trimesh.load(p2, force="mesh"); n_wand_2 = int(((m2.face_normals[:, 0] > 0.8) & (np.abs(m2.triangles_center[:, 0] + 0.45) < 0.02)).sum())
        pruef(n_wand_2 > 20, f"verschobener Kasten: {n_wand_2} Wand-Frontdreiecke im Ausschnitt (> 20)")

        print("3. NULLKONTROLLE: gleiches Modell")
        Z3, V3 = BT.kaesten_an_wand(stl_b, stl_b, obj, Z)
        v3 = (V3.get("oeffnung_bogen_f00") or {}).get("versatz")
        pruef(v3 is not None and abs(v3) < 1e-6 and Z3["oeffnung_bogen_f00"]["geo"]["w0"] == -0.3, f"Versatz {v3} = 0, Kasten unveraendert")

        print("4. kein Wand-Beleg")
        stl_klein = os.path.join(td, "klein.stl"); b = trimesh.creation.box(extents=(0.5, 0.5, 0.5)); b.apply_translation((0, 0, 1)); b.export(stl_klein)
        Z4, V4 = BT.kaesten_an_wand(stl_klein, stl_b, obj, Z)
        e4 = V4.get("oeffnung_bogen_f00") or {}
        pruef(e4.get("versatz") in (None, 0.0) and Z4["oeffnung_bogen_f00"]["geo"]["w0"] == -0.3 and e4.get("grund"), f"kein Versatz ohne Beleg, Grund: {e4.get('grund')}")
        Z5, V5 = BT.kaesten_an_wand(stl_n, None, obj, Z)
        pruef(abs(((V5.get("oeffnung_bogen_f00") or {}).get("versatz") or 0) + 0.45) < 0.05 and (V5.get("oeffnung_bogen_f00") or {}).get("grund"),
              f"ohne Bestand-STL: Rahmenebene = Bestandswand (Versatz {(V5.get('oeffnung_bogen_f00') or {}).get('versatz')}, Grund genannt)")

        print("6. Zwischenspeicher je Rahmen = alter Weg (bitgleich)")
        import neben_details as ND
        geo_b = dict(geo, o=[0.3, -0.2], d=[0.0, -1.0], n=[1.0, 0.0], u0=-1.2, u1=1.6)
        Z6 = {"a": dict(geo=dict(geo), fotos=[]), "r": dict(geo=dict(art="rund"), fotos=[]), "b": dict(geo=dict(geo_b), fotos=[]),
              "c": dict(geo=dict(geo, u0=-2.5, u1=2.0, z0=1.0), fotos=[])}
        n_basis = []; wb0 = getattr(BT, "wand_basis", None)
        if wb0: BT.wand_basis = lambda *a_, **k_: (n_basis.append(1), wb0(*a_, **k_))[1]
        try: Z6o, V6 = BT.kaesten_an_wand(stl_n, stl_b, obj, Z6)
        finally:
            if wb0: BT.wand_basis = wb0
        pruef(len(n_basis) == 4, f"wand_basis einmal je (Modell, Rahmen): {len(n_basis)} Aufrufe (soll 4 = 2 Modelle x 2 Rahmen fuer 3 Zonen)")
        Tn_, Tb_ = ND.stl_laden(stl_n, 1.0), ND.stl_laden(stl_b, 1.0); gleich = True
        for z_ in ("a", "b", "c"):
            wn_, _ = BT.wand_lage(Tn_, Z6[z_]["geo"]); wb_, _ = BT.wand_lage(Tb_, Z6[z_]["geo"])
            gleich &= (V6[z_].get("wand_neu") == (None if wn_ is None else round(wn_, 3))) and (V6[z_].get("wand_bestand") == (None if wb_ is None else round(wb_, 3)))
            if wn_ is not None and wb_ is not None and abs(wn_ - wb_) <= 1.0: gleich &= Z6o[z_]["geo"]["w0"] == float(Z6[z_]["geo"]["w0"]) + (wn_ - wb_)
        pruef(gleich, "kaesten_an_wand (Basis je Rahmen) == wand_lage je Zone ohne Zwischenspeicher (Werte exakt)")
        pruef(list(V6) == ["a", "b", "c"] and list(Z6o) == list(Z6), f"Reihenfolge wie Eingabe ({list(V6)}, {list(Z6o)})")

    print("5. _main nutzt die Verschiebung")
    src = inspect.getsource(BT._main)
    i_k, i_t = src.find("kaesten_an_wand("), src.find("teile_ausschneiden(")
    pruef(0 <= i_k < i_t, "_main ruft kaesten_an_wand vor teile_ausschneiden")
    pruef("kasten_w_versatz" in src, "Bericht traegt kasten_w_versatz")
finally:
    import shutil; shutil.rmtree(td, ignore_errors=True)

print("ERGEBNIS:", "BESTANDEN" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
