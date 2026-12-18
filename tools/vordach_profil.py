#!/usr/bin/env python3
"""vordach_profil.py - DACHPROFIL eines Vordachs aus Fotokanten (21.11.2026, Kettenstufe 'bauplan', nach tools/ebenen_masse.py).

Anlass (Nutzer 21.11., audit/neben_eigen__IMG_20261106_113231.jpg Schwabentor Stadtseite): Vordach ueber dem Wandgemaelde ist im Foto ein GESCHWEIFTES Walmdach
(gruen glasierte Ziegel, konkav, nach unten ausschwingende Traufe, geschweifte Seitenflaechen), im Modell eine ebene Platte. Anschluss (19,81) und Traufe (16,02)
misst schon vorbauten_bauplan; die Dachflaeche selbst gibt der Kanten-Sweep nicht her (Ziegel = keine stabilen Kanten, METHODE_EBENEN_BAUPLAN 'Nicht: Dachflaeche').
MESSUNG (KERNMETHODE: Form aus Fotokanten, SfM liefert die Kameras): die Gratlinien (Walmkanten) und die Traufe sind in jedem Foto von vorn/schraeg harte Kanten
(Firstziegel, Umriss vor der Wand). Hypothesen eines Walm-Vordachs
    Front:  z = z_t + (z_a - z_t) * g(a / A)      a = Abstand hinter der Traufe, A = w_t - w_a (Traufe bis Wand)
    Seiten: z = z_t + (z_a - z_t) * g(b / As)     b = Abstand innerhalb der Seitentraufe, As = Ruecksprung des Walms an der Wand (As = 0: senkrechte Giebelseite)
    g(s) = (exp(c s) - 1) / (exp(c) - 1)          c = 0 gerade, c > 0 GESCHWEIFT (flach an der Traufe, steil an der Wand), c < 0 gewoelbt (konvex)
werden in jedes Foto projiziert (SfM-Kameras kanten/kam.json, k1-Verzeichnung) und gegen die Bildkanten (Canny, Abstandskarte) bewertet: Stufe 1 Traufe
(w_t, seitlicher Ueberstand), Stufe 2 Grate + Wandanschlusslinie (c, As). Formfamilie gilt nur, wenn >= --min_fotos Fotos einzeln dieselbe Familie waehlen;
sonst bleibt die Familie 'gerade' (ANNAHME im Ergebnis). Keine Werte aus dem Handstand.
22.11.2026 (Befund 1122a, Vordach zu flach/kaum Ueberstand): Guete = Silhouette des GANZEN Dachkoerpers (Front + Walmseiten, flaechen()) + TRAUFKANTE als Fotokante
(Foto.traufe: Dachhaut ueber der Traufe heller als der Traufschatten darunter). Ohne Traufterm war die Traufe frei (Ring unter der Traufe ausgeblendet) und lag auf der
Raehm-Unterkante: Traufterm 0,09 statt 0,57, Ueberstand 0,20 statt ~0,40 m, seitlich 0,05 statt ~0,20 m; der zu tiefe/innere Eckpunkt zog die Grate gerade (c 1,0 statt 1,5).
Ausgabe: audit/vordach_profil.json {fassaden: [{id, gruppe, u0, u1, w_wand, w_t, z_t, z_a, c, As, familie, profil [[w, z]...], fotos, je_foto, belegt}]} -> bauteile.vorbauten_aus_json
(baut bauteile.vordach_walm) + Kontrollbild audit/vordach_profil.jpg (bestes Profil rot in den Fotos).
Aufruf: vordach_profil.py <objekt.json> <kanten-ordner> [--fotos <ordner>] [--aus audit/vordach_profil.json] [--max_fotos 16] [--min_fotos 3]
rc 0 = mindestens ein Vordach gemessen, rc 3 = kein Vordach in vorbauten_auto.json / keine Fotos.
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 03.12.2026 (Befund LZ1/KET37/KET38): OpenBLAS startet sonst 28 Faeden, die nach jedem
#   kleinen BLAS-Aufruf spinnen (freiraum_tor: CPU 731 -> 57 s, Wand 82 -> 72 s, JSON bitgleich) - die GPU-Wache sah "viele Kerne ohne GPU". Vor numpy setzen.
import sys, os, json, argparse, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # 03.12.2026: tools/fotowahl.py (mit -I fehlt der Werkzeugordner im Pfad)

C_GITTER = np.round(np.arange(-3.0, 6.01, 0.5), 2)          # Krummheit c (0 = gerade)
ASYM_MIN = 0.2          # m: Traufenden links/rechts (traufenden) weichen um >= 0,2 m ab -> unsymmetrisch pruefen (darunter ~ 4 Schritte, Rauschen der Traufkante)
ZUSCHNITT_AN = os.environ.get("RCPARK_VORDACH_ZUSCHNITT", "1") != "0"   # 04.12.2026 Laufzeit: Foto.bewerte/traufe im Rechteck um die Hypothese (bitgleich), 0 = Ganzbild
ASYM_GEWINN_MIN = 0.02  # Silhouetten-Guete (je Streuung): unsymmetrisch nur, wenn um mehr als dies besser (ein freier Wert mehr je Seite darf nicht von allein gewinnen)


def g_profil(s, c):
    """Profilfunktion 0..1 (s = 0 Traufe, s = 1 Wand); c = 0 gerade, > 0 geschweift (konkav), < 0 konvex."""
    s = np.asarray(s, float)
    return s if abs(c) < 1e-6 else (np.exp(c * s) - 1.0) / (np.exp(c) - 1.0)


def familie(c, schwelle=0.75):
    return "gerade" if abs(c) < schwelle else ("geschweift" if c > 0 else "gewoelbt")


def walm_kurven(u0, u1, w_a, w_t, z_t, z_a, c, As, n=24, As_r=None):
    """3D-Kanten des Walm-Vordachs in Wandkoordinaten (u, z, w): zwei Grate (Traufecke -> Wand), Wandanschluss zwischen den Graten. Liste von (n, 3)-Arrays.
    As_r (30.11.2026): Walm-Ruecksprung rechts, wenn er vom linken (As) abweicht (unsymmetrisches Vordach)."""
    As_r = As if As_r is None else As_r
    t = np.linspace(0.0, 1.0, n); A = w_t - w_a; z = z_t + (z_a - z_t) * g_profil(t, c); w = w_t - t * A
    links = np.stack([u0 + t * As, z, w], 1); rechts = np.stack([u1 - t * As_r, z, w], 1)
    ua, ub = u0 + As, u1 - As_r; oben = np.stack([np.linspace(ua, ub, n), np.full(n, z_a), np.full(n, w_a)], 1) if ub > ua + 0.2 else np.zeros((0, 3))
    return [links, rechts, oben]


def traufe_kurven(u0, u1, w_t, z_t, n=40):
    """Traufkante vorn (u0..u1 bei w_t, z_t) und die zwei Seitentraufen bis 0,4 m zurueck (Ecken)."""
    return [np.stack([np.linspace(u0, u1, n), np.full(n, z_t), np.full(n, w_t)], 1)]


def flaechen(p, n=16):
    """Alle Dachflaechen der Hypothese p als 3D-Vierecke (Wandkoordinaten u, z, w): je Profilstufe ein Frontstreifen und zwei Walmseiten-Streifen
    (Seite = vom Grat bis an die Wand w_a, wie bauteile.vordach_walm baut). Ihre Vereinigung im Foto ist die Silhouette des Dachkoerpers."""
    t = np.linspace(0.0, 1.0, n + 1); A = p["w_t"] - p["w_a"]; z = p["z_t"] + (p["z_a"] - p["z_t"]) * g_profil(t, p["c"]); Q = []
    Al, Ar = p.get("As_l", p["As"]), p.get("As_r", p["As"])          # 30.11.2026: Walm links/rechts getrennt (unsymmetrisch), sonst As
    for i in range(n):
        a, b = t[i], t[i + 1]; wa, wb = p["w_t"] - a * A, p["w_t"] - b * A
        la, ra, lb, rb = p["u0"] + a * Al, p["u1"] - a * Ar, p["u0"] + b * Al, p["u1"] - b * Ar
        Q.append(np.array([(la, z[i], wa), (ra, z[i], wa), (rb, z[i + 1], wb), (lb, z[i + 1], wb)]))
        for ua, ub in ((la, lb), (ra, rb)): Q.append(np.array([(ua, z[i], wa), (ua, z[i], p["w_a"]), (ub, z[i + 1], p["w_a"]), (ub, z[i + 1], wb)]))
    return Q


class Foto:
    """Eine Kamera (kam.json-Eintrag) + Kantenabstandskarte im Ausschnitt um das Vordach (skaliert auf ~breite px)."""
    def __init__(s, name, K, pfad, welt, box_uzw, breite=700):
        import cv2
        s.name = name; s.K = K; s.welt = welt; s.ok = False
        x, y, d = s.proj_roh(welt(box_uzw))
        if (d <= 1.0).any(): return
        im = cv2.imread(pfad, cv2.IMREAD_GRAYSCALE)
        if im is None: return
        s.sj = im.shape[1] / float(K["W"]); x = x * s.sj; y = y * s.sj
        x0, x1, y0, y1 = int(x.min()) - 30, int(x.max()) + 30, int(y.min()) - 30, int(y.max()) + 30
        if x0 < 0 or y0 < 0 or x1 > im.shape[1] or y1 > im.shape[0]: return
        s.f = breite / float(x1 - x0); s.x0, s.y0 = x0, y0
        cr = cv2.resize(im[y0:y1, x0:x1], (breite, max(8, int((y1 - y0) * s.f))), interpolation=cv2.INTER_AREA)
        s.bild = cv2.GaussianBlur(cr, (0, 0), 1.5).astype(np.float32); s.streu = float(s.bild.std()) + 1.0; s.ok = s.streu > 8.0

    def proj_roh(s, X):
        K = s.K; R = np.array(K["Rn"]); t = np.array(K["tn"]); Xc = X @ R.T + t; d = Xc[:, 2]
        x = Xc[:, 0] / np.maximum(d, 0.3); y = Xc[:, 1] / np.maximum(d, 0.3); f = 1 + K["params"][3] * (x * x + y * y)
        return K["f"] * x * f + K["cx"], K["f"] * y * f + K["cy"], d

    def px(s, uzw):
        x, y, d = s.proj_roh(s.welt(uzw)); return (x * s.sj - s.x0) * s.f, (y * s.sj - s.y0) * s.f

    def bewerte(s, p, ring=4):
        """SILHOUETTEN-KONTRAST einer Hypothese p (dict u0, u1, w_a, w_t, z_t, z_a, c, As): Umriss des ganzen Dachkoerpers (Front + beide Walmseiten, tools/vordach_profil.flaechen)
        ins Foto projiziert; Guete = (Helligkeit im Saum ausserhalb - im Saum innerhalb, je ring px) / Streuung des Ausschnitts. Der Ring unter der Traufe zaehlt nicht (dort Traufkasten/Galerie).
        21.11.2026: Kantenabstand allein las die Ziegelreihen als Kanten (jede Hypothese auf dem Dach 'traf') -> Flaechenkontrast Dach (dunkel) gegen Wand/Himmel.
        22.11.2026: Umriss = Vereinigung aller Dachflaechen statt nur Grat-Polygon - bei schraegen Kameras ist auf der nahen Seite die Walmseite (Wandanschluss/Seitentraufe) der Umriss, nicht der Grat."""
        import cv2
        H, W = s.bild.shape
        Q = np.array(flaechen(p)); x, y = s.px(Q.reshape(-1, 3))                       # alle Ecken in einem Zug projizieren
        if x.min() < -5 or y.min() < -5 or x.max() > W + 5 or y.max() > H + 5: return -1.0
        PP = np.stack([x, y], 1).round().astype(np.int32).reshape(len(Q), 4, 2)
        if ZUSCHNITT_AN: return s._bewerte_zuschnitt(p, PP, ring)
        inn = np.zeros((H, W), np.uint8)
        for P_ in PP: cv2.fillPoly(inn, [P_], 1)
        k_ = np.ones((2 * ring + 1, 2 * ring + 1), np.uint8); aus = cv2.dilate(inn, k_) & (1 - inn); inn = inn & (1 - cv2.erode(inn, k_))   # nur der Saum beidseits des Umrisses
        ex, ey = s.px(np.array([[p["u0"], p["z_t"], p["w_t"]], [p["u1"], p["z_t"], p["w_t"]]]))
        if getattr(s, "_yx", None) is None or s._yx[0].shape != (H, W): s._yx = np.mgrid[0:H, 0:W]
        yy, xx = s._yx
        if abs(ex[1] - ex[0]) < 5: return -1.0
        ye = ey[0] + (xx - ex[0]) * (ey[1] - ey[0]) / (ex[1] - ex[0]); aus[yy > ye - 3] = 0      # nicht unter der Traufe
        inn[yy > ye - 3] = 0
        if inn.sum() < 50 or aus.sum() < 50: return -1.0
        return float((s.bild[aus > 0].mean() - s.bild[inn > 0].mean()) / s.streu)

    def _bewerte_zuschnitt(s, p, PP, ring):
        """04.12.2026 LAUFZEIT (Profil Kette 1130d/1204a: bauplan_vordach_profil 3,4-5,1 min auf EINEM Kern, ~100 000 bewerte()-Aufrufe, 70 % der Zeit in Ganzbild-
        Operationen auf dem 700 px breiten Ausschnitt: mgrid-Gerade, zwei Vergleichsmasken, Maskenmittel): dieselbe Rechnung nur im Rechteck um die Dachecken
        + (ring + 2) px. BITGLEICH (tools/test_vordach_zuschnitt.py, Zufallshypothesen gegen den Ganzbild-Weg): fillPoly ist verschiebungstreu (ganzzahliger Versatz,
        Rand = Bildrand oder Nullrand >= ring + 1), dilate/erode sehen im Rand nur Nullen, die Maskenpixel kommen in derselben Zeilenreihenfolge -> gleiches
        float32-Mittel. Kein GPU-Port: je Aufruf ~10^4 Pixel, ein GPU-Aufruf kostet mehr als die ganze Rechnung (Messung im Logbuch). Schalter RCPARK_VORDACH_ZUSCHNITT=0 = Ganzbild."""
        import cv2
        H, W = s.bild.shape; m_ = ring + 2
        x0, y0 = max(0, int(PP[..., 0].min()) - m_), max(0, int(PP[..., 1].min()) - m_)
        x1, y1 = min(W, int(PP[..., 0].max()) + m_ + 1), min(H, int(PP[..., 1].max()) + m_ + 1)
        if x1 <= x0 or y1 <= y0: return -1.0                                            # ganz ausserhalb: Ganzbild-Weg haette inn.sum() == 0 -> -1
        inn = np.zeros((y1 - y0, x1 - x0), np.uint8); off = np.array([x0, y0], np.int32)
        for P_ in PP: cv2.fillPoly(inn, [P_ - off], 1)
        k_ = np.ones((2 * ring + 1, 2 * ring + 1), np.uint8); aus = cv2.dilate(inn, k_) & (1 - inn); inn = inn & (1 - cv2.erode(inn, k_))
        ex, ey = s.px(np.array([[p["u0"], p["z_t"], p["w_t"]], [p["u1"], p["z_t"], p["w_t"]]]))
        if getattr(s, "_yx", None) is None or s._yx[0].shape != (H, W): s._yx = np.mgrid[0:H, 0:W]
        yy, xx = s._yx[0][y0:y1, x0:x1], s._yx[1][y0:y1, x0:x1]
        if abs(ex[1] - ex[0]) < 5: return -1.0
        ye = ey[0] + (xx - ex[0]) * (ey[1] - ey[0]) / (ex[1] - ex[0]); unter = yy > ye - 3; aus[unter] = 0; inn[unter] = 0
        if inn.sum() < 50 or aus.sum() < 50: return -1.0
        b_ = s.bild[y0:y1, x0:x1]
        return float((b_[aus > 0].mean() - b_[inn > 0].mean()) / s.streu)

    def traufe(s, p, a=3, b=12, n=60, ausserhalb=0.0):
        """TRAUFKANTE ALS FOTOKANTE (22.11.2026): mittlere Helligkeit im Band a..b px UEBER der projizierten Traufe (Dachhaut, vom Himmel beleuchtet) minus im Band darunter
        (Traufschatten / Traufkasten / Raehm), je Streuung. Vorher zaehlte unter der Traufe gar nichts -> die Traufe war frei und rutschte auf die Unterkante des Raehms
        (Schwabentor 1122a: 0,10 m vor der Galerie statt ~0,4 m). Bandbreite > Ziegelreihe, damit einzelne Ziegelkanten nicht gewinnen; vorzeichenrichtig, damit
        die Unterkante des dunklen Raehms vor hellerer Wand (umgekehrtes Vorzeichen) nicht gewinnt."""
        u = np.linspace(p["u0"] + 0.1, p["u1"] - 0.1, n); x, y = s.px(np.stack([u, np.full(n, p["z_t"]), np.full(n, p["w_t"])], 1))
        dx, dy = np.gradient(x), np.gradient(y); nn = np.hypot(dx, dy) + 1e-9; nx, ny = dy / nn, -dx / nn
        if ny.mean() > 0: nx, ny = -nx, -ny                                               # Normale nach oben im Bild
        H, W = s.bild.shape; ob, un = [], []
        if x.min() < 0 or y.min() < 0 or x.max() >= W or y.max() >= H: return ausserhalb
        if ZUSCHNITT_AN:   # 04.12.2026 Laufzeit: alle Abstaende a..b in EINEM Feld (statt 2 x (b - a + 1) Einzelaufrufen); gleiche Werte, gleiche Reihenfolge -> bitgleiches Mittel
            o_ = np.arange(a, b + 1)[:, None]
            ob = s.bild[np.clip((y + o_ * ny).round().astype(int), 0, H - 1), np.clip((x + o_ * nx).round().astype(int), 0, W - 1)]
            un = s.bild[np.clip((y + -o_ * ny).round().astype(int), 0, H - 1), np.clip((x + -o_ * nx).round().astype(int), 0, W - 1)]
            return float((np.mean(ob) - np.mean(un)) / s.streu)
        for o_ in range(a, b + 1):
            for sg, L_ in ((1, ob), (-1, un)):
                xx = np.clip((x + sg * o_ * nx).round().astype(int), 0, W - 1); yy = np.clip((y + sg * o_ * ny).round().astype(int), 0, H - 1); L_.append(s.bild[yy, xx])
        return float((np.mean(ob) - np.mean(un)) / s.streu)

    def guete(s, p, ring=4):
        """Silhouette + Traufkante (beide je Streuung des Ausschnitts); ring > 4 = breiter Saum/Band fuer die Grobsuche (glatteres Guetegebirge)."""
        b_ = s.bewerte(p, ring=ring)
        return b_ if b_ <= -1.0 else b_ + s.traufe(p, a=3, b=max(12, 2 * ring))


HOEHE_MIN = 0.15        # Traufkanten-Kontrast (je Streuung) ueber dem Kasten, ab dem ein Foto die Traufkante ueberhaupt zeigt (wie bisher fuer den Median)
MIN_FOTOS_ENDE = 3      # unabhaengige Fotos je Bauteilende (wie --min_fotos der Formfamilie)


def traufenden_konsens(enden, reichweite, fenster, min_fotos=MIN_FOTOS_ENDE):
    """07.12.2026 TOR125: ENDE EINER SEITE aus den Einzelfoto-Enden. enden = {foto: Ende in m neben dem Kasten oder None (Kante bis Suchrand)},
    reichweite = {foto: wie weit das Foto die Kante zusammenhaengend sieht (Suchrand = +inf)}. Ein Ende gilt als VERDECKT (Nachbarhaus/Rohr davor), wenn
    >= min_fotos ANDERE Fotos die Kante um mehr als ein Messfenster weiter sehen - eine gesehene Kante ist ein positiver Beleg, eine fehlende nicht (Verdeckung
    kann nur kuerzen; Verdecker liegen je Foto an anderer Stelle, Parallaxe). Ende = Median der unverdeckten Enden; < min_fotos -> None; Interquartilsabstand
    > fenster -> 'uneinig' -> None (nicht bauen). -> (ende|None, grund, {foto: Verdeckungsgrund})."""
    verdeckt = {}
    for f, e in enden.items():
        if e is None: continue
        n_w = sum(1 for g, r in reichweite.items() if g != f and r > e + fenster)
        if n_w >= min_fotos: verdeckt[f] = f"verdeckt: {n_w} andere Fotos sehen die Kante > {fenster:.2f} m weiter"
    frei = sorted(e for f, e in enden.items() if e is not None and f not in verdeckt)
    if len(frei) < min_fotos:
        return None, f"nur {len(frei)} Fotos sehen das Ende unverdeckt (< {min_fotos}; verdeckt {len(verdeckt)}, Kante bis Suchrand {sum(1 for e in enden.values() if e is None)})", verdeckt
    q1, q3 = np.percentile(frei, [25, 75])
    if q3 - q1 > fenster:
        return None, f"Fotos uneinig: Enden {frei[0]:+.2f}..{frei[-1]:+.2f} m, Quartilabstand {q3 - q1:.2f} > Messfenster {fenster:.2f} m -> nicht gebaut", verdeckt
    e = round(float(np.median(frei)), 3)
    return e, f"Median von {len(frei)} unverdeckten Fotos (Quartile {q1:+.2f}..{q3:+.2f}; verdeckt {len(verdeckt)})", verdeckt


def traufenden(FO, hyp, q, Kb, weit=1.2, schritt=0.05, h=0.15, anteil=0.5):
    """SEITLICHE ENDEN DER TRAUFKANTE aus den Fotos (22.11.2026): Traufkanten-Kontrast (Foto.traufe) je kurzem Abschnitt (u +- h) entlang der gemessenen Traufe
    von Kastenkante - weit bis Kastenkante + weit. dict(links, rechts = Ueberstand neben dem Kasten in m oder None, s = Mittel beider Seiten oder None, hoehe,
    profil (Median, nur Anzeige), je_foto, grund_links/grund_rechts, unsymmetrisch, paare).
    07.12.2026 TOR125 (Nord-Vordach rechts 1,4 m zu kurz nach anderer Fotowahl): bisher Ende = erste Unterschreitung des MEDIANS ueber alle Fotos von der Mitte aus -
    verdeckte Fotos (Nachbarhaus vor dem rechten Ende in 5-6 von 12) zogen den Median 1,2 m lang an die Schwelle, ein Foto mehr/weniger kippte das Ende.
    Jetzt JE FOTO: eigene Kantenhoehe (Median ueber den Kasten), Einzelende = wo die eigene Kante (>= anteil * Hoehe) von der Mitte aus aufhoert; je Seite
    traufenden_konsens (Verdeckung benannt, < 3 unverdeckte Fotos oder uneinig -> None = nicht gebaut); das Ende selbst dann wie bisher aus dem Median-Profil,
    aber ohne die verdeckten Abschnitte (seite_aus_median; Einzelenden rauschen +-0,25 m, der Median glaettet - ohne Verdeckung bitgleich zu vorher). Unsymmetrisch nur, wenn die Fotos, die BEIDE Enden unverdeckt sehen (>= MIN_FOTOS_ENDE), im
    Median um >= ASYM_MIN links/rechts verschieden sind (Differenz im selben Foto hebt dessen Lage-/Massstabsfehler auf)."""
    us = np.round(np.arange(Kb["u0"] - weit, Kb["u1"] + weit + 1e-6, schritt), 3); p = hyp(q)
    if FO is _W.get("FO") and _POOL[0] is not None: M = np.array(_pool_map(_w_traufe, [(i, p, us, h) for i in range(len(FO))]))      # je Foto eine Zeile im Pool (05.12.2026, bitgleich)
    else: M = np.array([[f_.traufe(dict(p, u0=u - h - 0.1, u1=u + h + 0.1), n=7, ausserhalb=np.nan) for u in us] for f_ in FO])
    M = M.reshape(len(FO), len(us))
    med = np.array([np.nanmedian(M[:, i]) if np.isfinite(M[:, i]).sum() >= 3 else np.nan for i in range(len(us))])
    innen = (us > Kb["u0"] + 0.3) & (us < Kb["u1"] - 0.3); hoehe = float(np.nanmedian(med[innen])) if np.isfinite(med[innen]).any() else 0.0
    fenster = 2 * (h + 0.1)                                                            # Laenge des Messabschnitts: kuerzere Unterschiede loest die Messung nicht auf
    erg = dict(links=None, rechts=None, s=None, hoehe=hoehe, profil=[[float(u), (None if not np.isfinite(m) else round(float(m), 3))] for u, m in zip(us, med)],
               je_foto=[], unsymmetrisch=False, paare=None, fenster=fenster)
    i0 = int(np.argmin(np.abs(us - 0.5 * (Kb["u0"] + Kb["u1"]))))
    end_l, end_r, rw_l, rw_r, hf_ = {}, {}, {}, {}, {}
    for f_, z in zip(FO, M):
        zi = z[innen]; hf = float(np.nanmedian(zi)) if np.isfinite(zi).any() else 0.0
        gut = np.nan_to_num(z, nan=-1.0) >= anteil * hf
        if hf < HOEHE_MIN or not gut[i0]:
            erg["je_foto"].append(dict(foto=f_.name, hoehe=round(hf, 3), links=None, rechts=None, grund="keine Traufkante ueber der Kastenmitte")); continue
        il = i0
        while il > 0 and gut[il - 1]: il -= 1
        ir = i0
        while ir < len(us) - 1 and gut[ir + 1]: ir += 1
        l_ = None if il == 0 else round(float(Kb["u0"] - (us[il] - schritt / 2)), 3); r_ = None if ir == len(us) - 1 else round(float((us[ir] + schritt / 2) - Kb["u1"]), 3)
        end_l[f_.name], end_r[f_.name] = l_, r_; hf_[f_.name] = hf
        rw_l[f_.name] = np.inf if l_ is None else l_; rw_r[f_.name] = np.inf if r_ is None else r_
        erg["je_foto"].append(dict(foto=f_.name, hoehe=round(hf, 3), links=l_, rechts=r_))
    if not end_l:
        erg.update(grund_links="kein Foto zeigt die Traufkante", grund_rechts="kein Foto zeigt die Traufkante"); return erg
    links, gl, vl = traufenden_konsens(end_l, rw_l, fenster); rechts, gr, vr = traufenden_konsens(end_r, rw_r, fenster)

    def seite_aus_median(ohne, rechts_):
        """Ende einer Seite wie bisher aus dem MEDIAN-Profil (glaettet das Rauschen der Einzelfoto-Enden), aber ohne die VERDECKTEN Abschnitte: in einem auf dieser
        Seite verdeckten Foto zaehlen jenseits seines Einzelendes nur die Stellen, an denen es die Kante sieht (fehlende Kante dort = Verdecker, kein Beleg)."""
        Ms = M.copy()
        for i, f_ in enumerate(FO):
            if f_.name not in ohne: continue
            e_ = (end_r if rechts_ else end_l)[f_.name]; jenseits = (us > Kb["u1"] + e_) if rechts_ else (us < Kb["u0"] - e_)
            Ms[i, jenseits & ~(np.nan_to_num(M[i], nan=-1.0) >= anteil * hf_[f_.name])] = np.nan
        md = np.array([np.nanmedian(Ms[:, i]) if np.isfinite(Ms[:, i]).sum() >= MIN_FOTOS_ENDE else np.nan for i in range(len(us))])
        hs = float(np.nanmedian(md[innen])) if np.isfinite(md[innen]).any() else 0.0
        g_ = np.nan_to_num(md, nan=-1.0) >= anteil * hs
        if hs < HOEHE_MIN or not g_[i0]: return None, f"Median der unverdeckten Fotos ohne Traufkante (Hoehe {hs:.2f})"
        i_ = i0
        if rechts_:
            while i_ < len(us) - 1 and g_[i_ + 1]: i_ += 1
            return (None, "Kante laeuft bis an den Suchrand") if i_ == len(us) - 1 else (round(float((us[i_] + schritt / 2) - Kb["u1"]), 3), "")
        while i_ > 0 and g_[i_ - 1]: i_ -= 1
        return (None, "Kante laeuft bis an den Suchrand") if i_ == 0 else (round(float(Kb["u0"] - (us[i_] - schritt / 2)), 3), "")
    if links is not None:
        links, g2 = seite_aus_median(vl, False); gl = gl.replace("Median von", "Median-Profil ohne Verdeckte; Einzelenden: Median von") + (f"; {g2}" if g2 else "")
    if rechts is not None:
        rechts, g2 = seite_aus_median(vr, True); gr = gr.replace("Median von", "Median-Profil ohne Verdeckte; Einzelenden: Median von") + (f"; {g2}" if g2 else "")
    for j in erg["je_foto"]:
        if j["foto"] in vl: j["verdeckt_links"] = vl[j["foto"]]
        if j["foto"] in vr: j["verdeckt_rechts"] = vr[j["foto"]]
    erg.update(links=links, rechts=rechts, grund_links=gl, grund_rechts=gr)
    if links is None or rechts is None: return erg
    # 07.12.2026 TOR125 (Bestenliste nach erstem Fix: linkes Ende 0,1 m zu weit in den Sandsteinpfeiler, x4.8y12.0z16.3): symmetrischer Ueberstand NICHT als Mittel
    # zweier unterschiedlich belegter Seiten (Quellen nicht mitteln; rechts 6 unverdeckte Fotos mit Stoerkanten jenseits des Endes 0,625, links 12 Fotos 0,425),
    # sondern die Seite mit mehr unverdeckten Fotos; gleich viele -> Mittel.
    n_l = sum(1 for f, e in end_l.items() if e is not None and f not in vl); n_r = sum(1 for f, e in end_r.items() if e is not None and f not in vr)
    s_roh = links if n_l > n_r else (rechts if n_r > n_l else 0.5 * (links + rechts))
    erg["s"] = round(float(np.clip(s_roh, 0.0, weit)), 3)
    erg["s_quelle"] = ("links" if n_l > n_r else ("rechts" if n_r > n_l else "Mittel")) + f" (unverdeckte Fotos links {n_l}, rechts {n_r})"
    d = [end_l[f] - end_r[f] for f in end_l if end_l[f] is not None and end_r.get(f) is not None and f not in vl and f not in vr]
    if len(d) >= MIN_FOTOS_ENDE:
        md = float(np.median(d)); erg["paare"] = dict(n=len(d), links_minus_rechts=round(md, 3))
        erg["unsymmetrisch"] = bool(abs(md) >= ASYM_MIN and abs(links - rechts) >= ASYM_MIN)
    else: erg["paare"] = dict(n=len(d), grund=f"nur {len(d)} Fotos sehen beide Enden unverdeckt -> symmetrisch (nicht belegt)")
    return erg


def kameras_vorrat(KA, welt, box_uzw, aussen, w_min, fdir):
    """GEOMETRISCHER VORRAT (bis 03.12.2026 Teil von 'fotos_waehlen'): Messvoraussetzungen der Silhouette - Foto vorhanden, Kamera vor der Fassade (w_C >= w_min),
    Vordach-Kasten GANZ im Bild (Foto() schneidet ihn aus), Blick nicht steiler als BLICK_UNTEN_MAX von unten (sonst Untersicht statt Umriss), Kasten mindestens
    BREITE_MIN_PX breit (Ausschnitt wird auf 700 px gebracht). -> Namen, groesste Abbildung zuerst. Die WAHL trifft tools/fotowahl.py (fotos_fuer_vordach)."""
    kand = []
    for nm, K in KA.items():
        if not os.path.exists(os.path.join(fdir, nm)): continue
        C = np.array(K["C"], float); wC = aussen(C)
        if wC < w_min: continue
        R = np.array(K["Rn"]); t = np.array(K["tn"]); X = welt(box_uzw); Xc = X @ R.T + t
        if (Xc[:, 2] <= 1.0).any(): continue
        x = K["f"] * Xc[:, 0] / Xc[:, 2] + K["cx"]; y = K["f"] * Xc[:, 1] / Xc[:, 2] + K["cy"]
        if x.min() < 0 or y.min() < 0 or x.max() > K["W"] or y.max() > K["H"]: continue
        hoch = np.degrees(np.arctan2(X[:, 2].mean() - C[2], max(wC, 0.1)))
        if hoch > BLICK_UNTEN_MAX: continue
        b = float(x.max() - x.min())
        if b >= BREITE_MIN_PX: kand.append((b, nm))
    return [nm for _, nm in sorted(kand, key=lambda k: (-k[0], k[1]))]


BLICK_UNTEN_MAX = 55.0   # Grad: Blick von unten (bis 03.12. in fotos_waehlen)
BREITE_MIN_PX = 250      # px: Vordach-Kasten im Foto mindestens so breit (bis 03.12. in fotos_waehlen)
STANDORT_MIN_M = 1.5     # m: je Standort ein Foto (bis 03.12. 'mindestabstand' in fotos_waehlen, jetzt fotowahl standort_min_m)
FOTOWAHL_AN = os.environ.get("RCPARK_VORDACH_FOTOWAHL", "1") != "0"


def fotos_fuer_vordach(KA, welt, box_uzw, aussen, w_min, max_fotos, fdir, o, d, n, uzw_kasten, objektname=None, log=print):
    """03.12.2026 EINE FOTOWAHL (tools/fotowahl.py, Waechter tools/test_eine_fotowahl.py): Vorrat (kameras_vorrat) -> fotowahl.vorrat_waehlen auf der
    Vordach-Front (Zone u/z des Kastens, Ebene w = Galeriefront) mit Schaerfe relativ zum Satz, m/px (Raster der Stufe: Kastenbreite / BREITE_MIN_PX), Blick,
    Stoermaske, je Standort ein Foto (STANDORT_MIN_M).
    Vorher: groesste Abbildung zuerst, KEINE Schaerfe/Verdeckung. -> (namen, aus {name: Grund}). Schalter RCPARK_VORDACH_FOTOWAHL=0 = alter Weg (Vergleich)."""
    import fotowahl as FW
    vor = kameras_vorrat(KA, welt, box_uzw, aussen, w_min, fdir)
    if not FOTOWAHL_AN:                                                    # alter Weg: groesste Abbildung zuerst, je Standort eins
        gew = []
        for nm in vor:
            C = np.array(KA[nm]["C"], float)
            if any(np.linalg.norm(C - np.array(KA[m]["C"], float)) < STANDORT_MIN_M for m in gew): continue
            gew.append(nm)
            if len(gew) >= max_fotos: break
        return gew, {}
    kams = {nm: FW.Kam.aus_kamjson(nm, KA[nm]) for nm in vor}
    (u0, u1), (z0, z1), (w0, w1), w_ref = uzw_kasten
    zone = FW.zone_fassade(o, d, n, u0, u1, z0, z1, w0, w1, w_ref)
    r = FW.vorrat_waehlen(vor, kams, zone, FW.bild_lader(kams, lambda nm: os.path.join(fdir, nm)),
                          FW.masken_lader(kams, objektname) if objektname else None, n=max_fotos, quelle="vordach_profil", standort_min_m=STANDORT_MIN_M,
                          aufl_max_m=(u1 - u0) / BREITE_MIN_PX)
    # 04.12.2026 (test_vordach_traufe rot: Kameras 22-48 m bei f 1600 = 1,7-3,0 cm/px, Kantenmass AUFLOESUNG_MAX_M 1,7 cm strich 3 von 4): die Stufe misst den
    # Umriss im auf 700 px gebrachten Ausschnitt mit Toleranz ~0,15 m - ihr Rechenraster ist Kastenbreite / BREITE_MIN_PX (dieselbe Grenze wie im Vorrat).
    if r["aus"]: log(f"  Fotowahl: {len(r['fotos'])} von {len(vor)} im Vorrat; raus: " + "; ".join(f"{k[-24:]} ({g})" for k, g in list(r["aus"].items())[:8]) + (" ..." if len(r["aus"]) > 8 else ""))
    return r["fotos"], r["aus"]


def kasten_oder_ersatz(g):
    """Seitliche Grenzen (u0, u1) des Vorbaus, an denen das Vordach haengt. 24.11.2026 (Nutzer: 'wir hatten schon mal einen viel besseren Stand' = Handstand schwab_v3
    mit geneigtem, geschweiftem Vordach; Kette 1122w-zc: vordach_profil.json 'fassaden: []'): messen() verlangte kanten_mass.kasten - bei duennen Vorbau-Kanten
    (ebenen_masse: keine zwei 'vollen' Linien) gab es keinen Kasten, das Profil wurde NIE gemessen und der Generator baute eine ebene Platte bzw. Hoehenfeld-Stufen.
    Ersatz (Guard): die Galerie-Breite aus dem Ebenen-Sweep (vorbauten_bauplan.galerie_messen, ebenfalls aus den Fotos) - die Grenzen sind nur Startwerte,
    Ueberstand/Grate/Profil misst die Foto-Silhouette. Ohne Galerie-Band mit Vordach: None (kein Vordach, wie bisher)."""
    Kb = (g.get("kanten_mass") or {}).get("kasten")
    if Kb: return dict(Kb, quelle="kanten_mass.kasten (Fotokanten)")
    G = g.get("galerie") or {}
    if not G.get("vordach") or G.get("u0") is None or G.get("u1") is None: return None
    u0, u1 = float(G["u0"]), float(G["u1"])
    if not (np.isfinite(u0) and np.isfinite(u1)) or u1 - u0 < 1.0: return None          # degeneriert: kein Ersatz
    return dict(u0=u0, u1=u1, breite=round(u1 - u0, 3), quelle="Ersatz: Galerie-Band des Ebenen-Sweeps (kein Kanten-Kasten)")


# 05.12.2026 LAUFZEIT LZ1 (bauplan_vordach_profil 104 s, 1,6 Kerne, ~105 000 bewerte()-Aufrufe im Koordinatenabstieg): die Kandidaten EINES Suchschritts (Startgitter, ein Wert je Groesse,
# ein Wertepaar) sind voneinander unabhaengig - q2 unterscheidet sich von q nur in den gerade durchlaufenen Groessen - und werden im Prozess-Pool (fork, Kind erbt Fotos/Hypothesen
# ohne Pickle) bewertet; die Auswahl danach laeuft in derselben Reihenfolge mit demselben ">" wie seriell -> BITGLEICHES Ergebnis (Test tools/test_vordach_pool.py).
# Schalter RCPARK_VORDACH_POOL=N (Standard: min(8, freie Kerne); 1 = seriell wie vorher). Kein GPU-Port: je Aufruf ~10^4 Pixel (Messung im Logbuch 04.12.).
_W = {}; _POOL = [None]


def _w_ges(a):
    ring, q_ = a; _W["RING"][0] = ring; return _W["ges"](q_)


def _w_traufe(a):
    i, p, us, h = a; f_ = _W["FO"][i]; return [f_.traufe(dict(p, u0=u - h - 0.1, u1=u + h + 0.1), n=7, ausserhalb=np.nan) for u in us]


def _w_je(a):
    i, q_, asym_ = a; return _W["je"](i, q_, asym_)


def _pool_starten():
    n = int(os.environ.get("RCPARK_VORDACH_POOL", "0") or 0)
    if n <= 0:
        try: n = min(8, len(os.sched_getaffinity(0)))
        except Exception: n = min(8, os.cpu_count() or 1)
    if n <= 1 or _POOL[0] is not None: return None
    try:
        import multiprocessing as mp, cv2
        _W["cv2_threads"] = cv2.getNumThreads(); cv2.setNumThreads(1)      # VOR dem fork im Elternprozess: ein Kind, das cv2-Threads umstellt/nutzt, haengt (Fadenpool des Elternprozesses fehlt im Kind)
        _POOL[0] = mp.get_context("fork").Pool(n)
    except Exception as ex: print(f"WARNUNG vordach_profil: Prozess-Pool nicht startbar ({type(ex).__name__}: {str(ex)[:80]}) - seriell (gleiches Ergebnis, langsamer)", flush=True); _POOL[0] = None
    return _POOL[0]


def _pool_beenden():
    if _POOL[0] is not None:
        try: _POOL[0].terminate(); _POOL[0].join()
        except Exception: pass
        _POOL[0] = None
        try:
            import cv2; cv2.setNumThreads(_W.get("cv2_threads", 0))
        except Exception: pass


def _pool_map(fn, args):
    """Wie map(), im Pool wenn vorhanden. Fehler/Absturz im Pool -> LAUTE Warnung, serieller Rest (gleiches Ergebnis)."""
    P = _POOL[0]
    if P is not None and len(args) >= 4:
        try: return P.map(fn, args, chunksize=max(1, len(args) // (4 * P._processes)))
        except Exception as ex:
            print(f"WARNUNG vordach_profil: Pool gescheitert ({type(ex).__name__}: {str(ex)[:100]}) - ab jetzt seriell (gleiches Ergebnis, langsamer)", flush=True); _pool_beenden()
    return [fn(a) for a in args]


def messen(F, g, KA, fdir, max_fotos=16, min_fotos=3, log=print, objektname=None):
    try: return _messen(F, g, KA, fdir, max_fotos, min_fotos, log, objektname)
    finally: _pool_beenden()


def _messen(F, g, KA, fdir, max_fotos=16, min_fotos=3, log=print, objektname=None):
    """Ein Vordach (Gruppe g der Fassade F aus vorbauten_auto.json mit kanten_mass.kasten und galerie.vordach) messen. dict oder None."""
    KM = g.get("kanten_mass") or {}; G = g.get("galerie") or {}; V = G.get("vordach"); Kb = kasten_oder_ersatz(g)
    if not (V and Kb): return None
    o = np.array(F["o"], float); d = np.array(F["d"], float); n = np.array(F["n"], float)
    # 22.11.2026 (Schwabentor-1122: Wand im Kamerarahmen geneigt, fassade_tiefe 'wand_ebene'): gemessen wird im Kamerarahmen an der OERTLICHEN Wand (Versatz kipp_),
    # ausgegeben im Baurahmen (w_wand der Fassade) - sonst saesse das Vordach um Neigung x Hoehe versetzt.
    NE_ = F.get("wand_ebene"); kipp_ = float(NE_["b_u"] * (0.5 * (Kb["u0"] + Kb["u1"]) - NE_["u_ref"]) + NE_["c_z"] * (float(V["z_traufe"]) - NE_["z_ref"])) if NE_ else 0.0
    ww = float(F.get("w_wand", 0.0)) + kipp_
    welt = lambda P: np.stack([o[0] + P[:, 0] * d[0] + P[:, 2] * n[0], o[1] + P[:, 0] * d[1] + P[:, 2] * n[1], P[:, 1]], 1)
    aussen = lambda C: float((C[:2] - o) @ n)
    wf = ww + float(KM.get("ausladung", g["koerper"]["w_median"])); z_t, z_a = float(V["z_traufe"]), float(V["z_anschluss"])
    box = np.array([[u, z, w] for u in (Kb["u0"] - 1.0, Kb["u1"] + 1.0) for z in (z_t - 0.6, z_a + 0.8) for w in (ww, wf + 1.0)])
    nm_, fw_aus = fotos_fuer_vordach(KA, welt, box, aussen, wf + 3.0, max_fotos, fdir, o, d, n,
                                        ((Kb["u0"] - 1.0, Kb["u1"] + 1.0), (z_t - 0.6, z_a + 0.8), (ww, wf + 1.0), wf), objektname, log)
    FO = [f_ for f_ in (Foto(nm, KA[nm], os.path.join(fdir, nm), welt, box) for nm in nm_) if f_.ok]
    log(f"  Fotos gewaehlt {len(nm_)}, mit Kanten {len(FO)}: {', '.join(f_.name[-20:] for f_ in FO)}")
    if len(FO) < min_fotos: return dict(belegt=False, grund=f"nur {len(FO)} Fotos", fotos=[f_.name for f_ in FO], fotowahl_aus=fw_aus)
    # Koordinatenabstieg ueber alle Groessen (Startwerte = Sweep/Kanten: Traufe, Anschluss, Front); Guete = Summe Silhouettenkontrast ueber alle Fotos
    # 22.11.2026: Traufe bis 1,5 m vor die Galeriefront / 1,2 m seitlich (vorher 0,8 m: Schranke knapp ueber dem Befund), Traufhoehe +-0,6 m um das Sweep-Band
    B = dict(w_t=np.round(np.arange(wf, wf + 1.51, 0.05), 3), z_t=np.round(np.arange(z_t - 0.6, z_t + 0.61, 0.05), 3), s=np.round(np.arange(0.0, 1.21, 0.05), 3),
             z_a=np.round(np.arange(z_a - 0.4, z_a + 0.61, 0.05), 3), c=C_GITTER, k=np.round(np.arange(-0.5, min(2.5, 0.45 * (Kb["u1"] - Kb["u0"])) + 1e-6, 0.125), 3))
    # 22.11.2026: gesucht wird k = Gratkopf-Einrueckung gegen die Kastenkante (As = k + s) statt As: so verschiebt der seitliche Ueberstand s nur den Gratfuss
    # (Traufecke), der im Foto gut sichtbare Gratkopf an der Wand bleibt stehen. Mit As als Groesse hingen s und As fest aneinander (Nebenoptimum seitlich 0,20 statt 0,35).
    q = dict(w_t=wf + 0.25, z_t=z_t, s=0.15, z_a=z_a, c=0.0, k=0.45)
    def hyp(q_):
        if "sl" in q_:     # 30.11.2026 UNSYMMETRISCH: Traufenden links/rechts und Gratkopf links/rechts getrennt (Schwabentor: Traufkante endet links 0,43 m neben, rechts 0,28 m innerhalb des Kastens)
            return dict(u0=Kb["u0"] - q_["sl"], u1=Kb["u1"] + q_["sr"], w_a=ww, w_t=q_["w_t"], z_t=q_["z_t"], z_a=q_["z_a"], c=q_["c"], As=q_["kl"] + q_["sl"], As_l=q_["kl"] + q_["sl"], As_r=q_["kr"] + q_["sr"])
        return dict(u0=Kb["u0"] - q_["s"], u1=Kb["u1"] + q_["s"], w_a=ww, w_t=q_["w_t"], z_t=q_["z_t"], z_a=q_["z_a"], c=q_["c"], As=q_["k"] + q_["s"])
    RING = [4]
    def ges(q_):
        h_ = hyp(q_)
        if min(h_.get("As_l", h_["As"]), h_.get("As_r", h_["As"])) < 0 or h_["u1"] - h_["u0"] < h_.get("As_l", h_["As"]) + h_.get("As_r", h_["As"]) + 0.2: return -9.0
        return float(np.mean([f_.guete(h_, ring=RING[0]) for f_ in FO]))
    def sg_foto(i_f, q_, asym_):          # Guetematrix EINES Fotos (unabhaengig von den anderen -> Pool, 05.12.2026)
        f_ = FO[i_f]
        if asym_: return np.array([[f_.guete(hyp(dict(q_, c=float(c_))))] for c_ in C_GITTER])
        return np.array([[(f_.guete(hyp(dict(q_, c=float(c_), k=float(a_)))) if a_ + q_["s"] >= 0 else -9.0) for a_ in B["k"]] for c_ in C_GITTER])
    _W["je"] = sg_foto
    _W["ges"] = ges; _W["RING"] = RING; _W["FO"] = FO; _pool_starten()
    def ges_viele(qs):
        """Guete je Kandidat in Reihenfolge (aktueller RING; Pool, wenn vorhanden)."""
        if _POOL[0] is None or len(qs) < 4: return [ges(q_) for q_ in qs]
        return _pool_map(_w_ges, [(RING[0], q_) for q_ in qs])
    # 22.11.2026 STARTSUCHE statt fester Startwerte: grobes Gitter ueber Traufausladung, seitlichen Ueberstand, Gratkopf und Krummheit (gekoppelt - Traufecke,
    # Grat und Schweifung zeichnen dieselbe Umrisslinie); Traufhoehe je Ausladung aus der Traufkante allein (schnell, ohne Silhouette). Der Abstieg von festen
    # Startwerten (Traufe 0,25 m vor der Front, c 0) blieb synthetisch bei gerade/seitlich 0,05 haengen, obwohl die wahre Form im Foto besser passte.
    def zt_zu(w_):
        zz = [(float(np.mean([f_.traufe(hyp(dict(q, w_t=w_, z_t=z_))) for f_ in FO])), float(z_)) for z_ in B["z_t"]]; return max(zz)[1]
    kand = []; RING[0] = 10; Q2 = []
    for w_ in B["w_t"][::6]:
        z_ = zt_zu(float(w_))
        for s_ in B["s"][::4]:
            for k_ in B["k"][::4]:
                for c_ in C_GITTER[3::3]:
                    Q2.append(dict(q, w_t=float(w_), z_t=z_, s=float(s_), k=float(k_), c=float(c_)))
    kand = list(zip(ges_viele(Q2), Q2))
    kand.sort(key=lambda e: -e[0]); q = kand[0][1]
    log(f"  Startsuche {len(kand)} Hypothesen: beste Traufe w {q['w_t']:.2f} z {q['z_t']:.2f}, seitlich {q['s']:.2f}, Gratkopf {q['k']:.2f}, c {q['c']:+.1f} (Guete {kand[0][0]:.3f})")
    def abstieg(q, ringe, frei):
        """Koordinatenabstieg ueber die Groessen in 'frei' (+ gekoppelte Paare), je Saumbreite in 'ringe' (grob -> fein). (q, Guete, Runden)"""
        for RING[0] in ringe:
            g_b = ges(q)
            for runde in range(5):
                alt = dict(q)
                for k_ in [k_ for k_ in ("s", "w_t", "z_t", "z_a", "k", "kl", "kr", "c") if k_ in frei]:
                    Q2 = [dict(q, **{k_: float(v_)}) for v_ in B[k_]]; G2 = ges_viele(Q2)        # Kandidaten einer Groesse unabhaengig (nur k_ ueberschrieben)
                    for q2, g2 in zip(Q2, G2):
                        if g2 > g_b + 1e-9: g_b, q = g2, q2
                # 22.11.2026: gekoppelte Paare gemeinsam (grob, jeder 2. Gitterwert): Traufhoehe <-> Traufausladung (von unten gesehen fast dieselbe Bildlage),
                # Krummheit <-> Gratkopf, seitlicher Ueberstand <-> Gratkopf. Einzeln blieb der Abstieg im Nebenoptimum haengen (synthetisch: seitlich 0,40 statt 0,10, Traufe 10 cm zu tief).
                for k1, k2 in [pp for pp in (("z_t", "w_t"), ("c", "k"), ("s", "k"), ("c", "kl"), ("c", "kr")) if pp[0] in frei and pp[1] in frei]:
                    Q2 = [dict(q, **{k1: float(v1), k2: float(v2)}) for v1 in B[k1][::2] for v2 in B[k2][::2]]; G2 = ges_viele(Q2)
                    for q2, g2 in zip(Q2, G2):
                        if g2 > g_b + 1e-9: g_b, q = g2, q2
                if q == alt: break
        return q, g_b, runde
    # 22.11.2026: dann Abstieg grob -> fein: erst breiter Saum (10 px, glattes Guetegebirge), dann der scharfe Saum (4 px).
    q, g_b, runde = abstieg(q, (10, 4), ("s", "w_t", "z_t", "z_a", "k", "c"))
    # 22.11.2026 TRAUFENDEN ALS FOTOKANTE: seitlicher Ueberstand = wo die Traufkante (Dachhaut oben hell, Schatten unten dunkel) links/rechts aufhoert
    # (Median ueber alle Fotos je 0,1-m-Abschnitt, Ende = Abfall unter die halbe Hoehe der Kante ueber dem Kasten). Die Silhouette allein sieht die duennen Ecken
    # kaum (Sandstein-Ecklisenen dahinter sind so dunkel wie das Dach) - Schwabentor 1122a: seitlich 0,05 m gemessen, Traufkante endet aber ~0,4 m neben dem Kasten.
    TE = traufenden(FO, hyp, q, Kb)
    log(f"  Traufenden im Foto: links {TE['links']} rechts {TE['rechts']} m neben dem Kasten (Kantenhoehe {TE['hoehe']:.2f})")
    if TE["links"] is None or TE["rechts"] is None: log(f"  Traufenden nicht belegt: links {TE.get('grund_links')}; rechts {TE.get('grund_rechts')} -> seitlich aus der Silhouette")
    log(f"  Traufenden je Foto: links {TE.get('grund_links')}; rechts {TE.get('grund_rechts')}; Paare {TE.get('paare')}")
    asym = bool(TE.get("unsymmetrisch")) and os.environ.get("OHNE_VORDACH_ASYM") != "1"     # 07.12.2026 TOR125: nur paarweise belegt (traufenden)
    g_sym = None
    if TE["s"] is not None:
        q = dict(q, s=float(TE["s"])); q, g_b, runde = abstieg(q, (4,), ("w_t", "z_t", "z_a", "k", "c"))
    Q2 = [dict(q, c=float(c_), k=float(a_)) for c_ in C_GITTER for a_ in B["k"]]; G2 = ges_viele(Q2)   # Abschluss: c und Gratkopf gemeinsam (gekoppelt: krummer Grat <-> Ruecksprung)
    for q2, g2 in zip(Q2, G2):
        if g2 > g_b + 1e-9: g_b, q = g2, q2
    if asym:
        # 30.11.2026 (Koordinator: Vordach-Silhouette bei allen Modellen gelb; Projektion Stand 032940 in 113130/113106/113233: rechter Grat und rechte Traufecke
        # ~0,5 m neben dem Dach im Foto, links passt): Traufenden links/rechts aus der Traufkante (traufenden) NICHT mehr mitteln, Gratkopf links/rechts getrennt
        # suchen. Symmetrie war eine ANNAHME des Bausteins. Gewaehlt nur, wenn die Silhouette ueber alle Fotos besser ist als symmetrisch.
        B["kl"] = B["kr"] = np.round(np.arange(-0.5, 2.51, 0.0625), 4); g_sym, q_sym = g_b, dict(q)
        qa = dict(q, sl=float(TE["links"]), sr=float(TE["rechts"])); qa["kl"] = q["k"] + q["s"] - qa["sl"]; qa["kr"] = q["k"] + q["s"] - qa["sr"]
        qa.pop("s"); qa.pop("k")
        qa, g_a, runde = abstieg(qa, (4,), ("w_t", "z_t", "z_a", "kl", "kr", "c"))
        log(f"  UNSYMMETRISCH: Traufenden links {qa['sl']:+.2f} rechts {qa['sr']:+.2f}, Walm links {qa['kl'] + qa['sl']:.2f} rechts {qa['kr'] + qa['sr']:.2f} m, c {qa['c']:+.1f}, Guete {g_a:.3f} (symmetrisch {g_sym:.3f})")
        if g_a > g_sym + ASYM_GEWINN_MIN: q, g_b = qa, g_a
        else: asym = False; log("  -> symmetrisch bleibt (unsymmetrisch nicht deutlich besser)")
    H_ = hyp(q)
    log(f"  Silhouette (Runde {runde + 1}): Traufe w {q['w_t']:.2f} z {q['z_t']:.2f} (Front {wf:.2f}), u {H_['u0']:.2f}..{H_['u1']:.2f}, Anschluss z {q['z_a']:.2f}, c {q['c']:+.1f}, As {H_.get('As_l', H_['As']):.2f}/{H_.get('As_r', H_['As']):.2f}, Kontrast {g_b:.3f}")
    # Familie je Foto: bestes (c, As) bei sonst gemeinsamen Werten
    je = []
    SGS = _pool_map(_w_je, [(i_f, q, asym) for i_f in range(len(FO))])
    for f_, Sg in zip(FO, SGS):
        if asym:          # je Foto nur die Krummheit (Gratkoepfe gemeinsam gemessen)
            i_, j_ = int(np.argmax(Sg[:, 0])), 0; As_f = H_.get("As_l", H_["As"])
        else:
            i_, j_ = np.unravel_index(np.argmax(Sg), Sg.shape); As_f = float(B["k"][j_] + q["s"])
        je.append(dict(foto=f_.name, c=float(C_GITTER[i_]), As=round(As_f, 3), familie=familie(C_GITTER[i_]), guete=round(float(Sg[i_, j_]), 3),
                       guete_gerade=round(float(Sg[int(np.argmin(np.abs(C_GITTER))), j_]), 3)))
    am_rand = [k_ for k_ in ("s", "w_t", "z_t", "z_a", "kl", "kr") if k_ in q and q[k_] in (float(B[k_][0]), float(B[k_][-1])) and not (k_ == "s" and q[k_] == 0.0)]
    g_tr = float(np.mean([f_.traufe(hyp(q)) for f_ in FO]))
    s_ = round(float(q["s"] if "s" in q else 0.5 * (q["sl"] + q["sr"])), 3)
    log(f"  Traufkante im Foto (Band oben - unten) {g_tr:.3f}, Ueberstand vor der Galeriefront {q['w_t'] - wf:.2f} m, seitlich {s_:.2f} m" + (f"; AM SUCHRAND: {', '.join(am_rand)}" if am_rand else ""))
    c_b = q["c"]; fam = familie(c_b); n_fam = sum(1 for e in je if e["familie"] == fam); gerade = ges(dict(q, c=0.0)); belegt = n_fam >= min_fotos
    log(f"  Profil: {fam} ({n_fam}/{len(FO)} Fotos einzeln gleich), Kontrast {g_b:.3f} gegen gerade {gerade:.3f}")
    c_gem = float(q["c"]); nicht_gebaut = None
    if not belegt:
        # P1-L 17.12.2026 (MM88, Klasse MESSMODELL != BAUMODELL): Rueckfall 'gerade' baut c 0 - die uebrigen Masse (Traufe, Anschluss, Walm) waren aber an c_best
        # angepasst (wie Laterne: Krempe flach gemessen, Schuerze gebaut). Darum mit c 0 NEU anpassen (gleiches Abstiegsverfahren); Test tools/test_mess_gleich_bau.py R4.
        c_b = 0.0
        if abs(c_gem) > 1e-9:
            frei_ = tuple(k_ for k_ in ("s", "sl", "sr", "w_t", "z_t", "z_a", "k", "kl", "kr") if k_ in q)
            q, g_b, runde = abstieg(dict(q, c=0.0), (4,), frei_); H_ = hyp(q)
            log(f"  Rueckfall gerade: Masse mit c 0 neu angepasst (Guete {g_b:.3f}): Traufe w {q['w_t']:.2f} z {q['z_t']:.2f}, Anschluss z {q['z_a']:.2f}")
            if g_b <= -9.0: nicht_gebaut = "Rueckfall gerade ohne gueltige Hypothese"
    w_t, z_t, z_a = q["w_t"], q["z_t"], q["z_a"]; u0, u1 = H_["u0"], H_["u1"]; A = w_t - ww
    As_b = round(float(H_.get("As_l", H_["As"])), 3); As_r_b = round(float(H_.get("As_r", H_["As"])), 3)
    ww, w_t, wf = ww - kipp_, w_t - kipp_, wf - kipp_      # zurueck in den Baurahmen (A und Hoehen unveraendert)
    t = np.linspace(0, 1, 13); prof = [[round(float(w_t - x * A), 3), round(float(z_t + (z_a - z_t) * g_profil(x, c_b)), 3)] for x in t]
    return dict(id=F.get("id"), u0=round(u0, 3), u1=round(u1, 3), w_wand=ww, w_t=round(float(w_t), 3), z_t=round(z_t, 3), z_a=round(z_a, 3), c=c_b, c_angepasst=float(q["c"]), c_bestes=c_gem, nicht_gebaut=nicht_gebaut, As=As_b, As_r=As_r_b, unsymmetrisch=bool(asym), guete_symmetrisch=(None if g_sym is None else round(g_sym, 3)), familie=fam if belegt else "gerade",
                familie_gemessen=fam, fotos_familie=n_fam, fotos=[f_.name for f_ in FO], guete=round(g_b, 3), guete_gerade=round(gerade, 3),
                je_foto=je, fotowahl_aus=fw_aus, profil=prof, belegt=belegt, ueberstand_seitlich=s_, kasten_quelle=Kb.get("quelle"), front=round(wf, 3), ueberstand_front=round(float(w_t - wf), 3), guete_traufe=round(g_tr, 3), am_suchrand=am_rand,
                traufenden=dict(links=TE["links"], rechts=TE["rechts"], hoehe=round(TE["hoehe"], 3), grund_links=TE.get("grund_links"), grund_rechts=TE.get("grund_rechts"), paare=TE.get("paare"), s_quelle=TE.get("s_quelle"),
                                je_foto=TE.get("je_foto"), quelle="Traufkante je Foto, Ende = Median der unverdeckten Einzelfoto-Enden (07.12. TOR125); " + ("links/rechts getrennt gebaut (unsymmetrisch, paarweise belegt)" if asym else "s = Mittel links/rechts (Vordach symmetrisch gebaut)")), sweep=dict(z_traufe=float(V["z_traufe"]), z_anschluss=float(V["z_anschluss"])),
                annahme=("" if belegt else f"Familie nicht von >= {min_fotos} Fotos belegt -> gerade; ") + "Seitenflaechen mit demselben Profil wie die Front (auf As skaliert); Ziegel glatt (Reihen < 0,8 mm im Druck); Eckzier (Spitzen) nicht gebaut"), FO


def kontrollbild(pfad, erg, FO, n=5):
    import cv2
    teile = []
    for f_ in FO[:n]:
        b = cv2.cvtColor(f_.bild.astype(np.uint8), cv2.COLOR_GRAY2BGR)
        for fa, c, col in (("gerade", 0.0, (255, 160, 0)), ("mess", erg["c"], (0, 0, 255))):
            for k in walm_kurven(erg["u0"], erg["u1"], erg["w_wand"], erg["w_t"], erg["z_t"], erg["z_a"], c, erg["As"], As_r=erg.get("As_r")) + traufe_kurven(erg["u0"], erg["u1"], erg["w_t"], erg["z_t"]):
                if len(k): x, y = f_.px(k); cv2.polylines(b, [np.stack([x, y], 1).astype(np.int32)], False, col, 1)
        cv2.putText(b, f_.name[-22:], (4, 16), 0, 0.45, (255, 0, 255), 1); h = 420; teile.append(cv2.resize(b, (int(b.shape[1] * h / b.shape[0]), h)))
    if teile: cv2.imwrite(pfad, np.hstack(teile))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("kanten"); ap.add_argument("--fotos"); ap.add_argument("--aus")
    ap.add_argument("--max_fotos", type=int, default=16); ap.add_argument("--min_fotos", type=int, default=3); a = ap.parse_args()
    od = os.path.dirname(os.path.abspath(a.objekt)); vj = os.path.join(od, "audit", "vorbauten_auto.json")
    if not os.path.exists(vj): print("keine audit/vorbauten_auto.json"); return 3
    KA = json.load(open(os.path.join(a.kanten, "kam.json"))); fdir = a.fotos or next((q_ for q_ in (os.path.join(a.kanten, "zusatz", "bilder"), os.path.join(os.path.dirname(os.path.abspath(a.kanten)), "fotos")) if os.path.isdir(q_)), "")      # 28.11.2026: Zusatzfotos (gesamtkette.kanten_mit_zusatz)
    aus = a.aus or os.path.join(od, "audit", "vordach_profil.json"); E = []
    for F in json.load(open(vj)).get("fassaden", []):
        for gi, g in enumerate(F.get("gruppen", [])):
            print(f"Fassade {F.get('id')} Gruppe {gi}:"); r = messen(F, g, KA, fdir, a.max_fotos, a.min_fotos, objektname=os.path.basename(od))
            if r is None: print("  kein Vordach (galerie.vordach oder Kasten/Galerie-Breite fehlen)"); continue
            if isinstance(r, dict): E.append(dict(id=F.get("id"), gruppe=gi, **r)); continue
            erg, FO = r; erg["gruppe"] = gi; E.append(erg); kontrollbild(aus[:-5] + ".jpg", erg, FO)
    json.dump(dict(quelle="tools/vordach_profil.py (Grate/Traufe aus Fotokanten, SfM-Kameras kanten/kam.json)", fassaden=E), open(aus, "w"), indent=1)
    print("->", aus); return 0 if any(e.get("profil") for e in E) else 3


if __name__ == "__main__":
    sys.exit(main())
