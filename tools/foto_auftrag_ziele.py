#!/usr/bin/env python3
"""foto_auftrag_ziele.py - FOTOAUFTRAG JE ZIELRAUM aus dem Kamerabestand MIT SICHT (11.12.2026, Planschritt S04, Nutzer 11.12.: Objekt "rundum gut").
Verwandt: tools/foto_auftrag.py (Fassadenbild-Luecken, Format 'auftraege'), tools/foto_auftrag_skizze.py (Wandbelegung aus der Wolke, Sicht DOM1/LoD2),
tools/foto_auftrag_lage.py (Sonderstelle mit Lagedatei), tools/foto_auftrag_bauart.py (Profil/Untersicht aus Messeintraegen), tools/erfindung_tor.py (Kamerawahl mit Sicht).

LUECKE, die dieses Werkzeug schliesst: keines der vier Werkzeuge zaehlt fuer einen BELIEBIGEN Raum (Kasten im Modellrahmen: Koerper am Fuss, Kehle,
Traufe von unten, Innenraum einer Tor-Oeffnung, Wandband) die Kameras, die ihn FREI sehen (Strahl trifft das gebaute Modell erst am Raum), getrennt nach
zugelassen (SfM 'gut' oder 'kanten_gut' gleicher Pose, wie fotokanten_tor.kameras_waehlen) und uebrige Posen, mit Aufloesung (m/px), Faecher,
Hoehenwinkel und Standpunktzahl - und leitet aus der Luecke Standpunkte ab. foto_auftrag.py sieht nur Wandflaechen im Fassadenbild, die Skizze nur
Wolkendichte je Wand, bauart braucht Messeintraege; Koerper VOR der Wand, Innenraeume und Untersichten fielen durch.

EINGABE --ziele <json>: {"ziele": [{name, kaesten: [{xy: [[x,y]...], z: [z0,z1]}], normale: [nx,ny] (aussen, Modellrahmen) ODER normalen: [[..],[..]]
  (fuer die Sicht: Blick soll von dieser Seite kommen), standort_normalen [[..]..] (optional, nur Standortwahl, z. B. je Oeffnung eines Innenraums), art: wand|koerper|unten|innen|profil, prioritaet: A|B|C, prio_grund, soll_mpp, winkel_grad (Faecher um die Normale),
  seitlich_m (Versatz quer, statt winkel), abstand_m, bilder, warum, befund_extern [Text mit Quelle], verkehr, seite}]}. Alles Lage-Wissen steht in der
  Datei (Daten), nicht im Code.
LUECKE JE ZIEL (Gruende, alle gezaehlt): < MIN_STANDPUNKTE zugelassene Standpunkte mit freier Sicht; Faecher < MIN_FAECHER_GRAD; beste Aufloesung
  > soll_mpp; art 'unten': kein zugelassenes Foto mit Hoehenwinkel >= UNTEN_GRAD; art 'profil': keines <= PROFIL_GRAD; befund_extern (z. B. Messung
  ohne Trennschaerfe) zaehlt als Grund mit Quelle. Ohne Grund -> Prioritaet wird 'C' (nur Kontrolle), egal was die Datei sagt.
STANDPUNKTE: je Normale ein Faecher (winkel_grad) bzw. Querversatz (seitlich_m); Abstand = abstand_m oder 'Ziel passt mit Rand ins Hochformat',
  hoechstens soll_mpp * f_px (Aufloesung, OHNE Zoom: Hauptkamera 1x, die Zoomstufen des Handys sind digital - modelle/ANLEITUNG_FOTOS_NUBIA.md);
  'unten': Abstand aus UNTEN_GRAD; Sichtsuche: Ort ausserhalb jedes LoD2-Grundrisses, Ziel ueber Haeuser/Gelaende sichtbar (Sicht aus
  foto_auftrag_skizze: DOM1/DGM1/LoD2), sonst weiter zurueck (ABSTAND_STUFEN); Baeume nur Hinweis. GPS ueber objekt.json 'rahmen' (wie foto_auftrag.py).
ROUTE: Rundgang im Uhrzeigersinn um die Rahmenmitte ab dem ersten A-Standpunkt; Zeit = Weg * UMWEG / GEHEN_MS + je Standpunkt SETUP_S + bilder * BILD_S (ANNAHMEN).
AUSGABE --aus <json> (objekt, kamera_bestand, ziele, auftraege im Format von foto_auftrag.py + Zusatzfelder, route), --png (Draufsicht, Luftbild wenn
  lokal da), --md (Kurzliste). Nur CPU, rechnet nichts in der Kette.
AUFRUF: tools/py tools/foto_auftrag_ziele.py --objekt modelle/<obj>/objekt.json --stl <stl> --ziele <ziele.json> --aus <aus.json> --png <aus.png> --md <aus.md>
TEST: tools/test_foto_auftrag_ziele.py (synthetisch, ohne Geodaten)."""
import os, sys, json, math, glob, argparse
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)

