"""Realismus-Eichung der Synthetik an der Realitaet (02.12.2026, Nutzer: "Synthetiktests an der Realitaet testen ... in der Realitaet merken, was in der
Synthetik noch fehlt, so zurueckspielen und so eine richtige Verbesserungsloop bauen").

IDEE: An einem (weitgehend) RICHTIGEN Modell sind die Messwerte der Kantenmessung reine Stoerung. Dieselben Kennzahlen werden gemessen
  echt   : V3 im Pruefsatz (teil_fotoform-Bericht mess_v3_a.json, Feld 'groesse' je Zone und Foto = kante_signiert.messen),
  synth  : richtige Modelle im Simulator (tests/synth_szene.py), glatt und mit Mauerwerk.
Ist die Synthetik in einer Kennzahl deutlich sauberer als die Realitaet (p90 synth < LUECKE_FAKTOR x p90 echt), fehlt ihr ein Phaenomen
-> Eintrag 'Synthetik-Luecke' (Kennzahl, Zahlen) -> Simulator ergaenzen, bis die Kennzahl passt -> erst dann Methode aendern (beide Welten gruen).
ANNAHME: V3 ist nicht fehlerfrei (Nutzer: V3 nicht Wahrheit) - echte Kennzahlen sind eine OBERGRENZE der Stoerung; der Pruefsatz zaehlt V3-Meldungen
trotzdem als Falschmeldung (Coordinator 29.11.).

Kennzahlen je Foto und Zone (alle in Pixeln, damit Massstab-unabhaengig):
  richtung_px : |Median-Versatz je Kantenrichtung| / m_je_px       (Grundlage Richtungsurteil)
  stueck_px   : |Versatz schlechtestes Kantenstueck| / m_je_px      (Grundlage Stueckurteil, 02.12. an echten Fotos 5 Fehlalarme)
  form_c_px   : |Formwert c| je Foto                                (Grundlage Formurteil, Tuermchen c -12..+20 px)
Aufruf: python synth_realismus.py [mess_v3_a.json] [--aus J]  -> Exit 0 (immer; Bericht), Luecken stehen im Bericht."""
import sys, os, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import synth_szene as S
import synth_3d_befund as B
import kante_signiert as KS
import rueckprojektion as RP

ECHT_STANDARD = "/media/oem/rcdaten/tmp/synth_echt_0212/dv_r3k/mess_v3_a.json"
LUECKE_FAKTOR = 0.5
KENN = ("richtung_px", "stueck_px", "form_c_px", "richtung_rest_px", "streifen_anteil", "aussen_ohne_kante", "unten_px", "oben_px")
# 03.12.2026 Runde 11 unten_px / oben_px (VORZEICHEN je Richtung, d_m_roh sonst d_m, + = Fotokante INNEN): echt V3 (dv_r3f_pod) unten p50 +0,7 px
# (34 % > +2 px), oben -1,9 px (50 % < -2 px). Ursache der echten 'zu gross'-Falschmeldungen (ortsteine_f00 rechts, 1123_153335): beschattete
# Unterseite + beschatteter Grund gleich dunkel -> Kante hell/dunkel INNEN gewinnt. Synthetik ohne Schatten (|n.L|) hat dafuer keinen Grund.
# 03.12.2026 aussen_ohne_kante (Anteil Aussenrandpunkte ohne Fotokante im Fenster, n_rand >= 100): echt V3 p50 0,47 / p90 0,84 (46 % > 0,5) - Laterne
# ov_0035: Modellumriss > 0,15 m neben der Kuppel, Aussenkanten im Himmel ohne Gegenstueck -> Einpflanzung 0,10 m unsichtbar (Einpflanz-Test echt 0/4).
# 03.12.2026 streifen_anteil (Anteil Randpunkte je Kantenrichtung mit Fugen-/Streifenverdacht, n >= 20): echt V3 p50 0,23, 42 % > 0,3; Mauerwerk
# Fuge 35 an der Mehrteil-Fassade 0,40 / 58 %, Fuge 20 0,23 / 39 % -> Synthetik-Luecke 'zu viele Fugen an Bauteilkanten' (Vorhersage-Lauf 2/12 Treffer)
STEIN_GEEICHT = dict(S.STEIN, fuge_dunkel=20.0)
# Welten der Synthetik (Schleife: jede gefundene Luecke = ein Phaenomen mehr): (Name, Textur, Kamera-Lagefehler Std [Grad])
# Runde 1 (02.12.): Mauerwerk erklaert stueck_px + form_c_px; Runde 2: richtung_px 1 px gegen echt 7 px -> Kamera-Lagefehler
# Runde 3: richtung_rest_px (nach Abzug des Medians je Foto+Richtung ueber die Zonen) echt 1,17 px, Lage 0,25 nur 0,27 -> Streuung echt nur zur Haelfte
#   Kamera-artig; Runde 4: Bautoleranz je Teil (synth_szene.bautoleranz) + kleinerer Lagefehler. Welt = (Name, Textur, Lage Grad, Toleranz m)
WELTEN = [("synth glatt", None, 0.0, 0.0), ("synth Mauerwerk", True, 0.0, 0.0), ("synth Mauerwerk+Lage 0,25", True, 0.25, 0.0),
          ("synth Mauerwerk+Lage 0,1+Tol 0,02", True, 0.1, 0.02), ("synth Mauerwerk+Lage 0,1+Tol 0,04", True, 0.1, 0.04),
          ("synth Mauerwerk+Lage 0,15+Tol 0,03", True, 0.15, 0.03)]
