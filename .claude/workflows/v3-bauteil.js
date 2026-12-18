export const meta = {
  name: 'v3-bauteil',
  description: 'V3-Methode je Bauteil: V3-Bauweise lesen, Fotos lokal (kostenlos) vorsortieren, Bau im Worktree, gepaarte Messung als Job, ein Skeptiker',
  whenToUse: 'Bauteil nach dem Muster von schwab_v3 bauen (Wandebene -> Masse auf der Ebene -> Baukasten). args = {objekt, daten, bauteile:[{name, planschritt, quelle, bauweise_vorher, hinweis}]} (hoechstens 2 laufen gleichzeitig)',
  phases: [{ title: 'Vorab' }, { title: 'Lesen' }, { title: 'Fotos' }, { title: 'Bauen' }, { title: 'Messen' }, { title: 'Pruefen' }],
}
// KOSTEN (Nutzer 11.12.2026): kostenlos/lokal wo es geht. Werkzeuge (foto_stoermaske, restkarte_vergleich, df) rechnen ohne Modell; Ollama
// (tools/lokal_llm.sh + lokal_beschreibe.py, Qwen2.5-VL-7B) nur Fotos beschreiben, nur bei freier GPU; Claude nur fuer Punktwahl/Bau (opus) und Urteil.
const TOKENREGEL = 'TOKENREGEL (gemessen 14.12.: Bash-Ausgaben sind 90 % der Werkzeugzeichen, Subagenten 76 % der Output-Tokens): ' + 'Quelltext NIE ganz lesen - erst grep -n/rg, dann sed -n <=80 Zeilen oder Read mit offset/limit; Ausgaben immer mit head/tail/cut -c1-200 kuerzen; ' + 'keine ganzen Logs/JSON ausgeben, Auszug per python -I; Bericht kurz (Fehlerliste, Zweig, Pfade, Zahlen), keine Wiederholung des Auftrags; ' + 'Opus nur fuer echte Entscheidungen/Geometrie-Urteile, Routine auf sonnet/haiku. Skill tokens-sparen. ';
const OBJ = (p, r) => ({ type: 'object', properties: p, required: r })
const VORAB = OBJ({ ok: { type: 'boolean' }, root_frei_gb: { type: 'number' }, gpu_frei_mib: { type: 'number' }, grund: { type: 'string' } }, ['ok', 'grund'])
const LESEN = OBJ({ bauweise: { type: 'string' }, v3_zeilen: { type: 'string' }, annahmen_v3: { type: 'array', items: { type: 'string' } }, nicht_uebernehmen: { type: 'array', items: { type: 'string' } } }, ['bauweise', 'v3_zeilen'])
const FOTOS = OBJ({ kandidaten: { type: 'array', items: { type: 'string' } }, lokal_benutzt: { type: 'boolean' }, beschreibung_json: { type: 'string' }, hinweis: { type: 'string' } }, ['kandidaten', 'lokal_benutzt'])
const BAU = OBJ({ zweig: { type: 'string' }, commit: { type: 'string' }, worktree: { type: 'string' }, rezept_1_bis_4: { type: 'string' }, tor_gruen: { type: 'boolean' }, alt_stl: { type: 'string' }, neu_stl: { type: 'string' }, fehlerliste: { type: 'array', items: { type: 'string' } } }, ['zweig', 'tor_gruen', 'fehlerliste'])
const MESS = OBJ({ urteil: { type: 'string', enum: ['besser', 'gleich', 'schlechter', 'unvergleichbar'] }, restwert_je_foto_m: { type: 'number' }, band_m: { type: 'number' }, fotos_schlechter: { type: 'number' }, fotos_besser: { type: 'number' }, rueckschritt_flecken: { type: 'number' }, bild: { type: 'string' }, ergebnisdatei: { type: 'string' }, bemerkung: { type: 'string' } }, ['urteil', 'bemerkung'])
const URT = OBJ({ urteil: { type: 'string', enum: ['besser', 'gleich', 'schlechter'] }, gruende: { type: 'array', items: { type: 'string' } } }, ['urteil', 'gruende'])

const { objekt, bauteile, daten } = args || {}
if (!objekt || !daten || !Array.isArray(bauteile) || !bauteile.length) { log('args braucht {objekt, daten (Kurzkette/daten fuer den Finder), bauteile:[{name, planschritt, quelle, bauweise_vorher}]}'); return null }

