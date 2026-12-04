#!/usr/bin/env python3
"""test_portal_profil.py - synthetischer Test 'Portal mit Profil' + 'Lage des Rundkoerpers aus Fotokanten' (04.12.2026, Befund TOR55 Tuer f04), < 15 s, nur CPU.

Befund: Tuer f04 im runden Treppenturm (Bestand-Tor 0,59-0,62 gegen 0,756): Portal nur flacher Rechteckrahmen; die Zylinder-Abwicklung setzte Portal/Tuerblatt
RELATIV zum Umriss-Kreis, dessen Scheitel 0,15-0,2 m vor den triangulierten Fotokanten liegt. Teile:
  A tools/portal_profil.profil_waehlen: echte Kantenliste f04 (04.12., foto_suche trianguliert, mit Tuerblatt-/Buckelquader-Stoerkanten) -> Fase 0,085..1,154 in der
    Vorderseite, Loch 0,214..1,060 bei w -0,15, Lochoberkante 2,342 (Sweep-Tiefe); ohne Fasenkante / ungleich tiefe Lochkanten -> kein Profil (Grund).
  B bauteile.loch_gewaende_spaet: Profil gueltig -> Fase (schraege Laibung) + lichte Oeffnung + Tuerblatt; ROTE PROBE PORTAL_PROFIL=0 (alter Stand: Wandbild-Loch
    als Kasten, kein Fasenschnitt); ohne gueltige gestalt_quelle kein Profil.
  C bauteile.zylinder_ersetzt / zylinder_tuer_spaet: ebenes Portal mit gueltigem Profil geht vor der Zylinder-Abwicklung derselben Tuer.
  D tools/rund_aus_umriss.lage_aus_fotokanten: Punkte einer Seite in einer Ebene 0,15 m innerhalb des Kreises -> Kappung in DIESER Ebene (fotokanten_einbauen
    ersetzt die Textur-Kappung des Sektors); Punkte rundum auf einem anderen Kreis -> Kreis neu (Achse + Radius); Punkte auf dem Kreis -> bestaetigt.
  E tools/bauart_kanten.portal_kanten: erwartete Kanten des Bausteins (Aussenkante, Fase, Loch als Doppelkante).
"""
import sys, os, json, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["RCPARK_GEWAENDE_BAUART"] = "erhaben"
from pfade import temp_ordner
import gestalt_quelle as GQ

F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def nahe(a, b, tol): return a is not None and b is not None and abs(a - b) <= tol


def k(lage, w, n=14, sp=5, se_w=0.005, modus="trianguliert"):
    return dict(urteil="gemessen", lage=lage, w=w, n_fotos=n, standpunkte=sp, se_w=se_w, se_m=0.003, modus=modus, fotos=[f"f{i}" for i in range(n)])


# echte triangulierte Kanten Tuer f04 (Erkundung 04.12., /media/oem/rcdaten/tmp/portal_0412/erk2.log), Vorderseite +0,005 (gewaende_vorderseite)
LINKS = [k(-0.099, -0.372, 14, 4), k(-0.0094, 0.040, 15, 5), k(0.017, -0.401, 13, 3), k(0.035, 0.097, 14, 5), k(0.050, -0.071, 15, 5), k(0.053, -0.352, 15, 5),
         k(0.085, -0.006, 16, 6), k(0.123, -0.211, 14, 6), k(0.162, -0.251, 15, 5), k(0.214, -0.154, 16, 6)]
RECHTS = [k(0.982, -0.344, 10, 6), k(1.046, -0.377, 11, 4), k(1.060, -0.151, 13, 5), k(1.098, -0.244, 9, 5), k(1.154, -0.025, 16, 7), k(1.175, -0.207, 11, 6),
          k(1.187, 0.015, 16, 7), k(1.260, -0.105, 12, 6), k(1.334, -0.020, 15, 6)]