# Runde 5 (Kalibrierung): Brennweitenfehler der Modellkamera. Einzelkameras (jedes Foto eigene f, Std 1,2 % wie Schwabentor-SfM) gegen
# gemeinsame kalibrierte Kamera (EIN Fehler fuer alle Fotos, 0,3 %). Welt = (Name, Textur, Lage, Toleranz, f_rel)
WELTEN_FUGE = [("geeicht Fuge 35 (Runde 4)", True, 0.1, 0.02), ("Fuge 20 + Lage 0,1 + Tol 0,02", STEIN_GEEICHT, 0.1, 0.02),
               ("Fuge 20 + Lage 0,15 + Tol 0,02", STEIN_GEEICHT, 0.15, 0.02), ("Fuge 20 + Lage 0,1 + Tol 0,03", STEIN_GEEICHT, 0.1, 0.03)]
# 03.12. Runde 9: aussen_ohne_kante echt p50 0,54 / p90 0,91, alle bisherigen Welten 0,14 / 0,22 -> Modell-Wahrheit-Abweichung zu klein (Laterne ov_0035
# > 0,15 m daneben). Welten mit groesserer Bautoleranz (Form) bzw. Lage (Pose) suchen den Abstand, ohne die anderen Kennzahlen zu verlieren.
STEIN_EINHEIT = dict(STEIN_GEEICHT, einheit=6.0); STEIN_EINHEIT15 = dict(STEIN_GEEICHT, einheit=15.0)
WELTEN_MATERIAL = [("Fuge 20 + Lage 0,1 + Tol 0,02 (Teilfarben)", STEIN_GEEICHT, 0.1, 0.02), ("EIN Material +-6", STEIN_EINHEIT, 0.1, 0.02),
                   ("EIN Material +-15", STEIN_EINHEIT15, 0.1, 0.02), ("EIN Material +-6 + Tol 0,05", STEIN_EINHEIT, 0.1, 0.05)]
WELTEN_AUSSEN = [("Fuge 20 + Lage 0,1 + Tol 0,05", STEIN_GEEICHT, 0.1, 0.05), ("Fuge 20 + Lage 0,1 + Tol 0,10", STEIN_GEEICHT, 0.1, 0.10),
                 ("Fuge 20 + Lage 0,4 + Tol 0,02", STEIN_GEEICHT, 0.4, 0.02), ("Fuge 20 + Lage 0,3 + Tol 0,05", STEIN_GEEICHT, 0.3, 0.05)]
