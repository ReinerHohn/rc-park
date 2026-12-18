# Meilenstein 18.12.2026: Das Messgeraet ist konvergenzfaehig  ← [pipeline.md](../pipeline.md)

**Aussage (belegt):** Der gepaarte Restwert je Foto (Finder a76d78c6053d, fester Fotosatz) misst wiederholbar, richtungsstabil und empfindlich bis etwa 1 cm im Original (0,1 mm bei H0). Damit kann jeder Bau ehrlich als besser/gleich/schlechter beurteilt werden. Die Summe Schwere ist dafuer NICHT geeignet (nur Arbeitsliste).

## Belege (Rohdaten /media/oem/rcdaten/tmp/posk1217/, Werkzeug tools/messnachweis.py)
- Wiederholbarkeit: gleicher Fotosatz + gleicher Code = bitgleich; 55 Nullpaare (10 Teilsaetze 80 % + 45 Teilsatz-Paare): Restwert je Foto exakt 0.
- Positivkontrolle am echten STL (8 Dosen): Westwand +1/+2/+5/+15/+30 cm, Vorsprung Nord weg, Lot 0,2/0,5 Grad - Restwert in allen 8 Dosen mit richtigem Vorzeichen und monoton. Nachweisgrenze ca. 1 cm (interpoliert 0,7 cm), Bau-Band 0,031 m.
- Summe Schwere: in 5 von 8 Dosen falsches Vorzeichen; sinkt, wenn ein Bauteil fehlt (Nord -8,0); systematisch negativ bei weniger Fotos (bis -13,9; p95 13,7). Finder-Luecke: fehlende Teile gibt es als Fleck nicht (fehlt_kante haengt an der Modellflaeche).

## Der Weg dorthin (17.12.)
1. Methodenreview + Panel (diskussion-panel) zeigten: Rauschband nur aus 2 Nullpaaren, keine Positivkontrolle, Schwere/Restwert widersprachen sich.
2. Messfehler behoben: exakte Kamera->Foto-Zuordnung (9 Kameras im festen Satz), Kamera im LoD2-Nachbarn, Messgeraet eingefroren (f14be99b0dfb/a76d78c6053d), Finder-Hash bezieht Kameraklasse + Schalter ein.
3. Beschriftungsfehler (Eckquader, Feinrelief): Element ohne Lage -> Zone ueber den ganzen Grundriss; ca. 31 % der Schwere falsch zugeordnet (Zweige worktree-agent-ac0e20d9a90b745ef, ...a8f6a149518e1c7e1, noch nicht in main: Messgeraet-Wechsel, gesammelt).
4. Positivkontrolle + neues Rauschband (messnachweis.py, 19 Finderlaeufe, ca. 1 h 41 min).
5. Entscheidung: Leitgroesse = gepaarter Restwert je Foto bei identischem Fotosatz; Schwere nur Arbeitsliste, nie Gate.

## Grenzen (offen)
- Nur eine Wand, ein Lot, ein Teil gemessen; kleine Details (Gesims, Laibung) nicht einzeln kalibriert.
- Phantome (Malerei, Nachbarhaus, Schatten) stehen weiter in der Fleckenliste (farbkante_flach/fremd_probe greifen nicht; Finder eingefroren, Wechsel nur gepaart).
- Fehlende Teile/Verbindungen: nur ueber Restwert je Foto + Bild sichtbar.
- Das Modell selbst ist seit 17.12. mittags unveraendert (STL f456c650); Konvergenz ist damit moeglich, aber noch nicht gezeigt. Beleg erst durch den ersten gemergten Bau mit besserem Restwert + Bild.
