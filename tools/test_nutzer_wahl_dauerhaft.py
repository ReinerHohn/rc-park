#!/usr/bin/env python3
"""test_nutzer_wahl_dauerhaft.py - Nutzerwahl (Klickseite) gilt ohne Umgebungsvariable und lehnt bei geaendertem Foto laut ab (15.12.2026, P-D, tools/nutzer_wahl.py).
Anlass: kurz_20261215_124004/115946 ohne ANSCHLUSSDACH_ECKEN_WAHL -> Ecken-Wahl still verloren, Treppenturm-Anschlussdach fehlte (rc 3).
W1 versionierte Datei <od>/wahlen/anschlussdach_ecken.json wird OHNE Umgebung gelesen (alter Stand: None = rot).
W2 Foto-Hash geaendert -> SystemExit mit 'ABGELEHNT' (nie still).  W3 Klick-Foto fehlt -> SystemExit.  W4 ANSCHLUSSDACH_ECKEN_WAHL=0 schaltet ab.
W5 wahl_vorhanden(od) schaltet die Ecken-Stufe in anschlussdach_mass ein; Kamera-Hash anders = nur WARNUNG.
W6 Klasse (Quelltext): jede Klick-Wahl (Datei mit foto_sha256 + Umgebungsvariable *_WAHL) liest ueber tools/nutzer_wahl.py ODER steht in OFFEN mit Grund.
W7 die versionierte Wahl des Schwabentors ist gueltig (Format, 3 Ecken gewaehlt, < 1 MB). W9 dasselbe fuer die Uhr-Ziffern-Wahl. Synthetisch, < 2 s. rc 0 gruen."""
import glob, hashlib, json, os, re, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import anschlussdach_ecken as AE, nutzer_wahl as NW

# Klick-Wahlen, die NOCH an einer Umgebungsvariable haengen (Standard AUS): Liste statt still. Entfernen, sobald ueber nutzer_wahl.pfad_waehlen gelesen.
OFFEN = {"form_wahl_lesen.py": "RCPARK_FORM_WAHL (Formwahl Traufe/Umgang/Durchfahrt D5): noch nicht vom Nutzer abgenommen, Wahl liegt nur unter /media/oem/rcdaten/tmp",
         "durchfahrt_innen_fotos.py": "RCPARK_FORM_WAHL (wie form_wahl_lesen.py)"}
fehler = []
def pruefe(b, t):
    print(("ok   " if b else "ROT  ") + t)
    if not b: fehler.append(t)

