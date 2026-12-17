#!/usr/bin/env python3
"""test_linien_bau_tor.py - BAU-TOR fuer Linien-Bauteile (17.12.2026, P2-P Teil 2, MM94).
Anlass: kurz_20261217_102929 - teil_beleg meldete Verdachung f01 z 9,7 (gemaltes Drachenbild) und Band f03 z 6,15 (Buckelquader) als Teile ohne eigene
Fotokante, gebaut wurden sie trotzdem (Pruefer = reine Ausgabe); Gesims f01 trug oben 0,8 m ohne Fotokante.
  A entscheiden(): Phantom-Mehrheit -> nicht_bauen; kleines ungesehenes Nebenstueck -> bauen; hoehe_ohne_beleg -> kuerzen; belegt -> bauen.
  B anwenden() auf eine linien_auto.json-Attrappe: bau_tor.bauen False + nicht_gebaut + foto_auftrag + Befund OFFEN; gekuerztes Profil; zweiter Lauf idempotent.
  C Generator bauteile.linien_aus_json baut ein Teil mit bau_tor.bauen False NICHT (Beleg rolle nicht_gebaut), ohne Marke wie vorher.
  D gesamtkette ruft die Stufe bauplan_linien_bautor nach bauen_mit_bauplan und baut bei rc 4 neu.
Rot auf dem Stand vor dem Fix (tools/linien_bau_tor.py fehlt, Generator ignoriert bau_tor)."""
import os, sys, json, copy, inspect

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FEHLER = []


def pruef(ok, text):
    print(("OK   " if ok else "ROT  ") + text)
    if not ok: FEHLER.append(text)


def stueck(u_a, u_b, a, kand, gruende, hoehe=None):
    return dict(u_a=u_a, u_b=u_b, a_max=a, urteil=dict(kandidat=kand, gruende=gruende, hoehe=hoehe))


def teil(fid, typ, z0, z1, st):
    return dict(werkzeug="linien_bauteile", fassade=fid, typ=typ, z0=z0, z1=z1, stuecke=st)


DMIN = 0.0696


def teil_a(LT):
    e = LT.entscheiden(teil("f01", "verdachung", 9.685, 9.828, [stueck(0.2, 1.9, 0.072, True, ["keine_fotokante: 4 von 5"])]), DMIN)
    pruef(e["aktion"] == "nicht_bauen", f"A Phantom (keine_fotokante) -> nicht_bauen: {e}")
    e = LT.entscheiden(teil("f01", "balkenkopf_reihe", 8.76, 8.84, [stueck(-3.67, -3.57, 0.08, True, ["ungesehen: 0 Fotos"]), stueck(-3.37, -2.67, 0.187, False, [])]), DMIN)
    pruef(e["aktion"] == "bauen", f"A kleines ungesehenes Nebenstueck (12 % der Laenge) -> bauen: {e}")
    e = LT.entscheiden(teil("f01", "gesims", 26.85, 28.063, [stueck(-6.0, 5.7, 0.3, True, ["hoehe_ohne_beleg: oben 0.43"], dict(belegt_z=[26.76, 27.71]))]), DMIN)
    pruef(e["aktion"] == "kuerzen" and e["belegt_z"] == [26.76, 27.71], f"A Hoehe ohne Beleg -> kuerzen auf Fotokanten: {e}")
    e = LT.entscheiden(teil("f03", "gesims", 27.4, 27.683, [stueck(-4.75, 5.65, 0.12, False, [])]), DMIN)
    pruef(e["aktion"] == "bauen", f"A belegtes Gesims -> bauen: {e}")
    e = LT.entscheiden(teil("f00", "band", 3.78, 3.84, [stueck(-5.5, -3.3, 0.059, True, ["keine_fotokante: x"])]), DMIN)
    pruef(e["aktion"] == "nicht_bauen", f"A Stueck unter Druckmass, aber einziges Stueck -> Urteil gilt (kein Teil ohne Beleg): {e}")


def linien_attrappe():
    return {"fassaden": {
        "f01": {"o": [0, 0], "d": [0, 1], "n": [1, 0], "nicht_gebaut": [], "foto_auftrag": [],
                "bauteile": [dict(typ="verdachung", u0=0.2, u1=1.95, z0=9.685, z1=9.828, ausladung=0.073, profil=[[9.685, 0.0], [9.758, 0.073], [9.828, 0.073]]),
                             dict(typ="gesims", u0=-5.8, u1=5.7, z0=26.85, z1=28.063, ausladung=0.298, profil=[[26.85, 0.102], [27.277, 0.298], [27.526, 0.151], [28.063, 0.0]])],
                "balkenkoepfe": [dict(typ="balkenkopf_reihe", n=1, u=[-2.92], b=0.08, z0=8.76, z1=8.84, ausladung=0.098)]}}}


