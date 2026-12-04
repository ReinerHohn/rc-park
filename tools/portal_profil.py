#!/usr/bin/env python3
"""portal_profil.py - PORTAL MIT PROFIL (Gewaende mit Fase/Stufe, lichte Oeffnung, Sturz) und OEFFNUNGS-VORDERKANTEN aus TRIANGULIERTEN Fotokanten
(04.12.2026, Befund TOR55 Tuer f04: Portal im Modell nur flacher Rechteckrahmen, Kettenstufe 'bauplan_portal_profil' nach bauplan_gewaende_vorderseite).
Synonyme: Portalprofil, Gewaendeprofil, Fase, Kehle, Profilstufe, lichte Weite, Werksteinportal, Tuerportal, Sandsteinportal, Oeffnungs-Vorderkante, Putzpunkt.

Anlass (Foto 113536/114112/113426, Schwabentor Treppenturm): Rechtecktuer in profiliertem Sandsteinportal - aussen ebenes Gewaendeband, innen eine Fase bis
zur lichten Oeffnung, dahinter das Tuerblatt im Falz. Das Modell hatte das Portal als flachen Rahmen auf der Zylinder-Abwicklung (Tiefen RELATIV zum Kreis,
dessen Scheitel 0,15-0,2 m vor den Fotokanten liegt). Hier alles absolut im Fassadenrahmen (u, w), je Kante aus >= 3 Fotos von >= 3 Standpunkten.

METHODE (KERNMETHODE, nur Fotogradienten + SfM-Kameras ueber tools/foto_suche.py - dort nichts geaendert; keine Wolke/LoD2/DOM1):
 1. Je Gewaendeseite (links/rechts) ein Suchstreifen von der Gewaende-Aussenkante (Umriss) - SUCH_RAND bis zur Lochkante + SUCH_RAND, Hoehe Z_ANTEIL der
    Lochhoehe (ohne Sturz/Schwelle); Sturz entsprechend waagerecht ueber der Lochmitte. foto_suche.sweep (Tiefen W_BEREICH) -> ALLE Kandidaten (lokale Maxima
    in (Lage, w)) -> foto_suche.linie_messen trianguliert JEDEN Kandidaten (Scheinkanten des Parallaxen-Filters laufen bei Stufen < 0,15 m auf dieselbe Kante
    zusammen und fallen beim Zusammenfassen weg). Gueltig: gemessen, >= MIN_FOTOS Fotos, >= MIN_STANDPUNKTE Standpunkte, Tiefe trianguliert (SE_w <= SE_W_MAX).
 2. profil_waehlen (Bauart-Baustein 'Portal mit Profil', bauart_kanten.portal_kanten): LOCH = Kantenpaar links/rechts HINTER der Vorderseite (w <= Vorderseite
    - Druckmindestmass), beide gleich tief (+-FRONT_TOL), meiste Fotos; FASE = innerste Kante je Seite in der Ebene der Vorderseite (+-FRONT_TOL), mindestens
    Druckmindestmass ausserhalb der Lochkante und innerhalb der Aussenkante. Sturz: Lochoberkante = waagrechte Kante in der Lochtiefe (+-FRONT_TOL), Fasen-
    oberkante = waagrechte Vorderkante darueber; fehlt sie, gilt die Bauart 'umlaufendes Profil' (Fasenbreite der Gewaende, im Eintrag als Baustein-Regel).
    Ohne beide Seiten / ohne Lochpaar: kein Profil (Grund im Bericht) - nichts erfunden.
 3. VORDERKANTEN-PUNKTE (fuer tools/rund_aus_umriss.py, Lage des Rundkoerpers aus Fotokanten): die gemessenen Gewaende-Aussenkanten und je kleiner Oeffnung
    (Schlitz) die vier Lochkanten (Median der triangulierten Tiefen = Wandflaeche am Loch) -> audit/fotokanten_punkte.json (Weltpunkte x, y, z).
Ausgabe: fenster_auto.json, Eintrag.gewaende.profil = dict(stufen [{rolle fase|loch, u0, u1, z1, w}], seiten, sturz, gestalt_quelle) (bauteile.loch_gewaende_spaet
baut Fase + lichte Oeffnung, und das ebene Portal geht dann vor der Zylinder-Abwicklung); Bericht <aus>/portal_profil.json; audit/fotokanten_punkte.json.
Aufruf: tools/py tools/portal_profil.py <fenster_auto.json> <objekt.json> [--daten D] [--nur f04] [--aus ordner]
rc 0 = mindestens ein Profil oder Punkt gemessen, 3 = nichts gemessen (nichts geaendert), 1 = Absturz. Test: tools/test_portal_profil.py (synthetisch).
Verwandt: tools/gewaende_vorderseite.py (Vorderseite aus den Aussenkanten), tools/loch_gewaende.py (Loch/Gewaende-Umriss aus dem Wandbild), tools/foto_suche.py
(Sweep/Triangulation), tools/bauteile.py (portal_profil_schnitt, loch_gewaende_spaet), tools/bauart_kanten.py (portal_kanten).
"""
import os, sys, json, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
if HIER not in sys.path: sys.path.insert(0, HIER)

