#!/usr/bin/env python3
"""test_rot_inventar.py - Test fuer tools/rot_inventar.py (ROT-SAMMLER, Massnahme M1, 04.12.2026). Synthetisch < 2 s + echter Fall (falls Daten da).

Synthetisch:
  1 JSON generisch: rot-Liste, verschachteltes urteil, verschlechtert eines NEUEN Tors (kein Name hinterlegt), gesamt.urteil -> '*';
    Tor-JSON ohne Rot-/Urteilsfeld -> 'TOR OHNE ROT-FELD'; JSON aelter als der Laufstart zaehlt nicht
  2 Quellenrang: JSON deckt seinen Typ (Log desselben Typs faellt weg); Bericht-Notiz ok=True mit rot (Modus melden) zaehlt;
    gekuerzte Berichtsliste + Log = vereinigt; abgeschnittene Logzeile (offene Klammer) faellt weg; ERGEBNIS-Block nicht
  3 Kennung: Ort 0,36 m daneben = dieselbe Kennung (Alter 2, rot im Vorlauf); z 13,7 -> 13,3 (Rundung auf 1 m wanderte) gleich; 0,6 m = neue
  4 Abdeckung NUR ueber kennungen[]: Text nennt Zone -> NICHT gedeckt; Kennung bzw. Klasse in kennungen[] -> gedeckt;
    gebaut + Zustandswechsel -> veraltet; geduldet bis gestern -> abgelaufen; rc 3 / rc 0
  5 Sortierung: Zustandswechsel vor dauerrot, dann Alter; 'Klasse waechst'; 'wieder rot'
  6 schreibt nie unter tools/ und nie in befunde_status.json (--eintragen-vorschlag = nur Vorschlagsdatei)
Echter Fall (Laeufe 1129a -> 1130d -> 1201h -> 1204a; Logs + Berichtsabschnitte + audit-JSON 1204a unter
  /media/oem/scan/rc-park_daten/rot_inventar/_testfall, fehlt das -> UEBERSPRUNGEN mit Meldung):
  FREIRAUM vorbau_f00 x4.5y19.6z13.7 (1130d) / x4.6y19.6z13.3 (1201h) / x4.6y19.7z13.3 (1204a) = EINE Kennung, Alter 3, ohne Entscheidung;
  rund_x2y23z1 rot seit 1129a (1130d nicht rot, 1201h+1204a rot = dauerrot); fototor BELEGTE VERSCHLECHTERUNG erfasst;
  TOR71 mit kennungen[] deckt die zwei Nord-Stellen, die fremde Stelle x-0.7y9.6z15.7 (naechste Zone auch vorbau_f00) NICHT;
  ROTE PROBE: der alte Skill-grep 'RUECKSCHRITT|STUFIGKEIT ROT|ERGEBNIS DES LAUFS' findet keine FREIRAUM-Zeile und die
  NICHT-BELEGT-Zeile nicht als eigene Zeile.
Aufruf: python3 -I tools/test_rot_inventar.py
"""
import contextlib, hashlib, io, json, os, re, sys, time
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import rot_inventar as RI
from pfade import temp_ordner

F = 0
def pruef(ok, txt):
    global F
    print(("    ok    " if ok else "    FEHLER ") + txt); F += 0 if ok else 1

T = temp_ordner("test_rot_inventar_")
FALL = "/media/oem/scan/rc-park_daten/rot_inventar/_testfall"


def jdump(p, d, mtime=None):
    os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(d, open(p, "w"))
    if mtime: os.utime(p, (mtime, mtime))
    return p


def bericht(p, zeit, notizen):
    return jdump(p, dict(quelle="q", ziel="z", schritte=[dict(stufe="LAUF_START", ok=True, zeit=zeit)] + notizen))


