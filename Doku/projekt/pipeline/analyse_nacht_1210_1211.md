# Analyse 10./11.12.2026: Nacht und Vormittag ohne Modellsprung (Schwabentor, V3-Hybrid)

Zweck: der naechste Agent soll wissen, was versucht wurde, was es brachte, was falsch lief. Stand 11.12. ~11:30. Verwandt: [versucht_1211_pa.md](../kanten-messen/versucht_1211_pa.md), [galerie_nord_pc_1211.md](../kanten-messen/galerie_nord_pc_1211.md), Memory `feedback-v3-methode-hybrid-agent-punkte`, `feedback-v3-erst-generator-lesen`.

## Nutzerauftrag (Worte 11.12.)
- "Ich dachte, du machst von 0 auf so ein Hybridmodell nach V3-Art" / "anderen Weg probieren, oder das aktuelle Modell nach der V3-Methode verbessern". Brunnen ausdruecklich NICHT ("Brunnen ist im Arsch").
- "Schau dir an, wie V3 gemacht wurde, diese Methode will ich haben" und "auf alles anwenden". Dazu: "nutzen wir nicht, was wir in 3 Wochen gelernt haben (Wolke, Wandbild, Sweep)?" und "effizienter, Guthaben bald leer".

## Nacht 10.->11.12. (laut Uebergabe 09:10): fast nur Messgeraet
Erledigt: Sued-Torbogen spitz; Tiefenprobe (Kettenstufe MM79); Finder WER177/178 (Restkarte >= 3 Standpunkte, FLACH_M); GPU-Wache nach CPU-Zeit (WER179); bogen_gewaende Einzelfoto-Speicher (79->23 s); durchfahrt_innen_fotos GPU-Port (WER180); Brunnen-Sackgasse S04b-f (Trennschaerfe 0,42 < 0,5). Kurzkette 065609: STL = Vorlauf, BAUWEISE 62/66. **Wirkung auf das Modell: keine.** V3 wurde nachts nur als Vergleich genutzt, nicht als Bauweg.

## Vormittag 11.12.: V3-Hybrid-Agenten (alle gepaart mit restkarte_vergleich.py gemessen)
- **Sammel-Kurzkette kurz_20261211_081808** (main + Nord-Torbogen): ROT. 15 besser / 54 gleich / 1 schlechter, 11 unvergleichbar (Kamera-Pool 961->963), Zonen-Tor 3 Rueckschritt-Regionen am Sued-Torbogen (z01 29/18 Fotos, z02 19/11). Bild: Kanten folgen dem Bogen, Rest rot klein -> Rueckschritt nicht klar belegt. NICHT gemergt. Offen: Nullpaar-Pruefung.
- **Galerie Nord (P-C)**, Zweig worktree-agent-a15d2cc42f9d554bb: Knaggen stehen ("A") statt haengen ("Y"), `bauteile.knagge_fuss_aus_kanten`. Gepaart GLEICH (-0,003 m, Band 0,031; 29 Fotos betroffen: 23 besser / 6 schlechter; 0 Rueckschritt-Flecken). Kein Gewinn in der Summe. Nicht gemergt.
- **Dachfuss (P-A)**, Zweig worktree-agent-aad362c025fe75935: Phantomkanten in `turm_vektor.stirn_aus_kanten` gefunden (Stirn 0,31 m existiert am Foto nicht). Fix "Kasten je Wand" erzeugte 0,25-m-Stufe an der NW-Gratdiagonale. Gepaart SCHLECHTER in allen 3 Varianten (+0,065 / +0,146 / +0,138 m je Foto, p 0,01 bis 0,003). Verworfen, nur Messprotokolle Ost behalten. Lehre: Bild sah besser aus, Finder bestrafte die schraege Untersicht -> Bildeindruck ist kein Beweis.
- **Uhren (P-B)**, Zweig worktree-agent-aefda46ef15489390: Kreise aus 5 Fotos (Nord Mitte [3,2253;15,4605;32,3722] R 2,571; Sued R 2,563; Uhr real 5,14 statt Kette 5,04). Tor ROT (F1 0,103 vs alt 0,114; Finder Uhrbereich Nord 0,65->1,82). Ursachen: Scheibe auf gebauter Wand statt gemessener Ebene (Nord-Ebene ~0,12 m hinter der Wand, z 29-35), Zeiger 0,20 m vor der Scheibe aber in der Ebene gebaut, Zeigerwinkel aus EINEM Foto bei 8 Fotos zu verschiedenen Uhrzeiten (zeitabhaengig!). Finder-Luecke behoben (Uhrbeleg hatte kein z0/z1 -> "ungeprueft").
- **Brunnen/Fuss Suedwand**: Agent ada79487 gestartet, vom Nutzer abgebrochen (TaskStop). Zweig/Worktree `agent-ada79487c6d79f2e2` existiert noch, 14 uncommittete Dateien, nicht gesichtet.

