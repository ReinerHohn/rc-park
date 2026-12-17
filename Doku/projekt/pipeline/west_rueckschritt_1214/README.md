# S05 · West-Rückschritt f03/f04 · Ursache (14.12.2026)
Verwandt: regel_west.md (Vorab-Tore), ../s0a_1213/bericht.md, tools/bestand_tor.py, tools/rot_inventar.py, tools/test_rot_inventar.py (Fall 4b), Befunde TOR186, KET127, ABW183, TOR75, TOR121, TOR123.

**Ergebnis: Kein Commit der Integration stein1212 hat f03 oder f04 West verschlechtert.** Beide roten Bestand-Meldungen stehen seit Tagen gleich im Tor. Sie bleiben rot, weil der Bezug in `modelle/schwabentor-1122/bestand/` an diesen Stellen eine verworfene Form festhält und die Widerlegungen nie auf den Bezug zurückgewirkt haben.

## Belege
- **Verlauf `fenster_tuer_f04` (Kettenlogs `job_logs/kette-schwabentor-*.log`):** Seit 1204b2 ist das Tor in jedem vollen Lauf rot, mit 0,543 bis 0,569. Die einzige Ausnahme ist 1206d mit 0,708, dort stand ein offener Kasten mit Keil (TOR121). main1207b hatte 0,523, main1207c 0,523, stein1212 0,548.
- **Gepaarter Vergleich desselben Tors mit 8 Fotos:** stand_20261207_103053 (main1207b, STL 8037ada6) gegen stein1212 (STL 330f7b8b). Mittelwert 0,523 → 0,548, im vereinigten Bereich 0,568 → 0,588. Für f04 ist stein1212 damit **besser** als der Stand vor allen Kandidaten. Die Lage-Gegenprobe gegen die Wolke ist in beiden Ständen gleich: neu 0,078 m, Bestand 0,278 m. Die Bestand-Tür liegt also 0,28 m vor der Wand (Wolke nur als Lage-Veto).
- **Geometrie:** S0a (`../s0a_1213/bericht.md`) hat das f04-Fenster zwischen dem Vorlauf vom 12.12. 20:28 und stein1212 verglichen. 588 von 590 Dreiecken sind identisch, die übrigen zwei liegen in derselben Ebene.
- **f03 West z 34,31:** Die Meldung „fehlt“ steht seit main1207b (6 Treffer je Log). Der Bestand-Kasten z 33,82–34,80 liegt an einem vorstehenden dunklen Körper (3 Originalfotos, `../s0a_1213/west.jpg`). Er ist ein Phantom und kein Fenster. Das Modell baut dort ebenfalls eine Öffnung (TOR186), die IoU beträgt 0,37 bei einer Schwelle von 0,39.
- **ABW183 (Fehlt-Cluster West, Restkarten-Zellen i −12…−10, j 15…20, k 14…22):** Der Wert ist in den Kurzketten vom 11.12. 06:56, 11.12. 12:05, 12.12. 01:56 und 12.12. 20:28 jedes Mal 646,7 m². Das liegt vor der Integration und ist unverändert. Die Stelle liegt bei z 12–17, f03 bei z 34 und f04 bei z 0–3,5. Es handelt sich um eine andere Stelle.

## Ausgeschlossene Kandidaten
- Projektionsverlust-Protokoll (trend-log, f32384a28), Anschlussdach ohne Projektion (3d8032e02, Schalter AUS), Durchfahrt GPU (47dbaa76b, md5 gleich), Klickwahl-Kette (a0c655792/ebd0a5e63, Schalter AUS): alle **nach** dem Codestand des Laufs (e0d5dcca8, 12.12. 21:07) gemergt, können den Lauf also nicht beeinflusst haben.
- Fassade je Wand: nicht gemergt (0e67384bc „Merge erst nach vollem Lauf“).
- Durchfahrt GPU WER180 (958d305a9, 11.12.): bytegleich in 18 Läufen. Außerdem war das Rot vorher schon gleich vorhanden (main1207c).
- Alle Commits nach main1207c (bb18edf9f, 287 First-Parent-Commits bis e0d5dcca8): f04 im gepaarten Vergleich besser, f03 unverändert.

## Ursache als Klasse und Fix
Die Klasse ist „Widerlegung ohne Rückwirkung auf den Bezug“. TOR75 (04.12.) und TOR121 (09.12.) wurden widerlegt, ohne `kennungen[]` einzutragen und ohne den Bezug zu korrigieren. `rot_inventar.zuordnungshilfe` ließ widerlegte Befunde stillschweigend weg. Bestand-Meldungen haben keine Zone (`zone None`), deshalb konnten sie keinem Befund zugeordnet werden. So blieb das Rot 10 Läufe lang „OHNE ENTSCHEIDUNG“, sperrte main, und KET127 entstand als Duplikat.
Fix in `tools/rot_inventar.py`: Die Zuordnungshilfe nimmt widerlegte und gebaute Befunde ohne `kennungen[]` auf und meldet sie als `ZUORDNUNGSHILFE WIDERSPRUCH`. Die Stelle ergibt sich aus der Zone oder ersatzweise aus dem Subjekt der Kennung. Zusätzlich muss das Typwort oder ein gemeinsamer Messwert mit mindestens 2 Nachkommastellen vorkommen. Die Entscheidung läuft weiterhin nur über `kennungen[]`.
Der Test `tools/test_rot_inventar.py` Fall 4b war rot und ist jetzt grün. Am echten Lauf stein1212 mit 215 Einträgen findet der alte Code 0 Widersprüche, der neue 18, darunter TOR75, TOR121, TOR25 und TOR101 auf `bestand|fenster_tuer_f04`. Einige Treffer (fenster_tiefe f03 aus TOR27/44/63/104–106) sind grobe Kandidaten. Sie sind ein Hinweis, kein Urteil.

## Nächster Schritt (braucht Nutzerfreigabe, nicht vom Agenten)
1. f03: Das Phantom aus `bestand/bauteile.json` streichen (Beleg `../s0a_1213/west.jpg`), wie die Phantome vom 01.12. Danach am Modell TOR186 bearbeiten (Vorsprung als Öffnung gebaut).
2. f04: Entweder den Zonenwert mit `tools/bestand_ersetzen.py zone ... --freigabe "<Zitat>"` auf den fotobelegten Stand setzen (Beleg `bestand/beweis_tor121_f04_1206d_ausreisser_1207.jpg`, Lage 0,28 m) oder f04 als echten Formfehler offen lassen (Sturz gebogen, Ohren, TOR75/S0a) und im Bauteil-Lauf bauen. Beides ist eine Nutzerentscheidung.
3. Danach je Befund `kennungen[]` eintragen und KET127 als Duplikat von TOR121 schließen.

Nachtrag 17.12. (P0-A): Fotos entscheiden. f03 ist ein Vorsprung (Phantom bestätigt, Kettenloch = Formfehler TOR186). f04: Messgerät stabil, die Kette ist schlechter, der Reset vom 14.12. widerspricht den Fotos. Rote f03-Zeile der Kurzkette = Bezug aus dem eingefrorenen Stand (MM88, behoben). Details: ../p0a_1217/README.md
