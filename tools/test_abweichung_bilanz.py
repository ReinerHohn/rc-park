#!/usr/bin/env python3
"""test_abweichung_bilanz.py - Konvergenz-Messgroesse, Fleck-Abgleich ueber Laeufe, Paketbildung, erschoepfte Pakete von tools/abweichung_bilanz.py
(05.12.2026, Methode "Abweichungsfinder ist der Motor der Schleife"). Attrappen-abweichungen.json, keine Kette. < 2 s. Python: Standardbibliothek."""
import os, sys, json, importlib, hashlib
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
F = 0
def pruef(ok, t):
    global F
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F += 1

import pfade
tmp = pfade.temp_ordner("test_abweichung_bilanz")
os.environ["AUTO_SCHLEIFE_AUS"] = os.path.join(tmp, "aus")
try: import abweichung_bilanz as AB
except ImportError as e: print(f"FEHLER abweichung_bilanz fehlt: {e}"); print("test_abweichung_bilanz: 1 Fehler"); sys.exit(1)
importlib.reload(AB)
AB.RAUSCHEN = os.path.join(tmp, "kein_rauschband.json")      # alte Faelle: Band 0 (laut im Text), unabhaengig von der echten Nullkontrolle
K = {"BUENDEL_M": 0.8, "MIN_FOTOS": 3}

def fl(i, art, m, s, seite="Ost", fotos=("a", "b", "c"), halb=0.2):
    return dict(id=i, art=art, mitte=list(m), kasten=[[x - halb for x in m], [x + halb for x in m]], schwere=s, seite=seite, fotos=list(fotos),
                n_fotos=len(fotos), quote=0.8, abweichung_m=0.3, bild=f"/nirgends/b{i:03d}.jpg")

def schreibe(name, befunde, konst=K, abdeckung=()):
    p = os.path.join(tmp, name); json.dump(dict(konstanten=konst, fotos_gemessen=10, befunde=befunde, abdeckung=list(abdeckung)), open(p, "w")); return p

# Lauf A: zwei Flecken gleicher Familie dicht (ein Paket), ein ferner Fleck ohne Bauteil, ein 'ungeprueft' (zaehlt nicht zur Schwere)
A_ = [fl(1, "fehlt_kante", (0, 0, 10), 3.0, fotos=("a", "b", "c", "d")), fl(2, "fehlt_umriss", (0, 0.9, 10), 1.0),
      fl(3, "zuviel_kante", (5, 5, 20), 2.0, seite="Nord"), fl(4, "versetzt", (9, 0, 2), 0.5, seite="West"),
      dict(id=5, art="ungeprueft", element="x", mitte=[0, 0, 0], schwere=0.0)]
pa = schreibe("a.json", A_, abdeckung=[dict(element="wand_gross", messflaeche_m2=50, befunde=[1, 3]), dict(element="fenster_klein", messflaeche_m2=2, befunde=[1])])
EA = AB.fortschreiben("obj", "L1", pa)
b = EA["bilanz"]
pruef(abs(b["summe_schwere"] - 6.5) < 1e-6 and b["n_flecken"] == 4 and b["ungeprueft"] == 1, f"Bilanz: Summe Schwere ohne 'ungeprueft' ({b['summe_schwere']}, {b['n_flecken']}, ungeprueft {b['ungeprueft']})")
pruef(b["je_art"]["fehlt_kante"]["n"] == 1 and b["je_seite"]["Ost"]["n"] == 2 and abs(b["je_seite"]["Ost"]["schwere"] - 4.0) < 1e-6, "Bilanz je Art und je Seite")
pruef(EA["konvergenz_ok"] is None and EA["vorlauf"] is None, "erster Lauf: kein Urteil (kein Vorlauf), nie still gruen")
P = EA["pakete"]
pruef(len(P) == 3 and P[0]["schwere"] == 4.0 and sorted(f["id"] for f in P[0]["flecken"]) == [1, 2], f"Paket: fehlt_kante + fehlt_umriss dicht -> ein Paket, nach Schwere zuerst ({[p['id'] for p in P]})")
pruef(P[0]["element"] == "fenster_klein", f"Element = kleinstes Element der Abdeckungskarte ({P[0]['element']})")
pruef(P[0]["fotos"][0] == "a" and P[0]["n_fotos"] == 4, "Paket-Fotos nach Haeufigkeit, Vereinigung")
ohne = [p for p in P if p["leit_spur"] == "L1#4"][0]
pruef(ohne["element"] is None and ohne["ohne_bauteil"], "Fleck OHNE Bauteil bleibt gueltiges Paket (fehlende Geometrie)")
pruef(all(p["leit_spur"].startswith("L1#") for p in P), "Spur-id = Lauf#id der ersten Sichtung")

