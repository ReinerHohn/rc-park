#!/usr/bin/env python3
"""test_stand_huelle.py - EINGEFROREN IST EINGEFROREN: ein Stand darf nicht still an Live-Dateien ausserhalb haengen (29.11.2026, synthetisch, CPU, < 5 s).
Verwandt/Vorlaeufer: tools/test_teilbau_in_objekt.py (Verknuepfung statt Kopie), tools/test_bauteil_schleife.py (Guard/Code-Stand).
ANLASS: stand_20261129_032940/daten/ebenen/ebenen.json -> /media/oem/scan/rc-park_daten/<ziel>/ebenen/<id>/sweep.npz (Live), Lauf 1129b ueberschrieb sie, Pod fehlten sie.
  1. ROTE PROBE alter Stand (Ordner kopiert, Verweise nicht umgeschrieben): pruefen rc 5, 'abgebildet' nennt ebenen.json -> Live-sweep; lauf VERWEIGERT 'NICHT GESCHLOSSEN'.
  2. einfrieren neu: pruefen rc 0 'Stand ist geschlossen'; ebenen.json zeigt in den Stand; kleine Aussendatei kopiert, grosse/Foto mit Fingerabdruck;
     nach dem Laufende geaenderte Aussendatei NICHT uebernommen (laute Zeile).
  3. Live-sweep danach ueberschrieben (Lauf 1129b): bestand_tor.kameras_je_ebene liest am Stand die EINGEFRORENEN 3 Fotos, nicht die 5 der Live-Datei.
  4. Teilbau-Kopie (ueberlagerung): ebenen.json zeigt in die Kopie <aus>/daten, nicht in den Stand; Leser liest die Kopie (Kopie geaendert -> Leser sieht es).
  5. Foto ausserhalb geaendert -> pruefen rc 5 (Fingerabdruck geaendert); npz-Textfeld mit Live-Pfad wird umgeschrieben.
  6. (01.12.2026, Kurzkette verweigerte frisch eingefrorenen stand_20261130_175459: 2470 Aussenverweise in aussen/.../vorpruefung.json, quarantaene/sammlung.json)
     VERWEISE ZWEITER ORDNUNG: eine nach aussen/ KOPIERTE Datei verweist selbst nach aussen (Live-video_frames, Foto, Ordner, weitere kleine Datei) -> einfrieren
     muss bis zum Fixpunkt schliessen, der frische Stand besteht die eigene Pruefung (Teil von 2.); ROTE PROBE: Foto zweiter Ordnung geaendert -> rc 5;
     einfrieren eines Standes, der nach schliessen offen bleibt -> VERWEIGERT (nicht 'EINGEFROREN' mit rc 0).
  7. (01.12.2026, Kurzkette 1201j/k: stand_20261201_050348 69 'fest' geaendert) AUSGABEBILDER (audit*/abweichungen*) sind keine Fotos -> kopieren; Alt-Stand:
     ueberschriebenes Ausgabebild 'veraltet' -> schliessen biegt laut ins Leere, unveraendertes wird kopiert; Foto bleibt fest (ROTE PROBE: Foto geaendert -> offen).
Rote Probe gegen den alten Code: RCPARK_TEST_BS=<alte bauteil_schleife.py> (z. B. git show HEAD~1:tools/bauteil_schleife.py > /x/bs_alt.py).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_stand_huelle.py
"""
import os, sys, json, io, contextlib, time, shutil, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"; os.environ.pop("RCPARK_TEILBAU", None)
import numpy as np
import stand_huelle as SH
if os.environ.get("RCPARK_TEST_BS"):
    sp = importlib.util.spec_from_file_location("bauteil_schleife", os.environ["RCPARK_TEST_BS"]); BS = importlib.util.module_from_spec(sp); sp.loader.exec_module(BS)
else: import bauteil_schleife as BS
import bestand_tor as BT
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

def still(f, *a, **k):
    o = io.StringIO()
    with contextlib.redirect_stdout(o): r = f(*a, **k)
    return r, o.getvalue()

def pruefen_rc(sd):
    r, out = still(BS.main, ["pruefen", sd]); return r, out

