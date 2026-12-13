# Ecken-Peilung: Richtungs-Konsistenz + Verdeckungsprobe (`ecken-richtung-1213`, 13.12.2026, Plan F)

Vorgaenger: `../ecken_zufall_1213/README.md` (z-Gegenprobe trennt nur 0,18, AUC 0,79). Werkzeug `tools/ecken_peilung.py`, Messung `tools/versuche/ecken_richtung_1213/`.
Kein Eingriff in `anschlussdach_mass.py`, Finder oder Kette. Codex-Marken nie Eingabe.

## Ergebnis: Richtungs-Konsistenz trennt NICHT (negativ). Nicht einbinden.
- Neu in `ecken_peilung.py` (Schalter `RICHTUNG_PRUEFEN`, Standard AUS, alter Pfad unveraendert): `kantenrichtungen` (zwei Gradient-Hauptrichtungen im Ring 6-20 px je zustimmendem Foto),
  `kantenebene` (Ebene Kamera + Bildlinie), `richtungs_konsistenz` (RANSAC ueber Fotopaare: 3D-Richtung D1 = Ebenenschnitt, D2 mit >= 20 Grad Abstand und je Foto der ANDEREN Ebene; Mass n_beide = Fotos,
  deren zwei Ebenen zu D1 UND D2 passen, rms = Restfehler), `verdeckt_frei` (Strahl Kamera -> Punkt gegen das Modell-STL, Toleranz = Fensterradius, `peilen(..., modell=)` weist n_frei aus).
- Schwellen aus Haelfte A + 6 echten Ecken (Register, Commit f7f5dd311 VOR dem Holdout-Blick): tol 3 Grad (tol 6: AUC 0,65, tol 3: 0,68), n_beide >= 5.
- Messdaten: `messung_tol3.jsonl` (Standard), `messung_roh.jsonl` (tol 6), Bild `bild_richtung_null_vs_echt.jpg` (Balken n_beide je Stelle, gruen echt, rot Null A, orange Null B).

## Zahlen (n_beide = Fotos mit beiden 3D-Richtungen konsistent, alle zustimmenden Fotos)
- echt B/L/R/Schlitz/M0/M1 = 2/5/3/2/4/3. Null A max 4 (wand06, wand14). Null B max 5 (wand11 = Wandgemaelde, wand15). AUC alle 6 echt vs Null A **0,68** (alt z: 0,79), vs Null B **0,64**, vs A+B 0,66.
- Mit Verdeckungsprobe (nur freie Fotos): AUC A 0,54, B 0,76, A+B 0,65. Freie Fotos: Modell-Ecken M0/M1 0 und 1 (liegen im Modell), Nullstellen oft 0-1 (Punkt sitzt auf der Modellflaeche, Toleranz 0,6 m), echte Ecken B 6, L 12, R 11, Schlitz 12, Null wand11 17, wand04 8.
  Die Verdeckung loest das Problem nicht: sie entfernt vor allem Fotos der Nullstellen UND der Modell-Ecken (beides zeigt dann nichts mehr), echte Eckfotos bleiben.
- Ursache: Der Strukturtensor-/Gradientenring liest am Eckkandidaten zwei Richtungen aus jeweils nur 6-20 px Umgebung (Fugen, Putzkanten, Textur), die mit je ~3 Grad Toleranz bei ~10 Fotos zufaellig zu zwei 3D-Richtungen passen;
  echte Ecken scheitern an Verzeichnung/Perspektive, wenn beide Kanten im Bild < 30 Grad auseinander liegen (Synthetik: 4 von 6 Fotos konsistent, nicht 6) und an Eckfotos mit nur EINER sichtbaren Kante.

## Tore (vorab, nicht nachjustiert)
- T1 Nullstellen ungueltig OHNE "mehrdeutig": **ROT**. Mit alleiniger Richtungsschwelle n_beide >= 5 waeren null_wand11 und null_wand15 (Holdout B) gueltig (alle Fotos); null_wand04 (A) 3 -> ungueltig, alte rote Stelle 2 -> ungueltig. Nur der alte Pfad (mehrdeutig/z) haelt sie ungueltig.
- T2 echte Ecken L/R/Schlitz gueltig, First nicht schlechter: **ROT** (nur L erreicht 5; R 3, Schlitz 2, First 2). Codex-Tor unveraendert vom Vorgaenger (Positionspfad unveraendert, Punkte der 33 Stellen identisch): First 13,8 (<= 17,3), links 7,3 (<= 22,3), rechts 7,0 (<= 18,6), Schlitz 6,9 (<= 15) px.
- T3 AUC >= 0,9 ueber 6 echte gegen Null A UND B: **ROT** (0,68 / 0,64). Ueberlappung siehe Bild: ehrlich **nicht trennbar** mit dieser Groesse.
- T4 `tools/test_ecken_peilung.py` R1-R4 (R1 Zufallsecke aus zwei nicht zusammengehoerigen Kanten: ungueltig n_beide 2; R2 echte Ecke S1 n_beide 4 > 2; R3 Schalter aus; R4 Verdeckung): gruen (0 Fehler);
  vorher rot: ohne Pruefung (Schalter aus) bleibt die Zufallsecke R1 gueltig bzw. fehlen die Funktionen (AttributeError auf dem Vorgaengerstand). `test_schwellen_beleg` gruen. Schnelltest: siehe Bericht.

## Grenzen / ANNAHMEN
- ANNAHME: M0/M1 (Modell-Ecken ohne Marken) sind echte Ecken; liegen sie im Modell, ist ihre Wahrheit selbst modellabhaengig.
- ANNAHME: die Verdeckungsprobe prueft am verfeinerten Punkt (nicht schon beim Laden der Fotos), Toleranz = Fensterradius (max(rh, rv)).
- Nicht geprueft: Kantenrichtung aus laengeren Kantenstuecken (Linienfit statt 20-px-Ring), Richtungen aus dem Wandbild, Kombination z x n_beide als Zwei-Merkmal-Trennung (nur 6 echte, Ueberanpassung), andere Objekte.
- Empfehlung: NICHT einbinden. Naechster Hebel (Vorschlag): Kantenrichtung je Foto aus einem Linienfit entlang der Kante (>= 60 px) statt Ring, dann erst die 3D-Konsistenz; oder mehr echte Ecken mit belegter Wahrheit (statt 6) vor jeder weiteren Schwelle.