# Lauf B: #1 leicht verschoben (gleich), #3 weg (verschwunden), neuer Fleck, #2 gleich; Schwere sinkt
B_ = [fl(11, "fehlt_kante", (0.3, 0, 10.2), 2.0, fotos=("a", "b", "c", "d")), fl(12, "fehlt_umriss", (0, 0.8, 10), 1.0),
      fl(13, "zuviel_umriss", (0, 0, 30), 0.4, seite="Sued"), fl(14, "versetzt", (9.1, 0, 2), 0.5, seite="West")]
EB = AB.fortschreiben("obj", "L2", schreibe("b.json", B_))
ab = EB["abgleich"]
pruef(ab["gleich"] == 3 and ab["neu"] == 1 and ab["verschwunden"] == 1 and ab["verschwunden_spuren"] == ["L1#3"], f"Abgleich gleich/neu/verschwunden ({ab})")
spur = {f["leit_spur"] for f in EB["pakete"]}
pruef("L1#1" in spur and "L2#13" in spur, f"Spur bleibt ueber Laeufe, neuer Fleck neue Spur ({sorted(spur)})")
pruef(EB["konvergenz_ok"] is True and EB["vorlauf"] == "L1", f"Konvergenz besser: {EB['konvergenz']}")
pruef([p for p in EB["pakete"] if p["leit_spur"] == "L1#1"][0]["laeufe_gesehen"] == 2, "Paket zaehlt Laeufe gesehen")

# Abgleich: andere Art am selben Ort ist NICHT derselbe Fleck; Abstand > BUENDEL_M auch nicht; grosser Fleck mit Kasten wandert mit
x = [fl(1, "fehlt_kante", (0, 0, 0), 1)]
pruef(AB.abgleich(x, [fl(2, "zuviel_kante", (0, 0, 0), 1)], 0.8)[0] == [], "Abgleich: Art muss gleich sein")
pruef(AB.abgleich(x, [fl(2, "fehlt_kante", (0, 0, 0.9), 1)], 0.8)[0] == [], "Abgleich: 0,9 m > BUENDEL_M 0,8 -> nicht gleich")
g1, g2 = fl(1, "fehlt_umriss", (0, 0, 0), 1, halb=5), fl(2, "fehlt_umriss", (0, 0, 2), 1, halb=5)
pruef(len(AB.abgleich([g1], [g2], 0.8)[0]) == 1, "Abgleich: grosse Flecken gegenseitig im Kasten -> gleich")

# Lauf C: Schwere steigt -> schlechter; gleiche Datei wie Vorlauf -> nicht frisch
C_ = B_ + [fl(15, "zuviel_kante", (3, 3, 3), 5.0)]
pc = schreibe("c.json", C_); EC = AB.fortschreiben("obj", "L3", pc)
pruef(EC["konvergenz_ok"] is False and "SCHLECHTER" in EC["konvergenz"], f"Konvergenz schlechter erkannt ({EC['konvergenz']})")
ED = AB.fortschreiben("obj", "L4", pc)
with open(pc, "rb") as f:
    digest = hashlib.sha256(f.read()).hexdigest()
falsch = AB.fortschreiben("obj", "falsch", pc, erwarteter_hash="0" * 64)
pruef("fehler" in falsch and "falsch" not in AB.verlauf_text("obj"),
      "Fremde Finder-Datei wird vor dem Verlaufseintrag abgelehnt")