async function eins(b) {
  const kopf = `${TOKENREGEL}\nQuelle: ${b.quelle || 'maschinell (Abweichungsfinder-Fleck)'}\nBAUWEISE vorher: ${b.bauweise_vorher || 'n/a'}\nPlanschritt: ${b.planschritt || 'P-?'}`
  // 1) Vorab: Platz + GPU (Lehre 11.12.: Root < 3 GB blockiert den Messjob erst nach dem Bau)
  const v = await agent(`Fuehre GENAU diesen einen Befehl aus und gib seine JSON-Zeile unveraendert zurueck, sonst nichts: python3 -I /home/oem/git/rc-park/tools/vorab_check.py`, { label: `vorab:${b.name}`, phase: 'Vorab', model: 'haiku', effort: 'low', schema: VORAB })
  if (!v || !v.ok) { log(`${b.name}: Vorab nicht ok (${v ? v.grund : 'kein Ergebnis'}) - uebersprungen`); return { bauteil: b.name, gestoppt: 'vorab', grund: v ? v.grund : null } }
  // 2) V3-Bauweise lesen (Lehre 11.12.: vor jedem V3-Auftrag den V3-Generator lesen)
  const l = await agent(`${kopf}\nLies in /home/oem/git/rc-park NUR die Stellen zu "${b.name}" in modelle/schwab_v3_gen.py (grep -n) und modelle/schwab_v3/MASSNACHWEIS.md. Berichte: wie V3 das Bauteil baut (Wandebene? foto_mass auf der Wandebene? welcher Baukasten in tools/bauteile.py?), welche Zeilen, welche Annahmen V3 selbst trifft, was NICHT uebernommen werden darf (V3-Rumpf aus LoD2 x 0,933, Relief aus OpenMVS-Wolke = verboten durch modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md). Nur lesen.`, { label: `lesen:${b.name}`, phase: 'Lesen', model: 'sonnet', effort: 'low', schema: LESEN })
  if (!l) return { bauteil: b.name, gestoppt: 'lesen' }
  // 3) Fotos: erst Werkzeuge (kostenlos), dann lokales Modell nur beschreibend, nur bei freier GPU
  const f = await agent(`${kopf}\nZiel: Kandidatenfotos fuer "${b.name}" (objekt ${objekt}) vorsortieren. (1) Mit den vorhandenen Werkzeugen (tools/foto_stoermaske.py, Schaerfe/Verdeckung, messprotokoll/K-*.json, Zonen im Wandbild) 8-15 Kandidatenfotos verschiedener Standpunkte waehlen - ohne Modell. (2) Nur wenn bash tools/lokal_llm.sh status "VRAM frei" >= 6500 MiB zeigt UND kein Job GPU gebucht hat: bash /media/oem/rcdaten/rc-park_wt/doku-1211/tools/lokal_llm.sh start (oder tools/lokal_llm.sh im Repo, falls gemergt), dann tools/py tools/lokal_beschreibe.py --bauteil "${b.name}" --aus /media/oem/rcdaten/tmp/lokal_${b.name.replace(/\W+/g, '_')}.json <Fotos>, danach IMMER lokal_llm.sh stop. Verweigert start (GPU belegt): lokal_benutzt=false, ohne Fehler weiter. Das lokale Modell beschreibt nur und ist NUR fuer das Feld sichtbar (ja/nein) verlaesslich (Test 11.12.: Kontrollfoto ohne Uhr korrekt 'nein'); seine Felder ausrichtung/verdeckt/scharf IGNORIEREN (es nannte eine von unten schraeg gesehene Uhr 'frontal' und uebersah Oberleitungen davor) - Ausrichtung/Verdeckung/Schaerfe nur aus den Werkzeugen (Ellipsenverhaeltnis, foto_stoermaske, Schaerfemass) oder eigener Sicht. Es misst nie. Fotos mit stark verdeckt/unscharf aus der Liste nehmen. Hinweis: ${b.hinweis || '-'}`, { label: `fotos:${b.name}`, phase: 'Fotos', model: 'haiku', effort: 'low', schema: FOTOS })
  if (!f) return { bauteil: b.name, gestoppt: 'fotos' }
  // 4) Bau (opus): V3-Muster + Wandbild/Sweep, Worktree
  const bauPrompt = (extra) => `${kopf}${extra || ''}
Projekt /home/oem/git/rc-park, objekt ${objekt}. Lies CLAUDE.md, Skill v3-rezept + bauteil-runde (Bericht: "Skill geladen: <name>"), modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md, Doku/projekt/pipeline/analyse_nacht_1210_1211.md.
BAUWEISE V3 fuer "${b.name}" (von einem Leser ermittelt, selbst gegenpruefen): ${l.bauweise}\nV3-Zeilen: ${l.v3_zeilen}\nV3-Annahmen: ${(l.annahmen_v3 || []).join('; ')}\nNicht uebernehmen: ${(l.nicht_uebernehmen || []).join('; ')}
Kandidatenfotos (Vorschlag aus Werkzeugen + lokalem Modell, du siehst die Bilder SELBST und entscheidest): ${(f.kandidaten || []).join(', ')}${f.beschreibung_json ? '\nLokale Beschreibung: ' + f.beschreibung_json : ''}
VORGEHEN (Nutzer 11.12. "V3-Methode auf alles"): (1) Wandebene der Seite zuerst (METHODE_EBENEN_BAUPLAN.md, tools/wandlage_fotokanten.py, audit/wandebenen_abgleich.json falls vorhanden), (2) Masse auf der Wandebene aus Wandbild (tools/fassade_fein.py, viele Fotos) + Tiefe per Kanten-Sweep + foto_mass --tri in >= 3 Fotos, (3) vorhandenen Baukasten in tools/bauteile.py nutzen, generisch erweitern, Vektor, druckbar (>= 0,8 mm), (4) zeitabhaengige Teile (Zeiger/Sonne/Mond) im Tor maskieren. Punktwolke/Laser/DOM1 nur Veto. V3-Zahlen nie in den Code. Test zuerst rot, tools/schnelltest.sh, Konstanten in tools/schwellen_register.json.
BETRIEB: eigener Worktree/Zweig, auf origin pushen, NICHT mergen, KEINE fremden Worktrees/Verzeichnisse veraendern (eck-1210 nur lesen). Brunnen/Fuesse verboten. Root-Platz knapp: Ausgaben nach /media/oem/rcdaten/tmp. alt.stl + neu.stl aus denselben Daten bauen und den Pfad nennen; gepaarte Messung macht der naechste Schritt, nicht du. Kurz berichten, Fehlerliste vor Lob.`
  // TREPPENSTUFE (Nutzer 13.12.2026): erst guenstig (sonnet, begrenzt), nur bei klarem Scheitern EINMAL das starke Modell (opus) mit der Fehlerliste, danach Schluss
  // (kein dritter Versuch: Entscheidung/Fotoauftrag statt Endlosschleife). Stufe 0 (kostenlos) = Werkzeuge + lokales Ollama-Modell oben bei den Fotos.
  const STUFEN = [{ model: 'sonnet', hinweis: '\nSTUFE 1 (guenstig): hoechstens 60 Werkzeugaufrufe. Scheitert der Bau/das Tor klar, nenne die Ursache in fehlerliste und HOERE AUF (kein Dauerversuch).' }, { model: 'opus', hinweis: null }]
  let bau = null, vorher = null
  for (let i = 0; i < STUFEN.length; i++) {
    const st = STUFEN[i]
    const extra = i === 0 ? st.hinweis : `\nSTUFE 2 (stark, letzter Versuch): Die guenstige Stufe scheiterte so: ${JSON.stringify(vorher && vorher.fehlerliste)}. Zweig ${vorher && vorher.zweig} nur lesen/wiederverwenden. Loese gezielt diese Ursache. Hoechstens 120 Werkzeugaufrufe; scheitert es wieder, nenne die Ursache + welche Messung/welches Foto fehlt (Fotoauftrag) und beende.`
    bau = await agent(bauPrompt(extra), { label: `bau${i + 1}:${b.name}`, phase: 'Bauen', isolation: 'worktree', model: st.model, schema: BAU })
    if (bau && bau.tor_gruen && !(bau.fehlerliste || []).length) break
    log(`${b.name}: Stufe ${i + 1} (${st.model}) ${bau ? 'Tor/Fehler offen' : 'ohne Ergebnis'}${i + 1 < STUFEN.length ? ' - hochgestuft' : ' - Schluss'}`)
    if (bau) vorher = bau
  }
  if (!bau) return { bauteil: b.name, gestoppt: 'bau', stufen: STUFEN.length }
  if (!bau.tor_gruen) return { bauteil: b.name, bau, gestoppt: 'bau-tor-rot-nach-treppenstufe', fehlerliste: bau.fehlerliste }
  // 5) Messen (sonnet fuehrt nur aus): gepaarter Finder als Job, Ergebnis aus finder_<tag>/<name>/abweichungen.json (NICHT abweichungen_liste.json)
  const m = await agent(`Fuehre die gepaarte Messung mit EINEM Skript aus (kein eigener Finder-Aufbau): ZUERST python3 -I tools/bestand_codestand.py (falls vorhanden; rot = Bestand aus fremder Code-Linie -> melden, nicht messen). DANACH zusaetzlich python3 -I tools/rest_gepaart.py <alt>/liste/abweichungen.json <neu>/liste/abweichungen.json --k_dir modelle/<objekt>/messprotokoll und die vier Zeilen (Kante fehlt / zuviel / Umriss / Summe) wortgetreu melden; Relief/Details gelten nur als belegt, wenn 'fehlt' besser UND 'zuviel' nicht schlechter (Scheinrelief senkt 'fehlt', Glaetten senkt 'zuviel', Lehre 18.12.); Vormessung einer Stelle: tools/zonen_fotosatz.py (Wandnormale aus dem Wandrahmen, nie raten). Hauptbefehl: tools/gepaart_messen.sh ${bau.alt_stl || '?'} ${bau.neu_stl || '?'} ${b.name.replace(/\W+/g, '_')} /media/oem/rcdaten/tmp/gepaart_${b.name.replace(/\W+/g, '_')} ${daten} ${objekt} - im Code-Worktree ${bau.worktree || '?'} (Pfad dort), als EIGENER Bash-Aufruf mit run_in_background=true (Warter-Waechter), danach nur das Ergebnis lesen: /media/oem/rcdaten/tmp/gepaart_<name>/gepaart_<name>.json. Rechne nichts selbst, erfinde nichts; Skript-Fehler (rc 2/4, Platztor) wortgetreu melden. Bild Foto | V3 | alt | neu mit roten Modellkanten benennen (Pfad aus dem Bau-Bericht) und mit python3 -I tools/bild_klein.py --aus /media/oem/rcdaten/tmp/gepaart_<name>/klein <Bild> auf 1600 px verkleinern; Pfad des kleinen Bildes als bild zurueckgeben.`, { label: `messen:${b.name}`, phase: 'Messen', model: 'haiku', effort: 'low', schema: MESS })
  if (!m) return { bauteil: b.name, bau, gestoppt: 'messen' }
  if (m.urteil === 'schlechter' || m.urteil === 'unvergleichbar') { log(`${b.name}: gepaart ${m.urteil} - kein Skeptiker noetig, nicht mergen`); return { bauteil: b.name, bau, messung: m, urteil: m.urteil } }
  // 6) EIN Skeptiker (Kosten), nur wenn gepaart nicht schlechter
  const u = await agent(`Du bist Skeptiker. Pruefe, ob "${b.name}" im Zweig ${bau.zweig} WIRKLICH nicht schlechter ist. Zahlen: ${JSON.stringify(m)}. Sieh dir das Bild ${m.bild || '(Pfad fehlt)'} (Foto | V3 | alt | neu, rote Modellkanten) SELBST an und lies die echte Finder-Datei ${m.ergebnisdatei || ''} nach (drei Zahlen an der Rohdatei nachrechnen). Suche aktiv nach Rueckschritten (Uhrzeit-Teile, Stufen, schwebende Teile). Urteil besser/gleich/schlechter + Gruende.`, { label: `skeptiker:${b.name}`, phase: 'Pruefen', effort: 'medium', schema: URT })
  return { bauteil: b.name, zweig: bau.zweig, commit: bau.commit, messung: m, skeptiker: u, lokal_benutzt: f.lokal_benutzt }
}

// hoechstens 2 Bauteile gleichzeitig (Nutzer 11.12.: Guthaben knapp; GPU-Jobs laufen ohnehin nacheinander)
const erg = []
for (let i = 0; i < bauteile.length; i += 2) {
  const r = await parallel(bauteile.slice(i, i + 2).map(b => () => eins(b)))
  erg.push(...r.filter(Boolean))
}
log(`${erg.length}/${bauteile.length} Bauteile durchgelaufen; lokal benutzt: ${erg.filter(e => e.lokal_benutzt).length}`)
return erg
