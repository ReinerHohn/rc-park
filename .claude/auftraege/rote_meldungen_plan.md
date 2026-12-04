# Plan: Jede rote Meldung fuehrt zu einer Entscheidung (04.12.2026)
Quelle: Workflow wf_6d4529aa-a4f (3 lesende Analysten, maschinell), Vorfall Lauf 1204a (FREIRAUM ROT 3x an vorbau_f00, ENDMODELL_TOR ROT rund_x2y23z1 nie Befund).
Journal: /home/oem/.claude/projects/-home-oem-git-rc-park/8ddd23da-955f-438c-9903-c17c9d3d7bd6/subagents/workflows/wf_6d4529aa-a4f/journal.jsonl

## Kernursachen (belegt)
U1 Kein Weg Log -> Befundliste. Automatisch eingetragen werden nur fest benannte Sorten (gpu_wache_befund.py, speicher_wache.py, bestand_tor.json-Rueckschritt). gesamtkette.py druckt Rot, schreibt Notiz, legt nie Befund an. audit/befunde.json (73 FEHLER je Lauf) hat keinen Leser.
U2 Handauswertung mit Scheuklappen: Skill lauf-auswerten greppt nur 'RUECKSCHRITT|STUFIGKEIT ROT|ERGEBNIS DES LAUFS' (trifft 16 von 186 Rotzeilen in 1204a), Schritt 3.2 erklaert Vorlauf-Rot zu "alt"; kette-schleife greppt 'ERGEBNIS|NICHT in Ordnung|HANDSTAND|FEHLER'.
U3 Waechter nur fuer die Fehlerklasse ihres Anlasses: rueckschritt_waechter (Stop-Hook) prueft nur bestand_tor.json + altes Logverzeichnis /media/oem/rcdaten/rc-park_tmp/logs, liegt nicht in git; job_fehler_waechter nie eingetragen; log_warnungen.MUSTER kennt 'ROT' nicht; befund_status --pruefen sieht nur Eingetragenes.
U4 Rot ist Normalzustand: ~180 eindeutige Rotmeldungen je Lauf, >95 % Dauerrot; jeder volle Lauf rc 6 seit 27.11.; Schnelltest dauerhaft rot (Befund-Status). QUELLEN_WAECHTER allein 90-119 Zeilen derselben Ursache (gestalt_quelle fehlt).
U5 Signal geht in der Zusammenfassung verloren: ERGEBNIS-Block kuerzt je Stufe auf 200 Zeichen, kein_durchlass zeigt Fundtext [:20] ('6 rot bei ok=True: r'); Modus 'melden' setzt ok=True -> nie unter 'NICHT in Ordnung'; ERGEBNIS sagt 'BESTAND: kein Rueckschritt' trotz 5 Endmodell-Rueckschritten.
U6 Fehlalarme erziehen zum Wegsehen: widerlegte Phantomzonen weiter rot, 'STUFIGER ALS BESTAND stufig 0.0->0.0 %'.
U7 Keine stabilen Kennungen: Koordinaten (ohne_zone@x4.5y17.5z15.9) und elemente.json#n wandern -> neu/alt per grep nicht entscheidbar.
U8 Fehlanreiz: jeder offene Befund quelle 'tor' sperrt Langlauf (kurzkette.sperre) -> Eintragen bestraft den Eintragenden.
U9 merge_sperre.sh (sperrt bei FREIRAUM rot) wird nur per Skilltext aufgerufen; Merges 04.12. 11:46/11:52/13:35 trotz 14x FREIRAUM rot.

