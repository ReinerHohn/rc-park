#!/usr/bin/env python3
"""test_tuermchen_haube.py - Abnahme Nutzerbefund 29.11.2026 18:27 (Treppentuermchen: glatter Kegel mit kleiner Spitze) + ABDECKUNGS-TOR (< 5 s, ohne GPU).

A. Abdeckungs-Tor (tools/abdeckung_bauteile.py) synthetisch: ein gebautes Dach eines Rundkoerpers ohne eigene Zone ist ROT ('nicht gemessen'), auch wenn eine
   Grundriss-Scheibe es umfasst (ertrinkt); mit eigener Zone und >= 3 Fotos GRUEN; < 3 Fotos ROT; F1 klar unter dem Rest GELB.
B. endmodell_tor.zonen_ableiten: gueltiges Koerperdach -> eigene Zone '<form>_<id>_dach' aus der GEBAUTEN Geometrie (vorher nur Wolkenkasten z bis 10,94).
C. Nutzerbeobachtung als ABNAHME (masstabelle.json beobachtungen_offen, merkmal haube_form): Dachblock des Standes 032940 (Kegel, ohne Aufsatz) -> ROT;
   Dachblock aus Profilpunkten (Teilbau p1, tools/versuche/tuermchen_haube_1129/dach_neu.json) -> GRUEN. Kein Wert der Beobachtung im Code.
D. Echter Stand 032940 (wenn die Datenplatte haengt): Abdeckungs-Tor meldet das Kegeldach ROT (Zone fehlt/ungemessen); mit der Pod-Messung der neuen Zone
   (tools/versuche/tuermchen_haube_1129/mess_haube.json) nicht mehr ROT.
Aufruf: python3 -I tools/test_tuermchen_haube.py   rc 0 = ok."""
import sys, os, json, tempfile, io, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); sys.path.insert(0, HIER)
import abdeckung_bauteile as AB

V = os.path.join(HIER, "versuche", "tuermchen_haube_1129")
STAND = "/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261129_032940"
F = []
def pruef(b, t):
    print(("    ok " if b else "    FEHLER ") + t)
    if not b: F.append(t)


def haube_abnahme(dach, beob):
    """Abnahme eines Dachblocks gegen die Beobachtung (verlangt-Liste) -> (ROT|GRUEN, Gruende)."""
    g = []
    for v in beob.get("pruefung", {}).get("verlangt", []):
        if v == "formfamilie_nicht_kegel" and (dach or {}).get("familie") in (None, "kegel"): g.append(f"Formfamilie {(dach or {}).get('familie')}")
        if v == "aufsatz_aus_fotos" and not [q for q in (dach or {}).get("aufsatz") or [] if q.get("art") == "kugel" and (q.get("n") or 0) >= 3]: g.append("kein Aufsatz (Kugel) aus >= 3 Fotos")
    return ("ROT" if g else "GRUEN"), g