def lauf(name, zeit, notizen, daten, befunde=None, audit="", log=None, heute=None):
    b = bericht(os.path.join(T, f"b_{name}_{os.path.basename(daten)}.json"), zeit, notizen)
    lg = None
    if log is not None: lg = os.path.join(T, f"log_{name}.log"); open(lg, "w").write(log)
    bf = befunde or jdump(os.path.join(T, "leer_befunde.json"), {"befunde": []})
    return RI.inventar("obj", name, None, audit or os.path.join(T, "kein_audit"), b, lg or "", bf, daten, heute=heute)


def stelle(x, y, z, zone="vorbau_f00"):
    return f"ohne_zone@x{x}y{y}z{z}: Modellvolumen ohne Bauteilzone im Freiraum (10% durchschaut, 0.2 m2, bis 5 Kameragruppen, naechste Zone {zone})"


def nach(R, pred):
    return [e for e in R["eintraege"] if pred(e)]


# ------------------------------------------------------------ 1 JSON generisch
A = os.path.join(T, "audit1"); jetzt = time.time(); alt_t = jetzt - 7200
start = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(jetzt - 3600))
jdump(f"{A}/freiraum_tor.json", {"urteil": "ROT", "rot": ["traufe: 0% (0.8 m2)", stelle(1.0, 2.0, 3.0)], "zonen": {"traufe": {"urteil": "ROT"}}})
jdump(f"{A}/zukunft_pruefer.json", {"verschlechtert": ["teilX F1 0.7->0.2 RUECKSCHRITT"]})               # Tor, das es heute nicht gibt
jdump(f"{A}/sweep_dings.json", {"zonen": {"z1": {"urteil": "FALSCH"}, "z2": {"urteil": "PASST"}}})
jdump(f"{A}/foto_vgl.json", {"gesamt": {"urteil": "schlechter"}, "fotos": {"a": {"urteil": "gleich"}}})
jdump(f"{A}/umriss_tor.json", {"tol_m": 0.35, "befunde": [{"art": "Foto hoeher"}]})                    # Tor ohne Rot-Feld
jdump(f"{A}/gruen_waechter.json", {"rot": []})
jdump(f"{A}/messdaten.json", {"werte": [1, 2, 3]})                                                      # kein Tor-Name, kein Feld -> still ok
jdump(f"{A}/alt_tor.json", {"rot": ["ALT: aus frueherem Lauf"]}, mtime=alt_t)
E, typen, frisch, alt, ohne = RI.aus_json(A, jetzt - 3600)
st = {(e["typ"], e["subjekt"]) for e in E}
pruef(("freiraum", "traufe") in st and ("freiraum", "ohne_zone@x1.0y2.0z3.0") in st and sum(e["typ"] == "freiraum" for e in E) == 2,
      f"1 rot-Liste oben gelesen, verschachteltes zonen/traufe NICHT doppelt: {sorted(s for s in st if s[0] == 'freiraum')}")
pruef(("zukunft_pruefer", "teilX") in st, "1 neues Tor ohne hinterlegten Namen (Feld verschlechtert) erkannt")
pruef(("sweep_dings", "zonen/z1") in st and ("sweep_dings", "zonen/z2") not in st, "1 verschachteltes urteil FALSCH erkannt, PASST nicht")
pruef(("foto_vgl", "*") in st and not any(t == "foto_vgl" and s != "*" for t, s in st), "1 gesamt.urteil 'schlechter' = Urteil des ganzen Tors '*', 'gleich' nicht rot")
pruef(ohne == ["umriss_tor.json"] and any(e["typ"] == "umriss" and "TOR OHNE ROT-FELD" in e["text"] for e in E),
      f"1 Tor-JSON ohne Rot-/Urteilsfeld -> 'TOR OHNE ROT-FELD': {ohne}")
pruef(not any(e["typ"] in ("gruen", "messdaten") for e in E), "1 leere rot-Liste = gruen, Datendatei ohne Tor-Namen still")
pruef(alt == ["alt_tor.json"] and not any(e["typ"] == "alt" for e in E), f"1 JSON aelter als Laufstart nicht gezaehlt: {alt}")

