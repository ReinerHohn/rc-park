export const meta = {
  name: 'plan-schleife',
  description: 'Lage messen (Befunde, Flecken, Zweige, Jobs), Plan ueber alle bekannten Befunde fortschreiben, Skeptiker, dann je Planschritt ein Agent mit dem guenstigsten passenden Modell und unabhaengige Abnahme',
  whenToUse: 'Wenn der Nutzer nach dem Weg/Plan fragt ("wie kommen wir ans Ziel", "Plan ueber die Befunde"), nach 2 flachen Kettenlaeufen, einmal je Arbeitstag vor neuen Agentenauftraegen. args = {objekt (Standard schwabentor-1122), heute (JJJJ-MM-TT, Pflicht), modus ("plan" = nur Lage+Plan+Skeptiker, Standard | "abarbeiten" = zusaetzlich Schritte ausfuehren), max_schritte (Standard 2, hoechstens 2 gleichzeitig), einwaende (Liste: Einwaende des letzten Skeptikers), aus (Ausgabeordner, Standard /media/oem/rcdaten/tmp/plan_schleife), auftrag (Liste woertlicher Nutzerzitate der Sitzung), notizen (Liste: was die Hauptsitzung erledigt/gestartet/gelernt hat), plan_modell (Standard opus: Plan und Skeptiker laufen fest darauf, unabhaengig vom Sitzungsmodell), sparstufe (0 normal | 1 sparsam | 2 minimal; steigt von selbst, wenn ein Token-Ziel des Zugs zur Neige geht)}. Schreibt am Ende IMMER einen Uebergabe-Entwurf und gibt nur ein kurzes Ergebnis zurueck (Kontext klein halten); volle Agentenergebnisse stehen im journal.jsonl des Laufs. Mergt nichts und schreibt nichts in den Haupt-Checkout: Plan-Datei und Zweige uebernimmt die Hauptsitzung.',
  phases: [
    { title: 'Lage', detail: 'Register, Flecken, Zweige, Jobs messen', model: 'haiku' },
    { title: 'Plan', detail: 'Plan ueber alle Befunde fortschreiben', model: 'opus' },
    { title: 'Skeptiker', detail: 'Plan gegen Wissensbaum und Messwerte pruefen', model: 'opus' },
    { title: 'Abarbeiten', detail: 'je Schritt ein Agent, Modell nach Aufgabenklasse' },
    { title: 'Abnahme', detail: 'unabhaengige Pruefung je Schritt, Messung nacheinander' },
    { title: 'Uebergabe', detail: 'Uebergabe-Entwurf schreiben, kurzes Ergebnis zurueckgeben', model: 'sonnet' },
  ],
}
// Anlass (Nutzer 06.12.2026): "immer wieder den Weg anschauen, einen Plan entwickeln, dann den mit geeigneten, moeglichst guenstigen Agenten
// abarbeiten fuer jeden Schritt". Vorlaeufer von Hand: Doku/projekt/pipeline/plan_befunde_1206.md. Verwandt: methoden-review (bewertet die Methode,
// arbeitet nichts ab), nach-dem-lauf (rote Klassen eines Laufs), tools/auto_schleife.py (je Fleck ein Agent, festes Modell).
// Dieser Workflow ENTSCHEIDET NICHT ueber Merge, Duldung oder Bezugswerte: er liefert Plan, Zweige und Abnahme-Urteile an die Hauptsitzung.
const A = args || {}
const OBJ = A.objekt || 'schwabentor-1122'
const HEUTE = A.heute
const MODUS = A.modus || 'plan'
const MAX = Math.min(A.max_schritte || 2, 6)
const AUS = A.aus || '/media/oem/rcdaten/tmp/plan_schleife'
if (!HEUTE) { log('args braucht {heute: "JJJJ-MM-TT"}'); return null }