MIN_STANDPUNKTE = 3        # Formfamilie aus >= 3 Fotos (KERNMETHODE); Standpunkte statt Fotos, sonst zaehlen Serienbilder mehrfach
STANDPUNKT_M = 1.5         # wie abweichungsfinder.ORT_STANDPUNKT_M: Kamerazentren naeher als 1,5 m = ein Standpunkt
MIN_FAECHER_GRAD = 30.0    # wie abdeckung_meldung (Blickwinkelfaecher < 30 Grad = duenn)
MAX_ZUR_NORMALE_GRAD = 75.0  # wie S04-Trichter 'frontal_bis_75_grad' (10.12.): streifender Blick zeigt Koerper/Wand nur als Linie, traegt keine Tiefe
UNTEN_GRAD = 55.0          # wie foto_auftrag_bauart.UNTEN_GRAD (Untersicht sichtbar)
PROFIL_GRAD = 20.0         # wie foto_auftrag_bauart.PROFIL_GRAD (Umriss gegen den Himmel)
SOLL_MPP = 0.0696 / 5      # wie foto_auftrag_bauart.SOLL_MPP: Druckmass 0,8 mm H0 mit >= 5 px
AUGE_M = 1.6
BILD_ANTEIL = 0.8          # ANNAHME: Ziel fuellt hoechstens 80 % der kurzen Bildseite (Rand fuer Zuordnung)
D_MIN_M = 2.5              # ANNAHME: naeher als 2,5 m kaum Umgebung im Bild (Registrierung ins Netz braucht Turmwand/Pflaster)
ABSTAND_STUFEN = (1.0, 1.5, 2.0, 3.0, 4.5)   # Sichtsuche: Vielfache des Grundabstands
UEBERLAPP = 0.6            # Nutzerauftrag 11.12.: >= 60 % Ueberlappung zwischen Nachbarbildern
MAX_SCHRITT_GRAD = 15.0    # wie foto_auftrag_skizze.MAX_SCHRITT_GRAD (Blickwinkelaenderung je Schritt, die Merkmalszuordnung noch traegt)
GEHEN_MS = 1.1             # ANNAHME: Gehtempo in der Altstadt mit Ampeln/Passanten
UMWEG = 1.4                # ANNAHME: Gehweg = Luftlinie x 1,4 (Strassen, Ampeln)
SETUP_S = 45.0             # ANNAHME: Standpunkt finden, Handy einrichten, GPS/Blick pruefen
BILD_S = 6.0               # ANNAHME: je Bild inkl. Seitenschritt


def _kreis_spanne(az):
    """Ueberdeckter Winkel (Grad) einer Menge Azimute = 360 - groesste Luecke."""
    if len(az) < 2: return 0.0
    a = np.sort(np.asarray(az, float) % 360); g = np.diff(np.r_[a, a[0] + 360]); return float(360 - g.max())


def _standpunkte_zaehlen(C, r=STANDPUNKT_M):
    gr = []
    for c in C:
        if not any(np.linalg.norm(c - g) < r for g in gr): gr.append(c)
    return len(gr)


def kameras_laden(objp, obj):
    """Alle Posen aus messprotokoll/K-*.json -> Liste dict(nr, k, R, C (Kamerarahmen), klasse, zugelassen). Zulassung wie fotokanten_tor.kameras_waehlen
    (SfM 'gut' oder kanten_gut mit gleicher Pose-Kennung aus audit/kamera_kanten_guete.json) - ohne dessen Schreibzugriff ins audit (nur lesen).
    Fotodatei wird NICHT geprueft (Planung, kein Messen)."""
    import cv2, kamera_kanten_guete as KKG
    od = os.path.dirname(os.path.abspath(objp)); kg = KKG.laden(od); out = []
    for kp in sorted(glob.glob(os.path.join(od, "messprotokoll", "K-*.json"))):
        try: k = json.load(open(kp)).get("kamera")
        except Exception: continue
        if not k or "rvec" not in k or "f_px" not in k or not k.get("bild"): continue          # ohne Bildgroesse keine Projektion (Planung; gezaehlt in kamera_bestand.posen)
        nr = os.path.basename(kp)[2:-5]; kl = (k.get("sfm_guete") or {}).get("klasse"); kb = kg.get(nr)
        zu = kl == "gut" or bool(kl in KKG.ZULASSBAR and kb and kb[0] == "kanten_gut" and kb[1] == KKG.pose_kennung(k))
        R, _ = cv2.Rodrigues(np.array(k["rvec"], float)); C = -R.T @ np.array(k["t"], float)
        out.append(dict(nr=nr, k=k, R=R, C=C, klasse=kl, zugelassen=zu))
    return out


def ziel_mitte(z):
    P = np.array([[x, y, zz] for kk in z["kaesten"] for (x, y) in kk["xy"] for zz in kk["z"]], float); return P.mean(0), P.min(0), P.max(0)


def normalen(z):
    N = z.get("normalen") or ([z["normale"]] if z.get("normale") else [])
    return [np.asarray(n, float) / (np.linalg.norm(n) + 1e-12) for n in N]


VOXEL_M = 0.25             # Belegungsgitter fuer den Sichttest (Turm-Waende >= 0,5 m dick; Schritt halbe Zelle, kein Durchschlupf)