def teil_b(LT):
    J = linien_attrappe()
    TB = dict(teile=[teil("f01", "verdachung", 9.685, 9.828, [stueck(0.2, 1.9, 0.072, True, ["keine_fotokante: 4 von 5"])]),
                     teil("f01", "gesims", 26.85, 28.063, [stueck(-6.0, 5.7, 0.3, True, ["hoehe_ohne_beleg: oben 0.43"], dict(belegt_z=[26.76, 27.71]))]),
                     teil("f01", "balkenkopf_reihe", 8.76, 8.84, [stueck(-3.37, -2.67, 0.187, False, [])]),
                     dict(teil("f01", "verdachung", 9.685, 9.828, []), werkzeug="anderes")])
    ge, zeilen, bef = LT.anwenden(J, TB, DMIN, dict(stl_sha1="x"))
    W = J["fassaden"]["f01"]; v, g = W["bauteile"]
    pruef(ge and v["bau_tor"]["bauen"] is False and any(n_.get("bau_tor") for n_ in W["nicht_gebaut"]) and W["foto_auftrag"],
          f"B Phantom-Verdachung: bau_tor.bauen False, nicht_gebaut + Fotoauftrag ({len(W['nicht_gebaut'])}, {len(W['foto_auftrag'])})")
    pruef(g["bau_tor"]["aktion"] == "gekuerzt" and abs(g["z1"] - 27.71) < 1e-6 and g["z0"] == 26.85 and g["profil"][-1][0] == 27.71
          and 0.09 < g["profil"][-1][1] < 0.11 and g["bau_tor"]["vorher"]["z1"] == 28.063, f"B Gesims auf belegte Hoehe gekuerzt: {g['profil']}")
    pruef("bau_tor" not in W["balkenkoepfe"][0], "B belegter Balkenkopf bleibt unveraendert")
    pruef(sum(1 for b in bef if b["status"] == "OFFEN") == 2 and {b["art"] for b in bef} == {"teil_nicht_gebaut", "teil_hoehe_offen"}, f"B Befunde OFFEN: {[b['art'] for b in bef]}")
    J2 = copy.deepcopy(J); ge2, _, bef2 = LT.anwenden(J2, dict(teile=[]), DMIN, {})
    pruef(not ge2 and J2 == J, "B zweiter Lauf ohne Urteile aendert nichts (Marken bleiben)")


def teil_c():
    import bauteile as BT
    import tempfile
    src = inspect.getsource(BT.linien_aus_json)
    pruef('get("bau_tor")' in src and src.count('rolle="nicht_gebaut"') >= 2, "C linien_aus_json liest bau_tor (Bauteile + Balkenkoepfe) und belegt rolle nicht_gebaut")
    try:
        from manifold3d import Manifold
        J = linien_attrappe(); J["fassaden"]["f01"]["bauteile"] = J["fassaden"]["f01"]["bauteile"][:1]; J["fassaden"]["f01"]["balkenkoepfe"] = []
        J["fassaden"]["f01"]["bauteile"][0]["bau_tor"] = dict(bauen=False, grund="keine_fotokante")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "l.json"); json.dump(J, open(p, "w"))
            k0 = Manifold.cube([1.0, 10.0, 20.0]).translate([-1.0, -5.0, 0.0])
            k1, bel = BT.linien_aus_json(k0, p)
            pruef(abs(k1.volume() - k0.volume()) < 1e-9 and any(b.get("rolle") == "nicht_gebaut" for b in bel), f"C Laufzeit: Teil mit bau_tor.bauen False nicht gebaut ({len(bel)} Belege)")
    except ImportError as e:
        print(f"HINWEIS C Laufzeit uebersprungen ({e})")


def teil_d():
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gesamtkette.py")).read()
    i_b, i_t, i_n, i_u = (src.find(x) for x in ('"bauen_mit_bauplan"', '"bauplan_linien_bautor"', '"bauen_nach_linien_tor"', '"bauplan_uhren_variante"'))
    pruef(0 <= i_b < i_t < i_n < i_u and "tools/linien_bau_tor.py" in src, "D gesamtkette: bauplan_linien_bautor nach bauen_mit_bauplan, Neubau bei rc 4, vor uhren_variante")


def main():
    try:
        import linien_bau_tor as LT
    except Exception as e:
        pruef(False, f"linien_bau_tor importierbar ({e!r})"); print("ERGEBNIS: ROT"); return 1
    for f in (lambda: teil_a(LT), lambda: teil_b(LT), teil_c, teil_d):
        try: f()
        except Exception as e:
            import traceback; traceback.print_exc(); pruef(False, f"Ausnahme {e!r}")
    print(f"ERGEBNIS: {'GRUEN' if not FEHLER else 'ROT'} ({len(FEHLER)} rot)")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
