# Auftrag: Stufe "Fleck -> Gestalt" (Formauftrag bekommt einen Abnehmer) – wartet auf freien Agentenplatz
Quelle: maschinell – Befund-Status KET184; Finder-Liste kurz_20261212_173145 (132 Befunde), Methodenmangel MM35 (tor_nur_rot, 08.12.)
BAUWEISE vorher: 63/66
Planschritt: AUSNAHME (Plan aelter als 24 h) – Nutzer 12.12.2026 18:10: "Das waere doch ein klassisches Beispiel fuer eine Methodenverbesserung."
Skill: `kette-schleife` + `tools-pruefen` + `klassen-absicherung` (Bericht: "Skill geladen: <name>"). Zweig `fleck-gestalt-1212`, Worktree, opus.
OBERSTE REGEL: Gestalt nur aus Fotokanten (modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md); Wolke/LoD2/DOM1 nur Veto/Hoehe/Gegenprobe, nie Rueckfall.

## Klasse
Der Abweichungsfinder meldet `fehlt_kante`-Flecken, fuer die kein Bauteil existiert ("kein Bauteil (Formauftrag aus triangulierten Fotokanten)" bzw.
falsche Beschriftung mit dem Nachbarbauteil, Seite "Innen"). Das Wort Formauftrag hat keinen Abnehmer: weder tools/auto_schleife.py noch die Kette baut
daraus Gestalt. Folge: fehlende VERBINDUNGEN zwischen zwei vorhandenen Koerpern (Anschluss, Kehle, Strebe, Steg) bleiben ueber Laeufe hinweg stehen.

## Ziel (generisch, kein Bauteil-Sonderfall, jedes Objekt)
1. Auswahl: fehlt_kante-Flecken der Klasse `modell` ueber dem Rauschband, deren fehlende Kanten nicht zu einem Bauteil mit eigener Stufe gehoeren
   (Kriterium aus den Daten begruenden; Beschriftung "Verbindung fehlt zwischen <Koerper A> und <Koerper B>", wenn der Kasten zwei Koerper beruehrt).
2. Messung: die Fotokanten im Fleck-Kasten aus den vom Finder genannten Fotos triangulieren (>= 3 Fotos, Schnittwinkel pruefen; vorhandene Werkzeuge
   zuerst: tools/traufband_kanten.py, tools/foto_mass.py --tri, Kanten-Sweep – vorher `python3 -I tools/wissen_suchen.py "Kante triangulieren Sichtgeraden"`).
3. Gestalt: aus den 3D-Kanten + den beruehrten Nachbarkoerpern eine geschlossene, druckbare Flaeche/Koerper (Mindestmass 0,8 mm in H0) als generisches
   Bauteil in tools/bauteile.py; Eintrag in elemente.json mit quelle/gestalt_quelle = Fotokanten, Foto-IDs.
4. Tor: uebernehmen nur, wenn der Fleck gepaart (gleicher Fotosatz, tools/gepaart_messen.py) kleiner wird und kein neuer Fleck ueber dem Band entsteht;
   sonst nicht bauen und laut "FORMAUFTRAG OFFEN: <Grund>" + Fotoauftrag.
5. Test zuerst rot (Attrappe: zwei Koerper + fehlende Verbindung in synthetischen Kameras, ohne GPU), in tools/schnelltest.sh; neue Stufe muss in der
   Kurzkette wirklich laufen (Klasse "neue Stufe laeuft nie").
Nicht rechnen, solange eine Kette laeuft; lange Laeufe nur per Skill `langer-job`. Kein Merge, kein Push ausser Sicherung des Zweigs.
Bericht: Zweig+Commit, Liste der ausgewaehlten Flecken des Laufs 173145 (id, Ort, Koerperpaar), je Fleck gebaut/nicht gebaut mit Grund, Bild Foto|vorher|nachher
der drei groessten, gepaarte Fleckzahlen, Schnelltest woertlich, ANNAHMEN, was nicht geprueft wurde.
(Abnahme durch die Hauptsitzung an einer verdeckten Liste – der Agent bekommt keine Zielstellen genannt.)
