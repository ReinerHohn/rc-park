#!/usr/bin/env python3
"""test_stoer_sicht.py - WAECHTER Fehlerklasse "Verdeckung durch Dinge, die das Modell nie hat, wird in Messung UND Formstufe nicht ausgeschlossen"
(29.11.2026, Nutzerbefund fenster_f01 Schwabentor: reines Laubfoto online_orig__od_03 F1 0,94 und als Bestfoto angezeigt). CPU, ohne Daten, ~30 s.
  a  MESSUNG Laubfoto (Rauschtextur vor 80 % der Zone) + FALSCHES Modell (erfundenes Sprossengitter): ohne Maske F1 hoch; im Standardweg mit Maske
     wird das Foto fuer die Zone AUSGESCHLOSSEN (teil_fotoform.teil_kern).
  b  Gegenprobe: sauberes Foto, Maske leer bzw. keine Maskendatei -> Ergebnis bitgleich zum Weg ohne Maske.
  c  Maske deckt 30 % der Zone -> Zone bleibt gewertet (frei 70 % >= stoer_sicht.SICHT_MIN), gemessen nur auf dem freien Rest.
  d  FORMSTUFE (Kantenstufe, Szene aus test_kantenstufe_kreis): Vordachkante liegt in allen Fotos nur im maskierten Bereich -> kein Kantenbeleg
     (< 20 Punkte), Fensterrahmen ausserhalb der Maske bleibt; RCPARK_STOERMASKE=aus = alter Weg bitgleich; fehlende Maske -> Zahl im Bericht.
  e  Dreiervergleich: wegen Maske ausgeschlossene Fotos stehen je Zone im Ergebnis und nie in f1_je_foto (Bestfoto der Anzeige).
  f  Kette: gesamtkette hat die Stufe 'stoermaske' VOR der Kantenstufe und setzt RCPARK_STOERMASKE_ROH.
rc 0 = bestanden.
"""
import sys, os, json, re, shutil, subprocess
import numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); sys.path.insert(0, H)
os.environ.pop("RCPARK_STOERMASKE", None); os.environ.pop("RCPARK_STOERMASKE_ROH", None)
F_ = 0


def pruef(ok, t):
    global F_
    print(("  ok     " if ok else "  FEHLER ") + t, flush=True); F_ += not ok


def f1(K):
    if K is None or "ok_m" not in K: return None
    p = float(K["ok_m"].mean()) if K["ok_m"].size else 0.0; r = float(K["ok_f"].mean()) if K["ok_f"].size else 0.0
    return 2 * p * r / (p + r) if p + r else 0.0


def abst(kanten, kap=20.0):
    return np.minimum(cv2.distanceTransform((~kanten).astype(np.uint8), cv2.DIST_L2, 5), kap) / kap


def messung():
    import teil_fotoform as TF
    Hh = Ww = 400; rng = np.random.default_rng(0)
    vis = np.zeros((Hh, Ww), bool); vis[100:300, 100:300] = True                       # Zone (sichtbarer Teilbereich)
    wahr = np.zeros((Hh, Ww), np.uint8); cv2.rectangle(wahr, (140, 140), (260, 260), 255, 1); wahr = wahr > 0   # echte Wand: ein Fensterrahmen
    falsch = np.zeros((Hh, Ww), bool); falsch[100:300:12, 100:300] = True; falsch[100:300, 100:300:12] = True   # FALSCHES Modell: erfundenes Sprossengitter
    laub = cv2.Canny((rng.random((Hh, Ww)) * 255).astype(np.uint8), 100, 200) > 0      # Laub = Rauschtextur, Kanten ueberall
    laubzone = np.zeros((Hh, Ww), bool); laubzone[95:305, 95:265] = True                # Laub vor ~80 % der Zone (wie foto_stoermaske: Stoerer + Puffer)
    foto_laub = np.where(laubzone, laub, wahr); foto_sauber = wahr
    std = TF.stoermaske_standard(); print(f"  (teil_fotoform Standard --stoermaske {std})")
    def kern(foto, modell, smc):
        return TF.teil_kern(vis, smc, modell, foto, abst(foto), abst(modell), 0.4, 150, False)
    ohne = kern(foto_laub, falsch, None); f_ohne = f1(ohne); f_sauber = f1(kern(foto_sauber, falsch, None))
    pruef(f_ohne is not None and f_ohne > f_sauber + 0.3, f"a Vorbedingung: Laubfoto ohne Maske hebt das FALSCHE Modell (F1 {f_ohne:.2f}, sauberes Foto {f_sauber:.2f})")
    smc = laubzone if std == "an" else None                                                # Standardweg der Kette: Maske an, wenn der Schalter an ist
    mit = kern(foto_laub, falsch, smc)
    aus = mit is None or bool(mit.get("ausgeschlossen"))
    pruef(aus, f"a Standardweg: Laubfoto fuer die Zone ausgeschlossen (Ergebnis: {'ausgeschlossen, frei %.2f' % mit['sicht_maske'] if (mit and mit.get('ausgeschlossen')) else ('F1 %.2f gewertet' % f1(mit) if mit else 'nicht beurteilbar')})")
    # b bitgleich: leere Maske / keine Maske
    a0 = kern(foto_sauber, wahr, None); a1 = kern(foto_sauber, wahr, np.zeros((Hh, Ww), bool))
    gleich = a0 is not None and a1 is not None and all(np.array_equal(a0[k], a1[k]) for k in ("ms", "mk_t", "fk_t", "ok_m", "ok_f"))
    pruef(gleich and not a1.get("ausgeschlossen"), f"b sauberes Foto, leere Maske -> bitgleich zum Weg ohne Maske (F1 {f1(a0):.3f} / {f1(a1):.3f})")
    # c Teilmaske 30 %
    teil = np.zeros((Hh, Ww), bool); teil[95:305, 95:157] = True                         # ~30 % der Zone
    c = kern(np.where(teil, laub | wahr, wahr), wahr, teil)
    ok_c = c is not None and not c.get("ausgeschlossen") and "ok_m" in c
    pruef(ok_c and c["sicht_maske"] >= 0.6 and not (c["fk_t"] & teil).any(), f"c Maske ueber 30 % der Zone: Zone gewertet (frei {c.get('sicht_maske', 0) if c else 0:.2f}, F1 {f1(c) if ok_c else float('nan'):.2f}), maskierte Pixel nicht gezaehlt")


