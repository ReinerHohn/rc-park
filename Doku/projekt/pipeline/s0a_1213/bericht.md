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

Die Nachmessung der drei STL mit identischen Kameras und identischem Rasterverfahren ergibt Seitenmediane von **0,6073 → 0,5742 → 0,5729**. Der größte Beitrag zum Verlust liegt schon **vor** dem unmittelbaren Vorlauf im Höhenband **24 bis unter 32 m**. Über diese fünf Ansichten verschwinden dort 111.200 Modellkantenpixel, und 55.280 zusätzliche Fotokantenpixel finden kein Gegenstück. Zwischen Kurzvorlauf und stein1212 ändern sich in diesem Band die Zahlen um −3 bzw. −369 Pixel. Das sind Beobachtungen über fünf Bilder, keine unabhängigen 3D-Punkte. Der Stein-Fix vom 12. Dezember erklärt den großen Nord-Abfall zeitlich und räumlich nicht. Welcher der früheren Generator-Commits die Nordkanten verändert hat, bleibt offen.

Für die räumliche Gegenprobe wurde der Abweichungsfinder dreimal mit identischem --kameras_wie-Fotosatz auf den drei geprüften STL ausgeführt. Alle fünf Kameras haben übereinstimmende Posen. Gegen main1207c sinkt die gepaarte Restfläche um 49,2 m² (0 Rückschritt-Flecken, 1 Verbesserung). Gegen den unmittelbaren Vorlauf steigt sie um 0,8 m², innerhalb des verwendeten Restkartenbands von 6,2 m², ohne bestätigten Rückschritt-Fleck. Der Finder prüft einen anderen Aspekt der Bildtreue als das grobe F1. Dieser Test umfasst nur die fünf Nordkameras. Im Fotovergleich ist die geänderte Innenkontur des Torbogens schon im 20:28-Vorlauf sichtbar. TOR187 enthält die Diagnose.

## Lehre aus dem Anschlussdach

Die Markierung auf b008 zeigte, welche Verbindung fehlte. Das geometrische Maß lieferten mehrere Standorte mit Blick auf die gemeinsamen Enden von First und Traufen. Für den Wandanschluss war auch der Verlauf zwischen den Endpunkten entscheidend. Erst die Ansicht von der Gegenseite zeigte die überstehende Traufe des ersten Versuchs. Die Rückprojektion prüft dadurch den Anschluss an beide Nachbarteile. Die verdeckte Unterseite und das Eingreifen in die Wand bleiben konstruktive Annahmen.

Im separaten Dachversuch sank der mediane Abstand der Wandkante zur nächsten gerenderten Kante in vier Fotos von 10,18 auf 1,89 px, 2,32 auf 1,32 px, 6,09 auf 2,88 px und 21,06 auf 4,01 px. Beim direkten Vergleich mit dem ursprünglichen STL verschwand der Finder-Befund bei (0,51 / 21,34 / 12,97) innerhalb eines 1-m-Radius. Auf 160 gewählten Kameras, davon 142 gemessen je Stand, lag die gepaarte Änderung der Gesamt-Restkarte mit −5,6 m² im Band von 6,2 m². Das belegt einen lokalen Gewinn am Kandidaten. In der dritten Ansicht bleibt die Unterkante am Wandanschluss als auffälliger Absatz sichtbar. Die Integration dieses Bausteins in die automatische Kette ist ein eigener Auftrag (KET185). [Vier Fotoansichten und beide Dachmodelle](anschluss.jpg)

## Gegenprobe zur neuen automatischen Dachstufe

Der Zweig `treppenturm-anschluss-1213` enthält die automatische Dachstufe in Commit `7fd754119`. Die danach lokal geänderte Kamerawahl wurde am Stand `echt7` geprüft. Sie wählt 19 Ansichten. Der Wandfirst liegt am unteren Rand des Suchrasters bei z 12,74 m. Die Triangulation der Markierungen in fünf Fotos ergibt z 14,145 m, innerhalb des Suchrasters 12,74–14,39 m. Die Kameradateien der Markierungen stimmen per SHA-256 mit den Kameras der neuen Messung überein.

![Firstmarkierungen und automatische Hypothese in drei Originalfotos](firstvergleich.jpg)

