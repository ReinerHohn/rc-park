# SPEC: H0-Modell Teil fuer Teil aus Fotokanten (Kantenmodell -> Projektion in Fotos -> Fehler -> naechste Runde)

Stand 29.11.2026, Interview mit dem Nutzer (Skill `spec`). Umsetzung: `/clear`, dann `/spec build modelle/SPEC_H0_TEIL_FUER_TEIL.md`.
Uebergeordnet und unveraendert gueltig: `modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md` (Invarianten 1-6), `modelle/PLAN_HANDMODELL_IN_KETTE.md`,
`modelle/METHODE_EBENEN_BAUPLAN.md`, `Doku/projekt/kanten-messen/vergleich-am-foto.md` (Dreiervergleich 29.11.).

## Ziel
Ein druckbares H0-Modell (1:87) des Schwabentor-Turms, das bemalt nahezu fotorealistisch wirkt. Es entsteht Teil fuer Teil:
je Bauteil ein Kantenmodell aus Fotokanten (Wandbilder je Ebene aus dem Sweep), das Modell wird in viele Fotos projiziert,
die Abweichung zeigt den naechsten Fehler, der Erkenner oder Baustein wird verbessert, bis das Foto zustimmt.
Laser/DOM1 und LoD2 sind Veto, Hoehe und Gegenprobe - nie Quelle der Gestalt. Das Handmodell V3 ist Eichstein und Vergleichsstand, kein Sollwert.

## Entscheidungen des Nutzers (29.11.2026)
- D1 Arbeitsweise: **Teilbau je Bauteil** auf eingefrorenem Stand (`tools/bauteil_schleife.py`); voller Kettenlauf nur als Abnahme. Keine Handwerte.
- D2 Grundkoerper: **aus Fotokanten**, LoD2 nur Veto.
- D3 Farbkanten (Sandstein-Rahmung, Zifferblatt, Wandgemaelde): **feine Malkante gravieren** (druckbar, als MALKANTE belegt).
- D4 Umfang: **Turm**; Bruecke, Probedruck und Bemalung sind die naechste Spec.
- D5 Massstab/Hoehe: **Laser/DOM1 und ein Gebaeudemass eichen den Massstab einmal am Anfang**; Form und Proportion aus Fotos.
- D6 Fehlende Fotos (Ostseite, verdeckte Fenster): **erst Bestand/Netz/Videos ausreizen**, dann Fotoauftrag an den Nutzer; bis dahin glatt und "nicht belegt".
- D7 Festgefahren: **2 Teilbau-Runden ohne Gewinn am Foto = Methode wechseln**, Lage mit Bild zeigen, Bauteil bleibt auf dem besten Stand.
- D8 (29.11. mittags, auf den Vorschlag "V3 als Grundlage + bessere Kettenteile"): **vollautomatisch, kein Mischmodell mit V3-Teilen.** "Da, wo wir nicht weiterkommen, da musst du halt fragen und Bilder zeigen. Ich sage, passt, passt nicht, mach mal so."
  Festgefahren (D7) -> Bild Foto | V3 | Kette + EINE Frage an den Nutzer; die Antwort lenkt Erkenner/Baustein, sie wird kein Handwert im Modell.
- Aus dem Gespraech: im Zweifel Qualitaet vor Tempo; bei jeder Modellaenderung ein 3D-HTML; Bild vor Zahl; Quelle der Gestalt zuerst nennen.

## Nicht-Ziele
- Bruecke ueber die Strasse, Probedruck, Bemalung, zweites Objekt (eigene Specs danach).
- Handwerte, Katalog-/Musterteile, gespiegelte oder erfundene Waende, Hoehenfeld/Raster als Gestalt.
- Pods/Cloud, dichtere Wolke um ihrer selbst willen, Laufzeit-Optimierung (nur wo sie die Schleife blockiert).

