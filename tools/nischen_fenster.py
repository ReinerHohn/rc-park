#!/usr/bin/env python3
"""nischen_fenster.py - FENSTER IN NISCHEN als zwei Ebenen aus dem feinen Wandbild + Ebenen-Sweep (21.11.2026, Kettenstufe 'bauplan' nach fenster_tiefe_tor.py).

Anlass (Schwabentor von null, Stadtseite f00): zwei Rundbogenfenster sitzen je in einer flachen Rundbogennische. Der Erkenner (fassade_parsing, OWLv2) meldet beides als
Kasten - die Nische (~2 m breit, 3 Stimmen) und das innere Fenster (~0,6 m, 3-5 Stimmen). Die Kette hatte daraus nur EIN Rechteckfenster gemacht:
  - fenster_aus_parsing nahm keinen der Kaesten (Stimmenschwelle), fenster_tiefe_tor ergaenzte nur innere Kaesten und urteilte ueber den 0,5-m-Ring um das kleine Fenster -
    der liegt aber zum grossen Teil IN der Nische und an ihren unsicheren Laibungskanten (Ring 0,68 < 0,70 links -> nicht ergaenzt, 0,71 rechts -> ergaenzt);
  - die Nische (aeussere Ebene) kam nirgends vor, darum hiess die 0,59 m breite Fensteroeffnung im Handvergleich 'Nische'; Bogenform gab es nicht (Rechteck).
Methode (KERNMETHODE, WANDBILD = BAUPLAN; Erkennen = nur Zone):
 1. ZONEN: Erkennerkaesten 'fenster'/'bogen' (>= --min_stimmen) und die schon gelisteten Fenster; Kaesten mit IoU > 0,5 werden eine Zone.
    PAAR = aeussere Zone, die genau EINE innere Zone enthaelt (innere Mitte drin, >= 90 % ihrer Flaeche drin, Flaeche <= --flaeche_max_anteil der aeusseren).
 2. FORM je Ebene aus den Kanten des 1-cm-Wandbilds (fassade_fein/ortho_fNN.png): Kandidaten = staerkste Spitzen der MEDIAN-Gradientenprofile (Laibungen |d/du|,
    Sohlbank und Scheitel |d/dz|), gesucht je +-25 % der Zonengroesse um die Kastenkante (die Zone sagt nur WO). Mass = Anteil des Umrisses auf Bildkanten
    (Normalengradient > --kante x Rauschen der Zone). Stufe 1 Laibungen + Sohlbank, Stufe 2 Scheitel + Formfamilie (gerade, rund, stich, korb gedrueckt/ueberhoeht,
    spitz; Kaempfer im 2-cm-Raster); die reichere Form gewinnt nur mit > 2 Standardfehlern mehr Anteil. Unter --anteil_min keine Form (kein Urteil ohne Kante).
 3. TIEFE je Ebene aus dem Ebenen-Sweep (fassade/tiefe_fNN.npz, nur sichere Zellen): Nische = Median im Nischenring (Nische ohne Fenster) gegen den Wandring aussen
    (0,1-0,4 m um die Nische); sie gilt nur, wenn sie mindestens --nische_min HINTER der Wand liegt. Fenster = Median im Fenster gegen den Nischengrund; liefert
    der Sweep dort nichts Plausibles (zu wenig sichere Zellen, Glas/Laden ohne Textur: Wert vor der Wand oder > 1 m), steht 'tiefe_quelle': 'ANNAHME ...'.
Ausgabe: fenster_auto.json neu (Eingang als fenster_auto_vor_nischen.json daneben): je Paar EIN Eintrag = Fensteroeffnung (u0,u1,z0,z1, bogen{form,kaempfer,scheitel},
  tiefe) mit 'nische' {u0,u1,z0,z1,bogen,tiefe}; ueberlappende alte Eintraege derselben Fassade fallen weg. Bericht nischen_fenster.json, Bild nischen_fenster_<fid>.jpg.
Aufruf:  nischen_fenster.py <fenster_auto.json> <fassade-ordner (elemente.json, tiefe_fNN.npz, vorbauten_fNN.json)> <fassade_fein-ordner> [--nur f00] [--aus ordner]
rc 0 = mindestens ein Paar oder ein Einzelfenster vermessen, 3 = nichts (nichts geaendert).
NACHTRAG 21.11.2026 spaet (Nutzer "Das ist noch nicht gut", neben_eigen__IMG_20261106_113231: im Modell zwei flache Rechtecke statt Rundbogenfenster):
 Lauf 1121s fand nur EIN Paar - der Erkenner hatte fuer die LINKE Nische keinen Kasten, das linke Fenster (fenster_tiefe_tor) blieb ein Rechteck ohne Nische.
 4. EINZELFENSTER: jedes gelistete Fenster ohne Paar bekommt seinen Umriss/Formfamilie ebenfalls aus den Bildkanten; hat dieselbe Wand ein vermessenes GESCHWISTER
    (Breite, Hoehe, Sohlbank je +-25 %), ist dessen Nische - verschoben - die SUCHZONE fuer eine Nische hier (Umriss und Tiefe nur aus Kanten/Sweep an dieser Stelle).
 5. FORMFAMILIE AUS >= 3 FOTOS: jeder Umriss wird bei fester Lage an den Einzelfoto-Orthos (fassade_fein/ortho_fNN_einzeln/, fassade_ortho --einzeln) geprueft;
    je Foto eine Stimme (einfachste Familie im Gleichstand, nur bei >= --anteil_min Kantenstuetze). Gilt die Familie mit den meisten Stimmen, wenn >= 3; sonst
    bleibt die Wandbild-Form mit 'form_unsicher'. Pruefung des GEBAUTEN: tools/fenster_form_tor.py.
NACHTRAG 24.11.2026 (modelle/WEG_HAND_ZU_KETTE.md Punkt 2, Nutzerplan "belegte Form typisiert bauen, unsicheres Mass als ANNAHME, nie verwerfen";
 Nutzer "Alle Masse muessen aus Fotos kommen"): Schwabentor f00 zb - beide Blendnischen (rund, 10/20 und 8/15 Einzelfotos) fielen weg, weil der Wandring
 auf glattem Putz nur 15-18 % sichere Sweep-Zellen hatte. Jetzt: (a) weiter Wandring 0,1-1,0 m (ohne andere Kaesten) als zweite SWEEP-Messung;
 (b) Form aus >= 3 Fotos belegt, Tiefe trotzdem unmessbar -> Nische gebaut, Tiefe = Sweep-Mass eines Geschwisters derselben Wand (ANNAHME) oder
 Platzhalter Druckmindestmass (ANNAHME_PLATZHALTER); laibung_aus_fotos misst danach die Nischenlaibung aus Schraegfotos und ersetzt die ANNAHME.
 Gemessen flach (Sweep sicher, < --nische_min) bleibt "ohne Nische". Guard Wanddicke/Mindestmass: bauteile.nische_tiefe_guard. Test: tools/test_nische_annahme.py.
NACHTRAG 26.11.2026 (Kettenlauf 1122zi2, fenster_form_tor 6 x FALSCH 'gebaut gerade, Fotos rund' an Rechteck-Schlitzen 0,1-0,4 m, Fotos zeigen geraden Sturz):
 waehle() nahm im Gleichstand des GANZEN Umrisses 'rund' vor 'gerade'; bei schmaler Oeffnung unterscheiden sich die Familien nur im kleinen Band ueber dem
 Kaempfer. Jetzt gilt ein Bogen gegen das Rechteck nur mit mehr Normalengradient im Band (bogen_belegt, Welch > 2 SE). Test: tools/test_form_band.py (--alt = rote Probe).
 Folge: Zonen, deren Mitte in einer GEBAUTEN Oeffnung (audit/oeffnungen_auto.json neben der Fensterliste) liegt, fallen weg - im Tor sehen die Fotos das Haus
 dahinter (f01 z 2,0-2,7: Fenster 0,25 m; vorher nur zufaellig ueber den rund-Gleichstand verworfen). durchblick_umrisse/in_durchblick.
"""
import sys, os, json, argparse, shutil, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))         # 04.12.2026: gestalt_quelle (Aufruf mit python -I ohne Skriptordner im Pfad)
try: import bild_cache; bild_cache.installieren()   # 05.12.2026 LZ1: grosse Orthos nur einmal entkodieren (RCPARK_BILD_CACHE_MB=0 = aus)
except Exception as _e: print(f'WARNUNG bild_cache nicht installiert ({type(_e).__name__}: {str(_e)[:80]}) - Bilder werden jedes Mal neu gelesen', flush=True)

SUCH = 0.25          # Suchspanne um eine Kastenkante, Anteil der Zonengroesse (der Erkennerkasten trifft die Kante nur ungefaehr: Schwabentor 5-20 %)
GLEICH = 0.03        # Formfamilien mit < 3 % weniger Kantenstuetze gelten als gleich gut -> die einfachere bleibt (rund vor stich/korb/spitz)
FORMEN = ("gerade", "rund", "stich", "korb", "spitz")


# ---------------------------------------------------------------- Bildgradienten im Wandraster
class Bild:
    """Grauwertbild einer Wand (1 Pixel = zelle m; Spalte = (u - u0)/zelle, Zeile = (z1 - z)/zelle) mit Gradient d/du und d/dz."""
    def __init__(self, grau, u0, z1, zelle, glatt=1.5):
        from scipy import ndimage as ndi
        g = ndi.gaussian_filter(np.asarray(grau, np.float32), glatt)
        self.gu = ndi.sobel(g, axis=1) / 8.0; self.gz = -ndi.sobel(g, axis=0) / 8.0      # Zeile waechst nach unten -> d/dz = -d/dZeile
        self.u0, self.z1, self.c = float(u0), float(z1), float(zelle); self.H, self.W = g.shape
        self.belegt = ndi.binary_erosion(np.asarray(grau) > 0, iterations=3)       # 0 = keine Fotozelle (fassade_fein) - dort keine Kanten werten
        G = np.hypot(self.gu, self.gz)[self.belegt]; self.g_med = float(np.median(G)) if G.size else 0.0      # Gradientenmass der GANZEN Wand (Kontrast-Bezug)

    def ij(self, u, z): return (self.z1 - np.asarray(z, float)) / self.c, (np.asarray(u, float) - self.u0) / self.c

    def profil(self, A, u0, u1, z0, z1, achse):
        """MEDIAN von |A| im Kasten je Spalte (achse 'u') oder je Zeile ('z') und die Koordinaten dazu. Median statt Mittel: eine echte Laibung/Sohlbank
        laeuft durch fast alle Zeilen/Spalten, eine schraege Stoerlinie (Mast, Kabel, Ortho-Naht; Schwabentor f00) nur durch wenige."""
        i0, j0 = self.ij(u0, z1); i1, j1 = self.ij(u1, z0)
        i0, i1 = int(np.clip(round(i0), 0, self.H)), int(np.clip(round(i1), 0, self.H)); j0, j1 = int(np.clip(round(j0), 0, self.W)), int(np.clip(round(j1), 0, self.W))
        S = np.abs(A[i0:i1, j0:j1])
        if S.size == 0: return np.zeros(0), np.zeros(0)
        if achse == "u": return np.median(S, axis=0), self.u0 + self.c * np.arange(j0, j1)
        return np.median(S, axis=1), self.z1 - self.c * np.arange(i0, i1)

    def rauschen(self, u0, u1, z0, z1):
        """Median-Gradient der belegten Pixel im Kasten (Bezug fuer 'Kante': glatter Putz ~0,3, Bruchstein mehr)."""
        i0, j0 = self.ij(u0, z1); i1, j1 = self.ij(u1, z0)
        i0, i1 = int(np.clip(round(i0), 0, self.H)), int(np.clip(round(i1), 0, self.H)); j0, j1 = int(np.clip(round(j0), 0, self.W)), int(np.clip(round(j1), 0, self.W))
        m = self.belegt[i0:i1, j0:j1]; G = np.hypot(self.gu[i0:i1, j0:j1], self.gz[i0:i1, j0:j1])[m]
        return float(np.median(G)) if G.size > 0.5 * m.size and G.size else None

    def probe(self, A, u, z):
        from scipy.ndimage import map_coordinates
        i, j = self.ij(u, z); return map_coordinates(A, [np.atleast_1d(i), np.atleast_1d(j)], order=1, mode="nearest")

    def ausschnitt(self, A, u0, u1, z0, z1):
        i0, j0 = self.ij(u0, z1); i1, j1 = self.ij(u1, z0)
        i0, i1 = int(np.clip(i0, 0, self.H)), int(np.clip(i1, 0, self.H)); j0, j1 = int(np.clip(j0, 0, self.W)), int(np.clip(j1, 0, self.W))
        return A[i0:i1, j0:j1]


