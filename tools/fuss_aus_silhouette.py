#!/usr/bin/env python3
"""fuss_aus_silhouette.py - AUSLADENDER FUSS / ANLAUF / SOCKEL eines Rundkoerpers (Treppenturm, Rundturm, Saeule) aus den FOTO-SILHOUETTEN (17.12.2026, P-W).

Anlass (Sichtpruefung 3D-Seite Stand k224400, Treppenturm-Fuss; Finder-Luecke M1 Doku/projekt/kanten-messen/finder_fuss_koerper_1210.md):
 KLASSE "Fuss unter dem Messfenster": rund_aus_umriss misst das Drehprofil r(z) erst ab kasten[2] des Wolkenrest-Haufens (Wolke am Boden abgeschnitten, Schwabentor
 rund0: z 1,0 -> erste Profilhoehe 1,25 m) und bauteile.schaft_aus_profil zieht den ERSTEN Profilradius bis z 0 hinunter. Ein Fuss/Anlauf unter dieser Hoehe wird
 also nie gemessen und nie gebaut; der Abweichungsfinder sieht ihn nicht, weil (a) fehlt_umriss nur gegen Himmel misst (Fuss steht vor Strasse/Wand), (b) der
 Kanten-Tiefen-Sweep Silhouetten runder Koerper nicht verortet (Umriss wandert mit der Blickrichtung, S04/S04b), (c) es keine Modellkante gibt, an der fehlt_kante
 ansetzen koennte. Weitere Schwellen im Sweep helfen nicht (S04c/S04f Sackgassen).
NEUER HEBEL: bei einem DREHKOERPER ist der Silhouetten-Radius blickunabhaengig. Je Foto, Seite (links/rechts) und Hoehe z liegt der Umriss eines Kreises (Achse A,
 Radius r) dort, wo der Sehstrahl den Kreis beruehrt (Tangentenpunkt). Fuer jeden Kandidatenradius r wird der Bildkontrast QUER zur Wanderrichtung des Umrisses gelesen
 (Fotokante); je Beobachtung Kurve g(r), auf ihr Maximum normiert (jedes Foto zaehlt gleich). Je Hoehe Abstimmung ueber alle Fotos: Gipfel r*(z) nur, wenn
 >= MIN_FOTOS Fotos mit eigenem Bestwert dort einig sind, ihre Tangentenpunkte >= MIN_SEKTOREN Richtungssektoren abdecken (rund, nicht einseitig) und der Gipfel
 TRENN_MIN ueber dem Median der Abstimmung liegt (Gipfel ueber Zufall, Lehre S04b). Hintergrundkanten wandern zwischen den Fotos und stimmen nicht ein.
 Fuss = zusammenhaengende Hoehen ab dem Boden mit r*(z) - r_ref >= AUSLADUNG_MIN (Druckmindestmass), r_ref aus demselben Verfahren im Bezugsband darueber.
 KERNMETHODE: Gestalt (Radius, Hoehe) nur aus den Fotokanten; Achse/Boden = Lage (koerper_auto 'kreis' aus rund_aus_umriss, Boden aus dem Modell), nie Gestalt.
Grenzen (laut): Fotos nicht einig / zu wenig -> 'nicht_messbar' + Fotoauftrag (nichts gebaut); Tangenten nur aus einem Sektor -> 'einseitig' (Fleck, nicht als
 Drehkoerper gebaut); eckige Pfeiler gehoeren NICHT hierher (kein Drehkoerper).
Ausgabe: je Rundhaufen Block 'fuss' in koerper_auto.json (--aus: eigene Datei), Zeilen 'FUSS_FEHLT ...' (Modell hat den Fuss nicht) fuer lauf-auswerten/Befunde;
 mit --uebernehmen setzt profil_einbauen die Fusshoehen VOR das Profil (bauteile.schaft_aus_profil baut sie, kein neuer Generatorcode).
Aufruf: fuss_aus_silhouette.py <objekt.json> [--koerper K] [--stl STL] [--aus JSON] [--uebernehmen] [--bild JPG] [--max-fotos 80]
rc 0 = Fuss gemessen (gebaut oder Modell hat ihn), 3 = kein Rundkandidat, 4 = nicht messbar/einseitig (Fotoauftrag), 5 = FUSS_FEHLT gemeldet ohne --uebernehmen.
Test tools/test_fuss_aus_silhouette.py (synthetischer Zylinder mit Fuss, Nullkontrolle, Modell = Wahrheit, Streifenhintergrund, zu wenig Fotos).
"""
import sys, os, json, argparse, math
import numpy as np

