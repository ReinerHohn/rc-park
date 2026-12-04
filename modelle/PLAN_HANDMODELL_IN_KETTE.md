# PLAN: Handmodell in die Kette (Nutzer 24.11.2026: "extrem wichtig – davon haengt mein Projekt ab")

**Ziel:** Die Gesamtkette baut das Schwabentor aus Fotos AUTOMATISCH mindestens so gut wie das Handmodell `schwab_v3`
(Zielbild `modelle/schwabentor-1122/bestand/ZIEL_handstand_schwab_v3__*.jpg`) – ohne Handwerte, ohne Katalogteile.
Danach dieselbe Kette ohne Sonderweg an einem zweiten Objekt (Gegenprobe, dass es verallgemeinert).

## 1. Wie das Handmodell entstand (schwab_v3_gen.py, 15.–17.11.)
- H1 **Punkte picken:** je Bauteil Fotopunkte auf 1–2 Fotos, gewaehlt vom AGENTEN mit Bildansicht (Nutzer 03.12.: "nicht per Hand, das hat schon der Agent gemacht") -> `tools/foto_mass.py --tri/--tri2d` auf der Wandebene
  -> 56 Messprotokolle `M-<foto>-<nr>` in `modelle/schwab_v3/masstabelle.json`.
- H2 **Bauart je Bauteil:** typisierter Bau mit den Massen: Galerie (Boden, Bruestung, Holm, Knaggen, 3 Pfosten, 6 Streben),
  geschweiftes Pultdach, Rundbogenfenster (Blendnische + Oeffnung + Sohlbank), Uhr (Zifferblatt + Innenfeld), Spitzbogen-Tor,
  Steingewaende (fassade_fein -> steine_aus_foto), Traufkasten/Zeltdach/Laterne aus Foto-Triangulation.
- H3 **Relief:** OpenMVS-Netz + `relief_aus_fotos_mono.py` (Depth Anything V2, Apache-2.0) + `tiefe_lokal.py` (PatchMatch fein).
- H4 **Massstab:** DOM1-Laser (Faktor 0,933), Lot aus Foto-Vertikalen.

## 2. Der automatische Weg (je Hand-Schritt eine Kettenstufe)
- A1 statt H1 – **Kantenmessung je Bauteil:** Erkenner liefert die ZONE im Wandbild (fassade_fein je Flaeche) -> Kanten-Tiefen-Sweep
  in dieser Zone ueber mehrere Fotos (Kantenstufe) -> Massliste im GLEICHEN Format wie die Hand-Protokolle (`quelle: auto`, Fotos, Streuung).
  Wandbild = Bauplan: mehrere Wandbilder fuer mehrere Ebenen (Wand, Vorbau-Front, Dachflaeche).
- A2 statt H2 – **Typ + Baustein:** Bauart aus Wandbild + Formfamilie aus >= 3 Fotos -> generischer Baustein in `tools/bauteile.py`
  (Galerie/Balkon, Vordach_walm/geschweift, Rundbogenfenster mit Nische, Zifferblatt aus Fotos, Spitzbogen). Generator ruft nur auf.
- A3 statt H3 – Relief: Kettenstufen mono_relief/tiefe_lokal (laeuft, pruefen).
- A4 statt H4 – Massstab unabhaengig (Gebaeudemass/DOM1), Nah-GPS nur mit Schrumpftest (Agent 24.11.).

## 2b. Kernursache (Weg-Analyse 24.11., `modelle/WEG_HAND_ZU_KETTE.md`)
Fuer fast jedes Bauteil gibt es einen Erkenner. Ist ein Mass unsicher, STREICHT die Kette das typisierte Bauteil oder faellt auf Hoehenfeld/Kasten
zurueck; die Hand hat bei derselben Unsicherheit typisiert gebaut und die Luecke als ANNAHME belegt. GRUNDSATZ NEU: Form aus >= 3 Fotos belegt
-> typisiert bauen, nie verwerfen und nie Hoehenfeld.
**ENTSCHIEDEN 24.11. (Nutzer): "Alle Masse muessen aus Fotos kommen."** Bausteine (Galerie aus Boden/Bruestung/Pfosten/Streben, Vordach,
Nischenfenster, Zifferblatt ...) sind erlaubt, wenn JEDES Mass und jede Stueckzahl aus den Fotos gemessen ist. Fehlt ein Mass: zuerst weitere
Fotos/Kameras/Ansichten derselben Stelle messen; nur wenn das scheitert, ein AUS DEN FOTOS abgeleiteter Wert (Wandbild-Proportion,
Schattenbreite, Nachbarmass desselben Bauteils), im Audit als ANNAHME mit Herleitung - nie eine feste Zahl, nie ein Handwert, nie Katalogform.
Schalter wie MIT_KATALOG_GALERIE entfallen: gemessener Baustein = Standard.
Wurzeln: `ebenen_bauplan.py:101` (frontale Kameras nur fuer Waende -> Vorbau-Ebene 3354 statt ~50 000 Kantenpunkte -> `ebenen_masse.py:98-109`
kein Kasten -> `bauteile.py:1023` Hoehenfeld; typisierte Galerie nur mit MIT_KATALOG_GALERIE=1, `bauteile.py:1011`), `nischen_fenster.py:333`
(Nische trotz Form 16/19 verworfen), keine Gesims-Stufe, `kantenstufe.py:178` fehlende_kanten_haufen liest niemand,
`umgang_aus_fotos.py:170/185` Pfostenzahl per Mehrheit statt je Wand.

## 3. Verbote (aus Rueckfaellen)
- Hoehenfeld/Tiefenbild NIE direkt als Gestalt bauen (Treppenkloetze 21.11. + 24.11.) – nur als Messquelle fuer A1.
- Kein stiller Kasten-Fallback: faellt ein Bauteil auf Kasten zurueck, meldet das Bestand-Tor ROT mit Bauteilname.
- Keine Handwerte aus schwab_v3 in Code/JSON; `referenz_hand.json` nur zum Vergleichen.
- Jede dokumentierte Sackgasse bekommt einen roten Test, sonst gilt sie als ungesichert.

