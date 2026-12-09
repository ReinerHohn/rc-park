#!/usr/bin/env python3
"""zylinder_oeffnung_mass.py <objekt.json> --koerper <koerper_auto.json> --id rund0 --az a0 a1 --z z0 z1 --stl modell.stl --aus <dir> [--fotos auto|a,b] - OEFFNUNG (Tuer/Fenster)
in einer GEKRUEMMTEN Wand messen: je Einzelfoto eine Zylinder-Abwicklung (Ortho auf der Mantelflaeche) des Sektors, darin Oeffnung + Gewaende als Kanten, Mehrheit ueber >= 3 Fotos.

Warum (30.11.2026, Befund Tuer f04 Schwabentor: Bestand 1129a F1 0,727, Kette 0,11-0,28, V3 0,378): die Tuer sitzt auf dem RUNDEN Treppenturm; alle Fenster-Werkzeuge
(fassade_ortho, loch_gewaende, schlitze_wandbild) entzerren auf eine EBENE (LoD2-Facette f04) - die Tuer liegt dort 0,1-0,7 m vor/hinter der Ebene, wird seitlich versetzt
oder gar nicht gefunden (fenster_auto f04 hat seit 1130 nur noch die 3 Schlitze). Vorlaeufer: fassade_zylinder.py (16.11., EIN Mosaik aus vielen Fotos, steilster Blick je Zelle -
Tuer dort "aus der Abwicklung abgelesen, kein Protokoll", V3) - hier dagegen je Foto eine eigene Abwicklung, damit Masse als PUNKTE aus >= 3 guten Fotos gemittelt werden (V3-Rezept B1).

Achse/Radius: Kreis des Rundkoerpers aus koerper_auto.json (gestalt_quelle rund_aus_umriss = Fotoumriss), nie aus der Wolke.
Messung je Foto (Bild = Abwicklung, Spalte = Bogenlaenge s = r * (az - az_mitte), Zeile = Hoehe):
  Wandhelligkeit = 80.-Perzentil der gesehenen Zellen; OEFFNUNG = groesste dunkle Komponente (g < DUNKEL x Wand) mit Kontakt zum Boden-/Sockelband (Tuer) bzw. beliebig (Fenster);
  Kanten links/rechts/oben = staerkster Grauwertsprung am Rand der Komponente (Spaltenprofil im mittleren Hoehenband), GEWAENDE = Band Nicht-Wand-Farbe um die Oeffnung
  (g < GEWAENDE x Wand), aussen begrenzt durch den Sprung zur hellen Wand.
Mehrheit: je Mass Median der Fotos mit |x - Median| <= 3 MAD (mind. 3 Fotos und mind. 60 % einig), sonst Mass = None (nicht bauen, Ursache melden).
Ausgabe: <aus>/zylinder_oeffnungen.json (achse, radius, je Oeffnung az0/az1 (Grad), z0/z1, Gewaende az0/az1/z1, n_fotos, Streuung, gestalt_quelle), Bilder je Foto + Uebersicht.
Bau: bauteile.zylinder_tuer_spaet (Vektor-Loch radial in die Zylinderwand + Gewaende-Rahmen, Bauart wie Handmodell V3).
--art schlitz (30.11., Blindpruefung Nr. 7): ganzer Mantel in SEKTOR_GRAD-Sektoren, je Foto alle Schlitzfenster, Ort gilt ab 3 Fotos und EINIG der Fotos, die ihn sahen
-> <aus>/zylinder_schlitze.json -> bauteile.zylinder_schlitze_spaet.
"""
import sys, os, json, glob, math, argparse, hashlib, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fassade_ein_foto as FE

DUNKEL = 0.27       # Loch/Tuerblatt: unter 27 % der Wandhelligkeit (gemessen f04: Blatt 0,10-0,20, Sandstein-Gewaende 0,35-0,45, Putz 1,0)
GEWAENDE = 0.60     # Gewaende (Sandstein) gegen Putz: Band am Loch unter 60 % der Wandhelligkeit
COS_MIN = 0.55      # flachster Blick auf die Mantelflaeche je Zelle (56 Grad)
MIN_FOTOS = 3
EINIG = 0.6
TOL_M = 0.04         # m Bogenlaenge: Restfehler einer Kante, bis zu dem ein Foto zur Geraden passt (2-4 Pixel bei 1 cm/Zelle)
SPREIZ_MIN = 0.4     # Spreizung tan(Blickwinkel) ueber die Fotos (~22 Grad), ab der die Tiefe aus der Steigung bestimmbar ist
SEKTOR_GRAD = 60.0   # --art schlitz: Mantel in Sektoren zerlegt, je Sektor eigene beste Fotos (ein Foto sieht frontal nur ~ +-56 Grad, COS_MIN)
SCHLITZ_B = (0.06, 0.45)   # m Breite eines Schlitzfensters (V3/Westwand: 0,12-0,25)
SCHLITZ_H = (0.25, 2.6)    # m Hoehe (V3: 0,5-2,4)
ORT_TOL = 0.30       # m Bogenlaenge/Hoehe: Schlitz-Mitten verschiedener Fotos am selben Ort (Lage-Streuung je Foto ~ dr*tan, Schlitzabstand > 1 m)


def kreis_aus_koerper(datei, kid):
    d = json.load(open(datei)); hs = d["haufen"].values() if isinstance(d["haufen"], dict) else d["haufen"]
    for h in hs:
        if h.get("id") == kid and h.get("kreis"):
            k = h["kreis"]; return np.array([k["x"], k["y"]], float), float(k["r"]), h
    raise SystemExit(f"Rundkoerper {kid} ohne Kreis in {datei}")