def umriss(form, uL, uR, zs, zk, zt, schritt=0.01, nur_oben_ab=None):
    """Punkte (u, z) und Normalen (nu, nz) des Umrisses einer Oeffnung: Laibung links/rechts von zs bis Kaempfer zk, oberer Abschluss bis Scheitel zt, Sohlbank bei zs.
    nur_oben_ab: nur der Teil oberhalb dieser Hoehe (Formvergleich).
    05.12.2026 Laufzeit LZ1 (Lauf auto12050603, bauplan_nischen_fenster 113 s bei GPU 0 %; cProfile: umriss 123 395 Aufrufe, 11,7 Mio. np.linspace/np.linalg.norm je
    Segment): ohne Python-Schleife ueber die Segmente - gleiche Formeln, Reihenfolge und Gleitkommaoperationen, Ergebnis BITGLEICH zur Schleifenfassung
    (tools/test_umriss_vektor.py, Referenz dort). Kein GPU-Port: Arrays von < 200 Punkten, Kernelstart waere teurer als die Rechnung."""
    a = (uR - uL) / 2; m = (uL + uR) / 2; h = zt - zk
    if form == "gerade": oben = np.array([(uL, zt), (uR, zt)], float); zk = zt
    else:
        t = np.linspace(np.pi, 0, max(9, int(np.pi * max(a, h) / schritt)))
        if form == "rund": oben = np.c_[m + a * np.cos(t), zk + a * np.sin(t)]
        elif form == "korb": oben = np.c_[m + a * np.cos(t), zk + h * np.sin(t)]
        elif form == "stich":
            R = (a * a + h * h) / (2 * h); zc = zt - R; w0 = np.arcsin(min(a / R, 1.0)); x = np.linspace(-w0, w0, len(t))
            oben = np.c_[m + R * np.sin(x), zc + R * np.cos(x)]
        elif form == "spitz":                                              # zwei Kreisboegen, Mittelpunkte auf Kaempferhoehe (lanzett/gleichseitig je nach h)
            r = (a * a + h * h) / (2 * a); x0 = uL + r; x1 = uR - r; wl = np.arcsin(min(h / r, 1.0)); xa = np.linspace(0, wl, len(t) // 2); xb = np.linspace(wl, 0, len(t) // 2)
            oben = np.r_[np.c_[x0 - r * np.cos(xa), zk + r * np.sin(xa)], np.c_[x1 + r * np.cos(xb), zk + r * np.sin(xb)]]
        else: raise ValueError(form)
    zug = np.r_[np.array([(uL, zs), (uL, zk)], float), oben.reshape(-1, 2), np.array([(uR, zk), (uR, zs), (uL, zs)], float)]
    p = zug[:-1]; q = zug[1:]; d = q - p; L = np.sqrt(d[:, 0] * d[:, 0] + d[:, 1] * d[:, 1])
    k = L >= 1e-6; p, d, L = p[k], d[k], L[k]                               # dicht abtasten, Normale = Tangente gedreht (Segmente < 1e-6 m entfallen)
    n = np.maximum(1, (L / schritt).astype(np.int64)); tot = int(n.sum())
    if tot == 0: P = np.array([])
    else:
        sg = np.repeat(np.arange(len(n)), n); i = np.arange(tot) - np.repeat(np.cumsum(n) - n, n); s = (i * (1.0 / n[sg]))[:, None]    # np.linspace(0, 1, n, endpoint=False) = i * (1/n)
        X = p[sg] + s * d[sg]; T = d[sg] / L[sg][:, None]; P = np.c_[X[:, 0], X[:, 1], T[:, 1], -T[:, 0]]
    if nur_oben_ab is not None: P = P[P[:, 1] >= nur_oben_ab - 1e-9]
    return P


def spitzen(prof, achse, lo, hi, k=3, abstand=0.03):
    """Lagen der k staerksten Spitzen eines Profils im Bereich [lo, hi] (Mindestabstand 'abstand' m; achse = Koordinate je Profilwert)."""
    m = np.flatnonzero((achse >= lo) & (achse <= hi)); out = []
    for i in m[np.argsort(-prof[m])]:
        if all(abs(achse[i] - x) >= abstand for x in out): out.append(float(achse[i]))
        if len(out) == k: break
    return out


def stuetze(B, P, schwelle):
    """Kantenstuetze eines Umrisses: (Anteil der Umrisspunkte P (u, z, nu, nz) mit Normalengradient > schwelle, Mittel des Normalengradienten)."""
    if len(P) == 0: return 0.0, 0.0
    v = np.abs(B.probe(B.gu, P[:, 0], P[:, 1]) * P[:, 2] + B.probe(B.gz, P[:, 0], P[:, 1]) * P[:, 3]); ok = B.probe(B.belegt.astype(np.float32), P[:, 0], P[:, 1]) > 0.5
    if ok.mean() < 0.8: return 0.0, 0.0                                   # Umriss liegt zu > 20 % ausserhalb der Fotozellen - kein Urteil
    return float((v[ok] > schwelle).mean()), float(v[ok].mean())


def _ohne_innen(P, innen):
    """Umrisspunkte ohne das Stueck vor/an einem inneren Fenster (dessen Kanten gehoeren nicht zur Nische)."""
    if innen is None: return P
    return P[~((P[:, 0] > innen[0] - 0.04) & (P[:, 0] < innen[1] + 0.04) & (P[:, 1] < innen[3] + 0.04))]


# 16.12.2026 P-N (Nutzer-/Wahlbefund zone:fenster_f00_u22_z235-254 'lage', Lauf kurz_20261216_092156: rechtes Rundbogenfenster Nord f00 sitzt seitlich
# versetzt im Blendbogen). Gemessen: die rechte NISCHENLAIBUNG rastete auf die Aussenkante der Fenster-GEWAENDESTUFE (u 2,63, Gradient 8,8) statt auf die
# weiche Nischenkante (u 3,39, Gradient 2,8; Licht von links) - Nische 1,28..2,64 (Mitte 1,96) statt ~1,28..3,39 (Mitte ~2,33), Fenster 0,25 m neben der
# Bogenmitte. KLASSE: Stufe 1 waehlt die Laibungen eines RAHMENS (Nische um ein Anbauteil) einzeln nach Kantenstuetze im Rechteck-Unterteil, ohne Bezug zur
# Mittellinie seines eigenen Bogens; eine staerkere innere Stufe (Gewaende, Rahmenprofil) gewinnt gegen die schwaechere Aussenkante. Abhilfe (generisch):
# die Mittellinie des Bogens wird aus den Fotokanten gemessen (Spiegelsymmetrie des Gradientenbetrags im Bogenband UEBER dem Anbauteil, bogen_achse) und
# die Laibungspaare muessen ihre Mitte darauf haben (+- ACHSE_TOL); gespiegelte Laibungskandidaten kommen hinzu und werden wie alle an den Kanten gewertet.
# Ohne belastbare Achse (Korrelation < ACHSE_KORR_MIN, Bogenband zu klein) gilt das alte Verfahren (r['achse'] sagt warum). Test: tools/test_nische_bogenachse.py.
ACHSE_KORR_MIN = 0.3     # ANNAHME: Spiegelkorrelation des Gradientenbetrags ab 0,3 = Bogen traegt eine Achse (gemessen 16.12.: Nischen f00 0,46-0,95 in 5 Orthos; Putz ohne Bogen < 0,2)
ACHSE_TOL = 0.06         # m: Laibungsmitte gegen gemessene Bogenachse (Streuung der Achse ueber 4 Einzelfoto-Orthos 0,02-0,04 m, Raster 1 cm; 16.12.)


def bogen_achse(B, kasten, innen=None, korr_min=ACHSE_KORR_MIN):
    """Mittellinie eines Rahmenbogens aus den Bildkanten: Achse u, an der der Gradientenbetrag im Bogenband (ueber dem Anbauteil 'innen' bzw. obere
    Zonenhaelfte bis Scheitelsuche) am besten spiegelsymmetrisch ist (Pearson-Korrelation linke gegen gespiegelte rechte Haelfte). Gesucht wird nur in der
    Zonenmitte +- SUCH x Breite (die Zone sagt WO). Liefert dict(achse, korrelation, zweite) oder dict(fehler=...)."""
    u0, u1, z0, z1 = kasten; w, h = u1 - u0, z1 - z0
    zlo = (innen[3] + 0.05) if innen is not None else z0 + 0.5 * h
    zhi = z1 + SUCH * h
    if zhi - zlo < 0.1: return dict(fehler="Bogenband zu niedrig")
    i0, j0 = B.ij(u0 - SUCH * w, zhi); i1, j1 = B.ij(u1 + SUCH * w, zlo)
    i0, i1 = int(np.clip(round(float(i0)), 0, B.H)), int(np.clip(round(float(i1)), 0, B.H)); j0, j1 = int(np.clip(round(float(j0)), 0, B.W)), int(np.clip(round(float(j1)), 0, B.W))
    G = (np.hypot(B.gu, B.gz) * B.belegt)[i0:i1, j0:j1]
    if G.size == 0: return dict(fehler="Bogenband ohne Fotozellen")
    erg = []; mitte = (u0 + u1) / 2
    for m in np.arange(mitte - SUCH * w, mitte + SUCH * w + 1e-9, B.c):
        jc = int(round((m - B.u0) / B.c)) - j0; half = min(jc, G.shape[1] - 1 - jc)
        if half < max(10, int(0.25 * w / B.c)): continue
        L = G[:, jc - half:jc][:, ::-1].ravel(); R = G[:, jc + 1:jc + 1 + half].ravel()
        if L.std() == 0 or R.std() == 0: continue
        erg.append((float(np.corrcoef(L, R)[0, 1]), float(m)))
    if not erg: return dict(fehler="keine Achse pruefbar")
    erg.sort(reverse=True); r = dict(achse=round(erg[0][1], 3), korrelation=round(erg[0][0], 3))
    if erg[0][0] < korr_min: r["fehler"] = f"Bogen nicht symmetrisch belegt (Korrelation {erg[0][0]:.2f} < {korr_min})"
    return r


def form_aus_kanten(B, kasten, innen=None, anteil_min=0.5, kante=4.0, k=5):
    """Gestalt einer Oeffnung/Nische aus den Bildkanten in der Zone 'kasten' (u0, u1, z0, z1); die Zone sagt nur WO.
    Kandidaten je Kante: die k staerksten Spitzen der Median-Gradientenprofile im Suchbereich (Laibungen |d/du| im unteren Teil, Sohlbank |d/dz| quer,
    Scheitel |d/dz| in der Mitte). Gewertet wird immer der Anteil des Umrisses auf Bildkanten (Normalengradient > kante x Rauschen der Zone) - eine
    Stoerlinie traegt so nur ihre Kreuzungspunkte bei. Stufe 1: Laibungen + Sohlbank am unteren, geraden Teil; Stufe 2: Scheitel, Formfamilie, Kaempfer am
    ganzen Umriss. innen = Kasten eines inneren Fensters: Suchbereiche und Umriss sparen ihn aus.
    Liefert dict(u0, u1, z0, z1, bogen{form, kaempfer, scheitel}, anteil, stuetzen{form: anteil}) und 'fehler', wenn anteil < anteil_min."""
    u0, u1, z0, z1 = kasten; w, h = u1 - u0, z1 - z0
    rs = B.rauschen(u0 - SUCH * w, u1 + SUCH * w, z0 - SUCH * h, z1 + SUCH * h)
    if rs is None: return dict(fehler="Zone ohne Fotozellen im Wandbild")
    thr = kante * max(rs, 0.05)
    pu, au = B.profil(B.gu, u0 - SUCH * w, u1 + SUCH * w, z0 + 0.1 * h, z0 + 0.5 * h, "u")
    li_hi, re_lo = u0 + SUCH * w, u1 - SUCH * w
    if innen is not None: li_hi = min(li_hi, innen[0] - 0.08); re_lo = max(re_lo, innen[1] + 0.08)     # > Aussparung 4 cm + Glaettung: sonst faellt eine Laibung in die Aussparung und zaehlt nicht mit
    UL = spitzen(pu, au, u0 - SUCH * w, li_hi, k); UR = spitzen(pu, au, re_lo, u1 + SUCH * w, k)
    if not UL or not UR: return dict(fehler="keine Laibungskanten")
    ax = bogen_achse(B, kasten, innen) if innen is not None else None      # 16.12.2026 P-N: Rahmen um ein Anbauteil -> Laibungen auf die Bogenachse beziehen
    paar_ok = lambda uL, uR: True
    if ax is not None and "fehler" not in ax:
        m_ = ax["achse"]
        UL = UL + [x for x in (2 * m_ - y for y in UR) if u0 - SUCH * w <= x <= li_hi and all(abs(x - q) >= 0.03 for q in UL)]
        UR = UR + [x for x in (2 * m_ - y for y in UL) if re_lo <= x <= u1 + SUCH * w and all(abs(x - q) >= 0.03 for q in UR)]
        if any(abs((a_ + b_) / 2 - m_) <= ACHSE_TOL for a_ in UL for b_ in UR): paar_ok = lambda uL, uR: abs((uL + uR) / 2 - m_) <= ACHSE_TOL
        else: ax = dict(ax, fehler="kein Laibungspaar auf der Bogenachse - altes Verfahren")
    if innen is None: pz, az = B.profil(B.gz, u0 + 0.15 * w, u1 - 0.15 * w, z0 - SUCH * h, z1 + SUCH * h, "z")
    else:                                                                 # Sohlbank der Nische neben dem Fenster
        pa, az = B.profil(B.gz, u0 + 0.05 * w, innen[0] - 0.04, z0 - SUCH * h, z1 + SUCH * h, "z"); pb, _ = B.profil(B.gz, innen[1] + 0.04, u1 - 0.05 * w, z0 - SUCH * h, z1 + SUCH * h, "z")
        pz = np.maximum(pa, pb) if pa.size and pb.size and len(pa) == len(pb) else (pa if pa.size else pb)
    ZS = spitzen(pz, az, z0 - SUCH * h, z0 + SUCH * h, k)
    if not ZS: return dict(fehler="keine Sohlbankkante")
    zh = z0 + 0.5 * h; best = None                                         # Stufe 1: Rechteck-Unterteil (Laibungen bis zur Kastenmitte + Sohlbank)
    for uL in UL:
        for uR in UR:
            if uR - uL < 0.1 or not paar_ok(uL, uR): continue
            for zs in ZS:
                if zh - zs < 0.1: continue
                P = umriss("gerade", uL, uR, zs, zh, zh, schritt=0.02); s_ = stuetze(B, _ohne_innen(P[P[:, 1] < zh - 0.005], innen), thr)
                if best is None or s_ > best[0]: best = (s_, uL, uR, zs)
    if best is None: return dict(fehler="keine Laibungen/Sohlbank")
    _, uL, uR, zs = best; a = (uR - uL) / 2; mitte = (uL + uR) / 2
    pm, am = B.profil(B.gz, mitte - 0.15 * a, mitte + 0.15 * a, z0 - SUCH * h, z1 + SUCH * h, "z")
    ZT = spitzen(pm, am, z1 - SUCH * h if innen is None else max(z1 - SUCH * h, innen[3] + 0.05), z1 + SUCH * h, k)
    best = None                                                            # Stufe 2: Scheitel + Formfamilie + Kaempfer am ganzen Umriss
    for zt in ZT:
        if zt - zs < 0.2: continue
        st = familien(B, uL, uR, zs, zt, thr, innen)
        if not st: continue
        top = max(v[0] for v in st.values())
        if best is None or top > best[0]: best = (top, zt, st)
    if best is None: return dict(fehler="keine Scheitelkante / keine Formfamilie passt")
    top, zt, st = best; form = waehle(st); zk = st[form][1]; an = st[form][0][0]
    r = dict(u0=round(uL, 3), u1=round(uR, 3), z0=round(zs, 3), z1=round(zt, 3), bogen=dict(form=form, kaempfer=round(zk, 3), scheitel=round(zt, 3)),
             anteil=round(an, 2), stuetzen={f: round(v[0][0], 2) for f, v in st.items()}, kaempfer_je_form={f: round(v[1], 3) for f, v in st.items()}, kante_schwelle=round(thr, 2))
    if ax is not None:
        r["achse"] = ax
        if innen is not None and "fehler" not in ax:                       # Bezug des Anbauteils auf die Mittellinie seines Rahmens (gemessen, nicht gesetzt)
            r["anbau_versatz"] = round((innen[0] + innen[1]) / 2 - ax["achse"], 3)
    if an < anteil_min: r["fehler"] = f"nur {an:.0%} des Umrisses auf Bildkanten (< {anteil_min:.0%})"
    return r


def familien(B, uL, uR, zs, zt, thr, innen=None):
    """Bei FESTEN Laibungen uL/uR, Sohlbank zs und Scheitel zt je Formfamilie den Kaempfer mit der hoechsten Kantenstuetze: {form: ((anteil, mittel), kaempfer, n_punkte)}."""
    a = (uR - uL) / 2; st = {}
    for f in FORMEN:
        if f == "gerade": kand = [zt]
        elif f == "rund": kand = [zt - a] if zt - a > zs + 0.05 else []
        elif f == "stich": kand = list(np.arange(max(zs + 0.05, zt - a + 0.02), zt - 0.04, 0.02))
        elif f == "korb": kand = [z_ for z_ in np.arange(max(zs + 0.05, zt - 1.5 * a), zt - 0.04, 0.02) if abs(zt - z_ - a) > 0.01]   # Ellipse gedrueckt ODER ueberhoeht (senkrechter Ansatz)
        else: kand = list(np.arange(max(zs + 0.05, zt - 1.5 * a), zt - a - 0.02, 0.02))     # spitz: Pfeil bis 1,5 x halbe Breite
        for zk in kand:
            P_ = _ohne_innen(umriss(f, uL, uR, zs, zk, zt, schritt=0.02), innen); s_ = stuetze(B, P_, thr)
            if s_ > st.get(f, ((-1, -1), 0, 0))[0]: st[f] = (s_, float(zk), len(P_))
    for f, (s_, zk, n_) in list(st.items()):                               # 26.11.2026 BAND: Stuetze nur dort, wo sich Bogen und Rechteck unterscheiden (z >= Kaempfer)
        if f == "gerade": continue
        Pb = _ohne_innen(umriss(f, uL, uR, zs, zk, zt, schritt=0.02, nur_oben_ab=zk), innen); Pg = _ohne_innen(umriss("gerade", uL, uR, zs, zt, zt, schritt=0.02, nur_oben_ab=zk), innen)
        st[f] = (s_, zk, n_, dict(bogen=_normalen(B, Pb), gerade=_normalen(B, Pg)))
    return st


def _normalen(B, P):
    """(Mittel, Varianz, Anzahl) des Normalengradienten |grad . n| auf den belegten Umrisspunkten P - ohne Schwelle (der Anteil ueber der Kantenschwelle
    ist bei kontrastreicher, geglaetteter Kante fuer Bogen UND Rechteck ~1 und trennt nicht)."""
    if len(P) == 0: return (0.0, 0.0, 0)
    v = np.abs(B.probe(B.gu, P[:, 0], P[:, 1]) * P[:, 2] + B.probe(B.gz, P[:, 0], P[:, 1]) * P[:, 3]); ok = B.probe(B.belegt.astype(np.float32), P[:, 0], P[:, 1]) > 0.5
    v = v[ok]; return (float(v.mean()), float(v.var()), int(v.size)) if v.size >= 3 else (0.0, 0.0, 0)


def bogen_belegt(v):
    """26.11.2026 (Kettenlauf 1122zi2, fenster_form_tor: sechs rechteckige Schlitze/Luken 0,1-0,4 m breit 'FALSCH, Fotos rund' - Fotos IMG_20261106_113536 u. a.: gerader Sturz):
    Am ganzen Umriss unterscheiden sich Rundbogen und Rechteck nur im oberen Band (z >= Kaempfer); bei schmaler Oeffnung (halbe Breite 5-7 cm) ist das ein
    kleiner Teil des Umrisses, und Glaettung/Laibungsschatten tragen beide Formen gleich (Anteil 0,57 : 0,57) - der Gleichstand fiel bisher auf 'rund'. Ein Bogen
    gilt gegen das Rechteck nur, wenn der mittlere Normalengradient auf SEINEM Bandumriss den auf dem Rechteck im selben Band (Laibungsenden + Sturz) um
    > 2 Standardfehler (Welch) uebersteigt: liegt der Bogen auf der Kante, schneidet das Rechteck die Ecken in der Wand; liegt das Rechteck darauf, schneidet
    der Bogen die Ecken im Loch. v = Eintrag aus familien(); ohne Bandwerte (alte Aufrufer) -> True (altes Verhalten)."""
    if len(v) < 4: return True
    (mb, vb, nb), (mg, vg, ng) = v[3]["bogen"], v[3]["gerade"]
    if nb == 0 or ng == 0: return False
    return bool(mb - mg > 2.0 * np.sqrt(vb / nb + vg / ng))


def waehle(st):
    """Einfachste Formfamilie im Gleichstand mit der besten (Gleichstand = innerhalb 2 Standardfehlern des Anteils: die reichere Form mit freiem Kaempfer muss klar mehr tragen).
    26.11.2026: steht 'gerade' im Gleichstand, gewinnt ein Bogen nur mit Beleg im Band ueber dem Kaempfer (bogen_belegt) - sonst bleibt das Rechteck (kein Bogen ohne Bogenkante)."""
    p_ = max(v[0] for v in st.values())[0]; n_ = max(v[2] for v in st.values())
    tol = max(GLEICH * p_, 2.0 * np.sqrt(p_ * (1 - p_) / max(n_, 1)))
    gleich = [f for f in ("rund", "gerade", "stich", "korb", "spitz") if f in st and st[f][0][0] >= p_ - tol]
    if "gerade" in gleich:
        return next((f for f in gleich if f != "gerade" and bogen_belegt(st[f])), "gerade")
    return gleich[0]


# ---------------------------------------------------------------- Formfamilie aus >= 3 Einzelfotos (KERNMETHODE: Formfamilie nie aus einem Bild)
MIN_FOTOS = 3


def einzelbilder(ordner, fid, rast, kasten, rand=1.0):
    """Einzelfoto-Orthos derselben Wand (fassade_ortho.py --einzeln: ortho_<fid>_einzeln/<foto>.png, gleiches Raster wie das Wandbild), auf 'kasten' (u0,u1,z0,z1) + rand
    zugeschnitten (Speicher: 40 Fotos x 5 Mio. Pixel passen sonst nicht). Liefert [(foto, Bild)]."""
    import cv2, glob
    d = os.path.join(ordner, f"ortho_{fid}_einzeln"); out = []
    if not os.path.isdir(d): return out
    u0, z1, c = rast; U0, U1, Z0, Z1 = kasten[0] - rand, kasten[1] + rand, kasten[2] - rand, kasten[3] + rand
    for p in sorted(glob.glob(os.path.join(d, "*.png"))):
        g = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
        if g is None: continue
        i0, i1 = int(max(0, (z1 - Z1) / c)), int(min(g.shape[0], (z1 - Z0) / c)); j0, j1 = int(max(0, (U0 - u0) / c)), int(min(g.shape[1], (U1 - u0) / c))
        if i1 - i0 < 10 or j1 - j0 < 10 or not (g[i0:i1, j0:j1] > 0).any(): continue
        out.append((os.path.basename(p)[:-4], Bild(g[i0:i1, j0:j1].copy(), u0 + j0 * c, z1 - i0 * c, c)))
    return out


def form_fotos(bilder, zone, innen=None, kante=4.0, anteil_min=0.5):
    """FORMFAMILIE JE EINZELFOTO: in jedem Einzelfoto-Ortho eigene Umrisssuche in derselben Zone (form_aus_kanten: Laibungen, Sohlbank, Scheitel, Familie);
    eine Stimme nur, wenn der Umriss zu >= anteil_min auf Kanten DIESES Fotos liegt (sonst: Foto zu schraeg, verdeckt, unscharf). Lage je Foto frei - bei fester
    Lage machten 5-10 cm Kastenfehler am 0,6-m-Fenster aus Rund 'gerade' (Schwabentor f00, gemessen). zone = Suchzone (u0,u1,z0,z1) oder Umriss-dict.
    Liefert {form: stimmen}, {foto: form}."""
    K = tuple(zone[k] for k in ("u0", "u1", "z0", "z1")) if isinstance(zone, dict) else tuple(zone[:4]); st_ = {}; je = {}
    for name, B in bilder:
        x = form_aus_kanten(B, K, innen=innen, anteil_min=anteil_min, kante=kante)
        if "fehler" in x: continue
        f = x["bogen"]["form"]; je[name] = f; st_[f] = st_.get(f, 0) + 1
    return st_, je


def rund_im_gleichstand(st, best):
    """25.11.2026 (Kette 1122zd f00, rechte Blendnische 'korb' 8 : rund 6 von 15 Fotos, linke Schwester rund 14 : korb 4; Foto 113029/113205/113231: Halbkreis):
    korb/stich/spitz sind Verallgemeinerungen des Rundbogens (freier Kaempfer; korb mit Pfeil = halbe Breite IST rund). Liegt die Stimmenzahl von 'rund' innerhalb
    von 2 Standardfehlern (Binomial) unter der Mehrheit und hat selbst >= MIN_FOTOS, gilt rund - eine knappe Mehrheit der reicheren Form ist kein Beleg.
    'gerade' wird nie ersetzt (andere Gestalt). Liefert 'rund' oder None."""
    if best not in ("stich", "korb", "spitz") or st.get("rund", 0) < MIN_FOTOS: return None
    n = sum(st.values()); p = st[best] / n; tol = 2.0 * np.sqrt(n * p * (1 - p))
    return "rund" if st["rund"] >= st[best] - tol else None


def form_bestaetigen(r, bilder, zone, innen=None, kante=4.0, anteil_min=0.5):
    """Formfamilie des Wandbild-Umrisses r an den Einzelfotos pruefen (in place). Gilt: die Familie mit den meisten Stimmen, wenn sie >= MIN_FOTOS hat; sonst bleibt die
    Wandbild-Form mit 'form_unsicher' (zu wenige Fotos). Ohne Einzelfotos (alte Laeufe, kein --einzeln) nur Vermerk 'form_fotos': None."""
    if not bilder: r["form_fotos"] = None; return r
    st, je = form_fotos(bilder, zone, innen, kante, anteil_min); r["form_fotos"] = st; r["form_fotos_je"] = je
    if not st: r["form_unsicher"] = "kein Einzelfoto traegt den Umriss"; return r
    alt = r["bogen"]["form"]; best = max(st, key=lambda f: (st[f], f == alt))
    if st[best] < MIN_FOTOS: r["form_unsicher"] = f"Formfamilie nur aus {st[best]} Einzelfoto(s) (< {MIN_FOTOS})"; return r
    rb = rund_im_gleichstand(st, best)
    if rb: r["form_gleichstand"] = f"{best} {st[best]} gegen rund {st['rund']} von {sum(st.values())} Fotos: im Rauschen -> rund (einfachste Familie mit festem Kaempfer)"; best = rb
    if best != alt:
        zk = (r.get("kaempfer_je_form") or {}).get(best)
        if zk is None: r["form_unsicher"] = f"Einzelfotos sagen {best}, im Wandbild kein Kaempfer dafuer"; return r
        r["bogen"] = dict(form=best, kaempfer=zk, scheitel=r["bogen"]["scheitel"]); r["form_wandbild"] = alt
    r["form_quelle"] = f"{st[best]} von {sum(st.values())} Einzelfotos" + (" (Gleichstand mit " + r["form_gleichstand"].split(" gegen")[0] + " -> rund)" if r.get("form_gleichstand") else "")
    # 04.12.2026 (BAUWEISE 1204a #93 '2 Fenster f00' KATALOG/owlv2): Umriss + Formfamilie sind hier aus >= MIN_FOTOS Einzelfotos belegt (je Foto eigene Umrisssuche
    # auf DESSEN Kanten, Stimme nur mit Kantenstuetze >= anteil_min) - das ist die Foto-Messung der Gestalt, OWLv2 war nur die Zone. Feld nur bei dieser Mehrheit.
    import gestalt_quelle as GQ
    je_ = [n_ for n_, f_ in (r.get("form_fotos_je") or {}).items() if f_ == best] if isinstance(r.get("form_fotos_je"), dict) else []
    r["gestalt_quelle"] = GQ.messung("nischen_fenster", fotos=je_ or None, n_fotos=int(st[best]), form=best,
                                     u0=r.get("u0"), u1=r.get("u1"), z0=r.get("z0"), z1=(r.get("bogen") or {}).get("scheitel"))
    return r


# ---------------------------------------------------------------- Tiefe aus dem Ebenen-Sweep
def maske(npz_raster, o, wachs=0.0):
    """Zellmaske im Sweep-Raster (u0, z1, zelle, Form H x W) fuer einen Umriss o (u0,u1,z0,bogen), um 'wachs' m vergroessert."""
    import cv2
    u0, z1, c, H, W = npz_raster; P = umriss(o["bogen"]["form"], o["u0"], o["u1"], o["z0"], o["bogen"]["kaempfer"], o["bogen"]["scheitel"], schritt=c / 2)
    poly = np.stack([(P[:, 0] - u0) / c, (z1 - P[:, 1]) / c], 1).round().astype(np.int32)
    m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [poly], 1)
    if wachs > 0: k = 2 * int(round(wachs / c)) + 1; m = cv2.dilate(m, np.ones((k, k), np.uint8))
    return m.astype(bool)


