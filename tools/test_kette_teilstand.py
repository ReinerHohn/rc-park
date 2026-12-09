#!/usr/bin/env python3
"""test_kette_teilstand.py - TEILSTAND / NICHT VERGLEICHBAR (10.12.2026, Befund KET168).
WARUM: Kurzkette kurz_20261209_232105 (Zweig fassade_ortho strahl_auf_koerper) brach mit 'PLATZ ZU KNAPP ... Kette haelt an' VOR bauen_mit_bauplan ab; das STL
war der Stand nach bauen_mit_fenstern (ohne Vordach-Profil, Nischenfenster, Spitzbogen, Konsolen). Bestenliste/Urteil meldeten 10 Regionen 'neu schlechter'
(3733 m Kante, Nordwand) und schrieben sie dem Code zu. Vorlauf 224617 brach selbst vor bauen_mit_zylinder_oeffnungen ab, 213122 hatte 2 abgestuerzte Baustufen.
ECHTE EINGABEN: tools/testdaten/ket168_teilstand.json (Schritte nach dem letzten LAUF_START, Bestenliste-Regionen, Ergebnis-Kopf der drei Laeufe).
  1 teilstand() je Lauf: Abbruchstufe + fertige Baustufen (232105 nur bauen_mit_fenstern; 224617 Abbruch nach wolkenkoerpern; 213122 kein Abbruch).
  2 urteil(232105, Vorlauf 224617) -> vergleichbar False, Zeile 'NICHT VERGLEICHBAR (TEILSTAND ...)', ROT (rc 5) - vorher: 'neu schlechter 10' ohne Hinweis.
  3 urteil(224617, Vorlauf 213122) -> False (Teilstand). 4 Gegenprobe: 213122 gegen inhaltsgleiche Kopie -> vergleichbar True, kein NICHT-VERGLEICHBAR-Rot.
  5 ungleiche fertige Baustufen ohne Abbruch -> False 'Baustufen ungleich'. 6 kein Bericht -> None, laut, kein Rot (synthetische/alte Laeufe).
  7 kurzkette.auswerten mit echtem 232105-Bericht: ROT 'TEILSTAND', Bestenliste-Rueckschritt mit Vorsatz 'TEILSTAND (nicht dem Code zuzuschreiben)', Feld teilstand;
    Gegenprobe mit 213122-Bericht: keine TEILSTAND-Zeile, Bestenliste-Zeile unveraendert.
  8 Quelltext: teilstand/vergleichbarkeit ohne Stufen-/Fall-Literale.
rc 0 = gruen, 1 = FEHLER."""
import os, sys, io, json, re, time, inspect, contextlib, subprocess
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []


def pruef(b, t):
    print(("ok   " if b else "FEHLER ") + t)
    if not b: F.append(t)


def lauf_ordner(wurzel, name, L):
    d = os.path.join(wurzel, name); os.makedirs(os.path.join(d, "daten"), exist_ok=True); os.makedirs(os.path.join(d, "bestenliste"), exist_ok=True)
    json.dump(dict(schritte=L["schritte"]), open(os.path.join(d, "daten", "gesamtkette_bericht.json"), "w"))
    json.dump(L["bestenliste"], open(os.path.join(d, "bestenliste", "bestenliste_tor.json"), "w"))
    json.dump(L["ergebnis"], open(os.path.join(d, "kurzkette_ergebnis.json"), "w"))
    return d


