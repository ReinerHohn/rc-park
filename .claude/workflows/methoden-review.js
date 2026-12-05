export const meta = {
  name: 'methoden-review',
  description: 'Ganze Methode gegen das Ziel pruefen: 4 Pruefer je Teilgebiet + Web-Recherche, Skeptiker je Top-Vorschlag, Rangliste nach Wirkung auf Konvergenz',
  whenToUse: 'Woechentlich, nach 2 flachen Laeufen der Auto-Schleife, oder wenn der Nutzer "Methoden-Review" sagt. args = {ziel?, objekt?} (Standard: Schwabentor bis druckfertig in Miniatur-Wunderland-Qualitaet). Nur lesen/recherchieren, rechnet nichts.',
  phases: [{ title: 'Pruefen' }, { title: 'Skeptiker' }, { title: 'Synthese' }],
}
const A = args || {}
const ZIEL = A.ziel || 'Auto-Schleife konvergiert: Schwabentor iterativ bis druckfaehiges H0-Modell (Mindestmass 0,8 mm, wasserdicht), angemalt mind. Miniatur-Wunderland-Qualitaet; danach Foto-Anleitung (minimale Fotos), danach beliebiges neues Objekt (auch hochkomplex wie Freiburger Muenster) von null'
const OBJ = A.objekt || 'schwabentor-1122'
const GRUND = `Projekt RC-Park (/home/oem/git/rc-park). Ziel: ${ZIEL}. Nur LESEN und recherchieren: nichts aendern, nichts committen, keine Rechenjobs/GPU (Kette und Auto-Schleife laufen). Regeln aus CLAUDE.md gelten, besonders METHODE (Abweichungsfinder = Motor der Schleife) und OBERSTE REGEL (Gestalt nur aus Fotokanten; Wolke/LoD2/DOM1 nur Veto). NIE die Datei /media/oem/scan/rc-park_daten/verdeckte_abnahme/* lesen oder nennen. Einstieg: CLAUDE.md, modelle/INDEX.md, tools/INDEX.md, python3 -I tools/wissen_suchen.py "<begriff>" (vor jedem Vorschlag: schon versucht? modelle/NICHTS_GEBRACHT.md). Objekt fuer Belege: modelle/${OBJ}/audit/ (abweichungen.json, bauweise_bilanz.json, elemente.json), Befunde: python3 -I tools/befund_status.py liste. Vorschlaege nur mit Beleg (Datei:Zeile, Messwert) oder als ANNAHME markiert. Deutsch.`
const VOR = { type: 'object', properties: {
  staerken: { type: 'array', items: { type: 'string' } },
  schwaechen: { type: 'array', items: { type: 'object', properties: { titel: { type: 'string' }, beleg: { type: 'string' }, folge_fuer_ziel: { type: 'string' } }, required: ['titel', 'beleg', 'folge_fuer_ziel'] } },
  vorschlaege: { type: 'array', items: { type: 'object', properties: {
    titel: { type: 'string' }, was: { type: 'string' }, wirkung_konvergenz: { type: 'string' }, beleg_oder_annahme: { type: 'string' },
    aufwand: { type: 'string', enum: ['klein', 'mittel', 'gross'] }, schon_versucht: { type: 'string' }, prio: { type: 'number' } },
    required: ['titel', 'was', 'wirkung_konvergenz', 'beleg_oder_annahme', 'aufwand', 'schon_versucht', 'prio'] } } },
  required: ['staerken', 'schwaechen', 'vorschlaege'] }