def formstufe():
    import test_kantenstufe_kreis as KK
    from pfade import temp_ordner
    tmp = temp_ordner("stoersicht_"); bd = os.path.join(tmp, "bilder"); md = os.path.join(tmp, "roh"); os.makedirs(bd); os.makedirs(md)
    try:
        kams = {}; i = 0
        for x in (-8, -4.5, -1.5, 1.5, 4.5, 8):
            for z in (1.5, 6.5):
                C = np.array([x, -15.0 - (i % 3), z + 0.3 * (i % 2)]); kams[f"k{i:02d}"] = KK.kamera(C, (0, KK.WAND_Y, 4.5)); i += 1
        AU = os.path.join(tmp, "ausrichtung.json"); json.dump(dict(kameras=kams), open(AU, "w"))
        stabil = {n: KK.karte(k) for n, k in kams.items()}
        vd = [(0.5, KK.VD_Y, KK.VD_Z), (4.0, KK.VD_Y, KK.VD_Z), (0.5, KK.WAND_Y, KK.VD_Z), (4.0, KK.WAND_Y, KK.VD_Z)]
        for n, k in kams.items():
            cv2.imwrite(os.path.join(bd, n + ".jpg"), np.zeros((8, 8), np.uint8))
            R = np.array(k["R"]); t = np.array(k["t"]); P = np.array(vd) @ R.T + t
            uv = np.c_[k["f_px_original"] * P[:, 0] / P[:, 2] + k["cx"], k["f_px_original"] * P[:, 1] / P[:, 2] + k["cy"]].astype(np.int32)
            m = np.full((int(k["bild_h"]), int(k["bild_b"])), 255, np.uint8); cv2.fillConvexPoly(m, cv2.convexHull(uv), 0); m = cv2.erode(m, np.ones((31, 31), np.uint8))   # "Baum" vor dem Vordach + Puffer
            cv2.imwrite(os.path.join(md, n + ".png"), m)
        mk = KK.stl(KK.kasten((-5, -4, 0), (5, 4, 10)), os.path.join(tmp, "messkoerper.stl"))
        def lauf(name, env):
            d = os.path.join(tmp, name); os.makedirs(os.path.join(d, "stabil"))
            for n, im in stabil.items(): cv2.imwrite(os.path.join(d, "stabil", n + ".png"), im)
            oj = os.path.join(tmp, f"objekt_{name}.json"); json.dump(dict(name="stoer", stl=mk, stl_massstab=KK.SK), open(oj, "w"))
            e = {k_: v_ for k_, v_ in os.environ.items() if not k_.startswith("RCPARK_STOERMASKE")}; e.update(env)
            r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(H, "kantenstufe.py"), oj, "--ausrichtung", AU, "--bilder", bd, "--aus", d, "--geraet", "cpu",
                                "--stabil_vorhanden", "--refs", "12", "--messkoerper", mk], capture_output=True, text=True, env=e)
            sw = os.path.join(d, "sweep.npz"); P = np.load(sw)["P"] if os.path.exists(sw) else np.zeros((0, 3))
            if not len(P): print((r.stdout + r.stderr)[-1500:])
            try: B = json.load(open(os.path.join(d, "kanten_bericht.json")))
            except Exception: B = {}
            return P, B
        P0, _ = lauf("ohne", {}); P1, B1 = lauf("mit", {"RCPARK_STOERMASKE_ROH": md}); P2, _ = lauf("aus", {"RCPARK_STOERMASKE_ROH": md, "RCPARK_STOERMASKE": "aus"})
        n_vd = lambda P: int((KK.an_strecke(P, *KK.KANTEN[7]) < 0.05).sum()) if len(P) else 0
        n_fe = lambda P: int((np.min([KK.an_strecke(P, *k) for k in KK.KANTEN[:4]], 0) < 0.05).sum()) if len(P) else 0
        pruef(n_vd(P0) >= 100, f"d Vorbedingung: ohne Maske Vordachkante gefunden ({n_vd(P0)} Punkte)")
        pruef(n_vd(P1) < 20, f"d Formstufe mit Maske: Kante nur im maskierten Bereich -> kein Kantenbeleg ({n_vd(P1)} Punkte < 5 cm, Grenze 20)")
        pruef(n_fe(P1) >= 200, f"d Fensterrahmen ausserhalb der Maske bleibt ({n_fe(P1)} Punkte)")
        pruef(P2.shape == P0.shape and np.array_equal(P2, P0), "d RCPARK_STOERMASKE=aus -> sweep.npz bitgleich zum alten Weg")
        sm = B1.get("stoermaske") or {}
        pruef(sm.get("maskiert") == 12 and sm.get("fehlt") == [], f"d Kantenbericht nennt die Maske (maskiert {sm.get('maskiert')}, fehlt {sm.get('fehlt')})")
        os.remove(os.path.join(md, "k00.png")); _, B3 = lauf("fehlt", {"RCPARK_STOERMASKE_ROH": md})
        f3 = (B3.get("stoermaske") or {}).get("fehlt")
        pruef(f3 == ["k00.jpg"], f"d fehlende Maske sichtbar im Bericht (fehlt {f3})")
    finally: shutil.rmtree(tmp, ignore_errors=True)


