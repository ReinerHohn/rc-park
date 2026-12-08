#!/bin/bash
# test_pod_kurzkette.sh - tools/pod_kurzkette.sh + tools/pod_kk/*.py OHNE echten Pod (falsches runpodctl/ssh/rsync/rclone, < 30 s, kein Netz, kein Geld):
#   A  --trocken: Dateiliste (echt/Verknuepfung/Attrappe), kein Upload, kein Pod
#   B  voller Lauf: Pakete per rcat, Pod angelegt, JOB_ENDE rc=0 -> rc 0, Pod GELOESCHT + per pod list geprueft; zweiter Lauf laedt NICHTS neu (nur Aenderungen)
#   C  GPU ohne Preis -> rc 2, kein create;  D  Attrappe gelesen (pod_lauf rc 6) -> rc 6, Pod trotzdem geloescht
#   E  Loeschen klebt -> rc 20 + laute FEHLER-Zeile;  F  Kostenbremse (SSH nie bereit) -> Waechter loescht, rc 5;  G  Upload scheitert -> rc 4, KEIN Pod
#   H  Geheimnis (~/.runpod-Pfad) in der Dateiliste -> rc 3;  I  herrichten.py: Paket auspacken, mtime_ns, Verknuepfung, Attrappe, fehlende Datei -> rc 5
#   J  spur_pruefen.py: Attrappe gelesen (auch <unfinished>/resumed), schreibend nicht, ENOENT gesammelt
# Aufruf: bash tools/test_pod_kurzkette.sh   (rc 0 = alles ok). Verwandt: tools/pod_kurzkette.sh, tools/test_pod_dreiervergleich.sh
set -u
HIER=$(cd "$(dirname "$0")" && pwd); D=$(mktemp -d "${RCPARK_TMP:-/media/oem/rcdaten/tmp}/test_pod_kk_XXXXXX"); F=0
trap 'rm -rf "$D"' EXIT
ok() { echo "    ok    $1"; }; fehl() { echo "    FEHLER $1"; F=$((F + 1)); }
# Mini-Welt: Stand (stand.json, aussen.json mit Fingerabdruck-Ordner), Repo mit tools/, Datenordner mit Stufen-Spur, grosse Datei (Attrappe)
mkdir -p "$D/stand/repo/modelle/z" "$D/stand/daten" "$D/repo/tools" "$D/daten_live" "$D/fest/ordner" "$D/bin" "$D/w"
echo '{"a": 1}' > "$D/stand/repo/modelle/z/objekt.json"; echo x > "$D/repo/tools/kurzkette.py"
head -c 2000000 /dev/zero > "$D/fest/ordner/gross.bin"; echo klein > "$D/fest/ordner/klein.txt"; head -c 1500000 /dev/zero > "$D/fest/gelesen.bin"
mkdir -p "$D/fotos_live"; ln -s "$D/fotos_live" "$D/stand/daten/fotos"
printf '{"repo": "%s", "daten": "%s", "lauf_start": "2026-12-07 10:00:00", "lauf_ende": "2026-12-07 11:00:00"}\n' "$D/repo" "$D/daten_live" > "$D/stand/stand.json"
printf '{"fest": {"%s": {"ordner": true}}}\n' "$D/fest/ordner" > "$D/stand/aussen.json"
T=$(python3 -c "import time; print(time.mktime(time.strptime('2026-12-07 10:30:00', '%Y-%m-%d %H:%M:%S')))")
printf '{"stufe": "s1", "start": %s, "eingaben": ["%s"]}\n' "$T" "$D/fest/gelesen.bin" > "$D/daten_live/stufen_spur.jsonl"
# falsches runpodctl / ssh / rsync / rclone (Verhalten ueber Dateien in $D/bin)
cat > "$D/bin/rpc" <<'EOF'
#!/bin/bash
B=$(dirname "$0"); echo "$*" >> "$B/aufrufe.log"
case "$1 $2" in
  "pod create") echo '{"id": "fakepod1"}'; touch "$B/lebt";;
  "pod get")    [ -f "$B/lebt" ] || { echo '{"error":"not found"}'; exit 1; }
                if [ -f "$B/ssh_nie" ]; then echo '{"id": "fakepod1", "runtimeStatus": "initializing"}'
                else echo '{"id": "fakepod1", "runtimeStatus": "RUNNING", "ssh": {"direct": {"ip": "1.2.3.4", "port": 2222}}}'; fi;;
  "pod delete") [ -f "$B/klebt" ] || rm -f "$B/lebt"; echo '{"deleted": true}';;
  "pod list")   if [ -f "$B/lebt" ]; then echo '[{"id": "fakepod1"}]'; else echo '[]'; fi;;