def plausibel(w, g, ring, vor_max=0.2):
    """21.11.2026 spaet (Ursache Nischentiefe rechts 0,05 / links 0,15 bei gleichen Nischen, Schwabentor f00): auf glattem weissem Putz liefert der Sweep viele 'gute'
    Zellen 0,4-2,4 m VOR der Wand (Mehrdeutigkeit ohne Textur; rechte Nische 20 %, linke 13 %), der Median kippt damit nach vorn. Eine Wand mit Nischen hat nichts vor
    der Wandflaeche: Zellen mehr als vor_max vor dem MODALWERT des Wandrings (5-cm-Klassen) zaehlen nicht."""
    v = w[ring & g]
    if v.size < 20: return np.ones_like(g)
    werte, n_ = np.unique(np.round(v / 0.05) * 0.05, return_counts=True); modal = float(werte[np.argmax(n_)])
    return w <= modal + vor_max


def tiefen(npz, nische, fenster, ring=(0.1, 0.4), min_gut=0.3, ring_weit=(0.1, 1.0), fremd=()):
    """Nischentiefe (Nischenring gegen Wandring) und Fenstertiefe (Fenster gegen Nischengrund) aus dem Sweep (negativ = hinter). Werte None = nicht messbar.
    24.11.2026 (WEG_HAND_ZU_KETTE Punkt 2, Schwabentor f00 zb: Wandring 0,1-0,4 m nur 15-18 % sichere Zellen auf glattem Putz -> Nische verworfen): ist der nahe
    Wandring unter min_gut, zaehlt der WEITE Wandring ring_weit (0,1-1,0 m, ohne die Kaesten 'fremd' = andere Fenster/Nischen derselben Wand) - weiter dieselbe
    Sweep-Messung aus den Fotos, nur mehr Wandflaeche; 'nische_quelle' nennt den Ring."""
    w, g = npz["w"], npz["gut"].astype(bool); R = (float(npz["u0"]), float(npz["z1"]), float(npz["zelle"]), *w.shape)
    g0 = g; g = g & plausibel(w, g, maske(R, nische, ring[1]) & ~maske(R, nische, ring[0]))
    mn = maske(R, nische); mf = maske(R, fenster, wachs=float(npz["zelle"]))
    an = mn & ~mf; wr = maske(R, nische, ring[1]) & ~maske(R, nische, ring[0]); fi = maske(R, fenster)
    q = {k: (float(g[m].mean()) if m.any() else 0.0) for k, m in (("nische", an), ("wand", wr), ("fenster", fi))}
    med = lambda m: float(np.median(w[m & g])) if (m & g).any() else None
    out = dict(sicher=q)
    if q["nische"] >= min_gut and q["wand"] < min_gut and ring_weit:
        ww = maske(R, nische, ring_weit[1]) & ~maske(R, nische, ring_weit[0])
        for b in fremd: ww &= ~maske(R, dict(u0=b[0], u1=b[1], z0=b[2], bogen=dict(form="gerade", kaempfer=b[3], scheitel=b[3])), ring[0])
        gw = g0 & plausibel(w, g0, ww); qw = float(gw[ww].mean()) if ww.any() else 0.0; q["wand_weit"] = qw
        if qw >= min_gut and (an & gw).any() and (ww & gw).any():
            g = gw; wr = ww; out["nische_quelle"] = f"Ebenen-Sweep, weiter Wandring {ring_weit[0]}-{ring_weit[1]} m (naher Ring nur {q['wand']:.0%} sichere Zellen)"
    if q["nische"] >= min_gut and (q["wand"] >= min_gut or "nische_quelle" in out):
        out["wand_w"] = med(wr); out["nische_w"] = med(an); out["nische"] = round(out["nische_w"] - out["wand_w"], 3)
    else: out["nische"] = None
    if out.get("nische_w") is not None and q["fenster"] >= min_gut:
        d = med(fi) - out["nische_w"]; out["fenster_roh"] = round(d, 3)
        out["fenster"] = round(d, 3) if -1.0 < d < -0.02 else None           # vor dem Nischengrund oder > 1 m dahinter: Sweep ohne Textur (Glas, Laden) - nicht messbar
    else: out["fenster"] = None
    return out


