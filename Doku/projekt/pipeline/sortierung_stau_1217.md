# Sortierung Zweigstau int-integration-1217y -> main (17.12.2026, Planschritt P0-B)

Quelle: `git log origin/main..origin/int-integration-1217y --no-merges` = 315 Commits (Stand 17.12. abends, main b3486106f).
Davon 156 reine Doku/Baum/Logbuch-Commits (keine Datei ausser Doku/, modelle/*.md, INDEX, .claude/) - nicht sortiert.
159 Commits mit Code/Daten. Sortiert nach dem Diff (beruehrte Dateien + Lesen der Grenzfaelle), bei Zweifel Korb B.
Regel (Nutzer 17.12.): A sofort nach main bei gezielten Tests gruen + Schnelltest ohne NEUEN Fehler gegen main;
B (Messgeraet-Wechsel) nur gesammelt mit gepaartem Urteil; C (Modell/Generator) nur mit gepaartem Urteil + Bild.

Zahlen: A 15 · B 60 · C 60 · D (nur Buchfuehrung: befunde_status, methodenmaengel, integrationszweige, Beobachtungen, CLAUDE.md, Versuchsbilder) 20 · schon in main (Inhalt gleich, andere Hashes) 4.

## Schon in main (4)
- 8661ad740 = 53e2a3da7, de5a352cc = 922df3048, cf7adfc55 = 2f782b71f, 84ccfc39f = 98fe17971 (Stufen-Cache B4/B4b2).

## Korb A - Werkzeug/Tempo/Test ohne Wirkung auf Messzahlen und Modell (15)
Gemergt 17.12. (dieser Lauf), siehe `.claude/zweige_entschieden.json`. Schnelltest: main b3486106f 4 Fehler (Befund-Status, stufen_parallel Bedarf, Wissensbaum 8,
Auto-Schleife nur wegen losgeloestem HEAD im Vergleichslauf) -> Paketstand 2 Fehler (Befund-Status, Wissensbaum 8), kein neuer. Erster Paketlauf zeigte 2 neue
(temp_ordner + Temp-Reste: test_tiefenprobe_laufzeit/test_kurzkette_auslastung mit nacktem mkdtemp, auch auf int-Zweig rot) -> behoben in eigenem Commit.
- Paket `stau-a-tiefenprobe-1217`: 6cadc24f3 Tiefenprobe Embree-Szene je Mesh + Kameravorrat je Lauf (Schalter =0 alter Weg) · efb1c0554 Laufzeittest im Schnelltest.
  Beleg bitgleich: planer.md 16.12. "Kopie 161602, 41 Flecken: 422 -> 191 -> 145 s, Liste + nachprobe.json + 22 Bilder BITGLEICH"; Test L3 GLEICH.
- Paket `stau-a-testpflege-1217`: 604e9b0c5 importe_pruefen Dunder · 80e443318 Tests finder_bezug/restkarte hermetisch · 90386b034 test_formsitz 2 Faeden ·
  fcaffcdd6 TEILWEISE (nur test_kette_kanten_guete, test_kurzkette_finder_rot, test_stufen_parallel_bedarf; nutzer_wahl.py/test_form_belegfotos.py gibt es auf main nicht).
  Behebt main-Fehler "stufen_parallel Bedarf" (Untergrenze 4400 galt fuer Messart ganze Karte; Register misst Prozessbaum, Quelle main1206c..1207c).
- Paket `stau-a-inventar-1217`: c1c4fc68b rot_inventar WIDERSPRUCH-Zuordnung · dfa8c37a4 Auslastungsmessung auch waehrend der Kurzketten-Auswertung (eigener Messprozess, Ergebnis unberuehrt).
Nicht gemergt (A, aber rot): f1554522d stufen_klassen.py - Konstante GPU_ARM = 5.0 (Zeile 24) ohne Eintrag in tools/schwellen_register.json, test_schwellen_beleg (9) ROT (auch auf int-integration-1217y). Braucht Registereintrag mit Beleg.
A, aber blockiert durch B/C-Vorgaenger (Datei gibt es auf main nicht):
- d0c412a88 (braucht fa68d797f) · 69d1079d2 (braucht 91011d1f0) · 591d0e0ea (braucht a70477cfd; aendert auch Hook agenten_waechter) ·
  03b640378 (Schnelltest-Zeilen P-S, braucht 4fcc215d1..) · c1422abd4 (braucht 9b76fce96) · 59b11537e, b21b961ac (Formseite, braucht 0f524452a).

## Korb B - Messgeraet-Wechsel (60) - NICHT einzeln mergen, gesammelter Tagesblock
Gruppen (Reihenfolge = Abhaengigkeit, Pfeil = braucht):
- B1 Ecken-Peilung + Meter-Tore: 0aa4cf29d -> 78ea277d6, 6f6c05dd3, 28efd5924, d309ac07f, e26b2ef94, aa61c657f -> afd030be3, 192495dbf, d5075eef9 (neue Tore + Schwellen ECKEN/METER_TOR).
- B2 Ecken-Fotowahl/Klickseite Ecken (Kamerawahl, Schwellen): 8f0440ac9 -> 898641b6e, e09a7ad00, fc23c58f2, af856f40a, 960c4adb6, 303997db3, bf959b87a, 91011d1f0,
  28d77f952, 7bb610e98, 104724c2f, 60ec8f508, 1ae602108, 5725052aa, 69d1079d2. Braucht B1.
- B3 Klick-Sammlung P-D: 0d05b1074, d308036f8, 48d720a50 (Schwellen Richtungsabgleich) - braucht c5da90747 (C) und B2.
- B4 Abweichungs-Klickseite P-N (Finder-Fleck -> Nutzerklasse -> Wirkung auf Finder/Endmodell-Tor): 99d43f8de -> 91dbcbbc5 -> d0ff63bfa -> 085145b4a -> 0ae9f7f4a -> 3d7621c1f
  -> af10c0242 (gespiegelt -> Orientierungsmessung, ok -> Fehlalarm-Liste des Finders) -> e9796f38b, 582a2d4b8 (aendert abweichungsfinder), d8adeed8e, e7e1c41c1, 4433a58f7 (endmodell_tor).
- B5 Finder/Kamerapool: ac1bdaee3 (SfM-Klasse alter Zusatz-K, fotokanten_tor/endmodell_tor) · 677fd023d Finder-Fotosatz +16 Kameras (KET195) · 6953044e3 Finder Malerei Foto-Quote ·
  24cac2e48, 17ae9a915 Rauschband-Register.
- B6 Finder Tempo (bitgleich laut Test, aber im Messgeraet): fa88b54fe -> 977fb5024 Render-Vorlauf Standard 2 · 9f9e96377 Strahl-GPU (Schalter AUS, beruehrt gesamtkette).
- B7 Urteil/gepaart: 8aed4335b gepaartes Urteil bei Messgeraet-Wechsel (kette_urteil, bestenliste_tor, kurzkette) -> 17ae9a915 · a770f29f9 gepaart_messen Daten-Repo (aendert Kamerazahl im Urteil).
- B8 Bestenliste: 98c5bf6d7 Zeitkapseln ausnehmen (braucht Uhr C4) · 09fcb38be Masken-Wiederverwendung nach Render-Inhalt (Schalter).
- B9 Wiederverwendung/Bedarf: 7e726365c (Bedarf PSS + Bestenliste schreibt nur in --aus + RCPARK_FLUECHTIG) -> 12a05d580 (Nullpaar-Freigabe tiefenprobe/bestenliste, stufen_bedarf.json)
  - Frische-Klasse, darum B. 2ea9a3750 Kurzkette ueberlagert Nutzerwahlen (braucht C1 nutzer_wahl).
- B10 Einzel: a22ea2f61 Schwellen Anschlussdach (braucht C1) · e1a3ceb53 Formseite Linienschnitt O(n^3)->Heap "exakt gleich" (aendert ecken_linienschnitt, braucht B2) ·
  fa68d797f Projektionsverlust je Wand (fassaden_kette, "Ergebnis unveraendert", Zweifel) · 8abf7feb2 durchfahrt_innen GPU-Rueckfall + cv2 1 Faden (Zweifel).

## Korb C - Modell/Generator (60) - nur mit gepaartem Urteil + Bild
- C1 Anschlussdach (KET185): 7fd754119 -> 53a42cf82 -> 19377242c -> 0510ecfa7 -> 7a3d44019 -> f51c078d7 (braucht B1) -> a8035257c (braucht B2 8f0440ac9) -> 6e713f267
  -> 8d091aaf3 -> ab988e02d, dfcb13e05, 9f58cc714, 712aaf457 (braucht B2) -> 50ab69c20, 233178f0b (Nutzerwahl versioniert) -> 4f013dadc Traufstirn -> 6d9d1a093 Verbindungs-Tor.
- C2 Peil-Anker P-D: c5da90747 -> 102a8ea04 -> 3972ef6dd -> 4ce00834f -> aa39d4485 (neue Stufe bauplan_peil_anker in gesamtkette, bauteile).
- C3 Form-Klickseite/Durchfahrt: 0f524452a -> b7cce5f04 -> 19585fbeb -> 6ebe865d5 -> 2783fd8cd (durchfahrt_innen_fotos, bauteile).
- C4 Uhr P-N: 277cbb3bc -> bb23d4183 -> 02dce35ad -> 266e1dc9a -> 01e3b1f06 -> 283b34319.
- C5 Steine P-S: d60152a0f (WIP, ungeprueft, Agent abgebrochen!) -> 4fcc215d1 -> 837743e27 -> b0e8db3ac -> c2bb130b4 -> ab2e0b354; a0581cb7a Steinraster/stein_max.
- C6 Laterne P-W/P1-L: 08d9535ac -> 9b76fce96 -> 9898b545c -> 5cb31845f -> a65ec5cdd -> 97f4ace49 -> 98f75271a.
- C7 Fuss runder Koerper: 357aacb81 -> 64651b5e4 -> cbf72a1de.
- C8 Fenster/Nische/Bestand: 37011fca7 (Bestand West) · 3d668ec88 -> 0c55ff786 (Schlitz f03, Nutzer-Streichung) · d4e2a42e0 Blendnische · dde6fc79d oeffnung_bauart.
- C9 Einzel: a70477cfd Knaggenrichtung · 5e7dfe686 -> 7717afbb8 Gesimsnase · 6b889e110, fc9998f5e Nutzerwahl-Exporte (braucht B4).

## Korb D - Buchfuehrung (20, kein Code)
1f77f00e1, e0d5dcca8, af8c4b405, c29b5190b, 13fa41773, 269a0324f, 1154c15f0, b578b87f6, 7186174e7, a6ee31588, e80e798f9, a5c964808, 8ffd50a76, a333dc1e9,
caf76221f, 9033bcf68, 369e8f8a0, 07f11c2d0, 477d6564b, f5ae2af7c. Kommen mit dem Zweig, auf den sie verweisen (befunde_status/methodenmaengel konfliktanfaellig: per Skript vereinigen).

## Ergebnis P0-C Kandidat `main-kandidat-1217` (17.12. nachts) - NICHT nach main
- Bau: main 0dad4ad0f + alle 315 Commits von 1217y einzeln per cherry-pick in Originalreihenfolge (nur B+C ging nicht: 60 von 120 Konflikten, weil Doku-/Buchfuehrungs-Vorgaenger fehlten).
  Konfliktregeln: Indexdateien ours + baum_erzeugen, schnelltest.sh/*.md beide Seiten, zweige_entschieden/methodenmaengel/befunde_status per json_merge; Code/Messregister = Commit auslassen.
  Aus: d60152a0f (WIP), f1554522d (GPU_ARM ohne Register), 31 Konflikte. Zweig gepusht, Stand 0b374d36c; Log + Gruppenliste `/media/oem/rcdaten/tmp/kand1217/`.
- Ausgelassen nach Gruppe: B1 afd030be3, 192495dbf · B2 11 von 16 (fc23c58f2 .. 5725052aa, ecken_klickseite.py: parallele Aenderungen, im int-Zweig nur im Merge-Commit geloest)
  · B3 d308036f8, 48d720a50 · B5 24cac2e48, 17ae9a915 (abweichung_rauschen.json) · B7 8aed4335b · B10 e1a3ceb53 · C1 712aaf457, 6d9d1a093 · C3 b7cce5f04, 19585fbeb, 6ebe865d5, 2783fd8cd.
  13b05a8dc (anderer Zweig) nicht versucht. Linearisieren eines Zweigs mit 73 Merges verliert die Konfliktloesungen der Merges.
- Schnelltest Kandidat: 29 Fehler (main 2, int-integration-1217y selbst 19 laut job_logs/schnelltest-1217y.log). Neue Fehler, nach Herkunft der Testdatei:
  B2 ecken_lesbar/ecken_beispiel/ecken_fotowahl_aufloesung + Import abweichung_klickseite -> ecken_klickseite._tiefe · B3 klick_sammlung · B4 abweichung_wahl (auch int rot)
  · C1 ecken_freier_punkt, tor_meter · C2 peil_anker · C3 durchfahrt_d5, form_belegfotos · C4 uhr_zwei_zeiger, uhr_gegen_endstueck (auch int rot)
  · B6/C5 temp_ordner (test_finder_vorlauf, test_fotostein_ausfall, test_relief_steinlage) · C6/C7 Werkzeugkopf (bau_tor, fuss_aus_silhouette, gelaende_fuss), Tor-Wirkung bauplan_gelaende_fuss
  · Schwellen-Tor KANTE_BARY (abweichungsfinder), STIRN_MIN (form_klickseite) · ohne Zuordnung (auch int rot): kette_1122c, bestand_tor/rueckprojektion/stufigkeit_tor/tauschtest (merge_sperre),
  code_stand, Doku-Budget kanten-messen.md 114/110 · nur Kandidat: GPU-Speichermangel, Wissensablage (toter Verweis), Temp-Reste.
- Messgeraet: Kandidat-Finder 5cc10c81836e nicht eingetragen (messgeraet_eingefroren pruefen) -> Kurzkette wuerde verweigern; keine Kurzkette, keine gepaarte Messung gelaufen.
- Folgerung: der Stau ist kein Sortier-, sondern ein Reparaturproblem - der int-Zweig selbst hat ~17 Fehler mehr als main. Rest ohne Befund (B5-Teil, B7-Teil, C8) liess sich
  ohne seine Doku-Vorgaenger auch nicht konfliktfrei picken. Naechster Schritt: je rote Gruppe ein Reparaturagent AUF dem int-Zweig (Tests gruen), dann Gruppe als Ganzes mergen statt picken.