esac
EOF
cat > "$D/bin/ssh" <<'EOF'
#!/bin/bash
B=$(dirname "$0"); echo "ssh $*" >> "$B/aufrufe.log"; cmd="${@: -1}"
case "$cmd" in *"tail -n 1 /root/kk/pod_lauf.log"*) echo "JOB_ENDE rc=$(cat "$B/pod_rc" 2>/dev/null || echo 0)";; esac
exit 0
EOF
cat > "$D/bin/rsync" <<'EOF'
#!/bin/bash
B=$(dirname "$0"); echo "rsync $*" >> "$B/aufrufe.log"; z="${@: -1}"
case "$*" in *kurzkette.out*) [ -f "$B/kurz_out" ] && cp "$B/kurz_out" "$z/kurzkette.out"; [ -f "$B/spur_json" ] && cp "$B/spur_json" "$z/spur.json";; esac
exit 0
EOF
cat > "$D/bin/rclone" <<'EOF'
#!/bin/bash
B=$(dirname "$0"); echo "rclone $*" >> "$B/aufrufe.log"
[ -f "$B/rclone_kaputt" ] && { cat > /dev/null; echo "kaputt" >&2; exit 1; }
case "$*" in *"--s3-upload-cutoff 8M"*) ;; *) cat > /dev/null; echo "524 PutObject (Einzel-PUT > 100 s)" >&2; exit 1;; esac   # 07.12. 22:12
[ "$1" = rcat ] && { cat > "$B/paket_$(basename "$2")"; exit 0; }
exit 0
EOF
echo "  Ergebnis $D/w/schwabentor-1122/kurz_1/kurzkette_ergebnis.json" > "$D/bin/kurz_out"
chmod +x "$D/bin/"*
export RCPARK_POD_VENVS="" RCPARK_POD_SYS=""
lauf() { : > "$D/bin/aufrufe.log"; RPC="$D/bin/rpc" POD_SSH="$D/bin/ssh" POD_RSYNC="$D/bin/rsync" POD_RCLONE="$D/bin/rclone" POD_SSH_VERSUCHE=${V:-3} POD_SSH_PAUSE=1 \
  POD_WARTE_PAUSE=1 POD_LOESCH_PAUSE=0 RCPARK_KURZKETTE_WURZEL="$D/w" POD_LAUF_DIR="$D/w/_pod/lauf" bash "$HIER/pod_kurzkette.sh" --repo "$D/repo" --stand "$D/stand" "$@" > "$D/out.txt" 2>&1
  echo $?; rm -rf "$D/w/_pod/lauf"; }
