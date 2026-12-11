#!/usr/bin/env python3
"""uhr_punkte.py - TURMUHR NACH DEM V3-REZEPT (Hybrid, Nutzer 11.12.2026: "Uhren nach V3, die Uhr in V3 war sehr gut").

Der Agent waehlt Punkte in guten Fotos wie ein Mensch (Kreisraender, Ziffernenden, Zeiger), das Werkzeug trianguliert sie mit den SfM-Kameras der Kette
(kanten/kam.json, dieselben wie messprotokoll/K-*.json und foto_mass --tri) und schreibt Masse MIT Fotozahl, Standpunkten und Restfehler in
modelle/<objekt>/uhren_punkte.json. Der Generator (bauteile.uhren_aus_json -> bauteile.uhr_vektor_aus_punkten) baut daraus Ring + 12 Ziffern + Zeiger als
Vektorkoerper (Bauart-Baustein). Die Gestalt kommt nur aus diesen Fotopunkten; Wolke/LoD2 werden nicht gelesen. Keine Zahl des Handmodells V3.

Ablauf je Uhr (Schluessel = Fassaden-ID aus audit/uhren_auto.json, z. B. f00):
 1. kandidaten  OBJ UHR                        Fotos, die die ganze Scheibe zeigen (Groesse in px, Blickwinkel, Stoermaske frei?)
 2. ausschnitt  OBJ UHR FOTO AUS.jpg [--gitter 25] [--punkte JSON]  Ausschnitt mit Pixelgitter (Originalpixel) zum Ablesen der Punkte
 3. Picks in uhren_punkte.json eintragen: picks.<kreis>[] = {foto, px: [[x, y], ...]} fuer die Kreise 'aussen' (Aussenkante Goldrand gegen die Wand),
    'gold_innen' (Goldrand gegen das Ziffernband), 'feld' (Ziffernband gegen den Ring um das Innenfeld), 'nabe' (Mitte, ein Punkt je Foto).
 4. kreis       OBJ UHR                        gemeinsamer Fit: EINE Mitte (3D), EINE Normale, ein Radius je Kreis; Restfehler = Abstand Pick <-> projizierte Ellipse
                                                (px); Auslassen je Kamera (Jackknife) = Uneinigkeit der Fotos. Nabe wird zusaetzlich frei trianguliert (wie foto_mass --tri).
 5. entzerren   OBJ UHR FOTO AUS.jpg [--px 0.01]  Frontalbild der Scheibe auf der gefitteten Ebene (1 cm/px, Gitter in m um die Mitte) - zum Ablesen der
                                                Scheibenmasse (Ziffern, Zeiger) als Punkte in der Ebene (ebene_picks.<mass>[] = {foto, m: [[x, y], ...]}).
 6. masse       OBJ UHR                        Ebenen-Picks -> Masse (Median ueber Fotos, MAD, Fotozahl); Pruefung >= UHR_PUNKTE_MIN_FOTOS Fotos aus >= so vielen
                                                Standpunkten, sonst Mass 'zu_wenig' (Generator baut die Uhr dann nicht nach Punkten).
 7. tor_eintragen OBJ UHR --f1_alt A --f1_neu N --fotos K [--finder_alt X --finder_neu Y]   Rueckprojektions-Tor (gepaart): punkte nur bei F1 >= alt - Toleranz.
Weitere Modi (11.12.): kacheln OBJ UHR FOTO AUS.jpg [--acht] (Radial-Streifen senkrecht zur Ellipse in den Luecken zwischen den Ziffern, Versatzskala in px),
 radial OBJ UHR FOTO winkel:kreis=versatz ... (Augenpicks aus den Streifen), ebene OBJ UHR FOTO name:art=x,y;x,y (Picks im entzerrten Bild; art radius/abstand/winkel/punkt;
 "nabe:punkt" in >= 2 Fotos -> Zeigerebene vor der Scheibe trianguliert). Generator-Baustein: bauteile.uhr_vektor_aus_punkten -> zifferblatt_vektor_flaeche.
Python: tools/py tools/uhr_punkte.py ... (cv2, scipy). Test: tools/test_uhr_punkte.py.
Verwandt: tools/uhren_wandbild.py (Uhr aus Goldmaske im Wandbild, vektor_mass/punkte_mass), tools/uhr_variante.py (F1-Tor Raster/Vektor), tools/foto_mass.py --tri
 (Triangulation einzelner Punkte), bauteile.zifferblatt_vektor_flaeche (Baukasten). Vorlaeufer: Hand-Generator schwab_v3 Wand.zifferblatt (nur Bauweise, keine Zahlen).
"""
import os, sys, json, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

UHR_PUNKTE_REST_PX = 4.0       # Kreisfit gilt nur bei Median-Restfehler <= so vielen Pixeln (Pickfehler ~2-3 px bei 1:1-Ausschnitt; Ellipse ueber 6-8 Punkte)
UHR_PUNKTE_JACK_M = 0.03       # Uneinigkeit der Fotos: Spanne (Jackknife je Kamera) von Mitte/Radius hoechstens 3 cm (0,35 mm H0), sonst 'uneinig'
UHR_PUNKTE_MIN_FOTOS = 3       # je Mass mindestens so viele Fotos aus ebenso vielen Standpunkten (Rezept v3 B1)
UHR_PUNKTE_TOR_F1 = 0.01       # Rueckprojektions-Tor: Punkte-Uhr darf hoechstens so viel Foto-F1 unter dem alten Stand liegen (wie uhr_variante.VEKTOR_F1_TOL)
STANDPUNKT_M = 2.0             # Standpunkte: Kamerazentren weiter als 2 m auseinander zaehlen getrennt (wie foto_suche.standpunkte)
KREISE = ("aussen", "gold_innen", "feld", "feld_innen")
PFLICHT = ("ziffer_r0", "ziffer_r1", "strich", "luecke", "x_breite", "zeiger_stunde_r", "zeiger_minute_r", "sonne_r")   # Masse, ohne die der Baukasten nicht baut
UHR_RADIAL_VIER = (15, 105, 195, 285)                            # Radialen (Grad in der Scheibe, 0 = rechts, gegen den Uhrzeigersinn) in den LUECKEN zwischen den Ziffern
UHR_RADIAL_ACHT = (15, 75, 105, 165, 195, 255, 285, 345)         # (Ziffern bei Vielfachen von 30 Grad verdecken sonst Goldrand/Ziffernband)


