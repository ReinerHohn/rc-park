#!/usr/bin/env python3
"""normteil_massstab.py - MASSSTAB AUS EINEM NORMTEIL IM BILD: rundes Verkehrszeichen (rote Scheibe, z. B. Zeichen 267) als unabhaengiges Gebaeudemass (29.11.2026).
Synonyme: Verkehrsschild, Schild, Ronde, bekanntes Mass, Referenzobjekt, Eichung, Massstab eichen, Gebaeudemass, Lichtkante.
Verwandt/Vorlaeufer: tools/massstab_hoehe_tor.py (Massstab gegen Laser/Wolke/GPS - keine davon ist ein Mass AM Gebaeude), tools/foto_mass.py (Handmessung zweier
  Bildpunkte), tools/massstab_teile.py (je Teil). Neu: ein genormtes Teil wird in den schon eingeordneten Fotos automatisch gefunden und im Modellrahmen vermessen.
Anlass (Nutzer 29.11.2026, Spec modelle/SPEC_H0_TEIL_FUER_TEIL.md R2/O3): "Ich habe doch dieses Verkehrsschild, da muesst ihr doch den Massstab direkt messen koennen."
  Im Netz gab es kein Gebaeudemass; Laser (k 0,969) und GPS (+2 %) widersprachen sich in der Richtung.

VERFAHREN (nichts von Hand, kein Wert eines Objekts im Code):
  1. Je eingeordnetem Foto (messprotokoll/K-*.json: rvec, t, f_px, cx, cy, k1) rote, kompakte Ellipsen suchen (HSV-Rot, Ellipsenfit, Fuellgrad, heller Querbalken).
  2. Mittelpunkt-Strahlen aller Kandidaten: 3D-Punkt mit den meisten Kameras (RANSAC ueber Strahlpaare, Toleranz = Bruchteil der Ellipsengroesse im Bild).
  3. Kreis im Raum (Mitte, Normale, Radius) an die Randpunkte aller Kameras anpassen (kleinste Quadrate; Randstrahl -> Ebene -> Abstand zur Mitte - r).
  4. Roter Durchmesser im Modellrahmen (m) + Streuung je Kamera (Radius je Kamera einzeln bei fester Ebene) -> Standardfehler.
  5. Normgroessen der Ronde (VzKat: 420 / 600 / 750 mm) beziehen sich auf die PLATTE samt weisser Lichtkante. Verhaeltnis Platte/Rot wird an einem Nahfoto
     GEMESSEN (--nah FOTO: radiale Profile Rot -> Weiss -> Hintergrund), nicht angenommen. Ohne --nah: Lichtkante als ANNAHME aus LICHTKANTE_MM, im Beleg markiert.
  6. Groessenklasse = naechste Normgroesse (Klassen liegen >= 25 % auseinander; der Vormassstab muss nur grob stimmen); k = Norm / gemessen.
     k > 1: Modellrahmen ist zu KLEIN; k < 1: zu gross. Urteil 'vereinbar', wenn |k - 1| <= K_SIGMA x Standardfehler (dann kein Massstabsfehler nachweisbar).
Ausgabe: audit/normteil_massstab.json + .jpg (Ausschnitte mit Ellipse und rueckprojiziertem Kreis). Exit 0 = gemessen, 3 = kein Normteil in >= MIN_KAM Kameras.
Aufruf: tools/py tools/normteil_massstab.py modelle/<obj>/objekt.json --fotos <ordner> [--nah FOTO ...] [--aus audit/normteil_massstab.json] [--max-fotos N]
"""
import sys, os, json, glob, argparse, math
import numpy as np, cv2

