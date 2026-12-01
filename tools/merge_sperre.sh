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
cd "$(dirname "$0")/.." || exit 3
WURZEL="${RCPARK_MERGE_SPERRE_WURZEL:-modelle}"
if [ "$#" -gt 0 ]; then L=(); for o in "$@"; do L+=("$WURZEL/$o/audit/bestand_tor.json"); [ -f "$WURZEL/$o/audit/stufigkeit_tor.json" ] && L+=("$WURZEL/$o/audit/stufigkeit_tor.json"); done
else mapfile -t L < <(ls "$WURZEL"/*/audit/bestand_tor.json "$WURZEL"/*/audit/stufigkeit_tor.json 2>/dev/null); fi
GESPERRT=0
for f in "${L[@]}"; do
  [ -f "$f" ] || { echo "merge_sperre: $f fehlt (Bestand-Tor nie gelaufen) - kein Urteil, nicht gesperrt"; continue; }
  R=$(python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); r=d.get('rueckschritt') or d.get('rot') or []; r=(['TEILBAU-Ergebnis (kein voller Lauf, zaehlt nie als gruen)'] if d.get('teilbau') else [])+list(r); print(('%s|' % d.get('zeit','?')) + '; '.join(r) + ((' || CODESTAND: ' + d['code_hinweis']) if r and d.get('code_hinweis') else ''))" "$f") || { echo "merge_sperre: $f unlesbar - GESPERRT"; GESPERRT=1; continue; }
  Z="${R%%|*}"; RS="${R#*|}"; case "$f" in *stufigkeit_tor.json) ART="STUFIGKEIT ROT";; *) ART="BESTAND RUECKSCHRITT";; esac
  if [ -n "$RS" ]; then echo "MERGE GESPERRT: $f (Lauf $Z) $ART: $RS"; GESPERRT=1
  else echo "merge_sperre: $f (Lauf $Z) ohne Rueckschritt"; fi
done
# 25.11.2026 TAUSCHTEST-TOR (tools/tauschtest.py -> audit/tauschtest.json 'rot') und GUT-GEGEN-SCHLECHT-DIFF (tools/bestand_tor.py -> audit/bestand_diff.json 'rot'):
# rot = Messung haengt an Vormodell/eigener Schwelle bzw. Eingang/Mass schlechter als Bestand -> ebenfalls gesperrt. Fehlt die Datei: Hinweis (alter Lauf), nicht gesperrt.
# 25.11.2026 FREIRAUM-TOR (tools/freiraum_tor.py -> audit/freiraum_tor.json 'rot'): gebautes Bauteilvolumen, durch das die Kameras hindurchsehen (Fremdquader) -> gesperrt.
if [ "$#" -gt 0 ]; then T=(); for o in "$@"; do T+=("$WURZEL/$o/audit/tauschtest.json" "$WURZEL/$o/audit/bestand_diff.json" "$WURZEL/$o/audit/freiraum_tor.json"); done
else mapfile -t T < <(ls "$WURZEL"/*/audit/tauschtest.json "$WURZEL"/*/audit/bestand_diff.json "$WURZEL"/*/audit/freiraum_tor.json 2>/dev/null); fi
for f in "${T[@]}"; do
  [ -f "$f" ] || { echo "merge_sperre: $f fehlt (Tor in diesem Lauf nicht gelaufen) - kein Urteil"; continue; }
  R=$(python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); r=(['TEILBAU-Ergebnis (kein voller Lauf, zaehlt nie als gruen)'] if d.get('teilbau') else [])+list(d.get('rot') or []); print(('%s|' % d.get('zeit','?')) + '; '.join(r)[:600])" "$f") || { echo "merge_sperre: $f unlesbar - GESPERRT"; GESPERRT=1; continue; }
  Z="${R%%|*}"; RS="${R#*|}"; case "$f" in *freiraum_tor.json) ART="FREIRAUM ROT";; *) ART="ROT";; esac
  if [ -n "$RS" ]; then echo "MERGE GESPERRT: $f (Lauf $Z) $ART: $RS"; GESPERRT=1
  else echo "merge_sperre: $f (Lauf $Z) ohne Rot"; fi
done
# 29.11.2026 DIE EINE RUECKPROJEKTION (tools/rueckprojektion.py ueber tools/endmodell_tor.py -> audit/endmodell_tor.json, Feld 'verschlechtert'):
# Zone am FERTIGEN Modell GEPAART (gleicher Fotosatz, gute Fotos) schlechter als der Bestand -> gesperrt, STRENG (kein Modus melden). Absolute Befunde
# (erfunden/fehlt/zu klein/zu gross) sperren NICHT - sie gehen als Auftrag nach audit/naechste_runde.json (Nutzer 21:45: "gesperrt nur bei gepaarter Verschlechterung").
# Alter Bericht ohne Feld 'verschlechtert' (vor 29.11.): Hinweis, kein Urteil.
if [ "$#" -gt 0 ]; then E=(); for o in "$@"; do E+=("$WURZEL/$o/audit/endmodell_tor.json"); done
else mapfile -t E < <(ls "$WURZEL"/*/audit/endmodell_tor.json 2>/dev/null); fi
for f in "${E[@]}"; do
  [ -f "$f" ] || { echo "merge_sperre: $f fehlt (Rueckprojektion in diesem Lauf nicht gelaufen) - kein Urteil"; continue; }
  R=$(python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); v=d.get('verschlechtert'); r=(['TEILBAU-Ergebnis (kein voller Lauf, zaehlt nie als gruen)'] if d.get('teilbau') else [])+list(v or []); print(('%s|%s|' % (d.get('zeit','?'), 'alt' if v is None else 'neu')) + '; '.join(r)[:600])" "$f") || { echo "merge_sperre: $f unlesbar - GESPERRT"; GESPERRT=1; continue; }
  Z="${R%%|*}"; R2="${R#*|}"; AR="${R2%%|*}"; RS="${R2#*|}"
  if [ -n "$RS" ]; then echo "MERGE GESPERRT: $f (Lauf $Z) RUECKPROJEKTION GEPAART SCHLECHTER: $RS"; GESPERRT=1
  elif [ "$AR" = alt ]; then echo "merge_sperre: $f (Lauf $Z) alter Bericht ohne Feld verschlechtert - kein Urteil"
  else echo "merge_sperre: $f (Lauf $Z) Rueckprojektion gepaart nicht schlechter"; fi
done
# 25.11.2026 SCHWELLEN-TOR (tools/schwellen_beleg.py): neue feste Schwelle im Modulkopf von tools/*.py ohne Klasse/Beleg bzw. neue C-Schwelle ohne Herleitung im
# zu mergenden CODE (nicht im Lauf) -> gesperrt. Prueft den Arbeitsstand dieses Skripts (Worktree des Zweigs).
SB_R=$(python3 -I "$(dirname "$0")/schwellen_beleg.py" --wurzel "$(cd "$(dirname "$0")/.." && pwd)" 2>&1); SB_RC=$?
if [ "$SB_RC" = 0 ]; then echo "merge_sperre: $(echo "$SB_R" | head -1)"
else echo "MERGE GESPERRT: SCHWELLEN-TOR rc $SB_RC: $(echo "$SB_R" | grep -m3 'SCHWELLEN ROT\|Error' | tr '\n' ' ' | cut -c1-600)"; GESPERRT=1; fi
[ "$GESPERRT" = 1 ] && { echo "=> kein Merge nach main, bis ein Kettenlauf die Zonen wieder auf Bestand bringt (Bilder modelle/<objekt>/bestand/ ansehen)"; exit 1; }
exit 0
