#!/usr/bin/env python3
"""test_messgeraet_eingefroren.py - MESSGERAET EINGEFROREN + STL UNVERAENDERT (17.12.2026, Plan P0-C, Befunde KET73/WER162/KET195, Klasse messgeraet_wechsel MM70).
WARUM: Kurzlaeufe 17.12. wechselten Finder-Code (8645f6f8599c -> 6d876e0a4b0c) und Kamera-Pool (965/974/976) ohne Eintrag; kurzkette.py:768 schrieb nur
'FINDER-CODE GEWECHSELT' als Hinweis. kurz_20261217_135150 und _164222 bauten ein BYTEIDENTISCHES STL (f456c650b321959b) und massen trotzdem ~25 min neu.
Prueft synthetisch (ohne GPU, < 2 s): (1) messgeraet_eingefroren.pruefen: Datei fehlt / Finder-Hash neu / Pool-Hash neu -> nicht ok mit Meldung,
eingetragen -> ok; (2) kurzkette.lauf bricht VOR dem Bau mit KURZKETTE VERWEIGERT ab (Finder- oder Pool-Wechsel ohne Eintrag); (3) kurzkette.auswerten
misst nicht bei byteidentischem STL + gleichem Finder (abbruch stl_unveraendert, keine Stufe aufgerufen), misst bei geaendertem STL oder anderem Finder;
(4) die eingecheckte Datei modelle/schwabentor-1122/messgeraet_eingefroren.json traegt den Finder 6d876e0a4b0c mit Rauschband. rc 0 gruen, 1 FEHLER."""
import os, sys, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []


def pruef(b, t):
    print(("ok   " if b else "FEHLER ") + t)
    if not b: F.append(t)


