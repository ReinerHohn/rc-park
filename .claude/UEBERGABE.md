# Übergabe 03.12.2026 23:50
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl.

## Auftrag
- HAUPTZIEL (Nordstern): Kette baut Schwabentor automatisch mind. so gut wie V3 – BAUWEISE heute 63/75 (84 %), seit 01.12. unverändert.
- METHODENWECHSEL 03.12. 22:00 (Nutzer: „dein Plan klingt sehr gut“, „setz das so um“; „es geht um die Methode, nicht ums konkrete Bauteil“):
  die drei Entscheidungen, die bei V3 der AGENT beim Punktepicken traf (Nutzer: „nicht per Hand, das hat schon der Agent gemacht“), als Kettenregeln:
  (1) Fotowahl je Bauteil, (2) Kantenwahl aus der Bauart, (3) Suche vom Foto aus (Zone → Triangulation ≥ 3 gute Fotos). Rückrechnung nur Feinschliff.
  Plan: modelle/PLAN_HANDMODELL_IN_KETTE.md „Stand 03.12. 22:00“; Memory project-methode-drei-entscheidungen.
- Etappe Synthetik-Vorhersagekraft (≤ 10 Punkte) läuft nachrangig weiter. Nutzer: „alles beschleunigen, was geht“ + „Generatorumgebung soll auch Torch bekommen“.

## Erledigt und geprüft (heute Abend, alles auf main + gepusht)
- 19efe588f GPU-Port Synthetik/Kantenmessung: bitgleich, befund 552→98 s, T1 100→17 s, Schleife 403→63 s.
- d40a0e01b GPU-Kettenstufen: oeffnungen 182→36 s, fassaden 770→542 s, ebenen 183→115 s, freiraum CPU 800→73 s; OPENBLAS 1 Faden. Befunde KET38/GPU-* gebaut, LZ1/KET37 in Arbeit.
- torch in ~/.venvs/rcpark per Symlink-Ordner /media/oem/scan/torch_geteilt/site (+ zz_torch_geteilt.pth, LIESMICH); Generator-Tests vorher=nachher (12/12, hybrid 6/8 schon vorher rot).
- Kombi-Pod (eigene Wolke + Verkürzung): Rückschritt 10→9/11 → Wolken-Zweig a59a0b1c NICHT gemergt (Ursache: Wolke verdeckt Nahfotos am Nachbardach, umriss_auto_1).
- 36d670a54 grob_faehigkeit: „fehlt“ nur wo Modell Grobkanten erzeugen kann (flaches Relief → Feinmessung). Selbst nachgerechnet: r12 10/11 falsch 3→2/245, Kombi 9/11 falsch 4→1 (verkürzung_an 0/242).
- 6a523b664 synthetischer Prüfsatz „gleiche Arten“: synth 50 % vs echt 91 % (−41 Punkte), Lücken benannt (Ziffernrelief, Dachform, Ortsteindicke, Schatten).
- Rückrechnung echt 0/5 Ursachen je Parameter (Bilder angesehen) in schleife-synthetik-realitaet.md.
- e34c2f034 Fotowahl + Suche vom Foto aus (Stufe foto_suche, MIT_FOTO_SUCHE=1): synth alt 0/15 → neu 15/15; echt 3/5 Maße (Nische u0/u1, Uhr 5,104 m, Bilder angesehen), Durchfahrt FALSCH (Fuge), Ausladung ohne Maß.
- Wächter test_eine_fotowahl (neue Fotowahl außerhalb tools/fotowahl.py = ROT); Rückrechnung nutzt die eine Fotowahl (test_rr_fotowahl; Trockenlauf: 113431/113432 raus, 8 Fotos bleiben).
- Platz: Root 1,3 → 9,6 GB (Nutzer „Ja“: 12 gemergte/saubere Worktrees + 6 verwaiste Ordner gelöscht).

## Läuft gerade
- Agent GPU-Generator KET37 (bitgleich, correlate1d/binary_dilation), ab 23:05.
- Agent Methode (2) Kantenwahl aus der Bauart (Doppelkante Rahmen/Laibung, Uhr-Ringe, Nachbarkante; nutzt Zweig ae7607cc), ab 22:40.
- Nach /clear nicht ansprechbar → Zweige mit /3d-agent-abnahme prüfen (zweige_inventur zeigt sie).

## Offene Zweige
- worktree-agent-a59a0b1c5d5f2d380 – objekteigene Verdeckungswolke, NICHT mergen (Rückschritt); Vorschlag Randzellen-Variante + Teilneumessung.
- worktree-agent-ae7607cc9db43139a – Ortsteine-Nachbarkante (Agent gestoppt, ungeprüft, gesichert) → geht in Agent (2) ein.

## Nächste Schritte
0. Nächster freier Agentenplatz: Fotowahl-Altbestand umstellen (endmodell_tor, vordach_profil, oeffnung_bauart, dach_wandbild) – Auftrag liegt in scratchpad auftrag_fotowahl_altbestand.md (bei /clear neu schreiben nach test_eine_fotowahl ALT-Liste).
1. Berichte der zwei Methoden-Agenten abnehmen (Prüfsatz beide Ordner nachrechnen, Bilder ansehen), mergen nur ohne Rückschritt.
2. Danach: Rückrechnung/neue Stufe echt am Schwabentor (Ziel 5/5 statt 0/5), dann Kettenlauf mit neuen Stufen → BAUWEISE + neben_*.jpg vs Bestand.
3. RCPARK_VERKUERZUNG Standard „an“ (in beiden Messungen nicht schlechter) – mit Schnelltest.
4. GPU-Hebel: Generator binary_dilation/quader_raster (~250→110 s), Synthetik-Kopien bündeln, Teilkarten auf GPU, vordach_profil.
5. Synthetik-Lücken (Ziffernrelief, Dachform, Ortsteindicke, Schatten) in synth_pruefsatz.

## Entscheidungen des Nutzers
- ✓ Methodenwechsel; ✓ torch im Generator; ✓ Worktrees gelöscht; ✓ GPU zuerst; Mindestwand raus; Druckbarkeit weg; Power-Cap 115.
- ? Ortsteine-Agent wurde (vom Nutzer/App) gestoppt – nicht ohne Nachfrage neu starten (sein Fix fließt in Agent (2)).

## Fehler und Lehren dieser Sitzung
- Rückrechnung-Ursache vorschnell „Mauerfugen“ genannt; Bilder zeigten Doppelkante/Startlage/Unschärfe → erst Bilder, dann Ursache.
- Zeitersparnis Kette nur ~5 % (Stufen), groß nur bei Synthetik (5–6x) – nicht als „gigantisch“ verkaufen.
- Merge im Hauptbaum scheitert an erzeugten Indexdateien (modelle/INDEX.md, modelle/inhalt/*) → Kopie, checkout, merge, baum_erzeugen.

## Vorsicht
- Max 2 Agenten + 1 Kette; RAM 15 GB; VRAM-Summe ≤ 7000 MiB. RunPod Etappe ~4,2 von 10 USD.
- Hauptbaum hat ~177 fremde uncommittete Änderungen – nie mitcommitten, nie stashen.