def objekt_pfade(objekt):
    od = os.path.dirname(os.path.abspath(objekt)); nm = os.path.basename(od)
    return od, nm, os.path.join(od, "uhren_punkte.json")


def kameras(objekt, daten=None):
    """{name: fotowahl.Kam} aus <daten>/kanten/kam.json (Kette), Name ohne .jpg."""
    import fotowahl as FW
    od, nm, _ = objekt_pfade(objekt); daten = daten or os.path.join("/media/oem/scan/rc-park_daten", nm)
    K = json.load(open(os.path.join(daten, "kanten", "kam.json")))
    return {os.path.splitext(f)[0]: FW.Kam.aus_kamjson(os.path.splitext(f)[0], k) for f, k in K.items()}


def foto_pfad(objekt, name):
    """Foto im fotos_dir des Objekts, sonst bild_datei der K-Datei (Zusatzordner), sonst Datenordner der Kette."""
    import glob
    od, nm, _ = objekt_pfade(objekt); root = os.path.dirname(os.path.dirname(od)); obj = json.load(open(objekt))
    for d in (os.path.join(root, obj.get("fotos_dir", "")), os.path.join("/media/oem/rcdaten/rc-park_daten", nm, "fotos"), os.path.join("/media/oem/scan/rc-park_daten", nm, "fotos")):
        p = os.path.join(d, name + ".jpg")
        if os.path.exists(p): return p
    kp = os.path.join(od, "messprotokoll", f"K-{name}.json")
    if os.path.exists(kp):
        b = (json.load(open(kp)).get("kamera") or {}).get("bild_datei")
        if b and os.path.exists(b): return b
    return None


def bild(objekt, name, k):
    import cv2
    p = foto_pfad(objekt, name)
    if not p: return None
    b = cv2.imread(p)
    if b is not None and (b.shape[1], b.shape[0]) != (k.W, k.H): b = cv2.resize(b, (k.W, k.H), interpolation=cv2.INTER_AREA)
    return b


def strahl(k, x, y):
    """Pixel -> (Kamerazentrum, Einheitsrichtung) (SIMPLE_RADIAL wie foto_mass --tri: Fixpunkt-Iteration der Verzeichnung)."""
    xn, yn = (x - k.cx) / k.f, (y - k.cy) / k.f; xu, yu = xn, yn
    for _ in range(10): r2 = xu * xu + yu * yu; xu, yu = xn / (1 + k.k1 * r2), yn / (1 + k.k1 * r2)
    d = k.R.T @ np.array([xu, yu, 1.0]); return k.C, d / np.linalg.norm(d)


def tri(beob):
    """Ein 3D-Punkt aus >= 2 Strahlen [(C, d)] (kleinste Quadrate wie foto_mass --tri). -> (X, Strahlabstaende m)."""
    A = np.zeros((3, 3)); b = np.zeros(3)
    for C, d in beob: P = np.eye(3) - np.outer(d, d); A += P; b += P @ C
    X = np.linalg.solve(A, b); return X, [float(np.linalg.norm((X - C) - ((X - C) @ d) * d)) for C, d in beob]


def achsen(n, t_fassade=None):
    """Normale n -> (ex, ez): ex waagerecht in der Scheibe (Richtung wie die Fassadenachse 'd', sonst rechtsdrehend), ez nach oben."""
    n = np.asarray(n, float); n = n / np.linalg.norm(n); ex = np.cross([0.0, 0.0, 1.0], n)
    if np.linalg.norm(ex) < 1e-6: ex = np.array([1.0, 0.0, 0.0])
    ex /= np.linalg.norm(ex)
    if t_fassade is not None and ex @ np.r_[np.asarray(t_fassade, float)[:2], 0.0] < 0: ex = -ex
    ez = np.cross(n, ex); ez = ez if ez[2] >= 0 else -ez; return ex, ez


def n_aus_winkel(a, e):
    return np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])


def kreis_punkte(c, n, R, m=360):
    ex, ez = achsen(n); t = np.linspace(0, 2 * np.pi, m, endpoint=False)
    return c + R * (np.cos(t)[:, None] * ex + np.sin(t)[:, None] * ez)


def rest_px(k, c, n, R, px):
    """Abstand (px) der Picks px (N, 2) zur projizierten Kreislinie."""
    x, y, z = k.proj(kreis_punkte(c, n, R)); Q = np.c_[x, y][z > 0]
    if len(Q) < 10: return np.full(len(px), 1e3)
    D = np.linalg.norm(np.asarray(px, float)[:, None, :] - Q[None], axis=2); return D.min(1)


def standpunkte(C, d=STANDPUNKT_M):
    R = []
    for c in C:
        c = np.asarray(c, float)
        if all(np.linalg.norm(c - r) > d for r in R): R.append(c)
    return len(R)