## Ausgangslage (gemessen, Kette 1129a, eingefroren `/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261129_032940`)
- Foto-F1 (71 Fotos, V3 / Bestand 24.11. / Kette): Dach 0,79 / 0,68 / 0,65 (nach Traufe-Fix in der Probe 0,747), Traufe 0,69 / 0,70 / 0,59 (0,652),
  Rundbogenfenster f01 0,82 / 0,35 / 0,56, Torbogen f01 0,45 / 0,47 / 0,63, Tuer f04 0,50 / 0,67 / 0,66. Kette gegen V3: 15 zu 15 Zonen.
- Hand-Vergleich 8 von 11 PASST; FALSCH: Galerie (Breite 8,80 statt 8,06, Streben fehlen, Pfosten unklar), Tor (Scheitel 7,13 statt 6,72 - am Foto gewinnt die Kette), Rundbogenfenster (Sohlbank).
- Quellen-Waechter 5 rot (Grundkoerper LoD2, Wandrelief aus Wolke), Hoehen-Tor rot (Foto +1,24 m ueber Laser), Koerperzahl 4, Bestand-Tor rot Tuer f04, Ostseite glatt.
- Volle Kette ab `bauen`: 146 min; Bau allein 2-5 min; Teilbau: noch nicht gemessen.

## Die Schleife je Bauteil (das ist die Methode)
1. **Zone und Ebenen**: Zone im Wandbild (`tools/fassade_fein.py`), Ebenen per Sweep (`tools/ebenen_bauplan.py`), je Ebene ein Wandbild.
2. **Kantenmodell**: triangulierte Fotokanten der Zone (Kantenstufe, >= 3 Fotos je Kante) -> Massliste (`tools/ebenen_masse.py`, `tools/foto_mass.py`, Zaehlen `tools/foto_zaehlung.py`). Tiefenkanten und Farbkanten getrennt.
3. **Bau**: generischer Baustein in `tools/bauteile.py` aus der Massliste; Farbkanten als MALKANTE.
4. **Projektion**: Modellkanten in alle Fotos der Zone (`tools/teil_fotoform.py`, `tools/foto_diff.py`, `tools/kanten_render.py`): Foto-F1, Praezision (erfunden?), Recall (fehlt?), getrennt nach eigenen und fremden Fotos; Fehlerorte als Bild.
5. **Urteil**: Veto Laser/DOM1/LoD2, Quellen-Waechter, Bestand-Tor der Zone, Familien-Ausreisser, lose Teile/Fahnen.
6. **Zeigen**: Bild Foto | V3 | Bestand | neu, dann 3D-HTML, dann Zahlen. Besser -> einfrieren; sonst Ursache -> Schritt 2. Zwei Runden ohne Gewinn -> D7.

## Anforderungen (jede mit Nachweis)
- **R1 Fundament eingefroren.** Voller Lauf mit allen Fixes liegt eingefroren vor, jedes Bauteil aus `bauteil_schleife.py liste` ist teilbar.
  Nachweis: `tools/py tools/bauteil_schleife.py plan schwabentor-1122 <bauteil> --stand <stand>` endet fuer jedes Bauteil mit Exit 0 (nicht 2 = verweigert).
- **R2 Massstab geeicht.** Massstab/Hoehe einmal an Laser/DOM1 + einem Gebaeudemass geeicht (D5), Ursache der +1,24 m benannt.
  Nachweis: `bash tools/bauen_abnehmen.sh schwabentor-1122` meldet `HOEHEN-TOR ... bestanden`; Foto-F1 Dach/Traufe danach nicht schlechter als davor (Dreiervergleich-Messweg mit `--fotos_alle_zonen`).
- **R3 Grundkoerper aus Fotokanten.** Wandebenen, Ecken und Wandhoehen kommen aus dem Kanten-Sweep; LoD2 nur Veto.
  Nachweis: `python3 -I tools/quellen_waechter.py modelle/schwabentor-1122` ohne Zeile "Grundriss ... Gestalt aus LoD2"; Abstand Fotokanten-Ecke gegen LoD2-Ecke je Ecke im Audit, Widerspruch > Veto-Grenze ist rot.
- **R4 Projektions-Tor je Bauteil.** Fuer jedes Bauteil gibt es Foto-F1, Praezision und Recall auf festem Fotosatz, getrennt nach eigenen/fremden Fotos, plus Fehlerbild.
  Nachweis: Messdatei je Zone aus `tools/versuche/dreiervergleich_1128/dreiervergleich.py --fotos_alle_zonen` (oder dessen Nachfolger in `tools/`), Bild je Zone vorhanden und angesehen.
