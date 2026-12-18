#!/usr/bin/env python3
"""anschlussdach_mass.py <objekt.json> --koerper audit/koerper_auto.json --stl <modell.stl> --aus <audit> [--id rund0] [--max_fotos 24] [--bild]
ANSCHLUSSDACH zwischen dem Dach eines RUNDKOERPERS (Kegel/Haube) und der WAND, an die er stoesst, aus FOTOKANTEN messen (13.12.2026, KET185/KET184,
Abweichungsfinder stein1212 Fleck 4 'fehlt_kante' [0,5 21,3 12,6] S 2,31; Plan F 'Treppenturm-Anschluss').

Warum: Treppentuerme, Rundtuerme und Erker sitzen oft an einer Wand; ihr Kegeldach laeuft dort als kleines Satteldach (First vom Kegel zur Wand, zwei Traufen,
Kehlblech an der Wand) in die Wand. Die Kette baute nur Kegel + Wand (seit 28.11. entfernte lod2_teil_durch_rund den LoD2-Kasten samt Anschluss). Eine Hand-Probe
(12.12., /media/oem/rcdaten/tmp/treppenanschluss_1212: First, Traufen und Wandanschluss von Hand in 11 Fotos gepeilt) senkte den Wandkanten-Abstand in 4 Fotos von
10,2/2,3/6,1/21,1 auf 1,9/1,3/2,9/4,0 px. Diese Stufe macht daraus eine AUTOMATISCHE, generische Messung (gilt fuer jeden Rundkoerper mit Foto-Dach an einer Wand).

Verwandt: tools/rund_aus_umriss.py (liefert den Rundkoerper), tools/zylinder_oeffnung_mass.py (gleiches Muster Messung -> JSON -> bauteile *_spaet),
tools/dach_punkte.py, tools/kantenstufe.py (Fotokanten mit SfM-Kameras); Vorlaeufer: Hand-Probe /media/oem/rcdaten/tmp/treppenanschluss_1212.

Verfahren (Analyse durch Synthese mit Fotokanten, keine Wolke, kein LoD2):
 1. Rundkoerper aus koerper_auto.json (rund_aus_umriss: Achse, Schaft- und Dachprofil aus Foto-Umrissen; nur angenommen + mass_quelle foto_umriss + Dach gueltig).
 2. WAND: Strahlen von der Achse waagrecht rundum (zuerst UEBER der Spitze, sonst in Dachhoehe) gegen das Kettenmodell (Grundkoerper aus Fotokanten); die naechste
    senkrechte, zur Achse gewandte Flaeche = Wand (Fusspunkt W0, Richtung d Achse->Wand, quer e). Keine Wand innerhalb r_traufe + REICH -> rc 3. Ein Anschlussdach
    eines frueheren Laufs im Vormodell wird ausgeblendet (vormodell_ohne_anschluss, Wand als Ebene geschlossen) - sonst pendelt die Stufe.
 3. HYPOTHESEN je Seite s (links/rechts), Formfamilie "Kegeldach zur Wand ausgezogen": First an der Wand z_B, Traufe an der Wand (t = s*w, z_E) im Raum um die
    gemessene Kegeltraufe. Kanten: Wandanschluss (Kehlblech) Traufe->First auf der Wand, Traufkante Wand -> Kegel, First Wand -> Kegel.
    ANNAHME: First in der senkrechten Ebene Achse -> Wand (t = 0); Kanten gerade.
 4. KAMERAWAHL automatisch (Trichter im Log + eingabe_zaehlung): Bilddatei (auch Zusatzfotos), Buendel-Guete nicht 'schlecht', Raum im Bild, Nenn-Dachflaeche
    (zugewandt nur Bericht), eine Nenn-Dachflaeche >= MIN_SICHT nicht vom Modell verdeckt, Raum >= MIN_PX; je 30-Grad-Fach reihum die groessten, Standorte < DOPPEL_M = eine Peilung.
    Stoermaske (foto_stoermaske roh) wo vorhanden; Passung Foto/Modell nur Bericht.
 5. MESSUNG je Foto: Bildgradient QUER zur projizierten Hypothesenkante (|g . n|, je Foto auf sein 95. Perzentil normiert), SUMME (g - BIAS) x Laenge ueber die
    sichtbaren Punkte (nicht im/am Rundkoerper, nicht an Umrisskanten des Modells). Je Foto auf sein Maximum normiert, Mittel ueber die Fotos; Bestwert je
    First-Hoehe: links + rechts + First.
 6. GUARDS (sonst nicht bauen, Grund im JSON): je Seite >= MIN_FOTOS stuetzende Fotos (Bestform unter den obersten 5 % der Hypothesen des Fotos = Peilung),
    Mehrheit der sehenden Fotos, Richtungsspreizung >= MIN_SPREIZ Grad, Einigkeit (mittlerer Rang) >= EINIG, Bestwert nicht am Suchrand.
    GRENZE (13.12., Test LAENGS): die Traufecke gleitet bis ~0,6 m auf der Kehlblechlinie (nur die kurze Traufkante legt sie fest).
 7. RUECKPROJEKTIONS-TOR: je stuetzendem Foto Kantenwert der Bestform gegen dieselbe Form 0,25 m verschoben (4 Richtungen); Anteil 'Bestform schlaegt jede
    Verschiebung' >= TOR_ANTEIL.
Ausgabe: <aus>/anschlussdach.json {gueltig, grund, rund_id, achse, wand{fuss,d,e,abstand}, punkte{B,L,R} (Welt m), querschnitt_wand [[t,z]...], seiten{n_fotos,
gesehen, spreizung, einigkeit}, tor, gestalt_quelle, annahmen, trichter}; Bau: bauteile.anschlussdach_spaet (Vektor-Koerper: Querschnitt an der Wand -> geklemmt an den
Kegel; Unterseite/Eingreifen in die Wand = ANNAHME). Bild <aus>/anschlussdach.jpg mit --bild.
 8. TRAUFSTIRN (16.12.2026 P-B, traufdicke): Profilschnitt an jeder Traufecke - Ober- und Unterkante der Stirn als zwei parallele Fotokanten (>= 3 Fotos einig,
    Spreizung >= MIN_SPREIZ) -> traufprofil {L, R: oberkante_z, unterkante_z, dicke}; der Bau nimmt die Unterkante (sonst Druckmindestmass, Beleg ANNAHME).
    ANSCHLUSSDACH_TRAUFDICKE=0 = rote Probe. Test tools/test_anschlussdach_traufdicke.py.
rc 0 = gemessen + gueltig, rc 3 = kein Rundkoerper/keine Wand/Guard (nichts zu bauen), rc 4 = zu wenig Fotos.
Test: tools/test_anschlussdach.py (synthetisch: Rundkoerper an Wand mit/ohne Anschlussdach im Foto).
"""
import sys, os, json, glob, math, argparse
import numpy as np


class _LazyCv2:
    """cv2 erst beim ersten Zugriff laden: der Generator-Python (~/.venvs/rcpark, numpy 2.x) kann cv2 nicht importieren, braucht aber nur r_koerper/EIN
    (bauteile.anschlussdach_spaet). Die Messung (cv2) laeuft ohnehin im seg-venv. Test tools/test_anschlussdach_spaet_import.py."""
    def __getattr__(self, n):
        import cv2 as _c; return getattr(_c, n)
cv2 = _LazyCv2()

H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

