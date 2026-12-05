#!/usr/bin/env python3
"""wolke_draehte.py - duenne linienhafte Strukturen FREI IM RAUM aus der dichten Wolke nehmen (Draehte, Oberleitung, Spann-/Tragseile) - nur fuer die ANZEIGE.

Anlass 24.11.2026 (Nutzer am 3D-Artifact schwabentor-1122, Ebene "Dichte Wolke (Fotofarben)"): neben der Nordseite eine Fehlerwolke aus diagonalen
duennen Linien (Strassenbahn-Oberleitung + Spanndraehte vor dem Turm, y-z-Schnitt schraeg (y10,z15)->(y20,z8), x-z-Strich (x3,z10)->(x6,z25)) und ein
schraeger Strich oben an der Spitze (z 40-50). Die Wolke ist nur Lage-Veto; die Anzeige (tools/modell_3d_html.py) soll sie aber nicht als Gebaeude zeigen.
Vorher gab es keinen Draht-Filter fuer die WOLKE (grep draht/kabel/oberleitung: nur Bildmasken - dach_aus_fotos Schliessung 9 px, drehkoerper_aus_fotos
Himmelslauf, befundliste Kantenzuege ausserhalb der Modellflaeche, haufen_klaeren Wandblatt-Merkmal fuer das Grundriss-Tor).

BEFUND AM ECHTEN AUSSCHNITT (Nordturm 1122, 1 Punkt je 10-cm-Voxel): die Oberleitung steht in der dichten Wolke NUR selten als duenne Linie
(z. B. 5-m-Draht schraeg ueber der Wand, Fahrdraht im Tor z ~6,5); meist als schmales schraeges BLATT ("Fahne", 0,7-0,8 m breit, 4 m lang): die
Tiefe eines Drahts ist quer zur Blickrichtung unsicher, MVS verschmiert ihn laengs der Sichtstrahlen. Darum zwei Stufen:
VERFAHREN (dichte-unabhaengig, weil auf belegten Voxeln statt Punkten gezaehlt wird):
  1. Voxel (Kante v = 0,10 m), belegt ab 1 Punkt; Mittelpunkte = Analyseeinheiten.
  2. LINIEN: lokale PCA je Voxel im Radius r = 0,5 m: Linearitaet 1 - l2/l1 >= 0,7 und hoechstens 4,5 x Linienwert (2r/v+1) belegte Nachbarn;
     Gegenprobe im weiten Radius R = 1,2 m: Anteil der Nachbarn auf der lokalen Linie (<= 0,25 m) >= 0,45 - Gesims, Dachkante, Sturz haengen an
     Wand/Dach -> viele Nachbarn neben der Linie -> bleibt. Zusammenhang (<= 2,5 v); Zug >= 1,5 m lang und mehr als 20 Grad von der Lotrechten.
     LOTRECHTE Zuege bleiben immer (Wetterstange, Turmspitze, Blitzableiter, Mast). Saum (Drahtenden) mit halber Schwelle.
  3. FAHNEN: Blatt-Voxel (l3/l2 <= 0,2) mit aehnlicher Normale (cos >= 0,9) verbunden -> Segmente; Fahne = >= 2,5 m lang, <= 1,5 m breit, 2,5x so
     lang wie breit, SCHRAEG (Blattnormale |n_z| 0,25..0,95: lotrechte Wandstreifen zwischen Gesimsen und waagrechte Gesimsoberseiten bleiben) und
     NICHT GETRAGEN: liegen die Nachbarn ausserhalb der Blattebene (<= 0,7 m) auf EINEM grossen Blatt (l3/l2 <= 0,2, >= 2 m breit im 2-m-Umkreis
     = Wand/Dach), bleibt der Streifen (angebundenes Vordach, Gesims). Bis zu 3 Durchgaenge (eine Fahne, die nur eine andere Fahne beruehrte).
  4. FREIRAUM (nur mit --sicht, Export aus dem SfM-Modell per --sicht_export, venv-colmap): jede SfM-Beobachtung heisst "Kamera c sieht Punkt q im
     Foto" - alles auf dem Strahl c -> q bis 1,0 m vor q ist leer. Ein Voxel faellt, wenn >= 3 verschiedene Kameras aus mehr als einer Richtung
     (Gleichrichtung <= 0,99) durch seinen Kern (<= 0,5 v vom Strahl) hindurchsehen, doppelt so viele wie Kameras, die dort selbst SfM-Punkte sehen,
     Streifschuesse an flachen Voxeln (|d.n| < 0,3) nicht zaehlen und >= 30 % der Nachbarn (0,3 m) ebenso durchleuchtet sind (Rand eines echten
     Erkers/Vordachs, unter dem ein Strahl durchstreift, bleibt). Ein Erker verdeckt die Wand in den Fotos wirklich -> keine Strahlen -> bleibt;
     vor dem Himmel (Wetterstange) gibt es keine Strahlen. Rahmen-Gegenprobe: Kamerazentren des Exports gegen SFM-AUSRICHTUNG (> 0,1 m -> aus).
GRENZEN: ohne --sicht bleiben Draht/Fahne naeher als ~0,7-1,2 m an Wand oder Vordach stehen; lotrechte Fahnen braucht der Freiraum-Test.
  Fensterscheiben koennen fallen (SfM sieht Innenraum/Spiegelung dahinter). Was naeher als 1 m vor der Wand liegt, prueft auch der Freiraum nicht. Der "Strich an der Spitze" (x-z schraeg z 39-48) ist die nach +x geneigte DACHFLAECHE (Draufsicht Dreieck, Basis an
  der Traufe x 3,3, y 10-20) von der Kante gesehen - echt, bleibt (kein Streifen).
ORIGINAL BLEIBT: geschrieben wird eine gefilterte Kopie (gleiche Dateinamen in --aus), Bericht-JSON und Kontrollbild.

Aufruf: tools/py tools/wolke_draehte.py WOLKE.npy [--farben F.npy] --aus ORDNER [--bericht B.json] [--bild K.jpg]
"""
import argparse, json, os, sys, time
import numpy as np

VOXEL = 0.10; R_LOKAL = 0.5; R_WEIT = 1.2; MIN_LIN = 0.7; N_LINIE_FAKTOR = 4.5; AUF_TOL = 0.25; MIN_AUF = 0.45; MIN_LAENGE = 1.5; LOT_GRAD = 20.0
# Fahnen (Draht als schmales Blatt verschmiert, 24.11.: Strich an der Spitze 1,1 m x 0,45 m x 0,1 m)
MAX_DUENN = 0.2; NORMAL_COS = 0.9; FAHNE_MIN_LAENGE = 2.5; FAHNE_MAX_BREITE = 1.5; FAHNE_SCHLANK = 2.5; FAHNE_ANBINDUNG_M = 0.7; FAHNE_TRAEGER_DUENN = 0.2; FAHNE_TRAEGER_M = 2.0; FAHNE_NZ = (0.25, 0.95)   # Blattnormale: |n_z| < 0,25 = lotrechtes Blatt (Wandstreifen), > 0,95 = waagrecht (Gesimsoberseite, Flachdach) -> bleibt


GPU_AN = os.environ.get("RCPARK_DRAEHTE_GPU", "1") != "0"   # 05.12.2026 Laufzeit LZ1 (draehte 214 s, GPU 0 %): lokale PCA je Voxel auf der GPU (float64); 0 = CPU
GPU_BLOCK = 16384                                             # Voxel je GPU-Block (~0,06 GB je Q-Kopie bei K=126, float64); bei OOM halbiert
GPU_FREI = os.environ.get("RCPARK_DRAEHTE_FREI_GPU", "1") != "0"                  # Freiraum-Abtastung (SfM-Strahlen) auf der GPU, 0 = CPU
GPU_FREI_BLOCK = 1_500_000; GPU_MIN_STRAHLEN = 2000          # Abtastpunkte je GPU-Block (bei OOM halbiert); darunter CPU
GPU_KNN = os.environ.get("RCPARK_DRAEHTE_KNN_GPU", "1") != "0"                    # Nachbarsuche der Voxel (statt cKDTree) auf der GPU, 0 = CPU
GPU_MIN_VOXEL = 20000                                         # darunter lohnt der Transfer nicht (CPU)
_GPU = [None]; _GP = [None, None]                             # [torch|False|None], [P (Referenz, gegen id-Wiederverwendung), P auf der GPU]