- **R5 Jedes Bauteil mindestens so gut wie V3 und Bestand am Foto.** Zone gilt als fertig, wenn Foto-F1 auf den eigenen Fotos >= max(V3, Bestand) minus Messstreuung (Standardfehler der Zone) UND der Nutzer am Bild zustimmt.
  Nachweis: Ergebniszeile je Zone (V3 / Bestand / neu) + Nutzerfreigabe im Stand-Abschnitt dieser Datei. Reihenfolge siehe unten.
- **R6 Keine erfundene Form.** Kein Bauteil mit Praezision weit unter seiner Familie (gleichartige Zonen am Haus) bleibt gebaut; nicht belegte Form wird nicht gebaut ("kein Fotomass").
  Nachweis: Familien-Ausreisser-Tor (neu, mit roter Probe: f03 von 1129a muss rot sein) Exit 0 am Endstand.
- **R7 Wandrelief aus Fotos.** Relief/Steine/Fugen je Wand aus Wandbild und Fotokanten (Mono-Relief nur mit Foto-Tor), nicht aus der dichten Wolke.
  Nachweis: Quellen-Waechter ohne Zeile "Relief Fassade ... Gestalt aus dichte Wolke"; Fugen-/Relief-F1 je Wand nicht schlechter als Bestand.
- **R8 Malkanten.** Farbgrenzen (Fensterrahmung, Zifferblatt, Wandgemaelde-Rand) sind als MALKANTE im Modell: Breite >= 0,8 mm im Druck, in `elemente.json` als `art: malkante` mit Fotobeleg; in der F1-Wertung getrennt von Tiefenkanten.
  Nachweis: Test mit roter Probe (Malkante < 0,8 mm oder ohne Fotobeleg = rot); Zaehlung der Malkanten je Zone im Audit; `tools/malplan.py` nennt dieselben Flaechen.
- **R9 Nie schlechter als Bestand.** Nach jeder Runde Bestand-Tor der Zone; Rueckschritt wird nicht eingefroren und nicht gemergt. Bestandswerte nur mit Nutzerfreigabe neu (offen: Zweige `a48b14` Tuer f04, `rundbogen-1127`).
  Nachweis: `bestand_tor --nur_zonen <zonen> --teilbau` Exit 0 bzw. Ursache im Stand-Abschnitt.
- **R10 Druckbar.** Ein Koerper, wasserdicht, keine losen Teile/Splitter/Fahnen, Mindestmass 0,8 mm, Wanddicke eingehalten.
  Nachweis: `bash tools/bauen_abnehmen.sh schwabentor-1122` = "alle Pruefungen bestanden" (LOSE TEILE 0, FAHNEN-TOR bestanden, `tools/wand_dicke_tor.py` gruen).
- **R11 3D-HTML und Sicherung je Aenderung.** Jeder neue Modellstand wird nach `/media/oem/rcdaten/tmp/stl_staende/` gesichert und im Viewer ergaenzt (`tools/viewer_staende.py`, Artifact gleiche URL), V3 bleibt Vergleichsstand.
  Nachweis: Standliste des Viewers enthaelt den Stand; Datei mit Zeitstempel im Standordner; Link in der Meldung an den Nutzer.
- **R12 Unbelegte Stellen.** Ostseite und verdeckte Zonen: erst Bestand/Commons/Videos gezielt durchsuchen; Rest als Fotoauftrag (`tools/foto_auftrag.py`: Standort, Richtung, Skizze). Unbelegtes bleibt glatt und ist im Audit "nicht belegt".
  Nachweis: Abdeckungsbericht je Wand (`tools/abdeckung.py`) vorher/nachher; Fotoauftrag-Datei; kein Element mit Quelle "gespiegelt/ANNAHME Form" auf f02.