class Belegung:
    """Sichttest ohne Python-Strahl-Dreieck-Schnitt (11.12.: trimesh RayMeshIntersector ohne embree brauchte fuer 430k Dreiecke x 1350 Kameras x 15 Raeume
    > 77 min): Oberflaeche dicht abgetastet -> belegte Voxel; Strahl Kamera -> Probe in Schritten VOXEL_M/2 bis FREI_TOL_M (+1 Zelle) vor der Probe."""
    def __init__(self, mesh, vox=VOXEL_M):
        import trimesh
        n = int(min(max(mesh.area / (vox * 0.4) ** 2, 1e4), 6e6)); P = np.vstack([trimesh.sample.sample_surface(mesh, n, seed=0)[0], mesh.vertices])
        self.v = vox; self.o = P.min(0) - 2 * vox; ij = np.floor((P - self.o) / vox).astype(np.int64); self.n = ij.max(0) + 3
        self.G = np.zeros(tuple(self.n), bool); self.G[ij[:, 0], ij[:, 1], ij[:, 2]] = True
    def frei_bis(self, C, Q, tol):
        """Anteil Proben Q (m,3), die von C frei erreicht werden (kein belegter Voxel bis tol vor der Probe)."""
        d = Q - C; L = np.linalg.norm(d, axis=1); d = d / L[:, None]; ok = np.ones(len(Q), bool); st = 0.5 * self.v; s = st
        smax = float((L - tol).max()) if len(L) else 0.0
        while s < smax:
            akt = s < L - tol
            if not akt.any(): break
            X = C + d[akt] * s; ij = np.floor((X - self.o) / self.v).astype(np.int64); inn = (ij >= 0).all(1) & (ij < self.n).all(1)
            hit = np.zeros(len(X), bool); hit[inn] = self.G[ij[inn, 0], ij[inn, 1], ij[inn, 2]]; idx = np.flatnonzero(akt)[hit]; ok[idx] = False; s += st
        return ok


def kameras_frei(kams, kaesten, rv, BEL):
    """Wie erfindung_tor.kameras_fuer_raum (gleiche Proben _proben, Vorwahl _sichtbar, FREI_MIN, FREI_TOL_M), Sicht ueber Belegung statt Strahl-Dreieck. -> (Liste nr, Zaehler)."""
    import erfindung_tor as ERFT
    P = ERFT._proben(kaesten) + rv; kand = []; Z = dict(im_bild=0, frei=0, verdeckt=0); tol = ERFT.FREI_TOL_M + BEL.v
    for c in kams:
        if ERFT._sichtbar(c, kaesten, rv) <= 0: continue
        k = c["k"]; R = np.asarray(c["R"], float); t = np.array(k["t"], float).ravel(); W, H = float(k["bild"][0]), float(k["bild"][1]); f = float(k["f_px"])
        X = P @ R.T + t; vor = X[:, 2] > 0.5
        u = f * X[:, 0] / np.maximum(X[:, 2], 1e-6) + float(k.get("cx", W / 2)); v = f * X[:, 1] / np.maximum(X[:, 2], 1e-6) + float(k.get("cy", H / 2))
        im = vor & (u >= 0) & (u < W) & (v >= 0) & (v < H)
        if im.mean() < ERFT.FREI_MIN: continue
        Z["im_bild"] += 1; C = -R.T @ t
        if BEL.frei_bis(C, P[im], tol).mean() >= ERFT.FREI_MIN: Z["frei"] += 1; kand.append(c["nr"])
        else: Z["verdeckt"] += 1
    return kand, Z


def _quelle(nr): return nr.split("__")[0] if "__" in nr else "zusatz"      # Bildquelle = Praefix vor '__' (Ordner), Zusatzfotos ohne Praefix


def pseudo_kamera(C, Z, f, W, H, nr):
    """Gedachte Kamera am Standpunkt C mit Blick auf Z (Kamerarahmen, z nach vorn) im Format der K-Dateien (fuer kameras_frei)."""
    C, Z = np.asarray(C, float), np.asarray(Z, float); z = Z - C; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0])
    x = x / np.linalg.norm(x) if np.linalg.norm(x) > 1e-6 else np.array([1.0, 0, 0]); y = np.cross(z, x); R = np.stack([x, y, z])
    return dict(nr=nr, k=dict(t=(-R @ C).tolist(), f_px=float(f), cx=W / 2, cy=H / 2, bild=[float(W), float(H)]), R=R, C=C, zugelassen=True)