# ------------------------------------------------------------ 2 Quellenrang
D2 = os.path.join(T, "d2")
log2 = ("    rc 7 (1 s) FREIRAUM ROT: nur_im_log: x (1 m2)\n"                       # Typ freiraum hat JSON -> faellt weg
        "NEUTOR ROT: k1: erstes (a); k2: zweites\n"
        "TAUSCH ROT: abgeschnitten: (bis 4 Kamerag\n"
        "ERGEBNIS DES LAUFS: 9 NICHT in Ordnung - LISTE ROT: s1 (x); Satz ohne Bezug\n"
        "LISTE ROT: s1 (x)\nLISTE ROT: s13 (y)\n")
notiz2 = [dict(stufe="endmodell_tor_urteil", ok=True, modus="melden", rot=["rund_a NICHT BELEGT: P 0.4"]),
          dict(stufe="liste_ergebnis", ok=False, rot=["s1 (x)"]),
          dict(stufe="kaputt", ok=False, rc=3, ende=["ABNAHME rc=3"])]
R = RI.inventar("obj", "L2", None, A, bericht(os.path.join(T, "b2.json"), start, notiz2), None, jdump(os.path.join(T, "bf0.json"), {"befunde": []}), D2)
st = {(e["typ"], e["subjekt"]) for e in R["eintraege"]}
log_pfad = os.path.join(T, "l2.log"); open(log_pfad, "w").write(log2)
R = RI.inventar("obj", "L2", None, A, os.path.join(T, "b2.json"), log_pfad, os.path.join(T, "bf0.json"), D2)
st = {(e["typ"], e["subjekt"]) for e in R["eintraege"]}
pruef(("freiraum", "nur_im_log") not in st, "2 JSON deckt seinen Typ: Logzeile desselben Typs faellt weg")
pruef(("endmodell", "rund_a") in st, "2 Notiz ok=True (melden) mit rot-Liste zaehlt (U5)")
pruef(("liste", "s1") in st and ("liste", "s13") in st and sum(t == "liste" for t, s in st) == 2,
      f"2 Bericht (gekuerzt) + Log vereinigt, s1 nicht doppelt: {sorted(s for s in st if s[0] == 'liste')}")
pruef(("neutor", "k1") in st and ("neutor", "k2") in st, "2 Log-Rueckfall fuer Typ ohne JSON/Bericht, '; '-Liste getrennt")
pruef(not any(t == "tausch" for t, s in st), "2 abgeschnittene Logzeile (offene Klammer) faellt weg")
pruef(not any("Satz ohne Bezug" in s for t, s in st), "2 ERGEBNIS-Block nicht gelesen")
pruef(("kaputt", "*") in st, "2 Notiz ok=False ohne rot/fehler -> ein Eintrag '*'")

# ------------------------------------------------------------ 3 Kennung + 5 Zustand
D3 = os.path.join(T, "d3")
fr = lambda *s: [dict(stufe="freiraum_tor_ergebnis", ok=False, rot=list(s))]
R1 = lauf("a", "2026-12-01 10:00:00", fr(stelle(1.0, 1.0, 13.7), stelle(5.0, 5.0, 5.0, "z2")), D3)
R2 = lauf("b", "2026-12-02 10:00:00", fr(stelle(1.2, 1.0, 13.3), stelle(5.0, 5.0, 5.0, "z2")), D3)
k1 = nach(R1, lambda e: e["zone"] == "vorbau_f00")[0]["kennung"]; e2 = nach(R2, lambda e: e["zone"] == "vorbau_f00")[0]
pruef(e2["kennung"] == k1 and e2["alter_laeufe"] == 2 and e2["rot_im_vorlauf"] and not e2["zustandswechsel"],
      f"3 Ort 0,45 m daneben (z 13,7 -> 13,3) = dieselbe Kennung {e2['kennung']}, Alter {e2['alter_laeufe']}, dauerrot")