const GEBIETE = [
  { key: 'finden', t: 'FINDEN und MESSEN: tools/abweichungsfinder.py, endmodell_tor.py, foto_diff.py, fehlteile_finden.py, bestand_tor.py, Tore allgemein. Fragen: Welche Fehlerarten sieht der Finder nicht (Blindstellen: duenne Teile, Uebergaenge zwischen Koerpern, Tiefe/Relief, Verdeckung, Himmel/Kabel/Baeume)? Falsche Flecken? Taugt die Summe der Flecken als Konvergenz-Messgroesse? Wie misst man Recall des Finders ohne Nutzerhinweise (synthetische Fehler einbauen)?' },
  { key: 'bauen', t: 'BAUEN: tools/bauteile.py (Baukasten), turm_vektor.py, dach_punkte.py, ebenen_bauplan / METHODE_EBENEN_BAUPLAN.md, fassade_fein.py, Kanten-Sweep, linien_bauteile.py, generischer Weg fuer unbekannte Formen. Fragen: Kann die Kette einen Fleck "fehlt" ohne vorhandenes Bauteil in Geometrie aus Fotokanten verwandeln? Was wuerde beim Freiburger Muenster (Masswerk, Strebewerk, Fialen) scheitern? Wo formt noch Wolke/LoD2 (Relief aus Wolkennetz, Kranz-Unterkante)? Druckfaehigkeit (0,8 mm, wasserdicht).' },
  { key: 'schleife', t: 'SCHLEIFE und KONVERGENZ: tools/auto_schleife.py, .claude/workflows/nach-dem-lauf.js, tools/kurzkette.py (Merge-Tor, Sperren), tools/befund_status.py, Skill kette-schleife, 0_DURCHBRUCH_AGENTEN_SCHLEIFE.md. Fragen: Fuehrt die Arbeitsauswahl zum Ziel oder nur zu gruenen Toren? Schummel-Anreize (Geometrie weglassen, Tore lockern, Duldungen)? Lauf-zu-Lauf-Schwanken bei gleichem Code (TOR82, KET73) - wie trennt man Rauschen von Fortschritt? Abbruchkriterium flach -> Methode wechseln? Kosten/Zeit je Runde.' },
  { key: 'ablauf', t: 'ABLAUF und GRUNDLAGEN: Massstab k (tools/entscheidungen.json, Rahmen bleibt 3 % zu gross, Tore muessen k selbst anwenden -> Fehlerklasse TOR80), SfM/Kameras, Stufen-Cache/Fliessband/strace (KET81), eingefrorene Staende (KET83 Stand durch Folgelauf geoeffnet), Laufzeit ~90 min je Lauf, GPU-Auslastung, Plattenplatz. Fragen: Welche Grundlagen erzeugen wiederkehrend Fehlerklassen? Sollte k einmal am Anfang angewendet werden? Was bremst die Iterationszahl pro Nacht am meisten?' },
]
const RECH = { type: 'object', properties: { funde: { type: 'array', items: { type: 'object', properties: {
  technik: { type: 'string' }, quelle_url: { type: 'string' }, lizenz: { type: 'string' }, verkauf_ok: { type: 'string' }, passt_zu: { type: 'string' }, nutzen_fuer_ziel: { type: 'string' }, vram_8gb: { type: 'string' } },
  required: ['technik', 'quelle_url', 'lizenz', 'verkauf_ok', 'passt_zu', 'nutzen_fuer_ziel'] } } }, required: ['funde'] }
const KRITIK = { type: 'object', properties: { haelt: { type: 'boolean' }, gegenargumente: { type: 'array', items: { type: 'string' } }, schon_versucht_fundstelle: { type: 'string' }, besserer_weg: { type: 'string' } }, required: ['haelt', 'gegenargumente'] }

phase('Pruefen')
const pruef = GEBIETE.map(g => () => agent(`${GRUND}\n\nDein Gebiet: ${g.t}\nLies Code und Doku gezielt (Read offset/limit, grep), keine ganzen Ordner. Liefere Staerken, Schwaechen (mit Beleg) und hoechstens 6 Vorschlaege, prio 1 = groesste Wirkung auf die Konvergenz zum Ziel.`,
  { label: `pruefer:${g.key}`, phase: 'Pruefen', schema: VOR }).then(r => r && { gebiet: g.key, ...r }))
