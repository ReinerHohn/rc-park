#!/usr/bin/env python3
"""test_methoden_messpruefer.py - je Mangelklasse eine synthetische ATTRAPPE (enthaelt den Mangel) und eine NULLKONTROLLE (sauber).
Je Klasse: (a) mit ihrem Detektor -> Befund dieser Klasse (gruen), (b) ohne ihren Detektor (alle anderen an) -> der Mangel bleibt unsichtbar (rot =
kein anderer Detektor faengt ihn), (c) Nullkontrolle -> kein Befund dieser Klasse. Keine GPU, < 5 s, nur tmp. rc 0 = alles gut, sonst FEHLER-Zeilen."""
import os, sys, json, time, hashlib, tempfile, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import methoden_messpruefer as M
# 09.12.2026: d_gpu_warnung_ohne_folge (1ae414564) haengt an Klasse ressourcen_brach und las im Test das ECHTE GPU-Wache-Log + befunde_status.json
# (Attrappe 7 statt 3 Befunde, Nullkontrolle rot). Eigener Test dafuer: tools/test_gpu_warnung_befund.py. Hier leeres Log -> nur die Ressourcen-Attrappe.
os.environ["GPU_WARN_LOG"] = os.devnull

FEHLER = []


def ok(bed, text):
    if not bed: FEHLER.append(text); print("FEHLER", text)


def lauf(basis, name, *, N=66, neu=62, stufen=41, stl=b"solid a\nendsolid a\n", sha=None, fv_json="v1", fv_code="v1", zaehlung="sauber",
         log="", tor_json=None, urteil=None, bestenliste=None, rot=("x",)):
    d = os.path.join(basis, name); a = os.path.join(d, "repo", "modelle", "obj", "audit"); t = os.path.join(d, "repo", "tools")
    for p in (a, t, os.path.join(d, "repo", "modelle", "stl"), os.path.join(d, "bestenliste")): os.makedirs(p, exist_ok=True)
    open(os.path.join(d, "repo", "modelle", "stl", "obj_1-87.stl"), "wb").write(stl)
    json.dump(dict(ziel="obj", commit="0" * 40, stand="/stand/A", rot=list(rot), gruen=False, warnung=[], stufen=[{}] * stufen,
                   bauweise=dict(stand=62, N_stand=66, neu=neu, N_neu=N)), open(os.path.join(d, "kurzkette_ergebnis.json"), "w"))
    open(os.path.join(t, "abweichungsfinder.py"), "w").write(f"import numpy\ndef finder_version(ordner=None):\n    return {fv_code!r}\n")
    json.dump(dict(werkzeug="tools/abweichungsfinder.py", finder_version=fv_json, stl_sha1=sha or hashlib.sha1(stl).hexdigest()[:16], befunde=[]),
              open(os.path.join(a, "abweichungen.json"), "w"))
    if zaehlung == "sauber":
        json.dump(dict(stellen={"x.kameras_laden": dict(name="x.kameras_laden", was="Kameras", erwartet=100, gefunden=99, verlust=1, anteil=0.01, schwelle=0.05, rot=False)}),
                  open(os.path.join(a, "eingabe_zaehlung.json"), "w"))
    elif zaehlung == "rot":
        json.dump(dict(stellen={"x.kameras_laden": dict(name="x.kameras_laden", was="Kameras", erwartet=1319, gefunden=426, verlust=893, anteil=0.677, schwelle=0.05, rot=True,
                                                         grund="fotos_dir fehlt im Worktree")}), open(os.path.join(a, "eingabe_zaehlung.json"), "w"))
    open(os.path.join(d, "kurzkette.log"), "w").write(log)
    json.dump(tor_json if tor_json is not None else dict(rot=[], rauschband=0.5), open(os.path.join(a, "x_tor.json"), "w"))
    if urteil is not None: json.dump(urteil, open(os.path.join(d, "urteil.json"), "w"))
    json.dump(bestenliste or dict(rot=[], rauschband=0.5), open(os.path.join(d, "bestenliste", "bestenliste_tor.json"), "w"))
    return d