# ---------------------------------------------------------------- Zonen und Paare
def iou(a, b):
    i = max(0.0, min(a[1], b[1]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[2], b[2])); fa = (a[1] - a[0]) * (a[3] - a[2]); fb = (b[1] - b[0]) * (b[3] - b[2])
    return i / max(fa + fb - i, 1e-9)


def zonen(kaesten, iou_min=0.5):
    """Kaesten [(u0,u1,z0,z1,stimmen)] mit IoU > iou_min zu Zonen (Median der Kanten, Stimmen = Maximum) zusammenfassen."""
    Z = []
    for k in sorted(kaesten, key=lambda k: -k[4]):
        for z in Z:
            if iou(z["kaesten"][0], k) > iou_min: z["kaesten"].append(k); break
        else: Z.append(dict(kaesten=[k]))
    return [(*[float(np.median([k[i] for k in z["kaesten"]])) for i in range(4)], max(k[4] for k in z["kaesten"])) for z in Z]


def paare(Z, flaeche_max_anteil=0.5, enthalten=0.9):
    """(aussen, innen) je aeusserer Zone, die genau EINE Gruppe innerer Zonen enthaelt (innere Kaesten, die sich ueberlappen = ein Fenster,
    z. B. Erkennerkasten + alter Listeneintrag mit IoU < 0,5; die Gruppe wird zum Median-Kasten)."""
    fl = lambda b: (b[1] - b[0]) * (b[3] - b[2]); P = []; ueber = lambda a, b: min(a[1], b[1]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[2], b[2])
    for A in Z:
        drin = [B for B in Z if B is not A and fl(B) <= flaeche_max_anteil * fl(A) and A[0] < (B[0] + B[1]) / 2 < A[1] and A[2] < (B[2] + B[3]) / 2 < A[3]
                and max(0, min(A[1], B[1]) - max(A[0], B[0])) * max(0, min(A[3], B[3]) - max(A[2], B[2])) >= enthalten * fl(B)]
        gr = []
        for B in drin:
            g_ = [g for g in gr if any(ueber(B, x) for x in g)]
            for g in g_: gr.remove(g)
            gr.append(sum(g_, []) + [B])
        if len(gr) == 1: P.append((A, gr[0]))
    innere = [id(x) for p in P for x in p[1]]                             # eine Zone, die selbst innen liegt, ist keine Nische (verschachtelte Rahmen)
    return [(A, (*[float(np.median([x[i] for x in G])) for i in range(4)], max(x[4] for x in G))) for A, G in P if id(A) not in innere]