// Modell je Aufgabenklasse: so guenstig wie die Aufgabe erlaubt.
const MODELL = { mechanisch: 'haiku', werkzeug: 'sonnet', ursache: 'opus', geometrie: 'opus' }
const KLASSEN = Object.keys(MODELL)
// Plan und Skeptiker laufen FEST auf dem grossen Modell (Nutzer 06.12.: nicht vom Modell der gerade offenen Sitzung abhaengig); args.plan_modell ueberschreibt.
const PLAN_MODELL = A.plan_modell || 'opus'
// SPARSTUFE (Nutzer 06.12.2026: "wenn das Guthaben stark am Sinken ist, die Modelle zurueckschrauben"). Das Kontoguthaben kann weder der Workflow noch
// die Hauptsitzung lesen; deshalb zwei Wege: (1) args.sparstufe 0|1|2 von der Hauptsitzung bzw. vom Nutzer ("sparsam", "minimal"),
// (2) ist fuer den Zug ein Token-Ziel gesetzt (budget.total), steigt die Stufe von selbst: Rest < 50 % -> mindestens 1, Rest < 20 % -> 2.
//   0 normal:  Plan opus, Skeptiker opus, ursache/geometrie opus, werkzeug sonnet, mechanisch haiku, Abnahme sonnet, Uebergabe sonnet
//   1 sparsam: Plan opus, Skeptiker sonnet, ursache sonnet, geometrie opus, werkzeug sonnet, mechanisch haiku, Abnahme sonnet, Uebergabe haiku
//   2 minimal: Plan sonnet, Skeptiker sonnet, nur mechanisch (haiku) und werkzeug (sonnet) werden ausgefuehrt; ursache/geometrie WARTEN
//              (ein kleines Modell an Form und Ursache kostet am Ende mehr, als es spart), Abnahme sonnet, Uebergabe haiku
const sparstufe = () => {
  let st = Math.max(0, Math.min(2, A.sparstufe || 0))
  if (budget && budget.total) { const rest = budget.remaining() / budget.total; if (rest < 0.2) st = 2; else if (rest < 0.5) st = Math.max(st, 1) }
  return st
}
const TAFEL = [
  { plan: PLAN_MODELL, skeptiker: PLAN_MODELL, mechanisch: 'haiku', werkzeug: 'sonnet', ursache: 'opus', geometrie: 'opus', abnahme: 'sonnet', uebergabe: 'sonnet' },
  { plan: PLAN_MODELL, skeptiker: 'sonnet', mechanisch: 'haiku', werkzeug: 'sonnet', ursache: 'sonnet', geometrie: 'opus', abnahme: 'sonnet', uebergabe: 'haiku' },
  { plan: 'sonnet', skeptiker: 'sonnet', mechanisch: 'haiku', werkzeug: 'sonnet', ursache: null, geometrie: null, abnahme: 'sonnet', uebergabe: 'haiku' },
]
const modell = rolle => TAFEL[sparstufe()][rolle]
log(`Sparstufe ${sparstufe()} (${['normal', 'sparsam', 'minimal'][sparstufe()]})${budget && budget.total ? `, Token-Ziel ${budget.total}, Rest ${Math.round(budget.remaining())}` : ', kein Token-Ziel gesetzt'}`)

const TOKENREGEL = 'TOKENREGEL (gemessen 14.12.: Bash-Ausgaben sind 90 % der Werkzeugzeichen, Subagenten 76 % der Output-Tokens): ' + 'Quelltext NIE ganz lesen - erst grep -n/rg, dann sed -n <=80 Zeilen oder Read mit offset/limit; Ausgaben immer mit head/tail/cut -c1-200 kuerzen; ' + 'keine ganzen Logs/JSON ausgeben, Auszug per python -I; Bericht kurz (Fehlerliste, Zweig, Pfade, Zahlen), keine Wiederholung des Auftrags; ' + 'Opus nur fuer echte Entscheidungen/Geometrie-Urteile, Routine auf sonnet/haiku. Skill tokens-sparen. ';
const GRUND = TOKENREGEL + `Projekt RC-Park (/home/oem/git/rc-park), Objekt ${OBJ}, Datum ${HEUTE}. Ziel: ${OBJ} druckfertig in Miniatur-Wunderland-Qualitaet aus Fotos; ` +
  'Messgroesse = Flecken-Schwere des Abweichungsfinders ausserhalb des Rauschbands plus Nebeneinander-Bild. ' +
  'Nur MASCHINELLE Quellen verwenden (Register, Kettenlogs, abweichungen.json, git). Die Liste beobachtungen_offen in masstabelle.json und jede verdeckte Abnahmeliste NICHT lesen und nicht zitieren. ' +
  'Zahlen nur, wenn du sie in diesem Lauf selbst gelesen hast; sonst "ANNAHME: ...". Ausgaben kuerzen (cut/head).'
const NUR_LESEN = 'Du arbeitest NUR LESEND: keine Datei im Repo aendern, keinen Job/keine Kette/keinen Schnelltest starten, nichts committen.'
const GRENZEN = 'HARTE GRENZEN: Nichts in /home/oem/git/rc-park aendern oder committen (dort koennen andere Sitzungen arbeiten). Eigener Worktree unter /media/oem/rcdaten/rc-park_wt/<zweig> ' +
  '(git -C /home/oem/git/rc-park worktree add ... -b <zweig> origin/main), dort committen und "git push origin <zweig>"; NICHT nach main mergen. ' +
  'KEIN bauen_abnehmen.sh, bausatz.sh, Generatorlauf, Kurzkette, Kette oder "bash tools/schnelltest.sh" (Bau-Lock /tmp/rcpark_bau_<objekt>.lock; die Messung macht die Abnahme-Stufe nacheinander). ' +
  'Nur Einzeltests mit nice -n 15, kein taskset, GPU nur wenn der Test sie braucht und < 400 MiB. Root-Platte ist knapp: nichts Grosses auf Root, keine Datei > 1 MB ins Repo, nie git add -A. ' +
  'Test zuerst rot, dann generischer Fix (kein Hardcoding, kein Sondertor je Bauteil), dann gruen. Doku des beruehrten Ordners fortschreiben (Gilt/Versucht/Offen).'

