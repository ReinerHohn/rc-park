#!/usr/bin/env bash
# zweige_sichern.sh [--plan] [--seit YYYY-MM-DD] [--alle] - ZWEIG-SICHERUNG (28.11.2026, Nutzer: "Ich will nichts verlieren"): pusht jeden lokalen Zweig mit
# eigenen Commits, die nicht in origin/main sind und deren Spitze noch auf keinem origin-Zweig liegt, nach origin/sicherung-zweige/<name>.
# Anlass: ~93 von ~100 ungemergten Zweigen seit 20.11. lagen NUR LOKAL (Platte/Rechner weg = Arbeit weg; zweiter Rechner sah sie nie).
# Verwandt: tools/zweige_inventur.py (Liste + rc 3 empfiehlt dieses Skript), tools/kette_codestand.py. Vorlaeufer: keiner (Sicherung 28.11. von Hand).
# Regeln: nie --no-verify, nie --force (Hooks Geheimnisse/> 1 MB gelten); Ausnahmen kreis/*, sicherung* (wie Inventur). Laesst sich der Sicherungszweig nicht
# vorspulen (Zweig umgeschrieben), wird zusaetzlich sicherung-zweige/<name>@<JJJJMMTT-HHMM> angelegt - nichts wird ueberschrieben.
# Aufruf nach jeder Agentenrunde (Vorschlag, KEIN Cron/Dauerloop - Regel: kein wiederkehrender Job-Check). Exit: 0 = alles gesichert, 1 = ein Push scheiterte, 3 = Aufruf.
cd "$(dirname "$0")/.." || exit 3
PLAN=0; SEIT=""; ALLE=0
while [ $# -gt 0 ]; do case "$1" in
  --plan) PLAN=1;; --seit) SEIT="$2"; shift;; --alle) ALLE=1;; -h|--help) sed -n 2,8p "$0"; exit 0;; *) echo "unbekannt: $1"; exit 3;; esac; shift; done
TAGE=14
if [ -n "$SEIT" ]; then TAGE=$(python3 -I -c "import sys,time; print(max(0.1,(time.time()-time.mktime(time.strptime(sys.argv[1],'%Y-%m-%d')))/86400))" "$SEIT") || exit 3; fi
[ "$ALLE" = 1 ] && TAGE=100000
git fetch -q origin || echo "WARNUNG: git fetch scheiterte - Liste nach letztem bekannten origin-Stand"
J=$(mktemp); trap 'rm -f "$J" "$J.json" "$J.md"' EXIT
python3 -I tools/zweige_inventur.py --tage "$TAGE" --aus "$J" > /dev/null; rc_i=$?
[ "$rc_i" = 1 ] && { echo "ABBRUCH: Inventur ohne Git"; exit 3; }
mapfile -t L < <(python3 -I -c "
import json,sys; J=json.load(open(sys.argv[1]))
for e in J['zweige']:
    if e['nur_lokal'] and e['alter_tage'] < float(sys.argv[2]): print(e['zweig'], e['spitze'], e['commits'])" "$J.json" "$TAGE")
echo "zweige_sichern: ${#L[@]} Zweige nur lokal (juenger als ${TAGE%%.*} Tage)"
FEHL=0
for z in "${L[@]}"; do
  set -- $z; name="$1"; sha="$2"; n="$3"
  if [ "$PLAN" = 1 ]; then echo "  PLAN: $name ($n Commits, $sha) -> origin/sicherung-zweige/$name"; continue; fi
  if git push -q origin "refs/heads/$name:refs/heads/sicherung-zweige/$name" 2>/dev/null; then echo "  gesichert: $name -> origin/sicherung-zweige/$name"
  else
    alt="sicherung-zweige/$name@$(date +%Y%m%d-%H%M)"
    if git push -q origin "refs/heads/$name:refs/heads/$alt"; then echo "  gesichert (Zweig umgeschrieben, nichts ueberschrieben): $name -> origin/$alt"
    else echo "  FEHLER: $name nicht gesichert (Hook? Meldung oben lesen, nie --no-verify)"; FEHL=1; fi
  fi
done
[ "$PLAN" = 1 ] && exit 0
exit $FEHL
