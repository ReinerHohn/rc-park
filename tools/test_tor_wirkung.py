#!/usr/bin/env python3
"""test_tor_wirkung.py [--liste] - WAECHTER 'Wirkung still abgeschaltet' (25.11.2026). Synthetisch, CPU, ~10-30 s.

Anlass (Analyse 25.11.): vier Messgeraete/Vetos waren STILL wirkungslos, ohne dass ein Test rot wurde - (1) DOM1-Veto im Dach seit cd693bf62 nur
'PRUEFUNG (nicht angewandt)' -> Dach +1,43 m, (2) Handvergleich 21 Laeufe still, (3) tools/konvergenz.py 21 Laeufe F1 None, (4) Unschaerfe-Tor (Probe 30)
liess Schlitze z 34 wegfallen. Ein Tor ist nur dann ein Tor, wenn (a) es bei roter Eingabe ROT liefert, (b) die Kette das rote Urteil LIEST und (c) ein Veto
die Ausgabe nachweisbar aendert (mit Veto != ohne bei Verletzung, == bei Nicht-Verletzung).

Inventar tools/tor_inventar.json (Stufe, Werkzeug, ok-Tupel, rote rc, Leser, Probe). Geprueft:
  A  jede Tor-/Veto-Stufe in tools/gesamtkette.py (lauf()-Aufrufe, per ast; Muster TOR_WERKZEUG/TOR_STUFE) hat einen Eintrag -> neues Tor ohne Wirkprobe = ROT
  B  ok-Tupel und Werkzeug je Eintrag = Stand in gesamtkette (rotes rc still ins ok-Tupel aufgenommen = ROT, Inventar muss nachziehen)
  C  liegt ein rotes rc im ok-Tupel, braucht der Eintrag einen Leser (Code, der das Urteil auswertet) oder eine 'still'-Begruendung (bekannt, WARNUNG)
  D  jeder Leser-Text steht noch im genannten Code (Leser entfernt = Wirkung abgeschaltet = ROT)
  E  jede Probe existiert und nennt das Werkzeug; Proben 'test_tor_wirkung.py::<name>' laufen hier
  F  neue rote Proben (bisher ohne wirksame rote Probe): kamera_abdeckung, kette_insel, kanten_wolke_veto, lage_regel, foto_tor_bezug, hoehen_tor, tor_notizen
  G  frueher stille Tore (LESER_PFLICHT: zerfall, gps_seiten, kamera, lot, gps, kanten_wolke_veto) haben Leser und keine 'still'-Begruendung (25.11.)
--liste: Inventar-Zusammenfassung. Exit 0 = bestanden, 1 = Fehler.
"""
import ast, hashlib, json, os, re, struct, subprocess, sys, tempfile, types
import numpy as np

H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); sys.path.insert(0, H)
INV = os.path.join(H, "tor_inventar.json")
TOR_WERKZEUG = re.compile(r"(_tor|tor_|veto|pruef|plausibel|abdeckung|zerlegen|gelaende|insel|lot_|boden_dgm1|bestand|stufigkeit|freiraum|tauschtest|"
                          r"schwellen_beleg|hand_vergleich|konvergenz|foto_diff|kameras_nachtragen|lage_beleg)")
TOR_STUFE = re.compile(r"(^tor_|_tor$|_tor_|veto|_beleg$|_beleg_)")
F, W = [], []


def pruef(b, t):
    print(("  ok    " if b else "  FEHLER ") + t, flush=True)
    if not b: F.append(t)
    return b