OBEN = [k(2.342, -0.154, 14, 7, None, "Tiefe aus dem Sweep (w* -0.15)"), k(2.380, -0.45, 15, 7, None, "Tiefe aus dem Sweep (w* -0.45)"),
        k(2.435, -0.087, 16, 7, 0.037), k(2.68, -0.018, 16, 7, 0.046), k(2.757, 0.025, 16, 7, 0.039), k(2.992, -0.069, 14, 6, 0.021)]
LOCH = dict(u0=0.143, u1=1.059, z0=0.291, z1=2.404)


def teil_a():
    import portal_profil as PP
    gl, gr, go = PP.gueltige_kanten(LINKS), PP.gueltige_kanten(RECHTS), PP.gueltige_kanten(OBEN, sweep_tiefe=True)
    P = PP.profil_waehlen(gl, gr, go, 0.005, LOCH, (-0.048, 1.338), dmin=0.0696)
    s = P.get("stufen") or [{}, {}]
    pruef(nahe(s[0].get("u0"), 0.085, 1e-3) and nahe(s[0].get("u1"), 1.154, 1e-3) and nahe(s[0].get("w"), -0.0155, 2e-3),
          f"A: Fase in der Vorderseite links 0,085 / rechts 1,154 (innerste Vorderkante) -> {s[0]}")
    pruef(nahe(s[1].get("u0"), 0.214, 1e-3) and nahe(s[1].get("u1"), 1.060, 1e-3) and nahe(s[1].get("w"), -0.1525, 2e-3),
          f"A: lichte Oeffnung = gleich tiefes Kantenpaar mit den meisten Fotos (0,214/1,060 w -0,15; nicht Tuerblatt 0,162/1,098, nicht Buckelquader) -> {s[1]}")
    pruef(nahe(s[1].get("z1"), 2.342, 1e-3) and P["sturz"]["z_loch_quelle"] == "Fotokante", f"A: Lochoberkante 2,342 aus waagrechter Kante in Lochtiefe (Sweep) -> {P.get('sturz')}")
    pruef("umlaufendes Profil" in P["sturz"]["quelle"] and nahe(s[0].get("z1"), 2.342 + P["fasenbreite"], 1e-3),
          f"A: Fasenoberkante ohne waagrechte Vorderkante = Baustein-Regel (Fasenbreite {P.get('fasenbreite')}) -> z {s[0].get('z1')}")
    pruef(len(PP.gueltige_kanten(OBEN)) < len(go), "A: Sturzkanten mit Sweep-Tiefe nur mit sweep_tiefe=True")
    P2 = PP.profil_waehlen([q for q in gl if abs(q["w"] - 0.005) > 0.06], gr, go, 0.005, LOCH, (-0.048, 1.338), dmin=0.0696)
    pruef("stufen" not in P2 and "Fasenkante" in P2.get("grund", ""), f"A: ohne Vorderkante links -> kein Profil ({P2.get('grund')})")
    P3 = PP.profil_waehlen([k(0.214, -0.154)], [k(1.060, -0.30), k(1.187, 0.015)], [], 0.005, LOCH, (-0.048, 1.338), dmin=0.0696)
    pruef("stufen" not in P3 and "Lochkanten-Paar" in P3.get("grund", ""), f"A: Lochkanten verschieden tief -> kein Profil ({P3.get('grund')})")
    pruef(len(PP.gueltige_kanten([k(0.2, -0.1, 14, 2)])) == 0 and len(PP.gueltige_kanten([k(0.2, -0.1, 2, 5)])) == 0,
          "A: Kante aus < 3 Standpunkten / < 3 Fotos zaehlt nicht")


def profil_eintrag(gq=True):
    st = [dict(rolle="fase", u0=0.085, u1=1.154, z1=2.45, w=-0.0155), dict(rolle="loch", u0=0.214, u1=1.060, z1=2.342, w=-0.1525)]
    return dict(stufen=st, gestalt_quelle=GQ.messung("portal_profil", fotos=["a", "b", "c", "d"], n_fotos=4, stufen=st) if gq else None)