def kreise_fit(picks, kams, start=None, stufen=False):
    """GEMEINSAMER FIT konzentrischer Kreise: picks = {kreis: [{foto, px: [[x, y], ...]}]}; Unbekannte Mitte c (3, Ebene des ersten Kreises 'aussen'),
    Normale (2 Winkel), R je Kreis und (stufen=True) Tiefenstufe dw je weiterem Kreis entlang n (Ring steht vor dem Feld: Kanten liegen NICHT in einer
    Ebene; in Schraegsicht verschiebt die Stufe die Ellipse um dw x sin(Blickwinkel) - Restfehler 3-6 px ohne Stufe, Schwabentor Nord 11.12.).
    Restfehler = Pixelabstand Pick <-> projizierte Kreislinie (Ellipse inkl. Verzeichnung). Start: Nabe trianguliert (falls vorhanden) bzw. start dict(c, n, R).
    Rueckgabe dict(c, n, R{kreis}, dw{kreis}, rest_px{kreis: median}, fotos, standpunkte, jack{c_ebene_m, c_tiefe_m, R_m{kreis}, dw_m{kreis}})."""
    from scipy.optimize import least_squares
    namen = [kn for kn in KREISE if picks.get(kn)]
    if not namen: raise ValueError("keine Kreis-Picks")
    B = [(kn, e["foto"], np.asarray(e.get("px_fang") or e["px"], float)) for kn in namen for e in picks[kn] if e["foto"] in kams and len(e.get("px_fang") or e.get("px") or []) >= 1]
    fotos = sorted({b[1] for b in B})
    if len(fotos) < 2: raise ValueError(f"Kreis braucht >= 2 Fotos (hat {len(fotos)})")
    c0 = np.asarray(start["c"], float); n0 = np.asarray(start["n"], float); n0 /= np.linalg.norm(n0)
    R0 = [float((start.get("R") or {}).get(kn, start.get("R0", 2.5))) for kn in namen]; nd = len(namen) - 1 if stufen else 0

    def zerlegen(p):
        c = p[:3]; n = n_aus_winkel(p[3], p[4]); R = p[5:5 + len(namen)]; dw = np.r_[0.0, p[5 + len(namen):]] if nd else np.zeros(len(namen)); return c, n, R, dw

    def res(p, BB):
        c, n, R, dw = zerlegen(p); out = []
        for kn, f, px in BB:
            i = namen.index(kn); out.append(rest_px(kams[f], c + dw[i] * n, n, R[i], px))
        return np.concatenate(out)

    def loesen(BB):
        p0 = np.r_[c0, np.arctan2(n0[1], n0[0]), np.arcsin(np.clip(n0[2], -1, 1)), R0, np.zeros(nd)]
        r = least_squares(lambda p: res(p, BB), p0, loss="soft_l1", f_scale=3.0, x_scale=np.r_[0.1, 0.1, 0.1, 0.01, 0.01, [0.05] * len(namen), [0.05] * nd])
        return r.x
    p = loesen(B); c, n, R, dw = zerlegen(p)
    if n @ n0 < 0: n = -n; dw = -dw
    rr = {kn: float(np.median(np.concatenate([rest_px(kams[f], c + dw[namen.index(kn)] * n, n, R[namen.index(kn)], px) for k_, f, px in B if k_ == kn]))) for kn in namen}
    jc, jR, jd = [], {kn: [] for kn in namen}, {kn: [] for kn in namen}
    if len(fotos) >= 3:
        for f in fotos:
            cq, nq, Rq, dq = zerlegen(loesen([b for b in B if b[1] != f])); jc.append(cq)
            for i, kn in enumerate(namen): jR[kn].append(Rq[i]); jd[kn].append(dq[i] * np.sign(nq @ n))
    exj, ezj = achsen(n)
    jq = (np.asarray(jc) - c) if jc else None                              # Jackknife-Mitten in Scheibenkoordinaten: (u, z) in der Ebene, w = Tiefe
    jeb = round(float(np.max(np.hypot(jq @ exj, jq @ ezj))), 4) if jc else None; jti = round(float(np.max(np.abs(jq @ n))), 4) if jc else None
    return dict(c=[round(float(v), 4) for v in c], n=[round(float(v), 5) for v in n], R={kn: round(float(R[i]), 4) for i, kn in enumerate(namen)},
                dw={kn: round(float(dw[i]), 4) for i, kn in enumerate(namen)}, rest_px={kn: round(v, 2) for kn, v in rr.items()}, fotos=fotos, n_fotos=len(fotos),
                standpunkte=standpunkte([kams[f].C for f in fotos]), fotos_je_kreis={kn: sorted({b[1] for b in B if b[0] == kn}) for kn in namen},
                jack=dict(c_ebene_m=jeb, c_tiefe_m=jti, R_m={kn: round(float(np.ptp(v)), 4) if v else None for kn, v in jR.items()},
                          dw_m={kn: round(float(np.ptp(v)), 4) if v else None for kn, v in jd.items()}))


UHR_PUNKTE_FANG_PX = 8         # Feinstellung: Kantenpunkt hoechstens so weit entlang der Radialen von der Augen-Ellipse (Augenpick ~+-5 px)
UHR_PUNKTE_FANG_STARK = 0.4    # Kantenpunkt nur, wenn der Kantensprung >= 0,4 x Median aller Punkte dieses Kreises (verdeckt: Zeiger, Kabel, Ziffer)
# Kante je Kreis = Farbwechsel NACH INNEN (Bauart Turmuhr: Wand | Goldrand | schwarzes Ziffernband | Silberring | blaues Feld). Kanal + Vorzeichen:
# +1 = Kanal steigt nach innen. Gegensinnige Nachbarkanten (Silberring aussen/innen 8 px auseinander) werden so nicht verwechselt.
KANTE = dict(aussen=("s", +1), gold_innen=("v", -1), feld=("v", +1), feld_innen=("s", +1))


def kanaele(b):
    import cv2
    h = cv2.cvtColor(b, cv2.COLOR_BGR2HSV).astype(np.float32)
    return dict(s=cv2.GaussianBlur(h[..., 1], (5, 5), 1.0), v=cv2.GaussianBlur(h[..., 2], (5, 5), 1.0))