def abwicklung(K, im, ax, r, az, zz, mm, rk, cos_min=COS_MIN, maske=None):
    """Abwicklung eines Zylindersektors aus EINEM Foto: az (Grad, Liste der Spalten), zz (Hoehen der Zeilen, oben zuerst). maske = Stoermaske des Fotos
    (tools/foto_stoermaske.py Rohmaske, > 127 = frei; Menschen/Fahrraeder/Schilder davor -> ungesehen). Liefert (bild BGR, gesehen-Maske, cos)."""
    A, Z = np.meshgrid(np.radians(az), zz); N = np.stack([np.cos(A), np.sin(A), np.zeros_like(A)], -1).reshape(-1, 3)
    X = np.stack([ax[0] + r * np.cos(A), ax[1] + r * np.sin(A), Z], -1).reshape(-1, 3)
    R = cv2.Rodrigues(np.array(K["rvec"]))[0]; C = -R.T @ np.array(K["t"]); v = C - X; cw = (v * N).sum(1) / np.linalg.norm(v, axis=1)
    ok, mx, my, _ = FE.sichtbar(mm, K, X, rk, tol=0.35); ok &= cw >= cos_min
    bild = np.zeros((X.shape[0], 3), np.uint8)
    if ok.any():
        idx = np.flatnonzero(ok); m_ = len(idx); br = 4096; pad = (-m_) % br
        fx = np.r_[mx[idx], np.zeros(pad)].astype(np.float32).reshape(-1, br); fy = np.r_[my[idx], np.zeros(pad)].astype(np.float32).reshape(-1, br)
        bild[idx] = cv2.remap(im, fx, fy, cv2.INTER_LINEAR).reshape(-1, 3)[:m_]
        if maske is not None:
            sj = maske.shape[1] / float(im.shape[1]); frei = cv2.remap(maske, fx * sj, fy * sj, cv2.INTER_NEAREST).reshape(-1)[:m_] > 127
            ok[idx[~frei]] = False; bild[idx[~frei]] = 0
    sh = A.shape; return bild.reshape(sh + (3,)), ok.reshape(sh), cw.reshape(sh)


def _kreuzung(profil, i0, richtung, pegel, max_weg, hoch=True):
    """erste Zelle ab i0 in richtung, an der das Profil den pegel kreuzt (hoch=True: von dunkel nach hell). NaN (ungesehen) bricht ab -> None."""
    for k in range(1, max_weg):
        i = i0 + richtung * k
        if i < 0 or i >= len(profil) or not np.isfinite(profil[i]): return None
        if (profil[i] >= pegel) if hoch else (profil[i] < pegel): return i
    return None


