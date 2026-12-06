#!/usr/bin/env python3
"""Test VERWAISTE BESTANDSZONEN im Endmodell-Tor (06.12.2026, Lauf main1206a: TOR63 fenster_f03_u11_z228-242 und TOR60 balkenkopf_f03_z220-224 RUECKSCHRITT
gegen Bestand - beide Zonen leitet KEIN Element des Laufs mehr ab; der Fenster-Eintrag f03 #0 wurde von oeffnung_bauart neu vermessen (z 22,83-24,21 -> 22,67-24,40,
neue Zone fenster_f03_u11_z227-244 'kein Urteil'), die Balkenkoepfe per Parallaxe-Veto verworfen. Das stand nirgends im Bericht - die Sortierung (lauf-auswerten
Schritt 3) brauchte Logs von 15 Laeufen, Wandbild und Handschnitte).
Verwandt: tools/endmodell_tor.py (verwaiste_zonen, verwaist_zeile), tools/bauteil_bestand_waechter.py (IOU_MIN, gleiche Zuordnungsregel), tools/test_endmodell_tor.py
(Fixture-Muster). Vorlaeufer: endmodell_tor.zonen_neu_zugeschnitten (TOR88: gleicher Zonenname, nur u geaendert). Ohne GPU und ohne Daten (~1 s).
  1. ECHTER FALL (Rahmen/Kaesten aus modelle/schwabentor-1122/bestand/endmodell_tor.json + audit/endmodell_tor.json main1206a):
     a fenster_f03_u11_z228-242 -> Nachfolger fenster_f03_u11_z227-244 (IoU ~0,7); b balkenkopf_f03_z220-224 (Wandband u -5,1..6,7 z 22,0-22,4) -> 'ohne'
     c GEGENPROBE: Zone, die das Element noch ableitet, ist NICHT verwaist; d anderer Fassadenrahmen -> kein Nachfolger; e Zone ohne Fotos (nie gemessen) zaehlt nicht.
  2. IM LAUF (ET.main mit --messung): Bestand mit altem Kasten (anderer Name) + Zone ohne Element -> Zeilen 'ENDMODELL VERWAIST', Feld 'verwaist' je Zone und im
     Bericht; URTEIL UNVERAENDERT (RUECKSCHRITT bleibt in rot/verschlechtert - Bestand-Regel, Entscheidung Foto + Nutzer).
     ROT vor dem Fix: kein Feld/keine Zeile (Bericht zeigte nur 'RUECKSCHRITT gegen Bestand')."""
import os, sys, json, io, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import endmodell_tor as ET
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

# 1. echter Fall (Zahlen aus den Bestands-/Laufdateien, siehe Kopf)
O3, D3, N3 = [-1.5459415024223213, 21.216985409295155], [-0.9991775400966542, -0.04054927084916809], [-0.04054927084916809, 0.9991775400966542]
g = lambda u0, u1, z0, z1, o=O3, d=D3: dict(art="fassade", o=o, d=d, n=N3, u0=u0, u1=u1, w0=-0.3, w1=0.3, z0=z0, z1=z1)
B = dict(zonen={"fenster_f03_u11_z228-242": dict(geo=g(0.45, 1.683, 22.726, 24.306), fotos=["a", "b", "c"], f1={"a": 0.9}),
                "balkenkopf_f03_z220-224": dict(geo=g(-5.095, 6.672, 22.0, 22.4), fotos=["a", "b", "c"], f1={"a": 0.7}),
                "uhr_f03_z300-320": dict(geo=g(0.0, 1.0, 30.0, 32.0), fotos=["a", "b", "c"], f1={"a": 0.8}),
                "fenster_f03_z500-510": dict(geo=g(0.0, 1.0, 50.0, 51.0), f1={}),
                "rundkoerper_f03_z0-100": dict(geo=g(0.0, 15.0, 0.0, 10.0), fotos=["a", "b", "c"], f1={"a": 0.6})})
Z = {"fenster_f03_u11_z227-244": dict(geo=g(0.55, 1.67, 22.566, 24.498)), "uhr_f03_z300-320": dict(geo=g(0.0, 1.0, 30.0, 32.0)),
     "ortsteine_f03_z93-261": dict(geo=g(-6.0, -4.5, 9.3, 26.1)), "feinrelief_f03_z0-100": dict(geo=g(0.0, 15.0, 0.0, 10.0)), "fenster_f02_u11_z228-242": dict(geo=g(0.45, 1.683, 22.726, 24.306, o=[5.0, 5.0], d=[1.0, 0.0]))}
V = ET.verwaiste_zonen(B, Z)
v = V.get("fenster_f03_u11_z228-242") or {}
pruef(v.get("art") == "nachfolger" and v.get("nachfolger") == "fenster_f03_u11_z227-244" and 0.6 <= v.get("iou", 0) <= 0.85, f"1a. Fenster f03 #0 neu vermessen -> Nachfolger z227-244 ({v})")
v = V.get("balkenkopf_f03_z220-224") or {}
pruef(v.get("art") == "ohne" and v.get("nachfolger") is None, f"1b. Balkenkopf-Band ohne Element (Parallaxe-Veto) -> 'ohne' ({v})")
pruef("uhr_f03_z300-320" not in V, "1c. GEGENPROBE: Zone, die ein Element noch ableitet, ist nicht verwaist")
pruef(ET._kasten_iou(B["zonen"]["fenster_f03_u11_z228-242"]["geo"], Z["fenster_f02_u11_z228-242"]["geo"]) == 0.0, "1d. gleicher Kasten in ANDEREM Fassadenrahmen -> IoU 0 (kein Nachfolger)")
pruef((V.get("rundkoerper_f03_z0-100") or {}).get("art") == "ohne", "1h. andere Familie (feinrelief statt rundkoerper, gleicher Kasten) ist kein Nachfolger (echter Lauf: Fehlzuordnung ohne Familienregel)")
pruef("fenster_f03_z500-510" not in V, "1e. Bestandszone ohne Fotos (nie gemessen) zaehlt nicht")
zl = ET.verwaist_zeile("fenster_f03_u11_z228-242", V["fenster_f03_u11_z228-242"], "kein Urteil")
pruef("NEU VERMESSEN als fenster_f03_u11_z227-244" in zl and "Nutzerfreigabe" in zl and "kein Urteil" in zl, f"1f. Meldezeile nennt Nachfolger, dessen Urteil und Nutzerfreigabe: {zl[:160]}")
pruef("Verwurf" in ET.verwaist_zeile("balkenkopf_f03_z220-224", V["balkenkopf_f03_z220-224"]), "1g. Meldezeile 'ohne' verweist auf den Verwurf")