R3 = lauf("c", "2026-12-03 10:00:00", fr(stelle(1.2, 1.0, 14.0), stelle(1.9, 1.0, 13.3), stelle(5.0, 5.0, 5.0, "z2"), "traufe: neu (1 m2)"), D3)
v = nach(R3, lambda e: e["zone"] == "vorbau_f00")
pruef(len({e["kennung"] for e in v}) == 2 and any(e["kennung"] == k1 for e in v) and any("neue Kennung" in e["zustandswechsel"] for e in v),
      f"3 zweite Stelle 0,7 m daneben = neue Kennung (eins zu eins): {[e['kennung'] for e in v]}")
pruef(all("Klasse waechst" in e["zustandswechsel"] for e in v), "5 Klasse freiraum|vorbau_f00 waechst 1 -> 2: alle Mitglieder markiert")
z2 = nach(R3, lambda e: e["zone"] == "z2")[0]
o = [e["kennung"] for e in R3["eintraege"]]
pruef(o.index(z2["kennung"]) == len(o) - 1 and z2["alter_laeufe"] == 3, f"5 dauerrot ohne Wechsel steht hinten, Alter 3: {o}")
R4 = lauf("d", "2026-12-04 10:00:00", fr(stelle(5.0, 5.0, 5.0, "z2")), D3)
R5 = lauf("e", "2026-12-05 10:00:00", fr(stelle(1.1, 1.0, 13.9), stelle(5.0, 5.0, 5.0, "z2")), D3)
w = nach(R5, lambda e: e["zone"] == "vorbau_f00")[0]
pruef(w["kennung"] == k1 and "wieder rot" in w["zustandswechsel"] and w["erst_lauf"] == "a", f"5 wieder rot nach Pause: {w['zustandswechsel']}, erst {w['erst_lauf']}")
R5b = lauf("e", "2026-12-05 10:00:00", fr(stelle(1.1, 1.0, 13.9), stelle(5.0, 5.0, 5.0, "z2")), D3)
pruef([e["kennung"] for e in R5b["eintraege"]] == [e["kennung"] for e in R5["eintraege"]] and R5b["n_zustandswechsel"] == R5["n_zustandswechsel"],
      "3 derselbe Lauf zweimal ausgewertet = gleiches Ergebnis (Gedaechtnis ersetzt, zaehlt nicht doppelt)")

# ------------------------------------------------------------ 4 Abdeckung nur ueber kennungen[]
D4 = os.path.join(T, "d4"); kl = w["klasse"]
bf = jdump(os.path.join(T, "bf4.json"), {"befunde": [dict(id="X1", status="offen", text="FREIRAUM ROT vorbau_f00 ohne_zone@x1.1y1.0z13.9")]})
R = lauf("e", "2026-12-05 10:00:00", fr(stelle(1.1, 1.0, 13.9)), D3, befunde=bf)
pruef(not R["eintraege"][0]["entschieden"], "4 Befund nennt Zone+Ort nur im TEXT -> NICHT gedeckt (kein Textabgleich)")
pruef(R["zuordnungshilfe"] and R["zuordnungshilfe"][0]["befund"] == "X1", "4 Zuordnungshilfe schlaegt X1 als Kandidat vor (nur Vorschlag)")
bf = jdump(os.path.join(T, "bf4.json"), {"befunde": [dict(id="X1", status="offen", text="t", kennungen=[k1])]})
R = lauf("e", "2026-12-05 10:00:00", fr(stelle(1.1, 1.0, 13.9), stelle(9.0, 9.0, 9.0, "z9")), D3, befunde=bf)
pruef(nach(R, lambda e: e["kennung"] == k1)[0]["entschieden"] and not nach(R, lambda e: e["zone"] == "z9")[0]["entschieden"],
      "4 kennungen[] deckt genau diese Kennung, andere Stelle nicht")