def _gpu():
    """torch-Modul, wenn GPU_AN und CUDA sichtbar; sonst None (einmal je Prozess LAUT gemeldet, wenn die GPU gewuenscht, aber nicht da ist)."""
    if _GPU[0] is None:
        _GPU[0] = False
        if GPU_AN:
            try:
                import torch
                if torch.cuda.is_available(): _GPU[0] = torch
                else: print("WARNUNG wolke_draehte: GPU gewuenscht (RCPARK_DRAEHTE_GPU), aber keine CUDA-Karte sichtbar - PCA auf der CPU (gleiches Ergebnis, langsamer)", flush=True)
            except Exception as ex: print(f"WARNUNG wolke_draehte: torch nicht ladbar ({type(ex).__name__}: {str(ex)[:100]}) - PCA auf der CPU", flush=True)
    return _GPU[0] or None


def _pca_gpu(T, P, nb, gueltig, block=None):
    """_pca mit Gather + gewichtetem Mittel + Kovarianz (einsum) auf der GPU in float64, die 3x3-Eigenzerlegung danach auf der CPU (LAPACK wie vorher).
    Summenreihenfolge anders -> Kovarianz bis ~1e-16 relativ gleich, Schwellenentscheidungen gleich (Test); Eigenvektor-Vorzeichen frei (wird nur als |.|
    oder quadratisch genutzt). OOM: Block halbiert; unter 1024 -> RuntimeError (Aufrufer faellt LAUT auf CPU)."""
    block = block or GPU_BLOCK; k = len(nb); TEST = int(os.environ.get("RCPARK_TEST_OOM_AB", "0") or 0)
    def hol(x, sl): return x[sl] if T.is_tensor(x) else T.as_tensor(np.ascontiguousarray(x[sl]), device="cuda")      # nb/gueltig kommen von der GPU-Nachbarsuche (Tensoren) oder von der CPU (numpy)
    if _GP[0] is not P: _GP[0] = P; _GP[1] = T.as_tensor(np.ascontiguousarray(P, dtype=np.float64), device="cuda")
    Pg = _GP[1]; n_o = np.zeros(k, np.float64); C_o = np.zeros((k, 3, 3), np.float64); m_o = np.zeros((k, 3), np.float64)
    s = 0
    while s < k:
        sl = slice(s, min(k, s + block))
        try:
            if TEST and block > TEST: raise T.OutOfMemoryError(f"CUDA out of memory (Test RCPARK_TEST_OOM_AB={TEST}, Block {block})")
            gm = hol(gueltig, sl); w = gm.to(T.float64); n = w.sum(1); nn = n.clamp(min=1)[:, None]
            ii = T.where(gm, hol(nb, sl), T.zeros_like(hol(nb, sl)))
            Q = Pg[ii]; mu = (Q * w[..., None]).sum(1) / nn; d = (Q - mu[:, None, :]) * w[..., None]
            C = T.einsum("kia,kib->kab", d, d) / nn[..., None]      # eigh NICHT auf der GPU: batched syevj braucht ~0,5 MiB je Matrix (4096 -> 2,1 GiB gemessen 05.12.)
            n_o[sl] = n.cpu().numpy(); C_o[sl] = C.cpu().numpy(); m_o[sl] = mu.cpu().numpy(); s = sl.stop
        except (RuntimeError, T.OutOfMemoryError) as ex:
            if "out of memory" not in str(ex).lower() or block <= 1024: raise
            block //= 2; T.cuda.empty_cache(); print(f"WARNUNG wolke_draehte: GPU-Speicher knapp - PCA-Block halbiert auf {block} (weiter auf der GPU)", flush=True)
    l_o, e_o = np.linalg.eigh(C_o)                                    # 3x3 je Voxel auf der CPU (LAPACK wie _pca_cpu; 0,3 s je 1,5 M Voxel, der Rest war Gather/einsum)
    return n_o, np.maximum(l_o, 0), e_o, m_o


def _pca(P, nb, gueltig):
    """P (m,3) Voxelmitten, nb (k,K) Nachbarindizes, gueltig (k,K) Maske -> n, Eigenwerte (k,3) aufsteigend, Eigenvektoren (k,3,3) Spalten, Schwerpunkt.
    GPU (Standard, RCPARK_DRAEHTE_GPU=0 = CPU) ab 20000 Voxeln; Rueckfall auf die CPU nie still."""
    T = _gpu() if (len(nb) >= GPU_MIN_VOXEL or (_GPU[0] and _GPU[0].is_tensor(nb))) else None      # Tensoren (GPU-Nachbarsuche) rechnen immer auf der GPU
    if T is not None:
        try: return _pca_gpu(T, P, nb, gueltig)
        except RuntimeError as ex: print(f"WARNUNG wolke_draehte: GPU-PCA gescheitert ({type(ex).__name__}: {str(ex)[:120]}) - ab jetzt CPU (gleiches Ergebnis, langsamer)", flush=True); _GPU[0] = False
    _T = sys.modules.get("torch")                                                                   # Rueckfall: Tensoren der GPU-Nachbarsuche fuer numpy wandeln
    if _T is not None and _T.is_tensor(nb): nb = nb.cpu().numpy()
    if _T is not None and _T.is_tensor(gueltig): gueltig = gueltig.cpu().numpy()
    return _pca_cpu(P, nb, gueltig)


def _pca_cpu(P, nb, gueltig):
    w = gueltig.astype(np.float64); n = w.sum(1); nn = np.maximum(n, 1)[:, None]
    Q = P[np.where(gueltig, nb, 0)]                                                     # (k,K,3)
    mu = (Q * w[..., None]).sum(1) / nn
    d = (Q - mu[:, None, :]) * w[..., None]
    C = np.einsum("kia,kib->kab", d, d) / nn[..., None]
    l, e = np.linalg.eigh(C)
    return n, np.maximum(l, 0), e, mu


class _Baum:
    """cKDTree der Voxelmitten; mit im_hintergrund=True wird er in einem Faden gebaut (waehrend die GPU rechnet) und erst bei der ersten Suche abgewartet."""
    def __init__(self, V, im_hintergrund=False):
        import threading
        from scipy.spatial import cKDTree
        self._t = None; self._V = V; self._th = None
        if im_hintergrund: self._th = threading.Thread(target=self._bau, daemon=True); self._th.start()
        else: self._bau()
    def _bau(self):
        from scipy.spatial import cKDTree
        self._t = cKDTree(self._V)
    def baum(self):
        if self._th is not None: self._th.join(); self._th = None
        return self._t
    def query_ball_point(self, *a, **k): return self.baum().query_ball_point(*a, **k)
    def query(self, *a, **k): return self.baum().query(*a, **k)


