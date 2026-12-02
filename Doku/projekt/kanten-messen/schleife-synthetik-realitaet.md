# Schleife Synthetik <-> Realitaet (Kantenmessung)

Nutzer 02.12.2026: "Synthetiktests an der Realitaet testen. Dann kannst du in der Realitaet merken, was in der Synthetik noch fehlt, so
zurueckspielen und so eine richtige Verbesserungsloop bauen."

## Ablauf je Runde
1. **Synthetik:** Faelle mit bekannter Wahrheit (`tests/synth_3d_befund.py`, `tests/synth_form_befund.py`, `tests/test_kante_richtung.py`).
2. **Realitaet:** derselbe Code am Pruefsatz (11 Nutzerbefunde + V3 als Nullkontrolle, `tools/test_befund_pruefsatz.py`).
   Fairer Vergleich = Code-Stand des Pruefsatz-Laufs + NUR das geaenderte Modul tauschen (Runde 3: Commit `b9b778e4a`,
   Lauf `/media/oem/rcdaten/tmp/synth_echt_0212/lauf_r3k.sh`, Auswertung `vergleich.py --neu`). Urteilsaenderungen brauchen keine Neumessung.
3. **Realismus-Eichung:** `tests/synth_realismus.py` misst dieselben Stoerkennzahlen an V3 (echt) und an RICHTIGEN synthetischen Modellen
   (richtung_px, stueck_px, form_c_px, in px). Synthetik deutlich sauberer (p90 < 0,5 x echt) = **Synthetik-Luecke**.
4. **Zurueckspielen:** fehlendes Phaenomen in den Simulator (`tests/synth_szene.py`), bis die Kennzahl passt und der echte Fehler in der
   Synthetik von selbst auftritt.
5. **Methode verbessern:** erst dann; gilt nur, wenn Synthetik (geeichte Welt) UND Realitaet (Pruefsatz) gruen sind.

## Runden
- **Runde 1 (02.12.):** Realitaet: Stueckurteil 5 Fehlalarme an V3, Synthetik glatt gruen. Luecke stueck_px (3,7 gegen 13,1 px) und form_c_px
  (0,2 gegen 9,1 px). Phaenomen **Mauerwerk** (Quader, Fugen, Steinton, Korn; `synth_szene.mauerwerk`, `mit_textur`) -> stueck_px 20,1, form_c_px 8,8;
  Fehlalarm 'zu gross' an der richtigen Kuppel tritt synthetisch auf (mit Stueckurteil als Befund). Methode: Stueckurteil nur Hinweis.
  Erklaert auch, warum der Tuermchen-Kegel an echten Fotos verfehlt wird (Formwert-Streuung durch Steinstruktur).
- **Runde 2 (02.12.):** Luecke richtung_px (1,1 gegen 7,1 px), Mauerwerk aendert sie nicht. Phaenomen **Kamera-Lagefehler**
  (`Kamera.gestoert`, Std je Achse; Modell mit ungestoerter Kamera) -> bei 0,25 Grad alle drei Kennzahlen wie echt:
  richtung 2,95/6,11 (echt 2,04/7,10), stueck 3,87/12,87 (4,45/13,13), form 9,21 p90 (9,13). = **geeichte Welt** "Mauerwerk+Lage 0,25".
- **Runde 3 (02.12.):** Methodenidee aus der geeichten Welt: Nullniveau je Foto UND Kantenrichtung (`rueckprojektion.nullniveau_richtung`, Lagefehler verschiebt links +s / rechts -s, der skalare Median sieht das nicht). Realitaet (Pruefsatz): 3 statt 2 Falschmeldungen, Trefferquote gleich -> NICHT uebernommen (Schalter `RCPARK_NULL_RICHTUNG=1`, Standard aus). Ursache gemessen (neue Kennzahl richtung_rest_px = Streuung nach Abzug des Medians je Foto+Richtung): echt 2,04 -> 1,17 px (nur ~die Haelfte kamera-artig), Synthetik Lage 0,25 4,5 -> 0,27 px (fast rein kamera-artig) = Welt aus Runde 2 'richtig aus falschem Grund'.
- **Runde 4 (02.12.):** Phaenomen **Bautoleranz** je Teil (`synth_szene.bautoleranz`: Verschiebung + Groesse je Teil, Std sigma) + kleinerer Lagefehler. Welt **Mauerwerk + Lage 0,1 Grad + Toleranz 0,02 m** trifft alle 4 Kennzahlen (p50/p90): richtung 3,61/7,95 (echt 2,04/7,10), stueck 4,00/12,38 (4,45/13,13), form 2,25/9,00 (1,45/9,13), rest 2,34/5,67 (1,17/5,74) = **geeichte Welt** (Stand). Meldungen gegen die WAHRHEIT gezaehlt (wahre Abweichung der Toleranz bekannt, Befund wie rueckprojektion erst ab Druckmass 7 cm): Standardmessung 0 FALSCH in allen Welten (nur 'richtig' oder Grenzfall wahr 5,8 cm / gemessen 9,1 cm); Stueckurteil als Befund 1 FALSCH (Mauerwerk) -> Entscheidung Hinweis bestaetigt. Beobachtung: Wand-Groesse wird um 0,4-3,4 cm UEBERschaetzt (4 Faelle) - naechste Runde.
- **Offen:** p50 der geeichten Welt etwas zu hoch (richtung 3,6 gegen 2,0) -> Lage/Toleranz feiner eichen; Ueberschaetzung der Wand-Groesse; Formklasse (Kegel/Kuppel) in der geeichten Welt mit Mehrheit ueber mehr Fotos pruefen; Kennzahlen nur aus Schwabentor/V3.

## Grenzen
- ANNAHME: V3 ist nicht fehlerfrei; die echten Kennzahlen sind eine Obergrenze der Stoerung (echte V3-Abweichungen stecken mit drin).
- Eichung bisher nur an Schwabentor/V3 und 5 synthetischen Szenen; Kennzahlen nur p50/p90.
