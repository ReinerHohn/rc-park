#!/usr/bin/env python3
"""test_vorlauf_abstammung.py - Vorlauf des Kurzketten-Urteils nach ABSTAMMUNG, nicht nach Uhrzeit (10.12.2026, Planschritt M1, Befund KET169).

Klasse (M1 "Messgeraet/Bezug haengt vom Lauf ab"): tools/kette_urteil.vorlauf_finden nahm den JUENGSTEN frueheren Kurzlauf auf demselben Stand als Bezug fuer
NEU/GEERBT - auch wenn der von einem ANDEREN, verworfenen Zweig stammte. Dasselbe STL bekam so je nach zufaelliger Laufreihenfolge ein anderes Urteil.
Gemessen (Nachrechnung aller 7 Kurzlaeufe 09./10.12. auf stand_20261207_103053, jeder gegen jeden moeglichen Vorlauf): NEU-Regionen je Lauf
schwanken 0-4 bzw. 0-221 m Kante allein durch die Wahl des Vorlaufs; int1210h (065409) bekam als Vorlauf den verworfenen Zweig int1210g (051012):
1 Region 18 m NEU, gegen seinen echten Vorfahren int1210f (040357) 0.
Fix: Vorlauf = juengster fruehrerer Lauf auf demselben Stand, dessen Commit ein VORFAHR (oder gleich) des Commits dieses Laufs ist (git merge-base
--is-ancestor). Abstammung nicht pruefbar -> Kandidat zaehlt nicht, Grund steht im Urteil (nie still auf den zeitlich letzten zurueckfallen).
  1 NULLPAAR: ein spaeterer Lauf eines fremden Zweigs (kein Vorfahr) aendert das Urteil NICHT (alt: Urteil kippt).
  2 Vorfahr wird gewaehlt, auch wenn ein juengerer fremder Lauf existiert; gleicher Commit (Wiederholung) zaehlt als Vorfahr.
  3 Abstammung unbekannt (None) -> kein Vorlauf + Grund 'nicht pruefbar' (kein stiller Rueckfall).
  4 Echt-git: zwei Commits dieses Repos (HEAD~1 Vorfahr von HEAD, nicht umgekehrt) ueber kette_urteil.ist_vorfahr.
  5 Quelltext: vorlauf_waehlen enthaelt keine Lauf-/Commit-Literale.
Netzfrei, < 2 s. Aufruf: python3 -I tools/test_vorlauf_abstammung.py"""
import os, sys, json, re, inspect, subprocess
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []


def pruef(b, t):
    print(("ok   " if b else "FEHLER ") + t)
    if not b: F.append(t)


def region(x, y, z, L, refs=("main1206d", "vorlauf")):
    return dict(kennung=f"bestenliste@x{x}y{y}z{z}", mitte=[x, y, z], kasten=[[x - .4, y - .4, z - .4], [x + .4, y + .4, z + .4]], laenge_m=L,
                n_schlechter=5, n_besser=1, referenzen=list(refs))


def kurz(w, name, stand, commit, rot):
    d = os.path.join(w, name); os.makedirs(os.path.join(d, "bestenliste")); os.makedirs(os.path.join(d, "repo", "modelle", "o", "audit"))
    json.dump(dict(werkzeug="tools/bestenliste_tor.py", melde_m=10.0, rot=rot, unter_schwelle=[], gedeckt=[],
                   referenzen=[dict(name="main1206d", stl="/x/main.stl"), dict(name="vorlauf", stl="STAND")]), open(os.path.join(d, "bestenliste", "bestenliste_tor.json"), "w"))
    json.dump(dict(ziel="o", stand=stand, aus=d, commit=commit, bestand=dict(rueckschritt=[], zonen={})), open(os.path.join(d, "kurzkette_ergebnis.json"), "w"))
    return d