AB.fortschreiben("identisch", "alt", pc)
belegt = AB.fortschreiben("identisch", "I1", pc, erwarteter_hash=digest)
pruef(belegt["vorlauf"] is None, "Belegte Messreihe uebernimmt keine Altlast ohne Herkunftsnachweis")
kopie = AB.fortschreiben("identisch", "I2", pc, erwarteter_hash=digest)
pruef(kopie["frisch"] and kopie["vorlauf"] == "I1", "Belegte Wiederholungsmessung darf bytegleich sein")
AB.fortschreiben("bestand", "gruen", pc, erwarteter_hash=digest, ketten_rc=0)
diagnose = AB.fortschreiben("bestand", "rot", pc, erwarteter_hash=digest, ketten_rc=6)
ohne_band = AB.fortschreiben("bestand", "ohne_band", pc, erwarteter_hash=digest, ketten_rc=0)
pruef(ohne_band["urteil_grund"] == "rauschband", "Produktiver Vergleich braucht ein passendes Rauschband")
danach = AB.fortschreiben("bestand", "ohne_band", pc, erwarteter_hash=digest, ketten_rc=0,
                          band=dict(summe_schwere=0.0, rest_mittel_m=0.0))
pruef(diagnose["konvergenz_urteil"] is None and diagnose["pakete"],
      "Bestandsrueckschritt liefert Arbeitspakete ohne Konvergenzurteil")
pruef(danach["vorlauf"] == "rot" and danach["vergleichslauf"] == "gruen"
      and danach["konvergenz_urteil"] == "gleich",
      "Nach Bestandsrueckschritt: Fleckspur bleibt, Vergleich gegen letzten bestandenen Lauf")
with open(pc, "rb") as f:
    mehr_fotos = json.load(f)
mehr_fotos["rest_je_foto"] = {"neu": {"rest_m": 0.1}}
mehr_pfad = os.path.join(tmp, "mehr_fotos.json")
with open(mehr_pfad, "w") as f:
    json.dump(mehr_fotos, f)
with open(mehr_pfad, "rb") as f:
    mehr_digest = hashlib.sha256(f.read()).hexdigest()
bruch = AB.fortschreiben("bestand", "mehr_fotos", mehr_pfad, erwarteter_hash=mehr_digest, ketten_rc=0)
pruef(bruch["urteil_grund"] == "bruch" and bruch["konvergenz_urteil"] is None,
      "Geaenderter Fotosatz: keine Fortschrittsaussage aus anderer Abdeckung")
pruef(ED["frisch"] is False, "gleiche abweichungen.json wie Vorlauf -> nicht frisch (Finder lief nicht)")
EC2 = AB.fortschreiben("obj", "L3", pc)
V = [json.loads(z)["lauf"] for z in open(os.path.join(AB.verlauf_dir("obj"), "verlauf.jsonl"))]
pruef(V == ["L1", "L2", "L3", "L4"] and EC2["vorlauf"] == "L2" and EC2["konvergenz_ok"] is False, f"Fortschreiben idempotent je Lauf, Platz + Vorlauf bleiben ({V}, Vorlauf {EC2['vorlauf']})")
try: AB.fortschreiben("obj", "L9", schreibe("ohne.json", B_, konst={})); pruef(False, "ohne Finder-Konstanten: laut abbrechen")
except ValueError: pruef(True, "ohne Finder-Konstanten: laut abbrechen (kein eigener Radius)")
pruef(AB.konvergenz_urteil(dict(EB["bilanz"]), dict(EB["bilanz"], konstanten={"BUENDEL_M": 1.0}))[0] is None, "andere Finder-Konstanten -> kein Urteil")

# Erschoepft: Leitspur 2 Laeufe mit Agent -> Paket ruht, steht am Ende
AB.versuch_eintragen("obj", ["L1#1"], "L2"); AB.versuch_eintragen("obj", ["L1#1"], "L3")
EE = AB.fortschreiben("obj", "L5", schreibe("e.json", B_ + [fl(16, "fehlt_kante", (20, 20, 20), 0.1)]))
p1 = [p for p in EE["pakete"] if p["leit_spur"] == "L1#1"][0]
pruef(p1["erschoepft"] and EE["pakete"][-1] is p1, "2x versuchtes Paket ist erschoepft und steht hinten")
t = AB.verlauf_text("obj")
pruef("L5" in t and "Schwere" in t and "verschwunden" in t, "Verlaufstext je Lauf fuer den Bericht")

