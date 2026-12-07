# Übergabe 07.12.2026 13:30
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME.

## Auftrag
- Ziel: Schwabentor (schwabentor-1122) druckfertig in Miniatur-Wunderland-Qualität aus Fotos; Abweichungsfinder = Motor; Erfolg nur im Bild + Schwere-Summe sinkt.
- Nutzer 07.12. (Handy-Screenshot Nord-Galerie): „Du hast das Dach kaputt gemacht"
- Nutzer 07.12. 13:10: „Warum wurde es nicht automatisch gefunden? Suche die Ursache. Fixe den Fehlersucher. Beweise, dass der Fehlersucher den Fehler gefunden hätte. Lege einen Skill dafür an" <- HAUPTAUFTRAG, offen
- Nutzer 07.12.: „Weiter und 3d html. Kommt Speedup?" / „Wann konvergieren wir" (Antwort: kein Datum ohne Zielsumme; Finder-Reihe je Lauf nachliefern)
- Verdeckte Abnahmeliste (nie an Agenten, Agenten-Wächter blockt Überschneidungen): ~/.claude/projects/-home-oem-git-rc-park/verdeckt_abnahme_1130.md.

## Erledigt und geprüft
- main1207c fertig (rc 6, 117 min vs 115 in 1207b, 0 Cache-Treffer = Lernlauf; BAUWEISE 62/66). Stand eingefroren: /media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261207_103053.
- Handy-3D aktualisiert: https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf v4 (main1207c + main1206a), Skill handy-3d korrigiert (--stand_start = Index).
- TOR123 (West f03 Rückschritte) + TOR124 (Vordach Nord-Galerie flach) eingetragen; Beweisbild modelle/schwabentor-1122/bestand/beweis_vordach_flach_1207.png (STL-Dachoberkante 222,3 mm in 1206a-d -> 201,4 mm in 1207c).
- Zweig abw108-anbau-wandlage entschieden (in abw109 aufgegangen).
- Abnahme-Agent: tor119-121 ANNEHMEN, tor122 ANNEHMEN mit Auflage (Kette reicht --vorlauf nicht durch; Docstring-Stelle), abw109 NACHBESSERN (Beleg Finder < 45,6 + Bild fehlt), bestand-west-phantom ANNEHMEN (Bestand-Ersatz = Nutzerentscheidung).
- int1207d (Worktree /media/oem/rcdaten/rc-park_wt/int1207d, Zweig int-integration-1207d) = tor119-121 + tor122 + abw109 + Fix 4062df472 (turm_vektor Alias DPK; Import-Prüfer grün). Schnelltest dort: 3 Fehler -> 1 behoben, 2 alt auf main (Befund-Status 35 offen, „Eine Fotowahl" fassade_fein).
- TOR124 Ursache (Agent, Zweig worktree-agent-a1584e15e1f58ea96, gepusht, NICHT abgenommen): vorbauten_bauplan verwarf die gefundene Dach->Wand-Kante (Uneinigkeitskarte kippt mit Fotosatz), fiel still auf ANNAHME-Formel z 17,03 statt 20,21; Auslöser Anzug b38592e25. Fix: Gegenprobe aus Einzelfotos (anschluss_einzelfotos) + bestand_tor.vordach_masse (ANNAHME-Gestaltmaß = rot). Test vorher 10 Fehler, nachher grün. Stufenaufruf mit Fix: z_anschluss 20,25, Profil geschweift 14/15; seitlich weiter -0,17 m (offen). STL nicht neu gebaut.
- FINDER-LÜCKE (meine Analyse, belegt): Abweichungsfinder SAH das Vordach (main1207c Fleck #3 fehlt_kante Nord z 20,2, 46/47 Fotos, q 0,98, S 1,416; Bild .../stand_20261207_103053/aussen/.../bilder/b003.jpg), aber (1) Finder in der Kette nur Hinweis, vergleicht nie gegen Vorlauf, (2) Summe fiel 47,36 -> 44,14 (lokaler Rückschritt geht unter), (3) Fleck-Abgleich ungepaart taugt nicht: Nullkontrolle (5 Fotos weg/getauscht) neue Flecken bis S 4,10, gepaarte Anstiege bis +1,85 > echter Fall +1,10; Belegfoto-Zuwachs bis 32 Fotos; Restwert je Foto Rauschen 0, aber nicht örtlich. (4) Bauteilbeschriftung ortsteine/eckquader statt Vordach.
- Neues Werkzeug tools/aenderung_foto_tor.py (Zweig aenderung-foto-tor e7e11e366, gepusht, WIP): rendert alt+neu STL je Kamera, bewertet nur geänderte Pixel (fehlt/zuviel Kante, Modell im Himmel), Voxel-Abstimmung über Fotos. Lauf 1206d->1207c (250 s, 159 Kameras): Vordach = Region #2 SCHLECHTER (z 11-22, x 2,4-5,6; 83 schlechter / 36 besser); Bild /media/oem/rcdaten/tmp/aenderung_tor/1206d_1207c/bilder/r02.jpg zeigt rot genau die fehlenden Dachflanken. ABER 71 Regionen schlechter -> zu laut; Ursache teils Nachbarhaus-Verdeckung (Fremdverdecker eingebaut, Lauf mit Verdecker lief beim Übergeben, Ergebnis siehe unten).

## Läuft gerade
- FERTIG 13:26 rc 0 (GRUEN, ungesichtet: Bild + Finder-Summe noch nicht angesehen): Sammel-Kurzkette kurz-int1207d · Log /media/oem/scan/rc-park_daten/job_logs/kurz-int1207d.log (Stufenzeilen in /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261207_125541/kurzkette.log; 13:23 bei bauweise_bilanz/stand_gegenmessung) · Prüfen: `grep -E "JOB_ENDE|KURZKETTE (ROT|WARNUNG|BAUWEISE|ERGEBNIS)|RUECKSCHRITT" <log>` · Folgeschritt: Skill sammel-kurzkette Schritt 4 (Bild zuerst, abw109 nur mit Finder < 45,6). TOR124-Fix ist NICHT drin -> Vordach bleibt dort flach.
- FERTIG: aenderung_foto_tor mit Fremdverdecker: weiter 71 Regionen schlechter / 70 besser, Vordach weiter #2 (74 schlechter / 32 besser) -> Verdeckung war NICHT der Hauptgrund des Laerms; naechste Vermutung: viele echte Aenderungen 1206d->1207c (Nacht-Merges) + Detailkanten. Gegenlauf 1206c->1206d noetig · Log /media/oem/rcdaten/tmp/aenderung_tor/1206d_1207c.log · Ausgabe .../1206d_1207c/{aenderung_foto_tor.json,bilder/rNN.jpg}.

## Nächste Schritte
1. Ergebnis aenderung_foto_tor (Log oben) lesen: Zahl Regionen schlechter, r01..r05 ansehen; ist das Vordach weiter vorn und sind die anderen echt? Fehlalarme -> Ursache je Klasse (Verdeckung, Detailkanten, Kamerarahmen).
2. Präzision belegen: Gegenlauf 1206c->1206d (`tools/py seg tools/aenderung_foto_tor.py modelle/schwabentor-1122/objekt.json --alt /media/oem/rcdaten/tmp/viewer_1206/main1206c.stl --neu /media/oem/rcdaten/tmp/viewer_1206/main1206d.stl --aus /media/oem/rcdaten/tmp/aenderung_tor/1206c_1206d`) + Nulllauf (alt = neu -> 0 Regionen). Erst dann Schwellen (QUOTE, STIMME_M) begründen, ins Schwellenregister.
3. Test tools/test_aenderung_foto_tor.py (Attrappe: Dach abgesenkt -> SCHLECHTER; gleiches STL -> 0; Verbesserung -> besser), Schnelltest-Eintrag.
4. In gesamtkette nach Stufe abweichungsfinder einbauen: Bezug = STL des neuesten eingefrorenen Stands; Zeilen „RUECKSCHRITT AENDERUNG ..." (lauf-auswerten greppt RUECKSCHRITT); Modus melden. Zweig aenderung-foto-tor.
5. Skill anlegen: .claude/skills/fehlersucher-luecke/SKILL.md (Nutzerfund, den der Finder nicht meldete -> Finder-JSON des Laufs am Ort prüfen, Vorlauf-Vergleich, Ursache-Klasse, Werkzeug/Test, Beweis mit altem Stand). Eintrag in CLAUDE.md „Bei Aufgabe X".
6. Agent-Abnahme TOR124-Zweig (3d-agent-abnahme), dann zusammen mit int1207d in neue Sammel-Kurzkette; Ziel: Vordach STL wieder ~222 mm.
7. Finder-Summe je Lauf als Reihe liefern (Konvergenzfrage des Nutzers).

## Entscheidungen des Nutzers
- ✓ Duldung TOR96/102/119/120/121 galt nur für main1207c (abgelaufen).
- ? TOR121 widerlegt + Bestandszone fenster_tuer_f04 zurücksetzen.
- ? TOR96 Galerie-Konsolen ohne Beleg; TOR102 ortsteine_f03_z93-261.
- ? Bestandswerte per bestand-west-phantom ersetzen.

## Fehler und Lehren dieser Sitzung
- Rückschritt Vordach steckte schon in main1207b; ich meldete 1207b als besser, ohne das Dach zu sehen (Bild nur verschickt, nicht verglichen). Lehre: Finder-Top-Liste + Vorlauf-Vergleich je Lauf Pflicht -> genau Schritt 4/5.
- ETA-Schätzungen mehrfach zu früh (12:20 statt 12:28 Lauf, Kurzkette 40-60 min ANNAHME, läuft >30 min).
- Kurzkette verweigert fassaden_kette (Gruppe nicht teilbar) -> Skill sammel-kurzkette nennt das, Änderung fassaden_kette.py nur im vollen Lauf geprüft.
- Agenten-Wächter blockte Auftrag mit Wortlaut nahe der verdeckten Liste -> nur Befund-ID + Messdaten übergeben.

## Wichtige Pfade und Befehle
- STL-Stände: /media/oem/rcdaten/tmp/viewer_1206/main1206{a,b,c,d}.stl, /media/oem/rcdaten/tmp/viewer_1207/main1207c.stl (1207b-STL nicht gesichert).
- Nullkontrolle-Läufe Finder: /media/oem/rcdaten/tmp/konv_rauschen/{null,null_gemischt,null_vor_merge}/{A,W,R,D1,D2,T1,T2}/abweichungen.json.
- Finder-JSON je Stand: /media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_*/repo/modelle/schwabentor-1122/audit/abweichungen.json.
- Analyseskripte (Scratch, flüchtig): /tmp/claude-29999/s/299223862822/scratchpad/{gal.py,hoehe.py,band.py,band2.py,rest.py}.

## Offene Zweige
- int-integration-1207d (Sammelstand, Kurzkette läuft; gesichert origin/sicherung-zweige/).
- tor119-121-rueckschritte, tor122-verlust-stufe (angenommen, in int1207d), abw109-absatz-gesims (nachbessern: Beleg fehlt), bestand-west-phantom (angenommen, nicht in int1207d).
- worktree-agent-a1584e15e1f58ea96 (TOR124-Fix, ungeprüft).
- aenderung-foto-tor (WIP Finder-Lücke; Worktree /media/oem/rcdaten/rc-park_wt/aenderung-tor).

## Vorsicht
- TOR123/TOR124 sperren Merges (quelle tor) - richtig so, bis Vordach wieder steht.
- Kein Schnelltest/kein schwerer Job während Kurzkette; GPU-Summe <= 7000 MiB.
- modelle/INDEX.md, tools/INDEX.md, tools/index/test.md lokal erzeugt -> nicht committen.
