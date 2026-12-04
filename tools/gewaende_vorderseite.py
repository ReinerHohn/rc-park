#!/usr/bin/env python3
"""gewaende_vorderseite.py - VORDERSEITE (Tiefe w) und Aussenkanten eines Tuer-/Fenstergewaendes aus TRIANGULIERTEN Fotokanten (04.12.2026, KET55,
Kettenstufe 'bauplan_gewaende_vorderseite' nach bauplan_sohlbank).

Anlass (Bestand-Tor TOR55, Tuer f04 auf dem runden Treppenturm, F1 0,58-0,63 gegen Bestand 0,73-0,76; Fotos von rechts 114112/114122/153335 Praezision
0,43-0,60): bauteile.loch_gewaende_spaet setzte die Portal-Vorderseite auf den SCHEITEL DES MODELL-RUNDKOERPERS im Umriss (+ RUND_VOR) - eine Regel ohne
Fotomass. Gebaut lag das Portal bei w +0,13..+0,20, die Fotokanten zeigen es EBEN bei w ~+0,01 (Aussenkanten links -0,015/+0,026, rechts 1,337/-0,002, Sturz-
Merkmale 0,50/+0,01, je 3-6 Fotos aus u -3,9..+6,9 m, Restfehler <= 1,4 cm); der Putz darueber steht davor (aufgemaltes Schild w +0,07..+0,10). Aus den
seitlichen Fotos verschiebt 0,19 m Tiefenfehler jede Portalkante um ~0,2 m (> Kappe 0,14 m) -> Praezision faellt. Zusaetzlich mass loch_gewaende die rechte
Aussenkante in der Ebene der Lochkante (w -0,13 statt 0): Einzelwerte 1,15-1,26 (5/8 einig) -> 1,234 statt 1,34.
Synonyme: Portal-Vorderseite, Gewaende-Stirn, Portal zu weit vorn, Rundturm-Tuer, Turmtuer, Scheitel-Regel, RUND_VOR, Aussenkante trianguliert.

METHODE (KERNMETHODE, nur Fotokanten + SfM-Kameras; keine Wolke/LoD2/DOM1):
 1. Je Lochseite links/rechts: fotowahl() (Regeln wie loch_gewaende.seite_aus_fotos, Streifen ab der Lochkante bis GEW_MAX) + loch_gewaende._aussenkante
    (aeusserste deutliche Kante jenseits der Lochkante) je Foto samt Abtastebene (einzel_fotos). Seite nur, wenn das Umriss-Extrem im Suchstreifen liegt
    (sonst Quaderfeld breiter als der Streifen) und die Kante nicht am Streifenende klebt (RAND_SUCHE).
 2. TRIANGULATION in (u, w): jede Einzelkante ist ein Strahl Kamera -> (u_i, Ebene w_i). Tiefen-Sweep w (Schritt SEITE_TIEFE_SCHRITT, +-SEITE_TIEFE_MAX um die
    Ebene): je Tiefe die Lage aller Strahlen; gewaehlt die Tiefe mit den meisten einigen Fotos (+-SEITE_TOL), Gleichstand: kleinste Streuung; Lage (u, w) dann
    als KLEINSTE QUADRATE der Strahlen dieser einigen Fotos (Sweep waehlt nur die Fotos).
    Gilt nur mit >= SEITE_MIN_FOTOS und >= SEITE_EINIG_ANTEIL einigen Fotos UND bestimmter Tiefe (Band der gleich guten Tiefen <= TIEFE_BAND_MAX; nur frontale
    Fotos = keine Tiefe = kein Mass).
 3. VORDERSEITE = Mittel der beiden Kantentiefen, nur wenn beide gemessen und auf VORDER_TOL einig (ebenes Gewaende; uneinig -> nicht gebaut, Grund im Bericht).
    ANNAHME: die Aussenkante liegt in der Gewaende-Vorderflaeche (Gewaende steht seitlich hoechstens wenige cm vor; sonst sehen seitliche Fotos die Hinterkante -
    dann sind die Fotos uneinig und es gibt kein Mass).
 4. Weicht die triangulierte Aussenkante um > SEITE_TOL vom Umriss ab, wird der Umriss an dieser Seite verlaengert bzw. gekappt (loch_gewaende.gewaende_seite_ergaenzen).
Ausgabe: je Eintrag gewaende.vorderseite = dict(w, links, rechts, gestalt_quelle) -> bauteile.loch_gewaende_spaet baut die Vorderseite dort (Koerper davor im Umriss
abgetragen) statt am Koerperscheitel. Bericht <aus>/gewaende_vorderseite.json. Idempotent (zweiter Lauf misst neu, Umriss schon an der Fotokante = unveraendert).
Aufruf: tools/py tools/gewaende_vorderseite.py <fenster_auto.json> <fassade_fein-ordner> <objekt.json> [--nur f04] [--aus ordner]
rc 0 = mindestens eine Vorderseite gemessen, 3 = keine (nichts geaendert), 1 = Absturz. Test: tools/test_gewaende_vorderseite.py (synthetisch).
Verwandt: tools/loch_gewaende.py (seite_aus_fotos/_aussenkante/_seite_tiefe_sweep: Lochseite + Aussenkante, hier um die Tiefe ergaenzt), tools/bauteile.py
(loch_gewaende_spaet / zylinder_tuer_spaet bauen die Vorderseite), tools/zylinder_oeffnung_mass.py (Tuer im Rundkoerper, Stirn r_gewaende).
"""
import os, sys, json, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
if HIER not in sys.path: sys.path.insert(0, HIER)
import loch_gewaende as LG

