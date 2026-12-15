#!/usr/bin/env python3
"""test_form_klickseite.py - Formwahl-Seite (tools/form_klickseite.py) + Rueckleser (tools/form_wahl_lesen.py), 14.12.2026. Attrappen, keine echten Fotos/GPU.
Pruefklassen: (K) Kandidaten nur aus Messdaten, zu wenige -> KEINE Auswahl; (Z) Linien im Bild, hinter der Kamera nicht; (E) Export/Rueckleser (Manipulation, falsche Variante,
Klick ohne Foto-Pruefsumme, keine_passt); (S) Schalter AUS = unveraendert, AN + fehlende Datei = laut; (A) Anwendung je Kettenstufe; (H) Seite enthaelt Daten + Schema."""
import sys, os, json, copy, tempfile, base64
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import form_klickseite as FK, form_wahl_lesen as FW

FAIL = []
def pruefe(c, t):
    print(("ok   " if c else "FAIL ") + t)
    if not c: FAIL.append(t)

# ---- Attrappen
DP = dict(o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], wand_halb=[5.0, 6.0], traufe_foto=dict(seiten={
    "-n": dict(a_wand=-0.4, z_wand=36.0, a_aussen=0.7, z_oben=37.6, fotos=120, kandidaten=[[0.7, 37.6, 2.8], [0.8, 37.3, 2.7], [-0.2, 36.2, 2.5]]),
    "+n": dict(a_wand=-0.7, z_wand=36.3, a_aussen=0.3, z_oben=38.0, fotos=50, kandidaten=[[0.3, 38.0, 3.9]])}))
OE = {"f00": dict(o=[3.7, 15.3], d=[-0.03, 1.0], n=[1.0, 0.03], oeffnungen=[dict(art="bogen", durchfahrt=True, breite=4.4, u=0.2, kaempfer=3.8, scheitel=6.6, form="spitz", tiefe_m=5.9,
        innen_foto=dict(ok=True, art="flach", decke=7.3, decke_mad=0.5, waende=dict(links=dict(ok=True, art="ruecksprung", wand=0.55), rechts=dict(ok=False, grund="x"))),
        innen=dict(decke=7.3, u_links=-2.0, u_rechts=2.4, stirn_vorn=0.75, gestalt_quelle=dict(n_fotos=26)))]),
      "f01": dict(o=[-8.0, 15.0], d=[-0.03, 1.0], n=[-1.0, 0.0], oeffnungen=[]),
      "f02": dict(o=[0.0, 21.0], d=[1.0, 0.0], n=[0.0, 1.0], oeffnungen=[])}
U = dict(gefunden=True, z0=36.0, z1=37.0, ecken=[[-7.7, 8.9], [3.9, 9.3], [3.5, 21.4], [-8.2, 20.9]], pfosten_je_seite=4, fotos_gut=19, oberkante_quelle="LoD2",
         pfosten_kanten=[4, 4, 4, 4], waende=[dict(id="f00", pfosten=4, pfosten_bewertung={"3": dict(punkte=11.5, gueltig=True), "4": dict(punkte=-22.0, gueltig=False)}),
                                              dict(id="f01", pfosten=4, pfosten_bewertung={}), dict(id="f02", pfosten=4, pfosten_bewertung={}), dict(id="f03", pfosten=None)])
OE["f03"] = dict(o=[0.0, 9.0], d=[1.0, 0.0], n=[0.0, -1.0], oeffnungen=[])