FRONT_TOL = 0.06          # m: Kante liegt in der Ebene der Portal-Vorderseite (= gewaende_vorderseite.VORDER_TOL, 2 x Kantentoleranz) (Register: Klasse B)
SE_W_MAX = 0.02           # m: nur Kanten mit TRIANGULIERTER Tiefe (Standardfehler <= 2 cm); Sweep-Tiefe (5-cm-Raster) loest 7-cm-Stufen nicht auf (Register: Klasse B)
MIN_STANDPUNKTE = 3       # >= 3 verschiedene Standpunkte je Kante (V3-Rezept B1, foto_suche.standpunkte) (Register: Klasse A)
SUCH_RAND = 0.15          # m: Suchstreifen je Gewaendeseite reicht so weit ueber Aussen- und Lochkante hinaus (Wandbild-Loch f04 lag 7 cm neben der Fotokante) (Register: Klasse B)
Z_ANTEIL = (0.25, 0.85)   # Hoehenbereich der Seitenkanten als Anteil der Lochhoehe (ohne Schwelle unten und Sturz/Bogenanfang oben) (Register: Klasse B)
W_BEREICH = (-0.45, 0.30) # m: Sweep-Tiefen relativ zur Fassadenebene (Tuerblatt im Falz bis ~0,4 m, Portal-/Putzvorstand bis 0,3 m) (Register: Klasse B)
KLEIN_RAND = 0.15         # m: Zone um eine kleine Oeffnung (Schlitz) fuer ihre Vorderkanten (Register: Klasse B)
KANTE_FANG = 0.06         # m: eine Schlitz-Lochkante gehoert zur gemessenen Kante, wenn sie so nahe an der Wandbild-Lochkante liegt (Register: Klasse B)


def druck_min():
    return float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0


def gueltige_kanten(kanten, sweep_tiefe=False):
    """Messzeilen [dict(lage, w, se_w, n_fotos, standpunkte, urteil)] -> nur triangulierte, mehrfach belegte; doppelte (gleiche Lage +-2 cm UND Tiefe +-5 cm =
    dieselbe Kante aus mehreren Sweep-Kandidaten) zusammengefasst (meiste Fotos bleibt). sweep_tiefe: auch Kanten, deren Tiefe nur der Sweep bestimmt (waagrechte
    Sturzkanten: die Fotos stehen alle unten/vorn, die Tiefe ist dort nicht triangulierbar; foto_suche.linie_messen 'Tiefe aus dem Sweep')."""
    import foto_suche as FS
    tri = lambda k: k.get("se_w") is not None and float(k["se_w"]) <= SE_W_MAX
    g = [k for k in kanten if k.get("urteil") == "gemessen" and (tri(k) or (sweep_tiefe and str(k.get("modus") or "").startswith("Tiefe aus dem Sweep")))
         and int(k.get("n_fotos") or 0) >= FS.MIN_FOTOS and int(k.get("standpunkte") or 0) >= MIN_STANDPUNKTE]
    out = []
    for k in sorted(g, key=lambda k: -int(k["n_fotos"])):
        if any(abs(k["lage"] - q["lage"]) <= 2 * FS.TOL_M and abs(k["w"] - q["w"]) <= FS.DW_M for q in out): continue
        out.append(k)
    return sorted(out, key=lambda k: k["lage"])


