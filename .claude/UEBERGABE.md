# Übergabe 10.12.2026 17:50
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild+BAUWEISE-Zahl vor jedem Fortschrittssatz (BERICHT-WÄCHTER), Schätzungen = ANNAHME. Nutzer ist sehr ungeduldig, schimpft, will SICHTBAREN Fortschritt am Modell; auf Beschimpfungen nicht eingehen, weiterarbeiten.

## Auftrag
- Nutzer: „Ich will einfach möglichst schnell die Methode verbessern, dass wir aus Fotos ein druckbares 3D-Modell bekommen." „Wann verbessert sich das 3D-Modell?" „Der Brunnen und die ausladenden Füsse fehlen. Untersuche die Methode." „Ich hab genug Fotos" (stimmte: Kameras reichen, der Finder verliert sie). „Du weisst, wo du was geändert hast und musst nur diesen Bereich prüfen" (-> Zonen-Tor).
- Stehend: max 2 Agenten + 1 Kette (heute oft überschritten); Agentenaufträge mit „Planschritt: <ID aus plan_befunde_2026-12-10.md>", „Quelle:" (maschine/tor/kette/…), „BAUWEISE vorher:", „Skill geladen:"; nie idle; GPU nicht gleichzeitig mit Agenten-Messläufen belegen.