# ---- K Kandidaten
V, P, h = FK.varianten_traufe(DP, "-n"); pruefe(len(V) == 3 and [v["parameter"]["a"] for v in V] == [0.7, 0.8, -0.2], "K1 Traufe: 3 Varianten = die 3 Sweep-Kandidaten (nicht erfunden)")
pruefe(V[0]["parameter"]["kette_waehlt"] and not V[1]["parameter"]["kette_waehlt"], "K2 Traufe: Kettenwahl markiert")
V1, P1, h1 = FK.varianten_traufe(DP, "+n"); pruefe(len(V1) == 1, "K3 Traufe mit 1 Kandidat: nur 1 Variante (unter MIN_VARIANTEN -> main bietet keine Auswahl an)")
pruefe(FK.varianten_traufe(DP, "-d")[0] == [], "K4 Traufe ohne Eintrag: leer, Grund genannt")
Vu, Pu, hu = FK.varianten_umgang(U, OE); pruefe([v["id"] for v in Vu] == ["U1", "U2", "U3"], "K5 Umgang: offen / Pfostenwertung / geschlossen")
pruefe(Vu[1]["parameter"]["pfosten"]["f00"] == 3 and Vu[0]["parameter"]["pfosten"]["f00"] == 4, "K6 Umgang U2: Pfostenzahl 3 aus gueltiger Punktwertung (Kette 4)")
U2 = copy.deepcopy(U); U2["waende"][0]["pfosten_bewertung"] = {}; pruefe([v["id"] for v in FK.varianten_umgang(U2, OE)[0]] == ["U1", "U3"], "K7 Umgang ohne abweichende Wertung: keine erfundene Pfostenvariante")
pruefe(FK.varianten_umgang(dict(gefunden=False), OE)[0] == [], "K8 Umgang nicht gefunden: leer")
Vd, Pd, hd = FK.varianten_durchfahrt(OE, "f00"); pruefe([v["id"] for v in Vd] == ["D1", "D2", "D3", "D4"], "K9 Durchfahrt: Tonne / flache Decke / Stirnbogen+Decke / Innenwand zurueck")
pruefe(abs(Vd[3]["parameter"]["waende"]["links"] - (-2.55)) < 1e-9 and Vd[3]["parameter"]["waende"]["rechts"] == 2.4, "K10 Durchfahrt D4: links gemessen (-2,0-0,55), rechts bleibt Stirnkante")
OE2 = copy.deepcopy(OE); OE2["f00"]["oeffnungen"][0]["innen_foto"]["ok"] = False; pruefe(FK.varianten_durchfahrt(OE2, "f00")[0] == [], "K11 Durchfahrt ohne ok-Messung: keine Varianten")
OE3 = copy.deepcopy(OE); OE3["f00"]["oeffnungen"][0]["innen_foto"]["waende"]["links"]["ok"] = False; pruefe([v["id"] for v in FK.varianten_durchfahrt(OE3, "f00")[0]] == ["D1", "D2", "D3"], "K12 ohne gemessene Innenwand: keine Variante 4")
pruefe(all(len(set(v["param_sha"] for v in VV)) == len(VV) for VV in (V, Vu, Vd)), "K13 Varianten unterscheidbar (Pruefsumme)")

# ---- Z Zeichnen
K = dict(rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 0.0], f_px=500.0, cx=200.0, cy=150.0, k1=0.0, bild=[400, 300])
bgr = np.full((300, 400, 3), 90, np.uint8)
v = FK.var("X", "t", "u", "q", dict(a=1), [("l", "a", [[-1, 0, 5], [1, 0, 5]])])
r = FK.variante_zeichnen(bgr, K, (0, 0, 400, 300), 1.0, v, breite=400); pruefe(int((r != bgr).any(2).sum()) > 200, "Z1 Linie vor der Kamera wird gezeichnet")
v2 = FK.var("X", "t", "u", "q", dict(a=2), [("l", "a", [[-1, 0, -5], [1, 0, -5]])]); r2 = FK.variante_zeichnen(bgr, K, (0, 0, 400, 300), 1.0, v2, breite=400)
pruefe(int((r2 != bgr).any(2).sum()) == 0, "Z2 Linie hinter der Kamera wird nicht gezeichnet")
v3 = FK.var("X", "t", "u", "q", dict(a=3), [("l", "a", [[-1, 0, 5], [1, 0, 5]])]); v3["linien"][0]["farbe"] = "c"
r3 = FK.variante_zeichnen(bgr, K, (0, 0, 400, 300), 1.0, v3, breite=400); pruefe(not np.array_equal(r, r3), "Z3 Varianten mit anderer Farbe/Linie unterscheiden sich im Bild")