# ---------------------------------------------------------------- Hauptablauf
def _eintrag(f, n, t, stimmen, a, quelle, r):
    """Eintrag fuer fenster_auto.json aus Fensterumriss f, Nischenumriss n (oder None), Tiefen t; setzt r['urteil']."""
    e = dict(u0=f["u0"], u1=f["u1"], z0=f["z0"], z1=f["z1"], teiler=[], kaempfer=None, scheiben=1, stimmen_min=int(stimmen), sprossen=[], bogen=f["bogen"],
             tiefe=-t["fenster"] if t.get("fenster") is not None else a.fenster_tiefe,      # Sweep: negativ = hinter; im Eintrag positive Tiefe ab Nischengrund (bzw. Wand)
             tiefe_quelle=("Ebenen-Sweep (Fenster gegen " + ("Nischengrund)" if n is not None else "Wandring)")) if t.get("fenster") is not None
             else f"ANNAHME {a.fenster_tiefe} m (Sweep im Fenster ohne Textur: {t.get('fenster_roh')}); Bau mindestens Druckmindestmass (bauteile.fenster_aus_json)",
             form_quelle=f.get("form_quelle") or ("ANNAHME: " + f["form_unsicher"] if f.get("form_unsicher") else "nur fusioniertes Wandbild (keine Einzelfoto-Orthos)"),
             quelle=quelle)
    if f.get("form_unsicher"): e["form_unsicher"] = f["form_unsicher"]
    elif f.get("gestalt_quelle"): e["gestalt_quelle"] = f["gestalt_quelle"]  # 04.12.2026 BAUWEISE #93: Foto-Messung (Einzelfoto-Mehrheit, form_bestaetigen) durchreichen
    tx = f"FENSTER {f['u1'] - f['u0']:.2f} m ({f['bogen']['form']}, {f.get('form_quelle') or f.get('form_unsicher') or 'Wandbild'})"
    if n is None: r["urteil"] = tx if r.get("urteil") is None else r["urteil"] + "; " + tx; return e
    if "fehler" in n: r["urteil"] = "Fenster ohne Nische: " + n["fehler"] + "; " + tx
    # 01.12.2026 (dreiervergleich 1130d fenster_f01 V3 0,83 / Kette 0,56; Tiefenbild: Fensterloch nur OBERHALB der Nischensohle geschnitten, untere 0,54 m
    # Wand): die Nische war das Sandsteingewaende (Erkennerkasten 3 Stimmen), Umriss aus den Kanten aus EINEM Einzelfoto, Sohle 0,54 m UEBER der Fenstersohle;
    # der Sweep sah 5 cm (= --nische_min) Stein gegen Putz. bauteile baut das Fenster nur ab der Nischensohle -> Fenster verstuemmelt. Zwei Pflichten des
    # Paars gelten jetzt auch fuer die GEMESSENEN Umrisse: (a) das Fenster liegt zu >= ENTHALTEN in der Nische (wie paare() fuer die Zonen),
    # (b) wurden Einzelfotos geprueft, traegt die Nischenform >= MIN_FOTOS davon (CLAUDE.md Formfamilie aus >= 3 Fotos; uneinig -> Teil nicht bauen).
    elif enthalten_anteil(f, n) < ENTHALTEN:
        r["urteil"] = f"Fenster ohne Nische: Fenster nur zu {enthalten_anteil(f, n):.0%} im gemessenen Nischenumriss (< {ENTHALTEN:.0%}, Nische ist kein Rahmen um das Fenster); " + tx
    elif n.get("form_unsicher"):
        r["urteil"] = f"Fenster ohne Nische: Nischenform nicht belegt ({n['form_unsicher']}); " + tx
    elif t.get("nische") is None and not form_belegt(n):
        r["urteil"] = "Fenster ohne Nische: Nischentiefe nicht messbar (zu wenig sichere Sweep-Zellen) und Form nicht aus >= %d Fotos belegt; " % MIN_FOTOS + tx
    elif t.get("nische") is not None and t["nische"] > -a.nische_min: r["urteil"] = f"Fenster ohne Nische: Nischenflaeche nur {t['nische']:+.2f} m gegen die Wand (flach, < {a.nische_min} m); " + tx
    else:
        # 24.11.2026 (WEG_HAND_ZU_KETTE Punkt 2, Nutzerplan "belegte Form -> typisiert bauen, unsicheres Mass als ANNAHME, nie verwerfen"): Form aus >= 3 Fotos belegt,
        # Tiefe im Sweep nicht messbar -> Nische trotzdem bauen. Tiefe: Geschwister derselben Wand mit Sweep-Mass (fassade_auswerten, Nachlauf), sonst Platzhalter
        # Druckmindestmass; die Fotomessung der Nischenlaibung (tools/laibung_aus_fotos.py, Schraegsicht >= 3 Fotos) ersetzt beides. Nie eine feste Objektzahl.
        if t.get("nische") is None: tn, tq = druck_min(), ANNAHME_PLATZHALTER
        else: tn, tq = round(-t["nische"], 3), t.get("nische_quelle") or "Ebenen-Sweep (Nischenring gegen Wandring)"
        e["nische"] = dict(u0=n["u0"], u1=n["u1"], z0=n["z0"], z1=n["z1"], bogen=n["bogen"], tiefe=tn, tiefe_quelle=tq,
                           form_quelle=n.get("form_quelle") or ("ANNAHME: " + n["form_unsicher"] if n.get("form_unsicher") else "nur fusioniertes Wandbild"))
        if abs(e["z0"] - n["z0"]) < 0.03: e["z0"] = n["z0"]                # gleiche Sohlbank: Fenster sitzt auf dem Nischengrund (Kanten liegen <= 3 cm auseinander)
        r["urteil"] = f"NISCHE {n['u1'] - n['u0']:.2f} m ({n['bogen']['form']}, " + (f"{tn:.2f} tief" if "ANNAHME" not in tq else f"Tiefe ANNAHME {tn:.3f}") + ") + " + tx
    return e


ANNAHME_PLATZHALTER = "ANNAHME Platzhalter Druckmindestmass (Sweep nicht messbar; Form aus >= 3 Fotos belegt) - laibung_aus_fotos misst die Nischenlaibung aus Schraegfotos"


def druck_min():
    """Druckmindestmass in m (MINMM bei SCALE, wie bauteile.fenster_aus_json): 0,8 mm bei 1:87 = 0,0696 m."""
    return round(float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0, 4)


ENTHALTEN = 0.9      # Anteil der Fensterflaeche, der in der Nische liegen muss (gleicher Vertrag wie paare(enthalten) fuer die Erkennerzonen)


def enthalten_anteil(f, n):
    """Anteil der Fensterkasten-Flaeche (u0..u1 x z0..z1) innerhalb des Nischenkastens."""
    fl = (f["u1"] - f["u0"]) * (f["z1"] - f["z0"])
    ue = max(0.0, min(f["u1"], n["u1"]) - max(f["u0"], n["u0"])) * max(0.0, min(f["z1"], n["z1"]) - max(f["z0"], n["z0"]))
    return ue / fl if fl > 0 else 0.0


