# Finder-Fehlalarm Malerei hinter Stoerkanten (F1, 16.12.2026)  ← [kanten-messen](../kanten-messen.md)

Anlass: Plan `plan_befunde_2026-12-16.md` Schritt F1. Nutzerwahl zu Lauf `kurz_20261216_004625` (STL 5407131009dba6a6): Stellen 1 und 5 "ok, Finder-Fehlalarm".
Zweig `finder-fremd-1216`. Daten: `/media/oem/rcdaten/tmp/f1_fremd_1216/` (vorher/ nachher/ dump.pkl, vergleich.txt, zeig/fleckN.jpg = je Foto Fleckpunkte rot,
Stoermaske blau). Beweisbild `modelle/schwabentor-1122/bestand/beweis_f1_malerei_1216.jpg`.

## Was die Flecken wirklich sind (selbst je Foto angesehen, nicht nach Plan-Text)
- Stelle 5 (fehlt_kante Sued z 14,4, Teil 1/3 von Sammelfleck S9, S 2,323 gesamt): die Punkte liegen in fast allen 63 Fotos auf den Konturen des
  **Georgsbilds** (Wandmalerei), dazu Fahrdraehte (commons 190/191) und kahles Geaest (od_03, od_05). Der Plan nannte es "Baum"; der Baum ist nur Beiwerk.
- Stelle 1 (fehlt_kante Nord z 14,2, S 2,92): **Mischfleck**. Punkte auf Galerie-Fresko, Quaderfugen der linken Turmecke, Fahrdraehten (vf_225, 113031)
  UND auf den Galerie-Pfosten (Nutzernotiz "linker Balken im Modell nur teilweise"). Wolken-Gegenprobe +0,42 m (Modell weicht dort ab).
- Stelle 8 (fehlt_umriss West): Nachbarhaus-Dach hinter der Turmkante (commons 054) + Sockelbereich; fremd_probe trianguliert nur 29/400 -> nicht belegt. Nicht geaendert (F6).
- #34 (versetzt Sued z 6,6): Quaderfugen + kahles Geaest (Video MmtSdI6hBgA) + Draht.

## Ursache (Klasse)
`farb_probe` (Kanten-Tiefen-Sweep, kt-Beleg) verlangte `eben >= MIN_QUOTE x (Punkte - einmalig)`. In echten Fotos zeigt JEDER Partner irgendwo im Sweep eine
richtungsgleiche kurze Kante (Geaest, Putz, Fugen): einmalig 0 von 600, unklar 351, Stoertreffer beidseitig (Relief hinter 51 / vor 63). Die Punktquote
(135 < 180) sprach die Malerei nie frei, obwohl 40 von 65 Gruppenfotos ebene Kanten zeigen und die Wolke flach sagt (-0,03 m, flach_rampe 0).

## Fix (generisch, keine neue Konstante)
`farb_probe(..., wolke_flach)`: nur wenn die Wolken-Gegenprobe am Fleck flach sagt (wolke_m vorhanden, flach_rampe 0) und kt-Beleg vorliegt, gilt zusaetzlich die
FOTO-REGEL: Fotos mit ebenen Kanten >= max(MIN_FOTOS, MIN_QUOTE x Gruppenfotos) und eben / (eben + |hinter - vor|) >= FARB_ANTEIL (nur einseitiges Relief
ist Gegenbeleg, Vorzeichen-Logik wie kantentiefe). Ausgabe `regel`, `fotos_gruppe`, `anteil_eben_netto` im Probe-Dict. Ohne Wolke / Wolke widerspricht: alte Punktregel.

## Gepaarte Messung (gleiches STL, gleiche 160 Kameras, deterministisch: vorher = Kurzlauf exakt, 98 Befunde, Summe 48,045)
- Messgeraet: vorher finder_version 4c541f2ce05c (= Kurzlauf), nachher neuer Hash (Code geaendert) -> Messgeraet-Wechsel, Bezug neu setzen erst nach Merge.
- Ergebnis: 98 -> 96 Befunde, Summe 48,045 -> 45,722 (-2,323 = genau Sammelfleck S9: #5, #51, #54 -> farbkante_flach S 0, roh 2,323).
- Nutzer-Modellfehler bleiben unveraendert: Stelle 2 S 2,309, 3 S 2,203, 4 S 2,0, 6 S 1,733, 7 S 1,439, 8 S 1,256.
- Stelle 1 bleibt S 2,92 (Wolke +0,42 m widerspricht "flach" -> alte Regel; Mischfleck mit echtem Pfostenfehler).
- #34 wird eben, paart aber mit einer Modellkante daneben -> bleibt versetzt S 0,492 (T7-Regel). Keine weitere Aenderung |dS| > 0,001.
- Rauschband: Summe der Nullkontrolle `tools/abweichung_rauschen.json` 5,15 (anderer Fotosatz/Verschiebung); hier gepaart und deterministisch, die Aenderung
  ist allein dem Code zuzuordnen. Tiefen-Rauschband `tools/tiefenprobe_rauschen.json` 0,13-0,26 m: wolke_m -0,03 liegt klar darin.

## Grenzen (ehrlich)
- Stelle 1 bleibt als Fehlalarm-Anteil stehen (Fresko, Fugen, Fahrdraehte unter einem Fleck mit echtem Pfostenfehler). Fehlende Klasse: **Oberleitung VOR der
  Fassade** (kabel_maske findet Draehte nur am Himmel; ihre Fortsetzung ueber die Wand ist unmaskiert) - eigener Schritt.
- Kahles Feingeaest vor der Wand bleibt unmaskiert (SegFormer: building; Logbuch Stoermaske 29.11.). Der Fix wirkt nur ueber die Malerei-Probe, nicht als Maske.
- Synthetik: reines Stoer-Geaest vor einer wolke-flachen Wand kann die Foto-Regel erreichen (Schwere 0 waere dort richtig, Etikett "Malerei" ungenau).
  T15 (flache Kante nur in 2 Fotos) haelt im Test ueber den Relief-Anteil, nicht ueber die Foto-Quote.
- Stelle 8 (Nachbarhaus hinter der Kante) unveraendert.

Tests: `tools/test_abweichung_farbprobe.py` T12-T15 (T12 rot am alten Code: Punktregel 20 < 60), `tools/test_abweichung_flach_band.py` (Attrappe nimmt **kw).