VORDER_TOL = 2 * LG.SEITE_TOL     # m: beide Aussenkanten auf +-6 cm gleiche Tiefe = ebenes Gewaende (2 x Kantentoleranz) (Register: Klasse B)
RAND_SUCHE = 0.05                 # m: Kanten so nah am Ende des Suchstreifens (loch_gewaende.GEW_MAX) zaehlen nicht (Streifenende, nicht Materialgrenze) (Register: Klasse B)
TIEFE_BAND_MAX = 0.10             # m: Tiefe bestimmt, wenn die gleich guten Sweep-Tiefen hoechstens so breit streuen (Druck-Relevanz ~ Gewaendetiefe) (Register: Klasse B)


def kante_triangulieren(einzel, kamzentren, o, d, n, tol=LG.SEITE_TOL, w_max=LG.SEITE_TIEFE_MAX, schritt=LG.SEITE_TIEFE_SCHRITT):
    """einzel [dict(foto, wert, ebene_w)] + kamzentren {foto: (cu, cw)} (Kamerazentrum in Wandkoordinaten) -> dict(u, w, fotos, einig, streuung, band) oder
    dict(grund). Strahl Kamera -> (wert, ebene_w) schneidet die Ebene w bei cu + (wert - cu) * (cw - w) / (cw - ebene_w)."""
    Q = [(float(e["wert"]), *kamzentren[e["foto"]], float(e.get("ebene_w", 0.0))) for e in einzel if e.get("foto") in kamzentren]
    Q = [q for q in Q if q[2] - q[3] > 0.5]                                   # Kamera vor der Wand
    if len(Q) < LG.SEITE_MIN_FOTOS: return dict(grund=f"nur {len(Q)} Fotos mit Aussenkante (>= {LG.SEITE_MIN_FOTOS})")
    w_ref = float(np.median([q[3] for q in Q])); rows = []
    for w in np.arange(w_ref - w_max, w_ref + w_max + 1e-9, schritt):
        v = np.array([cu + (x - cu) * (cw - w) / (cw - wi) for x, cu, cw, wi in Q])
        nb = np.array([int((np.abs(v - x) <= tol).sum()) for x in v]); m0 = float(v[int(np.argmax(nb))]); ein = v[np.abs(v - m0) <= tol]
        rows.append((len(ein), -float(np.std(ein)), -abs(float(w) - w_ref), float(w), ein))
    best = max(rows, key=lambda r: r[:3]); ne, w_b, ein = best[0], best[3], best[4]
    if ne < LG.SEITE_MIN_FOTOS or ne < LG.SEITE_EINIG_ANTEIL * len(Q) - 1e-9:
        return dict(grund=f"Fotos uneinig: bestens {ne} von {len(Q)} auf +-{tol} m (Tiefe {w_b:+.2f})", fotos=len(Q))
    gleich = [r[3] for r in rows if r[0] == ne]; band = max(gleich) - min(gleich)
    if band > TIEFE_BAND_MAX: return dict(grund=f"Tiefe nicht bestimmt: {ne} Fotos einig fuer w {min(gleich):+.2f}..{max(gleich):+.2f} (> {TIEFE_BAND_MAX} m; Blickwinkel zu aehnlich)", fotos=len(Q))
    # Lage = KLEINSTE QUADRATE der Strahlen der einigen Fotos (Sweep waehlt nur die Fotos; am Rand eines flachen Bandes laege w_b einseitig)
    v_b = np.array([cu + (x - cu) * (cw - w_b) / (cw - wi) for x, cu, cw, wi in Q]); sel = [q for q, x in zip(Q, v_b) if np.any(np.abs(ein - x) < 1e-9)]
    A = np.array([[wi - cw, -(x - cu)] for x, cu, cw, wi in sel]); y = np.array([cu * (wi - cw) - cw * (x - cu) for x, cu, cw, wi in sel])
    (u, w), *_ = np.linalg.lstsq(A, y, rcond=None)
    if not (min(gleich) - schritt <= w <= max(gleich) + schritt): u, w = float(np.median(ein)), w_b      # Ausgleich ausserhalb des Bandes: Sweep-Wert
    res = np.array([cu + (x - cu) * (cw - w) / (cw - wi) for x, cu, cw, wi in sel]) - u
    return dict(u=round(float(u), 3), w=round(float(w), 3), fotos=len(Q), einig=int(ne), streuung=round(float(np.percentile(np.abs(res), 90)), 3), band=round(band, 3))


