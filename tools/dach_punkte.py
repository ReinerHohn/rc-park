#!/usr/bin/env python3
"""dach_punkte.py <objekt.json> [--schreiben] [--bild PFAD] [--max_kameras N] [--laser/--ohne_laser] - ZELTDACH AUS TRIANGULIERTEN FOTOKANTEN-PUNKTEN (Vektor statt Huelle).

Anlass 29.11.2026 (BEWEIS in modelle/PLAN_HANDMODELL_IN_KETTE.md, Stand 1129a/032940): die Kette baute das Zeltdach als Sichthuelle (dach_aus_fotos.py, "Huelle >= Koerper,
Einbuchtungen unsichtbar") + Wolken-Schichtprofil; Modell +1,25 m ueber dem DOM1-Laser, konkaver Knick (Aufschiebling) mathematisch unmoeglich. Das Handmodell V3
(modelle/schwab_v3_gen.py ~162-181) triangulierte 4 Traufecken + Gratknick als PUNKTE und baute Ringe (hull_points) zwischen Achse und Ecken. Dies ist dieses Rezept
automatisch (keine Handwerte), generisch fuer jedes Zelt-/Walmdach mit rechteckigem Grundriss und Aufsatz/Spitze in der Mitte:
  1. Kameras messprotokoll/K-*.json (Guete/Plausibilitaet wie dach_aus_fotos), Himmelsmaske aus dem Cache audit/himmel_cache (dach_aus_fotos.himmel_laden).
  2. Je Foto die OBERKONTUR (erste Nicht-Himmel-Zeile je Spalte im Dachfenster, duenne Draehte weg per Oeffnung). Vom Achsenpixel nach aussen laufen: die letzte
     Spalte, in der das Dach noch steht, ist die TRAUFECKE (Konturende) -> ein Strahl je Seite und Foto.
  3. Traufecken = Konsenspunkt vieler Strahlen (RANSAC aus Strahlpaaren mit Schnittwinkel, Inlier per Rueckprojektionsfehler in px, Nachschaerfen + MAD-Ausreisser).
     Suchbereich um die Vorlage aus dach_profil.json (nur Zuordnung, nicht Gestalt). Je Ecke: Fotozahl, Restfehler, Streuung.
  4. Wandecken (Ueberstand) = senkrechte Turmkanten: aeusserste Nicht-Himmel-Spalte in einem Hoehenband unter der Traufe -> Strahl; im Grundriss geschnitten (2D-Konsens).
     Ueberstand je Seite = Abstand Traufkante - Wandkante entlang der Seitennormalen (beides aus Fotos).
  5. GRATPROFIL: je Foto die Grate, die Umrisslinie sind (Vorzeichenwechsel der Sichtbarkeit der Nachbarflaechen am Vorlage-Zelt aus den gemessenen Ecken), deren
     Konturspalten -> Strahl geschnitten mit der senkrechten Gratebene (Achse-Ecke) -> (s = Anteil des Achsabstands, z). Kein Huellenschnitt: jeder Strahl liegt
     tangential am Grat, ein konkaver Knick bleibt sichtbar. Je s-Fach Median aller Fotos (MAD), dann Polygonzug mit 0/1/2 Knicken (Modellwahl: Gewinn >= KNICK_GEWINN).
  6. Ringe (V3-Bauweise): Ring s=1 = die 4 Traufecken, Ringe an den Knicken und am oberen Ende (S_OBEN, darueber Aufsatz/Laterne) homothetisch zur Achse.
  7. Tore: (a) Rueckprojektion: Oberkontur je Foto gegen Punktedach UND gegen das bisherige Dach (flaeche_foto-Ringe bzw. Huellenprofil) -> mittlerer Konturfehler in m;
     (b) Laser DOM1 nur Hoehen-Veto (Median Punktedach x k - Laser auf Flaechenpixeln, > tol = ROT; k + Bodenbezug per tools/rahmen_absolut.py, TOR80). gewaehlt = gueltig UND Laser gruen UND Konturfehler <= bisheriges Dach.
Ausgabe: audit/dach_punkte.json (+ Bild audit/dach_punkte.jpg mit --bild), --schreiben: Block 'punkte_foto' in audit/dach_profil.json (bauteile.dach_aus_profil baut
ihn ueber bauteile.zeltdach_aus_punkten, wenn 'gewaehlt'). rc 0 gewaehlt, 3 gemessen aber nicht gewaehlt (Tor rot/schlechter), 2 nicht messbar (zu wenige Fotos/Punkte).
Grenzen: rechteckiger Grundriss mit 4 Graten (Zelt/Walm mit kurzem First als Zelt); Gauben/Giebel nicht; Profil gemeinsam fuer alle 4 Grate (je Grat nur Bericht).
Verwandt: tools/dachflaeche_aus_umriss.py (Fotoflaeche per Analyse durch Synthese), tools/dach_aus_fotos.py (Sichthuelle, Himmelsmasken), tools/traufe_aus_fotos.py,
  tools/dach_veto_fototor.py, tools/hoehe_gegen_dom1.py (Hoehen-Tor am STL), tools/foto_mass.py --tri (Handtriangulation). Vorlaeufer: Handmodell modelle/schwab_v3_gen.py.
Test: tools/test_dach_punkte.py (synthetisch: Zeltdach mit Knick aus gerenderten Masken zurueck; ROT: Huellendach 1,25 m ueber Laser; 06.12. Paket A3: Traufecken-Ebene gegen Blickabhaengigkeit).
"""
import sys, os, json, glob, argparse, time, math
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TOL_PX = 3.0            # Inlier-Grenze Rueckprojektion (px in der 1600-px-Maske); Herleitung: konsens_punkt meldet den gemessenen Restfehler (rest_px) daneben
GATE_M = 3.0            # Suchradius um die Vorlage-Ecke (m) - nur Zuordnung Strahl -> Ecke; Herleitung: Abstand Ecke-Knick der Vorlage begrenzt ihn (vorlage_ecken)
KNICK_GEWINN = 0.25     # Polygonzug mit Knick nur, wenn der robuste Restfehler um >= 25 % sinkt (Modellwahl wie dachflaeche_aus_umriss.segmente_auswerten)
S_OBEN = 0.25           # Rueckfall: oberes Ende der Gratmessung (Anteil des Achsabstands); Herleitung s_oben_herleiten: 2 x Aufsatz-Halbbreite (spitze_foto/laterne_foto) / Gratlaenge
MIN_FOTOS = 3           # Formfamilie/Punkt aus >= 3 Fotos (CLAUDE.md)


# ---------------------------------------------------------------- Geometrie
def proj(P, k, s=1.0):
    """P (n,3) -> (u, v, z) in Maskenpixeln (Massstab s), Verzeichnung k1 wie dach_aus_fotos.projizieren."""
    P = np.atleast_2d(np.asarray(P, float)); Xc = P @ k["R"].T + k["t"]; z = Xc[:, 2]; zz = np.where(z > 1e-6, z, 1.0)
    xn = Xc[:, 0] / zz; yn = Xc[:, 1] / zz; d = 1 + k.get("k1", 0.0) * (xn * xn + yn * yn)
    return (k["f"] * xn * d + k["cx"]) * s, (k["f"] * yn * d + k["cy"]) * s, z


def strahl(u, v, k, s=1.0):
    """Pixel (Maskenmassstab s) -> (Ursprung C, Einheitsrichtung) mit Entzerrung k1 (Fixpunkt)."""
    xd = (u / s - k["cx"]) / k["f"]; yd = (v / s - k["cy"]) / k["f"]; xn, yn = xd, yd
    for _ in range(6): d = 1 + k.get("k1", 0.0) * (xn * xn + yn * yn); xn, yn = xd / d, yd / d
    r = k["R"].T @ np.array([xn, yn, 1.0]); return k["C"], r / np.linalg.norm(r)


def tri(O, D):
    """Kleinste-Quadrate-Punkt naechst an allen Strahlen (O, D je (n,3))."""
    A = np.zeros((3, 3)); b = np.zeros(3)
    for o, d in zip(O, D): Pm = np.eye(3) - np.outer(d, d); A += Pm; b += Pm @ o
    return np.linalg.solve(A, b)


def strahl_abstand(P, O, D):
    w = P - O; t = (w * D).sum(1); return np.linalg.norm(w - t[:, None] * D, axis=1), t