def form_belegt(n):
    """Form der Nische aus >= MIN_FOTOS Einzelfotos bestaetigt (form_bestaetigen setzt dann form_quelle, sonst form_unsicher)."""
    return bool(n.get("form_quelle")) and not n.get("form_unsicher")


def geschwister_tiefe(E):
    """Nachlauf: Nischen mit Platzhalter-Tiefe uebernehmen die Sweep-Tiefe eines GESCHWISTERS derselben Wand (Nische gleich breit/hoch +-25 %, Sohle +-25 % der Hoehe)
    als ANNAHME - ein Mass aus den Fotos (Sweep) an der Schwester statt eines Platzhalters. In place."""
    gem = [x["nische"] for x in E if x.get("nische") and "ANNAHME" not in x["nische"]["tiefe_quelle"]]
    for x in E:
        N = x.get("nische")
        if not N or N["tiefe_quelle"] != ANNAHME_PLATZHALTER: continue
        b, h = N["u1"] - N["u0"], N["z1"] - N["z0"]
        gs = [G for G in gem if abs((G["u1"] - G["u0"]) - b) <= 0.25 * b and abs((G["z1"] - G["z0"]) - h) <= 0.25 * h and abs(G["z0"] - N["z0"]) <= 0.25 * h]
        if gs:
            G = min(gs, key=lambda G: abs(G["z0"] - N["z0"])); N["tiefe"] = G["tiefe"]
            N["tiefe_quelle"] = f"ANNAHME Geschwister u {G['u0']:+.2f}..{G['u1']:+.2f} ({G['tiefe_quelle']}) - laibung_aus_fotos misst die Nischenlaibung aus Schraegfotos"


def tiefe_einzeln(npz, f, ring=(0.1, 0.4), min_gut=0.3):
    """Fenster ohne Nische: Median im Fenster gegen den Wandring (Sweep, negativ = hinter). None = nicht messbar (wie tiefen())."""
    w, g = npz["w"], npz["gut"].astype(bool); R = (float(npz["u0"]), float(npz["z1"]), float(npz["zelle"]), *w.shape)
    fi = maske(R, f); wr = maske(R, f, ring[1]) & ~maske(R, f, ring[0]); g = g & plausibel(w, g, wr)
    if not fi.any() or not wr.any() or g[fi].mean() < min_gut or g[wr].mean() < min_gut: return dict(fenster=None)
    d = float(np.median(w[fi & g]) - np.median(w[wr & g])); return dict(fenster_roh=round(d, 3), fenster=round(d, 3) if -1.0 < d < -0.02 else None)


GESCHWISTER_TOL = SUCH   # Geschwister: Breite/Hoehe/Sohle je +-SUCH (so ungenau trifft ein Erkennerkasten die Kante - darum Kasten gegen Kasten, nie Kasten gegen Messung)


def geschwister_abweichung(Z, G):
    """Groesste relative Abweichung zweier Zonen (u0,u1,z0,z1): Breite und Hoehe je Anteil an Z, Sohle als Anteil der Hoehe von Z."""
    bz, hz = Z[1] - Z[0], Z[3] - Z[2]
    return max(abs((G[1] - G[0]) - bz) / bz, abs((G[3] - G[2]) - hz) / hz, abs(G[2] - Z[2]) / hz)


def geschwister_passt(Z, G, tol=GESCHWISTER_TOL): return geschwister_abweichung(Z, G) <= tol


def _ueber(a, b): return min(a[1], b[1]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[2], b[2])


# 16.12.2026 P-N, zweite Klasse am selben Befund: das Fenster (Laden ~0,3 m hinter der Wandebene) lag im MITTEL-Wandbild 0,12 m links seiner Lage, weil
# fassade_ortho je Zelle die besten Fotos mittelt und an dieser Stelle die schraegen (113128/113205, Blick -17..-21 Grad) gewannen: ein zurueckgesetztes
# Anbauteil erscheint in der Wandebenen-Projektion um Tiefe x tan(Blickwinkel) verschoben (Parallaxe). Gemessen an 22 Einzelfoto-Orthos: Fenstermitte
# gegen Bogenachse desselben Fotos = -0,026 + 0,134 x tan(w) (rechts, 12 Fotos, 22 Grad Spreizung, Rest 1,1 cm), links -0,010 + 0,203 x tan(w).
# Abhilfe: die Lage des Anbauteils wird auf die MITTELLINIE SEINES RAHMENS bezogen - je Einzelfoto Versatz (Fenstermitte - Bogenachse, beides aus den
# Kanten DIESES Fotos; Registrierfehler des Orthos fallen heraus), Geradenausgleich ueber tan(Blickwinkel der SfM-Kamera) -> Versatz bei senkrechtem
# Blick. Nur mit >= MIN_FOTOS Fotos und >= SPREIZUNG_MIN Grad Blickspreizung (sonst ist die Steigung nicht bestimmt) - sonst bleibt die Wandbild-Lage
# und 'lage_rahmen' sagt warum. Test: tools/test_nische_bogenachse.py.
SPREIZUNG_MIN = 20.0     # Grad: Mindestspreizung der Blickwinkel fuer den Parallaxe-Ausgleich (Auftrag P-N 16.12.: >= 3 Fotos, Spreizung >= 20 Grad)


def blick_tan_laden(mp, F):
    """Lader tan(waagrechter Blickwinkel gegen die Wandnormale) je Foto an Wandstelle u aus den K-Dateien (messprotokoll mp, aktueller Rahmen).
    F = Fassade aus fassade_fein/fassaden.json (o, d, n in der Grundrissebene). Liefert f(foto, u) -> tan oder None."""
    import glob
    try: import kamera_rahmen as KR; st_ = KR.aktuell(mp)
    except Exception: KR, st_ = None, None
    o, d, n = (np.asarray(F[k], float)[:2] for k in ("o", "d", "n")); C = {}
    for kp in glob.glob(os.path.join(mp, "K-*.json")):
        try: k = json.load(open(kp)).get("kamera")
        except Exception: continue
        if not isinstance(k, dict) or "rvec" not in k or "t" not in k: continue
        if KR is not None and not KR.kamera_ok(kp, k, mp, st_): continue
        rv = np.asarray(k["rvec"], float); th = np.linalg.norm(rv)
        if th < 1e-12: R = np.eye(3)
        else:
            a_ = rv / th; K_ = np.array([[0, -a_[2], a_[1]], [a_[2], 0, -a_[0]], [-a_[1], a_[0], 0]]); R = np.eye(3) + np.sin(th) * K_ + (1 - np.cos(th)) * K_ @ K_
        C[os.path.basename(kp)[2:-5]] = -R.T @ np.asarray(k["t"], float) - np.asarray(k.get("rahmen_verschiebung") or [0, 0, 0], float)
    def f(foto, u):
        c = C.get(foto)
        if c is None: return None
        v = c[:2] - (o + u * d); vn = float(v @ n)
        return float(v @ d) / vn if vn > 1e-6 else None
    f.anzahl = len(C); return f


def lage_am_rahmen(f, bilder, zone_innen, zone_aussen, ax, blick, kante=4.0, anteil_min=0.5):
    """Lage des Anbauteils f (in place) aus seinem Versatz gegen die Bogenachse des Rahmens, je Einzelfoto gemessen und auf senkrechten Blick ausgeglichen."""
    if ax is None or "fehler" in ax: f["lage_rahmen"] = dict(fehler="keine Bogenachse im Wandbild: " + str((ax or {}).get("fehler"))); return f
    if blick is None or not bilder: f["lage_rahmen"] = dict(fehler="keine Einzelfotos/Kameras"); return f
    um = (zone_aussen[0] + zone_aussen[1]) / 2; X, Y, N, AX = [], [], [], []
    for foto, Bi in bilder:
        t = blick(foto, um)
        if t is None: continue
        fe = form_aus_kanten(Bi, zone_innen, anteil_min=anteil_min, kante=kante)
        if "fehler" in fe: continue
        ai = bogen_achse(Bi, zone_aussen, (fe["u0"], fe["u1"], fe["z0"], fe["z1"]))
        if "fehler" in ai: continue
        X.append(t); Y.append((fe["u0"] + fe["u1"]) / 2 - ai["achse"]); N.append(foto); AX.append(ai["achse"])
    X, Y, AX = np.asarray(X), np.asarray(Y), np.asarray(AX)
    r = dict(n_fotos=int(len(X)))
    if len(X) < MIN_FOTOS: f["lage_rahmen"] = dict(r, fehler=f"nur {len(X)} Einzelfotos mit Fenster UND Bogenachse (< {MIN_FOTOS})"); return f
    A_ = np.c_[np.ones_like(X), X]; c, *_ = np.linalg.lstsq(A_, Y, rcond=None); res = Y - A_ @ c
    mad = float(np.median(np.abs(res - np.median(res)))); ok = np.abs(res - np.median(res)) <= 3 * 1.4826 * max(mad, 0.005)   # Registrier-Ausreisser
    w = np.degrees(np.arctan(X[ok])); sp = float(w.max() - w.min()) if ok.any() else 0.0
    r.update(n_fotos=int(ok.sum()), ausreisser=[N[i] for i in np.flatnonzero(~ok)], spreizung_grad=round(sp, 1))
    if ok.sum() < MIN_FOTOS or sp < SPREIZUNG_MIN:
        f["lage_rahmen"] = dict(r, fehler=f"{int(ok.sum())} Fotos, Spreizung {sp:.1f} Grad (< {MIN_FOTOS} bzw. < {SPREIZUNG_MIN}) - Parallaxe nicht bestimmt"); return f
    c, *_ = np.linalg.lstsq(A_[ok], Y[ok], rcond=None); res = Y[ok] - A_[ok] @ c
    se = float(np.sqrt((res ** 2).sum() / max(ok.sum() - 2, 1) * np.linalg.inv(A_[ok].T @ A_[ok])[0, 0]))
    # Bogenachse selbst ebenfalls auf senkrechten Blick (Nischengrund liegt auch hinter der Messebene); Registrier-Ausreisser der Einzelorthos fallen per MAD heraus
    ca, *_ = np.linalg.lstsq(A_[ok], AX[ok], rcond=None); ra = AX[ok] - A_[ok] @ ca; ka = np.abs(ra - np.median(ra)) <= 3 * 1.4826 * max(float(np.median(np.abs(ra - np.median(ra)))), 0.005)
    achse0 = ax["achse"]
    if ka.sum() >= MIN_FOTOS:
        ca, *_ = np.linalg.lstsq(A_[ok][ka], AX[ok][ka], rcond=None); achse0 = float(ca[0]); r["achse_senkrecht"] = round(achse0, 3); r["achse_wandbild"] = ax["achse"]
    alt = (f["u0"] + f["u1"]) / 2; neu = achse0 + float(c[0]); du = neu - alt
    r.update(versatz_senkrecht=round(float(c[0]), 3), versatz_se=round(se, 3), tiefe_steigung=round(float(c[1]), 3), rest_rms=round(float(np.sqrt((res ** 2).mean())), 3),
             achse=ax["achse"], mitte_wandbild=round(alt, 3), mitte_neu=round(neu, 3), fotos=[N[i] for i in np.flatnonzero(ok)])
    if abs(du) > 2 * se + 0.01:                                            # > 2 Standardfehler + 1 Rasterzelle: Wandbild-Lage verschoben (Parallaxe) -> korrigieren
        f["u0"] = round(f["u0"] + du, 3); f["u1"] = round(f["u1"] + du, 3); r["verschoben"] = round(du, 3)
        if isinstance(f.get("gestalt_quelle"), dict): f["gestalt_quelle"]["u0"], f["gestalt_quelle"]["u1"] = f["u0"], f["u1"]
    f["lage_rahmen"] = r; return f