# ---- H Seite + Export
def jpg():
    ok, b = cv2.imencode(".jpg", r, [cv2.IMWRITE_JPEG_QUALITY, 60]); return base64.b64encode(b.tobytes()).decode()
bt = dict(id="durchfahrt", titel="G2", frage="?", fotos=[dict(name="fotoA", foto_sha256="aa" * 32, kamera_sha256="bb", bilder=[jpg()] * 4, weitere=False)],
          varianten=[{k: v_[k] for k in ("id", "titel", "unterschied", "quelle", "parameter", "param_sha")} for v_ in Vd])
with tempfile.TemporaryDirectory() as td:
    pfad = os.path.join(td, "s.html"); res = FK.seite_bauen([bt], pfad, "kurz_test"); html = open(pfad).read()
    pruefe("form_wahl_v1" in html and "Keine Variante passt" in html and "Foto taugt nicht" in html and res["bytes"] < 2_000_000, "H1 Seite enthaelt Schema, Tasten 'keine passt'/'Foto taugt nicht', < 2 MB")
    pruefe(html.count("data:image/jpeg;base64") <= 2 and "__DATEN__" not in html, "H2 Daten eingesetzt (kein Platzhalter)")

def export(wahl_var="D3", klick_var="D3", mit_klick=True, param=None):
    vz = [dict(bauteil="durchfahrt", varianten=[dict(id=v_["id"], param_sha=v_["param_sha"], parameter=v_["parameter"]) for v_ in Vd])]
    w = next(v_ for v_ in Vd if v_["id"] == wahl_var)
    return copy.deepcopy(dict(format="form_wahl_v1", seite_id="s1", kamera_bezug="kurz_test", varianten=vz, verworfen_fotos=[],
                wahlen=[dict(bauteil="durchfahrt", variante=wahl_var, param_sha=w["param_sha"], parameter=param or w["parameter"], klicks=([dict(foto="fotoA", foto_sha256="aa" * 32, kamera_sha256="bb", variante=klick_var)] if mit_klick else []))]))
pruefe(FW.pruefen(export()) == [], "E1 guter Export wird angenommen")
pruefe(FW.pruefen(export(mit_klick=False)) != [], "E2 Wahl ohne Klick/Foto-Pruefsumme wird abgelehnt")
pruefe(FW.pruefen(export(klick_var="D1")) != [], "E3 Klick auf andere Variante als gewaehlt wird abgelehnt")
pm = copy.deepcopy(Vd[2]["parameter"]); pm["decke"] = 9.9; pruefe(FW.pruefen(export(param=pm)) != [], "E4 manipulierte Parameter werden abgelehnt")
e5 = export(); e5["varianten"][0]["varianten"][2]["parameter"]["decke"] = 9.9; pruefe(FW.pruefen(e5) != [], "E5 manipuliertes Variantenverzeichnis (Pruefsumme) wird abgelehnt")
e6 = export(); e6["wahlen"] = [dict(bauteil="durchfahrt", variante=None, grund="keine_passt", klicks=[])]; pruefe(FW.pruefen(e6) == [], "E6 'keine passt' ist gueltig, kein Fehler")
e7 = export(); e7["wahlen"] = [dict(bauteil="durchfahrt", variante=None, klicks=[])]; pruefe(FW.pruefen(e7) != [], "E7 ohne Variante und ohne Grund -> Fehler")
e8 = export(); e8["wahlen"][0]["bauteil"] = "dach"; pruefe(FW.pruefen(e8) != [], "E8 unbekanntes Bauteil -> Fehler")
pruefe(FW.pruefen(dict(format="ecken_wahl_v1")) != [], "E9 fremdes Format (Ecken) wird abgelehnt")
with tempfile.TemporaryDirectory() as td:
    ex = os.path.join(td, "e.json"); json.dump(export(), open(ex, "w")); au = os.path.join(td, "g.json")
    pruefe(FW.main([ex, "--aus", au]) == 0 and json.load(open(au))["bauteile"]["durchfahrt"]["variante"] == "D3", "E10 Rueckleser schreibt form_gewaehlt.json")
    json.dump(e5, open(ex, "w")); os.remove(au); pruefe(FW.main([ex, "--aus", au]) == 2 and not os.path.exists(au), "E11 unbrauchbarer Export: rc 2, nichts geschrieben")