## Erledigt und geprüft
- Bauweise weiter **55/66** (Bezug 07.12.; „62/66" in Kettenzeilen ist ein anderer Bezug). Das Gesamtmodell hat sich heute NICHT verändert (STL c69d44d1… in int1210k/l/m und main1210c).
- In main gepusht (HEAD fb106a718): Frische per Inhalt statt Code-mtime (Startort-STL-Ursache; main1210c aus Haupt-Checkout = c69d44d1 wie Worktree-Läufe), Uhren/Ebenen-Laufzeit, Finder fehlt_koerper (Schalter AUS) + Sichtanteil/K2/Art ebenenversatz, Kamerawahl nach Sicht + neue Stufen in Kurzkette (MM72/73), Kamera-Bewertung kamera_kanten_guete als Kettenstufe (m1d, MM74, GPU 147 s), Skill `klassen-absicherung`, methoden-review-Workflow erweitert, Review `Doku/projekt/pipeline/methoden_review_20261210.md`, Plan `/media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-10.md`.
- Bestenliste 16 Regionen am Foto entschieden (S01): 2 echte Rückschritte (Durchfahrtsbogen Nord Fasen, Laufgang-Oberkante Nord, beide vom 07.12.), 8 Phantome, 6 unentscheidbar; 7 hängen am fehlerhaften Vorlauf-Bezug stand_20261207_103053 -> Stand neu einfrieren nötig.
- Umgang-Ecken sind im Modell offen mit Eckpfosten = Foto (nichts zu bauen). Brunnen/Füße: S04-Trichter belegt GENUG Kameras (Brunnen 105 taugliche, 44 Standpunkte; Süd/West/Nord je 23-63), Finder verliert sie (105 -> 20: Klassenfilter 'gut' 65, Kasten-Test 20, fester 160er-Satz). Ost: Ort unklar (Nachbarhaus), Treppenturm-Fuß ohne klare Verbreiterung.
- Zonenbau Eckpfosten (Agent a5708c0c, Commit 47398dc91/2bc282d63, Zweig worktree-agent-a5708c0cb7bbbfb9e): Ecke 0 Wand -y Pfostenbreite Foto 0,18 m (4 Fotos) statt Modell 0,37 m -> korrigiert; Hohlkammer im Pfosten geschlossen (bauteile.MASSIV). Nur Zonenbau, NICHT im Gesamtmodell geprüft. Bilder `/media/oem/rcdaten/tmp/pa_pfosten/zone/`.
- Schnelltest hat ~9 fremde Rote (Selbst-Wächter, Befund-Status, kette_urteil Fall 8, Doku-Worktrees, test_abweichung_zuordnung, testgeraet-Kopf, test_kurzkette_ableiten Zeitgrenze unter Last).

## Läuft gerade
- Kurzkette int1210n (main + Eckpfosten-Zweig, Worktree /media/oem/rcdaten/rc-park_wt/int1210n, Start ~17:30, Dienst rcpark-kurz-int1210n, Log `/media/oem/scan/rc-park_daten/job_logs/kurz-int1210n.log`, Prüf: `grep -E "KURZKETTE (ROT|BAUWEISE)|URTEIL" <log>`). Folge: Bild neben Bestand (neben_details), BAUWEISE vorher->nachher, STL-Ecke 0 messen, bei grün/nur-geerbt-rot Eckpfosten-Zweig nach main (Zonen-Tor-Logik).
- Agent a765172fd63260ee4: Zonen-Tor (Voxel-Hashbaum 5 cm, Zweig m2zone-1210 Commit e3b435c08 WIP gepusht). Vorläufig: Zone trägt (Nullpaare 0 Zellen mit Toleranz 1; 805c vs c69d = 92 Zellen im Kasten x -7,9..3,4, y 17,9..19,9, z 0..9,9 = echte Steinänderung am Südsockel). Job s03-zone misst 4 weitere Ketten + Gegenprobe r01/r15 (muss rot bleiben). Rest 60-90 min.
- Agent a81091e99b8398954: S04 Ortsproben des Finders mit allen zugelassenen Kameras (Zweig s04-1210, noch nicht gepusht; auf sicherung-zweige gesichert).
- Fertig, nicht gemergt: b1-1210 (Ergebnis-Wiederverwendung; Gewinn nur ~154 s brutto/~75 s netto je Lauf, bewusst NICHT gemergt), worktree-agent-a5708c0cb7bbbfb9e (Eckpfosten, geht über int1210n).

## Nächste Schritte
1. Kette int1210n abwarten und auswerten (Skill lauf-auswerten, 3d-agent-abnahme): Nebeneinander-Bild, BAUWEISE, Eckpfosten Ecke 0 in STL messen.
2. Zonen-Tor-Bericht prüfen; nur mergen, wenn r01/r15 rot bleiben; danach Stand neu einfrieren (Vorlauf-Bezug fehlerhaft), Duldungen TOR71/72/78 abgelaufen -> Nutzer fragen.
3. S04-Agent: wenn Brunnen/Füße ≥3 unabhängige Standpunkte belegen -> Teilbau je Ort (Skill 3d-teilbau-runde), Seiten einzeln messen, nichts spiegeln.
4. Finder-Bezug nach m1d neu setzen (Ablauf in Doku/projekt/kanten-messen.md, M1d Offen: Beleg einfrieren, Satz, Bezug, Nullpaar, ein Commit); Finder-RAM 9,9 GB > Buchung 7,5 GB prüfen.
5. Zwei echte Bestenliste-Rückschritte als Agentenauftrag (Fasen Durchfahrtsbogen Nord, Laufgang-Oberkante Nord); Eckpfosten Ecke 0/2 Lage 0,1-0,3 m; Ecke 3 Zoomfoto-Posenversatz.
6. Root-Platte: 4,4 GB frei (Grenze Job-Start 3 GB); Worktrees fertiger Agenten erst entfernen, wenn Harness-Sperre weg (nie --force ohne Nutzer-Ja; heute zwei alte per --force auf Nutzer-„Ja" entfernt).

## Entscheidungen des Nutzers
- ✓ Kamera-Bewertung als Kettenstufe; ✓ Merge-Tor je Zone („alles ist erlaubt"); ✓ Methoden-Review erweitern; ✓ alte Dinge entfernen (--force für zwei Martinstor-Worktrees).
- ? Duldungen TOR71/72/78 verlängern oder rot lassen. ? Welcher „Fuß Ost/Südwest" gemeint ist (Bild vom Nutzer nötig). ? Desktop-PC: nicht empfohlen (Engpass ist Prozess).

## Fehler und Lehren dieser Sitzung
- Zu viele Vollketten für Messfixes (bytegleiche STL, je 40-60 min) und Umgang-Ecke als Hebel angenommen ohne vorher zu messen (sie war richtig). B1-Gewinn überschätzt (versprochen 20-30 min, gemessen ~75 s netto). Fünf Agenten gleichzeitig staute GPU/RAM-Buchung (Zonen-Tor hing 75 min). Lehre: erst messen, dann beauftragen; Teilbau je Zone; Agenten früh nach Zwischenstand fragen.
- Agent a5708c0c hat per `cp` in eine Symlink-Laufkopie geschrieben (Klasse 10, wiederhergestellt, Prüfsumme belegt).
- Lehren stehen als Skill `klassen-absicherung`, MM70-74 in tools/methodenmaengel.json, Doku/projekt/kanten-messen*.md.

## Wichtige Pfade und Befehle
- Läufe `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_*` (neueste 2-3 behalten, ältere löschen erlaubt); Review/Trichter `/media/oem/rcdaten/tmp/s04_brunnen/`, Kamera `.../m1c_kameras/`, Finder `.../m1_k2/`, `.../m1d_finder/`, Bestenliste-Bilder `/tmp/claude-29999/s/897979246212/scratchpad/bl/`.
- Jobstart: `tools/job_warten.sh` nur als EIGENER Bash-Aufruf mit run_in_background, kein &/nohup. Hook blockiert Commit bei „gestagten Binärdateien": vor jedem Commit `git diff --cached --stat`.

## Vorsicht
- Haupt-Checkout absichtlich schmutzig (4000+ Dateien): nie `git add -A`/`stash`; nur gezielte Pfade.
- Keine zweite Kette neben int1210n und Agenten-Messläufen.
- Nichts löschen außer alten kurz_*-Läufen und sauberen gemergten Worktrees; verdeckte_abnahme nie lesen.