def fotowahl(kams, F, loch, seite, max_fotos=12):
    """Fotos fuer die Aussenkante einer senkrechten Lochseite - dieselben Regeln wie loch_gewaende.seite_aus_fotos (Kamera vor der Wand, Blick >= SEITE_COS
    frontal, Suchstreifen ganz im Bild, Rang = Pixel je Meter x Frontalitaet), Streifen von der Lochkante bis GEW_MAX nach aussen in der Ebene w = 0.
    -> (kand [(guete, nr, kamera, foto, px, False)], a0, a1) im Format von loch_gewaende._aussenkante."""
    import flaeche_ortho as FO
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); s = 1.0 if seite == "rechts" else -1.0
    kante = float(loch["u1" if seite == "rechts" else "u0"]); a0, a1 = float(loch["z0"]), float(loch["z1"]); a0, a1 = a0 + 0.1 * (a1 - a0), a1 - 0.1 * (a1 - a0)
    ts = kante + s * np.arange(-2 * LG.SEITE_TOL, LG.GEW_MAX + 1e-9, 0.005); qs = np.arange(a0, a1 + 1e-9, 0.02)
    TT, QQ = np.meshgrid(ts, qs); X = np.c_[o[0] + TT.ravel() * d[0], o[1] + TT.ravel() * d[1], QQ.ravel()]; kand = []
    for nr, (c, pf) in kams.items():
        px, zc, C = FO.projektion(X, c)
        if not (zc > 0.5).all() or float((C[:2] - o) @ n) <= 0: continue
        v = C - X.mean(0); cosw = float(v[:2] @ n) / max(np.linalg.norm(v), 1e-9)
        if cosw < LG.SEITE_COS: continue
        if px[:, 0].min() < 1 or px[:, 1].min() < 1 or px[:, 0].max() > c["cx"] * 2 - 2 or px[:, 1].max() > c["cy"] * 2 - 2: continue
        kand.append((cosw * c["f_px"] / max(np.linalg.norm(v), 1e-9), nr, c, pf, px, False))
    kand.sort(key=lambda k: -k[0])
    return kand[:max_fotos], a0, a1