bf = jdump(os.path.join(T, "bf4.json"), {"befunde": [dict(id="X2", status="widerlegt", text="t", kennungen=[kl])]})
R = lauf("e", "2026-12-05 10:00:00", fr(stelle(1.1, 1.0, 13.9)), D3, befunde=bf)
e = R["eintraege"][0]
pruef(not e["entschieden"] and "veraltet" in (e["entscheidung_hinweis"] or ""), f"4 Klasse widerlegt, aber Zustandswechsel -> veraltet: {e['entscheidung_hinweis']}")
bf = jdump(os.path.join(T, "bf4.json"), {"befunde": [dict(id="X3", status="geduldet", bis="2026-12-01", text="t", kennungen=[kl])]})
R = lauf("e", "2026-12-05 10:00:00", fr(stelle(1.1, 1.0, 13.9)), D3, befunde=bf, heute="2026-12-05")
pruef(not R["eintraege"][0]["entschieden"] and "abgelaufen" in R["eintraege"][0]["entscheidung_hinweis"], "4 geduldet bis gestern -> abgelaufen")
bf = jdump(os.path.join(T, "bf4.json"), {"befunde": [dict(id="X4", status="in_arbeit", text="t", kennungen=[kl])]})
R = lauf("e", "2026-12-05 10:00:00", fr(stelle(1.1, 1.0, 13.9)), D3, befunde=bf)
pruef(R["eintraege"][0]["entschieden"] and R["n_ohne_entscheidung"] == 0, "4 Klasse in kennungen[] deckt (Entscheidung je Klasse, M3)")
# 4b (S05 14.12.: TOR75/TOR121 'widerlegt' ohne kennungen[], Bestand-Tor fenster_tuer_f04 blieb 10 Laeufe dauerrot, KET127 als Duplikat neu):
#    widerlegter/gebauter Befund ohne kennungen[], dessen Text die Stelle nennt, erscheint in der Zuordnungshilfe als WIDERSPRUCH (nicht still weggelassen)
bf = jdump(os.path.join(T, "bf4.json"), {"befunde": [dict(id="X5", status="widerlegt", text="FREIRAUM ROT vorbau_f00 war Ausreisser")]})
R = lauf("e", "2026-12-05 10:00:00", fr(stelle(1.1, 1.0, 13.9)), D3, befunde=bf)
zh = [z for z in R["zuordnungshilfe"] if z["befund"] == "X5"]
pruef(not R["eintraege"][0]["entschieden"] and zh and zh[0].get("widerspruch") and "WIDERSPRUCH" in zh[0]["hinweis"],
      f"4b widerlegter Befund ohne kennungen[] + Tor weiter rot -> Zuordnungshilfe WIDERSPRUCH, nicht gedeckt: {zh[:1]}")

# ------------------------------------------------------------ 6 rc, nie unter tools/, Vorschlag
b6 = bericht(os.path.join(T, "b6.json"), "2026-12-06 10:00:00", fr(stelle(1.1, 1.0, 13.9)))
bfp = jdump(os.path.join(T, "bf6.json"), {"befunde": [dict(id="X1", status="offen", text="FREIRAUM vorbau_f00")]})
h0 = hashlib.sha1(open(bfp, "rb").read()).hexdigest()
args = ["obj", "--lauf", "f", "--audit", os.path.join(T, "kein_audit"), "--bericht", b6, "--log", "", "--befunde", bfp, "--daten", D3,
        "--aus", os.path.join(T, "aus6.json"), "--eintragen-vorschlag", os.path.join(T, "vorschlag6.json")]
with contextlib.redirect_stdout(io.StringIO()) as s: rc = RI.main(args)
out = s.getvalue()
V = json.load(open(os.path.join(T, "vorschlag6.json")))
pruef(rc == 3 and out.startswith("ROT-INVENTAR: 1 rot, ohne Entscheidung 1, Zustandswechsel ") and "OHNE ENTSCHEIDUNG" in out,
      f"6 rc 3 + Kopfzeile + Liste: rc {rc}, {out.splitlines()[0]}")