const LAGE = { type: 'object', properties: {
  kette_laeuft: { type: 'boolean' }, laufende_jobs: { type: 'array', items: { type: 'string' } },
  haupt_checkout_sauber: { type: 'boolean' }, haupt_checkout_hinweis: { type: 'string' },
  befunde: { type: 'object', properties: { offen: { type: 'number' }, in_arbeit: { type: 'number' }, geduldet: { type: 'number' }, duldung_laeuft_ab: { type: 'array', items: { type: 'string' } } }, required: ['offen', 'in_arbeit', 'geduldet'] },
  befund_zeilen: { type: 'array', items: { type: 'string' } },
  flecken: { type: 'object', properties: { lauf: { type: 'string' }, anzahl: { type: 'number' }, schwere: { type: 'number' }, verlauf: { type: 'array', items: { type: 'string' } },
    top: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, art: { type: 'string' }, seite: { type: 'string' }, z: { type: 'number' }, schwere: { type: 'number' }, n_fotos: { type: 'number' }, ausdehnung_m: { type: 'number' } }, required: ['id', 'art', 'seite', 'schwere'] } },
    schwere_je_seite: { type: 'string' }, rauschband: { type: 'string' } }, required: ['lauf', 'anzahl', 'schwere', 'top'] },
  bauweise: { type: 'string' },
  zweige_offen: { type: 'array', items: { type: 'object', properties: { zweig: { type: 'string' }, commits: { type: 'number' }, letzter: { type: 'string' }, inhalt: { type: 'string' } }, required: ['zweig', 'commits', 'inhalt'] } },
  laufzeit: { type: 'object', properties: {
    letzter_voller_lauf: { type: 'string' }, gesamt_min: { type: 'number' }, vergleich_vorlauf: { type: 'string' },
    top_stufen: { type: 'array', items: { type: 'object', properties: { stufe: { type: 'string' }, minuten: { type: 'number' }, gpu_prozent: { type: 'number' }, cpu_kerne: { type: 'number' }, cache: { type: 'string' } }, required: ['stufe', 'minuten'] } },
    gpu_mittel_prozent: { type: 'number' }, cpu_mittel_kerne: { type: 'number' }, stufen_cache: { type: 'string' }, fliessband_verworfen: { type: 'string' },
    ram_buchung_gegen_bedarf: { type: 'string' }, wartezeiten: { type: 'string' }, leerlauf_zwischen_laeufen: { type: 'string' }, schnelltest_s: { type: 'number' },
  }, required: ['letzter_voller_lauf', 'top_stufen'] },
  letzter_plan: { type: 'string' }, luecken: { type: 'array', items: { type: 'string' } },
}, required: ['kette_laeuft', 'haupt_checkout_sauber', 'befunde', 'befund_zeilen', 'flecken', 'bauweise', 'zweige_offen', 'laufzeit'] }

const PLAN = { type: 'object', properties: {
  diagnose: { type: 'string' }, plan_datei: { type: 'string' },
  schritte: { type: 'array', items: { type: 'object', properties: {
    id: { type: 'string' }, titel: { type: 'string' }, klasse: { type: 'string', enum: KLASSEN }, begruendung_klasse: { type: 'string' },
    quelle: { type: 'string' }, befunde: { type: 'array', items: { type: 'string' } }, flecken: { type: 'array', items: { type: 'string' } },
    hebel_schwere: { type: 'number' }, hebel_minuten: { type: 'number' }, auftrag: { type: 'string' }, skills: { type: 'array', items: { type: 'string' } },
    abnahme: { type: 'string' }, haengt_ab_von: { type: 'array', items: { type: 'string' } }, braucht_nutzer: { type: 'string' }, zweig: { type: 'string' },
  }, required: ['id', 'titel', 'klasse', 'quelle', 'auftrag', 'abnahme', 'zweig'] } },
  nutzer_entscheidungen: { type: 'array', items: { type: 'string' } }, nicht_belegt: { type: 'array', items: { type: 'string' } },
}, required: ['diagnose', 'plan_datei', 'schritte', 'nutzer_entscheidungen', 'nicht_belegt'] }

const SKEP = { type: 'object', properties: {
  haelt: { type: 'boolean' }, einwaende: { type: 'array', items: { type: 'string' } },
  schritte_streichen: { type: 'array', items: { type: 'string' } }, schon_versucht: { type: 'array', items: { type: 'string' } }, reihenfolge: { type: 'array', items: { type: 'string' } },
}, required: ['haelt', 'einwaende', 'schritte_streichen', 'reihenfolge'] }

const BAU = { type: 'object', properties: {
  zweig: { type: 'string' }, commit: { type: 'string' }, worktree: { type: 'string' }, ursache_klasse: { type: 'string' },
  test_rot: { type: 'string' }, test_gruen: { type: 'string' }, geaenderte_dateien: { type: 'array', items: { type: 'string' } },
  skills_geladen: { type: 'array', items: { type: 'string' } }, bauweise_nachher: { type: 'string' }, ungeprueft: { type: 'array', items: { type: 'string' } }, gescheitert: { type: 'string' },
}, required: ['zweig', 'commit', 'ursache_klasse', 'test_gruen', 'ungeprueft'] }

const ABN = { type: 'object', properties: {
  urteil: { type: 'string', enum: ['annehmen', 'nachbessern', 'verwerfen', 'messung_ausstehend'] }, begruendung: { type: 'string' },
  einzeltests: { type: 'string' }, messung: { type: 'string' }, fleck_vorher_nachher: { type: 'string' }, bauweise_nachher: { type: 'string' },
  angesehene_bilder: { type: 'array', items: { type: 'string' } }, maengel: { type: 'array', items: { type: 'string' } },
}, required: ['urteil', 'begruendung', 'einzeltests', 'maengel'] }

