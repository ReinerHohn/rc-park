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

- 07.12. nachm.: aenderung_foto_tor 2. Fassung (Zweig aenderung-foto-tor 4e566a608, gepusht): Finder-Lineal (AF.foto_messen alt+neu), oertliche Netto-Verrechnung NETTO_R=1, Voxel-Cache voxel_je_foto.pkl + --nur_regionen; Test rot auf 1. Fassung / gruen; Schnelltest-Zeile; Skill fehlersucher-luecke + CLAUDE.md-Zeile (beides nur im Zweig). Ergebnisse /media/oem/rcdaten/tmp/aenderung_tor/*_v3: 1206d->1207c Vordach #2 (L 456, Bild r02; #1 West-Fenster z 24 = TOR123), 64 Regionen; Gegenlauf 1206c->1206d 24 Regionen, Durchfahrt-Fehlalarm weg, #1 Traufe z 38 (L 244, evtl echt); Nulllauf 0. Laufzeit ~380 s.
- Lehre: Netto ueber GANZE Region verlor das Vordach (61 Fotos netto besser durch Verbesserungen daneben) -> nur oertlich. Rohe Canny-Kanten = Textur-/Durchfahrt-Laerm -> Finder-Lineal.
- Kurzkette int1207d rc 0, aber Zeilen BESTAND RUECKSCHRITT oeffnung_bogen_f00 F1 0.381->0.140 und fenster f03 West fehlt (TOR123-Klasse); Bild noch nicht angesehen.

## Läuft gerade
- nichts (aend-drei3 fertig).

## Nächste Schritte
1. Praezision: 64 Regionen -> Bilder r03..r08 (v3) je Klasse echt/Fehlalarm einordnen; Melde-Schwelle nur aus Klassen begruenden (nicht aus dem einen Fall), Schwellenregister.
4. In gesamtkette nach Stufe abweichungsfinder einbauen: Bezug = STL des neuesten eingefrorenen Stands; Zeilen „RUECKSCHRITT AENDERUNG ..." (lauf-auswerten greppt RUECKSCHRITT); Modus melden. Zweig aenderung-foto-tor.
5. Zweig aenderung-foto-tor: Schnelltest im Worktree (tools-pruefen), dann Abnahme + Merge (Skill + CLAUDE.md-Zeile kommen damit nach main).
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