def profil_waehlen(links, rechts, oben, front, loch, aussen, dmin=None):
    """Baustein 'Portal mit Profil' aus gueltigen Kanten (gueltige_kanten) je Seite. front = w der Portal-Vorderseite; loch = dict(u0, u1, z0, z1) (Wandbild);
    aussen = (u_links, u_rechts) der Gewaende-Aussenkanten. -> dict(stufen, seiten, sturz) oder dict(grund)."""
    dmin = druck_min() if dmin is None else dmin
    mitte = 0.5 * (float(loch["u0"]) + float(loch["u1"])); ua, ub = float(aussen[0]), float(aussen[1])
    tief = lambda k: k["w"] <= front - dmin
    L = [k for k in links if tief(k) and ua + dmin <= k["lage"] < mitte]; R = [k for k in rechts if tief(k) and mitte < k["lage"] <= ub - dmin]
    paare = [(l, r) for l in L for r in R if abs(l["w"] - r["w"]) <= FRONT_TOL and r["lage"] - l["lage"] >= 2 * dmin]
    if not paare: return dict(grund=f"kein Lochkanten-Paar gleicher Tiefe hinter der Vorderseite {front:+.3f} (links {len(L)}, rechts {len(R)} tiefe Kanten)")
    lk, rk = max(paare, key=lambda p: (p[0]["n_fotos"] + p[1]["n_fotos"], -abs(p[0]["lage"] - float(loch["u0"])) - abs(p[1]["lage"] - float(loch["u1"]))))
    w_loch = 0.5 * (lk["w"] + rk["w"])
    vorn = lambda k: abs(k["w"] - front) <= FRONT_TOL
    fl = [k for k in links if vorn(k) and ua + dmin <= k["lage"] <= lk["lage"] - dmin]; fr = [k for k in rechts if vorn(k) and rk["lage"] + dmin <= k["lage"] <= ub - dmin]
    if not fl or not fr: return dict(grund=f"Fasenkante in der Vorderseite fehlt (links {len(fl)}, rechts {len(fr)}) - Loch {lk['lage']:.3f}..{rk['lage']:.3f} w {w_loch:+.3f}",
                                    loch=dict(u0=lk["lage"], u1=rk["lage"], w=round(w_loch, 3)))
    fk_l = max(fl, key=lambda k: k["lage"]); fk_r = min(fr, key=lambda k: k["lage"])
    breite = 0.5 * ((lk["lage"] - fk_l["lage"]) + (fk_r["lage"] - rk["lage"]))
    # Sturz: Lochoberkante in der Lochtiefe, Fasenoberkante in der Vorderseite darueber
    z_mitte = 0.5 * (float(loch["z0"]) + float(loch["z1"]))
    zo = [k for k in oben if abs(k["w"] - w_loch) <= FRONT_TOL and k["lage"] > z_mitte]
    z_loch = max(zo, key=lambda k: (k["n_fotos"], -abs(k["lage"] - float(loch["z1"]))))["lage"] if zo else float(loch["z1"])
    zf = [k for k in oben if vorn(k) and z_loch + dmin <= k["lage"] <= z_loch + 2 * breite + dmin]
    if zf: z_fase = min(zf, key=lambda k: k["lage"])["lage"]; q_sturz = "Fotokante (waagrecht, trianguliert)"
    else: z_fase = z_loch + breite; q_sturz = f"Bauart-Baustein 'umlaufendes Profil': Fasenbreite der Gewaende {breite:.3f} m (keine waagrechte Vorderkante im Sturz gemessen)"
    stufen = [dict(rolle="fase", u0=round(fk_l["lage"], 3), u1=round(fk_r["lage"], 3), z1=round(z_fase, 3), w=round(0.5 * (fk_l["w"] + fk_r["w"]), 3)),
              dict(rolle="loch", u0=round(lk["lage"], 3), u1=round(rk["lage"], 3), z1=round(z_loch, 3), w=round(w_loch, 3))]
    return dict(stufen=stufen, seiten=dict(links=dict(fase=fk_l, loch=lk), rechts=dict(fase=fk_r, loch=rk)),
                sturz=dict(z_loch=round(z_loch, 3), z_loch_quelle="Fotokante" if zo else "Wandbild-Loch (keine waagrechte Kante in Lochtiefe)", z_fase=round(z_fase, 3), quelle=q_sturz),
                fasenbreite=round(breite, 3), fasentiefe=round(stufen[0]["w"] - w_loch, 3))