# 03.12. Runde 11: Schlagschatten (synth_szene SCHATTEN, Licht links oben vorn) und Standpunkte UNTER dem Teil (echte Fotos von der Strasse, Zonen 18-38 m
# hoch). Textur-Schluessel 'schatten' (bool) und 'hoehe' (m unter dem Blickziel) wie 'einheit'.
WELTEN_SCHATTEN = [("EIN Material +-6", STEIN_EINHEIT, 0.1, 0.02), ("EIN Material +-6 + Schatten", dict(STEIN_EINHEIT, schatten=True), 0.1, 0.02),
                   ("EIN Material +-6 + von unten 5 m", dict(STEIN_EINHEIT, hoehe=5.0), 0.1, 0.02),
                   ("EIN Material +-6 + Schatten + von unten 5 m", dict(STEIN_EINHEIT, schatten=True, hoehe=5.0), 0.1, 0.02)]
WELTEN_KAMERA = [("geeicht (f exakt)", True, 0.1, 0.02, 0.0), ("geeicht + f je Foto 1,2 %", True, 0.1, 0.02, 0.012),
                 ("geeicht + f gemeinsam 0,3 %", True, 0.1, 0.02, [0.003]), ("geeicht + f gemeinsam 1 %", True, 0.1, 0.02, [0.01])]


def kennzahlen(g):
    """g = kante_signiert.messen-Ergebnis eines Fotos -> {kennzahl: [werte]}."""
    out = {k: [] for k in KENN}
    if not isinstance(g, dict) or not g.get("m_je_px"): return out
    m = float(g["m_je_px"])
    for r in (g.get("je_richtung") or {}).values():
        if isinstance(r, dict) and r.get("d_m") is not None: out["richtung_px"].append(abs(r["d_m"]) / m)
    for r in (g.get("je_richtung_stueck") or {}).values():
        if isinstance(r, dict) and r.get("d_m") is not None: out["stueck_px"].append(abs(r["d_m"]) / m)
    if g.get("form_c_px") is not None: out["form_c_px"].append(abs(float(g["form_c_px"])))
    for r in (g.get("je_richtung") or {}).values():
        if isinstance(r, dict) and (r.get("n") or 0) >= 20 and r.get("streifen_anteil") is not None: out["streifen_anteil"].append(float(r["streifen_anteil"]))
    if g.get("aussen_ohne_kante") is not None and (g.get("n_rand") or 0) >= 100: out["aussen_ohne_kante"].append(float(g["aussen_ohne_kante"]))
    for r in ("unten", "oben"):
        x = (g.get("je_richtung") or {}).get(r)
        v = None if not isinstance(x, dict) else (x.get("d_m_roh") if x.get("d_m_roh") is not None else x.get("d_m"))
        if v is not None: out[r + "_px"].append(float(v) / m)
    return out


def rest(gruppen):
    """gruppen {(foto, richtung): [d_px je Zone]} -> |d - Median der Gruppe| (nur Gruppen mit >= 2 Zonen): Streuung, die NICHT je Foto gemeinsam ist."""
    return [abs(x - float(np.median(v))) for v in gruppen.values() if len(v) >= 2 for x in v]


def sammeln(liste, foto_von=None):
    """liste [messen-Ergebnis], foto_von [Foto-Schluessel je Eintrag] (fuer richtung_rest_px)."""
    out = {k: [] for k in KENN}; gr = {}
    for i, g in enumerate(liste):
        for k, v in kennzahlen(g).items(): out[k] += v
        if foto_von is not None and isinstance(g, dict) and g.get("m_je_px"):
            for r, x in (g.get("je_richtung") or {}).items():
                if isinstance(x, dict) and x.get("d_m") is not None: gr.setdefault((foto_von[i], r), []).append(x["d_m"] / g["m_je_px"])
    out["richtung_rest_px"] = rest(gr)
    return out


def echt(pfad):
    T = json.load(open(pfad))["teile"]
    E = [(f, v.get("groesse")) for e in T.values() for f, v in e.items() if isinstance(v, dict)]
    return sammeln([g for _, g in E], [f for f, _ in E])


