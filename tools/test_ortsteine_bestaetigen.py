#!/usr/bin/env python3
"""test_ortsteine_bestaetigen.py - ortsteine.bestaetigen: Sichtanteil eines Fotos relativ zu den Zellen, die die KARTE kennt (Fleck 1204j#4, 05.12.2026).
Anlass: Abweichungsfinder Lauf auto12050327, Fleck 'versetzt' Ost z 34 (S 6,6, 58/58 Fotos): Ostwand f02 (Schattenwand) zeigt an der NO-Ecke klar Ortsteine
z 27,6-34,7 (Wandbild), die Kante wurde mit 'Formfamilie nur in 0 ausgerichteten Einzelfotos bestaetigt' verworfen, obwohl 15+ Fotos mit Einigkeit 0,8-0,96 und
Stein-IoU 0,6-0,9 uebereinstimmen. Ursache (Klasse): bestaetigen verlangte, dass Foto UND Karte >= min_sicht der GANZEN Zone kennen - kennt die Karte selbst nur
~53 % der Zone (Schatten = dunkel-unbunt = unbekannt, Fenster, Ergaenzungsluecken), erreicht kein Foto die Schwelle -> jede solche Kante wird nie gebaut.
Synthetisch (Zelle 5 cm): Zonenstreifen 2,5 m, Stein 1 m an der Kante, Putz dahinter, die Karte kennt nur 44 % der Zone (Rest unbekannt).
  1. 4 deckungsgleiche Fotos -> 4 Bestaetigungen (rot vor dem Fix: 0).
  2. Gegenprobe fremde Putzwand (kein Stein) -> 0.
  3. Gegenprobe Foto sieht nur 20 % der von der Karte gekannten Zellen -> zaehlt nicht.
  4. Karte kennt die ganze Zone (alter Normalfall) -> unveraendert 4.
  5. karte_ergaenzen: Mosaik HAT Daten, Klasse aber unbekannt (Schatten: dunkel-unbunt) -> Klasse aus >= 3 ausgerichteten Einzelfotos mit Mehrheit; die Farbe
     (hell/rgb) bleibt vom Mosaik (sonst Fugenprofil aus Fremdfoto). Vorher nur Zellen OHNE Mosaikdaten -> Schattenkante f01 'ende' z 8,7-32,7 nie erkannt.
  6. Gegenprobe: nur 2 Einzelfotos -> Zelle bleibt unbekannt; Fotos uneinig -> bleibt unbekannt.
Aufruf: ~/.venvs/rcpark/bin/python -I tools/test_ortsteine_bestaetigen.py   (< 2 s, CPU)
"""
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ortsteine as O

n_ok = 0


def ok(b, t):
    global n_ok
    if not b: print("FEHLER:", t); sys.exit(1)
    n_ok += 1; print("    ok", t)


H, W = 160, 80; STEIN = (150, 72, 50); PUTZ = (222, 222, 220)
cols = np.arange(0, 50)                                  # Zonenstreifen 2,5 m ab der Kante (Spalte 0)


def foto(stein_bis=20, daten=None):
    a = np.zeros((H, W, 3), np.uint8); a[:, :] = PUTZ; a[:, :stein_bis] = STEIN
    a += np.random.default_rng(stein_bis).integers(0, 6, a.shape).astype(np.uint8)    # Rauschen (Otsu braucht Streuung)
    if daten is not None: a[~daten] = 0
    return dict(rgb=a, dy=0, dx=0, datei="syn.png")


def karte(bekannt_bis):
    kl = np.zeros((H, W), np.uint8); kl[:, :20] = 1; kl[:, 20:] = 2; kl[:, bekannt_bis:] = 0
    return kl


zone = [(10, 150, cols)]
gut = [foto() for _ in range(4)]
kl44 = karte(22)                                          # Karte kennt 22 von 50 Spalten = 44 % der Zone
print("1. Karte kennt nur 44 % der Zone, 4 Fotos stimmen ueberein")
n = O.bestaetigen(gut, kl44, zone)[0]
ok(n == 4, f"4 uebereinstimmende Fotos bestaetigen (ist {n}) - Sichtanteil relativ zu den von der Karte gekannten Zellen")
print("2. Gegenprobe fremde Putzwand")
n = O.bestaetigen([foto(stein_bis=0) for _ in range(4)], kl44, zone)[0]
ok(n == 0, f"Putzwand ohne Stein bestaetigt nicht (ist {n})")
print("3. Gegenprobe Foto sieht nur 20 % der gekannten Zellen")
d = np.zeros((H, W), bool); d[10:38, :] = True                 # 28 von 140 Zonenzeilen
n = O.bestaetigen([foto(daten=d) for _ in range(4)], kl44, zone)[0]
ok(n == 0, f"zu wenig gesehen zaehlt nicht (ist {n})")
print("4. Karte kennt die ganze Zone (Normalfall)")
n = O.bestaetigen(gut, karte(W), zone)[0]
ok(n == 4, f"unveraendert 4 (ist {n})")
print("5. karte_ergaenzen fuellt 'unbekannt trotz Daten' (Schatten)")
kl = karte(W); kl[40:120, :20] = 0                         # Steinstreifen im Schatten: Daten da, Klasse unbekannt
daten = np.ones((H, W), bool); rahmen = np.ones((H, W), bool)
rgb = np.full((H, W, 3), 60, np.uint8); hell = rgb.mean(2)
einz = [dict(kl=karte(W), rgb=foto()["rgb"], dy=0, dx=0, einig=0.9) for _ in range(3)]
k2, h2, r2, neu = O.karte_ergaenzen(kl, hell.copy(), rgb.copy(), daten, rahmen, einz)
ok((k2[40:120, :20] == 1).all() and neu[40:120, :20].all(), f"Schattenzellen aus 3 Fotos als Stein ergaenzt (Anteil {(k2[40:120, :20] == 1).mean():.2f})")
ok((r2 == rgb).all() and (h2 == hell).all(), "Farbe/Helligkeit bleibt vom Mosaik, wo es Daten hat")
print("6. Gegenproben karte_ergaenzen")
k3, _, _, _ = O.karte_ergaenzen(kl, hell.copy(), rgb.copy(), daten, rahmen, einz[:2])
ok((k3[40:120, :20] == 0).all(), "nur 2 Einzelfotos: bleibt unbekannt")
uneinig = einz[:2] + [dict(kl=karte(W) * 0 + 2, rgb=foto(0)["rgb"], dy=0, dx=0, einig=0.9) for _ in range(2)]
k4, _, _, _ = O.karte_ergaenzen(kl, hell.copy(), rgb.copy(), daten, rahmen, uneinig)
ok((k4[40:120, :20] == 0).all(), "2 Stein gegen 2 Putz (keine Mehrheit >= 0,7): bleibt unbekannt")
print(f"ALLE {n_ok} PRUEFUNGEN BESTANDEN")
