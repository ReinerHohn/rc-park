# Relief-Tiefpass: Wolke gegen Fotokanten (Messung 16.12.2026, Planschritt P-S)  ← [relief](relief.md)

Quelle: Methoden-Review 16.12.2026, Rang R2 (`bauweise_bilanz.json` `n_oberflaeche_wolke` 34 von 52; `tools/relief_aus_fotos_mono.py` Z. 12-15 nimmt den Tiefpass aus dem Scan-Relief).
Nur gemessen, am Modell nichts geaendert. Werkzeug: `tools/versuche/relief_wolke_gegen_kanten.py` (CPU, 0 MiB GPU, ca. 35 s je Wand).
Rohdaten: `/media/oem/rcdaten/tmp/relief_kanten_1216/w00/` (`messung.json`, `karte.png`, `felder.npz`). Die Vorlaeufe liegen in `w00_lauf1_ohne_querspreiz/` und `w00_lauf2_querspreiz/`.

## 1. Was die Zahl 34/52 zaehlt
- `tools/bauweise_bilanz.py`: `n_oberflaeche` zaehlt Eintraege der Klasse `oberflaeche` (Raster als Steinoberflaeche auf dem Vektorkoerper, nicht in N). `n_oberflaeche_wolke` zaehlt davon die mit `hoehe_wolke`. Das bestimmt `hoehe_aus_wolke()`: entweder das Feld `hoehe_quelle` ist eine Veto-Quelle, oder `quelle` beginnt mit einer der `SCAN_HOEHE_QUELLEN` (Wolkennetz, `relief_aus_fotos_mono`, `steine_aus_foto --foto`, `eckquader_aus_relief`, `quader_raster`).
- Die Zahl 34/52 stimmt fuer `modelle/schwabentor-1122/audit/bauweise_bilanz.json` (Stand 12.12. 23:33). Neuere Laeufe zeigen 30/47 (`uhr1215/run3` 14.12., `galerie_f2_1216` 16.12. 01:05).
- Alle 34 sind Wand-Steinoberflaechen der Fassaden w00-w07: Quaderraster, Quader mit Fugen, Eckquader, Feinrelief und "Relief Fassade". 0 davon sind Dach oder andere Bauteile.
- Die 18 uebrigen sind `putz_wandbild` (Putz glatt, "Relief ... hinter Vorbau", "Feinrelief mono ... ohne Fotokanten-Beleg", "Netzrelief w06_glatt"). Die Bilanz zaehlt sie NICHT als Wolke, obwohl ihre Namen "ohne Kanten-/Fotokanten-Beleg" sagen. Moegliche Untererfassung, ungeprueft.

## 2. Messung Westwand w00 (Normale +y = West, Feld u 0,1-7,6 m, z 0-9 m)
- Wolke: Scan-Relief `relief/w00_misch.npz` (Eingang von `relief_aus_fotos_mono`, 2 cm). Tiefpass wie heute: Gauss sigma = trenn/2,5 = 0,24 m nur ueber die echten Zellen (ohne Putz, generiert, Oeffnung und Vordergrund).
- Foto: Ebenen-Sweep der Stabilkarten der Kantenstufe (`kanten/kam.json`, `kanten/stabil`, Stoermaske der Kette). Es sind 109 Fotos mit cos >= 0,5 zur Wandnormale und hoechstens 25 m Abstand. Geprueft werden Tiefen -30 bis +30 cm in 1-cm-Schritten um die Referenzebene. Die Ebene dient nur als Suchmittelpunkt, also als Lage-Veto.
- Eine Kantenzelle zaehlt nur, wenn alle diese Bedingungen gelten:
  - mindestens 3 Fotos treffen;
  - die Trefferquote liegt bei mindestens 40 % der sehenden Fotos;
  - die Spreizung QUER zur Kante betraegt mindestens 20 Grad;
  - der Gipfel ist eindeutig (mindestens 1,25 x der beste Wert ausserhalb +-4 cm);
  - die Zelle ist das Maximum quer zur Kante.
- Gegenprobe der Foto-Seite: Die Fotos werden in zwei disjunkte Haelften geteilt (55/54, abwechselnd nach Azimut). Daraus ergibt sich der Rauschboden der Methode.

Ergebnis Lauf 3 (gueltig), Zahlen aus `messung.json`:
- Kantenzellen: 2231. Das sind 1,8 % der 2-cm-Zellen mit echtem Scan-Relief. Mit Kantenbeleg im Tiefpass-Fenster sind 37,5 % der echten Wand messbar, fast nur z 4,5-9 m. Unter ca. 4 m gibt es kaum gueltige Kantenzellen (wenige senkrechte Kanten).
- Der Versatz Wolke gegen Foto (Wandniveau, Median) betraegt 2,4 cm (Tiefpass) bzw. 1,1 cm (roh an Kanten).
- Tiefpass Wolke gegen Foto nach Versatz:
  - Median 2,0 cm, p90 4,8 cm;
  - Anteil > 1 cm 73,5 %, > 2 cm 50,7 %;
  - > 3,5 cm (= 0,4 mm H0, Rillentiefe) 23,4 %, > 7 cm (= 0,8 mm H0, Druckgrenze) 1,9 %;
  - Korrelation des Reliefs 0,45.
