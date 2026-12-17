export const meta = {
  name: 'diskussion-panel',
  description: 'Diskussion einer Frage mit frei waehlbaren, gegensaetzlichen Teilnehmern: Recherche optional, Runde 1 unabhaengig, Runde 2 Gegenrede je Paar, Runde 3 Pruefer an Rohdaten, Synthese. Nur lesen, keine GPU, keine Kette.',
  whenToUse: 'Wenn der Nutzer ueber Methode/Konvergenz/Messgeraete diskutieren will oder eine Entscheidung Widerspruch braucht. args = {frage, kontext, teilnehmer:[{key, paar, rolle, auftrag, dateien:[...]}], code:[...], recherche:[frage,...], modell_lesen, modell_pruefer}',
  phases: [
    { title: 'Recherche', detail: 'optional: Profi-Methoden mit URL' },
    { title: 'Runde 1', detail: 'Teilnehmer unabhaengig, je eigener Ausschnitt' },
    { title: 'Runde 2', detail: 'Gegenrede je Paar' },
    { title: 'Runde 3', detail: 'Pruefer prueft Top-Behauptungen an der Rohdatei' },
    { title: 'Synthese', detail: 'Rangliste, Streitfaelle bleiben Streit' },
  ],
}

// Eichung vor dem ersten echten Einsatz (Nutzer 17.12.): das Panel muss einen BEKANNTEN Fall erkennen, sonst ist es nicht verlaesslich.
const A = args || {}
if (!A.frage || !Array.isArray(A.teilnehmer) || A.teilnehmer.length < 2) throw new Error('args.frage und args.teilnehmer (>= 2) fehlen')
const LESEN = A.modell_lesen || 'sonnet', PRUEFER = A.modell_pruefer || 'opus'
const KONTEXT = A.kontext || ''
const REGEL = 'Nur lesen. Nichts aendern, keine Kette/GPU/Job starten. Jede Behauptung mit Beleg (Datei:Zeile oder Lauf+Zahl). Hoechstens 8 Behauptungen. Unbelegtes gehoert in nicht_belegt. Antworte auf Deutsch, Anrede im Ergebnis nicht noetig.'

const FINDINGS = { type: 'object', properties: { rolle: { type: 'string' }, behauptungen: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, text: { type: 'string' }, beleg: { type: 'string' }, sicherheit: { type: 'number' } }, required: ['id', 'text', 'beleg', 'sicherheit'] } }, nicht_belegt: { type: 'array', items: { type: 'string' } } }, required: ['rolle', 'behauptungen', 'nicht_belegt'] }
const REBUTTAL = { type: 'object', properties: { antworten: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, urteil: { type: 'string', enum: ['widerlegt', 'bestaetigt', 'teilweise'] }, grund: { type: 'string' }, beleg: { type: 'string' } }, required: ['id', 'urteil', 'grund', 'beleg'] } } }, required: ['antworten'] }
const VERDICT = { type: 'object', properties: { pruefungen: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, drei_zahlen: { type: 'array', items: { type: 'object', properties: { wert: { type: 'string' }, datei: { type: 'string' }, stimmt: { type: 'boolean' } }, required: ['wert', 'datei', 'stimmt'] } }, urteil: { type: 'string', enum: ['haelt', 'haelt_nicht', 'nicht_pruefbar'] } }, required: ['id', 'drei_zahlen', 'urteil'] } } }, required: ['pruefungen'] }
const RECH = { type: 'object', properties: { methoden: { type: 'array', items: { type: 'object', properties: { name: { type: 'string' }, quelle_url: { type: 'string' }, was: { type: 'string' }, passt_zu: { type: 'string' }, aufwand: { type: 'string' }, lizenz_hinweis: { type: 'string' } }, required: ['name', 'quelle_url', 'was', 'passt_zu', 'aufwand', 'lizenz_hinweis'] } }, nicht_gefunden: { type: 'array', items: { type: 'string' } } }, required: ['methoden', 'nicht_gefunden'] }

phase('Recherche')
phase('Runde 1')
const [rech, r1raw] = await Promise.all([
  parallel((A.recherche || []).map((q, i) => () => agent(`Du bist Recherchierer. ${KONTEXT}\n\nFrage: ${q}\nNutze WebSearch (Modus standard). Hoechstens 6 Methoden mit echter URL; nichts erfinden, Nichtgefundenes in nicht_gefunden. Nur verkaufstaugliche Lizenzen vorschlagen (NC nur Test), sonst Hinweis.`,
    { label: `rech${i + 1}`, phase: 'Recherche', schema: RECH, model: LESEN }))),
  parallel(A.teilnehmer.map(t => () => agent(`${KONTEXT}\n\nGrundfrage der Diskussion: ${A.frage}\n\nRolle: ${t.rolle}\nAuftrag: ${t.auftrag}\nUnterlagen (nur diese lesen): ${(t.dateien || []).join(', ')}\nCode zum Nachschlagen: ${(A.code || []).join(', ')}\n${REGEL}\nIDs deiner Behauptungen: B1, B2, ...`,
    { label: `r1:${t.key}`, phase: 'Runde 1', schema: FINDINGS, model: LESEN }))),
])
// Eindeutige IDs: Praefix Teilnehmer-Key (Fehler im ersten Panel: B1/B8 je Kritiker doppelt)
const ok1 = r1raw.map((r, i) => r && ({ ...r, key: A.teilnehmer[i].key, paar: A.teilnehmer[i].paar || A.teilnehmer[i].key, behauptungen: r.behauptungen.map(b => ({ ...b, id: `${A.teilnehmer[i].key}:${b.id}` })) })).filter(Boolean)
log(`Runde 1: ${ok1.length}/${A.teilnehmer.length} Teilnehmer, ${ok1.reduce((n, r) => n + r.behauptungen.length, 0)} Behauptungen`)