def ziel_bestand(z, kams, BEL, rv, rahmen):
    """Kameras mit freier Sicht auf den Raum (kameras_frei) und Kennzahlen der ZUGELASSENEN darunter."""
    rv = np.asarray(rv, float); nrs, Z = kameras_frei(kams, z["kaesten"], rv, BEL); frei = set(nrs)
    P, lo, hi = ziel_mitte(z); N = normalen(z)
    def _zur_normale(c):
        h = np.asarray(c["C"], float).ravel()[:2] - rv[:2] - P[:2]; h = h / (np.linalg.norm(h) + 1e-9)
        return float(np.degrees(np.arccos(np.clip(max(h @ n for n in N), -1, 1)))) if N else 0.0
    streif = {c["nr"] for c in kams if c["nr"] in frei and _zur_normale(c) > MAX_ZUR_NORMALE_GRAD}
    zu = [c for c in kams if c["nr"] in frei and c["zugelassen"] and c["nr"] not in streif]
    s = dict(name=z["name"], posen=len(kams), im_bild=Z["im_bild"], frei_alle=len(frei), verdeckt_alle=Z["verdeckt"], frei_zugelassen=len(zu),
             frei_streifend=len(streif), frei_nicht_zugelassen=len([n for n in frei if n not in streif]) - len(zu))
    if not zu: return s | dict(standpunkte=0, faecher_grad=0.0, mpp_best=None, mpp_median=None, hoehenwinkel_max=None, hoehenwinkel_min=None, bestes_foto=None)
    C = np.array([np.asarray(c["C"], float).ravel() - rv for c in zu]); d = np.linalg.norm(C - P, axis=1); f = np.array([float(c["k"]["f_px"]) for c in zu])
    mpp = d / f; az = [rahmen.azimut(c[:2] - P[:2]) for c in C]; el = np.degrees(np.arctan2(P[2] - C[:, 2], np.linalg.norm(C[:, :2] - P[:2], axis=1)))   # Blick der Kamera, nach oben positiv (11.12.: erst Vorzeichen verkehrt -> Scheinluecke Untersicht)
    wn = None
    if N:
        h = (C[:, :2] - P[:2]) / (np.linalg.norm(C[:, :2] - P[:2], axis=1)[:, None] + 1e-9); wn = np.degrees(np.arccos(np.clip(np.max([h @ n for n in N], 0), -1, 1)))
    i = int(np.argmin(mpp))
    return s | dict(standpunkte=_standpunkte_zaehlen(C), faecher_grad=round(_kreis_spanne(az), 1), mpp_best=round(float(mpp.min()), 4), mpp_median=round(float(np.median(mpp)), 4),
                    abstand_median_m=round(float(np.median(d)), 1), hoehenwinkel_max=round(float(el.max()), 1), hoehenwinkel_min=round(float(el.min()), 1),
                    zur_normale_median_grad=None if wn is None else round(float(np.median(wn)), 1), bestes_foto=zu[i]["nr"],
                    quellen={q: int(sum(1 for c in zu if _quelle(c["nr"]) == q)) for q in sorted({_quelle(c["nr"]) for c in zu})})


def luecken_gruende(s, z):
    """Liste der Gruende, warum die vorhandenen Fotos den Raum nicht tragen (leer = belegt)."""
    g = []; soll = float(z.get("soll_mpp") or SOLL_MPP); art = z.get("art", "wand")
    if s["standpunkte"] < MIN_STANDPUNKTE: g.append(f"nur {s['standpunkte']} zugelassene Standpunkte mit freier Sicht (< {MIN_STANDPUNKTE}); frei sehen {s['frei_alle']} Posen, davon streifend (> {MAX_ZUR_NORMALE_GRAD:.0f} Grad zur Normale) {s['frei_streifend']}, zugelassen und nicht streifend {s['frei_zugelassen']}")
    if s["standpunkte"] and s["faecher_grad"] < MIN_FAECHER_GRAD: g.append(f"Blickfaecher {s['faecher_grad']:.0f} Grad < {MIN_FAECHER_GRAD:.0f}")
    if s.get("mpp_best") is not None and s["mpp_best"] > soll: g.append(f"beste Aufloesung {s['mpp_best'] * 1000:.0f} mm/px > Soll {soll * 1000:.0f} mm/px")
    if art == "unten" and (s.get("hoehenwinkel_max") is None or s["hoehenwinkel_max"] < UNTEN_GRAD): g.append(f"kein zugelassenes Foto steiler als {UNTEN_GRAD:.0f} Grad von unten (max {s.get('hoehenwinkel_max')})")
    if art == "profil" and (s.get("hoehenwinkel_min") is None or s["hoehenwinkel_min"] > PROFIL_GRAD): g.append(f"kein zugelassenes Foto flacher als {PROFIL_GRAD:.0f} Grad (Umriss gegen Himmel)")
    g += [f"extern: {t}" for t in (z.get("befund_extern") or [])]
    return g


def _abstand_grund(z, f_px, hfov, vfov, lo, hi):
    soll = float(z.get("soll_mpp") or SOLL_MPP); ext_h = float(np.linalg.norm(hi[:2] - lo[:2])); ext_v = float(hi[2] - lo[2])
    d_fit = max(ext_h / (2 * math.tan(math.radians(BILD_ANTEIL * hfov / 2))), ext_v / (2 * math.tan(math.radians(BILD_ANTEIL * vfov / 2))), D_MIN_M)
    d = float(z.get("abstand_m") or d_fit); return min(d, soll * f_px) if not z.get("abstand_m") else d, soll * f_px


