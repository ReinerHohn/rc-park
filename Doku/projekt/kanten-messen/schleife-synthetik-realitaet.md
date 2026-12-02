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
- **Offen (naechste Runde):** In der geeichten Welt urteilt `kante_signiert.urteil` an richtigen Modellen falsch (Lage 0,1: Wand 'zu klein',
  Laibung 'zu gross'). Echt rechnet `rueckprojektion` das Nullniveau je Foto ueber alle Zonen heraus - die Synthetik muss die GANZE
  Urteilskette (rueckprojektion mit Nullniveau) nachbilden, dann Formklasse (Kegel/Kuppel) und Stueckurteil in der geeichten Welt neu pruefen.

## Grenzen
- ANNAHME: V3 ist nicht fehlerfrei; die echten Kennzahlen sind eine Obergrenze der Stoerung (echte V3-Abweichungen stecken mit drin).
- Eichung bisher nur an Schwabentor/V3 und 5 synthetischen Szenen; Kennzahlen nur p50/p90.