echo "A Trockenlauf"
rc=$(lauf --gpu "Karte=0.5" --trocken); M=$(grep -h MANIFEST "$D/out.txt")
[ "$rc" = 0 ] && ! grep -q 'pod create' "$D/bin/aufrufe.log" && ! grep -q rcat "$D/bin/aufrufe.log" && ok "rc 0, kein Upload, kein Pod" || fehl "rc $rc: $(tail -3 "$D/out.txt" | tr '\n' ' ')"
echo "$M" | grep -q 'Attrappen 1 ' && echo "$M" | grep -q 'Verknuepfungen 1' && ok "grosse ungelesene Datei = Attrappe, gelesene echt, Verknuepfung erfasst ($M)" || fehl "Dateiliste: $M"
echo "B voller Lauf + nur Aenderungen"
rm -f "$D/bin/paket_"*; rc=$(lauf --gpu "Karte=0.5")
[ "$rc" = 0 ] && ok "rc 0" || fehl "rc $rc: $(tail -4 "$D/out.txt" | tr '\n' ' ')"
ls "$D/bin/paket_vol_"* > /dev/null 2>&1 && tar -tf "$D/bin/paket_vol_"* 2>/dev/null | grep -q 'fest/gelesen.bin' && ok "Paket per rcat mit der gelesenen Datei" || fehl "kein/falsches Paket"
! grep "pod_lauf.sh" "$D/bin/aufrufe.log" | grep -q "''" && ok "kein leeres Zusatzargument an pod_lauf.sh (08.12.: rc 2 auf dem A100)" || fehl "leeres Argument: $(grep -o "pod_lauf.sh.*" "$D/bin/aufrufe.log" | head -1)"
grep -q -- '--volume-mount-path /vol' "$D/bin/aufrufe.log" && ok "Volume unter /vol (/media/oem lokal, mtime ns)" || fehl "Mountpfad"
grep -q 'pod delete fakepod1' "$D/bin/aufrufe.log" && grep -q 'GELOESCHT' "$D/out.txt" && [ ! -f "$D/bin/lebt" ] && ok "Pod geloescht + per pod list geprueft" || fehl "Pod nicht geloescht"
rc=$(lauf --gpu "Karte=0.5"); grep -q 'HOCHLADEN: 0 geaendert' "$D/out.txt" && ! grep -q rcat "$D/bin/aufrufe.log" && ok "zweiter Lauf: nichts neu hochgeladen" || fehl "zweiter Lauf laedt neu: $(grep HOCHLADEN "$D/out.txt")"
touch "$D/fest/gelesen.bin"; rc=$(lauf --gpu "Karte=0.5" --trocken); grep -q 'HOCHLADEN: 1 geaendert' "$D/out.txt" && ok "geaenderte mtime -> genau 1 Datei neu" || fehl "$(grep HOCHLADEN "$D/out.txt")"
rc=$(lauf --gpu "Karte=0.5")
touch "$D/fest/gelesen.bin"; rc=$(POD_GROSS_MB=1 lauf --gpu "Karte=0.5")
[ "$rc" = 0 ] && grep -q '^rclone copy .*--s3-upload-cutoff 8M' "$D/bin/aufrufe.log" && ok "grosse Datei direkt per rclone copy, Mehrteil erzwungen (22:12: 178-MB-STL = 524)" || fehl "Direkt-Upload rc $rc: $(grep -h 'FEHLER' "$D/out.txt" | head -2)"
echo "C GPU ohne Preis"
rc=$(lauf --gpu "Karte"); [ "$rc" = 2 ] && ! grep -q 'pod create' "$D/bin/aufrufe.log" && ok "rc 2, kein create" || fehl "rc $rc"
echo "D Attrappe gelesen"
echo 6 > "$D/bin/pod_rc"; rc=$(lauf --gpu "Karte=0.5"); rm -f "$D/bin/pod_rc"
[ "$rc" = 6 ] && [ ! -f "$D/bin/lebt" ] && ok "rc 6, Pod geloescht" || fehl "rc $rc, lebt $([ -f "$D/bin/lebt" ] && echo ja)"
printf '{"attrappe_gelesen": ["%s"], "enoent": []}\n' "$D/fest/ordner/gross.bin" > "$D/bin/spur_json"
echo 6 > "$D/bin/pod_rc"; rc=$(lauf --gpu "Karte=0.5"); rm -f "$D/bin/pod_rc" "$D/bin/spur_json"
python3 -I "$HIER/pod_kk/manifest.py" --stand "$D/stand" --repo "$D/repo" --zusatz "$D/w/_pod/zusatz_bedarf.txt" --aus "$D/mz" > /dev/null 2>&1
grep -q 'ZUSATZ-BEDARF: 1' "$D/out.txt" && grep -q "\"p\": \"$D/fest/ordner/gross.bin\", \"t\": \"f\"" "$D/mz/manifest.jsonl" \
  && ok "gelesene Attrappe gemerkt -> naechstes Manifest laedt sie echt (selbstheilend, 08.12. Lauf 7)" || fehl "Zusatz-Bedarf: $(grep -h ZUSATZ "$D/out.txt")"