def fassade_auswerten(B, kaesten, npz, a, vorbauten=(), bilder=None, liste=(), blick=None):
    """Je Paar Nische + Fenster vermessen; danach jedes schon gelistete Fenster ('liste', fenster_auto.json) ohne Paar: Form aus den Bildkanten, Nische an der Stelle
    eines vermessenen GESCHWISTERS (gleiche Breite/Sohlbank derselben Wand; die Zone kommt vom Geschwister, der Umriss nur aus den Kanten hier). Formfamilie je
    Umriss an den Einzelfotos bestaetigt (form_bestaetigen, >= 3 Fotos). Liefert (eintraege, bericht)."""
    E, br = [], []; kw = dict(kante=a.kante, anteil_min=a.anteil_min); vor = lambda A: any(_ueber(A, (v["u0"], v["u1"], v["z0"], v["z1"])) for v in vorbauten)
    lade = bilder if callable(bilder) else (lambda kasten: list(bilder or ()))     # bilder: Liste [(foto, Bild)] oder Lader(kasten) -> Liste
    ZA = [Z_[:4] for Z_ in zonen(kaesten)]                                 # 24.11.: Kaesten anderer Fenster/Nischen derselben Wand - nicht im weiten Wandring (tiefen)
    fremd = lambda n: [z_ for z_ in ZA if not _ueber(z_, (n["u0"], n["u1"], n["z0"], n["z1"]))]
    zone_von = {}                                                          # id(Eintrag) -> Erkennerzone der Nische (Geschwister-Vergleich Kasten gegen Kasten)
    for A, I in paare(zonen(kaesten), a.flaeche_max_anteil):
        r = dict(zone_aussen=[round(x, 2) for x in A[:4]], zone_innen=[round(x, 2) for x in I[:4]], stimmen=[A[4], I[4]], art="paar")
        if vor(A): r["urteil"] = "uebersprungen: hinter einem Vorbau"; br.append(r); continue
        f = form_aus_kanten(B, I[:4], anteil_min=a.anteil_min, kante=a.kante); r["fenster"] = f
        if "fehler" in f: r["urteil"] = "kein Fenster: " + f["fehler"]; br.append(r); continue
        bil = lade(A[:4]); form_bestaetigen(f, bil, I[:4], **kw)
        lage_am_rahmen(f, bil, I[:4], A[:4], bogen_achse(B, A[:4], (f["u0"], f["u1"], f["z0"], f["z1"])), blick, **kw)   # 16.12.2026 P-N: Anbauteil auf die Bogenachse beziehen
        fi = (f["u0"], f["u1"], f["z0"], f["z1"])
        n = form_aus_kanten(B, A[:4], innen=fi, anteil_min=a.anteil_min, kante=a.kante); r["nische"] = n
        if "fehler" not in n: form_bestaetigen(n, bil, A[:4], innen=fi, **kw)
        t = tiefen(npz, n, f, fremd=fremd(n)) if (npz is not None and "fehler" not in n) else dict(nische=None, fenster=None); r["tiefe"] = t
        E.append(_eintrag(f, n, t, I[4], a, "nischen_fenster: Erkennerzone -> Umriss aus Kanten des 1-cm-Wandbilds -> Tiefe aus dem Ebenen-Sweep", r)); br.append(r)
        zone_von[id(E[-1])] = tuple(A[:4])
    # 22.11.2026 (Kettenlauf schwabentor 1122c: rundbogenfenster 1 statt 2): die linke Nische hatte nur den Bogenkasten des Erkenners (4/6 Stimmen), das Fenster darin
    # nur 2 von 7 Stimmen -> kein Paar -> kein Fenster. Gegenstueck zur Geschwister-Regel unten: eine Zone OHNE inneren Kasten, so gross wie die Nische eines vermessenen
    # Paars derselben Wand (Breite/Hoehe +-25 %, Sohlbank +-25 % der Hoehe), bekommt dessen Fenster, um die Nischenlage verschoben, als SUCHZONE; Umriss, Form und Tiefe
    # kommen nur aus den Kanten/Fotos/Sweep HIER (kein Mass vom Geschwister).
    # 29.11.2026 (Kettenlauf 1129b, Nord f00: LINKES Rundbogenfenster fehlt, 1129a hatte es): der Erkenner verlor den inneren Fensterkasten (1129a 3 Stimmen),
    # die Geschwister-Regel verglich die ERKENNERZONE (2,19 m) mit der GEMESSENEN Nische des Geschwisters (1,64 m) - |0,55| > 0,25 x 2,19 = 0,547 -> kein
    # Geschwister -> Zone still verworfen. Kasten gegen Messung zaehlt den Kastenfehler (SUCH = bis 25 %) doppelt. Jetzt Gleiches mit Gleichem: Zone gegen die
    # ERKENNERZONE des Geschwisters (geschwister_passt); die Lage verschiebt sich um die Zonenmitte. Zone ohne Geschwister wird NICHT mehr still verworfen:
    # Berichtzeile 'ohne_paar' mit der knappsten Abweichung (Test: tools/test_nische_geschwister_zone.py).
    for Z in zonen(kaesten):
        Zb = Z[:4]
        if any(_ueber(Zb, (x["u0"], x["u1"], x["z0"], x["z1"])) or (x.get("nische") and _ueber(Zb, (x["nische"]["u0"], x["nische"]["u1"], x["nische"]["z0"], x["nische"]["z1"]))) for x in E): continue
        hz = Zb[3] - Zb[2]
        kand = [(x, zone_von.get(id(x)) or (x["nische"]["u0"], x["nische"]["u1"], x["nische"]["z0"], x["nische"]["z1"])) for x in E if x.get("nische")]
        gs = [(x, G) for x, G in kand if geschwister_passt(Zb, G)]
        if not gs:
            if kand and min(geschwister_abweichung(Zb, G) for _, G in kand) <= 2 * GESCHWISTER_TOL:     # nur Beinahe-Geschwister melden (Fensterreihen anderer Stufen nicht)
                x, G = min(kand, key=lambda xg: geschwister_abweichung(Zb, xg[1]))
                br.append(dict(zone_aussen=[round(v, 2) for v in Zb], zone_innen=[round(v, 2) for v in Zb], stimmen=[Z[4], 0], art="ohne_paar",
                               urteil=f"NICHT GEBAUT: Zone ohne inneres Fenster, kein Geschwister (knappste Abweichung {geschwister_abweichung(Zb, G):.2f} > {GESCHWISTER_TOL} "
                                      f"gegen Zone u {G[0]:+.2f}..{G[1]:+.2f})"))
            continue
        x, G = min(gs, key=lambda xg: abs(xg[1][2] - Zb[2])); du = (Zb[0] + Zb[1] - G[0] - G[1]) / 2; dz = Zb[2] - G[2]
        I_ = (x["u0"] + du, x["u1"] + du, x["z0"] + dz, x["z1"] + dz)
        r = dict(zone_aussen=[round(v, 2) for v in Zb], zone_innen=[round(v, 2) for v in I_], stimmen=[Z[4], 0], art="nische_geschwister", geschwister=[x["u0"], x["u1"], x["z0"], x["z1"]])
        if vor(Zb): r["urteil"] = "nische_geschwister uebersprungen: hinter einem Vorbau"; br.append(r); continue
        f = form_aus_kanten(B, I_, anteil_min=a.anteil_min, kante=a.kante); r["fenster"] = f
        if "fehler" in f: r["urteil"] = "nische_geschwister: kein Fenster: " + f["fehler"]; br.append(r); continue
        bil = lade(Zb); form_bestaetigen(f, bil, I_, **kw); fi = (f["u0"], f["u1"], f["z0"], f["z1"])
        n = form_aus_kanten(B, Zb, innen=fi, anteil_min=a.anteil_min, kante=a.kante); r["nische"] = n
        if "fehler" not in n: form_bestaetigen(n, bil, Zb, innen=fi, **kw)
        t = tiefen(npz, n, f, fremd=fremd(n)) if (npz is not None and "fehler" not in n) else dict(nische=None, fenster=None); r["tiefe"] = t
        E.append(_eintrag(f, n, t, Z[4], a, "nischen_fenster (Nischenzone, Fenster-Suchzone vom Geschwister): Erkennerzone -> Umriss aus Kanten des 1-cm-Wandbilds -> Tiefe aus dem Ebenen-Sweep", r)); br.append(r)
        zone_von[id(E[-1])] = tuple(Zb)
    # 21.11.2026 (Nutzer 'Das ist noch nicht gut', Schwabentor f00 Lauf 1121s): das LINKE Rundbogenfenster hatte keinen Nischenkasten im Erkenner -> kein Paar -> blieb Rechteck.
    for q in liste:
        Q = (q["u0"], q["u1"], q["z0"], q["z1"])
        if q.get("bogen") or q.get("nische") or any(_ueber(Q, (x["u0"], x["u1"], x["z0"], x["z1"])) or (x.get("nische") and _ueber(Q, (x["nische"]["u0"], x["nische"]["u1"], x["nische"]["z0"], x["nische"]["z1"]))) for x in E): continue
        r = dict(zone_aussen=[round(x, 2) for x in Q], zone_innen=[round(x, 2) for x in Q], stimmen=[q.get("stimmen_min", 0)] * 2, art="einzeln")
        if vor(Q): r["urteil"] = "einzeln uebersprungen: hinter einem Vorbau"; br.append(r); continue
        f = form_aus_kanten(B, Q, anteil_min=a.anteil_min, kante=a.kante); r["fenster"] = f
        if "fehler" in f: r["urteil"] = "einzeln: Form nicht messbar (bleibt Rechteck): " + f["fehler"]; br.append(r); continue
        fi = (f["u0"], f["u1"], f["z0"], f["z1"]); bf, hf = fi[1] - fi[0], fi[3] - fi[2]; n = None
        gs = [x for x in E if x.get("nische") and abs((x["u1"] - x["u0"]) - bf) <= 0.25 * bf and abs((x["z1"] - x["z0"]) - hf) <= 0.25 * hf and abs(x["z0"] - fi[2]) <= 0.25 * hf]
        if gs:                                                             # Geschwister: dessen Nische, um den Fenstermittelpunkt/die Sohlbank verschoben, ist nur die SUCHZONE
            x = min(gs, key=lambda x: abs(x["z0"] - fi[2])); N = x["nische"]; du = (fi[0] + fi[1] - x["u0"] - x["u1"]) / 2; dz = fi[2] - x["z0"]
            Z_ = (N["u0"] + du, N["u1"] + du, N["z0"] + dz, N["z1"] + dz); r["zone_aussen"] = [round(v, 2) for v in Z_]; r["geschwister"] = [x["u0"], x["u1"], x["z0"], x["z1"]]
            n = form_aus_kanten(B, Z_, innen=fi, anteil_min=a.anteil_min, kante=a.kante); r["nische"] = n
        bil = lade(r["zone_aussen"]); form_bestaetigen(f, bil, Q, **kw)
        if n is not None and "fehler" not in n: form_bestaetigen(n, bil, r["zone_aussen"], innen=fi, **kw)
        if n is not None and "fehler" not in n: t = tiefen(npz, n, f, fremd=fremd(n)) if npz is not None else dict(nische=None, fenster=None)
        else: t = tiefe_einzeln(npz, f) if npz is not None else dict(fenster=None); t.setdefault("nische", None)
        r["tiefe"] = t
        E.append(_eintrag(f, n, t, q.get("stimmen_min", 0), a, "nischen_fenster (einzeln" + (", Nischenzone vom Geschwister" if n is not None else "") + "): Listenfenster -> Umriss aus Kanten des 1-cm-Wandbilds -> Tiefe aus dem Ebenen-Sweep", r)); br.append(r)
    geschwister_tiefe(E)
    return E, br