phase('Lage')
const lage = await agent(`${GRUND}
${NUR_LESEN}
Miss die LAGE (nicht erinnern, jede Zahl aus einem Befehl):
1. Jobs: systemctl --user list-units 'rcpark-*' --no-legend | grep -vE "wache|leistung|kuehl". kette_laeuft = eine Einheit rcpark-kette-* oder rcpark-kurzkette-* ist aktiv.
2. Haupt-Checkout: git -C /home/oem/git/rc-park status --porcelain | grep -v '^??' | grep -E " tools/|\\.claude/" - gibt es uncommittete Aenderungen unter tools/, ist haupt_checkout_sauber=false; nenne die Dateien und ihr Aenderungsdatum im Hinweis.
3. Register: python3 -I tools/befund_status.py liste | cut -c1-175 -> Anzahl je Status, JEDE Zeile nach befund_zeilen (gekuerzt), Duldungen mit Ablauf <= ${HEUTE} nach duldung_laeuft_ab.
4. Flecken: /media/oem/scan/rc-park_daten/${OBJ}/abweichungen/kette/abweichungen.json (Liste 'befunde' ohne art 'ungeprueft'): Anzahl, Summe schwere, die 22 groessten mit id/art/seite/z/schwere/n_fotos/ausdehnung_m, Schwere je Seite. Verlauf: python3 -I tools/abweichung_bilanz.py zeigen --objekt ${OBJ} | tail -6 | cut -c1-330 (je Lauf eine Zeile nach verlauf; Rauschband und Messgeraet-Wechsel nennen).
5. BAUWEISE: modelle/${OBJ}/audit/bauweise_bilanz.json (x/N, Bezug, ungemessen-Liste) als ein Satz.
6. Zweige: git fetch -q; python3 -I tools/zweige_inventur.py --kurz; je nicht in origin/main gemergtem Zweig der letzten 7 Tage: Commit-Zahl, Datum, Inhalt aus den Commit-Titeln (git log --format=%s main..<zweig> | head -4).
7. Letzter Plan: neueste Datei Doku/projekt/pipeline/plan_befunde_*.md (Pfad), sonst leer.
8. LAUFZEIT (Beschleunigung, Nutzer 06.12.): letzter voller Kettenlauf = juengstes /media/oem/scan/rc-park_daten/job_logs/kette-${OBJ.split('-')[0]}*.log mit mehr als 100 Stufenzeilen ("^\\[HH:MM:SS\\] "). Daraus: Gesamtminuten; python3 -I tools/laufzeit_vergleich.py <vorletzter voller Lauf> <letzter> | head -12 (eine Zusammenfassung nach vergleich_vorlauf); die 12 laengsten Stufen mit Minuten. Je Stufe GPU-Prozent und belegte CPU-Kerne, soweit /media/oem/scan/rc-park_daten/auslastung/<job>.jsonl bzw. python3 -I tools/laufzeit_bericht.py sie liefert (sonst Feld weglassen, nicht raten). Mittel GPU/CPU ueber den Lauf. Stufen-Cache: Zahl der Zeilen "STUFEN-CACHE" mit Treffer gegen "rechnen" und die 3 haeufigsten Gruende. Fliessband: Zeilen "VERWORFEN" mit Grund. Wartezeiten: Zeilen "wartete ... s" und "RAM-Buchung ... warte" summiert. RAM: gebuchte JOB_RAM_MB gegen SPEICHER-SPITZE-Zeile. Leerlauf: Abstand zwischen JOB_ENDE eines Laufs und Start des naechsten bei den letzten 4 Laeufen. Schnelltest: letzte Zeile "SCHNELLTEST: ... s" aus job_logs/schnelltest-*.log.
luecken = alles, was du nicht lesen konntest (Datei fehlt, Befehl scheitert) - nichts raten.`, { phase: 'Lage', label: 'lage messen', model: 'haiku', effort: 'low', schema: LAGE })
if (!lage) return { fehler: 'Lage nicht messbar' }
log(`Lage: ${lage.flecken.anzahl} Flecken, Schwere ${lage.flecken.schwere}, Befunde offen ${lage.befunde.offen} / in Arbeit ${lage.befunde.in_arbeit}, ${lage.zweige_offen.length} Zweige offen, Kette laeuft: ${lage.kette_laeuft}, Haupt-Checkout sauber: ${lage.haupt_checkout_sauber}`)
if (lage.luecken && lage.luecken.length) log(`NICHT GEMESSEN: ${lage.luecken.join('; ')}`)

