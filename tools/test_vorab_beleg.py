#!/usr/bin/env python3
"""test_vorab_beleg.py (09.12.2026): nur OFFENE/in_arbeit-Befunde schuetzen einen Kurzketten-Lauf vor dem Loeschen (vorab_tor.beleg_texte).
Anlass: jede Namens-Erwaehnung (auch erledigte Befunde, Uebergabe) schuetzte alle alten Laeufe -> nichts loeschbar, Kette wartete nachts auf 'Ja'."""
import importlib.util, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # pfade.temp_ordner (09.12.: Temp auf der Datenplatte, test_temp_ordner)
D = os.path.dirname(os.path.abspath(__file__)); fehler = 0
def pruef(ok, t):
    global fehler; print(("ok   " if ok else "FAIL ") + t); fehler += 0 if ok else 1
tmp = __import__("pfade").temp_ordner("test_vorab_beleg_"); f = os.path.join(tmp, "b.json")
json.dump({"befunde": [dict(id="A", status="offen", beleg="/x/kurz_20261201_000001/b.jpg"),
                       dict(id="B", status="in_arbeit", beleg="/x/kurz_20261201_000002/b.jpg"),
                       dict(id="C", status="gebaut", beleg="/x/kurz_20261201_000003/b.jpg"),
                       dict(id="D", status="widerlegt", beleg="/x/kurz_20261201_000004/b.jpg")]}, open(f, "w"))
os.environ["VORAB_BEFUNDE"] = f; os.environ.pop("VORAB_REF", None)
sp = importlib.util.spec_from_file_location("vorab_tor", os.path.join(D, "vorab_tor.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
t = " ".join(m.beleg_texte().values())
pruef("kurz_20261201_000001" in t and "kurz_20261201_000002" in t, "offen + in_arbeit schuetzen")
pruef("kurz_20261201_000003" not in t and "kurz_20261201_000004" not in t, "gebaut/widerlegt schuetzen NICHT")
open(f, "w").write("{kaputt"); t = " ".join(m.beleg_texte().values())
pruef("kaputt" in t, "unlesbare Befunddatei -> vorsichtig: ganze Datei als Bezug")

# WER161 (09.12.2026) SCHUTZLUECKE: vorab_tor raeumen loeschte kurz_20261208_211125 (15:49) und kurz_20261209_024352 (16:30), obwohl der Befund KET144
# (in_arbeit seit 00:51) sie seit 02:43 bzw. 03:59 als 'Bestand 211125' und '011134/024352' nannte (aufgeraeumt.log). Klasse: Lauf in KURZFORM (HHMMSS,
# Datum_HHMMSS) genannt, der Schutz suchte nur den vollen Ordnernamen. Dazu: Laeufe, aus denen der Finder-Bezug (bestand/finder_bezug.json) stammt.
# Echte Befundtexte (Auszuege woertlich aus tools/befunde_status.json 09.12.).
kk = os.path.join(tmp, "kk"); best = os.path.join(tmp, "modelle", "obj", "bestand"); os.makedirs(best)
echt = [dict(id="KET144", status="in_arbeit", beleg="", verlauf=[
            "2026-12-09T02:43+01:00 in_arbeit->in_arbeit int1209c (main ohne 897+448, mit Dach-Fix + GPU-Traufe) kurz_20261209_021114: 19 Regionen / 853 m = exakt Stand 211125, A 11, B 0, C 24",
            "2026-12-09T03:59+01:00 in_arbeit->in_arbeit ... gemischt fenster_ortho*/oeffnungen/rueckwand/ortsteine aus dem Stufen-Cache 07.12., 011134/024352 rechnen frisch."]),
        dict(id="WER161", status="offen", text="SCHUTZLUECKE: Belegslaeufe offener Befunde (kurz_* 125459/134837/142513, KET147) wurden von vorab_tor/Aufraeumen geloescht"),
        dict(id="KET147", status="in_arbeit", beleg="MIT Lot-Korrektur kurz_20261209_125459 = 41 Regionen/5313 m; fairer Bestand main kurz_20261209_121041 = 19/849 m"),
        dict(id="ALT1", status="gebaut", beleg="Stand 100500 und kurz_20261209_100600")]
json.dump({"befunde": echt}, open(f, "w"))
json.dump(dict(quelle=kk + "/obj/kurz_20261209_204451/finder/liste/abweichungen.json", lauf="kurz_20261209_204451", restkarte={}), open(os.path.join(best, "finder_bezug.json"), "w"))
geschuetzt = ["kurz_20261208_211125", "kurz_20261209_011134", "kurz_20261209_024352", "kurz_20261209_121041", "kurz_20261209_125459", "kurz_20261209_134837",
              "kurz_20261209_142513", "kurz_20261209_204451"]
frei = ["kurz_20261208_101010", "kurz_20261209_100500", "kurz_20261209_100600", "kurz_20261209_090000", "kurz_20261209_021115"]   # Nullkontrolle
for n in geschuetzt + frei + ["kurz_20261210_000001", "kurz_20261210_000002", "kurz_20261210_000003"]: os.makedirs(os.path.join(kk, "obj", n, "repo"))
os.environ.update(VORAB_KK_WURZEL=kk, VORAB_BESTAND=os.path.join(tmp, "modelle", "*", "bestand"), VORAB_PS=os.path.join(tmp, "ps_leer"))
open(os.environ["VORAB_PS"], "w").write("")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
K = {k["name"]: k["schutz"] for k in m.kandidaten("obj", behalten=3)}
for n in geschuetzt: pruef(K.get(n, "").startswith("Beleg"), f"WER161 geschuetzt {n}: {K.get(n)!r}")
for n in frei: pruef(K.get(n) == "", f"Nullkontrolle frei {n}: {K.get(n)!r}")
pruef("finder_bezug.json" in K.get("kurz_20261209_204451", ""), "Bezugslauf des Finder-Bezugs geschuetzt (Grund nennt finder_bezug.json)")
print("ERGEBNIS: " + ("GRUEN" if not fehler else f"ROT ({fehler})")); sys.exit(1 if fehler else 0)