# ---- 05.12. abends: EHRLICHES KONVERGENZMASS (Methoden-Review Punkt 2): Strafe ungeprueft, fester Fotosatz gepaart, BRUCH, Messgeraet, Rauschband
band = dict(summe_schwere=1.0, rest_mittel_m=0.01)
json.dump(dict(datum="test", finder_version="v1", band=band), open(os.path.join(tmp, "band.json"), "w"))
AB.RAUSCHEN = os.path.join(tmp, "band.json")
def rj(werte, kh=None):
    return {k: dict(rest_m=v, kam_hash=(kh or {}).get(k, "h" + k)) for k, v in werte.items()}
def lauf(name, befunde, rest, version="v1", abd=(), kh=None):
    p = os.path.join(tmp, name + ".json")
    json.dump(dict(konstanten=K, finder_version=version, fotos_gemessen=len(rest), befunde=befunde, abdeckung=list(abd), rest_je_foto=rj(rest, kh), rest_kappe_m=4.0), open(p, "w"))
    return p
R0 = {"a": 0.30, "b": 0.30, "c": 0.30, "d": 0.30, "e": 0.30, "f": 0.30, "g": 0.30}
el = [dict(element="haube", messflaeche_m2=3, befunde=[1]), dict(element="wand", messflaeche_m2=40, befunde=[2])]
X1 = [fl(1, "fehlt_umriss", (0, 0, 20), 3.0), fl(2, "fehlt_kante", (5, 0, 5), 0.5)]
E1 = AB.fortschreiben("ob2", "M1", lauf("m1", X1, R0, abd=el))
pruef(E1["fotosatz"] == sorted(R0) and E1["finder_version"] == "v1", f"erster Lauf der Epoche legt den festen Fotosatz fest ({E1['fotosatz']})")
# M2: Haube weggelassen -> ihre Flecken weg, Element 'ungeprueft'. Summe Schwere faellt 3.5 -> 0.5, bewertet NICHT (Strafe >= Vorlauf-Schwere 3.0)
X2 = [fl(2, "fehlt_kante", (5, 0, 5), 0.5), dict(id=3, art="ungeprueft", element="haube", mitte=[0, 0, 20], schwere=0.0)]
E2 = AB.fortschreiben("ob2", "M2", lauf("m2", X2, R0, abd=el))
b2 = E2["bilanz"]
pruef(b2["summe_schwere"] == 0.5 and b2["strafe_je_element"].get("haube") == 3.0 and b2["summe_bewertet"] >= E1["bilanz"]["summe_bewertet"],
      f"ungeprueft mit Strafe: Weglassen senkt die bewertete Summe nicht ({E1['bilanz']['summe_bewertet']} -> {b2['summe_bewertet']}, Strafe {b2['strafe_je_element']})")
pruef(E2["konvergenz_urteil"] != "besser", f"Weglassen ist kein Fortschritt ({E2['konvergenz_urteil']}: {E2['konvergenz'][:120]})")
# M3: neues Foto h dazu (nicht im Satz, zaehlt nicht), Satzfoto c fehlt -> LAUT + Strafe Kappe -> schlechter
R3 = dict(R0, h=0.0); R3["c"] = None
E3 = AB.fortschreiben("ob2", "M3", lauf("m3", X2, R3, abd=el))
pruef(E3["satz_fehlt"] == ["c"] and "SATZFOTO FEHLT" in E3["konvergenz"] and E3["konvergenz_urteil"] == "schlechter" and E3["konvergenz_ok"] is False,
      f"fehlendes Satzfoto laut + Strafe ({E3['satz_fehlt']}, {E3['konvergenz_urteil']})")
