"""Synthetischer Eichtest je Kantenrichtung (02.12.2026, Nutzer: Synthetik als Eichung, Fix 'je Richtung').
Szene: Wand Z=10 m, Lochkamera f=1500 px, Kalibrierung 0, Foto = Wahrheit, Modell = bekannt verschoben.
Prueft tools/kante_signiert.messen(..)['je_richtung'] gegen die bekannte Verschiebung (Toleranz 1 cm).
Farbfuge (gemalter Streifen ohne Geometrie): kein Urteil durch die Streifenpruefung (seit 02.12. abgefangen)."""
import os, sys
import numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import kante_signiert as KS

F = 1500.0; CX, CY = 800.0, 600.0; W, H = 1600, 1200; Z0 = 10.0
TOL = 0.01

def proj(P):
    xn, yn = P[:, 0] / P[:, 2], -P[:, 1] / P[:, 2]
    return np.stack([F * xn + CX, F * yn + CY], 1)

def maske_poly(px):
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [np.round(px * 16).astype(np.int32)], 1, lineType=cv2.LINE_AA, shift=4)
    return m.astype(bool)

def rechteck(X0, X1, Y0, Y1, n=400):
    t = np.linspace(0, 1, n)
    return np.vstack([np.stack([X0 + (X1 - X0) * t, np.full(n, Y0), np.full(n, Z0)], 1),
                      np.stack([X0 + (X1 - X0) * t, np.full(n, Y1), np.full(n, Z0)], 1),
                      np.stack([np.full(n, X0), Y0 + (Y1 - Y0) * t, np.full(n, Z0)], 1),
                      np.stack([np.full(n, X1), Y0 + (Y1 - Y0) * t, np.full(n, Z0)], 1)])

def kreis(cx, cy, r, n=720):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a), np.full(n, Z0)], 1)

def szene(wahr_welt, modell_welt, kontrast=80, streifen=None, seed=11):
    rng = np.random.default_rng(seed)
    mw = maske_poly(proj(wahr_welt))
    g = np.full((H, W), 120.0); g[mw] += kontrast
    if streifen is not None: g[maske_poly(proj(streifen))] = 200.0
    g = np.clip(cv2.GaussianBlur(g, (0, 0), 1.0) + rng.normal(0, 3.0, (H, W)), 0, 255).astype(np.uint8)
    mm = maske_poly(proj(modell_welt))
    td = np.where(mm, Z0, 0.0).astype(np.float32); md = np.where(mm, Z0, 12.0).astype(np.float32)
    return KS.messen(g, mm, mm, td, md, F, punkte=False)

def je(r):
    return {k: v["d_m"] for k, v in r["je_richtung"].items()} if r and "je_richtung" in r else None

def pruef(name, ist, soll, fehler):
    if soll is None:
        if ist is not None: fehler.append(f"{name}: erwartet kein Urteil, bekam {ist}")
        return
    if ist is None or abs(ist - soll) > TOL:
        fehler.append(f"{name}: erwartet {soll:+.3f} m, gemessen {ist}")


def fenster_szene(oeff_wahr, oeff_modell, seed=9):
    rng = np.random.default_rng(seed)
    loch_w = maske_poly(proj(rechteck(*oeff_wahr)))
    g = np.full((H, W), 120.0); g[loch_w] = 40.0
    g = np.clip(cv2.GaussianBlur(g, (0, 0), 1.0) + rng.normal(0, 3.0, (H, W)), 0, 255).astype(np.uint8)
    wand = maske_poly(proj(rechteck(-4.0, 4.0, 0.5, 3.0)))
    loch_m = maske_poly(proj(rechteck(*oeff_modell)))
    teil = wand & ~loch_m
    td = np.where(teil, Z0, 0.0).astype(np.float32); md = np.where(teil, Z0, 12.0).astype(np.float32)
    return KS.messen(g, teil, teil, td, md, F, punkte=False)

