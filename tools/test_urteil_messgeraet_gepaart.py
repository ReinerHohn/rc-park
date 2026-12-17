#!/usr/bin/env python3
"""test_urteil_messgeraet_gepaart.py - KEIN 'NEU SCHLECHTER', WENN NUR DAS MESSGERAET WECHSELTE (10.12.2026, Planschritt S01, Klasse messgeraet_wechsel /
klassen-absicherung Klasse 5 "gepaarte Messung", MM70/MM74).

Anlass (echt): Kurzkette kurz_20261210_200352 gegen Vorlauf kurz_20261210_153506, STL BITGLEICH (sha1 ba597a39e45c). bestenliste_tor lief im neuen Lauf mit
neuem Kamera-Pool (M1c/M1d kamera_kanten_guete: 500 Kameras per Kantenbeleg zugelassen, Pool 452 -> 952, Kamerasatz 161 -> 231, gemessene Fotos 143 -> 225);
die Regionslaengen sind Summen ueber Fotos und wuchsen mit (Summe aller Regionen 688,1 -> 1688,7 m). kette_urteil.regionen_urteil verglich die Laengen
ungepaart und meldete 6 Regionen 'neu schlechter' (x2,2 .. x4,1, 'Kante neu 678 m'). Der Zonen-Tor-Pfad (gepaart: Vorlauf-STL mit denselben Kameras) meldete
korrekt 0 ROT.

Pruefungen (synthetisch, ohne GPU, < 2 s; Teil 6 liest die echten Laeufe, wenn vorhanden):
  1 ROTE PROBE: gleiches STL, Lauf mit groesserem Kamera-Pool (Laengen x2,5) -> kein NEU, kein BESSER, Ampel UNVERGLEICHBAR, Gesamtzeile laut
    'MESSGERAET GEWECHSELT'.
  2 Varianten in EINEM Test: nur Lineal-Code anders; nur Kamerasatz anders bei gleichem STL; Kantenbeleg-Zahl anders; alte Datei ohne Kennung mit anderer
    Kamerazahl (Rueckfall auf Feld 'kameras') -> alle UNVERGLEICHBAR; Region nur im Vorlauf -> nicht BESSER.
  3 GEGENPROBE: gleiches Messgeraet, Region x3 gewachsen -> weiter NEU; geschrumpft -> weiter BESSER; Region gegen den Stand nicht schlechter -> weiter
    GEERBT (Lauf-intern gepaart). Alte Dateien ohne Kennung, gleiche Kamerazahl -> vergleichbar mit Hinweis 'nicht pruefbar' (kein stilles OK).
  4 bestenliste_tor.messgeraet_kennung: Pool/Lineal/Kantenbeleg/Kamerasatz-sha, reihenfolgeunabhaengig.
  5 Quelltext: messgeraet_paar ohne Orts-/Regions-Literale (kein Spezialtor je Region).
  6 ECHT (wenn die Laufordner da sind): kurz_20261210_200352 gegen 153506 -> 0 Regionen NEU (vorher 6).
rc 0 gruen, 1 FEHLER. Aufruf: python3 -I tools/test_urteil_messgeraet_gepaart.py"""
import os, sys, re, copy, json, inspect
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []
ECHT = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122"


def pruef(b, t):
    print(("ok   " if b else "FEHLER ") + t)
    if not b: F.append(t)


def region(x, y, z, L, refs=("main1206d", "vorlauf")):
    return dict(kennung=f"bestenliste@x{x:.1f}y{y:.1f}z{z:.1f}", mitte=[x, y, z], kasten=[[x - .4, y - .4, z - .4], [x + .4, y + .4, z + .4]], laenge_m=L,
                n_schlechter=5, n_besser=1, referenzen=list(refs))


def mg(pool=452, n=161, satz="a", lineal="l1", beleg=0, neu="s1"):
    return dict(lineal=lineal, pool_n=pool, kanten_beleg=beleg, n_kameras=n, kamerasatz_sha=satz, neu_sha=neu)


