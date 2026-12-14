#!/usr/bin/env python3
"""test_fleck_stoerung.py - Attrappen aus den Flecken #1/#2/#3/#5/#6/#7 des Laufs stein1212 (14.12.2026, Planschritt S03). Ohne GPU, ohne Fotos der Kette.
Werte der Attrappen = echte Felder aus abweichungen_tiefenprobe.json (farbkante_probe, tiefenprobe, foto_klassen, teil_von), Bilder b001-b008 angesehen.
  A1 MALEREI   #1 (Figuren im Wandbild, Mischfleck: eben 38 / Relief 29 / 533 unklar): malerei, Anteil anteilig (0,2 .. 0,4), Rest bleibt Modellfehler.
               ROT alt: Finder-klasse 'modell', farb_probe 'ja' nein -> Schwere 100 % Modellfehler.
  A2 FAHNE     #2: flecken() liefert stoer_nah (Fleckpixel an der Stoermaske) -> stoer_probe -> fremdobjekt; ohne stoer_probe (alter Stand) 'keine' (ROT alt).
  A3 BAUM      #6 (Teilfleck, erbt farb_probe des Sammelflecks S5: eben 177): ohne stoer_probe KEINE Malerei (geerbte Probe zaehlt nicht), mit stoer_probe fremdobjekt;
               dieselbe Probe an einem nicht geerbten Fleck waere 'malerei' (zeigt, warum geerbt nicht zaehlt).
  A4 VERWACKELT foto_unschaerfe scharf < Grenze < Bewegungs-/Gauss-Unschaerfe (Attrappe aus Zufallsbild); Fleck mit 3 von 4 unscharfen Fotos -> verwackelt.
  A5 MODELLFEHLER #3 (Umgang-Kaesten) und #5 (Laterne-Krempe) ohne Stoerbeleg -> 'keine', Schwere zaehlt voll in schwere_modellfehler.
  T1 TIEFENPROBE #3: systematischer Versatz 0,064 'passt' ALT, jetzt 'abweichung' durch Streuung (29/69 ueber dem Band > Gegenprobe-Maximum);
     #5 (Formfehler Krempe, Versatz 0,051, 5/42) und #8 (Gewoelbe statt Balkendecke, 6/105) bleiben 'passt' = ehrliche Grenze (Recall 1 von 3, Doku).
  T2 BAND rauschband_herleiten traegt ueber_anteil_max (Gegenproben-Maximum); Gegenprobe-Kasten selbst bleibt 'passt'.
  E1 ERHALTUNG alte Summe = schwere_modellfehler + schwere_stoerung; Schwere/Art/Zahl der Befunde unveraendert.
  N1 NULLPAAR  gleiche Liste zweimal / Reihenfolge vertauscht -> gleiche Spalten und Summen.
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_fleck_stoerung.py  (rc 0 gruen, 1 rot)"""
import os, sys, json, copy
os.environ["RCPARK_TIEFENPROBE_GPU"] = "cpu"
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np, cv2
import fleck_stoerung as FS
import tiefenprobe_flecken as TF
import abweichungsfinder as AF