H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

# ---- Schwellen (Herkunft im tools/schwellen_register.json) ----------------------------------------------------------------------------------------------
AUSLADUNG_MIN = 0.8 * 87 / 1000.0   # A: Druckmindestmass 0,8 mm in H0 = 0,07 m real (CLAUDE.md, druckerunabhaengig); kleinere Ausladung ist im Druck nicht da
MIN_FOTOS = 3           # A: Formfamilie/Mass aus >= 3 Fotos (CLAUDE.md)
MIN_SEKTOREN = 3        # B: Tangentenpunkte der einigen Fotos in >= 3 Sektoren zu 45 Grad: EINE Blickrichtung liefert schon 2 (linke + rechte Flanke) - ein einseitiger
                        #    Klotz an den Flanken waere sonst ein Ring; erst eine zweite Blickrichtung belegt den Drehkoerper (Test F6)
SEKTOR_GRAD = 45.0      # B: wie drehkoerper_aus_fotos.SEKTOR_GRAD
TRENN_MIN = 1.5         # B: Gipfel der Abstimmung >= 1,5 x ihr Median ueber r (Gipfel ueber Zufall; S04b: Zufallsgipfel ~0,3 bei Gipfel 0,42 = 1,4 -> nicht messbar)
EINIG_TOL_M = 0.03      # B: eigener Bestwert hoechstens 3 cm (bzw. 2 px) neben dem Gipfel = einig (Umriss-Toleranz rund_aus_umriss: Feinstufe 1 cm, Kante ~2 px)
EINIG_TOL_PX = 2.0
DZ = 0.1                # B: Hoehenraster 10 cm (Fuss/Sockel ab Druckmass 7 cm hoch; 0,5-m-Raster des Umrissprofils sah ihn nicht)
DR = 0.01               # B: Radiusraster 1 cm (Feinstufe rund_aus_umriss)
FUSS_H = 2.0            # B: Suchhoehe ueber dem Boden (Sockel/Anlauf am Schwabentor-Fuss < 1,5 m; darueber misst rund_aus_umriss)
REF_H = (2.0, 3.0)      # B: Bezugsband fuer den Schaftradius (ueber der Suchhoehe, gleiches Verfahren -> gleiche Abbildungsfehler)
R_SUCHE = (0.85, 1.6)   # B: Kandidatenradius als Vielfaches des Schaftradius (Fuss bis +60 %; eingezogen bis -15 %)
MIN_R_PX = 12           # A: wie rund_aus_umriss.MIN_R_PX (Radius im Foto >= 12 px, sonst nicht aufloesbar)
MAX_R_PX = 150          # B: wie rund_aus_umriss.MAX_R_PX (feiner zeigt nur Steinkoernung) - Bild wird darauf verkleinert
KONTRAST_MIN = 4.0      # B: Kurve ohne Grauwertsprung >= 4 (0..255) traegt keine Kante (Rauschen ~1-2)
FUSS_MIN_HOEHEN = 2     # B: Fuss erst ab 2 gemessenen Hoehen (0,2 m; eine Hoehe kann eine waagrechte Fuge sein)
ABDECKUNG_MIN = 0.6     # B: >= 60 % der Fusshoehen gemessen (wie rund_aus_huelle.DACH_ABDECKUNG)
BODEN_LUECKE = 3        # B: sind die untersten 3 Hoehen (0,3 m) ungemessen, ist der Fuss 'nicht_messbar' (Verdecker/Pflaster) - nichts erfinden


