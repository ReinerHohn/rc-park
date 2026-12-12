#!/usr/bin/env python3
"""test_fleck_gestalt.py - STUFE 'Fleck -> Gestalt' (12.12.2026, Zweig fleck-gestalt-1212, KET184/MM35; Auftrag .claude/auftraege/FLECK_ZU_GESTALT_1212.md).
Verwandt: tools/test_verbindung_kreislauf.py (Register-Ort -> Teil -> Fleck weg), tools/test_luecken_aus_kanten.py, tools/test_abweichung_anbaudach.py (Szene).

Klasse: der Finder meldet fehlt_kante 'kein Bauteil (Formauftrag aus triangulierten Fotokanten)' - das Wort hatte keinen Abnehmer; fehlende VERBINDUNGEN
zwischen zwei vorhandenen Koerpern blieben ueber Laeufe stehen. Generisch (keine Objektnamen/Koordinaten im Code), Attrappe zwei Koerper + fehlendes
Anschlussdach, synthetische Kameras, CPU:
  S1 Schnittwinkel der Sehebenen: Kameras auf einer Geraden parallel zur Kante -> ~0 Grad (Tiefe unbestimmt, nicht annehmen); verteilt -> gross.
  S2 Auswahl (luecken_aus_kanten.fleck_auswahl): Fleck zwischen den Koerpern ueber dem Band -> ausgewaehlt + 'Verbindung fehlt zwischen <A> und <B>';
     unter dem Band / Fremdobjekt / sicher einem Bauteil zugeordnet -> abgelehnt mit Grund; Trichter gezaehlt.
  S3 gepaartes Tor (gepaart_tor) an Zahlen: sinkt + kein neuer Fleck = ok; neuer Fleck ueber dem Band / sinkt nicht / Fotosatz ungleich = gesperrt.
  S4 gepaart_anwenden: gesperrtes Teil verlaesst 'gebaut' (Generator bauteile.luecken_aus_json baut es nicht), FORMAUFTRAG OFFEN + Fotoauftrag,
     luecken_gesperrt.json; ein gesperrter Kasten wird im naechsten Lauf nicht wieder Kandidat.
  S5 Ende-zu-Ende Attrappe: Stufe NUR aus dem Finder-Fleck (keine Kantenstufe, kein Register, ohne RCPARK_LUECKEN_BAUEN) baut das Anschlussdach als
     geschlossenen Koerper; Fleck unter dem Band allein -> kein Kandidat.
  S6 gepaartes Tor mit ECHTEM Finder (gleiche Fotos): Teil richtig -> ok; dasselbe Teil 1,2 m zu hoch (falsche Gestalt) -> gesperrt.
Aufruf: tools/py tools/test_fleck_gestalt.py   (rc 0 = alle ok)
"""
import sys, os, json, math, shutil
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import luecken_aus_kanten as LK
import verbindung_kanten as VK

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


BAND = 0.829   # Testwert = band.summe_schwere aus tools/abweichung_rauschen.json (06.12.); die Funktionen bekommen das Band als Argument


def s1_schnittwinkel():
    a, b = np.array([0.0, 0.0, 10.0]), np.array([4.0, 0.0, 10.0])
    laengs = [dict(C=np.array([x, -20.0, 2.0])) for x in (-12.0, 0.0, 12.0, 24.0)]           # Strassenzug parallel zur Kante
    verteilt = [dict(C=np.array(c, float)) for c in ((0, -20, 2), (25, -8, 2), (-10, -15, 30))]
    w0, w1 = VK.schnittwinkel(laengs, a, b, range(4)), VK.schnittwinkel(verteilt, a, b, range(3))
    pruef(w0 is not None and w0 < VK.SCHNITT_MIN_GRAD and w1 >= 20, f"S1 Schnittwinkel laengs {w0} Grad < {VK.SCHNITT_MIN_GRAD}, verteilt {w1} Grad")
    pruef(VK.schnittwinkel([dict(nr=1)], a, b, [0]) is None, "S1b ohne Kamerazentrum: nicht pruefbar (None), kein Ausschluss")


def flecken():
    W_, A_ = TD.WAND_Y, TD.ACHSE
    return [dict(id=1, art="fehlt_kante", klasse="modell", schwere=1.4, mitte=[0.0, 4.6, 11.2], kasten=[[-1.0, W_ + 0.2, 10.6], [1.0, A_[1] - 0.2, 12.0]],
                 bauteile=[], bauteil_vermerk="kein Bauteil (Formauftrag aus triangulierten Fotokanten)"),
            dict(id=2, art="fehlt_kante", klasse="modell", schwere=0.3, mitte=[0.0, 4.6, 11.2], bauteile=[]),
            dict(id=3, art="fehlt_kante", klasse="fremdobjekt", klasse_grund="Foto-Segmentierung: Baum", schwere=2.0, mitte=[3.0, W_, 3.0]),
            dict(id=4, art="fehlt_kante", klasse="modell", schwere=1.5, mitte=[3.0, W_, 3.0], bauteile=["fenster_f00"]),
            dict(id=5, art="zuviel_kante", klasse="modell", schwere=3.0, mitte=[0.0, W_, 15.0])]


