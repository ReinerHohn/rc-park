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
RUNDE 2 (17.12.2026): STETIGES Radienprofil (10 cm, sektor-gleichgewichtet, Median/MAD), Formfamilie Stufe/linear/konkav/konvex per Kreuzpruefung der
 Fotohaelften, Achsversatz + Versatz je Ansicht aus dem Bezugsband (Klasse 4,5-cm-Versatz), Stoermasken, Messfenster unter dem Modellboden, Bau-Tor gepaart +
 kreuz-gepaart. Doku Doku/projekt/kanten-messen/fuss_silhouette_1217.md.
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
REF_H = (2.0, 3.5)      # B: Bezugsband (17.12. R2: bis 3,5 m, mehr Hoehen fuer Achsversatz + Schaftradius) fuer den Schaftradius (ueber der Suchhoehe, gleiches Verfahren -> gleiche Abbildungsfehler)
R_SUCHE = (0.85, 1.6)   # B: Kandidatenradius als Vielfaches des Schaftradius (Fuss bis +60 %; eingezogen bis -15 %)
MIN_R_PX = 12           # A: wie rund_aus_umriss.MIN_R_PX (Radius im Foto >= 12 px, sonst nicht aufloesbar)
MAX_R_PX = 150          # B: wie rund_aus_umriss.MAX_R_PX (feiner zeigt nur Steinkoernung) - Bild wird darauf verkleinert
KONTRAST_MIN = 4.0      # B: Kurve ohne Grauwertsprung >= 4 (0..255) traegt keine Kante (Rauschen ~1-2)
FUSS_MIN_HOEHEN = 2     # B: Fuss erst ab 2 gemessenen Hoehen (0,2 m; eine Hoehe kann eine waagrechte Fuge sein)
ABDECKUNG_MIN = 0.6     # B: >= 60 % der Fusshoehen gemessen (wie rund_aus_huelle.DACH_ABDECKUNG)
BODEN_LUECKE = 3        # B: sind die untersten 3 Hoehen (0,3 m) ungemessen, ist der Fuss 'nicht_messbar' (Verdecker/Pflaster) - nichts erfinden
# ---- 17.12.2026 Runde 2: stetiges Radienprofil + Formfamilie aus den Daten (Echtlauf 004231: Foto stetiger Anlauf, Sprungstellen-Messung Stufe 0,085 m) ----
FORMEN = {"zylinder": None, "stufe": None, "konvex": 0.5, "linear": 1.0, "konkav": 2.0, "konkav3": 3.0}   # B: Exponent (1 - z/zt)^p; Stufe = voll bis zt
SEKTOR_FEIN = 22.5      # B: Feinsektoren der Abstimmung (jede Blickrichtung zaehlt gleich; 16 Faecher, wie rund_aus_umriss.FAECHER_GRAD 15 Grad Groessenordnung)
VERSATZ_MAX = 0.10      # B: Achsversatz-Suche +-10 cm (Achse aus rund_aus_umriss: Toleranz ACHSE_TOL_MIN 5 cm; doppelt als Suchrand)
VERSATZ_SCHRITT = 0.01  # B: wie DR
R0_SPIEL = 0.05         # B: Schaftradius der Formfamilie +-5 cm um den Bezugsband-Radius
A_MAX = 0.6             # B: Ausladung hoechstens 0,6 m (R_SUCHE[1] = +60 % von ~1 m Schaft; Schwabentor-Foto: Anlauf << 0,5 m)
FOTO_BESSER = 0.05      # B: Foto sieht den Anlauf besser/schlechter, wenn seine mittlere normierte Kante sich um > 0,05 aendert (wie gepaart)
STOER_RAND_PX = 3.0     # B: Abtastpunkt +-3 px quer gilt als Stoerer, wenn die Maske dort trifft (Maskenrand weich, Blur 1 px)
EIGENVERSATZ = os.environ.get("RCPARK_FUSS_EIGENVERSATZ", "1") != "0"   # B: Versatz je Ansicht aus ihrem Bezugsband (0 = nur Achsversatz; Gegenprobe)
LOKAL_M = 0.10             # B: lokale Kantensuche +-10 cm um den Schaftumriss (Achse +-5 cm, Turm nicht genau rund +-5 cm)
LOKAL_G_MIN = 0.5          # B: lokale Kante >= halb so stark wie die staerkste Kante der Kurve (sonst keine Kante dort)
EIGEN_MIN_HOEHEN = 5       # B: Versatz einer Ansicht erst aus >= 5 Bezugshoehen (0,5 m Umriss), Median
BODEN_SUCHE = 0.5          # B: Messfenster beginnt 0,5 m UNTER dem Modellboden (Echtlauf 004231: Turmfuss im Foto ~0,3 m unter z 0, Wolke Strassenboden -0,25..-0,3
                           #    am Fuss; der breiteste Teil des Anlaufs lag unter dem Messfenster). Die Fotos entscheiden, ob dort Turm zu sehen ist.
GEPAART_GEWINN_MIN = 0.05  # A: Auftrag 17.12. (Bau-Tor): Kante neu - alt >= 0,05
GEPAART_VORSPRUNG = 0.20   # A: Auftrag 17.12.: Anteil besser > Anteil schlechter + 20 %
STOER_ANTEIL_MAX = 0.5  # B: mehr als die Haelfte der Kandidatenradien auf dem Stoerer -> Beobachtung verworfen