def standpunkte(z, sicht, rahmen, f_px, hfov, vfov):
    """Vorgeschlagene Standpunkte (Modellrahmen) je Normale: Faecher/Querversatz, Sichtsuche. -> Liste dict."""
    P, lo, hi = ziel_mitte(z); art = z.get("art", "wand"); out = []
    d0, d_res = _abstand_grund(z, f_px, hfov, vfov, lo, hi)
    NS = [np.asarray(n, float) / (np.linalg.norm(n) + 1e-12) for n in z["standort_normalen"]] if z.get("standort_normalen") else normalen(z)
    t_ref = np.array([-NS[0][1], NS[0][0]]) if NS else None                  # Querachse EINMAL je Ziel: seitlich_m hat an beiden Oeffnungen dieselbe Richtung
    for n in NS:
        t = t_ref; halb = float(np.max(np.abs((np.array([[x, y] for kk in z["kaesten"] for (x, y) in kk["xy"]]) - P[:2]) @ n)))
        if art == "unten":
            d0u = max((lo[2] - AUGE_M) / math.tan(math.radians(UNTEN_GRAD)), D_MIN_M); L = float(np.max(np.abs((np.array([[x, y] for kk in z["kaesten"] for (x, y) in kk["xy"]]) - P[:2]) @ t)))
            ziele = [(0.0, off, d0u) for off in (z.get("seitlich_m") or [-L / 2, 0.0, L / 2])]
        elif z.get("seitlich_m") is not None: ziele = [(0.0, off, d0) for off in z["seitlich_m"]]
        else: ziele = [(w, 0.0, d0) for w in (z.get("winkel_grad") or [-30, 0, 30])]
        for w, off, d in ziele:
            r = np.array([math.cos(math.radians(w)) * n[0] - math.sin(math.radians(w)) * n[1], math.sin(math.radians(w)) * n[0] + math.cos(math.radians(w)) * n[1]])
            basis = P[:2] + t * off + n * halb; ziel_xy = P[:2] + t * off if art == "unten" else P[:2]      # innen: vom Rand der Oeffnung schraeg auf die Raummitte
            wahl = None; notiz = []
            for k in ((1.0,) if art == "unten" else ABSTAND_STUFEN):
                p = basis + r * d * k
                if sicht is not None and not sicht.ort_frei(p, 0.5): notiz.append(f"{d * k:.0f} m im Haus"); continue
                if sicht is not None:
                    zh, zb, _ = sicht.z_min(p, basis)
                    if zh > lo[2] + 0.5 * (hi[2] - lo[2]): notiz.append(f"{d * k:.0f} m: Haus/Gelaende verdeckt bis z {zh:.0f}"); continue
                    wahl = (p, d * k, zb > lo[2] + 0.5 * (hi[2] - lo[2])); break
                wahl = (p, d * k, False); break
            if wahl is None: out.append(dict(ziel=z["name"], normale=n.tolist(), winkel=w, seitlich=off, frei=False, notiz="; ".join(notiz)[:200])); continue
            p, dd, baum = wahl; auge = (sicht.boden(p) if sicht is not None else 0.0) + AUGE_M; zm = 0.5 * (lo[2] + hi[2]) if art != "unten" else lo[2]
            hor = float(np.linalg.norm(np.r_[ziel_xy] - p)); el = math.degrees(math.atan2(zm - auge, max(hor, 0.3)))
            breite = 2 * dd * math.tan(math.radians(hfov / 2)); schritt = min((1 - UEBERLAPP) * breite, dd * math.tan(math.radians(MAX_SCHRITT_GRAD)))
            out.append(dict(ziel=z["name"], normale=n.tolist(), winkel=w, seitlich=off, frei=True, xy=[round(float(p[0]), 2), round(float(p[1]), 2)], ziel_xyz=[round(float(ziel_xy[0]), 2), round(float(ziel_xy[1]), 2), round(float(zm), 2)],
                            abstand_m=round(dd, 1), hoehenwinkel_grad=round(el), mpp=round(dd / f_px, 4), schritt_m=round(schritt, 1), baum=baum, notiz="; ".join(notiz)[:200],
                            res_grenze_m=round(d_res, 1)))
    return out


def route(sp, mitte, start_name=None):
    """Rundgang: ZIELE nach Azimut ihrer Standpunkt-Mitte um die Rahmenmitte (Uhrzeigersinn im Rahmen), Beginn bei start_name; die Standpunkte eines
    Ziels bleiben zusammen (11.12.: rein nach Standpunkt-Azimut sortiert sprang die Route zwischen Nah- und 24-m-Standpunkten hin und her). -> (reihenfolge, weg_m)."""
    if not sp: return [], 0.0
    az = lambda xy: math.degrees(math.atan2(xy[1] - mitte[1], xy[0] - mitte[0])) % 360
    namen = list(dict.fromkeys(s["ziel"] for s in sp)); zm = {n: az(np.mean([s["xy"] for s in sp if s["ziel"] == n], 0)) for n in namen}
    ref = zm.get(start_name, zm[namen[0]]); folge = sorted(namen, key=lambda n: (ref - zm[n]) % 360); o = []
    for n in folge: o += sorted([i for i, s in enumerate(sp) if s["ziel"] == n], key=lambda i: (zm[n] - az(sp[i]["xy"]) + 180) % 360)
    weg = sum(float(np.linalg.norm(np.asarray(sp[o[j + 1]]["xy"]) - np.asarray(sp[o[j]]["xy"]))) for j in range(len(o) - 1))
    return o, weg


def zeit_s(sp_liste, weg_m):
    return weg_m * UMWEG / GEHEN_MS + sum(SETUP_S + s["bilder"] * BILD_S for s in sp_liste)


