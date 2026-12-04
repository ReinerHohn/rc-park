Du arbeitest im Repo rc-park (eigener git-Worktree). Deutsch, Anrede im Bericht "mein grosser Meister", keine breiten Tabellen.

Quelle: bauweise_bilanz der Kette kette-schwabentor-1204a (modelle/schwabentor-1122/audit/bauweise_bilanz.json, 04.12. 11:12) - BAUWEISE ROT:
- UNGEMESSEN 5 ("gebaut ohne gueltige gestalt_quelle (Feld fehlt - Messwerkzeug muss es beim Schreiben setzen)"):
  #114 Rueckwand hinter 16 Oeffnungen (Leibungstiefe 0.20 m), #133 Verdachung f00 z 8.71-9.62, #139 Band f01 z 5.72-6.13, #145 Gesims f02 z 27.71-27.87, #151 Gewaende-Band um Tor-/Bogenoeffnungen
- KATALOG 3 aus Detektor (Herkunft 'owlv2', ohne Fotomass): #93 2 Fenster f00, #110 Tordurchfahrt f00 (spitz), #111 Tordurchfahrt f01 (spitz)
  (#130/#131 Uhren = Baukasten, NICHT Teil dieses Auftrags)
BAUWEISE vorher: 68/78
Skills laden: `v3-rezept`, `linien-features`, `abnahme`, `tools-pruefen`, `langer-job`. Im Bericht je Zeile "Skill geladen: <name>".
OBERSTE REGEL (CLAUDE.md): Gestalt nur aus Fotokanten; Wolke/LoD2/DOM1 nur Lage-Veto/Hoehe/Gegenprobe, nie Quelle der Gestalt, auch nicht als Rueckfall.
"Pruefung ist nicht Bau": ein Feld gestalt_quelle darf NUR gesetzt werden, wenn das Mass wirklich aus Fotokanten kommt (Sweep/foto_suche/foto_mass) - nie nachtraeglich etikettieren.

Wissenssuche "gestalt_quelle UNGEMESSEN linien_bauteile Rueckwand Gewaende-Band owlv2 Tordurchfahrt" (lesen):
- modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md:6 (Quelle der Gestalt je Bauteil)
- tools/test_bauweise_ungemessen.py:9 (ehrlich ungemessen: Eintrag OHNE Messung -> kein Feld)
- tools/portal_profil.py:22, tools/gewaende_vorderseite.py:26, tools/oeffnung_bauart.py:18 (Vorbilder: Messwerkzeug schreibt gestalt_quelle mit)
- Doku/projekt/wolke-wandbild/oeffnungen.md:93 (Quaderteilung/Gewaende)
- Bogen-Messung in tools/foto_suche.py (BOGEN_* im Register, Synthetik Bogennische 5/6 <= 1 cm) fuer die spitzen Tordurchfahrten.

Vorpruefung Hauptstrang 04.12. 12:50 (elemente.json, Feld quelle/hinweis):
- #133/#139/#145 (linien_bauteile): Hoehe z0/z1 IST Foto-Sweep (35/13/3 Fotos), aber Profil + Ausladung 0,086-0,088 m sind "ANNAHME ... von Wand f0x (gleiche Hoehe)"
  -> ehrlich ungemessen. Gemeinsamer Hebel: AUSLADUNG je eigener Wand aus Schraegsichten messen (foto_suche + Fotowahl je Zielkante, Merge b18f4f800:
  Synthetik Vorbau 0/4 -> 3/4; vorher "Ausladung kein Mass - Fotowahl je Seitenkante fehlt"). #145 nur 3 Fotos -> evtl. zu wenig, ehrlich lassen.
  #133 Verdachung f00 z 8,7-9,6: Phantom-Verdacht (f01 gleiche Hoehe = Drachenmalerei, bestand/beweis_verdachung_f01_z18_phantom_1201.jpg) - zuerst am Foto pruefen.
- #151 Gewaende-Band (bauteile.bogen_gewaende_spaet <- tools/bogen_gewaende.py, radiale Fugenkanten, 11 Fotos): Mass kommt aus Fotokanten -> wahrscheinlich nur
  gestalt_quelle nicht durchgereicht (wie D in test_bauweise_ungemessen) - schnellster Gewinn, zuerst.
- #114 Rueckwand (rueckwand_tiefe.py, Median Parallaxentiefe): Fotomessung vorhanden, aber "ANNAHME gleiche Tiefe fuer alle" -> je Oeffnung messen oder ehrlich lassen.

## Auftrag
1. Je Element klaeren (Werkzeug + Codezeile): wird das Mass schon aus Fotokanten gemessen und nur das Feld nicht durchgereicht (dann durchreichen, wie D in test_bauweise_ungemessen),
   oder gibt es keine Fotomessung (dann Fotomessung generisch anschliessen: linien-Sweep bzw. foto_suche/Bogen, Uebernahme-Regeln wie MIT_FOTO_SUCHE_UEBERNAHME).
   Phantom-Pruefung zuerst (Foto zeigt das Bauteil wirklich? Vorbilder bestand/beweis_*_phantom_1201.jpg; z. B. Verdachung f00) - Phantom = Beleg + nicht bauen.
2. Generisch, kein Wert je Bauteil; Test rot -> gruen (echter Fall).
3. Beleg Kurzkette (job_start.sh, JOB_RAM_MB 5500): "BAUWEISE vorher -> nachher", KEINE neue rote Zone im Bestand-/Endmodell-Tor, Detailbilder der Elemente ansehen und neben bestand/ legen.
4. `bash tools/schnelltest.sh`, Doku (Versucht-Zeile), baum_erzeugen, wissensbaum_luecken = 0.
Ausgaben nach /media/oem/rcdaten/tmp/bw_luecken_1204/. VRAM-Summe <= 7000 MiB, RAM 15 GB (anderer Agent rechnet parallel).

## Verbote
Kein RunPod. Nicht nach main mergen/pushen. Keine Sollwerte lockern, bauweise_bilanz-Regeln nicht aendern. Im Hauptbaum nichts anfassen, nie git stash / git add -A.
Nicht anfassen: render_kern/gpu_*/Stufen-Parallelisierung (anderer Agent), balkenkopf/ortsteine/fenster_f03 (anderer Agent).

## Bericht
Fehlerliste zuerst; Skill-geladen-Zeilen; je Element: vorher/nachher + Quelle der Gestalt + Codezeile; "BAUWEISE nachher: x/N" aus der Kurzkette; Bilder; Test rot->gruen woertlich; Zweig + Commits.

## Nachtrag 04.12. 13:45 (maschinelle Befunde seit Auftragserstellung)
- ABW67 (tools/v3_vergleich.py, Bild /media/oem/rcdaten/tmp/v3vergleich_1204/werkzeug/diff_west.jpg): Band in Uhrhoehe Nord schief, West dicke vorstehende Platte, Sued schraeger Doppelbalken -> passt zu #139 Band f01 / #145 Gesims f02 (Ausladung ANNAHME). Nach deinem Fix `tools/py tools/v3_vergleich.py ...` (Aufruf im Kopf der Datei) auf deinem STL laufen lassen: die Flecken in Bandhoehe muessen kleiner werden.
- KET70: Kurzkette mit `--stufen bauplan_oeffnung_bauart` laesst `bauplan_sohlbank` nicht nachlaufen -> BAUWEISE faelschlich -2 (Sohlbank f00/f03). Bei deinem Vorher/Nachher beruecksichtigen bzw. bauplan_sohlbank mitnehmen.
- Kurzkettenstand stand_20261204_091442: Fingerabdruck ist gerade gestoert (Irrlaeufer `_teil_fotos.json` im Bestand-Zonenordner, GPU-Agent behebt das). Wird die Kurzkette mit "STAND NICHT GESCHLOSSEN" abgelehnt: nichts im Bestand-Ordner anfassen, melden und warten.
- Ab ~14:15 laeuft die volle Kette (Lauf A, danach Lauf B, bis etwa 17:30). Waehrenddessen nur Code/Tests; Kurzketten nur ueber tools/job_start.sh (lehnt bei RAM-Ueberbuchung ab, dann spaeter). Bis Lauf B fertig ist, wird nichts nach main gemergt.