ln -s "$D/fest/ordner" "$D/ordner_link"; echo "$D/ordner_link/gross.bin" > "$D/zz.txt"   # Attrappe unter anderem Pfad (Link) als dasselbe Ziel
python3 -I - "$HIER/pod_kk" "$D" <<'EOF' && ok "Attrappe und Zusatz ueber Verzeichnis-Link = dieselbe Datei -> beide echt (08.12. Lauf 9)" || fehl "Attrappe ueber Link bleibt"
import sys, os, json, subprocess
H, D = sys.argv[1:3]
subprocess.run([sys.executable, "-I", H + "/manifest.py", "--stand", D + "/stand", "--repo", D + "/repo", "--zusatz", D + "/zz.txt", "--aus", D + "/mz2"], capture_output=True)
E = {e["p"]: e for e in map(json.loads, open(D + "/mz2/manifest.jsonl"))}
sys.exit(0 if E[D + "/fest/ordner/gross.bin"]["t"] == "f" and E[D + "/ordner_link/gross.bin"]["t"] == "f" else 1)
EOF
[ ! -d /usr/lib/python3/dist-packages/PIL ] || python3 -I -c "import sys; sys.path.insert(0, sys.argv[1]); import manifest as M; sys.exit(0 if 'libimagequant0' in M.apt_pakete(['/usr/lib/python3/dist-packages']) else 1)" "$HIER/pod_kk" \
  && ok "apt-Liste der System-dist-packages (PIL -> libimagequant0, 08.12. Lauf 9)" || fehl "apt_pakete ohne libimagequant0"
rm -f "$D/w/_pod/zusatz_bedarf.txt"
echo "E Loeschen klebt"
touch "$D/bin/klebt"; rc=$(lauf --gpu "Karte=0.5"); rm -f "$D/bin/klebt" "$D/bin/lebt"
[ "$rc" = 20 ] && grep -q 'FEHLER: Pod fakepod1 nach 3 Versuchen' "$D/out.txt" && ok "rc 20 + FEHLER-Zeile" || fehl "rc $rc"
echo "F Kostenbremse"
touch "$D/bin/ssh_nie"; rc=$(V=4 lauf --gpu "Karte=3600" --max_usd 1); rm -f "$D/bin/ssh_nie"
grep -q 'KOSTENBREMSE' "$D/out.txt" && [ ! -f "$D/bin/lebt" ] && [ "$rc" = 5 ] && ok "Waechter loescht nach 1 s, rc 5" || fehl "rc $rc, $(grep -c delete "$D/bin/aufrufe.log") deletes"
rm -f "$D/bin/lebt"
echo "G Upload scheitert"
touch "$D/bin/rclone_kaputt" "$D/fest/gelesen.bin"; rc=$(lauf --gpu "Karte=0.5"); rm -f "$D/bin/rclone_kaputt"
[ "$rc" = 4 ] && ! grep -q 'pod create' "$D/bin/aufrufe.log" && ok "rc 4, kein Pod" || fehl "rc $rc"
echo "G2 Datei verschwindet zwischen Manifest und tar (07.12. 23:51: .git/worktrees/int1207e/index, tar rc 2)"
mkdir -p "$D/weg"; echo a > "$D/weg/bleibt.txt"; echo b > "$D/weg/geht.txt"; echo c > "$D/weg/gesperrt"; chmod 000 "$D/weg/gesperrt"
python3 -I -c "import os,json,sys; [print(json.dumps(dict(p=p,t='f',s=os.path.getsize(p),m=os.stat(p).st_mtime_ns))) for p in sys.argv[1:]]" \
  "$D/weg/bleibt.txt" "$D/weg/geht.txt" > "$D/weg/m.jsonl"; rm "$D/weg/geht.txt"
