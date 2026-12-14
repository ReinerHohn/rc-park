# Schwabentor · S0a · 13. Dezember 2026

**Merge-Empfehlung für `int-stein1212b` nach `main` – nein.** Der volle Lauf endete mit 15 roten Stufen von 177. Das Bestandstor für die Tür ist rot, das Westmodell enthält eine falsche Öffnung und das Bestenlisten-Tor meldet 25 rote Regionen. 69 von 72 bewerteten Elementen sind als Vektor aus Fotomaßen erfasst. Diese Zahl bewertet die Bauweise und belegt keine Formtreue.

## Westfenster f03 · Phantomöffnung

Bei u +0,95 m und z 34,31 m zeigen drei registrierte Originalfotos einen vorstehenden dunklen Körper und dessen Schatten. Unter ihm verläuft die helle Wand. Der rote Umriss zeigt die Projektion des historischen Kastens in jede Kamera. Die Schattenlage wechselt mit dem Licht. Beide Modellstände zeigen am selben Ort eine Öffnung. Die frühere Deutung als höher liegendes Fenster in TOR123 vom 9. Dezember beruhte auf einem Vergleich mit überzeichneten Kanten. Die unverdeckten Originalausschnitte erlauben die Unterscheidung.

![Westwand, Original mit Bestandskasten, Vorlauf und stein1212](west.jpg)

Die Zeilen zeigen online_orig__od_03, dl_openverse__ov_0038 und eigen__eigen__IMG_20261123_153445_97089c76. Rückprojektion mit f03 aus fassade_fein/fassaden.json, einschließlich des gemessenen Wandanzugs. Je Zeile dieselbe entzerrte Kamera und derselbe Ausschnitt für beide STL.

Der Eintrag fehlt bereits vor schlitze_wandbild in fenster_auto_roh.json und fenster_auto_vor_schlitze.json des Kurzvorlaufs. Er ist in fenster_auto_vor_loch.json und im fertigen Modell vorhanden. Das Bauteil verschwindet zwischen den untersuchten Läufen in keiner Stufe. Der historische Kasten umfasst z 33,821–34,801 m, der neu erkannte z 34,141–35,241 m. Ihre Überlappung (IoU) beträgt rund 0,37. Der Bauteilwächter verlangt 0,39 und meldet deshalb „fehlt“. Der Vorlauf meldet das bereits in kurzkette.log, Zeilen 55–58 und 122. Klasse: Vorsprung als Öffnung klassifiziert, fortgeschrieben als falscher Bezug. TOR186 hält die offene Modellkorrektur fest. Für eine allgemeine Korrektur das Vorzeichen der Tiefe aus mehreren Fotokanten belegen.

## Treppentür f04 · geerbter Formfehler

Der gebogene Sturz und die seitlichen Vorsprünge des roten Werksteins sind im Foto 113536 sichtbar. Der Sturz ist in beiden Modellen gerade. Beide Renderings ergeben in dieser Kamera dieselben Pixel.

![Treppentür in Kamera 113536, Vorlauf und stein1212](tuer.jpg)

Zusätzliche Kontrolle direkt im STL. Im lokalen Fassadenrahmen f04 wurden alle Dreiecke ausgewählt, deren Achsenintervalle u −0,6…1,7 m, Tiefe −1…1 m und z 0…3,55 m schneiden. Je Stand 590 Dreiecke, sämtliche Eckpunkte stimmen überein. 588 Dreiecke sind geometrisch identisch, die übrigen zwei teilen dieselbe ebene Fläche bei z 1,090806 m entlang der anderen Diagonale. Der Formfehler ist damit für den untersuchten Türbereich geerbt.

Im vollen Lauf meldet bestand_tor.json für acht Fotos 0,7272 → 0,5480, im vereinigten Bereich 0,7267 → 0,5882. Der Kurzvorlauf verwendete drei Fotos (0,7560 → 0,5678). Seine Mittelwerte haben einen anderen Nenner. Die beiden roten Zonen f04 und f04_3 beschreiben dieselbe Tür. TOR75 dokumentierte den Sturz, die Ohren und den zu engen Prüfkasten bereits am 4.12. Das bestehende Tor bleibt rot. [Historie TOR75](../../bauteile-kreis.md)

## Nord · zwei Vorläufe mit verschiedenen Aufgaben

Der gemeldete Wert 0,6073 gehört zum vollen Lauf main1207c vom 7. Dezember. Der unmittelbare Kurzvorlauf vom 12. Dezember 20:28 ist ein anderes STL. Für alle drei Stände wurden die fünf eingefrorenen Kameras aus konvergenz_fotosatz.json verwendet. SHA-256 der drei STL beginnt mit 8037ada6b6339c22, e585520f93733513 und 330f7b8bfb8b9b49.