def main():
    # ---- A synthetisch
    dach = dict(gueltig=True, z_traufe=12.0, r_traufe=1.8, z_spitze=14.1, profil=[[12.0, 1.8], [14.1, 0.0]])
    h = dict(id="rund0", form="rund", angenommen=True, kasten=[0.85, 21.68, 1.0, 3.95, 24.74, 10.94], kreis=dict(x=1.48, y=22.81, r=1.665), profil=[[1.25, 1.665], [11.6, 1.68]], dach=dach)
    T = AB.koerper_teile(h); nm = {t["teil"]: t for t in T}
    pruef(set(nm) == {"schaft", "dach"} and nm["dach"]["geo"]["z0"] < 12.0 < 14.1 < nm["dach"]["geo"]["z1"], f"A1. Koerperteile aus der gebauten Form: {[(t['name'], round(t['geo']['z0'], 2), round(t['geo']['z1'], 2)) for t in T]}")
    B = [dict(name="dach_haube", geo=nm["dach"]["geo"], herkunft="test")]
    scheibe = dict(art="fassade", o=[-10.0, 7.0], d=[1.0, 0.0], n=[0.0, 1.0], u0=0.0, u1=15.0, w0=0.0, w1=18.0, z0=10.0, z1=22.5)
    wolke = dict(art="rund", achse=[1.48, 22.81], r=1.665, z0=1.0, z1=10.94)
    Z = dict(scheibe=dict(geo=scheibe), wolke=dict(geo=wolke)); M = dict(scheibe=dict(f1=0.5, n=8), wolke=dict(f1=0.4, n=8))
    U = AB.urteilen(B, Z, M)
    pruef(U["bauteile"][0]["urteil"] == "ROT" and "keine Messzone" in U["bauteile"][0]["grund"], f"A2. Haube ohne eigene Zone ROT, Scheibe 10..22,5 deckt sie nicht ({U['bauteile'][0].get('grund')})")
    Z["rund_rund0_dach"] = dict(geo=nm["dach"]["geo"])
    for n_, soll in ((8, "GRUEN"), (2, "ROT")):
        U = AB.urteilen(B, Z, dict(M, rund_rund0_dach=dict(f1=0.45, n=n_)))
        pruef(U["bauteile"][0]["urteil"] == soll, f"A3. eigene Zone mit {n_} Fotos -> {soll} ({U['bauteile'][0]['urteil']})")
    Mg = {f"z{i}": dict(f1=0.5 + 0.01 * (i % 5), n=8) for i in range(12)}; Mg["rund_rund0_dach"] = dict(f1=0.2, n=8)
    U = AB.urteilen(B, dict(Z, **{k: dict(geo=scheibe) for k in Mg if k.startswith("z")}), Mg)
    pruef(U["bauteile"][0]["urteil"] == "GELB" and U["naechste_teilbau"] == ["dach_haube"], f"A4. F1 0,20 klar unter dem Rest (Schwelle {U['schwelle_gelb']}) -> GELB + naechste Teilbau-Runde")
    # ---- B endmodell_tor.zonen_ableiten
    import endmodell_tor as ET
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "audit")); json.dump(dict(haufen=[h]), open(os.path.join(td, "audit", "koerper_auto.json"), "w")); json.dump([], open(os.path.join(td, "elemente.json"), "w"))
        Zd = ET.zonen_ableiten(td, None, (-10, 7, 5, 25), 50.0)
    pruef("rund_rund0_dach" in Zd and Zd["rund_rund0_dach"]["geo"]["z1"] > 14.1, f"B. Endmodell-Zonen enthalten das Koerperdach aus der gebauten Geometrie ({sorted(Zd)})")
    # ---- C Beobachtung als Abnahme
    mt = json.load(open(os.path.join(R0, "modelle", "schwabentor-1122", "masstabelle.json")))
    bo = [b for b in mt.get("beobachtungen_offen", []) if b.get("merkmal") == "haube_form"]
    pruef(len(bo) == 1, f"C0. Nutzerbeobachtung haube_form in masstabelle.json beobachtungen_offen ({len(bo)})")
    if bo:
        alt = json.load(open(os.path.join(V, "dach_032940.json"))); u_alt, g_alt = haube_abnahme(alt, bo[0])
        pruef(u_alt == "ROT", f"C1. Stand 032940 (Kegel ohne Aufsatz) gegen die Beobachtung -> ROT ({g_alt})")
        pn = os.path.join(V, "dach_neu.json")
        if os.path.exists(pn):
            neu = json.load(open(pn)); u_neu, g_neu = haube_abnahme(neu, bo[0])
            pruef(u_neu == "GRUEN", f"C2. Haube aus Profilpunkten ({neu.get('familie')}, Aufsatz {[(q['art'], q.get('z', q.get('z1'))) for q in neu.get('aufsatz') or []]}) -> GRUEN ({g_neu})")
        else: pruef(False, "C2. dach_neu.json fehlt (Teilbau p1)")
    # ---- D echter Stand
    od = os.path.join(STAND, "repo", "modelle", "schwabentor-1122")
    if os.path.isdir(od):
        with tempfile.TemporaryDirectory() as td:
            arg = [os.path.join(od, "objekt.json"), "--daten", os.path.join(STAND, "daten"), "--bbox=-8.942,8.217,5.153,24.852,53.21", "--aus", os.path.join(td, "a.json")]
            with contextlib.redirect_stdout(io.StringIO()): AB.main(arg)
            J = json.load(open(os.path.join(td, "a.json"))); ke = [e for e in J["bauteile"] if e["name"].startswith("kegeldach_")]
            pruef(ke and ke[0]["urteil"] == "ROT", f"D1. Stand 032940: Kegeldach des Tuermchens ROT 'nicht gemessen' ({ke[0].get('grund') if ke else 'kein Kegeldach-Bauteil'})")
            mp = os.path.join(V, "mess_haube.json")
            if os.path.exists(mp):
                with contextlib.redirect_stdout(io.StringIO()): AB.main(arg + ["--dv", mp, "--modell", "alt"])
                J = json.load(open(os.path.join(td, "a.json"))); ke = [e for e in J["bauteile"] if e["name"].startswith("kegeldach_")]
                pruef(ke and ke[0]["urteil"] != "ROT", f"D2. mit Messung der neuen Zone (dreiervergleich, Pod): Kegeldach {ke[0]['urteil'] if ke else '-'} (Zone {ke[0].get('zone') if ke else '-'}, {ke[0].get('n') if ke else '-'} Fotos)")
            else: print("    (D2 uebersprungen: mess_haube.json fehlt)")
    else: print("    (D uebersprungen: Stand 032940 nicht eingehaengt)")
    print("ERGEBNIS:", "OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