## 4. Fortschritt messen (Bild schlaegt Zahl)
- Checkliste = alle `beleg()`-Bauteile von schwab_v3. Je Bauteil Status FEHLT / FALSCH / PASST (`tools/hand_vergleich.py`)
  UND Detailbild (`tools/neben_details.py`) gegen Zielbild – PASST nur, wenn beides stimmt.
- Bestand-Tor: kein Bauteil schlechter als der beste Kettenstand (`modelle/<obj>/bestand/`).
- Je Lauf dem Nutzer: Bild Kette | Ziel | Bestand, dann Zahl "x von N Bauteilen PASST".

## 5. Reihenfolge (nach Sichtbarkeit am Zielbild)
1. Galerie (Pfosten, Streben, Bruestung) · 2. Vordach geschweift/geneigt · 3. Uhr-Zifferblatt aus Fotos · 4. Rundbogenfenster mit Nische
+ Sohlbank · 5. Spitzbogen-Tor · 6. Eckquader/Steingewaende · 7. Traufkasten/Zeltdach/Laterne · 8. Sued-/West-/Ostseite gleich behandeln.
Bruchstellen je Bauteil mit Datei:Zeile: `modelle/WEG_HAND_ZU_KETTE.md` (Agent 24.11., wird nachgetragen).

## 6. Ablauf je Bauteil (Skill kette-schleife)
Bruchstelle -> ein Agent (Stufe + Test mit roter Probe, Bild an Kopie) -> Merge-Probe -> `ketten_probelauf.sh` -> Schnelltest 0 -> main
-> Kettenlauf -> Bild gegen Ziel + Bestand -> Status in Checkliste -> naechstes Bauteil. Zwei Laeufe ohne Fortschritt = Methode wechseln.

## 7. Fertig, wenn
Alle Bauteile der Checkliste PASST (oder im Bild mindestens gleich gut), Bestand-Tor gruen, Nutzer bestaetigt am Bild;
zweites Objekt durch dieselbe Kette ohne Sonderweg mit Fortschritt.

## 8. TIEFENPRUEFUNG 24.11. 23:30 (Nutzer: "tief ueberpruefen, ob wir konvergieren, ob wir gelernt haben")
**Gemessen (tools/hand_vergleich.py, gleiche Referenz, drei Kettenstaende):**
- Kette 1120 (22.11.): 11 von 11 PASST · Hoehen im Median +0,04 m.
- Kette 1122, Stand 24.11. 06:18: 4 von 11 · Hoehen im Median +0,56 m zu hoch (Galerie 0 statt 3 Pfosten, Nische 0,6 statt 1,95 m, Umgang 2 statt 4 Pfosten).
- Kette 1122, Stand 24.11. abends (zb/zc gemischt): 5 von 11 · Hoehen +0,28 m (Spanne -1,0..+1,4), Fenster 1 statt 2, Form gerade statt rund.
- Galerie-Ebene f00_vb0, Kantenpunkte an der Front: 40 902 (1120) -> 11 573 (06:18) -> 2 430 (abends), Ausladung 1,29 -> 1,24 -> 0,46 m.
**Urteil: bisher KEINE Konvergenz.** Der Neustart 1120 -> 1122 fiel von 11 auf 4 von 11 und blieb dort ueber 21 Laeufe (22.-24.11.).
**Warum niemand es sah (Lehre NICHT gelernt):** `referenz_hand.json` fehlte in schwabentor-1122 -> gesamtkette.py:899 ueberspringt den
Handvergleich STILL; `audit/konvergenz.jsonl` hat 1 Zeile mit F1 None/n 0; "ERGEBNIS DES LAUFS: 141 Stufen, 3 nicht in Ordnung" bei Treppenkloetzen.
Genau das stand am 21.11. im Kopf von hand_vergleich.py ("Kette meldete alle Stufen in Ordnung bei einem Quader"). Ein Messgeraet, das still
ausfaellt, ist dasselbe Muster wie ein Bauteil, das still gestrichen wird.
**Korrektur eigener Aussagen:** 11/11 reicht nicht (Nutzer 22.11. "noch nicht gut" bei 11/11) - die Zahl ist notwendig, nicht hinreichend.
Die 12-14 % Massstabsluecke wirkt im Endmodell NICHT (Massstabsterm 0,1-0,4 %); wirksam ist ein gemeinsamer HOEHENVERSATZ von rund +0,4..0,6 m.

### Arbeitsplan (abarbeiten, Stand je Punkt fortschreiben)
- P1 Messgeraet an: referenz_hand.json in 1122 (erledigt 24.11.), Grundlinie 5/11. Kette: Handvergleich nie still ueberspringen
  ("HANDSTAND NICHT GEMESSEN" = Stufe nicht in Ordnung), "x von N" + Bestand in die ERGEBNIS-Zeile, je Lauf eine Zeile in audit/verlauf_bauteile.jsonl.
- P2 BELEGT 25.11. (Agent hoehenbezug, Zweig agent-hoehenbezug): Strassenboden gegen DGM1 (tools/boden_dgm1.py, Paar in gemeinsamen Zellen): Kette 1122 -0,14, Handrahmen
  schwab_v3 -0,32, 1120 -0,56 m -> Kette - Hand-Rahmen nur +0,14 +-0,01 m; vom Median +0,41 sind +0,27 KEIN z-Null (je Bauteil). Referenzrahmen liegt zu tief, Kette nicht zu hoch
  (eher 0,14 m zu tief, in DGM1-Genauigkeit). hand_vergleich: 'HOEHENBEZUG BELEGT' -> bezugsbereinigt 7/11 (Uhr, Rundbogenfenster dazu; Galerie, Vordach-Anschluss, Tor-Breite, Umgang bleiben FALSCH).
  Neues Z-NULL-TOR tor_boden_dgm1 in gesamtkette (rc 3 ab |0,3| m; haette 1120 und v3 gemeldet). Die alte ANNAHME 'Hand 0,3-0,4 m zu tief' stimmt gegen DGM1 (-0,32), erklaert gegen die Kette aber nur +0,14, weil die Kette selbst -0,14 liegt.