def fangen(px, kan, kreis, fenster=UHR_PUNKTE_FANG_PX, mitte=None):
    """Augenpicks px EINES Kreises in einem Foto -> je Pick der staerkste Farbwechsel der Bauart-Kante (KANTE[kreis]) entlang der Radialen (Richtung von der
    Nabe 'mitte' bzw. dem Pick-Schwerpunkt zum Pick) im Fenster +- fenster px. Jeder Kantenpunkt bleibt ein Pick des Agenten (kein Nachfuellen).
    Verworfen: Sprung am Fensterrand (Kante nicht im Fenster) oder schwach (< UHR_PUNKTE_FANG_STARK x Median, verdeckt). -> (punkte, verschiebung_px, n_verworfen)."""
    import cv2
    P = np.asarray(px, float); m = np.asarray(mitte, float) if mitte is not None else P.mean(0); ch, vz = KANTE[kreis]; img = kan[ch]
    s = np.arange(-fenster, fenster + 0.01, 0.25); out, dv, st = [], [], []
    for q in P:
        nr = q - m; nr /= max(np.linalg.norm(nr), 1e-9); X = q[0] + s * nr[0]; Y = q[1] + s * nr[1]
        v = cv2.remap(img, X.astype(np.float32)[None], Y.astype(np.float32)[None], cv2.INTER_LINEAR)[0]
        g = -vz * np.gradient(v, s)                                        # nach innen (s fallend) steigt der Kanal bei vz +1 -> dv/ds < 0
        i = int(np.argmax(g)); out.append(q + s[i] * nr); dv.append(abs(s[i])); st.append(g[i])
    st = np.asarray(st); dv = np.asarray(dv); ok = (st >= UHR_PUNKTE_FANG_STARK * np.median(st)) & (dv < fenster - 0.3)
    return np.asarray(out)[ok], dv[ok], int((~ok).sum())


def nabe_tri(picks, kams):
    """Nabe (Mitte der Zeigerachse) frei trianguliert aus >= 2 Fotos (wie foto_mass --tri). -> dict(P, strahl_abstand_m, fotos) oder None."""
    E = [e for e in picks.get("nabe", []) if e["foto"] in kams and e.get("px")]
    if len(E) < 2: return None
    X, ab = tri([strahl(kams[e["foto"]], *e["px"][0]) for e in E])
    return dict(P=[round(float(v), 4) for v in X], strahl_abstand_m=[round(a, 4) for a in ab], fotos=[e["foto"] for e in E])


def ebene_px(k, c, n, x, y):
    """Pixel -> Punkt in der Scheibenebene (m, ex/ez um die Mitte)."""
    C, d = strahl(k, x, y); s = ((np.asarray(c) - C) @ n) / (d @ n); P = C + s * d - np.asarray(c); ex, ez = achsen(n)
    return float(P @ ex), float(P @ ez)


def entzerren(b, k, c, n, halb=3.0, px=0.01):
    """Frontalbild der Scheibenebene (x nach rechts = ex, y nach unten = -ez), Mitte im Bildzentrum, px m je Pixel."""
    import cv2
    ex, ez = achsen(n); g = np.arange(-halb, halb + 1e-9, px); X, Y = np.meshgrid(g, -g)
    P = np.asarray(c)[None, None] + X[..., None] * ex + Y[..., None] * ez; x, y, z = k.proj(P)
    return cv2.remap(b, x.astype(np.float32), y.astype(np.float32), cv2.INTER_LINEAR, borderValue=(0, 0, 0))


def masse_aus_ebene(E, kams):
    """ebene_picks {mass: [{foto, m: [[x, y], ...], art}]} -> {mass: dict(wert, mad, fotos, standpunkte, werte, ok)}.
    art 'radius' (Abstand zur Mitte je Punkt, Mittel je Foto), 'abstand' (Abstand der ersten zwei Punkte), 'winkel' (Uhrwinkel des Punkts, Grad im Uhrzeigersinn ab 12)."""
    out = {}
    for name, L in E.items():
        W = []; F = []
        for e in L:
            m = np.asarray(e["m"], float); art = e.get("art", "radius")
            if art == "radius": v = float(np.mean(np.linalg.norm(m, axis=1)))
            elif art == "abstand": v = float(np.linalg.norm(m[1] - m[0]))
            elif art == "winkel":                                            # 1 Punkt: Richtung ab Scheibenmitte; 2 Punkte: Nabe -> Spitze (Zeiger stehen vor der Scheibe, Parallaxe)
                r_ = m[1] - m[0] if len(m) > 1 else m[0]; v = float(np.degrees(np.arctan2(r_[0], r_[1])) % 360)
            else: continue
            W.append(v); F.append(e["foto"])
        if not W: continue
        w = np.asarray(W); med = float(np.median(w)); mad = float(1.4826 * np.median(np.abs(w - med)))
        sp_ = standpunkte([kams[f].C for f in F if f in kams])
        out[name] = dict(wert=round(med, 4), mad=round(mad, 4), fotos=F, standpunkte=sp_, werte=[round(v, 4) for v in W],
                         ok=bool(len(set(F)) >= UHR_PUNKTE_MIN_FOTOS and sp_ >= UHR_PUNKTE_MIN_FOTOS))
    return out