# ---- S Schalter
os.environ.pop(FW.SCHALTER, None); pruefe(FW.wahl_laden(None) is None, "S1 Schalter AUS -> None")
os.environ[FW.SCHALTER] = "/nichts/da.json"
try: FW.wahl_laden(None); pruefe(False, "S2 AN + fehlende Datei -> laut")
except SystemExit as x: pruefe("nicht lesbar" in str(x), "S2 AN + fehlende Datei -> laut")
del os.environ[FW.SCHALTER]

# ---- A Anwendung
def gew(bauteil, v_):
    return dict(quelle=dict(seite_id="s1"), bauteile={bauteil: dict(variante=v_["id"], parameter=v_["parameter"], gewaehlt=True, klicks=[dict(foto="f", foto_sha256="x", variante=v_["id"])])})
E = dict(a_aussen=0.7, z_oben=37.6, gueltig=True); E2 = FW.traufe_anwenden(E, "-n", gew("traufe", V[2]))
pruefe(E2["a_aussen"] == -0.2 and E2["z_oben"] == 36.2 and E2["form_wahl"]["variante"] == "T3" and E["a_aussen"] == 0.7, "A1 Traufe: Kandidat uebernommen, Eingabe unveraendert, Marke 'form_wahl'")
pruefe(FW.traufe_anwenden(E, "+n", gew("traufe", V[2])) == E and FW.traufe_anwenden(E, "-n", None) == E, "A2 Traufe: andere Seite / keine Wahl -> unveraendert")
U3 = FW.umgang_anwenden(U, gew("umgang", Vu[2])); pruefe(U3["gefunden"] is False and U["gefunden"] is True, "A3 Umgang geschlossen: gefunden False (Kopie)")
U4 = FW.umgang_anwenden(U, gew("umgang", Vu[1])); pruefe(U4["waende"][0]["pfosten"] == 3 and U4["pfosten_kanten"][0] == 3 and U["waende"][0]["pfosten"] == 4, "A4 Umgang Pfostenzahl je Wand uebernommen")
B = dict(ok=True, art="flach", decke=7.3, stirn_vorn=0.75)
Bg, wd = FW.durchfahrt_anwenden(B, "f00", gew("durchfahrt", Vd[0])); pruefe(Bg["art"] == "gewoelbe" and wd is None, "A5 Durchfahrt Tonne: art gewoelbe")
Bf, wd = FW.durchfahrt_anwenden(dict(B, decke=9.0), "f00", gew("durchfahrt", Vd[3])); pruefe(Bf["decke"] == 7.3 and wd["links"] < -2.5, "A6 Durchfahrt D4: Decke + Innenwand aus der Wahl")
Bx, wd = FW.durchfahrt_anwenden(B, "f01", gew("durchfahrt", Vd[0])); pruefe(Bx == B and wd is None, "A7 Durchfahrt andere Stirn (fid): unveraendert")
pruefe(FW.umgang_anwenden(U, None) is U, "A8 ohne Wahl: Umgang dasselbe Objekt")
# Verdrahtung (Quelltext): jede Stufe ruft den Schalter
for f, fn in (("traufe_aus_fotos.py", "traufe_anwenden"), ("umgang_aus_fotos.py", "umgang_anwenden"), ("durchfahrt_innen_fotos.py", "durchfahrt_anwenden")):
    pruefe(fn in open(os.path.join(HIER, f)).read(), f"A9 {f} ruft {fn} (Verdrahtung)")
print("ERGEBNIS", "FEHLER" if FAIL else "alles gruen", len(FAIL))
sys.exit(1 if FAIL else 0)