- P2 ERGEBNIS 24.11. 23:50 (Massstab-Agent, Zweig in Probe 31): z-Null beider Ketten aus demselben Feinfit (LoD2 + DGM1); Strassenboden der Wolke
  1122 minus 1120 = +0,48 m (179 Zellen); gegen DGM1 liegt 1122 bei -0,1..-0,2 m, 1120 bei -0,4 m -> 1122 ist NAEHER am Gelaende, 1120 und
  vermutlich die Hand liegen 0,3-0,4 m zu tief (ANNAHME DGM1 +-0,2 m). Der Versatz ist also KEIN Kettenfehler. hand_vergleich urteilt jetzt
  zusaetzlich bezugsbereinigt: 1120 11/11 · 1122 06:18 6/11 · abends 5/11. Rueckschritt bleibt echt (Galerie, Tor, Rundbogenfenster, Umgang,
  Treppenturm-Traufe). Massstab: 12-14-%-Luecke sass im Nah-GPS von Teil 0, im Endmodell schon geschlossen; neue Regel Gebaeudemass vor GPS.
- P2 (alt) Hoehenversatz +0,4..0,6 m: EINE Ursache fuer 5 von 6 FALSCH am 06:18-Stand (Bodenbezug/z-Null des 1122-Rahmens gegen 1120). Zuerst klaeren.
- P3 Eingangs-Tor: Kantenpunkte/Kameras je Bauteilzone gegen Bestwert; Abfall > Haelfte = rot (Galerie fiel 41 000 -> 2 400 unbemerkt).
- P4 Aufgeben-Stellen: typisiert bauen, Masse aus Fotos (Galerie, Vordach, Nische/Sohlbank, Gesims, Uhr Sued, Umgang-Pfosten je Wand).
- P5 Formpruefung zum Zahlenvergleich: Foto-F1 je Bauteilzone (Bestand-Tor) + Detailbild; PASST nur mit beidem.
- P6 Zusammenfuehren -> Probelauf -> Schnelltest 0 -> Kette -> x von N + Bild Kette|Ziel|Bestand. 
- P7 Abbruchregel: zwei Laeufe ohne Anstieg von x ODER Bestand-Tor rot = Methode wechseln, dem Nutzer melden. Ziel 1: >= 9/11 + Bild wie 1120; Ziel 2: Bild wie schwab_v3.
- P5b Zweites Messgeraet blind: konvergenz.jsonl F1 je Seite/Bauteil = None fuer ALLE Fotos (1 Zeile nach 21 Laeufen) -> Agent 24.11. 23:10 (Zweig agent-konvergenz-f1, Arbeitsbaum auf /media/oem/scan).
- P6b Probelauf Probe 31 (Stand b0461e83f) rc 0 um 23:00; Merge nach main WARTET auf Galerie-Reparatur + Bestand-Tor (Regel: kein Merge bei Rueckschritt im Bild).
- P8 Offen (kein Agent, Plattenplatz): Tor-Scheitel/-Breite; Dachknick; Gegenprobe zweites Objekt.

## Stand (fortschreiben, neueste oben)
- 04.12. 10:00 · FOTOWAHL JE ZIELKANTE + MASS_ZIEL VOLLSTAENDIG (Zweig worktree-agent-a0812a4868eecf14c, nicht gemergt): Kopie Schwabentor mit Uebernahme
  BAUWEISE 63/75 -> 65/75 (Uhr f00 + f01 katalog -> vektor_fotomass). Synthetik Vorbau ALT 0/4 -> 3/4, Bogen 0/6 -> 5/6. Offen: Ausladung links kein Mass,
  Uhr-Mitte z -20 cm ungeklaert, f00/3 + f03/4 zweifelhaft uebernommen. Details `Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md` (letzter Abschnitt).
- 04.12. 02:00 · UEBERNAHME foto_suche + UHR EIN MASS (Zweig worktree-agent-a086117838a3b6cac, nicht gemergt): `foto_suche --uebernehmen` /
  `MIT_FOTO_SUCHE_UEBERNAHME=1` (Standard aus) schreibt ein Mass nur bei 'gemessen', >= 3 Fotos aus >= 3 Standpunkten, SE <= SE_MAX_M, Formklasse; gestalt_quelle
  nur bei allen Kantenmassen der Bauart. Uhr: vektor/ra treibt Basis+Wulst+Scheibe (bitgleich ohne Massaenderung). Kopie Schwabentor: BAUWEISE 63/75 -> 64/75
  (Uhr f00 -> vektor_fotomass), Probe ra +5 cm bewegt den STL-Rand +5,0 cm, die Foto-Messung aber nicht (offen). Details
  `Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md` Abschnitt "Uebernahme foto_suche + Uhr EIN Mass".
- 04.12. · SCHRITT (2) IN DER SUCHE VOM FOTO AUS (Zweig worktree-agent-af8b79c7d980be6f6, nicht gemergt): `tools/foto_suche.py` holt die erwarteten Kanten
  nur aus `bauart_kanten` (Laibung + Gewaende, Uhr-Umriss + Ringe + Ziffernband), Suchfenster je Kante, fehlende Kante bleibt leer, Fuge/Scheinkante gesperrt.
  Synthetik Tor mit Fuge 0,2 m neben der Laibung ALT +31,9 cm -> NEU <= 0,02 cm (5/5), Nische 15/15. Echt: Durchfahrt falsch 4,870 -> kein Mass (linke
  Laibung ohne Konsens), Nische u0/u1 SE 3 mm, Uhr r 2,491 am Rand; Ausladung kein Mass - Schraegsichten vorhanden, Fotowahl je Seitenkante fehlt.
  Uhr-Aussenrand haengt an d_aussen (npz + JSON) und ra zugleich (Clip) -> ra-Probe wirkt nur nach innen. BAUWEISE unveraendert (nur Messung).
  Details `Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md` Abschnitt 04.12.