def konsens_punkt(O, D, pxm, fotos, P0, gate=GATE_M, tol_px=TOL_PX, min_fotos=MIN_FOTOS, iters=2000, seed=0):
    """RANSAC-Triangulation: Strahlen O/D (Ursprung, Richtung), pxm = Pixel je Meter im Abstand des Strahls (Rueckprojektionsfehler ~ Abstand * pxm), fotos = Fotoname je Strahl.
    Nur Strahlen, die naeher als gate an P0 vorbeigehen; Paar aus verschiedenen Fotos mit Schnittwinkel >= 5 Grad. -> dict(P, fotos, inlier, rest_m, rest_px, mad_m) oder None."""
    O = np.asarray(O, float); D = np.asarray(D, float); pxm = np.asarray(pxm, float); fotos = np.asarray(fotos)
    if len(O) < 2: return None
    dd, tt = strahl_abstand(np.asarray(P0, float), O, D); kand = np.where((dd < gate) & (tt > 0))[0]
    if len(kand) < 2: return None
    rng = np.random.default_rng(seed); best = None; cmax = math.cos(math.radians(5.0))
    paare = [(i, j) for i in kand for j in kand if i < j] if len(kand) <= 64 else [tuple(rng.choice(kand, 2, replace=False)) for _ in range(iters)]
    for i, j in paare:
        if fotos[i] == fotos[j] or abs(D[i] @ D[j]) > cmax: continue
        P = tri(O[[i, j]], D[[i, j]])
        if np.linalg.norm(P - P0) > gate: continue
        d2, _ = strahl_abstand(P, O[kand], D[kand]); inl = kand[d2 * pxm[kand] < tol_px]
        n_f = len(set(fotos[inl]))
        if best is None or n_f > best[1] or (n_f == best[1] and d2[np.isin(kand, inl)].sum() < best[2]): best = (P, n_f, float(d2[np.isin(kand, inl)].sum()), inl)
    if best is None: return None
    P, _, _, inl = best
    for _ in range(4):
        if len(inl) < 2: break
        P = tri(O[inl], D[inl]); d2, _ = strahl_abstand(P, O[kand], D[kand]); r_px = d2 * pxm[kand]
        ri = r_px[np.isin(kand, inl)]; med = float(np.median(ri)); mad = float(np.median(np.abs(ri - med))) * 1.4826 + 0.3
        inl = kand[(r_px < tol_px) & (r_px <= med + 3.0 * mad)]
    nf = sorted(set(fotos[inl].tolist()))
    if len(nf) < min_fotos: return dict(P=P.tolist(), fotos=nf, inlier=len(inl), gueltig=False, grund=f"nur {len(nf)} Fotos einig (< {min_fotos})")
    d2, _ = strahl_abstand(P, O[inl], D[inl])
    # Streuung des Punkts: Leave-one-foto-out (wie weit wandert der Punkt ohne je ein Foto)
    lo = []; je_foto = []
    for f in nf:
        m = fotos[inl] != f
        if m.sum() >= 2 and len(set(fotos[inl][m])) >= 2:
            P_lo = tri(O[inl][m], D[inl][m]); lo.append(np.linalg.norm(P_lo - P))
            je_foto.append(dict(foto=str(f), P=[round(float(x), 6) for x in P_lo]))
    return dict(P=[round(float(x), 3) for x in P], fotos=nf, inlier=int(len(inl)), kandidaten=int(len(kand)), rest_m=round(float(np.median(d2)), 3),
                rest_px=round(float(np.median(d2 * pxm[inl])), 2), streuung_m=round(float(np.max(lo)) if lo else 0.0, 3),
                punkte_je_foto=je_foto, gueltig=True)


def blick_abhaengigkeit(P, O, D, pxm, fotos_inl, tol_px=TOL_PX):
    """06.12.2026 Paket A3 (Traufecken Ost 38,05/37,86 schief): das KONTURENDE (traufe_endpunkte) ist kein fester Punkt, sondern je Blick ein anderer Punkt der
    Traufkastenecke (flache Blicke: Oberkante, steile Blicke von unten: tiefer). Mass dafuer: Inlier-Strahlen der Ecke nach Blickhoehe halbieren, jede Haelfte
    triangulieren -> |dz| (m) = systematische Unsicherheit der Eckhoehe (die Leave-one-out-Streuung sieht sie nicht). None bei < 4 Strahlen."""
    O = np.asarray(O, float); D = np.asarray(D, float); P = np.asarray(P, float)
    d2, t = strahl_abstand(P, O, D); i = np.where((d2 * np.asarray(pxm, float) < tol_px) & (t > 0) & np.isin(np.asarray(fotos_inl[1]), fotos_inl[0]))[0]
    if len(i) < 4: return None
    o = i[np.argsort(D[i, 2])]; h = len(o) // 2
    return round(abs(float(tri(O[o[:h]], D[o[:h]])[2] - tri(O[o[h:]], D[o[h:]])[2])), 3)


def traufecken_ebene(EC, blick):
    """Traufecken (n >= 4, (x, y, z)) und ihre Blickabhaengigkeit (m) -> (z je Ecke, info). Verwindung = Abstand der Ecken zur Ausgleichsebene durch alle Ecken.
    Ist die groesste Verwindung kleiner als der Median der Blickabhaengigkeiten, ist sie nicht gemessen, sondern Konturende-Rauschen -> Ecken auf die Ebene
    (Neigung bleibt, Mittelhoehe bleibt). Sonst bleibt die Verwindung (echt gemessen, z. B. verzogener Dachstuhl). Kein Schwellwert im Code: Grenze = eigene Messung."""
    E = np.asarray(EC, float); b = [x for x in blick if x is not None]
    if len(E) < 4 or len(b) < 3: return [float(e[2]) for e in E], dict(angewandt=False, grund=f"{len(E)} Ecken / {len(b)} Blickmasse (< 4 / 3)")
    A = np.c_[np.ones(len(E)), E[:, 0], E[:, 1]]; c = np.linalg.lstsq(A, E[:, 2], rcond=None)[0]; ze = A @ c; r = E[:, 2] - ze; gr = float(np.median(b))
    info = dict(verwindung_m=[round(float(x), 3) for x in r], blick_abhaengigkeit_m=[None if x is None else round(float(x), 3) for x in blick], grenze_m=round(gr, 3),
                neigung_m_je_m=[round(float(c[1]), 4), round(float(c[2]), 4)])
    if float(np.max(np.abs(r))) < gr:
        info.update(angewandt=True, grund=f"Verwindung max {float(np.max(np.abs(r))):.3f} m < Blickabhaengigkeit des Konturendes (Median {gr:.3f} m) - Ecken auf die Ausgleichsebene")
        return [round(float(z), 3) for z in ze], info
    info.update(angewandt=False, grund=f"Verwindung max {float(np.max(np.abs(r))):.3f} m >= Blickabhaengigkeit (Median {gr:.3f} m) - gemessen, bleibt")
    return [float(e[2]) for e in E], info


def linien_schnitt_2d(O, D, fotos, P0, gate=GATE_M, tol_m=0.15, min_fotos=MIN_FOTOS):
    """Senkrechte Kante aus Silhouettenstrahlen: Strahlen auf den Grundriss projiziert = 2D-Geraden durch den Kantenfusspunkt. RANSAC-Schnitt nahe P0 (xy).
    -> dict(P xy, fotos, rest_m) oder None."""
    O = np.asarray(O, float)[:, :2]; D = np.asarray(D, float)[:, :2]; n = np.linalg.norm(D, axis=1); ok = n > 0.05
    O, D, fotos = O[ok], D[ok] / n[ok, None], np.asarray(fotos)[ok]
    if len(O) < 2: return None
    Nn = np.stack([-D[:, 1], D[:, 0]], 1); P0 = np.asarray(P0, float)[:2]
    ab = lambda P: np.abs(((P - O) * Nn).sum(1))
    kand = np.where(ab(P0) < gate)[0]; best = None
    for a in range(len(kand)):
        for b in range(a + 1, len(kand)):
            i, j = kand[a], kand[b]
            if fotos[i] == fotos[j] or abs(D[i] @ D[j]) > math.cos(math.radians(8)): continue
            A = np.stack([Nn[i], Nn[j]]); P = np.linalg.solve(A, [Nn[i] @ O[i], Nn[j] @ O[j]])
            if np.linalg.norm(P - P0) > gate: continue
            inl = kand[ab(P)[kand] < tol_m]; nf = len(set(fotos[inl]))
            if best is None or nf > best[1]: best = (P, nf, inl)
    if best is None or best[1] < min_fotos: return None
    inl = best[2]; A = Nn[inl]; P = np.linalg.lstsq(A, (Nn[inl] * O[inl]).sum(1), rcond=None)[0]
    return dict(P=[round(float(x), 3) for x in P], fotos=sorted(set(fotos[inl].tolist())), rest_m=round(float(np.median(ab(P)[inl])), 3))


