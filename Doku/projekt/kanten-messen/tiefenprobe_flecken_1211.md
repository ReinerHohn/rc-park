# Tiefenprobe als Nachprobe je Finder-Fleck + Rauschband (P-J, 11.12.2026, MM79)  ← [kanten-messen](../kanten-messen.md)

Anlass: [tiefenprobe_nah_1211](tiefenprobe_nah_1211.md) - die Kanten-Tiefenprobe sah den Sued-Torbogen-Fehler (Scheitel quer +0,34 m), lief aber nur mit
Handkasten, und ihr Urteil 'abweichung' je Abschnitt schlug schon bei Grundrauschen an (Nord-Bogen 95/166). Werkzeug `tools/tiefenprobe_flecken.py`
(Unterbefehle `gegenprobe`, `rauschband`, `nachprobe`), Band `tools/tiefenprobe_rauschen.json`, Test `tools/test_tiefenprobe_flecken.py` (Schnelltest).
Daten/Logs: `/media/oem/rcdaten/tmp/tiefenprobe_flecken_1211/` (`gegenprobe.log`, `rauschband.log`, `lauf2.log`, `paar.log`, Ordner `nachprobe_alt2`,
`nachprobe_neu2`, `paar39`, `paar65`). NUR PRUEFUNG: baut keine Gestalt, aendert weder Flecken, Schwere noch finder_version (Spalte additiv).

## Verfahren
- Nachprobe: je Fleck der Arten zuviel_kante / umriss_innen / versetzt (die haben eine Modellkante am Ort) Kasten = Fleck-Kasten + 0,25 m
  (KT.ABSCHNITT_M), Wandnormale = Flaechen, die nach aussen zeigen (`aussen_normale`, gleiches Lineal wie die Gegenproben), Probe wie
  kanten_tiefenprobe_nah. Ergebnis je Befund `tiefenprobe` {urteil passt|abweichung|unbestimmt, versatz_m, median_tiefe_m, median_quer_m,
  median_betrag_m, n_belegt, kasten, normale, bilder}. Liste wird als KOPIE geschrieben (`--aus_liste`), nie in einen fremden Laufordner.
- Rauschband (Klasse B hergeleitet): Gegenproben = automatisch gewaehlte Kaesten an Modellkanten OHNE Finder-Fleck (Groesse = Median der
  Fleck-Kaesten), reihum je Wandrichtung, Ausschluss bekannter Befund (Sued-Torbogen) und Beweis-Kasten (Nord-Torbogen f00, hold-out).
  - `band.abschnitt_m` = 90-%-Quantil |Versatz| aller belegten Abschnitte -> Urteil je Abschnitt (kanten_tiefenprobe_nah `schwelle_m`, CLI liest das Band).
  - `band.kasten_versatz_m` = groesster SYSTEMATISCHER Versatz der Gegenproben -> Urteil je Fleck. Systematisch = Betrag aus Median tiefe und
    Median quer MIT Vorzeichen: Rauschen streut je Abschnitt in beide Richtungen, ein Formfehler zieht alle Abschnitte einer Kante in eine Richtung.

## Messung (Logzeilen)
- Gegenprobe (`gegenprobe.log`, STL kurz_20261210_230349): 10 Kaesten gemessen, 9 mit >= 3 belegten Abschnitten, 771 Abschnitte.
  Median |Versatz| je Kasten 0,05-0,26 (g01_w1 0,258), systematisch 0,00-0,128 (g00_w0, Median tiefe +0,08 / quer +0,10).
- `RAUSCHBAND abschnitt_m 0.393 (Q0.9), kasten_versatz_m 0.128 (max von 9 Kaesten), 771 Abschnitte, Median aller 0.126` (`rauschband.log`).
- Nachprobe alter Stand (`lauf2.log`): `TIEFENPROBE_FLECK fertig: 41 Flecken, {'passt': 31, 'abweichung': 10}` (~5 min GPU, 3-23 s je Fleck).
  abweichung: 19, 32, 39, 44, 58, 65, 67, 68, 69, 70 (Listenindex der abweichungen_liste).
- Sued-Torbogen gepaart (gleiche Fleck-Kaesten, alt = Laufstand, neu = Teilbau `sued_bogen_1211/stl_nachher.stl`):
  - Fleck 65 zuviel_kante Kaempfer-Flanke (Listenplatz 66/123, S 0,208): alt **abweichung 0,197** (tiefe -0,08 / quer -0,18) -> neu **passt 0,041**.
  - Fleck 61 umriss_innen Gewaende: passt 0,072 -> 0,071; Fleck 62 zuviel_kante z 8-10: passt 0,02 -> 0,00.
- Nord-Torbogen (Teilbau aendert Nord nicht): Fleck 39 umriss_innen (S 0,497) alt **abweichung 0,405** (tiefe -0,14 / quer +0,38) / neu 0,478;
  Fleck 70 umriss_innen abweichung 0,341 / 0,204 (nur 5 belegte Abschnitte); Fleck 71 zuviel_kante passt 0,045 / 0,045.
- Modell (Strahl senkrecht bei y 15,3): Nord Front x 3,3 Scheitel 7,13, Ring bei x 3,0 nur **6,65** (0,48 m tiefer), Durchfahrt x 2,8 7,31.
  Sued alt Ring x -7,3/-7,6 6,26-6,27, neu 6,79 (Hand-Triangulation 6,84). Gleiches Bauprinzip beider Ringe.