- 03.12. nachts · (1) FOTOWAHL + (3) SUCHE VOM FOTO AUS gebaut (Agent, Zweig worktree-agent-afd98760edb3c0c47): `tools/fotowahl.py` (eine Funktion fuer alle Stufen, Grund je ausgeschlossenem Foto), `tools/foto_suche.py` (Zone +1 m, GPU-Sweep, Triangulation >= 3 Fotos, Protokoll quelle auto), Kettenstufe `foto_suche` hinter MIT_FOTO_SUCHE=1 (Standard AUS, nur audit). Schnittstelle fuer (2): erwartete Kanten {name, art, lage, bereich, w, rolle, seite} ueber `foto_suche.ERWARTET_JE_BAUART`. Synthetik ALT 0/15 -> NEU 15/15. Echt 03.12.: Nische u0/u1 + Uhr gemessen (Bilder angesehen, Kanten sitzen), Durchfahrt FALSCHE Kante (Fuge 0,2 m aussen) und Ausladung kein Mass -> beides braucht (2) Kantenwahl aus der Bauart bzw. Schraegsichten. BAUWEISE unveraendert 63/75.
- 03.12. 23:30 · SCHRITT (2) KANTENWAHL AUS DER BAUART gebaut (Zweig worktree-agent-a18c8dace0821ba4a, nicht gemergt): `tools/bauart_kanten.py`
  (Baustein -> erwartete Kanten, Doppelkanten mit Abstand) + `kante_signiert.messen(erwartet=)` (je erwarteter Kante, Nachbar-/Streifenregel), in
  teil_fotoform/rueckrechnung eingeschaltet. Synthetik rot->gruen; echt Nische u0 jetzt messbar (SE noch zu gross), Uhr-Umriss absolut gemessen (passt),
  Uhr d_aussen unmessbar wegen Generator (liest d_aussen nicht). BAUWEISE unveraendert 63/75 (Messung, kein Bau). Offen: Pruefsatz-Neumessung mit
  RCPARK_BAUART_KANTEN=an; Kandidat Uhr = vektor/ra. Details Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md § Kantenwahl aus der Bauart.
- 03.12. 22:00 · METHODENWECHSEL (Nutzer: "dein Plan klingt sehr gut", "setz das so um"): Rueckrechnung echt 0/5 (Ursachen je Parameter in
  Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md) zeigt: die Kette scheitert an den drei Entscheidungen, die bei V3 der Agent beim
  Punktepicken mit Bildansicht traf. Allgemeine Loesung = diese drei als Kettenregeln: (1) FOTOWAHL je Bauteil (Schaerfe, Blickwinkel, px/cm;
  verwackelt/schraeg raus), (2) KANTENWAHL AUS DER BAUART (Baustein nennt seine Kanten, z. B. Rundbogenfenster Nische/Rahmen/Laibung, Uhr
  Aussenring/Innenfeld; jede erwartete Kante einzeln messen statt 'staerkste Kante'; Fugen = passt zu keiner erwarteten Kante),
  (3) SUCHE VOM FOTO AUS (Zone im Wandbild grob -> Kanten in >= 3 guten Fotos triangulieren, kein gutes Startmodell noetig).
  Rueckrechnung nur noch Feinschliff/Pruefung. Naechste Agenten: erst (1)+(3) gemeinsam, dann (2); je synthetisch belegt, dann echt.
- 29.11. 20:45 · Uhr (Rezept v3, Zweig worktree-agent-aec0a25949886721a, nicht gemergt): Nutzer am V3-Druck "Zeiger viel kleiner, Ziffern viel zu klein" -> Ursachen benannt (Kreisausschluss schnitt Ziffernenden am Wulst ab; Zeigersuche nur r < 0,98 ri, Zeigermaske des Gestaltfotos endet am Innenring; Minutenachse nahe Mondachse ausgeblendet), Masse jetzt als Punkte je Foto (punkte_mass, Median/MAD). Rezept 1 Punkte aus >= 3 Fotos: Ziffern ja (9 bzw. 3 Fotos), Pfeilspitze NEIN (f00 nur Gestaltfoto, f01 2 freie Fotos - Zeiger verdeckt/andere Uhrzeit) · 2 Baustein ja · 3 Vektor ja · 4 Tor: druckbar ja, Rueckprojektion fuer den NEUEN Vektor noch nicht gemessen. Bild Foto|V3|alt|neu: /media/oem/rcdaten/tmp/uhr_vektor_1129/bild4_f00.jpg, bild4_f01.jpg.
- 25.11. 08:15 · Kette 1122zd (02:28-06:36, main 16c633f12, Probelauf rc 0): Handvergleich 5 von 11 (bezugsbereinigt 8 von 11, Hoehenbezug +0,41 m = EIN Befund, z-Null). Bild besser als Bestand: Uhr-Ring, Blendnischen mit Bogen, geschweiftes Vordach, Galerie mit Balkenkoepfen (keine Treppenkloetze). BESTAND-TOR ROT: fenster_tuer_f04 F1 0,81->0,70 / f04_3 0,81->0,69 (Tuer-Gewaende Nord fehlt im Modell, Bild belegt) -> Agent Tuergewaende; Galerie: Fremdblock unter der Galerie + feste Querschnitte -> Agent Galerie. Naechste Kette erst nach beiden. Nicht als Fortschritt gemeldet (Rueckschritt-Regel).
- 24.11. 23:30 · Tiefenpruefung: 11/11 (1120) -> 4/11 -> 5/11 (1122); P1 Grundlinie erledigt, P2-P5 bei Agenten.
- 24.11. 22:45 · Plan angelegt. In Arbeit: Galerie-Treppen + Bestand-Tor, Uhr, Vordach/Galerie-Pfosten, Weg-Analyse (WEG_HAND_ZU_KETTE.md),
  Kegeldach, Kanten ueber Traufe, Massstab. Checkliste: noch nicht gemessen.

