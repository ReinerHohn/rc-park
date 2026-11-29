# Logbuch Kette Laufzeit 29.11.2026 (Nutzer: "Zeit ist das Allerwichtigste", "Beweise, dass wir die Kette maximal beschleunigt haben")
Zweig worktree-agent-a04009bb382a4adf2. Waehrend Lauf 1129b lief: nur Code + synthetische Tests, kein Rechenjob, kein voller Schnelltest. Ausgangsbericht: /media/oem/rcdaten/tmp/kette_effizienz_1129/notizen.md.

## Fehler / Grenzen zuerst
- Nichts davon am echten Lauf belegt (Probelauf 1129c/1129d steht aus). Voller Schnelltest + regression.py (Skill tools-pruefen 2/3) NICHT gelaufen (Rechenverbot waehrend 1129b).
- 1129b gegen 1129c ist KEIN Gleichheitsbeweis: --ab bauen liest den Stand des Vorlaufs (Rahmen-Stempel wechselt e705380bde46/015c3015c572 je nach STL des Vorlaufs). Beweis nur von einem gesicherten Startstand aus (Plan in der Uebergabe unten).
- B4 (Relief-Vorbereitung je Wand cachen) NICHT gebaut: die Eingabemenge von wand_vorbereiten ist nur per strace sicher (cv2.imread usw.), unter der Stufen-Spur ist strace schon belegt; Liste von Hand = Lehre 22.11.
- B6 (einfaedige Stufen) NICHT gebaut: vordach_profil-Abstieg ist gierig-sequentiell (jede Verbesserung aendert den naechsten Kandidaten), nur die Startsuche ist unabhaengig - Anteil unbekannt, erst messen. fenster_ortho_fein (3,7 Kerne) und konvergenz (4,3) sind nicht einfaedig.
- mono 2 x 3500 MiB passt nie: job_start bucht nur bei gemessen + Buchung <= 7000, buchbar sind 6500.

## Eintraege
- 12:21 Merge main -> Zweig (233971325); Kopfzeilen vereint, Doku main-Seite. Tests stufen_parallel/_mono/bau_cache gruen.
- 12:27 B1 Ursache w00-Kippen: 14/14 Laeufe (gesamtkette.log 25.-29.11.) Punktzahl folgt dem Rahmen-Stempel: 47d2b0cb7556 -> 1643xxx, e705380bde46 -> 1552xxx, 015c3015c572 -> 1524xxx; T_ z 0,028 vs 0,039 m. Ablage je Schluessel (fafb5c858). ANNAHME: Mechanismus = fotos_fuer_wand vergleicht Kamerazentren im Werkzeugrahmen mit LoD2-Wandpunkten (Grenzwinkel/Abdeckung kippt) - welches Foto kippt, nicht nachgerechnet.
- 12:30 B2 lauter Rueckfall + Buchungsvorschlag (5ab882108). Rot (alter Code): 5 FEHLER, gruen 11 ok.
- 12:33 B3 stufen_cache fuer draehte (c3aced418).
- 12:38 C kette_grenze (637cfc958). 1129a: STUFEN 114, gemessen 147,3 min, Schranke 26,0 min (P-Kern-Arbeit), Abstand 121,2 min (82,3 %), URTEIL NICHT BEWIESEN (keine Spur).
- 12:42 B5 Ebenen-Zonen nebeneinander (ed0fba78f).
- 12:47 lauf_bitgleich --inhalt (747a3b712).

## UEBERGABE 2026-11-29 12:50
Naechster Schritt (Nutzer startet): Startstand sichern -> 1129c (alles an + Spur) -> Startstand zurueck -> 1129d (Referenz) -> lauf_bitgleich --inhalt C gegen D -> kette_grenze auf 1129c. Befehle im Agentenbericht vom 29.11.