- Rauschboden der Foto-Seite (Haelfte A gegen B, Tiefpass): Median 1,1 cm, p90 3,3 cm, > 2 cm 27 %, > 3,5 cm 8,5 %, > 7 cm 0,5 %.
- Roh an Kantenzellen, Wolke gegen Foto nach Versatz: Median 1,8 cm, p90 8,8 cm, > 2 cm 47 %, > 7 cm 12,6 %. Foto A gegen B an Kantenzellen: Median 1,0 cm, p90 2,0 cm, > 2 cm 10,6 %. Das Wolkenrelief streut also an Fugen und Steinkanten deutlich ueber den Fotokanten-Rauschboden hinaus.
- Erfindet und verschluckt (Tiefpass, relativ zum Feldmedian):
  - Wolke > 2 cm, wo Foto < 1 cm ("erfindet"): 6,0 %;
  - Foto > 2 cm, wo Wolke < 1 cm ("verschluckt"): 20,5 %.
  - Hub p5-p95: Wolke 6,2 cm, Foto 10,9 cm. Die Wolke glaettet also eher, als dass sie erfindet. Ein Teil des Foto-Hubs ist aber Rauschen, siehe den Rauschboden.
- Nach Hoehe (> 2 cm): z 0-3 m 39 % (nur 962 Zellen), z 3-6 m 44 %, z 6-9 m 54 %.

Bild `karte.png` (Wolke-Tiefpass | Fotokanten-Tiefe je Kantenzelle | Foto-Tiefpass | Differenz, +-5 cm), selbst angesehen:
- Die Kantenzellen sind fast nur waagerechte Lagerfugen in der oberen Wandhaelfte. Senkrechte Stossfugen sind selten, und unten sind nur einzelne senkrechte Kanten zu sehen.
- Der Foto-Tiefpass hat groessere Flecken mit +-5 cm (z. B. ein senkrechter roter Streifen in Feldmitte, z ca. 4-6 m). Ob das echtes Relief ist (Bossen oder Lisene) oder eine duenne Kantenstuetze, ist ANNAHME und ungeklaert. Der Rauschboden (p90 3,3 cm) spricht fuer einen erheblichen Rauschanteil.
- Lauf 1 ohne Querspreizung und ohne Maximum-Unterdrueckung zeigte an jeder waagerechten Fuge rot/blaue Doppelbaender. Ursache war das Blendenproblem (Fotos nur seitlich versetzt, waagerechte Kante gleitet in sich) plus Nachbarzellen der Kante. Lauf 1 ergab "Wolke gegen Foto > 2 cm 56 %". Diese Zahl ist ein Messfehler der Foto-Seite und nicht zu verwenden.

## 3. Urteil (16.12.)
- Auf Tiefpass-Skala weicht die Wolke von den Fotokanten ab: Median 2,0 cm, doppelt so viel wie die Foto-Seite von sich selbst (1,1 cm). Gemessen in Druckmass sind aber nur 1,9 % der messbaren Zellen > 0,8 mm H0 und 23 % > 0,4 mm H0. Der Tiefpass bestimmt die gedruckte Gestalt der Westwand also nur wenig. ANNAHME: Unterschiede unter 0,4 mm H0 sind am Druck kaum sichtbar. Das ist nicht am Druck gemessen.
- Ein Ersatz "Tiefpass aus Fotokanten" ist mit dieser Methode heute NICHT tragfaehig:
  - nur 37,5 % der Wand sind abgedeckt, unten fast nichts;
  - der eigene Rauschboden liegt bei p90 3,3 cm;
  - die Abdeckung haengt an waagerechten Fugen und Fotos mit Hoehenspreizung.
- Ein schrittweiser Umbau des TIEFPASSES lohnt deshalb fuer die Gestalt nicht vorrangig. Gewinn ist ANNAHME, ohne gepaarte Messung, und wird hier nicht behauptet.
- Lohnender ist es, die 34 "Wolke"-Eintraege nach Wirkung zu trennen:
  - Tiefpass und Wandniveau: gemessene Wirkung klein, < 0,8 mm H0 in 98 % der Zellen. Behandlung als Veto und Gegenprobe, Zaehlung ehrlich als "Wolke, unter Druckgrenze".
  - Steinstirn und Massstab des Hochpasses (Schritt 4 in `relief_aus_fotos_mono`, `steine_aus_foto --foto`, `quader_raster`): NICHT gemessen. Roh an Kanten liegen 12,6 % der Zellen > 7 cm. Die Abweichung ist also auf Steinskala gross. Das ist der naechste Messschritt.
- Offen und nicht gemessen:
  - die Nordwand;
  - der Hochpass-Massstab aus dem Scan;
  - eine gepaarte Messung "Relief mit Foto-Tiefpass gegen Bestand" im Rueckprojektions-Tor;
  - Untererfassung der 18 `putz_wandbild`-Reliefs in der Bilanz.