# ------------------------------------------------------------------ GPU-Teil (foto_suche)
def kanten_messen(kams, bl, ml, F, u0, u1, z0, z1, art, bereich, n_fotos=16, w_bereich=W_BEREICH):
    """Alle Kanten (art 'senkrecht'|'waagerecht') im Kasten u0..u1 x z0..z1 der Fassade F, je Kandidat trianguliert. -> (zeilen, fotos)"""
    import foto_suche as FS, fotowahl as FW
    zone = FW.zone_fassade(F["o"], F["d"], F["n"], u0, u1, z0, z1, w0=w_bereich[0], w1=w_bereich[1], w_ref=0.0)
    R = FW.fotowahl(kams, zone, bl, ml, n_max=n_fotos); fotos = []
    for f in R["gewaehlt"]:
        b = bl(f)
        if b is None: continue
        try: fotos.append(FS.FotoGPU(kams[f], b, zone, FS.PX_M, ml(f) if ml else None))
        except ValueError: pass
    if len(fotos) < FS.MIN_FOTOS: return [], [f.name for f in fotos]
    e = dict(name="k", art=art, lage=0.5 * ((u0 + u1) if art == "senkrecht" else (z0 + z1)), bereich=list(bereich), w=0.0)
    S = FS.sweep(zone, fotos, [e]); kand, _ = FS.linien_kandidaten(S["F"]["k"], S["ws"], S["uu"] if art == "senkrecht" else S["zz"]); out = []
    for c in kand:
        m = FS.linie_messen(zone, fotos, e, c)
        C_ = [kams[f].C for f in (m.get("fotos") or [])]
        out.append(dict(kand_lage=round(c["lage"], 3), kand_w=round(c["w"], 3), c=c["c"], urteil=m.get("urteil"), lage=m.get("lage"), w=m.get("w"), se_m=m.get("se_m"),
                        se_w=m.get("se_w"), n_fotos=m.get("n_fotos"), standpunkte=FS.standpunkte(C_) if C_ else 0, modus=m.get("modus"), fotos=m.get("fotos") or []))
    return out, [f.name for f in fotos]


def umriss_breite(um, z):
    """Gewaende-Umriss [[u, z], ..] -> (u_min, u_max) seiner Schnittpunkte mit der Hoehe z (Aussenkanten der Gewaende auf dieser Hoehe); None ohne Schnitt."""
    xs = []
    for (a0, b0), (a1, b1) in zip(um, um[1:] + um[:1]):
        if (b0 - z) * (b1 - z) <= 0 and b0 != b1: xs.append(a0 + (a1 - a0) * (z - b0) / (b1 - b0))
    return (min(xs), max(xs)) if xs else None