FEHLER = []
def pruef(ok, text):
    print(("  ok     " if ok else "  FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)


def fleck(id_, art, schwere, farb=None, klasse="modell", **kw):
    return dict(id=id_, art=art, schwere=schwere, farbkante_probe=farb, klasse=klasse, klasse_grund=None, foto_klassen={"building": 1.0}, **kw)


# echte Werte (abweichungen_tiefenprobe.json, stein1212)
F1 = lambda: fleck(1, "versetzt", 4.423, dict(punkte=600, beleg="kt", eben=38, relief=29, relief_hinter=8, relief_vor=21, unklar=533, einmalig=0, anteil_eben=0.57, fotos_eben=26))
F2 = lambda: fleck(2, "versetzt", 2.682, dict(punkte=600, beleg="kt", eben=0, relief=1, relief_hinter=1, relief_vor=0, unklar=599, einmalig=13, anteil_eben=0.0, fotos_eben=0))
F3 = lambda: fleck(3, "versetzt", 2.477, dict(punkte=600, beleg="kt", eben=5, relief=13, relief_hinter=2, relief_vor=11, unklar=582, einmalig=11, anteil_eben=0.28, fotos_eben=4))
F5 = lambda: fleck(5, "versetzt", 2.229, dict(punkte=600, beleg="kt", eben=152, relief=49, relief_hinter=19, relief_vor=30, unklar=399, einmalig=1, anteil_eben=0.76, fotos_eben=32), teil_von="S5", teil_nr=2)
F6 = lambda: fleck(6, "versetzt", 2.143, dict(punkte=600, beleg="kt", eben=177, relief=95, relief_hinter=49, relief_vor=46, unklar=328, einmalig=1, anteil_eben=0.65, fotos_eben=103), teil_von="S5", teil_nr=4, probe_geerbt=True)


def foto_flecken(nr, bar_x, stoer_x=None, n=6):
    """flecken() auf einem Attrappenfoto: senkrechter Balken (Fleck) bei bar_x, Stoermaske (Fahne) bei stoer_x. -> Fleckliste"""
    H, W = 120, 160
    maske = np.zeros((H, W), bool); maske[30:90, bar_x:bar_x + 3] = True
    wert = np.full((H, W), 0.4, np.float32); mpp = np.full((H, W), 0.02, np.float32); teil = np.full((H, W), 2.0, np.float32)
    uu, vv = np.meshgrid(np.arange(W), np.arange(H)); P3 = np.stack([uu * 0.02, np.full((H, W), 3.3), vv * 0.02], -1).astype(np.float32)
    sdt = None
    if stoer_x is not None:
        st = np.zeros((H, W), bool); st[40:80, stoer_x:stoer_x + 10] = True; sdt = cv2.distanceTransform((~st).astype(np.uint8), cv2.DIST_L2, 3)
    return AF.flecken(maske, wert, P3, mpp, teil, "fehlt_kante", nr, stoer_dt=sdt)


def scharfes_bild(seed, W=640, H=480):
    r = np.random.default_rng(seed); g = np.full((H, W), 128, np.uint8)
    for _ in range(160):
        x0, y0 = int(r.integers(0, W - 40)), int(r.integers(0, H - 40)); x1, y1 = x0 + int(r.integers(8, 40)), y0 + int(r.integers(8, 40))
        cv2.rectangle(g, (x0, y0), (x1, y1), int(r.integers(20, 235)), int(r.choice([1, 2, -1])))
    return g


def main():
    print("A1 Malerei (#1)")
    b = F1(); S = FS.annotieren([b])
    pruef(b["stoerung"] == "malerei" and 0.2 <= b["stoerung_anteil"] <= 0.4, f"#1 {b['stoerung']} Anteil {b['stoerung_anteil']} ({b['stoerung_beleg'][:80]})")
    pruef(abs(S["schwere_modellfehler"] - 4.423 * (1 - b["stoerung_anteil"])) < 0.01 and S["schwere_modellfehler"] > 0, f"Modellfehler-Rest {S['schwere_modellfehler']} (Mischfleck bleibt zum Rest Modellfehler)")
    alt = F1(); pruef(alt["klasse"] == "modell", "ROT alt: Finder-klasse 'modell' (keine Spalte, Schwere zu 100 % Modellfehler)")

    print("A2 Fahne (#2): stoer_nah im Finder")
    nah = [x for nr in range(6) for x in foto_flecken(f"f{nr}", bar_x=70, stoer_x=76)]
    fern = [x for nr in range(6) for x in foto_flecken(f"g{nr}", bar_x=10, stoer_x=130)]
    ohne = [x for nr in range(2) for x in foto_flecken(f"h{nr}", bar_x=70)]
    pruef(nah and all(x["stoer_nah"] >= 0.9 for x in nah) and all(x["stoer_nah"] <= 0.01 for x in fern), f"flecken(): stoer_nah an der Maske {[x['stoer_nah'] for x in nah][:3]}, fern {[x['stoer_nah'] for x in fern][:3]}")
    pruef(all(x["stoer_nah"] is None for x in ohne), "ROT alt/ohne Maske: stoer_nah None (alter Stand kennt die Spalte nicht)")
    b = F2(); b["stoer_probe"] = FS.stoer_probe(nah)
    pruef(b["stoer_probe"]["anteil"] == 1.0, f"stoer_probe {b['stoer_probe']['nahe']}/{b['stoer_probe']['fotos']}")
    FS.annotieren([b]); pruef(b["stoerung"] == "fremdobjekt" and b["stoerung_anteil"] >= 0.9, f"#2 mit stoer_probe: {b['stoerung']} {b['stoerung_anteil']}")
    b0 = F2(); FS.annotieren([b0]); pruef(b0["stoerung"] == "keine", f"ROT alt (ohne stoer_probe): #2 {b0['stoerung']} - Fahne als Modellfehler")
    b2 = F2(); b2["stoer_probe"] = FS.stoer_probe(fern); FS.annotieren([b2]); pruef(b2["stoerung"] == "keine", "Gegenprobe: Fleck fern der Stoermaske bleibt 'keine'")
    gemischt = nah[:2] + fern[:4]; b3 = F2(); b3["stoer_probe"] = FS.stoer_probe(gemischt); FS.annotieren([b3])
    pruef(b3["stoerung"] == "fremdobjekt" and 0.3 <= b3["stoerung_anteil"] < 0.5, f"Stoerer nur in 2 von 6 Ansichten: {b3['stoerung']} Anteil {b3['stoerung_anteil']}")

    print("A3 Baum (#6, Teilfleck mit geerbter Probe)")
    b = F6(); FS.annotieren([b]); pruef(b["stoerung"] == "keine" and "geerbt" in b["stoerung_beleg"], f"#6 ohne stoer_probe: {b['stoerung']} ('{b['stoerung_beleg'][:70]}')")
    b = F6(); b["stoer_probe"] = FS.stoer_probe(nah[:4] + fern[:2]); FS.annotieren([b])
    pruef(b["stoerung"] == "fremdobjekt" and b["stoerung_anteil"] >= 0.5, f"#6 mit stoer_probe: {b['stoerung']} {b['stoerung_anteil']} (geerbte eben-177-Probe wird nicht als Malerei gezaehlt)")
    b = F6(); b.pop("probe_geerbt"); b.pop("teil_von"); FS.annotieren([b]); pruef(b["stoerung"] == "malerei", f"Gegenprobe: dieselbe Probe an nicht geerbtem Fleck waere {b['stoerung']} (Fehlurteil, darum geerbt = kein Beleg)")

    print("A4 verwackelt")
    sch = [FS.foto_unschaerfe(scharfes_bild(s)) for s in range(12)]
    gr, med, streu = FS.unscharf_grenze(sch)
    k = np.zeros((15, 15), np.float32); k[7, :] = 1 / 15
    bew = FS.foto_unschaerfe(cv2.filter2D(scharfes_bild(3), -1, k)); gau = FS.foto_unschaerfe(cv2.GaussianBlur(scharfes_bild(4), (0, 0), 3))
    pruef(max(sch) < gr and bew > gr and gau > gr, f"scharf max {max(sch):.2f} < Grenze {gr:.2f} < Bewegung {bew:.2f} / Gauss {gau:.2f}")
    werte = {f"n{i}": sch[i] for i in range(8)}; werte.update({"w0": bew, "w1": gau, "w2": bew, "w3": gau})
    gr2 = gr   # Grenze aus den scharfen Fotos des Objekts (verwackelte sind die Minderheit; sonst hebt ihre Streuung die Grenze)
    b = F2(); b["unscharf_probe"] = FS.unscharf_probe(["w0", "w1", "w2", "n0"], werte, gr2); FS.annotieren([b])
    pruef(b["stoerung"] == "verwackelt" and b["stoerung_anteil"] == 0.75, f"3 von 4 Fleckfotos unscharf: {b['stoerung']} {b['stoerung_anteil']}")
    b = F2(); b["unscharf_probe"] = FS.unscharf_probe(["w0", "n1", "n2", "n3"], werte, gr2); FS.annotieren([b])
    pruef(b["stoerung"] == "keine", f"1 von 4 unscharf (wie #2 zweites Foto): {b['stoerung']} - ein verwackeltes Foto allein ist kein Fleckgrund")
    pruef(FS.unscharf_grenze([0.5, 0.6]) == (None, None, None), "< 5 Fotos: keine Grenze (kein stilles Urteil)")

    print("A5 Modellfehler #3/#5 zaehlen voll")
    L = [F3(), F5()]; L[1].pop("teil_von"); L[1]["farbkante_probe"] = dict(L[1]["farbkante_probe"], eben=0, anteil_eben=0.0, fotos_eben=0, relief=40, unklar=560)
    S = FS.annotieren(L); pruef(all(b["stoerung"] == "keine" for b in L) and abs(S["schwere_modellfehler"] - (2.477 + 2.229)) < 1e-6, f"#3/#5 keine Stoerung, Modellfehler {S['schwere_modellfehler']}")

    print("T1 Tiefenprobe-Recall")
    band = json.load(open(os.path.join(HIER, "tiefenprobe_rauschen.json")))["band"]
    pruef(band.get("ueber_anteil_max") is not None, f"Band traegt ueber_anteil_max {band.get('ueber_anteil_max')}")
    def abschn(n, n_ueber, tiefe_m=0.05, quer_m=0.04):
        """n belegte Abschnitte: n_ueber mit |Versatz| 0,5 (Vorzeichen wechselnd), Rest klein; Median tiefe/quer = vorgegeben (aus dem echten Fleck)."""
        out = []
        for i in range(n):
            gross = i < n_ueber; sg = 1.0 if i % 2 == 0 else -1.0; q = (0.5 * sg) if gross else quer_m
            out.append(dict(urteil="passt", betrag_m=abs(q), versatz_tiefe_m=tiefe_m if not gross else 0.0, versatz_quer_m=q, tiefe_bestimmt=True))
        return out
    u3 = TF.fleck_urteil(abschn(69, 29), band); u5 = TF.fleck_urteil(abschn(42, 5, -0.05, 0.01), band); u8 = TF.fleck_urteil(abschn(105, 6, 0.02, 0.02), band)
    alt_band = {k: v for k, v in band.items() if k != "ueber_anteil_max"}
    pruef(TF.fleck_urteil(abschn(69, 29), alt_band)["urteil"] == "passt", "ROT alt (Band ohne Streuung): #3 'passt' - der gerichtete Versatz mittelt sich weg")
    pruef(u3["urteil"] == "abweichung" and u3["streuung"], f"#3 neu: {u3['urteil']} ({u3['grund'][:90]})")
    pruef(u5["urteil"] == "passt" and u8["urteil"] == "passt", "#5 (Krempe-Form) und #8 (fehlende Balkendecke) bleiben 'passt': die Probe misst den Versatz VORHANDENER Modellkanten - Recall 1 von 3 (Doku, S04)")
    ks = [dict(name=f"k{i}", abschnitte=abschn(20, i)) for i in range(4)]
    b_, _ = TF.rauschband_herleiten(ks)
    pruef(b_ and b_["ueber_anteil_max"] is not None and 0 <= b_["ueber_anteil_max"] <= 1, f"T2 Herleitung ueber_anteil_max {b_ and b_['ueber_anteil_max']}")
    gp = [TF.fleck_urteil(k["abschnitte"], b_) for k in ks]; pruef(not any(g["streuung"] for g in gp), "T2 kein Gegenprobe-Kasten schlaegt an der Streuung an (Maximum aus ihnen selbst)")

    print("E1 Erhaltung + N1 Nullpaar")
    L = [F1(), F2(), F3(), F5(), F6()]; L[1]["stoer_probe"] = FS.stoer_probe(nah); L[4]["stoer_probe"] = FS.stoer_probe(nah[:3]); vor = [(b["id"], b["art"], b["schwere"]) for b in L]
    S = FS.annotieren(L)
    pruef([(b["id"], b["art"], b["schwere"]) for b in L] == vor, "Schwere/Art/Zahl der Befunde unveraendert")
    pruef(abs(S["schwere_summe"] - (S["schwere_modellfehler"] + S["schwere_stoerung"])) < 0.002 and abs(S["schwere_summe"] - sum(v[2] for v in vor)) < 1e-6, f"alte Summe {S['schwere_summe']} = Modellfehler {S['schwere_modellfehler']} + Stoerung {S['schwere_stoerung']}")
    L2 = copy.deepcopy(L[::-1]); S2 = FS.annotieren(L2); L3 = copy.deepcopy(L); S3 = FS.annotieren(L3)
    pruef(S2 == S and S3 == S and json.dumps(L3, sort_keys=True) == json.dumps(L, sort_keys=True), "Nullpaar: gleiche Liste zweimal / Reihenfolge vertauscht -> gleiche Spalten und Summen")
    print("FERTIG:", "alle Pruefungen bestanden" if not FEHLER else f"{len(FEHLER)} FEHLER")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
