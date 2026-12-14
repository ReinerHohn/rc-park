export const meta = {
  name: 'nach-dem-lauf',
  description: 'Rote Meldungen eines Kettenlaufs je Klasse pruefen (Plan M3): Inventar lesen, je Klasse ohne Entscheidung ein lesender Pruefagent mit Fotos, Skeptiker, Entscheidungsvorschlag-Datei',
  whenToUse: 'Nach jedem vollen Kettenlauf (Skill lauf-auswerten), wenn audit/rot_inventar.json Klassen ohne Entscheidung hat. args = {objekt, lauf, max_klassen (Standard 6), heute (JJJJ-MM-TT), audit (Ordner des Laufs, Standard modelle/<objekt>/audit)}',
  phases: [{ title: 'Inventar' }, { title: 'Pruefen' }, { title: 'Skeptiker' }, { title: 'Vorschlag' }],
}
// Plan .claude/auftraege/rote_meldungen_plan.md M3: Entscheidung je KLASSE einmal (gebaut / widerlegt mit Tor-Reparatur / geduldet bis Datum mit
// Nutzerzitat), neu entscheiden nur bei Zustandswechsel. Dieser Workflow ENTSCHEIDET NICHT: er liefert Vorschlaege. Eintragen in
// tools/befunde_status.json macht nur die Hauptsitzung (geduldet braucht immer ein echtes Nutzerzitat). Alle Agenten nur lesend, keine GPU, kein Lauf.
const TOKENREGEL = 'TOKENREGEL (gemessen 14.12.: Bash-Ausgaben sind 90 % der Werkzeugzeichen, Subagenten 76 % der Output-Tokens): ' + 'Quelltext NIE ganz lesen - erst grep -n/rg, dann sed -n <=80 Zeilen oder Read mit offset/limit; Ausgaben immer mit head/tail/cut -c1-200 kuerzen; ' + 'keine ganzen Logs/JSON ausgeben, Auszug per python -I; Bericht kurz (Fehlerliste, Zweig, Pfade, Zahlen), keine Wiederholung des Auftrags; ' + 'Opus nur fuer echte Entscheidungen/Geometrie-Urteile, Routine auf sonnet/haiku. Skill tokens-sparen. ';
const REGEL = TOKENREGEL + 'OBERSTE REGEL: GESTALT NUR AUS FOTOKANTEN - Form kommt aus Fotos/Fotokanten; dichte Wolke/LoD2/DOM1 nur Lage-Veto/Hoehe/Gegenprobe. ' +
  'Du arbeitest NUR LESEND: keine Datei aendern (ausser wo ausdruecklich verlangt), keine Kette/Kurzkette/GPU/Job starten, nichts in tools/befunde_status.json schreiben. ' +
  'Bild schlaegt Zahl: Bilder mit dem Read-Werkzeug selbst ansehen. Nutzerhinweise/verdeckte Abnahmeliste gibt es fuer dich nicht.'
const INV = { type: 'object', properties: {
  datei: { type: 'string' }, zeile: { type: 'string' }, n_klassen_ohne_entscheidung: { type: 'number' },
  klassen: { type: 'array', items: { type: 'object', properties: {
    klasse: { type: 'string' }, n: { type: 'number' }, zustandswechsel: { type: 'array', items: { type: 'string' } }, max_alter_laeufe: { type: 'number' },
    beispiel_kennungen: { type: 'array', items: { type: 'string' } }, beispiel_texte: { type: 'array', items: { type: 'string' } }, quellen: { type: 'array', items: { type: 'string' } },
  }, required: ['klasse', 'n', 'zustandswechsel', 'beispiel_kennungen'] } },
}, required: ['datei', 'zeile', 'klassen', 'n_klassen_ohne_entscheidung'] }
const PRUEF = { type: 'object', properties: {
  vorschlag: { type: 'string', enum: ['gebaut', 'widerlegt_tor_reparieren', 'echter_mangel_bauen', 'duldung_vorschlagen', 'unklar_fotoauftrag'] },
  begruendung: { type: 'string' }, angesehene_bilder: { type: 'array', items: { type: 'string' } },
  ursache_klasse: { type: 'string' }, naechster_schritt: { type: 'string' }, betroffene_tools: { type: 'array', items: { type: 'string' } },
}, required: ['vorschlag', 'begruendung', 'angesehene_bilder', 'naechster_schritt'] }
const SKEP = { type: 'object', properties: { haelt: { type: 'boolean' }, einwaende: { type: 'array', items: { type: 'string' } }, gegenbeleg_bilder: { type: 'array', items: { type: 'string' } } }, required: ['haelt', 'einwaende'] }