# ---------------------------------------------------------------- Bild
def oberkontur(nicht_himmel, k, s, box, oeffnen=5):
    """Oberkontur im Fenster der projizierten Box: je Spalte erste Nicht-Himmel-Zeile. -> (u0, v0, top, oben_offen) oder None.
    oben_offen[i]: ueber der Konturzeile ist bis zum Fensterrand Himmel (sonst Verdecker/Fensterrand -> Spalte unbrauchbar)."""
    u, v, z = proj(box, k, s)
    if (z < 1.0).any(): return None
    H, W = nicht_himmel.shape; u0, u1 = int(max(0, u.min())), int(min(W - 1, u.max())); v0, v1 = int(max(0, v.min())), int(min(H - 1, v.max()))
    if u1 - u0 < 20 or v1 - v0 < 20: return None
    sub = nicht_himmel[v0:v1 + 1, u0:u1 + 1].astype(np.uint8)
    if oeffnen: sub = cv2.morphologyEx(sub, cv2.MORPH_OPEN, np.ones((oeffnen, oeffnen), np.uint8))
    has = sub.any(0); top = np.where(has, sub.argmax(0), sub.shape[0]).astype(float)
    offen = has & (top > 1)
    return u0, v0, top + v0, offen


def traufe_endpunkte(kont, k, s, achse3, z_unter, z_achse, roh=None):
    """Vom Achsenpixel nach aussen: letzte Spalte, deren Kontur ueber der Hoehe z_unter (projiziert) steht = Traufecke dieser Bildseite. -> [(u, v, richt)]."""
    u0, v0, top, offen = kont; ua, va, _ = proj([[achse3[0], achse3[1], z_achse]], k, s); ia = int(round(ua[0])) - u0
    if not 0 <= ia < len(top): return []
    vgr = proj([[achse3[0], achse3[1], z_unter]], k, s)[1][0]; aus = []
    for richt in (-1, 1):
        i = ia; last = None
        while 0 <= i < len(top):
            if top[i] > vgr or not offen[i]: break
            last = i; i += richt
        if last is None or not (0 <= i < len(top)) or not offen[last]: continue
        if top[i] < vgr and offen[i]: continue                              # Lauf endete an einem Verdecker, nicht am Dachende
        c, r = last + u0, int(top[last])
        if roh is not None:                                                 # Spitze an der ungeoeffneten Maske nachschaerfen (die Oeffnung stumpft die Ecke ab)
            H_, W_ = roh.shape
            for _ in range(8):
                fen = roh[max(0, r - 3):min(H_, r + 4), c + richt] if 0 <= c + richt < W_ else np.zeros(0, bool)
                if not fen.any(): break
                c += richt; r = max(0, r - 3) + int(np.argmax(fen))
            while r > 0 and roh[r - 1, c]: r -= 1
        aus.append((c + 0.5 * richt, r - 0.5, richt))                        # Pixelkante (Mitte bei ganzen Zahlen): aussen/oben
    return aus


def wand_endpunkte(nicht_himmel, k, s, achse3, z_band):
    """Aeusserste Nicht-Himmel-Spalte je Bildseite in der Zeile der Hoehe z_band ueber der Achse (senkrechte Turmkante unter der Traufe). -> [(u, v, richt)]."""
    ua, vb, _ = proj([[achse3[0], achse3[1], z_band]], k, s); r = int(round(vb[0])); c = int(round(ua[0])); H, W = nicht_himmel.shape
    if not (0 <= r < H and 0 <= c < W) or not nicht_himmel[r, c]: return []
    zeile = nicht_himmel[r]; aus = []
    for richt in (-1, 1):                                       # letzte Nicht-Himmel-Spalte vor dem ersten Himmel (vektorisiert, gleiches Ergebnis wie die Schleife)
        h_ = np.flatnonzero(~zeile[c + 1:]) if richt > 0 else np.flatnonzero(~zeile[:c][::-1])
        i = (c + int(h_[0]) if h_.size else W - 1) if richt > 0 else (c - int(h_[0]) if h_.size else 0)
        if 0 < i < W - 1: aus.append((i + 0.5 * richt, float(r), richt))
    return aus


# ---------------------------------------------------------------- Absatz (Ruecksprung) der Turmkanten je Hoehe
# 07.12.2026 Befund ABW107 (Schwabentor-1122, Abweichungsfinder main1206d #4/#11, Fotos 114037/114101/153419): ueber dem Gesims (z ~28,5) stehen ALLE vier Turmkanten
# 0,24-0,38 m (Winkelhalbierende) weiter innen - der Turm hat dort einen Absatz. Die Kette kannte je Wand nur EINE lotrechte Ebene. Hier: die senkrechten Kanten je Hoehe
# aus denselben Silhouettenstrahlen wie die Wandecken (wand_endpunkte), aber mit der HOEHE JE STRAHL AN DER KANTE (die Zeilenhoehe ueber der Achse verschmiert eine
# Stufe ueber +-2 m, Probe 07.12.: Rampe 27-32 statt Stufe zwischen 28,2 und 28,8).
ABSATZ_STRAHL_DZ = 0.25    # m Zeilenabstand der Silhouettenstrahlen (feiner als ABSATZ_DZ, damit jedes Band mehrere Zeilen je Foto hat)
ABSATZ_DZ = 0.5            # m Hoehenband je Kantenpunkt (2D-Konsens wie Wandecken)
ABSATZ_GATE = 0.8          # m Suchradius um die Kante (Zuordnung Strahl -> Kante; groesser als jeder erwartete Absatz, kleiner als der halbe Wandabstand)
ABSATZ_MAX_STRAHLEN = 120  # Strahlen je Band und Kante fuer den RANSAC-Schnitt (O(n^2) Paare); Stichprobe fest geseedet
ABSATZ_FENSTER = 2.5       # m je Seite der Bruchstelle fuer Stufe/Versatz (5 Baender; darueber/darunter koennen weitere Bauteile liegen: Umgang, Uhr, Anbau)
ABSATZ_MIN_BAENDER = 4     # Baender je Seite der Bruchstelle (Median robust gegen 1 Ausreisser)
ABSATZ_MIN_ECKEN = 3       # Ecken mit Stufe an derselben Hoehe (eine Ecke allein kann Gesims-/Anbauschatten sein)
ABSATZ_Z_TOL = 1.0         # m: Bruchstellen der Ecken gelten als dieselbe, wenn sie innerhalb +-1 m um ihren Median liegen
ABSATZ_GEWINN = 0.7        # Stufe nur, wenn der (Median-)Restfehler mit Stufe <= 70 % dessen einer GERADEN (Anzug) im selben Fenster ist. Eine Gerade durch eine Stufe s hat
                           # nur ~s/4 Median-Rest -> 0,5 hiesse s >= 8 sigma (strenger als ABSATZ_MIN_STUFE 3 sigma); Kette 07.12.: Schwabentor-Ecken 0,58/0,59 bei Stufe 0,21/0,23 m = 6-7 sigma
ABSATZ_FOTO_ANTEIL = 0.25  # Kantenpunkt zaehlt nur mit >= 25 % der Fotozahl des Medians dieser Kante (unten vor Nachbarhaeusern: wenige Strahlen, Fremdkanten)
ABSATZ_MIN_STUFE = 0.10    # m Untergrenze der Stufe; wirksam ist max(ABSATZ_MIN_STUFE, 3 x Median-Restfehler der Kantenpunkte) (3 Sigma des Messrauschens)


def wandecken_strahlen(kk, achse, z_traufe, z_von, z_bis, dz=ABSATZ_STRAHL_DZ):
    """Silhouettenstrahlen der senkrechten Turmkanten in Zeilen z_von..z_bis (Schritt dz) ueber der Achse. kk = [(kamera, s, nicht_himmel), ...].
    -> (O (n,3), D (n,3), fotos (n,))."""
    A3 = np.array([float(achse[0]), float(achse[1]), float(z_traufe)]); O, D, F = [], [], []
    for k, s, nh in kk:
        for zb in np.arange(z_von, z_bis + 1e-9, dz):
            for u, v, _ in wand_endpunkte(nh, k, s, A3, zb):
                O_, D_ = strahl(u, v, k, s); O.append(O_); D.append(D_); F.append(k["name"])
    return np.asarray(O, float).reshape(-1, 3), np.asarray(D, float).reshape(-1, 3), np.asarray(F)