## BEWEIS 29.11.2026 16:45 – warum V3 gut ist und die Kette nicht (Nutzer: "beweise es endlich")
Bild: `modelle/schwabentor-1122/bestand/beweis_dachprofil_v3_gegen_1129a_FALSCHER_RAHMEN.png` (FALSCH: ohne Rahmenabgleich, siehe KORREKTUR 18:05) (STL-Schnitte V3 gegen Kette 1129a, Laser- und Wolkentraufe).
1. Wo die Kette das V3-Rezept nutzt (Zone -> Fotokanten -> Mass -> parametrisches Bauteil), trifft sie V3 auf Zentimeter oder schlaegt es:
   Tor Nord Kette 4,31/3,90/6,63 m gegen V3 (x0,933) 4,32/4,01/6,47; Uhr 5,03/4,91 gegen 5,00/4,95; Foto-F1 (dreiervergleich_1128, gleicher Fotosatz):
   Kette gewinnt 12 Zonen (Bogen f01, alle 3 Uhren, Gesims/Baender), V3 11. Schaft unter der Traufe deckt sich mit der Wolke (11,4-11,6 m).
2. Wo die Kette ein VOLUMENVERFAHREN statt des Rezepts nutzt, verliert sie sichtbar:
   - Dach = Sichthuelle (dach_aus_fotos.py, eigener Kopf: "Sichthuelle >= wahrer Koerper, Einbuchtungen unsichtbar"): Modell +1,25 m ueber Laser (62 Pixel, MAD 0,13,
     hoehe_gegen_dom1.json), Wolke selbst am Laser (+0,5 %), Traufe 38,3 statt 36,6 m, Ueberstand 0,15-0,38 statt 0,83-0,9 m, konkaver Knick (V3 z 38,78) mathematisch
     unmoeglich. Foto-F1 Dachflaeche V3 0,786 gegen Kette 0,649. V3 trianguliert 4 Traufecken + Gratknick als PUNKTE.
   - Laterne: KORREKTUR 17:05 (Agent aa4e98a4): kein Zylinder - 1,52 m ist der Abstand der 4 Pfosten (je 0,18 m), sie stehen im STL auf dem Dach; 'schwebt' kam aus der Viewer-Vereinfachung. V3 Krempe 2,85 / Zwiebel 2,64 aus Foto-Profil, Kette dort 1,76-2,0 m.
   - Fenster Nord/Ost: Kette ein Rechteck (f03 1,0 m, Tiefe 0,05), V3 Verbund Blendnische 2,09 + Oeffnung 0,68 + Sohlbank; F1 V3 +0,16..+0,31 (3 Zonen, 23-27 Fotos).
   - Galerie/Vordach: Kette Hoehenfeld-Raster 0,2 m (vorbauten_bauplan), V3 Bauteil galerie(); F1 gleichauf - das Mass sieht den Unterschied NICHT.
3. Warum Wochen: (a) Optimiert wurde an Zonen-F1, in denen die Kette laengst gleichauf ist; die sichtbaren Fehler (Silhouette, Hoehe) sieht F1 kaum.
   (b) Das Hoehen-Tor war ROT (+1,25 m) und lief als "konflikt_foto_laser" durch - Laser darf laut OBERSTER REGEL Hoehe pruefen. (c) V3 = 26 Handmessprotokolle
   + 27 Nutzerkorrekturen + Bauart-Wissen je Teil; die Kette hat fuer Dach/Laterne/Fensterverbund/Galerie keine Bauart, nur Huelle/Raster.
Folgerung (Kette, kein Handwert): Dach, Laterne, Fensterverbund als parametrische Bausteine aus triangulierten Fotokanten-Punkten; Hoehen-Tor > 0,5 m = ROT, kein Durchlass.
4. Vektor gegen Raster (Nutzer 17:00: "V3 hat einen Vektor gemacht, die Kette irgendwelche Netze, die Uhr ist nicht druckbar gut"): V3 baut JEDES Bauteil als
   Vektorkoerper (Kreise, Boegen, Huellen, Bauteile.Wand.zifferblatt mit Ziffern/Zeigern), Raster nur fuer die Steinoberflaeche der Waende. Die Kette baut Uhr (Goldmaske
   der Fotos -> zerrissene Ziffern/Zeiger, Bild audit/neben_detail_uhr_f00.jpg im Stand 032940), Dach (Sichthuelle + Wolken-Schichtprofil) und Hoehenangleich als Raster.
   Konflikt: V3-Uhr ist gut WEIL sie Ziffernformen als Vorlage nutzt - fuer die Kette am 21.11. abgeschaltet ("kein Baukasten"). Entscheidung beim Nutzer.