- Bilder (ROT Modellkanten, GRUEN triangulierte Fotokante): Sued Fleck 65 alt/Teilbau gleiche Kamera [052](tiefenprobe_flecken_1211/neben65_s_orig2__052.jpg),
  [usb0](tiefenprobe_flecken_1211/neben65__153636_usb0.jpg) (alt: rote Bogenkanten in der dunklen Oeffnung neben dem Fotobogen, Teilbau: Rot auf Gruen);
  Nord Fleck 39 [nord39_alt](tiefenprobe_flecken_1211/nord39_alt.jpg):
  roter innerer Ring ~0,4 m unter dem Fotobogen, Gruen sitzt auf dem Bogenrand. Paare alt/neu: `paar65/`, `paar39/`.

## Beweis Finder-Luecke (Skill fehlersucher-luecke)
- Haette der Finder den Sued-Bogen mit Nachprobe gefunden? JA, aber ueber die Flanke: Fleck 65 (vorher Platz 66 von 123, nur 'zuviel 0,33' im Bild)
  steht jetzt auf der Liste der 10 Flecken mit 'abweichung' (von 41 Kantenflecken), Teilbau -> passt. Der Scheitel selbst hatte KEINEN Fleck - die
  Nachprobe misst nur, wo der Finder einen Fleck setzt; den Wert 0,34 m (Scheitel) liefert sie daher nicht, an der Flanke 0,20 m.
- Nord-Bogen 'passt' (Erwartung des Auftrags) ist WIDERLEGT: Fleck 39 und 70 'abweichung'. Die Gegenprobe vom Vormittag (Nord f00, Median 0,089)
  war von den 253 Vorderkanten-Abschnitten bestimmt; der innere Ring liegt in der Klasse 'tief' (dort schon damals 18 'abweichung', max 0,57).
  ANNAHME: der Nord-Ring hat denselben Baufehler wie der Sued-Ring alt (Ring 0,48 m unter dem Stirnbogen, im Foto keine Kante) - Bild + Probe +
  Modellschnitt stimmen ueberein, Handmessung fehlt. Neuer Befund fuer die Hauptsitzung.
- Gegenlauf/Praezision: Sued-Flecken nach dem Teilbau 3/3 passt. Wiederholung (Lauf 1 Normale aus Fleck-Fotos, Lauf 2 aussen_normale): 37 von 41 Flecken
  bitgleich, die 4 anderen (58, 61, 65, 67) sind genau die mit geaenderter Normale; Fleck 65 war auch in Lauf 1 abweichung (0,172), neu passt (0,054).

## Fehlerliste (ehrlich)
- Scheitel ohne Fleck bleibt ungeprueft (Nachprobe haengt an Flecken). Abhilfe waere eine Probe je Bauteilkante (Oeffnungen aus elemente.json) - nicht gebaut.
- Rauschband aus 9 Kaesten eines Stands; ANNAHME "ohne Fleck = passend" (Sued-Scheitel-Kasten war ohne Fleck und musste von Hand ausgeschlossen
  werden, sonst waere er Gegenprobe gewesen). Ein verborgener Fehler hebt das Band (konservativ: weniger 'abweichung').
- abschnitt_m 0,393 ist gross: je Abschnitt schlaegt die Probe jetzt erst bei ~0,4 m an (95/166 -> wenige), die Empfindlichkeit liegt im Fleck-Urteil.
- Fleck 70 mit nur 5 belegten Abschnitten; hoch liegende Flecken (19, 32, 68, 69 bei z 32-38) mit 6-9 Kameras - nicht per Bild geprueft.
- Wandnormale im duennen Kasten des Nord-Bogens schraeg ([0,84 -0,54]): die Stirnflaeche x 3,4 liegt ausserhalb des Kastens. Der Suchraum ist
  2D senkrecht zur Kante, der Betrag haengt davon kaum ab, die Aufteilung tiefe/quer schon.
- Nicht in Kette (Klassen-Absicherung: keine Kurzkettenstufe, kein Nullpaar zweier Kurzketten). Einbau-Empfehlung unten.
- `kanten_tiefenprobe_nah.py` ohne Kameras (Handaufruf ohne --normale) waehlt in Bogen-Kaesten oft die Laibung als Normale (Fleck 39 Kasten: -x
  statt +x, Sued-Fotos gewaehlt) - bei Handaufrufen --normale angeben.

## Einbau-Empfehlung (nicht umgesetzt)
Stufe nach dem Abweichungsfinder in `tools/kurzkette.py`: `tiefenprobe_flecken.py nachprobe <obj> --liste audit/abweichungen_liste.json --stl <stl>
--aus audit/tiefenprobe --aus_liste audit/abweichungen_liste.json` (~5 min GPU, Budget 700 MiB). Vorher: kurzkette ableiten (MM73), Nullpaar zweier
Kurzketten (Startort), Finder-Bezug unveraendert (Spalte additiv, kein Linealwechsel). auto_schleife/lauf-auswerten sollten 'tiefenprobe.urteil ==
abweichung' vor der Schwere sortieren.