def wandecken_profil(O, D, F, ecken, z_von, z_bis, dz=ABSATZ_DZ, gate=ABSATZ_GATE, max_strahlen=ABSATZ_MAX_STRAHLEN, seed=0):
    """Je Kante (Suchmitte ecken[i] xy) der Kantenpunkt je Hoehenband: Hoehe eines Strahls an der Kante = seine Hoehe am Grundriss-Naechstpunkt zur Suchmitte;
    Band = alle Strahlen naeher als gate, deren Kantenhoehe im Band liegt -> 2D-Konsens (linien_schnitt_2d, >= MIN_FOTOS Fotos).
    -> [[dict(z, P, fotos, rest_m), ...] je Ecke]."""
    O = np.asarray(O, float); D = np.asarray(D, float); F = np.asarray(F); rng = np.random.default_rng(seed); aus = []
    if len(O) == 0: return [[] for _ in ecken]
    d2 = D[:, :2]; n2 = np.linalg.norm(d2, axis=1); ok = n2 > 0.05
    for c in ecken:
        c = np.asarray(c, float)[:2]
        t = ((c - O[:, :2]) * d2).sum(1) / np.maximum(n2 ** 2, 1e-12); z = O[:, 2] + t * D[:, 2]
        nn = np.stack([-d2[:, 1], d2[:, 0]], 1) / np.maximum(n2, 1e-12)[:, None]; ab = np.abs(((c - O[:, :2]) * nn).sum(1))
        nah = ok & (t > 0) & (ab < gate); pr = []
        for zb in np.arange(z_von, z_bis, dz):
            k = np.flatnonzero(nah & (z >= zb) & (z < zb + dz))
            if len(k) < MIN_FOTOS: continue
            if len(k) > max_strahlen: k = np.sort(rng.choice(k, max_strahlen, replace=False))
            r = linien_schnitt_2d(O[k], D[k], F[k], c, gate=gate)
            if r: pr.append(dict(z=round(float(zb + dz / 2), 3), P=r["P"], fotos=len(r["fotos"]), rest_m=r["rest_m"]))
        aus.append(pr)
    return aus


def _stufe_ecke(pr, fenster=ABSATZ_FENSTER, min_b=ABSATZ_MIN_BAENDER, z_c=None, z_tol=None):
    """Eine Kante: Bruchstelle = Teilung in zwei Abschnitte mit kleinstem mittlerem Abstand der Kantenpunkte xy zum Median ihres Abschnitts (eine Stufe macht jede
    andere Teilung teurer) - ueber das GANZE Profil, oder mit z_c nur Teilungen innerhalb z_c +- z_tol und Punkte innerhalb z_c +- (z_tol + fenster) (Konsens der
    anderen Kanten: am Schwabentor sieht eine Kante unten einen Anbau). Stufe = Median oben - Median unten im Fenster +-fenster um die Bruchstelle;
    Vergleichsmodell ohne Stufe = Gerade xy(z) im selben Fenster (ein gleichmaessiger Anzug ist keine Stufe). -> dict oder None."""
    if z_c is not None: pr = [q for q in pr if abs(q["z"] - z_c) <= z_tol + fenster]
    if len(pr) < 2 * min_b: return None
    z = np.array([q["z"] for q in pr]); P = np.array([q["P"] for q in pr], float); best = None
    for j in range(min_b, len(pr) - min_b + 1):
        if z_c is not None and abs(0.5 * (z[j - 1] + z[j]) - z_c) > z_tol: continue
        e_ = float(np.r_[np.linalg.norm(P[:j] - np.median(P[:j], 0), axis=1), np.linalg.norm(P[j:] - np.median(P[j:], 0), axis=1)].mean())
        if best is None or e_ < best[0] - 1e-12: best = (e_, j)
    if best is None: return None
    j = best[1]; zb = 0.5 * (z[j - 1] + z[j]); u = (z < zb) & (z >= zb - fenster); o = (z > zb) & (z <= zb + fenster); w = u | o
    if u.sum() < min_b or o.sum() < min_b: return None
    mu, mo = np.median(P[u], 0), np.median(P[o], 0)
    r_stufe = float(np.median(np.r_[np.linalg.norm(P[u] - mu, axis=1), np.linalg.norm(P[o] - mo, axis=1)]))
    zw = z[w] - zb; Aw = np.stack([np.ones_like(zw), zw], 1); cf = np.linalg.lstsq(Aw, P[w], rcond=None)[0]
    r_ohne = float(np.median(np.linalg.norm(P[w] - Aw @ cf, axis=1)))
    return dict(z=round(float(zb), 3), unten=mu, oben=mo, rest_stufe=round(r_stufe, 3), rest_ohne=round(r_ohne, 3))


def absatz_aus_profil(profil, fenster=ABSATZ_FENSTER, min_b=ABSATZ_MIN_BAENDER, min_ecken=ABSATZ_MIN_ECKEN, z_tol=ABSATZ_Z_TOL, gewinn=ABSATZ_GEWINN):
    """ABSATZ aus den Kantenprofilen (wandecken_profil). (1) je Kante die beste Stufe im ganzen Profil; (2) jede dieser Bruchstellen ist ein Kandidat - je Kandidat
    pruefen ALLE Kanten lokal (Teilung innerhalb +- z_tol): Stufe >= Schwelle UND Restfehler mit Stufe <= gewinn x Restfehler der Geraden. Gueltig, wenn ein Kandidat
    >= min_ecken Kanten hat; Bruchstelle = Median ihrer lokalen Bruchstellen. Versatz je Kante dort (Median oben - Median unten im Fenster), jede Kante eigen gemessen;
    Kanten ohne genug Baender -> 'versatz' None (der Bau verwendet den Absatz nur, wenn alle Ecken gemessen sind).
    -> dict(gueltig, z, ecken=[dict(versatz [dx, dy] | None, stufe_m, fotos_unten, fotos_oben, ...)], schwelle_m, grund)."""
    profil = [[q for q in pr if q["fotos"] >= max(MIN_FOTOS, ABSATZ_FOTO_ANTEIL * float(np.median([x["fotos"] for x in pr])))] if pr else [] for pr in profil]
    rest = [q["rest_m"] for pr in profil for q in pr]
    schwelle = round(max(ABSATZ_MIN_STUFE, 3.0 * float(np.median(rest))) if rest else ABSATZ_MIN_STUFE, 3)
    def gut(s): return s is not None and float(np.linalg.norm(s["oben"] - s["unten"])) >= schwelle and s["rest_stufe"] <= gewinn * s["rest_ohne"]
    def kurz(s): return None if s is None else dict(z_ecke=s["z"], stufe_m=round(float(np.linalg.norm(s["oben"] - s["unten"])), 3), rest_stufe=s["rest_stufe"], rest_ohne=s["rest_ohne"])
    st = [_stufe_ecke(pr, fenster, min_b) for pr in profil]
    erg = dict(gueltig=False, z=None, schwelle_m=schwelle, ecken=[], quelle="dach_punkte.absatz_aus_profil: senkrechte Turmkanten je Hoehe aus Silhouettenstrahlen (Himmel)",
               je_ecke=[kurz(s) for s in st])
    best = None
    for zc in sorted({s["z"] for s in st if gut(s)}):
        lok = [_stufe_ecke(pr, fenster, min_b, z_c=zc, z_tol=z_tol) for pr in profil]; ein = [i for i, s in enumerate(lok) if gut(s)]
        if best is None or len(ein) > len(best[1]): best = (zc, ein, lok)
    if best is None or len(best[1]) < min_ecken:
        erg["grund"] = (f"Stufe an {0 if best is None else len(best[1])} von {len(profil)} Kanten an derselben Hoehe (< {min_ecken}; Schwelle {schwelle} m, Restfehler mit "
                        f"Stufe <= {gewinn} x Gerade; Einzelstufen {[None if s is None else s['z'] for s in st]})")
        if best: erg["je_ecke_lokal"] = [kurz(s) for s in best[2]]
        return erg
    zc, ein, lok = best; zm = float(np.median([lok[i]["z"] for i in ein])); erg["je_ecke_lokal"] = [kurz(s) for s in lok]
    for i, pr in enumerate(profil):
        z = np.array([q["z"] for q in pr]); P = np.array([q["P"] for q in pr], float).reshape(-1, 2)
        u = (z < zm) & (z >= zm - fenster); o = (z > zm) & (z <= zm + fenster)
        if u.sum() < min_b or o.sum() < min_b:
            erg["ecken"].append(dict(versatz=None, grund=f"Baender unten {int(u.sum())} / oben {int(o.sum())} (< {min_b})")); continue
        mu, mo = np.median(P[u], 0), np.median(P[o], 0); v = mo - mu
        erg["ecken"].append(dict(versatz=[round(float(v[0]), 3), round(float(v[1]), 3)], stufe_m=round(float(np.linalg.norm(v)), 3), unten=[round(float(x), 3) for x in mu],
                                 oben=[round(float(x), 3) for x in mo], mit_stufe=i in ein,
                                 fotos_unten=int(min(q["fotos"] for q, m in zip(pr, u) if m)), fotos_oben=int(min(q["fotos"] for q, m in zip(pr, o) if m)),
                                 baender_unten=int(u.sum()), baender_oben=int(o.sum()),
                                 streuung_m=round(float(np.median(np.r_[np.linalg.norm(P[u] - mu, axis=1), np.linalg.norm(P[o] - mo, axis=1)])), 3)))
    erg.update(gueltig=True, z=round(zm, 3), ecken_mit_stufe=len(ein), grund=None)
    return erg