phase('Plan')
const plan = await agent(`${GRUND}
Du schreibst den PLAN ueber ALLE bekannten Befunde fort. Gemessene Lage (JSON): ${JSON.stringify(lage)}
Lies zuerst den letzten Plan (${lage.letzter_plan || 'keiner'}) und modelle/PLAN_HANDMODELL_IN_KETTE.md (nur Checkliste), dann je Kandidat python3 -I tools/wissen_suchen.py "<begriff>" (Kopf genuegt) und modelle/NICHTS_GEBRACHT.md gezielt per grep - Gescheitertes nur mit neuer Ursache wieder aufnehmen.
Einwaende des letzten Skeptikers (jeden beruecksichtigen oder mit Beleg zurueckweisen; args.einwaende): ${JSON.stringify(A.einwaende || [])}
Regeln fuer den Plan:
- Fleck-Zuordnung nie aus Lage und Hoehe raten: fuer die 8 groessten Flecken das Detailbild ansehen (/media/oem/scan/rc-park_daten/${OBJ}/abweichungen/kette/bilder/b<id dreistellig>.jpg) und im Plan nennen, was der Fleck zeigt (Modellfehler, Fremdgebaeude, Malerei/Farbkante, Mischfleck).
- Zuerst, was nicht stimmt (Stillstand, Zweigstau, Abbrueche), dann die Diagnose: WO geht Arbeit verloren (Finden, Fleck -> Bauauftrag, Bau, Messung, Merge)?
- Schritte nach Wirkung auf die Flecken-Schwere ordnen; grosse Sammelflecken zu Paketen buendeln (gleiche Ursache/gleiches Bauteil). Jeder Befund und jeder der 22 groessten Flecken steht in genau einem Schritt oder unter "bewusst spaeter" mit Grund.
- Je Schritt: klasse = mechanisch (Zweige zusammenfuehren, Kopfzeilen, Register, Doku: kleines Modell) | werkzeug (Test/Skript/Schnelltest/Laufzeit ohne Geometrie) | ursache (Ursachensuche in Finder/Kette) | geometrie (Form aus Fotokanten, Bauteil). Im Zweifel die guenstigere Klasse nur, wenn die Aufgabe keine Bildbeurteilung und keine Ursachensuche braucht.
- quelle = maschinelle Quelle des Schritts (Befund-IDs, Fleck-IDs, Logzeile). auftrag = fertiger Agentenauftrag (Ziel, Dateien, was schon ausgeschlossen ist, Skill beim Namen). abnahme = messbar: Fleck <id> in der gepaarten Messung (gleiche Kameras, abweichungsfinder.py --kameras_wie) verschwunden oder klar kleiner, bzw. Test rot->gruen bei Werkzeugschritten. zweig = neuer Zweigname.
- BESCHLEUNIGUNG ist Pflichtteil (eigener Abschnitt "Beschleunigung" im Plan): aus lage.laufzeit die Zeitfresser nach verlorenen Minuten je Zyklus ordnen - Stufen mit GPU unter 5 %, Stufen mit wenigen belegten Kernen (serielle Schleife), Cache-Fehlschlaege nach Grund, verworfene Fliessband-Rechnungen, Wartezeiten durch RAM-/GPU-Buchung, Leerlauf zwischen Laeufen, doppelte Arbeit (gleiche Eingabe mehrfach gelesen/gerechnet), Stufen, deren Ergebnis keine Folgestufe und kein Tor liest (grep nach dem Ausgabenamen in tools/), Schnelltest-Dauer. Je Hebel ein Schritt der Klasse werkzeug mit hebel_minuten = heute GEMESSENE Minuten je Lauf, die er hoechstens spart (keine Prognose), Abnahme = Stufenzeit vorher/nachher bei identischer Ausgabe (laufzeit_vergleich.py, Bitgleich-Beleg). Vorher Doku/projekt/betrieb/laufzeit-gpu.md und wissen_suchen "laufzeit <stufe>" lesen: schon Portiertes oder mit Messung als nicht lohnend Belegtes nicht erneut planen. Pruefstufen und Tore werden nie gestrichen, nur verschoben (Fliessband) oder beschleunigt.
- hebel_schwere = heutige Schwere der betroffenen Flecken (keine Prognose). braucht_nutzer = was nur der Nutzer liefern kann (Fotos, Entscheidung), sonst leer.
- Schritte, die einander die Dateien streitig machen, ueber haengt_ab_von ordnen. OBERSTE REGEL: Gestalt nur aus Fotokanten; Wolke/LoD2/DOM1 nur Veto/Hoehe/Gegenprobe.
Schreibe den Plan als Markdown nach ${AUS}/plan_befunde_${HEUTE}.md (mkdir -p; NICHT ins Repo - die Hauptsitzung uebernimmt ihn nach Doku/projekt/pipeline/). Aufbau wie der letzte Plan: Lage, Diagnose, Phasen/Schritte, Was nur der Nutzer kann, Offen/nicht belegt. Keine breiten Tabellen.`,
  { phase: 'Plan', label: `plan fortschreiben (${modell('plan')})`, model: modell('plan'), schema: PLAN })
if (!plan) return { lage, fehler: 'Plan nicht entstanden' }
log(`Plan: ${plan.schritte.length} Schritte -> ${plan.plan_datei}`)