def tuer_json(d5, profil):
    vs = dict(w=0.005, links=dict(u=-0.018, w=0.024), rechts=dict(u=1.338, w=-0.014), gestalt_quelle=GQ.messung("gewaende_vorderseite", fotos=list("abcd"), n_fotos=4, w=0.005))
    G = dict(umriss=[[-0.048, 0.3], [1.338, 0.3], [1.338, 2.87], [-0.048, 2.87]], hoehe=0.07, hoehe_quelle="ANNAHME Druckmindestmass", vorderseite=vs)
    if profil: G["profil"] = profil
    tuer = dict(u0=0.143, u1=1.059, z0=0.291, z1=2.404, art="tuer", stimmen_min=3, tiefe=0.25, tiefe_quelle="Ebenen-Sweep", loch=dict(LOCH),
                bogen=dict(form="gerade", kaempfer=2.404, scheitel=2.404), gewaende=G)
    f5 = os.path.join(d5, "fenster_auto.json"); json.dump({"f04": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], fenster=[tuer])}, open(f5, "w")); return f5


def teil_b():
    from bauteile import fenster_aus_json, loch_gewaende_spaet, _oberflaeche_w, Wand
    from manifold3d import Manifold as M
    W = Wand((0.0, 0.0), (1.0, 0.0), aussen=(0.0, 1.0))

    def lauf(profil, umgeb=None):
        f5 = tuer_json(temp_ordner("test_portal_profil_"), profil)
        wand = M.cube((8.0, 3.0, 8.0)).translate((-4.0, -3.0, 0.0)); kf, _ = fenster_aus_json(wand, f5)
        alt = os.environ.get("PORTAL_PROFIL")
        if umgeb is not None: os.environ["PORTAL_PROFIL"] = umgeb
        try: kk, b = loch_gewaende_spaet(kf, f5)
        finally:
            if alt is None: os.environ.pop("PORTAL_PROFIL", None)
            else: os.environ["PORTAL_PROFIL"] = alt
        return _oberflaeche_w(kk, W, [(0.0, 1.5), (0.18, 1.5), (0.6, 1.5), (1.12, 1.5), (0.6, 2.40), (2.5, 1.5)], w_von=1.0), b

    s, b = lauf(profil_eintrag())
    pruef(nahe(s[0], 0.005, 0.01), f"B: Gewaende-Vorderseite +0,005 (w {s[0]})")
    f18 = -0.0155 + (0.18 - 0.085) / (0.214 - 0.085) * (-0.1525 + 0.0155)
    pruef(nahe(s[1], f18, 0.015), f"B: FASE links: u 0,18 liegt auf der schraegen Laibung w {f18:+.3f} (w {s[1]})")
    f112 = -0.0155 + (1.154 - 1.12) / (1.154 - 1.060) * (-0.1525 + 0.0155)
    pruef(nahe(s[3], f112, 0.015), f"B: FASE rechts: u 1,12 auf der Laibung w {f112:+.3f} (w {s[3]})")
    pruef(nahe(s[2], -0.25, 0.02), f"B: Tuerblatt in der Lochtiefe ws - tf (w {s[2]})")
    pruef(s[4] is not None and s[4] > -0.16, f"B: ueber der Lochoberkante 2,342 (z 2,40) Fase/Sturz, kein Loch (w {s[4]})")
    pruef(nahe(s[5], 0.0, 0.01), f"B: Wand neben dem Portal unveraendert (w {s[5]})")
    pruef(any("Portal mit Profil" in str(x.get("hinweis", "")) for x in b), "B: Beleg nennt das Portal mit Profil")
    s0, _ = lauf(profil_eintrag(), umgeb="0")
    pruef(nahe(s0[1], -0.25, 0.02) and not nahe(s0[3], f112, 0.015), f"B ROTE PROBE: PORTAL_PROFIL=0 = Wandbild-Loch als Kasten ohne Fase (u 0,18 w {s0[1]}, u 1,12 w {s0[3]})")
    s1, _ = lauf(profil_eintrag(gq=False))
    pruef(nahe(s1[1], -0.25, 0.02), f"B: Profil ohne gueltige gestalt_quelle wird nicht gebaut (u 0,18 w {s1[1]})")