RONDEN_MM = (420.0, 600.0, 750.0)   # VzKat/StVO: Rondendurchmesser Groesse 1/2/3 (Platte samt Lichtkante)
LICHTKANTE_MM = {420.0: 8.0, 600.0: 10.0, 750.0: 12.0}   # ANNAHME (nur ohne --nah): Breite der weissen Lichtkante je Groesse
MIN_KAM = 4            # Kreis im Raum hat 6 Unbekannte; >= 4 Kameras aus verschiedenen Richtungen, sonst kein Urteil
MIN_D_PX = 24          # kleinere Ellipsen: Rand auf < 4 % genau, zaehlen nicht
K_SIGMA = 3.0          # 3-Sigma-Urteil
RAND_PX = 1.0          # systematische Randlage des Farbrands (Pixel am Durchmesser): Unschaerfe 1 Sigma ~ 1 px, Schwellenlage; Herleitung test_normteil_massstab A (+0,5 % bei 300 px)
ROT_S_MIN = 85         # 29.11. am echten Zeichen gemessen: ausgeblichene Folie S 95-116 (V 225), frische S > 150; Trennung vom Sandstein ueber den FARBTON, nicht die Saettigung
ROT_H_UNTEN = 165      # Verkehrsrot liegt blaustichig (OpenCV-H 165-179 und 0-3; gemessen 171-172); roter Sandstein/Ziegel ist gelbstichig (H 4-15)
ROT_H_OBEN = 3
WEISS_MIN = 0.06       # Anteil heller, ungesaettigter Pixel im Ellipsenkasten (Querbalken ~ 9 % der Scheibe); ohne Balken kein Kandidat
D_PX_MESS = 100.0      # Messkameras: Randlage RAND_PX / Durchmesser <= 1 % (Ziel: 3 % Massstabsfehler sicher sehen); kleinere Scheiben finden nur die Lage
MIN_SERIEN = 2         # unabhaengige Aufnahmeserien fuer eine Unsicherheit (eine Serie = ein systematischer Fehler unbekannter Groesse)
SUCH_BREITE = 1600     # Suchbild (Pixel Breite); der Rand wird danach im vollen Ausschnitt neu angepasst


def kamera_lesen(p):
    d = json.load(open(p)); k = d.get("kamera") or {}
    if not all(x in k for x in ("rvec", "t", "f_px", "cx", "cy")): return None
    R, _ = cv2.Rodrigues(np.array(k["rvec"], float)); t = np.array(k["t"], float)
    return dict(foto=d.get("foto"), R=R, t=t, C=-R.T @ t, f=float(k["f_px"]), cx=float(k["cx"]), cy=float(k["cy"]), k1=float(k.get("k1") or 0.0),
                w=k.get("breite") or k.get("w"), h=k.get("hoehe") or k.get("h"))


def strahl(K, uv):
    """Bildpunkt(e) -> Einheitsrichtung(en) im Modellrahmen (SIMPLE_RADIAL entzerrt wie foto_mass.strahl_ebene)."""
    uv = np.atleast_2d(np.asarray(uv, float)); x = (uv[:, 0] - K["cx"]) / K["f"]; y = (uv[:, 1] - K["cy"]) / K["f"]; xu, yu = x.copy(), y.copy()
    for _ in range(10):
        r2 = xu * xu + yu * yu; xu, yu = x / (1 + K["k1"] * r2), y / (1 + K["k1"] * r2)
    d = np.stack([xu, yu, np.ones_like(xu)], 1) @ K["R"]          # (R^T d)^T = d^T R
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def projiziere(K, X):
    Xc = (np.atleast_2d(X) @ K["R"].T) + K["t"]; x, y = Xc[:, 0] / Xc[:, 2], Xc[:, 1] / Xc[:, 2]; r2 = x * x + y * y
    return np.stack([K["f"] * x * (1 + K["k1"] * r2) + K["cx"], K["f"] * y * (1 + K["k1"] * r2) + K["cy"]], 1), Xc[:, 2]


def rot_maske(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV); h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    return (((h <= ROT_H_OBEN) | (h >= ROT_H_UNTEN)) & (s >= ROT_S_MIN) & (v >= 80)).astype(np.uint8)