def pruefen(U):
    """Ist eine Uhr aus uhren_punkte.json baufaehig? -> (ok, grund). Kreisfit: Restfehler, Fotos/Standpunkte, Jackknife; Pflichtmasse vorhanden + ok."""
    K = U.get("kreis") or {}
    if not K: return False, "kein Kreisfit"
    if K.get("n_fotos", 0) < UHR_PUNKTE_MIN_FOTOS or K.get("standpunkte", 0) < UHR_PUNKTE_MIN_FOTOS:
        return False, f"Kreis aus {K.get('n_fotos')} Fotos / {K.get('standpunkte')} Standpunkten (< {UHR_PUNKTE_MIN_FOTOS})"
    if "aussen" not in K.get("R", {}): return False, "Aussenkreis fehlt"
    if max(K.get("rest_px", {}).values()) > UHR_PUNKTE_REST_PX: return False, f"Kreis-Restfehler {K['rest_px']} px > {UHR_PUNKTE_REST_PX}"
    j = K.get("jack") or {}
    # Lage IN der Scheibe (u, z) und Radien muessen die Fotos einig tragen; die Tiefe (entlang n) ist bei nahezu frontalen Fotos schwach bestimmt und
    # aendert Radius/Mitte kaum (R x dw / Abstand) - sie wird nur berichtet; gebaut wird auf der gebauten Wandflaeche (Lage-Veto, nicht Gestalt).
    if j.get("c_ebene_m") is None or j["c_ebene_m"] > UHR_PUNKTE_JACK_M or max(v for v in (j.get("R_m") or {}).values() if v is not None) > UHR_PUNKTE_JACK_M:
        return False, f"Fotos uneinig (Jackknife Mitte in der Scheibe {j.get('c_ebene_m')} m, Radien {j.get('R_m')})"
    M = U.get("masse") or {}
    fehlt = [m for m in PFLICHT if not (M.get(m) or {}).get("ok")]
    if fehlt: return False, "Masse ohne >= 3 Fotos/Standpunkte: " + ", ".join(fehlt)
    return True, "ok"