def s2_auswahl(modell):
    aus, ab, tr = LK.fleck_auswahl(flecken(), BAND, mesh=modell)
    pruef([b["id"] for b in aus] == [1] and len(aus[0]["koerperpaar"]) == 2 and aus[0]["beschriftung"].startswith("Verbindung fehlt zwischen Koerper"),
          f"S2a ausgewaehlt nur der Fleck zwischen zwei Koerpern: {[(b['id'], b['beschriftung']) for b in aus]}")
    g = {x["id"]: x["grund"] for x in ab}
    pruef(set(g) == {2, 3, 4} and "Rauschband" in g[2] and "fremdobjekt" in g[3] and "fenster_f00" in g[4],
          f"S2b abgelehnt mit Grund (Band, Fremdobjekt, eigenes Bauteil): {g}")
    pruef(tr.get("ausgewaehlt") == 1 and sum(tr.values()) == 4, f"S2c Trichter zaehlt jeden Fleck der Arten {LK.AUSWAHL_ARTEN}: {tr}")


def s3_tor():
    alt = dict(kamera_liste=["a", "b"], befunde=[dict(art="fehlt_kante", klasse="modell", schwere=1.2, mitte=[0, 4.6, 11.2])])
    teil = [dict(name="K1", kasten=[[-1, 4, 10.4], [1, 5.2, 12.2]])]
    ok = LK.gepaart_tor(alt, dict(kamera_liste=["b", "a"], befunde=[]), teil, BAND)[0]
    neu_f = LK.gepaart_tor(alt, dict(kamera_liste=["a", "b"], befunde=[dict(art="zuviel_kante", klasse="modell", schwere=1.0, mitte=[0, 5, 13.0])]), teil, BAND)[0]
    gleich = LK.gepaart_tor(alt, alt, teil, BAND)[0]
    satz = LK.gepaart_tor(alt, dict(kamera_liste=["a"], befunde=[]), teil, BAND)[0]
    pruef(ok["ok"] and not neu_f["ok"] and not gleich["ok"] and not satz["ok"],
          f"S3 Tor: sinkt {ok['ok']} | neuer Fleck {neu_f['ok']} ({neu_f['grund']}) | sinkt nicht {gleich['ok']} | Fotosatz {satz['ok']} ({satz['grund']})")
    return alt, teil


def s4_anwenden(tmp):
    import bauteile as BT
    P = [[-1, 4, 10.4], [1, 4, 10.4], [0, 4, 12.2], [-1, 5.2, 10.4], [1, 5.2, 10.4], [0, 5.2, 12.2]]
    J = dict(gebaut=[dict(name="K1", kasten=[[-1, 4, 10.4], [1, 5.2, 12.2]], punkte=P, gestalt_quelle={"quelle": "fotokanten"}, beschriftung="Verbindung fehlt zwischen A und B")],
             kandidaten=[dict(name="K1", fotoauftrag="Fotoauftrag: Standpunkt etwa x 0 y 12 Hoehe z 14 m")])
    gp = os.path.join(tmp, "luecken_gesperrt.json")
    z = LK.gepaart_anwenden(J, [dict(name="K1", ok=False, grund="1 neue(r) Fleck(e)")], gp)
    pj = os.path.join(tmp, "luecken_aus_kanten.json"); json.dump(J, open(pj, "w"))
    k0 = BT.M.cube([1, 1, 1]); k1, bel = BT.luecken_aus_json(k0, pj)
    fo = [b for b in J["befunde"] if b["art"] == "formauftrag_offen"]
    pruef(not J["gebaut"] and len(J["gesperrt"]) == 1 and z and z[0].startswith("FORMAUFTRAG OFFEN: Verbindung fehlt") and fo and "Standpunkt" in fo[0]["fotoauftrag"]
          and abs(k1.volume() - 1.0) < 1e-6 and not bel and os.path.exists(gp),
          f"S4a gesperrt: gebaut {len(J['gebaut'])}, Generator-Volumen {k1.volume():.3f} (1.0 = ohne Teil), Zeile {z[:1]}")
    K, ohne, _ = LK.kandidaten(TD.anbau(False), None, [dict(flecken()[0])], fleck_band=BAND, gesperrt=json.load(open(gp)))
    pruef(not K and any(o["art"] == "formauftrag_offen" for o in ohne), f"S4b gesperrter Kasten wird nicht wieder Kandidat: {len(K)} Kandidaten, {[o['art'] for o in ohne]}")