GUT_URTEIL = dict(zaehl=dict(NEU=0, BESSER=1), zeile="URTEIL", bauteile=dict(zeilen=[]), regionen=[], bestand=[])


def git(repo, *a, env=None):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, env=env).stdout.strip()


def git_repo(basis):
    r = os.path.join(basis, "g"); os.makedirs(os.path.join(r, "tools"))
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    subprocess.run(["git", "init", "-q", "-b", "main", r], check=True, env=env)

    def commit(datei, inhalt, msg):
        p = os.path.join(r, datei); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(inhalt)
        subprocess.run(["git", "-C", r, "add", datei], check=True, env=env); subprocess.run(["git", "-C", r, "commit", "-qm", msg], check=True, env=env)
        return git(r, "rev-parse", "HEAD")
    basis_c = commit("README", "a", "basis")
    git(r, "checkout", "-qb", "fixzweig"); fix = commit("tools/x.py", "print(1)\n", "fix(x): Eingang")
    beleg = commit("Doku/x.md", "beleg\n", "X gebaut (Beleg)")
    git(r, "checkout", "-q", "main"); main2 = commit("tools/y.py", "print(2)\n", "Neuschreibung: gleicher Betreff")
    git(r, "checkout", "-qb", "altzweig", basis_c); commit("tools/y.py", "print(3)\n", "Neuschreibung: gleicher Betreff")   # anderer Patch, gleicher Betreff
    git(r, "checkout", "-qb", "neuzweig", "main"); commit("tools/z.py", "print(4)\n", "wirklich neu")
    git(r, "checkout", "-q", "main")
    return r, dict(basis=basis_c, fix=fix, beleg=beleg, main2=main2, env=env, commit=commit)


def klassen(bf): return {b["klasse"] for b in bf}


def pruef_klasse(k, attrappe_kw, null_kw):
    """(a) mit Detektor Befund, (b) ohne Detektor kein Befund dieser Klasse, (c) Nullkontrolle kein Befund."""
    alle_ausser = set(M.KLASSEN) - {k}
    mit = [b for b in M.pruefen(nur={k}, **attrappe_kw) if b["klasse"] == k]
    ohne = [b for b in M.pruefen(nur=alle_ausser, **attrappe_kw) if b["klasse"] == k]
    null = [b for b in M.pruefen(nur={k}, **null_kw) if b["klasse"] == k]
    ok(len(mit) >= 1, f"{k}: Attrappe ohne Befund (Detektor sieht den Mangel nicht)")
    ok(len(ohne) == 0, f"{k}: ohne eigenen Detektor trotzdem Befund dieser Klasse ({ohne[:1]})")
    ok(len(null) == 0, f"{k}: Nullkontrolle meldet {[M.zeile(b) for b in null][:2]}")
    for b in mit:
        ok(all(b.get(f) for f in ("klasse", "schwere", "ort", "befund", "beleg")), f"{k}: Befund unvollstaendig {b}")
    print(f"  {k}: Attrappe {len(mit)} Befund(e) [{', '.join(sorted({b['schwere'] for b in mit}))}], ohne Detektor 0, Nullkontrolle 0" if mit and not null and not ohne
          else f"  {k}: ROT")
    return mit


