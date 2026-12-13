#!/usr/bin/env python3
"""test_uhr_v3_tor.py - synthetisch (< 10 s): der V3-Uhr-Baukasten (U['v3'], Uhr auf gepeilter Wandebene) laeuft NICHT mehr am Rueckprojektions-Tor vorbei.
Anlass (13.12.2026, Zweig wand-stufe-1213): Kurzketten mit Uhr V3 meldeten uhr_f00 schlechter (-0,205 nur Uhr, -0,197 mit Wandanzug, -0,182 mit Wandprofil;
Foto-F1 0,361 -> 0,154, Recall 0,227 -> 0,083). Ursache (Klasse): neuer Baustein umging das Tor - tools/uhr_variante.py mass nur Raster gegen Vektor, der Generator
baute danach ohne UHR_VARIANTE IMMER V3 (bauteile.uhren_aus_json). Regel v3-rezept B4: Baukasten nur, wenn die Rueckprojektion >= alte Variante.
Prueft: (1) Generator baut V3 nur bei variante 'v3' (Tor) oder UHR_VARIANTE=v3 (Messbau), sonst Raster/Vektor wie gewaehlt; (2) uhr_variante.entscheiden_v3:
V3 schlechter -> Wahl bleibt, V3 gleich gut -> v3, ungemessen -> kein V3; (3) f1_gepaart_n nur gemeinsame Fotos; (4) Messbau-Reihenfolge enthaelt v3, Raster zuletzt.
rc 0 = gruen."""
import os, sys, json, inspect
T_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T_)
import bauteile as BT
import uhr_variante as UV
from pfade import temp_ordner

fehler = []
def pruef(ok, txt):
    print(("OK   " if ok else "ROT  ") + txt)
    if not ok: fehler.append(txt)

def bauen(d, variante=None, env=None):
    U = dict(u=0.0, z=10.0, d_aussen=5.0, d_innen=3.3, v3=dict(u=0.0, z=10.0, d_aussen=5.0, d_innen=3.4, w_ebene=0.0, n_fotos=12, d_aussen_mad=0.02, achsen_median=0.99))
    if variante: U["variante"] = variante
    os.makedirs(os.path.join(d, "audit"), exist_ok=True); p = os.path.join(d, "audit", "uhren_auto.json")
    json.dump(dict(f00=dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], uhren=[U])), open(p, "w")); json.dump({}, open(os.path.join(d, "objekt.json"), "w"))
    alt = {k: os.environ.get(k) for k in (env or {})}; os.environ.update(env or {})
    try:
        BT.KREISE_GEBAUT.clear(); _, B = BT.uhren_aus_json(BT.M.cube([12.0, 2.0, 20.0]).translate([-6.0, -2.0, 0.0]), p)
    finally:
        for k, v in alt.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
    return [b for b in B if str(b.get("element", "")).startswith("Uhr")]

d = temp_ordner("test_uhr_v3_tor_")
b = bauen(d)
pruef(not any(x.get("variante") == "v3" for x in b), f"ohne Tor-Wahl (variante fehlt) KEIN V3 gebaut (Belege {[x.get('variante') for x in b]}) - ROT im alten Stand")
b = bauen(d, "raster")
pruef(not any(x.get("variante") == "v3" for x in b), "Tor waehlte raster -> kein V3")
b = bauen(d, "v3")
pruef(any(x.get("variante") == "v3" for x in b), "Tor waehlte v3 -> V3 gebaut")
b = bauen(d, None, dict(UHR_VARIANTE="v3"))
pruef(any(x.get("variante") == "v3" for x in b), "Messbau UHR_VARIANTE=v3 -> V3 gebaut")
b = bauen(d, "v3", dict(UHR_VARIANTE="raster"))
pruef(not any(x.get("variante") == "v3" for x in b), "Messbau UHR_VARIANTE=raster schlaegt variante v3")

pruef(hasattr(UV, "entscheiden_v3"), "uhr_variante.entscheiden_v3 vorhanden")
if hasattr(UV, "entscheiden_v3"):
    v, g = UV.entscheiden_v3(0.154, 0.361, "vektor", "x"); pruef(v == "vektor" and "verworfen" in g, f"V3 F1 0,154 < Vektor 0,361 -> {v} ({g})")
    v, g = UV.entscheiden_v3(0.355, 0.361, "raster", "x"); pruef(v == "v3", f"V3 F1 0,355 >= Raster 0,361 - 0,01 -> {v}")
    v, g = UV.entscheiden_v3(None, 0.361, "raster", "x"); pruef(v == "raster" and "nicht gemessen" in g, f"V3 ungemessen -> {v}")
    E = dict(zonen=dict(uhr_f00=dict(modelle=dict(v3=dict(f1_je_foto=dict(a=0.1, b=0.2, c=0.9)), raster=dict(f1_je_foto=dict(a=0.3, b=0.4))))))
    g = UV.f1_gepaart_n(E, "uhr_f00", ["v3", "raster"]); pruef(g and g[1] == 2 and abs(g[0]["v3"] - 0.15) < 1e-9, f"f1_gepaart_n nur gemeinsame Fotos: {g}")
src = inspect.getsource(UV.messbauten)
pruef('("v3",)' in src and src.index('"vektor", "raster"') > 0, "Messbauten: v3 zuerst (wenn U['v3']), Raster zuletzt")

print("test_uhr_v3_tor: " + ("GRUEN" if not fehler else f"ROT ({len(fehler)})"))
sys.exit(1 if fehler else 0)
