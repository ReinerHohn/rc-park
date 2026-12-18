# Ziel: Turm Schwabentor konvergierend so weit verbessern wie moeglich (Nutzer 18.12.2026)  ← [pipeline.md](../pipeline.md)

Vorgehen: Skills `konvergenz-aufbauen` (global) + `konvergenz-messung` (RC-Park). Nachweis des Messgeraets: `meilenstein_messfaehigkeit_20261218.md`.

## Zielformel
Je Runde: einen echten Fehler am Turm bauen, gepaart messen, nur bei Nachweis nach main. Wiederholen, bis das Stoppkriterium greift.

## Leitgroesse und Bezug
- Leitgroesse: gepaarter Restwert je Foto (m), fester Fotosatz `modelle/schwabentor-1122/bestand/finder_fotosatz.json`, Finder a76d78c6053d.
- Bezug (Runde 0): STL f456c650, Messdaten `/media/oem/rcdaten/tmp/mg1217/aus_neu`. Gesamt-Restwert und Restwert je Seite (Nord/Sued/West/Ost) beim ersten Lauf der Schleife als Zahl hier eintragen (ANNAHME bis dahin: nicht festgehalten).
- Schwere/Bauweise nur Etikett, nie Tor.

## Annahme einer Runde (alle muessen gelten)
1. Gepaarter Restwert je Foto besser als Bezug um mehr als das Band 0,031 m (Nachweisgrenze ~1 cm), kein Seitenrueckschritt.
2. Nebeneinander-Bild neben `bestand/` ansehen: nicht schlechter, betroffenes Teil naeher am Foto.
3. Betroffene Tests + `abnahme` gruen. Dann neuer Bezug = neues STL, 3D-Seite aktualisieren (handy-3d).

## Stoppkriterium ("so weit wie moeglich")
Die Schleife endet, wenn ALLE gelten:
- 3 Runden in Folge ohne Verbesserung ueber dem Band (0,031 m) UND
- die Arbeitsliste enthaelt keinen echten (bildgeprueften) Fleck mehr, nur Phantome/Unter-Nachweisgrenze UND
- Restwert je Seite liegt nicht ueber dem Foto-Rauschen (Schwere/Phantome gelten nicht).
Dann: Abschlussbericht mit Restwert vorher/nachher, Bildern, Liste der Phantome und der Feinheiten < 1 cm (ungeprueft: zweite Positivkontrolle an kleinem Teil noetig).

## Grenzen (ehrlich)
- "So weit wie moeglich" ist durch das Messgeraet begrenzt: unter ~1 cm und fehlende Teile/Verbindungen sehen wir nur ueber Restwert + Bild.
- Fotolage: Teile ohne Fotos werden nicht gebaut (Fotoauftrag stattdessen).
- Ein Messjob zur Zeit, max. 2 Bau-Agenten.

## Baseline 18.12. (Finder de8c15bbe218, STL f456c650, 160 Fotos, Kleinstufe aus)
Mittel Restwert je Foto 0,3586 m, Median 0,2513 m (160 Fotos). Pro Seite N/S/W/O noch nicht ausgewertet. Lauf /media/oem/rcdaten/tmp/baseline1218/mess/bezug/liste/abweichungen.json (rest_je_foto). Zahl wird beim ersten Bauversuch gepaart verglichen.
