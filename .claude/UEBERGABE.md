# Übergabe 13.12.2026 00:25
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME. Tokens sparen (cut/head, Warter statt Polling).

## Auftrag
- „Ich habe gesagt Methode und nicht auf Einzelheiten fixieren." · „wir können ja nicht Speziallösungen für alles finden … generelle Methode" (Beispiel Münster; Treppenturm = Rundkörper PLUS Verbindung zur Hauptwand)
- „Entscheide du. Wie gesagt, ich will den so gut wie V3 werden." · „die Uhr ist doch nicht gut. Das ist doch nicht V3-Niveau." · „beweise mir, dass du ein Ziel hast, wie wir jetzt da weiterkommen"
- Ziel: Schwabentor automatisch aus der Kette, im Bild Foto|Kette|V3 an jeder Stelle mind. V3; Messung: Bild + Fleckensumme (mit gültigem Rauschband) + BAUWEISE.
- Nutzer ist sehr verärgert (Schimpfwörter). Er versteht Peilung/Sweep inzwischen ungefähr: beide triangulieren; Peilung = Zuordnung bekannt, Sweep = Tiefe durchprobieren.

## Erledigt und geprüft
- Voller Lauf stein1212 (int-stein1212b) fertig 23:33, JOB_ENDE rc=6, 15/177 Stufen rot. BAUWEISE 69/72 (neue Zählregel; Bestand nach gleicher Regel 61/68). Bestand-Tor ROT: Tür f04 F1 0,727→0,548 (seit 04.12.), Fenster f03 West z 34,3 fehlt. NICHT gemergt.
- Bild Lauf|Bestand (groß beschriftet) an Nutzer: Uhr/Laterne/Vorbau besser als Bestand 24.11., Fensterrahmen zackige Platten, Uhr NICHT V3-Niveau.
- 3D-Seite aktualisiert (stein1212 + vorlauf_202819), 6 Pflichtansichten je Stand angesehen: Dach in Frontansichten kontrastarm, Ost/West fast glatt, Stein-Fix nur kleine Änderung Südwand. Link https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf
- Treppenturm: Renders main1206d, kurz_022704, kurz_140240(=173145), vorlauf_202819, stein1212 – ALLE ohne Anschlussdach. Bestand 24.11. hatte LoD2-Kasten als Verbindung (28.11. entfernt). Nutzer besteht: am 12.12. im HTML gesehen – auf Platte nicht gefunden, Screenshot erbeten (offen). Befund KET185 eingetragen (af8c4b405). Finder meldet die Stelle (stein1212 Befund #3 fehlt_kante [0.5,21.3,12.6] S 2,31).
- Zweige entschieden (.claude/zweige_entschieden.json, gepusht): massliste-uneinig-1212 zurückgestellt (Nutzerfrage offen), fassade-je-wand-1212 Merge erst nach vollem Lauf (Test 14 ok selbst nachgeprüft), uhr-mond-1212 NICHT übernommen (Uhr nach V3 mit fester Zeit).
- Agent fassade-je-wand fertig (Commit 350fa9277, gepusht). Haken: geändertes Objekt-STL → alle Fotostein-Wände neu → 0 min gespart (ANNAHME Normalfall). Prüfkopie fjw_nullpaar gelöscht (Nutzer „Wie du denkst").
- Plan-Schleife 13.12. (modus plan): /media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-13.md, Skeptiker hält NICHT (Uhr ist schon Vektor-Baukasten → Problem Lage/Innenfeld; Rauschband fehlt für Finder 4c541f2ce05c; Schnelltest-Befund 5 Tage alt; Zweigstau).
- Entscheidungen von Claude (Memory project-allgemein-statt-speziell-1212): keine Besitzer-Regel; Grundschicht Fotokanten + Anschlusskanten, Finder einzige Arbeitsliste, Familien nur Beschleuniger; Freiform (Münster) später.

## Läuft gerade
- Agent U1 „Wandebene + Uhr nach V3" (Worktree, Zweig uhr-v3-1213, opus): allgemeine Stufe Wandebene je Seite aus Foto-Peilung → audit/wandebenen.json; Uhr Nord/Süd darauf (Mitte/Ø aus ≥ 3 Fotos, Baustein zifferblatt, feste Zeit, Zeiger 0,20 m davor); Bild Foto|alt|neu|V3. Danach: Skill 3d-agent-abnahme.
- Agent fleck-gestalt-1212 (Worktree .claude/worktrees/agent-a174e5eb547b709f6): Nullkontrolle grün, RCPARK_LUECKEN_FLECK_BAUEN=1 Standard, Stufe-1-Textur-Probe; voller Schnelltest lief, Handback ausstehend. Danach Kurzkette + Bild Treppenturm (Anschluss muss sichtbar sein), sonst kein Merge.
- Job rcpark-rauschen-stein1212 (Rauschband Finder 4c541f2ce05c, STL d290ea7f = Lauf): Log /media/oem/scan/rc-park_daten/job_logs/rauschen-stein1212.log, Ausgabe /media/oem/rcdaten/tmp/rauschen_stein1212, Ende `JOB_ENDE rc=`. Danach tools/abweichung_rauschen.json prüfen, stein1212 in den Konvergenz-Verlauf nachtragen (Plan S0b).
- rcpark-handy-1211 (Viewer-Dienst) läuft weiter.

## Nächste Schritte
1. Rauschband-Ergebnis lesen: `tail -4 /media/oem/scan/rc-park_daten/job_logs/rauschen-stein1212.log`; Verlauf nachtragen (S0b).
2. S0a: Nord-Konvergenz-F1 0,607→0,573 im Lauf stein1212 klären + Bestand-Rückschritte Tür f04 / Fenster f03 West (Ursache), dann Merge-Entscheid int-stein1212b (3d-zweig-einpflegen nur bei Gewinn ohne Rückschritt).
3. Haupt-Checkout erst danach `git checkout main`; Laufausgaben (modelle/…, messprotokoll K-*.json, masstabelle.json) nicht blind committen.
4. Handbacks U1 + fleck-gestalt abnehmen (3d-agent-abnahme): Bild gegen V3 bzw. Treppenturm-Render (modell_ansicht.py, Kamera --von 9 31 19 --nach 0.5 21.5 11.5 und --von 9 26 17 --nach 1 22 12.5).
5. Laut Plan danach: A Nord-Vorbau (Schwere 9,6), E Wandflächen S5 (8,9), C1 Traufkasten (5,45); S0d Schnelltest heute messen.

## Entscheidungen des Nutzers
- ✓ Entscheide du (Methode, Zweige). ✓ Fassade je Wand umbauen. ✓ Prüfkopie löschen. ✓ Duldung 7 TOR bis 16.12.
- ? Massliste-Tor streng (uneinige Fotos rot) · ? Ja zum Löschen gemergter Worktrees · ? Ostwand-Fotos f02 · ? Screenshot des Stands mit Treppenturm-Anschluss (12.12.)

## Fehler und Lehren dieser Sitzung
- Treppenturm: zuerst nur Stände ab 06.12. geprüft und „war nie da" gesagt – Bestand 24.11. hatte Verbindung. Lehre im Wissensbaum Doku/projekt/bauteile-kreis/formfamilien.md (12.12. nachts): Teil entfernen = prüfen, was es mitgetragen hat; gemeldet ≠ gebaut.
- „Uhr besser als Bestand" als Fortschritt verkauft – Maßstab ist V3, nicht Bestand.
- Erklärung Sweep/Peilung mit Fernglas-Bild verwirrend; tragfähig: Zuordnung bekannt (Peilung) vs. Tiefe durchprobieren (Sweep).
- Agenten-Wächter: Agentenauftrag braucht Quelle (maschinell), BAUWEISE vorher, Planschritt aus Plan ≤ 24 h; Nutzerzitate nie in Agentenaufträge.

## Wichtige Pfade und Befehle
- Vergleichsbilder: /tmp/claude-29999/s/679559159377/scratchpad/{neben_lauf_vs_bestand.jpg, tt_vergleich.jpg, ts_both.jpg} (flüchtig).
- Viewer-Stände: /media/oem/rcdaten/tmp/viewer_1212/ (stein1212.stl, vorlauf_202819.stl, schwabentor_wolke.html); ältere STL in viewer_1206/1208/1211.
- Pflichtansichten: /media/oem/rcdaten/tmp/ansicht_pflicht/bilder_fd42aa97707d0a91/.

## Vorsicht
- Haupt-Checkout steht noch auf int-stein1212b mit Laufausgaben (uncommittet) – nur gezielte Pfade committen.
- kaufhaus_grob3_teile/*teil_03.stl (> 1 MB) nie committen. Max 2 Agenten (U1 + fleck-gestalt laufen) + 1 Kette. rcdaten 95 % voll (97 GB frei).