def ellipsen_suchen(bgr):
    """-> Liste dict(mitte, achsen, rand Nx2) im vollen Bild. Rote kompakte Scheibe mit hellem Querbalken (Loch in der Rotmaske)."""
    H, W = bgr.shape[:2]; s = min(1.0, SUCH_BREITE / float(W)); klein = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else bgr
    m = cv2.morphologyEx(rot_maske(klein), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); out = []
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    # 29.11. (rote Probe F): teilt der Balken das Rot schon im Suchbild ganz, sind es ZWEI Konturen - jede allein ist keine Ellipse und die Scheibe
    # ging verloren (0 Kandidaten). Darum zusaetzlich jedes Paar benachbarter Konturen gemeinsam (ueber die Huelle) pruefen.
    cs = [c for c in cs if len(c) >= 20]; gruppen = list(cs); gr_k = [math.sqrt(max(cv2.contourArea(c), 1.0)) for c in cs]; mi_k = [c[:, 0, :].mean(0) for c in cs]
    for i in range(len(cs)):
        for j in range(i + 1, len(cs)):
            if 0.5 <= gr_k[i] / gr_k[j] <= 2.0 and np.hypot(*(mi_k[i] - mi_k[j])) <= 1.3 * max(gr_k[i], gr_k[j]):
                gruppen.append(cv2.convexHull(np.vstack([cs[i], cs[j]])))
    for c in gruppen:
        if len(c) < 12: continue
        (ex, ey), (a, b), _w = cv2.fitEllipse(c)
        if min(a, b) / s < MIN_D_PX or min(a, b) / max(a, b) < 0.35: continue
        x0, y0, bw, bh = cv2.boundingRect(c); fl = float(m[y0:y0 + bh, x0:x0 + bw].sum()); voll = math.pi * a * b / 4.0
        huelle = cv2.contourArea(cv2.convexHull(c))
        if huelle < 0.9 * voll or huelle > 1.1 * voll: continue                 # keine Ellipse
        if not (0.55 <= fl / voll <= 0.97): continue                              # Querbalken fehlt (voll rot) oder zu loechrig
        kh = cv2.cvtColor(klein[y0:y0 + bh, x0:x0 + bw], cv2.COLOR_BGR2HSV)
        if float(((kh[..., 1] <= 70) & (kh[..., 2] >= 140)).mean()) < WEISS_MIN: continue   # kein heller Balken im Kasten
        # Verfeinern im vollen Ausschnitt
        r = int(max(a, b) / s * 0.75) + 6; X0, Y0 = int(ex / s) - r, int(ey / s) - r
        if X0 < 2 or Y0 < 2 or X0 + 2 * r > W - 2 or Y0 + 2 * r > H - 2: continue  # am Bildrand abgeschnitten
        aus = bgr[Y0:Y0 + 2 * r, X0:X0 + 2 * r]; mm = cv2.morphologyEx(rot_maske(aus), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        cc, _ = cv2.findContours(mm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not cc: continue
        # 29.11. (Widerlegungsversuch R2): der Querbalken teilt das Rot in ZWEI Haelften; 'groesste Kontur' ergab Halb-Ellipsen (Durchmesser 2-5 % zu klein).
        # Jetzt: alle roten Flaechen, deren Schwerpunkt in der Suchellipse liegt und die >= 5 % der groessten sind, gemeinsam umhuellen.
        gr = max(cv2.contourArea(q) for q in cc); rs = max(a, b) / s * 0.55; teile = []
        for q in cc:
            if cv2.contourArea(q) < 0.05 * gr: continue
            mq = q[:, 0, :].mean(0)
            if np.hypot(mq[0] - r, mq[1] - r) <= rs: teile.append(q)
        if not teile: continue
        c2 = np.vstack(teile)
        if len(c2) < 40: continue
        hull = cv2.convexHull(c2)[:, 0, :].astype(float)                         # Aussenrand (Balken/Aufkleber/Reflexe schneiden nur nach innen)
        if len(hull) < 12: continue
        el = cv2.fitEllipse(hull.astype(np.float32)); (fx, fy), (fa, fb), fw = el
        # Rand dicht abtasten: Ellipsenpunkte, Restfehler der Huelle gegen die Ellipse als Guete
        th = np.linspace(0, 2 * math.pi, 72, endpoint=False); cw, sw = math.cos(math.radians(fw)), math.sin(math.radians(fw))
        px = fx + fa / 2 * np.cos(th) * cw - fb / 2 * np.sin(th) * sw; py = fy + fa / 2 * np.cos(th) * sw + fb / 2 * np.sin(th) * cw
        d = np.min(np.hypot(hull[:, None, 0] - px[None], hull[:, None, 1] - py[None]), 1); rest = float(np.sqrt(np.mean(d ** 2)))
        if rest > 0.03 * max(fa, fb) + 1.0: continue
        if cv2.contourArea(hull.astype(np.float32)) < 0.93 * math.pi * fa * fb / 4.0: continue   # Huelle fuellt die Ellipse nicht (Teilscheibe, verdeckt)
        neu = dict(mitte=[fx + X0, fy + Y0], achsen=[fa, fb], winkel=fw, rand=np.stack([px + X0, py + Y0], 1), rest_px=rest)
        dopp = [k for k, o in enumerate(out) if np.hypot(o["mitte"][0] - neu["mitte"][0], o["mitte"][1] - neu["mitte"][1]) < 0.5 * max(max(o["achsen"]), max(fa, fb))]
        if not dopp: out.append(neu)                                              # dieselbe Scheibe aus Einzelkontur und Paar: die groessere bleibt
        elif max(fa, fb) > max(out[dopp[0]]["achsen"]): out[dopp[0]] = neu
    return out


def serie_von(foto):
    """Aufnahmeserie = erstes Datum JJJJMMTT (oder JJMMTT) im Dateinamen; ohne Datum der Namensstamm bis zur letzten Zahl. Fotos einer Serie gelten als abhaengig."""
    import re
    m = re.search(r"(20\d{6}|\d{6})(?=[_-])", foto)
    return m.group(1)[-6:] if m else re.sub(r"[_-]?\d+$", "", foto)


def naechster_punkt(C1, d1, C2, d2):
    A = np.stack([d1, -d2], 1); l, *_ = np.linalg.lstsq(A, C2 - C1, rcond=None)
    return 0.5 * (C1 + l[0] * d1 + C2 + l[1] * d2), l


def mitte_finden(B):
    """B = Beobachtungen (K, e). RANSAC ueber Paare -> (X, inlier-Indizes)."""
    best = (None, [])
    S = [strahl(b["K"], b["e"]["mitte"])[0] for b in B]
    for i in range(len(B)):
        for j in range(i + 1, len(B)):
            if abs(float(S[i] @ S[j])) > math.cos(math.radians(3.0)): continue     # fast parallele Strahlen: kein Schnitt
            X, l = naechster_punkt(B[i]["K"]["C"], S[i], B[j]["K"]["C"], S[j])
            if l[0] <= 0 or l[1] <= 0: continue
            inl = []
            for k, b in enumerate(B):
                uv, z = projiziere(b["K"], X)
                if z[0] > 0 and np.hypot(*(uv[0] - np.array(b["e"]["mitte"]))) <= 0.25 * max(b["e"]["achsen"]): inl.append(k)
            if len(inl) > len(best[1]): best = (X, inl)
    return best


def kreis_anpassen(B, X0):
    """Kreis im Raum an die Randstrahlen. Parameter: Mitte (3), Normale als 2 Winkel, Radius. Mehrere Startnormalen (waagrecht alle 30 Grad + Mittel der Blickrichtungen)."""
    from scipy.optimize import least_squares
    D = [(b["K"]["C"], strahl(b["K"], b["e"]["rand"])) for b in B]
    def nvek(a, e): return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    def rest(p, einzeln=False):
        M, n, r = p[:3], nvek(p[3], p[4]), p[5]; out = []
        for C, d in D:
            nen = d @ n; nen = np.where(np.abs(nen) < 1e-6, 1e-6, nen); lam = ((M - C) @ n) / nen
            P = C + lam[:, None] * d; rr = np.linalg.norm(P - M, axis=1); out.append(rr if einzeln else rr - r)
        return out if einzeln else np.concatenate(out)
    lam0 = float(np.median([np.linalg.norm(X0 - C) for C, _ in D])); f0 = float(np.median([b["K"]["f"] for b in B]))
    r0 = 0.25 * float(np.median([max(b["e"]["achsen"]) for b in B])) / f0 * lam0 * 2
    best = None
    for a in np.radians(np.arange(0, 360, 30)):
        for e in (0.0,):
            try: L = least_squares(rest, [*X0, a, e, r0], loss="soft_l1", f_scale=0.01 * max(r0, 1e-3))
            except Exception: continue
            if best is None or L.cost < best.cost: best = L
    p = best.x; je = [float(np.median(r)) for r in rest(p, einzeln=True)]
    return dict(mitte=p[:3].tolist(), normale=nvek(p[3], p[4]).tolist(), radius=float(abs(p[5])), radius_je_kamera=je,
                rms_m=float(np.sqrt(np.mean(rest(p) ** 2))))


def verhaeltnis_nah(pfad):
    """Platte/Rot am Nahfoto: groesste rote Ellipse, radiale Profile nach aussen: Ende Rot -> helle Lichtkante -> dunkler/anderer Hintergrund. -> (Verhaeltnis, n, Streuung)."""
    bgr = cv2.imread(pfad)
    if bgr is None: return None
    E = ellipsen_suchen(bgr)
    if not E: return None
    e = max(E, key=lambda q: max(q["achsen"])); fx, fy = e["mitte"]; rand = e["rand"]; hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(int); H, W = bgr.shape[:2]
    werte = []
    for (px, py) in rand:
        v = np.array([px - fx, py - fy]); L = np.linalg.norm(v); u = v / L; prof = []
        for t in np.arange(0.90, 1.30, 0.002):
            x, y = int(round(fx + u[0] * L * t)), int(round(fy + u[1] * L * t))
            if not (0 <= x < W and 0 <= y < H): break
            h, s, val = hsv[y, x]; prof.append((t, ((h <= ROT_H_OBEN) or (h >= ROT_H_UNTEN)) and s >= ROT_S_MIN, s <= 70 and val >= 120))
        if len(prof) < 50: continue
        rot_ende = max((t for t, r, _ in prof if r), default=None)
        if rot_ende is None: continue
        hell = [t for t, _, w in prof if w and t > rot_ende]
        if not hell: continue
        # zusammenhaengender heller Ring direkt nach dem Rot (Luecke <= 2 Schritte)
        ende = hell[0]
        if ende - rot_ende > 0.012: continue
        for t in hell[1:]:
            if t - ende <= 0.0061: ende = t
            else: break
        if ende - rot_ende < 0.004 or ende >= 1.29: continue
        werte.append(ende / rot_ende)
    if len(werte) < 12: return None
    w = np.array(werte); med = float(np.median(w)); mad = float(1.4826 * np.median(np.abs(w - med)))
    return dict(foto=os.path.basename(pfad), verhaeltnis=med, strahlen=len(w), streuung=mad, d_rot_px=float(max(e["achsen"])))


def urteil(d_rot_m, se_rel, verh, verh_quelle):
    """Normklasse, k und Urteil. verh = Platte/Rot (gemessen) oder None (dann ANNAHME Lichtkante je Klasse)."""
    kand = []
    for N in RONDEN_MM:
        v = verh if verh else N / (N - 2 * LICHTKANTE_MM[N]); platte = d_rot_m * v; kand.append((abs(math.log(N / 1000.0 / platte)), N, v, platte))
    _, N, v, platte = min(kand); k = N / 1000.0 / platte; zweit = sorted(kand)[1]
    return dict(norm_mm=N, platte_modell_m=round(platte, 4), verhaeltnis_platte_rot=round(v, 4), verhaeltnis_quelle=verh_quelle if verh else
                f"ANNAHME Lichtkante {LICHTKANTE_MM[N]:.0f} mm (kein Nahfoto)", k=round(k, 4), k_unsicherheit=round(k * se_rel, 4),
                klasse_eindeutig=bool(zweit[0] > 3 * abs(math.log(k)) + 0.05), zweite_klasse_mm=zweit[1],
                urteil="vereinbar" if abs(k - 1) <= K_SIGMA * k * se_rel else ("modell_zu_klein" if k > 1 else "modell_zu_gross"),
                lesart="k = Norm / gemessen; k > 1: Modellrahmen zu klein, k < 1: zu gross")


def messen(kameras, fotos_dir, nah=(), max_fotos=None, log=print):
    B = []; n = 0
    for K in kameras:
        p = next((q for q in (os.path.join(fotos_dir, K["foto"] + e) for e in (".jpg", ".JPG", ".jpeg", ".png", "")) if os.path.isfile(q)), None)
        if not p: continue
        # Vorfilter (29.11., Nutzer: "warum ueber tausende Fotos?"): erst das Bild in 1/4-Groesse laden (JPEG-DCT, ~10x schneller) und nur bei
        # genug roten Pixeln (kleinste zulaessige Scheibe) das volle Bild oeffnen - die meisten Fotos zeigen das Normteil gar nicht.
        kl = cv2.imread(p, cv2.IMREAD_REDUCED_COLOR_4)
        if kl is None: continue
        n += 1
        if int(rot_maske(kl).sum()) < 0.5 * math.pi * (MIN_D_PX / 8.0) ** 2: continue
        bgr = cv2.imread(p)
        if bgr is None: continue
        for e in ellipsen_suchen(bgr): B.append(dict(K=K, e=e, pfad=p))
        if max_fotos and n >= max_fotos: break
    log(f"{n} Fotos durchsucht, {len(B)} rote Ellipsen in {len({b['pfad'] for b in B})} Fotos")
    if len(B) < MIN_KAM: return dict(gueltig=False, grund=f"nur {len(B)} Kandidaten (< {MIN_KAM})", fotos=n), B
    X, inl = mitte_finden(B); fot = {B[i]["pfad"] for i in inl}
    if X is None or len(fot) < MIN_KAM: return dict(gueltig=False, grund=f"kein gemeinsamer 3D-Punkt in >= {MIN_KAM} Kameras (beste Gruppe {len(fot)})", fotos=n), B
    G0 = {}
    for i in inl:
        g = B[i]
        if g["pfad"] not in G0 or max(g["e"]["achsen"]) > max(G0[g["pfad"]]["e"]["achsen"]): G0[g["pfad"]] = g       # je Foto nur die groesste Ellipse
    alle = list(G0.values()); G = [g for g in alle if max(g["e"]["achsen"]) >= D_PX_MESS]
    if len(G) < MIN_KAM: return dict(gueltig=False, grund=f"nur {len(G)} Kameras mit Scheibe >= {D_PX_MESS:.0f} px (von {len(alle)} mit Treffer) - naeher fotografieren", fotos=n), B
    KR = kreis_anpassen(G, X)
    r = np.array(KR["radius_je_kamera"]); med = float(np.median(r)); mad = float(1.4826 * np.median(np.abs(r - med)))
    # 29.11. (Widerlegungsversuch R2): Fotos EINER Aufnahmeserie (gleicher Tag/gleiche Kamera, Minuten auseinander) sind nicht unabhaengig - gleiche Brennweite,
    # gleiche Lagefehler. Unsicherheit = Streuung der SERIEN-Mediane / sqrt(Serien); mit nur einer Serie gibt es keine ehrliche Unsicherheit -> kein Urteil.
    ser = {}
    for g, rr in zip(G, r): ser.setdefault(serie_von(g["K"]["foto"]), []).append(float(rr))
    sm = np.array([np.median(v) for v in ser.values()])
    if len(sm) < MIN_SERIEN:
        return dict(gueltig=False, grund=f"nur {len(sm)} unabhaengige Aufnahmeserie(n) ({', '.join(f'{k}: {len(v)}' for k, v in ser.items())}) - Unsicherheit nicht schaetzbar, Fotos von einem zweiten Tag/Geraet noetig",
                    fotos=n, d_rot_m=round(2 * med, 4), je_kamera=[dict(foto=g["K"]["foto"], d_m=round(2 * float(rr), 4), d_px=round(float(max(g["e"]["achsen"])), 1)) for g, rr in zip(G, r)]), G
    med = float(np.mean(sm)); se = float(np.std(sm, ddof=1) / math.sqrt(len(sm)))
    # Blickwinkel-Faecher um die Normale: ohne Faecher ist der Radius mit der Ebene verkoppelt
    nv = np.array(KR["normale"]); M = np.array(KR["mitte"]); bl = [(g["K"]["C"] - M) / np.linalg.norm(g["K"]["C"] - M) for g in G]
    win = [math.degrees(math.acos(min(1.0, abs(float(b @ nv))))) for b in bl]
    V = [verhaeltnis_nah(q) for q in nah]; V = [v for v in V if v]
    verh = float(np.median([v["verhaeltnis"] for v in V])) if V else None
    # Unsicherheit: Streuung der Kameras (zufaellig) UND Randlage (systematisch: der Farbrand sitzt bis RAND_PX Pixel neben der wahren Kante - Unschaerfe, Schwelle;
    # im synthetischen Test +0,5 % am Durchmesser). Die Randlage mittelt sich NICHT ueber Kameras weg, sie geht mit RAND_PX / Durchmesser in Pixeln ein.
    d_px_med = float(np.median([max(g["e"]["achsen"]) for g in G])); sys_rot = RAND_PX / d_px_med
    sys_nah = (RAND_PX / max(v["d_rot_px"] for v in V)) if V else 0.0
    stat_nah = (max((v["streuung"] / math.sqrt(v["strahlen"]) for v in V), default=0.0) / verh) if verh else 0.0
    # Streuung ZWISCHEN den Nahfotos (nicht / sqrt: wenige, gleiche Serie). Ab 3 Nahfotos robust (1,4826 x MAD) - passend zum Median als Wert:
    # 29.11. machte EIN verwackeltes Nahfoto (1,149 gegen 3 x 1,055-1,066) aus +-1 % ein +-4 % und damit jedes Urteil 'vereinbar'.
    vv = np.array([v["verhaeltnis"] for v in V]) if V else np.zeros(0)
    if len(V) >= 3: stat_nah = max(stat_nah, 1.4826 * float(np.median(np.abs(vv - np.median(vv)))) / verh)
    elif len(V) == 2: stat_nah = max(stat_nah, float(np.std(vv, ddof=1)) / verh)
    elif len(V) == 1: stat_nah = max(stat_nah, 0.01)                                                           # ANNAHME 1 %: ein einzelnes Nahfoto hat keine Gegenprobe
    se_rel = math.sqrt((se / med if med else 0.0) ** 2 + sys_rot ** 2 + sys_nah ** 2 + stat_nah ** 2)
    E = dict(gueltig=True, fotos=n, kameras=len(G), mitte=[round(float(v), 3) for v in KR["mitte"]], normale=[round(float(v), 3) for v in KR["normale"]],
             d_rot_m=round(2 * med, 4), d_rot_streuung_m=round(2 * mad, 4), d_rot_standardfehler_m=round(2 * se, 4), rms_rand_m=round(KR["rms_m"], 4),
             blickwinkel_zur_normalen_grad=[round(min(win), 1), round(max(win), 1)], d_px=[round(float(min(max(g["e"]["achsen"]) for g in G)), 0), round(float(max(max(g["e"]["achsen"]) for g in G)), 0)],
             je_kamera=[dict(foto=g["K"]["foto"], d_m=round(2 * float(rr), 4), d_px=round(float(max(g["e"]["achsen"])), 1)) for g, rr in zip(G, r)],
             unsicherheit_anteile=dict(kameras_zufall=round(se / med if med else 0.0, 5), randlage_rot=round(sys_rot, 5), randlage_nah=round(sys_nah, 5), nah_zufall=round(stat_nah, 5)),
             serien={k: dict(n=len(v), d_m=round(2 * float(np.median(v)), 4)) for k, v in ser.items()},
             nahfotos=V, quelle="tools/normteil_massstab.py: roter Kreis im Raum aus Randstrahlen eingeordneter Fotos; Norm VzKat Ronde 420/600/750 mm")
    E.update(urteil(2 * med, se_rel, verh, "gemessen am Nahfoto " + ", ".join(v["foto"] for v in V)))
    return E, G


def bild(G, E, pfad):
    kach = []; M = np.array(E["mitte"]); nv = np.array(E["normale"]); r = E["d_rot_m"] / 2
    a = np.cross(nv, [0, 0, 1.0]); a = a / (np.linalg.norm(a) or 1); b = np.cross(nv, a); th = np.linspace(0, 2 * math.pi, 90)
    P = M + r * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
    for g in sorted(G, key=lambda q: -max(q["e"]["achsen"]))[:12]:
        bgr = cv2.imread(g["pfad"]); fx, fy = g["e"]["mitte"]; R = int(max(g["e"]["achsen"]) * 0.9) + 10
        x0, y0 = max(0, int(fx) - R), max(0, int(fy) - R); aus = bgr[y0:y0 + 2 * R, x0:x0 + 2 * R].copy()
        cv2.polylines(aus, [np.round(g["e"]["rand"] - [x0, y0]).astype(np.int32)], True, (0, 255, 0), 1)
        uv, _ = projiziere(g["K"], P); cv2.polylines(aus, [np.round(uv - [x0, y0]).astype(np.int32)], True, (255, 255, 0), 1)
        aus = cv2.resize(aus, (260, 260)); cv2.putText(aus, g["K"]["foto"][-22:], (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1); kach.append(aus)
    if not kach: return
    while len(kach) % 4: kach.append(np.zeros_like(kach[0]))
    cv2.imwrite(pfad, np.vstack([np.hstack(kach[i:i + 4]) for i in range(0, len(kach), 4)]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("objekt"); ap.add_argument("--fotos", required=True); ap.add_argument("--nah", nargs="*", default=[])
    ap.add_argument("--aus"); ap.add_argument("--max-fotos", type=int); a = ap.parse_args(argv)
    od = os.path.dirname(os.path.abspath(a.objekt)); aus = a.aus or os.path.join(od, "audit", "normteil_massstab.json")
    KS = [k for k in (kamera_lesen(p) for p in sorted(glob.glob(os.path.join(od, "messprotokoll", "K-*.json")))) if k]
    E, G = messen(KS, a.fotos, a.nah, a.max_fotos)
    os.makedirs(os.path.dirname(aus), exist_ok=True); json.dump(E, open(aus, "w"), indent=1, ensure_ascii=False)
    if not E.get("gueltig"): print("NORMTEIL-MASSSTAB OHNE URTEIL: " + E["grund"]); return 3
    bild(G, E, os.path.splitext(aus)[0] + ".jpg")
    print(f"NORMTEIL-MASSSTAB: rote Scheibe {E['d_rot_m']:.4f} m (+- {E['d_rot_standardfehler_m']:.4f}, {E['kameras']} Kameras, Blick {E['blickwinkel_zur_normalen_grad']} Grad), "
          f"Platte/Rot {E['verhaeltnis_platte_rot']} ({E['verhaeltnis_quelle']}) -> Platte {E['platte_modell_m']:.4f} m gegen Norm {E['norm_mm']:.0f} mm: "
          f"k {E['k']:.4f} +- {E['k_unsicherheit']:.4f} -> {E['urteil']}" + ("" if E["klasse_eindeutig"] else " (GROESSENKLASSE NICHT EINDEUTIG)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
