# Kurzkette mit Anschlussdach-Schaltern AN (14.12.2026, Plan G1)

Zweig `kurzkette-anschluss-1214` (von origin/int-stein1212b, Commit 3d8032e02). Lauf `kurz_20261214_084218` (rc 5 ROT, 31,7 min, Kette 860 s), Job `kurz-anschluss1214`.
Schalter ANSCHLUSSDACH_ECKEN=1 + ANSCHLUSSDACH_OHNE_PROJEKTION=1 nur per `env` im Jobbefehl. Standard bleibt AUS.

## Ergebnis: Stufe baut NICHT (T1 rot)
- Stufe `bauplan_anschlussdach` laeuft in der Kurzkette (neue Stufe, wird abgeleitet) und die Schalter erreichen sie (Log: ECKEN-PEILUNG).
- Ecken-Peilung ungueltig: Fotowahl nur 24 Fotos (K-Dateien 1351, sehen das Fenster 720); Ecke L Zufallsecke (Zustimmung 4 Fotos, z 3,27 < 5,03) -> `anschlussdach.json` gueltig=false, nichts gebaut.
  Der Vorgaenger (anschluss-ohne-projektion-1214) peilte mit 60 Fotos aus Hypothese echt13; in der Kette waehlt die Kamerawahl 24. Ursache der kleineren Wahl offen.
- STL md5 identisch zum Vorlauf kurz_20261213_112515 (471235489b0f934b...). T3 (gepaart Finder) und T4 (Dach R Traufe im Bild) nicht messbar, da kein Dach.
- Nebenbefund: `tools/job_start.sh` reicht nur RCPARK_*-Variablen durch; ANSCHLUSSDACH_* kamen nur wegen `env ...` im Befehl an.

## Tore
- T2: Bestand-Tor: nur GEERBT fenster f03 (West) fehlt; f04 nicht gemeldet; 3 BESSER (oeffnung_bogen_f01, uhr_f00, vorbau_f00). Urteil: neu schlechter 0, geerbt 19, besser 3.
- ROT im Lauf: ERFINDUNG OHNE FOTOBELEG (Tordurchfahrt f00), MASSLISTE TOR (2 rot/48). Beides unabhaengig vom Dach (STL identisch zum Vorlauf).
- BAUWEISE 63/66 (Bezug, gleiche Zaehlregel) -> 63/67 (Nenner +1, x gleich).
- Finder-Arbeitsliste 130 Flecken (Log) bzw. 105 (urteil.md), Summe Schwere 54,31.

## Empfehlung
Schalter nicht einschalten. Naechster Schritt: Kamerawahl der Ecken-Peilung in der Kette (24 statt 60 Fotos) untersuchen; erst danach erneut Kurzkette.