def profil_szene(s, textur=True, seed=4):
    """03.12.2026 PROFILIERTES TEIL (echter Einpflanz-Test Schwabentor: V3 dicht profiliert, modell_grenzen kappte das Suchfenster an 82 % der
    Laterne-Aussenpunkte auf p50 6,5 statt 19,8 px; eingepflanzte 0,10 m blieben unsichtbar, die Messung nahm Steintextur nahe der Modellkante).
    Band 2 x 1 m mit Leiste (0,06 m hoch, 5 cm vor der Wand) an der Oberkante; Foto: Band 2,00 m hoch; Modell: Oberkante samt Leiste um s verschoben
    (s > 0 = Modell zu gross). Textur = Steinkoernung (Gradienten 4-10 Grauwerte/px) auf Band und Leiste, Himmel glatt."""
    rng = np.random.default_rng(seed)
    def masken(top):
        band = maske_poly(proj(rechteck(2.0, 4.0, 1.0, top))); leiste = maske_poly(proj(rechteck(2.0, 4.0, top - 0.06, top)))
        return band, leiste
    bw, lw = masken(2.0)
    g = np.full((H, W), 200.0); g[bw] = 110.0; g[lw] = 150.0
    g = cv2.GaussianBlur(g, (0, 0), 1.0)
    if textur:
        t_ = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 1.5); t_ *= 14.0 / max(float(t_.std()), 1e-6)
        g = np.where(cv2.dilate(bw.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0, g + t_, g)
    g = np.clip(g + rng.normal(0, 2.0, (H, W)), 0, 255).astype(np.uint8)
    bm, lm = masken(2.0 + s)
    td = np.where(bm, np.where(lm, Z0 - 0.05, Z0), 0.0).astype(np.float32); md = np.where(bm, td, 12.0).astype(np.float32)
    return KS.messen(g, bm, bm, td, md, F, punkte=False)


def aussen_szene(s, seed=6):
    """03.12.2026 AUSSEN-FELDER: Band 2 x 1 m (Oberkante im Modell um s verschoben) mit Kasten 5 cm davor (y 1,2-1,6, richtig im Modell). Die Kasten-
    Oberkante ist eine INNERE Tiefenkante mit Normale 'oben' und bewegt sich nicht -> je_richtung d_m mischt beide, d_m_aussen nur die Silhouette."""
    rng = np.random.default_rng(seed)
    bw = maske_poly(proj(rechteck(2.0, 4.0, 1.0, 2.0))); kw = maske_poly(proj(rechteck(2.0, 4.0, 1.2, 1.6)))
    g = np.full((H, W), 200.0); g[bw] = 110.0; g[kw] = 60.0
    g = np.clip(cv2.GaussianBlur(g, (0, 0), 1.0) + rng.normal(0, 2.0, (H, W)), 0, 255).astype(np.uint8)
    bm = maske_poly(proj(rechteck(2.0, 4.0, 1.0, 2.0 + s))); km = maske_poly(proj(rechteck(2.0, 4.0, 1.2, 1.6)))
    td = np.where(bm, np.where(km, Z0 - 0.05, Z0), 0.0).astype(np.float32); md = np.where(bm, td, 12.0).astype(np.float32)
    return KS.messen(g, bm, bm, td, md, F, punkte=False)


def main():
    fehler = []
    # 03.12.2026 AUSSEN-FELDER (Einpflanz-Test fair): d_m_aussen/_roh/n_aussen nur aus der Silhouette; d_m unveraendert (mischt die Innenkante)
    stumpf = []
    for s in (+0.10, -0.10):
        ob = (aussen_szene(s) or {}).get("je_richtung", {}).get("oben", {})
        va = ob.get("d_m_aussen")
        if va is None or abs(va - s) > TOL or ob.get("d_m_aussen_roh") != va:
            fehler.append(f"Aussen-Feld Band {s:+.2f} mit Innenkasten: d_m_aussen {va} (roh {ob.get('d_m_aussen_roh')}) statt {s:+.3f}")
        if not (0 < (ob.get("n_aussen") or 0) < ob.get("n", 0)): fehler.append(f"Aussen-Feld: n_aussen {ob.get('n_aussen')} nicht echt kleiner als n {ob.get('n')}")
        stumpf.append(ob.get("d_m") is not None and abs(ob["d_m"] - s) <= TOL)
    if all(stumpf): fehler.append("Aussen-Feld ROTE PROBE: d_m (mit Innenkante) trifft in beiden Faellen - Szene stumpf")   # s=-0,10: d_m ~0 (Innenkante gewinnt)
    # 03.12.2026 PROFIL (Einpflanz-Test echt): naechste Modellkante 0,06 m innen -> modell_grenzen kappt das Suchfenster nach innen auf 0,03 m.
    # Richtig und zu klein: harte Pruefung. Modell 0,10 m zu GROSS: BEKANNTE SCHWAECHE (Fotokante liegt hinter der halben Kantenteilung -> n 0,
    # kein Urteil); Kantenmuster-Versuch (Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md, 'Ursache Mitwandern') verworfen.
    # Mit Textur zaehlt d_m_roh (die Streifenpruefung verwirft Steinkoernung ohnehin, bekannte Schwachstelle S2 - hier geht es nur um die Kantenlage).
    for s in (+0.10, 0.0, -0.10):
        for tx in (True, False):
            ob = (profil_szene(s, textur=tx) or {}).get("je_richtung", {}).get("oben", {})
            v = ob.get("d_m_roh" if tx else "d_m")
            gut = v is not None and abs(v - s) <= TOL
            if s > 0:
                if v is not None and not gut: fehler.append(f"Profil Modell {s:+.2f} Textur {tx}: FALSCHE ZAHL {v} statt {s:+.3f} oder kein Urteil")
                print(f"{'SCHWAECHE BEHOBEN' if gut else 'BEKANNTE SCHWAECHE'}: Profil (Leiste 0,06 m innen) Modell {s:+.2f} zu gross, Textur {tx}: oben {v} (n {ob.get('n')})")
            elif not gut:
                fehler.append(f"Profil (Leiste 0,06 m) Modell {s:+.2f} Textur {tx}: oben erwartet {s:+.3f} m, gemessen {v} (n {ob.get('n')})")
    band = (2.0, 4.0, 1.0, 2.0)
    for s in (-0.10, +0.05, +0.10):            # obere Kante verschoben (Foto), Modell fest
        r = szene(rechteck(band[0], band[1], band[2], band[3] + s), rechteck(*band), kontrast=80)
        j = je(r)
        pruef(f"Band oben s={s:+.2f}", j["oben"], -s, fehler)
        pruef(f"Band unten s={s:+.2f} (unveraendert)", j["unten"], 0.0, fehler)
    r = szene(kreis(2.5, 1.5, 1.0), kreis(2.5, 1.5, 1.05))   # Kreis, Radius +5 cm: alle Richtungen gleich
    j = je(r)
    for k in ("oben", "unten", "links", "rechts"):
        if j[k] is not None: pruef(f"Kreis {k} r+5cm", j[k], 0.05, fehler)
    for k in ("oben", "unten", "links", "rechts"):
        if j[k] is None: fehler.append(f"Kreis {k}: kein Urteil bei sauberem Kreis")
    # Giebel: Spitze um +10 cm -> Schenkel wandern um 0,033 m (Normalenkomponente), Basis 0
    basis = [(2.0, 2.5), (4.0, 2.5), (3.0, 3.6)]
    gw = np.array([[x, y, Z0] for x, y in basis]); gm = np.array([[x, y, Z0] for x, y in [(2.0, 2.5), (4.0, 2.5), (3.0, 3.7)]])
    gw_dicht = np.vstack([np.linspace(gw[i], gw[(i + 1) % 3], 200) for i in range(3)])
    gm_dicht = np.vstack([np.linspace(gm[i], gm[(i + 1) % 3], 200) for i in range(3)])
    r = szene(gw_dicht, gm_dicht)
    j = je(r)
    if j["oben"] is None: fehler.append("Giebel oben: kein Urteil")
    elif abs(j["oben"]) < 0.005: fehler.append(f"Giebel oben: Schenkel-Verschiebung nicht gesehen ({j['oben']})")
    # Unsicherheit: schwacher Kontrast -> eine Zahl nur mit genug Randpunkten (sonst None); nie eine Zahl aus wenigen Punkten
    r = szene(rechteck(*band[:2], band[2], band[3]), rechteck(*band[:2], band[2], band[3]), kontrast=8)
    for k, v in r["je_richtung"].items():
        if v["d_m"] is not None and v["n"] < KS.JE_RICHTUNG_MIN: fehler.append(f"{k}: Zahl bei n={v['n']} < Mindestpunkte")
        if v["d_m"] is None and v["n"] >= KS.JE_RICHTUNG_MIN: fehler.append(f"{k}: kein Urteil trotz n={v['n']}")
    # Farbfuge ohne Geometrie: KEINE Zahl in der Richtung oben (Streifenpruefung), Stufenkante bleibt messbar
    rf = szene(rechteck(*band), rechteck(*band), kontrast=0, streifen=rechteck(2.0, 4.0, 2.10, 2.16))
    if rf["je_richtung"]["oben"]["d_m"] is not None: fehler.append(f"Farbfuge: Zahl {rf['je_richtung']['oben']['d_m']} statt kein Urteil")
    if rf["je_richtung"]["oben"]["streifen_anteil"] < 0.5: fehler.append("Farbfuge: Streifenpruefung schlaegt nicht an")
    # Zonenurteil ueber mehrere Fotos (Umstellung urteil(): Richtungsurteil maszgeblich)
    import kante_signiert as _KS
    def zone(sh):
        return {f"f{i}": szene(rechteck(2.0, 4.0, 1.0, 2.0 + sh), rechteck(*band), seed=sd) for i, sd in enumerate((1, 2, 3, 4, 5))}
    for sh, soll in ((-0.10, "zu gross"), (0.0, "passt"), (+0.10, "zu klein")):
        u = _KS.urteil(zone(sh)).get("urteil")
        if u != soll: fehler.append(f"Zonenurteil Band {sh:+.2f}: erwartet {soll}, bekam {u}")
    uf = _KS.urteil({f"f{i}": szene(rechteck(2.0, 4.0, 1.0, 2.0), rechteck(2.0, 4.0, 1.0, 2.0), kontrast=0, streifen=rechteck(2.0, 4.0, 2.10, 2.16), seed=s) for i, s in enumerate((1, 2, 3, 4, 5))})
    # 02.12. nachmittags: Band ohne jeden Kontrast = Modellkante ohne Fotokante -> 'kante fehlt' (Hinweis ohne Zahl) ist ebenso richtig wie 'kein Urteil';
    # verboten ist nur eine ZAHL (vorher 'zu klein' -0,099 m durch die Farbfuge)
    if uf.get("urteil") not in ("kein Urteil", "kante fehlt") or uf.get("d_m") is not None:
        fehler.append(f"Zonenurteil Farbfuge: erwartet kein Urteil/kante fehlt ohne Zahl, bekam {uf.get('urteil')} ({uf.get('d_m')})")
    # 03.12.2026 GROB-DANN-FEIN GROESSE (Schleife grob-Modus SCHLEIFE_D 0,2/0,3: Standard 0/12, Fotokante ausserhalb R_M -> 'kein Urteil'):
    # Band-Oberkante im Foto 0,30 m tiefer/hoeher als im Modell -> Zonenurteil 'zu gross'/'zu klein' mit d ~ +-0,30 (grob_richtung, Toleranz 2 cm).
    # Gegenproben: richtiges Modell -> nie ein grobes Urteil; unsichtbare eigene Kante + dunkle Fuge 0,25 m innen (Linie, keine Stufe) -> kein Befund.
    for sh, soll in ((-0.30, "zu gross"), (+0.30, "zu klein"), (-0.20, "zu gross")):
        ug = _KS.urteil(zone(sh)); jo = (ug.get("je_richtung_urteil") or {}).get("oben") or {}
        if ug.get("urteil") != soll or abs(abs(ug.get("d_m") or 0) - abs(sh)) > 0.02:
            fehler.append(f"GROB Zonenurteil Band {sh:+.2f}: erwartet {soll} {-sh:+.2f}, bekam {ug.get('urteil')} {ug.get('d_m')} (oben {jo.get('urteil')} {jo.get('d_m')})")
    # ... und rundum verschoben (eng in KEINEM Foto eine Kante, messen() gab bisher nur d_m None ohne je_richtung zurueck): Scheibe r 0,5 gegen 0,8 m
    for rw, rm, soll in ((0.5, 0.8, "zu gross"), (0.8, 0.5, "zu klein")):
        uk = _KS.urteil({f"f{i}": szene(kreis(2.5, 1.5, rw), kreis(2.5, 1.5, rm), seed=sd) for i, sd in enumerate((1, 2, 3, 4, 5))})
        if uk.get("urteil") != soll or abs(abs(uk.get("d_m") or 0) - 0.30) > 0.02:
            fehler.append(f"GROB Scheibe Foto r {rw} Modell r {rm}: erwartet {soll} {rm - rw:+.2f}, bekam {uk.get('urteil')} {uk.get('d_m')}")
    u0 = _KS.urteil(zone(0.0))
    if any((v or {}).get("grob") for v in (u0.get("je_richtung_urteil") or {}).values()): fehler.append(f"GROB am richtigen Modell: {u0.get('je_richtung_urteil')}")
    def fugen_zone():
        out = {}
        for i, sd in enumerate((1, 2, 3, 4, 5)):
            rng = np.random.default_rng(sd); mw = maske_poly(proj(rechteck(*band))); fu = maske_poly(proj(rechteck(2.0, 4.0, 1.73, 1.75)))
            g = np.full((H, W), 120.0); g[mw] += 2.0; g[fu] = 70.0
            g = np.clip(cv2.GaussianBlur(g, (0, 0), 1.0) + rng.normal(0, 3.0, (H, W)), 0, 255).astype(np.uint8)
            mm = maske_poly(proj(rechteck(*band))); td = np.where(mm, Z0, 0.0).astype(np.float32); md = np.where(mm, Z0, 12.0).astype(np.float32)
            out[f"f{i}"] = KS.messen(g, mm, mm, td, md, F, punkte=False)
        return out
    uf2 = _KS.urteil(fugen_zone())
    if uf2.get("urteil") in ("zu gross", "zu klein"): fehler.append(f"GROB Fuge 0,25 m innen bei unsichtbarer Kante: Befund {uf2.get('urteil')} {uf2.get('d_m')} statt kein Urteil")
    # 03.12.2026 SAUM VOR NACHBARTEIL (echte V3-Nullkontrolle dv_r12g_pod, ortsteine_f03~u-33w-1z299 'zu klein' -0,22 in 10 Fotos): das Zonenteil zeigt am
    # Rand nur einen 2-3 px schmalen Streifen, direkt dahinter (nach innen) liegt ein ANDERES Modellteil gleich nah oder davor (Gurtgesims); die gemessene
    # Kante ist die Kante dieses Verbunds. 0,24 m darueber endet im Foto das dunkle Sandsteinband (Material, ohne Stufe im richtigen Modell) = staerkste
    # Kante im weiten Fenster -> grob 'zu klein'. Richtiges Modell inkl. Nachbarteil -> KEIN Befund. Gegenprobe: dasselbe Band als EIGENES breites Teil
    # (sichtbare Flaeche >> Druckmass) mit Fotoband 0,24 m hoeher bleibt ein grober Befund 'zu klein'.
    def saum_zone(art):
        out = {}
        for i, sd in enumerate((1, 2, 3, 4, 5)):
            rng = np.random.default_rng(sd)
            g = np.full((H, W), 170.0); g[maske_poly(proj(rechteck(2.0, 4.0, 1.0, 1.48)))] = 60.0      # Foto: Sandsteinband bis 1,48 (Kante nur Material)
            g = np.clip(cv2.GaussianBlur(g, (0, 0), 1.0) + rng.normal(0, 3.0, (H, W)), 0, 255).astype(np.uint8)
            nb = maske_poly(proj(rechteck(2.0, 4.0, 1.0, 1.22))); st = maske_poly(proj(rechteck(2.0, 4.0, 1.22, 1.24))) & ~nb
            wand = maske_poly(proj(rechteck(-4.0, 8.0, -2.0, 5.0)))
            if art == "daneben":      # Nachbarteil (Gesims) direkt unter dem 2-cm-Streifen des Zonenteils, gleiche Tiefe 9,8; Wand 10 dahinter
                fin = vis = st; td = np.where(st, 9.8, np.inf).astype(np.float32)
                md = np.where(nb | st, 9.8, np.where(wand, 10.0, np.inf)).astype(np.float32)
            elif art == "dahinter":   # Zonenteil 10,0 reicht hinter das Gesims (9,8) hinunter, sichtbar nur der Streifen; Wand 10,2
                fin = nb | st; vis = st; td = np.where(fin, 10.0, np.inf).astype(np.float32)
                md = np.where(nb, 9.8, np.where(st, 10.0, np.where(wand, 10.2, np.inf))).astype(np.float32)
            else:                     # 'eigen': Band 1,0..1,24 ist das Zonenteil selbst (breit sichtbar) -> echter grober Fehler
                fin = vis = nb | st; td = np.where(fin, 9.8, np.inf).astype(np.float32)
                md = np.where(fin, 9.8, np.where(wand, 10.0, np.inf)).astype(np.float32)
            out[f"f{i}"] = KS.messen(g, fin, vis, td, md, F, punkte=False)
        return out
    for art in ("daneben", "dahinter"):
        us = _KS.urteil(saum_zone(art))
        if us.get("urteil") in ("zu gross", "zu klein"):
            fehler.append(f"SAUM vor Nachbarteil ({art}): Befund {us.get('urteil')} {us.get('d_m')} am richtigen Modell statt kein Befund")
    ue = _KS.urteil(saum_zone("eigen"))
    if ue.get("urteil") != "zu klein" or abs(abs(ue.get("d_m") or 0) - 0.24) > 0.02:
        fehler.append(f"SAUM Gegenprobe eigenes Band 0,24 m zu niedrig: erwartet zu klein -0,24, bekam {ue.get('urteil')} {ue.get('d_m')}")
    # Fenster-Laibung links (Loch in Wand): Richtung 'rechts' misst die verschobene Laibung, Vorzeichen Modell minus Foto
    for dx in (-0.05, +0.05, +0.10):
        rw = fenster_szene((2.0, 3.0, 1.0, 2.0), (2.0 + dx, 3.0, 1.0, 2.0))
        v = rw["je_richtung"]["rechts"]["d_m"]
        if v is None or abs(v - dx) > TOL: fehler.append(f"Fenster-Laibung links dx={dx:+.2f}: erwartet {dx:+.3f}, gemessen {v}")
    # 03.12.2026 LAUFZEIT: streifen_verdacht ohne Python-Schleife == alte Schleife (RCPARK_STREIFEN_SCHLEIFE=1), Punkt fuer Punkt, mit und ohne Modell;
    # Szenen Farbfuge (viele Verdachtspunkte), Band mit Fuge + starkes Rauschen (viele Spitzen je Profil). ROTE PROBE: Mindestabstand 3 -> 2 px aendert etwas.
    def streifen_beide(g, mm, td, md, mit_modell):
        ys, xs, ny, nx, _ = KS.rand_punkte(mm, mm, td, md)
        r_px = 6.0; mo = (md, mm, Z0 / F) if mit_modell else None
        os.environ["RCPARK_STREIFEN_SCHLEIFE"] = "1"
        try: alt = KS.streifen_verdacht(g, ys, xs, ny, nx, r_px, modell=mo)
        finally: os.environ.pop("RCPARK_STREIFEN_SCHLEIFE", None)
        return alt, KS.streifen_verdacht(g, ys, xs, ny, nx, r_px, modell=mo)
    rng_ = np.random.default_rng(5); n_v = n_p = 0; rot_v = None
    for nm_, (wahr, mod, kon, st, rr) in {"farbfuge": (rechteck(*band), rechteck(*band), 0, rechteck(2.0, 4.0, 2.10, 2.16), (3.0,)),
                                           "band_fuge": (rechteck(*band), rechteck(2.0, 4.0, 1.0, 2.05), 60, rechteck(2.0, 4.0, 1.93, 1.97), (3.0, 25.0))}.items():
        mw = maske_poly(proj(wahr)); g = np.full((H, W), 120.0); g[mw] += kon
        if st is not None: g[maske_poly(proj(st))] = 200.0
        for rausch in rr:
            gg = np.clip(cv2.GaussianBlur(g, (0, 0), 1.0) + rng_.normal(0, rausch, (H, W)), 0, 255).astype(np.uint8)
            mm = maske_poly(proj(mod)); td = np.where(mm, Z0, 0.0).astype(np.float32); md = np.where(mm, Z0, 12.0).astype(np.float32)
            for mit in (False, True):
                a_, b_ = streifen_beide(gg, mm, td, md, mit); n_p += len(a_); n_v += int(a_.sum())
                if not np.array_equal(a_, b_): fehler.append(f"streifen_verdacht {nm_} rausch {rausch} modell {mit}: ohne Schleife != Schleife ({int((a_ != b_).sum())} von {len(a_)})")
                if nm_ == "band_fuge" and rausch == 25.0 and mit:
                    m0 = KS.STREIFEN_MIN_ABST_PX; KS.STREIFEN_MIN_ABST_PX = 2.0
                    try: rot_v = KS.streifen_verdacht(gg, *KS.rand_punkte(mm, mm, td, md)[:4], 6.0, modell=(md, mm, Z0 / F))
                    finally: KS.STREIFEN_MIN_ABST_PX = m0
                    if np.array_equal(rot_v, b_): fehler.append("streifen_verdacht ROTE PROBE: Mindestabstand 2 px aendert nichts (Vergleich stumpf)")
    if n_v == 0 or n_v == n_p: fehler.append(f"streifen_verdacht Vergleich ohne Trennschaerfe ({n_v} Verdacht von {n_p})")
    print(f"streifen_verdacht: ohne Schleife == Schleife an {n_p} Randpunkten ({n_v} Verdacht)")
    # 03.12.2026: d_m_frei = Median nur der Punkte ohne Streifenverdacht (nahe echte Fotos: Anteil 0,6-0,98 -> ganze Richtung fiel aus); d_m bleibt None
    rng_ = np.random.default_rng(0); dd = rng_.normal(2.0, 0.3, 100); dd[:50] = -5.0; st_ = np.zeros(100, bool); st_[:50] = True
    rr = KS.je_richtung(dd, np.ones(100, bool), np.full(100, -1.0), np.zeros(100), 0.01, st_)["oben"]
    if not (rr["d_m"] is None and rr.get("n_frei") == 50 and abs((rr.get("d_m_frei") or 9) - 0.02) < 0.005 and rr.get("d_m_roh") is not None):
        fehler.append(f"FEHLER d_m_frei/d_m_roh: {rr}")
    print("\n".join(fehler) if fehler else "OK je Kantenrichtung (Band, Kreis, Giebel, kein Urteil bei Unsicherheit, d_m_frei)")
    return 1 if fehler else 0

if __name__ == "__main__":
    sys.exit(main())