def main():
    tmp = __import__("pfade").temp_ordner(prefix="fleck_gestalt_")
    try:
        s1_schnittwinkel()
        wahr, modell = TD.anbau(True), TD.anbau(False)
        s2_auswahl(modell)
        s3_tor()
        s4_anwenden(tmp)
        # S5 Ende-zu-Ende
        import subprocess
        e_ = {k: v for k, v in os.environ.items() if k not in ("RCPARK_LUECKEN_FLECK_BAUEN", "RCPARK_LUECKEN_BAUEN")}
        d_ = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, %r); import luecken_aus_kanten as L; print(L.FLECK_BAUEN, L.BAUEN)"
                             % os.path.dirname(os.path.abspath(__file__))], capture_output=True, text=True, env=e_).stdout.strip()
        pruef(d_ == "True False", f"S0 Standard ohne Schalter: Fleck-Bau AN (Nullkontrolle gruen, im Schnelltest), Kanten-Bau AUS - FLECK_BAUEN/BAUEN = {d_}")
        LK.BAUEN = False                                                    # Kanten-Bau bleibt aus wie in der Kette
        kams = TL.kameras(wahr)
        LK.FLECK_BAUEN = False
        Ra = LK.stufe(modell, kams, None, befunde=[flecken()[0]], max_kisten=1, fleck_band=BAND, log=lambda *x: None)
        pruef(not Ra["gebaut"] and any(b["art"] == "luecke_baubar" for b in Ra["befunde"]),
              f"S0b Schalter aus: Fleck-Kandidat besteht die Tore, wird aber NICHT gebaut (luecke_baubar): {[b['art'] for b in Ra['befunde']]}")
        LK.FLECK_BAUEN = True                                               # Bauweg pruefen (RCPARK_LUECKEN_FLECK_BAUEN=1)
        R0 = LK.stufe(modell, kams, None, befunde=[flecken()[1]], max_kisten=1, fleck_band=BAND, log=lambda *x: None)
        pruef(not R0["kandidaten"] and not R0["gebaut"], f"S5a Fleck unter dem Band allein -> kein Kandidat: {len(R0['kandidaten'])}")
        R = LK.stufe(modell, kams, None, befunde=flecken(), max_kisten=1, fleck_band=BAND, log=print)
        g = R["gebaut"]; kg = (g[0].get("koerper") or {}) if g else {}
        pruef(len(g) == 1 and g[0]["beschriftung"].startswith("Verbindung fehlt zwischen") and kg.get("wasserdicht") and kg.get("mindestmass_ok")
              and (g[0].get("gestalt_quelle") or {}),
              f"S5b Teil aus dem Finder-Fleck gebaut (ohne RCPARK_LUECKEN_BAUEN): {[(x['name'], x['beschriftung'], x['volumen_m3']) for x in g]} | "
              f"{[(k['name'], k['entscheidung'], (k.get('grund') or '')[:200]) for k in R['kandidaten']]}")
        if not g: print(f"{len(F)} FEHLER"); return 1
        # S6 gepaartes Tor mit echtem Finder
        import abweichungsfinder as AF, test_abweichungsfinder as TA
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w")); json.dump([], open(os.path.join(od, "elemente.json"), "w"))
        for c in kams:
            json.dump({"kamera": c["k"]}, open(os.path.join(od, "messprotokoll", f"K-{c['nr']}.json"), "w"))
            im, sky = TA.foto(wahr, c["k"]); cv2.imwrite(os.path.join(fd, f"{c['nr']}.png"), im)
            cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{c['nr']}.png"), sky.astype(np.uint8) * 255)

        def finder(m, name):
            p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
            AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", "0", "--breite", "800", "--ohne_seg", "--bilder", "0"])
            return json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))
        teil = trimesh.convex.convex_hull(np.array(g[0]["punkte"], float))
        alt = finder(modell, "ohne"); neu = finder(trimesh.util.concatenate([modell, teil]), "mit")
        falsch = teil.copy(); falsch.apply_translation([0, 0, 1.2]); neu_f = finder(trimesh.util.concatenate([modell, falsch]), "falsch")
        e_ok = LK.gepaart_tor(alt, neu, g, BAND)[0]; e_f = LK.gepaart_tor(alt, neu_f, [dict(g[0], kasten=(np.array(g[0]["kasten"]) + [0, 0, 1.2]).tolist())], BAND)[0]
        pruef(e_ok["ok"], f"S6a gepaart (Finder ohne/mit, gleiche Fotos): richtiges Teil bleibt - {e_ok['grund']}")
        pruef(not e_f["ok"], f"S6b gepaart: Teil 1,2 m zu hoch wird gesperrt - {e_f['grund']}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


import test_abweichung_anbaudach as TD
import test_luecken_aus_kanten as TL

if __name__ == "__main__":
    sys.exit(main())