pruef(V["neue_befunde"] and V["neue_befunde"][0]["kennungen"] and V["zuordnungshilfe"] and hashlib.sha1(open(bfp, "rb").read()).hexdigest() == h0,
      "6 --eintragen-vorschlag: Vorschlag mit kennungen[] + Zuordnungshilfe, befunde-Datei unveraendert")
with contextlib.redirect_stdout(io.StringIO()) as s:
    rc = RI.main(args[:-4] + ["--aus", os.path.join(HIER, "rot_inventar_test_darf_nicht.json")])
pruef(rc == 2 and not os.path.exists(os.path.join(HIER, "rot_inventar_test_darf_nicht.json")) and "nie unter tools/" in s.getvalue(),
      f"6 Ausgabe unter tools/ verweigert (rc {rc})")
pruef(os.path.exists(os.path.join(D3, "obj", "laeufe", "f", "rot_inventar.json")) and os.path.exists(os.path.join(D3, "obj", "laeufe", "f", "gesamtkette_bericht_lauf.json")),
      "6 Kopie je Lauf: rot_inventar.json + gesamtkette_bericht_lauf.json (U12)")
bfp0 = jdump(os.path.join(T, "bf7.json"), {"befunde": [dict(id="X9", status="offen", text="t", kennungen=[kl])]})
with contextlib.redirect_stdout(io.StringIO()): rc = RI.main(args[:9] +["--befunde", bfp0, "--daten", D3, "--aus", os.path.join(T, "aus7.json")])
pruef(rc == 0, f"6 alles gedeckt -> rc 0 (rc {rc})")