def teil_c():
    from bauteile import zylinder_ersetzt, zylinder_tuer_spaet
    from manifold3d import Manifold as M
    d5 = temp_ordner("test_portal_zyl_"); f5 = tuer_json(d5, profil_eintrag())
    o = dict(gueltig=True, gestalt_quelle=GQ.messung("zylinder_oeffnung_mass", fotos=["a", "b", "c"], n_fotos=3), art="tuer", rund_id="r0", az_frontal=90.0,
             y0=-0.45, y1=0.45, z0=0.3, z1=2.4, r_blatt=1.4, r_gewaende=1.6, ersetzt=dict(fassade="f04", zone=[0.143, 1.059, 0.291, 2.404]))
    json.dump(dict(achse=[0.5, -1.5], oeffnungen=[o]), open(os.path.join(d5, "zylinder_oeffnungen.json"), "w"))
    pruef(zylinder_ersetzt(f5) == {}, f"C: Zylinder-Oeffnung ersetzt das ebene Portal mit Profil NICHT ({zylinder_ersetzt(f5)})")
    zyl = M.cylinder(4.0, 1.665, 1.665, 96).translate((0.5, -1.5, 0.0)); v0 = zyl.volume()
    kk, b = zylinder_tuer_spaet(zyl, os.path.join(d5, "zylinder_oeffnungen.json"))
    pruef(abs(kk.volume() - v0) < 1e-6 and any("ebenes Portal" in str(x.get("element")) for x in b), "C: zylinder_tuer_spaet baut diese Tuer nicht (Beleg 'durch ebenes Portal ersetzt')")
    f5b = tuer_json(temp_ordner("test_portal_zyl2_"), None); json.dump(dict(achse=[0.5, -1.5], oeffnungen=[o]), open(os.path.join(os.path.dirname(f5b), "zylinder_oeffnungen.json"), "w"))
    pruef(zylinder_ersetzt(f5b).get("f04"), "C ROTE PROBE: ohne Profil ersetzt die Zylinder-Oeffnung wie bisher")