td = temp_ordner("test_stand_huelle_")
ZIEL = "sh_obj"
# Live-Daten + Repo wie nach einem vollen Lauf
D = os.path.join(td, "daten", ZIEL); R = os.path.join(td, "repo"); Z = os.path.join(R, "modelle", ZIEL)
for d_ in (os.path.join(D, "ebenen", "w0"), os.path.join(D, "fassade"), os.path.join(D, "pipe"), os.path.join(Z, "audit"), os.path.join(R, "modelle", "stl"), os.path.join(R, "tools")):
    os.makedirs(d_, exist_ok=True)
np.savez(os.path.join(D, "ebenen", "w0", "sweep.npz"), fotos=np.array(["a.jpg", "b.jpg", "c.jpg"]), ref=np.array([0, 1, 2]))
json.dump(dict(quelle="q", ebenen=[dict(id="w0", sweep=os.path.join(D, "ebenen", "w0", "sweep.npz"))]), open(os.path.join(D, "ebenen", "ebenen.json"), "w"))
json.dump(dict(fassaden=[]), open(os.path.join(D, "fassade", "fassaden.json"), "w"))
np.savez(os.path.join(D, "fassade", "wand.npz"), quelle=np.array([os.path.join(D, "ebenen", "w0", "sweep.npz")]), z=np.zeros(3))
AUSSEN = os.path.join(td, "cache"); os.makedirs(AUSSEN)
klein = os.path.join(AUSSEN, "bezug.npz"); np.savez(klein, x=np.arange(10))
gross = os.path.join(AUSSEN, "wolke.npy"); np.save(gross, np.zeros(400000))          # 3,2 MB > Kopiergrenze (Stand ~ wenige kB)
spaet = os.path.join(AUSSEN, "spaet.json"); json.dump({}, open(spaet, "w"))
FOTOS = os.path.join(td, "fotoarchiv"); os.makedirs(FOTOS); foto = os.path.join(FOTOS, "p1.jpg"); open(foto, "wb").write(b"\xff\xd8" + b"x" * 100)
# 6. zweite Ordnung: kleine Aussendatei (wie vorpruefung.json) verweist auf Live-video_frames, Foto, Ordner und eine weitere kleine Aussendatei
os.makedirs(os.path.join(D, "video_frames", "v1")); vf = os.path.join(D, "video_frames", "v1", "vf_000.jpg"); open(vf, "wb").write(b"\xff\xd8vf")
foto2 = os.path.join(FOTOS, "p2.jpg"); open(foto2, "wb").write(b"\xff\xd8" + b"y" * 50)
ORD2 = os.path.join(td, "fremdordner"); os.makedirs(ORD2); open(os.path.join(ORD2, "m.txt"), "w").write("m")
tief = os.path.join(AUSSEN, "tief.json"); json.dump(dict(foto=foto2), open(tief, "w"))
vorp = os.path.join(AUSSEN, "vorpruefung.json"); json.dump(dict(bilder=[vf, foto2], ordner=ORD2, weiter=tief), open(vorp, "w"))
json.dump(dict(name=ZIEL, stl=f"modelle/stl/{ZIEL}_1-87.stl", generator="true"), open(os.path.join(Z, "objekt.json"), "w"))
json.dump(dict(vorpruefung=vorp, bezug=klein, wolke=gross, spaet=spaet, bild=os.path.join(Z, "audit", "b.png"), log="Zeile mit /pfad/drin nicht gelesen"), open(os.path.join(Z, "audit", "tor.json"), "w"))
open(os.path.join(R, "modelle", "stl", f"{ZIEL}_1-87.stl"), "wb").write(b"solid x\nendsolid x\n"); open(os.path.join(R, "modelle", f"{ZIEL}_gen.py"), "w").write("# gen\n")
open(os.path.join(R, "tools", "gesamtkette.py"), "w").write("def main():\n    if dran('bauplan'):\n        bauen(B, 'bauen_mit_bauplan', z, log)\n")
os.makedirs(os.path.join(D, "kanten", "bilder")); os.symlink(foto, os.path.join(D, "kanten", "bilder", "p1.jpg"))
t_s = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 120)); t_e = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 60))
json.dump(dict(quelle="q", schritte=[dict(stufe="LAUF_START", ok=True, zeit=t_s, ab="bauen", bis="vergleich"), dict(stufe="bauen_mit_bauplan", ok=True, rc=0, sekunden=150)],
               lauf_ergebnis=dict(zeit=t_e, rc=0, abbruch="")), open(os.path.join(D, "gesamtkette_bericht.json"), "w"))