# ------------------------------------------------------------ echter Fall
def echter_fall():
    L = [("1129a", "2026-11-29 03:29:40", "kette-schwabentor-main-1129a.log", None), ("1130d", "2026-11-30 17:54:59", "kette-schwabentor-main-1130d.log", None),
         ("1201h", "2026-12-02 12:53:06", "kette-schwabentor-main-1201h.log", None), ("1204a", "2026-12-04 09:14:42", "kette-schwabentor-1204a.log", "audit_1204a")]
    if not all(os.path.exists(os.path.join(FALL, "logs", l)) and os.path.exists(os.path.join(FALL, f"bericht_{n}.json")) for n, _, l, _ in L):
        print(f"    UEBERSPRUNGEN echter Fall: Daten fehlen unter {FALL} (anderer Rechner?)"); return
    D = os.path.join(T, "echt"); leer = os.path.join(T, "leer_audit"); os.makedirs(leer, exist_ok=True)
    bf0 = jdump(os.path.join(T, "bf_vor_1347.json"), {"befunde": []})
    R = {}
    for n, s, l, a in L:
        R[n] = RI.inventar("schwabentor-1122", n, s, os.path.join(FALL, a) if a else leer, os.path.join(FALL, f"bericht_{n}.json"), os.path.join(FALL, "logs", l), bf0, D)
    r = R["1204a"]
    nord = lambda e: e["typ"] == "freiraum" and e["zone"] == "vorbau_f00" and e["ort"] and e["ort"]["x"] > 4
    st = [e for e in r["eintraege"] if nord(e) and e["ort"]["y"] > 19]
    k = st[0]["kennung"] if len(st) == 1 else None
    spur = {n: [e["ort"] for e in R[n]["eintraege"] if e["kennung"] == k] for n in ("1130d", "1201h", "1204a")}
    pruef(k and all(len(v) == 1 for v in spur.values()) and st[0]["alter_laeufe"] == 3 and st[0]["rot_im_vorlauf"] and not st[0]["entschieden"] and st[0]["erst_lauf"] == "1130d",
          f"E1 FREIRAUM vorbau_f00 = EINE Kennung {k} ueber 3 Laeufe {spur}, Alter {st and st[0]['alter_laeufe']}, ohne Entscheidung")
    ru = [e for e in r["eintraege"] if e["kennung"] == "endmodell|rund_x2y23z1"]
    pruef(ru and ru[0]["erst_lauf"] == "1129a" and ru[0]["rot_im_vorlauf"] and not ru[0]["entschieden"] and "rund_x2y23z1" not in str(R["1130d"]["eintraege"]),
          f"E2 rund_x2y23z1 rot, erst {ru and ru[0]['erst_lauf']}, im Vorlauf 1201h rot (1130d nicht rot), ohne Entscheidung")
    ft = [e for e in r["eintraege"] if e["typ"] == "fototor" and e["subjekt"] == "*"]
    ft30 = [e for e in R["1130d"]["eintraege"] if e["typ"] == "fototor"]
    pruef(ft and ft30 and "BELEGTE VERSCHLECHTERUNG" in " ".join(ft30[0]["texte"]) and ft[0]["kennung"] == ft30[0]["kennung"],
          f"E3 fototor BELEGTE VERSCHLECHTERUNG erfasst (1130d Bericht, 1204a JSON gesamt.urteil, gleiche Kennung {ft and ft[0]['kennung']})")
    zwei = [e["kennung"] for e in r["eintraege"] if nord(e)]
    fremd = [e for e in r["eintraege"] if e["typ"] == "freiraum" and e["zone"] == "vorbau_f00" and e["ort"] and abs(e["ort"]["x"] + 0.7) < 0.01]
    bf71 = jdump(os.path.join(T, "bf_tor71.json"), {"befunde": [dict(id="TOR71", quelle="tor", status="offen", text="FREIRAUM ROT 1204a (3 Stellen, naechste Zone vorbau_f00)", kennungen=zwei)]})
    r71 = RI.inventar("schwabentor-1122", "1204a", L[3][1], os.path.join(FALL, "audit_1204a"), os.path.join(FALL, "bericht_1204a.json"), os.path.join(FALL, "logs", L[3][2]), bf71, D)
    g = {e["kennung"]: e["befund"] for e in r71["eintraege"] if e["typ"] == "freiraum" and e["zone"] == "vorbau_f00"}
    pruef(len(zwei) == 2 and all(g[x] == "TOR71" for x in zwei) and fremd and g[fremd[0]["kennung"]] is None,
          f"E4 TOR71 (kennungen[]) deckt die 2 Nord-Stellen, fremde Stelle x-0.7y9.6z15.7 NICHT: {g}")
    log = open(os.path.join(FALL, "logs", L[3][2]), errors="replace").read().splitlines()
    alt = [z for z in log if re.search("RUECKSCHRITT|STUFIGKEIT ROT|ERGEBNIS DES LAUFS", z)]
    eigen = [z for z in log if z.startswith("(melden) ENDMODELL_TOR ROT: rund_x2y23z1")]
    pruef(not any("FREIRAUM" in z for z in alt) and eigen and not any(z in alt for z in eigen) and any("FREIRAUM" in z for z in log),
          f"E5 ROTE PROBE: alter Skill-grep trifft {len(alt)} Zeilen, keine mit FREIRAUM, die Zeile 'ENDMODELL_TOR ROT: rund_x2y23z1 NICHT BELEGT' nicht "
          f"(nur in einem dict-Abbild versteckt); rot_inventar findet {sum(e['typ'] == 'freiraum' for e in r['eintraege'])} FREIRAUM-Eintraege")
    pruef(r["tore_ohne_rot_feld"] == ["umriss_tor.json"] and "bauteil_waechter.json" in r["quellen"]["json_veraltet"],
          f"E6 1204a: Tore ohne Rot-Feld {r['tore_ohne_rot_feld']}; veraltete JSON (z. B. bauteil_waechter 29.11.) nicht gezaehlt")
    print(f"    ZAHLEN 1204a (Gedaechtnis aus 1129a/1130d/1201h): {r['zeile']}; Klassen {r['n_klassen']} (ohne Entscheidung {r['n_klassen_ohne_entscheidung']}); "
          f"je Lauf rot: " + ", ".join(f"{n} {R[n]['n_rot']}" for n in R))


echter_fall()
print(f"test_rot_inventar: {F} Fehler")
sys.exit(1 if F else 0)
