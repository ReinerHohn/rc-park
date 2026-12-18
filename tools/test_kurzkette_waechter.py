#!/usr/bin/env python3
"""test_kurzkette_waechter.py - Kurzkette: STARTWAECHTER, Messpruefer-Aufruf, Pruefung 'erwartete Ausgaben vorhanden' (08.12.2026).
WARUM: Kurzkette 1208f lief mit kurzkette.py aus dem HAUPTORDNER, die Repo-Kopie kam aus dem Sammelzweig -> der alte Orchestrator kannte die Stufen
finder_liste/eingabeverlust nicht, beide fehlten STILL im Ergebnis; tools/methoden_messpruefer.py (52 Befunde im Rueckblick) lief nach keinem Kurzlauf.
Synthetisch, ohne GPU, < 10 s:
  A startwaechter(repo, datei): Orchestrator aus dem Repo -> Zeile 'KURZKETTE CODE: ...', kein Rot; aus anderem Ordner mit anderem Inhalt (Fall 1208f) -> ROT;
    anderer Ordner, gleicher Inhalt -> kein Rot, Zeile nennt beide Pfade.
  B auswerten(..., pruefer_fn=Attrappe): Feld 'messpruefer' in kurzkette_ergebnis.json (Zeile, Zaehlung, json); Messpruefer ist KEIN Rot-Kriterium (gruen/rot/
    warnung bitgleich mit und ohne 'hoch'-Befund), WARNUNG-Zeile gedruckt; alle bisherigen Felder unveraendert vorhanden.
  C ausgaben_pruefen: fehlt urteil/messpruefer/finder_liste/eingabeverlust -> Feld 'ausgaben_fehlen' + laute Zeile 'KURZKETTE AUSGABE FEHLT'.
rc 0 = gruen, 1 = FEHLER."""
import os, sys, io, json, time, shutil, tempfile, subprocess, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []


def pruef(b, t):
    print(("ok   " if b else "FEHLER ") + t)
    if not b: F.append(t)


def git(r, *a): return subprocess.run(["git", "-C", r, *a], capture_output=True, text=True).stdout.strip()


