#!/usr/bin/env python3
"""Fester Test (< 2 s, ohne GPU): KEIN VERGLEICHS-TOR WERTET EINEN NICHT-ENDLICHEN MESSWERT STILL ALS 'gleich'/gruen (04.12.2026, Klasse NaN).
Befund (M4-Stufigkeit-Agent, Zweig worktree-agent-a065c932d96906bee): NaN ist bei jedem Vergleich (<, >) False -> 'gleich'/'gruen'/'weniger';
ein Rueckschritt kann so verschwinden. Regel 'ungemessen = ROT': None/NaN/inf ergibt die Zeile '<zone> NICHT GEMESSEN (<feld> NaN)' und zaehlt rot.
Gemeinsame Pruefung: tools/messwert.py (endlich, art, zeile).
  1 rueckprojektion.gepaart: NaN/inf in alt (F1-Zahl), neu (teil_fotoform praez/recall), Feinmessung, Nullrauschen -> 'NICHT GEMESSEN' + fehlwert;
    Gegenprobe: echter Rueckschritt bleibt 'schlechter', echter Gleichstand bleibt 'gleich', None-Foto (sagt nichts) bleibt still ausgelassen.
  2 rueckprojektion.wahl: Variante mit NaN-Zone wird nie gewaehlt.
  3 bestand_tor.urteil: NaN-Zone -> urteil NICHT GEMESSEN + Zeile in 'rueckschritt' (rc 5, merge_sperre); Gegenprobe im gleichen Bereich mit NaN
    macht aus dem Rueckschritt KEIN 'MESSARTEFAKT' (vorher: NaN -> 'gleich' -> Rot geloescht).
  4 endmodell_tor.urteilen: Bestand-F1 NaN -> Zeile in 'verschlechtert' (merge_sperre) + Befund 'nicht gemessen'.
  5 tauschtest.gegenprobe: Hauptwert NaN/inf -> NICHT GEMESSEN; Gegenprobe NaN (prueft Hauptmessung) -> nicht gruen; gleich bleibt gruen.
  6 bestand_tor.bestand_diff: Zaehl-, Hinter-, Masswert NaN (neu oder Bestwert) -> NICHT GEMESSEN + rote Zeile; echte Werte unveraendert.
  7 Quelltext: die Tore rufen messwert.endlich (eine Pruefung, keine Kopie je Tor).
  8 massstab_schild_tor.pruefen (Fund des Generalisierungs-Scans): keine Laserhoehen / NaN-Differenz -> d_k NaN -> frueher 'traegt k', jetzt ROT.
Rot vor dem Fix: messwert.py fehlte; gepaart/gegenprobe/bestand_diff werteten NaN als 'gleich'/'gruen'/'weniger'.
Python: /media/oem/scan/venv-seg/bin/python -I tools/test_tore_nan.py (rc 0 = alle ok, 1 = Fehler)"""
import os, sys, math, copy, contextlib, io
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import rueckprojektion as RP, bestand_tor as BT, tauschtest as TT, endmodell_tor as ET

F = []
NAN, INF = float("nan"), float("inf")


def pruef(bed, text):
    print(("    ok " if bed else "    FEHLER ") + text)
    if not bed: F.append(text)


def blick(grad): return [round(math.cos(math.radians(grad)), 3), round(math.sin(math.radians(grad)), 3), 0.2]


def je(praez, recall, n=8):
    out = {}
    for i in range(n):
        d = 0.01 * (i % 3 - 1)
        out[f"f{i}"] = dict(praez=round(praez + d, 4), recall=round(recall + d, 4), blick=blick(60 * i), sicht_px=1000 + 10 * i, mk_px=500, mkf_px=800,
                            praez_f=round(praez + d, 4), recall_f=round(recall + d, 4), groesse=dict(px_je_m=100.0, schaerfe=50.0, d_m=None, n=0))
    return out


def f1z(n=8, basis=0.7, d=0.0): return {f"f{i}": round(basis + 0.01 * (i % 3) + d, 4) for i in range(n)}