def main():
    t0 = time.time()
    with tempfile.TemporaryDirectory() as T:
        jetzt = time.strftime("%Y%m%d_%H%M%S", time.localtime(time.time() - 60))
        # 1 eingabe_verlust: rote Ladestelle + Log-Warnung; Nullkontrolle: Zaehlung ohne Verlust ueber Schwelle, leeres Log
        a = lauf(T, f"ev_kurz_{jetzt}", zaehlung="rot", log="WARNUNG kameras_laden: 400 von 1351 Kameras ohne Bild\n")
        n = lauf(T, f"evn_kurz_{jetzt}")
        b = pruef_klasse("eingabe_verlust", dict(laeufe=[a]), dict(laeufe=[n]))
        ok(any("893 von 1319" in x["befund"] for x in b) and any("400 von 1351" in x["befund"] for x in b), "eingabe_verlust: Zahl aus Zaehlung UND Log erwartet")
        u = lauf(T, f"evu_kurz_{jetzt}", zaehlung=None)
        ok(any("KEINE Eingabezaehlung" in x["befund"] for x in M.pruefen(laeufe=[u], nur={"eingabe_verlust"})), "eingabe_verlust: fehlende Zaehlung muss gemeldet werden")
        # 2 veraltete_kopie: stl_sha1 einer alten STL; Nullkontrolle: passender Hash
        a = lauf(T, f"vk_kurz_{jetzt}", sha="2d89b781fe4d17d6"); n = lauf(T, f"vkn_kurz_{jetzt}")
        b = pruef_klasse("veraltete_kopie", dict(laeufe=[a]), dict(laeufe=[n]))
        ok(any(x["schwere"] == "hoch" for x in b), "veraltete_kopie: Kopie mit Laufzeitstempel muss 'hoch' sein")
        # 3 messgeraet_wechsel: finder_version im Ergebnis != Funktion im Code des Laufs
        a = lauf(T, f"mg_kurz_{jetzt}", fv_json="9abff42e2d5d", fv_code="a8d6dbda370c"); n = lauf(T, f"mgn_kurz_{jetzt}")
        pruef_klasse("messgeraet_wechsel", dict(laeufe=[a]), dict(laeufe=[n]))
        # 4 messlatte_bewegt: Nenner 66 -> 60 und Stufen 41 -> 63; Nullkontrolle: gleiche Latte
        a1 = lauf(T, f"ml1_kurz_{jetzt}"); a2 = lauf(T, f"ml2_kurz_{jetzt}", N=60, neu=56, stufen=63)
        n1 = lauf(T, f"mln1_kurz_{jetzt}"); n2 = lauf(T, f"mln2_kurz_{jetzt}")
        b = pruef_klasse("messlatte_bewegt", dict(laeufe=[a1, a2]), dict(laeufe=[n1, n2]))
        ok(any("Nenner N 66 -> 60" in x["befund"] for x in b), "messlatte_bewegt: Nennerwechsel 66 -> 60 nicht genannt")
        ej = os.path.join(a1, "kurzkette_ergebnis.json"); E = json.load(open(ej)); E["nicht_geprueft"] = ["Stufe x: Werkzeug geaendert - nicht teilbar"]
        json.dump(E, open(ej, "w"))
        ok(any("MISCHSTAND" in x["befund"] for x in M.pruefen(laeufe=[a1], nur={"messlatte_bewegt"})), "messlatte_bewegt: Mischstand (nicht_geprueft) nicht gemeldet")
        # 5 fix_nicht_in_stand + 7 fehlalarm_inventur: synthetisches git
        r, G = git_repo(T)
        b = pruef_klasse("fix_nicht_in_stand", dict(repo=r, pruefstaende=["main"], commits=[("FIX1", G["fix"]), ("BELEG1", G["beleg"])]),
                         dict(repo=r, pruefstaende=["fixzweig"], commits=[("FIX1", G["fix"])]))
        ok(any(x["schwere"] == "hoch" and "CODE" in x["befund"] for x in b) and any(x["schwere"] == "niedrig" and "Beleg" in x["befund"] for x in b),
           "fix_nicht_in_stand: Code-Commit hoch, Beleg-Commit niedrig erwartet")
        b = pruef_klasse("fehlalarm_inventur", dict(repo=r, basis="main", zweige=["altzweig"]), dict(repo=r, basis="main", zweige=["neuzweig"]))
        ok(any("1 mit gleichem Betreff" in x["befund"] for x in b), "fehlalarm_inventur: 1 Fehlalarm erwartet")
        # 6 tor_nur_rot: Lauf ohne urteil.json; Nullkontrolle: urteil.json mit BESSER-Ausgang
        a = lauf(T, f"tr_kurz_{jetzt}"); n = lauf(T, f"trn_kurz_{jetzt}", urteil=GUT_URTEIL)
        pruef_klasse("tor_nur_rot", dict(laeufe=[a]), dict(laeufe=[n]))
        td = os.path.join(T, "tools_a"); os.makedirs(td); open(os.path.join(td, "x_tor.py"), "w").write("print('ROT')\n")
        tn = os.path.join(T, "tools_n"); os.makedirs(tn); open(os.path.join(tn, "x_tor.py"), "w").write("print('ROT oder BESSER', 'Rauschband')\n")
        ok(M.d_tor_nur_rot(None, td) and not M.d_tor_nur_rot(None, tn), "tor_nur_rot: statische Werkzeug-Pruefung falsch")
        # 8 rauschband_fehlt: Tor-Ergebnis ohne Rauschband/Nullkontrolle
        a = lauf(T, f"rb_kurz_{jetzt}", tor_json=dict(rot=["a"], schwelle=0.3)); n = lauf(T, f"rbn_kurz_{jetzt}")
        pruef_klasse("rauschband_fehlt", dict(laeufe=[a]), dict(laeufe=[n]))
        ok(M.d_rauschband_fehlt(None, td) and not M.d_rauschband_fehlt(None, tn), "rauschband_fehlt: statische Werkzeug-Pruefung falsch")
        # 9 bericht_zahl_ungeprueft: Bericht nennt 61/65, Rohdatei sagt 62/66
        a = lauf(T, f"bz_kurz_{jetzt}"); ber = os.path.join(T, "bericht.md"); open(ber, "w").write("Ergebnis: BAUWEISE 61/65, 41 Stufen\n")
        bn = os.path.join(T, "bericht_n.md"); open(bn, "w").write("Ergebnis: BAUWEISE 62/66, 41 Stufen\n")
        pruef_klasse("bericht_zahl_ungeprueft", dict(laeufe=[a], bericht=ber), dict(laeufe=[a], bericht=bn))
        ej = os.path.join(a, "kurzkette_ergebnis.json")
        ok(M.d_bericht_zahl("", [], [f"{ej}::bauweise.N_neu==60"]) and not M.d_bericht_zahl("", [], [f"{ej}::bauweise.N_neu==66"]), "bericht_zahl: --behauptung falsch")
        # 10 ressourcen_brach: Root 95 %, rcdaten 3 GB frei, Maschine idle bei offenen Befunden; Nullkontrolle gesund + beschaeftigt
        RA = dict(root_pct=95, frei_gb={"/media/oem/rcdaten": 3.0}, last=0.2, kerne=28, gpu_pct=0, buchungen=0, offen=12)
        RN = dict(root_pct=80, frei_gb={"/media/oem/rcdaten": 200.0}, last=0.2, kerne=28, gpu_pct=0, buchungen=2, offen=12)
        b = pruef_klasse("ressourcen_brach", dict(R=RA), dict(R=RN))
        ok(len(b) == 3, f"ressourcen_brach: 3 Befunde (Root, Platte, brach) erwartet, {len(b)}")
        a = lauf(T, f"rs_kurz_{jetzt}", log="platz_pruefen: rc 3 (VORAB VERWEIGERT)\n")
        ok(any("Ressourcen-Stopp" in x["befund"] for x in M.pruefen(laeufe=[a], R=RN, nur={"ressourcen_brach"})), "ressourcen_brach: Platz-Stopp im Log nicht gefunden")
        # 11 unerklaerte_aenderung: Bauweise 62 -> 56 ohne Urteil; Nullkontrolle: gleiche Werte; erklaert: Urteil nennt NEU mit Grund
        a1 = lauf(T, f"ua1_kurz_{jetzt}"); a2 = lauf(T, f"ua2_kurz_{jetzt}", neu=56)
        n1 = lauf(T, f"uan1_kurz_{jetzt}"); n2 = lauf(T, f"uan2_kurz_{jetzt}")
        pruef_klasse("unerklaerte_aenderung", dict(laeufe=[a1, a2]), dict(laeufe=[n1, n2]))
        e2 = lauf(T, f"uae2_kurz_{jetzt}", neu=56, urteil=dict(GUT_URTEIL, bauteile=dict(zeilen=[dict(ampel="NEU", id="fenster f03", grund="vektor -> WEG")])))
        ok(not M.d_unerklaerte_aenderung(M.lauf_lesen(a1), M.lauf_lesen(e2)), "unerklaerte_aenderung: vom Urteil erklaerte Aenderung trotzdem gemeldet")
        # 12 W1 (09.12.): Detektoren lesen die ECHTE Finder-Ausgabe des Laufs, nicht die Repo-Kopie audit/abweichungen.json
        fa = lauf(T, f"fa_kurz_{jetzt}", sha="2d89b781fe4d17d6", fv_json="9abff42e2d5d", fv_code="4353a99f5539")      # Kopie alt (Repo 07.12.)
        os.makedirs(os.path.join(fa, "finder", "liste"))
        echt = hashlib.sha1(b"solid a\nendsolid a\n").hexdigest()[:16]
        json.dump(dict(werkzeug="tools/abweichungsfinder.py", finder_version="4353a99f5539", stl_sha1=echt), open(os.path.join(fa, "finder", "liste", "abweichungen.json"), "w"))
        ok(not M.pruefen(laeufe=[fa], nur={"veraltete_kopie", "messgeraet_wechsel"}), "W1: Lauf mit echter Finder-Ausgabe (sha/Version passen) trotz alter Repo-Kopie gemeldet")
        fb = lauf(T, f"fb_kurz_{jetzt}", sha="2d89b781fe4d17d6", fv_json="9abff42e2d5d", fv_code="4353a99f5539"); os.makedirs(os.path.join(fb, "finder", "liste"))
        json.dump(dict(werkzeug="tools/abweichungsfinder.py", finder_version="4353a99f5539", stl_sha1="2d89b781fe4d17d6"), open(os.path.join(fb, "finder", "liste", "abweichungen.json"), "w"))
        ok(any(x["klasse"] == "veraltete_kopie" and x["ort"].endswith(":abweichungen.json") for x in M.pruefen(laeufe=[fb], nur={"veraltete_kopie"})),
           "W1 Nullkontrolle: ECHTER Altstand in der Finder-Ausgabe muss weiter gemeldet werden")
        fc = lauf(T, f"fc_kurz_{jetzt}", fv_json="1111", fv_code="4353a99f5539"); os.makedirs(os.path.join(fc, "finder", "liste"))
        json.dump(dict(werkzeug="tools/abweichungsfinder.py", finder_version="1111", stl_sha1=echt), open(os.path.join(fc, "finder", "liste", "abweichungen.json"), "w"))
        ok(any(x["klasse"] == "messgeraet_wechsel" for x in M.pruefen(laeufe=[fc], nur={"messgeraet_wechsel"})), "W1 Nullkontrolle: falsche finder_version der Finder-Ausgabe muss gemeldet werden")
        # W1 fix_nicht_in_stand: gleicher Patch unter anderem Hash (cherry-pick) = im Stand; abweichender Patch bleibt gemeldet
        git(r, "checkout", "-q", "main"); git(r, "cherry-pick", G["fix"]); git(r, "checkout", "-qb", "fix2", G["basis"])
        fix2 = G["commit"]("tools/w.py", "print(7)\n", "fix(w)")
        git(r, "checkout", "-q", "main")
        ok(git(r, "rev-parse", "main") != G["fix"] and subprocess.run(["git", "-C", r, "merge-base", "--is-ancestor", G["fix"], "main"]).returncode == 1, "W1 Aufbau: Fix darf kein Vorfahr, nur Patch-Aequivalent sein")
        ok(not M.pruefen(repo=r, pruefstaende=["main"], commits=[("FIX1", G["fix"])], nur={"fix_nicht_in_stand"}), "W1: cherry-picked Fix (anderer Hash, gleicher Patch) als fehlend gemeldet")
        ok(M.pruefen(repo=r, pruefstaende=["main"], commits=[("FIX2", fix2)], nur={"fix_nicht_in_stand"}), "W1 Nullkontrolle: echt fehlender Fix wird nicht mehr gemeldet")
        # 12 quelle_falsch (statisch) und 13 byte_gleich_bei_codewechsel
        ok(not M.d_quelle_falsch(), "quelle_falsch: der Messpruefer selbst liest die Repo-Kopie direkt")
        ok(M.d_quelle_falsch("def d_x(L):\n    return open(os.path.join(L['audit'], 'abweichungen.json'))\n") and not M.d_quelle_falsch("def d_x(L):\n    return finder_ausgabe(L)\n"),
           "quelle_falsch: Attrappe/Nullkontrolle")
        bg = []
        for i, fv in enumerate(("a", "a", "b")):
            d = lauf(T, f"bg{i}_kurz_{jetzt}", fv_json="x", fv_code=fv, sha="2d89b781fe4d17d6"); bg.append(d)
        ok(M.pruefen(laeufe=bg, nur={"byte_gleich_bei_codewechsel"}), "byte_gleich_bei_codewechsel: gleiche Datei, Werkzeug 2 Staende -> Befund erwartet")
        ok(not M.pruefen(laeufe=bg[:2], nur={"byte_gleich_bei_codewechsel"}) and not M.pruefen(laeufe=[bg[0], bg[1], bg[0]], nur={"byte_gleich_bei_codewechsel"}),
           "byte_gleich_bei_codewechsel: Nullkontrolle (< 3 Laeufe bzw. gleiches Werkzeug) gemeldet")
        # W1 echte Laeufe (nur wenn vorhanden): gueltig gemessen, keine Fehlalarme MM12/MM13 aus der Repo-Kopie
        RB = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122"
        echte = [os.path.join(RB, k) for k in ("kurz_20261209_121041", "kurz_20261209_195446", "kurz_20261209_204451") if os.path.isdir(os.path.join(RB, k, "finder", "liste"))]
        for d in echte:
            bf = M.pruefen(laeufe=[d], nur={"veraltete_kopie", "messgeraet_wechsel"})
            ok(not [x for x in bf if x["ort"].endswith(":abweichungen.json")], f"W1 echter Lauf {os.path.basename(d)}: abweichungen.json gemeldet {[M.zeile(x)[:120] for x in bf][:2]}")
        print(f"  W1 echte Laeufe geprueft: {len(echte)}")
        # Vollstaendigkeit: jede Klasse hat hier eine Attrappe
        ok(set(M.KLASSEN) == {"eingabe_verlust", "veraltete_kopie", "messgeraet_wechsel", "messlatte_bewegt", "fix_nicht_in_stand", "tor_nur_rot", "fehlalarm_inventur",
                              "rauschband_fehlt", "bericht_zahl_ungeprueft", "ressourcen_brach", "unerklaerte_aenderung", "quelle_falsch", "byte_gleich_bei_codewechsel"}, "neue Klasse ohne Attrappe im Test")
        # CLI: rc 1 bei 'hoch', JSON geschrieben
        aus = os.path.join(T, "m.json")
        rc = M.main(["--lauf", os.path.join(T, f"vk_kurz_{jetzt}"), "--nur", "veraltete_kopie", "--json", aus])
        ok(rc == 1 and json.load(open(aus))["zaehl"]["veraltete_kopie"] >= 1, f"CLI rc {rc} statt 1 / JSON fehlt")
        ok(M.main([]) == 2, "CLI ohne Eingabe muss rc 2 geben")
    print(f"test_methoden_messpruefer: {len(FEHLER)} Fehler, {time.time() - t0:.1f} s")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
