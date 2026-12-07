#!/usr/bin/env python3
"""kante_signiert.py - VORZEICHENBEHAFTETER KANTENABSTAND Modellsilhouette -> Fotokante je Bauteil und Foto (29.11.2026, Groessen-Tor).

Anlass (Nutzer 29.11. 20:05, Vektor-Uhr der Kette: roemische Ziffern zu klein, Zeiger reichen nicht bis in den Ring; "Das muss generell gelten fuer alle
Formen. Im V3-Bau war es perfekt"): Foto-F1/Praezision/Recall sind VORZEICHENLOS - ein Teil, das rundum 5 cm zu klein ist, hat fast dieselbe F1 wie eins,
das 5 cm zu gross ist (beide Kanten liegen innerhalb der Toleranz 0,14 m). Ein systematischer Schrumpf- oder Bläh-Bias der Kette bleibt so unsichtbar.

VORZEICHEN (fest, ueberall gleich): d = Lage der MODELLkante minus Lage der FOTOkante entlang der AUSSEN-Normalen der Modellsilhouette.
  d > 0  Modellkante liegt AUSSERHALB der Fotokante = Modell ZU GROSS
  d < 0  Modellkante liegt INNERHALB der Fotokante  = Modell ZU KLEIN (Schrumpf)
Einheit px (Foto) und m (d_px x Teiltiefe / f).

VERFAHREN je Teil und Foto (rein numpy/cv2, der Aufrufer liefert die Render):
 1. silhouette_rand: Randpixel des sichtbaren Teils, deren 4-Nachbar NICHT zum Teil gehoert UND dort nichts naeher als das Teil liegt (Hintergrund oder
    weiter hinten liegende Flaeche) = echte Aussenkante. Verdeckungsraender (Nachbar liegt VOR dem Teil) zaehlen nicht - dort ist die Fotokante die des Verdeckers.
    Aussennormale aus der geglaetteten Teilmaske. Modellkante = Pixelmitte + 0,5 x max(|nx|,|ny|) px nach aussen (Pixel i deckt [i-0,5, i+0,5], render_kern).
 2. profil_versatz: Grauwertprofil entlang der Normalen (+-R px, R aus R_M Metern ueber die Teiltiefe), Fotokante = Ort des STAERKSTEN Gradienten
    (Unterpixel per Parabel). Kein "naechste Canny-Kante": Steinfugen INNEN wuerden die Suche systematisch nach innen ziehen (Schrumpf-Messfehler).
    Profil ohne klare Kante (Spitze < PEAK_K x Median des Profils oder < GRAD_MIN) oder Spitze am Fensterrand = verworfen.
 3. zusammenfassen: Median/MAD/Quartile von d (px und m), Anteil gefundener Kanten, Schaerfe (Laplace-Varianz im Teilbereich) und px je m fuer die Fotowahl.

Konstanten im Register tools/schwellen_register.json (R_M, PEAK_K, GRAD_MIN, MAX_RAND, TIEFE_ABS/TIEFE_REL).
Verwandt: tools/teil_fotoform.py (ruft messen() je Teil und Foto, Feld 'groesse'), tools/groesse_bauteile.py (Groessen-Tor: Mehrheit/MAD ueber gute Fotos),
tools/kanten_richtung.py (03.11.: Kantenversatz dx/dy je Bauteil aus Kostenkarten - vorzeichenbehaftet, aber ohne Aussen/Innen und ueber die geglaetteten
Fotokanten; Befund damals ~-0,5 px Pixelkonventions-Offset - hier durch Schritt 1 korrigiert).
Test: tools/test_groesse_bauteile.py (synthetisch: Scheibe r gegen Foto r+2 px -> d = -2 px, Steinfugen innen verschieben nichts).
"""
import os
import numpy as np
import cv2

R_M = 0.15        # Suchfenster +- 0,15 m um die Modellkante (= Foto-F1-Toleranz 0,4 x 0,35 m = 0,14 m; groesserer Versatz ist ohnehin ein Formfehler)
R_PX_MIN = 3      # mindestens +-3 px (ferne Fotos), hoechstens R_PX_MAX
R_PX_MAX = 40
PEAK_K = 2.0      # Spitze des Gradientenprofils >= 2 x Median des Profils (sonst keine klare Kante, z. B. Wand gleicher Farbe hinter dem Teil)
GRAD_MIN = 4.0    # ... und >= 4 Grauwerte/px (Rauschen jpg ~1-2)
MAX_RAND = 4000   # hoechstens so viele Randpunkte je Teil und Foto (gleichmaessig ausgeduennt)
TIEFE_ABS = 0.02  # Nachbar gilt als 'dahinter', wenn seine Tiefe > Teiltiefe + max(2 cm, 0,2 % der Tiefe) (Relief-Ziffern 1-2 cm vor der Wand zaehlen)
TIEFE_REL = 0.002
SCHRITT = 0.25    # Abtastschritt im Profil [px]
INNEN = True      # 29.11.: innere Tiefenkanten mitmessen (rand_punkte)
FORM_N_MIN = 40   # mindestens 40 gefundene Aussenrandpunkte fuer den Formverlauf (3 Parameter, robust gegen einzelne Fehlkanten)


def silhouette_rand(teil_fin, teil_vis, teil_d, modell_d, tiefe_abs=TIEFE_ABS, tiefe_rel=TIEFE_REL):
    """Nur Aussenrand (wie bis 29.11. 23:00); innere Tiefenkanten: rand_punkte(..., innen=True).
    """
    ys, xs, ny, nx, _ = rand_punkte(teil_fin, teil_vis, teil_d, modell_d, tiefe_abs, tiefe_rel, innen=False)
    return ys, xs, ny, nx


RAND_RAHMEN = 8   # 03.12.2026 Ausschnitt um das Teil: Gauss sigma 1,5 liest +-6 px, Knick 2 px -> 8 px reichen (Ergebnis bitgleich, test_kante_gpu)
RAND_AUSSCHNITT = os.environ.get("RCPARK_RAND_AUSSCHNITT", "an")   # aus = ganze Karte wie bis 03.12. (Vergleich)


def rand_punkte(teil_fin, teil_vis, teil_d, modell_d, tiefe_abs=TIEFE_ABS, tiefe_rel=TIEFE_REL, innen=True, knick=False):
    """03.12.2026 LAUFZEIT (Profil Synthetik-Schleife: 36 % der Zeit, 117 ms je Aufruf auf der ganzen 1600 x 1200-Karte, das Teil bedeckt oft < 5 %):
    rechnet nur im Rechteck um teil_fin|teil_vis + RAND_RAHMEN px. Alle Schritte sind lokal (4-Nachbarn, Knick 2 px, Gauss +-6 px), ausserhalb des
    Rechtecks ist fin/vis/VY/VX null -> dieselben Punkte in derselben Reihenfolge; Bildrandregel bleibt am echten Bildrand. Ein Ausschnitt-Rand, der
    kein Bildrand ist, liegt >= RAND_RAHMEN px vom Teil entfernt. RCPARK_RAND_AUSSCHNITT=aus = ganze Karte."""
    H, W = teil_fin.shape
    if RAND_AUSSCHNITT != "aus":
        m = teil_fin.astype(bool) | teil_vis.astype(bool)
        zr, sr = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
        if len(zr):
            y0, y1 = max(0, zr[0] - RAND_RAHMEN), min(H, zr[-1] + 1 + RAND_RAHMEN); x0, x1 = max(0, sr[0] - RAND_RAHMEN), min(W, sr[-1] + 1 + RAND_RAHMEN)
            if (y1 - y0) * (x1 - x0) < 0.8 * H * W:
                b = (slice(y0, y1), slice(x0, x1))
                ys, xs, ny, nx, ii = _rand_punkte_karte(teil_fin[b], teil_vis[b], teil_d[b], modell_d[b], tiefe_abs, tiefe_rel, innen, knick)
                return ys + y0, xs + x0, ny, nx, ii
    return _rand_punkte_karte(teil_fin, teil_vis, teil_d, modell_d, tiefe_abs, tiefe_rel, innen, knick)


RAND_GPU_MIN_PX = int(os.environ.get('RCPARK_RAND_GPU_MIN_PX', '100000'))   # 07.12.2026: kleinere Ausschnitte bleiben auf der CPU (Startkosten je Kernaufruf; Messung tools/test_rand_gpu.py)


def _rand_gpu_an():
    """GPU-Weg fuer rand_punkte: Schalter RCPARK_GPU_MESSUNG (an = Standard, wie die Profile) und CUDA vorhanden; 07.12.2026 WEICHE: GPU nur, wenn sofort
    frei (kante_gpu.geraet_flexibel, Schalter RCPARK_RAND_GPU=gpu|cpu|auto), sonst CPU-Weg (bitgleich)."""
    if GPU_MESSUNG == 'aus': return False
    import kante_gpu as KG
    return KG.geraet_flexibel("rand_punkte", "RCPARK_RAND_GPU") is not None


def _rand_masken_cpu(fin, vis, teil_d, modell_d, tiefe_abs, tiefe_rel, innen, knick):
    """4-Nachbar-Schleife von _rand_punkte_karte (CPU-Weg, bis 07.12. inline) -> (rand, rin, rk, VY, VX); GPU-Gegenstueck kante_gpu.rand_masken_kern."""
    H, W = fin.shape
    md = np.where(np.isfinite(modell_d), modell_d, np.inf).astype(np.float64); td = np.where(np.isfinite(teil_d), teil_d, np.inf).astype(np.float64)
    rand = np.zeros((H, W), bool); rin = np.zeros((H, W), bool); VY = np.zeros((H, W), np.float32); VX = np.zeros((H, W), np.float32)
    tdp = np.pad(td, 1, constant_values=np.inf); rk = np.zeros((H, W), bool)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        ys0, ys1 = max(0, -dy), H - max(0, dy); xs0, xs1 = max(0, -dx), W - max(0, dx)
        p = (slice(ys0, ys1), slice(xs0, xs1)); q = (slice(ys0 + dy, ys1 + dy), slice(xs0 + dx, xs1 + dx))
        dp = td[p]; dq = md[q]
        # 02.12.2026 STEILE FLAECHE (Synthetik L1/G1: Laibung/Gewaendeseite fast von der Seite gesehen = 5-12 cm Tiefe je Pixel -> jede Nachbarflaeche galt als
        # 'dahinter', Scheinkante, falsches 'zu klein' -1,4/-3,4 cm am RICHTIGEN Modell): Bezug = eigene Flaeche einen Pixel weiter fortgesetzt (Steigung aus dem
        # Gegennachbarn im Teil), nur wenn die Flaeche nach hinten laeuft (Bezug nie kleiner als bisher -> keine neuen Kanten, nur Scheinkanten weg)
        do = tdp[1 - dy + ys0: 1 - dy + ys1, 1 - dx + xs0: 1 - dx + xs1]
        bezug = dp + np.maximum(np.where(np.isfinite(do) & np.isfinite(dp), dp - do, 0.0), 0.0)
        hinten = ~np.isfinite(dq) | (dq > bezug + np.maximum(tiefe_abs, tiefe_rel * np.where(np.isfinite(dp), dp, 0)))
        rand[p] |= vis[p] & ~fin[q] & hinten
        if knick:   # 02.12.2026 KNICKKANTE (nur auf Wunsch, Synthetik L1 Laibungstiefe): Grenze zu einem ANDEREN Teil ohne Tiefensprung (Glas->Laibung);
                    # Verdecker davor zaehlt weiterhin nicht. Fotokante = Helligkeitswechsel durch Schattierung/Farbe; ohne Kontrast kein Urteil.
            tol = np.maximum(tiefe_abs, tiefe_rel * np.where(np.isfinite(dp), dp, 0))
            mdp = np.pad(md, 2, constant_values=np.inf); q2 = mdp[2 + 2 * dy + ys0: 2 + 2 * dy + ys1, 2 + 2 * dx + xs0: 2 + 2 * dx + xs1]
            steig_q = np.where(np.isfinite(q2) & np.isfinite(dq), np.abs(q2 - dq), 0.0)        # steile Nachbarflaeche (Laibung schraeg): Kontakt liegt zwischen den Pixelmitten
            rk[p] |= vis[p] & ~vis[q] & np.isfinite(dq) & ~hinten & (dq >= dp - tol - steig_q)   # Nachbar = anderes Teil in gleicher Tiefe (Kontaktkante)
        if innen:
            st = vis[p] & fin[q] & np.isfinite(dq) & hinten; rin[p] |= st; VY[p] += st * dy; VX[p] += st * dx
    return rand, rin, rk, VY, VX


