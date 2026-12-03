# Übergabe 04.12.2026 00:05
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl.

## Auftrag
- Nutzer zuletzt: „Unbedingt weiterarbeiten.“ – vorher: „Warum haben wir es nicht schon lange drin? Ich dachte, das ist die Methode, nach der wir arbeiten.“ (Fotowahl/Kantenwahl)
- HAUPTZIEL (Nordstern): Kette baut Schwabentor automatisch mind. so gut wie V3 – BAUWEISE 63/75 (84 %), seit 01.12. unverändert.
- METHODENWECHSEL 03.12. 22:00 (Nutzer: „dein Plan klingt sehr gut“, „das kannst du gerne so umsetzen“; „es geht um die Methode, nicht ums konkrete Bauteil“):
  die drei Entscheidungen des V3-Agenten (Nutzer: „nicht per Hand … das hat schon der Agent gemacht“) als Kettenregeln:
  (1) Fotowahl je Bauteil ✓ gebaut, (3) Suche vom Foto aus ✓ gebaut (hinter Schalter), (2) Kantenwahl aus der Bauart – Agent läuft.
  Plan: modelle/PLAN_HANDMODELL_IN_KETTE.md „Stand 03.12. 22:00“; Memory project-methode-drei-entscheidungen.
- Nachrangig: Synthetik sagt Trefferquote auf ≤ 10 Punkte voraus (RunPod-Budget 10 USD, verbraucht ~4,2). „Alles beschleunigen, was geht“ (GPU).

## Erledigt und geprüft (alles auf main, gepusht)
- e34c2f034 Fotowahl + Suche vom Foto aus (tools/fotowahl.py, tools/foto_suche.py, Stufe foto_suche, MIT_FOTO_SUCHE=1, Standard aus):
  synth.log wörtlich „ALT 0/15 GRUEN, NEU 15/15 GRUEN“; echt (Bilder /media/oem/rcdaten/tmp/foto_suche_0312/echt2/fs_*.jpg selbst angesehen):
  Nische u0/u1 auf der Nischenkante (SE 2–3 mm, 9 Fotos), Uhr d_aussen 5,104 m auf dem Außenring (8 Fotos; V3 4,96 – V3 nicht Wahrheit),
  Durchfahrt FALSCH 4,870 (Kante in Steinfuge links außerhalb der Laibung), Ausladung ohne Maß (Schrägsichten fehlen).
- b72b40f81 Wächter tools/test_eine_fotowahl.py im Schnelltest: neue Fotowahl-Funktion außerhalb tools/fotowahl.py = ROT (rote Probe belegt); ALT-Liste 10 Werkzeuge darf nur schrumpfen.
- 5e5714489 Rückrechnung nutzt die eine Fotowahl (Vorrat 2×, fotowahl streicht mit Grund, auffüllen; RCPARK_RR_FOTOWAHL=0 = alt). Test tools/test_rr_fotowahl.py alt rot rc 1 / neu grün.
  Trockenlauf Schwabentor: logs kette_fw0.log (alt) / kette_fw2.log (neu) in /media/oem/rcdaten/tmp/rueckrechnung_0312/logs – 113431/113432 „unscharf/verwackelt“ raus, 5×8 Fotos, Nullniveau-Zonen vollständig. Echter Messlauf NOCH NICHT.
- Früher am Abend: GPU-Port Synthetik (19efe588f), GPU-Kettenstufen (d40a0e01b), torch in ~/.venvs/rcpark (Symlink /media/oem/scan/torch_geteilt/site),
  grob_faehigkeit (36d670a54: r12 10/11 falsch 2/245, Kombi 9/11 falsch 1/242), synth. Prüfsatz (6a523b664: synth 50 % vs echt 91 %), Platz Root 9,6 GB.
- Kombi-Pod (eigene Wolke + Verkürzung) = Rückschritt 10→9/11 → Wolken-Zweig nicht gemergt.

## Läuft gerade
- Agent „Kantenwahl aus der Bauart“ (Methode 2) · Zweig worktree-agent-a18c8dace0821ba4a (3+ Commits, gesichert auf origin/sicherung-zweige/…) · Ziel: Bauart liefert erwartete Kanten
  (Doppelkante Rahmen/Laibung, Uhr-Ringe, Nachbarkante, Durchfahrt-Fuge), Schnittstelle foto_suche.ERWARTET_JE_BAUART · nach Meldung: /3d-agent-abnahme,
  Prüfsatz beide Ordner nachrechnen (`/media/oem/scan/venv-seg/bin/python -W ignore -I /media/oem/rcdaten/tmp/verkuerzung_0312/pruefsatz_varianten_wt.py <dir>`,
  dirs …/grob_groesse_0312/dv_r12g_pod (heute 10/11, falsch 2/245) und …/kombi_0312/dv_kombi_pod (9/11, 1/242)), Bilder ansehen, mergen nur ohne Rückschritt.
- ERLEDIGT: GPU-Generator gemergt (bitgleich, Bau 118→60 s, KET37 gebaut). Agent „foto_suche nutzt bauart_kanten“ (Auftrag .claude/auftraege/foto_suche_bauart.md) läuft seit 01:20.
- (alt) Agent „GPU-Generator KET37“ · Zweig worktree-agent-a71e68588cddf9e17 · Jobs rcpark-gpugen-m2* (Logs /media/oem/scan/rc-park_daten/job_logs/) · Ziel bitgleich
  (STL sha + JSON), correlate1d/binary_dilation auf GPU; Abnahme mit Skill abnahme (bauen_abnehmen.sh schwabentor-1122).
