#!/usr/bin/env python3
"""Test Plan rote Meldungen M2 (04.12.2026, .claude/auftraege/rote_meldungen_plan.md U5): die KETTE kuerzt keine rote Liste mehr und ruft am Ende den
ROT-SAMMLER (tools/rot_inventar.py, M1). Anlass 1201h/1204a: gesamtkette.py notiz rot=rot_fr[:12] -> 2 von 14 FREIRAUM-Stellen fehlten im Bericht, darunter
vorbau_f00 (x4.5y17.5z15.9, x4.6y19.7z13.3); die Zeilen unter ERGEBNIS kuerzten je Stufe auf 200 Zeichen (2 von 14 Stellen), kein_durchlass auf 20 ('6 rot bei ok=True: r').
Prueft (synthetisch bzw. echte freiraum_tor.json 1204a, nur lesen; < 5 s, keine Kette, keine GPU):
  A der ECHTE Freiraum-Block aus gesamtkette.py (Quelltext ausgeschnitten, mit Stubs ausgefuehrt): Notiz 'rot' enthaelt alle 14 Stellen
  B die Zeilen unter ERGEBNIS (echte Quelltextzeile der Kette) nennen alle 14 Stellen
  C rot_inventar_stufe: audit/rot_inventar.json + Zeile 'ROT-INVENTAR: N rot, ohne Entscheidung M, Zustandswechsel K' + JEDE Stelle ohne Entscheidung ungekuerzt
  D Fehler im M1-Aufruf -> rote Notiz + Zeile 'ROT-INVENTAR FEHLER: ...', keine Ausnahme (Kette bricht nicht ab)
  E Kette schreibt nie in tools/befunde_status.json (Inhalt + mtime gleich) und nichts unter tools/
  F Modus 'melden': Zeile 'ROT (melden)' unter ERGEBNIS und in der DURCHLASS-Zeile (statt '6 rot bei ok=True: r'); BESTAND-Zeile nennt Endmodell-Rueckschritte
  G Klasse: kein Slicing [:N] einer roten Liste/eines roten Fehlertexts in gesamtkette.py; Aufrufreihenfolge in abschluss() (markieren -> M1 -> rote Liste -> ERGEBNIS)
  H Kurzkette ruft M1 (ROT-INVENTAR im Kurzketten-Ergebnis)
Aufruf: python3 -I tools/test_kette_rot_inventar.py   rc 0 = 0 Fehler
"""
import os, re, sys, json, io, time, hashlib, textwrap, contextlib, shutil

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from pfade import temp_ordner
import gesamtkette as GK, kein_durchlass as KD

FALL = "/media/oem/scan/rc-park_daten/rot_inventar/_testfall/audit_1204a/freiraum_tor.json"
F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def fixture(tmp):
    """audit/freiraum_tor.json mit 14 roten Stellen (echt 1204a, sonst synthetisch gleicher Form)."""
    A = os.path.join(tmp, "audit"); os.makedirs(A)
    if os.path.exists(FALL): J = json.load(open(FALL)); quelle = "echt 1204a"
    else:
        J = dict(urteil="ROT", rot=[f"ohne_zone@x{i}.5y17.5z15.9: Modellvolumen ohne Bauteilzone im Freiraum (27% durchschaut, 0.095 m2, bis 43 Kameragruppen, naechste Zone vorbau_f00)"
                                    for i in range(12)] + ["ohne_zone@x4.5y17.5z15.9: Modellvolumen ohne Bauteilzone im Freiraum (27% durchschaut, 0.095 m2, naechste Zone vorbau_f00)",
                                                           "ohne_zone@x4.6y19.7z13.3: Modellvolumen ohne Bauteilzone im Freiraum (10% durchschaut, 0.23 m2, naechste Zone vorbau_f00)"])
        quelle = "synthetisch"
    json.dump(J, open(os.path.join(A, "freiraum_tor.json"), "w"), ensure_ascii=False)
    return J["rot"], quelle