def _rand_punkte_karte(teil_fin, teil_vis, teil_d, modell_d, tiefe_abs=TIEFE_ABS, tiefe_rel=TIEFE_REL, innen=True, knick=False):
    """29.11.2026 (Coordinator: RICHTUNG AUCH FUER INNERE KANTEN): wie silhouette_rand, zusaetzlich INNERE Tiefenkanten des Teils - Nachbar gehoert zum Teil,
    liegt aber um mehr als die Tiefenschwelle weiter hinten (Ziffer/Zeiger vor dem Zifferblatt, Konsole vor der Wand, Kasten vor dem Dach). Normale dort =
    geglaettete Richtung zum tieferen Nachbarn (die naehere Flaeche ist 'das Teil', + = Modell ragt weiter als das Foto). Knickkanten ohne Tiefensprung
    haben keine definierte Richtung und zaehlen nicht. -> (ys, xs, ny, nx, ist_innen).
    Aussenrand des sichtbaren Teils mit Aussennormale (Bildkoordinaten des uebergebenen Ausschnitts).
    teil_fin: Teil hat Flaeche (bool), teil_vis: davon sichtbar (nicht verdeckt), teil_d: Tiefe des Teils (inf leer), modell_d: Tiefe des ganzen Modells."""
    H, W = teil_fin.shape
    vis = teil_vis.astype(bool); fin = teil_fin.astype(bool)
    rand = rin = rk = VY = VX = None
    if H * W >= RAND_GPU_MIN_PX and _rand_gpu_an():                                  # 07.12.2026: 4-Nachbar-Schleife auf der GPU (bitgleich, kante_gpu.rand_masken_kern)
        try:
            import kante_gpu as KG
            rand, rin, rk, VY, VX = KG.rand_masken_kern(KG.geraet(), teil_fin, teil_vis, teil_d, modell_d, tiefe_abs, tiefe_rel, innen, knick)
        except Exception as ex:                                                       # OOM/Treiber: laut, CPU-Weg (gleiches Ergebnis)
            print(f'  WARNUNG kante_signiert.rand_punkte GPU ({type(ex).__name__}: {str(ex)[:80]}) - CPU-Weg', flush=True); rand = None
    if rand is None: rand, rin, rk, VY, VX = _rand_masken_cpu(fin, vis, teil_d, modell_d, tiefe_abs, tiefe_rel, innen, knick)
    rin &= ~rand
    for R_ in (rand, rin): R_[0, :] = R_[-1, :] = False; R_[:, 0] = R_[:, -1] = False   # Bildrand: Kante ausserhalb unbekannt
    rk &= ~rand; rk[0, :] = rk[-1, :] = False; rk[:, 0] = rk[:, -1] = False
    ys, xs = np.nonzero(rand)
    g = cv2.GaussianBlur(fin.astype(np.float32), (0, 0), 1.5)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    ny, nx = -gy[ys, xs], -gx[ys, xs]
    if rk.any():                                                                  # Knickkanten: Normale aus der SICHTBAREN Teilflaeche (fin laeuft hinter dem Nachbarn weiter)
        yk, xk = np.nonzero(rk); gv = cv2.GaussianBlur(vis.astype(np.float32), (0, 0), 1.5)
        gyv = cv2.Sobel(gv, cv2.CV_32F, 0, 1, ksize=3); gxv = cv2.Sobel(gv, cv2.CV_32F, 1, 0, ksize=3)
        ys = np.concatenate([ys, yk]); xs = np.concatenate([xs, xk]); ny = np.concatenate([ny, -gyv[yk, xk]]); nx = np.concatenate([nx, -gxv[yk, xk]])
    yi, xi = np.nonzero(rin)
    if len(yi):
        vy = cv2.GaussianBlur(VY, (0, 0), 1.5); vx = cv2.GaussianBlur(VX, (0, 0), 1.5)
        ys = np.concatenate([ys, yi]); xs = np.concatenate([xs, xi]); ny = np.concatenate([ny, vy[yi, xi]]); nx = np.concatenate([nx, vx[yi, xi]])
    ist_i = np.arange(len(ys)) >= len(ys) - len(yi)
    nn = np.hypot(ny, nx); ok = nn > 1e-6
    if not ok.any(): return ys[:0], xs[:0], np.zeros(0), np.zeros(0), np.zeros(0, bool)
    return ys[ok], xs[ok], ny[ok] / nn[ok], nx[ok] / nn[ok], ist_i[ok]


def _gueltig(t, grenze):
    """grenze = (lim_innen, lim_aussen) [px] je Punkt oder None -> Maske (n, len(t)) der erlaubten Profilstellen."""
    if grenze is None: return None
    gi, ga = (np.asarray(g, np.float32)[:, None] for g in grenze)
    return (t[None, :] >= -gi) & (t[None, :] <= ga)


GPU_MESSUNG = os.environ.get("RCPARK_GPU_MESSUNG", "an")   # 03.12.2026: Profile (Randpunkte x Profilstellen) auf der GPU (tools/kante_gpu.py, bitgleich)
# (Hinweis fuer schnelltest: Aufrufer nutzen damit torch.cuda - GPU-Pruefung, laeuft nicht gleichzeitig mit anderen; CUDA_VISIBLE_DEVICES= = CPU-Weg)


def _gpu_kontext(gray, modell_d, teil_fin):
    """kante_gpu.Kontext oder None (RCPARK_GPU_MESSUNG=aus, kein torch/CUDA)."""
    if GPU_MESSUNG == "aus": return None
    if GPU_MESSUNG != "an": raise ValueError(f"RCPARK_GPU_MESSUNG={GPU_MESSUNG!r} - erlaubt: an, aus")
    import kante_gpu as KG
    dev = KG.geraet()
    return None if dev is None else KG.Kontext(gray, modell_d, teil_fin, dev)


def _profil_auswertung(r, t, schritt, peak_k, grad_min, mit_grenze):
    """Auswertung je Punkt aus dem GPU-Kern (kante_gpu.profil_kern) - dieselben Formeln wie der CPU-Weg in profil_versatz/profil_signiert."""
    n = len(r["k"]); k, pk, med = r["k"], r["pk"], r["med"]
    rand_ok = np.ones(n, bool) if not mit_grenze else (r["V_km1"] & r["V_kp1"])
    ok = (pk >= grad_min) & (pk >= peak_k * np.maximum(med, 1e-6)) & (k > 0) & (k < len(t) - 1) & r["fin"] & rand_ok
    kk = np.clip(k, 1, len(t) - 2); a, b, c = r["a"], r["b"], r["c"]
    den = a - 2 * b + c; sub = np.divide(0.5 * (a - c), den, out=np.zeros_like(den), where=np.abs(den) > 1e-9); sub = np.clip(sub, -0.5, 0.5)
    return (-(t[kk] + sub * schritt)).astype(np.float64), ok


def profil_versatz(gray, ys, xs, ny, nx, r_px, peak_k=PEAK_K, grad_min=GRAD_MIN, schritt=SCHRITT, grenze=None, eindeutig=None, kx=None):
    """-> (d_px, ok): d = Modellkante - Fotokante entlang der Aussennormalen [px] je Randpunkt (siehe Kopf), ok = klare Kante gefunden.
    grenze (02.12.2026, modell_grenzen): Suche nur bis zur Haelfte des Abstands zur naechsten ANDEREN Modellkante (Fotokante gehoert zur naechsten Modellkante).
    eindeutig (03.12.2026, grob-dann-fein): Linienbreite [px] - Spruenge mit gegenlaeufigem Partner naeher als das zaehlen nicht (Fuge/Linie, keine Teilkante).
    kx (03.12.2026): kante_gpu.Kontext -> Profil-Kern auf der GPU (bitgleich), sonst CPU."""
    n = len(ys)
    if not n: return np.zeros(0), np.zeros(0, bool)
    t = np.arange(-r_px, r_px + 1e-9, schritt, dtype=np.float32)
    if kx is not None:
        import kante_gpu as KG
        r = KG.profil_kern(kx, ys, xs, ny, nx, t, schritt, peak_k, grenze=grenze, eindeutig=eindeutig)
        return _profil_auswertung(r, t, schritt, peak_k, grad_min, grenze is not None)
    off = 0.5 * np.maximum(np.abs(nx), np.abs(ny)).astype(np.float32)            # Pixelmitte -> Modellkante (Pixel deckt [i-0,5, i+0,5])
    tt = t[None, :] + off[:, None]                                               # Profil um die MODELLkante
    mx = (xs[:, None] + nx[:, None] * tt).astype(np.float32); my = (ys[:, None] + ny[:, None] * tt).astype(np.float32)
    g = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 0.8)
    P = cv2.remap(g, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)
    Gs = np.gradient(P, schritt, axis=1); D = np.abs(Gs)
    D[~np.isfinite(D)] = 0.0
    V = _gueltig(t, grenze)
    if V is not None:
        med = np.nanmedian(np.where(V, D, np.nan), axis=1); D = np.where(V, D, 0.0)
    else:
        med = np.median(D, axis=1)
    Dk = D
    if eindeutig:
        # 03.12.2026 GROB-DANN-FEIN (grob_richtung): im weiten Fenster liegen Fugen/Lagerfugen/duenne Linien (Synthetik EIN MATERIAL: am RICHTIGEN Modell
        # fand die staerkste Kante 0,25-0,3 m innen eine Lagerfuge -> 'zu gross' in 4-5 von 8 Zonen). (1) LINIE = Sprung mit gegenlaeufigem Partner
        # (>= 1/peak_k so stark) naeher als eindeutig = linie_px (Druck-Mindestmass: schmaler ist kein baubares Teil, sondern Fuge/Kabel/Zeiger) - zaehlt
        # nicht; gesucht wird die staerkste verbleibende Spitze. (Verhaeltnistest 'Spitze >= 2 x zweitstaerkste' statt Linienregel geprueft und verworfen:
        # in Mauerwerk-Textur ist die Teilkante selten doppelt so stark wie die Steinkanten -> Kontrastwelt 0,3 m 1/6, mit Linienregel allein 11/12.)
        lin_px = float(eindeutig)
        Gs = np.where(np.isfinite(Gs), Gs, 0.0); sg = np.sign(Gs)
        lok = (D >= np.roll(D, 1, 1)) & (D >= np.roll(D, -1, 1)) & (D > 0); lok[:, 0] = lok[:, -1] = False
        linie = np.zeros_like(lok)
        for s in range(1, max(1, int(round(lin_px / schritt))) + 1):
            if s >= lok.shape[1]: break
            p = lok[:, s:] & lok[:, :-s] & (sg[:, s:] == -sg[:, :-s])
            linie[:, :-s] |= p & (peak_k * D[:, s:] >= D[:, :-s]); linie[:, s:] |= p & (peak_k * D[:, :-s] >= D[:, s:])
        Dk = np.where(lok & ~linie, D, 0.0)
    k = np.argmax(Dk, axis=1); pk = Dk[np.arange(n), k]
    rand_ok = np.ones(n, bool) if V is None else (V[np.arange(n), np.clip(k - 1, 0, len(t) - 1)] & V[np.arange(n), np.clip(k + 1, 0, len(t) - 1)])
    ok = (pk >= grad_min) & (pk >= peak_k * np.maximum(med, 1e-6)) & (k > 0) & (k < len(t) - 1) & np.isfinite(P).all(1) & rand_ok
    kk = np.clip(k, 1, len(t) - 2); a, b, c = D[np.arange(n), kk - 1], D[np.arange(n), kk], D[np.arange(n), kk + 1]
    den = a - 2 * b + c; sub = np.divide(0.5 * (a - c), den, out=np.zeros_like(den), where=np.abs(den) > 1e-9); sub = np.clip(sub, -0.5, 0.5)
    t_foto = t[kk] + sub * schritt                                               # Fotokante relativ zur Modellkante (+ = aussen)
    return (-t_foto).astype(np.float64), ok                                      # d = Modell - Foto


def formprofil(ys, xs, d, n_min=FORM_N_MIN):
    """29.11.2026 FORMFAMILIE (Coordinator: Kegel gegen Haube liegt im Abstand unter dem Druckmass, das Auge sieht die Kruemmung): Verlauf von d entlang der
    Aussenkante. t = Lage auf der Hauptachse der Randpunkte (PCA, auf [-1, 1]); Fit d = a + b t + c t^2 (kleinste Quadrate). c [px] = Kruemmungsanteil des
    Abstands: c < 0 = Modell in der Mitte weiter aussen als an den Enden RELATIV zum Foto (Foto schlanker/geradliniger), c > 0 = Foto baucht in der Mitte
    staerker aus als das Modell (Haube im Foto, Kegel im Modell). Gerade Versatz (a) und Neigung (b) zaehlen hier nicht. -> dict(form_c_px, form_c_se) oder {}."""
    if len(d) < n_min: return {}
    P = np.stack([xs, ys], 1).astype(np.float64); P -= P.mean(0)
    w, V = np.linalg.eigh(P.T @ P); t = P @ V[:, -1]; s_ = np.abs(t).max()
    if s_ < 3: return {}
    t = t / s_; A = np.stack([np.ones_like(t), t, t * t], 1)
    co, res, rk, _ = np.linalg.lstsq(A, d, rcond=None)
    if rk < 3: return {}
    r = d - A @ co; s2 = float(r @ r) / max(1, len(d) - 3); C = np.linalg.pinv(A.T @ A) * s2
    return dict(form_c_px=round(float(co[2]), 3), form_c_se=round(float(np.sqrt(max(C[2, 2], 0.0))), 3))


FORM_SEKTOR_GRAD = 45.0   # 30.11.: Kantenstueck = gleiche MODELL-Normalenrichtung (8 Sektoren) und raeumlich zusammenhaengend


