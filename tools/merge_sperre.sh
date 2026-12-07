#!/usr/bin/env bash
# merge_sperre.sh [OBJEKT ...] - MERGE-SPERRE nach main (24.11.2026, Nutzer: "sichere das hart ab!"; Skill kette-schleife Schritt 5, tools/ketten_probelauf.sh).
# Verweigert den Merge, wenn der LETZTE Kettenlauf eines Objekts einen BESTAND RUECKSCHRITT hatte (tools/bestand_tor.py -> modelle/<objekt>/audit/bestand_tor.json,
# Feld "rueckschritt" nicht leer). Ohne Argument: alle Objekte mit bestand_tor.json. Verwandt: tools/bestand_tor.py, tools/foto_tor_bezug.py; Vorlaeufer: keiner (ketten_probelauf prueft nur den Ablauf).
# 25.11.2026: ebenso STUFIGKEITS-TOR (tools/stufigkeit_tor.py -> modelle/<objekt>/audit/stufigkeit_tor.json, Feld "rot" nicht leer: Zone stufiger als Bestand,
# stufiger als die Fototoleranz oder NICHT GEMESSEN). Exit: 0 = frei, 1 = GESPERRT (Zonen werden genannt), 3 = Aufruf.
# Seit 25.11.2026 auch audit/tauschtest.json (Tauschtest-Tor) und audit/bestand_diff.json (Gut-gegen-Schlecht-Diff), Feld "rot".
# Exit: 0 = frei, 1 = GESPERRT (Zonen werden genannt), 3 = Aufruf.
# 25.11.2026 TEILBAU (tools/bauteil_schleife.py): ein Bericht mit Feld "teilbau" stammt aus einem Teilbau (ein Bauteil auf eingefrorenem Stand) - er ist NIE ein
# gruener voller Lauf und sperrt, wo immer er gefunden wird (Teilbau schreibt nur in seinen eigenen Ausgabeordner; dort hat er hier nichts zu suchen).
# Aufheben nur durch einen neuen Kettenlauf ohne Rueckschritt (kein Handeintrag, keine Umgehung per Schalter).
# 04.12.2026 M5 (Plan .claude/auftraege/rote_meldungen_plan.md, U8 Fehlanreiz): DIESELBE Entscheidung wie tools/kurzkette.py sperre - ein roter Eintrag eines
# Tor-Berichts sperrt NICHT, wenn ein Befund in tools/befunde_status.json ($RCPARK_BEFUNDE) seine Kennung in 'kennungen' traegt und gueltig GEDULDET ist
# (bis + Nutzerzitat) oder in_arbeit innerhalb der Frist (tools/befund_status.py merge_urteil / deckt_merge). Abdeckung NUR ueber Kennung (dict 'kennung' vom
# Rot-Sammler M1 bzw. fuehrende Zonen-ID des Texts), kein Textabgleich; gebaut/widerlegt deckt nicht (Tor reparieren); TEILBAU und SCHWELLEN-TOR nie.
# Die Zeile nennt die gedeckten Eintraege mit Befund-ID, bis und Zitat. Erzwungen (Hook) wird das Skript NICHT - das entscheidet der Nutzer (Plan M6).
HIER="$(cd "$(dirname "$0")" && pwd)" || exit 3
cd "$HIER/.." || exit 3
# urteil <tor.json> <felder> -> setzt Z (Laufzeit), AR (1 = alter Bericht ohne Feld), RS (ungedeckte rote Eintraege), GD (gedeckte); rc != 0 = unlesbar
urteil() { local U; U=$(python3 -I "$HIER/befund_status.py" merge_urteil "$1" --felder "$2") || { echo "  ($U)"; return 1; }
  Z=$(sed -n 's/^ZEIT //p' <<<"$U"); AR=$(sed -n 's/^ALT //p' <<<"$U"); RS=$(sed -n 's/^OFFEN //p' <<<"$U"); GD=$(sed -n 's/^GEDECKT //p' <<<"$U"); }
WURZEL="${RCPARK_MERGE_SPERRE_WURZEL:-modelle}"
if [ "$#" -gt 0 ]; then L=(); for o in "$@"; do L+=("$WURZEL/$o/audit/bestand_tor.json"); [ -f "$WURZEL/$o/audit/stufigkeit_tor.json" ] && L+=("$WURZEL/$o/audit/stufigkeit_tor.json"); done
else mapfile -t L < <(ls "$WURZEL"/*/audit/bestand_tor.json "$WURZEL"/*/audit/stufigkeit_tor.json 2>/dev/null); fi
GESPERRT=0
for f in "${L[@]}"; do
  [ -f "$f" ] || { echo "merge_sperre: $f fehlt (Bestand-Tor nie gelaufen) - kein Urteil, nicht gesperrt"; continue; }
  urteil "$f" rueckschritt,rot || { echo "merge_sperre: $f unlesbar - GESPERRT"; GESPERRT=1; continue; }
  case "$f" in *stufigkeit_tor.json) ART="STUFIGKEIT ROT";; *) ART="BESTAND RUECKSCHRITT";; esac
  if [ -n "$RS" ]; then echo "MERGE GESPERRT: $f (Lauf $Z) $ART: $RS"; GESPERRT=1
  else echo "merge_sperre: $f (Lauf $Z) ohne Rueckschritt${GD:+ (rot, aber entschieden: $GD)}"; fi