# ---- Schwellen (Grund je Zeile; Register tools/schwellen_register.json) ------------------------------------------------------------------------
SCHRITT = 0.05        # m Rasterschritt der Hypothesen: halbe Kehlblechbreite; feiner bringt bei 1-3 cm/px keine Aufloesung
REICH = 1.5           # m: Wand hoechstens so weit hinter dem Traufkreis - ein Anschlussdach laenger als 1,5 m ist ein eigenes Dach (Satteldach-Stufe)
W_MIN, W_MAX = 0.5, 1.4   # x Traufradius: Traufe an der Wand seitlich (Formfamilie: Traufecke am Kegeltraufring; Hand-Probe 12.12.: 0,85 / 0,99 x r_traufe; synthetisch 0,75-0,79)
TRAUF_BAND = 0.5      # m: Traufe an der Wand hoechstens 0,5 m ueber/unter der gemessenen Kegeltraufe (Hand-Probe: -0,12 / +0,09 m)
FIRST_AB = 0.4        # First an der Wand mind. bei 40 % der Kegeldachhoehe (Hand-Probe: 107 %, synthetisch 88 % / 77 %)
MIN_PX = 40           # px: Hypothesenraum im Foto kleiner -> Kehlblech/Traufe (je ~5 cm) unter 1 px, nicht messbar
MIN_SICHT = 0.5       # Anteil der Pruefpunkte EINER Nenn-Dachflaeche (seit Folgeauftrag 13.12.; vorher Wanddreieck) (Echtdaten 13.12. mit 0,25 probiert: mehr Fotos, aber Traufecke glitt synthetisch weiter auf der Kehlblechlinie) im Nenn-Dachdreieck auf der Wand (ausserhalb des Kegels) nicht vom Modell verdeckt: darunter sieht das Foto die Stelle nicht
ZUGEWANDT = 0.15      # NUR BERICHT (Trichterzeile dach_zugewandt) - Sinus des Blickwinkels auf eine Nenn-Dachflaeche (~9 Grad): flacher/von unten ist die Dachflaeche nicht zu sehen (Kegel davor)
MIN_GUELTIG = 0.5     # Anteil gueltiger (0,35 probiert 13.12.: verdeckte Verlaengerung kostet nichts, Ecke glitt)  Abtastpunkte je Kante, sonst traegt die Kante in diesem Foto nichts bei
MIN_FOTOS = 3         # Formfamilie aus >= 3 Fotos (CLAUDE.md, gestalt_quelle.MIN_FOTOS)
STUETZE = 0.95        # Foto stuetzt die Form (Peilung), wenn sie unter seinen obersten 5 % aller Hypothesen liegt (Zufall: 5 %; 3 von 6 Fotos zufaellig p < 0,3 %)
MIN_SPREIZ = 20.0     # Grad: stuetzende Fotos aus mind. zwei Richtungen, sonst ist die Tiefe der Kante nicht trianguliert (Linie gleitet auf dem Sehstrahl)
EINIG = 0.8           # mittlerer Rang der Bestform ueber die sehenden Fotos >= 0,8 (Zufall 0,5): die Fotos sind sich einig, nicht nur einzelne (Nullkontrolle Test N1)
BIAS = 0.5            # Kantenbeleg zaehlt erst ueber 30 % des 95.-Perzentil-Gradienten des Ausschnitts (Putz/Fugenrauschen liegt darunter, echte Kante ~1)
TOR_VERSATZ = 0.25    # m Verschiebung der Bestform im Tor (5 Rasterschritte, groesser als die Kantenbreite)
TOR_ANTEIL = 0.6      # Anteil stuetzender Fotos, in denen die Bestform jede Verschiebung schlaegt
SPRUNG_M, SPRUNG_REL = 0.15, 0.01   # Tiefensprung im Modell-Tiefenbild = Modellkante (Umriss): > 0,15 m bzw. 1 % der Tiefe (Quaderfugen 4 cm, schraege Waende darunter)
KOERPER_RAND = 0.15  # m: Punkte naeher als 15 cm am Rundkoerper zaehlen nicht (dort liegt dessen Umriss; Traufecke glitt sonst auf den Kegelumriss, Szene A 13.12.)
MASKE_PX = 3          # px (Tiefenbild): Modellkante +-3 px breit - Unschaerfe (Gauss 1 px) + Sobel (1 px) + Kalibrierrest ~1 px
PASSUNG_VERSATZ = 12   # px (Ausschnitt): Gegenprobe der Passung - Modellkanten um 12 px verschoben (mehr als Unschaerfe + Kalibrierrest)
PASSUNG_MIN = 1.15     # Fotokante an Modellkanten mind. 1,15 x so (Echtdaten 13.12.: Fremdfotos 0,73-1,05, Hand-Probenfoto commons_orig2__188 1,20) haeufig wie an den verschobenen: sonst zeigt das Foto die Stelle nicht (verdeckt/falsch kalibriert)
BRETT = 0.10          # m: Traufbrett des Kegeldachs unter der Traufe gehoert zum Rundkoerper (kegeldach_teile baut es MINMM x SCALE = 0,07 m dick; Echtdaten 13.12.: Unterseite z 11,83)
POLY_ANTEILE = (0.25, 0.5, 0.75, 1.0)   # Knoten der Kehllinie als Anteil der Traufbreite (letzter = Traufecke): 3 Stuetzpunkte + Ecke (Auftrag >= 3)
POLY_REICH = 0.6     # m: Hoehenversatz je Knoten gegen die Gerade (Hand-Probe Schwabentor: Kehlblech bis ~0,4 m unter der Sehne)
POLY_RUNDEN = 3      # hoechstens 3 Neuansaetze um die gemessene Traufecke (je +-POLY_REICH)
POLY_MITTEL = True   # Knoten-Abschnitte: MITTLERER Gradient quer zur Kante (ohne BIAS; Szene C 13.12.: mit Summe (g - BIAS) wich die schwach beleuchtete Seite auf die Kegelkante aus)
MODELLKANTE_DECKT = True  # Modellkante parallel zur Hypothesenkante deckt sie (nicht ausblenden). AN: ohne sie ist Szene P1 (Kehlblech auf dem Kegelumriss) rot (linke Seite 0 Fotos). Offen: echt11 West-Ecke der Geraden 1,57 -> 1,07 schlechter, Ost unveraendert; echt gesamt AN wie AUS ungueltig
PARALLEL_GRAD = 20.0 # Grad: Modellkante gilt als parallel zur Hypothesenkante (ANNAHME, Winkelraster der Kanten)
POLY_E_LAENGS = 0.6  # m: Traufecke laengs der Verlaengerung des letzten Abschnitts +-0,6 um die Ecke der Kette (bekannte Laengs-Grenze LAENGS 0,65)
POLY_E_TOL = 0.3     # m: Foto stuetzt die Ecke, wenn sein Maximum laengs <= 0,3 m daneben liegt (ANNAHME: laengs schwach bestimmt, halbe LAENGS)
POLY_TOL = 0.10      # m: Foto stuetzt einen Knoten, wenn sein eigenes Maximum hoechstens 2 Rasterschritte daneben liegt
FACH_GRAD = 30.0     # Grad: Richtungsfach der Kamerawahl (Azimut x Hoehenwinkel), reihum je Fach ein Foto
DOPPEL_M = 2.0        # m: zwei Fotos mit Standorten naeher als 2 m sind eine Peilung (Videofahrt/Serie), nicht zwei (Richtungsspreizung bei 15-20 m Abstand < 7 Grad)
EIN = 0.30          # m Eingreifen in die Wand (ANNAHME, Bau): verdeckte Kontaktflaeche, nur zur Vereinigung; kleiner als jede Wanddicke am Turm
DICKE_MIN, DICKE_MAX, DICKE_SCHRITT = 0.04, 0.50, 0.01   # m Suchraum Traufstirn (Dachhaut an der Traufe, 16.12.2026 P-B): Blech/Schiefer ab 4 cm, Sparren+Schalung+Deckung bis 0,5 m; Schritt 1 cm
DICKE_PX = 3.0        # px: Unterkanten-Hypothese mind. 3 px unter der Traufkante im Ausschnitt (darunter misst man die Unschaerfe der Traufkante selbst, Gauss 1 px + Sobel)
DICKE_KONTRAST = 1.3  # Foto stuetzt eine Stirn, wenn sein bestes h mind. 1,3 x den Median seines Profils hat (flaches Profil = keine zweite Kante = Wand/Himmel)
DICKE_TOL = 0.03      # m: Foto stimmt der Mehrheit zu, wenn sein bestes h <= 3 cm vom Median der stuetzenden Fotos liegt (3 Rasterschritte)
AUFLOESUNG = 500      # px laengste Seite des Fotoausschnitts (Ausschnitt etwas groesser als der Hypothesenraum)
N_KANTE = 12          # Abtastpunkte je Kante


def rund_kandidaten(K, rid=None):
    hs = K["haufen"].values() if isinstance(K.get("haufen"), dict) else K.get("haufen") or []
    return [h for h in hs if h.get("form") == "rund" and h.get("kreis") and h.get("mass_quelle") == "foto_umriss" and h.get("angenommen") is not False
            and (h.get("dach") or {}).get("gueltig") and (rid is None or h.get("id") == rid)]


def r_koerper(H):
    """Radius des Rundkoerpers als Funktion von z (Schaftprofil unter der Traufe, Dachprofil darueber, 0 ueber der Spitze)."""
    D = H["dach"]; zt, zs = float(D["z_traufe"]), float(D["z_spitze"])
    PD = np.array(D.get("profil") or [[zt, D["r_traufe"]], [zs, 0.0]], float)
    PS = np.array([[float(p[0]), float(p[1])] for p in (H.get("profil") or []) if float(p[0]) < zt] or [[0.0, float(H["kreis"]["r"])]], float)
    def r(z):
        z = np.asarray(z, float)
        rs = np.interp(z, PS[:, 0], PS[:, 1]); rs = np.where(z >= zt - BRETT, np.maximum(rs, float(PD[0, 1])), rs)          # Traufbrett unter der Traufe (bauteile.kegeldach_teile, Druckmass 7 cm)
        return np.where(z >= zt, np.interp(z, PD[:, 0], PD[:, 1], right=0.0), rs)
    return r


def wand_suchen(mm, x, y, H, rk_):
    """Wand = naechste senkrechte, zur Achse gewandte Modellflaeche ausserhalb des Rundkoerpers. Strahlen von der Achse rundum, ZUERST ueber dem Dach (Spitze + 0,6 /
    + 1,2 m: dort steht die Wand, an die ein Anschlussdach stoesst, frei - auch wenn das Vormodell schon ein Anschlussdach traegt), sonst zwischen Traufe und Spitze."""
    D = H["dach"]; zt, zs, rt = float(D["z_traufe"]), float(D["z_spitze"]), float(D["r_traufe"])
    az = np.radians(np.arange(0, 360, 1.0)); best = None
    nf = np.asarray(mm.face_normals, float)
    for z in (zs + 0.6, zs + 1.2, zt + 0.3 * (zs - zt), zt + 0.5 * (zs - zt), zt + 0.7 * (zs - zt)):
        O = np.tile([x, y, z], (len(az), 1)); Dv = np.c_[np.cos(az), np.sin(az), np.zeros_like(az)]
        loc, ir, it = mm.ray.intersects_location(O, Dv, multiple_hits=True)
        if not len(loc): continue
        n_ = nf[it]; nxy = np.linalg.norm(n_[:, :2], axis=1) + 1e-9
        dist = np.linalg.norm(loc[:, :2] - [x, y], axis=1)
        ok = (dist > float(rk_(z)) + 0.05) & (np.abs(n_[:, 2]) < 0.5) & ((n_[:, :2] * Dv[ir, :2]).sum(1) / nxy < -0.3)   # senkrecht, zur Achse gewandt
        for i in np.unique(ir[ok]):
            m = ok & (ir == i); j = np.argmin(np.where(m, dist, np.inf))
            if dist[j] <= rt + REICH and (best is None or dist[j] < best[0]): best = (float(dist[j]), i, int(it[j]), z)
        if best is not None and z > zs: break                                                     # Wand ueber dem Dach gefunden
    if best is None: return None
    dist, i, tri, z = best; n = np.asarray(mm.face_normals[tri], float); n2 = n[:2] / max(np.linalg.norm(n[:2]), 1e-9)
    d = -n2 if np.dot(-n2, [math.cos(az[i]), math.sin(az[i])]) > 0 else np.array([math.cos(az[i]), math.sin(az[i])])   # d zeigt von der Achse zur Wand (Wandnormale nach innen)
    Dw = float(np.dot(np.array([math.cos(az[i]), math.sin(az[i])]) * dist, d))                                       # senkrechter Abstand Achse -> Wandebene
    return dict(d=d.tolist(), e=[-float(d[1]), float(d[0])], abstand=round(Dw, 4), fuss=[float(x + d[0] * Dw), float(y + d[1] * Dw)], z_strahl=round(z, 3))


def vormodell_ohne_anschluss(mm, geo, rk_, zt, zs, rt):
    """Messung unabhaengig vom Vormodell (Klasse 'Stufe misst ihr eigenes Vormodell', rund_aus_umriss 23.11.): traegt das Modell schon ein Anschlussdach (frueherer Lauf),
    verdeckte es Kehlblech/Traufe und die Stufe baute im naechsten Lauf nichts (Pendeln). Dreiecke vor der Wand (> 6 cm Richtung Achse) im Hypothesenraum und
    ausserhalb des Rundkoerpers werden ausgeblendet; die Wand dahinter wird als Ebene (Rechteck) geschlossen, damit kein Tiefensprung eine Scheinkante macht.
    -> (Netz, Zahl ausgeblendeter Dreiecke)."""
    import trimesh
    W0, d, e, Dw, ax = geo["W0"], geo["d"], geo["e"], geo["D"], geo["ax"]
    c = np.asarray(mm.triangles).reshape(-1, 3); rel = c - W0; q = -(rel @ d); t = rel @ e                 # alle drei Ecken im Raum (auf/vor der Wand), Schwerpunkt > 6 cm vor der Wand
    weg = ((q > -0.02) & (q < Dw + 0.1) & (np.abs(t) <= W_MAX * rt + 0.2) & (c[:, 2] >= zt - 1.1) & (c[:, 2] <= zs + 0.6)
           & (np.hypot(c[:, 0] - ax[0], c[:, 1] - ax[1]) > rk_(c[:, 2]) - 0.05)).reshape(-1, 3).all(1)                # Ecken auf/ausserhalb des Rundkoerpers
    m_ = np.asarray(mm.triangles_center)
    weg &= (q.reshape(-1, 3).mean(1) > 0.06) & (np.hypot(m_[:, 0] - ax[0], m_[:, 1] - ax[1]) > rk_(m_[:, 2]) + 0.03)   # Schwerpunkt vor der Wand, ausserhalb des Kegels
    if not weg.any(): return mm, 0
    m2 = mm.copy(); m2.update_faces(~weg); m2.remove_unreferenced_vertices()
    tw, zw = W_MAX * rt + 0.3, (zt - 1.2, zs + 0.7); nz = np.array([0, 0, 1.0])
    V = [W0 + a_ * tw * e + z_ * nz for a_ in (-1, 1) for z_ in zw]
    wand = trimesh.Trimesh(np.array(V), [[0, 1, 3], [0, 3, 2]], process=False)
    return trimesh.util.concatenate([m2, wand]), int(weg.sum())