def form_segmente(ys, xs, ny, nx, d, shape, n_min=FORM_N_MIN, sektor=FORM_SEKTOR_GRAD):
    """30.11.2026 FORM GEPAART JE KANTENSTUECK (Coordinator Runde 3; Pruefsatz Runde 2: der Fit ueber den ganzen Umriss war nicht trennscharf -
    V3-Tuermchendach c +0,127 m, weil ein Umriss aus zwei Dachseiten ein Dach-'V' im Abstand ergibt, wenn nur die Spitze versetzt ist).
    Je Kantenstueck (gleiche Modell-Normale +-sektor/2, zusammenhaengend) ist d = Modellkante - Fotokante an DENSELBEN Kantenpunkten; formprofil(Stueck)
    misst also Modell-Kruemmung minus Foto-Kruemmung (gerades Modell-Stueck + gewoelbtes Foto = Kegel gegen Haube). Ergebnis: n-gewichtetes Mittel
    der Stuecke (Vorzeichen je Stueck auf die Aussennormale bezogen, daher vergleichbar). -> dict(form_c_px, form_c_se, form_n_stuecke) oder {}."""
    if len(d) < n_min: return {}
    ang = np.degrees(np.arctan2(ny, nx)); sek = np.floor((ang + 180.0) / sektor).astype(int) % int(round(360.0 / sektor))
    H, W = shape; cs, ws, ss = [], [], []
    for s_ in np.unique(sek):
        i_ = np.flatnonzero(sek == s_)
        if len(i_) < n_min: continue
        M_ = np.zeros((H, W), np.uint8); M_[ys[i_], xs[i_]] = 1
        nlab, L = cv2.connectedComponents(cv2.dilate(M_, np.ones((5, 5), np.uint8)))
        lab = L[ys[i_], xs[i_]]
        for l_ in range(1, nlab):
            j_ = i_[lab == l_]
            if len(j_) < n_min: continue
            fp = formprofil(ys[j_], xs[j_], d[j_], n_min=n_min)
            if fp: cs.append(fp["form_c_px"]); ws.append(len(j_)); ss.append(fp["form_c_se"])
    if not cs: return {}
    w = np.array(ws, float); c = float(np.sum(w * np.array(cs)) / w.sum()); se = float(np.sqrt(np.sum((w / w.sum()) ** 2 * np.array(ss) ** 2)))
    return dict(form_c_px=round(c, 3), form_c_se=round(se, 3), form_n_stuecke=len(cs))