for p_ in (klein, gross, foto, vorp, tief, foto2, vf, os.path.join(D, "ebenen", "w0", "sweep.npz")): os.utime(p_, (time.time() - 300, time.time() - 300))   # vor dem Laufende
W = os.path.join(td, "w")

# 1. ROTE PROBE: alter Stand (so fror einfrieren bis 29.11. ein: Ordner kopiert, Verweise unveraendert)
SA = os.path.join(W, ZIEL, "stand_alt"); shutil.copytree(D, os.path.join(SA, "daten"), symlinks=True); shutil.copytree(Z, os.path.join(SA, "repo", "modelle", ZIEL))
os.makedirs(os.path.join(SA, "repo", "modelle", "stl"))
json.dump(dict(ziel=ZIEL, repo=R, daten=D, stl=f"modelle/stl/{ZIEL}_1-87.stl", lauf_start=t_s, lauf_ende=t_e, stufen={}), open(os.path.join(SA, "stand.json"), "w"))
rc, out = pruefen_rc(SA)
pruef(rc == 5 and "NICHT GESCHLOSSEN" in out and "abgebildet" in out and "ebenen.json -> " + os.path.join(D, "ebenen", "w0", "sweep.npz") in out,
      f"1. ROTE PROBE alter Stand: pruefen rc {rc}, nennt ebenen.json -> Live-sweep ({out.splitlines()[0] if out else 'leer'})")
try: still(BS.lauf, ZIEL, "uhr", SA, W); pruef(False, "1. ROTE PROBE lauf auf offenem Stand NICHT verweigert")
except Exception as e: pruef(isinstance(e, BS.Verweigert) and "NICHT GESCHLOSSEN" in str(e), f"1. lauf auf offenem Stand VERWEIGERT ({type(e).__name__}: {str(e)[:90]})")

# 2. einfrieren (neu): Stand geschlossen
time.sleep(0.01); json.dump({"neu": 1}, open(spaet, "w"))                                # nach dem Laufende geaendert
try: sd, out_e = still(BS.einfrieren, ZIEL, R, W, daten=D)
except Exception as e: pruef(False, f"2. einfrieren: {type(e).__name__}: {e}"); sd, out_e = "", ""
rc, out = pruefen_rc(sd)
pruef(rc == 0 and out.startswith("Stand ist geschlossen"), f"2. einfrieren neu -> pruefen rc {rc}: {out.strip()[:120]}")
ej = json.load(open(os.path.join(sd, "daten", "ebenen", "ebenen.json")))
pruef(ej["ebenen"][0]["sweep"] == os.path.join(sd, "daten", "ebenen", "w0", "sweep.npz"), f"2. ebenen.json zeigt in den Stand ({ej['ebenen'][0]['sweep']})")
tj = json.load(open(os.path.join(sd, "repo", "modelle", ZIEL, "audit", "tor.json")))
pruef(tj["bezug"] == SH.aussen_ziel(sd, klein) and os.path.exists(tj["bezug"]), "2. kleine Aussendatei nach <stand>/aussen kopiert + umgeschrieben")
AJ = json.load(open(os.path.join(sd, "aussen.json")))
pruef(tj["wolke"] == gross and gross in AJ["fest"] and gross in AJ["zu_gross_nicht_kopiert"], "2. grosse Aussendatei (> Kopiergrenze) NICHT kopiert, Fingerabdruck")
pruef(tj["spaet"] == SH.aussen_ziel(sd, spaet) and not os.path.exists(tj["spaet"]) and spaet in AJ["nach_laufende_nicht_uebernommen"] and "NACH dem Laufende" in out_e,
      "2. nach dem Laufende geaenderte Aussendatei NICHT uebernommen, laute Zeile")
