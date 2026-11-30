#!/usr/bin/env python3
"""Fester Test (~3 s, ohne GPU) fuer tools/rueckprojektion.py - DIE EINE Foto-Rueckprojektion je Bauteil (29.11.2026, Tore-Audit
Doku/projekt/pipeline/tore_audit_2026-11-29.md, Nutzer 21:45 "Methode verbessern, nicht Einzelfixes").
  1 fehlt/erfunden je Foto: fehlt = 1 - recall, erfunden = 1 - praez.
  2 gute Fotos: nah + scharf gewinnen; mind. 3 Blickrichtungen, sonst 'kein Urteil' (3 Fotos aus EINER Richtung = keine Formfamilie).
  3 Urteil: Praezision 0,3 auf allen guten Fotos -> ERFUNDEN; 0,8 -> BELEGT; ein schlechtes Fernfoto unter guten Nahfotos kippt nichts.
  4 GEPAART: derselbe Stand -> 'gleich' (Nullkontrolle); F1 klar schlechter -> 'schlechter' mit RICHTUNG fehlt > 0 (Kanten verloren) bzw. erfunden > 0.
  5 VARIANTENWAHL gepaart: besser ohne Verschlechterung -> gewaehlt; besser in einer, schlechter in einer anderen Zone -> Standard bleibt.
  6 bestand_tor.urteil rechnet mit rueckprojektion.gepaart (gleiche Zahlen) - keine zweite Rechnung.
  7 endmodell_tor.urteilen: 'verschlechtert' nur gepaart; ein absolut NICHT BELEGTER Teil steht in 'rot', aber NICHT in 'verschlechtert'.
  8 merge_sperre.sh sperrt bei endmodell_tor.json 'verschlechtert' (streng, unabhaengig vom Modus) und NICHT bei nur absolutem Befund.
  9 Rueckkopplung: abdeckung_bauteile schreibt audit/naechste_runde.json, bauteil_schleife.naechste_runde liest sie als Auftrag (Zone -> Familie).
 10 dreiervergleich nutzt dieselbe Logik (rueckprojektion.bauteil + gepaart) - Quelltextprobe.
Rot vor der Umsetzung: rueckprojektion.py fehlte (ImportError), merge_sperre las endmodell_tor.json nicht (8 rot), naechste_runde.json gab es nicht (9 rot).
Python: /media/oem/scan/venv-seg/bin/python -I tools/test_rueckprojektion.py"""
import os, sys, json, math, tempfile, subprocess, contextlib, io
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(T); sys.path.insert(0, T)
import rueckprojektion as RP

F = []


def pruef(bed, text):
    print(("    ok " if bed else "    FEHLER ") + text)
    if not bed: F.append(text)


def blick(grad): return [round(math.cos(math.radians(grad)), 3), round(math.sin(math.radians(grad)), 3), 0.2]


def je(praez, recall, n=6, richt=(0, 60, 120, 180, 240, 300), streu=0.01, nah=None):
    """synthetischer Teil-Foto-Bericht: n Fotos, Blickrichtungen richt, kleine feste Streuung."""
    out = {}
    for i in range(n):
        d = streu * (i % 3 - 1)
        out[f"f{i}"] = dict(praez=round(praez + d, 4), recall=round(recall + d, 4), blick=blick(richt[i % len(richt)]), sicht_px=1000 + 10 * i,
                            groesse=dict(px_je_m=(nah or {}).get(f"f{i}", 100.0), schaerfe=50.0, d_m=None, n=0))
    return out