# ---------------------------------------------------------------- Kettenstufen aus gesamtkette.py
def kette_stufen(pfad=os.path.join(H, "gesamtkette.py")):
    """{stufe: [(werkzeug, ok-Tupel, zeile)]} aller lauf(B, name, [cmd], ...)-Aufrufe; f-String-Teile als {}."""
    def name(n):
        if isinstance(n, ast.Constant): return n.value
        if isinstance(n, ast.JoinedStr): return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
        return None
    out = {}
    for c in ast.walk(ast.parse(open(pfad).read())):
        if not (isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "lauf" and len(c.args) >= 3): continue
        st = name(c.args[1]); wz = next((x.value for x in ast.walk(c.args[2]) if isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.startswith("tools/")), None)
        if not st: continue                                               # Name nicht im Quelltext (z. B. _st() der Parallelgruppe): Auftrag steht in ende_auftraege, unten
        ok = (0,)
        for k in c.keywords:
            if k.arg == "ok": ok = tuple(e.value for e in k.value.elts)
        out.setdefault(st, []).append((wz, ok, c.lineno))
    # 28.11.2026 (Merge Parallelgruppe): malplan/bestand_tor/konvergenz laufen ueber gesamtkette.ende_auftraege() -> dict(name=..., cmd=[...], ok=(...)) zaehlt wie lauf()
    for f in ast.walk(ast.parse(open(pfad).read())):
        if not (isinstance(f, ast.FunctionDef) and f.name == "ende_auftraege"): continue
        for c in ast.walk(f):
            if not (isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "dict"): continue
            kw = {k.arg: k.value for k in c.keywords}
            if not ("name" in kw and "cmd" in kw and isinstance(kw["name"], ast.Constant)): continue
            wz = next((x.value for x in ast.walk(kw["cmd"]) if isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.startswith("tools/")), None)
            ok = tuple(e.value for e in kw["ok"].elts) if "ok" in kw else (0,)
            out.setdefault(kw["name"].value, []).append((wz, ok, c.lineno))
    return out


def ist_tor(stufe, wz):
    return bool(wz and wz.endswith(".py") and TOR_WERKZEUG.search(os.path.basename(wz))) or bool(TOR_STUFE.search(stufe))


# ---------------------------------------------------------------- neue rote Proben
def probe_kamera_abdeckung(tmp):
    """Kamerakranz auf einer Halbebene -> rc 2 (Warnung); voller Kranz -> rc 0. Synthetische COLMAP-Binaerdateien (images.bin/points3D.bin)."""
    def schreiben(d, az_grad):
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "images.bin"), "wb") as f:
            f.write(struct.pack("<Q", len(az_grad)))
            for i, a in enumerate(az_grad):
                C = np.array([20 * np.cos(np.radians(a)), 20 * np.sin(np.radians(a)), 1.5 + 0.01 * (i % 3)])
                f.write(struct.pack("<i", i + 1) + struct.pack("<4d", 1, 0, 0, 0) + struct.pack("<3d", *(-C)) + struct.pack("<i", 1) + f"b{i}.jpg".encode() + b"\x00" + struct.pack("<Q", 0))
        with open(os.path.join(d, "points3D.bin"), "wb") as f:
            f.write(struct.pack("<Q", 1) + struct.pack("<Q", 1) + struct.pack("<3d", 0, 0, 0) + bytes(3) + struct.pack("<d", 0.5) + struct.pack("<Q", 0))
    halb, voll = os.path.join(tmp, "halb"), os.path.join(tmp, "voll")
    schreiben(halb, list(range(0, 180, 10))); schreiben(voll, list(range(0, 360, 20)))
    rc = lambda d: subprocess.run([sys.executable, "-I", os.path.join(H, "kamera_abdeckung.py"), d], capture_output=True, text=True).returncode
    r_h, r_v = rc(halb), rc(voll)
    pruef(r_h == 2, f"kamera_abdeckung ROTE PROBE: Kameras nur auf 0-170 Grad -> rc 2 (ist {r_h})")
    pruef(r_v == 0, f"kamera_abdeckung NULLKONTROLLE: voller Kranz (20-Grad-Schritte) -> rc 0 (ist {r_v})")