# ---------------------------------------------------------------- Vorlage + Grate
def vorlage(D):
    """Vorlage aus dach_profil.json: Achse o, Achsen d/n, Traufring [z, u0, u1, v0, v1] (flaeche_foto.traufring > breiteste Scheibe), z oben. Nur fuer Zuordnung/Suchfenster."""
    o = np.array(D["o"], float); d = np.array(D["d"], float); n = np.array(D["n"], float)
    FF = D.get("flaeche_foto") or {}; tr = FF.get("traufring")
    if not tr:
        P = D.get("scheiben") or []; tr = max(P, key=lambda p: (p[2] - p[1]) + (p[4] - p[3]))[:5] if P else None
    if tr is None: return None
    z_oben = float(FF.get("z_fuss") or (D.get("spitze_foto") or {}).get("hals_z") or tr[0] + 6.0)
    ecken = [np.array([*(o + u * d + v * n), tr[0]]) for u, v in ((tr[1], tr[3]), (tr[2], tr[3]), (tr[2], tr[4]), (tr[1], tr[4]))]   # umlaufend
    return dict(o=o, d=d, n=n, ecken=ecken, z_traufe=float(tr[0]), z_oben=z_oben)


def s_oben_herleiten(D, L):
    """Oberes Messende am Grat aus der gemessenen Aufsatzbreite (Krempe/Hals der Laterne, Stufen spitze_aus_umriss/laterne_aus_fotos): darueber verdeckt der Aufsatz
    den Grat in der Kontur. -> (s_oben, Herleitung)."""
    r = [float(x) for x in ((D.get("spitze_foto") or {}).get("krempe_halb"), ((D.get("laterne_foto") or {}).get("zonen") or {}).get("r_krempe")) if x]
    if not r or L <= 0: return S_OBEN, f"ANNAHME S_OBEN {S_OBEN} (keine Aufsatzbreite gemessen)"
    s = float(np.clip(2.0 * max(r) / L, 0.1, 0.45)); return s, f"2 x Aufsatz-Halbbreite {max(r):.2f} m / Gratlaenge {L:.2f} m"


def grat_generatoren(C, ecken, spitze):
    """Welche Grate (Index der Ecke) sind fuer Kamera C Umrisslinie: die zwei Nachbarflaechen sind verschieden sichtbar."""
    E = [np.asarray(e, float) for e in ecken]; T = np.asarray(spitze, float); sicht = []
    for i in range(4):
        a, b = E[i], E[(i + 1) % 4]; nrm = np.cross(b - a, T - a); m = (a + b + T) / 3
        if nrm[:2] @ (m[:2] - T[:2]) < 0: nrm = -nrm                                                 # nach aussen
        sicht.append(nrm @ (C - m) > 0)
    return [i for i in range(4) if sicht[(i - 1) % 4] != sicht[i]]


def grat_proben(nicht_himmel, k, s, kont, ecken, achse, z_spitze, s_min=S_OBEN):
    """Konturspalten der Umriss-Grate -> (grat, s, z) je Spalte: Strahl x senkrechte Gratebene (Achse-Ecke)."""
    u0, v0, top, offen = kont; A = np.asarray(achse, float)[:2]; aus = []
    T = np.array([A[0], A[1], z_spitze])
    for gi in grat_generatoren(k["C"], ecken, T):
        E = np.asarray(ecken[gi], float); L = np.linalg.norm(E[:2] - A); g = (E[:2] - A) / L; nrm = np.array([-g[1], g[0]])
        pu, _, _ = proj([E, [A[0] + s_min * L * g[0], A[1] + s_min * L * g[1], z_spitze]], k, s)
        for u in range(int(max(u0, min(pu))), int(min(u0 + len(top) - 1, max(pu))) + 1):
            i = u - u0
            if not offen[i]: continue
            o, d = strahl(u + 0.5, top[i], k, s); dn = d[:2] @ nrm
            if abs(dn) < 0.17: continue                                    # Strahl fast in der Gratebene (schleifend) -> unbestimmt
            t = ((A - o[:2]) @ nrm) / dn
            if t <= 0: continue
            X = o + t * d; sx = ((X[:2] - A) @ g) / L
            if s_min - 0.02 <= sx <= 1.03: aus.append((gi, float(sx), float(X[2])))
    return aus


def profil_fit(proben, z_traufe, s_min=S_OBEN, fach=0.025, gewinn=KNICK_GEWINN, min_fotos=MIN_FOTOS):
    """Proben [(s, z, foto)] -> Gratprofil. Je s-Fach Median (>= min_fotos Fotos), dann Polygonzug durch (1, z_traufe) mit 0/1/2 Knicken (robust, L1).
    -> dict(knoten [(s, z)], faecher [(s, z, n_fotos, mad)], modell, rest_m je Modell) oder None."""
    if not proben: return None
    S = np.array([p[0] for p in proben]); Z = np.array([p[1] for p in proben]); F = np.array([p[2] for p in proben]); fa = []
    for s0 in np.arange(s_min, 1.0 + 1e-9, fach):
        m = np.abs(S - s0) <= fach / 2
        if len(set(F[m])) >= min_fotos:
            zm = float(np.median(Z[m])); fa.append((round(float(s0), 3), zm, len(set(F[m])), float(np.median(np.abs(Z[m] - zm)))))
    if len(fa) < 6: return None
    s_ = np.array([f[0] for f in fa]); z_ = np.array([f[1] for f in fa]); w_ = np.sqrt([f[2] for f in fa])
    def zug(kn):                                                                    # kn: Knoten [(s, z)] absteigend in s, beginnend bei (1, z_traufe)
        return np.interp(s_, [k[0] for k in kn[::-1]], [k[1] for k in kn[::-1]])
    def fit(knick_s):
        # Knoten-z per Kleinste-Quadrate (lineares Problem in den Knotenhoehen, Traufe fest)
        ss = [1.0] + list(knick_s) + [s_min]; best = None
        Bm = np.zeros((len(s_), len(ss) - 1))
        for j in range(1, len(ss)):
            e = np.zeros(len(ss)); e[j] = 1.0; Bm[:, j - 1] = np.interp(s_, ss[::-1], e[::-1])
        y = z_ - np.interp(s_, ss[::-1], ([z_traufe] + [0.0] * (len(ss) - 1))[::-1]); W = w_.copy()
        for _ in range(5):                                                         # IRLS -> L1
            zk = np.linalg.lstsq(Bm * W[:, None], y * W, rcond=None)[0]; r = np.abs(Bm @ zk - y); W = w_ / np.maximum(r, 0.03)
        kn = [(1.0, z_traufe)] + [(float(a), float(b)) for a, b in zip(ss[1:], zk)]
        return kn, float(np.average(np.abs(zug(kn) - z_), weights=w_))
    gitter = np.arange(s_min + 0.1, 0.96, 0.025)
    m0 = fit([]); m1 = min((fit([a]) for a in gitter), key=lambda x: x[1])
    m2 = min((fit([a, b]) for a in gitter for b in gitter if b < a - 0.1), key=lambda x: x[1])
    # Rauschgrenze aus den Daten: Standardfehler des Fach-Medians (MAD x 1,4826 / Wurzel Fotos) - ein Knick muss mehr bringen als das Rauschen
    rausch = float(np.median([f[3] * 1.4826 / math.sqrt(max(f[2], 1)) for f in fa]))
    wahl, name = m0, "gerade"
    if m1[1] <= (1 - gewinn) * m0[1] and m0[1] - m1[1] > rausch: wahl, name = m1, "ein_knick"
    if name == "ein_knick" and m2[1] <= (1 - gewinn) * m1[1] and m1[1] - m2[1] > rausch: wahl, name = m2, "zwei_knicke"
    kn = [(round(a, 3), round(b, 3)) for a, b in wahl[0]]
    je = []
    for a, b in kn[1:-1]:
        m = np.abs(S - a) <= 0.05; je.append(dict(s=a, z=b, fotos=len(set(F[m])), streuung_m=round(float(np.median(np.abs(Z[m] - b))) * 1.4826, 3) if m.any() else None))
    return dict(knoten=kn, modell=name, rauschen_m=round(rausch, 4), rest_m=dict(gerade=round(m0[1], 3), ein_knick=round(m1[1], 3), zwei_knicke=round(m2[1], 3)),
                faecher=[[a, round(b, 3), c, round(d, 3)] for a, b, c, d in fa], je_knick=je, fotos=len(set(F.tolist())))


def ringe(ecken, achse, knoten):
    """V3-Ringe: je Knoten (s, z) die 4 Ecken homothetisch zur Achse; s=1 mit der gemessenen z je Ecke."""
    A = np.asarray(achse, float)[:2]; aus = []
    for s_, z_ in knoten:
        aus.append([[A[0] + s_ * (e[0] - A[0]), A[1] + s_ * (e[1] - A[1]), float(e[2]) if s_ >= 0.999 else float(z_)] for e in ecken])
    return aus