def erzeugen(obj, kams, ziele, BEL, rv, sicht=None, f_px=None, hfov=None, vfov=None, start=None):
    """Kern ohne Dateizugriff (Test): -> dict(ziele=[...], auftraege=[...], route)."""
    import foto_auftrag_skizze as F
    from foto_auftrag import himmelsrichtung
    rahmen = F.Rahmen(obj)
    if f_px is None:
        hd = [c for c in kams if float(c["k"].get("bild", [0])[0]) >= 3000] or kams
        fr = float(np.median([float(c["k"]["f_px"]) / float(c["k"]["bild"][0]) for c in hd])); W, H = np.median([c["k"]["bild"] for c in hd], 0)
        f_px = fr * W; hfov = 2 * math.degrees(math.atan(W / 2 / f_px)); vfov = 2 * math.degrees(math.atan(H / 2 / f_px))
    else: W, H = 2 * f_px * math.tan(math.radians(hfov / 2)), 2 * f_px * math.tan(math.radians(vfov / 2))
    stat, sp_alle = [], []
    for z in ziele:
        s = ziel_bestand(z, kams, BEL, rv, rahmen); g = luecken_gruende(s, z); prio = z.get("prioritaet", "B") if g else "C"
        s.update(gruende=g, prioritaet=prio, prio_grund=z.get("prio_grund") if g else "keine Luecke gemessen - nur Kontrolle", art=z.get("art", "wand")); stat.append(s)
        for p in standpunkte(z, sicht, rahmen, f_px, hfov, vfov):
            p.update(prioritaet=prio, bilder=int(z.get("bilder") or 5))
            if p["frei"]:                                                   # 11.12.: Vorschlag auch gegen das EIGENE Modell pruefen (Dachueberstand verdeckt die Untersicht)
                C = np.array([*p["xy"], p["ziel_xyz"][2] - math.tan(math.radians(p["hoehenwinkel_grad"])) * math.hypot(p["xy"][0] - p["ziel_xyz"][0], p["xy"][1] - p["ziel_xyz"][1])])
                ok_, _ = kameras_frei([pseudo_kamera(C + np.asarray(rv, float), np.asarray(p["ziel_xyz"], float) + np.asarray(rv, float), f_px, W, H, "neu")], z["kaesten"], np.asarray(rv, float), BEL)
                p["modell_frei"] = bool(ok_)
                if not ok_: p.update(frei=False, notiz=(p["notiz"] + "; " if p["notiz"] else "") + f"{p['abstand_m']:.0f} m: eigenes Modell verdeckt den Raum (Ueberstand/Laibung) - Blick von dort zeigt ihn nicht")
            sp_alle.append(p)
    rw = obj.get("rahmen_wand") or {}; mitte = np.array([0.5 * (rw.get("u0", 0) + rw.get("u1", 0)), 0.5 * (rw.get("v0", 0) + rw.get("v1", 0))])
    ok = [p for p in sp_alle if p["frei"] and p["prioritaet"] != "C"]; kontrolle = [p for p in sp_alle if p["frei"] and p["prioritaet"] == "C"]
    start = start or next((s["name"] for s in stat if s["prioritaet"] == "A"), None); o, weg = route(ok, mitte, start); ok = [ok[i] for i in o]
    A = [p for p in ok if p["prioritaet"] == "A"]; oA, wegA = route(A, mitte, start)
    auftr = []
    for nr, p in enumerate(ok + kontrolle, 1):
        z = next(zz for zz in ziele if zz["name"] == p["ziel"]); s = next(ss for ss in stat if ss["name"] == p["ziel"]); la, lo_ = rahmen.geo(np.asarray(p["xy"]))
        pg = round(rahmen.azimut(np.asarray(p["ziel_xyz"][:2]) - np.asarray(p["xy"]))); zg = rahmen.geo(np.asarray(p["ziel_xyz"][:2]))
        rat = (f"Hauptkamera 1x (kein Zoom). {p['bilder']} Fotos im Seitgang: nach jedem Foto {p['schritt_m']:.1f} m seitlich gehen (parallel zum Ziel), Ziel in der Bildmitte halten; "
               f"Handy ~{abs(p['hoehenwinkel_grad'])} Grad {'nach oben' if p['hoehenwinkel_grad'] >= 0 else 'nach unten'}, {p['abstand_m']:.0f} m Abstand." + (" Baum/Mast laut DOM1 moeglich in der Sichtlinie: zwischen den Aesten zielen." if p["baum"] else ""))
        auftr.append(dict(nr=nr, seite=z.get("seite") or himmelsrichtung(rahmen.azimut(normalen(z)[0]) if normalen(z) else 0), titel=f"{z['name']} ({p['prioritaet']})", warum=z.get("warum", ""),
                          wand=None, u=None, z=[round(float(ziel_mitte(z)[1][2]), 1), round(float(ziel_mitte(z)[2][2]), 1)], soll_mpp=float(z.get("soll_mpp") or SOLL_MPP),
                          fotos_bisher=s["frei_zugelassen"], auto=False, ist_mpp=s.get("mpp_best"), bestes_foto=s.get("bestes_foto"), standort=[*p["xy"], AUGE_M],
                          abstand_m=p["abstand_m"], zoom=None, rat=rat, peilung=pg, richtung=himmelsrichtung(pg), ziel_geo=[round(zg[0], 6), round(zg[1], 6)],
                          lat=round(la, 6), lon=round(lo_, 6), ziel_xy=p["ziel_xyz"][:2],
                          prioritaet=p["prioritaet"], ziel=p["ziel"], art=z.get("art", "wand"), hoehenwinkel_grad=p["hoehenwinkel_grad"], bilder=p["bilder"], schritt_m=p["schritt_m"],
                          ueberlappung=UEBERLAPP, mpp_neu=p["mpp"], verkehr=z.get("verkehr"), baum=p["baum"], gruende=s["gruende"]))
    nicht = [dict(ziel=p["ziel"], winkel=p["winkel"], seitlich=p["seitlich"], notiz=p["notiz"]) for p in sp_alle if not p["frei"]]
    return dict(kamera=dict(f_px=round(f_px, 1), hfov_grad=round(hfov, 1), vfov_grad=round(vfov, 1)), ziele=stat, auftraege=auftr, nicht_moeglich=nicht,
                route=dict(start=start, weg_m=round(weg), weg_A_m=round(wegA), zeit_min=round(zeit_s(ok, weg) / 60), zeit_A_min=round(zeit_s(A, wegA) / 60),
                           zeit_kontrolle_min=round(zeit_s(kontrolle, 0) / 60), annahme=f"Gehweg = Luftlinie x {UMWEG}, {GEHEN_MS} m/s, je Standpunkt {SETUP_S:.0f} s + {BILD_S:.0f} s je Bild"),
                konstanten=dict(MIN_STANDPUNKTE=MIN_STANDPUNKTE, STANDPUNKT_M=STANDPUNKT_M, MIN_FAECHER_GRAD=MIN_FAECHER_GRAD, MAX_ZUR_NORMALE_GRAD=MAX_ZUR_NORMALE_GRAD, UNTEN_GRAD=UNTEN_GRAD, PROFIL_GRAD=PROFIL_GRAD,
                                SOLL_MPP=SOLL_MPP, UEBERLAPP=UEBERLAPP, MAX_SCHRITT_GRAD=MAX_SCHRITT_GRAD))


