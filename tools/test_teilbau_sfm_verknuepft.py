#!/usr/bin/env python3
"""test_teilbau_sfm_verknuepft.py - Teilbau-/Kurzkette-Kopie: die nur VERKNUEPFTEN Eintraege (modelle/<ziel>/sfm = dichte Wolke) zeigen auf den Stand, nie auf
sich selbst (04.12.2026, TOR55), ohne GPU, < 2 s, synthetisch.

Anlass: In jeder Kurzkette (z. B. kurz_20261204_022405, _075143) war repo/modelle/schwabentor-1122/sfm eine Verknuepfung AUF SICH SELBST ('Zu viele Ebenen aus
symbolischen Links'): bauteil_schleife.ueberlagerung legte sie richtig auf den Stand, danach schrieb stand_huelle.umschreiben_in alle Verweise unter dem Stand-
Objektordner auf die Kopie um - auch diese. Folge: W (sfm/punkte_modell_<ziel>.npy) fehlte, gesamtkette ueberging still den ganzen Wolkenkoerper-Block
(bauplan_rund_umriss/rund_huelle/koerper_schleife ...) - eine Aenderung an Rundkoerper-Stufen war in der Kurzkette nie pruefbar (--stufen bauplan_rund_umriss lief nicht).
 1. ROTE PROBE: nach ueberlagerung() ist <aus>/repo/modelle/<ziel>/sfm lesbar, die Wolkendatei erreichbar, Ziel = sfm des Standes (nicht die Kopie selbst).
 2. Die eigentliche Kopie (objekt.json) liegt in der Kopie; der Stand bleibt unveraendert (sfm-Inhalt bitgleich)."""
import os, sys, json, hashlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"
os.environ.pop("RCPARK_TEILBAU", None)
import bauteil_schleife as BS
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

td = temp_ordner("test_teilbau_sfm_")
ZIEL = "tb_sfm"
SD = os.path.join(td, "w", ZIEL, "stand_1"); SZ = os.path.join(SD, "repo", "modelle", ZIEL)
os.makedirs(os.path.join(SZ, "sfm")); os.makedirs(os.path.join(SD, "repo", "modelle", "stl")); os.makedirs(os.path.join(SD, "daten"))
json.dump(dict(name=ZIEL, stl=f"modelle/stl/{ZIEL}_1-87.stl", generator="true", wolke=os.path.join(SZ, "sfm", f"punkte_modell_{ZIEL}.npy")), open(os.path.join(SZ, "objekt.json"), "w"))
W = os.path.join(SZ, "sfm", f"punkte_modell_{ZIEL}.npy"); open(W, "wb").write(b"\x93NUMPY-test-wolke"); h0 = hashlib.sha1(open(W, "rb").read()).hexdigest()
open(os.path.join(SD, "repo", "modelle", "stl", f"{ZIEL}_1-87.stl"), "wb").write(b"solid x\nendsolid x\n")
HAUPT = os.path.join(td, "haupt"); os.makedirs(os.path.join(HAUPT, "modelle", "stl"))
AUS = os.path.join(td, "w", ZIEL, "kurz_1"); os.makedirs(AUS)
R = BS.ueberlagerung(SD, AUS, ZIEL, HAUPT, code_tools=HIER)
L = os.path.join(R, "modelle", ZIEL, "sfm")
pruef(os.path.islink(L), "sfm der Kopie ist eine Verknuepfung (nur lesen, 390 MB nicht kopiert)")
ziel_ = os.readlink(L) if os.path.islink(L) else None
pruef(ziel_ is not None and os.path.normpath(ziel_) != os.path.normpath(L), f"ROTE PROBE sfm zeigt nicht auf sich selbst ({ziel_})")
pruef(os.path.exists(os.path.join(L, f"punkte_modell_{ZIEL}.npy")), "Wolkendatei W in der Kopie erreichbar (Wolkenkoerper-Block der Kette laeuft)")
pruef(os.path.realpath(L) == os.path.realpath(os.path.join(SZ, "sfm")), f"Ziel = sfm des Standes ({os.path.realpath(L)})")
pruef(os.path.realpath(os.path.join(R, "modelle", ZIEL, "objekt.json")).startswith(os.path.realpath(AUS) + os.sep), "objekt.json liegt in der Kopie (umgeschrieben, nicht verknuepft)")
pruef(hashlib.sha1(open(W, "rb").read()).hexdigest() == h0, "Stand unveraendert")
print(f"\n{'ALLE PRUEFUNGEN BESTANDEN' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
