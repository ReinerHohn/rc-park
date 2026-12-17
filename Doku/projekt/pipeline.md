# 🏛️ 3D-Pipeline & Validierung  ← [PROJEKT.md](../../PROJEKT.md)
Methoden: `modelle/archiv/METHODE_WAHRZEICHEN_AUS_FOTOS.md` · `METHODE_3D_AUS_ALLEN_DATEN.md` · `METHODE_GEBAEUDEGENERATOR.md` · `PROTOKOLL_VALIDATOR.md` · **Unteräste (vollständig, je Quelleintrag eine Zeile):** [methodik](pipeline/methodik.md) · [validierung](pipeline/validierung.md) · [stufen_graph](pipeline/stufen_graph.md) · [planer](pipeline/planer.md) (Ablaufplaner: Arbeitspakete, Abhaengigkeiten, kritischer Pfad) (Laufzeit: Parallelgruppen, Bau-Cache, Datei-Spur)
Methoden: `modelle/archiv/METHODE_WAHRZEICHEN_AUS_FOTOS.md` · `METHODE_3D_AUS_ALLEN_DATEN.md` · `METHODE_GEBAEUDEGENERATOR.md` · `PROTOKOLL_VALIDATOR.md` · **Unteräste (vollständig, je Quelleintrag eine Zeile):** [methodik](pipeline/methodik.md) · [validierung](pipeline/validierung.md) · [zweige_bewusst](pipeline/zweige_bewusst.md) (Zweig-Inventur, Integrationszweige)
Methoden-Review 08.12. (zwei Laeufe, Rangliste, Erkenntnisse): [pipeline/methoden_review_20261208.md](pipeline/methoden_review_20261208.md)
Methodenmaengel-Katalog 08.12. (62 Maengel, 30 vom Messpruefer `tools/methoden_messpruefer.py` erkannt, 10 von bestehenden Pruefungen, 22 nicht automatisch mit Grund; Rueckblick an 3 Kurzlaeufen): [pipeline/methodenmaengel_katalog.md](pipeline/methodenmaengel_katalog.md)
Finder-Rueckblick 08.12. (5 Faelle, fester Fotosatz, Nullkontrolle 0 / 2-cm-Kontrolle 23 % neue Flecken; Rueckschritte 0/3, Gewinne 1,5/2, Treppendach Rang 84 -> 12): [pipeline/finder_rueckblick_1208.md](pipeline/finder_rueckblick_1208.md)
Finder-Luecke KET147 09.12. (Flecken-Summe blind fuer Lot/Dach-Rueckschritt; gepaarter Restwert je Foto + Restkarte, Rauschband, STL nicht deterministisch): [pipeline/finder_restkarte_1209.md](pipeline/finder_restkarte_1209.md)
Plan über die bekannten Befunde (06.12., Phasen 0–3, vier große Pakete): [pipeline/plan_befunde_1206.md](pipeline/plan_befunde_1206.md)
Messgerät eingefroren + Nullkontrolle Finder 6d876e0a4b0c (17.12., P0-C: Finder bei festem Fotosatz bitgleich, 5 Fotos weg → Summe Schwere ±2,1, Restkarte Fehlurteil „besser“; Kurzkette bricht bei Messgerät ohne Eintrag / STL unverändert ab): [pipeline/messgeraet_nullkontrolle_1217.md](pipeline/messgeraet_nullkontrolle_1217.md)

