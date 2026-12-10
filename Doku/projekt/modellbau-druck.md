# 🖨️ Modellbau & Druck  ← [PROJEKT.md](../../PROJEKT.md)
Kapitel: `Doku/modellbau/` · Methoden: `modelle/archiv/METHODIK_KOMPLETT.md`, `modelle/MASSSTAB.md` · **Unteräste (vollständig, je Quelleintrag eine Zeile):** [druck](modellbau-druck/druck.md)

## Gilt
- Merksatz: „Alles Flache lasern, alle Körper drucken, den Blickfang scannen/Resin."
- Generisches kaufen (Faller & Co.), nur Freiburg-Einzigartiges selbst drucken.
- Qualität vor Material: Detail nie für Verschnitt/Zeit opfern; Terrain-Laser mit smooth 0.
- Will der Nutzer lasern, den Laser-Lauf selbst starten (`grbl_send.py --yes`).

- Kein Slicen/Probedruck vor Detailtreue, nur auf ausdrücklichen Nutzerwunsch – dann Drucker selbst starten [Memory feedback-kein-druck-vor-details, reference-drucker-starten]
- Details (Uhr, Zierteile) als Klipsteil auf den Bambu (0,4); MK4S (0,8) nur grobe Wand mit Rippen, Rahmen, Brim [Memory feedback-druck-details-bambu-wand-prusa, 17.11.]
- Wandstärke im Druck `WAND_MM` 1,2 mm (drei Bahnen 0,4) = 0,10 m bei 1:87 („minimal dünn, stabil, schnell“) [PIPELINE_FASSADEN Z.129, Nutzer 16.11.]

## Versucht
**H0-Druck aus der Foto-Pipeline (Bambu P1S, Prusa MK4S, ab Nov.)**
- 03.11. · Slicer-Bericht als Freigabe → ✗ drei Fehldrucke · Zapfen = Luftdruck, Bettart Cool vs Textured PEI (55 °C); Schnitt ansehen [Memory bambu-p1s-druck-lektionen]
- 03.11. · Bambu-CLI mit geerbten Profilen → ⚠ Falle · Profile abflachen, sonst 0,2-mm-Standard; `M190 S55` prüfen [Memory bambu-p1s-druck-lektionen]
- 17.11. · PrusaSlicer-G-Code mit `M862.3 P "MK4"` → ⚠ Falle · MK4S hält mit Rückfrage; `prusa_slice.py` schreibt MK4S [15493969e]
- 17.11. · 1-mm-Wand mit 0,8-Düse ohne Aussteifung → ✗ Wand verzog, Uhr drückte durch · Innenrippen (schlank 60 mm/0,9 mm) + Rahmen + Brim 5 mm [Memory feedback-druck-details-bambu-wand-prusa, 1494f928d, 8dd6b782e]
- 17.11. · Zeiger-Aufsätze 0,68 mm → ✗ löste sich · ≥ 1,0 mm; mit Brim → Fäden ↺ Spritzling mit 3-mm-Rahmen, sonst Raft (`--floss`) [19477b6a8, 2a7e0ab6b, 05f1b00ff]
- 17.11. · Wanddetail als Klipsteil (`druck_klips.py`, Schnitt an Grundplatte, Stiftlöcher mit 0,6-mm-Haut) → ✓ Methode [9f293b287]
- 17.11. · aufrechter Hohlkörper → ↺ flache Wandpaneele + Steinplatten · ~2,5× schneller (gemessen) [PIPELINE_FASSADEN Druckzeit 17.11.]
- 17.11. · Einsatz-Bauart (1-mm-Wand, Sockel hohl) → ✓ Methode · 334 statt 824 cm³, 14 h statt 24 h [PIPELINE_FASSADEN Agentenrunde 17.11.]
- 17.11. · Klebefalz nur am Rand + Eckpfosten → ✗ verworfen · Körper zerfiel in 243 Stücke [PIPELINE_FASSADEN 17.11.]
- 17.11. · Luftinseln je Schicht prüfen + Stützen (`druck_luft.py`) → ✓ Methode · Anlass Zeiger-Spaghetti [c0b901f63, 27c68ac03]
- 18.11. · Luftstützen ohne Taschen-Kenntnis → ⚠ Falle · ragten in Putz; Platte auf Tasche minus halbes Fügespiel beschneiden [ZIEL V8, f97f9adcc]
- 18.11. · eine Plattenebene je Wand → ↺ Plattentiefe je Pixel (geneigte Ebene + 0,6-mm-Stufen) · Restwand < 0,6 mm 41 % → 2 % [b649c0db5]
- 18.11. · ringschicht über alle Schnittstücke schließen → ✗ falscher Hohlraum · nur Stücke > 0,05 m² [NICHTS_GEBRACHT 18.11.]
- 18.11. · Fehlerfall-Testobjekt gelöscht → ⚠ Falle · Ursache nicht mehr nachstellbar; Fehlerfälle bis Klärung behalten [NICHTS_GEBRACHT Druck-Taschen]
- 12.11. · Dachziegel-Leisten bündig mit Teilrand/über Traufhülle → ⚠ Falle · 91 Teilnetze; Leisten nie über Hülle/Dachenden [NICHTS_GEBRACHT kreis1 040618, L-KR40]
- 12.11. · Teilnetze für Konsolen gehalten → ⚠ Falle · erst Mini-Splitter prüfen (`druck.splitter_verwerfen`) [REGELN Linienhafte 4]
- 09.11. · Druckteilung nach Geometrie (Schnitt in waagerechte Unterseiten, beste von 6 Lagen) → ✓ Methode [L12]
- 01.11. · 0,4-mm-Düse für Reliefteile → ⚠ 108/113 zu dünn · Details mit 0,2 bzw. als Klipsteil [FERTIGUNG_SPLIT Düsenprüfung]
- 17.11. · `druck_vorcheck` für große Netze auf GPU → ✗ 14 GB VRAM, Absturz · ab 150k Dreiecken Embree [PIPELINE_FASSADEN Z.435]
- 17.11. · Bemalung: OBI-Wandfarbe als Grundierung, UHU-Sprühkleber → ✗ · Grundierung Army Painter Matt Grey, Sealant vor Decal, Acryl-Mattlack; OBI nur Lasur [Memory user-malmaterial-bestand]
- · Stein-Finish: Wash über Marble/Grau, Drybrush, dünn in Schichten → ✓ Methode [archiv/FINISH_STEINGEBAEUDE.md]