def tangenten(A, C, r):
    """Beruehrpunkte (xy) der Sehstrahlen von C (xy) an den Kreis (A, r): [links, rechts] (vom Kreis aus gesehen links/rechts der Blickrichtung) oder None."""
    v = np.asarray(C, float)[:2] - np.asarray(A, float)[:2]; D = float(np.hypot(*v))
    if D <= r * 1.05: return None
    phi = math.atan2(v[1], v[0]); a = math.acos(r / D)
    return [np.array([A[0] + r * math.cos(phi + s * a), A[1] + r * math.sin(phi + s * a)]) for s in (1, -1)]


def _bilinear(I, p):
    H, W = I.shape; x = np.clip(p[:, 0], 0, W - 1.001); y = np.clip(p[:, 1], 0, H - 1.001); x0 = x.astype(int); y0 = y.astype(int); fx = x - x0; fy = y - y0
    return (I[y0, x0] * (1 - fx) * (1 - fy) + I[y0, x0 + 1] * fx * (1 - fy) + I[y0 + 1, x0] * (1 - fx) * fy + I[y0 + 1, x0 + 1] * fx * fy)


def beobachten(I, c, A, zs, rs, proj, skala=1.0, verdeckt=None, nr="", maske=None, zaehler=None):
    """Eine Kamera: je Seite und Hoehe die Kontrastkurve g(r) am Tangentenpunkt quer zur Wanderrichtung des Umrisses.
    I = Graustufenbild (float, geglaettet, Massstab 'skala' gegen die Kamera-Aufloesung), proj(X, c) -> (px, z, C). verdeckt(C, X) -> bool je Punkt (optional).
    maske = bool-Feld wie I (True = Stoerer: Fahrrad, Mensch, Schild; tools/foto_stoermaske.py): Kandidatenradien, deren Abtastpunkte (+-STOER_RAND_PX quer)
    auf einem Stoerer liegen, werden nan (zaehlen fuer diesen Radius nicht); ist mehr als STOER_ANTEIL_MAX der Kurve nan, faellt die Beobachtung weg (gezaehlt).
    -> Liste dict(nr, seite, z, g (normiert, nan = unbrauchbar), r_best, tol_m, az (Grad, Tangentenpunkt), roh_max)."""
    C = proj(np.array([[A[0], A[1], float(zs[0])]]), c)[2]; out = []; H, W = I.shape
    zl = zaehler if zaehler is not None else {}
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
            if maske is not None:
                st = np.zeros(len(g), bool)
                for o in (-STOER_RAND_PX, 0.0, STOER_RAND_PX):
                    q = np.round(p + o * u).astype(int); q[:, 0] = np.clip(q[:, 0], 0, W - 1); q[:, 1] = np.clip(q[:, 1], 0, H - 1); st |= maske[q[:, 1], q[:, 0]]
                if st.any():
                    zl["werte_maskiert"] = zl.get("werte_maskiert", 0) + int(st.sum())
                    if st.mean() > STOER_ANTEIL_MAX: zl["beob_verworfen"] = zl.get("beob_verworfen", 0) + 1; continue
                    g = np.where(st, np.nan, g)
            mx = float(np.nanmax(g))
            if mx < KONTRAST_MIN: continue
            j = int(np.nanargmax(g)); ang = math.degrees(math.atan2(X[j, 1] - A[1], X[j, 0] - A[0])) % 360
            k = len(rs) // 2; az_m = math.degrees(math.atan2(X[k, 1] - A[1], X[k, 0] - A[0])) % 360            # Richtung des Umrisspunkts (fuer Achsversatz/Sektoren)
            out.append(dict(nr=nr, seite=s, z=float(z), g=g / mx, r_best=float(rs[j]), tol_m=max(EINIG_TOL_M, EINIG_TOL_PX / max(px_m, 1e-6)), az=ang, az_m=az_m,
                            roh_max=mx, px_m=px_m))
    return out


def _delta(az_grad, versatz):
    """Radiusversatz eines Umrisspunkts in Richtung az, wenn die wahre Achse um versatz (dx, dy) neben A liegt: r_beob = r + versatz . n(az)."""
    a = math.radians(az_grad); return versatz[0] * math.cos(a) + versatz[1] * math.sin(a)