class _Gitter:
    """Nachbarsuche auf der GPU fuer Voxelmitten auf dem Voxelgitter (V = (ganze Zahl + 0,5) x voxel): Gitterschluessel sortiert, je Anfrage alle Gitterversatze bis zum Radius
    nachschlagen (torch.searchsorted), Abstand aus den ECHTEN Koordinaten (d2 = (dx^2 + dy^2) + dz^2 < radius^2 - dieselbe Regel wie cKDTree.query(distance_upper_bound), sie
    entscheidet an der Kugelgrenze nach Rundungsrauschen und wurde an echten Daten nachgemessen), die K naechsten (bei Gleichstand nach Versatzreihenfolge; cKDTree: beliebig - nur
    bei > K Nachbarn, dort sind die Voxel dick und fallen aus der Linienpruefung ohnehin heraus). Wirft ValueError, wenn V nicht auf dem Gitter liegt (Aufrufer: cKDTree)."""
    def __init__(self, T, V, voxel):
        self.T = T; self.voxel = voxel; iv = np.rint(V / voxel - 0.5)
        if np.abs(V / voxel - 0.5 - iv).max() > 1e-6: raise ValueError("Voxelmitten liegen nicht auf dem Gitter")
        iv = iv.astype(np.int64); self.pad = int(np.ceil(R_WEIT / voxel)) + 2; mn = iv.min(0) - self.pad; sp = iv.max(0) - mn + 1 + self.pad
        self.mn = mn; self.s1 = int(sp[1]); self.s2 = int(sp[2])
        key = ((iv[:, 0] - mn[0]) * self.s1 + (iv[:, 1] - mn[1])) * self.s2 + (iv[:, 2] - mn[2])
        if key.max() >= 2 ** 62: raise ValueError("Gitterschluessel zu gross")
        kg = T.as_tensor(key, device="cuda"); o = T.argsort(kg); self.ks = kg[o]; self.perm = o; self.key = kg
        self.Vg = T.as_tensor(np.ascontiguousarray(V, dtype=np.float64), device="cuda"); self._off = {}
    def versatz(self, radius):
        if radius not in self._off:
            m = int(np.floor(radius / self.voxel + 1e-9)) + 1; g = np.arange(-m, m + 1); o = np.array(np.meshgrid(g, g, g, indexing="ij")).reshape(3, -1).T
            d2 = (o * o).sum(1); keep = d2 <= (radius / self.voxel) ** 2 + 1e-6; o = o[keep]; d2 = d2[keep]; z = np.lexsort((o[:, 2], o[:, 1], o[:, 0], d2)); o = o[z]
            self._off[radius] = self.T.as_tensor((o[:, 0] * self.s1 + o[:, 1]) * self.s2 + o[:, 2], device="cuda")
        return self._off[radius]
    def nachbarn(self, q, radius, K):
        """Wie _nachbarn1, bei Speichermangel wird die Anfrage LAUT halbiert (bis 256 Voxel; darunter RuntimeError -> Aufrufer rechnet auf der CPU)."""
        T = self.T; TEST = int(os.environ.get("RCPARK_TEST_OOM_AB", "0") or 0)
        try:
            if TEST and len(q) > TEST: raise T.OutOfMemoryError(f"CUDA out of memory (Test RCPARK_TEST_OOM_AB={TEST}, Anfrage {len(q)})")
            return self._nachbarn1(q, radius, K)
        except (RuntimeError, T.OutOfMemoryError) as ex:
            if "out of memory" not in str(ex).lower() or len(q) <= 256: raise
            T.cuda.empty_cache(); h = len(q) // 2; print(f"WARNUNG wolke_draehte: GPU-Speicher knapp - Nachbarsuche halbiert auf {h} Voxel (weiter auf der GPU)", flush=True)
            a = self.nachbarn(q[:h], radius, K); b = self.nachbarn(q[h:], radius, K); return T.cat([a[0], b[0]]), T.cat([a[1], b[1]])
    def _nachbarn1(self, q, radius, K):
        """q (b,) Voxelnummern (Tensor) -> (ii (b,K) int64 Nachbarnummern aufsteigend nach Abstand, g (b,K) bool gueltig)."""
        T = self.T; off = self.versatz(radius); b = len(q); nk = self.key[q][:, None] + off[None, :]
        pos = T.clamp(T.searchsorted(self.ks, nk.reshape(-1)), 0, len(self.ks) - 1).reshape(b, -1); gef = self.ks[pos] == nk; del nk
        qi, oi = T.nonzero(gef, as_tuple=True); nb = self.perm[pos[qi, oi]]; del pos, gef
        dx = self.Vg[nb] - self.Vg[q[qi]]; d2 = (dx[:, 0] * dx[:, 0] + dx[:, 1] * dx[:, 1]) + dx[:, 2] * dx[:, 2]; ok = d2 < radius * radius
        qi, oi, nb, d2 = qi[ok], oi[ok], nb[ok], d2[ok]
        z = T.argsort(d2, stable=True); qi, oi, nb = qi[z], oi[z], nb[z]; z = T.argsort(qi, stable=True); qi, nb = qi[z], nb[z]              # je Anfrage nach Abstand (Gleichstand: Versatzreihenfolge)
        cnt = T.bincount(qi, minlength=b); start = T.cumsum(cnt, 0) - cnt; rang = T.arange(len(qi), device="cuda") - start[qi]; ok = rang < K
        ii = T.zeros((b, K), dtype=T.int64, device="cuda"); g = T.zeros((b, K), dtype=T.bool, device="cuda"); ii[qi[ok], rang[ok]] = nb[ok]; g[qi[ok], rang[ok]] = True
        return ii, g
    def auf(self, kand, radius, K, mu, ach, auf_tol, block=512):
        """Anteil der Nachbarn im weiten Radius auf der lokalen Linie (Formeln wie merkmale auf der CPU) fuer die Kandidaten kand (numpy) -> (len(kand),) float."""
        T = self.T; out = np.zeros(len(kand), np.float64); mu_g = T.as_tensor(mu, device="cuda"); ach_g = T.as_tensor(ach, device="cuda")
        for s in range(0, len(kand), block):
            q = T.as_tensor(kand[s:s + block], device="cuda"); ii, g = self.nachbarn(q, radius, K)
            Q = self.Vg[T.where(g, ii, T.zeros_like(ii))] - mu_g[q][:, None, :]; a_ = ach_g[q]; pr = (Q * a_[:, None, :]).sum(2)[..., None] * a_[:, None, :]; dq = Q - pr
            quer = T.sqrt((dq * dq).sum(2)); v = T.where(g[:, -1], T.zeros(len(q), dtype=T.float64, device="cuda"), ((quer <= auf_tol) & g).sum(1) / T.clamp(g.sum(1), min=1))
            out[s:s + block] = v.cpu().numpy()
        return out


