---
name: spec
description: Interview zu einem Vorhaben führen, eine prüfbare Spec schreiben und einen kurzen /goal-Text ausgeben. Unterstützt außerdem build, verify und review für bestehende Specs.
---

# Spec-first

Aufruf in Codex: `$spec interview <Thema>`, `$spec build <Spec-Pfad>`, `$spec verify <Spec-Pfad>` oder `$spec review <Spec-Pfad>`.

## interview (Standard)
1. Thema aus den Argumenten oder dem Gespraech nehmen. Vorher kurz Code/Doku lesen, damit nichts gefragt wird, was der Code beantwortet.
2. Bereits getroffene Entscheidungen aus Gespräch und Projekt übernehmen. Nur offene Entscheidungen erfragen, deren Antwort Umfang, Ergebnis oder Abnahme verändert. Wenn die Unterlagen ausreichen, direkt den Entwurf schreiben.
3. Eine themenspezifische Spec am passenden Projektpfad schreiben und bestehende fremde Specs erhalten:
   - Ziel · Nicht-Ziele · **Anforderungen** (nummeriert R1, R2 ..., je mit **Pruefbefehl/Nachweis**: wie wird bewiesen, dass sie erfuellt ist?) · Randfaelle (E1 ..., erwartetes Verhalten) · Abnahmekriterien · Offene Punkte
   - Eine Anforderung ohne denkbaren Nachweis ist keine: umformulieren, bis sie pruefbar ist.
4. Spec zeigen, Korrekturen einarbeiten. NICHT implementieren.
5. Neben dem Link zur Spec genau einen kopierbaren Goal-Vorschlag ausgeben: `/goal Setze <konkreter Spec-Pfad> um und belege <zentrales Abnahmekriterium>.` Bei Foto-zu-H0-Aufträgen den Ausführungsskill `$v3-hybrid-sparsam` nennen. Einen Zieltermin nur aus dem Auftrag übernehmen. Der Vorschlag startet kein Goal.

## build (Spec abarbeiten, jeder Schritt 3x bewiesen)
Ausgangspunkt ist nur `SPEC.md` (frischer Kontext). Spec lesen; bei Luecken/Widerspruechen zuerst fragen. Schritte = Anforderungen R1.. und Randfaelle E1.. in sinnvoller Reihenfolge (kleinste zuerst bauen lassen), Plan kurz nennen. **Pro Schritt**: umsetzen, dann diese drei Beweisrunden. Der Schritt gilt erst als erledigt, wenn alle drei gruen sind; nie vorher zum naechsten.

1. **Runde 1 - Ausfuehrung**: den Pruefbefehl aus der Spec wirklich ausfuehren; Befehl und Ausgabe woertlich zitieren (Auszug mit Exit-Code). "Tests laufen" ohne Ausgabe zaehlt nicht. Gibt es keinen ausfuehrbaren Check: zuerst einen schreiben (Test/Skript) oder die Anforderung als *nicht belegbar* markieren und den Nutzer fragen.
2. **Runde 2 - Gegenprobe**: beweisen, dass der Check scheitern *kann*. Den Fehler absichtlich einbauen bzw. die Anforderung verletzen, Rot sehen und zitieren, zuruecknehmen, wieder Gruen zeigen. Dazu die zugehoerigen Randfaelle (E*) ausfuehren.
3. **Runde 3 - Unabhaengiger Widerlegungsversuch**: Subagenten starten (nur Lese-Tools), ihm NUR den Spec-Abschnitt und den Diff dieses Schritts geben, nicht meine Begruendung. Auftrag: "Versuche zu widerlegen, dass R<n> erfuellt ist; melde nur Korrektheitsluecken, ueberspringe Stil." Seine Funde pruefen und entweder beheben (dann alle drei Runden neu) oder mit Begruendung verwerfen.

Beleg-Buch `PROOF.md` fortlaufend fuehren (Tabelle): Schritt | Anforderung | Runde 1 (Befehl + Ergebnis) | Runde 2 (Gegenprobe) | Runde 3 (Subagent-Befund) | Status (belegt / offen / nicht belegbar). Pro Schritt hoechstens 3 Reparaturversuche, dann stoppen und dem Nutzer den Stand zeigen.