def aggregat(beob, zs, rs, fotos=None):
    """Summen/Zahlen der normierten Kurven je (Hoehe, Feinsektor SEKTOR_FEIN nach Richtung des Umrisspunkts, Radius); nur Fotos 'fotos' (None = alle)."""
    nb = int(round(360.0 / SEKTOR_FEIN)); S = np.zeros((len(zs), nb, len(rs))); N = np.zeros_like(S); zi = {round(float(z), 3): i for i, z in enumerate(zs)}
    for b in beob:
        if fotos is not None and b["nr"] not in fotos: continue
        i = zi.get(round(b["z"], 3))
        if i is None: continue
        k = int(b["az_m"] // SEKTOR_FEIN) % nb; g = b["g"]; sh = int(round(b.get("d", 0.0) / DR))
        if sh:                                                                                          # Versatz dieser Beobachtung: Modellradius j liest j + sh
            src = np.arange(len(g)) + sh; g = np.where((src >= 0) & (src < len(g)), g[np.clip(src, 0, len(g) - 1)], np.nan)
        ok = np.isfinite(g); S[i, k, ok] += g[ok]; N[i, k, ok] += 1
    return S, N


def eigenversatz(beob, zs, rs, z_boden, r_ref, versatz):
    """EIGENER Versatz je Ansicht (Foto x Seite) aus ihrem Bezugsband: Median der lokalen Kantenlage (+-LOKAL_M um den Schaftumriss) ueber >= EIGEN_MIN_HOEHEN Hoehen.
    Klasse 'Einzelbeobachtung +-0,1 m, nur 15-20 % einig' (Echtlauf 004231): je Ansicht liegt der Umriss um einige cm anders (Turm nicht genau rund, Achse,
    Kamera-Restfehler) - so viel wie der Anlauf selbst. Der Anlauf ist aber die AENDERUNG des Umrisses mit der Hoehe IN DERSELBEN Ansicht: Kurve je Beobachtung
    um den eigenen Versatz geschoben -> nur noch die Formaenderung stimmt ab. Ohne Bezugsband (Ansicht sieht nur den Fuss) bleibt der Achsversatz.
    Setzt b['d'] (m) je Beobachtung; -> dict(ansichten, mit_eigen, streuung_eigen)."""
    jl = {}; ref = lambda z: z_boden + REF_H[0] - 1e-6 <= z <= z_boden + REF_H[1] + 1e-6
    for b in beob:
        d0 = _delta(b["az_m"], versatz); b["d"] = d0
        if not ref(b["z"]): continue
        c = r_ref + d0; m = np.abs(rs - c) <= LOKAL_M; g = np.where(m & np.isfinite(b["g"]), b["g"], -1.0); j = int(np.argmax(g))
        if g[j] >= LOKAL_G_MIN: jl.setdefault((b["nr"], b["seite"]), []).append(float(rs[j]) - r_ref)
    eigen = {k: float(np.median(v)) for k, v in jl.items() if len(v) >= EIGEN_MIN_HOEHEN}
    for b in beob:
        if (b["nr"], b["seite"]) in eigen: b["d"] = eigen[(b["nr"], b["seite"])]
    ans = {(b["nr"], b["seite"]) for b in beob}
    return dict(ansichten=len(ans), mit_eigen=len(eigen), streuung_eigen=round(float(np.std(list(eigen.values()))), 3) if eigen else None)


def kurven(S, N, versatz=(0.0, 0.0), dr=DR):
    """SEKTOR-GLEICHGEWICHTETE Abstimmung je Hoehe (nz x nr): Mittel der Feinsektor-Mittel (jede Blickrichtung zaehlt gleich, nicht jedes Foto - Echtlauf 004231:
    44 Beobachtungen aus Sektor 7, 7 aus Sektor 6). Bei Achsversatz wird jede Sektorkurve um versatz . n verschoben (Modellradius j liest Beobachtung j + delta)."""
    nz, nb, nr = S.shape; M = np.where(N > 0, S / np.maximum(N, 1), np.nan); G = np.zeros((nz, nr)); W = np.zeros((nz, nr))
    for k in range(nb):
        sh = int(round(_delta((k + 0.5) * SEKTOR_FEIN, versatz) / dr)); src = np.arange(nr) + sh; ok = (src >= 0) & (src < nr)
        mk = M[:, k, np.clip(src, 0, nr - 1)].copy(); mk[:, ~ok] = np.nan; f = np.isfinite(mk); G[f] += mk[f]; W[f] += 1
    return np.where(W > 0, G / np.maximum(W, 1), 0.0), W


def achse_anpassen(S, N, zs, rs, z_boden):
    """Achsversatz (dx, dy) und Schaftradius im Bezugsband aus den Fotokanten (Lage, keine Gestalt): Zylinder mit der hoechsten sektor-gleichgewichteten
    Abstimmung. Klasse '4,5-cm-Versatz r_ref 1,62 / rund_aus_umriss 1,665': die Achse aus rund_aus_umriss gilt fuer den ganzen Turm, die Fussfotos sehen
    andere Sektoren - ein Achsfehler verschiebt den Umriss je Richtung um +-v, Fotos ungleich verteilt -> Radius schief. -> (versatz, r_ref, score)."""
    ref = (zs >= z_boden + REF_H[0] - 1e-6) & (zs <= z_boden + REF_H[1] + 1e-6); g = np.arange(-VERSATZ_MAX, VERSATZ_MAX + 1e-9, VERSATZ_SCHRITT); best = None
    for dx in g:
        for dy in g:
            G, _ = kurven(S[ref], N[ref], (dx, dy)); sc = G.sum(0); j = int(np.argmax(sc))
            if best is None or sc[j] > best[2] + 1e-9: best = ((round(float(dx), 3), round(float(dy), 3)), float(rs[j]), float(sc[j]))
    return best


def form_kurve(zrel, zt, p):
    """Formfamilie des Anlaufs: Anteil der Ausladung je Hoehe ueber dem Boden. p None = Stufe (voll bis zt), sonst (1 - z/zt)^p: p 1 linear, p > 1 konkav
    (unten steil ausladend, oben weich in den Schaft), p < 1 konvex."""
    s = np.maximum(1.0 - np.asarray(zrel, float) / zt, 0.0)          # unter dem Modellboden (zrel < 0) laeuft die Kurve weiter (Boden dort tiefer)
    return (np.asarray(zrel) < zt).astype(float) if p is None else s ** p


def form_anpassen(G, zs, rs, z_boden, r_mitte, fam):
    """Beste Parameter (r0, Ausladung a, Anlaufhoehe zt) einer Formfamilie: Summe der Abstimmung G (nz x nr) am vorhergesagten Umriss ueber ALLE Hoehen.
    -> dict(score, r0, a, zt, p)."""
    p = FORMEN[fam]; zrel = zs - z_boden; nz, nr = G.shape; zi = np.arange(nz)[None, None, :]
    r0i = np.arange(max(0, int(round((r_mitte - R0_SPIEL - rs[0]) / DR))), min(nr, int(round((r_mitte + R0_SPIEL - rs[0]) / DR)) + 1))
    am = np.arange(0.0, min(A_MAX, rs[-1] - r_mitte) + 1e-9, DR); best = None
    for zt in (np.arange(DZ * 2, FUSS_H + 1e-9, DZ) if fam != "zylinder" else [FUSS_H]):
        s = form_kurve(zrel, zt, p) if fam != "zylinder" else np.zeros(nz)
        aa = am if fam != "zylinder" else am[:1]
        idx = r0i[:, None, None] + np.round(aa[None, :, None] * s[None, None, :] / DR).astype(int); ok = (idx >= 0) & (idx < nr)
        sc = np.where(ok, G[zi, np.clip(idx, 0, nr - 1)], 0.0).sum(-1); i, j = np.unravel_index(int(np.argmax(sc)), sc.shape)
        if best is None or sc[i, j] > best["score"] + 1e-9: best = dict(score=float(sc[i, j]), r0=float(rs[r0i[i]]), a=float(aa[j]), zt=float(zt), p=p, fam=fam)
    return best


def form_score(G, zs, rs, z_boden, th):
    """Abstimmung G am Umriss der Parameter th (fuer die Kreuzpruefung: Parameter aus der einen Fotohaelfte, Wertung auf der anderen)."""
    s = form_kurve(zs - z_boden, th["zt"], th["p"]) if th["fam"] != "zylinder" else np.zeros(len(zs))
    idx = np.round((th["r0"] + th["a"] * s - rs[0]) / DR).astype(int); ok = (idx >= 0) & (idx < G.shape[1])
    return float(np.where(ok, G[np.arange(len(zs)), np.clip(idx, 0, G.shape[1] - 1)], 0.0).sum())


def _formname(fam): return "konkav" if fam.startswith("konkav") else fam


def r_form(th, z, z_boden):
    return th["r0"] + (th["a"] * float(form_kurve([z - z_boden], th["zt"], th["p"])[0]) if th["fam"] != "zylinder" else 0.0)


def konsens(beob, zs, rs, G=None, versatz=(0.0, 0.0)):
    """Je Hoehe: Gipfel der sektor-gleichgewichteten Abstimmung G (Achsversatz eingerechnet), dann ROBUST: Median/MAD der Einzelbestwerte (um den Versatz
    bereinigt) der einigen Beobachtungen. Gilt nur mit >= MIN_FOTOS Fotos aus >= MIN_SEKTOREN Sektoren und Gipfel ueber Zufall.
    -> Liste dict(z, r (oder None), mad, n_obs, n_einig, fotos, sektoren, trenn, grund)."""
    if G is None: S, N = aggregat(beob, zs, rs); G, _ = kurven(S, N, versatz)
    erg = []; zi = {round(float(z), 3): i for i, z in enumerate(zs)}; jez = {}
    for b in beob: jez.setdefault(round(b["z"], 3), []).append(b)
    for z in zs:
        B = jez.get(round(float(z), 3), [])
        e = dict(z=round(float(z), 3), r=None, mad=None, n_obs=len(B), n_einig=0, fotos=[], sektoren=[], trenn=None, grund=None)
        if len({b["nr"] for b in B}) < MIN_FOTOS: e["grund"] = "zu wenig Beobachtungen"; erg.append(e); continue
        Sz = G[zi[round(float(z), 3)]]; j = int(np.argmax(Sz)); r_ = float(rs[j]); md = float(np.median(Sz)); e["trenn"] = round(float(Sz[j] / max(md, 1e-9)), 3)
        rb = np.array([b["r_best"] - b.get("d", _delta(b["az_m"], versatz)) for b in B]); ein = [b for b, x in zip(B, rb) if abs(x - r_) <= b["tol_m"]]
        xe = np.array([x for b, x in zip(B, rb) if abs(x - r_) <= b["tol_m"]])
        fotos = sorted({b["nr"] for b in ein}); sek = sorted({int(b["az_m"] // SEKTOR_GRAD) for b in ein})
        e.update(n_einig=len(ein), fotos=fotos, sektoren=sek)
        if len(fotos) < MIN_FOTOS: e["grund"] = f"nur {len(fotos)} Fotos einig"
        elif e["trenn"] < TRENN_MIN: e["grund"] = f"Gipfel nicht ueber Zufall (trenn {e['trenn']})"
        elif len(sek) < MIN_SEKTOREN: e["grund"] = "einseitig"; e["r_einseitig"] = round(float(np.median(xe)), 3)
        else: e["r"] = round(float(np.median(xe)), 3); e["mad"] = round(float(1.4826 * np.median(np.abs(xe - np.median(xe)))), 3)
        erg.append(e)
    return erg


def _haelften(beob):
    """Zwei Fotohaelften, beide rundum: Fotos nach Blickrichtung (Median az der Umrisspunkte) sortiert, abwechselnd verteilt."""
    az = {}
    for b in beob: az.setdefault(b["nr"], []).append(b["az_m"])
    o = sorted(az, key=lambda n: float(np.median(az[n]))); return set(o[0::2]), set(o[1::2])


def fuss_bestimmen(prof, z_boden, r_ref, beob=None, zs=None, rs=None, S=None, N=None, versatz=(0.0, 0.0)):
    """STETIGES Radienprofil -> Fuss/Anlauf. Formfamilie (Stufe / linear / konkav / konvex) AUS DEN DATEN: je Familie Parameter auf der einen Fotohaelfte,
    Wertung auf der anderen (Kreuzpruefung, beide Richtungen); gewaehlt die Familie mit der hoechsten Kreuzwertung, nur wenn sie den Zylinder schlaegt.
    Danach Formfamilie aus >= 3 Fotos: >= MIN_FOTOS Fotos aus >= MIN_SEKTOREN Sektoren sehen den Anlauf besser als den Zylinder, mehr besser als schlechter.
    -> dict(urteil 'fuss'|'kein_fuss'|'nicht_messbar'|'einseitig', form, z_unten, z_oben, profil [[z, r, n_fotos]], ausladung, formwahl, merkmal, grund)."""
    P = sorted(prof, key=lambda e: e["z"]); F = dict(z_boden=round(float(z_boden), 3), r_ref=None if r_ref is None else round(float(r_ref), 3))
    if r_ref is None: return dict(F, urteil="nicht_messbar", grund="Schaftradius im Bezugsband nicht gemessen (Fotos nicht einig)")
    unten = [e for e in P if z_boden <= e["z"] < z_boden + FUSS_H]
    F["unter_modellboden"] = [[e["z"], e["r"], len(e["fotos"])] for e in P if e["z"] < z_boden and e["r"] is not None]   # Turm im Foto unter z_boden sichtbar = Modellboden zu hoch
    if not unten or all(e["r"] is None for e in unten[:BODEN_LUECKE]):
        eins = [e for e in unten[:BODEN_LUECKE] if e.get("r_einseitig") is not None and e["r_einseitig"] - r_ref >= AUSLADUNG_MIN]
        if eins: return dict(F, urteil="einseitig", grund=f"Ausladung nur aus einem Sektor gesehen ({len(eins)} Hoehen) - kein Drehkoerper belegt, Fleck + Fotoauftrag")
        return dict(F, urteil="nicht_messbar", grund=f"unterste {BODEN_LUECKE} Hoehen ohne einige Fotos ({[e['grund'] for e in unten[:BODEN_LUECKE]]})")
    # ---- Formfamilie per Kreuzpruefung der Fotohaelften
    hA, hB = _haelften(beob); GA, _ = kurven(*aggregat(beob, zs, rs, hA)); GB, _ = kurven(*aggregat(beob, zs, rs, hB)); G, _ = kurven(S, N)
    kreuz, voll, halb = {}, {}, {}
    for fam in FORMEN:
        tA = form_anpassen(GA, zs, rs, z_boden, r_ref, fam); tB = form_anpassen(GB, zs, rs, z_boden, r_ref, fam)
        kreuz[fam] = form_score(GB, zs, rs, z_boden, tA) + form_score(GA, zs, rs, z_boden, tB); halb[fam] = (tA, tB)
        voll[fam] = form_anpassen(G, zs, rs, z_boden, r_ref, fam)
    nfh = max(1, sum(1 for z in zs if z < z_boden + FUSS_H))
    fw = dict(kreuz={k: round(v, 3) for k, v in kreuz.items()}, gewinn_je_fusshoehe={k: round((v - kreuz["zylinder"]) / (2 * nfh), 4) for k, v in kreuz.items()},
              voll={k: {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in voll.items()})
    F["formwahl"] = fw
    fam = max((f for f in FORMEN if f != "zylinder"), key=lambda f: kreuz[f]); th = voll[fam]; F["r_ref"] = round(th["r0"], 3)
    if kreuz[fam] <= kreuz["zylinder"] + 1e-9:
        return dict(F, urteil="kein_fuss", grund=f"kein Anlauf schlaegt den Zylinder in der Kreuzpruefung ({fw['kreuz']})", profil_unten=[[e["z"], e["r"]] for e in unten[:8]])
    if th["a"] < AUSLADUNG_MIN or min(halb[fam][0]["a"], halb[fam][1]["a"]) < AUSLADUNG_MIN:
        return dict(F, urteil="kein_fuss", form=_formname(fam), familie=fam, grund=f"Ausladung alle Fotos {th['a']:.3f} m, Fotohaelften {halb[fam][0]['a']:.2f}/{halb[fam][1]['a']:.2f} m - "
                    f"mindestens eine unter dem Druckmass {AUSLADUNG_MIN:.3f} m (zu klein oder nicht stabil) - nicht gebaut", profil_unten=[[e["z"], e["r"]] for e in unten[:8]])
    # ---- Formfamilie aus >= 3 Fotos: je Foto Fotokante am Anlauf-Umriss gegen den Zylinder (gleiche Beobachtungen bis zur Oberkante)
    tz = voll["zylinder"]; je = {}
    for b in beob:
        if b["z"] >= z_boden + th["zt"]: continue
        d = b.get("d", _delta(b["az_m"], versatz)); i1 = int(round((r_form(th, b["z"], z_boden) + d - rs[0]) / DR)); i0 = int(round((tz["r0"] + d - rs[0]) / DR))
        if 0 <= i1 < len(rs) and 0 <= i0 < len(rs) and np.isfinite(b["g"][i1]) and np.isfinite(b["g"][i0]): je.setdefault(b["nr"], []).append((b["g"][i1] - b["g"][i0], b["az_m"]))
    bes = {n: v for n, v in je.items() if np.mean([x for x, _ in v]) > FOTO_BESSER}; sch = {n: v for n, v in je.items() if np.mean([x for x, _ in v]) < -FOTO_BESSER}
    sek = sorted({int(a // SEKTOR_GRAD) for v in bes.values() for _, a in v}); F["fotos_urteil"] = dict(besser=len(bes), schlechter=len(sch), gesamt=len(je), sektoren_besser=sek)
    if len(sek) < MIN_SEKTOREN and len(bes) >= MIN_FOTOS:
        return dict(F, urteil="einseitig", form=_formname(fam), familie=fam, grund=f"Anlauf nur aus Sektoren {sek} besser gesehen - kein Drehkoerper belegt, Fleck + Fotoauftrag")
    if len(bes) < MIN_FOTOS or len(bes) <= len(sch):
        return dict(F, urteil="nicht_messbar", form=_formname(fam), familie=fam, grund=f"Fotos uneinig: {len(bes)} sehen den Anlauf besser, {len(sch)} schlechter (von {len(je)}) - nicht gebaut")
    zt = th["zt"]; z_ob = z_boden + zt; nf = {e["z"]: len(e["fotos"]) for e in P}
    hz = [float(z) for z in zs if z_boden <= z < z_ob]; alle_h = [e for e in unten if e["z"] < z_ob]; gem = [e for e in alle_h if e["r"] is not None]
    if len(gem) < ABDECKUNG_MIN * len(alle_h):
        return dict(F, urteil="nicht_messbar", form=_formname(fam), familie=fam, grund=f"Anlaufhoehen nur zu {len(gem)}/{len(alle_h)} gemessen (< {ABDECKUNG_MIN})")
    prof_f = [[round(z, 3), round(r_form(th, z, z_boden), 3), nf.get(round(z, 3), 0)] for z in hz]
    abw = [abs(e["r"] - r_form(th, e["z"], z_boden)) for e in gem]
    aus = float(r_form(th, hz[0], z_boden) - th["r0"]) if hz else 0.0
    zA, zB = halb[fam]
    return dict(F, urteil="fuss", form=_formname(fam), familie=fam, exponent=th["p"], z_unten=round(float(z_boden), 3), z_oben=round(z_ob, 3), profil=prof_f, ausladung=round(aus, 3),
                ausladung_boden=round(th["a"], 3), haelften=dict(A=dict(fotos=sorted(hA), th=zA), B=dict(fotos=sorted(hB), th=zB)),
                hoehen_einig=dict(n=len(gem), median_abw=round(float(np.median(abw)), 3), innerhalb_5cm=round(float(np.mean(np.array(abw) <= 0.05)), 3)),
                merkmal=f"Anlauf {_formname(fam)} (p {th['p']}) Ausladung {aus * 1000 / 87:.1f} mm, Hoehe {zt * 1000 / 87:.1f} mm in H0 (Druckmass {AUSLADUNG_MIN * 1000 / 87:.1f} mm)",
                fotos=sorted(bes), sektoren=sek)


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


def gepaart_kreuz(beob, F, profil_alt):
    """GEPAART und UNABHAENGIG: Anlauf aus Fotohaelfte A gebaut, gewertet auf den Beobachtungen von Haelfte B (und umgekehrt) - der Anlauf wurde an den
    gewerteten Fotos nicht angepasst. -> dict wie gepaart (gewichtet zusammengefasst) oder None."""
    if F.get("urteil") != "fuss" or not F.get("haelften"): return None
    teile = []
    for von, auf in (("A", "B"), ("B", "A")):
        th = F["haelften"][von]["th"]; zb = F["z_boden"]; z_ob = zb + th["zt"]
        if th["a"] <= 0: continue
        Fh = dict(F, r_ref=th["r0"], z_oben=z_ob, profil=[[round(float(z), 3), round(r_form(th, float(z), zb), 3), 0] for z in np.arange(zb + DZ / 2, z_ob, DZ)])
        if not Fh["profil"]: continue
        g = gepaart(beob, Fh, profil_alt, profil_einbauen(profil_alt, Fh), nur=set(F["haelften"][auf]["fotos"]))
        if g and g["n"]: teile.append(g)
    if not teile: return None
    n = sum(t["n"] for t in teile)
    return dict(n=n, **{k: round(sum(t[k] * t["n"] for t in teile) / n, 3) for k in ("kante_alt", "kante_neu", "anteil_neu_besser", "anteil_neu_schlechter")})


def gepaart(beob, F, profil_alt, profil_neu, nur=None):
    """GEPAARTE Messung alt/neu auf DENSELBEN Beobachtungen (Foto x Seite x Hoehe bis zur Fussoberkante): normierte Fotokanten-Staerke am Umriss, den das jeweilige
    Modell dort vorhersagt (Radius relativ zum Schaft wie modell_vergleich). -> dict(n, kante_alt, kante_neu, anteil_neu_besser, anteil_neu_schlechter)."""
    if F.get("urteil") != "fuss": return None
    r0, dr, n = F["r_raster"]; rma, rmn = r_modell_ref(profil_alt, F["z_boden"]), r_modell_ref(profil_neu, F["z_boden"]); a_, n_ = [], []; v = F.get("achse_versatz") or (0.0, 0.0)
    for b in beob:
        if b["z"] > F["z_oben"] or b["z"] < F["z_boden"] or (nur is not None and b["nr"] not in nur): continue
        d = b.get("d", _delta(b.get("az_m", b["az"]), v))
        ia = int(round((F["r_ref"] + r_modell(profil_alt, b["z"]) - rma + d - r0) / dr)); i_n = int(round((F["r_ref"] + r_modell(profil_neu, b["z"]) - rmn + d - r0) / dr))
        if 0 <= ia < n and 0 <= i_n < n and np.isfinite(b["g"][ia]) and np.isfinite(b["g"][i_n]): a_.append(float(b["g"][ia])); n_.append(float(b["g"][i_n]))
    a_, n_ = np.array(a_), np.array(n_)
    return dict(n=int(len(a_)), kante_alt=round(float(a_.mean()), 3) if len(a_) else None, kante_neu=round(float(n_.mean()), 3) if len(a_) else None,
                anteil_neu_besser=round(float((n_ > a_ + 0.05).mean()), 3) if len(a_) else None, anteil_neu_schlechter=round(float((n_ < a_ - 0.05).mean()), 3) if len(a_) else None)


def messen(bilder, A, z_boden, r_s, log=print, verdeckt=None):
    """Kern: bilder = [(I, c, skala, nr[, maske])], proj aus flaeche_ortho; maske = bool wie I (True = Stoerer) oder None (laut gezaehlt). -> (F, prof, beob)."""
    import flaeche_ortho as FO
    zs = np.round(np.arange(z_boden - BODEN_SUCHE + DZ / 2, z_boden + REF_H[1] + 1e-9, DZ), 3); rs = np.round(np.arange(R_SUCHE[0] * r_s, R_SUCHE[1] * r_s + 1e-9, DR), 3)
    beob = []; st = dict(werte_maskiert=0, beob_verworfen=0, fotos_mit_maske=0, fotos_ohne_maske=0, ohne_maske=[])
    for t in bilder:
        I, c, sk, nr = t[:4]; mk = t[4] if len(t) > 4 else None
        if mk is None: st["fotos_ohne_maske"] += 1; st["ohne_maske"].append(nr)
        else: st["fotos_mit_maske"] += 1
        beob += beobachten(I, c, A, zs, rs, FO.projektion, sk, verdeckt, nr, maske=mk, zaehler=st)
    if st["fotos_ohne_maske"]:
        log(f"  STOERMASKE FEHLT fuer {st['fotos_ohne_maske']} von {len(bilder)} Fotos (Fahrraeder/Menschen dort nicht ausgenommen; robuste Abstimmung "
            f"Median/MAD + Kreuzpruefung tragen allein): {st['ohne_maske'][:6]}")
    st["ohne_maske"] = st["ohne_maske"][:40]
    if not beob:
        F = dict(z_boden=round(float(z_boden), 3), r_ref=None, urteil="nicht_messbar", grund="keine Beobachtung", stoerer=st, beobachtungen=0, fotos_gesamt=0,
                 r_raster=[float(rs[0]), float(rs[1] - rs[0]), len(rs)]); log("  Fuss: nicht_messbar (keine Beobachtung)"); return F, [], beob
    S, N = aggregat(beob, zs, rs); versatz, r_ref, _ = achse_anpassen(S, N, zs, rs, z_boden)
    ev = eigenversatz(beob, zs, rs, z_boden, r_ref, versatz) if EIGENVERSATZ else None
    if ev is None:
        for b in beob: b["d"] = _delta(b["az_m"], versatz)
    S, N = aggregat(beob, zs, rs); G, _ = kurven(S, N)                                                # Versatz steckt jetzt je Beobachtung in b['d']
    prof = konsens(beob, zs, rs, G)
    ref = [e["r"] for e in prof if z_boden + REF_H[0] <= e["z"] <= z_boden + REF_H[1] and e["r"] is not None]
    if len(ref) < 3: r_ref = None                                                                       # Bezugsband: >= 3 einige Hoehen, sonst nicht messbar
    F = fuss_bestimmen(prof, z_boden, r_ref, beob, zs, rs, S, N, versatz)
    F.update(achse_versatz=list(versatz), eigenversatz=ev, stoerer=st, beobachtungen=len(beob), fotos_gesamt=len({b["nr"] for b in beob}), r_raster=[float(rs[0]), float(rs[1] - rs[0]), len(rs)])
    mads = [e["mad"] for e in prof if e.get("mad") is not None]; F["streuung_je_hoehe_mad_median"] = round(float(np.median(mads)), 3) if mads else None
    F["einig_anteil"] = round(float(np.sum([e["n_einig"] for e in prof]) / max(1, np.sum([e["n_obs"] for e in prof]))), 3)
    log(f"  Fuss: {F['urteil']} r_ref {F.get('r_ref')} Achsversatz {versatz} " + (F.get("merkmal", "") if F["urteil"] == "fuss" else str(F.get("grund"))))
    return F, prof, beob


def bau_tor(gp, gk):
    """Gebaut wird nur, wenn die GEPAARTE Messung (Fotokante am Modellumriss, alt/neu auf denselben Beobachtungen) klar besser ist - auf allen Beobachtungen UND
    in der Kreuzpruefung (Anlauf aus der anderen Fotohaelfte): Gewinn >= GEPAART_GEWINN_MIN und Anteil besser > Anteil schlechter + GEPAART_VORSPRUNG. -> (ok, grund)."""
    for name, g in (("gepaart", gp), ("kreuz", gk)):
        if not g or not g.get("n"): return False, f"{name}: keine Beobachtungen"
        gew = g["kante_neu"] - g["kante_alt"]; vs = g["anteil_neu_besser"] - g["anteil_neu_schlechter"]
        if gew < GEPAART_GEWINN_MIN or vs <= GEPAART_VORSPRUNG:
            return False, f"{name}: Gewinn {gew:+.3f} (>= {GEPAART_GEWINN_MIN}), besser-schlechter {vs:+.3f} (> {GEPAART_VORSPRUNG}) nicht erfuellt"
    return True, f"gepaart {gp['kante_alt']}->{gp['kante_neu']} ({gp['anteil_neu_besser']}/{gp['anteil_neu_schlechter']}), kreuz {gk['kante_alt']}->{gk['kante_neu']} ({gk['anteil_neu_besser']}/{gk['anteil_neu_schlechter']})"


def stoermasken_ordner(od):
    """Rohmasken der Kettenstufe 'stoermaske' (tools/foto_stoermaske.py, Rahmen Originalfoto, 255 = benutzen). None ohne Ordner."""
    try:
        import foto_stoermaske as FSM; d = os.path.join(FSM.CACHE, os.path.basename(od), FSM.ROH)
    except Exception: return None
    return d if os.path.isdir(d) else None


def stoermaske(md, nr, shape):
    """Stoerer-Feld (True = Stoerer) in der Groesse des Arbeitsbilds oder None, wenn fuer das Foto keine Maske existiert (laut gezaehlt in messen)."""
    import cv2
    p = os.path.join(md, nr + ".png") if md else None
    if not p or not os.path.exists(p): return None
    m = cv2.imread(p, 0)
    return None if m is None else cv2.resize(m, (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST) < 128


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
        bilder = []; md = stoermasken_ordner(od)
        for rpx, az, nr, c, pf in wahl:
            im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
            if im is None: continue
            I, sk = bild_vorbereiten(im, c, rpx); bilder.append((I, c, sk, nr, stoermaske(md, nr, I.shape)))
        F, prof, beob = messen(bilder, A, z_boden, r_s, verdeckt=verdeckt)
        F["roh"] = [[b["nr"], b["seite"], b["z"], b["r_best"], round(b["az"], 1), round(b["roh_max"], 1)] for b in beob if b["z"] < z_boden + FUSS_H]   # Nachrechnung ohne Fotos
        F["profil_hoehen"] = prof; zl = modell_vergleich(F, H["profil"], H.get("id", "")); F["meldungen"] = zl; zeilen += zl
        if F["urteil"] != "fuss" and F.get("formwahl"):                                                 # nicht gebaut: bester Kandidat trotzdem gepaart (Bericht, kein Bau)
            vw = F["formwahl"]["voll"]; fk = max((f for f in vw if f != "zylinder"), key=lambda f: vw[f]["score"]); th = vw[fk]
            if th["a"] > 0:
                Fk = dict(F, urteil="fuss", z_unten=F["z_boden"], r_ref=th["r0"], z_oben=F["z_boden"] + th["zt"],
                          profil=[[round(float(z), 3), round(r_form(th, float(z), F["z_boden"]), 3), 0] for z in np.arange(F["z_boden"] + DZ / 2, F["z_boden"] + th["zt"], DZ)])
                F["kandidat"] = dict(form=_formname(fk), familie=fk, th=th, gepaart=gepaart(beob, Fk, H["profil"], profil_einbauen(H["profil"], Fk)))
                F["meldungen"] = zl = zl + [f"FUSS_KANDIDAT {H.get('id', '')} {_formname(fk)} Ausladung {th['a']:.2f} m bis z {th['zt']:.1f} NICHT gebaut ({F['urteil']}: "
                                            f"{str(F.get('grund'))[:160]}); gepaart {F['kandidat']['gepaart']}"]
                zeilen.append(zl[-1])
        for z_ in zl: print(z_, flush=True)
        H["fuss"] = {k: v for k, v in F.items()}; alle[H.get("id")] = H["fuss"]
        if F["urteil"] in ("nicht_messbar", "einseitig"): rc = max(rc if rc != 3 else 0, 4)
        elif any(z_.startswith("FUSS_FEHLT") for z_ in zl) and not a.uebernehmen: rc = 5 if rc in (0, 3) else rc
        else: rc = 0 if rc == 3 else rc
        if F["urteil"] == "fuss" and zl:
            neu = profil_einbauen(H["profil"], F); gp = gepaart(beob, F, H["profil"], neu); gk = gepaart_kreuz(beob, F, H["profil"]); ok_, warum = bau_tor(gp, gk)
            H["fuss"].update(gepaart=gp, gepaart_kreuz=gk, bau_tor=dict(ok=ok_, grund=warum))
            print(f"  GEPAART alt/neu (Fotokante am Modellumriss, gleiche Beobachtungen): {gp}\n  GEPAART KREUZ (Anlauf aus der anderen Fotohaelfte): {gk}\n  BAU-TOR: {'ja' if ok_ else 'nein'} - {warum}", flush=True)
            if a.uebernehmen and ok_:
                H["profil_vor_fuss"] = H["profil"]; H["profil"] = neu; print(f"  -> Fuss ins Drehprofil uebernommen ({len(F['profil'])} Hoehen, Form {F.get('form')})")
            elif a.uebernehmen: print(f"  -> NICHT gebaut (Bau-Tor): {warum}; Fotoauftrag Treppenturm-Fuss (nah, waagrecht, ohne Fahrraeder)")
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
    for t_ in bilder:
        I, c, sk, nr = t_[:4]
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