def merkmale(V, voxel=VOXEL, r=R_LOKAL, R=R_WEIT, min_lin=MIN_LIN, n_faktor=N_LINIE_FAKTOR, auf_tol=AUF_TOL, workers=2, block=50000):
    """Je Voxelmitte: n (belegte Nachbarvoxel in r), lin = 1 - l2/l1 (Linie ~1, Flaeche/Koerper klein), achse; fuer lokale Linienkandidaten
    (lin >= min_lin, n <= n_faktor x Linienwert 2r/v+1) zusaetzlich auf = Anteil der Nachbarn in R, die auf der Linie liegen (Abstand <= auf_tol).
    Dazu duenn = l3/l2 (Blatt ~0, Linie/Koerper ~1) und normale (lokale Blattnormale) fuer die Fahnen-Stufe.
    Rueckgabe n, lin, auf (nicht geprueft = 0), n_max, duenn, normale, Baum."""
    from scipy.spatial import cKDTree
    M = len(V); T = _gpu() if (GPU_KNN and M >= GPU_MIN_VOXEL) else None; G = None
    if T is not None:
        try: G = _Gitter(T, V, voxel)
        except Exception as ex:
            if not (isinstance(ex, (RuntimeError, ValueError)) or type(ex).__name__ == "OutOfMemoryError"): raise
            print(f"WARNUNG wolke_draehte: GPU-Nachbarsuche nicht moeglich ({type(ex).__name__}: {str(ex)[:120]}) - cKDTree auf der CPU (gleiches Ergebnis, langsamer)", flush=True); G = None
    tree = _Baum(V, im_hintergrund=G is not None)                                         # Baum wird nur fuer die kleinen Nachfolgesuchen gebraucht: bei GPU-Suche im Hintergrund gebaut
    n_max = int(round(n_faktor * (2 * r / voxel + 1)))                                  # mehr belegte Nachbarn = mehr als ein dicker Draht -> keine Linie
    K = int(np.ceil(1.6 * np.pi * r * r / voxel ** 2)) + 1                               # volle Flaeche + Rauschen
    n_r = np.zeros(M, np.int32); lin = np.zeros(M, np.float32); ach = np.zeros((M, 3), np.float64); mu = np.zeros((M, 3), np.float64)
    duenn = np.ones(M, np.float32); nrm = np.zeros((M, 3), np.float32)
    if G is not None:
        try:
            gekappt = []
            for s in range(0, M, GPU_BLOCK):
                sl = slice(s, min(M, s + GPU_BLOCK)); ii_t, g_t = G.nachbarn(T.arange(sl.start, sl.stop, device="cuda"), r, K)
                n_, l_, e_, m_ = _pca(V, ii_t, g_t); n_r[sl] = n_; lin[sl] = 1 - l_[:, 1] / np.maximum(l_[:, 2], 1e-12); ach[sl] = e_[:, :, 2]; mu[sl] = m_
                duenn[sl] = l_[:, 0] / np.maximum(l_[:, 1], 1e-12); nrm[sl] = e_[:, :, 0]; gekappt.append(np.flatnonzero(n_ >= K) + sl.start)
            gk = np.concatenate(gekappt) if gekappt else np.zeros(0, np.int64)
            # Voxel mit mehr als K Nachbarn (dicke Koerper, ~0,5 %): welche K von den gleich weit entfernten behalten werden, entscheidet cKDTree nach seiner Baumreihenfolge - das bestimmt
            # duenn/Normale (Schwelle der Fahnen-Stufe). Diese Voxel darum wie bisher mit cKDTree (CPU) rechnen -> gleiche Ergebnisse wie der CPU-Weg, nicht nur gleiche Entscheidungen.
            for s in range(0, len(gk), block):
                ki = gk[s:s + block]; dd, ii = tree.query(V[ki], k=K, distance_upper_bound=r, workers=workers); g = np.isfinite(dd)
                n_, l_, e_, m_ = _pca(V, ii, g); n_r[ki] = n_; lin[ki] = 1 - l_[:, 1] / np.maximum(l_[:, 2], 1e-12); ach[ki] = e_[:, :, 2]; mu[ki] = m_
                duenn[ki] = l_[:, 0] / np.maximum(l_[:, 1], 1e-12); nrm[ki] = e_[:, :, 0]
        except RuntimeError as ex:
            if "out of memory" not in str(ex).lower(): raise
            print(f"WARNUNG wolke_draehte: GPU-Speicher knapp bei der Nachbarsuche ({str(ex)[:100]}) - cKDTree auf der CPU (gleiches Ergebnis, langsamer)", flush=True); G = None; T.cuda.empty_cache()
    if G is None:
        for s in range(0, M, block):
            sl = slice(s, s + block); dd, ii = tree.query(V[sl], k=K, distance_upper_bound=r, workers=workers); g = np.isfinite(dd)
            n_, l_, e_, m_ = _pca(V, ii, g); n_r[sl] = n_; lin[sl] = 1 - l_[:, 1] / np.maximum(l_[:, 2], 1e-12); ach[sl] = e_[:, :, 2]; mu[sl] = m_
            duenn[sl] = l_[:, 0] / np.maximum(l_[:, 1], 1e-12); nrm[sl] = e_[:, :, 0]
    lin[(n_r < 5) | (n_r > n_max)] = 0
    kand = np.flatnonzero(lin >= min_lin); auf = np.zeros(M, np.float32)
    Kw = int(round(n_faktor * 2 * (2 * R / voxel + 1))) + 1                             # weite Kappe: doppelter dicker Draht; erreicht -> Struktur ringsum
    if G is not None and len(kand):
        try: auf[kand] = G.auf(kand, R, Kw, mu, ach, auf_tol)
        except RuntimeError as ex:
            if "out of memory" not in str(ex).lower(): raise
            print(f"WARNUNG wolke_draehte: GPU-Speicher knapp bei der Nachbarsuche ({str(ex)[:100]}) - cKDTree auf der CPU (gleiches Ergebnis, langsamer)", flush=True); G = None; T.cuda.empty_cache()
    if G is None:
        for s in range(0, len(kand), block):
            ki = kand[s:s + block]; dd, ii = tree.query(V[ki], k=Kw, distance_upper_bound=R, workers=workers); g = np.isfinite(dd)
            Q = V[np.where(g, ii, 0)] - mu[ki][:, None, :]; a_ = ach[ki]
            quer = np.linalg.norm(Q - (Q * a_[:, None, :]).sum(2)[..., None] * a_[:, None, :], axis=2)
            auf[ki] = np.where(g[:, -1], 0.0, ((quer <= auf_tol) & g).sum(1) / np.maximum(g.sum(1), 1))
    return n_r, lin, auf, n_max, duenn, nrm, tree