- **R13 Abnahme durch vollen Lauf.** Am Ende jedes Bauteils (oder Blocks) ein voller Lauf `--ab bauen`; Teilbau-Ergebnis muss sich dort bestaetigen; danach neu einfrieren.
  Nachweis: Kettenbericht ohne neue rote Stufe gegen den Vorlauf; Foto-F1 der Zone im vollen Lauf = Teilbau-Wert innerhalb der Messstreuung.
- **R14 Wissen im Ordner.** Je Runde eine Versucht-Zeile im passenden `Doku/projekt/<ast>.md`, Stand-Abschnitt hier fortschreiben.
  Nachweis: `python3 -I tools/wissensbaum_luecken.py` = 0; `bash tools/schnelltest.sh` 0 Fehler (ausser bekannter Worktree-Zaehlung, bis die Worktrees nach Nutzer-Ja entfernt sind).

## Reihenfolge der Arbeit
1. R1 (liegt vor, pruefen) -> R2 Massstab -> R3 Grundkoerper. Erst das Fundament, sonst wandern alle Bauteile mit.
2. Bauteile nach Sichtbarkeit und Rueckstand am Foto (R4-R6, R8, R9 je Bauteil):
   Dach + Traufe -> Rundbogenfenster f01/f03 -> Galerie (Streben, Breite, Pfosten zaehlen) -> Tuer f04 -> Uhr (Zifferblatt als Malkante)
   -> Vordach, Gesims/Baender (Kette schon vorn, nur halten) -> Laterne/Spitze -> Treppenturm -> Eckquader.
3. R7 Wandrelief je Wand (Nord, Sued, West), R12 Ostseite.
4. R10 Druckbarkeit, R13 Abnahme, dann naechste Spec (Bruecke, Probedruck, Bemalung).

## Randfaelle
- **E1 Fotos uneinig** (z. B. 92 von 336): Ursache klaeren (Kameragruppe, Rahmen, Fremdfoto) oder Teil nicht bauen; nie mitteln, nie auf Wolke ausweichen. Erwartet: Beleg "kein Fotomass" oder benannte Ursache.
- **E2 Foto gegen Laser/LoD2**: Form bleibt Foto; Veto blockiert nur bei Widerspruch zur unabhaengigen Lage; Massstab-Frage gehoert zu R2. Erwartet: Tor meldet `konflikt_foto_laser`, kein stilles Verschieben.
- **E3 Farbkante statt Tiefenkante**: nicht als Tiefe bauen; MALKANTE (R8). Erwartet: keine Nische/Leiste ohne Tiefenbeleg.
- **E4 Stoerer im Foto** (Baum, Geruest, Feuerwerk, Draht): Urteil muss auf den eigenen Fotos halten; Fremdfoto mit Stoerer wird fuer die Zone ausgeschlossen (gemessen, nicht nach Typ).
- **E5 Kameras schlechter Lage** (Handyfotos mit fester Brennweite): Gewichtung/Ausschluss nur nach Messung je Kamera an Referenzpunkten; freie Plaetze nachfuellen.
- **E6 Rahmen zweier Staende verschieden** (V3 roh): Rahmen-Tor vor jedem Vergleich; ICP nur Vorschlag, das Foto entscheidet (roh gegen ausgerichtet).
- **E7 Teilbau verweigert** (Code-Stand veraltet, Gruppe `fassaden` nicht teilbar): voller Lauf, neu einfrieren; nie Guard umgehen.
- **E8 Teilbau und voller Lauf weichen ab**: voller Lauf gilt; Ursache als Versucht-Zeile.
- **E9 Speicher knapp** (15 GB): ein Rechenjob zugleich, Agenten rechnen nicht waehrend der Kette; jeder Job mit Warter (Ende + Timeout).
- **E10 Zwei Runden ohne Gewinn**: Methode wechseln (D7), Bild an den Nutzer, bester Stand bleibt.

## Abnahmekriterien (Turm fertig)
1. Jede Zone erfuellt R5 (oder ist nach R12 als "nicht belegt" ausgewiesen), R6 gruen.
2. Quellen-Waechter 0 rot im Modus "melden" (danach Nutzer fragen, ob "streng").
3. Hoehen-Tor, Bestand-Tor, Freiraum-Tor, Tauschtest gruen oder Ursache vom Nutzer angenommen.
4. R10 druckbar; R13 voller Lauf bestaetigt den Stand.
5. Nutzer bestaetigt am 3D-HTML neben V3: mindestens so gut wie V3.