def main():
    import kette_urteil as KU
    w = __import__("pfade").temp_ordner("vorlauf_abst_"); stand = os.path.join(w, "STAND"); os.makedirs(stand)
    # Stammbaum: a (main) -> l (Zweig dieses Laufs); x = fremder, spaeter gelaufener Zweig (von a abgezweigt, verworfen)
    BAUM = {("ca", "cl"): True, ("ca", "cx"): True, ("cx", "cl"): False, ("cl", "cx"): False}
    ahnen = lambda a, b: True if a == b else BAUM.get((a, b))
    R_a = [region(1.0, 1.0, 5.0, 50.0)]                                   # Vorfahr hat die Region schon -> im Lauf GEERBT
    R_x = [region(20.0, 0.0, 9.0, 40.0)]                                  # fremder Zweig hat sie NICHT -> alt: Region im Lauf NEU
    R_l = [region(1.2, 1.0, 5.1, 51.0)]
    A = kurz(w, "kurz_20261210_010000", stand, "ca", R_a)
    L = kurz(w, "kurz_20261210_030000", stand, "cl", R_l)
    hat_neu = hasattr(KU, "vorlauf_waehlen")
    if not hat_neu:
        pruef(False, "1/2/3 kette_urteil.vorlauf_waehlen fehlt (alt: Vorlauf = zeitlich letzter Lauf, Abstammung ungeprueft)")
    U0 = KU.urteil(L, "auto", ahnen=ahnen) if hat_neu else KU.urteil(L, "auto")
    X = kurz(w, "kurz_20261210_020000", stand, "cx", R_x)                 # fremder Lauf ZWISCHEN Vorfahr und Lauf
    U1 = KU.urteil(L, "auto", ahnen=ahnen) if hat_neu else KU.urteil(L, "auto")
    z0 = {a: U0["zaehl"][a] for a in ("NEU", "GEERBT", "BESSER")}; z1 = {a: U1["zaehl"][a] for a in ("NEU", "GEERBT", "BESSER")}
    pruef(z0 == z1, f"1 NULLPAAR: fremder Zweig-Lauf dazwischen aendert das Urteil nicht (ohne {z0}, mit {z1}; Vorlauf {os.path.basename(str(U1.get('vorlauf')))})")
    pruef(os.path.basename(str(U1.get("vorlauf"))) == os.path.basename(A), f"2 Vorlauf = Vorfahr {os.path.basename(A)} (gewaehlt {os.path.basename(str(U1.get('vorlauf')))})")
    if hat_neu:
        p, g = KU.vorlauf_waehlen(L, stand, ahnen=ahnen)
        pruef(p == A and "Vorfahr" in g, f"2 vorlauf_waehlen -> Vorfahr mit Grund ({os.path.basename(str(p))}: {g[:120]})")
        W = kurz(w, "kurz_20261210_025000", stand, "cl", [region(1.1, 1.0, 5.0, 50.5)])     # Wiederholung desselben Commits = Nullpaar-Partner
        p, g = KU.vorlauf_waehlen(L, stand, ahnen=ahnen)
        pruef(p == W, f"2 gleicher Commit (Wiederholungslauf) zaehlt als Vorfahr ({os.path.basename(str(p))})")
        import shutil; shutil.rmtree(W)
        p, g = KU.vorlauf_waehlen(L, stand, ahnen=lambda a, b: None)
        pruef(p is None and "nicht pruefbar" in g, f"3 Abstammung unbekannt -> kein Vorlauf, Grund laut ({g[:140]})")
        U3 = KU.urteil(L, "auto", ahnen=lambda a, b: None)
        pruef("nicht pruefbar" in U3["zeile"], f"3 Grund steht in der Urteilszeile ({U3['zeile'][:200]})")
        # 4 Echt-git
        try:
            h = subprocess.run(["git", "-C", HIER, "rev-parse", "HEAD", "HEAD~1"], capture_output=True, text=True, timeout=20).stdout.split()
        except Exception: h = []
        if len(h) == 2:
            pruef(KU.ist_vorfahr(h[1], h[0]) is True and KU.ist_vorfahr(h[0], h[1]) is False and KU.ist_vorfahr(h[0], h[0]) is True,
                  "4 ist_vorfahr echt: HEAD~1 -> HEAD ja, HEAD -> HEAD~1 nein, gleich ja")
            pruef(KU.ist_vorfahr("0" * 40, h[0]) is None, "4 ist_vorfahr unbekannter Commit -> None (nicht pruefbar)")
        else: print("hinweis 4 uebersprungen (kein git)")
        # 5 Quelltext ohne Literale
        import ast, textwrap
        fn = ast.parse(textwrap.dedent(inspect.getsource(KU.vorlauf_waehlen))).body[0]
        if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(getattr(fn.body[0], "value", None), ast.Constant): fn.body = fn.body[1:]   # Docstring = Herkunft, kein Code
        src = ast.unparse(fn)
        pruef(not re.search(r"kurz_2026|int12|\b[0-9a-f]{9,40}\b", src), "5 vorlauf_waehlen ohne Lauf-/Commit-Literale")
    print(f"test_vorlauf_abstammung: {len(F)} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
