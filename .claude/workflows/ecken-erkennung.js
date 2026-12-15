export const meta = {
  name: 'ecken-erkennung',
  description: 'Ecken-Erkennung als Blindauftrag: Claude (opus) und Codex setzen/beurteilen Ecken unabhaengig, danach Vergleich + Zufallsprobe neu gerechnet',
  whenToUse: 'Wo das Auge besser ist als die Ecken-Peilung (Ecke ja/nein, belegte Ecken, Verdeckungsstoss). args = {stufe: "auftrag"|"claude"|"vergleich"|"alle" (Standard alle), heute (JJJJ-MM-TT), aus (Standard /media/oem/rcdaten/tmp/ecken_erkennung_1213)}. Codex-Teil laeuft ausserhalb (Datei-Uebergabe); fehlt rueckgabe_codex.json, endet der Lauf mit status "wartet_auf_codex" und wird spaeter mit stufe "vergleich" fortgesetzt.',
  phases: [{ title: 'Vorab' }, { title: 'Auftrag' }, { title: 'Claude' }, { title: 'Codex' }, { title: 'Vergleich' }, { title: 'Skeptiker' }],
}
// Uebergabe an Codex per DATEI (Nutzer 13.12.2026: "ich gebe es Codex rueber, du versuchst es selbst, wir vergleichen"): ein Workflow kann nicht verlaesslich
// auf eine andere Sitzung warten. Protokoll: Doku/projekt/pipeline/codex_ecken_auftrag/PROTOKOLL.md; Rueckgabe rueckgabe_codex.json + FERTIG.txt.
// Dieses Skript wurde noch nie ausgefuehrt (kein node zum Syntaxtest): beim ersten Lauf Fehler erwarten und beheben.
const OBJ = (p, r) => ({ type: 'object', properties: p, required: r })
const VORAB = OBJ({ ok: { type: 'boolean' }, root_frei_gb: { type: 'number' }, grund: { type: 'string' } }, ['ok', 'grund'])
const AUFTRAG = OBJ({ protokoll_vorhanden: { type: 'boolean' }, stellen_zweig_vorhanden: { type: 'boolean' }, codex_fertig: { type: 'boolean' }, codex_datei: { type: 'string' }, bemerkung: { type: 'string' } }, ['protokoll_vorhanden', 'codex_fertig'])
const CLAUDE = OBJ({ zweig: { type: 'string' }, commit: { type: 'string' }, rueckgabe: { type: 'string' }, stellen_a: { type: 'number' }, ecken_b: { type: 'number' }, fehlerliste: { type: 'array', items: { type: 'string' } } }, ['zweig', 'rueckgabe', 'fehlerliste'])
const VERGL = OBJ({ a_gemeinsam: { type: 'number' }, a_uebereinstimmung: { type: 'number' }, a_kappa: { type: 'number' }, a_widersprueche: { type: 'array', items: { type: 'string' } }, b_paare: { type: 'number' }, b_median_m: { type: 'number' }, auc_peilung_z: { type: 'number' }, auc_basis: { type: 'string' }, datei: { type: 'string' }, fehlerliste: { type: 'array', items: { type: 'string' } } }, ['a_gemeinsam', 'datei', 'fehlerliste'])
const SKEP = OBJ({ stimmt: { type: 'boolean' }, nachgerechnet: { type: 'array', items: { type: 'string' } }, einwaende: { type: 'array', items: { type: 'string' } } }, ['stimmt', 'einwaende'])

const a = args || {}
const stufe = a.stufe || 'alle'
const aus = a.aus || '/media/oem/rcdaten/tmp/ecken_erkennung_1213'
const heute = a.heute || '2026-12-13'
const ORD = 'Doku/projekt/pipeline/codex_ecken_auftrag'
const kopf = `Quelle: Tor-Messung der Ecken-Peilung (Werkzeug tools/ecken_peilung.py, Zufallsprobe AUC 0,64-0,79)\nBAUWEISE vorher: 63/66\nPlanschritt: F`
const BLIND = 'BLIND: vor dem Commit deiner Rueckgabe NICHT lesen: Doku/projekt/pipeline/ecken_*_1213/ (Zahlen), *tor*.json, holdout_marken.json, klicks_opus*.json, rueckgabe_codex.json. Gestalt nur aus Fotokanten (modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md). Kein Eingriff in Kette/Finder/Code, keine Druck-STL.'

phase('Vorab')
const v = await agent(`Fuehre GENAU diesen einen Befehl aus und gib seine JSON-Zeile unveraendert zurueck, sonst nichts: python3 -I /home/oem/git/rc-park/tools/vorab_check.py`, { label: 'vorab', phase: 'Vorab', model: 'haiku', effort: 'low', schema: VORAB })
if (!v || !v.ok) { log(`Vorab nicht ok (${v ? v.grund : 'kein Ergebnis'}) - Abbruch`); return { gestoppt: 'vorab', grund: v ? v.grund : null } }