pruef(tj["bild"] == os.path.join(sd, "repo", "modelle", ZIEL, "audit", "b.png") and tj["log"].startswith("Zeile mit"), "2. Objektordner-Pfad abgebildet, Logzeile unberuehrt")
with np.load(os.path.join(sd, "daten", "fassade", "wand.npz")) as z_: q_ = str(z_["quelle"][0])
pruef(q_ == os.path.join(sd, "daten", "ebenen", "w0", "sweep.npz"), f"2. npz-Textfeld umgeschrieben ({q_})")
pruef(not any(".tmp" in v for v in AJ["kopiert"].values()), "2. keine .tmp-Pfade im Stand")

vj = json.load(open(os.path.join(sd, "aussen", vorp.lstrip("/"))))
pruef(vj["bilder"][0] in (os.path.join(sd, "daten", "video_frames", "v1", "vf_000.jpg"), vf) and vj["weiter"] == SH.aussen_ziel(sd, tief) and os.path.exists(vj["weiter"]),
      f"6. Aussenkopie zweiter Ordnung umgeschrieben (video_frames -> Stand-Verknuepfung, weitere Aussendatei kopiert): {vj['bilder'][0][len(td):]}, {vj['weiter'][len(td):]}")
pruef(foto2 in AJ["fest"] and ORD2 in AJ["fest"], "6. Foto + Ordner zweiter Ordnung mit Fingerabdruck in aussen.json")

# 3. Lauf 1129b ueberschreibt die Live-sweep -> Stand liest weiter die eingefrorene
np.savez(os.path.join(D, "ebenen", "w0", "sweep.npz"), fotos=np.array(["a", "b", "c", "d", "e"]), ref=np.array([0, 1, 2, 3, 4]))
_, _, info = BT.kameras_je_ebene(os.path.join(sd, "daten", "ebenen", "ebenen.json"), None)
_, _, info_alt = BT.kameras_je_ebene(os.path.join(SA, "daten", "ebenen", "ebenen.json"), None)
pruef(info.get("w0:kameras") == 3 and info_alt.get("w0:kameras") == 5, f"3. Leser am Stand: {info.get('w0:kameras')} Fotos (eingefroren 3); alter Stand las Live {info_alt.get('w0:kameras')}")

# 4. Teilbau-Kopie liest die Kopie
AUS = os.path.join(W, ZIEL, "teil_probe"); os.makedirs(AUS); BS.ueberlagerung(sd, AUS, ZIEL, R, code_tools=HIER)
ej2 = json.load(open(os.path.join(AUS, "daten", "ebenen", "ebenen.json")))
pruef(ej2["ebenen"][0]["sweep"] == os.path.join(AUS, "daten", "ebenen", "w0", "sweep.npz"), f"4. Teilbau-ebenen.json zeigt in die Kopie ({ej2['ebenen'][0]['sweep'][len(td):]})")
np.savez(os.path.join(AUS, "daten", "ebenen", "w0", "sweep.npz"), fotos=np.array(["a", "b"]), ref=np.array([0, 1]))
_, _, info2 = BT.kameras_je_ebene(os.path.join(AUS, "daten", "ebenen", "ebenen.json"), None)
pruef(info2.get("w0:kameras") == 2, f"4. Leser im Teilbau liest die Kopie (2 Fotos nach Aenderung der Kopie, ist {info2.get('w0:kameras')})")
tj2 = json.load(open(os.path.join(AUS, "repo", "modelle", ZIEL, "audit", "tor.json")))
pruef(tj2["bild"].startswith(AUS + os.sep), "4. Objektordner-Verweis der Teilbau-Kopie zeigt in die Kopie")
pruef(tj2["bezug"] == SH.aussen_ziel(AUS, klein) and os.path.exists(tj2["bezug"]), "4. Aussen-Kopie (Cache) der Teilbau-Kopie zeigt in <aus>/aussen, nicht in den Stand")

# 5. Foto ausserhalb geaendert -> nicht mehr geschlossen
open(foto, "ab").write(b"neu")
rc, out = pruefen_rc(sd)
pruef(rc == 5 and "fest" in out and "p1.jpg" in out, f"5. Foto ausserhalb geaendert -> pruefen rc {rc} (Fingerabdruck)")