python3 -I "$HIER/pod_kk/hochladen.py" --manifest "$D/weg/m.jsonl" --zustand "$D/weg/z.json" --ziel rp:v/p --rclone "$D/bin/rclone" > "$D/weg/out.txt" 2>&1; rc=$?
[ "$rc" = 0 ] && grep -q '1 verschwunden' "$D/weg/out.txt" && ! grep -q geht.txt "$D/weg/m.jsonl" && grep -q bleibt.txt "$D/weg/z.json" \
  && ok "verschwundene Datei uebersprungen, gezaehlt, aus dem Manifest" || fehl "rc $rc: $(tail -2 "$D/weg/out.txt" | tr '\n' ' ')"
# Wettlauf lstat -> tar: hoch() direkt mit einem Pfad, den es nicht (mehr) gibt; andere tar-Meldung (Lesefehler) bleibt hart
R=$(cd "$HIER/pod_kk" && python3 -I -c "
import sys; sys.path.insert(0, '.'); import hochladen as H
w = set(); E = [dict(p=p, s=2) for p in sys.argv[1:3]]
ok, g, b = H.hoch([(e, 0) for e in E], 'rp:v/p', sys.argv[4], 'x.tar', w); print(ok, sorted(w) == [sys.argv[2]], b)
ok2, g2, _ = H.hoch([(dict(p=sys.argv[3], s=2), 0)], 'rp:v/p', sys.argv[4], 'y.tar', set()); print(ok2)" \
  "$D/weg/bleibt.txt" "$D/weg/nie_da.txt" "$D/weg/gesperrt" "$D/bin/rclone" 2>&1 | tr '\n' ' ')
[ "$R" = "True True 2 False " ] && ok "tar-Wettlauf: nur 'Cannot stat' toleriert ($R)" || fehl "tar-Wettlauf: $R"
echo "H Geheimnis"
mkdir -p "$D/h/.runpod"; echo geheim > "$D/h/.runpod/api_key"
printf '{"fest": {"%s": {"ordner": true}, "%s": {}}}\n' "$D/fest/ordner" "$D/h/.runpod/api_key" > "$D/stand/aussen.json"
rc=$(lauf --gpu "Karte=0.5" --trocken); [ "$rc" = 3 ] && grep -q 'Geheimnissen' "$D/out.txt" && ok "rc 3, nichts hochgeladen" || fehl "rc $rc"
printf '{"fest": {"%s": {"ordner": true}}}\n' "$D/fest/ordner" > "$D/stand/aussen.json"
echo "I herrichten.py"
H=$D/hr; mkdir -p "$H/q/sub" "$H/pk"; echo eins > "$H/q/a.txt"; ln -s a.txt "$H/q/l"; touch -d '2020-01-02 03:04:05.123456789' "$H/q/a.txt"
python3 -I - "$H" <<'EOF'
import os, json, sys
H = sys.argv[1]; st = os.lstat(H + "/q/a.txt")
E = [dict(p=H + "/q/a.txt", t="f", s=st.st_size, m=st.st_mtime_ns), dict(p=H + "/q/l", t="l", s=0, m=os.lstat(H + "/q/l").st_mtime_ns, z="a.txt"),
     dict(p=H + "/q/sub/att.bin", t="a", s=5000, m=1600000000123456789, x=1),
     dict(p=H + "/lokal/gross.bin", t="f", s=7, m=1600000000000000001, v="_pod_wurzel/gross.bin")]   # grosse Datei direkt aufs Volume, herrichten kopiert an Ort
os.makedirs(H + "/vol/_pod_wurzel"); open(H + "/vol/_pod_wurzel/gross.bin", "w").write("1234567")
open(H + "/m.jsonl", "w").write("".join(json.dumps(e) + "\n" for e in E)); json.dump({"sys_ersetzen": []}, open(H + "/k.json", "w"))
EOF
tar --format=posix -C / -cf "$H/pk/vol_1.tar" "${H#/}/q/a.txt" "${H#/}/q/l" && rm -rf "$H/q"
python3 -I "$HIER/pod_kk/herrichten.py" --manifest "$H/m.jsonl" --kopf "$H/k.json" --pakete "$H/pk" --bericht "$H/b.json" --attrappen "$H/att.txt" --vol "$H/vol" > "$H/o.txt" 2>&1; rc=$?
m=$(stat -c %Y.%y "$H/q/a.txt" 2>/dev/null | grep -o '03:04:05.123456789')
[ "$rc" = 0 ] && [ -n "$m" ] && [ "$(readlink "$H/q/l")" = a.txt ] && [ "$(stat -c %s "$H/q/sub/att.bin")" = 5000 ] && [ ! -f "$H/pk/vol_1.tar" ] \
  && grep -q att.bin "$H/att.txt" && ok "ausgepackt, mtime ns, Verknuepfung, Attrappe 5000 B, vol-Paket geloescht" || fehl "rc $rc $(cat "$H/o.txt")"
[ "$(cat "$H/lokal/gross.bin" 2>/dev/null)" = 1234567 ] && [ "$(stat -c %Y "$H/lokal/gross.bin")" = 1600000000 ] && ok "grosse Datei vom Volume an Ort kopiert + mtime" || fehl "Direkt-Kopie fehlt"
rm "$H/q/a.txt"; python3 -I "$HIER/pod_kk/herrichten.py" --manifest "$H/m.jsonl" --kopf "$H/k.json" --pakete "$H/pk" --bericht "$H/b.json" --attrappen "$H/att.txt" --vol "$H/vol" > "$H/o.txt" 2>&1
[ $? = 5 ] && grep -q 'FEHLT 1' "$H/o.txt" && ok "fehlende echte Datei -> rc 5 + Liste" || fehl "fehlende Datei nicht gemeldet: $(cat "$H/o.txt")"
echo "I2 herrichten --umlenken (Volume unter /vol, /media/oem lokal: MooseFS kappt mtime auf Sekunden, 08.12. Huelle OFFEN)"
U=$D/u; mkdir -p "$U/m/x" "$U/vol" "$U/pk"; echo f > "$U/m/x/f.txt"; echo g > "$U/m/x/g.txt"; ln -s "$U/m/x" "$U/m/lk"; touch -d '2020-01-02 03:04:05.987654321' "$U/m/x/f.txt" "$U/m/x/g.txt"; chmod 755 "$U/m/x/f.txt"
python3 -I - "$U" <<'EOF'
import os, json, sys
U = sys.argv[1]; m = os.lstat(U + "/m/x/f.txt").st_mtime_ns
E = [dict(p=U + "/m/x/f.txt", t="f", s=2, m=m, v="x/f.txt"), dict(p=U + "/m/lk/g.txt", t="f", s=2, m=m, v="lk/g.txt"),
     dict(p=U + "/m/lk", t="l", s=0, m=m, z=U + "/m/x", v="lk"),
     dict(p=U + "/m/lk/tief/nl", t="l", s=0, m=m, z="../f.txt", v="lk/tief/nl")]   # Link hinter haengendem Link (08.12. seiten_nachholen)
open(U + "/m.jsonl", "w").write("".join(json.dumps(e) + "\n" for e in E)); json.dump({"sys_ersetzen": []}, open(U + "/k.json", "w"))
EOF
tar --format=posix --no-recursion -C / -cf "$U/pk/vol_1.tar" "${U#/}/m/x" "${U#/}/m/x/f.txt" "${U#/}/m/lk" "${U#/}/m/lk/g.txt" && rm -rf "$U/m"
python3 -I "$HIER/pod_kk/herrichten.py" --manifest "$U/m.jsonl" --kopf "$U/k.json" --pakete "$U/pk" --bericht "$U/b.json" --attrappen "$U/att.txt" --vol "$U/vol" --umlenken "$U/m" > "$U/o.txt" 2>&1; rc=$?
[ "$rc" = 0 ] && [ -f "$U/vol/x/f.txt" ] && [ -f "$U/vol/x/g.txt" ] && [ "$(stat -c %.9Y "$U/m/x/f.txt")" = "$(stat -c %.9Y "$U/m/lk/g.txt")" ] \
  && stat -c %y "$U/m/x/f.txt" | grep -q '05.987654321' && [ ! -d "$U/m/x" -o -f "$U/m/x/f.txt" ] && [ ! -f "$U/pk/vol_1.tar" ] \
  && [ "$(readlink "$U/m/x/tief/nl")" = ../f.txt ] && [ "$(stat -c %.9Y "$U/m/x/tief/nl")" = "$(stat -c %.9Y "$U/m/x/f.txt")" ] \
  && [ "$(stat -c %a "$U/m/x/f.txt")" = 755 ] \
  && ok "vol-Paket aufs Volume (auch durch Link), lokale Kopie mit mtime ns + Modus 755 (08.12. git: tools/*.sh geaendert), Link hinter Link mit mtime ns" || fehl "rc $rc $(tail -3 "$U/o.txt" | tr '\n' ' ')"
grep -q '^export RCPARK_DATEN=\$VOLM' "$HIER/pod_kk/pod_lauf.sh" && ok "pod_lauf: Datenplatten-Pruefung auf Einhaengepunkt (08.12. ABBRUCH rc 2)" || fehl "RCPARK_DATEN fehlt in pod_lauf.sh"
echo "J spur_pruefen.py"
S=$D/sp; mkdir -p "$S"; echo "/x/att1" > "$S/att.txt"; echo "/x/att2" >> "$S/att.txt"
cat > "$S/spur.txt" <<'EOF'
100 openat(AT_FDCWD, "/x/att1", O_RDONLY|O_CLOEXEC <unfinished ...>
101 openat(AT_FDCWD, "/x/att2", O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0666) = 4</x/att2>
100 <... openat resumed>) = 3</x/att1>
102 openat(AT_FDCWD, "/media/oem/fehlt.json", O_RDONLY) = -1 ENOENT (No such file or directory)
EOF
python3 -I "$HIER/pod_kk/spur_pruefen.py" "$S/spur.txt" --attrappen "$S/att.txt" --aus "$S/r.json" > /dev/null; rc=$?
python3 -I -c "import json,sys; r=json.load(open(sys.argv[1])); sys.exit(0 if r['attrappe_gelesen']==['/x/att1'] and r['enoent']==['/media/oem/fehlt.json'] else 1)" "$S/r.json" \
  && [ "$rc" = 6 ] && ok "att1 gelesen (resumed) = rc 6, att2 nur geschrieben, ENOENT erfasst" || fehl "rc $rc $(cat "$S/r.json")"
echo "Y Auspacken: Pfad ueber Verzeichnis-Link = harter Link auf sich selbst (08.12. CPU-Probe, tar rc 2)"
L=$D/hl; mkdir -p "$L/b" "$L/lg"; echo x > "$L/b/f.jpg"; ln -s "$L/b" "$L/lg/b"
printf '%s\0' "${L#/}/b" "${L#/}/b/f.jpg" "${L#/}/lg" "${L#/}/lg/b" "${L#/}/lg/b/f.jpg" | tar --format=posix --no-recursion --null -C / -cf "$D/hl.tar" -T -; rm -rf "$L"
R=$(python3 -I -c "import sys; sys.path.insert(0, sys.argv[3]); import herrichten as H; print(H.auspacken(sys.argv[1], sys.argv[2], False)[1])" "$D" hl.tar "$HIER/pod_kk" 2>&1 | tail -1)
[ "$R" = None ] && [ -f "$L/lg/b/f.jpg" ] && ok "harter Selbst-Link toleriert, Datei da" || fehl "Auspacken: $R"
# Link im Paket, auf dem Volume aber schon ein echter Ordner gleichen Namens (torch_geteilt/site/triton, 'File exists')
mkdir -p "$L/ziel"; echo y > "$L/ziel/g.txt"; ln -s "$L/ziel" "$L/tr"
printf '%s\0' "${L#/}/tr" | tar --format=posix --no-recursion --null -C / -cf "$D/hl2.tar" -T -; rm "$L/tr"; mkdir -p "$L/tr"; echo alt > "$L/tr/g.txt"
R=$(python3 -I -c "import sys; sys.path.insert(0, sys.argv[3]); import herrichten as H; print(H.auspacken(sys.argv[1], sys.argv[2], False)[1])" "$D" hl2.tar "$HIER/pod_kk" 2>&1 | tail -1)
[ "$R" = None ] && [ -L "$L/tr" ] && [ "$(cat "$L/tr/g.txt")" = y ] && ok "Link ersetzt echten Ordner gleichen Namens" || fehl "Link/Ordner: $R"
echo "X Fotoordner (08.12. PREFLIGHT ROT: fotos_dir tote Verknuepfung)"
head -c 2000000 /dev/zero > "$D/fest/fotoziel.jpg"; ln -s "$D/fest/fotoziel.jpg" "$D/fotos_live/f1.jpg"
mkdir -p "$D/fotos_quelle"; head -c 1500000 /dev/zero > "$D/fest/quellziel.jpg"; ln -s "$D/fest/quellziel.jpg" "$D/fotos_quelle/q1.jpg"
ln -s "$D/fotos_quelle" "$D/fotos_zwischen"; ln -s "$D/fotos_zwischen" "$D/fotos_a"   # Kette a -> zwischen -> quelle (Lauf 6)
printf '{"fotos_dir_quelle": "%s"}\n' "$D/fotos_a" > "$D/stand/repo/modelle/z/objekt.json"
RCPARK_POD_VENVS="" RCPARK_POD_SYS="" python3 -I "$HIER/pod_kk/manifest.py" --stand "$D/stand" --repo "$D/repo" --aus "$D/mf" > /dev/null 2>&1
grep -q "\"p\": \"$D/fest/fotoziel.jpg\", \"t\": \"f\"" "$D/mf/manifest.jsonl" && grep -q "\"p\": \"$D/fotos_live/f1.jpg\", \"t\": \"l\"" "$D/mf/manifest.jsonl" \
  && grep -q "\"p\": \"$D/fest/quellziel.jpg\", \"t\": \"f\"" "$D/mf/manifest.jsonl" \
  && grep -q "\"p\": \"$D/fotos_zwischen\", \"t\": \"l\"" "$D/mf/manifest.jsonl" \
  && ok "Fotoordner (daten/fotos + objekt.json fotos_dir*, Linkketten): Verknuepfung + Ziel echt" || fehl "Fotoordner fehlt im Manifest: $(grep -c fotos_live "$D/mf/manifest.jsonl")"
echo "Z kein Leck (08.12.: tee + Waechter-sleep blieben je Lauf stundenlang haengen)"
sleep 1; n=$(ls -l /proc/[0-9]*/fd 2>/dev/null | grep -c "$D/w/_pod\|$D/out.txt")
[ "$n" = 0 ] && ok "keine Prozesse mehr an Log/Ausgabe der Testlaeufe" || fehl "$n offene Deskriptoren (tee/sleep haengen)"
echo "test_pod_kurzkette: $([ $F = 0 ] && echo OK || echo "$F FEHLER")"; exit $F