def block(src, anfang, ende):
    """Zeilen des Kettenquelltexts von der Zeile mit 'anfang' bis zur Zeile mit 'ende' (einschliesslich), ausgerueckt."""
    Z = src.splitlines(); i = next(i for i, z in enumerate(Z) if anfang in z); j = next(j for j in range(i, len(Z)) if ende in Z[j])
    return textwrap.dedent("\n".join(Z[i:j + 1]))


def main():
    src = open(os.path.join(T, "gesamtkette.py")).read()
    tmp = temp_ordner("test_kette_rot_"); rot14, quelle = fixture(tmp)
    stellen = [r.split(":")[0] for r in rot14]
    print(f"  Fixture: {len(rot14)} FREIRAUM-Stellen ({quelle}), letzte zwei: {stellen[-2:]}")
    S = []; B = dict(schritte=S, _pfad=os.path.join(tmp, "gesamtkette_bericht.json"))
    notiz = lambda B_, name, ok, **k: B_["schritte"].append(dict(stufe=name, ok=ok, **k))

    # A echter Freiraum-Block
    g = dict(vars(GK)); g.update(B=B, notiz=notiz, Z=tmp, D=tmp, ZR="modelle/_test/objekt.json", log=os.devnull, lauf=lambda *a, **k: (0, None), KB_frisch=lambda p, t: True)
    with contextlib.redirect_stdout(io.StringIO()) as aus_a:
        exec(block(src, "t_fr = time.time()", "FREIRAUM NICHT GEMESSEN"), g)
    fr = next((e for e in S if e["stufe"] == "freiraum_tor_ergebnis"), {})
    n_a = sum(1 for s in stellen if any(str(r).startswith(s) for r in fr.get("rot") or []))
    pruef(n_a == len(rot14), f"A Freiraum-Notiz der Kette nennt {n_a} von {len(rot14)} Stellen (alter Code: rot_fr[:12])")
    pruef(all(f"FREIRAUM ROT: {s}" in aus_a.getvalue() for s in stellen), "A Logzeilen 'FREIRAUM ROT: ...' je Stelle")

    # B Zeilen unter ERGEBNIS (echte Quelltextzeile aus abschluss)
    rot = [e for e in S if e.get("ok") is False]
    zl = next(z.strip() for z in src[src.find('print(f"ERGEBNIS DES'):].splitlines() if z.strip().startswith("for ") and "print(" in z)
    g.update(rot=rot, n_start=0, _ri_zeilen=[])
    with contextlib.redirect_stdout(io.StringIO()) as aus_b: exec(zl, g)
    n_b = sum(1 for s in stellen if s in aus_b.getvalue())
    pruef(n_b == len(rot14), f"B Zeilen unter ERGEBNIS nennen {n_b} von {len(rot14)} Stellen (alter Code: [:200] je Stufe)")

    # C ROT-INVENTAR in der Kette
    bp = B["_pfad"]; start = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 30))
    BD = dict(ziel="_test", schritte=[dict(stufe="LAUF_START", ok=True, zeit=start)] + S); json.dump(BD, open(bp, "w"))
    bf = os.path.join(tmp, "befunde_status.json"); json.dump(dict(befunde=[]), open(bf, "w"))
    if not hasattr(GK, "rot_inventar_stufe"): pruef(False, "C gesamtkette.rot_inventar_stufe fehlt - die Kette ruft den ROT-SAMMLER (M1) nicht auf")
    else:
        B2 = dict(BD, _pfad=bp); S2 = B2["schritte"]
        with contextlib.redirect_stdout(io.StringIO()):
            zeilen = GK.rot_inventar_stufe(B2, "_test", tmp, tmp, notiz, daten=os.path.join(tmp, "daten"), befunde=bf, log="")
        ri = B2.get("rot_inventar") or {}; RJ = os.path.join(tmp, "audit", "rot_inventar.json")
        print("  " + str(ri.get("zeile")))
        pruef(re.match(r"ROT-INVENTAR: \d+ rot, ohne Entscheidung \d+, Zustandswechsel \d+", ri.get("zeile") or "") is not None and os.path.exists(RJ),
              f"C Zeile ROT-INVENTAR + audit/rot_inventar.json ({ri.get('zeile')})")
        txt = "\n".join(zeilen)
        n_c = sum(1 for r in rot14 if r.split(": ", 1)[1] in txt)
        pruef(n_c == len(rot14) and all(z.startswith("OHNE ENTSCHEIDUNG") for z in zeilen[1:]),
              f"C alle {n_c} von {len(rot14)} Stellen ungekuerzt als 'OHNE ENTSCHEIDUNG ...' (darunter {stellen[-1]})")
        pruef(not any(e["stufe"] == "rot_inventar" and e["ok"] is False for e in S2), "C kein Fehler-Notiz bei gelungenem Aufruf")
        # D Fehlerpfad
        B3 = dict(schritte=[], _pfad=os.path.join(tmp, "fehlt", "bericht.json"))
        try:
            with contextlib.redirect_stdout(io.StringIO()) as aus_d:
                zd = GK.rot_inventar_stufe(B3, "_test", tmp, tmp, notiz, daten=os.path.join(tmp, "daten"), befunde=bf, log="")
            ok_d = any(z.startswith("ROT-INVENTAR FEHLER: ") for z in zd) and "ROT-INVENTAR FEHLER: " in aus_d.getvalue() \
                and any(e["stufe"] == "rot_inventar" and e["ok"] is False for e in B3["schritte"])
            pruef(ok_d, f"D Fehler im M1-Aufruf = laute Zeile + rote Notiz, keine Ausnahme ({(zd or ['-'])[0][:120]})")
        except Exception as e: pruef(False, f"D Ausnahme aus rot_inventar_stufe: {type(e).__name__} {e}")
        # E tools/befunde_status.json bleibt unberuehrt (Standardpfad = echte Datei, nur gelesen)
        echt = os.path.join(T, "befunde_status.json"); vor = (os.path.getmtime(echt), hashlib.sha1(open(echt, "rb").read()).hexdigest()) if os.path.exists(echt) else None
        t_e = time.time(); B4 = dict(BD, _pfad=bp)
        with contextlib.redirect_stdout(io.StringIO()): GK.rot_inventar_stufe(B4, "_test", tmp, tmp, notiz, daten=os.path.join(tmp, "daten"), log="")
        nach = (os.path.getmtime(echt), hashlib.sha1(open(echt, "rb").read()).hexdigest()) if os.path.exists(echt) else None
        neu_tools = [os.path.join(w, f) for w, _, fs in os.walk(T) if "__pycache__" not in w for f in fs if os.path.getmtime(os.path.join(w, f)) >= t_e]
        pruef(vor == nach and not neu_tools, f"E befunde_status.json unveraendert, nichts unter tools/ geschrieben ({neu_tools[:3]})")
    pruef("befunde_status" not in src, "E gesamtkette.py nennt befunde_status nicht (Eintragen nur ausserhalb der Kette)")

    # F Modus melden + BESTAND-Zeile
    SM = [dict(stufe="LAUF_START", ok=True), dict(stufe="endmodell_tor_urteil", ok=True, modus="melden", rot=[f"zone_{i} NICHT BELEGT: Praezision 0.4 < 0.5" for i in range(6)], n_rot=6,
                                                  verschlechtert=["balkenkopf_f03 F1 0.685->0.282 RUECKSCHRITT gegen Bestand", "fenster_f01 F1 0.233->0.142 RUECKSCHRITT gegen Bestand"]),
          dict(stufe="bestand_tor_urteil", ok=True, urteil="kein Rueckschritt")]
    BM = dict(schritte=[dict(e) for e in SM], _pfad=bp)
    KD.markieren(BM, 1, notiz); dz = BM.get("durchlass_zeile") or ""
    pruef("ROT (melden)" in dz and "6 rot" in dz and "ok=True: " not in dz, f"F DURCHLASS-Zeile nennt 'ROT (melden)' + Anzahl: {dz[:160]}")
    g.update(rot=[e for e in BM["schritte"] if e.get("ok") is False], B=BM, n_start=1, _ri_zeilen=[])
    with contextlib.redirect_stdout(io.StringIO()) as aus_f: exec(zl, g)
    pruef("endmodell_tor_urteil: ROT (melden) 6" in aus_f.getvalue(), "F Zeile unter ERGEBNIS: 'endmodell_tor_urteil: ROT (melden) 6 ...'")
    bz = GK.bauteile_zeile([], [], BM, 1)
    pruef("balkenkopf_f03" in bz and "fenster_f01" in bz and "ENDMODELL" in bz, f"F BESTAND-Zeile nennt Endmodell-Rueckschritte: {bz[:200]}")

    # G Klasse: kein Slicing roter Inhalte; Reihenfolge in abschluss
    kuerz = re.compile(r'(?:\brot\w*|get\("rot"\) or \[\]\)|join\(rot\w*\)\)?|join\(\w+\["rot"\]\)\)?|r_)\[:\d+\]')
    treffer = [f"gesamtkette.py:{i}: {m.group(0)}" for i, z in enumerate(src.splitlines(), 1) for m in kuerz.finditer(z)
               if "rot" in z.lower() and ("ROT" in z or "rot=" in z or "rot_" in z or '"rot"' in z)]
    pruef(not treffer, f"G kein [:N] auf roter Liste/Fehlertext in gesamtkette.py ({len(treffer)}: {'; '.join(treffer[:8])})")
    i_m = src.find('__import__("kein_durchlass").markieren(B, n_start, notiz)'); i_ri = src.find("rot_inventar_stufe(B, a.ziel")
    i_rot = src.find('rot = [e for e in B["schritte"][n_start:] if e.get("ok") is False]'); i_erg = src.find('print(f"ERGEBNIS DES')
    pruef(0 < i_m < i_ri < i_rot < i_erg and "rot_inventar" in src[i_erg:i_erg + 2500],
          "G abschluss(): kein_durchlass -> rot_inventar_stufe -> rote Liste -> ERGEBNIS-Zeile mit ROT-INVENTAR")

    # H Kurzkette
    kk = open(os.path.join(T, "kurzkette.py")).read()
    pruef("rot_inventar" in kk and "ROT-INVENTAR" in kk, "H kurzkette.py ruft M1 (ROT-INVENTAR im Kurzketten-Ergebnis)")
    # H2 echter Fall 04.12. 16:54 (kurzkette-1204g ROT): t0 der Kurzkette liegt VOR dem LAUF_START des inneren Laufs (Kopie 30 s)
    import kurzkette as KK, time as _t
    bp = os.path.join(temp_ordner("test_kette_rot_h2_"), "gesamtkette_bericht.json")      # 04.12.: war nacktes mkdtemp -> Temp-Rest + temp_ordner-Waechter rot
    json.dump({"schritte": [{"stufe": "LAUF_START", "zeit": "2026-12-04 14:40:43"}, {"stufe": "LAUF_START", "zeit": "2026-12-04 16:55:23"}]}, open(bp, "w"))
    t0 = _t.mktime(_t.strptime("2026-12-04 16:54:39", "%Y-%m-%d %H:%M:%S"))
    pruef(getattr(KK, "lauf_start_ab", None) and KK.lauf_start_ab(bp, t0) == "2026-12-04 16:55:23",
          "H2 Kurzkette: LAUF_START des inneren Laufs (16:55:23) statt t0 der Kurzkette (16:54:39), nie ein alter Lauf")
    try: KK.lauf_start_ab(bp, t0 + 3600); pruef(False, "H2 kein LAUF_START nach t0 -> laut ValueError")
    except (ValueError, AttributeError): pruef(True, "H2 kein LAUF_START nach t0 -> laut ValueError")
    print(f"test_kette_rot_inventar: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