def probe_kette_insel(tmp):
    """Videoclip-Kette ohne Fremdstuetze (5 Bilder, je 0 Fremdpunkte) -> Insel-Kette (rc 3, 'ausschliessen'); gestuetzte Kette -> keine; Ankerquelle nur Hinweis."""
    import kette_insel_pruefen as K
    still = lambda t: None
    je_rot = {"clipA__vf_": [(f"clipA__vf_{i}", 200, 0) for i in range(5)], "eigen": [(f"IMG_{i}", 300, 120) for i in range(10)]}
    aus, gr, hw = K.inseln(je_rot, 0.05, 4, {"eigen"}, druck=still)
    pruef(gr == {"clipA__vf_": 5} and len(aus) == 5, f"kette_insel ROTE PROBE: 5 Clipbilder ohne Fremdstuetze -> Insel-Kette + 5 ausschliessen ({gr}, {len(aus)})")
    je_gut = {"clipA__vf_": [(f"clipA__vf_{i}", 200, 60) for i in range(5)], "eigen": je_rot["eigen"]}
    aus2, gr2, _ = K.inseln(je_gut, 0.05, 4, {"eigen"}, druck=still)
    pruef(not gr2 and not aus2, f"kette_insel NULLKONTROLLE: Clip mit 30 % Fremdpunkten -> keine Insel ({gr2}, {aus2})")
    aus3, gr3, hw3 = K.inseln({"eigen": [(f"IMG_{i}", 300, 0) for i in range(6)]}, 0.05, 4, {"eigen"}, druck=still)
    pruef(not gr3 and not aus3 and hw3 == {"eigen": 6}, "kette_insel: Ankerquelle 'eigen' ohne Fremdstuetze nur Hinweis, nie ausgeschlossen")
    pruef("return 3 if gruppen else 0" in open(os.path.join(H, "kette_insel_pruefen.py")).read(), "kette_insel: main gibt rc 3 genau bei Insel-Ketten")


def probe_kanten_wolke_veto(tmp):
    """Lage-Veto der Kantenstufe am ECHTEN Anwendungsweg (kantenstufe.wolke_veto_anwenden auf sweep.npz): 20 Kantenpunkte 5 m vor der Wand fallen weg,
    alle anderen Felder bleiben; ohne Verletzung bleibt die Datei bitgleich."""
    import kantenstufe as KS
    rng = np.random.default_rng(0)
    u, z = rng.uniform(-5, 5, 20000), rng.uniform(0, 10, 20000); Wo = np.c_[u, np.zeros_like(u) + rng.normal(0, 0.02, len(u)), z].astype(np.float32)
    wp = os.path.join(tmp, "wolke.npy"); np.save(wp, Wo)
    Pn = np.c_[rng.uniform(-4, 4, 300), rng.normal(0, 0.05, 300), rng.uniform(1, 9, 300)]; Pf = np.c_[rng.uniform(-4, 4, 20), np.full(20, -5.0), rng.uniform(1, 9, 20)]
    lo, hi = np.array([-8.0, -8.0, -2.0]), np.array([8.0, 8.0, 12.0])
    def sweep(P, pfad):
        np.savez(pfad, P=P.astype(np.float32), s=np.arange(len(P), dtype=np.float32), ref=np.arange(len(P)) % 7, kam=np.arange(12)); return pfad
    sw = sweep(np.r_[Pn, Pf], os.path.join(tmp, "sweep_rot.npz"))
    txt = KS.wolke_veto_anwenden(sw, wp, 1.5, lo, hi, "cpu"); Z = np.load(sw)
    pruef(len(Z["P"]) == 300 and float(np.abs(Z["P"][:, 1]).max()) < 1.0 and len(Z["s"]) == 300 and len(Z["ref"]) == 300 and len(Z["kam"]) == 12,
          f"kanten_wolke_veto ROTE PROBE: 20 Punkte 5 m vor der Wolke verworfen, P/s/ref gekuerzt, andere Felder unveraendert ({len(Z['P'])} Punkte; {txt})")
    sw0 = sweep(Pn, os.path.join(tmp, "sweep_gut.npz")); h0 = hashlib.sha256(open(sw0, "rb").read()).hexdigest()
    KS.wolke_veto_anwenden(sw0, wp, 1.5, lo, hi, "cpu")
    pruef(hashlib.sha256(open(sw0, "rb").read()).hexdigest() == h0, "kanten_wolke_veto NULLKONTROLLE: alle Punkte an der Wolke -> sweep.npz bitgleich")
    pruef("wolke_veto_anwenden(SW, a.wolke" in open(os.path.join(H, "kantenstufe.py")).read(), "kanten_wolke_veto: main wendet das Veto ueber wolke_veto_anwenden an")