const { objekt, lauf, heute } = args || {}
const AUDIT = (args && args.audit) || `modelle/${objekt}/audit`   // Lauf-eigener Audit-Ordner (z. B. eingefrorener Stand), wenn modelle/<obj>/audit schon vom naechsten Lauf ueberschrieben wird
const MAX = (args && args.max_klassen) || 6
if (!objekt || !lauf) { log('args braucht {objekt, lauf[, max_klassen, heute]}'); return null }

phase('Inventar')
const inv = await agent(`${REGEL}
Lies das Rot-Inventar des Laufs ${lauf} fuer Objekt ${objekt}: zuerst ${AUDIT}/rot_inventar.json; gehoert es nicht zu Lauf ${lauf} (Feld lauf), dann /media/oem/scan/rc-park_daten/rot_inventar/${objekt}/laeufe/${lauf}/rot_inventar.json.
Fehlt beides: python3 -I tools/rot_inventar.py ${objekt} --lauf ${lauf} --kurz --aus <scratchpad>/rot_inventar.json (nur lesend, schreibt nichts unter tools/).
Gib JEDE Klasse aus 'klassen' mit ohne_entscheidung > 0 zurueck (keine weglassen), sortiert: zuerst Klassen mit Zustandswechsel (neue Kennung, Klasse waechst, wieder rot), dann nach hoechstem alter_laeufe, dann n.
Je Klasse bis zu 3 beispiel_kennungen + deren texte + quellen (audit-Dateien) aus 'eintraege'. zeile = Feld 'zeile' der Datei.`, { phase: 'Inventar', label: 'inventar', schema: INV })
if (!inv) return { fehler: 'Inventar nicht lesbar' }
log(inv.zeile)
const alle = inv.klassen || []
const gewaehlt = alle.slice(0, MAX)
if (alle.length > MAX) log(`NICHT GEPRUEFT in diesem Durchlauf (max_klassen ${MAX}): ${alle.length - MAX} Klassen - ${alle.slice(MAX).map(k => k.klasse).join('; ')}`)
if (!gewaehlt.length) return { inventar: inv.zeile, vorschlaege: [], hinweis: 'keine Klasse ohne Entscheidung' }