def main():
    import kette_urteil as KU
    D = json.load(open(os.path.join(HIER, "testdaten", "ket168_teilstand.json")))["laeufe"]
    w = __import__("pfade").temp_ordner("kk_teilstand_")
    a, b, c = (lauf_ordner(w, n, D[n]) for n in ("kurz_20261209_213122", "kurz_20261209_224617", "kurz_20261209_232105"))
    if not hasattr(KU, "teilstand"):
        pruef(False, "1 kette_urteil.teilstand fehlt (alter Stand: abgebrochene Kette wird wie ein fertiges Modell bewertet)")
        U = KU.urteil(c, vorlauf=b)
        pruef("NICHT VERGLEICHBAR" in U["zeile"], f"2 ALTSTAND urteil 232105 nennt den Teilstand nicht: {U['zeile'][:160]}")
        print("\n".join(F) and "TEST ROT"); return 1
    # 1
    T = {n: KU.teilstand(p) for n, p in (("a", a), ("b", b), ("c", c))}
    pruef(T["c"]["abbruch"] and T["c"]["abbruch"]["stufe"] == "bauplan_oeffnungen_durchfahrt" and T["c"]["bau_fertig"] == ["bauen_mit_fenstern"],
          f"1 232105: Abbruch {T['c']['abbruch']}, fertig {T['c']['bau_fertig']}")
    pruef(T["b"]["abbruch"] and T["b"]["bau_fertig"] == ["bauen_mit_fenstern", "bauen_mit_bauplan", "bauen_mit_wolkenkoerpern"],
          f"1 224617: Abbruch {T['b']['abbruch'] and T['b']['abbruch']['stufe']}, fertig {T['b']['bau_fertig']}")
    pruef(T["a"]["abbruch"] is None and T["a"]["bau_fertig"] == ["bauen_mit_fenstern", "bauen_mit_bauplan", "bauen_mit_hoehen"]
          and T["a"]["bau_gescheitert"] == ["bauen_mit_wolkenkoerpern", "bauen_mit_zylinder_oeffnungen"], f"1 213122: kein Abbruch, fertig {T['a']['bau_fertig']}, gescheitert {T['a']['bau_gescheitert']}")
    # 2
    U = KU.urteil(c, vorlauf=b)
    pruef(U["vergleichbar"] is False and "NICHT VERGLEICHBAR (TEILSTAND" in U["zeile"] and any(r.startswith("NICHT VERGLEICHBAR") for r in U["rot"]),
          f"2 urteil 232105 gegen 224617: {U['zeile'][:200]}")
    pruef(U["zaehl"]["NEU"] >= 1, f"2 Regionen bleiben sichtbar (NEU {U['zaehl']['NEU']}), nur als nicht vergleichbar markiert")
    # 3
    U3 = KU.urteil(b, vorlauf=a)
    pruef(U3["vergleichbar"] is False and "TEILSTAND" in U3["vergleichbar_grund"], f"3 urteil 224617 gegen 213122: {U3['vergleichbar_grund'][:160]}")
    # 4 Gegenprobe
    a2 = lauf_ordner(w, "kurz_20261209_213123", D["kurz_20261209_213122"])
    U4 = KU.urteil(a2, vorlauf=a)
    pruef(U4["vergleichbar"] is True and not any(r.startswith("NICHT VERGLEICHBAR") for r in U4["rot"]) and "NICHT VERGLEICHBAR" not in U4["zeile"],
          f"4 Gegenprobe gleiche Baustufen ohne Abbruch -> vergleichbar ({U4['zeile'][:120]})")
    # 5 ungleiche Baustufen ohne Abbruch
    L5 = dict(D["kurz_20261209_213122"]); L5["schritte"] = [s for s in L5["schritte"] if s.get("stufe") != "bauen_mit_hoehen"]
    a5 = lauf_ordner(w, "kurz_20261209_213124", L5)
    ok5, g5 = KU.vergleichbarkeit(KU.teilstand(a5), KU.teilstand(a))
    pruef(ok5 is False and g5.startswith("Baustufen ungleich"), f"5 ungleiche fertige Baustufen -> nicht vergleichbar ({g5[:140]})")
    # 6 kein Bericht
    leer = os.path.join(w, "kurz_leer"); os.makedirs(leer)
    ok6, g6 = KU.vergleichbarkeit(KU.teilstand(leer), None)
    pruef(KU.teilstand(leer) is None and ok6 is None and "nicht pruefbar" in g6, f"6 kein Kettenbericht -> None, laut ({g6})")
    # 7 kurzkette.auswerten
    import kurzkette as KK
    repo = os.path.join(w, "repo"); os.makedirs(os.path.join(repo, "tools"))
    subprocess.run(["git", "-C", repo, "init", "-q"]); open(os.path.join(repo, "tools", "x.py"), "w").write("x=1\n")
    subprocess.run(["git", "-C", repo, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A"]); subprocess.run(["git", "-C", repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"])

    def ctx(name, L):
        H = os.path.join(w, name); A = os.path.join(H, "repo", "modelle", "obj", "audit"); os.makedirs(A); t0 = time.time() - 5
        os.makedirs(os.path.join(H, "daten")); json.dump(dict(schritte=L["schritte"]), open(os.path.join(H, "daten", "gesamtkette_bericht.json"), "w"))
        open(os.path.join(H, "kurzkette.log"), "w").write("x\n")
        stl = os.path.join(H, "repo", "modelle", "stl", "obj_1-87.stl"); os.makedirs(os.path.dirname(stl)); open(stl, "wb").write(b"x")
        json.dump(dict(x=61, N=75), open(os.path.join(A, "bauweise_bilanz.json"), "w")); json.dump(dict(x=61, N=75), open(os.path.join(H, "bz.json"), "w"))
        json.dump(dict(rueckschritt=[], zonen={}), open(os.path.join(A, "bestand_tor.json"), "w")); json.dump({}, open(os.path.join(A, "hand_vergleich.json"), "w"))
        return dict(ziel="obj", stand=w, repo=repo, fotos=3, wurzel=os.path.join(w, "w_" + name), ziel_min=60, t0=t0, rot=[], C0=KK.codestand(repo),
                    P=dict(laufen=[], veraltet=[], zonen=["z"], daten=os.path.join(H, "daten"), bauteil="kurzkette"), BT_stand=[], aus=H, bz=os.path.join(H, "bz.json"),
                    R=os.path.join(H, "repo"), stl=stl, rk=3, t_k=1, t_kopie=1, getrennt=False, env=dict(os.environ))
    BLZ = "BESTENLISTE RUECKSCHRITT (10 Region(en) schlechter als der beste bekannte Stand): bestenliste@x3.6y13.6z24.0"
    mit_bl = lambda c_: ([BLZ], dict(rc=5))
    pr = lambda cmd, aus: 0
    with contextlib.redirect_stdout(io.StringIO()):
        E7 = KK.auswerten(ctx("k_232105", D["kurz_20261209_232105"]), besten_fn=mit_bl, pruefer_fn=pr)
        E8 = KK.auswerten(ctx("k_213122", D["kurz_20261209_213122"]), besten_fn=mit_bl, pruefer_fn=pr)
    t7 = [r for r in E7["rot"] if r.startswith("TEILSTAND:")]
    pruef(len(t7) == 1 and "bauplan_oeffnungen_durchfahrt" in t7[0] and "['bauen_mit_fenstern']" in t7[0], f"7 auswerten 232105: ROT {t7[:1]}")
    pruef(f"TEILSTAND (nicht dem Code zuzuschreiben) - {BLZ}" in E7["rot"] and BLZ not in E7["rot"], "7 Bestenliste-Rueckschritt im Teilstand mit Vorsatz")
    pruef((E7.get("teilstand") or {}).get("abbruch", {}).get("stufe") == "bauplan_oeffnungen_durchfahrt", "7 Feld teilstand in kurzkette_ergebnis.json")
    pruef(not any(r.startswith("TEILSTAND") for r in E8["rot"]) and BLZ in E8["rot"], f"7 Gegenprobe 213122 (kein Abbruch): keine TEILSTAND-Zeile, Bestenliste-Zeile unveraendert")
    # 8 Quelltext
    src = re.sub(r"#.*", "", inspect.getsource(KU.teilstand) + inspect.getsource(KU.vergleichbarkeit))
    src = re.sub(r'"""[\s\S]*?"""', "", src)
    lit = re.findall(r"bauen_mit_\w+|bauplan_\w+|PLATZ|kurz_2026|haelt an", src)
    pruef(not lit, f"8 teilstand/vergleichbarkeit ohne Stufen-/Fall-Literale ({lit})")
    print(f"{'TEST ROT' if F else 'TEST GRUEN'}: {len(F)} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