done
# 25.11.2026 TAUSCHTEST-TOR (tools/tauschtest.py -> audit/tauschtest.json 'rot') und GUT-GEGEN-SCHLECHT-DIFF (tools/bestand_tor.py -> audit/bestand_diff.json 'rot'):
# rot = Messung haengt an Vormodell/eigener Schwelle bzw. Eingang/Mass schlechter als Bestand -> ebenfalls gesperrt. Fehlt die Datei: Hinweis (alter Lauf), nicht gesperrt.
# 25.11.2026 FREIRAUM-TOR (tools/freiraum_tor.py -> audit/freiraum_tor.json 'rot'): gebautes Bauteilvolumen, durch das die Kameras hindurchsehen (Fremdquader) -> gesperrt.
# 07.12.2026 BESTENLISTEN-TOR (tools/bestenliste_tor.py -> audit/bestenliste_tor.json 'rot', Befunde TOR125/126): Region mit allen Fotokameras SCHLECHTER als
# der beste bekannte Stand (Bestenliste je Region, nicht nur Vorlauf) ohne Entscheidung -> gesperrt. Fehlt die Datei: Hinweis (Lauf vor Einfuehrung).
if [ "$#" -gt 0 ]; then T=(); for o in "$@"; do T+=("$WURZEL/$o/audit/tauschtest.json" "$WURZEL/$o/audit/bestand_diff.json" "$WURZEL/$o/audit/freiraum_tor.json" "$WURZEL/$o/audit/bestenliste_tor.json"); done
else mapfile -t T < <(ls "$WURZEL"/*/audit/tauschtest.json "$WURZEL"/*/audit/bestand_diff.json "$WURZEL"/*/audit/freiraum_tor.json "$WURZEL"/*/audit/bestenliste_tor.json 2>/dev/null); fi
for f in "${T[@]}"; do
  [ -f "$f" ] || { echo "merge_sperre: $f fehlt (Tor in diesem Lauf nicht gelaufen) - kein Urteil"; continue; }
  urteil "$f" rot || { echo "merge_sperre: $f unlesbar - GESPERRT"; GESPERRT=1; continue; }
  case "$f" in *freiraum_tor.json) ART="FREIRAUM ROT";; *bestenliste_tor.json) ART="BESTENLISTE RUECKSCHRITT";; *) ART="ROT";; esac
  if [ -n "$RS" ]; then echo "MERGE GESPERRT: $f (Lauf $Z) $ART: $RS"; GESPERRT=1
  else echo "merge_sperre: $f (Lauf $Z) ohne Rot${GD:+ (rot, aber entschieden: $GD)}"; fi
done
# 29.11.2026 DIE EINE RUECKPROJEKTION (tools/rueckprojektion.py ueber tools/endmodell_tor.py -> audit/endmodell_tor.json, Feld 'verschlechtert'):
# Zone am FERTIGEN Modell GEPAART (gleicher Fotosatz, gute Fotos) schlechter als der Bestand -> gesperrt, STRENG (kein Modus melden). Absolute Befunde
# (erfunden/fehlt/zu klein/zu gross) sperren NICHT - sie gehen als Auftrag nach audit/naechste_runde.json (Nutzer 21:45: "gesperrt nur bei gepaarter Verschlechterung").
# Alter Bericht ohne Feld 'verschlechtert' (vor 29.11.): Hinweis, kein Urteil.
if [ "$#" -gt 0 ]; then E=(); for o in "$@"; do E+=("$WURZEL/$o/audit/endmodell_tor.json"); done
else mapfile -t E < <(ls "$WURZEL"/*/audit/endmodell_tor.json 2>/dev/null); fi
for f in "${E[@]}"; do
  [ -f "$f" ] || { echo "merge_sperre: $f fehlt (Rueckprojektion in diesem Lauf nicht gelaufen) - kein Urteil"; continue; }
  urteil "$f" verschlechtert || { echo "merge_sperre: $f unlesbar - GESPERRT"; GESPERRT=1; continue; }
  if [ -n "$RS" ]; then echo "MERGE GESPERRT: $f (Lauf $Z) RUECKPROJEKTION GEPAART SCHLECHTER: $RS"; GESPERRT=1
  elif [ "$AR" = 1 ]; then echo "merge_sperre: $f (Lauf $Z) alter Bericht ohne Feld verschlechtert - kein Urteil"
  else echo "merge_sperre: $f (Lauf $Z) Rueckprojektion gepaart nicht schlechter${GD:+ (rot, aber entschieden: $GD)}"; fi
done
# 25.11.2026 SCHWELLEN-TOR (tools/schwellen_beleg.py): neue feste Schwelle im Modulkopf von tools/*.py ohne Klasse/Beleg bzw. neue C-Schwelle ohne Herleitung im
# zu mergenden CODE (nicht im Lauf) -> gesperrt. Prueft den Arbeitsstand dieses Skripts (Worktree des Zweigs).
SB_R=$(python3 -I "$(dirname "$0")/schwellen_beleg.py" --wurzel "$(cd "$(dirname "$0")/.." && pwd)" 2>&1); SB_RC=$?
if [ "$SB_RC" = 0 ]; then echo "merge_sperre: $(echo "$SB_R" | head -1)"
else echo "MERGE GESPERRT: SCHWELLEN-TOR rc $SB_RC: $(echo "$SB_R" | grep -m3 'SCHWELLEN ROT\|Error' | tr '\n' ' ' | cut -c1-600)"; GESPERRT=1; fi
[ "$GESPERRT" = 1 ] && { echo "=> kein Merge nach main, bis ein Kettenlauf die Zonen wieder auf Bestand bringt (Bilder modelle/<objekt>/bestand/ ansehen) - oder Befund mit dieser Kennung (Feld kennungen) entscheiden: tools/befund_status.py setzen <ID ...> --status geduldet --bis JJJJ-MM-TT --zitat '<Nutzerzitat mit Datum>'"; exit 1; }
exit 0