def bl(rot, unter=(), messgeraet=None, kameras=None):
    J = dict(werkzeug="tools/bestenliste_tor.py", melde_m=10.0, rot=list(rot), unter_schwelle=list(unter), gedeckt=[],
             referenzen=[dict(name="main1206d", stl="/x/main.stl"), dict(name="vorlauf", stl="/x/stand.stl")])
    if messgeraet is not None: J["messgeraet"] = messgeraet
    if kameras is not None: J["kameras"] = kameras
    return J


def ampeln(R): return sorted(r["ampel"] for r in R)


def main():
    import kette_urteil as KU
    hat = hasattr(KU, "messgeraet_paar")
    pruef(hat, "kette_urteil.messgeraet_paar vorhanden (Paarung Messlatte/Fotosatz vor jedem Laengenvergleich)")
    V_rot = [region(2.9, 15.7, 4.8, 107.4), region(-6.9, 10.0, 37.3, 88.3)]; V_unter = [region(4.5, 11.8, 16.4, 9.0)]
    skal = lambda R, f: [dict(r, laenge_m=round(r["laenge_m"] * f, 2)) for r in R]
    # 1 ROTE PROBE: gleiches STL, Pool 452 -> 952 (Laengen x2,5, eine Unterschwellen-Region wird rot)
    JV = bl(V_rot, V_unter, mg()); JL = bl(skal(V_rot, 2.5) + skal(V_unter, 2.5), (), mg(pool=952, n=231, satz="b", beleg=500))
    R1 = KU.regionen_urteil(JL, JV, None)
    pruef(R1 and not any(r["ampel"] in ("NEU", "BESSER") for r in R1) and all(r["ampel"] == "UNVERGLEICHBAR" for r in R1),
          f"1 gleiches STL, Kamera-Pool 452 -> 952: kein NEU/BESSER, alles UNVERGLEICHBAR ({ampeln(R1)}; {[r['grund'][:90] for r in R1][:2]})")
    pruef(all("Messgeraet gewechselt" in r["grund"] for r in R1 if r["ampel"] == "UNVERGLEICHBAR"), "1 Grund nennt 'Messgeraet gewechselt, nicht vergleichbar'")
    # 2 Varianten
    var = [("nur Lineal-Code", mg(lineal="l2")), ("nur Kamerasatz bei gleichem STL", mg(satz="z")), ("nur Kantenbeleg-Zahl", mg(beleg=7))]
    for t, m in var:
        R = KU.regionen_urteil(bl(skal(V_rot, 3.0), (), m), JV, None)
        pruef(R and all(r["ampel"] == "UNVERGLEICHBAR" for r in R), f"2 {t} gewechselt -> UNVERGLEICHBAR, nicht NEU ({ampeln(R)})")
    R = KU.regionen_urteil(bl(skal(V_rot, 3.0), (), kameras=231), bl(V_rot, V_unter, kameras=161), None)
    pruef(R and all(r["ampel"] == "UNVERGLEICHBAR" for r in R), f"2 alte Dateien ohne Kennung, Kamerazahl 161 -> 231 (Rueckfall Feld 'kameras') -> UNVERGLEICHBAR ({ampeln(R)})")
    R = KU.regionen_urteil(bl([], (), mg(pool=952, n=231, satz="b")), JV, None)
    pruef(not any(r["ampel"] == "BESSER" for r in R), f"2 Region nur im Vorlauf bei anderem Messgeraet -> nicht BESSER ({ampeln(R)})")
    # 3 GEGENPROBE
    R = KU.regionen_urteil(bl(skal(V_rot, 3.0), (), mg(neu="s2")), JV, None)
    pruef(ampeln(R) == ["NEU", "NEU"], f"3 gleiches Messgeraet (anderes STL), x3 gewachsen -> NEU bleibt ({ampeln(R)})")
    R = KU.regionen_urteil(bl(skal(V_rot, 0.4), (), mg(neu="s2")), JV, None)
    pruef(ampeln(R) == ["BESSER", "BESSER"], f"3 gleiches Messgeraet, geschrumpft -> BESSER bleibt ({ampeln(R)})")
    R = KU.regionen_urteil(bl(skal([region(2.9, 15.7, 4.8, 107.4, ("main1206d",))], 3.0), (), mg(pool=952)), JV, "vorlauf")
    pruef(ampeln(R) == ["GEERBT", "UNVERGLEICHBAR"] and next(r for r in R if r["ampel"] == "GEERBT")["quelle"] == "lauf",
          f"3 anderes Messgeraet: Lauf-Region nicht schlechter als der Stand -> GEERBT (Lauf-intern gepaart), Vorlauf-Region ohne Lauf -> UNVERGLEICHBAR ({ampeln(R)})")
    R = KU.regionen_urteil(bl(skal(V_rot, 3.0), (), kameras=161), bl(V_rot, V_unter, kameras=161), None)
    pruef(ampeln(R) == ["NEU", "NEU"] and all("nicht pruefbar" in r["grund"] for r in R),
          f"3 alte Dateien ohne Kennung, gleiche Kamerazahl -> vergleichbar, Grund sagt 'nicht pruefbar' ({ampeln(R)}; {[r['grund'][-60:] for r in R][:1]})")
    if hat:
        g, grund = KU.messgeraet_paar(JL, JV)
        pruef(g is False and "952" in grund and "452" in grund, f"3 messgeraet_paar nennt Pool alt/neu ({g}, {grund})")
        g, grund = KU.messgeraet_paar(JV, copy.deepcopy(JV))
        pruef(g is True, f"3 messgeraet_paar gleich -> True ({g}, {grund})")
    # 4 Kennung im bestenliste_tor
    try:
        import bestenliste_tor as BT
        U = dict(n_alle=952, kams=[dict(nr="b", beleg="kanten"), dict(nr="a"), dict(nr="c", beleg="kanten")])
        K1 = BT.messgeraet_kennung(U); K2 = BT.messgeraet_kennung(dict(U, kams=list(reversed(U["kams"]))))
        pruef(K1["pool_n"] == 952 and K1["kanten_beleg"] == 2 and K1["n_kameras"] == 3 and K1["kamerasatz_sha"] == K2["kamerasatz_sha"] and K1["lineal"],
              f"4 bestenliste_tor.messgeraet_kennung: Pool, Kantenbeleg, Satz-sha reihenfolgeunabhaengig ({ {k: K1[k] for k in ('pool_n', 'kanten_beleg', 'n_kameras', 'kamerasatz_sha')} })")
        src = open(os.path.join(HIER, "bestenliste_tor.py")).read()
        pruef("messgeraet=messgeraet_kennung(" in src, "4 bestenliste_tor.pruefen schreibt 'messgeraet' in bestenliste_tor.json")
    except Exception as ex:
        pruef(False, f"4 bestenliste_tor.messgeraet_kennung fehlt/Fehler ({type(ex).__name__}: {ex})")
    # 5 Quelltext ohne Orts-Literale
    if hat:
        body = re.sub(r'""".*?"""', "", inspect.getsource(KU.messgeraet_paar), flags=re.S); body = re.sub(r"#.*", "", body)
        pruef(not re.search(r"bestenliste@|x-?\d+\.\d+y|\b(452|952|161|231)\b", body), "5 messgeraet_paar ohne Regions-/Laufzahlen-Literale")
    # 6 ECHT
    dL, dV = os.path.join(ECHT, "kurz_20261210_200352"), os.path.join(ECHT, "kurz_20261210_153506")
    if os.path.isfile(os.path.join(dL, "bestenliste", "bestenliste_tor.json")) and os.path.isfile(os.path.join(dV, "bestenliste", "bestenliste_tor.json")):
        U = KU.urteil(dL, vorlauf=dV)
        zr = sum(r["ampel"] == "NEU" for r in U["regionen"])
        pruef(zr == 0 and "MESSGERAET GEWECHSELT" in U["zeile"], f"6 ECHT 200352 gegen 153506 (STL bitgleich): Regionen NEU {zr} (vorher 6) - {U['zeile'][:230]}")
    else:
        print("HINWEIS 6 ECHT uebersprungen: Laufordner fehlen (Platte?)")
    teil_7_bis_10(KU)
    print(f"test_urteil_messgeraet_gepaart: {len(F)} Fehler"); return 1 if F else 0