def dreiervergleich():
    sys.path.insert(0, os.path.join(H, "versuche", "dreiervergleich_1128")); import dreiervergleich as DV
    from pfade import temp_ordner
    tmp = temp_ordner("stoersicht_dv_")
    try:
        e = lambda p, r: dict(praez=p, recall=r, mk_px=500, fk_px=500)
        for nm, w in (("a", 0.8), ("b", 0.6)):
            M = dict(teile=dict(z1={"f1": e(w, w), "f2": e(w, w), "f3": e(w, w), "f4": e(w, w)}), stoermaske_ausgeschlossen=dict(z1={"laub": 0.2}))
            json.dump(M, open(os.path.join(tmp, f"mess_{nm}.json"), "w"))
        class A_: pass
        a = A_(); a.aus = tmp; a.sigma_ref = "a"; a.k = 2.0; a.nur_fotosatz = False; a.fotos_praefix = None; a.min_fotos = 3; a.ergebnis_name = "ergebnis"
        Z = dict(z1=dict(fotos=["f1", "f2", "f3", "f4", "laub"], geo={}))
        out = DV.auswerten(a, Z, {"z1": "test"}, {"a": "a.stl", "b": "b.stl"})["zonen"]["z1"]
        aus = out.get("maske_ausgeschlossen")
        pruef(aus == ["laub"] and "laub" not in out["modelle"]["a"]["f1_je_foto"] and out.get("n_fotos") == 4,
              f"e Dreiervergleich: ausgeschlossen {aus}, gewertet {out.get('n_fotos')} Fotos, Laubfoto nicht in f1_je_foto (Bestfoto)")
        txt = open(os.path.join(tmp, "ergebnis.txt")).read()
        pruef("wegen Maske ausgeschlossen 1" in txt, "e Ergebniszeile nennt 'gewertet / wegen Maske ausgeschlossen'")
    finally: shutil.rmtree(tmp, ignore_errors=True)


def kette():
    gk = open(os.path.join(H, "gesamtkette.py")).read()
    i_s = gk.find('"stoermaske"'); i_k = gk.find('"tools/kantenstufe.py"')
    pruef(i_s > 0 and i_k > 0 and i_s < i_k and "RCPARK_STOERMASKE_ROH" in gk, "f Kette: Stufe 'stoermaske' vor der Kantenstufe, RCPARK_STOERMASKE_ROH gesetzt")


if __name__ == "__main__":
    for fn in (messung, formstufe, dreiervergleich, kette):
        try: fn()
        except Exception as ex: pruef(False, f"{fn.__name__}: Absturz {type(ex).__name__}: {str(ex)[:200]}")
    print("BESTANDEN" if F_ == 0 else f"{F_} FEHLER"); sys.exit(1 if F_ else 0)
