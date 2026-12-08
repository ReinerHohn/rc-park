# Übergabe 08.12.2026 23:50 (Stand nach PC-Ausfall)
## Stand 08.12. (gilt vor dem Rest dieser Datei, der ist vom 07.12.)
- PC fiel nach 23:06 aus, kein Job läuft. main (448649e3d, West-f03-Fixes) und int-integration-1208i/1208b gepusht bzw. nach origin/sicherung-zweige/ gesichert.
- Kurzkette kurz_20261208_220518 (Codestand ac281d8a5, int-integration-1208j, Log job_logs/kurz-int1208k.log) = ROT: Bestenliste-Rückschritt 22 Regionen, v.a. Dach/Traufe (z 37-38 m). Nicht mergen. Zwischen Vorlauf 0e3bd4546 und ihr liegen nur 897debfce + 448649e3d (beide schon auf main).
- Agent läuft: Ursache Dach-Rückschritt (Fix, Rauschband oder geerbt). Bericht prüfen mit 3d-agent-abnahme.
- Nächste Schritte: Agentenbericht; Dach am STL beider Läufe messen; Bild neben Bestand zeigen; erst dann Handy-3D/Merge. Methoden-Messpruefer meldet 17 hohe Befunde (eingabe_verlust, veraltete_kopie, rauschband_fehlt).

---
## Älterer Stand 07.12.
# Übergabe 07.12.2026 16:57
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME. Nutzer ungeduldig ("Ich will Speed") – ETA nur mit Messung, lieber später als zu früh.

## Auftrag
- Ziel: Schwabentor (schwabentor-1122) druckfertig in Miniatur-Wunderland-Qualität aus Fotos; Abweichungsfinder = Motor.
- „Du hast das Dach kaputt gemacht" (Vordach Nord-Galerie flach seit main1207b) + „Warum wurde es nicht automatisch gefunden? ... Fixe den Fehlersucher. Beweise ... Lege einen Skill dafür an" -> ERLEDIGT bis auf Merge (s. u.).
- „Hat jetzt die 3D-HTML einen Fortschritt?" -> Vordach-Stand in 3D-Seite bringen (Skill handy-3d), sobald Kurzkette grün + Bild.
- „Suche nach ungemerged fixes" -> erledigt (Allowlist, 4 Abnahmen).
- „Die GPU wird so wenig benutzt ... Suche noch weitere Dinge, die auf die GPU können" / „parallel beides machen" -> GPU-Agent läuft.
- „Ich will Speed. Ich muss möglichst schnell reich und selbstständig werden."
- Verdeckte Abnahmeliste: ~/.claude/projects/-home-oem-git-rc-park/verdeckt_abnahme_1130.md (nie an Agenten).

## Erledigt und geprüft
- Ursache TOR124: b38592e25 -> vorbauten_bauplan verwarf Dach->Wand-Kante, fiel still auf ANNAHME z 17,03. Fix (Zweig abnahme-vordach 3d52e1956): Gegenprobe Einzelfotos, z_anschluss 20,25 (20/22 Fotos); bestand_tor meldet ANNAHME-Vordachmass rot.
- BEWIESEN am STL: Kurzkette kurz_20261207_155624 (int1207e + vordach_profil) Vordach-Dachoberkante 222,3 mm = 1206d (main1207c 201,4). Messskript /tmp/claude-29999/s/687068314893/scratchpad/vd_hoehe.py (Punkte x>42, 185<z<260, 110<y<240 mm).
- Finder-Lücke: tools/aenderung_foto_tor.py (Zweig aenderung-foto-tor 33e56d4f4): Finder-Lineal alt+neu je Foto, NETTO_R=1. Beweis 1206d->1207c Vordach Region #2 (Bild /media/oem/rcdaten/tmp/aenderung_tor/1206d_1207c_v3/bilder/r02.jpg), Nulllauf 0, Gegenlauf Durchfahrt-Fehlalarm weg; noch 64 kleine Regionen (Präzision offen). In gesamtkette als Hinweis-Stufe aenderungs_tor (Top-5 „RUECKSCHRITT-KANDIDAT AENDERUNG"), tor_inventar-Eintrag, Test test_aenderung_foto_tor (rot alt/grün neu), Skill .claude/skills/fehlersucher-luecke + CLAUDE.md-Zeile (nur im Zweig).
- Abnahmen: abnahme-flaechew (flaeche_w 22,1->4,4 s echtes STL, gleich), abnahme-wolke-freiraum (Veto, ohne Aufrufer), a0573651 überholt (main b927222e0). KET125 widerlegt (0,140 war Stand-STL, geerbt); Zweig ket125-bogensteine (Fasentiefe belegte Seite, Zone 0,25->0,53).
- Sammelzweig int-integration-1207e (Worktree /media/oem/rcdaten/rc-park_wt/int1207e) = main + abnahme-vordach + abnahme-flaechew + abnahme-wolke-freiraum + aenderung-foto-tor + ket125-bogensteine (enthält int1207d). Schnelltest: nur 3 main-Altfehler (Befund-Status, Eine Fotowahl, Wissensbaum-Lücke).
- Allowlist Doku/projekt/pipeline/zweige_bewusst.md (26 Zweige mit Grund) + .claude/zweige_entschieden.json (Sammelzweige).
- schnelltest: test_kantenstufe_kreis 785->70 s, test_stoer_sicht 790->59 s auf GPU (27124fd2a, voller Schnelltest damit noch NICHT gelaufen). 10 weitere CPU-erzwungene Tests: GPU bringt keine Wandzeit (gemessen).
- Skill sammel-kurzkette: Vordach-Stufen immer gemeinsam (bauplan_vorbauten,bauplan_vordach_profil,bauplan_vorbau_beleg,bauplan_vorbau_fototor), am STL messen.

