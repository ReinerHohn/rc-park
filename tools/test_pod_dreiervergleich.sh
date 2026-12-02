#!/bin/bash
# test_pod_dreiervergleich.sh - tools/pod_dreiervergleich.sh OHNE echten Pod (falsches runpodctl per RPC=..., < 30 s, kein Netz, kein Geld):
#   A  erste GPU ohne Bestand (create 400) -> zweite angelegt; Pod-Status error -> rc 5, Pod GELOESCHT + per pod list geprueft
#   B  Loeschen wirkt nicht (Pod bleibt in pod list) -> rc 20 + laute FEHLER-Zeile (nie still einen bezahlten Pod liegen lassen)
#   C  GPU ohne Preis -> rc 2, KEIN create (Preis muss aus der Katalog-Lesung kommen)
#   D  Kostenbremse: max_usd so klein, dass die Lebenszeit 1 s ist -> Waechter loescht den Pod, waehrend SSH noch nicht da ist
# Aufruf: bash tools/test_pod_dreiervergleich.sh   (rc 0 = alles ok). Verwandt: tools/pod_dreiervergleich.sh
set -u
HIER=$(cd "$(dirname "$0")" && pwd); D=$(mktemp -d "${RCPARK_TMP:-/media/oem/rcdaten/tmp}/test_pod_dv_XXXXXX"); F=0
trap 'rm -rf "$D"' EXIT
ok() { echo "    ok    $1"; }; fehl() { echo "    FEHLER $1"; F=$((F + 1)); }
# Mini-Objekt: 1 Zone, 1 Foto, K-Datei, Wolke, STL
mkdir -p "$D/modelle/obj/messprotokoll" "$D/fotos" "$D/aus" "$D/bin"
echo '{"fotos_dir": "'"$D"'/fotos", "kreis": {"wolke": "'"$D"'/w.npy"}}' > "$D/modelle/obj/objekt.json"
echo '{"kamera": {}}' > "$D/modelle/obj/messprotokoll/K-f1.json"; : > "$D/fotos/f1.jpg"; : > "$D/w.npy"; : > "$D/a.stl"
echo '{"zonen": {"z1": {"fotos": ["f1"]}}}' > "$D/aus/zonen.json"
# falsches runpodctl: Verhalten ueber Dateien in $D/bin steuerbar, jeder Aufruf in $D/bin/aufrufe.log
cat > "$D/bin/rpc" <<'EOF'
#!/bin/bash
B=$(dirname "$0"); echo "$*" >> "$B/aufrufe.log"
case "$1 $2" in
  "pod create") case "$*" in *"KARTE_LEER"*) echo '{"error": "400 no instances available"}'; exit 1;; esac
                echo '{"id": "fakepod1"}'; touch "$B/lebt";;
  "pod get")    [ -f "$B/lebt" ] || { echo '{"error":"not found"}'; exit 1; }; echo "{\"id\": \"fakepod1\", \"runtimeStatus\": \"$(cat "$B/status" 2>/dev/null || echo initializing)\"}";;
  "pod delete") [ -f "$B/klebt" ] || rm -f "$B/lebt"; echo '{"deleted": true}';;
  "pod list")   if [ -f "$B/lebt" ]; then echo '[{"id": "fakepod1"}]'; else echo '[]'; fi;;
esac
EOF
chmod +x "$D/bin/rpc"
lauf() { rm -rf "$D/aus/_platz" "$D/aus/pod_dreiervergleich.log"; RPC="$D/bin/rpc" POD_SSH_VERSUCHE=${V:-3} POD_SSH_PAUSE=1 RCPARK_TMP="$D" \
  bash "$HIER/pod_dreiervergleich.sh" --aus "$D/aus" --objekt "$D/modelle/obj/objekt.json" --werkzeug "$HIER" --stl a="$D/a.stl" "$@" > "$D/out.txt" 2>&1; echo $?; }
echo "A GPU-Reihenfolge, Fehlerpfad loescht den Pod"
: > "$D/bin/aufrufe.log"; echo error > "$D/bin/status"
rc=$(lauf --gpu "KARTE_LEER=0.5,Gute Karte=0.6")
[ "$rc" = 5 ] && ok "Status error -> rc 5" || fehl "rc $rc statt 5: $(tail -3 "$D/out.txt" | tr '\n' ' ')"
[ "$(grep -c '^pod create' "$D/bin/aufrufe.log")" = 2 ] && grep -q 'Gute Karte' "$D/bin/aufrufe.log" && ok "zweite GPU nach Fehlschlag der ersten angelegt" || fehl "create-Aufrufe: $(grep -c '^pod create' "$D/bin/aufrufe.log")"
grep -q 'pod delete fakepod1' "$D/bin/aufrufe.log" && grep -q 'GELOESCHT' "$D/out.txt" && [ ! -f "$D/bin/lebt" ] && ok "Pod geloescht + per pod list geprueft" || fehl "Pod nicht geloescht"
grep -q 'JOB_ENDE rc=5' "$D/aus/pod_dreiervergleich.log" && ok "JOB_ENDE im Log" || fehl "JOB_ENDE fehlt"
grep -q '"pod_id": "fakepod1"' "$D/aus/_platz/pod_kosten.json" 2>/dev/null && ok "pod_kosten.json mit Pod-ID" || fehl "pod_kosten.json fehlt/ohne ID"
echo "B Loeschen wirkt nicht -> laut"
: > "$D/bin/aufrufe.log"; touch "$D/bin/klebt"
rc=$(lauf --gpu "Gute Karte=0.6"); rm -f "$D/bin/klebt" "$D/bin/lebt"
[ "$rc" = 20 ] && grep -q 'FEHLER: Pod fakepod1 nach 3 Versuchen' "$D/out.txt" && ok "rc 20 + FEHLER-Zeile" || fehl "rc $rc, keine laute Meldung"
echo "C GPU ohne Preis"
: > "$D/bin/aufrufe.log"
rc=$(lauf --gpu "Gute Karte")
[ "$rc" = 2 ] && ! grep -q '^pod create' "$D/bin/aufrufe.log" && ok "rc 2, kein create" || fehl "rc $rc, create-Aufrufe $(grep -c '^pod create' "$D/bin/aufrufe.log")"
echo "D Kostenbremse"
: > "$D/bin/aufrufe.log"; echo initializing > "$D/bin/status"
rc=$(V=4 lauf --gpu "Gute Karte=3600" --max_usd 1)
grep -q 'KOSTENBREMSE' "$D/out.txt" && [ ! -f "$D/bin/lebt" ] && ok "Waechter hat den Pod nach 1 s geloescht (rc $rc)" || fehl "keine Kostenbremse: $(grep -c delete "$D/bin/aufrufe.log") deletes"
echo "test_pod_dreiervergleich: $([ $F = 0 ] && echo OK || echo "$F FEHLER")"; exit $F