def dach_hoehe(ringe_, x, y):
    """Hoehe des Ringdachs an (x, y) (lineare Interpolation in s ueber den Ringen); None ausserhalb des Traufrings."""
    r0 = np.asarray(ringe_[0], float); A = r0[:, :2].mean(0); p = np.array([x, y]) - A
    # s des Punkts: Polygon-"Radius" in Richtung p (Ring 0 = s 1)
    best = None
    for i in range(4):
        a = r0[i, :2] - A; b = r0[(i + 1) % 4, :2] - A; M = np.stack([a, b], 1)
        try: lam = np.linalg.solve(M, p)
        except np.linalg.LinAlgError: continue
        if lam.min() >= -1e-9: best = lam.sum(); break
    if best is None or best > 1.0: return None
    ss = []; zs = []
    for R in ringe_:
        R = np.asarray(R, float); sr = np.linalg.norm(R[0, :2] - A) / max(np.linalg.norm(r0[0, :2] - A), 1e-9); ss.append(sr); zs.append(R[:, 2].mean())
    o = np.argsort(ss); return float(np.interp(best, np.array(ss)[o], np.array(zs)[o]))


def _laser_dz(ringe_, laser_pixel, s_rand, versatz=(0.0, 0.0)):
    """Dach - Laser auf den Flaechenpixeln (s in s_rand); versatz = waagerechter Lageversatz, an dem das Dach abgetastet wird (nur Bericht)."""
    r0 = np.asarray(ringe_[0], float); A = r0[:, :2].mean(0); Lm = np.linalg.norm(r0[:, :2] - A, axis=1).mean(); dz = []
    for x, y, zl in laser_pixel:
        # s grob ueber den Abstand zur Achse relativ zur Eckdiagonale (Seitenmitte s ~ r / (L cos45))
        if not (s_rand[0] * 0.7 * Lm <= np.hypot(x - A[0], y - A[1]) <= s_rand[1] * Lm): continue
        zm = dach_hoehe(ringe_, x + versatz[0], y + versatz[1])
        if zm is None: continue
        dz.append(zm - zl)
    return np.array(dz, float)


def laser_tor(ringe_, laser_pixel, tol=0.5, s_rand=(0.25, 0.9), bezug=None, lage_suche=1.0, lage_schritt=0.25):
    """Hoehen-VETO (Laser nur Hoehe): ringe_ im KAMERARAHMEN, laser_pixel [(x, y, z_laser)] absolut (z ueber rahmen.gelaende). Nur Flaechenpixel mit s in s_rand.
    TOR80 04.12.2026: vor dem Vergleich wird das Dach per rahmen_absolut in den Absolutrahmen gebracht (k aus dem Register, Bodenbezug boden_dgm1) - bezug=None
    laedt beides (Register-k, Boden 0 als ANNAHME). -> dict(median_m (mit k), median_ohne_k_m, pixel, mad_m, k, boden_m, rot) - rot, wenn Median(Dach - Laser) > tol.
    Lagebericht (sperrt nicht): waagerechter Versatz bis +-lage_suche m mit kleinster Streuung (wie hoehe_gegen_dom1) -> 'lage' (Rest = Form, wenn MAD dort gross bleibt)."""
    import rahmen_absolut as RA
    B = bezug or RA.bezug(None, "dach_punkte.laser_tor")
    A = np.asarray(ringe_[0], float)[:, :2].mean(0); Ra = RA.punkte_absolut(ringe_, B, mitte=A).tolist()
    dz = _laser_dz(Ra, laser_pixel, s_rand); dz0 = _laser_dz(ringe_, laser_pixel, s_rand)
    if not len(dz): return dict(median_m=None, pixel=0, rot=False, grund="keine Laserpixel auf der Dachflaeche", k=B["k"])
    med = float(np.median(dz)); mad = float(np.median(np.abs(dz - med)))
    out = dict(median_m=round(med, 3), pixel=int(len(dz)), mad_m=round(mad, 3), tol_m=tol, rot=bool(med > tol), k=B["k"], k_quelle=B["k_quelle"],
               boden_m=B["boden_m"], boden_quelle=B["boden_quelle"], median_ohne_k_m=round(float(np.median(dz0)), 3) if len(dz0) else None)
    if lage_suche and lage_suche > 0:
        best = None; g = np.arange(-lage_suche, lage_suche + 1e-9, lage_schritt)
        for dx, dy in sorted(((u, v) for u in g for v in g), key=lambda q: np.hypot(*q)):     # bei gleicher Streuung gewinnt der kleinste Versatz
            d = _laser_dz(Ra, laser_pixel, s_rand, (dx, dy))
            if len(d) < 0.8 * len(dz): continue
            m = float(np.median(d)); s = float(np.median(np.abs(d - m)))
            if best is None or s < best[0] - 1e-3: best = (s, dx, dy, m)
        if best: out["lage"] = dict(versatz_m=[round(float(best[1]), 2), round(float(best[2]), 2)], mad_m=round(best[0], 3), median_m=round(best[3], 3),
                                    hinweis="nur Bericht: Lageversatz des Dachs gegen die Laserpixel mit kleinster Streuung; MAD dort = Formrest")
    return out


def laser_pixel_laden(obj, achse, radius=10.0):
    """DOM1-Pixel (1 m) um die Achse im Objektrahmen -> [(x, y, z ueber gelaende)] oder [] (keine Kachel)."""
    try:
        from dom1_kachel import dom1_hoehe
        r = obj["rahmen"]; m0 = np.array(r["mitte_utm"], float); xh = np.array(r["xhat_utm"], float); yh = np.array(r["yhat_utm"], float); g0 = float(r["gelaende"])
    except Exception: return []
    E0, N0 = m0 + achse[0] * xh + achse[1] * yh; aus = []
    Minv = np.linalg.inv(np.stack([xh, yh], 1))
    for E in np.arange(np.floor(E0 - radius) + 0.5, E0 + radius, 1.0):
        for N in np.arange(np.floor(N0 - radius) + 0.5, N0 + radius, 1.0):
            try: h = dom1_hoehe(E, N)
            except Exception: return []
            if h is None or not np.isfinite(h): continue
            x, y = Minv @ (np.array([E, N]) - m0); aus.append((float(x), float(y), float(h) - g0))
    return aus


def kontur_fehler(kams_kont, ringe_, z_unter):
    """Rueckprojektion: je Foto mittlerer |Oberkontur - Modellkontur| (m, ueber pxm) in den Spalten, in denen das Modell ueber z_unter steht. -> Median ueber Fotos."""
    fe = []
    for k, s, kont, pxm in kams_kont:
        u0, v0, top, offen = kont; H = int(top.max()) + 2; W = len(top); m = np.zeros((int(v0 + H + 2), int(u0 + W + 2)), np.uint8)
        for a, b in zip(ringe_[:-1], ringe_[1:]):
            u, v, z = proj(np.vstack([a, b]), k, s)
            if (z < 1).any(): continue
            cv2.fillConvexPoly(m, cv2.convexHull(np.stack([u, v], 1).astype(np.int32)), 1)
        sub = m[int(v0):, int(u0):int(u0) + W]
        if sub.shape[1] != W: continue
        has = sub.any(0); mt = np.where(has, sub.argmax(0), 1e9) + v0; ok = has & offen
        ut, _, _ = proj(ringe_[-1], k, s); ok[max(0, int(ut.min() - u0)):max(0, int(ut.max() - u0) + 1)] = False     # Spalten des Aufsatzes (ueber dem obersten Ring) nicht werten
        if ok.sum() < 10: continue
        fe.append(float(np.mean(np.minimum(np.abs(mt[ok] - top[ok]), 5 * pxm) / pxm)))
    return (round(float(np.median(fe)), 3), len(fe)) if fe else (None, 0)