phase('Skeptiker')
const skep = await agent(`${GRUND}
${NUR_LESEN}
Du bist SKEPTIKER des Plans ${plan.plan_datei}. Lage: ${JSON.stringify({ flecken: lage.flecken, befunde: lage.befunde, bauweise: lage.bauweise, kette_laeuft: lage.kette_laeuft, laufzeit: lage.laufzeit })}
Schritte: ${JSON.stringify(plan.schritte.map(s => ({ id: s.id, titel: s.titel, klasse: s.klasse, quelle: s.quelle, hebel_schwere: s.hebel_schwere, hebel_minuten: s.hebel_minuten, abnahme: s.abnahme, haengt_ab_von: s.haengt_ab_von })))}
Versuche den Plan zu WIDERLEGEN: (1) Ist ein Schritt schon gescheitert? python3 -I tools/wissen_suchen.py je Schritt, modelle/NICHTS_GEBRACHT.md, Versucht-Zeilen in Doku/projekt. (2) Stimmt die Zuordnung Fleck -> Paket? Sieh dir fuer die 3 groessten Flecken das Detailbild an (/media/oem/scan/rc-park_daten/${OBJ}/abweichungen/kette/bilder/). (3) Ist die Abnahme je Schritt wirklich messbar und ausserhalb des Rauschbands erkennbar? (4) Ist eine Klasse zu guenstig gewaehlt (braucht Bildurteil/Ursachensuche) oder zu teuer? (5) Fehlt ein Befund oder grosser Fleck im Plan? (6) Beschleunigung: sind die hebel_minuten gemessen (Logzeile nennen) oder geschaetzt, ist ein Hebel schon umgesetzt oder widerlegt (Doku/projekt/betrieb/laufzeit-gpu.md), fehlt ein groesserer Zeitfresser aus lage.laufzeit?
reihenfolge = deine empfohlene Reihenfolge der Schritt-IDs; schritte_streichen = IDs mit Grund im Einwand. Im Zweifel haelt=false.`,
  { phase: 'Skeptiker', label: `plan pruefen (${modell('skeptiker')})`, model: modell('skeptiker'), schema: SKEP })
if (skep && !skep.haelt) log(`SKEPTIKER: Plan haelt nicht - ${skep.einwaende.slice(0, 3).join(' | ')}`)

const streichen = new Set((skep && skep.schritte_streichen) || [])
const rang = (skep && skep.reihenfolge && skep.reihenfolge.length) ? skep.reihenfolge : plan.schritte.map(s => s.id)
const nachRang = plan.schritte.slice().sort((a, b) => (rang.indexOf(a.id) < 0 ? 999 : rang.indexOf(a.id)) - (rang.indexOf(b.id) < 0 ? 999 : rang.indexOf(b.id)))
const frei = nachRang.filter(s => modell(s.klasse) && !streichen.has(s.id) && !(s.braucht_nutzer && s.braucht_nutzer.trim()) && !((s.haengt_ab_von || []).length))
const wartet = nachRang.filter(s => !frei.includes(s))
const basis = { lage, plan_datei: plan.plan_datei, diagnose: plan.diagnose, schritte: nachRang, skeptiker: skep, nutzer_entscheidungen: plan.nutzer_entscheidungen, nicht_belegt: plan.nicht_belegt,
  wartet: wartet.map(s => ({ id: s.id, grund: !modell(s.klasse) ? `Sparstufe ${sparstufe()}: Klasse ${s.klasse} wartet` : streichen.has(s.id) ? 'vom Skeptiker gestrichen' : (s.braucht_nutzer || `haengt ab von ${(s.haengt_ab_von || []).join(', ')}`) })) }