def grundriss(mesh, z=1.5):
    """Umriss des Modells auf Hoehe z (Draufsicht) -> Liste von (n,2)-Ringen im Modellrahmen."""
    try:
        sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        return [np.asarray(d)[:, :2] for d in sec.discrete] if sec is not None else []
    except Exception: return []


def zeichnen(e, obj, ringe, geb, dop, kams, rv, png, nah_m=28.0):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    import foto_auftrag_skizze as F
    rahmen = F.Rahmen(obj); FB = dict(A="#c8321e", B="#e08a00", C="#2b6cb0")
    A = e["auftraege"]; P = rahmen.lokal(np.array([a["standort"][:2] for a in A]).reshape(-1, 2)) if A else np.zeros((0, 2))
    Zl = rahmen.lokal(np.array([a["ziel_xy"] for a in A]).reshape(-1, 2)) if A else np.zeros((0, 2))
    fig, axs = plt.subplots(1, 2, figsize=(17, 8.2), dpi=90, constrained_layout=True)
    rw = obj.get("rahmen_wand") or {}; m = rahmen.lokal(np.array([0.5 * (rw.get("u0", 0) + rw.get("u1", 0)), 0.5 * (rw.get("v0", 0) + rw.get("v1", 0))]))
    for ax, weit in ((axs[0], True), (axs[1], False)):
        if weit and len(P): w = max(float(np.abs(P - m).max()) + 12, 40.0)
        else: w = nah_m
        lo, hi = m - w, m + w; F._luftbild(ax, dop, rahmen, lo, hi)
        for g in geb:
            for r in g["ringe"]: rr = rahmen.lokal(r); ax.fill(rr[:, 0], rr[:, 1], color="#777", alpha=0.25, lw=0)
        for r in ringe: rr = rahmen.lokal(r); ax.plot(rr[:, 0], rr[:, 1], "-", color="#111", lw=1.6)
        C = np.array([np.asarray(c["C"]).ravel()[:2] - np.asarray(rv)[:2] for c in kams if c["zugelassen"] and np.asarray(c["C"]).ravel()[2] < 15])
        if len(C): Cl = rahmen.lokal(C); ax.plot(Cl[:, 0], Cl[:, 1], ".", ms=2.5, color="#2b6cb0", alpha=0.45, zorder=2, label="vorhandene gute Kameras")
        for a, p, z in zip(A, P, Zl):
            col = FB.get(a["prioritaet"], "#555"); d = z - p; L = float(np.linalg.norm(d)) or 1.0; L2 = min(L, 6.0 if not weit else 10.0)
            c_ = a["prioritaet"] == "C"
            if not (c_ and weit): ax.annotate("", p + d / L * L2, p, arrowprops=dict(arrowstyle="-|>", color=col, lw=1.2 if c_ else 2.2), zorder=5, annotation_clip=True)
            ax.plot(*p, "o", ms=(7 if c_ else 13) if not weit else (5 if c_ else 9), color="white" if c_ else col, mec=col, mew=1.5, zorder=6 if c_ else 8)
            if not c_ or not weit: ax.text(p[0], p[1], str(a["nr"]), fontsize=(6 if c_ else 9) if not weit else 7, color=col if c_ else "white", ha="center", va="center", weight="bold", zorder=9 if not c_ else 7, clip_on=True)
        ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1]); ax.set_aspect("equal", adjustable="box"); ax.set_xlabel("Ost (m)"); ax.set_ylabel("Nord (m)"); ax.grid(alpha=0.2)
    axs[0].set_title("Uebersicht (Norden oben). Gefuellt = A/B mit Nummer, hohl = C (Kontrolle)", loc="left", fontsize=11)
    axs[1].set_title(f"Nahbereich +-{nah_m:.0f} m: rot A = Pflicht, orange B = Detail, blau C = Kontrolle; Pfeil = Blick", loc="left", fontsize=11)
    axs[0].legend(loc="lower left", fontsize=8); fig.savefig(png, dpi=90); plt.close(fig)
    if os.path.getsize(png) > 1_000_000:
        from PIL import Image
        im = Image.open(png).convert("RGB"); im = im.convert("P", palette=Image.ADAPTIVE, colors=128); im.save(png, optimize=True)
    return png