# 6. ROTE PROBE: Foto zweiter Ordnung geaendert -> nicht geschlossen (Pruefung NICHT gelockert)
open(foto, "wb").write(b"\xff\xd8" + b"x" * 100)   # 5. zuruecknehmen ist nicht noetig - nur p2 aendern und p2 im Text suchen
open(foto2, "ab").write(b"neu")
rc, out = pruefen_rc(sd)
pruef(rc == 5 and "p2.jpg" in out, f"6. ROTE PROBE Foto zweiter Ordnung geaendert -> pruefen rc {rc}")
# 6. einfrieren, das nach schliessen offen bleibt -> VERWEIGERT
alt_hs = BS.huelle_schliessen
BS.huelle_schliessen = lambda *a, **k: (["STAND NICHT GESCHLOSSEN: 1 Aussenverweise"], [dict(datei="x.json", quelle="json", pfad="/x", art="ordner", groesse=0)])
os.remove(os.path.join(D, "gesamtkette_bericht.json"))
t_s2 = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 50)); t_e2 = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 40))
json.dump(dict(quelle="q", schritte=[dict(stufe="LAUF_START", ok=True, zeit=t_s2, ab="bauen", bis="vergleich"), dict(stufe="bauen_mit_bauplan", ok=True, rc=0, sekunden=10)],
               lauf_ergebnis=dict(zeit=t_e2, rc=0, abbruch="")), open(os.path.join(D, "gesamtkette_bericht.json"), "w"))
try: still(BS.einfrieren, ZIEL, R, W, daten=D); pruef(False, "6. ROTE PROBE einfrieren mit offenem Stand NICHT verweigert (meldet EINGEFROREN)")
except Exception as e: pruef(isinstance(e, BS.Verweigert) and "NICHT GESCHLOSSEN" in str(e), f"6. einfrieren mit offenem Stand VERWEIGERT ({type(e).__name__}: {str(e)[:80]})")
finally: BS.huelle_schliessen = alt_hs

# 7. (01.12.2026, Kurzkette 1201j/k VERWEIGERT stand_20261201_050348: 69 'fest' mit geaendertem Fingerabdruck auf merge_probe34/.../audit/*.png,
#    <daten>/abweichungen/kette/bilder/*.jpg) AUSGABEBILDER sind keine Fotos: ein spaeterer Lauf schreibt sie an Ort neu.
S7 = os.path.join(td, "stand7"); os.makedirs(os.path.join(S7, "daten"))
AP = os.path.join(td, "merge_probe9", "modelle", ZIEL, "audit"); os.makedirs(AP); AB = os.path.join(td, "live7", "abweichungen", "kette", "bilder"); os.makedirs(AB)
b_alt = os.path.join(AP, "foto_auftrag.png"); open(b_alt, "wb").write(b"png1"); b_gleich = os.path.join(AB, "b001.jpg"); open(b_gleich, "wb").write(b"\xff\xd8b1")
f7 = os.path.join(FOTOS, "p7.jpg"); open(f7, "wb").write(b"\xff\xd8" + b"z" * 30)
json.dump(dict(bilder=[b_alt, b_gleich], foto=f7), open(os.path.join(S7, "daten", "bericht.json"), "w"))
pruef(not SH.ist_foto(b_alt) and not SH.ist_foto(b_gleich) and SH.ist_foto(f7), "7. Ausgabebild (audit*/abweichungen*) ist kein Foto, Foto bleibt Foto")
A7, _ = SH.aussenverweise(S7); art7 = {os.path.basename(a["pfad"]): a["art"] for a in A7}
pruef(art7.get("foto_auftrag.png") == "kopieren" and art7.get("b001.jpg") == "kopieren" and art7.get("p7.jpg") == "fest", f"7. neuer Stand: Ausgabebilder kopieren, Foto fest ({art7})")
# Alt-Stand wie vor dem Fix: alle drei als 'fest' festgehalten, danach ueberschreibt ein Lauf foto_auftrag.png
json.dump(dict(fest={p: SH.fingerabdruck(p) for p in (b_alt, b_gleich, f7)}), open(os.path.join(S7, "aussen.json"), "w"))
time.sleep(0.01); open(b_alt, "wb").write(b"png2-spaeterer-lauf")
A7, u7 = SH.aussenverweise(S7); art7 = {os.path.basename(a["pfad"]): a["art"] for a in A7}
pruef(art7.get("foto_auftrag.png") == "veraltet" and art7.get("b001.jpg") == "kopieren" and art7.get("p7.jpg") == "fest" and bool(SH.offen(A7, u7)),
      f"7. Alt-Stand: ueberschriebenes Ausgabebild 'veraltet' (offen), unveraendertes 'kopieren', Foto fest ({art7})")