def kamzentren(kams, F):
    """{foto: (cu, cw)} der Kameras im Rahmen der Wand F (o, d, n)."""
    import flaeche_ortho as FO
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); out = {}
    for nr, (c, _pf) in kams.items():
        Cc = FO.projektion(np.array([[o[0], o[1], 0.0]]), c)[2]; out[nr] = (float((Cc[:2] - o) @ d), float((Cc[:2] - o) @ n))
    return out


def vorderseite(seiten):
    """seiten {links: tri, rechts: tri} -> (w, grund): beide gemessen und auf VORDER_TOL einig -> Mittel, sonst (None, Grund)."""
    fehl = [s for s in ("links", "rechts") if "w" not in (seiten.get(s) or {})]
    if fehl: return None, "Aussenkante " + ", ".join(f"{s}: {(seiten.get(s) or {}).get('grund', 'nicht gemessen')}" for s in fehl)
    wl, wr = seiten["links"]["w"], seiten["rechts"]["w"]
    if abs(wl - wr) > VORDER_TOL + 1e-9: return None, f"Aussenkanten verschieden tief (links {wl:+.2f}, rechts {wr:+.2f}, > {VORDER_TOL} m) - kein ebenes Gewaende"
    return round(0.5 * (wl + wr), 3), None


def eintrag_messen(e, kams, F, kz, bilder=None):
    """Ein Fensterlisten-Eintrag mit loch + gewaende.umriss -> Berichtszeile; schreibt e['gewaende']['vorderseite'] (oder entfernt eine alte bei Fehlschlag)."""
    import gestalt_quelle as GQ
    L = e.get("loch"); G = e.get("gewaende") or {}
    if not L or len(G.get("umriss") or []) < 3: return dict(urteil="uebersprungen: kein Loch/Gewaende-Umriss")
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); seiten = {}; einzel_alle = {}
    for s in ("links", "rechts"):
        uu = [p[0] for p in G["umriss"]]; ext = max(uu) if s == "rechts" else min(uu); lk = float(L["u1" if s == "rechts" else "u0"])
        if abs(ext - lk) > LG.GEW_MAX - RAND_SUCHE:                             # Umriss reicht ueber den Suchstreifen hinaus (Quaderfeld): Aussenkante nicht messbar
            seiten[s] = dict(grund=f"Umriss {ext:.2f} liegt {abs(ext - lk):.2f} m neben der Lochkante (> Suchstreifen {LG.GEW_MAX - RAND_SUCHE:.2f})"); continue
        ein = []; kand, a0, a1 = fotowahl(kams, F, L, s)
        q = LG._aussenkante(kand, bilder, o, d, n, 0.0, float(L["u1" if s == "rechts" else "u0"]), 1.0 if s == "rechts" else -1.0, True, a0, a1, 0.005, 0.02,
                            einzel_fotos=ein)
        seiten[s] = kante_triangulieren(ein, kz, o, d, n); einzel_alle[s] = ein
        if "u" in seiten[s] and abs(seiten[s]["u"] - lk) > LG.GEW_MAX - RAND_SUCHE:     # Kante am Ende des Suchstreifens = Abbruch, keine Materialgrenze
            seiten[s] = dict(grund=f"Aussenkante {seiten[s]['u']:.2f} am Ende des Suchstreifens (Lochkante {lk:.2f} + {LG.GEW_MAX - RAND_SUCHE:.2f})")
        seiten[s]["aussen_ebene"] = {k: v for k, v in q.items() if k != "einzel"}
    w, grund = vorderseite(seiten)
    r = dict(zone=[round(float(e[k]), 3) for k in ("u0", "u1", "z0", "z1")], seiten=seiten)
    if w is None:
        G.pop("vorderseite", None); r["urteil"] = "kein Mass: " + grund; return r
    fotos = sorted({x["foto"] for s in einzel_alle for x in einzel_alle[s]})
    nf = min(seiten["links"]["einig"], seiten["rechts"]["einig"])
    G["vorderseite"] = dict(w=w, links={k: seiten["links"][k] for k in ("u", "w", "einig", "fotos")}, rechts={k: seiten["rechts"][k] for k in ("u", "w", "einig", "fotos")},
                            quelle="tools/gewaende_vorderseite.py: Gewaende-Aussenkanten je Foto, in (u, w) trianguliert (Tiefen-Sweep), beide Seiten einig",
                            gestalt_quelle=GQ.messung("gewaende_vorderseite", fotos=fotos, n_fotos=nf, w=w))
    tx = [f"Vorderseite w {w:+.3f} (links {seiten['links']['u']:.3f}/{seiten['links']['w']:+.3f} aus {seiten['links']['einig']}/{seiten['links']['fotos']}, "
          f"rechts {seiten['rechts']['u']:.3f}/{seiten['rechts']['w']:+.3f} aus {seiten['rechts']['einig']}/{seiten['rechts']['fotos']} Fotos)"]
    # 4. Umriss an die triangulierte Aussenkante (nur in der Hoehe der Lochseiten; Sturz/Ohren bleiben)
    for s in ("links", "rechts"):
        uu = [p[0] for p in G["umriss"]]; alt = max(uu) if s == "rechts" else min(uu); neu = seiten[s]["u"]
        if abs(neu - alt) > LG.SEITE_TOL:
            weiter = (neu - alt) * (1.0 if s == "rechts" else -1.0) > 0             # verlaengern: Streifen ab der alten Kante; kappen: kein Streifen jenseits der Fotokante
            t_g = LG.gewaende_seite_ergaenzen(e, s, neu, alt if weiter else neu, art=e.get("art"))
            if t_g: tx.append(f"Umriss {s} {alt:.3f} -> {neu:.3f} ({t_g})")
    e["gewaende"] = G
    r["urteil"] = "; ".join(tx); return r


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("fenster"); ap.add_argument("fein"); ap.add_argument("objekt")
    ap.add_argument("--nur", help="Fassaden-ids, Komma"); ap.add_argument("--aus")
    a = ap.parse_args(argv)
    import flaeche_ortho as FO
    aus = a.aus or os.path.dirname(os.path.abspath(a.fenster)); os.makedirs(aus, exist_ok=True)
    J = json.load(open(a.fenster)); FF = {F["id"]: F for F in json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]}
    kams = FO.kameras_laden(a.objekt)[1]; bilder = {}; bericht = {}; n_ok = 0
    for fid, F in J.items():
        if not isinstance(F, dict) or "fenster" not in F or fid not in FF or (a.nur and fid not in a.nur.split(",")): continue
        kz = kamzentren(kams, FF[fid]); br = []
        for e in F["fenster"]:
            if e.get("nische"): continue
            r = eintrag_messen(e, kams, FF[fid], kz, bilder)
            if "vorderseite" in (e.get("gewaende") or {}): n_ok += 1
            if not str(r.get("urteil", "")).startswith("uebersprungen"): br.append(r); print(f"{fid} {e.get('art', 'fenster')} {r['zone']}: {r['urteil']}", flush=True)
        bericht[fid] = br
    json.dump(J, open(a.fenster, "w"), indent=1, ensure_ascii=False)
    json.dump(dict(stufe="gewaende_vorderseite", gemessen=n_ok, fassaden=bericht, konstanten=dict(VORDER_TOL=VORDER_TOL, TIEFE_BAND_MAX=TIEFE_BAND_MAX,
              SEITE_TOL=LG.SEITE_TOL, SEITE_TIEFE_MAX=LG.SEITE_TIEFE_MAX, SEITE_TIEFE_SCHRITT=LG.SEITE_TIEFE_SCHRITT),
              quelle_gestalt="Fotokanten (Einzelfotos, SfM-Kameras), keine Wolke/LoD2/DOM1"), open(os.path.join(aus, "gewaende_vorderseite.json"), "w"), indent=1, ensure_ascii=False)
    print(f"ERGEBNIS gewaende_vorderseite: {n_ok} Vorderseite(n) gemessen", flush=True)
    return 0 if n_ok else 3


if __name__ == "__main__":
    sys.exit(main())
