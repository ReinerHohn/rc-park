#!/usr/bin/env python3
"""durchfahrt_innen_fotos.py - INNENFORM einer Tordurchfahrt aus FOTOS, die hineinsehen (30.11.2026, Blindpruefung Befund 15: Durchfahrt als Tonnengewoelbe
gebaut, Fotos 113451/113459 zeigen hinter dem Spitzbogen eine FLACHE Decke mit Holzbalken; der Oeffnungsbaustein zog die Bogenform ungemessen durch die ganze
Wanddicke - stille ANNAHME. V3 hat denselben Fehler).

OBERSTE REGEL: Gestalt nur aus Fotokanten. Die Wolken-Innenform (durchfahrt_pruefen.innen_querschnitt) ist nur Gegenprobe; hier misst ein waagrechter
Ebenen-Sweep ueber die Fotos, die von einer Stirn in den Torweg schauen:
  1. KAMERAS HINEIN: Kamera vor der Stirn oder im Torweg (u innerhalb der lichten Breite + RAND), Blick in die Wand (Blick . n < -BLICK_MIN).
  2. KAMERA-PRUEFUNG (Prueferhinweis "Kameras im Tor passen schlechter"): je Kamera Median-NCC gegen die Referenzflecken an z* (sichere Pixel) - eine
     verschobene Kamera stimmt nirgends ueberein; NCC < KAMERA_NCC_MIN -> raus, Sweep ohne sie wiederholt (Beleg je Kamera). Nur zur Info: Abstand der projizierten
     Stirnbogenlinie zur naechsten Fotokante (px; aus dem Torweg ist die Linie meist nicht im Bild).
  3. DECKEN-SWEEP aus REFERENZ-Fotos (bis MAX_REF, gierig verschiedene Standorte): je Referenzpixel (Raster SCHRITT_PX, Fleck 5x5 / 2 px, Streuung >= TEX_MIN nach
     CLAHE) und waagrechter Ebene z (Kaempfer .. Scheitel + UEBER_M, Schritt DZ_M): Nachbarstrahlen auf die Ebene -> in die anderen Fotos (verdeckt durch die
     Stirnwand = Strahl schneidet die Fassadenebene ueber der Bogenlinie -> nicht gesehen), Kosten = 1 - NCC, Mittel ueber >= MIN_FOTOS - 1 andere Fotos.
     z* = Minimum (sicher: < SICHER x Median, nicht am Suchrand); Punkt auf z* -> Zelle ZELLE_M (u quer x w Tiefe ab o), Zelle = Median ihrer Treffer (>= 2).
     (Erste Fassung mit Fleck in Weltgroesse je Zelle lief an die Suchobergrenze: ein kleiner werdender Fleck stimmt in allen Fotos 'zufaellig' ueberein.)
  4. FORM: Zelle 'bogenhaft' (|z* - Bogenlinie(a)| <= TOL_M) oder 'ueber dem Bogen' (z* > Bogenlinie(a) + TOL_M). Je Tiefenzeile Mehrheit der sicheren Zellen.
     Flache Decke belegt, wenn die Zeilen 'ueber dem Bogen' ab einer Tiefe ueberwiegen: decke = Median z* dieser Zellen, stirn_vorn = erste solche Zeile.
     Durchgehend 'bogenhaft' = Gewoelbe gemessen (Prisma ist dann richtig, mit gestalt_quelle). Weniger als MIN_FOTOS gute Kameras oder zu wenig sichere Zellen
     -> KEINE Messung: x['innen_foto'] = {ok False, grund, fotoauftrag} - der Generator baut dann die ANNAHME und meldet sie ROT (gestalt_quelle.veto).
  5. INNENWAENDE (G5, 09.12.2026, Finder-Flecken Innen 'fehlt_kante' #6/#35/#36/#38/#47 Lauf kurz_20261209_213122): SENKRECHTER Ebenen-Sweep je Innenwand
     (laibung_sweep, Ebene parallel zur Torachse, delta hinter der Stirnkante -WAND_VOR..+WAND_RUECK_MAX) -> laibung_urteil 'ruecksprung' (Wand ueberwiegend
     hinter der Stirnkante, Pfeilertiefe als obere Schranke nur mit gemessener Wand davor) | 'buendig' | kein Urteil. waende_eintragen: Wand als Weltlinie, beide
     Fassadenrahmen nutzen dieselbe physische Wand, je Wand die Messung mit den meisten Zellen, uneinig (> 2 x TOL_M) -> ANNAHME Stirnkante + Fotoauftrag.
-> x['innen'] = {decke, u_links, u_rechts, stirn_vorn, stirn_hinten, dicke, gestalt_quelle, waende} (u_links/u_rechts aus der Wand-Messung, sonst Stirnkante als
   ANNAHME; stirn_vorn/hinten = tiefste gemessene Stirn-/Pfeilertiefe dieses Endes, sonst Gegenseite als ANNAHME) und x['innen_foto'] (Beleg je Kamera/Zeile,
   'waende' je Seite), Bild <aus>/durchfahrt_innen_<fid>.png.

LAUFZEIT/GPU (WER180, 11.12.2026; Profil Doku/projekt/betrieb/laufzeit-gpu.md): der Kosten-Kern beider Sweeps (Ebene -> alle Fotos projizieren, remap, NCC,
Summe je Referenzpixel) laeuft BITGLEICH auf der GPU (_SweepGPU: Projektion als FMA-Kette wie OpenBLAS, x @ d (K = 2) als fma(x0, d0, x1 * d1), remap wie
kante_gpu.remap_lin, Zeilensummen ueber 25 in numpys paarweiser Reihenfolge, Summe ueber die Fotos der Reihe nach in float64). Weiche
RCPARK_DURCHFAHRT_GPU=gpu|cpu|auto (kante_gpu.geraet_flexibel; cpu = alter Weg). Fotos je Prozess einmal dekodiert (_GRAU, RCPARK_DURCHFAHRT_FOTO_MB),
OPENBLAS 1 Faden als Skript (Faeden-Spin kostete 338 CPU-s Systemzeit). Test tools/test_durchfahrt_innen_gpu.py.

Aufruf: tools/py tools/durchfahrt_innen_fotos.py <objektordner> <oeffnungen_auto.json> --fotos_dir <fotos> [--aus <bildordner>] [--nur f00]
rc: 0 = mindestens eine Durchfahrt gemessen, 3 = keine gemessen (ROT + Fotoauftrag im JSON), 1 = Absturz.
Verwandt: tools/durchfahrt_pruefen.py (Wolke: Torweg ja/nein + Wolken-Innenform als Gegenprobe), bauteile.oeffnungen_aus_json (baut x['innen']),
tools/neben_details.py (Kameras K-*.json), tools/gestalt_quelle.py.
"""
import sys, os, json, argparse
from collections import OrderedDict
if __name__ == "__main__":
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # WER180: (n,3)@(3,3) und (n,2)@(2,) - Faeden-Start teurer als die Rechnung; Ergebnis gleich (Messung alt/neu)
import numpy as np, cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import neben_details as ND
import gestalt_quelle as GQ
from durchfahrt_pruefen import _bogen_z

ZELLE_M = 0.10        # Zellraster quer/tief (wie durchfahrt_pruefen.ZELLE_M-Groessenordnung; Balkenabstand ~0,5-1 m)
DZ_M = 0.05           # Hoehenschritt des Sweeps
UEBER_M = 2.5         # Suche bis Scheitel + UEBER_M (flache Decke liegt ueber dem Scheitel)
RAND = 0.3            # Kamera-u ausserhalb der lichten Breite noch zulassen / Zellen-Abstand zur Laibung
BLICK_MIN = 0.4       # Blick . n < -BLICK_MIN = schaut in die Wand
KAMERA_NCC_MIN = 0.3  # Kamera passt, wenn ihr Fleck an z* im Median mit dem Mittelfleck der anderen korreliert (NCC); darunter = verschoben -> raus
BILD_B = 1600         # Arbeitsbreite der Fotos
TOL_M = 0.20          # Bogenlinie +- TOL_M = bogenhaft
SICHER = 0.75         # Kostenminimum < SICHER x Median der Kostenkurve
MIN_ZELLEN = 40       # sichere Zellen fuer ein Urteil
SCHRITT_PX = 16       # Raster der Referenzpixel (px bei BILD_B)
TEX_MIN = 4.0         # Grauwert-Streuung des Referenzflecks (sonst textur-los, keine Tiefe)
MAX_REF = 6           # Referenzkameras je Durchfahrt (gierig verschieden)
MIN_FOTOS = GQ.MIN_FOTOS
# Innenwaende (laibung_sweep, G5 09.12.2026): Herkunft B - Suchbereich nach aussen bis WAND_RUECK_MAX (Ruecksprung hinter einem Stirnpfeiler, Groessenordnung
# Mauerdicke), nach innen WAND_VOR (Pfeiler vor der Stirnkante); WAND_Z0 ueber dem Boden (Pflaster/Sockelband), Zellen groeber als an der Decke (Wand meist
# Putz mit wenig Textur), WAND_MIN_ZELLEN = halbe MIN_ZELLEN (eine Wand statt einer Decke je Seite).
WAND_VOR = 0.4
WAND_RUECK_MAX = 1.5
WAND_Z0 = 0.3
WAND_ZELLE = 0.2
WAND_MIN_ZELLEN = MIN_ZELLEN // 2
STIRN_MAX = 3.0       # P-D 16.12.: Suchtiefe der hinteren Stirn-Innenflaeche vor der Gegenfassade (stirn_sweep); Herkunft B: tiefster gemessener Stirnpfeiler ~3 m (09.12.)
# Gegenbogen (P-D 16.12.2026, gegenbogen_messen): Bogenkante der Gegenoeffnung von innen aus Fotokanten (Durchblick), Herkunft B je Wert:
GB_MAX_KAM = 12       # Fotos je Messung (gierig: Aufloesung, je Standort/Richtung eines - Serienbilder 153635/36/37 zaehlen einmal); Laufzeit linear
GB_MIN_PUNKTE = 40    # sichtbare Kurvenpunkte (5 cm) je Foto: ein Kaempferstueck (~2 m) - weniger = Bogen fast ganz vom Stirnpfeiler verdeckt
GB_KANTE_PX = 4       # Halbbreite der Kontrastprobe quer zur Kurve (px bei BILD_B): Stufe Stein | Durchblick, nicht Fugenlinie (Fuge ~1-2 px)
GB_DW = 0.15          # Tiefenschritt des Bogen-Sweeps (m); Feinsuche Nelder-Mead der Bogenmasse je Tiefe
GB_SPREIZUNG_MIN = 20.0  # Grad zwischen den Blickrichtungen der einigen Fotos (Triangulation; CLAUDE.md Kernmethode, Auftrag P-D 16.12.)
GB_SUCH_PX = 8        # Suchfenster der Kante quer zur Linie (px bei BILD_B, ~8 cm am Bogen in 15 m)
GB_WERT_MIN = 2.0     # Kante = Stufe >= 2 x Median-Stufe des Fotos (Stein vor Stein ~1)
GB_RUECK_PX = 3.0     # Rueckprojektion Kante-zu-Kante: Median-Abstand Kurve -> naechste Fotokante (Canny, px bei BILD_B) je einigem Foto
WAND_SPANNE_M = 1.0   # Ruecksprung ueber mindestens 1 m Torwegtiefe (5 Zellen); kuerzer = Nische/Fehlgriff, kein Wandverlauf
# Kamerawahl je Innenwand nach Sicht (M1 10.12.2026, kameras_sicht): Herkunft B wie erfindung_tor.FREI_MIN/MAX_KAM - Anteil der Wandproben im Bild und frei
# durch die Stirnoeffnung (Trichter-Messung Pfeilerenden mit 0,5); Laufzeit des Sweeps waechst linear mit der Kamerazahl -> die MAX_KAM_WAND groessten Ansichten.
SICHT_FREI_MIN = 0.5
MAX_KAM_WAND = 16
KAMERAWAHL_WAND = os.environ.get("RCPARK_DURCHFAHRT_WAHL", "sicht")   # 'hinein' = Stand vor M1 (Nullbeweis/Rueckfall)
# WER180 (Laufzeit, keine Gestalt): Weiche des GPU-Kerns und Fotospeicher je Prozess (Register tools/schwellen_register.json, Klasse C = Betrieb).
GPU_SCHALTER = "RCPARK_DURCHFAHRT_GPU"                                  # gpu | cpu | auto (Vorgabe: RCPARK_GPU_WEICHE, sonst auto)
FOTO_MB = float(os.environ.get("RCPARK_DURCHFAHRT_FOTO_MB", "1500"))    # Grenze des Graubild-Speichers (je Foto ~7,7 MB bei BILD_B 1600; Schwabentor 84 Fotos)
VORLADEN_FAEDEN = int(os.environ.get("RCPARK_DURCHFAHRT_FAEDEN", "4"))   # Faeden fuer das Vorladen der Fotos (1 = seriell wie vorher)


def _wpunkt(o, d, n, u, w, z):
    P = o[None, :] + u[:, None] * d[None, :] - w[:, None] * n[None, :]
    return np.column_stack([P, z])


def kameras_hinein(kams, o, d, n, x, dicke=12.0):
    hb = x["breite"] / 2; out = []
    for nm, (K, pf) in kams.items():
        R, t, f, cx, cy, C = ND.kamera_matrix(K)
        u = float((C[:2] - o) @ d); w = float((C[:2] - o) @ n); bl = R[2]
        if abs(u - x["u"]) <= hb + RAND and -dicke < w < 12.0 and float(bl[:2] @ n) < -BLICK_MIN: out.append(nm)       # vor der Stirn oder im Torweg
    return out


def wand_proben(o, d, n, x, w_wand, dicke, seite):
    """Proben einer Innenwand (seite -1 links / +1 rechts): Ebenen an der Stirnkante und WAND_RUECK_MAX / 2 dahinter (Ruecksprung), Tiefe w_wand..dicke,
    Hoehe unten + WAND_Z0 .. Kaempfer (wie laibung_sweep)."""
    hb = x["breite"] / 2; unten = float(x.get("unten", 0.0) or 0.0); P = []
    for dl in (0.0, WAND_RUECK_MAX / 2):
        for w in np.linspace(w_wand + WAND_ZELLE, dicke - WAND_ZELLE, 8):
            for z in np.linspace(unten + WAND_Z0 + WAND_ZELLE, float(x["kaempfer"]) - WAND_ZELLE, 4):
                P.append(_wpunkt(o, d, n, np.array([x["u"] + seite * (hb + dl)]), np.array([w]), np.array([z]))[0])
    return np.array(P)