def teil_d():
    import rund_aus_umriss as RU
    x, y, r = 1.48, 22.81, 1.665; rz = lambda z: r
    # Ebene x = 2.98 (0,165 innerhalb des Kreisscheitels 3,145), Punkte u -0,7..+0,7 und z 1..10 (Portal-Aussenkanten, Schlitze)
    P = [dict(x=2.98 + e, y=y + t, z=z, quelle="t") for t, z, e in ((-0.6, 1.3, 0.01), (0.55, 1.3, -0.01), (0.0, 4.9, 0.0), (-0.05, 7.9, 0.005), (0.05, 10.1, -0.005))]
    L = RU.lage_aus_fotokanten(P, x, y, rz)
    K = L.get("kappung") or {}
    pruef(L["urteil"] == "kappung" and nahe(K.get("abstand"), K.get("nx", 0) * 2.98 + K.get("ny", 0) * y, 0.01) and nahe(K.get("theta"), 0.0, 2.0) and nahe(K.get("d"), -0.165, 0.01) and K.get("z0") == 0.0,
          f"D: Punkte in einer Ebene innerhalb des Kreises -> Kappung in der Ebene x 2,98 (Sektor 0, d -0,165, ab z 0) -> {L['urteil']} {K}")
    tex = [dict(theta=0, nx=1.0, ny=0.0, abstand=3.025, d=-0.12, r_kreis=r, z0=0.0, z1=10.0, offen_oben=True), dict(theta=-180, nx=-1.0, ny=0.0, abstand=0.047, d=-0.14, r_kreis=r, z0=0.0, z1=10.0)]
    neu = RU.fotokanten_einbauen(tex, L)
    k0 = [q for q in neu if abs(q["theta"]) < 16]
    pruef(len(neu) == 2 and len(k0) == 1 and k0[0].get("quelle") == "fotokanten" and k0[0].get("offen_oben") and k0[0]["z1"] == 10.1,
          f"D: Fotokanten-Kappung ersetzt die Textur-Kappung ihres Sektors (Hoehe vereinigt, offen oben), Sektor -180 bleibt -> {[(q['theta'], q['abstand']) for q in neu]}")
    # Punkte rundum auf einem anderen Kreis (Mitte +0,1/-0,05, r 1,58) -> Kreis neu
    Q = [dict(x=1.58 + 1.58 * math.cos(a), y=22.76 + 1.58 * math.sin(a), z=2.0, quelle="t") for a in np.radians([-80, -30, 10, 60, 100])]
    L2 = RU.lage_aus_fotokanten(Q, x, y, rz)
    pruef(L2["urteil"] == "kreis" and nahe(L2.get("x"), 1.58, 0.01) and nahe(L2.get("y"), 22.76, 0.01) and nahe(L2.get("r"), 1.58, 0.01),
          f"D: Punkte rundum (Bogen {L2.get('bogen_grad')} Grad) -> Kreis neu x/y/r -> {L2['urteil']} {L2.get('x')}/{L2.get('y')}/{L2.get('r')}")
    Q3 = [dict(x=x + r * math.cos(a), y=y + r * math.sin(a), z=3.0, quelle="t") for a in np.radians([-20, 0, 25])]
    L3 = RU.lage_aus_fotokanten(Q3, x, y, rz)
    pruef(L3["urteil"] == "bestaetigt", f"D: Punkte auf dem Kreis -> bestaetigt ({L3['urteil']})")
    pruef(RU.lage_aus_fotokanten(P[:2], x, y, rz)["urteil"] == "keine", "D: < 3 Punkte -> keine Entscheidung")
    pruef(RU.fotokanten_einbauen(tex, L3) == tex, "D: ohne Kappung bleibt die Textur-Kappung (alter Stand)")


def teil_e():
    import bauart_kanten as BK
    f = json.load(open(tuer_json(temp_ordner("test_portal_bk_"), profil_eintrag())))["f04"]
    L = BK._Liste("f04", f); BK.fenster_kanten(L, f["fenster"][0], 0)
    kk = {k["teil"].split("/portal/")[-1]: k for k in L.k if "/portal/" in k["teil"]}
    pruef(set(kk) == {"aussen", "fase", "loch"} and nahe(float(kk["fase"]["uzw"][0, 2]), -0.0155, 1e-6) and nahe(float(kk["loch"]["uzw"][0, 2]), -0.1525, 1e-6)
          and kk["fase"]["doppel"] and nahe(kk["fase"]["doppel"][0][1], 0.137, 1e-3),
          f"E: bauart_kanten erwartet Portal-Kanten aussen/fase/loch in ihrer Tiefe, Fase-Loch als Doppelkante 0,137 -> {sorted(kk)}")
    f2 = json.load(open(tuer_json(temp_ordner("test_portal_bk2_"), None)))["f04"]; L2 = BK._Liste("f04", f2); BK.fenster_kanten(L2, f2["fenster"][0], 0)
    pruef(not [k for k in L2.k if "/portal/" in k["teil"]], "E: ohne Profil keine Portal-Kanten (alter Stand)")