def projektion(K, lochkamera=False):
    """-> R, t, pr(X) = (u, v, z_kamera). Standard: VERZEICHNETE Originalbildkoordinaten (k1) - fuer Zugriffe aufs Foto. lochkamera=True: ohne Verzeichnung -
    fuer Zugriffe auf das Tiefenbild aus render_kern.dreiecke_rastern (Lochkamera). Gegenprobe Codex 13.12. (codex-s0a-1213): mit verzeichneten Koordinaten im
    Tiefenbild bis 4,29 Rasterpixel Versatz, 5 von 12 Sichtentscheidungen in commons_orig2__188 falsch."""
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; t = np.array(K["t"], float); k1 = 0.0 if lochkamera else float(K.get("k1") or 0.0)
    def pr(X):
        p = X @ R.T + t; zc = np.maximum(p[..., 2], 1e-6); xx = p[..., 0] / zc; yy = p[..., 1] / zc; f_ = 1 + k1 * (xx * xx + yy * yy)
        return K["f_px"] * xx * f_ + K["cx"], K["f_px"] * yy * f_ + K["cy"], p[..., 2]
    return R, t, pr


class Foto:
    """Ein kalibriertes Foto: Tiefenbild des Modells (Verdeckung) + normierter Gradient im Ausschnitt um den Hypothesenraum."""
    def __init__(self, name, K, pfad, mm, rk, roi):
        self.name, self.K, self.maske_pfad, self.nutzen = name, K, None, None; self.R, self.t, self.pr = projektion(K); self.pr0 = projektion(K, lochkamera=True)[2]; self.k1 = float(K.get("k1") or 0.0); W, Hh = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]; self.W, self.H = float(W), float(Hh)
        s = min(1.0, 1600.0 / max(self.W, self.H)); self.s = s
        self.tiefe = np.asarray(rk.dreiecke_rastern(mm, self.R, self.t, K["f_px"] * s, K["cx"] * s, K["cy"] * s, int(self.W * s), int(self.H * s), nur_tiefe=True)[0])
        # Kanten, die das MODELL schon erklaert (Tiefensprung = Umriss eines Koerpers vor einem anderen, z. B. Kegeltraufe vor der Wand): Abtastpunkte dort zaehlen
        # weder fuer noch gegen eine Hypothese (Szene B 13.12.: Traufecke sitzt auf dem Kegeltraufring, dessen Umriss bestrafte sonst die richtige Ecke)
        t_ = np.where(np.isfinite(self.tiefe) & (self.tiefe > 0), self.tiefe, 1e6).astype(np.float32); sp = np.zeros(t_.shape, bool)
        for dy, dx in ((0, 1), (1, 0)):
            a_, b_ = t_[:t_.shape[0] - dy, :t_.shape[1] - dx], t_[dy:, dx:]; j_ = np.abs(a_ - b_) > np.maximum(SPRUNG_M, SPRUNG_REL * np.minimum(a_, b_))
            sp[:t_.shape[0] - dy, :t_.shape[1] - dx] |= j_; sp[dy:, dx:] |= j_
        self.modellkante = cv2.dilate(sp.astype(np.uint8), np.ones((2 * MASKE_PX + 1,) * 2, np.uint8)) > 0; self.sprung = sp; self.passung = None
        u, v, zc = self.pr(roi); self.roi_ok = (zc > 0.5) & (u >= 0) & (u < self.W) & (v >= 0) & (v < self.H)
        self.pfad = pfad; self.roi = roi; self.sicht = float(self.sichtbar(roi).mean()) if len(roi) else 0.0
        uu, vv = u[self.roi_ok], v[self.roi_ok]; self.groesse = float(max(np.ptp(uu), np.ptp(vv))) if len(uu) > 1 else 0.0
        self.C = (-self.R.T @ self.t)

    def raster_idx(self, X):
        """Pixel im Tiefenbild/Modellkanten-Raster (Lochkamera, Massstab s) - nie mit verzeichneten Fotokoordinaten (siehe projektion)."""
        u, v, zc = self.pr0(X)
        return np.clip((u * self.s).astype(int), 0, self.tiefe.shape[1] - 1), np.clip((v * self.s).astype(int), 0, self.tiefe.shape[0] - 1), zc

    def verzeichnen(self, u0, v0):
        """Lochkamera-Pixel (Originalgroesse) -> verzeichnete Fotokoordinaten (k1, wie projektion)."""
        K = self.K; xx = (u0 - K["cx"]) / K["f_px"]; yy = (v0 - K["cy"]) / K["f_px"]; f_ = 1 + self.k1 * (xx * xx + yy * yy)
        return K["f_px"] * xx * f_ + K["cx"], K["f_px"] * yy * f_ + K["cy"]

    def sichtbar(self, X, tol=0.15):
        u, v, zc = self.pr(X); ok = (zc > 0.5) & (u >= 0) & (u < self.W - 1) & (v >= 0) & (v < self.H - 1)   # im FOTO (verzeichnet)
        ui, vi, _ = self.raster_idx(X)
        d = self.tiefe[vi, ui]; return ok & ((zc <= d + tol) | ~np.isfinite(d) | (d <= 0))

    def an_modellkante(self, X, nx=None, ny=None):
        """Abtastpunkt an einer Umrisskante des Modells (Tiefensprung). Mit Bildnormale (nx, ny) der Hypothesenkante: eine Modellkante, die PARALLEL zur
        Hypothesenkante laeuft (Tiefengradient innerhalb PARALLEL_GRAD zur Normale), DECKT sie und zaehlt NICHT als Ausblendung (Folgeauftrag 13.12.: am
        Schwabentor liegt die Ost-Kehllinie im Foto genau auf dem Kegelumriss des Modells ohne Anschlussdach - ausgeblendet sah sie kein Foto)."""
        ui, vi, _ = self.raster_idx(X); m = self.modellkante[vi, ui]
        if nx is None or not m.any(): return m
        # Richtung der Modellkante aus dem STRUKTURTENSOR der Sprungpixel (13.12.: Differenzen des Tiefenbilds saettigen an der Stufe -> immer ~45 Grad)
        if getattr(self, "_ori", None) is None:
            S_ = cv2.GaussianBlur(self.sprung.astype(np.float32), (0, 0), 1.5); ix = cv2.Sobel(S_, cv2.CV_32F, 1, 0, ksize=3); iy = cv2.Sobel(S_, cv2.CV_32F, 0, 1, ksize=3)
            jxx = cv2.GaussianBlur(ix * ix, (0, 0), 4.0); jyy = cv2.GaussianBlur(iy * iy, (0, 0), 4.0); jxy = cv2.GaussianBlur(ix * iy, (0, 0), 4.0)
            self._ori = (0.5 * np.arctan2(2 * jxy, jxx - jyy)).astype(np.float16)                    # Winkel der Kanten-NORMALE
        ph = self._ori[vi, ui].astype(np.float32)
        par = np.abs(np.cos(ph) * nx + np.sin(ph) * ny) >= math.cos(math.radians(PARALLEL_GRAD))
        return m & ~par

    def laden(self):
        im = cv2.imread(self.pfad, cv2.IMREAD_GRAYSCALE)
        if im is None: return False
        sz = np.array([im.shape[1] / self.W, im.shape[0] / self.H]); u, v, _ = self.pr(self.roi); u, v = u[self.roi_ok] * sz[0], v[self.roi_ok] * sz[1]
        m = 0.15 * max(np.ptp(u), np.ptp(v)) + 10; lo = np.maximum([0, 0], [u.min() - m, v.min() - m]).astype(int); hi = np.minimum(im.shape[::-1], [u.max() + m, v.max() + m]).astype(int)
        if (hi - lo).min() < 8: return False
        c = im[lo[1]:hi[1], lo[0]:hi[0]].astype(np.float32); f = min(1.0, AUFLOESUNG / max(c.shape)); c = cv2.resize(c, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else c
        c = cv2.GaussianBlur(c, (0, 0), 1.0); gx = cv2.Sobel(c, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(c, cv2.CV_32F, 0, 1, ksize=3)
        sk = float(np.percentile(np.hypot(gx, gy), 95)) + 1e-6; self.gx, self.gy = gx / sk, gy / sk; self.nutzen = None
        mp_ = getattr(self, "maske_pfad", None)
        if mp_:                                                                                         # Stoermaske (foto_stoermaske roh, 255 = benutzen): Menschen/Schilder/Pflanzen zaehlen nicht
            mk = cv2.imread(mp_, cv2.IMREAD_GRAYSCALE)
            if mk is not None and mk.shape == im.shape:
                mk = mk[lo[1]:hi[1], lo[0]:hi[0]]; self.nutzen = (cv2.resize(mk, (gx.shape[1], gx.shape[0]), interpolation=cv2.INTER_NEAREST) > 127)
        self.abb = lambda uu, vv: ((uu * sz[0] - lo[0]) * f, (vv * sz[1] - lo[1]) * f)
        # PASSUNG FOTO <-> MODELL (Echtdaten 13.12.: gewaehlte Fotos zeigten Baum, Nachbarhaus, Passanten statt des Turms - frei laut Modell, verdeckt in echt):
        # Fotokante an den Umrisskanten des Modells im Ausschnitt gegen dieselben Kanten um PASSUNG_VERSATZ px verschoben. Zu wenige Modellkanten -> keine Pruefung.
        vy, vx = np.nonzero(self.sprung); uu, vv = self.abb(*self.verzeichnen(vx / self.s, vy / self.s)); hh, ww = gx.shape
        gm = cv2.dilate(np.hypot(self.gx, self.gy), np.ones((5, 5), np.uint8))
        def anteil(du, dv):
            a_, b_ = np.round(uu + du).astype(int), np.round(vv + dv).astype(int); k_ = (a_ >= 0) & (a_ < ww) & (b_ >= 0) & (b_ < hh)
            return (float((gm[b_[k_], a_[k_]] > BIAS).mean()) if k_.sum() >= 20 else None), int(k_.sum())
        p0, n0 = anteil(0, 0)
        if p0 is not None:
            ps = [x for x in (anteil(PASSUNG_VERSATZ, PASSUNG_VERSATZ)[0], anteil(-PASSUNG_VERSATZ, -PASSUNG_VERSATZ)[0], anteil(PASSUNG_VERSATZ, -PASSUNG_VERSATZ)[0]) if x is not None]
            self.passung = round(p0 / max(np.mean(ps) if ps else 0.0, 0.05), 3)
            if self.passung < PASSUNG_MIN: self.passung_schwach = True        # nur Bericht: Hand-Probenfotos (IMG_20261128_113714/731) lagen bei 0,6-1,0 - als Filter verwarf es gute Fotos
        return True

    def kante(self, A, B, innen, n=N_KANTE, summe=False):
        """Mittlerer Gradient quer zur Kante A->B (Arrays (..., 3)), nur sichtbare Punkte ausserhalb des Rundkoerpers. -> Array (...) mit NaN, wo < MIN_GUELTIG.
        summe=True: Kantenbeleg in m = Summe (g - BIAS) x Abtastlaenge ueber die gueltigen Punkte (laengere Kante auf echter Kante gewinnt, Verlaengerung ins Leere verliert;
        mit dem Mittel gleitet ein Endpunkt auf der Kante, Szene B 13.12.)."""
        a = np.linspace(0.05, 0.95, n)[:, None]; sh = A.shape[:-1]
        X = A.reshape(-1, 1, 3) * (1 - a) + B.reshape(-1, 1, 3) * a                                   # (N, n, 3)
        ua, va, _ = self.pr(A.reshape(-1, 3)); ub, vb, _ = self.pr(B.reshape(-1, 3)); ua, va = self.abb(ua, va); ub, vb = self.abb(ub, vb)
        nx, ny = -(vb - va), (ub - ua); nn = np.hypot(nx, ny) + 1e-9; nx, ny = nx / nn, ny / nn
        Xf = X.reshape(-1, 3); u, v, _ = self.pr(Xf); u, v = self.abb(u, v); hh, ww = self.gx.shape
        ok = self.sichtbar(Xf) & ~innen(Xf) & ~self.an_modellkante(Xf, *((np.repeat(nx, n), np.repeat(ny, n)) if MODELLKANTE_DECKT else (None, None))) & (u >= 0) & (u < ww - 1) & (v >= 0) & (v < hh - 1)
        ui = np.clip(np.round(u).astype(int), 0, ww - 1); vi = np.clip(np.round(v).astype(int), 0, hh - 1)
        if self.nutzen is not None: ok &= self.nutzen[vi, ui]
        g = np.abs(self.gx[vi, ui].reshape(-1, n) * nx[:, None] + self.gy[vi, ui].reshape(-1, n) * ny[:, None]); ok = ok.reshape(-1, n)
        cnt = ok.sum(1)
        if summe: val = np.where(ok, g - BIAS, 0).sum(1) * np.linalg.norm((B - A).reshape(-1, 3), axis=1) / n
        else: val = np.where(ok, g, 0).sum(1) / np.maximum(cnt, 1)
        return np.where(cnt >= MIN_GUELTIG * n, val, np.nan).reshape(sh)


def kehle_polylinie(fotos, P, innen, q_ende, mx, s_, zb, w, ze):
    """KEHLLINIE (Wandanschluss) einer Seite als POLYLINIE First B (t 0, zb) -> Knoten bei t = s*w*POLY_ANTEILE (letzter = Traufecke E): je Knoten Hoehenversatz dz
    gegen die Gerade B->E (+-POLY_REICH, Raster SCHRITT). Beleg = Summe (g - BIAS) x Laenge je Abschnitt (wie die Gerade), je Foto mit seinem Maximum der Geraden
    normiert, Mittel ueber die sehenden Fotos (< MIN_FOTOS sehende: -1); Traufkante an E wie bei der Geraden (>= 0). Bestkette per dynamischer Programmierung.
    JEDER KNOTEN gilt nur, wenn er aus Fotokanten trianguliert ist: Foto stuetzt den Knoten, wenn sein eigenes Profil (Nachbarknoten fest) sein Maximum
    <= POLY_TOL neben dem gewaehlten dz hat; >= MIN_FOTOS Stuetzen, Mehrheit der sehenden, raeumliche Spreizung >= MIN_SPREIZ, dz nicht am Suchrand.
    Folgeauftrag 13.12.2026 (Kehlblech Schwabentor geschweift: gerade Kehllinie fand in keinem Foto Stuetze)."""
    dz = np.arange(-POLY_REICH, POLY_REICH + 1e-9, SCHRITT); fr = np.asarray(POLY_ANTEILE, float); nk = len(fr)
    tk = s_ * w * fr; zk = zb + fr * (ze - zb)
    # Zustaende je Knoten: alle Knoten SENKRECHT (dz, t fest), auch die Traufecke E (ihre Breite kommt aus der Geraden; laengs ist die Ecke nur auf LAENGS
    # bestimmt). 13.12. probiert und verworfen: E in dz x dw (+-0,3: Szene B Ecke wanderte nach aussen; +-0,1: Seiten kippten zwischen gueltig/ungueltig),
    # E quer zur Sehne (Szene C: Ecke glitt an den Suchrand).
    DZ = [dz] * nk; DW = [np.zeros_like(dz)] * nk
    TT = [np.full_like(DZ[k], tk[k]) + s_ * DW[k] for k in range(nk)]; ZZ = [zk[k] + DZ[k] for k in range(nk)]
    Kn = lambda k: P(TT[k], ZZ[k], np.full_like(DZ[k], 0.02))
    n_ = [len(x) for x in DZ]
    BB = P(np.zeros(n_[0]), np.full(n_[0], zb), np.full(n_[0], 0.02))
    Ae = P(TT[-1], ZZ[-1], np.zeros(n_[-1])); Be = P(TT[-1], ZZ[-1], q_ende(np.abs(TT[-1]), ZZ[-1]))
    def kt(A_, B_, m_):
        return F.kante(A_, B_, innen) if POLY_MITTEL else F.kante(A_, B_, innen, summe=True) / m_
    seg = [[] for _ in range(nk)]; trf = []
    for F, m_ in zip(fotos, mx):
        if not np.isfinite(m_):
            for k in range(nk): seg[k].append(np.full((n_[0],) if k == 0 else (n_[k - 1], n_[k]), np.nan))
            trf.append(np.full(n_[-1], np.nan)); continue
        seg[0].append(kt(BB, Kn(0), m_))
        for k in range(1, nk):
            A_ = np.ascontiguousarray(np.broadcast_to(Kn(k - 1)[:, None, :], (n_[k - 1], n_[k], 3))); B_ = np.ascontiguousarray(np.broadcast_to(Kn(k)[None, :, :], (n_[k - 1], n_[k], 3)))
            seg[k].append(kt(A_, B_, m_))
        trf.append(np.maximum(F.kante(Ae, Be, innen, summe=True) / m_, 0.0))                   # (Mittel-Mass hier probiert 13.12.: S2/V1 schlechter)
    seg = [np.stack(x) for x in seg]; trf = np.stack(trf)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        def mittel(X):
            n = np.isfinite(X).sum(0); return np.where(n >= MIN_FOTOS, np.nanmean(X, 0), -1.0)
        G = [mittel(x) for x in seg]; TU = np.nan_to_num(np.nanmean(trf, 0), nan=0.0)
    V = G[0].copy(); zur = []
    for k in range(1, nk):
        M_ = V[:, None] + G[k]; zur.append(np.argmax(M_, 0)); V = M_.max(0)
    V = V + TU; wahl = [int(np.argmax(V))]
    for k in range(nk - 2, -1, -1): wahl.insert(0, int(zur[k][wahl[0]]))
    knoten = []; grund = []
    for k in range(nk - 1):                                                                            # Zwischenknoten (Traufecke E unten eigens)
        a_ = wahl[k]
        prof = (seg[0] if k == 0 else seg[k][:, wahl[k - 1], :]) + (seg[k + 1][:, :, wahl[k + 1]] if k + 1 < nk else np.nan_to_num(trf, nan=0.0))
        ges = np.isfinite(prof[:, a_]); stz = np.zeros(len(fotos), bool)
        for i in np.nonzero(ges)[0]:
            j_ = int(np.argmax(np.where(np.isfinite(prof[i]), prof[i], -np.inf)))
            stz[i] = abs(DZ[k][j_] - DZ[k][a_]) <= POLY_TOL + 1e-9
        X = P(TT[k][a_:a_ + 1], ZZ[k][a_:a_ + 1], np.array([0.02])).reshape(3); ra = [(F.C - X) / np.linalg.norm(F.C - X) for F, z_ in zip(fotos, stz) if z_]
        spr = float(max((math.degrees(math.acos(float(np.clip(np.dot(a, b), -1, 1)))) for a in ra for b in ra), default=0.0))
        kn = dict(t=round(float(TT[k][a_]), 3), z=round(float(ZZ[k][a_]), 3), dz=round(float(DZ[k][a_]), 3), dw=round(float(DW[k][a_]), 3), gesehen=int(ges.sum()),
                  n_fotos=int(stz.sum()), spreizung_grad=round(spr, 1), fotos=[F.name for F, z_ in zip(fotos, stz) if z_])
        nm_ = f"K{k + 1}"
        kn["am_rand"] = bool(abs(DZ[k][a_]) >= POLY_REICH - 1e-6)
        if kn["am_rand"]: grund.append(f"{nm_} am Suchrand")
        if kn["n_fotos"] < MIN_FOTOS: grund.append(f"{nm_} nur {kn['n_fotos']} Stuetzen")
        if kn["n_fotos"] < 0.5 * kn["gesehen"]: grund.append(f"{nm_} uneinig {kn['n_fotos']}/{kn['gesehen']}")
        if spr < MIN_SPREIZ: grund.append(f"{nm_} Spreizung {spr:.0f} Grad")
        knoten.append(kn)
    # TRAUFECKE E auf der VERLAENGERUNG des letzten Abschnitts (Folgeauftrag 13.12., Koordinator: Ecke quer <= 0,12 und laengs <= LAENGS getrennt): nur senkrecht
    # verschoben lag sie in Szene B 0,19 m quer neben der Linie (Breite aus der Geraden). Laengs legen Abschnitt + Traufkante sie fest (Stuetze +-POLY_E_TOL).
    p2 = np.array([TT[nk - 3][wahl[nk - 3]], ZZ[nk - 3][wahl[nk - 3]]]) if nk >= 3 else np.array([0.0, zb]); p3 = np.array([TT[nk - 2][wahl[nk - 2]], ZZ[nk - 2][wahl[nk - 2]]])
    dv = (p3 - p2) / max(np.linalg.norm(p3 - p2), 1e-9); E0 = np.array([TT[-1][wahl[-1]], ZZ[-1][wahl[-1]]]); L0 = float(np.linalg.norm(E0 - p3))
    av = np.arange(max(SCHRITT, L0 - POLY_E_LAENGS), L0 + POLY_E_LAENGS + 1e-9, SCHRITT); Et = p3[0] + dv[0] * av; Ez = p3[1] + dv[1] * av; na = len(av)
    K3X = P(np.full(na, p3[0]), np.full(na, p3[1]), np.full(na, 0.02)); EX = P(Et, Ez, np.full(na, 0.02))
    Ae2 = P(Et, Ez, np.zeros(na)); Be2 = P(Et, Ez, q_ende(np.abs(Et), Ez)); sv, ev = [], []
    for F, m_ in zip(fotos, mx):
        if not np.isfinite(m_): sv.append(np.full(na, np.nan)); ev.append(np.full(na, np.nan)); continue
        sv.append(F.kante(K3X, EX, innen) if POLY_MITTEL else F.kante(K3X, EX, innen, summe=True) / m_)
        ev.append(np.maximum(F.kante(Ae2, Be2, innen, summe=True) / m_, 0.0))
    sv = np.stack(sv); ev = np.stack(ev)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a_ = int(np.argmax(mittel(sv) + np.nan_to_num(np.nanmean(ev, 0), nan=0.0)))
    prof = sv + np.nan_to_num(ev, nan=0.0); ges = np.isfinite(prof[:, a_]); stz = np.zeros(len(fotos), bool)
    for i in np.nonzero(ges)[0]:
        stz[i] = abs(av[int(np.argmax(np.where(np.isfinite(prof[i]), prof[i], -np.inf)))] - av[a_]) <= POLY_E_TOL + 1e-9
    X = P(Et[a_:a_ + 1], Ez[a_:a_ + 1], np.array([0.02])).reshape(3); ra = [(F.C - X) / np.linalg.norm(F.C - X) for F, z_ in zip(fotos, stz) if z_]
    spr = float(max((math.degrees(math.acos(float(np.clip(np.dot(a, b), -1, 1)))) for a in ra for b in ra), default=0.0))
    kn = dict(t=round(float(Et[a_]), 3), z=round(float(Ez[a_]), 3), dz=round(float(Ez[a_] - zk[-1]), 3), dw=round(float(abs(Et[a_]) - abs(tk[-1])), 3), gesehen=int(ges.sum()),
              n_fotos=int(stz.sum()), spreizung_grad=round(spr, 1), fotos=[F.name for F, z_ in zip(fotos, stz) if z_],
              am_rand=bool((a_ == na - 1) or (a_ == 0 and av[0] > SCHRITT + 1e-9)))
    if kn["am_rand"]: grund.append("E am Suchrand")
    if kn["n_fotos"] < MIN_FOTOS: grund.append(f"E nur {kn['n_fotos']} Stuetzen")
    if kn["n_fotos"] < 0.5 * kn["gesehen"]: grund.append(f"E uneinig {kn['n_fotos']}/{kn['gesehen']}")
    if spr < MIN_SPREIZ: grund.append(f"E Spreizung {spr:.0f} Grad")
    knoten.append(kn)
    pkt = [[0.0, round(zb, 3)]] + [[kn["t"], kn["z"]] for kn in knoten]
    return dict(gueltig=not grund, grund="; ".join(grund) or None, punkte=pkt, knoten=knoten, n_min=min(kn["n_fotos"] for kn in knoten),
                fotos=sorted(set(f for kn in knoten for f in kn["fotos"])))


def messen(fotos, geo, rk_, zt, zs, rt, log=print):
    """Hypothesenraum je Seite (z_B, w, z_E) gegen alle Fotos. -> dict Ergebnis."""
    W0, d, e, Dw, ax = geo["W0"], geo["d"], geo["e"], geo["D"], geo["ax"]
    P = lambda t, z, q: W0[None] + np.asarray(t)[..., None] * e + (-np.asarray(q))[..., None] * d + np.asarray(z)[..., None] * np.array([0, 0, 1.0])
    def innen(X):
        return np.hypot(X[:, 0] - ax[0], X[:, 1] - ax[1]) < rk_(X[:, 2]) + KOERPER_RAND
    # FORMFAMILIE "Kegeldach zur Wand ausgezogen" (Anschlussdach setzt das gemessene Kegeldach fort): Traufe an der Wand nahe der Kegeltraufe (+-TRAUF_BAND), seitlich
    # W_MIN..W_MAX x Traufradius, First zwischen FIRST_AB der Dachhoehe und Spitze + 0,4 m. Raum aus dem gemessenen Kegel, nicht fest (Echtdaten 13.12.: im weiten Raum
    # lagen die Bestwerte schlecht sichtbarer Seiten auf Fugen/Ziegeln, z_E bis 1 m unter der Traufe)
    zB = np.arange(zt + FIRST_AB * (zs - zt), zs + 0.4 + 1e-9, SCHRITT); wv = np.arange(W_MIN * rt, W_MAX * rt + 1e-9, SCHRITT); zE = np.arange(zt - TRAUF_BAND, zt + TRAUF_BAND + 1e-9, SCHRITT)
    gB, gW, gE = np.meshgrid(zB, wv, zE, indexing="ij"); erlaubt = gE < gB - 0.2
    def q_ende(w, z):                                                                                 # Abstand von der Wand, wo eine Kante (seitlich w, Hoehe z) den Kegel trifft
        r = rk_(z); return np.where(r > w, Dw - np.sqrt(np.maximum(r * r - w * w, 0)), Dw)
    ER = {}; je_foto = {}; NT = {}; MX = {}
    for s, nm in ((-1, "L"), (1, "R")):
        A = P(s * gW, gE, np.full_like(gW, 0.02)); B = P(np.zeros_like(gW), gB, np.full_like(gW, 0.02))          # Wandanschluss 2 cm vor der Wand (q > 0 = Richtung Achse)
        w2, e2 = np.meshgrid(wv, zE, indexing="ij"); A2 = P(s * w2, e2, np.zeros_like(w2)); B2 = P(s * w2, e2, q_ende(w2, e2))   # Traufkante Wand -> Kegel
        # Kantenbeleg je Seite = Wandanschluss + Traufkante (Summen in m, ueber BIAS). Eine Strafe fuer die Verlaengerung ueber die Traufecke hinaus (13.12. probiert)
        # bestrafte die RICHTIGE Ecke: im Foto laeuft dort die Grenze Dach/Kegel weiter (Szene A, k4/k8) - die Traufkante legt die Ecke fest.
        je = []; MX[nm] = []
        for F in fotos:
            fl = F.kante(A, B, innen, summe=True); tr = F.kante(A2, B2, innen, summe=True)[None].repeat(len(zB), 0)
            # NUR-TRAUFE-FOTOS (nur die Traufkante zaehlen, wenn der Wandanschluss verdeckt ist) 13.12. probiert und VERWORFEN: Szene A mit Vormodell (V1) zog die
            # Traufe rechts an den Suchrand. Stattdessen waehlt kameras() nur Fotos, deren Nenn-Wandanschlusslinie messbar ist (F.messbar). NT bleibt leer (Bericht).
            v = fl + np.maximum(np.nan_to_num(tr, nan=0.0), 0.0)   # Traufe nie negativ: eine verdeckte Traufe (NaN) waere sonst besser als eine schwach gesehene
            v = np.where(erlaubt, v, np.nan)
            mx = np.nanmax(v) if np.isfinite(v).any() else np.nan
            je.append(v / mx if mx and np.isfinite(mx) and mx > 0 else np.full_like(v, np.nan)); MX[nm].append(mx if mx and np.isfinite(mx) and mx > 0 else np.nan)
        ER[nm] = np.stack(je); je_foto[nm] = je
    rid = []
    for F in fotos:                                                                                    # First Wand -> Kegel (nur z_B)
        A = P(np.zeros_like(zB), zB, np.zeros_like(zB)); B = P(np.zeros_like(zB), zB, q_ende(np.zeros_like(zB), zB))
        v = F.kante(A, B, innen); mx = np.nanmax(v) if np.isfinite(v).any() else np.nan
        rid.append(v / mx if mx and np.isfinite(mx) and mx > 0 else np.full_like(v, np.nan))
    RI = np.stack(rid)
    def agg(X):
        # 13.12. probiert und verworfen: ungesehen = 0 Beleg (Summe / Fotos der Seite) - Szene A Traufe R glitt auf 2,2/9,75, echt unveraendert First am Suchrand
        n = np.isfinite(X).sum(0); return np.where(n >= MIN_FOTOS, np.nanmean(np.where(np.isfinite(X), X, np.nan), 0) if X.size else np.nan, np.nan), n
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        AL, nL = agg(ER["L"]); AR, nR = agg(ER["R"]); AI, _ = agg(RI)
        bestL = np.nanmax(AL.reshape(len(zB), -1), 1); bestR = np.nanmax(AR.reshape(len(zB), -1), 1)
        tot = np.nan_to_num(bestL, nan=-9) + np.nan_to_num(bestR, nan=-9) + np.nan_to_num(AI, nan=0.0)
    if not np.isfinite(bestL).any() or not np.isfinite(bestR).any():
        return dict(gueltig=False, grund=f"zu wenig Fotos je Seite (>= {MIN_FOTOS} mit gueltigen Kanten)")
    ib = int(np.argmax(tot)); out = dict(z_B=round(float(zB[ib]), 3), raster=dict(z_B=[float(zB[0]), float(zB[-1])], w=[float(wv[0]), float(wv[-1])], z_E=[float(zE[0]), float(zE[-1])], schritt=SCHRITT))
    grund = []
    if ib in (0, len(zB) - 1): grund.append(f"First z {zB[ib]:.2f} am Suchrand")
    seiten = {}
    for s_, nm, AA, XX in ((-1, "L", AL, ER["L"]), (1, "R", AR, ER["R"])):
        sl = AA[ib]; j = np.nanargmax(sl); iw, ie = np.unravel_index(j, sl.shape); wert = float(sl[iw, ie]); med = float(np.nanmedian(AA))
        st = XX[:, ib, iw, ie]; ges = np.isfinite(st)
        # Rang der Bestform in JEDEM Foto (Anteil seiner Hypothesen mit kleinerem Beleg): echte Fotos haben ihr Maximum oft an Textur/Fugen, die Bestform liegt aber
        # in ihren obersten Prozent (Echtdaten 13.12.: First/Breite nahe der Hand-Probe, kein Foto >= 0,8 des eigenen Maximums). Zufall: Rang ~ gleichverteilt.
        rang = np.array([float((XX[i][np.isfinite(XX[i])] < st[i]).mean()) if ges[i] else np.nan for i in range(len(st))])
        stz = ges & (np.nan_to_num(rang) >= STUETZE)
        # RAEUMLICHER Winkel zwischen den Sehstrahlen zur Traufecke (Folgeauftrag 13.12.: vorher nur Azimut - ein hoher, ferner Standort und ein Strassenfoto aus
        # gleicher Himmelsrichtung triangulieren gut, zaehlten aber 0 Grad)
        Xe = P(s_ * float(wv[iw]) / 2, (float(zE[ie]) + float(zB[ib])) / 2, 0.3).reshape(3); ra_ = [(F.C - Xe) / np.linalg.norm(F.C - Xe) for F, k in zip(fotos, stz) if k]
        spr = float(max((math.degrees(math.acos(float(np.clip(np.dot(a, b), -1, 1)))) for a in ra_ for b in ra_), default=0.0))
        S = dict(w=round(float(wv[iw]), 3), z_E=round(float(zE[ie]), 3), wert=round(wert, 3), median=round(med, 3), einigkeit=round(float(np.nanmean(rang)) if ges.any() else 0.0, 3), rang_je_foto={F.name: round(float(r_), 3) for F, r_ in zip(fotos, rang) if np.isfinite(r_)},
                 gesehen=int(ges.sum()), n_fotos=int(stz.sum()), fotos=[F.name for F, k in zip(fotos, stz) if k], spreizung_grad=round(spr, 1), nur_traufe=sorted(NT.get(nm, set())))
        if iw in (0, len(wv) - 1): grund.append(f"Seite {nm}: Traufbreite w {wv[iw]:.2f} am Suchrand")
        gg = []                                                                                         # Guards der GERADEN Kehllinie
        if ie in (0, len(zE) - 1): gg.append(f"Seite {nm}: Traufhoehe z {zE[ie]:.2f} am Suchrand")
        if S["n_fotos"] < MIN_FOTOS: gg.append(f"Seite {nm}: nur {S['n_fotos']} stuetzende Fotos (< {MIN_FOTOS})")
        if S["n_fotos"] < 0.5 * S["gesehen"]: gg.append(f"Seite {nm}: Fotos uneinig ({S['n_fotos']} von {S['gesehen']} sehenden)")
        if spr < MIN_SPREIZ: gg.append(f"Seite {nm}: stuetzende Fotos nur {spr:.0f} Grad gespreizt (< {MIN_SPREIZ})")
        if S["einigkeit"] < EINIG: gg.append(f"Seite {nm}: Einigkeit {S['einigkeit']:.2f} < {EINIG} (mittlerer Rang der Bestform je Foto; Fotos sehen ihre besten Hypothesen anderswo)")
        # KEHLLINIE ALS POLYLINIE (Folgeauftrag 13.12.: Kehlblech am Schwabentor geschweift, gerade Hypothese ohne Stuetze): Knoten je Punkt aus Fotokanten
        # Ausgang: Gerade B -> E; liegt ein Knoten am Rand (Traufecke der Geraden durch die Schweifung verzogen, Szene C: 0,55 m), neu um die Polylinien-Ecke
        ze_, w_ = float(zE[ie]), float(wv[iw])
        for _ in range(POLY_RUNDEN):
            PL = kehle_polylinie(fotos, P, innen, q_ende, MX[nm], s_, float(zB[ib]), w_, ze_)
            if not any(kn_["am_rand"] for kn_ in PL["knoten"]): break
            ze_ = PL["punkte"][-1][1]                                            # nur die Hoehe neu ansetzen (Breite bleibt die der Geraden +-POLY_W)
        PL["runden"] = _ + 1
        S["gerade_grund"] = gg or None; S["polylinie"] = PL
        if PL["gueltig"]:
            S["kehle"] = PL["punkte"]; S["z_E"] = PL["punkte"][-1][1]; S["w"] = round(abs(PL["punkte"][-1][0]), 3); S["fotos"] = PL["fotos"]; S["n_fotos"] = PL["n_min"]; S["form"] = "polylinie"
            S["gesehen"] = min(PL["knoten"], key=lambda k_: k_["n_fotos"])["gesehen"]
        elif not gg: S["kehle"] = [[0.0, float(zB[ib])], [s_ * float(wv[iw]), float(zE[ie])]]; S["form"] = "gerade"
        else: grund += gg + [f"Seite {nm}: Polylinie ungueltig ({PL['grund']})"]
        seiten[nm] = S
    out.update(seiten=seiten, first_wert=None if not np.isfinite(AI[ib]) else round(float(AI[ib]), 3))
    # Rueckprojektions-Tor: Bestform gegen 4 Verschiebungen (z +-, seitlich +-) je stuetzendem Foto
    # Kanten: Wandanschluss je Seite + Traufkante je Seite (Nur-Traufe-Fotos werden an ihrer Traufe geprueft, Folgeauftrag 13.12.)
    def form(dz, dt):
        k = []
        for s_, nm in ((-1, "L"), (1, "R")):
            kl_ = seiten[nm].get("kehle") or [[0.0, out["z_B"]], [s_ * seiten[nm]["w"], seiten[nm]["z_E"]]]
            k += [(P(a_[0] + dt, a_[1] + dz, 0.02), P(b_[0] + dt, b_[1] + dz, 0.02)) for a_, b_ in zip(kl_[:-1], kl_[1:])]   # Kehllinie (Abschnitte)
            w_, z_ = kl_[-1][0] + dt, kl_[-1][1] + dz
            k += [(P(w_, z_, 0.0), P(w_, z_, float(q_ende(np.array(abs(w_)), np.array(z_)))))]
        return k
    tor = []
    for F in fotos:
        if F.name not in set(seiten["L"]["fotos"]) | set(seiten["R"]["fotos"]): continue
        def wert(dz, dt):
                v = [F.kante(a[None], b[None], innen)[0] for a, b in form(dz, dt)]; v = [x for x in v if np.isfinite(x)]; return float(np.mean(v)) if v else np.nan
        b0 = wert(0, 0); vs = [wert(dz, dt) for dz, dt in ((TOR_VERSATZ, 0), (-TOR_VERSATZ, 0), (0, TOR_VERSATZ), (0, -TOR_VERSATZ))]
        tor.append(dict(foto=F.name, best=round(b0, 3) if np.isfinite(b0) else None, verschoben=[round(x, 3) if np.isfinite(x) else None for x in vs],
                        schlaegt=bool(np.isfinite(b0) and all((not np.isfinite(x)) or b0 > x for x in vs))))
    ant = float(np.mean([t_["schlaegt"] for t_ in tor])) if tor else 0.0
    out["tor"] = dict(anteil=round(ant, 3), schwelle=TOR_ANTEIL, fotos=tor, gruen=bool(ant >= TOR_ANTEIL))
    if ant < TOR_ANTEIL: grund.append(f"Rueckprojektions-Tor: Bestform schlaegt die Verschiebung um {TOR_VERSATZ} m nur in {ant:.0%} der stuetzenden Fotos (< {TOR_ANTEIL:.0%})")
    out.update(gueltig=not grund, grund="; ".join(grund) or None)
    log(f"ANSCHLUSSDACH: First z {out['z_B']:.2f}, L w {seiten['L']['w']:.2f} z {seiten['L']['z_E']:.2f} ({seiten['L']['n_fotos']}/{seiten['L']['gesehen']} Fotos, {len(seiten['L']['nur_traufe'])} nur Traufe, Einigkeit {seiten['L']['einigkeit']}), "
        f"R w {seiten['R']['w']:.2f} z {seiten['R']['z_E']:.2f} ({seiten['R']['n_fotos']}/{seiten['R']['gesehen']}, {len(seiten['R']['nur_traufe'])} nur Traufe, Einigkeit {seiten['R']['einigkeit']}), Tor {ant:.0%} -> "
        + ("GUELTIG" if not grund else "NICHT GUELTIG: " + out["grund"]))
    return out


def traufdicke(fotos, geo, rk_, querschnitt, log=print):
    """DACHHAUT-DICKE an der Traufe aus Fotokanten (16.12.2026, Planschritt P-B; generisch fuer jede Traufkante eines Anschluss-/Vordachs).
    PROFILSCHNITT der Traufstirn: an der gemessenen Traufecke (querschnitt_wand L/R: seitlich t, Hoehe z_E) laeuft die Traufkante waagrecht von der Wand zum
    Rundkoerper. Hypothesen = dieselbe Kante um o senkrecht verschoben (o in +-DICKE_MAX); je Foto Profil g(o) = mittlerer Gradient quer zur Kante (Foto.kante:
    nur sichtbare Punkte, ohne Modellumrisse, Stoermaske). Die Stirn zeigt sich als ZWEI parallele Kanten: Oberkante (Traufkante) und Unterkante (Stirn ->
    Untersicht/Wand darunter). Je Foto bestes Paar lokaler Maxima (Abstand DICKE_MIN..DICKE_MAX und >= DICKE_PX im Bild, Wert = schwaechere der beiden Kanten),
    stuetzend wenn >= DICKE_KONTRAST x Profil-Median. Mehrheit = groesste Gruppe mit Ober- UND Unterkante je <= DICKE_TOL beisammen; gueltig nur mit
    >= MIN_FOTOS zustimmenden, Mehrheit der stuetzenden, Raumwinkel-Spreizung >= MIN_SPREIZ. Beide Kanten ABSOLUT (die gemessene Traufecke kann laengs gleiten,
    Grenze LAENGS; die Ecke liegt dann auf Ober- oder Unterkante).
    -> {L: {...}, R: {...}} je Seite dict(gueltig, grund, oberkante_z, unterkante_z, dicke, mad, n_fotos, gesehen, spreizung_grad, je_foto, fotos)."""
    W0, d, e, Dw, ax = geo["W0"], geo["d"], geo["e"], geo["D"], geo["ax"]; nz = np.array([0, 0, 1.0])
    P = lambda t, z, q: W0 + t * e - q * d + z * nz
    def innen(X):
        return np.hypot(X[:, 0] - ax[0], X[:, 1] - ax[1]) < rk_(X[:, 2]) + KOERPER_RAND
    os_ = np.round(np.arange(-DICKE_MAX, DICKE_MAX + 1e-9, DICKE_SCHRITT), 4); out = {}
    for nm, (t, z) in (("L", querschnitt[0]), ("R", querschnitt[-1])):
        t, z = float(t), float(z); q0 = 0.05
        def q_e(zz):                                                                                  # Wand -> Rundkoerper in Hoehe zz (je Hoehe eigene Laenge), Endpunkt radial ausserhalb innen()
            r = float(np.asarray(rk_(np.array([zz]))).ravel()[0]) + KOERPER_RAND + 0.02; return Dw - math.sqrt(max(r * r - t * t, 0.0)) if r > abs(t) else Dw
        q1 = q_e(z)
        if q1 - q0 < 0.1:
            out[nm] = dict(gueltig=False, grund=f"Traufkante zwischen Wand und Rundkoerper nur {max(q1 - q0, 0):.2f} m lang (< 0,1 m)"); continue
        A = np.array([P(t, z + o, q0) for o in os_]); B_ = np.array([P(t, z + o, max(q_e(z + o), q0 + 0.1)) for o in os_]); M0 = P(t, z, (q0 + q1) / 2)
        je, best, ges, ra_ = {}, {}, [], {}
        for F in fotos:
            g = F.kante(A, B_, innen)
            if np.isfinite(g).sum() < max(5, len(os_) // 4): continue
            uh, vh, _ = F.pr(np.array([M0 + o * nz for o in os_])); uh, vh = F.abb(uh, vh); px_m = float(np.hypot(uh[-1] - uh[0], vh[-1] - vh[0])) / max(os_[-1] - os_[0], 1e-9)
            gg = np.nan_to_num(g, nan=-1.0); pk = [i for i in range(len(os_)) if gg[i] > 0 and gg[i] >= gg[max(i - 2, 0):i + 3].max()]   # lokale Maxima (+-2 Schritte)
            ges.append(F.name); med = float(np.nanmedian(g)); paar = None
            for i in pk:
                for j in pk:
                    dz = float(os_[j] - os_[i])
                    if DICKE_MIN - 1e-9 <= dz <= DICKE_MAX + 1e-9 and dz * px_m >= DICKE_PX:
                        w_ = min(gg[i], gg[j])
                        if paar is None or w_ > paar[0]: paar = (w_, float(os_[j]), float(os_[i]))       # (Wert, oben, unten)
            if paar is None: je[F.name] = dict(paar=None, px_je_m=round(px_m, 1)); continue
            k_ = paar[0] / max(med, 1e-6); je[F.name] = dict(oben=round(z + paar[1], 3), unten=round(z + paar[2], 3), kontrast=round(k_, 2), px_je_m=round(px_m, 1))
            if k_ >= DICKE_KONTRAST: best[F.name] = (z + paar[1], z + paar[2]); ra_[F.name] = (F.C - M0) / np.linalg.norm(F.C - M0)
        rs_ = float(np.asarray(rk_(np.array([z - 1.0]))).ravel()[0])                                 # Schaft 1 m unter der Traufe (Foto-Umriss des Rundkoerpers)
        S = dict(gesehen=len(ges), je_foto=je, n_fotos=0, dicke=None, oberkante_z=None, unterkante_z=None, mad=None, spreizung_grad=0.0, fotos=[], traufecke_z=z,
                 ueberstand_wand_m=round(abs(t) - math.sqrt(max(rs_ * rs_ - Dw * Dw, 0.0)), 3),
                 ueberstand_quelle="ABGELEITET (nicht eigens gemessen): |t| der Traufecke - halbe Sehne des Schafts (Foto-Umriss) an der Wand; Seitenueberstand ueber dem Schaft an der Wand")
        if len(best) < MIN_FOTOS:
            out[nm] = dict(S, gueltig=False, grund=f"nur {len(best)} von {len(ges)} sehenden Fotos zeigen zwei parallele Stirnkanten (< {MIN_FOTOS})"); continue
        # Mehrheit = groesste Gruppe (nicht der Median aller: bei zwei Lagern faellt der Median zwischen sie und niemand stimmt zu)
        gruppe = {n_: [m_ for m_, b2 in best.items() if abs(b2[0] - b[0]) <= DICKE_TOL and abs(b2[1] - b[1]) <= DICKE_TOL] for n_, b in best.items()}
        zu = max(gruppe.values(), key=lambda g_: (len(g_), -float(np.std([best[m_][1] for m_ in g_]))))
        ob = float(np.median([best[n_][0] for n_ in zu])); un = float(np.median([best[n_][1] for n_ in zu])); dk = ob - un
        mad = float(np.median([abs((best[n_][0] - best[n_][1]) - dk) for n_ in zu]))
        spr = float(max((math.degrees(math.acos(float(np.clip(np.dot(ra_[a], ra_[b]), -1, 1)))) for a in zu for b in zu), default=0.0))
        S.update(n_fotos=len(zu), dicke=round(dk, 3), oberkante_z=round(ob, 3), unterkante_z=round(un, 3), mad=round(mad, 3), spreizung_grad=round(spr, 1), fotos=sorted(zu), stuetzend=len(best))
        grund = (f"nur {len(zu)} zustimmende Fotos (< {MIN_FOTOS})" if len(zu) < MIN_FOTOS else f"Fotos uneinig ({len(zu)} von {len(best)} stuetzenden)" if 2 * len(zu) <= len(best)
                 else f"zustimmende Fotos nur {spr:.0f} Grad gespreizt (< {MIN_SPREIZ})" if spr < MIN_SPREIZ else None)
        out[nm] = dict(S, gueltig=grund is None, grund=grund)
        log(f"ANSCHLUSSDACH TRAUFDICKE {nm}: Stirn z {un:.3f}..{ob:.3f} (Dicke {dk:.3f} m, MAD {mad:.3f}; Traufecke z_E {z:.3f}), {len(zu)}/{len(best)} stuetzende von {len(ges)} sehenden Fotos einig, "
            f"Spreizung {spr:.0f} Grad -> {'gueltig' if grund is None else 'NICHT gueltig: ' + grund}")
    return out


def sicht_punkte(W0, d, e, Dw, ax, rk_, zt, zs, rt):
    """Pruefpunkte auf den beiden NENN-DACHFLAECHEN (First an der Wand t=0 z_spitze -> Traufe t=+-r_traufe z_traufe, von der Wand bis zum Kegel), je Seite ein Array.
    Folgeauftrag 13.12.: vorher lag die Sichtpruefung auf dem WANDDREIECK HINTER dem Anschlussdach - das verdeckt im Modell ohne Anschlussdach der Kegel selbst
    (commons_orig2__054: Wanddreieck 0,44 sichtbar -> verworfen, Dachflaechen 0,56; das Foto lieferte der Hand-Probe First und Traufe)."""
    out = []
    for s_ in (-1, 1):
        pts = []
        for q in np.linspace(0.02, 0.95, 8) * Dw:
            for f in np.linspace(0.0, 1.0, 9):
                z_ = zs - (zs - zt) * f + 0.03; X = W0 + s_ * f * rt * e - q * d + np.array([0, 0, z_])
                if math.hypot(X[0] - ax[0], X[1] - ax[1]) >= rk_(z_) + KOERPER_RAND: pts.append(X)
        out.append(np.array(pts).reshape(-1, 3))
    return out


def kameras(od, fd, mm, rk, roi, wfuss, maxn, sicht_roi, flaechen, kehl=None, log=print):
    import fassade_ein_foto as FE, pfade
    try:
        import foto_stoermaske as FS; maskdir = os.path.join(FS.CACHE, os.path.basename(od), FS.ROH)
    except Exception: maskdir = None
    mp = os.path.join(od, "messprotokoll"); tr = dict(k_dateien=0, mit_foto=0, sfm_nicht_schlecht=0, im_bild=0, dach_zugewandt=0, frei_sehend=0, gross_genug=0, passt_zum_modell=0, gewaehlt=0, mit_stoermaske=0); kand = []; weg_passung = []
    for kf in sorted(glob.glob(os.path.join(mp, "K-*.json"))):
        n = os.path.basename(kf)[2:-5]; tr["k_dateien"] += 1
        K = FE.kamera(kf)
        if K is None: continue
        # Bilddatei wie foto_stoermaske.foto_datei: <nr>.<ext>, <nr>_*, sonst K.bild_datei (Zusatzfotos; Echtdaten 13.12.: 3 der 11 Hand-Probenfotos sind Zusatzfotos)
        p = sorted(glob.glob(os.path.join(fd, glob.escape(n) + ".*"))) or sorted(glob.glob(os.path.join(fd, glob.escape(n) + "_*"))) or list(pfade.foto_aus_k(K) or [])
        if not p: continue
        tr["mit_foto"] += 1
        if str((K.get("sfm_guete") or {}).get("klasse")) == "schlecht": continue                      # Buendel-Guete schlecht (Echtdaten 13.12.: commons_orig2__007 zeigt ein Nachbarhaus)
        tr["sfm_nicht_schlecht"] = tr.get("sfm_nicht_schlecht", 0) + 1
        R, t, pr = projektion(K); C = -R.T @ t; u, v, zc = pr(roi); W, H = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]
        if ((zc > 0.5) & (u >= 0) & (u < W) & (v >= 0) & (v < H)).mean() < 0.8: continue
        tr["im_bild"] += 1
        # Dachflaeche zugewandt (Echtdaten 13.12.: 24 gewaehlte Fotos meist von der Strasse UNTER der Traufe - dort verdeckt der Kegel das Anschlussdach):
        # Blick auf mind. eine der zwei Nenn-Dachflaechen (First Spitze an der Wand -> Traufe +-r_traufe) unter >= ZUGEWANDT (Sinus des Blickwinkels)
        # NUR BERICHT seit Folgeauftrag 13.12.: 5 der 11 Hand-Probenfotos (eigen__IMG_20261106_113538/114003, ..._153404/153228, IMG_20261126_164120) stehen
        # nah am Turm UNTER der Dachebene (Sinus -0,13..0,00) und zeigen trotzdem Traufe + Umriss des Anschlussdachs; die Verdeckung durch den Kegel prueft die
        # Sicht auf die Dachflaechen (Tiefenbild) unten selbst.
        zw = max(float(np.dot(C - M_, n_) / max(np.linalg.norm(C - M_), 1e-9)) for M_, n_ in flaechen)
        if zw >= ZUGEWANDT: tr["dach_zugewandt"] = tr.get("dach_zugewandt", 0) + 1
        F = Foto(n, K, p[0], mm, rk, roi); F.zugewandt = zw
        F.sicht_seiten = [float(F.sichtbar(X).mean()) if len(X) else 0.0 for X in sicht_roi]; F.sicht = max(F.sicht_seiten)   # eine Seite gut gesehen genuegt
        # MESSBAR je Seite = Anteil der Nenn-Wandanschlusslinie, den messen() auswerten kann (sichtbar, nicht an einer Umrisskante des Modells) - dieselbe
        # Bedingung wie in Foto.kante (Folgeauftrag 13.12.: IMG_20261126_164120 sieht die Ostflaeche zu 0,84, die Linie liegt aber ganz auf der Kegel-Umrisskante)
        def _mb(X):                                                                                       # Normale der Nenn-Kehllinie im Bild (Punkte geordnet)
            if len(X) < 2: return 0.0
            u_, v_, _ = F.pr(X[[0, -1]]); nx_, ny_ = -(v_[1] - v_[0]), (u_[1] - u_[0]); nn_ = math.hypot(nx_, ny_) + 1e-9
            nm_ = (np.full(len(X), nx_ / nn_), np.full(len(X), ny_ / nn_)) if MODELLKANTE_DECKT else (None, None)
            return float((F.sichtbar(X) & ~F.an_modellkante(X, *nm_)).mean())
        F.messbar = [_mb(X) for X in (kehl or sicht_roi)]; F._ori = None                              # Richtungsfeld freigeben (RAM bei ~200 Kandidaten)
        F.maske_pfad = os.path.join(maskdir, n + ".png") if maskdir and os.path.exists(os.path.join(maskdir, n + ".png")) else None
        if F.sicht < MIN_SICHT and max(F.messbar) < MIN_GUELTIG: continue                 # Dachflaeche ODER Kehllinie (Folgeauftrag 13.12.: ..._153404 Flaeche 0,39, Kehllinie 0,67)
        tr["frei_sehend"] += 1
        if F.groesse < MIN_PX: continue
        tr["gross_genug"] += 1
        if not F.laden(): weg_passung.append(f"{n} {F.passung}"); continue
        tr["passt_zum_modell"] = tr.get("passt_zum_modell", 0) + 1
        F.tiefe = F.tiefe.astype(np.float32); kand.append((F.groesse, math.degrees(math.atan2(C[1] - wfuss[1], C[0] - wfuss[0])), F))
    # JE SEITE eigene Auswahl (Folgeauftrag 13.12.: gemeinsame Auswahl nach Bildgroesse fuellte sich mit nahen Strassenfotos einer Seite - die andere Seite
    # hatte am Ende 3-4 sehende Fotos, die Hand-Probenfotos commons_orig2__188, IMG_20261128_113722 fehlten). Faecher nach Azimut UND Hoehenwinkel (ein hoher,
    # ferner Standort ist eine eigene Richtung), im Fach zuerst die besser sehenden, dann die groesseren.
    zr = float(np.mean(roi[:, 2])); gew = []; dop = 0
    for j in range(len(sicht_roi)):
        faecher = {}
        for g, a, F in sorted(kand, key=lambda x: (-round(x[2].messbar[j], 1), -round(x[2].sicht_seiten[j], 1), -x[0])):
            if F.messbar[j] < MIN_GUELTIG: continue                    # messen() verlangt MIN_GUELTIG gueltige Abtastpunkte je Kante
            el = math.degrees(math.atan2(F.C[2] - zr, math.hypot(F.C[0] - wfuss[0], F.C[1] - wfuss[1])))
            faecher.setdefault((int((a + 180) // FACH_GRAD), int((el + 90) // FACH_GRAD)), []).append(F)
        n0 = len(gew); ziel = n0 + max(1, maxn // len(sicht_roi))
        while len(gew) < ziel and any(faecher.values()):
            for k in sorted(faecher):
                while faecher[k] and len(gew) < ziel:
                    F = faecher[k].pop(0)
                    if any(F is G for G in gew): continue                                          # schon fuer die andere Seite gewaehlt
                    # fast gleicher Standort wie ein gewaehltes Foto (Videobilder einer Fahrt, Serienbilder): zaehlt nicht als weitere Peilung (Echtdaten 13.12.: 11 von
                    # 20 Fotos aus EINEM Video, unscharf, ueberstimmten die scharfen Fotos)
                    if any(np.linalg.norm(F.C - G.C) < DOPPEL_M for G in gew): dop += 1; continue
                    gew.append(F); break
        tr[f"gewaehlt_seite{j}"] = len(gew) - n0
    tr["doppelte_standorte"] = dop
    tr["gewaehlt"] = len(gew); tr["mit_stoermaske"] = sum(1 for F in gew if F.maske_pfad)
    log("KAMERAWAHL (Trichter): " + ", ".join(f"{k} {v}" for k, v in tr.items()) + (f"; Passung Foto/Modell zu klein: {weg_passung[:8]}" if weg_passung else ""))
    return gew, tr


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--koerper", required=True); ap.add_argument("--stl", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--id", default=None); ap.add_argument("--max_fotos", type=int, default=24); ap.add_argument("--bild", action="store_true")
    ap.add_argument("--ecken", action="store_true", help="Endpunkte L/R/B aus der Ecken-Peilung (tools/anschlussdach_ecken.py); Standard AUS, auch ANSCHLUSSDACH_ECKEN=1")
    ap.add_argument("--ohne_projektion", action="store_true", help="mit --ecken: Ecken mit trianguliertem Tiefenpunkt statt auf die Modellwand projiziert (Standard AUS, auch ANSCHLUSSDACH_OHNE_PROJEKTION=1)")
    a = ap.parse_args(argv)
    os.makedirs(a.aus, exist_ok=True); ziel = os.path.join(a.aus, "anschlussdach.json")
    if os.path.exists(ziel): os.remove(ziel)                                                        # kein Altstand eines frueheren Laufs
    od = os.path.dirname(os.path.abspath(a.objekt)); root = os.path.dirname(os.path.dirname(od)); obj = json.load(open(a.objekt)); fd = os.path.join(root, obj["fotos_dir"])
    kd = rund_kandidaten(json.load(open(a.koerper)), a.id)
    if not kd: print("ANSCHLUSSDACH: kein Rundkoerper mit Foto-Umriss und gueltigem Dach - nichts zu messen"); return 3
    import trimesh, render_kern as rk
    mm = trimesh.load(a.stl, force="mesh"); mm.apply_scale(float(obj.get("stl_massstab", 87)) / 1000.0)
    alle = []; rc = 3
    for H in kd:
        x, y = float(H["kreis"]["x"]), float(H["kreis"]["y"]); D = H["dach"]; zt, zs, rt = float(D["z_traufe"]), float(D["z_spitze"]), float(D["r_traufe"]); rk_ = r_koerper(H)
        w = wand_suchen(mm, x, y, H, rk_)
        if w is None:
            print(f"ANSCHLUSSDACH {H.get('id')}: keine Wand innerhalb r_traufe + {REICH} m - freistehend, nichts zu bauen"); alle.append(dict(rund_id=H.get("id"), gueltig=False, grund="keine Wand")); continue
        d = np.array(w["d"] + [0.0]); e = np.array(w["e"] + [0.0]); W0 = np.array(w["fuss"] + [0.0]); Dw = w["abstand"]
        geo = dict(W0=W0, d=d, e=e, D=Dw, ax=(x, y))
        tt, zz = np.meshgrid(np.linspace(-W_MAX * rt, W_MAX * rt, 9), np.linspace(zt - 1.0, zs + 0.4, 7))
        roi = np.concatenate([W0 + tt.ravel()[:, None] * e - 0.02 * d + zz.ravel()[:, None] * [0, 0, 1.0],
                              W0 + tt.ravel()[:, None] * e - 0.5 * Dw * d + zz.ravel()[:, None] * [0, 0, 1.0]])
        roi = roi[np.hypot(roi[:, 0] - x, roi[:, 1] - y) >= rk_(roi[:, 2]) + 0.02]
        sr = sicht_punkte(W0, d, e, Dw, (x, y), rk_, zt, zs, rt)                                    # Nenn-Dachflaechen je Seite (Sichtpruefung der Kamerawahl)
        kl = [sp_[np.abs(np.dot(sp_ - W0, -d) - 0.02 * Dw) < 1e-6] for sp_ in sr]                    # davon die Nenn-Wandanschlusslinie (erste Reihe vor der Wand)
        nz = np.array([0, 0, 1.0]); flaechen = [(W0 + s * e * rt / 2 - 0.3 * d + nz * (zt + zs) / 2, (s * e * (zs - zt) + nz * rt) / math.hypot(zs - zt, rt)) for s in (-1, 1)]
        mm_m, n_weg = vormodell_ohne_anschluss(mm, geo, rk_, zt, zs, rt)
        print(f"ANSCHLUSSDACH {H.get('id')}: Achse ({x:.2f}, {y:.2f}), Dach Traufe z {zt:.2f} r {rt:.2f} Spitze {zs:.2f}; Wand {Dw:.2f} m Richtung ({d[0]:+.2f}, {d[1]:+.2f}), Fuss {np.round(W0[:2], 2).tolist()}"
              + (f"; Vormodell: {n_weg} Dreiecke eines frueheren Anschlussdachs ausgeblendet, Wand als Ebene geschlossen" if n_weg else ""))
        fotos, tr = kameras(od, fd, mm_m, rk, roi, W0, a.max_fotos, sr, flaechen, kl)
        try:
            import eingabe_zaehlung as EZ
            EZ.lade(tr["mit_foto"], tr["gewaehlt"], f"anschlussdach_{H.get('id')}", schwelle=1.0, audit=a.aus, was="Kameras (gewaehlt von kalibrierten Fotos)", grund="Trichter im Bild / frei sehend / gross genug / Richtungsfaecher", leer_rot=False, art="vorfilter")
        except Exception as ex: print("eingabe_zaehlung:", ex)
        fotos = [F for F in fotos if hasattr(F, "gx")]
        if len(fotos) < MIN_FOTOS:
            alle.append(dict(rund_id=H.get("id"), gueltig=False, grund=f"nur {len(fotos)} Fotos sehen die Stelle", trichter=tr)); rc = max(rc, 4) if rc != 0 else 0; continue
        E = messen(fotos, geo, rk_, zt, zs, rt)
        if "seiten" in E:
            L = W0 - 0.0 * d + (-E["seiten"]["L"]["w"]) * e + [0, 0, E["seiten"]["L"]["z_E"]]; R_ = W0 + E["seiten"]["R"]["w"] * e + [0, 0, E["seiten"]["R"]["z_E"]]; B = W0 + [0, 0, E["z_B"]]
            sw_ = min(E["seiten"].values(), key=lambda S_: S_["n_fotos"] / max(S_["gesehen"], 1)); n_min, g_max = sw_["n_fotos"], sw_["gesehen"]   # schwaecher belegte Seite
            E.update(punkte=dict(L=np.round(L, 4).tolist(), B=np.round(B, 4).tolist(), R=np.round(R_, 4).tolist()),
                     querschnitt_wand=[[-E["seiten"]["L"]["w"], E["seiten"]["L"]["z_E"]], [0.0, E["z_B"]], [E["seiten"]["R"]["w"], E["seiten"]["R"]["z_E"]]],
                     kehle_wand=([list(p_) for p_ in reversed(E["seiten"]["L"]["kehle"])] + [list(p_) for p_ in E["seiten"]["R"]["kehle"][1:]])
                     if E["gueltig"] and E["seiten"]["L"].get("kehle") and E["seiten"]["R"].get("kehle") else None,
                     gestalt_quelle=dict(id=f"anschlussdach_{H.get('id')}", werkzeug="anschlussdach_mass", art="foto", n_fotos=int(n_min), fotos_gesehen=int(g_max),
                                         fotos=sorted(set(E["seiten"]["L"]["fotos"]) | set(E["seiten"]["R"]["fotos"]))[:16]) if E["gueltig"] else None)
        E.update(rund_id=H.get("id"), achse=[x, y], wand=w, kegel=dict(z_traufe=zt, r_traufe=rt, z_spitze=zs, profil=D.get("profil")),
                 schaft_profil=[[float(p[0]), float(p[1])] for p in (H.get("profil") or []) if float(p[0]) < zt], trichter=tr,
                 annahmen=["ANNAHME: First in der senkrechten Ebene Achse -> Wand (t = 0), nicht gemessen", "ANNAHME: Kehllinie gerade ODER Polylinie aus 4 Knoten (Seite form), Traufkante gerade",
                           f"ANNAHME (Bau): Unterseite eben zwischen den Traufen, {EIN} m Eingreifen in die Wand (verdeckt); Dachhaut an der Traufe = Stirn-Unterkante aus traufprofil "
                           "(Fotokanten, je Seite), ohne gueltige Messung Druckmindestmass (ANNAHME)"],
                 quelle="tools/anschlussdach_mass.py: Hypothesenkanten (Wandanschluss, Traufe, First) gegen Bildgradienten quer zur Kante in kalibrierten Fotos, je Foto normiert")
        _ae_an = a.ecken or os.environ.get("ANSCHLUSSDACH_ECKEN") == "1"
        if not _ae_an and os.environ.get("ANSCHLUSSDACH_ECKEN") != "0" and "wand" in E:   # 15.12.2026 P-D: versionierte Nutzerwahl (modelle/<obj>/wahlen/anschlussdach_ecken.json) schaltet die Ecken-Stufe ein, ohne Umgebungsvariable
            import anschlussdach_ecken as AE; _ae_an = AE.wahl_vorhanden(od)
            if _ae_an: print("ANSCHLUSSDACH ECKEN: eingeschaltet durch Nutzerwahl (tools/nutzer_wahl.py; abschalten ANSCHLUSSDACH_ECKEN=0 oder ANSCHLUSSDACH_ECKEN_WAHL=0)")
        if _ae_an and "wand" in E:                  # SCHALTER (Standard AUS bis zur Nutzerabnahme, Branch anschlussdach-ecken-1213)
            import anschlussdach_ecken as AE
            AE.anwenden(E, od, fd, log=print, ohne_projektion=a.ohne_projektion); print("ANSCHLUSSDACH ECKEN-PEILUNG:", "gueltig" if E.get("gueltig") else "nicht gebaut", "-", E.get("grund"))
        if E.get("gueltig") and E.get("querschnitt_wand") and os.environ.get("ANSCHLUSSDACH_TRAUFDICKE") != "0":   # 16.12.2026 P-B: Dachhaut-Dicke an der Traufe aus Fotokanten (0 = rote Probe)
            E["traufprofil"] = traufdicke(fotos, geo, rk_, E["querschnitt_wand"])
        alle.append(E)
        if E.get("gueltig"): rc = 0
        if a.bild and "punkte" in E: bild(fotos, E, geo, os.path.join(a.aus, f"anschlussdach_{H.get('id')}.jpg"))
    gl = [E for E in alle if E.get("gueltig")]
    out = dict(gl[0] if gl else {}); out.update(schema=1, gueltig=bool(gl), daecher=alle)
    json.dump(out, open(ziel, "w"), indent=1, ensure_ascii=False); print("->", ziel, "rc", rc)
    return rc


def bild(fotos, E, geo, pfad, n=8):
    W0, d, e = geo["W0"], geo["d"], geo["e"]; L, B, R = (np.array(E["punkte"][k]) for k in "LBR"); ka = []
    for F in fotos[:n]:
        im = cv2.imread(F.pfad); sz = np.array([im.shape[1] / F.W, im.shape[0] / F.H]); u, v, _ = F.pr(F.roi); u, v = u[F.roi_ok] * sz[0], v[F.roi_ok] * sz[1]
        lo = np.maximum(0, [u.min() - 30, v.min() - 30]).astype(int); hi = np.minimum(im.shape[1::-1], [u.max() + 30, v.max() + 30]).astype(int); c = im[lo[1]:hi[1], lo[0]:hi[0]].copy()
        f = 300.0 / max(c.shape[:2]); c = cv2.resize(c, None, fx=f, fy=f)
        for a_, b_ in ((L, B), (B, R)):
            pa = np.array(F.pr(a_[None])[:2]).ravel() * sz; pb = np.array(F.pr(b_[None])[:2]).ravel() * sz
            cv2.line(c, tuple(((pa - lo) * f).astype(int)), tuple(((pb - lo) * f).astype(int)), (0, 220, 255), 1)
        t_ = np.zeros((300, 300, 3), np.uint8); t_[:c.shape[0], :c.shape[1]] = c[:300, :300]; cv2.putText(t_, F.name[:28], (3, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1); ka.append(t_)
    while len(ka) % 4: ka.append(np.zeros((300, 300, 3), np.uint8))
    cv2.imwrite(pfad, np.vstack([np.hstack(ka[i:i + 4]) for i in range(0, len(ka), 4)]))


if __name__ == "__main__":
    sys.exit(main())
