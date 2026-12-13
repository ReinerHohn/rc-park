# Gesamtfassung Schwabentor-Pipeline, Stand 13.12.2026

Geschrieben auf Wunsch des Nutzers ("Gesamtfassung: was versucht, wo wir scheitern, weitere Wege"). Quellen: Sitzung 12./13.12., `methoden_review_20261210.md`,
`modelle/NICHTS_GEBRACHT.md`, `Doku/projekt/bauteile-kreis/formfamilien.md`, Berichte der Agenten (Zweige wand-stufe-1213, treppenturm-anschluss-1213, anzug-ursache-1213).
Zahlen, die ich nicht selbst gemessen habe, stehen als ANNAHME.

## 1. Ziel in einem Satz
Aus Fotos soll die Kette ohne Handarbeit ein druckbares H0-Modell (1:87) des Schwabentors bauen, das an jeder Stelle mindestens so gut ist wie das Handmodell V3.
Verkauf der Bausätze ist vorgesehen, daher nur verkaufstaugliche Lizenzen.

## 2. Wie Foto zu 3D heute geht
1. Fotos -> SfM (COLMAP) liefert nur die KAMERAS (Lage und Blickrichtung je Foto).
2. Form entsteht aus Fotokanten: Kanten im Bild, Tiefe per Triangulation (Sweep = Tiefe durchprobieren, Peilung = Zuordnung bekannt). Dichte Wolke und LoD2 nur als Lage-Veto.
3. Bauteile aus einem Baukasten (Wand, Fenster, Uhr, Dach ...) bekommen Masse aus den Fotos.
4. Der Abweichungsfinder legt das ganze Modell über jedes Foto und meldet Flecken. Die Flecken sind die Arbeitsliste, ihre Summe ist die Messgrösse.
5. Jede Änderung wird als Kurzkette gepaart gegen die Basis gemessen. Nur bei Nicht-Schlechter geht sie nach main.

## 3. Wo wir stehen (gemessen 13.12.)
- Fleckensumme Basis 55,15, Rauschband +-5,15. Restkarte 11 957 m2, Band 6,2 m2.
- BAUWEISE 63/66 (zählt Herkunft, nicht Passung, nur Rückschritt-Wächter).
- Nullpaar 13.12.: Basis neu gebaut = identisch (Delta 0,0 m2). Die Kette ist deterministisch, gepaarte Messungen sind verlässlich.
- Seit der Nacht zum 13.12. ist das Modell NICHT besser geworden. Sechs Versuche, keiner nach main.