## UMSETZUNG ab 29.11.2026 17:30 – V3-Rezept fuer JEDES Bauteil (Nutzer: "nutzen wir das jetzt endlich auch mal?")
Rezept je Bauteil: (1) Masse als PUNKTE aus guten Fotos (scharf, frontal/nah, Stoermaske frei, >= 3 Fotos, Mehrheit statt Median ueber alle),
(2) Bauart-Baustein (Baukasten erlaubt, Nutzer 29.11.), (3) Vektor-Koerper, (4) Tor = Rueckprojektion gegen Fotokanten >= alte Variante + druckbar + Laser-Hoehenveto.
Stand je Bauteil (V3-Bauart -> Kette heute -> Arbeit):
- Tor Nord/Sued: Spitzbogen-Vektor -> schon Rezept (gleichauf) -> nur Punkt (1) Fotoguete pruefen.
- Uhr Nord/Sued: Ring + 12 Ziffern + Zeiger -> Goldmaske (zerrissen) -> Agent Uhr laeuft.
- Zeltdach + Knick + Ueberstand: 4 Traufecken + Gratknick -> Sichthuelle (+1,25 m) -> Agent Dach laeuft.
- Laterne: Pfosten + Krempe + Zwiebel-Drehprofil -> Pfosten + Schichtprofil -> Agent Laterne/Turmhaube (gestartet 17:30).
- Rundbogenfenster: KORREKTUR 17:50 (Fenster-Agent Runde 8): Nord f00 ist in 032940 schon Verbund Nische+Oeffnung+Sohlbank (Masse weichen ab: Nische 2,11 statt 1,95, Oeffnungshoehe 1,45-1,52 statt 1,76); V3 gewinnt f01/f03 ueber das STEINGEWAENDE (steine_aus_foto), nicht ueber einen Verbund -> Fenster-Agent: Gewaende als Vektor-Baustein + f00-Masse aus guten Fotos neu.
  Stand 29.11. abends (Agent a234c2e1): Rezept 1-4 erledigt im Teilbau - Punkte aus guten Fotos (tools/drehprofil_punkte.py), Baustein laterne nimmt sie, Vektor-Drehkoerper, Tor Foto-F1 laterne 0,762 (V3 0,738, alt 0,668, 27 Fotos), Schweben gruen; Kettenlauf offen.
- Rundbogenfenster: Blendnische + Oeffnung + Sohlbank -> ein Rechteck -> Fenster-Agent umgestellt auf Verbund-Baustein.
  Stand 29.11. abends (Agent a234c2e1): Rezept 1-4 erledigt im Teilbau - Punkte aus guten Fotos (tools/drehprofil_punkte.py), Baustein laterne nimmt sie, Vektor-Drehkoerper, Tor Foto-F1 laterne 0,762 (V3 0,738, alt 0,668, 27 Fotos), Schweben gruen; Kettenlauf offen.
- Rundbogenfenster: KORREKTUR 17:50 (Fenster-Agent Runde 8): Nord f00 ist in 032940 schon Verbund Nische+Oeffnung+Sohlbank (Masse weichen ab: Nische 2,11 statt 1,95, Oeffnungshoehe 1,45-1,52 statt 1,76); V3 gewinnt f01/f03 ueber das STEINGEWAENDE (steine_aus_foto), nicht ueber einen Verbund -> Fenster-Agent: Gewaende als Vektor-Baustein + f00-Masse aus guten Fotos neu.
- Holzgalerie + geschweiftes Vordach: galerie() mit Pfosten/Streben, Vordach mit Schweifung -> Kasten/Raster -> Agent Galerie (gestartet 17:30).
  ERGEBNIS 29.11. (Zweig worktree-agent-a260e41cba7fa95e9): Galerie = galerie_punkte (Streben aus guten Fotos) + Wand.galerie, vorbau_f00 F1 0,624 -> 0,667 (37 Fotos, V3 0,625) GEWAEHLT;
  Vordach unveraendert (vordach_f00 0,581 alt / 0,580 neu / V3 0,502, 34 Fotos) - die Dach-Silhouette (Grat/Ortgang) wird in keiner Variante getroffen -> naechster Schritt Vordach.
  RUNDE 2 30.11. (gleicher Zweig): Rezept 1-4 erledigt fuer Vordach (Punkte = Traufkante/Traufenden/Silhouette aus 13 Fotos, unsymmetrisch, geschweift c +2,0;
  Baustein vordach_walm As_r; Vektor; Tor vordach_f00 0,699 -> 0,713 klar, 39 Fotos, V3 0,629) und Balkenkoepfe (konsole_mass 14 Fotos, Wand.galerie konsolen;
  vorbau_f00 0,777 -> 0,782 knapp). Pfostenzahl am oberen Holm NICHT zaehlbar (Pfeiler dunkel wie Holz) -> bleibt Kanten+Sweep. Tor-Zonen der Saat schnitten
  das auskragende Dach ab (w <= 0,3) - Nachmessung mit w bis 1,9 m; Dachumriss im Tor bei allen Modellen gelb = Messfrage, Projektionsbild trifft.
- Turmkoerper + Zeltdach (30.11., Agent turm_vektor, Zweig worktree-agent-a3806fb5dac06a60e): Rezept 1-4 erledigt. Waende = Fotokanten-Ebenen (wandlage_fotokanten, belastbar),
  Ecken = Ebenenschnitt, Wandkopf = Umgang z1_foto, Dach = dach_punkte (Traufecken 13-24 Fotos + Knick) als Ringe -> `tools/turm_vektor.py` (Massliste audit/turm_massliste.json,
  Kettenstufe bauplan_turm_massliste). gebaeude_aus_lod2 wird bei gueltiger Massliste NICHT aufgerufen (Schalter RCPARK_TURM_ALT=1 nur Vergleich). Relief nur Steinoberflaeche
  (Putz +- 0,07 m, turm_vektor.stein_max). Offen: Ost f02 Wolken-Veto/Fotoauftrag, Laser +1,25 m (R2), Silhouetten-Wandecken 0,38-0,68 m innen (Befund).
  Tor (27 Zonen x 69 Fotos, gepaart gegen 1130b): dachflaeche 0,593 -> 0,758 besser (V3 0,775), traufe 0,564 -> 0,681 besser (V3 0,696), 25 Zonen gleich, 0 schlechter;
  Waende = 1130b (Fenster/Baender: V3 gewinnt weiter). Massstab R2: Schild k 0,9697 -> Modell-Laser +1,29 -> +0,10 m (Tor tools/massstab_schild_tor.py); Befund Wolke x k -1,07 m, Wandkopf x k -1,11 m unter LoD2-Traufe.