def zt(vorlauf_stl, rot=(), geerbt=(), besser=(), aktiv=True, **x):
    return dict(aktiv=aktiv, vorlauf_gepaart=vorlauf_stl, rot=list(rot), geerbt=list(geerbt), besser_vorlauf=list(besser), nur_vorlauf=[], warnung_ausserhalb=[],
                unter_tol=[], **x)


def teil_7_bis_10(KU):
    """17.12.2026 P0-C GEPAART ALS STANDARDURTEIL (Klasse messgeraet_wechsel, MM70): bei gewechseltem Messgeraet lag in 4 von 15 Kurzketten 16./17.12. ein
    GEPAARTES Urteil im selben bestenliste_tor.json (Zonen-Tor: Vorlauf-STL mit gleichen Kameras + gleichem Lineal) - kette_urteil warf es weg und meldete
    'nicht vergleichbar'. Echt kurz_20261216_205319 gegen 200237: Lineal bb5bfafd30 -> 54dac80bec, 7 Regionen UNVERGLEICHBAR, Zonen-Tor aktiv mit 0 ROT."""
    VSTL = "/x/vorlauf/repo/modelle/stl/o_1-87.stl"
    JV = bl([region(2.9, 15.7, 4.8, 107.4)], (), mg()); JV["neu"] = VSTL
    rot = region(2.9, 15.7, 4.8, 300.0); ge = region(-6.9, 10.0, 37.3, 88.3); bes = region(4.5, 11.8, 16.4, 40.0, ("vorlauf_gepaart",))
    JL = bl([rot, ge], (), mg(lineal="l2", pool=960, beleg=9, neu="s2")); JL["neu"] = "/x/lauf.stl"
    JL["zonen_tor"] = zt(VSTL, rot=[dict(rot, referenzen=["vorlauf_gepaart"])], geerbt=[ge], besser=[bes])
    # 7 rote Probe: gepaartes Urteil vorhanden -> kein UNVERGLEICHBAR, NEU/GEERBT/BESSER aus dem Zonen-Tor (quelle 'gepaart')
    R = KU.regionen_urteil(JL, JV, None)
    pruef(ampeln(R) == ["BESSER", "GEERBT", "NEU"] and all(r.get("quelle") == "gepaart" for r in R),
          f"7 Messgeraet gewechselt + Zonen-Tor gepaart gegen DENSELBEN Vorlauf -> gepaartes Urteil NEU/GEERBT/BESSER statt UNVERGLEICHBAR ({ampeln(R)}, "
          f"{sorted({r.get('quelle') for r in R})})")
    # 8 Gegenproben: Zonen-Tor gegen ANDEREN Vorlauf / nicht aktiv / fehlt -> weiter UNVERGLEICHBAR (nie still vergleichen)
    for t, z in (("anderer Vorlauf", zt("/y/anderer.stl", rot=[rot])), ("Zonen-Tor nicht aktiv", zt(VSTL, rot=[rot], aktiv=False)), ("kein Zonen-Tor", None)):
        J2 = copy.deepcopy(JL); J2.pop("zonen_tor")
        if z is not None: J2["zonen_tor"] = z
        R = KU.regionen_urteil(J2, JV, None)
        pruef(R and all(r["ampel"] == "UNVERGLEICHBAR" for r in R), f"8 {t} -> UNVERGLEICHBAR bleibt ({ampeln(R)})")
    J3 = copy.deepcopy(JL); J3["messgeraet"] = dict(JV["messgeraet"], neu_sha="s2")
    R = KU.regionen_urteil(J3, JV, None)
    pruef(not any(r.get("quelle") == "gepaart" for r in R), f"8 gleiches Messgeraet -> bisheriger Laengenvergleich (validiert), nicht der Zonen-Tor-Pfad ({ampeln(R)})")
    # 9 Ursache-Klasse des Wechsels benannt
    if hasattr(KU, "messgeraet_ursache"):
        u = lambda m: KU.messgeraet_ursache(bl([], (), m), JV)
        pruef(u(mg(lineal="l2")) == "lineal", f"9 Lineal-Code anders -> 'lineal' ({u(mg(lineal='l2'))})")
        pruef(u(mg(pool=470, beleg=3, satz="b", neu="s2")) == "kamerawahl_stl",
              f"9 gleicher Code, anderes STL, Pool/Kantenbeleg anders -> 'kamerawahl_stl' (Kantenbeleg des Laufs haengt am STL) ({u(mg(pool=470, beleg=3, satz='b', neu='s2'))})")
        pruef(u(mg(satz="z")) == "kamerasatz", f"9 gleiches STL, anderer Kamerasatz -> 'kamerasatz' ({u(mg(satz='z'))})")
        pruef(u(mg()) is None, "9 gleiches Messgeraet -> keine Ursache")
    else:
        pruef(False, "9 kette_urteil.messgeraet_ursache fehlt (Ursache-Klasse des Wechsels: lineal | kamerawahl_stl | kamerasatz)")
    # 10 bestenliste_tor.zonen_urteil liefert die gepaart BESSEREN Regionen in der Zone (sonst kann das gepaarte Urteil keinen Gewinn melden)
    try:
        import bestenliste_tor as BT
        g = lambda u_, L, x: dict(urteil=u_, laenge_m=L, mitte=[x, 0, 0], kasten=[[x - 1, -1, -1], [x + 1, 1, 1]], n_schlechter=2, n_besser=9, fotos_schlechter=[])
        U = BT.zonen_urteil(dict(rot=[], gedeckt=[]), [g("besser", 40.0, 0.0), g("besser", 40.0, 50.0), g("besser", 2.0, 0.0)],
                            lambda k: k[0][0] < 10, lambda k, r: 1.0, melde_m=10.0, tol=0.2)
        bv = U.get("besser_vorlauf")
        pruef(bv is not None and len(bv) == 1 and bv[0]["laenge_m"] == 40.0,
              f"10 zonen_urteil: besser_vorlauf = gepaart bessere Regionen IN der Zone ab MELDE_M (1 erwartet: {None if bv is None else len(bv)})")
    except Exception as ex:
        pruef(False, f"10 bestenliste_tor.zonen_urteil besser_vorlauf ({type(ex).__name__}: {ex})")
    # 11 Laufdatei traegt den uncommitteten Codestand (WER162: 'gleicher Commit' war ohne ihn kein Beleg fuer gleichen Code)
    src = open(os.path.join(HIER, "kurzkette.py")).read()
    pruef(re.search(r"E\[\"codestand\"\]\s*=|codestand=dict\(", src) is not None, "11 kurzkette schreibt codestand (sauber/geaendert) in kurzkette_ergebnis.json")
    # 12 ECHT 205319 gegen 200237 (Lineal gewechselt, Zonen-Tor gepaart aktiv)
    dL, dV = os.path.join(ECHT, "kurz_20261216_205319"), os.path.join(ECHT, "kurz_20261216_200237")
    if os.path.isfile(os.path.join(dL, "bestenliste", "bestenliste_tor.json")) and os.path.isfile(os.path.join(dV, "bestenliste", "bestenliste_tor.json")):
        U = KU.urteil(dL, vorlauf=dV)
        n_u = sum(r["ampel"] == "UNVERGLEICHBAR" for r in U["regionen"])
        pruef(n_u == 0 and "GEPAART GEURTEILT" in U["zeile"], f"12 ECHT 205319 gegen 200237: UNVERGLEICHBAR {n_u} (vorher 7) - {U['zeile'][:260]}")
    else:
        print("HINWEIS 12 ECHT uebersprungen: Laufordner fehlen")


if __name__ == "__main__":
    sys.exit(main())