def messen(bild, gesehen, zelle, zz, art="tuer"):
    """Oeffnung + Gewaende in EINER Abwicklung (drei Helligkeitsstufen: Loch < Gewaende < Putz, Schwellen relativ zur Wandhelligkeit, Kante = Kreuzung des Mittelpegels
    zwischen den Medianen innen/aussen). Liefert (dict Zellindizes, None) oder (None, grund)."""
    g = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY).astype(np.float32); g[~gesehen] = np.nan
    if np.isfinite(g).mean() < 0.4: return None, "Sektor zu wenig gesehen (< 40 %)"
    wand = np.nanpercentile(g, 80)
    if not wand > 40: return None, "Wand zu dunkel (Gegenlicht/Nacht)"
    dunkel = (np.nan_to_num(g, nan=255) < DUNKEL * wand).astype(np.uint8)
    dunkel = cv2.morphologyEx(dunkel, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    nl, lab, st, _ = cv2.connectedComponentsWithStats(dunkel)
    nz, nu = g.shape; kand = []
    for i in range(1, nl):
        x, y, w, h, a = st[i]; b_m, h_m = w * zelle, h * zelle
        if not (0.4 <= b_m <= 2.0 and 1.0 <= h_m <= 3.5 and a / float(w * h) >= 0.5): continue
        if art == "tuer" and zz[min(y + h - 1, nz - 1)] > 1.0: continue        # Tuer: Unterkante nahe am Boden/Stufen
        kand.append((a, i))
    if not kand: return None, "keine dunkle Oeffnung passender Groesse"
    _, li = max(kand); x, y, w, h, _ = st[li]
    y0b, y1b = y + int(0.3 * h), y + int(0.7 * h)
    with np.errstate(all="ignore"): prof = np.nanmedian(g[y0b:y1b], 0)
    cx_ = x + w // 2; innen = np.nanmedian(prof[x + w // 4: x + 3 * w // 4]); mw = int(0.4 / zelle)
    def seite(rr, rand):
        aussen = prof[rand + rr * 3: rand + rr * 12: rr] if rr > 0 else prof[max(rand - 12, 0): max(rand - 3, 0)]
        if not np.isfinite(aussen).any(): return None
        return _kreuzung(prof, cx_, rr, 0.5 * (innen + np.nanmedian(aussen)), w // 2 + mw)
    il = seite(-1, x); ir = seite(+1, x + w - 1)                           # je Seite nur, wo sie unter steilem Blick GESEHEN ist (sonst None, die andere Seite zaehlt trotzdem)
    if il is None and ir is None: return None, "keine Seitenkante gesehen"
    a_, b_ = (il if il is not None else x) + 3, (ir if ir is not None else x + w - 1) - 2
    with np.errstate(all="ignore"): zp = np.nanmedian(g[:, a_:max(b_, a_ + 1)], 1)
    ry = y + h // 2; innen_z = np.nanmedian(zp[y + h // 4: y + 3 * h // 4]); aus_z = np.nanmedian(zp[max(y - 12, 0):max(y - 3, 1)])
    io = _kreuzung(zp, ry, -1, 0.5 * (innen_z + aus_z), h // 2 + mw) if np.isfinite(aus_z) else None
    if io is None: return None, "Oberkante nicht gefunden"
    io += 1                                                                    # erste Zelle im Loch
    # GEWAENDE: vom Lochrand nach aussen bis zum Sprung zur Putzhelligkeit (Mittelpegel Gewaende/Putz)
    gl = gr = go = None
    for rr, i0 in ((-1, il), (+1, ir)):
        if i0 is None: continue
        band = prof[i0 + rr * 2: i0 + rr * 8: rr] if rr > 0 else prof[max(i0 - 8, 0): max(i0 - 2, 0)]
        if not np.isfinite(band).any(): continue
        gm = np.nanmedian(band)
        if not gm < GEWAENDE * wand: continue                                  # kein Gewaende (Putz direkt am Loch)
        k_ = _kreuzung(prof, i0, rr, 0.5 * (gm + wand), int(0.5 / zelle))
        if rr < 0: gl = k_
        else: gr = k_
    band = zp[max(io - 8, 0): max(io - 2, 0)]
    if np.isfinite(band).any() and np.nanmedian(band) < GEWAENDE * wand:
        go = _kreuzung(zp, io, -1, 0.5 * (np.nanmedian(band) + wand), int(0.8 / zelle))
    return dict(il=None if il is None else int(il) + 1, ir=None if ir is None else int(ir) - 1, io=int(io), iu=int(y + h - 1), gl=gl, gr=gr, go=go, wand=float(wand)), None


def schlitze(bild, gesehen, zelle, zz):
    """30.11.2026 (Blindpruefung Nr. 7: Treppentuermchen ohne Schlitzfenster, V3 hat sie): ALLE schmalen hohen dunklen Rechtecke einer Abwicklung (g < DUNKEL x Wand,
    Breite SCHLITZ_B, Hoehe SCHLITZ_H, hoch/breit >= 1,8, Fuellung >= 0,5, ringsum gesehen). Liefert Liste dict(sc Spalte Mitte, b m, z0, z1)."""
    g = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY).astype(np.float32); g[~gesehen] = np.nan
    if np.isfinite(g).mean() < 0.15: return []
    wand = np.nanpercentile(g, 80)
    if not wand > 40: return []
    dunkel = (np.nan_to_num(g, nan=255) < DUNKEL * wand).astype(np.uint8)
    dunkel = cv2.morphologyEx(dunkel, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    nl, lab, st, _ = cv2.connectedComponentsWithStats(dunkel); nz, nu = g.shape; out = []
    rand = cv2.dilate((~gesehen).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0       # Rand zum Ungesehenen (Verdeckungskante, Bildrand) = kein Schlitz
    for i in range(1, nl):
        x, y, w, h, a = st[i]; b_m, h_m = w * zelle, h * zelle
        if not (SCHLITZ_B[0] <= b_m <= SCHLITZ_B[1] and SCHLITZ_H[0] <= h_m <= SCHLITZ_H[1] and h_m >= 1.8 * b_m and a / float(w * h) >= 0.5): continue
        if rand[lab == i].any(): continue
        out.append(dict(sc=x + 0.5 * w, b=b_m, z1=float(zz[y]), z0=float(zz[min(y + h - 1, nz - 1)])))
    return out


def schlitze_buendeln(funde, gesehen_bei, r):
    """funde = [(foto, az Mitte Grad, tan, b, z0, z1)], gesehen_bei(foto, az, z) -> bool. Orte nach Dichte (Bogenlaenge/Hoehe, ORT_TOL, ueber die Naht +-180), je Ort
    Mehrheit: mind. MIN_FOTOS Fotos UND mind. EINIG der Fotos, die die Stelle gesehen haben. Lage frontal aus der Blickwinkel-Geraden (frontal), Masse Median."""
    P = np.array([[f[1], 0.5 * (f[4] + f[5])] for f in funde]) if funde else np.zeros((0, 2)); frei = list(range(len(funde))); orte = []
    dw = lambda a_, b_: (a_ - b_ + 180.0) % 360.0 - 180.0                       # Winkelabstand ueber die Naht +-180 (Sektor -180..-120 und 120..180 sind Nachbarn)
    nah = lambda i, j: abs(np.radians(dw(P[j, 0], P[i, 0])) * r) <= ORT_TOL and abs(P[j, 1] - P[i, 1]) <= ORT_TOL
    while frei:
        dd = [sum(1 for j in frei if nah(i, j)) for i in frei]
        k = frei[int(np.argmax(dd))]; grp = [j for j in frei if nah(k, j)]
        frei = [j for j in frei if j not in grp]; je = {}
        for j in grp: je.setdefault(funde[j][0], j)                                # je Foto ein Fund
        grp = list(je.values()); azs = {j: P[k, 0] + dw(funde[j][1], P[k, 0]) for j in grp}   # an der Naht entfaltet
        az_m = float(np.median(list(azs.values()))); zm = float(np.median(P[grp, 1]))
        ges = [n for n in gesehen_bei.fotos if gesehen_bei(n, (az_m + 180.0) % 360.0 - 180.0, zm)]; n_d = len(grp); n_s = max(len(set(ges) | set(je)), 1)
        ok = n_d >= MIN_FOTOS and n_d >= EINIG * n_s
        az_f, st = frontal([(azs[j], funde[j][2]) for j in grp], r, tol_m=ORT_TOL / 2) if ok else (None, dict(grund="zu wenig Fotos"))
        if ok and az_f is None: az_f = az_m                                       # Blickgerade uneinig -> Median der Mitten (Lage), Fotos einig ueber den Ort
        if az_f is not None: az_f = (az_f + 180.0) % 360.0 - 180.0
        orte.append(dict(art="schlitz", azimut=None if az_f is None else round(az_f, 2), breite=round(float(np.median([funde[j][3] for j in grp])), 3),
                         z0=round(float(np.median([funde[j][4] for j in grp])), 3), z1=round(float(np.median([funde[j][5] for j in grp])), 3),
                         n_fotos=n_d, gesehen_von=n_s, fotos=sorted(je), gueltig=bool(ok), statistik=st))
    return sorted(orte, key=lambda o: (-o["gueltig"], -o["n_fotos"]))


def mehrheit(werte):
    w = np.array([v for v in werte if v is not None], float)
    if len(w) < MIN_FOTOS: return None, dict(n=len(w), grund=f"nur {len(w)} Fotos (< {MIN_FOTOS})")
    m = np.median(w); mad = max(np.median(np.abs(w - m)) * 1.4826, 0.01); ein = np.abs(w - m) <= 3 * mad
    if ein.sum() < MIN_FOTOS or ein.mean() < EINIG: return None, dict(n=len(w), einig=int(ein.sum()), grund="Fotos uneinig")
    return float(np.median(w[ein])), dict(n=len(w), einig=int(ein.sum()), streuung=round(float(np.std(w[ein])), 3))


def frontal(paare, r, tol_m=TOL_M):
    """Kante aus Fotos verschiedener Blickrichtung: paare = [(az Grad, tan Blickwinkel)]. Theil-Sen-Gerade az = a + b * tan, Ausreisser (Verdeckung, Schild, Fehlgriff
    Laibung/Gewaende) > max(3 MAD, tol_m) weg, Neuberechnung. Liefert (a = Lage frontal in Grad, stat mit dr = -b in m). Zu wenig Blickspreizung -> Mehrheit, dr None."""
    if len(paare) < MIN_FOTOS: return None, dict(n=len(paare), grund=f"nur {len(paare)} Fotos (< {MIN_FOTOS})")
    w = np.array([p_[0] for p_ in paare], float); t = np.array([p_[1] for p_ in paare], float); g = np.pi / 180 * r
    if t.max() - t.min() < SPREIZ_MIN:
        m, st = mehrheit(list(w)); st["dr"] = None; st["hinweis"] = "Blickspreizung zu klein - Mehrheit ohne Tiefe"; return m, st
    best = None
    for _ in range(2):
        sl = [(w[j] - w[i]) / (t[j] - t[i]) for i in range(len(w)) for j in range(i + 1, len(w)) if abs(t[j] - t[i]) > 0.05]
        b = float(np.median(sl)) if sl else 0.0; a0 = float(np.median(w - b * t)); res = (w - a0 - b * t) * g
        mad = max(float(np.median(np.abs(res))) * 1.4826, 0.005); ein = np.abs(res) <= max(3 * mad, tol_m)
        best = (a0, b, ein)
        if ein.sum() < MIN_FOTOS or ein.all(): break
        w, t = w[ein], t[ein]; best = (a0, b, np.ones(len(w), bool))
    a0, b, ein = best
    if ein.sum() < MIN_FOTOS or ein.sum() < EINIG * len(paare): return None, dict(n=len(paare), einig=int(ein.sum()), grund="Fotos uneinig (auch nach Blickwinkel)")
    res = (w[ein] - a0 - b * t[ein]) * g
    return a0, dict(n=len(paare), einig=int(ein.sum()), streuung_m=round(float(np.std(res)), 3), dr=round(-b * g, 3), tan_bereich=[round(float(t.min()), 2), round(float(t.max()), 2)])


def kandidaten(od, fd, ax, r, az_m, z_m, maxn=14, cos_min=0.6):
    mp = os.path.join(od, "messprotokoll"); P = np.array([ax[0] + r * np.cos(np.radians(az_m)), ax[1] + r * np.sin(np.radians(az_m)), z_m]); Nm = np.array([np.cos(np.radians(az_m)), np.sin(np.radians(az_m)), 0.0]); out = []
    for kf in glob.glob(os.path.join(mp, "K-*.json")):
        n = os.path.basename(kf)[2:-5]
        if "video" in n or not glob.glob(os.path.join(fd, n + ".*")): continue
        K = FE.kamera(kf)
        if K is None or (n.startswith(("dl_", "neu__")) and not K.get("vertrauen")): continue
        R = cv2.Rodrigues(np.array(K["rvec"]))[0]; C = -R.T @ np.array(K["t"]); v = C - P; d = np.linalg.norm(v); cw = v @ Nm / d; p = R @ P + np.array(K["t"])
        if d > 60 or d < 2 or cw < cos_min or p[2] <= 0: continue
        u = K["f_px"] * p[0] / p[2] + K["cx"]; vv = K["f_px"] * p[1] / p[2] + K["cy"]
        if not (0.05 * 2 * K["cx"] < u < 0.95 * 2 * K["cx"] and 0.05 * 2 * K["cy"] < vv < 0.95 * 2 * K["cy"]): continue
        out.append((d / K["f_px"] / max(cw, 0.1), n))                     # Meter je Pixel / Blickguete: frontal + nah zuerst
    out.sort(); return [n for _, n in out[:maxn]]


SEKTOR_RAND_BREITEN = 1.0   # Sektor je Seite um so viele TUERBREITEN (Bogenlaenge) erweitert: Gewaende (<= 0,5 m) + Putzband fuer die Wandhelligkeit (80.-Perzentil)
Z_UNTEN, Z_OBEN = 0.5, 1.2  # m unter der Zone / ueber ihrer Oberkante: Sockel/Stufen bzw. Gewaende-Oberkante (Suche bis 0,8 m ueber dem Sturz, messen()) + 12-Zellen-Putzband


def tueren_auf_rundkoerpern(fenster, koerper, rand_breiten=None, z_unten=None, z_oben=None):
    """KET51 (02.12.2026, Tuer f04 1201e zackig: das ebene Wandbild-Gewaende auf dem Rundturm): Tueren der Fensterliste (art 'tuer', Eintraege von loch_gewaende auf
    einer EBENEN Facette), die auf einem Rundkoerper mit FOTO-Kreis (koerper_auto.json, rund_aus_umriss) liegen -> Messauftraege fuer die Zylinder-Abwicklung.
    Ort statt Handangabe (vorher --az -55 60 --z -0,2 3,6 von Hand, Teilbau 30.11.): Zonenmitte auf der Facette naeher an der Achse als r + halbe Tuerbreite;
    Sektor = Azimut der Zonenraender um die Achse, je Seite um rand_breiten x Tuerbreite (Bogenlaenge) erweitert; z = Zone - z_unten .. Oberkante + z_oben.
    -> Liste dict(rund_id, az [a0, a1], z [z0, z1], fassade, zone [u0, u1, z0, z1], abstand)."""
    rb = SEKTOR_RAND_BREITEN if rand_breiten is None else rand_breiten; zu = Z_UNTEN if z_unten is None else z_unten; zo = Z_OBEN if z_oben is None else z_oben
    hs = koerper.get("haufen") or {}; hs = list(hs.values()) if isinstance(hs, dict) else list(hs); out = []
    kreise = [(h["id"], np.array([h["kreis"]["x"], h["kreis"]["y"]], float), float(h["kreis"]["r"])) for h in hs
              if h.get("kreis") and h.get("id") and (h.get("mass_quelle") == "foto_umriss" or (h.get("gestalt_quelle") or {}).get("art") == "foto")]
    for fid, F in (fenster or {}).items():
        if not isinstance(F, dict) or F.get("o") is None: continue
        o, d = np.array(F["o"], float)[:2], np.array(F["d"], float)[:2]
        for f in F.get("fenster", []):
            if f.get("art") != "tuer": continue
            b = float(f["u1"] - f["u0"]); pm = o + 0.5 * (f["u0"] + f["u1"]) * d
            for rid, ax, r in kreise:
                ab = float(np.linalg.norm(pm - ax))
                if ab > r + 0.5 * b: continue                                  # Tuer liegt nicht auf diesem Rundkoerper
                az_ = [math.degrees(math.atan2(*(o + u * d - ax)[::-1])) for u in (f["u0"], f["u1"])]
                a0, a1 = min(az_), max(az_)
                if a1 - a0 > 180: a0, a1 = a1 - 360.0, a0                      # ueber die Naht +-180
                rand = math.degrees(rb * b / r)
                out.append(dict(rund_id=rid, az=[round(a0 - rand, 1), round(a1 + rand, 1)], z=[round(float(f["z0"]) - zu, 2), round(float(f["z1"]) + zo, 2)],
                                fassade=fid, zone=[round(float(f[k]), 3) for k in ("u0", "u1", "z0", "z1")], abstand=round(ab, 3), radius=round(r, 3)))
    return out


def auto_main(a):
    """--auto: je Tuer auf einem Rundkoerper (tueren_auf_rundkoerpern) die Zylinder-Abwicklung messen; alle Oeffnungen in <aus>/zylinder_oeffnungen.json
    (je Oeffnung achse/radius + 'ersetzt' = Eintrag der Fensterliste, den das Vektor-Bauteil ersetzt; bauteile.fenster_aus_json/loch_gewaende_spaet bauen ihn dann nicht).
    rc 0 = mind. eine gueltig, 3 = keine Tuer auf einem Rundkoerper / keine gueltig (Bericht, kein Fehler)."""
    import shutil, tempfile
    os.makedirs(a.aus, exist_ok=True); ziel = os.path.join(a.aus, "zylinder_oeffnungen.json")
    auftraege = tueren_auf_rundkoerpern(json.load(open(a.auto)), json.load(open(a.koerper)))
    if os.path.exists(ziel): os.remove(ziel)                                    # kein Altstand eines frueheren Laufs
    if not auftraege: print("keine Tuer auf einem Rundkoerper mit Foto-Kreis - nichts zu messen"); return 3
    alle = []; erster = None
    for k, t in enumerate(auftraege):
        print(f"AUFTRAG {k}: Tuer {t['fassade']} zone {t['zone']} auf {t['rund_id']} (Abstand Achse {t['abstand']} m, r {t['radius']}) -> Sektor az {t['az']}, z {t['z']}")
        tmp = tempfile.mkdtemp(prefix="zyl_", dir=a.aus)
        rc = main([a.objekt, "--koerper", a.koerper, "--id", t["rund_id"], "--az", str(t["az"][0]), str(t["az"][1]), "--z", str(t["z"][0]), str(t["z"][1]),
                   "--stl", a.stl, "--aus", tmp, "--fotos", a.fotos, "--zelle", str(a.zelle), "--max_fotos", str(a.max_fotos)])
        p = os.path.join(tmp, "zylinder_oeffnungen.json")
        if rc == 0 and os.path.exists(p):
            J = json.load(open(p)); erster = erster or J
            for oe in J.get("oeffnungen", []):
                oe.update(achse=J["achse"], radius=J["radius"], ersetzt=dict(fassade=t["fassade"], zone=t["zone"]), sektor=dict(az=t["az"], z=t["z"]))
                alle.append(oe)
            for f_ in glob.glob(os.path.join(tmp, "*.jpg")): shutil.move(f_, os.path.join(a.aus, f"zyl{k}_" + os.path.basename(f_)))
        shutil.rmtree(tmp, ignore_errors=True)
    if not erster: print("keine Messung"); return 3
    out = dict(erster, oeffnungen=alle, auftraege=auftraege, quelle=erster["quelle"] + " | --auto: Sektor je Tuer aus Fensterliste + Foto-Kreis (KET51)")
    json.dump(out, open(ziel, "w"), indent=1)
    n_ok = sum(1 for o in alle if o.get("gueltig")); print(f"{n_ok} von {len(alle)} Zylinder-Oeffnungen gueltig -> {ziel}")
    return 0 if n_ok else 3


def schlitz_bereich(koerper, kid=None):
    """--art schlitz ohne --az (Kettenstufe bauplan_zylinder_schlitze, 09.12.2026 TOR72: Schlitzfenster des Treppenturms fehlten im Kettenmodell, der Baustein
    bauteile.zylinder_schlitze_spaet war seit 30.11. da, aber keine Stufe rief die Messung auf): Rundkoerper = kid oder der erste angenommene mit Foto-Umriss;
    Sektor = ganzer Mantel (-180..180); Hoehe = 0 .. Unterkante des Kranzes/Traufe aus dem gemessenen Profil (dach.z_traufe bzw. letzte Profilhoehe).
    -> dict(id, az, z, z_quelle, hinweis) oder None. Nur EIN Rundkoerper je Lauf (zylinder_schlitze.json traegt eine Achse) - weitere im Hinweis."""
    hs = koerper["haufen"].values() if isinstance(koerper.get("haufen"), dict) else koerper.get("haufen") or []
    kand = [h for h in hs if h.get("form") == "rund" and h.get("kreis") and h.get("mass_quelle") == "foto_umriss" and h.get("angenommen") is not False
            and (kid is None or h.get("id") == kid)]
    if not kand: return None
    h = kand[0]; P = h.get("profil") or []; D = h.get("dach") or {}
    if D.get("gueltig") and D.get("z_traufe"): z1, zq = float(D["z_traufe"]), "Traufe des Kegeldachs (rund_aus_umriss.kegeldach)"
    elif P: z1, zq = float(P[-1][0]), "oberste Profilhoehe (rund_aus_umriss)"
    else: return None
    kr = [float(p[0]) for p, q in zip(P[:-1], P[1:]) if float(q[1]) > 1.08 * float(np.median([x[1] for x in P])) and float(p[0]) < z1]   # Kranz: Ausladung wie rund_aus_umriss.traufe
    if kr: z1, zq = kr[0], "Unterkante des Kranzes (erste Profilhoehe mit Ausladung > 8 % ueber dem Schaftmedian, wie rund_aus_umriss.traufe)"
    hin = [f"weiterer Rundkoerper {x.get('id')} nicht gemessen (zylinder_schlitze.json traegt eine Achse)" for x in kand[1:]]
    return dict(id=h.get("id"), az=[-180.0, 180.0], z=[0.0, round(z1, 3)], z_quelle=zq, hinweis=hin)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--koerper", required=True); ap.add_argument("--id", default="rund0")
    ap.add_argument("--az", nargs=2, type=float, help="Sektor (Grad, +x = 0, mathematisch positiv)"); ap.add_argument("--z", nargs=2, type=float, default=[0.0, 3.5])
    ap.add_argument("--stl", required=True); ap.add_argument("--aus", required=True); ap.add_argument("--fotos", default="auto"); ap.add_argument("--zelle", type=float, default=0.01)
    ap.add_argument("--art", default="tuer"); ap.add_argument("--max_fotos", type=int, default=14)
    ap.add_argument("--auto", default=None, help="KET51: Fensterliste (fenster_auto.json) - Sektoren je Tuer auf einem Rundkoerper selbst bestimmen (statt --az/--z)")
    a = ap.parse_args(argv)
    if a.auto: return auto_main(a)
    if a.art == "schlitz" and a.az is None:                                     # 09.12.2026 TOR72: Kettenstufe ohne Handwerte - ganzer Mantel, Schaft aus dem Foto-Profil
        os.makedirs(a.aus, exist_ok=True); ziel = os.path.join(a.aus, "zylinder_schlitze.json")
        if os.path.exists(ziel): os.remove(ziel)                                # kein Altstand eines frueheren Laufs
        b = schlitz_bereich(json.load(open(a.koerper)), a.id if "--id" in (argv or sys.argv) else None)
        if b is None: print("SCHLITZE: kein Rundkoerper mit Foto-Umriss (mass_quelle foto_umriss, angenommen) - nichts zu messen"); return 3
        for w_ in b["hinweis"]: print("SCHLITZE HINWEIS: " + w_)
        a.id, a.az, a.z = b["id"], b["az"], b["z"]; print(f"SCHLITZE AUTO: {a.id} Mantel az {a.az}, Schaft z {a.z} ({b['z_quelle']})")
    if a.az is None: ap.error("--az fehlt (oder --auto)")
    os.makedirs(a.aus, exist_ok=True)
    od = os.path.dirname(os.path.abspath(a.objekt)); root = os.path.dirname(os.path.dirname(od)); obj = json.load(open(a.objekt)); fd = os.path.join(root, obj["fotos_dir"])
    ax, r, h = kreis_aus_koerper(a.koerper, a.id)
    import trimesh, render_kern as rk
    mm = trimesh.load(a.stl); mm.apply_scale(float(obj.get("stl_massstab", 87)) / 1000.0)
    c = a.zelle; az_m = 0.5 * (a.az[0] + a.az[1]); zz = a.z[1] - (np.arange(int(round((a.z[1] - a.z[0]) / c))) + 0.5) * c
    namen = kandidaten(od, fd, ax, r, az_m, 0.5 * (a.z[0] + a.z[1]), a.max_fotos) if a.fotos == "auto" else a.fotos.split(",")
    fotos = {n: (FE.kamera(os.path.join(od, "messprotokoll", "K-" + n + ".json")), cv2.imread(glob.glob(os.path.join(fd, n + ".*"))[0])) for n in namen}
    try:
        import foto_stoermaske as FS; md = os.path.join(FS.CACHE, os.path.basename(od), FS.ROH)
    except Exception: md = None
    masken = {n: (cv2.imread(os.path.join(md, n + ".png"), 0) if md and os.path.exists(os.path.join(md, n + ".png")) else None) for n in namen}
    print(f"Stoermaske: {sum(m_ is not None for m_ in masken.values())} von {len(namen)} Fotos ({md})")
    print(f"Rundkoerper {a.id}: Achse {ax.round(3).tolist()} r {r:.3f} ({(h.get('gestalt_quelle') or {}).get('werkzeug')}); Sektor az {a.az}, {len(namen)} Fotos")

    if a.art == "schlitz": return schlitze_main(a, od, fd, ax, r, h, mm, rk, obj)

    def messe_alle(r_e, bilder=False):
        n_s = int(round(np.radians(a.az[1] - a.az[0]) * r_e / c)); az = a.az[0] + (np.arange(n_s) + 0.5) * c / r_e * 180 / np.pi; je = []; kacheln = []
        for n, (K, im) in fotos.items():
            bild, ges, cw = abwicklung(K, im, ax, r_e, az, zz, mm, rk, maske=masken.get(n))
            m, grund = messen(bild, ges, c, zz, a.art)
            rec = dict(foto=n, cos_mitte=round(float(np.nanmax(cw[:, cw.shape[1] // 2])), 3), gesehen=round(float(ges.mean()), 3), grund=grund)
            if m:
                s2az = lambda i: None if i is None else float(az[min(max(int(i), 0), len(az) - 1)])
                z2 = lambda i: None if i is None else float(zz[min(max(int(i), 0), len(zz) - 1)])
                rec.update(az0=s2az(m["il"]), az1=s2az(m["ir"]), z1=z2(m["io"]), z0=z2(m["iu"]), g_az0=s2az(m["gl"]), g_az1=s2az(m["gr"]), g_z1=z2(m["go"]))
            je.append(rec)
            if bilder:
                mal = bild.copy()
                if m:
                    for key, col in (("il", (0, 0, 255)), ("ir", (0, 0, 255)), ("gl", (0, 200, 255)), ("gr", (0, 200, 255))):
                        if m.get(key) is not None: cv2.line(mal, (m[key], 0), (m[key], mal.shape[0] - 1), col, 2)
                    for key, col in (("io", (0, 0, 255)), ("go", (0, 200, 255))):
                        if m.get(key) is not None: cv2.line(mal, (0, m[key]), (mal.shape[1] - 1, m[key]), col, 2)
                cv2.putText(mal, n[-24:], (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1); cv2.imwrite(os.path.join(a.aus, f"abw_{n}.jpg"), mal); kacheln.append(mal)
                f_ = lambda v: "-" if v is None else f"{v:.2f}"
                print(f"  {n[-36:]:36s} " + (" ".join(f"{k} {f_(rec.get(k))}" for k in ("az0", "az1", "z0", "z1", "g_az0", "g_az1", "g_z1")) if m else f"- {grund}"))
        return je, kacheln

    # FLAECHENTIEFE + LAGE durch TRIANGULATION der Kanten (statt Mittel): liegt die Tuerflaeche dr hinter dem angenommenen Kreis (Rundkoerper dort abgeflacht,
    # rund_aus_umriss.flaechen_probe), wandert jede Kante in der Abwicklung um -dr * tan(Blickwinkel). Je Kante robuste Gerade s(tan) ueber die Fotos:
    # Achsenabschnitt = Lage frontal (unabhaengig von dr), Steigung = -dr. Gemessen 30.11.: aus links/rechts schraegen Fotos lag die Tuer 0,13 m auseinander.
    je, kacheln = messe_alle(r, bilder=True)
    for j in je:
        K = fotos[j["foto"]][0]; R = cv2.Rodrigues(np.array(K["rvec"]))[0]; C = -R.T @ np.array(K["t"]); A = np.radians(az_m)
        P = np.array([ax[0] + r * np.cos(A), ax[1] + r * np.sin(A), 1.3]); v = C - P; v /= np.linalg.norm(v)
        j["tan"] = round(float(v @ np.array([-np.sin(A), np.cos(A), 0.0]) / max(v @ np.array([np.cos(A), np.sin(A), 0.0]), 0.05)), 4)
    if kacheln:
        hmax = max(k.shape[0] for k in kacheln); cv2.imwrite(os.path.join(a.aus, "uebersicht.jpg"), np.hstack([np.pad(k, ((0, hmax - k.shape[0]), (0, 6), (0, 0))) for k in kacheln[:8]]))
    erg = {}; stat = {}; tiefen = []
    for key in ("az0", "az1", "g_az0", "g_az1"):
        erg[key], stat[key] = frontal([(j[key], j["tan"]) for j in je if j.get(key) is not None], r)
        if stat[key].get("dr") is not None: tiefen.append(stat[key]["dr"])
    for key in ("z0", "z1", "g_z1"):
        erg[key], stat[key] = mehrheit([j.get(key) for j in je])
    dr_e = float(np.median(tiefen)) if len(tiefen) >= 2 else 0.0; r_e = r + dr_e
    print(f"Flaechentiefe aus {len(tiefen)} Kanten: dr {dr_e:+.3f} m (je Kante {[round(t_, 3) for t_ in tiefen]}) -> Flaeche bei Radius {r_e:.3f}")
    sweep = dict(dr_je_kante=[round(t_, 3) for t_ in tiefen], dr=round(dr_e, 3))
    gut = [j["foto"] for j in je if j.get("az0") is not None or j.get("az1") is not None]
    ok = all(erg[k] is not None for k in ("az0", "az1", "z1"))
    gid = "fm:zylinder_oeffnung_mass:" + hashlib.sha1(json.dumps([a.id, a.az, sorted(gut)]).encode()).hexdigest()[:10]
    oe = dict(art=a.art, rund_id=a.id, **{k: (None if v is None else round(v, 3)) for k, v in erg.items()}, statistik=stat, fotos=gut, gueltig=ok,
              gestalt_quelle=dict(id=gid, werkzeug="zylinder_oeffnung_mass", art="foto", n_fotos=len(gut), fotos=gut[:12]) if ok else None)
    if ok and erg["z0"] is not None and erg["z0"] < 0.3: oe["z0"] = round(min(erg["z0"], 0.0), 3)   # Tuer: Schwelle am Boden (Sockelband dunkel) -> bis Boden
    # BAUMASSE im Rahmen der Frontalrichtung az_m (x = radial entlang der Normale bei az_m, y = seitlich): frontale Lage y = r sin(az - az_m) (Parallelprojektion
    # der Frontalansicht), Tiefen je Kantenpaar aus der Steigung: Blatt (Loch-Kanten) und Gewaende-Stirn getrennt (Blatt sitzt in der Laibung zurueck).
    yy = lambda v: None if v is None else round(float(r * np.sin(np.radians(v - az_m))), 3)
    dmed = lambda ks: (lambda L: round(float(np.median(L)), 3) if L else None)([stat[k]["dr"] for k in ks if stat.get(k, {}).get("dr") is not None])
    dr_b, dr_g = dmed(("az0", "az1")), dmed(("g_az0", "g_az1"))
    oe.update(az_frontal=round(az_m, 3), y0=yy(erg["az0"]), y1=yy(erg["az1"]), g_y0=yy(erg["g_az0"]), g_y1=yy(erg["g_az1"]),
              r_blatt=None if dr_b is None else round(r + dr_b, 3), r_gewaende=None if dr_g is None else round(r + dr_g, 3),
              laibung_tiefe=None if dr_b is None or dr_g is None else round(dr_g - dr_b, 3))
    print(f"Bau: Loch y {oe['y0']}..{oe['y1']} (Breite {None if oe['y0'] is None or oe['y1'] is None else round(oe['y1'] - oe['y0'], 3)} m), z {oe['z0']}..{oe['z1']}, Blatt r {oe['r_blatt']}; "
          f"Gewaende y {oe['g_y0']}..{oe['g_y1']} bis z {oe['g_z1']}, Stirn r {oe['r_gewaende']}, Laibung {oe['laibung_tiefe']} m")
    out = dict(quelle="tools/zylinder_oeffnung_mass.py (je Foto Zylinder-Abwicklung, Mehrheit/MAD >= 3 Fotos)", achse=ax.round(4).tolist(), radius=round(r_e, 4), radius_kreis=round(r, 4), tiefe=sweep, koerper=os.path.abspath(a.koerper),
               kreis_quelle=(h.get("gestalt_quelle") or {}).get("werkzeug"), zelle=c, je_foto=je, oeffnungen=[oe])
    json.dump(out, open(os.path.join(a.aus, "zylinder_oeffnungen.json"), "w"), indent=1)
    print(("GUELTIG" if ok else "UNGUELTIG") + f": {json.dumps({k: oe[k] for k in ('az0', 'az1', 'z0', 'z1', 'g_az0', 'g_az1', 'g_z1')})} aus {len(gut)} Fotos")
    return 0


def schlitze_main(a, od, fd, ax, r, h, mm, rk, obj):
    """--art schlitz: den ganzen Sektor a.az in SEKTOR_GRAD-Stuecke, je Stueck die besten Fotos (kandidaten), je Foto alle Schlitze, Buendelung je Ort ueber die Fotos."""
    c = a.zelle; zz = a.z[1] - (np.arange(int(round((a.z[1] - a.z[0]) / c))) + 0.5) * c; funde = []; sicht = {}
    try:
        import foto_stoermaske as FS; md = os.path.join(FS.CACHE, os.path.basename(od), FS.ROH)
    except Exception: md = None
    n_sek = max(1, int(np.ceil((a.az[1] - a.az[0]) / SEKTOR_GRAD)))
    for k in range(n_sek):
        s0 = a.az[0] + k * (a.az[1] - a.az[0]) / n_sek; s1 = a.az[0] + (k + 1) * (a.az[1] - a.az[0]) / n_sek; sm = 0.5 * (s0 + s1)
        n_s = int(round(np.radians(s1 - s0) * r / c)); az = s0 + (np.arange(n_s) + 0.5) * c / r * 180 / np.pi
        namen = kandidaten(od, fd, ax, r, sm, 0.5 * (a.z[0] + a.z[1]), a.max_fotos, cos_min=COS_MIN) if a.fotos == "auto" else a.fotos.split(",")
        for n in namen:
            K = FE.kamera(os.path.join(od, "messprotokoll", "K-" + n + ".json")); im = cv2.imread(glob.glob(os.path.join(fd, n + ".*"))[0])
            mk = cv2.imread(os.path.join(md, n + ".png"), 0) if md and os.path.exists(os.path.join(md, n + ".png")) else None
            bild, ges, cw = abwicklung(K, im, ax, r, az, zz, mm, rk, maske=mk)
            if ges.mean() < 0.05: continue
            sicht[(n, k)] = (ges, az); R_ = cv2.Rodrigues(np.array(K["rvec"]))[0]; C = -R_.T @ np.array(K["t"])
            gef = schlitze(bild, ges, c, zz)
            for f in gef:
                azc = float(np.interp(f["sc"], np.arange(len(az)), az)); A = np.radians(azc)
                v = C - np.array([ax[0] + r * np.cos(A), ax[1] + r * np.sin(A), 0.5 * (f["z0"] + f["z1"])]); v /= np.linalg.norm(v)
                tn = float(v @ np.array([-np.sin(A), np.cos(A), 0.0]) / max(v @ np.array([np.cos(A), np.sin(A), 0.0]), 0.05))
                funde.append((n, azc, tn, f["b"], f["z0"], f["z1"]))
            mal = bild.copy()
            for f in gef:
                cv2.rectangle(mal, (int(f["sc"] - 0.5 * f["b"] / c), int((a.z[1] - f["z1"]) / c)), (int(f["sc"] + 0.5 * f["b"] / c), int((a.z[1] - f["z0"]) / c)), (0, 0, 255), 2)
            cv2.imwrite(os.path.join(a.aus, f"schlitz_s{k}_{n}.jpg"), cv2.resize(mal, None, fx=0.5, fy=0.5))
            print(f"  Sektor {s0:.0f}..{s1:.0f} {n[-30:]:30s} gesehen {ges.mean():.2f}: {len(gef)} Schlitze " + " ".join(f"az {np.interp(f['sc'], np.arange(len(az)), az):.0f} z {f['z0']:.1f}-{f['z1']:.1f}" for f in gef))

    def gesehen_bei(n, azg, z):
        for (n_, k), (ges, az) in sicht.items():
            if n_ != n or not az[0] <= azg <= az[-1]: continue
            i = int(round((a.z[1] - z) / c - 0.5)); j = int(np.argmin(np.abs(az - azg)))
            if 0 <= i < ges.shape[0] and ges[i, j]: return True
        return False
    gesehen_bei.fotos = sorted({n for n, _ in sicht})
    orte = schlitze_buendeln(funde, gesehen_bei, r)
    for o in orte:
        if o["gueltig"]: o["gestalt_quelle"] = dict(id="fm:zylinder_oeffnung_mass:" + hashlib.sha1(json.dumps([a.id, o["azimut"], o["z0"], o["fotos"]]).encode()).hexdigest()[:10],
                                                    werkzeug="zylinder_oeffnung_mass", art="foto", n_fotos=o["n_fotos"], fotos=o["fotos"][:12])
        print(("SCHLITZ " if o["gueltig"] else "  verworfen ") + f"az {o['azimut']} z {o['z0']}..{o['z1']} b {o['breite']} aus {o['n_fotos']}/{o['gesehen_von']} Fotos")
    out = dict(quelle="tools/zylinder_oeffnung_mass.py --art schlitz (je Foto Zylinder-Abwicklung, Schlitze je Ort, Mehrheit >= 3 Fotos)", achse=ax.round(4).tolist(), radius=round(r, 4),
               koerper=os.path.abspath(a.koerper), rund_id=a.id, zelle=c, sektoren=n_sek, n_funde=len(funde), oeffnungen=orte)
    json.dump(out, open(os.path.join(a.aus, "zylinder_schlitze.json"), "w"), indent=1)
    n_ok = sum(o['gueltig'] for o in orte); print(f"{n_ok} Schlitze gueltig von {len(orte)} Orten ({len(funde)} Funde)"); return 0 if n_ok else 3   # rc 3 = nichts zu bauen (Bericht)


if __name__ == "__main__":
    sys.exit(main())