Rückprojektion der automatischen Hypothese auf die alten, unabhängig davon markierten Originale: Median 67,34 px beim Wandfirst (5 Fotos), 29,70 px links (6) und 54,83 px rechts (4). Beim aus den Markierungen triangulierten Wandfirst sind es 5,16 px in denselben Fotos bzw. 8,65 px, wenn jeweils das geprüfte Foto bei der Triangulation ausgelassen wird. Der lokale Verschiebetest der automatischen Hypothese kommt trotzdem auf 80 %. Ihr direkter First-Kantenwert ist leer. Die Stufe verwirft den Bauvorschlag korrekt. Für neue Bauteile sollte ein im Foto markierter **unabhängiger Endpunkt** Teil der Prüfung sein, wenn konkurrierende Kanten im selben Suchbereich liegen.

Die Kamerawahl und der Kantentest greifen bei der Prüfung der Sichtbarkeit im Modell auf ein Lochkamera-Tiefenbild zu. Im Stand vom 13.12., 03:26 Uhr verwenden sie dafür die verzeichneten Originalbildkoordinaten. Gegenprobe am triangulierten First: zwölf Abtastpunkte in jeder der fünf registrierten Ansichten, identisches STL, jeweils nur die Projektion für den Maskenzugriff gewechselt. In Commons 188 beträgt der Versatz bis 4,29 Rasterpixel und fünf von zwölf Einzelentscheidungen wechseln; acht statt korrekt fünf Punkte gelten als sichtbar und frei von Modellkanten. In den übrigen vier Ansichten wechselt keine. Damit ist der Koordinatenfehler nachgewiesen. [Fotomarken mit Kameraprüfsummen und Rückprojektionsfehlern](anschluss_fotomarken.json)

### Auswirkung auf die Geometrie

Beide Varianten verwenden das STL und die 1.319 verfügbaren kalibrierten Fotos aus dem Kurzlauf `kurz_20261213_003812`. Der Ausgangsstand von `tools/anschlussdach_mass.py` hat SHA-256 `ea4ad36807e57bf10ef8d423bfbd9c5e06b1201dec8485e1b6aeb0323412a536`. Die [versuchsweise Korrektur](rasterkoordinaten.patch) liest Tiefe und Modellkanten in Lochkamerakoordinaten und projiziert gerasterte Modellkanten mit der kalibrierten radialen Verzeichnung ins Originalfoto. Suchbereich, Bauform und Schwellen bleiben für den Vergleich gleich.

- **Mit automatischer Fotoauswahl** wählt die bisherige Variante 19 Fotos und findet den Wandfirst bei 12,89 m. Die korrigierte Variante wählt 18 Fotos und findet ihn bei 14,14 m. Die unabhängige Triangulation ergibt 14,145 m. Der Medianabstand zu den fünf Firstmarken sinkt von 60,49 auf 4,29 Pixel im Originalbild.
- **Mit festgehaltenen 19 Fotos** ergeben beide Varianten 12,89 m. In diesem Versuch ist die erneute Auswahl der Fotos für die Verbesserung am First entscheidend.
- **An den Traufen** sinkt der Medianabstand links von 41,81 auf 21,78 Pixel (sechs markierte Fotos). Rechts steigt er von 47,72 auf 77,22 Pixel (vier markierte Fotos). Links stützt ein Foto die neue Hypothese, rechts zwei mit nur einem Grad Richtungsunterschied. Beide Varianten fallen durch die Bauteilprüfung. Es gibt keine Freigabe für eine neue STL.

![Wandfirst in drei Originalfotos. Grün markiert den Referenzpunkt, Blau die bisherige Messung, Orange die korrigierte Messung.](raster_firstvergleich.jpg)

Für weitere Anschlüsse sollten Kamerawahl und Geometriesuche getrennt geprüft werden. Der Lauf mit einer festen Fotoliste zeigt, welcher Effekt von der Auswahl kommt. Unabhängige Markierungen an beiden Enden jeder Anschlusskante decken auf, wenn ein besserer First eine schlechtere Traufe verdeckt. Für die rechte Traufe bleibt offen, welche vorhandenen Ansichten aus unterschiedlichen Richtungen die Wandkante tatsächlich zeigen.

### Herkunft der Referenzpunkte