def probe_lage_regel(tmp):
    """lage_proben.lage_bestanden: JEDES Lage-Tor kippt das Urteil allein (rc 3 -> nicht bestanden), alle 0 -> bestanden; Grundriss None besteht NICHT."""
    import lage_proben as LP
    alt = os.environ.pop("RCPARK_LOT_TOR", None)
    try:
        basis = dict(gps=0, grundriss=0, seiten_blick=0, lage_proben=0, lot=0)
        pruef(LP.lage_bestanden(basis), "lage_regel NULLKONTROLLE: alle Tore 0 -> bestanden")
        for k in basis: pruef(not LP.lage_bestanden(dict(basis, **{k: 3})), f"lage_regel ROTE PROBE: {k} = 3 allein -> NICHT bestanden")
        pruef(not LP.lage_bestanden(dict(basis, grundriss=None)), "lage_regel: Grundriss ohne Urteil (None) -> NICHT bestanden")
    finally:
        if alt is not None: os.environ["RCPARK_LOT_TOR"] = alt


def probe_foto_tor_bezug(tmp):
    """Foto-Tor gegen Bezug (synthetische Masken, kein echtes Foto): Modellkanten 9 px neben den Fotokanten -> 'schlechter' je Foto und gesamt (rc 3);
    gleicher Stand -> 'gleich' (Nullkontrolle)."""
    import foto_tor_bezug as FT
    Hh, Ww, ppm = 480, 640, 40.0
    fk = np.zeros((Hh, Ww), bool)
    for y in range(60, 420, 45): fk[y, 40:600] = True
    for x in range(40, 600, 55): fk[60:420, x] = True
    sil = np.zeros((Hh, Ww), bool); sil[50:430, 30:610] = True; occ = np.zeros((Hh, Ww), bool); lab = np.full((Hh, Ww), 3, np.uint8)
    b = dict(mk=fk.copy(), fk=fk, sil=sil, occ=occ, lab=lab, ppm=ppm)
    mk_n = np.roll(np.roll(fk, 9, axis=0), 9, axis=1); n = dict(mk=mk_n, fk=fk, sil=sil, occ=occ, lab=lab, ppm=ppm)
    e_rot, e_null = FT.vergleichen(b, n), FT.vergleichen(b, dict(b))
    pruef(e_rot.get("urteil") == "schlechter", f"foto_tor_bezug ROTE PROBE: Modellkanten 9 px versetzt -> 'schlechter' (ist {e_rot.get('urteil')}, diff {e_rot.get('diff')})")
    pruef(e_null.get("urteil") == "gleich", f"foto_tor_bezug NULLKONTROLLE: gleicher Stand -> 'gleich' (ist {e_null.get('urteil')})")
    g_rot = FT.gesamt({f"f{i}": e_rot for i in range(4)}); g_null = FT.gesamt({f"f{i}": e_null for i in range(4)})
    pruef(g_rot["urteil"] == "schlechter" and g_null["urteil"] == "gleich", f"foto_tor_bezug gesamt: 4 schlechtere Fotos -> schlechter, 4 gleiche -> gleich ({g_rot['urteil']}, {g_null['urteil']})")
    pruef("sys.exit(3 if u == \"schlechter\"" in open(os.path.join(H, "foto_tor_bezug.py")).read(), "foto_tor_bezug: Gesamturteil 'schlechter' = rc 3")


