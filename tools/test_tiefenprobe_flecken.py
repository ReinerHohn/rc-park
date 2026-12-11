#!/usr/bin/env python3
"""test_tiefenprobe_flecken.py - Synthetik fuer tools/tiefenprobe_flecken.py + Rauschband in kanten_tiefenprobe_nah.auswerten (11.12.2026, P-J, MM79). Ohne GPU.
  R1 RAUSCHBAND  Abschnitts-Urteil: Spitze quer +0,15 m -> ohne Band 'abweichung' (altes Verhalten, Grundrauschen schlaegt an), mit Band 0,2 'passt';
                 Spitze +0,35 bleibt mit Band 'abweichung'.
  R2 HERLEITUNG  rauschband_herleiten: abschnitt_m = Quantil QUANTIL_ABSCHNITT aller belegten Abschnitte, kasten_versatz_m = groesster systematischer Versatz;
                 Kaesten mit < MIN_ABSCHNITTE belegten Abschnitten zaehlen nicht zum Kasten-Band; 'kein Kantenbeleg' zaehlt nie.
  U1 URTEIL      fleck_urteil: kleiner Versatz 0,08 und grosses Rauschen OHNE Richtung (|Versatz| 0,3-0,45, Vorzeichen wechselnd) 'passt', Torbogen-Fall (gerichtet 0,34) 'abweichung', < 3 belegt / kein Band / keine Nahkameras 'unbestimmt'.
  U2 NULLPAAR    fleck_urteil reihenfolgeunabhaengig (Abschnitte vertauscht) und gleich bei gleicher Eingabe (zweimal).
  K1 KASTEN      fleck_kasten: Rand ABSCHNITT_M, flacher Fleck-Kasten (Dicke 0) bekommt Dicke 2 x Rand.
  K2 GEGENPROBE  gegenprobe_kaesten: kein Kasten schneidet einen Fleck oder einen Ausschluss-Kasten; Normale zeigt nach aussen (nicht Laibung).
  S1 SPALTE      nachprobe schreibt die Liste mit 'tiefenprobe' NUR an Kantenarten, alle alten Felder/finder_version gleich, Quelldatei unveraendert.
  S2 KOPF        stl_sha1/liste_sha1 = Inhalt der Eingaben (Frische per Inhalt), Zaehlung kantenflecken/gemessen/nicht_messbar + Gruende, laute Zeile, eingabe_zaehlung.
  S3 NULLPAAR    zweimal gleiche Eingabe, anderer Startort (cwd) -> Liste + nachprobe.json bitgleich (ohne Datum).
  O1 ORDNEN      arbeitsliste_ordnen: tiefenprobe abweichung vor Schwere, Eingabe unveraendert.
Rot mit altem Stand: Werkzeug/Spalte gab es nicht; auswerten kannte kein Band (R1 'abweichung' bei 0,15 m Grundrauschen).
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_tiefenprobe_flecken.py  (rc 0 gruen, 1 rot)"""
import os, sys, json, copy, random, tempfile, hashlib
os.environ["RCPARK_TIEFENPROBE_GPU"] = "cpu"
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np, trimesh
import kanten_tiefenprobe_nah as KT, tiefenprobe_flecken as TF

FEHLER = []
def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)


def mess_attrappe(quer_m, K=8):
    """Ein Abschnitt (waagrechte Kante y, Wand -x), Karten je Kamera mit Spitze bei (tiefe 0, quer quer_m), Blick aus verschiedenen Richtungen."""
    a = np.arange(-0.3, 0.3 + 1e-9, 0.02); b = np.arange(-0.7, 0.7 + 1e-9, 0.02)
    A, B = np.meshgrid(a, b, indexing="ij"); rng = np.random.default_rng(1)
    S = np.zeros((1, K, len(a), len(b)))
    for k in range(K): S[0, k] = np.exp(-(A ** 2 + (B - quer_m) ** 2) / (2 * 0.03 ** 2)) + 0.02 * rng.random(A.shape)
    n = 10; pr = dict(P=np.zeros((n, 3)), T=np.tile([0, 1.0, 0], (n, 1)), gt=np.tile([1.0, 0, 0], (n, 1)), gq=np.tile([0, 0, 1.0], (n, 1)),
                      w=np.zeros(n), zug=np.zeros(n, int), abschnitt=np.zeros(n, int), n=n)
    blick = np.array([[[-1.0, 0, np.tan(np.radians(w))] for w in np.linspace(-30, 30, K)]])
    return pr, dict(karten=S, zahl=np.full((1, K), n), a=a, b=b, namen=[f"k{i}" for i in range(K)], sicht={}, blick=blick)


