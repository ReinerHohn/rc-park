#!/usr/bin/env python3
"""abweichungsfinder.py - AUTOMATISCHER ABWEICHUNGSFINDER OHNE ZONEN UND OHNE BEZUGSMODELL (30.11.2026, Nutzer: "Du sollst das automatisch erkennen,
die Methode aendern"). Wie ein kritischer Mensch, der Foto und Modell nebeneinander sieht: je Foto mit SfM-Kamera das Modell mit DERSELBEN Kamera rendern,
Abweichungen als Flecken (Blobs) finden, jeden Fleck per Modelltiefe in 3D verorten, ueber Fotos per Mehrheit buendeln, nach Schwere sortieren.
Verwandt: tools/test_abweichung_innen.py (Innenflaechen: Kameraauswahl, Himmel-Veto, seite 'Innen'), tools/bauteile.py uhr_zeiger_kapseln (Erzeuger 'zeitveraenderlich'), tools/test_abweichung_zeitveraenderlich.py, tools/test_abweichung_zerlegen.py (Teilflecken), tools/traufband_kanten.py (Kanten einzeln trianguliert); (wiederverwendet, nicht dupliziert) tools/fotokanten_tor.py (Kameraauswahl je Blickrichtungs-Sektor, Himmelsmasken-Cache, Strahl-Render, STL-Laden,
seite_von), tools/handy_masken_v2.py (SegFormer-ADE20K-Aufruf). Abgrenzung: fotokanten_tor misst in festen 3D-Zellen mit Schwelle aus dem Bezugsstand
(Handmodell V3) - hier gibt es weder Zellen/Zonen noch Bezugsmodell; die Toleranz kommt je Foto aus dem Kamerarauschen am Himmelsumriss.

Warum (Ursachen, Auftrag 30.11.): (a) Tore messen nur in vorab definierten Zonen; (b) Vergleich gegen V3 laesst gemeinsame Fehler durch; (c) kleine Teile
und Formklasse (flach/kegelig, offen/geschlossen) aendern die Kanten-F1 kaum; (d) Material-/Farbgrenzen zaehlen nicht.

Verfahren je Foto (Arbeitsbild --breite px, k1 entzerrt):
  1. Render (Embree): Treffer, Tiefe, Normale; Modellkanten = Umriss, Tiefensprung, Knick > KNICK_GRAD.
  2. Foto: Himmelsmaske (Cache audit/himmel_cache, bereinigt wie fotokanten_tor), SegFormer-Klassen (Stoerer: Baum, Mensch, Fahrzeug, Mast, Schild,
     Gemaelde ... -> zaehlen nicht), Fotokanten = Canny Grau (Otsu) ODER Canny Farbe (Lab-Chroma, Material-/Farbgrenze, Ursache d).
     Strukturkanten = gerade Fotolinien (LSD) ab MIN_LINIE_M Laenge (Bruchsteinfugen/Textur fallen weg).
  3. Abweichungen je Pixel, gerichtet und RICHTUNGSTREU (Kantenrichtung +-22,5..45 Grad), Toleranz tol_px = max(TOL_M / (m je px), KAM_FAKTOR x Kamerarauschen):
       fehlt_kante   Strukturlinie des Fotos auf dem Modell ohne Modellkante (Fenster, Band, Kante fehlt)
       zuviel_kante  Modellkante (Zusammenhang >= MIN_LINIE_M) ohne Fotokante (erfundene Form)
       zuviel_umriss Modell ragt in den Foto-HIMMEL (zu hoch/zu breit, Krempe, flach statt kegelig ...)
       fehlt_umriss  Foto zeigt Bauwerk (SegFormer: Gebaeudeklasse, kein Stoerer) am Himmel, Modell leer (Spitze/Haube/Anbau fehlt, zu niedrig)
  4. Flecken je Art (Zusammenhang nach Schliessen), 3D-Lage aus der Modelltiefe (fehlt_umriss: Tiefe des naechsten Modellpixels).
     fehlt_umriss TIEFEN-GEGENPROBE (05.12., Fleck 1204j#1): Fotowolke am Pixel > max(UMRISS_BAND_M, 25 %) vor/hinter dem naechsten Modellpixel = fremdes
     Bauwerk (Nachbarhaus davor, Stadt dahinter) -> kein Fleck; ohne Wolke bleibt er.
Ueber alle Fotos:
  5. Flecken gleicher Art mit 3D-Abstand <= BUENDEL_M -> Befund. Beleg: >= MIN_FOTOS verschiedene Fotos UND Quote (Fotos mit Fleck / Fotos, in denen die
     Stelle sichtbar und nicht verdeckt ist) >= MIN_QUOTE. fehlt_kante + zuviel_kante dicht beieinander (relativ zur KLEINEREN Ausdehnung) -> 'versetzt';
     flache fehlt_kante (Wolke: keine Tiefe, Wandgemaelde) nur bei strenger Naehe 1,5 x BUENDEL_M (Fleck 1204j#3).
     fehlt_umriss (Strahl-Voxel) zusaetzlich RAUMSCHNITT: Voxel nur, wenn Fotos mit Fleck >= CARVE_QUOTE x (Fleck + klar Himmel am Voxel, Modell nicht davor)
     - sonst kreuzen sich die Strahlen der fernen Horizont-Silhouette zufaellig zu einer Scheingruppe (1204j#1: 35 m, S 6,3).
  5b. (06.12., Befund AF1, Fleck auto12051636#2) TEILFLECKEN: ein Kantenbefund (fehlt_kante/zuviel_kante), dessen Teile zu verschiedenen Kanten/Flaechen
     gehoeren, wird zerlegt (teilflecken): Stichprobenpunkte mit Modellnormale + lokaler 3D-Richtung; Stufe 1 Kantenzuege (Nachbarn <= BUENDEL_M/2 ohne
     Knick/Ebenensprung/Richtungswechsel, Grenzen wie modellkanten), Stufe 2 Bauteil (Kantenzug mehrheitlich im geweiteten Kasten eines groesseren, Wald
     statt Graph), schwache Teile an den naechsten. Je Teil: Lage, Kasten, Kantenrichtung, Normale, Abweichung, Fotos, Schwere = Ganzes x Flaechenanteil
     (Summe exakt), teil_von/sammel; Bauteil aus elemente.json NUR als Beschriftung (bauteil/bauteil_vermerk). Umriss-Arten bleiben ganz.
  6. Schwere = Quote x Wurzel(Fleckflaeche m2) x (1 + 2 x min(1, Fleckausdehnung / Teilgroesse)); Teilgroesse = Ausdehnung der von Modellkanten
     begrenzten Modellflaeche um den Fleck (ohne Zonen: kleines Teil -> kleine Flaeche -> hoeheres Gewicht, Ursache c). ANNAHME (Gewichtung), Reihenfolge-Mass.
  7. (Runde 2, Coordinator 30.11.: "Fehlen ist kein Freispruch") ABDECKUNGSKARTE je Element aus elemente.json (Zonen wie endmodell_tor.zonen_ableiten,
     nur zum Zaehlen): messende Fotos, Messflaeche, Kantenpunkte, Befunde; < MIN_FOTOS messende Fotos oder keine Modellflaeche -> Eintrag
     art 'ungeprueft' (UNGEPRUEFT ROT) am Ende der Befundliste. Kleine Teile: Mindestfleck relativ zur Teilgroesse (REL_FLECK), Schwere + TEIL_GEWICHT x
     Fleck/Teil. Duenn gesehene Stellen (<= MIN_FOTOS messende Fotos): 2 Fotos bei Quote 1 genuegen (duenn=true, Schwere halbiert).
     Stoerer-Daempfung: Oberleitungen (kabel_maske), Wolken-Gegenprobe flach (Modell- minus Wolkentiefe relativ zum Fotomedian < FLACH_M) -> fehlt_kante x FLACH_DAEMPFUNG.
  8. (05.12.2026, nur mit --flaeche) FLAECHENPRUEFUNG flaeche_normale ohne Kanten (Mulde, Beule, Vertiefung, Oeffnung zu): je Foto q = log(Helligkeit /
     Median gleicher Modellflaeche + gleicher Normale); je 0,4-m-Zelle Streuung von q ueber die Fotos. Farbe = gleiches q in jedem Licht, andere Form = q
     wechselt mit Sonne/Parallaxe/Durchblick. Schwelle FL_K x Median-Streuung des Laufs. Synthetisch belegt (tools/test_abweichung_flaeche.py: weiche Mulde
     gefunden, Farbscheibe nicht). Echt (Schwabentor 05.12., 30 Befunde, 6 gesichtet): 2 echt = Torbogen-Durchfahrt im STL auf Sued- UND Nordseite durch
     11-cm-Schale geschlossen (Strahltest), Foto offen (Strassenbahn/Passanten dahinter) - kein Kanten-/Umrissbefund in 3 m; 3 Schein (Putz/Stein-Grenze
     + Registrierfehler, Aeste/Schild); 1 unklar (Bogenrand hinter Strassenbahn). Darum Standard AUS.
  (06.12., Flecken auto12051636#5/#3) Nicht-Formfehler mit Beleg aus Fotos/SfM (Schwere 0, schwere_roh, bleiben in der Liste):
     fremd_umriss    fehlt_umriss, dessen Fleck-Voxel (Rueckprojektion in die Fleckmasken) aus >= MIN_FOTOS GETRENNTEN Kameras (>= GETRENNT_GRAD) mehrheitlich
                     > FREMD_RAND_M ausserhalb der konvexen Grundriss-Huelle des Modells liegen (direkt angebautes Nachbarhaus); ohne Triangulation, aber mehrheitlich
                     aussen -> Kennung fremd='fremd_unbelegt', Schwere bleibt. GRENZE: ein fehlender Anbau > FREMD_RAND_M ausserhalb des Modells faellt ebenfalls hierunter.
     farbkante_flach fehlt_kante, deren Linienpunkte im Kanten-Tiefen-Sweep entlang des Sehstrahls (+-FARB_SWEEP_M) in anderen Fotos nur bei |Tiefe| <= FLACH_M
                     die Fleckmaske treffen (Parallaxe 0 gegen die Modellflaeche; nur Fotos zaehlen, die Ebene und Versatz trennen) - >= FARB_ANTEIL der
                     verorteten Punkte, >= MIN_FOTOS Fotos (Wandgemaelde, Farbgrenze). Seit 07.12. Tiefengipfel ueber die Partner (Zufallstreffer von
                     Aesten/Draehten bleiben unverortet statt Relief, Relief erst ab KT_K x Tiefenunschaerfe); Malerei direkt neben einer Modellkante
                     wird 'versetzt' (tools/test_abweichung_farbprobe.py). GRENZE: Malerei hinter vielen Stoerkanten bleibt unbelegt (MIN_QUOTE aller Punkte).
     bildfest        fehlt_kante, deren Fleckpixel in >= MIN_FOTOS Bildern DERSELBEN Videoquelle (Name <clip>__vf_NNN) an derselben Pixelstelle liegen, waehrend
                     der Weltpunkt des Flecks zwischen den Bildern > 2 x Toleranz wandert (Untertitel, Logo, Zeitstempel; Fleck auto12051636#9). Wolke nur Gegenprobe: widerspricht sie (|wolke_m| >= FLACH_M), bleibt fehlt_kante (farbkante 'strittig').
     kamerarest_umriss zuviel_umriss an einem kleinen hohen Teil (07.12. AF3, Fleck main1206d#1 Knauf), dessen Modellteil sich je registriertem Foto um
                     <= UMRISS_SUCH_M in die Foto-Silhouette schieben laesst (Kamerarest) und die Versatzrichtungen streuen (< UMRISS_RICHTUNG); bleibt
                     zuviel_umriss, wenn in der Mehrheit (> UMRISS_MEHRHEIT) der registrierten Fotos Form uebersteht oder alle gleich versetzt sind
                     (umriss_probe; tools/test_abweichung_kamerarest.py). Himmelsbereinigung haengt seit 07.12. kleine Bloecke ueber duennen Stielen
                     (<= HIMMEL_BRUECKE) wieder an (Knauf auf Nadel war Himmel). Malerei-Probe seit 07.12. mit richtungstreuem Beleg in ALLEN Fotokanten
                     der Partner (kt) und ohne 'einmalige' Stoerpunkte im Nenner (test_abweichung_farbprobe T8-T11).
  (06.12., Fleck auto12051636#2 Sued-Uhr) ZEITVERAENDERLICHE TEILE: Stellung aus EINEM Foto (Zeiger, Fahne, Markise, Fensterladen) - jedes andere Foto zeigt
     die Stellung seiner Aufnahmezeit, kein Formfehler. Der Bau-Baustein deklariert sie mit Beleg in elemente.json 'zeitveraenderlich.teile' (Kapseln a, b, r;
     Uhr: tools/bauteile.uhr_zeiger_kapseln); Modellpixel <= r + TOL_M davon zaehlen wie Stoerer. Nie still: abweichungen.json 'zeitveraenderlich' (Element,
     Teile, Fotos, maskierte Pixel). Beleg Fleck 2: Fotokanten im Innenfeld liegen in 33 Fotos zu 22 % (Median) auf den Modellzeigern = Zufall (4 x 20/360).
     Versucht und verworfen: Erkennung OHNE Deklaration ueber Stabilitaet der Fotokanten (Kantenwahrscheinlichkeit je Wandzelle ueber Fotos, S/D) - am Schwabentor
     trennt S/D Zeiger (1,03) nicht von Ziffern (1,04) und erfundenen Kaesten (1,07): Canny-Rauschen + Registrierfehler ueberdecken die Bewegung.
  (06.12., Befund BL15 Durchfahrt-Decke: Gewoelbe im Modell, flache Balkendecke im Foto - Finder meldete innen nur S <= 0,64 mit Aussenseiten-Namen)
     INNENFLAECHEN: (a) Kameraauswahl: Fotos, die am Kasten-Test scheitern (Kamera im/vor dem Durchgang), kommen per Render-Probe dazu, wenn sie eine
     Abdeckungsluecke zeigen (kameras_mit_modell/nahsicht: >= ABDECK_ANTEIL des Bilds auf Modellflaeche, die < MIN_FOTOS kasten-zugelassene Kameras sehen,
     Ausdehnung >= MIN_SICHT_M; Ausgabe kameras_nahsicht). (b) Himmel-Veto (himmel_veto): Cache-Himmel auf SegFormer-Bauwerk fern vom SegFormer-Himmel zaehlt
     nicht (weisser Putz/besonnte Fassade als Himmel liess Kamera-Tor 2 die Durchfahrtfotos verwerfen); rest_je_foto.himmel_veto_px. (c) innen_probe:
     Befund ueberdeckt + beidseitig umschlossen -> seite 'Innen' (seite_aussen, innen_probe). GRENZE (ehrlich): eine glatte Flaeche ohne Kanten in Foto UND
     Modell (weisser Putz gegen glattes Gewoelbe) bleibt fuer den Kantenvergleich unsichtbar - Befund nur, wo Fotolinien (Ecke Wand/Decke, Balken) liegen.
  (06.12., Befund BL15, Fortsetzung) KANTENTIEFE (kantentiefe(), Art 'kantentiefe'): GLATTER Formfehler - Modellflaeche ohne Modellkante, Fotokanten dort
     in anderer Tiefe (Gewoelbe gegen flache Balkendecke mit kurzen dunklen LSD-Stuecken 17-57 px unter MIN_LINIE_M). Fotokanten (LSD ab KT_MIN_PX, auch kurz)
     auf glatter Modellflaeche je Foto per Tiefen-Sweep entlang des Sehstrahls (+-KT_SWEEP_M) in den Fotos verorten, die die Stelle sehen und trennen
     (Parallaxe >= 2 x Toleranz fuer KT_MIN_M, Kante nicht parallel zur Epipolaren); Gipfel eindeutig, >= MIN_FOTOS Fotos. Abweichend: |Tiefe| >=
     max(KT_MIN_M, KT_K x Unschaerfe je Punkt). Buendel am triangulierten Ort (Konsens >= MIN_FOTOS Fotos), gleiches Vorzeichen, Mehrheit aller verorteten
     Punkte unter derselben Modellflaeche (Wiederholmuster). Ort = Modellflaeche, tiefe_m > 0 = Fotokanten hinter dem Modell. Zaehler 'kantentiefe'.
     Synthetisch belegt: tools/test_abweichung_kantentiefe.py. --ohne_kantentiefe = altes Messgeraet.
  (10.12., Planschritt M1, Wandbrunnen vor der Suedwand ohne Fleck) FEHLT_KOERPER (kantentiefe(modus='vorn'), Art 'fehlt_koerper'): Koerper VOR einer
     Modellflaeche (Brunnen, Sockel, Pfeiler am Fuss) - fehlt_umriss misst nur vor Foto-Himmel, Kanten-Arten erklaeren ihn mit Reliefkanten. Zweiter
     Sweep mit eigenen Quellen (gleichmaessig ueber den Modellraum, Rand nur an tiefenmehrdeutigen Kanten), nur tiefe_m < 0, getrennt an der Gruppentiefe,
     Anteil als Freiraum-Probe. Synthetisch belegt: tools/test_abweichung_fuss_koerper.py. STANDARD AUS (--koerper_vorn schaltet ein): Genauigkeit am echten Lauf noch nicht belegt (Doku finder_fuss_koerper_1210.md).
  (06.12., Auftrag AF2, Methoden-Review 05.12. Abschnitt 1 Pkt 4) BOEGEN UND UMRISS INNERHALB DES BAUWERKS (--ohne_bogen_umriss = altes Messgeraet):
     fehlt_bogen   gekruemmte Fotokante (bogenlinien: LSD-Stuecke nach Glaettung BOGEN_SIGMA_PX zu Zuegen verkettet, Knick <= BOGEN_KNICK_GRAD, Drehung
                   >= BOGEN_WINKEL_GRAD, glatt auf einem Kreis, Ausdehnung >= BOGEN_MIN_M) auf dem Modell ohne richtungsgleiche Modellkante in Toleranz
                   (Rundbogen gegen Rechteck, unrunder/abgeflachter Ring). fehlt_kante-Pixel auf einem Bogen wandern hierher (ein Beleg je Bogen).
     umriss_innen  Verdeckungsumriss (vordere Seite eines Tiefensprungs, Modellumriss nicht gegen Himmel: Rundturm vor Wand, Dachende vor Turmwand)
                   ohne Fotokante in Toleranz (bisher zuviel_kante, wandert hierher) ODER mit begleitender Fotokante ausserhalb der Toleranz im
                   Querprofil (umriss_innen_karte: Abstands-Histogramm je Stueck; Bruchsteinfugen streuen, ein echter Umriss ist ein Gipfel).
     Synthetisch belegt (Bruchstein-Textur): tools/test_abweichung_bogen_umriss.py.
(09.12.2026, Planschritt S3) ZUORDNUNG AUS DEM ELEMENT-ID-RENDER statt aus der Lage: der Generator schreibt seine Bauschritte (<stl>.schritte.npz,
  tools/element_ids.py); je STL-Dreieck = Element des Schritts, der die Flaeche erzeugt hat (gleiche Fassade bevorzugt). Fleckpixel (3D-Punkte auf dem
  getroffenen Dreieck) -> Element per Mehrheit (bauteil, bauteil_id, bauteil_anteil, bauteile; alte Kasten-Beschriftung als bauteil_lage), Seite aus der
  Normalen der getroffenen Dreiecke (seite_normale; Lage-Seite als seite_lage). Innen nur, wenn zusaetzlich tief im Grundriss (INNEN_TIEFE_REL; Galerie
  vor der Fassade war 'Innen'). klasse je Befund: modell / fremdobjekt / malerei / ungeprueft (bild_klasse, nur Kennzeichnung, Schwere unveraendert).
  Ohne Bauschritte-Datei: element_ids.grund + alte Kasten-Beschriftung (tools/test_abweichung_zuordnung.py).
Ausgabe (--aus): abweichungen.json (Befunde nach Schwere: art, seite, 3D-Lage/Kasten, Fotos, Quote, Abweichung m, Teilgroesse, Bild), bilder/bNNN.jpg
  (je Befund bis 2 Fotos: Foto-Ausschnitt | Modell-Ausschnitt | Differenz), uebersicht_<seite>.jpg (nummerierte Befunde im Foto je Seite), uebersicht.jpg.
  (05.12. abends, Konvergenz-Rauschen) rest_je_foto: STETIGER Restwert je gewaehltem Foto ohne MIN_QUOTE/MIN_FLECK (Kanten-Chamfer beidseitig +
  Silhouetten-XOR/Umrisslaenge, je Pixel auf KAPPE_M gekappt; auch fuer vom Kamera-Tor verworfene Fotos; nicht messbar = rest_m None + Grund) mit
  kam_hash (SfM-Kamera); finder_version (Quelltext-Hash = Messgeraet) und stl_sha1. Abnehmer: tools/abweichung_bilanz.py (gepaart, fester Fotosatz),
  Nullkontrolle tools/abweichung_rauschen.py (Rauschband tools/abweichung_rauschen.json).
Aufruf (venv-seg: embreex + torch/transformers; > 5 min -> tools/job_start.sh mit JOB_GPU_MB=1800 JOB_RAM_MB=6000):
  /media/oem/scan/venv-seg/bin/python -I tools/abweichungsfinder.py <haupt>/modelle/<obj>/objekt.json --stl S.stl --name kette --aus DIR
      [--kameras 64] [--breite 1280] [--seg_dir DIR] [--bilder 40] [--kam_teil a|b]
Grenzen (ehrlich): Flecken am Modellinneren an geraden Fotolinien und (seit 06.12. AF2) an Kreisboegen; freie Kurven ohne Kreisform (Korbbogen
  stark elliptisch, Schweifung) nur stueckweise; Wandgemaelde/Schatten koennen als
  fehlt_kante erscheinen (SegFormer 'painting' maskiert nur Teile; seit 06.12. Malerei-Probe farbkante_flach, wo >= 3 Fotos die Ebene trennen);
  Nachbarhaeuser am Umriss werden ueber Wolken-Tiefe + Raumschnitt getrennt, ein DIREKT ANGEBAUTES Nachbarhaus seit 06.12. ueber die Fremdgebaeude-Probe
  (fremd_umriss) - Preis: ein fehlender eigener Anbau > FREMD_RAND_M ausserhalb des Modellgrundrisses wird ebenso fremd_umriss (Schwere 0, bleibt in der Liste).
rc 0 = gelaufen (Befundliste ist Hinweis, kein Tor), 2 = kein Urteil (keine Kameras), 1 = Absturz.
"""
import sys, os, re, json, glob, math, time, argparse, subprocess
import numpy as np, cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fotokanten_tor as FK

# ---- Modulkonstanten (Register tools/schwellen_register.json)
BREITE = 1280          # A Arbeitsbild laengste Seite px (Rechenraster)
TOL_M = 0.2            # B Kantentoleranz in Metern (Untergrenze; je Foto mind. KAM_FAKTOR x Kamerarauschen am Himmelsumriss)
KAM_FAKTOR = 2.0       # B Vielfaches des gemessenen Kamerarauschens (px)
MIN_LINIE_M = 0.6      # B Mindestlaenge Strukturlinie/Modellkante in Metern (kuerzer = Textur/Fuge)
KNICK_GRAD = 30.0      # B Knickwinkel fuer Modellkanten (wie fotokanten_tor)
WEICH_GRAD = 8.0       # B weicher Knick (Facette einer Rundung): deckt Fotolinien ab, zaehlt nie als 'zu viel'
STUFE_MIN_M = 0.03     # B modellierte Kleinstufe (Sprung > STUFE_MIN_M bis TOL_M zwischen parallelen Flaechen): weiche Kante wie WEICH_GRAD (18.12., Ortsteine)
SCHALTER_KLEINSTUFE = "RCPARK_FINDER_KLEINSTUFE"   # 18.12. Sammelblock messgeraete-sammel-1218: Standard AUS (18.12. Entscheidung: macht fehlende Vorspruenge 59 % unempfindlicher, Restwert-Dosis Vorsprung weg 2,036 -> 0,836); "1" = Kleinstufe an (Phantomfilter der Arbeitsliste)


def kleinstufe_an():
    return os.environ.get(SCHALTER_KLEINSTUFE, "0") not in ("", "0")
BUENDEL_M = 0.8        # B 3D-Abstand, bis zu dem Flecken verschiedener Fotos derselbe Befund sind
MIN_FOTOS = 3          # A Nutzerregel: Formfamilie/Befund aus >= 3 Fotos
MIN_QUOTE = 0.3        # B Anteil der sehenden Fotos mit Fleck (Mehrheit gegen Einzelstoerer)
MIN_FLECK_M2 = 0.04    # B kleinste Fleckflaeche je Foto in m2 (0,2 x 0,2 m)
UMRISS_BAND_M = 4.0    # B Suchband fuer fehlt_umriss um den Modellumriss in Metern
KAM_MAX_M = 0.5        # B Kamera-Tor: Median-Abstand Modellkante->Fotokante bzw. Umriss->Himmelsrand ueber dem Foto in m (darueber Foto verworfen)
KAM_FREMD_MAX = 0.12   # B Kamera-Tor 2: hoechstens 12 % der Modellpixel auf Himmel/Boden (sonst Kamera falsch registriert)
MIN_BILDANTEIL = 0.08 # B Modellkasten muss mind. diesen Anteil des Fotos fuellen (Kameraauswahl)
MIN_SICHT_M = 2.0      # B Kameraauswahl Nah-/Innenansicht (06.12., Durchfahrt): Kasten-Test verfehlt, aber Render zeigt Modell >= MIN_BILDANTEIL des Bilds UND sichtbare Modellausdehnung >= so viele Meter (Stein-Nahfoto < 1 m)
ABDECK_ANTEIL = 0.04   # B ... und >= dieser Anteil des Bilds zeigt Modellflaeche, die < MIN_FOTOS kasten-zugelassene Kameras sehen (Abdeckungsluecke; main1206a: 0,02 -> 71, 0,04 -> 60, 0,08 -> 29 Fotos, Durchfahrt 10/10/5)
SEH_PX = 2             # A eine Kamera 'sieht' ein Voxel (BUENDEL_M) ab so vielen Pixeln bei WAHL_PX (~128 px im 1280er Arbeitsbild)
WAHL_PX = 160          # A Render-Raster der Kameraauswahl (laengste Bildseite px; nur Bildanteil/Ausdehnung, Rechenzeit ~5 ms je Kamera)
HIMMEL_VETO_RAND = 0.02  # B Himmel-Veto: Cache-Himmel zaehlt nicht, wo SegFormer Bauwerk sieht und weiter als so viel (Anteil der Bildgroesse) von SegFormer-Himmel entfernt ist
HIMMEL_BRUECKE = 0.02  # B Himmelsbereinigung (07.12. AF3): abgeloester Block (Knauf ueber Nadel) gehoert zum Bauwerk, wenn er ueber Roh-Nicht-Himmel hoechstens so weit (Anteil der Bildgroesse, 26 px bei 1280) vom Bodenblock entfernt ist
INNEN_TIEFE_REL = 0.35 # B Innen nur >= so tief waagrecht in der Grundriss-Huelle, relativ zum Inkreisradius der Huelle (Schwabentor 09.12.: Nord-Galerie
                       #   0,9-1,4 m von ~6,5 m = 0,14-0,22; Durchfahrt-Mitte ~0,9; Testturm 8 m Durchfahrt-Decke 1,8-2,6 von 4 m = 0,44-0,65)
INNEN_VOR_M = 0.3     # B Innen-Probe: Fleckpunkt so weit zur Kamera hin versetzt (freier Raum vor der Flaeche); Treffer naeher als das zaehlen nicht
VERD = None            # Fremdverdecker (wolke_verdeckung.Verdecker), in main gesetzt
NACHBAR_BAND_M = 1.0   # B Nachbargebaeude (LoD2) mindestens so weit VOR der Modellflaeche = Modellpixel verdeckt (LoD2-Kante 0,3-0,5 m neben der Fotokante, x 2)
NACHBAR_RAND_M = 0.5   # B Saum um die Nachbar-Verdeckung, an der Modellflaeche gemessen (LoD2-Lage +-0,5 m): Kanten am Saum sind Nachbar oder unsicher
NACHBAR = None         # Nachbar-Verdecker (dict mesh/ray/quelle/gebaeude), in main gesetzt; NACHBAR_PX[nr] = verdeckte Modellpixel je Foto
NACHBAR_PX = {}; NACHBAR_HIMMEL_PX = {}; NACHBAR_UNTER_DACH = set()   # Pixel, die LoD2 verdeckt nennt, das Foto aber als Himmel zeigt (verworfen, gezaehlt)
TEILE_MAX = 400        # A hoechstens so viele Flecken je Foto und Art (Rechenzeit)
ZERL_MAX_PUNKTE = 4000 # A teilflecken(): hoechstens so viele Stichprobenpunkte je Befund im Nachbarschaftsgraphen (Rechenzeit; Zufallsauswahl fest)
ZERL_KASTEN_ANTEIL = 0.5 # B teilflecken() Stufe 2: Kantenzug liegt mehrheitlich (> Haelfte seiner Punkte) im geweiteten Kasten eines anderen = dasselbe Bauteil
# Runde 2 (Coordinator 30.11.: ganze Bauteile mit 0 Befunden - stimmen sie oder misst der Finder dort nicht?)
NACHBAR_M = BUENDEL_M  # B (08.12.) Umkreis fuer die Teilgroesse der Schwere fehlender Kanten (teil_nachbar): gleiche 3D-Naehe wie das Buendeln
ARTEN_NACHBAR = ("fehlt_kante", "fehlt_bogen")  # A fehlende Linien (Verbindung/Anbau) - Umriss/zu-viel-Arten behalten die eigene Teilgroesse
REL_FLECK = 0.2        # B kleines Teil: Mindestfleck = min(MIN_FLECK_M2, (REL_FLECK x Teilgroesse)^2) - Spitze/Drehkoerper fallen nicht durch das Absolutmass
TEIL_GEWICHT = 1.0     # B Schwere-Zusatz in m: + TEIL_GEWICHT x min(1, Wurzel(Fleck) / Teilgroesse) (greift auch bei absolut kleinem Fleck)
MIN_FOTOS_DUENN = 2    # B duenn gesehene Stelle (hoechstens MIN_FOTOS messende Fotos, Durchgang/Innenraum): Beleg aus 2 Fotos bei Quote 1, Schwere halbiert
FLACH_M = 0.15         # B Wolken-GEGENPROBE: |Modelltiefe - Wolkentiefe| darunter = flach (Malerei/Material, keine Form)
FLACH_DAEMPFUNG = 0.5  # B Schwere-Faktor fuer flache fehlt_kante (Wandgemaelde, Farbgrenze)
# 11.12.2026 WER178 (Nord-Torbogen-Fix: fehlt_kante Nord z 25,6 Eckquader, wolke_m -0,14 -> -0,15 bei unveraenderter Stelle, Schwere 1,34 -> 2,68):
# FLACH_M war eine harte Kante, 1 cm Messrauschen der Wolken-Gegenprobe kippte die Daempfung. Jetzt WEICHES BAND der Halbbreite
# w = max(FLACH_BAND_M, Standardfehler des Medians der wolke_m je Foto): Faktor linear von FLACH_DAEMPFUNG (|wm| <= FLACH_M - w) bis 1 (|wm| >= FLACH_M + w);
# farbkante_flach ebenso (Schwere-Anteil 0 -> 1 ueber dasselbe Band statt Sprung 0 / voll). Test tools/test_abweichung_flach_band.py.
FLACH_BAND_M = 0.02    # B Messrauschen wolke_m: |Aenderung| derselben Stelle zwischen gepaarten Laeufen (lokal unveraendert), 90 Paare 11.12.: Median 0,01, p90 0,02, max 0,03
KABEL_HIMMEL = 0.5     # B LSD-Linie mit >= diesem Anteil im Himmelsinneren und nicht steil = Leitung; Verlaengerung ueber das Bauwerk wird Stoerer
KABEL_SEG_RAND = 0.012 # B SegFormer-'sky' fuer die Kabelsuche erst ab diesem Abstand (Anteil der Bildgroesse, 15 px bei 1280) vom Nicht-Himmel (weicher Rand)
KABEL_STUECK = 0.01    # B Fortsetzung: kleinste Linienlaenge (Anteil der Bildgroesse) eines Kabelstuecks vor dem Bauwerk
KABEL_WINKEL = 6.0     # B Fortsetzung: hoechstens so viele Grad gegen das Ankerstueck
KABEL_DURCHHANG = 0.05 # B Fortsetzung: Querabstand zur Ankergeraden <= 3 px + Anteil x Abstand vom Ankerende (Durchhang der Leitung)
KABEL_SPRUNG = 0.5     # B Fortsetzung: groesste Luecke zum Ankerstueck (Anteil der Bildgroesse)
KABEL_TAL = 12.0       # B Fortsetzung: Talprofil - Grauwert der Seiten (+-4 px) mind. so viel heller als die Linie (Stufenkante = Bauwerk faellt weg)
ABD_SCHRITT = 4        # A Abtastung der Abdeckungskarte je 4 px (Rechenzeit)
CARVE_QUOTE = 0.75     # B Raumschnitt fehlt_umriss: Voxel belegt, wenn Fotos mit Fleck >= Anteil x (Fotos mit Fleck + Fotos mit Himmel am Voxel); ANNAHME bis 1/4 Maskenrauschen
FREMD_RAND_M = 1.5     # B fehlt_umriss FREMDGEBAEUDE: triangulierte Voxel weiter als so viel ausserhalb des Modellgrundrisses (konvexe Huelle) = nicht Objekt; Vorbau/Erker bis hierher bleibt Objekt
FREMD_ANTEIL = 0.5     # B Mehrheit der triangulierten Voxel ausserhalb -> fremd_umriss (belegt); ohne Triangulation Mehrheit aller Voxel -> Kennung fremd_unbelegt
GETRENNT_GRAD = 20.0   # B zwei Kameras sind 'getrennt', wenn ihre Strahlen zum Voxel mind. so viel Grad einschliessen (Voxel 0,4 m -> Tiefenunschaerfe ~1,2 m < FREMD_RAND_M)
FARB_SWEEP_M = 1.0     # B MALEREI-Probe: Kanten-Tiefen-Sweep entlang des Sehstrahls +- so viel Meter (groesste gepruefte Ausladung/Laibung), Schritt FLACH_M / 2
FARB_ANTEIL = 0.8      # B fehlt_kante ist farbkante_flach, wenn >= dieser Anteil der eindeutig verorteten Linienpunkte auf der Modellflaeche liegt (|Tiefe| <= FLACH_M)
BILDFEST_ANTEIL = 0.5  # B BILDFEST: Fleckpixel eines Videobilds liegen zu >= diesem Anteil an derselben Pixelstelle auf der Fleckmaske eines anderen Bilds derselben Quelle; ebenso Mehrheit der Gruppenfotos
UMRISS_MEHRHEIT = 0.5  # B zuviel_umriss mit Versatz-Stimmen (Teil im Foto woanders, >= MIN_FOTOS Fotos) bleibt nur, wenn das Modell in MEHR als diesem Anteil der registrierten Fotos ueber die Silhouette ragt (sonst Kamerarest)
UMRISS_RICHTUNG = 0.5  # B Versatz ueber die Fotos gleich gerichtet (Laenge des mittleren Einheitsvektors; zufaellige Richtungen bei n Fotos ~ 1/Wurzel(n), 10 Fotos 0,32) = Formfehler (Teil falsch gesetzt), sonst Kamerarest
UMRISS_SUCH_M = 1.0    # B Ortsregistrierung des Teils je Foto: Verschiebung bis so viele Meter (af-spitze: Kamerarest an der Spitze +-0,3-0,7 m)
UMRISS_MIN_PX = 6      # A ein Foto stimmt 'zu'/'gegen' ab so vielen Pixeln im Fenster (wie die Mindestgroesse eines Flecks in flecken())
ABD_MIN_M2 = 0.05      # B Messflaeche je Foto und Element, ab der das Foto das Element 'misst'
KAPPE_M = UMRISS_BAND_M  # B Kappe des stetigen Restwerts je Pixel (m) = Suchband des Finders; hoeher als die Fleck-Kappe 3 x tol (Methoden-Review 05.12. Punkt 2b)
# FLAECHENPRUEFUNG (05.12.2026, Coordinator: Abweichung ohne scharfe Fotokante - Mulde, Beule, Vertiefung): Helligkeitsverlauf je Modellflaeche gegen das Foto
FL_VOX = 0.4           # B Zellgroesse (m) der Flaechenpruefung (Stelle ueber Fotos)
FL_MIN_PX = 150        # B kleinste Bezugsgruppe (Pixel gleicher Modellflaeche + gleicher Normale) fuer den Bezugswert eines Fotos
FL_K = 4.0             # B Streuung einer Zelle ueber Fotos muss > FL_K x Median-Streuung aller Zellen sein (Rauschband aus den Daten des Laufs)
FL_STREU_MIN = 0.08    # B ... und mindestens 0,08 in log-Helligkeit (8 %): darunter Belichtung/JPEG
FL_MIN_ZELLEN = 2      # B zusammenhaengende Zellen je Befund (eine Einzelzelle = Rauschen)
FLAECHE = False        # in main aus --flaeche (Standard AUS, s. Kopf: Trefferguete am echten Bauwerk gering)
# KANTENTIEFE (06.12.2026, Befund BL15: glatte Modellflaeche, Fotokanten in anderer Tiefe - Kantenvergleich im Bild blind): Tiefen-Sweep je Fotokante
KANTENTIEFE = True     # in main (--ohne_kantentiefe schaltet aus; Vergleich mit dem alten Messgeraet)
KT_MIN_PX = 8          # A kuerzestes LSD-Segment (px im Arbeitsbild), das als Fotokante zaehlt (kurz erlaubt; Konsens ueber Fotos ersetzt die Mindestlaenge)
KT_PUNKTE = 400        # A hoechstens so viele Kantenpunkte je Foto (Rechenzeit; Auswahl mit Seed aus dem Fotonamen)
KT_SWEEP_M = 3.0       # B Sweep entlang des Sehstrahls +- so viele Meter um die Modellflaeche (groesste gesuchte Tiefenabweichung)
KT_SCHRITT_M = 0.1     # B Sweep-Schritt (m)
KT_TOL_PX = 2.0        # B Treffer-Toleranz im Partnerfoto (px), mind. das gemessene Kamerarauschen des Partners
KT_RAND_PX = 4         # A Abstand der Kantenpunkte zu Modellkanten (px + Toleranz): dort ist die Modelltiefe mehrdeutig, und die Kanten-Arten messen schon
KT_EINDEUTIG = 0.8     # B Nebengipfel (ausserhalb +- KT_MIN_M) hoechstens so viel x Hauptgipfel (wie kanten_tiefe_sweep 'second <= 0.8 best')
KT_HIT = 0.5           # B Hauptgipfel: Anteil der sehenden Partnerfotos mit Treffer
KT_MIN_M = 0.3         # B kleinste gemeldete Tiefenabweichung (m) = 1,5 x TOL_M; je Punkt zusaetzlich KT_K x geometrische Tiefenunschaerfe
KT_EPI_GRAD = 30.0     # B Partner zaehlt nur, wenn die Kante im Partnerbild >= so viele Grad gegen die Epipolarrichtung steht (parallel = Treffer bei jeder Tiefe)
KT_K = 3.0             # A Vielfaches der Tiefenunschaerfe je Punkt (Toleranz px / Parallaxe px je m im trennenden Partner), 3-Sigma
KT_ANTEIL = 0.5        # B Gruppe: Punkte mit Gruppentiefe >= Anteil ALLER verorteten Punkte unter ihrer Modellflaeche (Mehrheit gegen Fehlzuordnung/Wiederholmuster)
KT_VORZEICHEN = 0.75   # B Gruppe: so viel der abweichenden Punkte mit gleichem Vorzeichen (konsistente Richtung, nicht Streuung um die Flaeche)
KT_MIN_PUNKTE = 2      # B ein Ausgangsfoto belegt eine Gruppe erst mit >= 2 abweichenden Kantenpunkten (Einzelpunkt = Zufallstreffer; echt 06.12.: Scheingruppen mit 1 Punkt je Foto an Strassenbahn/Untertitel/Quaderfugen)
BOGEN_UMRISS = True    # in main (--ohne_bogen_umriss schaltet aus; Vergleich mit dem alten Messgeraet)
BOGEN_SEG_PX = 5       # A kuerzestes LSD-Stueck (px), das in einen Bogenzug eingeht
BOGEN_LUECKE_PX = 4.0  # B Luecke Ende-an-Ende zweier Stuecke eines Zugs (px; zusaetzlich bis 30 % der kuerzeren Stuecklaenge - Fuge kreuzt den Bogen)
BOGEN_KNICK_GRAD = 35.0  # B groesster Knick am Stoss zweier Stuecke (LSD teilt Boegen in Stuecke von <= ~22,5 Grad; Steinpolygon knickt ~60 Grad)
BOGEN_WINKEL_GRAD = 30.0  # B Gesamtdrehung eines Bogenzugs (sonst Gerade = Sache von linien())
BOGEN_RES_PX = 1.0     # B mittlere geometrische Abweichung des Zugs vom angepassten Kreis (px), mindestens 3 % des Radius (Ellipse in Perspektive)
UI_SUCH_M = 1.0        # B umriss_innen: Profil quer zur Modellkante +- so viele Meter (mindestens 3 x Toleranz), groesste gesuchte Umrissabweichung
UI_GIPFEL = 0.4        # B umriss_innen: Gipfel des Abstands-Histogramms (3 px breit) >= Anteil der Umrisspixel des Stuecks (Fotokante begleitet die Strecke)
UI_KONTRAST = 3.0      # B ... und >= so viel x Median des Histogramms (Fugen/Textur streuen gleichmaessig ueber alle Abstaende)
UI_STUECK_ANTEIL = 0.25   # AF2: Anteil eines Umrissstuecks mit versetzter Fotokante im Profil, ab dem das ganze Stueck versetzt (statt zuviel_kante) heisst
BOGEN_SIGMA_PX = 1.8   # B Glaettung vor dem LSD der Bogensuche (px): duenne Fugen (1-2 px) verblassen, Flaechengrenzen (Laibung, Ring, Schatten) bleiben
BOGEN_MIN_M = 1.0      # B kleinste Ausdehnung (Kastendiagonale, m) eines Bogenzugs: kuerzere Rundungen = Steinumriss/Textur
KOERPER_VORN = False   # in main (--koerper_vorn schaltet ein; Standard aus, bis die Genauigkeit am echten Lauf belegt ist; M1 10.12.: fehlender Koerper vor einer Modellflaeche, Art 'fehlt_koerper')
KV_PUNKTE = 1200       # A Quellpunkte je Foto fuer den Koerper-vor-Flaeche-Sweep (Rechenzeit; echt 10.12.: kantentiefe-Sweep 9 s bei 400, 38 s bei 1600 je Foto)
KV_ZELLE_M = 1.0       # B Zellgroesse (m) der gleichmaessigen Quellwahl kv_auswahl (Stelle von Koerpergroesse: Brunnenstock 0,5 m, Sockel, Bank)
KV_MIN_PUNKTE = int(math.ceil(KT_MIN_PUNKTE * KV_PUNKTE / KT_PUNKTE))   # B Beleg-Foto im Koerper-Sweep: gleiche Punktdichte wie KT_MIN_PUNKTE bei KT_PUNKTE (= 6; Fugenraster-Zufall K1b: 2-3 Punkte je Foto)
KV_FREI_M = 0.2        # B Feinvoxel (m) der Freiraum-Probe = 2 x Sweep-Schritt KT_SCHRITT_M (Lage einer verorteten Fotokante)
KV_SICHT = 0.5         # B Sichtprobe fehlt_koerper: ein Foto ZEIGT die Stelle, wenn >= so viel der frei gesehenen Kantenpunkte eine richtungsgleiche Fotokante haben (Mehrheit); Gruppe braucht sicht_anteil >= KV_SICHT der sehenden Fotos; Stoerer, wenn in >= KV_SICHT der Fotos >= KV_SICHT der Punkte auf Stoerer fallen
KV_SICHT_N = 200       # A hoechstens so viele Kantenpunkte je Gruppe in der Sichtprobe (Rechenzeit, Stichprobe mit festem Seed)
KV_PROBE = {}          # Zaehler des Koerper-vor-Flaeche-Sweeps (Ausgabe 'koerper_vorn' in abweichungen.json, nie still)
# ORTSPROBE (S04 10.12.2026, Brunnen Sued: 105 taugliche Kameras, Finder nutzte 20 - fester Ganz-Modell-Fotosatz + Klasse nur 'gut' + Kasten-Test des
# ganzen Modells): der Koerper-Sweep urteilt je ORT mit Kameras aus ALLEN zugelassenen (SfM gut + kanten_gut) nach Sicht auf den Ort; der feste Fotosatz
# bleibt nur fuer die Flecken-Konvergenz (Kandidatenorte = Gruppen des ersten Sweeps). Test tools/test_finder_ortsprobe.py.
ORTSPROBE = True       # in main (--ohne_ortsprobe schaltet aus; wirkt nur mit --koerper_vorn)
ORT_MAX_KAM = 24       # A Kameras je Ort (Rechenzeit ~2 s je neu gemessenem Foto; 8 x MIN_FOTOS), Rundlauf ueber Standpunkte
ORT_BUDGET = 300       # A neu zu messende Fotos je Lauf ueber alle Orte (~10 min); Orte darueber behalten das Urteil des festen Satzes, gezaehlt
ORT_STANDPUNKT_M = 1.5  # B ein Standpunkt = Kamerazentren < 1,5 m (Serienbilder/Videoframes am selben Ort), wie S04-Trichter 'unabhaengige Standpunkte'
ORT_MAX_ORTE = 60      # A hoechstens so viele Kandidatenorte je Lauf (Kamerawahl + Sweep ~3 s je Ort); Rest behaelt das Urteil des festen Satzes, gezaehlt
ORT_GRUENDE_AUS = ("hinten", "schon_kantentiefe", "modellumriss")   # Gruppen mit anderem Urteil sind keine Kandidatenorte
KV_GRUPPEN = []        # alle Gruppen des letzten Koerper-Sweeps (Ort-Kasten, grund, punkte) -> Kandidatenorte der Ortsprobe
KT_PROBE = {}          # Zaehler des letzten Laufs (Ausgabe 'kantentiefe' in abweichungen.json, nie still)
KT_LETZTE = {}         # Arrays des letzten Laufs (Diagnose/Test: Ort, Gipfel, Partner je Kantenpunkt), nicht in der Ausgabe
NULL_ARTEN = ("fremd_umriss", "farbkante_flach", "bildfest", "kamerarest_umriss", "rest_unbelegt")  # belegte Nicht-Formfehler: bleiben in der Liste (schwere_roh), Schwere 0 fuer die Konvergenz
REST = {}              # nr -> stetiger Restwert je Foto (rest_je_foto in abweichungen.json), auch fuer Fotos, die das Kamera-Tor verwirft
# RESTKARTE (09.12.2026, Finder-Luecke KET147/Methoden-Review 09.12.: Lot-Korrektur kurz_20261209_125459 = +4460 m Kante gegen die Bestenliste, Dach 753 m,
# D1 700 m - Flecken-Summe 60,0 -> 58,8 SANK): die Schwere-Summe ist Quote x Wurzel(Fleckflaeche) ueber SCHWELLEN-Flecken (TOL_M, MIN_QUOTE, MIN_FLECK);
# eine Stelle, die schon einen Fleck hat (Dach 'versetzt' 0,43 m), wird bei mehr Abweichung nicht schwerer, verteilte Verschiebung unter TOL_M
# bildet keinen Fleck, und oertliche Zunahme (D1 +3,9) geht im Fleck-Rauschen anderer Stellen unter (Attrappe Lot-Kippung 0,385 Grad: Summe 60,0 -> 53,6).
# Darum je 3D-Zelle (Modelltiefe) die STETIGEN Pixelabstaende ohne Toleranz/Quote/Mindestfleck: Kanten-Chamfer beidseitig, je Pixel auf REST_KAPPE_M
# gekappt (Abstand x Pixellaenge = m2, dazu die Kantenlaenge je Art -> mittlere Abweichung je Zelle, INTENSIV) + Silhouetten-XOR-Flaeche + Fotozahl.
# Erste Fassung mit Kappe KAPPE_M 4 m (Summe, extensiv) war BLIND fuer die Lot-Attrappe (Summe 15013 -> 15006 m2: weniger Kantenpixel senken eine Summe,
# ferne Texturlinien bis 4 m ueberdecken 0,1-m-Verschiebungen) -> Kappe = UI_SUCH_M (groesste gesuchte Kantenabweichung; weiter weg = 'keine Partnerkante',
# zaehlt konstant) und gepaarter Vergleich der MITTLEREN Abweichung je Zelle: tools/restkarte_vergleich.py (auch --bezug hier) -> Flecken
# 'rest_rueckschritt'. Gestalt kommt daraus nie (nur Urteil gegen Fotokanten).
REST_VOX_M = BUENDEL_M  # B Zellgroesse der Restkarte = Finder-eigene 'derselbe Ort'-Naehe (0,8 m); Lot-/Rahmenwechsel < 0,15 m bleibt in der Zelle oder der Nachbarzelle
REST_KAPPE_M = UI_SUCH_M  # B Kappe je Pixel der Restkarte = groesste gesuchte Kantenabweichung (umriss_innen-Profil); darueber = keine Partnerkante (konstanter Beitrag)
RESTKARTE = {}         # (i, j, k) -> [fehlt_m2, fehlt_len_m, zuviel_m2, zuviel_len_m, umriss_m2, n_fotos] ueber alle gemessenen Fotos (auch Kamera-Tor-verworfene, wie REST)
REST_VERSATZ = np.zeros(3, np.float32)   # Mesh-Rahmen -> Modellrahmen (rv + vs), in main gesetzt
REST_SPALTEN = ("fehlt_m2", "fehlt_len_m", "zuviel_m2", "zuviel_len_m", "umriss_m2", "n_fotos")
RK_FOTOS = {}          # (i, j, k) -> Fotos (nr), die die Zelle messen; RK_C nr -> Kamerazentrum: Spalte n_standpunkte (11.12. WER177, Beleg je Zelle)
RK_C = {}


def restkarte_beitrag(P, wert_m2, spalte, laenge_m=None, beruehrt=None):
    """Stetige Pixelbeitraege (m2) an 3D-Punkten P (Mesh-Rahmen) in Spalte 'spalte' der Restkarte, Kantenlaenge (m) in die Folgespalte;
    beruehrt = Zellen dieses Fotos (fuer n_fotos)."""
    if P is None or len(P) == 0: return
    P = np.asarray(P, np.float64) - REST_VERSATZ; ok = np.isfinite(P).all(1)
    if not ok.any(): return
    ijk = np.floor(P[ok] / REST_VOX_M).astype(np.int64); u, inv = np.unique(ijk, axis=0, return_inverse=True); inv = inv.ravel()
    s = np.bincount(inv, weights=np.asarray(wert_m2, np.float64)[ok], minlength=len(u))
    lz = np.bincount(inv, weights=np.asarray(laenge_m, np.float64)[ok], minlength=len(u)) if laenge_m is not None else None
    for n, key in enumerate(map(tuple, u.tolist())):
        z = RESTKARTE.get(key)
        if z is None: z = RESTKARTE[key] = [0.0, 0.0, 0.0, 0.0, 0.0, 0]
        z[spalte] += float(s[n])
        if lz is not None: z[spalte + 1] += float(lz[n])
        if beruehrt is not None: beruehrt.add(key)


def restkarte_ausgabe():
    """abweichungen.json 'restkarte': Zellen [i, j, k, fehlt_m2, fehlt_len_m, zuviel_m2, zuviel_len_m, umriss_m2, n_fotos] + Summen."""
    zellen = [list(k) + [round(v[0], 4), round(v[1], 3), round(v[2], 4), round(v[3], 3), round(v[4], 4), int(v[5]), restkarte_standpunkte(RK_FOTOS.get(k) or ())]
              for k, v in sorted(RESTKARTE.items())]
    summe = {s: round(float(sum(v[i] for v in RESTKARTE.values())), 3) for i, s in enumerate(REST_SPALTEN[:5])}
    mittel = {a: round(summe[a + "_m2"] / summe[a + "_len_m"], 4) if summe[a + "_len_m"] > 0 else None for a in ("fehlt", "zuviel")}
    return dict(vox_m=REST_VOX_M, spalten=["i", "j", "k"] + list(REST_SPALTEN) + ["n_standpunkte"], kappe_m=REST_KAPPE_M, standpunkt_m=ORT_STANDPUNKT_M,
                zellen=zellen, summe=summe, mittel_m=mittel)


def restkarte_standpunkte(nrs):
    """Unabhaengige Standpunkte unter den Fotos einer Restkarten-Zelle: Kamerazentren < ORT_STANDPUNKT_M = einer (Serienbilder/Videoframes),
    gierig in fester Reihenfolge (sortierte nr) - gleiche Regel wie ort_kameras. Foto ohne Zentrum zaehlt als eigener Standpunkt."""
    gr = []
    for nr in sorted(nrs):
        c = RK_C.get(nr)
        if c is None or not any(np.linalg.norm(c - g) < ORT_STANDPUNKT_M for g in gr): gr.append(c if c is not None else np.full(3, np.inf))
    return len(gr)
ZEITV = []             # zeitveraenderliche Teile (elemente.json 'zeitveraenderlich.teile', Kapseln im Rahmen des verschobenen Modells), in main gesetzt
ZEITV_PX = {}          # Element -> {Foto: maskierte Modellpixel} (Ausgabe 'zeitveraenderlich', nie still)
ZEITV_VORFILTER = os.environ.get("RCPARK_ZEITV_VORFILTER", "1") != "0"   # 07.12.2026 Laufzeit: Achsenkasten je Kapsel vor der Abstandsrechnung (bitgleich)
RDT_VERGLEICH = os.environ.get("RCPARK_RDT_VERGLEICH", "1") != "0"       # 07.12.2026 Laufzeit: richtungs_dt Klassenmasken per Vergleich statt np.isin (bitgleich)
# 10.12.2026 B6 (umgang_eckbeleg 263-357 s, GPU 4 %): reine FOTO-Arbeit (LSD, kabel_maske, foto_arbeit) nur einmal je Inhalt - erfindung_tor misst je Foto
# den gebauten Stand + bis zu 8 Gegenvarianten, foto_messen lief dreimal LSD auf demselben Bild. Schluessel = Inhalt (Bild-Hash, Datei-Stat, Konstanten),
# Rueckgabe = Kopie (bitgleich, test_finder_foto_cache.py). RCPARK_FINDER_FOTO_CACHE=0 = alter Weg.
FOTO_CACHE = os.environ.get("RCPARK_FINDER_FOTO_CACHE", "1") != "0"
FOTO_CACHE_ZAEHLER = dict(treffer=0, gerechnet=0)


def zeitv_laden(eo, verschiebung):
    """ZEITVERAENDERLICHE TEILE (06.12.2026, Fleck auto12051636#2 Sued-Uhr: Zeigerstellung aus EINEM Foto, jedes andere Foto zeigt eine andere Uhrzeit;
    Klasse: jedes Teil, dessen Stellung zwischen den Aufnahmen wechselt - Zeiger, Fahne, Markise, Fensterladen). Der Bau-Baustein, der die Stellung aus
    einem Foto nimmt, schreibt sie mit Beleg als Kapseln dict(a, b, r) (Modellrahmen = Rahmen der elemente.json) in 'zeitveraenderlich.teile'.
    Rueckgabe Liste dict(element, a, b, r) im Rahmen des verschobenen Modells (+ verschiebung). Fehlerhafte Eintraege werden laut gemeldet und ausgelassen."""
    p = os.path.join(eo or "", "elemente.json"); out = []
    if not eo or eo == "aus" or not os.path.exists(p): return out
    try: E = json.load(open(p))
    except Exception as ex: print(f"  WARNUNG zeitveraenderlich: elemente.json nicht lesbar ({ex!r})", flush=True); return out
    for e in (E if isinstance(E, list) else []):
        zv = e.get("zeitveraenderlich") if isinstance(e, dict) else None
        if not zv: continue
        for t_ in zv.get("teile") or []:
            try: out.append(dict(element=str(e.get("element", "?"))[:80], a=np.asarray(t_["a"], float) + verschiebung, b=np.asarray(t_["b"], float) + verschiebung, r=float(t_["r"])))
            except Exception as ex: print(f"  WARNUNG zeitveraenderlich: Teil von {str(e.get('element'))[:60]} unlesbar ({ex!r}) - nicht maskiert", flush=True)
    return out


def zeitv_maske(P3, hit, nr=None):
    """Modellpixel, deren 3D-Punkt <= r + TOL_M von einer zeitveraenderlichen Kapsel liegt -> wie ein Stoerer (weder Modell- noch Fotokante zaehlt dort).
    Zaehlt je Element und Foto in ZEITV_PX."""
    m = np.zeros(hit.shape, bool)
    if not ZEITV or not hit.any(): return m
    ys, xs = np.nonzero(hit); P = P3[ys, xs].astype(np.float64)
    if ZEITV_VORFILTER: lo_p, hi_p = P.min(0), P.max(0)
    for z_ in ZEITV:
        a, ab = z_["a"], z_["b"] - z_["a"]
        if ZEITV_VORFILTER:
            # 07.12.2026 LAUFZEIT (Profil Stand 20261207_103053: 33 s von 371 s, 10 Kapseln x 159 Fotos x ~1,5 Mio. Modellpixel): nur Punkte im Achsenkasten der
            # Kapsel (+ r + TOL_M + Rand) rechnen. Ausserhalb ist der Abstand zur Strecke > r + TOL_M (eine Achse allein ist schon weiter) -> k dort immer False.
            # Gleiche Rechenschritte auf der Teilmenge -> BITGLEICH (tools/test_abweichung_zeitv.py Teil 5: Vorfilter == voller Weg). RCPARK_ZEITV_VORFILTER=0 = alter Weg.
            rr = z_["r"] + TOL_M; rand = rr + 1e-6 * (1.0 + rr)
            lo = np.minimum(z_["a"], z_["b"]) - rand; hi = np.maximum(z_["a"], z_["b"]) + rand
            if (hi < lo_p).any() or (lo > hi_p).any(): continue
            sel = np.nonzero((P[:, 0] >= lo[0]) & (P[:, 0] <= hi[0]) & (P[:, 1] >= lo[1]) & (P[:, 1] <= hi[1]) & (P[:, 2] >= lo[2]) & (P[:, 2] <= hi[2]))[0]
            if not len(sel): continue
            Ps = P[sel]
            t = np.clip(((Ps - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
            k = sel[np.linalg.norm(Ps - (a + t[:, None] * ab), axis=1) <= z_["r"] + TOL_M]
        else:
            t = np.clip(((P - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
            k = np.nonzero(np.linalg.norm(P - (a + t[:, None] * ab), axis=1) <= z_["r"] + TOL_M)[0]
        if len(k):
            m[ys[k], xs[k]] = True
            if nr is not None: d_ = ZEITV_PX.setdefault(z_["element"], {}); d_[nr] = d_.get(nr, 0) + int(len(k))
    return m


def finder_version(ordner=None):
    """Messgeraet-Kennung: Hash des CODES (AST ohne Kommentare und Docstrings) von Finder + fotokanten_tor (Kameras/Himmel/Render). Andere
    Version = anderes Lineal; Doku-Aenderungen wechseln das Messgeraet nicht.
    17.12.2026 (Winkelklasse, Klasse MM70): kamera_sfm_guete.py gehoert dazu (klasse() entscheidet den Kamerapool), und der Schalter
    RCPARK_KAMERA_KLASSE_WINKEL zur Laufzeit ebenso - sonst wechselt der Pool ohne neue Kennung (stiller Messgeraet-Wechsel)."""
    import hashlib, ast
    h = hashlib.sha1()
    import kamera_sfm_guete as KSG_
    if KSG_.winkel_an(): h.update(b"#klassenmass winkel")
    if not kleinstufe_an(): h.update(b"#kleinstufe aus")        # 18.12. Schalter RCPARK_FINDER_KLEINSTUFE: aus = anderes Lineal
    # 18.12. (Sammelblock messgeraete-sammel-1218, MM70): endmodell_tor.zonen_ableiten legt die Zonen, die der Finder beschriftet/zaehlt (Abdeckungskarte) -
    # Aenderung dort (Zonenname _u, P-W Feinrelief) wechselte das Messgeraet bisher OHNE neue Kennung.
    for n in ("abweichungsfinder.py", "fotokanten_tor.py", "kamera_sfm_guete.py", "endmodell_tor.py"):
        try:
            m = ast.parse(open(os.path.join(ordner or os.path.dirname(os.path.abspath(__file__)), n)).read())
            for k in ast.walk(m):
                if isinstance(k, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and k.body and isinstance(k.body[0], ast.Expr) \
                        and isinstance(getattr(k.body[0], "value", None), ast.Constant) and isinstance(k.body[0].value.value, str): k.body = k.body[1:] or [ast.Pass()]
            h.update(ast.dump(m).encode())
        except (OSError, SyntaxError): h.update(n.encode())
    return h.hexdigest()[:12]


def kam_hash(k):
    """Kennung der SfM-Kamera eines Fotos (rvec, t, f_px auf 1e-4 gerundet): aendert sich bei neuem SfM -> Bilanz meldet BRUCH."""
    import hashlib
    w = [round(float(x), 4) for x in list(k.get("rvec") or []) + list(k.get("t") or []) + [k.get("f_px") or 0]]
    return hashlib.sha1(json.dumps(w).encode()).hexdigest()[:10]


def rest_wert(teile):
    """Stetiger Restwert je Foto (m), OHNE MIN_QUOTE/MIN_FLECK/Mindestlinie-Schwellen: Mittel der vorhandenen Komponenten
    chamfer_fehlt (Strukturlinie Foto -> naechste richtungsgleiche Modellkante), chamfer_zuviel (Modellkante -> Fotokante), umriss_xor
    (Silhouetten-XOR-Flaeche / Umrisslaenge = mittlerer Umrissversatz). Jede Komponente je Pixel auf KAPPE_M gekappt -> rest <= KAPPE_M."""
    w = [v for v in teile.values() if v is not None]
    return round(float(np.mean(w)), 4) if w else None

STOER = ("tree", "plant", "palm", "flower", "person", "car", "bus", "truck", "van", "minibike", "bicycle", "pole", "streetlight", "signboard", "traffic light",
         "flag", "awning", "umbrella", "tent", "booth", "canopy", "painting", "poster", "bulletin board", "trade name", "chair", "table", "bench", "pot", "ashcan")
GEBAEUDE = ("building", "house", "tower", "wall", "skyscraper", "roof", "column", "windowpane", "door", "railing", "bannister", "fence", "stairs", "step",
            "stairway", "arcade", "dome", "hovel", "shed", "screen door")
SEG_MODELL = "nvidia/segformer-b4-finetuned-ade-512-512"
FREMD = ("sky", "road", "sidewalk", "floor", "earth", "grass", "field", "path", "sand", "water", "mountain", "dirt track", "land")
ARTEN = ("fehlt_kante", "zuviel_kante", "zuviel_umriss", "fehlt_umriss")
ARTEN_BU = ("fehlt_bogen", "umriss_innen")   # 06.12. AF2 (Review 05.12. Pkt 4): gekruemmte Fotokanten, Verdeckungsumriss innerhalb des Bauwerks


def arten():
    return ARTEN + (ARTEN_BU if BOGEN_UMRISS else ())


# ---------------------------------------------------------------- Segmentierung (GPU, einmal je Foto, Cache)
def seg_rechnen(kams, seg_dir, breite):
    """SegFormer-ADE20K-Klassenkarte je Foto (Arbeitsgroesse, entzerrt wie das Foto) -> <seg_dir>/<nr>.png + namen.json. Nur fehlende werden gerechnet."""
    os.makedirs(seg_dir, exist_ok=True)
    fehlt = [c for c in kams if not os.path.exists(os.path.join(seg_dir, c["nr"] + ".png"))]
    if not fehlt: return {int(k): v for k, v in json.load(open(os.path.join(seg_dir, "namen.json"))).items()}   # JSON-Schluessel sind Text -> int (sonst greift keine Klasse)
    if os.path.isdir("/media/oem/scan/hf_cache"): os.environ.setdefault("HF_HOME", "/media/oem/scan/hf_cache")
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    import torch
    from transformers import SegformerForSemanticSegmentation
    dev = "cuda" if torch.cuda.is_available() and not os.environ.get("RENDER_CPU") else "cpu"
    for _ in range(45):                                                                      # VRAM anderer Jobs: bis 15 min auf 1,2 GiB frei warten
        if dev != "cuda" or torch.cuda.mem_get_info()[0] >= 1200 * 2 ** 20: break
        time.sleep(20)
    if dev == "cuda" and torch.cuda.mem_get_info()[0] < 1200 * 2 ** 20:                       # dann lieber CPU (langsamer, gleiches Ergebnis)
        print(f"  WARNUNG: nur {torch.cuda.mem_get_info()[0] / 2 ** 20:.0f} MiB VRAM frei -> SegFormer auf CPU", flush=True); dev = "cpu"
    if dev == "cpu": torch.set_num_threads(min(16, os.cpu_count() or 4))
    model = SegformerForSemanticSegmentation.from_pretrained(SEG_MODELL).eval().to(dev)
    if dev == "cuda": model = model.half()
    nm = {int(k): v.split(",")[0].strip() for k, v in model.config.id2label.items()}
    json.dump(nm, open(os.path.join(seg_dir, "namen.json"), "w"))
    mean = np.array([0.485, 0.456, 0.406], np.float32); std = np.array([0.229, 0.224, 0.225], np.float32)
    t0 = time.time()
    for c in fehlt:
        im, _ = foto_arbeit(c, breite)
        if im is None: continue
        H, W = im.shape[:2]; s = 1024.0 / max(H, W); h2 = int(round(H * s / 32)) * 32; w2 = int(round(W * s / 32)) * 32
        x = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2RGB), (w2, h2), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        x = torch.from_numpy((x - mean) / std).permute(2, 0, 1)[None].contiguous().to(dev)
        if dev == "cuda": x = x.half()
        with torch.no_grad():
            lg = model(pixel_values=x).logits
            k = torch.nn.functional.interpolate(lg.float(), size=(H, W), mode="bilinear", align_corners=False).argmax(1)[0].to(torch.uint8).cpu().numpy()
        cv2.imwrite(os.path.join(seg_dir, c["nr"] + ".png"), k)
    print(f"  SegFormer {len(fehlt)} Fotos in {time.time() - t0:.0f} s ({dev})", flush=True)
    del model
    if dev == "cuda": torch.cuda.empty_cache()
    return {int(k): v for k, v in nm.items()}


def nahsicht(c, ray, rv):
    """Render-Probe einer Kamera bei WAHL_PX laengster Bildseite. Rueckgabe (Bildanteil der Modelltreffer, sichtbare Modellausdehnung m = Diagonale
    5..95 %-Perzentil der Trefferpunkte, {Voxel (BUENDEL_M, Modellrahmen): Pixel}, Pixel des Bilds). rv = rahmen_verschiebung des Render-Netzes."""
    k = c["k"]; W0, H0 = float(k["bild"][0]), float(k["bild"][1]); s = WAHL_PX / max(W0, H0); W, H = max(8, int(round(W0 * s))), max(8, int(round(H0 * s)))
    t = np.array(k["t"], float); f = float(k["f_px"]) * s
    O, D, Dc = FK.strahlen(c["R"], t, f, float(k.get("cx", W0 / 2)) * s, float(k.get("cy", H0 / 2)) * s, W, H)
    loc, ir, _ = ray.intersects_location(O, D, multiple_hits=False)
    if not len(loc): return 0.0, 0.0, {}, W * H
    lo, hi = np.percentile(loc, 5, axis=0), np.percentile(loc, 95, axis=0)
    q = np.floor((loc - np.asarray(rv, float)) / BUENDEL_M).astype(np.int64)
    u, nu = np.unique(q[:, 0] * 10 ** 10 + q[:, 1] * 10 ** 5 + q[:, 2], return_counts=True)
    return len(ir) / float(W * H), float(np.linalg.norm(hi - lo)), dict(zip(u.tolist(), nu.tolist())), W * H


def kameras_mit_modell(objp, obj, root, n, teil, bounds, mesh=None):
    """Kameras wie fotokanten_tor.kameras_waehlen (Sektoren je 30 Grad Blickrichtung), aber nur Fotos, in denen das Modell gross genug und
    grossteils im Bild ist (projizierter Modellkasten >= MIN_BILDANTEIL der Bildflaeche, >= 60 % des Kastens im Bild) - Fernfotos mit
    Briefmarken-Turm und Nahfotos eines Steins sagen ueber die Gestalt wenig.
    (06.12.2026, Befund BL15 Durchfahrt-Decke) NAH-/INNENANSICHT: der Kasten-Test verwirft JEDE Kamera im oder dicht am Modellkasten (Ecke hinter der
    Kamera, Kasten nicht zu 60 % im Bild) - am Schwabentor alle 13 Fotos, die in die Durchfahrt blicken (>= 5 % des Bilds Durchfahrt-Innenflaeche),
    darum sah der Finder Innenflaechen nur am Rand der Aussenfotos. Mit mesh (Modellrahmen wie bounds) bekommen diese Kameras eine Render-Probe
    (nahsicht): Modell >= MIN_BILDANTEIL des Bilds UND sichtbare Ausdehnung >= MIN_SICHT_M UND >= ABDECK_ANTEIL des Bilds auf Modellflaeche, die weniger
    als MIN_FOTOS kasten-zugelassene Kameras sehen -> zugelassen (c['zulassung'] = 'render', c['luecke_anteil'])."""
    alle, n_alle = FK.kameras_waehlen(objp, obj, root, 100000, teil)
    E = np.array([[x, y, z] for x in bounds[0] for y in bounds[1] for z in bounds[2]])
    gut = []; probe = []
    for c in alle:
        k = c["k"]; W0, H0 = float(k["bild"][0]), float(k["bild"][1]); Xc = E @ c["R"].T + np.array(k["t"], float)
        if (Xc[:, 2] <= 1).any(): probe.append(c); continue
        u = float(k["f_px"]) * Xc[:, 0] / Xc[:, 2] + float(k.get("cx", W0 / 2)); v = float(k["f_px"]) * Xc[:, 1] / Xc[:, 2] + float(k.get("cy", H0 / 2))
        ka = (u.max() - u.min()) * (v.max() - v.min()); ix = max(0, min(u.max(), W0) - max(u.min(), 0)) * max(0, min(v.max(), H0) - max(v.min(), 0))
        if ka <= 0 or ix / ka < 0.6 or ix / (W0 * H0) < MIN_BILDANTEIL:
            if ka > 0 and ix / (W0 * H0) >= MIN_BILDANTEIL: probe.append(c)                   # Kasten gross im Bild, aber angeschnitten: Nahansicht moeglich
            continue
        c["bildanteil"] = round(ix / (W0 * H0), 3); gut.append(c)
    if mesh is not None and probe:
        # ABDECKUNGSLUECKE statt Kasten: ein Foto, das am Kasten-Test scheitert, kommt dazu, wenn >= ABDECK_ANTEIL seines Bilds Modellflaeche zeigt, die
        # weniger als MIN_FOTOS der kasten-zugelassenen Kameras sehen (je Voxel BUENDEL_M >= SEH_PX Pixel bei WAHL_PX) - sonst nicht (Teilansichten gut
        # gesehener Fassaden aendern nur Rechenzeit und Rauschen). Schwabentor main1206a: 256 Kandidaten mit Modell >= 8 % im Bild, davon 60 mit Luecke >= 4 %.
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        rays = {}
        def probe_(c):
            rv = tuple(np.round(np.asarray(c["k"].get("rahmen_verschiebung") or [0, 0, 0], float), 6))
            if rv not in rays:
                m_ = mesh.copy(); m_.apply_translation(np.asarray(rv)); rays[rv] = RayMeshIntersector(m_)
            return nahsicht(c, rays[rv], rv)
        seh = {}
        for c in gut:
            for v, nv in probe_(c)[2].items():
                if nv >= SEH_PX: seh[v] = seh.get(v, 0) + 1
        for c in probe:
            ant, aus_m, vx, npx = probe_(c)
            if ant < MIN_BILDANTEIL or aus_m < MIN_SICHT_M: continue
            luecke = sum(nv for v, nv in vx.items() if seh.get(v, 0) < MIN_FOTOS) / float(npx)
            if luecke >= ABDECK_ANTEIL:
                c.update(bildanteil=round(ant, 3), zulassung="render", sicht_m=round(aus_m, 1), luecke_anteil=round(luecke, 3)); gut.append(c)
    if n == 0:
        return gut, n_alle, len(gut)
    sek = {}
    for c in gut: sek.setdefault(int(c["az"] // 30), []).append(c)
    aus = []; i = 0
    while len(aus) < n and any(sek.values()):
        for s in sorted(sek):
            if sek[s] and len(aus) < n: aus.append(sek[s].pop((i * 7919) % len(sek[s])))
        i += 1
    return aus, n_alle, len(gut)


import threading as _threading
from collections import OrderedDict as _OD
_FC = _OD(); _FC_LOCK = _threading.Lock()
_FC_JE_ART = 8         # Eintraege je Art (LRU): erfindung_tor/bestenliste arbeiten Foto fuer Foto (Kamera aussen), 6 Faeden -> 8 reicht; ~3 MB je Foto


def foto_cache_leeren():
    with _FC_LOCK: _FC.clear(); FOTO_CACHE_ZAEHLER.update(treffer=0, gerechnet=0)


def _hash(*arrs):
    import hashlib
    h = hashlib.blake2b(digest_size=16)
    for a in arrs:
        if a is None: h.update(b"N"); continue
        a = np.ascontiguousarray(a); h.update(f"{a.dtype.str}{a.shape}".encode()); h.update(memoryview(a).cast("B"))
    return h.hexdigest()


def _kopie(v):
    if isinstance(v, np.ndarray): return v.copy()
    if isinstance(v, tuple): return tuple(_kopie(x) for x in v)
    if isinstance(v, dict): return {k: _kopie(x) for k, x in v.items()}
    return v


def _foto_cache(art, schluessel, rechne):
    """Ergebnis von rechne() je (art, schluessel) merken (LRU _FC_JE_ART je Art), immer eine KOPIE zurueck (Aufrufer duerfen veraendern).
    FOTO_CACHE aus -> rechnet immer. Zaehler FOTO_CACHE_ZAEHLER (treffer/gerechnet) sichtbar."""
    if not FOTO_CACHE: return rechne()
    s = (art, schluessel)
    with _FC_LOCK:
        if s in _FC:
            _FC.move_to_end(s); FOTO_CACHE_ZAEHLER["treffer"] += 1; v = _FC[s]
            return _kopie(v)
    v = rechne()
    with _FC_LOCK:
        _FC[s] = _kopie(v); FOTO_CACHE_ZAEHLER["gerechnet"] += 1
        alle = [k for k in _FC if k[0] == art]
        for k in alle[:max(0, len(alle) - _FC_JE_ART)]: del _FC[k]
    return v


def lsd_segmente(gray, sigma):
    """LSD (LSD_REFINE_STD) auf GaussianBlur(gray, sigma) -> Segmente (N,1,4) float32 oder None; je Bildinhalt + Sigma einmal (FOTO_CACHE)."""
    return _foto_cache("lsd", (float(sigma), _hash(gray)),
                       lambda: cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(cv2.GaussianBlur(gray, (0, 0), sigma))[0])


def foto_arbeit(cam, breite):
    """Foto in Arbeitsgroesse, k1 entzerrt (wie fotokanten_tor.messen_kamera). Rueckgabe (Bild, Kameraparameter) oder (None, None).
    Je (Datei-Stat, Breite, Kamera-Innenparameter) einmal (FOTO_CACHE, B6 10.12.2026); Rueckgabe ist eine Kopie."""
    if not FOTO_CACHE: return _foto_arbeit_rechnen(cam, breite)
    try: st = os.stat(cam["foto"]); dat = (os.path.realpath(cam["foto"]), st.st_mtime_ns, st.st_size, st.st_ino)
    except OSError: return _foto_arbeit_rechnen(cam, breite)
    k = cam["k"]; ki = tuple(repr(k.get(n)) for n in ("bild", "f_px", "cx", "cy", "k1"))
    return _foto_cache("foto", (dat, int(breite), ki), lambda: _foto_arbeit_rechnen(cam, breite))


def _foto_arbeit_rechnen(cam, breite):
    k = cam["k"]; W0, H0 = int(k["bild"][0]), int(k["bild"][1]); s = breite / max(W0, H0); W, H = int(round(W0 * s)), int(round(H0 * s))
    f = float(k["f_px"]) * s; cx = float(k.get("cx", W0 / 2)) * s; cy = float(k.get("cy", H0 / 2)) * s; k1 = float(k.get("k1") or 0.0)
    im = cv2.imread(cam["foto"])
    if im is None: return None, None
    im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA); Km = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]])
    if k1: im = cv2.undistort(im, Km, np.array([k1, 0, 0, 0], float), None, Km)
    return im, dict(W=W, H=H, W0=W0, H0=H0, f=f, cx=cx, cy=cy, k1=k1, Km=Km)


# ---------------------------------------------------------------- Bausteine je Foto
def richtung(maske):
    """Kantenrichtung je Pixel aus dem Strukturtensor der Kantenmaske (Gradientwinkel mod 180 Grad, wie teil_fotoform.waagerecht)."""
    m = cv2.GaussianBlur(maske.astype(np.float32), (0, 0), 1.5)
    gx = cv2.Sobel(m, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(m, cv2.CV_32F, 0, 1, ksize=3)
    jxx = cv2.GaussianBlur(gx * gx, (0, 0), 2); jyy = cv2.GaussianBlur(gy * gy, (0, 0), 2); jxy = cv2.GaussianBlur(gx * gy, (0, 0), 2)
    return (np.degrees(0.5 * np.arctan2(2 * jxy, jxx - jyy)) % 180.0).astype(np.float32)


def richtungs_dt(maske, winkel, nb=8):
    """Je Richtungsklasse b (180/nb Grad) Distanzkarte zu Kantenpixeln der Klassen b-1, b, b+1 (richtungstreuer Abstand, Toleranz 22,5..45 Grad)."""
    b = (winkel // (180.0 / nb)).astype(np.int32) % nb; out = []
    kl = [maske & (b == j) for j in range(nb)] if RDT_VERGLEICH else None   # 07.12.2026: Klassenmaske je j einmal (np.isin je Klasse 7 s von 25 s), bitgleich
    for i in range(nb):
        sel = (kl[(i - 1) % nb] | kl[i] | kl[(i + 1) % nb]) if kl is not None else maske & np.isin(b, [(i - 1) % nb, i, (i + 1) % nb])
        out.append(cv2.distanceTransform((~sel).astype(np.uint8), cv2.DIST_L2, 5) if sel.any() else np.full(maske.shape, 1e6, np.float32))
    return out, b


def dt_gerichtet(px_y, px_x, bins, dts):
    d = np.full(len(px_y), 1e6, np.float32)
    for i, dt in enumerate(dts):
        s = bins == i
        if s.any(): d[s] = dt[px_y[s], px_x[s]]
    return d


def otsu_canny(gray):
    return FK.otsu_canny(gray)


def chroma_canny(im):
    """Farb-/Materialgrenzen: Canny auf dem Lab-Chroma (a, b) nach Glaettung - Helligkeitstextur (Fugen, Schatten) faellt weg, Stein gegen Putz bleibt."""
    lab = cv2.cvtColor(cv2.GaussianBlur(im, (0, 0), 2.0), cv2.COLOR_BGR2LAB).astype(np.float32)
    a = lab[..., 1] - 128; b = lab[..., 2] - 128
    g = np.sqrt(cv2.Sobel(a, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(a, cv2.CV_32F, 0, 1) ** 2 + cv2.Sobel(b, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(b, cv2.CV_32F, 0, 1) ** 2)
    g8 = cv2.convertScaleAbs(g, alpha=255.0 / max(1.0, float(np.percentile(g, 99.5))))
    hi, _ = cv2.threshold(g8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU); hi = float(np.clip(hi * 1.5, 40, 220))
    return cv2.Canny(g8, 0.5 * hi, hi) > 0


def linien(gray, laenge_px_karte, maske_ok):
    """Gerade Fotolinien (LSD) ab der ortsabhaengigen Mindestlaenge (MIN_LINIE_M in px am Linienmittelpunkt) -> Rastermaske + Winkel."""
    L = lsd_segmente(gray, 1.0)
    H, W = gray.shape; out = np.zeros((H, W), np.uint8); ang = np.zeros((H, W), np.float32)
    if L is None: return out > 0, ang
    for x0, y0, x1, y1 in L.reshape(-1, 4):
        mx, my = int(np.clip((x0 + x1) / 2, 0, W - 1)), int(np.clip((y0 + y1) / 2, 0, H - 1))
        if not maske_ok[my, mx] or math.hypot(x1 - x0, y1 - y0) < laenge_px_karte[my, mx]: continue
        a = (math.degrees(math.atan2(y1 - y0, x1 - x0)) + 90.0) % 180.0          # Gradientwinkel (senkrecht zur Linie), wie richtung()
        cv2.line(out, (int(round(x0)), int(round(y0))), (int(round(x1)), int(round(y1))), 255, 1)
        cv2.line(ang, (int(round(x0)), int(round(y0))), (int(round(x1)), int(round(y1))), float(a), 1)
    return out > 0, ang


def bogenlinien(gray, mpp, ok):
    """GEKRUEMMTE STRUKTURLINIEN (06.12., AF2): linien() kennt nur gerade LSD-Segmente ab MIN_LINIE_M; ein Bogen/Kreisring zerfaellt dort in kurze
    Stuecke und faellt weg. Hier werden ALLE LSD-Stuecke ab BOGEN_SEG_PX zu Zuegen VERKETTET: Ende an Ende (Luecke <= max(BOGEN_LUECKE_PX, 30 %
    der kuerzeren Laenge), ungerichtet - Kontrastwechsel entlang des Bogens bricht nichts), Knick am Stoss <= BOGEN_KNICK_GRAD; je Endpunkt der beste
    Partner (Luecke + Knick), jeder Endpunkt hoechstens einmal. Zuege werden an Vorzeichenwechseln der Krümmung getrennt (Welle/Fugennetz ist kein Bogen).
    Ein Zug zaehlt als Bogen, wenn er >= 3 Stuecke hat, sich insgesamt >= BOGEN_WINKEL_GRAD dreht, glatt auf einem Kreis liegt (mittlere geometrische
    Abweichung <= max(BOGEN_RES_PX, 3 % des Radius - perspektivische Ellipse)) und seine Kastendiagonale >= BOGEN_MIN_M ist. Steinumrisse knicken
    (Polygon, Knick > BOGEN_KNICK_GRAD) oder sind kuerzer. Rueckgabe Maske (bool)."""
    from scipy.spatial import cKDTree
    H, W = gray.shape; out = np.zeros((H, W), bool); o8 = np.zeros((H, W), np.uint8)
    L = lsd_segmente(gray, BOGEN_SIGMA_PX)
    if L is None: return out
    S = L.reshape(-1, 4).astype(np.float64); ln = np.hypot(S[:, 2] - S[:, 0], S[:, 3] - S[:, 1])
    mx = np.clip(((S[:, 0] + S[:, 2]) / 2).astype(int), 0, W - 1); my = np.clip(((S[:, 1] + S[:, 3]) / 2).astype(int), 0, H - 1)
    S = S[(ln >= BOGEN_SEG_PX) & ok[my, mx]]; n = len(S)
    if n < 3: return out
    ln = np.hypot(S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]); d = (S[:, 2:] - S[:, :2]) / ln[:, None]
    E = np.r_[S[:, :2], S[:, 2:]]; seg = np.r_[np.arange(n), np.arange(n)]; ende = np.r_[np.zeros(n, int), np.ones(n, int)]
    aus = np.r_[-d, d]                                                                   # Richtung, in der der Zug am Endpunkt das Stueck verlaesst
    lmax = float(max(BOGEN_LUECKE_PX, 0.3 * ln.max()))
    paare = cKDTree(E).query_pairs(lmax, output_type="ndarray")
    kand = []
    if len(paare):
        a, b = paare[:, 0], paare[:, 1]; ok_ = seg[a] != seg[b]; a, b = a[ok_], b[ok_]
        gap = np.linalg.norm(E[a] - E[b], axis=1); ok_ = gap <= np.maximum(BOGEN_LUECKE_PX, 0.3 * np.minimum(ln[seg[a]], ln[seg[b]])); a, b, gap = a[ok_], b[ok_], gap[ok_]
        knick = np.degrees(np.arccos(np.clip((aus[a] * -aus[b]).sum(1), -1, 1)))     # Zug laeuft aus a heraus und in b hinein
        ok_ = knick <= BOGEN_KNICK_GRAD; a, b, gap, knick = a[ok_], b[ok_], gap[ok_], knick[ok_]
        kosten = gap / lmax + knick / BOGEN_KNICK_GRAD
        for i in np.argsort(kosten): kand.append((int(a[i]), int(b[i])))
    frei = np.ones(2 * n, bool); nb = {}
    for a_, b_ in kand:
        if frei[a_] and frei[b_]: frei[a_] = frei[b_] = False; nb[a_] = b_; nb[b_] = a_
    def anderes(e): return e + n if e < n else e - n                                    # anderer Endpunkt desselben Stuecks
    gesehen = np.zeros(n, bool); zuege = []
    starts = [e for e in range(2 * n) if e not in nb] + list(range(2 * n))               # offene Zuege zuerst, dann Ringe
    for e0 in starts:
        if gesehen[seg[e0]]: continue
        zug = []; e = e0
        while not gesehen[seg[e]]:
            gesehen[seg[e]] = True; zug.append((seg[e], ende[e] == 0)); f = anderes(e)  # Stueck von e nach f durchlaufen
            if f not in nb: break
            e = nb[f]
        if len(zug) >= 3: zuege.append(zug)
    for zug in zuege:
        P = []; R_ = []
        for si, vorwaerts in zug:
            p0, p1 = (S[si, :2], S[si, 2:]) if vorwaerts else (S[si, 2:], S[si, :2]); P.append((p0, p1)); R_.append(p1 - p0)
        R_ = np.array(R_); w = np.degrees(np.arctan2(R_[:, 1], R_[:, 0])); dreh = (np.diff(w) + 180.0) % 360.0 - 180.0
        # an Vorzeichenwechseln der Drehung trennen (kleine Drehungen < 3 Grad gehoeren zu beiden Seiten)
        teile = [[0]]; vz = 0
        for k, t_ in enumerate(dreh):
            s_ = 0 if abs(t_) < 3.0 else (1 if t_ > 0 else -1)
            if s_ and vz and s_ != vz: teile.append([k + 1]); vz = s_
            else: teile[-1].append(k + 1); vz = vz or s_
        for tl in teile:
            if len(tl) < 3: continue
            drehung = abs(float(np.sum(dreh[tl[0]:tl[-1]])))
            if drehung < BOGEN_WINKEL_GRAD: continue
            Q = np.concatenate([np.linspace(P[k][0], P[k][1], max(2, int(ln[zug[k][0]]) + 1)) for k in tl])
            u = Q[:, 0] - Q[:, 0].mean(); v = Q[:, 1] - Q[:, 1].mean(); z = u * u + v * v
            A = np.array([[(u * u).sum(), (u * v).sum(), u.sum()], [(u * v).sum(), (v * v).sum(), v.sum()], [u.sum(), v.sum(), float(len(u))]])
            try: D_, E_, F_ = np.linalg.solve(A, -np.array([(u * z).sum(), (v * z).sum(), z.sum()]))
            except np.linalg.LinAlgError: continue
            cu, cv_ = -D_ / 2, -E_ / 2; r2 = cu * cu + cv_ * cv_ - F_
            if r2 <= 1.0: continue
            r = math.sqrt(r2); res = float(np.sqrt(np.mean((np.hypot(u - cu, v - cv_) - r) ** 2)))
            if res > max(BOGEN_RES_PX, 0.03 * r): continue
            qx = np.clip(Q[:, 0].astype(int), 0, W - 1); qy = np.clip(Q[:, 1].astype(int), 0, H - 1)
            if math.hypot(np.ptp(Q[:, 0]), np.ptp(Q[:, 1])) * float(np.median(mpp[qy, qx])) < BOGEN_MIN_M: continue
            for k in tl:
                cv2.line(o8, (int(round(P[k][0][0])), int(round(P[k][0][1]))), (int(round(P[k][1][0])), int(round(P[k][1][1]))), 1, 1)
    return (o8 > 0) & ok


def umriss_innen_karte(um, rme, gray, fe, tol_px, mpp, ausschluss):
    """UMRISS INNERHALB DES BAUWERKS (06.12., AF2): der Verdeckungsumriss eines Modellteils vor einem anderen Modellteil (um: vordere Seite eines
    Tiefensprungs, Modellumriss nicht gegen Himmel; Rundturm vor Wand, Dachende vor Turmwand). zuviel_kante fragt nur 'liegt IRGENDEINE richtungsgleiche
    Canny-Kante in Toleranz' - auf Bruchstein liegt dort fast immer eine Fuge und bestaetigt eine falsche Modellkante. Hier zaehlt das PROFIL quer zur
    Modellkante: je Umrisspixel die Abstaende (entlang der Modellnormale, +-S px, S = max(3 x Toleranz, UI_SUCH_M)) aller richtungsgleichen
    Fotokantenpixel (Canny fe, Gradientrichtung des Fotos +-22,5 Grad zur Modellkante). Je Stueck des Umrisses (Zusammenhang x Kachel der Laenge
    MIN_LINIE_M) ein Abstands-Histogramm: eine Fotokante, die die ganze Strecke parallel begleitet, ist ein Gipfel (>= UI_GIPFEL der Umrisspixel und
    >= UI_KONTRAST x Median aller Abstaende); Fugen streuen gleichmaessig. Abweichung = Gipfel ausserhalb der Toleranz, waehrend innerhalb der Toleranz
    kein Gipfel von mindestens halber Hoehe steht (parallele Nachbarkante, z. B. Laibung, macht keinen Fehlalarm). Kein Gipfel = kein Urteil.
    Pixel, die zuviel_kante schon meldet (ausschluss), zaehlen hier nicht. Rueckgabe (Maske Abweichung, Abstand px je Pixel der Maske)."""
    H, W = um.shape; m = np.zeros((H, W), bool); dist = np.zeros((H, W), np.float32)
    yy, xx = np.nonzero(um & ~ausschluss)
    if len(yy) < 6: return m, dist
    gb = cv2.GaussianBlur(gray, (0, 0), 1.0).astype(np.float32)
    fa = (np.degrees(np.arctan2(cv2.Sobel(gb, cv2.CV_32F, 0, 1), cv2.Sobel(gb, cv2.CV_32F, 1, 0))) % 180.0).astype(np.float32)
    S = int(np.clip(np.median(np.maximum(3 * tol_px[yy, xx], UI_SUCH_M / np.maximum(mpp[yy, xx], 1e-4))), 4, 80)); offs = np.arange(-S, S + 1)
    th = np.radians(rme[yy, xx]); px = np.rint(xx[:, None] + 0.5 + offs[None] * np.cos(th)[:, None] - 0.5).astype(int); py = np.rint(yy[:, None] + offs[None] * np.sin(th)[:, None]).astype(int)
    drin = (px >= 0) & (px < W) & (py >= 0) & (py < H); px = np.clip(px, 0, W - 1); py = np.clip(py, 0, H - 1)
    dw = np.abs(fa[py, px] - rme[yy, xx][:, None]) % 180.0; dw = np.minimum(dw, 180.0 - dw)
    tr = drin & fe[py, px] & (dw <= 22.5)                                                   # (n, 2S+1) Treffer je Umrisspixel und Abstand
    B = max(8, int(round(float(np.median(MIN_LINIE_M / np.maximum(mpp[yy, xx], 1e-4))))))
    _, lab = cv2.connectedComponents(um.astype(np.uint8), connectivity=8)
    key = lab[yy, xx].astype(np.int64) * 10 ** 8 + (yy // B) * 10 ** 4 + (xx // B)
    _, grp = np.unique(key, return_inverse=True)
    for g_ in range(grp.max() + 1):
        s_ = grp == g_; n = int(s_.sum())
        if n < max(6, B // 2): continue
        h = tr[s_].sum(0).astype(np.float32); hs = np.convolve(h, np.ones(3, np.float32), "same")
        tol = float(np.median(tol_px[yy[s_], xx[s_]])); innen = np.abs(offs) <= tol
        o = int(np.argmax(hs)); top = float(hs[o])
        if top < UI_GIPFEL * n or top < UI_KONTRAST * max(1.0, float(np.median(hs))) or abs(offs[o]) <= tol: continue
        if float(hs[innen].max()) >= 0.5 * top: continue                                      # die Modellkante hat ihre Fotokante auch (parallele Nachbarkante)
        m[yy[s_], xx[s_]] = True; dist[yy[s_], xx[s_]] = abs(float(offs[o]))
    return m, dist


def kv_auswahl(ys, xs, P3, n, nr):
    """Quellpunkte fuer den Koerper-vor-Flaeche-Sweep GLEICHMAESSIG ueber den Modellraum: Rundlauf ueber KV_ZELLE_M-Zellen des Modellpunkts (je Zelle
    erst ein Punkt, dann der zweite ...), Zufall mit Seed aus dem Fotonamen. Gleichverteilte Zufallswahl im ganzen Bild (kt_quelle) gibt einer kleinen Stelle
    vor einer Wand nur wenige Punkte, weil Bruchstein-/Fensterflaechen die Kantenpixel stellen (M1 10.12.: Wandbrunnen 0-7 Punkte je Foto)."""
    if len(ys) <= n: return ys, xs
    import zlib
    rng = np.random.default_rng(zlib.crc32(("kv" + nr).encode())); p = rng.permutation(len(ys))
    z = np.floor(P3[ys[p], xs[p]] / KV_ZELLE_M).astype(np.int64); _, inv = np.unique(z, axis=0, return_inverse=True); inv = inv.ravel()
    o = np.argsort(inv, kind="stable"); s_ = inv[o]; erst = np.r_[0, np.flatnonzero(np.diff(s_)) + 1]
    rang = np.empty(len(o), np.int64); rang[o] = np.arange(len(o)) - np.repeat(erst, np.diff(np.r_[erst, len(o)]))
    w = p[np.argsort(rang, kind="stable")[:n]]
    return ys[w], xs[w]


def kt_quelle(gray, ziel_ok, quelle_ok, P3, R, t, P0, nr, vorn_ok=None):
    """KANTENTIEFE je Foto: ALLE geraden Fotosegmente (LSD) ab KT_MIN_PX - auch kurze (Balkenstuecke, Fugen), die linien() wegen MIN_LINIE_M verwirft.
    Rueckgabe dict(bin = Richtungsklasse+1 je Pixel (0 = keine Kante; Zielkarte fuer die anderen Fotos, nur in ziel_ok), uv/P/P2 = bis KT_PUNKTE
    Kantenpunkte in quelle_ok mit Modellpunkt P (Render-Rahmen) und Nachbarpunkt P2 4 px entlang der Kante in gleicher Kameratiefe (Richtung im Partnerfoto)).
    vorn_ok (M1 10.12.): zusaetzlich 'vorn' = bis KV_PUNKTE Kantenpunkte in vorn_ok, gleichmaessig ueber den Modellraum (kv_auswahl), fuer den Sweep
    'Koerper vor der Flaeche' (kantentiefe modus='vorn'); die Auswahl fuer kantentiefe selbst bleibt bitgleich."""
    H, W = gray.shape; L = lsd_segmente(gray, 1.0)
    kb = np.zeros((H, W), np.uint8); ang = np.zeros((H, W), np.float32); n_seg = 0
    for x0, y0, x1, y1 in ([] if L is None else L.reshape(-1, 4)):
        if math.hypot(x1 - x0, y1 - y0) < KT_MIN_PX: continue
        a = (math.degrees(math.atan2(y1 - y0, x1 - x0)) + 90.0) % 180.0; n_seg += 1
        p0, p1 = (int(round(x0)), int(round(y0))), (int(round(x1)), int(round(y1)))
        cv2.line(kb, p0, p1, int(a // 22.5) % 8 + 1, 1); cv2.line(ang, p0, p1, float(a), 1)
    kb[~ziel_ok] = 0
    ys, xs = np.nonzero((kb > 0) & quelle_ok & np.isfinite(P3).all(-1))
    if len(ys) > KT_PUNKTE:
        import zlib
        s_ = np.random.default_rng(zlib.crc32(nr.encode())).choice(len(ys), KT_PUNKTE, replace=False); ys, xs = ys[s_], xs[s_]
    def punkte(ys, xs):
        th = np.radians(ang[ys, xs] - 90.0); u = xs + 0.5; v = ys + 0.5; P = P3[ys, xs].astype(np.float64)
        z = (P @ R.T + t)[:, 2]; u2 = u + 4 * np.cos(th); v2 = v + 4 * np.sin(th)
        X2 = np.stack([(u2 - P0["cx"]) / P0["f"] * z, (v2 - P0["cy"]) / P0["f"] * z, z], 1)
        return dict(uv=np.stack([u, v], 1).astype(np.float32), P=P.astype(np.float32), P2=((X2 - t) @ R).astype(np.float32))
    out = dict(bin=kb, n_seg=n_seg, **punkte(ys, xs))
    if vorn_ok is not None:
        yv, xv = np.nonzero((kb > 0) & vorn_ok & np.isfinite(P3).all(-1)); yv, xv = kv_auswahl(yv, xv, P3, KV_PUNKTE, nr); out["vorn"] = punkte(yv, xv)
    return out


def kabel_maske(gray, sky, seg_himmel=None):
    """Oberleitungen/Kabel: gerade Linie, die zum grossen Teil im Himmelsinneren liegt (nicht am Himmelsrand = Dachkante) und nicht steil ist (Spitze/Mast
    der Laterne steht senkrecht) -> Linie plus Verlaengerung um 2 Laengen je Richtung, 5 px breit, als Stoerer (Fotokante dort zaehlt nicht).
    Himmel = Cache-Himmel ODER SegFormer-'sky' (seg_himmel), letzterer um KABEL_SEG_RAND x Bildgroesse vom Nicht-Himmel weg erodiert (weicher Rand: eine
    Traufe am Himmel bleibt Bauwerkskante). Fleck auto12050603#1/#8: der Cache-Himmel deckt den unteren, helleren Himmel nicht - genau dort haengen
    die Leitungen, die dann quer ueber Wand und Zifferblatt als fehlt_kante zaehlten (test_abweichung_kabel.py).
    B6 10.12.2026: rein fotoabhaengig -> je Inhalt (gray, sky, seg_himmel, KABEL_*-Konstanten) einmal (FOTO_CACHE)."""
    konst = (KABEL_HIMMEL, KABEL_SEG_RAND, KABEL_STUECK, KABEL_WINKEL, KABEL_DURCHHANG, KABEL_SPRUNG, KABEL_TAL)
    return _foto_cache("kabel", (konst, _hash(gray, sky, seg_himmel)), lambda: _kabel_maske_rechnen(gray, sky, seg_himmel))


def _kabel_maske_rechnen(gray, sky, seg_himmel=None):
    H, W = gray.shape; out = np.zeros((H, W), np.uint8)
    L = lsd_segmente(gray, 1.0)
    if L is None: return out > 0
    si = cv2.erode(sky.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool) if sky is not None else np.zeros((H, W), bool)
    if seg_himmel is not None and seg_himmel.any():
        r = max(3, int(round(KABEL_SEG_RAND * max(W, H))))
        si |= cv2.erode(seg_himmel.astype(np.uint8), np.ones((2 * r + 1, 2 * r + 1), np.uint8), borderType=cv2.BORDER_REPLICATE).astype(bool)
    kab, rest = [], []
    for x0, y0, x1, y1 in L.reshape(-1, 4):
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln < KABEL_STUECK * max(W, H) or abs(y1 - y0) > 1.7 * abs(x1 - x0): continue  # kurz oder steiler als ~60 Grad
        s = np.linspace(0, 1, 24); xs = np.clip((x0 + s * (x1 - x0)).astype(int), 0, W - 1); ys = np.clip((y0 + s * (y1 - y0)).astype(int), 0, H - 1)
        if ln < 0.03 * max(W, H) or si[ys, xs].mean() < KABEL_HIMMEL: rest.append((x0, y0, x1, y1)); continue
        dx, dy = (x1 - x0) / ln, (y1 - y0) / ln; kab.append((x0, y0, x1, y1))
        cv2.line(out, (int(x0 - 2 * ln * dx), int(y0 - 2 * ln * dy)), (int(x1 + 2 * ln * dx), int(y1 + 2 * ln * dy)), 1, 5)
    # FORTSETZUNG ueber das Bauwerk (auto12050603#1/#8, vf_031: Himmelsstueck x 0-155, Wand ab x 430, Draht haengt durch - die gerade Verlaengerung
    # verfehlt ihn): duenne DUNKLE Linie (Talprofil, keine Hell/Dunkel-Stufe wie Gesims/Traufe), die fluchtend an ein Kabelstueck anschliesst
    # (Winkel <= KABEL_WINKEL, Querabstand <= 3 px + KABEL_DURCHHANG x Abstand) -> Kabel; schrittweise, jedes neue Stueck ist Anker fuer das naechste.
    if kab and rest:
        gb = cv2.GaussianBlur(gray, (0, 0), 1.0).astype(np.float32)
        def tal(sg):
            x0, y0, x1, y1 = sg; ln = math.hypot(x1 - x0, y1 - y0); nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
            s = np.linspace(0.1, 0.9, 9); px = x0 + s * (x1 - x0); py = y0 + s * (y1 - y0)
            def wert(o): return gb[np.clip((py + o * ny).round().astype(int), 0, H - 1), np.clip((px + o * nx).round().astype(int), 0, W - 1)]
            mitte = np.minimum(np.minimum(wert(-1), wert(0)), wert(1)); seite = np.minimum(wert(-4), wert(4))
            return float(np.median(seite - mitte)) >= KABEL_TAL
        def fluchtet(c, sg):
            cx0, cy0, cx1, cy1 = c; lc = math.hypot(cx1 - cx0, cy1 - cy0); d = np.array([cx1 - cx0, cy1 - cy0]) / lc; n = np.array([-d[1], d[0]])
            v = np.array([sg[2] - sg[0], sg[3] - sg[1]]); v = v / np.linalg.norm(v)
            if abs(float(v @ d)) < math.cos(math.radians(KABEL_WINKEL)): return False
            m = np.array([0.5 * (sg[0] + sg[2]), 0.5 * (sg[1] + sg[3])]) - np.array([cx0, cy0]); t = float(m @ d)
            weg = max(0.0, -t, t - lc)
            return weg <= KABEL_SPRUNG * max(W, H) and abs(float(m @ n)) <= 3.0 + KABEL_DURCHHANG * weg
        kand = [sg for sg in rest if tal(sg)]; neu = kab
        while neu and kand:
            dazu = [sg for sg in kand if any(fluchtet(c, sg) for c in neu)]
            kand = [sg for sg in kand if sg not in dazu]
            for x0, y0, x1, y1 in dazu:
                ln = math.hypot(x1 - x0, y1 - y0); dx, dy = (x1 - x0) / ln, (y1 - y0) / ln
                cv2.line(out, (int(x0 - 0.5 * ln * dx), int(y0 - 0.5 * ln * dy)), (int(x1 + 0.5 * ln * dx), int(y1 + 0.5 * ln * dy)), 1, 5)
            neu = dazu
    return out > 0


def lange_teile(maske, laenge_px_karte):
    """Nur Zusammenhaenge, deren Ausdehnung (Kastendiagonale) >= ortsabhaengige Mindestlaenge ist."""
    n, lab, st, cen = cv2.connectedComponentsWithStats(maske.astype(np.uint8), connectivity=8)
    if n <= 1: return maske
    diag = np.hypot(st[:, cv2.CC_STAT_WIDTH], st[:, cv2.CC_STAT_HEIGHT])
    cy = np.clip(cen[:, 1].astype(int), 0, maske.shape[0] - 1); cx = np.clip(cen[:, 0].astype(int), 0, maske.shape[1] - 1)
    ok = diag >= laenge_px_karte[cy, cx]; ok[0] = False
    return ok[lab]


# Messgeraet Strahl-Render (P-O 16.12.2026): RCPARK_STRAHL_GPU=1 -> erster Treffer je Pixel mit tools/strahl_gpu.py (Triton) statt Embree (6 CPU-Faeden).
# Standard AUS bis Nutzerentscheid (Klasse 5 Messgeraetwechsel). Roh weicht der GPU-Kern an Dreieckskanten ab (2-54 Pixel je Bild anderes Dreieck);
# RCPARK_STRAHL_GPU_KANTE (Standard 1) prueft darum jedes Pixel, dessen Dreieck sich von einem 8-Nachbarn unterscheidet oder nahe einer Dreieckskante liegt,, mit Embree nach
# (3-5 % der Pixel, ~0,01 s) -> gemessen bitgleich zu Embree (Doku/projekt/pipeline/planer.md, Verlauf 16.12. P-O GPU-Strahl). Fehler -> LAUT, Embree.
STRAHL_GPU = [os.environ.get("RCPARK_STRAHL_GPU", "0") == "1"]
STRAHL_GPU_KANTE = os.environ.get("RCPARK_STRAHL_GPU_KANTE", "1") != "0"
STRAHL_STAT = dict(gpu=0, embree=0, kante_px=0, px=0)
KANTE_BARY = 1e-4        # baryzentrischer Abstand zur Dreieckskante, unter dem Embree nachrechnet (float32-Kerne: ~1e-7 relativ; 1e-4 = Sicherheitsfaktor 1000, Kosten ~0,1 % Pixel)


def kanten_pixel(fid):
    """Pixel, deren Dreiecksnummer sich von einem 8-Nachbarn unterscheidet (dort weicht ein anderer Strahlkern ab: Strahl auf Dreieckskante; Risse des
    GPU-Kerns laufen als Fehltreffer-Linie entlang exakt getroffener Kanten - Diagonalnachbarn fangen auch Kreuzungen, Test Gitter)."""
    H, W = fid.shape; k = np.zeros((H, W), bool)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        a = (slice(0, H - dy), slice(max(0, -dx), W - max(0, dx))); b = (slice(dy, H), slice(max(0, dx), W - max(0, -dx)))
        d = fid[a] != fid[b]; k[a] |= d; k[b] |= d
    return k


_GPU_LOCK = _threading.Lock()     # Triton/CUDA nie aus zwei Faeden gleichzeitig (Render-Vorlauf + Hauptfaden)


def erster_treffer_bild(ray, mesh, O, D, H, W):
    """Dreiecksnummer je Pixel (H, W), -1 = kein Treffer. Embree (Standard) oder GPU + Embree-Nachpruefung der Kantenpixel (RCPARK_STRAHL_GPU=1)."""
    if STRAHL_GPU[0] and len(O) and np.array_equal(O[0], O[-1]):
        try:
            import strahl_gpu as SG
            with _GPU_LOCK: fid = SG.erster_treffer(O[0], D, np.asarray(mesh.triangles, np.float64)).cpu().numpy().astype(np.int64).reshape(H, W)
            if STRAHL_GPU_KANTE:
                k = kanten_pixel(fid); f1 = fid.ravel(); h = np.flatnonzero(f1 >= 0)
                if len(h):                                                                   # Treffer nahe der Dreieckskante (Gleichstand mit dem Nachbardreieck)
                    T = np.asarray(mesh.triangles, np.float64)[f1[h]]; e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]; Dh = D[h]
                    p = np.cross(Dh, e2); det = (e1 * p).sum(1); det[np.abs(det) < 1e-300] = 1e-300; s = O[0] - T[:, 0]
                    u = (s * p).sum(1) / det; v = (Dh * np.cross(s, e1)).sum(1) / det
                    k.ravel()[h[np.minimum(np.minimum(u, v), 1 - u - v) < KANTE_BARY]] = True
                idx = np.flatnonzero(k.ravel())
                if len(idx): fid.ravel()[idx] = ray.intersects_first(O[idx], D[idx])
                STRAHL_STAT["kante_px"] += len(idx)
            STRAHL_STAT["gpu"] += 1; STRAHL_STAT["px"] += H * W
            return fid
        except Exception as e:                                                               # Speicher/Triton: laut melden, Rest des Laufs Embree
            print(f"  WARNUNG STRAHL_GPU: {type(e).__name__}: {e} -> Embree fuer den Rest des Laufs", flush=True); STRAHL_GPU[0] = False
    STRAHL_STAT["embree"] += 1
    return np.asarray(ray.intersects_first(O, D)).reshape(H, W)


# RENDER-VORLAUF (P-O 16.12.2026): EIN Hilfsfaden laedt Foto (foto_arbeit, JPG-Decode) und rendert Modell + Nachbar-Verdecker fuer die naechsten
# RCPARK_FINDER_VORLAUF Fotos, waehrend der Hauptfaden das aktuelle Foto auswertet. rendern() nimmt das fertige Ergebnis (gleiche Funktion, gleiche Eingaben
# -> bitgleich), sonst rechnet es selbst. 0 = aus (altes Verhalten, Standard bis Messung/Nutzerentscheid). Speicher: ~25 MB je Render (1280 px).
VORLAUF_N = int(os.environ.get("RCPARK_FINDER_VORLAUF", "2") or 0)
_VL = {}; _VL_LOCK = _threading.Lock(); _VL_EX = [None]; VORLAUF_STAT = dict(genommen=0, selbst=0, verworfen=0)


def _vl_key(ray, P0):
    return (id(ray), P0["W"], P0["H"], float(P0["f"]), float(P0["cx"]), float(P0["cy"]))


def vorlauf_anstossen(kams, i, breite, ray, mesh):
    """Hauptfaden vor Foto i: Fotos i..i+VORLAUF_N im Hilfsfaden anstossen (je Foto einmal), Ergebnisse vor i verwerfen."""
    if VORLAUF_N <= 0: return
    if _VL_EX[0] is None:
        from concurrent.futures import ThreadPoolExecutor
        _VL_EX[0] = ThreadPoolExecutor(1, thread_name_prefix="finder_vorlauf")
    with _VL_LOCK:
        for c in [c for c, (j, _) in _VL.items() if j < i]: _VL.pop(c); VORLAUF_STAT["verworfen"] += 1
        for j in range(i, min(len(kams), i + 1 + VORLAUF_N)):
            if id(kams[j]) not in _VL: _VL[id(kams[j])] = (j, _VL_EX[0].submit(_vorlauf_eins, kams[j], breite, ray, mesh))


def _vorlauf_eins(cam, breite, ray, mesh):
    """-> {render-schluessel: Ergebnis} fuer Modell und Nachbar-Verdecker. Fehler -> leer (Hauptfaden rechnet selbst, laut)."""
    out = {}
    try:
        im, P0 = foto_arbeit(cam, breite)
        if im is None: return out
        for r_, m_ in [(ray, mesh)] + ([(NACHBAR["ray"], NACHBAR["mesh"])] if NACHBAR is not None else []):
            out[_vl_key(r_, P0)] = _rendern_rechnen(cam, r_, m_, P0)
    except Exception as e: print(f"  WARNUNG Render-Vorlauf Foto {cam.get('nr')}: {type(e).__name__}: {e} (Hauptfaden rechnet selbst)", flush=True)
    return out


def vorlauf_ende():
    if _VL_EX[0] is not None: _VL_EX[0].shutdown(wait=True); _VL_EX[0] = None
    with _VL_LOCK: VORLAUF_STAT["verworfen"] += len(_VL); _VL.clear()


def rendern(cam, ray, mesh, P0):
    """Strahl-Render: Treffer, Tiefe (z), Normale, Kosinus. P0 = Arbeitskamera (W, H, f, cx, cy). Mit Render-Vorlauf: fertiges Ergebnis des Hilfsfadens."""
    if VORLAUF_N > 0:
        with _VL_LOCK: e = _VL.get(id(cam))
        if e is not None:
            v = e[1].result().pop(_vl_key(ray, P0), None)
            if v is not None: VORLAUF_STAT["genommen"] += 1; return v
        VORLAUF_STAT["selbst"] += 1
    return _rendern_rechnen(cam, ray, mesh, P0)


def _rendern_rechnen(cam, ray, mesh, P0):
    k = cam["k"]; R = cam["R"]; t = np.array(k["t"], float); W, H = P0["W"], P0["H"]
    O, D, Dc = FK.strahlen(R, t, P0["f"], P0["cx"], P0["cy"], W, H)
    fid = erster_treffer_bild(ray, mesh, O, D, H, W); hit = fid >= 0
    Fn = np.asarray(mesh.face_normals); V0 = np.asarray(mesh.triangles[:, 0])
    fh = fid[hit]; Dh = D.reshape(H, W, 3)[hit]; Oh = O[0]
    nn = Fn[fh]; den = (Dh * nn).sum(1); den[np.abs(den) < 1e-9] = 1e-9
    tw = ((V0[fh] - Oh) * nn).sum(1) / den
    dcz = Dc.reshape(H, W, 3)[hit]; depth = np.full((H, W), np.nan, np.float32); depth[hit] = tw * dcz[:, 2] / np.linalg.norm(dcz, axis=1)
    nrm = np.zeros((H, W, 3), np.float32); nrm[hit] = nn * -np.sign(den)[:, None]
    cosv = np.zeros((H, W), np.float32); cosv[hit] = np.abs(den)
    return hit, depth, nrm, cosv, R, t, Oh


def modellkanten(hit, depth, nrm, sprung_rel=0.03, punkte=None, verdeckung=False):
    """Umriss ms, innere Kanten mi (Tiefensprung, Knick > KNICK_GRAD), weiche Knicke mw (> WEICH_GRAD: Facetten einer Rundung koennen im Foto als
    Schattierungslinie erscheinen -> decken eine Fotolinie ab, zaehlen aber nie als 'zu viel').
    Bei bekannten Strahltreffern ist ein Tiefensprung der metrische Abstand des hinteren Treffers von der lokalen Ebene am vorderen Treffer.
    So erzeugt eine zusammenhaengende schraege Wand auch bei grosser Kamera-Tiefenaenderung keinen Sprung.
    verdeckung=True: zusaetzlich mu = VORDERE Seite jedes Tiefensprungs (Verdeckungsumriss eines Bauteils vor einem anderen, AF2) als 4. Rueckgabe."""
    H, W = hit.shape; ms = np.zeros((H, W), bool); mi = np.zeros((H, W), bool); mw = np.zeros((H, W), bool); mu = np.zeros((H, W), bool)
    dz = np.nan_to_num(depth, nan=1e9); ck = math.cos(math.radians(KNICK_GRAD)); cw = math.cos(math.radians(WEICH_GRAD))
    for dy, dx in ((0, 1), (1, 0)):
        a = (slice(0, H - dy), slice(0, W - dx)); b = (slice(dy, H), slice(dx, W))
        ha, hb = hit[a], hit[b]
        ms[a] |= ha & ~hb; ms[b] |= hb & ~ha
        both = ha & hb; da, db = dz[a], dz[b]
        a_vorn = da < db
        if punkte is None:
            spr = both & (np.abs(da - db) > sprung_rel * np.minimum(da, db))
        else:
            delta = punkte[b] - punkte[a]
            abstand_a = -np.einsum("...i,...i->...", delta, nrm[a])
            abstand_b = np.einsum("...i,...i->...", delta, nrm[b])
            spr = both & (np.where(a_vorn, abstand_a, abstand_b) > TOL_M)
        mi[a] |= spr & a_vorn; mi[b] |= spr & ~a_vorn
        if verdeckung: mu[a] |= spr & a_vorn; mu[b] |= spr & ~a_vorn
        kn = both & ~spr & ((nrm[a] * nrm[b]).sum(2) < ck)
        mi[a] |= kn & (da <= db); mi[b] |= kn & (db < da)
        kw = both & ~spr & ((nrm[a] * nrm[b]).sum(2) < cw)
        mw[a] |= kw; mw[b] |= kw
        if punkte is not None and kleinstufe_an():
            # 18.12. (Fleck mg1217 #5 Ortstein-Innenkante Nord): modellierte KLEINSTUFE zwischen parallelen Flaechen (STUFE_MIN_M < Sprung <= TOL_M,
            # Ortstein/Lisene/Sohlbank) - frontal ohne Knick und ohne harten Sprung, also fuer mi unsichtbar. Das Modell HAT dort eine Kante:
            # weiche Kante (deckt die Fotolinie an genau dieser Stelle ab, zaehlt nie als 'zu viel'). Test tools/test_abweichung_kleinstufe.py.
            ks = both & ~spr & ~kw & (np.where(a_vorn, abstand_a, abstand_b) > STUFE_MIN_M)
            mw[a] |= ks & a_vorn; mw[b] |= ks & ~a_vorn
    if verdeckung: return ms, mi & ~ms, mw, mu & ~ms
    return ms, mi & ~ms, mw


def himmel(cam, P0, hdirs):
    sky = FK.himmel_laden(hdirs, cam["nr"], P0["W0"], P0["H0"])
    if sky is None or isinstance(sky, str): return None
    W, H = P0["W"], P0["H"]; sky = cv2.resize(sky.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST)
    if P0["k1"]: sky = cv2.undistort(sky, P0["Km"], np.array([P0["k1"], 0, 0, 0], float), None, P0["Km"])
    sky = sky > 0
    if sky.mean() < 0.005: return None
    return himmel_bereinigen(sky)


def himmel_bereinigen(sky):
    """Himmelsmaske bereinigen wie fotokanten_tor: Nicht-Himmel geoeffnet (5 x 5: Leitungen/duenne Linien weg), es bleiben nur Bloecke, die den unteren
    Bildrand beruehren oder >= 2 % des Bilds gross sind (Bauwerk steht auf dem Boden). 07.12.2026 (AF3, Fleck main1206d#1 Knauf z 52,2): die Oeffnung trennt
    einen KNAUF/eine KUGEL ueber einer duennen Nadel bzw. einem schlanken Hals vom Turm (66 Fotos gesichtet: in 20 die ganze Spitze Himmel, Rohcache dort
    Nicht-Himmel) -> der abgeloeste Block galt als Himmel, das Modell ragte in JEDEM Foto 'in den Himmel' (zuviel_umriss). Jetzt haengen Bloecke wieder an,
    die ueber den UNGEOEFFNETEN Nicht-Himmel hoechstens HIMMEL_BRUECKE (Anteil der Bildgroesse) von einem Bodenblock entfernt sind (Nadel/Hals = kurze
    Bruecke); die duennen Bruecken selbst bleiben Himmel (Leitungen weiter weg, auch wenn sie am Turm haengen). Ein Block auf einer Leitung weiter als die
    Bruecke (Isolator) und freie Flecken (Vogel, Wolkenkante) bleiben Himmel."""
    H, W = sky.shape; roh = (~sky).astype(np.uint8)
    ns = cv2.morphologyEx(roh, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n_, lab_, st_, _ = cv2.connectedComponentsWithStats(ns, connectivity=4)
    unten = set(np.unique(lab_[-2:, :])) | set(np.flatnonzero(st_[:, cv2.CC_STAT_AREA] >= 0.02 * H * W)); unten.discard(0)
    if n_ - 1 > len(unten):
        reich = np.isin(lab_, list(unten)).astype(np.uint8); k3 = np.ones((3, 3), np.uint8)
        for _ in range(int(math.ceil(HIMMEL_BRUECKE * max(H, W)))):                                   # geodaetisch durch den Roh-Nicht-Himmel
            neu = cv2.dilate(reich, k3) & roh
            if np.array_equal(neu, reich): break
            reich = neu
        unten |= set(np.unique(lab_[reich.astype(bool) & (ns > 0)])); unten.discard(0)
    return ~np.isin(lab_, list(unten))


def himmel_veto(sky, seg, segnamen):
    """HIMMEL-VETO (06.12.2026, Befund BL15 Durchfahrt): die Cache-Himmelsmaske (foto_pick.himmel) haelt helle Flaechen fuer Himmel - weisser Putz der
    Durchfahrt, besonnte Nachbarfassade. Am Schwabentor (97 Fotos mit SegFormer) liegt in 16 Fotos > 5 % des Cache-Himmels auf SegFormer-'Bauwerk' weit
    weg von SegFormer-'sky' (113450/113451/153636 in die Durchfahrt: 93-99 %) -> Kamera-Tor 2 verwarf sie ('20 % der Modellpixel auf Himmel'),
    sonst loescht der Scheinhimmel Fotokanten und Messflaeche. Veto nur mit POSITIVEM Beleg: SegFormer-Klasse aus GEBAEUDE UND Abstand zum
    SegFormer-Himmel > HIMMEL_VETO_RAND x Bildgroesse (weicher, grober SegFormer-Rand bleibt beim praezisen Cache). Ohne SegFormer: unveraendert.
    Rueckgabe (Himmel oder None, Zahl der Veto-Pixel oder None)."""
    if sky is None or seg is None or not segnamen: return sky, None
    gid = [k for k, v in segnamen.items() if v in GEBAEUDE]; sid = [k for k, v in segnamen.items() if v == "sky"]
    ss = np.isin(seg, sid); d = cv2.distanceTransform((~ss).astype(np.uint8), cv2.DIST_L2, 5) if ss.any() else np.full(seg.shape, 1e6, np.float32)
    veto = sky & np.isin(seg, gid) & (d > HIMMEL_VETO_RAND * max(seg.shape))
    sky = sky & ~veto
    return (sky if sky.mean() >= 0.005 else None), int(veto.sum())


def innen_probe(befunde, infos, ray, versatz, grundriss=None):
    """INNEN-KENNUNG (06.12.2026, Befund BL15): ein Fleck in einer Durchfahrt/Laube/Durchgang trug den Namen der Aussenseite, in deren Richtung er von der
    Modellmitte liegt. Generisch ohne Zonen/Bauteile: je Befund bis 12 Fleckpunkte, jeder um INNEN_VOR_M zur eigenen Kamera versetzt (freier Raum vor der
    gesehenen Flaeche); Strahlen ans Modell: nach oben UND in mindestens einem Paar entgegengesetzter waagrechter Richtungen (8 Richtungen) ein Treffer
    weiter als INNEN_VOR_M -> Punkt ist ueberdeckt und beidseitig umschlossen = innen. Mehrheit der Punkte innen -> seite 'Innen' (seite_aussen bleibt).
    Ueberhang an der Fassade (Traufe, Erker, Galerie): oben + Wand, aber nach aussen frei -> nicht innen. versatz = Modellrahmen -> Render-Rahmen.
    09.12.2026 (S3, Flecken kurz_20261209_154955 #1/#2/#5: Nord-Galerie hiess 'Innen' - Vordach oben, Galerie-Stirnwaende links/rechts = 'beidseitig
    umschlossen'): mit grundriss (konvexe Huelle xy, Modellrahmen) zaehlt ein Punkt nur als innen, wenn er zusaetzlich >= INNEN_TIEFE_REL x Inkreisradius
    der Huelle waagrecht innerhalb liegt (Durchfahrt mitten im Turm, nicht die Laube/Galerie vor der Fassade)."""
    W8 = np.array([[math.cos(a), math.sin(a), 0.0] for a in np.arange(8) * math.pi / 4])
    dirs = np.vstack([[0.0, 0.0, 1.0], W8])
    for b in befunde:
        P = []
        for x in b.get("_flecken") or []:
            inf = infos.get(x["nr"])
            if inf is None or x.get("P") is None or not len(x["P"]): continue
            C = -inf["R"].T @ inf["t"]; p = np.median(x["P"], 0); d = C - p; nd = np.linalg.norm(d)
            if nd > 1e-6: P.append(p + INNEN_VOR_M * d / nd)
        if not P: continue
        P = np.asarray(P[:12], float); tief = None
        if grundriss is not None:
            hu = np.asarray(grundriss, np.float32).reshape(-1, 1, 2)
            lo_, hi_ = hu.reshape(-1, 2).min(0), hu.reshape(-1, 2).max(0)                  # Inkreisradius der Huelle (Raster 0,25 m)
            gx, gy = np.meshgrid(np.arange(lo_[0], hi_[0], 0.25), np.arange(lo_[1], hi_[1], 0.25))
            r_in = max(1e-6, max(cv2.pointPolygonTest(hu, (float(x_), float(y_)), True) for x_, y_ in zip(gx.ravel(), gy.ravel())))
            tief = np.array([cv2.pointPolygonTest(hu, (float(p_[0]), float(p_[1])), True) for p_ in P]) / r_in
        P = P + versatz
        O = np.repeat(P, len(dirs), 0); D = np.tile(dirs, (len(P), 1))
        loc, ir, _ = ray.intersects_location(O, D, multiple_hits=True)
        tr = np.zeros(len(O), bool)
        if len(ir):
            dist = np.einsum("ij,ij->i", loc - O[ir], D[ir]); ok = dist > INNEN_VOR_M; tr[ir[ok]] = True
        tr = tr.reshape(len(P), len(dirs)); oben = tr[:, 0]; w = tr[:, 1:]
        innen = oben & (w[:, :4] & w[:, 4:]).any(1)
        if tief is not None: innen_alt = int(innen.sum()); innen &= tief >= INNEN_TIEFE_REL
        b["innen_probe"] = dict(punkte=int(len(P)), innen=int(innen.sum()), **({"umschlossen": innen_alt, "tiefe_rel": round(float(np.median(tief)), 2)} if tief is not None else {}))
        if innen.sum() * 2 > len(P):
            b["seite_aussen"] = b["seite"]; b["seite"] = "Innen"
    return befunde


def richtung_3d(P_alle, P, r):
    """Lokale 3D-Richtung je Punkt P (Hauptachse der Fleckpunkte P_alle im Radius r, wie eine Kante im Raum verlaeuft). Gueltig nur, wenn die Punkte
    linienhaft liegen: Querstreuung / Laengsstreuung <= tan(KNICK_GRAD) (dieselbe Grenze, ab der das Modell zwei Flaechen als Knick trennt) und
    >= 5 Nachbarn; sonst NaN (Ecke, Kreuzung, Flaeche - keine Richtung)."""
    from scipy.spatial import cKDTree
    E = np.full((len(P), 3), np.nan, np.float32)
    if len(P_alle) < 5 or not len(P): return E
    Q = P_alle if len(P_alle) <= 2000 else P_alle[np.random.default_rng(2).choice(len(P_alle), 2000, replace=False)]
    k = min(24, len(Q)); d, j = cKDTree(Q).query(P, k=k, distance_upper_bound=r)
    if k == 1: return E
    ok = np.isfinite(d); jj = np.where(ok, j, 0); X = Q[jj].astype(np.float64); w = ok[..., None].astype(np.float64)
    n = ok.sum(1); m = (X * w).sum(1) / np.maximum(n, 1)[:, None]; Xc = (X - m[:, None, :]) * w
    C = np.einsum("nki,nkj->nij", Xc, Xc) / np.maximum(n, 1)[:, None, None]
    lam, vec = np.linalg.eigh(C)
    gut = (n >= 5) & (lam[:, 2] > 1e-12) & (np.sqrt(np.maximum(lam[:, 1], 0) / np.maximum(lam[:, 2], 1e-12)) <= math.tan(math.radians(KNICK_GRAD)))
    E[gut] = vec[gut, :, 2]
    return E


def flecken(maske, wert_m, P3, mpp, teil_m, art, nr, maxn=TEILE_MAX, seg=None, segnamen=None, wd=None, nrm=None, teil_schwere=None):
    """Zusammenhaengende Abweichungspixel (nach Schliessen) -> Flecken mit 3D-Punkten, Flaeche m2, Abweichung m, Teilgroesse.
    Mindestflaeche relativ zum Teil (kleines Teil: (REL_FLECK x Teilgroesse)^2). wd = Modelltiefe - Wolkentiefe je Pixel (Gegenprobe flach/raeumlich).
    Je Stichprobenpunkt P zusaetzlich (06.12., Zerlegung von Sammelflecken AF1): N = Modellnormale (nrm, NaN neben dem Modell), E = lokale 3D-Richtung
    (richtung_3d), A = Abweichung m - daraus zerlegt teilflecken() einen Befund in Teilflecken je Kante/Flaeche."""
    if not maske.any(): return []
    k = np.ones((5, 5), np.uint8)
    zu = cv2.morphologyEx(maske.astype(np.uint8), cv2.MORPH_CLOSE, k) | maske.astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(zu, connectivity=8)
    out = []; rng = np.random.default_rng(0)
    ys, xs = np.nonzero(maske); L = lab[ys, xs]
    o = np.argsort(L, kind="stable"); ys, xs, L = ys[o], xs[o], L[o]; cut = np.flatnonzero(np.diff(L)) + 1
    for yy, xx in zip(np.split(ys, cut), np.split(xs, cut)):
        if len(yy) < 6: continue
        linie = art.endswith("kante") or art in ARTEN_BU
        fl = float((mpp[yy, xx] ** 2).sum()) * (3.0 if linie else 1.0)   # Kantenfleck: Linienpixel x ~3 px Breite
        tl = float(np.nanmedian(teil_m[yy, xx]))
        if fl < (min(MIN_FLECK_M2, (REL_FLECK * tl) ** 2) if np.isfinite(tl) and tl > 0 else MIN_FLECK_M2): continue
        wm = None
        if wd is not None:
            w_ = wd[yy, xx]; w_ = w_[np.isfinite(w_)]
            if len(w_) >= 0.5 * len(yy): wm = float(np.median(w_))
        P = P3[yy, xx]; ok = np.isfinite(P).all(1)
        if ok.sum() < 4: continue
        yy, xx, P = yy[ok], xx[ok], P[ok]
        sel = rng.choice(len(P), min(300, len(P)), replace=False); sel_uv = rng.choice(len(P), min(150, len(P)), replace=False)
        lo, hi = np.percentile(P, 5, axis=0), np.percentile(P, 95, axis=0)
        N_ = np.full((len(sel), 3), np.nan, np.float32)
        if nrm is not None:
            N_ = nrm[yy[sel], xx[sel]].astype(np.float32); N_[np.linalg.norm(N_, axis=1) < 0.5] = np.nan
        out.append(dict(nr=nr, art=art, P=P[sel].astype(np.float32), c=np.median(P, 0), aus_m=float(np.linalg.norm(hi - lo)), fl_m2=fl,
                        N=N_, E=richtung_3d(P, P[sel], 0.5 * BUENDEL_M) if linie else np.full((len(sel), 3), np.nan, np.float32),
                        A=wert_m[yy[sel], xx[sel]].astype(np.float32),
                        abw_m=float(np.median(wert_m[yy, xx])), teil_m=float(np.median((teil_m if teil_schwere is None else teil_schwere)[yy, xx])),
                        box=[int(xx.min()), int(yy.min()), int(xx.max()), int(yy.max())], n_px=int(len(yy)),
                        uv=np.stack([xx[sel_uv] + 0.5, yy[sel_uv] + 0.5], 1).astype(np.float32), wolke_m=wm,
                        klassen=({segnamen.get(int(k_), str(k_)): int(c_) for k_, c_ in zip(*np.unique(seg[yy, xx], return_counts=True))} if seg is not None and segnamen else {})))
    out.sort(key=lambda d: -d["fl_m2"])
    return out[:maxn]


def teil_nachbar(tm, mpp, hit):
    """(08.12.2026, Finder-Luecke Treppentuermchen-Anschlussdach) Teilgroesse fuer die SCHWERE einer fehlenden Kante = kleinstes Modellteil im Umkreis
    NACHBAR_M (Minimum-Filter). Eine fehlende VERBINDUNG zwischen zwei Koerpern (Anschlussdach Rundturm -> Turmwand, Kehle, Steg) liegt im Modell auf der
    grossen Wand (Teil ~20 m): rel und Teilanteil gingen gegen 0, die Schwere blieb < 0,5 trotz Quote 0,88 und 0,5 m Abweichung (Rang tief in der Liste).
    Massgeblich ist das kleinere der beiden verbundenen Teile. Nur Schwere, nicht Mindestfleck (keine neuen Kleinflecken)."""
    m_ = float(np.median(mpp[hit])) if hit.any() else 0.0
    if not np.isfinite(m_) or m_ <= 0: return tm
    r = int(min(60, max(1, round(NACHBAR_M / m_))))
    t_ = np.where(np.isfinite(tm), tm, np.float32(1e6)).astype(np.float32)
    import morph_gpu                                                                     # B6 10.12.: Minimum-Filter auf der GPU, bitgleich (test_morph_gpu.py)
    return morph_gpu.erode(t_, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)), "RCPARK_TEILNACHBAR_GPU", "teil_nachbar").astype(np.float32)


def teilgroesse(hit, ms, mi, mpp):
    """Ohne Zonen: von Modellkanten begrenzte Modellflaechen (Zusammenhang hit & ~Kante) -> je Pixel Kastendiagonale in Metern."""
    reg = hit & ~cv2.dilate((ms | mi).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    n, lab, st, cen = cv2.connectedComponentsWithStats(reg.astype(np.uint8), connectivity=4)
    diag = np.hypot(st[:, cv2.CC_STAT_WIDTH], st[:, cv2.CC_STAT_HEIGHT]).astype(np.float32)
    med = np.zeros(n, np.float32)
    ys, xs = np.nonzero(reg)
    if len(ys): med = np.bincount(lab[ys, xs], mpp[ys, xs], minlength=n) / np.maximum(1, np.bincount(lab[ys, xs], minlength=n))
    tm = (diag * med)[lab].astype(np.float32); tm[~reg] = np.nan
    # Kantenpixel/Leerpixel bekommen die Teilgroesse der naechsten Flaeche
    _, lb = cv2.distanceTransformWithLabels((~reg).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ry, rx = np.nonzero(reg); m = np.zeros(lb.max() + 1, np.float32); m[lb[ry, rx]] = tm[ry, rx]
    return m[lb]


def umriss_tiefen_veto(fu, zf, zvoll):
    """TIEFEN-GEGENPROBE fuer fehlt_umriss (Fleck 1204j#1, 05.12.2026): 'Bauwerk am Himmel, Modell leer' sieht nur 2D - die ferne Stadtsilhouette am
    Horizont oder ein Nachbarhaus vor dem Turm liegen im Foto im Band um den Modellumriss und sind SegFormer-'building'. Ein fehlendes Teil des Objekts
    steht aber in der Tiefe des Modells (angebaut). Liegt die Fotowolke an dem Pixel mehr als UMRISS_BAND_M (relativ: 25 % der Tiefe) vor ODER hinter
    der Tiefe des naechsten Modellpixels, ist es fremdes Bauwerk -> kein Fleck. Ohne Wolke am Pixel (inf/nan) bleibt der Fleck (kein Freispruch).
    Wolke nur Lage-Veto (Gegenprobe), nie Quelle einer Form. Rueckgabe (fu ohne fremde Pixel, Zahl der verworfenen Pixel)."""
    if zf is None: return fu, None
    tol = np.maximum(UMRISS_BAND_M, 0.25 * zvoll)
    with np.errstate(invalid="ignore"):
        fremd = fu & np.isfinite(zf) & (zf > 0) & (np.abs(zf - zvoll) > tol)
    return fu & ~fremd, int(fremd.sum())


# ---------------------------------------------------------------- Messung je Foto
def nachbarn_laden(obj, quelle=None):
    """NACHBAR-VERDECKER (09.12.2026, Finder-Fleck kurz_20261209_142513 #1/#2 'versetzt' Nord-Galerie): Kameras weit oben in der Strassenzeile sehen den
    Vorbau zum Teil HINTER den Nachbarhaeusern der Zeile; die objekteigene Fotowolke (VERD) kennt diese Haeuser nicht (0-3 Punkte je m2 im Grundriss davor),
    also zaehlten ihre Traufen, Fallrohre und Fachwerkkanten als fehlt_kante AUF dem Modell (commons_orig2__015: Turm zu 98 % hinter Haeusern, trotzdem gemessen).
    Verdecker = die anderen LoD2-Gebaeude im Umkreis (fassade_ortho.nachbarn_netz, dieselbe Quelle wie die Wandbild-Entzerrung) - NUR Sichtbarkeit:
    ein Modellpixel hinter einem Nachbarn zaehlt nicht, die Form des Modells kommt nie daher. quelle: None = objekt.json 'lod2', Pfad = Netz im Modellrahmen (m),
    'aus' = keiner. -> (trimesh oder None, beschreibung); ohne Nachbarn mit Grund (nie still)."""
    if quelle == "aus": return None, "aus (--nachbarn aus)"
    if quelle:
        import trimesh
        m = trimesh.load(quelle, force="mesh"); return (m, f"Netz {quelle}") if len(m.faces) else (None, f"Netz {quelle} leer")
    l2 = obj.get("lod2") or {}
    if not (l2.get("gml") and l2.get("id") and obj.get("rahmen")): return None, "kein LoD2 in objekt.json (lod2.gml/id, rahmen) - Nachbar-Verdeckung nicht geprueft"
    if not os.path.exists(l2["gml"]): return None, f"LoD2-Datei fehlt: {l2['gml']} - Nachbar-Verdeckung nicht geprueft"
    import fassade_ortho as FO
    nb, ng = FO.nachbarn_netz(obj)
    return (nb, f"LoD2-Nachbarn {ng} Gebaeude ({os.path.basename(l2['gml'])})") if nb is not None else (None, "LoD2 ohne Nachbargebaeude im Umkreis")


def nachbar_maske(cam, P0, hit, depth, zvoll):
    """Modellpixel, vor denen ein Nachbargebaeude (NACHBAR) mehr als NACHBAR_BAND_M naeher steht, plus Saum NACHBAR_RAND_M (in Pixeln an der Modelltiefe).
    Neben dem Modell (zvoll = Tiefe des naechsten Modellpixels) ebenso, aber NUR wenn der Nachbar DAVOR steht: was dort in Modelltiefe fehlen koennte, waere
    hinter ihm unsichtbar; steht er dahinter, kann das Foto dort einen fehlenden eigenen Teil zeigen (LoD2 ist kein Beleg, was davor ist) -> bleibt gemessen.
    KAMERA UNTER EINEM LoD2-DACH (senkrechter Strahl nach oben trifft einen Nachbarn): das Foto wurde dort aufgenommen, wo LoD2 ein Haus hat - LoD2
    oder Pose stimmt hier nicht, die Verdeckung waere erfunden (Lauf eckq_finder_1209: Video LMS3Va6psfY vf_002-017, od_03, commons_054 -> bis 735 000 px
    'verdeckt', das Kamera-Tor wurde blind) -> None, gezaehlt in NACHBAR_UNTER_DACH. Foto schlaegt LoD2.
    -> bool (H, W) oder None ohne Nachbar-Verdecker."""
    if NACHBAR is None: return None
    C = -np.asarray(cam["R"], float).T @ np.asarray(cam["k"]["t"], float)
    if len(NACHBAR["ray"].intersects_location([C], [np.eye(3)[2]])[0]):                        # senkrecht nach oben
        NACHBAR_UNTER_DACH.add(cam["nr"]); return None
    hn, dn = rendern(cam, NACHBAR["ray"], NACHBAR["mesh"], P0)[:2]
    dn_ = np.nan_to_num(dn, nan=np.inf)
    vd = hn & (dn_ < np.where(hit, np.nan_to_num(depth, nan=-np.inf), zvoll) - NACHBAR_BAND_M)
    if not vd.any(): return vd
    r = int(np.clip(round(NACHBAR_RAND_M * P0["f"] / float(np.median(zvoll[vd]))), 1, 40))
    return cv2.dilate(vd.astype(np.uint8), np.ones((2 * r + 1, 2 * r + 1), np.uint8)).astype(bool)


KAM_EIGEN = "eigen"    # foto_messen(kam_px_fest=KAM_EIGEN): Kamerarauschen am eigenen Modellumriss messen (ungepaart, Standard)


def foto_messen(cam, mesh, ray, hdirs, seg_dir, segnamen, breite, kam_px_fest=KAM_EIGEN, modellbild_an=True):
    """kam_px_fest (10.12.2026, Planschritt S2, Kurzketten 030824 -> 040357: kam_px von commons_orig2__054 3,0 -> 2,8 px nur durch die Haube, zuviel_umriss
    an der Westecke 250 -> 306 px bei gleicher Geometrie): GEPAARTE Vergleiche messen alle Staende mit DEMSELBEN Kamerarauschen (float, oder None = Rueckfall
    1,5 px wie ohne Himmelsumriss) - sonst koppelt die Toleranz je Foto entfernte Stellen an jede Umrissaenderung. Standard KAM_EIGEN = ungepaart wie bisher.
    Gemessenes eigenes Rauschen steht immer in info['kam_px_eigen'], das benutzte in info['kam_px']."""
    im, P0 = foto_arbeit(cam, breite)
    if im is None: return None, "Foto nicht lesbar"
    W, H = P0["W"], P0["H"]; f = P0["f"]
    hit, depth, nrm, cosv, R, t, C = rendern(cam, ray, mesh, P0)
    if hit.sum() < 3000: return None, "Modell kaum im Bild"
    rb = max(4, int(0.012 * max(W, H)))                                                    # Bildrand + Entzerrungsrand
    rand = cv2.dilate((cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) == 0).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    rand[:rb, :] = rand[-rb:, :] = True; rand[:, :rb] = rand[:, -rb:] = True
    # Meter je Pixel (am Modell; neben dem Modell = naechster Modellpixel)
    d_, lb = cv2.distanceTransformWithLabels((~hit).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    hy, hx = np.nonzero(hit); ztab = np.zeros(lb.max() + 1, np.float32); ztab[lb[hy, hx]] = depth[hy, hx]
    zvoll = np.where(hit, depth, ztab[lb]).astype(np.float32); mpp = zvoll / f
    # 3D je Pixel aus Tiefe (auch neben dem Modell: Tiefe des naechsten Modellpixels) - Modellrahmen
    u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    Xc = np.stack([(u - P0["cx"]) / f * zvoll, (v - P0["cy"]) / f * zvoll, zvoll], -1).astype(np.float32)
    P3 = ((Xc - t.astype(np.float32)) @ R.astype(np.float32))                     # R^T (Xc - t)
    ms, mi, mw, mu = modellkanten(hit, depth, nrm, punkte=P3, verdeckung=True)
    # Foto-Seite
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    sky = himmel(cam, P0, hdirs)
    seg = cv2.imread(os.path.join(seg_dir, cam["nr"] + ".png"), cv2.IMREAD_GRAYSCALE) if seg_dir else None
    if seg is not None and seg.shape != (H, W): seg = cv2.resize(seg, (W, H), interpolation=cv2.INTER_NEAREST)
    sky, veto_px = himmel_veto(sky, seg, segnamen)
    if seg is not None:
        sid = [k for k, v in segnamen.items() if v in STOER]; gid = [k for k, v in segnamen.items() if v in GEBAEUDE]
        stoer = cv2.dilate(np.isin(seg, sid).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool); geb = np.isin(seg, gid)
    else:
        stoer = np.zeros((H, W), bool); geb = np.ones((H, W), bool)
    if VERD is not None:
        # FREMDVERDECKER (Bruecke, Nachbarhaus, Baum vor dem Bau): Fotowolke steht MEHR als UMRISS_BAND_M vor der Modellflaeche -> Modellpixel verdeckt,
        # zaehlt nicht (wolke_verdeckung.Verdecker, wie teil_fotoform). Naeher davor bleibt Beleg: das kann ein fehlender Anbau/Vorbau sein.
        # Wolke nur Verdeckungs-Gegenprobe, nie Quelle einer Form.
        zl = max(2, int(round(12 * W / 1280.0))); zc = VERD.zkarte(R, t, f, P0["cx"], P0["cy"], W, H, zelle=zl)
        vd = np.asarray(VERD.verdeckt(zc, np.where(hit, depth, np.nan).astype(np.float32), zl, UMRISS_BAND_M, 0.0, 10)) & hit
        stoer = stoer | cv2.dilate(vd.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
        zf = np.asarray(zc.cpu().numpy() if hasattr(zc, "cpu") else zc, np.float32).repeat(zl, 0).repeat(zl, 1)[:H, :W]
        if zf.shape != (H, W): zf = np.pad(zf, ((0, H - zf.shape[0]), (0, W - zf.shape[1])), constant_values=np.nan)
        wd = np.where(hit & np.isfinite(zf) & (zf > 0), depth - zf, np.nan).astype(np.float32)   # > 0: Wolke vor dem Modell
        # Lauf 1130h: vorderste Wolkentiefe je Zelle liegt fast ueberall 0,2-1 m vor dem Modell (Zell-Minimum, Rauschen) -> RELATIV zum Median des Fotos
        if np.isfinite(wd).sum() > 500: wd -= np.nanmedian(wd)
    else: wd = zf = None
    seg_sky =np.isin(seg, [k for k, v in segnamen.items() if v == "sky"]) if seg is not None else None
    nbm = nachbar_maske(cam, P0, hit, depth, zvoll)                                         # 09.12.: Nachbarhaeuser (LoD2) vor dem Modell - nur Sicht, nie Form
    if nbm is not None:
        # FOTO SCHLAEGT LoD2: wo das Foto Himmel zeigt, steht kein Haus davor (Kamera im/hinter einem LoD2-Bau oder Pose falsch, Video LMS3Va6psfY
        # vf_002-017: LoD2 deckte ~300 000 px, das Kamera-Tor (Modell auf Himmel) wurde dadurch blind und liess die Fehlpose durch)
        hm = sky if sky is not None else seg_sky
        if hm is not None and seg_sky is not None: hm = hm | seg_sky
        widerspruch = int((nbm & hm & hit).sum()) if hm is not None else 0       # nur auf dem Modell: Modell auf Foto-Himmel, LoD2 sagt verdeckt
        if hm is not None: nbm = nbm & ~hm
        NACHBAR_PX[cam["nr"]] = int((nbm & hit).sum()); NACHBAR_HIMMEL_PX[cam["nr"]] = widerspruch; stoer = stoer | nbm
    if sky is not None or seg_sky is not None: stoer = stoer | kabel_maske(gray, sky, seg_sky)   # Oberleitungen (Stichprobe 30.11.; unterer Himmel auto12050603#1)
    if ZEITV:   # 06.12. zeitveraenderliche Teile (Fleck auto12051636#2: Zeiger) - Stellung im Foto = Aufnahmezeit, kein Formfehler; Zaehlung in ZEITV_PX
        stoer = stoer | cv2.dilate(zeitv_maske(P3, hit, cam["nr"]).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    fe = (otsu_canny(gray) | chroma_canny(im)) & ~rand & ~stoer
    if sky is not None: fe &= ~cv2.erode(sky.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)   # Wolken/Leitungen im Himmel
    # Kamerarauschen (px) am Himmelsumriss: Modellumriss gegen Himmel -> naechster Fotoumriss
    kam_px = None
    if sky is not None:
        fs = cv2.dilate(sky.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~sky
        dt_fs = cv2.distanceTransform((~fs).astype(np.uint8), cv2.DIST_L2, 5)
        au = ms & cv2.dilate((sky & ~hit).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool) & ~rand
        if au.sum() > 200: kam_px = float(np.median(dt_fs[au]))
    kam_px_eigen = kam_px
    if not (isinstance(kam_px_fest, str) and kam_px_fest == KAM_EIGEN): kam_px = None if kam_px_fest is None else float(kam_px_fest)   # gepaart: Lineal der Referenz
    tol_px =np.maximum(TOL_M / np.maximum(mpp, 1e-4), KAM_FAKTOR * (kam_px if kam_px is not None else 1.5)).astype(np.float32)
    tol_px = np.minimum(tol_px, 0.05 * max(W, H))
    lpx = (MIN_LINIE_M / np.maximum(mpp, 1e-4)).astype(np.float32)
    erg = {a: np.zeros((H, W), bool) for a in arten()}; wert = np.zeros((H, W), np.float32); werte = {}
    sicht = hit & (cosv >= 0.15)
    # (1) fehlt_kante: Strukturlinien des Fotos auf dem Modell ohne richtungsgleiche Modellkante
    me = ms | mi; rme = richtung(me); mew = me | mw
    # ABDECKUNGSKARTE (Coordinator 30.11.: 0 Befunde ist kein Freispruch): je ABD_SCHRITT px ein Modellpunkt mit 'gemessen' (sichtbar, kein Stoerer/Rand/Himmel)
    # und 'Kante' (Foto- oder Modellkante in 2 px) -> spaeter je Element aus elemente.json: messende Fotos, Messflaeche, Kantenpunkte
    s_ = ABD_SCHRITT; sub = hit[::s_, ::s_]
    gem_ = sicht & ~stoer & ~rand & (~sky if sky is not None else True)
    abd = dict(P=P3[::s_, ::s_][sub].astype(np.float32), gem=gem_[::s_, ::s_][sub],
               kante=cv2.dilate((fe | me).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)[::s_, ::s_][sub], a=((mpp[::s_, ::s_][sub] * s_) ** 2).astype(np.float32))
    dtm, _ = richtungs_dt(mew, richtung(mew))
    nah = cv2.dilate(sicht.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~stoer & ~rand
    if sky is not None: nah &= ~sky
    cf = cz = None; kf = None                                                              # Restwert-Komponenten, Kamera-Tor-Grund
    rk_ber = set()                                                                         # Restkarten-Zellen dieses Fotos (n_fotos)
    lin, lang = linien(gray, lpx, nah)
    lin &= nah
    if FLAECHE: abd["q"] = flaechen_helligkeit(im, hit, nrm, mew, gem_)[::s_, ::s_][sub].astype(np.float16)   # ohne Modellkanten (s. Docstring)
    ly, lx = np.nonzero(lin)
    if len(ly):
        bl = (lang[ly, lx] // 22.5).astype(np.int32) % 8; d = dt_gerichtet(ly, lx, bl, dtm)
        cf = float(np.mean(np.minimum(d * mpp[ly, lx], KAPPE_M)))
        restkarte_beitrag(P3[ly, lx], np.minimum(d * mpp[ly, lx], REST_KAPPE_M) * mpp[ly, lx], 0, laenge_m=mpp[ly, lx], beruehrt=rk_ber)
        bad = d > tol_px[ly, lx]; erg["fehlt_kante"][ly[bad], lx[bad]] = True; wert[ly[bad], lx[bad]] = np.minimum(d[bad], 3 * tol_px[ly[bad], lx[bad]]) * mpp[ly[bad], lx[bad]]
        erg["fehlt_kante"] = lange_teile(erg["fehlt_kante"], 0.5 * lpx)
    # (2) zuviel_kante: lange Modellkanten ohne richtungsgleiche Fotokante (Umriss gegen Himmel macht (3))
    dtf, _ = richtungs_dt(fe, richtung(fe))
    mk = lange_teile(me & ~rand, lpx) & ~stoer
    if sky is not None: mk &= ~(ms & cv2.dilate((sky & ~hit).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool))
    my, mx = np.nonzero(mk)
    if len(my):
        bm = (rme[my, mx] // 22.5).astype(np.int32) % 8; d = dt_gerichtet(my, mx, bm, dtf)
        cz = float(np.mean(np.minimum(d * mpp[my, mx], KAPPE_M)))
        restkarte_beitrag(P3[my, mx], np.minimum(d * mpp[my, mx], REST_KAPPE_M) * mpp[my, mx], 2, laenge_m=mpp[my, mx], beruehrt=rk_ber)
        bad = d > tol_px[my, mx]; erg["zuviel_kante"][my[bad], mx[bad]] = True; wert[my[bad], mx[bad]] = np.minimum(d[bad], 3 * tol_px[my[bad], mx[bad]]) * mpp[my[bad], mx[bad]]
        erg["zuviel_kante"] = lange_teile(erg["zuviel_kante"], 0.5 * lpx)
        # KAMERA-TOR: passt die Kamera ueberhaupt? Median-Abstand ALLER langen Modellkanten zur naechsten richtungsgleichen Fotokante (m). Ein falsch
        # registriertes Foto (Modell gedreht/verschoben) erzeugt nur Scheinbefunde; ein Formfehler betrifft nur einen Teil der Kanten (Median bleibt klein).
        kam_m = float(np.median(np.minimum(d, 1e3) * mpp[my, mx]))
        if kam_m > KAM_MAX_M: kf = f"Kamera passt nicht: Median Modellkante->Fotokante {kam_m:.2f} m > {KAM_MAX_M} m"
    else: kam_m = None
    if BOGEN_UMRISS:
        # (2b) fehlt_bogen (AF2): gekruemmte Fotokanten (bogenlinien) auf dem Modell ohne richtungsgleiche Modellkante. Ein grosser Bogen liefert dem LSD
        # auch gerade Stuecke >= MIN_LINIE_M (fehlt_kante); die gehoeren zum Bogen -> fehlt_kante-Pixel auf dem Bogen wandern hierher (EIN Beleg je Bogen,
        # sonst teilen sich zwei Arten die Fotos und keine erreicht MIN_QUOTE; nie doppelt gezaehlt). Ausserhalb von Boegen bleibt fehlt_kante bitgleich.
        bog = bogenlinien(gray, mpp, nah); werte["fehlt_bogen"] = wb = np.zeros((H, W), np.float32)
        by, bx = np.nonzero(bog)
        if len(by):
            d = dt_gerichtet(by, bx, (richtung(bog)[by, bx] // 22.5).astype(np.int32) % 8, dtm)
            bad = d > tol_px[by, bx]; erg["fehlt_bogen"][by[bad], bx[bad]] = True
            wb[by[bad], bx[bad]] = np.minimum(d[bad], 3 * tol_px[by[bad], bx[bad]]) * mpp[by[bad], bx[bad]]
            auf = erg["fehlt_kante"] & cv2.dilate(bog.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
            if auf.any():
                erg["fehlt_bogen"] |= auf; wb[auf] = wert[auf]; erg["fehlt_kante"] = lange_teile(erg["fehlt_kante"] & ~auf, 0.5 * lpx)
            erg["fehlt_bogen"] = lange_teile(erg["fehlt_bogen"], 0.5 * lpx)
        # (2c) umriss_innen (AF2): Verdeckungsumriss (vordere Seite eines Tiefensprungs, Modellumriss nicht gegen Himmel), gemeldet,
        # wenn das Querprofil eine begleitende Fotokante ausserhalb der Toleranz zeigt (umriss_innen_karte; Fugen in Toleranz bestaetigen nicht mehr).
        # Modellumriss (ms) nur, wo dahinter im Foto Bauwerk liegt (SegFormer-Gebaeudeklasse, nicht Himmel/Boden): Fusslinie gegen Strasse bleibt zuviel_kante
        # Echt main1206c (AF2): Eckumriss vor SegFormer-Himmel ausserhalb des Cache-Himmels und die FUSSLINIE (unterster Modellrand = Bodenschnitt, keine
        # Verdeckung) erzeugten Scheinflecken -> beide ausgenommen (Himmel = Cache ODER SegFormer; Fuss = Modellpunkt <= Modellunterkante + 2 x TOL_M).
        hi_ = (sky if sky is not None else np.zeros((H, W), bool)) | (seg_sky if seg_sky is not None else False)
        hinten_geb = cv2.dilate((~hit & geb & ~hi_).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        fuss = hit & (P3[..., 2] <= float(np.nanmin(np.where(hit, P3[..., 2], np.inf))) + 2 * TOL_M)
        um = lange_teile((mu | (ms & hit & hinten_geb)) & ~rand & ~stoer & ~fuss, lpx)
        um &= ~cv2.dilate((hi_ & ~hit).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        # Je Umrissstueck (Komponente von um): zeigt das Querprofil auf >= UI_STUECK_ANTEIL des Stuecks die versetzte Fotokante, ist das ganze Stueck
        # ein VERSETZTER Umriss -> auch seine zuviel_kante-Pixel wandern nach umriss_innen (ein Beleg je Umriss, nie doppelt). Zeigt es keine (erfundener
        # vorstehender Kasten/Gesims vor glatter Wand: Schnelltest zeitveraenderlich Z3 / zerlegen Z1), bleibt es zuviel_kante (wird dort zerlegt).
        zk_ = erg["zuviel_kante"] & cv2.dilate(um.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        ui, du_ = umriss_innen_karte(um, rme, gray, fe, tol_px, mpp, zk_)
        n_um, lab_um = cv2.connectedComponents(um.astype(np.uint8), connectivity=8)
        ant_ = np.bincount(lab_um[ui], minlength=n_um) / np.maximum(np.bincount(lab_um[um], minlength=n_um), 1); ant_[0] = 0
        versetzt_ = cv2.dilate((ant_[lab_um] >= UI_STUECK_ANTEIL).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        zk = zk_ & versetzt_
        wu = (np.minimum(du_, 3 * tol_px) * mpp).astype(np.float32); wu[zk] = wert[zk]
        erg["umriss_innen"] = lange_teile(ui | zk, 0.5 * lpx); werte["umriss_innen"] = wu
        if zk.any(): erg["zuviel_kante"] = lange_teile(erg["zuviel_kante"] & ~zk, 0.5 * lpx)
    if kf is None and kam_px is not None and kam_px * float(np.median(mpp[hit])) > KAM_MAX_M:
        kf = f"Kamera passt nicht: Umriss gegen Himmel Median {kam_px * float(np.median(mpp[hit])):.2f} m > {KAM_MAX_M} m"
    # KAMERA-TOR 2 (Befund 30.11.: Foto 153836 'gut' registriert, Modell im Bild ~20 Grad gekippt, Kantenmedian bestand auf unruhiger Fassade):
    # Anteil der Modellpixel, die im Foto auf Himmel oder Boden fallen (SegFormer/Himmelsmaske). Verdecker (Baum, Auto, Mensch) zaehlen nicht.
    fremd_anteil = None
    if seg is not None:
        fid_ = [k for k, v in segnamen.items() if v in FREMD]
        fremd = np.isin(seg, fid_) | (sky if sky is not None else False)
        fremd_anteil = float((hit & fremd & ~stoer & ~rand).sum()) / max(1, int((hit & ~stoer & ~rand).sum()))
        if kf is None and fremd_anteil > KAM_FREMD_MAX: kf = f"Kamera passt nicht: {fremd_anteil:.0%} der Modellpixel auf Himmel/Boden > {KAM_FREMD_MAX:.0%}"
    if sky is not None:
        fs = cv2.dilate(sky.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~sky
        dt_fs = cv2.distanceTransform((~fs).astype(np.uint8), cv2.DIST_L2, 5)
        # (3) zuviel_umriss: Modell im Foto-Himmel, weiter als Toleranz vom Fotoumriss
        # 07.12. AF3: nur Modellteile, die die Himmelsbereinigung (Oeffnung 5 x 5) im Foto ueberleben koennten - eine Nadel/Stange duenner als das Fenster ist
        # im Foto immer 'Himmel' (himmel_bereinigen), das Modell ragte dort in jedem Foto in den Himmel. GRENZE: so duenne Modellteile misst zuviel_umriss nicht.
        dick = cv2.morphologyEx(hit.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(bool)
        zu = hit & dick & sky & (dt_fs > tol_px) & ~rand
        erg["zuviel_umriss"] = zu; wert[zu] = (dt_fs[zu] * mpp[zu])
        # (4) fehlt_umriss: Bauwerk (Gebaeudeklasse, kein Stoerer) am Himmel, Modell leer, im Band um den Modellumriss, weiter als Toleranz vom Modell
        band = d_ * mpp <= UMRISS_BAND_M
        am_himmel = cv2.dilate(sky.astype(np.uint8), np.ones((1, 1), np.uint8)).astype(bool)
        himmel_nah = cv2.distanceTransform((~am_himmel).astype(np.uint8), cv2.DIST_L2, 5) * mpp <= UMRISS_BAND_M
        # nur bis zur Unterkante des Modells in dieser Bildspalte (+- Band seitlich): Boden/Strasse unter dem Bau ist keine fehlende Form
        unten = np.where(hit.any(0), H - 1 - np.argmax(hit[::-1], axis=0), -1).astype(np.float32)
        bpx = int(np.clip(np.median(UMRISS_BAND_M / mpp[hit]), 3, W // 4))
        unten = cv2.dilate(unten[None, :], np.ones((1, 2 * bpx + 1), np.uint8))[0] if unten.max() >= 0 else unten
        ueber_boden = np.arange(H)[:, None] <= unten[None, :]
        fu_alle = ~hit & ~sky & geb & ~stoer & band & himmel_nah & ueber_boden & ~rand            # ohne Toleranz (stetiger Restwert)
        fu = fu_alle & (d_ > tol_px)
        fu_roh = int(fu.sum())
        a2 = mpp * mpp; umr = ms & ~rand & cv2.dilate((sky & ~hit).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        lu = float(mpp[umr].sum())
        fu_v = umriss_tiefen_veto(fu_alle, zf, zvoll)[0]; zu_x = hit & sky & ~rand
        xor_m = (min(KAPPE_M, float(a2[zu_x].sum() + a2[fu_v].sum()) / lu) if lu > 1.0 else None)
        if lu > 1.0:   # Restkarte: Silhouetten-XOR-Flaeche am Ort (Modell im Himmel / Bauwerk ohne Modell an der Tiefe des naechsten Modellpixels)
            xy = zu_x | fu_v; restkarte_beitrag(P3[xy], a2[xy], 4, beruehrt=rk_ber)
        fu, fu_fremd = umriss_tiefen_veto(fu, zf, zvoll)
        fu = cv2.morphologyEx(fu.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool)
        erg["fehlt_umriss"] = fu; wert[fu] = d_[fu] * mpp[fu]
    else: fu_roh = fu_fremd = xor_m = None
    for key in rk_ber: RESTKARTE[key][5] += 1; RK_FOTOS.setdefault(key, set()).add(cam["nr"])
    if rk_ber: RK_C[cam["nr"]] = np.asarray(C, float).ravel()
    teile = dict(chamfer_fehlt_m=cf, chamfer_zuviel_m=cz, umriss_xor_m=xor_m)
    REST[cam["nr"]] = dict(rest_m=rest_wert(teile), **{k: (round(v, 4) if v is not None else None) for k, v in teile.items()}, kamera_tor=kf, himmel_veto_px=veto_px)
    if kf: return None, kf
    tm = teilgroesse(hit, ms, mi, mpp); tn = teil_nachbar(tm, mpp, hit)
    F = []
    for a in arten(): F += flecken(erg[a], werte.get(a, wert), P3, mpp, tm, a, cam["nr"], seg=seg, segnamen=segnamen, wd=wd, nrm=nrm,
                                   teil_schwere=tn if a in ARTEN_NACHBAR else None)
    info = dict(nr=cam["nr"], W=W, H=H, f=f, cx=P0["cx"], cy=P0["cy"], R=R, t=t, C=C, kam_px=kam_px, kam_px_eigen=kam_px_eigen, kam_m=kam_m, fremd_anteil=fremd_anteil, tol_med_px=float(np.median(tol_px[hit])),
                tiefe=np.where(hit, depth, np.inf).astype(np.float16), stoer=stoer, sky=sky,
                im=cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 88])[1], me=np.packbits(me), erg={a: np.packbits(erg[a]) for a in arten()},
                n_fehlt_umriss_moeglich=bool(sky is not None), abd=abd, fu_roh=fu_roh, fu_fremd=fu_fremd, himmel_veto=veto_px)
    if modellbild_an: info["modell"] = cv2.imencode(".png", modellbild(hit, depth, nrm, me))[1]   # B6 10.12.: nur Sichtbild; Finder-Lineal (AT._finder_masken) braucht es nicht
    if KANTENTIEFE:   # 06.12. BL15: Fotokanten fuer den Tiefen-Sweep (Ziel in allen Bildteilen ohne Himmel/Stoerer, Quelle nur auf glatter Modellflaeche)
        ziel = ~rand & ~stoer & (~sky if sky is not None else np.ones((H, W), bool)); info["kt_tol"] = float(max(KT_TOL_PX, kam_px or 0.0))
        r_ = int(math.ceil(KT_RAND_PX + info["kt_tol"])); nahe_me = cv2.dilate(me.astype(np.uint8), np.ones((2 * r_ + 1, 2 * r_ + 1), np.uint8)).astype(bool)
        # M1 10.12. (Wandbrunnen Sued): Koerper-vor-Flaeche-Quellen meiden nur TIEFENMEHRDEUTIGE Modellkanten (Umriss ms, Tiefensprung mu) - an einem Knick
        # der Flaeche (Quaderrelief, Fugenleiste) ist der Modellpunkt eindeutig. Der Rand um JEDE Modellkante nahm echt 85 % der Brunnenpixel weg.
        vorn_ok = None
        if KOERPER_VORN:
            um_ = cv2.dilate((ms | mu).astype(np.uint8), np.ones((2 * r_ + 1, 2 * r_ + 1), np.uint8)).astype(bool); vorn_ok = ziel & sicht & ~um_
            info["kt_umriss"] = np.packbits(um_)
        info["kt"] = kt_quelle(gray, ziel, ziel & sicht & ~nahe_me, P3, R, t, P0, cam["nr"], vorn_ok=vorn_ok)
    return (F, info), None


# ---------------------------------------------------------------- Flaechenpruefung (Helligkeitsverlauf, ohne Kanten)
def flaechen_helligkeit(im, hit, nrm, kanten, gem):
    """Je Pixel q = log(Helligkeit / Bezug) im linearen Licht (sRGB-Gamma 2,2 entfernt). Bezug = Median der Fotohelligkeit ueber die Pixel DERSELBEN
    Modellflaeche (Zusammenhang ohne Modellkante/weichen Knick) mit GLEICHER Modellnormale (5-Grad-Klasse). Das Modell sagt dort gleiche Helligkeit voraus
    (gleiche Normale, gleiches Licht) - Abweichung = Foto hat dort eine andere Normale (Mulde, Beule) ODER eine andere Farbe. Getrennt wird ueber die Fotos
    (flaeche_normale): Farbe ergibt in JEDEM Licht dasselbe q, eine andere Normale ein q, das mit der Sonne wechselt. Ungueltig (nan): Modellkante (+-2 px), Stoerer,
    Bezugsgruppe < FL_MIN_PX, zu dunkel.
    Gemessen 05.12. (Schwabentor, 60 Fotos): Fotokanten zusaetzlich ausschliessen - alle Canny-Kanten: 0 Befunde (Bruchstein ist ueberall Kante);
    nur lange LSD-Linien: Rauschen sinkt 0,32 -> 0,14, 48 statt 30 Befunde, groesster ein 700-Zellen-Feld ueber die ganze Suedwand (schlechter). Darum nur Modellkanten."""
    H, W = hit.shape
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(np.float32) / 255.0
    lin = np.power(np.clip(g, 1e-3, 1), 2.2)
    reg = hit & gem & ~cv2.dilate(kanten.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    q = np.full((H, W), np.nan, np.float32)
    if reg.sum() < FL_MIN_PX: return q
    _, lab = cv2.connectedComponents(reg.astype(np.uint8), connectivity=4)
    n_ = nrm[reg]; az = np.round(np.degrees(np.arctan2(n_[:, 1], n_[:, 0])) / 5.0).astype(np.int64) % 72
    el = np.round(np.degrees(np.arcsin(np.clip(n_[:, 2], -1, 1))) / 5.0).astype(np.int64) + 18
    key = lab[reg].astype(np.int64) * 10000 + az * 100 + el
    _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    l_ = lin[reg]; o = np.argsort(inv, kind="stable"); cut = np.flatnonzero(np.diff(inv[o])) + 1
    med = np.array([np.median(l_[o][a:b]) for a, b in zip(np.r_[0, cut], np.r_[cut, len(o)])], np.float32)
    ref = med[inv]; ok = (cnt[inv] >= FL_MIN_PX) & (ref > 0.01) & (l_ > 0.003)
    qq = np.full(len(l_), np.nan, np.float32); qq[ok] = np.log(l_[ok] / ref[ok]); q[reg] = qq
    return q


def flaeche_normale(infos, bounds):
    """Befunde art 'flaeche_normale' (ohne Elementliste, ohne Zonen): Modellpunkte aller Fotos (Abdeckungsstichprobe) in FL_VOX-Zellen; je Zelle und Foto
    Median q. Farbe/Material (Albedo) -> q in allen Fotos GLEICH; andere Normale im Foto (Mulde, Beule, Schraege, fehlende Vertiefung) -> q wechselt mit
    der Sonne der Aufnahme. Zelle auffaellig, wenn die robuste Streuung von q ueber >= MIN_FOTOS Fotos > max(FL_STREU_MIN, FL_K x Median-Streuung aller
    Zellen) ist (Rauschband aus demselben Lauf). Gleiches Licht in allen Fotos -> keine Streuung -> kein Befund (unbestimmt, nicht geraten).
    Grenze (ehrlich): Schlagschatten, die das Modell anders wirft als das Bauwerk (fehlendes/zu grosses Vordach) erscheinen ebenfalls - das ist auch eine
    Formabweichung, aber an der Schattenstelle, nicht am Verursacher; Schlagschatten fremder Dinge (Baum, Nachbarhaus) ebenso (Stoerer-Maske greift nur
    fuer SegFormer-Klassen)."""
    pts = []
    for k, inf in infos.items():
        A = inf.get("abd")
        if A is None or "q" not in A: continue
        q = np.asarray(A["q"], np.float32); m = np.isfinite(q)
        if m.sum(): pts.append((k, A["P"][m], q[m]))
    if not pts: return []
    lo = bounds[0] - 1.0
    zelle = {}
    for k, P, q in pts:
        ij = np.floor((P - lo) / FL_VOX).astype(np.int64); key = (ij[:, 0] * 100000 + ij[:, 1]) * 100000 + ij[:, 2]
        o = np.argsort(key, kind="stable"); ks = key[o]; cut = np.flatnonzero(np.diff(ks)) + 1
        for a_, b_ in zip(np.r_[0, cut], np.r_[cut, len(o)]):
            if b_ - a_ < 3: continue
            sel = o[a_:b_]; zelle.setdefault(int(ks[a_]), []).append((k, float(np.median(q[sel])), P[sel].mean(0)))
    stats = {}
    for kk, v in zelle.items():
        if len({x[0] for x in v}) < MIN_FOTOS: continue
        qs = np.array([x[1] for x in v]); st = 1.4826 * float(np.median(np.abs(qs - np.median(qs))))
        stats[kk] = (st, v)
    if not stats: return []
    s0 = float(np.median([v[0] for v in stats.values()])); schw = max(FL_STREU_MIN, FL_K * s0)
    auff = {kk for kk, (st, _) in stats.items() if st > schw}
    befunde = []; gesehen = set()
    def ijk(kk): return kk // 10**10, (kk // 100000) % 100000, kk % 100000
    def kk_(i, j, l): return (i * 100000 + j) * 100000 + l
    for s_ in sorted(auff):
        if s_ in gesehen: continue
        gr = [s_]; gesehen.add(s_); oi = 0
        while oi < len(gr):
            i, j, l = ijk(gr[oi]); oi += 1
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    for dl in (-1, 0, 1):
                        n_ = kk_(i + di, j + dj, l + dl)
                        if n_ in auff and n_ not in gesehen: gesehen.add(n_); gr.append(n_)
        if len(gr) < FL_MIN_ZELLEN: continue
        P = np.array([x[2] for g_ in gr for x in stats[g_][1]]); fotos = sorted({x[0] for g_ in gr for x in stats[g_][1]})
        st = float(np.median([stats[g_][0] for g_ in gr])); fl = len(gr) * FL_VOX ** 2
        lo_, hi_ = np.percentile(P, 5, axis=0), np.percentile(P, 95, axis=0)
        schwere = math.sqrt(fl) * min(1.0, st / (2 * schw)) * 2.0
        fl_bild = []                                                                          # Bildkasten je Foto (befund_bild: Foto | Modell | Ueberlagerung)
        ecken = np.array([[x, y, z] for x in (lo_[0], hi_[0]) for y in (lo_[1], hi_[1]) for z in (lo_[2], hi_[2])])
        for nr in fotos:
            inf = infos[nr]; Ec = ecken @ inf["R"].T + inf["t"]
            if (Ec[:, 2] <= 1).any(): continue
            uu = inf["f"] * Ec[:, 0] / Ec[:, 2] + inf["cx"]; vv = inf["f"] * Ec[:, 1] / Ec[:, 2] + inf["cy"]
            bx = [int(np.clip(uu.min(), 0, inf["W"] - 1)), int(np.clip(vv.min(), 0, inf["H"] - 1)), int(np.clip(uu.max(), 0, inf["W"] - 1)), int(np.clip(vv.max(), 0, inf["H"] - 1))]
            fl_bild.append(dict(nr=nr, box=bx, fl_m2=float((bx[2] - bx[0]) * (bx[3] - bx[1]))))
        befunde.append(dict(art="flaeche_normale", fotos=fotos, n_fotos=len(fotos), n_sichtbar=len(fotos), quote=1.0, mitte=np.round(np.median(P, 0), 2).tolist(),
                            duenn=False, wolke_m=None, flach=False, foto_klassen={}, kasten=[np.round(lo_, 2).tolist(), np.round(hi_, 2).tolist()],
                            flaeche_m2=round(fl, 3), ausdehnung_m=round(float(np.linalg.norm(hi_ - lo_)) + FL_VOX, 2), abweichung_m=None, teilgroesse_m=None,
                            rel_teil=None, streuung_q=round(st, 3), schwelle_q=round(schw, 3), rauschen_q=round(s0, 3), n_zellen=len(gr),
                            schwere=round(float(schwere), 3), _flecken=fl_bild))
    befunde.sort(key=lambda b: -b["schwere"])
    return befunde

def modellbild(hit, depth, nrm, kanten):
    """Sichtbeleg: auch parallele Vorder- und Rueckflaechen sichtbar machen."""
    from seiten_audit import tiefen_streiflicht

    sh = np.full(hit.shape, 235, np.uint8)
    licht = np.array([0.35, -0.45, 0.82], np.float32)
    licht /= np.linalg.norm(licht)
    val = np.clip(np.abs(nrm @ licht), 0, 1)
    sh[hit] = (60 + 180 * val[hit]).astype(np.uint8)
    sh = tiefen_streiflicht(sh, np.where(hit, depth, np.nan), sprung_max=np.inf)
    sh[kanten] = 30
    return sh


# ---------------------------------------------------------------- Buendeln ueber Fotos
def sichtbar(P, info, tol_rel=0.04):
    """Anteil der 3D-Punkte, die in diesem Foto im Bild, nicht verdeckt (Modelltiefe ~ Punkttiefe oder leer) und nicht im Stoerer liegen."""
    Xc = P @ info["R"].T + info["t"]; z = Xc[:, 2]; ok = z > 1
    u = np.round(info["f"] * Xc[:, 0] / np.where(ok, z, 1) + info["cx"]).astype(int); v = np.round(info["f"] * Xc[:, 1] / np.where(ok, z, 1) + info["cy"]).astype(int)
    ok &= (u >= 4) & (u < info["W"] - 4) & (v >= 4) & (v < info["H"] - 4)
    if not ok.any(): return 0.0
    uu, vv, zz = u[ok], v[ok], z[ok]; dm = info["tiefe"][vv, uu].astype(np.float32)
    vis = (dm >= zz - np.maximum(0.3, tol_rel * zz)) & ~info["stoer"][vv, uu]
    return float(vis.sum()) / len(P)


def _strahl_punkte(f, inf, lo, hi, schritt):
    """Punkte entlang der Sehstrahlen der Fleckpixel (nur im Kasten lo..hi) - fuer Flecken neben dem Modell (keine Modelltiefe)."""
    R = inf["R"]; t = inf["t"]; C = -R.T @ t
    d = np.stack([(f["uv"][:, 0] - inf["cx"]) / inf["f"], (f["uv"][:, 1] - inf["cy"]) / inf["f"], np.ones(len(f["uv"]))], 1) @ R
    d /= np.linalg.norm(d, axis=1, keepdims=True); dd = np.where(np.abs(d) < 1e-9, 1e-9, d)
    t0 = np.max(np.minimum((lo - C) / dd, (hi - C) / dd), 1); t1 = np.min(np.maximum((lo - C) / dd, (hi - C) / dd), 1)
    out = [C + np.arange(max(t0[j], 0), t1[j], schritt)[:, None] * d[j] for j in np.flatnonzero(t1 > np.maximum(t0, 0))]
    return np.concatenate(out) if out else np.zeros((0, 3))


def himmel_stimmen(P, infos, rand_px=2):
    """Je 3D-Punkt: Zahl der Fotos, in denen er im Bild, nicht hinter dem Modell und klar im Foto-HIMMEL liegt (Himmelsmaske um rand_px erodiert)."""
    n = np.zeros(len(P), np.int32)
    for inf in infos.values():
        sky = inf.get("sky")
        if sky is None: continue
        Xc = P @ inf["R"].T + inf["t"]; z = Xc[:, 2]; ok = z > 1; zs = np.where(ok, z, 1)
        u = np.round(inf["f"] * Xc[:, 0] / zs + inf["cx"]).astype(int); v = np.round(inf["f"] * Xc[:, 1] / zs + inf["cy"]).astype(int)
        ok &= (u >= 0) & (u < inf["W"]) & (v >= 0) & (v < inf["H"])
        if not ok.any(): continue
        se = inf.get("_sky_er")
        if se is None: se = inf["_sky_er"] = cv2.erode(sky.astype(np.uint8), np.ones((2 * rand_px + 1,) * 2, np.uint8)).astype(bool)
        j = np.flatnonzero(ok); vor = inf["tiefe"][v[j], u[j]].astype(np.float32) >= z[j] - 0.3          # Modell nicht davor
        n[j] += (se[v[j], u[j]] & vor).astype(np.int32)
    return n


def voxel_gruppen(Fs, infos, bounds, strahl):
    """KONSENS-BUENDELUNG (gegen Verkettung): jeder Fleck traegt seine 3D-Punkte (strahl=True: Punkte entlang der Sehstrahlen, wie Space Carving)
    in Voxel der Kantenlaenge BUENDEL_M / 2 ein. Nur Voxel, die Flecken aus >= MIN_FOTOS verschiedenen Fotos enthalten, zaehlen; zusammenhaengende
    Konsens-Voxel = eine Gruppe. Ein Fleck, der nur in Einzelfoto-Voxeln liegt, verbindet nichts. Rueckgabe Liste (Fleck-Indizes, Anteil je Fleck
    im Konsens, Voxelmitten)."""
    from scipy import ndimage
    vox = 0.5 * BUENDEL_M; lo = bounds[0] - UMRISS_BAND_M; hi = bounds[1] + UMRISS_BAND_M
    lo[2] = bounds[0][2]                                                                     # nie unter dem Fuss des Modells (Boden)
    n = np.ceil((hi - lo) / vox).astype(int)
    nrs = sorted({f["nr"] for f in Fs}); ni = {k: i for i, k in enumerate(nrs)}; L = []; B = []; Fo = []
    for bi, f in enumerate(Fs):
        X = _strahl_punkte(f, infos[f["nr"]], lo, hi, 0.5 * vox) if strahl else f["P"]
        if not len(X): continue
        k = np.unique(np.ravel_multi_index(np.clip(((X - lo) / vox).astype(int), 0, n - 1).T, n))
        L.append(k); B.append(np.full(len(k), bi)); Fo.append(np.full(len(k), ni[f["nr"]]))
    if not L: return []
    L = np.concatenate(L); B = np.concatenate(B); Fo = np.concatenate(Fo)
    up = np.unique(np.c_[L, Fo], axis=0); cnt = np.bincount(up[:, 0], minlength=int(np.prod(n)))
    ok = cnt >= MIN_FOTOS
    if strahl and ok.any():
        # RAUMSCHNITT-GEGENPROBE (Fleck 1204j#1, 05.12.2026): ein fehlt_umriss-Voxel ist erst belegt, wenn die Fotos, die ihn sehen, dort mehrheitlich
        # KEINEN Himmel zeigen (Space Carving: Himmel am Voxel = dort ist nichts). Ohne sie kreuzen sich die Strahlen der fernen Stadtsilhouette aus
        # 54 Kameras zufaellig zu je >= 3 im Band um das Modell -> Scheingruppe 35 m ueber Turm und Nachbarschaft.
        ix = np.flatnonzero(ok); Pv = lo + (np.array(np.unravel_index(ix, n)).T + 0.5) * vox
        ok[ix] = cnt[ix] >= CARVE_QUOTE * (cnt[ix] + himmel_stimmen(Pv, infos))
    if not strahl:
        # DUENN GESEHEN (Durchgang, Innenraum, Rueckseite): Zahl der MESSENDEN Fotos je Voxel aus der Abdeckungskarte (gemessene Modellpunkte, je Foto
        # um 1 Voxel geweitet). Sehen hoechstens MIN_FOTOS Fotos die Stelle, reichen MIN_FOTOS_DUENN Fotos (Quote/Schwere-Abschlag in gruppe_werten).
        seh = np.zeros(int(np.prod(n)), np.int16)
        for inf in infos.values():
            A = inf.get("abd")
            if A is None or not A["gem"].any(): continue
            occ = np.zeros(int(np.prod(n)), bool)
            occ[np.ravel_multi_index(np.clip(((A["P"][A["gem"]] - lo) / vox).astype(int), 0, n - 1).T, n)] = True
            seh += ndimage.binary_dilation(occ.reshape(n), np.ones((3, 3, 3), bool)).ravel()
        ok |= (cnt >= MIN_FOTOS_DUENN) & (seh > 0) & (seh <= MIN_FOTOS)
    if strahl:
        # Bei Space-Carving-Strahlen entsteht der Raumkonsens absichtlich aus der gemeinsamen Sichtbarkeit.
        lab, k = ndimage.label(ok.reshape(n), structure=np.ones((3, 3, 3))); lab = lab.ravel()
    else:
        # Kanten-/Flaechenflecken duerfen Nachbarvoxel nur dann verbinden, wenn dieselbe zusammenhaengende
        # Fotokomponente beide belegt. Reine 26-Nachbarschaft verkettet sonst getrennte Befunde, sobald ihre
        # Voxel zufaellig aneinanderliegen (z. B. Turm und Nachbarfassade). Getrennte Fotokomponenten koennen
        # sich weiterhin ueber ein von >= MIN_FOTOS bestaetigtes gemeinsames Voxel vereinigen.
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        aktiv = np.flatnonzero(ok)
        lab = np.zeros(int(np.prod(n)), np.int32)
        if len(aktiv):
            knoten = np.full(int(np.prod(n)), -1, np.int32); knoten[aktiv] = np.arange(len(aktiv), dtype=np.int32)
            coords_all = np.array(np.unravel_index(aktiv, n)).T
            kanten = []
            # 13 positive directions enumerate every 26-neighbor pair once.
            richtungen = [(a, b, c) for a in range(-1, 2) for b in range(-1, 2) for c in range(-1, 2)
                          if (a, b, c) != (0, 0, 0) and (a, b, c) > (0, 0, 0)]
            for bi in range(len(Fs)):
                kv = np.unique(L[B == bi]); kv = kv[ok[kv]]
                if len(kv) < 2: continue
                xyz = np.array(np.unravel_index(kv, n)).T
                kv_set = set(kv.tolist())
                for off in richtungen:
                    q = xyz + np.asarray(off)
                    valid = np.all((q >= 0) & (q < n), axis=1)
                    if not valid.any(): continue
                    src = kv[valid]; dst = np.ravel_multi_index(q[valid].T, n)
                    hit = np.fromiter((int(v) in kv_set for v in dst), dtype=bool, count=len(dst))
                    if hit.any(): kanten.append(np.stack([src[hit], dst[hit]], axis=1))
            if kanten:
                e = np.unique(np.concatenate(kanten), axis=0)
                r, c = knoten[e[:, 0]], knoten[e[:, 1]]
                ok_e = (r >= 0) & (c >= 0)
                adj = coo_matrix((np.ones(int(ok_e.sum()) * 2, np.uint8),
                                  (np.r_[r[ok_e], c[ok_e]], np.r_[c[ok_e], r[ok_e]])),
                                 shape=(len(aktiv), len(aktiv))).tocsr()
                k, komponent = connected_components(adj, directed=False, return_labels=True)
            else:
                k = len(aktiv); komponent = np.arange(k, dtype=np.int32)
            lab[aktiv] = komponent + 1
        else: k = 0
    gl = lab[L]; alle = np.bincount(B, minlength=len(Fs)); out = []
    for g in range(1, k + 1):
        s = gl == g; vx = np.unique(L[s])
        bl, nb = np.unique(B[s], return_counts=True)
        P = lo + (np.array(np.unravel_index(vx, n)).T + 0.5) * vox
        out.append((bl.tolist(), (nb / np.maximum(1, alle[bl])).tolist(), P.astype(np.float32)))
    return out


def buendeln(alle, infos, bounds, grundriss=None):
    """grundriss = konvexe Huelle des Modells in xy (n x 2, Modellrahmen) fuer die Fremdgebaeude-Probe; None = Kasten aus bounds."""
    if grundriss is None:
        (x0, y0), (x1, y1) = bounds[0][:2], bounds[1][:2]; grundriss = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)
    befunde = []
    for art in arten():
        Fs = [f for f in alle if f["art"] == art]
        for bl, ant, P in (voxel_gruppen(Fs, infos, bounds.copy(), strahl=(art == "fehlt_umriss")) if Fs else []):
            for b in gruppe_werten(art, [Fs[i] for i in bl], ant, P, infos, grundriss):
                befunde += teilflecken(b, P, sammel=f"S{len(befunde) + 1}")
    return versetzt_zusammen(befunde)


def _hauptachse(V, w=None):
    """Vorzeichenfreie Hauptrichtung einer Menge Einheitsvektoren (Eigenvektor der gewichteten Summe v v^T); None ohne gueltige Vektoren."""
    ok = np.isfinite(V).all(1)
    if not ok.any(): return None
    V = V[ok].astype(np.float64); w = np.ones(len(V)) if w is None else np.asarray(w, float)[ok]
    return np.linalg.eigh(np.einsum("n,ni,nj->ij", w, V, V))[1][:, 2]


def teilflecken(b, P_gruppe, sammel="S"):
    """SAMMELFLECK ZERLEGEN (06.12.2026, Befund AF1 + Fleck auto12051636#2: ein 10,6-m-zuviel_kante verkettete Ziffernring, Traufband, Zeigerzone,
    Kaesten und Turmecke). URSACHE der Verkettung: voxel_gruppen verbindet zwei Konsens-Voxel, wenn EINE zusammenhaengende Fotokomponente beide belegt
    (Zweig finder-topologie). Eine Fotokomponente ist aber das zusammenhaengende Netz aller Modellkanten ohne Fotokante (zuviel_kante) bzw. aller
    Fotolinien ohne Modellkante (fehlt_kante) nach 5x5-Schliessen - Ring, Band, Kasten und Ecke beruehren sich im Bild und sind EINE Komponente.
    Die Topologie-Regel trennt nur Dinge, die sich in keinem Foto beruehren.
    ZERLEGUNG generisch aus der Geometrie (ohne Zonen, ohne Bauteilliste, ohne Bezugsmodell): Stichprobenpunkte aller Flecken der Gruppe (nur innerhalb
    der Gruppen-Voxel) werden Knoten; zwei Punkte im Abstand <= BUENDEL_M / 2 (Voxelkante) sind dieselbe Kante/Flaeche, wenn zwischen ihnen KEIN
    Modellknick > KNICK_GRAD (Normalen N), KEIN Ebenen-/Tiefensprung > TOL_M (Abstand entlang N) und KEIN Richtungswechsel > KNICK_GRAD (lokale 3D-
    Richtung E, richtung_3d) liegt - dieselben Grenzen, mit denen modellkanten() Flaechen trennt. Punkte ohne Richtung (Ecke, Kreuzung) verbinden nichts
    und gehen danach an den naechsten Teil. Zusammenhangskomponenten = Teilflecken. Ein Teil braucht >= MIN_FOTOS Fotos (duenn: MIN_FOTOS_DUENN)
    und je Foto (Median) >= MIN_FLECK_M2 Flaeche, sonst geht er an den naechsten Teil (Ziffernstriche an den Ring).
    SCHWERE: Teil = Ganzes x Flaechenanteil (Summe der Teile = Ganzes, exakt; das Zerlegen aendert die Konvergenz-Messgroesse nicht).
    Nur fehlt_kante/zuviel_kante (Linien mit Richtung); Umriss-Arten bleiben ganz. Ergebnis: [b] (ein Teil) oder Liste der Teile mit teil_von = sammel,
    sammel = {n_teile, schwere, ausdehnung_m, mitte} des Ganzen, richtung (Einheitsvektor + waagerecht/senkrecht/schraeg/gemischt), normale, anteil."""
    if b["art"] not in ("fehlt_kante", "zuviel_kante"): return [b]
    fl_ = b.get("_flecken") or []
    if not fl_ or any("E" not in x or "N" not in x for x in fl_): return [b]
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    X = np.concatenate([x["P"] for x in fl_]).astype(np.float64); N = np.concatenate([x["N"] for x in fl_]).astype(np.float64)
    E = np.concatenate([x["E"] for x in fl_]).astype(np.float64); A = np.concatenate([x["A"] for x in fl_]).astype(np.float64)
    Wt = np.concatenate([np.full(len(x["P"]), x["fl_m2"] / max(1, len(x["P"]))) for x in fl_]); Fi = np.concatenate([np.full(len(x["P"]), i) for i, x in enumerate(fl_)])
    vox = 0.5 * BUENDEL_M
    d_, _ = cKDTree(np.asarray(P_gruppe, np.float64)).query(X); m = d_ <= 0.5 * math.sqrt(3) * vox + 1e-6     # nur Punkte im Konsens dieser Gruppe
    if m.sum() > ZERL_MAX_PUNKTE: m[np.flatnonzero(m)[np.random.default_rng(3).permutation(int(m.sum()))[ZERL_MAX_PUNKTE:]]] = False
    X, N, E, A, Wt, Fi = X[m], N[m], E[m], A[m], Wt[m], Fi[m]
    if len(X) < 2: return [b]
    ck = math.cos(math.radians(KNICK_GRAD)); hatE = np.isfinite(E).all(1); hatN = np.isfinite(N).all(1)
    i, j = cKDTree(X).query_pairs(vox, output_type="ndarray").T
    ok = hatE[i] & hatE[j] & (np.abs((E[i] * E[j]).sum(1)) >= ck)                                   # gleiche Richtung (Kante laeuft weiter)
    nn = hatN[i] & hatN[j]; dX = X[j] - X[i]
    with np.errstate(invalid="ignore"):
        ok &= ~nn | ((np.abs((N[i] * N[j]).sum(1)) >= ck) & (np.abs((dX * N[i]).sum(1)) <= TOL_M) & (np.abs((dX * N[j]).sum(1)) <= TOL_M))
    i, j = i[ok], j[ok]
    n = len(X); adj = coo_matrix((np.ones(2 * len(i)), (np.r_[i, j], np.r_[j, i])), shape=(n, n)).tocsr()
    _, lab = connected_components(adj, directed=False)
    if hatE.any() and (~hatE).any():                                                               # Ecke/Kreuzung: an den naechsten Punkt mit Richtung
        _, k_ = cKDTree(X[hatE]).query(X[~hatE]); lab[~hatE] = lab[hatE][k_]
    # Stufe 2 BAUTEIL: ein Kantenzug, dessen Punkte mehrheitlich (> ZERL_KASTEN_ANTEIL) im um BUENDEL_M geweiteten 5-95-%-Kasten eines GROESSEREN
    # liegen, gehoert zu diesem (Kastenumriss, parallele Bandkanten, Ziffern im Ring, Flaechen eines Tuermchens). Jeder Kantenzug bekommt hoechstens
    # EINEN Elternteil (den, der ihn am meisten einschliesst) - ein Wald, kein Graph: ein Verbindungsstueck zwischen zwei grossen Teilen kann sie nicht
    # zusammenketten (das war die Verkettung). Wurzeln = Teilflecken.
    L_ = sorted(np.unique(lab), key=lambda L: -float(Wt[lab == L].sum()))
    K = {L: (np.percentile(X[lab == L], 5, axis=0) - BUENDEL_M, np.percentile(X[lab == L], 95, axis=0) + BUENDEL_M) for L in L_}
    eltern = {}
    for q_, c_ in enumerate(L_):
        Xc_ = X[lab == c_]
        an = [(float(np.all((Xc_ >= K[a_][0]) & (Xc_ <= K[a_][1]), 1).mean()), -p_, a_) for p_, a_ in enumerate(L_[:q_])]
        an = [t_ for t_ in an if t_[0] > ZERL_KASTEN_ANTEIL]
        if an: eltern[c_] = max(an)[2]
    def wurzel(L):
        while L in eltern: L = eltern[L]
        return L
    lab = np.array([wurzel(L) for L in lab])
    fotos_min = MIN_FOTOS_DUENN if b.get("duenn") else MIN_FOTOS
    nrs = np.array([fl_[k]["nr"] for k in Fi])
    def stark(L):
        fl_je = {}
        for k in np.unique(Fi[lab == L]): fl_je[fl_[k]["nr"]] = fl_je.get(fl_[k]["nr"], 0.0) + float(Wt[(lab == L) & (Fi == k)].sum())
        return len(fl_je) >= fotos_min and float(np.median(list(fl_je.values()))) >= MIN_FLECK_M2
    while True:                                                                                    # schwache Teile (kleinster zuerst) an den naechsten Teil
        L_ = np.unique(lab)
        gew = {L: float(Wt[lab == L].sum()) for L in L_}
        schwach = [L for L in sorted(L_, key=lambda L: gew[L]) if not stark(L)]
        if not schwach or len(L_) <= 1: break
        L = schwach[0]; rest = lab != L
        if not rest.any(): break
        _, k_ = cKDTree(X[rest]).query(X[lab == L]); ziel = lab[rest][k_]
        lab[lab == L] = np.bincount(ziel).argmax()
    L_ = sorted(np.unique(lab), key=lambda L: -float(Wt[lab == L].sum()))
    b["teile"] = len(L_)
    if len(L_) <= 1: return [b]
    W_ges = float(Wt.sum()); S = float(b["schwere"]); teile = []; rest_s = round(S, 3)
    ganz = dict(n_teile=len(L_), schwere=b["schwere"], ausdehnung_m=b["ausdehnung_m"], mitte=b["mitte"], kasten=b.get("kasten"))
    for q, L in enumerate(L_):
        s = lab == L; an = float(Wt[s].sum()) / W_ges
        lo, hi = np.percentile(X[s], 5, axis=0), np.percentile(X[s], 95, axis=0)
        ri = _hauptachse(E[s], Wt[s]); no = _hauptachse(N[s], Wt[s])
        if ri is not None and ri[np.argmax(np.abs(ri))] < 0: ri = -ri
        if no is not None and no[np.argmax(np.abs(no))] < 0: no = -no
        gueltig = E[s][np.isfinite(E[s]).all(1)]
        streu = float(np.median(np.abs(gueltig @ ri))) if ri is not None and len(gueltig) else 0.0
        art_r = ("gemischt" if ri is None or streu < ck else "senkrecht" if abs(ri[2]) >= ck else "waagerecht" if abs(ri[2]) <= math.sin(math.radians(KNICK_GRAD)) else "schraeg")
        o = np.argsort(A[s]); cw = np.cumsum(Wt[s][o]); abw = float(A[s][o][np.searchsorted(cw, 0.5 * cw[-1])])
        fo = sorted(set(nrs[s].tolist())); ks = sorted({int(k) for k in Fi[s]}, key=lambda k: -float(Wt[s & (Fi == k)].sum()))
        sch = round(S * an, 3) if q < len(L_) - 1 else round(rest_s, 3); rest_s -= sch
        t = dict(b); t.update(fotos=fo, n_fotos=len(fo), quote=round(len(fo) / max(1, b["n_sichtbar"]), 2), mitte=np.round(np.median(X[s], 0), 2).tolist(),
                              kasten=[np.round(lo, 2).tolist(), np.round(hi, 2).tolist()], ausdehnung_m=round(float(np.linalg.norm(hi - lo)) + 0.5 * BUENDEL_M, 2),
                              flaeche_m2=round(float(b["flaeche_m2"]) * an, 3), abweichung_m=round(abw, 3), schwere=sch, anteil=round(an, 3),
                              richtung=(np.round(ri, 2).tolist() if ri is not None else None), richtung_art=art_r, normale=(np.round(no, 2).tolist() if no is not None else None),
                              teil_von=sammel, teil_nr=q + 1, sammel=ganz, _flecken=[fl_[k] for k in ks], _teilpunkte=X[s][:: max(1, int(s.sum()) // 400)].astype(np.float32))
        for k_ in ("schwere_roh",):
            if k_ in b: t[k_] = round(float(b[k_]) * an, 3)
        teile.append(t)
    return teile


def _maske_dt(inf, art):
    """Abstandskarte (px) zur Abweichungsmaske 'art' eines Fotos (gepuffert im info); None = Maske leer."""
    k = "_dt_" + art
    if k not in inf:
        m = np.unpackbits(inf["erg"][art])[: inf["H"] * inf["W"]].reshape(inf["H"], inf["W"]).astype(bool)
        inf[k] = cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 3) if m.any() else None
    return inf[k]


def _projektion(X, inf):
    """3D (n,3) Modellrahmen -> (u, v ganzzahlig, z, ok im Bild und vor der Kamera)."""
    Xc = X @ inf["R"].T + inf["t"]; z = Xc[:, 2]; zs = np.where(z > 1, z, 1.0)
    u = np.round(inf["f"] * Xc[:, 0] / zs + inf["cx"]).astype(int); v = np.round(inf["f"] * Xc[:, 1] / zs + inf["cy"]).astype(int)
    ok = (z > 1) & (u >= 0) & (u < inf["W"]) & (v >= 0) & (v < inf["H"])
    return np.where(ok, u, 0), np.where(ok, v, 0), z, ok


def fremd_probe(P, fotos, infos, grundriss):
    """FREMDGEBAEUDE-PROBE fuer eine fehlt_umriss-Gruppe (Fleck auto12051636#5: Giebel des direkt angebauten Nachbarhauses; die Tiefen-Gegenprobe greift
    dort nicht, weil das Haus in Modelltiefe steht und wolke_m fuer Pixel neben dem Modell nie gesetzt wird). Nur Fotos/SfM: jedes Konsens-Voxel wird in
    die fehlt_umriss-Masken der Gruppenfotos zurueckprojiziert (Treffer = Abstand <= ein Voxel in px); TRIANGULIERT ist ein Voxel, wenn >= MIN_FOTOS
    stuetzende Kameras paarweise >= GETRENNT_GRAD auseinander liegen. Liegt die Mehrheit (FREMD_ANTEIL) der triangulierten Voxel weiter als FREMD_RAND_M
    ausserhalb der Grundriss-Huelle -> 'belegt'; ohne Triangulation, aber Mehrheit aller Voxel aussen -> 'fremd_unbelegt'; sonst None.
    Rueckgabe (urteil, probe-dict)."""
    vox = 0.5 * BUENDEL_M; Pv = np.asarray(P, float)
    if len(Pv) > 400: Pv = Pv[np.random.default_rng(2).choice(len(Pv), 400, replace=False)]
    fotos = [nr for nr in fotos if nr in infos]
    st = np.zeros((len(Pv), len(fotos)), bool); C = np.zeros((len(fotos), 3))
    for j, nr in enumerate(fotos):
        inf = infos[nr]; C[j] = -inf["R"].T @ inf["t"]; dt = _maske_dt(inf, "fehlt_umriss")
        if dt is None: continue
        u, v, z, ok = _projektion(Pv, inf)
        st[:, j] = ok & (dt[v, u] <= inf["f"] * vox / np.maximum(z, 1.0))
    cg = math.cos(math.radians(GETRENNT_GRAD)); n_g = np.zeros(len(Pv), int)
    for i in range(len(Pv)):
        d = C[st[i]] - Pv[i]; d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9); keep = []
        for r in d:
            if all(float(r @ k) <= cg for k in keep): keep.append(r)
        n_g[i] = len(keep)
    hull = cv2.convexHull(np.asarray(grundriss, np.float32).reshape(-1, 1, 2))
    aussen_m = np.array([-cv2.pointPolygonTest(hull, (float(x), float(y)), True) for x, y in Pv[:, :2]])
    aussen = aussen_m > FREMD_RAND_M; tri = n_g >= MIN_FOTOS
    a_tri = float(aussen[tri].mean()) if tri.sum() >= MIN_FOTOS else None; a_alle = float(aussen.mean()) if len(Pv) else 0.0
    urteil = ("belegt" if a_tri >= FREMD_ANTEIL else None) if a_tri is not None else ("fremd_unbelegt" if a_alle >= FREMD_ANTEIL else None)
    return urteil, dict(voxel=int(len(Pv)), trianguliert=int(tri.sum()), getrennt_max=int(n_g.max()) if len(n_g) else 0,
                        aussen_anteil_trianguliert=None if a_tri is None else round(a_tri, 2), aussen_anteil=round(a_alle, 2),
                        aussen_m_median=round(float(np.median(aussen_m)), 2) if len(Pv) else None)


def umriss_probe(P, infos):
    """BEIDSEITIGE UMRISSPRUEFUNG fuer eine zuviel_umriss-Gruppe (07.12.2026, Auftrag AF3, Fleck main1206d#1 Knauf der Turmspitze z 52,2: Kamerahoehe je Foto
    an der Spitze streut +-0,3-0,7 m, Zweig af-spitze). zuviel_umriss sieht nur EINE Seite (Modell im Foto-Himmel); die Gegenseite (Foto-Bauwerk neben dem
    Modell) ist fuer kleine Teile blind, weil fehlt_umriss SegFormer-'building' verlangt (Knauf/Nadel = 'sky'/'streetlight'). Ist ein kleines Teil je Foto
    um mehr als die Toleranz versetzt, ragt das Modell-Teil in JEDEM Foto in den Himmel, egal in welche Richtung -> Quote ~1 -> Scheinfleck.
    Hier je gemessenem Foto, das die Stelle sieht (Gruppenpunkte P projiziert, Fenster BUENDEL_M): das MODELLTEIL = Bloecke der geoeffneten Modellmaske
    (wie himmel_bereinigen, duenne Nadeln zaehlen auf keiner Seite), die das Fenster beruehren; dazu ORTSREGISTRIERUNG: ganzzahlige Bildverschiebung
    s (|s| <= UMRISS_SUCH_M) mit der kleinsten Zahl Teil-Pixel im Foto-Himmel (beide Seiten: verschoben muss das Teil auf Foto-Bauwerk liegen).
    Registriert ist das Foto, wenn das Teil >= UMRISS_MIN_PX Pixel hat und am Himmel liegt. Stimmen:
      form     auch nach der besten Verschiebung >= UMRISS_MIN_PX Teil-Pixel weiter als die Toleranz im Himmel (zu gross/zu lang/Form falsch)
      versatz  vorher zuviel, nach Verschiebung nicht mehr (Teil liegt im Foto woanders); Vektor = s in Metern, in den Raum zurueckgedreht
      passt    schon unverschoben nicht zuviel
    VERSATZ ist ein Formfehler nur, wenn er ueber die Fotos in DIESELBE Richtung zeigt (Laenge des mittleren Einheitsvektors >= UMRISS_RICHTUNG: Teil falsch
    gesetzt); Kamerarest streut die Richtung. Urteil 'kamerarest': >= MIN_FOTOS registriert, versatz in >= MIN_FOTOS Fotos, Formstimmen (form +
    gleichgerichteter versatz) <= UMRISS_MEHRHEIT x registriert - das Modell ragt NICHT in der Mehrheit der registrierten Fotos ueber die Silhouette.
    Rueckgabe (kamerarest, probe-dict)."""
    Ps = np.asarray(P, float)
    if len(Ps) > 200: Ps = Ps[np.random.default_rng(4).choice(len(Ps), 200, replace=False)]
    st = {}; vek = []; k5 = np.ones((5, 5), np.uint8)
    for nr, inf in infos.items():
        sky = inf.get("sky")
        if sky is None: continue
        u, v, z, ok = _projektion(Ps, inf)
        if ok.sum() < max(3, 0.5 * len(Ps)): continue
        W, H = inf["W"], inf["H"]; tf = inf["tiefe"]
        vis = np.asarray(tf[v[ok], u[ok]], np.float32) >= z[ok] - np.maximum(0.3, 0.04 * z[ok])   # Stelle nicht von anderem Modellteil verdeckt
        if vis.mean() < 0.5: continue
        mpp = float(np.median(z[ok])) / inf["f"]; r = max(3, int(round(BUENDEL_M / mpp))); S = max(2, int(math.ceil(UMRISS_SUCH_M / mpp)))
        tol = min(max(TOL_M / mpp, KAM_FAKTOR * (inf.get("kam_px") or 1.5)), 0.05 * max(W, H))
        g = r + 2 * S + 4; x0, x1 = max(0, int(u[ok].min()) - g), min(W, int(u[ok].max()) + g + 1); y0, y1 = max(0, int(v[ok].min()) - g), min(H, int(v[ok].max()) + g + 1)
        fen = np.zeros((y1 - y0, x1 - x0), np.uint8); fen[v[ok] - y0, u[ok] - x0] = 1
        fen = cv2.dilate(fen, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))).astype(bool)
        rb = max(4, int(0.012 * max(W, H))); innen = np.zeros((H, W), bool); innen[rb:H - rb, rb:W - rb] = True; innen = innen[y0:y1, x0:x1]
        hit = np.isfinite(np.asarray(tf[y0:y1, x0:x1], np.float32)); sk = np.asarray(sky[y0:y1, x0:x1], bool) & innen
        dick = cv2.morphologyEx(hit.astype(np.uint8), cv2.MORPH_OPEN, k5)
        n_, lab_ = cv2.connectedComponents(dick, connectivity=8); ids = set(np.unique(lab_[fen & (dick > 0)])) - {0}
        teil = np.isin(lab_, list(ids)) & fen if ids else np.zeros_like(fen)
        if teil.sum() < UMRISS_MIN_PX or not (cv2.dilate(sk.astype(np.uint8), k5).astype(bool) & teil).any(): continue   # nicht am Himmel = nicht registriert
        # Teil-Pixel im Himmel weiter als die Toleranz vom Foto-Bauwerk (wie zuviel_umriss), je Verschiebung
        weit = cv2.distanceTransform(sk.astype(np.uint8), cv2.DIST_L2, 5) > tol
        ty, tx = np.nonzero(teil); hh, ww = teil.shape
        def zu_bei(dy, dx):
            yy, xx = ty + dy, tx + dx; im = (yy >= 0) & (yy < hh) & (xx >= 0) & (xx < ww)
            return int(weit[yy[im], xx[im]].sum()) + int((~im).sum())                       # aus dem Fenster geschoben = nicht belegt
        n0 = zu_bei(0, 0)
        if n0 < UMRISS_MIN_PX: st[nr] = "passt"; continue
        best = (n0, 0, 0)
        for dy in range(-S, S + 1):
            for dx in range(-S, S + 1):
                if dy * dy + dx * dx > S * S: continue
                n_s = zu_bei(dy, dx)
                if n_s < best[0] or (n_s == best[0] and dy * dy + dx * dx < best[1] ** 2 + best[2] ** 2): best = (n_s, dy, dx)
        if best[0] >= UMRISS_MIN_PX: st[nr] = "form"; continue
        st[nr] = "versatz"; vek.append(-(inf["R"].T @ np.array([best[2], best[1], 0.0])) * mpp)   # Modell - Foto (Foto liegt um s verschoben)
    n = {k: sum(1 for s_ in st.values() if s_ == k) for k in ("form", "versatz", "passt")}; n_reg = len(st)
    V = np.array(vek) if vek else np.zeros((0, 3)); laenge = np.linalg.norm(V, axis=1) if len(V) else np.zeros(0)
    richtung = float(np.linalg.norm((V / np.maximum(laenge[:, None], 1e-9)).mean(0))) if len(V) else 0.0   # 1 = alle gleich gerichtet, ~0 = Streuung
    gleich = len(V) >= MIN_FOTOS and richtung >= UMRISS_RICHTUNG
    form = n["form"] + (n["versatz"] if gleich else 0)
    kr = n_reg >= MIN_FOTOS and n["versatz"] >= MIN_FOTOS and form <= UMRISS_MEHRHEIT * n_reg
    return kr, dict(registriert=n_reg, form=n["form"], versatz=n["versatz"], passt=n["passt"], versatz_richtung=round(richtung, 2),
                    versatz_mittel_m=(np.round(V.mean(0), 2).tolist() if len(V) else None), versatz_median_m=(round(float(np.median(laenge)), 2) if len(V) else None),
                    anteil_form=round(form / max(1, n_reg), 2))


def farb_probe(fl_, infos, art="fehlt_kante", wolke_flach=False):
    """MALEREI-PROBE fuer eine fehlt_kante-Gruppe (Fleck auto12051636#3 Georgsbild; vorher nur Wolke 'flach' -> x FLACH_DAEMPFUNG, Schwere blieb 2,3).
    KANTEN-TIEFEN-SWEEP entlang des Sehstrahls: jeder Linienpunkt (Modelltiefe im Foto A) wird um Delta in [-FARB_SWEEP_M, +FARB_SWEEP_M] (Schritt FLACH_M/2)
    verschoben und in die fehlt_kante-Masken der anderen Gruppenfotos B projiziert (Treffer <= tol_med_px von B). Je (Punkt, B): eben = Treffer nur bei
    |Delta| <= FLACH_M, Relief = Treffer nur bei |Delta| >= 2 x FLACH_M; trifft B beides (zu kleine Basis, Linie parallel zur Epipolaren), trennt B nicht und
    zaehlt nicht (so werden 'getrennte' Kameras gemessen, nicht gesetzt). Punkt eben/Relief mit >= MIN_FOTOS - 1 trennenden B und Mehrheit, sonst unklar.
    Malerei, wenn >= FARB_ANTEIL der verorteten Punkte eben, eben >= MIN_QUOTE aller Punkte und die ebenen Punkte aus >= MIN_FOTOS Fotos stammen.
    Echte Kanten (Fenster mit Laibung, Band mit Ausladung) tragen Relief-Punkte und bleiben. Rueckgabe (ja, probe-dict).
    wolke_flach (16.12.2026, F1, Fleck kurz_20261216_004625#5 Georgsbild hinter Geaest): die Wolken-Gegenprobe sagt am Fleck FLACH (flach_rampe 0). Dann
    gilt mit kt-Beleg die FOTO-QUOTE statt der Punktquote (siehe Urteil unten)."""
    rng = np.random.default_rng(3); pts, nra, ric = [], [], []
    for x in fl_:
        if x["nr"] not in infos or not len(x["P"]): continue
        k = min(len(x["P"]), 24); i_ = rng.choice(len(x["P"]), k, replace=False); pts.append(np.asarray(x["P"], float)[i_]); nra += [x["nr"]] * k
        E_x = x.get("E"); ric.append(np.asarray(E_x, float)[i_] if E_x is not None and len(E_x) == len(x["P"]) else np.full((k, 3), np.nan))
    if not pts: return False, dict(punkte=0)
    pts = np.concatenate(pts); nra = np.array(nra); ric = np.concatenate(ric)
    if len(pts) > 600: s_ = rng.choice(len(pts), 600, replace=False); pts, nra, ric = pts[s_], nra[s_], ric[s_]
    # 07.12.2026 (AF3, Fleck main1206d#3 Georgsbild hinter Aesten/Fahrdraehten: eben 105 von 600, Rest unverortet): BELEG IM PARTNER = ALLE geraden Fotokanten
    # (kt_quelle, LSD ab KT_MIN_PX, ohne Himmel/Stoerer) RICHTUNGSTREU (Kantenrichtung des 3D-Linienpunkts im Partner +- 1 Klasse zu 22,5 Grad), nicht nur dessen
    # fehlt_kante-Maske: die Maske kennt nur lange Linien abseits der Modellkanten, eine Malerei-Kante fehlt dort in den meisten Partnern (Partner ohne Lauf),
    # eine richtungsfremde Ast-/Drahtkante traf zufaellig. Ohne kt (Test/alte Infos) oder ohne Richtung (E) bleibt die Maske der Beleg.
    kt_beleg = all(infos[nr].get("kt") is not None for nr in set(nra.tolist())) and bool(np.isfinite(ric).all(1).any())
    schritt = 0.5 * FLACH_M; ns = int(math.ceil(FARB_SWEEP_M / schritt)); D = np.arange(-ns, ns + 1) * schritt
    # 07.12.2026 (AF-SUEDECKE, Fleck main1206d#3 Georgsbild wieder S 1,63, Probe eben 2 / Relief 587): die alte Regel 'Treffer nur im Relief-Fenster' zaehlte
    # STOERKANTEN (Aeste, Fahrdraehte - je Foto anders) als Relief: ihr Punkt trifft im Partner zufaellig irgendeine Kante, und das Relief-Fenster ist 4 x
    # so breit wie das ebene (20 gegen 5 Tiefenschritte); dieselben Zufallstreffer machten ECHTE Malereipunkte 'beides' (zaehlt nicht) -> eben ~0 in ALLEN
    # Befunden des Laufs. Jetzt TIEFENGIPFEL ueber die Partner: je Punkt Zahl der trennenden Partner mit Treffer je Tiefe (+- 1 Schritt); verortet nur bei
    # klarem Gipfel (>= MIN_FOTOS - 1 Partner, KT_K Sigma ueber der Zufallserwartung, Nebengipfel >= 2 x FLACH_M daneben <= KT_EINDEUTIG x Gipfel) - zufaellige
    # Treffer streuen ueber die Tiefe und bleiben unklar, Malerei bildet den Gipfel bei 0, eine Laibung bei ihrer Tiefe (test_abweichung_farbprobe.py).
    nD = len(D); breite = int(round(FLACH_M / schritt))                                     # Stimme +- FLACH_M (Kamerarauschen in der Laufmitte)
    H_ = np.zeros((len(pts), len(D)), np.int32); n_sep = np.zeros(len(pts), np.int32); fotos = sorted(set(nra.tolist()))
    n_sieht = np.zeros(len(pts), np.int32); n_zeigt = np.zeros(len(pts), np.int32)              # einmalig-Beleg (kt): sehende / zeigende Partner
    E_ = np.zeros(len(pts)); V_ = np.zeros(len(pts))                                          # Zufallserwartung je Tiefe: Summe der Stimmanteile der Partner
    HB_ = np.zeros((len(pts), len(D)))                                                         # Summe der Lauf-Halbbreiten (m) je Stimme = Tiefenunschaerfe
    for a in fotos:
        ia = np.flatnonzero(nra == a); A = infos[a]; C = -A["R"].T @ A["t"]
        d = pts[ia] - C; d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        X = (pts[ia][:, None, :] + D[None, :, None] * d[:, None, :]).reshape(-1, 3)
        if kt_beleg:
            e_ = ric[ia]; e_ok = np.isfinite(e_).all(1); e_ = np.where(e_ok[:, None], e_, 0.0)
            X2 = (X.reshape(len(ia), nD, 3) + 0.3 * e_[:, None, :]).reshape(-1, 3); e_rep = np.repeat(e_ok, nD)
        for b in fotos:
            if b == a: continue
            if kt_beleg:
                bits = _kt_bits(infos[b]); u, v, z, ok = _projektion(X, infos[b])
                uf, vf, _ = _kt_proj(X, infos[b]); u2, v2, _ = _kt_proj(X2, infos[b])
                kl = ((np.degrees(np.arctan2(v2 - vf, u2 - uf)) + 90.0) % 180.0 // 22.5).astype(np.int64) % 8
                need = np.where(e_rep, (1 << kl) | (1 << ((kl + 1) % 8)) | (1 << ((kl + 7) % 8)), 255).astype(np.uint8)
                hit = (ok & ((bits[v, u] & need) > 0)).reshape(len(ia), len(D))
                # Partner SIEHT den Punkt (Modelltiefe an der Mitte des Sweeps nicht davor verdeckt): nur sehende Partner duerfen 'einmalig' belegen -
                # eine Laibung, die nur von einer Seite sichtbar ist, ist in den anderen Fotos verdeckt, nicht einmalig (test_abweichungsfinder T13).
                c_ = np.arange(len(ia)) * nD + nD // 2; tf = infos[b].get("tiefe")
                sieht = ok[c_] & ((np.asarray(tf[v[c_], u[c_]], np.float32) >= z[c_] - FLACH_M) if tf is not None else True)
                n_sieht[ia] += sieht; n_zeigt[ia] += sieht & hit.any(1)
            else:
                dt = _maske_dt(infos[b], art)
                if dt is None: continue
                u, v, z, ok = _projektion(X, infos[b])
                hit = (ok & (dt[v, u] <= max(2.0, float(infos[b].get("tol_med_px") or 2.0)))).reshape(len(ia), len(D))
            # Trefferlaeufe entlang der Tiefe: die Toleranz macht aus einer Kante einen Lauf, symmetrisch um ihre Tiefe -> Laufmitte = Tiefe dieses Partners.
            # Lauf am Sweep-Rand (Mitte unbekannt) oder ueber die halbe Sweep-Laenge (Kante parallel zur Epipolaren) stimmt nicht mit.
            vor = np.zeros(hit.shape, np.int16)
            for j in range(nD):
                vor[:, j] = np.where(hit[:, j], (vor[:, j - 1] if j else 0) + 1, 0)
            stimme = np.zeros(hit.shape, bool); halb = np.zeros(hit.shape)
            for j in range(1, nD - 1):                                                       # Laufende bei j (j+1 ohne Treffer), Start > 0
                L = vor[:, j].astype(int); ende = hit[:, j] & ~hit[:, j + 1] & (L >= 1) & (j - L + 1 > 0) & (L <= nD // 2)
                if not ende.any(): continue
                m_ = np.floor(j - 0.5 * (L - 1) + 0.5).astype(int)
                for o in range(-breite, breite + 1):
                    q = np.clip(m_ + o, 0, nD - 1); stimme[np.flatnonzero(ende), q[ende]] = True; halb[np.flatnonzero(ende), q[ende]] = 0.5 * L[ende] * schritt
            HB_[ia] += halb; H_[ia] += stimme; n_sep[ia] += stimme.any(1); f_ = stimme.mean(1); E_[ia] += f_; V_[ia] += f_ * (1 - f_)
    ip = np.argmax(H_, 1); c1 = H_[np.arange(len(pts)), ip]
    weit = np.abs(D[None, :] - D[ip][:, None]) >= 2 * FLACH_M - 1e-9                       # Nebengipfel = andere Lage (Relief-Abstand), nicht die Gipfelflanke
    c2 = np.where(weit, H_, 0).max(1)
    # Gipfel muss ueber dem Zufall liegen: stimmt jeder Partner an zufaelliger Tiefe, erwartet man je Tiefe E_ Stimmen (Streuung sqrt(V_)) -> KT_K Sigma
    klar = (c1 >= MIN_FOTOS - 1) & (c1 - E_ >= KT_K * np.sqrt(np.maximum(V_, 1e-9))) & (c2 <= KT_EINDEUTIG * c1)
    # Relief erst ab KT_K x Tiefenunschaerfe des Gipfels (mittlere Lauf-Halbbreite der Stimmen / sqrt(Stimmen), wie kantentiefe KT_K): Partner mit grosser
    # Toleranz (tol_med_px 5-8 px) und kleiner Basis loesen 0,3 m nicht auf - ihr Gipfel bei +-0,3..0,6 m ist Kamerarauschen, keine Form (bleibt unklar)
    sig = HB_[np.arange(len(pts)), ip] / np.maximum(c1, 1) / np.sqrt(np.maximum(c1, 1))
    eben = klar & (np.abs(D[ip]) <= FLACH_M + 1e-9); rel = klar & (np.abs(D[ip]) >= np.maximum(2 * FLACH_M, KT_K * sig) - 1e-9)
    ne, nrl = int(eben.sum()), int(rel.sum()); fe = len(set(nra[eben].tolist()))
    n_hin, n_vor = int((rel & (D[ip] > 0)).sum()), int((rel & (D[ip] < 0)).sum()); anteil = ne / max(1, ne + nrl)
    # URTEIL wie bisher (Gegenprobe test_abweichungsfinder T13: ein Fenster hat seinen Rand AUF der Wand - eben - und die Laibung ist aus den Fotos oft
    # nicht verortbar; nur 'eben >= MIN_QUOTE ALLER Punkte' haelt es von der Malerei fern). GRENZE (07.12., Georgsbild main1206d): eine Malerei hinter
    # vielen Aesten/Draehten bleibt so unbelegt (eben 105 von 600, Rest unverortbare Stoerkanten) - Stoerkanten muessen VOR der Probe aus der Maske.
    # 07.12. AF3: mit kt-Beleg (ALLE richtungstreuen Fotokanten der Partner) sind STOERKANTEN messbar: ein Punkt, dessen Kante KEIN Partner (< MIN_FOTOS - 1)
    # irgendwo im Sweep +-FARB_SWEEP_M richtungsgleich zeigt, obwohl >= MIN_FOTOS - 1 Partner die Stelle unverdeckt SEHEN, ist EINMALIG (Ast/Draht/Schatten - in jedem Foto anders, oder weit vor der Wand) und zaehlt
    # nicht zur Grundgesamtheit. Eine echte Kante bis FARB_SWEEP_M vor/hinter der Wand (Laibung, Band) zeigen die Partner (Lauf im Sweep) -> bleibt im Nenner
    # (T13 Fenster, test_abweichung_farbprobe T9). Mit Masken-Beleg (ohne kt) bleibt die alte Grundgesamtheit (die Maske ist zu duenn, um 'einmalig' zu belegen).
    einmalig = (n_sieht >= MIN_FOTOS - 1) & (n_zeigt < MIN_FOTOS - 1) & ~eben & ~rel if kt_beleg else np.zeros(len(pts), bool); n_einm = int(einmalig.sum())
    ja = fe >= MIN_FOTOS and ne >= MIN_QUOTE * (len(pts) - n_einm) and anteil >= FARB_ANTEIL
    # 16.12.2026 (F1, Finder-Fehlalarm kurz_20261216_004625#5 S 1,78 = Georgsbild hinter Aesten/Fahrdraehten, Nutzerwahl 'ok, Finder-Fehlalarm'; #34 Quaderfugen
    # + kahles Geaest): in echten Fotos hat JEDER Partner irgendwo im Sweep eine richtungsgleiche kurze Kante (Geaest, Putz, Fugen) -> 'einmalig' 0 von 600,
    # unklar 351, und die Stoertreffer streuen beidseitig (Relief hinter 51 / vor 63). Die Punktquote (eben 135 < 0,3 x 600) sprach die Malerei so nie frei,
    # obwohl 40 von 63 Fotos ebene Kanten zeigen. FOTO-REGEL (nur kt-Beleg UND Wolken-Gegenprobe flach, zwei unabhaengige Quellen einig): Malerei, wenn
    # >= MIN_QUOTE der Gruppenfotos ebene Kanten tragen (dieselbe Mehrheitsregel wie die Fleck-Quote; echte Modellfehler des Laufs: Blendnische #4 3/22,
    # Gesims #7 11/42, Leisten #6 1/14) und das EINSEITIGE Relief (|hinter - vor|; beidseitige Streuung ist Stoerung, vgl. kantentiefe KT_VORZEICHEN)
    # hoechstens (1 - FARB_ANTEIL)/FARB_ANTEIL der ebenen Punkte erreicht. Ohne Wolke oder mit Widerspruch bleibt die Punktregel (test_abweichung_farbprobe T12-T15).
    n_gr = len({x["nr"] for x in fl_ if x["nr"] in infos}); netto = abs(n_hin - n_vor); anteil_netto = ne / max(1, ne + netto)
    regel = "punkte"
    if not ja and wolke_flach and kt_beleg and fe >= max(MIN_FOTOS, MIN_QUOTE * n_gr) and anteil_netto >= FARB_ANTEIL:
        ja, regel = True, "fotos_wolke_flach"
    return ja, dict(punkte=int(len(pts)), beleg="kt" if kt_beleg else "maske", eben=ne, relief=nrl, relief_hinter=n_hin, relief_vor=n_vor, unklar=int(len(pts) - ne - nrl),
                    einmalig=n_einm, anteil_eben=round(anteil, 2), fotos_eben=fe, fotos_gruppe=n_gr, anteil_eben_netto=round(anteil_netto, 2), regel=regel)


def _kt_bits(inf):
    """Je Pixel Bitmaske der Richtungsklassen (Bit i = Klasse i, 8 x 22,5 Grad) mit Fotokante (kt_quelle) in <= max(2, tol_med_px) px - gepuffert im info
    (Malerei-Probe, richtungstreuer Beleg im Partnerfoto)."""
    if "_ktbits" not in inf:
        kb = inf["kt"]["bin"]; tol = max(2.0, float(inf.get("tol_med_px") or 2.0)); r = int(math.ceil(tol))
        ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)); bits = np.zeros(kb.shape, np.uint8)
        for i in range(8):
            m = (kb == i + 1).astype(np.uint8)
            if m.any(): bits |= (cv2.dilate(m, ker) << i).astype(np.uint8)
        inf["_ktbits"] = bits
    return inf["_ktbits"]


def _kt_nah(inf, tol):
    """Je Richtungsklasse i (8 x 22,5 Grad): Pixel mit Fotokante der Klassen i-1, i, i+1 in <= tol px (richtungstreuer Treffer im Partnerfoto)."""
    kb = inf["kt"]["bin"]; out = []
    for i in range(8):
        sel = np.isin(kb, [(i - 1) % 8 + 1, i + 1, (i + 1) % 8 + 1])
        out.append(cv2.distanceTransform((~sel).astype(np.uint8), cv2.DIST_L2, 5) <= tol if sel.any() else np.zeros(kb.shape, bool))
    return out


def _kt_proj(X, inf):
    """3D (..., 3) -> Pixel (float u, v) und Kameratiefe z im Partnerfoto (ohne Rundung, fuer Richtung und Parallaxe)."""
    Xc = X @ inf["R"].T + inf["t"]; z = Xc[..., 2]; zs = np.where(z > 0.3, z, 0.3)
    return inf["f"] * Xc[..., 0] / zs + inf["cx"], inf["f"] * Xc[..., 1] / zs + inf["cy"], z


def umriss_erklaert(Xg, infos, n_max=60):
    """Anteil verorteter 3D-Kantenpunkte, die ein MODELLIERTER Tiefensprung erklaert: je Punkt alle Fotos, in denen er im Bild und nicht hinter dem Modell
    liegt; 'erklaert', wenn er in der Mehrheit davon auf den geweiteten Modellumriss/Tiefensprung (kt_umriss = ms|mu, Rand wie die Quellsperre) faellt.
    (M1 10.12., Test K2: Wandfugen neben einem MODELLIERTEN Pfeiler, in Partnerfotos mit dessen Umriss gepaart, verorten sich 'vor der Wand' - das ist
    kein fehlender Koerper, die Partnerkante ist schon Modellkante. Ein fehlender Koerper vor einer Flaeche faellt in Partnerfotos auf glatte Flaeche/
    Knicke, nicht auf Tiefenspruenge.)"""
    Xg = np.asarray(Xg, np.float64)[:: max(1, len(Xg) // n_max)][:n_max]; erk = np.zeros(len(Xg)); n = np.zeros(len(Xg))
    for inf in infos.values():
        if inf.get("kt_umriss") is None: continue
        u, v, z, ok = _projektion(Xg, inf)
        if not ok.any(): continue
        dm = inf["tiefe"][v, u].astype(np.float32); ok &= dm >= z - np.maximum(KT_MIN_M, 0.04 * z)
        um = np.unpackbits(inf["kt_umriss"])[: inf["H"] * inf["W"]].reshape(inf["H"], inf["W"]).astype(bool)
        n += ok; erk += ok & um[v, u]
    return float(((erk > 0.5 * n) & (n > 0)).mean()) if len(Xg) else 0.0


def kv_sicht_probe(Xk, infos, belege, kasten, n_max=KV_SICHT_N):
    """SICHTANTEIL einer Koerper-Gruppe (M1 10.12., Nullkontrolle K2: Wandfugen neben einem MODELLIERTEN Brunnenstock paarten sich in 4 von 12 Fotos,
    die die Stelle sahen, zufaellig 0,9 m vor der Wand - die anderen 8 Fotos lieferten dort Kantenpunkte, die NICHT dorthin fanden). Eine echte
    Koerperkante erscheint in JEDEM Foto, das die Stelle frei sieht, und der Sweep verortet sie von dort aus an derselben Stelle. Je Foto:
      FREI   = >= KV_SICHT der Gruppenkanten X (Stichprobe <= n_max) im Bild, vor oder an der Modellflaeche (Modelltiefe >= Tiefe - max(KT_MIN_M, 4 %)),
               kein Himmel, kein Stoerer;
      SEHEND = frei UND das Foto hat an der Stelle Kantenpunkte als Quelle (>= KV_MIN_PUNKTE Quellpunkte mit Modellpunkt im Kasten der Gruppe; nur dann
               haette es Beleg werden koennen - ferne Fotos mit duenner Stichprobe zaehlen nicht gegen die Gruppe);
      ZEIGT  = sehend und Beleg-Foto der Gruppe (>= KV_MIN_PUNKTE Punkte in Gruppentiefe).
    sicht_anteil = zeigende / (sehende + STOERER-VERDECKTE) Fotos: ein Foto, das an der Stelle Kantenpunkte hat, in dem aber ein segmentierter Stoerer
    die Mehrheit der Stelle deckt, kann den Koerper nicht bestaetigen und zaehlt im Nenner (Stoerer sind kein Beleg; ein nur teilweise segmentierter
    Baum paart Fugen in den Fotos, die ihn nicht erkennen, zu Scheinkanten - synthetisch S1). Belege, die nicht frei sehen, zaehlen nicht. STOERER: Fotos, in denen X im Bild vor der Modellflaeche liegt,
    aber >= KV_SICHT der Punkte auf die Stoerermaske (Baum, Mast, Person, Fahrzeug) fallen - ist das >= KV_SICHT dieser Fotos, verortet die Gruppe einen
    Stoerer (seine Kanten paaren sich ueber die Fotos so konsistent wie ein Bauteil; die Segmentierung erfasst ihn nur in einem Teil der Fotos).
    Rueckgabe dict mit Zaehlern (nie still)."""
    Xk = np.asarray(Xk, np.float64)
    if len(Xk) > n_max: Xk = Xk[np.random.default_rng(5).choice(len(Xk), n_max, replace=False)]
    lo, hi = np.asarray(kasten[0], np.float64), np.asarray(kasten[1], np.float64); belege = set(belege)
    sehend = zeigt = vor = auf_stoer = beleg_nicht_frei = stoer_sehend = 0
    for nr, inf in infos.items():
        if inf.get("kt") is None or inf["kt"].get("vorn") is None: continue
        u1, v1, z = _kt_proj(Xk, inf); ui = np.round(u1 - 0.5).astype(int); vi = np.round(v1 - 0.5).astype(int)
        im = (z > 0.3) & (ui >= 0) & (ui < inf["W"]) & (vi >= 0) & (vi < inf["H"])
        if im.sum() < KV_SICHT * len(Xk): continue
        ui = np.where(im, ui, 0); vi = np.where(im, vi, 0)
        vo = im & (inf["tiefe"][vi, ui].astype(np.float32) >= z - np.maximum(KT_MIN_M, 0.04 * z))
        if inf.get("sky") is not None: vo &= ~inf["sky"][vi, ui]
        if vo.sum() < KV_SICHT * len(Xk): continue
        st = vo & inf["stoer"][vi, ui]; vor += 1; auf_stoer += int(st.sum() >= KV_SICHT * vo.sum())
        Pq = inf["kt"]["vorn"]["P"]; quelle = int(((Pq >= lo) & (Pq <= hi)).all(1).sum()) >= KV_MIN_PUNKTE
        if (vo & ~st).sum() < KV_SICHT * len(Xk):
            beleg_nicht_frei += int(nr in belege); stoer_sehend += int(quelle and st.sum() > 0); continue
        if not quelle: continue
        sehend += 1; zeigt += int(nr in belege)
    return dict(sehend=sehend, zeigt=zeigt, stoer_sehend=stoer_sehend, sicht_anteil=round(zeigt / max(1, sehend + stoer_sehend), 2), beleg_nicht_frei=beleg_nicht_frei,
                vor_flaeche=vor, auf_stoerer=auf_stoer, stoer_anteil=round(auf_stoer / max(1, vor), 2))


def kantentiefe(infos, bounds, modus="flaeche", bekannt=()):
    """KANTENTIEFE (06.12.2026, Befund BL15; Grenze des Kantenvergleichs aus Zweig finder-innen): eine GLATTE Modellflaeche (keine Modellkante), an der
    die Fotos Kanten zeigen, aber in anderer Tiefe, bleibt fuer fehlt_kante/zuviel_kante unsichtbar (Gewoelbe gegen flache Balkendecke, Fassade zu weit
    vorn mit Fugen/Platten). Generisch fuer jede Flaeche, nur aus Fotokanten + SfM-Kameras (Modell liefert nur den Startpunkt des Sweeps und die Sicht):
      1. Je Foto A bis KT_PUNKTE Punkte auf Fotokanten (LSD ab KT_MIN_PX, auch kurz) auf glatter Modellflaeche (>= KT_RAND_PX von Modellkanten).
      2. Tiefen-Sweep: Punkt um Delta in [-KT_SWEEP_M, +KT_SWEEP_M] (Schritt KT_SCHRITT_M) entlang des Sehstrahls von A verschieben und in jedes Foto B
         projizieren, das die Modellstelle sieht (Modelltiefe, kein Stoerer/Himmel); Treffer = richtungsgleiche Fotokante von B in <= kt_tol px.
      3. Verortet, wenn der Hauptgipfel >= MIN_FOTOS - 1 Partner und >= KT_HIT der sehenden Partner traegt und eindeutig ist (Nebengipfel ausserhalb
         +- KT_MIN_M <= KT_EINDEUTIG x Hauptgipfel). TRENNEND ist ein Partner, der am Gipfel trifft, bei |Delta| <= KT_MIN_M/2 nicht, und dessen
         Projektion Gipfel und Modellflaeche um >= 2 x Toleranz trennt (Parallaxe gemessen, nicht gesetzt). Tiefenunschaerfe je Partner = Toleranz px /
         Parallaxe px je m; je Punkt Median ueber die trennenden Partner.
      4. ABWEICHEND: |Delta| >= max(KT_MIN_M, KT_K x Unschaerfe) und >= MIN_FOTOS - 1 trennende Partner; PASSEND: verortet mit |Delta| < KT_MIN_M.
      5. Buendeln: abweichende Punkte in Voxeln (BUENDEL_M/2) am triangulierten Ort (Gipfel am Rand des Sweeps zaehlt nicht); Konsens-Voxel = >= MIN_FOTOS Ausgangsfotos in der
         27-Nachbarschaft; zusammenhaengende Konsens-Voxel = Gruppe. Befund, wenn die Gruppe >= MIN_FOTOS GETRENNTE Fotos hat (jedes neue Foto trennt jedes gezaehlte:
         KT_MIN_M entlang dessen Strahl >= 2 x Toleranz; Serienbilder/fast gleiche Fernblicke = ein Beleg; Beleg-Foto >= KT_MIN_PUNKTE Punkte), >= KT_VORZEICHEN gleiches Vorzeichen
         und >= KT_ANTEIL abweichend unter allen verorteten Punkten derselben Modellflaeche (Modellpunkte, Voxel + 1 Nachbar) - ueber Streuung hinaus.
    Ort wie die anderen Arten: mitte/kasten = Modellflaeche (wo das Modell falsch ist), kanten_mitte = triangulierte Fotokanten, tiefe_m > 0 = Fotokanten
    HINTER der Modellflaeche (Modell steht zu weit vor), < 0 = davor. Schwere = Anteil x (Wurzel(Flaeche) + TEIL_GEWICHT x min(1, |tiefe| / BUENDEL_M)).
    GRENZE: Kanten fremder Dinge vor dem Bau (Schild, Leitung ohne Stoerer-Maske) verorten sich ebenso konsistent vor der Flaeche (tiefe_m < 0).
    Zaehler in KT_PROBE (abweichungen.json 'kantentiefe').
    modus='vorn' (M1 10.12.2026, Wandbrunnen vor der Suedwand, Kette main 0b42fccb8 meldete nichts): FEHLENDER KOERPER VOR EINER MODELLFLAECHE (Brunnen,
    Sockel, Vorbau, Pfeiler am Fuss) - fehlt_umriss misst nur vor Foto-Himmel, die Kanten-Arten erklaeren Koerperkanten mit Reliefkanten in Modelltiefe.
    Gleicher Sweep, aber: Quellen = kt['vorn'] (kv_auswahl gleichmaessig ueber den Modellraum, Rand nur um tiefenmehrdeutige Modellkanten), nur Gruppen
    VOR der Flaeche (tiefe_m < 0), GETRENNT gemessen an der Gruppentiefe max(KT_MIN_M, |tiefe|) (Fernblicke aus 30-60 m trennen 0,3 m nicht, 0,8 m schon),
    ANTEIL als FREIRAUM-Probe: Konkurrent ist nur ein verorteter Punkt anderer Tiefe, dessen Sehstrahl durch die Gruppenvoxel laeuft (er saehe durch den
    Koerper hindurch) - die sichtbare Wand NEBEN dem Koerper widerspricht ihm nicht. Art 'fehlt_koerper', Zaehler KV_PROBE ('koerper_vorn');
    Gruppen nahe einem kantentiefe-Befund (BUENDEL_M, triangulierte Kanten) sind dort schon gemeldet (grund 'schon_kantentiefe')."""
    vorn = modus == "vorn"; PR = KV_PROBE if vorn else KT_PROBE
    def quelle_(inf): return inf["kt"]["vorn"] if vorn else inf["kt"]
    PR.clear(); t0 = time.time()
    if vorn: KV_GRUPPEN.clear()
    nrs = [k for k, inf in infos.items() if inf.get("kt") is not None and (not vorn or inf["kt"].get("vorn") is not None) and len(quelle_(inf)["P"])]
    PR.update(fotos=len(nrs), punkte=0)
    if len(nrs) < MIN_FOTOS: PR["grund"] = f"weniger als {MIN_FOTOS} Fotos mit Kantenpunkten"; return []
    P = np.concatenate([quelle_(infos[k])["P"] for k in nrs]).astype(np.float64); P2 = np.concatenate([quelle_(infos[k])["P2"] for k in nrs]).astype(np.float64)
    ref = np.concatenate([np.full(len(quelle_(infos[k])["P"]), i) for i, k in enumerate(nrs)]); N = len(P)
    C = np.array([-infos[k]["R"].T @ infos[k]["t"] for k in nrs]); d = P - C[ref]; dist = np.linalg.norm(d, axis=1); d /= np.maximum(dist, 1e-9)[:, None]
    ns = int(round(KT_SWEEP_M / KT_SCHRITT_M)); D = np.arange(-ns, ns + 1) * KT_SCHRITT_M; nD = len(D)
    okD = dist[:, None] + D[None, :] > 0.5
    X = P[:, None, :] + D[None, :, None] * d[:, None, :]; X2 = P2[:, None, :] + D[None, :, None] * d[:, None, :]
    score = np.zeros((N, nD), np.int32); nvis = np.zeros(N, np.int32); gesp = []
    for bi, nb in enumerate(infos):
        inf = infos[nb]
        if inf.get("kt") is None: continue
        u, v, z, ok = _projektion(P, inf)
        if nb in nrs: ok &= ref != nrs.index(nb)
        if not ok.any(): continue
        dm = inf["tiefe"][v, u].astype(np.float32); ok &= (dm >= z - np.maximum(0.3, 0.04 * z)) & ~inf["stoer"][v, u]
        if inf.get("sky") is not None: ok &= ~inf["sky"][v, u]
        j = np.flatnonzero(ok)
        if not len(j): continue
        tol = float(inf.get("kt_tol") or KT_TOL_PX)
        # TRENNSCHAERFE des Partners (gemessen, nicht gesetzt): Parallaxe px je m an der Modellflaeche >= 2 x Toleranz / KT_MIN_M (die kleinste gemeldete
        # Abweichung verschiebt die Kante um >= 2 x Toleranz) und Kante nicht parallel zur Epipolarrichtung (sonst Treffer bei jeder Tiefe = kein Beleg)
        ua0, va0, _ = _kt_proj(X[j, ns], inf); ua1, va1, _ = _kt_proj(X[j, ns + 1], inf); ub0, vb0, _ = _kt_proj(X2[j, ns], inf)
        ev = np.stack([ua1 - ua0, va1 - va0], 1) / KT_SCHRITT_M; lv = np.stack([ub0 - ua0, vb0 - va0], 1)
        rate0 = np.linalg.norm(ev, axis=1); sw = np.abs(ev[:, 0] * lv[:, 1] - ev[:, 1] * lv[:, 0]) / np.maximum(rate0 * np.linalg.norm(lv, axis=1), 1e-9)
        j = j[(rate0 >= 2 * tol / KT_MIN_M) & (sw >= math.sin(math.radians(KT_EPI_GRAD)))]
        if not len(j): continue
        nah = _kt_nah(inf, tol)
        u1, v1, z1 = _kt_proj(X[j], inf); u2, v2, _ = _kt_proj(X2[j], inf)
        b_ = (((np.degrees(np.arctan2(v2 - v1, u2 - u1)) + 90.0) % 180.0) // 22.5).astype(np.int32) % 8
        ui = np.round(u1 - 0.5).astype(int); vi = np.round(v1 - 0.5).astype(int)
        im = okD[j] & (z1 > 0.3) & (ui >= 0) & (ui < inf["W"]) & (vi >= 0) & (vi < inf["H"]); ui = np.where(im, ui, 0); vi = np.where(im, vi, 0)
        hit = np.zeros(im.shape, bool)
        for i in range(8):
            s_ = im & (b_ == i)
            if s_.any(): hit[s_] = nah[i][vi[s_], ui[s_]]
        score[j] += hit; nvis[j] += 1; gesp.append((nb, j, hit, tol))
    sc = score - 1e-3 * np.abs(D)[None, :]; ist = np.argmax(sc, 1); best = score[np.arange(N), ist]
    weit = np.abs(D[None, :] - D[ist][:, None]) > KT_MIN_M + 1e-9; second = np.where(weit, score, 0).max(1)
    rand_g = int(math.ceil(KT_MIN_M / KT_SCHRITT_M))                                       # Gipfel am Rand des Suchbereichs = kein belegtes Maximum
    verortet = (best >= MIN_FOTOS - 1) & (best >= KT_HIT * nvis) & (second <= KT_EINDEUTIG * best) & (ist >= rand_g) & (ist <= nD - 1 - rand_g)
    dS = D[ist]; nul = np.abs(D) <= 0.5 * KT_MIN_M + 1e-9
    n_tr = np.zeros(N, np.int32); sig = [[] for _ in range(N)]
    for nb, j, hit, tol in gesp:
        m = verortet[j]
        if not m.any(): continue
        jj = j[m]; h = hit[m]; k = ist[jj]; r_ = np.arange(len(jj))
        am = h[r_, k] | h[r_, np.clip(k - 1, 0, nD - 1)] | h[r_, np.clip(k + 1, 0, nD - 1)]; an0 = h[:, nul].any(1)
        inf = infos[nb]; ua, va, _ = _kt_proj(X[jj, k], inf); u0, v0, _ = _kt_proj(P[jj], inf); us, vs_, _ = _kt_proj(X[jj, k] + KT_SCHRITT_M * d[jj], inf)
        sep = np.hypot(ua - u0, va - v0); rate = np.hypot(us - ua, vs_ - va) / KT_SCHRITT_M
        tr = am & ~an0 & (sep >= 2 * tol)
        n_tr[jj] += tr
        for q, s_ in zip(jj[tr], (tol / np.maximum(rate[tr], 1e-6))): sig[q].append(float(s_))
    sig_pt = np.array([np.median(s) if s else np.inf for s in sig])
    abw = verortet & (np.abs(dS) >= np.maximum(KT_MIN_M, KT_K * sig_pt)) & (n_tr >= MIN_FOTOS - 1)
    if vorn: abw &= dS < 0                                                                     # Koerper-Sweep buendelt nur Fotokanten VOR der Flaeche (dahinter = kantentiefe)
    passend = verortet & (np.abs(dS) < KT_MIN_M)
    sr = float(1.4826 * np.median(np.abs(dS[verortet] - np.median(dS[verortet])))) if verortet.sum() >= 10 else None
    PR.update(punkte=int(N), verortet=int(verortet.sum()), passend=int(passend.sum()), abweichend=int(abw.sum()),
                    unklar=int(verortet.sum() - passend.sum() - abw.sum()), streuung_verortet_m=None if sr is None else round(sr, 3),
                    unschaerfe_median_m=round(float(np.median(sig_pt[np.isfinite(sig_pt)])), 3) if np.isfinite(sig_pt).any() else None)
    if not vorn: KT_LETZTE.clear(); KT_LETZTE.update(P=P, ref=ref, nrs=nrs, D=dS, best=best, second=second, nvis=nvis, n_tr=n_tr, sig=sig_pt, verortet=verortet, abw=abw, passend=passend, score=score, Dgitter=D)
    befunde = []
    if abw.sum() >= MIN_FOTOS:
        vox = 0.5 * BUENDEL_M; lo = np.minimum(bounds[0], np.vstack([P, X[abw, ist[abw]]]).min(0)) - 2 * vox
        def schl(Q): ij = np.floor((Q - lo) / vox).astype(np.int64); return (ij[:, 0] * 100000 + ij[:, 1]) * 100000 + ij[:, 2]
        def ijk(kk): return kk // 10**10, (kk // 100000) % 100000, kk % 100000
        def nachbarn(kk):
            i, j_, l = ijk(kk); return [((i + a) * 100000 + j_ + b) * 100000 + l + c for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
        ia = np.flatnonzero(abw); Xa = X[ia, ist[ia]]; ka = schl(Xa); refs = {}
        for kk, r in zip(ka.tolist(), ref[ia].tolist()): refs.setdefault(kk, set()).add(r)
        kons = {kk for kk in refs if len(set().union(*[refs.get(n_, set()) for n_ in nachbarn(kk)])) >= MIN_FOTOS}
        iv = np.flatnonzero(verortet); kv = schl(P[iv])
        gesehen = set(); PR["gruppen"] = 0; PR["verworfen"] = {}
        vg = []                                                                                 # verworfene Gruppen (nie still: die 30 groessten in KT_PROBE)
        for s0 in sorted(kons):
            if s0 in gesehen: continue
            gr = [s0]; gesehen.add(s0); oi = 0
            while oi < len(gr):
                for n_ in nachbarn(gr[oi]):
                    if n_ in kons and n_ not in gesehen: gesehen.add(n_); gr.append(n_)
                oi += 1
            PR["gruppen"] += 1
            sel = ia[np.isin(ka, gr)]; dz = dS[sel]
            # Beleg-Foto: >= KT_MIN_PUNKTE Punkte; modus vorn bei KV_PUNKTE statt KT_PUNKTE Quellpunkten je Foto gleiche Belegdichte (KV_MIN_PUNKTE)
            je_f = np.bincount(ref[sel], minlength=len(nrs)); fotos = sorted(nrs[r] for r in np.flatnonzero(je_f >= (KV_MIN_PUNKTE if vorn else KT_MIN_PUNKTE)))
            vz = max(float((dz > 0).mean()), float((dz < 0).mean()))
            fp = set(schl(P[sel]).tolist()); fp_n = set().union(*[set(nachbarn(kk)) for kk in fp])
            # KONKURRENZ unter derselben Modellflaeche: alle verorteten Punkte dort (passend, diese Tiefe, andere Tiefe = Fehlzuordnung bei
            # Wiederholmustern) - die Gruppe muss die Mehrheit erklaeren
            vin = iv[np.isin(kv, list(fp_n))]; tm0 = float(np.median(dz))
            n_pass = int(passend[vin].sum()); gl_ = np.abs(dS[vin] - tm0) <= max(KT_MIN_M, 0.5 * abs(tm0)); n_gl = int(gl_.sum()); anteil = n_gl / max(1, len(vin))
            n_kon = None
            if vorn:
                # FREIRAUM (modus vorn): ein verorteter Punkt anderer Tiefe widerspricht dem Koerper nur, wenn sein Sehstrahl (verorteter Punkt -> Kamera)
                # durch einen Ort laeuft, an dem die Gruppe Fotokanten verortet hat (Feinvoxel KV_FREI_M, ohne Nachbarn) - dann saehe dieses Foto durch
                # den Koerper hindurch. Wand neben dem Koerper ist kein Widerspruch (grobe Voxel + Nachbarn machten 1,2 m breite Koerper: Test K1 0,35).
                fv = KV_FREI_M; flo = lo
                def schl_f(Q_): ij = np.floor((Q_ - flo) / fv).astype(np.int64); return (ij[:, 0] * 100000 + ij[:, 1]) * 100000 + ij[:, 2]
                gv_n = np.unique(schl_f(X[sel, ist[sel]]))
                # Konkurrenten: ALLE verorteten Punkte anderer Tiefe in Reichweite (ein schraeger Blick durch den Koerper trifft die Wand seitlich versetzt,
                # nicht unter dessen Fussabdruck) - Reichweite 2 x Gruppentiefe + BUENDEL_M um die Gruppenmitte
                mg0 = np.median(X[sel, ist[sel]], 0); Xv = X[iv, ist[iv]]
                ab_ = iv[(np.linalg.norm(Xv - mg0, axis=1) <= 2 * abs(tm0) + BUENDEL_M) & (np.abs(dS[iv] - tm0) > max(KT_MIN_M, 0.5 * abs(tm0)))]; n_kon = 0
                if len(ab_):
                    Xk = X[ab_, ist[ab_]]; rk = C[ref[ab_]] - Xk; lk = np.linalg.norm(rk, axis=1); rk = rk / np.maximum(lk, 1e-9)[:, None]
                    s_ = np.arange(0.5 * fv, abs(tm0) + 2 * vox, 0.5 * fv)
                    ks = schl_f((Xk[:, None, :] + s_[None, :, None] * rk[:, None, :]).reshape(-1, 3)).reshape(len(ab_), len(s_))
                    n_kon = int((np.isin(ks, gv_n) & (s_[None, :] < lk[:, None])).any(1).sum())
                anteil_flaeche = anteil; anteil = n_gl / max(1, n_gl + n_kon)   # Annahme: Freiraum; Gewicht: Anteil unter der Flaeche (s. Schwere)
                # SICHTANTEIL + STOERER (s. kv_sicht_probe): Kasten der Quellpunkte = Fussabdruck + Parallaxe der Gruppentiefe (schraeger Blick trifft die
                # Wand um bis zu |Tiefe| versetzt), mindestens BUENDEL_M
                rk_ = max(BUENDEL_M, abs(tm0)); sp = kv_sicht_probe(X[sel, ist[sel]], infos, fotos, (P[sel].min(0) - rk_, P[sel].max(0) + rk_))
                # RAHMEN (Ebenenversatz gegen Koerper): Ring um den Fussabdruck (BUENDEL_M breit, Modellpunkte) - ein Koerper hat einen Umriss, daneben
                # sehen die Fotos die Flaeche in Modelltiefe; liegt der Rahmen ebenso in Gruppentiefe (oder fehlt er), ist die Gruppe flaechig
                ring = set(fp_n)
                for _ in range(int(math.ceil(BUENDEL_M / vox))): ring |= set().union(*[set(nachbarn(kk)) for kk in ring])
                ring -= set(fp_n); vr = iv[np.isin(kv, list(ring))]
                rahmen = dict(verortet=int(len(vr)), passend=int(passend[vr].sum()), gruppentiefe=int((np.abs(dS[vr] - tm0) <= max(KT_MIN_M, 0.5 * abs(tm0))).sum()))
                rahmen["anteil_gruppentiefe"] = round(rahmen["gruppentiefe"] / max(1, rahmen["verortet"]), 2)
                vk_ = iv[np.isin(kv, list(fp))]; rahmen["kern_verortet"] = int(len(vk_))
                gk_ = np.abs(dS[vk_] - tm0) <= max(KT_MIN_M, 0.5 * abs(tm0)); kz_, inv_ = np.unique(kv[np.isin(kv, list(fp))], return_inverse=True)
                n_z = np.bincount(inv_, minlength=len(kz_)); g_z = np.bincount(inv_, weights=gk_.astype(float), minlength=len(kz_))
                rahmen["zellen"] = int(len(kz_)); rahmen["zellen_dominiert"] = int((g_z >= 0.5 * n_z).sum())
                rahmen["kern_anteil"] = round(int((np.abs(dS[vk_] - tm0) <= max(KT_MIN_M, 0.5 * abs(tm0))).sum()) / max(1, len(vk_)), 2)
            # GETRENNTE Ausgangsfotos: Serienbilder vom selben Standpunkt und fast gleiche Fernblicke sind EIN Beleg. Foto j zaehlt neu, wenn es jedes schon
            # gezaehlte Foto k TRENNT (gleiche Definition wie beim Partner): KT_MIN_M entlang des Strahls von k verschiebt die Gruppenmitte in j um >= 2 x Toleranz
            # modus vorn: getrennt an der GRUPPENTIEFE (die behauptete Abweichung muss die Fotos trennen, nicht die kleinste meldbare KT_MIN_M)
            mg = np.median(X[sel, ist[sel]], 0); keep = []; dm_ = max(KT_MIN_M, abs(tm0)) if vorn else KT_MIN_M
            for nr in fotos:
                inf = infos[nr]; tj = 2 * float(inf.get("kt_tol") or KT_TOL_PX); uj0, vj0, _ = _kt_proj(mg, inf)
                def trennt(k_):
                    r_ = mg - C[nrs.index(k_)]; r_ = r_ / max(np.linalg.norm(r_), 1e-9); uj, vj, _ = _kt_proj(mg + dm_ * r_, inf)
                    return math.hypot(float(uj - uj0), float(vj - vj0)) >= tj
                if all(trennt(k_) for k_ in keep): keep.append(nr)
            grund = None; ue = umriss_erklaert(X[sel, ist[sel]], infos) if vorn else None
            if vorn and tm0 >= 0: grund = "hinten"                                              # Fotokanten hinter der Flaeche = kantentiefe-Fall, nicht Koerper
            elif vorn and any(np.linalg.norm(mg - np.asarray(b_["kanten_mitte"], float)) <= BUENDEL_M for b_ in bekannt): grund = "schon_kantentiefe"
            elif vorn and ue >= 0.5: grund = "modellumriss"     # Partnerkanten = modellierter Tiefensprung (s. umriss_erklaert)
            elif len(fotos) < MIN_FOTOS: grund = "fotos"
            elif vorn and sp["stoer_anteil"] >= KV_SICHT: grund = "stoerer"   # Gruppe verortet einen Baum/Mast/Fahrzeug (s. kv_sicht_probe)
            elif vorn and sp["sicht_anteil"] < KV_SICHT: grund = "sicht"      # Kante fehlt in der Mehrheit der Fotos, die die Stelle frei sehen (K2)
            elif len(keep) < MIN_FOTOS: grund = "getrennt"
            elif vz < KT_VORZEICHEN: grund = "vorzeichen"
            elif anteil < KT_ANTEIL: grund = "anteil"
            if vorn:                                                                            # S04: Kandidatenort fuer die Ortsprobe (Fussabdruck + Kanten + Parallaxe)
                Qo = np.vstack([P[sel], X[sel, ist[sel]]]); ro = max(BUENDEL_M, abs(tm0))
                KV_GRUPPEN.append(dict(grund=grund or "befund", punkte=int(len(sel)), fotos=len(fotos), mitte=np.round(np.median(P[sel], 0), 2).tolist(),
                                       kasten=[np.round(Qo.min(0) - ro, 2).tolist(), np.round(Qo.max(0) + ro, 2).tolist()]))
            if grund:
                PR["verworfen"][grund] = PR["verworfen"].get(grund, 0) + 1
                vg.append(dict(grund=grund, punkte=int(len(sel)), mitte=np.round(np.median(P[sel], 0), 2).tolist(), tiefe_m=round(float(np.median(dz)), 2),
                               fotos=len(fotos), getrennt=len(keep), vorzeichen=round(vz, 2), anteil=round(anteil, 2), **({} if n_kon is None else dict(konflikt=n_kon, anteil_flaeche=round(anteil_flaeche, 2), sicht=sp, rahmen=rahmen))))
                continue
            Pm = P[sel]; tm = float(np.median(dz)); lo_, hi_ = np.percentile(Pm, 5, axis=0), np.percentile(Pm, 95, axis=0)
            fl = len(fp) * vox * vox; Ps = Pm[np.random.default_rng(1).choice(len(Pm), min(60, len(Pm)), replace=False)]
            n_vis = sum(1 for k_, inf in infos.items() if k_ in fotos or sichtbar(Ps, inf) >= 0.5)
            # modus vorn: Schwere mit dem Anteil UNTER DER FLAECHE (wie viel der dortigen Beobachtungen der Koerper erklaert) - eine Fehlzuordnung im
            # Quaderraster besteht die Freiraum-Probe (8 Punkte, kaum Strahlen durch 0,2-m-Voxel), erklaert aber nur wenige Beobachtungen (Test K1b 0,07)
            schwere = (anteil_flaeche if vorn else anteil) * (math.sqrt(fl) + TEIL_GEWICHT * min(1.0, abs(tm) / BUENDEL_M))
            fl_ = []
            for nr in fotos:
                q = sel[ref[sel] == nrs.index(nr)]; uv = quelle_(infos[nr])["uv"][q - np.searchsorted(ref, nrs.index(nr))]
                fl_.append(dict(nr=nr, P=P[q].astype(np.float32), fl_m2=float(len(q)), box=[int(uv[:, 0].min()), int(uv[:, 1].min()), int(uv[:, 0].max()) + 1, int(uv[:, 1].max()) + 1]))
            art_ = "kantentiefe"
            if vorn:
                # EBENENVERSATZ statt Koerper (M1 10.12., echt neu4 #14 Sued 88 m2 / #20 Nord 36 m2: Fotokanten ueber die ganze Wand 0,8-1,1 m davor): ein
                # Koerper hat einen UMRISS - im Rahmen um seinen Fussabdruck sehen die Fotos die Flaeche in Modelltiefe, Gruppentiefe ist dort seltener als
                # innen. Fehlt der Rahmen (Gruppe deckt die Flaeche) oder liegt er ebenso oft in Gruppentiefe (>= KV_SICHT x innen), ist die Gruppe
                # FLAECHIG: Ebene der Modellflaeche versetzt oder Wiederholmuster-Fehlzuordnung - Art 'ebenenversatz', kein fehlender Koerper.
                flaechig = (rahmen["verortet"] < KV_MIN_PUNKTE or rahmen["anteil_gruppentiefe"] >= KV_SICHT * anteil_flaeche
                            or rahmen["zellen_dominiert"] < KV_SICHT * rahmen["zellen"])
                art_ = "ebenenversatz" if flaechig else "fehlt_koerper"; PR[art_] = PR.get(art_, 0) + 1
            befunde.append(dict(art=art_, fotos=fotos, n_fotos=len(fotos), n_sichtbar=int(n_vis), quote=round(len(fotos) / max(1, n_vis), 2),
                                mitte=np.round(np.median(Pm, 0), 2).tolist(), kanten_mitte=np.round(np.median(X[sel, ist[sel]], 0), 2).tolist(), tiefe_m=round(tm, 2),
                                duenn=False, wolke_m=None, flach=False, foto_klassen={}, kasten=[np.round(lo_, 2).tolist(), np.round(hi_, 2).tolist()],
                                flaeche_m2=round(fl, 3), ausdehnung_m=round(float(np.linalg.norm(hi_ - lo_)) + vox, 2), abweichung_m=round(abs(tm), 3),
                                teilgroesse_m=None, rel_teil=None, schwere=round(float(schwere), 3),
                                punkte_modell=np.round(Pm[:: max(1, len(Pm) // 40)][:40], 2).tolist(), punkte_kante=np.round(X[sel, ist[sel]][:: max(1, len(sel) // 40)][:40], 2).tolist(),
                                kantentiefe=dict(getrennte_fotos=len(keep), punkte=int(len(sel)), verortet_unter_flaeche=int(len(vin)), passend_unter_flaeche=n_pass, anteil=round(anteil, 2), vorzeichen=round(vz, 2),
                                                 unschaerfe_m=round(float(np.median(sig_pt[sel])), 3), trennende_partner=int(np.median(n_tr[sel])),
                                                 **({} if n_kon is None else dict(freiraum_konflikt=n_kon, anteil_flaeche=round(anteil_flaeche, 2), umriss_erklaert=round(ue, 2), getrennt_bei_m=round(dm_, 2), sicht=sp, rahmen=rahmen))),
                                _flecken=fl_, _teilpunkte=Pm.astype(np.float32)))
        if vorn and ORTSPROBE:
            # S04 KEIME (nur Kandidatenorte der Ortsprobe, kein Befund): zusammenhaengende Voxel abweichender Punkte AUSSERHALB der Konsens-Gruppen, in denen
            # schon EIN Foto Beleg-Dichte hat (>= KV_MIN_PUNKTE) - im festen Fotosatz sehen oft nur 1-2 Fotos die Stelle (Brunnen 20 von 105 tauglichen)
            gesehen_k = set(kons); n_keim = 0
            for s0 in sorted(refs):
                if s0 in gesehen_k: continue
                gr = [s0]; gesehen_k.add(s0); oi = 0
                while oi < len(gr):
                    for n_ in nachbarn(gr[oi]):
                        if n_ in refs and n_ not in gesehen_k: gesehen_k.add(n_); gr.append(n_)
                    oi += 1
                sel = ia[np.isin(ka, gr)]; je_f = np.bincount(ref[sel], minlength=len(nrs))
                if je_f.max() < KV_MIN_PUNKTE: continue
                Qo = np.vstack([P[sel], X[sel, ist[sel]]]); ro = max(BUENDEL_M, abs(float(np.median(dS[sel])))); n_keim += 1
                KV_GRUPPEN.append(dict(grund="keim", punkte=int(len(sel)), fotos=int((je_f >= KV_MIN_PUNKTE).sum()), mitte=np.round(np.median(P[sel], 0), 2).tolist(),
                                       kasten=[np.round(Qo.min(0) - ro, 2).tolist(), np.round(Qo.max(0) + ro, 2).tolist()]))
            PR["keime"] = n_keim
    if abw.sum() >= MIN_FOTOS: PR["verworfen_gruppen"] = sorted(vg, key=lambda g: -g["punkte"])[:30]
    PR.update(befunde=len(befunde), sekunden=round(time.time() - t0, 1))
    print(f"  {'KOERPER VOR FLAECHE' if vorn else 'KANTENTIEFE'}: { {k: v for k, v in PR.items() if k != 'verworfen_gruppen'} }", flush=True)
    return sorted(befunde, key=lambda b: -b["schwere"])


def ort_zugelassen(objp, obj, root, rv=None):
    """S04 (10.12.2026): ALLE zugelassenen Kameras fuer Ortsproben = fotokanten_tor.kameras_waehlen OHNE Obergrenze (SfM 'gut' + 'kanten_gut' mit gleicher
    Pose-Kennung, kamera_kanten_guete), OHNE Kasten-Test des ganzen Modells (eine Nahaufnahme eines Orts zeigt das Modell nie zu 60 % / MIN_BILDANTEIL).
    rv: nur Kameras dieses Rahmens. -> (Liste, Zaehler posen/zugelassen/nicht_zugelassen/anderer_rahmen) - nie still."""
    alle, _ = FK.kameras_waehlen(objp, obj, root, 10 ** 9, None)
    od = os.path.dirname(os.path.abspath(objp)); n_posen = 0
    for kp in glob.glob(os.path.join(od, "messprotokoll", "K-*.json")):
        try: n_posen += int("rvec" in (json.load(open(kp)).get("kamera") or {}))
        except Exception: pass
    Z = dict(posen=n_posen, zugelassen=len(alle), nicht_zugelassen=n_posen - len(alle))
    if rv is not None:
        gl = [c for c in alle if np.linalg.norm(np.asarray(c["k"].get("rahmen_verschiebung") or [0, 0, 0], float) - np.asarray(rv, float)) <= 1e-6]
        Z["anderer_rahmen"] = len(alle) - len(gl); Z["zugelassen"] = len(gl); alle = gl
    return alle, Z


def ort_kandidaten(gruppen):
    """Kandidatenorte der Ortsprobe: Gruppen des ersten Koerper-Sweeps (KV_GRUPPEN) ohne anderes Urteil (ORT_GRUENDE_AUS). Reihenfolge: Befund zuerst,
    dann nach Punktzahl (Budget/ORT_MAX_ORTE treffen die schwaechsten). Eine Gruppe, deren Mitte im Kasten eines schon gewaehlten Orts liegt, wird
    diesem zugeschlagen (dessen Quellen decken sie ab). KEIN Ketten-Vereinen ueberlappender Kaesten: echt 10.12. (kurz_20261210_113528) wuchsen
    127 Kandidaten so zu EINEM Ort ueber den ganzen Turm (21 x 22 x 45 m) - 24 Kameras fuer alles, Brunnen nie einzeln geprobt."""
    G = sorted([g for g in gruppen if g["grund"] not in ORT_GRUENDE_AUS], key=lambda g: (g["grund"] != "befund", -g["punkte"]))
    L = []
    for g in G:
        m = np.asarray(g["mitte"], float)
        o = next((o for o in L if (m >= o["kasten"][0]).all() and (m <= o["kasten"][1]).all()), None)
        if o is not None: o["gruppen"].append(g); continue
        L.append(dict(kasten=[np.asarray(g["kasten"][0], float), np.asarray(g["kasten"][1], float)], gruppen=[g]))
    for o in L: o["befund"] = any(g["grund"] == "befund" for g in o["gruppen"]); o["punkte"] = sum(g["punkte"] for g in o["gruppen"])
    return L


def ort_kameras(kand, kasten, sh, NB, n=None):
    """Kameras fuer EINEN Ort aus allen zugelassenen: erfindung_tor.kameras_fuer_raum (Ort im Bild, Strahl zum Ort trifft das gebaute Modell erst am Ort,
    Reihenfolge nach Projektionsgroesse), dann RUNDLAUF ueber Standpunkte (Kamerazentren < ORT_STANDPUNKT_M = einer) bis n (ORT_MAX_KAM): erst je Standpunkt
    die groesste Ansicht, dann die zweite ... - Serienbilder verdraengen keine anderen Blickrichtungen. Stoerer werden NICHT vorab je Kamera verworfen:
    der Sweep sperrt sie punktweise (Stoerermaske je Pixel), kv_sicht_probe zaehlt verdeckte Fotos im Nenner. -> (Liste nr, Zaehler)."""
    import erfindung_tor as ERFT
    lo, hi = np.asarray(kasten[0], float), np.asarray(kasten[1], float)
    kk = [dict(xy=[[lo[0], lo[1]], [hi[0], lo[1]], [hi[0], hi[1]], [lo[0], hi[1]]], z=[float(lo[2]), float(hi[2])])]
    nrs, Z = ERFT.kameras_fuer_raum(kand, kk, np.asarray(sh, float), NB, 10 ** 9)
    C = {c["nr"]: np.asarray(c["C"], float).ravel() for c in kand}; gr = []
    for nr in nrs:
        for g in gr:
            if np.linalg.norm(C[nr] - C[g[0]]) < ORT_STANDPUNKT_M: g.append(nr); break
        else: gr.append([nr])
    n = n or ORT_MAX_KAM; wahl = []; r = 0
    while len(wahl) < n and any(len(g) > r for g in gr):
        for g in gr:
            if len(g) > r and len(wahl) < n: wahl.append(g[r])
        r += 1
    Z = dict(Z, standpunkte=len(gr), gewaehlt=len(wahl), standpunkte_gewaehlt=min(len(gr), len(wahl)))
    return wahl, Z


def _info_modellrahmen(info, sh):
    """Wie main nach foto_messen: Kantenpunkte und Kamera vom Kamerarahmen (Modell + sh) in den Modellrahmen; Teile, die nur die Flecken-Konvergenz
    braucht, fallen weg (Speicher)."""
    s32 = np.asarray(sh, np.float32); kt = info.get("kt")
    for q in ([] if kt is None else [kt, kt.get("vorn")]):
        if q is not None: q["P"] = q["P"] - s32; q["P2"] = q["P2"] - s32
    info["t"] = info["t"] + info["R"] @ np.asarray(sh, float)
    for k in ("abd", "fu_roh", "fu_fremd"): info.pop(k, None)
    return info


def ortsprobe(infos, gruppen, vorher, bounds_m, bekannt, mesh, ray, sh, hdirs, seg_dir, segnamen, breite, kand, kand_z, himmel_neu=None):
    """ORTSPROBE (S04 10.12.2026): Koerper-Sweep je Kandidatenort mit Kameras aus ALLEN zugelassenen (ort_kameras) statt dem festen Fotosatz der
    Flecken-Konvergenz. Je Ort: fehlende Fotos messen (foto_messen; globale Zaehler REST/RESTKARTE/... werden danach zurueckgesetzt, die Konvergenz-
    Messung bleibt bitgleich), Quellen = Koerper-Sweep-Kantenpunkte (kt vorn) im Ort-Kasten (gleiche Punktdichte wie der erste Sweep), kantentiefe(modus='vorn') nur ueber die
    Ort-Kameras. Orte ueber ORT_BUDGET behalten das Urteil des ersten Sweeps (vorher), gezaehlt. -> (Befunde, Zusatz-infos fuer Bilder, Bericht je Ort)."""
    import copy
    t0 = time.time(); orte = ort_kandidaten(gruppen); NB = (ray, mesh); kd = {c["nr"]: c for c in kand}
    budget = ORT_BUDGET; neu_alle = []
    for j, o in enumerate(orte):
        if j >= ORT_MAX_ORTE: o.update(wahl=[], Z=dict(grenze=f"mehr als ORT_MAX_ORTE {ORT_MAX_ORTE} Orte"), aus=True); continue
        o["wahl"], o["Z"] = ort_kameras(kand, o["kasten"], sh, NB)
        neu = [nr for nr in o["wahl"] if nr not in infos and nr not in neu_alle]
        o["aus"] = len(neu) > budget
        if o["aus"]: o["Z"]["budget"] = f"{len(neu)} neue Fotos > Restbudget {budget}"; continue
        budget -= len(neu); neu_alle += neu
    if neu_alle and seg_dir: segnamen = seg_rechnen([kd[nr] for nr in neu_alle], seg_dir, breite) or segnamen
    fehlt = [(nr, kd[nr]["foto"]) for nr in neu_alle if isinstance(FK.himmel_laden(hdirs, nr, 4, 4), str)]
    if fehlt and himmel_neu:
        os.makedirs(himmel_neu, exist_ok=True); lst = os.path.join(himmel_neu, ".fehlt_ort_%d.json" % os.getpid()); json.dump(fehlt, open(lst, "w"))
        subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fotokanten_tor.py"), "--nur_himmel", lst, himmel_neu], check=False)
        os.remove(lst); hdirs = list(hdirs) + [himmel_neu]
    sn = copy.deepcopy((REST, RESTKARTE, RK_FOTOS, RK_C, NACHBAR_PX, NACHBAR_HIMMEL_PX, NACHBAR_UNTER_DACH, ZEITV_PX))
    offen = {}
    for o in orte:
        if not o["aus"]:
            for nr in o["wahl"]: offen[nr] = offen.get(nr, 0) + 1
    extra = {}; fehl = {}; befunde = []; bericht = []; behalten = set()
    def in_k(p, k): return bool((np.asarray(p, float) >= k[0]).all() and (np.asarray(p, float) <= k[1]).all())
    try:
        for i, o in enumerate(orte):
            lo, hi = o["kasten"]; Z = dict(o["Z"], zugelassen=kand_z.get("zugelassen"))
            gz = [dict(grund=g["grund"], mitte=g["mitte"], punkte=g["punkte"], fotos=g["fotos"]) for g in o["gruppen"]]
            if o["aus"]:
                b_ = [b for b in vorher if in_k(b["mitte"], o["kasten"])]; befunde += b_
                bericht.append(dict(ort=i + 1, kasten=[lo.round(2).tolist(), hi.round(2).tolist()], gruppen=gz, trichter=dict(Z, gemessen=0), urteil="fester Fotosatz (Budget)",
                                    befunde=[(b["art"], b["mitte"], b["schwere"]) for b in b_])); continue
            for nr in o["wahl"]:
                if nr in infos or nr in extra or nr in fehl: continue
                r, g = foto_messen(kd[nr], mesh, ray, hdirs, seg_dir, segnamen, breite)
                if r is None: fehl[nr] = g; continue
                extra[nr] = _info_modellrahmen(r[1], sh)
            io = {}; n_quelle = 0
            for nr in o["wahl"]:
                inf = infos.get(nr) or extra.get(nr)
                if inf is None or inf.get("kt") is None or inf["kt"].get("vorn") is None: continue
                # Quellen = die Koerper-Sweep-Punkte des Fotos (kv_auswahl ueber seine ganze Ansicht, wie im ersten Sweep) IM Ort-Kasten: gleiche
                # Punktdichte wie dort, KV_MIN_PUNKTE bleibt kalibriert (ein dichterer Ort-Vorrat paarte Fugen zu Belegen: Nullkontrolle K2 rot, S 1,07)
                V = inf["kt"]["vorn"]; s_ = np.flatnonzero(((V["P"] >= lo) & (V["P"] <= hi)).all(1))
                io[nr] = dict(inf, kt=dict(inf["kt"], vorn={k: V[k][s_] for k in ("uv", "P", "P2")})); n_quelle += int(len(s_) >= KV_MIN_PUNKTE)
            Z.update(gemessen=len(io), messfehler=sum(1 for nr in o["wahl"] if nr in fehl), ohne_kantenpunkte_am_ort=len(io) - n_quelle,
                     aus_festem_satz=sum(1 for nr in io if nr in infos))
            b_ = kantentiefe(io, bounds_m, modus="vorn", bekannt=bekannt) if len(io) >= MIN_FOTOS else []
            pr = {k: v for k, v in KV_PROBE.items() if k != "verworfen_gruppen"}; vg = (KV_PROBE.get("verworfen_gruppen") or [])[:5]
            b_ = [b for b in b_ if in_k(b["mitte"], o["kasten"])]
            # Kaesten benachbarter Orte ueberlappen: dieselbe Gruppe nur einmal (erster Ort zaehlt; Orte sind nach Gewicht sortiert)
            b_ = [b for b in b_ if not any(np.linalg.norm(np.asarray(b["kanten_mitte"]) - np.asarray(q["kanten_mitte"])) <= BUENDEL_M for q in befunde)]
            for b in b_: b["ortsprobe"] = i + 1; behalten |= set(b["fotos"])
            befunde += b_
            bericht.append(dict(ort=i + 1, kasten=[lo.round(2).tolist(), hi.round(2).tolist()], gruppen=gz, trichter=Z, kameras=list(io), probe=pr, verworfen_gruppen=vg,
                                urteil="ortsprobe", befunde=[(b["art"], b["mitte"], b["schwere"], b["n_fotos"], b["kantentiefe"]["getrennte_fotos"]) for b in b_]))
            print(f"  ORTSPROBE {i + 1}/{len(orte)} {np.round(0.5 * (lo + hi), 1).tolist()}: zugelassen {Z['zugelassen']}, im Bild {Z['im_bild']}, frei {Z['frei']}, "
                  f"verdeckt {Z['verdeckt']}, Standpunkte {Z['standpunkte']} -> gewaehlt {Z['gewaehlt']} ({Z['standpunkte_gewaehlt']} Standpunkte, {Z['aus_festem_satz']} aus dem festen Satz), "
                  f"gemessen {Z['gemessen']} (Fehler {Z['messfehler']}, ohne Kantenpunkte am Ort {Z['ohne_kantenpunkte_am_ort']}) -> {len(b_)} Befunde {[(b['art'], b['n_fotos']) for b in b_]} "
                  f"| verworfen {pr.get('verworfen')}", flush=True)
            for nr in o["wahl"]:
                if nr in offen:
                    offen[nr] -= 1
                    if offen[nr] <= 0 and nr not in behalten: extra.pop(nr, None)
    finally:
        for ziel, quelle in zip((REST, RESTKARTE, RK_FOTOS, RK_C, NACHBAR_PX, NACHBAR_HIMMEL_PX, NACHBAR_UNTER_DACH, ZEITV_PX), sn): ziel.clear(); ziel.update(quelle)
    extra = {k: v for k, v in extra.items() if k in behalten}
    print(f"  ORTSPROBE: {len(orte)} Orte ({sum(o['aus'] for o in orte)} ueber Budget/Ortgrenze), {len(neu_alle)} Fotos neu gemessen ({len(fehl)} nicht messbar), "
          f"{len(befunde)} Befunde, {time.time() - t0:.0f} s", flush=True)
    return befunde, extra, bericht


def video_quelle(nr):
    """Videoquelle eines Bildnamens (Konvention der Kette: <clip>__vf_NNN, wie kamera_gelaende/haufen_herkunft); None = Einzelfoto."""
    return nr.split("__vf_")[0] if "__vf_" in nr else None


def bildfest_probe(fl_, infos, art="fehlt_kante"):
    """BILDFESTE EINBLENDUNG (Fleck auto12051636#9: Video-Untertitel 'AROUND'/'ENTRANCE', alle 7 Fotos aus einem Video). Ein Bauwerk ist weltfest: bewegt
    sich die Kamera, wandert es im Bild. Eine Einblendung ist bildfest. Je Bild a einer Videoquelle mit >= MIN_FOTOS Bildern in der Gruppe: Partner b
    (gleiche Quelle, gleiche Bildgroesse) zaehlt, wenn >= BILDFEST_ANTEIL der Fleckpixel von a an DERSELBEN Pixelstelle auf der fehlt_kante-Maske von b
    liegen (<= tol_med_px), der 3D-Punkt des Flecks (Modelltiefe in a) in b um > 2 x tol_med_px woanders abgebildet wird (Kamera hat sich bewegt) UND die
    weltfeste Hypothese (3D-Fleckpunkte in b projiziert) die Maske SCHLECHTER erklaert als die Pixelstelle (Trefferanteil kleiner; sonst Linie parallel zur
    Kamerafahrt, z. B. waagerechtes Band bei seitlicher Fahrt: weltfest 1,00 >= bildfest - zaehlt nicht).
    a ist bildfest bei >= MIN_FOTOS - 1 Partnern. Gruppe bildfest, wenn >= MIN_FOTOS bildfeste Bilder >= BILDFEST_ANTEIL der Gruppenfotos sind; sonst
    werden >= MIN_FOTOS bildfeste Bilder aus der Gruppe genommen und der Rest neu gewertet (Fleck #9: 3 Videobilder + 4 Einzelfotos).
    Rueckgabe (ja, probe-dict, Liste der bildfesten Bilder)."""
    je = {}
    for x in fl_:
        if x["nr"] in infos and video_quelle(x["nr"]): je.setdefault(x["nr"], []).append(x)
    clips = {}
    for nr in je: clips.setdefault(video_quelle(nr), []).append(nr)
    fest = []
    for nrs in clips.values():
        if len(nrs) < MIN_FOTOS: continue
        for a in nrs:
            uv = np.concatenate([x["uv"] for x in je[a]]).astype(int); P3 = np.concatenate([x["P"] for x in je[a]]).astype(float); c3 = np.median(P3, 0)
            Ia = infos[a]; pa = np.median(uv, 0); n_ok = 0
            for b in nrs:
                Ib = infos[b]
                if b == a or (Ib["W"], Ib["H"]) != (Ia["W"], Ia["H"]): continue
                dt = _maske_dt(Ib, art)
                if dt is None: continue
                r = max(2.0, float(Ib.get("tol_med_px") or 2.0))
                u_ = np.clip(uv[:, 0], 0, Ib["W"] - 1); v_ = np.clip(uv[:, 1], 0, Ib["H"] - 1)
                stabil = float((dt[v_, u_] <= r).mean())
                ub, vb, _, ok = _projektion(c3[None], Ib)
                if not (ok[0] and stabil >= BILDFEST_ANTEIL and math.hypot(ub[0] - pa[0], vb[0] - pa[1]) > 2 * r): continue
                uw, vw, _, okw = _projektion(P3, Ib)
                if float((okw & (dt[vw, uw] <= r)).mean()) < stabil: n_ok += 1                           # bildfest erklaert die Maske besser als weltfest
            if n_ok >= MIN_FOTOS - 1: fest.append(a)
    fotos = {x["nr"] for x in fl_}
    ja = len(fest) >= MIN_FOTOS and len(fest) >= BILDFEST_ANTEIL * len(fotos)
    return ja, dict(videobilder=len(je), bildfest=len(fest), fotos=len(fotos), quellen=len(clips)), sorted(fest)


def gruppe_werten(art, fl_, ant, P, infos, grundriss=None, _bildfest_geprueft=False):
    """Eine Konsens-Gruppe (verschiedene Fotos, gleiche 3D-Stelle) -> [Befund] oder [] (zu wenige Fotos / Quote zu klein).
    Flaeche je Foto = Summe (Fleckflaeche x Anteil des Flecks im Konsens)."""
    fotos = sorted({x["nr"] for x in fl_})
    if len(fotos) < MIN_FOTOS_DUENN: return []
    Ps = P[np.random.default_rng(1).choice(len(P), min(60, len(P)), replace=False)]
    n_vis = sum(1 for inf in infos.values() if (inf["nr"] in fotos) or sichtbar(Ps, inf) >= 0.5)
    quote = len(fotos) / max(1, n_vis)
    duenn = len(fotos) < MIN_FOTOS
    if duenn and (n_vis > MIN_FOTOS or quote < 0.99): return []                          # 2 Fotos nur, wenn kaum mehr Fotos die Stelle sehen und beide zeigen
    if quote < MIN_QUOTE: return []
    je = {}
    for x, a_ in zip(fl_, ant): je.setdefault(x["nr"], []).append((x, a_))
    fl = float(np.median([sum(x["fl_m2"] * a_ for x, a_ in v) for v in je.values()]))
    lo, hi = np.percentile(P, 5, axis=0), np.percentile(P, 95, axis=0); aus = float(np.linalg.norm(hi - lo)) + 0.5 * BUENDEL_M
    teil = float(np.median([np.median([x["teil_m"] for x, _ in v]) for v in je.values()]))
    abw = float(np.median([np.median([x["abw_m"] for x, _ in v]) for v in je.values()]))
    rel = min(1.0, aus / max(teil, 0.1)) if np.isfinite(teil) and teil > 0 else 0.5
    kl = {}
    for x, a_ in zip(fl_, ant):
        for k_, c_ in (x.get("klassen") or {}).items(): kl[k_] = kl.get(k_, 0) + c_ * a_
    s_ = sum(kl.values()) or 1
    # Schwere: absolute Flaeche + RELATIV zum Teil (kleines Teil, kleiner Fleck zaehlt trotzdem); Wolken-Gegenprobe flach -> fehlt_kante gedaempft
    sf = math.sqrt(fl); tr = min(1.0, sf / teil) if np.isfinite(teil) and teil > 0 else 0.0
    schwere = quote * (sf + TEIL_GEWICHT * tr) * (1 + 2 * rel) * (0.5 if duenn else 1.0)
    wl = [x["wolke_m"] for x in fl_ if x.get("wolke_m") is not None]; wm = float(np.median(wl)) if len(wl) >= 2 else None
    flach = wm is not None and abs(wm) < FLACH_M
    rampe, band_w = flach_rampe(wm, wl)                                                     # 0 = sicher flach .. 1 = sicher Form (weiches Band, WER178)
    if art in ("fehlt_kante", "fehlt_bogen"): schwere *= FLACH_DAEMPFUNG + (1.0 - FLACH_DAEMPFUNG) * rampe
    b = dict(art=art, fotos=fotos, n_fotos=len(fotos), n_sichtbar=int(n_vis), quote=round(quote, 2), mitte=np.round(np.median(P, 0), 2).tolist(),
             duenn=duenn, wolke_m=None if wm is None else round(wm, 2), flach=flach, flach_rampe=round(rampe, 3), flach_band_m=None if band_w is None else round(band_w, 3),
             foto_klassen={k_: round(v_ / s_, 2) for k_, v_ in sorted(kl.items(), key=lambda kv: -kv[1])[:4]},
             kasten=[np.round(lo, 2).tolist(), np.round(hi, 2).tolist()], flaeche_m2=round(fl, 3), ausdehnung_m=round(aus, 2),
             abweichung_m=round(abw, 3), teilgroesse_m=round(teil, 2) if np.isfinite(teil) else None, rel_teil=round(rel, 2),
             schwere=round(float(schwere), 3), _flecken=[x for x, a_ in zip(fl_, ant) if a_ > 0.2] or list(fl_))
    if art == "fehlt_umriss" and grundriss is not None:
        b["fremd"], b["fremd_probe"] = fremd_probe(P, fotos, infos, grundriss)
        if b["fremd"] == "belegt": b.update(art="fremd_umriss", schwere_roh=b["schwere"], schwere=0.0)
    if art == "zuviel_umriss":   # 07.12. AF3: beidseitig - Kamerarest an kleinen, hohen Teilen (Fleck main1206d#1 Knauf)
        kr, b["umriss_probe"] = umriss_probe(P, infos)
        if kr: b.update(art="kamerarest_umriss", schwere_roh=b["schwere"], schwere=0.0)
    if art in ("fehlt_kante", "fehlt_bogen") and not _bildfest_geprueft:   # Bogen (AF2): gemalter Heiligenschein/Zifferblatt ist auch nur Farbe
        ja, b["bildfest_probe"], fest = bildfest_probe(fl_, infos, art)
        if ja:
            b.update(art="bildfest", schwere_roh=b["schwere"], schwere=0.0); return [b]
        if len(fest) >= MIN_FOTOS:
            # Einblendung nur in einem Teil der Fotos: diese Bilder messen hier nicht (verdeckt durch Einblendung) -> Rest ohne sie neu werten
            keep = [(x, a_) for x, a_ in zip(fl_, ant) if x["nr"] not in fest]
            rest = gruppe_werten(art, [x for x, _ in keep], [a_ for _, a_ in keep], P, {k: v for k, v in infos.items() if k not in fest}, grundriss, True) if keep else []
            for r in rest: r["bildfest_entfernt"] = fest
            b.update(art="bildfest", schwere_roh=b["schwere"], schwere=0.0, fotos=fest, n_fotos=len(fest),
                     _flecken=[x for x in b["_flecken"] if x["nr"] in fest] or b["_flecken"])
            return [b] + rest
        ja, b["farbkante_probe"] = farb_probe(fl_, infos, art, wolke_flach=(wm is not None and rampe <= 0.0))   # 16.12. F1: Wolke flach -> Foto-Quote
        rampe_f = rampe if wm is not None else 0.0                                          # ohne Wolke: Fotos allein entscheiden (wie bisher belegt)
        if ja and rampe_f >= 1.0: b["farbkante"] = f"strittig: Fotos eben, Wolke {wm:+.2f} m"   # Gegenprobe widerspricht -> bleibt
        elif ja and rampe_f > 0.0:                                                            # im Band: Schwere-Anteil stetig statt Sprung 0 / voll
            b.update(farbkante=f"im Band: Fotos eben, Wolke {wm:+.2f} m (Band +-{band_w:.3f}, Anteil {rampe_f:.2f})", schwere_roh=b["schwere"], schwere=round(b["schwere"] * rampe_f, 3))
        elif ja: b.update(art="farbkante_flach", farbkante="belegt", schwere_roh=b["schwere"], schwere=0.0)
    return [b]


def flach_rampe(wm, wl=()):
    """Wolken-Gegenprobe als WEICHES Band (WER178): -> (rampe, w). rampe 0 = flach (|wm| <= FLACH_M - w), 1 = Form (|wm| >= FLACH_M + w), linear dazwischen;
    ohne Wolke (wm None) 1 (keine Daempfung, wie bisher). w = max(FLACH_BAND_M, Standardfehler des Medians der wolke_m je Foto = 1,2533 x 1,4826 x MAD / Wurzel n)."""
    if wm is None: return 1.0, None
    w = FLACH_BAND_M
    v = np.asarray([x for x in wl if x is not None], float)
    if len(v) >= 3: w = max(w, float(1.2533 * 1.4826 * np.median(np.abs(v - np.median(v))) / math.sqrt(len(v))))
    return float(np.clip((abs(wm) - (FLACH_M - w)) / (2.0 * w), 0.0, 1.0)), w


def versetzt_zusammen(befunde):
    """fehlt_kante und zuviel_kante dicht beieinander -> ein Befund 'versetzt' (Kante liegt falsch statt fehlt + zu viel).
    Nur DIESELBE Kante (Fleck 1204j#2, 05.12.): Mittenabstand <= 1,5 x BUENDEL_M + 0,5 x KLEINERE Ausdehnung, je fehlt_kante der naechste Partner.
    Frueher 0,25 x Summe beider Ausdehnungen: ein grosser Befund (Uhrbereich 16,6 m) schluckte einen kleinen 6 m entfernten (Traufe), Ort vom kleinen,
    Schwere vom grossen -> Arbeitsliste zeigte auf die falsche Stelle (test_abweichung_versetzt.py)."""
    # AF2 (06.12.): auch Bogen (fehlt_bogen) und Verdeckungsumriss (umriss_innen) sind Kanten - Foto- und Modellkante derselben Stelle = versetzt
    # (sonst zerfaellt ein versetzter Umriss in zwei Arbeitspakete); teil_arten nennt die beteiligten Arten.
    # 07.12. (AF-SUEDECKE): auch die Malerei-Probe 'farbkante_flach' (Fotokante liegt AUF der Modellflaeche) paart - liegt eine Modellkante dicht daneben,
    # ist es die versetzte Modellkante (Ecke/Umriss zu weit: die echte Kante faellt auf die zu grosse Modellflaeche), keine Malerei -> 'versetzt' mit Schwere
    fk = [b for b in befunde if b["art"] in ("fehlt_kante", "fehlt_bogen", "farbkante_flach")]; zk = [b for b in befunde if b["art"] in ("zuviel_kante", "umriss_innen")]
    weg = set()
    for a in fk:
        kand = []
        for b in zk:
            if id(b) in weg: continue
            d = float(np.linalg.norm(np.array(a["mitte"]) - np.array(b["mitte"])))
            # FLACHE fehlt_kante (Wolken-Gegenprobe: keine Tiefe = Malerei/Farbfeld, Fleck 1204j#3 Wandgemaelde Sued) ist ein Linienfeld, keine einzelne
            # Kante: ihre Ausdehnung weitet den Paarungsradius nicht (sonst paart ein 12-m-Gemaelde mit jeder Modellkante 5 m daneben -> 'versetzt').
            # Strenge Naehe bleibt: flache Farbgrenze knapp neben der Modellkante (Ortstein gegen Putz) ist weiter 'versetzt'.
            zus = 0.0 if a.get("flach") or a["art"] == "farbkante_flach" else 0.5 * min(a["ausdehnung_m"], b["ausdehnung_m"])
            if d <= 1.5 * BUENDEL_M + zus: kand.append((d, b))
        if kand:
            b = min(kand, key=lambda x: x[0])[1]
            # Ort des versetzt-Befunds = beide Teile: Kasten = Vereinigung, Mitte nach Schwere gewichtet (sonst Ort vom einen, Schwere vom anderen)
            sa, sb = max(1e-6, float(a["schwere"])), max(1e-6, float(b["schwere"]))
            mi = (sa * np.array(a["mitte"], float) + sb * np.array(b["mitte"], float)) / (sa + sb)
            if a.get("kasten") and b.get("kasten"):
                a["kasten"] = [np.minimum(a["kasten"][0], b["kasten"][0]).tolist(), np.maximum(a["kasten"][1], b["kasten"][1]).tolist()]
            a["mitte"] = np.round(mi, 2).tolist()
            if a["art"] == "farbkante_flach":
                a["schwere"] = float(a.pop("schwere_roh", a["schwere"])); a["art"] = "fehlt_kante"; a["farbkante"] = "eben, aber Modellkante daneben -> versetzt"
            a["teil_arten"] = [a["art"], b["art"]]; a["art"] = "versetzt"; a["fotos"] = sorted(set(a["fotos"]) | set(b["fotos"])); a["n_fotos"] = len(a["fotos"]); a["n_sichtbar"] = max(a["n_sichtbar"], b["n_sichtbar"], a["n_fotos"])
            a["schwere"] = round(a["schwere"] + b["schwere"], 3); a["_flecken"] += b["_flecken"]; a["gegenstueck"] = b["mitte"]; weg.add(id(b))
            if a.get("_teilpunkte") is not None or b.get("_teilpunkte") is not None:
                a["_teilpunkte"] = np.concatenate([x for x in (a.get("_teilpunkte"), b.get("_teilpunkte")) if x is not None])
            if b.get("teil_von"): a["gegenstueck_teil"] = dict(teil_von=b["teil_von"], teil_nr=b.get("teil_nr"), richtung_art=b.get("richtung_art"))
    befunde = [b for b in befunde if id(b) not in weg]
    befunde.sort(key=lambda b: -b["schwere"])
    return befunde


# ---------------------------------------------------------------- Bilder
FARBE = {"fehlt_kante": (0, 230, 255), "zuviel_kante": (0, 0, 255), "zuviel_umriss": (255, 0, 255), "fehlt_umriss": (255, 160, 0), "versetzt": (0, 140, 255),
         "fremd_umriss": (160, 160, 160), "farbkante_flach": (190, 190, 120), "bildfest": (120, 120, 120), "kantentiefe": (255, 255, 0), "fehlt_koerper": (255, 128, 0), "ebenenversatz": (200, 160, 255),
         "fehlt_bogen": (0, 255, 120), "umriss_innen": (200, 0, 160), "kamerarest_umriss": (200, 140, 200)}


def _bild(info):
    return cv2.imdecode(info["im"], cv2.IMREAD_COLOR)


def foto_ueberlagerung(inf, pfad):
    """Ganzes Foto: Modellkanten gruen, Abweichungspixel je Art farbig (Sichtkontrolle der Rohsignale vor dem Buendeln)."""
    os.makedirs(os.path.dirname(pfad), exist_ok=True); im = _bild(inf); H, W = inf["H"], inf["W"]
    me = np.unpackbits(inf["me"])[:H * W].reshape(H, W).astype(bool); im[me] = (0.4 * im[me] + 0.6 * np.array([90, 220, 90])).astype(np.uint8)
    for a in inf["erg"]:
        e = cv2.dilate(np.unpackbits(inf["erg"][a])[:H * W].reshape(H, W), np.ones((3, 3), np.uint8)).astype(bool)
        im[e] = FARBE[a]
    cv2.imwrite(pfad, im, [cv2.IMWRITE_JPEG_QUALITY, 82])


def befund_ansichten(flecken, mitte, infos):
    """Groesster Einzelfleck und die sichtbar beitragende Kamera mit groesstem Sichtwinkel dazu."""
    reihenfolge = list(dict.fromkeys(x["nr"] for x in sorted(flecken, key=lambda x: -x["fl_m2"])))
    if len(reihenfolge) <= 1:
        return reihenfolge

    def blick(nr):
        inf = infos[nr]
        # t ist bereits in den Modellrahmen verschoben; C aus dem Render waere noch im Kamerarahmen.
        richtung = -inf["R"].T @ inf["t"] - mitte
        return richtung / max(np.linalg.norm(richtung), 1e-9)

    erster = reihenfolge[0]
    vorn = blick(erster)
    weiterer = min(reihenfolge[1:], key=lambda nr: float(np.dot(vorn, blick(nr))))
    return [erster, weiterer]


def befund_bild(b, infos, pfad, nr):
    zeilen = []
    fl = b["_flecken"]
    for foto_nr in befund_ansichten(fl, np.asarray(b["mitte"]), infos):
        inf = infos[foto_nr]; im = _bild(inf); W, H = inf["W"], inf["H"]
        mod = cv2.cvtColor(cv2.imdecode(inf["modell"], cv2.IMREAD_GRAYSCALE), cv2.COLOR_GRAY2BGR)
        bx = np.array([min(y["box"][0] for y in fl if y["nr"] == foto_nr), min(y["box"][1] for y in fl if y["nr"] == foto_nr),
                       max(y["box"][2] for y in fl if y["nr"] == foto_nr), max(y["box"][3] for y in fl if y["nr"] == foto_nr)])
        tp = b.get("_teilpunkte"); uv_t = None
        if tp is not None and len(tp):                                                    # Teilfleck: Ausschnitt und Markierung nur dieses Teils
            Xc = tp @ inf["R"].T + inf["t"]; Xc = Xc[Xc[:, 2] > 1]
            if len(Xc):
                uv_t = np.stack([inf["f"] * Xc[:, 0] / Xc[:, 2] + inf["cx"], inf["f"] * Xc[:, 1] / Xc[:, 2] + inf["cy"]], 1).astype(int)
                bx = np.array([uv_t[:, 0].min(), uv_t[:, 1].min(), uv_t[:, 0].max(), uv_t[:, 1].max()])
        rnd = max(60, int(0.6 * max(bx[2] - bx[0], bx[3] - bx[1])))
        x0, y0, x1, y1 = max(0, bx[0] - rnd), max(0, bx[1] - rnd), min(W, bx[2] + rnd), min(H, bx[3] + rnd)
        me = np.unpackbits(inf["me"])[:H * W].reshape(H, W).astype(bool)
        ov = im.copy(); ov[me] = (0.4 * ov[me] + 0.6 * np.array([90, 220, 90])).astype(np.uint8)
        for a in inf["erg"]:
            e = np.unpackbits(inf["erg"][a])[:H * W].reshape(H, W).astype(bool)
            ov[e] = (0.3 * ov[e] + 0.7 * np.array(FARBE[a])).astype(np.uint8)
        for y in fl:
            if y["nr"] == foto_nr and uv_t is None: cv2.rectangle(ov, tuple(y["box"][:2]), tuple(y["box"][2:]), (255, 255, 255), 2)
        for u_, v_ in (uv_t if uv_t is not None else []): cv2.circle(ov, (int(u_), int(v_)), 2, (255, 255, 255), -1)
        teile = [c[y0:y1, x0:x1] for c in (im, mod, ov)]
        h = 300; teile = [cv2.resize(c, (max(1, int(c.shape[1] * h / max(1, c.shape[0]))), h)) for c in teile]
        z = np.hstack([np.hstack([c, np.full((h, 4, 3), 255, np.uint8)]) for c in teile])
        cv2.putText(z, f"{foto_nr[:34]}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2); cv2.putText(z, f"{foto_nr[:34]}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
        zeilen.append(z)
    if not zeilen: return
    wmax = max(z.shape[1] for z in zeilen); zeilen = [np.hstack([z, np.full((z.shape[0], wmax - z.shape[1], 3), 255, np.uint8)]) for z in zeilen]
    kopf = np.full((40, wmax, 3), 255, np.uint8)
    t = f"#{nr} {b['art']} {b['seite']} z{b['mitte'][2]:.1f} | {b['n_fotos']}/{b['n_sichtbar']} Fotos q{b['quote']} | {b['flaeche_m2']} m2 abw {b['abweichung_m']} m teil {b['teilgroesse_m']} m | S {b['schwere']}"
    if b.get("tiefe_m") is not None: t += f" | Fotokanten {b['tiefe_m']:+.2f} m hinter Modell"   # kantentiefe: Vorzeichen > 0 = Fotokanten weiter weg als die Modellflaeche
    cv2.putText(kopf, t, (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1)
    if b.get("teil_von"):                                                                   # Teilfleck: zweite Kopfzeile (Sammelfleck, Kante, Anteil)
        t2 = f"Teil {b['teil_nr']}/{b['sammel']['n_teile']} von Sammelfleck {b['teil_von']} ({b['sammel']['ausdehnung_m']} m): Kante {b.get('richtung_art')}, Anteil {b['anteil']:.0%}"
        kopf = np.vstack([kopf, np.full((24, wmax, 3), 255, np.uint8)]); cv2.putText(kopf, t2, (6, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 160), 1)
    cv2.imwrite(pfad, np.vstack([kopf] + zeilen), [cv2.IMWRITE_JPEG_QUALITY, 85])


def uebersicht(befunde, infos, aus, name):
    seiten = sorted({b["seite"] for b in befunde}); kacheln = []
    for s in seiten:
        bs = [(i + 1, b) for i, b in enumerate(befunde) if b["seite"] == s][:25]
        zaehl = {}
        for _, b in bs:
            for nr in b["fotos"]: zaehl[nr] = zaehl.get(nr, 0) + b["schwere"]
        if not zaehl: continue
        nr = max(zaehl, key=zaehl.get); inf = infos[nr]; im = _bild(inf); H, W = inf["H"], inf["W"]
        me = np.unpackbits(inf["me"])[:H * W].reshape(H, W).astype(bool); im[me] = (0.5 * im[me] + 0.5 * np.array([90, 220, 90])).astype(np.uint8)
        for i, b in bs:
            Xc = np.array(b["mitte"]) @ inf["R"].T + inf["t"]
            if Xc[2] <= 1: continue
            u = int(inf["f"] * Xc[0] / Xc[2] + inf["cx"]); v = int(inf["f"] * Xc[1] / Xc[2] + inf["cy"])
            if not (0 <= u < W and 0 <= v < H): continue
            lo = np.array(b["kasten"][0]); hi = np.array(b["kasten"][1]); ecken = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            Ec = ecken @ inf["R"].T + inf["t"]; Ec = Ec[Ec[:, 2] > 1]
            if len(Ec):
                uu = inf["f"] * Ec[:, 0] / Ec[:, 2] + inf["cx"]; vv = inf["f"] * Ec[:, 1] / Ec[:, 2] + inf["cy"]
                cv2.rectangle(im, (int(uu.min()), int(vv.min())), (int(uu.max()), int(vv.max())), FARBE.get(b["art"], (255, 255, 255)), 2)
            cv2.putText(im, str(i), (u - 8, v + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4); cv2.putText(im, str(i), (u - 8, v + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.putText(im, f"{name} {s} ({nr[:30]})", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 4); cv2.putText(im, f"{name} {s} ({nr[:30]})", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        cv2.imwrite(os.path.join(aus, f"uebersicht_{s}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 85])
        h = 600; kacheln.append(cv2.resize(im, (int(W * h / H), h)))
    if kacheln:
        reihen = [np.hstack(kacheln[i:i + 2]) if len(kacheln[i:i + 2]) == 2 else kacheln[i] for i in range(0, len(kacheln), 2)]
        wm = max(r.shape[1] for r in reihen); reihen = [np.hstack([r, np.full((r.shape[0], wm - r.shape[1], 3), 255, np.uint8)]) for r in reihen]
        cv2.imwrite(os.path.join(aus, "uebersicht.jpg"), np.vstack(reihen), [cv2.IMWRITE_JPEG_QUALITY, 82])


# ---------------------------------------------------------------- Hauptlauf
# ---------------------------------------------------------------- Abdeckung je Element (nur Bericht, keine Messzone)
def in_geo(P, g, rand=0.0):
    """Punkte (n,3) in einer Zonengeometrie von endmodell_tor.zonen_ableiten (art 'fassade': o/d/n/u/w/z-Kasten, 'rund': Achse + r)."""
    if g.get("art") == "rund":
        r = np.hypot(P[:, 0] - g["achse"][0], P[:, 1] - g["achse"][1]); m = r <= g["r"] + rand
    else:
        o = np.asarray(g["o"][:2], float); q = P[:, :2] - o; u = q @ np.asarray(g["d"][:2], float); w = q @ np.asarray(g["n"][:2], float)
        m = (u >= g["u0"] - rand) & (u <= g["u1"] + rand) & (w >= g["w0"] - rand) & (w <= g["w1"] + rand)
    return m & (P[:, 2] >= g["z0"] - rand) & (P[:, 2] <= g["z1"] + rand)


def zone_kasten(g, rahmen_off=None):
    """ZONEN-KASTEN (16.12.2026, KET195/196 Klickseite): Zonengeometrie (in_geo) -> (kasten [[x0,y0,z0],[x1,y1,z1]] achsparallel, normale [nx,ny,0] oder None),
    im Rahmen der Befunde (minus rahmen_off). Nur fuer Anzeige/Stelle der Klickseite (tools/abweichung_klickseite.zonen_stellen), nie Gestalt."""
    off = np.zeros(3) if rahmen_off is None else np.asarray(rahmen_off, float)
    if g.get("art") == "rund":
        a = np.asarray(g["achse"][:2], float); r = float(g["r"]); xy = np.array([a - r, a + r]); n = None
    else:
        o = np.asarray(g["o"][:2], float); d = np.asarray(g["d"][:2], float); nn = np.asarray(g["n"][:2], float)
        P = np.array([o + u * d + w * nn for u in (g["u0"], g["u1"]) for w in (g["w0"], g["w1"])]); xy = np.array([P.min(0), P.max(0)])
        n = (np.r_[nn, 0.0] / (np.linalg.norm(nn) + 1e-12)).round(4).tolist()
    k = np.array([np.r_[xy[0], g["z0"]], np.r_[xy[1], g["z1"]]]) - off
    return np.round(k, 3).tolist(), n


def bauteil_beschriftung(befunde, abd):
    """BAUTEIL-BESCHRIFTUNG je Befund aus der Abdeckungskarte: Elemente, deren Zone die Befundmitte enthaelt; VERORTETE Zonen zuerst, darin kleinste
    Messflaeche zuerst. 06.12.2026 (AF-KEGELDACH, Lauf main1206d Fleck #3): Zonen ohne Lage im Grundriss (lage 'grundriss_scheibe' = ganzer Grundriss im
    z-Band, endmodell_tor.LAGE_SCHEIBE) enthalten jeden Befund ihres Bands und messen als duennes Band klein -> sie stahlen die Beschriftung (Suedwand-Fleck
    als 'kegeldach_z140-152'). Sie stehen jetzt hinter den verorteten; nur Scheiben -> Bauteil bleibt, mit Vermerk."""
    je_b = {}
    for z_ in abd:
        for bid in z_["befunde"]: je_b.setdefault(bid, []).append((bool(z_.get("lage")), z_["messflaeche_m2"] or 1e9, z_["element"]))
    for b in befunde:
        if b.get("art") == "ungeprueft": continue
        L_ = sorted(je_b.get(b["id"], [])); el_ = [e_ for _, _, e_ in L_]
        if b.get("bauteil_quelle") == "id_render":                                         # 09.12. S3: Element-ID-Render gilt, Kasten nur Vergleich
            b["bauteil_lage"] = el_[0] if el_ else None; continue
        b["bauteil"] = el_[0] if el_ else None; b["bauteile"] = el_[:4]
        if not el_: b["bauteil_vermerk"] = "kein Bauteil (Formauftrag aus triangulierten Fotokanten)"
        elif L_[0][0]: b["bauteil_vermerk"] = "nur Grundriss-Scheibe (Element ohne Lage im Grundriss) - Bauteil unsicher, Lage aus der Befundmitte"


RING_TYPEN = ("gesims", "band")   # 19.12.2026 Geschwister-Luecke: linienhafte Bauteile, die um den Koerper laufen koennen (linien_bauteile typ)
RING_Z_TOL_M = 0.3                # ANNAHME (B abgeleitet): Befund-z-Kasten gegen Band-z der Nachbarwaende; Gesimse der 4 Waende schwanken 26,83..27,47 (Unterkante, Kurzkette 092236)
RING_WANDLANG = 0.5               # Geschwisterband zaehlt nur, wenn >= halbe Wandzone lang (kurze Stuecke = Verdachung/Sturz, kein Ring)
RING_MIN_GESCHWISTER = 2          # >= 2 andere Waende zeigen das Band (eine allein kann ein Einzelbauteil sein)


def geschwister_luecke(befunde, fassaden, rahmen_off=None):
    """GESCHWISTER-LUECKE (19.12.2026, Nutzerfund Gesimsband Uhrgeschoss: an f02 fehlt das Gesims, das f00/f01/f03 bei z 26,8-28,1 tragen; der Finder SAH die
    Stelle (fehlt_kante Ost z 26,57-27,59, 20 Fotos), beschriftete sie aber mit dem naechsten VORHANDENEN Teil 'eckquader_z256-301' - ein fehlendes Bauteil hat
    keine Element-ID, also kann die Beschriftung es nie nennen). Nur Beschriftung, keine Gestalt, keine Schwere-Aenderung:
    je fehlt_kante-Befund die Wand (fassaden aus audit/linien_auto.json: o/d/n/zone) bestimmen; tragen >= RING_MIN_GESCHWISTER ANDERE Waende ein wandlanges
    Ringbauteil (RING_TYPEN) in der z-Spanne des Befunds (+- RING_Z_TOL_M) und die eigene Wand keines -> b['geschwister_luecke'] + Vermerk.
    Belegpflicht fuer den Bau bleibt: Ausladung nur aus Fotos DIESER Wand (Nutzerregel 06.12.2026, KET104) - der Vermerk ist Arbeitsauftrag, kein Profil."""
    off = np.zeros(3) if rahmen_off is None else np.asarray(rahmen_off, float)
    W = {}
    for fid, F in (fassaden or {}).items():
        if not all(k in F for k in ("o", "d", "n", "zone")): continue
        br = F["zone"][1] - F["zone"][0]
        ring = [b for b in F.get("bauteile") or [] if b.get("typ") in RING_TYPEN and b["u1"] - b["u0"] >= RING_WANDLANG * br]
        W[fid] = dict(o=np.asarray(F["o"][:2], float) - off[:2], d=np.asarray(F["d"][:2], float), n=np.asarray(F["n"][:2], float), zone=F["zone"], ring=ring)
    n_ = 0
    for b in befunde:
        if b.get("art") != "fehlt_kante" or not b.get("kasten"): continue
        k = np.asarray(b["kasten"], float); m = np.asarray(b.get("mitte") or k.mean(0), float); z0, z1 = float(k[0, 2]), float(k[1, 2])
        best = None
        for fid, F in W.items():
            q = m[:2] - F["o"]; u = float(q @ F["d"]); w = float(q @ F["n"])
            if F["zone"][0] - 0.5 <= u <= F["zone"][1] + 0.5 and abs(w) <= 1.5 and (best is None or abs(w) < best[1]): best = (fid, abs(w))
        if best is None: continue
        fid = best[0]
        hit = lambda r: r["z0"] - RING_Z_TOL_M <= z1 and z0 <= r["z1"] + RING_Z_TOL_M
        if any(hit(r) for r in W[fid]["ring"]): continue
        gs = [(g, r) for g, G in W.items() if g != fid for r in G["ring"] if hit(r)]
        if len({g for g, _ in gs}) < RING_MIN_GESCHWISTER: continue
        za, zb = min(r["z0"] for _, r in gs), max(r["z1"] for _, r in gs)
        typ = sorted({r["typ"] for _, r in gs})[0]
        b["geschwister_luecke"] = dict(wand=fid, typ=typ, z=[round(za, 2), round(zb, 2)], geschwister=sorted({g for g, _ in gs}),
                                       text=f"{typ} fehlt an {fid}: Nachbarwaende {', '.join(sorted({g for g, _ in gs}))} tragen es bei z {za:.2f}-{zb:.2f}, "
                                            f"Befund z {z0:.2f}-{z1:.2f} - Ausladung nur aus Fotos von {fid} (KET104), sonst Mess-/Fotoauftrag")
        b["bauteil_vermerk"] = "GESCHWISTER-LUECKE: " + b["geschwister_luecke"]["text"] + ("; " + b["bauteil_vermerk"] if b.get("bauteil_vermerk") else "")
        n_ += 1
    return n_


def abdeckung(od, daten, infos, befunde, bounds_m, rahmen_off):
    """ABDECKUNGSKARTE je Element aus elemente.json/koerper_auto.json/fenster_bau.json (Zonen wie endmodell_tor.zonen_ableiten - nur zum ZAEHLEN, die
    Befunde entstehen weiter ohne Zonen). Je Element: messende Fotos (>= ABD_MIN_M2 gemessene Modellflaeche und >= 3 Kantenpunkte), Messflaeche,
    Kantenpunkte, Befunde. < MIN_FOTOS messende Fotos oder keine Messflaeche -> 'UNGEPRUEFT ROT' (Fehlen ist kein Freispruch).
    rahmen_off = Verschiebung Modellrahmen der Zonen -> Rahmen des Finders (Zentrierung 'huelle').
    05.12.2026 LUECKEN DER ZONENABLEITUNG (Lauf abw_neu: Uhr ohne z-Schluessel fehlte still): jedes Bauteil aus elemente.json (bauweise_bilanz.klasse nicht
    vorgang/oberflaeche/nicht_gebaut - dieselbe Bauteil-Definition wie BAUWEISE x/N), das zonen_ableiten nicht als Zone fuehrt, steht als
    'UNGEPRUEFT ROT' mit Grund 'nicht in der Zonenableitung: ...' am Ende der Liste (mitte = Modellmitte, z = Modellhoehe: Lage unbekannt)."""
    import endmodell_tor as ET, bauweise_bilanz as BB
    bb = bounds_m + rahmen_off
    L = []
    Z = ET.zonen_ableiten(od, daten, (bb[0, 0], bb[0, 1], bb[1, 0], bb[1, 1]), float(bb[1, 2]), luecken=L)
    out = []
    for nm, e in sorted(Z.items(), key=lambda kv: kv[1]["geo"]["z0"]):
        g = e["geo"]; je = {}
        for k, inf in infos.items():
            A = inf.get("abd")
            if A is None: continue
            m = in_geo(A["P"] + rahmen_off, g)
            if not m.any(): continue
            je[k] = (float(A["a"][m & A["gem"]].sum()), int((m & A["gem"] & A["kante"]).sum()), int(m.sum()))
        mess = [k for k, (a_, nk, _) in je.items() if a_ >= ABD_MIN_M2 and nk >= 3]
        bf = [b["id"] for b in befunde if b.get("art") != "ungeprueft" and b.get("art") not in NULL_ARTEN and in_geo(np.asarray([b["mitte"]], float) + rahmen_off, g, rand=0.5 * BUENDEL_M)[0]]
        if not je: urteil, grund = "UNGEPRUEFT ROT", "keine Modellflaeche im Element sichtbar (Element im Modell nicht vorhanden oder ganz verdeckt)"
        elif len(mess) < MIN_FOTOS: urteil, grund = "UNGEPRUEFT ROT", f"nur {len(mess)} messende Fotos (< {MIN_FOTOS}); {len(je)} Fotos sehen Modellpunkte"
        elif bf: urteil, grund = "BEFUND", f"{len(bf)} Befunde"
        else: urteil, grund = "gemessen, ohne Befund", f"{len(mess)} messende Fotos"
        zc = (np.asarray([g["achse"][0], g["achse"][1]]) if g.get("art") == "rund" else
              np.asarray(g["o"][:2]) + 0.5 * (g["u0"] + g["u1"]) * np.asarray(g["d"][:2]) + 0.5 * (g["w0"] + g["w1"]) * np.asarray(g["n"][:2]))
        zk, zn = zone_kasten(g, rahmen_off)
        out.append(dict(element=nm, herkunft=e.get("herkunft"), z=[round(g["z0"], 2), round(g["z1"], 2)], mitte=np.round(np.r_[zc, 0.5 * (g["z0"] + g["z1"])] - rahmen_off, 2).tolist(),
                        kasten=zk, **({"normale": zn} if zn else {}),
                        fotos_sehen=len(je), fotos_messen=len(mess), messflaeche_m2=round(float(np.median([je[k][0] for k in mess])) if mess else 0.0, 3),
                        kantenpunkte=int(sum(je[k][1] for k in mess)), befunde=bf, urteil=urteil, grund=grund, **({"lage": e["lage"]} if e.get("lage") else {})))
    sm = False                                                                               # Steinoberflaeche-Bericht im Bau (wie bauweise_bilanz.bilanz)
    try: sm = any(isinstance(e, dict) and str(e.get("quelle") or "").startswith(BB.STEIN_MAX_BERICHT) for e in json.load(open(os.path.join(od, "elemente.json"))) or [])
    except Exception: pass
    mitte_m = np.round(np.r_[0.5 * (bounds_m[0, :2] + bounds_m[1, :2]), 0.5 * (bounds_m[0, 2] + bounds_m[1, 2])], 2).tolist()
    for l_ in L:
        k_, g_ = BB.klasse(l_["eintrag"], stein_max=sm)
        if k_ in ("vorgang", BB.OBERFLAECHE, "nicht_gebaut"): continue                     # kein Bauteil (gleiche Regel wie BAUWEISE N)
        out.append(dict(element=l_["element"][:120], herkunft=f"elemente.json#{l_['index']}", z=[round(float(bounds_m[0, 2]), 2), round(float(bounds_m[1, 2]), 2)],
                        mitte=mitte_m, fotos_sehen=0, fotos_messen=0, messflaeche_m2=0.0, kantenpunkte=0, befunde=[], urteil="UNGEPRUEFT ROT",
                        grund=f"nicht in der Zonenableitung: {l_['grund']} (Bauweise {k_})", lage_unbekannt=True))
    return out


def element_ids_laden(stl, mesh, eo, konv, schritte=None, fassaden_json=None):
    """ELEMENT-ID JE DREIECK (09.12.2026, S3): Bauschritte des Generators (<stl>.schritte.npz, tools/element_ids.py) -> je Dreieck des geladenen STL
    (Reihenfolge wie mesh, Rahmen STL in m) Element-Index in elemente.json + Normalenseite. Ohne Datei / unpassend: bericht mit Grund, Beschriftung
    bleibt beim Zonen-Kasten (bauteil_beschriftung) - nie still."""
    import element_ids as EI
    p = None if schritte == "aus" else (schritte or EI.sidecar(stl)); r = dict(el=None, seite=None, elemente=None, bericht=dict(quelle=p, aktiv=False))
    if not p or not os.path.exists(p): r["bericht"]["grund"] = "keine Bauschritte <stl>.schritte.npz (Generator ohne element_ids) - Bauteil aus Zonen-Kasten"; print("  ELEMENT-ID: " + r["bericht"]["grund"], flush=True); return r
    try:
        E = json.load(open(os.path.join(eo, "elemente.json"))); sch = EI.laden(p)
        mx = max([max(g) for g in sch["gruppen"] if g] or [-1])
        if mx >= len(E): raise ValueError(f"Bauschritte nennen Element {mx}, elemente.json hat {len(E)} (anderer Bau)")
        fas = None
        try: fas = json.load(open(fassaden_json)).get("fassaden") if fassaden_json and os.path.exists(fassaden_json) else None
        except Exception: fas = None
        zon = {}
        try:                                                                                 # Zonen nur fuer die Wahl INNERHALB eines Bauschritts (z. B. Laterne / Zeltdach)
            import endmodell_tor as ET
            b_ = mesh.bounds; Z = ET.zonen_ableiten(eo, os.path.dirname(os.path.dirname(fassaden_json)) if fassaden_json else None, (b_[0, 0], b_[0, 1], b_[1, 0], b_[1, 1]), float(b_[1, 2]))
            for nm_, z_ in Z.items():
                m_ = re.match(r"elemente\.json#(\d+)", str(z_.get("herkunft") or ""))
                if m_: zon[int(m_.group(1))] = (lambda g: (lambda C: in_geo(np.asarray(C, float), g, rand=0.25)))(z_["geo"])
        except Exception as ex: print(f"  ELEMENT-ID: Zonen fuer die Wahl im Schritt nicht moeglich ({ex!r}) - erstes Element des Schritts", flush=True)
        t0 = time.time(); schritt, el, seite = EI.flaechen_ids(mesh, sch, E, konv, fas, zon)
        r.update(el=el, seite=seite, elemente=E)
        r["bericht"].update(aktiv=True, fassaden=len(fas or []), zonen_wahl=len(zon), schritte=len(sch["netze"]), dreiecke=int(len(el)), ohne_element=int((el < 0).sum()), elemente=int(len(np.unique(el[el >= 0]))), s=round(time.time() - t0, 1))
        print(f"  ELEMENT-ID: {len(sch['netze'])} Bauschritte, {len(np.unique(el[el >= 0]))} Elemente auf {len(el)} Dreiecken ({(el < 0).sum()} ohne), {time.time() - t0:.0f} s", flush=True)
    except Exception as ex:
        r["bericht"]["grund"] = f"Bauschritte nicht nutzbar: {ex!r}"; print("  ELEMENT-ID: " + r["bericht"]["grund"], flush=True)
    return r


def id_zuordnung(befunde, IDS, mesh, versatz):
    """Bauteil + Seite je Befund aus dem Element-ID-Render (09.12.2026, S3): Fleckpixel -> Dreieck -> Element (Mehrheit), Seite aus der Normalen der
    getroffenen Dreiecke (seite_normale, Mehrheit der waagrechten Normalen); die Lage-Seite bleibt als seite_lage. Ohne IDs: nichts (Kasten-Beschriftung)."""
    if IDS.get("el") is None: return 0
    import element_ids as EI
    mr = mesh.copy(); mr.apply_translation(-np.asarray(versatz, float))                       # Modellrahmen der Fleckpunkte, gleiche Dreiecksreihenfolge
    n = EI.befund_bauteil(befunde, mr, IDS["el"], IDS["elemente"], IDS["seite"])
    for b in befunde:
        if b.get("seite_normale"):
            b["seite_lage"] = b["seite"]; b["seite"] = b["seite_normale"]
    print(f"  ELEMENT-ID: {n} Befunde per Fleckpixel beschriftet", flush=True)
    return n


def bild_klasse(b):
    """KLASSE je Befund (09.12.2026, S3): was die Fotos/SfM ueber die Ursache belegen - 'fremdobjekt' (Nachbarhaus/fremder Umriss, Einblendung,
    Stoerer-Mehrheit in den Fleckpixeln), 'malerei' (Farbkante ohne Tiefe belegt, Gemaelde/Plakat-Mehrheit), 'ungeprueft', sonst 'modell'.
    Nur Kennzeichnung, Schwere/Art unveraendert (Konvergenz-Messgroesse bleibt). Wolke nie als Gestalt."""
    art = b.get("art")
    if art == "ungeprueft": return "ungeprueft", b.get("grund")
    if art == "fremd_umriss" or b.get("fremd"): return "fremdobjekt", "fremd_probe: Umriss ausserhalb des Grundrisses (Nachbarbau)"
    if art == "bildfest": return "fremdobjekt", "bildfest: Einblendung an fester Bildstelle (Video)"
    if art == "farbkante_flach" or b.get("farbkante") == "belegt": return "malerei", "farb_probe: Fotokante ohne Tiefe (Parallaxe 0) belegt"
    fk = b.get("foto_klassen") or {}
    st = {k: float(v) for k, v in fk.items() if k in STOER}
    if sum(st.values()) >= 0.5:
        bild = sum(v for k, v in st.items() if k in ("painting", "poster", "bulletin board", "trade name"))
        return ("malerei", f"foto_klassen Bild {bild:.2f}") if bild * 2 >= sum(st.values()) else ("fremdobjekt", "foto_klassen Stoerer " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(st.items(), key=lambda kv: -kv[1])[:3]))
    return "modell", None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("objekt"); ap.add_argument("--stl", required=True); ap.add_argument("--name", default="modell"); ap.add_argument("--aus", required=True)
    ap.add_argument("--kameras", type=int, default=64, help="Obergrenze fuer Stichproben; 0 misst alle nach Bildausschnitt geeigneten Kameras")
    ap.add_argument("--breite", type=int, default=BREITE); ap.add_argument("--seg_dir")
    ap.add_argument("--himmel_dir"); ap.add_argument("--bilder", type=int, default=40); ap.add_argument("--kam_teil", choices=["a", "b"]); ap.add_argument("--root")
    ap.add_argument("--kameras_wie", help="abweichungen.json eines frueheren Laufs (kamera_liste) oder JSON-Liste von Fotonummern: denselben Fotosatz benutzen "
                    "(Vergleich zweier Modelle, Nachmessen des Vorlaufs bei neuem Finder, Nullkontrolle tools/abweichung_rauschen.py)")
    ap.add_argument("--wolke", help="Fotowolke (npy, Modellrahmen) nur fuer Fremdverdecker; Standard: wolken.json-Quelle mit rahmen 'modell'; 'aus' = keine")
    ap.add_argument("--ohne_seg", action="store_true", help="ohne SegFormer (Test/Vergleich): keine Stoerer-Maske, jede Nicht-Himmel-Flaeche gilt als Bauwerk")
    ap.add_argument("--fotobilder", action="store_true", help="je Foto Ueberlagerung aller Abweichungspixel nach <aus>/fotos/ (Sichtkontrolle)")
    ap.add_argument("--verschieben", default="0,0,0", help="Nullkontrolle: Modell um dx,dy,dz Meter verschieben")
    ap.add_argument("--elemente", help="Objektordner mit elemente.json fuer die Abdeckungskarte (Standard: Ordner der objekt.json; 'aus' = keine)")
    ap.add_argument("--daten", help="Datenordner (fassade/fassaden.json) fuer die Abdeckungskarte; Standard /media/oem/scan/rc-park_daten/<objekt>")
    ap.add_argument("--flaeche", action="store_true", help="Flaechenpruefung flaeche_normale (Helligkeitsverlauf ueber Fotos, ohne Kanten) - Standard AUS: "
                    "am Schwabentor 05.12. 30 Befunde, 6 gesichtet: 2 echt (Torbogen im Modell zu), 3 Schein (Putz/Stein-Grenze, Verdecker), 1 unklar")
    ap.add_argument("--ohne_bogen_umriss", action="store_true", help="Finder-Arten fehlt_bogen (gekruemmte Fotokanten) und umriss_innen (Verdeckungsumriss "
                    "gegen Fotostrukturkanten, 06.12. AF2) aus - nur fuer den Vergleich mit dem alten Messgeraet")
    ap.add_argument("--nachbarn", help="Nachbar-Verdecker (nur Sicht, 09.12.): Standard = LoD2-Nachbargebaeude aus objekt.json 'lod2'; Pfad = Netz im Modellrahmen (m); "
                    "'aus' = keiner (alter Stand / Vergleich)")
    ap.add_argument("--schritte", help="Bauschritte des Generators (tools/element_ids.py) fuer die Element-ID je Dreieck; Standard <stl>.schritte.npz; 'aus' = "
                    "Bauteil aus Zonen-Kasten (alter Stand)")
    ap.add_argument("--ohne_kantentiefe", action="store_true", help="Finder-Art kantentiefe (Tiefen-Sweep der Fotokanten gegen glatte Modellflaechen, 06.12.) "
                    "aus - nur fuer den Vergleich mit dem alten Messgeraet")
    ap.add_argument("--koerper_vorn", action="store_true", help="Finder-Art fehlt_koerper (M1 10.12.: Tiefen-Sweep 'Koerper vor der Modellflaeche', "
                    "Brunnen/Sockel/Pfeiler am Fuss) aus - nur fuer den Vergleich mit dem alten Messgeraet")
    ap.add_argument("--ohne_ortsprobe", action="store_true", help="S04 10.12.: Koerper-Sweep nur mit dem festen Fotosatz (altes Messgeraet, Vergleich) statt "
                    "je Kandidatenort mit allen zugelassenen Kameras nach Sicht (abweichungsfinder.ortsprobe)")
    ap.add_argument("--bezug", help="abweichungen.json eines Bezugslaufs (Vorlauf/bester Stand, gleicher Fotosatz, mit 'restkarte'): Restkarten gepaart je Zelle "
                    "vergleichen -> Befunde 'rest_rueckschritt' (tools/restkarte_vergleich.py); Rauschband aus tools/restkarte_rauschen.json")
    a = ap.parse_args(argv)
    global FLAECHE, KANTENTIEFE, BOGEN_UMRISS, KOERPER_VORN, ORTSPROBE
    FLAECHE = bool(a.flaeche); KANTENTIEFE = not a.ohne_kantentiefe; BOGEN_UMRISS = not a.ohne_bogen_umriss; KOERPER_VORN = bool(a.koerper_vorn)
    ORTSPROBE = not a.ohne_ortsprobe
    if a.kameras < 0:
        ap.error("--kameras muss mindestens 0 sein")
    t0 = time.time(); REST.clear()
    version = finder_version()
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); od = os.path.dirname(objp); root = a.root or os.path.dirname(os.path.dirname(od))
    konv = {k: v for k, v in (obj.get("seiten_konvention") or {}).items() if k in ("+x", "-x", "+y", "-y")}
    mesh = FK.stl_laden(a.stl, obj.get("stl_massstab", 87) / 1000.0)
    IDS = element_ids_laden(a.stl, mesh, od if a.elemente is None else a.elemente, konv, a.schritte,
                            os.path.join(a.daten or os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(od)), "fassade", "fassaden.json"))      # 09.12. S3: Element-ID je Dreieck (Bauschritte des Generators)
    zonen_off = np.zeros(3)                                                                  # Finder-Rahmen -> STL-Meterrahmen der elemente.json-Zonen
    if obj.get("zentrierung", "huelle") == "huelle":
        c = mesh.bounds.mean(0); zonen_off = np.array([c[0], c[1], mesh.bounds[0, 2]]); mesh.apply_translation(-zonen_off)
    kams, n_alle, n_gross = kameras_mit_modell(objp, obj, root, a.kameras, a.kam_teil, mesh.bounds.T.copy(), mesh=mesh)
    if a.kameras_wie:                                                                        # gleicher Fotosatz wie ein frueherer Lauf (fairer Vergleich zweier Modelle)
        wl = json.load(open(a.kameras_wie)); wl = wl if isinstance(wl, list) else (wl.get("kamera_liste") or wl.get("fotosatz")); alle_k = {c["nr"]: c for c in FK.kameras_waehlen(objp, obj, root, 100000, None)[0]}
        fehlt_wie = [k_ for k_ in wl if k_ not in alle_k]                                    # P0-C 18.12.: Satz EXAKT - nie still schrumpfen (Baseline 160 statt 176)
        if fehlt_wie:
            print(f"KEIN URTEIL: KAMERAS_WIE UNVOLLSTAENDIG - {len(fehlt_wie)} von {len(wl)} Satzkameras nicht im Kamerapool (kameras_waehlen): "
                  f"{', '.join(map(str, fehlt_wie[:8]))}{' ...' if len(fehlt_wie) > 8 else ''} - anderes Messgeraet, Satz/Klassen pruefen", flush=True)
            return 2
        kams = [alle_k[k_] for k_ in wl]
    if not kams: print("KEIN URTEIL: keine Kameras"); return 2
    nah_ = [c["nr"] for c in kams if c.get("zulassung") == "render"]
    print(f"  Kameras: {n_alle} gut registriert, {n_gross} mit Modell gross im Bild (davon Nah-/Innenansicht per Render {len(nah_)}), {len(kams)} gewaehlt", flush=True)
    aus = os.path.join(a.aus, a.name); os.makedirs(os.path.join(aus, "bilder"), exist_ok=True)
    seg_dir, segnamen = (None, {}) if a.ohne_seg else (a.seg_dir or os.path.join(a.aus, "seg"), None)
    if seg_dir: segnamen = seg_rechnen(kams, seg_dir, a.breite)
    global VERD
    wp = a.wolke
    if wp is None:                                                                           # objekt wolken.json, Quelle im Modellrahmen
        try: wp = next((os.path.join(root, q["pfad"]) if not os.path.isabs(q["pfad"]) else q["pfad"]) for q in json.load(open(os.path.join(od, "wolken.json")))["quellen"]
                       if q.get("rahmen") == "modell" and q["pfad"].endswith(".npy"))
        except Exception: wp = None
    if wp and wp != "aus" and os.path.exists(wp):
        import torch, wolke_verdeckung as WV
        P_ = np.load(wp, mmap_mode="r"); P_ = np.asarray(P_[:: max(1, len(P_) // 8_000_000)], np.float32)
        VERD = WV.Verdecker(P_, dev="cuda" if torch.cuda.is_available() and not os.environ.get("RENDER_CPU") else "cpu"); del P_
        print(f"  Fremdverdecker aus Fotowolke {wp}", flush=True)
    hdirs = FK.himmel_dirs(od, a.himmel_dir)
    fehlt = [(c["nr"], c["foto"]) for c in kams if isinstance(FK.himmel_laden(hdirs, c["nr"], 4, 4), str)]
    if fehlt:
        hd = a.himmel_dir or os.path.join(a.aus, "himmel"); hdirs = FK.himmel_dirs(od, hd)
        lst = os.path.join(hd, ".fehlt_%d.json" % os.getpid()); os.makedirs(hd, exist_ok=True); json.dump(fehlt, open(lst, "w"))
        subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fotokanten_tor.py"), "--nur_himmel", lst, hd], check=False); os.remove(lst)
    rv = np.asarray(kams[0]["k"].get("rahmen_verschiebung") or [0, 0, 0], float); vs = np.asarray([float(x) for x in a.verschieben.split(",")])
    mesh.apply_translation(rv + vs); ray = RayMeshIntersector(mesh)
    global NACHBAR
    NACHBAR = None; NACHBAR_PX.clear(); NACHBAR_HIMMEL_PX.clear(); NACHBAR_UNTER_DACH.clear()
    nb_, nb_txt = nachbarn_laden(obj, a.nachbarn)
    if nb_ is not None:                                                                      # Nachbarn stehen fest in der Welt: Kamerarahmen ja, Nullkontroll-Verschiebung nein
        nb_.apply_translation(rv); NACHBAR = dict(mesh=nb_, ray=RayMeshIntersector(nb_), quelle=nb_txt)
    print(f"  Nachbar-Verdecker: {nb_txt}", flush=True)
    RESTKARTE.clear(); RK_FOTOS.clear(); RK_C.clear(); REST_VERSATZ[:] = (rv + vs).astype(np.float32)
    ZEITV[:] = zeitv_laden(od if a.elemente is None else a.elemente, rv + vs - zonen_off); ZEITV_PX.clear()   # Teile wandern mit dem Modell (auch Nullkontrolle)
    if ZEITV: print(f"  zeitveraenderlich (elemente.json): {len(ZEITV)} Teile aus {len({z_['element'] for z_ in ZEITV})} Elementen - dort misst der Finder nicht", flush=True)
    rw = obj.get("rahmen_wand") or {}
    mitte = np.array([0.5 * (rw["u0"] + rw["u1"]), 0.5 * (rw["v0"] + rw["v1"])]) if all(k in rw for k in ("u0", "u1", "v0", "v1")) else 0.5 * (mesh.bounds[0, :2] + mesh.bounds[1, :2])
    print(f"abweichungsfinder {a.name}: {os.path.basename(a.stl)} {len(mesh.faces)} Dreiecke, {len(kams)}/{n_alle} Kameras, Laden {time.time() - t0:.0f} s", flush=True)
    alle = []; infos = {}; gruende = {}; infos_zusatz = {}
    def rahmen_anders(cam): return np.linalg.norm(np.asarray(cam["k"].get("rahmen_verschiebung") or [0, 0, 0], float) - rv) > 1e-6
    import finder_parallel as FPAR                                                           # 18.12. P0-C: Fotoschleife parallel (fork), bitgleich; Schalter RCPARK_FINDER_PARALLEL
    messer = FPAR.Messer(sys.modules[__name__], [c for c in kams if not rahmen_anders(c)], (mesh, ray, hdirs, seg_dir, segnamen, a.breite))
    for i, cam in enumerate(kams):
        if rahmen_anders(cam): gruende[cam["nr"]] = "anderer Rahmen"; continue
        t1 = time.time()
        if not messer.par: vorlauf_anstossen(kams, i, a.breite, ray, mesh)                 # 18.12. Zusammenfuehrung main+1217y: Render-Vorlauf (Faden) nur seriell; parallel rendern die fork-Worker selbst
        r, g = messer(cam)
        if r is None: gruende[cam["nr"]] = g; continue
        F, info = r
        for x in F: x["P"] = x["P"] - (rv + vs).astype(np.float32)                    # zurueck in den Modellrahmen (ohne Kamera-/Nullkontroll-Verschiebung)
        info["abd"]["P"] = info["abd"]["P"] - (rv + vs).astype(np.float32)
        if info.get("kt") is not None:
            for k_ in ("P", "P2"): info["kt"][k_] = info["kt"][k_] - (rv + vs).astype(np.float32)
            if info["kt"].get("vorn") is not None:
                for k_ in ("P", "P2"): info["kt"]["vorn"][k_] = info["kt"]["vorn"][k_] - (rv + vs).astype(np.float32)
        alle += F; info["t_rahmen"] = rv + vs; infos[cam["nr"]] = info
        if a.fotobilder: foto_ueberlagerung(info, os.path.join(aus, "fotos", cam["nr"] + ".jpg"))
        if i % 8 == 0: print(f"  [{i + 1}/{len(kams)}] {cam['nr'][:30]}: {len(F)} Flecken, kam_px {info['kam_px']}, tol {info['tol_med_px']:.1f} px, {time.time() - t1:.1f} s", flush=True)
    messer.ende(); vorlauf_ende()
    print(f"  {len(infos)} Fotos gemessen, {len(alle)} Flecken, {time.time() - t0:.0f} s", flush=True)
    if VORLAUF_N > 0: print(f"  RENDER_VORLAUF {VORLAUF_N}: {VORLAUF_STAT}", flush=True)
    print(f"  STRAHL_RENDER: GPU {STRAHL_STAT['gpu']} Bilder (Kantenpixel per Embree nachgeprueft {STRAHL_STAT['kante_px']} von {STRAHL_STAT['px']}), "
          f"Embree {STRAHL_STAT['embree']} Bilder (RCPARK_STRAHL_GPU={'1' if STRAHL_GPU[0] else '0'}, KANTE={'1' if STRAHL_GPU_KANTE else '0'})", flush=True)
    if not infos:
        for nr, grund in gruende.items():
            print(f"    {nr}: {grund}", flush=True)
        print("KEIN URTEIL: kein Foto fuer die Abweichungsmessung brauchbar", flush=True)
        return 2
    for inf in infos.values(): inf["t"] = inf["t"] + inf["R"] @ inf.pop("t_rahmen")   # Kamera im Modellrahmen: X_c = R (X + v) + t
    bounds_m = mesh.bounds - (rv + vs)                                                       # Modellrahmen
    hv = np.asarray(mesh.vertices[:, :2], np.float32) - (rv + vs)[:2].astype(np.float32)       # Grundriss-Huelle (Modellrahmen) fuer die Fremdgebaeude-Probe
    huelle = cv2.convexHull(hv).reshape(-1, 2).astype(float)
    befunde = buendeln(alle, infos, bounds_m, huelle)
    KT_PROBE.clear()
    if KANTENTIEFE:
        kt_b = kantentiefe(infos, bounds_m); befunde = sorted(befunde + kt_b, key=lambda b: -b["schwere"])
        KV_PROBE.clear()
        if KOERPER_VORN:                                                                     # M1 10.12.
            kv_b = kantentiefe(infos, bounds_m, modus="vorn", bekannt=kt_b)
            if ORTSPROBE:   # S04 10.12.: Urteil je Ort mit allen zugelassenen Kameras; der feste Satz liefert nur die Kandidatenorte
                import copy
                kv1 = copy.deepcopy(KV_PROBE); kand, kand_z = ort_zugelassen(objp, obj, root, rv)
                print(f"  ORTSPROBE Kameras: {kand_z}", flush=True)
                kv_b, infos_zusatz, ber = ortsprobe(infos, list(KV_GRUPPEN), kv_b, bounds_m, kt_b, mesh, ray, rv + vs, hdirs, seg_dir, segnamen, a.breite, kand, kand_z,
                                                    himmel_neu=a.himmel_dir or os.path.join(a.aus, "himmel"))
                KV_PROBE.clear(); KV_PROBE.update(kv1, ortsproben=ber, ortsprobe_kameras=kand_z, ortsprobe_konstanten=dict(ORT_MAX_KAM=ORT_MAX_KAM, ORT_BUDGET=ORT_BUDGET, ORT_MAX_ORTE=ORT_MAX_ORTE,
                                                  ORT_STANDPUNKT_M=ORT_STANDPUNKT_M))
            befunde = sorted(befunde + kv_b, key=lambda b: -b["schwere"])
    if a.flaeche:
        fn = flaeche_normale(infos, bounds_m); befunde = sorted(befunde + fn, key=lambda b: -b["schwere"])
        print(f"  FLAECHENPRUEFUNG: {len(fn)} Befunde flaeche_normale" + (f" (Schwelle q {fn[0]['schwelle_q']}, Rauschen {fn[0]['rauschen_q']})" if fn else ""), flush=True)
    for b in befunde:
        d = np.array(b["mitte"][:2]) - mitte; b["seite"] = FK.seite_von(d[0], d[1], konv)
    id_zuordnung(befunde, IDS, mesh, (rv + vs).astype(float))                                  # 09.12. S3: Bauteil + Seite aus dem Element-ID-Render der Fleckpixel
    infos_bild = dict(infos, **infos_zusatz)                                                 # S04: Ortsproben-Fotos nur fuer Bilder/Innen-Probe ihrer eigenen Befunde
    innen_probe(befunde, infos_bild, ray, (rv + vs).astype(float), grundriss=huelle)                # Durchgang: seite 'Innen' (nur tief im Grundriss, nicht Galerie/Laube)
    for i, b in enumerate(befunde):
        b["id"] = i + 1
        if i < a.bilder:
            p = os.path.join(aus, "bilder", f"b{i + 1:03d}.jpg"); befund_bild(b, infos_bild, p, i + 1); b["bild"] = p
    uebersicht(befunde, infos_bild, aus, a.name)
    abd = []
    eo = od if a.elemente is None else a.elemente
    if eo != "aus" and os.path.exists(os.path.join(eo, "elemente.json")):
        try:
            abd = abdeckung(eo, a.daten or os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(od)), infos, befunde, bounds_m, zonen_off)
        except Exception as ex: print(f"  Abdeckungskarte nicht moeglich: {ex!r}", flush=True)
        for z_ in abd:
            if z_["urteil"] == "UNGEPRUEFT ROT":                                              # in die Liste: ungeprueft ist kein Freispruch
                d = np.array(z_["mitte"][:2]) - mitte
                befunde.append(dict(art="ungeprueft", element=z_["element"], grund=z_["grund"], mitte=z_["mitte"], fotos_messen=z_["fotos_messen"], schwere=0.0,
                                    seite=FK.seite_von(d[0], d[1], konv), id=len(befunde) + 1))
        # BAUTEIL-BESCHRIFTUNG (nur zusaetzlich, die Flecken/Teilflecken entstehen ohne Bauteilliste): je Befund die Elemente der Abdeckungskarte,
        # die seine Mitte enthalten, kleinstes (Messflaeche) zuerst; keines -> Vermerk 'kein Bauteil' (Formauftrag aus triangulierten Fotokanten)
        bauteil_beschriftung(befunde, abd)
        la_p = os.path.join(eo, "audit", "linien_auto.json"); la_ = None                    # 19.12.: fehlendes Ringbauteil (Gesims/Band) beim Namen nennen
        try: la_ = json.load(open(la_p)) if os.path.exists(la_p) else None
        except Exception as ex: print(f"  GESCHWISTER-LUECKE: {la_p} unlesbar ({ex!r})", flush=True)
        if la_ is None: print("  GESCHWISTER-LUECKE: keine audit/linien_auto.json - fehlende Ringbauteile nicht pruefbar", flush=True)
        else:
            n_gl = geschwister_luecke(befunde, la_.get("fassaden"), zonen_off)
            print(f"  GESCHWISTER-LUECKE {n_gl} Befunde: fehlendes Gesims/Band an einer Wand, das >= {RING_MIN_GESCHWISTER} Nachbarwaende tragen", flush=True)
            for b in befunde:
                if b.get("geschwister_luecke"): print(f"    #{b['id']} {b['art']} {b.get('seite')}: {b['geschwister_luecke']['text']}", flush=True)
        n_r = sum(z_["urteil"] == "UNGEPRUEFT ROT" for z_ in abd); n_b = sum(z_["urteil"] == "BEFUND" for z_ in abd)
        print(f"  ABDECKUNG {len(abd)} Elemente: {n_b} mit Befund, {len(abd) - n_b - n_r} gemessen ohne Befund, {n_r} UNGEPRUEFT ROT", flush=True)
        for z_ in abd: print(f"    {z_['urteil'][:14]:14s} {z_['element'][:48]:48s} z {z_['z'][0]:5.1f}-{z_['z'][1]:5.1f} messen {z_['fotos_messen']:2d}/{z_['fotos_sehen']:2d} "
                             f"{z_['messflaeche_m2']:.2f} m2 K {z_['kantenpunkte']} B {z_['befunde'][:6]}", flush=True)
    rk = restkarte_ausgabe(); rk_vergleich = None
    if a.bezug:   # gepaarter Restkarten-Vergleich gegen den Bezugslauf -> Rueckschritt-Flecken zaehlen in der Schwere-Summe (Konvergenz-Messgroesse)
        import restkarte_vergleich as RV
        rk_vergleich = RV.vergleich_dateien(a.bezug, dict(restkarte=rk, rest_je_foto={k: dict(v, kam_hash=kam_hash(c["k"])) for c in kams for k, v in [(c["nr"], REST.get(c["nr"]) or {})]}))
        for f_ in rk_vergleich["flecken"] + (rk_vergleich.get("unbelegt_flecken") or []):   # unbelegt: Schwere 0, laut in der Liste (WER177)
            d = np.array(f_["mitte"][:2]) - mitte
            befunde.append(dict(f_, seite=FK.seite_von(d[0], d[1], konv), id=len(befunde) + 1))
        print(f"  RESTKARTE gegen Bezug {a.bezug}: {rk_vergleich['text']}", flush=True)
        for f_ in rk_vergleich.get("unbelegt_flecken") or []:
            print(f"  RESTKARTE UNBELEGT x{f_['mitte'][0]:.1f} y{f_['mitte'][1]:.1f} z{f_['mitte'][2]:.1f}: +{f_['delta_m2']} m2, {f_['grund']} - kein Befund (roh S "
                  f"{f_['schwere_roh']}), Fotoauftrag-Kandidat", flush=True)
        ub_ = rk_vergleich.get("unbelegt")
        if ub_:
            try:
                import eingabe_zaehlung as EZ
                EZ.lade(ub_["zellen_gesamt"], ub_["zellen_gesamt"] - ub_["zellen"], "abweichungsfinder.restkarte_beleg", audit=os.path.join(os.path.dirname(os.path.abspath(objp)), "audit"),
                        was="Restkarten-Zellen", art="vorfilter", schwelle=1.0, leer_rot=False,
                        grund=f"unter {ub_['min_beleg']} Standpunkten -> 'rest_unbelegt' ohne Schwere ({ub_['flecken']} Flecken, Delta {ub_['delta_m2']:+.1f} m2)")
            except Exception as ex: print(f"  WARNUNG restkarte_beleg nicht gezaehlt: {ex!r}", flush=True)
    for b in befunde: b["klasse"], b["klasse_grund"] = bild_klasse(b)                          # 09.12. S3: Fremdobjekt/Malerei als eigene Klasse (Schwere unveraendert)
    zaehl = {}
    for b in befunde: zaehl[b["art"]] = zaehl.get(b["art"], 0) + 1
    import hashlib
    rest = {}
    for c in kams:                                                                           # JEDES gewaehlte Foto steht drin - nicht messbar = rest_m None + Grund
        r_ = dict(REST.get(c["nr"]) or dict(rest_m=None)); r_["kam_hash"] = kam_hash(c["k"])
        if r_.get("rest_m") is None: r_["grund"] = gruende.get(c["nr"], "kein Restwert")
        rest[c["nr"]] = r_
    out = dict(werkzeug="tools/abweichungsfinder.py", finder_version=version, stl_sha1=hashlib.sha1(open(a.stl, "rb").read()).hexdigest()[:16],
               rest_je_foto=rest, rest_kappe_m=KAPPE_M, restkarte=rk, restkarte_vergleich=({k: v for k, v in rk_vergleich.items() if k != "flecken"} if rk_vergleich else None), name=a.name, stl=os.path.abspath(a.stl), objekt=objp, kameras=len(kams), kamera_liste=[c["nr"] for c in kams], kantenbeleg_kameras=sorted(c["nr"] for c in kams if c.get("beleg") == "kanten"), kameras_nahsicht=nah_, fotos_gemessen=len(infos),
               fotos_nicht=gruende, verschieben=vs.tolist(), konstanten=dict(BREITE=a.breite, TOL_M=TOL_M, KAM_FAKTOR=KAM_FAKTOR, MIN_LINIE_M=MIN_LINIE_M, KNICK_GRAD=KNICK_GRAD,
               BUENDEL_M=BUENDEL_M, MIN_FOTOS=MIN_FOTOS, MIN_QUOTE=MIN_QUOTE, MIN_FLECK_M2=MIN_FLECK_M2, UMRISS_BAND_M=UMRISS_BAND_M,
               BOGEN_UMRISS=BOGEN_UMRISS, BOGEN_RES_PX=BOGEN_RES_PX, BOGEN_KNICK_GRAD=BOGEN_KNICK_GRAD, BOGEN_WINKEL_GRAD=BOGEN_WINKEL_GRAD, BOGEN_MIN_M=BOGEN_MIN_M, BOGEN_SIGMA_PX=BOGEN_SIGMA_PX, UI_SUCH_M=UI_SUCH_M, UI_GIPFEL=UI_GIPFEL, UI_KONTRAST=UI_KONTRAST),
               zeitveraenderlich=[dict(element=el_, teile=sum(z_["element"] == el_ for z_ in ZEITV), fotos=len([k_ for k_, v_ in ZEITV_PX.get(el_, {}).items() if k_ in infos and v_ > 0]),
                                       px=int(sum(v_ for k_, v_ in ZEITV_PX.get(el_, {}).items() if k_ in infos))) for el_ in sorted({z_["element"] for z_ in ZEITV})],
               element_ids=IDS["bericht"], klassen={k_: dict(n=sum(1 for b in befunde if b.get("klasse") == k_), schwere=round(sum(b["schwere"] for b in befunde if b.get("klasse") == k_), 3))
                                                     for k_ in sorted({b.get("klasse") for b in befunde})},
               abdeckung=abd, kantentiefe=dict(KT_PROBE) if KANTENTIEFE else None, koerper_vorn=dict(KV_PROBE) if (KANTENTIEFE and KOERPER_VORN) else None, kamerarauschen_px={k: v["kam_px"] for k, v in infos.items()}, kamera_kante_m={k: v["kam_m"] for k, v in infos.items()}, fremd_anteil={k: v["fremd_anteil"] for k, v in infos.items()},
               nachbar_verdecker=dict(quelle=nb_txt, fotos=sum(1 for k in infos if NACHBAR_PX.get(k, 0) > 0), px_je_foto={k: NACHBAR_PX.get(k, 0) for k in infos}, himmel_widerspruch_px={k: NACHBAR_HIMMEL_PX.get(k, 0) for k in infos if NACHBAR_HIMMEL_PX.get(k, 0)}, kamera_unter_lod2_dach=sorted(NACHBAR_UNTER_DACH)), umriss_tiefen_veto={k: [v.get("fu_roh"), v.get("fu_fremd")] for k, v in infos.items()}, anzahl=zaehl, laufzeit_s=round(time.time() - t0, 1),
               befunde=[{k: v for k, v in b.items() if not k.startswith("_")} for b in befunde])
    json.dump(out, open(os.path.join(aus, "abweichungen.json"), "w"), ensure_ascii=False, indent=1)
    print(f"ABWEICHUNGEN {a.name}: {len(befunde)} Befunde {zaehl}, {time.time() - t0:.0f} s -> {os.path.join(aus, 'abweichungen.json')}", flush=True)
    for z_ in out["zeitveraenderlich"]: print(f"  ZEITVERAENDERLICH nicht gemessen: {z_['element'][:60]} - {z_['teile']} Teile, {z_['fotos']} Fotos, {z_['px']} Modellpixel", flush=True)
    for b in [b for b in befunde if b["art"] != "ungeprueft"][:15]:
        print(f"  #{b['id']:3d} {b['art']:13s} {b['seite']:5s} z{b['mitte'][2]:5.1f} S {b['schwere']:.3f} {b['n_fotos']}/{b['n_sichtbar']} Fotos, {b['flaeche_m2']} m2, abw {b['abweichung_m']} m, teil {b['teilgroesse_m']} m" + (f" | Teil {b['teil_nr']}/{b['sammel']['n_teile']} von {b['teil_von']} {b.get('richtung_art')} {b['anteil']:.0%}" if b.get("teil_von") else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