def probe_hoehen_tor(tmp):
    """HOEHEN-TOR (tools/hoehe_gegen_dom1.py) mit synthetischem DOM1 (Flachdach 20 m ueber Gelaende, 10 x 10 m): Modell 1 m zu hoch -> rc 3 + Bericht
    bestanden False; Modell passend -> rc 0; ohne DOM1-Kachel -> rc 0, aber Bericht 'kein_urteil' und Zeile 'HOEHEN-TOR OHNE URTEIL' (vorher still)."""
    import trimesh, importlib, io, contextlib
    import massstab_hoehe_tor as MH
    m0 = np.array([400000.0, 5300000.0])
    def fake(dach, mit_laser=True):
        m = types.ModuleType("dom1_kachel")
        def dom1_hoehe(E, N, art="dom1"):
            if not mit_laser: raise FileNotFoundError("keine DOM1-Kachel (Probe)")
            return dach if (abs(E - m0[0]) < 5 and abs(N - m0[1]) < 5) else 0.0
        m.dom1_hoehe = dom1_hoehe; return m
    def lauf(name, h_modell, mit_laser=True):
        od = os.path.join(tmp, "modelle", name); os.makedirs(od, exist_ok=True)
        trimesh.creation.box(extents=(10, 10, h_modell), transform=trimesh.transformations.translation_matrix((0, 0, h_modell / 2))).export(os.path.join(od, "m.stl"))
        json.dump(dict(rahmen=dict(mitte_utm=m0.tolist(), xhat_utm=[1, 0], yhat_utm=[0, 1], gelaende=0.0), stl=f"modelle/{name}/m.stl", stl_einheit_mm=False), open(os.path.join(od, "objekt.json"), "w"))
        alt_mod, alt_argv = sys.modules.get("dom1_kachel"), sys.argv
        sys.modules["dom1_kachel"] = fake(20.0, mit_laser); sys.argv = ["hoehe_gegen_dom1.py", os.path.join(od, "objekt.json"), "--radius", "9"]
        try:
            import hoehe_gegen_dom1 as HG; importlib.reload(HG)
            with contextlib.redirect_stdout(io.StringIO()) as o_: rc = HG.main()
        finally:
            sys.argv = alt_argv
            if alt_mod is None: sys.modules.pop("dom1_kachel", None)
            else: sys.modules["dom1_kachel"] = alt_mod
        p = os.path.join(od, "audit", "hoehe_gegen_dom1.json")
        return rc, (json.load(open(p)) if os.path.exists(p) else None), o_.getvalue(), os.path.join(od, "audit")
    rc_r, j_r, _, _ = lauf("hoch", 21.0)
    pruef(rc_r == 3 and j_r and j_r["bestanden"] is False and abs(j_r["median_modell_minus_laser_m"] - 1.0) < 0.15,
          f"hoehen_tor ROTE PROBE: Modell 1 m ueber dem Laser -> rc 3, bestanden False (rc {rc_r}, Median {j_r and j_r.get('median_modell_minus_laser_m')})")
    pruef(j_r and (j_r.get("grenze") or {}).get("urteil_ueber_tol") == "JA", f"hoehen_tor Grenzabstand: +1 m bei tol 0,5 eindeutig -> JA ({j_r and j_r.get('grenze')})")
    rc_g, j_g, _, _ = lauf("passt", 20.0)
    pruef(rc_g == 0 and j_g and j_g["bestanden"] is True, f"hoehen_tor NULLKONTROLLE: Modell = Laser -> rc 0, bestanden True (rc {rc_g})")
    rc_k, j_k, out_k, au_k = lauf("ohne_laser", 21.0, mit_laser=False)
    pruef(rc_k == 0 and j_k and j_k.get("bestanden") is None and j_k.get("urteil") == "kein_urteil" and "kein Urteil" in out_k,
          f"hoehen_tor ohne DOM1: kein Urteil steht im Bericht (bestanden None), nicht still (rc {rc_k}, Bericht {bool(j_k)})")
    pruef("HOEHEN-TOR OHNE URTEIL" in MH.ergebnis_zeile(au_k), "hoehen_tor ohne DOM1: Kettenzeile nennt 'HOEHEN-TOR OHNE URTEIL'")


