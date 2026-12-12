#!/usr/bin/env python3
"""test_kurzkette_tiefenprobe.py - Stufe tiefenprobe_flecken in tools/kurzkette.py (11.12.2026, MM79 automatisch, Klassen-Absicherung). Ohne GPU, < 5 s.
  A QUELLTEXT   PRUEFSTUFEN nennt tiefenprobe_flecken; jede Funktion aus PRUEFSTUFEN existiert und wird in auswerten in der Reihenfolge aufgerufen;
                tiefenprobe_kurz NACH finder_liste; 'ableiten'-Zeile KURZKETTE PRUEFSTUFEN nennt tiefenprobe_flecken (MM73: Stufe sichtbar).
  B LAEUFT      auswerten (finder_liste an, Finder-Attrappe) ruft die Stufe GENAU EINMAL mit --liste <Finder-Liste> --stl <STL> --aus <aus>/tiefenprobe;
                Ergebnisfeld tiefenprobe mit Kopie im eigenen Audit, kein Rot. ROT-PROBE: auswerten ohne Aufruf (Stufe ausgehaengt) -> ausgaben_fehlen 'tiefenprobe'.
  C GRENZEN     veraltetes STL / andere Liste / Finder-Liste angefasst / Kopie nicht additiv / nichts gemessen -> ROT 'TIEFENPROBE ...'; Schalter aus -> kein Rot,
                Zeile AUS; Finder nicht gelaufen -> kein zweites Rot (Folge); Buchung GPU < Budget gpu_budget.txt -> CPU (laut).
  D BILANZ      abweichung_bilanz.tiefenprobe_anlegen + pakete: Paket mit tiefenprobe 'abweichung' vor schwererem Paket, Schwere unveraendert; Kopie mit anderer
                liste_sha1 -> 'TIEFENPROBE VERALTET', Reihenfolge nur nach Schwere.
Rot mit altem Stand: tiefenprobe_kurz/PRUEFSTUFEN/tiefenprobe_pfad gab es nicht (Stufe lief nie = MM79 nicht_automatisch).
Aufruf: python3 -I tools/test_kurzkette_tiefenprobe.py  (rc 0 gruen, 1 rot)"""
import os, sys, json, time, shutil, hashlib, io, contextlib, copy

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []
def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def sha(p): return hashlib.sha1(open(p, "rb").read()).hexdigest()


def nachprobe_attrappe(aufrufe, urteile=("abweichung", "passt"), stl_falsch=False, liste_falsch=False, anfassen=False, nicht_additiv=False):
    """Spielt tools/tiefenprobe_flecken.py nachprobe: liest --liste, schreibt --aus_liste mit Spalte + Kopf (wie das Werkzeug)."""
    def f(cmd, aus):
        aufrufe.append(cmd); g = lambda k: cmd[cmd.index(k) + 1]
        lj, stl, kopie = g("--liste"), g("--stl"), g("--aus_liste"); os.makedirs(aus, exist_ok=True)
        L = json.load(open(lj)); kant = [b for b in L["befunde"] if b.get("art") in ("zuviel_kante", "umriss_innen", "versetzt")]
        for b, u in zip(kant, list(urteile) + ["passt"] * len(kant)): b["tiefenprobe"] = dict(urteil=u, versatz_m=0.3 if u == "abweichung" else (None if u == "unbestimmt" else 0.04))
        if nicht_additiv: L["befunde"][0]["schwere"] = 9.0
        c = {}
        for b in kant: c[b["tiefenprobe"]["urteil"]] = c.get(b["tiefenprobe"]["urteil"], 0) + 1
        nm = c.get("unbestimmt", 0)
        L["tiefenprobe_nachprobe"] = dict(stl_sha1="0" * 40 if stl_falsch else sha(stl), liste_sha1="1" * 40 if liste_falsch else sha(lj),
                                          zaehlung=dict(kantenflecken=len(kant), gemessen=len(kant) - nm, nicht_messbar=nm,
                                                        nicht_messbar_gruende={"zu wenig Nahkameras": nm} if nm else {}, urteile=c))
        json.dump(L, open(kopie, "w"), indent=1)
        if anfassen: open(lj, "a").write(" ")
        return 0
    return f


