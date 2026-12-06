# Plan über die bekannten Befunde (Schwabentor, Stand 06.12.2026 11:00)  ← [pipeline.md](../pipeline.md)

Ziel: Schwabentor druckfertig in Miniatur-Wunderland-Qualität aus Fotos. Messgröße: Flecken-Schwere des Abweichungsfinders außerhalb des Rauschbands, dazu das Nebeneinander-Bild.

## Lage (gemessen)

- Register `tools/befunde_status.json`: 40 Befunde (18 offen, 17 in Arbeit, 5 geduldet bis 06.12.).
- Abweichungsfinder, Lauf auto12051636: 89 Flecken, Schwere 41,6. Über sechs Läufe 46,7 → 41,6, alles im Rauschband. 85 von 89 Flecken sind dieselben wie im Vorlauf.
- Schwere je Seite: Ost 13,2 · Süd 12,3 · Nord 12,0 · West 4,1.
- Die 6 größten Flecken tragen 36 % der Schwere, die 22 größten 67 %.
- BAUWEISE 58/66 gegen Bezug 60/67 (4 Balkenköpfe per Foto-Veto verworfen, 2 Ortstein-Kanten neu).
- 18 Zweige liegen ungemergt; die letzten vier Kettenstarts brachen an Infrastruktur ab (Bausperre, Codestand-Sperre, unvollständiger Arbeitsbaum).

## Diagnose

Der Finder sieht die großen Fehler schon. Die drei Sichtbefunde des Nutzers liegen in den größten Flecken:
- Fleck 1 (Ost, z 34,9, versetzt, 57 Fotos), Fleck 6 (Ost, z 37,7) und Fleck 4 (Ost, z 47,8): Traufe, Umgang unter dem Hauptdach und Dach.
- Fleck 2 (Süd, z 34,6, zuviel_kante, 38 % Pixel der Klasse Uhr): Zifferblatt.

Der Engpass liegt zwischen Fleck und gebauter Änderung:
1. Ein Fleck ist ein Sammelbefund (bis 20 m Ausdehnung) ohne Bauteil und ohne Maß (Befund AF1). Daraus entsteht kein Bauauftrag.
2. Die Agenten der Schleife beheben kleine Flecken; die großen bleiben stehen.
3. Das Urteil war bisher Rauschen oder nicht vergleichbar (Messgerät gewechselt).
4. Fertige Arbeit erreicht main nicht (Zweigstau), also misst jede Kette den alten Stand.

## Phase 0: Stau auflösen und eine gültige Basis messen (heute)

1. `int-integration-1206` (GPU-Port, BAUWEISE-Beleg, Fließband) nach grünem Schnelltest nach main.
2. `finder-pruefkandidat-1206` nach main. Er enthält fünf der sechs Nachtzweige ganz (101 statt 64 Messfotos, belegter Messbezug, Tiefenkanten an Rücksprüngen, Rauschband mit Abdeckungsstrafe). Von `finder-rauschband-1206` fehlt ein Commit (Nullkontrolle 101 Fotos).
3. `abdeckung-luecke` (zwei eigene Fehler beheben: Schwelle `FL_K` ins Register, Testordner), `auto-int-auto12051636`, `ressourcen-berichtmodus` (Kopfzeile), `schnelltest-gpu-warteschlange`, `bedarf-real`.
4. Eine volle Kette auf main: neue Basis mit neuem Finder, danach Nullkontrolle für das neue Rauschband. Ohne diese Basis ist kein späterer Lauf beurteilbar.
5. Entscheidungen des Nutzers: Duldungen TOR63/71/72/78/82 laufen heute ab; BAUWEISE-Bezug 56/63 nach Bildprüfung der vier Balkenkopf-Stellen.

Abnahme Phase 0: main enthält alle angenommenen Zweige, Kette rc ohne Infrastruktur-Abbruch, Rauschband für den neuen Finder liegt vor.

## Phase 1: die vier großen Pakete (je ein Agent, Skill `v3-rezept` / `bauteil-runde`)

Jedes Paket folgt demselben Ablauf: Fleck in Teilflecken je Kante zerlegen → dieselbe Kante in mindestens drei getrennten SfM-Blicken triangulieren → Maß mit Streuung → generischer Baustein → gepaarte Messung alt/neu mit gleichen Kameras. Ein Paket gilt nur als erledigt, wenn sein Fleck in der gepaarten Messung verschwindet oder klar kleiner wird.