def markdown(e, obj):
    Z = [f"# Fotoauftrag je Zielraum ({obj.get('name', '')})", "", f"Kamera (Median der Handyfotos): f {e['kamera']['f_px']:.0f} px, Bildwinkel {e['kamera']['hfov_grad']:.0f} x {e['kamera']['vfov_grad']:.0f} Grad.",
         f"Route: {e['route']['weg_m']} m, ~{e['route']['zeit_min']} min (nur A: ~{e['route']['zeit_A_min']} min); ANNAHME {e['route']['annahme']}.", "", "## Bestand je Ziel"]
    for s in e["ziele"]:
        Z.append(f"- **{s['name']}** [{s['prioritaet']}]: frei sehen {s['frei_alle']} Posen, zugelassen {s['frei_zugelassen']} an {s['standpunkte']} Standpunkten, Faecher {s['faecher_grad']:.0f} Grad, "
                 f"beste {('%.1f mm/px' % (s['mpp_best'] * 1000)) if s.get('mpp_best') else '-'}, Hoehenwinkel {s.get('hoehenwinkel_min')}..{s.get('hoehenwinkel_max')} Grad"
                 + ("; Luecke: " + " | ".join(s["gruende"]) if s["gruende"] else "; keine Luecke gemessen"))
    Z += ["", "## Standpunkte (Reihenfolge = Route)"]
    for a in e["auftraege"]:
        Z.append(f"- {a['nr']} [{a['prioritaet']}] {a['ziel']}: GPS {a['lat']}, {a['lon']}, Blick {a['peilung']} Grad ({a['richtung']}), {a['abstand_m']:.0f} m, Handy {a['hoehenwinkel_grad']} Grad, "
                 f"{a['bilder']} Fotos, Schritt {a['schritt_m']} m" + (f"; VERKEHR: {a['verkehr']}" if a.get("verkehr") else ""))
    if e["nicht_moeglich"]: Z += ["", "## Kein freier Standpunkt gefunden"] + [f"- {n['ziel']} (Winkel {n['winkel']}, quer {n['seitlich']}): {n['notiz']}" for n in e["nicht_moeglich"]]
    return "\n".join(Z) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--objekt", required=True); ap.add_argument("--stl", required=True)
    ap.add_argument("--ziele", required=True); ap.add_argument("--aus", required=True); ap.add_argument("--png"); ap.add_argument("--md"); ap.add_argument("--ohne_geo", action="store_true")
    a = ap.parse_args(argv)
    import trimesh, fotokanten_tor as FK, foto_auftrag_skizze as F
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); Zd = json.load(open(a.ziele)); ziele = Zd["ziele"]
    m = FK.stl_laden(a.stl, obj.get("stl_massstab", 87) / 1000.0)
    if obj.get("zentrierung", "huelle") == "huelle": raise SystemExit("nur zentrierung 'achse' (STL-mm * Massstab = Rahmen): Zielkaesten sind im Rahmen angegeben")
    kams = kameras_laden(objp, obj)
    if not kams: raise SystemExit("keine Posen in messprotokoll/K-*.json")
    rv = np.asarray(kams[0]["k"].get("rahmen_verschiebung") or [0, 0, 0], float); kams = [c for c in kams if np.allclose(np.asarray(c["k"].get("rahmen_verschiebung") or [0, 0, 0], float), rv)]
    mB = m.copy(); mB.apply_translation(rv); BEL = Belegung(mB); print(f"Belegung {BEL.G.sum()} Voxel a {BEL.v} m", flush=True); rahmen = F.Rahmen(obj); geb, dop, sicht = [], None, None
    if not a.ohne_geo:
        geb, _ = F.gebaeude(obj, rahmen, 200.0); dom = F.raster("dom1", rahmen, 200.0); dgm = F.raster("dgm1", rahmen, 200.0); dop = F.raster("dop20rgb", rahmen, 200.0)
        sicht = F.Sicht(geb, rahmen, dom, dgm, radius=200.0)
    e = erzeugen(obj, kams, ziele, BEL, rv, sicht=sicht, start=Zd.get("start"))
    e = dict(objekt=obj.get("name"), werkzeug="tools/foto_auftrag_ziele.py", stl=os.path.abspath(a.stl), ziele_datei=os.path.abspath(a.ziele), sicht=(sicht.quelle if sicht else "ohne Geodaten"),
             kamera_bestand=dict(posen=len(kams), zugelassen=sum(c["zugelassen"] for c in kams)), **e)
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)) or ".", exist_ok=True); json.dump(e, open(a.aus, "w"), indent=1, ensure_ascii=False, default=float)
    if a.md: open(a.md, "w").write(markdown(e, obj))
    if a.png: zeichnen(e, obj, grundriss(m), geb, dop, kams, rv, a.png)
    for s in e["ziele"]: print(f"  [{s['prioritaet']}] {s['name'][:40]:40s} frei {s['frei_alle']:4d} zugel. {s['frei_zugelassen']:4d} Standp. {s['standpunkte']:3d} Faecher {s['faecher_grad']:5.0f} | {' | '.join(s['gruende'])[:150]}")
    print(f"-> {a.aus}: {len(e['auftraege'])} Standpunkte, Route {e['route']['weg_m']} m ~{e['route']['zeit_min']} min (A ~{e['route']['zeit_A_min']} min), nicht moeglich {len(e['nicht_moeglich'])}")
    return 0


if __name__ == "__main__": sys.exit(main())