def szenen():
    """Richtige Modelle (Foto-Szene == Modell-Szene bis auf die Stoerungen der Welt): (Name, Polygone, gemessene Teile, Blickziel); 5 Standpunkte.
    Mehrere Teile je Szene, damit je Foto mehrere Zonen da sind (richtung_rest_px, Nullniveau wie rueckprojektion)."""
    ring = B.kuppel_poly(1.3, 160, 160, "ring", z=B.Z0 + 3.0, x0=0.2, x1=2.8)
    yield "kuppel", B.kuppel_poly(1.0, 160, 220, "kuppel") + ring, ("kuppel", "ring"), (1.5, 2.0, B.Z0)
    yield "fenster", B.fenster(0.35), ("wand", "laibung", "glas"), (0.0, 0.0, B.Z0)
    yield "gewaende", B.fenster(0.35, gewaende=0.10), ("gewaende", "wand", "laibung", "glas"), (0.0, 0.0, B.Z0)
    yield "bogen", B.fenster(0.35, bogen=40), ("wand", "laibung", "glas"), (0.0, 0.3, B.Z0)


def befund(u):
    """Wie rueckprojektion.bauteil: 'zu klein'/'zu gross' nur ab dem Druck-Mindestmass (DRUCK_MIN_M = 0,8 mm H0 = 7 cm), sonst 'unter Druckmass'."""
    v = u.get("urteil")
    if v in ("zu klein", "zu gross") and abs(u.get("d_m") or 0.0) < RP.DRUCK_MIN_M: return "unter Druckmass (" + v + ")"
    return v


def wahr_m(P, Q, teil):
    """Wahre Abweichung eines Teils durch die Bautoleranz: groesster Kantenversatz der Huellbox (+ = Foto groesser = Modell zu klein)."""
    a = np.concatenate([p["P"] for p in P if p["teil"] == teil]); b = np.concatenate([p["P"] for p in Q if p["teil"] == teil])
    d = [a[:, 1].min() - b[:, 1].min(), b[:, 1].max() - a[:, 1].max(), a[:, 0].min() - b[:, 0].min(), b[:, 0].max() - a[:, 0].max()]
    return float(max(d, key=abs))


def einordnen(v, d_m, w):
    """Meldung gegen die Wahrheit: 'richtig' (wahre Abweichung >= Druckmass, gleiches Vorzeichen), 'Grenzfall' (wahr >= halbes Druckmass), sonst 'FALSCH'."""
    if v not in ("zu klein", "zu gross"): return None
    if abs(w) >= RP.DRUCK_MIN_M and (w > 0) == (v == "zu klein"): return "richtig"
    if abs(w) >= 0.5 * RP.DRUCK_MIN_M: return "Grenzfall"
    return "FALSCH"


def synth(textur, staende=B.STAND5, pose_grad=0.0, tol_m=0.0, f_rel=0.0):
    gs, fv, urt = [], [], {}
    for name, P, teile, ziel in szenen():
        fp = S.bautoleranz(P, tol_m, seed=sum(map(ord, name))) if tol_m else P
        if isinstance(textur, dict) and textur.get("einheit") is not None: fp = S.einheitlich(fp, streu=textur["einheit"], seed=sum(map(ord, name)))   # Runde 9
        fp = (S.mit_textur(fp, textur=textur) if isinstance(textur, dict) else S.mit_textur(fp, nur=None if textur is True else textur)) if textur else fp
        for teil in teile:
            if teil == "glas": continue                                  # Glas ist Hintergrund (Fensterloch), keine Bauteilkante
            je = {}
            sch = isinstance(textur, dict) and bool(textur.get("schatten")); hy = -float(textur.get("hoehe") or 0.0) if isinstance(textur, dict) else 0.0
            for i, X in enumerate(staende):
                kam = S.Kamera(C=(X, hy, 0.0), ziel=ziel); kw = dict(schatten=True) if sch else {}
                g = S.messen(fp, P, kam, teil, seed=i, pose_grad=pose_grad, f_rel=f_rel, ziel_abstand=float(np.linalg.norm(np.subtract(ziel, (X, hy, 0.0)))), **kw); je[f"f{i}"] = g; gs.append(g); fv.append(f"{name}_f{i}")
            alt = KS.STUECK_BEFUND
            try:
                KS.STUECK_BEFUND = False; u0 = KS.urteil({f: g for f, g in je.items() if g})
                KS.STUECK_BEFUND = True; u1 = KS.urteil({f: g for f, g in je.items() if g})
            finally:
                KS.STUECK_BEFUND = alt
            w = wahr_m(P, fp, teil) if tol_m else 0.0; b0, b1 = befund(u0), befund(u1)
            urt[f"{name}:{teil}"] = dict(standard=b0, stueck_befund=b1, d_m=u0.get("d_m"), wahr_m=round(w, 4),
                                         einordnung=einordnen(b0, u0.get("d_m"), w), einordnung_stueck=einordnen(b1, u1.get("d_m"), w))
    return sammeln(gs, fv), urt