def main():
    import kurzkette as KK, abweichung_bilanz as AB
    d = __import__("pfade").temp_ordner("kk_tiefenprobe_")
    # ---------------- A Quelltext
    print("A Quelltext / Ableitung")
    src = open(os.path.join(HIER, "kurzkette.py")).read(); a_src = src[src.index("def auswerten("):src.index("def _zonen(")]
    ps = getattr(KK, "PRUEFSTUFEN", ())
    pruef(any(n == "tiefenprobe_flecken" and fn == "tiefenprobe_kurz" for n, fn, _ in ps), f"PRUEFSTUFEN nennt tiefenprobe_flecken ({[n for n, _, _ in ps]})")
    import re
    pos = [(lambda m: m.start() if m else -1)(re.search(r"\b" + fn + r"\)?\(", a_src)) for _, fn, _ in ps]       # direkt 'fn(' oder '(... or fn)('

    pruef(all(hasattr(KK, fn) for _, fn, _ in ps) and all(p >= 0 for p in pos) and pos == sorted(pos),
          f"jede Pruefstufe existiert und wird in auswerten in PRUEFSTUFEN-Reihenfolge aufgerufen ({dict(zip([fn for _, fn, _ in ps], pos))})")
    out = io.StringIO()
    with contextlib.redirect_stdout(out): KK.ableitung_melden(dict(ergaenzt={}, plan={}, nicht_geprueft=[], laufen=[], sekunden=0))
    pruef(any(z.startswith("KURZKETTE PRUEFSTUFEN") and "tiefenprobe_flecken" in z for z in out.getvalue().splitlines()), "ableiten-Zeile KURZKETTE PRUEFSTUFEN ... tiefenprobe_flecken")

    # ---------------- Kontext wie test_kurzkette_waechter
    repo = os.path.join(d, "repo"); os.makedirs(os.path.join(repo, "tools"))
    def ctx_b(name, finder=True, **k):
        H = os.path.join(d, name); A = os.path.join(H, "repo", "modelle", "obj", "audit"); os.makedirs(A); t0 = time.time() - 5
        open(os.path.join(H, "kurzkette.log"), "w").write("ERGEBNIS DES TEILBAUS: test\n")
        stl = os.path.join(H, "repo", "modelle", "stl", "obj_1-87.stl"); os.makedirs(os.path.dirname(stl)); open(stl, "wb").write(b"solid x " + name.encode())
        json.dump(dict(x=61, N=75), open(os.path.join(A, "bauweise_bilanz.json"), "w")); json.dump(dict(x=61, N=75), open(os.path.join(H, "bz.json"), "w"))
        json.dump(dict(rueckschritt=[], zonen={}), open(os.path.join(A, "bestand_tor.json"), "w")); json.dump({}, open(os.path.join(A, "hand_vergleich.json"), "w"))
        lj = os.path.join(A, "abweichungen_liste.json")
        json.dump(dict(finder_version="fv1", stl_sha1=sha(stl)[:16], anzahl=3, befunde=[dict(art="zuviel_kante", schwere=0.2, mitte=[0, 0, 1], kasten=[[0, 0, 0], [1, 1, 1]]),
                  dict(art="fehlt_kante", schwere=0.9, mitte=[5, 0, 1], kasten=[[5, 0, 0], [6, 1, 1]]), dict(art="umriss_innen", schwere=0.5, mitte=[0, 9, 1], kasten=[[0, 9, 0], [1, 9, 1]])]),
                  open(lj, "w"), indent=1)
        FL = dict(zeile="FINDER-ARBEITSLISTE: test", json=lj)
        c = dict(ziel="obj", stand=d, repo=repo, fotos=3, wurzel=os.path.join(d, "w_" + name), ziel_min=60, t0=t0, rot=[], C0=dict(head="", sauber=True, geaendert=[]),
                 P=dict(laufen=[], veraltet=[], zonen=["z"], daten=H, bauteil="kurzkette"), BT_stand=[], aus=H, bz=os.path.join(H, "bz.json"),
                 R=os.path.join(H, "repo"), stl=stl, rk=0, t_k=1, t_kopie=1, getrennt=False, env=dict(os.environ), finder_liste=finder,
                 kanten_guete_fn=lambda c_: ([], dict(zeile="KANTENBELEG AUS (Test)")))
        c.update(k); return c, FL
    OHNE = lambda c: ([], dict(rc=0))
    def pr_attr(cmd, aus):
        j = cmd[cmd.index("--json") + 1]; json.dump(dict(befunde=[], zaehl={}), open(j, "w")); return 0

    # ---------------- B laeuft in auswerten
    print("B Stufe laeuft in auswerten")
    auf = []; c, FL = ctx_b("b", tiefenprobe_lauf_fn=nachprobe_attrappe(auf))
    fl_alt = KK.finder_liste; KK.finder_liste = lambda c_, **k_: ([], FL)            # Finder-Attrappe (auswerten ruft finder_liste(ctx) direkt)
    try:
        with contextlib.redirect_stdout(io.StringIO()) as o: E = KK.auswerten(c, besten_fn=OHNE, pruefer_fn=pr_attr)
    finally: KK.finder_liste = fl_alt
    cmd = auf[0] if auf else []
    pruef(len(auf) == 1 and cmd[cmd.index("--liste") + 1] == FL["json"] and cmd[cmd.index("--stl") + 1] == c["stl"] and "nachprobe" in cmd
          and cmd[cmd.index("--aus") + 1] == os.path.join(c["aus"], "tiefenprobe"), f"Stufe genau einmal mit Finder-Liste/STL/eigenem Ausgabeordner ({len(auf)} Aufrufe)")
    tp = E.get("tiefenprobe") or {}; kop = AB.tiefenprobe_pfad(FL["json"])
    pruef(tp.get("json") == kop and os.path.isfile(kop) and kop.startswith(c["aus"]) and not any("TIEFENPROBE" in r for r in E["rot"]),
          f"Feld tiefenprobe, Kopie im eigenen Audit {kop}, kein Rot ({E['rot']})")
    pruef("tiefenprobe" not in " ".join(E.get("ausgaben_fehlen") or []) and "KURZKETTE TIEFENPROBE:" in o.getvalue()
          and [e["nr"] for e in tp.get("abweichung_vorn") or []] == [0], f"Zeile 'KURZKETTE TIEFENPROBE:', abweichung zuerst #0, nicht als fehlend ({tp.get('zeile')})")
    # ROT-PROBE: Stufe ausgehaengt (Aufruf fehlt) -> ausgaben_pruefen meldet sie
    c2, _ = ctx_b("b_aus"); fe = KK.ausgaben_pruefen(c2, dict(eingabeverlust=dict(rc=0), finder_liste=dict(json=FL["json"])))
    pruef(any(f_.startswith("tiefenprobe") for f_ in fe), f"Stufe lief nie -> ausgaben_fehlen 'tiefenprobe' ({fe})")

    # ---------------- C Grenzen
    print("C Grenzfaelle tiefenprobe_kurz")
    def fall(name, **attr):
        a_ = []; c_, FL_ = ctx_b(name); r, i = KK.tiefenprobe_kurz(c_, FL_, lauf_fn=nachprobe_attrappe(a_, **attr)); return r, i, c_, FL_
    for name, attr, wort in (("c_stl", dict(stl_falsch=True), "stl_sha1"), ("c_liste", dict(liste_falsch=True), "liste_sha1"),
                             ("c_anf", dict(anfassen=True), "VERAENDERT"), ("c_add", dict(nicht_additiv=True), "NICHT additiv")):
        r, i, _, _ = fall(name, **attr)
        pruef(len(r) == 1 and r[0].startswith("TIEFENPROBE NICHT GELAUFEN") and wort in r[0] and i.get("nicht_gelaufen"), f"{name}: ROT mit '{wort}' ({r[:1]})")
    r, i, _, _ = fall("c_nm", urteile=("unbestimmt", "unbestimmt"))
    pruef(len(r) == 1 and r[0].startswith("TIEFENPROBE NICHT MESSBAR: alle 2"), f"alle Kantenflecken ohne Urteil -> ROT ({r[:1]})")
    r, i, _, _ = fall("c_teil", urteile=("abweichung", "unbestimmt"))
    pruef(not r and "NICHT MESSBAR 1 von 2" in i["zeile"], f"Teilverlust laut in der Zeile, kein Rot ({i['zeile'][:160]})")
    c_, FL_ = ctx_b("c_schalter", tiefenprobe=False); a_ = []; r, i = KK.tiefenprobe_kurz(c_, FL_, lauf_fn=nachprobe_attrappe(a_))
    pruef(not r and not a_ and i["zeile"].startswith("TIEFENPROBE AUS") and not any(f_.startswith("tiefenprobe") for f_ in KK.ausgaben_pruefen(c_, dict(eingabeverlust=dict(rc=0), tiefenprobe=i))),
          "Schalter aus -> kein Aufruf, kein Rot, kein Fehlen")
    c_, _ = ctx_b("c_folge"); r, i = KK.tiefenprobe_kurz(c_, dict(nicht_gelaufen=True, zeile="FINDER-LISTE NICHT GELAUFEN"), lauf_fn=nachprobe_attrappe([]))
    pruef(not r and i.get("folge"), "Finder nicht gelaufen -> kein zweites Rot (Folge)")
    b = KK.gpu_budget_mb("tiefenprobe_flecken.py")
    c_, FL_ = ctx_b("c_gpu", env=dict(os.environ, RCPARK_JOB="1", RCPARK_GPU_MB="100")); r, i = KK.tiefenprobe_kurz(c_, FL_, lauf_fn=nachprobe_attrappe([]))
    pruef(b == 700 and not r and i["geraet"].startswith("CPU: Buchung GPU 100 < Budget 700"), f"Budget aus gpu_budget.txt {b} MiB, Buchung kleiner -> CPU laut ({i.get('geraet')})")

    # ---------------- D Bilanz-Reihenfolge
    print("D abweichung_bilanz: Reihenfolge, Frische per Inhalt")
    c_, FL_ = ctx_b("d"); KK.tiefenprobe_kurz(c_, FL_, lauf_fn=nachprobe_attrappe([]))
    inhalt = open(FL_["json"], "rb").read(); d0 = json.loads(inhalt); z = AB.tiefenprobe_anlegen(d0, inhalt, FL_["json"])
    P = AB.pakete([dict(b, id=i, spur=f"s{i}", seite="w") for i, b in enumerate(d0["befunde"])], 0.5)
    pruef(z.startswith("TIEFENPROBE:") and P[0]["flecken"][0]["id"] == 0 and P[0]["tiefe_abweichung"] == 1 and P[0]["schwere"] == 0.2,
          f"Paket mit tiefenprobe abweichung (S 0,2) vor S 0,9, Schwere unveraendert ({[(p['flecken'][0]['id'], p['schwere']) for p in P]}; {z[:80]})")
    alt = inhalt.replace(b'"fv1"', b'"fv2"'); d1 = json.loads(alt); z1 = AB.tiefenprobe_anlegen(d1, alt, FL_["json"])
    P1 = AB.pakete([dict(b, id=i, spur=f"s{i}", seite="w") for i, b in enumerate(d1["befunde"])], 0.5)
    pruef(z1.startswith("TIEFENPROBE VERALTET") and P1[0]["flecken"][0]["id"] == 1, f"andere Liste -> VERALTET, nur Schwere ({z1[:60]})")
    pruef(AB.tiefenprobe_anlegen(dict(befunde=[]), b"{}", os.path.join(d, "x", "abweichungen.json")).startswith("TIEFENPROBE FEHLT"), "keine Kopie -> laut FEHLT")

    # 12.12.2026 Laufzeit Schritt 4: liste_sha1 ohne Laufordner (Nullpaar 143432/152822: Listen nur in stl/objekt/bild-Pfaden verschieden)
    def _liste(lauf, fv="fv1"):
        p = os.path.join(d, lauf, "finder", "liste", "abweichungen.json"); os.makedirs(os.path.dirname(p), exist_ok=True)
        r = os.path.join(d, lauf)
        json.dump(dict(stl=f"{r}/repo/modelle/stl/m.stl", objekt=f"{r}/repo/modelle/o/objekt.json", finder_version=fv,
                       befunde=[dict(art="fehlt_kante", bild=f"{r}/finder/liste/bilder/b001.jpg")]), open(p, "w")); return p
    a_, b_, c_ = _liste("kurz_A"), _liste("kurz_B"), _liste("kurz_C", fv="fv2")
    pruef(AB.liste_sha1(a_) == AB.liste_sha1(b_), "liste_sha1: gleicher Inhalt in anderem Laufordner -> gleich (Uebernahme moeglich)")
    pruef(AB.liste_sha1(a_) != AB.liste_sha1(c_), "liste_sha1: anderer Inhalt -> verschieden (keine falsche Frische)")
    o_ = os.path.join(d, "ohne_stl.json"); open(o_, "w").write('{"befunde": []}')
    pruef(AB.liste_sha1(o_) == hashlib.sha1(open(o_, "rb").read()).hexdigest(), "liste_sha1: ohne stl-Feld = roh (gleiche Strenge wie vorher)")

    shutil.rmtree(d, ignore_errors=True)
    print(f"test_kurzkette_tiefenprobe: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