// UEBERGABE (Nutzer 06.12.2026: "regelmaessig Uebergabe machen, um den Kontext klein zu halten"): jeder Lauf endet mit einem Uebergabe-Entwurf nach
// Skill uebergabe (Abschnitte A.2) und gibt der Hauptsitzung nur eine Kurzfassung zurueck. Der Entwurf liegt im Ausgabeordner; die Hauptsitzung prueft ihn,
// legt ihn nach .claude/UEBERGABE.md, committet und pusht. /clear kann nur der Nutzer ausloesen.
const UEB = { type: 'object', properties: { datei: { type: 'string' }, zeilen: { type: 'number' }, kurz: { type: 'array', items: { type: 'string' } }, ungeprueft: { type: 'array', items: { type: 'string' } } }, required: ['datei', 'kurz'] }
const kurzS = t => (t || '').slice(0, 240)
async function abschluss(ergebnisse, hinweis) {
  phase('Uebergabe')
  const stoff = { lage: { kette_laeuft: lage.kette_laeuft, laufende_jobs: lage.laufende_jobs, haupt_checkout_sauber: lage.haupt_checkout_sauber, haupt_checkout_hinweis: lage.haupt_checkout_hinweis,
      befunde: lage.befunde, flecken: { lauf: lage.flecken.lauf, anzahl: lage.flecken.anzahl, schwere: lage.flecken.schwere, verlauf: lage.flecken.verlauf }, bauweise: lage.bauweise,
      zweige_offen: lage.zweige_offen, laufzeit: lage.laufzeit, luecken: lage.luecken },
    plan_datei: plan.plan_datei, diagnose: plan.diagnose, schritte: nachRang.map(s => ({ id: s.id, titel: s.titel, klasse: s.klasse, hebel_schwere: s.hebel_schwere, hebel_minuten: s.hebel_minuten, haengt_ab_von: s.haengt_ab_von, braucht_nutzer: s.braucht_nutzer, zweig: s.zweig })),
    skeptiker: skep, nutzer_entscheidungen: plan.nutzer_entscheidungen, nicht_belegt: plan.nicht_belegt, wartet: basis.wartet, ergebnisse: ergebnisse || [], hinweis,
    auftrag_zitate: A.auftrag || [], notizen_hauptsitzung: A.notizen || [] }
  const u = await agent(`${GRUND}
Schreibe den UEBERGABE-ENTWURF dieser Runde nach ${AUS}/UEBERGABE_${HEUTE}.md (mkdir -p; NICHT ins Repo). Lies zuerst /home/oem/.claude/skills/uebergabe/SKILL.md (Abschnitt A.2: genau diese Abschnitte, hoechstens 120 Zeilen, eine Zeile je Punkt), /home/oem/git/rc-park/.claude/uebergabe.md (Projektbesonderheiten) und die bisherige /home/oem/git/rc-park/.claude/UEBERGABE.md (nur als Formvorlage und fuer Punkte, die weiter gelten).
Stoff dieser Runde (JSON): ${JSON.stringify(stoff)}
Regeln: "Auftrag" nur aus auftrag_zitate (woertlich) und dem Ziel; ist die Liste leer, den Abschnitt aus der bisherigen Uebergabe uebernehmen und als "(aus Vorfassung)" kennzeichnen. "Erledigt und geprueft" nur mit Beleg (Commit, Test, Datei); alles andere ausdruecklich "(ungeprueft)". "Laeuft gerade" selbst nachmessen: systemctl --user list-units 'rcpark-*' --no-legend | grep -vE "wache|leistung|kuehl", je Job Log und Pruefbefehl. "Naechste Schritte" = die freien Planschritte in Reihenfolge des Skeptikers, der erste sofort ausfuehrbar mit Befehl. "Entscheidungen des Nutzers" offen = nutzer_entscheidungen. "Offene Zweige" mit Zweck aus zweige_offen. Nichts Privates, keine Nutzerbeobachtungen aus verdeckten Listen. Fehlerliste vor Lob, keine breiten Tabellen.
kurz = hoechstens 6 Zeilen fuer die Hauptsitzung (Stand, was laeuft, erster naechster Schritt, was der Nutzer entscheiden muss). ungeprueft = was du nicht nachmessen konntest.`,
    { phase: 'Uebergabe', label: 'uebergabe-entwurf', model: modell('uebergabe'), effort: 'low', schema: UEB })
  if (u) log(`Uebergabe-Entwurf: ${u.datei}`)
  // Kurzes Ergebnis fuer die Hauptsitzung (alles Weitere steht in den Dateien und im journal.jsonl).
  return { plan_datei: plan.plan_datei, uebergabe_datei: u && u.datei, uebergabe_kurz: u && u.kurz, hinweis, sparstufe: sparstufe(),
    lage_kurz: `Flecken ${lage.flecken.anzahl}, Schwere ${lage.flecken.schwere}; Befunde offen ${lage.befunde.offen} / in Arbeit ${lage.befunde.in_arbeit} / geduldet ${lage.befunde.geduldet}; ${lage.zweige_offen.length} Zweige offen; Kette laeuft ${lage.kette_laeuft}; Haupt-Checkout sauber ${lage.haupt_checkout_sauber}; ${kurzS(lage.bauweise)}`,
    laufzeit_kurz: lage.laufzeit && { lauf: lage.laufzeit.letzter_voller_lauf, gesamt_min: lage.laufzeit.gesamt_min, gpu_mittel_prozent: lage.laufzeit.gpu_mittel_prozent, cpu_mittel_kerne: lage.laufzeit.cpu_mittel_kerne, stufen_cache: kurzS(lage.laufzeit.stufen_cache), top: (lage.laufzeit.top_stufen || []).slice(0, 6) },
    diagnose: (plan.diagnose || '').slice(0, 700),
    schritte: nachRang.map(s => ({ id: s.id, klasse: s.klasse, titel: s.titel.slice(0, 90), hebel_schwere: s.hebel_schwere, hebel_minuten: s.hebel_minuten, nach: s.haengt_ab_von, nutzer: kurzS(s.braucht_nutzer).slice(0, 80) })),
    skeptiker: skep && { haelt: skep.haelt, einwaende: skep.einwaende.map(kurzS), schritte_streichen: skep.schritte_streichen, reihenfolge: skep.reihenfolge },
    wartet: basis.wartet, nutzer_entscheidungen: (plan.nutzer_entscheidungen || []).map(kurzS), nicht_belegt: (plan.nicht_belegt || []).map(kurzS),
    ergebnisse: (ergebnisse || []).map(e => ({ id: e.id, titel: e.titel, modell: e.modell, zweig: e.bau && e.bau.zweig, commit: e.bau && e.bau.commit, gescheitert: e.bau && e.bau.gescheitert, urteil: e.abnahme && e.abnahme.urteil, begruendung: e.abnahme && kurzS(e.abnahme.begruendung), maengel: e.abnahme && (e.abnahme.maengel || []).map(kurzS) })) }
}

