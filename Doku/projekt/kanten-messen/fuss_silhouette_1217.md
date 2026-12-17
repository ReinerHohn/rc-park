# Fuss/Anlauf runder Koerper aus Foto-Silhouetten (P-W, 17.12.2026)

Anlass: Sichtpruefung 3D-Seite Stand k224400, Treppenturm-Fuss (Schwabentor rund0, Achse x 1,48 / y 22,81, r 1,665): Wolke und Fotos zeigen einen
ausladenden Fuss, das Modell hat einen glatten Zylinder bis z 0. Vorgeschichte M1 (`finder_fuss_koerper_1210.md`, S04-S04f).
Zweig `p-w-fuss-silhouette-1217`. Werkzeug `tools/fuss_aus_silhouette.py`, Test `tools/test_fuss_aus_silhouette.py` (Schnelltest). Belege/Bilder `/media/oem/rcdaten/tmp/pw_fuss_1217/` (foto_alt_neu.jpg, fuss.json, bau.json, echt.sh). MM86.

## Ursache als Klasse: "Fuss unter dem Messfenster"
- `rund_aus_umriss` misst das Drehprofil erst ab `kasten[2]` des Wolkenrest-Haufens (Wolke am Boden abgeschnitten): rund0 kasten z 1,0 -> erste
  Profilhoehe 1,25 m, Raster 0,5 m. `bauteile.schaft_aus_profil` zieht den ersten Radius bis z 0. Ein Fuss darunter wird nie gemessen und nie gebaut
  (STL k004231: Schnitt r 1,665 bei z 0,05 / 0,3 / 0,6 / 0,9 / 1,2 - glatt).
- Der Finder sieht es nicht: `fehlt_umriss` nur gegen Himmel, Kanten-Sweep verortet wandernde Silhouetten nicht (S04/S04b), es gibt keine Modellkante
  fuer `fehlt_kante`. Weitere Schwellen im Sweep = Sackgasse (S04c/S04f).

## Neuer Hebel (generisch fuer Drehkoerper)
Bei einem Drehkoerper ist der Silhouetten-Radius blickunabhaengig: je Foto/Seite/Hoehe Kontrast am Tangentenpunkt quer zur Wanderrichtung des Umrisses,
Kurve g(r) normiert, Abstimmung ueber alle Fotos (>= 3 einig, Tangenten in >= 3 Sektoren zu 45 Grad, Gipfel >= 1,5 x Median). Fuss = Sprungstelle
(Fuss-Niveau unten / Schaft r_ref im Bezugsband 2-3 m) mit Ausladung >= 0,07 m (0,8 mm H0). Vergleich mit dem Modell RELATIV (Foto-Fuss minus Foto-Schaft
gegen Modell-Fuss minus Modell-Schaft). Wolke/Modell nur Lage (Achse) und Boden. Gestalt nur aus den Fotokanten.
Kettenstufe `bauplan_fuss_silhouette` nach `rund_aus_huelle`: Standard MELDEN (`FUSS_FEHLT` / `FUSS_NICHT_MESSBAR` / `FUSS_EINSEITIG`,
`audit/fuss_silhouette.json`), bauen nur mit `RCPARK_FUSS_BAUEN=1` (`--uebernehmen` -> Fusshoehen vor das Profil, `schaft_aus_profil` baut sie).

## Messung am echten Lauf kurz_20261217_004231 (nur lesen, CPU, 27 s)
- 488 Kandidatenfotos, 80 gewaehlt (8 Sektoren), 1841 Beobachtungen. Profil: z 0,05-0,65 r 1,70-1,74 (8-12 einige Fotos je Hoehe), ab 0,75 r 1,60-1,62.
  Urteil fuss: Ausladung 0,085 m (1,0 mm H0), Hoehe 0,70 m (8 mm H0), 22 Fotos, Sektoren 0-4, 6, 7 -> Zeile FUSS_FEHLT.
- Einbau (Probe): Profil r 1,75-1,77 bis z 0,70, dann 1,665; manifold, genus 0, Volumen 103,17 -> 103,88 m3.
- GEPAART alt/neu (gleiche 409 Beobachtungen bis Fussoberkante, Fotokante am vorhergesagten Umriss): 0,242 -> 0,276, neu besser 41 %, schlechter 37 %.
- Bild Foto | alt | neu: der echte Fuss ist ein stetiger ANLAUF (unten deutlich breiter, ab ~0,7 m), die Messung liefert eine Stufe mit zu kleiner Ausladung.

## Runde 2 (17.12.2026, Zweig `p-w-fuss-profil-1217`): stetiges Profil statt Sprungstelle
Belege `/media/oem/rcdaten/tmp/pw_fuss_1217_r2/` (foto_alt_neu_konkav.jpg, foto_alt_neu_linear.jpg, lineal.jpg, fuss.json, echt.sh, bild_r2.py, lineal.py).
- Profil im 10-cm-Raster; je Hoehe SEKTOR-GLEICHGEWICHTETE Abstimmung (16 Faecher, jede Blickrichtung gleich), dann Median/MAD der einigen Einzelbestwerte,
  gilt nur mit >= 3 Fotos aus >= 3 Sektoren (`konsens`).