def kameras_sicht(kams, o, d, n, x, w_wand, dicke, seite, max_kam=None):
    """KAMERAWAHL NACH SICHT AUF DIE INNENWAND (M1 10.12.2026, analog erfindung_tor.kameras_fuer_raum). kameras_hinein nimmt nur Kameras VOR der Oeffnung
    (u innerhalb der lichten Breite) - eine Innenwand sieht man aber am besten SCHRAEG von der Gegenseite durch die Oeffnung (Trichter kurz_20261210_113528:
    Pfeilerende Ost-Sued 166 frei sehende Kameras naeher als 25 m, davon 8 in kameras_hinein; West-Nord 42 -> 3). Hier: Kamera vor der Stirn (Strahl zur Probe
    durch die Stirnoeffnung, _offen) oder im Torweg; Kameras hinter dem anderen Ende misst die Gegenseite (eigener Fassadenrahmen). Zaehlt, wenn
    >= SICHT_FREI_MIN der Wandproben im Bild UND davon >= SICHT_FREI_MIN frei sind. Rang = Wurzel der Huellflaeche der freien Proben im
    Bild (px; ein streifender Blick an der Wand entlang hat eine schmale Huelle - Kontaktbogen 10.12.: Rang nach Kasten nahm 6 Fernblicke der Gegenseite), die max_kam groessten.
    -> (Namen, Zaehler dict(im_bild, frei, verdeckt, hinten))."""
    max_kam = MAX_KAM_WAND if max_kam is None else max_kam
    hb = x["breite"] / 2; P = wand_proben(o, d, n, x, w_wand, dicke, seite); kand = []; Z = dict(im_bild=0, frei=0, verdeckt=0, hinten=0)
    for nm, (K, pf) in kams.items():
        R, t, f, cx, cy, C = ND.kamera_matrix(K); W, H = ND.bildgroesse(K)
        wc = -float((C[:2] - o) @ n); uc = float((C[:2] - o) @ d) - x["u"]
        if wc > dicke or (wc >= w_wand and abs(uc) > hb): Z["hinten"] += 1; continue           # hinter dem Torweg / in der Mauer neben ihm
        X = P @ R.T + t; zc = X[:, 2]; u = f * X[:, 0] / np.maximum(zc, 1e-6) + cx; v = f * X[:, 1] / np.maximum(zc, 1e-6) + cy
        im = (zc > 0.5) & (u >= 0) & (u < W) & (v >= 0) & (v < H)
        if im.mean() < SICHT_FREI_MIN: continue
        Z["im_bild"] += 1
        fr = _offen(C, P[im], o, d, n, x, w_wand)
        if fr.mean() < SICHT_FREI_MIN: Z["verdeckt"] += 1; continue
        Z["frei"] += 1; q = np.stack([u[im][fr], v[im][fr]], 1).astype(np.float32)
        kand.append((float(cv2.contourArea(cv2.convexHull(q))) ** 0.5 if len(q) >= 3 else 0.0, nm))   # Huellflaeche: streifende Blicke (schmale Huelle) hinten
    kand.sort(key=lambda q: (-q[0], q[1]))
    return [nm for _, nm in kand[:max_kam]], Z


def _projektion(K, s, P):
    R, t, f, cx, cy, C = ND.kamera_matrix(K, s); X = P @ R.T + t; zc = X[:, 2]
    return f * X[:, 0] / np.maximum(zc, 1e-6) + cx, f * X[:, 1] / np.maximum(zc, 1e-6) + cy, zc


_GRAU = OrderedDict()   # WER180: (Foto, Kameradaten, BILD_B) -> (g, s); messen() laedt alle Fotos einer Durchfahrt vorab in Faeden (_vorladen), die Sweeps lesen hier
import threading
_GRAU_LOCK = threading.Lock()


def _grau_schluessel(K, pf):
    return (os.path.realpath(pf), json.dumps({k: K.get(k) for k in ("bild", "k1", "f_px", "cx", "cy")}, sort_keys=True, default=str), BILD_B)


def foto_grau(K, pf):
    """Graubild BILD_B breit + CLAHE. Ergebnis wird nur gelesen (Sweeps, kamera_pruefen kopieren) -> je Prozess einmal je Foto (LRU bis FOTO_MB)."""
    k = _grau_schluessel(K, pf)
    with _GRAU_LOCK:
        if k in _GRAU: _GRAU.move_to_end(k); return _GRAU[k]
    im = ND.foto_laden(pf, K)
    if im is None: return None, None
    s = BILD_B / im.shape[1]; g = cv2.cvtColor(cv2.resize(im, (BILD_B, int(round(im.shape[0] * s))), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    g = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(g)          # dunkle Balkendecke: lokaler Kontrast, sonst textur-los (TEX_MIN)
    g = g.astype(np.float32); g.setflags(write=False)
    with _GRAU_LOCK:
        _GRAU[k] = (g, s)
        while len(_GRAU) > 1 and sum(v[0].nbytes for v in _GRAU.values()) > FOTO_MB * 1e6: _GRAU.popitem(last=False)
    return g, s


def _vorladen(kams, namen):
    """WER180: Fotos vorab in VORLADEN_FAEDEN Faeden dekodieren (imread/undistort/resize/CLAHE geben die GIL frei; seriell 14 s je Lauf). Gleiche Funktion
    foto_grau -> gleiches Bild; ein verdraengtes Foto laedt der Sweep spaeter selbst nach."""
    namen = [nm for nm in dict.fromkeys(namen) if nm in kams]
    if VORLADEN_FAEDEN <= 1 or len(namen) < 2: return
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(VORLADEN_FAEDEN) as ex: list(ex.map(lambda nm: foto_grau(*kams[nm]), namen))


def kamera_pruefen(K, g, s, o, d, n, x, w_wand):
    """Median-Abstand (px) der projizierten Stirnbogenlinie zur naechsten Fotokante (nur Punkte im Bild)."""
    hb = x["breite"] / 2; a = np.linspace(-hb, hb, 200); z = _bogen_z(x.get("form"), hb, x["kaempfer"], x["scheitel"], a)
    a = np.concatenate([a, np.full(30, -hb), np.full(30, hb)]); z = np.concatenate([z, np.linspace(x.get("unten", 0.0) + 0.5, x["kaempfer"], 30), np.linspace(x.get("unten", 0.0) + 0.5, x["kaempfer"], 30)])
    P = _wpunkt(o, d, n, x["u"] + a, np.full(len(a), w_wand), z); px, py, zc = _projektion(K, s, P)
    H, W = g.shape; m = (zc > 0.3) & (px >= 0) & (px < W) & (py >= 0) & (py < H)
    if m.sum() < 20: return None, int(m.sum())
    e = cv2.Canny(cv2.GaussianBlur(g.astype(np.uint8), (5, 5), 0), 40, 120); dt = cv2.distanceTransform((e == 0).astype(np.uint8), cv2.DIST_L2, 3)
    return float(np.median(dt[py[m].astype(int), px[m].astype(int)])), int(m.sum())


def _offen(C, P, o, d, n, x, w_wand):
    """Strahl C -> P (P im Torweg) kommt durch die Stirnoeffnung (Kamera vor der Stirn) bzw. ist frei (Kamera im Torweg)."""
    hb = x["breite"] / 2; wc = -float((C[:2] - o) @ n)
    if wc >= w_wand: return np.ones(len(P), bool)
    wp = -((P[:, :2] - o) @ n); lam = (w_wand - wc) / np.maximum(wp - wc, 1e-6); Q = C[None, :] + lam[:, None] * (P - C[None, :]); aq = (Q[:, :2] - o) @ d - x["u"]
    return (np.abs(aq) < hb) & (Q[:, 2] < _bogen_z(x.get("form"), hb, x["kaempfer"], x["scheitel"], aq))


_RUECKFALL_GEMELDET = set()


def _rueckfall_melden(grund):
    """14.12.2026 (Befund GPU-bauplan_durchfahrt_innen, Klasse 'CPU-Stufe ohne GPU'): jeder Weg auf die CPU steht laut im Stufenlog (einmal je Grund und
    Prozess). Die GPU-Wache sah nur '7 Kerne ohne GPU'; die Zeile nennt den Grund (kein torch / GPU belegt / Weiche cpu) und ist per grep auffindbar."""
    if grund not in _RUECKFALL_GEMELDET:
        _RUECKFALL_GEMELDET.add(grund)
        print(f"CPU-STUFE-OHNE-GPU: durchfahrt_innen_fotos ({grund}) - Klasse 'CPU-Stufe ohne GPU', Sweep rechnet auf der CPU (gleiches Ergebnis, langsamer)", flush=True)


def _geraet():
    """GPU fuer den Sweep-Kern (Weiche GPU_SCHALTER) oder None = CPU-Weg (gleiches Ergebnis). CPU-Weg immer mit Marker CPU-STUFE-OHNE-GPU."""
    try:
        import kante_gpu as KG
        dev = KG.geraet_flexibel("durchfahrt_innen_fotos", GPU_SCHALTER)
    except Exception as e:                                                       # kein torch o. ae.: laut auf die CPU
        print(f"[durchfahrt_innen] GPU nicht nutzbar ({type(e).__name__}: {e}) -> CPU-Weg", flush=True)
        _rueckfall_melden(f"GPU nicht nutzbar: {type(e).__name__}"); return None
    if dev is None: _rueckfall_melden("Weiche: GPU belegt oder per Schalter cpu")
    return dev


def _mit_geraet(fn):
    """Weiche je Sweep-Aufruf: GPU -> _dev = Geraet; CPU -> _dev None. cv2 laeuft in BEIDEN Wegen fuer die Dauer des Sweeps auf 1 Faden (WER180: 42 000 kleine
    cv2.remap-Aufrufe weckten den cv2-Faedenpool, 318 CPU-s Systemzeit bei gleicher Wandzeit; remap rechnet je Pixel unabhaengig -> Ergebnis gleich;
    14.12.: auch im GPU-Weg, dort blieben ~32 s Systemzeit der restlichen remap/cv2-Aufrufe)."""
    import functools
    @functools.wraps(fn)
    def huelle(*a, **k):
        dev = _geraet()
        n_ = cv2.getNumThreads(); cv2.setNumThreads(1)
        try: return fn(*a, _dev=dev, **k)
        finally: cv2.setNumThreads(n_)
    return huelle


class _SweepGPU:
    """Kosten-Kern von decke_sweep/laibung_sweep auf der GPU, BITGLEICH zum numpy/cv2-Weg (WER180). Je Ebene: Strahlen -> Weltpunkte P (npx, 25, 3), ALLE
    Fotos auf einmal projiziert, remap, NCC; Summe ueber die Fotos der Reihe nach (float64, gleiche Reihenfolge wie die k-Schleife).
    Gleichheit (gemessen, tools/test_durchfahrt_innen_gpu.py): P @ R.T (OpenBLAS, K = 3) = addcmul-Kette x2*R2 + (x1*R1 + x0*R0); X @ d (K = 2) =
    fma(x0, d0, x1 * d1); cv2.remap INTER_LINEAR (cv2 5.0) = kante_gpu-FMA-Lerp; np.sum/np.mean ueber 25 float32 = paarweise (8 Teilsummen, Baum, Rest);
    Division nur Tensor / Tensor (torch rechnet Tensor / Python-Zahl als Multiplikation mit dem Kehrwert)."""

    def __init__(self, fotos, KM, o, d, n, x, w_wand, dev):
        import torch
        self.th = torch; self.dev = dev; f64 = torch.float64
        self.o = [float(v) for v in o]; self.d = [float(v) for v in d]; self.n = [float(v) for v in n]
        self.x = x; self.w_wand = w_wand; self.hb = x["breite"] / 2; self.nf = len(fotos)
        off, Hs, Ws = [], [], []; pos = 0
        for K, g, s in fotos:
            H, W = g.shape; off.append(pos); Hs.append(H); Ws.append(W); pos += H * W
        self.img = torch.from_numpy(np.concatenate([np.asarray(g, np.float32).ravel() for K, g, s in fotos])).to(dev)   # ein Puffer, eine Kopie
        self.off = torch.tensor(off, dtype=torch.int64, device=dev)[:, None]
        self.W_i = torch.tensor(Ws, dtype=torch.int64, device=dev)[:, None]
        self.Hlim = torch.tensor([H - 2 for H in Hs], dtype=f64, device=dev)[:, None]; self.Wlim = torch.tensor([W - 2 for W in Ws], dtype=f64, device=dev)[:, None]
        self.R = torch.tensor(np.array([k[0] for k in KM]), dtype=f64, device=dev); self.t = torch.tensor(np.array([k[1] for k in KM]), dtype=f64, device=dev)
        self.f = torch.tensor([k[2] for k in KM], dtype=f64, device=dev)[:, None]
        self.cx = torch.tensor([k[3] for k in KM], dtype=f64, device=dev)[:, None]; self.cy = torch.tensor([k[4] for k in KM], dtype=f64, device=dev)[:, None]
        self.C = [np.asarray(k[5], float) for k in KM]
        self.wc = [-float((C[:2] - o) @ n) for C in self.C]                     # wie _offen (CPU, Skalar)
        self.Ct = torch.tensor(np.array(self.C), dtype=f64, device=dev)          # (nf, 3)
        self.wct = torch.tensor(self.wc, dtype=f64, device=dev)[:, None]
        self.zaehler = torch.tensor([w_wand - wc for wc in self.wc], dtype=f64, device=dev)[:, None]   # (w_wand - wc) wie in _offen (Python-Gleitkomma)
        self.vor = torch.tensor([wc < w_wand for wc in self.wc], dtype=torch.bool, device=dev)[:, None]  # Kamera vor der Stirn: Strahl durch die Oeffnung pruefen
        self._s = {}

    def s(self, v, dt=None):
        dt = dt or self.th.float64; k = (float(v), dt)
        if k not in self._s: self._s[k] = self.th.tensor(float(v), dtype=dt, device=self.dev)
        return self._s[k]

    def _dot(self, X0, X1, v):                                                  # (X0, X1) @ v wie numpy/OpenBLAS gemv K = 2
        return self.th.addcmul(X1 * v[1], X0, self.s(v[0]))

    def _bogen_z(self, a):                                                      # durchfahrt_pruefen._bogen_z elementweise gleich
        th = self.th; x = self.x; hb = self.hb; kae = x["kaempfer"]; h = max(x["scheitel"] - kae, 1e-6)
        a = th.minimum(th.abs(a), self.s(hb))
        if x.get("form") == "spitz" and h >= hb:
            R = (hb * hb + h * h) / (2 * hb); q = (R - hb) + a
            return kae + th.sqrt(th.maximum(R * R - q * q, self.s(0.0)))
        q = a / self.s(hb)
        return kae + h * th.sqrt(th.maximum(1.0 - q * q, self.s(0.0)))

    def _offen(self, ki, Pc, wp):
        """_offen fuer die Kameras ki (Index-Tensor) auf einmal -> (len(ki), npx); elementweise wie der CPU-Weg je Kamera. wp = -((Pc[:, :2] - o) @ n)."""
        th = self.th
        C = self.Ct[ki]; wc = self.wct[ki]
        lam = self.zaehler[ki] / th.maximum(wp[None, :] - wc, self.s(1e-6))
        Q = [C[:, i:i + 1] + lam * (Pc[None, :, i] - C[:, i:i + 1]) for i in range(3)]
        aq = self._dot(Q[0] - self.o[0], Q[1] - self.o[1], self.d) - self.x["u"]
        return ((th.abs(aq) < self.hb) & (Q[2] < self._bogen_z(aq))) | ~self.vor[ki]

    def _pw(self, A):                                                           # np.sum(A, axis=-1) fuer 25 float32: paarweise wie numpy (n < 128)
        n = A.shape[-1]; m = n - n % 8; r = [A[..., i] for i in range(8)]
        for i in range(8, m, 8): r = [r[j] + A[..., i + j] for j in range(8)]
        e = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]))
        for i in range(m, n): e = e + A[..., i]
        return e

    def sweep(self, j, art, rays, Dn, rz, nums, grenzen):
        """Alle Ebenen fuer Referenz j: lam = nums[i] / Dn (Dn = rays[..., 2] bzw. rays[..., :2] @ d, auf der CPU gerechnet), inn je art wie im CPU-Weg.
        grenzen: decke (dicke,), laibung (dicke, z_lo, z_hi). -> kost (nz, npx) float32, NCj (nz, nf, npx) float32 (numpy)."""
        th = self.th; dev = self.dev; nf = self.nf; npx = rays.shape[0]; f32 = th.float32
        Rt = th.from_numpy(np.ascontiguousarray(rays)).to(dev); Dt = th.from_numpy(np.ascontiguousarray(Dn)).to(dev)
        rzt = th.from_numpy(np.ascontiguousarray(rz)).to(dev)
        Cjt = self.Ct[j]; dicke = grenzen[0]; jt = th.tensor([j], dtype=th.int64, device=dev)
        kost = th.full((len(nums), npx), float("nan"), dtype=f32, device=dev); NC = th.full((len(nums), nf, npx), float("nan"), dtype=f32, device=dev)
        andere = [k for k in range(nf) if k != j]; ki = th.tensor(andere, dtype=th.int64, device=dev); na = len(andere)
        R = self.R[ki]; t = self.t[ki]; f = self.f[ki]; cx = self.cx[ki]; cy = self.cy[ki]; Wl = self.Wlim[ki]; Hl = self.Hlim[ki]; off = self.off[ki]; Wi = self.W_i[ki]
        Hm = Hl.long(); e6 = self.s(1e-6); nan32 = self.s(float("nan"), f32); n25 = self.s(25.0, f32); eins = self.s(1.0); nan64 = self.s(float("nan"))
        numt = th.tensor(np.asarray(nums, np.float64), dtype=th.float64, device=dev)    # Zaehler je Ebene einmal hoch (keine Einzelkopie je Ebene)
        for i in range(len(nums)):
            lam = numt[i] / Dt
            P = Cjt + lam[..., None] * Rt; Pc = P[:, 12, :]
            wp = -self._dot(Pc[:, 0] - self.o[0], Pc[:, 1] - self.o[1], self.n)
            if art == "decke":
                uu = self._dot(Pc[:, 0] - self.o[0], Pc[:, 1] - self.o[1], self.d) - self.x["u"]
                inn = (th.abs(uu) < self.hb) & (wp > self.w_wand) & (wp < dicke)
            else:
                inn = (lam[:, 12] > 0) & (wp > self.w_wand) & (wp < dicke) & (Pc[:, 2] > grenzen[1]) & (Pc[:, 2] < grenzen[2])
            inn = inn & self._offen(jt, Pc, wp)[0]
            Pf = P.reshape(1, -1, 3)
            X = [th.addcmul(th.addcmul(Pf[..., 0] * R[:, c, 0:1], Pf[..., 1], R[:, c, 1:2]), Pf[..., 2], R[:, c, 2:3]) + t[:, c:c + 1] for c in range(3)]
            zc = X[2]; den = th.maximum(zc, e6); px = X[0] * f / den + cx; py = X[1] * f / den + cy
            ok = ((zc > 0.3) & (px >= 1) & (px < Wl) & (py >= 1) & (py < Hl)).reshape(na, npx, 25).all(-1) & inn & self._offen(ki, Pc, wp)
            mx = px.float(); my = py.float()                                     # wie px.astype(np.float32)
            x0 = th.floor(mx); y0 = th.floor(my); ax = mx - x0; ay = my - y0
            sx = th.nan_to_num(x0, nan=0.0, posinf=0.0, neginf=0.0).long().clamp_(min=0); sy = th.nan_to_num(y0, nan=0.0, posinf=0.0, neginf=0.0).long().clamp_(min=0)
            sx = th.minimum(sx, Wi - 2); sy = th.minimum(sy, Hm)                # nur fuer ok wichtig (dort 1 <= p < Rand - 2), sonst nur im Puffer bleiben
            i0 = off + sy * Wi + sx; fl = self.img
            p00, p01, p10, p11 = fl[i0], fl[i0 + 1], fl[i0 + Wi], fl[i0 + Wi + 1]
            a0 = (ax.double() * (p01 - p00).double() + p00.double()).float(); a1 = (ax.double() * (p11 - p10).double() + p10.double()).float()
            v = (ay.double() * (a1 - a0).double() + a0.double()).float().reshape(na, npx, 25)
            vz = v - (self._pw(v) / n25)[..., None]
            vz = vz / (th.sqrt(self._pw(vz * vz)) + 1e-6)[..., None]
            c_ = self._pw(vz * rzt)
            beitrag = th.where(ok, 1.0 - c_, th.zeros_like(c_)).double()
            su = th.zeros(npx, dtype=th.float64, device=dev)
            for a in range(na): su = su + beitrag[a]                             # der Reihe nach wie die k-Schleife (float64-Summe nicht umordnen)
            cn = ok.sum(0, dtype=th.float64)                                     # Zaehlung ganzzahlig: exakt in jeder Reihenfolge
            kost[i] = th.where(cn >= MIN_FOTOS - 1, su / th.maximum(cn, eins), nan64).float()
            NC[i, ki] = th.where(ok, c_, nan32)
        return kost.cpu().numpy(), NC.cpu().numpy()