def main():
    import pfade, messgeraet_eingefroren as ME
    d = pfade.temp_ordner("test_messgeraet_eingefroren_"); ziel = "obj-x"; repo = os.path.join(d, "repo")
    os.makedirs(os.path.join(repo, "modelle", ziel, "bestand"))
    fs = os.path.join(repo, "modelle", ziel, ME.FOTOSATZ); json.dump(dict(kamera_liste=[3, 1, 2]), open(fs, "w"))
    K = ME.kennung(repo, ziel, fv="aaaaaaaaaaaa")
    ok, z = ME.pruefen(repo, ziel, K)
    pruef(not ok and "NICHT EINGEFROREN" in z, f"1a Datei fehlt -> Abbruch ({z[:90]})")
    ME.einfrieren(repo, ziel, K, "Test")
    ok, z = ME.pruefen(repo, ziel, K); pruef(ok and "EINGETRAGEN" in z, f"1b eingetragen -> ok ({z[:90]})")
    ok, z = ME.pruefen(repo, ziel, ME.kennung(repo, ziel, fv="bbbbbbbbbbbb"))
    pruef(not ok and "GEWECHSELT OHNE EINTRAG" in z and "Finder-Hash bbbbbbbbbbbb" in z, f"1c Finder-Hash neu -> Abbruch ({z[:110]})")
    json.dump(dict(kamera_liste=[1, 2, 3, 4]), open(fs, "w"))
    ok, z = ME.pruefen(repo, ziel, ME.kennung(repo, ziel, fv="aaaaaaaaaaaa"))
    pruef(not ok and "Pool-Hash" in z, f"1d Pool (Fotosatz) neu -> Abbruch ({z[:110]})")
    json.dump(dict(kamera_liste=[1, 2, 3]), open(fs, "w")); json.dump(dict(kameras={"1": {}}), open(os.path.join(repo, "modelle", ziel, ME.KANTENBELEG), "w"))
    ok, z = ME.pruefen(repo, ziel, ME.kennung(repo, ziel, fv="aaaaaaaaaaaa"))
    pruef(not ok and "Pool-Hash" in z and "Kantenbeleg" in z, f"1e Kantenbeleg-Kameras neu -> Abbruch ({z[:110]})")
    os.remove(os.path.join(repo, "modelle", ziel, ME.KANTENBELEG))

    # (2) kurzkette.lauf: Abbruch vor dem Bau
    import kurzkette as KK
    pruef(hasattr(KK, "messgeraet_vorab"), "2a kurzkette.messgeraet_vorab vorhanden")
    if hasattr(KK, "messgeraet_vorab"):
        ok, z, _ = KK.messgeraet_vorab(repo, ziel, fv="bbbbbbbbbbbb", env={})
        pruef(not ok and "GEWECHSELT" in z, f"2b Finder-Wechsel -> nicht ok ({z[:80]})")
        ok, z, _ = KK.messgeraet_vorab(repo, ziel, fv="aaaaaaaaaaaa", env={})
        pruef(ok, f"2c eingetragen -> ok ({z[:80]})")
        ok, z, _ = KK.messgeraet_vorab(repo, ziel, fv="bbbbbbbbbbbb", env={"RCPARK_KURZKETTE_FINDER": "0"})
        pruef(ok and "AUS" in z, f"2d Finder abgeschaltet -> keine Pruefung ({z[:80]})")
        src = open(os.path.join(HIER, "kurzkette.py")).read(); L = src[src.index("def lauf("):src.index("def bestand_cmd(")]
        pruef("messgeraet_vorab(" in L and "raise BS.Verweigert" in L[L.index("messgeraet_vorab("):] and L.index("messgeraet_vorab(") < L.index("ueberlagerung("),
              "2e lauf() prueft das Messgeraet VOR Kopie/Bau und bricht per Verweigert ab")

    # (3) STL unveraendert
    pruef(hasattr(KK, "stl_unveraendert"), "3a kurzkette.stl_unveraendert vorhanden")
    if hasattr(KK, "stl_unveraendert"):
        vl = os.path.join(d, "kurz_vor"); vstl = os.path.join(vl, "repo", "modelle", "stl", f"{ziel}_1-87.stl"); os.makedirs(os.path.dirname(vstl))
        open(vstl, "wb").write(b"stl-inhalt"); os.makedirs(os.path.join(vl, "finder", "liste"))
        json.dump(dict(finder_version="aaaaaaaaaaaa"), open(os.path.join(vl, "finder", "liste", "abweichungen.json"), "w"))
        stl = os.path.join(d, "neu.stl"); open(stl, "wb").write(b"stl-inhalt"); aus = os.path.join(d, "kurz_neu"); os.makedirs(aus)
        aufgerufen = []
        def ctx(**k):
            c = dict(ziel=ziel, repo=repo, R=repo, aus=aus, stl=stl, P={}, env={}, vorlauf_gepaart=vstl, finder_version="aaaaaaaaaaaa", finder_liste=True,
                     C0=dict(head="c0"), rot=[], t0=0)
            c.update(k); return c
        g, z = KK.stl_unveraendert(ctx()); pruef(g and "STL UNVERAENDERT" in z, f"3b byteidentisch + gleicher Finder -> unveraendert ({z[:90]})")
        def spion(*a, **k): aufgerufen.append(1); raise RuntimeError("darf nicht messen")
        E = KK.auswerten(ctx(), bestand_fn=spion, stand_fn=spion, besten_fn=spion, pruefer_fn=spion)
        pruef(E.get("abbruch") == "stl_unveraendert" and not aufgerufen and not E["gruen"] and os.path.exists(os.path.join(aus, "kurzkette_ergebnis.json")),
              f"3c auswerten misst nicht, Ergebnis abbruch=stl_unveraendert ({E.get('abbruch')}, Aufrufe {len(aufgerufen)})")
        g, z = KK.stl_unveraendert(ctx(finder_version="bbbbbbbbbbbb")); pruef(not g, f"3d gleiches STL, anderer Finder -> messen ({z[:90]})")
        g, z = KK.stl_unveraendert(ctx(env={"RCPARK_KURZKETTE_GLEICHES_STL": "1"})); pruef(not g, f"3e Schalter GLEICHES_STL=1 -> messen ({z[:90]})")
        open(stl, "wb").write(b"anderes-stl"); g, z = KK.stl_unveraendert(ctx()); pruef(not g and "geaendert" in z, f"3f STL geaendert -> messen ({z[:90]})")
        pruef(not KK.stl_unveraendert(ctx(vorlauf_gepaart=""))[0], "3g kein Vorlauf -> messen")
        pruef(KK.RC_STL_UNVERAENDERT not in (0, KK.RC_ROT, KK.RC_VERWEIGERT, KK.RC_SPERRE), f"3h eigener rc {KK.RC_STL_UNVERAENDERT}")

    # (4) echte Datei
    J = ME.laden(os.path.dirname(HIER), "schwabentor-1122") or {}
    e = [x for x in J.get("eintraege") or [] if x.get("finder_version") == "6d876e0a4b0c"]
    pruef(bool(e) and (e[-1].get("rauschband") or {}).get("summe_schwere") is not None and e[-1].get("pool_hash") and e[-1].get("n_kameras"),
          f"4 modelle/schwabentor-1122/{ME.DATEI}: Finder 6d876e0a4b0c mit Pool-Hash, Kamerazahl, Rauschband ({len(e)} Eintrag)")
    print(f"{'GRUEN' if not F else 'ROT'}: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
