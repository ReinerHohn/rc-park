#!/bin/bash
# messplan_kamerawahl_zusatz.sh - Messplan Kamerawahl der Kantenstufe (28.11.2026): Zusatzfoto-Anteil und Platzzahl im A/B-Vergleich.
# NUR STARTEN, WENN DIE MASCHINE FREI IST (kein Kettenlauf; GPU fuer stabil_alle + Sweep). Je Variante ~0,5-3 min (Kantenstufe lokal 33 s + neue Stabilkarten).
#   A  Standard (--max_fotos 80, Anteil 0)        B  Anteil 0,2 (80)        C  Anteil 0,3 (80)
#   D  Standard mit --max_fotos 160               E  160 mit Anteil 0,2
#   F  --rang wand (80)                           G  --rang wand + Anteil 0,2 (80)    H  --rang wand mit 160 Plaetzen   (29.11.: Wandabdeckung statt Sichtanteil)
# Jede Variante: eigener Ordner $BASIS/<V>/ (nie das gemeinsame kanten/ ueberschreiben), eingefrorene Eingaben (Messkoerper, STL, Ausrichtung) in $BASIS/eingabe/,
# Stabilkarten vorhandener Fotos als harte Links aus kanten/stabil (stabil_alle ueberspringt vorhandene; neue werden nur im Variantenordner geschrieben),
# Objekt-Kopie mit absolutem STL-Pfad -> audit-Bild landet in $BASIS/<V>/audit/ (nicht im Hauptordner modelle/).
# Messung je Variante: Laufzeit + max. RSS (/usr/bin/time -v), VRAM-Spitze (nvidia-smi alle 0,5 s), aus kanten_bericht: Praezision, Recall, F1, Sweep-Punkte,
# gewaehlt_je_quelle, zusatz_*. Danach Vergleich: tools/py -c ... (Ende dieses Skripts) + Bilder $BASIS/<V>/audit/kanten3d_<V>.png nebeneinander ansehen.
# Aufruf (aus dem Code-Ordner mit dem neuen kantenstufe.py):  tools/job_start.sh messplan-kamerawahl LOG bash tools/messplan_kamerawahl_zusatz.sh [VARIANTEN]
#   VARIANTEN Standard "A B C D E"; nur Vergleich: NUR_AUSWERTEN=1 bash tools/messplan_kamerawahl_zusatz.sh
# Verwandt: tools/kantenstufe.py (--zusatz_anteil, waehlen_zusatz, --rang wand / waehlen_wand), tools/test_kantenstufe_rang_wand.py, tools/test_kantenstufe_zusatzanteil.py (synthetischer Waechter), tools/gesamtkette.py (kanten_mit_zusatz).
# Vorlaeufer: keiner (Messskript sicht_zusatz.py im Scratchpad 28.11.: Sichtanteil/Abstand/Rang je Kamera).
# ANNAHME: Bilder = kanten/zusatz/bilder und Ausrichtung = kanten/zusatz/ausrichtung_mit_zusatz.json (wie Kettenlauf 1128e, Logzeile 4 abgeschnitten).
set -u
cd "$(dirname "$0")/.."
OBJ=${OBJ:-schwabentor-1122}
HAUPT=${HAUPT:-/home/oem/git/rc-park}
KD=${KD:-/media/oem/scan/rc-park_daten/$OBJ/kanten}
BASIS=${BASIS:-/media/oem/scan/rc-park_daten/$OBJ/messplan_kamerawahl_1128}
WOLKE=${WOLKE:-$HAUPT/modelle/$OBJ/sfm/punkte_modell_$OBJ.npy}
PY=/media/oem/scan/venv-seg/bin/python
VAR=${1:-"A B C D E F G H"}
E=$BASIS/eingabe; mkdir -p "$E"
if [ -z "${NUR_AUSWERTEN:-}" ]; then
  [ -f "$E/messkoerper.stl" ] || cp "$KD/messkoerper.stl" "$E/"
  [ -f "$E/ausrichtung.json" ] || cp "$KD/zusatz/ausrichtung_mit_zusatz.json" "$E/ausrichtung.json"
  STLR=$($PY -I -c "import json,sys;print(json.load(open(sys.argv[1]))['stl'])" "$HAUPT/modelle/$OBJ/objekt.json")
  [ -f "$E/modell.stl" ] || cp "$HAUPT/$STLR" "$E/modell.stl"
  for V in $VAR; do
    RG=sicht
    case $V in A) N=80; Z=0;; B) N=80; Z=0.2;; C) N=80; Z=0.3;; D) N=160; Z=0;; E) N=160; Z=0.2;;
               F) N=80; Z=0; RG=wand;; G) N=80; Z=0.2; RG=wand;; H) N=160; Z=0; RG=wand;; *) echo "unbekannte Variante $V"; continue;; esac
    O=$BASIS/$V; mkdir -p "$O/stabil"
    $PY -I -c "import json,sys;o=json.load(open(sys.argv[1]));o['stl']=sys.argv[2];json.dump(o,open(sys.argv[3],'w'),indent=1,ensure_ascii=False)" "$HAUPT/modelle/$OBJ/objekt.json" "$E/modell.stl" "$O/objekt.json"
    cp -aln "$KD/stabil/." "$O/stabil/" 2>/dev/null                 # harte Links, nur fehlende
    (nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -lms 500 > "$O/vram.txt" 2>/dev/null) & NV=$!
    /usr/bin/time -v -o "$O/zeit.txt" $PY -u -I tools/kantenstufe.py "$O/objekt.json" --ausrichtung "$E/ausrichtung.json" --bilder "$KD/zusatz/bilder" --aus "$O" \
        --messkoerper "$E/messkoerper.stl" --max_fotos $N --zusatz_anteil $Z --rang $RG --name "_$V" $( [ -f "$WOLKE" ] && echo --wolke "$WOLKE" ) > "$O/lauf.log" 2>&1
    echo "Variante $V rc=$?"; kill $NV 2>/dev/null
  done