## Gilt
- **Eine Entscheidung = eine Funktion (03.12., Nutzer: "warum haben wir es nicht schon lange drin?"):** Fotowahl nur in `tools/fotowahl.py` (vorher 10 eigene Fotowahlen, Rueckrechnung keine); Waechter `tools/test_eine_fotowahl.py` im Schnelltest (Altbestand darf nur schrumpfen). Agenten loesen Befunde in der zentralen Funktion, nicht mit einer neuen Sperre an ihrer Stelle. Umgestellt 03./04.12. (Zweig worktree-agent-a8a90821ea27ec75e, Test `tools/test_fotowahl_stufen.py`): `endmodell_tor` (Fotos je ZONE statt je Fassade, Messkameras der K-Dateien), `vordach_profil`, `oeffnung_bauart`, `dach_wandbild` - die alte Logik bleibt nur als geometrischer VORRAT, entschieden wird in `fotowahl.vorrat_waehlen` (Grund je Foto im Bericht, Fehler laut -> alter Weg). In `fotowahl.py` generisch ergaenzt: Volumenzone, Standort, Richtungen, Rechenraster der Stufe, Schaerfe in Metern, schmale Zonen. ALT-Liste 10 -> 6.
- **Drei V3-Entscheidungen als Kettenregeln (03.12., Nutzer bestaetigt):** Fotowahl je Bauteil, Kante aus der Bauart, Suche vom Foto aus (Zone -> Triangulation >= 3 gute Fotos); Rueckrechnung nur Feinschliff. V3-Punkte waehlte der Agent mit Bildansicht. [memory/project-methode-drei-entscheidungen] -> `modelle/PLAN_HANDMODELL_IN_KETTE.md` Stand 03.12. 22:00
- **Jede Seite eigen messen (06.12., Nutzer: "nicht nur hart übernehmen"):** nie Maße per Formfamilie von Nord auf Süd übernehmen; eigene Messwege oder Fotoauftrag erst nach Zählung [memory/feedback-jede-seite-eigen-messen]
- **Modell passt vor Druck (06.12., Nutzer: "das Model muss passen. Der Rest danach."):** erst große Flecken (Dachfuß Ost, Uhren, Süd Mitte, Durchfahrt), Druckvorbereitung danach; keine Kleinfleck-Agenten [memory/project-modell-passt-vor-druck]
- **Zyklus kurz halten (06.12., Nutzer: "das geht alles viel zu lange"):** Agentenzweige gemeinsam per `kurzkette.py sammel` pruefen, voller Lauf nur nachts, Stufen-Cache lernen lassen [memory/feedback-zyklus-zu-lang-sammeln]; Laufzeit-Zweige mit Standard AUS sofort mergen und im naechsten Lauf einschalten, nie zurueckstellen (Cache-Plan 04.12. lag 2 Tage); Kurzkette eines Zweigs immer mit SEINEM tools/kurzkette.py starten (`<worktree>/tools/kurzkette.py --repo <worktree>`), sonst plant main-Code ohne die Planungs-Fixes des Zweigs (06.12. TOR103: Folgestufen fehlten, Kurzkette zweimal falsch rot)
- **Methode statt Einzelfix (08.12., Nutzer: "wir muessen die generelle Methode machen"):** zwei Methoden-Review-Laeufe belegen das Einzelfix-Muster (Rueckschritte aus lokalen Fixes, drei unverbundene Messlatten, Bezug veraltet); erst ein gemeinsames Gut/Schlecht-Urteil je Aenderung, dann Fixes (memory/project-methoden-review-0812-einzelfix-muster, [Review](pipeline/methoden_review_20261208.md)).
- **Kein Hardcoding:** jedes Detail aus dem Foto erkennen → JSON → Generator liest; bei Fehlern den Detektor bauen, nicht den Wert ändern.
- **Feste Schwelle nur mit Klasse + Beleg (25.11.):** neue Modulkopf-Dezimalkonstante in `tools/*.py` → Eintrag A/B/C in `tools/schwellen_register.json`; C (wirkt auf die Gestalt) nur mit Herleitung aus Fotos/Daten, feste Zahl nur als Fallback mit `ANNAHME` im Stufenbericht (Block `schwellen_herleitung`). Tor `tools/schwellen_beleg.py` (Kette + `merge_sperre.sh`). Ausführlich [methodik](pipeline/methodik.md).
- ↺ (20.11. ersetzt für Gebäude aus Fotos: Fotos → SfM → Form aus Fotokanten, LoD2 nur Abgleich — Ast [foto-sfm](foto-sfm.md)) **Alle öffentlichen Daten mergen:** LOD2 = Massing, Luftbild = Dach, Laser = Form, Foto = Detail — nichts raten, wenn eine Quelle existiert.
- **Erst die Realität zählen**, dann bauen; die Zählung des Nutzers schlägt den Detektor.
- **Selbst hinschauen:** Render neben Foto Element für Element; nach jeder Änderung `tools/aenderung_check.py`, sonst git-Revert; nie „verbessert" nur wegen Score.
- Footprint vor dem Bau gegen Luftbild + nDOM gegenchecken; Wahrzeichen halbautomatisch, Masse-Gebäude vollautomatisch aus LOD2.