def tangenten(A, C, r):
    """Beruehrpunkte (xy) der Sehstrahlen von C (xy) an den Kreis (A, r): [links, rechts] (vom Kreis aus gesehen links/rechts der Blickrichtung) oder None."""
    v = np.asarray(C, float)[:2] - np.asarray(A, float)[:2]; D = float(np.hypot(*v))
    if D <= r * 1.05: return None
    phi = math.atan2(v[1], v[0]); a = math.acos(r / D)
    return [np.array([A[0] + r * math.cos(phi + s * a), A[1] + r * math.sin(phi + s * a)]) for s in (1, -1)]


def _bilinear(I, p):
    H, W = I.shape; x = np.clip(p[:, 0], 0, W - 1.001); y = np.clip(p[:, 1], 0, H - 1.001); x0 = x.astype(int); y0 = y.astype(int); fx = x - x0; fy = y - y0
    return (I[y0, x0] * (1 - fx) * (1 - fy) + I[y0, x0 + 1] * fx * (1 - fy) + I[y0 + 1, x0] * (1 - fx) * fy + I[y0 + 1, x0 + 1] * fx * fy)


def beobachten(I, c, A, zs, rs, proj, skala=1.0, verdeckt=None, nr=""):
    """Eine Kamera: je Seite und Hoehe die Kontrastkurve g(r) am Tangentenpunkt quer zur Wanderrichtung des Umrisses.
    I = Graustufenbild (float, geglaettet, Massstab 'skala' gegen die Kamera-Aufloesung), proj(X, c) -> (px, z, C). verdeckt(C, X) -> bool je Punkt (optional).
    -> Liste dict(nr, seite, z, g (normiert, nan = unbrauchbar), r_best, tol_m, az (Grad, Tangentenpunkt), roh_max)."""
    C = proj(np.array([[A[0], A[1], float(zs[0])]]), c)[2]; out = []; H, W = I.shape
    for z in zs:
        Ts = [tangenten(A, C, r) for r in rs]
        if any(t is None for t in Ts): continue
        for s in (0, 1):
            X = np.array([[t[s][0], t[s][1], z] for t in Ts]); p, zc, _ = proj(X, c); p = p * skala
            if (zc <= 0.3).any() or (p[:, 0] < 2).any() or (p[:, 1] < 2).any() or (p[:, 0] > W - 3).any() or (p[:, 1] > H - 3).any(): continue
            if verdeckt is not None:
                vd = verdeckt(C, X[[0, len(X) // 2, -1]])
                if np.any(vd): continue
            d = np.gradient(p, axis=0); n = np.linalg.norm(d, axis=1); px_m = float(np.median(n)) / (rs[1] - rs[0])
            u = d / np.maximum(n, 1e-9)[:, None]; h = 1.5
            g = np.abs(_bilinear(I, p + h * u) - _bilinear(I, p - h * u))
            mx = float(g.max())
            if mx < KONTRAST_MIN: continue
            j = int(np.argmax(g)); ang = math.degrees(math.atan2(X[j, 1] - A[1], X[j, 0] - A[0])) % 360
            out.append(dict(nr=nr, seite=s, z=float(z), g=g / mx, r_best=float(rs[j]), tol_m=max(EINIG_TOL_M, EINIG_TOL_PX / max(px_m, 1e-6)), az=ang, roh_max=mx, px_m=px_m))
    return out


def konsens(beob, zs, rs):
    """Je Hoehe Abstimmung ueber alle Beobachtungen -> Liste dict(z, r (oder None), n_obs, n_einig, fotos, sektoren, trenn, grund)."""
    erg = []
    for z in zs:
        B = [b for b in beob if abs(b["z"] - z) < 1e-6]
        e = dict(z=round(float(z), 3), r=None, n_obs=len(B), n_einig=0, fotos=[], sektoren=[], trenn=None, grund=None)
        if len(B) < MIN_FOTOS: e["grund"] = "zu wenig Beobachtungen"; erg.append(e); continue
        S = np.mean([b["g"] for b in B], axis=0); j = int(np.argmax(S)); r_ = float(rs[j]); md = float(np.median(S))
        e["trenn"] = round(float(S[j] / max(md, 1e-9)), 3)
        ein = [b for b in B if abs(b["r_best"] - r_) <= b["tol_m"]]
        fotos = sorted({b["nr"] for b in ein}); sek = sorted({int(b["az"] // SEKTOR_GRAD) for b in ein})
        e.update(n_einig=len(ein), fotos=fotos, sektoren=sek)
        if len(fotos) < MIN_FOTOS: e["grund"] = f"nur {len(fotos)} Fotos einig"
        elif e["trenn"] < TRENN_MIN: e["grund"] = f"Gipfel nicht ueber Zufall (trenn {e['trenn']})"
        elif len(sek) < MIN_SEKTOREN: e["grund"] = "einseitig"; e["r_einseitig"] = round(r_, 3)
        else: e["r"] = round(r_, 3)
        erg.append(e)
    return erg


def fuss_bestimmen(prof, z_boden, r_ref):
    """Fuss aus dem Profil (konsens) ab dem Boden. -> dict(urteil 'fuss'|'kein_fuss'|'nicht_messbar'|'einseitig', z_unten, z_oben, profil [[z, r, n_fotos]],
    ausladung (m, max), merkmal, grund)."""
    P = sorted(prof, key=lambda e: e["z"]); F = dict(z_boden=round(float(z_boden), 3), r_ref=None if r_ref is None else round(float(r_ref), 3))
    if r_ref is None: return dict(F, urteil="nicht_messbar", grund="Schaftradius im Bezugsband nicht gemessen (Fotos nicht einig)")
    unten = [e for e in P if e["z"] < z_boden + FUSS_H]
    if not unten or all(e["r"] is None for e in unten[:BODEN_LUECKE]):
        eins = [e for e in unten[:BODEN_LUECKE] if e.get("r_einseitig") is not None and e["r_einseitig"] - r_ref >= AUSLADUNG_MIN]
        if eins: return dict(F, urteil="einseitig", grund=f"Ausladung nur aus einem Sektor gesehen ({len(eins)} Hoehen) - kein Drehkoerper belegt, Fleck + Fotoauftrag")
        return dict(F, urteil="nicht_messbar", grund=f"unterste {BODEN_LUECKE} Hoehen ohne einige Fotos ({[e['grund'] for e in unten[:BODEN_LUECKE]]})")
    # Oberkante als SPRUNGSTELLE (zwei Stufen: Fuss-Niveau unten, Schaft r_ref oben; kleinste Quadratsumme) statt "erste Hoehe unter der Schwelle":
    # am Schwabentor lag eine einzelne Fusshoehe 6 cm ueber dem Schaft (Fuge/Pflasterkante), die harte Regel brach dort ab (Echtlauf 17.12.).
    M = [e for e in unten if e["r"] is not None]
    best = None
    for k in range(FUSS_MIN_HOEHEN, len(M) + 1):
        lo = np.array([e["r"] for e in M[:k]]); hi = np.array([e["r"] for e in M[k:]]); L = float(np.median(lo))
        sse = float(((lo - L) ** 2).sum() + ((hi - r_ref) ** 2).sum())
        if best is None or sse < best[0] - 1e-12: best = (sse, k, L)
    if best is None or best[2] - r_ref < AUSLADUNG_MIN:
        return dict(F, urteil="kein_fuss", grund=f"keine Ausladung >= {AUSLADUNG_MIN:.3f} m ab dem Boden (Stufe {None if best is None else round(best[2] - r_ref, 3)} m)",
                    profil_unten=[[e["z"], e["r"]] for e in unten[:8]])
    gem = M[:best[1]]; z_ob = float(gem[-1]["z"] + DZ / 2); alle_h = [e for e in unten if e["z"] < z_ob]
    if len(gem) < ABDECKUNG_MIN * len(alle_h):
        return dict(F, urteil="nicht_messbar", grund=f"Fusshoehen nur zu {len(gem)}/{len(alle_h)} gemessen (< {ABDECKUNG_MIN})")
    rr = [e["r"] for e in gem]; rg = [float(np.median(rr[max(0, i - 1):i + 2])) for i in range(len(rr))]     # Median-3: einzelne Fugenhoehe glaetten, Stufe bleibt
    aus = float(best[2] - r_ref)
    return dict(F, urteil="fuss", z_unten=round(float(z_boden), 3), z_oben=round(z_ob, 3), profil=[[e["z"], round(r_, 3), len(e["fotos"])] for e, r_ in zip(gem, rg)],
                ausladung=round(aus, 3), merkmal=f"Ausladung {aus * 1000 / 87:.1f} mm, Hoehe {(z_ob - z_boden) * 1000 / 87:.1f} mm in H0 (Druckmass {AUSLADUNG_MIN * 1000 / 87:.1f} mm)",
                fotos=sorted({f for e in gem for f in e["fotos"]}), sektoren=sorted({s for e in gem for s in e["sektoren"]}))


def r_modell(profil, z):
    """Radius des GEBAUTEN Rundkoerpers bei z (bauteile.schaft_aus_profil: unter der ersten Hoehe deren Radius, dazwischen linear)."""
    P = sorted([(float(p[0]), float(p[1])) for p in profil])
    if z <= P[0][0]: return P[0][1]
    if z >= P[-1][0]: return P[-1][1]
    return float(np.interp(z, [p[0] for p in P], [p[1] for p in P]))


def r_modell_ref(profil, z_boden):
    """Schaftradius des Modells im selben Bezugsband wie r_ref (Ausladung wird RELATIV verglichen: Foto-Fuss minus Foto-Schaft gegen Modell-Fuss minus Modell-Schaft,
    so hebt sich ein Versatz zwischen diesem Verfahren und rund_aus_umriss auf - Echtlauf 17.12.: r_ref 1,62 gegen Umriss 1,665)."""
    return float(np.median([r_modell(profil, z) for z in np.arange(z_boden + REF_H[0], z_boden + REF_H[1] + 1e-9, DZ)]))


def modell_vergleich(F, profil, hid=""):
    """Meldung, wenn das Modell den gemessenen Fuss nicht hat: an >= FUSS_MIN_HOEHEN Fusshoehen fehlt Ausladung >= AUSLADUNG_MIN. -> Liste Zeilen."""
    if F.get("urteil") == "einseitig": return [f"FUSS_EINSEITIG {hid} z {F['z_boden']:.2f}: {F['grund']}"]
    if F.get("urteil") == "nicht_messbar": return [f"FUSS_NICHT_MESSBAR {hid} z {F['z_boden']:.2f}: {F['grund']} -> Fotoauftrag (Fuss rundum, Standpunkte nah, waagrecht)"]
    if F.get("urteil") != "fuss" or not profil: return []
    rm = r_modell_ref(profil, F["z_boden"])
    fehl = [(p[0], (p[1] - F["r_ref"]) - (r_modell(profil, p[0]) - rm)) for p in F["profil"]]; fehl = [f for f in fehl if f[1] >= AUSLADUNG_MIN]
    if len(fehl) < FUSS_MIN_HOEHEN: return []
    return [f"FUSS_FEHLT {hid} z {F['z_unten']:.2f}..{F['z_oben']:.2f}: Foto-Silhouette Ausladung {F['ausladung']:.2f} m ueber dem Schaft (r {F['r_ref']:.2f} -> "
            f"{max(p[1] for p in F['profil']):.2f}), Modell glatt r {r_modell(profil, fehl[0][0]):.2f} (fehlt bis {max(d for _, d in fehl):.2f} m an {len(fehl)} Hoehen, "
            f"{len(F['fotos'])} Fotos, Sektoren {F['sektoren']}); {F['merkmal']}"]


def profil_einbauen(profil, F):
    """Fusshoehen VOR das Drehprofil: Modell-Schaftradius (Bezugsband) + gemessene Ausladung je Hoehe (r_foto - r_ref), Uebergang an der Fussoberkante;
    Profilhoehen im Fussbereich fallen weg. -> neues Profil."""
    if F.get("urteil") != "fuss": return profil
    rm = r_modell_ref(profil, F["z_boden"]); rest = [list(p) for p in profil if p[0] > F["z_oben"] + 1e-6]
    r_ueber = rest[0][1] if rest else rm
    fp = [[p[0], round(rm + p[1] - F["r_ref"], 3), p[2]] for p in F["profil"]]
    return [[F["z_unten"], fp[0][1], fp[0][2]]] + fp + [[round(F["z_oben"], 3), fp[-1][1], fp[-1][2]], [round(F["z_oben"] + 0.01, 3), r_ueber, 0]] + rest


def gepaart(beob, F, profil_alt, profil_neu):
    """GEPAARTE Messung alt/neu auf DENSELBEN Beobachtungen (Foto x Seite x Hoehe bis zur Fussoberkante): normierte Fotokanten-Staerke am Umriss, den das jeweilige
    Modell dort vorhersagt (Radius relativ zum Schaft wie modell_vergleich). -> dict(n, kante_alt, kante_neu, anteil_neu_besser, anteil_neu_schlechter)."""
    if F.get("urteil") != "fuss": return None
    r0, dr, n = F["r_raster"]; rma, rmn = r_modell_ref(profil_alt, F["z_boden"]), r_modell_ref(profil_neu, F["z_boden"]); a_, n_ = [], []
    for b in beob:
        if b["z"] > F["z_oben"]: continue
        ia = int(round((F["r_ref"] + r_modell(profil_alt, b["z"]) - rma - r0) / dr)); i_n = int(round((F["r_ref"] + r_modell(profil_neu, b["z"]) - rmn - r0) / dr))
        if 0 <= ia < n and 0 <= i_n < n: a_.append(float(b["g"][ia])); n_.append(float(b["g"][i_n]))
    a_, n_ = np.array(a_), np.array(n_)
    return dict(n=int(len(a_)), kante_alt=round(float(a_.mean()), 3) if len(a_) else None, kante_neu=round(float(n_.mean()), 3) if len(a_) else None,
                anteil_neu_besser=round(float((n_ > a_ + 0.05).mean()), 3) if len(a_) else None, anteil_neu_schlechter=round(float((n_ < a_ - 0.05).mean()), 3) if len(a_) else None)


def messen(bilder, A, z_boden, r_s, log=print, verdeckt=None):
    """Kern: bilder = [(I, c, skala, nr)], proj aus flaeche_ortho; -> (F, prof, beob)."""
    import flaeche_ortho as FO
    zs = np.round(np.arange(z_boden + DZ / 2, z_boden + REF_H[1] + 1e-9, DZ), 3); rs = np.round(np.arange(R_SUCHE[0] * r_s, R_SUCHE[1] * r_s + 1e-9, DR), 3)
    beob = []
    for I, c, sk, nr in bilder: beob += beobachten(I, c, A, zs, rs, FO.projektion, sk, verdeckt, nr)
    prof = konsens(beob, zs, rs)
    ref = [e["r"] for e in prof if z_boden + REF_H[0] <= e["z"] <= z_boden + REF_H[1] and e["r"] is not None]
    r_ref = float(np.median(ref)) if len(ref) >= 3 else None
    F = fuss_bestimmen(prof, z_boden, r_ref); F["beobachtungen"] = len(beob); F["fotos_gesamt"] = len({b["nr"] for b in beob}); F["r_raster"] = [float(rs[0]), float(rs[1] - rs[0]), len(rs)]
    log(f"  Fuss: {F['urteil']} r_ref {F.get('r_ref')} " + (F.get("merkmal", "") if F["urteil"] == "fuss" else str(F.get("grund"))))
    return F, prof, beob


def bild_vorbereiten(im_grau, c, r_px):
    import cv2
    sk = min(1.0, MAX_R_PX / max(r_px * im_grau.shape[1] / (c["cx"] * 2), 1e-6)) * im_grau.shape[1] / (c["cx"] * 2)
    f = sk * (c["cx"] * 2) / im_grau.shape[1]
    I = cv2.resize(im_grau, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 0.999 else im_grau
    return cv2.GaussianBlur(I.astype(np.float32), (0, 0), 1.0), sk


def main(argv=None):
    import cv2, flaeche_ortho as FO
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--koerper"); ap.add_argument("--stl"); ap.add_argument("--aus"); ap.add_argument("--uebernehmen", action="store_true")
    ap.add_argument("--bild"); ap.add_argument("--max-fotos", type=int, default=80); ap.add_argument("--root")
    a = ap.parse_args(argv)
    if a.root: FO.ROOT = a.root
    od = os.path.dirname(os.path.abspath(a.objekt)); kp = a.koerper or os.path.join(od, "audit", "koerper_auto.json"); obj = json.load(open(a.objekt))
    KA = json.load(open(kp)); rund = [h for h in KA.get("haufen", []) if h.get("form") == "rund" and h.get("kreis") and h.get("angenommen") is not False and h.get("profil")]
    if not rund: print("kein Rundkandidat in", kp); return 3
    _, cams = FO.kameras_laden(a.objekt)
    stlp = a.stl or (os.path.join(FO.ROOT, obj["stl"]) if obj.get("stl") else None); m = None
    if stlp and os.path.exists(stlp):
        import trimesh; m = trimesh.load(stlp); m.apply_scale(obj.get("stl_massstab", 87) / 1000.0)
    rc = 3; zeilen = []; alle = {}
    for H in rund:
        A = np.array([H["kreis"]["x"], H["kreis"]["y"]], float); r_s = float(np.median([p[1] for p in H["profil"]]))
        z_boden = 0.0; verdeckt = None
        if m is not None:
            V = m.vertices; nah = np.hypot(V[:, 0] - A[0], V[:, 1] - A[1]) < r_s * R_SUCHE[1] + 0.3
            z_boden = float(np.percentile(V[nah, 2], 0.5)) if nah.any() else 0.0          # Boden = LAGE aus dem Modell (Hoehe), keine Gestalt
            fz = m.triangles_center; weg = (np.hypot(fz[:, 0] - A[0], fz[:, 1] - A[1]) < r_s * R_SUCHE[1] + 0.05) & (fz[:, 2] < z_boden + REF_H[1] + 0.5)
            sub = m.submesh([np.where(~weg)[0]], append=True)                               # Verdecker = Modell OHNE diesen Rundkoerper (sonst verdeckt er sich selbst)
            def verdeckt(C, X, sub=sub):
                d = np.asarray(C, float)[None, :] - X; L = np.linalg.norm(d, axis=1); d = d / L[:, None]
                loc, ir, _ = sub.ray.intersects_location(X + 0.02 * d, d, multiple_hits=False)
                hit = np.zeros(len(X), bool)
                for p_, i_ in zip(loc, ir): hit[i_] |= np.linalg.norm(p_ - X[i_]) < L[i_] - 0.1
                return hit
        Xa = np.array([[A[0], A[1], z_boden + 0.2], [A[0], A[1], z_boden + REF_H[1]]]); kand = []
        for nr, (c, pf) in cams.items():
            px, zc, C = FO.projektion(Xa, c); W, Hh = c["cx"] * 2, c["cy"] * 2; D = float(np.hypot(C[0] - A[0], C[1] - A[1]))
            if D < 1.5 * r_s or (zc <= 1).any() or (px[:, 0] < 0).any() or (px[:, 0] > W).any() or (px[:, 1] < 0).any() or (px[:, 1] > Hh).any(): continue
            rpx = r_s * c["f_px"] / D
            if rpx >= MIN_R_PX: kand.append((rpx, math.degrees(math.atan2(C[1] - A[1], C[0] - A[0])), nr, c, pf))
        import drehkoerper_aus_fotos as DK
        wahl = DK.fotos_streuen(kand, je=max(4, a.max_fotos // 8), gesamt=a.max_fotos)
        print(f"{H.get('id')}: Achse {A.round(2).tolist()} r_schaft {r_s:.3f} Boden z {z_boden:.2f}; Kandidaten {len(kand)}, gewaehlt {len(wahl)} "
              f"(Sektoren {sorted({int((w[1] % 360) // 45) for w in wahl})})", flush=True)
        bilder = []
        for rpx, az, nr, c, pf in wahl:
            im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
            if im is None: continue
            I, sk = bild_vorbereiten(im, c, rpx); bilder.append((I, c, sk, nr))
        F, prof, beob = messen(bilder, A, z_boden, r_s, verdeckt=verdeckt)
        F["roh"] = [[b["nr"], b["seite"], b["z"], b["r_best"], round(b["az"], 1), round(b["roh_max"], 1)] for b in beob if b["z"] < z_boden + FUSS_H]   # Nachrechnung ohne Fotos
        F["profil_hoehen"] = prof; zl = modell_vergleich(F, H["profil"], H.get("id", "")); F["meldungen"] = zl; zeilen += zl
        for z_ in zl: print(z_, flush=True)
        H["fuss"] = {k: v for k, v in F.items()}; alle[H.get("id")] = H["fuss"]
        if F["urteil"] in ("nicht_messbar", "einseitig"): rc = max(rc if rc != 3 else 0, 4)
        elif zl and not a.uebernehmen: rc = 5 if rc in (0, 3) else rc
        else: rc = 0 if rc == 3 else rc
        if a.uebernehmen and F["urteil"] == "fuss" and zl:
            H["profil_vor_fuss"] = H["profil"]; H["profil"] = profil_einbauen(H["profil"], F); print(f"  -> Fuss ins Drehprofil uebernommen ({len(F['profil'])} Hoehen)")
            H["fuss"]["gepaart"] = gepaart(beob, F, H["profil_vor_fuss"], H["profil"]); print(f"  GEPAART alt/neu (Fotokante am Modellumriss, gleiche Beobachtungen): {H['fuss']['gepaart']}")
        if a.bild:
            try: bild(bilder, beob, F, A, H["profil"] if not a.uebernehmen else H.get("profil_vor_fuss", H["profil"]), a.bild)
            except Exception as e_: print("  Bild fehlgeschlagen:", e_)
    if a.aus: json.dump(dict(fuss=alle, meldungen=zeilen), open(a.aus, "w"), indent=1, ensure_ascii=False)
    if a.uebernehmen or not a.aus: json.dump(KA, open(kp, "w"), indent=1, ensure_ascii=False)
    return rc


def bild(bilder, beob, F, A, profil_alt, aus, n=4):
    """Pruefbild je Foto: Ausschnitt um den Fuss, ROT = Umriss des alten Modells (Profil), GRUEN = gemessener Fuss (neu), gelbe Punkte = Bestwerte je Beobachtung."""
    import cv2, flaeche_ortho as FO
    if F.get("urteil") != "fuss" and not F.get("profil_hoehen"): return
    fotos = F.get("fotos") or sorted({b["nr"] for b in beob}); kacheln = []
    for I, c, sk, nr in bilder:
        if nr not in fotos[: max(n * 3, n)] or len(kacheln) >= n: continue
        C = FO.projektion(np.array([[A[0], A[1], 0.0]]), c)[2]; im = cv2.cvtColor(np.clip(I, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        zs = np.round(np.arange(F["z_boden"] + DZ / 2, F["z_boden"] + REF_H[1], DZ / 2), 3); pts = []
        for z in zs:
            for farbe, r in ((0, 0, 255), r_modell(profil_alt, z)), ((0, 220, 0), (r_modell(F["profil"], z) if F.get("urteil") == "fuss" and z <= F["z_oben"] else None)):
                if r is None: continue
                T = tangenten(A, C, r)
                if T is None: continue
                p, zc, _ = FO.projektion(np.array([[t[0], t[1], z] for t in T]), c)
                for q in p * sk: cv2.circle(im, (int(q[0]), int(q[1])), 2, farbe, -1); pts.append(q)
        for b in beob:
            if b["nr"] != nr: continue
            T = tangenten(A, C, b["r_best"])
            if T is None: continue
            q = FO.projektion(np.array([[*T[b["seite"]], b["z"]]]), c)[0][0] * sk; cv2.circle(im, (int(q[0]), int(q[1])), 1, (0, 255, 255), -1)
        if not pts: continue
        P = np.array(pts); x0, y0 = np.maximum(P.min(0) - 60, 0).astype(int); x1, y1 = (P.max(0) + 60).astype(int)
        k = im[y0:y1, x0:x1]; k = cv2.resize(k, (int(k.shape[1] * 400 / max(k.shape[0], 1)), 400)); cv2.putText(k, str(nr)[:28], (5, 15), 0, 0.45, (255, 255, 255), 1)
        kacheln.append(k)
    if kacheln: cv2.imwrite(aus, np.hstack(kacheln)); print("  Bild", aus)


if __name__ == "__main__":
    sys.exit(main())