## Läuft gerade
- Kurzkette rcpark-kurz-int1207ec (3. Versuch, mit faulthandler) · Log /media/oem/scan/rc-park_daten/job_logs/kurz-int1207ec.log, Stufen in /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_<zeit>/kurzkette.log · 16:55 bei bauplan_linien, ETA ~17:10 (ANNAHME) · Prüfen: `grep -E "JOB_ENDE|KURZKETTE (ROT|BAUWEISE)" <log>` · Vorlauf (kurz_20261207_155624) brach in bauplan_uhren_variante ab (Kette rc 1, ohne Meldung; einzeln rc 0, kein OOM) = KET126.
- GPU-Agent (Zweig gpu-hebel-1207): Inventar Kettenstufen (endmodell_tor 16 min, bauen 7, abweichungsfinder 6, konvergenz 5,6, bestand_tor 5), Ray-Casting/Zonen-Zuschnitt auf GPU, Überlappung GPU/CPU-Stufen; Dienst rcpark-gpuhebel-prof gehört ihm.
- Agent Kurzkette-Stufen-Ableitung (Zweig kurzkette-stufen-ableiten): Stufen aus geänderten Werkzeugen + nachgelagerte Verbraucher; Nachweis: muss bauplan_vordach_profil ergänzen.
- Messjob cpuzeit (CPU-Zeit GPU vs CPU für test_abweichung_kantentiefe/traufzone/bestand_tor_buendel) · Log /media/oem/scan/rc-park_daten/job_logs/cpuzeit.log · wartet evtl. auf GPU-Platz · Folge: Tests mit deutlich weniger CPU-Zeit auf GPU umstellen (Nutzer: parallel nutzen lohnt auch bei gleicher Wandzeit).

## Nächste Schritte
1. Kurzkette int1207ec auswerten (Skill sammel-kurzkette Schritt 4): rc, Vordach am STL messen (`tools/py gen /tmp/claude-29999/s/687068314893/scratchpad/vd_hoehe.py neu <stl>`), Bild audit/neben_detail_vorbau_f00.jpg + neben_details.jpg neben Bestand ansehen und SCHICKEN; KET127 fenster_tuer_f04 0,727->0,523 geerbt oder neu?; bricht sie wieder in uhren_variante ab -> Traceback im Job-Log lesen (KET126).
2. Grün -> Skill 3d-zweig-einpflegen int-integration-1207e nach main, kurzkette.py sperre rc 0, bestand-west-phantom mitnehmen (Werkzeug), push.
3. Handy-3D (Skill handy-3d): neuen Stand neben main1207c, Artifact https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf, selbst ansehen, Link an Nutzer.
4. Nachts voller Kettenlauf (kette-schleife) -> Änderungs-Tor erstmals echt; Finder-Summe je Lauf als Reihe liefern.
5. Agentenberichte prüfen (3d-agent-abnahme): kurzkette-stufen-ableiten, gpu-hebel-1207.
6. aenderung_foto_tor Präzision: Regionen r03..r08 (v3) je Klasse einordnen, Meldeschwelle begründen.

