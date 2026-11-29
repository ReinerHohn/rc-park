---
name: v3-rezept
description: RC-Park - ein Bauteil (oder Stillstand der Kette) nach dem Rezept des Handmodells V3 in die Kette bringen - Bauweise gegen V3 vergleichen, Masse als Punkte aus guten Fotos, Bauart-Baustein (Baukasten erlaubt), Vektor, Rueckprojektions-Tor. Verwenden bei "Kette soll V3 erreichen", "warum ist V3 besser", Stillstand nach 2 Laeufen ohne Gewinn, neuem Bauteil-Agenten, "Plan Handmodell in Kette". Aufruf: "/v3-rezept <objekt> [bauteil]".
---
Grundlage: `modelle/PLAN_HANDMODELL_IN_KETTE.md` (Abschnitte BEWEIS 29.11. 16:45 und UMSETZUNG 17:30 - nur diese lesen). OBERSTE REGEL gilt: Masse/Lage aus Fotokanten, Wolke/LoD2/DOM1 nur Veto/Hoehe/Gegenprobe.

**A. Vergleich zuerst (vor jeder neuen Runde, ~10 min)**
0. SEHEN FUER JEDES FEATURE (Pflicht, Nutzer 29.11. 18:30 nach Tuermchen-Kegel): jedes gebaute Bauteil aus `elemente.json` hat eine automatische Messzone (Projektion seines Koerpers in die Fotos) und wird in jedem Lauf am Foto gemessen. Bauteil ohne Zone / < 3 Fotos = ROT; F1 klar unter dem Rest = GELB -> naechste Teilbau-Runde. Feste Zonenlisten allein sind verboten (Tuermchen fiel 2 Wochen durch).
1. `elemente.json` des Handmodells (`modelle/schwab_v3/elemente.json`) gegen den besten Kettenstand je Bauteil: Bauweise (VEKTOR-Bauteil / RASTER-Hoehenfeld / HUELLE / Wolke), Massquelle, Mass in m (V3-Rohmasse x 0,933).
2. STL-Schnittprofile (Breite je Hoehe) V3 gegen Kette + Laser-/Wolkentraufe zeichnen (Vorlage: Bild `modelle/schwabentor-1122/bestand/beweis_dachprofil_v3_gegen_1129a_FALSCHER_RAHMEN.png - erst V3 per ICP in den Kettenrahmen legen (dreiervergleich_1128/rahmen.json), sonst Rahmenfehler statt Bauweise`); `audit/hoehe_gegen_dom1.json` lesen - rot bleibt rot, nie "Konflikt".
3. Foto-F1 (`tools/versuche/dreiervergleich_1128/dreiervergleich.py --fotos_alle_zonen`) nur als EIN Beleg: es sieht Silhouette, Hoehe, Pfostenzahl und Druckbarkeit kaum. Detailbild selbst ansehen.

**B. Rezept je Bauteil (jeder Punkt Pflicht)**
1. Masse als PUNKTE aus GUTEN Fotos: scharf, frontal/nah, frei laut `tools/foto_stoermaske.py`, >= 3 Fotos, verschiedene Richtungen, Mehrheit/MAD - nie Median ueber alle Fotos. Triangulation mit `messprotokoll/K-*.json`. Fotozahl + Restfehler je Mass.
2. Bauart-Baustein in `tools/bauteile.py` (Baukasten/Vorlage erlaubt, Nutzer 29.11.: wenn rueckprojiziert passend): z. B. Zeltdach = Traufecken+Knick+Ueberstand, Rundbogenfenster = Nische+Oeffnung+Sohlbank, Uhr = Ring+12 Ziffern+Zeiger, Laterne/Haube = Drehprofil, Galerie = Pfosten/Holm/Streben.
3. Vektor-Koerper; Raster/Hoehenfeld nur fuer Steinoberflaeche. Keine Handwerte, V3-Zahlen nie in den Code.
4. Tor: Rueckprojektion (dreiervergleich, gleicher Fotosatz) >= alte Variante, druckbar (Stege >= 0,8 mm bei 1:87, keine Inseln < 1 mm2, `tools/schweben_pruefen.py`), Laser-Hoehenveto <= 0,5 m. Wahl automatisch, Zahlen ins audit-JSON.
5. Test zuerst rot, dann gruen; `tools/schnelltest.sh`; Konstanten in `tools/schwellen_register.json`.

**C. Ablauf / Agenten**
- Je Bauteil ein Agent im Worktree (opus), Auftrag nennt diesen Skill + `bauteil-runde`; lokal nur Code waehrend einer Kette, Teilbau/Messung auf dem Pod (`/media/oem/rcdaten/tmp/pod_mess_1129/LIESMICH.md`).
- Abnahme mit `3d-agent-abnahme`: Bild Foto | V3 | alt | neu dem Nutzer zeigen, eine Frage "passt / passt nicht / mach mal so".
- Erst wenn die Teile ihr Tor bestehen: ein Kettenlauf mit allem, Bestand-Tor, nie schlechter als Bestand.
- Statuszeile je Bauteil im Plan-Abschnitt UMSETZUNG nachfuehren (Rezept-Punkte 1-4 erledigt?).