## Was dann klar wurde: wie V3 die Uhr wirklich baute (haette ich vor dem ersten Auftrag lesen muessen)
`modelle/schwab_v3_gen.py` Z. 141-149, 227-228 + `modelle/schwab_v3/MASSNACHWEIS.md` Z. 38-47: (1) Wandebene je Seite aus Foto-Peilung (foto_mass --tri2d der Wandecken), Uhr EXAKT auf dieser Ebene; (2) Mitte/Durchmesser aus 2 Fotos auf der Wandebene; (3) vorhandener Baukasten `bauteile.Wand.zifferblatt` (Wulst, 12 Ziffern IIII als Staebe relativ zum Durchmesser, Nabe, Sonne+Mondsichel, Zeiger). Ringhoehen 10/6 cm und Uhrzeit = ANNAHME auch bei V3. Das Muster (Wandebene -> foto_mass auf der Wandebene -> Baukasten) gilt fuer ALLE V3-Bauteile; nicht uebertragbar: V3-Rumpf aus LoD2 x 0,933 und Relief aus OpenMVS (verstoesst gegen Gestalt-aus-Fotokanten).

## Meine Fehler (ehrlich)
1. V3-Auftraege aus dem Skill-Text geschrieben, `schwab_v3_gen.py` nie gelesen (-> Uhr-Agent erfand alles neu).
2. Falsche Prioritaet: erst Kettenauswertung/Messgeraet, Brunnen angefasst obwohl nicht gewollt; Nutzer wollte V3-BAU.
3. `finder.sh` kopierte `audit/abweichungen_liste.json` (alt) statt `finder_*/liste/abweichungen.json` -> erster Galerie-Vergleich lief auf nichts. Gleicher Fehler im Dachfuss-Skript (dort Auswertung aus liste/, ok).
4. Root-Platz 2,3 GB < 3-GB-Jobtor: zwei Agenten konnten nicht messen. Fehldeutung: Worktree-Sperre (PID 37011) hielt ich fuer fremde Sitzung - war die eigene.
5. Zeitschaetzung "1-1,5 h" fuer die Uhr zu hoch geraten, nicht nachgesehen.
6. Wandbild/Sweep/wandlage_fotokanten (3 Wochen Arbeit) in den Auftraegen nicht genannt.
7. Uhren-Agent ueberschrieb 4 Dateien in `eck-1210/tools` (Symlink im Lauf-Repo) 10:21-10:30, wiederhergestellt aus 6bca9d260 (cmp ok fuer 3). Auftraege muessen "nur eigene Kopie" sagen.

## Lehren
- Vor V3-Auftrag: V3-Generator + MASSNACHWEIS des Bauteils lesen, Bauweise in den Auftrag.
- Zeitabhaengige Teile (Zeiger, Sonne, Mond, Nabe) im Tor maskieren.
- Gepaart messen, Datei aus `finder_<tag>/<name>/abweichungen.json`; Bild allein beweist nichts.
- Root-Platz VOR Agentenstart pruefen; eigene gemergte Worktrees entsperren (`git worktree unlock`) und entfernen.
- Wandebene zuerst (Hypothese): jedes Bauteil sitzt auf einer Wand; 0,12 m Fehler dort erklaert, warum Galerie/Dachfuss kaum etwas brachten.

## Laufend / Offen (Stand 11:30)
- Uhren-Agent (opus): V3-Baukasten `zifferblatt` auf gemessene Wandebene, Wandbild+Sweep, Zeitteile im Tor maskiert, dann gepaart.
- Wandebenen-Abgleich (sonnet, Zweig noch offen): je Seite Peilung (>= 3 Fotos) gegen Ebenen der Kette bei z 10/20/30/35 -> `audit/wandebenen_abgleich.json`.
- Danach (Plan): Bauteile nach V3-Muster in Fleckenreihenfolge (Durchfahrt, Galerie-Anschluss, Fenster, Laterne); Workflow (Punktwahl-Agent -> Bau -> gepaarter Messjob -> Skeptiker) erst wenn die Uhr das Muster belegt. Guthaben knapp: ein bis zwei Agenten, guenstigeres Modell fuer reines Messen.
- Ungemergt: int-integration-1211a (rot), Galerie-Zweig (gleich), Dachfuss (nur Doku), Uhren-Zweig (Tor rot). BAUWEISE unveraendert 62/66 (Werkzeug im Worktree zaehlt 63/66).
