#!/usr/bin/env python3
"""test_foto_suche_uebernahme.py - UEBERNAHME der Suche vom Foto aus in die Massliste (04.12.2026, Auftrag "Stufe foto_suche schreibt ein Mass";
synthetisch, CPU, < 3 s). Vorher mass die Stufe nur (audit) - BAUWEISE stand still (63/75, Uhr #132/#133 'katalog').
  A Kriterien uebernahme_pruefen (nicht lockern): gemessen + >= 3 Fotos aus >= 3 Standpunkten + SE <= rueckrechnung.SE_MAX_M + Formklasse -> ja;
    Sekunden-Serie (ein Standpunkt, echt Durchfahrt f01) / ohne Kamerazentren / 2 Fotos / SE 8,6 mm /
    'kein Mass' / Kreis naeher an der Ziffernband-Fuge / Zielkante falscher Form / Zielkante 'fuge' -> nein. Keine eigene SE-Schwelle in foto_suche.
  B uebernehmen: Uhr d_aussen 5,047 -> 4,9816, vektor/ra abgeleitet 2,4908 (EIN Mass), Sicherung *.vor_foto_suche = Messstand, foto_korrektur am Element
    (quelle foto_suche, Fotos, SE, Zeit), gestalt_quelle 'foto_suche' gueltig (GQ.gueltig); sonst nichts geaendert. Fenster mit nur nische/u0,u1 gemessen:
    Werte ja, gestalt_quelle NEIN (unvollstaendig, Grund nennt die fehlenden Felder); Parameter mit 2 Fotos bleibt unveraendert.
  C bauweise_bilanz: Uhr-Beleg mit dieser gestalt_quelle = vektor_fotomass (Text 'Baukasten' allein = katalog).
  D Schalter: ohne --uebernehmen kein Aufruf (Standard aus), Kette nur mit MIT_FOTO_SUCHE_UEBERNAHME=1 + Neubau 'bauen_mit_foto_suche'.
  E Zweite Uebernahme auf der schon korrigierten Datei: Sicherung bleibt der Messstand.
  F bauart_kanten.mass_ziel liefert Element + MASS_ZIEL-Schluessel (Uhr 'uhr', Element f00/uhren/0).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_foto_suche_uebernahme.py   rc 0 = gruen.
"""
import os, sys, json, copy, re
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import foto_suche as FS, bauweise_bilanz as BB, gestalt_quelle as GQ, rueckrechnung as RR, bauart_kanten as BA
from pfade import temp_ordner

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


FOTOS = [f"IMG_{i:02d}" for i in range(12)]
KC = {f: [3.0 * i, 40.0, 1.6] for i, f in enumerate(FOTOS)}          # je Foto ein eigener Standpunkt (3 m auseinander)


def uhr_prot(pfad="f00/uhren/0/d_aussen", groesse="durchmesser", r=2.4908, wert=4.9816, se=0.001, n=10, urteil="gemessen"):
    E = [dict(name="umriss:r2.523", art="kreis", lage=[0.143, 32.262, 2.5235], kantenart="umriss", ziel=True),
         dict(name="ring:r1.636", art="kreis", lage=[0.143, 32.262, 1.636], kantenart="ring", ziel=False),
         dict(name="ring:r1.589", art="kreis", lage=[0.143, 32.262, 1.589], kantenart="ring", ziel=False),
         dict(name="fuge:r2.436", art="kreis", lage=[0.143, 32.262, 2.436], kantenart="fuge", ziel=False)]
    K = {"umriss:r2.523": dict(urteil=urteil, r=r, u=0.07, z=31.97, se_m=se / 2, n_fotos=n, fotos=FOTOS[:n]), "ring:r1.636": dict(urteil="zugeordnet", r=1.62)}
    return dict(id="fs_uhr", datei="audit/uhren_auto.json", pfad=pfad, wert_vorher=5.047 if groesse == "durchmesser" else 2.5235, urteil=urteil, wert=wert, se_m=se,
                streuung_m=0.003, fotos=FOTOS[:n], n_fotos=n, element="f00/uhren/0", mass_schluessel="uhr", groesse=groesse, ziel_art="umriss",
                erwartet=E, kanten=K, zuordnung=dict(kreis=dict(verschiebung=[-0.03, -0.25])), bild="/x/fs_uhr.jpg", kamera_C=dict(KC))