phase('Auftrag')
const auf = await agent(`${kopf}\nPruefe in /home/oem/git/rc-park NUR (kein Rechnen): (1) existiert ${ORD}/PROTOKOLL.md (git show origin/int-stein1212b:${ORD}/PROTOKOLL.md falls nicht im Arbeitsbaum), (2) existiert Zweig origin/ecken-zufall-1213 mit Doku/projekt/pipeline/ecken_zufall_1213/stellen.json, (3) gibt es Datei ${ORD}/rueckgabe_codex.json UND ${ORD}/FERTIG.txt (im Arbeitsbaum oder auf origin/codex-ecken-rueckgabe-1213; git fetch origin codex-ecken-rueckgabe-1213 erlaubt). Nenne den Fundort in codex_datei (Pfad oder git-Ref). Nur lesen.`, { label: 'auftrag-check', phase: 'Auftrag', model: 'haiku', effort: 'low', schema: AUFTRAG })
if (!auf || !auf.protokoll_vorhanden) { log('Protokoll fehlt - Abbruch'); return { gestoppt: 'protokoll' } }
log(`Codex fertig: ${auf.codex_fertig ? 'ja (' + auf.codex_datei + ')' : 'nein - Nutzer gibt Codex ' + ORD + '/PROTOKOLL.md'}`)

let claude = null
if (stufe === 'claude' || stufe === 'alle') {
  phase('Claude')
  // Opus: nur Erkennung (Auge), gleiche Teile A-D wie bei Codex; Blind. Ein einmaliger Versuch, Obergrenze 100 Aufrufe.
  claude = await agent(`${kopf}\nProjekt /home/oem/git/rc-park, eigener Worktree, neuer Zweig claude-ecken-rueckgabe-1213 von origin/ecken-zufall-1213 (dort liegt stellen.json). Lies ${ORD}/PROTOKOLL.md (git show origin/int-stein1212b:${ORD}/PROTOKOLL.md). Fuehre Teile A, B, C aus, wie dort fuer Codex beschrieben, mit dem SELBEN Rueckgabeformat, aber Datei ${ORD}/rueckgabe_claude.json (+ rueckgabe_claude.md). Teil A: zuerst Haelfte B der Stellen, dann Haelfte A. Teil B: mindestens 6 weitere echte Ecken (anderes Bauteil als Treppenturm-Dach). Teil D weglassen. Regel vorab committen (Zeitstempel vor den Urteilen), Fotos selbst ansehen (tools/bild_klein.py, Pixelgitter), Triangulation mit tools/foto_mass.py --tri auf den SfM-Kameras der Kurzkette kurz_20261213_003812. Hoechstens 100 Werkzeugaufrufe, Root >= 1,5 GB frei sonst stoppen. ${BLIND} Commit + push, NICHT mergen. Bericht: Zweig, Commit, Fehlerliste, Nicht Geprueftes.`, { label: 'claude-erkennung', phase: 'Claude', isolation: 'worktree', model: 'opus', schema: CLAUDE })
  if (!claude) { log('Claude-Erkennung ohne Ergebnis'); return { gestoppt: 'claude' } }
  log(`Claude-Rueckgabe: ${claude.zweig} ${claude.commit || ''}, A ${claude.stellen_a || '?'} Stellen, B ${claude.ecken_b || '?'} Ecken`)
}

phase('Codex')
const codexDa = auf.codex_fertig
if (!codexDa) {
  log('wartet_auf_codex: Nutzer uebergibt Codex den Auftrag; danach Workflow mit stufe "vergleich" starten')
  return { status: 'wartet_auf_codex', protokoll: `${ORD}/PROTOKOLL.md`, claude }
}
if (stufe === 'auftrag') return { status: 'auftrag_geprueft', codex_fertig: true }

phase('Vergleich')
const vergl = await agent(`${kopf}\nProjekt /home/oem/git/rc-park. Vergleiche die zwei Rueckgaben (Fundort Codex: ${auf.codex_datei}; Claude: ${claude ? claude.zweig + ':' + claude.rueckgabe : 'Zweig claude-ecken-rueckgabe-1213 / ' + ORD + '/rueckgabe_claude.json'}). Mit einem Skript (CPU, kein Modell, Ergebnisse nach ${aus}): (A) je gemeinsamer Stelle Ja/Nein Uebereinstimmung + Cohen-kappa, Liste der Widersprueche mit Gruenden beider; (B) Paare gleicher Ecken (3D-Abstand < 0,5 m): Median 3D-Abstand und px je Foto; (C) Zufallsprobe neu: aus beiden Rueckgaben die konsensbelegten echten Ecken und Nicht-Ecken als Wahrheit nehmen (nur wo beide gleich urteilen) und die Peilungsgroesse z (tools/ecken_peilung.py, ZUFALL_Z_MIN, Messungen im Zweig ecken-zufall-1213 Doku/projekt/pipeline/ecken_zufall_1213/messung_*.jsonl) dagegen als AUC auswerten; ehrlich 'zu wenig Stellen' melden, wenn < 8 echte Ecken. Ergebnis ${aus}/vergleich.json + Kurzbericht. Nichts nach main, kein Eingriff in Kette/Finder. Fehlerliste vor Lob.`, { label: 'vergleich', phase: 'Vergleich', model: 'sonnet', schema: VERGL })
if (!vergl) { log('Vergleich ohne Ergebnis'); return { gestoppt: 'vergleich', claude } }

phase('Skeptiker')
const skep = await agent(`${kopf}\nPruefe den Vergleich ${vergl.datei} gegen die ROHDATEIEN beider Rueckgaben (nicht gegen den Bericht): rechne mindestens zwei Zahlen selbst nach (Uebereinstimmung A, ein 3D-Abstand aus B, AUC), suche Musterleck (hat ein Erkenner die Stellenwerte der Peilung gesehen?) und Zirkularitaet (Wahrheit aus der Groesse, die bewertet wird). Ergebnis: stimmt ja/nein, Einwaende. Nur lesen/rechnen.`, { label: 'skeptiker', phase: 'Skeptiker', model: 'sonnet', schema: SKEP })
return { claude, vergleich: vergl, skeptiker: skep, heute }