def ng(g): return g.get("urteil") == "NICHT GEMESSEN"


def main():
    # 1 gepaart
    A = f1z(); Ag = f1z(d=-0.1)
    for nm, alt, neu, kw in (("alt F1 NaN in einem Foto", dict(A, f3=NAN), A, {}),
                             ("neu F1 inf", A, dict(A, f5=INF), {}),
                             ("neu F1 -inf", A, dict(A, f0=-INF), {}),
                             ("neu praez NaN (teil_fotoform)", je(0.8, 0.7), {**je(0.8, 0.7), "f2": dict(je(0.8, 0.7)["f2"], praez=NAN)}, {}),
                             ("neu recall NaN, Rueckschritt dahinter", je(0.8, 0.7), {**je(0.8, 0.4), "f1": dict(je(0.8, 0.4)["f1"], recall=NAN)}, {}),
                             ("fein praez_f NaN", je(0.8, 0.7), {**je(0.8, 0.7), "f4": dict(je(0.8, 0.7)["f4"], praez_f=NAN)}, dict(fein=True)),
                             ("Nullrauschen NaN bei Rueckschritt", A, Ag, dict(nullrauschen=NAN)),
                             ("nur 2 gemeinsame Fotos, eines NaN", dict(f0=0.7, f1=NAN), dict(f0=0.7, f1=0.7), {})):
        g = RP.gepaart(alt, neu, **kw)
        pruef(ng(g) and ("NaN" in str(g.get("fehlwert")) or "inf" in str(g.get("fehlwert"))), f"1. gepaart {nm} -> NICHT GEMESSEN ({g.get('urteil')}, {g.get('fehlwert')})")
    g = RP.gepaart(A, Ag); pruef(g["urteil"] == "schlechter", f"1g. Gegenprobe: echter Rueckschritt F1 -0,1 bleibt schlechter ({g['urteil']})")
    g = RP.gepaart(A, dict(A)); pruef(g["urteil"] == "gleich", f"1g. Gegenprobe: echter Gleichstand bleibt gleich ({g['urteil']})")
    J0 = je(0.8, 0.7); J1 = copy.deepcopy(J0); J1["f2"]["mk_px"] = 0          # Foto ohne Modellkante = sagt nichts (rueckprojektion._ist_foto) -> still aus
    g = RP.gepaart(J0, J1); pruef(g["urteil"] == "gleich" and "f2" not in g["fotos"], f"1g. None-Foto (mk_px 0) bleibt ausgelassen, kein NICHT GEMESSEN ({g['urteil']}, n {g.get('n')})")
    # 2 wahl
    S = dict(a=je(0.7, 0.6), b=je(0.7, 0.6))
    V = dict(a=je(0.9, 0.8), b={**je(0.7, 0.6), "f0": dict(je(0.7, 0.6)["f0"], praez=NAN)})
    W = RP.wahl(dict(std=S, v1=V), "std"); pruef(W["gewaehlt"] == "std", f"2. wahl: besser in a, NaN in b -> Standard bleibt ({W['gewaehlt']}: {W['grund']})")
    W = RP.wahl(dict(std=S, v1=dict(a=je(0.9, 0.8), b=je(0.7, 0.6))), "std"); pruef(W["gewaehlt"] == "v1", f"2g. Gegenprobe ohne NaN -> gewaehlt ({W['gewaehlt']})")
    # 3 bestand_tor.urteil
    B = dict(zonen=dict(z_nan=dict(f1=dict(A, f2=NAN)), z_gleich=dict(f1=A), z_rueck=dict(f1=A), z_neu_nan=dict(f1=A)))
    U = BT.urteil(B, dict(z_nan=A, z_gleich=dict(A), z_rueck=Ag, z_neu_nan=dict(A, f6=NAN)))
    Z = U["zonen"]
    pruef(Z["z_nan"]["urteil"] == "NICHT GEMESSEN" and "z_nan NICHT GEMESSEN (f1 NaN)" in U["rueckschritt"],
          f"3a. bestand_tor.urteil Bestand-F1 NaN -> NICHT GEMESSEN + rote Zeile ({Z['z_nan']['urteil']}, {U['rueckschritt']})")
    pruef(Z["z_neu_nan"]["urteil"] == "NICHT GEMESSEN" and "z_neu_nan NICHT GEMESSEN (f1 NaN)" in U["rueckschritt"] and not U["alle_mindestens"],
          f"3b. neu-F1 NaN -> NICHT GEMESSEN, nie fortschreiben ({Z['z_neu_nan']['urteil']}, alle_mindestens {U['alle_mindestens']})")
    pruef(Z["z_gleich"]["urteil"] == "gleich" and Z["z_rueck"]["urteil"] == "RUECKSCHRITT", f"3c. Gegenprobe: gleich bleibt gleich, Rueckschritt bleibt ({Z['z_gleich']['urteil']}, {Z['z_rueck']['urteil']})")
    U2 = BT.urteil(dict(zonen=dict(z=dict(f1=A))), dict(z=Ag))
    with contextlib.redirect_stdout(io.StringIO()):
        BT.gegenprobe_gleicher_bereich(U2, lambda z, s: dict(A, f1=NAN) if s == "alt" else Ag)
    pruef(U2["zonen"]["z"]["urteil"] == "RUECKSCHRITT" and U2["rueckschritt"], f"3d. Gegenprobe im gleichen Bereich mit NaN: kein MESSARTEFAKT, bleibt rot ({U2['zonen']['z']['urteil']})")
    # 4 endmodell_tor.urteilen
    neu_m = dict(teile=dict(gut=je(0.8, 0.6)))
    best = dict(zonen=dict(gut=dict(f1={f: (NAN if f == "f3" else RP.werte(v)[2]) for f, v in neu_m["teile"]["gut"].items()})))
    Ue = ET.urteilen(neu_m, best)
    pruef(any(r.startswith("gut NICHT GEMESSEN (f1 NaN)") for r in Ue["verschlechtert"]) and "nicht gemessen" in Ue["zonen"]["gut"]["befunde"],
          f"4. endmodell_tor Bestand-F1 NaN -> 'verschlechtert' (merge_sperre) + Befund ({Ue['verschlechtert']}, {Ue['zonen']['gut'].get('befunde')})")
    best_ok = dict(zonen=dict(gut=dict(f1={f: RP.werte(v)[2] for f, v in neu_m["teile"]["gut"].items()})))
    Ue = ET.urteilen(neu_m, best_ok); pruef(Ue["verschlechtert"] == [], f"4g. Gegenprobe gleicher Bestand -> nichts verschlechtert ({Ue['verschlechtert']})")
    # 5 tauschtest.gegenprobe
    for nm, p, gg, kw in (("Hauptwert NaN", NAN, {"v": dict(wert=1.0)}, {}), ("Hauptwert inf", INF, {"v": dict(wert=1.0)}, {}),
                          ("Gegenprobe NaN (prueft Hauptmessung)", 1.0, {"v": dict(wert=NAN, prueft_primaer=True)}, {}),
                          ("Gegenprobe NaN neben gleicher", 1.0, {"v": dict(wert=NAN, prueft_primaer=True), "w": dict(wert=1.0)}, {})):
        e = TT.gegenprobe("s", "zone_x:ausladung", p, gg, streuung=0.01, **kw)
        pruef(e["status"] in ("NICHT GEMESSEN", "rot") and any("NaN" in g_ or "inf" in g_ for g_ in e["gruende"]), f"5. gegenprobe {nm} -> {e['status']} ({e['gruende']})")
    e = TT.gegenprobe("s", "g", 1.0, {"v": dict(wert=1.01)}, streuung=NAN)
    pruef(e["status"] == "gruen" and e["toleranz"] == TT.TOL_MIN and any("Streuung" in g_ for g_ in e["gruende"]), f"5s. Streuung NaN -> Mindesttoleranz + Hinweis ({e['status']}, {e['toleranz']}, {e['gruende']})")
    e = TT.gegenprobe("s", "g", 1.0, {"v": dict(wert=1.01)}, streuung=0.01); pruef(e["status"] == "gruen", f"5g. Gegenprobe gleich -> gruen ({e['status']})")
    e = TT.gegenprobe("s", "g", 1.0, {"v": dict(wert=1.5)}, streuung=0.01); pruef(e["status"] == "rot", f"5g. Gegenprobe daneben -> rot ({e['status']})")
    # 6 bestand_diff
    Bd = dict(eingang={"a:n": 30, "b:n": 30, "c:n": NAN}, eingang_min={"a:hinter_anteil": 0.2, "b:hinter_kameras": 4},
              eingang_masse=dict(werte={"m1": 2.0, "m2": 2.0}, tol={}))
    EV = dict(zaehl={"a:n": NAN, "b:n": 29, "c:n": 30}, hinter={"a:hinter_anteil": NAN, "b:hinter_kameras": INF}, masse={"m1": NAN, "m2": 2.0}, tol={})
    try: D = BT.bestand_diff(Bd, EV)
    except Exception as ex: D = dict(diff={}, rot=[]); pruef(False, f"6. bestand_diff stuerzt bei NaN ab ({type(ex).__name__}: {ex})")
    d = D["diff"]; d0 = dict(urteil=None)
    for k in ("a:n", "c:n", "a:hinter_anteil", "b:hinter_kameras", "m1"):
        pruef(d.get(k, d0)["urteil"] == "NICHT GEMESSEN" and any(r.startswith(f"EINGANG {k} NICHT GEMESSEN (") and ("NaN" in r or "inf" in r) for r in D["rot"]),
              f"6. bestand_diff {k} -> NICHT GEMESSEN + rote Zeile ({d.get(k, d0)['urteil']}, {[r for r in D['rot'] if k in r][:1]})")
    pruef(d.get("b:n", d0)["urteil"] == "weniger (ueber der Haelfte)" and d.get("m2", d0)["urteil"] == "gleich", f"6g. echte Werte unveraendert ({d.get('b:n', d0)['urteil']}, {d.get('m2', d0)['urteil']})")
    # 8 massstab_schild_tor.pruefen (Generalisierungs-Fund): keine Laserhoehen -> Median [nan] -> d_k NaN -> |d_k| > tol False -> frueher 'traegt k'
    import massstab_schild_tor as MSt, tempfile, json
    for nm, hl, dz in (("hoehen_laser leer", [], 39.0 / 0.97 - 39.0), ("median_modell_minus_laser NaN", [38.0, 39.0, 40.0], NAN)):
        with tempfile.TemporaryDirectory() as d:
            A_ = os.path.join(d, "audit"); os.makedirs(A_)
            json.dump(dict(gueltig=True, klasse_eindeutig=True, k=0.97, k_unsicherheit=0.01), open(os.path.join(A_, "normteil_massstab.json"), "w"))
            json.dump(dict(hoehen_laser=hl, median_modell_minus_laser_m=dz), open(os.path.join(A_, "hoehe_gegen_dom1.json"), "w"))
            json.dump(dict(massstab=dict(k=0.97, massstab_quelle="Normteil-Schild (test)"), wandkopf=dict(z=36.0)), open(os.path.join(A_, "turm_massliste.json"), "w"))
            with contextlib.redirect_stdout(io.StringIO()): E = MSt.pruefen(d)
            pruef(E["rc"] == 3 and any("NICHT GEMESSEN" in r for r in E["rot"]), f"8. massstab_schild_tor {nm} -> ROT NICHT GEMESSEN (rc {E['rc']}, {E['urteil']}, {E['rot']})")
    # 7 Quelltext
    import inspect
    for fn in (RP.gepaart, TT.gegenprobe, BT.bestand_diff, MSt.pruefen):
        pruef("MW.endlich(" in inspect.getsource(fn), f"7. {fn.__module__}.{fn.__name__} prueft mit messwert.endlich")
    print("FEHLER: " + str(len(F)) if F else "alle ok")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