**Gelände, Laser, Stadtmodell (Okt.)**
- 22.10. · Farbe per AMS „Scan → AMS → fertig farbig" → ✗ Irrtum · nur 2–8 Volltöne, langsam, Abfall; Hero über Vollfarb-Service, sonst bemalen
- · ganze Stadt selbst drucken → ↺ kaufen + nur Wahrzeichen drucken · ~90 % weniger Druckzeit
- · alles lasern bzw. alles drucken → ↺ Hybrid (flach lasern, Körper drucken, Blickfang scannen)
- · LAD-BW-Münsterscan kommerziell nutzen → ⚠ Lizenz CC BY-NC · Freigabe oder eigener Scan
- 06.10. · Drohnenscan-Detail per Höhenfeld-Solidify → ✗ rastert zu Blobs · Screened Poisson
- 25.10. · Kanten-Lineale per Halb-Überblattung (Kerben) → ✗ brachen Rippe Y4 · oben aufkleben
- 24.10. · clean-contour (Douglas-Peucker) für Terrain-Platten → ✗ zerzog flache Platten · Open3D + Grid-Clip [1c339f2]
- 18.10. · Terrain glätten (smooth 0.8) für dichteres Nesting → ✗ Qualität vor Material
- 18.10. · Band-Rippen (`--rib-depth`) → ↺ Rippen bis Boden · 6-mm-Bänder zu wabbelig [d30ebc7]
- 22.10. · Fingerzinken mit Einzelzahn → ⚠ Sollbruch · mehrere Finger je Stoß, nur bei hoher Rippe
- 14.10. · Mini-SMD-LED-Schlitze in der Petersdom-Kuppel → ↺ Ø3,3-Bohrungen für 3-mm-LED
- 11.10. · Gelände-Überhöhung 3,7× → ✗ zu spitz/fake · 1,5–2×, auf allen Kacheln gleich
- 08.10. · 0,8-Düse für Hohl-Gelände (4,5× schneller erwartet) → ⚠ nur ~1,6× und mehr Plastik
- 11.10. · 1,2-m-Hirschsprung true-scale → ⚠ Material ∝ Fläche² (~31 kg/700 €) · 60 cm Sweet Spot
- 28.10. · Feindetail als Mikro-Geometrie (31.560 Sprossenteile) → ✗ nicht watertight · ↺ 20.11. entschieden: echte Löcher/Relief, aber druckbar ≥ 0,8 mm, keine Mikroteile
- · S9-Laser über HP-Dock / Pack-Report vertraut → ⚠ Serial-Abbruch · USB direkt; echten G-Code-Bereich prüfen (442 statt 410 mm)
- 28.11. · Kette 1128d/e Schwabentor: Pruefstand „3 Koerper (Soll 1)“ ohne Zuordnung → ✓ Ursache · loser Quader 7×7×13 mm = `bauteile.kastenkoerper_aus_wolkenrest` kasten0 (w0 aus Wolkenmessung, Wand f01 danach −0,26 m versetzt) → Kontakt-Guard (Rückseite bis an die gebaute Wand, sonst nicht gebaut); 1-mm-Krumen an Ecke w06/w07 z 0,31–0,41 haengt nur an EINER Ecke (Kneifstelle, 2-cm-Relief) – offen · `tools/lose_teile.py` meldet je losem Teil Lage/Lücke/Wand/Beleg, `tools/test_lose_teile.py`
- 28.11. · Kette 1128i: schraege „Fahne“ quer über die ebene Turmwand w04 im Viewer → ✓ Ursache · voller STL eben (Ebenenrest 0,4 µm), Fahne erst nach Quadrik-Vereinfachung (300k) aus Fächer-Dreiecken von manifold3d (Kante bis 431 mm, 0,003 mm breit); 51 549 Fahnen (Kante > 20 mm, Höhe < Kante/20), davon 89 % in den ebenen Relief-Schichten von w01 hinter dem Vorbau (Zellraster-Rückfall), Bestand 24.11. 17 908 · Behebung `bauteile.stl_schreiben -> fahnen_aufloesen` (Kanten teilen + ebene Delaunay-Flips, Form/Fläche gleich, 1128i-STL 51 549 → 0, +100k Dreiecke, ~2 min 1 Kern) · FAHNEN-TOR `tools/lose_teile.py --nur_fahnen --tor` in jeder Abnahme, Test E in `tools/test_lose_teile.py`
- 28.11. · Fahnen-Behebung Teil 2 (alle Schreibwege + Laufzeit) → ✓ 5 Generatoren ohne stl_schreiben (martinstor_v4, martinstor_gk, schwabentor_gen, baukasten_gen, hintergrundhaus) schreiben über `bauteile.stl_netz_schreiben`; Vorher/Nachher an 27 vorhandenen STL: Fläche gleich (≤ 1e-6), Volumen gleich, Fahnen → 0 außer schwab_auto 2 und kaufhaus_grob/grob2 je 136 (Netz schon vorher nicht wasserdicht; Tor nennt jetzt 'an offener Kante'). ✗ Parallelfassung je 160-mm-Zelle (8 Kerne, 42–52 s): Echtbau schwabentor-1122 18 Körper/nicht wasserdicht – eingefrorene Zellränder → 1,8× Teilungen, neue Mittelpunkte fallen in float32 auf vorhandene Punkte (430) → verworfen (Memory `memory/feedback-im-zweifel-qualitaet`). Gilt: seriell + Mittelpunkt in float32 gerundet + Doppelpunkt-Sperre + Wächter (Kantenfehler nach float32-Einlesen ≤ vorher, sonst Eingangsnetz). Echtbau schwabentor-1122: Fahnen 51 556 → 0, 69,7 s im Generator (Probe 60 s), wasserdicht 1, Körper 4 = gleich wie ohne Fahnen-Schritt; Abnahme rc 1 wegen Körperzahl + HOEHEN-TOR, beides auch ohne Fahnen-Schritt (fremd).
- 29.11. · Abnahme schwabentor-1122 (Kette 1128i/1129a) „Koerperzahl 4 (Soll 1)“, auch ohne Fahnen-Schritt → ✓ Ursache · (a) loses Teil 4,6×11,6×8,6 mm = „Band f00 z 2,35-3,10“ (`bauteile.linien_aus_json`, Profil-Ecken = Teil-Ecken): Stab-Sonde 0,15 m UNTER dem Band traf eine vorstehende Reliefzelle (w −0,17), in Bandhoehe lag die gebaute Wand bei w −0,39 → Rueckseite 0,03 m vor der Wand; Fix Kontakt-Guard in Bauteilhoehe (`wand_hinter_streifen`, Rueckseite bis an die Wand, Front aus Fotokanten; > 0,5 m = nicht gebaut), Test `tools/test_linien_bauteile.py` (j)/(j2) rot→gruen · (b) Splitter < 0,2 mm, Volumen ~0, Lage wechselt je Bau (1128i w01 z 25,4; 1129a/jetzt w07 z 9,8): Rohkoerper vor `stl_schreiben` = 1 Teil, erst `kneifkanten_schliessen` (Runde 2, r 0,375 mm, Kneifkanten an der Reliefnaht z 9–10 m) spaltet sie ab; schiefe Kloetze schlechter (1→10 Teile) → Teile-Waechter nur in `stl_schreiben` (Klotz einzeln, 2r/4r, sonst weglassen + melden); in `aushoehlen` verworfen (13–28 Kloetze weggelassen ohne Not) · Ausschnitt-Fixture als Test ✗ (Mesh64-Neuladen zerlegt den Ausschnitt schon vorher in 3–9 Teile) – Beleg nur am echten Bau (Abnahme danach: 1 Koerper, wasserdicht, Fahnen 0; Waechter vergroesserte 2 Kloetze, 0 weggelassen)
- 10.12. · Kasten statt Schraegkonsole (rechte Nordkonsole, Finder kurz_20261210_004631 #23/#43, Bestenliste 57 m) → ✓ Ursache BEWIESEN, Fix `bauteile.kneifkanten_schliessen(r_max)` · Datei-Spur je Bauschritt auf den Eingaben des Laufs (Generator bis vor stl_schreiben, Messung nach jedem Schritt): bis einschliesslich mindestwand KEIN Kasten (Front 0 m2, 2067/1620 Dreiecke im 0,6-m-Umkreis); erst `kneifkanten_schliessen` in stl_schreiben (r 0,25 mm x 1,5^5, Teile-Waechter x 4 = 7,6 mm Druck = 0,66 m echt um eine Kneifkante an der Hohlschale x 3,21) setzt ihn: Front 1,316 m2 bei x 3,88, Umkreis 20/124 (echtes STL 20/121). Mit Obergrenze (r_max = 4 x Start-r, Rest 'kneifkanten Obergrenze ... weggelassen (offen)') Front 0, Umkreis 2197/1760 (Bestand 213122: 1607/1697). G6 (netz_tor/nur_belegt) WIDERLEGT: Relief-Stufe mit/ohne NETZ_RELIEF_FREI bitgleich (111 502 Ecken, max. Abweichung 0). Test `tools/test_kneif_obergrenze.py`. Generalisierung am ganzen Modell (Differenz alt - neu im selben Prozess): nur 2 nennenswerte Stuecke, beide an w01 Nord (Kasten-Klotz 1562 mm3 Druck um x 3,8 y 19,6 z 7,6; Innenfuellung 1920 mm3 hinter der Wand x 2,6-3,4), sonst nirgends (Sued, andere Konsolen unveraendert); martinstor-Regression mit/ohne Grenze gleich (9 Altabweichungen der Basis, STL 32 614 Dreiecke beide). Bild `modelle/schwabentor-1122/bestand/beweis_kasten_konsole_20261210.jpg`. Offen: 4-8 Kneifkanten an der Konsolen-Hohlschale bleiben offen (Ursache weiter vorn, aushoehlen/Relief-Naht), Beweis-Ordner `/media/oem/rcdaten/tmp/kasten_beweis/`.
- 10.12. · Folgeauftrag Kneif-Obergrenze (Kurzkette kurz_20261210_030824, Treppenturm-Haubenfuss Spalt) → Kneif-Grenze war es NICHT (Spur 030824 alt/neu am Turm gleich; Ursache Hoehenangleich, siehe `bauteile-kreis/formfamilien.md` 10.12.). Zusaetzlich GRENZE NACH WIRKUNG in `kneifkanten_schliessen`: ueber r_max darf ein Klotz weiter wachsen, wenn das neu hinzukommende Volumen (Klotz minus Koerper) <= (2 r_max)^3 bleibt (Klotz liegt im Koerper), sonst offen + gemeldet. Offene Kneifkanten ganzes Modell, ganz alter Code -> Fix: 030824-Eingaben 2 -> 2 (absolute Grenze haette 4); 004631-Eingaben 0 -> 6, alle an der Konsolen-Hohlschale x 3,2 y 19,1-19,7 (+1 bei z 4,55) = genau die Kanten, die der alte Code mit dem Kasten (+1381 mm3 Druck, Front 1,233 m2) schloss; mit Fix Front 0, Kasten weg (Bild `/media/oem/rcdaten/tmp/kasten_beweis/bilder/konsole_fix.jpg`). Test `tools/test_kneif_obergrenze.py` Fall 5 (duenne Schlitze schliessen trotz r > r_max, dicke Hohlraeume bleiben offen; alt rot). Offen: Kneifkanten der Hohlschale an der Quelle beheben (aushoehlen / Relief-Naht x 3,21), dann ist auch 004631 nicht schlechter.

## Offen
- Druck: 9 Steinplatten mehrteilig (meist 2 Stücke); Bausatz ohne Steinplatten; Testdruck Steinplatte (Fugen 0,35 mm sichtbar?); `druck_paneele.py` nicht gebaut (Stand 20.11.) [ZIEL Übergabe, PIPELINE_FASSADEN Z.456]
- Stand Höllental-Gerüst: `modelle/hoellental_geruest_a3/STAND.md`