if (MODUS !== 'abarbeiten') { log('Modus "plan": keine Schritte ausgefuehrt (modus: "abarbeiten" fuehrt aus)'); return await abschluss(null, 'Modus plan: nichts ausgefuehrt') }
if (skep && !skep.haelt) { log('Plan haelt der Pruefung nicht stand - nichts ausgefuehrt, Hauptsitzung entscheidet'); return await abschluss(null, 'Plan haelt der Pruefung nicht stand: nichts ausgefuehrt') }

const dran = frei.slice(0, MAX)
if (frei.length > MAX) log(`NICHT AUSGEFUEHRT in diesem Durchlauf (max_schritte ${MAX}): ${frei.slice(MAX).map(s => s.id).join(', ')}`)
if (!dran.length) { log('Kein freier Schritt (alle warten auf Nutzer oder Vorgaenger)'); return await abschluss(null, 'kein freier Schritt') }

// Hoechstens 2 Agenten gleichzeitig (Projektregel: max 2 Agenten + 1 Kette): paarweise, Barriere je Paar.
phase('Abarbeiten')
const gebaut = []
for (let i = 0; i < dran.length; i += 2) {
  const paar = dran.slice(i, i + 2)
  const r = await parallel(paar.map(s => () => agent(`${GRUND}
Auftrag ${s.id}: ${s.titel}
Quelle: ${s.quelle}
BAUWEISE vorher: ${s.klasse === 'geometrie' ? lage.bauweise : 'n/a (Werkzeug)'}
${s.auftrag}
Befunde: ${(s.befunde || []).join(', ') || '-'}; Flecken: ${(s.flecken || []).join(', ') || '-'}. Zweig: ${s.zweig}.
Skills laden und im Ergebnis nennen: ${(s.skills || ['tools-pruefen']).join(', ')}.
${GRENZEN}
Abnahme, an der du gemessen wirst: ${s.abnahme}. Die gepaarte Messung macht die Abnahme-Stufe; du lieferst Zweig, Commit, Test rot->gruen und was ungeprueft ist. Scheitert der Ansatz: gescheitert = Ursache in einem Satz, nichts schoenreden.`,
    { phase: 'Abarbeiten', label: `${s.id} (${modell(s.klasse)})`, model: modell(s.klasse), schema: BAU }).then(b => ({ schritt: s, bau: b, modell: modell(s.klasse) }))))
  gebaut.push(...r.filter(Boolean))
}

// Abnahme nacheinander: Messungen bauen dasselbe Objekt (Bau-Lock), nie zwei zugleich.
phase('Abnahme')
const ergebnisse = []
for (const g of gebaut) {
  if (!g.bau || g.bau.gescheitert) { ergebnisse.push({ id: g.schritt.id, titel: g.schritt.titel, bau: g.bau, abnahme: null }); continue }
  const a = await agent(`${GRUND}
Du bist unabhaengiger ABNEHMER (Skill 3d-agent-abnahme laden) fuer Schritt ${g.schritt.id} "${g.schritt.titel}". Bericht des Bau-Agenten (nicht glauben, pruefen): ${JSON.stringify(g.bau)}
1. Diff lesen: git -C /home/oem/git/rc-park fetch -q; git diff main...origin/${g.bau.zweig} --stat, dann die geaenderten Stellen. Sonderregel je Bauteil, Hardcoding, gelockerte Schwelle ohne Quelle, Gestalt aus Wolke/LoD2 = Mangel.
2. Einzeltests im Worktree ${g.bau.worktree || '/media/oem/rcdaten/rc-park_wt/' + g.bau.zweig} mit nice -n 15 selbst laufen lassen; python3 -I tools/wissensbaum_luecken.py = 0.
3. Messung NUR, wenn KEINE Kette/Kurzkette/kein Schnelltest laeuft (systemctl --user list-units 'rcpark-*' selbst pruefen) UND flock -n /tmp/rcpark_bau_${OBJ}.lock true gelingt: Kurzkette auf dem Zweig (JOB_RAM_MB=6000 JOB_GPU_MB=2500 bash tools/job_start.sh kurzkette-${g.schritt.id} <log> python3 -I tools/kurzkette.py lauf --repo <worktree>, auf JOB_ENDE warten), BAUWEISE vorher/nachher; bei Geometrie-Schritten danach gepaarte Finder-Messung mit gleichen Kameras (tools/abweichungsfinder.py --kameras_wie <abweichungen.json des Bezugs>) und Vergleich der Flecken ${(g.schritt.flecken || []).join(', ') || '(keine genannt)'}; Detailbild neben dem Bestand ansehen und auflisten. Sonst urteil = messung_ausstehend.
Abnahmekriterium: ${g.schritt.abnahme}. annehmen nur, wenn das Kriterium GEMESSEN erfuellt ist und nichts sichtbar schlechter wurde. Nichts mergen.`,
    { phase: 'Abnahme', label: `abnahme ${g.schritt.id}`, model: modell('abnahme'), schema: ABN })
  ergebnisse.push({ id: g.schritt.id, titel: g.schritt.titel, klasse: g.schritt.klasse, modell: g.modell, bau: g.bau, abnahme: a })
  if (a) log(`${g.schritt.id}: ${a.urteil} - ${a.begruendung.slice(0, 140)}`)
}
return await abschluss(ergebnisse, `${ergebnisse.length} Schritte ausgefuehrt`)