- Formfamilie AUS DEN DATEN (`fuss_bestimmen`): Zylinder / Stufe / konvex (p 0,5) / linear / konkav (p 2, 3), r = r0 + a (1 - z/zt)^p. Je Familie Parameter
  aus Fotohaelfte A, Wertung auf B (und umgekehrt); gewaehlt die beste Kreuzwertung, nur wenn sie den Zylinder schlaegt. Dann Ausladung (alle Fotos UND
  beide Haelften) >= 7 cm Druckmass, sonst gemeldet und nicht gebaut. Dann Formfamilie aus >= 3 Fotos: >= 3 Fotos aus >= 3 Sektoren sehen den Anlauf besser
  als den Zylinder, mehr besser als schlechter, sonst "Fotos uneinig".
- 4,5-cm-Versatz r_ref 1,62 / 1,665 GEKLAERT: Achsfehler (Achse aus rund_aus_umriss, Fussfotos sehen andere Sektoren) + Mittel ueber Beobachtungen statt
  Richtungen. Synthetisch reproduziert (Achse 5 cm daneben -> r_ref 1,445 statt 1,5). Behoben: Achsversatz (dx, dy) aus den Fotokanten im Bezugsband
  (`achse_anpassen`, Lage) + Versatz JE ANSICHT (Foto x Seite, Median der lokalen Kante im Bezugsband, `eigenversatz`). Echt jetzt r_ref 1,68 (Versatz
  (0,03, -0,06)), Streuung der Ansichten 6,2 cm (so gross wie der Anlauf!).
- Stoermasken: Rohmasken der Kettenstufe `stoermaske` (Originalrahmen) in Arbeitsgroesse; Radien auf Stoerern nan, Beobachtung > 50 % auf Stoerer verworfen.
  Echt 78/80 Fotos mit Maske, 40 541 Werte maskiert, 320 Beobachtungen verworfen; 2 Fotos ohne Maske (ov_0038/ov_0043) laut gemeldet.
- Messfenster beginnt 0,5 m UNTER dem Modellboden: Wolke am Fuss -0,25..-0,3 (Sektoren 0/7), Fuss im Foto unter z 0 sichtbar -> `unter_modellboden`.
- Bau-Tor in der Stufe selbst: gebaut nur, wenn gepaart UND Kreuz-gepaart (Anlauf aus der anderen Haelfte) Gewinn >= 0,05 und besser > schlechter + 20 %.
- Test `tools/test_fuss_aus_silhouette.py` F9-F15 (vorher rot): konkav/linear richtig erkannt, Profil <= 3 cm, Achse 5 cm daneben ruhig + r_ref 1,5,
  ungleiche Sektoren, Fahrrad-Stoerer mit Maske, Kalibrierfehler je Foto, Modellboden 0,3 zu hoch.
- ECHT (Lauf 004231, 11 s, 1,9 GB RAM): Zylinder in der Kreuzpruefung nicht geschlagen (30,76 vs konkav3 30,76 / linear 30,37) -> kein_fuss. Bester
  Kandidat (alle Fotos) konkav a 0,13 bis z 1,4: gepaart 0,278 -> 0,280, besser 24 % / schlechter 27 % -> Bau-Tor nicht erfuellt. Profil je Hoehe:
  z 0,25-0,45 r 1,73-1,74, 0,75-0,95 1,70-1,71, ab 1,1 1,66-1,68 = Anlauf ~5-6 cm (Lineal-Bild bestaetigt ~5-6 cm am Fuss) - unter/am Druckmass.
  Gegenprobe ohne Ansichtsversatz: Ausladung 0,10, Haelften 0,03/0,09 -> nicht stabil. URTEIL: nicht gebaut, Standard bleibt MELDEN.
- Grenzen: Einzelansichten streuen 6 cm (Turm unrund/Kamera-Restfehler); Modellboden 0,25-0,3 m zu hoch (eigener Befund, Lage aus Wolke/DGM1); Tuergewaende/
  Stufe West sind Gebaeudeteile (keine Stoermaske) und bleiben Stoerkanten.

## Offen / Grenzen (darum Standard melden)
- Einzelbeobachtungen streuen +-0,1 m (Histogramm je Hoehe 1,50-1,80), nur 15-20 % der Beobachtungen einig; Fahrraeder (Ost), Tuerstufe/Gewaende (West) am Fuss.
- r_ref 1,62 gegen rund_aus_umriss 1,665 (4,5 cm Versatz, nicht geklaert; relativer Vergleich hebt ihn auf).
- Stoerermasken (SegFormer) nicht genutzt: Finder-Masken liegen entzerrt in Arbeitsgroesse, nur fuer 177 Fotos.
- Eckige Pfeiler-Fuesse: nicht abgedeckt (kein Drehkoerper) - eigener Hebel noetig.
- Fotoauftrag Treppenturm-Fuss Standpunkte 11-13 (`fotoauftrag_rundum_1211.md`) bleibt offen; nahe, waagrechte Fotos ohne Fahrraeder.