![Nord, Originalfoto Commons 093 und alle drei Modellstände aus derselben Kamera](nord.jpg)

Grobes F1 des vollen Vorlaufs und von stein1212, aus den archivierten Einzelmessungen:

| Kamera | 7.12. | stein1212 | Differenz |
| --- | ---: | ---: | ---: |
| Commons 093 | 0,6145 | 0,5729 | −0,0416 |
| 113233 | 0,6195 | 0,6000 | −0,0195 |
| 113017 | 0,5379 | 0,5123 | −0,0256 |
| 113201 | 0,6073 | 0,5772 | −0,0301 |
| Landappbw 134 | 0,5922 | 0,5721 | −0,0201 |

Alle fünf Kameras sehen weniger Modellkantenpixel und einen höheren Anteil Fotokanten ohne Modellkante. Beispiel Commons 093: 56.970 → 50.758 Modellkantenpixel und 54,75 → 59,09 % der Fotokanten ohne passenden Modellrand. Große zusammenhängende Fehlstellen in diesem Foto liegen am Torbogen/Sockel um z 5,5 m sowie an der Fassade um z 24,6 m. Die Nord-Nullkontrolle liegt in beiden vollen Läufen unter der Mindestgüte 0,10 (0,0935 bzw. 0,0744). Der Unterschied der fünf gepaarten Einzelwerte hat den Median −0,0256. Die Differenz der Seitenmediane ist −0,0344.

Für die räumliche Gegenprobe wurde der Abweichungsfinder dreimal mit identischem --kameras_wie-Fotosatz auf den drei geprüften STL ausgeführt. Alle fünf Kameras haben übereinstimmende Posen. Gegen main1207c sinkt die gepaarte Restfläche um 49,2 m² (0 Rückschritt-Flecken, 1 Verbesserung). Gegen den unmittelbaren Vorlauf steigt sie um 0,8 m², innerhalb des verwendeten Restkartenbands von 6,2 m², ohne bestätigten Rückschritt-Fleck. Der Finder prüft einen anderen Aspekt der Bildtreue als das grobe F1. Dieser Test umfasst nur die fünf Nordkameras. Im Fotovergleich ist die geänderte Innenkontur des Torbogens schon im 20:28-Vorlauf sichtbar. TOR187 enthält die Diagnose.

## Lehre aus dem Anschlussdach

Die Markierung auf b008 zeigte, welche Verbindung fehlte. Das geometrische Maß lieferten mehrere Standorte mit Blick auf die gemeinsamen Enden von First und Traufen. Für den Wandanschluss war auch der Verlauf zwischen den Endpunkten entscheidend. Erst die Ansicht von der Gegenseite zeigte die überstehende Traufe des ersten Versuchs. Die Rückprojektion prüft dadurch den Anschluss an beide Nachbarteile. Die verdeckte Unterseite und das Eingreifen in die Wand bleiben konstruktive Annahmen.

Im separaten Dachversuch sank der mediane Abstand der Wandkante zur nächsten gerenderten Kante in vier Fotos von 10,18 auf 1,89 px, 2,32 auf 1,32 px, 6,09 auf 2,88 px und 21,06 auf 4,01 px. Beim direkten Vergleich mit dem ursprünglichen STL verschwand der Finder-Befund bei (0,51 / 21,34 / 12,97) innerhalb eines 1-m-Radius. Auf 160 gewählten Kameras, davon 142 gemessen je Stand, lag die gepaarte Änderung der Gesamt-Restkarte mit −5,6 m² im Band von 6,2 m². Das belegt einen lokalen Gewinn am Kandidaten. Die Integration dieses Bausteins in die automatische Kette ist ein eigener Auftrag (KET185). [Vergleich der Dachprobe](/media/oem/rcdaten/tmp/treppenanschluss_1212/foto_bestand_probe.jpg)

## Nachweise

- Voller Lauf: /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-stein1212.log, insbesondere Zeilen 487, 489 und 684–686.
- Kurzvorlauf: /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261212_202819, inklusive eingefrorener Daten und Kameraauswahl.
- Messreihe: modelle/schwabentor-1122/audit/konvergenz.jsonl, Einzelmessungen unter /media/oem/scan/rc-park_daten/schwabentor-1122/konvergenz/.
- Neue Messungen: /media/oem/rcdaten/tmp/codex-s0a-1213, einschließlich nord_kameras.json, drei Finder-JSONs und Türgeometrieprüfung.
- Für die gezielte visuelle Gegenprüfung von f03 und f04 wurde jeweils gpt-6.1-terra mit niedrigem Aufwand eingesetzt. Messung, STL-Vergleich und Rendering liefen lokal. Zweig codex-s0a-1213.