def main():
    # 1
    f_, e_, f1 = RP.werte(dict(praez=0.8, recall=0.6))
    pruef(abs(f_ - 0.4) < 1e-9 and abs(e_ - 0.2) < 1e-9 and abs(f1 - 2 * 0.48 / 1.4) < 1e-9, f"1. fehlt 0,4 / erfunden 0,2 / F1 ({f_:.3f}, {e_:.3f}, {f1:.3f})")
    # 2
    J = je(0.8, 0.6, n=8, nah={"f0": 400.0, "f1": 380.0, "f2": 360.0, "f3": 340.0})
    g = RP.gute_fotos(J); pruef(g == ["f0", "f1", "f2", "f3"], f"2a. gute Fotos = die nahen ({g})")
    U = RP.bauteil(je(0.8, 0.6, n=4, richt=(10, 15, 20, 25)))
    pruef(U["urteil"] == "kein Urteil" and "Blickrichtungen" in U.get("grund", ""), f"2b. 4 Fotos aus EINER Richtung -> kein Urteil ({U['urteil']}: {U.get('grund')})")
    U = RP.bauteil(je(0.8, 0.6, n=4, richt=(0, 90, 180, 270)))
    pruef(U["urteil"] == "BELEGT" and U["richtungen"] >= 3, f"2c. 4 Richtungen (3 gute Fotos) -> beurteilt ({U['urteil']}, {U['richtungen']} Richtungen)")
    J2 = je(0.8, 0.6, n=4); [v.pop("blick") for v in J2.values()]; U = RP.bauteil(J2)
    pruef(U["urteil"] == "BELEGT" and U["richtungen"] is None and "hinweis" in U, "2d. alter Bericht ohne 'blick': beurteilt, Richtungen None + Hinweis")
    # 3
    U = RP.bauteil(je(0.3, 0.6)); pruef(U["urteil"] == "ERFUNDEN" and "erfunden" in U["befunde"], f"3a. Praezision 0,3 -> ERFUNDEN ({U['urteil']}, erfunden {U.get('erfunden')})")
    U = RP.bauteil(je(0.8, 0.6)); pruef(U["urteil"] == "BELEGT" and not U["befunde"], f"3b. Praezision 0,8 -> BELEGT ohne Befund ({U['befunde']})")
    J3 = je(0.8, 0.6, n=8, nah={f"f{i}": 300.0 for i in range(7)}); J3["f7"].update(praez=0.05, recall=0.05)
    U = RP.bauteil(J3); pruef(U["urteil"] == "BELEGT" and "f7" not in U["fotos_gut"], f"3c. schlechtes Fernfoto nicht unter den guten ({U['fotos_gut']})")
    # 4
    A = je(0.8, 0.7, n=8); g0 = RP.gepaart(A, A); pruef(g0["urteil"] == "gleich", f"4a. NULLKONTROLLE derselbe Stand -> gleich ({g0['urteil']})")
    Bv = je(0.8, 0.4, n=8); g1 = RP.gepaart(A, Bv)
    pruef(g1["urteil"] == "schlechter" and g1["richtung"]["fehlt"] > 0.2 and abs(g1["richtung"]["erfunden"]) < 0.01,
          f"4b. Recall 0,7 -> 0,4: schlechter, Richtung fehlt {g1['richtung']}")
    Be = je(0.4, 0.7, n=8); g2 = RP.gepaart(A, Be)
    pruef(g2["urteil"] == "schlechter" and g2["richtung"]["erfunden"] > 0.2, f"4c. Praezision 0,8 -> 0,4: schlechter, Richtung erfunden {g2['richtung']}")
    g3 = RP.gepaart(A, je(0.8, 0.4, n=8), fotos={"f0", "f1"}); pruef(g3["urteil"] == "kein Urteil", f"4d. < 3 gemeinsame Fotos -> kein Urteil ({g3['urteil']})")
    # 5
    S = dict(a=je(0.7, 0.6, n=8), b=je(0.7, 0.6, n=8))
    W = RP.wahl(dict(std=S, v1=dict(a=je(0.9, 0.8, n=8), b=je(0.7, 0.6, n=8))), "std")
    pruef(W["gewaehlt"] == "v1", f"5a. Variante besser in a, gleich in b -> gewaehlt ({W['gewaehlt']}: {W['grund']})")
    W = RP.wahl(dict(std=S, v1=dict(a=je(0.9, 0.8, n=8), b=je(0.4, 0.3, n=8))), "std")
    pruef(W["gewaehlt"] == "std", f"5b. besser in a, SCHLECHTER in b -> Standard bleibt ({W['gewaehlt']}: {W['grund']})")
    # 6
    import bestand_tor as BT
    alt = {f"f{i}": 0.7 + 0.01 * (i % 3) for i in range(6)}; neu = {f: v - 0.1 for f, v in alt.items()}
    Ub = BT.urteil(dict(zonen=dict(z=dict(f1=alt))), dict(z=neu))["zonen"]["z"]; Gp = RP.gepaart(alt, neu)
    pruef(Ub["urteil"] == "RUECKSCHRITT" and Ub["d"] == Gp["d"] and Ub["schwelle"] == Gp["schwelle"], f"6. bestand_tor.urteil = rueckprojektion.gepaart (d {Ub['d']} / {Gp['d']})")
    # 7
    import endmodell_tor as ET
    neu_m = dict(teile=dict(gut=je(0.8, 0.6), schlecht=je(0.3, 0.6)))
    Ue = ET.urteilen(neu_m, None)
    pruef(any("schlecht NICHT BELEGT" in r for r in Ue["rot"]) and Ue["verschlechtert"] == [], f"7a. absolut NICHT BELEGT -> rot, aber nicht 'verschlechtert' ({Ue['verschlechtert']})")
    best = dict(zonen={z: dict(f1={f: RP.werte(v)[2] for f, v in J.items()}, pr={f: [v["praez"], v["recall"]] for f, v in J.items()}) for z, J in
                       dict(gut=je(0.8, 0.8), schlecht=je(0.3, 0.6)).items()})
    Ue = ET.urteilen(neu_m, best)
    pruef(len(Ue["verschlechtert"]) == 1 and Ue["verschlechtert"][0].startswith("gut ") and "verschlechtert" in Ue["zonen"]["gut"]["befunde"]
          and Ue["zonen"]["gut"].get("bestand_richtung", {}).get("fehlt", 0) > 0.1,
          f"7b. gegen Bestand gepaart schlechter -> 'verschlechtert' + Richtung fehlt ({Ue['verschlechtert']}, {Ue['zonen']['gut'].get('bestand_richtung')})")
    # 8
    for name, J, soll in (("verschlechtert", dict(zeit="t", modus="melden", rot=["gut F1 0.8->0.6 RUECKSCHRITT gegen Bestand"], verschlechtert=["gut F1 0.8->0.6 RUECKSCHRITT gegen Bestand"]), 1),
                          ("nur absolut", dict(zeit="t", modus="melden", rot=["schlecht NICHT BELEGT"], verschlechtert=[]), 0)):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "obj", "audit")); json.dump(J, open(os.path.join(td, "obj", "audit", "endmodell_tor.json"), "w"))
            json.dump(dict(zeit="t", rueckschritt=[]), open(os.path.join(td, "obj", "audit", "bestand_tor.json"), "w"))
            r = subprocess.run(["bash", os.path.join(T, "merge_sperre.sh"), "obj"], capture_output=True, text=True, env=dict(os.environ, RCPARK_MERGE_SPERRE_WURZEL=td), cwd=R0)
            pruef(r.returncode == soll and (("RUECKPROJEKTION GEPAART SCHLECHTER" in r.stdout) == (soll == 1)),
                  f"8. merge_sperre {name}: rc {r.returncode} (soll {soll}) {[l for l in r.stdout.splitlines() if 'endmodell_tor' in l][:1]}")
    # 9
    import abdeckung_bauteile as AB, bauteil_schleife as BS
    with tempfile.TemporaryDirectory() as td:
        od = os.path.join(td, "obj"); os.makedirs(os.path.join(od, "audit"))
        json.dump(dict(stl="x.stl"), open(os.path.join(od, "objekt.json"), "w"))
        json.dump([dict(element="Uhr Nord", z0=10.0, z1=12.0), dict(element="Dachflaeche", z0=20.0, z1=25.0)], open(os.path.join(od, "elemente.json"), "w"))
        Zf = os.path.join(td, "zonen.json")
        with contextlib.redirect_stdout(io.StringIO()):
            Zd = ET.zonen_ableiten(od, None, (-5, -5, 5, 5), 30.0)
        json.dump(dict(zonen=Zd), open(Zf, "w"))
        uz = [z for z in Zd if z.startswith("uhr")]
        mess = dict(zonen={z: dict(f1=0.5, n=6, befunde=(["verschlechtert", "fehlt"] if z.startswith("uhr") else [])) for z in Zd})
        mp = os.path.join(td, "mess.json"); json.dump(mess, open(mp, "w"))
        aus = os.path.join(od, "audit", "abdeckung_bauteile.json")
        with contextlib.redirect_stdout(io.StringIO()): AB.main([os.path.join(od, "objekt.json"), "--zonen", Zf, "--mess", mp, "--bbox=-5,-5,5,5,30", "--aus", aus])
        npf = os.path.join(od, "audit", "naechste_runde.json"); NR = json.load(open(npf)) if os.path.exists(npf) else {}
        A = NR.get("auftrag") or []
        pruef(uz and A and A[0].get("zone") in uz and "verschlechtert" in A[0]["befunde"], f"9a. naechste_runde.json: Uhr mit Befund zuerst ({[(e.get('bauteil'), e.get('zone'), e.get('befunde')) for e in A][:3]}; Zonen {sorted(Zd)})")
        L = BS.naechste_runde(npf) if os.path.exists(npf) else []
        pruef(L and L[0]["bauteil"] == "uhr" and "verschlechtert" in L[0]["befunde"], f"9b. bauteil_schleife liest den Auftrag: erste Familie {[(x['bauteil'], x['befunde']) for x in L][:3]}")
    # 11 vorbau_fototor urteilt mit der einen Rueckprojektion (rot vorher: Pixelmittel _gesamt 0,45 -> NICHT BELEGT, obwohl die guten Nahfotos 0,8 zeigen)
    import vorbau_fototor as VF
    Jv = je(0.8, 0.6, n=6, nah={f"f{i}": 300.0 for i in range(6)})
    for i in range(6, 9): Jv[f"f{i}"] = dict(praez=0.1, recall=0.1, blick=blick(30 * i), sicht_px=900, groesse=dict(px_je_m=20.0, schaerfe=5.0, d_m=None, n=0))
    Jv["_gesamt"] = dict(praez=0.45, recall=0.4, f1=0.42, fotos=9)
    u_, g_ = VF.urteil(Jv); pruef(u_ == "BELEGT" and (g_ or {}).get("metrik") == "rueckprojektion_v1", f"11. vorbau_fototor mit Einzelfotos: gute Fotos entscheiden ({u_}, {g_})")
    # 12 NULLNIVEAU je Foto (Befund-Pruefsatz: V3 meldete 15 Zonen 'zu gross' bei +1..3 px gemeinsamem Versatz) + Druck-Mindestmass
    gq = lambda dpx, mp=0.03: dict(d_px=dpx, d_m=dpx * mp, m_je_px=mp, n=200, px_je_m=1 / mp, schaerfe=100.0)
    teile = {}
    for k in range(8):
        dz = -9.0 if k == 0 else 2.5                                            # Zone z0 echt 0,09 m zu klein (minus +2,5 px Versatz), z1..z7 nur Versatz
        teile[f"z{k}"] = {f"f{i}": dict(praez=0.8, recall=0.6, blick=blick(60 * i), sicht_px=1000, groesse=gq(dz + 0.1 * (i % 3) + 2.5 * (k == 0)))
                          for i in range(6)}
    N = RP.nullniveau(teile)
    u0, u3 = RP.bauteil(teile["z3"]), RP.bauteil(teile["z3"], null=N)
    pruef("zu gross" in u0["befunde"] and not u3["befunde"], f"12a. reiner Fotoversatz +2,5 px (0,075 m): ohne Nullniveau 'zu gross'? {u0['befunde']} -> mit Nullniveau {u3['befunde']}")
    u_ = RP.bauteil(teile["z0"], null=N); pruef("zu klein" in u_["befunde"], f"12b. echte Abweichung -9 px (-0,27 m) bleibt 'zu klein' nach Nullniveau ({u_['befunde']}, d {u_.get('groesse', {}).get('d_m')})")
    tk = {f"f{i}": dict(praez=0.8, recall=0.6, blick=blick(60 * i), sicht_px=1000, groesse=gq(-4.0 + 0.1 * (i % 3), 0.01)) for i in range(6)}
    u_ = RP.bauteil(tk); pruef(not u_["befunde"] and u_.get("unter_druckmass") == "zu klein", f"12c. -0,04 m < Druck-Mindestmass 0,07 m: kein Auftrag, Feld unter_druckmass ({u_['befunde']}, {u_.get('unter_druckmass')})")
    # 13 EINZELTEILE (Pruefsatz Runde 2, 30.11.: 51 Falschmeldungen an V3)
    j13 = je(0.8, 0.6, n=6)
    for i in range(3): j13[f"f{i}"].update(praez=0.0, recall=0.0, mk_px=0)          # Modell zeichnet hier keine Kante: 0/0, nicht 'erfunden'
    u_ = RP.bauteil(j13); pruef(u_.get("n") == 3 and "erfunden" not in u_["befunde"], f"13a. Fotos mit mk_px 0 zaehlen nicht ({u_.get('n')} Fotos, {u_['befunde']})")
    k1, k16, k16n3 = RP.k_familie(1), RP.k_familie(16), RP.k_familie(16, n=3)
    pruef(abs(k1 - RP.K) < 1e-6 and 2.8 < k16 < 3.1 and k16n3 > 10, f"13b. k_familie: 1 Test {k1:.2f}, 16 Teile {k16:.2f}, 16 Teile aus 3 Fotos (Student-t) {k16n3:.2f}")
    fam = RP.familie(["a", "b~1", "b~2", "b"]); pruef(fam == {"a": 1, "b~1": 2, "b~2": 2, "b": 1}, f"13c. familie je Gruppe ({fam})")
    t13 = {f"g~{k}": je(0.47, 0.6, n=6, streu=0.03) for k in range(16)}; t13["g"] = je(0.47, 0.6, n=6, streu=0.03)
    U13 = RP.bauteile(t13, null=None)
    pruef("erfunden" in U13["g"]["befunde"] and not any("erfunden" in U13[f"g~{k}"]["befunde"] for k in range(16)),
          f"13d. knapp unter Soll: Gruppe meldet, 16 Einzelteile nicht (Familienkorrektur) ({U13['g']['befunde']}, {U13['g~0']['befunde']})")
    # 14 RUNDE 3 (30.11.): Loch, Form nur je Kantenstueck, Feinkanten gepaart, Fotoauftrag statt 'passt'
    def g14(**kw):
        b = dict(d_px=0.0, d_m=0.0, m_je_px=0.01, n=200, px_je_m=100.0, schaerfe=100.0); b.update(kw); return b
    def j14(**kw):
        return {f"f{i}": dict(praez=0.8, recall=0.6, blick=blick(60 * i), sicht_px=1000, groesse=g14(**{k: (v(i) if callable(v) else v) for k, v in kw.items()})) for i in range(6)}
    # Pruefsatz Runde 3: Loch und Form je Stueck NICHT trennscharf -> Standard nur Hinweis; mit Schalter Befund (Versuche)
    u0 = RP.bauteil(j14(innen_ohne_kante=lambda i: 0.85 + 0.01 * i, aussen_ohne_kante=0.1, n_innen_rand=200))
    RP.LOCH_BEFUND = True; u_ = RP.bauteil(j14(innen_ohne_kante=lambda i: 0.85 + 0.01 * i, aussen_ohne_kante=0.1, n_innen_rand=200)); RP.LOCH_BEFUND = False
    pruef(u0.get("loch_hinweis") and "loch" not in u0["befunde"] and "loch" in u_["befunde"],
          f"14a. innere Modellkanten ohne Fotokante (0,85 gegen Aussenrand 0,1): Hinweis {u0.get('loch_hinweis')}, Befund nur mit Schalter ({u_['befunde']}, {u_.get('loch')})")
    u_ = RP.bauteil(j14(innen_ohne_kante=0.15, aussen_ohne_kante=0.1, n_innen_rand=200))
    pruef("loch" not in u_["befunde"] and not u_.get("loch_hinweis"), f"14b. innen wie aussen -> kein loch ({u_['befunde']})")
    RP.FORM_BEFUND = True
    u_ = RP.bauteil(j14(form_c_px=lambda i: 4.0 + 0.1 * i)); u2 = RP.bauteil(j14(form_c_px=lambda i: 4.0 + 0.1 * i, form_n_stuecke=2)); RP.FORM_BEFUND = False
    u3 = RP.bauteil(j14(form_c_px=lambda i: 4.0 + 0.1 * i, form_n_stuecke=2))
    pruef("form falsch" not in u_["befunde"] and u_.get("form_hinweis") and "form falsch" in u2["befunde"] and "form falsch" not in u3["befunde"] and u3.get("form_hinweis"),
          f"14c. Form: ganzer Umriss nie Befund ({u_['befunde']}), je Stueck nur mit Schalter ({u2['befunde']}), Standard Hinweis ({u3['befunde']}/{u3.get('form_hinweis')})")
    al = {f"f{i}": dict(praez=0.8, recall=0.6, praez_f=0.6, recall_f=0.7 + 0.01 * (i % 2), mkf_px=300) for i in range(6)}
    ne = {f"f{i}": dict(praez=0.8, recall=0.6, praez_f=0.6, recall_f=0.4 + 0.01 * (i % 3), mkf_px=300) for i in range(6)}
    g1, g2 = RP.gepaart(al, ne), RP.gepaart(al, ne, fein=True, k=lambda n_: RP.k_familie(8, n=n_))
    pruef(g1["urteil"] == "gleich" and g2["urteil"] == "schlechter" and g2["richtung"].get("fehlt", 0) > 0.2,
          f"14d. Feinkanten gepaart sehen fehlende Ziffern (grob {g1['urteil']}, fein {g2['urteil']} {g2.get('richtung')}, k {g2.get('k')})")
    u_ = RP.bauteil(j14(d_m=lambda i: 0.3 * (i - 2.5) / 2.5))
    pruef(u_.get("fotoauftrag") and not u_["befunde"], f"14e. Groessenschwelle > Druckmass: kein 'passt'-Beleg, Fotoauftrag ({u_.get('fotoauftrag')})")
    # 10
    src =open(os.path.join(T, "versuche", "dreiervergleich_1128", "dreiervergleich.py")).read()
    pruef('__import__("rueckprojektion").bauteil(' in src and '__import__("rueckprojektion").gepaart(' in src, "10. dreiervergleich rechnet mit rueckprojektion.bauteil + gepaart")
    print("ERGEBNIS:", "OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