Abschluss: Rueckverfolgbarkeits-Matrix (jede R*/E* -> Beleg) aus PROOF.md, DANACH Pflicht: Modus **verify** (unten). "Spec erfuellt"/"fertig" darf erst nach verify gemeldet werden - die Matrix schreibt der Autor selbst, sie ist kein unabhaengiger Beweis. Ehrlich sagen, was *nicht* belegt ist, nie Beweise erfinden oder zusammenfassen statt zitieren. Kosten-Hinweis an den Nutzer bei grossen Specs: 3 Runden pro Schritt sind teuer; Schritte lieber gross genug schneiden.

## verify (Endpruefer: ist die Spec wirklich umgesetzt?)
Pflicht am Ende von build, auch einzeln aufrufbar (`/spec verify <SPEC.md>`). Zweck: Runde 3 sieht je Schritt nur einen Ausschnitt, die Matrix schreibt der Autor - hier prueft ein Unabhaengiger die GANZE Spec durch AUSFUEHREN, nicht durch Lesen der Belege.
1. Frischen Subagenten starten. Er bekommt NUR den Pfad der Spec und das Repo - NICHT PROOF.md, nicht meine Begruendung, keine erwarteten Ergebnisse. Rechte: lesen + Nachweisbefehle ausfuehren; nichts aendern, nichts committen. Projektregeln fuer Rechenjobs (ein Job zugleich, Jobstarter, Timeouts) in den Auftrag schreiben.
2. Auftrag: fuer JEDE Anforderung R* und jeden Randfall E* den Nachweisbefehl der Spec woertlich ausfuehren und Befehl, Ausgabe-Auszug und Exit-Code zitieren. Je Nachweis ZUERST pruefen, ob der Befehl ueberhaupt etwas geprueft hat:
   - "0 Eintraege", "0 Tests", leere Liste, uebersprungen, falscher Pfad/Argumenttyp, Ergebnis aus einem Zwischenspeicher oder aelteren Lauf = KEIN Gruen, sondern "Nachweis prueft nichts".
   - Gruen ohne sichtbare Menge (wie viele Faelle/Dateien/Zonen?) ist verdaechtig: Menge nachzaehlen.
   - Steht der Nachweis nur als Prosa da (kein ausfuehrbarer Befehl) oder braucht er etwas, das fehlt (Nutzerfreigabe, Messung vor Ort, Hardware): "nicht belegbar" mit Grund - nie raten.
   - Abnahmekriterien und Nicht-Ziele mitpruefen (wurde etwas gebaut, das ausdruecklich Nicht-Ziel ist?).
3. Urteil je R*/E*: **erfuellt** / **Luecke** / **Nachweis prueft nichts** / **nicht belegbar**, mit woertlicher Ausgabe und Datei:Zeile.
4. Erst DANACH lege ich sein Ergebnis neben PROOF.md: jede Abweichung (PROOF sagt belegt, Verifier nicht) ist ein Fund. Fund beheben (dann fuer diesen Schritt alle drei Runden neu) oder mit Begruendung verwerfen; ein kaputter Nachweisbefehl wird in der Spec korrigiert und dem Nutzer genannt. Nach Behebungen verify fuer die betroffenen Punkte wiederholen (hoechstens 3 Durchgaenge, dann Stand zeigen).
5. Abschnitt "Verify" in PROOF.md: Datum, Zahl erfuellt/Luecke/prueft nichts/nicht belegbar, je Punkt eine Zeile. Dem Nutzer zuerst die NICHT erfuellten Punkte nennen.
Kosten-Hinweis: ein zusaetzlicher Agentenlauf je Spec; bei Nachweisen mit langen Rechenlaeufen vorher sagen, wie lange es dauert, und nur diese Laeufe nacheinander fahren.

## review (nur Diff gegen Spec)
1. SPEC.md und Diff lesen; Subagent bevorzugen (unabhaengig vom Autor).
2. Pruefen: jede Anforderung umgesetzt? jeder Randfall getestet?
3. Nur Korrektheitsluecken melden (erfuellt / Luecke / unklar, mit Datei:Zeile). **Stil, Abstraktion, Tests fuer unmoegliche Faelle ueberspringen.** Keine Luecke = so sagen.
4. Nichts selbst aendern.