const rech = () => agent(`${GRUND}\n\nDu bist der RECHERCHE-Agent. Suche im Web (WebSearch, mehrere Suchen in einem Zug; WebFetch fuer Details) den Stand der Technik 2024-2026 fuer: (1) Analysis-by-Synthesis / Render-und-Vergleich zur Fehlerlokalisierung am Gebaeudemodell gegen kalibrierte Fotos, (2) Rekonstruktion von Bauteilen/CAD/Vektorgeometrie aus Fotokanten bzw. Liniensegmenten mit bekannten Kameras (z. B. Line3D++, LIMAP, Wireframe-Rekonstruktion), (3) differenzierbares Rendern/Silhouetten-Optimierung fuer Mesh-Feinform, (4) Erkennung fehlender/zusaetzlicher Teile (change detection model vs. image), (5) Fotoplanung fuer minimale Aufnahmezahl (view planning, next-best-view). Je Fund: Lizenz von Code UND Gewichten pruefen und gegen modelle/LIZENZ_WERKZEUGE.md halten (nur verkaufstauglich; NC nur Test), 8 GB VRAM? Wozu in unserer Methode passt es. Hoechstens 10 Funde, beste zuerst. Vorher grep in modelle/RECHERCHE_*.md und NICHTS_GEBRACHT.md, was schon bekannt/versucht ist, und das je Fund nennen.`,
  { label: 'recherche', phase: 'Pruefen', schema: RECH })
const alle = await parallel([...pruef, rech])
const berichte = alle.slice(0, GEBIETE.length).filter(Boolean)
const recherche = alle[GEBIETE.length]
const fehlt = GEBIETE.filter((g, i) => !alle[i]).map(g => g.key)
if (fehlt.length) log(`Pruefer ohne Ergebnis: ${fehlt.join(', ')}`)

// Top-Vorschlaege je Gebiet (prio 1-2) zum Skeptiker; Rest wird ungeprueft mitgeliefert und so benannt
const kandidaten = berichte.flatMap(b => b.vorschlaege.map(v => ({ ...v, gebiet: b.gebiet }))).sort((a, b) => a.prio - b.prio)
const top = kandidaten.filter(v => v.prio <= 2).slice(0, 8)
log(`${kandidaten.length} Vorschlaege, ${top.length} zum Skeptiker (prio <= 2, max 8); Rest ungeprueft in der Rangliste`)

phase('Skeptiker')
const geprueft = await parallel(top.map((v, i) => () => agent(`${GRUND}\n\nVersuche diesen Vorschlag zu WIDERLEGEN (Standard haelt=false, wenn unsicher): Gebiet ${v.gebiet}: "${v.titel}" - ${v.was}. Behauptete Wirkung: ${v.wirkung_konvergenz}. Beleg: ${v.beleg_oder_annahme}. Pruefe: stimmt der Beleg am Code/an den Daten? Schon versucht und gescheitert (wissen_suchen, NICHTS_GEBRACHT, Versuchsregister)? Verstoesst er gegen OBERSTE REGEL oder METHODE? Gibt es einen einfacheren/besseren Weg?`,
  { label: `skeptiker:${i + 1}`, phase: 'Skeptiker', schema: KRITIK }).then(k => ({ ...v, kritik: k }))))

phase('Synthese')
const synth = await agent(`${GRUND}\n\nFasse den Methoden-Review zusammen (Markdown, Deutsch, Anrede "mein grosser Meister", keine breiten Tabellen, Fehlerliste vor Lob). Abschnitte: 1) Groesste Schwaechen der Methode gegen das Ziel (mit Beleg). 2) RANGLISTE der Verbesserungen nach Wirkung auf die Konvergenz: je Punkt was, warum (Beleg/ANNAHME), Aufwand, Skeptiker-Urteil (haelt/widerlegt + Hauptgegenargument), schon versucht?; widerlegte Vorschlaege unten und als solche markiert; ungepruefte als 'ungeprueft'. 3) Recherche-Funde mit Lizenz/Verkauf ok und wo sie passen. 4) Drei naechste Schritte, der erste sofort startbar (Agentenauftrag in einem Satz). Kein Vorschlag, der Wolke/LoD2 als Gestalt nutzt.\n\nPRUEFERBERICHTE:\n${JSON.stringify(berichte)}\n\nSKEPTIKER:\n${JSON.stringify(geprueft.filter(Boolean))}\n\nUNGEPRUEFT:\n${JSON.stringify(kandidaten.filter(v => !top.includes(v)))}\n\nRECHERCHE:\n${JSON.stringify(recherche)}`,
  { label: 'synthese', phase: 'Synthese' })
return { synthese: synth, berichte, geprueft: geprueft.filter(Boolean), recherche, fehlende_pruefer: fehlt }