def welt(F, u, w, z):
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); p = o + u * d + w * n
    return [round(float(p[0]), 4), round(float(p[1]), 4), round(float(z), 3)]


def portal_messen(e, F, kams, bl, ml):
    """Eintrag mit loch + gewaende.umriss -> Bericht; schreibt e['gewaende']['profil'] (oder entfernt ein altes) -> (bericht, punkte)."""
    import gestalt_quelle as GQ
    Lh = e["loch"]; G = e.get("gewaende") or {}; vs = G.get("vorderseite") or {}
    h = float(Lh["z1"]) - float(Lh["z0"]); zb = (float(Lh["z0"]) + Z_ANTEIL[0] * h, float(Lh["z0"]) + Z_ANTEIL[1] * h)
    br_ = [umriss_breite([list(map(float, p)) for p in G["umriss"]], z) for z in np.linspace(zb[0], zb[1], 7)]; br_ = [b for b in br_ if b]
    if not br_: return dict(zone=[round(float(e[k]), 3) for k in ("u0", "u1", "z0", "z1")], urteil="kein Profil: Umriss schneidet die Seitenhoehen nicht"), []
    ua, ub = float(np.median([b[0] for b in br_])), float(np.median([b[1] for b in br_]))           # Aussenkanten der Gewaende auf Hoehe der Seiten (Ohren/Sturz nicht)
    ber = {}; roh = {}
    roh["links"], f_l = kanten_messen(kams, bl, ml, F, ua - SUCH_RAND, float(Lh["u0"]) + SUCH_RAND, float(Lh["z0"]), float(Lh["z1"]), "senkrecht", zb)
    roh["rechts"], f_r = kanten_messen(kams, bl, ml, F, float(Lh["u1"]) - SUCH_RAND, ub + SUCH_RAND, float(Lh["z0"]), float(Lh["z1"]), "senkrecht", zb)
    bu = 0.5 * (float(Lh["u1"]) - float(Lh["u0"]))
    zo_ = max(p[1] for p in G["umriss"])
    roh["oben"], f_o = kanten_messen(kams, bl, ml, F, float(Lh["u0"]), float(Lh["u1"]), float(Lh["z0"]) + 0.5 * h, zo_ + SUCH_RAND, "waagerecht",
                                     (float(Lh["u0"]) + 0.5 * bu, float(Lh["u1"]) - 0.5 * bu))
    gk = {s: gueltige_kanten(roh[s], sweep_tiefe=(s == "oben")) for s in roh}
    # Vorderseite: gemessene (gewaende_vorderseite) sonst Median der Aussenkanten (aeusserste gueltige Kante je Seite nahe dem Umriss)
    au = [k for k in gk["links"] if abs(k["lage"] - ua) <= 2 * FRONT_TOL] + [k for k in gk["rechts"] if abs(k["lage"] - ub) <= 2 * FRONT_TOL]
    front = float(vs["w"]) if vs.get("w") is not None else (float(np.median([k["w"] for k in au])) if au else None)
    if front is not None: au = [k for k in au if abs(k["w"] - front) <= FRONT_TOL]     # nur Kanten IN der Vorderseite (Buckelquader/Tuerblatt/Vordergrund gleicher Lage nicht; Lauf 04.12.: w -0,40/+0,29)
    punkte = [dict(x=welt(F, k["lage"], k["w"], 0.5 * (zb[0] + zb[1]))[0], y=welt(F, k["lage"], k["w"], 0.5 * (zb[0] + zb[1]))[1], z=round(0.5 * (zb[0] + zb[1]), 3),
                   u=k["lage"], w=k["w"], n_fotos=k["n_fotos"], standpunkte=k["standpunkte"], quelle="Gewaende-Aussenkante (portal_profil, trianguliert)") for k in au]
    ber = dict(zone=[round(float(e[k]), 3) for k in ("u0", "u1", "z0", "z1")], vorderseite=front, aussen=[ua, ub],
               kanten={s: [{k: v for k, v in q.items() if k != "fotos"} for q in gk[s]] for s in gk}, roh_zahl={s: len(roh[s]) for s in roh})
    if front is None:
        G.pop("profil", None); ber["urteil"] = "kein Profil: keine Vorderseite (weder gewaende_vorderseite noch Aussenkanten gemessen)"; return ber, punkte
    P = profil_waehlen(gk["links"], gk["rechts"], gk["oben"], front, Lh, (ua, ub))
    if "stufen" not in P:
        G.pop("profil", None); ber["urteil"] = "kein Profil: " + P["grund"]; return ber, punkte
    fotos = sorted({f for s in ("links", "rechts") for r in ("fase", "loch") for f in (P["seiten"][s][r].get("fotos") or [])})
    nf = min(int(P["seiten"][s][r]["n_fotos"]) for s in ("links", "rechts") for r in ("fase", "loch"))
    G["profil"] = dict(stufen=P["stufen"], vorderseite=round(front, 3), fasenbreite=P["fasenbreite"], fasentiefe=P["fasentiefe"], sturz=P["sturz"],
                       seiten={s: {r: {k: P["seiten"][s][r][k] for k in ("lage", "w", "se_m", "se_w", "n_fotos", "standpunkte")} for r in ("fase", "loch")} for s in ("links", "rechts")},
                       quelle="tools/portal_profil.py: Gewaende-/Sturzkanten je Foto (foto_suche Sweep), in (u, w) trianguliert, >= 3 Standpunkte",
                       gestalt_quelle=GQ.messung("portal_profil", fotos=fotos, n_fotos=nf, stufen=P["stufen"]))
    e["gewaende"] = G
    s0, s1 = P["stufen"]
    ber["urteil"] = (f"Profil: Fase u {s0['u0']:.3f}..{s0['u1']:.3f} w {s0['w']:+.3f} bis z {s0['z1']:.2f}, Loch u {s1['u0']:.3f}..{s1['u1']:.3f} w {s1['w']:+.3f} bis z {s1['z1']:.2f} "
                     f"(Fase {P['fasenbreite']:.3f} breit, {P['fasentiefe']:.3f} tief; Sturz: {P['sturz']['quelle']}; min. {nf} Fotos)")
    ber["profil"] = G["profil"]
    return ber, punkte