def teil_f():
    """F (TOR75/KET76, Kette 1204b2: BAUWEISE 68/78 -> 60/72): das ebene Portal ERSETZT die Zylinder-Oeffnung - deren Vektor-Element 'Tuer im Rundkoerper (Vektor)'
    wurde zum Bericht, und 'N Loch/Gewaende nachgezogen' wurde ungemessen, weil der Tuer-Eintrag selbst keine gestalt_quelle traegt (Form kommt aus dem Profil).
    Klasse: ein Baustein, der eine gemessene Form baut, muss deren gestalt_quelle weitergeben (bauweise_bilanz.klasse)."""
    from bauteile import fenster_aus_json, loch_gewaende_spaet
    from bauweise_bilanz import klasse
    from manifold3d import Manifold as M

    def lauf(profil, umgeb=None):
        d5 = temp_ordner("test_portal_bw_"); f5 = tuer_json(d5, profil)
        o = dict(gueltig=True, gestalt_quelle=GQ.messung("zylinder_oeffnung_mass", fotos=["a", "b", "c"], n_fotos=3), art="tuer", rund_id="r0", az_frontal=90.0,
                 y0=-0.45, y1=0.45, z0=0.3, z1=2.4, r_blatt=1.4, r_gewaende=1.6, ersetzt=dict(fassade="f04", zone=[0.143, 1.059, 0.291, 2.404]))
        json.dump(dict(achse=[0.6, -1.5], oeffnungen=[o]), open(os.path.join(d5, "zylinder_oeffnungen.json"), "w"))
        alt = os.environ.get("PORTAL_PROFIL")
        if umgeb is not None: os.environ["PORTAL_PROFIL"] = umgeb
        try:
            wand = M.cube((8.0, 3.0, 8.0)).translate((-4.0, -3.0, 0.0)); kf, _ = fenster_aus_json(wand, f5)
            _, b = loch_gewaende_spaet(kf, f5)
        finally:
            if alt is None: os.environ.pop("PORTAL_PROFIL", None)
            else: os.environ["PORTAL_PROFIL"] = alt
        return [(klasse(x)[0], str(x.get("element")), x) for x in b]

    K = lauf(profil_eintrag())
    port = [k for k in K if "Portal mit Profil" in k[1] and k[0] != "vorgang"]
    pruef(len(port) == 1 and port[0][0] == "vektor_fotomass" and (port[0][2].get("gestalt_quelle") or {}).get("werkzeug") == "portal_profil",
          f"F: ebenes Portal mit Profil ist EIN Vektor-Element mit gestalt_quelle portal_profil (ersetzt 'Tuer im Rundkoerper (Vektor)') -> {[(k[0], k[1][:70]) for k in port]}")
    lg = [k for k in K if "Loch/Gewaende auf der echten Oberflaeche" in k[1]]
    pruef(len(lg) == 1 and lg[0][0] == "vektor_fotomass", f"F: 'Loch/Gewaende nachgezogen' bleibt Vektor (Form des Portal-Lochs aus dem Profil) -> {[(k[0], k[1][:60]) for k in lg]}")
    pruef(not [k for k in K if k[0] == "ungemessen"], f"F: kein ungemessenes Element -> {[(k[0], k[1][:60]) for k in K if k[0] == 'ungemessen']}")
    K0 = lauf(profil_eintrag(), umgeb="0")
    pruef(not [k for k in K0 if "Portal mit Profil" in k[1]] and [k for k in K0 if k[0] == "vektor_fotomass" and "im Rundkoerper" in k[1]],
          f"F ROTE PROBE: PORTAL_PROFIL=0 -> kein Portal-Element, die Zylinder-Tuer baut ihr Vektor-Element wie bisher -> {[(k[0], k[1][:50]) for k in K0]}")
    K1 = lauf(profil_eintrag(gq=False))
    pruef(not [k for k in K1 if "Portal mit Profil" in k[1] and k[0] == "vektor_fotomass"], "F: Profil ohne gueltige gestalt_quelle -> kein Vektor-Portal")


def main():
    teil_a(); teil_b(); teil_c(); teil_d(); teil_e(); teil_f()
    print(f"test_portal_profil: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