phase('Runde 2')
const r2 = (await parallel(ok1.map(me => () => {
  const gegner = ok1.filter(o => o.paar === me.paar && o.key !== me.key)
  if (!gegner.length) return Promise.resolve(null)
  const fremd = gegner.flatMap(g => g.behauptungen.map(b => ({ ...b, autor: g.key })))
  return agent(`${KONTEXT}\n\nGrundfrage: ${A.frage}\nDu bist ${me.rolle}. Dein Gegenpart hat behauptet:\n${JSON.stringify(fremd)}\n\nJe Behauptung (id unveraendert uebernehmen): widerlegt, bestaetigt oder teilweise, mit Grund und Beleg. Widersprich nur mit Beleg, gib zu, wenn er recht hat. ${REGEL}`,
    { label: `r2:${me.key}`, phase: 'Runde 2', schema: REBUTTAL, model: LESEN }).then(a => a && ({ von: me.key, antworten: a.antworten }))
}))).filter(Boolean)

const alle = ok1.flatMap(r => r.behauptungen.map(b => ({ ...b, autor: r.key })))
const urteile = {}
for (const r of r2) for (const a of r.antworten) (urteile[a.id] = urteile[a.id] || []).push({ von: r.von, urteil: a.urteil, grund: a.grund, beleg: a.beleg })
const streit = alle.filter(b => (urteile[b.id] || []).some(a => a.urteil === 'widerlegt'))
const einig = alle.filter(b => (urteile[b.id] || []).length && (urteile[b.id] || []).every(a => a.urteil === 'bestaetigt'))
const einzel = alle.filter(b => !(urteile[b.id] || []).length)
log(`Einig ${einig.length}, Streit ${streit.length}, nur einer ${einzel.length}`)

phase('Runde 3')
const top = [...streit.sort((a, b) => b.sicherheit - a.sicherheit).slice(0, 3), ...einig.sort((a, b) => b.sicherheit - a.sicherheit).slice(0, 2)]
log(`Pruefer bekommt ${top.length} von ${alle.length} Behauptungen; ${alle.length - top.length} bleiben ungeprueft und werden so benannt`)
const alleDateien = [...new Set([...(A.teilnehmer.flatMap(t => t.dateien || [])), ...(A.code || [])])]
const v = top.length ? await agent(`${KONTEXT}\n\nPrufe diese Behauptungen an den ROHDATEN: je Behauptung drei konkrete Zahlen/Stellen nachlesen und sagen, ob sie stimmen. Nur lesen.\nBehauptungen: ${JSON.stringify(top.map(b => ({ id: b.id, text: b.text, beleg: b.beleg })))}\nDateien: ${alleDateien.join(', ')}\n${REGEL}`,
  { label: 'r3:pruefer', phase: 'Runde 3', schema: VERDICT, model: PRUEFER }) : null

phase('Synthese')
const syn = await agent(`${KONTEXT}\n\nGrundfrage: ${A.frage}\nFuehre zusammen: Rangliste von hoechstens 7 Massnahmen nach Wirkung auf die Konvergenz, je mit Beleg und Aufwand. Streitfaelle nicht glaetten, beide Seiten nennen. Pruefer-Ergebnis hat Vorrang; was er nicht halten konnte, nicht aufnehmen. Ungeprueftes als ungeprueft kennzeichnen.\nEinig: ${JSON.stringify(einig)}\nStreit: ${JSON.stringify(streit.map(b => ({ ...b, urteile: urteile[b.id] })))}\nPruefung: ${JSON.stringify(v)}\nRecherche: ${JSON.stringify((rech || []).filter(Boolean))}`,
  { label: 'synthese', phase: 'Synthese', model: PRUEFER })

return { synthese: syn, einig, streit: streit.map(b => ({ ...b, urteile: urteile[b.id] })), einzel, pruefung: v, recherche: (rech || []).filter(Boolean), offen: ok1.map(r => ({ rolle: r.rolle, nicht_belegt: r.nicht_belegt })) }