# ---------------------------------------------------------------- Kameras
def kameras_laden(od, cache, log=print):
    import kamera_plausibel as KP
    aus = []; soll = []                                                  # 08.12.2026: soll = Kameras, die nur an der fehlenden Himmelsmaske scheitern (eingabe_zaehlung)
    for kp in sorted(glob.glob(os.path.join(od, "messprotokoll", "K-*.json"))):
        try: k = json.load(open(kp)).get("kamera")
        except Exception: continue
        if not isinstance(k, dict) or "rvec" not in k: continue
        if (k.get("sfm_guete") or {}).get("klasse") == "schlecht" or k.get("tiefe_unsicher"): continue
        if not KP.datei_pruefen(kp)[0]: continue
        nm = os.path.basename(kp)[2:-5]; pc = os.path.join(cache, f"umriss_{nm}.png"); soll.append(nm)
        if not os.path.exists(pc): continue
        R = cv2.Rodrigues(np.array(k["rvec"], float))[0]; t = np.array(k["t"], float); wh = k.get("bild") or [2 * k["cx"], 2 * k["cy"]]
        aus.append(dict(name=nm, R=R, t=t, f=float(k["f_px"]), cx=float(k["cx"]), cy=float(k["cy"]), k1=float(k.get("k1") or 0.0), W0=int(wh[0]), H0=int(wh[1]),
                        C=-R.T @ t, maske=pc, bild=k.get("bild_datei")))
    log(f"Kameras mit Himmelsmaske im Cache: {len(aus)}")
    import eingabe_zaehlung as EZ
    EZ.lade(soll, [k["name"] for k in aus], "dach_punkte.kameras_laden", audit=os.path.join(od, "audit"), was="Kameras", grund=f"ohne Himmelsmaske umriss_<foto>.png in {cache}")
    return aus