@_mit_geraet
def decke_sweep(fotos, o, d, n, x, w_wand, dicke, namen=None, _dev=None):
    """Waagrechter Ebenen-Sweep aus REFERENZ-Fotos (fester Pixelfleck je Referenzpixel - ein Fleck in Weltgroesse wird mit der Hoehe kleiner und stimmt dann
    in allen Fotos 'zufaellig' ueberein: erste Fassung lief an die Suchobergrenze). Je Referenzpixel (Raster SCHRITT_PX) und Hoehe z: Nachbarstrahlen (5x5, 2 px)
    auf der Ebene z -> in die anderen Fotos -> 1 - NCC, Mittel ueber die sehenden Fotos (>= MIN_FOTOS - 1 andere). z* = Minimum (sicher: < SICHER x Median),
    Punkt auf z* -> Zelle (u, w); Zelle = Median der z* ihrer Treffer (>= 2).
    -> dict(u, w, z, zstern (nu x nw), sicher, treffer, kam_ncc)."""
    hb = x["breite"] / 2; uc = x["u"]
    us = np.arange(uc - hb + RAND, uc + hb - RAND + 1e-9, ZELLE_M); ws = np.arange(w_wand + ZELLE_M / 2, min(dicke, 9.0), ZELLE_M)
    zs = np.arange(x["kaempfer"], x["scheitel"] + UEBER_M + 1e-9, DZ_M); nf = len(fotos)
    KM = [ND.kamera_matrix(K, s) for K, g, s in fotos]; Cs = np.array([k[5] for k in KM])
    G = _SweepGPU(fotos, KM, o, d, n, x, w_wand, _dev) if _dev is not None else None   # Weiche in _mit_geraet
    # Referenzen: bis MAX_REF Kameras, moeglichst verschieden (gieriger Abstand der Zentren)
    ref = [0]
    while len(ref) < min(MAX_REF, nf):
        dmin = np.min(np.linalg.norm(Cs[:, None, :] - Cs[None, ref, :], axis=2), axis=1); dmin[ref] = -1; ref.append(int(dmin.argmax()))
    off = np.array([(a, b) for a in (-4, -2, 0, 2, 4) for b in (-4, -2, 0, 2, 4)], float)
    hits = [[[] for _ in ws] for _ in us]; kam_n = [[] for _ in range(nf)]; roh = []
    for j in ref:
        K, g, s = fotos[j]; R, t, f, cx, cy, C = KM[j]; H, W = g.shape
        yy, xx = np.mgrid[8:H - 8:SCHRITT_PX, 8:W - 8:SCHRITT_PX]; px0 = xx.ravel().astype(float); py0 = yy.ravel().astype(float)
        pref = cv2.remap(g, (px0[:, None] + off[None, :, 0]).astype(np.float32), (py0[:, None] + off[None, :, 1]).astype(np.float32), cv2.INTER_LINEAR)
        tex = pref.std(axis=1) >= TEX_MIN; px0, py0, pref = px0[tex], py0[tex], pref[tex]
        qx = px0[:, None] + off[None, :, 0]; qy = py0[:, None] + off[None, :, 1]
        rays = np.stack([(qx - cx) / f, (qy - cy) / f, np.ones_like(qx)], axis=-1) @ R          # Weltrichtungen (np, 25, 3)
        mid = rays[:, 12, :]; zmit = 0.5 * (zs[0] + zs[-1])
        with np.errstate(divide="ignore", invalid="ignore"): lm = (zmit - C[2]) / mid[:, 2]
        Pm = C[None, :] + lm[:, None] * mid; um = (Pm[:, :2] - o) @ d - uc; wm = -((Pm[:, :2] - o) @ n)
        keep = (mid[:, 2] > 0.05) & (np.abs(um) < hb) & (wm > w_wand - 0.5) & (wm < dicke + 0.5)
        if keep.sum() < 20: continue
        rays, pref, mid = rays[keep], pref[keep], mid[keep]; npx = len(pref)
        rz = pref - pref.mean(axis=1, keepdims=True); rz /= np.sqrt((rz ** 2).sum(axis=1, keepdims=True)) + 1e-6
        if G is not None:                                                        # WER180: gleicher Kern auf der GPU (bitgleich)
            kost, NCj = G.sweep(j, "decke", rays, rays[:, :, 2], rz, [z - C[2] for z in zs], (dicke,)); zs_cpu = ()
        else:
            kost = np.full((len(zs), npx), np.nan, np.float32); NCj = np.full((len(zs), nf, npx), np.nan, np.float32); zs_cpu = zs
        for iz, z in enumerate(zs_cpu):
            lam = (z - C[2]) / rays[:, :, 2]; P = C[None, None, :] + lam[..., None] * rays; Pc = P[:, 12, :]
            uu = (Pc[:, :2] - o) @ d - uc; ww = -((Pc[:, :2] - o) @ n)
            inn = (np.abs(uu) < hb) & (ww > w_wand) & (ww < dicke) & _offen(C, Pc, o, d, n, x, w_wand)
            su_ = np.zeros(npx); cn_ = np.zeros(npx)
            for k in range(nf):
                if k == j: continue
                Kk, gk, sk = fotos[k]; px, py, zc = _projektion(Kk, sk, P.reshape(-1, 3)); Hk, Wk = gk.shape
                ok = ((zc > 0.3) & (px >= 1) & (px < Wk - 2) & (py >= 1) & (py < Hk - 2)).reshape(npx, 25).all(axis=1) & inn & _offen(KM[k][5], Pc, o, d, n, x, w_wand)
                if not ok.any(): continue
                v = cv2.remap(gk, px.astype(np.float32).reshape(npx, 25), py.astype(np.float32).reshape(npx, 25), cv2.INTER_LINEAR)
                vz = v - v.mean(axis=1, keepdims=True); vz /= np.sqrt((vz ** 2).sum(axis=1, keepdims=True)) + 1e-6
                c_ = (vz * rz).sum(axis=1); su_ += np.where(ok, 1.0 - c_, 0.0); cn_ += ok; NCj[iz, k] = np.where(ok, c_, np.nan)
            kost[iz] = np.where(cn_ >= MIN_FOTOS - 1, su_ / np.maximum(cn_, 1), np.nan)
        gueltig = np.isfinite(kost).sum(axis=0) >= max(5, len(zs) // 3)
        km = np.where(np.isfinite(kost), kost, np.inf); i_ = km.argmin(axis=0); kmin = km[i_, np.arange(npx)]
        med = np.nanmedian(np.where(np.isfinite(kost), kost, np.nan), axis=0)
        rand = (i_ == 0) | (i_ == len(zs) - 1)                                           # Minimum am Suchrand = nicht gemessen
        sich = gueltig & np.isfinite(kmin) & (kmin < SICHER * med) & ~rand
        zst = zs[i_]; lam = (zst - C[2]) / mid[:, 2]; Pz = C[None, :] + lam[:, None] * mid
        iu = np.round(((Pz[:, :2] - o) @ d - us[0]) / ZELLE_M).astype(int); iw = np.round((-((Pz[:, :2] - o) @ n) - ws[0]) / ZELLE_M).astype(int)
        uz = (Pz[:, :2] - o) @ d - uc; wz = -((Pz[:, :2] - o) @ n)
        roh.append(np.column_stack([np.full(npx, j), uz, wz, zst, kmin, med, sich]))
        for q in np.flatnonzero(sich & (iu >= 0) & (iu < len(us)) & (iw >= 0) & (iw < len(ws))): hits[iu[q]][iw[q]].append(float(zst[q]))
        nb = NCj[i_, :, np.arange(npx)]
        for k in range(nf):
            v_ = nb[sich, k]; v_ = v_[np.isfinite(v_)]
            if len(v_): kam_n[k].extend(v_.tolist())
    zstern = np.full((len(us), len(ws)), np.nan); tr = np.zeros((len(us), len(ws)), int)
    for a in range(len(us)):
        for b in range(len(ws)):
            tr[a, b] = len(hits[a][b])
            if tr[a, b] >= 2: zstern[a, b] = float(np.median(hits[a][b]))
    kam_ncc = [None if len(v) < 20 else round(float(np.median(v)), 3) for v in kam_n]
    return dict(u=us, w=ws, z=zs, zstern=np.nan_to_num(zstern, nan=zs[0]), sicher=tr >= 2, treffer=tr, kam_ncc=kam_ncc, roh=np.concatenate(roh) if roh else np.zeros((0, 7)), referenzen=[namen[j] for j in ref] if namen else ref)


@_mit_geraet
def laibung_sweep(fotos, o, d, n, x, w_wand, dicke, seite, namen=None, _dev=None):
    """SENKRECHTER Ebenen-Sweep einer Innenwand des Torwegs (G5, 09.12.2026, Finder-Flecken #6/#35/#36/#38/#47 Lauf kurz_20261209_213122: Innenwaende
    'fehlt_kante' - Foto 113456 zeigt hinter dem Stirnbogen-Pfeiler eine ZURUECKGESETZTE verputzte Wand, Modell zog die Stirnkante als Wand durch
    (ANNAHME 'Innenwaende = Stirnkante'). Gleiches Verfahren wie decke_sweep, nur die Ebene steht senkrecht parallel zur Torachse:
    seite -1 = links (u < Mitte), +1 = rechts. Ebene u = Stirnkante + seite * delta, delta (nach aussen positiv) von -WAND_VOR bis +WAND_RUECK_MAX.
    Zellen (w Tiefe ab o, z Hoehe) WAND_ZELLE; z von unten + WAND_Z0 bis Kaempfer (darueber Bogen/Decke). Referenzstrahl muss zur Wand dieser Seite laufen.
    -> dict(w, z, dstern (nw x nz), sicher, treffer, kam_ncc, referenzen)."""
    hb = x["breite"] / 2; uc = x["u"]; us_ = uc + seite * hb; unten = float(x.get("unten", 0.0) or 0.0)
    dl = np.arange(-WAND_VOR, WAND_RUECK_MAX + 1e-9, DZ_M)
    ws = np.arange(w_wand + WAND_ZELLE / 2, dicke, WAND_ZELLE); zc_ = np.arange(unten + WAND_Z0 + WAND_ZELLE / 2, x["kaempfer"], WAND_ZELLE)
    z_lo, z_hi = unten + WAND_Z0, float(x["kaempfer"]); nf = len(fotos)
    KM = [ND.kamera_matrix(K, s) for K, g, s in fotos]; Cs = np.array([k[5] for k in KM])
    G = _SweepGPU(fotos, KM, o, d, n, x, w_wand, _dev) if _dev is not None else None   # Weiche in _mit_geraet
    ref = [0]
    while len(ref) < min(MAX_REF, nf):
        dmin = np.min(np.linalg.norm(Cs[:, None, :] - Cs[None, ref, :], axis=2), axis=1); dmin[ref] = -1; ref.append(int(dmin.argmax()))
    off = np.array([(a, b) for a in (-4, -2, 0, 2, 4) for b in (-4, -2, 0, 2, 4)], float)
    hits = [[[] for _ in zc_] for _ in ws]; kam_n = [[] for _ in range(nf)]; je_ref = {}   # je_ref (P-D 15.12.): Ruecksprung je Referenzfoto (Streuung ueber Fotos)
    for j in ref:
        K, g, s = fotos[j]; R, t, f, cx, cy, C = KM[j]; H, W = g.shape; uC = float((C[:2] - o) @ d)
        yy, xx = np.mgrid[8:H - 8:SCHRITT_PX, 8:W - 8:SCHRITT_PX]; px0 = xx.ravel().astype(float); py0 = yy.ravel().astype(float)
        pref = cv2.remap(g, (px0[:, None] + off[None, :, 0]).astype(np.float32), (py0[:, None] + off[None, :, 1]).astype(np.float32), cv2.INTER_LINEAR)
        tex = pref.std(axis=1) >= TEX_MIN; px0, py0, pref = px0[tex], py0[tex], pref[tex]
        qx = px0[:, None] + off[None, :, 0]; qy = py0[:, None] + off[None, :, 1]
        rays = np.stack([(qx - cx) / f, (qy - cy) / f, np.ones_like(qx)], axis=-1) @ R
        mid = rays[:, 12, :]; rd = mid[:, :2] @ d
        um = us_ + seite * 0.5 * (dl[0] + dl[-1]) - uc
        with np.errstate(divide="ignore", invalid="ignore"): lm = (uc + um - uC) / rd
        Pm = C[None, :] + lm[:, None] * mid; wm = -((Pm[:, :2] - o) @ n)
        keep = (seite * rd > 0.05) & (lm > 0) & (wm > w_wand - 0.5) & (wm < dicke + 0.5) & (Pm[:, 2] > z_lo - 0.5) & (Pm[:, 2] < z_hi + 0.5)
        if keep.sum() < 20: continue
        rays, pref, mid = rays[keep], pref[keep], mid[keep]; npx = len(pref); rdk = rays[..., :2] @ d
        rz = pref - pref.mean(axis=1, keepdims=True); rz /= np.sqrt((rz ** 2).sum(axis=1, keepdims=True)) + 1e-6
        if G is not None:                                                        # WER180: gleicher Kern auf der GPU (bitgleich)
            kost, NCj = G.sweep(j, "laibung", rays, rdk, rz, [us_ + seite * dd - uC for dd in dl], (dicke, z_lo, z_hi)); dl_cpu = ()
        else:
            kost = np.full((len(dl), npx), np.nan, np.float32); NCj = np.full((len(dl), nf, npx), np.nan, np.float32); dl_cpu = dl
        for i_d, dd in enumerate(dl_cpu):
            with np.errstate(divide="ignore", invalid="ignore"): lam = (us_ + seite * dd - uC) / rdk
            P = C[None, None, :] + lam[..., None] * rays; Pc = P[:, 12, :]
            ww = -((Pc[:, :2] - o) @ n)
            inn = (lam[:, 12] > 0) & (ww > w_wand) & (ww < dicke) & (Pc[:, 2] > z_lo) & (Pc[:, 2] < z_hi) & _offen(C, Pc, o, d, n, x, w_wand)
            su_ = np.zeros(npx); cn_ = np.zeros(npx)
            for k in range(nf):
                if k == j: continue
                Kk, gk, sk = fotos[k]; px, py, zc = _projektion(Kk, sk, P.reshape(-1, 3)); Hk, Wk = gk.shape
                ok = ((zc > 0.3) & (px >= 1) & (px < Wk - 2) & (py >= 1) & (py < Hk - 2)).reshape(npx, 25).all(axis=1) & inn & _offen(KM[k][5], Pc, o, d, n, x, w_wand)
                if not ok.any(): continue
                v = cv2.remap(gk, px.astype(np.float32).reshape(npx, 25), py.astype(np.float32).reshape(npx, 25), cv2.INTER_LINEAR)
                vz = v - v.mean(axis=1, keepdims=True); vz /= np.sqrt((vz ** 2).sum(axis=1, keepdims=True)) + 1e-6
                c_ = (vz * rz).sum(axis=1); su_ += np.where(ok, 1.0 - c_, 0.0); cn_ += ok; NCj[i_d, k] = np.where(ok, c_, np.nan)
            kost[i_d] = np.where(cn_ >= MIN_FOTOS - 1, su_ / np.maximum(cn_, 1), np.nan)
        gueltig = np.isfinite(kost).sum(axis=0) >= max(5, len(dl) // 3)
        km = np.where(np.isfinite(kost), kost, np.inf); i_ = km.argmin(axis=0); kmin = km[i_, np.arange(npx)]
        with np.errstate(all="ignore"): med = np.nanmedian(np.where(np.isfinite(kost), kost, np.nan), axis=0)
        rand = (i_ == 0) | (i_ == len(dl) - 1)
        sich = gueltig & np.isfinite(kmin) & (kmin < SICHER * med) & ~rand
        dst = dl[i_]
        with np.errstate(divide="ignore", invalid="ignore"): lam = (us_ + seite * dst - uC) / (mid[:, :2] @ d)
        Pd = C[None, :] + lam[:, None] * mid
        iw = np.round((-((Pd[:, :2] - o) @ n) - ws[0]) / WAND_ZELLE).astype(int); iz = np.round((Pd[:, 2] - zc_[0]) / WAND_ZELLE).astype(int)
        qs = np.flatnonzero(sich & (iw >= 0) & (iw < len(ws)) & (iz >= 0) & (iz < len(zc_)))
        for q in qs: hits[iw[q]][iz[q]].append(float(dst[q]))
        je_ref[namen[j] if namen else j] = dict(delta=dst[qs].astype(float).tolist(), w=(-((Pd[qs, :2] - o) @ n)).astype(float).tolist(), z=Pd[qs, 2].astype(float).tolist())
        nb = NCj[i_, :, np.arange(npx)]
        for k in range(nf):
            v_ = nb[sich, k]; v_ = v_[np.isfinite(v_)]
            if len(v_): kam_n[k].extend(v_.tolist())
    dstern = np.full((len(ws), len(zc_)), np.nan); tr = np.zeros((len(ws), len(zc_)), int)
    for a in range(len(ws)):
        for b in range(len(zc_)):
            tr[a, b] = len(hits[a][b])
            if tr[a, b] >= 2: dstern[a, b] = float(np.median(hits[a][b]))
    return dict(w=ws, z=zc_, dstern=dstern, sicher=tr >= 2, treffer=tr, seite=seite,
                kam_ncc=[None if len(v) < 20 else round(float(np.median(v)), 3) for v in kam_n], referenzen=[namen[j] for j in ref] if namen else ref, je_ref=je_ref)


@_mit_geraet
def stirn_sweep(fotos, o, d, n, x, w_wand, dicke, z_hi, gegen_bogen, namen=None, _dev=None):
    """P-D 16.12.2026 (Kurzkette kurz_20261216_092156, ERFINDUNG OHNE FOTOBELEG Tordurchfahrt f00/f01: 'Stirntiefe hinten = vorn' bzw. 'Stirntiefe dieser
    Seite = Gegenseite' - die Tiefe der GEGEN-Stirn wurde von der eigenen Stirn GESPIEGELT, Foto 153636 zeigt am Ende des Torwegs Strassenblick, wo das
    Modell die Laibung der Gegenstirn als Rechteckflaeche stehen hat). SENKRECHTER Ebenen-Sweep der INNENFLAECHE DER HINTEREN STIRN aus den Fotos, die
    durch DIESE Stirnoeffnung in den Torweg sehen (gleiches Verfahren wie decke_sweep/laibung_sweep, die Ebene steht parallel zur Fassade): Tiefe wp von
    dicke - STIRN_MAX bis dicke (Gegenfassade); Proben u innerhalb der lichten Breite dieser Oeffnung, z von unten + WAND_Z0 bis z_hi (Decke), AUSSERHALB
    der Gegenoeffnung (gegen_bogen = dict(u, breite, kaempfer, scheitel, form) im u-Rahmen DIESER Fassade, gegenoeffnung_im_rahmen): durch sie sieht der
    Strahl Strasse/Pflaster/Strassenbahn - erste Probe 16.12. zaehlte dort Boden und Bahn als 'Stirn'. Zellen (u quer, z) WAND_ZELLE.
    -> dict(u, z, wstern (nu x nz), sicher, treffer, je_ref {name: Liste wp}, kam_ncc, referenzen). Nur CPU (Probe klein, keine GPU-Last)."""
    hb = x["breite"] / 2; uc = x["u"]; unten = float(x.get("unten", 0.0) or 0.0)
    wps = np.arange(max(w_wand + 1.0, dicke - STIRN_MAX), dicke + 1e-9, DZ_M)
    us = np.arange(uc - hb + WAND_ZELLE / 2, uc + hb, WAND_ZELLE); zc_ = np.arange(unten + WAND_Z0 + WAND_ZELLE / 2, z_hi, WAND_ZELLE)
    z_lo = unten + WAND_Z0; nf = len(fotos)
    KM = [ND.kamera_matrix(K, s) for K, g, s in fotos]; Cs = np.array([k[5] for k in KM])
    ref = [0]
    while len(ref) < min(MAX_REF, nf):
        dmin = np.min(np.linalg.norm(Cs[:, None, :] - Cs[None, ref, :], axis=2), axis=1); dmin[ref] = -1; ref.append(int(dmin.argmax()))
    off = np.array([(a, b) for a in (-4, -2, 0, 2, 4) for b in (-4, -2, 0, 2, 4)], float)
    hits = [[[] for _ in zc_] for _ in us]; kam_n = [[] for _ in range(nf)]; je_ref = {}
    for j in ref:
        K, g, s = fotos[j]; R, t, f, cx, cy, C = KM[j]; H, W = g.shape; wC = -float((C[:2] - o) @ n)
        yy, xx = np.mgrid[8:H - 8:SCHRITT_PX, 8:W - 8:SCHRITT_PX]; px0 = xx.ravel().astype(float); py0 = yy.ravel().astype(float)
        pref = cv2.remap(g, (px0[:, None] + off[None, :, 0]).astype(np.float32), (py0[:, None] + off[None, :, 1]).astype(np.float32), cv2.INTER_LINEAR)
        tex = pref.std(axis=1) >= TEX_MIN; px0, py0, pref = px0[tex], py0[tex], pref[tex]
        qx = px0[:, None] + off[None, :, 0]; qy = py0[:, None] + off[None, :, 1]
        rays = np.stack([(qx - cx) / f, (qy - cy) / f, np.ones_like(qx)], axis=-1) @ R
        mid = rays[:, 12, :]; rn = -(mid[:, :2] @ n)                                  # Tiefenzuwachs je Strahllaenge (> 0: in den Torweg hinein)
        with np.errstate(divide="ignore", invalid="ignore"): lm = (0.5 * (wps[0] + wps[-1]) - wC) / rn
        Pm = C[None, :] + lm[:, None] * mid; um = (Pm[:, :2] - o) @ d - uc
        keep = (rn > 0.05) & (lm > 0) & (np.abs(um) < hb + 0.5) & (Pm[:, 2] > z_lo - 0.5) & (Pm[:, 2] < z_hi + 0.5)
        if keep.sum() < 20: continue
        rays, pref, mid = rays[keep], pref[keep], mid[keep]; npx = len(pref); rnk = -(rays[..., :2] @ n)
        rz = pref - pref.mean(axis=1, keepdims=True); rz /= np.sqrt((rz ** 2).sum(axis=1, keepdims=True)) + 1e-6
        kost = np.full((len(wps), npx), np.nan, np.float32); NCj = np.full((len(wps), nf, npx), np.nan, np.float32)
        for iw, wp in enumerate(wps):
            with np.errstate(divide="ignore", invalid="ignore"): lam = (wp - wC) / rnk
            P = C[None, None, :] + lam[..., None] * rays; Pc = P[:, 12, :]
            uu = (Pc[:, :2] - o) @ d - uc
            inn = (lam[:, 12] > 0) & (np.abs(uu) < hb) & (Pc[:, 2] > z_lo) & (Pc[:, 2] < z_hi) & _offen(C, Pc, o, d, n, x, w_wand) & ~_in_gegenoeffnung(uu + uc, Pc[:, 2], gegen_bogen)
            su_ = np.zeros(npx); cn_ = np.zeros(npx)
            for k in range(nf):
                if k == j: continue
                Kk, gk, sk = fotos[k]; px, py, zc = _projektion(Kk, sk, P.reshape(-1, 3)); Hk, Wk = gk.shape
                ok = ((zc > 0.3) & (px >= 1) & (px < Wk - 2) & (py >= 1) & (py < Hk - 2)).reshape(npx, 25).all(axis=1) & inn & _offen(KM[k][5], Pc, o, d, n, x, w_wand)
                if not ok.any(): continue
                v = cv2.remap(gk, px.astype(np.float32).reshape(npx, 25), py.astype(np.float32).reshape(npx, 25), cv2.INTER_LINEAR)
                vz = v - v.mean(axis=1, keepdims=True); vz /= np.sqrt((vz ** 2).sum(axis=1, keepdims=True)) + 1e-6
                c_ = (vz * rz).sum(axis=1); su_ += np.where(ok, 1.0 - c_, 0.0); cn_ += ok; NCj[iw, k] = np.where(ok, c_, np.nan)
            kost[iw] = np.where(cn_ >= MIN_FOTOS - 1, su_ / np.maximum(cn_, 1), np.nan)
        gueltig = np.isfinite(kost).sum(axis=0) >= max(5, len(wps) // 3)
        km = np.where(np.isfinite(kost), kost, np.inf); i_ = km.argmin(axis=0); kmin = km[i_, np.arange(npx)]
        with np.errstate(all="ignore"): med = np.nanmedian(np.where(np.isfinite(kost), kost, np.nan), axis=0)
        rand = (i_ == 0) | (i_ == len(wps) - 1)                                   # Minimum am Suchrand (Strasse hinter der Gegenoeffnung, Pfeiler davor) = nicht gemessen
        sich = gueltig & np.isfinite(kmin) & (kmin < SICHER * med) & ~rand
        wst = wps[i_]
        with np.errstate(divide="ignore", invalid="ignore"): lam = (wst - wC) / (-(mid[:, :2] @ n))
        Pw = C[None, :] + lam[:, None] * mid
        iu = np.round((((Pw[:, :2] - o) @ d) - us[0]) / WAND_ZELLE).astype(int); iz = np.round((Pw[:, 2] - zc_[0]) / WAND_ZELLE).astype(int)
        sich &= ~_in_gegenoeffnung((Pw[:, :2] - o) @ d, Pw[:, 2], gegen_bogen) & (Pw[:, 2] > z_lo) & (Pw[:, 2] < z_hi)
        qs = np.flatnonzero(sich & (iu >= 0) & (iu < len(us)) & (iz >= 0) & (iz < len(zc_)))
        for q in qs: hits[iu[q]][iz[q]].append(float(wst[q]))
        je_ref[namen[j] if namen else j] = dict(w=wst[qs].astype(float).tolist(), zelle=[[int(iu[q]), int(iz[q])] for q in qs])
        nb = NCj[i_, :, np.arange(npx)]
        for k in range(nf):
            v_ = nb[sich, k]; v_ = v_[np.isfinite(v_)]
            if len(v_): kam_n[k].extend(v_.tolist())
    wstern = np.full((len(us), len(zc_)), np.nan); tr = np.zeros((len(us), len(zc_)), int)
    for a in range(len(us)):
        for b in range(len(zc_)):
            tr[a, b] = len(hits[a][b])
            if tr[a, b] >= 2: wstern[a, b] = float(np.median(hits[a][b]))
    return dict(u=us, z=zc_, wstern=wstern, sicher=tr >= 2, treffer=tr, wps=wps, je_ref=je_ref,
                kam_ncc=[None if len(v) < 20 else round(float(np.median(v)), 3) for v in kam_n], referenzen=[namen[j] for j in ref] if namen else ref)


def _in_gegenoeffnung(u, z, gb, rand=None):
    """Punkt (u im Rahmen dieser Fassade, z) liegt in der lichten Gegenoeffnung (+ rand nach aussen, Vorgabe RAND: Bogenkante selbst ist keine Stirnflaeche)."""
    rand = RAND if rand is None else rand; hb = gb["breite"] / 2 + rand; a = np.asarray(u, float) - gb["u"]
    return (np.abs(a) < hb) & (np.asarray(z, float) < _bogen_z(gb.get("form"), hb, gb["kaempfer"], gb["scheitel"] + rand, a))


def gegenoeffnung_im_rahmen(oe, fid, x, o, d):
    """Die Durchfahrt der Gegenseite (x['gegen'], deren Oeffnung mit durchfahrt und gegen == fid) als dict(u, breite, kaempfer, scheitel, form) im u-Rahmen
    (o, d) dieser Fassade - gemessen von der Gegenseite (eigene Fotos), hier nur Gebietsgrenze. None, wenn die Gegenseite keine eigene Durchfahrt hat."""
    G = (oe or {}).get(x.get("gegen"))
    if not isinstance(G, dict) or "o" not in G: return None
    for y in G.get("oeffnungen", []):
        if y.get("gebaut") and y.get("durchfahrt") and y.get("gegen") == fid:
            p = np.array(G["o"], float) + float(y["u"]) * np.array(G["d"], float)
            return dict(u=float((p - o) @ d), breite=float(y["breite"]), kaempfer=float(y["kaempfer"]), scheitel=float(y["scheitel"]), form=y.get("form"))
    return None


def stirn_urteil(S, dicke):
    """Tiefe der hinteren Stirn-Innenflaeche aus stirn_sweep. Je Referenzfoto: Median der Tiefen seiner sicheren Zellen (>= WAND_MIN_ZELLEN // 2 Zellen
    zaehlen als Foto-Stimme). BELEGT nur, wenn >= MIN_FOTOS Fotos stimmen UND ihre Mediane innerhalb 2 x TOL_M um den Median der Stimmen liegen (Mehrheit/MAD,
    nie Median ueber alle Pixel) UND die sicheren Zellen insgesamt >= WAND_MIN_ZELLEN. stirn_hinten = dicke - Median der Foto-Mediane (Tiefe der Innenflaeche
    ab der Gegenfassade). Sonst ok False + Grund (die Gegenstirn bleibt ANNAHME/ROT mit Fotoauftrag - nie die eigene Stirn spiegeln)."""
    if S is None: return dict(ok=False, grund="kein Sweep (< 3 Fotos hinein)")
    n_ok = int(S["sicher"].sum()); stimmen = {}
    for nm, v in (S.get("je_ref") or {}).items():
        z_ = {tuple(c) for c in v["zelle"]}
        if len(z_) >= WAND_MIN_ZELLEN // 2 and len(v["w"]): stimmen[str(nm)] = dict(w=round(float(np.median(v["w"])), 3), zellen=len(z_), n=len(v["w"]))
    e = dict(sichere_zellen=n_ok, je_foto=stimmen, referenzen=S.get("referenzen"))
    if len(stimmen) < MIN_FOTOS: return dict(e, ok=False, grund=f"nur {len(stimmen)} Fotos sehen die Gegenstirn von innen mit >= {WAND_MIN_ZELLEN // 2} Zellen (< {MIN_FOTOS})")
    if n_ok < WAND_MIN_ZELLEN: return dict(e, ok=False, grund=f"nur {n_ok} sichere Zellen (< {WAND_MIN_ZELLEN})")
    ws = np.array([v["w"] for v in stimmen.values()]); m = float(np.median(ws)); einig = np.abs(ws - m) <= 2 * TOL_M
    if einig.sum() < MIN_FOTOS or einig.sum() < 0.6 * len(ws):
        return dict(e, ok=False, grund=f"Fotos uneinig: Tiefen {', '.join(f'{w:.2f}' for w in sorted(ws))} m (< {MIN_FOTOS} innerhalb {2 * TOL_M:.2f} m)")
    w_ = float(np.median(ws[einig])); sh = round(max(dicke - w_, 0.0), 2)
    return dict(e, ok=True, w=round(w_, 3), w_mad=round(float(np.median(np.abs(ws[einig] - w_))), 3), n_fotos=int(einig.sum()), stirn_hinten=sh)


def laibung_urteil(S, dicke):
    """Je Tiefenzeile w (sichere Zellen >= 2): Median delta -> 'buendig' (|delta| <= TOL_M), 'zurueck' (delta > TOL_M), 'vor' (< -TOL_M).
    RUECKSPRUNG belegt, wenn >= 3 Zeilen 'zurueck' sind, ihre Zellen >= WAND_MIN_ZELLEN und zwischen erster und letzter 'zurueck'-Zeile >= 60 % der
    gemessenen Zeilen 'zurueck' sind: wand = Median delta dieser Zellen, pfeiler_vorn = erste Zeile, pfeiler_hinten = dicke - letzte Zeile.
    BUENDIG belegt, wenn >= 60 % der Zeilen 'buendig' sind. Sonst kein Urteil (ANNAHME bleibt, Grund im Beleg)."""
    ds, ok = S["dstern"], S["sicher"]; zeilen = []
    for i, w in enumerate(S["w"]):
        v = ds[i][ok[i]]
        if len(v) >= 2:
            m = float(np.median(v)); zeilen.append((round(float(w), 2), int(len(v)), round(m, 2), "zurueck" if m > TOL_M else ("vor" if m < -TOL_M else "buendig")))
    n_ok = int(ok.sum())
    if n_ok < WAND_MIN_ZELLEN or len(zeilen) < 3: return dict(ok=False, grund=f"nur {n_ok} sichere Zellen / {len(zeilen)} Zeilen (< {WAND_MIN_ZELLEN} / 3)", zeilen=zeilen)
    zr = [z for z in zeilen if z[3] == "zurueck"]
    # Ruecksprung = die Wand liegt UEBERWIEGEND hinter der Stirnkante: >= die Haelfte aller gemessenen Zeilen, Spanne >= WAND_SPANNE_M. Ein kurzer Fehlgriff
    # (Nullkontrolle Synthetik: 4 von 27 Zeilen an der Ecke Pfeiler/Wand) ist kein Ruecksprung; eine kurze Nische auch nicht (eigenes Bauteil).
    if len(zr) >= 3 and len(zr) >= 0.5 * len(zeilen) and zr[-1][0] - zr[0][0] >= WAND_SPANNE_M:
        w0, w1 = zr[0][0], zr[-1][0]; mitte = [z for z in zeilen if w0 <= z[0] <= w1]
        zell = ok & (S["w"][:, None] >= w0 - 1e-6) & (S["w"][:, None] <= w1 + 1e-6) & (np.nan_to_num(ds, nan=-9) > TOL_M)
        if len(zr) >= 0.6 * len(mitte) and int(zell.sum()) >= WAND_MIN_ZELLEN:
            dv = ds[zell]; dw = float(np.median(dv)); iz = [i for i, z in enumerate(zeilen) if z[3] == "zurueck"]
            # Pfeilertiefe nur, wenn die Wand VOR dem Ruecksprung gemessen ist: nicht-'zurueck'-Zeilen davor (Luecke zwischen zwei Zeilen <= WAND_SPANNE_M; der
            # Wandteil direkt hinter dem Pfeiler ist aus den meisten Standorten verdeckt) mit >= WAND_MIN_ZELLEN / 2 Zellen - sonst beginnt die Sicht nur dort
            # (f00 rechts am Schwabentor: erste Zeilen 6 m tief, 9 Zellen) und die Tiefe ist unbekannt. Wert = erste Ruecksprung-Zeile (OBERE Schranke,
            # konservativ: Kasten beginnt nicht zu frueh), untere Schranke = letzte buendige Zeile (pfeiler_*_min).
            def _pf(i0, nach):
                j = i0 + nach; n_ = 0; w_ = zeilen[i0][0]; wl = None
                while 0 <= j < len(zeilen) and zeilen[j][3] != "zurueck" and abs(zeilen[j][0] - w_) <= WAND_SPANNE_M + 1e-6:
                    n_ += zeilen[j][1]; w_ = zeilen[j][0]; wl = zeilen[j][0] if wl is None else wl; j += nach
                return wl if n_ >= WAND_MIN_ZELLEN / 2 else None
            lv, lh = _pf(iz[0], -1), _pf(iz[-1], 1)
            pv = round(max(w0 - WAND_ZELLE / 2, 0.0), 2) if lv is not None else None
            ph = round(max(dicke - w1 - WAND_ZELLE / 2, 0.0), 2) if lh is not None else None
            return dict(ok=True, art="ruecksprung", wand=round(dw, 3), wand_mad=round(float(np.median(np.abs(dv - dw))), 3), zellen=int(zell.sum()),
                        pfeiler_vorn_min=None if lv is None else round(lv + WAND_ZELLE / 2, 2), pfeiler_hinten_min=None if lh is None else round(max(dicke - lh - WAND_ZELLE / 2, 0.0), 2),
                        pfeiler_vorn=pv, pfeiler_hinten=ph, zeilen=zeilen)
    nb = sum(1 for z in zeilen if z[3] == "buendig")
    if nb >= 0.6 * len(zeilen): return dict(ok=True, art="buendig", wand=0.0, zeilen=zeilen)
    return dict(ok=False, grund="weder Ruecksprung noch buendige Wand ueberwiegt", zeilen=zeilen)


def je_foto(S):
    """Ruecksprung je Referenzfoto des laibung_sweep (P-D 15.12.2026, gepaarte Messung D4: links 0,55 m aus nur 2 Fotos mit Streuung 0,25/0,50 m,
    das Zellen-Urteil zeigte das nicht): je Foto Median/MAD der sicheren Treffer-delta (m) und Zahl der getroffenen Wandzellen. Nur Fotos mit
    >= WAND_MIN_ZELLEN Zellen (gleiches Mass wie das Urteil) -> {name: dict(delta, mad, zellen, n)}. Streuung UEBER Fotos = Streuung dieser Mediane."""
    erg = {}
    for nm, v in (S.get("je_ref") or {}).items():
        dl = np.asarray(v["delta"], float)
        if not len(dl): continue
        iw = np.round((np.asarray(v["w"], float) - S["w"][0]) / WAND_ZELLE).astype(int); iz = np.round((np.asarray(v["z"], float) - S["z"][0]) / WAND_ZELLE).astype(int)
        zellen = len(set(zip(iw.tolist(), iz.tolist())))
        if zellen < WAND_MIN_ZELLEN: continue
        m = float(np.median(dl)); erg[str(nm)] = dict(delta=round(m, 3), mad=round(float(np.median(np.abs(dl - m))), 3), zellen=int(zellen), n=int(len(dl)))
    return erg


def waende_messen(fotos, namen, o, d, n, x, w_wand, dicke, je_seite=None):
    """Beide Innenwaende (laibung_sweep + laibung_urteil). Gemessene Wand als WELT-Linie (punkt an der Stirnebene, richtung = -n), damit die Gegenseite sie in
    ihren eigenen u-Rahmen umrechnen kann (dieselbe physische Wand, zwei Fassadenrahmen).
    je_seite (M1 10.12.2026) = {links|rechts: (fotos, namen)} - eigene Kamerawahl je Wand (kameras_sicht); Kameras, deren Fleck an d* nicht zu den anderen
    passt (kam_ncc < KAMERA_NCC_MIN), fallen in einer zweiten Runde heraus (wie die Decke). Ohne je_seite: alle Seiten mit fotos/namen (bisheriges Verhalten)."""
    hb = x["breite"] / 2; erg = {}
    for name, s in (("links", -1), ("rechts", 1)):
        fs, ns = (je_seite or {}).get(name) or (fotos, namen); weg_n = []
        S = laibung_sweep(fs, o, d, n, x, w_wand, dicke, s, ns)
        if je_seite and name in je_seite:
            weg = [j for j, c in enumerate(S["kam_ncc"]) if c is not None and c < KAMERA_NCC_MIN]
            if weg and len(fs) - len(weg) >= MIN_FOTOS:
                weg_n = [ns[j] for j in weg]; fs = [f for j, f in enumerate(fs) if j not in weg]; ns = [m for j, m in enumerate(ns) if j not in weg]
                S = laibung_sweep(fs, o, d, n, x, w_wand, dicke, s, ns)
        U = laibung_urteil(S, dicke)
        U.update(sichere_zellen=int(S["sicher"].sum()), referenzen=S["referenzen"], je_foto=je_foto(S))
        if je_seite and name in je_seite: U.update(fotos=list(ns), ncc_ausgeschlossen=weg_n)
        if U.get("ok"):
            p = o + (x["u"] + s * (hb + float(U["wand"]))) * d
            U.update(punkt=[round(float(v), 3) for v in p], richtung=[round(float(v), 4) for v in -n],
                     zellen=int(U.get("zellen") or U["sichere_zellen"]),
                     gestalt_quelle=GQ.messung("durchfahrt_innen_fotos", ns, art_innen="laibung_" + U["art"], seite=name, wand=U["wand"]))
        erg[name] = U
    return erg


def _wand_kandidaten(Bs, o, d, x, dicke):
    """Gemessene Innenwaende aller Messungen (eigene + Gegenseite) im u-Rahmen (o, d) dieser Fassade, in halber Torwegtiefe -> {links: [...], rechts: [...]}."""
    k = {"links": [], "rechts": []}
    for herkunft, B_ in Bs:
        for nm, U in ((B_ or {}).get("waende") or {}).items():
            if not (U or {}).get("ok") or "punkt" not in U: continue
            q = np.array(U["punkt"], float) + np.array(U["richtung"], float) * dicke / 2; u = float((q - o) @ d)
            k["links" if u < x["u"] else "rechts"].append(dict(u=u, zellen=int(U.get("zellen") or 0), art=U["art"], herkunft=f"{herkunft}:{nm}",
                                                              pfeiler_vorn=U.get("pfeiler_vorn") if herkunft == "eigen" else U.get("pfeiler_hinten"),
                                                              pfeiler_hinten=U.get("pfeiler_hinten") if herkunft == "eigen" else U.get("pfeiler_vorn"),
                                                              gq=U.get("gestalt_quelle")))
    return k


def waende_eintragen(I, x, B, gegen_B, o, d, decke_vorn_gemessen, decke_hinten_gemessen):
    """Innenwaende in x['innen'] (I) aus der Wand-Messung: je Seite die Messung mit den meisten Zellen; weitere Messungen derselben Wand muessen innerhalb
    2 x TOL_M liegen, sonst Fotos uneinig -> Seite bleibt ANNAHME (Stirnkante). Quellen nicht mitteln. Ruecksprung -> Pfeiler-/Stirntiefe: groesste gemessene
    Tiefe dieses Endes (Decke, Wand links/rechts; konservativ: Kasten beginnt erst hinter dem tiefsten Pfeiler). Nie schmaler als die Stirnkante."""
    K = _wand_kandidaten((("eigen", B), ("gegen", gegen_B)), o, d, x, I["dicke"]); an = []; beleg = {}; sv_k, sh_k = [], []
    for seite in ("links", "rechts"):
        c = sorted(K[seite], key=lambda v: -v["zellen"])
        if not c:
            an.append(f"ANNAHME: Innenwand {seite} = Stirnkante (nicht gemessen)"); beleg[seite] = dict(ok=False, grund="keine Wand-Messung"); continue
        best = c[0]; weit = [v for v in c[1:] if abs(v["u"] - best["u"]) > 2 * TOL_M]
        if weit:
            an.append(f"ANNAHME: Innenwand {seite} = Stirnkante - Fotos uneinig ({best['herkunft']} u {best['u']:+.2f} gegen "
                      + ", ".join(f"{v['herkunft']} {v['u']:+.2f}" for v in weit) + ")")
            beleg[seite] = dict(ok=False, grund="uneinig", kandidaten=[{k_: v[k_] for k_ in ("u", "zellen", "herkunft")} for v in c]); continue
        alt = I["u_links"] if seite == "links" else I["u_rechts"]
        neu = min(alt, best["u"]) if seite == "links" else max(alt, best["u"])
        pv_ = [v["pfeiler_vorn"] for v in c if v["pfeiler_vorn"] is not None]; ph_ = [v["pfeiler_hinten"] for v in c if v["pfeiler_hinten"] is not None]
        if abs(neu - alt) > 1e-6 and not (pv_ and ph_):
            # Pfeiler BEIDER Enden dieser Wand muessen gemessen sein: der Kasten laeuft durch den ganzen Torweg, ein ungemessenes Ende uebernaehme die Pfeilertiefe
            # der anderen Wand (Schwabentor 09.12.: West-Pfeiler Nord ~3 m tief, Ost-Pfeiler 0,75 -> neuer Finder-Fleck fehlt_kante S 0,82 an der Pfeilerecke).
            fehlt_ = " und ".join(nm_ for nm_, l_ in (("vorn", pv_), ("hinten", ph_)) if not l_)
            an.append(f"ANNAHME: Innenwand {seite} = Stirnkante - Ruecksprung {abs(best['u'] - alt):.2f} m gemessen ({best['herkunft']}, {best['zellen']} Zellen), "
                      f"Pfeilertiefe {fehlt_} NICHT gemessen - nicht gebaut")
            beleg[seite] = dict(ok=False, grund=f"Pfeilertiefe {fehlt_} nicht gemessen", ruecksprung_u=round(best["u"], 3), stirnkante=alt,
                                kandidaten=[{k_: v[k_] for k_ in ("u", "zellen", "herkunft", "pfeiler_vorn", "pfeiler_hinten")} for v in c]); continue
        I["u_" + seite] = round(neu, 3); beleg[seite] = dict(ok=True, u=round(neu, 3), stirnkante=alt, art=best["art"], kandidaten=[{k_: v[k_] for k_ in ("u", "zellen", "herkunft")} for v in c],
                                                              gestalt_quelle=best["gq"])
        if abs(neu - alt) > 1e-6:
            for v in c:
                if v["pfeiler_vorn"] is not None: sv_k.append((v["pfeiler_vorn"], f"Wand {seite} {v['herkunft']}"))
                if v["pfeiler_hinten"] is not None: sh_k.append((v["pfeiler_hinten"], f"Wand {seite} {v['herkunft']}"))
        an.append(f"Innenwand {seite}: u {neu:+.2f} (Stirnkante {alt:+.2f}, {best['art']}, {best['zellen']} Zellen, {best['herkunft']}) - Fotomessung laibung_sweep")
        if abs(neu - alt) > 1e-6: an.append(f"ANNAHME: Innenwand {seite} reicht senkrecht bis zur Decke (gemessen nur bis zum Kaempfer)")
    for k_, kand, gem, nm in (("stirn_vorn", sv_k, decke_vorn_gemessen, "vorn"), ("stirn_hinten", sh_k, decke_hinten_gemessen, "hinten")):
        if not kand: continue
        alle = kand + ([(I[k_], "Decke")] if gem else []); t, q = max(alle, key=lambda v: v[0])
        I[k_] = round(float(t), 2); beleg[k_] = dict(wert=I[k_], quelle=q, kandidaten=[(round(float(a), 2), b) for a, b in alle])
        I["annahmen"] = [a for a in I.get("annahmen", []) if not (a.startswith("ANNAHME: Stirntiefe") and nm in a) and not (nm == "vorn" and a.startswith("ANNAHME: Stirntiefe dieser Seite"))]
        an.append(f"Stirntiefe {nm} {I[k_]:.2f} m aus {q} (Kandidaten {', '.join(f'{a:.2f} {b}' for a, b in alle)})")
    I["annahmen"] = [a for a in I.get("annahmen", []) if not a.startswith("ANNAHME: Innenwaende = Stirnkante")] + an
    I["waende"] = beleg
    if any(not v.get("ok") for v in beleg.values() if isinstance(v, dict) and "ok" in v):
        offen_ = "; ".join(f"Innenwand {s_}: {v['grund']}" for s_, v in beleg.items() if isinstance(v, dict) and v.get("ok") is False)
        I["fotoauftrag_waende"] = GQ.fotoauftrag("Innenwand Tordurchfahrt", None, f"{offen_} - im Torweg bzw. vor der Stirn auf der GEGENUEBERLIEGENDEN Seite stehend, "
                                                 "schraeg auf diese Innenwand und die Rueckseite ihres Stirnpfeilers (Pfeilerecke, Ruecksprung, Sockel sichtbar), je Ende 3-5 Fotos")
    return I


def form_urteil(S, x):
    """Zellen bogenhaft / ueber dem Bogen -> dict(ok, art 'flach'|'gewoelbe', decke, stirn_vorn, zeilen, grund)."""
    hb = x["breite"] / 2; a = S["u"] - x["u"]; zb = _bogen_z(x.get("form"), hb, x["kaempfer"], x["scheitel"], a)[:, None]
    zs, ok = S["zstern"], S["sicher"]; bog = ok & (np.abs(zs - zb) <= TOL_M); ueb = ok & (zs > zb + TOL_M)
    n_ok = int(ok.sum()); zeilen = []
    for j, w in enumerate(S["w"]):
        if ok[:, j].sum() >= 3: zeilen.append((round(float(w), 2), int(ok[:, j].sum()), int(bog[:, j].sum()), int(ueb[:, j].sum())))
    if n_ok < MIN_ZELLEN: return dict(ok=False, grund=f"nur {n_ok} sichere Zellen (< {MIN_ZELLEN})", zeilen=zeilen)
    fl = [z for z in zeilen if z[3] > z[2] and z[3] >= 0.5 * z[1]]
    if len(fl) >= 3 and sum(z[3] for z in fl) >= MIN_ZELLEN / 2:
        w0 = fl[0][0]; m = ueb & (S["w"][None, :] >= w0 - 1e-6)
        dk = float(np.median(zs[m])); mad = float(np.median(np.abs(zs[m] - dk)))
        return dict(ok=True, art="flach", decke=round(dk, 3), decke_mad=round(mad, 3), stirn_vorn=round(max(w0 - ZELLE_M / 2, 0.0), 2), zellen_decke=int(m.sum()), zeilen=zeilen)
    if sum(z[2] for z in zeilen) >= 0.6 * n_ok: return dict(ok=True, art="gewoelbe", zeilen=zeilen, grund="Zellen folgen der Bogenlinie durch die gesehene Tiefe")
    return dict(ok=False, grund="weder flache Decke noch Bogenlinie ueberwiegt", zeilen=zeilen)


def bild(S, U, pfad, x):
    zs, ok = S["zstern"], S["sicher"]; z0, z1 = x["kaempfer"], x["scheitel"] + UEBER_M
    v = np.clip((zs - z0) / max(z1 - z0, 1e-6) * 255, 0, 255).astype(np.uint8); c = cv2.applyColorMap(v.T[::-1], cv2.COLORMAP_JET); c[(~ok).T[::-1]] = (40, 40, 40)
    c = cv2.resize(c, (c.shape[1] * 12, c.shape[0] * 12), interpolation=cv2.INTER_NEAREST)
    cv2.putText(c, f"z* je Zelle (u quer, Tiefe nach oben) {z0:.1f}..{z1:.1f} m; {U.get('art') or U.get('grund')}", (5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    cv2.imwrite(pfad, c)


def torweg_dicke(x, oe=None, fid=None, log=print):
    """Gebaeudedicke am Torweg (Stirn bis Gegenstirn, m) - EINE Stelle fuer messen() und eintragen().
    TOR101 (06.12.2026, Lauf main1206c: Durchfahrt Nord+Sued durch einen 3-m-Pfropfen x -3,6..-0,6 geschlossen): vorher stets tiefe_m - 0,6 zurueckgerechnet.
    Das gilt nur fuer Fall b (eine Seite schneidet durch: tiefe_m = Dicke + 0,6). Fall a (beide Stirnen gebaut, seit Paket D die Regel) hat
    tiefe_m = Dicke/2 + 0,05 -> innen.dicke 5,29 statt 11,68 -> Innenkasten je Seite zu kurz. Reihenfolge: Wolken-Beleg (durchfahrt_pruefen) ->
    Feld dicke_m (oeffnungen_bogen.paaren / durchfahrt_pruefen) -> Geometrie der Gegenseite in oe (o-Abstand entlang n) -> tiefe_m - 0,6 nur ohne Gegenseite
    in der Datei (Fall b), sonst laut."""
    d_ = (x.get("beleg_durchfahrt") or {}).get("dicke") or x.get("dicke_m")
    if d_: return float(d_)
    g_ = (oe or {}).get(x.get("gegen")) if x.get("gegen") else None
    if isinstance(g_, dict) and fid in (oe or {}) and all(q in g_ for q in ("o", "n")):
        F_ = oe[fid]; d_ = float(-(np.array(g_["o"], float) - np.array(F_["o"], float)) @ np.array(F_["n"], float))
        if d_ > 0.5: return d_
    if g_ is not None:
        log(f"WARNUNG torweg_dicke {fid}: Gegenseite {x.get('gegen')} ohne Lage - Dicke aus tiefe_m - 0,6 (nur Fall b richtig)")
    return float(x["tiefe_m"]) - 0.6


def messen(od, x, o, d, n, fid, fotos_dir, aus=None, kams=None, oe=None):
    kams = kams if kams is not None else ND.kameras_laden(od, fotos_dir)
    w_wand = max(0.0, -float(x.get("wand_tiefe_m") or 0.0)); dicke = torweg_dicke(x, oe, fid)
    nm_ = kameras_hinein(kams, o, d, n, x, dicke); prf = {}; fotos = []; namen = []
    sicht_je = {s_: kameras_sicht(kams, o, d, n, x, w_wand, dicke, s_) for s_ in (-1, 1)} if KAMERAWAHL_WAND == "sicht" else {}
    _vorladen(kams, list(nm_) + [nm for v in sicht_je.values() for nm in v[0]])     # WER180: alle Fotos dieser Durchfahrt parallel dekodieren
    for nm in nm_:
        K, pf = kams[nm]; g, s = foto_grau(K, pf)
        if g is None: continue
        px_, nb = kamera_pruefen(K, g, s, o, d, n, x, w_wand); prf[nm] = dict(bogenlinie_px=None if px_ is None else round(px_, 1), bogenlinie_punkte=nb)
        fotos.append((K, g, s)); namen.append(nm)
    B = dict(kameras_hinein=len(nm_), kamera_pruefung=prf, kamera_ncc_min=KAMERA_NCC_MIN, quelle="tools/durchfahrt_innen_fotos.py (waagrechter Ebenen-Sweep, Fotos hinein)")
    wo = f"Fassade {fid}, Tordurchfahrt u {x['u']:+.2f}: vom Torweg-Eingang schraeg nach oben in die Durchfahrt (Decke, beide Laibungen, Uebergang Stirnbogen -> Decke)"
    S = None
    for runde in (1, 2):                                                         # Runde 2 ohne Kameras, die mit den anderen nicht uebereinstimmen
        if len(fotos) < MIN_FOTOS: break
        S = decke_sweep(fotos, o, d, n, x, w_wand, dicke, namen)
        for nm, c in zip(namen, S["kam_ncc"]): prf[nm][f"ncc_runde{runde}"] = c
        weg = [j for j, c in enumerate(S["kam_ncc"]) if c is not None and c < KAMERA_NCC_MIN]
        if not weg or runde == 2: break
        for j in weg: prf[namen[j]]["ausgeschlossen"] = True
        fotos = [f for j, f in enumerate(fotos) if j not in weg]; namen = [m for j, m in enumerate(namen) if j not in weg]
    B["fotos"] = namen
    if KAMERAWAHL_WAND == "sicht":                                               # M1 10.12.: je Innenwand die Kameras mit freier Sicht (+ passende hinein)
        je = {}; B["kameras_sicht"] = {}
        for nm_s, s_ in (("links", -1), ("rechts", 1)):
            sicht, Zs = sicht_je[s_]
            fs, ns = list(fotos), list(namen)
            for nm in sicht:
                if nm in ns: continue
                K, pf = kams[nm]; g, sk = foto_grau(K, pf)
                if g is not None: fs.append((K, g, sk)); ns.append(nm)
            je[nm_s] = (fs, ns); B["kameras_sicht"][nm_s] = dict(Zs, gewaehlt=sicht, mit_hinein=len(ns))
        if any(len(v[0]) >= MIN_FOTOS for v in je.values()): B["waende"] = waende_messen(fotos, namen, o, d, n, x, w_wand, dicke, je_seite=je)
    elif len(fotos) >= MIN_FOTOS: B["waende"] = waende_messen(fotos, namen, o, d, n, x, w_wand, dicke)
    gb_ = gegenoeffnung_im_rahmen(oe, fid, x, o, d)                              # P-D 16.12.: Bogenkante der Gegenoeffnung von innen (unabhaengig von Decke/Waenden)
    if gb_ is not None: B["gegen_bogen"] = gegenbogen_messen(kams, o, d, n, x, w_wand, dicke, gb_)
    if S is None or len(fotos) < MIN_FOTOS:
        B.update(ok=False, grund=f"nur {len(fotos)} passende Kameras hinein (von {len(nm_)}; < {MIN_FOTOS})", fotoauftrag=GQ.fotoauftrag("Innenform Tordurchfahrt", fid, wo)); return B
    U = form_urteil(S, x); B.update(U, sichere_zellen=int(S["sicher"].sum()), zellen=int(S["sicher"].size), referenzen=S["referenzen"])
    if aus: os.makedirs(aus, exist_ok=True); np.save(os.path.join(aus, f"durchfahrt_innen_{fid}_roh.npy"), S["roh"]); bild(S, U, os.path.join(aus, f"durchfahrt_innen_{fid}.png"), x); B["bild"] = os.path.join(aus, f"durchfahrt_innen_{fid}.png")
    if not U["ok"]: B["fotoauftrag"] = GQ.fotoauftrag("Innenform Tordurchfahrt", fid, wo)
    else: B["gestalt_quelle"] = GQ.messung("durchfahrt_innen_fotos", namen, art_innen=U["art"], decke=U.get("decke"), stirn_vorn=U.get("stirn_vorn"))
    B["stirn_gegen"] = stirn_gegen_messen(fotos, namen, o, d, n, x, w_wand, dicke, U, oe, fid)
    return B


def stirn_gegen_messen(fotos, namen, o, d, n, x, w_wand, dicke, U, oe, fid):
    """P-D 16.12.2026: Tiefe der GEGEN-Stirn aus den Fotos dieser Seite, die durch den Torweg sehen (stirn_sweep). Nur unter der gemessenen flachen Decke
    abzueglich ihrer Streuung und einer Zelle (Balkenlage: ihre senkrechten Balkenflanken stehen parallel zur Stirn und taeuschen im Sweep eine 'Stirn' vor -
    erste Probe 16.12. fand 1,72 m nur in der Zeile direkt unter der Decke). Ohne flache Decke oder ohne Gegenoeffnung: kein Urteil (Grund)."""
    gb = gegenoeffnung_im_rahmen(oe, fid, x, o, d)
    if gb is None: return dict(ok=False, grund="Gegenseite ohne eigene Durchfahrt")
    if not (U.get("ok") and U.get("art") == "flach"): return dict(ok=False, grund="keine flache Decke gemessen (Obergrenze der Gegenstirn unbekannt)")
    z_hi = float(U["decke"]) - float(U.get("decke_mad") or 0.0) - WAND_ZELLE
    if len(fotos) < MIN_FOTOS: return dict(ok=False, grund=f"nur {len(fotos)} Fotos hinein")
    R = stirn_urteil(stirn_sweep(fotos, o, d, n, x, w_wand, dicke, z_hi, gb, namen), dicke)
    R.update(z_hi=round(z_hi, 3), gegenoeffnung=gb)
    if R.get("ok"): R["gestalt_quelle"] = GQ.messung("durchfahrt_innen_fotos", list(R["je_foto"]), art_innen="stirn_gegen", stirn=R["stirn_hinten"])
    return R


def gegenbogen_kurve(p, form, w, o, d, n, unten=0.0, ds=0.05):
    """Bogenlinie (Kaempferpfosten + Bogen) p = (u, breite, kaempfer, scheitel) in Tiefe w (ab Fassadenebene o nach innen, -n) als Weltpunkte P und
    Nachbarpunkte PN = P + 5 cm quer zur Linie (Normale in der Stirnebene, fuer die Kantenrichtung im Bild)."""
    u, b, k, s = (float(v) for v in p); hb = max(b / 2, 0.2); k = min(k, s - 0.05)
    a = np.linspace(-hb, hb, max(int(np.pi * hb / ds), 20)); zb = _bogen_z(form, hb, k, s, a); zl = np.arange(unten + WAND_Z0, k, ds)
    U = np.r_[np.full(len(zl), -hb), a, np.full(len(zl), hb)]; Z = np.r_[zl, zb, zl[::-1]]
    T = np.gradient(np.c_[U, Z], axis=0); N2 = np.c_[-T[:, 1], T[:, 0]]; N2 /= np.linalg.norm(N2, axis=1, keepdims=True) + 1e-9
    P = np.c_[o[0] + (u + U) * d[0] - w * n[0], o[1] + (u + U) * d[1] - w * n[1], Z]
    return P, P + 0.05 * np.c_[N2[:, 0] * d[0], N2[:, 0] * d[1], N2[:, 1]]


def _gb_sicht(K, P, o, d, n, x, w_wand):
    """Kurvenpunkt durch DIESE Stirnoeffnung sichtbar (Vorder- und Hinterkante der eigenen Stirn, _offen) und vor der Kamera."""
    C = ND.kamera_matrix(K)[5]; ok = _offen(C, P, o, d, n, x, w_wand) & _offen(C, P, o, d, n, x, w_wand + WAND_RUECK_MAX / 2)
    # Torweg-Waende: der Strahl bleibt zwischen Stirnoeffnung und Kurvenpunkt quer innerhalb der Oeffnungsbreite + WAND_RUECK_MAX (gemessener Ruecksprung-
    # Suchbereich der Innenwaende) - sonst zaehlten Kameras schraeg von der Seite, deren Strahl durch die Torweg-Wand liefe (Probe 16.12.: 60-76 Grad)
    wc = -float((C[:2] - o) @ n); wp = -((P[:, :2] - o) @ n); uc = float((C[:2] - o) @ d); up = (P[:, :2] - o) @ d
    for f_ in (0.25, 0.5, 0.75, 0.95):
        ww = max(wc, w_wand) + f_ * (wp - max(wc, w_wand)); lam = (ww - wc) / np.maximum(wp - wc, 1e-6)
        ok &= np.abs(uc + lam * (up - uc) - x["u"]) < x["breite"] / 2 + WAND_RUECK_MAX
    return ok


def gegenbogen_kameras(kams, o, d, n, x, w_wand, dicke, gb):
    """Fotos, die durch DIESE Oeffnung die Gegenoeffnung sehen (>= GB_MIN_PUNKTE Kurvenpunkte der Gegenoeffnung in der Gegenfassade sichtbar), nach
    Aufloesung (px je m am Bogen), je Standort (1 m) und Blickrichtung (2 Grad) nur eines (Serienbilder sind keine unabhaengige Richtung). -> [(name, richtung_grad)]."""
    P0, _ = gegenbogen_kurve((gb["u"], gb["breite"], gb["kaempfer"], gb["scheitel"]), gb.get("form"), dicke, o, d, n, float(x.get("unten", 0.0) or 0.0))
    M = P0.mean(0); L = []
    for nm, (K, pf) in kams.items():
        R, t, f, cx, cy, C = ND.kamera_matrix(K); Wb, Hb = ND.bildgroesse(K)
        if -float((C[:2] - o) @ n) > dicke - STIRN_MAX: continue                     # Kamera hinter der Gegenstirn
        X = P0 @ R.T + t; z = X[:, 2]; uu = f * X[:, 0] / np.maximum(z, 1e-6) + cx; vv = f * X[:, 1] / np.maximum(z, 1e-6) + cy
        ok = (z > 0.5) & (uu > 0) & (uu < Wb) & (vv > 0) & (vv < Hb) & _gb_sicht(K, P0, o, d, n, x, w_wand)
        if ok.sum() < GB_MIN_PUNKTE: continue
        v = M[:2] - C[:2]; L.append((f * BILD_B / Wb / np.linalg.norm(M - C), nm, C, float(np.degrees(np.arctan2(v @ d, v @ -n)))))
    L.sort(key=lambda e: -e[0]); out = []
    for _, nm, C, ri in L:
        if any(np.linalg.norm(C - C2) < 1.0 and abs(ri - r2) < 2.0 for _, C2, r2 in out): continue
        out.append((nm, C, ri))
        if len(out) >= GB_MAX_KAM: break
    return [(nm, round(ri, 1)) for nm, _, ri in out]


def _gb_foto(K, pf):
    g, s = foto_grau(K, pf)
    if g is None: return None
    gb_ = cv2.GaussianBlur(g, (0, 0), 1.5); kn = cv2.Canny(np.clip(g, 0, 255).astype(np.uint8), 50, 150)
    return dict(K=K, s=s, g=gb_, norm=float(np.median(np.abs(gb_[:, 2 * GB_KANTE_PX:] - gb_[:, :-2 * GB_KANTE_PX]))) + 1.0,
                dist=cv2.distanceTransform((kn == 0).astype(np.uint8), cv2.DIST_L2, 3))


def gegenbogen_wert(F, p, form, w, o, d, n, x, w_wand, unten=0.0, kante=False, lage=2):
    """Kantenwert der Bogenlinie in EINEM Foto: Mittel ueber sichtbare Kurvenpunkte des Grauwertsprungs quer zur Linie (+-GB_KANTE_PX, Lage +-2 px),
    geteilt durch den Median-Sprung des Fotos (gedeckelt 4). kante=True: zusaetzlich Median-Abstand (px) zur naechsten Canny-Kante. -> (wert|None, punkte, px)."""
    P, PN = gegenbogen_kurve(p, form, w, o, d, n, unten); K, s, g = F["K"], F["s"], F["g"]
    u, v, z = _projektion(K, s, P); u2, v2, _ = _projektion(K, s, PN); H, W = g.shape
    ok = (z > 0.5) & (u > 1) & (v > 1) & (u < W - 2) & (v < H - 2) & _gb_sicht(K, P, o, d, n, x, w_wand)
    if ok.sum() < GB_MIN_PUNKTE: return None, int(ok.sum()), None
    u, v = u[ok], v[ok]; nx, ny = u2[ok] - u, v2[ok] - v; nn = np.hypot(nx, ny) + 1e-9; nx, ny = nx / nn, ny / nn; best = np.zeros(len(u))
    for dd in range(-lage, lage + 1):                                           # lage: Lagetoleranz px (Sweep 2, Feinschritt 0)
        a = [g[np.clip(np.round(v + (dd + sg) * ny).astype(int), 0, H - 1), np.clip(np.round(u + (dd + sg) * nx).astype(int), 0, W - 1)] for sg in (-GB_KANTE_PX, GB_KANTE_PX)]
        best = np.maximum(best, np.abs(a[0] - a[1]))
    px = float(np.median(F["dist"][np.clip(np.round(v).astype(int), 0, H - 1), np.clip(np.round(u).astype(int), 0, W - 1)])) if kante else None
    return float(np.mean(np.minimum(best / F["norm"], 4.0))), int(len(u)), px


def _gb_abstand_px(F, p, form, w, o, d, n, x, w_wand, unten=0.0):
    """Rueckprojektion Kante-zu-Kante: je sichtbarem Punkt der Bogenlinie p die staerkste Grauwertstufe (+-GB_KANTE_PX) entlang der Bildnormale im
    Suchfenster +-GB_SUCH_PX; Punkte ohne Stufe >= GB_WERT_MIN x Median-Stufe des Fotos zaehlen nicht (keine Kante dort, z. B. Stein vor Stein).
    -> (Median des VORZEICHEN-behafteten Versatzes px bei BILD_B = systematische Verschiebung der Linie gegen die Fotokante, Anteil Punkte mit Kante)
    oder (None, Anteil). Betrag-Median waere bei Fugen/Fasen im Fenster ~ halbes Fenster auch fuer eine richtige Linie (Probe 16.12.: 4-7 px ueberall)."""
    P, PN = gegenbogen_kurve(p, form, w, o, d, n, unten); K, s, g = F["K"], F["s"], F["g"]
    u, v, z = _projektion(K, s, P); u2, v2, _ = _projektion(K, s, PN); H, W = g.shape
    ok = (z > 0.5) & (u > 1) & (v > 1) & (u < W - 2) & (v < H - 2) & _gb_sicht(K, P, o, d, n, x, w_wand)
    if ok.sum() < GB_MIN_PUNKTE: return None, 0.0
    u, v = u[ok], v[ok]; nx, ny = u2[ok] - u, v2[ok] - v; nn = np.hypot(nx, ny) + 1e-9; nx, ny = nx / nn, ny / nn
    ts = np.arange(-GB_SUCH_PX, GB_SUCH_PX + 1); C = np.zeros((len(ts), len(u)))
    for i_, t_ in enumerate(ts):
        a = [g[np.clip(np.round(v + (t_ + sg) * ny).astype(int), 0, H - 1), np.clip(np.round(u + (t_ + sg) * nx).astype(int), 0, W - 1)] for sg in (-GB_KANTE_PX, GB_KANTE_PX)]
        C[i_] = np.abs(a[0] - a[1]) / F["norm"]
    hat = C.max(0) >= GB_WERT_MIN
    if hat.sum() < GB_MIN_PUNKTE // 2: return None, float(hat.mean())
    return float(np.median(ts[C.argmax(0)][hat])), float(hat.mean())


def gegenbogen_messen(kams, o, d, n, x, w_wand, dicke, gb, fotos=None):
    """P-D 16.12.2026 (Befund ERFINDUNG OHNE FOTOBELEG Tordurchfahrt, Foto 153636: am Ende des Torwegs zeigt das Foto die Gegenoeffnung als Rundbogen,
    das Modell einen Kasten mit gerader Oberkante; die Gegenstirn liess sich per Flaechen-Sweep (stirn_sweep) nicht messen - 0 Fotos unter der Balkendecke).
    BOGENKANTE DER GEGENOEFFNUNG VON INNEN aus Fotokanten: Fotos, die durch DIESE Oeffnung den Torweg entlang sehen (gegenbogen_kameras, >= 3, Spreizung
    >= GB_SPREIZUNG_MIN), Kanten-Tiefen-Sweep: je Tiefe w (dicke - STIRN_MAX .. dicke + RAND, GB_DW) und Formfamilie (rund = Halbellipse, spitz = zwei
    Kreisboegen, wie _bogen_z) die Bogenmasse (u, breite, kaempfer, scheitel) mit dem groessten gemeinsamen Kantenwert (gegenbogen_wert) - die Tiefe
    kommt aus der Triangulation selbst (Parallaxe zwischen den Blickrichtungen). Einig = Rueckprojektion Kante-zu-Kante (_gb_abstand_px) <= GB_RUECK_PX
    an >= 50 % der sichtbaren Punkte mit Kante, mittlere Stufe auf der Linie >= GB_WERT_MIN. Ergebnis im u-Rahmen DIESER Fassade, Tiefe w ab ihrer Ebene; stirn_hinten = dicke - w.
    Nur CPU (12 Fotos x ~280 Kurvenpunkte, Sekunden; keine GPU-Last). gb = Gegenoeffnung (gegenoeffnung_im_rahmen) nur als Startwert + Kamerawahl."""
    from scipy.optimize import minimize
    if gb is None: return dict(ok=False, grund="Gegenseite ohne eigene Durchfahrt")
    unten = float(x.get("unten", 0.0) or 0.0)
    wahl = gegenbogen_kameras(kams, o, d, n, x, w_wand, dicke, gb) if fotos is None else fotos
    F = {}
    for nm, ri in wahl:
        K, pf = kams[nm]; f_ = _gb_foto(K, pf)
        if f_ is not None: f_["richtung"] = ri; F[nm] = f_
    R = dict(fotos_gewaehlt=list(F), quelle="durchfahrt_innen_fotos.gegenbogen_messen (Kanten-Tiefen-Sweep der Bogenlinie, Fotos durch diese Oeffnung)")
    if len(F) < MIN_FOTOS: return dict(R, ok=False, grund=f"nur {len(F)} Fotos sehen die Gegenoeffnung (< {MIN_FOTOS})")

    def gesamt(p, form, w, nms, lage=2):
        v = [gegenbogen_wert(F[k], p, form, w, o, d, n, x, w_wand, unten, lage=lage)[0] for k in nms]; v = [a for a in v if a is not None]
        return float(np.mean(v)) if len(v) >= min(MIN_FOTOS, len(nms)) else 0.0
    def fit(st, form, w, nms, it=200, schritt=1.0):
        st = np.asarray(st, float)
        r = minimize(lambda p: -gesamt(p, form, w, nms), st, method="Nelder-Mead",
                     options=dict(xatol=0.005, fatol=1e-4, maxiter=it, initial_simplex=st + schritt * np.vstack([np.zeros(4), np.diag([0.3, 0.4, 0.4, 0.3])])))
        return -float(r.fun), r.x
    p0 = np.array([gb["u"], gb["breite"], gb["kaempfer"], gb["scheitel"]], float); nms = list(F)
    starts = [p0, p0 + [0, 0.6, 0.3, 0.3], p0 + [0, -0.4, 0, -0.2]]
    kurve = {}; best = None
    for form in ("rund", "spitz"):
        prev = None
        for w in np.arange(dicke - STIRN_MAX, dicke + RAND + 1e-9, GB_DW):
            cand = [fit(st, form, w, nms) for st in (starts + ([prev] if prev is not None else []))]
            v, p = max(cand, key=lambda c: c[0]); prev = p; kurve.setdefault(form, []).append((round(float(w), 2), round(v, 3)))
            if best is None or v > best[0]: best = (v, form, float(w), p)
    v, form, w, p = best
    # Feinschritt: Tiefe und Masse gemeinsam (Tiefe und Bogengroesse sind fast parallel - nur die Parallaxe trennt sie; das Raster GB_DW allein liess
    # im synthetischen Test 0,3 m Tiefenfehler stehen)
    r5 = minimize(lambda q: -gesamt(q[:4], form, q[4], nms, lage=0), np.r_[p, w], method="Nelder-Mead",
                  options=dict(xatol=0.003, fatol=1e-5, maxiter=400, initial_simplex=np.r_[p, w] + np.vstack([np.zeros(5), np.diag([0.05, 0.08, 0.08, 0.05, GB_DW])])))
    if -r5.fun >= gesamt(p, form, w, nms, lage=0): p, w = r5.x[:4], float(r5.x[4]); v = gesamt(p, form, w, nms)
    andere ="spitz" if form == "rund" else "rund"; v_and = max(c[1] for c in kurve[andere])
    Pa, _ = gegenbogen_kurve(p, form, w, o, d, n, unten); Pb, _ = gegenbogen_kurve(p, andere, w, o, d, n, unten)
    form_abstand = float(np.max(np.abs(Pa[:, 2] - Pb[:, 2])))                       # gleiche Masse, andere Familie: groesste Hoehenabweichung
    je = {}; einig = []
    for k in nms:
        vk, npk, px = gegenbogen_wert(F[k], p, form, w, o, d, n, x, w_wand, unten, kante=True)
        if vk is None: je[k] = dict(sichtbar=npk, einig=False, grund="Bogen verdeckt"); continue
        rk, ant = _gb_abstand_px(F[k], p, form, w, o, d, n, x, w_wand, unten)      # Rueckprojektion Kante-zu-Kante: gemeinsame Linie gegen die Fotokante
        ok_k = rk is not None and abs(rk) <= GB_RUECK_PX and ant >= 0.5 and vk >= GB_WERT_MIN   # Linie liegt AUF einer Kante, ohne systematischen Versatz
        je[k] = dict(wert=round(vk, 3), sichtbar=npk, rueck_px=None if rk is None else round(rk, 2), anteil_kante=round(ant, 2), canny_px=round(px, 2),
                     richtung=F[k]["richtung"], einig=bool(ok_k))
        if ok_k: einig.append(k)
    ri = [F[k]["richtung"] for k in einig]; spr = (max(ri) - min(ri)) if ri else 0.0
    wk = [c for c in kurve[form] if c[1] >= v - 0.02 * abs(v)]                     # Tiefenbereich im 2-%-Band des Bestwerts (Schaerfe der Triangulation)
    # Familienname wie bauteile.bogen_querschnitt: Halbellipse (_bogen_z 'rund') = 'korb'; 'rund' nur, wenn die Pfeilhoehe die halbe Breite ist (Halbkreis)
    form_bau = "spitz" if form == "spitz" else ("rund" if abs((p[3] - p[2]) - p[1] / 2) <= 0.05 else "korb")
    R.update(form=form_bau, familie_sweep=form, u=round(float(p[0]), 3), breite=round(float(p[1]), 3), kaempfer=round(float(min(p[2], p[3] - 0.05)), 3), scheitel=round(float(p[3]), 3),
             w=round(w, 3), stirn_hinten=round(dicke - w, 3), w_bereich=[min(c[0] for c in wk), max(c[0] for c in wk)], wert=round(v, 3),
             form_wert=dict({form: round(v, 3), andere: round(v_and, 3)}), form_abstand_m=round(form_abstand, 3), je_foto=je, n_fotos=len(einig),
             spreizung_grad=round(spr, 1), rueck_px_median=round(float(np.median([abs(je[k]["rueck_px"]) for k in einig])), 2) if einig else None,
             tiefenkurve={k_: v_ for k_, v_ in kurve.items()}, gegenoeffnung_start=gb)
    if len(einig) < MIN_FOTOS: return dict(R, ok=False, grund=f"nur {len(einig)} von {len(F)} Fotos einig (Kante-zu-Kante <= {GB_RUECK_PX} px an >= 50 % der Punkte)")
    if spr < GB_SPREIZUNG_MIN: return dict(R, ok=False, grund=f"Spreizung der einigen Fotos {spr:.1f} Grad < {GB_SPREIZUNG_MIN} (Tiefe nicht trianguliert)")
    if form_abstand > TOL_M and v - v_and < 0.02 * abs(v):
        return dict(R, ok=False, grund=f"Formfamilie unentschieden ({form} {v:.3f} / {andere} {v_and:.3f}, Abstand {form_abstand:.2f} m > {TOL_M})")
    R["gestalt_quelle"] = GQ.messung("durchfahrt_innen_fotos", einig, art_innen="gegenbogen", form=R["form"], breite=R["breite"], scheitel=R["scheitel"], w=R["w"])
    return dict(R, ok=True)


def gegenbogen_eigen(GB, oG, dG, nG, o, d, n):
    """Gegenbogen-Messung der Gegenseite (GB im Rahmen oG/dG/nG, Tiefe w ab Gegenfassade) in den Rahmen DIESER Fassade (o, d, n) -> dict(u, tiefe ab dieser
    Fassadenebene, form, breite, kaempfer, scheitel). Bogen symmetrisch: Mitte genuegt."""
    P = np.asarray(oG, float) + float(GB["u"]) * np.asarray(dG, float) - float(GB["w"]) * np.asarray(nG, float)
    return dict(form=GB["form"], u=round(float((P - o) @ d), 3), tiefe=round(float(-(P - o) @ n), 3), breite=GB["breite"], kaempfer=GB["kaempfer"], scheitel=GB["scheitel"])


def stirn_quellen(B_eigen, B_gegen, wer="diese Seite", gegen="Gegenseite"):
    """GEMESSENE Tiefen der Stirn einer Seite (B_eigen = Messung von DIESER Seite aus, B_gegen = von der Gegenseite aus), nie gespiegelt (P-D 16.12.2026,
    ERFINDUNG OHNE FOTOBELEG: 'Stirntiefe hinten = vorn' / 'Stirntiefe dieser Seite = Gegenseite'): (1) eigene flache Decke ab stirn_vorn, (2) eigene Innenwand:
    Pfeilertiefe vorn (laibung_sweep, Ruecksprung hinter buendiger Wand belegt), (3) Durchblick von der Gegenseite (stirn_gegen). -> Liste (wert, quelle)."""
    k = []
    B_eigen = B_eigen or {}; B_gegen = B_gegen or {}
    if B_eigen.get("ok") and B_eigen.get("art") == "flach" and B_eigen.get("stirn_vorn") is not None: k.append((float(B_eigen["stirn_vorn"]), f"Decke (Fotos {wer})"))
    for s_, U in (B_eigen.get("waende") or {}).items():
        if (U or {}).get("ok") and U.get("pfeiler_vorn") is not None: k.append((float(U["pfeiler_vorn"]), f"Innenwand {s_} Pfeilertiefe (Fotos {wer})"))
    sg = B_gegen.get("stirn_gegen") or {}
    if sg.get("ok"): k.append((float(sg["stirn_hinten"]), f"Durchblick von {gegen} ({sg.get('n_fotos')} Fotos)"))
    gg = B_gegen.get("gegen_bogen") or {}                                         # P-D 16.12.: Bogenkante dieser Stirn, von der Gegenseite trianguliert
    if gg.get("ok"): k.append((float(gg["stirn_hinten"]), f"Bogenkante Durchblick von {gegen} ({gg.get('n_fotos')} Fotos, {gg.get('spreizung_grad')} Grad)"))
    return k


def eintragen(x, B, gegen_B=None, oe=None, fid=None, w=None, od=None, fd=None):
    """x['innen'] aus der Fotomessung (nur 'flach'); 'gewoelbe' -> innen entfaellt (Prisma), mit gestalt_quelle in x['innen_foto'].
    Die Innenform gehoert zum TORWEG, nicht zur Stirn: ist diese Seite nicht messbar, die Gegenseite aber flach gemessen, uebernimmt sie Decke + gestalt_quelle der
    Gegenseite (sonst schnitte ihr eigenes Prisma das Gewoelbe wieder durch die ganze Tiefe); ihre eigene Stirntiefe ist dann ANNAHME (im Beleg, Generator: ROT)."""
    import form_wahl_lesen as FW; _wd = None                                   # Formwahl (tools/form_wahl_lesen.py): versionierte <od>/wahlen/form_wahl.json bzw. RCPARK_FORM_WAHL ersetzt die Messung
    _w = w if w is not None else FW.wahl_laden(od=od, fd=fd, bauteil="durchfahrt")   # main reicht die Wahl (w) herein; sonst selbst laden (od/fd)
    if _w: B, _wd = FW.durchfahrt_anwenden(B, fid, _w)
    x["innen_foto"] = B
    gf = gegen_B if (gegen_B or {}).get("ok") and gegen_B.get("art") == "flach" else None
    if not B.get("ok") and gf is None: return False
    x.pop("innen", None)
    if B.get("ok") and B["art"] != "flach": return True
    dicke = torweg_dicke(x, oe, fid); hb = x["breite"] / 2
    an = ["ANNAHME: Innenwaende = Stirnkante (Laibungen nicht eigens gemessen)"]
    Q = B if B.get("ok") else gf
    if not B.get("ok"): an.append(f"Decke von der Gegenseite gemessen (diese Seite: {B.get('grund')})")
    # P-D 16.12.2026: Stirntiefe je Ende NUR aus Messungen dieses Endes (stirn_quellen) - vorher 'hinten = vorn' bzw. 'diese Seite = Gegenseite' (gespiegelt).
    # Mehrere Quellen: die tiefste (konservativ wie waende_eintragen: Kasten beginnt erst hinter dem tiefsten Pfeiler). Keine Quelle -> Platzhalter = andere
    # Stirn, ausdruecklich ANNAHME (Register/ROT mit Fotoauftrag), nie still.
    beleg_st = {}; st = {}
    for ende, (Be, Bg, wer, geg) in (("vorn", (B, gegen_B, fid or "diese Seite", x.get("gegen") or "Gegenseite")),
                                     ("hinten", (gegen_B, B, x.get("gegen") or "Gegenseite", fid or "diese Seite"))):
        k = stirn_quellen(Be, Bg, wer, geg); beleg_st[ende] = [(round(a, 2), b) for a, b in k]
        st[ende] = max(k)[0] if k else None
    if st["vorn"] is None and st["hinten"] is None: st["vorn"] = st["hinten"] = Q["stirn_vorn"]                       # nur Fall ohne jede Quelle (kommt mit Q nicht vor)
    for ende, andere in (("vorn", "hinten"), ("hinten", "vorn")):
        if st[ende] is None:
            st[ende] = st[andere]
            an.append(f"ANNAHME: Stirntiefe {ende} NICHT gemessen - Platzhalter = Stirn {andere} {st[andere]:.2f} m (Fotoauftrag: Stirn {ende} von innen, Rueckseite des Stirnbogens)")
        else:
            an.append(f"Stirntiefe {ende} {round(st[ende], 2):.2f} m gemessen: " + ", ".join(f"{a:.2f} {b}" for a, b in beleg_st[ende]))
    sv, sh = round(float(st["vorn"]), 2), round(float(st["hinten"]), 2)
    x["innen"] = dict(decke=Q["decke"], u_links=round(x["u"] - hb, 3), u_rechts=round(x["u"] + hb, 3), stirn_vorn=sv, stirn_hinten=sh,
                      dicke=round(dicke, 3), gestalt_quelle=Q["gestalt_quelle"], annahmen=an, stirn_beleg=beleg_st)
    F_ = (oe or {}).get(fid)
    # P-D 16.12.2026 (Foto 153636: Gegenoeffnung im Foto Rundbogen, Modell Kasten mit gerader Oberkante): die Bogenkante DIESER Stirn von innen, von der
    # Gegenseite trianguliert (gegenbogen_messen), als eigener Querschnitt der Stirn-Innenseite -> bauteile.oeffnungen_aus_json schneidet ihn (gleicher
    # Bogen-Baustein wie die Aussenoeffnung). Nur gemessen (>= 3 einige Fotos, Spreizung); sonst nichts gebaut, Grund + Fotoauftrag im Beleg.
    GB_ = (gegen_B or {}).get("gegen_bogen") or {}; G_ = (oe or {}).get(x.get("gegen"))
    if GB_.get("ok") and isinstance(F_, dict) and isinstance(G_, dict) and "o" in G_:
        sb = gegenbogen_eigen(GB_, G_["o"], G_["d"], G_["n"], np.array(F_["o"], float), np.array(F_["d"], float), np.array(F_["n"], float))
        sb.update(n_fotos=GB_["n_fotos"], spreizung_grad=GB_["spreizung_grad"], rueck_px_median=GB_.get("rueck_px_median"), form_abstand_m=GB_.get("form_abstand_m"),
                  tiefe_bereich=[round(dicke - b_, 2) for b_ in sorted(GB_.get("w_bereich") or [GB_["w"]], reverse=True)], gestalt_quelle=GB_.get("gestalt_quelle"),
                  quelle=f"gegenbogen_messen von {x.get('gegen')}")
        x["innen"]["stirn_vorn_bogen"] = sb
        an.append(f"Bogen der Stirn-Innenseite {sb['form']} b {sb['breite']:.2f} k {sb['kaempfer']:.2f} s {sb['scheitel']:.2f} in Tiefe {sb['tiefe']:.2f} m gemessen "
                  f"({sb['n_fotos']} Fotos von {x.get('gegen')}, {sb['spreizung_grad']} Grad); ANNAHME: Uebergang zur lichten Oeffnung als 45-Grad-Fase (nicht gemessen)")
    elif GB_ and not GB_.get("ok"):
        an.append(f"Bogen der Stirn-Innenseite NICHT gemessen ({GB_.get('grund')}) - Stirn-Innenseite = lichte Oeffnung (ANNAHME); Fotoauftrag: "
                  + GQ.fotoauftrag("Bogen Stirn-Innenseite Tordurchfahrt (durch den Torweg, von der Gegenseite)", fid))
    if isinstance(F_, dict) and "o" in F_ and "d" in F_ and (B.get("waende") or (gegen_B or {}).get("waende")):    # G5 09.12.: Innenwaende gemessen statt Stirnkante
        waende_eintragen(x["innen"], x, B, gegen_B, np.array(F_["o"], float), np.array(F_["d"], float), bool(beleg_st["vorn"]), bool(beleg_st["hinten"]))
    if _wd and "innen" in x: x["innen"].update(u_links=round(float(_wd["links"]), 3), u_rechts=round(float(_wd["rechts"]), 3)); x["innen"]["annahmen"] = list(x["innen"].get("annahmen", [])) + ["Formwahl (Klick): Innenwaende zurueckgesetzt (" + str((B.get("form_wahl") or {}).get("variante")) + ", wahlen/form_wahl.json bzw. RCPARK_FORM_WAHL)"]
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt_dir"); ap.add_argument("oeffnungen"); ap.add_argument("--fotos_dir", required=True)
    ap.add_argument("--aus"); ap.add_argument("--nur")
    a = ap.parse_args(argv); OE = json.load(open(a.oeffnungen)); kams = ND.kameras_laden(a.objekt_dir, a.fotos_dir); erg = {}; n_ok = 0
    for fid, A in OE.items():
        if not isinstance(A, dict) or (a.nur and fid not in a.nur.split(",")): continue
        o, d, n = (np.array(A[q], float) for q in ("o", "d", "n"))
        for i, x in enumerate(A.get("oeffnungen", [])):
            if not (x.get("gebaut") and x.get("durchfahrt")): continue
            B = messen(a.objekt_dir, x, o, d, n, fid, a.fotos_dir, a.aus, kams, oe=OE); erg[(fid, i)] = (x, B)
            print(f"{fid}: {B['kameras_hinein']} Kameras hinein, {len(B['fotos'])} passend; {B.get('art') or 'KEINE Messung'} "
                  + (f"Decke {B.get('decke')} ab Tiefe {B.get('stirn_vorn')}" if B.get("art") == "flach" else (B.get("grund") or ""))
                  + "; Waende " + ", ".join(f"{k_} " + (f"{U['art']} {U['wand']:+.2f} m (Pfeiler {U.get('pfeiler_vorn')}/{U.get('pfeiler_hinten')}, {U.get('zellen')} Zellen)"
                                                         if U.get("ok") else f"KEINE ({U.get('grund')})") for k_, U in (B.get("waende") or {}).items()))
    import form_wahl_lesen as FW; W_FORM = FW.wahl_laden(od=a.objekt_dir, fd=a.fotos_dir) or {}   # versionierte Formwahl (MM83), {} = keine
    for (fid, i), (x, B) in erg.items():
        gB = next((B2 for (f2, _), (x2, B2) in erg.items() if f2 == x.get("gegen")), None)
        n_ok += bool(eintragen(x, B, gB, oe=OE, fid=fid, w=W_FORM))
    json.dump(OE, open(a.oeffnungen, "w"), indent=1, ensure_ascii=False); print("->", a.oeffnungen)
    return 0 if n_ok else 3


if __name__ == "__main__": sys.exit(main())