def q(v, p):
    return round(float(np.percentile(v, p)), 2) if len(v) else None


def main(argv):
    aus = argv[argv.index("--aus") + 1] if "--aus" in argv else None
    pfad = next((a for a in argv if a.endswith(".json") and not a.startswith("--") and a != aus), ECHT_STANDARD)
    E = echt(pfad)
    welten = {"echt (V3)": E}
    urteile = {}
    for lab, tx, pg, tol, *fr in (WELTEN_KAMERA if "--kamera" in argv else WELTEN_SCHATTEN if "--schatten" in argv else WELTEN_FUGE if "--fuge" in argv else WELTEN_AUSSEN if "--aussen" in argv else WELTEN_MATERIAL if "--material" in argv else WELTEN):
        welten[lab], urteile[lab] = synth(tx, pose_grad=pg, tol_m=tol, f_rel=fr[0] if fr else 0.0)
    bericht = dict(echt_quelle=pfad, kennzahlen={}, luecken=[], urteile_richtige_modelle=urteile)
    print(f"REALISMUS-EICHUNG (echt: {pfad})")
    for k in KENN:
        z = {w: dict(n=len(v[k]), p50=q(v[k], 50), p90=q(v[k], 90)) for w, v in welten.items()}
        bericht["kennzahlen"][k] = z
        print(f"  {k}: " + " | ".join(f"{w} n={d['n']} p50={d['p50']} p90={d['p90']}" for w, d in z.items()))
        pe = z["echt (V3)"]["p90"]
        for w in [w[0] for w in (WELTEN_KAMERA if "--kamera" in argv else WELTEN_SCHATTEN if "--schatten" in argv else WELTEN_FUGE if "--fuge" in argv else WELTEN_AUSSEN if "--aussen" in argv else WELTEN_MATERIAL if "--material" in argv else WELTEN)]:
            ps = z[w]["p90"]
            if pe and ps is not None and ps < LUECKE_FAKTOR * pe:
                bericht["luecken"].append(dict(kennzahl=k, welt=w, p90_synth=ps, p90_echt=pe))
    print("  Meldungen gegen die Wahrheit (Modell bis auf Bautoleranz richtig; FALSCH = wahr < halbes Druckmass; Standard | Stueckurteil als Befund):")
    for w, u in urteile.items():
        f0 = {k: (v["einordnung"], v["d_m"], v["wahr_m"]) for k, v in u.items() if v["einordnung"]}
        f1 = sum(1 for v in u.values() if v["einordnung_stueck"] == "FALSCH")
        print(f"    {w}: FALSCH {sum(1 for x in f0.values() if x[0] == 'FALSCH')}/{len(u)} {f0} | Stueck FALSCH {f1}/{len(u)}")
    bericht["fehlalarme"] = {w: {k: v for k, v in u.items()} for w, u in urteile.items()}
    print("SYNTHETIK-LUECKEN (p90 synth < %.1f x p90 echt):" % LUECKE_FAKTOR)
    for l in bericht["luecken"]: print(f"    {l['welt']}: {l['kennzahl']} synth {l['p90_synth']} px gegen echt {l['p90_echt']} px")
    if not bericht["luecken"]: print("    keine")
    if aus: json.dump(bericht, open(aus, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