## 4. Wo wir scheitern (Fehlerliste zuerst)
1. **Uhr nicht V3-Niveau.** Erste Fassung: Wand für die Uhr ausgeschnitten -> doppelter Ring, Rückschritt (BAUWEISE 63 -> 61, uhr_f00 -0,205). Zweite Fassung: Ring ok, Zeiger und Ziffern weichen ab, gegenüber Basis +0,004.
2. **Treppenturm-Anschlussdach fehlt seit 28.11.** `lod2_teil_durch_rund` entfernte den LoD2-Kasten samt Anschluss; seit dem Fotokanten-Umbau baut niemand ihn. Der Finder meldet ihn (Fleck 4: 2,31; Fleck 13: 1,34). Die Hand-Probe vom 12.12. baute ihn aus 11 vorhandenen Fotos, die Kette findet die Ecken nicht (Ostseite nur 2 stützende Fotos, Kehllinie im Bild 30 px kurz, Kehlblech gebogen). Drei Agentenrunden, grob 700 000 Tokens (ANNAHME), nichts gebaut.
3. **Nord-Galerie, Fleck 1 (4,42, grösster Einzelfleck): kein Bau-, sondern ein FINDER-Fehler.** Workflow 13.12. belegt: Kette hat das Gemälde 1,35-1,40 m hinter der Galeriefront, V3-Triangulation 1,35 m, die "Kästen" sind die echte offene Galerie. Die Malerei-Probe des Finders ist gesättigt (Median-Trefferanteil je Paar 0,66 bzw. 1,00; 353 von 600 Punkten haben < 2 Stimmen = "unklar"), weil bei Strassenblick aus 20-30 m mit kleiner Basis die Tiefenauflösung nicht reicht. Meine Erklärung "Malerei wird zu Nische" war eine unbelegte Vermutung und falsch. Gebaut wurde nur eine Nebenursache (0,2 m Schlitz Rähm/Vordach, `bauteile.raehm_oberkante`); Fleck 1 sinkt dadurch vermutlich kaum (nicht gemessen). Fleck 2 (Fahne): SegFormer klasst sie als building, nichts ausgeblendet. Zweig nord-vorbau-1213-s2, nicht gemergt.
4. **Wandstufe/Anzug.** Wand als schräge Ebene gebaut war falsch: echte Form ist senkrecht mit Rücksprung -13 bis -17 cm ab 14-17 m (Nord, West); Rahmenkippung der Kameras 0,34 Grad ist kein Anzug. Gebaut mit gestufter Wand: im Bild kein Unterschied, Restkarte +82 m2 am Umgang (z 36-38 m), Ursache nicht isoliert.
5. **Fehlende Teile sind für BAUWEISE und Bauteil-Tore unsichtbar** (Anschlussdach steht in keiner Elementliste). Nur der Finder sieht sie, die Kette baut sie nicht.
6. **Lücken-Stufe `fleck-gestalt-1212`** baut 0 (Echtdaten-Nullkontrolle: 1 Schein-Kandidat -> Stufe verweigert).
7. **Messgerät wechselt**: Finder-Code und Kamerapool (452 <-> 959) ändern sich von Lauf zu Lauf, Kurzkette meldet "MESSGERAET GEWECHSELT" und urteilt nicht gegen den Vorlauf. Nur die gepaarte Messung ist belastbar.
8. **Merge-Tor Bestenliste dauerrot** (16 Regionen nie einzeln am Foto entschieden, Review 10.12.).
9. **Finder blind** unter ca. 0,2 m und für Körper vor der Wand; Recall unbekannt (nur 6 von 11 handbestimmt).
10. **Prozess:** Einzelagenten kosten 300 000 Tokens je Runde, Warten auf Kette und Platte (Root 48 GB, 95 % voll), Uhrzeitversprechen ohne Messung, Ergebnis-Sprünge bei jedem Messgerätwechsel.

## 5. Was wir versucht haben (Sackgassen, Kurzform; Details NICHTS_GEBRACHT.md)
- Gestalt aus LoD2/dichter Wolke (bis 28.11.): verboten, Regel "Gestalt nur aus Fotokanten".
- Raster-Wandbild als Gestalt: nur noch Steinoberfläche auf Vektorkörper.
- Hand-Modell V3 als Wahrheit: V3 ist Vorbild, nicht Wahrheit (hat selbst Annahmen, z. B. feste Uhrzeit).
- Bauteil-Tore je Bauteil: sehen nur, was als Bauteil existiert (Münster-Problem). Abgelöst durch Finder als Motor (05.12.).
- Wand schräg (Anzug), Wand-Rückschnitt für die Uhr, Anschlussdach als Gerade-Hypothese: alle widerlegt (siehe 4).
- Zählen mit BAUWEISE als Fortschrittsmass: gesättigt, misst nicht Passung (MM23: wandernder Nenner 62/66 -> 56/60 -> 60/64 -> 55/66).

## 6. Was trägt (Stärken)
Finder-Prinzip, Fremdquellen-Trennung, Restkarte (erkennt Rückschritte, die die Summe nicht sieht), Massstab aus Verkehrsschild (k 0,9697), deterministische Kette, gepaarte Kurzkette, Hand-Probe als unabhängiges Sollbild (Codex-Fotomarken).

## 7. Ursachen hinter den Fehlern (die eigentliche Lage)
- **A. Ecken und Endpunkte:** Die Kette sucht lange Kanten, Menschen sehen Ecken. Ohne Ecken keine Anschlüsse (Treppenturm, Traufecken, Uhrzeiger, Fensterecken).
- **B. Form vor Messung:** Wir haben Hypothesen (schräge Wand, Nische) gebaut, bevor die Form gemessen war.
- **C. Wackliges Messgerät:** Finder, Kamerapool, Rauschband ändern sich; Fortschritt ist schwer vom Rauschen zu trennen.
- **D. Tore, die Richtiges verhindern:** Kamerawahl wirft gute Fotos weg (Verzeichnung, Sicht), Seitenguard blockt einseitige Ergebnisse.
- **E. Blick fehlt:** An manchen Stellen gibt es wirklich < 3 verschiedene Blickrichtungen (Ostseite Treppenturm).

