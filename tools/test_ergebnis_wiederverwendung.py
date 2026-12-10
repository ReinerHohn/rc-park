#!/usr/bin/env python3
"""test_ergebnis_wiederverwendung.py - WAECHTER Klasse "gleiches STL + gleiche Eingaben + gleicher Code, trotzdem jede Stufe neu gerechnet"
(Befund 10.12.2026: fuenf Kurzketten, STL md5 c69d44d1 bytegleich, je Lauf Finder ~300 s + Erfindungs-Tor ~80 s + Bestenliste neu).
Synthetisch, CPU, braucht strace (fehlt es: Zeile 'UEBERSPRUNGEN', rc 0 nur fuer die Spur-Faelle). Drei Laufordner A/B/C mit gleichem Inhalt.
  1 A: kein Eintrag -> RECHNEN (laute Zeile), Eintrag angelegt
  2 B (anderer Ordner, gleicher Inhalt bis auf Laufpfad + Schreibzeit in einer Eingabe): WIEDERVERWENDET; Ausgaben == frisch gerechnet in B2 (Zeitstempel normalisiert), Binaerdatei bytegleich,
    Pfade auf B umgeschrieben, Konsole ins Log, .wiederverwendet.json mit Quelle
  3 NULLBEWEIS Code: Stufenwerkzeug geaendert -> RECHNEN (Kopf anders), Ergebnis = frisch
  4 NULLBEWEIS Hilfsmodul (erreichbarer Import) geaendert -> RECHNEN
  5 NULLBEWEIS Eingabe, die NICHT im Befehl steht (nur per strace gesehen) -> RECHNEN mit Dateiname im Grund
  6 STL anders -> RECHNEN
  7 GEGENPROBE nicht freigegeben -> RECHNEN 'nicht freigegeben', kein Eintrag; Schalter RCPARK_WIEDERVERWENDUNG=0 -> RECHNEN
  8 Stufe schreibt ausserhalb ihres Ausgabeordners -> KEIN Eintrag (Nebenwirkung waere verloren)
  9 rc nicht ok -> KEIN Eintrag
 10 GUARD: Ablage beschaedigt (Blob fehlt) -> Rueckfall RECHNEN, Ergebnis richtig
 11 Quelltext: ergebnis_wiederverwendung.py ohne Stufenname-Literal (finder/bestenliste/erfindung/...)
 12 Kurzkette (Laufzeit-Mock): bestenliste_pruefung, erfindung_pruefung, finder_liste rufen ergebnis_wiederverwendung.lauf mit Stufenname,
    Ausgabeordner und Platzhaltern <LAUF>/<REPO>; die Eingabe-Zaehlung der Stufe geht in ihren Ausgabeordner und wird danach ins Audit eingespielt
 13 Freigabe-Register: jede Stufe, die die Kurzkette so ruft, ist ENTSCHIEDEN - Nullpaar-Beleg (>= 2 Laeufe) oder 'abgelehnt' mit Grund
Aufruf: python3 -I tools/test_ergebnis_wiederverwendung.py
"""
import os, re, sys, json, time, shutil, tempfile, ast

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ergebnis_wiederverwendung as EW
import datei_spur as DS

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text, flush=True)
    if not ok: F += 1


STUFE = r'''import sys, os, json, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hilfe
ap = argparse.ArgumentParser(); ap.add_argument("--stl"); ap.add_argument("--aus"); ap.add_argument("--draussen"); ap.add_argument("--rc", type=int, default=0)
a = ap.parse_args()
stl = open(a.stl, "rb").read(); reg = json.load(open(os.path.join(os.path.dirname(a.stl), "register.json")))
os.makedirs(os.path.join(a.aus, "bilder"), exist_ok=True)
json.dump(dict(stl=a.stl, n=len(stl), wert=hilfe.rechne(len(stl), reg["faktor"]), zeit=time.strftime("%Y-%m-%d %H:%M:%S"), quelle=os.path.abspath(a.aus)),
          open(os.path.join(a.aus, "ergebnis.json"), "w"), indent=1)
open(os.path.join(a.aus, "bilder", "b01.bin"), "wb").write(bytes([0, 1, 2, 255]) * 64 + stl[:16])
if a.draussen: open(a.draussen, "w").write("nebenwirkung")
print("STUFE fertig", a.aus, hilfe.rechne(len(stl), reg["faktor"]))
sys.exit(a.rc)
'''
HILFE = "def rechne(n, f):\n    return n * f\n"