pruef(E3["fotosatz"] == sorted(R0), "Fotosatz bleibt fest (neues Foto h kommt nicht hinein)")
# M4: Restwert gerichtet besser (alle 7 Satzfotos -0,05) bei Schwere im Band -> besser
R4 = {k: 0.25 for k in R0}
E4 = AB.fortschreiben("ob2", "M4", lauf("m4", X2, R4, abd=el))
pruef(E4["konvergenz_urteil"] == "besser" and E4["konvergenz_ok"] is True, f"gerichtet besserer Restwert -> besser ({E4['konvergenz'][:160]})")
# M5: Schwere steigt INNERHALB des Bands (+0,6 <= 1,0), Restwert gleich -> gleich (frueher Toleranz 0: schlechter)
X5 = X2 + [fl(9, "zuviel_kante", (9, 9, 9), 0.6)]
E5 = AB.fortschreiben("ob2", "M5", lauf("m5", X5, R4, abd=el))
pruef(E5["konvergenz_urteil"] == "gleich" and E5["konvergenz_ok"] is True, f"Anstieg im Rauschband = gleich, nicht schlechter ({E5['konvergenz'][:140]})")
# M6: Schwere steigt AUSSERHALB (+2,5) -> schlechter
E6 = AB.fortschreiben("ob2", "M6", lauf("m6", X5 + [fl(10, "zuviel_kante", (12, 9, 9), 2.5)], R4, abd=el))
pruef(E6["konvergenz_urteil"] == "schlechter" and E6["konvergenz_ok"] is False, f"Anstieg ausserhalb des Bands -> schlechter ({E6['konvergenz'][:120]})")
# M7: ungerichtete Kleinaenderung (3 Fotos besser, 4 schlechter, Mittel > Band) -> Vorzeichentest -> gleich
R7 = dict(R4, a=0.15, b=0.15, c=0.15, d=0.35, e=0.35, f=0.35, g=0.36)
E7 = AB.fortschreiben("ob2", "M7", lauf("m7", X5 + [fl(10, "zuviel_kante", (12, 9, 9), 2.5)], R7, abd=el))
pruef(E7["konvergenz_urteil"] == "gleich", f"ungerichtete Restwert-Aenderung = Rauschen ({E7['konvergenz'][:200]})")
# M8: neues SfM (Kamera von a geaendert) -> BRUCH, kein Urteil, neue Epoche
E8 = AB.fortschreiben("ob2", "M8", lauf("m8", X2, R4, abd=el, kh={"a": "NEU"}))
pruef(E8["konvergenz_urteil"] is None and "BRUCH" in E8["konvergenz"] and E8["konvergenz_ok"] is None, f"neues SfM -> BRUCH ({E8['konvergenz'][:100]})")
# M9: anderer Finder -> Messgeraet geaendert, ausdruecklich im Verlauf; mit nachgemessenem Vorlauf (gleiche Version) -> Urteil
E9 = AB.fortschreiben("ob2", "M9", lauf("m9", X2, R4, version="v2", kh={"a": "NEU"}))
pruef(E9["konvergenz_urteil"] is None and E9["messgeraet_geaendert"] and "MESSGERAET GEAENDERT v1 -> v2" in E9["konvergenz"], f"Finder gewechselt -> Messgeraet geaendert ({E9['konvergenz'][:80]})")
nachg = lauf("m8_v2", X2 + [fl(11, "zuviel_kante", (12, 9, 9), 2.5)], R4, version="v2", kh={"a": "NEU"})
E9b = AB.fortschreiben("ob2", "M9", lauf("m9", X2, R4, version="v2", kh={"a": "NEU"}), vorlauf_json=nachg)
pruef(E9b["konvergenz_urteil"] == "besser" and E9b["vorlauf_nachgemessen"] and not E9b["messgeraet_geaendert"], f"Vorlauf mit neuem Finder nachgemessen -> Urteil ({E9b['konvergenz'][:100]})")
V2 = [json.loads(z) for z in open(os.path.join(AB.verlauf_dir("ob2"), "verlauf.jsonl"))]
pruef(all(e.get("finder_version") for e in V2), "finder_version steht in jedem Verlaufseintrag")
pruef(AB.vorzeichen_p(7, 0) < 0.05 and AB.vorzeichen_p(3, 4) > 0.5 and AB.vorzeichen_p(0, 0) == 1.0, "Vorzeichentest exakt")
print(f"test_abweichung_bilanz: {F} Fehler"); sys.exit(1 if F else 0)
