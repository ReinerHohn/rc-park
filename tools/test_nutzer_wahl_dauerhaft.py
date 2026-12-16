#!/usr/bin/env python3
"""test_nutzer_wahl_dauerhaft.py - Nutzerwahl (Klickseite) gilt ohne Umgebungsvariable und lehnt bei geaendertem Foto laut ab (15.12.2026, P-D, tools/nutzer_wahl.py).
Anlass: kurz_20261215_124004/115946 ohne ANSCHLUSSDACH_ECKEN_WAHL -> Ecken-Wahl still verloren, Treppenturm-Anschlussdach fehlte (rc 3).
W1 versionierte Datei <od>/wahlen/anschlussdach_ecken.json wird OHNE Umgebung gelesen (alter Stand: None = rot).
W2 Foto-Hash geaendert -> SystemExit mit 'ABGELEHNT' (nie still).  W3 Klick-Foto fehlt -> SystemExit.  W4 ANSCHLUSSDACH_ECKEN_WAHL=0 schaltet ab.
W5 wahl_vorhanden(od) schaltet die Ecken-Stufe in anschlussdach_mass ein; Kamera-Hash anders = nur WARNUNG.
W6 Klasse (Quelltext): jede Klick-Wahl (Datei mit foto_sha256 + Umgebungsvariable *_WAHL) liest ueber tools/nutzer_wahl.py ODER steht in OFFEN mit Grund.
W7 die versionierte Wahl des Schwabentors ist gueltig (Format, 3 Ecken gewaehlt, < 1 MB).
W9 (16.12.2026, P-D) Formwahl RCPARK_FORM_WAHL ebenso: <od>/wahlen/form_wahl.json ohne Umgebung gelesen, =0 schaltet ab, Foto-Hash anders -> laut.
   Anlass: kurz_20261215_170753 mit RCPARK_FORM_WAHL=D5 Finder 51,478, Laeufe ohne Schalter 54,30/54,59 (Wahl still verloren).
W10 Schwabentor-Formwahl: Durchfahrt D5 (seite 177fc621e6d6), Innenwaende u -2,30/+2,848, Decke 7,313 = Bestand (NICHT D5h 8,795, Nutzer 15.12.).
W11 Quelltext: Traufe/Umgang/Durchfahrt rufen wahl_laden MIT Objektordner (sonst greift die versionierte Datei nie).
W12 Klasse 2/10 (unsichtbare Schalter): kette_codestand.schalter() sammelt RCPARK_*/OHNE_*/*_WAHL; preflight stempelt + druckt 'SCHALTER DES LAUFS',
    kurzkette schreibt sie in den Log-Kopf und kurzkette_ergebnis.json (Feld 'schalter'). Synthetisch, < 2 s. rc 0 gruen."""
import glob, hashlib, json, os, re, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import anschlussdach_ecken as AE, nutzer_wahl as NW

# Klick-Wahlen, die NOCH an einer Umgebungsvariable haengen (Standard AUS): Liste statt still. Entfernen, sobald ueber nutzer_wahl.pfad_waehlen gelesen.
OFFEN = {"uhr_ziffern_klick.py": "RCPARK_UHR_ZIFFERN_WAHL (Uhr-Ziffern P-N): nicht uebernommen (gepaart Rueckschritt mit Relief)"}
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

# W6 Klasse: Klick-Wahl an Umgebungsvariable ohne nutzer_wahl
for p in sorted(glob.glob(os.path.join(H, "*.py"))):
    n = os.path.basename(p)
    if n.startswith("test_") or n == "nutzer_wahl.py": continue
    s = open(p, encoding="utf-8", errors="replace").read()
    if "foto_sha256" not in s or not re.search(r"""(environ\.get\(\s*["'][A-Z_]*_WAHL["']|SCHALTER\s*=\s*["'][A-Z_]*_WAHL["'])""", s): continue
    pruefe("nutzer_wahl" in s or n in OFFEN, f"W6 {n}: Klick-Wahl liest ueber nutzer_wahl" + (f" (OFFEN: {OFFEN[n]})" if n in OFFEN else ""))

# W7 reale versionierte Wahl
R = os.path.join(os.path.dirname(H), "modelle", "schwabentor-1122", "wahlen", "anschlussdach_ecken.json")
if os.path.exists(R):
    d = json.load(open(R)); g = sorted(k for k, w in d["ecken"].items() if w.get("gewaehlt") is True and len(w.get("punkt") or []) == 3)
    pruefe(os.path.getsize(R) < 1 << 20 and g == ["B", "L", "R"] and all(k.get("foto_sha256") for w in d["ecken"].values() for k in w["klicks"]), f"W7 Schwabentor-Wahl gueltig (Ecken {g}, {os.path.getsize(R)} B)")