## 8. Weitere Wege, nach erwarteter Wirkung
0. **[VERSUCHT 13.12., verworfen] Finder-Malerei-Probe reparieren:** drei Kandidaten (Wandebene/enger Sweep/grosse Basis) senken Schwere Fleck 1/2 nicht; die WOLKEN-GEGENPROBE haelt die Flecken (Fotos sagen eben, Wolke +0,46/+0,97 m), Foto-Triangulation (V3, 5 Fotos) stuetzt das Modell. Offen: Regel 'Foto-Beleg (>= 3 richtungstreu) schlaegt Wolke' im Finder? Ausgangsidee war: Mehrfoto-Wandbild (fassade_fein, scharf = Wandebene) oder Sweep in voller Fotoauflösung statt gesättigtem Arbeitsbild, dann gepaarte Messung mit Nullkontrolle. Würde Fleck 1 (4,42) und Fleck 2 (2,68) als Phantome entlarven; die Fotos reichen.
1. **Allgemeine Ecken-/Endpunkt-Peilung** (Ecke in >= 3 Fotos finden, RANSAC über Fotos, Rückprojektion). Löst A und damit Treppenturm, Traufecken, Uhr-Details. Prüfstein: Codex-Fotomarken (nur Abnahme).
2. **Messgerät einfrieren + Nullpaar als Pflichtzeile** je Messung und Rauschband neu (C). Klein, macht jedes spätere Urteil belastbar.
3. **16 Bestenliste-Regionen einmal je Region am Foto entscheiden** (Rang 1 Review 10.12.): Merge-Tor lebt wieder.
4. **Foto-Abdeckungskarte:** automatisch zeigen, wo < 3 Blickrichtungen (E) vorliegen -> gezielter Fotoauftrag (Selfie-Stick) statt Rätselraten.
5. **Synthetische Fehlerinjektion mit Recall-Matrix** (Rang 3 Review 10.12.): zeigt, welche Fehlerklassen der Finder nie sieht.
6. **Form-vor-Hypothese-Regel:** Ein Bauteil bekommt erst ein Profil aus Punkten (z. B. Wandprofil), dann einen Baustein (B).
7. **Freiform aus Fotokanten** für Unbekanntes (Münster-Frage): generische Fläche aus triangulierten Kanten, später.
8. **Lokales Bildmodell grösser** (Magnitude, Apache-2.0): nur Test nachts, billige Stufe der Modelle (Details im Chat 13.12.).

## 9. Effizienter arbeiten (Workflows)
- Ein Workflow je Fleck (v3-bauteil) mit Treppenstufe der Modelle: erst Werkzeug/Ollama, dann Sonnet (max 60 Aufrufe), einmal Opus mit Fehlerliste (max 120), dann Schluss + Fotoauftrag. Bereits eingebaut (13.12.).
- Messungen als Jobs ohne Modell (`gepaart_messen.sh`, Nullpaar per `kurzkette.py lauf`), kein Agent zum Warten.
- Plan-Schleife einmal je Arbeitstag, Abnahme per Skript.
- Vor jedem Bau: Hypothese messen lassen, nicht vorgeben (Lehre Nord-Galerie, Wandstufe).
- Nach jeder Runde fertige Worktrees löschen (Dauerfreigabe 13.12.), Root-Platz vor jedem Job prüfen.
- Keine Zeitversprechen ohne gemessene Laufzeit (Kurzkette ca. 20-30 min, Finder 10 min).

## 10. Offene Entscheidungen
- Bericht-Wächter auf "Finder zuerst" umstellen: Vorschlag liegt als Patch bereit, Hook nur Nutzer.
- Wand lotrecht für den Druck (entschieden 13.12.), Finder rechnet Kippung mit.
- Treppenturm: erst Ecken-Suche (Weg 1), keine Fotos nötig (entschieden 13.12.).