- Nach /clear sind die Agenten nicht mehr ansprechbar: Zweige per `python3 -I tools/zweige_inventur.py --kurz` finden, Worktree-Stand selbst prüfen.

## Offene Zweige (nicht gemergt, mit Zweck)
- worktree-agent-a18c8dace0821ba4a – Kantenwahl aus der Bauart (läuft, s. o.).
- worktree-agent-a71e68588cddf9e17 – GPU-Generator (läuft, s. o.).
- worktree-agent-a59a0b1c5d5f2d380 – objekteigene Verdeckungswolke: NICHT mergen (Rückschritt umriss_auto_1); Idee Randzellen-Variante.
- worktree-agent-ae7607cc9db43139a – Ortsteine-Nachbarkante (gestoppt, ungeprüft) → in Agent Kantenwahl eingeflossen.

## Nächste Schritte
0. Uhr: Probe ra +5 cm verschiebt gemessene Kante nur 0–2 cm (Doku schleife-synthetik-realitaet „Uhr-Radius“) – klären, welcher Generator-Körper den Uhr-Außenrand bildet (Agent, Skill bauteil-runde).
1. Kantenwahl GEMERGT (81176f3f3); Agent „Fotowahl-Altbestand“ läuft (Auftrag .claude/auftraege/fotowahl_altbestand.md). Nächster freier Platz: Agent „foto_suche nutzt bauart_kanten“
   (Durchfahrt, Ausladung) – Auftrag fertig in `.claude/auftraege/foto_suche_bauart.md`. Job rcpark-rr-uhr_ra (Uhr vektor/ra, Log …/rueckrechnung_0312/logs/kette_uhr_ra.log) auswerten.
2. Nach Merge Kantenwahl: echter Messlauf Rückrechnung/foto_suche am Schwabentor (5 Parameter, Ziel 5/5; Skript /media/oem/rcdaten/tmp/rueckrechnung_0312/kette_start.sh mit WT=/home/oem/git/rc-park).
3. Stufe foto_suche baut Maße in die Massliste (nicht nur audit) → Kettenlauf → BAUWEISE + neben_*.jpg vs bestand/ (Bild zuerst, Nutzer schicken).
4. Ausladung: Fotowahl braucht Schrägsichten (beide Kanten trianguliert); ggf. Fotoauftrag an den Nutzer (Skill foto-vor-ort).
5. RCPARK_VERKUERZUNG Standard „an“ (in beiden Messungen nicht schlechter) – mit Schnelltest; GPU-Hebel weiter; Synthetik-Lücken (Ziffernrelief, Dachform, Ortsteindicke, Schatten).

## Entscheidungen des Nutzers
- ✓ Methodenwechsel (3 Regeln); ✓ torch im Generator; ✓ alles auf GPU; ✓ Worktrees gelöscht (12 + 6 Ordner); ✓ Mindestwand raus; Power-Cap 115.
- ? Ortsteine-Agent wurde gestoppt – nicht ohne Nachfrage neu starten.

## Fehler und Lehren dieser Sitzung
- Fotowahl war 3 Wochen „die Methode“, aber als 10 Einzelfunktionen verstreut, Rückrechnung ohne – Ursache: je Befund ein Agent, Speziallösung an seiner Stelle.
  Lehre „Eine Entscheidung = eine Funktion“ → Doku/projekt/pipeline.md Gilt + Wächter test_eine_fotowahl.
- Rückrechnung-Ursache vorschnell „Mauerfugen“ genannt; Bilder zeigten Doppelkante/Startlage/Unschärfe → erst Bilder (schleife-synthetik-realitaet.md).
- Zeitersparnis Kette nur ~5 %, groß nur bei Synthetik (5–6×) – nicht als „gigantisch“ verkaufen.
- Fotowahl schrumpfte Fotosätze (8→6, Nullniveau-Zonen weg) → Vorrat 2× + auffüllen.

## Wichtige Pfade und Befehle
- Prüfsatz-Auswertung: siehe „Läuft gerade“. Foto-Suche echt: /media/oem/rcdaten/tmp/foto_suche_0312/echt2/foto_suche.json + fs_*.jpg; synth: …/foto_suche_0312/synth.log.
- Merge im Hauptbaum: erzeugte Indexdateien (modelle/INDEX.md, modelle/inhalt/*) vorher nach scratchpad kopieren + `git checkout --`, nach Merge `python3 tools/baum_erzeugen.py`.
- Doku-Ast Doku/projekt/kanten-messen.md ist am Budget 110 Zeilen → älteste Versucht-Zeile nach kanten-messen/versucht_aelter.md.

## Vorsicht
- Max 2 Agenten + 1 Kette (beide Plätze belegt); RAM 15 GB; VRAM-Summe ≤ 7000 MiB. Nur eigene RunPod-Pods (keiner läuft).
- Hauptbaum hat ~177 fremde uncommittete Änderungen – nie mitcommitten, nie stashen, nie git add -A.
- Nicht anfassen, solange Agenten laufen: tools/kante_signiert.py, kante_gpu.py, foto_suche.py, bauteile.py (Kantenwahl); putz_wandbild/quader_raster/gpu_gauss (GPU-Generator).