def main():
    import kurzkette as KK
    d = __import__("pfade").temp_ordner("kk_waechter_")
    repo = os.path.join(d, "repo"); os.makedirs(os.path.join(repo, "tools"))
    src = open(os.path.join(HIER, "kurzkette.py"), "rb").read()
    open(os.path.join(repo, "tools", "kurzkette.py"), "wb").write(src)
    git(repo, "init", "-q"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x")
    haupt = os.path.join(d, "haupt", "tools"); os.makedirs(haupt)
    # ---- A Startwaechter
    if not hasattr(KK, "startwaechter"): pruef(False, "A kurzkette.startwaechter fehlt")
    else:
        z, r = KK.startwaechter(repo, os.path.join(repo, "tools", "kurzkette.py"))
        pruef(z.startswith("KURZKETTE CODE: kurzkette.py aus ") and "Repo-Kopie von " + os.path.realpath(repo) in z and git(repo, "rev-parse", "HEAD")[:8] in z and not r,
              f"A Orchestrator aus dem Repo -> Zeile, kein Rot ({z}; {r})")
        open(os.path.join(haupt, "kurzkette.py"), "wb").write(src.replace(b"def finder_liste", b"def finder_liste_ALT"))
        z, r = KK.startwaechter(repo, os.path.join(haupt, "kurzkette.py"))
        pruef(bool(r) and "nicht aus dem Repo" in r[0] and haupt in z, f"A Fall 1208f: Orchestrator aus anderem Ordner, anderer Inhalt -> ROT ({r})")
        open(os.path.join(haupt, "kurzkette.py"), "wb").write(src)
        z, r = KK.startwaechter(repo, os.path.join(haupt, "kurzkette.py"))
        pruef(not r and "inhaltsgleich" in z, f"A anderer Ordner, gleicher Inhalt -> kein Rot, Hinweis ({z})")
    # ---- B Messpruefer als reine Ausgabe
    def ctx_b(name):
        H = os.path.join(d, name); A = os.path.join(H, "repo", "modelle", "obj", "audit"); os.makedirs(A); t0 = time.time() - 5
        open(os.path.join(H, "kurzkette.log"), "w").write("ERGEBNIS DES TEILBAUS: test\n")
        stl = os.path.join(H, "repo", "modelle", "stl", "obj_1-87.stl"); os.makedirs(os.path.dirname(stl)); open(stl, "wb").write(b"x")
        json.dump(dict(x=61, N=75), open(os.path.join(A, "bauweise_bilanz.json"), "w")); json.dump(dict(x=61, N=75), open(os.path.join(H, "bz.json"), "w"))
        json.dump(dict(rueckschritt=[], zonen={}), open(os.path.join(A, "bestand_tor.json"), "w")); json.dump({}, open(os.path.join(A, "hand_vergleich.json"), "w"))
        return dict(ziel="obj", stand=d, repo=repo, fotos=3, wurzel=os.path.join(d, "w_" + name), ziel_min=60, t0=t0, rot=[], C0=KK.codestand(repo),
                    P=dict(laufen=[], veraltet=[], zonen=["z"], daten=H, bauteil="kurzkette"), BT_stand=[], aus=H, bz=os.path.join(H, "bz.json"),
                    R=os.path.join(H, "repo"), stl=stl, rk=0, t_k=1, t_kopie=1, getrennt=False, env=dict(os.environ))
    OHNE_BL = lambda c: ([], dict(rc=0))
    aufrufe = []

    def attrappe(hoch):
        def f(cmd, aus):
            aufrufe.append(cmd); j = cmd[cmd.index("--json") + 1]
            b = [dict(klasse="eingabe_verlust", schwere="hoch" if hoch else "info", ort="x", befund="y", beleg="z")]
            json.dump(dict(werkzeug="tools/methoden_messpruefer.py", befunde=b, zaehl={"eingabe_verlust": 1}), open(j, "w")); return 1 if hoch else 0
        return f
    try:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            e_h = KK.auswerten(ctx_b("b_hoch"), besten_fn=OHNE_BL, pruefer_fn=attrappe(True))
            e_n = KK.auswerten(ctx_b("b_null"), besten_fn=OHNE_BL, pruefer_fn=attrappe(False))
        txt = out.getvalue()
    except TypeError as ex: e_h = e_n = None; txt = ""; pruef(False, f"B auswerten(pruefer_fn=...) fehlt ({ex})")
    if e_h:
        J = json.load(open(os.path.join(d, "b_hoch", "kurzkette_ergebnis.json")))
        mp = J.get("messpruefer") or {}
        pruef(mp.get("n") == 1 and mp.get("hoch") == 1 and os.path.exists(str(mp.get("json"))) and "--lauf" in aufrufe[0] and os.path.join(d, "b_hoch") in aufrufe[0],
              f"B Feld messpruefer in kurzkette_ergebnis.json, Aufruf mit --lauf <aus> ({mp}, {aufrufe[:1]})")
        pruef(e_h["gruen"] == e_n["gruen"] and e_h["rot"] == e_n["rot"] and [w.replace("b_hoch", "b_null") for w in e_h["warnung"]] == e_n["warnung"],
              f"B Messpruefer 'hoch' ist KEIN Rot-Kriterium: gruen/rot/warnung gleich ({e_h['gruen']}/{e_n['gruen']}, {e_h['rot']}, {e_h['warnung']})")
        alt = {"gruen", "rot", "warnung", "zeit", "commit", "repo", "ziel", "stand", "aus", "dauer_min", "sekunden", "kette_rc", "ergebnis_zeile", "stufen",
               "veraltet_nicht_nachgezogen", "ergaenzt", "nicht_geprueft", "bauweise", "bestand", "bestenliste", "fotos_je_zone", "rot_inventar", "eingabeverlust"}
        pruef(alt <= set(J) and set(J) - alt <= {"messpruefer", "ausgaben_fehlen", "finder_liste", "teilstand", "erfindung", "kanten_guete", "massliste_tor", "schalter", "nutzerwahlen", "stufen_cache", "codestand"}, f"B bisherige Felder alle da, neu nur messpruefer/ausgaben_fehlen/teilstand/erfindung (10.12. KET168)/kanten_guete (M1d)/massliste_tor/schalter+nutzerwahlen (16.12. P-D)/stufen_cache (17.12. Cache-Bilanz)/codestand (Anfang/Ende sauber) ({sorted(set(J) - alt)})")
        pruef("WARNUNG METHODEN-MESSPRUEFER" in txt and "1 hoch" in txt, f"B Warnzeile Messpruefer gedruckt ({[z for z in txt.splitlines() if 'MESSPRUEFER' in z][:1]})")
        # ---- C erwartete Ausgaben
        fe = J.get("ausgaben_fehlen")
        pruef(isinstance(fe, list) and any(f_.startswith("eingabeverlust") for f_ in fe) and not any(f_.startswith("messpruefer") for f_ in fe)
              and not any(f_.startswith("finder_liste") for f_ in fe),
              f"C ohne eingabe_zaehlung.json: eingabeverlust fehlt, messpruefer da, finder_liste bewusst aus (kein Fehlen) ({fe})")
        pruef("KURZKETTE AUSGABE FEHLT" in txt and "eingabeverlust" in txt.split("KURZKETTE AUSGABE FEHLT")[-1][:300], "C laute Zeile 'KURZKETTE AUSGABE FEHLT'")
        c = ctx_b("c_finder"); c["finder_liste"] = True
        fe2 = KK.ausgaben_pruefen(c, dict(eingabeverlust=dict(rc=0)))
        pruef(any(f_.startswith("finder_liste") for f_ in fe2) and any(f_.startswith("urteil") for f_ in fe2) and any(f_.startswith("messpruefer") for f_ in fe2),
              f"C Finder eingeschaltet, aber keine Liste/kein Urteil/kein Messpruefer -> alle drei fehlen ({fe2})")
    shutil.rmtree(d, ignore_errors=True)
    print(f"test_kurzkette_waechter: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
