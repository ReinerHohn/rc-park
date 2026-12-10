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
  g  (29.11. Pod) KAHLES GEAEST ohne Stamm/Boden vor Wand+Himmel -> maskiert; gemalter Baum ganz in der Wand -> NICHT maskiert (Schutzregel bleibt).
  h  (29.11. Pod) Fotosuche foto_stoermaske: <nr>.jpg (Kette), <nr>_x.jpg, K.bild_datei; 0 gefundene Fotos -> rc != 0 (nie leer gruen).
  i  (29.11. Pod) leerer Maskenordner -> Ergebnis 'OHNE Maske', 'Masken vorhanden 0 von n' (nicht 'an').
  j  (29.11.) Spiegel-Objekt _dv_<obj>_<pid> des Dreiervergleichs liest die Masken des ORIGINALS.
  k  (29.11.) Foto-Tor foto_diff: Stoermaske wirkt als Verdecker (occ); aus / keine Maskendatei -> occ bitgleich; teil_fotoform reicht das Original-Objekt durch.
  l  (29.11.) Wandbild fassade_ortho: Maske im Originalfoto-Rahmen (Rohmaske bzw. entzerrte Maske zurueckverzerrt) nimmt Stoerer-Pixel aus dem Wandbild; aus = alter Weg.
rc 0 = bestanden.
"""
import sys, os, json, re, shutil, subprocess
import numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); sys.path.insert(0, H)
import testgeraet as TG   # 10.12.2026 (WER170): Geraet = GPU wenn sichtbar (sonst cpu), Rechenfaeden <= 2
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
            r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(H, "kantenstufe.py"), oj, "--ausrichtung", AU, "--bilder", bd, "--aus", d, "--geraet", TG.geraet(),
                                "--stabil_vorhanden", "--refs", "12", "--messkoerper", mk], capture_output=True, text=True, env=TG.env_cpu(e))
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


def bewuchs():
    import foto_stoermaske as FS
    nm = {0: "wall", 1: "sky", 2: "tree", 3: "road", 4: "building"}; cls = dict(alle=FS.klassen(nm))
    def lauf(seg):
        return [r for r, _ in FS.H.komponenten(seg, nm, cls) if r["klasse"] == "tree"]
    # A kahles Geaest: Krone ueber Wandrand in den Himmel, unten Wand (kein Stamm/Boden sichtbar)
    seg = np.zeros((300, 300), np.uint8); seg[:120, :] = 1; seg[280:, :] = 3        # Himmel oben, Boden unten, dazwischen Wand
    gs = np.zeros((300, 300), np.uint8)
    for k in range(12): cv2.line(gs, (150, 200), (60 + 15 * k, 20 + (k % 3) * 10), 1, 3)   # Aeste (Linien) von der Wand in den Himmel
    seg[gs > 0] = 2; rA = lauf(seg)
    okA = bool(rA) and max(r["flaeche"] for r in rA) > 0 and any(r["behalten"] for r in rA)
    pruef(okA, f"g kahles Geaest vor Wand+Himmel ohne Stamm -> maskiert ({[(r['behalten'], r['grund'], r.get('ring_himmel')) for r in rA][:2]})")
    # B gemalter Baum ganz in der Wand (Wandbild): Ring = nur Wand
    seg = np.zeros((300, 300), np.uint8); seg[:40, :] = 1; seg[280:, :] = 3
    cv2.circle(seg, (150, 140), 35, 2, -1); seg[175:215, 145:155] = 2; rB = lauf(seg)
    pruef(bool(rB) and not any(r["behalten"] for r in rB), f"g gemalter Baum ganz in der Wand -> NICHT maskiert ({[(r['behalten'], r['grund'], r.get('ring_himmel')) for r in rB][:2]})")
    # C Baum mit Stamm auf dem Boden: wie bisher maskiert
    seg = np.zeros((300, 300), np.uint8); seg[:40, :] = 1; seg[250:, :] = 3; cv2.circle(seg, (150, 150), 50, 2, -1); seg[190:252, 140:160] = 2; rC = lauf(seg)
    pruef(bool(rC) and any(r["behalten"] for r in rC), f"g Baum mit Bodenkontakt bleibt maskiert ({[(r['behalten'], r['grund']) for r in rC][:1]})")


def fotosuche():
    import foto_stoermaske as FS
    from pfade import temp_ordner
    tmp = temp_ordner("stoersicht_fs_"); fd = os.path.join(tmp, "fotos"); os.makedirs(fd); zd = os.path.join(tmp, "zusatz"); os.makedirs(zd)
    try:
        for n in ("IMG_1.jpg", "IMG_10.jpg", "122_quelle.jpg"): cv2.imwrite(os.path.join(fd, n), np.zeros((4, 4, 3), np.uint8))
        zp = os.path.join(zd, "hand.jpg"); cv2.imwrite(zp, np.zeros((4, 4, 3), np.uint8)); obj = dict(fotos_dir=fd)
        r1 = FS.foto_datei(obj, "IMG_1", {}); r2 = FS.foto_datei(obj, "122", {}); r3 = FS.foto_datei(obj, "hand", {"bild_datei": zp}); r4 = FS.foto_datei(obj, "fehlt", {})
        pruef([os.path.basename(x) for x in r1] == ["IMG_1.jpg"] and [os.path.basename(x) for x in r2] == ["122_quelle.jpg"] and r3 == [zp] and r4 == [],
              f"h Fotosuche: Kette <nr>.jpg {[os.path.basename(x) for x in r1]}, <nr>_x {[os.path.basename(x) for x in r2]}, K.bild_datei {len(r3)}, fehlt {r4}")
        lnk = os.path.join(ROOT, "modelle", "_test_stoersicht_fs")
        if os.path.lexists(lnk): os.remove(lnk)
        od = os.path.join(tmp, "obj"); os.makedirs(os.path.join(od, "messprotokoll")); os.symlink(od, lnk)
        try:
            import trimesh
            st = os.path.join(tmp, "m.stl"); trimesh.creation.box(extents=(10, 10, 10)).export(st)
            json.dump(dict(fotos_dir=fd, stl=st, stl_massstab=87, masstabelle=os.path.join(od, "masstabelle.json")), open(os.path.join(od, "objekt.json"), "w"))
            r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(H, "foto_stoermaske.py"), "_test_stoersicht_fs", "--fotos", "IMG_1,IMG_10", "--ausgabe", os.path.join(tmp, "aus"),
                                "--stl", st, "--kein_blick", "--kein_owl"], capture_output=True, text=True, timeout=300, env=dict(os.environ, CUDA_VISIBLE_DEVICES=""))
            pruef(r.returncode not in (0,) and "Masken vorhanden 0 von 2" in r.stdout, f"h 0 Fotos mit Kamera/Maske -> rc {r.returncode} (nicht 0), Zeile 'Masken vorhanden 0 von 2'"
                  + ("" if r.returncode else " | " + (r.stdout + r.stderr)[-300:]))
        finally:
            if os.path.islink(lnk): os.remove(lnk)
    finally: shutil.rmtree(tmp, ignore_errors=True)


def bilanz_leer():
    sys.path.insert(0, os.path.join(H, "versuche", "dreiervergleich_1128")); import dreiervergleich as DV
    from pfade import temp_ordner
    tmp = temp_ordner("stoersicht_bil_")
    try:
        e = lambda w: dict(praez=w, recall=w, mk_px=500, fk_px=500)
        for nm, w in (("a", 0.8), ("b", 0.6)):
            json.dump(dict(teile=dict(z1={f: e(w) for f in ("f1", "f2", "f3")}), stoermaske="/leer", stoermaske_genutzt=[], stoermaske_fehlt=["f1", "f2", "f3"], stoermaske_ausgeschlossen={}),
                      open(os.path.join(tmp, f"mess_{nm}.json"), "w"))
        class A_: pass
        a = A_(); a.aus = tmp; a.sigma_ref = "a"; a.k = 2.0; a.nur_fotosatz = False; a.fotos_praefix = None; a.min_fotos = 3; a.ergebnis_name = "ergebnis"
        out = DV.auswerten(a, dict(z1=dict(fotos=["f1", "f2", "f3"], geo={})), {"z1": "t"}, {"a": "a.stl", "b": "b.stl"})
        z0 = open(os.path.join(tmp, "ergebnis.txt")).read().splitlines()[0]
        pruef(out["stoermaske"]["etikett"] == "OHNE Maske" and "Masken vorhanden 0 von 3" in z0, f"i leerer Maskenordner -> '{z0[:110]}'")
        for nm, n in (("a", 3), ("b", 2)):   # Pod 29.11.: Modelle sehen verschieden viele Fotos (44/44, 43/43) - beide vollstaendig, nicht 'UNVOLLSTAENDIG 43 von 44'
            M = json.load(open(os.path.join(tmp, f"mess_{nm}.json"))); M.update(stoermaske_genutzt=["f1", "f2", "f3"][:n], stoermaske_fehlt=[]); M.pop("stoermaske_bilanz", None)
            json.dump(M, open(os.path.join(tmp, f"mess_{nm}.json"), "w"))
        out = DV.auswerten(a, dict(z1=dict(fotos=["f1", "f2", "f3"], geo={})), {"z1": "t"}, {"a": "a.stl", "b": "b.stl"})
        z0 = open(os.path.join(tmp, "ergebnis.txt")).read().splitlines()[0]
        pruef(out["stoermaske"]["vollstaendig"] and "UNVOLLSTAENDIG" not in z0 and out["stoermaske"]["etikett"] == "mit Maske", f"i Modelle mit 3/3 und 2/2 Masken -> vollstaendig ('{z0[:80]}')")
    finally: shutil.rmtree(tmp, ignore_errors=True)


def spiegel():
    sys.path.insert(0, os.path.join(H, "versuche", "dreiervergleich_1128")); import dreiervergleich as DV, teil_fotoform as TF, foto_stoermaske as FS
    from pfade import temp_ordner
    tmp = temp_ordner("stoersicht_sp_")
    try:
        for d in ("teile/a", "teile/_vereinigt"): os.makedirs(os.path.join(tmp, d))
        for d in ("teile/a/z1.stl", "teile/_vereinigt/z1.stl", "a.stl"): open(os.path.join(tmp, d), "wb").write(b"\0" * 84)
        class A_: pass
        a = A_(); a.aus = tmp; a.sigma_ref = "a"; a.vereinigt_aus = None; a.nur_messen = None; a.stoermaske = "an"; a._objekt = "schwabentor-orig"; a.nur_fotosatz = False
        gefangen = []; alt = TF.main; TF.main = lambda arg: (gefangen.append(arg), {"teile": {}})[1]
        sd = os.path.join(ROOT, "modelle", "_dv_schwabentor-orig_4711"); os.makedirs(sd, exist_ok=True); json.dump({}, open(os.path.join(sd, "objekt.json"), "w"))   # Spiegel wie spiegel_objekt
        # 30.11.2026 (UH1): vorgefertigte Teile ohne Frische-Marke werden neu geschnitten -> Schnitt-Attrappe (Zone ohne geo)
        alt_s = DV.BT.teile_ausschneiden; DV.BT.teile_ausschneiden = lambda p, o, Z, td: (os.makedirs(td, exist_ok=True), open(os.path.join(td, "z1.stl"), "wb").write(b"\0" * 84), 1)[2]
        try: DV.messen_alle(a, "_dv_schwabentor-orig_4711", dict(z1=dict(fotos=["f1"])), {"a": os.path.join(tmp, "a.stl")})
        finally: TF.main = alt; DV.BT.teile_ausschneiden = alt_s; shutil.rmtree(sd, ignore_errors=True)
        arg = gefangen[0] if gefangen else []
        so = arg[arg.index("--stoermaske_objekt") + 1] if "--stoermaske_objekt" in arg else None
        md = os.path.join(tmp, "masken", "schwabentor-orig"); os.makedirs(md); cv2.imwrite(os.path.join(md, "f1.png"), np.full((10, 10), 255, np.uint8))
        m = FS.maske_laden(so or "_dv_schwabentor-orig_4711", "f1", 10, 10, os.path.join(tmp, "masken"))
        src = open(os.path.join(H, "teil_fotoform.py")).read()
        pruef(arg and arg[0].startswith("_dv_") and so == "schwabentor-orig" and m is not None and "FS.maske_laden(SM_OBJ," in src,
              f"j Spiegel {arg[0] if arg else '?'}: --stoermaske_objekt {so}, Maske des Originals gefunden {m is not None}")
    finally: shutil.rmtree(tmp, ignore_errors=True)


def fototor():
    import foto_diff as FD
    from pfade import temp_ordner
    tmp = temp_ordner("stoersicht_fd_")
    try:
        W_, H_ = 80, 60; occ0 = np.zeros((H_, W_), bool); occ0[5:10, 5:10] = True; sil = np.ones((H_, W_), bool)
        md = os.path.join(tmp, "orig"); os.makedirs(md); m = np.full((H_, W_), 255, np.uint8); m[20:40, 30:60] = 0; cv2.imwrite(os.path.join(md, "f1.png"), m)
        o_aus, q_aus, i_aus = FD.stoermaske_occ(occ0.copy(), "x", dict(an=False, dir=tmp, objekt="orig"), "f1", W_, H_, {}, sil)
        o_leer, _, i_leer = FD.stoermaske_occ(occ0.copy(), "x", dict(an=True, dir=tmp, objekt="orig"), "f_fehlt", W_, H_, {}, sil)
        o_an, q_an, i_an = FD.stoermaske_occ(occ0.copy(), "x", dict(an=True, dir=tmp, objekt="orig"), "f1", W_, H_, {}, sil)
        pruef(np.array_equal(o_aus, occ0) and i_aus is None and np.array_equal(o_leer, occ0) and i_leer == {"maske": False},
              "k Foto-Tor: Schalter aus und fehlende Maskendatei -> Verdecker bitgleich (fehlende Maske gemeldet)")
        pruef(o_an[25, 40] and o_an[7, 7] and not o_an[50, 5] and i_an["maske"] and "Stoermaske" in q_an, f"k Foto-Tor: Stoerer-Pixel zaehlen als verdeckt (Anteil {i_an['anteil_silhouette']})")
        src = open(os.path.join(H, "teil_fotoform.py")).read()
        pruef("FD._STOER = dict(an=SM_ON" in src and "objekt=(a.stoermaske_objekt or a.objekt)" in src, "k teil_fotoform gibt Schalter + Original-Objekt an foto_diff weiter")
    finally: shutil.rmtree(tmp, ignore_errors=True)


def wandbild():
    import stoer_sicht as SS
    from pfade import temp_ordner
    tmp = temp_ordner("stoersicht_wb_")
    try:
        W_, H_ = 120, 90; os.makedirs(os.path.join(tmp, "o", "roh"))
        m = np.full((H_, W_), 255, np.uint8); m[10:30, 10:50] = 0; cv2.imwrite(os.path.join(tmp, "o", "roh", "r1.png"), m)
        e = np.full((H_, W_), 255, np.uint8); e[40:80, 60:110] = 0; cv2.imwrite(os.path.join(tmp, "o", "e1.png"), e)
        kk = dict(f_px=100.0, cx=60.0, cy=45.0, k1=-0.1)
        r1 = SS.roh_maske_fuer("o", "r1", W_, H_, kk, tmp); e1 = SS.roh_maske_fuer("o", "e1", W_, H_, kk, tmp); e0 = SS.roh_maske_fuer("o", "e1", W_, H_, dict(f_px=100.0), tmp)
        pruef(r1 is not None and r1[20, 20] and not r1[60, 80] and SS.roh_maske_fuer("o", "fehlt", W_, H_, kk, tmp) is None, "l Wandbild: Rohmaske gelesen, fehlende = None")
        pruef(e1 is not None and e1[60, 85] and e0 is not None and np.array_equal(e0, e == 0) and not np.array_equal(e1, e == 0), "l Wandbild: entzerrte Maske mit k1 zurueckverzerrt (k1 0 = unveraendert)")
        src = open(os.path.join(H, "fassade_ortho.py")).read()
        pruef("SS.roh_maske_fuer(SM_OBJ, nr, W, H, kk" in src and 'SM_AN = SS.modus() == "an"' in src and "STOERMASKE Wandbild:" in src, "l fassade_ortho nimmt Stoerer-Pixel wie die Drahtmaske aus dem Wandbild, Zaehlerzeile, Schalter")
    finally: shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    for fn in (messung, formstufe, dreiervergleich, kette, bewuchs, fotosuche, bilanz_leer, spiegel, fototor, wandbild):
        try: fn()
        except Exception as ex: pruef(False, f"{fn.__name__}: Absturz {type(ex).__name__}: {str(ex)[:200]}")
    print("BESTANDEN" if F_ == 0 else f"{F_} FEHLER"); sys.exit(1 if F_ else 0)