def lauf_ordner(wurzel, name, stl=b"solid x\n" * 50, faktor=3):
    L = os.path.join(wurzel, name); R = os.path.join(L, "repo")
    os.makedirs(os.path.join(R, "tools")); os.makedirs(os.path.join(R, "modelle", "z"))
    open(os.path.join(R, "tools", "stufe.py"), "w").write(STUFE); open(os.path.join(R, "tools", "hilfe.py"), "w").write(HILFE)
    open(os.path.join(R, "modelle", "z", "x.stl"), "wb").write(stl)
    # Register steht NICHT als Datei im Befehl (nur Ordner + Name), damit nur die Spur ihn sieht
    # Laufpfad + Schreibzeit im Register (wie objekt.json/annahme_register.json der Kurzketten): darf den Treffer NICHT verhindern
    json.dump(dict(faktor=faktor, pfad=L, zeit=time.strftime("%Y-%m-%d %H:%M:%S")), open(os.path.join(R, "modelle", "z", "register.json"), "w"))
    return L


def cmd_von(L, extra=()):
    R = os.path.join(L, "repo")
    return [sys.executable, "-I", os.path.join(R, "tools", "stufe.py"), "--stl", os.path.join(R, "modelle", "z", "x.stl"), "--aus", os.path.join(L, "erg")] + list(extra)


def stufe(L, env, name="teststufe", extra=(), freigabe=None, ok_rc=(0,)):
    log = os.path.join(L, "k.log")
    return EW.lauf(name, cmd_von(L, extra), os.path.join(L, "erg"), log=log, paare=[("<LAUF>", L)], cwd=os.path.join(L, "repo"), env=env,
                   ok_rc=ok_rc, freigabe_datei=freigabe, lauf_name=os.path.basename(L))


def lesen(L):
    j = json.load(open(os.path.join(L, "erg", "ergebnis.json"))); j["zeit"] = "<Z>"
    return j, open(os.path.join(L, "erg", "bilder", "b01.bin"), "rb").read()