def uhr_mitte_prot(achse, wert):
    """04.12.2026: Kreismitte u/z ist ein eigenes Kantenmass der Uhr (MASS_ZIEL mitte_u/mitte_z) - ohne sie ist die Uhr nicht vollstaendig gemessen."""
    p = uhr_prot(pfad=f"f00/uhren/0/{achse}", groesse=f"mitte_{achse}", wert=wert, se=0.002)
    p.update(id=f"fs_uhr_{achse}", wert_vorher=0.143 if achse == "u" else 32.262); return p


def nische_prot(seite="links", lage=-2.9203, n=12, se=0.0029):
    nm = f"nische:umriss:{seite}"; feld = "u0" if seite == "links" else "u1"
    E = [dict(name="nische:umriss:links", art="senkrecht", lage=-2.951, kantenart="umriss", ziel=seite == "links"),
         dict(name="nische:umriss:rechts", art="senkrecht", lage=-0.821, kantenart="umriss", ziel=seite == "rechts"),
         dict(name="oeffnung:rahmen:links", art="senkrecht", lage=-2.25, kantenart="rahmen+laibung", ziel=False),
         dict(name="oeffnung:rahmen:rechts", art="senkrecht", lage=-1.60, kantenart="rahmen+laibung", ziel=False)]
    K = {nm: dict(urteil="gemessen", lage=lage, se_m=se, n_fotos=n, fotos=FOTOS[:min(n, 10)])}
    return dict(id=f"fs_n{feld}", datei="audit/fenster_auto.json", pfad=f"f00/fenster/0/nische/{feld}", wert_vorher=-2.951 if feld == "u0" else -0.821, urteil="gemessen",
                wert=lage, se_m=se, streuung_m=0.007, fotos=FOTOS[:min(n, 10)], n_fotos=n, element="f00/fenster/0", mass_schluessel="fenster", groesse="links" if feld == "u0" else "rechts",
                ziel_art="umriss", erwartet=E, kanten=K, zuordnung=dict(senkrecht=dict(verschiebung=[0.022])), kamera_C=dict(KC))


def masslisten(d):
    a = os.path.join(d, "audit"); os.makedirs(a, exist_ok=True)
    U = dict(u=0.143, z=32.262, d_aussen=5.047, d_innen=3.18, kasten=[-2.43, 2.79, 29.71, 34.94], quelle="tools/uhren_wandbild.py", zifferblatt="uhr_f00_0.npz", variante="vektor",
             vektor=dict(richtung=1, ra=2.5235, ri=1.59, band=dict(rand_aussen=-0.0177, rand_innen=0.0464)))
    Ju = dict(f00=dict(o=[3.736, 15.285], d=[-0.0297, 0.9996], n=[0.9996, 0.0297], uhren=[U]))
    Fe = dict(u0=-2.25, u1=-1.60, z0=20.0, z1=22.0, stimmen_min=3, nische=dict(u0=-2.951, u1=-0.821, z0=19.8, z1=22.6))
    Jf = dict(f00=dict(o=[3.736, 15.285], d=[-0.0297, 0.9996], n=[0.9996, 0.0297], fenster=[Fe]))
    json.dump(Ju, open(os.path.join(a, "uhren_auto.json"), "w"), indent=1); json.dump(Jf, open(os.path.join(a, "fenster_auto.json"), "w"), indent=1)
    return Ju, Jf