## Versucht
**Validierung**
- 09.12. · Finder-Bezug beim Einfrieren schreiben + Belegslaeufe in Kurzform schuetzen (S2, WER163/WER161) → ✓ bestenliste_tor aufnehmen/einfrieren schreiben `bestand/finder_bezug.json` (erster: kurz_20261209_204451); echt: Nullpaar gleich, Dach/Lot-Attrappe schlechter; vorab_tor schuetzt 'HHMMSS'-Nennungen (211125/024352 waren geloescht) · [finder_restkarte_1209](pipeline/finder_restkarte_1209.md)
- 09.12. · Finder-Flecken-Summe als Konvergenzmass (Schwellen-Flecken, ungepaart) → ✗ nicht monoton (Lot-Attrappe 60,0 -> 53,6, Nullpaar ±3,1) · ersetzt durch gepaarten Restwert je Foto + Restkarte (`tools/restkarte_vergleich.py`), Erst-Fassung Kappe 4 m/Summe blind fuer Lot ([finder_restkarte_1209](pipeline/finder_restkarte_1209.md))
- 04.12. · Vier Kettenstufen auf die EINE Fotowahl (`tools/fotowahl.py`), Schwabentor alt/neu (`/media/oem/rcdaten/tmp/fotowahl_alt_0412`) → ✓ nicht schlechter · oeffnung_bauart 5 → 8 Oeffnungen gemessen (f03#0 Rundbogen 9 Steine, f01#0 Stichbogen; f01#3 Phantom-"Gewaende" = Traufe weg), Dachwandbild +n scharf statt verwaschen, Vordach seitlich 0,35 statt 0,00 m (15/15 Fotos geschweift), endmodell_tor je Zone eigene Fotos (verwackelte 153336/153340 angesehen raus); offen: endmodell_tor meist weiter 'kein Urteil' (< 3 Blickrichtungen in rueckprojektion.gute_fotos), historische Fotos (commons_orig2__217/218, anderer Bauzustand) kennt keine Fotowahl
- 28.11. · Zweige nie in main (merge-1128 171 Commits neben main, Kette 1128e/f aus main ohne ihn, 2 h; schon 27.11. Kette 1127b gleich; ~100 ungemergte Zweige, ~93 nur lokal) → ✓ Sperre gebaut · `tools/kette_codestand.py` (Git-Stempel + Abbruch ohne Integrationszweig), `tools/zweige_inventur.py` (rc 3), `tools/zweige_sichern.sh`, bestand_tor `code_hinweis` · Lehre: "Merge offen (Hauptagent)" ist kein Zustand - Integrationszweig in `tools/integrationszweige.txt`, Inventur nach jeder Agentenrunde [Unterast pipeline/zweige_bewusst.md]
- 28.10. · programmatische Metriken (Kante/FFT/Blob) für Anzahl/Form → ✗ versagen · Anzahl per Vision-Juror-Ensemble; programmatisch nur Orientierungs-Gate
- 27.10. · Ensemble-Mehrheit als Wahrheit → ⚠ 2/3 wollten rotes Dach, Foto zeigt grün · Foto schlägt Mehrheit
- 29.10. · Validator v1 unkalibriert → ✗ bewertete gute Modelle schlechter als kaputte · an bekannt-guten kalibrieren
- 29.10. · Farb-/Textur-Validator für 3D-Form → ✗ erpressbar (Score 81 trotz flachem Dachdeckel) · Form gegen Laser-nDOM
- 28.10. · selfcheck (Build/Bounds/Watertight/Crops) → ✗ testete die Fehlerklassen nicht · `elementcheck.py` + Quercheck-Suite
- 28.10. · Noten-Juror allein → ⚠ übersieht fehlende Elemente · erst Inventar-Juror, dann Note
- 28.10. · Bogen-Sweep über ARC_BW → ⚠ falscher Knopf · identischer Score über den ganzen Sweep = Parameter wirkt nicht

**Fenster & Formen**
- 28.10. · Fenster stückweise je Symptom fixen (8 Runden Oszillation) → ✗ · erst komplette Foto-Sezierung + Spec
- 28.10. · freie Multiplikatoren auf gemessene Geometrie → ✗ Fenster degenerierten · parametrisch-gültig + Guard
- 29.10. · Oberkirch Auto-Achsen (regularisierte x_fracs) → ✗ revertiert · zurück auf `fassade_messen` [5b6979a]
- 29.10. · adaptive Schwelle im `fenster_zaehler` → ✗ lief in Nachbar/Café · globale Schwelle [4b1a079]
- 29.10. · Detektor-Output wegregeln (Merge/Diamant) → ✗ 14 → 11 Fenster · Detektor fixen, nicht Generator
- 29.10. · Spalten-Projektion / Blob-Detektoren → ↺ SegFormer-ML · versagt bei Treppengiebel, ML farb-robust
- 29.10. · Kornhaus: Symmetrie-Regel statt echter Positionen → ↺ ML-Positionen [c3a373a]

**Datenquellen & Geometrie**
- 28.10. · Massing aus Frontfoto (First 15,4 m) → ✗ LOD2 sagt 21,4 m · Frontfoto verkürzt steile Dächer
- 28.10. · LOD2-BBox-Tiefe als Dachtiefe → ⚠ ganze Parzelle, Dach „zu lang" · auf Fassadenbreite kappen
- 28.10. · LOD2-Gebäude per Koordinatenpunkt → ⚠ traf Nachbarn · per `gml:name` wählen
- 30.10. · SfM/DUSt3R aus Saison-Fotos (Hofgut) → ✗ zerfällt · 3D-Modell als Geometrie-Anker, Fotos einzeln registrieren
- 29.10. · Laser-1m-Rohmesh als Geometrie → ✗ Details zu klein, RANSAC-Spike 20,9 m · Laser nur Grobform/Validator
- 30.10. · Hofgut-Dach per geratenem Sweep/Blob → ↺ Laser-nDOM-First + Gerade-Skelett aus Luftbild [b78288d]
- 30.10. · Google-3D-Tiles-EU-403 per VPN/RenderDoc umgehen → ✗ bewusst nicht (ToS) · Mapillary/OpenSfM
- 25.10. · LGL-Kachel 425/5306 für Hirschsprung → ✗ 2 km daneben · erst lokalisieren, Karten-Gegencheck
- 22.10. · OSM-Trasse beim 50-%-Modell nicht mitskaliert → ⚠ Tunnel fällt still weg · „Trasse N Punkte" > 0 prüfen
- 26.10. · Wikipedia-Bogenstich 4,20 m (Ravenna) → ✗ Foto zeigt Halbkreis · Textdaten meinen evtl. altes Bauwerk
- 26.10. · Gewölbe geschlossen sweepen / Sketchfab-Teilscan klonen → ✗ massive Wand bzw. Matsch · Polygon mit Bogenlöchern
- 29.10. · Foto-Rektifizierung per 2-VP-Homographie (Ravenna) → ✗ scheitert an Wald/Panorama · assistiert über mehrere Views

**Ausgabe**
- 27.10. · Render per chromium-WebGL / matplotlib-Per-Face → ✗ tot bzw. hässlich · nur pyrender + EGL
- 26.10. · Voll-Detail-Mesh als HTML (367 MB) / KI-Bild→3D für Architektur → ✗ Anti-Pattern

**Tagesfazit 21.11.** (Register modelle/ERKENNTNISSE.md)
- 21.11. · DURCHBRUCH Seiten-SfM symmetrischer Tore OHNE GPS: Verklebung Sued/Nord kam von Person im Vordergrund (Selfie-Video, 18 Brueckenbilder) → Masken in Merkmalssuche + Seitenerkennung → 0 gemischte Bildteile (vorher 750); globaler Mapper auf bereinigter DB wiederholbar (1 % Wanderer bei scharfen Kameras; alter "verformt"-Befund = Messfehler 2,48 → 0,65 %) → Seiten vereint, robust gegen Klappungsfehler · ✔ alles in der Kette (METHODE_SEITEN_SFM.md); Kettenbeweis Vereinen: Lauf kette-martinstor-1121b
- 21.11. · Handmessen statt Kettenstufen → ✗ Handstand nur 2 → 4/11 · nur Kettenlauf zaehlt, Agenten liefern Stufe + Test
- 21.11. · Kette scheitert, Handfolge nicht → Tauschprobe stufenweise fand Ursache (Sperrliste in dichter Seitenwolke) → ✔ eingebaut
- 21.11. · Treppenturm/Tor/Nischenfenster/Fotosteine-Paarprobe als Kettenstufen → ✔ eingebaut; Kettenbeweis Lauf 1121o
- 28.11. · Integration Probe 34 + integ-1122zm nach main (Ursache Rueckschritt 1127b: Kette lief mit main-Code, Bestwerte 1122zh-zm stammen aus nie gemergten Zweigen) → Zweig `integ-main-1128` (main + 151 Commits, 155 Dateien), 10 Konfliktdateien von Hand (ebenen_bauplan Kamera-Ergaenzung = Bedingung integ + K7-Schicht, schnelltest Vereinigung, Doku entdoppelt); nicht eingecheckte Probe-34-Arbeitskopie: alle Werkzeugdateien identisch mit integ oder aelterer Zwischenstand (integ neuer: ecke_zone statt ECKE_ZONE, PFOSTEN_ANTEIL hergeleitet) → nichts zu uebernehmen · Merge nach main + Kettenlauf offen (Hauptagent)
- 28.11. · Schnelltest `integ-main-1128` 7 Fehler → ✓ Ursachen benannt, behoben · Schwellen-Tor + Tor-Wirkungs-Waechter kamen aus integ-1122zm, main hatte beide nicht: 31 neue Modulkonstanten von main (abdeckung_meldung, foto_auftrag_lage, ebenen_stapel, teilmodell_ausrichten/_spuren_einpassen, wolke_vereinigen) + 7 aus integ selbst (umgang_aus_fotos REGEL_*/SCHWELLE_*, Commit 347715cbc nach dem Registerstand; integ-1122zm war schon rot) ohne Registereintrag; Stufe `tor_dichte_diagnose` (main 26.11.) ohne Inventar/Probe. Die 3 merge_sperre-Fehler (test_bestand_tor 2x, stufigkeit_tor, tauschtest) waren reine Folge: `merge_sperre.sh` ruft das Schwellen-Tor auf dem Arbeitsbaum, kein Umgebungs-/Symlinkproblem · Fix: 38 Registereintraege mit Beleg aus Kopfkommentar/Docstring (9 Klasse C ohne Herleitung = 'geduldet', Herleitung offen), `tools/test_dichte_diagnose.py` rote Probe + Inventar (still: Hinweis-Tor ohne Leser), wolke-wandbild 2 Zeilen in Unterast oeffnungen · Lehre: Waechter, die nur auf einem Zweig existieren, werden beim Zusammenfuehren gegen den ganzen anderen Zweig rot - vor dem Merge Waechter auf dem Zielstand laufen lassen
- 08.12. · MESSGERAET-WECHSEL Abweichungsfinder (finder_version a8d6dbda370c -> 4353a99f5539, Zweig eingabe-verdrahtung-1208): Finder-Kameraquelle `fotokanten_tor.kameras_waehlen` liest bild_datei (Handy-Zusatzkameras) und zaehlt Ausschluesse (eingabe_zaehlung: ohne Klasse / ohne Foto / Klassenfilter); `kameras_zusatz` speichert jetzt sfm_guete.klasse+rms_px (vorher nur n_beob - 426 Handykameras still raus; Nachmessung gut 16 / grob 390 / schlecht 20) → ✓ Code+Test · Auf dem eingefrorenen Stand Auswahl bitgleich (452), nach kameras_zusatz-Neulauf +16 Kameras. KONVERGENZREIHEN (Fleckensumme, Rauschband) VOR und NACH diesem Wechsel NICHT vergleichbar (abweichung_bilanz meldet MESSGERAET GEAENDERT); Vorlauf mit neuem Finder nachmessen. Offen: 86 Kameras von kamera_verfeinern ohne SfM-Guete bleiben per Regel draussen (gezaehlt)

## Offen
- Uncommittete Modell-Arbeit vom 30.10. auf `kaufhaus-freiburg` (Hofgut, Kaufhaus, Martinstor, Münster …) sichten und committen (Nutzer)
- Schwellen-Register: 9 Klasse-C-Konstanten nur 'geduldet' (Bestand main/integ 26.-28.11.: ebenen_stapel MIN_ANTEIL_STAERKSTE/WOLKE_*, umgang_aus_fotos SCHWELLE_KANTE/REGEL_*) - Herleitung aus Fotos/Daten bauen (28.11.)
- Gilt seit 08.12.2026 (Nutzerruegen): memory/feedback-nutzer-fotos-genug-erst-kameras-zaehlen (Nutzer "Fotos genug" = Datenpfadfehler, erst alle Kameras zaehlen, nie Fotoauftrag vor Beweis) und memory/feedback-start-selbst-kein-warten-kette-aus-worktree (Kette aus dem Worktree starten, nicht auf Ja warten, Fix-in-main pruefen).
- 11.12.2026 · Analyse Nacht + Vormittag (kein Modellsprung, V3-Hybrid-Agenten gepaart gemessen, Fehlerliste, V3-Bauweise der Uhr, Lehren): [pipeline/analyse_nacht_1210_1211.md](pipeline/analyse_nacht_1210_1211.md)
- 11.12.2026 · Lokales kostenloses Modell (Ollama Qwen2.5-VL-7B, nur beschreibend) + Workflow v3-bauteil: [pipeline/lokal_llm_workflow.md](pipeline/lokal_llm_workflow.md)

- 13.12. · Schwabentor S0a, Westfenster z 34,31, Treppentür f04 und Nord-F1. Drei rückprojizierte Originale belegen einen Vorsprung am angeblichen Fenster. Für die zeitliche Zuordnung von Rückschritten den unmittelbaren Vorlauf und den letzten vollen Lauf aus denselben Kameras messen. [Befunde, Bildpaare und Lehre zum Anschlussdach](pipeline/s0a_1213/bericht.md)