def durchblick_umrisse(pfad, fid):
    """26.11.2026 (1122zi2 f01: im Tor der Durchfahrt sehen die Fotos die Fenster des Hauses DAHINTER; der Erkenner meldet dort 'fenster' und der Gleichstand-Fix
    liess den Umriss erstmals zu): gebaute Oeffnungen dieser Wand (audit/oeffnungen_auto.json, 'gebaut', Form u/breite/unten/kaempfer/scheitel) als Umriss-Polygone
    (u, z). Fehlt die Datei oder ein Mass -> keine (Verhalten wie vorher)."""
    try: F = json.load(open(pfad)).get(fid) or {}
    except (OSError, ValueError): return []
    out = []
    for o in F.get("oeffnungen", []) if isinstance(F, dict) else []:
        try:
            if not o.get("gebaut"): continue
            b = float(o["breite"]); u = float(o["u"]); P = umriss(o.get("form") or "gerade", u - b / 2, u + b / 2, float(o.get("unten", 0.0)), float(o["kaempfer"]), float(o["scheitel"]), schritt=0.05)
            out.append(P[:, :2])
        except (KeyError, TypeError, ValueError): continue
    return out


def in_durchblick(polys, kasten):
    """Mitte des Kastens (u0, u1, z0, z1, ...) innerhalb eines Oeffnungs-Umrisses (Strahlverfahren)."""
    u, z = (kasten[0] + kasten[1]) / 2, (kasten[2] + kasten[3]) / 2
    for P in polys:
        x, y = P[:, 0], P[:, 1]; x2, y2 = np.roll(x, -1), np.roll(y, -1); m = (y > z) != (y2 > z)
        if np.count_nonzero(u < (x2[m] - x[m]) * (z - y[m]) / (y2[m] - y[m]) + x[m]) % 2: return True
    return False


def kontrollbild(grau, rast, br, pfad, rand=1.0):
    import cv2
    if not br: return
    U0 = min(r["zone_aussen"][0] for r in br) - rand; U1 = max(r["zone_aussen"][1] for r in br) + rand; Z0 = min(r["zone_aussen"][2] for r in br) - rand; Z1 = max(r["zone_aussen"][3] for r in br) + rand
    u0, z1, c = rast; j0, j1 = int(max(0, (U0 - u0) / c)), int(min(grau.shape[1], (U1 - u0) / c)); i0, i1 = int(max(0, (z1 - Z1) / c)), int(min(grau.shape[0], (z1 - Z0) / c))
    im = cv2.cvtColor(np.ascontiguousarray(grau[i0:i1, j0:j1]).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    def zeichne(o, farbe):
        P = umriss(o["bogen"]["form"], o["u0"], o["u1"], o["z0"], o["bogen"]["kaempfer"], o["bogen"]["scheitel"])
        pts = np.stack([(P[:, 0] - u0) / c - j0, (z1 - P[:, 1]) / c - i0], 1).round().astype(np.int32); cv2.polylines(im, [pts], False, farbe, 2)
    for r in br:
        a_ = r["zone_aussen"]; cv2.rectangle(im, (int((a_[0] - u0) / c) - j0, int((z1 - a_[3]) / c) - i0), (int((a_[1] - u0) / c) - j0, int((z1 - a_[2]) / c) - i0), (160, 160, 160), 1)
        if "fehler" not in (r.get("nische") or {"fehler": 1}): zeichne(r["nische"], (0, 200, 255))
        if "fehler" not in (r.get("fenster") or {"fehler": 1}): zeichne(r["fenster"], (0, 0, 255))
        cv2.putText(im, r["urteil"][:60], (int((a_[0] - u0) / c) - j0, max(15, int((z1 - a_[3]) / c) - i0 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 120, 0), 1)
    cv2.imwrite(pfad, im)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("fenster"); ap.add_argument("ordner"); ap.add_argument("fein")
    ap.add_argument("--nur", nargs="*"); ap.add_argument("--aus", help="Ausgabeordner (Standard: neben fenster_auto.json, Datei wird ersetzt)")
    ap.add_argument("--min_stimmen", type=int, default=2, help="Erkennerkaesten ab so vielen Stimmen sind ZONE (die Form entscheiden Kanten + Tiefe)")
    ap.add_argument("--anteil_min", type=float, default=0.5, help="ANNAHME: mindestens die Haelfte des Umrisses liegt auf einer Bildkante")
    ap.add_argument("--kante", type=float, default=4.0, help="ANNAHME: Kante = Normalengradient > 4 x Median-Gradient (Rauschen) der Zone")
    ap.add_argument("--nische_min", type=float, default=0.05, help="Nische gilt ab so viel m hinter der Wand (= ein Sweep-Schritt 5 cm)")
    ap.add_argument("--flaeche_max_anteil", type=float, default=0.5); ap.add_argument("--fenster_tiefe", type=float, default=0.12, help="ANNAHME, wenn der Sweep im Fenster nichts misst (wie bauteile.fenster_aus_json)")
    ap.add_argument("--kameras", help="messprotokoll-Ordner mit K-*.json (Standard: <Objekt>/messprotokoll neben audit/) - Blickwinkel fuer lage_am_rahmen")
    a = ap.parse_args()
    import cv2
    mp_ = a.kameras or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(a.fenster))), "messprotokoll")
    aus = a.aus or os.path.dirname(os.path.abspath(a.fenster)); os.makedirs(aus, exist_ok=True)
    J = json.load(open(a.fenster)); E = json.load(open(os.path.join(a.ordner, "elemente.json")))["fassaden"]
    FF = {F["id"]: F for F in json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]}
    VB = {}; vj_ = os.path.join(os.path.dirname(os.path.abspath(a.fenster)), "vorbauten_auto.json")
    if os.path.exists(vj_):
        for F_ in json.load(open(vj_)).get("fassaden", []):
            VB[F_["id"]] = [dict(u0=g_["u0"], u1=g_["u1"], z0=min(g_["z0"], (g_.get("galerie") or {}).get("z_fuss") or g_["z0"]), z1=g_["z1"]) for g_ in F_["gruppen"]]
    bericht = {}; n_paare = 0
    for fid, F in J.items():
        if not isinstance(F, dict) or "fenster" not in F or (a.nur and fid not in a.nur): continue
        png = os.path.join(a.fein, f"ortho_{fid}.png")
        if fid not in FF or not os.path.exists(png): bericht[fid] = "kein feines Wandbild"; continue
        rs = FF[fid]["raster"]; grau = cv2.imread(png, cv2.IMREAD_GRAYSCALE); B = Bild(grau, rs["u0"], rs["z1"], rs["zelle"])
        nz = os.path.join(a.ordner, f"tiefe_{fid}.npz"); npz = dict(np.load(nz)) if os.path.exists(nz) else None
        k = [(e["u0"], e["u1"], e["z0"], e["z1"], e.get("stimmen", 0)) for e in (E.get(fid) or {}).get("elemente", []) if e.get("klasse") in ("fenster", "bogen") and e.get("stimmen", 0) >= a.min_stimmen]
        k += [(q["u0"], q["u1"], q["z0"], q["z1"], q.get("stimmen_min", a.min_stimmen)) for q in F["fenster"]]
        DB = durchblick_umrisse(os.path.join(os.path.dirname(os.path.abspath(a.fenster)), "oeffnungen_auto.json"), fid)
        weg_ = [x for x in k if in_durchblick(DB, x)]; k = [x for x in k if not in_durchblick(DB, x)]
        for x in weg_: print(f"{fid}: Zone u {x[0]:.2f}..{x[1]:.2f} z {x[2]:.2f}..{x[3]:.2f} uebersprungen: Mitte in gebauter Oeffnung (Durchblick, kein Wandfenster)")
        bil = lambda kasten, fid=fid, rs=rs: einzelbilder(a.fein, fid, (rs["u0"], rs["z1"], rs["zelle"]), kasten)     # je Zone zugeschnitten laden (Speicher)
        blick = blick_tan_laden(mp_, FF[fid]) if os.path.isdir(mp_) else None
        if blick is None or not blick.anzahl: print(f"{fid}: WARNUNG keine Kameras in {mp_} - Fensterlage ohne Parallaxe-Ausgleich (lage_rahmen.fehler)"); blick = None
        neu, br = fassade_auswerten(B, k, npz, a, VB.get(fid, ()), bil, [q for q in F["fenster"] if not in_durchblick(DB, (q["u0"], q["u1"], q["z0"], q["z1"]))], blick=blick)
        bericht[fid] = br
        if not neu: continue
        ub = lambda q: (q.get("nische") or q)
        F["fenster"] = [q for q in F["fenster"] if not any(min(q["u1"], ub(x)["u1"]) > max(q["u0"], ub(x)["u0"]) and min(q["z1"], ub(x)["z1"]) > max(q["z0"], ub(x)["z0"]) for x in neu)] + neu
        n_paare += sum(1 for x in neu if x.get("nische")); kontrollbild(grau, (rs["u0"], rs["z1"], rs["zelle"]), br, os.path.join(aus, f"nischen_fenster_{fid}.jpg"))
        for r in br: print(f"{fid}: {r['urteil']}")
    if not any(isinstance(v, list) and v for v in bericht.values()): print("keine Nischen-/Fensterpaare"); json.dump(bericht, open(os.path.join(aus, "nischen_fenster.json"), "w"), indent=1); return 3
    ziel = os.path.join(aus, os.path.basename(a.fenster))
    if os.path.abspath(ziel) == os.path.abspath(a.fenster): shutil.copy(a.fenster, a.fenster[:-5] + "_vor_nischen.json")
    json.dump(J, open(ziel, "w"), indent=1); json.dump(bericht, open(os.path.join(aus, "nischen_fenster.json"), "w"), indent=1)
    n_neu = sum(len(v) for v in bericht.values() if isinstance(v, list) and any("fenster" in r and "fehler" not in r["fenster"] for r in v))
    print(f"-> {ziel}: {n_paare} Fenster mit Nische"); return 0 if (n_paare or n_neu) else 3


if __name__ == "__main__": sys.exit(main())