def _fahnen(V, n_r, duenn, nrm, tree, frei, voxel, lot_grad, info, workers=2):
    """Fahnen = schmale, lange, freie Blaetter (Draht in der dichten Wolke als Band verschmiert). Blatt-Voxel (duenn) mit aehnlicher Normale
    verbunden -> Segmente; Fahne, wenn lang (>= FAHNE_MIN_LAENGE), schmal (<= FAHNE_MAX_BREITE), schlank und FREI: Nachbarvoxel neben dem Blatt
    und nicht getragen: liegen die Nachbarn ausserhalb der Ebene (<= 0,7 m) auf EINEM grossen Blatt (Wand/Dach, >= 2 m breit), bleibt der Streifen
    (Vordach, Gesims, Sturz). Lotrechte (Wandstreifen zwischen Gesimsen) und waagrechte Blaetter bleiben immer. Bis zu 3 Durchgaenge: eine Fahne,
    die nur von einer schon entfernten Fahne "getragen" war, faellt im naechsten Durchgang.
    Rueckgabe Voxelmaske."""
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    M = len(V); raus = np.zeros(M, bool); info["fahnen"] = []; info["fahnen_geschuetzt"] = {"lotrecht": 0, "wand_oder_waagrecht": 0, "angebunden": 0}
    kb = np.flatnonzero(frei & (n_r >= 8) & (duenn <= MAX_DUENN))
    if len(kb) < 2: return raus
    pr = cKDTree(V[kb]).query_pairs(1.75 * voxel + 1e-9, output_type="ndarray")
    if len(pr): pr = pr[np.abs((nrm[kb[pr[:, 0]]] * nrm[kb[pr[:, 1]]]).sum(1)) >= NORMAL_COS]
    nc, lab = connected_components(coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(len(kb), len(kb))), directed=False)
    gr = np.bincount(lab); seg = np.flatnonzero(gr >= 40); o = np.argsort(lab); st = np.r_[0, np.cumsum(gr)]
    streifen = []
    for c in seg:
        j = kb[o[st[c]:st[c + 1]]]; Q = V[j]; m_ = Q.mean(0); _, _, vt = np.linalg.svd(Q - m_, full_matrices=False)
        t1 = (Q - m_) @ vt[0]; t2 = (Q - m_) @ vt[1]
        L = float(np.percentile(t1, 98) - np.percentile(t1, 2)); W = float(np.percentile(t2, 95) - np.percentile(t2, 5))
        if L < FAHNE_MIN_LAENGE or W > FAHNE_MAX_BREITE or L < FAHNE_SCHLANK * W: continue
        neig = float(np.degrees(np.arccos(min(1.0, abs(vt[0][2]))))); nz = abs(float(vt[2][2]))
        if neig < lot_grad: info["fahnen_geschuetzt"]["lotrecht"] += 1; continue
        if not FAHNE_NZ[0] <= nz <= FAHNE_NZ[1]: info["fahnen_geschuetzt"]["wand_oder_waagrecht"] += 1; continue
        streifen.append((j, Q, m_, vt, L, W, neig))
    weg = ~frei                                                                             # schon entfernt (Draehte) zaehlt nicht als Nachbar
    for durchgang in range(3):                                                              # Fahnen-Gewirr: eine Fahne ist oft nur von einer anderen Fahne "getragen"
        neu_ = []; geschuetzt = []
        for (j, Q, m_, vt, L, W, neig) in streifen:
            nb = tree.query_ball_point(Q, FAHNE_ANBINDUNG_M, workers=workers); u = np.unique(np.concatenate([np.asarray(x, np.int64) for x in nb]))
            ims = weg.copy(); ims[j] = True; u = u[~ims[u]]
            aus_ebene = np.abs((V[u] - m_) @ vt[2]) > 0.15
            fremd = int(aus_ebene.sum())                                                    # Nachbarn ausserhalb der Blattebene (Wand, Dach, Koerper, andere Fahnen)
            # ANBINDUNG: liegen die Nachbarn ausserhalb der Ebene selbst auf EINEM Blatt (f_duenn klein), das gross ist (Breite >= FAHNE_TRAEGER_M im
            # 2-m-Umkreis) -> Wand/Dach traegt den Streifen (Vordach, Gesims) -> bleibt. Ein Gewirr anderer Fahnen ist kein grosses Blatt.
            Fq = V[u[aus_ebene]]; f_duenn = 1.0; f_breite = 0.0
            if len(Fq) >= 10:
                fm = Fq.mean(0); fl, fe = np.linalg.eigh(np.cov((Fq - fm).T)); f_duenn = float(fl[0] / max(fl[1], 1e-12))
                if f_duenn <= FAHNE_TRAEGER_DUENN:
                    ww = tree.query_ball_point(Q[::max(1, len(Q) // 200)], 2.0, workers=workers); w_ = np.unique(np.concatenate([np.asarray(x, np.int64) for x in ww]))
                    w_ = w_[~ims[w_]]; w_ = w_[np.abs((V[w_] - fm) @ fe[:, 0]) <= 0.15]
                    if len(w_) >= 10: f_breite = float(np.sqrt(12 * np.linalg.eigvalsh(np.cov((V[w_] - V[w_].mean(0)).T))[1]))
            d_ = dict(voxel=int(len(j)), laenge_m=round(L, 2), breite_m=round(W, 2), fremd_anteil=round(fremd / len(j), 2), traeger_duenn=round(f_duenn, 3),
                      traeger_breite_m=round(f_breite, 2), mitte=m_.round(2).tolist(), neigung_zur_lotrechten_grad=round(neig, 1), normale_z=round(abs(float(vt[2][2])), 2), durchgang=durchgang)
            if f_duenn <= FAHNE_TRAEGER_DUENN and f_breite >= FAHNE_TRAEGER_M: geschuetzt.append(((j, Q, m_, vt, L, W, neig), d_)); continue
            saum = u[~aus_ebene]; saum = saum[np.min(np.linalg.norm(V[saum][:, None, :] - Q[None, ::max(1, len(Q) // 400)], axis=2), axis=1) <= 0.3] if len(saum) else saum
            neu_.append((j, saum)); info["fahnen"].append(d_)
        for j, saum in neu_: raus[j] = True; raus[saum] = True; weg[j] = True; weg[saum] = True   # Rauschsaum in der Ebene (<= 0,3 m) mit
        streifen = [g[0] for g in geschuetzt]
        if not neu_ or not streifen: break
    info["fahnen_geschuetzt"]["angebunden"] = len(streifen); info["angebunden"] = [g[1] for g in geschuetzt][:50]
    info["fahnen"].sort(key=lambda z: -z["voxel"])
    return raus


FREI_MARGE_M = 1.0; FREI_MIN_KAM = 3; FREI_MAX_GLEICHRICHTUNG = 0.99; FREI_MAX_FEHLER_PX = 2.0; FREI_MIN_SPUR = 3; FREI_MIN_SCHNITT = 0.3; FREI_DURCH_ZU_GESEHEN = 2.0; SICHT_MAX_ABWEICHUNG_M = 0.1; FREI_KERN = 0.5; FREI_MEHRHEIT_R = 0.3; FREI_MEHRHEIT = 0.3


def sicht_export(sparse, ausrichtung, aus):
    """SfM-Sichtbarkeit ins Modellsystem (braucht pycolmap = venv-colmap): Punkte P mit Spur, Kamerazentren C, Beobachtungen (obs_p, obs_c).
    X_modell = R^T (X_sfm - t) / s aus SFM-AUSRICHTUNG (transformation s, rvec, t). Nur Punkte mit Fehler <= 2 px und Spur >= 3."""
    import pycolmap
    from scipy.spatial.transform import Rotation
    T = json.load(open(ausrichtung))["transformation"]; s_ = float(T["s"]); R_ = Rotation.from_rotvec(T["rvec"]).as_matrix(); t_ = np.asarray(T["t"], float)
    rec = pycolmap.Reconstruction(sparse); ids = sorted(rec.images); ix = {i: k for k, i in enumerate(ids)}
    C = np.array([R_.T @ (np.asarray(rec.images[i].projection_center()) - t_) / s_ for i in ids])
    P, op, oc = [], [], []
    for pid, p in rec.points3D.items():
        if p.error > FREI_MAX_FEHLER_PX or p.track.length() < FREI_MIN_SPUR: continue
        k = len(P); P.append(R_.T @ (np.asarray(p.xyz) - t_) / s_)
        for el in p.track.elements: op.append(k); oc.append(ix[el.image_id])
    # Gegenprobe Rahmen: Kamerazentren gegen die Standorte der Ausrichtung (gleiches Modell? sonst Sichtbarkeit im falschen Rahmen)
    K = json.load(open(ausrichtung)).get("kameras", {}); ab = []
    for k, i in enumerate(ids):
        n = rec.images[i].name.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        if n in K: ab.append(float(np.linalg.norm(C[k] - np.asarray(K[n]["standort"], float))))
    abw = float(np.median(ab)) if ab else float("nan")
    np.savez_compressed(aus, P=np.asarray(P, np.float32), C=C.astype(np.float32), obs_p=np.asarray(op, np.int32), obs_c=np.asarray(oc, np.int32),
                        namen=np.array([rec.images[i].name for i in ids]), kamera_abweichung_m=np.float32(abw), kameras_verglichen=np.int32(len(ab)))
    return len(P), len(op), len(C), abw, len(ab)


def _frei_cpu(V, voxel, sicht, A, d, ta, tb, ok, st, k0, sp, ks, o, nrm, flach, min_schnitt, block):
    """Abtastung der SfM-Strahlen auf der CPU (Weg bis 05.12.2026) -> (tv (n,) Voxelnummer, td (n,3) Richtung) je (Voxel, Kamera) einmal, nach (Voxel, Kamera) sortiert; None, wenn kein Treffer."""
    oc = sicht["obs_c"]; treffer_v, treffer_c, treffer_d = [], [], []
    for s in range(0, len(ok), block):
        i = ok[s:s + block]; n = np.ceil((tb[i] - ta[i]) / st).astype(np.int64) + 1; r = np.repeat(np.arange(len(i)), n)
        tt = ta[i][r] + (np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)) * st
        Q = A[i][r] + tt[:, None] * d[i][r]; kq = np.floor(Q / voxel).astype(np.int64) - k0
        kk = (kq[:, 0] * sp[1] + kq[:, 1]) * sp[2] + kq[:, 2]; j = np.clip(np.searchsorted(ks, kk), 0, len(ks) - 1); hit = ks[j] == kk
        if hit.any() and nrm is not None:
            vv_ = o[j]; schief = flach[vv_] & (np.abs((d[i][r] * nrm[vv_]).sum(1)) < min_schnitt); hit &= ~schief
        if hit.any():
            vv = o[j[hit]]; ii = i[r[hit]]
            kern = np.linalg.norm(np.cross(V[vv] - A[ii], d[ii]), axis=1) <= FREI_KERN * voxel    # nur Strahlen durch den Voxelkern (Kanten/Ecken streifen)
            vv, ii = vv[kern], ii[kern]; u = np.unique(np.c_[vv, oc[ii]], axis=0, return_index=True)[1]
            treffer_v.append(vv[u]); treffer_c.append(oc[ii][u]); treffer_d.append(d[ii][u])
    if not treffer_v: return None, None
    tv = np.concatenate(treffer_v); tc = np.concatenate(treffer_c); td = np.concatenate(treffer_d)
    u = np.unique(np.c_[tv, tc], axis=0, return_index=True)[1]; return tv[u], td[u]                # je Voxel jede Kamera einmal


def _frei_gpu(T, V, voxel, sicht, A, d, ta, tb, ok, st, lo, hi, k0, sp, ks, o, nrm, flach, min_schnitt, marge, S_BLOCK=None):
    """Freiraum-Abtastung (Strahlstuecke je Voxelhuelle, Schritt v/2, Treffer je (Voxel, Kamera) einmal) auf der GPU in float64 - Laufzeit 05.12.2026 (LZ1: freiraum_stimmen
    30 % der 214 s, numpy-Strahlen). Gleiche Formeln wie _frei_cpu; Rueckgabe wie dort (tv sortiert nach (Voxel, Kamera), td = Richtung des ERSTEN Strahls je Paar in der
    Reihenfolge Strahl, Abtastpunkt - die Reihenfolge der Bloecke aendert daran nichts). OOM: Block-Halbierung ab S_BLOCK, unter 50 000 -> RuntimeError (Aufrufer: CPU, laut)."""
    dev = "cuda"; TEST = int(os.environ.get("RCPARK_TEST_OOM_AB", "0") or 0); S_BLOCK = S_BLOCK or GPU_FREI_BLOCK
    oc = sicht["obs_c"]; ncam = int(oc.max()) + 1 if len(oc) else 1
    F64 = T.float64; ks_g = T.as_tensor(ks, device=dev); o_g = T.as_tensor(o, device=dev); Vg = T.as_tensor(np.ascontiguousarray(V, dtype=np.float64), device=dev)
    nrm_g = T.as_tensor(np.ascontiguousarray(nrm, dtype=np.float64), device=dev) if nrm is not None else None; flach_g = T.as_tensor(np.asarray(flach), device=dev) if nrm is not None else None
    ok_g = T.as_tensor(np.ascontiguousarray(ok), device=dev).long(); oc_g = T.as_tensor(np.ascontiguousarray(oc), device=dev).long()
    Cg = T.as_tensor(np.ascontiguousarray(sicht["C"], dtype=np.float64), device=dev); Pg = T.as_tensor(np.ascontiguousarray(sicht["P"], dtype=np.float64), device=dev); op_g = T.as_tensor(np.ascontiguousarray(sicht["obs_p"]), device=dev).long()
    ta_g = T.as_tensor(np.ascontiguousarray(ta), device=dev); tb_g = T.as_tensor(np.ascontiguousarray(tb), device=dev); k0_g = T.as_tensor(np.asarray(k0, np.int64), device=dev)
    sp1, sp2 = int(sp[1]), int(sp[2]); kern_max = FREI_KERN * voxel
    def strahl_d(idx):                                                                  # Einheitsrichtung + Ursprung der Beobachtungen idx (Formel wie auf der CPU: d = B - A, durch max(L, 1e-9))
        a_ = Cg[oc_g[idx]]; dd = Pg[op_g[idx]] - a_; L = T.sqrt(dd[:, 0] * dd[:, 0] + dd[:, 1] * dd[:, 1] + dd[:, 2] * dd[:, 2]); return a_, dd / T.clamp(L, min=1e-9)[:, None]
    keys_all = T.zeros(0, dtype=T.int64, device=dev); ii_all = T.zeros(0, dtype=T.int64, device=dev); pend_k, pend_i, n_pend = [], [], 0
    def mischen():                                                                      # (Schluessel, Beobachtung) vereinigen: je Schluessel der FRUEHESTE Eintrag (alte vor neuen)
        nonlocal keys_all, ii_all, pend_k, pend_i, n_pend
        if not pend_k: return
        k = T.cat([keys_all] + pend_k); ii = T.cat([ii_all] + pend_i); pend_k, pend_i, n_pend = [], [], 0
        u, inv = T.unique(k, return_inverse=True); erst = T.full((len(u),), len(k), dtype=T.int64, device=dev).scatter_reduce_(0, inv, T.arange(len(k), device=dev), "amin")
        keys_all, ii_all = u, ii[erst]; del k, ii, inv, erst
    n_ok = len(ok); s0 = 0; block = S_BLOCK
    nstr = T.ceil((tb_g[ok_g] - ta_g[ok_g]) / st).long() + 1; cs = T.cumsum(nstr, 0)
    while s0 < n_ok:
        base = int(cs[s0 - 1]) if s0 else 0; s1 = int(T.searchsorted(cs, base + block, right=True)); s1 = min(max(s1, s0 + 1), n_ok)
        try:
            if TEST and block > TEST: raise T.OutOfMemoryError(f"CUDA out of memory (Test RCPARK_TEST_OOM_AB={TEST}, Block {block})")
            i = ok_g[s0:s1]; n = nstr[s0:s1]; tot = int(n.sum()); r = T.repeat_interleave(T.arange(len(i), device=dev), n)
            a_i, d_i = strahl_d(i); tt = ta_g[i][r] + (T.arange(tot, device=dev) - (T.cumsum(n, 0) - n)[r]).to(F64) * st
            Q = a_i[r] + tt[:, None] * d_i[r]; kq = T.floor(Q / voxel).long() - k0_g; kk = (kq[:, 0] * sp1 + kq[:, 1]) * sp2 + kq[:, 2]; del Q, kq, tt
            j = T.clamp(T.searchsorted(ks_g, kk), 0, len(ks_g) - 1); hit = ks_g[j] == kk; del kk
            if bool(hit.any()):
                h = T.nonzero(hit)[:, 0]; jj = j[h]; rr = r[h]; vv_ = o_g[jj]
                if nrm_g is not None:
                    schief = flach_g[vv_] & (T.abs((d_i[rr] * nrm_g[vv_]).sum(1)) < min_schnitt); keep = ~schief; vv_ = vv_[keep]; rr = rr[keep]
                if len(vv_):
                    w = Vg[vv_] - a_i[rr]; e = d_i[rr]; cx = T.stack([w[:, 1] * e[:, 2] - w[:, 2] * e[:, 1], w[:, 2] * e[:, 0] - w[:, 0] * e[:, 2], w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]], 1)
                    kern = T.sqrt((cx * cx).sum(1)) <= kern_max; vv_ = vv_[kern]; rr = rr[kern]
                    if len(vv_):
                        k2 = vv_ * ncam + oc_g[i[rr]]; u, inv = T.unique(k2, return_inverse=True); erst = T.full((len(u),), len(k2), dtype=T.int64, device=dev).scatter_reduce_(0, inv, T.arange(len(k2), device=dev), "amin")
                        pend_k.append(u); pend_i.append(i[rr[erst]]); n_pend += len(u)
            del r, j, hit, a_i, d_i
            if n_pend > 12_000_000: mischen()
            s0 = s1
        except (RuntimeError, T.OutOfMemoryError) as ex:
            if "out of memory" not in str(ex).lower() or block <= 50000: raise
            block //= 2; T.cuda.empty_cache(); print(f"WARNUNG wolke_draehte: GPU-Speicher knapp - Freiraum-Block halbiert auf {block} Abtastpunkte (weiter auf der GPU)", flush=True)
    mischen()
    if not len(keys_all): return None, None
    keys = keys_all.cpu().numpy(); ii = ii_all.cpu().numpy(); tv = keys // ncam
    a_ = sicht["C"].astype(np.float64)[oc[ii]]; dd = sicht["P"].astype(np.float64)[sicht["obs_p"][ii]] - a_; L = np.linalg.norm(dd, axis=1); td = dd / np.maximum(L, 1e-9)[:, None]
    return tv, td


def freiraum_stimmen(V, voxel, sicht, marge=FREI_MARGE_M, nrm=None, flach=None, min_schnitt=FREI_MIN_SCHNITT, block=4000):
    """Freiraum-Test (Sichtbarkeit): jede SfM-Beobachtung = Kamera c SIEHT Punkt q im Foto. Alles auf dem Strahl c -> q bis `marge` vor q ist leer.
    Je Voxel (Mitten V, Kante voxel): Zahl verschiedener Kameras, deren Strahl ihn durchquert, und Gleichrichtung |Summe Einheitsrichtungen| / n
    (1 = alle aus einer Richtung). Nur Strahlstuecke innerhalb der Voxel-Huelle werden abgetastet (Schritt v/2).
    STREIFSCHUSS: an flachen Voxeln (flach, Normale nrm) zaehlt ein Strahl nur, wenn er das Blatt steil genug schneidet (|d.n| >= min_schnitt) -
    ein Strahl, der eine Wand/Turmrundung streift, beweist wegen des Rauschens nichts.
    Dazu gesehen = Zahl verschiedener Kameras, die SfM-Punkte im Voxel (<= 1,5 v) beobachten (Beleg fuer eine sichtbare Oberflaeche dort)."""
    P = sicht["P"].astype(np.float64); C = sicht["C"].astype(np.float64); op = sicht["obs_p"]; oc = sicht["obs_c"]
    lo = V.min(0) - voxel; hi = V.max(0) + voxel; k0 = np.floor(lo / voxel).astype(np.int64); sp = np.ceil((hi - lo) / voxel).astype(np.int64) + 2
    kv = np.floor(V / voxel).astype(np.int64) - k0; key = (kv[:, 0] * sp[1] + kv[:, 1]) * sp[2] + kv[:, 2]; o = np.argsort(key); ks = key[o]
    A = C[oc]; B = P[op]; d = B - A; L = np.linalg.norm(d, axis=1); d /= np.maximum(L, 1e-9)[:, None]; Lm = L - marge
    with np.errstate(divide="ignore", invalid="ignore"):                                 # Huellen-Schnitt (Slab)
        t1 = (lo - A) / d; t2 = (hi - A) / d
    ta = np.nanmax(np.where(np.isfinite(t1), np.minimum(t1, t2), -np.inf), axis=1); tb = np.nanmin(np.where(np.isfinite(t1), np.maximum(t1, t2), np.inf), axis=1)
    ta = np.maximum(ta, 0); tb = np.minimum(tb, Lm); ok = np.flatnonzero(tb > ta)
    M = len(V); n_kam = np.zeros(M, np.int32); gleich = np.ones(M, np.float32); tv = td = None; st = voxel / 2
    T = _gpu() if (GPU_FREI and len(ok) >= GPU_MIN_STRAHLEN) else None
    if T is not None:
        try: tv, td = _frei_gpu(T, V, voxel, sicht, A, d, ta, tb, ok, st, lo, hi, k0, sp, ks, o, nrm, flach, min_schnitt, marge)
        except Exception as ex:
            if not (isinstance(ex, RuntimeError) or type(ex).__name__ == "OutOfMemoryError"): raise
            print(f"WARNUNG wolke_draehte: Freiraum auf der GPU gescheitert ({type(ex).__name__}: {str(ex)[:120]}) - Freiraum auf der CPU (gleiches Ergebnis, langsamer)", flush=True); tv = td = None
            try: T.cuda.empty_cache()
            except Exception: pass
    if tv is None: tv, td = _frei_cpu(V, voxel, sicht, A, d, ta, tb, ok, st, k0, sp, ks, o, nrm, flach, min_schnitt, block)
    if tv is not None and len(tv):
        n_kam = np.bincount(tv, minlength=M).astype(np.int32)
        sd = np.c_[[np.bincount(tv, td[:, a_], minlength=M) for a_ in range(3)]].T
        gleich = (np.linalg.norm(sd, axis=1) / np.maximum(n_kam, 1)).astype(np.float32)
    gesehen = np.zeros(M, np.int32); pr_ = np.flatnonzero(n_kam > 0)
    if len(pr_):
        from scipy.spatial import cKDTree
        from scipy.sparse import csr_matrix
        nb = cKDTree(P).query_ball_point(V[pr_], 1.5 * voxel); ln = np.array([len(x) for x in nb])
        if ln.sum():
            vi = np.repeat(pr_, ln); pi = np.concatenate([np.asarray(x, np.int64) for x in nb if len(x)])
            Op = csr_matrix((np.ones(len(op)), (op, oc)), shape=(len(P), len(C)))             # Punkt -> Kameras
            Vp = csr_matrix((np.ones(len(vi)), (vi, pi)), shape=(M, len(P)))
            gesehen = np.asarray(((Vp @ Op) > 0).sum(1)).ravel().astype(np.int32)
    return n_kam, gleich, gesehen


def draht_maske(X, voxel=VOXEL, r=R_LOKAL, R=R_WEIT, min_lin=MIN_LIN, min_auf=MIN_AUF, min_laenge=MIN_LAENGE, lot_grad=LOT_GRAD, fahnen=True, sicht=None, workers=2):
    """X (N,3) Meter -> (entfernen (N,) bool, info dict mit Zuegen). Rein, kein Schreiben. sicht = dict aus sicht_export (P, C, obs_p, obs_c)
    schaltet die Freiraum-Stufe zu."""
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    X = np.asarray(X); t0 = time.time()
    k = np.floor(X / voxel).astype(np.int64); k0 = k.min(0); k -= k0
    sp = k.max(0) + 1; key = (k[:, 0] * sp[1] + k[:, 1]) * sp[2] + k[:, 2]; del k
    uk, inv = np.unique(key, return_inverse=True); del key
    V = np.c_[uk // (sp[1] * sp[2]), (uk // sp[2]) % sp[1], uk % sp[2]].astype(np.float64)
    V = (V + k0 + 0.5) * voxel; M = len(V)
    n_r, lin, auf, n_max, duenn, nrm, tree = merkmale(V, voxel, r, R, min_lin, workers=workers)
    kand = np.flatnonzero((lin >= min_lin) & (auf >= min_auf))
    info = dict(voxel_m=voxel, r_lokal_m=r, r_weit_m=R, min_linearitaet=min_lin, max_nachbarn=n_max, min_anteil_auf_linie=min_auf, min_laenge_m=min_laenge, lot_grad=lot_grad,
                punkte=int(len(X)), voxel=int(M), kandidaten_voxel=int(len(kand)), zuege=[], lotrecht_geschuetzt=0)
    vrm = np.zeros(M, bool)
    if len(kand):
        Pk = V[kand]; pr = cKDTree(Pk).query_pairs(2.5 * voxel + 1e-9, output_type="ndarray")
        A = coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(len(kand), len(kand))) if len(pr) else coo_matrix((len(kand), len(kand)))
        nc, lab = connected_components(A, directed=False)
        for c in range(nc):
            j = np.flatnonzero(lab == c)
            if len(j) < 8: continue
            Q = Pk[j]; m_ = Q.mean(0); _, _, vt = np.linalg.svd(Q - m_, full_matrices=False); e1 = vt[0]
            t = (Q - m_) @ e1; L = float(t.max() - t.min())
            if L < min_laenge: continue
            neig = float(np.degrees(np.arccos(min(1.0, abs(e1[2])))))                 # Winkel zur Lotrechten
            if neig < lot_grad: info["lotrecht_geschuetzt"] += 1; continue
            vrm[kand[j]] = True
            info["zuege"].append(dict(voxel=int(len(j)), laenge_m=round(L, 2), neigung_zur_lotrechten_grad=round(neig, 1), von=(m_ + t.min() * e1).round(2).tolist(), bis=(m_ + t.max() * e1).round(2).tolist()))
        # Saum: duenne Nachbarvoxel ohne Flaeche an den Zuegen (Drahtenden, Rauschsaum)
        if vrm.any():
            nb = tree.query_ball_point(V[vrm], 2.5 * voxel + 1e-9, workers=workers)
            s_ = np.unique(np.concatenate([np.asarray(x, np.int64) for x in nb])) if len(nb) else np.zeros(0, np.int64)
            s_ = s_[~vrm[s_] & (lin[s_] >= 0.5 * min_lin) & (auf[s_] >= 0.5 * min_auf)]
            info["saum_voxel"] = int(len(s_)); vrm[s_] = True
    if fahnen:
        f_ = _fahnen(V, n_r, duenn, nrm, tree, ~vrm, voxel, lot_grad, info, workers); info["fahnen_voxel"] = int((f_ & ~vrm).sum()); vrm |= f_
    if sicht is not None:                                                                # FREIRAUM: Kameras sehen durch den Voxel hindurch auf Punkte dahinter
        n_kam, gleich, gesehen = freiraum_stimmen(V, voxel, sicht, marge=FREI_MARGE_M, nrm=nrm, flach=duenn <= MAX_DUENN, min_schnitt=FREI_MIN_SCHNITT)
        fr = (n_kam >= FREI_MIN_KAM) & (gleich <= FREI_MAX_GLEICHRICHTUNG) & (n_kam >= FREI_DURCH_ZU_GESEHEN * gesehen) & ~vrm
        ki = np.flatnonzero(fr)                                                          # MEHRHEIT: Rand einer echten Flaeche (Strahl streift unter der Erkerkante
        if len(ki):                                                                      # durch) hat unbestimmte Nachbarn -> bleibt; eine Fahne ist ganz durchleuchtet
            nb = tree.query_ball_point(V[ki], FREI_MEHRHEIT_R, workers=workers); ln = np.array([len(x) for x in nb])
            frq = np.add.reduceat(fr[np.concatenate([np.asarray(x, np.int64) for x in nb])].astype(np.float64), np.r_[0, np.cumsum(ln)[:-1]]) / np.maximum(ln, 1)
            fr[ki[frq < FREI_MEHRHEIT]] = False
        info.update(freiraum_voxel=int(fr.sum()), freiraum=dict(marge_m=FREI_MARGE_M, min_kameras=FREI_MIN_KAM, max_gleichrichtung=FREI_MAX_GLEICHRICHTUNG, min_schnitt=FREI_MIN_SCHNITT, durch_zu_gesehen=FREI_DURCH_ZU_GESEHEN,
                    beobachtungen=int(len(sicht["obs_p"])), voxel_mit_strahl=int((n_kam > 0).sum())))
        vrm |= fr
    entf = vrm[inv]
    info.update(entfernt_voxel=int(vrm.sum()), entfernt_punkte=int(entf.sum()), anteil_entfernt=round(float(entf.mean()) if len(entf) else 0.0, 5), sekunden=round(time.time() - t0, 1))
    info["zuege"].sort(key=lambda z: -z["voxel"])
    return entf, info


def kontrollbild(X, C, entf, pfad, n_max=300000, titel=""):
    """Vorher (entfernte Punkte rot) / Nachher, Blick x-z, y-z, x-y."""
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    rng = np.random.default_rng(0); i = rng.choice(len(X), min(n_max, len(X)), replace=False)
    ie = np.flatnonzero(entf); ie = ie if len(ie) <= 60000 else rng.choice(ie, 60000, replace=False)
    i = i[~entf[i]]; col = (np.asarray(C[i], float) / 255.0) if C is not None else "0.4"
    f, ax = plt.subplots(2, 3, figsize=(24, 15))
    for c_, (a0, a1, nm) in enumerate([(0, 2, "x-z"), (1, 2, "y-z"), (0, 1, "x-y")]):
        for r_ in range(2):
            A = ax[r_, c_]; A.scatter(X[i, a0], X[i, a1], s=0.3, c=col, linewidths=0)
            if r_ == 0 and len(ie): A.scatter(X[ie, a0], X[ie, a1], s=1.2, c="red", linewidths=0)
            A.set_aspect("equal"); A.grid(alpha=0.3); A.set_title(f"{'VORHER (rot = entfernt)' if r_ == 0 else 'NACHHER'} {nm}")
    f.suptitle(titel); f.tight_layout(); f.savefig(pfad, dpi=70); plt.close(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("wolke"); ap.add_argument("--farben", default=""); ap.add_argument("--aus", default="", help="Ordner fuer die gefilterte Kopie (gleiche Dateinamen; Pflicht ausser bei --sicht_export)")
    ap.add_argument("--bericht", default=""); ap.add_argument("--bild", default=""); ap.add_argument("--voxel", type=float, default=VOXEL)
    ap.add_argument("--r", type=float, default=R_LOKAL); ap.add_argument("--R", type=float, default=R_WEIT); ap.add_argument("--min_laenge", type=float, default=MIN_LAENGE)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--sicht", default="", help="npz aus --sicht_export: Freiraum-Stufe (SfM-Beobachtungen durchleuchten Fahnen/Gewirr vor der Wand)")
    ap.add_argument("--sicht_export", nargs=2, metavar=("SPARSE", "AUSRICHTUNG"), help="nur exportieren (venv-colmap): SfM-Sichtbarkeit -> npz an Stelle der Wolke")
    a = ap.parse_args()
    if a.sicht_export:
        n_ = sicht_export(a.sicht_export[0], a.sicht_export[1], a.wolke); print(f"sicht_export: {n_[0]} Punkte, {n_[1]} Beobachtungen, {n_[2]} Kameras, Rahmen-Gegenprobe {n_[4]} Kameras Median {n_[3]:.3f} m -> {a.wolke}")
        sys.exit(0 if n_[3] <= SICHT_MAX_ABWEICHUNG_M else 5)
    if not a.aus: sys.exit("FEHLER: --aus fehlt")
    X = np.load(a.wolke, mmap_mode="r"); C = np.load(a.farben, mmap_mode="r") if a.farben and os.path.exists(a.farben) else None
    if C is not None and len(C) != len(X): sys.exit(f"FEHLER: Farben {len(C)} != Punkte {len(X)}")
    sicht = dict(np.load(a.sicht)) if a.sicht and os.path.exists(a.sicht) else None; sicht_grund = "keine --sicht" if sicht is None else ""
    if sicht is not None and not float(sicht.get("kamera_abweichung_m", 0)) <= SICHT_MAX_ABWEICHUNG_M:
        sicht_grund = f"Sichtbarkeit verworfen: Kamerazentren weichen {float(sicht['kamera_abweichung_m']):.3f} m von der Ausrichtung ab (anderes SfM-Modell)"; sicht = None
    entf, info = draht_maske(np.asarray(X), voxel=a.voxel, r=a.r, R=a.R, min_laenge=a.min_laenge, workers=a.workers,
                             sicht=sicht)
    os.makedirs(a.aus, exist_ok=True); bleib = ~entf
    np.save(os.path.join(a.aus, os.path.basename(a.wolke)), np.asarray(X)[bleib])
    if C is not None: np.save(os.path.join(a.aus, os.path.basename(a.farben)), np.asarray(C)[bleib])
    if sicht_grund: info["freiraum_aus"] = sicht_grund
    info.update(wolke=os.path.abspath(a.wolke), kopie=os.path.join(os.path.abspath(a.aus), os.path.basename(a.wolke)), hinweis="Original unveraendert; Kopie nur fuer die Anzeige")
    if a.bild:
        kontrollbild(np.asarray(X), C, entf, a.bild, titel=f"wolke_draehte: {info['entfernt_punkte']} von {info['punkte']} Punkten entfernt, {len(info['zuege'])} Zuege")
        info["bild"] = os.path.abspath(a.bild)
    bp = a.bericht or os.path.join(a.aus, "wolke_draehte.json")
    json.dump(info, open(bp, "w"), indent=1, ensure_ascii=False)
    print(f"wolke_draehte: {info['entfernt_punkte']} von {info['punkte']} Punkten entfernt ({100 * info['anteil_entfernt']:.2f} %), {len(info['zuege'])} Drahtzuege, "
          f"{info['lotrecht_geschuetzt']} lotrecht geschuetzt, {info['sekunden']} s -> {bp}")


if __name__ == "__main__":
    main()
