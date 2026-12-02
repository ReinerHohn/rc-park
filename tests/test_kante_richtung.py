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

def main():
    fehler = []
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
    # Fenster-Laibung links (Loch in Wand): Richtung 'rechts' misst die verschobene Laibung, Vorzeichen Modell minus Foto
    for dx in (-0.05, +0.05, +0.10):
        rw = fenster_szene((2.0, 3.0, 1.0, 2.0), (2.0 + dx, 3.0, 1.0, 2.0))
        v = rw["je_richtung"]["rechts"]["d_m"]
        if v is None or abs(v - dx) > TOL: fehler.append(f"Fenster-Laibung links dx={dx:+.2f}: erwartet {dx:+.3f}, gemessen {v}")
    print("\n".join(fehler) if fehler else "OK je Kantenrichtung (Band, Kreis, Giebel, kein Urteil bei Unsicherheit)")
    return 1 if fehler else 0

if __name__ == "__main__":
    sys.exit(main())