- Treppenturm-Haube: geschweifte 12-eckige Kupferhaube -> Kegeldach -> mit Laterne (Drehprofil-Baustein).
  Stand 29.11. abends: NICHT gebaut - im Messsatz keine eigene Zone (nur Teilbau treppenturm), Silhouette meist einseitig vor der Turmwand; naechster Schritt: Zone im dreiervergleich + drehprofil_punkte mit einseitiger Breite.
  Stand 29.11. 19:40 (Agent af0357893, Zweig nicht gemergt): Rezept 1 ja (Profilpunkte aus 4-5 freien Fotos, drehprofil_punkte.punkte_haube; Kugel aus 4 Fotos), 2 ja (kegeldach_teile: n-Eck/Stange/Kugel), 3 ja (Vektor), 4 knapp (Foto-F1 Zone rund_rund0_dach 0,781 neu / 0,776 alt / 0,752 V3, 58 Fotos, +1 SE; Schweben gleich alt; Stange 1,0 mm H0). Offen: 12-Eck nicht belegt (t -1,2), Gesimsprofil, Anschlussdach zur Turmwand. ABDECKUNGS-TOR (tools/abdeckung_bauteile.py) als Kettenstufe: Stand 032940 meldet die Haube ROT.
- Gesims/Baender/Sohlbaenke/Traufkasten/Ortsteine: schon Vektor, gleichauf -> nichts.
- Wandzonen Fenster im Steingewaende (30.11. Agent wand-zonen-1130, Zweig NICHT gemergt): Baustein tools/oeffnung_bauart.py (Loch + Bogenfamilie + Steine/Fugen je Zelle als Mehrheit der Einzelfoto-Orthos,
  echte Mehrheit erst ab 5 Fotos) + bauteile.fenster_aus_json baut Steine je Vektor-Prisma (Fugen = Wandniveau). Rezept 1 ja (>= 5 Fotos, Mehrheit), 2 ja, 3 ja, 4 Foto-F1 gepaart gegen turm_vektor:
  fenster_f03 0,189 -> 0,353 (>= V3 0,327), fenster_f03_2 0,188 -> 0,391 (V3 0,446), fenster_f01 + f03_5 gleich (nur 3 Fotos -> unveraendert + Fotoauftrag; mit 3 Fotos war f01 0,50 -> 0,38).
  Offen: tuer_f04 (Tuer nie erkannt, ebene Orthos zeigen den runden Treppenturm nicht), linien_verdachung_f01 (Profil 1,2-m-Platte statt Kupferleiste), linien_band_f00_4 (Phantomband,
  Buckelquader), vorbau_f00 (Streben: 19/39 Fotos 5, 11 sagen 6 -> keine Mehrheit), oeffnung_bogen_f00 (Rahmenstufe + Bogensteine fehlen).
- Zonen Verdachung/Bogen/Durchfahrt (30.11. Agent zonen-verdachung-bogen-1130, Zweig NICHT gemergt): linien_verdachung_f01 Rezept 1-3 ja (Durchgang je Foto, Leiste 18,73-18,83 a 0,10
  statt 1,2-m-Platte, Teilbau vb1); oeffnung_bogen_f00 Rezept 1-3 ja (Steinring 0,54-0,91, 13/13 Fotos, Stufe/Vorsprung ANNAHME 0,07, Teilbau vb2); linien_band_f00_4 kein Detektorfehler
  (Steinraster). Durchfahrt-Innenform (Blindpruefung Nr. 15) Code + Test ja, f00 Decke 7,23 aus Fotos, f01 nicht messbar. OFFEN: Rezept 4 (Foto-F1 vb_dv2b lief bei Pause noch),
  Teilbau vb3 mit Innenform, Schnelltest + Regression auf dem Zweig.
- Steinoberflaeche: Raster (auch V3) -> bleibt.
- Grundkoerper Westwand-Drehung (Agent R3/R4, Zweig worktree-agent-a8a6143ac0aa2ecd0, NICHT gemergt): 2 Runden ohne Gewinn (Gesims f03 0,424->0,377, NW-Ecke 0,708->0,681) -> eingestellt 17:55. Offen: Tauschtest parallel-alt auf Fotokanten-Flucht (Drehung vs Lage); Hypothese Sweep misst Steinrelief statt Bauflucht.

## KORREKTUR 29.11.2026 18:05 zum BEWEIS 16:45 (Dach-Agent a364c777, Bild modelle/schwabentor-1122/bestand/dach_punkte_schnitt_1129.png im Zweig)
- FALSCH war: "Dach +1,25 m wegen Sichthuelle". Mein Beweisbild legte V3 (eigener, per Laser auf 0,933 skalierter Rahmen) und Kette (Kettenrahmen) OHNE Rahmenabgleich
  uebereinander. Im gemeinsamen Rahmen (V3 per ICP s 1,0347, dreiervergleich_1128/rahmen.json) decken sich V3, Huellen-Dach und neues Punktedach fast; ALLE liegen auf den
  Dachflanken ~1,2-1,3 m ueber DOM1, an der Traufe nahe am Laser. Punktedach gegen Laser: reiner Versatz +1,26 m, MAD 0,08.
- Damit ist der grosse Dach-Unterschied im Bild kein Verfahrensfehler, sondern Rahmen/Massstab (R2): V3 hat einen Lasermassstab 0,933 angewendet, die Kette keinen.
  Belege fuer "Kettenrahmen ~3 % zu gross": Normteil-Schild k 0,970, hoehe_gegen_dom1 k 0,969, V3-ICP 1/1,0347 = 0,966, Schaftbreite Kette/V3 1,05.
  Dagegen: massstab_hoehe_tor "belegt" (Wandoberkante Wolke 36,91 gegen LoD2 36,97). Vorsicht hoehe_gegen_dom1-Kopf: auf steilen Daechern ist "zu breit" von
  "zu hoch" nicht zu trennen. UNGEKLAERT - Entscheidung per unabhaengigem Mass (Vor-Ort-Mass Durchfahrt, Nutzer O3 "Beides").