def probe_tor_notizen(tmp):
    """25.11.2026 (Entscheidung Hauptsitzung): stille Urteile -> Notiz im Laufergebnis. gesamtkette.tor_urteil_notizen am ECHTEN Weg: zerfall 3 (nicht vereint),
    gps_seiten 3, kamera 2 -> je eine ROTE Notiz; lot/gps None -> 'OHNE URTEIL' (ok True, ohne_urteil); alles 0 -> keine Notiz; zerfall 3 bei vereinten Seitenmodellen
    -> nicht rot. kanten_veto_notiz: Bericht mit wolke_veto_ausgefallen -> rote Notiz 'WOLKEN-VETO AUSGEFALLEN', ohne -> keine; lage_bestanden bleibt unberuehrt."""
    import gesamtkette as G, lage_proben as LP, io, contextlib
    def lauf_(erg, **k):
        B = dict(schritte=[], _pfad=os.path.join(tmp, "bericht.json"))
        with contextlib.redirect_stdout(io.StringIO()): G.tor_urteil_notizen(B, erg, **k)
        return {e["stufe"]: e for e in B["schritte"]}
    basis = dict(gps=0, grundriss=0, seiten_blick=0, lage_proben=0, lot=0, kamera=0, zerfall=0, gps_seiten=0)
    pruef(lauf_(basis) == {}, "tor_notizen NULLKONTROLLE: alle Tore 0 -> keine Notiz")
    for k, v, st in (("zerfall", 3, "tor_zerfall_rot"), ("gps_seiten", 3, "tor_gps_seiten_rot"), ("kamera", 2, "tor_kamera_rot")):
        n_ = lauf_(dict(basis, **{k: v}))
        pruef(list(n_) == [st] and n_[st]["ok"] is False and bool(n_[st].get("fehler")), f"tor_notizen ROTE PROBE: {k} = {v} -> genau eine ROTE Notiz {st} mit Grund ({list(n_)})")
        pruef(LP.lage_bestanden(dict(basis, **{k: v})), f"tor_notizen: {k} = {v} aendert die Lage-Entscheidung NICHT (lage_bestanden bleibt True)")
    pruef(lauf_(dict(basis, zerfall=3), vereint=True) == {}, "tor_notizen: zerfall 3 bei vereinten Seitenmodellen (vereint.json) -> nicht rot")
    for k, st in (("lot", "tor_lot_ohne_urteil"), ("gps", "tor_gps_ohne_urteil")):
        n_ = lauf_(dict(basis, **{k: None}))
        pruef(list(n_) == [st] and n_[st]["ok"] is True and n_[st].get("ohne_urteil") is True and "OHNE URTEIL" in n_[st].get("hinweis", ""),
              f"tor_notizen: {k} None -> Notiz {st} 'OHNE URTEIL' (nicht rot) ({list(n_)})")
    src = open(os.path.join(H, "gesamtkette.py")).read()
    pruef('" - OHNE URTEIL: " + ", ".join(ohne_u)' in src and 'if e.get("ohne_urteil")]' in src, "tor_notizen: Ergebniszeile nennt 'OHNE URTEIL: <Stufen>'")
    kd = os.path.join(tmp, "kanten"); os.makedirs(kd)
    for aus, soll in ((True, ["kanten_wolke_veto"]), (False, [])):
        json.dump(dict(wolke_veto="ausgefallen (RuntimeError: x) - Kanten ohne Veto" if aus else "12 von 300 verworfen", **({"wolke_veto_ausgefallen": True} if aus else {})),
                  open(os.path.join(kd, "kanten_bericht.json"), "w"))
        B = dict(schritte=[], _pfad=os.path.join(tmp, "bericht.json"))
        with contextlib.redirect_stdout(io.StringIO()): G.kanten_veto_notiz(B, kd, None)
        ist = [e["stufe"] for e in B["schritte"] if e["ok"] is False and "WOLKEN-VETO AUSGEFALLEN" in e.get("fehler", "")]
        pruef(ist == soll, f"kanten_wolke_veto {'ROTE PROBE: Veto-Ausnahme -> rote Notiz WOLKEN-VETO AUSGEFALLEN' if aus else 'NULLKONTROLLE: Veto gelaufen -> keine Notiz'} ({ist})")


# 25.11.2026: diese Tore waren still (rotes rc / kein Urteil ohne Leser) - seit der Entscheidung der Hauptsitzung MUESSEN sie Leser haben, ohne 'still'-Begruendung
LESER_PFLICHT = ("tor_zerfall{}", "tor_gps_seiten{}", "tor_kamera{}", "tor_lot{}", "tor_gps{}", "kanten_wolke_veto")


PROBEN = dict(kamera_abdeckung=probe_kamera_abdeckung, kette_insel=probe_kette_insel, kanten_wolke_veto=probe_kanten_wolke_veto,
              lage_regel=probe_lage_regel, foto_tor_bezug=probe_foto_tor_bezug, hoehen_tor=probe_hoehen_tor, tor_notizen=probe_tor_notizen)