def klein_messen(e, F, kams, bl, ml):
    """Kleine Oeffnung (Schlitz): vier Lochkanten trianguliert -> Wandflaeche am Loch = Median der Tiefen (>= 3 Kanten). -> (bericht, punkt oder None)"""
    L = e.get("loch") or e; u0, u1, z0, z1 = (float(L[k]) for k in ("u0", "u1", "z0", "z1")); hu, hz = 0.15 * (u1 - u0), 0.15 * (z1 - z0)
    sen, _ = kanten_messen(kams, bl, ml, F, u0 - KLEIN_RAND, u1 + KLEIN_RAND, z0 - KLEIN_RAND, z1 + KLEIN_RAND, "senkrecht", (z0 + hz, z1 - hz))
    waa, _ = kanten_messen(kams, bl, ml, F, u0 - KLEIN_RAND, u1 + KLEIN_RAND, z0 - KLEIN_RAND, z1 + KLEIN_RAND, "waagerecht", (u0 + hu, u1 - hu))
    gs, gw = gueltige_kanten(sen), gueltige_kanten(waa); ws_ = []; je = {}
    for nm, lst, ziel in (("links", gs, u0), ("rechts", gs, u1), ("unten", gw, z0), ("oben", gw, z1)):
        k = [q for q in lst if abs(q["lage"] - ziel) <= KANTE_FANG]
        if k: q = max(k, key=lambda q: q["n_fotos"]); je[nm] = dict(lage=q["lage"], w=q["w"], n_fotos=q["n_fotos"], standpunkte=q["standpunkte"]); ws_.append(q["w"])
    ber = dict(zone=[u0, u1, z0, z1], kanten=je)
    if len(ws_) < 3: ber["urteil"] = f"kein Punkt: nur {len(ws_)} Lochkanten trianguliert (>= 3)"; return ber, None
    w = float(np.median(ws_)); x, y, z = welt(F, 0.5 * (u0 + u1), w, 0.5 * (z0 + z1))
    ber["urteil"] = f"Wandflaeche am Loch w {w:+.3f} (Median aus {len(ws_)} Kanten {[round(v, 3) for v in ws_]})"
    return ber, dict(x=x, y=y, z=z, u=round(0.5 * (u0 + u1), 3), w=round(w, 3), n_kanten=len(ws_), n_fotos=min(v["n_fotos"] for v in je.values()),
                     standpunkte=min(v["standpunkte"] for v in je.values()), streuung=round(float(np.max(np.abs(np.array(ws_) - w))), 3),
                     quelle="Lochkanten einer kleinen Oeffnung (portal_profil, trianguliert, Median)")


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("fenster"); ap.add_argument("objekt"); ap.add_argument("--daten"); ap.add_argument("--nur", help="Fassaden-ids, Komma")
    ap.add_argument("--aus"); ap.add_argument("--fotos", type=int, default=16)
    a = ap.parse_args(argv)
    import foto_suche as FS
    aus = a.aus or os.path.dirname(os.path.abspath(a.fenster)); os.makedirs(aus, exist_ok=True)
    J = json.load(open(a.fenster)); kams, bl, ml = FS.kameras_objekt(a.objekt, a.daten)
    bericht = {}; punkte = []; n_p = 0
    for fid, F in J.items():
        if not isinstance(F, dict) or "fenster" not in F or not F.get("o") or (a.nur and fid not in a.nur.split(",")): continue
        br = []
        for e in F["fenster"]:
            if e.get("nische") or not e.get("loch"): continue
            if len((e.get("gewaende") or {}).get("umriss") or []) >= 3 and e.get("art") == "tuer":
                r, p = portal_messen(e, F, kams, bl, ml)
                for q in p: q["fassade"] = fid
                punkte += p; n_p += "profil" in (e.get("gewaende") or {})
            elif e.get("klein"):
                r, q = klein_messen(e, F, kams, bl, ml)
                if q: q["fassade"] = fid; punkte.append(q)
            else: continue
            br.append(r); print(f"{fid} {e.get('art', 'fenster')} {r['zone']}: {r['urteil']}", flush=True)
        bericht[fid] = br
    json.dump(J, open(a.fenster, "w"), indent=1, ensure_ascii=False)
    konst = dict(FRONT_TOL=FRONT_TOL, SE_W_MAX=SE_W_MAX, MIN_STANDPUNKTE=MIN_STANDPUNKTE, SUCH_RAND=SUCH_RAND, Z_ANTEIL=Z_ANTEIL, W_BEREICH=W_BEREICH)
    json.dump(dict(stufe="portal_profil", profile=n_p, punkte=len(punkte), fassaden=bericht, konstanten=konst, quelle_gestalt="Fotokanten (Einzelfotos, SfM-Kameras), keine Wolke/LoD2/DOM1"),
              open(os.path.join(aus, "portal_profil.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(dict(quelle="tools/portal_profil.py: triangulierte Fotokanten an Oeffnungen (Gewaende-Aussenkanten, Schlitz-Lochkanten), Fassadenrahmen absolut",
                   punkte=punkte), open(os.path.join(os.path.dirname(os.path.abspath(a.fenster)), "fotokanten_punkte.json"), "w"), indent=1, ensure_ascii=False)
    print(f"ERGEBNIS portal_profil: {n_p} Profil(e), {len(punkte)} Vorderkanten-Punkt(e)", flush=True)
    return 0 if (n_p or punkte) else 3


if __name__ == "__main__":
    sys.exit(main())