- Bleibt gueltig: Uhr = Goldmaske zerrissen (Bild neben_detail_uhr_f00); Fenster f01/f03 V3 vorn ueber Steingewaende; Punktedach schlaegt Huelle am Foto-F1
  (Dachflaeche 0,760 -> 0,783, V3 0,794; Traufe 0,664 -> 0,683, V3 0,697; 48-50 Fotos) - Verfahrensgewinn klein, Abstand zu V3 halbiert.
- Bild beweis_dachprofil_v3_gegen_1129a.png ist ein Rahmenvergleich ohne Abgleich -> umbenannt in *_FALSCHER_RAHMEN.png.
- UMSETZUNG Dach (29.11. 17:40, Agent a364c777, Zweig worktree-agent-a364c777b8695d3a3): Rezept 1 Punkte ✓ (tools/dach_punkte.py), 2 Bauart ✓ (bauteile.zeltdach_aus_punkten), 3 Vektor ✓, 4 Tor: F1 Dach 0,783 / Traufe 0,683 >= alt 0,760/0,664 ✓, Laser ✗ +1,30 m (V3 im selben Rahmen ebenso; Rahmen-Befund) -> nicht gewaehlt.

## METHODENUMBAU 29.11.2026 21:50 (Nutzer: "Nicht fixen, du musst die Methode verbessern, nicht die Einzelfixes" -> "mach weiter")
Einzelfixes gestoppt (Traufkasten-Agent beendet). Symptome Traufe offen, Tuermchen-Kegel, Uhr zu klein, Laterne = zwei Methodenfehler (Audit `Doku/projekt/pipeline/tore_audit_2026-11-29.md`):
1. Kette sieht nicht: keine einheitliche Rueckprojektion je Bauteil mit Richtung fehlt/erfunden, streng. -> Agent "eine Rueckprojektion" (Richtung, gute Fotos, einzige Grundlage fuer Wahl + Merge-Sperre, Rueckkopplung audit/naechste_runde.json -> bauteil_schleife).
2. Kette baut aus falschen Quellen: Wolke/Laser/Huelle formen. -> Agent "Quelle als Feld": gestalt_quelle = Foto-Mess-ID je Element, ohne -> nicht bauen + Fotoauftrag; Wolke/Laser nur Veto, Veto formt nie um; 9 Formverstoesse umstellen.
Danach: ein Kettenlauf mit beidem; Erfolg = Kette meldet Traufe/Tuermchen/Uhr selbst und korrigiert sie in der Folgerunde ohne Handfix.

## TURMKOERPER ALS VEKTOR (30.11.2026 10:15, Nutzer: "ich dachte das machen wir seit gestern" / "Beweise, dass es diesmal besser laeuft")
Ursache des Kreisens: Seit Wochen wurden Ausgaben des ALTEN Baus (LoD2-Grundkoerper + Wandbild-Raster) repariert oder besser geprueft; der Bau selbst wurde nie ersetzt (Kette 1130b: quellen_waechter 118 rot, "Grundkoerper ohne Fotomass"). Jetzt: Baustein turm_vektor aus Foto-Massliste (Wandebenen wandlage_fotokanten, dach_punkte, linien_auto, fenster_bau) ersetzt gebaeude_aus_lod2. Abnahme VORAB festgelegt, nicht nachtraeglich lockern:
K1 gebaeude_aus_lod2 nicht mehr aufgerufen, quellen_waechter Grundkoerper 0 rot · K2 Bild 4 Seiten + schraeg neben V3/1130b, Ecken/Profile/Fensterloecher, kein Raster als Gestalt · K3 Foto-F1 je Wand + Dach gleicher Fotosatz: neu >= 1130b ueberall, Ziel >= V3 · K4 wasserdicht, 1 Koerper, >= 0,8 mm · K5 Rueckprojektion gepaart kein "verschlechtert" · K6 Ost ohne Fotomass = Fotoauftrag, nichts erfunden.
- STATUS 30.11. 14:30 Zweig turm-tuer-galerie-1130 (Teilbau teil_turmkoerper_1130/repo_tg, nicht gemergt): Tuer f04 Rezept 1-4 erledigt (tools/zylinder_oeffnung_mass.py, Zylinder-Abwicklung je Foto, Kanten ueber den Blickwinkel trianguliert; bauteile.zylinder_tuer_spaet), F1 0,251 -> 0,462 (V3 0,473, gleichauf); Galerie-Streben Rezept 1-4 erledigt (galerie_punkte.streben_je_ort, Ursache der Uneinigkeit 5/6 = Endstrebe vor dunklem Pfeiler + Nachbarhaus verdeckt; 6 Streben, Fotozaehlung 3 Protokolle Z-*), F1 0,536 -> 0,660 (V3 0,649). Blindpruefung 30.11. (generisch mit Test): Nr. 7 Schlitzfenster (zylinder_oeffnung_mass --art schlitz, 3 von 12 Orten mit Fotomehrheit), Nr. 8 Sichelfuge (rund_kappen bis Schaftende, wenn nur die Probe endete), Nr. 9 Platte neben der Galerie (linien_bauteile: Kante aus dem Vorbau heraus = Vorbau), Nr. 1/2 offene Laube + Streben folgen aus streben_je_ort; Nr. 13 Splitter am Haubenanschluss offen.
- STATUS 02.12. KET51 (Zweig worktree-agent-aaf96237f42403aea, nicht gemergt): Tuer f04 Rezept 1-4 jetzt als KETTENSTUFE (bauplan_zylinder_oeffnungen, Sektor automatisch, 12 Fotos); Fenster f03/f03_2 Gewaende als Werkstein-Vektor (Quaderlagen) statt Farbmasken-Kontur. Teilbau: BAUWEISE 62/75 (vorher 61/75); Bestand-Tor Tuer f04 RUECKSCHRITT 0,727 -> 0,625 (wie 1201e 0,629) - Portal-Gewaende im Zylinder fehlt sichtbar; f01 unveraendert. Details Doku/projekt/wolke-wandbild/oeffnungen.md (02.12.).