Für jede Ansicht ist in der Handprobe ein Bildpunkt am fachlich gewählten Anschluss gesetzt. Ein robuster Ausgleich minimiert den Rückprojektionsfehler über alle Ansichten des jeweiligen Punktes. Die Gegenprüfung lässt reihum ein Foto aus und misst den Abstand im ausgelassenen Foto. Die Daten stammen aus der Handprobe vom 12. Dezember.

- **First** (8,65 px Median im ausgelassenen Foto) – `commons_orig2__054`, `commons_orig2__188`, `IMG_20261128_113722`, `video_frames_MmtSdI6hBgA__vf_006`, `IMG_20261126_164134_1`.
- **Linke Traufe** (11,16 px Median im ausgelassenen Foto) – `commons_orig2__054`, `commons_orig2__188`, `IMG_20261128_113722`, `video_frames_MmtSdI6hBgA__vf_006`, `eigen__eigen__IMG_20261123_153228_usb0`, `eigen__IMG_20261106_114003`.
- **Rechte Traufe** (9,32 px Median im ausgelassenen Foto) – `IMG_20261126_164134_1`, `eigen__eigen__IMG_20261123_153404_b4e0a6fa`, `eigen__IMG_20261106_113538`, `IMG_20261126_164120`.


Rechts bezeichnet die Marke den sichtbaren Endpunkt der Dachtraufe an der Wand. Die Handprobe gibt die Identität dieser Kante vor. Ihr geringer Rückprojektionsfehler belegt die geometrische Übereinstimmung der vier Marken. Eine automatische Entscheidung zwischen der Dachkante und der tieferen Stein-Putz-Kante wurde damit nicht geprüft.

Der Kameratest mit der Korrektur lässt beide bekannten Referenzfotos durch die Sichtprüfung. Die nachgeschaltete Auswahl behält eines davon. Der Test prüft die Sichtprüfung, die Bauteilfreigabe bleibt offen.

### Rechte Traufe mit einer menschlichen Auswahl prüfen

Die Eckenpeilung vom Zweig `ecken-peilung-1213` liefert im Suchradius 0,8 m sechs unterschiedliche 3D-Punkte (`n_R08.json`). Die stärkste Hypothese hat 17 Fotostimmen und liegt an der tieferen Stein-Putz-Kante. Die zweite hat 14 Fotostimmen. Für diese Gegenprobe bleiben alle sechs Kandidaten und das ursprüngliche Suchfenster fest.

Pro Versuch durfte genau eine der vier vorhandenen Traufmarken einen Kandidaten wählen. Dazu wurden alle sechs Punkte mit der jeweiligen kalibrierten Kamera ins Originalbild projiziert. Es gewinnt der kleinste Abstand zur Marke im betreffenden Foto. Alle vier Einzelversuche wählen die zweite Hypothese. Der Medianabstand in den jeweils drei übrigen Fotos beträgt 6,08 bis 6,84 Pixel. Über alle vier Marken beträgt der Median 6,46 Pixel für die zweite Hypothese und 144,23 Pixel für die erste. Die vier Marken prüfen die Identität des Endpunkts. Das Verfahren setzt voraus, dass die richtige Ecke in der Kandidatenliste vorkommt. Die Aufnahmen stammen aus dem bekannten Schwabentor-Datensatz.

![Rechte Traufe in vier Ansichten, beide konkurrierenden Punkte und Referenzklick](traufwahl.jpg)

Die [interaktive Fotoprüfung](traufwahl.html) zeigt zunächst die unmarkierten Originalausschnitte. Ein Tipp wählt den im Bild nächsten 3D-Punkt und projiziert ihn zur Kontrolle in alle Ansichten. Die Auswahl lässt sich mit Originalpixel, Kameraprüfsumme, Quellenprüfsumme und 3D-Punkt als JSON speichern. Im Firefox-Test wurden alle vier Bilder geladen, jeder Einzelklick geprüft, der exportierte Datensatz gelesen und die Auswahl zurückgesetzt. [Kandidaten und Abstände je Foto](traufwahl_messung.json)

Für die Hybridmethode ergibt sich ein begrenzter menschlicher Eingriff: Meldet die Peilung mehrere plausible Ecken, bleiben die Alternativen erhalten. Ein sichtbarer Endpunkt kann sie mit einem Klick unterscheiden. Die Rückprojektion in andere Ansichten und die nachfolgende Prüfung des gebauten Bauteils bleiben eigene Schritte. Dieser Versuch hat nur den rechten Endpunkt geprüft.