else: pruefe(False, "W7 modelle/schwabentor-1122/wahlen/anschlussdach_ecken.json fehlt")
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
# W9 Formwahl versioniert
import form_wahl_lesen as FW
os.environ.pop(FW.SCHALTER, None)
with tempfile.TemporaryDirectory() as t:
    od = os.path.join(t, "modelle", "obj"); fd = os.path.join(t, "fotos"); os.makedirs(os.path.join(od, "wahlen")); os.makedirs(fd)
    foto = b"\xff\xd8 foto D"; open(os.path.join(fd, "IMG_D.jpg"), "wb").write(foto)
    G = dict(quelle=dict(seite_id="s1", format="form_wahl_v1"), bauteile=dict(durchfahrt=dict(variante="D5", gewaehlt=True,
             parameter=dict(fid="f00", art="flach", decke=7.313, stirn_vorn=0.75, waende=dict(links=-2.3, rechts=2.848)),
             klicks=[dict(foto="IMG_D", foto_sha256=sha(foto), variante="D5")])))
    json.dump(G, open(os.path.join(od, "wahlen", getattr(FW, "WAHL_ART", "form_wahl") + ".json"), "w"))
    log = []
    try: d = FW.wahl_laden(od=od, fd=fd, log=log.append)
    except TypeError: d = None
    pruefe(d is not None and d["bauteile"]["durchfahrt"]["variante"] == "D5", "W9 Formwahl: versionierte wahlen/form_wahl.json ohne RCPARK_FORM_WAHL gelesen")
    pruefe(any("FORM-WAHL QUELLE: versioniert" in z for z in log), "W9 Log nennt Herkunft 'versioniert'")
    pruefe(FW.wahl_laden(None) is None, "W9 ohne Objektordner und ohne Umgebung -> None (Attrappen-Tests unberuehrt)")
    os.environ[FW.SCHALTER] = "0"
    try: pruefe(FW.wahl_laden(od=od, fd=fd, log=log.append) is None, "W9 RCPARK_FORM_WAHL=0 schaltet ab")
    except TypeError: pruefe(False, "W9 RCPARK_FORM_WAHL=0 schaltet ab")
    finally: del os.environ[FW.SCHALTER]
    open(os.path.join(fd, "IMG_D.jpg"), "wb").write(foto + b"x")
    try: FW.wahl_laden(od=od, fd=fd, log=log.append); pruefe(False, "W9 Foto-Hash geaendert -> laut abgelehnt")
    except SystemExit as x: pruefe("ABGELEHNT" in str(x), "W9 Foto-Hash geaendert -> laut abgelehnt (SystemExit)")
    except TypeError: pruefe(False, "W9 Foto-Hash geaendert -> laut abgelehnt")

# W10 reale Formwahl des Schwabentors
R = os.path.join(os.path.dirname(H), "modelle", "schwabentor-1122", "wahlen", "form_wahl.json")
if os.path.exists(R):
    d = json.load(open(R)); e = (d.get("bauteile") or {}).get("durchfahrt") or {}; p = e.get("parameter") or {}; wd = p.get("waende") or {}
    pruefe(os.path.getsize(R) < 1 << 20 and e.get("variante") == "D5" and e.get("gewaehlt") is True and (d.get("quelle") or {}).get("seite_id") == "177fc621e6d6"
           and abs(wd.get("links", 9) + 2.30) < 1e-6 and abs(wd.get("rechts", 9) - 2.848) < 1e-6 and all(k.get("foto_sha256") for k in e.get("klicks") or [{}]),
           f"W10 Schwabentor-Formwahl D5, Innenwaende {wd}")
    pruefe(p.get("decke") == 7.313, f"W10 Decke bleibt Bestand 7,313 (nicht D5h 8,795; ist {p.get('decke')})")
else: pruefe(False, "W10 modelle/schwabentor-1122/wahlen/form_wahl.json fehlt")

# W11 Quelltext: Stufen geben den Objektordner mit
for n in ("traufe_aus_fotos.py", "umgang_aus_fotos.py", "durchfahrt_innen_fotos.py"):
    s = open(os.path.join(H, n)).read()
    pruefe("wahl_laden(od=" in s and "wahl_laden()" not in s, f"W11 {n}: FW.wahl_laden(od=...) statt nur Umgebung")

# W12 Schalter des Laufs sichtbar
import kette_codestand as KC
sw = getattr(KC, "schalter", None)
pruefe(sw is not None and sw({"RCPARK_FORM_WAHL": "/x.json", "OHNE_LINIEN": "1", "ANSCHLUSSDACH_ECKEN_WAHL": "0", "HOME": "/h", "PATH": "/b"})
       == {"ANSCHLUSSDACH_ECKEN_WAHL": "0", "OHNE_LINIEN": "1", "RCPARK_FORM_WAHL": "/x.json"}, "W12 schalter(): RCPARK_*/OHNE_*/*_WAHL, sonst nichts")
s = open(os.path.join(H, "kette_codestand.py")).read(); k = open(os.path.join(H, "kurzkette.py")).read()
pruefe('S["schalter"]' in s and "SCHALTER DES LAUFS" in s, "W12 preflight: Stempel + Log-Zeile SCHALTER DES LAUFS (auch volle Kette)")
pruefe("SCHALTER DES LAUFS" in k and 'E["schalter"]' in k, "W12 kurzkette: Log-Kopf + kurzkette_ergebnis.json Feld 'schalter'")

print("TEST NUTZERWAHL DAUERHAFT:", "GRUEN" if not fehler else f"ROT ({len(fehler)})"); sys.exit(1 if fehler else 0)