def abschn(betraege, urteil="passt", vorzeichen=None):
    """Abschnitte mit |Versatz| = betraege, ganz quer; vorzeichen None = alle +, 'wechsel' = abwechselnd +/- (Rauschen ohne Richtung)."""
    sg = [1.0] * len(betraege) if vorzeichen is None else [(-1.0) ** i for i in range(len(betraege))]
    return [dict(urteil=urteil, betrag_m=float(x), versatz_tiefe_m=0.0, versatz_quer_m=float(x) * g, tiefe_bestimmt=True) for x, g in zip(betraege, sg)]


def main():
    print("R1 Rauschband im Abschnitts-Urteil")
    pr, me = mess_attrappe(0.15)
    u0 = KT.auswerten(pr, me)[0]; u1 = KT.auswerten(pr, me, schwelle_m=0.2)[0]
    pruef(u0["urteil"] == "abweichung" and abs(u0["versatz_quer_m"] - 0.15) < 0.03, f"ohne Band: {u0['urteil']} quer {u0.get('versatz_quer_m')} (altes Verhalten)")
    pruef(u1["urteil"] == "passt", f"mit Band 0,2: {u1['urteil']} (soll passt)")
    pr, me = mess_attrappe(0.35); u2 = KT.auswerten(pr, me, schwelle_m=0.2)[0]
    pruef(u2["urteil"] == "abweichung", f"Spitze 0,35 mit Band 0,2: {u2['urteil']} (soll abweichung)")

    print("R2 Herleitung des Bandes")
    ks = [dict(name="a", abschnitte=abschn([0.02, 0.04, 0.06, 0.08, 0.10])), dict(name="b", abschnitte=abschn([0.05, 0.09, 0.12, 0.3])),
          dict(name="c", abschnitte=abschn([0.9, 0.9])), dict(name="d", abschnitte=abschn([5.0] * 4, "kein Kantenbeleg"))]
    band, je = TF.rauschband_herleiten(ks)
    alle = [0.02, 0.04, 0.06, 0.08, 0.10, 0.05, 0.09, 0.12, 0.3, 0.9, 0.9]
    pruef(band is not None and abs(band["abschnitt_m"] - round(float(np.quantile(alle, TF.QUANTIL_ABSCHNITT)), 3)) < 1e-9, f"abschnitt_m {band and band['abschnitt_m']}")
    pruef(band["kasten_versatz_m"] == round(float(np.median([0.05, 0.09, 0.12, 0.3])), 3) and band["n_kaesten"] == 2,
          f"kasten_versatz_m {band['kasten_versatz_m']} aus {band['n_kaesten']} Kaesten (c mit 2 Abschnitten und d ohne Beleg zaehlen nicht)")
    b2, _ = TF.rauschband_herleiten([dict(name="r", abschnitte=abschn([0.3, 0.4, 0.3, 0.4, 0.3, 0.4], vorzeichen="wechsel"))])
    pruef(b2["kasten_versatz_m"] <= 0.05 and b2["kasten_median_betrag_max_m"] >= 0.3, f"Rauschen ohne Richtung: systematisch {b2['kasten_versatz_m']}, Median |Versatz| {b2['kasten_median_betrag_max_m']}")

    print("U1/U2 Urteil je Fleck")
    bd = dict(abschnitt_m=0.25, kasten_versatz_m=0.12)
    rausch = abschn([0.04, 0.06, 0.08, 0.09, 0.3, 0.05, 0.11]); bogen = abschn([0.30, 0.33, 0.34, 0.40, 0.48, 0.05])
    r = TF.fleck_urteil(rausch, bd); g = TF.fleck_urteil(bogen, bd)
    pruef(r["urteil"] == "passt" and r["versatz_m"] == 0.08, f"kleiner gerichteter Versatz: {r['urteil']} {r['versatz_m']}")
    rw = TF.fleck_urteil(abschn([0.30, 0.35, 0.40, 0.30, 0.45, 0.33], vorzeichen="wechsel"), bd)
    pruef(rw["urteil"] == "passt" and rw["median_betrag_m"] >= 0.3, f"grosses Rauschen ohne Richtung (Median |Versatz| {rw['median_betrag_m']}): {rw['urteil']} systematisch {rw['versatz_m']}")
    pruef(g["urteil"] == "abweichung" and abs(g["versatz_m"] - 0.335) < 1e-9, f"Torbogen-Fall: {g['urteil']} {g['versatz_m']}")
    pruef(TF.fleck_urteil(abschn([0.5, 0.5]), bd)["urteil"] == "unbestimmt", "2 belegte Abschnitte -> unbestimmt")
    pruef(TF.fleck_urteil(bogen, None)["urteil"] == "unbestimmt", "kein Band -> unbestimmt")
    pruef(TF.fleck_urteil([], bd, "zu wenig Nahkameras")["grund"] == "zu wenig Nahkameras", "keine Nahkameras -> unbestimmt mit Grund")
    gm = copy.deepcopy(bogen) + abschn([9.0], "kein Kantenbeleg"); random.Random(4).shuffle(gm)
    pruef(TF.fleck_urteil(gm, bd) == TF.fleck_urteil(bogen + abschn([9.0], "kein Kantenbeleg"), bd), "Reihenfolge der Abschnitte aendert das Urteil nicht")
    pruef(TF.fleck_urteil(bogen, bd) == TF.fleck_urteil(copy.deepcopy(bogen), bd), "gleiche Eingabe zweimal -> gleiches Urteil")

    print("K1/K2 Kaesten")
    k = TF.fleck_kasten(dict(kasten=[[-7.89, 16.94, 4.57], [-7.89, 17.34, 5.27]])); r_ = KT.ABSCHNITT_M
    pruef(abs((k[1] - k[0]) - 2 * r_) < 1e-9 and abs(k[2] - (16.94 - r_)) < 1e-9, f"Fleck-Kasten mit Rand: {np.round(k, 2).tolist()}")
    # Turm 6 x 6 x 6 m mit Durchfahrt (Laibung +-y), Flecken an der Westwand
    turm = trimesh.creation.box(extents=[6, 6, 6]); turm.apply_translation([0, 0, 3])
    loch = trimesh.creation.box(extents=[8, 2, 3]); loch.apply_translation([0, 0, 1.5]); m = turm.difference(loch)
    bef = [dict(art="zuviel_kante", kasten=[[-3.0, -1.0, 1.0], [-3.0, 1.0, 3.0]]), dict(art="fehlt_kante", kasten=[[2.0, 3.0, 4.0], [2.5, 3.0, 5.0]])]
    aus = [[2.5, 3.5, -1.5, 1.5, 0.0, 4.0]]
    kk = TF.gegenprobe_kaesten(m, bef, 10 ** 6, ausschluss=aus)
    alle_f = [TF.fleck_kasten(b) for b in bef] + aus
    pruef(len(kk) > 0 and not any(TF._schneidet(k_, f) for _, k_, _ in kk for f in alle_f), f"{len(kk)} Gegenprobe-Kaesten, keiner schneidet Fleck/Ausschluss")
    aussen = True
    for _, k_, N in kk:
        c = np.array([(k_[0] + k_[1]) / 2, (k_[2] + k_[3]) / 2]); aussen &= float(np.dot(N[:2], c)) > 0
    pruef(aussen, "Normalen zeigen nach aussen (weg von der Turmmitte)")

    print("S1 Spalte additiv")
    with tempfile.TemporaryDirectory() as d:
        stl = os.path.join(d, "m.stl"); m2 = m.copy(); m2.apply_scale(1000.0 / 87); m2.export(stl)
        obj = os.path.join(d, "objekt.json"); json.dump(dict(stl_massstab=87), open(obj, "w"))
        L = dict(finder_version="abc123", stl_sha1="x", befunde=[dict(art="zuviel_kante", kasten=bef[0]["kasten"], fotos=[], schwere=0.2, mitte=[-3, 0, 2]),
                                                                   dict(art="fehlt_kante", kasten=bef[1]["kasten"], fotos=[], schwere=0.5)])
        lp = os.path.join(d, "abweichungen_liste.json"); json.dump(L, open(lp, "w")); md5 = hashlib.md5(open(lp, "rb").read()).hexdigest()
        json.dump(dict(band=bd), open(os.path.join(d, "r.json"), "w"))
        import fotowahl as FW
        alt_kp, alt_kd = TF.kasten_proben, FW.kameras_kdateien
        TF.kasten_proben = lambda *a_, **k_: dict(status="ok", abschnitte=bogen, kameras=["k"] * 5)
        FW.kameras_kdateien = lambda *a_, **k_: ({}, None, None)
        try:
            rc = TF.main(["nachprobe", obj, "--liste", lp, "--stl", stl, "--aus", os.path.join(d, "aus"), "--rauschen", os.path.join(d, "r.json")])
        finally:
            TF.kasten_proben, FW.kameras_kdateien = alt_kp, alt_kd
        N_ = json.load(open(os.path.join(d, "aus", "abweichungen_liste_tiefenprobe.json")))
        pruef(rc == 0 and N_["befunde"][0]["tiefenprobe"]["urteil"] == "abweichung" and "tiefenprobe" not in N_["befunde"][1], "Spalte nur an Kantenart, Urteil abweichung")
        pruef(N_["finder_version"] == "abc123" and all({k_: v for k_, v in nb.items() if k_ != "tiefenprobe"} == ob for nb, ob in zip(N_["befunde"], L["befunde"])),
              "alte Felder und finder_version unveraendert")
        pruef(hashlib.md5(open(lp, "rb").read()).hexdigest() == md5, "Quellliste unveraendert (kein Schreiben in fremden Laufordner)")

        print("S2 Kopf: Frische per Inhalt + Zaehlung + laut 'nicht_messbar' (Klassen-Absicherung 4)")
        sha = lambda p_: hashlib.sha1(open(p_, "rb").read()).hexdigest()
        kp = N_.get("tiefenprobe_nachprobe") or {}
        pruef(kp.get("stl_sha1") == sha(stl) and kp.get("liste_sha1") == sha(lp), f"Kopf stl_sha1/liste_sha1 = Inhalt der Eingaben ({str(kp.get('stl_sha1'))[:8]}, {str(kp.get('liste_sha1'))[:8]})")
        L3 = copy.deepcopy(L); L3["befunde"] += [dict(art="umriss_innen", kasten=bef[0]["kasten"], fotos=[], schwere=0.1, mitte=[-3, 0, 2.5]),
                                                 dict(art="versetzt", fotos=[], schwere=0.05, mitte=[-3, 0, 1])]         # 3: keine Nahkameras, 4: kein Kasten
        lp3 = os.path.join(d, "liste3.json"); json.dump(L3, open(lp3, "w"))
        ez = os.path.join(d, "ez.json"); os.environ["RCPARK_EINGABE_ZAEHLUNG"] = ez
        zust = iter([True, False])
        TF.kasten_proben = lambda *a_, **k_: dict(status="ok", abschnitte=bogen, kameras=["k"] * 5) if next(zust, False) else dict(status="zu wenig Nahkameras", abschnitte=[], kameras=["k"])
        FW.kameras_kdateien = lambda *a_, **k_: ({}, None, None)
        import io, contextlib
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                rc3 = TF.main(["nachprobe", obj, "--liste", lp3, "--stl", stl, "--aus", os.path.join(d, "aus3"), "--rauschen", os.path.join(d, "r.json"), "--bilder", "0"])
        finally:
            TF.kasten_proben, FW.kameras_kdateien = alt_kp, alt_kd; os.environ.pop("RCPARK_EINGABE_ZAEHLUNG", None)
        z3 = (json.load(open(os.path.join(d, "aus3", "abweichungen_liste_tiefenprobe.json")))["tiefenprobe_nachprobe"]).get("zaehlung") or {}
        pruef(rc3 == 0 and z3.get("kantenflecken") == 3 and z3.get("gemessen") == 1 and z3.get("nicht_messbar") == 2
              and z3.get("nicht_messbar_gruende") == {"kein Fleck-Kasten": 1, "zu wenig Nahkameras": 1}, f"Zaehlung 3 Kantenflecken, 1 gemessen, 2 nicht messbar mit Grund ({z3})")
        pruef("TIEFENPROBE_FLECK NICHT_MESSBAR 2 von 3" in out.getvalue(), "laute Zeile 'TIEFENPROBE_FLECK NICHT_MESSBAR 2 von 3'")
        e3 = ((json.load(open(ez)) if os.path.exists(ez) else {}).get("stellen") or {}).get("tiefenprobe_flecken.nachprobe") or {}
        pruef(e3.get("erwartet") == 3 and e3.get("gefunden") == 1, f"eingabe_zaehlung.json Stelle tiefenprobe_flecken.nachprobe 3 -> 1 ({e3.get('erwartet')} -> {e3.get('gefunden')})")

        print("S3 Nullpaar: zweimal gleiche Eingabe aus verschiedenem Startort -> Ausgaben bitgleich (ohne Datum)")
        TF.kasten_proben = lambda *a_, **k_: dict(status="ok", abschnitte=copy.deepcopy(bogen), kameras=["k"] * 5)
        FW.kameras_kdateien = lambda *a_, **k_: ({}, None, None)
        cwd0 = os.getcwd(); erg = []
        try:
            for j, start in enumerate((d, HIER)):
                os.chdir(start)
                with contextlib.redirect_stdout(io.StringIO()):
                    TF.main(["nachprobe", obj, "--liste", lp, "--stl", stl, "--aus", os.path.join(d, f"np{j}"), "--rauschen", os.path.join(d, "r.json"), "--bilder", "0"])
                J_ = json.load(open(os.path.join(d, f"np{j}", "abweichungen_liste_tiefenprobe.json"))); J_["tiefenprobe_nachprobe"].pop("datum", None)
                erg.append((json.dumps(J_, sort_keys=True), open(os.path.join(d, f"np{j}", "nachprobe.json"), "rb").read()))
        finally:
            os.chdir(cwd0); TF.kasten_proben, FW.kameras_kdateien = alt_kp, alt_kd
        pruef(erg[0] == erg[1], "Liste + nachprobe.json bitgleich bei zweitem Lauf aus anderem Startort")

    print("O1 Arbeitsliste: tiefenprobe 'abweichung' vor Schwere, Schwere unveraendert")
    F_ = [dict(id=1, schwere=0.9), dict(id=2, schwere=0.1, tiefenprobe=dict(urteil="abweichung")), dict(id=3, schwere=0.5, tiefenprobe=dict(urteil="passt"))]
    vorher = copy.deepcopy(F_); o = TF.arbeitsliste_ordnen(F_)
    pruef([b["id"] for b in o] == [2, 1, 3] and F_ == vorher, f"Reihenfolge {[b['id'] for b in o]} (soll 2,1,3), Eingabe unveraendert")
    print(f"ERGEBNIS test_tiefenprobe_flecken: {'GRUEN' if not FEHLER else 'ROT ' + str(len(FEHLER))}")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