### Übertragung und gezielte zweite Ansicht

Gleicher Einzelklick-Test am Schlitzfenster, am Wandfirst und an der linken Traufe. Sind die beiden nächsten Kandidaten im ersten Foto kaum zu unterscheiden, lässt sich die nächste Ansicht geometrisch auswählen. Die versuchsweise Zweiklick-Regel nimmt unter den übrigen markierten Ansichten das Foto, in dem diese zwei Projektionen relativ zur Bilddiagonalen am weitesten auseinanderliegen. Zur Auswahl des zweiten Fotos dienen nur 3D-Punkte und Kameras. Erst danach wird dessen Marke gelesen. Beide Marken bestimmen gemeinsam den Sieger unter allen Kandidaten über die Summe der auf die Bilddiagonale bezogenen Pixelabstände.

- **Rechte Traufe**. Einzelwahl je Startfoto 2, 2, 2, 2. Mit zwei Marken ergibt sich für alle Startfotos Kandidat 2. Medianfehler an den verbleibenden Marken je Versuch 4.8 bis 10.6 Pixel.
- **Schlitzfenster**. Einzelwahl je Startfoto 1, 1, 1. Mit zwei Marken ergibt sich für alle Startfotos Kandidat 1. Medianfehler an den verbleibenden Marken je Versuch 5.6 bis 6.9 Pixel.
- **First**. Einzelwahl je Startfoto 5, 5, 1, 1, 1. Mit zwei Marken ergibt sich für alle Startfotos Kandidat 1. Medianfehler an den verbleibenden Marken je Versuch 7.6 bis 9.7 Pixel.
- **Linke Traufe**. Einzelwahl je Startfoto 2, 2, 2, 1, 1, 1. Mit zwei Marken ergibt sich für alle Startfotos Kandidat 1. Medianfehler an den verbleibenden Marken je Versuch 7.1 bis 11.7 Pixel.

Diese Auswertung verwendet vorhandene Markierungen. Sie belegt die Wiederholbarkeit der Auswahl im bekannten Datensatz. Am Schlitzfenster bleibt bei zwei benutzten Marken je Versuch eine Kontrollmarke übrig. Die Ein-Klick-Oberfläche für die rechte Traufe und der [reproduzierbare Zwei-Klick-Vergleich](klickvergleich.py) sind getrennte Versuche. Eingaben: `n_R08.json`, `n_SCHLITZ.json`, `n_B.json`, `n_L.json` und `marken_alle.json` aus `/media/oem/rcdaten/tmp/anschlussdach_1213/ecken_peilung`; Kameras aus `kurz_20261213_003812`.

### Trifft das Versuchsdach die Wand am fotobelegten Endpunkt?

Die Stufe vom Zweig `anschlussdach-ecken-1213` schiebt die rechte Traufe um 9,7 cm auf ihre angenommene Wandebene. In allen vier markierten Originalfotos wird der Endpunkt dadurch schlechter (Median 6,99 auf 26,10 px). In der lokalen Bauprobe bleiben die rohen Fotopunkte für L und R erhalten. B verwendet wie im bestehenden 60-Foto-Lauf die Firsthöhe der Stufe. Die beiden Dachhälften reichen mit der bisherigen Zugabe 0,30 m in Wandrichtung und greifen auf der Gegenseite in den Kegelsitz ein. Der gebaute Versuchskörper ist geschlossen. Die Dachkehlen sind für diesen Kontaktversuch gerade angenommen.

![Zwei Originalfotos, eingefrorener Modellstand und sichtbares Versuchsdach aus jeweils derselben Kamera](wandkontakt_foto.jpg)

Der Horizontalschnitt prüft jeden Endpunkt getrennt gegen alle Dreiecke im STL. Beim linken Endpunkt erreicht die Strecke die Bestandskontur nach 15,5 cm. Am First liegt die Bestandskontur bereits 1,9 cm vor dem Startpunkt, ein weiterer Schnitt folgt nach 7,3 cm. Rechts bei z = 11,852 m liegt die nächstgelegene Kontur 24,8 cm vom Fotopunkt entfernt. Auch der volle 30-cm-Übergriff läuft seitlich daran vorbei. Zwischen seiner Strecke und der nächstgelegenen Kontur bleiben mindestens 19,9 cm, entsprechend rund 2,3 mm bei 1:87. In der gewählten Richtung folgt der erste Schnitt erst nach 1,74 m. Die Messung betrifft die äußere Traufkante auf dieser Höhe. Weiter innen schneidet der Dachkörper das Mauerwerk.