- **Paket A – Dachfuß Ost/Traufe/Umgang** (Flecken 1, 6, 4, 5; ABW69 Dach 607 statt 595 mm, dicker Traufkasten; ABW67; Höhentor `dach_ueber_laser` +1,29 m; Widerspruch der Kameras 300–360 Grad +1,86 m). Größter Einzelhebel, etwa 9,7 Schwere-Punkte. Braucht die Ostwand-Fotos des Nutzers für z 27–37.
- **Paket B – Uhren** (Fleck 2, ABW65 Nord-Uhr eiförmig, Uhr-Variante entscheidet auf Messung vom 29.11.). Ringkante über drei Blicke paaren, Tiefe von Ring, Feld und Rand mit Streuung belegen. Die Gegenprobe der Nacht streut bei f00 zwischen −0,18 und +0,22 m, also ist die Ringtiefe heute nicht gemessen.
- **Paket C – Südwand Mitte** (Fleck 3, z 15,4, fehlt_kante, 16,8 m; BL11 Fenster über dem Georgsbild; Flecken 10, 13).
- **Paket D – Durchfahrt** (im STL auf Süd und Nord durch eine 11-cm-Schale geschlossen, Fund der Flächenprüfung; BL15 Decke flach mit Balken statt Tonne; TOR82 Bogen f01).

Reihenfolge: A und B zuerst (größte Flecken und Sichtbefunde), C und D danach. Höchstens zwei Agenten neben einer Kette.

## Phase 2: Mittelfeld über die Auto-Schleife

Flecken 7–22 (zusammen etwa 12 Schwere-Punkte), überwiegend Nord `fehlt_kante` (28 Flecken). Voraussetzung ist AF1: jeder Fleck bekommt Bauteil-Zuordnung oder den Vermerk „kein Bauteil“ (dann Formauftrag aus triangulierten Fotokanten). Regel für die Schleife: ein Agentenzweig zählt nur, wenn sein Fleck in der gepaarten Messung verschwindet; zwei flache Läufe hintereinander → Methoden-Review statt weiterer Läufe.

## Phase 3: Oberfläche und Druck

- Oberfläche: BL4 Buckelquader, BL5 Eckquaderung, BL14 Fensterrahmen West, ABW66 Nahtlinien im Putz, BL13 Splitter am Galeriedach.
- Phantome: BL9, BL10, BL12, ABW68, KET46.
- Druck: KET60 (wasserdicht, eine Kneifkante), Mindestmaß 0,8 mm, Teilung. Erst danach Skill `druck`.

## Nebenstrang Laufzeit (stört die Phasen nicht)

Stufen-Cache (7 von 70 Treffern, Ursache neue Dateien in `tools/`), RAM-Buchung 11 GB bei etwa 4,4 GB Bedarf, GPU-Befunde (kurzkette, konvergenz, traufe_foto, neben_details, KET93), KET63/79/85/86. Messung der Gewinne aus `int-integration-1206` in der Basis-Kette.

## Was nur der Nutzer kann

- Ostwand-Fotos (Paket A, Ostkante, #89 Ortsteine).
- Fotos für #120 Rückwandtiefe und #145 Gesims f02, falls die vorhandenen nicht reichen.
- Entscheidungen aus Phase 0 Punkt 5.

## Offen / nicht belegt

- Ob die Zerlegung großer Flecken in Kanten automatisch gelingt, ist nicht gemessen. Gelingt sie nicht, ist das der eigentliche Methodenbefund.
- Wirkung der Pakete in Schwere-Punkten ist die heutige Fleckgröße, keine Prognose.
- Die Flächenprüfung ohne Kanten bleibt aus (3 Schein- auf 2 echte Befunde bei 6 gesichteten).

## Wiederholung

Dieser Plan wird künftig vom Workflow `plan-schleife` (`.claude/workflows/plan-schleife.js`) fortgeschrieben: Lage messen → Plan → Skeptiker → je Schritt ein Agent mit dem günstigsten passenden Modell → unabhängige Abnahme. Er mergt nichts; Plan-Datei und Zweige übernimmt die Hauptsitzung. Stand 06.12.: geschrieben, noch nicht gelaufen.