def main():
    import cv2
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["kandidaten", "ausschnitt", "kacheln", "radial", "kreis", "entzerren", "ebene", "masse", "tor_eintragen"]); ap.add_argument("objekt"); ap.add_argument("uhr")
    ap.add_argument("rest", nargs="*"); ap.add_argument("--gitter", type=int, default=25); ap.add_argument("--punkte"); ap.add_argument("--px", type=float, default=0.01)
    ap.add_argument("--daten"); ap.add_argument("--uhren_auto"); ap.add_argument("--n", type=int, default=30); ap.add_argument("--kasten")
    for k_ in ("f1_alt", "f1_neu", "finder_alt", "finder_neu"): ap.add_argument("--" + k_, type=float)
    ap.add_argument("--fangen", action="store_true"); ap.add_argument("--acht", action="store_true"); ap.add_argument("--fotos", type=int); ap.add_argument("--beleg", default="")
    a = ap.parse_args(); od, nm, pj = objekt_pfade(a.objekt)
    J = json.load(open(pj)) if os.path.exists(pj) else {}; U = J.setdefault(a.uhr, {})
    ua = a.uhren_auto or os.path.join(od, "audit", "uhren_auto.json")
    F = (json.load(open(ua)).get(a.uhr) or {}) if os.path.exists(ua) else {}
    if not U.get("start") and F.get("uhren"):                                # Startwert (nur Suchbeginn, kein Mass): Kreis der Kette
        u0 = F["uhren"][0]; o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); nn = np.asarray(F["n"], float); w = float((u0.get("mitte_fotos") or {}).get("w", 0.0))
        U["start"] = dict(c=[*(o + u0["u"] * d + w * nn).tolist(), u0["z"]], n=[*nn.tolist(), 0.0], R0=0.5 * u0["d_aussen"], t=d.tolist(), quelle=ua)
    S = U.get("start") or {}
    if a.modus in ("kandidaten", "ausschnitt", "kacheln", "radial", "kreis", "entzerren", "masse"): kams = kameras(a.objekt, a.daten)
    if a.modus == "kandidaten":
        c = np.asarray(S["c"], float); n = np.asarray(S["n"], float); P = kreis_punkte(c, n, float(S.get("R0", 2.5)), 36); Z = []
        sm = os.path.join(os.environ.get("RCPARK_CACHE_WURZEL") or "/media/oem/scan/rc-park_tmp", "stoermaske", nm, "roh")
        for f, k in kams.items():
            x, y, z = k.proj(P)
            if (z <= 0).any() or x.min() < 0 or y.min() < 0 or x.max() >= k.W or y.max() >= k.H: continue
            v = c - k.C; cb = float(-(v[:2] @ n[:2]) / np.linalg.norm(v[:2]))
            if cb < 0.3: continue
            st = None; mp = os.path.join(sm, f + ".png")
            if os.path.exists(mp):
                m = cv2.imread(mp, cv2.IMREAD_GRAYSCALE); m = cv2.resize(m, (k.W, k.H), interpolation=cv2.INTER_NEAREST)
                xi = np.clip(x.astype(int), 0, k.W - 1); yi = np.clip(y.astype(int), 0, k.H - 1); st = round(float((m[yi, xi] > 0).mean()), 2)
            Z.append((round(0.5 * float(y.max() - y.min())), f, round(float(np.degrees(np.arccos(np.clip(cb, -1, 1))))), round(float(np.linalg.norm(v))), st, foto_pfad(a.objekt, f) is not None))
        Z.sort(reverse=True)
        for z_ in Z[:a.n]: print(f"{z_[0]:5d} px  {z_[1]:60s} Blick {z_[2]:3d} Grad  {z_[3]:4d} m  Stoerung {z_[4]}  Datei {'ja' if z_[5] else 'FEHLT'}")
        return 0
    if a.modus == "ausschnitt":
        foto, aus = a.rest[0], a.rest[1]; k = kams[foto]; b = bild(a.objekt, foto, k)
        if b is None: sys.exit(f"Foto {foto} nicht gefunden")
        K_ = U.get("kreis"); c = np.asarray((K_ or S)["c"], float); n = np.asarray((K_ or S)["n"], float); R = 1.15 * float((K_ or {}).get("R", {}).get("aussen", S.get("R0", 2.5)))
        x, y, _ = k.proj(kreis_punkte(c, n, R, 72)); x0, y0, x1, y1 = (json.loads(a.kasten) if a.kasten else (max(0, int(x.min())), max(0, int(y.min())), min(k.W, int(x.max())), min(k.H, int(y.max()))))
        C = b[y0:y1, x0:x1].copy(); s = 900.0 / max(C.shape[:2]); C = cv2.resize(C, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC); g = a.gitter
        for gx in range((x0 // g + 1) * g, x1, g):
            X = int((gx - x0) * s); cv2.line(C, (X, 0), (X, C.shape[0]), (0, 255, 255) if gx % (4 * g) == 0 else (0, 140, 140), 1)
            if gx % (4 * g) == 0: cv2.putText(C, str(gx), (X + 2, 12), 0, 0.4, (0, 0, 255), 1)
        for gy in range((y0 // g + 1) * g, y1, g):
            Y = int((gy - y0) * s); cv2.line(C, (0, Y), (C.shape[1], Y), (0, 255, 255) if gy % (4 * g) == 0 else (0, 140, 140), 1)
            if gy % (4 * g) == 0: cv2.putText(C, str(gy), (2, Y - 2), 0, 0.4, (0, 0, 255), 1)
        farbe = dict(aussen=(255, 0, 255), gold_innen=(0, 0, 255), feld=(255, 128, 0), feld_innen=(0, 255, 0), nabe=(255, 255, 255))
        for kn, L in (U.get("picks") or {}).items():
            for e in L:
                if e["foto"] == foto:
                    for p in e["px"]: cv2.circle(C, (int((p[0] - x0) * s), int((p[1] - y0) * s)), 4, farbe.get(kn, (255, 255, 255)), 2)
                    for p in e.get("px_fang") or []: cv2.circle(C, (int((p[0] - x0) * s), int((p[1] - y0) * s)), 1, farbe.get(kn, (255, 255, 255)), -1)
        if K_:
            for kn, R_ in K_["R"].items():
                x, y, z = k.proj(kreis_punkte(np.asarray(K_["c"]), np.asarray(K_["n"]), R_, 360))
                cv2.polylines(C, [np.c_[(x - x0) * s, (y - y0) * s].astype(np.int32)], True, farbe.get(kn, (255, 255, 255)), 1)
        cv2.imwrite(aus, C); print(f"Ausschnitt {foto} x {x0}..{x1} y {y0}..{y1} Faktor {s:.3f} -> {aus}"); return 0
    if a.modus in ("kacheln", "radial"):
        # RADIAL-KACHELN (ein Blick je Foto): je Richtung (UHR_RADIAL_VIER bzw. --acht UHR_RADIAL_ACHT, Luecken zwischen den Ziffern) ein vergroesserter Streifen um die Radiale
        # durch die Scheibe, gedreht: AUSSEN = RECHTS. Skala = Pixelabstand (Originalfoto) vom Streifenmittelpunkt (0,82 x Startradius) entlang der Radialen.
        # Der Agent liest je Kreis die Skalenstelle der Kante ab und traegt sie ein:  radial OBJ UHR FOTO 0:aussen=+41 0:feld_innen=-30 90:aussen=...
        # Nabe: nabe=x,y (Originalpixel). Die Radiale haengt nur vom Startkreis ab (Suchhilfe); gemessen wird nur, wo der Agent die Kante sieht.
        foto = a.rest[0]; k = kams[foto]; K0 = U.get("kreis") or {}
        c = np.asarray(K0.get("c") or S["c"], float); n = np.asarray(K0.get("n") or S["n"], float); R = float((K0.get("R") or {}).get("aussen") or S.get("R0", 2.5)); ex, ez = achsen(n)
        x_, y_, _ = k.proj(c[None]); pc = np.array([x_[0], y_[0]]); winkel = list(UHR_RADIAL_ACHT if a.acht else UHR_RADIAL_VIER)
        def strahl_px(wg):
            t_ = np.radians(wg); P = c + 0.82 * R * (np.cos(t_) * ex + np.sin(t_) * ez); x, y, _ = k.proj(P[None]); p = np.array([x[0], y[0]])
            P2 = c + 1.0 * R * (np.cos(t_) * ex + np.sin(t_) * ez); x2, y2, _ = k.proj(P2[None]); d = np.array([x2[0], y2[0]]) - p
            # Streifen SENKRECHT zur Bild-Ellipse (Schraegfotos: die Bildradiale laeuft fast parallel zum Rand), nach aussen orientiert
            Pa = c + 0.82 * R * (np.cos(t_ - 0.01) * ex + np.sin(t_ - 0.01) * ez); Pb = c + 0.82 * R * (np.cos(t_ + 0.01) * ex + np.sin(t_ + 0.01) * ez)
            xa, ya, _ = k.proj(np.array([Pa, Pb])); tg = np.array([xa[1] - xa[0], ya[1] - ya[0]]); nr = np.array([tg[1], -tg[0]]); nr /= np.linalg.norm(nr)
            if nr @ d < 0: nr = -nr
            return p, nr, float(np.linalg.norm(d)) / 0.18
        if a.modus == "radial":
            P = U.setdefault("picks", {})
            for arg in a.rest[1:]:
                kn, wert = arg.split("=")
                if kn == "nabe": xy = [float(v) for v in wert.split(",")]; neu_ = [xy]; wg = None
                else:
                    wg, kn = kn.split(":"); p, d, _ = strahl_px(float(wg)); neu_ = [(p + float(wert) * d).round(1).tolist()]
                E_ = [e for e in P.get(kn, []) if e["foto"] == foto]
                if E_ and kn != "nabe": E_[0]["px"] = E_[0]["px"] + neu_; E_[0].setdefault("radial", []).append([float(wg), float(wert)])
                else:
                    P[kn] = [e for e in P.get(kn, []) if e["foto"] != foto] + [dict(foto=foto, px=neu_, quelle="Augenpick auf der Radial-Kachel (Agent, 11.12.2026)",
                                                                               **({"radial": [[float(wg), float(wert)]]} if wg is not None else {}))]
            json.dump(J, open(pj, "w"), indent=1, ensure_ascii=False); print(f"{foto}: " + ", ".join(f"{kn} {len([e for e in P.get(kn, []) if e['foto'] == foto][0]['px']) if [e for e in P.get(kn, []) if e['foto'] == foto] else 0}" for kn in (*KREISE, "nabe"))); return 0
        b = bild(a.objekt, foto, k)
        if b is None: sys.exit(f"Foto {foto} nicht gefunden")
        T = []
        for wg in winkel:
            p, d, rpx = strahl_px(wg); halb_r = int(max(40, 0.30 * rpx)); halb_q = int(max(15, 0.06 * rpx)); zoom = 900.0 / (2 * halb_r)
            ang = np.degrees(np.arctan2(d[1], d[0])); M_ = cv2.getRotationMatrix2D((float(p[0]), float(p[1])), ang, zoom)
            M_[:, 2] += np.array([halb_r * zoom - p[0], halb_q * zoom - p[1]])
            C = cv2.warpAffine(b, M_, (int(2 * halb_r * zoom), int(2 * halb_q * zoom)), flags=cv2.INTER_CUBIC)
            for o in range(-halb_r, halb_r + 1):
                X = int((o + halb_r) * zoom)
                if o % 10 == 0: cv2.line(C, (X, 0), (X, C.shape[0]), (0, 255, 255), 1); cv2.putText(C, f"{o:+d}", (X + 2, 12), 0, 0.4, (0, 0, 255), 1)
                elif o % 2 == 0: cv2.line(C, (X, int(0.42 * C.shape[0])), (X, int(0.58 * C.shape[0])), (0, 200, 200), 1)
            farbe = dict(aussen=(255, 0, 255), gold_innen=(0, 0, 255), feld=(255, 128, 0), feld_innen=(0, 255, 0))
            for kn, L_ in (U.get("picks") or {}).items():
                for e in L_:
                    if e["foto"] != foto or kn not in farbe: continue
                    for q, gr in [(q, 5) for q in e["px"]] + [(q, 2) for q in e.get("px_fang") or []]:
                        Xq = M_ @ np.r_[q, 1.0]
                        if 0 <= Xq[0] < C.shape[1] and 0 <= Xq[1] < C.shape[0]: cv2.circle(C, (int(Xq[0]), int(Xq[1])), gr * 2, farbe[kn], 2 if gr == 5 else -1)
            cv2.putText(C, f"{foto[-22:]} {wg} Grad  aussen ->", (4, C.shape[0] - 6), 0, 0.45, (255, 255, 255), 1)
            T.append(cv2.copyMakeBorder(C, 2, 2, 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255)))
        w = max(t.shape[1] for t in T); T = [cv2.copyMakeBorder(t, 0, 0, 0, w - t.shape[1], cv2.BORDER_CONSTANT) for t in T]
        aus = a.rest[1]; cv2.imwrite(aus, np.vstack(T)); print(f"Radial-Kacheln {foto}: {len(T)} Streifen, Nabe (Start) bei {pc.round(1).tolist()} -> {aus}"); return 0
    if a.modus == "kreis":
        P = U.get("picks") or {}; st = dict(S); nb = nabe_tri(P, kams)
        if a.fangen:                                                         # Feinstellung der Augenpicks auf die Farbkante (Bericht: Verschiebung je Kreis)
            kb_ = {}; nb_ = {e["foto"]: e["px"][0] for e in P.get("nabe", []) if e.get("px")}
            for kn in KREISE:
                for e in P.get(kn, []):
                    if e["foto"] not in kams: continue
                    if e["foto"] not in kb_: kb_[e["foto"]] = kanaele(bild(a.objekt, e["foto"], kams[e["foto"]]))
                    q, dv, nv = fangen(e["px"], kb_[e["foto"]], kn, mitte=nb_.get(e["foto"])); e["px_fang"] = np.round(q, 2).tolist()
                    e["fang"] = dict(n=len(q), verworfen=nv, verschiebung_median_px=round(float(np.median(dv)), 2) if len(dv) else None)
                    print(f"Feinstellung {kn} {e['foto']}: {len(q)} Kantenpunkte ({nv} verworfen), Verschiebung {np.round(dv, 1).tolist()} px")
        if nb: st["c"] = nb["P"]
        if len({e["foto"] for kn in KREISE for e in P.get(kn, [])}) < 2:
            json.dump(J, open(pj, "w"), indent=1, ensure_ascii=False); print("nur ein Foto: Feinstellung gespeichert, kein Fit"); return 4
        U["nabe"] = nb; K1_ = kreise_fit(P, kams, st); U["kreis"] = kreise_fit(P, kams, dict(c=K1_["c"], n=K1_["n"], R=K1_["R"])); U["kreis"]["start"] = "zweiter Durchgang ab dem ersten Fit (Jackknife vom Konvergenzpunkt)"; ok, gr = pruefen(dict(U, masse={m: dict(ok=True) for m in PFLICHT}))
        K_ = U["kreis"]; U["kreis"]["ok"] = ok; U["kreis"]["grund"] = gr
        if nb: K_["nabe_abstand_ebene_m"] = round(float((np.asarray(nb["P"]) - np.asarray(K_["c"])) @ np.asarray(K_["n"])), 4); K_["nabe_abstand_mitte_m"] = round(float(np.linalg.norm(np.asarray(nb["P"]) - np.asarray(K_["c"]))), 4)
        print(json.dumps(K_, ensure_ascii=False)); json.dump(J, open(pj, "w"), indent=1, ensure_ascii=False); return 0 if ok else 4
    if a.modus == "entzerren":
        foto, aus = a.rest[0], a.rest[1]; k = kams[foto]; b = bild(a.objekt, foto, k); K_ = U["kreis"]; c = np.asarray(K_["c"]); n = np.asarray(K_["n"])
        halb = 1.1 * K_["R"]["aussen"]; E = entzerren(b, k, c, n, halb, a.px); h = E.shape[0]; m2p = lambda xm, ym: (int(round((xm + halb) / a.px)), int(round((halb - ym) / a.px)))
        for v in np.arange(-np.floor(halb * 10) / 10, halb, 0.1):
            st_ = abs(round(v * 10)) % 5 == 0; fb = (0, 255, 255) if st_ else (0, 120, 120)
            cv2.line(E, (m2p(v, 0)[0], 0), (m2p(v, 0)[0], h), fb, 1); cv2.line(E, (0, m2p(0, v)[1]), (h, m2p(0, v)[1]), fb, 1)
            if st_: cv2.putText(E, f"{v:+.1f}", (m2p(v, 0)[0] + 2, 12), 0, 0.4, (0, 0, 255), 1); cv2.putText(E, f"{v:+.1f}", (2, m2p(0, v)[1] - 2), 0, 0.4, (0, 0, 255), 1)
        for nm_, L in (U.get("ebene_picks") or {}).items():
            for e in L:
                if e["foto"] == foto:
                    for p in e["m"]: cv2.circle(E, m2p(*p), 4, (255, 0, 255), 2)
        cv2.imwrite(aus, E); print(f"entzerrt {foto} -> {aus} ({E.shape[1]} px, {a.px} m/px, Mitte im Zentrum)"); return 0
    if a.modus == "ebene":                                                   # Augenpicks im entzerrten Bild: name:art=x,y;x,y (m in der Scheibe, x rechts, y oben)
        foto = a.rest[0]; EP = U.setdefault("ebene_picks", {})
        for t in a.rest[1:]:
            kopf, wert = t.split("="); name, art = kopf.split(":")
            m = [[float(v) for v in p.split(",")] for p in wert.split(";")]
            EP[name] = [e for e in EP.get(name, []) if e["foto"] != foto] + [dict(foto=foto, art=art, m=m)]
        print(f"{foto}: " + ", ".join(f"{k} {sum(e['foto'] == foto for e in v)}" for k, v in EP.items())); json.dump(J, open(pj, "w"), indent=1, ensure_ascii=False); return 0
    if a.modus == "masse":
        U["masse"] = masse_aus_ebene(U.get("ebene_picks") or {}, kams)
        # Zeigerebene: die Nabe steht VOR der Scheibe (Parallaxe im entzerrten Bild). Strahl Kamera -> Nabenbild in der Scheibenebene, >= 2 Fotos triangulieren.
        NB = [e for e in (U.get("ebene_picks") or {}).get("nabe", []) if e["foto"] in kams]
        if len(NB) >= 2:
            K_ = U["kreis"]; c = np.asarray(K_["c"]); n = np.asarray(K_["n"]); ex, ez = achsen(n)
            X, ab = tri([(kams[e["foto"]].C, (lambda P: P / np.linalg.norm(P))(c + e["m"][0][0] * ex + e["m"][0][1] * ez - kams[e["foto"]].C)) for e in NB])
            vor = float((X - c) @ n); C0 = np.mean([kams[e["foto"]].C for e in NB], 0); vor *= np.sign((C0 - c) @ n)   # positiv = zur Kamera hin
            U["masse"]["zeiger_vor_scheibe"] = dict(wert=round(vor, 4), mad=round(float(max(ab)), 4), fotos=[e["foto"] for e in NB], standpunkte=standpunkte([kams[e["foto"]].C for e in NB]),
                                                    nabe_ebene=[round(float((X - c) @ ex), 4), round(float((X - c) @ ez), 4)], strahl_abstand_m=[round(a, 4) for a in ab],
                                                    ok=bool(len(NB) >= UHR_PUNKTE_MIN_FOTOS and max(ab) <= UHR_PUNKTE_JACK_M))
        ok, gr = pruefen(U); U["ok"], U["grund"] = ok, gr
        for m, v in U["masse"].items(): print(f"{m:22s} {v['wert']:8.4f}  MAD {v['mad']:.4f}  Fotos {len(v['fotos'])} Standpunkte {v['standpunkte']}  {'ok' if v['ok'] else 'ZU WENIG'}")
        print(f"Uhr {a.uhr}: {'BAUFAEHIG' if ok else 'NICHT baufaehig'} ({gr})"); json.dump(J, open(pj, "w"), indent=1, ensure_ascii=False); return 0 if ok else 4
    if a.modus == "tor_eintragen":
        ok = a.f1_neu is not None and a.f1_alt is not None and a.f1_neu >= a.f1_alt - UHR_PUNKTE_TOR_F1 and (a.finder_neu is None or a.finder_alt is None or a.finder_neu <= a.finder_alt)   # gepaarter Finder (Uhrbereich) darf nicht schlechter werden
        U["tor"] = dict(f1_alt=a.f1_alt, f1_neu=a.f1_neu, fotos=a.fotos, finder_alt=a.finder_alt, finder_neu=a.finder_neu, ok=bool(ok), toleranz=UHR_PUNKTE_TOR_F1, beleg=a.beleg)
        print(f"Tor {a.uhr}: {'BESTANDEN' if ok else 'ROT'} F1 alt {a.f1_alt} neu {a.f1_neu} ({a.fotos} Fotos)"); json.dump(J, open(pj, "w"), indent=1, ensure_ascii=False); return 0 if ok else 4


if __name__ == "__main__": sys.exit(main())
