# Nachzentrieren der Ecken-Peilung (14.12.2026, Zweig peilung-nachzentrieren-1214, Planschritt G1)

Verwandt: `tools/ecken_peilung.py` (Schalter), `tools/test_ecken_nachzentrieren.py`, Messung `Doku/projekt/pipeline/peilung_kette_ursache_1214/README.md`, Zufallsstellen `Doku/projekt/pipeline/ecken_zufall_1213/`.
Vorab-Regeln (vor dem Auswerten committet): `regel_stabil.md`. Rohdaten: `ergebnis.json`; Skripte `skripte/` (probe.py, auswerten.py, bild.py); Bild `streuung_ecken.jpg`.

## URTEIL: Peilung als Gestaltquelle zu unsicher (T2 nicht erfuellt). Schalter bleibt AUS, kein Merge-Vorschlag.
Der Schalter funktioniert wie gedacht (T1, T3 gruen), reicht aber nicht: die Ecke haengt von der Fotoauswahl ab, nicht nur vom Fenster.

## Was gebaut ist
- `ecken_peilung.peilen(..., nachzentrieren=None)`; Schalter `NACHZENTRIEREN` (Standard AUS; CLI `--nachzentrieren`; Umgebung `ECKEN_NACHZENTRIEREN=1`). Nur wenn der Punkt des ersten Durchgangs
  AUSSERHALB des Fensters liegt (Grund "Punkt ausserhalb des Suchfensters"), aber <= 1,5 x Radius (Ellipsoid-Norm): zweiter Durchgang mit Fenstermitte = erster Punkt. Gueltig nur, wenn der zweite
  Durchgang gueltig ist (inkl. ZUFALL_Z_MIN) UND denselben Punkt liefert (< 0,1 m). Kein dritter Durchgang. Ausgabe bei AN: Schluessel `nachzentrieren` (erster/zweiter Durchgang, Norm, Abstand).
- Schwellen `NACHZ_AUSSEN_MAX` 1,5 und `NACHZ_ABST_M` 0,1 im Register (Klasse B; "aus denselben Daten = Arbeitswert").

## FEHLER / Grenzen zuerst
- Stabilitaet bei zufaelligen Fototeilmengen ist SCHLECHT: Kette-L und Kette-R sowie alle 6 echten Stellen sind bei 24/40/60 Fotos (je 5 Teilmengen) in 0-20 % der Faelle gueltig
  (nur echt_R und echt_SCHLITZ bei 40 Fotos je 1 von 5). Hauptgrund "mehrdeutig" (zweite Hypothese mit 12-17 Fotos an anderer Stelle), dazu "Zufallsecke moeglich" und "ausserhalb Fenster".
- Nachzentrieren aendert die Gueltigkeit der Teilmengen NICHT (an = aus bei allen 8 Stellen x 3 Fotozahlen), es wurde in 7 von 120 Laeufen ausgeloest, der zweite Durchgang war jedes Mal ungueltig
  (5 x "mehrdeutig", 2 x "Zufallsecke moeglich").
- Streuung ALLER gepeilten Punkte (gueltig oder nicht; Wurzel mittlere quadr. Abw. vom Median, 3D): Kette-L 0,45 / 0,42 / 0,48 m, Kette-R 0,35 / 0,44 / 0,38 m (24 / 40 / 60 Fotos), echt_L 0,46 / 0,28 / 0,33,
  echt_R 0,16 / 0,35 / 0,30. Mehr Fotos macht es NICHT stabiler (T2a verlangt <= 0,10 m bei 60 Fotos). Streuung nur der gueltigen Punkte nicht berechenbar (0-1 gueltiger Punkt je Zelle).