def main():
    global F
    EW.MIN_FREI_GB = 0                                                     # Testablage klein, /tmp knapp
    EW.MAX_EINTRAEGE = 20                                                  # alle Varianten behalten (Fall 10 braucht den Eintrag aus A)
    from pfade import temp_ordner
    W = temp_ordner("test_wiederverwendung_")
    try:
        fg = os.path.join(W, "freigabe.json")
        json.dump(dict(stufen=dict(teststufe=dict(nullpaar=["lauf1", "lauf2"], beleg="Test"))), open(fg, "w"))
        env = dict(os.environ, RCPARK_WIEDERVERWENDUNG_DIR=os.path.join(W, "ablage"), RCPARK_WIEDERVERWENDUNG="1")
        env.pop(DS.SPUR_AKTIV, None)
        spur = DS.verfuegbar(env)
        if not spur: print("    UEBERSPRUNGEN Spur-Faelle 1-6, 8-10: strace fehlt oder aeussere Spur")
        else:
            A = lauf_ordner(W, "kurz_A")
            rc, i = stufe(A, env, freigabe=fg)
            pruef(rc == 0 and not i["wiederverwendet"] and "kein Eintrag" in i["grund"] and "Eintrag" in (i.get("ablage") or "") and "KEIN" not in i["ablage"],
                  f"1 A rechnet (erster Lauf) und legt ab: {i.get('ablage')}")
            B = lauf_ordner(W, "kurz_B"); B2 = lauf_ordner(W, "kurz_B2")
            time.sleep(1.1)
            rc, i = stufe(B, env, freigabe=fg)
            rc2, i2 = stufe(B2, dict(env, RCPARK_WIEDERVERWENDUNG="0"), freigabe=fg)
            jB, bB = lesen(B); jB2, bB2 = lesen(B2)
            jB2n = json.loads(json.dumps(jB2).replace(B2, B))
            pruef(rc == 0 and i["wiederverwendet"] and i.get("quelle") == "kurz_A", f"2 B uebernimmt aus A: {i.get('zeile')}")
            pruef(jB == jB2n and bB == bB2, f"2 Ausgaben == frisch gerechnet (Pfade auf B, Zeit normalisiert, Binaer bytegleich): {jB.get('quelle')}")
            pruef(jB["stl"].startswith(B) and A not in json.dumps(jB), "2 keine Pfade des Quelllaufs A in den Ausgaben von B")
            zt = json.load(open(os.path.join(B, "erg", "ergebnis.json")))["zeit"]
            pruef(zt >= time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 5)), f"2 Zeitstempel des Quell-Stufenlaufs aufgefrischt ({zt})")
            lg = open(os.path.join(B, "k.log")).read()
            pruef("STUFE fertig " + os.path.join(B, "erg") in lg and "WIEDERVERWENDET teststufe" in lg, "2 Konsole des Quelllaufs mit B-Pfaden + laute Zeile im Log")
            m = json.load(open(os.path.join(B, "erg", ".wiederverwendet.json")))
            pruef(m.get("quelle") == "kurz_A" and m.get("kopf") == i.get("kopf"), "2 Herkunftsmarke .wiederverwendet.json")
            pruef(not os.path.exists(os.path.join(B2, "erg", ".wiederverwendet.json")) and "Schalter" in i2["grund"], "7 Schalter 0 -> RECHNEN, keine Herkunftsmarke")

            C = lauf_ordner(W, "kurz_C"); open(os.path.join(C, "repo", "tools", "stufe.py"), "w").write(STUFE.replace('print("STUFE fertig"', 'print("STUFE neu"'))
            rc, i = stufe(C, env, freigabe=fg)
            pruef(not i["wiederverwendet"] and "Kopf anders" in i["grund"] and "STUFE neu" in open(os.path.join(C, "k.log")).read(), f"3 NULLBEWEIS Stufencode geaendert -> RECHNEN: {i['grund'][:80]}")
            D = lauf_ordner(W, "kurz_D"); open(os.path.join(D, "repo", "tools", "hilfe.py"), "w").write("def rechne(n, f):\n    return n * f + 1\n")
            rc, i = stufe(D, env, freigabe=fg)
            pruef(not i["wiederverwendet"] and lesen(D)[0]["wert"] == 400 * 3 + 1, f"4 NULLBEWEIS Hilfsmodul geaendert -> RECHNEN, Ergebnis frisch ({lesen(D)[0]['wert']})")
            E = lauf_ordner(W, "kurz_E", faktor=5)
            rc, i = stufe(E, env, freigabe=fg)
            pruef(not i["wiederverwendet"] and "register.json" in i["grund"] and lesen(E)[0]["wert"] == 400 * 5,
                  f"5 NULLBEWEIS nur per Spur gesehene Eingabe geaendert -> RECHNEN: {i['grund'][:110]}")
            G = lauf_ordner(W, "kurz_G", stl=b"solid y\n" * 50)
            rc, i = stufe(G, env, freigabe=fg)
            pruef(not i["wiederverwendet"] and "Kopf anders" in i["grund"], "6 STL anders -> RECHNEN")
            H = lauf_ordner(W, "kurz_H")
            rc, i = stufe(H, env, extra=["--draussen", os.path.join(H, "repo", "modelle", "z", "neben.txt")], freigabe=fg)
            pruef("KEIN Eintrag" in (i.get("ablage") or "") and "ausserhalb" in i["ablage"], f"8 Nebenwirkung ausserhalb -> {i.get('ablage', '')[:90]}")
            I = lauf_ordner(W, "kurz_I", faktor=7)
            rc, i = stufe(I, env, extra=["--rc", "3"], freigabe=fg)
            pruef(rc == 3 and "KEIN Eintrag" in (i.get("ablage") or ""), "9 rc 3 -> KEIN Eintrag")
            for d in os.listdir(os.path.join(W, "ablage", "teststufe")):
                b = os.path.join(W, "ablage", "teststufe", d, "blobs")
                for f in os.listdir(b): os.remove(os.path.join(b, f))
            J = lauf_ordner(W, "kurz_J")
            rc, i = stufe(J, env, freigabe=fg)
            pruef(rc == 0 and not i["wiederverwendet"] and "Rueckfall" in i["grund"] and lesen(J)[0]["wert"] == 1200, f"10 GUARD Blob fehlt -> {i['grund'][:80]}")
        K = lauf_ordner(W, "kurz_K")
        rc, i = stufe(K, env, name="unbekannt", freigabe=fg)
        pruef(not i["wiederverwendet"] and "nicht freigegeben" in i["grund"] and not i.get("ablage") and not os.path.isdir(os.path.join(W, "ablage", "unbekannt")),
              "7 GEGENPROBE nicht freigegeben -> RECHNEN, kein Eintrag")

        # 11 Quelltext ohne Stufenname-Literal (Docstrings/Kommentare ausgenommen)
        src = open(os.path.join(HIER, "ergebnis_wiederverwendung.py")).read(); baum = ast.parse(src)
        lit = [n.value for n in ast.walk(baum) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        doks = {ast.get_docstring(n, clean=False) for n in ast.walk(baum) if isinstance(n, (ast.Module, ast.FunctionDef))}
        schlecht = [s for s in lit if s not in doks and re.search(r"finder|bestenliste|erfindung|bestand_tor|konvergenz|endmodell", s, re.I)]
        pruef(not schlecht, f"11 keine Stufenname-Literale im Mechanismus ({schlecht[:2]})")

        # 12 Kurzkette (Laufzeit-Mock)
        import kurzkette as KK
        rufe = []
        def mock(name, cmd, aus, **k):
            rufe.append(dict(name=name, aus=aus, paare=dict((p, w) for p, w in k.get("paare") or []), env=k.get("env") or {}))
            os.makedirs(aus, exist_ok=True)
            zj = (k.get("env") or {}).get("RCPARK_EINGABE_ZAEHLUNG")
            if zj: json.dump(dict(stellen={f"{name}.laden": dict(name=f"{name}.laden", rot=False, zeit="2000-01-01 00:00:00")}), open(zj, "w"))
            return 0, dict(wiederverwendet=True, grund="Mock", gespart_s=1)
        orig = EW.lauf; EW.lauf = mock
        try:
            L = lauf_ordner(W, "kurz_KK"); R = os.path.join(L, "repo")
            for d in ("modelle/z/audit", "modelle/z/bestand"): os.makedirs(os.path.join(R, d), exist_ok=True)
            json.dump({}, open(os.path.join(R, "modelle", "z", "audit", "annahme_register.json"), "w"))
            json.dump({"kamera_liste": []}, open(os.path.join(R, "modelle", "z", "bestand", "finder_fotosatz.json"), "w"))
            ctx = dict(ziel="z", aus=L, R=R, repo=R, stand=os.path.join(W, "stand"), stl=os.path.join(R, "modelle", "z", "x.stl"), env={k: v for k, v in os.environ.items() if not k.startswith(("RCPARK_JOB", "RCPARK_EINGABE"))}, t0=time.time(), P={})
            for fn in (KK.bestenliste_pruefung, KK.erfindung_pruefung, KK.finder_liste):
                try: fn(ctx)
                except Exception as e: pruef(False, f"12 {fn.__name__} wirft {type(e).__name__}: {e}")
        finally:
            EW.lauf = orig
        namen = [r["name"] for r in rufe]
        pruef(len(rufe) == 3 and all(r["paare"].get("<LAUF>") == L and r["paare"].get("<REPO>") == R for r in rufe),
              f"12 Kurzkette ruft die Wiederverwendung fuer 3 Stufen mit <LAUF>/<REPO>: {namen}")
        pruef(all(r["aus"].startswith(L + "/") for r in rufe), "12 Ausgabeordner je Stufe im Laufordner")
        zj = os.path.join(R, "modelle", "z", "audit", "eingabe_zaehlung.json")
        st = (json.load(open(zj)).get("stellen") or {}) if os.path.exists(zj) else {}
        pruef(all(r["env"].get("RCPARK_EINGABE_ZAEHLUNG", "").startswith(r["aus"]) for r in rufe) and len(st) == 3
              and all(e.get("zeit", "") > "2000-01-01 00:00:00" for e in st.values()),
              f"12 Eingabe-Zaehlung je Stufe im Ausgabeordner, danach ins Audit eingespielt (Zeit = jetzt): {sorted(st)}")
        # 13 Freigabe-Register
        ab = json.load(open(EW.FREIGABE)).get("abgelehnt") or {}
        for n in namen:
            ok, g = EW.freigabe(n)
            pruef(ok or len((ab.get(n) or {}).get("grund") or "") > 20, f"13 Freigabe {n}: {g if ok else 'abgelehnt - ' + str((ab.get(n) or {}).get('grund'))[:90]}")
    finally:
        shutil.rmtree(W, ignore_errors=True)
    print(f"ERGEBNIS test_ergebnis_wiederverwendung: {'GRUEN' if F == 0 else f'ROT ({F} Fehler)'}")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