# 2. im Lauf
FOTOS = [f"foto{i}" for i in range(6)]
td = temp_ordner("test_endmodell_verwaist_")
od = os.path.join(td, "modelle", "obj_test"); dd = os.path.join(td, "daten"); os.makedirs(os.path.join(od, "audit")); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(dd, "fassade"))
for f in FOTOS: open(os.path.join(od, "messprotokoll", f"K-{f}.json"), "w").write("{}")
op = os.path.join(od, "objekt.json"); json.dump(dict(generator="true", stl="nicht_da.stl"), open(op, "w"))
json.dump(dict(fassaden=[dict(id="f01", o=[10, 0, 0], d=[0, 1, 0], n=[1, 0, 0], u=[0, 10], fotos={f: dict(zellen=50 - i) for i, f in enumerate(FOTOS)})]),
          open(os.path.join(dd, "fassade", "fassaden.json"), "w"))
json.dump([dict(seite="wand", element="Band f01 z 17.18-17.56 m, u 0.45..2.33", quelle="tools/linien_bauteile.py: Fotokanten", z0=17.18, z1=17.56, u0=0.45, u1=2.33,
                gestalt_quelle=dict(id="fm:linien_bauteile:t", werkzeug="linien_bauteile", art="foto", n_fotos=11))], open(os.path.join(od, "elemente.json"), "w"))
json.dump(dict(haufen=[]), open(os.path.join(od, "audit", "koerper_auto.json"), "w"))
BBOX = "-9,-1,12,25,40"
Zn = ET.zonen_ableiten(od, dd, (-9, -1, 12, 25), 40.0); zb = next((z for z in Zn if z.startswith("band_f01")), None)
pruef(zb is not None, f"2a. Fixture: Bandzone abgeleitet ({sorted(Zn)})")
if zb:
    ga = dict(Zn[zb]["geo"]); ga["z0"] += 0.12; ga["z1"] += 0.12                       # alter Kasten desselben Bandes (anders vermessen -> anderer Name)
    gb = dict(Zn[zb]["geo"]); gb["z0"], gb["z1"] = 5.0, 5.3                            # Bauteil, das dieser Lauf nicht mehr baut
    alt, weg = "band_f01_z173-177", "balken_f01_z50-53"
    pr = lambda p: {f: dict(praez=round(p + 0.01 * (i % 3 - 1), 4), recall=round(p + 0.01 * (i % 3 - 1), 4)) for i, f in enumerate(FOTOS)}
    bp = os.path.join(od, "bestand", "endmodell_tor.json"); os.makedirs(os.path.dirname(bp))
    json.dump(dict(zonen={n_: dict(f1={f: 0.9 for f in FOTOS}, pr={f: [0.9, 0.9] for f in FOTOS}, fotos=FOTOS, geo=g_) for n_, g_ in ((alt, ga), (weg, gb))}), open(bp, "w"))
    mp = os.path.join(td, "m.json"); json.dump(dict(teile={zb: pr(0.7), alt: pr(0.5), weg: pr(0.5)}), open(mp, "w")); out = io.StringIO()
    with contextlib.redirect_stdout(out): rc = ET.main([op, "--daten", dd, "--bbox=" + BBOX, "--messung", mp, "--modus", "melden"])
    J = json.load(open(os.path.join(od, "audit", "endmodell_tor.json"))); o_ = out.getvalue()
    va, vb = (J["zonen"].get(alt) or {}).get("verwaist") or {}, (J["zonen"].get(weg) or {}).get("verwaist") or {}
    pruef(va.get("art") == "nachfolger" and va.get("nachfolger") == zb and vb.get("art") == "ohne", f"2b. Feld 'verwaist' je Zone ({va.get('art')}/{va.get('nachfolger')}, {vb.get('art')})")
    pruef(f"ENDMODELL VERWAIST: {alt}: kein Element" in o_ and f"ENDMODELL VERWAIST: {weg}: kein Element" in o_ and set(J.get("verwaist") or {}) == {alt, weg},
          "2c. Zeilen 'ENDMODELL VERWAIST' (an roten Zonen) + Bericht-Feld 'verwaist'")
    pruef(any(r.startswith(alt) and "RUECKSCHRITT" in r for r in J["rot"]) and any(r.startswith(weg) and "RUECKSCHRITT" in r for r in J["rot"])
          and any(r.startswith(alt) for r in J["verschlechtert"]), f"2d. URTEIL UNVERAENDERT: beide Rueckschritte bleiben rot/verschlechtert ({J['rot']})")
    pruef(zb not in (J.get("verwaist") or {}), "2e. GEGENPROBE: die abgeleitete Zone selbst ist nicht verwaist")
print("ERGEBNIS:", "OK" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
