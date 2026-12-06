#!/usr/bin/env python3
"""test_bauweise_nicht_gebaut_beleg.py - Verwurfs-Belege 'X ... NICHT gebaut (...)' ohne Feld rolle sind KEIN gebautes Bauteil (05.12.2026, Befund Lauf
auto12051152: BAUWEISE 'ungemessen 3', davon #90 'Ortsteine f02 ende z 27.8-36.0 NICHT gebaut (Tor)' aus tools/ortsteine.py tor_kante).
KLASSE: bauweise_bilanz.klasse erkannte 'nicht gebaut' nur, wenn der Text mit 'NICHT GEBAUT' BEGINNT (gestalt_quelle.nicht_bauen) oder rolle nicht_gebaut
gesetzt ist. Rund 20 Schreibstellen (ortsteine, bauteile: Linien, Kasten/Wolkenrest, Vorbau, Laufgang, Oeffnungen ...) schreiben den Verwurf als
'<Bauteil> ... NICHT gebaut (Grund)' OHNE rolle -> Klasse 'ungemessen' = 'gebaut ohne gestalt_quelle' -> BAUWEISE ROT fuer ein Teil, das gar nicht im Modell ist.
Aufruf: python3 -I tools/test_bauweise_nicht_gebaut_beleg.py  (synthetisch, < 2 s). rc 0 = gruen, 1 = Fehler.
  A Verwurfs-Belege realer Schreibstellen (Text wie im Quelltext) ohne rolle -> nicht_gebaut, nie ungemessen.
  B Gegenprobe Schummelschutz: gebautes Teil ohne gestalt_quelle (ohne 'NICHT gebaut') bleibt ungemessen; gebautes Teil MIT gueltiger gestalt_quelle,
    dessen Text einen NICHT gebauten Unterteil nennt, bleibt vektor_fotomass (Wort im Text macht ein gemessenes Teil nicht zum Verwurf).
  C Ganze Bilanz: Objekt nur mit Vektor-Teil + Verwurfs-Belegen -> rc 0 (kein UNGEMESSEN ROT).
  D Quelle: tools/ortsteine.py setzt rolle 'nicht_gebaut' an jedem 'NICHT gebaut'-Beleg (Schreiber selbst, nicht nur der Zaehler-Rueckfall)."""
import os, sys, json, io, re, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauweise_bilanz as BB, gestalt_quelle as GQ
from pfade import temp_ordner

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


VERWURF = [dict(seite="wand", element="Ortsteine f02 ende z 27.8-36.0 NICHT gebaut (Tor)", quelle="tools/ortsteine.py tor_kante", hinweis="IoU 0.54 (min 0.65)"),
           dict(seite="wand", element="Ortsteine f01 anfang NICHT gebaut", quelle="tools/ortsteine.py", hinweis="Formfamilie nur aus 2 Fotos (< 3)"),
           dict(seite="wand", element="gesims f02 z 27.80: NICHT gebaut (kein Kontakt: keine gebaute Wand in Bauteilhoehe bis 0.30 m hinter der Sonde)",
                quelle="tools/linien_bauteile.py"),
           dict(seite="wand", element="Kasten h3 NICHT gebaut (Kante < 0,2 m)", quelle="tools/wolke_rest.py; Gueltigkeits-Guard bauteile.kastenkoerper_aus_wolkenrest"),
           dict(seite="wand", element="Laufgang unter der Traufe NICHT gebaut", quelle="bauteile.umgang_aus_json"),
           dict(seite="wand", element="Vorbau f00 u -1.00..2.00 NICHT gebaut", quelle="bauteile.vorbau_kasten_ersatz")]

for e in VERWURF:
    k, g = BB.klasse(e)
    pruef(k == "nicht_gebaut", f"A '{e['element'][:60]}' -> {k} ({g[:60]})")

k, _ = BB.klasse(dict(seite="wand", element="Gesims f02 z 27.71-27.87 m, Ausladung 0.09 m", quelle="tools/linien_bauteile.py: Profil von Wand f00"))
pruef(k == "ungemessen", f"B gebautes Teil ohne gestalt_quelle bleibt ungemessen ({k})")
gq = GQ.messung("ebenen_masse", fotos=[f"f{i}.jpg" for i in range(5)])
k, _ = BB.klasse(dict(seite="wand", element="Vorbau f00 aus Fotokanten: 3 Pfosten; 2 Streben NICHT gebaut (ohne Querschnitt)", quelle="bauteile", gestalt_quelle=gq))
pruef(k == "vektor_fotomass", f"B gemessenes Teil mit 'NICHT gebaut' fuer Unterteil bleibt Vektor ({k})")

d = temp_ordner("bw_ng_")
if True:
    os.makedirs(os.path.join(d, "audit"))
    json.dump([dict(seite="f00", element="Wand f00 (Ebene aus Fotokanten)", quelle="tools/wandlage_fotokanten.py", gestalt_quelle=GQ.messung(
        "wandlage_fotokanten", fotos=[f"f{i}.jpg" for i in range(4)]))] + VERWURF, open(os.path.join(d, "elemente.json"), "w"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out): rc = BB.main([d, "--ohne_vergleich"])
    B = json.load(open(os.path.join(d, "audit", "bauweise_bilanz.json")))
    pruef(rc == 0 and B["klassen"]["ungemessen"] == 0, f"C Bilanz rc {rc}, ungemessen {B['klassen']['ungemessen']}, nicht_gebaut {B['klassen']['nicht_gebaut']} "
          f"(Zeile: {out.getvalue().strip()[:120]})")

src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ortsteine.py")).read()
stellen = [z for z in src.splitlines() if re.search(r'element=f?"[^"]*NICHT gebaut', z)]
ohne = [z.strip()[:90] for z in stellen if "rolle=" not in z]
pruef(stellen and not ohne, f"D ortsteine.py: {len(stellen)} Verwurfs-Belege, ohne rolle: {ohne}")

print(f"{F} Fehler"); sys.exit(1 if F else 0)