const ergebnisse = await pipeline(gewaehlt,
  (k) => agent(`${REGEL}
Objekt ${objekt}, Lauf ${lauf}. Rote Klasse ohne Entscheidung: "${k.klasse}" (${k.n} Stellen, Zustandswechsel: ${(k.zustandswechsel || []).join(', ') || 'dauerrot'}, Alter bis ${k.max_alter_laeufe || '?'} Laeufe).
Beispiele: ${JSON.stringify({ kennungen: k.beispiel_kennungen, texte: k.beispiel_texte, quellen: k.quellen })}
Aufgabe: Ist das ein ECHTER Mangel des Modells, ein bereits GEBAUTES (Tor veraltet), oder ein FEHLALARM des Tors (Tor misst das Falsche)?
- Lies das Tor-Werkzeug, das die Meldung erzeugt (tools/<tor>.py, nur die betroffene Funktion) und die audit-JSON-Eintraege der Beispiele.
- Sieh dir die passenden Bilder an: ${AUDIT}/neben_*.jpg, Detail-/Tor-Bilder der Zone in ${AUDIT}/ (NUR diesen Ordner fuer Lauf ${lauf}; modelle/${objekt}/audit kann schon ein spaeterer Lauf sein), Bestand modelle/${objekt}/bestand/, und mindestens 2 echte Fotos der Stelle (Fotopfade stehen in den audit-JSON bzw. messprotokoll). Liste jedes angesehene Bild.
- Pruefe Vorgeschichte: python3 -I tools/wissen_suchen.py "<zone oder tor>" (Kopf der Ausgabe genuegt) und tools/befunde_status.json nach derselben Zone.
- vorschlag: gebaut | widerlegt_tor_reparieren (Fehlalarm: nenne die Ursache als Klasse und die Tor-Stelle, NIE stummschalten) | echter_mangel_bauen (welcher Bauteil/Stufe, Form aus welchen Fotos) | duldung_vorschlagen (nur wenn echt, aber bewusst spaeter; Hauptsitzung holt Nutzerzitat) | unklar_fotoauftrag.
Keine unbelegte Behauptung; Annahmen als "ANNAHME: ...".`, { phase: 'Pruefen', label: `pruefen:${k.klasse.slice(0, 40)}`, schema: PRUEF }),
  (p, k) => p && agent(`${REGEL}
Du bist Skeptiker. Ein Pruefagent schlaegt fuer die rote Klasse "${k.klasse}" (Objekt ${objekt}, Lauf ${lauf}, Beispiele ${JSON.stringify(k.beispiel_kennungen)}) vor: ${JSON.stringify(p)}.
Versuche den Vorschlag zu WIDERLEGEN: sieh dir die genannten Bilder und mindestens ein weiteres Foto/Detailbild derselben Stelle selbst an; pruefe, ob "widerlegt" in Wahrheit ein echter Mangel ist (Rueckschritt verschleiert) und ob "gebaut" am Bild sichtbar ist. Im Zweifel haelt=false.`,
    { phase: 'Skeptiker', label: `skeptiker:${k.klasse.slice(0, 40)}`, schema: SKEP }).then(s => ({ klasse: k.klasse, n: k.n, zustandswechsel: k.zustandswechsel, kennungen: k.beispiel_kennungen, pruefung: p, skeptiker: s })),
)
const vorschlaege = ergebnisse.filter(Boolean)
const fehlend = gewaehlt.length - vorschlaege.length
if (fehlend) log(`${fehlend} Klassen ohne Ergebnis (Agent ausgefallen) - nicht geprueft`)

phase('Vorschlag')
const ziel = `/media/oem/scan/rc-park_daten/rot_inventar/${objekt}/laeufe/${lauf}/vorschlaege_nach_dem_lauf.json`
const datei = await agent(`Schreibe genau diese Datei (Ordner anlegen falls noetig): ${ziel}
Inhalt: JSON {"workflow":"nach-dem-lauf","objekt":"${objekt}","lauf":"${lauf}","erstellt":"${heute || ''}","inventar":${JSON.stringify(inv.zeile)},"max_klassen":${MAX},"nicht_geprueft":${JSON.stringify(alle.slice(MAX).map(k => k.klasse))},"vorschlaege":<die Liste unten>}.
Je Vorschlag zusaetzlich Feld "status_vorschlag": wenn skeptiker.haelt=false -> "strittig"; sonst pruefung.vorschlag. NICHTS anderes schreiben, NICHT in tools/befunde_status.json.
Liste: ${JSON.stringify(vorschlaege)}
Antworte nur mit dem Pfad.`, { phase: 'Vorschlag', label: 'vorschlag-datei', effort: 'low' })
return { inventar: inv.zeile, datei, geprueft: vorschlaege.length, nicht_geprueft: alle.length - gewaehlt.length,
  vorschlaege: vorschlaege.map(v => ({ klasse: v.klasse, n: v.n, vorschlag: v.pruefung && v.pruefung.vorschlag, haelt: v.skeptiker && v.skeptiker.haelt, naechster_schritt: v.pruefung && v.pruefung.naechster_schritt })) }