fi
$PY -I - "$BASIS" $VAR <<'EOF'
import json, os, re, sys
b = sys.argv[1]
for v in sys.argv[2:]:
    p = os.path.join(b, v, f"kanten_bericht_{v}.json")
    if not os.path.exists(p): print(f"{v}: kein Bericht"); continue
    r = json.load(open(p)); z = open(os.path.join(b, v, "zeit.txt")).read() if os.path.exists(os.path.join(b, v, "zeit.txt")) else ""
    t = re.search(r"Elapsed.*?: (\S+)", z); m = re.search(r"Maximum resident set size \(kbytes\): (\d+)", z)
    vr = [int(x) for x in open(os.path.join(b, v, "vram.txt")).read().split() if x.isdigit()] if os.path.exists(os.path.join(b, v, "vram.txt")) else []
    print(f"{v}: gewaehlt {r.get('gewaehlt')} je Quelle {r.get('gewaehlt_je_quelle')}; Praezision {r.get('praezision')} Recall {r.get('recall')} F1 {r.get('f1')}; "
          f"Sweep-Punkte {r.get('sweep_punkte')}; Zeit {t.group(1) if t else '?'}; RSS {int(m.group(1)) // 1024 if m else '?'} MB; VRAM-Spitze {max(vr) if vr else '?'} MiB; "
          f"Zusatz reserviert {r.get('zusatz_reserviert_gewaehlt', '-')}/{r.get('zusatz_plaetze', '-')}; Rang {r.get('rang', 'sicht')} (Wahl {r.get('wahl_s', '-')} s, zweiseitig {r.get('zweiseitig', '-')}); Bild {os.path.join(b, v, 'audit', f'kanten3d_{v}.png')}")
EOF