sha = lambda b: hashlib.sha256(b).hexdigest()
for v in ("ANSCHLUSSDACH_ECKEN_WAHL", "ANSCHLUSSDACH_ECKEN"): os.environ.pop(v, None)
with tempfile.TemporaryDirectory() as t:
    od = os.path.join(t, "modelle", "obj"); fd = os.path.join(t, "fotos"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(fd); os.makedirs(os.path.join(od, "wahlen"))
    foto = b"\xff\xd8 foto R"; open(os.path.join(fd, "IMG_R.jpg"), "wb").write(foto)
    kam = json.dumps({"kamera": {"fx": 1000}}).encode(); open(os.path.join(od, "messprotokoll", "K-IMG_R.json"), "wb").write(kam)
    W = dict(quelle=dict(werkzeug="tools/ecken_wahl_zusammen.py", format="ecken_wahl_v1"), ecken=dict(R=dict(punkt=[1.7, 10.0, 10.2], gewaehlt=True, kandidat=1,
             klicks=[dict(foto="IMG_R", pixel_orig=[10, 20], foto_sha256=sha(foto), kamera_sha256=sha(kam))])), keine_wahl=[])
    wp = os.path.join(od, "wahlen", "anschlussdach_ecken.json"); json.dump(W, open(wp, "w"))
    log = []; d = AE.wahl_laden(None, od=od, fd=fd, log=log.append)
    pruefe(d is not None and d["ecken"]["R"]["punkt"] == [1.7, 10.0, 10.2], "W1 versionierte Wahl ohne Umgebungsvariable gelesen")
    pruefe(any("ECKEN-WAHL QUELLE: versioniert" in z for z in log), "W1 Log nennt Herkunft 'versioniert'")
    pruefe(AE.wahl_vorhanden(od), "W5 wahl_vorhanden(od) -> Ecken-Stufe an")
    os.environ["ANSCHLUSSDACH_ECKEN_WAHL"] = "0"; pruefe(AE.wahl_laden(None, od=od, fd=fd, log=log.append) is None and not AE.wahl_vorhanden(od), "W4 ANSCHLUSSDACH_ECKEN_WAHL=0 schaltet ab"); del os.environ["ANSCHLUSSDACH_ECKEN_WAHL"]
    open(os.path.join(od, "messprotokoll", "K-IMG_R.json"), "w").write(json.dumps({"kamera": {"fx": 1001}})); log = []
    pruefe(AE.wahl_laden(None, od=od, fd=fd, log=log.append) is not None and any("WARNUNG" in z and "Kamera" in z for z in log), "W5 Kamera-Hash anders -> laute WARNUNG, Wahl bleibt")
    open(os.path.join(fd, "IMG_R.jpg"), "wb").write(foto + b"x")
    try: AE.wahl_laden(None, od=od, fd=fd, log=log.append); pruefe(False, "W2 Foto-Hash geaendert -> laut abgelehnt")
    except SystemExit as x: pruefe("ABGELEHNT" in str(x) and "IMG_R" in str(x), "W2 Foto-Hash geaendert -> laut abgelehnt (SystemExit)")
    os.remove(os.path.join(fd, "IMG_R.jpg"))
    try: AE.wahl_laden(None, od=od, fd=fd, log=log.append); pruefe(False, "W3 Klick-Foto fehlt -> laut abgelehnt")
    except SystemExit as x: pruefe("nicht gefunden" in str(x), "W3 Klick-Foto fehlt -> laut abgelehnt (SystemExit)")
    pruefe(AE.wahl_laden(None, od=os.path.join(t, "leer"), fd=fd) is None, "W1 ohne Datei und ohne Umgebung -> None (wie bisher)")

# W6 Klasse: Klick-Wahl an Umgebungsvariable ohne nutzer_wahl. 15.12. abends: auch wenn die Variable in einer ANDEREN Datei gelesen wird als die Klickdaten
# (Luecke: bauteile.py las RCPARK_UHR_ZIFFERN_WAHL, foto_sha256 stand in uhr_ziffern_klick.py -> der Detektor sah es nicht)
for p in sorted(glob.glob(os.path.join(H, "*.py"))):
    n = os.path.basename(p)
    if n.startswith("test_") or n == "nutzer_wahl.py": continue
    s = open(p, encoding="utf-8", errors="replace").read()
    env_ = re.search(r"""environ(\.get\(|\[)\s*["'][A-Z_]*_WAHL["']""", s)
    if not env_ and ("foto_sha256" not in s or not re.search(r"""SCHALTER\s*=\s*["'][A-Z_]*_WAHL["']""", s)): continue
    pruefe("nutzer_wahl" in s or n in OFFEN, f"W6 {n}: Klick-Wahl liest ueber nutzer_wahl" + (f" (OFFEN: {OFFEN[n]})" if n in OFFEN else ""))

# W7 reale versionierte Wahl
R = os.path.join(os.path.dirname(H), "modelle", "schwabentor-1122", "wahlen", "anschlussdach_ecken.json")
if os.path.exists(R):
    d = json.load(open(R)); g = sorted(k for k, w in d["ecken"].items() if w.get("gewaehlt") is True and len(w.get("punkt") or []) == 3)
    pruefe(os.path.getsize(R) < 1 << 20 and g == ["B", "L", "R"] and all(k.get("foto_sha256") for w in d["ecken"].values() for k in w["klicks"]), f"W7 Schwabentor-Wahl gueltig (Ecken {g}, {os.path.getsize(R)} B)")
else: pruefe(False, "W7 modelle/schwabentor-1122/wahlen/anschlussdach_ecken.json fehlt")
# W9 versionierte Uhr-Ziffern-Wahl des Schwabentors (Export der Klickseite, uhr_ziffern_wahl_v1): Format, Fotobezug, < 1 MB
R = os.path.join(os.path.dirname(H), "modelle", "schwabentor-1122", "wahlen", "uhr_ziffern.json")
if os.path.exists(R):
    d = json.load(open(R)); f_ = [f for u in d.get("uhren") or [] for f in u.get("fotos") or []]
    pruefe(os.path.getsize(R) < 1 << 20 and d.get("schema") == "uhr_ziffern_wahl_v1" and f_ and all(f.get("foto_sha256") for f in f_) and all(u.get("bestaetigt") or u.get("klicks") for u in d["uhren"]),
          f"W9 Uhr-Ziffern-Wahl gueltig ({len(d['uhren'])} Uhren, {len(f_)} Fotos mit Hash)")
else: pruefe(False, "W9 modelle/schwabentor-1122/wahlen/uhr_ziffern.json fehlt")
# W8 Kurzkette/Teilbau-Kopie: modelle/<ziel> kommt aus dem eingefrorenen Stand - die versionierte Wahl muss aus dem CODE-Stand ueberlagert werden
# (kurz_20261215_151747: Ordner fehlte in der Kopie, Anschlussdach rc 3 ohne ECKEN-WAHL)
import bauteil_schleife as BS
with tempfile.TemporaryDirectory() as t:
    code = os.path.join(t, "code"); os.makedirs(os.path.join(code, "tools")); os.makedirs(os.path.join(code, "modelle", "obj", "wahlen"))
    open(os.path.join(code, "modelle", "obj", "wahlen", "anschlussdach_ecken.json"), "w").write("{}")
    R = os.path.join(t, "kopie"); os.makedirs(os.path.join(R, "modelle", "obj", "wahlen")); open(os.path.join(R, "modelle", "obj", "wahlen", "alt.json"), "w").write("{}")
    n = BS.wahlen_ueberlagern(R, "obj", os.path.join(code, "tools"), log=lambda z: None)
    pruefe(n == ["anschlussdach_ecken.json"] and not os.path.exists(os.path.join(R, "modelle", "obj", "wahlen", "alt.json")), "W8 Kopie bekommt die Wahlen des Code-Stands (Stand-Ordner ersetzt)")
    pruefe("wahlen_ueberlagern(R, ziel, code_tools)" in open(os.path.join(H, "bauteil_schleife.py")).read(), "W8 ueberlagerung ruft wahlen_ueberlagern")
print("TEST NUTZERWAHL DAUERHAFT:", "GRUEN" if not fehler else f"ROT ({len(fehler)})"); sys.exit(1 if fehler else 0)