## Offene Punkte
- O1 Tiefe und Breite der Malkante im Druck (Vorschlag: 0,8 mm breit, 0,2 mm tief; am Probedruck der naechsten Spec eichen).
- O2 Messstreuung je Zone fuer R5 (Standardfehler aus dem Fotosatz; im Build festlegen und begruenden).
- O3 Gebaeudemass fuer R2: ENTSCHIEDEN Nutzer 29.11. "Beides" - veroeffentlichtes Mass suchen (29.11.: keines gefunden) UND Vor-Ort-Messung (lichte Breite der Tordurchfahrt, wenn moeglich Turmbreite am Sockel); Vor-Ort gewinnt. Messung steht aus.
- O4 Bestandswerte Tuer f04 und Rundbogen-Sohlbank: `a48b14` (Bestand-Zone Tuer f04, Freigabe 26.11.) am 29.11. nach main gemergt (6dd50e3f7); `rundbogen-1127` (sohlbank_z 23,43, Freigabe 27.11.) steckt im Fenster-Zweig worktree-agent-a71eb4e057be7a9fd und kommt mit dessen Merge.
- O5 Nachfolger des Dreiervergleich-Skripts als festes Werkzeug in `tools/` (heute unter `tools/versuche/`).
- O6 16 aufraeumbare Worktrees (nur nach Nutzer-Ja), gesicherte Aenderung `modelle/martinstor_gk_gen.py`.
- O7 Teilbau-Laufzeit je Bauteil messen (erste Runde), danach hier eintragen.

## Stand (fortschreiben, neueste oben)
- 29.11. Fenster-Teilbau (Agent a71) NICHT angenommen: Gewaende f01/f03 im Bild ein Klecks mit Zacken, Detailbild f03 bytegleich zum Stand trotz gemeldetem F1 0,156 -> 0,516 (Widerspruch in Klaerung), Bestand-Tor rc 4. Schnelltest main: 5 Fehler -> Ursache 3 unregistrierte Viewer-Konstanten, behoben (bleibt: Worktree-Zaehlung). GEKLAERT (Fehlalarm): `bestand.json` und `wolken.json` im Haupt-Repo trugen den Zeitstempel 09:50:06 - das war mein abgebrochener Merge-Versuch; der Inhalt (eingang/eingang_min bzw. Wolkenliste vom 28.11.) ist alte uncommittete Kettenausgabe, kein neuer Schreiber (Gegenprobe: tests/test_stufigkeit_tor.py aendert die Dateien nicht).
- 29.11. Laufend (Worktree-Agenten, nur Code + Nachrechnung auf Kopien, kein Merge ohne Schnelltest 0 und Bild): Dachflaeche/Hoehen-Tor (R2, Dach), Grundkoerper aus Fotokanten (R3), Rundbogenfenster f01/f03 + Familien-Ausreisser-Tor (R6, Zweig worktree-agent-a71eb4e057be7a9fd). Quellen-Waechter-Nachweis repariert: 9 rot statt faelschlich 0 (Spec nannte 5). R12: Ostseite f02 39,5 % belegt, 190 m2 hinter dem Nachbarhaus; Fotoauftrag + Bitte um Durchfahrtsbreite an den Nutzer geschickt.
- 29.11. Build begonnen, Beleg-Buch `modelle/PROOF_H0_TEIL_FUER_TEIL.md`. R1 belegt (12/12 teilbar). R2 offen: Massstab an Laser/Wolke belegt (+0,3..0,5 %), +1,25 m am Hoehen-Tor = Dachform (Foto-Dachflaeche 0,5-0,8 m je Seite ausserhalb des Lasers, Knick sichtbar zu hoch), Ursache-Agent Dach laeuft; Gebaeudemass vor Ort steht aus.
- 29.11. Spec geschrieben. Laufend: Agenten Rundbogenfenster f01/f03 und lose Teile w01 (Teilbau auf Stand 032940), noch ohne Bericht.
