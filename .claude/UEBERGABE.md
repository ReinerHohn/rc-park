# Übergabe 06.12.2026 14:00
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME.

## Auftrag
- Ziel: Schwabentor (schwabentor-1122) druckfertig in Miniatur-Wunderland-Qualität aus Fotos; Abweichungsfinder = Motor; Erfolg nur sichtbar im Bild + außerhalb Rauschband.
- Nutzer heute: „Ja, mach das alles. Wann ist es soweit?" · „Passt, Paket A weiterlaufen lassen. Was können wir noch tun?" · „Wenn die Duldungen was helfen, von mir aus ja." · „ja" (Bestandszonen TOR63/TOR60/TOR75 streichen bzw. neu einfrieren) · „Na die Methode muss das automatisch finden." (Durchfahrt innen) · Nutzer will immer zuerst 3D-HTML/Bild.
- Hart: Nutzerbeobachtungen nie an Agenten → verdeckte Liste /media/oem/scan/rc-park_daten/verdeckte_abnahme/schwabentor-1122.json (heute VA-1206-1 Durchfahrt: innen rechteckiger Kasten, nur Fronten gotischer Spitzbogen).

## Erledigt und geprüft
- main @67e963891 (gepusht): Merge int-integration-1206b (8ce367a2e) = int-klein-1206 (Abdeckungslücke, Ressourcenprognose, Schnelltest-GPU-Warteschlange, bedarf-real), uhr-vektor-anschluss (Kreis-Guard: Nord-Uhr rund, Bild /media/oem/rcdaten/tmp/viewer_1206/uhr_f00_alt_neu.jpg), finder-fremd-malerei (fremd_umriss/farbkante_flach/bildfest), vram-je-prozess, paket-a-dachfuss + paket-a2-traufe (Traufe ohne Keil, Riegel aus Fotokanten, Scharfwahl Kameras je Wand 88→172, Stirn aus Kanten 0,26), fleck2-uhr (Zeiger-Kapseln zeitveränderlich).
- Schnelltest int-1206b: 3 Fehler → 2 behoben (temp_ordner, Doku-Budget); Rest Befund-Status-Register. Kurzkette main 8ce367a GRÜN 58/66→58/66; Kurzkette 67e9638 GRÜN.
- Befunde TOR63/71/72/78/82 geduldet bis 09.12. (offen sperrte die Kette: RUECKSCHRITT-SPERRE). Kurzketten-Stand neu: stand_20261206_112940.
- Lauf main1206a (11:29–13:09, main früh): BAUWEISE 58/66, Wandzeit 100 min; „endmodell_tor 8→23 min" war Messartefakt (Fließband), Fix im Zweig lz-endmodell-tor.
- 3D-HTML: /media/oem/rcdaten/tmp/viewer_1206/schwabentor_1206_neu.html (Integration 13:25 / main1206a / Vorlauf / V3).

## Läuft gerade
- Kette kette-schwabentor-main1206b (Start 13:39, main @67e963891), Log /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main1206b.log, Ende ~15:20 (`grep ^JOB_ENDE`).
- Agent finder-innen (Worktree /media/oem/rcdaten/rc-park_wt/finder_innen): Finder sieht Innenflächen von Durchgängen kaum (BL15).
- Agent paket-a3-dachfuss (…/paket_a3): Dachfuß-Knick 38,35, Rücksprungtiefe, Traufecken-Schiefe, Kopfbänder.

## Nächste Schritte
1. Bei JOB_ENDE: neben_details.jpg neben bestand/ ansehen + SENDEN, 3D-HTML (`tools/py tools/viewer_staende.py --aus … --start … --stand "Name=stl=Notiz"`), BAUWEISE, `python3 -I tools/laufzeit_vergleich.py <main1206a.log> <main1206b.log>` (Wand-Rechnungen parallel? Cache-Treffer?), Skill lauf-auswerten, Stand einfrieren.
2. Gepaarte Finder-Messung alt (main1206a-STL /media/oem/rcdaten/tmp/viewer_1206/main1206a.stl) vs neu mit gleichem Finder + Nullkontrolle neues Rauschband (abweichung_rauschen.py messen).
3. int-integration-1206c (Worktree /media/oem/rcdaten/rc-park_wt/int_1206c, gepusht): finder-zerlegen, paket-d-durchfahrt, kaesten-uhr (Mehrheitsregel), rueck-fenster-f03f04 (verwaiste Bestandszonen), lz-endmodell-tor. Einzeltests grün; Schnelltest + Kurzkette nach Kette, dann main. cache-inplace (Zweig, nicht in 1206c) erst danach + Bitgleich-Prüfung.
4. Bestandszonen TOR63/TOR60/TOR75 streichen/neu einfrieren (Nutzer „ja"; tools/bestand_zone_neu.py braucht Bau-Lock → nach Kette). TOR63 → widerlegt (Beweis bestand/beweis_tor63_f03_loch_1206.jpg im Zweig rueck-fenster-f03f04).
5. Offene Bauaufträge: linke Konsole Süd-Uhr als Fensterloch gebaut, rechte Konsole zu hoch; Ziffernring (25 % Fleck 2); Ortsteine #89/#90.

## Entscheidungen des Nutzers
- ✓ Duldungen bis 09.12.; ✓ Bestandszonen TOR63/60/75 streichen/neu einfrieren; ✓ Paket A weiter; ✓ Laptop auf Balkon empfohlen.
- ? Fotos: Süd-Durchfahrt schräg nach oben (3 Stück), West/Nord-Traufe erhöht.
- ? Remote Control: Nutzer soll `/remote-control` tippen.

## Fehler und Lehren dieser Sitzung
- Befunde auf „offen" gesetzt statt geduldet → sperrte Kette (Lehre: offene Tor-Befunde blockieren Langlauf).
- „endmodell_tor-Rückschritt" gemeldet, war Messartefakt; Durchfahrt „geschlossen" gemeldet, war Zwischen-STL.
- Commit während Kurzkette → Kurzkette rot. Agentenberichte („alle gelben Linien korrekt") am Bild geprüft: stimmte nur halb.

## Vorsicht
- Nie tools/ in main committen, während eine Kette läuft; max 2 Agenten + 1 Kette; nie pkill; .claude/settings.json + rueckschritt_waechter.py nicht anfassen.
- masstabelle.json im Haupt-Checkout trägt lokale beobachtungen_offen (nicht committet, Sicherung scratchpad merge_1206b).