def main():
    inv = json.load(open(INV)); T = inv["tore"]; by = {}
    for e in T: by.setdefault(e["stufe"], []).append(e)
    pruef(all(len(v) == 1 for v in by.values()), "Inventar: jede Stufe genau einmal")
    st = kette_stufen()
    # A: jede Tor-Stufe der Kette im Inventar
    tor_st = sorted(s for s, v in st.items() if any(ist_tor(s, wz) for wz, _, _ in v))
    fehlt = [f"{s} ({st[s][0][0]}, Zeile {st[s][0][2]})" for s in tor_st if s not in by]
    pruef(not fehlt, f"A {len(tor_st)} Tor-/Veto-Stufen in gesamtkette.py, alle im Inventar" + (f" - OHNE Eintrag/Wirkprobe: {fehlt}" if fehlt else ""))
    # B: ok-Tupel/Werkzeug = Stand der Kette
    for e in T:
        if e.get("ok") is None: continue
        v = st.get(e["stufe"])
        if not pruef(bool(v), f"B {e['stufe']}: Stufe steht in gesamtkette.py"): continue
        oks = {tuple(sorted(ok)) for wz, ok, _ in v if wz == e["werkzeug"]}
        pruef(oks == {tuple(sorted(e["ok"]))}, f"B {e['stufe']}: ok-Tupel {e['ok']} und Werkzeug {e['werkzeug']} wie in der Kette ({[(wz, ok, z) for wz, ok, z in v]})")
    # C/D: rotes rc im ok-Tupel braucht Leser oder Begruendung; Leser stehen im Code
    for e in T:
        rot_im_ok = sorted(set(e.get("rot_rc") or []) & set(e.get("ok") or []))
        if rot_im_ok:
            pruef(bool(e.get("leser")) or bool(e.get("still")), f"C {e['stufe']}: rotes rc {rot_im_ok} liegt im ok-Tupel - Leser oder 'still'-Begruendung vorhanden")
        if e.get("still"): W.append(f"{e['stufe']}: {e['still']}")
        for datei, text in e.get("leser") or []:
            p = os.path.join(ROOT, datei)
            pruef(os.path.exists(p) and text in open(p).read(), f"D {e['stufe']}: Leser steht noch in {datei}: '{text[:70]}'")
    # G (25.11.2026): frueher stille Tore haben Leser, keine 'still'-Begruendung (Leser-Text aus dem Code entfernt -> D rot; Leser aus dem Inventar entfernt -> G rot)
    for st_ in LESER_PFLICHT:
        e = (by.get(st_) or [{}])[0]
        pruef(bool(e.get("leser")) and not e.get("still"), f"G {st_}: Leser vorhanden ({len(e.get('leser') or [])}), keine still-Begruendung")
    # E: Proben existieren und nennen das Werkzeug
    benutzt = set()
    for e in T:
        pruef(bool(e.get("probe")), f"E {e['stufe']}: mindestens eine Probe")
        stamm = os.path.splitext(os.path.basename(e["werkzeug"]))[0]; namen = [stamm] + list(e.get("probe_nennt") or [])      # probe_nennt: Werkzeug, das das Veto ANWENDET
        for pr in e.get("probe") or []:
            if pr.startswith("tools/test_tor_wirkung.py::"):
                n = pr.split("::", 1)[1]; benutzt.add(n); pruef(n in PROBEN, f"E {e['stufe']}: Probe {n} in test_tor_wirkung.py")
            else:
                p = os.path.join(ROOT, pr)
                pruef(os.path.exists(p) and (stamm == "gesamtkette" or any(n_ in open(p).read() for n_ in namen)), f"E {e['stufe']}: {pr} existiert und nennt {'/'.join(namen)}")
    pruef(benutzt == set(PROBEN), f"E jede Probe dieses Tests gehoert zu einem Inventar-Eintrag ({sorted(set(PROBEN) - benutzt)})")
    # F: neue rote Proben
    with tempfile.TemporaryDirectory(prefix="tor_wirkung_") as tmp:
        for n, fn in PROBEN.items():
            d = os.path.join(tmp, n); os.makedirs(d)
            try: fn(d)
            except Exception as ex: pruef(False, f"F Probe {n} abgestuerzt: {type(ex).__name__}: {str(ex)[:200]}")
    for w in W: print("  WARNUNG (bekannt still): " + w[:220])
    if "--liste" in sys.argv:
        ohne = [e["stufe"] for e in T if not e.get("probe_vorher")]
        print(f"INVENTAR: {len(T)} Eintraege ({sum(e.get('ok') is not None for e in T)} Kettenstufen per lauf(), {sum(e.get('ok') is None for e in T)} Regeln/Vetos im Code); "
              f"vorher ohne wirksame rote Probe: {len(ohne)} ({', '.join(ohne)}); bekannt still: {len(W)}")
    print("FEHLER:", len(F)); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