- Zufallsprobe 27 Nullstellen (null_wand00-17, null_dach00-07, null_rot_alt; Standard-Fotowahl): 24 Fotos faelschlich gueltig AUS 2/27 (7,4 %: wand04 z 7,96, wand14 z 5,86) -> AN 3/27 (11,1 %): wand11
  kommt hinzu (z 9,85 nach Nachzentrieren); 60 Fotos 0/27 -> 0/27. T2c "<= vorher + 1 Stelle" formal erfuellt (2 -> 3), aber das Nachzentrieren erzeugt in 1 von 4 ausgeloesten Nullfaellen
  eine gueltige Scheinecke; wegen z 9,85 (> echte Ecken 5,1-8,9) ist die Zufallsschwelle hier KEIN Schutz.
  ANNAHME: die 2 schon vorher gueltigen Nullstellen bei 24 Fotos sind Zufallsecken (kein Modell-Ecke), wie in ecken-zufall-1213 bestimmt.

## Das Positive (deterministische Standard-Fotowahl, Kette-Hypothese, `skripte/probe.py null kette_X`)
- L, 60 Fotos: AUS ungueltig ("ausserhalb Fenster", Norm 1,007), AN gueltig (-0,118 / 21,419 / 11,837, z 5,82, zweiter Durchgang 0,011 m vom ersten) - bestaetigt die Erwartung der Messung 14.12.
- L, 24 Fotos (Wert der Kette): AN bleibt ungueltig ("Zufallsecke moeglich", n 4, z 3,27; falscher Punkt 0,87/21,34). R: in beiden gueltig (24: 3,107/21,442/11,745; 60: 3,369/21,505/11,844), B: ungueltig (mehrdeutig).
- Die gepeilten Ecken L sind je nach Fotozahl um ca. 0,4 m verschoben (Kette 24: nicht gueltig, 60 mit AN: -0,118/21,419; die Messung 14.12. nannte 0,035/21,727 fuer 24 Fotos bei echt13).

## Tore
- T1: Schalter AUS identisch zur Basis: `cmp` der Peilungs-JSON B/L/R (Kette-Hypothese, 60 Fotos) identisch; `tools/test_ecken_peilung.py` 0 Fehler.
- T2: NICHT erfuellt (a: Streuung 0,38 m bei 60 Fotos gegen <= 0,10; b: Gueltig-Anteil 0 % bei L/R gegen >= 80 %; c: formal erfuellt, aber siehe wand11).
- T3: `tools/test_ecken_nachzentrieren.py` erst rot (ohne Schalter: "unexpected keyword argument"), dann gruen (A1-A3, N1-N3); Test in `tools/schnelltest.sh`; `baum_erzeugen.py` gelaufen; `test_schwellen_beleg` gruen.
  Schnelltest-Ergebnis: siehe Bericht (Logzeile unten).

## Was eine Aenderung von max_fotos auf 60 bewirken wuerde (NICHT geaendert, nur gemeldet)
Mit der deterministischen Fotowahl: L 24 ungueltig -> 60 ungueltig (AUS) bzw. gueltig (nur mit Schalter AN); R und B unveraendert. Mit zufaelligen Teilmengen (diese Probe) aendert die Fotozahl die Stabilitaet nicht
(0/5 gueltig bei L und R fuer 24, 40 und 60). Der Anstieg 24 -> 60 hilft also nur in der festen Fan-Auswahl, nicht in der Sache. Vorher als gepaarte Messung (Klasse 5 der klassen-absicherung) pruefen.

## Nicht geprueft
- Zufallsteilmengen sind ohne Richtungsfach-Balance gezogen (nur Standort-Dedup DOPPEL_M); die feste Fan-Auswahl bevorzugt grosse Fenster/nahe Fotos und ist deshalb besser. Eine Teilmengen-Probe MIT Fan-Balance
  (Zufall nur innerhalb der Faecher) wurde nicht gerechnet (ANNAHME: schwaecher streuend, aber nicht <= 0,10 m).
- Verdeckungswahl (`--verdeckung`), Codex-Marken-Tor an den Punkten, Aenderung am gebauten STL, Kette/Finder/anschlussdach_mass (nicht angefasst), B (First) ueberall mehrdeutig, kein Schnelltest-Vergleich der ganzen Kette.
- Haupt-Streuungsursache ("mehrdeutig": zweite Hypothese an anderer Stelle mit 12-17 Fotos) ist nicht untersucht; vermutlich echte parallele Kanten (Stein-Putz-Kante vs Traufanschluss, siehe ZWEIT_ANTEIL).