z7, of7 = SH.schliessen(S7)
b7 = json.load(open(os.path.join(S7, "daten", "bericht.json"))); aj7 = json.load(open(os.path.join(S7, "aussen.json")))
pruef(not of7 and b7["bilder"][0] == SH.aussen_ziel(S7, b_alt) and not os.path.exists(b7["bilder"][0]), f"7. schliessen: veraltetes Ausgabebild NICHT aus heutiger Lage, Verweis ins Leere unter aussen/ (offen {len(of7)})")
pruef(b7["bilder"][1] == SH.aussen_ziel(S7, b_gleich) and open(b7["bilder"][1], "rb").read() == b"\xff\xd8b1", "7. schliessen: unveraendertes Ausgabebild kopiert")
pruef(b7["foto"] == f7 and f7 in aj7["fest"] and b_alt not in aj7["fest"] and b_gleich not in aj7["fest"] and b_alt in aj7["nach_laufende_nicht_uebernommen"],
      "7. Foto bleibt fest (Fingerabdruck), Ausgabebilder raus aus 'fest', veraltetes laut in aussen.json")
open(b_alt, "wb").write(b"png3"); open(b_gleich, "wb").write(b"neu")
A7, u7 = SH.aussenverweise(S7); pruef(not SH.offen(A7, u7), "7. weitere Laeufe ueberschreiben die Ausgabebilder -> Stand bleibt geschlossen")
open(f7, "ab").write(b"neu"); A7, u7 = SH.aussenverweise(S7)
pruef(bool(SH.offen(A7, u7)), "7. ROTE PROBE Pruefung nicht gelockert: Foto geaendert -> offen")

# 8. (02.12.2026, KET51) Verweis auf die WURZEL eines git-Arbeitsbaums ("wurzel": ...) ist Buchfuehrung, keine Eingabe: Stand bleibt nach einem Commit geschlossen
R8 = os.path.join(td, "repo8"); os.makedirs(os.path.join(R8, ".git")); os.makedirs(os.path.join(R8, "modelle")); d8 = os.path.join(R8, "modelle", "a.json"); open(d8, "w").write("{}")
S8 = os.path.join(td, "stand8"); os.makedirs(os.path.join(S8, "daten"))
json.dump(dict(wurzel=R8, eingabe=d8), open(os.path.join(S8, "daten", "bestand.json"), "w"))
json.dump(dict(fest={R8: SH.fingerabdruck(R8), d8: SH.fingerabdruck(d8)}), open(os.path.join(S8, "aussen.json"), "w"))     # wie stand_20261201_221443
time.sleep(0.01); open(os.path.join(R8, "neu.txt"), "w").write("commit im Hauptordner")
A8, u8 = SH.aussenverweise(S8); art8 = {a["pfad"]: a["art"] for a in A8}
pruef(art8.get(R8) == "repo_wurzel" and not SH.offen(A8, u8), f"8. Repo-Wurzel geaendert (neuer Commit) -> Stand bleibt geschlossen ({art8})")
time.sleep(0.01); open(d8, "w").write('{"x": 1}'); A8, u8 = SH.aussenverweise(S8)
pruef(bool(SH.offen(A8, u8)), "8. ROTE PROBE: Datei UNTER der Wurzel geaendert -> offen (nur genau die Wurzel ist ausgenommen)")
shutil.rmtree(os.path.join(R8, ".git")); A8, u8 = SH.aussenverweise(S8)
pruef({a["pfad"]: a["art"] for a in A8}.get(R8) != "repo_wurzel", "8. Ordner ohne .git ist keine Repo-Wurzel")

print(f"test_stand_huelle: {'ALLES OK' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
shutil.rmtree(td, ignore_errors=True)
sys.exit(1 if FEHLER else 0)