def bild(im, P, d_med=None, schritt=12, skala=4.0):
    """Pruefbild (BGR): Modellkante gruen, je schritt-tem Randpunkt ein Pfeil Modellkante -> Fotokante (x skala verlaengert, rot = Fotokante AUSSEN = Modell zu klein,
    blau = Fotokante INNEN = Modell zu gross); Ausschnitt um das Teil."""
    out = im.copy() if im.ndim == 3 else cv2.cvtColor(im.astype(np.uint8), cv2.COLOR_GRAY2BGR)
    ys, xs, ny, nx, d, ok = (P[k] for k in ("ys", "xs", "ny", "nx", "d", "ok"))
    for y, x in zip(ys, xs): out[y, x] = (0, 255, 0)
    for i in range(0, len(ys), schritt):
        if not ok[i]: continue
        t = -d[i]; p0 = (int(round(xs[i])), int(round(ys[i]))); p1 = (int(round(xs[i] + nx[i] * t * skala)), int(round(ys[i] + ny[i] * t * skala)))
        cv2.arrowedLine(out, p0, p1, (0, 0, 255) if t > 0 else (255, 120, 0), 1, tipLength=0.3)
    y0, y1, x0, x1 = max(0, ys.min() - 30), min(out.shape[0], ys.max() + 30), max(0, xs.min() - 30), min(out.shape[1], xs.max() + 30)
    out = out[y0:y1, x0:x1].copy()
    if d_med is not None: cv2.putText(out, f"d {d_med:+.1f} px (- = Modell zu klein)", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def schaerfe(gray, maske):
    """Laplace-Varianz im Teilbereich (Fotowahl 'scharf'); None, wenn zu wenig Pixel."""
    if maske.sum() < 50: return None
    L = cv2.Laplacian(gray.astype(np.float32), cv2.CV_32F, ksize=3)
    return float(L[maske].var())


JE_RICHTUNG_MIN = 20   # Randpunkte je Kantenrichtung, sonst kein Urteil (keine Zahl ohne Beleg)


STREIFEN_ANTEIL_MAX = 0.3   # Anteil Randpunkte je Richtung mit zweiter, gegenlaeufiger Sprungstelle im Fenster -> kein Urteil (gemalte Fuge/Schlitz)
STREIFEN_MIN_ABST_PX = 3.0  # Mindestabstand beider Sprungstellen [px] (kuerzer = dieselbe Kante, Unschaerfe)


KNICK_REL = 0.3   # 02.12.2026: Knick im Modell = Tiefensteigung aendert sich um > 0,3 x Meter je Pixel je Pixel (Flaechen > ~17 Grad gegeneinander)
ERKL_PX = 2.0     # Fotosprung gilt als vom Modell erklaert, wenn eine Modell-Unstetigkeit naeher als 2 px liegt


def modell_sprung(modell_d, teil_fin, ys, xs, ny, nx, tt, m_px, schritt=SCHRITT, tiefe_abs=TIEFE_ABS, breit=True):
    """02.12.2026 (Synthetik G1, Gewaende: Front + Seitenflaeche verschieden hell = zweiter gegenlaeufiger Sprung): je Profilstelle True, wenn das MODELL
    dort (+-ERKL_PX) eine Unstetigkeit hat - Tiefensprung, Knick (Steigungswechsel > KNICK_REL x m_px) oder Teilgrenze. Solche Fotospruenge erklaert
    das Modell selbst; nur unerklaerte zweite Spruenge sind Streifen-/Farbfugenverdacht."""
    mx = (xs[:, None] + nx[:, None] * tt).astype(np.float32); my = (ys[:, None] + ny[:, None] * tt).astype(np.float32)
    md = np.where(np.isfinite(modell_d), modell_d, 1e4).astype(np.float32)
    Z = cv2.remap(md, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    F = cv2.remap(teil_fin.astype(np.float32), mx, my, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
    k = max(1, int(round(1.0 / schritt)))                                       # 1 px Abstand
    n, L = Z.shape; S = np.zeros((n, L), bool)
    if L > 2 * k:
        d1 = Z[:, k:] - Z[:, :-k]                                                # Steigung je px
        # Sprung UND Knick = Steigungswechsel (zweite Differenz); eine steile, aber ebene Flaeche (Fensterbank schraeg von oben, 5 cm je px) ist KEIN Sprung
        # (Synthetik B1: sonst verschmolz die ganze Bank mit der eigenen Kante, die Suche nahm die staerkere Kante Bank->Glas, -3 cm am richtigen Modell)
        d2 = np.abs(d1[:, k:] - d1[:, :-k])
        S[:, k: k + d2.shape[1]] |= d2 > KNICK_REL * m_px
    S[:, 1:] |= F[:, 1:] != F[:, :-1]
    w = int(round(ERKL_PX / schritt))
    if w and breit:
        S = cv2.dilate(S.astype(np.uint8), np.ones((1, 2 * w + 1), np.uint8)) > 0
    return S


KAPPUNG = os.environ.get("RCPARK_KAPPUNG", "an")   # 03.12.2026 Messvariante (Schleife Synthetik<->Realitaet): an = Standard (halbe Distanz), weich, aus (keine Kappung)
KAPPUNG_WEICH = 0.75                                # Variante 'weich': Suchgrenze 0,75 x Abstand zur naechsten anderen Modellkante (Standard 0,5)


def modell_grenzen(modell_d, teil_fin, ys, xs, ny, nx, r_px, m_px, schritt=SCHRITT, eigen_px=1.5, anteil=0.5, kx=None):
    """02.12.2026 NAECHSTE MODELLKANTE (Synthetik G1: Gewaende 0,15 m breit, Innenkante Rahmen->Glas ist staerker als die Aussenkante Rahmen->Wand und lag im
    Suchfenster -> 'staerkster Gradient' nahm die falsche Kante, bis 10 cm Fehler am RICHTIGEN Modell). Wie bei modellbasierter Kantenverfolgung gehoert eine
    Fotokante zur naechstgelegenen Modellkante: Suche nach innen/aussen nur bis zur Haelfte des Abstands zur naechsten ANDEREN Modell-Unstetigkeit
    (Tiefensprung, Knick, Teilgrenze; modell_sprung). -> (lim_innen, lim_aussen) [px], mindestens eigen_px; ohne Nachbarkante = r_px."""
    n = len(ys)
    if not n: return np.zeros(0), np.zeros(0)
    t = np.arange(-r_px, r_px + 1e-9, schritt, dtype=np.float32)
    wert = lambda j, hat, tt_: np.where(hat, np.maximum(np.abs(tt_[np.minimum(j, len(tt_) - 1)]) * anteil, eigen_px), r_px)   # anteil 0,5 = halbe Distanz
    if kx is not None:                                                             # 03.12.2026: Indexteil auf der GPU (kante_gpu.grenzen_kern, bitgleich)
        import kante_gpu as KG
        c = int(np.argmin(np.abs(t))); ji, hi, ja, ha = KG.grenzen_kern(kx, ys, xs, ny, nx, t, m_px, schritt, KNICK_REL, int(round(eigen_px / schritt)))
        return wert(ji, hi, t[c::-1]).astype(np.float64), wert(ja, ha, t[c:]).astype(np.float64)
    off = 0.5 * np.maximum(np.abs(nx), np.abs(ny)).astype(np.float32)
    S = modell_sprung(modell_d, teil_fin, ys, xs, ny, nx, t[None, :] + off[:, None], m_px, schritt, breit=False)
    k1 = max(1, int(round(1.0 / schritt)))
    S = cv2.dilate(S.astype(np.uint8), np.ones((1, 2 * k1 + 1), np.uint8)) > 0     # Treppenflackern schraeger Rasterkanten zu einem Uebergang
    c = int(np.argmin(np.abs(t))); e = int(round(eigen_px / schritt)); L = len(t)

    def naechste(R, tt_):                                                          # R: Profil von der Mitte weg; eigener Uebergang = erster Lauf ab der Mitte
        R = R.copy(); R[:, :e + 1] = True
        f = np.argmax(~R, axis=1); f = np.where((~R).any(1), f, R.shape[1])
        andere = R & (np.arange(R.shape[1])[None, :] >= f[:, None])
        hat = andere.any(1); j = np.argmax(andere, axis=1)
        return np.where(hat, np.maximum(np.abs(tt_[np.minimum(j, len(tt_) - 1)]) * anteil, eigen_px), r_px)   # anteil 0,5 = halbe Distanz (Standard)

    gi = naechste(S[:, c::-1], t[c::-1]); ga = naechste(S[:, c:], t[c:])
    return gi.astype(np.float64), ga.astype(np.float64)


def streifen_verdacht(gray, ys, xs, ny, nx, r_px, peak_k=PEAK_K, grad_min=GRAD_MIN, schritt=SCHRITT, modell=None, kx=None, erwartet=None):
    """02.12.2026 STREIFENPRUEFUNG (Synthetik Stufe A, Farbfuge): eine echte Stufenkante hat EINEN Helligkeitssprung am Rand; eine gemalte Fuge/Schlitz
    hat ZWEI gegenlaeufige Spruenge im Fenster. -> je Randpunkt True, wenn innerhalb +-r_px ein zweiter gegenlaeufiger Sprung liegt (>= STREIFEN_MIN_ABST_PX).
    02.12. nachmittags: Spruenge an Stellen, an denen das MODELL selbst eine Unstetigkeit hat (modell_sprung), zaehlen nicht (Gewaende, Gesims-Profil
    MIT Modellprofil); unerklaerte Doppelspruenge bleiben Verdacht -> kein Urteil statt einer Zahl.
    kx (03.12.2026): kante_gpu.Kontext mit DENSELBEN Karten wie modell -> vektorisierter Weg auf der GPU (bitgleich).
    erwartet (03.12.2026 BAUART-KANTEN, tools/bauart_kanten.kantenkarte): eine Doppelkante, die der Baustein ERWARTET (Rahmen + Laibung, Ringkanten,
    obere/untere Ebene einer Stufe, Nachbarteil), ist kein Streifen - Spruenge an erwarteten Kanten zaehlen nicht (erw_erklaert: absolut und relativ zur
    Hauptkante, Abstand der Doppelkante). Fugen = Spruenge, die zu keiner erwarteten Kante passen, bleiben Verdacht."""
    n = len(ys)
    if not n: return np.zeros(0, bool)
    t = np.arange(-r_px, r_px + 1e-9, schritt, dtype=np.float32)
    off = 0.5 * np.maximum(np.abs(nx), np.abs(ny)).astype(np.float32)
    tt = t[None, :] + off[:, None]
    Ep = None if erwartet is None else (erw_abtasten(erwartet["karte"], ys, xs, ny, nx, tt, kx=kx) >= 0)
    if kx is not None and os.environ.get("RCPARK_STREIFEN_SCHLEIFE") != "1":
        import kante_gpu as KG
        sp = None if modell is None else (modell[2], KNICK_REL, int(round(ERKL_PX / schritt)))
        return KG.streifen_kern(kx, ys, xs, ny, nx, t, schritt, peak_k, grad_min, STREIFEN_MIN_ABST_PX, sprung=sp,
                                erw=None if Ep is None else (Ep, int(round(ERKL_PX / schritt))))
    mx = (xs[:, None] + nx[:, None] * tt).astype(np.float32); my = (ys[:, None] + ny[:, None] * tt).astype(np.float32)
    g = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 0.8)
    P = cv2.remap(g, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)
    G = np.gradient(P, schritt, axis=1); G[~np.isfinite(G)] = 0.0
    A = np.abs(G); med = np.median(A, axis=1)
    thr = np.maximum(grad_min, peak_k * np.maximum(med, 1e-6))
    lok = (A >= np.roll(A, 1, 1)) & (A >= np.roll(A, -1, 1)) & (A > thr[:, None])
    lok[:, 0] = False; lok[:, -1] = False
    erkl = None
    if modell is not None:                                                       # 02.12.: vom Modell erklaerte Spruenge (eigene Gegenkante, Knick) zaehlen nicht
        modell_d, teil_fin, m_px = modell
        erkl = modell_sprung(modell_d, teil_fin, ys, xs, ny, nx, tt, m_px, schritt)
    haupt = np.argmax(np.where(lok, A, -1.0), axis=1)
    if Ep is not None:
        ee = erw_erklaert(Ep, haupt, int(round(ERKL_PX / schritt)))
        erkl = ee if erkl is None else (erkl | ee)
    if os.environ.get("RCPARK_STREIFEN_SCHLEIFE") != "1":
        # 03.12.2026 LAUFZEIT (gemessen Schwabentor: 10 ms je Teil und Foto in der Python-Schleife je Randpunkt, ~24 s je Modell): gleiche Entscheidung
        # ohne Schleife. Es gibt ein gegenlaeufiges Paar mit Abstand >= MIN genau dann, wenn max(P) - min(N) oder max(N) - min(P) >= MIN (P/N = Lagen
        # der Spruenge mit + / - Vorzeichen); float32-Subtraktion ist monoton -> dasselbe Ergebnis wie das Maximum ueber alle Paare (bitgleich,
        # tests/test_kante_richtung.py vergleicht beide Wege). RCPARK_STREIFEN_SCHLEIFE=1 = alte Schleife.
        sel = lok if erkl is None else lok & (~erkl | (np.arange(lok.shape[1])[None, :] == haupt[:, None]))
        pos, neg = sel & (G > 0), sel & (G < 0); tz = t[None, :]
        ninf, pinf = np.float32(-np.inf), np.float32(np.inf)
        maxp, minp = np.where(pos, tz, ninf).max(1), np.where(pos, tz, pinf).min(1)
        maxn, minn = np.where(neg, tz, ninf).max(1), np.where(neg, tz, pinf).min(1)
        beide = pos.any(1) & neg.any(1)
        with np.errstate(invalid="ignore"):
            return beide & (((maxp - minn) >= STREIFEN_MIN_ABST_PX) | ((maxn - minp) >= STREIFEN_MIN_ABST_PX))
    verdacht = np.zeros(n, bool)
    for i in range(n):
        idx = np.nonzero(lok[i])[0]
        if erkl is not None: idx = idx[(idx == haupt[i]) | ~erkl[i, idx]]
        if len(idx) < 2: continue
        vorz = np.sign(G[i, idx]); tp = t[idx]
        gegen = vorz[:, None] != vorz[None, :]
        abst = np.abs(tp[:, None] - tp[None, :])
        verdacht[i] = bool(np.any(gegen & (abst >= STREIFEN_MIN_ABST_PX)))
    return verdacht


KANTE_ZUORD_PX = 3.0   # 03.12.2026 BAUART-KANTEN: Randpunkt gehoert zur naechsten EIGENEN erwarteten Kante, die entlang seiner Normalen naeher als 3 px liegt
JE_KANTE_MIN = 20      # Randpunkte je erwarteter Kante, sonst keine Zahl (wie JE_RICHTUNG_MIN)


def erw_abtasten(karte, ys, xs, ny, nx, tt, kx=None):
    """03.12.2026 BAUART-KANTEN: Kanten-id-Karte (bauart_kanten.kantenkarte, int32, -1 = keine) an xs + nx tt / ys + ny tt (tt (n, L) oder (L,),
    float32) INTER_NEAREST, ausserhalb -1. kx = kante_gpu.Kontext -> Abtastung auf der GPU (bitgleich). -> int32 (n, L)."""
    n = len(ys); tt = np.asarray(tt, np.float32)
    if tt.ndim == 1: tt = np.broadcast_to(tt[None, :], (n, len(tt)))
    if not n: return np.zeros((0, tt.shape[1]), np.int32)
    if kx is not None:
        import kante_gpu as KG
        return KG.erw_kern(kx, karte, ys, xs, ny, nx, tt)
    mx = (xs[:, None] + nx[:, None] * tt).astype(np.float32); my = (ys[:, None] + ny[:, None] * tt).astype(np.float32)
    v = cv2.remap((np.asarray(karte) + 1).astype(np.float32), mx, my, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
    return v.astype(np.int32) - 1


def erw_erklaert(Ep, haupt, w_dil):
    """03.12.2026 BAUART-KANTEN, Streifenregel: Ep (n, L) bool = erwartete Kante an der Profilstelle. Erklaert ist ein Sprung, der (a) naeher als w_dil
    Stellen an einer erwarteten Kante liegt (Modell richtig) oder (b) im erwarteten MUSTER liegt, das an der Hauptkante verankert ist: das Muster wird so
    verschoben, dass seine naechste Kante auf der Hauptkante (haupt) liegt - die Doppelkante behaelt ihren Abstand, auch wenn das Modell daneben liegt.
    Reine Ganzzahl-/bool-Rechnung (GPU-Spiegel kante_gpu.erw_erklaert_t, bitgleich). -> bool (n, L)."""
    n, L = Ep.shape; idx = np.arange(L)
    if not n: return np.zeros((0, L), bool)
    dist = np.where(Ep, np.abs(idx[None, :] - haupt[:, None]), L + 1); e = np.argmin(dist, axis=1); has = Ep.any(1)
    src = idx[None, :] - (haupt - e)[:, None]; ok = (src >= 0) & (src < L) & has[:, None]
    Es = ok & Ep[np.arange(n)[:, None], np.clip(src, 0, L - 1)]
    E = (Ep | Es).astype(np.uint8)
    if w_dil: E = cv2.dilate(E, np.ones((1, 2 * w_dil + 1), np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=0)
    return E > 0


def erw_zuordnung(erwartet, ys, xs, ny, nx, zuord_px=KANTE_ZUORD_PX, kx=None):
    """03.12.2026 BAUART-KANTEN: je Randpunkt die naechste EIGENE erwartete Kante entlang der Normalen (+-zuord_px, halbe Pixel) -> kid (int, -1 = keine)."""
    n = len(ys)
    if not n: return np.zeros(0, int)
    o = np.arange(0.0, zuord_px + 1e-9, 0.5, dtype=np.float32); tt = np.concatenate([[0.0], np.stack([-o[1:], o[1:]], 1).ravel()]).astype(np.float32)
    off = 0.5 * np.maximum(np.abs(nx), np.abs(ny)).astype(np.float32)
    I = erw_abtasten(erwartet["karte"], ys, xs, ny, nx, tt[None, :] + off[:, None], kx=kx)
    eg = np.asarray(erwartet["eigen"], bool); own = (I >= 0) & eg[np.clip(I, 0, len(eg) - 1)]
    j = np.argmax(own, axis=1); hat = own.any(1)
    return np.where(hat, I[np.arange(n), j], -1).astype(int)


def erw_fremd(erwartet, ys, xs, ny, nx, d, ok, fen_px=ERKL_PX, kx=None):
    """03.12.2026 BAUART-KANTEN, NACHBARREGEL: die gefundene Fotokante (bei -d entlang der Normalen) liegt an einer erwarteten Kante eines ANDEREN Teils
    (naeher als fen_px) und an keiner eigenen -> sie gehoert dem Nachbarn und zaehlt fuer dieses Teil nicht. -> bool je Punkt (True = fremd)."""
    n = len(ys)
    if not n: return np.zeros(0, bool)
    o = np.arange(-fen_px, fen_px + 1e-9, 0.5, dtype=np.float32)
    off = 0.5 * np.maximum(np.abs(nx), np.abs(ny)).astype(np.float32)
    tf = np.where(ok, -np.asarray(d, np.float64), 0.0).astype(np.float32)
    I = erw_abtasten(erwartet["karte"], ys, xs, ny, nx, (tf + off)[:, None] + o[None, :], kx=kx)
    eg = np.asarray(erwartet["eigen"], bool); own = (I >= 0) & eg[np.clip(I, 0, len(eg) - 1)]
    return ok & ((I >= 0) & ~own).any(1) & ~own.any(1)


def erw_grenzen(erwartet, ys, xs, ny, nx, r_px, eigen_px=ERKL_PX, kx=None):
    """03.12.2026 BAUART-KANTEN, KANTENWAHL: Suchfenster je Randpunkt bis zur halben Distanz zur naechsten ANDEREN erwarteten Kante (innen/aussen) - wie
    modell_grenzen, aber auch fuer Kanten ohne Tiefenstufe im Modell (Ringe einer flachen Uhrscheibe, gemalte Gewaende, buendige Nachbarteile). Kanten
    naeher als eigen_px gelten als die eigene. -> (gi, ga) [px], ohne Nachbarkante r_px."""
    n = len(ys)
    if not n: return np.zeros(0), np.zeros(0)
    t = np.arange(-r_px, r_px + 1e-9, 0.5, dtype=np.float32); off = 0.5 * np.maximum(np.abs(nx), np.abs(ny)).astype(np.float32)
    I = erw_abtasten(erwartet["karte"], ys, xs, ny, nx, t[None, :] + off[:, None], kx=kx) >= 0
    ti = np.where(I & (t[None, :] < -eigen_px), -t[None, :], np.inf).min(1); ta = np.where(I & (t[None, :] > eigen_px), t[None, :], np.inf).min(1)
    return np.minimum(0.5 * ti, r_px).astype(np.float64), np.minimum(0.5 * ta, r_px).astype(np.float64)


def je_kante(kid, d, ok, ny, nx, m_px, erwartet, streifen=None, grob=None):
    """03.12.2026 BAUART-KANTEN: Messung JE ERWARTETER EIGENER KANTE (statt alle Punkte einer Bildrichtung zusammen: Nischen-Umriss und Oeffnungsrand
    zeigen beide 'rechts', die Doppelkante der Oeffnung machte die Richtung zum Streifen). Je Kante wie je_richtung (Median, Streifenregel, d_m_frei,
    grob) -> {str(kid): dict(teil, art, richtung, n_rand, n, d_m, streifen_anteil, ...)}."""
    out = {}
    for k in sorted(set(int(x) for x in kid[kid >= 0])):
        sel = kid == k; s = ok & sel; n = int(s.sum())
        sa = float(streifen[s].mean()) if (streifen is not None and n) else 0.0
        zahl = n >= JE_KANTE_MIN and sa <= STREIFEN_ANTEIL_MAX
        my_, mx_ = float(np.mean(ny[sel])), float(np.mean(nx[sel]))
        ri = ("unten" if my_ > 0 else "oben") if abs(my_) >= abs(mx_) else ("rechts" if mx_ > 0 else "links")
        e = dict(teil=erwartet["teil"][k], art=erwartet["art"][k], richtung=ri, n_rand=int(sel.sum()), n=n, streifen_anteil=round(sa, 3),
                 d_m=round(float(np.median(d[s])) * m_px, 4) if zahl else None)
        if n >= JE_KANTE_MIN: e["d_m_roh"] = round(float(np.median(d[s])) * m_px, 4)
        if streifen is not None:
            fr = s & ~np.asarray(streifen, bool); nf = int(fr.sum()); e["n_frei"] = nf
            if nf >= JE_KANTE_MIN: e["d_m_frei"] = round(float(np.median(d[fr])) * m_px, 4)
        if grob is not None: e.update(grob_richtung(grob[0], grob[1], sel, grob[2], m_px, n_min=JE_KANTE_MIN, saum_m=grob[3] if len(grob) > 3 else None))
        out[str(k)] = e
    return out


GROB_ANTEIL = 0.5   # 03.12.2026 GROB-DANN-FEIN GROESSE: Mehrheit der Randpunkte einer Richtung hat die staerkste Fotokante nur AUSSERHALB des engen Fensters
SAUM_FAKTOR = 1.0   # 03.12.2026 SAUM VOR NACHBARTEIL: eigene sichtbare Flaeche nach innen schmaler als SAUM_FAKTOR x Druckmass (DRUCK_MIN_M) -> Kante des Verbunds


def saum(teil_vis, teil_d, modell_d, ys, xs, ny, nx, s_px, tiefe_abs=TIEFE_ABS, tiefe_rel=TIEFE_REL, kx=None):
    """03.12.2026 SAUM VOR NACHBARTEIL (echte V3-Nullkontrolle dv_r12g_pod, ortsteine_f03~u-33w-1z299: grob 'zu klein' -0,21..-0,24 m in 10 Fotos).
    Das Zonenteil zeigt am Randpunkt nach innen (-n) nur einen Streifen schmaler als s_px (Druckmass in px); dort endet seine Sicht, und das Modell
    liegt an dieser Stelle GLEICH NAH ODER NAEHER (anderes Teil davor oder direkt daneben, Gurtgesims vor dem Ortstein-Kasten). Die Modellkante ist dann
    die Kante des Verbunds aus Nachbarteil + Saum, nicht eine eigene Teilkante mit druckbarer Flaeche - eine grobe Fotokante daneben (Sandsteinband
    0,24 m hoeher) belegt keinen Fehler DIESES Teils. Endet die Sicht, weil das eigene Teil aufhoert und dahinter tiefer liegt (duennes freies Teil),
    ist das KEIN Saum. Gestalt kommt nicht daraus (nur Messung). Abtastung INTER_NEAREST in 1-px-Schritten; ausserhalb des Ausschnitts kein Saum.
    -> bool je Randpunkt. kx = kante_gpu.Kontext -> Abtastung auf der GPU (bitgleich, tools/test_kante_gpu.py)."""
    n = len(ys); K = int(np.floor(s_px))
    if not n or K < 1: return np.zeros(n, bool)
    tt = -np.arange(1, K + 1, dtype=np.float32)
    if kx is not None:
        import kante_gpu as KG
        V, Z = KG.saum_kern(kx, teil_vis, ys, xs, ny, nx, tt)
    else:
        mx = (xs[:, None] + nx[:, None] * tt).astype(np.float32); my = (ys[:, None] + ny[:, None] * tt).astype(np.float32)
        V = cv2.remap(teil_vis.astype(np.float32), mx, my, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0) > 0
        md = np.where(np.isfinite(modell_d), modell_d, 1e4).astype(np.float32)
        Z = cv2.remap(md, mx, my, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)
    aus = ~V; hat = aus.any(1); k = np.argmax(aus, axis=1); zk = Z[np.arange(n), k].astype(np.float64)
    t0 = np.asarray(teil_d, np.float64)[ys, xs]; tol = np.maximum(tiefe_abs, tiefe_rel * np.where(np.isfinite(t0), t0, 0.0))
    with np.errstate(invalid="ignore"):
        return hat & np.isfinite(zk) & (zk < 1e3) & np.isfinite(t0) & (zk <= t0 + tol)


def grob_richtung(dw, okw, sel, r_px, m_px, n_min=JE_RICHTUNG_MIN, anteil=GROB_ANTEIL, m3=None, fak=None, saum_m=None):
    """03.12.2026 GROB-DANN-FEIN FUER DIE GROESSE (Schleife grob-Modus SCHLEIFE_D 0,2/0,3: Standard 0/12, die Fotokante liegt 0,2-0,3 m neben der
    Modellkante = ausserhalb R_M -> je_richtung d_m None oder am Fensterrand gesaettigt -> 'kein Urteil'). dw/okw = profil_versatz im WEITEN Fenster
    (WEIT_FAKTOR x r, gleiche Kappung wie eng), sel = Punkte der Richtung. Liegt bei der MEHRHEIT (>= anteil) aller Punkte der Richtung die staerkste
    Fotokante ausserhalb +-r, ist das die Kante des Teils (grobe Verschiebung) -> d_m_grob = Median dieser Punkte [m]. Sonst {} (eng ist zustaendig).
    saum_m (03.12.2026, saum()): Saum-Punkte stimmen nicht mit (bleiben im Nenner n, koennen also nur Stimmen wegnehmen); n_saum = ihre Zahl."""
    n = int(sel.sum())
    if n < n_min: return {}
    aw = sel & okw & (np.abs(dw) > r_px)
    ns = 0
    if saum_m is not None:
        ns = int((aw & saum_m).sum()); aw = aw & ~saum_m
    na = int(aw.sum())
    out = {"grob_anteil": round(na / n, 3)}
    if ns: out["n_saum"] = ns
    if na >= n_min and na >= anteil * n: out["d_m_grob"] = round(float(np.median(dw[aw])) * m_px, 4)
    if m3 is not None:
        # 03.12.2026 VERKUERZUNG auch grob (Synthetik T1: Baender 12/20 m, wahr 0,30 -> Bildebene 0,25/0,19 liegt AUSSERHALB R_M, das Urteil kam aus
        # d_m_grob = Bildebene, die Verkuerzung des engen Felds d_m_3d wirkte dort nicht). Gleiche Punkte aw, nur mit Faktor >= VERKUERZUNG_MIN;
        # Mehrheit der Grob-Punkte ohne Faktor -> d_m_grob_3d None (kein Wert). m_je_px_grob_3d = Median m3 (Fensterradius/Schwelle im Urteil).
        v3 = aw & np.isfinite(fak) & (fak >= VERKUERZUNG_MIN); n3 = int(v3.sum()); out["d_m_grob_3d"] = None
        if n3: out["m_je_px_grob_3d"] = round(float(np.median(m3[v3])), 5)
        if "d_m_grob" in out and n3 >= n_min and n3 >= 0.5 * na: out["d_m_grob_3d"] = round(float(np.median(dw[v3] * m3[v3])), 4)
    return out


VERKUERZUNG_MIN = 0.3   # 03.12.2026 Synthetik T1: Verkuerzungsfaktor (Bild-m/px : Flaechen-m/px) darunter = streifender Blick -> Punkt ohne 3D-Wert (kein Urteil)
VERK_R_PX = 3           # Halbkreis nach innen (Radius px) fuer die lokale Ebene 1/z = a u + b v + c der Modellflaeche am Randpunkt
VERK_INNEN_PX = 1.0     # erst ab 1 px nach innen (Randzeile = Saum streifender Nachbarflaechen), Ebene bis zum Randpunkt extrapoliert
VERK_N_MIN = 6          # mindestens so viele Teilpixel im Halbkreis, sonst kein Faktor
VERKUERZUNG = os.environ.get("RCPARK_VERKUERZUNG", "aus")   # Urteil je Richtung aus d_m_3d (an) oder aus d_m in der Bildebene (aus = bis 03.12.)


def verkuerzung(teil_fin, teil_d, ys, xs, ny, nx, f_px, pp, r=VERK_R_PX, n_min=VERK_N_MIN):
    """03.12.2026 VERKUERZUNG (Synthetik T1, Turm von unten: Bandoberkante 36 m, Blick 67 Grad - wahr 0,30 m, gemessen 0,30 x cos = 0,13 m, weil
    d_m = d_px x Tiefe/f der Versatz in der BILDEBENE ist). Je Randpunkt Meter je px Bildversatz entlang der Bildnormalen n, umgerechnet IN DIE
    MODELLFLAECHE am Rand (ANNAHME: der Teilrand verschiebt sich in seiner sichtbaren Flaeche, senkrecht zur 3D-Kante):
    lokale Ebene der Teilflaeche aus der Tiefenkarte (1/z ist fuer eine Ebene affin in u, v; Kleinste Quadrate im Halbkreis nach innen),
    Rueckprojektion von p + eps n und p + eps t (t = Kantentangente) -> 3D-Vektoren dXn, dXt; m3 = |dXn ohne Anteil laengs der 3D-Kante|.
    Frontale Flaeche (Normale parallel zur Blickachse): m3 = z/f = m_je_px (Faktor 1, bisheriger Wert).
    pp = (cx, cy) Hauptpunkt im Koordinatensystem der Karten (Ausschnitt!); None -> alles nan (ohne Hauptpunkt keine Rueckprojektion).
    -> (m3, faktor) je Punkt; faktor = (z/f) / m3 (<= ~1 = Bildversatz unterschaetzt die Flaeche); nan = nicht bestimmbar (zu wenig Flaeche, entartet)."""
    n = len(ys); nan = np.full(n, np.nan)
    if not n or pp is None: return nan, nan.copy()
    H, W = teil_d.shape; f = float(f_px); cx, cy = float(pp[0]), float(pp[1])
    oy, ox = np.mgrid[-r:r + 1, -r:r + 1]; ring = (oy ** 2 + ox ** 2) <= r * r
    oy, ox = oy[ring].astype(np.float64), ox[ring].astype(np.float64)                        # (m,)
    Y = ys[:, None] + oy[None, :].astype(int); X = xs[:, None] + ox[None, :].astype(int)
    drin = (Y >= 0) & (Y < H) & (X >= 0) & (X < W); Yc, Xc = np.clip(Y, 0, H - 1), np.clip(X, 0, W - 1)
    z = teil_d[Yc, Xc].astype(np.float64)
    # Halbkreis nach innen OHNE die Randzeile selbst: dort liegen oft Saumpixel einer streifend gesehenen Nachbarflaeche desselben Teils (Oberseite
    # eines Bandes von vorn: Tiefe aus der Ebene extrapoliert, 9,76 statt 9,80 m -> Faktor 0,33 statt 1,0 an der frontalen Flaeche)
    innen = (ox[None, :] * nx[:, None] + oy[None, :] * ny[:, None]) <= -VERK_INNEN_PX
    v = drin & innen & teil_fin[Yc, Xc].astype(bool) & np.isfinite(z) & (z > 0)
    w = np.where(v, 1.0 / np.where(v, z, 1.0), 0.0); vf = v.astype(np.float64)
    a1, a2 = ox[None, :] * vf, oy[None, :] * vf                                              # Normalgleichungen fuer w = a dx + b dy + c
    M = np.stack([np.stack([(a1 * ox).sum(1), (a1 * oy).sum(1), a1.sum(1)], -1),
                  np.stack([(a2 * ox).sum(1), (a2 * oy).sum(1), a2.sum(1)], -1),
                  np.stack([a1.sum(1), a2.sum(1), vf.sum(1)], -1)], 1)
    rhs = np.stack([(a1 * w).sum(1), (a2 * w).sum(1), (vf * w).sum(1)], -1)
    gut = (vf.sum(1) >= n_min) & (np.abs(np.linalg.det(M)) > 1e-9)
    sol = np.full((n, 3), np.nan)
    if gut.any(): sol[gut] = np.linalg.solve(M[gut], rhs[gut][..., None])[..., 0]
    a, b, w0 = sol[:, 0], sol[:, 1], sol[:, 2]
    gut &= np.isfinite(w0) & (w0 > 0)
    z0 = np.where(gut, 1.0 / np.where(gut, w0, 1.0), np.nan)
    xt = np.stack([(xs - cx) / f, (ys - cy) / f, np.ones(n)], 1)                             # Strahl (z = 1) der Pixelmitte

    def ableitung(ux, uy):                                                                   # dX / d(px) entlang Bildrichtung (ux, uy) auf der Ebene
        g = a * ux + b * uy
        return np.stack([ux / f, uy / f, np.zeros(n)], 1) * z0[:, None] - xt * (g * z0 * z0)[:, None]
    dXn = ableitung(nx, ny); dXt = ableitung(-ny, nx)
    et = dXt / np.maximum(np.linalg.norm(dXt, axis=1), 1e-12)[:, None]
    dXp = dXn - (dXn * et).sum(1)[:, None] * et                                              # Anteil laengs der 3D-Kante verschiebt die Kante nicht
    m3 = np.where(gut, np.linalg.norm(dXp, axis=1), np.nan)
    fak = np.where(gut & (m3 > 0), (z0 / f) / np.where(m3 > 0, m3, 1.0), np.nan)
    return m3, fak


def je_richtung(d, ok, ny, nx, m_px, streifen=None, aussen=None, grob=None, m3=None, fak=None):
    """02.12.2026 (Synthetik Stufe D): Median je Kantenrichtung statt nur ein Gesamtmedian. Der Gesamtmedian mittelt gegenlaeufige Kanten weg
    (Giebelspitze +10 cm -> Gesamtmedian 0,005 m, Schenkel 0,033 m). Richtung = dominante Komponente der Aussennormalen.
    Zu wenige Punkte je Richtung -> d_m None (kein Urteil). Die Zahl d_m des Gesamtmedians bleibt unveraendert (Verbraucher unveraendert)."""
    out = {}
    senk, waag = np.abs(ny) >= np.abs(nx), np.abs(nx) > np.abs(ny)
    for name, sel in [("oben", (ny < 0) & senk), ("unten", (ny > 0) & senk), ("links", (nx < 0) & waag), ("rechts", (nx > 0) & waag)]:
        s = ok & sel; n = int(s.sum())
        sa = float(streifen[s].mean()) if (streifen is not None and n) else 0.0
        zahl = n >= JE_RICHTUNG_MIN and sa <= STREIFEN_ANTEIL_MAX
        out[name] = {"d_m": round(float(np.median(d[s])) * m_px, 4) if zahl else None, "n": n, "streifen_anteil": round(sa, 3)}
        # 03.12.2026 Schleife Synthetik<->Realitaet: an echten NAHEN Fotos (200-240 px/m, Fugen aufgeloest) liegt streifen_anteil bei 0,6-0,98 -> die
        # besten Fotos fallen fuer das Richtungsurteil ganz aus. Zusatzfelder (Verbraucher unveraendert, d_m bleibt): d_m_roh = Median aller Punkte,
        # d_m_frei = Median nur der Punkte OHNE Streifenverdacht (n_frei >= JE_RICHTUNG_MIN) - fuer Varianten im Urteil (RICHTUNG_FELD) ohne Neumessung.
        if n >= JE_RICHTUNG_MIN: out[name]["d_m_roh"] = round(float(np.median(d[s])) * m_px, 4)
        if streifen is not None:
            fr = s & ~np.asarray(streifen, bool); nf = int(fr.sum()); out[name]["n_frei"] = nf
            if nf >= JE_RICHTUNG_MIN: out[name]["d_m_frei"] = round(float(np.median(d[fr])) * m_px, 4)
        if aussen is not None:
            # 03.12.2026 AUSSEN-FELDER (echter Einpflanz-Test: je_richtung mischt Innenkanten, 40-60 % der Punkte; rundes Dach innen +0,07..+0,09 gegen aussen
            # -0,09 m - eine Radiusaenderung ist an der Silhouette definiert). Nur Aussenrandpunkte, Streifenregel wie d_m; d_m_aussen_roh ohne Streifenregel.
            sa_ = s & np.asarray(aussen, bool); na = int(sa_.sum()); out[name]["n_aussen"] = na
            if na >= JE_RICHTUNG_MIN:
                out[name]["d_m_aussen_roh"] = round(float(np.median(d[sa_])) * m_px, 4)
                st_a = float(streifen[sa_].mean()) if streifen is not None else 0.0
                if st_a <= STREIFEN_ANTEIL_MAX: out[name]["d_m_aussen"] = out[name]["d_m_aussen_roh"]
        if grob is not None:   # 03.12.2026 grob-dann-fein (grob = (dw, okw, r_px[, saum])): Fotokante ausserhalb des engen Fensters in der Mehrheit der Punkte
            out[name].update(grob_richtung(grob[0], grob[1], sel, grob[2], m_px, m3=m3, fak=fak, saum_m=grob[3] if len(grob) > 3 else None))
        if m3 is not None:
            # 03.12.2026 VERKUERZUNG (Synthetik T1): Versatz IN DER MODELLFLAECHE je Punkt (d_px x m3, verkuerzung()); gleiche Punkte und Streifenregel wie
            # d_m; Punkte mit Faktor < VERKUERZUNG_MIN (streifender Blick) oder ohne Faktor zaehlen nicht. Sind das mehr als die Haelfte -> d_m_3d None
            # (kein Urteil statt Riesenwert). m_je_px_3d = Median m3 (Schwelle KANTE_PX im Urteil), verk = Median Faktor.
            v3 = s & np.isfinite(fak) & (fak >= VERKUERZUNG_MIN); n3 = int(v3.sum())
            out[name].update(n_3d=n3, d_m_3d=None)
            if n3: out[name].update(verk=round(float(np.median(fak[v3])), 3), m_je_px_3d=round(float(np.median(m3[v3])), 5))
            if zahl and n3 >= JE_RICHTUNG_MIN and n3 >= 0.5 * n: out[name]["d_m_3d"] = round(float(np.median(d[v3] * m3[v3])), 4)
    return out


WEIT_FAKTOR = 3.0   # 02.12.2026 GROB-FEIN: zweite Suche +- 3 x Suchfenster (0,45 m) nur fuer Aussenpunkte OHNE Kante im engen Fenster
WEIT_SEKTOR_MIN = 5 # gefundene Punkte im Normalen-Sektor, sonst Kantenrichtung (hell->dunkel) aus allen gefundenen Aussenpunkten


def profil_signiert(gray, ys, xs, ny, nx, r_px, vorz=None, peak_k=PEAK_K, grad_min=GRAD_MIN, schritt=SCHRITT, grenze=None, kx=None):
    """Wie profil_versatz, zusaetzlich Vorzeichen des Gradienten an der Fotokante (+1 = nach aussen heller). vorz (je Punkt +-1 oder 0 = egal):
    nur Spitzen dieses Vorzeichens zaehlen (Grob-Fein: die gesuchte Fotokante hat dieselbe Hell/Dunkel-Richtung wie die gefundenen Nachbarn).
    kx (03.12.2026): kante_gpu.Kontext -> Kern auf der GPU (bitgleich). -> (d_px, ok, vz)."""
    n = len(ys)
    if not n: return np.zeros(0), np.zeros(0, bool), np.zeros(0)
    t = np.arange(-r_px, r_px + 1e-9, schritt, dtype=np.float32)
    if kx is not None:
        import kante_gpu as KG
        r = KG.profil_kern(kx, ys, xs, ny, nx, t, schritt, peak_k, grenze=grenze, vorz=vorz, signiert=True)
        d, ok = _profil_auswertung(r, t, schritt, peak_k, grad_min, grenze is not None)
        return d, ok, r["vz"]
    off = 0.5 * np.maximum(np.abs(nx), np.abs(ny)).astype(np.float32)
    tt = t[None, :] + off[:, None]
    mx = (xs[:, None] + nx[:, None] * tt).astype(np.float32); my = (ys[:, None] + ny[:, None] * tt).astype(np.float32)
    g = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 0.8)
    P = cv2.remap(g, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)
    G = np.gradient(P, schritt, axis=1); fin = np.isfinite(G).all(1); G[~np.isfinite(G)] = 0.0
    A = np.abs(G); V = _gueltig(t, grenze)
    med = np.median(A, axis=1) if V is None else np.nanmedian(np.where(V, A, np.nan), axis=1)
    if V is not None: A = np.where(V, A, 0.0)
    if vorz is not None:
        v = np.asarray(vorz, float)[:, None]; A = np.where((v == 0) | (np.sign(G) == v), A, 0.0)
    k = np.argmax(A, axis=1); pk = A[np.arange(n), k]
    rand_ok = np.ones(n, bool) if V is None else (V[np.arange(n), np.clip(k - 1, 0, len(t) - 1)] & V[np.arange(n), np.clip(k + 1, 0, len(t) - 1)])
    ok = (pk >= grad_min) & (pk >= peak_k * np.maximum(med, 1e-6)) & (k > 0) & (k < len(t) - 1) & fin & rand_ok
    kk = np.clip(k, 1, len(t) - 2); a, b, c = A[np.arange(n), kk - 1], A[np.arange(n), kk], A[np.arange(n), kk + 1]
    den = a - 2 * b + c; sub = np.divide(0.5 * (a - c), den, out=np.zeros_like(den), where=np.abs(den) > 1e-9); sub = np.clip(sub, -0.5, 0.5)
    return (-(t[kk] + sub * schritt)).astype(np.float64), ok, np.sign(G[np.arange(n), k])


def grob_fein(gray, ys, xs, ny, nx, d, ok, aussen, r_px, weit_faktor=WEIT_FAKTOR, sektor=FORM_SEKTOR_GRAD, grenze=None, kx=None):
    """02.12.2026 GROB-FEIN (Synthetik FK1: Kegel-Modell gegen Kuppel-Foto, Hoehe 1 m: Fotokante bis 0,29 m ausserhalb des Fensters +-0,15 m ->
    24 % der Aussenkante 'ohne Kante', Formfit sah nur die Enden -> 'form passt'). Aussenpunkte ohne Kante im engen Fenster werden im weiten Fenster
    (+- weit_faktor x r_px) erneut gesucht, nur Spitzen mit derselben Hell/Dunkel-Richtung wie die gefundenen Punkte desselben Normalen-Sektors.
    -> (d2, ok2, weit): d/ok ergaenzt um die weit gefundenen Punkte, weit = Punkt nur im weiten Fenster gefunden. Nur fuer die FORM verwendet."""
    d2, ok2, weit = d.copy(), ok.copy(), np.zeros(len(d), bool)
    such = aussen & ~ok; gef = aussen & ok
    if not such.any() or gef.sum() < 20: return d2, ok2, weit
    ge = None if grenze is None else (np.minimum(grenze[0], r_px)[gef], np.minimum(grenze[1], r_px)[gef])
    _, _, vz = profil_signiert(gray, ys[gef], xs[gef], ny[gef], nx[gef], r_px, grenze=ge, kx=kx)
    ang = np.degrees(np.arctan2(ny, nx)); sek = np.floor((ang + 180.0) / sektor).astype(int) % int(round(360.0 / sektor))
    v_alle = np.sign(np.sum(vz)) or 1.0
    soll = np.full(len(d), v_alle)
    for s_ in np.unique(sek[such]):
        m_ = sek[gef] == s_
        if m_.sum() >= WEIT_SEKTOR_MIN: soll[sek == s_] = np.sign(np.sum(vz[m_])) or v_alle
    i_ = np.flatnonzero(such)
    gr = None if grenze is None else (grenze[0][i_], grenze[1][i_])
    dw, okw, _ = profil_signiert(gray, ys[i_], xs[i_], ny[i_], nx[i_], weit_faktor * r_px, vorz=soll[i_], grenze=gr, kx=kx)
    d2[i_[okw]] = dw[okw]; ok2[i_[okw]] = True; weit[i_[okw]] = True
    return d2, ok2, weit


FEHLT_MAX = 0.5   # 02.12.2026: Kantenstueck, dessen Punkte zu mehr als der Haelfte weder eng noch weit eine Fotokante haben = Hinweis 'kante fehlt'


def _richtung_von(ny, nx):
    senk = np.abs(ny) >= np.abs(nx)
    return np.where(senk, np.where(ny < 0, 0, 1), np.where(nx < 0, 2, 3))      # 0 oben, 1 unten, 2 links, 3 rechts


def stuecke_je_richtung(ys, xs, ny, nx, d, gef, shape, m_px, n_min=JE_RICHTUNG_MIN, sektor=FORM_SEKTOR_GRAD, streifen=None):
    """02.12.2026 KANTENSTUECK (Synthetik B1: Rundbogen im Foto, gerader Sturz im Modell - der Median je Richtung ueber die ganze Wand (7 m Kante) ueberdeckt
    den 1,2 m langen Sturz, Urteil 'passt'). Stueck = gleiche Modell-Normalenrichtung (8 Sektoren) + raeumlich zusammenhaengend (wie form_segmente).
    d/gef = eng UND weit gefundene Kanten (grob_fein). Je Richtung das Stueck mit dem groessten |Median|; Stuecke mit mehr als FEHLT_MAX ohne Kante
    werden gezaehlt (fehlt_max = groesster Fehlanteil), aber nicht als Zahl gewertet. -> {richtung: {d_m, n, fehlt, fehlt_max}}"""
    namen = ("oben", "unten", "links", "rechts"); out = {}
    if len(ys) < n_min: return out
    ang = np.degrees(np.arctan2(ny, nx)); sek = np.floor((ang + 180.0) / sektor).astype(int) % int(round(360.0 / sektor))
    H, W = shape
    for s_ in np.unique(sek):
        i_ = np.flatnonzero(sek == s_)
        if len(i_) < n_min: continue
        M_ = np.zeros((H, W), np.uint8); M_[ys[i_], xs[i_]] = 1
        nlab, L = cv2.connectedComponents(cv2.dilate(M_, np.ones((5, 5), np.uint8)))
        lab = L[ys[i_], xs[i_]]
        for l_ in range(1, nlab):
            j_ = i_[lab == l_]
            if len(j_) < n_min: continue
            r = namen[int(np.bincount(_richtung_von(ny[j_], nx[j_]), minlength=4).argmax())]
            g_ = gef[j_]; fehlt = float(1.0 - g_.mean()); e = out.setdefault(r, {"d_m": None, "n": 0, "fehlt": None, "fehlt_max": 0.0})
            e["fehlt_max"] = round(max(e["fehlt_max"], fehlt), 3)
            if fehlt > FEHLT_MAX or g_.sum() < n_min: continue
            if streifen is not None and float(streifen[j_][g_].mean()) > STREIFEN_ANTEIL_MAX: continue   # Farbfuge: auch im Stueck keine Zahl
            dm = float(np.median(d[j_][g_])) * m_px
            if e["d_m"] is None or abs(dm) > abs(e["d_m"]): e.update(d_m=round(dm, 4), n=int(g_.sum()), fehlt=round(fehlt, 3))
    return out


def messen(gray, teil_fin, teil_vis, teil_d, modell_d, f_px, stoer=None, r_m=R_M, max_rand=MAX_RAND, punkte=False, knick=False, pp=None, erwartet=None):
    """Je Teil und Foto -> dict(n_rand, n, anteil, d_px, d_m, q25_m, q75_m, mad_px, tiefe_m, m_je_px, px_je_m, r_px, schaerfe) oder None (kein Aussenrand).
    gray: entzerrtes Foto (Ausschnitt), alle Karten im selben Ausschnitt; stoer: Stoermaske (True = Stoerer) - Randpunkte darin zaehlen nicht.
    pp (03.12.2026): Hauptpunkt (cx, cy) in Ausschnittkoordinaten -> je_richtung zusaetzlich d_m_3d (Versatz in der Modellflaeche, verkuerzung());
    ohne pp keine 3D-Felder (Verbraucher fallen auf d_m zurueck).
    erwartet (03.12.2026 BAUART-KANTEN, tools/bauart_kanten.kantenkarte im selben Ausschnitt; None = wie bisher): NACHBARREGEL (erw_fremd: Fotokante an
    der erwarteten Kante eines anderen Teils zaehlt nicht, eng und weit), STREIFENREGEL (erwartete Doppelkante ist kein Streifen) und Feld je_kante
    (Messung je erwarteter eigener Kante, erw_zuordnung)."""
    ys, xs, ny, nx, ii = rand_punkte(teil_fin, teil_vis, teil_d, modell_d, innen=INNEN, knick=knick)   # knick: 02.12., nur auf Wunsch (Wirkprobe Tiefe)
    if stoer is not None and len(ys):
        st = cv2.dilate(stoer.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0; keep = ~st[ys, xs]; ys, xs, ny, nx, ii = ys[keep], xs[keep], ny[keep], nx[keep], ii[keep]
    if len(ys) < 20: return None
    if len(ys) > max_rand:
        sel = np.linspace(0, len(ys) - 1, max_rand).astype(int); ys, xs, ny, nx, ii = ys[sel], xs[sel], ny[sel], nx[sel], ii[sel]
    z = float(np.median(teil_d[ys, xs])); m_px = z / float(f_px)
    kx = _gpu_kontext(gray, modell_d, teil_fin)                                            # 03.12.2026: Profile auf der GPU (None = CPU)
    r_px = float(np.clip(r_m / max(m_px, 1e-9), R_PX_MIN, R_PX_MAX))
    if KAPPUNG == "aus":                                                                   # 03.12.: Messvariante ohne Kappung (Einpflanz-Test echt: 82 % gekappt)
        gi = ga = np.full(len(ys), WEIT_FAKTOR * r_px)
    else:
        if KAPPUNG not in ("an", "weich"): raise ValueError(f"RCPARK_KAPPUNG={KAPPUNG!r} - erlaubt: an, weich, aus")
        gi, ga = modell_grenzen(modell_d, teil_fin, ys, xs, ny, nx, WEIT_FAKTOR * r_px, m_px,
                                anteil=KAPPUNG_WEICH if KAPPUNG == "weich" else 0.5, kx=kx)   # 02.12.: Fotokante gehoert zur naechsten Modellkante
    if erwartet is not None:                                                               # 03.12.: ... bzw. zur naechsten ERWARTETEN Kante (Bauart)
        ge_i, ge_a = erw_grenzen(erwartet, ys, xs, ny, nx, WEIT_FAKTOR * r_px, kx=kx); gi, ga = np.minimum(gi, ge_i), np.minimum(ga, ge_a)
    d, ok = profil_versatz(gray, ys, xs, ny, nx, r_px, grenze=(np.minimum(gi, r_px), np.minimum(ga, r_px)), kx=kx)
    if erwartet is not None:
        fr_ = erw_fremd(erwartet, ys, xs, ny, nx, d, ok, kx=kx); ok = ok & ~fr_
    P = dict(ys=ys, xs=xs, ny=ny, nx=nx, d=d, ok=ok) if punkte else None
    out = dict(n_rand=int(len(ys)), n=int(ok.sum()), anteil=round(float(ok.mean()), 3), tiefe_m=round(z, 3), m_je_px=round(m_px, 5), px_je_m=round(1.0 / max(m_px, 1e-9), 2),
               r_px=round(r_px, 2), schaerfe=(lambda s: None if s is None else round(s, 2))(schaerfe(gray, teil_vis.astype(bool))))
    if punkte: out["_punkte"] = P
    if erwartet is not None: out["n_fremd"] = int(fr_.sum())
    from rueckprojektion import DRUCK_MIN_M                                                # Linie schmaler als das Druck-Mindestmass = kein Teilrand
    dw, okw = profil_versatz(gray, ys, xs, ny, nx, WEIT_FAKTOR * r_px, grenze=(gi, ga), eindeutig=DRUCK_MIN_M / m_px, kx=kx)   # 03.12.: grob-dann-fein (grob_richtung)
    sm = saum(teil_vis, teil_d, modell_d, ys, xs, ny, nx, SAUM_FAKTOR * DRUCK_MIN_M / m_px, kx=kx)   # 03.12.: Saum vor Nachbarteil stimmt grob nicht mit
    kid = None
    if erwartet is not None:
        okw = okw & ~erw_fremd(erwartet, ys, xs, ny, nx, dw, okw, kx=kx); kid = erw_zuordnung(erwartet, ys, xs, ny, nx, kx=kx)
    if ok.sum() < 20:   # 03.12.: eng keine Kante - liegt sie ganz ausserhalb des Fensters (grobe Verschiebung rundum), misst nur grob_richtung
        if kid is not None: out["je_kante"] = je_kante(kid, d, ok, ny, nx, m_px, erwartet, None, grob=(dw, okw, r_px, sm))
        return dict(out, d_px=None, d_m=None, je_richtung=je_richtung(d, ok, ny, nx, m_px, None, aussen=~ii, grob=(dw, okw, r_px, sm)))
    dd = d[ok]; med = float(np.median(dd)); mad = float(np.median(np.abs(dd - med)))
    q25, q75 = np.percentile(dd, [25, 75])
    oi = ok & ii; oa = ok & ~ii
    if oi.sum() >= 20: out.update(n_innen=int(oi.sum()), d_px_innen=round(float(np.median(d[oi])), 3), d_m_innen=round(float(np.median(d[oi])) * m_px, 4))
    # 30.11.2026 LOCH (Coordinator Runde 3, 'Traufe offen'): innere Tiefenkante des Modells (Nachbar des Teils liegt tiefer = Vertiefung/Spalt/offener Kasten)
    # OHNE klare Fotokante = das Foto zeigt dort Flaeche, das Modell ein Loch. Anteil + Gegenwert am Aussenrand (Kantenqualitaet des Fotos).
    if ii.sum() >= 20: out.update(n_innen_rand=int(ii.sum()), innen_ohne_kante=round(float(1.0 - ok[ii].mean()), 3))
    if (~ii).sum() >= 20: out["aussen_ohne_kante"] = round(float(1.0 - ok[~ii].mean()), 3)
    fg = formprofil(ys[oa], xs[oa], d[oa]); out.update({"form_c_px_ganz": fg["form_c_px"]} if fg else {})
    d2, ok2, weit = grob_fein(gray, ys, xs, ny, nx, d, ok, ~ii, r_px, grenze=(gi, ga), kx=kx)          # 02.12.: Form auch, wenn die Fotokante ausserhalb des engen Fensters liegt
    oa2 = ok2 & ~ii
    if (~ii).sum() >= 20: out["aussen_weit_anteil"] = round(float(weit[~ii].mean()), 3)
    out.update(form_segmente(ys[oa2], xs[oa2], ny[oa2], nx[oa2], d2[oa2], teil_fin.shape))
    stf = streifen_verdacht(gray, ys, xs, ny, nx, r_px, modell=(modell_d, teil_fin, m_px), kx=kx, erwartet=erwartet)
    if kid is not None: out["je_kante"] = je_kante(kid, d, ok, ny, nx, m_px, erwartet, stf, grob=(dw, okw, r_px, sm))
    m3, fak = verkuerzung(teil_fin, teil_d, ys, xs, ny, nx, f_px, pp) if pp is not None else (None, None)
    out["je_richtung_stueck"] = stuecke_je_richtung(ys, xs, ny, nx, d2, ok2, teil_fin.shape, m_px, streifen=stf)   # 02.12.: lokales Stueck statt nur Richtungsmedian
    out["je_richtung"] = je_richtung(d, ok, ny, nx, m_px, stf, aussen=~ii, grob=(dw, okw, r_px, sm), m3=m3, fak=fak)
    return dict(out, d_px=round(med, 3), mad_px=round(mad, 3), d_m=round(med * m_px, 4), q25_m=round(float(q25) * m_px, 4), q75_m=round(float(q75) * m_px, 4),
                aussen_anteil=round(float((dd > 0).mean()), 3))


# ---- Urteil je Bauteil (Zone) ueber die Fotos: Feld 'groesse' im Ergebnis der vorhandenen Tore (endmodell_tor, abdeckung_bauteile, dreiervergleich) ----
N_MIN = 30         # gefundene Randpunkte je Foto, sonst zaehlt das Foto fuer die Groesse nicht
MIN_FOTOS = 3      # Formfamilie aus >= 3 Fotos (CLAUDE.md), wie abdeckung_bauteile/endmodell_tor
KANTE_PX = 2.0     # ANNAHME: Kantenaufloesung + Kamera-Restfehler ~2 px (Synthetik misst auf 0,15 px genau, SfM-Rueckprojektion ~1 px, Unterpixel-Kante ~0,5 px)
K_SE = 2.0         # ... und mindestens 2 x Standardfehler des Medians ueber die guten Fotos (1,4826 x MAD / sqrt(n)) - Schwelle aus den Daten
LOCH_MIN = 0.5     # 30.11.: Loch erst, wenn die MEHRHEIT der inneren Randpunkte (ueber den Aussenrand-Anteil hinaus) keine Fotokante hat
MEHRHEIT = 0.75    # mindestens 3/4 der guten Fotos zeigen dasselbe Vorzeichen (bei 3 Fotos alle 3: 2 gegen 1 ist keine Formfamilie)


def gute_fotos(je, grob=False):
    """je {foto: groesse-dict} -> sortierte Liste guter Fotos (V3-Rezept B1: scharf + nah; frei = Stoermaske schon in teil_fotoform):
    Rang nach px_je_m + Rang nach Schaerfe, obere Haelfte, mindestens MIN_FOTOS (sonst alle).
    grob=True (03.12.2026, grob-dann-fein): auch Fotos OHNE enge Kante, die je Richtung gemessen sind (Kante rundum ausserhalb des engen Fensters)."""
    ff = [f for f, g in je.items() if g and ((g.get("d_m") is not None and (g.get("n") or 0) >= N_MIN) or (grob and g.get("je_richtung")))]
    if len(ff) <= MIN_FOTOS: return sorted(ff)
    def rang(key):
        v = sorted(ff, key=lambda f: -(je[f].get(key) or 0)); return {f: i for i, f in enumerate(v)}
    rn, rs = rang("px_je_m"), rang("schaerfe")
    best = sorted(ff, key=lambda f: (rn[f] + rs[f], f))
    return sorted(best[:max(MIN_FOTOS, (len(ff) + 1) // 2)])


STUECK_BEFUND = os.environ.get("RCPARK_STUECK_BEFUND") == "1"   # 02.12.2026 abends: Stueckurteil an echten Fotos NICHT trennscharf -> nur Hinweis (Schalter fuer Versuche)


RICHTUNG_FELD = os.environ.get("RCPARK_RICHTUNG_FELD", "d_m")   # 03.12.2026: Variante 'd_m_frei' (Punkte ohne Streifenverdacht) / 'd_m_roh' (alle) - Schleife Vorhersagekraft


def _grob_urteil(je, gut, kf, name):
    """03.12.2026 GROB-DANN-FEIN je Richtung: d_m_grob (grob_richtung) ueber die guten Fotos wie das enge Urteil (Median, Schwelle KANTE_PX/SE, MEHRHEIT);
    zaehlt nur, wenn die MEHRHEIT der guten Fotos mit dieser Richtung die Kante ausserhalb sieht und |D| ueber dem engen Fenster liegt (sonst ist eng
    zustaendig). -> dict(urteil, d_m, schwelle_m, n_fotos, grob=True) oder None."""
    jr = [((je[f].get("je_richtung") or {}).get(name) or {}, je[f]) for f in gut]
    gem = [(x, g) for x, g in jr if "grob_anteil" in x]                       # Fotos, in denen die Richtung gemessen wurde
    vals = [w for w in (_grob_wert(x, g) for x, g in gem) if w is not None]
    if len(vals) < MIN_FOTOS or len(vals) < MEHRHEIT * len(gem): return None
    d = np.array([v for v, _, _ in vals]); mpx = float(np.median([m for _, m, _ in vals]))
    r_m = float(np.median([(r or R_PX_MIN) * m for _, m, r in vals]))
    D = float(np.median(d)); se = 1.4826 * float(np.median(np.abs(d - D))) / np.sqrt(len(d))
    S = max(KANTE_PX * mpx, float(kf(len(d))) * se); sg = np.sign(D) if D else 0.0
    mh = float(np.mean(np.sign(d) == sg)) if sg else 0.0
    if not (abs(D) > max(S, r_m) and mh >= MEHRHEIT): return None
    return dict(urteil="zu klein" if D < 0 else "zu gross", d_m=round(D, 4), schwelle_m=round(max(S, r_m), 4), n_fotos=len(d), grob=True)


def _grob_wert(x, g):
    """(d_m_grob, m_je_px, r_px) eines Fotos oder None. 03.12.2026 VERKUERZUNG an: d_m_grob_3d mit m_je_px_grob_3d (auch der Fensterradius r_m
    in Flaechen-Metern); Feld vorhanden aber None = kein Wert; Bericht ohne 3D-Feld = bisheriger Wert d_m_grob."""
    if VERKUERZUNG == "an" and "d_m_grob_3d" in x:
        if x["d_m_grob_3d"] is None: return None
        return x["d_m_grob_3d"], x.get("m_je_px_grob_3d") or g["m_je_px"], g.get("r_px")
    return None if x.get("d_m_grob") is None else (x["d_m_grob"], g["m_je_px"], g.get("r_px"))


def _richtungs_wert(g, name):
    """(d_m, m_je_px) eines Fotos fuer eine Richtung oder None. 03.12.2026 VERKUERZUNG an (Standard-Feld d_m): Versatz in der Modellflaeche d_m_3d mit
    m_je_px_3d (Schwelle KANTE_PX in Flaechen-Metern); Foto mit 3D-Feldern, aber d_m_3d None (streifender Blick) = kein Wert; Bericht ohne 3D-Felder
    (alt, ohne Hauptpunkt) = bisheriger Wert d_m."""
    x = (g.get("je_richtung") or {}).get(name) or {}
    if VERKUERZUNG == "an" and RICHTUNG_FELD == "d_m" and "d_m_3d" in x:
        if x["d_m_3d"] is None or x.get(RICHTUNG_FELD) is None: return None
        return x["d_m_3d"], x.get("m_je_px_3d") or g["m_je_px"]
    if VERKUERZUNG not in ("an", "aus"): raise ValueError(f"RCPARK_VERKUERZUNG={VERKUERZUNG!r} - erlaubt: an, aus")
    return None if x.get(RICHTUNG_FELD) is None else (x[RICHTUNG_FELD], g["m_je_px"])


def _richtungs_urteil(je, gut, kf):
    """02.12.2026 UMSTELLUNG (Synthetik A1/D2): Urteil je Kantenrichtung statt aus dem Gesamtmedian (der mittelt gegenlaeufige Kanten weg).
    Je Richtung wie urteil() (Median ueber gute Fotos, Schwelle aus KANTE_PX/SE, Mehrheit); Zone: 'zu klein'/'zu gross' wenn eine Richtung
    so urteilt (groesste |d| gewinnt), sonst 'passt' wenn mindestens eine Richtung passt, sonst 'kein Urteil'. -> (urteil, d_m_richtung, je_richtung_urteil)."""
    res = {}
    for name in ("oben", "unten", "links", "rechts"):
        vals = [_richtungs_wert(je[f], name) for f in gut]; vals = [v for v in vals if v is not None]
        if len(vals) < MIN_FOTOS: res[name] = None; continue
        d = np.array([v for v, _ in vals]); mpx = float(np.median([m for _, m in vals]))
        D = float(np.median(d)); mad = float(np.median(np.abs(d - D))); se = 1.4826 * mad / np.sqrt(len(d))
        S = max(KANTE_PX * mpx, float(kf(len(d))) * se); sg = np.sign(D) if D else 0.0
        mh = float(np.mean(np.sign(d) == sg)) if sg else 0.0
        u = "passt"
        if abs(D) > S and mh >= MEHRHEIT: u = "zu klein" if D < 0 else "zu gross"
        res[name] = dict(urteil=u, d_m=round(D, 4), schwelle_m=round(S, 4), n_fotos=len(d))
    for name in ("oben", "unten", "links", "rechts"):                       # 02.12.: schlechtestes Kantenstueck je Richtung (Synthetik B1)
        st = [(je[f].get("je_richtung_stueck") or {}).get(name) for f in gut]; st = [x for x in st if x]
        if not st: continue
        fehlt = [x for x in st if (x.get("fehlt_max") or 0) > FEHLT_MAX]
        vals = [(x["d_m"], je[f]["m_je_px"]) for f in gut for x in [(je[f].get("je_richtung_stueck") or {}).get(name)] if x and x.get("d_m") is not None]
        hinweis = dict(stueck_fehlt_fotos=len(fehlt)) if len(fehlt) >= MIN_FOTOS and len(fehlt) >= MEHRHEIT * len(st) else {}
        if len(vals) >= MIN_FOTOS:
            d = np.array([v for v, _ in vals]); mpx = float(np.median([m for _, m in vals]))
            D = float(np.median(d)); se = 1.4826 * float(np.median(np.abs(d - D))) / np.sqrt(len(d))
            S = max(KANTE_PX * mpx, float(kf(len(d))) * se); sg = np.sign(D) if D else 0.0
            mh = float(np.mean(np.sign(d) == sg)) if sg else 0.0
            if abs(D) > S and mh >= MEHRHEIT and (res.get(name) is None or res[name]["urteil"] == "passt" or abs(D) > abs(res[name]["d_m"])):
                # 02.12.2026 abends GEGENPROBE ECHTE FOTOS (Pruefsatz R3, Code b9b778e4a + dieses Modul, /media/oem/rcdaten/tmp/synth_echt_0212): an V3 (Nullkontrolle)
                # 5 Falschmeldungen allein aus dem Stueckurteil (Laterne/Spitze links -0,11..-0,13, Traufkasten unten +0,13, Ortsteine oben -0,13, Uhr +0,14;
                # Richtungsurteil ueberall 'passt'). Ursache: schlechtestes von vielen KURZEN Stuecken (oft 20-30 Punkte ~ 0,4 m) - echte Steinstruktur/Fugen
                # liefern fast immer eines weit daneben; Synthetik (glatte Flaechen) zeigte das nicht. -> wie Form (30.11.) nur Hinweis, Befund nur mit Schalter.
                stk = dict(urteil="zu klein" if D < 0 else "zu gross", d_m=round(D, 4), schwelle_m=round(S, 4), n_fotos=len(d), stueck=True, **hinweis)
                if STUECK_BEFUND:
                    res[name] = stk; continue
                res[name] = dict(res.get(name) or dict(urteil="kein Urteil", d_m=None, n_fotos=0), stueck_hinweis=stk, **hinweis); continue
        if hinweis:
            res[name] = dict(res.get(name) or dict(urteil="kein Urteil", d_m=None, n_fotos=0), **hinweis)
    gut_g = gute_fotos(je, grob=True)
    for name in ("oben", "unten", "links", "rechts"):                       # 03.12.: grob-dann-fein (Fotokante ausserhalb des engen Fensters)
        g = _grob_urteil(je, gut_g, kf, name)
        if not g: continue
        cur = res.get(name)
        if cur is None or cur["urteil"] == "kein Urteil" or (cur["urteil"] in ("zu klein", "zu gross") and cur["urteil"] == g["urteil"] and abs(g["d_m"]) > abs(cur["d_m"])):
            res[name] = dict(cur or {}, **g, eng=(None if cur is None else cur["urteil"]))
        else:
            res[name] = dict(cur, grob_hinweis=g)                            # eng sieht die Kante (passt) oder widerspricht: eng gilt, grob nur Hinweis
    ausschlag = [(abs(v["d_m"]), n, v) for n, v in res.items() if v and v["urteil"] in ("zu klein", "zu gross")]
    if ausschlag:
        _, n, v = max(ausschlag, key=lambda t: t[0]); return v["urteil"], v["d_m"], res
    if any(v and v.get("stueck_fehlt_fotos") for v in res.values()): return "kante fehlt", None, res   # Modellkante ohne Fotokante (Hinweis, keine Zahl)
    if any(v and v["urteil"] == "passt" for v in res.values()): return "passt", None, res
    return "kein Urteil", None, res


def urteil(je, praez_recall=None, k_se=None):
    """je {foto: groesse-dict aus messen()} (+ optional {foto: (praez, recall)}) -> dict(urteil 'zu klein'|'zu gross'|'passt'|'kein Urteil', d_m, d_px, schwelle_m,
    mehrheit, n_gut, fotos_gut, je_foto {foto: d_m}, r_durch_p). Vorzeichen: - = Modell kleiner als Foto."""
    # 30.11.: k_se = Zahl oder Funktion k(n) (rueckprojektion.k_familie: m gleichzeitige Tests + kleine Fotozahl n, Student-t)
    kf = k_se if callable(k_se) else (lambda n, _k=(K_SE if k_se is None else float(k_se)): _k)
    gut = gute_fotos(je); out = dict(n_fotos=sum(1 for g in je.values() if g and g.get("d_m") is not None), n_gut=len(gut), fotos_gut=gut,
                                     je_foto={f: g.get("d_m") for f, g in sorted(je.items()) if g and g.get("d_m") is not None})
    if praez_recall:
        rp = [r / p for p, r in praez_recall.values() if p and p > 0 and r is not None]
        rpg = [praez_recall[f][1] / praez_recall[f][0] for f in gut if f in praez_recall and praez_recall[f][0]]
        out.update(r_durch_p=round(float(np.median(rp)), 3) if rp else None, r_durch_p_gut=round(float(np.median(rpg)), 3) if rpg else None)
    if len(gut) < MIN_FOTOS:
        # 03.12.2026 grob-dann-fein: eng in keinem guten Foto eine Kante - liegt sie in der Mehrheit ausserhalb des engen Fensters, ist das ein Befund mit Zahl
        gut_g = gute_fotos(je, grob=True); gr = {n_: _grob_urteil(je, gut_g, kf, n_) for n_ in ("oben", "unten", "links", "rechts")}
        aus = [v for v in gr.values() if v]
        if aus:
            v = max(aus, key=lambda x: abs(x["d_m"]))
            return dict(out, urteil=v["urteil"], d_m=v["d_m"], schwelle_m=v["schwelle_m"], je_richtung_urteil=gr, fotos_gut_grob=gut_g, grob=True)
        return dict(out, urteil="kein Urteil", grund=f"{len(gut)} Fotos mit Aussenkante < {MIN_FOTOS}")
    d = np.array([je[f]["d_m"] for f in gut]); dp = np.array([je[f]["d_px"] for f in gut]); mpx = float(np.median([je[f]["m_je_px"] for f in gut]))
    D = float(np.median(d)); mad = float(np.median(np.abs(d - D))); se = 1.4826 * mad / np.sqrt(len(d))
    k_d = float(kf(len(d))); S = max(KANTE_PX * mpx, k_d * se); sg = np.sign(D) if D else 0.0
    mh = float(np.mean(np.sign(d) == sg)) if sg else 0.0
    u = "passt"
    if abs(D) > S and mh >= MEHRHEIT: u = "zu klein" if D < 0 else "zu gross"
    # 29.11.2026 FORMFAMILIE: Kruemmungsanteil c des Abstandsverlaufs (formprofil) ueber dieselben guten Fotos - zaehlt auch unter dem Druckmass
    # 30.11.: nur noch die Messung JE KANTENSTUECK (form_segmente, Feld form_n_stuecke) urteilt; alte Berichte (ganzer Umriss) nur Hinweis
    cc = np.array([je[f]["form_c_px"] for f in gut if je[f].get("form_c_px") is not None])
    if len(cc) >= MIN_FOTOS:
        C = float(np.median(cc)); sc = max(KANTE_PX, float(kf(len(cc))) * 1.4826 * float(np.median(np.abs(cc - C))) / np.sqrt(len(cc))); mc = float(np.mean(np.sign(cc) == np.sign(C))) if C else 0.0
        out.update(form_c_px=round(C, 3), form_c_m=round(C * mpx, 4), form_schwelle_px=round(sc, 3), form_mehrheit=round(mc, 3),
                   form_urteil=("form falsch" if abs(C) > sc and mc >= MEHRHEIT else "form passt"),
                   form_je_stueck=all(je[f].get("form_n_stuecke") for f in gut if je[f].get("form_c_px") is not None))
    # 30.11.2026 LOCH: innere Modellkanten ohne Fotokante, gemessen GEGEN den Aussenrand desselben Teils im selben Foto (Kontrast/Schaerfe des Fotos)
    ll = np.array([je[f]["innen_ohne_kante"] - je[f]["aussen_ohne_kante"] for f in gut
                   if je[f].get("innen_ohne_kante") is not None and je[f].get("aussen_ohne_kante") is not None and (je[f].get("n_innen_rand") or 0) >= N_MIN])
    if len(ll) >= MIN_FOTOS:
        Lm = float(np.median(ll)); sl = float(kf(len(ll))) * 1.4826 * float(np.median(np.abs(ll - Lm))) / np.sqrt(len(ll)); ml = float(np.mean(ll > 0))
        out.update(loch_anteil=round(Lm, 3), loch_schwelle=round(sl, 3), loch_mehrheit=round(ml, 3), loch_n=len(ll),
                   loch_urteil=("loch" if Lm > max(sl, LOCH_MIN) and ml >= MEHRHEIT else "kein loch"))
    u_r, d_r, je_r = _richtungs_urteil(je, gut, kf)                       # 02.12.: Urteil je Richtung (Gesamtmedian ist blind bei gegenlaeufigen Kanten)
    out["je_richtung_urteil"] = je_r
    if all(je[f].get("je_richtung") for f in gut):                          # neue Fotos: Richtungsurteil ist MASSGEBLICH
        out["urteil_gesamtmedian"] = u                                      # alter Wert bleibt sichtbar (nicht maszgeblich)
        u = u_r
        D = d_r if d_r is not None else D
        if u_r in ("kein Urteil", "kante fehlt"): D = float("nan")                           # kein alter Gesamtwert als Ersatz (Farbfuge wuerde sonst durchrutschen)
    return dict(out, urteil=u, d_m=(round(D, 4) if D == D else None), d_px=round(float(np.median(dp)), 2), mad_m=round(mad, 4), schwelle_m=round(S, 4), m_je_px=round(mpx, 5),
                mehrheit=round(mh, 3), konstanten=dict(KANTE_PX=KANTE_PX, K_SE=K_SE, k_se=round(k_d, 3), MEHRHEIT=round(MEHRHEIT, 3), N_MIN=N_MIN))


WIRK_MIN_PX = 0.5   # 02.12.2026: Richtung zaehlt fuer die Wirkprobe nur, wenn die Probe-Verschiebung dort >= 0,5 px Kantenversatz bewirkt


def wirkprobe_schaetzung(paare, delta):
    """02.12.2026 EICHUNG PER WIRKPROBE (Nutzer: "pro Foto den gemessenen Kantenversatz vor und nach dem Update gegen die Verschiebung des Modells",
    Synthetik G1/L1: Tiefe zeigt sich nur in Schraegsicht, je Foto und Kante mit anderem Vorzeichen/Betrag). Generisch fuer JEDEN Bauparameter:
    paare = {foto: (messen(Modell mit Parameter p), messen(Modell mit p + delta))}. Je Foto und erwarteter Kante (je_kante, 03.12.), sonst Richtung
    (je_richtung), sonst Stueck (je_richtung_stueck):
    Empfindlichkeit s = (d_probe - d_basis) / delta [m Versatz je m Parameter]; Schaetzung Delta = -sum(s d) / sum(s^2) ueber alle (Foto, Richtung) mit
    |s delta| >= WIRK_MIN_PX px. -> dict(korrektur_m, se_m, n, urteil 'messbar'/'unmessbar') ; Parameter_neu = p + korrektur_m."""
    S, D = [], []
    for f, (b, pr) in paare.items():
        if not b or not pr: continue
        mpx = b.get("m_je_px") or pr.get("m_je_px")
        # 03.12.2026 BAUART-KANTEN: je erwarteter Kante (je_kante, gleiche Kanten-id in Basis und Probe) vor je Richtung vor je Stueck - je Foto die
        # feinste vorhandene Gliederung mit Beitrag
        for feld in ("je_kante", "je_richtung", "je_richtung_stueck"):
            n0 = len(S); xb, xp = b.get(feld) or {}, pr.get(feld) or {}
            for r in (sorted(set(xb) & set(xp)) if feld == "je_kante" else ("oben", "unten", "links", "rechts")):
                vb = (xb.get(r) or {}).get("d_m"); vp = (xp.get(r) or {}).get("d_m")
                if vb is None or vp is None or not mpx: continue
                s_ = (vp - vb) / delta
                if abs(s_ * delta) >= WIRK_MIN_PX * mpx: S.append(s_); D.append(vb)
            if feld == "je_kante" and len(S) > n0: break
            if S and feld == "je_richtung": break
    if len(S) < MIN_FOTOS: return dict(urteil="unmessbar", n=len(S), korrektur_m=None, se_m=None)
    S, D = np.array(S), np.array(D); k = -float(S @ D) / float(S @ S)
    r = D + S * k; se = float(np.sqrt(max(float(r @ r) / max(1, len(S) - 1), 0.0) / float(S @ S)))
    return dict(urteil="messbar", n=int(len(S)), korrektur_m=round(k, 4), se_m=round(se, 4))


def urteil_aus_bericht(je_teil, fotos=None, k_se=None):
    """teil_fotoform-Bericht eines Teils {foto: e} -> urteil() (liest e['groesse'], e['praez'], e['recall']); fotos = nur diese (gemeinsamer Satz); None ohne Groessenfelder."""
    E = {f: e for f, e in je_teil.items() if not f.startswith("_") and isinstance(e, dict) and (fotos is None or f in fotos)}
    import rueckprojektion as _RP   # 03.12.2026: Kamera-Lage am Teil > Druckmass (Feld kamera_m) -> Foto zaehlt auch fuer die Richtung nicht (eine Regel)
    E = {f: e for f, e in E.items() if not _RP.kamera_zu_ungenau(e)}
    G = {f: e.get("groesse") for f, e in E.items() if e.get("groesse")}
    if not G: return None
    return urteil(G, {f: (e.get("praez"), e.get("recall")) for f, e in E.items() if "praez" in e}, k_se=k_se)