![Horizontalschnitt von Kurzkette und stein1212](wandkontakt.png)

Die Kurzkette vom 13.12. und `stein1212` liefern an allen drei untersuchten Höhenpunkten dieselben Abstände. [Messwerte und STL-Prüfsummen](wandkontakt.json). [Bau- und Schnittprobe](wandkontakt.py) mit dem Werkzeugstand `f51c078d7`, der Messung `anschlussdach_ecken_1213/m60/anschlussdach.json`, Objekt und STL aus `kurz_20261213_003812` sowie `viewer_1212/stein1212.stl`. Der Vergleich rendert Bestand und Versuchsdach mit Tiefentest aus denselben kalibrierten Kameras. Ein vollständiger Generator- oder Finder-Lauf wurde für diesen verworfenen Kandidaten nicht gestartet.

Unter der Traufe ist in den Originalfotos die vorspringende Steinkontur sichtbar. In vier Ansichten wurde die Bildkante zwischen den zwei konkurrierenden Peilpunkten der Traufe und der tieferen Stein-Putz-Kante verfolgt. Sieben Höhen zwischen den beiden Endpunkten wurden aus diesen Kurven rückprojiziert und ausgeglichen. Die größte Winkelspreizung der vier Ansichten beträgt nur 18,8 Grad. Vier weitere Ansichten mit sichtbarem Stein dienten zur Prüfung der sieben Zwischenpunkte. Je nach Ansicht betragen die medianen Abstände zur dortigen Bildkante 1,82 / 9,19 / 7,82 / 10,84 px. Die gemeinsamen Endpunkte stammen aus der vorherigen Peilung, die Zwischenpunkte wurden für die vier Prüffotos nicht nachjustiert. Die weißen Kreuze laufen bei schrägem Blick sichtbar von der türkisen Steinkontur weg. Ein einziges aus diesen sieben Punkten gezogenes Profil ist damit als geometrische Reparatur unzureichend belegt. [Prüffotos](steinprofil_prueffotos.jpg) · [Ausgleich an sieben Höhen](steinprofil.json) · [Abstände je Prüffoto](steinprofil_prueffotos.json).

Für die Hybridmethode ergibt sich ein zusätzlicher Test bei Anschlüssen: Neben der Rückprojektion den verdeckten Übergriff an jedem sichtbaren Rand gegen die tatsächliche Gegengeometrie schneiden. Wenn der Kontakt nur in der Mitte zustande kommt, braucht auch das angrenzende Bauteil einen Fotobefund. In diesem Versuch bleibt die Form des vorspringenden Ecksteins offen. Der lokale Dachkörper bleibt eine Bauprobe.

## Abnahme S0a

Beide vollständigen Schnelltests liefen auf demselben Werkzeugstand (626 Prüfungen). Vorlauf 10 Fehler, Abnahme 8 Fehler, jeweils eine Prüfung übersprungen. Alle acht roten Prüfungen der Abnahme waren bereits im Vorlauf rot. Zwei zeit- bzw. ablaufabhängige Vorlauffehler traten beim zweiten Lauf nicht mehr auf. Diese Differenz belegt keine Reparatur an der Kette. Der Wissensbaum meldet 0 Lücken. Die Merge-Empfehlung bleibt **nein**.

## Nachweise

- Voller Lauf: /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-stein1212.log, insbesondere Zeilen 487, 489 und 684–686.
- Kurzvorlauf: /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261212_202819, inklusive eingefrorener Daten und Kameraauswahl.
- Messreihe: modelle/schwabentor-1122/audit/konvergenz.jsonl, Einzelmessungen unter /media/oem/scan/rc-park_daten/schwabentor-1122/konvergenz/.
- Neue Messungen: /media/oem/rcdaten/tmp/codex-s0a-1213, einschließlich nord_kameras.json, drei Finder-JSONs und Türgeometrieprüfung.
- Für die gezielte visuelle Gegenprüfung von f03 und f04 wurde jeweils gpt-6.1-terra mit niedrigem Aufwand eingesetzt. Messung, STL-Vergleich und Rendering liefen lokal. Zweig codex-s0a-1213.