def main():
    # A Kriterien
    ja = lambda p: FS.uebernahme_pruefen(p)[0]
    pruef(ja(uhr_prot()) and ja(nische_prot()), f"A gemessen, 10/12 Fotos, SE 1/2,9 mm, Formklasse passt -> ja ({FS.uebernahme_pruefen(uhr_prot())[1]})")
    pruef(not ja(uhr_prot(n=2)), f"A 2 Fotos -> nein ({FS.uebernahme_pruefen(uhr_prot(n=2))[1]})")
    pruef(not ja(uhr_prot(se=RR.SE_MAX_M + 0.0001)) and ja(uhr_prot(se=RR.SE_MAX_M)), f"A SE {RR.SE_MAX_M + 0.0001:.4f} > SE_MAX_M {RR.SE_MAX_M} -> nein, = SE_MAX_M -> ja")
    pruef(not ja(uhr_prot(urteil="kein Mass")), "A Urteil 'kein Mass' -> nein")
    ps = uhr_prot(n=4); ps["kamera_C"] = {f: [0.2 * i, 40.0, 1.6] for i, f in enumerate(FOTOS)}   # Sekunden-Serie: 4 Fotos innerhalb 0,6 m (echt 04.12. Durchfahrt f01)
    g = FS.uebernahme_pruefen(ps)
    pruef(not g[0] and "Standpunkt" in g[1] and FS.standpunkte([[0, 0, 0], [0.5, 0, 0], [3, 0, 0], [6, 0, 0]]) == 3,
          f"A 4 Fotos aus EINEM Standpunkt (Serie < {FS.STANDPUNKT_M} m) -> nein ({g[1][:90]}); ohne Kamerazentren ebenfalls nein")
    pk = uhr_prot(); pk.pop("kamera_C")
    pruef(not ja(pk), "A Protokoll ohne Kamerazentren -> nein (nie still uebernehmen)")
    g = FS.uebernahme_pruefen(uhr_prot(r=2.445, wert=4.89))
    pruef(not g[0] and "fuge" in g[1], f"A Kreis 2,445 naeher an der Ziffernband-Fuge 2,436 als am Umriss 2,5235 -> nein ({g[1][:110]})")
    pf = uhr_prot(); pf["erwartet"][0]["art"] = "senkrecht"
    pruef(not ja(pf), f"A Zielkante senkrecht, Groesse durchmesser -> nein ({FS.uebernahme_pruefen(pf)[1][:80]})")
    pq = uhr_prot(); pq["erwartet"][0]["kantenart"] = "fuge"
    pruef(not ja(pq), "A Zielkante ist Musterkante 'fuge' -> nein")
    # MUSTER (04.12.2026 echt seitenkante: Schlitzfenster f01/3 u1 +0,93 m auf die Schrift): Nische links -2,951, naechste Kante oeffnung links -2,25 (0,70 m)
    # -> nach der Verschiebung +0,022 hoechstens 0,35 m daneben, zur offenen Seite (links) genauso
    pm = nische_prot("links", lage=-2.951 + 0.022 - 0.40)
    g = FS.uebernahme_pruefen(pm)
    pruef(not g[0] and "Muster verlassen" in g[1] and ja(nische_prot("links", lage=-2.951 + 0.022 - 0.30)),
          f"A Messung 0,40 m zur OFFENEN Seite daneben (> halber Abstand 0,35) -> nein ({g[1][:100]}); 0,30 m -> ja")
    # Partnerkante (echt f01/2: Fenster 0,36 breit, Partner -0,97 statt Verschiebung -0,5): oeffnung links -2,25, Nachbarn 0,65/0,70 -> halb 0,325
    pp, pg = nische_prot("links"), nische_prot("links")
    pp["kanten"]["oeffnung:rahmen:links"] = dict(urteil="zugeordnet", lage=-2.25 + 0.022 + 0.40)
    pg["kanten"]["oeffnung:rahmen:links"] = dict(urteil="zugeordnet", lage=-2.25 + 0.022 + 0.20)
    g = FS.uebernahme_pruefen(pp)
    pruef(not g[0] and "Partnerkante" in g[1] and ja(pg), f"A zugeordnete Partnerkante 0,40 m neben dem Muster -> nein ({g[1][:100]}); 0,20 m -> ja")
    # TIEFE (echt Vorbau rechts 04.12.: Rueckwand-Kante w -0,69 statt Vorbau-Front w 1,3 uebernommen)
    pt, pw = nische_prot("links"), nische_prot("links")
    for p, w in ((pt, -0.69), (pw, 1.0)):
        p["erwartet"][0]["w"] = 1.3; p["kanten"]["nische:umriss:links"]["w"] = w
    g = FS.uebernahme_pruefen(pt)
    pruef(not g[0] and "Tiefe" in g[1] and ja(pw), f"A Zielkante 2 m hinter der erwarteten Tiefe -> nein ({g[1][:90]}); 0,3 m -> ja")
    src = open(os.path.join(HIER, "foto_suche.py")).read()
    pruef(not re.search(r"^SE_MAX_M\s*=", src, re.M) and "RR.SE_MAX_M" in src, "A keine eigene SE-Schwelle in foto_suche (rueckrechnung.SE_MAX_M)")
    # B Uebernahme
    d = temp_ordner("test_fs_uebernahme_"); Ju0, Jf0 = masslisten(d)
    zwei = nische_prot("rechts", lage=-0.7912, n=2)
    dv = temp_ordner("test_fs_uebernahme_ohne_mitte_"); masslisten(dv)
    UBv = FS.uebernehmen(dv, [uhr_prot()], zeit="2026-12-04 11:00:00")
    ev = [e for e in UBv["elemente"] if e["element"] == "f00/uhren/0"]
    pruef(ev and not ev[0]["gestalt_quelle"] and "fehlt: u, z" in ev[0]["grund"],
          f"B0 Uhr nur mit d_aussen/ra (ohne Mitte u/z, MASS_ZIEL 04.12.) -> KEINE gestalt_quelle ({ev[0]['grund'] if ev else None})")
    erg = [uhr_prot(), uhr_mitte_prot("u", 0.1405), uhr_mitte_prot("z", 32.2475), nische_prot("links"), copy.deepcopy(zwei)]
    UB = FS.uebernehmen(d, erg, zeit="2026-12-04 12:00:00")
    Ju = json.load(open(os.path.join(d, "audit", "uhren_auto.json"))); Jf = json.load(open(os.path.join(d, "audit", "fenster_auto.json")))
    U = Ju["f00"]["uhren"][0]; Fe = Jf["f00"]["fenster"][0]
    pruef(U["d_aussen"] == 4.9816 and U["vektor"]["ra"] == 2.4908, f"B Uhr d_aussen {U['d_aussen']}, vektor/ra {U['vektor']['ra']} (abgeleitet, EIN Mass)")
    sich = json.load(open(os.path.join(d, "audit", "uhren_auto.json.vor_foto_suche")))
    pruef(sich == Ju0, "B Sicherung uhren_auto.json.vor_foto_suche = Messstand")
    fk = U.get("foto_korrektur") or []
    fk = [k for k in fk if k["pfad"] in ("f00/uhren/0/d_aussen", "f00/uhren/0/vektor/ra")]
    pruef(U["u"] == 0.1405 and U["z"] == 32.2475, f"B Uhr-Mitte u {U['u']} z {U['z']} uebernommen")
    pruef(len(fk) == 2 and fk[0]["quelle"] == "foto_suche" and fk[0]["se_m"] == 0.001 and fk[0]["n_fotos"] == 10 and len(fk[0]["fotos"]) == 10 and fk[0]["zeit"]
          and fk[1].get("abgeleitet_aus") == "f00/uhren/0/d_aussen" and fk[1]["pfad"] == "f00/uhren/0/vektor/ra",
          f"B foto_korrektur am Element: {[(k['pfad'], k.get('abgeleitet_aus')) for k in fk]}")
    ok, gr = GQ.gueltig(U.get("gestalt_quelle"))
    pruef(ok and U["gestalt_quelle"]["werkzeug"] == "foto_suche" and U["gestalt_quelle"]["n_fotos"] == 10, f"B gestalt_quelle Uhr gueltig: {gr}")
    rest = copy.deepcopy(U); [rest.pop(k) for k in ("foto_korrektur", "gestalt_quelle")]; rest["d_aussen"] = 5.047; rest["vektor"]["ra"] = 2.5235; rest["u"] = 0.143; rest["z"] = 32.262
    pruef(rest == Ju0["f00"]["uhren"][0], "B sonst nichts an der Uhr geaendert (nur die Zahl, KET52)")
    pruef(Fe["nische"]["u0"] == -2.9203 and Fe["nische"]["u1"] == -0.821 and "gestalt_quelle" not in Fe, f"B Fenster: nische/u0 uebernommen, u1 (2 Fotos) nicht, keine gestalt_quelle")
    ef = [e for e in UB["elemente"] if e["element"] == "f00/fenster/0"]
    pruef(ef and not ef[0]["gestalt_quelle"] and all(x in ef[0]["grund"] for x in ("u0", "z0", "nische/z1", "nische/u1")), f"B Fenster unvollstaendig: {ef[0]['grund'] if ef else None}")
    pruef(UB["n_elemente"] == 1 and UB["n_werte"] == 5, f"B Bericht: {UB['n_werte']} Werte (d, ra abgeleitet, u, z, nische/u0), {UB['n_elemente']} Element mit gestalt_quelle")
    # C bauweise
    bel = dict(seite="wand", element="Uhr f00 (Durchmesser 4.98 m): Zifferblatt VEKTOR-Baukasten mit Fotomassen", quelle="tools/uhren_wandbild.py")
    pruef(BB.klasse(dict(bel, gestalt_quelle=U["gestalt_quelle"]))[0] == "vektor_fotomass" and BB.klasse(bel)[0] == "katalog", "C bauweise: mit gestalt_quelle vektor_fotomass, ohne katalog")
    # D Schalter
    gk = open(os.path.join(HIER, "gesamtkette.py")).read()
    pruef('if getattr(a, "uebernehmen", False):' in src and 'k.add_argument("--uebernehmen", action="store_true"' in src
          and 'MIT_FOTO_SUCHE_UEBERNAHME") == "1"' in gk and '"bauen_mit_foto_suche"' in gk, "D Schalter: --uebernehmen Standard aus; Kette MIT_FOTO_SUCHE_UEBERNAHME=1 + Neubau")
    # E zweite Uebernahme: Sicherung bleibt Messstand
    FS.uebernehmen(d, [uhr_prot(r=2.4950, wert=4.99)], zeit="2026-12-04 13:00:00")
    pruef(json.load(open(os.path.join(d, "audit", "uhren_auto.json.vor_foto_suche"))) == Ju0, "E zweite Uebernahme: Sicherung bleibt der Messstand")
    U2 = json.load(open(os.path.join(d, "audit", "uhren_auto.json")))["f00"]["uhren"][0]
    pruef(U2["d_aussen"] == 4.99 and U2["vektor"]["ra"] == 2.495 and GQ.gueltig(U2["gestalt_quelle"])[0], f"E zweiter Wert gilt: d {U2['d_aussen']}, ra {U2['vektor']['ra']}")
    # F mass_ziel: Element + Schluessel
    d2 = temp_ordner("test_fs_massziel_"); masslisten(d2)
    mz = BA.mass_ziel(BA.kanten_objekt(os.path.join(d2, "audit")), "audit/uhren_auto.json", "f00/uhren/0/d_aussen")
    pruef(mz and mz.get("schluessel") == "uhr" and mz["element"] == "f00/uhren/0" and mz["groesse"] == "durchmesser", f"F mass_ziel: {mz and {k: mz.get(k) for k in ('element', 'schluessel', 'groesse')}}")
    # G Parameter einer Fassade mit Liste verworfener Erkennungen (echt uhren_auto f01: Heiligenschein) - vorher fiel die ganze Fassade aus
    import bauteil_korrektur as BK
    Jg = copy.deepcopy(Ju0); Jg["f01"] = copy.deepcopy(Ju0["f00"]); Jg["f01"]["verworfen"] = [dict(kasten=[0.7, 2.4, 16.3, 18.0], d_aussen=1.7, grund="kein Zifferblatt")]
    Jg["f02"] = copy.deepcopy(Ju0["f00"]); Jg["f02"]["uhren"][0]["verworfen"] = True
    pg = {p["pfad"] for p in BK.parameter_kandidaten(Jg, "audit/uhren_auto.json")[0]}
    pruef("f01/uhren/0/d_aussen" in pg and "f01/uhren/0/vektor/ra" in pg and not any(p.startswith("f01/verworfen") or p.startswith("f02/uhren/0") for p in pg)
          and not any("gestalt_quelle" in p for p in pg),
          f"G parameter_kandidaten: Uhr f01 trotz Fassaden-Liste 'verworfen' dabei, verworfene Erkennung/verworfenes Element nicht ({sorted(p for p in pg if p.startswith('f01'))[:4]})")
    print(f"test_foto_suche_uebernahme: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