def messen(kams, V, D=None, log=print):
    """Kern: Traufecken, Wandecken, Gratprofil. V = vorlage(). -> dict."""
    o = V["o"]; zt = V["z_traufe"]; zo = V["z_oben"]; E0 = V["ecken"]; A3 = np.array([o[0], o[1], zt])
    h = max(np.linalg.norm(e[:2] - o) for e in E0) + 3.0
    box = np.array([[o[0] + a, o[1] + b, z] for a in (-h, h) for b in (-h, h) for z in (zt - 6.0, zo + 8.0)])
    st = dict(O=[], D=[], pxm=[], f=[]); wa = dict(O=[], D=[], f=[]); kk = []; t0 = time.time()
    for k in kams:
        m = cv2.imread(k["maske"], cv2.IMREAD_GRAYSCALE)
        if m is None: continue
        nh = m <= 127; s = m.shape[1] / k["W0"]; kont = oberkontur(nh, k, s, box)
        if kont is None: continue
        pxm = k["f"] * s / max(np.linalg.norm(k["C"] - A3), 1.0); kk.append((k, s, kont, pxm, nh))
        for u, v, _ in traufe_endpunkte(kont, k, s, A3, zt - 3.0, zt, roh=nh):
            O_, D_ = strahl(u, v, k, s); st["O"].append(O_); st["D"].append(D_); st["pxm"].append(pxm); st["f"].append(k["name"])
        for u, v, _ in wand_endpunkte(nh, k, s, A3, zt - 4.0):
            O_, D_ = strahl(u, v, k, s); wa["O"].append(O_); wa["D"].append(D_); wa["f"].append(k["name"])
    log(f"Konturen {len(kk)} Fotos, Traufstrahlen {len(st['O'])}, Wandstrahlen {len(wa['O'])} ({time.time() - t0:.1f} s)")
    erg = dict(fotos_kontur=len(kk), traufstrahlen=len(st["O"]), ecken=[], wandecken=[])
    for i, P0 in enumerate(E0):
        e = konsens_punkt(st["O"], st["D"], st["pxm"], st["f"], P0, seed=i) if st["O"] else None
        erg["ecken"].append(e or dict(gueltig=False, grund="keine Strahlen nahe der Vorlage"))
    gut = [e for e in erg["ecken"] if e.get("gueltig")]
    if len(gut) < 4: erg["grund"] = f"nur {len(gut)} von 4 Traufecken trianguliert"; return erg, kk
    # 06.12.2026 Paket A3: Traufecken-Schiefe. Ursache: das Konturende ist blickabhaengig (steile Blicke von unten liefern die Ecke 0,06-0,14 m tiefer als flache),
    # die Ecken haben verschiedene Blickmischungen (Strassenseite) -> Verwindung 0,08 m ohne Beleg an den Wandkanten. Ecken auf die Ausgleichsebene, wenn die
    # Verwindung unter der gemessenen Blickabhaengigkeit liegt (traufecken_ebene); Rohhoehe bleibt als z_roh im Ergebnis.
    bl = [blick_abhaengigkeit(e["P"], st["O"], st["D"], st["pxm"], (e["fotos"], st["f"])) for e in erg["ecken"]]
    zneu, erg["traufecken_ebene"] = traufecken_ebene([e["P"] for e in erg["ecken"]], bl)
    for e, z_, b_ in zip(erg["ecken"], zneu, bl):
        e["blick_abhaengigkeit_m"] = b_
        if erg["traufecken_ebene"].get("angewandt"): e["z_roh"] = e["P"][2]; e["P"] = [e["P"][0], e["P"][1], z_]
    EC = [np.array(e["P"]) for e in erg["ecken"]]; achse = np.mean([e[:2] for e in EC], 0); erg["achse"] = [round(float(x), 3) for x in achse]
    # Wandecken: Ecke um die Vorlage-Ueberstandsrichtung nach innen (Suchmitte), 2D-Konsens
    for i, e in enumerate(EC):
        r = linien_schnitt_2d(wa["O"], wa["D"], wa["f"], e[:2] + 0.8 * (achse - e[:2]) / np.linalg.norm(achse - e[:2]), gate=1.5) if wa["O"] else None
        erg["wandecken"].append(r or dict(gueltig=False))
    # 07.12.2026 ABW107: senkrechte Kanten je Hoehe -> Absatz (Ruecksprung) des Turmkoerpers; Suchmitte = Wandecke unter der Traufe (sonst Traufecke nach innen)
    try:
        mit = [np.array(w["P"], float) if w.get("P") else e[:2] + 0.8 * (achse - e[:2]) / np.linalg.norm(achse - e[:2]) for w, e in zip(erg["wandecken"], EC)]
        O_, D_, F_ = wandecken_strahlen([(k, s, nh) for k, s, _, _, nh in kk], achse, float(np.mean([e[2] for e in EC])), 0.0, float(np.mean([e[2] for e in EC])) - 1.0)
        prof = wandecken_profil(O_, D_, F_, mit, 0.0, float(np.mean([e[2] for e in EC])) - 1.0)
        erg["wandecken_profil"] = [[[q["z"], q["P"][0], q["P"][1], q["fotos"], q["rest_m"]] for q in pr] for pr in prof]
        erg["absatz"] = absatz_aus_profil(prof); erg["absatz"]["suchmitten"] = [[round(float(x), 3) for x in m_] for m_ in mit]
        log(f"ABSATZ: {'z %.2f, Versatz je Ecke %s' % (erg['absatz']['z'], [e.get('versatz') for e in erg['absatz']['ecken']]) if erg['absatz']['gueltig'] else 'keiner (' + str(erg['absatz']['grund']) + ')'}"
            f" - {len(O_)} Silhouettenstrahlen, Kantenpunkte je Ecke {[len(pr) for pr in prof]}")
    except Exception as x_:                                                   # nie still: Grund steht im Ergebnis, der Bau bleibt dann lotrecht
        erg["absatz"] = dict(gueltig=False, grund=f"Fehler {type(x_).__name__}: {str(x_)[:160]}"); log(f"ABSATZ: FEHLER {type(x_).__name__}: {x_}")
    # Grate
    L = float(np.mean([np.linalg.norm(e[:2] - achse) for e in EC])); s_ob, s_her = s_oben_herleiten(D or {}, L); erg["s_oben"] = dict(wert=round(s_ob, 3), herleitung=s_her)
    erg["schwellen_herleitung"] = [dict(name="S_OBEN", wert=round(s_ob, 3), fallback=S_OBEN, annahme=s_her.startswith("ANNAHME"), quelle=s_her)]
    pr = []
    for k, s, kont, pxm, nh in kk:
        for gi, sx, z in grat_proben(nh, k, s, kont, EC, achse, zo, s_min=s_ob): pr.append((sx, z, k["name"], gi))
    erg["grat_proben"] = len(pr); je = {}
    for gi in range(4):
        q = [(a, b, c) for a, b, c, g in pr if g == gi]; f = profil_fit(q, float(EC[gi][2]), s_min=s_ob) if q else None
        je[str(gi)] = None if f is None else dict(knoten=f["knoten"], modell=f["modell"], fotos=f["fotos"])
    zt_m = float(np.mean([e[2] for e in EC])); fit = profil_fit([(a, b, c) for a, b, c, g in pr], zt_m, s_min=s_ob)
    erg["profil"] = fit; erg["profil_je_grat"] = je
    if fit is None: erg["grund"] = "Gratprofil: zu wenige Fotos je Fach"; return erg, kk
    erg["ringe"] = [[[round(float(x), 3) for x in p] for p in R] for R in ringe(EC, achse, fit["knoten"])]
    erg["traufe_z"] = round(zt_m, 3)
    # Ueberstand je Seite (Seite i = Ecke i -> i+1): Abstand der Traufkante zur Wandkante entlang der Aussennormalen
    W = [np.array(w["P"]) if w.get("P") else None for w in erg["wandecken"]]; ue = {}
    for i in range(4):
        a, b = EC[i][:2], EC[(i + 1) % 4][:2]; t = (b - a) / np.linalg.norm(b - a); nn = np.array([t[1], -t[0]])
        if (a - achse) @ nn < 0: nn = -nn
        ws = [w for w in (W[i], W[(i + 1) % 4]) if w is not None]
        if ws: ue[f"{i}-{(i + 1) % 4}"] = round(float(np.mean([(a - w) @ nn for w in ws])), 3)
    erg["ueberstand_m"] = ue; erg["gueltig"] = True
    return erg, kk


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("objekt"); ap.add_argument("--schreiben", action="store_true")
    ap.add_argument("--bild", default=None); ap.add_argument("--max_kameras", type=int, default=0); ap.add_argument("--ohne_laser", action="store_true")
    ap.add_argument("--profil", default=None, help="dach_profil.json (Standard audit/dach_profil.json)"); ap.add_argument("--aus", default=None, help="Ausgabe-JSON (Standard audit/dach_punkte.json; Stand nur lesen)")
    a = ap.parse_args()
    od = os.path.dirname(os.path.abspath(a.objekt)); obj = json.load(open(a.objekt)); root = os.path.dirname(os.path.dirname(od))
    au = os.path.join(root, obj.get("audit", os.path.join(od, "audit"))) if not os.path.isabs(obj.get("audit", "")) else obj["audit"]
    if not os.path.isdir(au): au = os.path.join(od, "audit")
    dp = a.profil or os.path.join(au, "dach_profil.json"); aus = a.aus or os.path.join(au, "dach_punkte.json")
    erg = dict(werkzeug="dach_punkte.py", datum=time.strftime("%Y-%m-%d %H:%M"), gueltig=False, gewaehlt=False)
    def ende(rc):
        json.dump(erg, open(aus, "w"), indent=1, ensure_ascii=False); print("->", aus)
        if a.schreiben and os.path.exists(dp):
            D = json.load(open(dp)); D["punkte_foto"] = {k: v for k, v in erg.items() if k not in ("grat_proben_roh",)}
            __import__("json_sicher").schreiben(dp, D); print(f"dach_profil.json: Block 'punkte_foto' eingetragen (gewaehlt {erg['gewaehlt']})")
        return rc
    if not os.path.exists(dp): erg["grund"] = f"{dp} fehlt"; return ende(2)
    D = json.load(open(dp)); V = vorlage(D)
    if V is None: erg["grund"] = "keine Vorlage (Traufring/Scheiben) in dach_profil.json"; return ende(2)
    kams = kameras_laden(od, os.path.join(au, "himmel_cache"))
    if a.max_kameras and len(kams) > a.max_kameras: kams = kams[:: max(1, len(kams) // a.max_kameras)]
    m, kk = messen(kams, V, D); erg.update(m)
    if not m.get("gueltig"): print("NICHT GUELTIG:", m.get("grund")); return ende(2)
    R = m["ringe"]
    # Tor (a) Rueckprojektion gegen das bisherige Dach (flaeche_foto-Ringe aus bauteile-freier Nachbildung: Traufring -> Fuss als Pyramidenstumpf)
    kk4 = [(k, s, kont, pxm) for k, s, kont, pxm, nh in kk]; fe_neu, n_neu = kontur_fehler(kk4, R, V["z_traufe"] - 3)
    FF = D.get("flaeche_foto") or {}; alt = None
    if FF.get("traufring") and FF.get("fuss"):
        tr = FF["traufring"]; o, d, n = V["o"], V["d"], V["n"]; Af = np.array(FF.get("achse") or o, float); hf = float(FF["fuss"]["halb"])
        r0 = [[*(o + u * d + v * n), tr[0]] for u, v in ((tr[1], tr[3]), (tr[2], tr[3]), (tr[2], tr[4]), (tr[1], tr[4]))]
        r1 = [[*(Af + u * d + v * n), float(FF["z_fuss"])] for u, v in ((-hf, -hf), (hf, -hf), (hf, hf), (-hf, hf))]
        alt = [r0, r1]
    fe_alt, n_alt = kontur_fehler(kk4, alt, V["z_traufe"] - 3) if alt else (None, 0)
    erg["rueckprojektion"] = dict(punktedach_m=fe_neu, fotos=n_neu, bisher_m=fe_alt, bisher_fotos=n_alt, bisher="flaeche_foto (Traufring -> Fuss)" if alt else None)
    # Tor (b) Laser nur Hoehe
    lt = None
    if not a.ohne_laser:
        lp = laser_pixel_laden(obj, m["achse"]); BZ = __import__("rahmen_absolut").bezug(au, "dach_punkte " + a.objekt)   # TOR80: k + Bodenbezug, Dach im Kamerarahmen
        lt = laser_tor(R, lp, bezug=BZ) if lp else dict(median_m=None, pixel=0, rot=False, grund="keine DOM1-Kachel")
        if alt and lp: erg["laser_bisher"] = laser_tor(alt, lp, bezug=BZ)
    erg["laser"] = lt
    besser = fe_neu is not None and (fe_alt is None or fe_neu <= fe_alt)
    erg["gewaehlt"] = bool(besser and not (lt or {}).get("rot"))
    erg["wahl_grund"] = ("gewaehlt: Rueckprojektion <= bisher und Laser-Hoehe gruen" if erg["gewaehlt"] else
                         "; ".join(x for x in (None if besser else f"Rueckprojektion {fe_neu} m > bisher {fe_alt} m", "Laser ROT" if (lt or {}).get("rot") else None) if x))
    p = m["profil"]
    print(f"TRAUFECKEN: " + " | ".join(f"{e['P']} ({len(e['fotos'])} Fotos, Rest {e['rest_px']} px, Streuung {e['streuung_m']} m)" for e in m["ecken"]))
    print(f"UEBERSTAND je Seite: {m['ueberstand_m']}; PROFIL {p['modell']} Knoten {p['knoten']} (Rest {p['rest_m']}), Fotos {p['fotos']}")
    print(f"RUECKPROJEKTION Punktedach {fe_neu} m ({n_neu} Fotos) gegen bisher {fe_alt} m; LASER {lt}; -> {erg['wahl_grund']}")
    if a.bild: bild_schreiben(a.bild, erg, kk, V)
    return ende(0 if erg["gewaehlt"] else 3)


def bild_schreiben(pfad, erg, kk, V):
    """Kontrollbild: Gratprofil (Faecher + Polygonzug) und je Ecke 2 Fotoausschnitte mit dem triangulierten Punkt."""
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 1, figsize=(6, 5)); p = erg["profil"]
    ax.scatter([f[0] for f in p["faecher"]], [f[1] for f in p["faecher"]], s=[4 + f[2] for f in p["faecher"]], c="gray", label="Fach-Median (Groesse = Fotos)")
    ax.plot([k[0] for k in p["knoten"]], [k[1] for k in p["knoten"]], "r-o", label=f"Polygonzug {p['modell']}"); ax.set_xlabel("s (Anteil Achse -> Traufecke)"); ax.set_ylabel("z m")
    ax.invert_xaxis(); ax.legend(); ax.grid(alpha=0.3); fig.tight_layout(); fig.canvas.draw(); pl = np.asarray(fig.canvas.buffer_rgba())[:, :, 2::-1].copy(); plt.close(fig)
    KN = {k["name"]: (k, s) for k, s, *_ in kk}; kach = []
    for e in erg["ecken"]:
        for fn in e.get("fotos", [])[:2]:
            k, _ = KN[fn]; im = cv2.imread(k["bild"]) if k.get("bild") and os.path.exists(k["bild"]) else None
            if im is None: continue
            s = im.shape[1] / k["W0"]; u, v, _ = proj([e["P"]], k, s); cu, cv_ = int(u[0]), int(v[0]); r = 120
            cr = im[max(0, cv_ - r):cv_ + r, max(0, cu - r):cu + r].copy()
            if cr.size == 0: continue
            cv2.circle(cr, (cu - max(0, cu - r), cv_ - max(0, cv_ - r)), 6, (0, 0, 255), 2); kach.append(cv2.resize(cr, (240, 240)))
    if kach:
        while len(kach) % 4: kach.append(np.zeros((240, 240, 3), np.uint8))
        g = np.vstack([np.hstack(kach[i:i + 4]) for i in range(0, len(kach), 4)]); pl = cv2.resize(pl, (int(pl.shape[1] * g.shape[0] / pl.shape[0]), g.shape[0]))
        pl = np.hstack([pl, g])
    cv2.imwrite(pfad, pl); print("->", pfad, "(ANSEHEN)")


if __name__ == "__main__":
    sys.exit(main())