## Entscheidungen des Nutzers
- ✓ Löschen der 6 Nacht-Kurzketten (07.12. „Ja").
- ✓ Kurzkette soll Stufen selbst ableiten (Agent läuft).
- ? Bestandswerte West per bestand-west-phantom ersetzen; Bestand oeffnung_bogen_f00 (0,381 vom 25.11.) neu anlegen?
- ? TOR121 widerlegt + Bestandszone fenster_tuer_f04 zurücksetzen; TOR96/TOR102.

## Fehler und Lehren dieser Sitzung
- Stufenliste der Kurzkette ohne bauplan_vordach_profil -> Fix wirkte nur im JSON, STL flach; ich meldete grün zu früh. Lehre im Skill sammel-kurzkette; Klassenfix per Agent.
- KET125 falsch eingetragen: Zahl aus stand_gegenmessung (Stand-STL) statt Lauf übernommen; kurzkette_ergebnis.json sagte GEERBT. Lehre: Rückschritt-Zeilen nur aus kurzkette_ergebnis.json (neu vs geerbt).
- Netto-Verrechnung über ganze Region verlor das Vordach -> nur örtlich (NETTO_R=1); rohe Canny = Lärm -> Finder-Lineal.
- Drei Schnelltests parallel -> Last 188/28; eigenen Schnelltest nie neben Agenten-Schnelltests.
- Kurzketten-Log kürzt Befehlszeilen (Nachstellen scheiterte); ETA mehrfach zu früh (16:55 -> ~17:10).

## Wichtige Pfade und Befehle
- STL-Stände: /media/oem/rcdaten/tmp/viewer_1206/main1206{a..d}.stl, /media/oem/rcdaten/tmp/viewer_1207/main1207c.stl; Kurzkette mit Vordach 222,3: /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261207_155624/repo/modelle/stl/schwabentor-1122_1-87.stl.
- Änderungs-Tor: `tools/py seg tools/aenderung_foto_tor.py /home/oem/git/rc-park/modelle/schwabentor-1122/objekt.json --alt A.stl --neu N.stl --aus DIR` (Objekt aus Haupt-Checkout, sonst "keine Kameras"); `--nur_regionen` wertet voxel_je_foto.pkl neu aus.
- Kurzketten-Stufenliste int1207e: siehe Job-Log kurz-int1207ec.log Zeile „KURZKETTE schwabentor-1122".

## Offene Zweige
- int-integration-1207e (Sammlung, Kurzkette läuft; in tools/integrationszweige.txt). Darin: abnahme-vordach, abnahme-flaechew, abnahme-wolke-freiraum, aenderung-foto-tor, ket125-bogensteine, int-integration-1207d (tor119-121, tor122, abw107/108/109).
- bestand-west-phantom (angenommen, nicht in int1207e). kurzkette-stufen-ableiten, gpu-hebel-1207 (Agenten laufen).

## Vorsicht
- Worktree /media/oem/rcdaten/rc-park_wt/int1207e nicht anfassen, solange Kurzkette läuft. Kein eigener Schnelltest neben Agenten-Schnelltests.
- 5 alte hängende schnelltest.sh-Prozesse im Haupt-Checkout (6-12 h alt) – Herkunft unklar, nicht beendet.
- /media/oem/rcdaten 43 GB frei; Kurzkette braucht ~21 GB.
- modelle/INDEX.md, tools/INDEX.md, tools/index/test.md und viele modelle/*-Ausgaben lokal geändert -> nicht committen.

## NACHTRAG 07.12. 19:45
- Gemergt + gepusht: kurzkette-stufen-ableiten (1ab7dde7b), int-integration-1207e (910bab7ee), bestand-west-phantom (3061de86e).
- Kurzkette kurz_20261207_162909: rc 0, Vordach-Hoehe 222,3 = 1206d. ABER Nutzer: "Gestern war das Vordach, also der Balkon perfekt" -> Vorbau Nord gegen 1206d schlechter (Phantom-Balken links, Dach rechts ~0,35 m schmaler, Klotz rechts unten [nur verdeckt]). Maschinell: aenderung_foto_tor 1206d->1207c r04/r06 = TOR125/126 (63baa324a). Agent im Worktree arbeitet daran (Ursache, Fix, Finder in Kette).
- Handy-3D NICHT veroeffentlicht (Rueckschritt gegen 1206d). Gebaut liegt /media/oem/rcdaten/tmp/viewer_1207/schwabentor_wolke.html.
- Verlaufsbild Vorbau aller Staende: /tmp/claude-29999/s/486672027116/scratchpad/vd/vordach_verlauf.jpg

## NACHTRAG 07.12. 19:10
- Nutzer-Reihenfolge: erst Agent "Kurzkette echt parallel" (laeuft seit 19:10), DANACH Agent Wolken-Tor: Streuanteil ausserhalb Objekt als Tor (alt vereinte Wolke 5,0 %, Kette 0,5 %), wolke_tiefen_freiraum fest in der Kette, Fremdquellen (Video/Netz) nur nach Konsistenzpruefung als Wolkenpunkte. Nutzer: "ich will in Zukunft so eine saubere Wolke". Bild /tmp/claude-29999/s/486672027116/scratchpad/wolke_alt_neu.jpg
- TOR127-Kurzkette kurz_20261207_181903 ROT (BAUWEISE 60/64 < 62/66, bestenliste kein Urteil rc 2, 44 min) - Agent wertet aus.
- TOR125 Fix dbbb03f6a auf worktree-agent-a7d4bd94a8243bfbd, Kurzkette steht aus.