## 11. Verallgemeinerte Lehren vom Wochenende 12./13.12.2026
1. **Messen vor Hypothese bauen.** Dreimal gebaut, bevor die Form gemessen war: Wand schräg (echt: senkrecht + Rücksprung), Galerie "Nische aus Malerei" (echt: Gestalt stimmt, Finder-Phantom), Anschlussdach als Gerade (echt: gebogen). Regel: erst Profil/Punkte messen lassen, dann Baustein; keine Hypothese in den Agentenauftrag schreiben (Nord-Galerie-Auftrag verleitete zur Suche nach der falschen Ursache).
2. **Vor jedem Bau klären: ist die Gestalt falsch oder die Messung?** Unabhängige Foto-Triangulation (nicht die Quelle des Flecks) entscheidet. Sonst werden Phantome gebaut.
3. **Zählgrösse ≠ Fortschritt.** BAUWEISE zählt Herkunft und sieht fehlende Teile nicht; nur Finder (Fleckensumme mit Rauschband + Restkarte + Bild) misst Passung.
4. **Nullpaar zuerst.** Basis neu gebaut = identisch (Kette deterministisch) -> gepaarte Messung ist belastbar. Jede Finder-Änderung ist ein Messgerätwechsel (neues Rauschband, gleicher Commit/STL/Fotosatz).
5. **Fairer Messplan braucht Holdout und unabhängige Grösse.** Skeptiker fand Musterleck (Kandidaten gegen dieselben Flecken entworfen und bewertet) und zirkuläre Messgrösse (interne Grösse des Geräts, das geändert wird). Interne Grössen allein zählen nichts.
6. **Kanten ≠ Ecken.** Die Kette sucht lange Kanten; Anschlüsse brauchen Ecken/Endpunkte aus >= 3 Blickrichtungen (Treppenturm, Traufecken, Uhrzeiger). Klassenlücke, kein Einzelfall.
7. **Tore, die Richtiges verhindern:** Kamerawahl warf gute Fotos weg (Sicht/Zuwendung, Verzeichnung beim Tiefenbild-Zugriff). Nullkontrolle schützte dagegen, dass die Stufe Phantome baut (sie baute lieber nichts).
8. **Kamerarahmen ≠ Modellrahmen.** Rahmenkippung 0,34 Grad ist kein Anzug; Druckmodell lotrecht, Finder rechnet die Kippung mit.
9. **Quellenwiderspruch klären statt mitteln.** Wolke +0,46 m vs Foto-Beleg 'eben' (offen: warum; Ursachen-Agent wolke-foto-ursache-1213). Regel 'Foto schlägt Wolke' erst nach Beleg.
10. **Kosten:** Einzelagent opus ~300k Tokens je Runde, 6 Versuche ohne Modellgewinn (grob 1,3-1,5 Mio, ANNAHME). Treppenstufe der Modelle (kostenlos -> sonnet -> einmal opus, Obergrenze). Keine Zeitversprechen ohne gemessene Laufzeit.
11. **Negative Ergebnisse sind Ergebnisse:** Dokumentiert und in zweige_entschieden.json begründet (uhr-v3, wand-anzug, wand-stufe, treppenturm-anschluss, nord-vorbau, finder-malerei a/b/c).
12. **Anschlussrand gegen reale Kontur pruefen (Codex-Uebergabe 13.12. 19:50, Zweig origin/codex-s0a-1213 eaed38442).** Rohe Fotopeilung rechte Traufe 7,0 px; Schieben auf die angenommene Wandebene verschlechtert alle 4 Fotos auf 26,1 px (deckt sich mit Messung ecken-anschluss-1213, T1 Rechts 26,1 px: Ursache ist die Wandebene, nicht die Peilung). Rechts laeuft die Kontaktstrecke seitlich am STL vorbei: auf z 11,852 m bleiben >= 0,199 m (~2,3 mm in H0). Naechster Fotobefund: vorspringender Eckstein an der Hauptturmwand (7 Profilpunkte aus 4 Ansichten, 18,8 Grad Spreizung, verfehlen die Kontur in Schraegansichten). Lehre: nach dem Bauen jeden sichtbaren Anschlussrand gegen reale STL-Kontur + dieselben Fotos pruefen; positiver Gesamtkontakt reicht fuer den Rand nicht. Belege: s0a_1213/wandkontakt_foto.jpg, wandkontakt.png, wandkontakt.json.