## Gegenprobe (Skeptiker 04.12., nur lesend, Belege im Agentenbericht) - Plan danach geschaerft
- Der Vorfall war DAUERROT (FREIRAUM vorbau_f00 seit 1130d, rund_x2y23z1 seit 1129a) -> "neu vor dauerrot" + Dulden haette ihn wieder versteckt.
- Unbelegtes Gewicht Flaeche x log(Kameragruppen) setzt die Vorbau-Stellen auf Rang 8/11 (Quatschregel C) -> gestrichen.
- Log-Regex verfehlt das schwerste Rot (fototor BELEGTE VERSCHLECHTERUNG L:525, WIDERSPRUCH, FENSTER-FORM-TOR FALSCH, KEIN URTEIL, NaN, VETO, RUECKPROJEKTION GEPAART SCHLECHTER); rc einer Stufe unzuverlaessig (L:412 ROT bei rc 0).
- Kette darf nie unter tools/ schreiben (kurzkette.py:41/89/242 -> eigene Kurzkette rot).
- merge_sperre erzwingen = Dauerblockade, solange FREIRAUM seit 1130d rot.
- Textabgleich 'deckt' falsch (TOR71 deckt fremde Stelle y 9,6, eigene nicht wegen gekuerzter Zeile); Rundung auf 1 m wandert (z 13,7 vs 13,3).
- Klassen 44-62 statt <= 25; Sonderfall QUELLEN_WAECHTER = Hardcoding; M3 mit 24-h-Frist und 2 Agenten nicht erfuellbar; Stummschalten ueber Befundliste = Quatschregel C.
- M7 bricht rueckschritt_waechter.eingetragen() und M1 -> eigener Plan; Archiv als Feld, nicht Umzug.
- Zusatzursachen: U10 rc unzuverlaessig, U11 audit/*.json-Felder ungelesen, U12 gesamtkette_bericht.json je Lauf ueberschrieben, U13 agenten_waechter zaehlt Workflow-Agenten ohne SubagentStop weiter (VERFALL 8 h) - Hook = Nutzer.

## Massnahmen (geschaerft)
M1 ROT-SAMMLER tools/rot_inventar.py (Entwurf rote_zeilen ersetzt): Quellen in dieser Reihenfolge (1) audit/*.json-Felder rot/rueckschritt/urteil/verschlechterung je Tor, (2) gesamtkette_bericht.json Notizen ok=False, (3) Log nur als Rueckfall (Langzeilen, nicht Zusammenfassung, beide Logordner job_logs + rc-park_tmp/logs).
   Ziel: Pflichtfeld 'rot' (Liste {kennung, zone, ort[x,y,z], text, mass}) im JSON JEDES Tors; Tore ohne Feld werden selbst als Rot 'TOR OHNE ROT-FELD' gemeldet (kein stilles Tor).
   Kennung = Tor-Typ + Zone/naechste Zone + Ortsabgleich mit Toleranz 0,5 m gegen frueher gesehene Kennungen (keine Rundung); Befunde tragen kennungen[]; Abdeckung NUR ueber Kennung.
   Rangfolge nach ZUSTANDSWECHSEL (neue Kennung, Anzahl/Flaeche einer Klasse waechst, erstmals rot), kein unbelegtes Gewicht. Dauerrot ohne Entscheidung steht IMMER in der Liste, mit Alter in Laeufen.
   Sichert je Lauf eine Kopie von gesamtkette_bericht.json + rot_inventar.json (U12).
M2 Kette schreibt nur audit/rot_inventar.json + ERGEBNIS-Zeile 'ROT-INVENTAR: N, ohne Entscheidung M, Zustandswechsel K' + alle ohne Entscheidung UNGEKUERZT; rote Stufen im Modus melden als 'ROT (melden)'; kein_durchlass ohne [:20]; BESTAND-Zeile nennt Endmodell-Rueckschritte. Eintragen in tools/befunde_status.json NUR ausserhalb der Kette (Hauptsitzung/Workflow nach-dem-Lauf). Kurzkette und Skill 3d-agent-abnahme rufen M1 ebenfalls.
M3 Entscheidung je KLASSE einmal (gebaut/widerlegt mit Tor-Reparatur/geduldet bis <Datum> mit Nutzerzitat, gebuendelt), neu entscheiden nur bei Zustandswechsel; "alt" faellt weg. Workflow nach-dem-Lauf ERST bauen (liest rot_inventar.json, je Klasse ohne Entscheidung ein lesender Pruef-Agent mit Fotos, Ergebnis = Entscheidungsvorschlag), dann in Skills verweisen. Hoechstens 2 rechnende Agenten.
M4 Fehlalarme je Tor einzeln reparieren mit Test rot->gruen (z. B. Stufigkeit 0,0 % Breite 0,0 cm L:268/270; widerlegte Phantomzonen: Bestand-Zonen streichen nach Nutzer-Ja statt Tor stummschalten). Kein Stummschalten ueber die Befundliste, kein Sonderfall je Tor-Namen.
M5 Sperre: vorhandenes RCPARK_RUECKSCHRITT_GEDULDET (kurzkette.py:62-74) wird Befundstatus 'geduldet' mit Feld 'bis' + Zitat; rueckschritte_offen zaehlt quelle tor UND rot; geduldet bis Datum sperrt nicht, abgelaufen sperrt; merge_sperre liest dieselbe Entscheidung.
M6 merge_sperre erst erzwingen, wenn M5 drin ist; Schnelltest-Pruefung 'neuester voller Lauf: 0 Rot ohne Entscheidung'; Hook-Teile (rueckschritt_waechter in git + richtige Logordner + M1; job_fehler_waechter; agenten_waechter Workflow-Zaehlung U13) NUR als Vorschlag an den Nutzer.
M7 V3-Abloesung -> EIGENER Plan (hand_vergleich haengt an ~30 tools-Dateien, bauteil_schleife.py:20/62/68); Archiv als Feld 'archiviert' in befunde_status.json, kein Umzug.

## Rote Probe (geschaerft)
Logs/JSON 1130d, 1201h, 1204a + befunde_status vor 13:47: FREIRAUM vorbau_f00 (x4.4y17.6z15.9 / x4.5y19.6z13.7 / x4.6y19.7z13.3) = EINE stabile Kennung ueber alle drei Laeufe, als dauerrot ohne Entscheidung gelistet; rund_x2y23z1 dauerrot seit 1129a; fototor BELEGTE VERSCHLECHTERUNG erfasst; nach Eintrag TOR71 (kennungen[]) gedeckt, fremde Stelle x-0.7y9.6z15.7 NICHT gedeckt; Kette schreibt nichts unter tools/.
